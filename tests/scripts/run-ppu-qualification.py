#!/usr/bin/env python3
"""Collect the exact-head Phase 28 integrated suite and assemble CI evidence."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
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
from pathlib import Path, PurePosixPath
from typing import Any, Callable


ROOT = Path(__file__).resolve().parents[2]
REPORT = ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md"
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


def validate_workflow_run(data: object, rev: str) -> dict[str, Any]:
    required = {"run_id", "run_attempt", "head_sha", "head_branch", "event", "status", "conclusion",
                "path", "artifact_name", "artifact_id"}
    if not isinstance(data, dict) or not required.issubset(data):
        raise QualificationError("Linux workflow provenance is incomplete")
    run_id = str(data["run_id"])
    attempt = str(data["run_attempt"])
    if not run_id.isdigit() or not attempt.isdigit() or int(run_id) <= 0 or int(attempt) <= 0:
        raise QualificationError("Linux workflow run/attempt identity is invalid")
    if data["head_sha"] != rev:
        raise QualificationError("Linux workflow run is for a different source revision")
    if data["event"] != "push" or data["status"] != "completed" or data["conclusion"] != "success":
        raise QualificationError("Linux workflow is not a successful completed exact-branch push run")
    if data["head_branch"] != QUALIFICATION_BRANCH:
        raise QualificationError("Linux workflow push is not from the approved Phase 28 qualification branch")
    if data["path"] != ".github/workflows/ci.yml":
        raise QualificationError("Linux workflow is not the existing ci.yml perf-gate run")
    if data["artifact_name"] != f"perf-gate-{run_id}-{attempt}" or not str(data["artifact_id"]).isdigit():
        raise QualificationError("Linux perf artifact does not match the exact workflow run/attempt")
    if data.get("synthetic") is not False or data.get("provenance") != "github-actions-api":
        raise QualificationError("synthetic or unproven workflow metadata cannot qualify")
    checks = data.get("checks")
    jobs = data.get("jobs")
    if not isinstance(checks, list) or not checks or not isinstance(jobs, list) or not jobs:
        raise QualificationError("Linux workflow check/job provenance is missing")
    if not any(isinstance(row, dict) and row.get("name") == "perf-gate" for row in jobs):
        raise QualificationError("Linux workflow provenance omits the actual perf-gate job")
    for row in checks + jobs:
        if (not isinstance(row, dict) or row.get("status") != "completed" or
                row.get("conclusion") != "success" or row.get("head_sha") != rev):
            raise QualificationError("Linux workflow contains a failed, skipped, or stale check/job")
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


def ctest_names_from_results(rows: list[dict[str, Any]]) -> set[str]:
    return {row.get("name") for row in rows if isinstance(row, dict) and row.get("status") == "pass"}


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


def expected_final_files(root: Path, performance_dir: Path, run: dict[str, Any]) -> list[str]:
    perf_root = performance_dir.resolve(strict=True)
    require(ROOT == perf_root or ROOT in perf_root.parents,
            "--performance-artifact-dir must remain inside the repository")
    paths = [
        "suite-inventory.json", "suite-junit.xml", "qualification-check.log",
        "configure.log", "build.log", "inventory.log", "suite.log",
        "reports/state-fetch-forks.json", "reports/state-fetch-omission-controls.json",
        "reports/cgb-ppu-current.json",
        "perf/workflow-run.json", "perf/perf-gate-receipt.json",
        "perf/phase28/perf/legacy-perf-gate-receipt.json",
        "perf/phase28/perf/ppu-cost-receipt.json",
        "perf/phase28/perf/cachegrind.ir.1.out", "perf/phase28/perf/cachegrind.ir.2.out",
    ]
    # Preserve the complete raw perf-gate response and requested/consumed probe output.
    for relative in (
        "perf/phase28/perf/probe-validate.stdout.txt",
        "perf/phase28/perf/probe-measure.1.stdout.txt",
        "perf/phase28/perf/probe-measure.2.stdout.txt",
    ):
        if (root / relative).is_file():
            paths.append(relative)
    return paths


def copy_perf_artifacts(performance_dir: Path, artifact_dir: Path) -> None:
    """Normalize the Actions artifact's common build/ prefix to durable paths."""
    performance_dir = checked_artifact_root(performance_dir, create=False)
    mappings = {
        "perf-gate-receipt.json": "perf/perf-gate-receipt.json",
        "phase28/perf/legacy-perf-gate-receipt.json": "perf/phase28/perf/legacy-perf-gate-receipt.json",
        "phase28/perf/ppu-cost-receipt.json": "perf/phase28/perf/ppu-cost-receipt.json",
        "phase28/perf/cachegrind.ir.1.out": "perf/phase28/perf/cachegrind.ir.1.out",
        "phase28/perf/cachegrind.ir.2.out": "perf/phase28/perf/cachegrind.ir.2.out",
        "phase28/perf/probe-validate.stdout.txt": "perf/phase28/perf/probe-validate.stdout.txt",
        "phase28/perf/probe-measure.1.stdout.txt": "perf/phase28/perf/probe-measure.1.stdout.txt",
        "phase28/perf/probe-measure.2.stdout.txt": "perf/phase28/perf/probe-measure.2.stdout.txt",
    }
    for source_rel, target_rel in mappings.items():
        candidates = [source_rel]
        if source_rel.startswith("phase28/") or source_rel == "perf-gate-receipt.json":
            candidates.append("build/" + source_rel)
        raw = None
        for candidate in candidates:
            source = performance_dir.joinpath(*PurePosixPath(candidate).parts)
            if source.exists() or source.is_symlink():
                raw = safe_relative_file(performance_dir, candidate, MAX_RAW_FILE_BYTES)[1]
                break
        if raw is not None:
            require(len(raw) <= MAX_RAW_FILE_BYTES, f"performance artifact exceeds its byte bound: {source_rel}")
            write_artifact_bytes(artifact_dir, target_rel, raw)


def assemble(rev: str, artifact_dir: Path, performance_dir: Path) -> int:
    rev = validate_revision(rev)
    verify_inputs_clean(rev)
    artifact_dir = checked_artifact_root(artifact_dir, create=False)
    suite = validate_suite_receipt(read_json(artifact_dir / "suite-receipt.json", "suite receipt"), rev)
    names = suite["suite_inventory"]
    results = suite["suite_results"]

    performance_dir = checked_artifact_root(performance_dir, create=False)
    require(not (artifact_dir / "final-receipt.json").exists(),
            "final receipt already exists; retries and evidence overwrite are disabled")
    if performance_dir != artifact_dir / "perf":
        copy_perf_artifacts(performance_dir, artifact_dir)
    workflow = validate_workflow_run(read_json(artifact_dir / "perf/workflow-run.json", "GitHub workflow provenance"), rev)
    perf = artifact_dir / "perf/phase28/perf"
    legacy_path = "perf/perf-gate-receipt.json"
    supplemental_path = "perf/phase28/perf/ppu-cost-receipt.json"
    legacy_raw = safe_relative_file(artifact_dir, legacy_path, MAX_JSON_BYTES)[1]
    supplemental_raw = safe_relative_file(artifact_dir, supplemental_path, MAX_JSON_BYTES)[1]
    legacy = json.loads(legacy_raw)
    supplemental = json.loads(supplemental_raw)
    require(isinstance(legacy, dict) and isinstance(supplemental, dict), "CI performance receipts must be objects")
    require(str(legacy.get("run_id")) == str(workflow["run_id"]) and
            str(legacy.get("attempt")) == str(workflow["run_attempt"]),
            "legacy receipt run/attempt differs from exact GitHub workflow response")
    require(str(supplemental.get("workflow_run_id")) == str(workflow["run_id"]) and
            str(supplemental.get("workflow_attempt")) == str(workflow["run_attempt"]),
            "supplemental receipt run/attempt differs from exact GitHub workflow response")
    require(supplemental.get("revision") == rev, "supplemental cost receipt is for a different source revision")

    inventory_raw = safe_relative_file(artifact_dir, "suite-inventory.json")[1]
    junit_raw = safe_relative_file(artifact_dir, "suite-junit.xml", MAX_XML_BYTES)[1]
    parsed_inventory = validate_inventory(json.loads(inventory_raw))
    parsed_results = validate_suite(parsed_inventory, parse_junit(junit_raw))
    require(parsed_inventory == names and parsed_results == results,
            "saved suite inventory/results differ from the passing suite receipt")
    report_blob = git_text("rev-parse", f"{rev}:{REPORT}")
    require(suite.get("report_blob") == report_blob, "suite report blob differs from frozen source")
    suite_identity = suite.get("build_identity")
    expected_tree = git_text("rev-parse", f"{rev}^{{tree}}")
    require(isinstance(suite_identity, dict) and suite_identity.get("source_revision") == rev and
            suite_identity.get("source_tree_digest") == expected_tree and
            suite_identity.get("report_blob") == report_blob and
            suite_identity.get("suite_command") == SUITE_COMMAND and
            suite_identity.get("inventory_command") == INVENTORY_COMMAND and
            suite_identity.get("attempt") == 1 and suite_identity.get("retry_policy") == "none" and
            suite_identity.get("deadline_seconds") == DEADLINE_SECONDS and
            suite_identity.get("synthetic") is False,
            "suite build identity differs from the exact frozen source or bounded command")
    report = report_record(rev)
    report_digest = report.get("source_tree_digest")
    require(isinstance(report_digest, str) and HEX64.fullmatch(report_digest),
            "frozen report source digest is missing or malformed")

    continuation_tests = ["state_fetch_forks", "state_fetch_omission_controls"]
    cgb_tests = ["cgb_ppu_boundary", "cgb_ppu_boundary_controls"]
    passing = ctest_names_from_results(results)
    continuation = [{"name": case, "status": "pass", "exit_status": 0,
                     "ctest_names": continuation_tests} for case in CONTINUATION_CASES]
    cgb = [{"name": mode, "status": "pass", "exit_status": 0, "ctest_names": cgb_tests} for mode in CGB_MODES]
    require(set(continuation_tests + cgb_tests + list(REQUIRED_TESTS)) <= passing,
            "suite does not prove all continuation, CGB, and Phase 28 control tests passed")
    raw_paths = ["suite-receipt.json", *expected_final_files(artifact_dir, performance_dir, workflow)]
    hashes = file_hashes(artifact_dir, raw_paths)
    receipt = {
        "final_revision": rev,
        "report_blob": report_blob,
        "source_tree_digest": report_digest,
        "build_identity": {**suite["build_identity"], "suite_receipt_sha256": sha256(
                           read_bounded_file(artifact_dir / "suite-receipt.json", MAX_JSON_BYTES, "suite receipt")),
                           "deadline_seconds": DEADLINE_SECONDS,
                           "run_started_at": suite["started_at"], "run_finished_at": suite["finished_at"]},
        "suite_inventory": names,
        "suite_results": results,
        "continuation_results": continuation,
        "cgb_results": cgb,
        "legacy_perf_receipt": {"status": "pass", "path": legacy_path,
                                 "sha256": sha256(legacy_raw), "workflow_run": "perf/workflow-run.json",
                                 "run_id": str(workflow["run_id"]), "attempt": str(workflow["run_attempt"])},
        "supplemental_perf_receipt": {"status": "pass", "path": supplemental_path,
                                      "sha256": sha256(supplemental_raw),
                                      "workflow_run_id": str(workflow["run_id"]),
                                      "workflow_attempt": str(workflow["run_attempt"])},
        "raw_artifact_hashes": hashes,
        "process_statuses": suite["process_statuses"],
        "cleanup_status": "clean" if suite["cleanup_status"] is True else "unclean",
    }
    receipt_path = artifact_dir / "final-receipt.json"
    write_json_atomic(receipt_path, receipt)
    command = [sys.executable, "-I", str(ROOT / REPORT_CHECKER), "--check-final", "--rev", rev,
               "--receipt", str(receipt_path), "--artifact-dir", str(artifact_dir)]
    result = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=45, check=False, env=os.environ.copy())
    if result.returncode != 0:
        raise QualificationError("independent final receipt validation failed: " +
                                 (result.stderr.decode("utf-8", "replace")[-1000:]))
    print(result.stdout.decode("utf-8", "replace").strip())
    print(f"ppu-qualification assembled actual-linux-cost run={workflow['run_id']} attempt={workflow['run_attempt']} rev={rev}")
    return 0


class QualificationDriverTests(unittest.TestCase):
    def test_performance_only_workflow_cannot_qualify(self):
        rev = "1" * 40
        data = {"run_id": "123", "run_attempt": "1", "head_sha": rev,
                "head_branch": QUALIFICATION_BRANCH,
                "event": "push", "status": "completed", "conclusion": "success",
                "path": ".github/workflows/ci.yml",
                "artifact_name": "perf-gate-123-1", "artifact_id": "7",
                "synthetic": False, "provenance": "github-actions-api",
                "checks": [{"name": "perf-gate", "status": "completed", "conclusion": "success", "head_sha": rev}],
                "jobs": [{"name": "perf-gate", "status": "completed", "conclusion": "success", "head_sha": rev}]}
        with self.assertRaisesRegex(QualificationError, "native-linux"):
            validate_workflow_run(data, rev)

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
        with tempfile.TemporaryDirectory(prefix="gbb-ppu-artifact-", dir=ROOT / "build") as temporary:
            root = Path(temporary)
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

    def test_stale_and_synthetic_workflow_evidence_is_rejected(self):
        with self.assertRaisesRegex(QualificationError, "different source revision"):
            validate_workflow_run({"run_id": "1", "run_attempt": "1", "head_sha": "0" * 40,
                                   "head_branch": QUALIFICATION_BRANCH,
                                   "event": "push", "status": "completed", "conclusion": "success",
                                   "path": ".github/workflows/ci.yml",
                                   "artifact_name": "perf-gate-1-1", "artifact_id": "7",
                                   "checks": [{"conclusion": "success"}], "jobs": [{"conclusion": "success"}]},
                                  "1" * 40)
        with self.assertRaisesRegex(QualificationError, "exact-branch push run"):
            validate_workflow_run({"run_id": "1", "run_attempt": "1", "head_sha": "1" * 40,
                                   "head_branch": QUALIFICATION_BRANCH,
                                   "event": "pull_request", "status": "completed", "conclusion": "success",
                                   "path": ".github/workflows/ci.yml",
                                   "artifact_name": "perf-gate-1-1", "artifact_id": "7",
                                   "synthetic": False, "provenance": "github-actions-api",
                                   "checks": [{"conclusion": "success"}], "jobs": [{"name": "perf-gate"}]},
                                  "1" * 40)
        with self.assertRaisesRegex(QualificationError, "not a successful"):
            validate_workflow_run({"run_id": "1", "run_attempt": "1", "head_sha": "1" * 40,
                                   "head_branch": QUALIFICATION_BRANCH,
                                   "event": "push", "status": "completed", "conclusion": "failure",
                                   "path": ".github/workflows/ci.yml",
                                   "artifact_name": "perf-gate-1-1", "artifact_id": "7",
                                   "synthetic": False, "provenance": "github-actions-api",
                                   "checks": [{"conclusion": "success"}], "jobs": [{"conclusion": "success"}]},
                                  "1" * 40)

    def test_synthetic_workflow_metadata_is_rejected(self):
        with self.assertRaisesRegex(QualificationError, "synthetic or unproven"):
            validate_workflow_run({"run_id": "1", "run_attempt": "1", "head_sha": "1" * 40,
                                   "head_branch": QUALIFICATION_BRANCH,
                                   "event": "push", "status": "completed", "conclusion": "success",
                                   "path": ".github/workflows/ci.yml",
                                   "artifact_name": "perf-gate-1-1", "artifact_id": "7",
                                   "synthetic": True, "provenance": "self-test",
                                   "checks": [{"conclusion": "success"}], "jobs": [{"conclusion": "success"}]},
                                  "1" * 40)

    def test_exact_successful_workflow_provenance_is_accepted(self):
        rev = "1" * 40
        data = {"run_id": "123", "run_attempt": "2", "head_sha": rev,
                "head_branch": QUALIFICATION_BRANCH,
                "event": "push", "status": "completed", "conclusion": "success",
                "path": ".github/workflows/ci.yml",
                "artifact_name": "perf-gate-123-2", "artifact_id": "7",
                "synthetic": False, "provenance": "github-actions-api",
                "checks": [{"name": "ci", "status": "completed", "conclusion": "success", "head_sha": rev}],
                "jobs": [{"name": "perf-gate", "status": "completed", "conclusion": "success", "head_sha": rev}]}
        self.assertEqual(validate_workflow_run(data, rev), data)

    def test_wrong_push_branch_is_rejected(self):
        data = {"run_id": "123", "run_attempt": "1", "head_sha": "1" * 40,
                "head_branch": "main", "event": "push", "status": "completed", "conclusion": "success",
                "path": ".github/workflows/ci.yml",
                "artifact_name": "perf-gate-123-1", "artifact_id": "7",
                "synthetic": False, "provenance": "github-actions-api",
                "checks": [{"name": "ci", "status": "completed", "conclusion": "success", "head_sha": "1" * 40}],
                "jobs": [{"name": "perf-gate", "status": "completed", "conclusion": "success", "head_sha": "1" * 40}]}
        with self.assertRaisesRegex(QualificationError, "approved Phase 28 qualification branch"):
            validate_workflow_run(data, "1" * 40)

    def test_wrong_workflow_path_is_rejected(self):
        data = {"run_id": "123", "run_attempt": "1", "head_sha": "1" * 40,
                "head_branch": QUALIFICATION_BRANCH, "event": "push", "status": "completed",
                "conclusion": "success", "path": ".github/workflows/other.yml",
                "artifact_name": "perf-gate-123-1", "artifact_id": "7",
                "synthetic": False, "provenance": "github-actions-api",
                "checks": [{"name": "ci", "status": "completed", "conclusion": "success", "head_sha": "1" * 40}],
                "jobs": [{"name": "perf-gate", "status": "completed", "conclusion": "success", "head_sha": "1" * 40}]}
        with self.assertRaisesRegex(QualificationError, "existing ci.yml perf-gate run"):
            validate_workflow_run(data, "1" * 40)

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--run-suite", action="store_true")
    modes.add_argument("--assemble", action="store_true")
    parser.add_argument("--rev")
    parser.add_argument("--artifact-dir", type=Path, default=Path("build/phase28/qualification"))
    parser.add_argument("--performance-artifact-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if not args.rev:
            parser.error("--run-suite and --assemble require --rev FULL_SHA")
        artifact_dir = args.artifact_dir if args.artifact_dir.is_absolute() else ROOT / args.artifact_dir
        if args.run_suite:
            return run_suite(args.rev, artifact_dir)
        if args.performance_artifact_dir is None:
            parser.error("--assemble requires --performance-artifact-dir")
        performance_dir = args.performance_artifact_dir
        if not performance_dir.is_absolute():
            performance_dir = ROOT / performance_dir
        return assemble(args.rev, artifact_dir, performance_dir)
    except (QualificationError, OSError, subprocess.SubprocessError, UnicodeDecodeError,
            json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        print(f"ppu-qualification rejected: {str(error)[:800]}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
