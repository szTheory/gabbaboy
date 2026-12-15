#!/usr/bin/env python3
"""Run and check immutable-revision native save-state fork evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path, PurePosixPath, PureWindowsPath


ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = "tests/data/state-forks.json"
ROM_SUFFIXES = (".gb", ".gbc")
REVISION = re.compile(r"^[0-9a-f]{40}$")
PPU_MANIFEST_PATH = "fixtures/ppu/manifest.json"
PPU_MANIFEST_SHA256 = "2daca3d2eedbbd3035154056c42ae3c82f2abcb7e6190aa07e077f6ce9d2ccd0"
PPU_MANIFEST_MAX_BYTES = 1024 * 1024
PPU_ROM_MAX_BYTES = 1024 * 1024
PPU_ACTIVE_IDS = (
    "mooneye:acceptance/ppu/intr_2_mode3_timing.s",
    "mooneye:acceptance/ppu/intr_2_mode0_timing.s",
    "mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s",
    "mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s",
)
PPU_EXCLUDED_IDS = (
    "mealybug:m3_bgp_change",
    "mealybug:m3_scx_low_3_bits",
    "mealybug:m3_lcdc_tile_sel_change",
    "mealybug:m3_window_timing_wx_0",
    "mealybug:m3_lcdc_obj_size_change_scx",
)
EXPECTED_CONTINUATION_CASES = 153
FETCH_MUTANT_OUTPUT_MAX_BYTES = 32 * 1024
FETCH_MUTANT_DIAGNOSTIC_SAMPLE_BYTES = 2048
FETCH_MUTANT_DIAGNOSTIC_FIELD = "ppu_fetch_high_address"
FETCH_CUT_FIXTURE_IDS = (
    "dmg_fetch_startup",
    "dmg_fetch_map_address",
    "dmg_fetch_low_address",
    "dmg_fetch_low_data",
    "dmg_fetch_high_address",
    "dmg_fetch_latched_window",
    "dmg_fetch_wrapped_ring_current",
    "dmg_fetch_seeded_push_current",
    "dmg_fetch_drain",
    "dmg_object_wait",
    "dmg_object_low_address",
    "dmg_object_low_data",
    "dmg_object_high_address",
    "dmg_object_high_data",
    "dmg_object_merge",
    "dmg_object_overlap",
    "dmg_window_history",
    "dmg_window_restart",
)
FETCH_CUT_REQUIRED_CATEGORIES = {
    "dmg_object_wait": {"ppu_fifo_window", "ppu_object_fetch", "ppu_window_history"},
    "dmg_object_low_address": {"ppu_fifo_window", "ppu_object_fetch", "ppu_window_history"},
    "dmg_object_low_data": {"ppu_fifo_window", "ppu_object_fetch", "ppu_window_history"},
    "dmg_object_high_address": {"ppu_fifo_window", "ppu_object_fetch", "ppu_window_history"},
    "dmg_object_high_data": {"ppu_fifo_window", "ppu_object_fetch", "ppu_window_history"},
    "dmg_object_merge": {"ppu_fifo_window", "ppu_object_fetch", "ppu_window_history"},
    "dmg_object_overlap": {"ppu_fifo_window", "ppu_object_fetch", "ppu_object_pending", "ppu_window_history"},
    "dmg_window_history": {"ppu_window_history"},
    "dmg_window_restart": {"ppu_object_pending", "ppu_window_restart"},
}
FETCH_CUT_REQUIRED_FIELDS = {
    "dmg_object_wait": {"ppu_objects_stalled", "ppu_object_fetch_stage", "ppu_object_fetch_row",
                         "ppu_object_fetch_tile", "ppu_dmg_object_wait", "ppu_dmg_object_progress"},
    "dmg_object_low_address": {"ppu_objects_stalled", "ppu_object_fetch_stage", "ppu_object_fetch_row",
                                "ppu_object_fetch_tile", "ppu_dmg_fetch_owner", "ppu_dmg_object_progress"},
    "dmg_object_low_data": {"ppu_objects_stalled", "ppu_object_fetch_stage", "ppu_object_fetch_row",
                             "ppu_object_fetch_tile", "ppu_object_fetch_low_address",
                             "ppu_dmg_fetch_owner", "ppu_dmg_object_progress"},
    "dmg_object_high_address": {"ppu_objects_stalled", "ppu_object_fetch_stage", "ppu_object_fetch_row",
                                 "ppu_object_fetch_tile", "ppu_object_fetch_low_address",
                                 "ppu_object_fetch_low_data", "ppu_dmg_fetch_owner",
                                 "ppu_dmg_object_progress"},
    "dmg_object_high_data": {"ppu_objects_stalled", "ppu_object_fetch_stage", "ppu_object_fetch_row",
                              "ppu_object_fetch_tile", "ppu_object_fetch_low_address",
                              "ppu_object_fetch_low_data", "ppu_object_fetch_high_address",
                              "ppu_dmg_fetch_owner", "ppu_dmg_object_progress"},
    "dmg_object_merge": {"ppu_objects_stalled", "ppu_object_fetch_stage", "ppu_object_fetch_row",
                          "ppu_object_fetch_tile", "ppu_object_fetch_low_address",
                          "ppu_object_fetch_low_data", "ppu_object_fetch_high_address",
                          "ppu_object_fetch_high_data", "ppu_dmg_fetch_owner",
                          "ppu_dmg_object_progress"},
    "dmg_object_overlap": {"ppu_objects_stalled", "ppu_object_fetch_stage", "ppu_object_fetch_slot",
                            "ppu_object_fetch_row", "ppu_object_fetch_tile", "ppu_object_pending_raw",
                            "ppu_object_pending_attributes", "ppu_object_pending_index",
                            "ppu_dmg_object_wait", "ppu_dmg_object_progress", "ppu_window_y_triggered"},
    "dmg_window_history": {"ppu_window_started", "ppu_window_line", "ppu_window_line_drawn",
                            "ppu_window_y_triggered"},
    "dmg_window_restart": {"ppu_output_x", "ppu_window_started", "ppu_window_y_triggered",
                            "ppu_object_pending_raw", "ppu_object_pending_attributes",
                            "ppu_object_pending_index"},
}
FETCH_CUT_SERIALIZED_FIELDS = {
    "ppu_fetch_map_address", "ppu_fetch_map_row", "ppu_fetch_tile",
    "ppu_fetch_low_address", "ppu_fetch_low_data", "ppu_fetch_high_address",
    "ppu_fetch_high_data", "ppu_fetch_source", "ppu_fetch_source_cursor",
    "ppu_object_fetch_stage", "ppu_object_fetch_slot", "ppu_object_fetch_row",
    "ppu_object_fetch_tile", "ppu_object_fetch_low_address",
    "ppu_object_fetch_low_data", "ppu_object_fetch_high_address",
    "ppu_object_fetch_high_data", "ppu_object_pending_raw",
    "ppu_object_pending_attributes", "ppu_object_pending_index",
    "ppu_dmg_fetch_owner", "ppu_dmg_object_wait", "ppu_dmg_object_progress",
    "ppu_window_y_triggered",
}
FETCH_LEGACY_STATE_FIELDS = {
    "ppu_fetch_enqueued", "ppu_fetch_phase", "ppu_fetch_stage",
}
FETCH_OMISSION_CONTRACT = {
    "ppu_fetch_map_address": ("generated:dmg_fetch_map_address:dmg", "post-load-canonical-state-bytes"),
    "ppu_fetch_map_row": ("generated:dmg_fetch_map_address:dmg", "post-load-canonical-state-bytes"),
    "ppu_fetch_tile": ("generated:dmg_fetch_low_address:dmg", "post-load-canonical-state-bytes"),
    "ppu_fetch_low_address": ("generated:dmg_fetch_low_data:dmg", "post-load-canonical-state-bytes"),
    "ppu_fetch_low_data": ("generated:dmg_fetch_high_address:dmg", "post-load-canonical-state-bytes"),
    "ppu_fetch_high_address": ("generated:dmg_fetch_latched_window:dmg", "post-load-canonical-state-bytes"),
    "ppu_fetch_high_data": ("generated:dmg_fetch_drain:dmg", "post-load-canonical-state-bytes"),
    "ppu_fetch_source": ("generated:dmg_fetch_map_address:dmg", "post-load-canonical-save-rejected"),
    "ppu_fetch_source_cursor": ("generated:dmg_fetch_wrapped_ring_current:dmg", "post-load-canonical-state-bytes"),
    "ppu_object_fetch_stage": ("generated:dmg_object_low_data:dmg", "post-load-canonical-save-rejected"),
    "ppu_object_fetch_slot": ("generated:dmg_object_overlap:dmg", "post-load-canonical-save-rejected"),
    "ppu_object_fetch_row": ("generated:dmg_object_low_data:dmg", "post-load-canonical-save-rejected"),
    "ppu_object_fetch_tile": ("generated:dmg_object_low_data:dmg", "post-load-canonical-save-rejected"),
    "ppu_object_fetch_low_address": ("generated:dmg_object_low_data:dmg", "post-load-canonical-save-rejected"),
    "ppu_object_fetch_low_data": ("generated:dmg_object_high_address:dmg", "post-load-canonical-state-bytes"),
    "ppu_object_fetch_high_address": ("generated:dmg_object_high_data:dmg", "post-load-canonical-save-rejected"),
    "ppu_object_fetch_high_data": ("generated:dmg_object_merge:dmg", "post-load-canonical-state-bytes"),
    "ppu_object_pending_raw": ("generated:dmg_object_overlap:dmg", "post-load-canonical-save-rejected"),
    "ppu_object_pending_attributes": ("generated:dmg_object_overlap:dmg", "post-load-canonical-save-rejected"),
    "ppu_object_pending_index": ("generated:dmg_object_overlap:dmg", "post-load-canonical-save-rejected"),
    "ppu_dmg_fetch_owner": ("generated:dmg_object_low_address:dmg", "post-load-canonical-save-rejected"),
    "ppu_dmg_object_wait": ("generated:dmg_object_wait:dmg", "post-load-canonical-save-rejected"),
    "ppu_dmg_object_progress": ("generated:dmg_object_wait:dmg", "post-load-canonical-save-rejected"),
    "ppu_window_y_triggered": ("generated:dmg_window_restart:dmg", "post-load-canonical-save-rejected"),
}


class ForkError(Exception):
    pass


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_path(path: str) -> PurePosixPath:
    """Return a validated repository path independent of the host OS."""
    normalized = path.replace("\\", "/")
    result = PurePosixPath(normalized)
    if (not normalized or result.as_posix() == "." or result.is_absolute() or
        any(part in {"", ".", ".."} for part in result.parts)):
        raise ForkError(f"invalid relative immutable Git path: {path}")
    return result


def live_path(repo: Path, path: str) -> Path:
    return repo.joinpath(*git_path(path).parts)


def fixture_git_path(manifest_dir: PurePosixPath, filename: str) -> str:
    path = git_path(filename)
    if path.parts[0] == "fixtures":
        return path.as_posix()
    return (manifest_dir / path).as_posix()


def git_blob(rev: str, path: str, repo: Path) -> bytes:
    immutable = git_path(path).as_posix()
    result = subprocess.run(
        ["git", "show", f"{rev}:{immutable}"], cwd=repo,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
    )
    if result.returncode:
        raise ForkError(f"immutable revision {rev} has no readable {immutable}: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def bounded_git_blob(rev: str, path: str, repo: Path, limit: int) -> bytes:
    """Read one immutable regular blob under a fixed byte and process limit."""
    immutable = git_path(path).as_posix()
    try:
        listing = subprocess.run(
            ["git", "ls-tree", "-z", "-l", rev, "--", immutable], cwd=repo,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15, check=False,
        )
    except subprocess.TimeoutExpired:
        raise ForkError(f"immutable tree lookup timed out: {immutable}") from None
    if listing.returncode != 0:
        raise ForkError(f"cannot inspect immutable path: {immutable}")
    rows = [row for row in listing.stdout.split(b"\0") if row]
    if len(rows) != 1:
        raise ForkError(f"immutable path missing or ambiguous: {immutable}")
    try:
        metadata, found_path = rows[0].split(b"\t", 1)
        mode, kind, object_id, size_text = metadata.decode("ascii").split()
        actual_path = found_path.decode("utf-8", errors="strict")
        size = int(size_text)
    except (ValueError, UnicodeDecodeError):
        raise ForkError(f"invalid immutable tree record: {immutable}") from None
    if (actual_path != immutable or mode not in {"100644", "100755"} or kind != "blob" or
            not re.fullmatch(r"[0-9a-f]{40}", object_id) or size < 0 or size > limit):
        raise ForkError(f"immutable blob identity or size is invalid: {immutable}")
    try:
        result = subprocess.run(
            ["git", "cat-file", "blob", object_id], cwd=repo,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=15, check=False,
        )
    except subprocess.TimeoutExpired:
        raise ForkError(f"immutable blob read timed out: {immutable}") from None
    except OSError as exc:
        raise ForkError(f"cannot start immutable blob read: {exc.__class__.__name__}") from None
    raw = result.stdout
    if len(raw) > limit:
        raise ForkError(f"immutable blob exceeds {limit} bytes: {immutable}")
    if result.returncode != 0 or len(raw) != size:
        raise ForkError(f"immutable blob read failed or size changed: {immutable}")
    return raw


def checked_rev(value: str, repo: Path) -> str:
    if not REVISION.fullmatch(value):
        raise ForkError("--rev must be a resolved immutable 40-character lowercase commit")
    result = subprocess.run(["git", "cat-file", "-e", f"{value}^{{commit}}"], cwd=repo,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=False)
    if result.returncode:
        raise ForkError(f"--rev is not an available commit: {value}")
    return value


def load_spec(rev: str, repo: Path) -> tuple[dict, bytes]:
    raw = git_blob(rev, SPEC_PATH, repo)
    try:
        spec = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ForkError(f"invalid immutable {SPEC_PATH}: {exc}") from exc
    if spec.get("schema") != "gabbaboy-state-forks-v1":
        raise ForkError("unknown state-forks specification schema")
    if spec.get("corpus_union", {}).get("oracle_replay_claim") is not False:
        raise ForkError("fork evidence must remain labelled snapshot-equivalence, not oracle replay")
    return spec, raw


def fetch_cut_fixtures(spec: dict) -> list[dict]:
    fixtures = [item for item in spec.get("generated_field_fixtures", [])
                if isinstance(item, dict) and (item.get("id") in FETCH_CUT_FIXTURE_IDS or
                    str(item.get("id", "")).startswith(("dmg_object_", "dmg_window_history")))]
    actual = tuple(item["id"] for item in fixtures)
    if len(set(actual)) != len(actual):
        raise ForkError("DMG fetch cut inventory contains a duplicate object/window fixture")
    if actual != FETCH_CUT_FIXTURE_IDS:
        actual_set = set(actual)
        expected_set = set(FETCH_CUT_FIXTURE_IDS)
        raise ForkError(
            "DMG fetch cut inventory mismatch: "
            f"missing={sorted(expected_set - actual_set)} extra={sorted(actual_set - expected_set)}"
        )
    for fixture in fixtures:
        fixture_id = fixture["id"]
        required_fields = FETCH_CUT_REQUIRED_FIELDS.get(fixture_id)
        required_categories = FETCH_CUT_REQUIRED_CATEGORIES.get(fixture_id)
        if required_fields is None or required_categories is None:
            continue
        if not required_fields.issubset(set(fixture.get("required_fields", []))):
            raise ForkError(f"DMG fetch cut fixture omits a required field: {fixture_id}")
        if not required_categories.issubset(set(fixture.get("required_categories", []))):
            raise ForkError(f"DMG fetch cut fixture omits a required category: {fixture_id}")
    return fixtures


def validate_fetch_cut_boundary(fixture: dict, rows: list[dict]) -> None:
    fixture_id = fixture["id"]
    case_id = f"generated:{fixture_id}:dmg"
    actual_values: dict[str, int] = {}
    for row in rows:
        if row.get("case") != case_id:
            raise ForkError(f"fetch cut boundary predicate is attributed to another case: {fixture_id}")
        try:
            actual_values[row["id"]] = int(row["value"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ForkError(f"fetch cut has a malformed boundary predicate: {fixture_id}") from exc
    expected_values = fixture.get("required_boundary_values", {})
    if actual_values != expected_values:
        raise ForkError(f"fetch cut exact boundary values differ from inventory: {fixture_id} expected={expected_values} actual={actual_values}")


def run_fetch_forks(args: argparse.Namespace) -> None:
    rev = checked_rev(args.rev, args.repo)
    spec, spec_raw = load_spec(rev, args.repo)
    fixtures = fetch_cut_fixtures(spec)
    if not args.test_exe or not args.report:
        raise ForkError("--fetch-forks needs --test-exe and --report")
    source = git_blob(rev, "src/core/gabbaboy.c", args.repo).decode("utf-8")
    results = []
    witnessed_new_fields: set[str] = set()
    for fixture in fixtures:
        profile = "dmg"
        budget = fixture.get("prefix_budgets", {}).get(profile)
        if not isinstance(budget, int) or budget <= 0:
            raise ForkError(f"fetch cut has no positive guest prefix budget: {fixture['id']}")
        try:
            proc = subprocess.run(
                [str(args.test_exe), "generated_fields", fixture["id"], profile,
                 "--budget", str(budget)], cwd=args.repo,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                check=False, timeout=20,
            )
        except subprocess.TimeoutExpired:
            raise ForkError(f"fetch cut timed out; timeout is not a passing cut: {fixture['id']}") from None
        if proc.returncode != 0:
            raise ForkError(f"fetch cut failed id={fixture['id']} exit={proc.returncode}\n{proc.stdout[-6000:]}")
        header = next((line for line in proc.stdout.splitlines()
                       if line.startswith("generated-rom ")), None)
        if header is None:
            raise ForkError(f"fetch cut omitted generated ROM identity: {fixture['id']}")
        identity = dict(part.split("=", 1) for part in header.split()[1:] if "=" in part)
        if (identity.get("id") != fixture["id"] or identity.get("profile") != profile or
                identity.get("sha256") != fixture.get("sha256") or
                int(identity.get("size", "0")) != fixture.get("size_bytes")):
            raise ForkError(f"fetch cut generated ROM identity differs from inventory: {header}")
        fields, categories, constants, seeds, public_seeds, boundary_predicates = parse_runner_output(proc.stdout)
        required_fields = set(fixture.get("required_fields", []))
        observed_fields = {item.get("id") for item in fields}
        if required_fields - observed_fields:
            raise ForkError(f"fetch cut lacks its exact field witnesses: {fixture['id']} missing={sorted(required_fields-observed_fields)}")
        witnessed_new_fields.update(observed_fields & FETCH_CUT_SERIALIZED_FIELDS)
        validate_fetch_cut_boundary(fixture, boundary_predicates)
        required_categories = set(fixture.get("required_categories", []))
        observed_categories = {row.get("id") for row in categories}
        if required_categories - observed_categories:
            raise ForkError(f"fetch cut lacks required in-flight categories: {fixture['id']} missing={sorted(required_categories-observed_categories)}")
        expected_seeded = fixture.get("seeded_wire_fields", [])
        if expected_seeded:
            if (len(public_seeds) != 1 or public_seeds[0].get("case") != f"generated:{fixture['id']}:{profile}" or
                    public_seeds[0].get("origin") != fixture.get("seed_origin", "crc-valid-public-load") or
                    public_seeds[0].get("fields", "").split(",") != expected_seeded):
                raise ForkError(f"fetch cut public-load seed differs from its exact inventory: {fixture['id']}")
        elif public_seeds:
            raise ForkError(f"unlisted public-load seed in fetch cut: {fixture['id']}")
        if f"state-fork pass case=generated:{fixture['id']}:{profile}" not in proc.stdout:
            raise ForkError(f"fetch cut omitted positive public save/load continuation: {fixture['id']}")
        results.append({
            "id": f"generated:{fixture['id']}:{profile}",
            "fixture_id": fixture["id"], "profile": profile,
            "source": fixture["source"],
            "prefix_budget": budget, "sha256": fixture["sha256"],
            "size_bytes": fixture["size_bytes"], "field_witnesses": fields,
            "category_witnesses": categories, "constant_witnesses": constants,
            "seed_boundaries": seeds, "public_state_seeds": public_seeds,
            "boundary_predicates": boundary_predicates,
            "boundary_origin": fixture.get("boundary_origin"),
            "boundary_predicate": fixture.get("boundary_predicate"),
            "stdout_sha256": digest(proc.stdout.encode()),
        })
    if witnessed_new_fields != FETCH_CUT_SERIALIZED_FIELDS:
        raise ForkError(f"fetch cuts do not witness every newly serialized field: missing={sorted(FETCH_CUT_SERIALIZED_FIELDS-witnessed_new_fields)} extra={sorted(witnessed_new_fields-FETCH_CUT_SERIALIZED_FIELDS)}")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = {"schema": "gabbaboy-state-fetch-forks-v1", "rev": rev,
              "spec_sha256": digest(spec_raw), "runner_sha256": digest(args.test_exe.read_bytes()),
              "source_sha256": digest(source.encode()),
              "new_field_coverage": sorted(witnessed_new_fields), "cases": results}
    args.report.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"state-fetch-forks pass rev={rev} cuts={len(results)}")


def validate_fetch_omission_manifest(spec: dict, report: dict) -> list[dict]:
    report_cases = {row.get("id"): row for row in report.get("cases", [])
                    if isinstance(row, dict)}
    all_mutants = spec.get("field_mutants", [])
    if not isinstance(all_mutants, list):
        raise ForkError("field mutation manifest is missing")
    for item in all_mutants:
        if (isinstance(item, dict) and isinstance(item.get("field"), str) and
                item["field"].startswith("ppu_fetch_") and
                item["field"] not in FETCH_CUT_SERIALIZED_FIELDS | FETCH_LEGACY_STATE_FIELDS):
            raise ForkError(f"DMG fetch omission inventory has an unknown new field: {item['field']}")
    manifest = [item for item in all_mutants
                if isinstance(item, dict) and item.get("field") in FETCH_CUT_SERIALIZED_FIELDS]
    by_field: dict[str, dict] = {}
    for item in manifest:
        path = item["field"]
        if path in by_field:
            raise ForkError(f"DMG fetch omission inventory has duplicate field: {path}")
        by_field[path] = item
    missing = FETCH_CUT_SERIALIZED_FIELDS - set(by_field)
    extra = set(by_field) - FETCH_CUT_SERIALIZED_FIELDS
    if missing or extra:
        raise ForkError(
            "DMG fetch omission inventory mismatch: "
            f"missing={sorted(missing)} extra={sorted(extra)}"
        )
    for path, item in by_field.items():
        expected_case, expected_observation = FETCH_OMISSION_CONTRACT[path]
        if (item.get("case") != expected_case or
                item.get("expected_observations") != [expected_observation]):
            if expected_case == "generated:dmg_window_restart:dmg":
                raise ForkError(f"DMG restart omission differs from its exact semantic contract: {path}")
            raise ForkError(f"DMG fetch omission differs from its exact semantic contract: {path}")
        case = report_cases.get(item.get("case"))
        if case is None:
            raise ForkError(f"DMG fetch omission references a cut outside the focused report: {path}")
        witnessed = {row.get("id") for row in case.get("field_witnesses", [])}
        if path not in witnessed:
            raise ForkError(f"DMG fetch omission cut lacks a non-default field witness: {path}")
        observations = item.get("expected_observations")
        if (not isinstance(observations, list) or not observations or
                not set(observations).issubset(MUTANT_OBSERVATIONS)):
            raise ForkError(f"DMG fetch omission lacks a named semantic discrepancy: {path}")
        malformed_reason = item.get("malformed_target_reason")
        if "post-load-canonical-save-rejected" in observations:
            exact_reason = MALFORMED_TARGET_REASONS.get((path, item["case"]))
            if (observations != ["post-load-canonical-save-rejected"] or
                    not isinstance(malformed_reason, str) or malformed_reason != exact_reason):
                raise ForkError(f"DMG fetch save-rejection reason differs from its exact invariant: {path}")
        elif malformed_reason is not None:
            raise ForkError(f"unexpected DMG fetch save-rejection reason: {path}")
    return [by_field[path] for path in sorted(FETCH_CUT_SERIALIZED_FIELDS)]


def validate_fetch_report_identity(report: dict, rev: str, spec_raw: bytes,
                                  source: str) -> None:
    if (report.get("schema") != "gabbaboy-state-fetch-forks-v1" or
            report.get("rev") != rev or report.get("spec_sha256") != digest(spec_raw) or
            report.get("source_sha256") != digest(source.encode()) or
            report.get("new_field_coverage") != sorted(FETCH_CUT_SERIALIZED_FIELDS)):
        raise ForkError("focused fetch-fork report is stale or misbound to source/spec identity")
    actual_cut_ids = [row.get("fixture_id") for row in report.get("cases", [])]
    if actual_cut_ids != list(FETCH_CUT_FIXTURE_IDS):
        raise ForkError("focused fetch-fork report cut inventory differs from the immutable contract")


def validate_fetch_mutant_result(item: dict, case_id: str, returncode: int,
                                 output: str) -> list[str]:
    if any(marker in output for marker in (
            "state-fork setup failure", "state-fork load failure",
            "AddressSanitizer", "UndefinedBehaviorSanitizer", "runtime error:")):
        raise ForkError(f"fetch omission produced setup/load/sanitizer failure: {item['field']}")
    if re.search(r"(?im)^(?:unrelated error:|error:|fatal error:|segmentation fault|assertion failed)", output):
        raise ForkError(f"fetch omission includes an unrelated execution error: {item['field']}")
    marker = re.compile(
        rf"state-fork mutation-applied field={re.escape(item['field'])} "
        rf"case={re.escape(case_id)} skipped_assignments=(?P<count>[1-9][0-9]*) "
        rf"field_count=(?P=count) "
        r"retained_values=1 distinct_values=[1-9][0-9]*"
    )
    if not marker.search(output):
        raise ForkError(f"fetch omission was unarmed or did not retain distinct poison: {item['field']}")
    observations = item["expected_observations"]
    for observation in observations:
        if f"state-fork discrepancy case={case_id} observation={observation}" not in output:
            raise ForkError(f"fetch omission lacks its declared semantic discrepancy: {item['field']} {observation}")
    rejected = observations == ["post-load-canonical-save-rejected"]
    if rejected:
        if (returncode != 1 or
                f"state-fork semantic-stop kind=post-load-canonical-save-rejected case={case_id} no-continuation=1" not in output or
                f"state-fork continuation-start case={case_id}" in output):
            raise ForkError(f"fetch omission save-rejection result is not the exact named stop: {item['field']}")
    else:
        if (returncode != 1 or
                f"state-fork continuation-start case={case_id}" not in output or
                f"state-fork pass case={case_id}" in output):
            raise ForkError(f"fetch omission did not reach continuation after the named discrepancy: {item['field']}")
    return observations


def fetch_child_diagnostic(role: str, returncode: int | None,
                           stdout: bytes, stderr: bytes, timed_out: bool = False,
                           stream_stats: dict[str, dict[str, object]] | None = None) -> str:
    def stream_detail(name: str, raw: bytes) -> str:
        stats = (stream_stats or {}).get(name, {})
        sample = stats.get("sample_tail", raw[-FETCH_MUTANT_DIAGNOSTIC_SAMPLE_BYTES:])
        total = stats.get("bytes", len(raw))
        stream_hash = stats.get("sha256", digest(raw))
        omitted = max(0, int(total) - len(sample))
        return (f"{name}_bytes={total} {name}_sha256={stream_hash} "
                f"{name}_tail_omitted={omitted} {name}_tail={sample!r}")

    status = "timeout" if timed_out else f"exit_code={returncode}"
    return (f"fetch omission child role={role} {status} "
            f"output_limit_bytes={FETCH_MUTANT_OUTPUT_MAX_BYTES} "
            f"{stream_detail('stdout', stdout)} {stream_detail('stderr', stderr)}")


def decode_fetch_child_output(raw: bytes, stream: str, field: str) -> str:
    if len(raw) > FETCH_MUTANT_OUTPUT_MAX_BYTES:
        raise ForkError(
            f"fetch omission child {stream} exceeded its output bound for {field}: "
            f"{len(raw)} > {FETCH_MUTANT_OUTPUT_MAX_BYTES} bytes")
    try:
        return raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    except UnicodeDecodeError as exc:
        raise ForkError(f"fetch omission child {stream} was not valid UTF-8 for {field}: {exc}") from exc


def retain_fetch_child_diagnostic(directory: Path, rev: str, field: str, case_id: str,
                                  role: str, command: list[str], returncode: int | None,
                                  stdout: bytes, stderr: bytes, timed_out: bool = False,
                                  stream_stats: dict[str, dict[str, object]] | None = None) -> None:
    if field != FETCH_MUTANT_DIAGNOSTIC_FIELD:
        return
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if directory.is_symlink() or not directory.is_dir():
        raise ForkError("fetch omission diagnostics path is not a regular directory")
    stem = f"{FETCH_MUTANT_DIAGNOSTIC_FIELD}-{role}"
    members: dict[str, dict[str, object]] = {}
    for name, raw in (("stdout", stdout), ("stderr", stderr)):
        stats = (stream_stats or {}).get(name, {})
        total = stats.get("bytes", len(raw))
        stream_hash = stats.get("sha256", digest(raw))
        retain_raw = type(total) is int and total <= FETCH_MUTANT_OUTPUT_MAX_BYTES and \
            len(raw) <= FETCH_MUTANT_OUTPUT_MAX_BYTES
        row: dict[str, object] = {
            "bytes": total, "sha256": stream_hash, "retained": retain_raw,
        }
        if retain_raw:
            target = directory / f"{stem}.{name}.bin"
            try:
                with target.open("xb") as output_file:
                    output_file.write(raw)
            except OSError as exc:
                raise ForkError(f"cannot retain fetch omission {name} evidence: {exc}") from exc
            row["path"] = target.name
        members[name] = row
    metadata = {
        "schema": "gabbaboy-fetch-omission-child-v1",
        "revision": rev,
        "field": field,
        "case": case_id,
        "role": role,
        "command": command,
        "cwd": "repository-root",
        "returncode": returncode,
        "timed_out": timed_out,
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "output_limit_bytes_per_stream": FETCH_MUTANT_OUTPUT_MAX_BYTES,
        "streams": members,
    }
    metadata_path = directory / f"{stem}.json"
    try:
        with metadata_path.open("x", encoding="utf-8") as metadata_file:
            json.dump(metadata, metadata_file, sort_keys=True, indent=2)
            metadata_file.write("\n")
    except (OSError, TypeError, ValueError) as exc:
        raise ForkError(f"cannot retain fetch omission child metadata: {exc}") from exc


def _drain_fetch_child_stream(stream, record: dict[str, object], overflowed: threading.Event) -> None:
    buffer = bytearray()
    sample_tail = bytearray()
    hasher = hashlib.sha256()
    total = 0
    try:
        fd = stream.fileno()
        while True:
            chunk = os.read(fd, 8192)
            if not chunk:
                break
            total += len(chunk)
            hasher.update(chunk)
            remaining = FETCH_MUTANT_OUTPUT_MAX_BYTES - len(buffer)
            if remaining > 0:
                buffer.extend(chunk[:remaining])
            sample_tail.extend(chunk)
            if len(sample_tail) > FETCH_MUTANT_DIAGNOSTIC_SAMPLE_BYTES:
                del sample_tail[:-FETCH_MUTANT_DIAGNOSTIC_SAMPLE_BYTES]
            if total > FETCH_MUTANT_OUTPUT_MAX_BYTES:
                overflowed.set()
    except OSError as exc:
        record["read_error"] = str(exc)
    finally:
        record["buffer"] = bytes(buffer)
        record["sample_tail"] = bytes(sample_tail)
        record["bytes"] = total
        record["sha256"] = hasher.hexdigest()


def _terminate_fetch_child(process: subprocess.Popen, force: bool = False) -> None:
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL if force else signal.SIGTERM)
        elif process.poll() is None:
            process.kill() if force else process.terminate()
    except ProcessLookupError:
        pass
    except OSError:
        pass
    if process.poll() is not None or force:
        process.wait()
        return
    try:
        process.wait(timeout=0.1)
    except subprocess.TimeoutExpired:
        try:
            if os.name == "posix":
                os.killpg(process.pid, signal.SIGKILL)
            else:
                process.kill()
        except ProcessLookupError:
            pass
        except OSError:
            pass
        try:
            process.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def run_bounded_fetch_child(command: list[str], cwd: Path, timeout: float) -> dict[str, object]:
    try:
        process = subprocess.Popen(
            command, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, start_new_session=(os.name == "posix"), close_fds=True)
    except OSError as exc:
        raise ForkError(f"cannot start fetch omission child: {exc}") from exc
    overflowed = threading.Event()
    captures = {name: {"buffer": b"", "bytes": 0, "sha256": digest(b"")}
                for name in ("stdout", "stderr")}
    assert process.stdout is not None and process.stderr is not None
    readers = [
        threading.Thread(target=_drain_fetch_child_stream,
                         args=(process.stdout, captures["stdout"], overflowed), daemon=True),
        threading.Thread(target=_drain_fetch_child_stream,
                         args=(process.stderr, captures["stderr"], overflowed), daemon=True),
    ]
    for reader in readers:
        reader.start()

    deadline = time.monotonic() + timeout
    timed_out = False
    was_over_limit = False
    while process.poll() is None:
        if overflowed.wait(0.005):
            was_over_limit = True
            _terminate_fetch_child(process, force=True)
            break
        if time.monotonic() >= deadline:
            timed_out = True
            _terminate_fetch_child(process)
            break
    returncode = process.wait()
    for reader in readers:
        reader.join(timeout=1.0)
    if any(reader.is_alive() for reader in readers):
        _terminate_fetch_child(process, force=True)
        for stream in (process.stdout, process.stderr):
            stream.close()
        for reader in readers:
            reader.join(timeout=1.0)
    if any(reader.is_alive() for reader in readers):
        raise ForkError("fetch omission child output readers did not stop after process cleanup")
    if any("read_error" in record for record in captures.values()):
        raise ForkError("fetch omission child output stream could not be drained")
    stats = {name: {"bytes": record["bytes"], "sha256": record["sha256"],
                    "sample_tail": record["sample_tail"]}
             for name, record in captures.items()}
    was_over_limit = was_over_limit or any(
        record["bytes"] > FETCH_MUTANT_OUTPUT_MAX_BYTES for record in stats.values())
    return {
        "returncode": returncode,
        "stdout": captures["stdout"]["buffer"],
        "stderr": captures["stderr"]["buffer"],
        "stream_stats": stats,
        "timed_out": timed_out,
        "over_limit": was_over_limit,
        "reaped": process.poll() is not None,
    }


def run_fetch_omission_self_tests(spec: dict, rev: str) -> None:
    fields = [item for item in spec["field_mutants"]
              if isinstance(item, dict) and item.get("field") in FETCH_CUT_SERIALIZED_FIELDS]
    synthetic_cases: dict[str, dict] = {}
    for item in fields:
        row = synthetic_cases.setdefault(item["case"],
            {"id": item["case"], "field_witnesses": []})
        row["field_witnesses"].append({"id": item["field"]})
    synthetic_report = {"cases": list(synthetic_cases.values())}
    validate_fetch_omission_manifest(spec, synthetic_report)

    stale_restart = json.loads(json.dumps(spec))
    restart_item = next((item for item in stale_restart["field_mutants"]
                         if item.get("field") == "ppu_window_y_triggered"), None)
    if restart_item is None:
        raise ForkError("restart-specific omission negative control has no declared field")
    restart_item["case"] = "generated:dmg_window_history:dmg"
    restart_item["expected_observations"] = ["post-load-canonical-save-rejected"]
    try:
        validate_fetch_omission_manifest(stale_restart, synthetic_report)
    except ForkError as exc:
        if "restart omission" not in str(exc):
            raise ForkError(f"stale restart mapping control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("fetch omission checker accepted the generic pre-restart witness")

    missing = json.loads(json.dumps(spec))
    missing["field_mutants"] = [item for item in missing["field_mutants"]
                                if item.get("field") != sorted(FETCH_CUT_SERIALIZED_FIELDS)[0]]
    try:
        validate_fetch_omission_manifest(missing, synthetic_report)
    except ForkError as exc:
        if "inventory mismatch" not in str(exc):
            raise ForkError(f"fetch missing-field control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("fetch omission checker accepted a missing new-field record")

    duplicate = json.loads(json.dumps(spec))
    duplicate_item = next(item for item in duplicate["field_mutants"]
                          if item.get("field") == sorted(FETCH_CUT_SERIALIZED_FIELDS)[0])
    duplicate["field_mutants"].append(json.loads(json.dumps(duplicate_item)))
    try:
        validate_fetch_omission_manifest(duplicate, synthetic_report)
    except ForkError as exc:
        if "duplicate field" not in str(exc):
            raise ForkError(f"fetch duplicate-field control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("fetch omission checker accepted a duplicate new-field record")

    unknown = json.loads(json.dumps(spec))
    unknown["field_mutants"].append({"field": "ppu_fetch_uninventoried", "case": "x",
                                      "expected_observations": ["post-load-canonical-state-bytes"]})
    try:
        validate_fetch_omission_manifest(unknown, synthetic_report)
    except ForkError as exc:
        if "unknown new field" not in str(exc):
            raise ForkError(f"fetch unknown-field control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("fetch omission checker accepted an unknown new-field record")

    wrong_reason = json.loads(json.dumps(spec))
    rejection = next(item for item in wrong_reason["field_mutants"]
                     if item.get("field") in FETCH_CUT_SERIALIZED_FIELDS and
                     "malformed_target_reason" in item)
    rejection["malformed_target_reason"] = "state was rejected"
    try:
        validate_fetch_omission_manifest(wrong_reason, synthetic_report)
    except ForkError as exc:
        if "exact invariant" not in str(exc):
            raise ForkError(f"fetch false-kill control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("fetch omission checker accepted a generic save-rejection claim")

    false_kill = next(item for item in fields if item["expected_observations"] != ["post-load-canonical-save-rejected"])
    try:
        validate_fetch_mutant_result(false_kill, false_kill["case"], 2,
                                     "state-fork setup failure: sanitizer/control did not run")
    except ForkError as exc:
        if "setup/load/sanitizer" not in str(exc):
            raise ForkError(f"fetch false-kill output control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("fetch omission checker accepted setup-only output as a semantic kill")

    missing_evidence_output = (
        f"state-fork discrepancy case={false_kill['case']} "
        "observation=post-load-canonical-state-bytes\n"
        f"state-fork continuation-start case={false_kill['case']}\n"
    )
    try:
        validate_fetch_mutant_result(false_kill, false_kill["case"], 1,
                                     missing_evidence_output)
    except ForkError as exc:
        if "unarmed or did not retain distinct poison" not in str(exc):
            raise ForkError(f"fetch missing-mutant-evidence control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("fetch omission checker accepted missing mutant execution evidence")

    array_mutant = {
        "field": "ppu_object_pending_attributes",
        "expected_observations": ["post-load-canonical-save-rejected"],
    }
    array_case = "generated:dmg_object_overlap:dmg"
    array_output = (
        f"state-fork mutation-applied field={array_mutant['field']} case={array_case} "
        "skipped_assignments=160 field_count=160 retained_values=1 distinct_values=160\n"
        f"state-fork discrepancy case={array_case} "
        "observation=post-load-canonical-save-rejected\n"
        f"state-fork semantic-stop kind=post-load-canonical-save-rejected "
        f"case={array_case} no-continuation=1\n"
    )
    validate_fetch_mutant_result(array_mutant, array_case, 1, array_output)

    unrelated_error_output = (
        f"state-fork mutation-applied field={false_kill['field']} case={false_kill['case']} "
        "skipped_assignments=1 field_count=1 retained_values=1 distinct_values=1\n"
        f"state-fork discrepancy case={false_kill['case']} observation=post-load-canonical-state-bytes\n"
        f"state-fork continuation-start case={false_kill['case']}\nunrelated error: forced runner failure\n"
    )
    try:
        validate_fetch_mutant_result(false_kill, false_kill["case"], 1,
                                     unrelated_error_output)
    except ForkError as exc:
        if "unrelated execution error" not in str(exc):
            raise ForkError(f"fetch unrelated-error control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("fetch omission checker accepted an unrelated runner error as an omission")

    high_address = next(item for item in fields if item["field"] == FETCH_MUTANT_DIAGNOSTIC_FIELD)
    high_case = high_address["case"]
    high_witness = (
        f"state-fork mutation-applied field={high_address['field']} case={high_case} "
        "skipped_assignments=1 field_count=1 retained_values=1 distinct_values=1\n"
        f"state-fork discrepancy case={high_case} observation=post-load-canonical-state-bytes\n"
    )
    high_continuation = f"state-fork continuation-start case={high_case}\n"
    split_stdout = high_witness.encode("utf-8")
    split_stderr = high_continuation.encode("utf-8")
    validate_fetch_mutant_result(high_address, high_case, 1,
                                 split_stdout.decode("utf-8") + split_stderr.decode("utf-8"))
    rejected_detail = fetch_child_diagnostic("mutant", 2, high_witness.encode(),
                                             b"stderr-only failure marker\n")
    try:
        validate_fetch_mutant_result(high_address, high_case, 2, high_witness)
    except ForkError as exc:
        detail = f"{exc}\n{rejected_detail}"
        if ("did not reach continuation" not in detail or "exit_code=2" not in detail or
                "stdout_tail=" not in detail or "stderr_tail=" not in detail or
                "stderr-only failure marker" not in detail):
            raise ForkError(f"fetch separate-stream diagnostic control failed: {detail}") from exc
    else:
        raise ForkError("fetch omission checker accepted a wrong-exit result without continuation")

    clipped = fetch_child_diagnostic("mutant", 1,
                                     b"x" * (FETCH_MUTANT_DIAGNOSTIC_SAMPLE_BYTES + 17), b"")
    if f"stdout_tail_omitted=17" not in clipped:
        raise ForkError("fetch child diagnostic did not bound its stream sample")
    try:
        decode_fetch_child_output(b"x" * (FETCH_MUTANT_OUTPUT_MAX_BYTES + 1),
                                  "stdout", FETCH_MUTANT_DIAGNOSTIC_FIELD)
    except ForkError as exc:
        if "exceeded its output bound" not in str(exc):
            raise ForkError(f"fetch child output-bound control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("fetch omission checker accepted an over-bound child stream")
    noisy_child = [sys.executable, "-I", "-c",
                   "import os\nchunk=b'x'*8192\nwhile True:\n os.write(1, chunk)\n os.write(2, chunk)\n"]
    bounded = run_bounded_fetch_child(noisy_child, ROOT, 5.0)
    bounded_stdout, bounded_stderr = bounded["stdout"], bounded["stderr"]
    bounded_stats = bounded["stream_stats"]
    if (not bounded["over_limit"] or bounded["timed_out"] or not bounded["reaped"] or
            bounded["returncode"] == 0 or
            any(len(bounded[name]) > FETCH_MUTANT_OUTPUT_MAX_BYTES for name in ("stdout", "stderr")) or
            not any(bounded_stats[name]["bytes"] > FETCH_MUTANT_OUTPUT_MAX_BYTES
                    for name in ("stdout", "stderr"))):
        raise ForkError("bounded fetch child control did not stop/reap an over-output producer safely")
    with tempfile.TemporaryDirectory(prefix="gbb-fetch-omission-controls-") as temp:
        evidence_dir = Path(temp) / "diagnostics"
        command = ["test_state_fork_mutant", "generated_fields", "dmg_fetch_latched_window",
                   "dmg", "--budget", "2968", "--mutant", FETCH_MUTANT_DIAGNOSTIC_FIELD]
        retain_fetch_child_diagnostic(evidence_dir, rev, FETCH_MUTANT_DIAGNOSTIC_FIELD,
                                      high_case, "mutant", command, 1,
                                      split_stdout, split_stderr)
        record = json.loads((evidence_dir / f"{FETCH_MUTANT_DIAGNOSTIC_FIELD}-mutant.json").read_text())
        if (record.get("schema") != "gabbaboy-fetch-omission-child-v1" or
                record.get("streams", {}).get("stdout", {}).get("sha256") != digest(split_stdout) or
                (evidence_dir / f"{FETCH_MUTANT_DIAGNOSTIC_FIELD}-mutant.stdout.bin").read_bytes() != split_stdout or
                (evidence_dir / f"{FETCH_MUTANT_DIAGNOSTIC_FIELD}-mutant.stderr.bin").read_bytes() != split_stderr):
            raise ForkError("fetch child diagnostic retention changed or misbound its raw streams")
        bounded_dir = Path(temp) / "bounded-diagnostics"
        retain_fetch_child_diagnostic(
            bounded_dir, rev, FETCH_MUTANT_DIAGNOSTIC_FIELD, high_case, "mutant",
            command, bounded["returncode"], bounded_stdout, bounded_stderr,
            stream_stats=bounded_stats)
        bounded_record = json.loads(
            (bounded_dir / f"{FETCH_MUTANT_DIAGNOSTIC_FIELD}-mutant.json").read_text(encoding="utf-8"))
        bounded_members = bounded_record["streams"]
        for name in ("stdout", "stderr"):
            binary = bounded_dir / f"{FETCH_MUTANT_DIAGNOSTIC_FIELD}-mutant.{name}.bin"
            if binary.exists() and binary.stat().st_size > FETCH_MUTANT_OUTPUT_MAX_BYTES:
                raise ForkError("fetch child diagnostic wrote a stream beyond its byte cap")
            if bounded_stats[name]["bytes"] > FETCH_MUTANT_OUTPUT_MAX_BYTES and (
                    binary.exists() or bounded_members[name].get("retained") is not False or
                    "path" in bounded_members[name]):
                raise ForkError("fetch child diagnostic retained an over-bound stream")
            if (bounded_members[name].get("bytes") != bounded_stats[name]["bytes"] or
                    bounded_members[name].get("sha256") != bounded_stats[name]["sha256"]):
                raise ForkError("fetch child diagnostic lost bounded stream counts or digests")

    wrong_revision = {"schema": "gabbaboy-state-fetch-forks-v1", "rev": "0" * 40,
                      "spec_sha256": digest(b""), "source_sha256": digest(b""),
                      "new_field_coverage": sorted(FETCH_CUT_SERIALIZED_FIELDS),
                      "cases": [{"fixture_id": item} for item in FETCH_CUT_FIXTURE_IDS]}
    try:
        validate_fetch_report_identity(wrong_revision, rev, b"", "")
    except ForkError as exc:
        if "stale or misbound" not in str(exc):
            raise ForkError(f"fetch wrong-revision control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("fetch omission checker accepted a wrong source revision")
    print("state-fetch omission self-test pass missing=refused duplicate=refused "
          "unknown-field=refused false-kill=refused missing-mutant-evidence=refused "
          "array-witness=accepted unrelated-error=refused wrong-revision=refused "
          "streams=separate output-bound=32KiB noisy-child=reaped diagnostics=bounded")


def run_fetch_omission_controls(args: argparse.Namespace) -> None:
    rev = checked_rev(args.rev, args.repo)
    spec, spec_raw = load_spec(rev, args.repo)
    source = git_blob(rev, "src/core/gabbaboy.c", args.repo).decode("utf-8")
    if not args.check or not args.test_exe or not args.report:
        raise ForkError("--fetch-omission-controls needs --check, --test-exe and --report")
    try:
        report = json.loads(args.check.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ForkError(f"cannot read focused fetch-fork report {args.check}: {exc}") from exc
    validate_fetch_report_identity(report, rev, spec_raw, source)
    manifest = validate_fetch_omission_manifest(spec, report)
    fixture_by_case = {f"generated:{row['id']}:dmg": row for row in fetch_cut_fixtures(spec)}
    started = time.monotonic()
    deadline = started + 45.0
    omissions = []

    def run_child(command: list[str], role: str, item: dict, case_id: str,
                  timeout: float) -> tuple[int, str, str]:
        child = run_bounded_fetch_child(command, args.repo, timeout)
        child_stdout = child["stdout"]
        child_stderr = child["stderr"]
        stream_stats = child["stream_stats"]
        returncode = child["returncode"]
        retain_dir = os.environ.get("GBB_STATE_FETCH_DIAGNOSTICS_DIR")
        if retain_dir:
            retain_fetch_child_diagnostic(Path(retain_dir), rev, item["field"], case_id,
                                          role, ["test_state_fork_mutant", *command[1:]],
                                          returncode, child_stdout, child_stderr,
                                          timed_out=child["timed_out"], stream_stats=stream_stats)
        detail = fetch_child_diagnostic(role, returncode, child_stdout, child_stderr,
                                        timed_out=child["timed_out"], stream_stats=stream_stats)
        if child["timed_out"]:
            raise ForkError(f"fetch omission {role} timed out: {item['field']}\n{detail}")
        over_limit = next((name for name in ("stdout", "stderr")
                           if stream_stats[name]["bytes"] > FETCH_MUTANT_OUTPUT_MAX_BYTES), None)
        if over_limit is not None:
            total = stream_stats[over_limit]["bytes"]
            raise ForkError(
                f"fetch omission child {over_limit} exceeded its output bound for {item['field']}: "
                f"{total} > {FETCH_MUTANT_OUTPUT_MAX_BYTES} bytes\n{detail}")
        try:
            decoded_stdout = decode_fetch_child_output(child_stdout, "stdout", item["field"])
            decoded_stderr = decode_fetch_child_output(child_stderr, "stderr", item["field"])
        except ForkError as exc:
            raise ForkError(f"{exc}\n{detail}") from exc
        if not child["reaped"]:
            raise ForkError("fetch omission child was not reaped after completion")
        return returncode, decoded_stdout, decoded_stderr

    for item in manifest:
        case_id = item["case"]
        fixture = fixture_by_case.get(case_id)
        if fixture is None:
            raise ForkError(f"DMG fetch omission references an unknown generated cut: {item['field']}")
        budget = fixture.get("prefix_budgets", {}).get("dmg")
        if not isinstance(budget, int) or budget <= 0:
            raise ForkError(f"DMG fetch omission has no positive prefix budget: {item['field']}")
        command = [str(args.test_exe), "generated_fields", fixture["id"], "dmg",
                   "--budget", str(budget)]
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ForkError("focused fetch omission controls exceeded their 45-second internal budget")
        baseline_code, baseline_stdout, baseline_stderr = run_child(
            command, "baseline", item, case_id, min(5.0, remaining))
        baseline_output = baseline_stdout + baseline_stderr
        if (baseline_code != 0 or
                f"state-fork continuation-start case={case_id}" not in baseline_output or
                f"state-fork pass case={case_id}" not in baseline_output or
                "state-fork setup failure" in baseline_output):
            raise ForkError(f"fetch omission clean save/load continuation failed: {item['field']}\n"
                            f"{fetch_child_diagnostic('baseline', baseline_code, baseline_stdout.encode(), baseline_stderr.encode())}")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ForkError("focused fetch omission controls exceeded their 45-second internal budget")
        mutant_command = command + ["--mutant", item["field"]]
        mutant_code, mutant_stdout, mutant_stderr = run_child(
            mutant_command, "mutant", item, case_id, min(5.0, remaining))
        mutant_output = mutant_stdout + mutant_stderr
        try:
            observed = validate_fetch_mutant_result(item, case_id, mutant_code, mutant_output)
        except ForkError as exc:
            raise ForkError(f"{exc}\n{fetch_child_diagnostic('mutant', mutant_code, mutant_stdout.encode(), mutant_stderr.encode())}") from exc
        omissions.append({
            "field": item["field"], "case": case_id,
            "expected_observations": item["expected_observations"],
            "observed_observations": observed,
            "baseline_stdout_sha256": digest(baseline_stdout.encode()),
            "baseline_stderr_sha256": digest(baseline_stderr.encode()),
            "mutant_stdout_sha256": digest(mutant_stdout.encode()),
            "mutant_stderr_sha256": digest(mutant_stderr.encode()),
            "mutant_runner_sha256": digest(args.test_exe.read_bytes()),
        })
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({
        "schema": "gabbaboy-state-fetch-omissions-v1", "rev": rev,
        "spec_sha256": digest(spec_raw), "cut_report_sha256": digest(args.check.read_bytes()),
        "source_sha256": digest(source.encode()),
        "runner_sha256": digest(args.test_exe.read_bytes()),
        "omissions": omissions,
    }, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    controls = subprocess.run(
        [sys.executable, "-I", str(ROOT / "tests/scripts/test-state-fork-mutant-controls.py"),
         str(ROOT / "tests/scripts/verify-state-forks.py"), str(args.repo), rev,
         "--fetch-omissions"],
        cwd=args.repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, check=False, timeout=max(1.0, deadline - time.monotonic()),
    )
    if controls.returncode != 0:
        raise ForkError(f"focused omission negative controls failed:\n{controls.stdout[-4000:]}")
    print(controls.stdout.rstrip())
    print(f"state-fetch omission controls pass rev={rev} fields={len(omissions)} positives={len(omissions)} negatives={len(omissions)} controls=missing,duplicate,unknown-field,false-kill,wrong-revision")


def fork_mutant_source(source: str) -> str:
    start = source.find("static void state_apply(gbb_instance *instance, const uint8_t *body, size_t body_size) {")
    end = source.find("/* MODEL: BOTH GATE-00 basis=\"state body offsets follow the instance's declared field layout\" */", start)
    if start < 0 or end < 0:
        raise ForkError("cannot find the immutable state_apply source-copy boundaries")
    function = source[start:end]
    assignment_start = function.find(
        "            uint8_t *address = field->storage == STATE_STORAGE_CARTRIDGE_RAM")
    offset_anchor = "            offset += field->wire_width;"
    assignment_end = function.find(offset_anchor, assignment_start)
    if assignment_start < 0 or assignment_end < 0:
        raise ForkError("cannot find the immutable field-assignment mutation seam")
    assignment = function[assignment_start:assignment_end]
    guarded = (
        "#ifdef GBB_STATE_FORK_MUTANT\n"
        "            extern const char *state_fork_mutant_field;\n"
        "            extern int state_fork_mutant_armed;\n"
        "            extern size_t state_fork_mutant_assignment_skips;\n"
        "            const int omit_assignment = state_fork_mutant_field != NULL &&\n"
        "                strcmp(field->path, state_fork_mutant_field) == 0;\n"
        "            if (omit_assignment && state_fork_mutant_armed)\n"
        "                ++state_fork_mutant_assignment_skips;\n"
        "#else\n"
        "            const int omit_assignment = 0;\n"
        "#endif\n"
        "            if (!omit_assignment) {\n" + assignment + "            }\n"
    )
    function = function[:assignment_start] + guarded + function[assignment_end:]
    return source[:start] + function + source[end:]


def materialize_mutant_core(args: argparse.Namespace) -> None:
    if not args.rev or not args.output:
        raise ForkError("--materialize-mutant-core needs --rev and --output")
    if args.rev == "unknown":
        source = (args.repo / "src/core/gabbaboy.c").read_text(encoding="utf-8")
        qualified = False
    else:
        rev = checked_rev(args.rev, args.repo)
        source = git_blob(rev, "src/core/gabbaboy.c", args.repo).decode("utf-8")
        qualified = True
    mutated = fork_mutant_source(source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Bytes, not text mode: Windows newline translation would change the digested mutant core.
    args.output.write_bytes(mutated.encode("utf-8"))
    print(f"state-fork mutant core materialized qualified={str(qualified).lower()} source_sha256={digest(source.encode())} mutant_sha256={digest(mutated.encode())}")


def validate_ppu_inventory(rev: str, repo: Path, spec: dict) -> tuple[int, int]:
    """Check the admitted PPU package as metadata without adding it to fork work."""
    record = spec.get("ppu_inventory")
    record_keys = {
        "manifest_path", "manifest_sha256", "manifest_schema_version", "disposition",
        "continuation_qualified", "scheduled", "executed", "active", "excluded_ids",
    }
    if not isinstance(record, dict) or set(record) != record_keys:
        raise ForkError("PPU metadata record is missing or has unexpected fields")
    if (record.get("manifest_path") != PPU_MANIFEST_PATH or
            record.get("manifest_sha256") != PPU_MANIFEST_SHA256 or
            record.get("manifest_schema_version") != 2):
        raise ForkError("PPU manifest path, digest, or schema pin changed")
    if (record.get("disposition") != "metadata-only" or
            record.get("continuation_qualified") is not False or
            record.get("scheduled") is not False or record.get("executed") is not False):
        raise ForkError("PPU metadata must remain unqualified, unscheduled, and unexecuted")

    manifest_rows = [item for item in spec.get("fixture_manifests", [])
                     if isinstance(item, dict) and item.get("path") == PPU_MANIFEST_PATH]
    if (len(manifest_rows) != 1 or manifest_rows[0].get("sha256") != PPU_MANIFEST_SHA256 or
            manifest_rows[0].get("rom_rows") != 0):
        raise ForkError("PPU manifest must be explicitly registered with zero runnable ROM rows")
    if any(isinstance(item, dict) and item.get("path") == PPU_MANIFEST_PATH
           for item in spec.get("acceptance_lists", [])):
        raise ForkError("PPU metadata cannot be added to continuation acceptance lists")
    corpus_union = spec.get("corpus_union")
    if (spec.get("expected_case_count") != EXPECTED_CONTINUATION_CASES or
            not isinstance(corpus_union, dict) or
            corpus_union.get("fixture_manifest_rom_rows") != 147 or
            corpus_union.get("acceptance_rows") != 6):
        raise ForkError("PPU metadata changed the existing 153-case continuation corpus")

    raw = bounded_git_blob(rev, PPU_MANIFEST_PATH, repo, PPU_MANIFEST_MAX_BYTES)
    if digest(raw) != PPU_MANIFEST_SHA256:
        raise ForkError("immutable PPU manifest digest changed")
    try:
        manifest = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ForkError(f"immutable PPU manifest is invalid: {exc}") from None
    if (not isinstance(manifest, dict) or set(manifest) != {"schema_version", "inventory", "excluded"} or
            manifest.get("schema_version") != 2):
        raise ForkError("immutable PPU manifest schema is not version 2 inventory metadata")
    inventory = manifest.get("inventory")
    if not isinstance(inventory, list) or len(inventory) != len(PPU_ACTIVE_IDS):
        raise ForkError("PPU active inventory count changed")
    if [row.get("id") for row in inventory if isinstance(row, dict)] != list(PPU_ACTIVE_IDS):
        raise ForkError("PPU active inventory IDs or order changed")

    actual_active = []
    for row in inventory:
        if not isinstance(row, dict):
            raise ForkError("PPU active inventory row is not an object")
        case_id = row.get("id")
        eligibility = row.get("eligibility")
        qualification = row.get("qualification")
        payload = qualification.get("payload") if isinstance(qualification, dict) else None
        model = qualification.get("model") if isinstance(qualification, dict) else None
        if (row.get("source_path") != str(case_id).partition(":")[2] or
                not isinstance(eligibility, dict) or eligibility.get("status") != "eligible" or
                not isinstance(payload, dict) or payload.get("status") != "admitted" or
                not isinstance(model, dict) or model.get("status") != "affirmative" or
                row.get("expected_model") != "DMG-CPU-B" or
                model.get("expected_model") != "DMG-CPU-B"):
            raise ForkError(f"PPU active identity, eligibility, or model changed: {case_id}")
        rom_path = payload.get("rom_path")
        if not isinstance(rom_path, str):
            raise ForkError(f"PPU payload path is missing: {case_id}")
        rom_path = git_path(rom_path).as_posix()
        if not rom_path.startswith("fixtures/ppu/payloads/mooneye/"):
            raise ForkError(f"PPU payload path escaped its admitted package: {case_id}")
        rom_size = payload.get("rom_size_bytes")
        rom_sha = payload.get("rom_sha256")
        if (isinstance(rom_size, bool) or not isinstance(rom_size, int) or
                rom_size <= 0 or rom_size > PPU_ROM_MAX_BYTES or
                not isinstance(rom_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", rom_sha)):
            raise ForkError(f"PPU payload size or digest is invalid: {case_id}")
        if any(payload.get(key) is not None
               for key in ("reference_path", "reference_size_bytes", "reference_sha256")):
            raise ForkError(f"PPU Mooneye payload unexpectedly added a reference image: {case_id}")
        rom = bounded_git_blob(rev, rom_path, repo, PPU_ROM_MAX_BYTES)
        if len(rom) != rom_size or digest(rom) != rom_sha:
            raise ForkError(f"immutable PPU payload size or digest changed: {case_id}")
        actual_active.append({
            "id": case_id,
            "payload_path": rom_path,
            "payload_size_bytes": rom_size,
            "payload_sha256": rom_sha,
            "expected_model": "DMG-CPU-B",
        })
    expected_active = record.get("active")
    if not isinstance(expected_active, list) or expected_active != actual_active:
        raise ForkError("PPU active payload count, path, size, digest, or model differs from its manifest")

    excluded = manifest.get("excluded")
    if not isinstance(excluded, list) or len(excluded) != len(PPU_EXCLUDED_IDS):
        raise ForkError("PPU excluded inventory count changed")
    if [row.get("id") for row in excluded if isinstance(row, dict)] != list(PPU_EXCLUDED_IDS):
        raise ForkError("PPU excluded IDs changed or an excluded case was promoted")
    if any(not isinstance(row, dict) or row.get("eligible") is not False or row.get("executed") is not False
           for row in excluded):
        raise ForkError("PPU excluded cases must remain ineligible and unexecuted")
    if record.get("excluded_ids") != list(PPU_EXCLUDED_IDS):
        raise ForkError("PPU excluded metadata differs from the exact five-case exclusion list")
    return len(actual_active), len(excluded)


def manifest_cases(rev: str, repo: Path, spec: dict, verify_blobs: bool) -> list[dict]:
    validate_ppu_inventory(rev, repo, spec)
    cases: list[dict] = []
    ids: set[str] = set()
    listed_manifests = {item["path"] for item in spec.get("fixture_manifests", [])}
    tree = subprocess.run(["git", "ls-tree", "-r", "--name-only", rev, "--", "fixtures"],
                          cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, check=False)
    if tree.returncode:
        raise ForkError(f"cannot enumerate immutable fixture tree: {tree.stderr.strip()}")
    actual_manifests = {line for line in tree.stdout.splitlines() if line.endswith("/manifest.json")}
    if actual_manifests != listed_manifests:
        raise ForkError(f"fixture manifest union differs from immutable tree: missing={sorted(actual_manifests-listed_manifests)} extra={sorted(listed_manifests-actual_manifests)}")
    catalogs: dict[str, dict] = {}
    for item in spec.get("disposition_catalogs", []):
        raw = git_blob(rev, item["path"], repo)
        if digest(raw) != item.get("sha256"):
            raise ForkError(f"disposition catalog digest changed at {item['path']}")
        try:
            catalogs[item["path"]] = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ForkError(f"invalid disposition catalog {item['path']}: {exc}") from exc
    cgb_catalog_path = "tests/external/cgb-corpus-inventory.json"
    cgb_catalog = catalogs.get(cgb_catalog_path)
    cgb_rows = {row.get("id"): row for row in cgb_catalog.get("cases", [])} if cgb_catalog else {}
    if cgb_catalog is None or len(cgb_rows) != 107:
        raise ForkError("CGB corpus disposition inventory must retain all 107 rows")
    dispositions = {}
    for row in cgb_rows.values():
        status = row.get("evaluator_disposition", {}).get("state")
        if status == "expected-failure": dispositions["expected_failure"] = dispositions.get("expected_failure", 0) + 1
        elif status == "pass": dispositions["pass"] = dispositions.get("pass", 0) + 1
        elif status in {"prior-observation", "prior-phase-observation"}:
            dispositions["prior_observation"] = dispositions.get("prior_observation", 0) + 1
        else:
            raise ForkError(f"unknown CGB corpus disposition for {row.get('id')}: {status}")
    if dispositions != {"expected_failure": 82, "pass": 16, "prior_observation": 9}:
        raise ForkError(f"CGB corpus expected outcome classes changed: {dispositions}")
    for item in spec.get("fixture_manifests", []):
        path = git_path(item["path"]).as_posix()
        manifest_dir = PurePosixPath(path).parent
        raw = (bounded_git_blob(rev, path, repo, PPU_MANIFEST_MAX_BYTES)
               if path == PPU_MANIFEST_PATH else git_blob(rev, path, repo))
        if digest(raw) != item.get("sha256"):
            raise ForkError(f"fixture manifest digest changed at {path}")
        try:
            manifest = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ForkError(f"invalid fixture manifest {path}: {exc}") from exc
        rows = manifest.get("fixtures", [])
        before = len(cases)
        for row in rows:
            filename = row.get("file") or row.get("rom")
            if isinstance(filename, dict):
                filename = filename.get("path")
            if not isinstance(filename, str) or not filename.lower().endswith(ROM_SUFFIXES):
                continue
            rom_path = fixture_git_path(manifest_dir, filename)
            case = make_case(path, row, rom_path)
            add_case(case, cases, ids)
        root_rom = manifest.get("rom")
        if isinstance(root_rom, dict):
            filename = root_rom.get("path")
            rom_sha = root_rom.get("sha256")
            rom_size = root_rom.get("size_bytes")
            row = {"id": manifest_dir.name, "file": filename,
                   "sha256": rom_sha, "size_bytes": rom_size}
        else:
            filename = root_rom
            row = {"id": manifest_dir.name, "file": filename,
                   "sha256": manifest.get("sha256"),
                   "size_bytes": manifest.get("size_bytes")}
        if isinstance(filename, str) and filename.lower().endswith(ROM_SUFFIXES):
            rom_path = fixture_git_path(manifest_dir, filename)
            add_case(make_case(path, row or {"id": manifest_dir.name, "file": filename}, rom_path),
                     cases, ids)
        count = len(cases) - before
        if count != item.get("rom_rows"):
            raise ForkError(f"{path}: spec says {item.get('rom_rows')} ROM rows, immutable manifest contains {count}")
        if verify_blobs:
            for case in cases[before:]:
                verify_rom(rev, repo, case)

    for item in spec.get("acceptance_lists", []):
        raw = git_blob(rev, item["path"], repo)
        if digest(raw) != item.get("sha256"):
            raise ForkError(f"acceptance list digest changed at {item['path']}")
        rows = [line.strip() for line in raw.decode("utf-8").splitlines()
                if line.strip() and not line.lstrip().startswith("#")]
        if len(rows) != item.get("case_rows"):
            raise ForkError(f"{item['path']}: acceptance row count differs from the pinned inventory")
        before = len(cases)
        for line in rows:
            values = dict(part.split("=", 1) for part in line.split() if "=" in part)
            case_id = values.get("id")
            rom_path = values.get("rom")
            if not case_id or not rom_path:
                raise ForkError(f"unparseable acceptance row in {item['path']}: {line}")
            rom_path = git_path(rom_path).as_posix()
            case = {
                "id": f"accept:{case_id}", "source": item["path"], "rom": rom_path,
                "sha256": values.get("rom_sha256"), "size_bytes": int(values.get("rom_size", "0")),
                "profile": "cgb" if "cgb-cpu-e" in values.get("model_pass", "") else "dmg",
                "oracle_disposition": {key: value for key, value in values.items()
                                       if key not in {"id", "rom", "rom_sha256", "rom_size", "input_script", "input_sha256"}},
            }
            add_case(case, cases, ids)
        if len(cases) - before != item.get("case_rows"):
            raise ForkError(f"{item['path']}: acceptance row count differs from the pinned inventory")
        if verify_blobs:
            for case in cases[before:]:
                verify_rom(rev, repo, case)

    by_digest = {}
    for case in cases:
        by_digest.setdefault(case["sha256"], []).append(case)
    missing_cgb = []
    for case_id, disposition in cgb_rows.items():
        identity = str(disposition.get("qualified_identity", disposition.get("case_identity", "")))
        matches = re.findall(r"#([0-9a-f]{64})", identity)
        fixture_digest = matches[-1] if matches else None
        matching_cases = by_digest.get(fixture_digest, [])
        if not matching_cases:
            output_id = str(disposition.get("output_id", ""))
            output_tail = output_id.rsplit(":", 1)[-1]
            suite = disposition.get("suite")
            if suite == "samesuite":
                source_id = str(disposition.get("source_id", ""))
                source_stem = PurePosixPath(source_id.replace("\\", "/")).stem
                matching_cases = [case for case in cases
                                  if case["source"] == "fixtures/samesuite/manifest.json"
                                  and PurePosixPath(case["rom"]).stem == source_stem]
            else:
                matching_cases = [case for case in cases
                                  if (suite == "magentests" and case["source"] == "fixtures/magentests/manifest.json"
                                      or suite == "mooneye" and case["source"] == "fixtures/mooneye-cgb/manifest.json")
                                  and PurePosixPath(case["rom"]).stem.lower() == output_tail.lower()]
        if not matching_cases:
            missing_cgb.append(case_id)
            continue
        eligible_case = next((case for case in matching_cases if case["profile"] == "cgb"), None)
        if eligible_case is None:
            missing_cgb.append(case_id)
            continue
        eligible_case.setdefault("cgb_corpus_dispositions", []).append({
            "id": case_id,
            "evaluator_disposition": disposition.get("evaluator_disposition"),
            "execution": disposition.get("execution"),
            "author_expectation": disposition.get("author_expectation"),
            "qualified_identity": disposition.get("qualified_identity"),
        })
    if missing_cgb:
        raise ForkError(f"CGB disposition catalog rows have no matching CGB ROM digest in the fixture union: {missing_cgb[:8]}")
    acid_exclusions = [item for item in spec.get("excluded", []) if item.get("path") == "tests/acid2/manifest.json"]
    if len(acid_exclusions) != 1 or "rights-gated" not in acid_exclusions[0].get("reason", ""):
        raise ForkError("optional Acid2 rights/bytes exclusion must stay explicit")
    if len(cases) != spec.get("expected_case_count"):
        raise ForkError(f"corpus union has {len(cases)} rows, expected {spec.get('expected_case_count')}")
    if any(case.get("source") == PPU_MANIFEST_PATH or
           str(case.get("rom", "")).startswith("fixtures/ppu/") for case in cases):
        raise ForkError("PPU inventory entered the continuation work list")
    return cases


def make_case(manifest_path: str, row: dict, rom_path: str) -> dict:
    filename = row.get("file") or row.get("rom")
    if isinstance(filename, dict):
        filename = filename.get("path")
    case_key = row.get("id") or row.get("alias") or PurePosixPath(filename.replace("\\", "/")).stem
    profile = profile_for(manifest_path, row, filename)
    disposition_keys = ("expect", "expected", "expected_role", "expected_disposition",
                        "observed_disposition", "evaluator_status", "author_expectation",
                        "note", "evidence_class", "model", "model_pass", "model_fail", "mode")
    return {
        "id": f"{PurePosixPath(manifest_path).parent.name}:{case_key}",
        "source": manifest_path,
        "rom": rom_path,
        "sha256": row.get("sha256"),
        "size_bytes": row.get("size_bytes"),
        "profile": profile,
        "oracle_disposition": {key: row[key] for key in disposition_keys if key in row},
    }


def profile_for(manifest_path: str, row: dict, filename: str) -> str:
    model = str(row.get("model", "")).lower()
    model_pass = row.get("model_pass", [])
    if isinstance(model_pass, list):
        model_pass = " ".join(model_pass)
    if "dmg" in model or "dmg-cpu-b" in str(model_pass).lower():
        return "dmg"
    if "cgb" in model or "cgb-cpu-e" in str(model_pass).lower():
        return "cgb"
    name = PurePosixPath(filename.replace("\\", "/")).name.lower()
    if "banking-dmg" in name or manifest_path.startswith("fixtures/mooneye/") or manifest_path.startswith("fixtures/mooneye-mbc/"):
        return "dmg"
    if manifest_path.startswith(("fixtures/age/", "fixtures/cgb-", "fixtures/magentests/",
                                 "fixtures/samesuite/", "fixtures/mooneye-cgb/")):
        return "cgb"
    return "dmg"


def add_case(case: dict, cases: list[dict], ids: set[str]) -> None:
    if not case.get("sha256") or not case.get("rom"):
        raise ForkError(f"case has no digest/ROM path: {case.get('id')}")
    if case["id"] in ids:
        raise ForkError(f"duplicate fork case id: {case['id']}")
    ids.add(case["id"])
    cases.append(case)


def verify_rom(rev: str, repo: Path, case: dict) -> None:
    raw = git_blob(rev, case["rom"], repo)
    if digest(raw) != case["sha256"]:
        raise ForkError(f"immutable ROM digest mismatch: {case['id']} ({case['rom']})")
    if case.get("size_bytes") is not None and len(raw) != int(case["size_bytes"]):
        raise ForkError(f"immutable ROM size mismatch: {case['id']} ({case['rom']})")
    live = live_path(repo, case["rom"])
    if not live.is_file() or digest(live.read_bytes()) != case["sha256"]:
        raise ForkError(f"working fixture missing/stale relative to immutable input: {case['id']}")


def parse_runner_output(output: str) -> tuple[list[dict], list[dict], list[dict], list[dict], list[dict], list[dict]]:
    fields: list[dict] = []
    categories: list[dict] = []
    constants: list[dict] = []
    seed_boundaries: list[dict] = []
    public_state_seeds: list[dict] = []
    boundary_predicates: list[dict] = []
    for line in output.splitlines():
        if line.startswith("field-witness "):
            parts = dict(part.split("=", 1) for part in line.split()[1:] if "=" in part)
            if parts.get("discriminator") != "nondefault" or parts.get("treatment") != "serialize":
                raise ForkError(f"malformed/non-discriminating field witness: {line}")
            fields.append(parts)
        elif line.startswith("category-witness "):
            categories.append(dict(part.split("=", 1) for part in line.split()[1:] if "=" in part))
        elif line.startswith("constant-witness "):
            constants.append(dict(part.split("=", 1) for part in line.split()[1:] if "=" in part))
        elif line.startswith("seed-boundary "):
            seed_boundaries.append(dict(part.split("=", 1) for part in line.split()[1:] if "=" in part))
        elif line.startswith("public-state-seed "):
            public_state_seeds.append(dict(part.split("=", 1) for part in line.split()[1:] if "=" in part))
        elif line.startswith("boundary-predicate "):
            boundary_predicates.append(dict(part.split("=", 1) for part in line.split()[1:] if "=" in part))
    return fields, categories, constants, seed_boundaries, public_state_seeds, boundary_predicates


def run_shard(args: argparse.Namespace) -> None:
    rev = checked_rev(args.rev, args.repo)
    spec, spec_raw = load_spec(rev, args.repo)
    cases = manifest_cases(rev, args.repo, spec, verify_blobs=False)
    if args.shards < 1 or args.shard < 0 or args.shard >= args.shards:
        raise ForkError("invalid matrix shard coordinates")
    selected = [(index, case) for index, case in enumerate(cases) if index % args.shards == args.shard]
    if not selected:
        raise ForkError(f"matrix shard {args.shard} is unexpectedly empty")
    results = []
    for index, case in selected:
        verify_rom(rev, args.repo, case)
        command = [str(args.test_exe), "case", case["id"], str(live_path(args.repo, case["rom"])), case["profile"]]
        proc = subprocess.run(command, cwd=args.repo, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, check=False)
        fields, categories, constants, _, _, _ = parse_runner_output(proc.stdout)
        if proc.returncode != 0:
            raise ForkError(f"fork case failed id={case['id']} exit={proc.returncode}\n{proc.stdout[-12000:]}")
        results.append({"index": index, **case, "field_witnesses": fields,
                        "category_witnesses": categories,
                        "constant_witnesses": constants,
                        "stdout_sha256": hashlib.sha256(proc.stdout.encode()).hexdigest()})
    generated_results = []
    generated_jobs = [(fixture, profile)
                      for fixture in spec.get("generated_field_fixtures", [])
                      for profile in fixture.get("profiles", [])]
    for generated_index, (fixture, profile) in enumerate(generated_jobs):
        if generated_index % args.shards != args.shard:
            continue
        prefix_budget = fixture.get("prefix_budgets", {}).get(profile)
        if not isinstance(prefix_budget, int) or prefix_budget <= 0:
            raise ForkError(f"generated fixture lacks a positive profile prefix budget: {fixture.get('id')} {profile}")
        proc = subprocess.run([str(args.test_exe), "generated_fields", fixture["id"], profile,
                               "--budget", str(prefix_budget)],
                              cwd=args.repo, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, check=False)
        if proc.returncode != 0:
            raise ForkError(f"generated field fork failed id={fixture.get('id')} profile={profile} exit={proc.returncode}\n{proc.stdout[-12000:]}")
        header = next((line for line in proc.stdout.splitlines()
                       if line.startswith("generated-rom ")), None)
        if header is None:
            raise ForkError(f"generated field fork omitted ROM identity: {fixture.get('id')} {profile}")
        identity = dict(part.split("=", 1) for part in header.split()[1:] if "=" in part)
        if (identity.get("id") != fixture.get("id") or identity.get("profile") != profile or
            identity.get("sha256") != fixture.get("sha256") or
            int(identity.get("size", "0")) != fixture.get("size_bytes")):
            raise ForkError(f"generated field fixture identity differs from immutable spec: {header}")
        fields, categories, constants, seeds, public_seeds, boundary_predicates = parse_runner_output(proc.stdout)
        generated_results.append({
            "id": f"generated:{fixture['id']}:{profile}",
            "fixture_id": fixture["id"], "source": fixture["source"],
            "sha256": fixture["sha256"], "size_bytes": fixture["size_bytes"],
            "profile": profile, "prefix_budget": prefix_budget,
            "boundary_origin": fixture.get("boundary_origin"),
            "boundary_predicate": fixture.get("boundary_predicate"),
            "seed_boundaries": seeds, "public_state_seeds": public_seeds,
            "boundary_predicates": boundary_predicates,
            "field_witnesses": fields,
            "category_witnesses": categories, "constant_witnesses": constants,
            "stdout_sha256": hashlib.sha256(proc.stdout.encode()).hexdigest(),
        })
    report = {
        "schema": "gabbaboy-state-fork-shard-v1", "rev": rev,
        "spec_sha256": digest(spec_raw), "shard": args.shard, "shards": args.shards,
        "runner_sha256": digest(args.test_exe.read_bytes()), "cases": results,
        "generated_field_cases": generated_results,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"state-fork shard pass shard={args.shard}/{args.shards} cases={len(results)} generated={len(generated_results)} fields={sum(len(x['field_witnesses']) for x in results + generated_results)}")


def matrix_summary(args: argparse.Namespace) -> None:
    rev = checked_rev(args.rev, args.repo)
    spec, spec_raw = load_spec(rev, args.repo)
    expected = manifest_cases(rev, args.repo, spec, verify_blobs=False)
    by_id: dict[str, dict] = {}
    generated_by_id: dict[str, dict] = {}
    for shard in range(args.shards):
        path = args.report_dir / f"state-fork-matrix-shard-{shard}.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ForkError(f"missing/invalid fork shard report {path}: {exc}") from exc
        if data.get("rev") != rev or data.get("spec_sha256") != digest(spec_raw) or data.get("shard") != shard or data.get("shards") != args.shards:
            raise ForkError(f"stale or misbound fork shard report: {path}")
        for case in data.get("cases", []):
            if case["id"] in by_id:
                raise ForkError(f"duplicate case across shards: {case['id']}")
            by_id[case["id"]] = case
        for case in data.get("generated_field_cases", []):
            if case["id"] in generated_by_id:
                raise ForkError(f"duplicate generated field case across shards: {case['id']}")
            generated_by_id[case["id"]] = case
    expected_ids = {case["id"] for case in expected}
    if set(by_id) != expected_ids:
        missing = sorted(expected_ids - set(by_id))
        extra = sorted(set(by_id) - expected_ids)
        raise ForkError(f"matrix coverage mismatch: missing={missing[:5]} extra={extra[:5]}")
    ordered = [by_id[case["id"]] for case in expected]
    expected_generated = {
        f"generated:{fixture['id']}:{profile}"
        for fixture in spec.get("generated_field_fixtures", [])
        for profile in fixture.get("profiles", [])
    }
    if set(generated_by_id) != expected_generated:
        raise ForkError(f"generated field fixture coverage mismatch: missing={sorted(expected_generated-set(generated_by_id))} extra={sorted(set(generated_by_id)-expected_generated)}")
    generated_ordered = [generated_by_id[key] for key in sorted(expected_generated)]
    for case in generated_ordered:
        fixture = next(item for item in spec["generated_field_fixtures"]
                       if item["id"] == case["fixture_id"])
        if case.get("sha256") != fixture["sha256"] or case.get("size_bytes") != fixture["size_bytes"]:
            raise ForkError(f"generated field fixture digest/size mismatch: {case['id']}")
    all_cases = ordered + generated_ordered
    report = {
        "schema": "gabbaboy-state-fork-report-v1", "rev": rev,
        "spec_sha256": digest(spec_raw), "snapshot_equivalence": True,
        "oracle_replay_claim": False, "case_count": len(ordered), "cases": ordered,
        "generated_field_case_count": len(generated_ordered),
        "generated_field_cases": generated_ordered,
        "field_witnesses": sorted({row["id"] for case in all_cases for row in case["field_witnesses"]}),
        "category_witnesses": sorted({row["id"] for case in all_cases for row in case["category_witnesses"]}),
        "expected_failure_cases": [case["id"] for case in ordered if any(
            str(value).lower() in {"expected-failure", "xfail", "fail"}
            for key, value in case.get("oracle_disposition", {}).items()
            if key in {"expect", "expected", "expected_disposition", "evaluator_status", "expected_role"})],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"state-fork matrix pass cases={len(ordered)} generated={len(generated_ordered)} field_paths={len(report['field_witnesses'])} categories={','.join(report['category_witnesses'])}")


def field_paths_from_source(source: str) -> set[str]:
    match = re.search(r"static const state_field_descriptor STATE_FIELDS\[\] = \{(.*?)\n\};", source, re.S)
    if not match:
        raise ForkError("immutable core source has no STATE_FIELDS descriptor table")
    return set(re.findall(r'\{\s*\d+u,\s*"([^\"]+)"', match.group(1)))


def validate_report(report: dict, spec: dict, source: str, rev: str) -> list[str]:
    if report.get("schema") != "gabbaboy-state-fork-report-v1" or report.get("rev") != rev:
        raise ForkError("fork report is not bound to the requested immutable revision")
    if report.get("snapshot_equivalence") is not True or report.get("oracle_replay_claim") is not False:
        raise ForkError("fork report mislabels snapshot equivalence/oracle replay")
    if report.get("case_count") != spec.get("expected_case_count") or len(report.get("cases", [])) != spec.get("expected_case_count"):
        raise ForkError("fork report is incomplete")
    expected_generated = {
        f"generated:{fixture['id']}:{profile}": (fixture, profile)
        for fixture in spec.get("generated_field_fixtures", [])
        for profile in fixture.get("profiles", [])
    }
    generated_cases = report.get("generated_field_cases", [])
    if report.get("generated_field_case_count") != len(expected_generated) or len(generated_cases) != len(expected_generated):
        raise ForkError("generated field fixture report is incomplete")
    generated_ids = {case.get("id") for case in generated_cases}
    if generated_ids != set(expected_generated):
        raise ForkError(f"generated field fixture identities differ from spec: missing={sorted(set(expected_generated)-generated_ids)} extra={sorted(generated_ids-set(expected_generated))}")
    for case in generated_cases:
        fixture, profile = expected_generated[case["id"]]
        if (case.get("fixture_id") != fixture["id"] or case.get("profile") != profile or
            case.get("sha256") != fixture["sha256"] or case.get("size_bytes") != fixture["size_bytes"] or
            case.get("source") != fixture["source"] or
            case.get("prefix_budget") != fixture.get("prefix_budgets", {}).get(profile) or
            case.get("boundary_origin") != fixture.get("boundary_origin") or
            case.get("boundary_predicate") != fixture.get("boundary_predicate")):
            raise ForkError(f"generated field fixture identity/digest mismatch: {case.get('id')}")
        seed_boundaries = case.get("seed_boundaries", [])
        if len(seed_boundaries) != 1:
            raise ForkError(f"generated save boundary lacks one measured public run: {case.get('id')}")
        seed = seed_boundaries[0]
        try:
            requested, consumed, time = (int(seed[key]) for key in ("requested", "consumed", "time"))
            reason = int(seed["reason"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ForkError(f"malformed generated save-boundary measurement: {case.get('id')}") from exc
        if (seed.get("case") != case.get("id") or requested != case.get("prefix_budget") or
            consumed <= 0 or consumed > requested or time != consumed or reason < 0):
            raise ForkError(f"generated save-boundary measurement differs from fixture contract: {case.get('id')}")
        expected_seeded = fixture.get("seeded_wire_fields", [])
        public_seeds = case.get("public_state_seeds", [])
        if expected_seeded:
            if (len(public_seeds) != 1 or public_seeds[0].get("case") != case.get("id") or
                public_seeds[0].get("origin") != fixture.get("seed_origin", "crc-valid-public-load") or
                public_seeds[0].get("fields", "").split(",") != expected_seeded):
                raise ForkError(f"generated accepted-state load witness differs from fixture contract: {case.get('id')}")
        elif public_seeds:
            raise ForkError(f"unlisted generated accepted-state load in {case.get('id')}")
        expected_values = fixture.get("required_boundary_values", {})
        actual_values = {}
        for row in case.get("boundary_predicates", []):
            if row.get("case") != case.get("id"):
                raise ForkError(f"boundary predicate witness is attributed to another case: {case.get('id')}")
            try:
                actual_values[row["id"]] = int(row["value"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ForkError(f"malformed boundary predicate witness: {case.get('id')}") from exc
        if actual_values != expected_values:
            raise ForkError(f"generated boundary values differ from executable predicate contract in {case.get('id')}")
        witnessed_fields = {row.get("id") for row in case.get("field_witnesses", [])}
        missing_fields = set(fixture.get("required_fields", [])) - witnessed_fields
        if missing_fields:
            raise ForkError(f"generated boundary predicate fields are unwitnessed in {case.get('id')}: {sorted(missing_fields)}")
        witnessed_categories = {row.get("id") for row in case.get("category_witnesses", [])}
        required_case_categories = fixture.get("required_categories_by_profile", {}).get(
            profile, fixture.get("required_categories", []))
        missing_case_categories = set(required_case_categories) - witnessed_categories
        if missing_case_categories:
            raise ForkError(f"generated boundary predicate categories are unwitnessed in {case.get('id')}: {sorted(missing_case_categories)}")
    fields = field_paths_from_source(source)
    all_cases = report["cases"] + generated_cases
    actual_witnesses: set[str] = set()
    actual_categories: set[str] = set()
    category_models: dict[str, set[str]] = {}
    category_modes: dict[str, set[str]] = {}
    actual_constants: set[tuple[str, str]] = set()
    constant_specs = [item for item in spec.get("constant_dispositions", []) if isinstance(item, dict)]
    constants_by_path = {item.get("path"): item for item in constant_specs}
    required_categories = {item["id"] for item in spec.get("in_flight_categories", [])}
    for case in all_cases:
        case_id = case.get("id")
        if not isinstance(case_id, str):
            raise ForkError("fork case has no stable identity")
        for row in case.get("field_witnesses", []):
            if row.get("case") != case_id:
                raise ForkError(f"field witness is attributed to another case: {case_id}")
            field_id = row.get("id")
            if field_id not in fields:
                raise ForkError(f"unknown field witness: {field_id}")
            try:
                value, default = int(row["value"], 16), int(row["default"], 16)
                offset, count = int(row["offset"]), int(row["count"])
                width, index = int(row["width"]), int(row["index"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ForkError(f"malformed field witness for {field_id}") from exc
            if (row.get("discriminator") != "nondefault" or row.get("treatment") != "serialize" or
                value == default or offset < 0 or count <= 0 or width <= 0 or not 0 <= index < count):
                raise ForkError(f"field witness is not an actual non-default serialized value: {field_id}")
            actual_witnesses.add(field_id)
        for row in case.get("category_witnesses", []):
            if row.get("case") != case_id or row.get("id") not in required_categories:
                raise ForkError(f"unknown/misattributed in-flight category witness in {case_id}")
            actual_categories.add(row["id"])
            category_models.setdefault(row["id"], set()).add(row.get("model", ""))
            category_modes.setdefault(row["id"], set()).add(row.get("mode", ""))
        for row in case.get("constant_witnesses", []):
            if row.get("case") != case_id:
                raise ForkError(f"constant witness is attributed to another case: {case_id}")
            try:
                value = int(row["value"])
                result_code = int(row["consumer_result"])
                address = int(row["address"], 16)
            except (KeyError, TypeError, ValueError) as exc:
                raise ForkError(f"malformed constant/consuming-path witness in {case_id}") from exc
            disposition = constants_by_path.get(row.get("id"))
            if (disposition is None or value != disposition.get("value") or
                result_code < 0 or address == 0):
                raise ForkError(f"constant/consuming-path witness has invalid observation: {case_id}")
            actual_constants.add((row.get("id", ""), case_id))
    witnessed = set(report.get("field_witnesses", []))
    if witnessed != actual_witnesses:
        raise ForkError("field witness summary differs from case-level observed values")
    explicit = set()
    for item in constant_specs:
        path = item.get("path")
        test_cases = item.get("tests")
        if (not path or not item.get("invariant") or not isinstance(test_cases, list) or
            not test_cases or not item.get("consumer")):
            raise ForkError("constant disposition lacks path, invariant, test or consuming-path evidence")
        if path in explicit:
            raise ForkError(f"duplicate constant disposition: {path}")
        explicit.add(path)
        if not isinstance(item.get("value"), int):
            raise ForkError(f"constant disposition lacks an exact invariant value: {path}")
    allowed_constants = {(item["path"], test_case) for item in constant_specs
                         for test_case in item["tests"]}
    if actual_constants != allowed_constants:
        raise ForkError(f"constant disposition witness mismatch: missing={sorted(allowed_constants-actual_constants)} extra={sorted(actual_constants-allowed_constants)}")
    unknown = (witnessed | explicit) - fields
    if unknown:
        raise ForkError(f"unknown field disposition/witness: {sorted(unknown)[:5]}")
    missing = fields - witnessed - explicit
    if missing:
        raise ForkError(f"serialized field lacks non-default witness or justified disposition: {sorted(missing)[:12]}")
    observed = set(report.get("category_witnesses", []))
    if observed != actual_categories:
        raise ForkError("category witness summary differs from case-level save-boundary witnesses")
    missing_categories = required_categories - observed
    if missing_categories:
        raise ForkError(f"in-flight category lacks save-boundary witness: {sorted(missing_categories)}")
    for item in spec.get("in_flight_categories", []):
        category_id = item["id"]
        applicability = item.get("model", "")
        models = category_models.get(category_id, set())
        modes = category_modes.get(category_id, set())
        if "DMG" in applicability and "CGB" in applicability:
            if not {"DMG", "CGB"}.issubset(models):
                raise ForkError(f"in-flight category lacks a model-applicable witness for {category_id}: {sorted(models)}")
        elif "CGB native" in applicability:
            if "CGB" not in models or "2" not in modes:
                raise ForkError(f"in-flight category lacks a native CGB boundary witness for {category_id}")
    return []


def self_test(report: dict, spec: dict, source: str, rev: str) -> None:
    corrupted = json.loads(json.dumps(report))
    category_control_spec = json.loads(json.dumps(spec))
    for fixture in category_control_spec.get("generated_field_fixtures", []):
        fixture["required_categories"] = [category for category in fixture.get("required_categories", [])
                                           if category != "hdma_byte_phase"]
        for profile, categories in fixture.get("required_categories_by_profile", {}).items():
            fixture["required_categories_by_profile"][profile] = [
                category for category in categories if category != "hdma_byte_phase"]
    for case in corrupted.get("cases", []) + corrupted.get("generated_field_cases", []):
        case["category_witnesses"] = [row for row in case.get("category_witnesses", [])
                                       if row.get("id") != "hdma_byte_phase"]
    corrupted["category_witnesses"] = [row for row in corrupted.get("category_witnesses", [])
                                        if row != "hdma_byte_phase"]
    try:
        validate_report(corrupted, category_control_spec, source, rev)
    except ForkError as exc:
        if "in-flight category lacks" not in str(exc):
            raise ForkError(f"census negative control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("census negative control passed after removing hdma_byte_phase")
    corrupted = json.loads(json.dumps(report))
    if not corrupted.get("field_witnesses"):
        raise ForkError("cannot exercise default-only field control: no witnesses exist")
    missing_field = corrupted["field_witnesses"][0]
    for case in corrupted.get("cases", []) + corrupted.get("generated_field_cases", []):
        case["field_witnesses"] = [row for row in case.get("field_witnesses", [])
                                   if row.get("id") != missing_field]
    corrupted["field_witnesses"] = [row for row in corrupted["field_witnesses"]
                                    if row != missing_field]
    try:
        validate_report(corrupted, spec, source, rev)
    except ForkError as exc:
        if "serialized field lacks" not in str(exc):
            raise ForkError(f"field negative control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("field negative control passed after deleting a field witness")
    corrupted = json.loads(json.dumps(report))
    witness = next(row for case in corrupted["cases"] + corrupted["generated_field_cases"]
                   for row in case.get("field_witnesses", []))
    witness["default"] = witness["value"]
    try:
        validate_report(corrupted, spec, source, rev)
    except ForkError as exc:
        if "non-default serialized value" not in str(exc):
            raise ForkError(f"default-only field control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("census negative control passed after making a field witness default-only")
    print("state-fork census self-test pass missing-category=refused missing-field-witness=refused default-only-field=refused")


def check_report(args: argparse.Namespace) -> None:
    rev = checked_rev(args.rev, args.repo)
    spec, _ = load_spec(rev, args.repo)
    source = git_blob(rev, "src/core/gabbaboy.c", args.repo).decode("utf-8")
    try:
        report = json.loads(args.check.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ForkError(f"cannot read fork report {args.check}: {exc}") from exc
    validate_report(report, spec, source, rev)
    print(f"state-fork census pass rev={rev} cases={report['case_count']} fields={len(report['field_witnesses'])} categories={len(report['category_witnesses'])}")
    if args.self_test:
        self_test(report, spec, source, rev)


MUTANT_OBSERVATIONS = {
    "run-result", "pcm", "frame-and-metadata", "battery-projection-or-generation-delta",
    "rumble-line-or-counter-delta", "battery-observer-counter", "rumble-observer-counter",
    "final-canonical-state-bytes", "post-load-canonical-state-bytes-or-save-status",
    "post-load-canonical-state-bytes", "post-load-canonical-save-rejected",
}

MALFORMED_TARGET_REASONS = {
    ("input_events[].at_half_dots", "generated:accepted_dma_phase:dmg"):
        "Skipping the active event timestamp makes it precede the saved machine clock; the runner stops after canonical save rejection.",
    ("input_events[].kind", "generated:accepted_dma_phase:dmg"):
        "Skipping the active event kind violates the public state validator's event-kind/value relation; the runner stops after canonical save rejection.",
    ("input_events[].value", "generated:accepted_dma_phase:dmg"):
        "Skipping the active event value leaves the kind/value pair outside the public state validator's accepted relation; the runner stops after canonical save rejection.",
    ("div", "generated:div_read:dmg"):
        "The div_read DMG seed ties div=0xAC to divider_counter=0xAC00, and the state invariant requires div to equal the counter high byte; omitting div therefore causes canonical save rejection.",
    ("hdma.active", "generated:native_pipeline_hdma:cgb"):
        "The native_pipeline_hdma CGB cut is mid-byte with nonzero HDMA byte phase; the accepted-state invariant requires an active transfer for that phase, so omitting hdma.active causes canonical save rejection.",
    ("serial_control", "generated:bus_unsupported:cgb"):
        "At the serial-rewrite CGB cut, an active internal serial transfer has serial_control=0x81 and a nonzero edge countdown; any distinct legal single-field control value breaks the active/control/countdown invariant, so canonical save rejects the omitted target.",
    ("serial_edge_remaining", "generated:bus_unsupported:cgb"):
        "At the serial-rewrite CGB cut, an active internal serial transfer has serial_control=0x81 and a nonzero edge countdown; restoring a zero countdown breaks the active/control/countdown invariant, so canonical save rejects the omitted target.",
    ("serial_active", "generated:bus_unsupported:cgb"):
        "At the serial-rewrite CGB cut, serial_control=0x81 denotes an active internal transfer; clearing serial_active while leaving that restored control bit set violates the serial relation, so canonical save rejects the omitted target.",
    ("tac", "generated:timer_reload:cgb"):
        "At the timer_reload CGB cut, divider_counter=0x005C and timer_signal=1; TAC value 5 is the only accepted selector in this fixture whose enabled tap is high, so omitting tac causes canonical save rejection.",
    ("timer_reload_pending", "generated:timer_reload:cgb"):
        "At the timer_reload CGB cut, timer_reload_remaining is four; the accepted-state invariant requires a pending reload whenever remaining is nonzero, so omitting timer_reload_pending causes canonical save rejection.",
    ("timer_signal", "generated:timer_reload:cgb"):
        "At the timer_reload CGB cut, TAC=5 and divider_counter=0x005C derive timer_signal=1; omitting the derived signal breaks that accepted-state invariant, so canonical save rejects the target.",
    ("wram_bank", "generated:native_pipeline:cgb"):
        "At the native_pipeline CGB cut, the effective WRAM bank is derived from the restored SVBK value; the accepted-state invariant requires wram_bank=(svbk==0 ? 1 : svbk), so omitting the cache assignment causes canonical save rejection.",
    ("svbk", "generated:native_pipeline:cgb"):
        "At the native_pipeline CGB cut, wram_bank is greater than one and the accepted-state invariant requires it to equal SVBK; raw SVBK zero only aliases effective bank one, so no distinct valid SVBK value exists and canonical save rejects the omitted target.",
    ("ppu_fetch_source", "generated:dmg_fetch_map_address:dmg"):
        "At the DMG map-address cut, the active fetch source is the window and ppu_window_started is set; the accepted-state invariant requires ppu_fetch_source and ppu_window_started to agree, so omitting the source latch rejects the target at canonical save.",
    ("ppu_fetch_stage", "generated:dmg_ppu_pipeline:dmg"):
        "At the DMG pipeline cut, ppu_fetch_stage is MAP_DATA (1) while the sampled map address is 0x9801 and the window source is 1. The XOR poison is outside the stage range, so the legal fallback is MAP_ADDRESS (0); live field validation accepts 0, then the accepted-state stage/latch rule rejects MAP_ADDRESS with nonzero map/source latches at canonical save.",
    ("ppu_fine_scroll", "generated:dmg_ppu_pipeline:dmg"):
        "At the DMG pipeline cut, ppu_fine_scroll is 3, ppu_transfer_age is 11 and ppu_output_x is 2. Once output starts, the lower and upper DMG transfer-age bounds pin fine scroll to 3; the bounded distinct-value poison probe therefore retains 3 ^ 0x5A = 0x59. Live field validation requires ppu_fine_scroll <= 7, so canonical save rejects that retained poison.",
    ("ppu_transfer_age", "generated:dmg_ppu_pipeline:dmg"):
        "At the DMG pipeline cut, ppu_transfer_age is 11, ppu_fine_scroll is 3 and ppu_output_x is 2. The lower and upper DMG transfer-age bounds pin the value to 8 plus fine scroll (11); the bounded distinct-value poison probe rejects candidates 0 through 3 at the lower bound and retains 11 ^ 0x5A = 0x51. Live field validation first rejects 0x51 above the field limit 15; the relational upper bound is also 11.",
    ("ppu_window_started", "generated:dmg_ppu_pipeline:dmg"):
        "At the DMG pipeline cut, ppu_fetch_stage is MAP_DATA (1), ppu_fetch_source is the window (1), and ppu_window_started is set (1). Boolean poisoning toggles ppu_window_started from 1 to 0; live field validation accepts 0, then the accepted-state source/window-started equality rejects the mismatch at canonical save.",
    ("ppu_object_fetch_stage", "generated:dmg_object_low_data:dmg"):
        "At the dmg_object_low_data cut, LOW_DATA is active with a captured low-plane address, object ownership and four stages remaining; omitting the stage leaves the target IDLE while these active bytes remain, violating the idle-object invariant and causing canonical save rejection.",
    ("ppu_object_fetch_slot", "generated:dmg_object_overlap:dmg"):
        "At the dmg_object_overlap cut, active slot 1 is the selected object whose left edge matches ppu_output_x and whose processed bit is set; omitting the slot leaves the target's poisoned slot, whose selected geometry does not match the active merge position, so canonical save rejects it.",
    ("ppu_object_fetch_row", "generated:dmg_object_low_data:dmg"):
        "At the dmg_object_low_data cut, row 1 is derived from LY and the selected object's Y coordinate; omitting the row leaves the poisoned row, which differs from the derived row and violates the object-fetch relation.",
    ("ppu_object_fetch_tile", "generated:dmg_object_low_data:dmg"):
        "At the dmg_object_low_data cut, selected OAM entry 1 supplies tile 1; omitting the tile leaves the poisoned tile, which differs from the selected object's derived tile and violates the object-fetch relation.",
    ("ppu_object_fetch_low_address", "generated:dmg_object_low_data:dmg"):
        "At the dmg_object_low_data cut, tile 1 row 1 requires low-plane address 0x8012; omitting the address leaves the poisoned value and violates the stage's exact address relation.",
    ("ppu_object_fetch_high_address", "generated:dmg_object_high_data:dmg"):
        "At the dmg_object_high_data cut, the high-plane address must equal the latched low-plane address plus one (0x8013); omitting it violates the exact stage address relation.",
    ("ppu_object_pending_raw", "generated:dmg_object_overlap:dmg"):
        "At the dmg_object_overlap cut, each pending raw color must agree with its object attributes and selected-object identity; omitting the raw plane leaves poisoned colors that make those pending arrays inconsistent, so canonical save rejects the state.",
    ("ppu_object_pending_attributes", "generated:dmg_object_overlap:dmg"):
        "At the dmg_object_overlap cut, pending attributes must match the selected object named by each nonzero pending index; omitting attributes leaves poisoned values that violate that relation, so canonical save rejects the state.",
    ("ppu_object_pending_index", "generated:dmg_object_overlap:dmg"):
        "At the dmg_object_overlap cut, every nonzero pending raw color must name its selected OAM object with a valid one-based identity; omitting indices leaves zero or unrelated poisoned identities and canonical save rejects the state.",
    ("ppu_dmg_fetch_owner", "generated:dmg_object_low_address:dmg"):
        "At the dmg_object_low_address cut, the non-idle LOW_ADDRESS stage requires OBJECT ownership; omitting ppu_dmg_fetch_owner leaves the target's BACKGROUND owner and violates the fetch-owner relation, so canonical save rejects it.",
    ("ppu_dmg_object_wait", "generated:dmg_object_wait:dmg"):
        "At the dmg_object_wait cut, the WAIT stage requires the exact six-half-dot handoff wait; omitting ppu_dmg_object_wait leaves a different value and violates the wait-stage relation, so canonical save rejects it.",
    ("ppu_dmg_object_progress", "generated:dmg_object_wait:dmg"):
        "At the dmg_object_wait cut, the WAIT stage requires five remaining object-fetch stages; omitting ppu_dmg_object_progress leaves a different value and violates the wait-stage relation, so canonical save rejects it.",
    ("ppu_window_y_triggered", "generated:dmg_window_restart:dmg"):
        "At the dmg_window_restart cut, the retained line-1 restart state has ppu_window_started set and requires a prior WY trigger; omitting ppu_window_y_triggered leaves the target untriggered and violates the window-restart relation, so canonical save rejects it.",
}


def validate_mutant_manifest(report: dict, spec: dict) -> list[dict]:
    witnessed = set(report.get("field_witnesses", []))
    manifest = spec.get("field_mutants")
    if not isinstance(manifest, list) or not manifest:
        raise ForkError("field mutation manifest is missing")
    by_path: dict[str, dict] = {}
    for item in manifest:
        if not isinstance(item, dict):
            raise ForkError("field mutation manifest contains a malformed entry")
        path, case_id = item.get("field"), item.get("case")
        observations = item.get("expected_observations")
        if (not isinstance(path, str) or not isinstance(case_id, str) or
            not isinstance(observations, list) or not observations or
            not set(observations).issubset(MUTANT_OBSERVATIONS)):
            raise ForkError(f"field mutation manifest entry is incomplete: {path}")
        malformed_reason = item.get("malformed_target_reason")
        if "post-load-canonical-save-rejected" in observations:
            exact_reason = MALFORMED_TARGET_REASONS.get((path, case_id))
            if (observations != ["post-load-canonical-save-rejected"] or
                not isinstance(malformed_reason, str) or
                malformed_reason != exact_reason):
                raise ForkError(f"malformed-target reason differs from its exact fixture invariant: {path} case={case_id}")
        elif malformed_reason is not None:
            raise ForkError(f"unexpected malformed-target reason outside a save-rejection mutation: {path}")
        if path in by_path:
            raise ForkError(f"field mutation manifest duplicates field: {path}")
        by_path[path] = item
    missing = witnessed - set(by_path)
    extra = set(by_path) - witnessed
    if missing or extra:
        raise ForkError(f"field mutation manifest coverage differs from non-default field witnesses: missing={sorted(missing)[:8]} extra={sorted(extra)[:8]}")
    report_cases = {case.get("id"): case for case in report.get("cases", []) + report.get("generated_field_cases", [])}
    for path, item in by_path.items():
        case_id = item["case"]
        case = report_cases.get(case_id)
        if case is None:
            raise ForkError(f"mutant fixture is unexercising or unknown for {path}: {case_id}")
        rows = [row for row in case.get("field_witnesses", []) if row.get("id") == path]
        if not any(row.get("discriminator") == "nondefault" and
                   int(row.get("value", "0"), 16) != int(row.get("default", "0"), 16)
                   for row in rows):
            raise ForkError(f"mutant fixture does not witness a non-default {path}: {case_id}")
    return manifest


def mutant_controls(args: argparse.Namespace) -> None:
    rev = checked_rev(args.rev, args.repo)
    spec, _ = load_spec(rev, args.repo)
    source = git_blob(rev, "src/core/gabbaboy.c", args.repo).decode("utf-8")
    report_path = args.check or (args.build_dir / "state-fork-matrix.json")
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ForkError(f"cannot read fork report {report_path}: {exc}") from exc
    validate_report(report, spec, source, rev)
    validate_mutant_manifest(report, spec)
    cases = manifest_cases(rev, args.repo, spec, verify_blobs=False)
    sample = next((case for case in cases if case.get("rom")), None)
    if sample is None:
        raise ForkError("Windows Git-path control has no immutable ROM fixture")
    windows_path = str(PureWindowsPath(sample["rom"]))
    normalized_blob = git_blob(rev, windows_path, args.repo)
    if normalized_blob != git_blob(rev, sample["rom"], args.repo):
        raise ForkError("Windows Git-path control resolved a different immutable blob")
    missing = json.loads(json.dumps(spec))
    missing["field_mutants"].pop()
    try:
        validate_mutant_manifest(report, missing)
    except ForkError as exc:
        if "field mutation manifest coverage differs" not in str(exc):
            raise ForkError(f"missing-record control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("mutation checker accepted a missing field record")
    unexercising = json.loads(json.dumps(spec))
    unexercising["field_mutants"][0]["case"] = "generated:unexercising-control:dmg"
    try:
        validate_mutant_manifest(report, unexercising)
    except ForkError as exc:
        if "mutant fixture is unexercising or unknown" not in str(exc):
            raise ForkError(f"unexercising-fixture control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("mutation checker accepted an unexercising fixture")
    count_spec = json.loads(json.dumps(spec))
    count_item = next((item for item in count_spec["field_mutants"]
                       if item.get("field") == "input_event_count"), None)
    if (count_item is None or count_item.get("case") != "generated:accepted_dma_phase:dmg" or
        count_item.get("expected_observations") != ["post-load-canonical-state-bytes"] or
        "malformed_target_reason" in count_item):
        raise ForkError("input event count control does not require an accepted canonical-byte discrepancy")
    count_item["expected_observations"] = ["post-load-canonical-save-rejected"]
    count_item["malformed_target_reason"] = "old count omission rejection"
    try:
        validate_mutant_manifest(report, count_spec)
    except ForkError as exc:
        if "exact fixture invariant" not in str(exc):
            raise ForkError(f"input event count rejection control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("mutation checker accepted the obsolete input event count rejection proof")
    wrong_invariant = json.loads(json.dumps(spec))
    malformed_item = next((item for item in wrong_invariant["field_mutants"]
                           if "malformed_target_reason" in item), None)
    if malformed_item is None:
        raise ForkError("malformed-target invariant negative control has no declared case")
    malformed_item["malformed_target_reason"] = "canonical save rejected"
    try:
        validate_mutant_manifest(report, wrong_invariant)
    except ForkError as exc:
        if "exact fixture invariant" not in str(exc):
            raise ForkError(f"malformed-target invariant control failed for wrong reason: {exc}") from exc
    else:
        raise ForkError("mutation checker accepted a generic malformed-target reason")
    print("state-fork mutant controls pass missing-record=refused unexercising-fixture=refused malformed-invariant-reason=refused windows-git-path=normalized")


def mutant_command(case: dict, test_exe: Path, repo: Path,
                   field: str | None = None) -> list[str]:
    if "fixture_id" in case:
        command = [str(test_exe), "generated_fields", case["fixture_id"], case["profile"],
                   "--budget", str(case["prefix_budget"])]
    else:
        command = [str(test_exe), "case", case["id"],
                   str(live_path(repo, case["rom"])), case["profile"]]
    if field is not None:
        command.extend(["--mutant", field])
    return command


def run_mutant_shard(args: argparse.Namespace) -> None:
    rev = checked_rev(args.rev, args.repo)
    spec, spec_raw = load_spec(rev, args.repo)
    source = git_blob(rev, "src/core/gabbaboy.c", args.repo).decode("utf-8")
    matrix_path = args.build_dir / "state-fork-matrix.json"
    try:
        matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ForkError(f"cannot read fork matrix {matrix_path}: {exc}") from exc
    validate_report(matrix, spec, source, rev)
    manifest = validate_mutant_manifest(matrix, spec)
    if args.shards < 1 or args.shard < 0 or args.shard >= args.shards:
        raise ForkError("invalid mutant shard coordinates")
    report_cases = {case.get("id"): case for case in matrix.get("cases", []) + matrix.get("generated_field_cases", [])}
    rows = []
    for index, item in enumerate(manifest):
        if index % args.shards != args.shard:
            continue
        field, case_id = item["field"], item["case"]
        case = report_cases[case_id]
        normal_command = mutant_command(case, args.control_exe, args.repo)
        mutant_command_line = mutant_command(case, args.test_exe, args.repo, field)
        try:
            control = subprocess.run(normal_command, cwd=args.repo, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, check=False, timeout=20)
            mutant = subprocess.run(mutant_command_line, cwd=args.repo, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, check=False, timeout=20)
        except subprocess.TimeoutExpired as exc:
            raise ForkError(f"mutant/control timeout is not a semantic kill field={field} case={case_id}: {exc}") from exc
        control_output = control.stdout + control.stderr
        mutant_output = mutant.stdout + mutant.stderr
        sanitizer_output = re.compile(
            r"AddressSanitizer:|UndefinedBehaviorSanitizer|runtime error:|"
            r"DEADLYSIGNAL|Segmentation fault|Floating point exception|"
            r"heap-buffer-overflow|stack-buffer-overflow")
        if control.returncode != 0 or f"state-fork pass case={case_id}" not in control_output:
            raise ForkError(f"unmutated control did not pass field={field} case={case_id} exit={control.returncode}\n{control_output[-4000:]}")
        if sanitizer_output.search(control_output):
            raise ForkError(f"unmutated control reported a sanitizer/runtime failure field={field} case={case_id}\n{control_output[-4000:]}")
        if sanitizer_output.search(mutant_output):
            raise ForkError(f"field omission caused a sanitizer/runtime failure, not a semantic discrepancy field={field} case={case_id} exit={mutant.returncode}\n{mutant_output[-4000:]}")
        if mutant.returncode != 1 or "state-fork mismatch" not in mutant_output:
            raise ForkError(f"field omission was not a semantic discrepancy field={field} case={case_id} exit={mutant.returncode}\n{mutant_output[-4000:]}")
        assignment_proof = re.search(
            rf"state-fork mutation-applied field={re.escape(field)} case={re.escape(case_id)} skipped_assignments=(\d+) field_count=(\d+)",
            mutant.stdout)
        if assignment_proof is None or assignment_proof.group(1) != assignment_proof.group(2):
            raise ForkError(f"field omission did not prove every named assignment was skipped: {field} {case_id}\n{mutant_output[-4000:]}")
        if ("state-fork setup failure" in mutant_output or "state-fork load failure" in mutant_output or
            "state-fork observer failure" in mutant_output):
            raise ForkError(f"field omission failed during setup/load, not continuation comparison: {field} {case_id}\n{mutant_output[-4000:]}")
        observed = sorted({match.group(1) for match in re.finditer(
            rf"state-fork discrepancy case={re.escape(case_id)} observation=([a-z0-9-]+)", mutant_output)})
        expected = sorted(set(item["expected_observations"]))
        rejected_save = "post-load-canonical-save-rejected" in observed
        if rejected_save:
            if expected != ["post-load-canonical-save-rejected"] or observed != expected:
                raise ForkError(f"canonical save rejection is not the exact declared malformed-target proof field={field} case={case_id}: expected={expected} observed={observed}\n{mutant_output[-4000:]}")
            if ("state-fork semantic-stop kind=post-load-canonical-save-rejected" not in mutant_output or
                "state-fork continuation-start" in mutant_output):
                raise ForkError(f"rejected target save did not stop before continuation field={field} case={case_id}\n{mutant_output[-4000:]}")
        else:
            accepted_expected = set(expected)
            if "post-load-canonical-state-bytes-or-save-status" in accepted_expected:
                accepted_expected.remove("post-load-canonical-state-bytes-or-save-status")
                accepted_expected.add("post-load-canonical-state-bytes")
            if not accepted_expected.issubset(set(observed)):
                raise ForkError(f"field omission missed its declared continuation discrepancy field={field} case={case_id}: expected={expected} observed={observed}\n{mutant_output[-4000:]}")
            if "state-fork continuation-start" not in mutant_output:
                raise ForkError(f"valid target did not reach future fork comparisons field={field} case={case_id}\n{mutant_output[-4000:]}")
        rows.append({"field": field, "case": case_id, "expected_observations": expected,
            "proof_class": "post-load-canonical-save-rejected" if rejected_save else
                "post-load-canonical-bytes-and-continuation",
            "observed_observations": observed, "control_exit": control.returncode,
            "mutant_exit": mutant.returncode,
            "control_output_sha256": digest(control_output.encode()),
            "mutant_output_sha256": digest(mutant_output.encode())})
    if not args.report:
        raise ForkError("--mutants needs --report for the shard evidence")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    result = {"schema": "gabbaboy-state-fork-mutants-shard-v1", "rev": rev,
        "spec_sha256": digest(spec_raw), "shard": args.shard, "shards": args.shards,
        "mutant_core_sha256": digest(args.mutant_core.read_bytes()), "mutants": rows}
    args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"state-fork mutant shard pass rev={rev} shard={args.shard}/{args.shards} fields={len(rows)}")


def mutant_summary(args: argparse.Namespace) -> None:
    rev = checked_rev(args.rev, args.repo)
    spec, spec_raw = load_spec(rev, args.repo)
    source = git_blob(rev, "src/core/gabbaboy.c", args.repo).decode("utf-8")
    try:
        matrix = json.loads((args.report_dir / "state-fork-matrix.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ForkError(f"cannot read fork matrix for mutant summary: {exc}") from exc
    validate_report(matrix, spec, source, rev)
    manifest = validate_mutant_manifest(matrix, spec)
    by_manifest = {row["field"]: row for row in manifest}
    expected_mutant_core = digest(fork_mutant_source(source).encode("utf-8"))
    combined = []
    for shard in range(args.shards):
        path = args.report_dir / f"state-fork-mutants-shard-{shard}.json"
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ForkError(f"cannot read mutant shard {shard}: {exc}") from exc
        if (result.get("schema") != "gabbaboy-state-fork-mutants-shard-v1" or
            result.get("rev") != rev or result.get("shard") != shard or
            result.get("shards") != args.shards or result.get("spec_sha256") != digest(spec_raw) or
            result.get("mutant_core_sha256") != expected_mutant_core):
            raise ForkError(f"mutant shard metadata mismatch: {shard}")
        combined.extend(result.get("mutants", []))
    paths = [row.get("field") for row in combined]
    expected = [row.get("field") for row in manifest]
    if len(paths) != len(set(paths)) or set(paths) != set(expected):
        raise ForkError(f"mutant coverage differs from immutable manifest: missing={sorted(set(expected)-set(paths))[:8]} extra={sorted(set(paths)-set(expected))[:8]}")
    for row in combined:
        field = row.get("field")
        declared = by_manifest[field]
        observations = row.get("observed_observations")
        expected_observations = sorted(set(declared["expected_observations"]))
        proof_class = row.get("proof_class")
        proof_observations = set(observations or [])
        if proof_class == "post-load-canonical-save-rejected":
            valid_proof = (expected_observations == ["post-load-canonical-save-rejected"] and
                           proof_observations == {"post-load-canonical-save-rejected"})
        else:
            required = set(expected_observations)
            if "post-load-canonical-state-bytes-or-save-status" in required:
                required.remove("post-load-canonical-state-bytes-or-save-status")
                required.add("post-load-canonical-state-bytes")
            valid_proof = proof_class == "post-load-canonical-bytes-and-continuation" and required.issubset(proof_observations)
        if (row.get("case") != declared.get("case") or
            row.get("expected_observations") != expected_observations or
            not isinstance(observations, list) or not set(observations).issubset(MUTANT_OBSERVATIONS) or
            not valid_proof or
            row.get("control_exit") != 0 or row.get("mutant_exit") != 1 or
            not re.fullmatch(r"[0-9a-f]{64}", str(row.get("control_output_sha256", ""))) or
            not re.fullmatch(r"[0-9a-f]{64}", str(row.get("mutant_output_sha256", "")))):
            raise ForkError(f"mutant result differs from its fixture/observation contract: {field}")
    combined.sort(key=lambda row: row["field"])
    proof_class_counts: dict[str, int] = {}
    for row in combined:
        proof_class = row["proof_class"]
        proof_class_counts[proof_class] = proof_class_counts.get(proof_class, 0) + 1
    args.report.parent.mkdir(parents=True, exist_ok=True)
    result = {"schema": "gabbaboy-state-fork-mutants-v1", "rev": rev,
        "spec_sha256": digest(spec_raw), "mutant_count": len(combined),
        "proof_class_counts": proof_class_counts, "mutants": combined}
    args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"state-fork mutant summary pass rev={rev} fields={len(combined)} proof_classes={proof_class_counts}")


def self_test_inventory(args: argparse.Namespace) -> None:
    rev = checked_rev(args.rev, args.repo)
    spec, _ = load_spec(rev, args.repo)
    active_count, excluded_count = validate_ppu_inventory(rev, args.repo, spec)
    cases = manifest_cases(rev, args.repo, spec, verify_blobs=False)
    if (active_count != 4 or excluded_count != 5 or len(cases) != EXPECTED_CONTINUATION_CASES or
            any(case.get("source") == PPU_MANIFEST_PATH or
                str(case.get("rom", "")).startswith("fixtures/ppu/") for case in cases)):
        raise ForkError("positive PPU metadata accounting changed the 153-case continuation work list")
    fetch_controls = 0

    def reject_fetch_mutation(label: str, expected: str, mutate) -> None:
        nonlocal fetch_controls
        candidate = json.loads(json.dumps(spec))
        mutate(candidate)
        try:
            fetch_cut_fixtures(candidate)
        except ForkError as error:
            if expected not in str(error):
                raise ForkError(f"fetch inventory control {label} failed for the wrong reason: {error}") from None
            fetch_controls += 1
            return
        raise ForkError(f"fetch inventory control accepted {label}")

    reject_fetch_mutation(
        "missing object category", "omits a required category",
        lambda candidate: next(row for row in candidate["generated_field_fixtures"]
                               if row.get("id") == "dmg_object_wait")["required_categories"].remove(
                                   "ppu_object_fetch"),
    )
    reject_fetch_mutation(
        "missing object field", "omits a required field",
        lambda candidate: next(row for row in candidate["generated_field_fixtures"]
                               if row.get("id") == "dmg_object_wait")["required_fields"].remove(
                                   "ppu_object_fetch_stage"),
    )
    reject_fetch_mutation(
        "duplicate object fixture", "duplicate object/window fixture",
        lambda candidate: candidate["generated_field_fixtures"].append(json.loads(json.dumps(
            next(row for row in candidate["generated_field_fixtures"]
                 if row.get("id") == "dmg_object_wait")))),
    )
    reject_fetch_mutation(
        "unknown object fixture", "cut inventory mismatch",
        lambda candidate: candidate["generated_field_fixtures"].append(
            {"id": "dmg_object_uninventoried"}),
    )
    boundary_fixture = next(row for row in fetch_cut_fixtures(spec)
                            if row.get("id") == "dmg_object_wait")
    boundary_case = "generated:dmg_object_wait:dmg"
    correct_rows = [{"case": boundary_case, "id": key, "value": str(value)}
                    for key, value in boundary_fixture["required_boundary_values"].items()]
    validate_fetch_cut_boundary(boundary_fixture, correct_rows)
    wrong_rows = json.loads(json.dumps(correct_rows))
    wrong_rows[0]["value"] = str(int(wrong_rows[0]["value"]) + 1)
    try:
        validate_fetch_cut_boundary(boundary_fixture, wrong_rows)
    except ForkError as error:
        if "exact boundary values differ" not in str(error):
            raise ForkError(f"fetch wrong-boundary control failed for the wrong reason: {error}") from None
        fetch_controls += 1
    else:
        raise ForkError("fetch inventory control accepted a wrong boundary value")

    controls = 0

    def reject_mutation(label: str, expected: str, mutate) -> None:
        nonlocal controls
        candidate = json.loads(json.dumps(spec))
        mutate(candidate)
        try:
            validate_ppu_inventory(rev, args.repo, candidate)
        except ForkError as error:
            if expected not in str(error):
                raise ForkError(f"PPU inventory control {label} failed for the wrong reason: {error}") from None
            controls += 1
            return
        raise ForkError(f"PPU inventory control accepted {label}")

    reject_mutation(
        "omitted active case", "PPU active payload count, path, size, digest, or model",
        lambda candidate: candidate["ppu_inventory"]["active"].pop(),
    )
    reject_mutation(
        "changed manifest digest", "PPU manifest path, digest, or schema pin",
        lambda candidate: candidate["ppu_inventory"].update(manifest_sha256="0" * 64),
    )
    reject_mutation(
        "changed payload path", "PPU active payload count, path, size, digest, or model",
        lambda candidate: candidate["ppu_inventory"]["active"][0].update(
            payload_path="fixtures/ppu/payloads/mooneye/other.gb"),
    )
    reject_mutation(
        "extra active row", "PPU active payload count, path, size, digest, or model",
        lambda candidate: candidate["ppu_inventory"]["active"].append(
            json.loads(json.dumps(candidate["ppu_inventory"]["active"][0]))),
    )
    reject_mutation(
        "excluded case promotion", "PPU excluded metadata differs from the exact five-case exclusion list",
        lambda candidate: candidate["ppu_inventory"]["excluded_ids"].__setitem__(
            0, PPU_ACTIVE_IDS[0]),
    )
    reject_mutation(
        "continuation scheduling", "PPU metadata must remain unqualified, unscheduled, and unexecuted",
        lambda candidate: candidate["ppu_inventory"].update(scheduled=True),
    )
    reject_mutation(
        "runnable PPU rows", "PPU manifest must be explicitly registered with zero runnable ROM rows",
        lambda candidate: next(item for item in candidate["fixture_manifests"]
                               if item["path"] == PPU_MANIFEST_PATH).update(rom_rows=4),
    )
    if controls != 7:
        raise ForkError(f"PPU inventory self-test control count changed: {controls}")
    print(f"state-fork PPU inventory pass active=4 excluded=5 metadata-only "
          f"scheduled=0 executed=0 continuation=153 controls=7 fetch-controls={fetch_controls}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rev")
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--fetch-forks", action="store_true")
    parser.add_argument("--fetch-omission-controls", action="store_true")
    parser.add_argument("--self-test-fetch-omission-controls", action="store_true")
    parser.add_argument("--self-test-inventory", action="store_true")
    parser.add_argument("--matrix-shard", action="store_true")
    parser.add_argument("--matrix-summary", action="store_true")
    parser.add_argument("--test-exe", type=Path)
    parser.add_argument("--control-exe", type=Path)
    parser.add_argument("--mutant-core", type=Path)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=16)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--report-dir", type=Path)
    parser.add_argument("--check", type=Path)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--mutants", action="store_true")
    parser.add_argument("--mutant-controls", action="store_true")
    parser.add_argument("--mutant-summary", action="store_true")
    parser.add_argument("--materialize-mutant-core", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--build-dir", type=Path)
    args = parser.parse_args()
    args.repo = args.repo.resolve()
    if args.test_exe:
        args.test_exe = args.test_exe.resolve()
    if args.control_exe:
        args.control_exe = args.control_exe.resolve()
    if args.mutant_core:
        args.mutant_core = args.mutant_core.resolve()
    if args.report:
        args.report = args.report.resolve()
    if args.report_dir:
        args.report_dir = args.report_dir.resolve()
    if args.check:
        args.check = args.check.resolve()
    if args.build_dir:
        args.build_dir = args.build_dir.resolve()
    if args.output:
        args.output = args.output.resolve()
    return args


def main() -> int:
    args = parse_args()
    try:
        if args.fetch_omission_controls:
            if (not args.rev or not args.check or not args.test_exe or not args.report or
                    any((args.fetch_forks, args.self_test_inventory, args.matrix_shard,
                         args.matrix_summary, args.self_test, args.mutants,
                         args.mutant_controls, args.mutant_summary,
                         args.materialize_mutant_core, args.output, args.report_dir,
                         args.build_dir, args.control_exe, args.mutant_core))):
                raise ForkError("--fetch-omission-controls needs --rev, --check, --test-exe and --report")
            run_fetch_omission_controls(args)
        elif args.self_test_fetch_omission_controls:
            if (not args.rev or any((args.fetch_forks, args.fetch_omission_controls,
                                     args.self_test_inventory, args.matrix_shard,
                                     args.matrix_summary, args.self_test, args.mutants,
                                     args.mutant_controls, args.mutant_summary,
                                     args.materialize_mutant_core, args.output,
                                     args.report, args.report_dir, args.build_dir,
                                     args.check, args.test_exe, args.control_exe,
                                     args.mutant_core))):
                raise ForkError("--self-test-fetch-omission-controls needs only --rev and --repo")
            rev = checked_rev(args.rev, args.repo)
            spec, _ = load_spec(rev, args.repo)
            run_fetch_omission_self_tests(spec, rev)
        elif args.fetch_forks:
            if (not args.rev or any((args.self_test_inventory, args.matrix_shard,
                                     args.matrix_summary, args.mutant_controls, args.check,
                                     args.self_test, args.mutants, args.mutant_summary,
                                     args.materialize_mutant_core, args.output,
                                     args.report_dir, args.build_dir, args.control_exe,
                                     args.mutant_core))):
                raise ForkError("--fetch-forks accepts only --rev, --repo, --test-exe and --report")
            run_fetch_forks(args)
        elif args.self_test_inventory:
            if (not args.rev or any((args.matrix_shard, args.matrix_summary, args.mutant_controls,
                                     args.check, args.self_test, args.mutants, args.mutant_summary,
                                     args.materialize_mutant_core, args.output, args.report,
                                     args.report_dir, args.build_dir, args.test_exe, args.control_exe,
                                     args.mutant_core))):
                raise ForkError("--self-test-inventory accepts only --rev and --repo")
            self_test_inventory(args)
        elif args.matrix_shard:
            if not args.test_exe or not args.report or not args.rev:
                raise ForkError("--matrix-shard needs --rev, --test-exe and --report")
            run_shard(args)
        elif args.matrix_summary:
            if not args.report or not args.report_dir or not args.rev:
                raise ForkError("--matrix-summary needs --rev, --report and --report-dir")
            matrix_summary(args)
        elif args.mutant_controls:
            if not args.rev or (args.check is None and args.build_dir is None):
                raise ForkError("--mutant-controls needs --rev and --check REPORT or --build-dir")
            mutant_controls(args)
        elif args.check:
            if not args.rev:
                raise ForkError("--check needs --rev")
            check_report(args)
        elif args.materialize_mutant_core:
            materialize_mutant_core(args)
        elif args.self_test:
            raise ForkError("--self-test must accompany --check REPORT --rev SHA")
        elif args.mutants:
            if not all((args.rev, args.build_dir, args.test_exe,
                        args.control_exe, args.mutant_core, args.report)):
                raise ForkError("--mutants needs --rev, --build-dir, --test-exe, --control-exe, --mutant-core and --report")
            run_mutant_shard(args)
        elif args.mutant_summary:
            if not all((args.rev, args.report_dir, args.report)):
                raise ForkError("--mutant-summary needs --rev, --report-dir and --report")
            mutant_summary(args)
        else:
            raise ForkError("select --matrix-shard, --matrix-summary, --check, or --mutants")
    except ForkError as exc:
        print(f"verify-state-forks: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
