#!/usr/bin/env python3
"""Fail-closed source-stage audit for the fixed Phase 25 PPU fixture set."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from typing import Any


MAX_MANIFEST_BYTES = 1024 * 1024
MAX_SOURCES_BYTES = 256 * 1024
MAX_CLOSURE_FILE_BYTES = 16 * 1024 * 1024
MAX_CLOSURE_TOTAL_BYTES = 16 * 1024 * 1024
MAX_ROM_BYTES = 1024 * 1024
MAX_REFERENCE_BYTES = 1024 * 1024
MAX_REASON_CHARS = 256
GIT_TIMEOUT_SECONDS = 10
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")

MEALYBUG_COMMIT = "70e88fb90b59d19dfbb9c3ac36c64105202bb1f4"
MEALYBUG_TREE = "a512db5fa7e09abb34046e754e989dfb928aec0e"
MOONEYE_COMMIT = "31510e12eea6286d36eea060a6adde755e1067aa"
MOONEYE_TREE = "2b8c52424a49a2a7466cf631fd8992c53d0de2fa"

# This inventory is trusted checker code. The manifest cannot remove or rename a row.
INVENTORY = (
    ("mealybug:m3_bgp_change", "mealybug", "src/ppu/m3_bgp_change.asm", "author_emulator_image"),
    ("mealybug:m3_scx_low_3_bits", "mealybug", "src/ppu/m3_scx_low_3_bits.asm", "author_emulator_image"),
    ("mealybug:m3_lcdc_tile_sel_change", "mealybug", "src/ppu/m3_lcdc_tile_sel_change.asm", "author_emulator_image"),
    ("mealybug:m3_window_timing_wx_0", "mealybug", "src/ppu/m3_window_timing_wx_0.asm", "author_emulator_image"),
    ("mealybug:m3_lcdc_obj_size_change_scx", "mealybug", "src/ppu/m3_lcdc_obj_size_change_scx.asm", "author_emulator_image"),
    ("mooneye:acceptance/ppu/intr_2_mode3_timing.s", "mooneye", "acceptance/ppu/intr_2_mode3_timing.s", "author_attested_hardware_expectation"),
    ("mooneye:acceptance/ppu/intr_2_mode0_timing.s", "mooneye", "acceptance/ppu/intr_2_mode0_timing.s", "author_attested_hardware_expectation"),
    ("mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s", "mooneye", "acceptance/ppu/hblank_ly_scx_timing-GS.s", "author_attested_hardware_expectation"),
    ("mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s", "mooneye", "acceptance/ppu/intr_2_mode0_timing_sprites.s", "author_attested_hardware_expectation"),
)
EXPECTED_IDS = tuple(row[0] for row in INVENTORY)
MANIFEST_PATH = "fixtures/ppu/manifest.json"
SOURCES_PATH = "fixtures/ppu/SOURCES.md"
SOURCE_CANDIDATE_FILES = (MANIFEST_PATH, SOURCES_PATH)


def fixed_payload_paths(expected: tuple[str, str, str, str]) -> tuple[str, str | None]:
    _case_id, family, source_path, _oracle_class = expected
    name = pathlib.PurePosixPath(source_path).stem
    rom_path = f"fixtures/ppu/payloads/{family}/{name}.gb"
    reference_path = f"fixtures/ppu/references/mealybug/{name}.png" if family == "mealybug" else None
    return rom_path, reference_path

TOP_KEYS = {"schema_version", "inventory"}
CASE_KEYS = {"id", "family", "source_path", "expected_model", "oracle_class", "eligibility", "qualification"}
ELIGIBILITY_KEYS = {"status", "reason"}
QUALIFICATION_KEYS = {"source", "rights", "model", "tool", "protocol", "budget", "payload"}
SOURCE_KEYS = {"commit", "tree", "evidence_ref", "closure"}
CLOSURE_KEYS = {"path", "size_bytes", "sha256", "notice_ref"}
RIGHTS_KEYS = {"status", "evidence_ref", "notice_ref", "notice_sha256"}
MODEL_KEYS = {"status", "expected_model", "evidence_ref", "claim"}
TOOL_KEYS = {"name", "source_ref", "revision", "tree", "version", "command", "flags", "patches"}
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


def fixed_pin(family: str) -> tuple[str, str]:
    return (MEALYBUG_COMMIT, MEALYBUG_TREE) if family == "mealybug" else (MOONEYE_COMMIT, MOONEYE_TREE)


def case_record(value: object, expected: tuple[str, str, str, str], sources: str,
                root: pathlib.Path, rev: str) -> dict[str, Any]:
    case = keys(value, CASE_KEYS, f"case {expected[0]}")
    case_id, family, source_path, oracle_class = expected
    if (case["id"], case["family"], case["source_path"], case["expected_model"], case["oracle_class"]) != (
        case_id, family, source_path, "DMG-CPU-B", oracle_class
    ):
        raise Reject(f"{case_id}: fixed identity, source mapping, model, or oracle class changed")

    eligibility = keys(case["eligibility"], ELIGIBILITY_KEYS, f"{case_id}.eligibility")
    if eligibility["status"] not in ("pending", "ineligible", "eligible"):
        raise Reject(f"{case_id}: invalid eligibility status")
    reason = eligibility["reason"]
    if reason is not None:
        text(reason, f"{case_id}.eligibility.reason", limit=MAX_REASON_CHARS)
    if eligibility["status"] == "eligible" and reason is not None:
        raise Reject(f"{case_id}: eligible record cannot carry a blocker reason")
    if eligibility["status"] != "eligible" and reason is None:
        raise Reject(f"{case_id}: non-eligible record needs an explicit reason")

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
    closure = source["closure"]
    if not isinstance(closure, list) or not closure or len(closure) > 256:
        raise Reject(f"{case_id}: source closure must contain 1..256 entries")
    seen_paths: set[str] = set()
    closure_total = 0
    source_present = False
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
        for marker in (entry_path, str(size), entry_digest, notice):
            if marker not in sources:
                raise Reject(f"{case_id}: source closure is not fully bound in SOURCES.md ({entry_path})")
    if not source_present:
        raise Reject(f"{case_id}: fixed source file is absent from source closure")

    if rights["status"] != "affirmative":
        raise Reject(f"{case_id}: no affirmative rights evidence")
    rights_ref = evidence_ref(rights["evidence_ref"], sources, f"{case_id}.rights.evidence_ref")
    notice_ref = evidence_ref(rights["notice_ref"], sources, f"{case_id}.rights.notice_ref")
    notice_digest = digest(rights["notice_sha256"], f"{case_id}.rights.notice_sha256")
    if notice_digest not in sources:
        raise Reject(f"{case_id}: notice digest is not bound in SOURCES.md")

    if model["status"] != "affirmative" or model["expected_model"] != "DMG-CPU-B":
        raise Reject(f"{case_id}: exact DMG-CPU-B applicability is unresolved")
    model_ref = evidence_ref(model["evidence_ref"], sources, f"{case_id}.model.evidence_ref")
    claim = text(model["claim"], f"{case_id}.model.claim", limit=MAX_REASON_CHARS)
    if claim not in sources:
        raise Reject(f"{case_id}: model claim is not bound in SOURCES.md")

    tool_name = text(tool["name"], f"{case_id}.tool.name", limit=128)
    tool_ref = evidence_ref(tool["source_ref"], sources, f"{case_id}.tool.source_ref")
    tool_revision = digest(tool["revision"], f"{case_id}.tool.revision", HEX40)
    tool_tree = digest(tool["tree"], f"{case_id}.tool.tree", HEX40)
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
    for marker in (tool_name, tool_revision, tool_tree, tool_version, command):
        if marker not in sources:
            raise Reject(f"{case_id}: pinned tool identity/recipe is not bound in SOURCES.md")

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
        rom_bytes = bounded_git_blob(root, rev, rom_path, MAX_ROM_BYTES)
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
    if eligibility["status"] == "eligible" and not payload_complete:
        raise Reject(f"{case_id}: cannot be eligible while payload admission is pending")

    return {
        "id": case_id,
        "family": family,
        "expected_model": "DMG-CPU-B",
        "oracle_class": oracle_class,
        "source_qualified": True,
        "payload_admitted": payload_complete,
        "eligible": eligibility["status"] == "eligible",
        "blocker": reason,
        "source_evidence": rights_ref,
        "model_evidence": model_ref,
        "tool_evidence": tool_ref,
        "notice_evidence": notice_ref,
        "budget_half_dots": half_dots,
        "budget_wall_seconds": float(wall),
    }


def validate_manifest(raw: bytes, sources_raw: bytes, root: pathlib.Path,
                      rev: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    try:
        sources = sources_raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise Reject("SOURCES.md is not valid UTF-8") from None
    if len(sources_raw) > MAX_SOURCES_BYTES:
        raise Reject(f"SOURCES.md exceeds {MAX_SOURCES_BYTES} bytes")
    manifest = strict_json(raw, "manifest")
    manifest = keys(manifest, TOP_KEYS, "manifest")
    if type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1:
        raise Reject("schema_version must be integer 1")
    rows = manifest["inventory"]
    if not isinstance(rows, list) or len(rows) != len(INVENTORY):
        raise Reject("manifest inventory must contain exactly nine rows")
    if [row.get("id") if isinstance(row, dict) else None for row in rows] != list(EXPECTED_IDS):
        raise Reject("manifest inventory IDs/order differ from the fixed nine-case inventory")
    audited = []
    for raw_case, expected in zip(rows, INVENTORY):
        try:
            audited.append(case_record(raw_case, expected, sources, root, rev))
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
    return validate_manifest(manifest_raw, sources_raw, root, rev)


def fallback_report(rev: str | None, message: str) -> dict[str, Any]:
    cases = []
    for case_id, family, _source, oracle in INVENTORY:
        cases.append({"id": case_id, "family": family, "expected_model": "DMG-CPU-B",
                      "oracle_class": oracle, "source_qualified": False,
                      "payload_admitted": False, "eligible": False,
                      "blocker": message[:MAX_REASON_CHARS]})
    return {"schema_version": 1, "revision": rev, "cases": cases,
            "counts": {"required": 9, "source_qualified": 0, "eligible": 0,
                       "mealybug_required": 5, "mealybug_eligible": 0,
                       "mooneye_required": 4, "mooneye_eligible": 0}}


def audit_report(root: pathlib.Path, rev: str, report_path: pathlib.Path) -> int:
    resolved = revision(root, rev)
    try:
        _manifest, audited = immutable_check(root, resolved)
        blockers = [case for case in audited if not case["eligible"]]
        report = {
            "schema_version": 1,
            "revision": resolved,
            "cases": audited,
            "counts": {
                "required": len(audited),
                "source_qualified": sum(case["source_qualified"] for case in audited),
                "eligible": sum(case["eligible"] for case in audited),
                "mealybug_required": 5,
                "mealybug_eligible": sum(case["eligible"] for case in audited if case["family"] == "mealybug"),
                "mooneye_required": 4,
                "mooneye_eligible": sum(case["eligible"] for case in audited if case["family"] == "mooneye"),
            },
        }
        if any(case["family"] == "mealybug" for case in audited) is False or any(case["family"] == "mooneye" for case in audited) is False:
            raise Reject("family denominator missing")
        if blockers:
            code = 1
        else:
            code = 0
    except (Reject, OSError, subprocess.SubprocessError) as error:
        report = fallback_report(resolved, str(error))
        code = 1
    atomic_json(report_path, report)
    print(f"PPU fixture audit: {report['counts']['eligible']}/9 eligible; report={report_path}")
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
    print(f"PPU source qualification: {qualified}/9 cases have complete bound source-stage evidence")
    return 0 if qualified == 9 else 1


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
            "eligibility": {"status": "ineligible", "reason": "synthetic source-only control; payload intentionally pending"},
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


def run_cli(root: pathlib.Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(pathlib.Path(__file__).resolve()), *args],
                          cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=GIT_TIMEOUT_SECONDS, check=False)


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
        if found != set(SOURCE_CANDIDATE_FILES):
            extra = sorted(found ^ set(SOURCE_CANDIDATE_FILES))
            raise Reject(f"candidate PPU file inventory differs from fixed metadata set: {extra[0] if extra else 'fixtures/ppu'}")
        manifest_raw = candidate_file_bytes(root, MANIFEST_PATH, MAX_MANIFEST_BYTES)
        sources_raw = candidate_file_bytes(root, SOURCES_PATH, MAX_SOURCES_BYTES)
        validate_inventory_candidate(manifest_raw, sources_raw)
        print(f"PASS: PPU fixture inventory count={len(INVENTORY)}")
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
        case["eligibility"] = {"status": "eligible", "reason": None}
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


def snapshot_candidate(source_root: pathlib.Path, destination: pathlib.Path) -> str:
    source_root = source_root.resolve(strict=True)
    total = 0
    files: list[tuple[pathlib.Path, str, bytes]] = []
    for relative in SOURCE_CANDIDATE_FILES:
        source = source_root.joinpath(*pathlib.PurePosixPath(relative).parts)
        try:
            metadata = source.lstat()
        except OSError as error:
            raise Reject(f"candidate source file unavailable: {relative}: {error.strerror}") from None
        if pathlib.Path(source).is_symlink() or not source.is_file():
            raise Reject(f"candidate source file is not a regular non-symlink file: {relative}")
        resolved = source.resolve(strict=True)
        try:
            resolved.relative_to(source_root)
        except ValueError:
            raise Reject(f"candidate file escapes root: {relative}") from None
        size = metadata.st_size
        limit = MAX_MANIFEST_BYTES if relative == MANIFEST_PATH else MAX_SOURCES_BYTES
        if size > limit:
            raise Reject(f"candidate source file exceeds bound: {relative}")
        data = source.read_bytes()
        if len(data) != size:
            raise Reject(f"candidate source changed while being read: {relative}")
        total += size
        if total > MAX_CLOSURE_TOTAL_BYTES:
            raise Reject("candidate evidence closure exceeds total byte bound")
        files.append((source, relative, data))

    destination.mkdir(parents=True, exist_ok=True)
    git_run(destination, "init", "--quiet", env=fixture_env())
    for _source, relative, data in files:
        target = destination.joinpath(*pathlib.PurePosixPath(relative).parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    git_run(destination, "add", "--", *SOURCE_CANDIDATE_FILES, env=fixture_env())
    git_run(destination, "commit", "--quiet", "-m", "candidate PPU source evidence", env=fixture_env())
    return git_run(destination, "rev-parse", "HEAD", env=fixture_env()).stdout.decode().strip()


def candidate_source_self_test(candidate_root: pathlib.Path) -> int:
    try:
        with tempfile.TemporaryDirectory(prefix="gabbaboy-gb25-01-candidate-") as temporary:
            fixture = pathlib.Path(temporary) / "current-candidate"
            rev = snapshot_candidate(candidate_root, fixture)
            positive_manifest, positive_sources = synthetic_complete()
            positive_repo = pathlib.Path(temporary) / "source-stage-positive"
            positive_rev = init_candidate(positive_repo, positive_manifest, positive_sources)
            assert_check(positive_repo, positive_rev, True, "candidate-stage-source-positive")
            # The exact candidate is checked only after its bytes have been committed to a private snapshot.
            result = run_cli(fixture, "--check-source", "--rev", rev)
            qualified = result.returncode == 0
            # A second immutable snapshot proves deletion of a required rights binding is rejected.
            candidate_manifest = strict_json((fixture / MANIFEST_PATH).read_bytes(), "candidate manifest")
            candidate_sources = (fixture / SOURCES_PATH).read_text(encoding="utf-8")
            mutated = copy.deepcopy(candidate_manifest)
            if isinstance(mutated.get("inventory"), list) and mutated["inventory"]:
                mutated["inventory"][0]["qualification"]["rights"]["status"] = "unknown"
            negative = pathlib.Path(temporary) / "candidate-rights-negative"
            negative_rev = init_candidate(negative, mutated, candidate_sources)
            assert_check(negative, negative_rev, False, "candidate-missing-rights-binding")
            detail = (result.stdout + result.stderr).decode("utf-8", "replace")[:MAX_REASON_CHARS]
            if not qualified:
                print(f"Candidate source qualification rejected (expected blocker): {detail}", file=sys.stderr)
                return 1
            print("Candidate source qualification passed against its immutable snapshot")
            return 0
    except (Reject, OSError, subprocess.SubprocessError, UnicodeDecodeError) as error:
        print(f"Candidate admission self-test failed: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--audit", action="store_true")
    modes.add_argument("--check-source", action="store_true")
    modes.add_argument("--check-inventory", action="store_true")
    modes.add_argument("--self-test-admission", action="store_true")
    parser.add_argument("--rev")
    parser.add_argument("--report", type=pathlib.Path)
    parser.add_argument("--candidate-root", type=pathlib.Path)
    parser.add_argument("--stage", choices=("source",))
    args = parser.parse_args(argv)
    if args.self_test_admission:
        if args.candidate_root is not None or args.stage is not None:
            if args.candidate_root is None or args.stage != "source":
                parser.error("--candidate-root requires --stage source")
            return candidate_source_self_test(args.candidate_root)
        if args.rev is not None or args.report is not None:
            parser.error("--rev and --report do not apply to --self-test-admission")
        return self_test_admission()
    if args.check_inventory:
        if args.rev is not None or args.report is not None or args.stage is not None:
            parser.error("--rev, --report, and --stage do not apply to --check-inventory")
        if args.candidate_root is None:
            parser.error("--candidate-root is required for --check-inventory")
        return check_candidate_inventory(args.candidate_root)
    if args.rev is None:
        parser.error("--rev is required for immutable checks")
    if args.candidate_root is not None or args.stage is not None:
        parser.error("--candidate-root/--stage apply only to --self-test-admission")
    root = pathlib.Path.cwd().resolve(strict=True)
    try:
        if args.check_source:
            if args.report is not None:
                parser.error("--report applies only to --audit")
            return source_check(root, args.rev)
        if args.report is None:
            parser.error("--report is required for --audit")
        return audit_report(root, args.rev, args.report)
    except (Reject, OSError, subprocess.SubprocessError) as error:
        print(f"PPU fixture check rejected: {str(error)[:MAX_REASON_CHARS]}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
