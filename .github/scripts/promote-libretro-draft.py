#!/usr/bin/env python3
"""Verify the owner-qualified v0.7.1 draft; publication is available only with explicit --publish."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from typing import Any


REPOSITORY = "szTheory/gabbaboy"
TAG = "v0.7.1"
WORKFLOW = ".github/workflows/release-please.yml"
ARCHIVE = "gabbaboy-libretro-linux-x64.tar.gz"
INVENTORY_PREFIX = "release-pre-publish-inventory"
FINAL_JOB = "final-downloaded-byte-gate-and-publish"
REQUIRED_SUCCESS_STEPS = (
    "Verify the downloaded libretro release package",
    "Recheck final API inventory and downloaded receipts",
    "Persist the exact pre-publish asset inventory",
    "Require the successful exact-tree nightly ASan replay",
)
PUBLISH_STEP = "Publish the one qualified draft"
# Called-workflow jobs are reported as "<caller> / <job>"; both platform verdicts must come from this attempt.
PLATFORM_JOBS = (("platform-tests", "platform-result"), ("platform-preview", "preview-package-smoke"))
RECEIPT_SCHEMA_VERSION = 3
HARDWARE_FIELDS = (
    "gaming_mode",
    "gb_launch",
    "gbc_launch",
    "played_past_title_screen",
    "in_game_save",
    "save_survived_restart",
    "save_state_round_trip",
    "global_settings_preserved",
    "audio_correct",
    "sprites_render",
)
RECEIPT_FIELDS = {
    "schema_version", "kind", "tag", "source_sha", "release_id", "archive",
    "archive_sha256", *HARDWARE_FIELDS,
}
# D-373/D-374: the owner's direct release instruction supersedes the five-cart Deck spot-check, and the
# release evidence records that waiver instead of claiming a sample that was not played. A waiver binds the
# exact source, release id and archive bytes; it replaces only the hardware observation, never a deterministic gate.
WAIVER_SCHEMA_VERSION = 1
WAIVER_KIND = "steam-deck-spot-check-waiver"
WAIVER_FIELDS = {
    "schema_version", "kind", "decision_refs", "tag", "source_sha", "release_id",
    "archive", "archive_sha256", "rationale",
}
WAIVER_DECISION_REFS = {"DECISIONS.md#D-373", "DECISIONS.md#D-374"}
FULL_SHA = re.compile(r"[0-9a-f]{40}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
DECIMAL_ID = re.compile(r"[1-9][0-9]*\Z")
MAX_API_BYTES = 4 * 1024 * 1024
MAX_INVENTORY_BYTES = 256 * 1024
MAX_DECK_RECEIPT_BYTES = 32 * 1024
API_TIMEOUT = 25
DOWNLOAD_TIMEOUT = 60
VERIFY_TIMEOUT = 60

ROOT = Path(__file__).resolve().parents[2]
ASSET_VERIFIER = ROOT / ".github/scripts/verify-published-release-assets.py"


class Refusal(Exception):
    """A live release or its evidence does not satisfy the promotion contract."""


def strict_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON object key: {key}")
        result[key] = value
    return result


def parse_json(raw: str | bytes, label: str) -> Any:
    try:
        return json.loads(raw, object_pairs_hook=strict_object)
    except (json.JSONDecodeError, UnicodeDecodeError, TypeError, ValueError) as error:
        raise Refusal(f"{label} is not valid unambiguous JSON") from error


def bounded_command(argv: list[str], *, timeout: int = API_TIMEOUT,
                    allow_failure: bool = False) -> subprocess.CompletedProcess[bytes]:
    environment = os.environ.copy()
    environment.update({"GH_PROMPT_DISABLED": "1", "GH_PAGER": "cat", "NO_COLOR": "1"})
    try:
        result = subprocess.run(argv, capture_output=True, check=False, timeout=timeout, env=environment)
    except subprocess.TimeoutExpired as error:
        raise Refusal(f"command timed out after {timeout} seconds: {Path(argv[0]).name}") from error
    except OSError as error:
        raise Refusal(f"required command could not start: {Path(argv[0]).name}") from error
    if len(result.stdout) > MAX_API_BYTES or len(result.stderr) > 64 * 1024:
        raise Refusal(f"command output exceeded its bound: {Path(argv[0]).name}")
    if not allow_failure and result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()[:400]
        raise Refusal(f"{Path(argv[0]).name} command failed: {detail or 'no diagnostic output'}")
    return result


def gh_json(endpoint: str) -> Any:
    result = bounded_command(["gh", "api", endpoint])
    return parse_json(result.stdout, "GitHub API response")


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise Refusal(reason)


def positive_int(value: Any, label: str) -> int:
    if type(value) is not int or value < 1:
        raise Refusal(f"{label} must be a positive integer")
    return value


def object_rows(document: Any, key: str, label: str, *, maximum: int = 100) -> list[dict[str, Any]]:
    if not isinstance(document, dict):
        raise Refusal(f"{label} response is malformed")
    rows = document.get(key)
    total = document.get("total_count")
    if (not isinstance(rows, list) or type(total) is not int or total != len(rows)
            or len(rows) >= maximum or any(not isinstance(row, dict) for row in rows)):
        raise Refusal(f"{label} response is malformed, truncated, or exceeds the {maximum - 1}-row bound")
    return rows


def check_run_identity(run: Any, source_sha: str, main_head: str | None, run_id: int, attempt: int) -> None:
    require(isinstance(run, dict), "selected workflow run is malformed")
    require(run.get("id") == run_id, "GitHub returned a different workflow run ID")
    require(run.get("run_attempt") == attempt, "requested attempt is not the current workflow run attempt")
    path = run.get("path")
    require(isinstance(path, str) and path.split("@", 1)[0] == WORKFLOW,
            "run is not from the trusted release-please.yml workflow")
    require("@" not in path or path.endswith("@refs/heads/main"),
            "release-please workflow was not loaded from main")
    event = run.get("event")
    require(event in ("push", "workflow_dispatch"),
            "release-please run event is neither push nor workflow_dispatch")
    require(run.get("head_branch") == "main", "release-please run did not execute on main")
    if event == "push":
        require(run.get("head_sha") == source_sha, "workflow run head differs from the exact tagged source")
    else:
        # A dispatch retry reuses an existing draft, so bind it to the exact main control-plane state
        # that produced it instead of to the tagged source.
        require(main_head is not None and run.get("head_sha") == main_head,
                "workflow_dispatch run head is not the current main head")
    require(run.get("status") == "completed" and run.get("conclusion") == "success",
            "release-please workflow run did not complete successfully")
    repo = run.get("repository")
    head_repo = run.get("head_repository")
    require(isinstance(repo, dict) and repo.get("full_name") == REPOSITORY,
            "workflow run repository is not the trusted repository")
    require(isinstance(head_repo, dict) and head_repo.get("full_name") == REPOSITORY,
            "workflow run head is from a fork or unknown repository")


def check_run_list(document: Any, source_sha: str, run_head: str, event: str,
                   run_id: int, attempt: int) -> None:
    rows = object_rows(document, "workflow_runs", "release-please run list")
    for row in rows:
        require(type(row.get("id")) is int and row["id"] > 0
                and isinstance(row.get("head_sha"), str)
                and isinstance(row.get("status"), str)
                and isinstance(row.get("event"), str),
                "release-please run list contains a malformed run")
    matches = [row for row in rows if row.get("id") == run_id]
    require(len(matches) == 1, "selected run is absent or duplicated in the live release-please run list")
    listed = matches[0]
    if event == "push":
        require(listed.get("run_attempt") == attempt and listed.get("head_sha") == source_sha
                and listed.get("event") == "push" and listed.get("head_branch") == "main",
                "live run list does not bind this attempt to the exact main push")

        same_source = [row for row in rows if row.get("head_sha") == source_sha]
        require(bool(same_source), "no live release-please run is recorded for the tagged source")
        newest = max(same_source, key=lambda row: row.get("id", 0) if type(row.get("id")) is int else 0)
        require(newest.get("id") == run_id,
                "a newer release-please run exists for this source; the supplied success is stale")
    else:
        require(listed.get("run_attempt") == attempt and listed.get("head_sha") == run_head
                and listed.get("event") == "workflow_dispatch" and listed.get("head_branch") == "main",
                "live run list does not bind this attempt to the exact main workflow_dispatch retry")
        # The API cannot express "same tag/release", so require this to be the newest completed
        # dispatch run on main: a later retry would supersede the supplied success.
        completed = [row for row in rows if row.get("status") == "completed"]
        require(bool(completed), "no completed workflow_dispatch run is recorded on main")
        newest = max(completed, key=lambda row: row.get("id", 0) if type(row.get("id")) is int else 0)
        require(newest.get("id") == run_id,
                "a newer completed workflow_dispatch run exists on main; the supplied success is stale")


def check_active_runs() -> None:
    endpoint = f"repos/{REPOSITORY}/actions/workflows/release-please.yml/runs"
    for status in ("in_progress", "queued", "waiting", "requested", "pending"):
        document = gh_json(f"{endpoint}?branch=main&status={status}&per_page=100")
        rows = object_rows(document, "workflow_runs", f"active release-please {status} run list")
        if rows:
            raise Refusal("another release-please run is active and could change the qualified draft")


def check_final_job(document: Any, run_head: str, run_id: int, attempt: int) -> None:
    jobs = object_rows(document, "jobs", "attempt jobs")
    matches = [job for job in jobs if isinstance(job.get("name"), str)
               and job["name"].split(" / ")[-1] == FINAL_JOB]
    require(len(matches) == 1, "exact final qualification job is absent or duplicated")
    job = matches[0]
    require(job.get("run_id") == run_id and job.get("run_attempt") == attempt,
            "final qualification job belongs to a different run or attempt")
    require(job.get("head_sha") == run_head and job.get("head_branch") == "main",
            "final qualification job is not bound to a main source head")
    require(job.get("status") == "completed" and job.get("conclusion") == "success",
            "final downloaded-byte qualification job did not succeed")
    steps = job.get("steps")
    require(isinstance(steps, list), "final qualification job has no step evidence")
    for name in REQUIRED_SUCCESS_STEPS:
        found = [step for step in steps if isinstance(step, dict) and step.get("name") == name]
        require(len(found) == 1, f"required final-gate step is absent or duplicated: {name}")
        require(found[0].get("status") == "completed" and found[0].get("conclusion") == "success",
                f"required final-gate step did not succeed: {name}")
    publish = [step for step in steps if isinstance(step, dict) and step.get("name") == PUBLISH_STEP]
    require(len(publish) == 1, "the one publication step is absent or duplicated")
    require(publish[0].get("status") == "completed" and publish[0].get("conclusion") == "skipped",
            "the v0.7.1 publication step was not skipped")


def check_platform_jobs(document: Any, run_head: str, run_id: int, attempt: int) -> None:
    jobs = object_rows(document, "jobs", "attempt jobs")
    for caller, verdict_job in PLATFORM_JOBS:
        label = f"{caller} / {verdict_job}"
        matches = [job for job in jobs if isinstance(job.get("name"), str)
                   and job["name"].split(" / ")[-2:] == [caller, verdict_job]]
        require(len(matches) == 1, f"platform verdict job is absent or duplicated: {label}")
        job = matches[0]
        require(job.get("run_id") == run_id and job.get("run_attempt") == attempt
                and job.get("head_sha") == run_head and job.get("head_branch") == "main",
                f"platform verdict job is not bound to this source and attempt: {label}")
        require(job.get("status") == "completed" and job.get("conclusion") == "success",
                f"platform verdict job did not succeed: {label}")


def check_inventory_artifact(document: Any, run_head: str, run_id: int, attempt: int) -> str:
    artifacts = object_rows(document, "artifacts", "run artifact list")
    name = f"{INVENTORY_PREFIX}-{run_id}-{attempt}"
    matches = [artifact for artifact in artifacts if artifact.get("name") == name]
    require(len(matches) == 1, "the exact attempt inventory artifact is absent or duplicated")
    artifact = matches[0]
    positive_int(artifact.get("id"), "inventory artifact ID")
    size = artifact.get("size_in_bytes")
    require(type(size) is int and 0 < size <= MAX_INVENTORY_BYTES,
            "inventory artifact is empty or exceeds its size bound")
    require(artifact.get("expired") is False, "the exact attempt inventory artifact has expired")
    origin = artifact.get("workflow_run")
    require(isinstance(origin, dict) and origin.get("id") == run_id
            and origin.get("head_sha") == run_head and origin.get("head_branch") == "main",
            "inventory artifact was not produced by this exact run")
    origin_attempt = origin.get("run_attempt")
    require(origin_attempt is None or origin_attempt == attempt,
            "inventory artifact provenance names another run attempt")
    repository_id = origin.get("repository_id")
    head_repository_id = origin.get("head_repository_id")
    require(type(repository_id) is int and repository_id > 0 and repository_id == head_repository_id,
            "inventory artifact came from a fork or unknown repository")
    return name


def read_deck_receipt(path: Path, source_sha: str, release_id: int) -> tuple[dict[str, Any], str]:
    try:
        if path.is_symlink():
            raise Refusal("Deck acceptance receipt must be a regular file, not a symlink")
        resolved = path.resolve(strict=True)
        if resolved == ROOT or ROOT in resolved.parents:
            raise Refusal("Deck acceptance receipt must remain outside the repository")
        metadata = resolved.stat()
        if not stat.S_ISREG(metadata.st_mode) or not 0 < metadata.st_size <= MAX_DECK_RECEIPT_BYTES:
            raise Refusal("Deck acceptance receipt is empty, oversized, or not a regular file")
        if os.name == "posix" and stat.S_IMODE(metadata.st_mode) & 0o077:
            raise Refusal("Deck acceptance receipt must be owner-readable only (mode 0600)")
        raw = resolved.read_bytes()
    except OSError as error:
        raise Refusal("Deck acceptance receipt is unavailable") from error
    receipt = parse_json(raw, "Deck acceptance receipt")
    require(isinstance(receipt, dict) and set(receipt) == RECEIPT_FIELDS,
            "Deck receipt schema is unexpected; extra private data is not accepted")
    require(type(receipt.get("schema_version")) is int and receipt["schema_version"] == RECEIPT_SCHEMA_VERSION
            and receipt.get("kind") == "steam-deck-owner-acceptance",
            "Deck receipt schema version or kind is not supported")
    require(receipt.get("tag") == TAG and receipt.get("source_sha") == source_sha,
            "Deck receipt is not bound to the exact v0.7.1 source")
    require(type(receipt.get("release_id")) is int and receipt["release_id"] == release_id,
            "Deck receipt is not bound to the exact release ID")
    require(receipt.get("archive") == ARCHIVE and isinstance(receipt.get("archive_sha256"), str)
            and HEX64.fullmatch(receipt["archive_sha256"]) is not None,
            "Deck receipt does not identify the Linux libretro archive digest")
    for field in HARDWARE_FIELDS:
        require(type(receipt.get(field)) is bool and receipt[field] is True,
                f"owner acceptance is incomplete: {field} is not confirmed")
    return receipt, hashlib.sha256(raw).hexdigest()


def read_owner_waiver(path: Path, source_sha: str, release_id: int) -> tuple[dict[str, Any], str]:
    """D-373/D-374 owner waiver: records the spot-check waiver bound to the exact source, release and archive."""
    try:
        if path.is_symlink():
            raise Refusal("owner waiver must be a regular file, not a symlink")
        resolved = path.resolve(strict=True)
        if resolved == ROOT or ROOT in resolved.parents:
            raise Refusal("owner waiver must remain outside the repository")
        metadata = resolved.stat()
        if not stat.S_ISREG(metadata.st_mode) or not 0 < metadata.st_size <= MAX_DECK_RECEIPT_BYTES:
            raise Refusal("owner waiver is empty, oversized, or not a regular file")
        if os.name == "posix" and stat.S_IMODE(metadata.st_mode) & 0o077:
            raise Refusal("owner waiver must be owner-readable only (mode 0600)")
        raw = resolved.read_bytes()
    except OSError as error:
        raise Refusal("owner waiver is unavailable") from error
    waiver = parse_json(raw, "owner waiver")
    require(isinstance(waiver, dict) and set(waiver) == WAIVER_FIELDS,
            "owner waiver schema is unexpected; extra private data is not accepted")
    require(type(waiver.get("schema_version")) is int and waiver["schema_version"] == WAIVER_SCHEMA_VERSION
            and waiver.get("kind") == WAIVER_KIND,
            "owner waiver schema version or kind is not supported")
    require(isinstance(waiver.get("decision_refs"), list) and waiver["decision_refs"]
            and all(isinstance(item, str) for item in waiver["decision_refs"])
            and WAIVER_DECISION_REFS <= set(waiver["decision_refs"]),
            "owner waiver must cite the D-373 spot-check waiver and D-374 v0.7.1 decisions")
    require(isinstance(waiver.get("rationale"), str) and waiver["rationale"].strip(),
            "owner waiver has no recorded rationale")
    require(waiver.get("tag") == TAG and waiver.get("source_sha") == source_sha,
            "owner waiver is not bound to the exact v0.7.1 source")
    require(type(waiver.get("release_id")) is int and waiver["release_id"] == release_id,
            "owner waiver is not bound to the exact release ID")
    require(waiver.get("archive") == ARCHIVE and isinstance(waiver.get("archive_sha256"), str)
            and HEX64.fullmatch(waiver["archive_sha256"]) is not None,
            "owner waiver does not identify the Linux libretro archive digest")
    return waiver, hashlib.sha256(raw).hexdigest()


def load_acceptance(path: Path, source_sha: str, release_id: int,
                    waiver: bool) -> tuple[dict[str, Any], str]:
    if waiver:
        return read_owner_waiver(path, source_sha, release_id)
    return read_deck_receipt(path, source_sha, release_id)


def read_release(release_id: int) -> tuple[dict[str, Any], list[dict[str, Any]], str]:
    by_id = gh_json(f"repos/{REPOSITORY}/releases/{release_id}")
    release_list = gh_json(f"repos/{REPOSITORY}/releases?per_page=100")
    require(isinstance(by_id, dict), "GitHub release-by-ID response is malformed")
    require(isinstance(release_list, list) and len(release_list) < 100
            and all(isinstance(row, dict) and isinstance(row.get("tag_name"), str)
                    and type(row.get("id")) is int and type(row.get("draft")) is bool
                    for row in release_list),
            "bounded GitHub release list is malformed or may be truncated")
    tag_matches = [row for row in release_list if row["tag_name"] == TAG]
    require(len(tag_matches) == 1, "bounded GitHub release list does not contain exactly one v0.7.1 release")
    listed = tag_matches[0]
    require(by_id.get("id") == release_id and by_id.get("tag_name") == TAG
            and listed.get("id") == release_id and listed.get("tag_name") == TAG,
            "release-by-ID and unique bounded tag entry disagree about release identity")
    require(type(by_id.get("draft")) is bool and listed.get("draft") is by_id.get("draft"),
            "release-by-ID and unique bounded tag entry disagree about draft status")
    tag_sha_doc = gh_json(f"repos/{REPOSITORY}/commits/{TAG}")
    require(isinstance(tag_sha_doc, dict), "Git tag commit response is malformed")
    tag_sha = tag_sha_doc.get("sha")
    assets = gh_json(f"repos/{REPOSITORY}/releases/{release_id}/assets?per_page=100")
    require(isinstance(assets, list) and len(assets) < 100,
            "live release asset inventory is malformed or exceeds the closed-inventory bound")
    return by_id, assets, tag_sha


def run_asset_verifier(arguments: list[str]) -> None:
    try:
        result = subprocess.run([sys.executable, "-I", "-B", str(ASSET_VERIFIER), *arguments],
                                capture_output=True, check=False, timeout=VERIFY_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Refusal("existing published-asset verifier could not complete within its bound") from error
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()[:500]
        raise Refusal(f"existing published-asset verifier refused the inventory: {detail}")


def inventory_rows(inventory: dict[str, Any]) -> list[dict[str, Any]]:
    rows = inventory.get("assets")
    require(isinstance(rows, list) and bool(rows), "frozen pre-publish inventory has no assets")
    return [{"id": row["id"], "name": row["name"], "digest": row["digest"]} for row in rows]


def verify_pre_publish_assets(assets: list[dict[str, Any]], inventory_path: Path, source_sha: str,
                             release_id: int, run_id: int, attempt: int) -> dict[str, Any]:
    inventory = parse_json(inventory_path.read_bytes(), "pre-publish inventory artifact")
    args = [
        "--verify-pre-publish", json.dumps(assets, separators=(",", ":")), str(inventory_path),
        TAG, source_sha, str(release_id), str(run_id), str(attempt),
    ]
    run_asset_verifier(args)
    return inventory


def download_inventory(run_id: int, attempt: int, run_head: str, scratch: Path) -> Path:
    artifact_list = gh_json(f"repos/{REPOSITORY}/actions/runs/{run_id}/artifacts?per_page=100")
    name = check_inventory_artifact(artifact_list, run_head, run_id, attempt)
    target = scratch / "attempt-inventory"
    target.mkdir()
    bounded_command(["gh", "run", "download", str(run_id), "--repo", REPOSITORY,
                     "--name", name, "--dir", str(target)], timeout=DOWNLOAD_TIMEOUT)
    files = list(target.rglob("*"))
    require(len(files) == 1 and files[0].name == "pre-publish-inventory.json"
            and files[0].is_file() and not files[0].is_symlink(),
            "attempt download did not contain exactly the pre-publish inventory")
    require(files[0].stat().st_size <= MAX_INVENTORY_BYTES,
            "downloaded pre-publish inventory exceeds its size bound")
    return files[0]


def read_workflow_evidence(source_sha: str, run_id: int, attempt: int) -> str:
    run = gh_json(f"repos/{REPOSITORY}/actions/runs/{run_id}")
    require(isinstance(run, dict), "selected workflow run is malformed")
    run_head = run.get("head_sha")
    event = run.get("event")
    main_head: str | None = None
    if event == "workflow_dispatch":
        main_doc = gh_json(f"repos/{REPOSITORY}/commits/main")
        require(isinstance(main_doc, dict) and isinstance(main_doc.get("sha"), str),
                "current main head response is malformed")
        main_head = main_doc["sha"]
    check_run_identity(run, source_sha, main_head, run_id, attempt)
    if event == "push":
        runs_endpoint = (f"repos/{REPOSITORY}/actions/workflows/release-please.yml/runs"
                         f"?branch=main&head_sha={source_sha}&per_page=100")
    else:
        runs_endpoint = (f"repos/{REPOSITORY}/actions/workflows/release-please.yml/runs"
                         f"?branch=main&event=workflow_dispatch&per_page=100")
    run_list = gh_json(runs_endpoint)
    check_run_list(run_list, source_sha, run_head, event, run_id, attempt)
    check_active_runs()
    jobs = gh_json(f"repos/{REPOSITORY}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100")
    check_final_job(jobs, run_head, run_id, attempt)
    check_platform_jobs(jobs, run_head, run_id, attempt)
    return run_head


def qualify(source_sha: str, release_id: int, run_id: int, attempt: int, receipt_path: Path,
            waiver: bool = False) -> tuple[dict[str, Any], str]:
    run_head = read_workflow_evidence(source_sha, run_id, attempt)
    with tempfile.TemporaryDirectory(prefix="gabbaboy-promote-draft.") as temporary:
        inventory_path = download_inventory(run_id, attempt, run_head, Path(temporary))
        release, assets, tag_sha = read_release(release_id)
        require(release.get("draft") is True, "the exact release is already public or no longer a draft")
        require(tag_sha == source_sha, "the current v0.7.1 tag moved from the exact tagged source")
        inventory = verify_pre_publish_assets(assets, inventory_path, source_sha, release_id, run_id, attempt)
        acceptance, receipt_hash = load_acceptance(receipt_path, source_sha, release_id, waiver)
        package_assets = [asset for asset in inventory_rows(inventory) if asset["name"] == ARCHIVE]
        require(len(package_assets) == 1, "qualified inventory omits or duplicates the Deck package archive")
        require(package_assets[0]["digest"] == f"sha256:{acceptance['archive_sha256']}",
                "owner acceptance archive digest differs from the qualified release asset")
        return inventory, receipt_hash


def verify_published_readback(source_sha: str, release_id: int, run_id: int, attempt: int,
                              inventory: dict[str, Any], receipt_path: Path, expected_receipt_hash: str,
                              waiver: bool = False) -> None:
    acceptance, receipt_hash = load_acceptance(receipt_path, source_sha, release_id, waiver)
    require(receipt_hash == expected_receipt_hash,
            "private owner acceptance changed during the publication operation")
    release, assets, tag_sha = read_release(release_id)
    require(release.get("draft") is False, "release API readback does not show a published release")
    require(tag_sha == source_sha, "published tag no longer resolves to the accepted source")
    # Reuse the exact pre-publish verifier over the public readback without persisting the private owner receipt.
    with tempfile.TemporaryDirectory(prefix="gabbaboy-published-readback.") as temporary:
        scratch = Path(temporary)
        inventory_file = scratch / "pre-publish-inventory.json"
        inventory_file.write_text(json.dumps(inventory, sort_keys=True), encoding="utf-8")
        run_asset_verifier([
            "--verify-pre-publish", json.dumps(assets, separators=(",", ":")), str(inventory_file),
            TAG, source_sha, str(release_id), str(run_id), str(attempt),
        ])
        baseline = scratch / "asset-baseline.json"
        baseline.write_text(json.dumps(inventory_rows(inventory), separators=(",", ":")), encoding="utf-8")
        after_json = json.dumps(assets, separators=(",", ":"))
        run_asset_verifier([after_json, str(baseline)])
    package_assets = [asset for asset in inventory_rows(inventory) if asset["name"] == ARCHIVE]
    require(len(package_assets) == 1 and package_assets[0]["digest"] == f"sha256:{acceptance['archive_sha256']}",
            "published archive digest differs from the owner-accepted package")


def publish_once(source_sha: str, release_id: int, run_id: int, attempt: int,
                 receipt_path: Path, initial_inventory: dict[str, Any], initial_receipt_hash: str,
                 waiver: bool = False) -> str:
    # Re-read every live qualification input immediately before the one permitted release edit.
    current_inventory, current_receipt_hash = qualify(source_sha, release_id, run_id, attempt, receipt_path, waiver)
    require(current_inventory == initial_inventory,
            "release inventory changed during the explicit publication preflight")
    require(current_receipt_hash == initial_receipt_hash,
            "private owner acceptance changed during the explicit publication preflight")

    edit_result: subprocess.CompletedProcess[bytes] | None = None
    edit_issue = ""
    try:
        edit_result = bounded_command([
            "gh", "api", "--method", "PATCH", f"repos/{REPOSITORY}/releases/{release_id}",
            "-F", "draft=false",
        ], timeout=API_TIMEOUT, allow_failure=True)
        if edit_result.returncode != 0:
            edit_issue = edit_result.stderr.decode("utf-8", errors="replace").strip()[:300]
    except Refusal as error:
        # A timeout may occur after GitHub applied the transition. Read back once; never issue a second edit.
        edit_issue = str(error)

    try:
        verify_published_readback(source_sha, release_id, run_id, attempt,
                                  initial_inventory, receipt_path, initial_receipt_hash, waiver)
    except Refusal as error:
        raise Refusal(f"publication readback failed after the one edit; do not retry: {error}") from error
    if edit_issue:
        return "published and byte-verified by readback after an uncertain gh response; do not retry"
    return "published and byte-verified by live readback"


def run_cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha", help="full tagged source commit (v0.7.1 only)")
    parser.add_argument("--release-id", help="existing v0.7.1 GitHub draft release ID")
    parser.add_argument("--run-id", help="successful release-please.yml push or workflow_dispatch/main run ID")
    parser.add_argument("--attempt", help="exact successful workflow run attempt")
    parser.add_argument("--deck-receipt", type=Path,
                        help="owner acceptance JSON outside the repository with owner-only file permissions")
    parser.add_argument("--owner-waiver", type=Path,
                        help="D-373/D-374 spot-check waiver JSON outside the repository; replaces the Deck receipt")
    parser.add_argument("--publish", action="store_true", help="explicitly publish after full fresh verification")
    parser.add_argument("--self-test", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if (args.deck_receipt is None) == (args.owner_waiver is None):
        parser.error("exactly one of --deck-receipt or --owner-waiver is required")
    acceptance_path = args.deck_receipt if args.deck_receipt is not None else args.owner_waiver
    waiver = args.owner_waiver is not None
    values = (args.source_sha, args.release_id, args.run_id, args.attempt)
    if any(value is None for value in values):
        parser.error("--source-sha, --release-id, --run-id and --attempt are required")
    try:
        require(FULL_SHA.fullmatch(args.source_sha) is not None, "source SHA must be a full lowercase commit ID")
        for value, label in ((args.release_id, "release ID"), (args.run_id, "run ID"), (args.attempt, "attempt")):
            require(DECIMAL_ID.fullmatch(value) is not None and len(value) <= 20,
                    f"{label} must be positive decimal digits within the 64-bit identifier bound")
        release_id, run_id, attempt = int(args.release_id), int(args.run_id), int(args.attempt)
        inventory, receipt_hash = qualify(args.source_sha, release_id, run_id, attempt, acceptance_path, waiver)
        if not args.publish:
            print(f"PASS: {TAG} draft, source, owner acceptance, final gate, nightly step, and assets match; read-only")
            return 0
        result = publish_once(args.source_sha, release_id, run_id, attempt, acceptance_path,
                              inventory, receipt_hash, waiver)
    except Refusal as error:
        print(f"REJECT: release promotion: {error}", file=sys.stderr)
        return 1
    print(f"PASS: {TAG} {result}")
    return 0


STUB_GH = r'''#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys

state_path = Path(os.environ["GBB_PROMOTE_STUB_STATE"])
state = json.loads(state_path.read_text())
args = sys.argv[1:]

def emit(value):
    print(json.dumps(value, separators=(",", ":")))

if args[:1] == ["api"] and len(args) == 2:
    endpoint = args[1]
    if endpoint == state["run_endpoint"]:
        emit(state["run"])
    elif endpoint == state["runs_endpoint"]:
        emit(state["runs"])
    elif endpoint in state["active_endpoints"].values():
        status = next(status for status, url in state["active_endpoints"].items() if url == endpoint)
        emit(state["active"][status])
    elif endpoint == state["jobs_endpoint"]:
        emit(state["jobs"])
    elif endpoint == state["artifacts_endpoint"]:
        emit(state["artifacts"])
    elif endpoint == state["release_id_endpoint"]:
        emit(state["release"])
    elif endpoint == state["release_list_endpoint"]:
        emit(state["releases"])
    elif endpoint == state["tag_endpoint"]:
        emit({"sha": state["tag_sha"]})
    elif endpoint == state["main_endpoint"]:
        emit({"sha": state["main_head_sha"]})
    elif endpoint == state["assets_endpoint"]:
        emit(state["assets"])
    else:
        print("unexpected API endpoint", file=sys.stderr)
        sys.exit(2)
elif args[:2] == ["run", "download"]:
    expected = ["run", "download", str(state["run_id"]), "--repo", state["repository"],
                "--name", state["artifact_name"], "--dir", args[-1]]
    if args != expected:
        print("unexpected artifact download", file=sys.stderr)
        sys.exit(2)
    destination = Path(args[-1]) / "pre-publish-inventory.json"
    destination.write_bytes(Path(state["inventory_file"]).read_bytes())
elif args[:3] == ["api", "--method", "PATCH"] and len(args) == 6:
    expected = ["api", "--method", "PATCH", state["release_id_endpoint"], "-F", "draft=false"]
    if args != expected:
        print("unexpected release mutation", file=sys.stderr)
        sys.exit(2)
    state["mutations"].append(args)
    state["release"]["draft"] = False
    for release in state["releases"]:
        if release.get("tag_name") == state["tag"]:
            release["draft"] = False
    state_path.write_text(json.dumps(state))
else:
    print("unexpected gh command", file=sys.stderr)
    sys.exit(2)
'''


def self_test() -> int:
    def asset(name: str, asset_id: int, digest: str) -> dict[str, Any]:
        return {"name": name, "id": asset_id, "digest": f"sha256:{digest}"}

    source_sha = "a" * 40
    dispatch_head = "e" * 40
    archive_digest = "b" * 64
    run_id, attempt, release_id = 41001, 2, 52001
    repo = REPOSITORY
    tag = TAG
    rows = [
        asset(ARCHIVE, 71, archive_digest),
        asset(ARCHIVE + ".sha256", 72, "c" * 64),
        asset("release-receipt.json", 73, "d" * 64),
        asset("SHA256SUMS", 74, "e" * 64),
    ]
    inventory = {
        "schema_version": 1, "kind": "pre-publish-inventory", "tag": tag,
        "source_sha": source_sha, "release_id": release_id, "run_id": run_id,
        "run_attempt": attempt, "assets": rows,
    }
    run = {
        "id": run_id, "run_attempt": attempt, "path": WORKFLOW + "@refs/heads/main",
        "event": "push", "head_branch": "main", "head_sha": source_sha,
        "status": "completed", "conclusion": "success",
        "repository": {"full_name": repo}, "head_repository": {"full_name": repo},
    }
    step_rows = [{"name": name, "status": "completed", "conclusion": "success"}
                 for name in REQUIRED_SUCCESS_STEPS]
    step_rows.append({"name": PUBLISH_STEP, "status": "completed", "conclusion": "skipped"})
    job_base = {"run_id": run_id, "run_attempt": attempt, "head_sha": source_sha,
                "head_branch": "main", "status": "completed", "conclusion": "success"}
    job_rows = [{"id": 60001, **job_base, "name": FINAL_JOB, "steps": step_rows}]
    job_rows += [{"id": 60002 + index, **job_base, "name": f"release-candidate / {caller} / {verdict_job}"}
                 for index, (caller, verdict_job) in enumerate(PLATFORM_JOBS)]
    jobs = {"total_count": len(job_rows), "jobs": job_rows}
    artifact_name = f"{INVENTORY_PREFIX}-{run_id}-{attempt}"
    artifacts = {"total_count": 1, "artifacts": [{
        "id": 70001, "name": artifact_name, "size_in_bytes": 2048, "expired": False,
        "workflow_run": {"id": run_id, "run_attempt": attempt, "head_sha": source_sha,
                         "head_branch": "main", "repository_id": 9001, "head_repository_id": 9001},
    }]}
    release = {"id": release_id, "tag_name": tag, "draft": True}
    receipt = {
        "schema_version": RECEIPT_SCHEMA_VERSION, "kind": "steam-deck-owner-acceptance", "tag": tag,
        "source_sha": source_sha, "release_id": release_id, "archive": ARCHIVE,
        "archive_sha256": archive_digest,
        **{field: True for field in HARDWARE_FIELDS},
    }

    def fixture(directory: Path, *, source: str = source_sha, run_attempt: int = attempt,
                deck_digest: str = archive_digest, hardware: dict[str, Any] | None = None,
                stale_asset: bool = False, stale_run: bool = False,
                job_source: str | None = None, moved_tag: bool = False,
                already_published: bool = False, duplicate_release_tag: bool = False,
                listed_draft_mismatch: bool = False,
                platform_defect: tuple[str, str] | None = None,
                receipt_override: dict[str, Any] | None = None,
                event: str = "push", run_head: str | None = None,
                main_head: str | None = None, artifact_head: str | None = None,
                inventory_override: dict[str, Any] | None = None,
                final_job_attempt: int | None = None,
                platform_job_attempt: int | None = None,
                newer_dispatch: bool = False) -> tuple[dict[str, Any], Path, dict[str, str]]:
        directory.mkdir(parents=True, exist_ok=True)
        if run_head is None:
            run_head = source
        if main_head is None:
            main_head = run_head
        if job_source is None:
            job_source = run_head
        live_rows = json.loads(json.dumps(rows))
        if stale_asset:
            live_rows[0]["digest"] = "sha256:" + "f" * 64
        run_doc = json.loads(json.dumps(run))
        run_doc["run_attempt"] = run_attempt
        run_doc["event"] = event
        run_doc["head_sha"] = run_head
        run_list_rows = [json.loads(json.dumps(run_doc))]
        if stale_run:
            run_list_rows.append({**run_doc, "id": run_id + 1, "run_attempt": 1})
        if newer_dispatch:
            run_list_rows.append({**run_doc, "id": run_id + 1, "run_attempt": 1, "status": "completed"})
        receipt_doc = json.loads(json.dumps(receipt))
        receipt_doc["source_sha"] = source
        receipt_doc["archive_sha256"] = deck_digest
        if hardware:
            receipt_doc.update(hardware)
        if receipt_override:
            receipt_doc.update(receipt_override)
        receipt_file = directory / "private-owner-receipt.json"
        receipt_file.write_text(json.dumps(receipt_doc))
        receipt_file.chmod(0o600)
        inventory_doc = json.loads(json.dumps(inventory))
        if inventory_override:
            inventory_doc.update(inventory_override)
        inventory_file = directory / "pre-publish-inventory.json"
        inventory_file.write_text(json.dumps(inventory_doc))
        jobs_doc = json.loads(json.dumps(jobs))
        for job in jobs_doc["jobs"]:
            job["head_sha"] = job_source
        if final_job_attempt is not None:
            jobs_doc["jobs"][0]["run_attempt"] = final_job_attempt
        if platform_job_attempt is not None:
            for job in jobs_doc["jobs"][1:]:
                job["run_attempt"] = platform_job_attempt
        if platform_defect:
            verdict_job, defect = platform_defect
            target = next(job for job in jobs_doc["jobs"] if job["name"].endswith(" / " + verdict_job))
            if defect == "absent":
                jobs_doc["jobs"].remove(target)
                jobs_doc["total_count"] -= 1
            else:
                target["conclusion"] = defect
        release_doc = json.loads(json.dumps(release))
        release_doc["draft"] = not already_published
        listed_release = json.loads(json.dumps(release_doc))
        if listed_draft_mismatch:
            listed_release["draft"] = not listed_release["draft"]
        release_rows = [listed_release]
        if duplicate_release_tag:
            release_rows.append({**listed_release, "id": release_id + 1})
        artifacts_doc = json.loads(json.dumps(artifacts))
        artifacts_doc["artifacts"][0]["workflow_run"]["head_sha"] = (
            run_head if artifact_head is None else artifact_head)
        if event == "push":
            runs_endpoint = (f"repos/{repo}/actions/workflows/release-please.yml/runs"
                             f"?branch=main&head_sha={source_sha}&per_page=100")
        else:
            runs_endpoint = (f"repos/{repo}/actions/workflows/release-please.yml/runs"
                             f"?branch=main&event=workflow_dispatch&per_page=100")
        state = {
            "repository": repo, "tag": tag, "source_sha": source_sha, "run_id": run_id,
            "attempt": attempt, "release_id": release_id, "artifact_name": artifact_name,
            "inventory_file": str(inventory_file), "mutations": [],
            "run_endpoint": f"repos/{repo}/actions/runs/{run_id}",
            "runs_endpoint": runs_endpoint,
            "main_endpoint": f"repos/{repo}/commits/main",
            "main_head_sha": main_head,
            "active_endpoints": {status: f"repos/{repo}/actions/workflows/release-please.yml/runs?branch=main&status={status}&per_page=100"
                                 for status in ("in_progress", "queued", "waiting", "requested", "pending")},
            "jobs_endpoint": f"repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100",
            "artifacts_endpoint": f"repos/{repo}/actions/runs/{run_id}/artifacts?per_page=100",
            "release_id_endpoint": f"repos/{repo}/releases/{release_id}",
            "release_list_endpoint": f"repos/{repo}/releases?per_page=100",
            "tag_endpoint": f"repos/{repo}/commits/{tag}",
            "tag_sha": "f" * 40 if moved_tag else source_sha,
            "assets_endpoint": f"repos/{repo}/releases/{release_id}/assets?per_page=100",
            "run": run_doc,
            "runs": {"total_count": len(run_list_rows), "workflow_runs": run_list_rows},
            "active": {status: {"total_count": 0, "workflow_runs": []}
                       for status in ("in_progress", "queued", "waiting", "requested", "pending")},
            "jobs": jobs_doc,
            "artifacts": artifacts_doc,
            "release": release_doc, "releases": release_rows, "assets": live_rows,
        }
        state_file = directory / "stub-state.json"
        state_file.write_text(json.dumps(state))
        stub_dir = directory / "bin"
        stub_dir.mkdir()
        gh = stub_dir / "gh"
        gh.write_text(STUB_GH)
        gh.chmod(0o700)
        environment = os.environ.copy()
        environment["PATH"] = str(stub_dir) + os.pathsep + environment.get("PATH", "")
        environment["GBB_PROMOTE_STUB_STATE"] = str(state_file)
        return state, receipt_file, environment

    def invoke(directory: Path, *flags: str, **fixture_kwargs: Any) -> tuple[int, str, dict[str, Any]]:
        state, receipt_file, environment = fixture(directory, **fixture_kwargs)
        command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                   "--source-sha", source_sha, "--release-id", str(release_id),
                   "--run-id", str(run_id), "--attempt", str(attempt),
                   "--deck-receipt", str(receipt_file), *flags]
        result = subprocess.run(command, capture_output=True, check=False, timeout=30, env=environment)
        live_state = parse_json((directory / "stub-state.json").read_bytes(), "self-test stub state")
        output = (result.stdout + result.stderr).decode("utf-8", errors="replace")
        return result.returncode, output, live_state

    checks = 0
    with tempfile.TemporaryDirectory(prefix="gabbaboy-promote-self-test.") as temporary:
        root = Path(temporary)
        status, output, state = invoke(root / "positive")
        require(status == 0 and "read-only" in output and state["mutations"] == [],
                "self-test positive read-only draft check failed")
        checks += 1

        dispatch = {"event": "workflow_dispatch", "run_head": dispatch_head, "main_head": dispatch_head}
        status, output, state = invoke(root / "positive-dispatch", **dispatch)
        require(status == 0 and "read-only" in output and state["mutations"] == [],
                "self-test positive dispatch read-only draft check failed")
        checks += 1

        controls = (
            ("wrong source", {"source": "c" * 40}, "exact tagged source"),
            ("wrong run attempt", {"run_attempt": attempt + 1}, "current workflow run attempt"),
            ("wrong Deck archive digest", {"deck_digest": "f" * 64}, "owner acceptance archive digest"),
            ("missing hardware observation", {"hardware": {"gbc_launch": False}}, "gbc_launch"),
            ("changed global settings", {"hardware": {"global_settings_preserved": False}},
             "global_settings_preserved"),
            ("stale asset", {"stale_asset": True}, "live assets differ"),
            ("stale workflow success", {"stale_run": True}, "newer release-please run"),
            ("wrong final job source", {"job_source": "c" * 40}, "final qualification job is not bound"),
            ("moved tag", {"moved_tag": True}, "tag moved"),
            ("duplicate release tag", {"duplicate_release_tag": True},
             "exactly one v0.7.1 release"),
            ("release list draft mismatch", {"listed_draft_mismatch": True},
             "disagree about draft status"),
            ("already published draft", {"already_published": True}, "already public"),
            ("incorrect audio", {"hardware": {"audio_correct": False}}, "audio_correct"),
            ("incorrect sprite rendering", {"hardware": {"sprites_render": False}}, "sprites_render"),
            ("v0.6.0 receipt", {"receipt_override": {"tag": "v0.6.0"}}, "not bound to the exact v0.7.1 source"),
            ("v0.6.2 receipt", {"receipt_override": {"tag": "v0.6.2"}}, "not bound to the exact v0.7.1 source"),
            ("extra receipt field", {"receipt_override": {"unexpected": True}}, "schema is unexpected"),
            ("previous receipt schema", {"receipt_override": {"schema_version": 1}}, "schema version"),
            *((f"{verdict_job} {defect}", {"platform_defect": (verdict_job, defect)},
               "platform verdict job is absent" if defect == "absent" else "platform verdict job did not succeed")
              for _caller, verdict_job in PLATFORM_JOBS
              for defect in ("absent", "skipped", "failure")),
        )
        dispatch_controls = (
            ("dispatch head is not main head",
             {**dispatch, "run_head": "d" * 40, "main_head": dispatch_head},
             "not the current main head"),
            ("unsupported run event", {"event": "schedule", "run_head": source_sha},
             "neither push nor workflow_dispatch"),
            ("dispatch artifact origin head", {**dispatch, "artifact_head": "d" * 40},
             "not produced by this exact run"),
            ("dispatch inventory source", {**dispatch, "inventory_override": {"source_sha": "d" * 40}},
             "source_sha differs from this publication attempt"),
            ("dispatch inventory release id",
             {**dispatch, "inventory_override": {"release_id": release_id + 1}},
             "release_id differs from this publication attempt"),
            ("dispatch inventory run id", {**dispatch, "inventory_override": {"run_id": run_id + 1}},
             "run_id differs from this publication attempt"),
            ("dispatch inventory attempt",
             {**dispatch, "inventory_override": {"run_attempt": attempt + 1}},
             "run_attempt differs from this publication attempt"),
            ("dispatch final job attempt", {**dispatch, "final_job_attempt": attempt + 1},
             "final qualification job belongs to a different run or attempt"),
            ("dispatch platform job attempt", {**dispatch, "platform_job_attempt": attempt + 1},
             "platform verdict job is not bound"),
            ("dispatch release already public", {**dispatch, "already_published": True}, "already public"),
            ("dispatch moved tag", {**dispatch, "moved_tag": True}, "tag moved"),
            ("dispatch receipt digest", {**dispatch, "deck_digest": "f" * 64},
             "owner acceptance archive digest"),
            ("newer dispatch run", {**dispatch, "newer_dispatch": True},
             "newer completed workflow_dispatch run"),
        )
        for index, (label, options, expected) in enumerate(controls):
            status, output, state = invoke(root / f"negative-{index}", **options)
            require(status == 1 and expected in output and state["mutations"] == [],
                    f"self-test did not safely reject {label}: {output.strip()}")
            checks += 1
        for index, (label, options, expected) in enumerate(dispatch_controls):
            status, output, state = invoke(root / f"negative-dispatch-{index}", **options)
            require(status == 1 and expected in output and state["mutations"] == [],
                    f"self-test did not safely reject {label}: {output.strip()}")
            checks += 1

        expected_edit = ["api", "--method", "PATCH", f"repos/{repo}/releases/{release_id}",
                         "-F", "draft=false"]
        status, output, state = invoke(root / "publish", "--publish")
        require(status == 0 and "published and byte-verified" in output
                and state["mutations"] == [expected_edit] and state["release"]["draft"] is False,
                "self-test explicit publication did not perform one stub-only edit and read it back")
        checks += 1
        status, output, state = invoke(root / "publish-dispatch", "--publish", **dispatch)
        require(status == 0 and "published and byte-verified" in output
                and state["mutations"] == [expected_edit] and state["release"]["draft"] is False,
                "self-test dispatch publication did not perform one stub-only edit and read it back")
        checks += 1
        state, receipt_file, environment = fixture(root / "repeat-state")
        state["release"]["draft"] = False
        for release_row in state["releases"]:
            release_row["draft"] = False
        (root / "repeat-state" / "stub-state.json").write_text(json.dumps(state))
        command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                   "--source-sha", source_sha, "--release-id", str(release_id),
                   "--run-id", str(run_id), "--attempt", str(attempt),
                   "--deck-receipt", str(receipt_file), "--publish"]
        repeated = subprocess.run(command, capture_output=True, check=False, timeout=30, env=environment)
        repeated_state = parse_json((root / "repeat-state" / "stub-state.json").read_bytes(), "self-test repeated state")
        repeated_output = (repeated.stdout + repeated.stderr).decode("utf-8", errors="replace")
        require(repeated.returncode == 1 and "already public" in repeated_output
                and repeated_state["mutations"] == [], "self-test did not refuse a repeated publish")
        checks += 1

        def write_waiver(directory: Path, **overrides: Any) -> Path:
            document = {
                "schema_version": WAIVER_SCHEMA_VERSION, "kind": WAIVER_KIND,
                "decision_refs": sorted(WAIVER_DECISION_REFS), "tag": tag,
                "source_sha": source_sha, "release_id": release_id, "archive": ARCHIVE,
                "archive_sha256": archive_digest,
                "rationale": "D-373 supersedes the five-cart spot-check; D-374 ships the fixed release.",
            }
            document.update(overrides)
            path = directory / "private-owner-waiver.json"
            path.write_text(json.dumps(document))
            path.chmod(0o600)
            return path

        def invoke_waiver(directory: Path, *flags: str, waiver_overrides: dict[str, Any] | None = None,
                          **fixture_kwargs: Any) -> tuple[int, str, dict[str, Any]]:
            state, _receipt, environment = fixture(directory, **fixture_kwargs)
            waiver_file = write_waiver(directory, **(waiver_overrides or {}))
            command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                       "--source-sha", source_sha, "--release-id", str(release_id),
                       "--run-id", str(run_id), "--attempt", str(attempt),
                       "--owner-waiver", str(waiver_file), *flags]
            result = subprocess.run(command, capture_output=True, check=False, timeout=30, env=environment)
            live_state = parse_json((directory / "stub-state.json").read_bytes(), "self-test stub state")
            return result.returncode, (result.stdout + result.stderr).decode("utf-8", errors="replace"), live_state

        waiver_checks = 0
        status, output, state = invoke_waiver(root / "waiver-positive")
        require(status == 0 and "read-only" in output and state["mutations"] == [],
                "self-test waiver read-only draft check failed")
        waiver_checks += 1
        status, output, state = invoke_waiver(root / "waiver-publish", "--publish")
        require(status == 0 and "published and byte-verified" in output
                and state["mutations"] == [expected_edit] and state["release"]["draft"] is False,
                "self-test waiver publication did not perform one stub-only edit and read it back")
        waiver_checks += 1
        waiver_controls = (
            ("missing D-374 reference", {"decision_refs": ["DECISIONS.md#D-373"]},
             "D-373 spot-check waiver and D-374"),
            ("missing rationale", {"rationale": "  "}, "no recorded rationale"),
            ("wrong waiver source", {"source_sha": "c" * 40}, "not bound to the exact v0.7.1 source"),
            ("wrong waiver archive digest", {"archive_sha256": "f" * 64},
             "owner acceptance archive digest"),
            ("extra waiver field", {"unexpected": True}, "schema is unexpected"),
            ("wrong waiver kind", {"kind": "steam-deck-owner-acceptance"}, "kind is not supported"),
        )
        for index, (label, overrides, expected) in enumerate(waiver_controls):
            status, output, state = invoke_waiver(root / f"waiver-negative-{index}",
                                                  waiver_overrides=overrides)
            require(status == 1 and expected in output and state["mutations"] == [],
                    f"self-test did not safely reject {label}: {output.strip()}")
            waiver_checks += 1
        checks += waiver_checks

    rejected_controls = len(controls) + len(dispatch_controls) + len(waiver_controls) + 1
    print(f"PASS: promotion stub controls checks={checks} rejected_controls={rejected_controls}")
    return 0


def main() -> int:
    return run_cli()


if __name__ == "__main__":
    sys.exit(main())
