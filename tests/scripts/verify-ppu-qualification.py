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
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any
from unittest import mock
import xml.etree.ElementTree as ET
import zipfile


class Reject(ValueError):
    """A source, claim, or receipt contract failed closed."""


ROOT = Path(__file__).resolve().parents[2]
PLANNING_DIRECTORY = ".planning"
PHASE_DIRECTORY_COMPONENT = "phases"
ARCHIVED_PHASE_DIRECTORY_COMPONENT = "v0.5-phases"
PHASE_ARTIFACT_ROOT = PurePosixPath(PLANNING_DIRECTORY) / PHASE_DIRECTORY_COMPONENT
ARCHIVED_PHASE_ARTIFACT_ROOT = (PurePosixPath(PLANNING_DIRECTORY) / "milestones" /
                                ARCHIVED_PHASE_DIRECTORY_COMPONENT)
PHASE28_SLUG = "GB-28-continuation-performance-and-scope-qualification"


def resolve_phase_artifact_root(root: Path) -> PurePosixPath:
    """Resolve exactly one v0.5 phase root: live tree or milestone archive.

    Both-present and neither-present are distinct fail-closed errors. A live
    duplicate can therefore never shadow archived evidence, and the report
    path, Phase 25/27 source paths, and the source allowlist all derive from
    this one resolved root.
    """
    probe = PurePosixPath(PHASE28_SLUG) / "28-EVIDENCE.md"
    present = [candidate for candidate in (PHASE_ARTIFACT_ROOT, ARCHIVED_PHASE_ARTIFACT_ROOT)
               if root.joinpath(*candidate.parts, *probe.parts).is_file()]
    if len(present) == 2:
        raise Reject("v0.5 phase report exists in both the live tree and the archive; "
                     "refusing to choose an ambiguous layout")
    if not present:
        raise Reject("v0.5 phase report is missing from both the live tree and the archive")
    return present[0]


PHASE_ROOT = resolve_phase_artifact_root(ROOT)
PHASE = (PHASE_ROOT / PHASE28_SLUG).as_posix()
PHASE25 = PHASE_ROOT / "GB-25-admit-dmg-ppu-fixtures-and-controls"
PHASE27 = PHASE_ROOT / "GB-27-window-and-object-timing"
REPORT_PATH = f"{PHASE}/28-EVIDENCE.md"
RECEIPT_PATH = "build/phase28/qualification-recovery/final-receipt.json"
BASELINE_PATH = (PHASE25 / "25-BASELINE.json").as_posix()
BASELINE_EVIDENCE_PATH = (PHASE25 / "25-EVIDENCE.md").as_posix()
CORPUS_DOC_PATH = "docs/ppu-corpus.md"
UNRELEASED_DOC_PATH = "docs/support/unreleased.md"
SOURCE_CHECKER_PATH = "tests/scripts/verify-ppu-fixtures.py"
SUPPORT_CHECKER_PATH = "tests/scripts/verify-support-ledger.py"
MANIFEST_PATH = "fixtures/ppu/manifest.json"
SOURCES_PATH = "fixtures/ppu/SOURCES.md"
PRE_PHASE_REV = "2e74c7455af72b88eaa0729d2c0b461d5ad2e405"
QUALIFICATION_BRANCH = "gsd/phase-28-continuation-performance-and-scope-qualification"
QUALIFICATION_REPOSITORY = "szTheory/gabbaboy"
# Command prefix for the local GitHub CLI. The Windows self-test overrides this
# with an explicit interpreter invocation because Windows cannot execute an
# extensionless PATH shim the way POSIX can.
GITHUB_CLI: tuple[str, ...] = ("gh",)
QUALIFICATION_WORKFLOW = ".github/workflows/ci.yml"
PREFLIGHT_BRANCH = "gsd/phase-28-observability-preflight"
PREFLIGHT_REF = f"refs/heads/{PREFLIGHT_BRANCH}"
PREFLIGHT_WORKFLOW = ".github/workflows/phase28-observability-preflight.yml"
PREFLIGHT_JOB = "record"
PREFLIGHT_RECORD = "preflight-record.json"
PREFLIGHT_EVIDENCE_DIRECTORY = PurePosixPath(
    "build/phase28/qualification-recovery/preflight-d330"
)
PREFLIGHT_ARTIFACT_PREFIX = "phase28-observability-preflight"
PREFLIGHT_SCHEMA = "gabbaboy.phase28-observability-preflight.v1"
PREFLIGHT_EVENT = "workflow_dispatch"
PREFLIGHT_INTENT_SCHEMA = "gabbaboy.phase28-observability-preflight-intent.v2"
PREFLIGHT_DISPATCH_CHANNELS = {"gh-cli", "actions-ui"}
PREFLIGHT_API_FILES = (
    "workflow-run.json", "workflow-attempt.json", "workflow.json", "workflow-jobs.json", "workflow-artifacts.json",
)
HOSTED_SUITE_SCHEMA = "gabbaboy.ppu-qualification-hosted-suite.v1"
HOSTED_SUITE_FILES = (
    "suite-inventory.json", "suite-junit.xml", "reports/state-fetch-forks.json",
    "reports/state-fetch-omission-controls.json", "reports/cgb-ppu-current.json",
)
HOSTED_API_FILES = (
    "perf/workflow-run.json", "perf/workflow-attempt.json", "perf/workflow.json",
    "perf/workflow-jobs.json", "perf/workflow-checks.json", "perf/workflow-artifacts.json",
)
HOSTED_JOBS = {"changes", "native-linux-x64", "perf-gate"}
PR_ONLY_JOBS = {
    "planning-checks", "native-macos-arm64", "native-windows-x64", "linux-asan-ubsan",
    "linux-asan-ubsan-tests", "linux-asan-ubsan-acceptance", "cmake-floor-3.25.3",
    "player-gate", "macos-player-package", "required-native",
}
HOSTED_SUITE_COMMAND = [
    "ctest", "--test-dir", "build", "-T", "Test", "--no-compress-output",
    "--test-output-size-passed", "16777216", "--output-on-failure", "--no-tests=error",
    "--output-junit",
]
HOSTED_INVENTORY_COMMAND = ["ctest", "--test-dir", "build", "--show-only=json-v1"]
HOSTED_SUITE_PUBLIC_FILES = {"suite-receipt.json", "suite-originals.cms"}
HOSTED_PERF_FILES = {
    "perf-gate-receipt.json", "phase28/perf/legacy-perf-gate-receipt.json",
    "phase28/perf/ppu-cost-receipt.json", "phase28/perf/cachegrind.ir.1.out",
    "phase28/perf/cachegrind.ir.2.out", "phase28/perf/cachegrind.ir.1.log",
    "phase28/perf/cachegrind.ir.2.log", "phase28/perf/probe-validate.stdout.txt",
    "phase28/perf/probe-measure.1.stdout.txt", "phase28/perf/probe-measure.2.stdout.txt",
}
PHASE25_SOURCE_REV = "9e7458fdf93b458786cc3b2abf35aa74cb0f75f1"
PHASE25_FIXTURE_SOURCE_REV = "31510e12eea6286d36eea060a6adde755e1067aa"
MAX_BLOB_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 32 * 1024 * 1024
MAX_REPORT_BYTES = 512 * 1024
MAX_RECEIPT_BYTES = 2 * 1024 * 1024
GITHUB_REQUEST_SECONDS = 10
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
    ".github/scripts/verify-test-inventory.sh",
    ".github/scripts/verify-workflow-policy.py",
    ".github/workflows/ci.yml",
    PREFLIGHT_WORKFLOW,
    "tests/cmake/ci-lanes.cmake",
    ".planning/milestones/v0.4-REQUIREMENTS.md",
    ".planning/milestones/v0.4-ROADMAP.md",
    BASELINE_PATH,
    BASELINE_EVIDENCE_PATH,
    *((PHASE27 / file).as_posix() for file in ("27-06-SUMMARY.md", "27-EVIDENCE.md", "27-VERIFICATION.md")),
    f"{PHASE}/28-01-SUMMARY.md",
    f"{PHASE}/28-02-SUMMARY.md",
    f"{PHASE}/28-03-SUMMARY.md",
    f"{PHASE}/28-04-SUMMARY.md",
    f"{PHASE}/28-05-PLAN.md",
    f"{PHASE}/28-06-PLAN.md",
    f"{PHASE}/28-07-PLAN.md",
    "docs/ppu-corpus.md",
    "docs/model-gates.md",
    "docs/state-format.md",
    "docs/support/unreleased.md",
    "docs/support/v0.4.0.md",
    "fixtures/ppu/SOURCES.md",
    "fixtures/ppu/history/phase25-original-nine-case-manifest.json",
    "fixtures/ppu/manifest.json",
    "include/gabbaboy/gabbaboy.h",
    "src/core/gabbaboy.c",
    "src/core/gabbaboy_test.h",
    "src/core/gbb_accept_input.h",
    "tests/CMakeLists.txt",
    "tests/baseline/perf-gate-v1.txt",
    "tests/data/cgb-ppu-baseline.json",
    "tests/data/ppu-cost-workload.json",
    "tests/data/state-compatibility.json",
    "tests/data/state-forks.json",
    "tests/data/workflow-policy-controls.json",
    "tests/expected-tests.txt",
    "tests/fuzz_core.c",
    "tests/measure_core.c",
    "tests/measure_ppu.c",
    "tests/scripts/run-perf-gate.sh",
    "tests/scripts/run-ppu-cost.sh",
    "tests/scripts/run-ppu-qualification.py",
    "tests/scripts/verify-cgb-ppu-boundary.py",
    "tests/scripts/verify-perf-gate.py",
    "tests/scripts/verify-planning-labels.py",
    "tests/scripts/verify-ppu-cost.py",
    "tests/scripts/verify-ppu-fixtures.py",
    "tests/scripts/verify-ppu-qualification.py",
    "tests/scripts/verify-state-contract.py",
    "tests/scripts/verify-state-forks.py",
    "tests/scripts/verify-state-pins.py",
    "tests/scripts/verify-support-ledger.py",
    "tests/scripts/verify-workflow-policy-coverage.py",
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
                       "tests/CMakeLists.txt", "tests/expected-tests.txt", "tests/data/workflow-policy-controls.json",
                       PREFLIGHT_WORKFLOW},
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
    "hosted_workflow",
}
FINAL_RECEIPT_CONTRACT = {
    "status": "not-collected",
    "receipt_path": RECEIPT_PATH,
    "required_fields": sorted(FINAL_RECEIPT_KEYS),
    "exact_final_head": True,
    "suite": "complete configured unfiltered CTest inventory; one pass and exit 0 for every entry",
    "suite_artifacts": ["suite-inventory.json", "suite-junit.xml"],
    "suite_command": HOSTED_SUITE_COMMAND[1:] + ["cgb-corpus-ctest-<observed-run-nonce>.xml"],
    "continuation_cases": ["background_fetch", "fifo_push", "window_restart", "object_fetch"],
    "continuation_origins": ["guest_reached", "public_loader_seeded"],
    "cgb_modes": ["cgb_native", "dmg_compatibility"],
    "legacy_cost": "actual unchanged legacy evaluator receipt with pass verdict",
    "supplemental_cost": "two actual raw Cachegrind Ir observations; evidence only, no new threshold",
    "raw_artifacts": "artifact-dir-relative paths with SHA-256 values checked against retained bytes",
    "legacy_receipt": "path, SHA-256, and exact workflow run/attempt response validated by verify-perf-gate.py",
    "supplemental_receipt": "path, SHA-256, run/attempt, and raw Ir files validated by verify-ppu-cost.py",
    "hosted_workflow": (
        "authenticated GitHub run and attempt records plus attempt-1 job, check, and artifact readbacks "
        "bind native-linux-x64 and perf-gate to the same successful push"
    ),
    "preflight": (
        "D-332 permits one narrow path-guard correction after the D-331 review finding, then the still-unspent single D-330 no-test workflow_dispatch record preflight after the terminal D-327 readback. Its authenticated exact-run, single-job, timestamped output-log, and run-bound artifact checks must pass before the qualification push; it is not qualification evidence"
    ),
    "preflight_receipt": "build/phase28/qualification-recovery/preflight-d330/preflight-receipt.json",
    "suite_deadline": "existing 60-minute native-linux job; separate 600-second Cachegrind cap",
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
        if os.name == "nt":
            # Git for Windows stores no executable filesystem bit, so the tracked
            # tree entry (not os.access) is the authoritative mode here.
            mode = entries.get(path, {}).get("mode", "100644")
        else:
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
        raise Reject("current corpus/support documentation does not identify the Phase 28 evidence report")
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


def validate_fetch_receipts(state_checker, rev: str, spec_raw: bytes, source: str,
                            cuts_raw: bytes, omission_report: dict[str, Any]) -> None:
    spec = decode_json(spec_raw, "pinned continuation specification", MAX_BLOB_BYTES)
    state_report = decode_json(cuts_raw, "focused fetch forks", MAX_RAW_ARTIFACT_BYTES)
    try:
        state_checker.validate_fetch_report_identity(state_report, rev, spec_raw, source)
        fixtures = state_checker.fetch_cut_fixtures(spec)
        for fixture, row in zip(fixtures, state_report["cases"]):
            case = f"generated:{fixture['id']}:dmg"
            budget = fixture["prefix_budgets"]["dmg"]
            if (row.get("id") != case or row.get("profile") != "dmg" or row.get("prefix_budget") != budget or
                    any(row.get(key) != fixture.get(key) for key in
                        ("source", "sha256", "size_bytes", "boundary_origin", "boundary_predicate")) or
                    not HEX64.fullmatch(str(row.get("stdout_sha256")))):
                raise Reject("focused cut fixture identity or origin differs")
            state_checker.validate_fetch_cut_boundary(fixture, row["boundary_predicates"])
            for label, requirement in (("field", "required_fields"), ("category", "required_categories")):
                observations = row[f"{label}_witnesses"]
                if (any(item.get("case") != case for item in observations) or
                        not set(fixture.get(requirement, [])) <= {item.get("id") for item in observations}):
                    raise Reject(f"focused cut omits its required {label} witnesses")
            seeds = row["seed_boundaries"]
            if len(seeds) != 1:
                raise Reject("focused cut lacks one measured public run boundary")
            seed, = seeds
            consumed = int(seed["consumed"])
            if (seed["case"] != case or int(seed["requested"]) != budget or
                    not 0 < consumed <= budget or int(seed["time"]) != consumed or int(seed["reason"]) < 0):
                raise Reject("focused cut measured public run differs from the declared boundary")
            seeded = fixture.get("seeded_wire_fields", [])
            expected = ([{"case": case, "fields": ",".join(seeded),
                          "origin": fixture.get("seed_origin", "crc-valid-public-load")}] if seeded else [])
            witnesses = [{key: seed.get(key) for key in ("case", "fields", "origin")}
                         for seed in row["public_state_seeds"]]
            if witnesses != expected:
                raise Reject("focused cut public-load origin or seeded fields differ")
    except Exception as error:
        raise Reject(f"final continuation report failed immutable validation: {error}") from None

    required_omission_identity = {
        "schema": "gabbaboy-state-fetch-omissions-v1", "rev": rev,
        "spec_sha256": hashlib.sha256(spec_raw).hexdigest(), "cut_report_sha256": hashlib.sha256(cuts_raw).hexdigest(),
        "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
    }
    positive_runner = state_report.get("runner_sha256")
    mutant_runner = omission_report.get("runner_sha256")
    if (not HEX64.fullmatch(str(positive_runner)) or not HEX64.fullmatch(str(mutant_runner)) or
            positive_runner == mutant_runner or
            any(omission_report.get(key) != value for key, value in required_omission_identity.items())):
        raise Reject("final continuation refusal report differs from the exact source and focused cuts")
    try:
        manifest = state_checker.validate_fetch_omission_manifest(spec, state_report)
    except Exception as error:
        raise Reject(f"final continuation refusal report failed immutable validation: {error}") from None
    omission_rows = omission_report.get("omissions")
    if (not isinstance(omission_rows, list) or len(omission_rows) != len(manifest) or
            {row.get("field") for row in omission_rows if isinstance(row, dict)} !=
            {row.get("field") for row in manifest if isinstance(row, dict)}):
        raise Reject("final continuation refusal report omits or duplicates a declared refusal")
    expected_rows = {row["field"]: row for row in manifest}
    for row in omission_rows:
        if (not isinstance(row, dict) or not isinstance(row.get("expected_observations"), list) or
                not isinstance(row.get("observed_observations"), list) or
                row["expected_observations"] != expected_rows[row["field"]]["expected_observations"] or
                row.get("case") != expected_rows[row["field"]]["case"] or
                row.get("expected_observations") != row.get("observed_observations") or
                row.get("mutant_runner_sha256") != mutant_runner or
                any(not isinstance(row.get(key), str) or not HEX64.fullmatch(row[key])
                    for key in ("baseline_stdout_sha256", "mutant_stdout_sha256", "mutant_runner_sha256"))):
            raise Reject("final continuation refusal report has incomplete raw or negative-control evidence")


def validate_focused_reports(root: Path, artifact_dir: Path, rev: str, raw_hashes: dict[str, str],
                             snapshot: dict[str, dict[str, Any]]) -> None:
    cuts = "reports/state-fetch-forks.json"
    omissions = "reports/state-fetch-omission-controls.json"
    cgb = "reports/cgb-ppu-current.json"
    if not {cuts, omissions, cgb}.issubset(raw_hashes):
        raise Reject("final receipt omits the continuation or CGB focused reports")
    state_checker = load_source_module(root, "tests/scripts/verify-state-forks.py", snapshot)
    validate_fetch_receipts(state_checker, rev, snapshot["tests/data/state-forks.json"]["raw"],
                            snapshot["src/core/gabbaboy.c"]["raw"].decode("utf-8", "strict"),
                            artifact_file(artifact_dir, cuts),
                            decode_json(artifact_file(artifact_dir, omissions), omissions, MAX_RAW_ARTIFACT_BYTES))
    cgb_checker = load_source_module(root, "tests/scripts/verify-cgb-ppu-boundary.py", snapshot)
    cgb_report = decode_json(artifact_file(artifact_dir, cgb), cgb, MAX_RAW_ARTIFACT_BYTES)
    baseline_path = "tests/data/cgb-ppu-baseline.json"
    build = cgb_report.get("candidate_build_identity")
    sources = {
        path: {"git_blob": snapshot[path]["blob"], "sha256": hashlib.sha256(snapshot[path]["raw"]).hexdigest()}
        for path in cgb_checker.CANDIDATE_SOURCE_PATHS
    }
    exe = cgb_report.get("candidate_executable_sha256")
    if (cgb_report.get("schema") != "cgb-ppu-comparison-v1" or
            cgb_report.get("comparison_kind") != "live-focused" or
            cgb_report.get("baseline_revision") != cgb_checker.BASELINE_REVISION or
            cgb_report.get("baseline_blob") != snapshot[baseline_path]["blob"] or
            cgb_report.get("candidate_build_revision") != rev or
            cgb_report.get("candidate_source_blobs") != sources or not isinstance(build, dict) or
            build.get("build_revision") != rev or build.get("build_qualified") != 1 or
            build.get("compiled_source_blobs") != sources or
            not HEX64.fullmatch(str(exe)) or build.get("executable_sha256") != exe):
        raise Reject("final CGB report is stale or differs from the immutable software boundary")
    baseline = decode_json(snapshot[baseline_path]["raw"],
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


def positive_id(value: object) -> bool:
    return type(value) is int and value > 0


def github_api_bytes(
        endpoint: str, limit: int = MAX_RECEIPT_BYTES, *, allow_escape_sequences: bool = False) -> bytes:
    """Make one bounded, credential-safe API download using the local GitHub CLI."""
    env = os.environ.copy()
    env.pop("GH_DEBUG", None)
    env["GH_PROMPT_DISABLED"] = "1"
    deadline = time.monotonic() + GITHUB_REQUEST_SECONDS
    command = [*GITHUB_CLI, "api"]
    if allow_escape_sequences:
        allowed_log_endpoint = (
            rf"repos/{re.escape(QUALIFICATION_REPOSITORY)}/actions/jobs/[1-9][0-9]*/logs")
        if not re.fullmatch(allowed_log_endpoint, endpoint):
            raise Reject("terminal escape sequences are allowed only for bounded Actions job-log downloads")
        command.append("--allow-escape-sequences")
    command.extend([
        "--hostname", "github.com", "--method", "GET",
        "--header", "Accept: application/vnd.github+json", endpoint,
    ])
    try:
        process = subprocess.Popen(
            command,
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
    except OSError:
        raise Reject("authenticated GitHub API read requires the local gh CLI") from None

    # Read one byte beyond the cap so an oversized response cannot pass as a prefix.
    with process:
        data = []
        stdout_fd = process.stdout.fileno()

        def read_response() -> None:
            output = bytearray()
            try:
                while len(output) <= limit:
                    chunk = os.read(stdout_fd, min(65536, limit + 1 - len(output)))
                    if not chunk:
                        break
                    output.extend(chunk)
            except OSError:
                return
            data.append(bytes(output))

        reader = threading.Thread(target=read_response, daemon=True)
        reader.start()
        reader.join(max(0, deadline - time.monotonic()))
        if reader.is_alive() or not data or len(data[0]) > limit:
            process.kill()
            raise Reject("authenticated GitHub API read exceeded its bounds or returned no readable response")
        try:
            status = process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            process.kill()
            raise Reject("authenticated GitHub API read exceeded its deadline") from None
        if status != 0:
            raise Reject("authenticated GitHub API read failed for the required account or Actions record")
    return data[0]


def github_api_read(endpoint: str) -> dict[str, Any]:
    """Make one bounded, credential-safe JSON read using the local GitHub CLI."""
    raw = github_api_bytes(endpoint, MAX_RECEIPT_BYTES)
    try:
        return decode_json(raw, "GitHub API response", MAX_RECEIPT_BYTES)
    except (Reject, ValueError, RecursionError):
        raise Reject("authenticated GitHub API response was malformed") from None


def _preflight_log_text(raw: bytes) -> str:
    if not raw or len(raw) > MAX_RECEIPT_BYTES:
        raise Reject("preflight job logs are empty or exceed their byte bound")
    if raw.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                rows = archive.infolist()
                if not rows or len(rows) > 20 or sum(row.file_size for row in rows) > MAX_RECEIPT_BYTES:
                    raise Reject("preflight log archive is empty or exceeds its member bounds")
                parts = []
                for row in rows:
                    member = PurePosixPath(row.filename)
                    mode = stat.S_IFMT(row.external_attr >> 16)
                    if (row.is_dir() or member.is_absolute() or "\\" in row.filename or
                            any(item in ("", ".", "..") for item in member.parts) or
                            mode not in (0, stat.S_IFREG)):
                        raise Reject("preflight log archive contains an unsafe member")
                    with archive.open(row) as stream:
                        body = stream.read(row.file_size + 1)
                    if len(body) != row.file_size:
                        raise Reject("preflight log member changed while reading")
                    parts.append(body.decode("utf-8", "strict"))
                return "\n".join(parts)
        except Reject:
            raise
        except (OSError, UnicodeDecodeError, zipfile.BadZipFile, RuntimeError) as error:
            raise Reject(f"preflight job log archive is unreadable: {error}") from None
    try:
        return raw.decode("utf-8", "strict")
    except UnicodeDecodeError:
        raise Reject("preflight job logs are not UTF-8") from None


def _preflight_logged_records(log_text: str) -> list[str]:
    """Read timestamped Actions output lines, excluding echoed workflow source."""
    without_sgr = re.sub(r"\x1b\[[0-?]*[ -/]*m", "", log_text)
    return re.findall(
        r"(?m)^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z[ \t]+"
        r"PHASE28_PREFLIGHT_RECORD ([^\r\n]+)$",
        without_sgr,
    )


def workflow_run_path_matches(value: object, workflow_path: str, branch: str) -> bool:
    """Match GitHub's bare or ref-qualified workflow path forms exactly."""
    return isinstance(value, str) and value in {
        workflow_path, f"{workflow_path}@{branch}", f"{workflow_path}@refs/heads/{branch}",
    }


def preflight_run_list_matches(row: object, rev: str, workflow_id: int) -> bool:
    """Select only the exact candidate's manual workflow run, including event identity."""
    return (isinstance(row, dict) and row.get("head_sha") == rev and
            row.get("head_branch") == PREFLIGHT_BRANCH and row.get("event") == PREFLIGHT_EVENT and
            row.get("workflow_id") == workflow_id and
            workflow_run_path_matches(row.get("path"), PREFLIGHT_WORKFLOW, PREFLIGHT_BRANCH))


def validate_preflight_intent(intent: object, rev: str) -> dict[str, Any]:
    """Bind the one dispatch to its reviewed candidate, workflow identity and pre-update ref."""
    expected_keys = {
        "schema", "qualification_revision", "preflight_ref", "event", "workflow_id",
        "workflow_path", "prior_ref_sha", "expected_artifact", "dispatch_channel",
    }
    if not isinstance(intent, dict) or set(intent) != expected_keys:
        raise Reject("durable preflight intent fields differ from the one-dispatch contract")
    if (intent.get("schema") != PREFLIGHT_INTENT_SCHEMA or
            intent.get("qualification_revision") != rev or
            intent.get("preflight_ref") != PREFLIGHT_REF or
            intent.get("event") != PREFLIGHT_EVENT or
            intent.get("workflow_path") != PREFLIGHT_WORKFLOW or
            intent.get("expected_artifact") != f"{PREFLIGHT_ARTIFACT_PREFIX}-<run-id>-1"):
        raise Reject("durable preflight intent differs from the exact candidate, ref, event, workflow or artifact contract")
    if not positive_id(intent.get("workflow_id")):
        raise Reject("durable preflight intent has an invalid workflow ID")
    if not HEX40.fullmatch(intent.get("prior_ref_sha", "")):
        raise Reject("durable preflight intent has an invalid prior preflight ref SHA")
    if intent.get("dispatch_channel") not in PREFLIGHT_DISPATCH_CHANNELS:
        raise Reject("durable preflight intent has an unsupported dispatch channel")
    return intent


def open_preflight_claim(path: Path) -> int:
    """Exclusively claim the one preflight readback; a duplicate must not mutate evidence."""
    try:
        return os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise Reject("preflight attempt is already claimed; duplicate readback is not permitted") from None


def validate_preflight_records(records: dict[str, dict[str, Any]], rev: str,
                               logs_raw: bytes, artifact_zip: bytes,
                               expected_workflow_id: int) -> dict[str, Any]:
    """Verify authenticated run/job/log/artifact snapshots for one exact manual dispatch."""
    if not HEX40.fullmatch(rev):
        raise Reject("preflight revision must be a full immutable commit id")
    if set(records) != set(PREFLIGHT_API_FILES):
        raise Reject("preflight API snapshot set is incomplete or contains unknown records")
    run, attempt, workflow, jobs, artifacts = (records[path] for path in PREFLIGHT_API_FILES)
    repository = run.get("repository")
    repository_id = repository.get("id") if isinstance(repository, dict) else None
    run_id = run.get("id")
    workflow_id = run.get("workflow_id")
    if (not isinstance(repository, dict) or repository.get("full_name") != QUALIFICATION_REPOSITORY or
            not all(map(positive_id, (repository_id, run_id, workflow_id)))):
        raise Reject("preflight run is missing its repository, run or workflow identity")
    if workflow_id != expected_workflow_id:
        raise Reject("preflight workflow ID differs from the durable dispatch intent")
    expected_run = {
        "id": run_id, "workflow_id": workflow_id, "head_sha": rev,
        "head_branch": PREFLIGHT_BRANCH, "event": PREFLIGHT_EVENT,
        "run_attempt": 1, "status": "completed", "conclusion": "success",
    }
    for row in (run, attempt):
        if (any(row.get(key) != value for key, value in expected_run.items()) or
                not workflow_run_path_matches(row.get("path"), PREFLIGHT_WORKFLOW, PREFLIGHT_BRANCH) or
                type(row.get("run_attempt")) is not int):
            raise Reject(f"preflight run or attempt is not the successful attempt-1 {PREFLIGHT_EVENT} for the exact revision")
        head_repository = row.get("head_repository")
        run_repository = row.get("repository")
        if (not isinstance(run_repository, dict) or run_repository.get("id") != repository_id or
                run_repository.get("full_name") != QUALIFICATION_REPOSITORY or
                not isinstance(head_repository, dict) or head_repository.get("id") != repository_id or
                head_repository.get("full_name") != QUALIFICATION_REPOSITORY):
            raise Reject("preflight head repository differs from the project repository")
    if (workflow.get("id") != workflow_id or workflow.get("path") != PREFLIGHT_WORKFLOW or
            workflow.get("name") != "phase28-observability-preflight" or workflow.get("state") != "active"):
        raise Reject("preflight workflow definition differs from the dedicated workflow")

    job_rows = jobs.get("jobs")
    if (jobs.get("total_count") != 1 or not isinstance(job_rows, list) or len(job_rows) != 1 or
            not isinstance(job_rows[0], dict)):
        raise Reject("preflight must have exactly one authenticated job record")
    job = job_rows[0]
    job_id = job.get("id")
    if (job.get("name") != PREFLIGHT_JOB or not positive_id(job_id) or job.get("run_id") != run_id or
            job.get("head_sha") != rev or job.get("status") != "completed" or job.get("conclusion") != "success" or
            ("run_attempt" in job and (type(job["run_attempt"]) is not int or job["run_attempt"] != 1))):
        raise Reject("preflight job identity, attempt or conclusion differs from the exact run")
    steps = job.get("steps")
    required_steps = {
        "Write the run-bound preflight record",
        "Upload the run-bound preflight record",
    }
    if not isinstance(steps, list) or any(not isinstance(step, dict) for step in steps):
        raise Reject("preflight job has no readable step record")
    by_name = {step.get("name"): step for step in steps if isinstance(step.get("name"), str)}
    allowed_runner_steps = {"Set up job", "Complete job", "Post Upload the run-bound preflight record"}
    if (len(by_name) != len(steps) or not required_steps <= set(by_name) or
            set(by_name) - required_steps - allowed_runner_steps or
            any(step.get("status") != "completed" or step.get("conclusion") != "success"
                for step in by_name.values())):
        raise Reject("preflight job steps are incomplete, extra or unsuccessful")

    artifact_rows = artifacts.get("artifacts")
    if (not isinstance(artifact_rows, list) or len(artifact_rows) != artifacts.get("total_count") or
            len(artifact_rows) != 1 or not isinstance(artifact_rows[0], dict)):
        raise Reject("preflight artifact API readback must contain exactly one artifact")
    artifact = artifact_rows[0]
    artifact_id = artifact.get("id")
    artifact_name = f"{PREFLIGHT_ARTIFACT_PREFIX}-{run_id}-1"
    expected_origin = {
        "id": run_id, "repository_id": repository_id, "head_repository_id": repository_id,
        "head_branch": PREFLIGHT_BRANCH, "head_sha": rev,
    }
    if (not positive_id(artifact_id) or artifact.get("name") != artifact_name or
            not positive_id(artifact.get("size_in_bytes")) or artifact.get("expired") is not False or
            artifact.get("workflow_run") != expected_origin or
            artifact.get("archive_download_url") !=
            f"https://api.github.com/repos/{QUALIFICATION_REPOSITORY}/actions/artifacts/{artifact_id}/zip" or
            not re.fullmatch(r"sha256:[0-9a-f]{64}", str(artifact.get("digest")))):
        raise Reject("preflight artifact name, run binding, size, digest or availability is invalid")
    if len(artifact_zip) != artifact["size_in_bytes"] or \
            hashlib.sha256(artifact_zip).hexdigest() != artifact["digest"].removeprefix("sha256:"):
        raise Reject("preflight artifact archive bytes differ from authenticated size or digest")
    members = read_hosted_members(artifact_zip, {PREFLIGHT_RECORD})
    record = decode_json(members[PREFLIGHT_RECORD], "preflight artifact record", MAX_RECEIPT_BYTES)
    expected_record = {
        "schema": PREFLIGHT_SCHEMA,
        "repository": QUALIFICATION_REPOSITORY,
        "workflow_path": PREFLIGHT_WORKFLOW,
        "workflow_ref": f"{QUALIFICATION_REPOSITORY}/{PREFLIGHT_WORKFLOW}@{PREFLIGHT_REF}",
        "run_id": run_id,
        "run_attempt": 1,
        "event": PREFLIGHT_EVENT,
        "ref": PREFLIGHT_REF,
        "sha": rev,
    }
    if record != expected_record:
        raise Reject("preflight artifact record differs from the authenticated run, attempt, workflow, ref or SHA")
    log_text = _preflight_log_text(logs_raw)
    matches = _preflight_logged_records(log_text)
    if len(matches) != 1:
        raise Reject("preflight job logs are inaccessible, empty or missing the unique record marker")
    logged_record = decode_json(matches[0].encode("utf-8"), "preflight job log record", MAX_RECEIPT_BYTES)
    if logged_record != expected_record:
        raise Reject("preflight job log record differs from the authenticated run and artifact")
    return {
        "schema": "gabbaboy.phase28-observability-preflight-receipt.v1",
        "status": "pass",
        "qualification_revision": rev,
        "repository": QUALIFICATION_REPOSITORY,
        "preflight_ref": PREFLIGHT_REF,
        "workflow_path": PREFLIGHT_WORKFLOW,
        "run_id": run_id,
        "run_attempt": 1,
        "job_id": job_id,
        "artifact_id": artifact_id,
        "artifact_name": artifact_name,
        "artifact_size": len(artifact_zip),
        "artifact_sha256": hashlib.sha256(artifact_zip).hexdigest(),
        "record_sha256": hashlib.sha256(members[PREFLIGHT_RECORD]).hexdigest(),
        "logs_sha256": hashlib.sha256(logs_raw).hexdigest(),
    }


def _write_preflight_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(raw)
    os.replace(temporary, path)


def validate_preflight_evidence_path(root: Path, evidence_dir: Path, receipt_path: Path) -> None:
    """Bind evidence writes to the exact D-330 directory and reject symlink components."""
    expected_dir = root.joinpath(*PREFLIGHT_EVIDENCE_DIRECTORY.parts)
    if evidence_dir != expected_dir or receipt_path != expected_dir / "preflight-receipt.json":
        raise Reject("preflight evidence must use its exact ignored Phase 28 recovery path")
    cursor = root
    for part in expected_dir.relative_to(root).parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise Reject("preflight evidence path contains a symlink")


def check_preflight(root: Path, rev: str, evidence_dir: Path, receipt_path: Path) -> int:
    """Capture authenticated GitHub records and retain one terminal preflight result."""
    evidence_dir = Path(os.path.abspath(str(evidence_dir if evidence_dir.is_absolute() else root / evidence_dir)))
    receipt_path = Path(os.path.abspath(str(receipt_path if receipt_path.is_absolute() else root / receipt_path)))
    terminal_path = evidence_dir / "terminal.json"
    claim_path = evidence_dir / "preflight-claim.json"
    if receipt_path.exists() or terminal_path.exists():
        raise Reject("preflight intent is already terminal; a second preflight readback is not permitted")
    intent_path = evidence_dir / "preflight-intent.json"
    claimed = False
    try:
        validate_preflight_evidence_path(root, evidence_dir, receipt_path)
        evidence_dir.mkdir(parents=True, exist_ok=True)
        unexpected = sorted(path.name for path in evidence_dir.iterdir()
                            if path.name != "preflight-intent.json")
        if unexpected:
            raise Reject("preflight evidence directory already contains records from an earlier attempt")
        if receipt_path.name != "preflight-receipt.json" or receipt_path.parent != evidence_dir:
            raise Reject("preflight receipt must use the dedicated evidence directory")
        if intent_path.is_symlink() or not intent_path.is_file():
            raise Reject("durable preflight intent is missing")
        claim_fd = open_preflight_claim(claim_path)
        claimed = True
        with os.fdopen(claim_fd, "w", encoding="utf-8") as claim:
            json.dump({"schema": "gabbaboy.phase28-observability-preflight-claim.v1",
                       "qualification_revision": rev}, claim, sort_keys=True)
            claim.write("\n")
            claim.flush()
            os.fsync(claim.fileno())
        intent = validate_preflight_intent(
            decode_json(read_bounded_file(intent_path, 16 * 1024, "preflight intent"),
                        "preflight intent", 16 * 1024), rev)
        expected_workflow_id = intent["workflow_id"]
        if not HEX40.fullmatch(rev):
            raise Reject("preflight revision must be a full immutable commit id")
        user = github_api_read("user")
        _write_preflight_json(evidence_dir / "auth-user.json", {"id": user.get("id")})
        if not positive_id(user.get("id")):
            raise Reject("authenticated GitHub API read did not identify the active account")
        run_list = github_api_read(
            f"repos/{QUALIFICATION_REPOSITORY}/actions/runs?head_sha={rev}&event={PREFLIGHT_EVENT}&per_page=100")
        _write_preflight_json(evidence_dir / "workflow-runs.json", run_list)
        candidates = run_list.get("workflow_runs")
        if (not isinstance(candidates, list) or run_list.get("total_count") != len(candidates) or
                any(not isinstance(row, dict) for row in candidates)):
            raise Reject("authenticated preflight run listing is malformed or incomplete")
        matches = [row for row in candidates if preflight_run_list_matches(row, rev, expected_workflow_id)]
        if len(matches) != 1:
            raise Reject("authenticated preflight run listing is missing or ambiguous for the exact candidate")
        listed_run = matches[0]
        run_id = listed_run.get("id")
        if not positive_id(run_id):
            raise Reject("authenticated preflight run listing has an invalid run ID")
        base = f"repos/{QUALIFICATION_REPOSITORY}/actions"
        run_path = f"{base}/runs/{run_id}"
        run = github_api_read(run_path)
        _write_preflight_json(evidence_dir / PREFLIGHT_API_FILES[0], run)
        if not positive_id(run.get("workflow_id")):
            raise Reject("authenticated preflight run has no workflow ID")
        if (run.get("id") != run_id or any(
                run.get(key) != listed_run.get(key)
                for key in ("workflow_id", "head_sha", "head_branch", "event", "run_attempt")) or
                not workflow_run_path_matches(run.get("path"), PREFLIGHT_WORKFLOW, PREFLIGHT_BRANCH) or
                run.get("path") != listed_run.get("path")):
            raise Reject("authenticated preflight run differs from the unique run-list record")
        endpoints = (
            (PREFLIGHT_API_FILES[0], run),
            (PREFLIGHT_API_FILES[1], f"{run_path}/attempts/1"),
            (PREFLIGHT_API_FILES[2], f"{base}/workflows/{run['workflow_id']}"),
            (PREFLIGHT_API_FILES[3], f"{run_path}/attempts/1/jobs?per_page=100"),
            (PREFLIGHT_API_FILES[4], f"{run_path}/artifacts?per_page=100"),
        )
        records = {}
        for name, value in endpoints:
            if isinstance(value, str):
                value = github_api_read(value)
            records[name] = value
            _write_preflight_json(evidence_dir / name, value)
        readback_errors = []
        jobs = records[PREFLIGHT_API_FILES[3]].get("jobs")
        logs_raw = None
        if isinstance(jobs, list) and len(jobs) == 1 and isinstance(jobs[0], dict) and positive_id(jobs[0].get("id")):
            try:
                logs_raw = github_api_bytes(
                    f"{base}/jobs/{jobs[0]['id']}/logs", MAX_RECEIPT_BYTES, allow_escape_sequences=True)
                (evidence_dir / "job-logs.zip").write_bytes(logs_raw)
                (evidence_dir / "job-logs.txt").write_text(_preflight_log_text(logs_raw), encoding="utf-8")
            except Exception as error:
                readback_errors.append(f"job logs unavailable: {type(error).__name__}")
        else:
            readback_errors.append("job logs unavailable: no unique job ID")
        artifacts = records[PREFLIGHT_API_FILES[4]].get("artifacts")
        artifact_zip = None
        if isinstance(artifacts, list) and len(artifacts) == 1 and isinstance(artifacts[0], dict) and positive_id(artifacts[0].get("id")):
            try:
                artifact_zip = github_api_bytes(f"{base}/artifacts/{artifacts[0]['id']}/zip", MAX_RAW_ARTIFACT_BYTES)
                (evidence_dir / "artifact.zip").write_bytes(artifact_zip)
            except Exception as error:
                readback_errors.append(f"preflight artifact download unavailable: {type(error).__name__}")
        else:
            readback_errors.append("preflight artifact download unavailable: no unique artifact ID")
        if readback_errors:
            raise Reject("; ".join(readback_errors))
        if logs_raw is None or artifact_zip is None:
            raise Reject("preflight logs or artifact archive were not captured")
        result = validate_preflight_records(records, rev, logs_raw, artifact_zip, expected_workflow_id)
        result["authenticated_user_id"] = user["id"]
        for name in PREFLIGHT_API_FILES:
            result.setdefault("api_sha256", {})[name] = hashlib.sha256(
                (evidence_dir / name).read_bytes()).hexdigest()
        result["api_sha256"]["run-list"] = hashlib.sha256(
            (evidence_dir / "workflow-runs.json").read_bytes()).hexdigest()
        result["api_sha256"]["user"] = hashlib.sha256(
            (evidence_dir / "auth-user.json").read_bytes()).hexdigest()
        _write_preflight_json(receipt_path, result)
        print(f"preflight pass run={result['run_id']} job={result['job_id']} artifact={result['artifact_id']} sha={rev}")
        return 0
    except Exception as error:
        reason = error if isinstance(error, Reject) else Reject("preflight-readback", f"preflight readback failed: {type(error).__name__}")
        if claimed:
            try:
                _write_preflight_json(terminal_path, {
                    "schema": "gabbaboy.phase28-observability-preflight-terminal.v1",
                    "status": "failed",
                    "qualification_revision": rev,
                    "preflight_ref": PREFLIGHT_REF,
                    "workflow_path": PREFLIGHT_WORKFLOW,
                    "reason": str(reason)[:400],
                })
            except OSError:
                pass
        raise reason


def self_test_github_log_escape_option() -> int:
    fixture = (
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "if '--allow-escape-sequences' not in sys.argv:\n"
        "    sys.stderr.write('the response contains terminal escape sequences; pass --allow-escape-sequences to output it anyway\\n')\n"
        "    raise SystemExit(1)\n"
        "sys.stdout.buffer.write(b'bounded log fixture \\x1b[31mred\\x1b[0m\\n')\n"
    )
    expected = b"bounded log fixture \x1b[31mred\x1b[0m\n"
    with tempfile.TemporaryDirectory(prefix="gbb-gh-log-escape-") as temporary:
        executable = Path(temporary) / "gh"
        executable.write_text(fixture, encoding="utf-8")
        executable.chmod(0o700)
        previous_path = os.environ.get("PATH", "")
        os.environ["PATH"] = temporary + os.pathsep + previous_path
        module = sys.modules[__name__]
        previous_cli = module.GITHUB_CLI
        if os.name == "nt":
            module.GITHUB_CLI = (sys.executable, str(executable))
        try:
            try:
                raw = github_api_bytes(
                    "repos/szTheory/gabbaboy/actions/jobs/456/logs", 1024, allow_escape_sequences=True)
            except Reject as error:
                raise SystemExit(f"GitHub log download did not pass the escape-sequence option: {error}") from None
            if raw != expected:
                raise SystemExit("GitHub log download changed captured bytes while allowing terminal escapes")
            try:
                github_api_bytes("repos/szTheory/gabbaboy/actions/jobs/456/logs", 1024)
            except Reject:
                pass
            else:
                raise SystemExit("GitHub log control accepted the terminal escape refusal without the opt-in")
            try:
                github_api_bytes("repos/szTheory/gabbaboy/actions/artifacts/456/zip", 1024,
                                 allow_escape_sequences=True)
            except Reject as error:
                if "only for bounded Actions job-log downloads" not in str(error):
                    raise SystemExit("GitHub artifact control was rejected for the wrong reason") from None
            else:
                raise SystemExit("GitHub artifact control accepted the log-only escape-sequence opt-in")
            old_command = [
                *module.GITHUB_CLI, "api", "--hostname", "github.com", "--method", "GET",
                "--header", "Accept: application/vnd.github+json",
                "repos/szTheory/gabbaboy/actions/jobs/456/logs",
            ]
            negative = subprocess.run(
                old_command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=3, check=False,
            )
            if (negative.returncode == 0 or
                    b"the response contains terminal escape sequences" not in negative.stderr):
                raise SystemExit("GitHub log negative control did not reproduce the CLI escape-sequence refusal")
        finally:
            module.GITHUB_CLI = previous_cli
            os.environ["PATH"] = previous_path
    return 1


def self_test_preflight_symlink_guard() -> int:
    with tempfile.TemporaryDirectory(prefix="gbb-ppu-preflight-path-") as temporary:
        root = Path(temporary)
        evidence_dir = root.joinpath(*PREFLIGHT_EVIDENCE_DIRECTORY.parts)
        receipt_path = evidence_dir / "preflight-receipt.json"
        validate_preflight_evidence_path(root, evidence_dir, receipt_path)
        evidence_dir.parent.mkdir(parents=True)

        observed: list[Path] = []

        def report_symlink(candidate: Path) -> bool:
            observed.append(candidate)
            return candidate == evidence_dir

        with mock.patch.object(type(evidence_dir), "is_symlink", autospec=True,
                               side_effect=report_symlink):
            try:
                check_preflight(root, "a" * 40, evidence_dir, receipt_path)
            except Reject as error:
                if "preflight evidence path contains a symlink" not in str(error):
                    raise SystemExit(f"preflight symlink control rejected for the wrong reason: {error}") from None
            else:
                raise SystemExit("preflight symlink control accepted the exact evidence destination")
        if evidence_dir not in observed or evidence_dir.exists() or any(evidence_dir.parent.iterdir()):
            raise SystemExit("preflight symlink control wrote a claim or followed the evidence destination")
    return 1


def self_test_preflight() -> int:
    repository_id, run_id, workflow_id, job_id, artifact_id = 77, 123, 88, 456, 789
    rev = "a" * 40
    intent = {
        "schema": PREFLIGHT_INTENT_SCHEMA,
        "qualification_revision": rev,
        "preflight_ref": PREFLIGHT_REF,
        "event": PREFLIGHT_EVENT,
        "workflow_id": workflow_id,
        "workflow_path": PREFLIGHT_WORKFLOW,
        "prior_ref_sha": "b" * 40,
        "expected_artifact": f"{PREFLIGHT_ARTIFACT_PREFIX}-<run-id>-1",
        "dispatch_channel": "gh-cli",
    }
    if validate_preflight_intent(intent, rev) != intent:
        raise SystemExit("valid one-use preflight dispatch intent was not accepted")
    record = {
        "schema": PREFLIGHT_SCHEMA,
        "repository": QUALIFICATION_REPOSITORY,
        "workflow_path": PREFLIGHT_WORKFLOW,
        "workflow_ref": f"{QUALIFICATION_REPOSITORY}/{PREFLIGHT_WORKFLOW}@{PREFLIGHT_REF}",
        "run_id": run_id, "run_attempt": 1, "event": PREFLIGHT_EVENT, "ref": PREFLIGHT_REF, "sha": rev,
    }
    record_raw = (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(PREFLIGHT_RECORD, record_raw)
    artifact_zip = archive_buffer.getvalue()
    records = {
        PREFLIGHT_API_FILES[0]: {
            "id": run_id, "workflow_id": workflow_id, "head_sha": rev, "head_branch": PREFLIGHT_BRANCH,
            "event": PREFLIGHT_EVENT, "path": PREFLIGHT_WORKFLOW,
            "run_attempt": 1, "status": "completed",
            "conclusion": "success", "repository": {"id": repository_id, "full_name": QUALIFICATION_REPOSITORY},
            "head_repository": {"id": repository_id, "full_name": QUALIFICATION_REPOSITORY},
        },
        PREFLIGHT_API_FILES[1]: {
            "id": run_id, "workflow_id": workflow_id, "head_sha": rev, "head_branch": PREFLIGHT_BRANCH,
            "event": PREFLIGHT_EVENT, "path": PREFLIGHT_WORKFLOW,
            "run_attempt": 1, "status": "completed",
            "conclusion": "success", "repository": {"id": repository_id, "full_name": QUALIFICATION_REPOSITORY},
            "head_repository": {"id": repository_id, "full_name": QUALIFICATION_REPOSITORY},
        },
        PREFLIGHT_API_FILES[2]: {
            "id": workflow_id, "path": PREFLIGHT_WORKFLOW,
            "name": "phase28-observability-preflight", "state": "active",
        },
        PREFLIGHT_API_FILES[3]: {
            "total_count": 1,
            "jobs": [{
                "id": job_id, "name": PREFLIGHT_JOB, "run_id": run_id, "head_sha": rev,
                "run_attempt": 1, "status": "completed", "conclusion": "success",
                "steps": [
                    {"name": "Write the run-bound preflight record", "status": "completed", "conclusion": "success"},
                    {"name": "Upload the run-bound preflight record", "status": "completed", "conclusion": "success"},
                ],
            }],
        },
        PREFLIGHT_API_FILES[4]: {
            "total_count": 1,
            "artifacts": [{
                "id": artifact_id, "name": f"{PREFLIGHT_ARTIFACT_PREFIX}-{run_id}-1",
                "size_in_bytes": len(artifact_zip), "digest": "sha256:" + hashlib.sha256(artifact_zip).hexdigest(),
                "expired": False,
                "workflow_run": {"id": run_id, "repository_id": repository_id,
                                 "head_repository_id": repository_id, "head_branch": PREFLIGHT_BRANCH,
                                 "head_sha": rev},
                "archive_download_url": f"https://api.github.com/repos/{QUALIFICATION_REPOSITORY}/actions/artifacts/{artifact_id}/zip",
            }],
        },
    }
    log_buffer = io.BytesIO()
    record_text = json.dumps(record, sort_keys=True, separators=(",", ":"))
    with zipfile.ZipFile(log_buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "record.txt",
            b"2026-12-08T15:47:04.9957349Z \x1b[36;1mprint(\"PHASE28_PREFLIGHT_RECORD \" + raw.rstrip())\x1b[0m\n"
            + b"2026-12-08T15:47:04.9957349Z PHASE28_PREFLIGHT_RECORD "
            + record_text.encode("utf-8") + b"\n",
        )
    logs_raw = log_buffer.getvalue()
    receipt = validate_preflight_records(records, rev, logs_raw, artifact_zip, workflow_id)
    if receipt.get("status") != "pass" or receipt.get("run_id") != run_id:
        raise SystemExit("preflight positive control did not bind the expected exact run")
    if not workflow_run_path_matches(PREFLIGHT_WORKFLOW, PREFLIGHT_WORKFLOW, PREFLIGHT_BRANCH):
        raise SystemExit("bare preflight workflow path was not accepted")
    if not workflow_run_path_matches(QUALIFICATION_WORKFLOW, QUALIFICATION_WORKFLOW, QUALIFICATION_BRANCH):
        raise SystemExit("bare qualification workflow path was not accepted")
    if not workflow_run_path_matches(
            f"{PREFLIGHT_WORKFLOW}@{PREFLIGHT_BRANCH}", PREFLIGHT_WORKFLOW, PREFLIGHT_BRANCH):
        raise SystemExit("branch-qualified workflow-run path form was not accepted")
    if not workflow_run_path_matches(
            f"{PREFLIGHT_WORKFLOW}@{PREFLIGHT_REF}", PREFLIGHT_WORKFLOW, PREFLIGHT_BRANCH):
        raise SystemExit("fully-qualified workflow-run ref form was not accepted")
    if not preflight_run_list_matches(records[PREFLIGHT_API_FILES[0]], rev, workflow_id):
        raise SystemExit("exact manual-dispatch preflight run was not selected from its authenticated listing")
    same_sha_push_listing = {**records[PREFLIGHT_API_FILES[0]], "event": "push"}
    if preflight_run_list_matches(same_sha_push_listing, rev, workflow_id):
        raise SystemExit("same-SHA push run was accepted as the manual preflight")
    wrong_id_listing = {**records[PREFLIGHT_API_FILES[0]], "workflow_id": workflow_id + 1}
    if preflight_run_list_matches(wrong_id_listing, rev, workflow_id):
        raise SystemExit("run listing with a different workflow ID was accepted as the manual preflight")
    rejected = 1 + self_test_preflight_symlink_guard()
    rejected += self_test_github_log_escape_option()
    intent_controls = (
        ("wrong-intent-event", "event", "push", "candidate, ref, event, workflow"),
        ("invalid-intent-workflow", "workflow_id", 0, "invalid workflow ID"),
        ("wrong-intent-prior-ref", "prior_ref_sha", "not-a-commit", "prior preflight ref SHA"),
        ("wrong-intent-channel", "dispatch_channel", "push", "dispatch channel"),
        ("missing-intent-field", "prior_ref_sha", None, "fields differ"),
    )
    for label, field, value, expected in intent_controls:
        candidate_intent = copy.deepcopy(intent)
        if value is None:
            candidate_intent.pop(field)
        else:
            candidate_intent[field] = value
        try:
            validate_preflight_intent(candidate_intent, rev)
        except Reject as error:
            if expected not in str(error):
                raise SystemExit(f"preflight intent negative control {label} rejected for the wrong reason: {error}") from None
            rejected += 1
        else:
            raise SystemExit(f"preflight intent negative control accepted: {label}")
    controls = (
        ("empty-jobs", lambda r: r[PREFLIGHT_API_FILES[3]].update(total_count=0, jobs=[]), "exactly one authenticated job"),
        ("wrong-run-id", lambda r: r[PREFLIGHT_API_FILES[1]].update(id=run_id + 1), f"successful attempt-1 {PREFLIGHT_EVENT}"),
        ("wrong-attempt", lambda r: r[PREFLIGHT_API_FILES[1]].update(run_attempt=2), f"successful attempt-1 {PREFLIGHT_EVENT}"),
        ("wrong-workflow-run-path", lambda r: r[PREFLIGHT_API_FILES[0]].update(
            path=".github/workflows/other.yml"), f"successful attempt-1 {PREFLIGHT_EVENT}"),
        ("wrong-workflow-ref", lambda r: r[PREFLIGHT_API_FILES[1]].update(
            path=f"{PREFLIGHT_WORKFLOW}@other"), f"successful attempt-1 {PREFLIGHT_EVENT}"),
        ("wrong-run-list-workflow-id", lambda r: r[PREFLIGHT_API_FILES[0]].update(workflow_id=workflow_id + 1),
         "workflow ID differs from the durable dispatch intent"),
        ("wrong-run-event", lambda r: r[PREFLIGHT_API_FILES[0]].update(event="push"),
         f"successful attempt-1 {PREFLIGHT_EVENT}"),
        ("wrong-attempt-event", lambda r: r[PREFLIGHT_API_FILES[1]].update(event="push"),
         f"successful attempt-1 {PREFLIGHT_EVENT}"),
        ("wrong-workflow-id", lambda r: r[PREFLIGHT_API_FILES[1]].update(workflow_id=workflow_id + 1),
         f"successful attempt-1 {PREFLIGHT_EVENT}"),
        ("wrong-sha", lambda r: r[PREFLIGHT_API_FILES[0]].update(head_sha="b" * 40),
         f"not the successful attempt-1 {PREFLIGHT_EVENT}"),
        ("wrong-ref", lambda r: r[PREFLIGHT_API_FILES[0]].update(head_branch="other"),
         f"not the successful attempt-1 {PREFLIGHT_EVENT}"),
        ("wrong-workflow", lambda r: r[PREFLIGHT_API_FILES[2]].update(path=".github/workflows/ci.yml"), "workflow definition differs"),
        ("wrong-job", lambda r: r[PREFLIGHT_API_FILES[3]]["jobs"][0].update(name="other"), "job identity"),
        ("wrong-artifact", lambda r: r[PREFLIGHT_API_FILES[4]]["artifacts"][0].update(name="other"), "artifact name, run binding"),
        ("wrong-artifact-origin", lambda r: r[PREFLIGHT_API_FILES[4]]["artifacts"][0]["workflow_run"].update(head_sha="b" * 40), "artifact name, run binding"),
        ("empty-logs", None, "logs are empty"),
        ("wrong-log-record", "log", "job log record differs"),
        ("wrong-log-event", "log-event", "job log record differs"),
        ("duplicate-log-record", "duplicate-log", "unique record marker"),
    )
    for label, mutate, expected in controls:
        candidate = copy.deepcopy(records)
        candidate_logs = logs_raw
        if mutate is None:
            candidate_logs = b""
        elif mutate in ("log", "log-event", "duplicate-log"):
            logged = copy.deepcopy(record)
            if mutate == "log":
                logged["sha"] = "b" * 40
            elif mutate == "log-event":
                logged["event"] = "push"
            logged_line = (
                b"2026-12-08T15:47:04.9957349Z PHASE28_PREFLIGHT_RECORD "
                + json.dumps(logged, sort_keys=True, separators=(",", ":")).encode("utf-8")
                + b"\n"
            )
            candidate_logs = logged_line * (2 if mutate == "duplicate-log" else 1)
        else:
            mutate(candidate)
        try:
            validate_preflight_records(candidate, rev, candidate_logs, artifact_zip, workflow_id)
        except Reject as error:
            if expected not in str(error):
                raise SystemExit(f"preflight negative control {label} rejected for the wrong reason: {error}") from None
            rejected += 1
        else:
            raise SystemExit(f"preflight negative control accepted: {label}")
    bad_zip = io.BytesIO()
    with zipfile.ZipFile(bad_zip, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(PREFLIGHT_RECORD, b"{}\n")
    candidate = copy.deepcopy(records)
    candidate[PREFLIGHT_API_FILES[4]]["artifacts"][0]["size_in_bytes"] = len(bad_zip.getvalue())
    candidate[PREFLIGHT_API_FILES[4]]["artifacts"][0]["digest"] = "sha256:" + hashlib.sha256(bad_zip.getvalue()).hexdigest()
    try:
        validate_preflight_records(candidate, rev, logs_raw, bad_zip.getvalue(), workflow_id)
    except Reject as error:
        if "record differs" not in str(error):
            raise SystemExit(f"preflight record negative control rejected for the wrong reason: {error}") from None
        rejected += 1
    else:
        raise SystemExit("preflight negative control accepted a mismatched artifact record")
    wrong_event_buffer = io.BytesIO()
    wrong_event_record = {**record, "event": "push"}
    with zipfile.ZipFile(wrong_event_buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(PREFLIGHT_RECORD,
                         (json.dumps(wrong_event_record, sort_keys=True, separators=(",", ":")) + "\n").encode())
    wrong_event_zip = wrong_event_buffer.getvalue()
    candidate = copy.deepcopy(records)
    candidate_artifact = candidate[PREFLIGHT_API_FILES[4]]["artifacts"][0]
    candidate_artifact["size_in_bytes"] = len(wrong_event_zip)
    candidate_artifact["digest"] = "sha256:" + hashlib.sha256(wrong_event_zip).hexdigest()
    try:
        validate_preflight_records(candidate, rev, logs_raw, wrong_event_zip, workflow_id)
    except Reject as error:
        if "artifact record differs" not in str(error):
            raise SystemExit(f"preflight artifact-event control rejected for the wrong reason: {error}") from None
        rejected += 1
    else:
        raise SystemExit("preflight negative control accepted a push-event artifact record")
    with tempfile.TemporaryDirectory(prefix="gbb-ppu-preflight-claim-") as temporary:
        claim_path = Path(temporary) / "preflight-claim.json"
        barrier = threading.Barrier(2)
        outcomes: list[str] = []
        outcomes_lock = threading.Lock()

        def claimant() -> None:
            barrier.wait()
            try:
                claim_fd = open_preflight_claim(claim_path)
                with os.fdopen(claim_fd, "w", encoding="utf-8") as claim:
                    claim.write(json.dumps({"qualification_revision": rev}) + "\n")
                    claim.flush()
                    os.fsync(claim.fileno())
                outcome = "claimed"
            except Reject:
                outcome = "rejected"
            with outcomes_lock:
                outcomes.append(outcome)

        claimers = [threading.Thread(target=claimant) for _ in range(2)]
        for thread in claimers:
            thread.start()
        for thread in claimers:
            thread.join(timeout=5)
        if (any(thread.is_alive() for thread in claimers) or
                sorted(outcomes) != ["claimed", "rejected"] or not claim_path.is_file()):
            raise SystemExit("preflight exclusive claim did not allow exactly one concurrent reader")
    rejected += 1
    print(f"preflight self-test pass positives=1 negative_controls={rejected}")
    return 0


def validate_hosted_workflow(records: dict[str, dict[str, Any]], rev: str) -> dict[str, Any]:
    """Bind the Actions run, attempt, job checks and artifact IDs before reading payloads."""
    run, attempt, workflow, jobs, checks, artifacts = (records[path] for path in HOSTED_API_FILES)
    repository = run.get("repository")
    if not isinstance(repository, dict) or repository.get("full_name") != QUALIFICATION_REPOSITORY:
        raise Reject("hosted workflow repository differs from the project")
    repo_id = repository.get("id")
    run_id = run.get("id")
    workflow_id = run.get("workflow_id")
    suite_id = run.get("check_suite_id")
    if not all(map(positive_id, (repo_id, run_id, workflow_id, suite_id))):
        raise Reject("hosted workflow has a missing or invalid API identifier")
    expected = {
        "id": run_id, "workflow_id": workflow_id, "check_suite_id": suite_id,
        "head_sha": rev, "head_branch": QUALIFICATION_BRANCH, "event": "push",
        "run_attempt": 1, "status": "completed", "conclusion": "success",
    }
    for row in (run, attempt):
        if (any(row.get(key) != value for key, value in expected.items()) or
                not workflow_run_path_matches(row.get("path"), QUALIFICATION_WORKFLOW, QUALIFICATION_BRANCH) or
                type(row.get("run_attempt")) is not int):
            raise Reject("hosted workflow is not the successful exact push at attempt 1")
        head_repo = row.get("head_repository")
        run_repo = row.get("repository")
        if (not isinstance(run_repo, dict) or not positive_id(run_repo.get("id")) or
                run_repo.get("id") != repo_id or run_repo.get("full_name") != QUALIFICATION_REPOSITORY or
                not isinstance(head_repo, dict) or not positive_id(head_repo.get("id")) or
                head_repo.get("id") != repo_id):
            raise Reject("hosted workflow head repository differs from the project")
    if (workflow.get("id") != workflow_id or workflow.get("path") != QUALIFICATION_WORKFLOW or
            workflow.get("name") != "ci" or workflow.get("state") != "active"):
        raise Reject("hosted workflow definition differs from the approved ci.yml workflow")

    job_rows = jobs.get("jobs")
    check_rows = checks.get("check_runs")
    if (not isinstance(job_rows, list) or len(job_rows) != jobs.get("total_count") or
            not isinstance(check_rows, list) or len(check_rows) != checks.get("total_count") or
            any(not isinstance(row, dict) for row in job_rows + check_rows)):
        raise Reject("hosted workflow job/check API readbacks are incomplete")
    by_name = {row.get("name"): row for row in job_rows if isinstance(row.get("name"), str)}
    check_by_id = {row.get("id"): row for row in check_rows if positive_id(row.get("id"))}
    if (len(by_name) != len(job_rows) or len(check_by_id) != len(check_rows) or
            not HOSTED_JOBS <= set(by_name) or not set(by_name) <= HOSTED_JOBS | PR_ONLY_JOBS):
        raise Reject("hosted workflow must contain changes, native-linux-x64 and perf-gate and only approved skipped jobs")
    check_ids = set()
    api_base = f"https://api.github.com/repos/{QUALIFICATION_REPOSITORY}"
    for name, job in by_name.items():
        conclusion = "success" if name in HOSTED_JOBS else "skipped"
        job_id = job.get("id")
        attempt_valid = ("run_attempt" not in job or
                         (type(job["run_attempt"]) is int and job["run_attempt"] == 1))
        if (not positive_id(job_id) or job.get("run_id") != run_id or
                not attempt_valid or job.get("head_sha") != rev or
                job.get("status") != "completed" or job.get("conclusion") != conclusion):
            raise Reject(f"hosted {name} job result or attempt differs from the approved push")
        check_url = job.get("check_run_url")
        matching = [check for check_id, check in check_by_id.items()
                    if check_url == f"{api_base}/check-runs/{check_id}"]
        if len(matching) != 1 or matching[0]["id"] in check_ids:
            raise Reject(f"hosted {name} check ID does not match its actual job")
        check = matching[0]
        check_ids.add(check["id"])
        if (check.get("url") != check_url or check.get("name") != name or check.get("head_sha") != rev or
                check.get("status") != "completed" or check.get("conclusion") != conclusion or
                check.get("check_suite") != {"id": suite_id} or
                not isinstance(check.get("app"), dict) or check["app"].get("slug") != "github-actions"):
            raise Reject(f"hosted {name} check differs from the approved workflow check suite")
    if check_ids != set(check_by_id):
        raise Reject("hosted check suite contains an unbound check")

    required_steps = {
        "native-linux-x64": {
            "Configure", "Build", "Install package", "Capture installed CTest inventory for Phase 28",
            "Run the full CTest stream once", "Verify required test inventory from the same CTest output",
            "Require the full CTest run to pass", "Record the Phase 28 native suite",
            "Retain the Phase 28 native suite",
        },
        "perf-gate": {
            "Collect bounded Linux PPU cost evidence", "Retain the perf-gate receipt on pass or failure",
            "Prove the gate rejects a seeded regression", "Prove the gate accepts a no-op twin patch",
        },
        "changes": {"Classify the change with the base commit's classifier"},
    }
    for name, step_names in required_steps.items():
        steps = by_name[name].get("steps")
        if not isinstance(steps, list) or any(not isinstance(step, dict) for step in steps):
            raise Reject(f"hosted {name} has no actual step results")
        for step_name in step_names:
            found = [step for step in steps if step.get("name") == step_name]
            if len(found) != 1 or found[0].get("status") != "completed" or found[0].get("conclusion") != "success":
                raise Reject(f"hosted {name} step did not pass: {step_name}")

    rows = artifacts.get("artifacts")
    if (not isinstance(rows, list) or len(rows) != artifacts.get("total_count") or
            any(not isinstance(row, dict) for row in rows)):
        raise Reject("hosted artifact API readback is incomplete")
    expected_origin = {"id": run_id, "repository_id": repo_id, "head_repository_id": repo_id,
                       "head_branch": QUALIFICATION_BRANCH, "head_sha": rev}
    selections = {}
    for label in ("ppu-qualification-suite", "perf-gate"):
        artifact_name = f"{label}-{run_id}-1"
        matches = [row for row in rows if row.get("name") == artifact_name]
        if len(matches) != 1:
            raise Reject(f"hosted artifact is missing or ambiguous: {artifact_name}")
        row = matches[0]
        artifact_id = row.get("id")
        if (not positive_id(artifact_id) or not positive_id(row.get("size_in_bytes")) or
                not re.fullmatch(r"sha256:[0-9a-f]{64}", str(row.get("digest"))) or
                row.get("expired") is not False or row.get("workflow_run") != expected_origin or
                row.get("archive_download_url") != f"{api_base}/actions/artifacts/{artifact_id}/zip"):
            raise Reject(f"hosted artifact identity differs from the approved push: {artifact_name}")
        selections[label] = row
    if selections["ppu-qualification-suite"]["id"] == selections["perf-gate"]["id"]:
        raise Reject("hosted artifacts cannot share an ID")
    return selections


def hosted_record_identity(records: dict[str, dict[str, Any]], artifacts: dict[str, Any]) -> dict:
    """Compare stable qualification fields, independently of API row order."""
    run, attempt, workflow, jobs, checks, _ = (records[path] for path in HOSTED_API_FILES)

    def fields(row: dict, keys: str) -> dict:
        return {key: row.get(key) for key in keys.split()}

    def run_identity(row: dict) -> dict:
        return {
            **fields(row, "id workflow_id check_suite_id head_sha head_branch event path run_attempt status conclusion"),
            "repository": fields(row["repository"], "id full_name"),
            "head_repository": fields(row["head_repository"], "id full_name"),
        }

    def step_identities(job: dict) -> list[dict]:
        steps = job.get("steps")
        if not isinstance(steps, list) or any(not isinstance(step, dict) for step in steps):
            raise Reject("hosted job has a malformed step readback")
        return [fields(step, "number name status conclusion") for step in steps]

    return {
        "run": run_identity(run),
        "attempt": run_identity(attempt),
        "workflow": fields(workflow, "id path name state"),
        "jobs": {job["name"]: {
            **fields(job, "id run_id head_sha check_run_url status conclusion"),
            # The authenticated endpoint fixes the attempt when Job omits the optional field.
            "run_attempt": 1,
            "steps": step_identities(job),
        } for job in jobs["jobs"]},
        "checks": {check["id"]: {
            **fields(check, "name head_sha url status conclusion check_suite"),
            "app": fields(check["app"], "id slug"),
        } for check in checks["check_runs"]},
        "artifacts": {name: fields(row, "id name size_in_bytes digest archive_download_url expired workflow_run")
                      for name, row in artifacts.items()},
    }


def read_authenticated_hosted_workflow(records: dict[str, dict[str, Any]], rev: str) -> dict[str, dict[str, Any]]:
    """The retained run ID selects a fixed API endpoint, never a caller-supplied URL."""
    validate_hosted_workflow(records, rev)
    run_id = records[HOSTED_API_FILES[0]]["id"]
    base = f"repos/{QUALIFICATION_REPOSITORY}"
    run_path = f"{base}/actions/runs/{run_id}"
    if not positive_id(github_api_read("user").get("id")):
        raise Reject("authenticated GitHub API read did not identify the local gh account")
    run = github_api_read(run_path)
    suite_id = run.get("check_suite_id")
    if run.get("id") != run_id or not positive_id(suite_id):
        raise Reject("authenticated GitHub run returned a different run or invalid check suite")
    return dict(zip(HOSTED_API_FILES, (
        run,
        github_api_read(f"{run_path}/attempts/1"),
        github_api_read(f"{base}/actions/workflows/ci.yml"),
        github_api_read(f"{run_path}/attempts/1/jobs?per_page=100"),
        github_api_read(f"{base}/check-suites/{suite_id}/check-runs?filter=all&per_page=100"),
        github_api_read(f"{run_path}/artifacts?per_page=100"),
    )))


def match_hosted_workflow(records: dict[str, dict[str, Any]], live: dict[str, dict[str, Any]],
                          rev: str) -> dict[str, Any]:
    retained_artifacts = validate_hosted_workflow(records, rev)
    live_artifacts = validate_hosted_workflow(live, rev)
    retained_identity = hosted_record_identity(records, retained_artifacts)
    live_identity = hosted_record_identity(live, live_artifacts)
    for section in live_identity:
        if retained_identity[section] != live_identity[section]:
            raise Reject(f"retained hosted {section} differ from authenticated GitHub records")
    return live_artifacts


def read_hosted_members(data: bytes, expected: set[str]) -> dict[str, bytes]:
    """Read only the known regular members; never extract paths from an archive."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            rows = archive.infolist()
            if (len(rows) != len(expected) or {row.filename for row in rows} != expected or
                    sum(row.file_size for row in rows) > MAX_RAW_ARTIFACT_BYTES or
                    any(row.is_dir() or stat.S_IFMT(row.external_attr >> 16) not in (0, stat.S_IFREG)
                        for row in rows)):
                raise Reject("hosted artifact members are unexpected, duplicated or outside their byte bounds")
            members = {}
            for row in rows:
                with archive.open(row) as member:
                    raw = member.read(row.file_size + 1)
                if len(raw) != row.file_size:
                    raise Reject("hosted artifact member size changed while reading")
                members[row.filename] = raw
            return members
    except Reject:
        raise
    except (ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
        raise Reject("hosted artifact is not a valid bounded ZIP archive") from error


def validate_hosted_archive(data: bytes, api: dict[str, Any], expected: set[str]) -> dict[str, bytes]:
    if (len(data) != api["size_in_bytes"] or
            f"sha256:{hashlib.sha256(data).hexdigest()}" != api["digest"]):
        raise Reject("hosted artifact bytes differ from the exact Actions artifact ID and digest")
    return read_hosted_members(data, expected)


def certificate_from_workflow_text(text: str) -> bytes:
    matches = re.findall(
        r"(?m)^          GBB_PPU_SUITE_CERTIFICATE: \|\n"
        r"((?:^ {12}[^\n]+\n)+)", text,
    )
    if not matches:
        raise Reject("frozen workflow does not declare a Phase 28 evidence certificate")
    certificates = ["".join(line[12:] + "\n" for line in match.splitlines()).encode("ascii")
                    for match in matches]
    if any(certificate != certificates[0] for certificate in certificates[1:]):
        raise Reject("frozen workflow declares conflicting Phase 28 evidence certificates")
    return certificates[0]


def certificate_from_workflow(root: Path, rev: str) -> bytes:
    text = git_bytes(root, ["show", f"{rev}:{QUALIFICATION_WORKFLOW}"]).decode("utf-8")
    return certificate_from_workflow_text(text)


def hosted_tests(expected: list[str], inventory_raw: bytes, junit_raw: bytes) -> tuple[list[str], list[dict]]:
    inventory = decode_json(inventory_raw, "installed CTest inventory", MAX_RAW_ARTIFACT_BYTES)
    if (inventory.get("kind") != "ctestInfo" or not isinstance(inventory.get("tests"), list) or
            not expected or len(set(expected)) != len(expected)):
        raise Reject("hosted suite installed CTest inventory is invalid")
    names = [row.get("name") if isinstance(row, dict) else None for row in inventory["tests"]]
    if (any(not isinstance(name, str) or not name for name in names) or
            len(names) != len(set(names)) or set(names) != set(expected) or not REQUIRED_FINAL_TESTS <= set(names)):
        raise Reject("hosted suite inventory differs from the complete installed test contract")
    if not junit_raw or b"<!DOCTYPE" in junit_raw.upper() or b"<!ENTITY" in junit_raw.upper():
        raise Reject("hosted suite JUnit is empty or contains a forbidden DTD/entity declaration")
    try:
        junit = ET.fromstring(junit_raw)
    except ET.ParseError as error:
        raise Reject("hosted suite JUnit is malformed") from error
    if junit.tag != "testsuite" or junit.get("tests") != str(len(names)):
        raise Reject("hosted suite JUnit does not report the complete installed inventory")
    results = {}
    for case in junit.findall("testcase"):
        name = case.get("name")
        if (name in results or not name or case.get("status") != "run" or
                any(case.find(tag) is not None for tag in ("failure", "error", "skipped"))):
            raise Reject("hosted suite JUnit includes a skipped, failed or repeated test")
        try:
            elapsed = float(case.get("time", "nan"))
        except ValueError as error:
            raise Reject("hosted suite JUnit has an invalid test duration") from error
        if not math.isfinite(elapsed) or elapsed < 0:
            raise Reject("hosted suite JUnit has an invalid test duration")
        results[name] = {"name": name, "status": "pass", "elapsed_seconds": elapsed, "exit_status": 0}
    if set(results) != set(names):
        raise Reject("hosted suite JUnit results do not match the complete installed inventory")
    return names, [results[name] for name in names]


def validate_hosted_native(root: Path, rev: str, tree: str, report_blob: str, run: dict[str, Any],
                           public_receipt: bytes, originals: dict[str, bytes],
                           *, fixture_only: bool = False) -> tuple[dict, list, list]:
    receipt = decode_json(public_receipt, "hosted suite receipt", MAX_RECEIPT_BYTES)
    expected_receipt = {
        "schema": HOSTED_SUITE_SCHEMA, "workflow_sha": rev, "workflow_run_id": run["id"],
        "workflow_run_attempt": 1, "repository": QUALIFICATION_REPOSITORY, "repository_id": run["repository"]["id"],
        "workflow_ref": f"{QUALIFICATION_REPOSITORY}/{QUALIFICATION_WORKFLOW}@refs/heads/{QUALIFICATION_BRANCH}",
        "event": "push", "job": "native-linux", "outcome": "success", "synthetic": fixture_only,
        "certificate_sha256": hashlib.sha256(certificate_from_workflow(root, rev)).hexdigest(),
    }
    if (set(receipt) != {*expected_receipt, "build_identity", "raw_artifact_hashes"} or
            receipt.get("synthetic") is not fixture_only or
            any(receipt.get(key) != value for key, value in expected_receipt.items())):
        raise Reject("hosted suite evidence is synthetic, failed, or bound to a different workflow run or head")
    identity = receipt["build_identity"]
    identity_pins = {
        "source_revision": rev, "source_git_tree": tree, "report_blob": report_blob,
        "inventory_command": HOSTED_INVENTORY_COMMAND, "parallel_level": 4, "job_deadline_minutes": 60,
        "generator": "Ninja", "build_type": "Debug", "host_class": "linux-x86_64",
    }
    toolchain_fields = ("cmake_version", "compiler", "compiler_id", "compiler_version", "python_version")
    if (not isinstance(identity, dict) or
            set(identity) != {*identity_pins, *toolchain_fields, "suite_command", "compiler_flags_sha256",
                              "runner_sha256"} or
            any(identity.get(key) != value for key, value in identity_pins.items()) or
            any(not re.fullmatch(r"[A-Za-z0-9_.+-]{1,96}", str(identity.get(key))) for key in toolchain_fields) or
            any(not HEX64.fullmatch(str(identity.get(key))) for key in ("compiler_flags_sha256", "runner_sha256"))):
        raise Reject("hosted native build identity differs from the approved installed Linux configuration")
    command = identity["suite_command"]
    if (not isinstance(command, list) or command[:-1] != HOSTED_SUITE_COMMAND or
            not re.fullmatch(r"cgb-corpus-ctest-[0-9a-f]{32}\.xml", str(command[-1]))):
        raise Reject("hosted native suite command is filtered or does not match the observed full CTest stream")
    if (set(originals) != set(HOSTED_SUITE_FILES) or
            receipt["raw_artifact_hashes"] != {name: hashlib.sha256(raw).hexdigest() for name, raw in originals.items()}):
        raise Reject("retained original suite artifact bytes differ from their hosted receipt digests")
    expected = git_bytes(root, ["show", f"{rev}:tests/expected-tests.txt"]).decode("utf-8").splitlines()
    names, rows = hosted_tests(expected, originals["suite-inventory.json"], originals["suite-junit.xml"])
    return identity, names, rows


def validate_final_receipt(root: Path, rev: str, report: dict[str, Any],
                           receipt: dict[str, Any] | None, artifact_dir: Path | None,
                           report_blob: str, snapshot: dict[str, dict[str, Any]], *,
                           live_records: dict[str, dict[str, Any]] | None = None) -> None:
    if receipt is None:
        raise Reject("final receipt is required; contract-only validation is not final qualification")
    if set(receipt) != FINAL_RECEIPT_KEYS:
        raise Reject("final receipt fields differ from the complete receipt contract")
    if receipt["final_revision"] != rev:
        raise Reject("final receipt revision is stale or differs from --rev")
    if receipt["report_blob"] != report_blob or receipt["source_tree_digest"] != report["source_tree_digest"]:
        raise Reject("final receipt source or report blob differs from the exact committed report")
    if artifact_dir is None:
        raise Reject("--check-final requires --artifact-dir for retained raw artifacts")
    candidate = Path(os.path.abspath(artifact_dir if artifact_dir.is_absolute() else root / artifact_dir))
    if candidate != root and root not in candidate.parents:
        raise Reject("--artifact-dir must remain inside the repository")
    cursor = root
    for part in candidate.relative_to(root).parts:
        cursor /= part
        if cursor.is_symlink():
            raise Reject("--artifact-dir path contains a symlink")
    root_dir = candidate.resolve(strict=True)
    if not root_dir.is_dir():
        raise Reject("--artifact-dir is not a directory")

    required_artifacts = set(HOSTED_SUITE_FILES) | set(HOSTED_API_FILES) | {
        "suite-receipt.json", "native-download/artifact.zip", "perf-download/artifact.zip",
        *("perf/" + path for path in HOSTED_PERF_FILES),
    }
    raw_hashes = receipt["raw_artifact_hashes"]
    if not isinstance(raw_hashes, dict) or set(raw_hashes) != required_artifacts:
        raise Reject("final receipt omits raw suite, workflow, cost, or focused source artifacts")
    for path, digest in raw_hashes.items():
        if hashlib.sha256(artifact_file(root_dir, path)).hexdigest() != digest:
            raise Reject(f"retained raw artifact digest differs: {path}")

    records = {path: decode_json(artifact_file(root_dir, path), path, MAX_RECEIPT_BYTES)
               for path in HOSTED_API_FILES}
    run = records["perf/workflow-run.json"]
    if live_records is None:
        live_records = read_authenticated_hosted_workflow(records, rev)
    artifacts = match_hosted_workflow(records, live_records, rev)
    if receipt["hosted_workflow"] != {
        "id": run["id"], "attempt": 1, "native_artifact_id": artifacts["ppu-qualification-suite"]["id"],
        "perf_artifact_id": artifacts["perf-gate"]["id"],
    }:
        raise Reject("final receipt Actions run or artifact IDs differ from authoritative readbacks")
    suite = validate_hosted_archive(artifact_file(root_dir, "native-download/artifact.zip"),
                                    artifacts["ppu-qualification-suite"], HOSTED_SUITE_PUBLIC_FILES)
    if artifact_file(root_dir, "suite-receipt.json", MAX_RECEIPT_BYTES) != suite["suite-receipt.json"]:
        raise Reject("retained hosted suite receipt differs from the exact uploaded artifact")
    originals = {path: artifact_file(root_dir, path) for path in HOSTED_SUITE_FILES}
    tree = git_bytes(root, ["rev-parse", "--verify", f"{rev}^{{tree}}"], limit=128).decode("ascii").strip()
    identity, names, rows = validate_hosted_native(
        root, rev, tree, report_blob, run, suite["suite-receipt.json"], originals)
    if identity != receipt["build_identity"] or names != receipt["suite_inventory"] or rows != receipt["suite_results"]:
        raise Reject("final suite receipt differs from the hosted build and its full installed suite")
    validate_category_results(receipt["continuation_results"], tuple(FINAL_RECEIPT_CONTRACT["continuation_cases"]),
                              ["state_fetch_forks", "state_fetch_omission_controls"], "continuation")
    validate_category_results(receipt["cgb_results"], tuple(FINAL_RECEIPT_CONTRACT["cgb_modes"]),
                              ["cgb_ppu_boundary", "cgb_ppu_boundary_controls"], "CGB software")

    perf = validate_hosted_archive(artifact_file(root_dir, "perf-download/artifact.zip"),
                                   artifacts["perf-gate"], HOSTED_PERF_FILES)
    for path, raw in perf.items():
        if hashlib.sha256(raw).hexdigest() != raw_hashes["perf/" + path]:
            raise Reject("retained performance bytes differ from the exact uploaded artifact")
    legacy_path = "perf/perf-gate-receipt.json"
    cost_path = "perf/phase28/perf/ppu-cost-receipt.json"
    workflow_path = "perf/workflow-run.json"
    run_id = str(run["id"])
    if (receipt["legacy_perf_receipt"] != {
            "status": "pass", "path": legacy_path, "sha256": raw_hashes[legacy_path],
            "workflow_run": workflow_path, "run_id": run_id, "attempt": "1",
        } or receipt["supplemental_perf_receipt"] != {
            "status": "pass", "path": cost_path, "sha256": raw_hashes[cost_path],
            "workflow_run_id": run_id, "workflow_attempt": "1",
        }):
        raise Reject("final legacy/supplemental performance receipt bindings are incomplete or misbound")
    if perf["perf-gate-receipt.json"] != perf["phase28/perf/legacy-perf-gate-receipt.json"]:
        raise Reject("retained perf gate receipt differs from the unchanged legacy receipt")
    cost_receipt = decode_json(perf["phase28/perf/ppu-cost-receipt.json"],
                               "supplemental PPU cost receipt", MAX_RECEIPT_BYTES)
    cost_validator = load_source_module(root, "tests/scripts/verify-ppu-cost.py", snapshot)
    try:
        cost_validator.validate_receipt_data(
            cost_receipt, root, rev, (root_dir / cost_path).parent, allow_synthetic=False,
            expected_run_id=run_id, expected_attempt="1",
        )
    except Exception as error:
        raise Reject(f"supplemental Cachegrind receipt failed independent validation: {error}") from None
    legacy_validator = load_source_module(root, "tests/scripts/verify-perf-gate.py", snapshot)
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            legacy_validator.verify_perf_receipt(
                str(root_dir / legacy_path), rev, str(root_dir / workflow_path), run_id, "1", root,
            )
    except Exception as error:
        raise Reject(f"legacy performance receipt failed independent validation: {error}") from None
    validate_focused_reports(root, root_dir, rev, raw_hashes, snapshot)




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
        "Before the one additional qualification push, D-332 permits one narrow path-guard correction after the D-331 review finding, then the still-unspent D-330 manual workflow_dispatch no-test Actions record preflight because D-327's authenticated readback is terminal. The new run, sole job, timestamped output record and run-bound artifact must agree on the same full candidate SHA and dedicated ref; echoed workflow source is excluded and a push run at that SHA is rejected. The preflight is diagnostic-only and cannot satisfy a Phase 28 requirement or substitute for the final suite and performance receipt.",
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


def self_test_fetch_receipts(root: Path, rev: str, snapshot: dict[str, dict[str, Any]]) -> int:
    checker = load_source_module(root, "tests/scripts/verify-state-forks.py", snapshot)
    spec_raw = snapshot["tests/data/state-forks.json"]["raw"]
    source = snapshot["src/core/gabbaboy.c"]["raw"].decode()
    spec = decode_json(spec_raw, "fixture test specification")
    mutant_fields = [row for row in spec["field_mutants"] if row["field"] in checker.FETCH_CUT_SERIALIZED_FIELDS]
    cuts = []
    for fixture in checker.fetch_cut_fixtures(spec):
        case = f"generated:{fixture['id']}:dmg"
        budget = fixture["prefix_budgets"]["dmg"]
        fields = set(fixture.get("required_fields", [])) | {
            row["field"] for row in mutant_fields if row["case"] == case
        }
        seeds = fixture.get("seeded_wire_fields", [])
        cuts.append({
            "id": case, "profile": "dmg", "fixture_id": fixture["id"], "prefix_budget": budget,
            **{key: fixture.get(key) for key in ("source", "sha256", "size_bytes", "boundary_origin", "boundary_predicate")},
            "stdout_sha256": "a" * 64,
            "boundary_predicates": [{"case": case, "id": key, "value": value}
                                    for key, value in fixture.get("required_boundary_values", {}).items()],
            "field_witnesses": [{"case": case, "id": key} for key in sorted(fields)],
            "category_witnesses": [{"case": case, "id": key} for key in fixture.get("required_categories", [])],
            "seed_boundaries": [{"case": case, "requested": budget, "consumed": budget, "time": budget, "reason": 0}],
            "public_state_seeds": ([{"case": case, "fields": ",".join(seeds),
                                     "origin": fixture.get("seed_origin", "crc-valid-public-load")}] if seeds else []),
        })
    common = {"rev": rev, "spec_sha256": hashlib.sha256(spec_raw).hexdigest(),
              "source_sha256": hashlib.sha256(source.encode()).hexdigest()}
    cuts_raw = json.dumps({
        **common, "schema": "gabbaboy-state-fetch-forks-v1", "runner_sha256": "b" * 64,
        "new_field_coverage": sorted(checker.FETCH_CUT_SERIALIZED_FIELDS), "cases": cuts,
    }).encode()
    omission = {
        **common, "schema": "gabbaboy-state-fetch-omissions-v1", "runner_sha256": "c" * 64,
        "cut_report_sha256": hashlib.sha256(cuts_raw).hexdigest(),
        "omissions": [{"field": row["field"], "case": row["case"],
                       "expected_observations": row["expected_observations"],
                       "observed_observations": row["expected_observations"],
                       "mutant_runner_sha256": "c" * 64,
                       "baseline_stdout_sha256": "d" * 64, "mutant_stdout_sha256": "e" * 64}
                      for row in mutant_fields],
    }
    validate_fetch_receipts(checker, rev, spec_raw, source, cuts_raw, omission)
    cases = (
        ("unbound omission cuts", {"cut_report_sha256": "0" * 64}, "exact source and focused cuts"),
        ("wrong omission runner", {"runner_sha256": "b" * 64}, "exact source and focused cuts"),
        ("missing omission", {"omissions": omission["omissions"][1:]}, "omits or duplicates"),
    )
    for label, change, diagnostic in cases:
        expect_reject(label, lambda: validate_fetch_receipts(
            checker, rev, spec_raw, source, cuts_raw, {**omission, **change}), diagnostic)
    return len(cases)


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

    def phase_root_fixture(base: Path, layout: PurePosixPath) -> None:
        target = base.joinpath(*layout.parts, PHASE28_SLUG)
        target.mkdir(parents=True, exist_ok=True)
        (target / "28-EVIDENCE.md").write_bytes(b"report")

    with tempfile.TemporaryDirectory(prefix="gbb-v05-layout-live-") as temporary:
        base = Path(temporary)
        phase_root_fixture(base, PHASE_ARTIFACT_ROOT)
        if resolve_phase_artifact_root(base) != PHASE_ARTIFACT_ROOT:
            raise Reject("live-only v0.5 layout did not resolve to the live tree")
        positives += 1
    with tempfile.TemporaryDirectory(prefix="gbb-v05-layout-archive-") as temporary:
        base = Path(temporary)
        phase_root_fixture(base, ARCHIVED_PHASE_ARTIFACT_ROOT)
        if resolve_phase_artifact_root(base) != ARCHIVED_PHASE_ARTIFACT_ROOT:
            raise Reject("archive-only v0.5 layout did not resolve to the archive")
        positives += 1
    with tempfile.TemporaryDirectory(prefix="gbb-v05-layout-both-") as temporary:
        base = Path(temporary)
        phase_root_fixture(base, PHASE_ARTIFACT_ROOT)
        phase_root_fixture(base, ARCHIVED_PHASE_ARTIFACT_ROOT)
        expect_reject("live duplicate shadows archived evidence",
                      lambda: resolve_phase_artifact_root(base),
                      "both the live tree and the archive")
        controls += 1
    with tempfile.TemporaryDirectory(prefix="gbb-v05-layout-none-") as temporary:
        expect_reject("missing v0.5 phase evidence",
                      lambda: resolve_phase_artifact_root(Path(temporary)),
                      "missing from both the live tree and the archive")
        controls += 1

    def certificate_declaration(certificate: bytes) -> str:
        lines = certificate.decode("ascii").rstrip("\n").splitlines()
        return "          GBB_PPU_SUITE_CERTIFICATE: |\n" + "".join(
            f"            {line}\n" for line in lines)

    certificate = b"-----BEGIN CERTIFICATE-----\nAQ==\n-----END CERTIFICATE-----\n"
    if certificate_from_workflow_text(certificate_declaration(certificate)) != certificate:
        raise Reject("single workflow certificate self-test failed")
    positives += 1
    duplicate = certificate_declaration(certificate) + certificate_declaration(certificate)
    if certificate_from_workflow_text(duplicate) != certificate:
        raise Reject("identical duplicate workflow certificate self-test failed")
    positives += 1
    frozen_certificate = certificate_from_workflow(root, head)
    if (not frozen_certificate.startswith(b"-----BEGIN CERTIFICATE-----\n") or
            not frozen_certificate.rstrip().endswith(b"-----END CERTIFICATE-----")):
        raise Reject("frozen workflow certificate extraction self-test failed")
    positives += 1
    expect_reject("conflicting duplicate workflow certificates",
                  lambda: certificate_from_workflow_text(
                      duplicate + certificate_declaration(
                          b"-----BEGIN CERTIFICATE-----\nAg==\n-----END CERTIFICATE-----\n")),
                  "conflicting Phase 28 evidence certificates")
    controls += 1
    expect_reject("missing workflow certificate",
                  lambda: certificate_from_workflow_text("jobs: {}\n"),
                  "does not declare a Phase 28 evidence certificate")
    controls += 1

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
    with tempfile.TemporaryDirectory(prefix="gbb-ppu-qualification-") as temporary:
        oversized = Path(temporary).resolve(strict=True) / "oversized.json"
        oversized.write_bytes(b"12345")
        expect_reject("oversized-source-file", lambda: read_bounded_file(oversized, 4, "self-test source"),
                      "byte bound")
        controls += 1

    final_blob = "a" * 40
    expect_reject("missing-final-receipt", lambda: validate_final_receipt(
        root, head, report, None, None, final_blob, snapshot), "final receipt is required")
    controls += 1
    passing_inventory = sorted(REQUIRED_FINAL_TESTS | {"installed_runner_smoke"})
    minimal = dict.fromkeys(FINAL_RECEIPT_KEYS)
    minimal.update(
        final_revision=head, report_blob=final_blob, source_tree_digest=report["source_tree_digest"],
        continuation_results=[
            {"name": name, "status": "pass", "exit_status": 0,
             "ctest_names": ["state_fetch_forks", "state_fetch_omission_controls"]}
            for name in FINAL_RECEIPT_CONTRACT["continuation_cases"]
        ],
        cgb_results=[
            {"name": name, "status": "pass", "exit_status": 0,
             "ctest_names": ["cgb_ppu_boundary", "cgb_ppu_boundary_controls"]}
            for name in FINAL_RECEIPT_CONTRACT["cgb_modes"]
        ],
        raw_artifact_hashes={"raw.bin": "0" * 64},
    )
    for label, mutate, diagnostic in (
        ("stale-receipt", lambda r: r.update(final_revision="0" * 40), "revision is stale"),
        ("missing-raw-evidence", lambda r: r.update(raw_artifact_hashes={}), "omits raw suite"),
    ):
        candidate = copy.deepcopy(minimal)
        mutate(candidate)
        expect_reject(label, lambda candidate=candidate:
                      validate_final_receipt(root, head, report, candidate, Path("."), final_blob, snapshot), diagnostic)
        controls += 1

    def inventory_bytes(names):
        return json.dumps({"kind": "ctestInfo", "tests": [{"name": name} for name in names]}).encode()

    inventory_raw = inventory_bytes(passing_inventory)
    junit = ET.Element("testsuite", tests=str(len(passing_inventory)))
    for name in passing_inventory:
        ET.SubElement(junit, "testcase", name=name, status="run", time="0.01")
    junit_raw = ET.tostring(junit)
    if hosted_tests(passing_inventory, inventory_raw, junit_raw)[0] != passing_inventory:
        raise Reject("complete installed suite self-test inventory did not pass")
    positives += 1
    for inventory in (passing_inventory[1:], passing_inventory + passing_inventory[:1]):
        expect_reject("incomplete or duplicate hosted inventory",
                      lambda: hosted_tests(passing_inventory, inventory_bytes(inventory), junit_raw),
                      "complete installed test contract")
        controls += 1
    for status in ("skipped", "fail"):
        changed_junit = copy.deepcopy(junit)
        changed_junit[0].set("status", status)
        expect_reject(f"hosted {status} suite case",
                      lambda: hosted_tests(passing_inventory, inventory_raw, ET.tostring(changed_junit)),
                      "skipped, failed or repeated")
        controls += 1
    incomplete = copy.deepcopy(junit)
    incomplete.remove(incomplete[0])
    expect_reject("missing hosted JUnit result",
                  lambda: hosted_tests(passing_inventory, inventory_raw, ET.tostring(incomplete)),
                  "results do not match")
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
    controls += self_test_fetch_receipts(root, head, snapshot)
    positives += 1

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
    self_test_preflight()
    print(f"ppu-qualification controls pass positives={positives} controls={controls} "
          f"source_paths={len(SOURCE_PATHS)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-contract", action="store_true")
    mode.add_argument("--check-final", action="store_true")
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--self-test-preflight", action="store_true")
    mode.add_argument("--check-preflight", action="store_true")
    mode.add_argument("--write-report", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--rev", help="full immutable 40-character commit id")
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--artifact-dir", type=Path)
    parser.add_argument("--evidence-dir", type=Path)
    parser.add_argument("--write-receipt", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.write_report:
            write_report(ROOT)
            return 0
        if args.self_test:
            return self_test(ROOT)
        if args.self_test_preflight:
            return self_test_preflight()
        if not args.rev:
            parser.error("--check-contract, --check-final and --check-preflight require --rev FULL_SHA")
        if args.check_contract:
            return check_contract(ROOT, args.rev)
        if args.check_final:
            return check_final(ROOT, args.rev, args.receipt, args.artifact_dir)
        if args.check_preflight:
            if args.evidence_dir is None or args.write_receipt is None:
                parser.error("--check-preflight requires --evidence-dir DIR and --write-receipt FILE")
            check_contract(ROOT, args.rev)
            return check_preflight(ROOT, args.rev, args.evidence_dir, args.write_receipt)
    except (Reject, OSError, subprocess.SubprocessError, UnicodeDecodeError, KeyError, TypeError) as error:
        print(f"ppu-qualification rejected: {str(error)[:240]}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
