#!/usr/bin/env python3
"""Validate the immutable Phase 28 PPU report and its later measured receipt.

The contract mode checks claims and source identities only. The final mode also
requires a separate, exact-head receipt and its retained raw artifacts; neither
mode runs a corpus, suite, or profiler producer.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import datetime as dt
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
from typing import Any
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
PHASE = ".planning/phases/GB-28-continuation-performance-and-scope-qualification"
REPORT_PATH = f"{PHASE}/28-EVIDENCE.md"
RECEIPT_PATH = "build/phase28/qualification/final-receipt.json"
BASELINE_PATH = ".planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-BASELINE.json"
BASELINE_EVIDENCE_PATH = ".planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-EVIDENCE.md"
CORPUS_DOC_PATH = "docs/ppu-corpus.md"
UNRELEASED_DOC_PATH = "docs/support/unreleased.md"
SOURCE_CHECKER_PATH = "tests/scripts/verify-ppu-fixtures.py"
SUPPORT_CHECKER_PATH = "tests/scripts/verify-support-ledger.py"
MANIFEST_PATH = "fixtures/ppu/manifest.json"
SOURCES_PATH = "fixtures/ppu/SOURCES.md"
PRE_PHASE_REV = "2e74c7455af72b88eaa0729d2c0b461d5ad2e405"
QUALIFICATION_BRANCH = "gsd/phase-28-continuation-performance-and-scope-qualification"
QUALIFICATION_BASE_REV = "cd722b8e9b8fccdef1e4e196f0ceef12b020abbd"
PHASE25_SOURCE_REV = "9e7458fdf93b458786cc3b2abf35aa74cb0f75f1"
PHASE25_FIXTURE_SOURCE_REV = "31510e12eea6286d36eea060a6adde755e1067aa"
MAX_BLOB_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 32 * 1024 * 1024
MAX_REPORT_BYTES = 512 * 1024
MAX_RECEIPT_BYTES = 2 * 1024 * 1024
MAX_RAW_ARTIFACT_BYTES = 64 * 1024 * 1024
GIT_TIMEOUT = 10
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")

# This is the report's complete source/expectation boundary. It deliberately
# includes every phase-owned source, expectation, checker, test inventory,
# workflow/driver, corpus authority, and current support page used by the claims.
# Mutable GSD progress files are not evidence inputs: plan/phase bookkeeping
# changes them after this report is committed. The report and generated receipt
# are also excluded to avoid self-reference.
SOURCE_PATHS = tuple(sorted({
    ".github/ci-timeouts.json",
    ".github/scripts/verify-workflow-policy.py",
    ".github/workflows/ci.yml",
    ".planning/context/DECISIONS.md",
    ".planning/milestones/v0.4-REQUIREMENTS.md",
    ".planning/milestones/v0.4-ROADMAP.md",
    ".planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-BASELINE.json",
    ".planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-EVIDENCE.md",
    ".planning/phases/GB-27-window-and-object-timing/27-06-SUMMARY.md",
    ".planning/phases/GB-27-window-and-object-timing/27-EVIDENCE.md",
    ".planning/phases/GB-27-window-and-object-timing/27-VERIFICATION.md",
    f"{PHASE}/28-01-SUMMARY.md",
    f"{PHASE}/28-02-SUMMARY.md",
    f"{PHASE}/28-03-SUMMARY.md",
    f"{PHASE}/28-04-SUMMARY.md",
    f"{PHASE}/28-05-PLAN.md",
    f"{PHASE}/28-06-PLAN.md",
    "docs/ppu-corpus.md",
    "docs/state-format.md",
    "docs/support/unreleased.md",
    "docs/support/v0.4.0.md",
    "fixtures/ppu/SOURCES.md",
    "fixtures/ppu/history/phase25-original-nine-case-manifest.json",
    "fixtures/ppu/manifest.json",
    "include/gabbaboy/gabbaboy.h",
    "src/core/gabbaboy.c",
    "src/core/gabbaboy_test.h",
    "tests/CMakeLists.txt",
    "tests/baseline/perf-gate-v1.txt",
    "tests/data/cgb-ppu-baseline.json",
    "tests/data/ppu-cost-workload.json",
    "tests/data/state-compatibility.json",
    "tests/data/state-forks.json",
    "tests/expected-tests.txt",
    "tests/measure_core.c",
    "tests/measure_ppu.c",
    "tests/scripts/run-perf-gate.sh",
    "tests/scripts/run-ppu-cost.sh",
    "tests/scripts/run-ppu-qualification.py",
    "tests/scripts/verify-cgb-ppu-boundary.py",
    "tests/scripts/verify-perf-gate.py",
    "tests/scripts/verify-ppu-cost.py",
    "tests/scripts/verify-ppu-fixtures.py",
    "tests/scripts/verify-ppu-qualification.py",
    "tests/scripts/verify-state-contract.py",
    "tests/scripts/verify-state-forks.py",
    "tests/scripts/verify-state-pins.py",
    "tests/scripts/verify-support-ledger.py",
    "tests/test_cgb_ppu_boundary.c",
    "tests/test_ppu.c",
    "tests/test_ppu_corpus.c",
    "tests/test_state_codec.c",
    "tests/test_state_fork.c",
}))

REQUIRED_GROUPS = {
    "core": {"src/core/gabbaboy.c", "src/core/gabbaboy_test.h", "include/gabbaboy/gabbaboy.h"},
    "continuation": {"tests/test_state_fork.c", "tests/test_state_codec.c",
                     "tests/data/state-forks.json", "tests/scripts/verify-state-forks.py",
                     "tests/scripts/verify-state-pins.py"},
    "cgb": {"tests/test_cgb_ppu_boundary.c", "tests/data/cgb-ppu-baseline.json",
            "tests/scripts/verify-cgb-ppu-boundary.py"},
    "cost": {"tests/measure_ppu.c", "tests/data/ppu-cost-workload.json",
             "tests/scripts/verify-ppu-cost.py", "tests/scripts/run-ppu-cost.sh",
             "tests/scripts/run-perf-gate.sh", "tests/baseline/perf-gate-v1.txt",
             ".github/workflows/ci.yml", ".github/ci-timeouts.json"},
    "corpus": {BASELINE_PATH, BASELINE_EVIDENCE_PATH, SOURCE_CHECKER_PATH,
               MANIFEST_PATH, SOURCES_PATH, CORPUS_DOC_PATH},
    "support": {UNRELEASED_DOC_PATH, SUPPORT_CHECKER_PATH, "docs/support/v0.4.0.md"},
    "inventory": {"tests/CMakeLists.txt", "tests/expected-tests.txt"},
    "qualification": {"tests/scripts/run-ppu-qualification.py", "tests/scripts/verify-ppu-qualification.py",
                       "tests/CMakeLists.txt", "tests/expected-tests.txt"},
}

EXPECTED_CASES = (
    ("mooneye:acceptance/ppu/intr_2_mode3_timing.s", "timeout",
     "first result marker was absent within the half-dot cap"),
    ("mooneye:acceptance/ppu/intr_2_mode0_timing.s", "timeout",
     "first result marker was absent within the half-dot cap"),
    ("mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s", "fail",
     "first LD B,B marker reported the source failure signature"),
    ("mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s", "fail",
     "first LD B,B marker reported the source failure signature"),
)
EXCLUDED_CASES = (
    "mealybug:m3_bgp_change",
    "mealybug:m3_scx_low_3_bits",
    "mealybug:m3_lcdc_tile_sel_change",
    "mealybug:m3_window_timing_wx_0",
    "mealybug:m3_lcdc_obj_size_change_scx",
)
EXCLUSION_REASONS = (
    "Selected screenshot and embedded font redistribution rights remain unresolved.",
    "DMG-blob screenshot labels do not establish DMG-CPU-B applicability.",
)
EXPECTED_ORIGINS = {
    "mooneye": "author-attested source expectations; not a new hardware observation",
    "project_controls": "independently authored pixels, timestamps, and mutation controls",
    "continuation_guest": "guest-run witness proves the guest reached the cut",
    "continuation_seeded": "CRC-valid public-loader seed proves accepted-state continuation only",
    "cgb": "software regression against the pinned pre-change baseline only",
    "cost": "deterministic Cachegrind Ir observations; not host real-time speed",
}
EXPECTED_LIMITS = {
    "v04": "D-209 accepted gaps remain unchanged: seven requirements are Complete, FIXT-01 is Pending, Phase 24 Task 7 is incomplete, Phase 20/21/23.1 verification is stale, and D-103 exact-final-head verification remains unfulfilled.",
    "acid2": "The failed 19,840-pixel DMG-on-CGB Acid2 comparison remains unreplayed and its cause remains unproven.",
    "scope": "Evidence is software-only: it does not qualify a physical console, gameplay, perceptual output, broad compatibility, or CGB mode-3 timing.",
    "owner_action": "No owner gameplay, image-reading, or physical-hardware action is expected.",
}
EXPECTED_REQUIREMENTS = {
    "PPU-07": "28-01-SUMMARY.md",
    "PPU-08": "28-02-SUMMARY.md",
    "PPU-09": "28-04-SUMMARY.md",
    "PPU-10": "28-05-PLAN.md",
}
FINAL_RECEIPT_KEYS = {
    "final_revision", "report_blob", "source_tree_digest", "build_identity",
    "suite_inventory", "suite_results", "continuation_results", "cgb_results",
    "legacy_perf_receipt", "supplemental_perf_receipt", "raw_artifact_hashes",
    "process_statuses", "cleanup_status",
}
FINAL_RECEIPT_CONTRACT = {
    "status": "not-collected",
    "receipt_path": RECEIPT_PATH,
    "required_fields": sorted(FINAL_RECEIPT_KEYS),
    "exact_final_head": True,
    "suite": "complete configured unfiltered CTest inventory; one pass and exit 0 for every entry",
    "suite_artifacts": ["suite-inventory.json", "suite-junit.xml"],
    "suite_command": ["--preset", "phase1", "--output-on-failure", "--no-tests=error", "--parallel", "4",
                      "--output-junit", "build/phase28/qualification/suite-junit.xml"],
    "continuation_cases": ["background_fetch", "fifo_push", "window_restart", "object_fetch"],
    "continuation_origins": ["guest_reached", "public_loader_seeded"],
    "cgb_modes": ["cgb_native", "dmg_compatibility"],
    "legacy_cost": "actual unchanged legacy evaluator receipt with pass verdict",
    "supplemental_cost": "two actual raw Cachegrind Ir observations; evidence only, no new threshold",
    "raw_artifacts": "artifact-dir-relative paths with SHA-256 values checked against retained bytes",
    "legacy_receipt": "path, SHA-256, and exact workflow run/attempt response validated by verify-perf-gate.py",
    "supplemental_receipt": "path, SHA-256, run/attempt, and raw Ir files validated by verify-ppu-cost.py",
    "process_statuses": "every process exits 0 with no timeout or unexpected group survivor; one 600-second deadline",
    "cleanup_status": "owned processes and scratch resources verified clean",
    "contract_only_is_final_qualification": False,
    "next_plan_source_updates": [],
}
PROTECTED_V04_PREFIXES = (
    ".planning/milestones/v0.4",
    "docs/support/v0.4.0.md",
    "docs/release.md",
)
CONTRACT_TESTS = ("ppu_qualification_contract", "ppu_qualification_controls", "ppu_qualification_driver_controls")
REQUIRED_FINAL_TESTS = {
    *CONTRACT_TESTS,
    "state_fetch_forks", "state_fetch_omission_controls",
    "cgb_ppu_boundary", "cgb_ppu_boundary_controls",
}
REQUIRED_FETCH_FIXTURES = {
    "dmg_fetch_startup", "dmg_fetch_map_address", "dmg_fetch_low_address", "dmg_fetch_low_data",
    "dmg_fetch_high_address", "dmg_fetch_latched_window", "dmg_fetch_wrapped_ring_current",
    "dmg_fetch_seeded_push_current", "dmg_fetch_drain", "dmg_object_wait", "dmg_object_low_address",
    "dmg_object_low_data", "dmg_object_high_address", "dmg_object_high_data", "dmg_object_merge",
    "dmg_object_overlap", "dmg_window_history", "dmg_window_restart",
}


class Reject(ValueError):
    """A source, claim, or receipt contract failed closed."""


def read_bounded_file(path: Path, maximum: int, label: str) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise Reject(f"{label} is not a regular non-symlink file")
    if any(parent.is_symlink() for parent in path.parents):
        raise Reject(f"{label} path contains a symlinked directory")
    if path.stat().st_size > maximum:
        raise Reject(f"{label} exceeds its byte bound")
    try:
        with path.open("rb") as stream:
            raw = stream.read(maximum + 1)
    except OSError as error:
        raise Reject(f"{label} could not be read: {error}") from None
    if len(raw) > maximum:
        raise Reject(f"{label} exceeds its byte bound")
    return raw


def git_bytes(root: Path, args: list[str], data: bytes | None = None,
              limit: int = MAX_TOTAL_BYTES) -> bytes:
    try:
        result = subprocess.run(["git", *args], cwd=root, input=data,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=GIT_TIMEOUT, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        raise Reject(f"git read failed: {error}") from None
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace")[:200]
        raise Reject(f"git read failed: {detail}")
    if len(result.stdout) > limit:
        raise Reject(f"git output exceeds {limit} byte bound")
    return result.stdout


def resolved_revision(root: Path, value: str) -> str:
    if not HEX40.fullmatch(value or ""):
        raise Reject("--rev must be a full lowercase 40-character commit id")
    resolved = git_bytes(root, ["rev-parse", "--verify", f"{value}^{{commit}}"], limit=128)
    canonical = resolved.decode("ascii", "strict").strip()
    if canonical != value:
        raise Reject("--rev is not the canonical resolved commit id")
    return canonical


def tree_entries(root: Path, rev: str, paths: tuple[str, ...] | None = None,
                 *, skip_nonblobs: bool = False) -> dict[str, dict[str, str]]:
    command = ["ls-tree", "-r", "-z", "--full-tree", rev]
    if paths is not None:
        command += ["--", *[f":(literal){path}" for path in paths]]
    raw = git_bytes(root, command, limit=MAX_TOTAL_BYTES)
    found: dict[str, dict[str, str]] = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        try:
            metadata, path_raw = record.split(b"\t", 1)
            mode_raw, kind, oid_raw = metadata.split(b" ", 2)
            path = path_raw.decode("utf-8", "strict")
            mode = mode_raw.decode("ascii", "strict")
            kind_text = kind.decode("ascii", "strict")
            oid = oid_raw.decode("ascii", "strict")
        except (ValueError, UnicodeDecodeError):
            raise Reject("git tree entry is malformed or non-UTF-8") from None
        if kind_text != "blob" or mode not in ("100644", "100755") or not re.fullmatch(r"[0-9a-f]{40}", oid):
            if skip_nonblobs:
                continue
            raise Reject(f"source input is not a regular tracked blob: {path}")
        found[path] = {"mode": mode, "blob": oid}
    return found


def read_blob_batch(root: Path, entries: dict[str, dict[str, str]]) -> dict[str, bytes]:
    ordered = sorted(entries)
    request = b"".join((entries[path]["blob"] + "\n").encode("ascii") for path in ordered)
    raw = git_bytes(root, ["cat-file", "--batch"], data=request, limit=MAX_TOTAL_BYTES)
    result: dict[str, bytes] = {}
    offset = 0
    total = 0
    for path in ordered:
        line_end = raw.find(b"\n", offset)
        if line_end < 0:
            raise Reject(f"blob response header is missing: {path}")
        header = raw[offset:line_end].decode("ascii", "strict").split(" ")
        if len(header) != 3 or header[0] != entries[path]["blob"] or header[1] != "blob":
            raise Reject(f"blob identity/type differs: {path}")
        try:
            size = int(header[2])
        except ValueError:
            raise Reject(f"blob size is invalid: {path}") from None
        if size < 0 or size > MAX_BLOB_BYTES:
            raise Reject(f"source blob exceeds per-file bound: {path}")
        total += size
        if total > MAX_TOTAL_BYTES:
            raise Reject("source blobs exceed total byte bound")
        offset = line_end + 1
        end = offset + size
        if end >= len(raw) or raw[end:end + 1] != b"\n":
            raise Reject(f"blob bytes are truncated or malformed: {path}")
        result[path] = raw[offset:end]
        offset = end + 1
    if offset != len(raw):
        raise Reject("git returned unexpected trailing blob bytes")
    return result


def immutable_snapshot(root: Path, rev: str) -> dict[str, dict[str, Any]]:
    entries = tree_entries(root, rev, SOURCE_PATHS)
    missing = sorted(set(SOURCE_PATHS) - set(entries))
    if missing:
        raise Reject("canonical source allowlist contains missing tracked paths: " + ", ".join(missing[:4]))
    blobs = read_blob_batch(root, entries)
    return {path: {**entries[path], "raw": blobs[path]} for path in SOURCE_PATHS}


def working_snapshot(root: Path, base_rev: str) -> dict[str, dict[str, Any]]:
    entries = tree_entries(root, base_rev, SOURCE_PATHS)
    blobs = read_blob_batch(root, entries) if entries else {}
    snapshot = {path: {**entries[path], "raw": blobs[path]} for path in entries}
    for path in SOURCE_PATHS:
        target = root.joinpath(*PurePosixPath(path).parts)
        if not target.is_file():
            raise Reject(f"live source input is missing: {path}")
        raw = read_bounded_file(target, MAX_BLOB_BYTES, f"live source input {path}")
        mode = "100755" if os.access(target, os.X_OK) else "100644"
        oid = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
        snapshot[path] = {"mode": mode, "blob": oid, "raw": raw}
    return snapshot


def source_digest(snapshot: dict[str, dict[str, Any]]) -> str:
    if set(snapshot) != set(SOURCE_PATHS):
        raise Reject("source snapshot path set differs from checker-owned allowlist")
    if tuple(sorted(SOURCE_PATHS)) != SOURCE_PATHS or REPORT_PATH in SOURCE_PATHS or RECEIPT_PATH in SOURCE_PATHS:
        raise Reject("source allowlist is unsorted or includes report/receipt self-reference")
    for group, required in REQUIRED_GROUPS.items():
        missing = sorted(required - set(SOURCE_PATHS))
        if missing:
            raise Reject(f"checker-owned source allowlist omits {group} inputs: {', '.join(missing)}")
    rows = []
    for path in SOURCE_PATHS:
        row = snapshot[path]
        if row["mode"] not in ("100644", "100755") or not re.fullmatch(r"[0-9a-f]{40}", row["blob"]):
            raise Reject(f"source identity is malformed: {path}")
        rows.append(f"{path}\0{row['mode']}\0{row['blob']}\n")
    return hashlib.sha256("".join(rows).encode("utf-8")).hexdigest()


def decode_json(raw: bytes, where: str, limit: int = MAX_REPORT_BYTES) -> dict[str, Any]:
    if len(raw) > limit:
        raise Reject(f"{where} exceeds its byte bound")
    try:
        value = json.loads(raw.decode("utf-8", "strict"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Reject(f"{where} is not valid UTF-8 JSON") from None
    if not isinstance(value, dict):
        raise Reject(f"{where} must be an object")
    return value


def parse_report(raw: bytes) -> tuple[dict[str, Any], str]:
    if len(raw) > MAX_REPORT_BYTES:
        raise Reject("Phase 28 report exceeds its byte bound")
    try:
        markdown = raw.decode("utf-8", "strict")
    except UnicodeDecodeError:
        raise Reject("Phase 28 report is not valid UTF-8") from None
    matches = list(re.finditer(r"(?m)^```json\n(.*?)\n```\s*$", markdown, re.S))
    if len(matches) != 1:
        raise Reject("Phase 28 report must contain exactly one final JSON record")
    return decode_json(matches[0][1].encode("utf-8"), "Phase 28 report record"), markdown


def exact_case_rows(baseline: dict[str, Any]) -> list[dict[str, str]]:
    if baseline.get("schema_version") != 1:
        raise Reject("Phase 25 baseline schema differs")
    if (baseline.get("project_revision") != PHASE25_SOURCE_REV or
            baseline.get("source_revision") != PHASE25_FIXTURE_SOURCE_REV):
        raise Reject("Phase 25 historical implementation revision differs")
    core = baseline.get("core")
    if not isinstance(core, dict) or core.get("revision") != PHASE25_SOURCE_REV:
        raise Reject("Phase 25 core revision differs")
    counts = baseline.get("counts")
    if counts != {"eligible": 4, "excluded": 5, "executed": 4, "passed": 0, "required": 4}:
        raise Reject("Phase 25 historical counts are not 4/4 executed and 0/4 passed")
    cases = baseline.get("cases")
    if not isinstance(cases, list) or len(cases) != 4:
        raise Reject("Phase 25 historical ledger does not contain four rows")
    rows: list[dict[str, str]] = []
    for row, expected in zip(cases, EXPECTED_CASES):
        if not isinstance(row, dict):
            raise Reject("Phase 25 historical case row is malformed")
        case_id, outcome, reason = expected
        if (row.get("id") != case_id or row.get("case_id") != case_id or
                row.get("outcome") != outcome or row.get("reason") != reason or
                row.get("eligible") is not True or row.get("executed") is not True):
            raise Reject("Phase 25 historical case identities/outcomes differ")
        consumed = row.get("consumed_half_dots")
        if type(consumed) is not int or consumed <= 0:
            raise Reject("Phase 25 historical consumed-work value is malformed")
        rows.append({"id": case_id, "outcome": outcome,
                     "consumed_half_dots": consumed, "reason": reason})
    if [row["outcome"] for row in rows].count("timeout") != 2 or [row["outcome"] for row in rows].count("fail") != 2:
        raise Reject("Phase 25 historical disposition is not two timeouts and two assertion failures")
    return rows


def validate_phase25_evidence(snapshot: dict[str, dict[str, Any]],
                              baseline: dict[str, Any], rows: list[dict[str, str]]) -> None:
    raw = snapshot[BASELINE_EVIDENCE_PATH]["raw"]
    try:
        markdown = raw.decode("utf-8", "strict")
    except UnicodeDecodeError:
        raise Reject("Phase 25 evidence is not UTF-8") from None
    match = re.search(r"(?ms)^## Machine-checkable evidence record\s*\n```json\n(.*?)\n```\s*$", markdown)
    if match is None:
        raise Reject("Phase 25 evidence record is missing")
    record = decode_json(match[1].encode("utf-8"), "Phase 25 evidence record")
    if (record.get("schema_version") != 1 or
            record.get("implementation_revision") != PHASE25_SOURCE_REV or
            record.get("baseline_size_bytes") != len(snapshot[BASELINE_PATH]["raw"]) or
            record.get("baseline_sha256") != hashlib.sha256(snapshot[BASELINE_PATH]["raw"]).hexdigest()):
        raise Reject("Phase 25 evidence does not bind the pinned historical baseline bytes")
    expected_counts = {"required": 4, "eligible": 4, "executed": 4, "passed": 0, "excluded": 5}
    if record.get("counts") != expected_counts:
        raise Reject("Phase 25 evidence counts differ from the historical 4/4 and 0/4 result")
    baseline_cases = baseline["cases"]
    expected_results = [
        {"id": case["id"], "outcome": case["outcome"],
         "consumed_half_dots": case["consumed_half_dots"], "reason": case["reason"]}
        for case in baseline_cases
    ]
    if record.get("case_results") != expected_results:
        raise Reject("Phase 25 evidence case rows differ from the pinned historical ledger")
    if (record.get("result_claim") != "complete_nonpass_observation" or
            record.get("raw_run_exit_status") != 1 or record.get("check_report_exit_status") != 1 or
            record.get("raw_run_stderr") != "" or record.get("check_report_stderr") != "" or
            record.get("raw_run_stdout") != "PPU runner ledger: 0/4 passed; 4/4 entered execution; 5 excluded; report=build/ppu/ledger.json\n" or
            record.get("check_report_stdout") != "PPU runner ledger valid: 0/4 passed; 4/4 executed; 5 excluded\n"):
        raise Reject("Phase 25 evidence process statuses or diagnostics contradict the non-pass result")
    if "two timeouts and two assertion failures, with zero passes." not in markdown:
        raise Reject("Phase 25 evidence prose does not preserve its exact failure disposition")
    for row in rows:
        if row["id"] not in markdown or row["reason"] not in markdown:
            raise Reject(f"Phase 25 evidence prose omits its historical case row: {row['id']}")


def exclusion_rows(snapshot: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    manifest = decode_json(snapshot[MANIFEST_PATH]["raw"], "fixed PPU manifest")
    excluded = manifest.get("excluded")
    if not isinstance(excluded, list):
        raise Reject("fixed PPU manifest has no excluded-case list")
    ids = [row.get("id") if isinstance(row, dict) else None for row in excluded]
    if ids != list(EXCLUDED_CASES):
        raise Reject("Mealybug exclusion identities/order differ from fixed history")
    for row in excluded:
        if (row.get("rights_reason") != EXCLUSION_REASONS[0] or
                row.get("model_reason") != EXCLUSION_REASONS[1] or
                row.get("eligible") is not False or row.get("executed") is not False):
            raise Reject("Mealybug exclusion reasons/status differ from the existing manifest authority")
    source_checker = snapshot[SOURCE_CHECKER_PATH]["raw"].decode("utf-8", "strict")
    if any(reason not in source_checker for reason in EXCLUSION_REASONS):
        raise Reject("existing PPU checker no longer owns the exact exclusion reasons")
    sources = snapshot[SOURCES_PATH]["raw"].decode("utf-8", "strict")
    if ("selected image/font rights" not in sources or
            "DMG-CPU-B image mapping are unresolved" not in sources):
        raise Reject("PPU source authority omits the unresolved image-rights/model reasons")
    return [{"id": case_id, "reasons": list(EXCLUSION_REASONS)} for case_id in EXCLUDED_CASES]


def default_report(snapshot: dict[str, dict[str, Any]]) -> dict[str, Any]:
    baseline = decode_json(snapshot[BASELINE_PATH]["raw"], "Phase 25 baseline")
    rows = exact_case_rows(baseline)
    validate_phase25_evidence(snapshot, baseline, rows)
    exclusions = exclusion_rows(snapshot)
    report = {
        "schema": "gabbaboy.ppu-qualification.v1",
        "source_tree_digest": source_digest(snapshot),
        "source_paths": list(SOURCE_PATHS),
        "source_blob_identities": {
            path: {"mode": snapshot[path]["mode"], "blob": snapshot[path]["blob"]}
            for path in SOURCE_PATHS
        },
        "expectation_origins": copy.deepcopy(EXPECTED_ORIGINS),
        "requirement_evidence": {
            "PPU-07": {
                "ref": "28-01-SUMMARY.md",
                "observed_check": "state_fetch_forks, state_fetch_omission_controls, and the dmg_window_restart runner passed; the restart seed remains public-loader-seeded",
                "scope": "focused public save/load continuation; exact final-head qualification pending",
                "final_receipt_fields": ["continuation_results"],
            },
            "PPU-08": {
                "ref": "28-02-SUMMARY.md",
                "observed_check": "verify-cgb-ppu-boundary.py --check compared the pinned candidate and pre-change software baseline",
                "scope": "pinned CGB software regression; hardware timing unqualified",
                "final_receipt_fields": ["cgb_results"],
            },
            "PPU-09": {
                "ref": "28-04-SUMMARY.md",
                "observed_check": "synthetic receipt and CI controls passed; no real Cachegrind qualification run",
                "scope": "bounded receipt controls passed; no real Cachegrind qualification run",
                "final_receipt_fields": ["legacy_perf_receipt", "supplemental_perf_receipt"],
            },
            "PPU-10": {
                "ref": "28-05-PLAN.md",
                "observed_check": "verify-ppu-qualification.py --self-test and immutable --check-contract; no new external ROM execution",
                "scope": "historical corpus and support limits; no new external ROM execution",
                "final_receipt_fields": ["report_blob", "suite_inventory", "suite_results"],
            },
        },
        "historical_corpus": {
            "implementation_revision": PHASE25_SOURCE_REV,
            "required": 4,
            "executed": 4,
            "passed": 0,
            "cases": rows,
        },
        "excluded_cases": exclusions,
        "preserved_limits": copy.deepcopy(EXPECTED_LIMITS),
        "final_receipt_contract": copy.deepcopy(FINAL_RECEIPT_CONTRACT),
    }
    return report


def validate_report(report: dict[str, Any], snapshot: dict[str, dict[str, Any]]) -> None:
    expected_keys = {
        "schema", "source_tree_digest", "source_paths", "source_blob_identities",
        "expectation_origins", "requirement_evidence", "historical_corpus",
        "excluded_cases", "preserved_limits", "final_receipt_contract",
    }
    if set(report) != expected_keys:
        raise Reject("report fields differ from the canonical schema")
    if report["schema"] != "gabbaboy.ppu-qualification.v1":
        raise Reject("unsupported Phase 28 report schema")
    if report["source_paths"] != list(SOURCE_PATHS):
        raise Reject("report source_paths differ from checker-owned complete allowlist")
    identities = {path: {"mode": snapshot[path]["mode"], "blob": snapshot[path]["blob"]}
                  for path in SOURCE_PATHS}
    if report["source_blob_identities"] != identities:
        raise Reject("report source blob identities differ from the immutable source tree")
    digest = source_digest(snapshot)
    if report["source_tree_digest"] != digest:
        raise Reject("report source_tree_digest differs from canonical sorted path/mode/blob digest")
    if report["expectation_origins"] != EXPECTED_ORIGINS:
        raise Reject("expectation origins or continuation cut provenance differ")
    expected_evidence = default_report(snapshot)["requirement_evidence"]
    if report["requirement_evidence"] != expected_evidence:
        raise Reject("requirement evidence must remain software-scoped and final-head pending")
    historical = report["historical_corpus"]
    expected_historical = {
        "implementation_revision": PHASE25_SOURCE_REV,
        "required": 4,
        "executed": 4,
        "passed": 0,
        "cases": exact_case_rows(decode_json(snapshot[BASELINE_PATH]["raw"], "Phase 25 baseline")),
    }
    if historical != expected_historical:
        raise Reject("historical corpus outcomes/counts differ from the pinned Phase 25 ledger")
    if report["excluded_cases"] != exclusion_rows(snapshot):
        raise Reject("five Mealybug exclusions/reasons differ from checker-owned authority")
    if report["preserved_limits"] != EXPECTED_LIMITS:
        raise Reject("preserved v0.4, Acid2, software-scope, or owner-action limits differ")
    if report["final_receipt_contract"] != FINAL_RECEIPT_CONTRACT:
        raise Reject("final receipt contract is incomplete or claims unmeasured qualification")
    for name, summary in EXPECTED_REQUIREMENTS.items():
        raw = snapshot[f"{PHASE}/{summary}"]["raw"].decode("utf-8", "strict")
        if summary != "28-05-PLAN.md" and ("status: pass" not in raw or "verification:" not in raw):
            raise Reject(f"required observed scoped evidence is absent from {summary}")
        if report["requirement_evidence"].get(name, {}).get("ref") != summary:
            raise Reject(f"requirement evidence mapping differs: {name}")
    source_authority = snapshot[SOURCE_CHECKER_PATH]["raw"].decode("utf-8", "strict")
    for case_id, _outcome, _reason in EXPECTED_CASES:
        if case_id not in source_authority:
            raise Reject(f"historical case missing from checker-owned authority: {case_id}")
    for test_name in CONTRACT_TESTS:
        cmake_text = snapshot["tests/CMakeLists.txt"]["raw"].decode("utf-8", "strict")
        if test_name == "ppu_qualification_driver_controls":
            registered = re.search(
                r"add_test\(NAME\s+ppu_qualification_driver_controls(?P<body>[\s\S]*?)\)\s*"
                r"set_tests_properties\(ppu_qualification_driver_controls\s+PROPERTIES(?P<properties>[\s\S]*?)\)",
                cmake_text,
            )
            if (registered is None or "run-ppu-qualification.py" not in registered.group("body") or
                    "--self-test" not in registered.group("body") or
                    not re.search(r"\bTIMEOUT\s+60\b", registered.group("properties")) or
                    "PASS_REGULAR_EXPRESSION" not in registered.group("properties")):
                raise Reject(f"qualification driver CTest is missing its bounded production control registration: {test_name}")
        else:
            pattern = (r"gbb_add_v02_contract\(\s*" + re.escape(test_name) +
                       r"\s+60\b[\s\S]*?verify-ppu-qualification\.py\s+" +
                       (r"--check-contract" if test_name == CONTRACT_TESTS[0] else r"--self-test"))
            if not re.search(pattern, cmake_text):
                raise Reject(f"contract CTest is not registered: {test_name}")
        if test_name not in snapshot["tests/expected-tests.txt"]["raw"].decode("utf-8", "strict").splitlines():
            raise Reject(f"contract CTest is absent from expected inventory: {test_name}")


def support_documents_ready(report_markdown: str, corpus: str, unreleased: str) -> bool:
    report_link = "28-EVIDENCE.md"
    return report_link in corpus and report_link in unreleased and "historical Phase 25 run" in corpus


def validate_support_documents(report: dict[str, Any], corpus: str, unreleased: str) -> None:
    if "historical Phase 25 run at `9e7458fdf93b458786cc3b2abf35aa74cb0f75f1`" not in corpus:
        raise Reject("corpus documentation does not label the exact historical Phase 25 run")
    if "4/4 executed, 0/4 passed" not in corpus:
        raise Reject("corpus documentation omits the exact historical non-pass denominator")
    stale = ("current implementation's bounded run", "current implementation's result",
             "current implementation result")
    if any(marker in corpus for marker in stale):
        raise Reject("corpus documentation still frames Phase 25 as a current-source run")
    for row in report["historical_corpus"]["cases"]:
        table_row = (f"| `{row['id']}` | `{row['outcome']}` | {row['consumed_half_dots']} | "
                     f"{row['reason']} |")
        if table_row not in corpus:
            raise Reject(f"corpus documentation omits the exact historical outcome/work row: {row['id']}")
    for case_id in EXCLUDED_CASES:
        if case_id not in corpus:
            raise Reject(f"corpus documentation omits excluded Mealybug history: {case_id}")
    if not all(reason in corpus for reason in EXCLUSION_REASONS):
        raise Reject("corpus documentation omits unresolved Mealybug rights/model reasons")
    if not ("28-EVIDENCE.md" in corpus and "28-EVIDENCE.md" in unreleased):
        raise Reject("current corpus/support documentation does not link the Phase 28 evidence report")
    for marker in ("software-only", "final-head", "not a hardware", "no physical"):
        if marker.lower() not in unreleased.lower() and marker.lower() not in corpus.lower():
            raise Reject(f"current support documentation omits scope qualifier: {marker}")
    if "docs/support/v0.4.0.md" not in SOURCE_PATHS:
        raise Reject("released support ledger is outside the immutable source boundary")


def protected_map(root: Path, rev: str) -> dict[str, dict[str, str]]:
    all_entries = tree_entries(root, rev, skip_nonblobs=True)
    return {path: entry for path, entry in all_entries.items()
            if any((path == prefix) or
                   (prefix.endswith(".md") and path == prefix) or
                   (not prefix.endswith(".md") and path.startswith(prefix))
                   for prefix in PROTECTED_V04_PREFIXES)}


def compare_protected_maps(baseline: dict[str, dict[str, str]],
                           candidate: dict[str, dict[str, str]]) -> None:
    if baseline != candidate:
        changed = sorted(path for path in set(baseline) | set(candidate)
                         if baseline.get(path) != candidate.get(path))
        raise Reject("protected v0.4 release/archive path identities changed: " + ", ".join(changed[:4]))


def validate_protected_v04(root: Path, rev: str) -> None:
    base_rev = resolved_revision(root, PRE_PHASE_REV)
    compare_protected_maps(protected_map(root, base_rev), protected_map(root, rev))


def validate_contract(root: Path, rev: str, *, require_support: bool = True) -> tuple[dict[str, Any], str, dict[str, dict[str, Any]]]:
    selected = resolved_revision(root, rev)
    snapshot = immutable_snapshot(root, selected)
    for executable_path in ("tests/scripts/verify-ppu-qualification.py", SUPPORT_CHECKER_PATH):
        target = root.joinpath(*PurePosixPath(executable_path).parts)
        if not target.is_file():
            raise Reject(f"running immutable checker is missing: {executable_path}")
        live_raw = read_bounded_file(target, MAX_BLOB_BYTES, f"running checker {executable_path}")
        live_oid = hashlib.sha1(b"blob " + str(len(live_raw)).encode("ascii") + b"\0" + live_raw).hexdigest()
        if live_oid != snapshot[executable_path]["blob"]:
            raise Reject(f"running checker bytes differ from --rev: {executable_path}")
    report_entry = tree_entries(root, selected, (REPORT_PATH,)).get(REPORT_PATH)
    if report_entry is None:
        raise Reject("committed Phase 28 report is missing")
    report_raw = read_blob_batch(root, {REPORT_PATH: report_entry})[REPORT_PATH]
    report, markdown = parse_report(report_raw)
    validate_report(report, snapshot)
    corpus = snapshot[CORPUS_DOC_PATH]["raw"].decode("utf-8", "strict")
    unreleased = snapshot[UNRELEASED_DOC_PATH]["raw"].decode("utf-8", "strict")
    if require_support:
        validate_support_documents(report, corpus, unreleased)
    validate_protected_v04(root, selected)
    return report, markdown, snapshot


def artifact_file(root_dir: Path, relative_name: str, maximum: int = MAX_RAW_ARTIFACT_BYTES) -> bytes:
    relative = PurePosixPath(relative_name)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise Reject("raw artifact path is not a safe artifact-dir-relative path")
    path = root_dir.joinpath(*relative.parts)
    cursor = root_dir
    for part in relative.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise Reject(f"retained raw artifact traverses a symlink: {relative_name}")
    if not path.is_file():
        raise Reject(f"retained raw artifact is missing or is a symlink: {relative_name}")
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(root_dir):
        raise Reject(f"retained raw artifact escapes --artifact-dir: {relative_name}")
    return read_bounded_file(path, maximum, f"retained raw artifact {relative_name}")


def parse_utc_timestamp(value: Any, label: str) -> dt.datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise Reject(f"{label} is not a canonical UTC timestamp")
    try:
        return dt.datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise Reject(f"{label} is malformed") from None


def validate_category_results(rows: object, expected_names: tuple[str, ...],
                              expected_ctest_names: list[str], label: str) -> None:
    if not isinstance(rows, list) or len(rows) != len(expected_names):
        raise Reject(f"final receipt {label} categories are incomplete or duplicated")
    if any(not isinstance(row, dict) or not isinstance(row.get("name"), str) for row in rows):
        raise Reject(f"final receipt {label} categories contain a malformed row")
    names = [row["name"] for row in rows]
    if len(set(names)) != len(expected_names) or set(names) != set(expected_names):
        raise Reject(f"final receipt {label} categories are incomplete or duplicated")
    for row in rows:
        if (row.get("status") not in ("pass", "passed") or
                type(row.get("exit_status")) is not int or row.get("exit_status") != 0 or
                row.get("ctest_names") != expected_ctest_names):
            raise Reject(f"final receipt {label} categories are incomplete or non-passing")


def validate_focused_reports(root: Path, rev: str, raw_hashes: dict[str, str],
                             snapshot: dict[str, dict[str, Any]]) -> None:
    required = {
        "reports/state-fetch-forks.json", "reports/state-fetch-omission-controls.json",
        "reports/cgb-ppu-current.json",
    }
    if not required.issubset(raw_hashes):
        raise Reject("final receipt omits the continuation or CGB focused reports")
    reports = {path: decode_json(artifact_file(root, path), path, MAX_RAW_ARTIFACT_BYTES)
               for path in required}

    state_checker = load_source_module(root, "tests/scripts/verify-state-forks.py", snapshot)
    spec_raw = snapshot["tests/data/state-forks.json"]["raw"]
    spec = decode_json(spec_raw, "pinned continuation specification", MAX_BLOB_BYTES)
    source = snapshot["src/core/gabbaboy.c"]["raw"].decode("utf-8", "strict")
    state_report = reports["reports/state-fetch-forks.json"]
    try:
        state_checker.validate_report(state_report, spec, source, rev)
    except Exception as error:
        raise Reject(f"final continuation report failed immutable validation: {error}") from None

    omission_report = reports["reports/state-fetch-omission-controls.json"]
    try:
        state_checker.validate_fetch_report_identity(omission_report, rev, spec_raw, source)
        manifest = state_checker.validate_fetch_omission_manifest(spec, omission_report)
    except Exception as error:
        raise Reject(f"final continuation refusal report failed immutable validation: {error}") from None
    omission_rows = omission_report.get("omissions")
    if (not isinstance(omission_rows, list) or len(omission_rows) != len(manifest) or
            {row.get("field") for row in omission_rows if isinstance(row, dict)} !=
            {row.get("field") for row in manifest if isinstance(row, dict)}):
        raise Reject("final continuation refusal report omits or duplicates a declared refusal")
    for row in omission_rows:
        if (not isinstance(row, dict) or not isinstance(row.get("expected_observations"), list) or
                not isinstance(row.get("observed_observations"), list) or
                row.get("expected_observations") != row.get("observed_observations") or
                any(not isinstance(row.get(key), str) or not HEX64.fullmatch(row[key])
                    for key in ("baseline_stdout_sha256", "mutant_stdout_sha256", "mutant_runner_sha256"))):
            raise Reject("final continuation refusal report has incomplete raw or negative-control evidence")

    cgb_checker = load_source_module(root, "tests/scripts/verify-cgb-ppu-boundary.py", snapshot)
    cgb_report = reports["reports/cgb-ppu-current.json"]
    if (cgb_report.get("schema") != "cgb-ppu-comparison-v1" or
            cgb_report.get("comparison_kind") != "live-focused" or
            cgb_report.get("baseline_revision") != cgb_checker.BASELINE_REVISION or
            cgb_report.get("candidate_build_revision") != rev or
            cgb_report.get("candidate_build_identity", {}).get("build_revision") != rev):
        raise Reject("final CGB report is stale or differs from the immutable software boundary")
    baseline = decode_json(snapshot["tests/data/cgb-ppu-baseline.json"]["raw"],
                           "pinned CGB baseline", MAX_BLOB_BYTES)
    expected_cases = baseline.get("cases")
    actual_cases = cgb_report.get("cases")
    matrix = cgb_checker.CASE_MATRIX
    if (not isinstance(expected_cases, list) or not isinstance(actual_cases, list) or
            [row.get("case") for row in actual_cases if isinstance(row, dict)] != [row[0] for row in matrix] or
            len(actual_cases) != len(matrix)):
        raise Reject("final CGB report does not cover the complete declared mode/speed matrix")
    expected_by_name = {row.get("case"): row for row in expected_cases if isinstance(row, dict)}
    for actual in actual_cases:
        if not isinstance(actual, dict):
            raise Reject("final CGB report contains a malformed case")
        try:
            cgb_checker.validate_case(actual)
            cgb_checker.compare_case(expected_by_name[actual["case"]], actual)
        except Exception as error:
            raise Reject(f"final CGB case differs from the pinned software baseline: {error}") from None


def load_source_module(root: Path, path: str, snapshot: dict[str, dict[str, Any]]):
    target = root.joinpath(*PurePosixPath(path).parts)
    raw = read_bounded_file(target, MAX_BLOB_BYTES, f"immutable receipt validator {path}")
    oid = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
    if oid != snapshot[path]["blob"]:
        raise Reject(f"receipt validator bytes differ from immutable --rev: {path}")
    spec = importlib.util.spec_from_file_location("phase28_" + Path(path).stem.replace("-", "_"), target)
    if spec is None or spec.loader is None:
        raise Reject(f"could not load immutable receipt validator: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_final_receipt(root: Path, rev: str, report: dict[str, Any],
                           receipt: dict[str, Any] | None, artifact_dir: Path | None,
                           report_blob: str, snapshot: dict[str, dict[str, Any]]) -> None:
    if receipt is None:
        raise Reject("final receipt is required; contract-only validation is not final qualification")
    if set(receipt) != FINAL_RECEIPT_KEYS:
        raise Reject("final receipt fields differ from the complete receipt contract")
    if receipt["final_revision"] != rev:
        raise Reject("final receipt revision is stale or differs from --rev")
    if receipt["report_blob"] != report_blob:
        raise Reject("final receipt report blob differs from the exact committed report")
    if receipt["source_tree_digest"] != report["source_tree_digest"]:
        raise Reject("final receipt source digest differs from the report")
    identity = receipt["build_identity"]
    if not isinstance(identity, dict) or not identity or any(value in (None, "", [], {}) for value in identity.values()):
        raise Reject("final receipt build identity is missing measured fields")
    tree_oid = git_bytes(root, ["rev-parse", "--verify", f"{rev}^{{tree}}"], limit=128).decode("ascii").strip()
    identity_fields = {
        "source_revision", "source_tree_digest", "report_blob", "cmake_version", "generator",
        "compiler", "compiler_id", "compiler_version", "compiler_flags", "build_type",
        "python_version", "host_class", "suite_command", "inventory_command", "processes",
        "attempt", "retry_policy", "deadline_seconds", "run_started_at", "run_finished_at",
        "suite_receipt_sha256", "synthetic",
    }
    if (set(identity_fields) - set(identity) or identity.get("source_revision") != rev or
            identity.get("source_tree_digest") != tree_oid or identity.get("report_blob") != report_blob):
        raise Reject("final build identity is not bound to the exact final source tree")
    if (identity.get("synthetic") is not False or identity.get("attempt") != 1 or
            identity.get("retry_policy") != "none" or identity.get("deadline_seconds") != 600 or
            not isinstance(identity.get("host_class"), dict)):
        raise Reject("final build identity is synthetic, retried, or outside its 600-second boundary")
    started = parse_utc_timestamp(identity.get("run_started_at"), "suite start")
    finished = parse_utc_timestamp(identity.get("run_finished_at"), "suite finish")
    if finished < started or (finished - started).total_seconds() > 600:
        raise Reject("final suite receipt exceeds or violates its single 600-second deadline")
    suite_command = identity.get("suite_command")
    expected_command = ["ctest", *FINAL_RECEIPT_CONTRACT["suite_command"]]
    if (not isinstance(suite_command, list) or suite_command != expected_command or
            any(value in suite_command for value in ("-R", "-E", "--tests-regex", "--exclude-regex"))):
        raise Reject("final suite command is filtered or differs from the full phase1 command")
    if identity.get("inventory_command") != ["ctest", "--preset", "phase1", "--show-only=json-v1"]:
        raise Reject("final CTest inventory command differs from the complete unfiltered configuration query")
    processes = identity.get("processes")
    expected_processes = {"qualification-check", "configure", "build", "inventory", "suite"}
    if not isinstance(processes, dict) or set(processes) != expected_processes:
        raise Reject("final receipt process groups are incomplete")
    expected_commands = {
        "qualification-check": ["python3", "-I", "tests/scripts/verify-ppu-qualification.py",
                                "--check-contract", "--rev", rev],
        "configure": ["cmake", "--preset", "phase1",
                      f"-DGBB_STATE_PIN_BASE_REV={QUALIFICATION_BASE_REV}",
                      f"-DGBB_STATE_SOURCE_REV={rev}"],
        "build": ["cmake", "--build", "--preset", "phase1", "--parallel", "4"],
        "inventory": ["ctest", "--preset", "phase1", "--show-only=json-v1"],
        "suite": expected_command,
    }
    for name, process in processes.items():
        if (not isinstance(process, dict) or process.get("exit_status") != 0 or
                process.get("timed_out") is not False or process.get("cleanup_verified") is not True or
                process.get("unexpected_process_group_survivor") is not False or
                process.get("command") != expected_commands[name] or
                process.get("log") != f"build/phase28/qualification/{name if name not in ('qualification-check',) else 'qualification-check'}.log" or
                not isinstance(process.get("elapsed_seconds"), (int, float)) or
                process.get("elapsed_seconds", -1) < 0):
            raise Reject(f"final {name} process failed, timed out, or was not cleaned up")
    inventory = receipt["suite_inventory"]
    results = receipt["suite_results"]
    valid_suite_status = lambda row: (row.get("status") in ("pass", "passed") and
                                      type(row.get("exit_status")) is int and row.get("exit_status") == 0)
    if (not isinstance(inventory, list) or not inventory or
            any(not isinstance(name, str) or not name for name in inventory) or
            len(set(inventory)) != len(inventory) or
            not isinstance(results, list) or len(results) != len(inventory) or
            {row.get("name") for row in results if isinstance(row, dict)} != set(inventory) or
            any(not isinstance(row, dict) or not valid_suite_status(row) for row in results)):
        raise Reject("final suite inventory is partial, reordered, or contains a non-pass")
    if not REQUIRED_FINAL_TESTS.issubset(inventory):
        raise Reject("final suite inventory omits a Phase 28, continuation, or CGB control")
    validate_category_results(receipt["continuation_results"],
                              tuple(FINAL_RECEIPT_CONTRACT["continuation_cases"]),
                              ["state_fetch_forks", "state_fetch_omission_controls"], "continuation")
    validate_category_results(receipt["cgb_results"], tuple(FINAL_RECEIPT_CONTRACT["cgb_modes"]),
                              ["cgb_ppu_boundary", "cgb_ppu_boundary_controls"], "CGB software")
    raw_hashes = receipt["raw_artifact_hashes"]
    statuses = receipt["process_statuses"]
    if (not isinstance(raw_hashes, dict) or not raw_hashes or
            any(not isinstance(value, str) or not HEX64.fullmatch(value) for value in raw_hashes.values())):
        raise Reject("final receipt lacks SHA-256 identities for raw artifacts")
    if (not isinstance(statuses, dict) or set(statuses) != expected_processes or
            any(type(value) is not int or value != 0 for value in statuses.values())):
        raise Reject("final receipt process statuses are incomplete or nonzero")
    if identity.get("suite_receipt_sha256") not in raw_hashes.values():
        raise Reject("final receipt omits its suite receipt digest")
    if receipt["cleanup_status"] not in (True, "clean", "verified-clean"):
        raise Reject("final receipt does not record verified cleanup")
    if artifact_dir is None:
        raise Reject("--check-final requires --artifact-dir for retained raw artifacts")
    candidate_dir = artifact_dir if artifact_dir.is_absolute() else root / artifact_dir
    candidate_dir = Path(os.path.abspath(str(candidate_dir)))
    if candidate_dir != root and root not in candidate_dir.parents:
        raise Reject("--artifact-dir must remain inside the repository")
    cursor = root
    for part in candidate_dir.relative_to(root).parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise Reject("--artifact-dir path contains a symlink")
    root_dir = candidate_dir.resolve(strict=True)
    if not root_dir.is_dir():
        raise Reject("--artifact-dir is not a directory")
    for name, digest in raw_hashes.items():
        raw = artifact_file(root_dir, name)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise Reject(f"retained raw artifact digest differs: {name}")

    inventory_artifacts = [name for name in raw_hashes if PurePosixPath(name).name == "suite-inventory.json"]
    junit_artifacts = [name for name in raw_hashes if PurePosixPath(name).name == "suite-junit.xml"]
    if len(inventory_artifacts) != 1 or len(junit_artifacts) != 1:
        raise Reject("final receipt must retain one CTest suite inventory and one JUnit result artifact")
    inventory_payload = decode_json(artifact_file(root_dir, inventory_artifacts[0]), "CTest suite inventory")
    tests = inventory_payload.get("tests")
    actual_inventory = [item.get("name") if isinstance(item, dict) else None for item in tests] if isinstance(tests, list) else []
    if actual_inventory != inventory:
        raise Reject("final CTest inventory artifact differs from the receipt's complete inventory")
    junit_raw = artifact_file(root_dir, junit_artifacts[0])
    if b"<!DOCTYPE" in junit_raw.upper() or b"<!ENTITY" in junit_raw.upper():
        raise Reject("final suite JUnit artifact contains a forbidden DTD/entity declaration")
    try:
        junit = ET.fromstring(junit_raw)
    except (ET.ParseError, UnicodeDecodeError):
        raise Reject("final suite JUnit artifact is malformed") from None
    junit_cases = junit.findall(".//testcase")
    junit_names = [case.attrib.get("name") for case in junit_cases]
    junit_by_name = {case.attrib.get("name"): case for case in junit_cases}
    if (len(junit_names) != len(inventory) or set(junit_names) != set(inventory) or
            any(case.find("failure") is not None or case.find("error") is not None or
                case.find("skipped") is not None for case in junit_cases)):
        raise Reject("final JUnit results are partial, skipped, or contain failures")
    for row in results:
        case = junit_by_name.get(row["name"])
        try:
            elapsed = float(case.attrib.get("time", "nan")) if case is not None else float("nan")
            recorded = float(row.get("elapsed_seconds", "nan"))
        except (TypeError, ValueError):
            raise Reject("final suite result duration is missing or malformed") from None
        if elapsed < 0 or elapsed != elapsed or elapsed != recorded or row.get("status") != "pass":
            raise Reject("final suite result status/duration differs from the executed JUnit row")

    suite_receipt_raw = artifact_file(root_dir, "suite-receipt.json", MAX_RECEIPT_BYTES)
    suite_receipt = decode_json(suite_receipt_raw, "suite receipt", MAX_RECEIPT_BYTES)
    expected_suite_raw = {
        "suite-inventory.json", "suite-junit.xml", "qualification-check.log", "configure.log",
        "build.log", "inventory.log", "suite.log", "reports/state-fetch-forks.json",
        "reports/state-fetch-omission-controls.json", "reports/cgb-ppu-current.json",
    }
    suite_hashes = suite_receipt.get("raw_artifact_hashes")
    if (not isinstance(suite_hashes, dict) or set(suite_hashes) != expected_suite_raw or
            any(raw_hashes.get(name) != digest for name, digest in suite_hashes.items())):
        raise Reject("retained suite artifact hashes differ from the exact final receipt inputs")
    suite_identity = suite_receipt.get("build_identity")
    expected_suite_identity = {key: value for key, value in identity.items() if key != "suite_receipt_sha256"}
    if (hashlib.sha256(suite_receipt_raw).hexdigest() != identity.get("suite_receipt_sha256") or
            suite_receipt.get("schema") != "gabbaboy.ppu-qualification-suite.v1" or
            suite_receipt.get("status") != "pass" or suite_receipt.get("revision") != rev or
            suite_receipt.get("report_blob") != report_blob or
            suite_receipt.get("suite_inventory") != inventory or suite_receipt.get("suite_results") != results or
            suite_receipt.get("process_statuses") != statuses or suite_receipt.get("cleanup_status") is not True):
        raise Reject("retained suite receipt differs from the final frozen suite evidence")
    if suite_identity != expected_suite_identity:
        raise Reject("retained suite build identity differs from the exact final suite process evidence")

    mandatory_raw = {
        "suite-receipt.json", "suite-inventory.json", "suite-junit.xml",
        "qualification-check.log", "configure.log", "build.log", "inventory.log", "suite.log",
        "reports/state-fetch-forks.json", "reports/state-fetch-omission-controls.json",
        "reports/cgb-ppu-current.json", "perf/workflow-run.json", "perf/perf-gate-receipt.json",
        "perf/phase28/perf/legacy-perf-gate-receipt.json", "perf/phase28/perf/ppu-cost-receipt.json",
        "perf/phase28/perf/cachegrind.ir.1.out", "perf/phase28/perf/cachegrind.ir.2.out",
        "perf/phase28/perf/probe-validate.stdout.txt", "perf/phase28/perf/probe-measure.1.stdout.txt",
        "perf/phase28/perf/probe-measure.2.stdout.txt",
    }
    if not mandatory_raw.issubset(raw_hashes):
        raise Reject("final receipt omits raw suite, workflow, cost, or focused source artifacts")

    legacy = receipt["legacy_perf_receipt"]
    supplemental = receipt["supplemental_perf_receipt"]
    expected_perf_keys = {
        "status", "path", "sha256", "workflow_run", "run_id", "attempt",
    }
    expected_ppu_keys = {"status", "path", "sha256", "workflow_run_id", "workflow_attempt"}
    if (not isinstance(legacy, dict) or set(legacy) != expected_perf_keys or legacy.get("status") != "pass" or
            not isinstance(supplemental, dict) or set(supplemental) != expected_ppu_keys or
            supplemental.get("status") != "pass"):
        raise Reject("final legacy/supplemental performance receipt bindings are incomplete")
    if (legacy["run_id"] != supplemental["workflow_run_id"] or
            str(legacy["attempt"]) != str(supplemental["workflow_attempt"])):
        raise Reject("legacy and supplemental receipts refer to different workflow runs/attempts")
    workflow = decode_json(artifact_file(root_dir, "perf/workflow-run.json"), "GitHub workflow provenance")
    if (workflow.get("provenance") != "github-actions-api" or workflow.get("synthetic") is not False or
            workflow.get("head_sha") != rev or workflow.get("event") != "push" or
            workflow.get("head_branch") != QUALIFICATION_BRANCH or
            workflow.get("path") != ".github/workflows/ci.yml" or
            workflow.get("status") != "completed" or workflow.get("conclusion") != "success" or
            not str(workflow.get("run_id", "")).isdigit() or
            not str(workflow.get("run_attempt", "")).isdigit() or
            workflow.get("artifact_name") != f"perf-gate-{workflow.get('run_id')}-{workflow.get('run_attempt')}" or
            not str(workflow.get("artifact_id", "")).isdigit()):
        raise Reject("final Linux workflow evidence is synthetic, stale, or unsuccessful")
    checks = workflow.get("checks")
    jobs = workflow.get("jobs")
    if (not isinstance(checks, list) or not checks or not isinstance(jobs, list) or not jobs or
            any(not isinstance(row, dict) or row.get("status") != "completed" or
                row.get("conclusion") != "success" or row.get("head_sha") != rev
                for row in checks + jobs) or
            not any(row.get("name") == "perf-gate" for row in jobs if isinstance(row, dict))):
        raise Reject("final GitHub checks/jobs do not prove the exact-head Linux perf-gate and required CI")
    if (legacy["run_id"] != str(workflow.get("run_id")) or
            str(legacy["attempt"]) != str(workflow.get("run_attempt"))):
        raise Reject("Linux legacy receipt does not match the retained GitHub run/attempt")
    for path_key, hash_key, item in (("path", "sha256", legacy), ("workflow_run", None, legacy), ("path", "sha256", supplemental)):
        name = item[path_key]
        if not isinstance(name, str) or name not in raw_hashes:
            raise Reject("final performance receipt artifact path is absent from raw artifact hashes")
        if hash_key and item[hash_key] != raw_hashes[name]:
            raise Reject("final performance receipt artifact digest differs from raw artifact hashes")
    legacy_run_path = legacy["workflow_run"]
    if not isinstance(legacy_run_path, str) or legacy_run_path not in raw_hashes:
        raise Reject("exact Linux workflow run identity artifact is not retained")
    cost_raw = artifact_file(root_dir, supplemental["path"], MAX_RECEIPT_BYTES)
    cost_receipt = decode_json(cost_raw, "supplemental PPU cost receipt", MAX_RECEIPT_BYTES)
    if hashlib.sha256(cost_raw).hexdigest() != supplemental["sha256"]:
        raise Reject("supplemental PPU receipt SHA-256 differs")
    if (supplemental["workflow_run_id"] != cost_receipt.get("workflow_run_id") or
            str(supplemental["workflow_attempt"]) != str(cost_receipt.get("workflow_attempt"))):
        raise Reject("supplemental PPU receipt run/attempt differs from its wrapper")
    if (str(supplemental["workflow_run_id"]) != str(workflow.get("run_id")) or
            str(supplemental["workflow_attempt"]) != str(workflow.get("run_attempt"))):
        raise Reject("supplemental PPU receipt does not match the retained GitHub run/attempt")
    raw_dir_relative = PurePosixPath(supplemental["path"]).parent
    raw_dir = root_dir.joinpath(*raw_dir_relative.parts)
    cost_validator = load_source_module(root, "tests/scripts/verify-ppu-cost.py", snapshot)
    try:
        cost_validator.validate_receipt_data(
            cost_receipt, root, rev, raw_dir, allow_synthetic=False,
            expected_run_id=supplemental["workflow_run_id"],
            expected_attempt=supplemental["workflow_attempt"],
        )
    except Exception as error:
        raise Reject(f"supplemental Cachegrind receipt failed independent validation: {error}") from None
    legacy_validator = load_source_module(root, "tests/scripts/verify-perf-gate.py", snapshot)
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            legacy_validator.verify_perf_receipt(
                str(root_dir.joinpath(*PurePosixPath(legacy["path"]).parts)), rev,
                str(root_dir.joinpath(*PurePosixPath(legacy_run_path).parts)),
                str(legacy["run_id"]), str(legacy["attempt"]), root,
            )
    except Exception as error:
        raise Reject(f"legacy performance receipt failed independent validation: {error}") from None
    validate_focused_reports(root_dir, rev, raw_hashes, snapshot)


def render_report(report: dict[str, Any]) -> bytes:
    lines = [
        "# Phase 28 qualification evidence",
        "",
        "This report records historical and source-bound software evidence. A contract pass validates claims and identities only; it does not qualify the exact final head. The final receipt is collected separately after the report commits.",
        "",
        "The Phase 25 corpus result below is historical: four cases executed and none passed. The five Mealybug cases remain excluded for the documented rights and model-provenance reasons. No external ROM was replayed for this report.",
        "",
        "## Evidence origins and current software scope",
        "",
        "| Evidence | What it establishes | Limit |",
        "|---|---|---|",
        "| Mooneye expectations | Source headers attest DMG results and the README names a DMG-CPU-B test unit. | Author-attested expectation, not a per-case hardware log or a new hardware observation. |",
        "| Phase 25 corpus | The pinned four-case DMG software run entered all cases and retained two timeouts and two assertion failures. | Historical result at the pinned Phase 25 implementation; it is not a current-source rerun. |",
        "| Project-owned controls | Authored pixels, timestamps, state continuation and mutation controls exercise GabbaBoy software contracts. | A passing control validates its software contract, not an external ROM pass or silicon behavior. |",
        "| CGB regression | Phase 28 compares the candidate software boundary with a pinned pre-change baseline. | Software regression only; no CGB mode-3 timing qualification. |",
        "| Performance evidence | Phase 28-04 receipt and CI controls were exercised with synthetic data. | No real Cachegrind qualification run has been performed; Ir is separate from host real-time speed. |",
        "",
        "The Phase 27 implementation evidence covers its declared DMG software scope. Phase 28 continuation includes a CRC-valid public-loader-seeded restart cut; that proves accepted-state continuation, not that normal guest execution reached that exact cut. No physical-console, gameplay, perceptual-output, or broad-compatibility claim follows.",
        "",
        "## Requirement evidence and final receipt mapping",
        "",
        "| Requirement | Existing scoped evidence | Observed check | Required final receipt fields |",
        "|---|---|---|---|",
    ]
    for requirement, evidence in report["requirement_evidence"].items():
        fields = ", ".join(f"`{field}`" for field in evidence["final_receipt_fields"])
        lines.append(f"| {requirement} | `{evidence['ref']}` — {evidence['scope']} | {evidence['observed_check']} | {fields} |")
    lines.extend([
        "",
        "## Machine-checkable report record",
        "",
        "The sorted `source_paths` allowlist and its mode/blob identities bind source and expectation inputs. Its canonical SHA-256 digest covers each sorted repository-relative path, mode, and Git blob identity. Only this report and the later generated receipt are outside the digest. Mutable GSD progress files are not evidence inputs because plan and phase bookkeeping changes them after this report is committed.",
        "",
        "The exact final-head receipt is `not-collected` here. It must bind the post-report commit, report blob, complete unfiltered suite inventory/results, four continuation categories, both CGB software modes, unchanged legacy and supplemental performance receipts, retained raw artifact hashes, process statuses, and cleanup. Without that receipt, final qualification remains unclaimed.",
        "",
        "```json",
        json.dumps(report, sort_keys=True, indent=2),
        "```",
        "",
    ])
    return "\n".join(lines).encode("utf-8")


def write_report(root: Path) -> None:
    head = git_bytes(root, ["rev-parse", "HEAD"], limit=128).decode("ascii").strip()
    snapshot = working_snapshot(root, resolved_revision(root, head))
    report = default_report(snapshot)
    target = root.joinpath(*PurePosixPath(REPORT_PATH).parts)
    target.write_bytes(render_report(report))
    print(f"PPU report rendered source_paths={len(SOURCE_PATHS)} digest={report['source_tree_digest']}")


def check_contract(root: Path, rev: str) -> int:
    report, markdown, _snapshot = validate_contract(root, rev, require_support=True)
    print(f"ppu-qualification contract-only pass historical=4/4-executed,0/4-passed "
          f"source_paths={len(SOURCE_PATHS)} digest={report['source_tree_digest']} final=not-qualified")
    return 0


def check_final(root: Path, rev: str, receipt_path: Path | None,
                artifact_dir: Path | None) -> int:
    report, _markdown, snapshot = validate_contract(root, rev, require_support=True)
    selected = resolved_revision(root, rev)
    report_blob = tree_entries(root, selected, (REPORT_PATH,))[REPORT_PATH]["blob"]
    if receipt_path is None:
        validate_final_receipt(root, selected, report, None, artifact_dir, report_blob, snapshot)
    raw = read_bounded_file(receipt_path, MAX_RECEIPT_BYTES, "final receipt")
    receipt = decode_json(raw, "final receipt", MAX_RECEIPT_BYTES)
    validate_final_receipt(root, selected, report, receipt, artifact_dir, report_blob, snapshot)
    print(f"ppu-qualification final pass rev={selected} source_paths={len(SOURCE_PATHS)} "
          f"suite={len(receipt['suite_inventory'])} artifacts={len(receipt['raw_artifact_hashes'])}")
    return 0


def expect_reject(label: str, operation, diagnostic: str) -> None:
    try:
        operation()
    except Reject as error:
        if diagnostic and diagnostic not in str(error):
            raise Reject(f"{label}: wrong diagnostic: {error}") from None
        return
    raise Reject(f"{label}: weakened evidence was accepted")


def self_test(root: Path) -> int:
    head = git_bytes(root, ["rev-parse", "HEAD"], limit=128).decode("ascii").strip()
    snapshot = working_snapshot(root, resolved_revision(root, head))
    report_path = root.joinpath(*PurePosixPath(REPORT_PATH).parts)
    if not report_path.is_file():
        raise Reject("live Phase 28 report is missing; render it before self-test")
    report, markdown = parse_report(read_bounded_file(report_path, MAX_REPORT_BYTES, "Phase 28 report"))
    validate_report(report, snapshot)
    positives = 1
    controls = 0

    def mutated_report(mutator):
        changed = copy.deepcopy(report)
        mutator(changed)
        return changed

    report_controls = [
        ("false-corpus-pass", lambda r: r["historical_corpus"].update(passed=4), "historical corpus outcomes/counts differ"),
        ("current-corpus-rerun", lambda r: r["historical_corpus"].update(implementation_revision="a" * 40), "historical corpus outcomes/counts differ"),
        ("dropped-failure", lambda r: r["historical_corpus"]["cases"].pop(), "historical corpus outcomes/counts differ"),
        ("dropped-exclusion", lambda r: r["excluded_cases"].pop(), "five Mealybug exclusions/reasons differ"),
        ("hardware-claim", lambda r: r["preserved_limits"].update(scope="hardware equivalent"), "preserved v0.4"),
        ("dropped-accepted-gap", lambda r: r["preserved_limits"].update(v04="FIXT-01 is complete"), "preserved v0.4"),
        ("source-path-omission", lambda r: r["source_paths"].pop(), "report source_paths differ"),
        ("source-digest-change", lambda r: r.update(source_tree_digest="0" * 64), "source_tree_digest differs"),
        ("source-blob-change", lambda r: r["source_blob_identities"][SOURCE_PATHS[0]].update(blob="0" * 40), "source blob identities differ"),
        ("expectation-origin-change", lambda r: r["expectation_origins"].update(mooneye="hardware measured"), "expectation origins"),
        ("seeded-cut-relabeled", lambda r: r["expectation_origins"].update(continuation_seeded="guest-run witness proves the guest reached the cut"), "expectation origins"),
        ("receipt-contract-claims-final", lambda r: r["final_receipt_contract"].update(contract_only_is_final_qualification=True), "final receipt contract"),
    ]
    for label, mutate, diagnostic in report_controls:
        expect_reject(label, lambda mutate=mutate, diagnostic=diagnostic:
                      validate_report(mutated_report(mutate), snapshot), diagnostic)
        controls += 1

    alternate_snapshot = copy.deepcopy(snapshot)
    first_path = SOURCE_PATHS[0]
    raw = alternate_snapshot[first_path]["raw"] + b"\n"
    alternate_snapshot[first_path]["raw"] = raw
    alternate_snapshot[first_path]["blob"] = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
    expect_reject("changed-source-input", lambda: validate_report(report, alternate_snapshot),
                  "source blob identities differ")
    controls += 1
    with tempfile.TemporaryDirectory(prefix="gbb-ppu-qualification-", dir=root / "build") as temporary:
        oversized = Path(temporary) / "oversized.json"
        oversized.write_bytes(b"12345")
        expect_reject("oversized-source-file", lambda: read_bounded_file(oversized, 4, "self-test source"),
                      "byte bound")
        controls += 1

    final_blob = "a" * 40
    expect_reject("missing-final-receipt", lambda: validate_final_receipt(
        root, head, report, None, None, final_blob, snapshot), "final receipt is required")
    controls += 1
    tree_oid = git_bytes(root, ["rev-parse", "--verify", f"{head}^{{tree}}"], limit=128).decode("ascii").strip()
    passing_rows = lambda names: [{"name": name, "status": "pass", "exit_status": 0} for name in names]
    process_names = {"qualification-check", "configure", "build", "inventory", "suite"}
    process_commands = {
        "qualification-check": ["python3", "-I", "tests/scripts/verify-ppu-qualification.py",
                                "--check-contract", "--rev", head],
        "configure": ["cmake", "--preset", "phase1",
                      f"-DGBB_STATE_PIN_BASE_REV={QUALIFICATION_BASE_REV}",
                      f"-DGBB_STATE_SOURCE_REV={head}"],
        "build": ["cmake", "--build", "--preset", "phase1", "--parallel", "4"],
        "inventory": ["ctest", "--preset", "phase1", "--show-only=json-v1"],
        "suite": ["ctest", *["--preset", "phase1", "--output-on-failure", "--no-tests=error",
                              "--parallel", "4", "--output-junit",
                              "build/phase28/qualification/suite-junit.xml"]],
    }
    process_rows = {name: {"exit_status": 0, "timed_out": False, "cleanup_verified": True,
                           "unexpected_process_group_survivor": False, "elapsed_seconds": 0.0,
                           "command": process_commands[name],
                           "log": f"build/phase28/qualification/{name}.log"}
                    for name in process_names}
    process_rows["suite"]["log"] = "build/phase28/qualification/suite.log"
    passing_inventory = sorted(REQUIRED_FINAL_TESTS)
    minimal = {
        "final_revision": head,
        "report_blob": final_blob,
        "source_tree_digest": report["source_tree_digest"],
        "build_identity": {
            "source_revision": head, "source_tree_digest": tree_oid, "report_blob": final_blob,
            "cmake_version": "3.25", "generator": "Ninja", "compiler": "synthetic",
            "compiler_id": "GNU", "compiler_version": "1.0", "compiler_flags": "-O2",
            "build_type": "RelWithDebInfo", "python_version": "3.11",
            "host_class": {"system": "Linux", "machine": "x86_64"},
            "suite_command": ["ctest", *FINAL_RECEIPT_CONTRACT["suite_command"]],
            "inventory_command": ["ctest", "--preset", "phase1", "--show-only=json-v1"],
            "processes": process_rows, "attempt": 1, "retry_policy": "none",
            "deadline_seconds": 600, "run_started_at": "2026-01-01T00:00:00Z",
            "run_finished_at": "2026-01-01T00:00:01Z", "suite_receipt_sha256": "0" * 64,
            "synthetic": False,
        },
        "suite_inventory": passing_inventory,
        "suite_results": passing_rows(passing_inventory),
        "continuation_results": [
            {"name": name, "status": "pass", "exit_status": 0,
             "ctest_names": ["state_fetch_forks", "state_fetch_omission_controls"]}
            for name in FINAL_RECEIPT_CONTRACT["continuation_cases"]
        ],
        "cgb_results": [
            {"name": name, "status": "pass", "exit_status": 0,
             "ctest_names": ["cgb_ppu_boundary", "cgb_ppu_boundary_controls"]}
            for name in FINAL_RECEIPT_CONTRACT["cgb_modes"]
        ],
        "legacy_perf_receipt": {"status": "pass", "path": "legacy.json", "sha256": "0" * 64,
                                 "workflow_run": "workflow.json", "run_id": "1", "attempt": "1"},
        "supplemental_perf_receipt": {"status": "pass", "path": "supplemental.json", "sha256": "0" * 64,
                                      "workflow_run_id": "1", "workflow_attempt": "1"},
        "raw_artifact_hashes": {"raw.bin": "0" * 64},
        "process_statuses": {name: 0 for name in process_names},
        "cleanup_status": "clean",
    }
    for label, mutate, diagnostic in (
        ("wrong-process-status", lambda r: r["process_statuses"].update(suite=1), "process statuses"),
        ("stale-receipt", lambda r: r.update(final_revision="0" * 40), "revision is stale"),
        ("partial-suite", lambda r: r["suite_results"].pop(), "suite inventory is partial"),
    ):
        candidate = copy.deepcopy(minimal)
        mutate(candidate)
        expect_reject(label, lambda candidate=candidate:
                      validate_final_receipt(root, head, report, candidate, Path("."), final_blob, snapshot), diagnostic)
        controls += 1

    for label, rows, expected_names, ctest_names in (
        ("duplicate-continuation-category", minimal["continuation_results"],
         tuple(FINAL_RECEIPT_CONTRACT["continuation_cases"]),
         ["state_fetch_forks", "state_fetch_omission_controls"]),
        ("duplicate-cgb-category", minimal["cgb_results"], tuple(FINAL_RECEIPT_CONTRACT["cgb_modes"]),
         ["cgb_ppu_boundary", "cgb_ppu_boundary_controls"]),
    ):
        candidate_rows = copy.deepcopy(rows)
        candidate_rows.append(copy.deepcopy(candidate_rows[0]))
        expect_reject(label, lambda candidate_rows=candidate_rows, expected_names=expected_names,
                      ctest_names=ctest_names: validate_category_results(
                          candidate_rows, expected_names, ctest_names, "category"),
                      "incomplete or duplicated")
        controls += 1

    corpus = snapshot[CORPUS_DOC_PATH]["raw"].decode("utf-8", "strict")
    unreleased = snapshot[UNRELEASED_DOC_PATH]["raw"].decode("utf-8", "strict")
    if support_documents_ready(markdown, corpus, unreleased):
        validate_support_documents(report, corpus, unreleased)
        positives += 1
        for label, ctext, utext, expected in (
            ("missing-corpus-link", corpus.replace("28-EVIDENCE.md", "missing-report.md"), unreleased, "current corpus/support documentation"),
            ("stale-current-claim", corpus + "\nThe current implementation's bounded run passed.\n", unreleased, "still frames Phase 25"),
            ("dropped-exclusion-doc", corpus.replace(EXCLUDED_CASES[0], "removed-case"), unreleased, "omits excluded Mealybug"),
        ):
            expect_reject(label, lambda ctext=ctext, utext=utext:
                          validate_support_documents(report, ctext, utext), expected)
            controls += 1
    else:
        # Task 1 commits the report/checker first; Task 2 supplies current-doc links.
        # Exercise the report parser now and add document/link mutations once those links exist.
        controls += 0

    baseline = protected_map(root, resolved_revision(root, PRE_PHASE_REV))
    changed_protected = copy.deepcopy(baseline)
    protected_path = "docs/support/v0.4.0.md"
    if protected_path in changed_protected:
        changed_protected[protected_path]["blob"] = "0" * 40
        expect_reject("protected-release-bytes", lambda: compare_protected_maps(baseline, changed_protected),
                      "protected v0.4 release/archive path identities changed")
        controls += 1
    validate_protected_v04(root, resolved_revision(root, head))

    # Ensure the live support ledger exposes the current-only mode wired to this parser.
    support_checker = snapshot[SUPPORT_CHECKER_PATH]["raw"].decode("utf-8", "strict")
    if "--check-ppu-unreleased" in support_checker and "check_ppu_unreleased" in support_checker:
        positives += 1
    else:
        raise Reject("support ledger is not wired to the PPU unreleased checker mode")
    print(f"ppu-qualification controls pass positives={positives} controls={controls} "
          f"source_paths={len(SOURCE_PATHS)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-contract", action="store_true")
    mode.add_argument("--check-final", action="store_true")
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--write-report", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--rev", help="full immutable 40-character commit id")
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--artifact-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.write_report:
            write_report(ROOT)
            return 0
        if args.self_test:
            return self_test(ROOT)
        if not args.rev:
            parser.error("--check-contract and --check-final require --rev FULL_SHA")
        if args.check_contract:
            return check_contract(ROOT, args.rev)
        if args.check_final:
            return check_final(ROOT, args.rev, args.receipt, args.artifact_dir)
    except (Reject, OSError, subprocess.SubprocessError, UnicodeDecodeError, KeyError, TypeError) as error:
        print(f"ppu-qualification rejected: {str(error)[:240]}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
