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
import stat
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
NATIVE_DIAGNOSTICS_SCHEMA = "gabbaboy.ppu-qualification-native-diagnostics.v1"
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
MAX_DIAGNOSTIC_LOG_BYTES = 64 * 1024 * 1024
DIAGNOSTICS_PUBLIC_FILES = {"diagnostics.json", "diagnostics-originals.cms"}
DIAGNOSTIC_FORBIDDEN_TEXT = re.compile(
    rb"/Users/|/home/|/tmp/|/private/var/|/var/folders/|"
    rb"[A-Za-z]:[\\/]+Users[\\/]|GITHUB_WORKSPACE|RUNNER_TEMP|"
    rb"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|BEGIN [A-Z ]*PRIVATE KEY"
)
DIAGNOSTIC_MEMBERS = {
    "suite-inventory.json": "build/phase28-installed-inventory.json",
    "suite-junit.xml": None,
    "dashboard-test-log.txt": None,
}
DIAGNOSTICS_MEMBER_ARCHIVE_NAMES = set(DIAGNOSTIC_MEMBERS)
NATIVE_DIAGNOSTIC_API_FILES = {
    "workflow-runs.json": "native-diagnostics/api/workflow-runs.json",
    "workflow-run.json": "native-diagnostics/api/workflow-run.json",
    "workflow-attempt.json": "native-diagnostics/api/workflow-attempt.json",
    "workflow.json": "native-diagnostics/api/workflow.json",
    "workflow-jobs.json": "native-diagnostics/api/workflow-jobs.json",
    "workflow-checks.json": "native-diagnostics/api/workflow-checks.json",
    "workflow-artifacts.json": "native-diagnostics/api/workflow-artifacts.json",
}
RECOVERY_KEY_RELATIVE_PATH = "build/phase28/qualification-recovery-key/private.pem"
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


def openssl_cms_available(certificate: bytes) -> bool:
    # Some platform builds ship an openssl whose CMS command cannot encrypt this
    # recipient (the macOS runner rejects the probe). The hosted qualification job
    # that produces and decrypts the suite is Linux, so the positive control runs
    # there; elsewhere the control proves the driver rejects instead of emitting
    # unencrypted originals. Probe with the real operation, not `-help`.
    try:
        return bool(cms_suite(b"gbb-cms-probe", certificate))
    except (QualificationError, OSError, subprocess.SubprocessError):
        return False


def collect_native_diagnostic_member(root: Path, archive_name: str, source_path: str | None,
                                     maximum: int, missing_reason: str = "missing-file") -> tuple[dict, bytes | None]:
    if source_path is None:
        return {"status": "missing", "archive_name": archive_name,
                "path": None, "reason": missing_reason}, None
    relative = PurePosixPath(source_path)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise QualificationError("native diagnostic source path is not a safe repository-relative path")
    target = root.joinpath(*relative.parts)
    cursor = root
    for part in relative.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise QualificationError(f"native diagnostic source is a symlink: {source_path}")
    if not target.exists():
        return {"status": "missing", "archive_name": archive_name,
                "path": source_path, "reason": missing_reason}, None
    _path, raw = safe_relative_file(root, source_path, maximum)
    return {"status": "present", "archive_name": archive_name, "path": source_path,
            "bytes": len(raw), "sha256": sha256(raw)}, raw


def parse_ctest_tag(raw: bytes) -> str:
    """Parse CTest's real TAG file: one timestamp line, then its model lines."""
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise QualificationError("CTest TAG is not ASCII") from None
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if (not lines or re.fullmatch(r"[0-9]{8}-[0-9]{4}", lines[0]) is None or
            any(line not in {"Experimental", "Nightly", "Continuous"} for line in lines[1:])):
        raise QualificationError("CTest TAG is not a timestamp followed by CTest model lines")
    try:
        dt.datetime.strptime(lines[0], "%Y%m%d-%H%M")
    except ValueError:
        raise QualificationError("CTest TAG is not a valid calendar timestamp") from None
    return lines[0]


def native_diagnostic_inputs(root: Path, nonce: str) -> tuple[dict[str, dict], dict[str, bytes]]:
    require(re.fullmatch(r"[0-9a-f]{32}", nonce or "") is not None,
            "native diagnostic CTest nonce is absent or invalid")
    root = Path(root).resolve(strict=True)
    paths = {
        "suite-inventory.json": DIAGNOSTIC_MEMBERS["suite-inventory.json"],
        "suite-junit.xml": f"build/cgb-corpus-ctest-{nonce}.xml",
    }
    members: dict[str, dict] = {}
    originals: dict[str, bytes] = {}
    for archive_name, source_path in paths.items():
        maximum = MAX_JSON_BYTES if archive_name == "suite-inventory.json" else MAX_XML_BYTES
        row, raw = collect_native_diagnostic_member(root, archive_name, source_path, maximum)
        members[archive_name] = row
        if raw is not None:
            originals[archive_name] = raw

    tag_path = "build/Testing/TAG"
    tag_row, tag_raw = collect_native_diagnostic_member(root, "ctest-tag", tag_path, 128)
    tag_value = None
    if tag_raw is not None:
        tag_value = parse_ctest_tag(tag_raw)
        tag_row = {"status": "present", "path": tag_path, "value": tag_value,
                   "bytes": len(tag_raw), "sha256": sha256(tag_raw)}
        log_path = f"build/Testing/Temporary/LastTest_{tag_value}.log"
        log_row, log_raw = collect_native_diagnostic_member(
            root, "dashboard-test-log.txt", log_path, MAX_DIAGNOSTIC_LOG_BYTES)
    else:
        tag_row = {"status": "missing", "path": tag_path, "reason": "missing-file"}
        log_path = None
        log_row, log_raw = collect_native_diagnostic_member(
            root, "dashboard-test-log.txt", None, MAX_DIAGNOSTIC_LOG_BYTES,
            missing_reason="tag-missing")
    members["dashboard-test-log.txt"] = log_row
    if log_raw is not None:
        originals["dashboard-test-log.txt"] = log_raw
    return {"members": members, "test_log_tag": tag_row,
            "test_log_path": log_path}, originals


def validate_native_diagnostics_payload(root: Path, manifest: object, cms_bytes: bytes,
                                        expected_rev: str, certificate: bytes,
                                        expected_nonce: str | None = None,
                                        expected_outcomes: dict[str, str] | None = None,
                                        check_local_sources: bool = True,
                                        expected_identity: dict[str, int] | None = None) -> dict:
    require(isinstance(manifest, dict) and set(manifest) == {
        "schema", "kind", "revision", "run_id", "attempt", "repository", "repository_id",
        "event", "branch", "workflow_ref", "job", "nonce", "outcomes",
        "certificate_sha256", "members", "test_log_tag", "test_log_path", "synthetic",
    }, "native diagnostic manifest has missing or unknown fields")
    encoded = (json.dumps(manifest, sort_keys=True, separators=(",", ":"))).encode("utf-8")
    require(DIAGNOSTIC_FORBIDDEN_TEXT.search(encoded) is None,
            "native diagnostic manifest contains private path or credential text")
    require(manifest.get("schema") == NATIVE_DIAGNOSTICS_SCHEMA and
            manifest.get("kind") == "failure-only" and manifest.get("synthetic") is False,
            "native diagnostic manifest is not the distinct failure-only schema")
    require(manifest.get("revision") == expected_rev and HEX40.fullmatch(expected_rev or "") is not None,
            "native diagnostic manifest is bound to a different source revision")
    require(type(manifest.get("run_id")) is int and manifest["run_id"] > 0 and
            type(manifest.get("attempt")) is int and manifest["attempt"] == 1,
            "native diagnostic manifest run or attempt is invalid")
    require(manifest.get("repository") == report_checker.QUALIFICATION_REPOSITORY and
            type(manifest.get("repository_id")) is int and manifest["repository_id"] > 0 and
            manifest.get("event") == "push" and manifest.get("branch") == QUALIFICATION_BRANCH and
            manifest.get("workflow_ref") ==
            f"{report_checker.QUALIFICATION_REPOSITORY}/{report_checker.QUALIFICATION_WORKFLOW}@refs/heads/{QUALIFICATION_BRANCH}" and
            manifest.get("job") == "native-linux",
            "native diagnostic manifest is outside the fixed Phase 28 workflow")
    if expected_identity is not None:
        require(all(type(expected_identity.get(key)) is int and
                    type(manifest.get(key)) is int and manifest[key] == expected_identity[key]
                    for key in ("run_id", "repository_id", "attempt")),
                "native diagnostic manifest identity differs from authenticated Actions readback")
    nonce = manifest.get("nonce")
    require(isinstance(nonce, str) and re.fullmatch(r"[0-9a-f]{32}", nonce) is not None and
            (expected_nonce is None or nonce == expected_nonce),
            "native diagnostic manifest has a different or invalid CTest nonce")
    outcomes = manifest.get("outcomes")
    outcome_names = {"installed_inventory", "required_inventory", "full_ctest"}
    valid_outcomes = {"success", "failure", "cancelled", "skipped"}
    require(isinstance(outcomes, dict) and set(outcomes) == outcome_names and
            all(value in valid_outcomes for value in outcomes.values()) and
            any(value != "success" for value in outcomes.values()),
            "native diagnostic manifest is not bound to a failure outcome")
    if expected_outcomes is not None:
        require(outcomes == expected_outcomes,
                "native diagnostic outcomes differ from the observed workflow step results")
    require(manifest.get("certificate_sha256") == sha256(certificate),
            "native diagnostic recipient differs from the frozen workflow certificate")
    tag = manifest.get("test_log_tag")
    if not isinstance(tag, dict) or tag.get("status") not in {"present", "missing"}:
        raise QualificationError("native diagnostic test-log tag record is malformed")
    if tag["status"] == "present":
        require(set(tag) == {"status", "path", "value", "bytes", "sha256"} and
                tag.get("path") == "build/Testing/TAG" and
                isinstance(tag.get("value"), str) and
                re.fullmatch(r"[0-9]{8}-[0-9]{4}", tag["value"]) is not None and
                isinstance(tag.get("bytes"), int) and tag["bytes"] <= 128 and
                HEX64.fullmatch(tag.get("sha256", "")) is not None,
                "native diagnostic test-log tag record is invalid")
        if check_local_sources:
            _tag_path, tag_raw = safe_relative_file(root, tag["path"], 128)
            require(tag["bytes"] == len(tag_raw) and tag["sha256"] == sha256(tag_raw),
                    "native diagnostic CTest TAG differs from its retained source")
        expected_log_path = f"build/Testing/Temporary/LastTest_{tag['value']}.log"
        require(manifest.get("test_log_path") == expected_log_path,
                "native diagnostic dashboard log is not bound to the exact CTest TAG")
    else:
        require(set(tag) == {"status", "path", "reason"} and tag.get("path") == "build/Testing/TAG" and
                tag.get("reason") == "missing-file" and manifest.get("test_log_path") is None,
                "native diagnostic missing-tag record is invalid")

    members = manifest.get("members")
    require(isinstance(members, dict) and set(members) == set(DIAGNOSTICS_MEMBER_ARCHIVE_NAMES),
            "native diagnostic manifest does not list the exact original members")
    expected_paths = {
        "suite-inventory.json": "build/phase28-installed-inventory.json",
        "suite-junit.xml": f"build/cgb-corpus-ctest-{nonce}.xml",
        "dashboard-test-log.txt": manifest.get("test_log_path"),
    }
    present = set()
    for archive_name, record in members.items():
        require(isinstance(record, dict) and record.get("archive_name") == archive_name,
                "native diagnostic member identity is invalid")
        if record.get("status") == "present":
            require(set(record) == {"status", "archive_name", "path", "bytes", "sha256"} and
                    record.get("path") == expected_paths[archive_name] and
                    isinstance(record.get("bytes"), int) and 0 < record["bytes"] <= MAX_DIAGNOSTIC_LOG_BYTES and
                    HEX64.fullmatch(record.get("sha256", "")) is not None,
                    "native diagnostic present-member record is invalid")
            if check_local_sources:
                _path, raw = safe_relative_file(root, record["path"], MAX_DIAGNOSTIC_LOG_BYTES)
                require(record["bytes"] == len(raw) and record["sha256"] == sha256(raw),
                        "native diagnostic member digest differs from its exact original")
            present.add(archive_name)
        elif record.get("status") == "missing":
            require(set(record) == {"status", "archive_name", "path", "reason"} and
                    record.get("reason") in {"missing-file", "tag-missing"} and
                    record.get("path") == expected_paths[archive_name],
                    "native diagnostic missing-member record is invalid")
            if check_local_sources and record["path"] is not None:
                target = root.joinpath(*PurePosixPath(record["path"]).parts)
                require(not target.exists() and not target.is_symlink(),
                        "native diagnostic omitted an available original")
            elif record["path"] is None:
                require(record["reason"] == "tag-missing" and tag["status"] == "missing",
                        "native diagnostic omitted a dashboard log without a missing TAG")
        else:
            raise QualificationError("native diagnostic member status is invalid")
    require(bool(cms_bytes) and len(cms_bytes) <= MAX_RAW_FILE_BYTES,
            "native diagnostic CMS envelope is empty or exceeds its bound")
    return {"members": members, "present_members": present}


def diagnostic_outcomes_from_env(env: dict[str, str]) -> dict[str, str]:
    names = {
        "installed_inventory": "INSTALLED_INVENTORY_OUTCOME",
        "required_inventory": "REQUIRED_INVENTORY_OUTCOME",
        "full_ctest": "FULL_CTEST_OUTCOME",
    }
    values = {name: env.get(variable, "") for name, variable in names.items()}
    valid = {"success", "failure", "cancelled", "skipped"}
    require(all(value in valid for value in values.values()),
            "native diagnostic step outcomes are absent or invalid")
    require(any(value != "success" for value in values.values()),
            "native diagnostic recorder is restricted to failed qualification outcomes")
    return values


def build_native_diagnostics_payload(root: Path, rev: str, run_id: int, repository_id: int,
                                     nonce: str, outcomes: dict[str, str], certificate: bytes) -> tuple[dict, bytes]:
    inputs, originals = native_diagnostic_inputs(root, nonce)
    manifest = {
        "schema": NATIVE_DIAGNOSTICS_SCHEMA, "kind": "failure-only", "revision": rev,
        "run_id": run_id, "attempt": 1, "repository": report_checker.QUALIFICATION_REPOSITORY,
        "repository_id": repository_id, "event": "push", "branch": QUALIFICATION_BRANCH,
        "workflow_ref": f"{report_checker.QUALIFICATION_REPOSITORY}/{report_checker.QUALIFICATION_WORKFLOW}@refs/heads/{QUALIFICATION_BRANCH}",
        "job": "native-linux", "nonce": nonce, "outcomes": outcomes,
        "certificate_sha256": sha256(certificate), "members": inputs["members"],
        "test_log_tag": inputs["test_log_tag"], "test_log_path": inputs["test_log_path"],
        "synthetic": False,
    }
    archive = cms_suite(pack_originals(originals), certificate)
    validate_native_diagnostics_payload(root, manifest, archive, rev, certificate, nonce, outcomes)
    return manifest, archive


def record_hosted_diagnostics(rev: str, artifact_dir: Path, nonce: str) -> int:
    rev = validate_revision(rev)
    verify_inputs_clean(rev)
    env = os.environ
    repository = report_checker.QUALIFICATION_REPOSITORY
    workflow_ref = f"{repository}/{report_checker.QUALIFICATION_WORKFLOW}@refs/heads/{QUALIFICATION_BRANCH}"
    expected = {
        "GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "push", "GITHUB_REPOSITORY": repository,
        "GITHUB_SHA": rev, "GITHUB_WORKFLOW_SHA": rev, "GITHUB_WORKFLOW_REF": workflow_ref,
        "GITHUB_REF": f"refs/heads/{QUALIFICATION_BRANCH}", "GITHUB_JOB": "native-linux",
    }
    for name, value in expected.items():
        require(env.get(name) == value, f"native failure diagnostics are outside the fixed workflow: {name}")
    run_id = env.get("GITHUB_RUN_ID", "")
    attempt = env.get("GITHUB_RUN_ATTEMPT", "")
    repository_id = env.get("GITHUB_REPOSITORY_ID", "")
    require(re.fullmatch(r"[1-9][0-9]{0,19}", run_id) is not None and attempt == "1" and
            re.fullmatch(r"[1-9][0-9]{0,19}", repository_id) is not None,
            "native failure diagnostics run identity is invalid or not attempt 1")
    outcomes = diagnostic_outcomes_from_env(env)
    certificate = report_checker.certificate_from_workflow(ROOT, rev)
    require(env.get("GBB_PPU_SUITE_CERTIFICATE", "").encode("ascii") == certificate,
            "native diagnostic public recipient differs from the frozen workflow")
    manifest, archive = build_native_diagnostics_payload(
        ROOT, rev, int(run_id), int(repository_id), nonce, outcomes, certificate)
    artifact_dir = checked_artifact_root(artifact_dir, create=True)
    write_json_atomic(artifact_dir / "diagnostics.json", manifest)
    write_artifact_bytes(artifact_dir, "diagnostics-originals.cms", archive)
    present_count = sum(row.get("status") == "present" for row in manifest["members"].values())
    print(f"Phase 28 failure diagnostics retained originals={present_count}/3")
    return 0


def check_hosted_diagnostics(rev: str, artifact_dir: Path, nonce: str | None = None) -> int:
    rev = validate_revision(rev)
    certificate = report_checker.certificate_from_workflow(ROOT, rev)
    expected_outcomes = None
    if all(name in os.environ for name in (
            "INSTALLED_INVENTORY_OUTCOME", "REQUIRED_INVENTORY_OUTCOME", "FULL_CTEST_OUTCOME")):
        expected_outcomes = diagnostic_outcomes_from_env(os.environ)
    verified = validate_native_diagnostics_package(ROOT, artifact_dir, rev, certificate,
                                                   nonce, expected_outcomes)
    print(f"Phase 28 diagnostics privacy check pass originals={len(verified['present_members'])}/3")
    return 0


def validate_native_diagnostics_package(root: Path, artifact_dir: Path, rev: str,
                                        certificate: bytes, nonce: str | None = None,
                                        outcomes: dict[str, str] | None = None) -> dict:
    root_lexical = Path(os.path.abspath(str(root)))
    root_resolved = root_lexical.resolve(strict=True)
    candidate = Path(artifact_dir)
    if not candidate.is_absolute():
        candidate = root_lexical / candidate
    lexical = Path(os.path.abspath(str(candidate)))
    require(lexical == root_lexical or root_lexical in lexical.parents,
            "native diagnostic package must remain within the workspace")
    cursor = root_lexical
    for part in lexical.relative_to(root_lexical).parts:
        cursor = cursor / part
        require(not cursor.is_symlink(), "native diagnostic package path contains a symlink")
    package = lexical.resolve(strict=True)
    require(package == root_resolved or root_resolved in package.parents,
            "native diagnostic package resolves outside the workspace")
    require(package.is_dir() and {path.name for path in package.iterdir()} == DIAGNOSTICS_PUBLIC_FILES,
            "native diagnostic public package differs from its exact file allowlist")
    raw_manifest = read_bounded_file(package / "diagnostics.json", MAX_JSON_BYTES,
                                     "native diagnostic manifest")
    try:
        manifest = json.loads(raw_manifest)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise QualificationError("native diagnostic manifest is invalid JSON") from None
    cms_bytes = read_bounded_file(package / "diagnostics-originals.cms", MAX_RAW_FILE_BYTES,
                                  "native diagnostic encrypted originals")
    return validate_native_diagnostics_payload(root_resolved, manifest, cms_bytes, rev, certificate,
                                               expected_nonce=nonce, expected_outcomes=outcomes)


def git_result(root: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(["git", "-C", str(root), *args], stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        raise QualificationError("recovery key Git safety check failed") from None


def is_link_like(path: Path) -> bool:
    # On Windows an NTFS junction is a reparse point but not necessarily an
    # `islink` result, so every key-path component is checked for both.
    if os.name == "nt":
        try:
            info = os.lstat(path)
        except OSError:
            # A missing or unreadable component fails closed.
            return True
        return os.path.islink(path) or bool(
            getattr(info, "st_file_attributes", 0) &
            getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
    return path.is_symlink()


def validate_recovery_key(root: Path, rev: str, key_path: Path,
                          certificate: bytes | None = None) -> Path:
    root = Path(os.path.abspath(str(root)))
    require(root.is_dir() and not root.is_symlink(), "recovery key workspace root is invalid")
    expected = root / RECOVERY_KEY_RELATIVE_PATH
    candidate = Path(key_path)
    if not candidate.is_absolute():
        candidate = root / candidate
    key = Path(os.path.abspath(str(candidate)))
    require(key == expected, "recovery private key is outside its exact ignored path")
    cursor = root
    for part in PurePosixPath(RECOVERY_KEY_RELATIVE_PATH).parts:
        cursor = cursor / part
        require(not is_link_like(cursor), "recovery private key path contains a symlink")
    require(key.is_file(), "recovery private key is not a regular file")
    if os.name == "nt":
        # Windows has no POSIX owner/mode bits. The hosted Linux qualification job
        # enforces the exact 0600/0700 contract; here we still require real,
        # non-reparse directory and file entries so unsafe shapes are rejected.
        key_stat = os.lstat(key)
        require(stat.S_ISREG(key_stat.st_mode) and not os.path.islink(key) and
                not (getattr(key_stat, "st_file_attributes", 0) &
                     getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)),
                "recovery private key owner or mode is unsafe")
        parent_stat = os.lstat(key.parent)
        require(stat.S_ISDIR(parent_stat.st_mode) and not os.path.islink(key.parent) and
                not (getattr(parent_stat, "st_file_attributes", 0) &
                     getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)),
                "recovery private key directory owner or mode is unsafe")
    else:
        key_stat = key.stat()
        require(stat.S_IMODE(key_stat.st_mode) == 0o600 and key_stat.st_uid == os.geteuid(),
                "recovery private key owner or mode is unsafe")
        parent_stat = key.parent.stat()
        require(stat.S_IMODE(parent_stat.st_mode) == 0o700 and parent_stat.st_uid == os.geteuid(),
                "recovery private key directory owner or mode is unsafe")
    ignored = git_result(root, "check-ignore", "--quiet", "--", RECOVERY_KEY_RELATIVE_PATH)
    tracked = git_result(root, "ls-files", "--error-unmatch", "--", RECOVERY_KEY_RELATIVE_PATH)
    status = git_result(root, "status", "--porcelain", "--untracked-files=all", "--",
                        RECOVERY_KEY_RELATIVE_PATH)
    require(ignored.returncode == 0 and tracked.returncode != 0 and status.returncode == 0 and not status.stdout,
            "recovery private key must be ignored, untracked and absent from Git status")
    require(root / "build" in key.parents and
            root / "build/phase28/qualification-recovery" not in key.parents,
            "recovery private key must remain outside all retained artifact directories")
    certificate = certificate or report_checker.certificate_from_workflow(root, rev)
    require(certificate.startswith(b"-----BEGIN CERTIFICATE-----") and
            b"-----END CERTIFICATE-----" in certificate,
            "frozen workflow certificate is malformed")
    try:
        with tempfile.TemporaryDirectory(prefix="gbb-ppu-key-check-") as scratch:
            cert_path = Path(scratch) / "recipient.pem"
            cert_path.write_bytes(certificate)
            cert_key = subprocess.run(
                ["openssl", "x509", "-in", str(cert_path), "-pubkey", "-noout"],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=15, check=False)
            private_key = subprocess.run(
                ["openssl", "pkey", "-in", str(key), "-pubout"],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=15, check=False)
    except (OSError, subprocess.SubprocessError):
        raise QualificationError("OpenSSL could not validate the recovery key and frozen recipient") from None
    require(cert_key.returncode == 0 and private_key.returncode == 0 and
            cert_key.stdout.strip() == private_key.stdout.strip(),
            "recovery private key does not match the frozen workflow certificate")
    return key


def check_recovery_key(rev: str, key_path: Path) -> int:
    rev = validate_revision(rev)
    verify_inputs_clean(rev)
    validate_recovery_key(ROOT, rev, key_path)
    print("Phase 28 recovery key preflight pass; private key remains local and unread")
    return 0


def validate_native_diagnostics_workflow(records: dict[str, dict], rev: str) -> tuple[dict, dict]:
    names = {"workflow-runs", "workflow-run", "workflow-attempt", "workflow", "workflow-jobs",
             "workflow-checks", "workflow-artifacts"}
    require(set(records) == names, "native diagnostic API readbacks are incomplete")
    runs = records["workflow-runs"]
    rows = runs.get("workflow_runs")
    require(isinstance(rows, list) and len(rows) == runs.get("total_count") and
            all(isinstance(row, dict) for row in rows),
            "native diagnostic workflow-run listing is incomplete")
    candidates = [row for row in rows if row.get("head_sha") == rev and
                  row.get("head_branch") == QUALIFICATION_BRANCH and row.get("event") == "push" and
                  row.get("path") == report_checker.QUALIFICATION_WORKFLOW and
                  type(row.get("run_attempt")) is int and
                  row.get("run_attempt") == 1 and row.get("status") == "completed" and
                  isinstance(row.get("repository"), dict) and
                  row["repository"].get("full_name") == report_checker.QUALIFICATION_REPOSITORY]
    require(len(candidates) == 1,
            "native diagnostic workflow lookup did not identify one exact attempt-1 run")
    selected = candidates[0]
    run = records["workflow-run"]
    attempt = records["workflow-attempt"]
    run_id = selected.get("id")
    workflow_id = selected.get("workflow_id")
    repo = selected.get("repository", {})
    head_repo = selected.get("head_repository", {})
    require(report_checker.positive_id(run_id) and report_checker.positive_id(workflow_id) and
            report_checker.positive_id(repo.get("id")) and head_repo.get("id") == repo.get("id"),
            "native diagnostic exact run has invalid repository or workflow identity")
    expected_run = {
        "id": run_id, "workflow_id": workflow_id, "head_sha": rev,
        "head_branch": QUALIFICATION_BRANCH, "event": "push", "path": report_checker.QUALIFICATION_WORKFLOW,
        "run_attempt": 1, "status": "completed", "conclusion": "failure",
    }
    for row in (run, attempt):
        require(all(row.get(key) == value for key, value in expected_run.items()) and
                type(row.get("run_attempt")) is int and
                isinstance(row.get("repository"), dict) and row["repository"].get("id") == repo["id"] and
                row["repository"].get("full_name") == report_checker.QUALIFICATION_REPOSITORY and
                isinstance(row.get("head_repository"), dict) and row["head_repository"].get("id") == repo["id"],
                "native diagnostic API run or attempt is not the exact failed push")
    workflow = records["workflow"]
    require(workflow.get("id") == workflow_id and workflow.get("path") == report_checker.QUALIFICATION_WORKFLOW and
            workflow.get("name") == "ci" and workflow.get("state") == "active",
            "native diagnostic workflow definition differs from the approved CI workflow")

    jobs = records["workflow-jobs"].get("jobs")
    checks = records["workflow-checks"].get("check_runs")
    require(isinstance(jobs, list) and len(jobs) == records["workflow-jobs"].get("total_count") and
            isinstance(checks, list) and len(checks) == records["workflow-checks"].get("total_count") and
            all(isinstance(row, dict) for row in jobs + checks),
            "native diagnostic job/check readbacks are incomplete")
    native_jobs = [row for row in jobs if row.get("name") == "native-linux-x64"]
    require(len(native_jobs) == 1, "native diagnostic run has no unique native-linux job")
    native = native_jobs[0]
    require(report_checker.positive_id(native.get("id")) and native.get("run_id") == run_id and
            native.get("head_sha") == rev and native.get("status") == "completed" and
            native.get("conclusion") == "failure" and
            ("run_attempt" not in native or (type(native["run_attempt"]) is int and native["run_attempt"] == 1)),
            "native diagnostic run does not contain the failed exact-source native job")
    base_url = f"https://api.github.com/repos/{report_checker.QUALIFICATION_REPOSITORY}"
    matched_checks = [row for row in checks if row.get("url") == native.get("check_run_url")]
    require(len(matched_checks) == 1, "native diagnostic job has no unique matching check run")
    check = matched_checks[0]
    require(check.get("url") == f"{base_url}/check-runs/{check.get('id')}" and
            check.get("name") == "native-linux-x64" and check.get("head_sha") == rev and
            check.get("status") == "completed" and check.get("conclusion") == "failure" and
            isinstance(check.get("check_suite"), dict) and
            check["check_suite"].get("id") == run.get("check_suite_id") and
            isinstance(check.get("app"), dict) and check["app"].get("slug") == "github-actions",
            "native diagnostic check run differs from the failed Actions job")
    step_rows = native.get("steps")
    require(isinstance(step_rows, list) and all(isinstance(row, dict) for row in step_rows),
            "native diagnostic run has no step readback")
    step_map = {row.get("name"): row for row in step_rows if isinstance(row.get("name"), str)}
    required_steps = {
        "Capture installed CTest inventory for Phase 28",
        "Run the full CTest stream once",
        "Verify required test inventory from the same CTest output",
        "Record Phase 28 native failure diagnostics",
        "Verify privacy-safe Phase 28 failure diagnostics",
        "Retain Phase 28 native failure diagnostics",
        "Require the full CTest run to pass",
        "Require Phase 28 qualification inventory capture",
    }
    require(required_steps <= set(step_map) and
            all(step_map[name].get("status") == "completed" for name in required_steps),
            "native diagnostic workflow did not complete the source and artifact gates")
    attest_prefix = "Attest installed CTest inventory outcome: "
    attest_rows = [row for row in step_rows
                   if isinstance(row.get("name"), str) and row["name"].startswith(attest_prefix)]
    require(len(attest_rows) == 1, "native diagnostic has no unique installed-inventory outcome attestation")
    attest_row = attest_rows[0]
    installed_outcome = attest_row["name"][len(attest_prefix):]
    require(installed_outcome in {"success", "failure", "cancelled", "skipped"} and
            attest_row.get("status") == "completed" and
            attest_row.get("conclusion") == ("success" if installed_outcome == "success" else "failure"),
            "native diagnostic installed-inventory attestation differs from its exact outcome")
    capture_conclusion = step_map["Capture installed CTest inventory for Phase 28"].get("conclusion")
    expected_capture_conclusion = ("success" if installed_outcome in {"success", "failure"}
                                   else installed_outcome)
    require(capture_conclusion == expected_capture_conclusion,
            "native diagnostic installed-inventory outcome differs from its capture step")
    required_outcome = step_map["Verify required test inventory from the same CTest output"]["conclusion"]
    ctest_conclusion = step_map["Run the full CTest stream once"]["conclusion"]
    full_gate_conclusion = step_map["Require the full CTest run to pass"]["conclusion"]
    require(required_outcome in {"success", "failure", "cancelled", "skipped"} and
            ctest_conclusion in {"success", "cancelled", "skipped"} and
            full_gate_conclusion in {"success", "failure"},
            "native diagnostic outcome steps have invalid authenticated conclusions")
    if ctest_conclusion in {"cancelled", "skipped"}:
        require(full_gate_conclusion == "failure",
                "native diagnostic skipped or cancelled CTest lacks its failing required gate")
        full_ctest_outcome = ctest_conclusion
    else:
        full_ctest_outcome = full_gate_conclusion
    outcomes = {
        "installed_inventory": installed_outcome,
        "required_inventory": required_outcome,
        "full_ctest": full_ctest_outcome,
    }
    for name in ("Record Phase 28 native failure diagnostics",
                 "Verify privacy-safe Phase 28 failure diagnostics",
                 "Retain Phase 28 native failure diagnostics"):
        require(step_map[name].get("conclusion") == "success",
                "native diagnostic artifact was not recorded, privacy-checked and retained successfully")
    require(step_map["Require Phase 28 qualification inventory capture"].get("conclusion") == "failure",
            "native diagnostic run did not fail its explicit qualification outcome gate")

    artifacts = records["workflow-artifacts"]
    artifact_rows = artifacts.get("artifacts")
    require(isinstance(artifact_rows, list) and len(artifact_rows) == artifacts.get("total_count") and
            all(isinstance(row, dict) for row in artifact_rows),
            "native diagnostic artifact API readback is incomplete")
    artifact_name = f"ppu-qualification-native-diagnostics-{run_id}-1"
    matches = [row for row in artifact_rows if row.get("name") == artifact_name]
    require(len(matches) == 1, "native failure diagnostics artifact is missing or ambiguous")
    artifact = matches[0]
    require(report_checker.positive_id(artifact.get("id")) and
            report_checker.positive_id(artifact.get("size_in_bytes")) and
            re.fullmatch(r"sha256:[0-9a-f]{64}", str(artifact.get("digest"))) is not None and
            artifact.get("expired") is False and
            artifact.get("workflow_run") == {
                "id": run_id, "repository_id": repo["id"], "head_repository_id": repo["id"],
                "head_branch": QUALIFICATION_BRANCH, "head_sha": rev,
            } and artifact.get("archive_download_url") == f"{base_url}/actions/artifacts/{artifact['id']}/zip",
            "native diagnostic artifact identity differs from the exact failed Actions run")
    require(not any(row.get("name") == f"ppu-qualification-suite-{run_id}-1" for row in artifact_rows),
            "a failure-only diagnostics run cannot also retain a passing suite artifact")
    return artifact, {"run_id": run_id, "repository_id": repo["id"], "attempt": 1,
                      "native_steps": step_map, "outcomes": outcomes}


def github_api_download(endpoint: str) -> bytes:
    env = os.environ.copy()
    env.pop("GH_DEBUG", None)
    env["GH_PROMPT_DISABLED"] = "1"
    try:
        process = subprocess.Popen(
            ["gh", "api", "--hostname", "github.com", "--method", "GET",
             "--header", "Accept: application/vnd.github+json", endpoint],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            start_new_session=(os.name == "posix"))
    except OSError:
        raise QualificationError("authenticated GitHub artifact download requires the local gh CLI") from None
    data: list[bytes] = []
    read_error: list[OSError] = []
    deadline = time.monotonic() + report_checker.GITHUB_REQUEST_SECONDS

    def read_archive() -> None:
        output = bytearray()
        try:
            assert process.stdout is not None
            fd = process.stdout.fileno()
            while len(output) <= MAX_RAW_FILE_BYTES:
                chunk = os.read(fd, min(65536, MAX_RAW_FILE_BYTES + 1 - len(output)))
                if not chunk:
                    break
                output.extend(chunk)
            data.append(bytes(output))
        except OSError as error:
            read_error.append(error)

    reader = threading.Thread(target=read_archive, daemon=True)
    reader.start()
    reader.join(max(0, deadline - time.monotonic()))
    if reader.is_alive():
        if os.name == "posix":
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        else:
            process.kill()
        process.wait()
        raise QualificationError("authenticated GitHub artifact download exceeded its deadline")
    try:
        status = process.wait(timeout=max(0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
        raise QualificationError("authenticated GitHub artifact download exceeded its deadline") from None
    require(not read_error and len(data) == 1 and len(data[0]) <= MAX_RAW_FILE_BYTES,
            "authenticated GitHub artifact download exceeded its byte bound")
    require(status == 0 and data[0],
            "authenticated GitHub artifact download failed for the required Actions artifact")
    return data[0]


def read_authenticated_native_diagnostics(rev: str) -> dict[str, dict]:
    repository = report_checker.QUALIFICATION_REPOSITORY
    base = f"repos/{repository}"
    listing_path = (f"{base}/actions/workflows/ci.yml/runs?head_sha={rev}"
                    f"&branch={QUALIFICATION_BRANCH}&event=push&per_page=100")
    require(report_checker.positive_id(report_checker.github_api_read("user").get("id")),
            "authenticated GitHub API read did not identify the local gh account")
    runs = report_checker.github_api_read(listing_path)
    rows = runs.get("workflow_runs")
    candidates = [row for row in rows if isinstance(row, dict) and row.get("head_sha") == rev and
                  row.get("head_branch") == QUALIFICATION_BRANCH and row.get("event") == "push" and
                  row.get("path") == report_checker.QUALIFICATION_WORKFLOW and row.get("run_attempt") == 1]
    require(isinstance(rows, list) and len(rows) == runs.get("total_count") and len(candidates) == 1 and
            report_checker.positive_id(candidates[0].get("id")),
            "authenticated GitHub API did not identify one terminal Phase 28 attempt")
    selected = candidates[0]
    run_id = selected["id"]
    run_path = f"{base}/actions/runs/{run_id}"
    run = report_checker.github_api_read(run_path)
    suite_id = run.get("check_suite_id")
    require(run.get("id") == run_id and report_checker.positive_id(suite_id),
            "authenticated GitHub run readback differs from the selected run")
    return {
        "workflow-runs": runs,
        "workflow-run": run,
        "workflow-attempt": report_checker.github_api_read(f"{run_path}/attempts/1"),
        "workflow": report_checker.github_api_read(f"{base}/actions/workflows/ci.yml"),
        "workflow-jobs": report_checker.github_api_read(f"{run_path}/attempts/1/jobs?per_page=100"),
        "workflow-checks": report_checker.github_api_read(
            f"{base}/check-suites/{suite_id}/check-runs?filter=all&per_page=100"),
        "workflow-artifacts": report_checker.github_api_read(f"{run_path}/artifacts?per_page=100"),
    }


def ensure_private_directory(path: Path) -> None:
    require(not path.exists() and not path.is_symlink(),
            "refusing to overwrite existing native diagnostic evidence")
    path.mkdir(mode=0o700)
    if os.name == "nt":
        # Windows has no POSIX owner/mode bits and ignores mkdir(mode=...).
        # ACL privacy is enforced by the hosted Linux qualification job, not the
        # Windows self-test; here we still require a real, non-reparse directory.
        info = os.lstat(path)
        require(stat.S_ISDIR(info.st_mode) and not os.path.islink(path) and
                not (getattr(info, "st_file_attributes", 0) &
                     getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)),
                "native diagnostic evidence directory owner or mode is unsafe")
    else:
        mode = stat.S_IMODE(path.stat().st_mode)
        require(mode == 0o700 and path.stat().st_uid == os.geteuid(),
                "native diagnostic evidence directory owner or mode is unsafe")


def write_private_artifact_bytes(root: Path, relative: str, raw: bytes) -> Path:
    target = prepare_artifact_output(root, relative)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(target, flags, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError:
        raise QualificationError("could not retain private native diagnostic evidence") from None
    return target


def extract_hosted_diagnostics(rev: str, artifact_dir: Path, key_path: Path) -> int:
    rev = validate_revision(rev)
    verify_inputs_clean(rev)
    key = validate_recovery_key(ROOT, rev, key_path)
    artifact_dir = checked_artifact_root(artifact_dir, create=False)
    require(stat.S_IMODE(artifact_dir.stat().st_mode) & 0o077 == 0,
            "native diagnostic evidence root must be private")
    records = read_authenticated_native_diagnostics(rev)
    artifact, identity = validate_native_diagnostics_workflow(records, rev)
    api_base = f"repos/{report_checker.QUALIFICATION_REPOSITORY}"
    archive_bytes = github_api_download(f"{api_base}/actions/artifacts/{artifact['id']}/zip")
    certificate = report_checker.certificate_from_workflow(ROOT, rev)
    retain_decrypted_native_diagnostics(artifact_dir, rev, records, archive_bytes, certificate, key,
                                        identity=identity)
    return 0


def retain_decrypted_native_diagnostics(artifact_dir: Path, rev: str, records: dict[str, dict],
                                        archive_bytes: bytes, certificate: bytes, key: Path,
                                        identity: dict | None = None) -> dict:
    artifact, authenticated_identity = validate_native_diagnostics_workflow(records, rev)
    if identity is not None:
        require(identity == authenticated_identity,
                "native diagnostic authenticated identity changed before extraction")
    identity = authenticated_identity
    public_members = report_checker.validate_hosted_archive(
        archive_bytes, artifact, DIAGNOSTICS_PUBLIC_FILES)
    manifest = json.loads(public_members["diagnostics.json"])
    verified = validate_native_diagnostics_payload(
        ROOT, manifest, public_members["diagnostics-originals.cms"], rev, certificate,
        expected_outcomes=identity["outcomes"], check_local_sources=False,
        expected_identity={key: identity[key] for key in ("run_id", "repository_id", "attempt")})
    originals_plaintext = cms_suite(public_members["diagnostics-originals.cms"], certificate, key)
    present = verified["present_members"]
    originals = report_checker.read_hosted_members(originals_plaintext, present)
    expected_members = manifest["members"]
    require(set(originals) == present, "decrypted native diagnostic originals differ from the public member map")
    for name, raw in originals.items():
        row = expected_members[name]
        require(len(raw) == row["bytes"] and sha256(raw) == row["sha256"],
                f"decrypted native diagnostic original differs from its exact manifest digest: {name}")

    diag_dir = artifact_dir / "native-diagnostics"
    ensure_private_directory(diag_dir)
    api_dir = diag_dir / "api"
    ensure_private_directory(api_dir)
    for name, relative in NATIVE_DIAGNOSTIC_API_FILES.items():
        data = (json.dumps(records[name.removesuffix(".json")], sort_keys=True, indent=2) + "\n").encode("utf-8")
        write_private_artifact_bytes(api_dir, Path(relative).name, data)
    write_private_artifact_bytes(diag_dir, "artifact.zip", archive_bytes)
    write_private_artifact_bytes(diag_dir, "diagnostics.json", public_members["diagnostics.json"])
    originals_dir = diag_dir / "originals"
    ensure_private_directory(originals_dir)
    for name, raw in originals.items():
        write_private_artifact_bytes(originals_dir, name, raw)
    missing = sorted(set(DIAGNOSTICS_MEMBER_ARCHIVE_NAMES) - present)
    print(f"Phase 28 terminal diagnostics authenticated and decrypted originals={len(present)}/3 missing={len(missing)}")
    return manifest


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


def native_diagnostics_control_records(rev: str, archive_bytes: bytes,
                                       outcomes: dict[str, str]) -> dict[str, dict]:
    repository = report_checker.QUALIFICATION_REPOSITORY
    api = f"https://api.github.com/repos/{repository}"
    run = {
        "id": 123, "workflow_id": 456, "check_suite_id": 789, "run_attempt": 1,
        "head_sha": rev, "head_branch": QUALIFICATION_BRANCH, "event": "push",
        "path": report_checker.QUALIFICATION_WORKFLOW, "status": "completed", "conclusion": "failure",
        "repository": {"full_name": repository, "id": 2}, "head_repository": {"id": 2},
    }
    selected = dict(run)
    run_list = {"total_count": 1, "workflow_runs": [selected]}
    full_gate = "success" if outcomes["full_ctest"] == "success" else "failure"
    installed_outcome = outcomes["installed_inventory"]
    names = [
        "Capture installed CTest inventory for Phase 28",
        f"Attest installed CTest inventory outcome: {outcomes['installed_inventory']}",
        "Run the full CTest stream once",
        "Verify required test inventory from the same CTest output",
        "Record Phase 28 native failure diagnostics", "Verify privacy-safe Phase 28 failure diagnostics",
        "Retain Phase 28 native failure diagnostics", "Require the full CTest run to pass",
        "Require Phase 28 qualification inventory capture",
    ]
    conclusions = {
        "Capture installed CTest inventory for Phase 28": (
            "success" if installed_outcome in {"success", "failure"} else installed_outcome),
        f"Attest installed CTest inventory outcome: {outcomes['installed_inventory']}":
            "success" if outcomes["installed_inventory"] == "success" else "failure",
        "Run the full CTest stream once": (
            outcomes["full_ctest"] if outcomes["full_ctest"] in {"cancelled", "skipped"} else "success"),
        "Verify required test inventory from the same CTest output": outcomes["required_inventory"],
        "Record Phase 28 native failure diagnostics": "success",
        "Verify privacy-safe Phase 28 failure diagnostics": "success",
        "Retain Phase 28 native failure diagnostics": "success",
        "Require the full CTest run to pass": full_gate,
        "Require Phase 28 qualification inventory capture": "failure",
    }
    steps = [{"name": name, "status": "completed", "conclusion": conclusions.get(name, "success")}
             for name in names]
    check_url = f"{api}/check-runs/401"
    job = {"id": 301, "name": "native-linux-x64", "run_id": 123, "run_attempt": 1,
           "head_sha": rev, "status": "completed", "conclusion": "failure",
           "check_run_url": check_url, "steps": steps}
    check = {"id": 401, "name": "native-linux-x64", "head_sha": rev, "status": "completed",
             "conclusion": "failure", "url": check_url, "check_suite": {"id": 789},
             "app": {"slug": "github-actions"}}
    artifact_id = 501
    artifact = {
        "id": artifact_id, "name": "ppu-qualification-native-diagnostics-123-1",
        "size_in_bytes": len(archive_bytes), "digest": "sha256:" + sha256(archive_bytes), "expired": False,
        "archive_download_url": f"{api}/actions/artifacts/{artifact_id}/zip",
        "workflow_run": {"id": 123, "repository_id": 2, "head_repository_id": 2,
                          "head_branch": QUALIFICATION_BRANCH, "head_sha": rev},
    }
    return {
        "workflow-runs": run_list, "workflow-run": run, "workflow-attempt": dict(run),
        "workflow": {"id": 456, "name": "ci", "state": "active", "path": report_checker.QUALIFICATION_WORKFLOW},
        "workflow-jobs": {"total_count": 1, "jobs": [job]},
        "workflow-checks": {"total_count": 1, "check_runs": [check]},
        "workflow-artifacts": {"total_count": 1, "artifacts": [artifact]},
    }


class QualificationDriverTests(unittest.TestCase):
    def test_native_diagnostics_extraction_authenticates_and_retains_exact_originals(self):
        with tempfile.TemporaryDirectory(prefix="gbb-ppu-diagnostics-extract-") as scratch:
            scratch_root = Path(scratch)
            cert = scratch_root / "recipient.pem"
            key = scratch_root / "private.pem"
            subprocess.run(
                ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj",
                 "/CN=GabbaBoy Phase 28 diagnostics control", "-keyout", str(key), "-out", str(cert)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=30, check=True,
            )
            source = scratch_root / "source"
            (source / "build/Testing/Temporary").mkdir(parents=True)
            revision, nonce = "a" * 40, "b" * 32
            outcomes = {"installed_inventory": "success", "required_inventory": "failure",
                        "full_ctest": "failure"}
            inventory_raw = b'{"kind":"ctestInfo","tests":[{"name":"fixture"}]}\n'
            junit_raw = b"<testsuite tests='1'><testcase name='fixture'/></testsuite>\n"
            log_raw = b"CTest failure log with /home/runner/private paths\n"
            tag = "20261207-1200"
            (source / "build/phase28-installed-inventory.json").write_bytes(inventory_raw)
            (source / f"build/cgb-corpus-ctest-{nonce}.xml").write_bytes(junit_raw)
            (source / "build/Testing/TAG").write_text(tag + "\nExperimental\nExperimental\n", encoding="ascii")
            (source / f"build/Testing/Temporary/LastTest_{tag}.log").write_bytes(log_raw)
            if not openssl_cms_available(cert.read_bytes()):
                with self.assertRaisesRegex(QualificationError,
                                            "suite encryption/decryption failed"):
                    build_native_diagnostics_payload(
                        source, revision, 123, 2, nonce, outcomes, cert.read_bytes())
                return
            manifest, cms_bytes = build_native_diagnostics_payload(
                source, revision, 123, 2, nonce, outcomes, cert.read_bytes())
            archive = pack_originals({"diagnostics.json": json.dumps(manifest).encode(),
                                      "diagnostics-originals.cms": cms_bytes})
            records = native_diagnostics_control_records(revision, archive, outcomes)
            _, authenticated_identity = validate_native_diagnostics_workflow(records, revision)
            self.assertEqual(authenticated_identity["outcomes"], outcomes)
            skipped_outcomes = {"installed_inventory": "skipped", "required_inventory": "failure",
                                "full_ctest": "skipped"}
            skipped_manifest, skipped_cms = build_native_diagnostics_payload(
                source, revision, 123, 2, nonce, skipped_outcomes, cert.read_bytes())
            skipped_archive = pack_originals({
                "diagnostics.json": json.dumps(skipped_manifest).encode(),
                "diagnostics-originals.cms": skipped_cms,
            })
            skipped_records = native_diagnostics_control_records(revision, skipped_archive, skipped_outcomes)
            _, skipped_identity = validate_native_diagnostics_workflow(skipped_records, revision)
            self.assertEqual(skipped_identity["outcomes"], skipped_outcomes)

            mismatched_skip_records = copy.deepcopy(skipped_records)
            next(row for row in mismatched_skip_records["workflow-jobs"]["jobs"][0]["steps"]
                 if row["name"] == "Run the full CTest stream once")["conclusion"] = "success"
            rejected_skip_root = scratch_root / "rejected-skip-outcome"
            rejected_skip_root.mkdir(mode=0o700)
            with patch(__name__ + ".cms_suite") as decrypt:
                with self.assertRaisesRegex(
                        QualificationError, "outcomes differ from the observed workflow step results"):
                    retain_decrypted_native_diagnostics(
                        rejected_skip_root, revision, mismatched_skip_records, skipped_archive,
                        cert.read_bytes(), key)
                decrypt.assert_not_called()
            self.assertFalse((rejected_skip_root / "native-diagnostics").exists())

            evidence = scratch_root / "evidence"
            evidence.mkdir(mode=0o700)
            retained = retain_decrypted_native_diagnostics(evidence, revision, records, archive,
                                                           cert.read_bytes(), key,
                                                           identity=authenticated_identity)
            self.assertEqual(retained["members"], manifest["members"])
            native_root = evidence / "native-diagnostics"
            self.assertEqual((native_root / "artifact.zip").read_bytes(), archive)
            self.assertEqual((native_root / "diagnostics.json").read_bytes(),
                             json.dumps(manifest).encode())
            expected = {"suite-inventory.json": inventory_raw, "suite-junit.xml": junit_raw,
                        "dashboard-test-log.txt": log_raw}
            self.assertEqual({path.name: path.read_bytes() for path in (native_root / "originals").iterdir()}, expected)
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE((native_root / "originals").stat().st_mode), 0o700)
                self.assertTrue(all(stat.S_IMODE(path.stat().st_mode) == 0o600
                                    for path in (native_root / "originals").iterdir()))
            else:
                # Windows has no POSIX modes; the hosted Linux job enforces 0700/0600.
                # Keep an equivalent real-filesystem check without inventing mode bits.
                self.assertTrue((native_root / "originals").is_dir())
                self.assertTrue(all(path.is_file() for path in (native_root / "originals").iterdir()))

            def reject_manifest_change(change: dict, expected_message: str) -> None:
                changed_manifest = copy.deepcopy(manifest)
                changed_manifest.update(change)
                changed_archive = pack_originals({
                    "diagnostics.json": json.dumps(changed_manifest).encode(),
                    "diagnostics-originals.cms": cms_bytes,
                })
                changed_records = native_diagnostics_control_records(revision, changed_archive, outcomes)
                rejected = scratch_root / f"rejected-{len(list(scratch_root.glob('rejected-*')))}"
                rejected.mkdir(mode=0o700)
                with patch(__name__ + ".cms_suite") as decrypt:
                    with self.assertRaisesRegex(QualificationError, expected_message):
                        retain_decrypted_native_diagnostics(
                            rejected, revision, changed_records, changed_archive,
                            cert.read_bytes(), key)
                    decrypt.assert_not_called()
                self.assertFalse((rejected / "native-diagnostics").exists())

            for field, value in (("run_id", 124), ("repository_id", 3)):
                with self.subTest(manifest_identity=field):
                    reject_manifest_change(
                        {field: value}, "identity differs from authenticated Actions readback")
            with self.subTest(manifest_identity="attempt"):
                reject_manifest_change({"attempt": 2}, "run or attempt is invalid")
            with self.subTest(manifest_identity="boolean-attempt"):
                reject_manifest_change({"attempt": True}, "run or attempt is invalid")
            with self.subTest(manifest_outcome="installed_inventory"):
                reject_manifest_change(
                    {"outcomes": {**outcomes, "installed_inventory": "failure"}},
                    "outcomes differ from the observed workflow step results")

            endpoints = [
                "user", f"repos/{report_checker.QUALIFICATION_REPOSITORY}/actions/workflows/ci.yml/runs?head_sha={revision}"
                f"&branch={QUALIFICATION_BRANCH}&event=push&per_page=100",
                f"repos/{report_checker.QUALIFICATION_REPOSITORY}/actions/runs/123",
                f"repos/{report_checker.QUALIFICATION_REPOSITORY}/actions/runs/123/attempts/1",
                f"repos/{report_checker.QUALIFICATION_REPOSITORY}/actions/workflows/ci.yml",
                f"repos/{report_checker.QUALIFICATION_REPOSITORY}/actions/runs/123/attempts/1/jobs?per_page=100",
                f"repos/{report_checker.QUALIFICATION_REPOSITORY}/check-suites/789/check-runs?filter=all&per_page=100",
                f"repos/{report_checker.QUALIFICATION_REPOSITORY}/actions/runs/123/artifacts?per_page=100",
            ]
            responses = [{"id": 42}, records["workflow-runs"], records["workflow-run"],
                         records["workflow-attempt"], records["workflow"], records["workflow-jobs"],
                         records["workflow-checks"], records["workflow-artifacts"]]
            with patch.object(report_checker, "github_api_read", side_effect=responses) as api:
                readback = read_authenticated_native_diagnostics(revision)
            self.assertEqual([call.args[0] for call in api.call_args_list], endpoints)
            self.assertEqual(readback, records)

            for section, field, value in (("workflow-run", "head_branch", "main"),
                                          ("workflow-attempt", "run_attempt", 2)):
                changed = copy.deepcopy(records)
                changed[section][field] = value
                with self.subTest(section=section), self.assertRaisesRegex(
                        QualificationError, "exact failed push"):
                    validate_native_diagnostics_workflow(changed, revision)
            wrong_bytes = archive[:-1] + bytes([archive[-1] ^ 1])
            rejected_root = scratch_root / "rejected"
            rejected_root.mkdir(mode=0o700)
            with self.assertRaisesRegex(report_checker.Reject, "exact Actions artifact ID"):
                retain_decrypted_native_diagnostics(rejected_root, revision, records, wrong_bytes,
                                                    cert.read_bytes(), key)
            self.assertFalse((rejected_root / "native-diagnostics").exists())

            missing_source = scratch_root / "missing-source"
            (missing_source / "build").mkdir(parents=True)
            (missing_source / "build/phase28-installed-inventory.json").write_bytes(inventory_raw)
            missing_manifest, missing_cms = build_native_diagnostics_payload(
                missing_source, revision, 123, 2, nonce, outcomes, cert.read_bytes())
            missing_archive = pack_originals({
                "diagnostics.json": json.dumps(missing_manifest).encode(),
                "diagnostics-originals.cms": missing_cms,
            })
            missing_records = native_diagnostics_control_records(revision, missing_archive, outcomes)
            missing_evidence = scratch_root / "missing-evidence"
            missing_evidence.mkdir(mode=0o700)
            retain_decrypted_native_diagnostics(missing_evidence, revision, missing_records, missing_archive,
                                                cert.read_bytes(), key)
            self.assertEqual((missing_evidence / "native-diagnostics/originals/suite-inventory.json").read_bytes(),
                             inventory_raw)
            self.assertFalse((missing_evidence / "native-diagnostics/originals/suite-junit.xml").exists())

    def test_recovery_key_preflight_rejects_wrong_certificate_mode_and_path(self):
        with tempfile.TemporaryDirectory(prefix="gbb-ppu-key-preflight-") as scratch:
            repo = Path(scratch)
            subprocess.run(["git", "init", "-q", str(repo)], check=True, timeout=10)
            (repo / ".gitignore").write_text("build/\n", encoding="ascii")
            key_dir = repo / RECOVERY_KEY_RELATIVE_PATH
            key_dir.parent.mkdir(parents=True)
            key_dir.parent.chmod(0o700)
            key = key_dir
            cert = repo / "recipient.pem"
            subprocess.run(
                ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj",
                 "/CN=GabbaBoy Phase 28 key control", "-keyout", str(key), "-out", str(cert)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=30, check=True,
            )
            key.chmod(0o600)
            self.assertEqual(validate_recovery_key(repo, "a" * 40, key, cert.read_bytes()), key)
            wrong_cert = repo / "wrong-recipient.pem"
            wrong_key = repo / "wrong-private.pem"
            subprocess.run(
                ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj",
                 "/CN=GabbaBoy Phase 28 wrong key control", "-keyout", str(wrong_key), "-out", str(wrong_cert)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=30, check=True,
            )
            with self.assertRaisesRegex(QualificationError, "does not match"):
                validate_recovery_key(repo, "a" * 40, key, wrong_cert.read_bytes())
            if os.name != "nt":
                key.chmod(0o644)
                with self.assertRaisesRegex(QualificationError, "owner or mode"):
                    validate_recovery_key(repo, "a" * 40, key, cert.read_bytes())
            else:
                # Windows has no POSIX mode bits; the hosted Linux job enforces 0600.
                # Substitute a real Windows safety control: a directory where the key
                # must be a regular file is rejected.
                key.unlink()
                key.mkdir()
                try:
                    with self.assertRaisesRegex(QualificationError, "not a regular file"):
                        validate_recovery_key(repo, "a" * 40, key, cert.read_bytes())
                finally:
                    key.rmdir()
            with self.assertRaisesRegex(QualificationError, "outside its exact ignored path"):
                validate_recovery_key(repo, "a" * 40, wrong_key, cert.read_bytes())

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
            ("Capture installed CTest inventory for Phase 28", {"continue-on-error": "false"}),
            ("Attest installed CTest inventory outcome: ${{ steps.installed_inventory.outcome }}",
             {"run": "true"}),
            ("Record Phase 28 native failure diagnostics", {"if": "always()"}),
            ("Verify privacy-safe Phase 28 failure diagnostics", {"run": "true"}),
            ("Retain Phase 28 native failure diagnostics", {"with": {"path": "build/**"}}),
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
    try:
        require(parse_ctest_tag(b"20261209-0343\nExperimental\nExperimental\n") == "20261209-0343",
                "real CTest TAG shape was not parsed")
        for bad in (b"", b"20261209-0343\nBogus\n", b"not-a-tag\n"):
            try:
                parse_ctest_tag(bad)
            except QualificationError:
                continue
            raise QualificationError("malformed CTest TAG was accepted")
    except QualificationError as error:
        print(f"qualification controls failed: {error}")
        return 1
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
        nonce = "b" * 32
        revision = "a" * 40
        outcomes = {"installed_inventory": "success", "required_inventory": "failure",
                    "full_ctest": "failure"}
        fixture_root = Path(scratch) / "native-source"
        (fixture_root / "build/Testing/Temporary").mkdir(parents=True)
        inventory_raw = b'{"kind":"ctestInfo","tests":[]}\n'
        junit_raw = b"<testsuite tests='1'><testcase name='fixture'/></testsuite>\n"
        log_raw = b"CTest dashboard output includes /home/runner/private/build\n"
        tag_value = "20261207-1122"
        (fixture_root / "build/phase28-installed-inventory.json").write_bytes(inventory_raw)
        (fixture_root / f"build/cgb-corpus-ctest-{nonce}.xml").write_bytes(junit_raw)
        (fixture_root / "build/Testing/TAG").write_text(tag_value + "\nExperimental\nExperimental\n", encoding="ascii")
        (fixture_root / f"build/Testing/Temporary/LastTest_{tag_value}.log").write_bytes(log_raw)
        manifest, diagnostics_cms = build_native_diagnostics_payload(
            fixture_root, revision, 123, 456, nonce, outcomes, cert.read_bytes())
        decrypted = cms_suite(diagnostics_cms, cert.read_bytes(), key)
        diagnostic_originals = report_checker.read_hosted_members(
            decrypted, DIAGNOSTICS_MEMBER_ARCHIVE_NAMES)
        require(diagnostic_originals == {
            "suite-inventory.json": inventory_raw,
            "suite-junit.xml": junit_raw,
            "dashboard-test-log.txt": log_raw,
        }, "native failure diagnostics changed an original or exposed it outside CMS")
        package = fixture_root / "native-qualification"
        package.mkdir()
        write_json_atomic(package / "diagnostics.json", manifest)
        write_artifact_bytes(package, "diagnostics-originals.cms", diagnostics_cms)
        checked = validate_native_diagnostics_package(
            fixture_root, package, revision, cert.read_bytes(), nonce, outcomes)
        require(checked["present_members"] == DIAGNOSTICS_MEMBER_ARCHIVE_NAMES,
                "native diagnostics privacy check did not accept exact encrypted originals")

        bad_manifest = copy.deepcopy(manifest)
        bad_manifest["members"]["suite-inventory.json"]["path"] = "/home/private/inventory.json"
        (package / "diagnostics.json").write_text(json.dumps(bad_manifest), encoding="utf-8")
        try:
            validate_native_diagnostics_package(fixture_root, package, revision, cert.read_bytes(), nonce, outcomes)
        except QualificationError as error:
            require("private path or credential" in str(error),
                    "unsafe manifest path was refused for the wrong reason")
        else:
            raise QualificationError("native diagnostics privacy check accepted an absolute private path")
        (package / "diagnostics.json").write_text(json.dumps(manifest), encoding="utf-8")
        (package / "unexpected.txt").write_text("not allowlisted", encoding="utf-8")
        try:
            validate_native_diagnostics_package(fixture_root, package, revision, cert.read_bytes(), nonce, outcomes)
        except QualificationError as error:
            require("exact file allowlist" in str(error),
                    "extra public file was refused for the wrong reason")
        else:
            raise QualificationError("native diagnostics privacy check accepted an extra public file")

        missing_root = Path(scratch) / "missing-source"
        (missing_root / "build").mkdir(parents=True)
        (missing_root / "build/phase28-installed-inventory.json").write_bytes(inventory_raw)
        missing_manifest, missing_cms = build_native_diagnostics_payload(
            missing_root, revision, 124, 456, nonce, outcomes, cert.read_bytes())
        missing_inventory = missing_manifest["members"]["suite-junit.xml"]
        missing_tag = missing_manifest["test_log_tag"]
        present_missing_case = {name for name, record in missing_manifest["members"].items()
                                if record["status"] == "present"}
        missing_originals = report_checker.read_hosted_members(
            cms_suite(missing_cms, cert.read_bytes(), key), present_missing_case)
        require(missing_inventory == {
            "status": "missing", "archive_name": "suite-junit.xml",
            "path": f"build/cgb-corpus-ctest-{nonce}.xml", "reason": "missing-file",
        } and missing_tag["status"] == "missing" and
            set(missing_originals) == {"suite-inventory.json"},
            "native diagnostics did not mark unavailable original files explicitly")
        try:
            build_native_diagnostics_payload(
                missing_root, revision, 124, 456, nonce,
                {"installed_inventory": "success", "required_inventory": "success", "full_ctest": "success"},
                cert.read_bytes())
        except QualificationError as error:
            require("failure outcome" in str(error),
                    "diagnostic-as-success was rejected for the wrong reason")
        else:
            raise QualificationError("native diagnostics accepted an all-success outcome")
    print("hosted suite envelope and failure diagnostics preserve exact originals, mark missing members, and refuse unsafe public files")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--self-test-hosted-envelope", action="store_true")
    modes.add_argument("--run-suite", action="store_true")
    modes.add_argument("--record-hosted-suite", action="store_true")
    modes.add_argument("--record-hosted-diagnostics", action="store_true")
    modes.add_argument("--check-hosted-diagnostics", action="store_true")
    modes.add_argument("--extract-hosted-diagnostics", action="store_true")
    modes.add_argument("--check-recovery-key", action="store_true")
    modes.add_argument("--assemble", action="store_true")
    parser.add_argument("--rev")
    parser.add_argument("--nonce")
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
            parser.error("collection, key checks and assembly require --rev FULL_SHA")
        artifact_dir = args.artifact_dir if args.artifact_dir.is_absolute() else ROOT / args.artifact_dir
        if args.run_suite:
            return run_suite(args.rev, artifact_dir)
        if args.record_hosted_suite:
            return record_hosted_suite(args.rev, artifact_dir)
        if args.record_hosted_diagnostics:
            if not args.nonce:
                parser.error("--nonce is required for --record-hosted-diagnostics")
            return record_hosted_diagnostics(args.rev, artifact_dir, args.nonce)
        if args.check_hosted_diagnostics:
            if not args.nonce:
                parser.error("--nonce is required for --check-hosted-diagnostics")
            return check_hosted_diagnostics(args.rev, artifact_dir, args.nonce)
        if args.check_recovery_key:
            return check_recovery_key(args.rev, args.suite_private_key)
        if args.extract_hosted_diagnostics:
            return extract_hosted_diagnostics(args.rev, artifact_dir, args.suite_private_key)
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
