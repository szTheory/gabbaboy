#!/usr/bin/env python3
"""Collect the exact-head Phase 28 integrated suite and assemble CI evidence."""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import importlib.util
import io
import json
import os
import platform
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
REPORT_CHECKER = "tests/scripts/verify-ppu-qualification.py"
BASE_REV = "cd722b8e9b8fccdef1e4e196f0ceef12b020abbd"
QUALIFICATION_BRANCH = "gsd/phase-28-continuation-performance-and-scope-qualification"
SCHEMA = "gabbaboy.ppu-qualification-suite.v1"
SUITE_COMMAND = [
    "ctest", "--preset", "phase1", "--output-on-failure", "--no-tests=error",
    "--parallel", "4", "--output-junit", "build/phase28/qualification/suite-junit.xml",
]
INVENTORY_COMMAND = ["ctest", "--preset", "phase1", "--show-only=json-v1"]
REQUIRED_TESTS = {
    "state_fetch_forks", "state_fetch_omission_controls",
    "cgb_ppu_boundary", "cgb_ppu_boundary_controls",
    "ppu_qualification_contract", "ppu_qualification_controls",
    "ppu_qualification_driver_controls",
}
CONTINUATION_CASES = (
    "background_fetch", "fifo_push", "window_restart", "object_fetch",
)
CGB_MODES = ("cgb_native", "dmg_compatibility")
MAX_JSON_BYTES = 64 * 1024 * 1024
MAX_XML_BYTES = 64 * 1024 * 1024
DEADLINE_SECONDS = 600
CLEANUP_RESERVE_SECONDS = 8
TERM_GRACE_SECONDS = 2
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")

_report_spec = importlib.util.spec_from_file_location("phase28_report_checker", ROOT / REPORT_CHECKER)
assert _report_spec is not None and _report_spec.loader is not None
report_checker = importlib.util.module_from_spec(_report_spec)
_report_spec.loader.exec_module(report_checker)
REPORT = report_checker.REPORT_PATH


class QualificationError(Exception):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise QualificationError(message)


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_bounded_file(path: Path, maximum: int, label: str) -> bytes:
    require(not path.is_symlink() and path.is_file(), f"{label} is not a regular non-symlink file")
    require(not any(parent.is_symlink() for parent in path.parents),
            f"{label} path contains a symlinked directory")
    require(path.stat().st_size <= maximum, f"{label} exceeds its byte bound")
    with path.open("rb") as stream:
        raw = stream.read(maximum + 1)
    require(len(raw) <= maximum, f"{label} exceeds its byte bound")
    return raw


def read_json(path: Path, label: str, maximum: int = MAX_JSON_BYTES) -> dict[str, Any]:
    raw = read_bounded_file(path, maximum, label)
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise QualificationError(f"{label} is invalid JSON: {error}") from None
    require(isinstance(value, dict), f"{label} must be a JSON object")
    return value


def write_json_atomic(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    require(not path.is_symlink(), "refusing to overwrite a symlinked qualification artifact")
    require(not path.exists(), "refusing to overwrite retained qualification evidence; retries are disabled")
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode("utf-8")
    require(len(raw) <= MAX_JSON_BYTES, "qualification receipt exceeds its byte bound")
    temporary = path.with_name(path.name + f".tmp-{os.getpid()}")
    try:
        with temporary.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def checked_artifact_root(path: Path, *, create: bool) -> Path:
    candidate = path if path.is_absolute() else ROOT / path
    lexical = Path(os.path.abspath(str(candidate)))
    require(lexical == ROOT or ROOT in lexical.parents,
            "artifact directory must remain inside the repository")
    current = ROOT
    for part in lexical.relative_to(ROOT).parts:
        current = current / part
        require(not current.is_symlink(), "artifact directory path contains a symlink")
        if current.exists():
            require(current.is_dir(), "artifact directory path crosses a non-directory")
        elif create:
            current.mkdir()
        else:
            raise QualificationError("artifact directory does not exist")
    return lexical.resolve(strict=True)


def prepare_artifact_output(root: Path, relative: str) -> Path:
    path = PurePosixPath(relative)
    require(not path.is_absolute() and ".." not in path.parts and bool(path.parts),
            "artifact output path is not a safe relative path")
    cursor = root
    for part in path.parts[:-1]:
        cursor = cursor / part
        require(not cursor.is_symlink(), "artifact output directory contains a symlink")
        if cursor.exists():
            require(cursor.is_dir(), "artifact output path crosses a non-directory")
        else:
            cursor.mkdir()
    target = cursor / path.parts[-1]
    require(not target.is_symlink(), "artifact output file is a symlink")
    require(not target.exists(), "refusing to overwrite retained qualification evidence; retries are disabled")
    return target


def write_artifact_bytes(root: Path, relative: str, raw: bytes) -> Path:
    target = prepare_artifact_output(root, relative)
    temporary = target.with_name(target.name + f".tmp-{os.getpid()}")
    try:
        with temporary.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        require(not target.exists() and not target.is_symlink(),
                "artifact destination changed while evidence was being retained")
        os.replace(temporary, target)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    return target


def validate_inventory(payload: object) -> list[str]:
    """Extract every configured CTest name, refusing missing or duplicate rows."""
    if not isinstance(payload, dict):
        raise QualificationError("CTest inventory must be an object")
    tests = payload.get("tests")
    if not isinstance(tests, list) or not tests:
        raise QualificationError("CTest inventory is empty or missing tests")
    names: list[str] = []
    for index, item in enumerate(tests):
        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"].strip():
            raise QualificationError(f"CTest inventory row {index} has no test name")
        names.append(item["name"])
    if len(names) != len(set(names)):
        raise QualificationError("CTest inventory contains duplicate names")
    if not REQUIRED_TESTS.issubset(names):
        raise QualificationError("CTest inventory omits required Phase 28 controls")
    return names


def parse_junit(raw: bytes) -> dict[str, dict[str, Any]]:
    if len(raw) > MAX_XML_BYTES:
        raise QualificationError("CTest JUnit report exceeds its byte bound")
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise QualificationError("CTest JUnit report contains a forbidden DTD/entity declaration")
    try:
        root = ET.fromstring(raw)
    except (ET.ParseError, UnicodeDecodeError):
        raise QualificationError("CTest JUnit report is malformed") from None
    rows: dict[str, dict[str, Any]] = {}
    for case in root.findall(".//testcase"):
        name = case.attrib.get("name")
        if not name or name in rows:
            raise QualificationError("CTest JUnit report has a missing or duplicate test name")
        if any(case.find(kind) is not None for kind in ("failure", "error", "skipped")):
            status = "failed" if case.find("failure") is not None or case.find("error") is not None else "skipped"
        else:
            status = "pass"
        try:
            elapsed = float(case.attrib.get("time", "0"))
        except ValueError:
            raise QualificationError("CTest JUnit duration is not numeric") from None
        if elapsed < 0 or elapsed != elapsed:
            raise QualificationError("CTest JUnit duration is invalid")
        rows[name] = {"name": name, "status": status, "elapsed_seconds": elapsed}
    if not rows:
        raise QualificationError("CTest JUnit report contains zero executed tests")
    return rows


def validate_suite(inventory: list[str], junit: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    if set(inventory) != set(junit) or len(inventory) != len(junit):
        raise QualificationError("CTest execution results do not match the complete configured inventory")
    failures = [name for name in inventory if junit[name]["status"] != "pass"]
    if failures:
        raise QualificationError("CTest suite has failed or skipped tests: " + ", ".join(failures[:5]))
    return [{**junit[name], "exit_status": 0} for name in inventory]


def validate_suite_command(command: object) -> None:
    if not isinstance(command, list) or not command:
        raise QualificationError("suite command is missing")
    forbidden = {"-R", "-E", "--tests-regex", "--exclude-regex", "--label-regex", "--label-exclude"}
    if any(not isinstance(arg, str) or arg in forbidden for arg in command):
        raise QualificationError("suite command filters the configured test inventory")
    if command != SUITE_COMMAND:
        raise QualificationError("suite command differs from the exact unfiltered phase1 command")


def validate_suite_receipt(data: object, rev: str, *, allow_synthetic: bool = False) -> dict[str, Any]:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or data.get("status") != "pass":
        raise QualificationError("a complete passing suite receipt is required")
    identity = data.get("build_identity")
    if not isinstance(identity, dict) or identity.get("source_revision") != rev:
        raise QualificationError("suite receipt is stale or has no exact source identity")
    if identity.get("synthetic") is not False:
        if not (allow_synthetic and identity.get("synthetic") is True and
                data.get("synthetic_notice") == "synthetic self-test only"):
            raise QualificationError("synthetic suite evidence cannot qualify")
    if (identity.get("attempt") != 1 or identity.get("retry_policy") != "none" or
            data.get("deadline_seconds") != DEADLINE_SECONDS):
        raise QualificationError("suite receipt does not prove the single bounded, no-retry attempt")
    validate_suite_command(data.get("suite_command"))
    inventory = data.get("suite_inventory")
    rows = data.get("suite_results")
    names = validate_inventory({"tests": [{"name": name} for name in inventory]}) if isinstance(inventory, list) else []
    if not isinstance(rows, list) or len(rows) != len(names):
        raise QualificationError("suite receipt has no per-test results")
    by_name = {row.get("name"): row for row in rows if isinstance(row, dict)}
    if len(by_name) != len(rows):
        raise QualificationError("suite receipt has duplicate or malformed per-test results")
    validate_suite(names, by_name)
    if data.get("cleanup_status") is not True:
        raise QualificationError("suite receipt does not prove owned process cleanup")
    processes = data.get("processes")
    if not isinstance(processes, dict) or set(processes) != {
        "qualification-check", "configure", "build", "inventory", "suite",
    }:
        raise QualificationError("suite receipt omits a required process outcome")
    for name, process in processes.items():
        if (not isinstance(process, dict) or process.get("exit_status") != 0 or
                process.get("timed_out") is not False or process.get("cleanup_verified") is not True or
                process.get("unexpected_process_group_survivor") is not False):
            raise QualificationError(f"suite receipt process did not pass cleanly: {name}")
    return data


def safe_relative_file(root: Path, relative: str, maximum: int = MAX_JSON_BYTES) -> tuple[Path, bytes]:
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise QualificationError("artifact path is not a safe relative path")
    base = root.resolve(strict=True)
    target = root.joinpath(*path.parts)
    cursor = root
    for part in path.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise QualificationError("artifact path traverses a symlink")
    try:
        resolved = target.resolve(strict=True)
    except OSError:
        raise QualificationError(f"required artifact is missing: {relative}") from None
    if resolved != base and base not in resolved.parents:
        raise QualificationError("artifact resolves outside the retained evidence directory")
    if not resolved.is_file():
        raise QualificationError(f"artifact is not a regular file: {relative}")
    raw = read_bounded_file(resolved, maximum, f"artifact {relative}")
    return resolved, raw


def file_hashes(root: Path, paths: list[str]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for relative in paths:
        _path, raw = safe_relative_file(root, relative, MAX_RAW_FILE_BYTES)
        hashes[relative] = sha256(raw)
    return hashes


MAX_RAW_FILE_BYTES = 64 * 1024 * 1024


def git_text(*args: str) -> str:
    try:
        result = subprocess.run(["git", *args], cwd=ROOT, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=10, check=True)
    except (OSError, subprocess.SubprocessError) as error:
        raise QualificationError(f"git identity query failed: {error}") from None
    return result.stdout.decode("ascii", "strict").rstrip("\r\n")


def unexpected_dirty_paths(status: str) -> list[str]:
    allowed_dirty = {".planning/config.json", ".planning/state.json"}
    unexpected: list[str] = []
    for line in status.splitlines():
        if len(line) < 4:
            unexpected.append(line)
            continue
        path = line[3:]
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if path not in allowed_dirty:
            unexpected.append(path)
    return unexpected


def validate_revision(rev: str, *, require_head: bool = True) -> str:
    if not HEX40.fullmatch(rev):
        raise QualificationError("--rev must be a full 40-character commit ID")
    resolved = git_text("rev-parse", "--verify", f"{rev}^{{commit}}")
    if resolved != rev:
        raise QualificationError("--rev is not the canonical resolved commit ID")
    if require_head and git_text("rev-parse", "HEAD") != rev:
        raise QualificationError("--rev is not the current exact HEAD")
    return rev


def verify_inputs_clean(rev: str) -> None:
    status = git_text("status", "--porcelain", "--untracked-files=all")
    unexpected = unexpected_dirty_paths(status)
    if unexpected:
        raise QualificationError("measurement inputs are not clean: " + ", ".join(unexpected[:8]))
    if git_text("rev-parse", "HEAD") != rev:
        raise QualificationError("source revision changed while validating measurement inputs")


def terminate_group(proc: subprocess.Popen[bytes]) -> bool:
    pgid = proc.pid
    try:
        os.killpg(pgid, signal.SIGTERM)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    grace_deadline = time.monotonic() + TERM_GRACE_SECONDS
    try:
        proc.wait(timeout=max(0.0, grace_deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        pass
    while group_has_members(pgid) and time.monotonic() < grace_deadline:
        time.sleep(0.05)
    if not group_has_members(pgid):
        return True
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    try:
        proc.wait(timeout=TERM_GRACE_SECONDS)
    except subprocess.TimeoutExpired:
        pass
    kill_deadline = time.monotonic() + TERM_GRACE_SECONDS
    while group_has_members(pgid) and time.monotonic() < kill_deadline:
        time.sleep(0.05)
    return not group_has_members(pgid)


def group_has_members(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def run_process(command: list[str], *, cwd: Path, deadline: float, log_path: Path,
                environment: dict[str, str] | None = None) -> dict[str, Any]:
    started = time.monotonic()
    available = deadline - started - CLEANUP_RESERVE_SECONDS
    try:
        log_label = log_path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        log_label = log_path.name
    recorded_command = ["python3", *command[1:]] if command and command[0] == sys.executable else command
    row: dict[str, Any] = {"command": recorded_command, "log": log_label}
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if available <= 0:
        row.update(exit_status=124, timed_out=True, cleanup_verified=True,
                   unexpected_process_group_survivor=False, elapsed_seconds=0.0)
        return row
    with log_path.open("wb") as log:
        try:
            proc = subprocess.Popen(command, cwd=cwd, env=environment, stdout=log,
                                    stderr=subprocess.STDOUT, start_new_session=True)
        except OSError as error:
            row.update(exit_status=127, spawn_error=str(error)[:500], cleanup_verified=True,
                       unexpected_process_group_survivor=False,
                       elapsed_seconds=round(time.monotonic() - started, 3))
            return row
        try:
            exit_status = proc.wait(timeout=available)
            timed_out = False
            unexpected_survivor = group_has_members(proc.pid)
            clean = terminate_group(proc)
        except subprocess.TimeoutExpired:
            timed_out = True
            unexpected_survivor = False
            clean = terminate_group(proc)
            exit_status = 124 if clean else 125
    row.update(exit_status=exit_status, timed_out=timed_out,
               cleanup_verified=clean, unexpected_process_group_survivor=unexpected_survivor,
               elapsed_seconds=round(time.monotonic() - started, 3))
    return row


def process_passed(row: dict[str, Any]) -> bool:
    return (row.get("exit_status") == 0 and row.get("timed_out") is False and
            row.get("cleanup_verified") is True and row.get("unexpected_process_group_survivor") is False)




def make_suite_record(artifact_dir: Path, rev: str, report_blob: str,
                      inventory_raw: bytes, junit_raw: bytes,
                      results: list[dict[str, Any]], statuses: dict[str, dict[str, Any]],
                      started_at: str, *, status: str, error: str = "") -> dict[str, Any]:
    try:
        inventory_value = json.loads(inventory_raw)
        inventory = validate_inventory(inventory_value)
    except (QualificationError, json.JSONDecodeError):
        inventory = []
    retained = [
        "suite-receipt.json", "suite-inventory.json", "suite-junit.xml", "qualification-check.log",
        "configure.log", "build.log", "inventory.log", "suite.log",
        "reports/state-fetch-forks.json", "reports/state-fetch-omission-controls.json",
        "reports/cgb-ppu-current.json",
    ]
    return {
        "schema": SCHEMA, "status": status, "error": error,
        "revision": rev, "report_blob": report_blob,
        "source_tree": git_text("rev-parse", f"{rev}^{{tree}}"),
        "started_at": started_at, "finished_at": utc_now(),
        "deadline_seconds": DEADLINE_SECONDS,
        "inventory_command": INVENTORY_COMMAND,
        "suite_command": SUITE_COMMAND,
        "suite_inventory": inventory, "suite_results": results,
        "process_statuses": {name: row.get("exit_status") for name, row in statuses.items()},
        "processes": statuses,
        "cleanup_status": all(row.get("cleanup_verified") is True for row in statuses.values()),
        "raw_artifact_hashes": file_hashes(artifact_dir, [path for path in retained
                                                            if (artifact_dir / path).is_file()]),
    }


def cache_values(path: Path) -> dict[str, str]:
    if not path.is_file() or path.stat().st_size > MAX_JSON_BYTES:
        raise QualificationError("phase1 CMakeCache is missing or exceeds its byte bound")
    values: dict[str, str] = {}
    raw = read_bounded_file(path, MAX_JSON_BYTES, "phase1 CMakeCache")
    for line in raw.decode("utf-8", "strict").splitlines():
        if line.startswith("//") or line.startswith("#") or "=" not in line or ":" not in line.split("=", 1)[0]:
            continue
        key, value = line.split("=", 1)
        values[key.split(":", 1)[0]] = value
    return values


def run_suite(rev: str, artifact_dir: Path) -> int:
    rev = validate_revision(rev)
    require(os.name == "posix", "integrated qualification requires POSIX process-group ownership")
    verify_inputs_clean(rev)
    artifact_dir = checked_artifact_root(artifact_dir, create=True)
    require(not any(artifact_dir.iterdir()),
            "qualification artifact directory is not empty; retries and evidence overwrite are disabled")
    started_at = utc_now()
    deadline = time.monotonic() + DEADLINE_SECONDS
    statuses: dict[str, dict[str, Any]] = {}
    inventory_raw = b"{}"
    junit_raw = b""
    results: list[dict[str, Any]] = []
    status = "failed"
    error = "qualification did not reach suite completion"
    report_blob = git_text("rev-parse", f"{rev}:{REPORT}")
    environment = os.environ.copy()
    environment["GBB_STATE_PIN_BASE_REV"] = BASE_REV
    environment["GBB_STATE_SOURCE_REV"] = rev

    commands: list[tuple[str, list[str]]] = [
        ("qualification-check", ["python3", "-I", REPORT_CHECKER, "--check-contract", "--rev", rev]),
        ("configure", ["cmake", "--preset", "phase1",
                        f"-DGBB_STATE_PIN_BASE_REV={BASE_REV}", f"-DGBB_STATE_SOURCE_REV={rev}"]),
        ("build", ["cmake", "--build", "--preset", "phase1", "--parallel", "4"]),
        ("inventory", INVENTORY_COMMAND),
    ]
    try:
        for name, command in commands:
            log_name = "qualification-check.log" if name == "qualification-check" else f"{name}.log"
            row = run_process(command, cwd=ROOT, deadline=deadline,
                              log_path=artifact_dir / log_name, environment=environment)
            statuses[name] = row
            if not process_passed(row):
                raise QualificationError(f"{name} failed, timed out, or left an owned process")
            if name == "inventory":
                inventory_raw = safe_relative_file(artifact_dir, "inventory.log")[1]
                # CTest's JSON inventory is emitted on stdout; its process log is the canonical raw input.
                names = validate_inventory(json.loads(inventory_raw))
                write_artifact_bytes(artifact_dir, "suite-inventory.json", inventory_raw)
                if not REQUIRED_TESTS.issubset(names):
                    raise QualificationError("complete configured inventory omits required Phase 28 controls")

        junit_output = prepare_artifact_output(artifact_dir, "suite-junit.xml")
        suite_command = ["ctest", "--preset", "phase1", "--output-on-failure", "--no-tests=error",
                         "--parallel", "4", "--output-junit",
                         str(junit_output.relative_to(ROOT))]
        validate_suite_command(suite_command)
        suite_row = run_process(suite_command, cwd=ROOT, deadline=deadline,
                                log_path=artifact_dir / "suite.log", environment=environment)
        statuses["suite"] = suite_row
        junit_path = artifact_dir / "suite-junit.xml"
        junit_raw = (read_bounded_file(junit_path, MAX_XML_BYTES, "CTest JUnit report")
                     if junit_path.is_file() else b"")
        junit_rows = parse_junit(junit_raw)
        results = validate_suite(names, junit_rows)
        if not process_passed(suite_row):
            raise QualificationError("complete integrated CTest suite failed, timed out, or left an owned process")
        if time.monotonic() >= deadline:
            raise QualificationError("single 600-second suite deadline was reached")
        verify_inputs_clean(rev)
        cache = cache_values(ROOT / "build/CMakeCache.txt")
        require(cache.get("GBB_STATE_SOURCE_REV") == rev, "configured build source revision differs from --rev")
        outputs = {
            "state-fetch-forks.json": ROOT / "build/state-fetch-forks.json",
            "state-fetch-omission-controls.json": ROOT / "build/state-fetch-omission-controls.json",
            "cgb-ppu-current.json": ROOT / "build/cgb-ppu-current.json",
        }
        (artifact_dir / "reports").mkdir(parents=True, exist_ok=True)
        for filename, source in outputs.items():
            require(source.is_file(), f"required focused Phase 28 report is missing: {filename}")
            raw = read_bounded_file(source, MAX_JSON_BYTES, f"focused Phase 28 report {filename}")
            write_artifact_bytes(artifact_dir, f"reports/{filename}", raw)
        status = "pass"
        error = ""
        suite_record = make_suite_record(artifact_dir, rev, report_blob, inventory_raw, junit_raw,
                                         results, statuses, started_at, status=status)
        suite_record["build_identity"] = {
            "source_revision": rev,
            "source_tree_digest": git_text("rev-parse", f"{rev}^{{tree}}"),
            "report_blob": report_blob,
            "cmake_version": cache.get("CMAKE_CACHE_MAJOR_VERSION", "") + "." + cache.get("CMAKE_CACHE_MINOR_VERSION", ""),
            "generator": cache.get("CMAKE_GENERATOR", ""),
            "compiler": cache.get("CMAKE_C_COMPILER", ""),
            "compiler_id": cache.get("CMAKE_C_COMPILER_ID", ""),
            "compiler_version": cache.get("CMAKE_C_COMPILER_VERSION", ""),
            "compiler_flags": cache.get("CMAKE_C_FLAGS", "") + " " + cache.get("CMAKE_C_FLAGS_RELWITHDEBINFO", ""),
            "build_type": cache.get("CMAKE_BUILD_TYPE", ""),
            "python_version": platform.python_version(),
            "host_class": {"system": platform.system(), "machine": platform.machine(),
                           "release": platform.release()},
            "suite_command": SUITE_COMMAND,
            "inventory_command": INVENTORY_COMMAND,
            "processes": statuses,
            "attempt": 1,
            "retry_policy": "none",
            "deadline_seconds": DEADLINE_SECONDS,
            "run_started_at": suite_record["started_at"],
            "run_finished_at": suite_record["finished_at"],
            "synthetic": False,
        }
        suite_record["raw_artifact_hashes"] = file_hashes(artifact_dir, [
            "suite-inventory.json", "suite-junit.xml", "qualification-check.log",
            "configure.log", "build.log", "inventory.log", "suite.log",
            "reports/state-fetch-forks.json", "reports/state-fetch-omission-controls.json",
            "reports/cgb-ppu-current.json",
        ])
        if time.monotonic() >= deadline:
            raise QualificationError("single 600-second suite deadline was reached during evidence collection")
        verify_inputs_clean(rev)
        write_json_atomic(artifact_dir / "suite-receipt.json", suite_record)
        print(f"ppu-qualification suite pass revision={rev} tests={len(names)} deadline={DEADLINE_SECONDS}s")
        return 0
    except (QualificationError, OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError) as failure:
        error = str(failure)[:1000]
        try:
            if inventory_raw != b"{}" and not (artifact_dir / "suite-inventory.json").exists():
                write_artifact_bytes(artifact_dir, "suite-inventory.json", inventory_raw)
            if junit_raw:
                if not (artifact_dir / "suite-junit.xml").exists():
                    write_artifact_bytes(artifact_dir, "suite-junit.xml", junit_raw)
            suite_record = make_suite_record(artifact_dir, rev, report_blob, inventory_raw, junit_raw,
                                             results, statuses, started_at, status="failed", error=error)
            write_json_atomic(artifact_dir / "suite-receipt.json", suite_record)
        except Exception as record_error:
            print(f"could not preserve failed suite receipt: {str(record_error)[:300]}", file=sys.stderr)
        print(f"ppu-qualification suite failed: {error}", file=sys.stderr)
        return 1


def pack_originals(raw_files: dict[str, bytes]) -> bytes:
    require(sum(map(len, raw_files.values())) <= MAX_RAW_FILE_BYTES - 4096,
            "hosted suite originals exceed their aggregate byte bound")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, raw in raw_files.items():
            archive.writestr(path, raw)
    return stream.getvalue()


def cms_suite(data: bytes, certificate: bytes, key: Path | None = None) -> bytes:
    # The hosted job possesses the public certificate only. The original CTest
    # files can include host paths and therefore only leave the runner encrypted.
    with tempfile.TemporaryDirectory(prefix="gbb-ppu-suite-cert-") as scratch:
        certificate_file = Path(scratch) / "recipient.pem"
        certificate_file.write_bytes(certificate)
        if key is None:
            args = ["-encrypt", "-aes-256-gcm", "-outform", "DER", str(certificate_file)]
        else:
            args = ["-decrypt", "-inform", "DER", "-recip", str(certificate_file), "-inkey", str(key)]
        result = subprocess.run(["openssl", "cms", "-binary", *args], input=data, capture_output=True,
                                timeout=30, check=False)
    require(result.returncode == 0 and 0 < len(result.stdout) <= MAX_RAW_FILE_BYTES,
            "authenticated Phase 28 suite encryption/decryption failed")
    return result.stdout


def hosted_build_identity(rev: str, nonce: str) -> dict[str, Any]:
    cache = cache_values(ROOT / "build/CMakeCache.txt")
    cmake_version = ".".join(cache["CMAKE_CACHE_" + key + "_VERSION"]
                             for key in ("MAJOR", "MINOR", "PATCH"))
    compiler_path = ROOT / "build/CMakeFiles" / cmake_version / "CMakeCCompiler.cmake"
    compiler_text = read_bounded_file(compiler_path, MAX_JSON_BYTES, "CMake compiler identity").decode("utf-8")

    def compiler_field(name: str) -> str:
        match = re.search(rf'^set\(CMAKE_C_COMPILER_{name} "([^"\n]+)"\)$', compiler_text, re.MULTILINE)
        require(match is not None, f"CMake did not record compiler {name}")
        return match[1]

    return {
        "source_revision": rev,
        "source_git_tree": git_text("rev-parse", f"{rev}^{{tree}}"),
        "report_blob": git_text("rev-parse", f"{rev}:{REPORT}"),
        "cmake_version": cmake_version, "generator": cache["CMAKE_GENERATOR"],
        "compiler": Path(cache["CMAKE_C_COMPILER"]).name, "compiler_id": compiler_field("ID"),
        "compiler_version": compiler_field("VERSION"),
        "compiler_flags_sha256": sha256((cache["CMAKE_C_FLAGS"] + "\0" + cache["CMAKE_C_FLAGS_DEBUG"]).encode()),
        "build_type": cache["CMAKE_BUILD_TYPE"], "python_version": platform.python_version(),
        "host_class": f"{platform.system().lower()}-{platform.machine()}",
        "runner_sha256": sha256(read_bounded_file(ROOT / "build/gabbaboy-runner", MAX_RAW_FILE_BYTES, "native runner")),
        "suite_command": [*report_checker.HOSTED_SUITE_COMMAND, f"cgb-corpus-ctest-{nonce}.xml"],
        "inventory_command": report_checker.HOSTED_INVENTORY_COMMAND,
        "parallel_level": int(os.environ["CTEST_PARALLEL_LEVEL"]),
        "job_deadline_minutes": 60,
    }


def record_hosted_suite(rev: str, artifact_dir: Path) -> int:
    rev = validate_revision(rev)
    verify_inputs_clean(rev)
    env = os.environ
    repository = report_checker.QUALIFICATION_REPOSITORY
    workflow_ref = f"{repository}/{report_checker.QUALIFICATION_WORKFLOW}@refs/heads/{QUALIFICATION_BRANCH}"
    must_match = {
        "GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "push", "GITHUB_REPOSITORY": repository,
        "GITHUB_SHA": rev, "GITHUB_WORKFLOW_SHA": rev, "GITHUB_WORKFLOW_REF": workflow_ref,
        "GITHUB_REF": f"refs/heads/{QUALIFICATION_BRANCH}", "GITHUB_JOB": "native-linux",
        "GITHUB_RUN_ATTEMPT": "1", "FULL_CTEST_OUTCOME": "success", "CTEST_PARALLEL_LEVEL": "4",
    }
    for name, expected in must_match.items():
        require(env.get(name) == expected, f"hosted suite workflow or observed CTest outcome differs: {name}")
    run_id = env.get("GITHUB_RUN_ID", "")
    repository_id = env.get("GITHUB_REPOSITORY_ID", "")
    require(all(re.fullmatch(r"[1-9][0-9]{0,19}", value) for value in (run_id, repository_id)),
            "hosted suite run or repository ID is invalid")
    nonce = env.get("CORPUS_RUN_NONCE", "")
    require(bool(re.fullmatch(r"[0-9a-f]{32}", nonce)), "hosted suite CTest nonce is absent or invalid")
    certificate = report_checker.certificate_from_workflow(ROOT, rev)
    require(env.get("GBB_PPU_SUITE_CERTIFICATE", "").encode("ascii") == certificate,
            "hosted suite public recipient differs from the frozen workflow")

    paths = {name: "build/" + name.removeprefix("reports/") for name in report_checker.HOSTED_SUITE_FILES}
    paths["suite-inventory.json"] = "build/phase28-installed-inventory.json"
    paths["suite-junit.xml"] = f"build/cgb-corpus-ctest-{nonce}.xml"
    originals = {name: safe_relative_file(ROOT, path, MAX_RAW_FILE_BYTES)[1] for name, path in paths.items()}
    identity = hosted_build_identity(rev, nonce)
    receipt = {
        "schema": report_checker.HOSTED_SUITE_SCHEMA, "event": "push", "job": "native-linux",
        "outcome": env["FULL_CTEST_OUTCOME"], "workflow_run_id": int(run_id), "workflow_run_attempt": 1,
        "workflow_sha": rev, "workflow_ref": workflow_ref, "repository": repository,
        "repository_id": int(repository_id), "synthetic": False, "certificate_sha256": sha256(certificate),
        "build_identity": identity,
        "raw_artifact_hashes": {name: sha256(raw) for name, raw in originals.items()},
    }
    serialized = (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode("ascii")
    _identity, names, _rows = report_checker.validate_hosted_native(
        ROOT, rev, identity["source_git_tree"], identity["report_blob"],
        {"id": int(run_id), "repository": {"id": int(repository_id)}}, serialized, originals)
    artifact_dir = checked_artifact_root(artifact_dir, create=True)
    write_artifact_bytes(artifact_dir, "suite-originals.cms", cms_suite(pack_originals(originals), certificate))
    write_json_atomic(artifact_dir / "suite-receipt.json", receipt)
    print(f"Phase 28 installed suite recorded tests={len(names)}")
    return 0


def assemble(rev: str, artifact_dir: Path, suite_dir: Path, performance_dir: Path, key: Path) -> int:
    rev = validate_revision(rev)
    verify_inputs_clean(rev)
    artifact_dir = checked_artifact_root(artifact_dir, create=False)
    require((artifact_dir.stat().st_mode & 0o077) == 0,
            "hosted evidence directory must be private before decrypting original CTest files")
    require(checked_artifact_root(suite_dir, create=False) == artifact_dir / "native-download" and
            checked_artifact_root(performance_dir, create=False) == artifact_dir / "perf-download",
            "exact Actions zip files must be in native-download and perf-download")
    require(not (artifact_dir / "final-receipt.json").exists(),
            "final receipt already exists; retries and evidence overwrite are disabled")
    key = Path(os.path.abspath(key))
    require(ROOT in key.parents and
            not any(parent.is_symlink() for parent in (key, *key.parents)) and
            key.is_file() and (key.stat().st_mode & 0o077) == 0 and (key.parent.stat().st_mode & 0o077) == 0,
            "suite private key must be a regular workspace file within a private directory")
    require(artifact_dir not in key.parents and ROOT / "build" in key.parents,
            "suite private key must remain in the private build directory outside retained artifacts")
    records = {name: read_json(artifact_dir / name, name) for name in report_checker.HOSTED_API_FILES}
    run = records["perf/workflow-run.json"]
    live_records = report_checker.read_authenticated_hosted_workflow(records, rev)
    artifacts = report_checker.match_hosted_workflow(records, live_records, rev)
    downloaded = {}
    for name, folder, expected in (
        ("ppu-qualification-suite", "native-download", report_checker.HOSTED_SUITE_PUBLIC_FILES),
        ("perf-gate", "perf-download", report_checker.HOSTED_PERF_FILES),
    ):
        zip_path = f"{folder}/artifact.zip"
        _path, raw = safe_relative_file(artifact_dir, zip_path, MAX_RAW_FILE_BYTES)
        downloaded[name] = report_checker.validate_hosted_archive(raw, artifacts[name], expected)
    suite = downloaded["ppu-qualification-suite"]
    certificate = report_checker.certificate_from_workflow(ROOT, rev)
    plaintext = cms_suite(suite["suite-originals.cms"], certificate, key)
    originals = report_checker.read_hosted_members(plaintext, set(report_checker.HOSTED_SUITE_FILES))
    report_blob = git_text("rev-parse", f"{rev}:{REPORT}")
    report, _markdown, snapshot = report_checker.validate_contract(ROOT, rev, require_support=True)
    identity, names, results = report_checker.validate_hosted_native(
        ROOT, rev, git_text("rev-parse", f"{rev}^{{tree}}"), report_blob, run, suite["suite-receipt.json"], originals)
    perf = downloaded["perf-gate"]
    legacy = json.loads(perf["perf-gate-receipt.json"])
    supplemental = json.loads(perf["phase28/perf/ppu-cost-receipt.json"])
    validate_cost_workflow_bindings(legacy, supplemental, run, rev)

    def categories(cases: tuple[str, ...], ctest_names: list[str]) -> list[dict]:
        return [{"name": case, "status": "pass", "exit_status": 0, "ctest_names": ctest_names}
                for case in cases]

    retained = {"suite-receipt.json": suite["suite-receipt.json"], **originals,
                **{"perf/" + name: raw for name, raw in perf.items()}}
    for name, raw in retained.items():
        write_artifact_bytes(artifact_dir, name, raw)
    raw_paths = [*retained, *report_checker.HOSTED_API_FILES, "native-download/artifact.zip", "perf-download/artifact.zip"]
    hashes = file_hashes(artifact_dir, raw_paths)
    legacy_path = "perf/perf-gate-receipt.json"
    cost_path = "perf/phase28/perf/ppu-cost-receipt.json"
    receipt = {
        "final_revision": rev, "report_blob": report_blob, "source_tree_digest": report["source_tree_digest"],
        "build_identity": identity, "suite_inventory": names, "suite_results": results,
        "continuation_results": categories(CONTINUATION_CASES, ["state_fetch_forks", "state_fetch_omission_controls"]),
        "cgb_results": categories(CGB_MODES, ["cgb_ppu_boundary", "cgb_ppu_boundary_controls"]),
        "legacy_perf_receipt": {"status": "pass", "path": legacy_path, "sha256": hashes[legacy_path],
                                "workflow_run": "perf/workflow-run.json", "run_id": str(run["id"]), "attempt": "1"},
        "supplemental_perf_receipt": {"status": "pass", "path": cost_path, "sha256": hashes[cost_path],
                                      "workflow_run_id": str(run["id"]), "workflow_attempt": "1"},
        "raw_artifact_hashes": hashes,
        "hosted_workflow": {"id": run["id"], "attempt": 1,
                            "native_artifact_id": artifacts["ppu-qualification-suite"]["id"],
                            "perf_artifact_id": artifacts["perf-gate"]["id"]},
    }
    # Recheck retained bytes against the authenticated read from this assembly.
    report_checker.validate_final_receipt(
        ROOT, rev, report, receipt, artifact_dir, report_blob, snapshot, live_records=live_records)
    write_json_atomic(artifact_dir / "final-receipt.json", receipt)
    print(f"Phase 28 hosted qualification assembled tests={len(names)} revision={rev}")
    return 0


def validate_cost_workflow_bindings(legacy: dict, supplemental: dict, run: dict, rev: str) -> None:
    require(legacy.get("run_id") == run["id"] and legacy.get("run_attempt") == 1 and
            legacy.get("source_sha") == rev, "legacy receipt run/attempt or source differs from the exact GitHub run")
    require(supplemental.get("workflow_run_id") == str(run["id"]) and supplemental.get("workflow_attempt") == "1" and
            supplemental.get("source_revision") == rev,
            "supplemental receipt run/attempt or source differs from the exact GitHub run")


def hosted_control_records(rev: str) -> dict:
    repo = report_checker.QUALIFICATION_REPOSITORY
    api = f"https://api.github.com/repos/{repo}"
    run = {
        "id": 123, "workflow_id": 456, "check_suite_id": 789, "run_attempt": 1,
        "head_sha": rev, "head_branch": QUALIFICATION_BRANCH, "event": "push",
        "path": ".github/workflows/ci.yml", "status": "completed", "conclusion": "success",
        "repository": {"full_name": repo, "id": 2}, "head_repository": {"id": 2},
    }
    steps = {
        "native-linux-x64": [
            "Configure", "Build", "Install package", "Capture installed CTest inventory for Phase 28",
            "Run the full CTest stream once", "Verify required test inventory from the same CTest output",
            "Require the full CTest run to pass", "Record the Phase 28 native suite", "Retain the Phase 28 native suite",
        ],
        "perf-gate": [
            "Collect bounded Linux PPU cost evidence", "Retain the perf-gate receipt on pass or failure",
            "Prove the gate rejects a seeded regression", "Prove the gate accepts a no-op twin patch",
        ],
        "changes": ["Classify the change with the base commit's classifier"],
    }
    jobs, checks = [], []
    for index, name in enumerate((*steps, "required-native"), 101):
        result = {"name": name, "head_sha": rev, "status": "completed",
                  "conclusion": "success" if name in steps else "skipped"}
        url = f"{api}/check-runs/{index}"
        checks.append({**result, "id": index, "url": url, "check_suite": {"id": 789},
                       "app": {"slug": "github-actions"}})
        jobs.append({**result, "id": index, "run_id": 123, "run_attempt": 1, "check_run_url": url,
                     "steps": [{"name": step, "status": "completed", "conclusion": "success"}
                               for step in steps.get(name, [])]})
    artifacts = [
        {"id": index, "name": f"{name}-123-1", "digest": "sha256:" + str(index)[0] * 64, "expired": False,
         "archive_download_url": f"{api}/actions/artifacts/{index}/zip", "size_in_bytes": 36,
         "workflow_run": {"id": 123, "repository_id": 2, "head_repository_id": 2,
                          "head_branch": QUALIFICATION_BRANCH, "head_sha": rev}}
        for index, name in enumerate(("ppu-qualification-suite", "perf-gate"), 201)
    ]
    return dict(zip(report_checker.HOSTED_API_FILES, (
        run, dict(run), {"id": 456, "name": "ci", "state": "active", "path": run["path"]},
        {"total_count": len(jobs), "jobs": jobs}, {"total_count": len(checks), "check_runs": checks},
        {"total_count": len(artifacts), "artifacts": artifacts},
    )))


class QualificationDriverTests(unittest.TestCase):
    def test_complete_hosted_native_fixture_and_misbound_receipts(self):
        rev, tree, report_blob = "1" * 40, "2" * 40, "3" * 40
        records = hosted_control_records(rev)
        run = records["perf/workflow-run.json"]
        artifacts = records["perf/workflow-artifacts.json"]["artifacts"]
        repo = report_checker.QUALIFICATION_REPOSITORY
        names = sorted(REQUIRED_TESTS | {"installed_runner_smoke"})
        suite = ET.Element("testsuite", tests=str(len(names)))
        for name in names:
            ET.SubElement(suite, "testcase", name=name, status="run", time="0.01")
        originals = {path: b"{}" for path in report_checker.HOSTED_SUITE_FILES}
        originals.update({
            "suite-inventory.json": json.dumps({"kind": "ctestInfo", "tests": [{"name": n} for n in names]}).encode(),
            "suite-junit.xml": ET.tostring(suite),
        })
        certificate = b"test fixture certificate"
        receipt = {
            "schema": report_checker.HOSTED_SUITE_SCHEMA, "workflow_sha": rev, "workflow_run_id": 123,
            "workflow_run_attempt": 1, "repository": repo, "repository_id": 2,
            "workflow_ref": f"{repo}/.github/workflows/ci.yml@refs/heads/{QUALIFICATION_BRANCH}",
            "event": "push", "job": "native-linux", "outcome": "success", "synthetic": True,
            "certificate_sha256": sha256(certificate),
            "raw_artifact_hashes": {name: sha256(raw) for name, raw in originals.items()},
            "build_identity": {
                "source_revision": rev, "source_git_tree": tree, "report_blob": report_blob,
                "inventory_command": report_checker.HOSTED_INVENTORY_COMMAND, "parallel_level": 4,
                "job_deadline_minutes": 60, "generator": "Ninja", "build_type": "Debug",
                "host_class": "linux-x86_64", "cmake_version": "3.25.3", "compiler": "cc",
                "compiler_id": "GNU", "compiler_version": "1.2.3", "python_version": "3.10.0",
                "compiler_flags_sha256": "0" * 64, "runner_sha256": "1" * 64,
                "suite_command": [*report_checker.HOSTED_SUITE_COMMAND, f"cgb-corpus-ctest-{'a' * 32}.xml"],
            },
        }
        legacy = json.dumps({"run_id": 123, "run_attempt": 1, "source_sha": rev}).encode()
        cost = json.dumps({"workflow_run_id": "123", "workflow_attempt": "1", "source_revision": rev}).encode()
        suite_zip = pack_originals({"suite-originals.cms": b"fixture envelope",
                                    "suite-receipt.json": json.dumps(receipt).encode()})
        perf_zip = pack_originals({path: (legacy if path == "perf-gate-receipt.json" else cost)
                                  for path in report_checker.HOSTED_PERF_FILES})
        for row, zip_bytes in zip(artifacts, (suite_zip, perf_zip)):
            row.update(size_in_bytes=len(zip_bytes), digest="sha256:" + sha256(zip_bytes))
        selected = report_checker.validate_hosted_workflow(records, rev)
        suite_members = report_checker.validate_hosted_archive(
            suite_zip, selected["ppu-qualification-suite"], report_checker.HOSTED_SUITE_PUBLIC_FILES)
        perf_members = report_checker.validate_hosted_archive(
            perf_zip, selected["perf-gate"], report_checker.HOSTED_PERF_FILES)
        validate_cost_workflow_bindings(json.loads(perf_members["perf-gate-receipt.json"]),
                                        json.loads(perf_members["phase28/perf/ppu-cost-receipt.json"]), run, rev)
        with patch.object(report_checker, "certificate_from_workflow", return_value=certificate), \
                patch.object(report_checker, "git_bytes", return_value="\n".join(names).encode()):
            validate = lambda raw, files, **kwargs: report_checker.validate_hosted_native(
                ROOT, rev, tree, report_blob, run, raw, files, **kwargs)
            identity, tests, results = validate(suite_members["suite-receipt.json"], originals, fixture_only=True)
            self.assertEqual((identity["source_revision"], tests, len(results)), (rev, names, len(names)))
            with self.assertRaisesRegex(report_checker.Reject, "synthetic"):
                validate(suite_members["suite-receipt.json"], originals)
            for change in ({"workflow_run_attempt": 2}, {"outcome": "failure"},
                           {"workflow_run_id": 777}, {"workflow_sha": "4" * 40}):
                with self.subTest(change=change), self.assertRaisesRegex(report_checker.Reject, "workflow run or head"):
                    validate(json.dumps({**receipt, **change}).encode(), originals, fixture_only=True)
            with self.assertRaisesRegex(report_checker.Reject, "artifact bytes differ"):
                validate(suite_members["suite-receipt.json"], {**originals, "suite-junit.xml": b"tampered"},
                         fixture_only=True)

    def test_native_workflow_permission_and_artifact_contract(self):
        checker = ROOT / ".github/scripts/verify-workflow-policy.py"
        spec = importlib.util.spec_from_file_location("phase28_workflow_policy", checker)
        policy = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {spec.name: policy}):
            spec.loader.exec_module(policy)

        def validate(tree: dict) -> None:
            policy._check_ci_planning_lane("ci", tree)
            policy._check_hosted_ppu_suite(tree["jobs"]["native-linux"])

        baseline = policy.read_workflow(ROOT / ".github/workflows/ci.yml")
        validate(baseline)
        for condition in (
            policy.CI_PULL_REQUEST_FULL_CONDITION,
            policy.CI_PERF_GATE_CONDITION.replace(policy.CI_QUALIFICATION_PUSH, "github.event_name == 'push'"),
            policy.CI_PERF_GATE_CONDITION.replace("github.event_name == 'pull_request'", "false"),
        ):
            changed = copy.deepcopy(baseline)
            changed["jobs"]["native-linux"]["if"] = condition
            with self.subTest(condition=condition), self.assertRaisesRegex(policy.Reject, "exact approved PR/push guard"):
                validate(changed)
        for step_name, fields in (
            ("Require the full CTest run to pass", {"run": "true"}),
            ("Retain the Phase 28 native suite", {"name": "Abandon evidence upload"}),
            ("Record the Phase 28 native suite", {"continue-on-error": "true"}),
        ):
            changed = copy.deepcopy(baseline)
            step = next(step for step in changed["jobs"]["native-linux"]["steps"] if step.get("name") == step_name)
            step.update(fields)
            with self.subTest(step=step_name), self.assertRaises(policy.Reject):
                validate(changed)

    def test_performance_only_workflow_cannot_qualify(self):
        rev = "1" * 40
        records = hosted_control_records(rev)
        jobs = records["perf/workflow-jobs.json"]
        jobs["jobs"] = [job for job in jobs["jobs"] if job["name"] != "native-linux-x64"]
        jobs["total_count"] = len(jobs["jobs"])
        with self.assertRaisesRegex(report_checker.Reject, "native-linux"):
            report_checker.validate_hosted_workflow(records, rev)

    def test_git_porcelain_keeps_leading_dot_in_allowed_paths(self):
        outputs = (
            b" M .planning/config.json\n M .planning/state.json\n",
            b" M .planning/config.json\n M .planning/state.json\n M tests/source.c\n",
        )
        completed = [subprocess.CompletedProcess(["git"], 0, stdout=raw, stderr=b"") for raw in outputs]
        with patch("subprocess.run", side_effect=completed):
            allowed = git_text("status", "--porcelain", "--untracked-files=all")
            unapproved = git_text("status", "--porcelain", "--untracked-files=all")
        self.assertEqual(unexpected_dirty_paths(allowed), [])
        self.assertEqual(unexpected_dirty_paths(unapproved), ["tests/source.c"])

    def test_nonempty_inventory_is_accepted(self):
        payload = {"tests": [{"name": name} for name in REQUIRED_TESTS]}
        self.assertEqual(set(validate_inventory(payload)), REQUIRED_TESTS)

    def test_incomplete_inventory_is_rejected(self):
        with self.assertRaisesRegex(QualificationError, "empty"):
            validate_inventory({"tests": []})

    def test_inventory_requires_each_named_test(self):
        with self.assertRaisesRegex(QualificationError, "required Phase 28 controls"):
            validate_inventory({"tests": [{"name": "one-test"}]})

    def test_inventory_rejects_duplicate_and_malformed_names(self):
        for payload in (
            {"tests": [{"name": "duplicate"}, {"name": "duplicate"}]},
            {"tests": [{"name": "ok"}, {}]},
        ):
            with self.subTest(payload=payload), self.assertRaises(QualificationError):
                validate_inventory(payload)

    def test_junit_must_cover_every_inventory_row(self):
        inventory = ["one", "two"]
        passing = b'<testsuite><testcase name="one" time="0.1"/><testcase name="two" time="0.2"/></testsuite>'
        self.assertEqual(len(validate_suite(inventory, parse_junit(passing))), 2)
        for raw in (
            b'<testsuite><testcase name="one"/><testcase name="two"><skipped/></testcase></testsuite>',
            b'<testsuite><testcase name="one"/><testcase name="other"/></testsuite>',
            b'<testsuite><testcase name="one"><failure/></testcase><testcase name="two"/></testsuite>',
        ):
            with self.subTest(raw=raw), self.assertRaises(QualificationError):
                validate_suite(inventory, parse_junit(raw))

    def test_shimmed_complete_suite_is_control_only(self):
        rev = "1" * 40
        names = sorted(REQUIRED_TESTS)
        results = [{"name": name, "status": "pass", "elapsed_seconds": 0.01, "exit_status": 0}
                   for name in names]
        process = {"exit_status": 0, "timed_out": False, "cleanup_verified": True,
                   "unexpected_process_group_survivor": False,
                   "elapsed_seconds": 0.01, "command": ["synthetic-control"], "log": "control.log"}
        receipt = {
            "schema": SCHEMA, "status": "pass", "revision": rev, "report_blob": "a" * 40,
            "deadline_seconds": DEADLINE_SECONDS, "cleanup_status": True,
            "suite_command": SUITE_COMMAND, "suite_inventory": names, "suite_results": results,
            "processes": {name: dict(process) for name in
                          ("qualification-check", "configure", "build", "inventory", "suite")},
            "build_identity": {"source_revision": rev, "synthetic": True,
                               "attempt": 1, "retry_policy": "none"},
            "synthetic_notice": "synthetic self-test only",
        }
        self.assertIs(validate_suite_receipt(receipt, rev, allow_synthetic=True), receipt)
        with self.assertRaisesRegex(QualificationError, "synthetic suite evidence"):
            validate_suite_receipt(receipt, rev)

    def test_artifact_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="gbb-ppu-artifact-") as temporary:
            root = Path(temporary).resolve(strict=True)
            oversized = root / "oversized.json"
            oversized.write_bytes(b"123456")
            with self.assertRaisesRegex(QualificationError, "byte bound"):
                read_bounded_file(oversized, 5, "self-test artifact")
            with self.assertRaisesRegex(QualificationError, "safe relative path"):
                safe_relative_file(root, "../outside.json")
            if os.name == "nt":
                return
            outside = root.parent / (root.name + "-outside")
            outside.mkdir()
            try:
                (outside / "payload.json").write_text("{}", encoding="utf-8")
                (root / "linked").symlink_to(outside, target_is_directory=True)
                with self.assertRaisesRegex(QualificationError, "traverses a symlink"):
                    safe_relative_file(root, "linked/payload.json")
                with self.assertRaisesRegex(QualificationError, "contains a symlink"):
                    prepare_artifact_output(root, "linked/new.json")
            finally:
                (outside / "payload.json").unlink(missing_ok=True)
                outside.rmdir()

    def test_filtered_suite_commands_are_rejected(self):
        command = SUITE_COMMAND.copy()
        command.extend(["-R", "only-one-test"])
        with self.assertRaisesRegex(QualificationError, "filters"):
            validate_suite_command(command)

    def test_hosted_workflow_bindings(self):
        rev = "1" * 40
        records = hosted_control_records(rev)
        artifact_rows = report_checker.validate_hosted_workflow(records, rev)
        self.assertEqual(set(artifact_rows), {"ppu-qualification-suite", "perf-gate"})
        run, attempt, workflow, jobs, checks, artifacts = report_checker.HOSTED_API_FILES
        for path, key, replacement in (
            (run, "repository", {"full_name": "unrelated/fork", "id": 2}),
            (run, "head_sha", "0" * 40), (run, "head_branch", "main"), (run, "event", "pull_request"),
            (run, "conclusion", "failure"), (attempt, "run_attempt", 2),
            (workflow, "id", 0), (workflow, "path", ".github/workflows/other.yml"),
            (jobs, "total_count", 999), (checks, "check_runs", []), (artifacts, "artifacts", []),
        ):
            changed = json.loads(json.dumps(records))
            changed[path][key] = replacement
            with self.subTest(path=path, key=key), self.assertRaises(report_checker.Reject):
                report_checker.validate_hosted_workflow(changed, rev)

        for section, selection, field, value in (
            (jobs, "jobs", "conclusion", "skipped"), (jobs, "jobs", "run_attempt", 2),
            (jobs, "jobs", "check_run_url", "https://example.org/2"), (jobs, "jobs", "steps", []),
            (checks, "check_runs", "check_suite", {"id": 17}),
            (artifacts, "artifacts", "id", 0), (artifacts, "artifacts", "name", "perf-gate-123-2"),
            (artifacts, "artifacts", "archive_download_url", "https://example.org/77"),
        ):
            changed = json.loads(json.dumps(records))
            changed[section][selection][0][field] = value
            with self.subTest(section=section, field=field), self.assertRaises(report_checker.Reject):
                report_checker.validate_hosted_workflow(changed, rev)

    def test_workflow_and_explicit_job_attempts_must_be_integer_one(self):
        rev = "1" * 40
        records = hosted_control_records(rev)
        for invalid in (None, "1", True, 1.0, 2):
            changed = copy.deepcopy(records)
            changed["perf/workflow-jobs.json"]["jobs"][0]["run_attempt"] = invalid
            for retained, live in ((changed, records), (records, changed)):
                with self.subTest(invalid=invalid), self.assertRaisesRegex(report_checker.Reject, "job result or attempt"):
                    report_checker.match_hosted_workflow(retained, live, rev)
        for path in ("perf/workflow-run.json", "perf/workflow-attempt.json"):
            for invalid in (None, "1", True, 1.0, 2):
                changed = copy.deepcopy(records)
                if invalid is None:
                    del changed[path]["run_attempt"]
                else:
                    changed[path]["run_attempt"] = invalid
                for retained, live in ((changed, records), (records, changed)):
                    with self.subTest(path=path, invalid=invalid), self.assertRaisesRegex(
                            report_checker.Reject, "not the successful exact push"):
                        report_checker.match_hosted_workflow(retained, live, rev)

    def test_authenticated_hosted_api_readbacks_must_match(self):
        rev = "1" * 40
        records = hosted_control_records(rev)
        repo = "repos/szTheory/gabbaboy"
        run = f"{repo}/actions/runs/123"
        endpoints = (
            "user", run, f"{run}/attempts/1", f"{repo}/actions/workflows/ci.yml",
            f"{run}/attempts/1/jobs?per_page=100",
            f"{repo}/check-suites/789/check-runs?filter=all&per_page=100",
            f"{run}/artifacts?per_page=100",
        )
        responses = [{"id": 42}, *(records[path] for path in report_checker.HOSTED_API_FILES)]
        with patch.object(report_checker, "github_api_read", side_effect=responses) as api:
            live = report_checker.read_authenticated_hosted_workflow(records, rev)
        self.assertEqual([call.args[0] for call in api.call_args_list], list(endpoints))
        self.assertEqual(set(report_checker.match_hosted_workflow(records, live, rev)),
                         {"ppu-qualification-suite", "perf-gate"})

        without_job_attempt = copy.deepcopy(records)
        del without_job_attempt["perf/workflow-jobs.json"]["jobs"][0]["run_attempt"]
        replies = [{"id": 42}, *(without_job_attempt[path] for path in report_checker.HOSTED_API_FILES)]
        with patch.object(report_checker, "github_api_read", side_effect=replies) as api:
            live_without_attempt = report_checker.read_authenticated_hosted_workflow(records, rev)
        self.assertEqual(api.call_args_list[4].args[0], f"{run}/attempts/1/jobs?per_page=100")
        self.assertEqual(report_checker.match_hosted_workflow(records, live_without_attempt, rev),
                         report_checker.match_hosted_workflow(without_job_attempt, live, rev))

        # Each edit keeps the standalone readback structurally valid.
        for section, path, collection, field, value in (
            ("jobs", "perf/workflow-jobs.json", "jobs", "id", 707),
            ("checks", "perf/workflow-checks.json", "check_runs", "app", {"slug": "github-actions", "id": 27}),
            ("artifacts", "perf/workflow-artifacts.json", "artifacts", "digest", "sha256:" + "a" * 64),
        ):
            changed = copy.deepcopy(records)
            changed[path][collection][0][field] = value
            report_checker.validate_hosted_workflow(changed, rev)
            with self.subTest(section=section), self.assertRaisesRegex(
                    report_checker.Reject, f"retained hosted {section} differ"):
                report_checker.match_hosted_workflow(changed, live, rev)

        stale = copy.deepcopy(records)
        stale["perf/workflow-run.json"]["head_sha"] = "2" * 40
        with self.assertRaisesRegex(report_checker.Reject, "not the successful exact push"):
            report_checker.match_hosted_workflow(records, stale, rev)

        with patch.object(report_checker, "github_api_read", return_value={}), \
                self.assertRaisesRegex(report_checker.Reject, "did not identify"):
            report_checker.read_authenticated_hosted_workflow(records, rev)
        with patch.object(report_checker, "github_api_read", side_effect=report_checker.Reject("unavailable")), \
                self.assertRaisesRegex(report_checker.Reject, "unavailable"):
            report_checker.read_authenticated_hosted_workflow(records, rev)

    def test_github_api_transport_is_bounded_and_omits_cli_diagnostics(self):
        spawn = subprocess.Popen
        gh_arguments = [
            "gh", "api", "--hostname", "github.com", "--method", "GET",
            "--header", "Accept: application/vnd.github+json", "user",
        ]

        with patch.object(report_checker.subprocess, "Popen", side_effect=FileNotFoundError), \
                self.assertRaisesRegex(report_checker.Reject, "requires the local gh CLI"):
            report_checker.github_api_read("user")

        for script, expected in (
            ('print("{\\"id\\": 42}")', None),
            ('import sys; print("private diagnostic", file=sys.stderr); sys.exit(1)', "read failed"),
            ('print("private malformed response")', "was malformed"),
            ('print("a" * 100)', "exceeded its bounds"),
            ('import time; time.sleep(60)', "exceeded its bounds"),
        ):
            def fake_gh(command, **kwargs):
                self.assertEqual(command, gh_arguments)
                self.assertEqual(kwargs["stderr"], subprocess.DEVNULL)
                self.assertEqual(kwargs["env"]["GH_PROMPT_DISABLED"], "1")
                self.assertNotIn("GH_DEBUG", kwargs["env"])
                return spawn([sys.executable, "-I", "-c", script], **kwargs)

            with self.subTest(expected=expected), patch.object(report_checker.subprocess, "Popen", side_effect=fake_gh), \
                    patch.object(report_checker, "MAX_RECEIPT_BYTES", 64), \
                    patch.object(report_checker, "GITHUB_REQUEST_SECONDS", 0.5), \
                    patch.dict(os.environ, {"GH_DEBUG": "api"}):
                if expected is None:
                    self.assertEqual(report_checker.github_api_read("user"), {"id": 42})
                else:
                    with self.assertRaisesRegex(report_checker.Reject, expected) as failure:
                        report_checker.github_api_read("user")
                    self.assertNotIn("private", str(failure.exception))

    def test_hosted_bytes_must_match_artifact_id(self):
        data = pack_originals({"suite-receipt.json": b'{"fixture":true}', "suite-originals.cms": b"fixture"})
        row = {"size_in_bytes": len(data), "digest": "sha256:" + sha256(data)}
        paths = report_checker.HOSTED_SUITE_PUBLIC_FILES
        self.assertEqual(report_checker.validate_hosted_archive(data, row, paths)["suite-originals.cms"], b"fixture")
        with self.assertRaisesRegex(report_checker.Reject, "exact Actions artifact"):
            report_checker.validate_hosted_archive(data[:-1] + b"?", row, paths)
        unsafe = pack_originals({"../suite-receipt.json": b"data", "suite-originals.cms": b"fixture"})
        with self.assertRaisesRegex(report_checker.Reject, "unexpected"):
            report_checker.read_hosted_members(unsafe, paths)

    def test_legacy_cost_uses_actual_run_attempt_field(self):
        rev = "1" * 40
        run = {"id": 123}
        supplemental = {"workflow_run_id": "123", "workflow_attempt": "1", "source_revision": rev}
        legacy = {"run_id": 123, "run_attempt": 1, "source_sha": rev}
        validate_cost_workflow_bindings(legacy, supplemental, run, rev)
        for changed in ({**legacy, "run_attempt": 2}, {"run_id": 123, "attempt": 1, "source_sha": rev}):
            with self.assertRaisesRegex(QualificationError, "legacy receipt run/attempt"):
                validate_cost_workflow_bindings(changed, supplemental, run, rev)

    def test_process_deadline_terminates_its_owned_group(self):
        if os.name != "posix":
            self.assertFalse(process_passed({"exit_status": 124, "timed_out": True,
                                             "cleanup_verified": True,
                                             "unexpected_process_group_survivor": False}))
            return
        with tempfile.TemporaryDirectory(prefix="gbb-ppu-qualification-") as temporary:
            log = Path(temporary) / "sleep.log"
            row = run_process([sys.executable, "-c", "import time; time.sleep(10)"], cwd=ROOT,
                              deadline=time.monotonic() + CLEANUP_RESERVE_SECONDS + 0.3, log_path=log)
            self.assertTrue(row["timed_out"])
            self.assertTrue(row["cleanup_verified"])

    def test_success_with_unexpected_child_is_rejected(self):
        row = {"exit_status": 0, "timed_out": False, "cleanup_verified": True,
               "unexpected_process_group_survivor": True}
        self.assertFalse(process_passed(row))


def self_test() -> int:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(QualificationDriverTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        return 1
    print(f"qualification controls pass positives=2 controls={result.testsRun - 2}")
    return 0


def self_test_envelope() -> int:
    with tempfile.TemporaryDirectory(prefix="gbb-ppu-suite-envelope-") as scratch:
        cert = Path(scratch) / "recipient.pem"
        key = Path(scratch) / "private.pem"
        subprocess.run(
            ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj",
             "/CN=GabbaBoy test evidence/", "-keyout", str(key), "-out", str(cert)],
            capture_output=True, timeout=30, check=True,
        )
        originals = {"suite-inventory.json": b"exact private path /home/test/runner\n",
                     "suite-junit.xml": b"exact private path /home/test/result\n"}
        data = pack_originals(originals)
        sealed = cms_suite(data, cert.read_bytes())
        require(b"/home/test/" not in sealed and
                report_checker.read_hosted_members(cms_suite(sealed, cert.read_bytes(), key), set(originals)) == originals,
                "authenticated transport failed to preserve the exact originals")
        tampered = sealed[:-1] + bytes([sealed[-1] ^ 1])
        try:
            cms_suite(tampered, cert.read_bytes(), key)
        except QualificationError:
            pass
        else:
            raise QualificationError("authenticated transport accepted a tampered ciphertext")
    print("hosted suite envelope preserved exact originals and refused modified ciphertext")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--self-test-hosted-envelope", action="store_true")
    modes.add_argument("--run-suite", action="store_true")
    modes.add_argument("--record-hosted-suite", action="store_true")
    modes.add_argument("--assemble", action="store_true")
    parser.add_argument("--rev")
    parser.add_argument("--artifact-dir", type=Path, default=Path("build/phase28/qualification"))
    parser.add_argument("--performance-artifact-dir", type=Path)
    parser.add_argument("--suite-artifact-dir", type=Path)
    parser.add_argument("--suite-private-key", type=Path,
                        default=Path("build/phase28/qualification-hosted-key/private.pem"))
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if args.self_test_hosted_envelope:
            return self_test_envelope()
        if not args.rev:
            parser.error("suite collection and assembly require --rev FULL_SHA")
        artifact_dir = args.artifact_dir if args.artifact_dir.is_absolute() else ROOT / args.artifact_dir
        if args.run_suite:
            return run_suite(args.rev, artifact_dir)
        if args.record_hosted_suite:
            return record_hosted_suite(args.rev, artifact_dir)
        if args.performance_artifact_dir is None or args.suite_artifact_dir is None:
            parser.error("--assemble requires --performance-artifact-dir and --suite-artifact-dir")
        return assemble(args.rev, artifact_dir, args.suite_artifact_dir,
                        args.performance_artifact_dir, ROOT / args.suite_private_key)
    except (QualificationError, report_checker.Reject, OSError, subprocess.SubprocessError, UnicodeError,
            json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        print(f"ppu-qualification rejected: {str(error)[:800]}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
