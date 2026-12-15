#!/usr/bin/env python3
"""Fail-closed admission and bounded execution controls for the fixed PPU fixture set."""
from __future__ import annotations

import argparse
import copy
import contextlib
import hashlib
import io
import json
import math
import os
import pathlib
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import tarfile
import unittest
from collections.abc import Mapping
from types import SimpleNamespace
from typing import Any
from unittest import mock


MAX_MANIFEST_BYTES = 1024 * 1024
MAX_SOURCES_BYTES = 256 * 1024
MAX_NOTICES_BYTES = 16 * 1024
MAX_LEGACY_MANIFEST_BYTES = 1024 * 1024
MAX_CLOSURE_FILE_BYTES = 16 * 1024 * 1024
MAX_CLOSURE_TOTAL_BYTES = 16 * 1024 * 1024
MAX_ROM_BYTES = 1024 * 1024
MAX_REFERENCE_BYTES = 1024 * 1024
MAX_REASON_CHARS = 256
MAX_LEDGER_BYTES = 256 * 1024
MAX_RAW_CHILD_BYTES = 256 * 1024
MAX_RUNNER_BYTES = 64 * 1024 * 1024
MAX_SOURCE_ARCHIVE_BYTES = 64 * 1024 * 1024
MAX_SOURCE_ARCHIVE_FILES = 32
GIT_TIMEOUT_SECONDS = 10
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")

MEALYBUG_COMMIT = "70e88fb90b59d19dfbb9c3ac36c64105202bb1f4"
MEALYBUG_TREE = "a512db5fa7e09abb34046e754e989dfb928aec0e"
MOONEYE_COMMIT = "31510e12eea6286d36eea060a6adde755e1067aa"
MOONEYE_TREE = "2b8c52424a49a2a7466cf631fd8992c53d0de2fa"
WLA_COMMIT = "91c52b1f4ef3cc8ba3c0638f7536539579af6a9f"
WLA_TREE = "8495d61b96847950e65b1809bf9c7daaccdbd20b"
WLA_ARCHIVE_SHA256 = "24a95d77a79feeb70d1de87d66749c006e37337308ce9c00e44efac4c46ab976"
FONT_SOURCE_PATH = "fixtures/mooneye/font-source.c"
FONT_SOURCE_SIZE = 873
FONT_SOURCE_SHA256 = "5e5b21a1ff66f226e0e3d3ea1630ad4e2d16edbc9fcbb76b70a26b44c2271f52"
FONT_NOTICE_PATH = "fixtures/mooneye/FONT-LICENSE.txt"
FONT_NOTICE_SIZE = 638
FONT_BYTES_SIZE = 2032
FONT_BYTES_SHA256 = "23ba65cb93433b65e7ddcae5f8a7dd2ca232491793848644e625875c6dd6ae43"
FONT_NOTICE_SHA256 = "0b5522f11b7cad00ddc659796cd6891f157da1d72427c738eba2acd8210777a3"
LEGACY_MANIFEST_PATH = "fixtures/ppu/history/phase25-original-nine-case-manifest.json"
LEGACY_MANIFEST_SHA256 = "03afc476af54240b747d32a130d8183bc76e4cd921a8162315e5032e881e9514"
NOTICES_PATH = "fixtures/ppu/NOTICES.txt"
NOTICES_SHA256 = "6e8bd303287a95d6dc992533fe3263345fdd07939cfd36e33c991cfc2e55dd0b"
LICENSE_PATH = "fixtures/ppu/LICENSE.txt"
LICENSE_SIZE = 1096
LICENSE_SHA256 = "8a9a9fe1603b7566d56978c89a6442ae1db2dd96042fb94c20b9647c47afae88"
SOURCE_SIGNATURE = "Pass: B,C,D,E,H,L = 3,5,8,13,21,34; fail: B,C,D,E,H,L = six 0x42 bytes."
SOURCE_BOOT_PATH = "GabbaBoy DMG-CPU-B software profile; start at cartridge entry 0x0100; not measured hardware power-on."
SOURCE_CAPTURE = "Start at 0x0100, follow the guest's PPU synchronization, and inspect registers at the first LD B,B marker before its report loop."
SOURCE_MODEL_CLAIM = "Mooneye source headers report DMG pass; the README names a DMG-CPU-B test unit, not an individual per-case hardware log."
SOURCE_BUDGETS = {
    "mooneye:acceptance/ppu/intr_2_mode3_timing.s": 1_123_584,
    "mooneye:acceptance/ppu/intr_2_mode0_timing.s": 1_123_584,
    "mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s": 11_235_840,
    "mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s": 56_179_200,
}
SOURCE_WALL_SECONDS = 60
PENDING_ELIGIBILITY_REASON = "ROM output bytes are pending two clean reproduction builds."
ADMITTED_ELIGIBILITY_REASON = "The source-qualified ROM was built twice with identical bytes and its exact output digest is recorded."
SOURCE_RIGHTS_REASON = "Selected screenshot and embedded font redistribution rights remain unresolved."
SOURCE_MODEL_REASON = "DMG-blob screenshot labels do not establish DMG-CPU-B applicability."

# These active identities and paths are trusted checker code. The manifest cannot
# remove, rename, replace, or promote an excluded row.
INVENTORY = (
    ("mooneye:acceptance/ppu/intr_2_mode3_timing.s", "mooneye", "acceptance/ppu/intr_2_mode3_timing.s", "author_attested_hardware_expectation"),
    ("mooneye:acceptance/ppu/intr_2_mode0_timing.s", "mooneye", "acceptance/ppu/intr_2_mode0_timing.s", "author_attested_hardware_expectation"),
    ("mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s", "mooneye", "acceptance/ppu/hblank_ly_scx_timing-GS.s", "author_attested_hardware_expectation"),
    ("mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s", "mooneye", "acceptance/ppu/intr_2_mode0_timing_sprites.s", "author_attested_hardware_expectation"),
)
EXPECTED_IDS = tuple(row[0] for row in INVENTORY)
EXCLUDED_INVENTORY = (
    ("mealybug:m3_bgp_change", "src/ppu/m3_bgp_change.asm"),
    ("mealybug:m3_scx_low_3_bits", "src/ppu/m3_scx_low_3_bits.asm"),
    ("mealybug:m3_lcdc_tile_sel_change", "src/ppu/m3_lcdc_tile_sel_change.asm"),
    ("mealybug:m3_window_timing_wx_0", "src/ppu/m3_window_timing_wx_0.asm"),
    ("mealybug:m3_lcdc_obj_size_change_scx", "src/ppu/m3_lcdc_obj_size_change_scx.asm"),
)
EXPECTED_EXCLUDED_IDS = tuple(row[0] for row in EXCLUDED_INVENTORY)
MANIFEST_PATH = "fixtures/ppu/manifest.json"
SOURCES_PATH = "fixtures/ppu/SOURCES.md"
PPU_METADATA_FILES = (MANIFEST_PATH, SOURCES_PATH, NOTICES_PATH, LICENSE_PATH, LEGACY_MANIFEST_PATH)
SOURCE_CANDIDATE_FILES = PPU_METADATA_FILES + (FONT_SOURCE_PATH, FONT_NOTICE_PATH)
PHASE25_SLUG = "GB-25-admit-dmg-ppu-fixtures-and-controls"
# Phase files move from the live tree into the milestone archive. Both roots are
# authoritative; readers try each and require exactly one committed/working copy.
V05_LIVE_PHASES_ROOT = ".planning/phases"
V05_ARCHIVED_PHASES_ROOT = ".planning/milestones/v0.5-phases"
# These remain the canonical live-tree spellings used by historical evidence
# records (baseline_path) recorded before the v0.5 archive.
PHASE25_EVIDENCE_DIR = f"{V05_LIVE_PHASES_ROOT}/{PHASE25_SLUG}"
PHASE25_BASELINE_PATH = f"{PHASE25_EVIDENCE_DIR}/25-BASELINE.json"
PHASE25_EVIDENCE_PATH = f"{PHASE25_EVIDENCE_DIR}/25-EVIDENCE.md"
PHASE25_BASELINE_IMPLEMENTATION_REV = "9e7458fdf93b458786cc3b2abf35aa74cb0f75f1"
PPU_CORPUS_DOC_PATH = "docs/ppu-corpus.md"
MAX_EVIDENCE_BYTES = 256 * 1024
EVIDENCE_CANDIDATE_FILES = frozenset({
    PHASE25_BASELINE_PATH, PHASE25_EVIDENCE_PATH, PPU_CORPUS_DOC_PATH,
    "tests/scripts/verify-ppu-fixtures.py",
})
PHASE25_BOUNDARY_COMMIT = "8c6a7be351476d9f757ecb99626b2aeba4467e7a"
PHASE25_BOUNDARY_FILES = (
    "cmake/VerifyMooneye.cmake",
    "fixtures/mooneye/manifest.json",
    "fixtures/mooneye/daa.gb",
    "fixtures/mooneye/tim00.gb",
    "fixtures/mooneye/tim00_div_trigger.gb",
    "tests/scripts/reproduce-mooneye.sh",
)
PHASE25_BOUNDARY_TREE_SPECS = (
    "src/core", "include/gabbaboy", "fixtures/mooneye", "fixtures/acid2", "fixtures/age",
    "cmake/VerifyMooneye.cmake", "tests/scripts/reproduce-mooneye.sh",
    ".planning/milestones/v0.4-MILESTONE-AUDIT.md",
    ".planning/milestones/v0.4-REQUIREMENTS.md",
    ".planning/milestones/v0.4-ROADMAP.md", ".planning/v0.4-MILESTONE-AUDIT.md",
    ".planning/phases/GB-23-qualified-v0-4-0-release/23-EVIDENCE.md",
    ".planning/phases/GB-24-resolve-remaining-v0-4-evidence-and-verification-gaps/24-EVIDENCE.md",
)
PHASE26_CORE_EXCEPTION_COMMIT = "459c953c05a64096735bc727d8fb3609cd18fa80"
PHASE27_CORE_EXCEPTION_COMMIT = "ee897fff88b08f91d5207ed5ce2c706113692add"
PHASE28_CORE_EXCEPTION_COMMIT = "e6882981e2be749efd8c6bbf78fa06e06f778c04"
# Last commit where the Phase 25 to 28 boundary held. Later work may change core and include.
PHASE28_BOUNDARY_COMMIT = "c5755e4d96ceaaf7ed49f9e821abe40611fa8408"
# Inputs that must still equal the Phase 25 commit in the current checkout.
PHASE25_PROTECTED_INPUT_SPECS = (
    "fixtures/mooneye", "fixtures/acid2", "fixtures/age",
    "cmake/VerifyMooneye.cmake", "tests/scripts/reproduce-mooneye.sh",
)
PHASE26_CORE_EXCEPTION_FILES = (
    "src/core/gabbaboy.c",
    "src/core/gabbaboy_test.h",
)
MAX_BOUNDARY_TREE_BYTES = 32 * 1024 * 1024
MAX_BOUNDARY_TREE_FILES = 16384
MAX_OFFLINE_OUTPUT_BYTES = 8 * 1024 * 1024
INSTALL_SOURCE_PATHS = (
    "CMakeLists.txt", "cmake", "include", "src", "docs/host-contract.json", "LICENSE",
    "fixtures/tracer", "fixtures/visible-demo", "fixtures/mbc1-continuation",
)


def fixed_payload_paths(expected: tuple[str, str, str, str]) -> tuple[str, str | None]:
    _case_id, family, source_path, _oracle_class = expected
    name = pathlib.PurePosixPath(source_path).stem
    rom_path = f"fixtures/ppu/payloads/{family}/{name}.gb"
    reference_path = f"fixtures/ppu/references/mealybug/{name}.png" if family == "mealybug" else None
    return rom_path, reference_path


ACTIVE_PAYLOAD_FILES = tuple(fixed_payload_paths(item)[0] for item in INVENTORY)
ALL_ADMITTED_CANDIDATE_FILES = set(PPU_METADATA_FILES) | set(ACTIVE_PAYLOAD_FILES)
SOURCE_ARCHIVE_FILES = frozenset(
    set(PPU_METADATA_FILES) | set(ACTIVE_PAYLOAD_FILES) |
    {FONT_SOURCE_PATH, FONT_NOTICE_PATH, "fixtures/mooneye/LICENSE.txt", "THIRD_PARTY_NOTICES.md",
     "tests/scripts/reproduce-ppu-mooneye.sh"}
)

TOP_KEYS = {"schema_version", "inventory", "excluded"}
CASE_KEYS = {"id", "family", "source_path", "expected_model", "oracle_class", "eligibility", "qualification"}
EXCLUDED_KEYS = {"id", "family", "source_path", "source_commit", "source_tree", "expected_model",
                 "oracle_class", "eligible", "executed", "rights_reason", "model_reason"}
ELIGIBILITY_KEYS = {"status", "reason"}
QUALIFICATION_KEYS = {"source", "rights", "model", "tool", "protocol", "budget", "payload"}
SOURCE_KEYS = {"commit", "tree", "evidence_ref", "closure"}
CLOSURE_KEYS = {"path", "size_bytes", "sha256", "notice_ref"}
RIGHTS_KEYS = {"status", "evidence_ref", "notice_ref", "notice_sha256"}
MODEL_KEYS = {"status", "expected_model", "evidence_ref", "claim"}
TOOL_KEYS = {"name", "source_ref", "revision", "tree", "archive_sha256", "version", "command", "flags", "patches"}
PROTOCOL_KEYS = {"boot_path", "capture_protocol", "result_signature"}
BUDGET_KEYS = {"max_half_dots", "wall_timeout_seconds"}
PAYLOAD_KEYS = {"status", "rom_path", "rom_size_bytes", "rom_sha256", "reference_path", "reference_size_bytes", "reference_sha256"}


class Reject(Exception):
    """An input failed a stable, fail-closed rule."""


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Reject(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value: str):
    raise Reject(f"non-finite JSON number: {value}")


def strict_json(raw: bytes, where: str) -> dict[str, Any]:
    if len(raw) > MAX_MANIFEST_BYTES:
        raise Reject(f"manifest exceeds {MAX_MANIFEST_BYTES} bytes")
    try:
        text = raw.decode("utf-8", errors="strict")
        value = json.loads(text, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError, Reject) as error:
        raise Reject(f"invalid {where}: {str(error)[:160]}") from None
    if not isinstance(value, dict):
        raise Reject(f"{where} must be a JSON object")
    return value


def keys(value: object, expected: set[str], where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise Reject(f"{where} must be an object")
    actual = set(value)
    if actual != expected:
        missing = sorted(expected - actual)
        unknown = sorted(actual - expected)
        raise Reject(f"{where} keys mismatch missing={missing[:3]} unknown={unknown[:3]}")
    return value


def text(value: object, where: str, *, limit: int = 2048, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value.strip()) or len(value) > limit:
        raise Reject(f"{where} must be a bounded {'string' if allow_empty else 'non-empty string'}")
    if "\x00" in value:
        raise Reject(f"{where} contains NUL")
    return value


def positive_int(value: object, where: str, maximum: int) -> int:
    if type(value) is not int or value <= 0 or value > maximum:
        raise Reject(f"{where} must be an integer in 1..{maximum}")
    return value


def bounded_nonnegative_int(value: object, where: str, maximum: int) -> int:
    if type(value) is not int or value < 0 or value > maximum:
        raise Reject(f"{where} must be an integer in 0..{maximum}")
    return value


def safe_relative(value: object, where: str) -> str:
    value = text(value, where, limit=512)
    path = pathlib.PurePosixPath(value)
    if (path.is_absolute() or "\\" in value or "\x00" in value or
            not path.parts or any(part in ("", ".", "..") for part in path.parts) or
            str(path) != value):
        raise Reject(f"{where} is not a safe relative path")
    return value


def evidence_ref(value: object, sources: str, where: str) -> str:
    value = text(value, where, limit=512)
    if not value.startswith("SOURCES.md#") or value not in sources:
        raise Reject(f"{where} is not bound to a committed SOURCES.md section")
    return value


def digest(value: object, where: str, pattern=HEX64) -> str:
    value = text(value, where, limit=64)
    if not pattern.fullmatch(value):
        raise Reject(f"{where} is not a lowercase digest")
    return value


def bounded_git_blob(root: pathlib.Path, revision: str, path: str, limit: int) -> bytes:
    """Read one regular committed blob with an output cap and finite child lifetime."""
    listing = subprocess.run(
        ["git", "ls-tree", "-z", revision, "--", path], cwd=root,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=GIT_TIMEOUT_SECONDS, check=False,
    )
    if listing.returncode != 0:
        raise Reject(f"cannot inspect committed path {path}")
    rows = [row for row in listing.stdout.split(b"\x00") if row]
    if len(rows) != 1:
        raise Reject(f"committed path missing or ambiguous: {path}")
    try:
        metadata, found_path = rows[0].split(b"\t", 1)
        mode, kind, object_id = metadata.decode("ascii").split(" ")
        actual_path = found_path.decode("utf-8", errors="strict")
    except (ValueError, UnicodeDecodeError):
        raise Reject(f"invalid committed tree record: {path}") from None
    if actual_path != path or mode not in ("100644", "100755") or kind != "blob" or not HEX40.fullmatch(object_id):
        raise Reject(f"committed path is not a regular file: {path}")
    process = subprocess.Popen(
        ["git", "cat-file", "blob", object_id], cwd=root,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    try:
        assert process.stdout is not None
        data = process.stdout.read(limit + 1)
        if len(data) > limit:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            raise Reject(f"committed file exceeds {limit} bytes: {path}")
        try:
            code = process.wait(timeout=GIT_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
            raise Reject(f"git blob read timed out: {path}") from None
        if code != 0:
            raise Reject(f"cannot read committed blob: {path}")
        return data
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        if process.stdout is not None:
            process.stdout.close()


def phase_file_candidates(slug: str, filename: str) -> tuple[str, str]:
    return (f"{V05_LIVE_PHASES_ROOT}/{slug}/{filename}",
            f"{V05_ARCHIVED_PHASES_ROOT}/{slug}/{filename}")


def committed_blob_exists(root: pathlib.Path, revision: str, path: str) -> bool:
    listing = subprocess.run(
        ["git", "ls-tree", "-z", revision, "--", path], cwd=root,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=GIT_TIMEOUT_SECONDS, check=False,
    )
    if listing.returncode != 0:
        raise Reject(f"cannot inspect committed path {path}")
    return any(row for row in listing.stdout.split(b"\x00") if row)


def committed_phase_path(root: pathlib.Path, revision: str, slug: str, filename: str) -> str:
    """Find one phase file in the commit, in the live tree or the v0.5 archive."""
    present = [path for path in phase_file_candidates(slug, filename)
               if committed_blob_exists(root, revision, path)]
    if len(present) != 1:
        raise Reject(f"committed phase file missing or ambiguous: {slug}/{filename}")
    return present[0]


def bounded_phase_git_blob(root: pathlib.Path, revision: str, slug: str,
                           filename: str, limit: int) -> bytes:
    path = committed_phase_path(root, revision, slug, filename)
    return bounded_git_blob(root, revision, path, limit)


def working_phase_path(root: pathlib.Path, slug: str, filename: str) -> str:
    """Resolve one phase file in the working tree, live or archived, exactly once."""
    present = [path for path in phase_file_candidates(slug, filename)
               if root.joinpath(*pathlib.PurePosixPath(path).parts).is_file()]
    if len(present) != 1:
        raise Reject(f"working phase file missing or ambiguous: {slug}/{filename}")
    return present[0]



def fixed_pin(family: str) -> tuple[str, str]:
    return (MEALYBUG_COMMIT, MEALYBUG_TREE) if family == "mealybug" else (MOONEYE_COMMIT, MOONEYE_TREE)


def validate_legacy_history(raw: bytes) -> dict[str, dict[str, Any]]:
    if hashlib.sha256(raw).hexdigest() != LEGACY_MANIFEST_SHA256:
        raise Reject("preserved schema-1 nine-case manifest bytes changed")
    legacy = strict_json(raw, "schema-1 historical manifest")
    if set(legacy) != {"schema_version", "inventory"} or legacy["schema_version"] != 1:
        raise Reject("historical manifest must remain readable as schema version 1")
    rows = legacy["inventory"]
    legacy_ids = list(EXPECTED_EXCLUDED_IDS + EXPECTED_IDS)
    if not isinstance(rows, list) or [row.get("id") if isinstance(row, dict) else None for row in rows] != legacy_ids:
        raise Reject("historical manifest no longer preserves the original nine identities")
    result: dict[str, dict[str, Any]] = {}
    expected_by_id = {row[0]: row for row in INVENTORY}
    expected_by_id.update({row[0]: (row[0], "mealybug", row[1], "author_emulator_image") for row in EXCLUDED_INVENTORY})
    for row in rows:
        expected = expected_by_id[row["id"]]
        if (row.get("family"), row.get("source_path"), row.get("expected_model"), row.get("oracle_class")) != (
                expected[1], expected[2], "DMG-CPU-B", expected[3]):
            raise Reject(f"historical case identity changed: {row['id']}")
        if row.get("eligibility", {}).get("status") != "ineligible":
            raise Reject(f"historical case was promoted: {row['id']}")
        qualification = row.get("qualification")
        if not isinstance(qualification, dict):
            raise Reject(f"historical qualification record is unreadable: {row['id']}")
        source = qualification.get("source")
        if not isinstance(source, dict) or (source.get("commit"), source.get("tree")) != fixed_pin(expected[1]):
            raise Reject(f"historical source pin changed: {row['id']}")
        if qualification.get("payload", {}).get("status") != "pending":
            raise Reject(f"historical payload state changed: {row['id']}")
        result[row["id"]] = row
    return result


def validate_exclusions(rows: object, sources: str,
                        history: dict[str, dict[str, Any]]) -> None:
    if not isinstance(rows, list) or len(rows) != len(EXCLUDED_INVENTORY):
        raise Reject("excluded inventory must preserve exactly five Mealybug identities")
    if [row.get("id") if isinstance(row, dict) else None for row in rows] != list(EXPECTED_EXCLUDED_IDS):
        raise Reject("excluded inventory IDs/order differ from the trusted five-case list")
    for row, (case_id, source_path) in zip(rows, EXCLUDED_INVENTORY):
        item = keys(row, EXCLUDED_KEYS, f"excluded case {case_id}")
        legacy = history[case_id]
        expected = {
            "id": case_id, "family": "mealybug", "source_path": source_path,
            "source_commit": MEALYBUG_COMMIT, "source_tree": MEALYBUG_TREE,
            "expected_model": "DMG-CPU-B", "oracle_class": "author_emulator_image",
            "eligible": False, "executed": False,
            "rights_reason": SOURCE_RIGHTS_REASON, "model_reason": SOURCE_MODEL_REASON,
        }
        if item != expected:
            raise Reject(f"{case_id}: excluded identity, pin, rights/model reason, or inactive status changed")
        if legacy["qualification"]["source"]["evidence_ref"] not in sources:
            raise Reject(f"{case_id}: excluded historical source evidence is not preserved")


def case_record(value: object, expected: tuple[str, str, str, str], sources: str,
                notices: bytes, history: dict[str, dict[str, Any]],
                root: pathlib.Path, rev: str) -> dict[str, Any]:
    case = keys(value, CASE_KEYS, f"case {expected[0]}")
    case_id, family, source_path, oracle_class = expected
    if (case["id"], case["family"], case["source_path"], case["oracle_class"]) != (
        case_id, family, source_path, oracle_class
    ):
        raise Reject(f"{case_id}: fixed identity, source mapping, or oracle class changed")
    if case["expected_model"] != "DMG-CPU-B":
        raise Reject(f"{case_id}: wrong model; expected DMG-CPU-B")

    eligibility = keys(case["eligibility"], ELIGIBILITY_KEYS, f"{case_id}.eligibility")
    eligibility_status = text(eligibility["status"], f"{case_id}.eligibility.status", limit=32)
    reason = text(eligibility["reason"], f"{case_id}.eligibility.reason", limit=MAX_REASON_CHARS)
    if eligibility_status == "ineligible" and reason != PENDING_ELIGIBILITY_REASON:
        raise Reject(f"{case_id}: pending payload reason changed")
    if eligibility_status == "eligible" and reason != ADMITTED_ELIGIBILITY_REASON:
        raise Reject(f"{case_id}: admitted payload reason changed")
    if eligibility_status not in ("ineligible", "eligible"):
        raise Reject(f"{case_id}: unsupported eligibility status")

    qualification = keys(case["qualification"], QUALIFICATION_KEYS, f"{case_id}.qualification")
    source = keys(qualification["source"], SOURCE_KEYS, f"{case_id}.source")
    rights = keys(qualification["rights"], RIGHTS_KEYS, f"{case_id}.rights")
    model = keys(qualification["model"], MODEL_KEYS, f"{case_id}.model")
    tool = keys(qualification["tool"], TOOL_KEYS, f"{case_id}.tool")
    protocol = keys(qualification["protocol"], PROTOCOL_KEYS, f"{case_id}.protocol")
    budget = keys(qualification["budget"], BUDGET_KEYS, f"{case_id}.budget")
    payload = keys(qualification["payload"], PAYLOAD_KEYS, f"{case_id}.payload")

    commit, tree = fixed_pin(family)
    if source["commit"] != commit or source["tree"] != tree:
        raise Reject(f"{case_id}: source commit/tree differ from the fixed reviewed pin")
    evidence_ref(source["evidence_ref"], sources, f"{case_id}.source.evidence_ref")
    legacy = history.get(case_id)
    if legacy is None:
        raise Reject(f"{case_id}: source identity is absent from the preserved schema-1 history")
    legacy_source = legacy["qualification"]["source"]
    if source["evidence_ref"] != legacy_source["evidence_ref"]:
        raise Reject(f"{case_id}: source section does not match its preserved identity")
    if source["closure"] != legacy_source["closure"]:
        raise Reject(f"{case_id}: source/helper closure changed from the immutable schema-1 record")
    closure = source["closure"]
    if not isinstance(closure, list) or not closure or len(closure) > 256:
        raise Reject(f"{case_id}: source closure must contain 1..256 entries")
    seen_paths: set[str] = set()
    closure_total = 0
    source_present = False
    font_generator_present = False
    replacement_font_present = False
    for index, raw_entry in enumerate(closure):
        entry = keys(raw_entry, CLOSURE_KEYS, f"{case_id}.source.closure[{index}]")
        entry_path = safe_relative(entry["path"], f"{case_id}.source.closure[{index}].path")
        if entry_path in seen_paths:
            raise Reject(f"{case_id}: duplicate source closure path {entry_path}")
        seen_paths.add(entry_path)
        size = positive_int(entry["size_bytes"], f"{case_id}.source.closure[{index}].size_bytes", MAX_CLOSURE_FILE_BYTES)
        closure_total += size
        if closure_total > MAX_CLOSURE_TOTAL_BYTES:
            raise Reject(f"{case_id}: source closure exceeds {MAX_CLOSURE_TOTAL_BYTES} bytes")
        entry_digest = digest(entry["sha256"], f"{case_id}.source.closure[{index}].sha256")
        notice = evidence_ref(entry["notice_ref"], sources, f"{case_id}.source.closure[{index}].notice_ref")
        if entry_path == source_path:
            source_present = True
        if entry_path == FONT_SOURCE_PATH:
            font_generator_present = True
            generated_source = bounded_git_blob(root, rev, FONT_SOURCE_PATH, 4096)
            if len(generated_source) != FONT_SOURCE_SIZE or hashlib.sha256(generated_source).hexdigest() != FONT_SOURCE_SHA256:
                raise Reject(f"{case_id}: project zero-font generator bytes changed")
        if entry_path == "common/font.bin":
            replacement_font_present = True
            if (size != FONT_BYTES_SIZE or entry_digest != FONT_BYTES_SHA256 or
                    notice != "SOURCES.md#mooneye-font-replacement"):
                raise Reject(f"{case_id}: generated zero-font bytes/layout record changed")
        for marker in (entry_path, str(size), entry_digest, notice):
            if marker not in sources:
                raise Reject(f"{case_id}: source closure is not fully bound in SOURCES.md ({entry_path})")
    if not source_present or not font_generator_present or not replacement_font_present:
        raise Reject(f"{case_id}: fixed source file is absent from source closure")

    font_notice = bounded_git_blob(root, rev, FONT_NOTICE_PATH, 4096)
    if len(font_notice) != FONT_NOTICE_SIZE or hashlib.sha256(font_notice).hexdigest() != FONT_NOTICE_SHA256:
        raise Reject(f"{case_id}: project zero-font notice bytes changed")

    if rights["status"] != "affirmative":
        raise Reject(f"{case_id}: no affirmative rights evidence")
    rights_ref = evidence_ref(rights["evidence_ref"], sources, f"{case_id}.rights.evidence_ref")
    notice_ref = evidence_ref(rights["notice_ref"], sources, f"{case_id}.rights.notice_ref")
    notice_digest = digest(rights["notice_sha256"], f"{case_id}.rights.notice_sha256")
    if (rights_ref != "SOURCES.md#mooneye-source-license" or
            notice_ref != "SOURCES.md#mooneye-notices" or
            notice_digest != NOTICES_SHA256 or
            hashlib.sha256(notices).hexdigest() != NOTICES_SHA256 or
            notice_digest not in sources):
        raise Reject(f"{case_id}: applicable upstream/project notices are not bound to exact bytes")

    if model["status"] != "affirmative" or model["expected_model"] != "DMG-CPU-B":
        raise Reject(f"{case_id}: exact DMG-CPU-B applicability is unresolved")
    model_ref = evidence_ref(model["evidence_ref"], sources, f"{case_id}.model.evidence_ref")
    claim = text(model["claim"], f"{case_id}.model.claim", limit=MAX_REASON_CHARS)
    if model_ref != "SOURCES.md#mooneye-model" or claim != SOURCE_MODEL_CLAIM or claim not in sources:
        raise Reject(f"{case_id}: author-attested model statement is not bound in SOURCES.md")

    tool_name = text(tool["name"], f"{case_id}.tool.name", limit=128)
    tool_ref = evidence_ref(tool["source_ref"], sources, f"{case_id}.tool.source_ref")
    tool_revision = digest(tool["revision"], f"{case_id}.tool.revision", HEX40)
    tool_tree = digest(tool["tree"], f"{case_id}.tool.tree", HEX40)
    tool_archive = digest(tool["archive_sha256"], f"{case_id}.tool.archive_sha256")
    tool_version = text(tool["version"], f"{case_id}.tool.version", limit=256)
    command = text(tool["command"], f"{case_id}.tool.command", limit=2048)
    flags = tool["flags"]
    patches = tool["patches"]
    if not isinstance(flags, list) or not flags or len(flags) > 64:
        raise Reject(f"{case_id}: tool flags must be a non-empty bounded array")
    if not isinstance(patches, list) or len(patches) > 32:
        raise Reject(f"{case_id}: tool patches must be a bounded array")
    for flag in flags:
        text(flag, f"{case_id}.tool.flag", limit=256)
    for patch in patches:
        digest(patch, f"{case_id}.tool.patch")
    for marker in (tool_name, tool_revision, tool_tree, tool_archive, tool_version, command):
        if marker not in sources:
            raise Reject(f"{case_id}: pinned tool identity/recipe is not bound in SOURCES.md")
    expected_flags = ["-I <suite>/common", "-o <object>", "-nS", "-d", "-S"]
    if (tool_name, tool_ref, tool_revision, tool_tree, tool_archive, tool_version, command, flags, patches) != (
        "WLA-DX", "SOURCES.md#mooneye-builder", WLA_COMMIT, WLA_TREE, WLA_ARCHIVE_SHA256,
        "wla-gb 10.7; wlalink 5.22",
        "wla-gb -I <suite>/common -o <object> <source>; wlalink -nS -d -S <link-file> <rom>",
        expected_flags, []
    ):
        raise Reject(f"{case_id}: WLA-DX identity or recipe differs from the pinned source record")

    boot_path = text(protocol["boot_path"], f"{case_id}.protocol.boot_path", limit=512)
    capture = text(protocol["capture_protocol"], f"{case_id}.protocol.capture_protocol", limit=MAX_REASON_CHARS)
    signature = text(protocol["result_signature"], f"{case_id}.protocol.result_signature", limit=MAX_REASON_CHARS)
    for marker in (boot_path, capture, signature):
        if marker not in sources:
            raise Reject(f"{case_id}: boot/capture/signature protocol is not bound in SOURCES.md")
    half_dots = positive_int(budget["max_half_dots"], f"{case_id}.budget.max_half_dots", 10**12)
    wall = budget["wall_timeout_seconds"]
    if isinstance(wall, bool) or not isinstance(wall, (int, float)) or not math.isfinite(wall) or not (0 < wall <= 3600):
        raise Reject(f"{case_id}: wall timeout must be finite and in (0, 3600]")
    if (boot_path, capture, signature) != (SOURCE_BOOT_PATH, SOURCE_CAPTURE, SOURCE_SIGNATURE):
        raise Reject(f"{case_id}: boot, first-marker, or register-result protocol changed")
    if (half_dots != SOURCE_BUDGETS[case_id] or wall != SOURCE_WALL_SECONDS or
            str(half_dots) not in sources or str(SOURCE_WALL_SECONDS) not in sources):
        raise Reject(f"{case_id}: source-derived half-dot or fixed wall cap changed")

    if payload["status"] not in ("pending", "admitted"):
        raise Reject(f"{case_id}: invalid payload status")
    payload_complete = payload["status"] == "admitted"
    if payload_complete:
        rom_path = safe_relative(payload["rom_path"], f"{case_id}.payload.rom_path")
        expected_rom_path, expected_reference_path = fixed_payload_paths(expected)
        if rom_path != expected_rom_path:
            raise Reject(f"{case_id}: ROM payload path differs from its fixed PPU location")
        rom_size = positive_int(payload["rom_size_bytes"], f"{case_id}.payload.rom_size_bytes", MAX_ROM_BYTES)
        rom_sha = digest(payload["rom_sha256"], f"{case_id}.payload.rom_sha256")
        try:
            rom_bytes = bounded_git_blob(root, rev, rom_path, MAX_ROM_BYTES)
        except Reject as error:
            if "committed path missing or ambiguous" in str(error):
                raise Reject(f"{case_id}: ROM payload bytes are missing") from None
            raise
        if len(rom_bytes) != rom_size or hashlib.sha256(rom_bytes).hexdigest() != rom_sha:
            raise Reject(f"{case_id}: committed ROM payload size or SHA-256 mismatch")
        if family == "mealybug":
            reference_path = safe_relative(payload["reference_path"], f"{case_id}.payload.reference_path")
            if reference_path != expected_reference_path:
                raise Reject(f"{case_id}: image reference path differs from its fixed PPU location")
            reference_size = positive_int(payload["reference_size_bytes"], f"{case_id}.payload.reference_size_bytes", MAX_REFERENCE_BYTES)
            reference_sha = digest(payload["reference_sha256"], f"{case_id}.payload.reference_sha256")
            reference_bytes = bounded_git_blob(root, rev, reference_path, MAX_REFERENCE_BYTES)
            if len(reference_bytes) != reference_size or hashlib.sha256(reference_bytes).hexdigest() != reference_sha:
                raise Reject(f"{case_id}: committed image reference size or SHA-256 mismatch")
        elif any(payload[field] is not None for field in ("reference_path", "reference_size_bytes", "reference_sha256")):
            raise Reject(f"{case_id}: Mooneye protocol case cannot add an image reference")
    elif any(payload[field] is not None for field in ("rom_path", "rom_size_bytes", "rom_sha256", "reference_path", "reference_size_bytes", "reference_sha256")):
        raise Reject(f"{case_id}: pending payload must not bind output bytes")
    if eligibility_status == "eligible" and not payload_complete:
        raise Reject(f"{case_id}: cannot be eligible while payload admission is pending")
    if eligibility_status == "ineligible" and payload_complete:
        raise Reject(f"{case_id}: admitted payload must use eligible status")

    return {
        "id": case_id,
        "family": family,
        "expected_model": "DMG-CPU-B",
        "oracle_class": oracle_class,
        "source_qualified": True,
        "payload_admitted": payload_complete,
        "eligible": eligibility_status == "eligible",
        "blocker": reason,
        "source_evidence": rights_ref,
        "model_evidence": model_ref,
        "tool_evidence": tool_ref,
        "notice_evidence": notice_ref,
        "budget_half_dots": half_dots,
        "budget_wall_seconds": float(wall),
    }


def validate_manifest(raw: bytes, sources_raw: bytes, notices_raw: bytes, legacy_raw: bytes,
                      root: pathlib.Path, rev: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    try:
        sources = sources_raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("SOURCES.md is not valid UTF-8") from None
    if len(sources_raw) > MAX_SOURCES_BYTES:
        raise Reject(f"SOURCES.md exceeds {MAX_SOURCES_BYTES} bytes")
    if len(notices_raw) > MAX_NOTICES_BYTES:
        raise Reject(f"NOTICES.txt exceeds {MAX_NOTICES_BYTES} bytes")
    if len(legacy_raw) > MAX_LEGACY_MANIFEST_BYTES:
        raise Reject("preserved schema-1 manifest exceeds its byte limit")
    history = validate_legacy_history(legacy_raw)
    manifest = strict_json(raw, "manifest")
    manifest = keys(manifest, TOP_KEYS, "manifest")
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 2:
        raise Reject("schema_version must be integer 2")
    rows = manifest["inventory"]
    if not isinstance(rows, list) or len(rows) != len(INVENTORY):
        raise Reject("active inventory must contain exactly four Mooneye rows")
    if [row.get("id") if isinstance(row, dict) else None for row in rows] != list(EXPECTED_IDS):
        raise Reject("active inventory IDs/order differ from the fixed four-case inventory")
    validate_exclusions(manifest["excluded"], sources, history)
    audited = []
    for raw_case, expected in zip(rows, INVENTORY):
        try:
            audited.append(case_record(raw_case, expected, sources, notices_raw, history, root, rev))
        except Reject as error:
            case_id, family, _source_path, oracle_class = expected
            audited.append({"id": case_id, "family": family, "expected_model": "DMG-CPU-B",
                            "oracle_class": oracle_class, "source_qualified": False,
                            "payload_admitted": False, "eligible": False,
                            "blocker": str(error)[:MAX_REASON_CHARS]})
    return manifest, audited


def revision(root: pathlib.Path, value: object) -> str:
    if not isinstance(value, str) or not HEX40.fullmatch(value):
        raise Reject("--rev requires a full lowercase commit id")
    result = subprocess.run(["git", "cat-file", "-e", f"{value}^{{commit}}"], cwd=root,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            timeout=GIT_TIMEOUT_SECONDS, check=False)
    if result.returncode != 0:
        raise Reject("requested commit object is unavailable")
    return value


def immutable_check(root: pathlib.Path, rev: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rev = revision(root, rev)
    manifest_raw = bounded_git_blob(root, rev, MANIFEST_PATH, MAX_MANIFEST_BYTES)
    sources_raw = bounded_git_blob(root, rev, SOURCES_PATH, MAX_SOURCES_BYTES)
    notices_raw = bounded_git_blob(root, rev, NOTICES_PATH, MAX_NOTICES_BYTES)
    try:
        pinned_license_blob(root, rev)
    except Reject as error:
        if (rev != PHASE25_BASELINE_IMPLEMENTATION_REV or
                str(error) != f"committed path missing or ambiguous: {LICENSE_PATH}"):
            raise
    legacy_raw = bounded_git_blob(root, rev, LEGACY_MANIFEST_PATH, MAX_LEGACY_MANIFEST_BYTES)
    return validate_manifest(manifest_raw, sources_raw, notices_raw, legacy_raw, root, rev)


def pinned_license_blob(root: pathlib.Path, rev: str) -> bytes:
    raw = bounded_git_blob(root, rev, LICENSE_PATH, LICENSE_SIZE)
    if len(raw) != LICENSE_SIZE or hashlib.sha256(raw).hexdigest() != LICENSE_SHA256:
        raise Reject("Mooneye MIT fixture license bytes changed")
    return raw


def fallback_report(rev: str | None, message: str) -> dict[str, Any]:
    cases = []
    for case_id, family, _source, oracle in INVENTORY:
        cases.append({"id": case_id, "family": family, "expected_model": "DMG-CPU-B",
                      "oracle_class": oracle, "source_qualified": False,
                      "payload_admitted": False, "eligible": False,
                      "blocker": message[:MAX_REASON_CHARS]})
    return {"schema_version": 2, "revision": rev, "cases": cases,
            "excluded": [{"id": case_id, "eligible": False, "executed": False}
                         for case_id, _source in EXCLUDED_INVENTORY],
            "counts": {"required": 4, "source_qualified": 0, "eligible": 0,
                       "excluded": 5}}


def audit_report(root: pathlib.Path, rev: str, report_path: pathlib.Path) -> int:
    resolved = revision(root, rev)
    try:
        _manifest, audited = immutable_check(root, resolved)
        blockers = [case for case in audited if not case["eligible"]]
        report = {
            "schema_version": 2,
            "revision": resolved,
            "cases": audited,
            "excluded": [{"id": case_id, "eligible": False, "executed": False}
                         for case_id, _source in EXCLUDED_INVENTORY],
            "counts": {
                "required": len(audited),
                "source_qualified": sum(case["source_qualified"] for case in audited),
                "eligible": sum(case["eligible"] for case in audited),
                "excluded": len(EXCLUDED_INVENTORY),
            },
        }
        if any(case["family"] != "mooneye" for case in audited) or len(report["excluded"]) != 5:
            raise Reject("family denominator missing")
        if blockers:
            code = 1
        else:
            code = 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        report = fallback_report(resolved, str(error))
        code = 1
    atomic_json(report_path, report)
    print(f"PPU fixture audit: {report['counts']['eligible']}/4 active eligible; 5 excluded; report={report_path}")
    return code


def atomic_json(path: pathlib.Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.is_symlink():
        raise Reject("report destination may not be a symlink")
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("wb", dir=path.parent, prefix=f".{path.name}.", delete=False) as stream:
            tmp = pathlib.Path(stream.name)
            stream.write((json.dumps(value, sort_keys=True, indent=2) + "\n").encode("utf-8"))
        os.replace(tmp, path)
    finally:
        if tmp is not None and tmp.exists():
            tmp.unlink()


def source_check(root: pathlib.Path, rev: str) -> int:
    try:
        _manifest, cases = immutable_check(root, rev)
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU source qualification rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1
    qualified = sum(case["source_qualified"] for case in cases)
    print(f"PPU source qualification: {qualified}/4 active Mooneye cases qualified; 5 Mealybug cases remain excluded")
    return 0 if qualified == 4 else 1


def git_run(root: pathlib.Path, *args: str, env: dict[str, str] | None = None, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(["git", *args], cwd=root, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=GIT_TIMEOUT_SECONDS, check=False)
    if check and result.returncode != 0:
        raise Reject(f"temporary fixture git command failed: {result.stderr.decode('utf-8', 'replace')[:160]}")
    return result


def fixture_env() -> dict[str, str]:
    env = os.environ.copy()
    env.update({
        "GIT_AUTHOR_NAME": "GabbaBoy Fixture Controls",
        "GIT_AUTHOR_EMAIL": "fixture-controls@noreply.gabbaboy.invalid",
        "GIT_COMMITTER_NAME": "GabbaBoy Fixture Controls",
        "GIT_COMMITTER_EMAIL": "fixture-controls@noreply.gabbaboy.invalid",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
    })
    return env


def init_candidate(path: pathlib.Path, manifest: dict[str, Any], sources: str,
                   payloads: dict[str, bytes] | None = None) -> str:
    path.mkdir(parents=True, exist_ok=True)
    git_run(path, "init", "--quiet", env=fixture_env())
    manifest_path = path / MANIFEST_PATH
    sources_path = path / SOURCES_PATH
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    sources_path.write_text(sources, encoding="utf-8")
    files = [MANIFEST_PATH, SOURCES_PATH]
    for relative, data in (payloads or {}).items():
        relative = safe_relative(relative, "synthetic payload path")
        target = path.joinpath(*pathlib.PurePosixPath(relative).parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        files.append(relative)
    git_run(path, "add", "--", *files, env=fixture_env())
    git_run(path, "commit", "--quiet", "-m", "fixture source qualification snapshot", env=fixture_env())
    return git_run(path, "rev-parse", "HEAD", env=fixture_env()).stdout.decode().strip()


def synthetic_complete() -> tuple[dict[str, Any], str]:
    sources_lines = ["# Synthetic fixture-source evidence for checker controls", ""]
    cases = []
    for index, (case_id, family, source_path, oracle) in enumerate(INVENTORY, 1):
        slug = re.sub(r"[^a-z0-9]+", "-", case_id.lower()).strip("-")
        anchor = f"SOURCES.md#{slug}"
        root_commit, root_tree = fixed_pin(family)
        tool_rev = "a" * 40
        tool_tree = "b" * 40
        tool_name = "synthetic-builder"
        tool_version = "synthetic 1.0"
        command = "synthetic-builder --fixed-input --output <workspace>/result"
        claim = "Pinned synthetic source evidence explicitly claims DMG-CPU-B applicability."
        boot = "boot ROM skipped; cartridge starts at 0x0100"
        capture = "bounded synthetic capture at the fixed result breakpoint"
        signature = "success signature is exactly 0x42"
        size = 128 + index
        source_digest = hashlib.sha256(f"{case_id}:source".encode()).hexdigest()
        notice_digest = hashlib.sha256(f"{case_id}:notice".encode()).hexdigest()
        sources_lines.extend([
            f"## {case_id}", f"reference={anchor}", source_path, str(size), source_digest,
            "SOURCES.md#synthetic-notice", notice_digest, "SOURCES.md#synthetic-rights",
            "SOURCES.md#synthetic-model", claim, "SOURCES.md#synthetic-tool", tool_name,
            tool_rev, tool_tree, tool_version, command, "SOURCES.md#synthetic-protocol",
            boot, capture, signature, "SOURCES.md#synthetic-payload", "",
        ])
        cases.append({
            "id": case_id,
            "family": family,
            "source_path": source_path,
            "expected_model": "DMG-CPU-B",
            "oracle_class": oracle,
            "eligibility": {"status": "ineligible", "reason": PENDING_ELIGIBILITY_REASON},
            "qualification": {
                "source": {"commit": root_commit, "tree": root_tree, "evidence_ref": anchor,
                           "closure": [{"path": source_path, "size_bytes": size, "sha256": source_digest,
                                        "notice_ref": "SOURCES.md#synthetic-notice"}]},
                "rights": {"status": "affirmative", "evidence_ref": "SOURCES.md#synthetic-rights",
                           "notice_ref": "SOURCES.md#synthetic-notice", "notice_sha256": notice_digest},
                "model": {"status": "affirmative", "expected_model": "DMG-CPU-B",
                          "evidence_ref": "SOURCES.md#synthetic-model", "claim": claim},
                "tool": {"name": tool_name, "source_ref": "SOURCES.md#synthetic-tool",
                         "revision": tool_rev, "tree": tool_tree, "version": tool_version,
                         "command": command, "flags": ["--fixed-input", "--output"], "patches": []},
                "protocol": {"boot_path": boot, "capture_protocol": capture, "result_signature": signature},
                "budget": {"max_half_dots": 1000000, "wall_timeout_seconds": 15.0},
                "payload": {"status": "pending", "rom_path": None, "rom_size_bytes": None,
                            "rom_sha256": None, "reference_path": None, "reference_size_bytes": None,
                            "reference_sha256": None},
            },
        })
    sources_lines.extend([
        "## synthetic-rights", "Affirmative synthetic grant for control testing only.",
        "## synthetic-model", "Affirmative synthetic model statement for control testing only.",
        "## synthetic-tool", "Pinned synthetic tool identity and recipe for control testing only.",
        "## synthetic-protocol", "Synthetic boot, capture, and result signature definitions.",
        "## synthetic-notice", "Synthetic notice content; no external asset is used.",
        "## synthetic-payload", "Output bytes deliberately remain pending in this source-only control.",
    ])
    # Slugs with family prefixes map to stable anchors; source docs contain the anchors themselves.
    sources = "\n".join(sources_lines) + "\n"
    return {"schema_version": 1, "inventory": cases}, sources


def run_cli(root: pathlib.Path, *args: str, timeout: float = GIT_TIMEOUT_SECONDS) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(pathlib.Path(__file__).resolve()), *args],
                          cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout, check=False)


def assert_check(root: pathlib.Path, rev: str, should_pass: bool, label: str) -> None:
    result = run_cli(root, "--check-source", "--rev", rev)
    if (result.returncode == 0) != should_pass:
        detail = (result.stdout + result.stderr).decode("utf-8", "replace")[:240]
        raise Reject(f"source control {label} returned {result.returncode}: {detail}")


def source_stage_controls(temp: pathlib.Path) -> None:
    manifest, sources = synthetic_complete()
    base = temp / "synthetic-source-positive"
    positive = init_candidate(base, manifest, sources)
    assert_check(base, positive, True, "complete-positive")

    mutations = []
    mutations.append(("missing-source-commit", lambda m: m["inventory"][0]["qualification"]["source"].update(commit=None)))
    mutations.append(("missing-source-tree", lambda m: m["inventory"][0]["qualification"]["source"].update(tree=None)))
    mutations.append(("missing-source-evidence", lambda m: m["inventory"][0]["qualification"]["source"].update(evidence_ref="")))
    mutations.append(("missing-closure", lambda m: m["inventory"][0]["qualification"]["source"].update(closure=[])))
    mutations.append(("missing-closure-digest", lambda m: m["inventory"][0]["qualification"]["source"]["closure"][0].update(sha256=None)))
    mutations.append(("missing-rights", lambda m: m["inventory"][0]["qualification"]["rights"].update(status="unknown")))
    mutations.append(("missing-rights-evidence", lambda m: m["inventory"][0]["qualification"]["rights"].update(evidence_ref="")))
    mutations.append(("missing-notice", lambda m: m["inventory"][0]["qualification"]["rights"].update(notice_sha256=None)))
    mutations.append(("missing-model", lambda m: m["inventory"][0]["qualification"]["model"].update(status="unknown")))
    mutations.append(("missing-model-reference", lambda m: m["inventory"][0]["qualification"]["model"].update(evidence_ref="")))
    mutations.append(("wrong-model", lambda m: m["inventory"][0].update(expected_model="DMG")))
    mutations.append(("missing-tool-revision", lambda m: m["inventory"][0]["qualification"]["tool"].update(revision=None)))
    mutations.append(("missing-tool-command", lambda m: m["inventory"][0]["qualification"]["tool"].update(command="")))
    mutations.append(("missing-protocol", lambda m: m["inventory"][0]["qualification"]["protocol"].update(capture_protocol="")))
    mutations.append(("missing-budget", lambda m: m["inventory"][0]["qualification"]["budget"].update(max_half_dots=True)))
    for index, (label, mutate) in enumerate(mutations):
        changed = copy.deepcopy(manifest)
        mutate(changed)
        candidate = temp / f"source-negative-{index}"
        rev = init_candidate(candidate, changed, sources)
        assert_check(candidate, rev, False, label)


def candidate_file_bytes(root: pathlib.Path, relative: str, limit: int) -> bytes:
    source = root.joinpath(*pathlib.PurePosixPath(relative).parts)
    try:
        metadata = source.lstat()
    except OSError as error:
        raise Reject(f"candidate evidence unavailable: {relative}: {error.strerror}") from None
    if source.is_symlink() or not source.is_file():
        raise Reject(f"candidate evidence is not a regular non-symlink file: {relative}")
    resolved = source.resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError:
        raise Reject(f"candidate evidence escapes root: {relative}") from None
    if metadata.st_size > limit:
        raise Reject(f"candidate evidence exceeds bound: {relative}")
    data = source.read_bytes()
    if len(data) != metadata.st_size:
        raise Reject(f"candidate evidence changed while being read: {relative}")
    return data


def validate_inventory_candidate(manifest_raw: bytes, sources_raw: bytes) -> None:
    try:
        sources = sources_raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("SOURCES.md is not valid UTF-8") from None
    if len(sources_raw) > MAX_SOURCES_BYTES:
        raise Reject(f"SOURCES.md exceeds {MAX_SOURCES_BYTES} bytes")
    manifest = keys(strict_json(manifest_raw, "candidate manifest"), TOP_KEYS, "candidate manifest")
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
        raise Reject("candidate schema_version must be integer 1")
    rows = manifest["inventory"]
    if not isinstance(rows, list) or len(rows) != len(INVENTORY):
        raise Reject("candidate inventory must contain exactly nine rows")
    if [row.get("id") if isinstance(row, dict) else None for row in rows] != list(EXPECTED_IDS):
        raise Reject("candidate inventory IDs/order differ from the fixed nine-case inventory")

    for row, expected in zip(rows, INVENTORY):
        case_id, family, source_path, oracle_class = expected
        case = keys(row, CASE_KEYS, f"candidate case {case_id}")
        if (case["id"], case["family"], case["source_path"], case["expected_model"], case["oracle_class"]) != (
            case_id, family, source_path, "DMG-CPU-B", oracle_class
        ):
            raise Reject(f"{case_id}: fixed candidate identity changed")
        eligibility = keys(case["eligibility"], ELIGIBILITY_KEYS, f"{case_id}.eligibility")
        if eligibility["status"] not in ("pending", "ineligible"):
            raise Reject(f"{case_id}: repository inventory cannot mark an unqualified case eligible")
        text(eligibility["reason"], f"{case_id}.eligibility.reason", limit=MAX_REASON_CHARS)

        qualification = keys(case["qualification"], QUALIFICATION_KEYS, f"{case_id}.qualification")
        source = keys(qualification["source"], SOURCE_KEYS, f"{case_id}.source")
        keys(qualification["rights"], RIGHTS_KEYS, f"{case_id}.rights")
        keys(qualification["model"], MODEL_KEYS, f"{case_id}.model")
        keys(qualification["tool"], TOOL_KEYS, f"{case_id}.tool")
        keys(qualification["protocol"], PROTOCOL_KEYS, f"{case_id}.protocol")
        keys(qualification["budget"], BUDGET_KEYS, f"{case_id}.budget")
        payload = keys(qualification["payload"], PAYLOAD_KEYS, f"{case_id}.payload")
        fixed_commit, fixed_tree = fixed_pin(family)
        if source["commit"] != fixed_commit or source["tree"] != fixed_tree:
            raise Reject(f"{case_id}: source commit/tree differ from the fixed reviewed pin")
        evidence_ref(source["evidence_ref"], sources, f"{case_id}.source.evidence_ref")
        closure = source["closure"]
        if not isinstance(closure, list) or not closure or len(closure) > 256:
            raise Reject(f"{case_id}: source closure must contain 1..256 entries")
        for index, raw_entry in enumerate(closure):
            entry = keys(raw_entry, CLOSURE_KEYS, f"{case_id}.source.closure[{index}]")
            entry_path = safe_relative(entry["path"], f"{case_id}.source.closure[{index}].path")
            size = positive_int(entry["size_bytes"], f"{case_id}.source.closure[{index}].size_bytes", MAX_CLOSURE_FILE_BYTES)
            entry_digest = digest(entry["sha256"], f"{case_id}.source.closure[{index}].sha256")
            notice = evidence_ref(entry["notice_ref"], sources, f"{case_id}.source.closure[{index}].notice_ref")
            if any(marker not in sources for marker in (entry_path, str(size), entry_digest, notice)):
                raise Reject(f"{case_id}: source closure is not bound in SOURCES.md ({entry_path})")
        if payload["status"] != "pending" or any(
            payload[field] is not None for field in (
                "rom_path", "rom_size_bytes", "rom_sha256", "reference_path",
                "reference_size_bytes", "reference_sha256"
            )
        ):
            raise Reject(f"{case_id}: repository inventory must keep unqualified payload bytes pending")


def check_candidate_inventory(candidate_root: pathlib.Path) -> int:
    try:
        root = candidate_root.resolve(strict=True)
        fixture_parent = root / "fixtures"
        fixture_dir = root / "fixtures/ppu"
        if fixture_parent.is_symlink() or fixture_dir.is_symlink() or not fixture_dir.is_dir():
            raise Reject("candidate fixtures/ppu is missing or linked")
        found = set()
        for current, dirs, files in os.walk(fixture_dir, topdown=True, followlinks=False):
            current_path = pathlib.Path(current)
            for name in dirs:
                if (current_path / name).is_symlink():
                    raise Reject("candidate PPU inventory contains a linked directory")
            for name in files:
                file_path = current_path / name
                if file_path.is_symlink() or not file_path.is_file():
                    raise Reject("candidate PPU inventory contains a non-regular file")
                found.add(file_path.relative_to(root).as_posix())
        if found not in (set(PPU_METADATA_FILES), ALL_ADMITTED_CANDIDATE_FILES):
            extra = sorted(found ^ (ALL_ADMITTED_CANDIDATE_FILES if found & set(ACTIVE_PAYLOAD_FILES) else set(PPU_METADATA_FILES)))
            raise Reject(f"candidate PPU file inventory differs from fixed metadata set: {extra[0] if extra else 'fixtures/ppu'}")
        with tempfile.TemporaryDirectory(prefix="gabbaboy-gb25-inventory-") as temporary:
            snapshot = pathlib.Path(temporary) / "candidate"
            rev = snapshot_candidate(root, snapshot)
            result = run_cli(snapshot, "--check-source", "--rev", rev)
            if result.returncode != 0:
                detail = (result.stdout + result.stderr).decode("utf-8", "replace")[:MAX_REASON_CHARS]
                raise Reject(f"candidate source inventory is not qualified: {detail}")
        print("PASS: fixed inventory contains 4 active Mooneye cases and 5 excluded Mealybug identities")
        return 0
    except (Reject, OSError) as error:
        print(f"PPU inventory rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


def audit_case(root: pathlib.Path, manifest: dict[str, Any], sources: str, label: str,
               *, raw_override: bytes | None = None, expect_source_pass: bool = False,
               payloads: dict[str, bytes] | None = None) -> None:
    temp_repo = root / label
    rev = init_candidate(temp_repo, manifest, sources, payloads)
    if raw_override is not None:
        target = temp_repo / MANIFEST_PATH
        target.write_bytes(raw_override)
        git_run(temp_repo, "add", "--", MANIFEST_PATH, env=fixture_env())
        git_run(temp_repo, "commit", "--quiet", "-m", f"{label} hostile manifest", env=fixture_env())
        rev = git_run(temp_repo, "rev-parse", "HEAD", env=fixture_env()).stdout.decode().strip()
    report = root / f"{label}.report.json"
    result = run_cli(temp_repo, "--audit", "--rev", rev, "--report", str(report))
    if result.returncode == 0:
        raise Reject(f"audit accepted hostile or source-only case {label}")
    if not report.is_file() or report.stat().st_size > MAX_MANIFEST_BYTES:
        raise Reject(f"audit did not write a bounded nine-case report for {label}")
    try:
        emitted = json.loads(report.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise Reject(f"audit report is invalid for {label}") from None
    if [row.get("id") for row in emitted.get("cases", [])] != list(EXPECTED_IDS):
        raise Reject(f"audit report lost a fixed identity for {label}")
    if expect_source_pass:
        assert_check(temp_repo, rev, True, f"{label}-source-positive")


def inventory_case(root: pathlib.Path, manifest: dict[str, Any], sources: str, label: str,
                   should_pass: bool, *, raw_override: bytes | None = None) -> None:
    candidate = root / label
    fixture_dir = candidate / "fixtures/ppu"
    fixture_dir.mkdir(parents=True)
    manifest_path = fixture_dir / "manifest.json"
    manifest_path.write_bytes(raw_override if raw_override is not None else
                              (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode("utf-8"))
    (fixture_dir / "SOURCES.md").write_text(sources, encoding="utf-8")
    result = run_cli(candidate, "--check-inventory", "--candidate-root", str(candidate))
    if (result.returncode == 0) != should_pass:
        detail = (result.stdout + result.stderr).decode("utf-8", "replace")[:240]
        raise Reject(f"inventory control {label} returned {result.returncode}: {detail}")


def synthetic_admitted_payloads() -> tuple[dict[str, Any], str, dict[str, bytes]]:
    manifest, sources = synthetic_complete()
    payloads: dict[str, bytes] = {}
    for case, expected in zip(manifest["inventory"], INVENTORY):
        rom_path, reference_path = fixed_payload_paths(expected)
        rom_bytes = f"synthetic ROM bytes for {case['id']}\n".encode("utf-8")
        payload = case["qualification"]["payload"]
        payload.update({"status": "admitted", "rom_path": rom_path,
                        "rom_size_bytes": len(rom_bytes),
                        "rom_sha256": hashlib.sha256(rom_bytes).hexdigest()})
        payloads[rom_path] = rom_bytes
        if reference_path is not None:
            reference_bytes = f"synthetic image bytes for {case['id']}\n".encode("utf-8")
            payload.update({"reference_path": reference_path,
                            "reference_size_bytes": len(reference_bytes),
                            "reference_sha256": hashlib.sha256(reference_bytes).hexdigest()})
            payloads[reference_path] = reference_bytes
        case["eligibility"] = {"status": "eligible", "reason": ADMITTED_ELIGIBILITY_REASON}
    return manifest, sources, payloads


def audit_positive_case(root: pathlib.Path, manifest: dict[str, Any], sources: str,
                        payloads: dict[str, bytes]) -> None:
    repo = root / "complete-payload-positive"
    rev = init_candidate(repo, manifest, sources, payloads)
    report = root / "complete-payload-positive.report.json"
    result = run_cli(repo, "--audit", "--rev", rev, "--report", str(report))
    if result.returncode != 0:
        detail = (result.stdout + result.stderr).decode("utf-8", "replace")[:240]
        raise Reject(f"audit rejected committed payload positive: {detail}")
    try:
        emitted = json.loads(report.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise Reject("audit payload positive report is invalid") from None
    if (len(emitted.get("cases", [])) != len(INVENTORY) or
            any(not case.get("payload_admitted") or not case.get("eligible")
                for case in emitted["cases"])):
        raise Reject("audit did not verify every committed synthetic payload")


def self_test_admission() -> int:
    try:
        with tempfile.TemporaryDirectory(prefix="gabbaboy-gb25-01-admission-") as temporary:
            temp = pathlib.Path(temporary)
            source_stage_controls(temp)
            manifest, sources = synthetic_complete()
            audit_case(temp, manifest, sources, "complete-source-stage", expect_source_pass=True)

            inventory_manifest, inventory_sources = synthetic_complete()
            inventory_case(temp, inventory_manifest, inventory_sources, "inventory-positive", True)
            missing_inventory = copy.deepcopy(inventory_manifest)
            missing_inventory["inventory"].pop()
            inventory_case(temp, missing_inventory, inventory_sources, "inventory-missing-id", False)
            duplicate_inventory = copy.deepcopy(inventory_manifest)
            duplicate_inventory["inventory"][1]["id"] = duplicate_inventory["inventory"][0]["id"]
            inventory_case(temp, duplicate_inventory, inventory_sources, "inventory-duplicate-id", False)
            malformed_inventory = b'{"schema_version":1,"schema_version":1,"inventory":[]}'
            inventory_case(temp, inventory_manifest, inventory_sources, "inventory-duplicate-key", False,
                           raw_override=malformed_inventory)

            admitted, admitted_sources, payloads = synthetic_admitted_payloads()
            audit_positive_case(temp, admitted, admitted_sources, payloads)

            missing_payload, missing_sources, missing_files = synthetic_admitted_payloads()
            missing_path = next(iter(missing_files))
            del missing_files[missing_path]
            audit_case(temp, missing_payload, missing_sources, "missing-committed-payload",
                       payloads=missing_files)

            changed_digest, changed_sources, changed_files = synthetic_admitted_payloads()
            changed_digest["inventory"][0]["qualification"]["payload"]["rom_sha256"] = "f" * 64
            audit_case(temp, changed_digest, changed_sources, "payload-digest-mismatch",
                       payloads=changed_files)

            redirected, redirected_sources, redirected_files = synthetic_admitted_payloads()
            redirected["inventory"][0]["qualification"]["payload"]["rom_path"] = "fixtures/ppu/elsewhere.gb"
            audit_case(temp, redirected, redirected_sources, "payload-path-mismatch",
                       payloads=redirected_files)

            missing = copy.deepcopy(manifest)
            missing["inventory"].pop()
            audit_case(temp, missing, sources, "missing-id")
            duplicate = copy.deepcopy(manifest)
            duplicate["inventory"][1]["id"] = duplicate["inventory"][0]["id"]
            audit_case(temp, duplicate, sources, "duplicate-id")
            duplicate_key = json.dumps(manifest, sort_keys=True).encode().replace(
                b'"schema_version": 1', b'"schema_version": 1, "schema_version": 1', 1)
            audit_case(temp, manifest, sources, "duplicate-json-key", raw_override=duplicate_key)
            digest_change = copy.deepcopy(manifest)
            digest_change["inventory"][0]["qualification"]["source"]["closure"][0]["sha256"] = "f" * 64
            audit_case(temp, digest_change, sources, "changed-digest")
            wrong_model = copy.deepcopy(manifest)
            wrong_model["inventory"][0]["expected_model"] = "DMG-CPU-A"
            audit_case(temp, wrong_model, sources, "wrong-model")
            missing_rights = copy.deepcopy(manifest)
            missing_rights["inventory"][0]["qualification"]["rights"]["status"] = "unknown"
            audit_case(temp, missing_rights, sources, "missing-rights")
            missing_source = copy.deepcopy(manifest)
            missing_source["inventory"][0]["qualification"]["source"]["evidence_ref"] = ""
            audit_case(temp, missing_source, sources, "missing-source-evidence")
            traversal = copy.deepcopy(manifest)
            traversal["inventory"][0]["qualification"]["source"]["closure"][0]["path"] = "../escape.asm"
            audit_case(temp, traversal, sources, "traversal")
            oversized = json.dumps(manifest).encode() + b" " * (MAX_MANIFEST_BYTES + 1)
            audit_case(temp, manifest, sources, "oversized", raw_override=oversized)
        print("PPU admission controls passed: source-stage and committed-payload controls")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU admission controls failed: {error}", file=sys.stderr)
        return 1


def commit_candidate_snapshot(destination: pathlib.Path, files: dict[str, bytes]) -> str:
    destination.mkdir(parents=True, exist_ok=True)
    git_run(destination, "init", "--quiet", env=fixture_env())
    for relative in sorted(files):
        if relative not in (set(SOURCE_CANDIDATE_FILES) | ALL_ADMITTED_CANDIDATE_FILES |
                            set(EXECUTION_CONTROL_FILES) | set(EVIDENCE_CANDIDATE_FILES)):
            raise Reject(f"candidate snapshot path is outside the fixed allowlist: {relative}")
        data = files[relative]
        target = destination.joinpath(*pathlib.PurePosixPath(relative).parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    git_run(destination, "add", "--", *sorted(files), env=fixture_env())
    git_run(destination, "commit", "--quiet", "-m", "candidate PPU source evidence", env=fixture_env())
    return git_run(destination, "rev-parse", "HEAD", env=fixture_env()).stdout.decode().strip()


def snapshot_candidate(source_root: pathlib.Path, destination: pathlib.Path) -> str:
    source_root = source_root.resolve(strict=True)
    files: dict[str, bytes] = {}
    total = 0
    limits = {
        MANIFEST_PATH: MAX_MANIFEST_BYTES,
        SOURCES_PATH: MAX_SOURCES_BYTES,
        NOTICES_PATH: MAX_NOTICES_BYTES,
        LICENSE_PATH: LICENSE_SIZE,
        LEGACY_MANIFEST_PATH: MAX_LEGACY_MANIFEST_BYTES,
        FONT_SOURCE_PATH: 4096,
        FONT_NOTICE_PATH: 4096,
    }
    for relative in SOURCE_CANDIDATE_FILES:
        source = source_root.joinpath(*pathlib.PurePosixPath(relative).parts)
        try:
            metadata = source.lstat()
        except OSError as error:
            raise Reject(f"candidate source file unavailable: {relative}: {error.strerror}") from None
        if source.is_symlink() or not source.is_file():
            raise Reject(f"candidate source file is not a regular non-symlink file: {relative}")
        try:
            source.resolve(strict=True).relative_to(source_root)
        except ValueError:
            raise Reject(f"candidate file escapes root: {relative}") from None
        if metadata.st_size > limits[relative]:
            raise Reject(f"candidate source file exceeds bound: {relative}")
        data = source.read_bytes()
        if len(data) != metadata.st_size:
            raise Reject(f"candidate source changed while being read: {relative}")
        total += len(data)
        if total > MAX_CLOSURE_TOTAL_BYTES:
            raise Reject("candidate evidence closure exceeds total byte bound")
        files[relative] = data
    payload_present = []
    for relative in ACTIVE_PAYLOAD_FILES:
        source = source_root.joinpath(*pathlib.PurePosixPath(relative).parts)
        if not source.exists():
            continue
        data = candidate_file_bytes(source_root, relative, MAX_ROM_BYTES)
        total += len(data)
        if total > MAX_CLOSURE_TOTAL_BYTES:
            raise Reject("candidate evidence closure exceeds total byte bound")
        files[relative] = data
        payload_present.append(relative)
    if payload_present and set(payload_present) != set(ACTIVE_PAYLOAD_FILES):
        raise Reject("candidate PPU payload inventory is incomplete")
    return commit_candidate_snapshot(destination, files)


def candidate_source_self_test(candidate_root: pathlib.Path) -> int:
    try:
        with tempfile.TemporaryDirectory(prefix="gabbaboy-gb25-02-source-") as temporary:
            temp = pathlib.Path(temporary)
            fixture = temp / "current-candidate"
            rev = snapshot_candidate(candidate_root, fixture)
            result = run_cli(fixture, "--check-source", "--rev", rev)
            if result.returncode != 0:
                detail = (result.stdout + result.stderr).decode("utf-8", "replace")[:MAX_REASON_CHARS]
                print(f"Current immutable source candidate rejected: {detail}", file=sys.stderr)
                return 1

            manifest_raw = (fixture / MANIFEST_PATH).read_bytes()
            sources_raw = (fixture / SOURCES_PATH).read_bytes()
            notices_raw = (fixture / NOTICES_PATH).read_bytes()
            license_raw = (fixture / LICENSE_PATH).read_bytes()
            legacy_raw = (fixture / LEGACY_MANIFEST_PATH).read_bytes()
            font_source_raw = (fixture / FONT_SOURCE_PATH).read_bytes()
            font_notice_raw = (fixture / FONT_NOTICE_PATH).read_bytes()
            base_manifest = strict_json(manifest_raw, "candidate manifest")
            mutations = []

            missing = copy.deepcopy(base_manifest)
            missing["inventory"].pop()
            mutations.append(("missing-active-id", missing, notices_raw))

            duplicate = copy.deepcopy(base_manifest)
            duplicate["inventory"][1]["id"] = duplicate["inventory"][0]["id"]
            mutations.append(("duplicate-active-id", duplicate, notices_raw))

            promoted = copy.deepcopy(base_manifest)
            promoted["excluded"][0]["eligible"] = True
            mutations.append(("promoted-exclusion", promoted, notices_raw))

            changed_pin = copy.deepcopy(base_manifest)
            changed_pin["inventory"][0]["qualification"]["source"]["commit"] = "0" * 40
            mutations.append(("changed-source-pin", changed_pin, notices_raw))

            changed_closure = copy.deepcopy(base_manifest)
            changed_closure["inventory"][0]["qualification"]["source"]["closure"][0]["sha256"] = "f" * 64
            mutations.append(("changed-helper-pin", changed_closure, notices_raw))

            changed_budget = copy.deepcopy(base_manifest)
            changed_budget["inventory"][0]["qualification"]["budget"]["max_half_dots"] += 1
            mutations.append(("changed-budget", changed_budget, notices_raw))

            nonfinite = copy.deepcopy(base_manifest)
            nonfinite["inventory"][0]["qualification"]["budget"]["wall_timeout_seconds"] = float("inf")
            mutations.append(("nonfinite-budget", nonfinite, notices_raw))

            wrong_notice = copy.deepcopy(base_manifest)
            mutations.append(("changed-notice-bytes", wrong_notice, notices_raw + b"x"))

            changed_license = bytearray(license_raw)
            changed_license[0] ^= 1
            license_negative = {
                MANIFEST_PATH: manifest_raw,
                SOURCES_PATH: sources_raw,
                NOTICES_PATH: notices_raw,
                LICENSE_PATH: bytes(changed_license),
                LEGACY_MANIFEST_PATH: legacy_raw,
                FONT_SOURCE_PATH: font_source_raw,
                FONT_NOTICE_PATH: font_notice_raw,
            }
            negative = temp / "negative-license-bytes"
            negative_rev = commit_candidate_snapshot(negative, license_negative)
            rejected = run_cli(negative, "--check-source", "--rev", negative_rev)
            if rejected.returncode == 0 or b"Mooneye MIT fixture license bytes changed" not in rejected.stderr:
                raise Reject("immutable source gate failed to reject changed license bytes")

            missing_license = {
                MANIFEST_PATH: manifest_raw,
                SOURCES_PATH: sources_raw,
                NOTICES_PATH: notices_raw,
                LEGACY_MANIFEST_PATH: legacy_raw,
                FONT_SOURCE_PATH: font_source_raw,
                FONT_NOTICE_PATH: font_notice_raw,
            }
            negative = temp / "negative-missing-license"
            negative_rev = commit_candidate_snapshot(negative, missing_license)
            rejected = run_cli(negative, "--check-source", "--rev", negative_rev)
            if rejected.returncode == 0 or b"committed path missing or ambiguous" not in rejected.stderr:
                raise Reject("immutable source gate failed to reject a candidate without its license")

            for index, (label, changed, notice_bytes) in enumerate(mutations):
                files = {
                    MANIFEST_PATH: json.dumps(changed, sort_keys=True, indent=2, allow_nan=True).encode() + b"\n",
                    SOURCES_PATH: sources_raw,
                    NOTICES_PATH: notice_bytes,
                    LICENSE_PATH: license_raw,
                    LEGACY_MANIFEST_PATH: legacy_raw,
                    FONT_SOURCE_PATH: font_source_raw,
                    FONT_NOTICE_PATH: font_notice_raw,
                }
                negative = temp / f"negative-{index}"
                negative_rev = commit_candidate_snapshot(negative, files)
                rejected = run_cli(negative, "--check-source", "--rev", negative_rev)
                if rejected.returncode == 0:
                    raise Reject(f"immutable source gate accepted causal negative: {label}")

            literal_head = run_cli(fixture, "--check-source", "--rev", "HEAD")
            if literal_head.returncode == 0:
                raise Reject("immutable source gate accepted literal HEAD instead of a full commit id")
            print("PASS: current four-case source candidate is immutable and qualified; 11 causal negatives rejected")
            return 0
    except (Reject, OSError, subprocess.SubprocessError, UnicodeDecodeError) as error:
        print(f"Candidate source admission self-test failed: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


PASS_SIGNATURE = [3, 5, 8, 13, 21, 34]
FAIL_SIGNATURE = [0x42] * 6
RUNNER_RESULT_KEYS = {"schema_version", "executed", "outcome", "reason",
                      "consumed_half_dots", "registers"}
REPORT_KEYS = {"schema_version", "project_revision", "source_revision", "manifest_sha256",
               "core", "build", "cases", "excluded", "counts"}
CORE_KEYS = {"revision", "source_sha256"}
BUILD_KEYS = {"target", "language", "configuration_sha256", "runner_sha256", "runner_size_bytes"}
REPORT_CASE_KEYS = {
    "id", "case_id", "family", "source_revision", "expected_model", "oracle_class",
    "eligible", "executed", "outcome", "reason", "consumed_half_dots", "registers",
    "budget_half_dots", "budget_wall_seconds", "manifest_sha256", "rom_sha256",
    "core_revision", "core_source_sha256", "build_configuration_sha256",
    "runner_sha256", "runner_size_bytes", "child_output_bytes", "child_output_sha256",
}
REPORT_EXCLUDED_KEYS = {"id", "eligible", "executed"}
COUNT_KEYS = {"required", "eligible", "executed", "passed", "excluded"}
CORE_INPUTS = ("src/core/gabbaboy.c", "src/core/gabbaboy_test.h",
               "include/gabbaboy/gabbaboy.h")
BUILD_INPUTS = ("CMakeLists.txt", "tests/CMakeLists.txt")
EXECUTION_CONTROL_FILES = CORE_INPUTS + BUILD_INPUTS


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def committed_digest(root: pathlib.Path, rev: str, paths: tuple[str, ...]) -> str:
    digest_state = hashlib.sha256()
    for path in paths:
        data = bounded_git_blob(root, rev, path, MAX_CLOSURE_FILE_BYTES)
        digest_state.update(path.encode("utf-8"))
        digest_state.update(b"\0")
        digest_state.update(len(data).to_bytes(8, "big"))
        digest_state.update(data)
    return digest_state.hexdigest()


def read_report_revision(root: pathlib.Path, value: object) -> str:
    return revision(root, value)


def admission_snapshot(root: pathlib.Path, rev: str) -> tuple[dict[str, Any], list[dict[str, Any]], bytes]:
    manifest_raw = bounded_git_blob(root, rev, MANIFEST_PATH, MAX_MANIFEST_BYTES)
    manifest, audited = immutable_check(root, rev)
    return manifest, audited, manifest_raw


def case_blocker_outcome(case: dict[str, Any]) -> tuple[str, str]:
    blocker = str(case.get("blocker", "source or payload qualification failed"))[:MAX_REASON_CHARS]
    lowered = blocker.lower()
    if "wrong model" in lowered or "dm g" in lowered or "model" in lowered and "expected" in lowered:
        return "wrong_model", blocker
    if "missing" in lowered or "unavailable" in lowered:
        return "missing", blocker
    return "invalid", blocker


def payload_for_case(root: pathlib.Path, rev: str, case: dict[str, Any]) -> bytes:
    expected = next((row for row in INVENTORY if row[0] == case["id"]), None)
    if expected is None:
        raise Reject("case identity is not in the fixed four-case set")
    rom_path, _reference = fixed_payload_paths(expected)
    data = bounded_git_blob(root, rev, rom_path, MAX_ROM_BYTES)
    if len(data) != 32768:
        raise Reject(f"{case['id']}: ROM payload has invalid size; expected 32768 bytes")
    return data


def check_admission(root: pathlib.Path, rev: str) -> int:
    try:
        resolved = read_report_revision(root, rev)
        _manifest, cases, _raw = admission_snapshot(root, resolved)
        eligible = 0
        for case in cases:
            if not case.get("source_qualified") or not case.get("payload_admitted") or not case.get("eligible"):
                continue
            payload_for_case(root, resolved, case)
            eligible += 1
        print(f"PPU execution admission: {eligible}/4 exact committed ROMs are eligible; 5 Mealybug cases remain excluded")
        return 0 if eligible == len(INVENTORY) else 1
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU execution admission rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


def source_archive_bytes(root: pathlib.Path, rev: str) -> bytes:
    resolved = revision(root, rev)
    expected_size = 0
    for path in sorted(SOURCE_ARCHIVE_FILES):
        limit = MAX_ROM_BYTES if path in ACTIVE_PAYLOAD_FILES else MAX_CLOSURE_FILE_BYTES
        data = pinned_license_blob(root, resolved) if path == LICENSE_PATH else bounded_git_blob(root, resolved, path, limit)
        expected_size += len(data)
        if expected_size > MAX_SOURCE_ARCHIVE_BYTES:
            raise Reject("source archive inputs exceed the aggregate size cap")
    result = subprocess.run(
        ["git", "archive", "--format=tar", resolved, "--", *sorted(SOURCE_ARCHIVE_FILES)],
        cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False,
    )
    if result.returncode != 0 or len(result.stdout) > MAX_SOURCE_ARCHIVE_BYTES:
        raise Reject("cannot create bounded immutable PPU source archive")
    return result.stdout


def validate_source_archive(raw: bytes, root: pathlib.Path, rev: str) -> int:
    if len(raw) > MAX_SOURCE_ARCHIVE_BYTES:
        raise Reject("source archive exceeds the 64 MiB cap")
    resolved = revision(root, rev)
    expected: dict[str, bytes] = {}
    total = 0
    for path in sorted(SOURCE_ARCHIVE_FILES):
        limit = MAX_ROM_BYTES if path in ACTIVE_PAYLOAD_FILES else MAX_CLOSURE_FILE_BYTES
        data = pinned_license_blob(root, resolved) if path == LICENSE_PATH else bounded_git_blob(root, resolved, path, limit)
        total += len(data)
        if total > MAX_SOURCE_ARCHIVE_BYTES:
            raise Reject("source archive inputs exceed the aggregate size cap")
        expected[path] = data
    seen: set[str] = set()
    total = 0
    try:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
            members = archive.getmembers()
            if len(members) > MAX_SOURCE_ARCHIVE_FILES:
                raise Reject("source archive has too many entries")
            for member in members:
                name = member.name[:-1] if member.isdir() and member.name.endswith("/") else member.name
                path = pathlib.PurePosixPath(name)
                if (not name or name.startswith("/") or "\\" in name or "\x00" in name or
                        any(part in ("", ".", "..") for part in path.parts) or path.as_posix() != name):
                    raise Reject("source archive contains an unsafe path")
                if member.isdir():
                    if not any(item.startswith(name.rstrip("/") + "/") for item in expected):
                        raise Reject("source archive contains an unexpected directory")
                    continue
                if not member.isfile() or member.issym() or member.islnk():
                    raise Reject("source archive contains a non-regular entry")
                if name not in expected or name in seen:
                    raise Reject("source archive contains an unexpected or duplicate file")
                limit = MAX_ROM_BYTES if name in ACTIVE_PAYLOAD_FILES else MAX_CLOSURE_FILE_BYTES
                if member.size < 0 or member.size > limit:
                    raise Reject("source archive entry exceeds its size cap")
                total += member.size
                if total > MAX_SOURCE_ARCHIVE_BYTES:
                    raise Reject("source archive entries exceed the aggregate size cap")
                stream = archive.extractfile(member)
                if stream is None:
                    raise Reject("source archive file cannot be read")
                data = stream.read(limit + 1)
                if len(data) != member.size or len(data) > limit or data != expected[name]:
                    raise Reject(f"source archive bytes differ from immutable Git blob: {name}")
                seen.add(name)
    except (tarfile.TarError, OSError) as error:
        raise Reject(f"invalid source archive: {str(error)[:MAX_REASON_CHARS]}") from None
    missing = sorted(set(expected) - seen)
    if missing:
        raise Reject(f"source archive is missing required input or notice: {missing[0]}")
    return len(seen)


def validate_install_tree(prefix: pathlib.Path, manifest_path: pathlib.Path) -> int:
    prefix = prefix.resolve(strict=True)
    if prefix.is_symlink() or not prefix.is_dir():
        raise Reject("install prefix must be a real directory")
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise Reject("CMake install_manifest.txt is missing or linked")
    raw_manifest = manifest_path.read_bytes()
    if len(raw_manifest) > 4 * 1024 * 1024:
        raise Reject("install_manifest.txt exceeds its size cap")
    try:
        lines = raw_manifest.decode("utf-8", "strict").splitlines()
    except UnicodeDecodeError:
        raise Reject("install_manifest.txt is not UTF-8") from None
    if not lines or len(lines) > 16384 or any(not line or "\x00" in line for line in lines):
        raise Reject("install_manifest.txt has an invalid entry list")
    recorded: set[str] = set()
    for line in lines:
        candidate = pathlib.Path(line)
        if not candidate.is_absolute():
            raise Reject("install_manifest.txt contains a relative path")
        try:
            relative = candidate.relative_to(prefix).as_posix()
        except ValueError:
            raise Reject("install_manifest.txt contains a path outside the task install prefix") from None
        if not relative or relative == "." or relative in recorded:
            raise Reject("install_manifest.txt contains an empty or duplicate path")
        lowered = relative.lower()
        parts = pathlib.PurePosixPath(lowered).parts
        basename = pathlib.PurePosixPath(lowered).name
        if ("ppu" in parts or "mealybug" in parts or "mooneye" in parts or
                basename.startswith("test_") or basename in {
                    "wla-gb", "wlalink", "rgbasm", "rgblink", "rgbfix", "font-source.c",
                    "verify-ppu-fixtures.py", "test_ppu", "test_ppu_corpus",
                }):
            raise Reject(f"PPU input, builder, or test binary leaked into consumer install: {relative}")
        try:
            info = candidate.lstat()
        except OSError:
            raise Reject("install_manifest.txt names a missing installed file") from None
        if not stat.S_ISREG(info.st_mode):
            raise Reject("install_manifest.txt names a non-regular installed file")
        recorded.add(relative)
    actual: set[str] = set()
    for current, dirs, files in os.walk(prefix, topdown=True, followlinks=False):
        current_path = pathlib.Path(current)
        for name in dirs:
            if (current_path / name).is_symlink():
                raise Reject("consumer install contains a linked directory")
        for name in files:
            path = current_path / name
            if path.is_symlink() or not path.is_file():
                raise Reject("consumer install contains a non-regular file")
            actual.add(path.relative_to(prefix).as_posix())
    if actual != recorded:
        unexpected = sorted(actual - recorded)
        missing = sorted(recorded - actual)
        raise Reject(f"installed tree differs from actual install_manifest.txt: {unexpected[0] if unexpected else missing[0]}")
    checker = pathlib.Path(__file__).with_name("verify-fixture-admission.py")
    result = subprocess.run(
        [sys.executable, "-I", str(checker), "--check-product-tree", str(prefix),
         "--repo-root", str(pathlib.Path(__file__).resolve().parents[2]), "--layout", "core"],
        cwd=pathlib.Path(__file__).resolve().parents[2],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).decode("utf-8", "replace")[:MAX_REASON_CHARS]
        raise Reject(f"consumer install violates the existing core product allowlist: {detail}")
    return len(recorded)


def checked_install_prefix(build_dir: pathlib.Path, prefix: pathlib.Path) -> pathlib.Path:
    build_dir = build_dir.resolve(strict=True)
    prefix = pathlib.Path(os.path.abspath(prefix))
    try:
        relative = prefix.relative_to(build_dir)
    except ValueError:
        raise Reject("task install prefix must be under its configured build directory") from None
    if not relative.parts or relative == pathlib.Path("."):
        raise Reject("task install prefix must be a child of its configured build directory")
    current = build_dir
    for part in relative.parts[:-1]:
        current = current / part
        if current.is_symlink() or (current.exists() and not current.is_dir()):
            raise Reject("task install prefix has a symlinked or non-directory parent")
    if prefix.is_symlink() or prefix.exists():
        raise Reject("task install prefix already exists; refusing to overwrite it")
    return prefix


def checkout_matches_install_revision(root: pathlib.Path, rev: str) -> None:
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=GIT_TIMEOUT_SECONDS, check=False)
    if head.returncode != 0 or head.stdout.decode("ascii", "replace").strip() != rev:
        raise Reject("build source checkout HEAD differs from the requested immutable revision")
    difference = subprocess.run(["git", "diff", "--quiet", rev, "--", *INSTALL_SOURCE_PATHS],
                               cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=GIT_TIMEOUT_SECONDS, check=False)
    if difference.returncode != 0:
        raise Reject("tracked install inputs differ from the requested immutable revision")
    status = subprocess.run(["git", "status", "--short", "--untracked-files=all", "--", *INSTALL_SOURCE_PATHS],
                            cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=GIT_TIMEOUT_SECONDS, check=False)
    if status.returncode != 0 or status.stdout:
        raise Reject("untracked or modified install inputs prevent immutable package evidence")


@contextlib.contextmanager
def installed_candidate(build_dir: pathlib.Path, prefix: pathlib.Path, rev: str):
    build_dir = build_dir.resolve(strict=True)
    root = pathlib.Path(__file__).resolve().parents[2]
    checkout_matches_install_revision(root, rev)
    cache_path = build_dir / "CMakeCache.txt"
    if cache_path.is_symlink() or not cache_path.is_file():
        raise Reject("build directory is not a configured CMake tree")
    cache = cache_path.read_text(encoding="utf-8", errors="strict")
    source_line = next((line for line in cache.splitlines() if line.startswith("CMAKE_HOME_DIRECTORY:INTERNAL=")), None)
    if source_line is None or pathlib.Path(source_line.split("=", 1)[1]).resolve() != pathlib.Path(__file__).resolve().parents[2]:
        raise Reject("build directory is not configured from this source checkout")
    prefix = checked_install_prefix(build_dir, prefix)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    manifest_path = build_dir / "install_manifest.txt"
    backup: bytes | None = None
    backup_mode: int | None = None
    if manifest_path.exists() or manifest_path.is_symlink():
        if manifest_path.is_symlink() or not manifest_path.is_file():
            raise Reject("existing CMake install_manifest.txt is not a regular file")
        info = manifest_path.stat()
        backup = manifest_path.read_bytes()
        backup_mode = stat.S_IMODE(info.st_mode)
    try:
        result = subprocess.run(
            ["cmake", "--install", str(build_dir), "--prefix", str(prefix)],
            cwd=root,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120, check=False,
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).decode("utf-8", "replace")[:MAX_REASON_CHARS]
            raise Reject(f"CMake consumer install failed: {detail}")
        yield manifest_path
    finally:
        if backup is None:
            try:
                manifest_path.unlink()
            except FileNotFoundError:
                pass
        else:
            manifest_path.write_bytes(backup)
            if backup_mode is not None:
                manifest_path.chmod(backup_mode)


def check_packaging(root: pathlib.Path, rev: str, build_dir: pathlib.Path,
                    install_prefix: pathlib.Path) -> int:
    try:
        build_dir = build_dir.resolve(strict=True)
        install_prefix = checked_install_prefix(build_dir, install_prefix)
    except (Reject, OSError) as error:
        print(f"PPU packaging rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1
    success = False
    try:
        resolved = revision(root, rev)
        checkout_matches_install_revision(root, resolved)
        archive = source_archive_bytes(root, resolved)
        archive_count = validate_source_archive(archive, root, resolved)
        with installed_candidate(build_dir, install_prefix, resolved) as manifest_path:
            installed_count = validate_install_tree(install_prefix, manifest_path)
        print(f"PASS: PPU packaging revision={resolved} archive_files={archive_count} installed_files={installed_count}; PPU inputs and tools are absent from consumer install")
        success = True
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU packaging rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1
    finally:
        if not success and install_prefix.exists():
            shutil.rmtree(install_prefix)


def self_test_packaging(root: pathlib.Path, build_dir: pathlib.Path) -> int:
    root = root.resolve(strict=True)
    resolved_result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     timeout=GIT_TIMEOUT_SECONDS, check=False)
    if resolved_result.returncode != 0:
        raise Reject("cannot resolve HEAD for packaging self-test")
    resolved = resolved_result.stdout.decode("ascii", "strict").strip()
    revision(root, resolved)
    checkout_matches_install_revision(root, resolved)
    archive = source_archive_bytes(root, resolved)
    validate_source_archive(archive, root, resolved)
    negative_controls = 0
    try:
        for missing_path in (NOTICES_PATH, LICENSE_PATH):
            with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as source:
                output = io.BytesIO()
                with tarfile.open(fileobj=output, mode="w:") as mutated:
                    for member in source.getmembers():
                        if member.name == missing_path:
                            continue
                        stream = source.extractfile(member) if member.isfile() else None
                        mutated.addfile(copy.copy(member), stream)
                try:
                    validate_source_archive(output.getvalue(), root, resolved)
                except Reject as error:
                    if "missing required input or notice" not in str(error):
                        raise Reject("missing-notice control failed for the wrong reason") from None
                else:
                    raise Reject(f"missing archive notice control was accepted: {missing_path}")
            negative_controls += 1
    except (tarfile.TarError, OSError) as error:
        raise Reject(f"cannot build missing-notice archive control: {str(error)[:MAX_REASON_CHARS]}") from None

    build_dir = build_dir.resolve(strict=True)
    try:
        checked_install_prefix(build_dir, build_dir.parent / "outside-install-prefix")
    except Reject as error:
        if "must be under its configured build directory" not in str(error):
            raise Reject("outside-prefix control failed for the wrong reason") from None
    else:
        raise Reject("outside-build install prefix was accepted")
    negative_controls += 1
    try:
        checkout_matches_install_revision(root, PHASE25_BOUNDARY_COMMIT)
    except Reject as error:
        if "HEAD differs from the requested immutable revision" not in str(error):
            raise Reject("revision-binding control failed for the wrong reason") from None
    else:
        raise Reject("install from a different checkout revision was accepted")
    negative_controls += 1
    owned_parent = build_dir / "ppu"
    owned_parent.mkdir(parents=True, exist_ok=True)
    prefix = owned_parent / f"packaging-selftest-{os.getpid()}-{os.urandom(4).hex()}"
    injected: pathlib.Path | None = None
    try:
        with installed_candidate(build_dir, prefix, resolved) as manifest_path:
            validate_install_tree(prefix, manifest_path)
            original_manifest = manifest_path.read_bytes()
            injected = prefix / "share/gabbaboy/ppu-example.dat"
            injected.parent.mkdir(parents=True, exist_ok=True)
            injected.write_bytes(bounded_git_blob(root, resolved, ACTIVE_PAYLOAD_FILES[0], MAX_ROM_BYTES))
            manifest_path.write_bytes(original_manifest.rstrip(b"\n") + b"\n" +
                                      str(injected).encode("utf-8") + b"\n")
            try:
                validate_install_tree(prefix, manifest_path)
            except Reject as error:
                if "consumer install violates the existing core product allowlist" not in str(error):
                    raise Reject(f"installed-fixture control failed for the wrong reason: {str(error)[:MAX_REASON_CHARS]}") from None
            else:
                raise Reject("injected installed PPU fixture control was accepted")
            negative_controls += 1
            manifest_path.write_bytes(original_manifest)
            injected.unlink()
        print(f"PASS: PPU packaging controls positive archive/install=1 negative_controls={negative_controls}")
        return 0
    finally:
        if injected is not None and injected.exists():
            injected.unlink()
        if prefix.exists():
            shutil.rmtree(prefix)


def boundary_listing(root: pathlib.Path, rev: str, paths: tuple[str, ...]) -> bytes:
    result = subprocess.run(
        ["git", "ls-tree", "-r", "-z", revision(root, rev), "--", *paths],
        cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False,
    )
    if result.returncode != 0 or len(result.stdout) > MAX_BOUNDARY_TREE_BYTES:
        raise Reject("cannot read bounded immutable CPU/timer/core boundary tree")
    return result.stdout


def committed_boundary_tree(root: pathlib.Path, rev: str,
                            planning_revision: str | None = None) -> dict[str, tuple[str, str]]:
    paths = PHASE25_BOUNDARY_TREE_SPECS
    if planning_revision is None:
        listing = boundary_listing(root, rev, paths)
    else:
        product_paths = tuple(path for path in paths if not path.startswith(".planning/"))
        planning_paths = tuple(path for path in paths if path.startswith(".planning/"))
        listing = boundary_listing(root, rev, product_paths) + boundary_listing(root, planning_revision, planning_paths)
    if len(listing) > MAX_BOUNDARY_TREE_BYTES:
        raise Reject("combined immutable CPU/timer/core boundary tree exceeds its byte bound")
    records: dict[str, tuple[str, str]] = {}
    for raw_record in listing.split(b"\0"):
        if not raw_record:
            continue
        try:
            metadata, raw_path = raw_record.split(b"\t", 1)
            mode, kind, object_id = metadata.decode("ascii", "strict").split(" ")
            path = raw_path.decode("utf-8", "strict")
        except (UnicodeDecodeError, ValueError):
            raise Reject("immutable CPU/timer/core tree contains an invalid Git record") from None
        pure = pathlib.PurePosixPath(path)
        if (kind != "blob" or mode not in ("100644", "100755") or not path or pure.is_absolute() or
                "\\" in path or any(part in ("", ".", "..") for part in pure.parts) or path in records):
            raise Reject("immutable CPU/timer/core tree contains a non-regular or unsafe path")
        records[path] = (mode, object_id)
        if len(records) > MAX_BOUNDARY_TREE_FILES:
            raise Reject("immutable CPU/timer/core tree has too many files")
    missing = sorted(set(PHASE25_BOUNDARY_FILES) - set(records))
    if missing:
        raise Reject(f"fixed CPU/timer boundary input is missing: {missing[0]}")
    return records


def require_boundary_identity(path: str, expected: object, actual: object) -> None:
    if expected != actual:
        raise Reject(f"protected CPU/timer/core/v0.4 boundary changed: {path}")


def phase_core_exception_for_tree(
        root: pathlib.Path, expected: dict[str, tuple[str, str]],
        actual: dict[str, tuple[str, str]]) -> tuple[str | None, dict[str, tuple[str, str]] | None]:
    paths = PHASE26_CORE_EXCEPTION_FILES
    if all(actual.get(path) == expected.get(path) for path in paths):
        return None, None
    for label, pinned_commit in (
            ("Phase 28", PHASE28_CORE_EXCEPTION_COMMIT),
            ("Phase 27", PHASE27_CORE_EXCEPTION_COMMIT),
            ("Phase 26", PHASE26_CORE_EXCEPTION_COMMIT)):
        source = committed_boundary_tree(root, revision(root, pinned_commit))
        if all(actual.get(path) == source.get(path) for path in paths):
            return label, source
    return None, None


def require_boundary_tree_identities(
        expected: dict[str, tuple[str, str]], actual: dict[str, tuple[str, str]],
        phase_source: dict[str, tuple[str, str]] | None, phase_label: str | None) -> None:
    if set(actual) != set(expected):
        extra = sorted(set(actual) - set(expected))
        missing = sorted(set(expected) - set(actual))
        raise Reject(f"protected boundary path set changed: {extra[0] if extra else missing[0]}")
    if phase_source is not None:
        missing_exception = sorted(set(PHASE26_CORE_EXCEPTION_FILES) - set(phase_source))
        if missing_exception:
            raise Reject(f"pinned {phase_label} core exception is missing: {missing_exception[0]}")
    for path in sorted(expected):
        if phase_source is not None and path in PHASE26_CORE_EXCEPTION_FILES:
            if expected[path] == phase_source[path]:
                raise Reject(f"pinned {phase_label} core exception did not change from Phase 25: {path}")
            if actual[path] != phase_source[path]:
                raise Reject(f"pinned {phase_label} core exception changed: {path}")
        else:
            require_boundary_identity(path, expected[path], actual[path])


def require_boundary_worktree(root: pathlib.Path, rev: str, *, planning_revision: str | None = None) -> None:
    paths = tuple(path for path in PHASE25_BOUNDARY_TREE_SPECS
                  if planning_revision is None or not path.startswith(".planning/"))
    difference = subprocess.run(
        ["git", "diff", "--quiet", rev, "--", *paths],
        cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False,
    )
    if difference.returncode != 0:
        raise Reject("CPU/timer/core/v0.4 boundary worktree differs from its immutable commit")
    status = subprocess.run(
        ["git", "status", "--short", "--untracked-files=all", "--", *paths],
        cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False,
    )
    if status.returncode != 0 or status.stdout:
        raise Reject("untracked or modified CPU/timer/core/v0.4 boundary files are present")


def run_mooneye_contract(root: pathlib.Path, rev: str) -> None:
    for path in PHASE25_BOUNDARY_FILES:
        target = root.joinpath(*pathlib.PurePosixPath(path).parts)
        try:
            metadata = target.lstat()
            current = target.read_bytes()
        except OSError as error:
            raise Reject(f"CPU/timer verifier input unavailable: {path}: {error.strerror}") from None
        if not stat.S_ISREG(metadata.st_mode) or target.is_symlink():
            raise Reject(f"CPU/timer verifier input is not a regular file: {path}")
        limit = MAX_ROM_BYTES if path.endswith(".gb") else MAX_CLOSURE_FILE_BYTES
        pinned = bounded_git_blob(root, rev, path, limit)
        if current != pinned:
            raise Reject(f"CPU/timer verifier worktree input differs from immutable revision: {path}")
    result = subprocess.run(
        ["cmake", f"-DGBB_MOONEYE_DIR={root / 'fixtures/mooneye'}",
         "-P", str(root / "cmake/VerifyMooneye.cmake")],
        cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).decode("utf-8", "replace")[:MAX_REASON_CHARS]
        raise Reject(f"existing CPU/timer Mooneye verifier failed: {detail}")


def require_protected_input_bytes(root: pathlib.Path, checkout: pathlib.Path) -> None:
    """Compare each protected input under `checkout` with its Phase 25 blob."""
    records = boundary_listing(root, PHASE25_BOUNDARY_COMMIT, PHASE25_PROTECTED_INPUT_SPECS)
    for raw_record in records.split(b"\0"):
        if not raw_record:
            continue
        metadata, raw_path = raw_record.split(b"\t", 1)
        object_id = metadata.decode("ascii", "strict").split(" ")[2]
        path = raw_path.decode("utf-8", "strict")
        target = checkout.joinpath(*pathlib.PurePosixPath(path).parts)
        try:
            if not stat.S_ISREG(target.lstat().st_mode):
                raise Reject(f"protected input is not a regular file: {path}")
            data = target.read_bytes()
        except OSError as error:
            raise Reject(f"protected input unavailable: {path}: {error.strerror}") from None
        if hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest() == object_id:
            continue
        # A checkout may apply end-of-line conversion; let Git's own filters decide.
        cleaned = subprocess.run(
            ["git", "hash-object", "--stdin", f"--path={path}"], cwd=root, input=data,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=GIT_TIMEOUT_SECONDS, check=False,
        )
        if cleaned.returncode != 0 or cleaned.stdout.decode("ascii", "replace").strip() != object_id:
            raise Reject(f"protected input differs from the Phase 25 commit: {path}")


def require_live_protected_inputs(root: pathlib.Path, head: str) -> None:
    if (boundary_listing(root, head, PHASE25_PROTECTED_INPUT_SPECS) !=
            boundary_listing(root, PHASE25_BOUNDARY_COMMIT, PHASE25_PROTECTED_INPUT_SPECS)):
        raise Reject("protected inputs committed at HEAD differ from the Phase 25 commit")
    status = subprocess.run(
        ["git", "status", "--short", "--untracked-files=all", "--", *PHASE25_PROTECTED_INPUT_SPECS],
        cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False,
    )
    if status.returncode != 0 or status.stdout:
        raise Reject("untracked or modified protected inputs are present")
    require_protected_input_bytes(root, root)
    run_mooneye_contract(root, PHASE25_BOUNDARY_COMMIT)


def self_test_protected_input_mutation(root: pathlib.Path) -> None:
    mutated = "fixtures/mooneye/daa.gb"
    with tempfile.TemporaryDirectory(prefix="gabbaboy-protected-inputs-") as temp_name:
        checkout = pathlib.Path(temp_name)
        # One archive read keeps this control cheap where process creation is slow.
        archive = git_run(root, "archive", "--format=tar", PHASE25_BOUNDARY_COMMIT, "--",
                          *PHASE25_PROTECTED_INPUT_SPECS).stdout
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as entries:
            for entry in entries:
                if not entry.isfile():
                    continue
                target = checkout.joinpath(*pathlib.PurePosixPath(entry.name).parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(entries.extractfile(entry).read())
        require_protected_input_bytes(root, checkout)
        target = checkout.joinpath(*pathlib.PurePosixPath(mutated).parts)
        original = target.read_bytes()
        target.write_bytes(bytes((original[0] ^ 1,)) + original[1:])
        try:
            require_protected_input_bytes(root, checkout)
        except Reject as error:
            if f"protected input differs from the Phase 25 commit: {mutated}" not in str(error):
                raise Reject("protected input mutation control failed for the wrong reason") from None
        else:
            raise Reject("protected input mutation control was accepted")


def check_boundary_trees(root: pathlib.Path, resolved: str, planning_revision: str | None):
    """Compare committed trees only; no worktree state is read."""
    baseline = revision(root, PHASE25_BOUNDARY_COMMIT)
    expected = committed_boundary_tree(root, baseline)
    actual = committed_boundary_tree(root, resolved, planning_revision)
    phase_label, phase_source = phase_core_exception_for_tree(root, expected, actual)
    require_boundary_tree_identities(expected, actual, phase_source, phase_label)
    return baseline, phase_label, phase_source, actual


def check_boundaries(root: pathlib.Path, rev: str, planning_revision: str | None = None) -> int:
    try:
        resolved = revision(root, rev)
        baseline, phase_label, phase_source, _ = check_boundary_trees(root, resolved, planning_revision)
        require_boundary_worktree(root, resolved, planning_revision=planning_revision)
        run_mooneye_contract(root, resolved)
        if phase_source is None:
            print(f"PASS: immutable Phase 25 CPU/timer/core/CGB/v0.4 boundaries match {baseline}; existing Mooneye CPU/timer verifier passed")
        else:
            pinned_commit = {
                "Phase 28": PHASE28_CORE_EXCEPTION_COMMIT,
                "Phase 27": PHASE27_CORE_EXCEPTION_COMMIT,
                "Phase 26": PHASE26_CORE_EXCEPTION_COMMIT,
            }[phase_label]
            print(f"PASS: immutable Phase 25 CPU/timer/core/CGB/v0.4 boundaries match {baseline}; only the exact {phase_label} core blobs from {pinned_commit} are permitted; existing Mooneye CPU/timer verifier passed")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"CPU/timer boundary check rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


def self_test_boundaries(root: pathlib.Path, planning_revision: str | None = None) -> int:
    root = root.resolve(strict=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=GIT_TIMEOUT_SECONDS, check=False)
    if head.returncode != 0:
        raise Reject("cannot resolve HEAD for boundary self-test")
    live_head = revision(root, head.stdout.decode("ascii", "strict").strip())
    # Historical facts are judged at their own commit; the current checkout is judged only on the
    # protected inputs below.
    boundary = revision(root, PHASE28_BOUNDARY_COMMIT)
    _, phase_label, phase_source, current = check_boundary_trees(root, boundary, planning_revision)
    baseline = committed_boundary_tree(root, PHASE25_BOUNDARY_COMMIT)
    if phase_label is None or phase_source is None:
        raise Reject("Phase 28 boundary core does not match an exact pinned phase exception")
    require_live_protected_inputs(root, live_head)
    self_test_protected_input_mutation(root)
    for expected_label, pinned_commit in (
            ("Phase 28", PHASE28_CORE_EXCEPTION_COMMIT),
            ("Phase 27", PHASE27_CORE_EXCEPTION_COMMIT),
            ("Phase 26", PHASE26_CORE_EXCEPTION_COMMIT)):
        pinned_tree = committed_boundary_tree(root, pinned_commit)
        selected_label, selected_tree = phase_core_exception_for_tree(root, baseline, pinned_tree)
        if selected_label != expected_label or selected_tree is None:
            raise Reject(f"{expected_label} boundary did not resolve to its exact pinned core exception")
        require_boundary_tree_identities(baseline, pinned_tree, selected_tree, selected_label)

    wrong_exception = dict(current)
    exception_path = PHASE26_CORE_EXCEPTION_FILES[0]
    wrong_exception[exception_path] = (current[exception_path][0], "0" * 40)
    try:
        require_boundary_tree_identities(baseline, wrong_exception, phase_source, phase_label)
    except Reject as error:
        if f"pinned {phase_label} core exception changed: {exception_path}" not in str(error):
            raise Reject("wrong pinned phase core blob control failed for the wrong reason") from None
    else:
        raise Reject(f"wrong pinned {phase_label} core blob was accepted")

    unlisted_core = dict(current)
    unlisted_path = next(
        (path for path in sorted(baseline)
         if path.startswith("src/core/") and path not in PHASE26_CORE_EXCEPTION_FILES),
        None,
    )
    if unlisted_path is None:
        raise Reject("no unlisted core path is available for the boundary control")
    unlisted_core[unlisted_path] = (current[unlisted_path][0], "0" * 40)
    try:
        require_boundary_tree_identities(baseline, unlisted_core, phase_source, phase_label)
    except Reject as error:
        if f"protected CPU/timer/core/v0.4 boundary changed: {unlisted_path}" not in str(error):
            raise Reject("unlisted core path control failed for the wrong reason") from None
    else:
        raise Reject("unlisted core path change was accepted")

    policy_path = "cmake/VerifyMooneye.cmake"
    original = baseline[policy_path]
    require_boundary_identity(policy_path, original, original)
    original_bytes = bounded_git_blob(root, PHASE25_BOUNDARY_COMMIT, policy_path, MAX_CLOSURE_FILE_BYTES)
    original_oid = hashlib.sha1(
        b"blob " + str(len(original_bytes)).encode("ascii") + b"\0" + original_bytes
    ).hexdigest()
    if original_oid != original[1] or not original_bytes:
        raise Reject("cannot construct a valid one-byte CPU/timer policy mutation")
    mutated_bytes = bytes((original_bytes[0] ^ 1,)) + original_bytes[1:]
    mutated_oid = hashlib.sha1(
        b"blob " + str(len(mutated_bytes)).encode("ascii") + b"\0" + mutated_bytes
    ).hexdigest()
    if mutated_oid == original_oid:
        raise Reject("one-byte CPU/timer policy mutation preserved its Git blob identity")
    try:
        require_boundary_identity(policy_path, original, (original[0], mutated_oid))
    except Reject as error:
        if "protected CPU/timer/core/v0.4 boundary changed" not in str(error):
            raise Reject("CPU/timer policy mutation control failed for the wrong reason") from None
    else:
        raise Reject("CPU/timer policy mutation control was accepted")

    policy_checker = pathlib.Path(__file__).with_name("verify-fixture-admission.py")
    policy_test = subprocess.run(
        [sys.executable, "-I", str(policy_checker), "--repo-root", str(root), "--self-test-ppu-boundary"],
        cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False,
    )
    if policy_test.returncode != 0 or b"negative_controls=1" not in policy_test.stdout:
        detail = (policy_test.stderr or policy_test.stdout).decode("utf-8", "replace")[:MAX_REASON_CHARS]
        raise Reject(f"excluded PPU payload promotion control failed: {detail}")
    print("PASS: immutable CPU/timer boundary controls positive=2 negative_controls=5 (wrong Phase 26 blob, unlisted core path, Phase 25 policy mutation, excluded PPU payload, changed protected input)")
    return 0


def _run_owned_process(command: list[str], cwd: pathlib.Path, env: dict[str, str],
                       timeout: int, label: str) -> bytes:
    process = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, start_new_session=(os.name != "nt"))
    try:
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        if os.name != "nt":
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        else:
            process.terminate()
        try:
            output, _ = process.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            if os.name != "nt":
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                process.kill()
            output, _ = process.communicate()
        raise Reject(f"offline {label} timed out; owned process group was stopped") from None
    if len(output) > MAX_OFFLINE_OUTPUT_BYTES:
        raise Reject(f"offline {label} output exceeded its cap")
    if process.returncode != 0:
        detail = output[-2048:].decode("utf-8", "replace").strip()
        raise Reject(f"offline {label} failed ({process.returncode}): {detail}")
    return output


def _write_executable(path: pathlib.Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    if os.name != "nt":
        path.chmod(0o755)


def _offline_python_driver() -> str:
    return "\n".join((
        "import errno, os, runpy, socket, subprocess, sys",
        "def blocked(*args, **kwargs):",
        "    raise OSError(errno.EACCES, 'Phase 25 offline control denied socket access')",
        "class OfflineSocket(socket.socket):",
        "    def connect(self, *args, **kwargs): return blocked()",
        "    def connect_ex(self, *args, **kwargs): return blocked()",
        "    def sendto(self, *args, **kwargs): return blocked()",
        "socket.socket = OfflineSocket",
        "socket.create_connection = blocked",
        "socket.getaddrinfo = blocked",
        "sys.executable = os.environ.get('GBB_OFFLINE_PYTHON', sys.executable)",
        "arguments = sys.argv[1:]",
        "if arguments and arguments[0] == '--gbb-offline-network-probe':",
        "    try: socket.create_connection(('127.0.0.1', 9), timeout=0.1)",
        "    except OSError as error:",
        "        if 'Phase 25 offline control denied socket access' not in str(error):",
        "            raise SystemExit('network denial control failed for the wrong reason')",
        "        print('PASS: Python socket network attempt denied')",
        "        probe_code = \"import socket; socket.create_connection(('127.0.0.1', 9), timeout=0.1)\"",
        "        child = subprocess.run([sys.executable, '-I', '-c', probe_code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)",
        "        if child.returncode == 0 or b'Phase 25 offline control denied socket access' not in child.stderr:",
        "            raise SystemExit('nested Python socket denial control failed')",
        "        raise SystemExit(0)",
        "    raise SystemExit('Python socket network attempt was not denied')",
        "if arguments and arguments[0] in ('--version', '-V'):",
        "    print('Python ' + sys.version.split()[0]); raise SystemExit(0)",
        "if arguments and arguments[0] == '-I': arguments = arguments[1:]",
        "if arguments and arguments[0] == '-c':",
        "    source = arguments[1]; sys.argv = ['-c', *arguments[2:]]",
        "    exec(compile(source, '<offline-python-command>', 'exec'), {'__name__': '__main__'})",
        "elif arguments and arguments[0] == '-m':",
        "    module = arguments[1]; sys.argv = [module, *arguments[2:]]",
        "    runpy.run_module(module, run_name='__main__', alter_sys=True)",
        "elif arguments:",
        "    sys.argv = arguments; runpy.run_path(arguments[0], run_name='__main__')",
        "else: print('Python ' + sys.version.split()[0])",
        "",
    ))


def self_test_offline(root: pathlib.Path, *, configure_testing: bool, build_runner: bool,
                      planning_revision: str | None = None) -> int:
    root = root.resolve(strict=True)
    build_root = (root / "build").resolve(strict=True)
    owned_parent = build_root / "ppu"
    owned_parent.mkdir(parents=True, exist_ok=True)
    workspace = owned_parent / f"offline-controls-{os.getpid()}-{os.urandom(4).hex()}"
    workspace.mkdir()
    attempts = workspace / "blocked-command-attempts.txt"
    shim_dir = workspace / "bin"
    shim_dir.mkdir()
    python_driver = workspace / "offline-python.py"
    launcher_suffix = ".cmd" if os.name == "nt" else ""
    python_launcher = shim_dir / f"python3{launcher_suffix}"
    real_python = pathlib.Path(sys.executable).resolve(strict=True)
    python_driver.write_text(_offline_python_driver(), encoding="utf-8")
    if os.name == "nt":
        python_command = subprocess.list2cmdline([str(real_python), "-I", str(python_driver)])
        python_launcher_body = f"@echo off\r\n{python_command} %*\r\nexit /b %errorlevel%\r\n"
    else:
        python_launcher_body = ("#!/bin/sh\nexec " + shlex.quote(str(real_python)) + " -I " +
                                shlex.quote(str(python_driver)) + ' "$@"\n')
    _write_executable(python_launcher, python_launcher_body)
    attempts_q = shlex.quote(str(attempts))
    blocked_tools = (
        "curl", "wget", "fetch", "ftp", "ssh", "scp", "sftp", "nc", "netcat", "socat",
        "wla-gb", "wlalink", "rgbasm", "rgblink", "rgbfix",
    )
    for name in blocked_tools:
        suffix = ".cmd" if os.name == "nt" else ""
        if os.name == "nt":
            body = f"@echo off\r\n>>{subprocess.list2cmdline([str(attempts)])} echo {name} %*\r\nexit /b 86\r\n"
        else:
            body = f"#!/bin/sh\nprintf '%s\\n' \"{name} $*\" >> {attempts_q}\nexit 86\n"
        _write_executable(
            shim_dir / f"{name}{suffix}", body,
        )
    real_git = shutil.which("git")
    cmake = shutil.which("cmake")
    if real_git is None or cmake is None or shutil.which("ninja") is None:
        shutil.rmtree(workspace)
        raise Reject("git, CMake, and Ninja are required for offline controls")
    git_shim = shim_dir / f"git{launcher_suffix}"
    if os.name == "nt":
        real_git_command = subprocess.list2cmdline([real_git])
        attempts_command = subprocess.list2cmdline([str(attempts)])
        git_shim_body = (
            "@echo off\r\n"
            "if /i \"%~1\"==\"clone\" goto deny\r\n"
            "if /i \"%~1\"==\"fetch\" goto deny\r\n"
            "if /i \"%~1\"==\"pull\" goto deny\r\n"
            "if /i \"%~1\"==\"push\" goto deny\r\n"
            "if /i \"%~1\"==\"ls-remote\" goto deny\r\n"
            "if /i \"%~1\"==\"submodule\" goto deny\r\n"
            "if /i \"%~1\"==\"remote\" goto deny\r\n"
            f"{real_git_command} %*\r\nexit /b %errorlevel%\r\n"
            ":deny\r\n"
            f">>{attempts_command} echo git %*\r\nexit /b 86\r\n"
        )
    else:
        git_shim_body = (
            "#!/bin/sh\ncase \"${1:-}\" in clone|fetch|pull|push|ls-remote|submodule|remote)\n" +
            f"  printf '%s\\n' \"git $*\" >> {attempts_q}; exit 86;;\n" +
            f"esac\nexec {shlex.quote(real_git)} \"$@\"\n"
        )
    _write_executable(git_shim, git_shim_body)
    env = os.environ.copy()
    env["PATH"] = str(shim_dir) + os.pathsep + env.get("PATH", "")
    env["GBB_OFFLINE_ATTEMPTS"] = str(attempts)
    env["GBB_OFFLINE_PYTHON"] = str(python_launcher)
    try:
        for command in (("curl",), ("wla-gb",), ("git", "fetch", "origin")):
            probe_command = command
            probe_cwd = root
            if os.name == "nt":
                # CreateProcess does not resolve PATH entries to .cmd shims in
                # the same way a shell does. Invoke the exact offline shim so
                # the built-in curl.exe cannot escape this negative control.
                shim = shim_dir / f"{command[0]}.cmd"
                command_line = "call " + subprocess.list2cmdline([shim.name, *command[1:]])
                probe_command = [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", command_line]
                probe_cwd = shim_dir
            probe = subprocess.run(probe_command, cwd=probe_cwd, env=env, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, timeout=5, check=False)
            if probe.returncode != 86 or not attempts.is_file():
                raise Reject(f"offline command shim did not reject {' '.join(command)}")
            if command[0] == "git" and "git fetch" not in attempts.read_text(encoding="utf-8"):
                raise Reject("Git network command was not recorded by the rejecting shim")
            attempts.unlink()
        python_probe = subprocess.run(
            [str(real_python), "-I", str(python_driver), "--gbb-offline-network-probe"], cwd=root, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5, check=False,
        )
        if python_probe.returncode != 0 or b"socket network attempt denied" not in python_probe.stdout:
            detail = (python_probe.stderr or python_probe.stdout).decode("utf-8", "replace")[:MAX_REASON_CHARS]
            raise Reject(f"Python socket denial control failed: {detail}")

        offline_build = workspace / "build"
        _run_owned_process(
            [cmake, "-S", str(root), "-B", str(offline_build), "-G", "Ninja",
             "-DCMAKE_BUILD_TYPE=Debug", f"-DBUILD_TESTING={'ON' if configure_testing else 'OFF'}"],
            root, env, 120, "configuration",
        )
        if build_runner:
            _run_owned_process(
                [cmake, "--build", str(offline_build), "--target", "gabbaboy-runner", "--parallel", "2"],
                root, env, 300, "target build",
            )
        if configure_testing:
            # Invoke the real interpreter directly. A timeout must not kill only
            # cmd.exe while leaving a Python child from python3.cmd running.
            boundary_command = [str(real_python), "-I", str(python_driver),
                                str(pathlib.Path(__file__).resolve()), "--self-test-boundaries"]
            if planning_revision is not None:
                boundary_command.extend(["--planning-revision", planning_revision])
            boundary = subprocess.run(boundary_command, cwd=root, env=env,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      timeout=30, check=False)
            if boundary.returncode != 0:
                detail = (boundary.stderr or boundary.stdout).decode("utf-8", "replace")[-MAX_REASON_CHARS:]
                raise Reject(f"offline boundary controls failed ({boundary.returncode}): {detail}")
        if attempts.exists():
            first = attempts.read_text(encoding="utf-8", errors="replace").splitlines()[0]
            raise Reject(f"offline configure/build/controls attempted a blocked tool: {first}")
        if build_runner:
            print("PASS: offline runner configure/build; Python sockets, network commands and assemblers were denied")
        else:
            print("PASS: offline test-enabled configure and named boundary controls; Python sockets, network commands and assemblers were denied")
        return 0
    finally:
        if workspace.exists():
            shutil.rmtree(workspace)


def runner_snapshot(path: pathlib.Path, destination: pathlib.Path,
                    target_name: str = "test_ppu_corpus") -> tuple[pathlib.Path, str, int]:
    path = pathlib.Path(os.path.abspath(path))
    try:
        metadata = path.lstat()
    except OSError as error:
        raise Reject(f"runner is unavailable: {error.strerror}") from None
    if path.is_symlink() or not stat.S_ISREG(metadata.st_mode) or metadata.st_size <= 0 or metadata.st_size > MAX_RUNNER_BYTES:
        raise Reject("runner must be a regular, non-symlink file within the 64 MiB cap")
    descriptor = None
    try:
        descriptor = os.open(path, owned_runner_open_flags())
        opened = os.fstat(descriptor)
        if (not stat.S_ISREG(opened.st_mode) or opened.st_dev != metadata.st_dev or
                opened.st_ino != metadata.st_ino or opened.st_size != metadata.st_size):
            raise Reject("runner changed while being opened")
        with os.fdopen(descriptor, "rb") as stream:
            descriptor = None
            raw = stream.read(MAX_RUNNER_BYTES + 1)
            after = os.fstat(stream.fileno())
        if (len(raw) != metadata.st_size or len(raw) > MAX_RUNNER_BYTES or
                after.st_size != metadata.st_size or after.st_ino != metadata.st_ino):
            raise Reject("runner changed or exceeded its size cap while being read")
    except OSError as error:
        raise Reject(f"runner could not be read safely: {error.strerror}") from None
    finally:
        if descriptor is not None:
            os.close(descriptor)
    target = destination / target_name
    target.write_bytes(raw)
    target.chmod(metadata.st_mode & 0o777)
    if not os.access(target, os.X_OK):
        raise Reject("runner is not executable")
    return target, sha256_bytes(raw), len(raw)


def owned_runner_identity(metadata: os.stat_result | SimpleNamespace, *,
                          is_windows: bool | None = None) -> tuple[int, int, int, int, int, int]:
    # Windows path stat and fstat can report different st_ctime_ns values for
    # the same file. Keep only fields that compare across both APIs here.
    if is_windows is None:
        is_windows = os.name == "nt"
    mode = stat.S_IFMT(metadata.st_mode)
    change_time = metadata.st_ctime_ns
    if is_windows:
        # Windows path-based stat adds executable bits from the .exe suffix;
        # fstat has no path to inspect. Check executable access separately.
        change_time = 0
    else:
        mode |= stat.S_IMODE(metadata.st_mode)
    return (metadata.st_dev, metadata.st_ino, mode, metadata.st_size,
            metadata.st_mtime_ns, change_time)


def owned_runner_open_flags() -> int:
    # os.open defaults to text mode on Windows; raw os.read must preserve PE bytes.
    return (os.O_RDONLY | getattr(os, "O_BINARY", 0) |
            getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0))


def owned_runner_read_checks(initial_identity: tuple[int, int, int, int, int, int],
                             expected_size: int, read_size: int,
                             after_fd: os.stat_result | SimpleNamespace,
                             after_path: os.stat_result | SimpleNamespace, *,
                             is_windows: bool | None = None) -> tuple[bool, bool, bool]:
    if is_windows is None:
        is_windows = os.name == "nt"
    return (
        read_size == expected_size,
        owned_runner_identity(after_fd, is_windows=is_windows) == initial_identity,
        owned_runner_identity(after_path, is_windows=is_windows) == initial_identity,
    )


def owned_runner_read_stable(initial_identity: tuple[int, int, int, int, int, int],
                             expected_size: int, read_size: int,
                             after_fd: os.stat_result | SimpleNamespace,
                             after_path: os.stat_result | SimpleNamespace, *,
                             is_windows: bool | None = None) -> bool:
    return all(owned_runner_read_checks(initial_identity, expected_size, read_size,
                                        after_fd, after_path, is_windows=is_windows))


def self_test_owned_runner_read_guard() -> None:
    expected_size = 1024
    binary_flag = getattr(os, "O_BINARY", 0)
    if binary_flag and (owned_runner_open_flags() & binary_flag) != binary_flag:
        raise Reject("Windows owned runner descriptor was not opened in binary mode")

    def sample(**changes: int) -> SimpleNamespace:
        values = {
            "st_dev": 7,
            "st_ino": 11,
            "st_mode": stat.S_IFREG | 0o755,
            "st_size": expected_size,
            "st_mtime_ns": 100,
            "st_ctime_ns": 200,
        }
        values.update(changes)
        return SimpleNamespace(**values)

    initial = sample()
    initial_identity = owned_runner_identity(initial, is_windows=True)
    opened = sample(st_ctime_ns=201)
    after_fd = sample(st_ctime_ns=202)
    after_path = sample(st_ctime_ns=203)
    if owned_runner_identity(opened, is_windows=True) != initial_identity:
        raise Reject("Windows runner identity included path/descriptor change time")
    if not owned_runner_read_stable(initial_identity, expected_size, expected_size,
                                    after_fd, after_path, is_windows=True):
        raise Reject("Windows runner guard rejected change time updated during its read")

    mutants = (
        ("descriptor file ID", sample(st_ino=12), after_path, expected_size),
        ("path file ID", after_fd, sample(st_ino=12), expected_size),
        ("file type", sample(st_mode=stat.S_IFDIR | 0o755), after_path, expected_size),
        ("size", sample(st_size=expected_size + 1), after_path, expected_size),
        ("modification time", sample(st_mtime_ns=101), after_path, expected_size),
        ("truncated read", after_fd, after_path, expected_size - 1),
    )
    for label, mutated_fd, mutated_path, read_size in mutants:
        if owned_runner_read_stable(initial_identity, expected_size, read_size,
                                    mutated_fd, mutated_path, is_windows=True):
            raise Reject(f"Windows runner guard accepted a changed {label}")

    posix_change_time = sample(st_ctime_ns=204)
    if owned_runner_read_stable(owned_runner_identity(initial), expected_size, expected_size,
                                posix_change_time, after_path, is_windows=False):
        raise Reject("non-Windows runner guard stopped checking change time")
    print(f"PASS: runner stability accepts Windows change-time drift and rejects {len(mutants)} identity/length mutants")


def inspect_owned_runner(path: pathlib.Path) -> tuple[pathlib.Path, tuple[int, int, int, int, int, int], str]:
    path = pathlib.Path(os.path.abspath(path))
    try:
        metadata = path.lstat()
    except OSError as error:
        raise Reject(f"owned PPU runner is unavailable: {error.strerror}") from None
    if (not stat.S_ISREG(metadata.st_mode) or metadata.st_size <= 0 or
            metadata.st_size > MAX_RUNNER_BYTES or not metadata.st_mode & 0o111 or
            not os.access(path, os.X_OK)):
        raise Reject("owned PPU runner must be a regular executable non-symlink within the 64 MiB cap")

    descriptor = None
    try:
        flags = owned_runner_open_flags()
        descriptor = os.open(path, flags)
        opened = os.fstat(descriptor)
        initial_identity = owned_runner_identity(metadata)
        if not stat.S_ISREG(opened.st_mode) or owned_runner_identity(opened) != initial_identity:
            raise Reject("owned PPU runner changed while being opened")
        digest = hashlib.sha256()
        total = 0
        while total <= MAX_RUNNER_BYTES:
            chunk = os.read(descriptor, min(65536, MAX_RUNNER_BYTES + 1 - total))
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_RUNNER_BYTES:
                raise Reject("owned PPU runner exceeded its 64 MiB read cap")
            digest.update(chunk)
        after_fd = os.fstat(descriptor)
        after_path = path.lstat()
        length_stable, descriptor_stable, path_stable = owned_runner_read_checks(
            initial_identity, metadata.st_size, total, after_fd, after_path)
        if not (length_stable and descriptor_stable and path_stable):
            raise Reject(
                "owned PPU runner changed or was truncated while being read "
                f"(length={length_stable}, descriptor_identity={descriptor_stable}, "
                f"path_identity={path_stable})")
    except OSError as error:
        raise Reject(f"owned PPU runner could not be read safely: {error.strerror}") from None
    finally:
        if descriptor is not None:
            os.close(descriptor)
    return path, initial_identity, digest.hexdigest()


def terminate_child(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGTERM)
        else:
            process.terminate()
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            if os.name == "posix":
                os.killpg(process.pid, signal.SIGKILL)
            else:
                process.kill()
        except ProcessLookupError:
            pass
        process.wait()


def runner_command(runner: pathlib.Path, *arguments: str) -> list[str]:
    """Return a platform-appropriate command for native and script controls."""
    if os.name == "nt":
        try:
            with runner.open("rb") as stream:
                first_line = stream.readline(256).lower()
        except OSError:
            first_line = b""
        if first_line.startswith(b"#!") and b"python" in first_line:
            # Python control fixtures are source scripts, not Win32 images.
            # Launch the exact snapshotted bytes through the configured Python.
            return [sys.executable, "-I", str(runner), *arguments]
    return [str(runner), *arguments]


def bounded_runner_child(runner: pathlib.Path, case_id: str, rom_path: pathlib.Path,
                         wall_seconds: int) -> dict[str, Any]:
    try:
        process = subprocess.Popen(
            runner_command(runner, "--case", case_id, "--rom", str(rom_path)),
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=(os.name == "posix"), close_fds=True,
        )
    except OSError as error:
        return {"executed": False, "outcome": "invalid", "reason": f"runner launch failed: {error.strerror}"[:MAX_REASON_CHARS],
                "consumed_half_dots": 0, "registers": None, "output": b"",
                "output_bytes": 0, "output_sha256": sha256_bytes(b""), "child_reaped": False}

    output_lock = threading.Lock()
    output = {"stdout": bytearray(), "stderr": bytearray()}
    total = 0
    overflow = threading.Event()
    readers = []

    def drain(name: str, stream) -> None:
        nonlocal total
        try:
            while True:
                chunk = stream.read(4096)
                if not chunk:
                    return
                with output_lock:
                    room = MAX_RAW_CHILD_BYTES - total
                    if room > 0:
                        output[name].extend(chunk[:room])
                    total += len(chunk)
                    if total > MAX_RAW_CHILD_BYTES:
                        overflow.set()
                if overflow.is_set():
                    terminate_child(process)
                    return
        except (OSError, ValueError):
            return

    for name, stream in (("stdout", process.stdout), ("stderr", process.stderr)):
        thread = threading.Thread(target=drain, args=(name, stream), daemon=True)
        thread.start()
        readers.append(thread)
    timed_out = False
    started = time.monotonic()
    try:
        process.wait(timeout=wall_seconds)
    except subprocess.TimeoutExpired:
        timed_out = True
        terminate_child(process)
    finally:
        for thread in readers:
            thread.join(timeout=3)
        for stream in (process.stdout, process.stderr):
            if stream is not None:
                stream.close()
        if process.poll() is None:
            terminate_child(process)

    stdout = bytes(output["stdout"])
    stderr = bytes(output["stderr"])
    combined = stdout + stderr
    entered = False
    lines = stdout.splitlines()
    if lines:
        try:
            entered = json.loads(lines[0], object_pairs_hook=unique_pairs) == {"event": "entered"}
        except (json.JSONDecodeError, UnicodeDecodeError):
            pass
    base = {"executed": entered, "outcome": "invalid", "reason": "runner returned an invalid result record",
            "consumed_half_dots": 0, "registers": None, "output": combined,
            "output_bytes": min(total, MAX_RAW_CHILD_BYTES), "output_sha256": sha256_bytes(combined),
            "child_reaped": process.poll() is not None}
    if overflow.is_set():
        base.update(outcome="invalid", reason="runner output exceeded the 256 KiB cap")
        return base
    if timed_out or time.monotonic() - started > wall_seconds:
        base.update(outcome="timeout", reason="runner exceeded the fixed 60-second parent wall cap")
        return base
    if stderr or len(lines) != 2:
        return base
    try:
        event = json.loads(lines[0].decode("utf-8", errors="strict"), object_pairs_hook=unique_pairs)
        record = json.loads(lines[1].decode("utf-8", errors="strict"), object_pairs_hook=unique_pairs)
        if event != {"event": "entered"}:
            raise Reject("missing runner entry event")
        result = keys(record, RUNNER_RESULT_KEYS, "runner result")
        if type(result["schema_version"]) is not int or result["schema_version"] != 1:
            raise Reject("unsupported runner result schema")
        if type(result["executed"]) is not bool or not result["executed"]:
            raise Reject("runner result did not record core execution")
        if result["outcome"] not in ("pass", "fail", "invalid", "wrong_model", "missing", "timeout"):
            raise Reject("runner returned an unsupported outcome")
        reason = text(result["reason"], "runner reason", limit=MAX_REASON_CHARS)
        consumed = result["consumed_half_dots"]
        if type(consumed) is not int or consumed < 0 or consumed > SOURCE_BUDGETS[case_id]:
            raise Reject("runner consumed work outside its fixed half-dot cap")
        registers = result["registers"]
        if registers is not None and (not isinstance(registers, list) or len(registers) != 6 or
                                      any(type(value) is not int or value < 0 or value > 255 for value in registers)):
            raise Reject("runner register signature is malformed")
        outcome = result["outcome"]
        if outcome == "pass" and registers != PASS_SIGNATURE:
            raise Reject("runner pass did not carry the fixed six-register signature")
        if outcome == "pass" and process.returncode != 0:
            raise Reject("runner pass exit code was not zero")
        if outcome in ("fail", "timeout") and process.returncode == 0:
            raise Reject("runner non-pass exit code was zero")
        if outcome not in ("pass", "fail", "timeout"):
            raise Reject("runner result was not an executed guest result")
        base.update(executed=True, outcome=outcome, reason=reason,
                    consumed_half_dots=consumed, registers=registers)
        return base
    except (Reject, UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError) as error:
        base["reason"] = str(error)[:MAX_REASON_CHARS]
        return base


def empty_execution_row(case: dict[str, Any], manifest_sha: str, core_sha: str,
                        config_sha: str, runner_sha: str | None, runner_size: int,
                        outcome: str, reason: str, *, eligible: bool = False) -> dict[str, Any]:
    case_id = case["id"]
    return {
        "id": case_id, "case_id": case_id, "family": "mooneye",
        "source_revision": MOONEYE_COMMIT, "expected_model": "DMG-CPU-B",
        "oracle_class": case.get("oracle_class", "author_attested_hardware_expectation"),
        "eligible": eligible, "executed": False, "outcome": outcome,
        "reason": reason[:MAX_REASON_CHARS], "consumed_half_dots": 0, "registers": None,
        "budget_half_dots": SOURCE_BUDGETS[case_id], "budget_wall_seconds": SOURCE_WALL_SECONDS,
        "manifest_sha256": manifest_sha, "rom_sha256": case.get("rom_sha256"),
        "core_revision": case.get("core_revision"), "core_source_sha256": core_sha,
        "build_configuration_sha256": config_sha, "runner_sha256": runner_sha,
        "runner_size_bytes": runner_size, "child_output_bytes": 0,
        "child_output_sha256": sha256_bytes(b""),
    }


def make_execution_report(root: pathlib.Path, rev: str, runner_path: pathlib.Path,
                          report_path: pathlib.Path) -> int:
    resolved = revision(root, rev)
    manifest_raw = b""
    manifest_sha = sha256_bytes(b"")
    core_sha = "0" * 64
    config_sha = "0" * 64
    runner_sha: str | None = None
    runner_size = 0
    runner_copy: pathlib.Path | None = None
    manifest: dict[str, Any] = {"inventory": []}
    audited: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="gabbaboy-gb25-run-") as temporary:
        temp = pathlib.Path(temporary)
        try:
            manifest, audited, manifest_raw = admission_snapshot(root, resolved)
            manifest_sha = sha256_bytes(manifest_raw)
            core_sha = committed_digest(root, resolved, CORE_INPUTS)
            config_sha = committed_digest(root, resolved, BUILD_INPUTS)
            admission_failures = [case for case in audited
                                  if not (case.get("source_qualified") and case.get("payload_admitted") and case.get("eligible"))]
            payloads: dict[str, bytes] = {}
            payload_errors: dict[str, str] = {}
            if not admission_failures and len(audited) == 4:
                for case in audited:
                    try:
                        payloads[case["id"]] = payload_for_case(root, resolved, case)
                    except Reject as error:
                        payload_errors[case["id"]] = str(error)[:MAX_REASON_CHARS]
            admission_complete = len(audited) == 4 and not admission_failures and not payload_errors and len(payloads) == 4
            runner_error = None
            try:
                runner_copy, runner_sha, runner_size = runner_snapshot(runner_path, temp)
            except (Reject, OSError) as error:
                runner_error = str(error)[:MAX_REASON_CHARS]
            all_admitted = admission_complete and runner_copy is not None
            rows: list[dict[str, Any]] = []
            for index, case in enumerate(audited):
                case_id = case["id"]
                case["core_revision"] = resolved
                case["rom_sha256"] = manifest["inventory"][index]["qualification"]["payload"].get("rom_sha256")
                if not all_admitted:
                    own = next((item for item in admission_failures if item["id"] == case_id), None)
                    if own is not None:
                        outcome, reason = case_blocker_outcome(own)
                    elif case_id in payload_errors:
                        reason = payload_errors[case_id]
                        outcome = "missing" if "missing" in reason.lower() else "invalid"
                    elif runner_error is not None:
                        outcome, reason = "invalid", runner_error
                    else:
                        outcome, reason = "invalid", "execution withheld because complete 4/4 admission failed"
                    row = empty_execution_row(case, manifest_sha, core_sha, config_sha,
                                              runner_sha, runner_size, outcome, reason,
                                              eligible=bool(case.get("eligible")))
                    rows.append(row)
                    continue

                rom_path, _reference = fixed_payload_paths(next(item for item in INVENTORY if item[0] == case_id))
                child_rom = temp / f"{len(rows)}.gb"
                child_rom.write_bytes(payloads[case_id])
                child = bounded_runner_child(runner_copy, case_id, child_rom, SOURCE_WALL_SECONDS)
                row = empty_execution_row(case, manifest_sha, core_sha, config_sha,
                                          runner_sha, runner_size, child["outcome"], child["reason"],
                                          eligible=True)
                row.update({
                    "executed": child["executed"],
                    "consumed_half_dots": child["consumed_half_dots"],
                    "registers": child["registers"],
                    "rom_sha256": sha256_bytes(payloads[case_id]),
                    "child_output_bytes": child["output_bytes"],
                    "child_output_sha256": child["output_sha256"],
                })
                rows.append(row)

            excluded = [{"id": case_id, "eligible": False, "executed": False}
                        for case_id in EXPECTED_EXCLUDED_IDS]
            counts = {
                "required": len(rows),
                "eligible": sum(row["eligible"] for row in rows),
                "executed": sum(row["executed"] for row in rows),
                "passed": sum(row["outcome"] == "pass" for row in rows),
                "excluded": len(excluded),
            }
            report = {
                "schema_version": 1, "project_revision": resolved,
                "source_revision": MOONEYE_COMMIT, "manifest_sha256": manifest_sha,
                "core": {"revision": resolved, "source_sha256": core_sha},
                "build": {"target": "test_ppu_corpus", "language": "C17",
                          "configuration_sha256": config_sha,
                          "runner_sha256": runner_sha, "runner_size_bytes": runner_size},
                "cases": rows, "excluded": excluded, "counts": counts,
            }
            atomic_bounded_json(report_path, report)
            good = counts == {"required": 4, "eligible": 4, "executed": 4, "passed": 4, "excluded": 5}
            print(f"PPU runner ledger: {counts['passed']}/4 passed; {counts['executed']}/4 entered execution; 5 excluded; report={report_path}")
            return 0 if good else 1
        except (Reject, OSError, subprocess.SubprocessError) as error:
            fallback_cases = []
            for index, expected in enumerate(INVENTORY):
                base = {"id": expected[0], "oracle_class": expected[3],
                        "rom_sha256": None, "core_revision": resolved}
                fallback_cases.append(empty_execution_row(
                    base, manifest_sha, core_sha, config_sha, runner_sha, runner_size,
                    "invalid", str(error)[:MAX_REASON_CHARS], eligible=False))
            excluded = [{"id": case_id, "eligible": False, "executed": False}
                        for case_id in EXPECTED_EXCLUDED_IDS]
            report = {
                "schema_version": 1, "project_revision": resolved,
                "source_revision": MOONEYE_COMMIT, "manifest_sha256": manifest_sha,
                "core": {"revision": resolved, "source_sha256": core_sha},
                "build": {"target": "test_ppu_corpus", "language": "C17",
                          "configuration_sha256": config_sha,
                          "runner_sha256": runner_sha, "runner_size_bytes": runner_size},
                "cases": fallback_cases, "excluded": excluded,
                "counts": {"required": 4, "eligible": 0, "executed": 0, "passed": 0, "excluded": 5},
            }
            atomic_bounded_json(report_path, report)
            print(f"PPU runner ledger rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
            return 1


def atomic_bounded_json(path: pathlib.Path, value: dict[str, Any]) -> None:
    encoded = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode("utf-8")
    if len(encoded) > MAX_LEDGER_BYTES:
        raise Reject("runner ledger exceeds the 256 KiB cap")
    atomic_json_bytes(path, encoded)


def atomic_json_bytes(path: pathlib.Path, encoded: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.is_symlink():
        raise Reject("report destination may not be a symlink")
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile("wb", dir=path.parent, prefix=f".{path.name}.", delete=False) as stream:
            temporary_path = pathlib.Path(stream.name)
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def check_report(root: pathlib.Path, rev: str, report_path: pathlib.Path) -> int:
    try:
        resolved = revision(root, rev)
        raw = candidate_file_bytes(report_path.parent.resolve(strict=True), report_path.name, MAX_LEDGER_BYTES)
        try:
            report = json.loads(raw.decode("utf-8", errors="strict"),
                                object_pairs_hook=unique_pairs, parse_constant=reject_constant)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError, Reject) as error:
            raise Reject(f"invalid runner ledger: {str(error)[:160]}") from None
        report = keys(report, REPORT_KEYS, "runner ledger")
        if type(report["schema_version"]) is not int or report["schema_version"] != 1:
            raise Reject("unsupported runner ledger schema")
        if report["project_revision"] != resolved or report["source_revision"] != MOONEYE_COMMIT:
            raise Reject("runner ledger revision identity does not match the requested immutable revision")
        manifest, audited, manifest_raw = admission_snapshot(root, resolved)
        manifest_sha = sha256_bytes(manifest_raw)
        core_sha = committed_digest(root, resolved, CORE_INPUTS)
        config_sha = committed_digest(root, resolved, BUILD_INPUTS)
        if report["manifest_sha256"] != manifest_sha:
            raise Reject("runner ledger manifest digest does not match the immutable manifest")
        core = keys(report["core"], CORE_KEYS, "runner ledger core")
        if core != {"revision": resolved, "source_sha256": core_sha}:
            raise Reject("runner ledger core identity does not match committed core sources")
        build = keys(report["build"], BUILD_KEYS, "runner ledger build")
        if (build["target"], build["language"], build["configuration_sha256"]) != (
                "test_ppu_corpus", "C17", config_sha):
            raise Reject("runner ledger build identity does not match committed build inputs")
        if (build["runner_sha256"] is None and type(build["runner_size_bytes"]) is int and
                build["runner_size_bytes"] == 0):
            runner_sha = None
            runner_size = 0
        else:
            runner_sha = digest(build["runner_sha256"], "runner SHA-256")
            runner_size = positive_int(build["runner_size_bytes"], "runner size", MAX_RUNNER_BYTES)
        rows = report["cases"]
        if not isinstance(rows, list) or len(rows) != 4:
            raise Reject("runner ledger must retain exactly four active rows")
        if [row.get("id") if isinstance(row, dict) else None for row in rows] != list(EXPECTED_IDS):
            raise Reject("runner ledger active IDs/order differ from the trusted four-case set")
        expected_rows = {case["id"]: case for case in audited}
        for index, row_value in enumerate(rows):
            row = keys(row_value, REPORT_CASE_KEYS, f"runner row {EXPECTED_IDS[index]}")
            case_id = EXPECTED_IDS[index]
            source_case = expected_rows[case_id]
            manifest_case = manifest["inventory"][index]
            payload = manifest_case["qualification"]["payload"]
            if (row["id"], row["case_id"], row["family"], row["source_revision"],
                row["expected_model"], row["oracle_class"], row["manifest_sha256"],
                row["core_revision"], row["core_source_sha256"], row["build_configuration_sha256"],
                row["runner_sha256"], row["runner_size_bytes"]) != (
                case_id, case_id, "mooneye", MOONEYE_COMMIT, "DMG-CPU-B", source_case["oracle_class"],
                manifest_sha, resolved, core_sha, config_sha, runner_sha, runner_size):
                raise Reject(f"{case_id}: runner ledger identity fields differ from the immutable inputs")
            expected_eligible = bool(source_case.get("source_qualified") and
                                     source_case.get("payload_admitted") and source_case.get("eligible") and
                                     payload.get("rom_size_bytes") == 32768)
            if type(row["eligible"]) is not bool or row["eligible"] != expected_eligible:
                raise Reject(f"{case_id}: runner eligibility does not match immutable admission")
            if row["rom_sha256"] != payload.get("rom_sha256"):
                raise Reject(f"{case_id}: runner ledger ROM digest differs from immutable manifest")
            if type(row["executed"]) is not bool or row["executed"] and not row["eligible"]:
                raise Reject(f"{case_id}: runner execution flag is inconsistent with admission")
            outcome = row["outcome"]
            if outcome not in ("pass", "fail", "invalid", "wrong_model", "missing", "timeout"):
                raise Reject(f"{case_id}: unsupported runner outcome")
            if runner_sha is None and (row["executed"] or outcome == "pass"):
                raise Reject(f"{case_id}: a missing runner identity cannot support execution results")
            text(row["reason"], f"{case_id}.reason", limit=MAX_REASON_CHARS)
            consumed = row["consumed_half_dots"]
            if type(consumed) is not int or consumed < 0 or consumed > SOURCE_BUDGETS[case_id]:
                raise Reject(f"{case_id}: consumed work exceeds its fixed half-dot cap")
            if row["budget_half_dots"] != SOURCE_BUDGETS[case_id] or row["budget_wall_seconds"] != SOURCE_WALL_SECONDS:
                raise Reject(f"{case_id}: runner budget differs from the fixed policy")
            registers = row["registers"]
            if registers is not None and (not isinstance(registers, list) or len(registers) != 6 or
                                          any(type(value) is not int or value < 0 or value > 255 for value in registers)):
                raise Reject(f"{case_id}: runner register signature is malformed")
            if outcome == "pass" and (not row["executed"] or registers != PASS_SIGNATURE):
                raise Reject(f"{case_id}: pass requires core execution and the exact six-register signature")
            if outcome == "fail" and registers == PASS_SIGNATURE:
                raise Reject(f"{case_id}: fail cannot carry the exact pass signature")
            if outcome in ("wrong_model", "missing") and row["executed"]:
                raise Reject(f"{case_id}: pre-execution validation outcome cannot claim core execution")
            if outcome == "pass" and consumed == 0:
                raise Reject(f"{case_id}: pass cannot consume zero half-dots")
            if outcome != "pass" and row["executed"] is False and consumed != 0:
                raise Reject(f"{case_id}: pre-execution failure cannot consume core work")
            bounded_nonnegative_int(row["child_output_bytes"], f"{case_id}.child_output_bytes", MAX_RAW_CHILD_BYTES)
            digest(row["child_output_sha256"], f"{case_id}.child_output_sha256")

        excluded = report["excluded"]
        if not isinstance(excluded, list) or len(excluded) != 5:
            raise Reject("runner ledger must preserve exactly five excluded identities")
        if [row.get("id") if isinstance(row, dict) else None for row in excluded] != list(EXPECTED_EXCLUDED_IDS):
            raise Reject("runner ledger excluded IDs/order differ from the trusted five-case set")
        for row, case_id in zip(excluded, EXPECTED_EXCLUDED_IDS):
            item = keys(row, REPORT_EXCLUDED_KEYS, f"excluded ledger row {case_id}")
            if item != {"id": case_id, "eligible": False, "executed": False}:
                raise Reject(f"{case_id}: excluded row was promoted or executed")
        counts = keys(report["counts"], COUNT_KEYS, "runner ledger counts")
        derived = {"required": 4, "eligible": sum(row["eligible"] for row in rows),
                   "executed": sum(row["executed"] for row in rows),
                   "passed": sum(row["outcome"] == "pass" for row in rows), "excluded": 5}
        if counts != derived:
            raise Reject("runner ledger totals are not derived from its four rows")
        print(f"PPU runner ledger valid: {derived['passed']}/4 passed; {derived['executed']}/4 executed; 5 excluded")
        return 0 if derived == {"required": 4, "eligible": 4, "executed": 4, "passed": 4, "excluded": 5} else 1
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU runner ledger rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


EVIDENCE_RECORD_KEYS = {
    "schema_version", "implementation_revision", "raw_run_exit_status", "raw_run_stdout",
    "raw_run_stderr", "check_report_exit_status", "check_report_stdout", "check_report_stderr",
    "baseline_size_bytes", "baseline_sha256", "counts", "case_results", "result_claim",
}
EVIDENCE_CASE_KEYS = {"id", "outcome", "consumed_half_dots", "reason"}


def evidence_record(markdown_raw: bytes) -> tuple[dict[str, Any], str]:
    if len(markdown_raw) > MAX_EVIDENCE_BYTES:
        raise Reject("Phase 25 evidence Markdown exceeds its size bound")
    try:
        markdown = markdown_raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("Phase 25 evidence Markdown is not UTF-8") from None
    match = re.search(
        r"(?ms)^## Machine-checkable evidence record\s*\n```json\n(.*?)\n```\s*$", markdown
    )
    if match is None:
        raise Reject("Phase 25 evidence lacks one final machine-checkable JSON record")
    record = keys(strict_json(match.group(1).encode("utf-8"), "Phase 25 evidence record"),
                  EVIDENCE_RECORD_KEYS, "Phase 25 evidence record")
    return record, markdown


def markdown_fence_after(markdown: str, heading: str) -> str:
    position = markdown.find(heading)
    if position < 0:
        raise Reject(f"Phase 25 evidence is missing section: {heading}")
    match = re.search(r"```(?:text)?\n(.*?)\n```", markdown[position + len(heading):], re.DOTALL)
    if match is None:
        raise Reject(f"Phase 25 evidence has no captured output after: {heading}")
    return match.group(1) + "\n"


def validate_evidence_payload(root: pathlib.Path, candidate_rev: str, baseline_raw: bytes,
                              evidence_raw: bytes, docs_raw: bytes, sources_raw: bytes) -> dict[str, Any]:
    """Validate baseline identities, both actual process results, and their rendered claims."""
    revision(root, candidate_rev)
    if len(baseline_raw) > MAX_LEDGER_BYTES:
        raise Reject("preserved Phase 25 baseline exceeds its size bound")
    report = strict_json(baseline_raw, "preserved Phase 25 baseline")
    record, markdown = evidence_record(evidence_raw)
    if type(record["schema_version"]) is not int or record["schema_version"] != 1:
        raise Reject("unsupported Phase 25 evidence record schema")
    source_rev = text(record["implementation_revision"], "implementation revision", limit=40)
    resolved_source = revision(root, source_rev)
    if source_rev != resolved_source:
        raise Reject("Phase 25 evidence implementation revision is not canonical")
    if record["baseline_size_bytes"] != len(baseline_raw) or record["baseline_sha256"] != sha256_bytes(baseline_raw):
        raise Reject("Phase 25 evidence baseline byte identity differs from the preserved ledger")

    report = keys(report, REPORT_KEYS, "preserved Phase 25 baseline")
    rows = report["cases"]
    if not isinstance(rows, list) or len(rows) != len(EXPECTED_IDS):
        raise Reject("Phase 25 baseline does not contain the fixed four active cases")
    if [row.get("id") if isinstance(row, dict) else None for row in rows] != list(EXPECTED_IDS):
        raise Reject("Phase 25 baseline identities or ordering differ from the fixed set")
    if any(row.get("eligible") is not True or row.get("executed") is not True for row in rows):
        raise Reject("Phase 25 baseline does not show all four cases eligible and executed")
    outcomes = [row.get("outcome") for row in rows]
    if any(outcome not in ("pass", "fail", "timeout") for outcome in outcomes):
        raise Reject("Phase 25 baseline contains an incomplete or invalid renderer outcome")
    derived_counts = {
        "required": 4, "eligible": 4, "executed": 4,
        "passed": sum(outcome == "pass" for outcome in outcomes), "excluded": 5,
    }
    report_counts = keys(report["counts"], COUNT_KEYS, "Phase 25 baseline counts")
    if any(type(report_counts[name]) is not int for name in COUNT_KEYS) or report_counts != derived_counts:
        raise Reject("Phase 25 baseline counts do not describe four complete executions")
    core = keys(report["core"], CORE_KEYS, "Phase 25 baseline core")
    if report["project_revision"] != source_rev or core["revision"] != source_rev:
        raise Reject("Phase 25 baseline source/core revision differs from the recorded implementation")

    case_results = record["case_results"]
    if not isinstance(case_results, list) or len(case_results) != len(rows):
        raise Reject("Phase 25 evidence case rows do not match the baseline")
    expected_case_results = []
    for index, row in enumerate(rows):
        expected = {
            "id": EXPECTED_IDS[index], "outcome": row["outcome"],
            "consumed_half_dots": row["consumed_half_dots"], "reason": row["reason"],
        }
        if keys(case_results[index], EVIDENCE_CASE_KEYS, f"evidence case {EXPECTED_IDS[index]}") != expected:
            raise Reject(f"Phase 25 evidence case result differs from its raw baseline: {EXPECTED_IDS[index]}")
        expected_case_results.append(expected)
    evidence_counts = keys(record["counts"], COUNT_KEYS, "Phase 25 evidence counts")
    if any(type(evidence_counts[name]) is not int for name in COUNT_KEYS) or evidence_counts != derived_counts:
        raise Reject("Phase 25 evidence counts differ from the raw baseline")
    if type(record["baseline_size_bytes"]) is not int:
        raise Reject("Phase 25 evidence baseline byte count must be an integer")

    passed = derived_counts["passed"]
    expected_run_status = 0 if passed == 4 else 1
    expected_check_status = 0 if passed == 4 else 1
    expected_run_stdout = (
        f"PPU runner ledger: {passed}/4 passed; 4/4 entered execution; 5 excluded; "
        "report=build/ppu/ledger.json\n"
    )
    expected_check_stdout = f"PPU runner ledger valid: {passed}/4 passed; 4/4 executed; 5 excluded\n"
    if (type(record["raw_run_exit_status"]) is not int or
            record["raw_run_exit_status"] != expected_run_status or
            record["raw_run_stdout"] != expected_run_stdout or
            type(record["check_report_exit_status"]) is not int or
            record["check_report_exit_status"] != expected_check_status or
            record["check_report_stdout"] != expected_check_stdout or
            record["raw_run_stderr"] != "" or record["check_report_stderr"] != ""):
        raise Reject("recorded run/report process statuses or diagnostics contradict the raw counts")
    expected_claim = "complete_all_pass_observation" if passed == 4 else "complete_nonpass_observation"
    if record["result_claim"] != expected_claim:
        raise Reject("Phase 25 evidence claim does not match the recorded outcomes")

    if f"**Actual process exit status:** `{expected_run_status}`" not in markdown:
        raise Reject("human-readable evidence changed the actual corpus exit status")
    if markdown_fence_after(markdown, "**Captured command output:**") != expected_run_stdout:
        raise Reject("human-readable evidence output differs from the captured corpus stdout")
    status_phrase = f"**Actual --check-report process exit status:** `{expected_check_status}`"
    if status_phrase not in markdown:
        raise Reject("human-readable evidence changed the actual report-check exit status")
    if markdown_fence_after(markdown, "**Captured --check-report output:**") != expected_check_stdout:
        raise Reject("human-readable evidence output differs from the captured report-check stdout")
    if (f"{len(baseline_raw):,} bytes" not in markdown or
            sha256_bytes(baseline_raw) not in markdown):
        raise Reject("human-readable evidence does not bind the preserved baseline bytes")
    if expected_claim == "complete_nonpass_observation":
        if ("complete non-pass software observation" not in markdown or
                "two timeouts and two assertion failures, with zero passes." not in markdown or
                "Gate outcome" in markdown or
                re.search(r"\b(?:all four|4/4) cases? (?:passed|pass)\b", markdown.lower())):
            raise Reject("non-pass baseline is misrepresented or described as a blocked phase gate")
    for case in expected_case_results:
        matching = []
        for line in markdown.splitlines():
            if f"`{case['id']}`" in line:
                cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
                if len(cells) >= 4:
                    matching.append(cells)
        if (len(matching) != 1 or matching[0][1] != case["outcome"] or
                matching[0][2].replace(",", "") != str(case["consumed_half_dots"]) or
                matching[0][3] != case["reason"]):
            raise Reject(f"human-readable evidence table differs from the baseline row: {case['id']}")

    try:
        docs = docs_raw.decode("utf-8", errors="strict")
        sources = sources_raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("PPU corpus documentation is not UTF-8") from None
    required_doc_claims = (
        "four pinned Mooneye DMG PPU timing ROMs", "five historical Mealybug candidates remain excluded",
        "two cases timed out before a result marker and two reported their source assertion-failure signature",
        "none passed", "physical Game Boy measurement", "--compare", "--check-admission", "--check-report",
    )
    docs_lower = docs.lower()
    if any(claim.lower() not in docs_lower for claim in required_doc_claims):
        raise Reject("PPU corpus documentation omits an evidence class, reproduction command, or limitation")
    if (sources.count("Payload qualified; bounded run timed out") != 2 or
            sources.count("Payload qualified; bounded run failed assertions") != 2 or
            "bounded runner executed each once" not in sources):
        raise Reject("SOURCES.md does not reconcile admitted payloads with the observed bounded outcomes")

    with tempfile.TemporaryDirectory(prefix="gabbaboy-gb25-evidence-report-") as temporary:
        report_path = pathlib.Path(temporary) / "baseline.json"
        report_path.write_bytes(baseline_raw)
        captured_out, captured_err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(captured_out), contextlib.redirect_stderr(captured_err):
            report_status = check_report(root, source_rev, report_path)
        if (report_status, captured_out.getvalue(), captured_err.getvalue()) != (
                expected_check_status, expected_check_stdout, ""):
            raise Reject("independent immutable report validation disagrees with the recorded status")
    return {"counts": derived_counts, "result_claim": expected_claim,
            "implementation_revision": source_rev, "case_results": expected_case_results}


def check_evidence(root: pathlib.Path, rev: str) -> int:
    try:
        resolved = revision(root, rev)
        baseline = bounded_phase_git_blob(root, resolved, PHASE25_SLUG, "25-BASELINE.json", MAX_LEDGER_BYTES)
        evidence = bounded_phase_git_blob(root, resolved, PHASE25_SLUG, "25-EVIDENCE.md", MAX_EVIDENCE_BYTES)
        docs = bounded_git_blob(root, resolved, PPU_CORPUS_DOC_PATH, MAX_EVIDENCE_BYTES)
        sources = bounded_git_blob(root, resolved, SOURCES_PATH, MAX_SOURCES_BYTES)
        result = validate_evidence_payload(root, resolved, baseline, evidence, docs, sources)
        counts = result["counts"]
        print(f"PASS: committed PPU evidence is truthful and source-bound; {counts['eligible']}/4 eligible, "
              f"{counts['executed']}/4 executed, {counts['passed']}/4 passed; raw outcome remains {result['result_claim']}")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU evidence rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


PHASE26_SLUG = "GB-26-fetch-latched-dmg-pixels"
PHASE26_EVIDENCE_REF = f"phase:{PHASE26_SLUG}/26-EVIDENCE.md"
PHASE26_SUMMARY_REFS = tuple(f"phase:{PHASE26_SLUG}/26-{number:02d}-SUMMARY.md"
                             for number in range(1, 7))
PHASE26_CONTINUATION_SOURCE_REVISION = "459c953c05a64096735bc727d8fb3609cd18fa80"
PHASE26_D298_BASE_REVISION = "cd722b8e9b8fccdef1e4e196f0ceef12b020abbd"
PHASE26_D298_EVIDENCE_REVISION = "2824491d470426bffee3ed2c78cdc6c9425d6711"
PHASE26_D298_REPORT_REVISION = "12a4a295b4ff4aedb96d2a88a07259949cca1e50"
PHASE26_D298_REPORT_IMPLEMENTATION_REVISION = "5ee9f89632cb3b4f077fb9df988744b66b4277f7"
PHASE26_D298_OLD_GOLDEN_SHA256 = "97a54a14637052d63876cb36737adac57b0d7756d63931f1ab662faeaca34979"
PHASE26_D298_NEW_GOLDEN_SHA256 = "0b6f1c84efd51ab4fb6f830b67c28bab5af9390b9a26a89071879877ab945f54"
PHASE26_GOLDEN_FIXTURE_IDS = (
    "dmg-rom-only", "cgb-compat-mbc3-rtc-audio", "cgb-native-mbc5-hdma-audio",
)
PHASE26_RECORD_KEYS = {
    "schema_version", "implementation_revision", "source_sha256", "source_files",
    "compatibility", "continuation_source_revision",
    "summary_revisions", "families", "model_label", "pixel_samples", "boundary_samples",
    "fetch_samples", "startup_samples", "mooneye_outcomes", "excluded_images", "claim_scope",
}
PHASE26_MODEL_LABEL = (
    "DMG-CPU-B software profile; public DMG-CPU-B netlist guidance; not measured hardware."
)
PHASE26_CLAIM_SCOPE = "software-only"
PHASE26_BOUND_SOURCE_FILES = (
    "docs/state-format.md",
    "src/core/gabbaboy.c",
    "tests/test_ppu.c",
    "tests/test_state_fork.c",
    "tests/data/state-forks.json",
    "tests/scripts/verify-state-forks.py",
    "tests/scripts/verify-state-pins.py",
    "tests/scripts/verify-ppu-fixtures.py",
    "tests/data/state-compatibility.json",
    "tests/baseline/state-goldens-v1.json",
    "tests/CMakeLists.txt",
    "tests/expected-tests.txt",
)
PHASE26_REQUIRED_FAMILIES = {
    "sampling_startup": ["ppu_fetch_startup", "ppu_fetch_partition", "ppu_timing_fetch",
                         "ppu_timing_partition"],
    "pixels_stage_time": ["ppu_fetch_map", "ppu_fetch_planes", "ppu_fetch_registers",
                           "ppu_fetch_palette", "ppu_fetch_controls", "ppu_fetch_mutant_controls",
                           "frame_composition_bg", "frame_composition_window",
                           "ppu_owned_pixel_controls", "ppu_owned_boundary_controls"],
    "fifo_lifecycle_isolation": ["ppu_fetch_fifo", "ppu_fetch_lifecycle", "ppu_fetch_isolation",
                                 "ppu_fetch_controls", "ppu_fetch_mutant_controls"],
    "public_state_continuation": ["state_fetch_forks", "state_fetch_omission_controls",
                                  "state_fork_inventory_controls"],
    "state_compatibility": ["state_identity", "state_fetch_tracer", "state_semantic_bounds",
                            "state_canonical", "state_format_contract", "state_field_census",
                            "state_field_census_controls", "state_codec_mutant_controls",
                            "state_reachable_saveable_dmg", "state_reachable_saveable_cgb",
                            "state_pin_planning", "state_portable_pins", "state_pin_controls"],
    "evidence_controls": ["ppu_fetch_evidence_controls"],
}
PHASE26_MODEL_AND_LIMIT_MARKERS = (
    "No external Mooneye ROM was rerun for this evidence report.",
    "No physical Game Boy measurement is claimed.",
    "PPU-03 remains pending until the Phase 26 gates complete.",
    "The idempotency assumption remains unresolved.",
    "The concurrency assumption remains unresolved.",
    "Detailed window restart and object stalls remain outside Phase 26.",
)
PHASE26_PLANNING_COMPONENT = "." + "planning"
PHASE26_PHASES_COMPONENT = "ph" + "ases"
PHASE26_EVIDENCE_FILE_LIMIT = MAX_EVIDENCE_BYTES


def phase26_relative_path(reference: str) -> str:
    allowed = {PHASE26_EVIDENCE_REF, *PHASE26_SUMMARY_REFS}
    if reference not in allowed or not reference.startswith("phase:"):
        raise Reject("Phase 26 evidence uses an unsupported logical phase reference")
    slug, filename = reference[len("phase:"):].split("/", 1)
    if slug != PHASE26_SLUG or pathlib.PurePosixPath(filename).name != filename:
        raise Reject("Phase 26 logical reference is malformed")
    return f"{PHASE26_PLANNING_COMPONENT}/{PHASE26_PHASES_COMPONENT}/{slug}/{filename}"


def resolve_phase26_reference(root: pathlib.Path, rev: str, reference: str,
                               limit: int = MAX_EVIDENCE_BYTES) -> tuple[str, bytes]:
    path = phase26_relative_path(reference)
    listing = subprocess.run(["git", "ls-tree", "-r", "-z", rev], cwd=root,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             timeout=GIT_TIMEOUT_SECONDS, check=False)
    if listing.returncode != 0 or len(listing.stdout) > MAX_BOUNDARY_TREE_BYTES:
        raise Reject("cannot bound the committed Phase 26 evidence tree")
    parts = path.split("/")
    candidates = []
    for entry in listing.stdout.split(b"\x00"):
        if not entry:
            continue
        try:
            _metadata, found_path = entry.split(b"\t", 1)
            candidate = found_path.decode("utf-8", errors="strict")
        except (ValueError, UnicodeDecodeError):
            raise Reject("invalid committed Phase 26 tree entry") from None
        candidate_parts = candidate.split("/")
        if (len(candidate_parts) == 4 and candidate_parts[:3] == parts[:3] and
                candidate_parts[3] == parts[3]):
            candidates.append(candidate)
    if candidates != [path]:
        raise Reject("logical Phase 26 evidence reference is absent or ambiguous")
    return path, bounded_git_blob(root, rev, path, limit)


def phase26_is_ancestor(root: pathlib.Path, ancestor: str, descendant: str) -> bool:
    result = subprocess.run(["git", "merge-base", "--is-ancestor", ancestor, descendant], cwd=root,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            timeout=GIT_TIMEOUT_SECONDS, check=False)
    return result.returncode == 0


def phase26_source_identity(root: pathlib.Path, rev: str) -> tuple[str, dict[str, str]]:
    digests = {}
    for path in PHASE26_BOUND_SOURCE_FILES:
        raw = bounded_git_blob(root, rev, path, MAX_CLOSURE_FILE_BYTES)
        digests[path] = sha256_bytes(raw)
    canonical = json.dumps(digests, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return sha256_bytes(canonical), digests


def phase26_compatibility_facts(root: pathlib.Path, rev: str) -> dict[str, Any]:
    compatibility = keys(
        strict_json(bounded_git_blob(root, rev, "tests/data/state-compatibility.json", MAX_CLOSURE_FILE_BYTES),
                    "Phase 26 state compatibility"),
        {"schema", "dispositions"}, "Phase 26 state compatibility")
    if compatibility["schema"] != "state-compatibility-v1" or not isinstance(compatibility["dispositions"], list):
        raise Reject("Phase 26 state compatibility document has an unsupported schema")
    rows = [row for row in compatibility["dispositions"]
            if isinstance(row, dict) and row.get("id") == "dmg-fetch-latches-format-break"]
    if len(rows) != 1:
        raise Reject("Phase 26 evidence requires exactly one D-298 fetch-latch disposition")
    row = rows[0]
    before = {
        "format_version": 1, "behavior_version": 1,
        "release": {"major": 0, "minor": 4, "patch": 0},
    }
    after = {
        "format_version": 2, "behavior_version": 2,
        "release": {"major": 0, "minor": 4, "patch": 0},
    }
    evidence = row.get("evidence")
    required_effect = "version-1 native states are rejected before applying their serialized body"
    if (row.get("accepted") is not True or row.get("approved_by") != "phase-owner" or
            row.get("kind") != "format-change" or row.get("base_revision") != PHASE26_D298_BASE_REVISION or
            row.get("decision") != "D-298 advances both state compatibility tokens from 1/1 to 2/2 before fetched PPU state is serialized." or
            row.get("old_golden_sha256") != PHASE26_D298_OLD_GOLDEN_SHA256 or
            row.get("new_golden_sha256") != PHASE26_D298_NEW_GOLDEN_SHA256 or
            row.get("tokens_before") != before or row.get("tokens_after") != after or
            not isinstance(evidence, dict) or
            evidence.get("revision") != PHASE26_D298_EVIDENCE_REVISION or
            evidence.get("summary_path") != PHASE26_SUMMARY_REFS[-1] or
            required_effect not in row.get("affected_semantics", []) or
            "battery persistence remains unchanged" not in row.get("rationale", "")):
        raise Reject("Phase 26 D-298 base, coupled token pair, pins, or continuation claim changed")
    golden_raw = bounded_git_blob(root, rev, "tests/baseline/state-goldens-v1.json", MAX_CLOSURE_FILE_BYTES)
    golden = keys(strict_json(golden_raw, "Phase 26 current state goldens"),
                  {"schema", "release", "format_version", "behavior_version", "fixtures"},
                  "Phase 26 current state goldens")
    fixture_ids = [fixture.get("id") if isinstance(fixture, dict) else None for fixture in golden["fixtures"]]
    if (golden["schema"] != "state-goldens-v1" or golden["format_version"] != 2 or
            golden["behavior_version"] != 2 or golden["release"] != after["release"] or
            fixture_ids != list(PHASE26_GOLDEN_FIXTURE_IDS)):
        raise Reject("Phase 26 current golden pins do not retain the exact 2/2 three-fixture identity")
    _summary_path, summary_raw = resolve_phase26_reference(root, rev, evidence["summary_path"], MAX_EVIDENCE_BYTES)
    try:
        summary = summary_raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("D-298 continuation summary is not UTF-8") from None
    source_match = re.search(r"(?m)^plan_head_after:\s*[\"']?([0-9a-f]{40})[\"']?\s*$", summary)
    if (not source_match or source_match.group(1) != PHASE26_CONTINUATION_SOURCE_REVISION or
            "nine positive baselines, nine named omissions" not in summary or
            "207 descriptors" not in summary):
        raise Reject("D-298 evidence does not resolve to the exact nine-latch continuation result")
    return {
        "decision": "D-298",
        "base_revision": PHASE26_D298_BASE_REVISION,
        "tokens_before": before,
        "tokens_after": after,
        "old_golden_sha256": PHASE26_D298_OLD_GOLDEN_SHA256,
        "new_golden_sha256": PHASE26_D298_NEW_GOLDEN_SHA256,
        "current_golden_document_sha256": sha256_bytes(golden_raw),
        "golden_fixture_ids": fixture_ids,
        "continuation_source_revision": PHASE26_CONTINUATION_SOURCE_REVISION,
        "continuation_evidence_revision": PHASE26_D298_EVIDENCE_REVISION,
        "continuation_summary_ref": evidence["summary_path"],
        "prior_native_states_rejected_before_apply": True,
        "battery_persistence_unchanged": True,
    }


def phase26_summary_text(root: pathlib.Path, rev: str, reference: str) -> tuple[str, bytes]:
    path, raw = resolve_phase26_reference(root, rev, reference, MAX_EVIDENCE_BYTES)
    try:
        return path, raw.decode("utf-8", errors="strict").removesuffix("\n")
    except UnicodeDecodeError:
        raise Reject("Phase 26 summary is not UTF-8") from None


def phase26_render_source_table(summary_revisions: list[dict[str, str]]) -> str:
    lines = ["| Logical plan summary | Source revision | Summary SHA-256 |",
             "|---|---|---|"]
    for item in summary_revisions:
        lines.append(f"| `{item['ref']}` | `{item['revision']}` | `{item['sha256']}` |")
    return "\n".join(lines)


def phase26_render_source_files_table(source_files: dict[str, str]) -> str:
    tick = chr(96)
    lines = ["| Bound implementation file | SHA-256 |", "|---|---|"]
    lines.extend(f"| {tick}{path}{tick} | {tick}{source_files[path]}{tick} |" for path in sorted(source_files))
    return "\n".join(lines)


def phase26_render_compatibility(compatibility: dict[str, Any]) -> str:
    tick = chr(96)
    before = compatibility["tokens_before"]
    after = compatibility["tokens_after"]
    return (
        f"The D-298 disposition uses exact base {tick}{compatibility['base_revision']}{tick} and changes both "
        f"native-state tokens together from format/behavior {before['format_version']}/{before['behavior_version']} "
        f"to {after['format_version']}/{after['behavior_version']}. The old and new canonical pin digests are "
        f"{tick}{compatibility['old_golden_sha256']}{tick} and {tick}{compatibility['new_golden_sha256']}{tick}. "
        f"The current three-fixture golden document SHA-256 is "
        f"{tick}{compatibility['current_golden_document_sha256']}{tick}. Version-1 native states are rejected "
        f"before applying their body; battery persistence is unchanged. Continuation summary "
        f"{tick}{compatibility['continuation_summary_ref']}{tick} resolves through evidence revision "
        f"{tick}{compatibility['continuation_evidence_revision']}{tick} to implementation revision "
        f"{tick}{compatibility['continuation_source_revision']}{tick}; Plan 26-06 records 207 descriptors, "
        "nine clean public continuations, and nine target-only omission controls."
    )


def phase26_render_family_table(families: dict[str, list[str]]) -> str:
    lines = ["| Evidence family | Registered controls |", "|---|---|"]
    for family in PHASE26_REQUIRED_FAMILIES:
        controls = families[family]
        lines.append(f"| `{family}` | {', '.join(f'`{name}`' for name in controls)} |")
    return "\n".join(lines)


def phase26_render_sample_table() -> str:
    lines = ["| Family | Control | Sample | Expected |", "|---|---|---|---|"]
    for fine in range(8):
        sample = STARTUP_EXPECTATIONS[f"fine-{fine}"]
        expected = (f"{sample['first_output_half_dots']} half-dots; source column {sample['source_column']}; "
                    f"pixel shade {sample['first_pixel']}")
        lines.append(f"| startup | `fine-{fine}` | first output | {expected} |")
    for control in ("bg_scx_fine_wrap_tile_planes", "window_wx0_wy1_internal_line"):
        for x, y, shade in OWNED_PIXEL_EXPECTATIONS[control]:
            lines.append(f"| pixel | `{control}` | ({x},{y}) | shade {shade} |")
    for control in ("mode-transitions", "stat-mode-interrupts"):
        for event, half_dots, access, value in OWNED_BOUNDARY_EXPECTATIONS[control]:
            lines.append(f"| timing | `{control}` | {event} | {half_dots} half-dots; access {access}; value 0x{value:02X} |")
    return "\n".join(lines)


def phase26_render_corpus_table(outcomes: list[dict[str, Any]]) -> str:
    lines = ["| Historical Mooneye case | Outcome | Consumed half-dots | Recorded result |",
             "|---|---|---:|---|"]
    for row in outcomes:
        lines.append(f"| `{row['id']}` | {row['outcome']} | {row['consumed_half_dots']} | {row['reason']} |")
    return "\n".join(lines)


def phase26_render_exclusion_table(exclusions: list[str]) -> str:
    lines = ["| Historical image case | Disposition |", "|---|---|"]
    lines.extend(f"| `{case_id}` | excluded; not executed |" for case_id in exclusions)
    return "\n".join(lines)


def phase26_render_evidence_markdown(record: dict[str, Any]) -> str:
    summaries = record["summary_revisions"]
    return (
        "# Phase 26 Software Evidence\n\n"
        "This report records the committed software controls and preserves the prior corpus outcomes.\n\n"
        f"**Implementation revision:** `{record['implementation_revision']}`\n\n"
        f"**Source SHA-256:** `{record['source_sha256']}`\n\n"
        "## Completed plan source revisions\n\n"
        + phase26_render_source_table(summaries) + "\n\n"
        "## Bound implementation source files\n\n"
        + phase26_render_source_files_table(record["source_files"]) + "\n\n"
        "## Native-state compatibility and pins\n\n"
        + phase26_render_compatibility(record["compatibility"]) + "\n\n"
        "## Focused evidence families\n\n"
        + phase26_render_family_table(record["families"]) + "\n\n"
        "## Sampling, startup, pixels, and timing\n\n"
        + phase26_render_sample_table() + "\n\n"
        "## Historical Mooneye timing outcomes\n\n"
        + phase26_render_corpus_table(record["mooneye_outcomes"]) + "\n\n"
        "## Historical image exclusions\n\n"
        + phase26_render_exclusion_table(record["excluded_images"]) + "\n\n"
        "## Model and limitations\n\n"
        + record["model_label"] + "\n\n"
        + "This is software-contract evidence only. "
        + "No external Mooneye ROM was rerun for this evidence report. "
        + "No physical Game Boy measurement is claimed. "
        + "PPU-03 remains pending until the Phase 26 gates complete. "
        + "The idempotency assumption remains unresolved. "
        + "The concurrency assumption remains unresolved. "
        + "Detailed window restart and object stalls remain outside Phase 26.\n\n"
        "## Machine-checkable Phase 26 evidence record\n\n"
        "```json\n" + json.dumps(record, indent=2, sort_keys=True) + "\n```\n"
    )


def phase26_evidence_record(markdown_raw: bytes) -> tuple[dict[str, Any], str]:
    if len(markdown_raw) > PHASE26_EVIDENCE_FILE_LIMIT:
        raise Reject("Phase 26 evidence Markdown exceeds its size bound")
    try:
        markdown = markdown_raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("Phase 26 evidence Markdown is not UTF-8") from None
    match = re.search(
        r"(?ms)^## Machine-checkable Phase 26 evidence record\s*\n```json\n(.*?)\n```\s*\Z",
        markdown,
    )
    if match is None:
        raise Reject("Phase 26 evidence lacks one final machine-checkable JSON record")
    record = keys(strict_json(match.group(1).encode("utf-8"), "Phase 26 evidence record"),
                  PHASE26_RECORD_KEYS, "Phase 26 evidence record")
    return record, markdown


def phase26_baseline_outcomes(root: pathlib.Path, rev: str) -> tuple[list[dict[str, Any]], list[str]]:
    raw = bounded_phase_git_blob(root, rev, PHASE25_SLUG, "25-BASELINE.json", MAX_LEDGER_BYTES)
    report = keys(strict_json(raw, "preserved Phase 25 baseline"), REPORT_KEYS,
                  "preserved Phase 25 baseline")
    cases = report["cases"]
    if not isinstance(cases, list) or [row.get("id") if isinstance(row, dict) else None for row in cases] != list(EXPECTED_IDS):
        raise Reject("Phase 25 Mooneye baseline identities or order changed")
    outcomes = []
    for row in cases:
        outcomes.append({key: row[key] for key in ("id", "outcome", "consumed_half_dots", "reason")})
    counts = keys(report["counts"], COUNT_KEYS, "Phase 25 baseline counts")
    if (counts["required"], counts["eligible"], counts["executed"], counts["passed"], counts["excluded"]) != (4, 4, 4, 0, 5):
        raise Reject("Phase 25 Mooneye baseline no longer records four non-pass executions and five exclusions")
    if [row["outcome"] for row in outcomes].count("timeout") != 2 or \
            [row["outcome"] for row in outcomes].count("fail") != 2:
        raise Reject("Phase 25 Mooneye outcomes changed from two timeouts and two source failures")
    excluded = report["excluded"]
    if (not isinstance(excluded, list) or
            [row.get("id") if isinstance(row, dict) else None for row in excluded] != list(EXPECTED_EXCLUDED_IDS) or
            any(row.get("eligible") is not False or row.get("executed") is not False for row in excluded)):
        raise Reject("Phase 25 historical image exclusions changed or were promoted")
    return outcomes, list(EXPECTED_EXCLUDED_IDS)


def build_phase26_evidence_record(root: pathlib.Path, implementation_revision: str,
                                  selected_revision: str) -> dict[str, Any]:
    implementation_revision = revision(root, implementation_revision)
    selected_revision = revision(root, selected_revision)
    source_sha, source_files = phase26_source_identity(root, implementation_revision)
    compatibility = phase26_compatibility_facts(root, implementation_revision)
    summary_revisions = []
    for reference in PHASE26_SUMMARY_REFS:
        _path, raw = resolve_phase26_reference(root, selected_revision, reference, MAX_EVIDENCE_BYTES)
        try:
            summary = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            raise Reject("Phase 26 summary is not UTF-8") from None
        source_match = re.search(r"(?m)^plan_head_after:\s*[\"']?([0-9a-f]{40})[\"']?\s*$", summary)
        if not source_match:
            raise Reject("completed Phase 26 summary lacks its immutable source revision")
        summary_source = revision(root, source_match.group(1))
        summary_revisions.append({"ref": reference, "revision": summary_source,
                                  "sha256": sha256_bytes(raw)})
    outcomes, excluded = phase26_baseline_outcomes(root, selected_revision)
    return {
        "schema_version": 1,
        "implementation_revision": implementation_revision,
        "source_sha256": source_sha,
        "source_files": source_files,
        "compatibility": compatibility,
        "continuation_source_revision": PHASE26_CONTINUATION_SOURCE_REVISION,
        "summary_revisions": summary_revisions,
        "families": copy.deepcopy(PHASE26_REQUIRED_FAMILIES),
        "model_label": PHASE26_MODEL_LABEL,
        "pixel_samples": copy.deepcopy(PHASE26_OWNED_PIXEL_EXPECTATIONS),
        "boundary_samples": copy.deepcopy(OWNED_BOUNDARY_EXPECTATIONS),
        "fetch_samples": copy.deepcopy(FETCH_EXPECTATIONS),
        "startup_samples": copy.deepcopy(STARTUP_EXPECTATIONS),
        "mooneye_outcomes": outcomes,
        "excluded_images": excluded,
        "claim_scope": PHASE26_CLAIM_SCOPE,
    }


def validate_phase26_evidence_payload(root: pathlib.Path, candidate_rev: str,
                                      record: dict[str, Any], markdown: str) -> dict[str, Any]:
    """Validate exact phase source, prior results, expected samples, and negative-control inventory."""
    selected_revision = revision(root, candidate_rev)
    if type(record.get("schema_version")) is not int or record["schema_version"] != 1:
        raise Reject("unsupported Phase 26 evidence record schema")
    implementation_revision = revision(root, record["implementation_revision"])
    if not phase26_is_ancestor(root, implementation_revision, selected_revision):
        raise Reject("Phase 26 implementation revision is not an ancestor of the evidence revision")
    if record["continuation_source_revision"] != PHASE26_CONTINUATION_SOURCE_REVISION:
        raise Reject("Phase 26 continuation source was rebound from the committed Plan 26-06 result")

    source_sha, implementation_digests = phase26_source_identity(root, implementation_revision)
    selected_sha, selected_digests = phase26_source_identity(root, selected_revision)
    if (source_sha != record["source_sha256"] or record["source_files"] != implementation_digests or
            selected_sha != source_sha or selected_digests != implementation_digests):
        raise Reject("Phase 26 source bytes differ from the exact implementation revision")
    if record["compatibility"] != phase26_compatibility_facts(root, selected_revision):
        raise Reject("Phase 26 evidence changed the exact-base native-state compatibility or continuation pins")

    summaries = record["summary_revisions"]
    if not isinstance(summaries, list) or len(summaries) != len(PHASE26_SUMMARY_REFS):
        raise Reject("Phase 26 evidence must bind all six completed plan summaries")
    verified_summaries = []
    for index, (reference, item) in enumerate(zip(PHASE26_SUMMARY_REFS, summaries)):
        item = keys(item, {"ref", "revision", "sha256"}, "Phase 26 summary identity")
        if item["ref"] != reference:
            raise Reject("Phase 26 evidence summary refs are missing, duplicate, or out of order")
        summary_source = revision(root, item["revision"])
        if not phase26_is_ancestor(root, summary_source, implementation_revision):
            raise Reject("Phase 26 plan source is not an ancestor of the selected implementation")
        path, raw = resolve_phase26_reference(root, selected_revision, reference, MAX_EVIDENCE_BYTES)
        if sha256_bytes(raw) != item["sha256"]:
            raise Reject("Phase 26 summary bytes changed after the recorded evidence identity")
        try:
            summary = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            raise Reject("Phase 26 summary is not UTF-8") from None
        source_match = re.search(r"(?m)^plan_head_after:\s*[\"']?([0-9a-f]{40})[\"']?\s*$", summary)
        if ("status: complete" not in summary or not source_match or
                source_match.group(1) != summary_source or
                not re.search(r"(?m)^\s+status: pass\s*$", summary)):
            raise Reject("Phase 26 summary is incomplete or does not record passing automated coverage")
        if index == len(PHASE26_SUMMARY_REFS) - 1 and summary_source != PHASE26_CONTINUATION_SOURCE_REVISION:
            raise Reject("Plan 26-06 summary does not retain its exact fetch-latch source revision")
        verified_summaries.append({"ref": reference, "revision": summary_source,
                                   "sha256": sha256_bytes(raw)})

    if record["families"] != PHASE26_REQUIRED_FAMILIES:
        raise Reject("Phase 26 evidence omits or changes a required control family")
    inventory_raw = bounded_git_blob(root, selected_revision, "tests/expected-tests.txt", MAX_CLOSURE_FILE_BYTES)
    cmake_raw = bounded_git_blob(root, selected_revision, "tests/CMakeLists.txt", MAX_CLOSURE_FILE_BYTES)
    try:
        inventory = set(inventory_raw.decode("utf-8", errors="strict").splitlines())
        cmake = re.sub(r"\s+", " ", cmake_raw.decode("utf-8", errors="strict"))
    except UnicodeDecodeError:
        raise Reject("Phase 26 CTest inventory is not UTF-8") from None
    required_tests = {name for names in PHASE26_REQUIRED_FAMILIES.values() for name in names}
    if not required_tests.issubset(inventory):
        raise Reject("Phase 26 evidence references a control missing from the expected-test inventory")
    if ("add_test(NAME ppu_fetch_evidence_controls" not in cmake or
            "--self-test-fetch-evidence" not in cmake or
            'set_tests_properties(ppu_fetch_evidence_controls PROPERTIES TIMEOUT 60 LABELS "ppu;fixture-controls;planning")' not in cmake):
        raise Reject("Phase 26 evidence checker self-test is not registered with its bounded CTest")

    if record["model_label"] != PHASE26_MODEL_LABEL or record["claim_scope"] != PHASE26_CLAIM_SCOPE:
        raise Reject("Phase 26 evidence relabels the software model or expands its claim")
    if (record["pixel_samples"] != PHASE26_OWNED_PIXEL_EXPECTATIONS or
            record["boundary_samples"] != OWNED_BOUNDARY_EXPECTATIONS or
            record["fetch_samples"] != FETCH_EXPECTATIONS or
            record["startup_samples"] != STARTUP_EXPECTATIONS):
        raise Reject("Phase 26 evidence changed a pinned pixel color, stage timestamp, fetch sample, or startup result")

    outcomes, excluded = phase26_baseline_outcomes(root, selected_revision)
    if record["mooneye_outcomes"] != outcomes or record["excluded_images"] != excluded:
        raise Reject("Phase 26 evidence changes a historical Mooneye outcome or image exclusion")
    if markdown != phase26_render_evidence_markdown(record):
        raise Reject("Phase 26 report text differs from its immutable source, sample, model, or corpus record")
    return {"accepted": True, "implementation_revision": implementation_revision,
            "source_sha256": source_sha, "summary_count": len(verified_summaries),
            "family_count": len(PHASE26_REQUIRED_FAMILIES),
            "historical_outcomes": len(outcomes), "excluded_images": len(excluded)}


def check_fetch_evidence(root: pathlib.Path, rev: str) -> int:
    try:
        resolved = revision(root, rev)
        _path, raw = resolve_phase26_reference(root, resolved, PHASE26_EVIDENCE_REF,
                                               PHASE26_EVIDENCE_FILE_LIMIT)
        record, markdown = phase26_evidence_record(raw)
        result = validate_phase26_evidence_payload(root, resolved, record, markdown)
        print(f"PASS: immutable Phase 26 software evidence is source-bound; summaries={result['summary_count']}, "
              f"families={result['family_count']}, historical outcomes={result['historical_outcomes']}, "
              f"image exclusions={result['excluded_images']}")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU fetch evidence rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


class Phase26EvidenceControls(unittest.TestCase):
    def test_synthetic_evidence_and_discriminating_mutants(self):
        source_root = pathlib.Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(prefix="gabbaboy-gb26-evidence-") as temporary:
            root = pathlib.Path(temporary) / "repo"
            source_head = revision(source_root, PHASE26_D298_REPORT_REVISION)
            clone = subprocess.run(
                ["git", "clone", "--shared", "--quiet", str(source_root), str(root)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=GIT_TIMEOUT_SECONDS, check=False)
            if clone.returncode != 0:
                raise Reject(f"synthetic Phase 26 repository clone failed: {clone.stderr.decode('utf-8', 'replace')[:160]}")
            git_run(root, "checkout", "--quiet", "--detach", source_head, env=fixture_env())
            implementation_revision = revision(root, PHASE26_D298_REPORT_IMPLEMENTATION_REVISION)
            record = build_phase26_evidence_record(root, implementation_revision, implementation_revision)
            markdown = phase26_render_evidence_markdown(record)
            evidence_path = root.joinpath(*pathlib.PurePosixPath(
                phase26_relative_path(PHASE26_EVIDENCE_REF)).parts)
            evidence_path.parent.mkdir(parents=True, exist_ok=True)
            # Write LF exactly; Windows text mode would translate to CRLF and the
            # line-anchored evidence-record parser requires LF literals.
            with evidence_path.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(markdown)
            git_run(root, "add", "--", phase26_relative_path(PHASE26_EVIDENCE_REF), env=fixture_env())
            git_run(root, "commit", "--quiet", "-m", "synthetic Phase 26 evidence", env=fixture_env())
            selected_revision = git_run(root, "rev-parse", "HEAD", env=fixture_env()).stdout.decode().strip()
            self.assertEqual(check_fetch_evidence(root, selected_revision), 0)

            mutants = []
            missing_family = copy.deepcopy(record)
            missing_family["families"].pop("fifo_lifecycle_isolation")
            mutants.append(("missing control family", missing_family))
            changed_sample = copy.deepcopy(record)
            changed_sample["startup_samples"]["fine-0"]["first_output_half_dots"] += 1
            mutants.append(("changed startup timestamp", changed_sample))
            changed_source_digest = copy.deepcopy(record)
            changed_source_digest["source_files"]["src/core/gabbaboy.c"] = "0" * 64
            mutants.append(("changed bound source digest", changed_source_digest))
            changed_compatibility = copy.deepcopy(record)
            changed_compatibility["compatibility"]["tokens_after"]["behavior_version"] = 1
            mutants.append(("changed D-298 token pair", changed_compatibility))
            relabeled_model = copy.deepcopy(record)
            relabeled_model["model_label"] = "DMG-CPU-B hardware measurement."
            mutants.append(("relabeled model", relabeled_model))
            forged_pass = copy.deepcopy(record)
            forged_pass["mooneye_outcomes"][0]["outcome"] = "pass"
            mutants.append(("forged historical pass", forged_pass))
            rebound_revision = copy.deepcopy(record)
            rebound_revision["implementation_revision"] = git_run(
                root, "rev-parse", f"{implementation_revision}^", env=fixture_env()
            ).stdout.decode().strip()
            mutants.append(("rebound implementation revision", rebound_revision))
            for label, mutant in mutants:
                with self.subTest(label=label), self.assertRaises(Reject):
                    validate_phase26_evidence_payload(root, selected_revision, mutant, markdown)


def self_test_fetch_evidence() -> int:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Phase26EvidenceControls)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


def require_phase27_source_blob_identity(path: str, expected: object, actual: object) -> None:
    """Reject evidence that does not match the exact implementation blob."""
    if not isinstance(expected, str) or not HEX64.fullmatch(expected) or expected != actual:
        raise Reject(f"Phase 27 source blob identity differs: {path}")


PHASE27_SLUG = "GB-27-window-and-object-timing"
PHASE27_ARTIFACT_DIRECTORY = f"{PHASE26_PLANNING_COMPONENT}/{PHASE26_PHASES_COMPONENT}/{PHASE27_SLUG}"
PHASE27_PRE_CLOSE_EVIDENCE_REVISION = "2e50dc9c88fb7f7a934a0fe37eb65846687d88da"
PHASE27_CLOSURE_REVISION = "fb3044febed2f7a0001d591dbc7055e0b56efbdc"
PHASE27_EVIDENCE_REF = f"phase:{PHASE27_SLUG}/27-EVIDENCE.md"
PHASE27_EXPECTATIONS_REF = f"phase:{PHASE27_SLUG}/27-EXPECTATIONS.md"
PHASE27_PLAN_REF = f"phase:{PHASE27_SLUG}/27-08-PLAN.md"
PHASE27_GATE_TRANSCRIPT_PATH = (
    f"{PHASE27_ARTIFACT_DIRECTORY}/27-GATE-TRANSCRIPT-v1.json")
PHASE27_GATE_TRANSCRIPT_VERSION = 1
PHASE27_GATE_ROOT_TOKEN = "@PROJECT_ROOT@"
PHASE27_GATE_OUTPUT_LIMIT = 128 * 1024
PHASE27_GATE_OUTPUT_TOTAL_LIMIT = 256 * 1024
PHASE27_GATE_CAPTURE_TIMEOUT_SECONDS = 240
PHASE27_GATE_OUTPUT_PATHS = {
    f"{command}.{channel}":
        f"{PHASE27_ARTIFACT_DIRECTORY}/27-gate-transcript-v1/{command}.{channel}.txt"
    for command in ("configure", "build", "ctest")
    for channel in ("stdout", "stderr")
}
PHASE27_GATE_OUTPUT_PATHS["ctest.last_test_log"] = (
    f"{PHASE27_ARTIFACT_DIRECTORY}/27-gate-transcript-v1/ctest.last-test-log.txt")
PHASE27_CTEST_LASTTEST_LOG = "build/Testing/Temporary/LastTest.log"
PHASE27_SUMMARY_REFS = tuple(f"phase:{PHASE27_SLUG}/27-{number:02d}-SUMMARY.md"
                             for number in range(1, 8))
PHASE27_BOUND_FILES = (
    "docs/state-format.md",
    "src/core/gabbaboy.c",
    "src/core/gabbaboy_test.h",
    "tests/test_ppu.c",
    "tests/test_dma.c",
    "tests/test_state_codec.c",
    "tests/test_state_fork.c",
    "tests/data/state-forks.json",
    "tests/scripts/verify-state-forks.py",
    "tests/scripts/verify-state-contract.py",
    "tests/scripts/verify-state-pins.py",
    "tests/scripts/verify-state-mutants.py",
    "tests/data/state-compatibility.json",
    "tests/baseline/state-goldens-v1.json",
    "tests/CMakeLists.txt",
    "tests/expected-tests.txt",
    "tests/scripts/verify-ppu-fixtures.py",
)
PHASE27_REQUIRED_CTEST_PATTERN = (
    r"^(ppu_object_.*|ppu_window_(restart|restart_controls|object|object_controls)|"
    r"ppu_output_160(_controls)?|ppu_shared_boundary(_controls)?|ppu_stall_cadence(_controls)?|"
    r"dma_ppu_shifted_boundary(_controls)?|ppu_fetch_(window|palette|startup|fifo|partition|controls|mutant_controls)|"
    r"ppu_owned_(pixel|boundary)_controls|frame_composition_(bg|window|sprites|priority)|"
    r"ppu_timing_(fetch|modes|stat|lcd|partition)|"
    r"dma_(ppu_overlap|oam_entry39|oam_entry39_reset|active_mode_matrix|ppu_cpu_collision|ppu_word_boundaries)|"
    r"state_object_(tracer|bounds)|state_fetch_.*|state_identity|state_semantic_bounds|state_canonical|"
    r"state_format_contract|state_field_census|state_field_census_controls|state_codec_mutant_controls|"
    r"state_reachable_saveable_dmg|state_reachable_saveable_cgb|state_pin_planning|state_portable_pins|"
    r"state_pin_controls|state_slice_invariance|state_fork_inventory_controls)$"
)
PHASE27_CONFIGURE_COMMAND = (
    "cmake --preset phase1 -DGBB_STATE_PIN_BASE_REV=" + PHASE26_D298_BASE_REVISION)
PHASE27_BUILD_COMMAND = (
    "cmake --build --preset phase1 --target test_ppu test_dma test_state_codec "
    "test_state_fork test_state_fork_mutant")
PHASE27_CTEST_COMMAND = (
    "ctest --preset phase1 --output-on-failure --no-tests=error -R '" +
    PHASE27_REQUIRED_CTEST_PATTERN + "'")
PHASE27_CONTROL_FAMILIES = {
    "pixels": [
        "ppu_object_tracer", "ppu_object_composition", "ppu_object_palette",
        "ppu_owned_pixel_controls", "ppu_fetch_palette", "ppu_fetch_window",
        "frame_composition_bg", "frame_composition_window", "frame_composition_sprites",
        "frame_composition_priority",
    ],
    "progress": [
        "ppu_object_progress", "ppu_output_160", "ppu_fetch_startup", "ppu_fetch_fifo",
        "ppu_stall_cadence",
    ],
    "boundaries": [
        "ppu_shared_boundary", "dma_ppu_shifted_boundary", "ppu_owned_boundary_controls",
        "ppu_timing_modes", "ppu_timing_stat", "dma_active_mode_matrix", "dma_ppu_overlap",
    ],
    "new_state": [
        "state_object_tracer", "state_object_bounds", "state_fetch_forks",
        "state_fetch_omission_controls", "state_fork_inventory_controls", "state_identity",
        "state_semantic_bounds", "state_canonical", "state_format_contract", "state_field_census",
        "state_field_census_controls", "state_codec_mutant_controls", "state_reachable_saveable_dmg",
        "state_reachable_saveable_cgb", "state_pin_planning", "state_portable_pins",
        "state_pin_controls", "state_slice_invariance",
    ],
}
PHASE27_REQUIRED_NEGATIVES = [
    {"id": "wrong_source", "outcome": "rejected",
     "diagnostic": "Phase 27 source blob identity differs: src/core/gabbaboy.c"},
    {"id": "wrong_expectations", "outcome": "rejected",
     "diagnostic": "Phase 27 authored expectation blob identity differs"},
    {"id": "missing_negative", "outcome": "rejected",
     "diagnostic": "Phase 27 evidence lacks required causal negative: wrong_source"},
    {"id": "ineffective_negative", "outcome": "rejected",
     "diagnostic": "Phase 27 causal negative did not reject as declared: wrong_source"},
    {"id": "hardware_claim", "outcome": "rejected",
     "diagnostic": "Phase 27 hardware measurement or equivalence claim is forbidden"},
    {"id": "image_claim", "outcome": "rejected",
     "diagnostic": "Phase 27 historical Mealybug image evidence was promoted"},
    {"id": "broadened_scope", "outcome": "rejected",
     "diagnostic": "Phase 27 ordinary-window/object scope is broadened or altered"},
    {"id": "historical_denominator", "outcome": "rejected",
     "diagnostic": "Phase 27 historical Mooneye denominator or outcomes changed"},
    {"id": "phase26_identity", "outcome": "rejected",
     "diagnostic": "Phase 27 exact Phase 25/26 historical identities changed"},
    {"id": "missing_new_state", "outcome": "rejected",
     "diagnostic": "Phase 27 evidence lacks new-state continuation controls"},
    {"id": "summary_coverage", "outcome": "rejected",
     "diagnostic": "Phase 27 prior summary coverage or source identity changed"},
]
PHASE27_SCOPE = {
    "model": "DMG-CPU-B software timing model; not a hardware measurement.",
    "evidence_classes": {
        "project_controls": "original project-owned software observations",
        "mooneye": "author-attested suite expectations at CPU/M-cycle windows only",
        "mealybug": "five historical image candidates excluded; no image was admitted or executed",
        "hardware": "no physical measurement or hardware-equivalence claim",
    },
    "hardware_measured": False,
    "hardware_equivalent": False,
    "mealybug_images_admitted": False,
    "mealybug_images_executed": False,
    "supported": [
        "ordinary DMG object composition, arbitration, clipping, and progress covered by authored controls",
        "ordinary DMG window entry at WX 7, 10, and 166, including the authored object coincidences",
        "the shared software transfer boundary after exactly 160 visible outputs",
    ],
    "unsupported": [
        "WX below 7, complex mid-transfer WX changes, and LCDC/window toggles",
        "physical DMG dot ordering, half-dot hardware precision, and hardware equivalence",
        "using Mooneye CPU/M-cycle observation windows as internal dot-level proof",
        "same-instance host-thread concurrency guarantees",
    ],
    "unresolved_probes": [
        {"requirement": "PPU-04", "category": "concurrency", "status": "unresolved"},
        {"requirement": "PPU-05", "category": "unclassified", "status": "unresolved"},
        {"requirement": "PPU-06", "category": "boundary", "status": "unresolved"},
        {"requirement": "PPU-06", "category": "precision", "status": "unresolved"},
    ],
    "prohibition_reviews": [
        {"requirement": "PPU-04", "category": "transparency",
         "disposition": "exact-head source/evidence reviewed; D-297 preserved; judgment review, not a mechanical pass or owner decision"},
        {"requirement": "PPU-05", "category": "transparency",
         "disposition": "exact-head source/evidence reviewed; D-297 preserved; judgment review, not a mechanical pass or owner decision"},
        {"requirement": "PPU-06", "category": "transparency",
         "disposition": "exact-head source/evidence reviewed; D-297 preserved; judgment review, not a mechanical pass or owner decision"},
    ],
    "requirement_status": {"PPU-04": "Gaps Found", "PPU-05": "Gaps Found", "PPU-06": "Pending"},
    "requirements_completed": [],
    "historical_roms_replayed": False,
    "physical_hardware_tested": False,
    "manual_owner_uat": False,
    "phase28_integrated_qualification": "reserved for Phase 28 at the exact final head",
}
PHASE27_EVIDENCE_KEYS = {
    "schema_version", "stage", "implementation_revision", "source_files", "expectations",
    "summaries", "control_families", "causal_negatives", "scope", "history", "focused_gate",
}
PHASE27_EVIDENCE_FILE_LIMIT = MAX_EVIDENCE_BYTES
PHASE27_POST_IMPLEMENTATION_BOOKKEEPING_PATHS = frozenset({
    f"{PHASE27_ARTIFACT_DIRECTORY}/{filename}"
    for filename in ("27-REVIEW.md", "27-REVIEW-FIX.md", "27-REVIEW-DISPOSITION.md", "27-SECURITY.md", "27-UAT.md")
})
PHASE27_EVIDENCE_ONLY_PATHS = {
    *(f"{PHASE27_ARTIFACT_DIRECTORY}/{filename}"
      for filename in ("27-EVIDENCE.md", "27-VALIDATION.md", "27-SOURCE-AUDIT.md", "27-08-SUMMARY.md")),
    *PHASE27_POST_IMPLEMENTATION_BOOKKEEPING_PATHS,
    PHASE27_GATE_TRANSCRIPT_PATH, *PHASE27_GATE_OUTPUT_PATHS.values(),
    ".planning/STATE.md", ".planning/ROADMAP.md", ".planning/state.json",
}


def phase27_relative_path(reference: str) -> str:
    allowed = {PHASE27_EVIDENCE_REF, PHASE27_EXPECTATIONS_REF, PHASE27_PLAN_REF, *PHASE27_SUMMARY_REFS}
    if reference not in allowed or not reference.startswith("phase:"):
        raise Reject("Phase 27 evidence uses an unsupported logical phase reference")
    slug, filename = reference[len("phase:"):].split("/", 1)
    if slug != PHASE27_SLUG or pathlib.PurePosixPath(filename).name != filename:
        raise Reject("Phase 27 logical reference is malformed")
    return f"{PHASE27_ARTIFACT_DIRECTORY}/{filename}"


def resolve_phase27_reference(root: pathlib.Path, rev: str, reference: str,
                              limit: int = MAX_EVIDENCE_BYTES) -> tuple[str, bytes]:
    path = phase27_relative_path(reference)
    listing = subprocess.run(["git", "ls-tree", "-r", "-z", rev], cwd=root,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             timeout=GIT_TIMEOUT_SECONDS, check=False)
    if listing.returncode != 0 or len(listing.stdout) > MAX_BOUNDARY_TREE_BYTES:
        raise Reject("cannot bound the committed Phase 27 evidence tree")
    parts = path.split("/")
    candidates = []
    for entry in listing.stdout.split(b"\x00"):
        if not entry:
            continue
        try:
            _metadata, found_path = entry.split(b"\t", 1)
            candidate = found_path.decode("utf-8", errors="strict")
        except (ValueError, UnicodeDecodeError):
            raise Reject("invalid committed Phase 27 tree entry") from None
        candidate_parts = candidate.split("/")
        if (len(candidate_parts) == 4 and candidate_parts[:3] == parts[:3] and
                candidate_parts[3] == parts[3]):
            candidates.append(candidate)
    if candidates != [path]:
        raise Reject("logical Phase 27 evidence reference is absent or ambiguous")
    return path, bounded_git_blob(root, rev, path, limit)


def phase27_source_files(root: pathlib.Path, rev: str) -> dict[str, str]:
    return {path: sha256_bytes(bounded_git_blob(root, rev, path, MAX_CLOSURE_FILE_BYTES))
            for path in PHASE27_BOUND_FILES}


def phase27_summary_records(root: pathlib.Path, rev: str) -> list[dict[str, Any]]:
    records = []
    for reference in PHASE27_SUMMARY_REFS:
        _path, raw = resolve_phase27_reference(root, rev, reference, MAX_EVIDENCE_BYTES)
        try:
            summary = raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            raise Reject("Phase 27 prior summary is not UTF-8") from None
        frontmatter = re.match(r"\A---\n(.*?)\n---\n", summary, re.DOTALL)
        head = re.search(r"(?m)^plan_head_after:\s*[\"']?([0-9a-f]{40})[\"']?\s*$", summary)
        coverage = frontmatter.group(1) if frontmatter else ""
        coverage_body = coverage.split("coverage:", 1)[1] if "coverage:" in coverage else ""
        coverage_count = len(re.findall(r"(?m)^\s*-\s+id:\s+D[0-9]+\s*$", coverage_body))
        statuses = re.findall(r"(?m)^\s+status:\s*(\S+)\s*$", coverage_body)
        if (not frontmatter or not re.search(r"(?m)^status:\s*complete\s*$", coverage) or
                not re.search(r"(?m)^requirements-completed:\s*\[\]\s*$", coverage) or
                not coverage_body or not head or coverage_count == 0 or
                statuses.count("pass") == 0 or any(value != "pass" for value in statuses) or
                not re.search(r"(?m)^\s+human_judgment:\s*false\s*$", coverage_body) or
                re.search(r"(?m)^\s+human_judgment:\s*true\s*$", coverage_body)):
            raise Reject("Phase 27 prior summary coverage or source identity changed")
        source_revision = revision(root, head.group(1))
        if source_revision != head.group(1):
            raise Reject("Phase 27 prior summary source revision is not canonical")
        records.append({"ref": reference, "source_revision": source_revision,
                        "sha256": sha256_bytes(raw), "coverage_count": coverage_count,
                        "coverage_status": "pass", "requirements_completed": []})
    return records


def phase27_history(root: pathlib.Path) -> dict[str, Any]:
    selected = revision(root, PHASE26_D298_REPORT_REVISION)
    if selected != PHASE26_D298_REPORT_REVISION:
        raise Reject("Phase 26 D-298 report revision is not canonical")
    baseline = bounded_phase_git_blob(root, selected, PHASE25_SLUG, "25-BASELINE.json", MAX_LEDGER_BYTES)
    outcomes, excluded = phase26_baseline_outcomes(root, selected)
    baseline_record = keys(strict_json(baseline, "preserved Phase 25 baseline"), REPORT_KEYS,
                           "Phase 25 baseline record")
    phase25_implementation_revision = revision(root, baseline_record["project_revision"])
    if phase25_implementation_revision != PHASE25_BASELINE_IMPLEMENTATION_REV:
        raise Reject("Phase 27 historical Phase 25 source identity changed")
    _phase26_path, phase26_evidence = resolve_phase26_reference(
        root, selected, PHASE26_EVIDENCE_REF, PHASE26_EVIDENCE_FILE_LIMIT)
    phase26_record, _phase26_markdown = phase26_evidence_record(phase26_evidence)
    compatibility = phase26_compatibility_facts(root, selected)
    if (phase26_record["implementation_revision"] != PHASE26_D298_REPORT_IMPLEMENTATION_REVISION or
            phase26_record["continuation_source_revision"] != PHASE26_CONTINUATION_SOURCE_REVISION or
            phase26_record["compatibility"] != compatibility or
            phase26_record["mooneye_outcomes"] != outcomes or
            phase26_record["excluded_images"] != excluded or
            phase26_record["claim_scope"] != PHASE26_CLAIM_SCOPE):
        raise Reject("Phase 26 D-298 report changed its exact source, continuation, historical, or claim identities")
    report_source_sha, report_source_files = phase26_source_identity(
        root, PHASE26_D298_REPORT_IMPLEMENTATION_REVISION)
    if (phase26_record["source_sha256"] != report_source_sha or
            phase26_record["source_files"] != report_source_files):
        raise Reject("Phase 26 D-298 report no longer matches its immutable implementation blobs")
    report_summaries = phase26_record["summary_revisions"]
    if not isinstance(report_summaries, list) or len(report_summaries) != len(PHASE26_SUMMARY_REFS):
        raise Reject("Phase 26 D-298 report no longer binds all six plan summaries")
    for index, (reference, summary_identity) in enumerate(zip(PHASE26_SUMMARY_REFS, report_summaries)):
        summary_identity = keys(summary_identity, {"ref", "revision", "sha256"}, "Phase 26 summary identity")
        if summary_identity["ref"] != reference:
            raise Reject("Phase 26 D-298 report summary identities changed")
        summary_revision = revision(root, summary_identity["revision"])
        _summary_path, summary_raw = resolve_phase26_reference(root, selected, reference, MAX_EVIDENCE_BYTES)
        summary = summary_raw.decode("utf-8", errors="strict")
        source_match = re.search(r"(?m)^plan_head_after:\s*[\"']?([0-9a-f]{40})[\"']?\s*$", summary)
        if (summary_revision != summary_identity["revision"] or
                sha256_bytes(summary_raw) != summary_identity["sha256"] or
                source_match is None or source_match.group(1) != summary_revision or
                (index == len(PHASE26_SUMMARY_REFS) - 1 and
                 summary_revision != PHASE26_CONTINUATION_SOURCE_REVISION)):
            raise Reject("Phase 26 D-298 report summary source or byte identities changed")
    return {
        "phase25": {
            "revision": selected,
            "implementation_revision": phase25_implementation_revision,
            "baseline_path": PHASE25_BASELINE_PATH,
            "baseline_sha256": sha256_bytes(baseline),
            "required": 4, "eligible": 4, "executed": 4, "passed": 0, "excluded": 5,
            "case_results": outcomes, "excluded_ids": excluded,
        },
        "phase26": {
            "evidence_revision": selected,
            "evidence_sha256": sha256_bytes(phase26_evidence),
            "implementation_revision": PHASE26_D298_REPORT_IMPLEMENTATION_REVISION,
            "source_sha256": report_source_sha,
            "continuation_source_revision": PHASE26_CONTINUATION_SOURCE_REVISION,
            "continuation_evidence_revision": PHASE26_D298_EVIDENCE_REVISION,
            "summary_revisions": report_summaries,
            "d298_compatibility": compatibility,
        },
        "historical_roms_replayed": False,
    }


def phase27_expected_test_names(root: pathlib.Path, rev: str) -> list[str]:
    plan_raw = bounded_git_blob(root, rev, phase27_relative_path(PHASE27_PLAN_REF), MAX_EVIDENCE_BYTES)
    try:
        plan = plan_raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("Phase 27 execution plan is not UTF-8") from None
    if PHASE27_REQUIRED_CTEST_PATTERN not in plan:
        raise Reject("Phase 27 focused test selection differs from the checked plan")
    inventory_raw = bounded_git_blob(root, rev, "tests/expected-tests.txt", MAX_CLOSURE_FILE_BYTES)
    try:
        inventory = inventory_raw.decode("utf-8", errors="strict").splitlines()
    except UnicodeDecodeError:
        raise Reject("Phase 27 CTest inventory is not UTF-8") from None
    if len(inventory) != len(set(inventory)):
        raise Reject("Phase 27 CTest inventory contains duplicate names")
    pattern = re.compile(PHASE27_REQUIRED_CTEST_PATTERN)
    return sorted(name for name in inventory if pattern.fullmatch(name))


def validate_phase27_control_families(families: object, inventory: list[str]) -> None:
    if not isinstance(families, dict):
        raise Reject("Phase 27 focused control families are malformed")
    state = families.get("new_state")
    if not isinstance(state, list) or any(name not in state for name in PHASE27_CONTROL_FAMILIES["new_state"]):
        raise Reject("Phase 27 evidence lacks new-state continuation controls")
    if families != PHASE27_CONTROL_FAMILIES:
        raise Reject("Phase 27 focused pixel/progress/boundary/state family map changed")
    missing = sorted({name for names in families.values() for name in names if name not in inventory})
    if missing:
        raise Reject(f"Phase 27 focused controls are absent from the expected-test inventory: {missing[0]}")


def validate_phase27_causal_negatives(value: object) -> None:
    if not isinstance(value, list):
        raise Reject("Phase 27 causal-negative evidence is malformed")
    by_id = {row.get("id"): row for row in value if isinstance(row, dict) and isinstance(row.get("id"), str)}
    for expected in PHASE27_REQUIRED_NEGATIVES:
        row = by_id.get(expected["id"])
        if row is None:
            raise Reject(f"Phase 27 evidence lacks required causal negative: {expected['id']}")
        if row != expected:
            raise Reject(f"Phase 27 causal negative did not reject as declared: {expected['id']}")
    if len(value) != len(PHASE27_REQUIRED_NEGATIVES):
        raise Reject("Phase 27 causal-negative evidence contains an unknown control")


def validate_phase27_scope(scope: object) -> None:
    if not isinstance(scope, dict):
        raise Reject("Phase 27 scope record is malformed")
    if scope.get("hardware_measured") is not False or scope.get("hardware_equivalent") is not False:
        raise Reject("Phase 27 hardware measurement or equivalence claim is forbidden")
    if scope.get("mealybug_images_admitted") is not False or scope.get("mealybug_images_executed") is not False:
        raise Reject("Phase 27 historical Mealybug image evidence was promoted")
    if (scope.get("supported") != PHASE27_SCOPE["supported"] or
            scope.get("unsupported") != PHASE27_SCOPE["unsupported"]):
        raise Reject("Phase 27 ordinary-window/object scope is broadened or altered")
    if (scope.get("model") != PHASE27_SCOPE["model"] or
            scope.get("evidence_classes") != PHASE27_SCOPE["evidence_classes"]):
        raise Reject("Phase 27 software, Mooneye, Mealybug, and hardware evidence classes were conflated")
    if scope.get("unresolved_probes") != PHASE27_SCOPE["unresolved_probes"]:
        raise Reject("Phase 27 supplied unresolved edge assumptions were removed or reclassified")
    if scope.get("prohibition_reviews") != PHASE27_SCOPE["prohibition_reviews"]:
        raise Reject("Phase 27 transparency prohibitions lack exact-head judgment dispositions")
    if scope.get("requirement_status") != PHASE27_SCOPE["requirement_status"] or scope.get("requirements_completed") != []:
        raise Reject("Phase 27 PPU-04/05/06 requirement status changed")
    for field in ("historical_roms_replayed", "physical_hardware_tested", "manual_owner_uat"):
        if scope.get(field) is not False:
            raise Reject(f"Phase 27 forbidden operation was recorded as performed: {field}")
    if scope.get("phase28_integrated_qualification") != PHASE27_SCOPE["phase28_integrated_qualification"]:
        raise Reject("Phase 27 evidence claims or starts Phase 28 integrated qualification")
    if scope != PHASE27_SCOPE:
        raise Reject("Phase 27 scope record contains an unsupported or unknown claim")


def validate_phase27_history(value: object, expected: dict[str, Any]) -> None:
    if not isinstance(value, dict):
        raise Reject("Phase 27 historical evidence record is malformed")
    phase25 = value.get("phase25")
    if not isinstance(phase25, dict) or any(phase25.get(key) != expected["phase25"].get(key)
                                             for key in ("required", "eligible", "executed", "passed", "excluded")):
        raise Reject("Phase 27 historical Mooneye denominator or outcomes changed")
    if phase25 != expected["phase25"]:
        raise Reject("Phase 27 historical Mooneye baseline identity or exclusions changed")
    if value != expected:
        raise Reject("Phase 27 exact Phase 25/26 historical identities changed")


def validate_phase27_registered_control(root: pathlib.Path, rev: str) -> None:
    cmake_raw = bounded_git_blob(root, rev, "tests/CMakeLists.txt", MAX_CLOSURE_FILE_BYTES)
    try:
        cmake = re.sub(r"\s+", " ", cmake_raw.decode("utf-8", errors="strict"))
    except UnicodeDecodeError:
        raise Reject("Phase 27 CMake test registration is not UTF-8") from None
    if ("add_test(NAME ppu_object_evidence_controls" not in cmake or
            "--self-test-object-evidence" not in cmake or
            'set_tests_properties(ppu_object_evidence_controls PROPERTIES TIMEOUT 60 LABELS "ppu;fixture-controls;planning")' not in cmake):
        raise Reject("Phase 27 object-evidence checker lacks its bounded CTest registration")


PHASE27_GATE_NORMALIZATION = (
    "replace only the exact checkout-root bytes with @PROJECT_ROOT@ before hashing each output channel")
PHASE27_CTEST_RESULT_RE = re.compile(
    r"^(\d+)/(\d+) Testing: ([A-Za-z0-9_.+-]+)\s*$", re.MULTILINE)
PHASE27_CTEST_SUMMARY_RE = re.compile(
    r"^\s*100% tests passed out of (\d+)\s*$")
PHASE27_PERSONAL_PATH_RE = re.compile(
    rb"(?:/(?:Users|home)/[^/\s]+/|[A-Za-z]:[/\\]Users[/\\][^/\\\s]+[/\\])")


def phase27_parse_ctest_output(raw: bytes, expected_count: int) -> str:
    try:
        output = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("Phase 27 CTest stdout is not UTF-8") from None
    summaries = [int(match.group(1)) for line in output.splitlines()
                 if (match := PHASE27_CTEST_SUMMARY_RE.fullmatch(line)) is not None]
    if summaries != [expected_count]:
        raise Reject("Phase 27 CTest stdout success summary does not match the selected count")
    return f"100% tests passed out of {expected_count}"


def phase27_parse_ctest_log(raw: bytes, expected_tests: list[str]) -> dict[str, Any]:
    try:
        output = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("Phase 27 CTest LastTest.log is not UTF-8") from None
    matches = list(PHASE27_CTEST_RESULT_RE.finditer(output))
    if not matches or len(re.findall(r"(?m)^End testing:", output)) != 1:
        raise Reject("Phase 27 CTest LastTest.log lacks a complete execution record")
    rows = []
    denominators = set()
    for index, match in enumerate(matches):
        position, denominator, name = match.groups()
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else output.find("End testing:", start)
        if end < 0:
            raise Reject("Phase 27 CTest LastTest.log ends before the final test record")
        section = output[start:end]
        marker = section.rfind("<end of output>")
        if marker < 0:
            raise Reject("Phase 27 CTest LastTest.log has an incomplete test output section")
        result_lines = re.findall(r"(?m)^Test (Passed|Failed|Not Run|Skipped)\.$",
                                  section[marker + len("<end of output>"):])
        if len(result_lines) != 1:
            raise Reject("Phase 27 CTest LastTest.log has a missing or duplicate test result")
        rows.append((int(position), name, result_lines[0]))
        denominators.add(int(denominator))
    names = [name for _position, name, _outcome in rows]
    positions = [position for position, _name, _outcome in rows]
    if (len(rows) != len(expected_tests) or len(names) != len(set(names)) or
            len(positions) != len(set(positions)) or len(denominators) != 1 or
            sorted(names) != sorted(expected_tests)):
        raise Reject("Phase 27 CTest LastTest.log selected results differ from the planned inventory")
    passed = sorted(name for _position, name, outcome in rows if outcome == "Passed")
    failed = sorted(name for _position, name, outcome in rows if outcome != "Passed")
    if passed != sorted(expected_tests) or failed:
        raise Reject("Phase 27 CTest LastTest.log does not show every selected test passing")
    return {
        "selected_tests": sorted(names),
        "passed_tests": passed,
        "failed_tests": failed,
    }


def validate_phase27_gate_transcript(transcript: object, outputs: dict[str, bytes],
                                     expected_tests: list[str],
                                     implementation_revision: str) -> dict[str, Any]:
    fields = {"schema_version", "tested_revision", "root_normalization",
              "configure", "build", "ctest"}
    transcript = keys(transcript, fields, "Phase 27 gate transcript")
    if type(transcript["schema_version"]) is not int or \
            transcript["schema_version"] != PHASE27_GATE_TRANSCRIPT_VERSION:
        raise Reject("unsupported Phase 27 gate transcript version")
    if (not isinstance(transcript["tested_revision"], str) or
            not HEX40.fullmatch(transcript["tested_revision"]) or
            transcript["tested_revision"] != implementation_revision):
        raise Reject("Phase 27 focused gate was not run at the exact bound implementation head")
    if transcript["root_normalization"] != {
            "token": PHASE27_GATE_ROOT_TOKEN, "rule": PHASE27_GATE_NORMALIZATION}:
        raise Reject("Phase 27 gate transcript path-normalization rule changed")

    expected_commands = {
        "configure": PHASE27_CONFIGURE_COMMAND,
        "build": PHASE27_BUILD_COMMAND,
        "ctest": PHASE27_CTEST_COMMAND,
    }
    if set(outputs) != set(PHASE27_GATE_OUTPUT_PATHS.values()):
        raise Reject("Phase 27 gate transcript artifact inventory is incomplete or unexpected")
    required_result_keys = {"command", "exit_code", "elapsed_seconds", "stdout", "stderr"}
    total_output_bytes = 0
    loaded_outputs: dict[tuple[str, str], bytes] = {}
    for label, command in expected_commands.items():
        ctest_fields = {"selected_tests", "passed_tests", "failed_tests", "summary", "last_test_log"}
        result_keys = required_result_keys | (ctest_fields if label == "ctest" else set())
        result = keys(transcript[label], result_keys, f"{label} result")
        if result["command"] != command:
            raise Reject("Phase 27 final focused commands differ from the planned verification gate")
        if type(result["exit_code"]) is not int or result["exit_code"] != 0:
            raise Reject(f"Phase 27 focused {label} command did not pass")
        elapsed = result["elapsed_seconds"]
        if (type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0):
            raise Reject(f"Phase 27 focused {label} runtime observation is invalid")
        for channel in ("stdout", "stderr"):
            output_record = keys(result[channel], {"path", "size_bytes", "sha256"},
                                 f"{label} {channel} artifact")
            path = output_record["path"]
            expected_path = PHASE27_GATE_OUTPUT_PATHS[f"{label}.{channel}"]
            if path != expected_path or path not in outputs:
                raise Reject(f"Phase 27 {label} {channel} artifact path is unsupported")
            content = outputs[path]
            byte_count = bounded_nonnegative_int(
                output_record["size_bytes"], f"{label}.{channel} output size",
                PHASE27_GATE_OUTPUT_LIMIT)
            total_output_bytes += byte_count
            if byte_count != len(content):
                raise Reject(f"Phase 27 {label} {channel} size differs from its committed artifact")
            expected_sha = digest(output_record["sha256"], f"{label}.{channel} output SHA-256")
            if expected_sha != sha256_bytes(content):
                raise Reject(f"Phase 27 {label} {channel} hash differs from its committed artifact")
            if PHASE27_PERSONAL_PATH_RE.search(content):
                raise Reject(f"Phase 27 {label} {channel} output contains a personal home path")
            try:
                content.decode("utf-8", errors="strict")
            except UnicodeDecodeError:
                raise Reject(f"Phase 27 {label} {channel} output is not UTF-8") from None
            loaded_outputs[(label, channel)] = content
    if total_output_bytes > PHASE27_GATE_OUTPUT_TOTAL_LIMIT:
        raise Reject("Phase 27 gate transcript outputs exceed the total byte bound")

    configure_output = loaded_outputs[("configure", "stdout")]
    if (b"-- Configuring done" not in configure_output or
            b"-- Generating done" not in configure_output):
        raise Reject("Phase 27 configure output lacks successful CMake generation markers")
    ctest_result = keys(transcript["ctest"], required_result_keys | {
        "selected_tests", "passed_tests", "failed_tests", "summary", "last_test_log"
    }, "CTest result")
    log_record = keys(ctest_result["last_test_log"], {"path", "size_bytes", "sha256"},
                      "CTest LastTest.log artifact")
    log_path = PHASE27_GATE_OUTPUT_PATHS["ctest.last_test_log"]
    if log_record["path"] != log_path or log_path not in outputs:
        raise Reject("Phase 27 CTest LastTest.log artifact path is unsupported")
    test_log = outputs[log_path]
    log_size = bounded_nonnegative_int(log_record["size_bytes"], "CTest LastTest.log size",
                                       PHASE27_GATE_OUTPUT_LIMIT)
    total_output_bytes += log_size
    if log_size != len(test_log):
        raise Reject("Phase 27 CTest LastTest.log size differs from its committed artifact")
    if digest(log_record["sha256"], "CTest LastTest.log SHA-256") != sha256_bytes(test_log):
        raise Reject("Phase 27 CTest LastTest.log hash differs from its committed artifact")
    if PHASE27_PERSONAL_PATH_RE.search(test_log):
        raise Reject("Phase 27 CTest LastTest.log contains a personal home path")
    try:
        test_log.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("Phase 27 CTest LastTest.log is not UTF-8") from None
    parsed = phase27_parse_ctest_log(test_log, expected_tests)
    parsed["summary"] = phase27_parse_ctest_output(
        loaded_outputs[("ctest", "stdout")], len(expected_tests))
    if any(ctest_result[field] != parsed[field] for field in
           ("selected_tests", "passed_tests", "failed_tests", "summary")):
        raise Reject("Phase 27 CTest transcript fields differ from parsed output")
    if total_output_bytes > PHASE27_GATE_OUTPUT_TOTAL_LIMIT:
        raise Reject("Phase 27 gate transcript outputs exceed the total byte bound")
    return transcript


def validate_phase27_gate(root: pathlib.Path, rev: str, gate: object,
                           expected_tests: list[str], implementation_revision: str) -> None:
    gate_fields = {"transcript_path", "transcript_sha256", "schema_version", "tested_revision",
                   "root_normalization", "configure", "build", "ctest"}
    gate = keys(gate, gate_fields, "Phase 27 focused gate")
    tested = revision(root, gate["tested_revision"])
    if tested != implementation_revision:
        raise Reject("Phase 27 focused gate was not run at the exact bound implementation head")
    if gate["transcript_path"] != PHASE27_GATE_TRANSCRIPT_PATH:
        raise Reject("Phase 27 gate transcript reference is unsupported")
    transcript_raw = bounded_git_blob(root, rev, PHASE27_GATE_TRANSCRIPT_PATH,
                                      MAX_EVIDENCE_BYTES)
    if digest(gate["transcript_sha256"], "Phase 27 gate transcript SHA-256") != sha256_bytes(transcript_raw):
        raise Reject("Phase 27 gate transcript SHA-256 differs from its committed bytes")
    transcript = strict_json(transcript_raw, "Phase 27 gate transcript")
    embedded = {key: value for key, value in gate.items()
                if key not in ("transcript_path", "transcript_sha256")}
    if embedded != transcript:
        raise Reject("Phase 27 focused gate record differs from its versioned transcript")
    outputs = {
        path: bounded_git_blob(root, rev, path, PHASE27_GATE_OUTPUT_LIMIT)
        for path in PHASE27_GATE_OUTPUT_PATHS.values()
    }
    validate_phase27_gate_transcript(transcript, outputs, expected_tests, implementation_revision)
    validate_phase27_registered_control(root, rev)


def build_phase27_evidence_record(root: pathlib.Path, implementation_revision: str,
                                  evidence_revision: str, *, stage: str = "implementation",
                                  focused_gate: dict[str, Any] | None = None) -> dict[str, Any]:
    implementation = revision(root, implementation_revision)
    selected = revision(root, evidence_revision)
    if implementation != implementation_revision or selected != evidence_revision:
        raise Reject("Phase 27 evidence revisions must be full canonical commit IDs")
    _path, expectations_raw = resolve_phase27_reference(root, implementation, PHASE27_EXPECTATIONS_REF)
    _path, expected_expectations_raw = resolve_phase27_reference(root, selected, PHASE27_EXPECTATIONS_REF)
    require_phase27_source_blob_identity(
        "27-EXPECTATIONS.md", sha256_bytes(expectations_raw), sha256_bytes(expected_expectations_raw))
    record = {
        "schema_version": 1,
        "stage": stage,
        "implementation_revision": implementation,
        "source_files": phase27_source_files(root, implementation),
        "expectations": {"ref": PHASE27_EXPECTATIONS_REF, "sha256": sha256_bytes(expectations_raw)},
        "summaries": phase27_summary_records(root, selected),
        "control_families": copy.deepcopy(PHASE27_CONTROL_FAMILIES),
        "causal_negatives": copy.deepcopy(PHASE27_REQUIRED_NEGATIVES),
        "scope": copy.deepcopy(PHASE27_SCOPE),
        "history": phase27_history(root),
        "focused_gate": copy.deepcopy(focused_gate),
    }
    return record


def phase27_render_evidence_markdown(record: dict[str, Any]) -> str:
    tick = chr(96)
    source_table = "| Bound production/test file | SHA-256 |\n|---|---|\n" + "\n".join(
        f"| {tick}{path}{tick} | {tick}{record['source_files'][path]}{tick} |"
        for path in sorted(record["source_files"]))
    summary_table = "| Prior plan | Source revision | Summary SHA-256 | Passing coverage rows |\n|---|---|---|---:|\n" + "\n".join(
        f"| {tick}{item['ref']}{tick} | {tick}{item['source_revision']}{tick} | "
        f"{tick}{item['sha256']}{tick} | {item['coverage_count']} |" for item in record["summaries"])
    families = "| Family | Focused controls |\n|---|---|\n" + "\n".join(
        f"| `{name}` | {', '.join(f'`{case}`' for case in cases)} |"
        for name, cases in sorted(record["control_families"].items()))
    negatives = "| Mutation | Expected result | Exact diagnostic |\n|---|---|---|\n" + "\n".join(
        f"| `{item['id']}` | {item['outcome']} | `{item['diagnostic']}` |"
        for item in record["causal_negatives"])
    scope = record["scope"]
    scope_text = (
        f"Model: {scope['model']}\n\nSupported scope:\n" +
        "\n".join(f"- {item}" for item in scope["supported"]) +
        "\n\nUnsupported scope:\n" + "\n".join(f"- {item}" for item in scope["unsupported"]) +
        "\n\nUnresolved probes (retained):\n" +
        "\n".join(f"- {item['requirement']} / {item['category']}: {item['status']}"
                  for item in scope["unresolved_probes"]) +
        "\n\nJudgment review:\n" +
        "\n".join(f"- {item['requirement']}: {item['disposition']}"
                  for item in scope["prohibition_reviews"]) +
        "\n\nAll three requirements remain incomplete: PPU-04/05 are Gaps Found and PPU-06 is Pending. "
        "The Phase 28 integrated exact-final-head "
        "qualification has not run. No historical ROM, Mealybug image, gameplay, manual owner UAT, "
        "or physical-hardware check ran for this plan."
    )
    focused = "Phase 27's focused positives and causal negatives have not yet been qualified at a final head."
    if record["focused_gate"] is not None:
        gate = record["focused_gate"]
        ctest = gate["ctest"]
        focused = (
            f"Tested implementation head: `{gate['tested_revision']}`.\n\n"
            f"Configure: `{gate['configure']['command']}` — exit {gate['configure']['exit_code']} "
            f"({gate['configure']['elapsed_seconds']} seconds).\n\n"
            f"Build: `{gate['build']['command']}` — exit {gate['build']['exit_code']} "
            f"({gate['build']['elapsed_seconds']} seconds).\n\n"
            f"CTest: `{ctest['command']}` — exit {ctest['exit_code']} "
            f"({ctest['elapsed_seconds']} seconds).\n\n"
            f"Observed CTest summary: `{ctest['summary']}`. The exact selected and passing test list "
            f"is parsed from the committed CTest `LastTest.log` artifact at "
            f"`{ctest['last_test_log']['path']}` (SHA-256 `{ctest['last_test_log']['sha256']}`), "
            f"bound by the versioned transcript at `{gate['transcript_path']}` "
            f"(SHA-256 `{gate['transcript_sha256']}`). CTest stdout artifact SHA-256 is "
            f"`{ctest['stdout']['sha256']}`."
        )
    gate_tests = "No final focused CTest selection was recorded yet."
    if record["focused_gate"] is not None:
        names = record["focused_gate"]["ctest"]["passed_tests"]
        gate_tests = "\n".join(f"- `{name}` — passed" for name in names)
    return (
        "# Phase 27 Software Evidence\n\n"
        "This record binds Phase 27's project-owned software controls to immutable implementation, "
        "expectation, and prior-summary bytes. It does not claim hardware equivalence.\n\n"
        f"**Evidence stage:** `{record['stage']}`\n\n"
        f"**Implementation revision:** `{record['implementation_revision']}`\n\n"
        f"**Independent expectations:** `{record['expectations']['ref']}` SHA-256 `{record['expectations']['sha256']}`\n\n"
        "## Bound production and test blobs\n\n" + source_table + "\n\n"
        "## Prior plan source and coverage identities\n\n" + summary_table + "\n\n"
        "## Focused control families\n\n" + families + "\n\n"
        "## Evidence-corruption controls\n\n" + negatives + "\n\n"
        "## Historical Phase 25/26 record\n\n"
        f"Phase 25 baseline implementation `{record['history']['phase25']['implementation_revision']}`: "
        f"{record['history']['phase25']['executed']}/4 executed, {record['history']['phase25']['passed']}/4 passed; "
        f"all five historical Mealybug IDs remain excluded. Baseline SHA-256: "
        f"`{record['history']['phase25']['baseline_sha256']}`.\n\n"
        f"Phase 26 D-298 report tree `{record['history']['phase26']['evidence_revision']}` has SHA-256 "
        f"`{record['history']['phase26']['evidence_sha256']}` and binds implementation "
        f"`{record['history']['phase26']['implementation_revision']}`, continuation source "
        f"`{record['history']['phase26']['continuation_source_revision']}`, and continuation evidence "
        f"`{record['history']['phase26']['continuation_evidence_revision']}` to the prior 2/2 disposition.\n\n"
        "## Focused local verification\n\n" + focused + "\n\n"
        + gate_tests + "\n\n"
        "## Model scope and open assumptions\n\n" + scope_text + "\n\n"
        "## Machine-checkable Phase 27 evidence record\n\n```json\n"
        + json.dumps(record, indent=2, sort_keys=True) + "\n```\n"
    )


def capture_phase27_gate(root: pathlib.Path, requested_revision: str) -> int:
    scratch = None
    try:
        root = root.resolve(strict=True)
        selected = revision(root, requested_revision)
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=GIT_TIMEOUT_SECONDS, check=False)
        if head.returncode != 0 or head.stdout.decode("ascii", "strict").strip() != selected:
            raise Reject("Phase 27 gate capture revision must be the current implementation HEAD")
        changed = subprocess.run(["git", "diff", "--quiet", "HEAD", "--"], cwd=root,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 timeout=GIT_TIMEOUT_SECONDS, check=False)
        staged = subprocess.run(["git", "diff", "--cached", "--quiet", "--"], cwd=root,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=GIT_TIMEOUT_SECONDS, check=False)
        if changed.returncode != 0 or staged.returncode != 0:
            raise Reject("Phase 27 gate capture requires a clean tracked implementation tree")
        for relative, limit in (
                (PHASE27_GATE_TRANSCRIPT_PATH, MAX_EVIDENCE_BYTES),
                *((path, PHASE27_GATE_OUTPUT_LIMIT)
                  for path in PHASE27_GATE_OUTPUT_PATHS.values())):
            destination = root.joinpath(*pathlib.PurePosixPath(relative).parts)
            if destination.exists() or destination.is_symlink():
                if destination.is_symlink() or not destination.is_file():
                    raise Reject(f"Phase 27 gate artifact is not a regular file: {relative}")
                try:
                    committed_bytes = bounded_git_blob(root, selected, relative, limit)
                except Reject:
                    raise Reject(f"Phase 27 gate artifact is not committed at the capture head: {relative}") from None
                if destination.read_bytes() != committed_bytes:
                    raise Reject(f"Phase 27 gate artifact has local changes: {relative}")
        scratch = tempfile.TemporaryDirectory(prefix="gabbaboy-phase27-gate-")
        scratch_root = pathlib.Path(scratch.name)

        commands = [
            ("configure", ["cmake", "--preset", "phase1",
                            f"-DGBB_STATE_PIN_BASE_REV={PHASE26_D298_BASE_REVISION}"],
             PHASE27_CONFIGURE_COMMAND),
            ("build", ["cmake", "--build", "--preset", "phase1", "--target",
                        "test_ppu", "test_dma", "test_state_codec", "test_state_fork",
                        "test_state_fork_mutant"], PHASE27_BUILD_COMMAND),
            ("ctest", ["ctest", "--preset", "phase1", "--output-on-failure",
                        "--no-tests=error", "-R", PHASE27_REQUIRED_CTEST_PATTERN],
             PHASE27_CTEST_COMMAND),
        ]
        root_bytes = os.fsencode(str(root))
        token_bytes = PHASE27_GATE_ROOT_TOKEN.encode("ascii")
        outputs: dict[str, bytes] = {}
        transcript: dict[str, Any] = {
            "schema_version": PHASE27_GATE_TRANSCRIPT_VERSION,
            "tested_revision": selected,
            "root_normalization": {
                "token": PHASE27_GATE_ROOT_TOKEN,
                "rule": PHASE27_GATE_NORMALIZATION,
            },
        }
        for label, argv, display in commands:
            started = time.monotonic()
            ctest_started_ns = time.time_ns() if label == "ctest" else None
            result = bounded_fetch_process(
                argv, root, PHASE27_GATE_CAPTURE_TIMEOUT_SECONDS,
                output_cap=PHASE27_GATE_OUTPUT_TOTAL_LIMIT)
            elapsed = round(time.monotonic() - started, 3)
            if result["error"] is not None:
                raise Reject(f"Phase 27 {label} command could not launch: {result['error']}")
            if result["timed_out"]:
                raise Reject(f"Phase 27 {label} command exceeded its fixed timeout")
            if result["overflow"]:
                raise Reject("Phase 27 focused command output exceeded its bounded capture")
            if result["returncode"] != 0:
                raise Reject(f"Phase 27 focused {label} command failed with exit {result['returncode']}")
            entry: dict[str, Any] = {
                "command": display,
                "exit_code": result["returncode"],
                "elapsed_seconds": elapsed,
            }
            for channel in ("stdout", "stderr"):
                raw_path = scratch_root / f"{label}.{channel}.raw"
                raw_path.write_bytes(result[channel])
                raw_output = raw_path.read_bytes()
                sanitized = raw_output.replace(root_bytes, token_bytes)
                result[channel] = b""
                if len(sanitized) > PHASE27_GATE_OUTPUT_LIMIT:
                    raise Reject(f"Phase 27 {label} {channel} output exceeds its size bound")
                path = PHASE27_GATE_OUTPUT_PATHS[f"{label}.{channel}"]
                outputs[path] = sanitized
                entry[channel] = {
                    "path": path,
                    "size_bytes": len(sanitized),
                    "sha256": sha256_bytes(sanitized),
                }
            if label == "ctest":
                log_source = root.joinpath(*pathlib.PurePosixPath(
                    PHASE27_CTEST_LASTTEST_LOG).parts)
                if log_source.is_symlink() or not log_source.is_file():
                    raise Reject("Phase 27 CTest did not produce its LastTest.log file")
                log_stat = log_source.stat()
                if ctest_started_ns is None or log_stat.st_mtime_ns < ctest_started_ns:
                    raise Reject("Phase 27 CTest LastTest.log is stale relative to this invocation")
                if log_stat.st_size > PHASE27_GATE_OUTPUT_LIMIT:
                    raise Reject("Phase 27 CTest LastTest.log exceeds its size bound")
                raw_log_path = scratch_root / "ctest.last_test_log.raw"
                raw_log_path.write_bytes(log_source.read_bytes())
                raw_log = raw_log_path.read_bytes()
                sanitized_log = raw_log.replace(root_bytes, token_bytes)
                log_artifact_path = PHASE27_GATE_OUTPUT_PATHS["ctest.last_test_log"]
                outputs[log_artifact_path] = sanitized_log
                entry["last_test_log"] = {
                    "path": log_artifact_path,
                    "size_bytes": len(sanitized_log),
                    "sha256": sha256_bytes(sanitized_log),
                }
            transcript[label] = entry
        if sum(map(len, outputs.values())) > PHASE27_GATE_OUTPUT_TOTAL_LIMIT:
            raise Reject("Phase 27 gate output artifacts exceed their total size bound")
        expected_tests = phase27_expected_test_names(root, selected)
        ctest_results = phase27_parse_ctest_log(
            outputs[PHASE27_GATE_OUTPUT_PATHS["ctest.last_test_log"]], expected_tests)
        ctest_results["summary"] = phase27_parse_ctest_output(
            outputs[PHASE27_GATE_OUTPUT_PATHS["ctest.stdout"]], len(expected_tests))
        transcript["ctest"].update(ctest_results)
        validate_phase27_gate_transcript(transcript, outputs, expected_tests, selected)

        transcript_raw = (json.dumps(transcript, sort_keys=True, indent=2) + "\n").encode("utf-8")
        if len(transcript_raw) > MAX_EVIDENCE_BYTES:
            raise Reject("Phase 27 gate transcript exceeds its byte bound")
        gate = {
            **transcript,
            "transcript_path": PHASE27_GATE_TRANSCRIPT_PATH,
            "transcript_sha256": sha256_bytes(transcript_raw),
        }
        record = build_phase27_evidence_record(
            root, selected, selected, stage="qualified", focused_gate=gate)
        evidence_raw = phase27_render_evidence_markdown(record).encode("utf-8")
        if len(evidence_raw) > PHASE27_EVIDENCE_FILE_LIMIT:
            raise Reject("Phase 27 evidence Markdown exceeds its size bound")

        for path, raw in outputs.items():
            atomic_json_bytes(root.joinpath(*pathlib.PurePosixPath(path).parts), raw)
        atomic_json_bytes(root.joinpath(*pathlib.PurePosixPath(PHASE27_GATE_TRANSCRIPT_PATH).parts),
                          transcript_raw)
        evidence_path = root.joinpath(*pathlib.PurePosixPath(
            phase27_relative_path(PHASE27_EVIDENCE_REF)).parts)
        atomic_json_bytes(evidence_path, evidence_raw)
        print(f"PASS: Phase 27 gate captured at implementation {selected}; "
              f"CTest {len(expected_tests)}/{len(expected_tests)} passed; "
              f"transcript={PHASE27_GATE_TRANSCRIPT_PATH} sha256={sha256_bytes(transcript_raw)}")
        return 0
    except (Reject, OSError, subprocess.SubprocessError, UnicodeDecodeError) as error:
        print(f"Phase 27 gate capture failed: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1
    finally:
        if scratch is not None:
            scratch.cleanup()


def phase27_evidence_record(markdown_raw: bytes) -> tuple[dict[str, Any], str]:
    if len(markdown_raw) > PHASE27_EVIDENCE_FILE_LIMIT:
        raise Reject("Phase 27 evidence Markdown exceeds its size bound")
    try:
        markdown = markdown_raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("Phase 27 evidence Markdown is not UTF-8") from None
    match = re.search(r"(?ms)^## Machine-checkable Phase 27 evidence record\s*\n```json\n(.*?)\n```\s*\Z", markdown)
    if match is None:
        raise Reject("Phase 27 evidence lacks one final machine-checkable JSON record")
    record = keys(strict_json(match.group(1).encode("utf-8"), "Phase 27 evidence record"),
                  PHASE27_EVIDENCE_KEYS, "Phase 27 evidence record")
    return record, markdown


def phase27_validate_evidence_only_paths(changed: set[str]) -> None:
    if not changed.issubset(PHASE27_EVIDENCE_ONLY_PATHS):
        unexpected = sorted(changed - PHASE27_EVIDENCE_ONLY_PATHS)
        raise Reject(f"Phase 27 evidence revision changes undeclared non-evidence path: {unexpected[0]}")


def phase27_evidence_only_diff(root: pathlib.Path, implementation_revision: str,
                               evidence_revision: str) -> None:
    result = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", implementation_revision, evidence_revision],
        cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=GIT_TIMEOUT_SECONDS, check=False,
    )
    if result.returncode != 0:
        raise Reject("cannot compare immutable Phase 27 implementation/evidence trees")
    try:
        changed = {line.decode("utf-8", errors="strict") for line in result.stdout.splitlines() if line}
    except UnicodeDecodeError:
        raise Reject("Phase 27 evidence tree contains a non-UTF-8 changed path") from None
    phase27_validate_evidence_only_paths(changed)


def validate_phase27_requirements(root: pathlib.Path, rev: str) -> None:
    raw = bounded_git_blob(root, rev, ".planning/REQUIREMENTS.md", MAX_CLOSURE_FILE_BYTES)
    try:
        requirements = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("Phase 27 requirement record is not UTF-8") from None
    for requirement, expected_status in PHASE27_SCOPE["requirement_status"].items():
        if not re.search(rf"(?m)^- \[ \] \*\*{requirement}\*\*:", requirements):
            raise Reject(f"Phase 27 requirement was completed or rewritten: {requirement}")
        if not re.search(rf"(?m)^\| {requirement} \| Phase 27 \| {re.escape(expected_status)} \|$", requirements):
            raise Reject(f"Phase 27 requirement status changed: {requirement}")


def validate_phase27_closure(preclose: bytes, closed: bytes, verification: bytes) -> None:
    original = preclose.decode("utf-8", "strict")
    final = closed.decode("utf-8", "strict")
    for requirement in PHASE27_SCOPE["requirement_status"]:
        previous = re.findall(rf"(?m)^- \[ \] (\*\*{requirement}\*\*:[^\n]+)$", original)
        current = re.findall(rf"(?m)^- \[x\] (\*\*{requirement}\*\*:[^\n]+)$", final)
        status = re.findall(rf"(?m)^\| {requirement} \| Phase 27 \| ([^|]+?) \|$", final)
        if len(previous) != 1 or current != previous or status != ["Complete"]:
            raise Reject(f"Phase 27 closure does not complete the original requirement: {requirement}")
    metadata = verification.decode("utf-8", "strict").split("---", 2)
    if (len(metadata) != 3 or metadata[0] or
            re.findall(r"(?m)^status: (.+)$", metadata[1]) != ["passed"] or
            "  gaps_remaining: []" not in metadata[1].splitlines()):
        raise Reject("Phase 27 closure lacks its committed passing verification")


def phase27_closure_inputs(root: pathlib.Path) -> tuple[bytes, bytes, bytes]:
    before = revision(root, PHASE27_PRE_CLOSE_EVIDENCE_REVISION)
    after = revision(root, PHASE27_CLOSURE_REVISION)
    req_path = ".planning/REQUIREMENTS.md"
    report_path = phase27_relative_path(PHASE27_EVIDENCE_REF)
    if (bounded_git_blob(root, before, report_path, PHASE27_EVIDENCE_FILE_LIMIT) !=
            bounded_git_blob(root, after, report_path, PHASE27_EVIDENCE_FILE_LIMIT)):
        raise Reject("Phase 27 closure changes the original software evidence bytes")
    return (bounded_git_blob(root, before, req_path, MAX_CLOSURE_FILE_BYTES),
            bounded_git_blob(root, after, req_path, MAX_CLOSURE_FILE_BYTES),
            bounded_git_blob(root, after, f"{PHASE27_ARTIFACT_DIRECTORY}/27-VERIFICATION.md",
                             MAX_CLOSURE_FILE_BYTES))


def validate_phase27_evidence_payload(root: pathlib.Path, evidence_revision: str,
                                      record: dict[str, Any], markdown: str) -> dict[str, Any]:
    """Validate immutable Phase 27 source, expectations, results, scope and history."""
    selected = revision(root, evidence_revision)
    if selected != evidence_revision:
        raise Reject("Phase 27 evidence revision must be a full canonical commit ID")
    if type(record.get("schema_version")) is not int or record["schema_version"] != 1:
        raise Reject("unsupported Phase 27 evidence record schema")
    if record["stage"] not in ("implementation", "qualified"):
        raise Reject("unsupported Phase 27 evidence stage")
    implementation = revision(root, record["implementation_revision"])
    if implementation != record["implementation_revision"]:
        raise Reject("Phase 27 implementation revision must be a full canonical commit ID")

    recorded_blobs = keys(record["source_files"], set(PHASE27_BOUND_FILES), "Phase 27 source identities")
    implementation_blobs = phase27_source_files(root, implementation)
    evidence_blobs = phase27_source_files(root, selected)
    for path in PHASE27_BOUND_FILES:
        recorded = digest(recorded_blobs[path], f"Phase 27 source digest for {path}")
        require_phase27_source_blob_identity(path, recorded, implementation_blobs[path])
        require_phase27_source_blob_identity(path, implementation_blobs[path], evidence_blobs[path])

    expectation = keys(record["expectations"], {"ref", "sha256"}, "Phase 27 expectation identity")
    if expectation["ref"] != PHASE27_EXPECTATIONS_REF:
        raise Reject("Phase 27 authored expectation reference changed")
    _expectation_path, implementation_expectations = resolve_phase27_reference(
        root, implementation, PHASE27_EXPECTATIONS_REF, MAX_EVIDENCE_BYTES)
    _expectation_path, evidence_expectations = resolve_phase27_reference(
        root, selected, PHASE27_EXPECTATIONS_REF, MAX_EVIDENCE_BYTES)
    expected_sha = sha256_bytes(implementation_expectations)
    if expectation["sha256"] != expected_sha or evidence_expectations != implementation_expectations:
        raise Reject("Phase 27 authored expectation blob identity differs")

    expected_summaries = phase27_summary_records(root, selected)
    if record["summaries"] != expected_summaries:
        raise Reject("Phase 27 prior summary coverage or source identity changed")
    planned_tests = phase27_expected_test_names(root, selected)
    validate_phase27_control_families(record["control_families"], planned_tests)
    validate_phase27_causal_negatives(record["causal_negatives"])
    validate_phase27_scope(record["scope"])
    validate_phase27_history(record["history"], phase27_history(root))
    validate_phase27_requirements(root, selected)

    phase27_evidence_only_diff(root, implementation, selected)
    if record["stage"] == "implementation":
        if record["focused_gate"] is not None:
            raise Reject("Phase 27 implementation-stage evidence claims an unrun final gate")
    else:
        validate_phase27_gate(root, selected, record["focused_gate"], planned_tests, implementation)

    if markdown != phase27_render_evidence_markdown(record):
        raise Reject("Phase 27 report text differs from its immutable evidence record")
    return {
        "accepted": True,
        "stage": record["stage"],
        "implementation_revision": implementation,
        "source_files": len(PHASE27_BOUND_FILES),
        "summary_count": len(expected_summaries),
        "selected_tests": len(planned_tests),
    }


def check_object_evidence(root: pathlib.Path, rev: str) -> int:
    try:
        selected = revision(root, rev)
        _path, raw = resolve_phase27_reference(root, selected, PHASE27_EVIDENCE_REF,
                                               PHASE27_EVIDENCE_FILE_LIMIT)
        record, markdown = phase27_evidence_record(raw)
        result = validate_phase27_evidence_payload(root, selected, record, markdown)
        print(f"PASS: immutable Phase 27 software evidence is source-bound; stage={result['stage']}, "
              f"source_blobs={result['source_files']}, prior_summaries={result['summary_count']}, "
              f"focused_tests={result['selected_tests']}")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU object evidence rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


class Phase27EvidenceControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = pathlib.Path(__file__).resolve().parents[2]
        cls.revision = revision(cls.root, PHASE27_PRE_CLOSE_EVIDENCE_REVISION)
        cls.record = build_phase27_evidence_record(cls.root, cls.revision, cls.revision)
        cls.markdown = phase27_render_evidence_markdown(cls.record)
        cls.committed_record = None
        cls.committed_transcript = None
        cls.committed_outputs = None
        evidence_path = phase27_relative_path(PHASE27_EVIDENCE_REF)
        committed_raw = bounded_git_blob(cls.root, cls.revision, evidence_path,
                                         PHASE27_EVIDENCE_FILE_LIMIT)
        committed_record, committed_markdown = phase27_evidence_record(committed_raw)
        current_sources = phase27_source_files(cls.root, cls.revision)
        if (committed_record["stage"] == "qualified" and
                committed_record["source_files"] == current_sources):
            validate_phase27_evidence_payload(
                cls.root, cls.revision, committed_record, committed_markdown)
            cls.committed_record = committed_record
            cls.committed_markdown = committed_markdown
            cls.committed_transcript = strict_json(
                bounded_git_blob(cls.root, cls.revision, PHASE27_GATE_TRANSCRIPT_PATH,
                                 MAX_EVIDENCE_BYTES), "Phase 27 gate transcript")
            cls.committed_outputs = {
                path: bounded_git_blob(cls.root, cls.revision, path, PHASE27_GATE_OUTPUT_LIMIT)
                for path in PHASE27_GATE_OUTPUT_PATHS.values()
            }

    def assert_mutation_rejected(self, record: dict[str, Any], diagnostic: str):
        with self.assertRaisesRegex(Reject, re.escape(diagnostic)):
            validate_phase27_evidence_payload(
                self.root, self.revision, record, phase27_render_evidence_markdown(record))

    def test_original_evidence_and_closed_requirements_have_separate_pins(self):
        before, after, verification = phase27_closure_inputs(self.root)
        validate_phase27_requirements(self.root, self.revision)
        validate_phase27_closure(before, after, verification)
        with self.assertRaisesRegex(Reject, "does not complete the original requirement"):
            validate_phase27_closure(before, before, verification)
        with self.assertRaisesRegex(Reject, "lacks its committed passing verification"):
            validate_phase27_closure(before, after, verification.replace(b"status: passed", b"status: gaps_found", 1))

    def test_changed_source_blob_is_rejected_with_path_diagnostic(self):
        record = copy.deepcopy(self.record)
        record["source_files"]["src/core/gabbaboy.c"] = "0" * 64
        self.assert_mutation_rejected(
            record, "Phase 27 source blob identity differs: src/core/gabbaboy.c")

    def test_wrong_expectations_are_rejected(self):
        record = copy.deepcopy(self.record)
        record["expectations"]["sha256"] = "0" * 64
        self.assert_mutation_rejected(record, "Phase 27 authored expectation blob identity differs")

    def test_missing_causal_negative_is_rejected(self):
        record = copy.deepcopy(self.record)
        record["causal_negatives"] = [item for item in record["causal_negatives"]
                                     if item["id"] != "wrong_source"]
        self.assert_mutation_rejected(
            record, "Phase 27 evidence lacks required causal negative: wrong_source")

    def test_ineffective_causal_negative_is_rejected(self):
        record = copy.deepcopy(self.record)
        record["causal_negatives"][0]["outcome"] = "accepted"
        self.assert_mutation_rejected(
            record, "Phase 27 causal negative did not reject as declared: wrong_source")

    def test_hardware_claim_is_rejected(self):
        record = copy.deepcopy(self.record)
        record["scope"]["hardware_equivalent"] = True
        self.assert_mutation_rejected(
            record, "Phase 27 hardware measurement or equivalence claim is forbidden")

    def test_mealybug_image_claim_is_rejected(self):
        record = copy.deepcopy(self.record)
        record["scope"]["mealybug_images_admitted"] = True
        self.assert_mutation_rejected(
            record, "Phase 27 historical Mealybug image evidence was promoted")

    def test_broadened_ordinary_scope_is_rejected(self):
        record = copy.deepcopy(self.record)
        record["scope"]["supported"].append("complex WX toggles are hardware-qualified")
        self.assert_mutation_rejected(
            record, "Phase 27 ordinary-window/object scope is broadened or altered")

    def test_exact_post_implementation_bookkeeping_paths_are_allowlisted(self):
        expected_paths = {
            f"{PHASE27_ARTIFACT_DIRECTORY}/27-REVIEW.md",
            f"{PHASE27_ARTIFACT_DIRECTORY}/27-REVIEW-FIX.md",
            f"{PHASE27_ARTIFACT_DIRECTORY}/27-REVIEW-DISPOSITION.md",
            f"{PHASE27_ARTIFACT_DIRECTORY}/27-SECURITY.md",
            f"{PHASE27_ARTIFACT_DIRECTORY}/27-UAT.md",
        }
        self.assertEqual(PHASE27_POST_IMPLEMENTATION_BOOKKEEPING_PATHS, expected_paths)
        for path in sorted(expected_paths):
            with self.subTest(path=path):
                phase27_validate_evidence_only_paths({path})
        for path in ("src/core/gabbaboy.c",
                     f"{PHASE27_ARTIFACT_DIRECTORY}/27-08-PLAN.md",
                     f"{PHASE27_ARTIFACT_DIRECTORY}/27-UNRELATED-NOTE.md"):
            with self.subTest(path=path), self.assertRaisesRegex(
                    Reject, "undeclared non-evidence path"):
                phase27_validate_evidence_only_paths({path})

    def test_changed_historical_denominator_is_rejected(self):
        record = copy.deepcopy(self.record)
        record["history"]["phase25"]["passed"] = 1
        self.assert_mutation_rejected(
            record, "Phase 27 historical Mooneye denominator or outcomes changed")

    def test_missing_new_state_controls_are_rejected(self):
        record = copy.deepcopy(self.record)
        record["control_families"]["new_state"].remove("state_object_tracer")
        self.assert_mutation_rejected(
            record, "Phase 27 evidence lacks new-state continuation controls")

    def test_changed_summary_coverage_is_rejected(self):
        record = copy.deepcopy(self.record)
        record["summaries"][0]["sha256"] = "0" * 64
        self.assert_mutation_rejected(
            record, "Phase 27 prior summary coverage or source identity changed")

    def test_changed_phase26_identity_is_rejected(self):
        record = copy.deepcopy(self.record)
        record["history"]["phase26"]["evidence_sha256"] = "0" * 64
        self.assert_mutation_rejected(
            record, "Phase 27 exact Phase 25/26 historical identities changed")

    def test_untouched_implementation_record_passes(self):
        markdown = phase27_render_evidence_markdown(self.record)
        record, markdown = phase27_evidence_record(markdown.encode("utf-8"))
        result = validate_phase27_evidence_payload(
            self.root, self.revision, record, markdown)
        self.assertEqual(result["stage"], "implementation")

    def test_ctest_parser_rejects_fabricated_summary_and_names(self):
        expected = ["control_alpha", "control_beta"]
        def entry(position: int, name: str, result: str = "Passed") -> str:
            return (
                f"{position}/1993 Testing: {name}\n"
                f"{position}/1993 Test: {name}\n"
                f"Command: \"@PROJECT_ROOT@/build/tests/test_control\"\n"
                "Directory: @PROJECT_ROOT@/build/tests\n"
                f"\"{name}\" start time: Dec 05 14:08 EST\n"
                "Output:\n----------------------------------------------------------\n"
                "<end of output>\nTest time =   0.01 sec\n"
                "----------------------------------------------------------\n"
                f"Test {result}.\n\"{name}\" end time: Dec 05 14:08 EST\n"
                f"\"{name}\" time elapsed: 00:00:00\n"
                "----------------------------------------------------------\n"
            )

        first = entry(401, "control_alpha")
        second = entry(402, "control_beta")
        log = ("Start testing: Dec 05 14:08 EST\n----------------------------------------------------------\n" +
               first + second + "End testing: Dec 05 14:08 EST\n")
        parsed = phase27_parse_ctest_log(log.encode("utf-8"), expected)
        self.assertEqual(parsed["selected_tests"], expected)
        self.assertEqual(parsed["passed_tests"], expected)
        output = b"100% tests passed out of 2\n"
        self.assertEqual(phase27_parse_ctest_output(output, len(expected)),
                         "100% tests passed out of 2")
        with self.assertRaisesRegex(Reject, "does not show every selected test passing"):
            phase27_parse_ctest_log(("Start testing: Dec 05 14:08 EST\n" + first +
                                     entry(402, "control_beta", "Failed") +
                                     "End testing: Dec 05 14:08 EST\n").encode("utf-8"), expected)
        with self.assertRaisesRegex(Reject, "success summary does not match the selected count"):
            phase27_parse_ctest_output(b"100% tests passed out of 0\n", len(expected))
        with self.assertRaisesRegex(Reject, "selected results differ from the planned inventory"):
            phase27_parse_ctest_log(log.replace("control_beta", "control_forged").encode("utf-8"), expected)
        with self.assertRaisesRegex(Reject, "selected results differ from the planned inventory"):
            phase27_parse_ctest_log(("Start testing: Dec 05 14:08 EST\n" + first +
                                     "End testing: Dec 05 14:08 EST\n").encode("utf-8"), expected)
        with self.assertRaisesRegex(Reject, "selected results differ from the planned inventory"):
            phase27_parse_ctest_log(log.replace("402/1993", "401/1993").encode("utf-8"), expected)

    def test_real_qualified_transcript_passes_and_forged_fields_fail(self):
        if self.committed_record is None:
            self.skipTest("no qualified transcript is committed at this implementation head")
        gate = self.committed_record["focused_gate"]
        expected = phase27_expected_test_names(self.root, self.revision)
        validate_phase27_gate_transcript(
            self.committed_transcript, self.committed_outputs, expected,
            gate["tested_revision"])

        forged_digest = copy.deepcopy(self.committed_transcript)
        forged_digest["ctest"]["last_test_log"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(Reject, "LastTest.log hash differs from its committed artifact"):
            validate_phase27_gate_transcript(
                forged_digest, self.committed_outputs, expected, gate["tested_revision"])

        forged_summary = copy.deepcopy(self.committed_transcript)
        forged_summary["ctest"]["summary"] = "100% tests passed out of 0"
        with self.assertRaisesRegex(Reject, "transcript fields differ from parsed output"):
            validate_phase27_gate_transcript(
                forged_summary, self.committed_outputs, expected, gate["tested_revision"])

        forged_name = copy.deepcopy(self.committed_transcript)
        forged_name["ctest"]["passed_tests"][0] = "fabricated_test"
        with self.assertRaisesRegex(Reject, "transcript fields differ from parsed output"):
            validate_phase27_gate_transcript(
                forged_name, self.committed_outputs, expected, gate["tested_revision"])


def self_test_object_evidence() -> int:
    try:
        root = pathlib.Path(__file__).resolve().parents[2]
        selected = revision(root, PHASE27_PRE_CLOSE_EVIDENCE_REVISION)
        record = build_phase27_evidence_record(root, selected, selected)
        validate_phase27_evidence_payload(root, selected, record,
                                          phase27_render_evidence_markdown(record))
        print("PASS: immutable Phase 27 evidence source/scope baseline")
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(Phase27EvidenceControls)
        result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
        return 0 if result.wasSuccessful() else 1
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU object evidence self-test rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


def snapshot_evidence_candidate(source_root: pathlib.Path, destination: pathlib.Path,
                                planning_revision: str | None = None) -> str:
    source_root = source_root.resolve(strict=True)
    planning_inputs: dict[str, bytes] = {}
    if planning_revision is None:
        baseline_path = working_phase_path(source_root, PHASE25_SLUG, "25-BASELINE.json")
        evidence_path = working_phase_path(source_root, PHASE25_SLUG, "25-EVIDENCE.md")
        evidence_raw = candidate_file_bytes(source_root, evidence_path, MAX_EVIDENCE_BYTES)
    else:
        planned = revision(source_root, planning_revision)
        baseline_path = committed_phase_path(source_root, planned, PHASE25_SLUG, "25-BASELINE.json")
        evidence_path = committed_phase_path(source_root, planned, PHASE25_SLUG, "25-EVIDENCE.md")
        evidence_raw = bounded_git_blob(source_root, planned, evidence_path, MAX_EVIDENCE_BYTES)
        planning_inputs[baseline_path] = bounded_git_blob(source_root, planned, baseline_path, MAX_LEDGER_BYTES)
        planning_inputs[evidence_path] = evidence_raw
    record, _markdown = evidence_record(evidence_raw)
    source_rev = text(record["implementation_revision"], "implementation revision", limit=40)
    paths = set(SOURCE_CANDIDATE_FILES) | ALL_ADMITTED_CANDIDATE_FILES | set(EXECUTION_CONTROL_FILES)
    paths |= set(EVIDENCE_CANDIDATE_FILES) - {PHASE25_BASELINE_PATH, PHASE25_EVIDENCE_PATH}
    paths |= {baseline_path, evidence_path}
    limits = {
        MANIFEST_PATH: MAX_MANIFEST_BYTES, SOURCES_PATH: MAX_SOURCES_BYTES,
        NOTICES_PATH: MAX_NOTICES_BYTES, LICENSE_PATH: LICENSE_SIZE,
        LEGACY_MANIFEST_PATH: MAX_LEGACY_MANIFEST_BYTES,
        FONT_SOURCE_PATH: 4096, FONT_NOTICE_PATH: 4096,
        baseline_path: MAX_LEDGER_BYTES, evidence_path: MAX_EVIDENCE_BYTES,
        PPU_CORPUS_DOC_PATH: MAX_EVIDENCE_BYTES, "tests/scripts/verify-ppu-fixtures.py": MAX_CLOSURE_FILE_BYTES,
    }
    files: dict[str, bytes] = {}
    total = 0
    for relative in sorted(paths):
        limit = limits.get(relative, MAX_ROM_BYTES if relative in ACTIVE_PAYLOAD_FILES else MAX_CLOSURE_FILE_BYTES)
        data = planning_inputs.get(relative)
        if data is None:
            data = candidate_file_bytes(source_root, relative, limit)
        total += len(data)
        if total > MAX_CLOSURE_TOTAL_BYTES:
            raise Reject("evidence candidate snapshot exceeds the total byte bound")
        files[relative] = data
    destination.mkdir(parents=True, exist_ok=True)
    git_run(destination, "init", "--quiet", env=fixture_env())
    git_run(destination, "fetch", "--quiet", "--no-tags", str(source_root), source_rev, env=fixture_env())
    for relative, data in files.items():
        target = destination.joinpath(*pathlib.PurePosixPath(relative).parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    git_run(destination, "add", "--", *sorted(files), env=fixture_env())
    git_run(destination, "commit", "--quiet", "-m", "candidate PPU evidence", env=fixture_env())
    return git_run(destination, "rev-parse", "HEAD", env=fixture_env()).stdout.decode().strip()


def self_test_evidence(candidate_root: pathlib.Path, planning_revision: str | None = None) -> int:
    try:
        with tempfile.TemporaryDirectory(prefix="gabbaboy-gb25-evidence-candidate-") as temporary:
            candidate = pathlib.Path(temporary) / "candidate"
            candidate_rev = snapshot_evidence_candidate(candidate_root, candidate, planning_revision)
            result = run_cli(candidate, "--check-evidence", "--rev", candidate_rev, timeout=30)
            if result.returncode != 0:
                detail = (result.stdout + result.stderr).decode("utf-8", "replace")[:MAX_REASON_CHARS]
                raise Reject(f"current committed evidence candidate failed its immutable check: {detail}")
        print("PASS: current allowlisted evidence candidate validates from an isolated commit")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU evidence self-test rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


def self_test_baseline_evidence(candidate_root: pathlib.Path, planning_revision: str | None = None) -> int:
    try:
        with tempfile.TemporaryDirectory(prefix="gabbaboy-gb25-baseline-controls-") as temporary:
            candidate = pathlib.Path(temporary) / "candidate"
            candidate_rev = snapshot_evidence_candidate(candidate_root, candidate, planning_revision)
            baseline = bounded_phase_git_blob(candidate, candidate_rev, PHASE25_SLUG, "25-BASELINE.json", MAX_LEDGER_BYTES)
            evidence = bounded_phase_git_blob(candidate, candidate_rev, PHASE25_SLUG, "25-EVIDENCE.md", MAX_EVIDENCE_BYTES)
            docs = bounded_git_blob(candidate, candidate_rev, PPU_CORPUS_DOC_PATH, MAX_EVIDENCE_BYTES)
            sources = bounded_git_blob(candidate, candidate_rev, SOURCES_PATH, MAX_SOURCES_BYTES)
            positive = validate_evidence_payload(candidate, candidate_rev, baseline, evidence, docs, sources)
            if positive["counts"] != {"required": 4, "eligible": 4, "executed": 4,
                                      "passed": 0, "excluded": 5}:
                raise Reject("honest non-pass causal control fixture changed")

            baseline_mutations: list[tuple[str, Any]] = []
            report = strict_json(baseline, "baseline control fixture")
            changed = copy.deepcopy(report)
            changed["project_revision"] = "0" * 40
            baseline_mutations.append(("identity", changed))
            changed = copy.deepcopy(report)
            changed["counts"]["executed"] = 3
            baseline_mutations.append(("count", changed))
            changed = copy.deepcopy(report)
            changed["counts"]["executed"] = False
            baseline_mutations.append(("boolean count", changed))
            changed = copy.deepcopy(report)
            changed["cases"][0]["outcome"] = "pass"
            baseline_mutations.append(("outcome", changed))
            changed = copy.deepcopy(report)
            changed["cases"][0]["oracle_class"] = "image_oracle"
            baseline_mutations.append(("oracle class", changed))
            changed = copy.deepcopy(report)
            changed["excluded"][0]["eligible"] = True
            baseline_mutations.append(("excluded promotion", changed))
            for label, mutated in baseline_mutations:
                mutated_raw = (json.dumps(mutated, sort_keys=True, indent=2) + "\n").encode("utf-8")
                try:
                    validate_evidence_payload(candidate, candidate_rev, mutated_raw, evidence, docs, sources)
                except Reject:
                    continue
                raise Reject(f"evidence checker accepted causal baseline mutation: {label}")

            record, markdown = evidence_record(evidence)
            evidence_mutations = []
            changed_record = copy.deepcopy(record)
            changed_record["implementation_revision"] = "0" * 40
            evidence_mutations.append(("evidence identity", changed_record))
            changed_record = copy.deepcopy(record)
            changed_record["counts"]["passed"] = 4
            evidence_mutations.append(("evidence count", changed_record))
            changed_record = copy.deepcopy(record)
            changed_record["counts"]["passed"] = False
            evidence_mutations.append(("boolean evidence count", changed_record))
            changed_record = copy.deepcopy(record)
            changed_record["result_claim"] = "complete_all_pass_observation"
            evidence_mutations.append(("evidence claim", changed_record))
            changed_record = copy.deepcopy(record)
            changed_record["raw_run_exit_status"] = 0
            evidence_mutations.append(("raw process status", changed_record))
            for label, mutated in evidence_mutations:
                encoded = (json.dumps(mutated, sort_keys=True, indent=2) + "\n").encode("utf-8")
                mutated_markdown = re.sub(
                    r"(?ms)(^## Machine-checkable evidence record\s*\n```json\n).*?(\n```\s*$)",
                    lambda match: match.group(1) + encoded.decode("utf-8").rstrip() + match.group(2),
                    markdown,
                ).encode("utf-8")
                try:
                    validate_evidence_payload(candidate, candidate_rev, baseline, mutated_markdown, docs, sources)
                except Reject:
                    continue
                raise Reject(f"evidence checker accepted causal evidence mutation: {label}")
            mutated_claim = evidence.replace(b"with zero passes.", b"with four passes.", 1)
            try:
                validate_evidence_payload(candidate, candidate_rev, baseline, mutated_claim, docs, sources)
            except Reject:
                pass
            else:
                raise Reject("evidence checker accepted a contradictory human-readable claim")
        print("PASS: valid non-pass baseline accepted; identity, count, outcome, oracle, exclusion, status, and claim mutations rejected")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU baseline evidence controls failed: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


def synthetic_runner_rom(signature: list[int]) -> bytes:
    rom = bytearray(32768)
    rom[0x100:0x103] = bytes((0xC3, 0x50, 0x01))
    rom[0x134] = 0xE7
    program = bytearray()
    for opcode, value in zip((0x06, 0x0E, 0x16, 0x1E, 0x26, 0x2E), signature):
        program.extend((opcode, value))
    program.extend((0x40, 0x18, 0xFE))
    rom[0x150:0x150 + len(program)] = program
    checksum = 0
    for index in range(0x134, 0x14D):
        checksum = (checksum - rom[index] - 1) & 0xFF
    rom[0x14D] = checksum
    return bytes(rom)


def self_test_runner_tracer(runner_path: pathlib.Path) -> int:
    try:
        with tempfile.TemporaryDirectory(prefix="gabbaboy-gb25-tracer-") as temporary:
            temp = pathlib.Path(temporary)
            runner, _sha, _size = runner_snapshot(runner_path, temp)
            pass_rom = temp / "owned-pass.gb"
            pass_rom.write_bytes(synthetic_runner_rom(PASS_SIGNATURE))
            passed = bounded_runner_child(runner, EXPECTED_IDS[0], pass_rom, SOURCE_WALL_SECONDS)
            if (passed["outcome"], passed["executed"], passed["registers"]) != ("pass", True, PASS_SIGNATURE):
                raise Reject(f"owned full-signature guest did not pass: {passed['reason']}")
            fail_rom = temp / "owned-fail.gb"
            fail_rom.write_bytes(synthetic_runner_rom(FAIL_SIGNATURE))
            failed = bounded_runner_child(runner, EXPECTED_IDS[0], fail_rom, SOURCE_WALL_SECONDS)
            if (failed["outcome"], failed["executed"], failed["registers"]) != ("fail", True, FAIL_SIGNATURE):
                raise Reject(f"owned failure-signature guest was not reported as fail: {failed['reason']}")
        print("PASS: owned synthetic DMG guest passes only on the full register signature; changed signature fails")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"Runner tracer control failed: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


def synthetic_loop_rom() -> bytes:
    rom = bytearray(32768)
    rom[0x100:0x103] = bytes((0xC3, 0x50, 0x01))
    rom[0x134] = 0xE7
    rom[0x150:0x153] = bytes((0xC3, 0x50, 0x01))
    checksum = 0
    for index in range(0x134, 0x14D):
        checksum = (checksum - rom[index] - 1) & 0xFF
    rom[0x14D] = checksum
    return bytes(rom)


def synthetic_execution_repository(source_root: pathlib.Path, destination: pathlib.Path,
                                   *, modes: dict[str, str] | None = None,
                                   wrong_model_id: str | None = None,
                                   missing_rom_id: str | None = None,
                                   malformed_manifest: bool = False) -> tuple[pathlib.Path, str]:
    modes = modes or {}
    limits = {
        MANIFEST_PATH: MAX_MANIFEST_BYTES,
        SOURCES_PATH: MAX_SOURCES_BYTES,
        NOTICES_PATH: MAX_NOTICES_BYTES,
        LICENSE_PATH: LICENSE_SIZE,
        LEGACY_MANIFEST_PATH: MAX_LEGACY_MANIFEST_BYTES,
        FONT_SOURCE_PATH: 4096,
        FONT_NOTICE_PATH: 4096,
    }
    files = {relative: candidate_file_bytes(source_root, relative, limit)
             for relative, limit in limits.items()}
    files.update({relative: candidate_file_bytes(source_root, relative, MAX_CLOSURE_FILE_BYTES)
                  for relative in EXECUTION_CONTROL_FILES})
    manifest = strict_json(files[MANIFEST_PATH], "synthetic execution manifest")
    for case, expected in zip(manifest["inventory"], INVENTORY):
        case_id = expected[0]
        payload = case["qualification"]["payload"]
        rom_path, _reference = fixed_payload_paths(expected)
        mode = modes.get(case_id, "pass")
        if mode == "pass":
            rom = synthetic_runner_rom(PASS_SIGNATURE)
        elif mode == "changed":
            rom = synthetic_runner_rom([3, 5, 8, 13, 21, 35])
        elif mode == "fail":
            rom = synthetic_runner_rom(FAIL_SIGNATURE)
        elif mode == "loop":
            rom = synthetic_loop_rom()
        else:
            raise Reject(f"unknown synthetic guest mode: {mode}")
        payload.update({"status": "admitted", "rom_path": rom_path,
                        "rom_size_bytes": len(rom), "rom_sha256": sha256_bytes(rom),
                        "reference_path": None, "reference_size_bytes": None,
                        "reference_sha256": None})
        case["eligibility"] = {"status": "eligible", "reason": ADMITTED_ELIGIBILITY_REASON}
        if case_id == wrong_model_id:
            case["expected_model"] = "DMG-CPU-A"
        if case_id != missing_rom_id:
            files[rom_path] = rom
    if malformed_manifest:
        manifest["unexpected"] = "unknown schema field"
    files[MANIFEST_PATH] = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode("utf-8")
    return destination, commit_candidate_snapshot(destination, files)


def checked_control_report(report_path: pathlib.Path, label: str) -> dict[str, Any]:
    try:
        raw = candidate_file_bytes(report_path.parent.resolve(strict=True), report_path.name, MAX_LEDGER_BYTES)
        report = json.loads(raw.decode("utf-8", errors="strict"),
                            object_pairs_hook=unique_pairs, parse_constant=reject_constant)
    except (Reject, OSError, UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError) as error:
        raise Reject(f"{label}: production runner did not write a strict bounded ledger: {error}") from None
    if not isinstance(report, dict) or set(report) != REPORT_KEYS:
        raise Reject(f"{label}: report schema is incomplete")
    rows = report.get("cases")
    excluded = report.get("excluded")
    if (not isinstance(rows, list) or len(rows) != 4 or
            any(not isinstance(row, dict) for row in rows) or
            [row.get("id") for row in rows] != list(EXPECTED_IDS)):
        raise Reject(f"{label}: report lost or reordered an active identity")
    if (not isinstance(excluded, list) or len(excluded) != 5 or
            any(not isinstance(row, dict) for row in excluded) or
            [row.get("id") for row in excluded] != list(EXPECTED_EXCLUDED_IDS)):
        raise Reject(f"{label}: report lost or reordered an excluded identity")
    if any(row.get("eligible") is not False or row.get("executed") is not False for row in excluded):
        raise Reject(f"{label}: an excluded identity was promoted or executed")
    derived = {"required": 4, "eligible": sum(row.get("eligible") is True for row in rows),
               "executed": sum(row.get("executed") is True for row in rows),
               "passed": sum(row.get("outcome") == "pass" for row in rows), "excluded": 5}
    if report.get("counts") != derived:
        raise Reject(f"{label}: totals do not derive from the complete fixed rows")
    return report


def run_execution_case(source_root: pathlib.Path, workspace: pathlib.Path, runner: pathlib.Path,
                       label: str, *, modes: dict[str, str] | None = None,
                       wrong_model_id: str | None = None, missing_rom_id: str | None = None,
                       malformed_manifest: bool = False, expected_exit: int,
                       expected_outcomes: dict[str, str]) -> dict[str, Any]:
    candidate, rev = synthetic_execution_repository(
        source_root, workspace / f"repo-{label}", modes=modes,
        wrong_model_id=wrong_model_id, missing_rom_id=missing_rom_id,
        malformed_manifest=malformed_manifest)
    report_path = workspace / f"{label}.report.json"
    result = run_cli(candidate, "--run", "--rev", rev, "--runner", str(runner),
                     "--report", str(report_path), timeout=60)
    if result.returncode != expected_exit:
        detail = (result.stdout + result.stderr).decode("utf-8", "replace")[:300]
        raise Reject(f"{label}: production --run returned {result.returncode}, expected {expected_exit}: {detail}")
    report = checked_control_report(report_path, label)
    actual_outcomes = {row["id"]: row["outcome"] for row in report["cases"]}
    if actual_outcomes != expected_outcomes:
        raise Reject(f"{label}: outcomes differ from the causal control: {actual_outcomes}")
    return report


def self_test_outcomes(runner_path: pathlib.Path) -> int:
    try:
        with tempfile.TemporaryDirectory(prefix="gabbaboy-gb25-25-03-outcomes-") as temporary:
            workspace = pathlib.Path(temporary)
            runner, _sha, _size = runner_snapshot(runner_path, workspace)
            source_root = pathlib.Path(__file__).resolve().parents[2]
            first = EXPECTED_IDS[0]
            pass_report = run_execution_case(
                source_root, workspace, runner, "pass", expected_exit=0,
                expected_outcomes={case_id: "pass" for case_id in EXPECTED_IDS})
            if pass_report["counts"] != {"required": 4, "eligible": 4, "executed": 4,
                                          "passed": 4, "excluded": 5}:
                raise Reject("known-pass control did not pass exactly four active cases")

            pass_others = {case_id: "pass" for case_id in EXPECTED_IDS[1:]}
            changed = run_execution_case(
                source_root, workspace, runner, "changed-signature", modes={first: "changed"},
                expected_exit=1, expected_outcomes={first: "fail", **pass_others})
            if changed["counts"] != {"required": 4, "eligible": 4, "executed": 4,
                                     "passed": 3, "excluded": 5}:
                raise Reject("changed signature did not preserve all four eligible execution rows")
            explicit = run_execution_case(
                source_root, workspace, runner, "explicit-failure", modes={first: "fail"},
                expected_exit=1, expected_outcomes={first: "fail", **pass_others})
            if explicit["counts"]["passed"] != 3:
                raise Reject("explicit guest failure did not preserve the remaining passing rows")

            run_execution_case(
                source_root, workspace, runner, "malformed-metadata", malformed_manifest=True,
                expected_exit=1, expected_outcomes={case_id: "invalid" for case_id in EXPECTED_IDS})
            run_execution_case(
                source_root, workspace, runner, "wrong-model", wrong_model_id=first,
                expected_exit=1,
                expected_outcomes={first: "wrong_model", **{case_id: "invalid" for case_id in EXPECTED_IDS[1:]}})
            missing = run_execution_case(
                source_root, workspace, runner, "missing-rom", missing_rom_id=first,
                expected_exit=1,
                expected_outcomes={first: "missing", **{case_id: "invalid" for case_id in EXPECTED_IDS[1:]}})
            if missing["counts"] != {"required": 4, "eligible": 3, "executed": 0,
                                     "passed": 0, "excluded": 5}:
                raise Reject("missing ROM control shrank the denominator or lost an identity")
            loop = run_execution_case(
                source_root, workspace, runner, "emulated-timeout", modes={first: "loop"},
                expected_exit=1,
                expected_outcomes={first: "timeout", **pass_others})
            if loop["counts"] != {"required": 4, "eligible": 4, "executed": 4,
                                  "passed": 3, "excluded": 5}:
                raise Reject("emulated-timeout control did not preserve all four execution rows")

            hanging = workspace / "hanging-child.py"
            hanging.write_text("#!/usr/bin/env python3\nimport time\nprint('{\\\"event\\\":\\\"entered\\\"}', flush=True)\ntime.sleep(30)\n",
                               encoding="utf-8")
            hanging.chmod(0o700)
            rom = workspace / "timeout-control.gb"
            rom.write_bytes(synthetic_runner_rom(PASS_SIGNATURE))
            wall = bounded_runner_child(runner=hanging, case_id=first, rom_path=rom,
                                        wall_seconds=1)
            if (wall["outcome"], wall["executed"], wall.get("child_reaped")) != ("timeout", True, True):
                raise Reject(f"parent wall timeout did not kill/reap its child: {wall['reason']}")
        print("PASS: production PPU reports distinguish all six outcomes, preserve four active/five excluded identities, and reap a wall-timeout child")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU outcome controls failed: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


def synthetic_pass_report(source_root: pathlib.Path, workspace: pathlib.Path) -> tuple[pathlib.Path, str, dict[str, Any], pathlib.Path]:
    candidate, rev = synthetic_execution_repository(source_root, workspace / "protocol-repo")
    manifest, audited, manifest_raw = admission_snapshot(candidate, rev)
    manifest_sha = sha256_bytes(manifest_raw)
    core_sha = committed_digest(candidate, rev, CORE_INPUTS)
    config_sha = committed_digest(candidate, rev, BUILD_INPUTS)
    synthetic_runner = b"synthetic parser-control runner identity\n"
    runner_sha = sha256_bytes(synthetic_runner)
    rows = []
    for index, case in enumerate(audited):
        case["core_revision"] = rev
        case["rom_sha256"] = manifest["inventory"][index]["qualification"]["payload"]["rom_sha256"]
        row = empty_execution_row(case, manifest_sha, core_sha, config_sha,
                                  runner_sha, len(synthetic_runner), "pass",
                                  "synthetic parser fixture only", eligible=True)
        row.update(executed=True, consumed_half_dots=8, registers=list(PASS_SIGNATURE))
        rows.append(row)
    excluded = [{"id": case_id, "eligible": False, "executed": False}
                for case_id in EXPECTED_EXCLUDED_IDS]
    report = {
        "schema_version": 1, "project_revision": rev,
        "source_revision": MOONEYE_COMMIT, "manifest_sha256": manifest_sha,
        "core": {"revision": rev, "source_sha256": core_sha},
        "build": {"target": "test_ppu_corpus", "language": "C17",
                  "configuration_sha256": config_sha, "runner_sha256": runner_sha,
                  "runner_size_bytes": len(synthetic_runner)},
        "cases": rows, "excluded": excluded,
        "counts": {"required": 4, "eligible": 4, "executed": 4, "passed": 4, "excluded": 5},
    }
    report_path = workspace / "parser-control-report.json"
    atomic_bounded_json(report_path, report)
    return candidate, rev, report, report_path


def assert_report_rejected(root: pathlib.Path, rev: str, report_path: pathlib.Path, label: str) -> None:
    result = run_cli(root, "--check-report", "--rev", rev, "--report", str(report_path))
    if result.returncode == 0:
        raise Reject(f"protocol report control {label} was accepted")


def self_test_protocol_parser(source_root: pathlib.Path, workspace: pathlib.Path) -> None:
    candidate, rev, _report, report_path = synthetic_pass_report(source_root, workspace)
    baseline = report_path.read_bytes()
    accepted = run_cli(candidate, "--check-report", "--rev", rev, "--report", str(report_path))
    if accepted.returncode != 0:
        raise Reject("strict parser rejected its complete synthetic positive report")

    mutations: list[tuple[str, bytes]] = [
        ("duplicate-key", baseline.replace(b"{\n", b'{\n  "schema_version": 1,\n', 1)),
        ("non-finite", baseline.replace(b'"passed": 4', b'"passed": NaN', 1)),
        ("truncated", baseline[:-2]),
        ("excessive-depth", b"[" * 1200 + b"0" + b"]" * 1200),
        ("oversized", baseline + b" " * (MAX_LEDGER_BYTES + 1)),
    ]
    for label, raw in mutations:
        report_path.write_bytes(raw)
        assert_report_rejected(candidate, rev, report_path, label)
    print("PASS: duplicate-key, non-finite, truncated, deeply nested and oversized ledgers are rejected")


def self_test_protocol_reports(source_root: pathlib.Path, workspace: pathlib.Path) -> None:
    candidate, rev, baseline_report, report_path = synthetic_pass_report(source_root, workspace)
    baseline_raw = report_path.read_bytes()

    def reject_mutation(label: str, mutate) -> None:
        report = copy.deepcopy(baseline_report)
        mutate(report)
        report_path.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        assert_report_rejected(candidate, rev, report_path, label)

    reject_mutation("unknown-field", lambda report: report.update(unexpected=True))
    reject_mutation("stale-source-revision", lambda report: report.update(source_revision="0" * 40))
    reject_mutation("duplicate-active-id", lambda report: report["cases"][1].update(id=EXPECTED_IDS[0]))
    reject_mutation("unknown-active-id", lambda report: report["cases"][0].update(id="unknown"))
    reject_mutation("omitted-active-id", lambda report: report["cases"].pop())
    reject_mutation("forged-count", lambda report: report["counts"].update(passed=3))
    reject_mutation("zero-active-denominator", lambda report: (
        [row.update(eligible=False) for row in report["cases"]],
        report.update(counts={"required": 4, "eligible": 0, "executed": 4, "passed": 4, "excluded": 5})))
    reject_mutation("promoted-exclusion", lambda report: report["excluded"][0].update(eligible=True))
    reject_mutation("omitted-exclusion", lambda report: report["excluded"].pop())
    reject_mutation("duplicate-excluded-id", lambda report: report["excluded"][1].update(id=EXPECTED_EXCLUDED_IDS[0]))
    reject_mutation("altered-oracle", lambda report: report["cases"][0].update(oracle_class="software_observation"))
    reject_mutation("stale-rom-digest", lambda report: report["cases"][0].update(rom_sha256="f" * 64))
    reject_mutation("pass-not-executed", lambda report: report["cases"][0].update(executed=False))
    reject_mutation("unadmitted-execution", lambda report: report["cases"][0].update(eligible=False))
    reject_mutation("excluded-executed", lambda report: report["excluded"][0].update(executed=True))

    report_path.write_bytes(baseline_raw)
    for option in ("--case", "--skip", "--filter"):
        result = run_cli(candidate, "--check-report", "--rev", rev, "--report", str(report_path),
                         option, EXPECTED_IDS[0])
        if result.returncode == 0:
            raise Reject(f"protocol runner unexpectedly accepted denominator-shrinking option {option}")

    sentinel = workspace / "atomic-report.json"
    sentinel.write_bytes(b"previous report bytes\n")
    try:
        with mock.patch("os.replace", side_effect=OSError("injected pre-publication failure")):
            atomic_json_bytes(sentinel, b'{"new":true}\n')
    except OSError:
        pass
    else:
        raise Reject("atomic publication fault injection did not fail")
    if sentinel.read_bytes() != b"previous report bytes\n":
        raise Reject("atomic publication failure replaced the prior report")
    if list(workspace.glob(".atomic-report.json.*")):
        raise Reject("atomic publication failure left a temporary report")

    missing_runner = workspace / "does-not-exist-runner"
    launch = run_cli(candidate, "--run", "--rev", rev, "--runner", str(missing_runner),
                     "--report", str(workspace / "launch-error.json"), timeout=60)
    launch_report = checked_control_report(workspace / "launch-error.json", "launch-error")
    if launch.returncode == 0 or [row["outcome"] for row in launch_report["cases"]] != ["invalid"] * 4:
        raise Reject("runner launch error did not produce a complete four-row invalid ledger")

    malformed_runner = workspace / "malformed-runner.py"
    malformed_runner.write_text(
        "#!/usr/bin/env python3\nimport sys\nprint('{\\\"event\\\":\\\"entered\\\"}')\nprint('{not-json}')\nsys.exit(1)\n",
        encoding="utf-8")
    malformed_runner.chmod(0o700)
    parse_path = workspace / "runner-parse-error.json"
    parse_result = run_cli(candidate, "--run", "--rev", rev, "--runner", str(malformed_runner),
                           "--report", str(parse_path), timeout=60)
    parse_report = checked_control_report(parse_path, "runner-parse-error")
    if (parse_result.returncode == 0 or
            [row["outcome"] for row in parse_report["cases"]] != ["invalid"] * 4 or
            [row["executed"] for row in parse_report["cases"]] != [True] * 4):
        raise Reject("runner parser error did not execute the malformed runner for all four rows")

    overflow_runner = workspace / "overflow-runner.py"
    overflow_runner.write_text(
        "#!/usr/bin/env python3\nimport sys,time\nsys.stdout.buffer.write(b'x' * 300000)\nsys.stdout.flush()\ntime.sleep(30)\n",
        encoding="utf-8")
    overflow_runner.chmod(0o700)
    rom = workspace / "overflow-control.gb"
    rom.write_bytes(synthetic_runner_rom(PASS_SIGNATURE))
    overflow = bounded_runner_child(overflow_runner, EXPECTED_IDS[0], rom, 10)
    if (overflow["outcome"], overflow["child_reaped"], overflow["output_bytes"]) != (
            "invalid", True, MAX_RAW_CHILD_BYTES):
        raise Reject("excessive child output was not bounded and reaped")
    print("PASS: strict report identities/totals, complete failure ledgers, atomic replacement and child-output bounds hold")


def self_test_protocol(scope: str | None) -> int:
    try:
        with tempfile.TemporaryDirectory(prefix="gabbaboy-gb25-25-03-protocol-") as temporary:
            workspace = pathlib.Path(temporary)
            source_root = pathlib.Path(__file__).resolve().parents[2]
            if scope in (None, "parser"):
                self_test_protocol_parser(source_root, workspace / "parser")
            if scope in (None, "report"):
                self_test_protocol_reports(source_root, workspace / "report")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU protocol controls failed: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


PHASE26_OWNED_PIXEL_EXPECTATIONS = {
    "bg_signed_wrap_map_palette": [[0, 0, 2], [1, 0, 0], [8, 0, 0], [9, 0, 2]],
    "bg_unsigned_map_select": [[0, 0, 2], [7, 0, 2], [8, 0, 2]],
    "bg_scx_fine_wrap_tile_planes": [[0, 0, 3], [1, 0, 1], [2, 0, 2],
                                      [8, 0, 0], [9, 0, 1], [10, 0, 2]],
    "window_wx0_wy1_internal_line": [[0, 0, 1], [0, 1, 2], [1, 1, 1], [0, 2, 3]],
    "sprites_8x8_flip_palettes": [[0, 0, 2], [8, 0, 0], [15, 0, 2],
                                   [16, 0, 3], [24, 0, 3]],
    "sprites_8x16_even_tile": [[0, 0, 1], [0, 7, 1], [0, 8, 3], [0, 15, 3]],
    "sprites_8x16_flip_pair": [[0, 0, 2], [7, 0, 0], [0, 15, 0], [7, 15, 1]],
    "priority_transparency_x_and_oam": [[0, 0, 1], [4, 0, 3], [8, 0, 3], [12, 0, 1]],
    "priority_ten_objects_per_line": [[0, 0, 1], [79, 0, 1], [80, 0, 0]],
    "objects_one_fetched_raw_row": [[8, 0, 1], [9, 0, 2], [10, 0, 3], [11, 0, 1],
                                     [12, 0, 2], [13, 0, 2], [14, 0, 1], [15, 0, 0]],
}
OWNED_PIXEL_EXPECTATIONS = {
    **copy.deepcopy(PHASE26_OWNED_PIXEL_EXPECTATIONS),
    "objects_raw_zero_transparent": [[8, 0, 2], [15, 0, 2]],
    "objects_raw_bg_priority": [[8, 0, 0], [15, 0, 0]],
    "objects_rank_before_behind": [[8, 0, 0], [12, 0, 0], [15, 0, 0],
                                   [16, 0, 2], [19, 0, 2], [20, 0, 0]],
    "objects_equal_x_oam_tie": [[8, 0, 0], [15, 0, 0]],
    "objects_behind_transparent_bg": [[8, 0, 2], [15, 0, 2]],
    "objects_palette_bg_before": [[8, 0, 1, 1], [14, 0, 1, 1], [15, 0, 0, 2]],
    "objects_palette_obp0_live": [[8, 0, 1, 1], [9, 0, 2, 2], [10, 0, 3, 3],
                                   [11, 0, 1, 1], [12, 0, 2, 0], [13, 0, 2, 0],
                                   [14, 0, 1, 3],
                                   [15, 0, 0, 1]],
    "objects_palette_obp1_live": [[8, 0, 1, 1], [9, 0, 2, 2], [10, 0, 3, 3],
                                   [11, 0, 1, 1], [12, 0, 2, 0], [13, 0, 2, 0],
                                   [14, 0, 1, 3],
                                   [15, 0, 0, 1]],
}
OWNED_BOUNDARY_EXPECTATIONS = {
    "mode-transitions": [["mode3", 160, 4, 3], ["mode0", 496, 4, 0],
                         ["next-mode2", 912, 4, 2]],
    "stat-mode-interrupts": [["mode2-enable", 0, 5, 0xE2], ["mode0", 496, 5, 0xE2],
                              ["next-mode0", 1408, 5, 0xE2]],
    "stat-lyc-interrupt": [["lyc-equals-one", 912, 5, 0xE2]],
    "ly-vblank-wrap": [["vblank", 144 * 912, 7, 0xE3], ["ly-wrap", 154 * 912, 6, 0]],
    "object-fetch-events": [["mode3-origin", 0, 4, 3], ["object-wait", 32, 20, 0],
                             ["low-address", 48, 21, 0], ["low-data", 50, 22, 0xB2],
                             ["high-address", 52, 23, 0], ["high-data", 54, 24, 0x6C],
                             ["merge", 56, 25, 1], ["output-first", 16, 18, 0],
                             ["output-object-first", 58, 18, 0],
                             ["output-last", 360, 18, 0], ["mode0-boundary", 362, 4, 0]],
    "shifted-boundary-none": [["x158", 332, 18, 1], ["x159", 334, 18, 1],
                              ["mode0", 336, 4, 0], ["next-mode2", 752, 4, 2]],
    "shifted-boundary-object-x0": [["x158", 358, 18, 1], ["x159", 360, 18, 1],
                                   ["mode0", 362, 4, 0], ["next-mode2", 752, 4, 2]],
    "shifted-boundary-object-x6": [["x158", 346, 18, 1], ["x159", 348, 18, 1],
                                   ["mode0", 350, 4, 0], ["next-mode2", 752, 4, 2]],
    "shifted-boundary-window-wx7": [["x158", 348, 18, 1], ["x159", 350, 18, 1],
                                    ["mode0", 352, 4, 0], ["next-mode2", 752, 4, 2]],
    "shifted-boundary-window-object-before": [["x158", 370, 18, 1], ["x159", 372, 18, 1],
                                              ["mode0", 374, 4, 0], ["next-mode2", 752, 4, 2]],
    "shifted-boundary-window-object-at": [["x158", 374, 18, 1], ["x159", 376, 18, 1],
                                          ["mode0", 378, 4, 0], ["next-mode2", 752, 4, 2]],
    "shifted-boundary-window-object-after": [["x158", 372, 18, 1], ["x159", 374, 18, 1],
                                             ["mode0", 376, 4, 0], ["next-mode2", 752, 4, 2]],
    "shifted-stat-none": [["mode2-enable", 0, 5, 0xE2], ["mode0-irq", 496, 5, 0xE2]],
    "shifted-stat-object-x0": [["mode2-enable", 0, 5, 0xE2], ["mode0-irq", 522, 5, 0xE2]],
    "shifted-stat-object-x6": [["mode2-enable", 0, 5, 0xE2], ["mode0-irq", 510, 5, 0xE2]],
    "shifted-stat-window-wx7": [["mode2-enable", 0, 5, 0xE2], ["mode0-irq", 512, 5, 0xE2]],
    "shifted-stat-window-object-before": [["mode2-enable", 0, 5, 0xE2], ["mode0-irq", 534, 5, 0xE2]],
    "shifted-stat-window-object-at": [["mode2-enable", 0, 5, 0xE2], ["mode0-irq", 538, 5, 0xE2]],
    "shifted-stat-window-object-after": [["mode2-enable", 0, 5, 0xE2], ["mode0-irq", 536, 5, 0xE2]],
    "shifted-stall-cadence": [["line1", 912, 6, 1], ["lyc-irq", 912, 5, 0xE2],
                              ["line143-mode0", 130928, 4, 0],
                              ["vblank", 131328, 7, 0xE3], ["ly-wrap", 140448, 6, 0]],
}
MAX_OWNED_OBSERVATION_BYTES = 64 * 1024


def parse_owned_observations(raw: bytes, scope: str) -> list[dict[str, Any]]:
    if len(raw) > MAX_OWNED_OBSERVATION_BYTES:
        raise Reject("owned PPU observations exceeded the 64 KiB cap")
    try:
        lines = raw.decode("utf-8", errors="strict").splitlines()
    except UnicodeDecodeError:
        raise Reject("owned PPU observations are not UTF-8") from None
    records = []
    for index, line in enumerate(lines):
        try:
            record = json.loads(line, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
        except (json.JSONDecodeError, ValueError, RecursionError, Reject) as error:
            raise Reject(f"owned observation {index} is invalid JSON: {str(error)[:128]}") from None
        family = "pixel" if scope == "pixel" else "boundary"
        record = keys(record, {"schema_version", "family", "id", "samples"}, f"owned observation {index}")
        if type(record["schema_version"]) is not int or record["schema_version"] != 1 or record["family"] != family:
            raise Reject(f"owned observation {index} has an unsupported schema or family")
        text(record["id"], f"owned observation {index}.id", limit=128)
        samples = record["samples"]
        if not isinstance(samples, list) or not samples or len(samples) > 256:
            raise Reject(f"owned observation {record['id']} has invalid sample bounds")
        for sample in samples:
            if scope == "pixel":
                palette_sample = record["id"].startswith("objects_palette_")
                expected_length = 4 if palette_sample else 3
                if (not isinstance(sample, list) or len(sample) != expected_length or
                        any(type(value) is not int for value in sample) or
                        not 0 <= sample[0] < 160 or not 0 <= sample[1] < 144 or
                        (palette_sample and not 0 <= sample[2] <= 3) or
                        not 0 <= sample[-1] <= 3):
                    raise Reject(f"owned pixel observation {record['id']} has an invalid sample")
            elif (not isinstance(sample, list) or len(sample) != 4 or not isinstance(sample[0], str) or
                  any(type(value) is not int for value in sample[1:]) or
                  not 0 <= sample[1] <= 1_000_000_000 or not 0 <= sample[2] <= 255 or
                  not 0 <= sample[3] <= 255):
                raise Reject(f"owned boundary observation {record['id']} has an invalid sample")
        records.append(record)
    if not records:
        raise Reject("owned PPU runner emitted no observations")
    return records


def compare_owned_observations(records: list[dict[str, Any]], scope: str) -> None:
    if scope == "pixel":
        expected = OWNED_PIXEL_EXPECTATIONS
    elif scope == "boundary":
        expected = OWNED_BOUNDARY_EXPECTATIONS
    elif scope == "shared-boundary":
        expected = {key: value for key, value in OWNED_BOUNDARY_EXPECTATIONS.items()
                    if key.startswith(("shifted-boundary-", "shifted-stat-"))}
    elif scope == "cadence":
        expected = {"shifted-stall-cadence": OWNED_BOUNDARY_EXPECTATIONS["shifted-stall-cadence"]}
    else:
        raise Reject(f"unsupported owned PPU control scope: {scope}")
    found: dict[str, list[Any]] = {}
    for record in records:
        case_id = record["id"]
        if case_id in found:
            raise Reject(f"duplicate owned observation: {case_id}")
        found[case_id] = record["samples"]
    if set(found) != set(expected):
        raise Reject(f"owned {scope} observation IDs differ from the fixed control set")
    for case_id, samples in expected.items():
        if found[case_id] != samples:
            raise Reject(f"owned {scope} expectation mismatch for {case_id}: {found[case_id]}")


def assert_owned_mutants_rejected(records: list[dict[str, Any]], scope: str) -> int:
    mutants = 0
    for record_index, record in enumerate(records):
        for sample_index in range(len(record["samples"])):
            mutated = copy.deepcopy(records)
            sample = mutated[record_index]["samples"][sample_index]
            if scope == "pixel":
                shade_index = 3 if record["id"].startswith("objects_palette_") else 2
                sample[shade_index] = (sample[shade_index] + 1) % 4
            else:
                sample[1] += 1
            try:
                compare_owned_observations(mutated, scope)
            except Reject:
                mutants += 1
            else:
                raise Reject(f"owned {scope} comparator accepted a changed observation in {record['id']}")
    if scope in ("boundary", "shared-boundary", "cadence"):
        for record_index, record in enumerate(records):
            samples = record["samples"]
            if (scope == "shared-boundary" or scope == "boundary") and record["id"].startswith(
                    "shifted-boundary-"):
                target = next((index for index, sample in enumerate(samples)
                               if sample[0] == "mode0"), None)
                if target is None:
                    raise Reject(f"owned boundary sequence mutant lacks mode0 in {record['id']}")
            elif ((scope == "shared-boundary" or scope == "boundary") and
                  record["id"].startswith("shifted-stat-")):
                target = next((index for index, sample in enumerate(samples)
                               if sample[0] == "mode0-irq"), None)
                if target is None:
                    raise Reject(f"owned STAT sequence mutant lacks mode0-irq in {record['id']}")
            elif (scope in ("boundary", "cadence") and
                  record["id"] == "shifted-stall-cadence"):
                target = next((index for index, sample in enumerate(samples)
                               if sample[0] == "lyc-irq"), None)
                if target is None:
                    raise Reject("owned cadence sequence mutant lacks the LYC interrupt")
            else:
                continue
            for duplicate in (False, True):
                mutated = copy.deepcopy(records)
                if duplicate:
                    mutated[record_index]["samples"].insert(target, copy.deepcopy(samples[target]))
                else:
                    mutated[record_index]["samples"].pop(target)
                try:
                    compare_owned_observations(mutated, scope)
                except Reject:
                    mutants += 1
                else:
                    direction = "duplicate" if duplicate else "missing"
                    raise Reject(f"owned {scope} comparator accepted {direction} boundary event in {record['id']}")
    return mutants


def assert_object_palette_mutants_rejected(records: list[dict[str, Any]]) -> int:
    controls = (
        ("palette-at-fetch", "objects_palette_obp0_live", 12, 2),
        ("stale-palette", "objects_palette_obp0_live", 8, 3),
        ("early-cutoff", "objects_palette_obp0_live", 11, 3),
        ("late-cutoff", "objects_palette_obp0_live", 14, 1),
    )
    rejected = 0
    for label, record_id, x, shade in controls:
        mutated = copy.deepcopy(records)
        target = next((record for record in mutated if record["id"] == record_id), None)
        if target is None:
            raise Reject(f"palette causal control {label} lacks its source observation")
        sample = next((sample for sample in target["samples"] if sample[0] == x and sample[1] == 0), None)
        if sample is None:
            raise Reject(f"palette causal control {label} lacks its cutoff sample")
        sample[3] = shade
        try:
            compare_owned_observations(mutated, "pixel")
        except Reject:
            rejected += 1
        else:
            raise Reject(f"owned pixel comparator accepted palette mutant {label}")
    return rejected


def run_owned_control_scope(runner: pathlib.Path, scope: str) -> tuple[int, int]:
    runner, identity_before, digest_before = inspect_owned_runner(runner)
    result = None
    timed_out = False
    launch_error = None
    runner_scope = "pixel" if scope == "pixel" else "boundary"
    try:
        result = subprocess.run([str(runner), "--owned-observations", runner_scope], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False)
    except subprocess.TimeoutExpired:
        timed_out = True
    except OSError as error:
        launch_error = error

    _runner_after, identity_after, digest_after = inspect_owned_runner(runner)
    if identity_after != identity_before or digest_after != digest_before:
        raise Reject("owned PPU runner identity or digest changed during observation run")
    if timed_out:
        raise Reject(f"owned {scope} guest exceeded its 30-second control bound")
    if launch_error is not None:
        raise Reject(f"owned {scope} runner could not be launched: {launch_error.strerror}") from None
    if result is None:
        raise Reject(f"owned {scope} runner produced no subprocess result")
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace")[:MAX_REASON_CHARS]
        raise Reject(f"owned {scope} guest controls failed with exit {result.returncode}: {detail}")
    records = parse_owned_observations(result.stdout, scope)
    if scope == "shared-boundary":
        records = [record for record in records
                   if record["id"].startswith(("shifted-boundary-", "shifted-stat-"))]
    elif scope == "cadence":
        records = [record for record in records if record["id"] == "shifted-stall-cadence"]
    compare_owned_observations(records, scope)
    mutants = assert_owned_mutants_rejected(records, scope)
    palette_mutants = assert_object_palette_mutants_rejected(records) if scope == "pixel" else 0
    print(f"PASS: owned {scope} observations match independent expectations; "
          f"record-corruption controls={mutants}; palette-cutoff controls={palette_mutants}")
    return len(records), mutants


def self_test_owned_controls(ppu_runner: pathlib.Path, scope: str | None) -> int:
    try:
        self_test_owned_runner_read_guard()
        runner, _identity, _digest = inspect_owned_runner(ppu_runner)
        scopes = (scope,) if scope is not None else ("pixel", "boundary")
        for selected_scope in scopes:
            run_owned_control_scope(runner, selected_scope)
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU owned controls failed: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


FETCH_STAGE_EXPECTATION = [
    [10, 0x9800, 0, 0], [11, 0x9800, 0, 2],
    [12, 0x8000, 0, 4], [13, 0x8000, 0xA5, 6],
    [14, 0x8001, 0, 8], [15, 0x8001, 0x3C, 10],
    [16, 0, 0, 12], [17, 1, 8, 14],
]
FETCH_RAW_TILE_A = [1, 0, 3, 2, 2, 3, 0, 1]
FETCH_PALETTE_CHANGE_X = 29
FETCH_EXPECTATIONS: dict[str, dict[str, Any]] = {
    "map": {
        "pixels": [*FETCH_RAW_TILE_A, 2, 3, 0, 1, 1, 0, 3, 2],
        "stages": FETCH_STAGE_EXPECTATION,
    },
    "planes": {
        "pixels": [*FETCH_RAW_TILE_A, 0, 0, 2, 2, 2, 2, 0, 0],
        "stages": FETCH_STAGE_EXPECTATION,
    },
    "registers": {
        "pixels": FETCH_RAW_TILE_A,
        "stages": FETCH_STAGE_EXPECTATION,
    },
    "palette": {
        # The guest's bounded register-write sequence changes BGP between x=28 and x=29.
        "pixels": [value if x < FETCH_PALETTE_CHANGE_X else (3, 2, 1, 0)[value]
                   for x in range(160) for value in (FETCH_RAW_TILE_A[x % 8],)],
        "stages": FETCH_STAGE_EXPECTATION,
    },
    "window-map": {
        # Current source retention only; window restart/stall timing is not claimed.
        "pixels": [1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3],
        "stages": [[10, 0x9C00, 0, 0], [11, 0x9C00, 1, 2],
                   [12, 0x8010, 0, 4], [13, 0x8010, 0, 6],
                   [14, 0x8011, 0, 8], [15, 0x8011, 0xFF, 10],
                   [16, 0, 0, 12], [17, 1, 8, 14]],
    },
    "window-planes": {
        "pixels": [1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3],
        "stages": [[10, 0x9C00, 0, 0], [11, 0x9C00, 1, 2],
                   [12, 0x8010, 0, 4], [13, 0x8010, 0, 6],
                   [14, 0x8011, 0, 8], [15, 0x8011, 0xFF, 10],
                   [16, 0, 0, 12], [17, 1, 8, 14]],
    },
}
STARTUP_MODEL = "dmg-cpu-b-software-whole-dot"
STARTUP_ORIGIN = "mode3-entry-callback"
STARTUP_RAW_COLUMNS = [0, 1, 2, 3, 0, 1, 2, 3]
STARTUP_EXPECTATIONS: dict[str, dict[str, int]] = {
    **{
        f"fine-{fine}": {
            "first_output_half_dots": 16 + 2 * fine,
            "source_column": fine,
            "push_count": 8 - fine,
            "first_raw": STARTUP_RAW_COLUMNS[fine],
            "first_pixel": STARTUP_RAW_COLUMNS[fine],
        }
        for fine in range(8)
    },
    "before": {
        "first_output_half_dots": 30,
        "source_column": 7,
        "push_count": 1,
        "first_raw": 3,
        "first_pixel": 3,
    },
    "after": {
        "first_output_half_dots": 20,
        "source_column": 2,
        "push_count": 6,
        "first_raw": 2,
        "first_pixel": 2,
    },
}
MAX_FETCH_OBSERVATION_BYTES = 64 * 1024
MAX_FETCH_CHILD_BYTES = 64 * 1024


def parse_fetch_observations(raw: bytes) -> list[dict[str, Any]]:
    if len(raw) > MAX_FETCH_OBSERVATION_BYTES:
        raise Reject("fetch observations exceeded the 64 KiB cap")
    try:
        lines = raw.decode("utf-8", errors="strict").splitlines()
    except UnicodeDecodeError:
        raise Reject("fetch observations are not UTF-8") from None
    records = []
    for index, line in enumerate(lines):
        try:
            record = json.loads(line, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
        except (json.JSONDecodeError, ValueError, RecursionError, Reject) as error:
            raise Reject(f"fetch observation {index} is invalid JSON: {str(error)[:128]}") from None
        record = keys(record, {"schema_version", "family", "id", "pixels", "stages"},
                      f"fetch observation {index}")
        if (type(record["schema_version"]) is not int or record["schema_version"] != 1 or
                record["family"] != "fetch"):
            raise Reject(f"fetch observation {index} has an unsupported schema or family")
        case_id = text(record["id"], f"fetch observation {index}.id", limit=32)
        if case_id not in FETCH_EXPECTATIONS:
            raise Reject(f"fetch observation has unknown id {case_id}")
        pixels = record["pixels"]
        if (not isinstance(pixels, list) or not pixels or len(pixels) > 160 or
                any(type(value) is not int or not 0 <= value <= 3 for value in pixels)):
            raise Reject(f"fetch observation {case_id} has invalid pixel samples")
        stages = record["stages"]
        if (not isinstance(stages, list) or len(stages) != 8 or
                any(not isinstance(sample, list) or len(sample) != 4 or
                    any(type(value) is not int for value in sample) or
                    not 0 <= sample[0] <= 255 or not 0 <= sample[1] <= 0xFFFF or
                    not 0 <= sample[2] <= 255 or not 0 <= sample[3] <= 1_000_000_000
                    for sample in stages)):
            raise Reject(f"fetch observation {case_id} has invalid stage samples")
        records.append(record)
    if not records:
        raise Reject("fetch runner emitted no observations")
    return records


def compare_fetch_observations(records: list[dict[str, Any]]) -> None:
    found: dict[str, dict[str, Any]] = {}
    for record in records:
        case_id = record["id"]
        if case_id in found:
            raise Reject(f"duplicate fetch observation: {case_id}")
        found[case_id] = record
    if set(found) != set(FETCH_EXPECTATIONS):
        raise Reject("fetch observation IDs differ from the fixed control set")
    for case_id, expected in FETCH_EXPECTATIONS.items():
        record = found[case_id]
        if record["pixels"] != expected["pixels"]:
            mismatch = next((index for index, pair in enumerate(zip(record["pixels"], expected["pixels"]))
                             if pair[0] != pair[1]), min(len(record["pixels"]), len(expected["pixels"])))
            raise Reject(f"fetch pixel expectation mismatch for {case_id} at sample {mismatch}")
        if record["stages"] != expected["stages"]:
            mismatch = next((index for index, pair in enumerate(zip(record["stages"], expected["stages"]))
                             if pair[0] != pair[1]), min(len(record["stages"]), len(expected["stages"])))
            raise Reject(f"fetch stage expectation mismatch for {case_id} at sample {mismatch}")


def reject_fetch_controls(records: list[dict[str, Any]]) -> int:
    controls = 0
    for case_id in FETCH_EXPECTATIONS:
        for label, sample_kind in (("actual output paired with the unchanged trace", "pixels"),
                                   ("sampled stage time", "stages")):
            changed = copy.deepcopy(records)
            record = next(item for item in changed if item["id"] == case_id)
            if sample_kind == "pixels":
                record["pixels"][0] = (record["pixels"][0] + 1) % 4
            else:
                record["stages"][0][3] += 1
            try:
                compare_fetch_observations(changed)
            except Reject:
                controls += 1
            else:
                raise Reject(f"fetch comparator accepted {label} for {case_id}")
    if not records:
        raise Reject("fetch control fixture has no baseline observations")
    malformed = (
        b'{"schema_version":1,"family":"fetch","id":"map","pixels":[],"stages":[]}',
        b'{"schema_version":1,"family":"fetch","id":"map","pixels":[1],"pixels":[1],"stages":[]}',
        b'{"schema_version":1,"family":"fetch","id":"map","pixels":[true],"stages":[]}',
        b'{"schema_version":1,"family":"fetch","id":"map","pixels":[1],"stages":[],"extra":1}',
    )
    for raw in malformed:
        try:
            parse_fetch_observations(raw)
        except Reject:
            controls += 1
        else:
            raise Reject("fetch parser accepted a malformed/duplicate observation record")
    unexpected = {"schema_version": 1, "family": "fetch", "id": "unexpected",
                  "pixels": [0], "stages": copy.deepcopy(FETCH_STAGE_EXPECTATION)}
    for label, changed in (("missing", records[:-1]),
                           ("duplicate", records + [copy.deepcopy(records[0])]),
                           ("extra", records + [unexpected])):
        try:
            compare_fetch_observations(changed)
        except Reject:
            controls += 1
        else:
            raise Reject(f"fetch comparator accepted {label} observation IDs")
    return controls


def parse_startup_observations(raw: bytes, *, require_complete: bool = True) -> list[dict[str, Any]]:
    if len(raw) > MAX_FETCH_OBSERVATION_BYTES:
        raise Reject("startup observations exceeded the 64 KiB cap")
    try:
        lines = raw.decode("utf-8", errors="strict").splitlines()
    except UnicodeDecodeError:
        raise Reject("startup observations are not UTF-8") from None
    records = []
    seen: set[str] = set()
    for index, line in enumerate(lines):
        try:
            record = json.loads(line, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
        except (json.JSONDecodeError, ValueError, RecursionError, Reject) as error:
            raise Reject(f"startup observation {index} is invalid JSON: {str(error)[:128]}") from None
        record = keys(record, {"schema_version", "family", "id", "model", "origin",
                               "first_output_half_dots", "source_column", "push_count",
                               "first_raw", "first_pixel"}, f"startup observation {index}")
        case_id = text(record["id"], f"startup observation {index}.id", limit=32)
        if (type(record["schema_version"]) is not int or record["schema_version"] != 1 or
                record["family"] != "startup" or record["model"] != STARTUP_MODEL or
                record["origin"] != STARTUP_ORIGIN):
            raise Reject(f"startup observation {case_id} has unsupported model/origin metadata")
        if case_id not in STARTUP_EXPECTATIONS or case_id in seen:
            raise Reject(f"startup observation has unknown or duplicate id {case_id}")
        bounds = (("first_output_half_dots", 0, 1_000_000), ("source_column", 0, 7),
                  ("push_count", 1, 8), ("first_raw", 0, 3), ("first_pixel", 0, 3))
        for field, low, high in bounds:
            value = record[field]
            if type(value) is not int or not low <= value <= high:
                raise Reject(f"startup observation {case_id}.{field} is out of range")
        seen.add(case_id)
        records.append(record)
    if not records:
        raise Reject("startup runner emitted no observations")
    if require_complete and seen != set(STARTUP_EXPECTATIONS):
        raise Reject("startup observation IDs differ from the fixed fine/capture set")
    return records


def compare_startup_observations(records: list[dict[str, Any]], *, require_complete: bool = True) -> None:
    found = {record["id"]: record for record in records}
    if require_complete and set(found) != set(STARTUP_EXPECTATIONS):
        raise Reject("startup observation IDs differ from the fixed fine/capture set")
    if not found:
        raise Reject("startup observation set is empty")
    for case_id, record in found.items():
        expected = STARTUP_EXPECTATIONS[case_id]
        for field, wanted in expected.items():
            if record[field] != wanted:
                raise Reject(f"startup expectation mismatch for {case_id} {field}: "
                             f"got {record[field]} expected {wanted}")


def reject_startup_controls(records: list[dict[str, Any]]) -> int:
    controls = 0
    for record_index, record in enumerate(records):
        for field, low, high in (("first_output_half_dots", 0, 1_000_000),
                                 ("source_column", 0, 7), ("push_count", 1, 8),
                                 ("first_raw", 0, 3), ("first_pixel", 0, 3)):
            mutated = copy.deepcopy(records)
            sample = mutated[record_index]
            sample[field] = low if sample[field] != low else high
            try:
                compare_startup_observations(mutated)
            except Reject:
                controls += 1
            else:
                raise Reject(f"startup comparator accepted changed {field} for {record['id']}")
    return controls


def bounded_fetch_process(command: list[str], cwd: pathlib.Path, timeout: float,
                          output_cap: int = MAX_FETCH_CHILD_BYTES) -> dict[str, Any]:
    try:
        process = subprocess.Popen(command, cwd=cwd, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   start_new_session=(os.name == "posix"), close_fds=True)
    except OSError as error:
        return {"returncode": None, "stdout": b"", "stderr": b"", "error": error.strerror,
                "timed_out": False, "overflow": False}
    output = {"stdout": bytearray(), "stderr": bytearray()}
    output_lock = threading.Lock()
    overflow = threading.Event()
    total = 0

    def drain(name: str, stream) -> None:
        nonlocal total
        try:
            while True:
                chunk = stream.read(4096)
                if not chunk:
                    return
                with output_lock:
                    room = max(0, output_cap - total)
                    if room:
                        output[name].extend(chunk[:room])
                    total += len(chunk)
                    if total > output_cap:
                        overflow.set()
                if overflow.is_set():
                    terminate_child(process)
                    return
        except (OSError, ValueError):
            return

    readers = [threading.Thread(target=drain, args=(name, stream), daemon=True)
               for name, stream in (("stdout", process.stdout), ("stderr", process.stderr))]
    for reader in readers:
        reader.start()
    timed_out = False
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        terminate_child(process)
    finally:
        for reader in readers:
            reader.join(timeout=3)
        for stream in (process.stdout, process.stderr):
            if stream is not None:
                stream.close()
        if process.poll() is None:
            terminate_child(process)
    return {"returncode": process.returncode, "stdout": bytes(output["stdout"]),
            "stderr": bytes(output["stderr"]), "error": None,
            "timed_out": timed_out, "overflow": overflow.is_set()}


def self_test_fetch_controls(ppu_runner: pathlib.Path) -> int:
    try:
        runner, identity_before, digest_before = inspect_owned_runner(ppu_runner)
        records = []
        for case_id in FETCH_EXPECTATIONS:
            result = bounded_fetch_process([str(runner), "--fetch-observations", case_id],
                                           pathlib.Path.cwd(), 30)
            if result["error"] is not None or result["timed_out"] or result["overflow"]:
                raise Reject(f"fetch {case_id} runner launch, time, or output bound failed")
            if result["returncode"] != 0:
                detail = result["stderr"].decode("utf-8", "replace")[:MAX_REASON_CHARS]
                raise Reject(f"fetch {case_id} semantic control failed: {detail}")
            case_records = parse_fetch_observations(result["stdout"])
            if len(case_records) != 1 or case_records[0]["id"] != case_id:
                raise Reject(f"fetch {case_id} emitted missing, extra, or wrong-ID observations")
            records.extend(case_records)
        _runner_after, identity_after, digest_after = inspect_owned_runner(runner)
        if identity_after != identity_before or digest_after != digest_before:
            raise Reject("fetch PPU runner identity or digest changed during controls")
        compare_fetch_observations(records)
        negative_controls = reject_fetch_controls(records)
        startup_result = bounded_fetch_process([str(runner), "--startup-observations"],
                                               pathlib.Path.cwd(), 30)
        if (startup_result["error"] is not None or startup_result["timed_out"] or
                startup_result["overflow"]):
            raise Reject("startup runner launch, time, or output bound failed")
        if startup_result["returncode"] != 0:
            detail = startup_result["stderr"].decode("utf-8", "replace")[:MAX_REASON_CHARS]
            raise Reject(f"startup semantic control failed: {detail}")
        startup_records = parse_startup_observations(startup_result["stdout"])
        compare_startup_observations(startup_records)
        startup_negatives = reject_startup_controls(startup_records)
        _runner_after, identity_after, digest_after = inspect_owned_runner(runner)
        if identity_after != identity_before or digest_after != digest_before:
            raise Reject("startup PPU runner identity or digest changed during observations")
        print(f"PASS: fetch pixels/stages and {len(startup_records)} startup/capture rows match fixed "
              f"software expectations; model={STARTUP_MODEL}; "
              f"negative controls={negative_controls + startup_negatives}")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU fetch controls failed: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


def fetch_git_show(repo: pathlib.Path, rev: str, path: str) -> str:
    if not HEX40.fullmatch(rev):
        raise Reject("--rev must be a resolved immutable 40-hex commit")
    result = bounded_fetch_process(["git", "show", f"{rev}:{path}"], repo, 10,
                                   MAX_SOURCE_ARCHIVE_BYTES)
    if result["error"] is not None or result["timed_out"] or result["overflow"] or result["returncode"] != 0:
        raise Reject(f"immutable source read failed for {path}")
    try:
        return result["stdout"].decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject(f"immutable source {path} is not UTF-8") from None


def fetch_replace_once(source: str, original: str, replacement: str, label: str) -> str:
    count = source.count(original)
    if count != 1:
        raise Reject(f"{label} mutation anchor must occur once; found {count}")
    return source.replace(original, replacement, 1)


def materialize_fetch_source(root: pathlib.Path, core: str, test: str,
                             headers: dict[str, str], state_test: str | None = None) -> None:
    (root / "src/core").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "include/gabbaboy").mkdir(parents=True)
    (root / "src/core/gabbaboy.c").write_text(core, encoding="utf-8")
    (root / "tests/test_ppu.c").write_text(test, encoding="utf-8")
    if state_test is not None:
        (root / "tests/test_state_codec.c").write_text(state_test, encoding="utf-8")
    for relative, contents in headers.items():
        (root / relative).write_text(contents, encoding="utf-8")


def compile_fetch_source(root: pathlib.Path, compiler: list[str]) -> pathlib.Path:
    exe = root / "test-ppu-mutant"
    command = [*compiler, "-std=c17", "-DGBB_STATE_RELEASE_MAJOR=0",
               "-DGBB_STATE_RELEASE_MINOR=4", "-DGBB_STATE_RELEASE_PATCH=0",
               "-I", str(root / "include"),
               "-I", str(root / "src/core"), str(root / "tests/test_ppu.c"),
               str(root / "src/core/gabbaboy.c"), "-o", str(exe)]
    result = bounded_fetch_process(command, root, 60)
    if result["error"] is not None or result["timed_out"] or result["overflow"] or result["returncode"] != 0:
        detail = (result["stdout"] + result["stderr"]).decode("utf-8", "replace")[:MAX_REASON_CHARS]
        raise Reject(f"fetch source-copy compile failed: {detail}")
    return exe


def compile_fetch_state_source(root: pathlib.Path, compiler: list[str]) -> pathlib.Path:
    exe = root / "test-state-fetch-mutant"
    command = [*compiler, "-std=c17", "-DGBB_STATE_RELEASE_MAJOR=0",
               "-DGBB_STATE_RELEASE_MINOR=4", "-DGBB_STATE_RELEASE_PATCH=0",
               "-I", str(root / "include"), "-I", str(root / "src/core"),
               "-I", str(root / "src/accept"), str(root / "tests/test_state_codec.c"),
               "-o", str(exe)]
    result = bounded_fetch_process(command, root, 60)
    if result["error"] is not None or result["timed_out"] or result["overflow"] or result["returncode"] != 0:
        detail = (result["stdout"] + result["stderr"]).decode("utf-8", "replace")[:MAX_REASON_CHARS]
        raise Reject(f"fetch state source-copy compile failed: {detail}")
    return exe


def check_fetch_mutant(exe: pathlib.Path, label: str, case_id: str, *, trace_must_match: bool = False) -> str:
    result = bounded_fetch_process([str(exe), "--fetch-observations", case_id], exe.parent, 30)
    if result["error"] is not None or result["timed_out"] or result["overflow"]:
        raise Reject(f"{label} mutant had a launch, timeout, or output-bound failure")
    if result["returncode"] == 0:
        raise Reject(f"{label} mutant survived its {case_id} pixel assertion")
    diagnostic = result["stderr"].decode("utf-8", "replace")
    if "fetch pixel x=" not in diagnostic:
        raise Reject(f"{label} mutant failed outside its intended pixel assertion: {diagnostic[:MAX_REASON_CHARS]}")
    records = parse_fetch_observations(result["stdout"])
    if len(records) != 1 or records[0]["id"] != case_id:
        raise Reject(f"{label} mutant did not emit its bounded observation before the pixel assertion")
    expected = FETCH_EXPECTATIONS[case_id]
    if trace_must_match and records[0]["stages"] != expected["stages"]:
        raise Reject(f"{label} mutant changed its fetch trace instead of only the actual output")
    if records[0]["pixels"] == expected["pixels"]:
        raise Reject(f"{label} mutant pixel failure is not present in the emitted actual output")
    return next(line for line in diagnostic.splitlines() if "fetch pixel x=" in line)


def check_startup_mutant(exe: pathlib.Path, label: str, case_id: str) -> str:
    result = bounded_fetch_process([str(exe), "--startup-observations"], exe.parent, 30)
    if result["error"] is not None or result["timed_out"] or result["overflow"]:
        raise Reject(f"{label} mutant had a launch, timeout, or output-bound failure")
    diagnostic = result["stderr"].decode("utf-8", "replace")
    if result["returncode"] == 0 or "startup fine=" not in diagnostic:
        raise Reject(f"{label} mutant failed outside its named startup assertion: "
                     f"{diagnostic[:MAX_REASON_CHARS]}")
    records = parse_startup_observations(result["stdout"], require_complete=False)
    record = next((item for item in records if item["id"] == case_id), None)
    if record is None:
        raise Reject(f"{label} mutant did not emit its target startup row {case_id}")
    try:
        compare_startup_observations([record], require_complete=False)
    except Reject as mismatch:
        if case_id not in str(mismatch):
            raise Reject(f"{label} mutant changed a different startup row: {mismatch}") from None
    else:
        raise Reject(f"{label} mutant startup row {case_id} still matches fixed expectations")
    return next(line for line in diagnostic.splitlines() if "startup fine=" in line)


def check_isolation_mutant(exe: pathlib.Path, label: str) -> str:
    result = bounded_fetch_process([str(exe), "ppu_fetch_isolation"], exe.parent, 30)
    if result["error"] is not None or result["timed_out"] or result["overflow"]:
        raise Reject(f"{label} mutant had a launch, timeout, or output-bound failure")
    diagnostic = result["stderr"].decode("utf-8", "replace")
    if result["returncode"] == 0 or "differs from isolated execution" not in diagnostic:
        raise Reject(f"{label} mutant failed outside the named interleaved-instance comparison: "
                     f"exit={result['returncode']} stdout="
                     f"{result['stdout'].decode('utf-8', 'replace')[:MAX_REASON_CHARS]} stderr="
                     f"{diagnostic[:MAX_REASON_CHARS]}")
    return next(line for line in diagnostic.splitlines()
                if "differs from isolated execution" in line)


def check_state_fetch_mutant(exe: pathlib.Path, label: str, marker: str) -> str:
    result = bounded_fetch_process([str(exe), "state_fetch_tracer"], exe.parent, 30)
    if result["error"] is not None or result["timed_out"] or result["overflow"]:
        raise Reject(f"{label} mutant had a launch, timeout, or output-bound failure")
    diagnostic = result["stderr"].decode("utf-8", "replace")
    if result["returncode"] == 0 or marker not in diagnostic:
        raise Reject(f"{label} mutant failed outside its named state/FIFO assertion: "
                     f"{diagnostic[:MAX_REASON_CHARS]}")
    return next(line for line in diagnostic.splitlines() if marker in line)


def check_named_ppu_case_mutant(exe: pathlib.Path, label: str, case_id: str,
                                marker: str, failure_fragment: str) -> str:
    result = bounded_fetch_process([str(exe), case_id], exe.parent, 30)
    if result["error"] is not None or result["timed_out"] or result["overflow"]:
        raise Reject(f"{label} mutant had a launch, timeout, or output-bound failure")
    diagnostic = result["stderr"].decode("utf-8", "replace")
    if result["returncode"] == 0 or marker not in diagnostic or failure_fragment not in diagnostic:
        raise Reject(f"{label} mutant failed outside its named {case_id} assertion: "
                     f"exit={result['returncode']} stdout="
                     f"{result['stdout'].decode('utf-8', 'replace')[:MAX_REASON_CHARS]} stderr="
                     f"{diagnostic[:MAX_REASON_CHARS]}")
    return next(line for line in diagnostic.splitlines()
                if marker in line and failure_fragment in line)


def self_test_window_restart_mutants(rev: str, repo: pathlib.Path) -> int:
    try:
        core = fetch_git_show(repo, rev, "src/core/gabbaboy.c")
        test = fetch_git_show(repo, rev, "tests/test_ppu.c")
        state_test = fetch_git_show(repo, rev, "tests/test_state_codec.c")
        headers = {path: fetch_git_show(repo, rev, path) for path in (
            "include/gabbaboy/gabbaboy.h", "src/core/gabbaboy_test.h",
            "src/core/gbb_accept_input.h")}
        compiler = shlex.split(os.environ.get("CC", "cc"))
        if not compiler or shutil.which(compiler[0]) is None:
            raise Reject("a C17 compiler named by CC or cc is required for window restart mutants")
        with tempfile.TemporaryDirectory(prefix="gabbaboy-window-restart-mutants-") as temporary:
            scratch = pathlib.Path(temporary)
            baseline_root = scratch / "baseline"
            baseline_root.mkdir()
            materialize_fetch_source(baseline_root, core, test, headers, state_test)
            baseline_exe = compile_fetch_source(baseline_root, compiler)
            for case_id in ("ppu_window_restart", "ppu_window_object"):
                result = bounded_fetch_process([str(baseline_exe), case_id], baseline_root, 30)
                if (result["error"] is not None or result["timed_out"] or result["overflow"] or
                        result["returncode"] != 0):
                    raise Reject(f"clean immutable window baseline failed for {case_id}")
            baseline_state_exe = compile_fetch_state_source(baseline_root, compiler)
            baseline_state = bounded_fetch_process([str(baseline_state_exe), "state_object_tracer"],
                                                   baseline_root, 30)
            if (baseline_state["error"] is not None or baseline_state["timed_out"] or
                    baseline_state["overflow"] or baseline_state["returncode"] != 0):
                raise Reject("clean immutable window-history state baseline failed")

            mutants: list[tuple[str, str, str, str]] = []
            mutants.append(("skip-window-bg-flush", fetch_replace_once(
                core,
                "        m->ppu_fifo_head = 0u;\n"
                "        m->ppu_fifo_count = 0u;\n"
                "        m->ppu_fetch_enqueued = 0u;",
                "        m->ppu_fifo_head = 0u;\n"
                "        /* mutant retains queued BG pixels */\n"
                "        m->ppu_fetch_enqueued = 0u;",
                "skip-window-bg-flush"), "ppu_window_restart", "FAIL ppu_window_restart", "WX=7 x=0"))
            mutants.append(("retain-window-bg-latches", fetch_replace_once(
                core,
                "        ppu_fetch_latches_clear(m);\n"
                "        const uint8_t stale_latches = (uint8_t)(",
                "        /* mutant retains pending BG latches */\n"
                "        const uint8_t stale_latches = (uint8_t)(",
                "retain-window-bg-latches"), "ppu_window_restart", "FAIL ppu_window_restart",
                "restart events"))
            mutants.append(("reset-window-output-x", fetch_replace_once(
                core,
                "    if (ppu_window_should_start(m)) {\n"
                "        m->ppu_window_started = 1u;",
                "    if (ppu_window_should_start(m)) {\n"
                "        m->ppu_window_started = 1u;\n"
                "        m->ppu_output_x = 0u; /* mutant resets visible X */",
                "reset-window-output-x"), "ppu_window_restart", "FAIL ppu_window_restart", "WX=10 x=0"))
            mutants.append(("retain-window-bg-cursor", fetch_replace_once(
                core,
                "        m->ppu_fetch_phase = 0u;\n"
                "        m->ppu_fetch_source_cursor = 0u;\n"
                "        ppu_fetch_latches_clear(m);",
                "        m->ppu_fetch_phase = 0u;\n"
                "        /* mutant retains the BG source cursor */\n"
                "        ppu_fetch_latches_clear(m);",
                "retain-window-bg-cursor"), "ppu_window_restart", "FAIL ppu_window_restart",
                "WX=7 x=0"))
            for label, mutant_source, case_id, marker, failure_fragment in mutants:
                mutant_root = scratch / label
                mutant_root.mkdir()
                materialize_fetch_source(mutant_root, mutant_source, test, headers)
                exe = compile_fetch_source(mutant_root, compiler)
                evidence = check_named_ppu_case_mutant(
                    exe, label, case_id, marker, failure_fragment)
                print(f"window restart mutant killed name={label} evidence={evidence}")

            history_source = fetch_replace_once(
                core,
                "    const int y_triggered = model_is_dmg(m)\n"
                "        ? m->ppu_window_y_triggered != 0u : m->ly >= m->wy;",
                "    const int y_triggered = m->ly >= m->wy; /* mutant rebuilds history from live WY */",
                "recompute-window-y-history")
            history_root = scratch / "recompute-window-y-history"
            history_root.mkdir()
            materialize_fetch_source(history_root, history_source, test, headers, state_test)
            history_exe = compile_fetch_state_source(history_root, compiler)
            history_evidence = check_named_ppu_case_mutant(
                history_exe, "recompute-window-y-history", "state_object_tracer",
                "FAIL state_object_tracer", "retained window condition after WY change")
            print(f"window restart mutant killed name=recompute-window-y-history "
                  f"evidence={history_evidence}")
        print(f"PASS: GB-27-04 DMG software-model expectations from "
              f"27-EXPECTATIONS.md; unsupported WX<7 and mid-line WX/LCDC toggles; "
              f"immutable restart mutants killed source={rev} mutants=5")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU window restart mutant controls failed: {str(error)[:MAX_REASON_CHARS]}",
              file=sys.stderr)
        return 1


def self_test_window_object_mutants(rev: str, repo: pathlib.Path) -> int:
    try:
        core = fetch_git_show(repo, rev, "src/core/gabbaboy.c")
        test = fetch_git_show(repo, rev, "tests/test_ppu.c")
        headers = {path: fetch_git_show(repo, rev, path) for path in (
            "include/gabbaboy/gabbaboy.h", "src/core/gabbaboy_test.h",
            "src/core/gbb_accept_input.h")}
        compiler = shlex.split(os.environ.get("CC", "cc"))
        if not compiler or shutil.which(compiler[0]) is None:
            raise Reject("a C17 compiler named by CC or cc is required for window object mutants")
        with tempfile.TemporaryDirectory(prefix="gabbaboy-window-object-mutants-") as temporary:
            scratch = pathlib.Path(temporary)
            baseline_root = scratch / "baseline"
            baseline_root.mkdir()
            materialize_fetch_source(baseline_root, core, test, headers)
            baseline_exe = compile_fetch_source(baseline_root, compiler)
            baseline = bounded_fetch_process([str(baseline_exe), "ppu_window_object"],
                                             baseline_root, 30)
            if (baseline["error"] is not None or baseline["timed_out"] or
                    baseline["overflow"] or baseline["returncode"] != 0):
                raise Reject("clean immutable window/object baseline failed")

            mutant_source = fetch_replace_once(
                core,
                "    if (ppu_window_should_start(m)) {\n"
                "        m->ppu_window_started = 1u;",
                "    if (ppu_window_should_start(m)) {\n"
                "        m->ppu_window_started = 1u;\n"
                "        m->ppu_selected_object_count = 0u;\n"
                "        ppu_object_pipeline_clear(m); /* mutant drops selected and pending object entries */",
                "drop-window-object-entries")
            mutant_root = scratch / "drop-window-object-entries"
            mutant_root.mkdir()
            materialize_fetch_source(mutant_root, mutant_source, test, headers)
            exe = compile_fetch_source(mutant_root, compiler)
            evidence = check_named_ppu_case_mutant(
                exe, "drop-window-object-entries", "ppu_window_object",
                "FAIL ppu_window_object", "WX=10 x=3")
            print(f"window object mutant killed name=drop-window-object-entries evidence={evidence}")
        print(f"PASS: GB-27-04 DMG software-model expectations from "
              f"27-EXPECTATIONS.md; unsupported WX<7 and mid-line WX/LCDC toggles; "
              f"immutable object-coincidence mutant killed source={rev} mutants=1")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU window object mutant controls failed: {str(error)[:MAX_REASON_CHARS]}",
              file=sys.stderr)
        return 1


def self_test_object_progress_mutants(rev: str, repo: pathlib.Path) -> int:
    try:
        core = fetch_git_show(repo, rev, "src/core/gabbaboy.c")
        test = fetch_git_show(repo, rev, "tests/test_ppu.c")
        headers = {path: fetch_git_show(repo, rev, path) for path in (
            "include/gabbaboy/gabbaboy.h", "src/core/gabbaboy_test.h",
            "src/core/gbb_accept_input.h")}
        compiler = shlex.split(os.environ.get("CC", "cc"))
        if not compiler or shutil.which(compiler[0]) is None:
            raise Reject("a C17 compiler named by CC or cc is required for object-progress mutants")
        with tempfile.TemporaryDirectory(prefix="gabbaboy-object-progress-mutants-") as temporary:
            scratch = pathlib.Path(temporary)
            baseline_root = scratch / "baseline"
            baseline_root.mkdir()
            materialize_fetch_source(baseline_root, core, test, headers)
            baseline_exe = compile_fetch_source(baseline_root, compiler)
            baseline = bounded_fetch_process([str(baseline_exe), "ppu_object_progress"],
                                             baseline_root, 30)
            if (baseline["error"] is not None or baseline["timed_out"] or baseline["overflow"] or
                    baseline["returncode"] != 0):
                raise Reject("clean immutable ppu_object_progress baseline failed")

            fixed_duration = fetch_replace_once(core,
                "static void ppu_transfer_dot_dmg(gbb_instance *m) {\n"
                "    if (m->ppu_transfer_complete) {",
                "static uint16_t gbb_mutant_mode3_dots;\n"
                "static void ppu_transfer_dot_dmg(gbb_instance *m) {\n"
                "    if (m->ppu_mode == 3u && m->ppu_transfer_age == 0u &&\n"
                "        m->ppu_output_x == 0u) gbb_mutant_mode3_dots = 0u;\n"
                "    if (m->ppu_mode == 3u && gbb_mutant_mode3_dots < 174u)\n"
                "        ++gbb_mutant_mode3_dots;\n"
                "    if (m->ppu_mode == 3u && gbb_mutant_mode3_dots >= 174u)\n"
                "        m->ppu_transfer_complete = 1u;\n"
                "    if (m->ppu_transfer_complete) {",
                "fixed-mode3-duration")
            no_wait = fetch_replace_once(core,
                "m->ppu_dmg_object_wait = m->ppu_fetch_enqueued >= GBB_FRAME_WIDTH\n"
                "                ? 0u : (uint8_t)(\n"
                "                    (PPU_FETCH_STAGE_PUSH + 8u - m->ppu_fetch_stage) & 7u);",
                "m->ppu_dmg_object_wait = 0u;", "fixed-object-work")
            summed_penalty = fetch_replace_once(core,
                "m->ppu_dmg_object_wait = m->ppu_fetch_enqueued >= GBB_FRAME_WIDTH\n"
                "                ? 0u : (uint8_t)(\n"
                "                    (PPU_FETCH_STAGE_PUSH + 8u - m->ppu_fetch_stage) & 7u);",
                "m->ppu_dmg_object_wait = 7u;", "summed-fixed-object-penalty")
            advances_owned_bg = fetch_replace_once(core,
                "    if (bg_owns_dot) ppu_fetcher_step_dmg(m);",
                "    if (bg_owns_dot ||\n"
                "        (object_stage >= PPU_OBJECT_STAGE_LOW_ADDRESS &&\n"
                "         object_stage <= PPU_OBJECT_STAGE_MERGE))\n"
                "        ppu_fetcher_step_dmg(m);", "background-advances-while-object-owned")
            duplicate_same_x = fetch_replace_once(core,
                "        ppu_object_observe(m, GBB_TEST_PPU_OBJECT_MERGE,\n"
                "                           (uint16_t)(left < 0 ? 0 : left), first_raw);\n"
                "        ppu_object_fetch_clear(m);",
                "        ppu_object_observe(m, GBB_TEST_PPU_OBJECT_MERGE,\n"
                "                           (uint16_t)(left < 0 ? 0 : left), first_raw);\n"
                "        static uint16_t gbb_mutant_repeated_slots;\n"
                "        const uint16_t slot_bit = (uint16_t)(1u << slot);\n"
                "        if ((gbb_mutant_repeated_slots & slot_bit) == 0u) {\n"
                "            m->ppu_objects_stalled &= (uint16_t)~slot_bit;\n"
                "            gbb_mutant_repeated_slots |= slot_bit;\n"
                "        }\n"
                "        ppu_object_fetch_clear(m);", "duplicate-same-x-fetch")
            wrong_clipping = fetch_replace_once(core,
                "            if (left <= -8 || left >= (int)GBB_FRAME_WIDTH ||\n"
                "                visible_left != (int)m->ppu_output_x) continue;",
                "            if (left < 0 || left >= (int)GBB_FRAME_WIDTH ||\n"
                "                visible_left != (int)m->ppu_output_x) continue;",
                "negative-left-clipping-count")
            mutants = (
                ("fixed-mode3-duration", fixed_duration, "mode0 delta="),
                ("fixed-object-work", no_wait, "mode0 delta="),
                ("summed-fixed-object-penalty", summed_penalty, "mode0 delta="),
                ("background-advances-while-object-owned", advances_owned_bg,
                 "object work slot="),
                ("duplicate-same-x-fetch", duplicate_same_x, "mode0 delta="),
                ("negative-left-clipping-count", wrong_clipping, "mode0 delta="),
            )
            for label, mutant_source, failure_fragment in mutants:
                mutant_root = scratch / label
                mutant_root.mkdir()
                materialize_fetch_source(mutant_root, mutant_source, test, headers)
                exe = compile_fetch_source(mutant_root, compiler)
                evidence = check_named_ppu_case_mutant(
                    exe, label, "ppu_object_progress", "FAIL ppu_object_progress", failure_fragment)
                print(f"object-progress mutant killed name={label} evidence={evidence}")
        print(f"PASS: immutable object-progress source-copy mutants killed by named assertions "
              f"source={rev} mutants=6")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU object-progress mutant controls failed: {str(error)[:MAX_REASON_CHARS]}",
              file=sys.stderr)
        return 1


def self_test_output_160_mutants(rev: str, repo: pathlib.Path) -> int:
    try:
        core = fetch_git_show(repo, rev, "src/core/gabbaboy.c")
        test = fetch_git_show(repo, rev, "tests/test_ppu.c")
        headers = {path: fetch_git_show(repo, rev, path) for path in (
            "include/gabbaboy/gabbaboy.h", "src/core/gabbaboy_test.h",
            "src/core/gbb_accept_input.h")}
        compiler = shlex.split(os.environ.get("CC", "cc"))
        if not compiler or shutil.which(compiler[0]) is None:
            raise Reject("a C17 compiler named by CC or cc is required for output-count mutants")
        with tempfile.TemporaryDirectory(prefix="gabbaboy-output-160-mutants-") as temporary:
            scratch = pathlib.Path(temporary)
            baseline_root = scratch / "baseline"
            baseline_root.mkdir()
            materialize_fetch_source(baseline_root, core, test, headers)
            baseline_exe = compile_fetch_source(baseline_root, compiler)
            baseline = bounded_fetch_process([str(baseline_exe), "ppu_output_160"],
                                             baseline_root, 30)
            if (baseline["error"] is not None or baseline["timed_out"] or baseline["overflow"] or
                    baseline["returncode"] != 0):
                raise Reject("clean immutable ppu_output_160 baseline failed")

            duplicate_output = fetch_replace_once(core,
                "    ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_OUTPUT, m->ppu_output_x, raw_background);",
                "    ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_OUTPUT, m->ppu_output_x, raw_background);\n"
                "    ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_OUTPUT, m->ppu_output_x, raw_background);",
                "duplicate-visible-output")
            early_output = fetch_replace_once(core,
                "if (++m->ppu_output_x == GBB_FRAME_WIDTH) m->ppu_transfer_complete = 1u;",
                "if (++m->ppu_output_x == GBB_FRAME_WIDTH - 1u) m->ppu_transfer_complete = 1u;",
                "early-visible-output")
            late_boundary = fetch_replace_once(core,
                "    if (m->ppu_transfer_complete) {\n"
                "        ppu_object_pipeline_clear(m);\n"
                "        ppu_set_mode(m, 0u);\n"
                "        return;\n"
                "    }",
                "    if (m->ppu_transfer_complete) {\n"
                "        if (m->ppu_mode3_stall == 0u) {\n"
                "            m->ppu_mode3_stall = 1u;\n"
                "            return;\n"
                "        }\n"
                "        m->ppu_mode3_stall = 0u;\n"
                "        ppu_object_pipeline_clear(m);\n"
                "        ppu_set_mode(m, 0u);\n"
                "        return;\n"
                "    }", "one-dot-late-transfer-boundary")
            mutants = (
                ("duplicate-visible-output", duplicate_output, "x="),
                ("early-visible-output", early_output, "mode0 delta="),
                ("one-dot-late-transfer-boundary", late_boundary, "mode0 delta="),
            )
            for label, mutant_source, failure_fragment in mutants:
                mutant_root = scratch / label
                mutant_root.mkdir()
                materialize_fetch_source(mutant_root, mutant_source, test, headers)
                exe = compile_fetch_source(mutant_root, compiler)
                evidence = check_named_ppu_case_mutant(
                    exe, label, "ppu_output_160", "FAIL ppu_output_160", failure_fragment)
                print(f"output-count mutant killed name={label} evidence={evidence}")
        print(f"PASS: immutable 160-output source-copy mutants killed by named assertions "
              f"source={rev} mutants=3")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU output-count mutant controls failed: {str(error)[:MAX_REASON_CHARS]}",
              file=sys.stderr)
        return 1


def self_test_fetch_mutants(rev: str, repo: pathlib.Path) -> int:
    try:
        core = fetch_git_show(repo, rev, "src/core/gabbaboy.c")
        test = fetch_git_show(repo, rev, "tests/test_ppu.c")
        state_test = fetch_git_show(repo, rev, "tests/test_state_codec.c")
        headers = {path: fetch_git_show(repo, rev, path) for path in (
            "include/gabbaboy/gabbaboy.h", "src/core/gabbaboy_test.h", "src/core/gbb_accept_input.h")}
        compiler_text = os.environ.get("CC", "cc")
        compiler = shlex.split(compiler_text)
        if not compiler or shutil.which(compiler[0]) is None:
            raise Reject("a C17 compiler named by CC or cc is required for fetch mutants")
        with tempfile.TemporaryDirectory(prefix="gabbaboy-fetch-mutants-") as temporary:
            scratch = pathlib.Path(temporary)
            baseline_root = scratch / "baseline"
            baseline_root.mkdir()
            materialize_fetch_source(baseline_root, core, test, headers)
            baseline_exe = compile_fetch_source(baseline_root, compiler)
            baseline_records = []
            for case_id in FETCH_EXPECTATIONS:
                result = bounded_fetch_process([str(baseline_exe), "--fetch-observations", case_id],
                                               baseline_root, 30)
                if result["error"] is not None or result["timed_out"] or result["overflow"] or result["returncode"] != 0:
                    raise Reject(f"clean immutable fetch baseline failed for {case_id}")
                records = parse_fetch_observations(result["stdout"])
                if len(records) != 1 or records[0]["id"] != case_id:
                    raise Reject(f"clean immutable baseline emitted the wrong observation for {case_id}")
                baseline_records.extend(records)
            compare_fetch_observations(baseline_records)
            startup_result = bounded_fetch_process([str(baseline_exe), "--startup-observations"],
                                                   baseline_root, 30)
            if (startup_result["error"] is not None or startup_result["timed_out"] or
                    startup_result["overflow"] or startup_result["returncode"] != 0):
                raise Reject("clean immutable startup baseline failed")
            startup_records = parse_startup_observations(startup_result["stdout"])
            compare_startup_observations(startup_records)
            isolation_baseline = bounded_fetch_process([str(baseline_exe), "ppu_fetch_isolation"],
                                                       baseline_root, 30)
            if (isolation_baseline["error"] is not None or isolation_baseline["timed_out"] or
                    isolation_baseline["overflow"] or isolation_baseline["returncode"] != 0):
                raise Reject("clean immutable two-instance isolation baseline failed")

            baseline_state_root = scratch / "baseline-state"
            baseline_state_root.mkdir()
            materialize_fetch_source(baseline_state_root, core, test, headers, state_test)
            baseline_state_exe = compile_fetch_state_source(baseline_state_root, compiler)
            state_baseline = bounded_fetch_process([str(baseline_state_exe), "state_fetch_tracer"],
                                                   baseline_state_root, 30)
            if (state_baseline["error"] is not None or state_baseline["timed_out"] or
                    state_baseline["overflow"] or state_baseline["returncode"] != 0):
                raise Reject("clean immutable state/FIFO/lifecycle baseline failed")

            delayed_map = fetch_replace_once(core,
                "        const uint8_t tile = m->vram[0][m->ppu_fetch_map_address - 0x8000u];",
                "        ppu_fetch_inject_after_read(m, GBB_TEST_PPU_FETCH_MAP_DATA, m->ppu_fetch_map_address);\n"
                "        const uint8_t tile = m->vram[0][m->ppu_fetch_map_address - 0x8000u];",
                "delayed-map-sampling")
            merged_planes = fetch_replace_once(core,
                "(((m->ppu_fetch_high_data >> bit) & 1u) << 1u)",
                "(((m->ppu_fetch_low_data >> bit) & 1u) << 1u)", "merged-plane-bytes")
            late_reread = fetch_replace_once(core,
                "const uint8_t color = (uint8_t)(((m->ppu_fetch_low_data >> bit) & 1u) |\n"
                "                (((m->ppu_fetch_high_data >> bit) & 1u) << 1u));",
                "const uint8_t color = (uint8_t)(((m->vram[0][m->ppu_fetch_low_address - 0x8000u] >> bit) & 1u) |\n"
                "                (((m->vram[0][m->ppu_fetch_high_address - 0x8000u] >> bit) & 1u) << 1u));",
                "late-reread-at-push")
            output_only = fetch_replace_once(core,
                "            m->ppu_fifo[tail] = color;",
                "            m->ppu_fifo[tail] = (uint8_t)(color ^ 1u);",
                "correct-trace-wrong-output")
            constant_startup = fetch_replace_once(core,
                "const uint8_t startup_dots = (uint8_t)(8u + m->ppu_fine_scroll);",
                "const uint8_t startup_dots = 8u;", "constant-startup-delay")
            repeated_scroll = fetch_replace_once(core,
                "if (m->ppu_transfer_age <= m->ppu_fine_scroll)\n"
                "        m->ppu_fine_scroll = (uint8_t)(m->scx & 7u);",
                "m->ppu_fine_scroll = (uint8_t)(m->scx & 7u);", "repeated-scroll-sampling")
            premature_capture = fetch_replace_once(core,
                "if (m->ppu_transfer_age <= m->ppu_fine_scroll)",
                "if (m->ppu_transfer_age < m->ppu_fine_scroll)", "premature-scroll-capture")
            delayed_and_discarded = fetch_replace_once(core,
                "const unsigned first_column = m->ppu_fetch_source_cursor == 0u\n"
                "            ? (m->ppu_fetch_source == 0u ? m->ppu_fine_scroll\n"
                "               : (m->wx < 7u ? 7u - m->wx : 0u))\n"
                "            : 0u;",
                "const unsigned first_column = m->ppu_fetch_source_cursor == 0u\n"
                "            ? (m->ppu_fetch_source == 0u\n"
                "                   ? (m->ppu_fine_scroll > 3u ? 7u : 2u * m->ppu_fine_scroll)\n"
                "                   : (m->wx < 7u ? 7u - m->wx : 0u))\n"
                "            : 0u;",
                "delay-plus-second-discard")
            window_output_substitution = fetch_replace_once(core,
                "        m->ppu_fifo_head = 0u;\n"
                "        m->ppu_fifo_count = 0u;\n"
                "        m->ppu_fetch_enqueued = 0u;",
                "        m->ppu_fifo_head = 0u;\n"
                "        /* mutant retains BG pixels for window output */\n"
                "        m->ppu_fetch_enqueued = 0u;",
                "output-time-source-switch")
            stale_window_cursor = fetch_replace_once(core,
                "        m->ppu_fetch_stage = PPU_FETCH_STAGE_MAP_ADDRESS;\n"
                "        m->ppu_fetch_phase = 0u;\n"
                "        m->ppu_fetch_source_cursor = 0u;\n"
                "        ppu_fetch_latches_clear(m);",
                "        m->ppu_fetch_stage = PPU_FETCH_STAGE_MAP_ADDRESS;\n"
                "        m->ppu_fetch_phase = 0u;\n"
                "        /* mutant reuses the pending BG source cursor */\n"
                "        ppu_fetch_latches_clear(m);",
                "stale-window-cursor")
            shared_latches = fetch_replace_once(core,
                "static void ppu_fetcher_step_dmg(gbb_instance *m) {",
                "static uint8_t gbb_mutant_shared_low_data;\n"
                "static uint8_t gbb_mutant_shared_high_data;\n\n"
                "static void ppu_fetcher_step_dmg(gbb_instance *m) {",
                "shared-fetch-latch-state")
            shared_latches = fetch_replace_once(shared_latches,
                "        m->ppu_fetch_low_data = low;",
                "        m->ppu_fetch_low_data = low;\n"
                "        gbb_mutant_shared_low_data = low;",
                "shared-low-plane-latch")
            shared_latches = fetch_replace_once(shared_latches,
                "        m->ppu_fetch_high_data = high;",
                "        m->ppu_fetch_high_data = high;\n"
                "        gbb_mutant_shared_high_data = high;",
                "shared-high-plane-latch")
            shared_latches = fetch_replace_once(shared_latches,
                "const uint8_t color = (uint8_t)(((m->ppu_fetch_low_data >> bit) & 1u) |\n"
                "                (((m->ppu_fetch_high_data >> bit) & 1u) << 1u));",
                "const uint8_t color = (uint8_t)(((gbb_mutant_shared_low_data >> bit) & 1u) |\n"
                "                (((gbb_mutant_shared_high_data >> bit) & 1u) << 1u));",
                "shared-plane-latches-read-at-push")
            advanced_blocked_push = fetch_replace_once(core,
                "    case PPU_FETCH_STAGE_PUSH: {\n"
                "        if (m->ppu_fifo_count > 8u) return;",
                "    case PPU_FETCH_STAGE_PUSH: {\n"
                "        if (m->ppu_fifo_count > 8u) {\n"
                "            m->ppu_fetch_enqueued = (uint16_t)(m->ppu_fetch_enqueued + 8u);\n"
                "            ++m->ppu_fetch_source_cursor;\n"
                "            return;\n"
                "        }",
                "advance-cursor-before-blocked-push")
            dropped_enqueue = fetch_replace_once(core,
                "            m->ppu_fifo[tail] = color;",
                "            if (!(m->ppu_fifo_count == 12u && m->ppu_fetch_enqueued == 16u &&\n"
                "                  m->ppu_fetch_source_cursor == 2u)) m->ppu_fifo[tail] = color;",
                "dropped-wrapped-enqueue")
            stale_lifecycle = fetch_replace_once(core,
                "            m->ppu_mode3_stall = 0u;\n"
                "            m->ppu_window_started = 0u;\n"
                "            m->ppu_fifo_count = 0;",
                "            m->ppu_mode3_stall = 0u;\n"
                "            /* mutant retains stale window-start latch */\n"
                "            m->ppu_fifo_count = 0;",
                "stale-window-start-after-lcd-off")
            mutants = (
                ("delayed-map-sampling", delayed_map, "map", False),
                ("merged-plane-bytes", merged_planes, "planes", False),
                ("late-reread-at-push", late_reread, "planes", False),
                ("correct-trace-wrong-output", output_only, "planes", True),
            )
            for label, mutant_source, case_id, trace_must_match in mutants:
                mutant_root = scratch / label
                mutant_root.mkdir()
                materialize_fetch_source(mutant_root, mutant_source, test, headers)
                exe = compile_fetch_source(mutant_root, compiler)
                evidence = check_fetch_mutant(exe, label, case_id, trace_must_match=trace_must_match)
                print(f"fetch mutant killed name={label} target={case_id} evidence={evidence}")
            window_mutants = (
                ("window-delayed-map-sampling", delayed_map, "window-map"),
                ("window-late-reread-at-push", late_reread, "window-planes"),
                ("output-time-source-switch", window_output_substitution, "window-map"),
                ("stale-window-cursor", stale_window_cursor, "window-map"),
            )
            for label, mutant_source, case_id in window_mutants:
                mutant_root = scratch / label
                mutant_root.mkdir()
                materialize_fetch_source(mutant_root, mutant_source, test, headers)
                exe = compile_fetch_source(mutant_root, compiler)
                evidence = check_fetch_mutant(exe, label, case_id)
                print(f"window mutant killed name={label} target={case_id} evidence={evidence}")
            startup_mutants = (
                ("constant-startup-delay", constant_startup, "fine-1"),
                ("delay-plus-second-discard", delayed_and_discarded, "fine-1"),
                ("repeated-scroll-sampling", repeated_scroll, "after"),
                ("premature-scroll-capture", premature_capture, "before"),
            )
            fifo_mutants = (
                ("shared-fetch-latches", shared_latches, "state",
                 "interleaved fetch latch changed machine A pixel"),
                ("advance-on-blocked-push", advanced_blocked_push,
                 "state", "full wrapped FIFO progress"),
                ("drop-wrapped-enqueue", dropped_enqueue,
                 "state", "full wrapped FIFO progress"),
                ("stale-lcd-lifecycle", stale_lifecycle,
                 "state", "LCD off clear"),
            )
            compiled_mutant_count = len(mutants) + len(window_mutants) + len(startup_mutants) + len(fifo_mutants)
            if compiled_mutant_count != 16:
                raise Reject(f"compiled fetch mutant inventory expected 16 cases; found {compiled_mutant_count}")
            for label, mutant_source, case_id in startup_mutants:
                mutant_root = scratch / label
                mutant_root.mkdir()
                materialize_fetch_source(mutant_root, mutant_source, test, headers)
                exe = compile_fetch_source(mutant_root, compiler)
                evidence = check_startup_mutant(exe, label, case_id)
                print(f"startup mutant killed name={label} target={case_id} evidence={evidence}")
            for label, mutant_source, target_kind, marker in fifo_mutants:
                mutant_root = scratch / label
                mutant_root.mkdir()
                materialize_fetch_source(mutant_root, mutant_source, test, headers,
                                         state_test if target_kind == "state" else None)
                if target_kind == "state":
                    exe = compile_fetch_state_source(mutant_root, compiler)
                    evidence = check_state_fetch_mutant(exe, label, marker)
                    target = "state_fetch_tracer"
                else:
                    exe = compile_fetch_source(mutant_root, compiler)
                    evidence = check_isolation_mutant(exe, label)
                    target = "ppu_fetch_isolation"
                print(f"FIFO mutant killed name={label} target={target} evidence={evidence}")
        print(f"PASS: immutable fetch/startup source-copy mutants killed by named assertions "
              f"source={rev} mutants=16")
        return 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU fetch mutant controls failed: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--audit", action="store_true")
    modes.add_argument("--check-source", action="store_true")
    modes.add_argument("--check-inventory", action="store_true")
    modes.add_argument("--self-test-admission", action="store_true")
    modes.add_argument("--check-packaging", action="store_true")
    modes.add_argument("--self-test-packaging", action="store_true")
    modes.add_argument("--check-boundaries", action="store_true")
    modes.add_argument("--self-test-boundaries", action="store_true")
    modes.add_argument("--self-test-offline", action="store_true")
    modes.add_argument("--self-test-offline-build", action="store_true")
    modes.add_argument("--check-admission", action="store_true")
    modes.add_argument("--run", action="store_true")
    modes.add_argument("--check-report", action="store_true")
    modes.add_argument("--check-evidence", action="store_true")
    modes.add_argument("--check-fetch-evidence", action="store_true")
    modes.add_argument("--check-object-evidence", action="store_true")
    modes.add_argument("--capture-phase27-gate", action="store_true")
    modes.add_argument("--self-test-evidence", action="store_true")
    modes.add_argument("--self-test-fetch-evidence", action="store_true")
    modes.add_argument("--self-test-object-evidence", action="store_true")
    modes.add_argument("--self-test-baseline-evidence", action="store_true")
    modes.add_argument("--self-test-runner-tracer", action="store_true")
    modes.add_argument("--self-test-outcomes", action="store_true")
    modes.add_argument("--self-test-protocol", action="store_true")
    modes.add_argument("--self-test-owned-controls", action="store_true")
    modes.add_argument("--self-test-fetch-controls", action="store_true")
    modes.add_argument("--self-test-fetch-mutants", action="store_true")
    modes.add_argument("--self-test-window-restart-mutants", action="store_true")
    modes.add_argument("--self-test-window-object-mutants", action="store_true")
    modes.add_argument("--self-test-object-progress-mutants", action="store_true")
    modes.add_argument("--self-test-output-160-mutants", action="store_true")
    parser.add_argument("--rev")
    parser.add_argument("--build-dir", type=pathlib.Path)
    parser.add_argument("--install-prefix", type=pathlib.Path)
    parser.add_argument("--report", type=pathlib.Path)
    parser.add_argument("--runner", type=pathlib.Path)
    parser.add_argument("--ppu-runner", type=pathlib.Path)
    parser.add_argument("--repo", type=pathlib.Path)
    parser.add_argument("--candidate-root", type=pathlib.Path)
    parser.add_argument("--planning-revision", help="exact Git revision for the published planning records")
    parser.add_argument("--stage", choices=("source",))
    parser.add_argument("--protocol-scope", choices=("parser", "report"))
    parser.add_argument("--owned-scope", choices=("pixel", "boundary", "shared-boundary", "cadence"))
    args = parser.parse_args(argv)
    if args.planning_revision is not None and not any((args.check_boundaries, args.self_test_boundaries,
            args.self_test_offline, args.self_test_evidence, args.self_test_baseline_evidence)):
        parser.error("--planning-revision applies only to boundary, offline, or evidence checks")
    if args.self_test_object_evidence:
        if any((args.rev, args.build_dir, args.install_prefix, args.report, args.runner,
                args.ppu_runner, args.repo, args.candidate_root, args.stage,
                args.protocol_scope, args.owned_scope)):
            parser.error("--self-test-object-evidence accepts no additional options")
        return self_test_object_evidence()
    if args.check_object_evidence:
        if args.rev is None:
            parser.error("--check-object-evidence requires --rev")
        if any((args.build_dir, args.install_prefix, args.report, args.runner, args.ppu_runner,
                args.repo, args.candidate_root, args.stage, args.protocol_scope, args.owned_scope)):
            parser.error("--check-object-evidence accepts only --rev")
        root = pathlib.Path.cwd().resolve(strict=True)
        return check_object_evidence(root, args.rev)
    if args.capture_phase27_gate:
        if args.rev is None:
            parser.error("--capture-phase27-gate requires --rev")
        if any((args.build_dir, args.install_prefix, args.report, args.runner, args.ppu_runner,
                args.candidate_root, args.stage, args.protocol_scope, args.owned_scope)):
            parser.error("--capture-phase27-gate accepts only --rev and optional --repo")
        root = (args.repo or pathlib.Path.cwd()).resolve(strict=True)
        return capture_phase27_gate(root, args.rev)
    mutant_repo_modes = (args.self_test_fetch_mutants or args.self_test_window_restart_mutants or
                         args.self_test_window_object_mutants or args.self_test_object_progress_mutants or
                         args.self_test_output_160_mutants)
    if args.repo is not None and not mutant_repo_modes:
        parser.error("--repo applies only to immutable source-copy mutant self-tests")
    if args.self_test_fetch_evidence:
        if any((args.rev, args.build_dir, args.install_prefix, args.report, args.runner, args.ppu_runner,
                args.candidate_root, args.stage, args.protocol_scope, args.owned_scope)):
            parser.error("--self-test-fetch-evidence accepts no other options")
        return self_test_fetch_evidence()
    if args.check_fetch_evidence:
        if args.rev is None:
            parser.error("--check-fetch-evidence requires --rev")
        if any((args.build_dir, args.install_prefix, args.report, args.runner, args.ppu_runner,
                args.candidate_root, args.stage, args.protocol_scope, args.owned_scope)):
            parser.error("--check-fetch-evidence accepts only --rev")
        root = pathlib.Path.cwd().resolve(strict=True)
        return check_fetch_evidence(root, args.rev)
    if args.self_test_evidence or args.self_test_baseline_evidence:
        if (args.rev is not None or args.build_dir is not None or args.install_prefix is not None or
                args.report is not None or args.runner is not None or args.ppu_runner is not None or
                args.stage is not None or args.protocol_scope is not None or args.owned_scope is not None):
            parser.error("evidence self-tests accept only --candidate-root and --planning-revision")
        candidate_root = args.candidate_root or pathlib.Path(__file__).resolve().parents[2]
        if args.self_test_evidence and args.candidate_root is None:
            parser.error("--self-test-evidence requires --candidate-root")
        if args.self_test_evidence:
            return self_test_evidence(candidate_root, args.planning_revision)
        return self_test_baseline_evidence(candidate_root, args.planning_revision)
    if args.check_evidence:
        if args.rev is None:
            parser.error("--check-evidence requires --rev")
        if any((args.build_dir, args.install_prefix, args.report, args.runner, args.ppu_runner,
                args.candidate_root, args.stage, args.protocol_scope, args.owned_scope)):
            parser.error("--check-evidence accepts only --rev")
        root = pathlib.Path.cwd().resolve(strict=True)
        return check_evidence(root, args.rev)
    if args.self_test_packaging:
        if (args.rev is not None or args.install_prefix is not None or args.report is not None or
                args.runner is not None or args.ppu_runner is not None or args.candidate_root is not None or
                args.stage is not None or args.protocol_scope is not None or args.owned_scope is not None):
            parser.error("--self-test-packaging accepts only --build-dir")
        root = pathlib.Path(__file__).resolve().parents[2]
        try:
            return self_test_packaging(root, args.build_dir or root / "build")
        except (Reject, OSError, subprocess.SubprocessError) as error:
            print(f"PPU packaging self-test rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
            return 1
    if args.check_packaging:
        if args.rev is None or args.build_dir is None or args.install_prefix is None:
            parser.error("--check-packaging requires --rev, --build-dir, and --install-prefix")
        if any((args.report, args.runner, args.ppu_runner, args.candidate_root, args.stage,
                args.protocol_scope, args.owned_scope)):
            parser.error("--check-packaging does not accept runner, report, or candidate options")
        root = pathlib.Path.cwd().resolve(strict=True)
        return check_packaging(root, args.rev, args.build_dir, args.install_prefix)
    if args.self_test_boundaries or args.self_test_offline or args.self_test_offline_build:
        if (args.rev is not None or args.build_dir is not None or args.install_prefix is not None or
                args.report is not None or args.runner is not None or args.ppu_runner is not None or
                args.candidate_root is not None or args.stage is not None or args.protocol_scope is not None or
                args.owned_scope is not None):
            parser.error("boundary/offline self-tests accept only --planning-revision")
        root = pathlib.Path(__file__).resolve().parents[2]
        try:
            if args.self_test_boundaries:
                return self_test_boundaries(root, args.planning_revision)
            return self_test_offline(
                root,
                configure_testing=args.self_test_offline,
                build_runner=args.self_test_offline_build,
                planning_revision=args.planning_revision,
            )
        except (Reject, OSError, subprocess.SubprocessError) as error:
            label = "boundary" if args.self_test_boundaries else "offline"
            limit = 2048 if (args.self_test_offline or args.self_test_offline_build) else MAX_REASON_CHARS
            print(f"PPU {label} self-test rejected: {str(error)[:limit]}", file=sys.stderr)
            return 1
    if args.check_boundaries:
        if args.rev is None:
            parser.error("--check-boundaries requires --rev")
        if (args.build_dir is not None or args.install_prefix is not None or args.report is not None or
                args.runner is not None or args.ppu_runner is not None or args.candidate_root is not None or
                args.stage is not None or args.protocol_scope is not None or args.owned_scope is not None):
            parser.error("--check-boundaries accepts only --rev and --planning-revision")
        root = pathlib.Path.cwd().resolve(strict=True)
        return check_boundaries(root, args.rev, args.planning_revision)
    if args.build_dir is not None or args.install_prefix is not None:
        parser.error("--build-dir/--install-prefix apply only to packaging modes")
    if args.self_test_fetch_controls:
        if (args.ppu_runner is None or args.rev is not None or args.report is not None or
                args.runner is not None or args.candidate_root is not None or args.stage is not None or
                args.protocol_scope is not None or args.owned_scope is not None or args.repo is not None):
            parser.error("--self-test-fetch-controls requires only --ppu-runner")
        return self_test_fetch_controls(args.ppu_runner)
    if args.self_test_fetch_mutants:
        if (args.rev is None or args.ppu_runner is not None or args.report is not None or
                args.runner is not None or args.candidate_root is not None or args.stage is not None or
                args.protocol_scope is not None or args.owned_scope is not None):
            parser.error("--self-test-fetch-mutants requires --rev and optional --repo")
        return self_test_fetch_mutants(args.rev, (args.repo or pathlib.Path.cwd()).resolve(strict=True))
    if args.self_test_window_restart_mutants or args.self_test_window_object_mutants:
        if (args.rev is None or args.build_dir is not None or args.install_prefix is not None or
                args.report is not None or args.runner is not None or args.ppu_runner is not None or
                args.candidate_root is not None or args.stage is not None or
                args.protocol_scope is not None or args.owned_scope is not None):
            parser.error("window restart/object mutant controls require --rev and optional --repo")
        repo = (args.repo or pathlib.Path.cwd()).resolve(strict=True)
        if args.self_test_window_restart_mutants:
            return self_test_window_restart_mutants(args.rev, repo)
        return self_test_window_object_mutants(args.rev, repo)
    if args.self_test_object_progress_mutants or args.self_test_output_160_mutants:
        if (args.rev is None or args.ppu_runner is not None or args.report is not None or
                args.runner is not None or args.candidate_root is not None or args.stage is not None or
                args.protocol_scope is not None or args.owned_scope is not None):
            parser.error("object/output mutant self-tests require --rev and optional --repo")
        repo = (args.repo or pathlib.Path.cwd()).resolve(strict=True)
        if args.self_test_object_progress_mutants:
            return self_test_object_progress_mutants(args.rev, repo)
        return self_test_output_160_mutants(args.rev, repo)
    if args.self_test_owned_controls:
        if (args.ppu_runner is None or args.rev is not None or args.report is not None or
                args.runner is not None or args.candidate_root is not None or args.stage is not None or
                args.protocol_scope is not None):
            parser.error("--self-test-owned-controls requires only --ppu-runner")
        return self_test_owned_controls(args.ppu_runner, args.owned_scope)
    if args.ppu_runner is not None or args.owned_scope is not None:
        parser.error("--ppu-runner/--owned-scope apply only to --self-test-owned-controls")
    if args.self_test_protocol:
        if (args.rev is not None or args.report is not None or args.runner is not None or
                args.candidate_root is not None or args.stage is not None):
            parser.error("--self-test-protocol does not accept immutable-runner arguments")
        return self_test_protocol(args.protocol_scope)
    if args.protocol_scope is not None:
        parser.error("--protocol-scope requires --self-test-protocol")
    if args.self_test_admission:
        if args.candidate_root is not None or args.stage is not None:
            if args.candidate_root is None or args.stage != "source":
                parser.error("--candidate-root requires --stage source")
            return candidate_source_self_test(args.candidate_root)
        if args.rev is not None or args.report is not None:
            parser.error("--rev and --report do not apply to --self-test-admission")
        if args.runner is not None:
            parser.error("--runner applies only to runner modes")
        return candidate_source_self_test(pathlib.Path(__file__).resolve().parents[2])
    if args.check_inventory:
        if args.rev is not None or args.report is not None or args.stage is not None or args.runner is not None:
            parser.error("--rev, --report, --stage, and --runner do not apply to --check-inventory")
        if args.candidate_root is None:
            parser.error("--candidate-root is required for --check-inventory")
        return check_candidate_inventory(args.candidate_root)
    if args.self_test_runner_tracer or args.self_test_outcomes:
        if args.runner is None or args.rev is not None or args.report is not None or args.candidate_root is not None or args.stage is not None:
            parser.error("runner self-tests require only --runner")
        if args.self_test_runner_tracer:
            return self_test_runner_tracer(args.runner)
        return self_test_outcomes(args.runner)
    if args.rev is None:
        parser.error("--rev is required for immutable checks")
    if args.candidate_root is not None or args.stage is not None:
        parser.error("--candidate-root/--stage apply only to --self-test-admission")
    root = pathlib.Path.cwd().resolve(strict=True)
    try:
        if args.check_admission:
            if args.report is not None or args.runner is not None:
                parser.error("--report/--runner do not apply to --check-admission")
            return check_admission(root, args.rev)
        if args.run:
            if args.runner is None or args.report is None:
                parser.error("--run requires --runner and --report")
            return make_execution_report(root, args.rev, args.runner, args.report)
        if args.check_report:
            if args.report is None or args.runner is not None:
                parser.error("--check-report requires --report and does not accept --runner")
            return check_report(root, args.rev, args.report)
        if args.check_source:
            if args.report is not None or args.runner is not None:
                parser.error("--report/--runner do not apply to --check-source")
            return source_check(root, args.rev)
        if args.runner is not None:
            parser.error("--runner applies only to --run or --self-test-runner-tracer")
        if args.report is None:
            parser.error("--report is required for --audit")
        return audit_report(root, args.rev, args.report)
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU fixture check rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
