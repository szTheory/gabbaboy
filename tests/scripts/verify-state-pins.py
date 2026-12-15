#!/usr/bin/env python3
"""Verify compiled portable state pins against immutable source and compatibility history."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest


ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
GOLDEN_PATH = "tests/baseline/state-goldens-v1.json"
COMPATIBILITY_PATH = "tests/data/state-compatibility.json"
EVIDENCE_REF = "phase:GB-17-native-save-state-core/17-05-SUMMARY.md"
D298_BASE_REVISION = "cd722b8e9b8fccdef1e4e196f0ceef12b020abbd"
D298_DECISION_REF = "DECISIONS.md#D-298"
PHASE26_EVIDENCE_REF = "phase:GB-26-fetch-latched-dmg-pixels/26-06-SUMMARY.md"
PHASE26_PLAN_REF = "phase:GB-26-fetch-latched-dmg-pixels/26-07-PLAN.md"
PHASE26_SOURCE_REVISION = "459c953c05a64096735bc727d8fb3609cd18fa80"
PHASE26_EVIDENCE_REVISION = "2824491d470426bffee3ed2c78cdc6c9425d6711"
PHASE27_EXPECTATIONS_REF = "phase:GB-27-window-and-object-timing/27-EXPECTATIONS.md"
PHASE27_SUMMARY_REF = "phase:GB-27-window-and-object-timing/27-06-SUMMARY.md"
PHASE27_EXPECTATIONS_REVISION = "d023fcef6639a18843433260d7cee4cccdb845d1"
PHASE27_SOURCE_REVISION = "f67f3acd5ca9f3f5a89ef65e63c3269aaafb3425"
PHASE27_SUMMARY_REVISION = "b2dedf5e0f0744497408dd00a0c52ff63364cda7"
PHASE28_SOURCE_REVISION = "f7d76df20c6002eb411bae9498bc1dcaf0de855b"
PLANNING_COMPONENT = "." + "planning"
PHASES_COMPONENT = "ph" + "ases"
PHASE26_DIRECTORY = PLANNING_COMPONENT + "/" + PHASES_COMPONENT + "/GB-26-fetch-latched-dmg-pixels"
PHASE27_DIRECTORY = PLANNING_COMPONENT + "/" + PHASES_COMPONENT + "/GB-27-window-and-object-timing"
OWNER_RULES_FILE = "AGENTS" + ".md"
DECISIONS_FILE = PLANNING_COMPONENT + "/context/DECISIONS.md"
PHASE26_SOURCE_FILES = (
    "src/core/gabbaboy.c",
    "tests/test_state_fork.c",
    "tests/data/state-forks.json",
    "tests/scripts/verify-state-forks.py",
)
PHASE26_FIELDS = (
    "ppu_fetch_map_address", "ppu_fetch_map_row", "ppu_fetch_tile",
    "ppu_fetch_low_address", "ppu_fetch_low_data", "ppu_fetch_high_address",
    "ppu_fetch_high_data", "ppu_fetch_source", "ppu_fetch_source_cursor",
)
PHASE26_CUTS = (
    "startup", "map address", "low address", "low data", "high address",
    "latched window", "wrapped ring", "pending push", "drain",
)
PHASE27_FIELDS = (
    "ppu_object_fetch_stage", "ppu_object_fetch_slot", "ppu_object_fetch_row",
    "ppu_object_fetch_tile", "ppu_object_fetch_low_address", "ppu_object_fetch_low_data",
    "ppu_object_fetch_high_address", "ppu_object_fetch_high_data", "ppu_object_pending_raw",
    "ppu_object_pending_attributes", "ppu_object_pending_index", "ppu_dmg_fetch_owner",
    "ppu_dmg_object_wait", "ppu_dmg_object_progress", "ppu_window_y_triggered",
)
PHASE27_SOURCE_FILES = (
    "tests/test_state_fork.c",
    "tests/data/state-forks.json",
    "tests/scripts/verify-state-forks.py",
)
PHASE27_MUTANT_CASES = {
    "ppu_object_fetch_stage": "generated:dmg_object_low_data:dmg",
    "ppu_object_fetch_slot": "generated:dmg_object_overlap:dmg",
    "ppu_object_fetch_row": "generated:dmg_object_low_data:dmg",
    "ppu_object_fetch_tile": "generated:dmg_object_low_data:dmg",
    "ppu_object_fetch_low_address": "generated:dmg_object_low_data:dmg",
    "ppu_object_fetch_low_data": "generated:dmg_object_high_address:dmg",
    "ppu_object_fetch_high_address": "generated:dmg_object_high_data:dmg",
    "ppu_object_fetch_high_data": "generated:dmg_object_merge:dmg",
    "ppu_object_pending_raw": "generated:dmg_object_overlap:dmg",
    "ppu_object_pending_attributes": "generated:dmg_object_overlap:dmg",
    "ppu_object_pending_index": "generated:dmg_object_overlap:dmg",
    "ppu_dmg_fetch_owner": "generated:dmg_object_low_address:dmg",
    "ppu_dmg_object_wait": "generated:dmg_object_wait:dmg",
    "ppu_dmg_object_progress": "generated:dmg_object_wait:dmg",
    "ppu_window_y_triggered": "generated:dmg_window_history:dmg",
}
SOURCE_INPUTS = (
    "CMakeLists.txt",
    "src/core/gabbaboy.c",
    "include/gabbaboy/gabbaboy.h",
    "tests/test_state_codec.c",
)
FIXTURE_IDS = (
    "dmg-rom-only",
    "cgb-compat-mbc3-rtc-audio",
    "cgb-native-mbc5-hdma-audio",
)


class Rejected(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def reject(code, message):
    raise Rejected(code, message)


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def digest_bytes(value):
    return hashlib.sha256(value).hexdigest()


def digest_json(value):
    return digest_bytes(canonical_json(value))


def run_git(repo, *args, allow_missing=False):
    result = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if allow_missing and result.returncode != 0:
        return None
    if result.returncode != 0:
        reject("immutable-source", "git %s failed" % " ".join(args))
    try:
        return result.stdout.decode("utf-8")
    except UnicodeDecodeError:
        reject("immutable-source-encoding", "git output is not valid UTF-8")


def immutable_revision(repo, revision):
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        reject("immutable-revision", "revision must be a resolved lowercase 40-hex commit")
    resolved = run_git(repo, "rev-parse", "--verify", revision + "^{commit}").strip()
    if resolved != revision:
        reject("immutable-revision", "revision did not resolve to itself as a commit")
    return revision


def source_file(repo, revision, path, allow_missing=False):
    result = subprocess.run(["git", "-C", repo, "cat-file", "-e", revision + ":" + path],
                            capture_output=True)
    if result.returncode != 0:
        if allow_missing:
            return None
        reject("immutable-source", "required source file is absent from the selected commit")
    return run_git(repo, "show", revision + ":" + path)


def resolve_immutable_reference(repo, revision, reference, allow_unanchored=False):
    """Resolve logical phase references exclusively from the selected commit's tree."""
    if not isinstance(reference, str):
        reject("immutable-reference", "immutable reference must be a string")
    if "#" in reference:
        logical_path, anchor = reference.split("#", 1)
        if not anchor or not re.fullmatch(r"[A-Za-z0-9-]+", anchor):
            reject("immutable-reference", "decision reference anchor is malformed")
    elif allow_unanchored:
        logical_path, anchor = reference, None
    else:
        reject("immutable-reference", "decision reference must name an immutable file and anchor")
    if logical_path == OWNER_RULES_FILE:
        path = OWNER_RULES_FILE
    elif logical_path == "DECISIONS.md":
        path = DECISIONS_FILE
    elif logical_path.startswith("phase:"):
        suffix = logical_path[len("phase:"):]
        parts = suffix.split("/")
        if len(parts) != 2:
            reject("immutable-reference", "logical phase reference is malformed")
        if parts[0].startswith("GB-17-") and re.fullmatch(r"17-[A-Z0-9-]+\.(?:md|json)", parts[1]):
            tree = run_git(repo, "ls-tree", "-r", "--name-only", revision).splitlines()
            candidates = []
            for candidate in tree:
                candidate_parts = candidate.split("/")
                if (len(candidate_parts) >= 4 and candidate_parts[0] == PLANNING_COMPONENT and
                        candidate_parts[-2:] == parts):
                    candidates.append(candidate)
            if len(candidates) != 1:
                reject("immutable-reference", "logical phase reference is absent or ambiguous in the selected commit")
            path = candidates[0]
        elif parts[0] == "GB-26-fetch-latched-dmg-pixels" and parts[1] in (
                "26-06-SUMMARY.md", "26-07-PLAN.md"):
            path = PHASE26_DIRECTORY + "/" + parts[1]
        elif parts[0] == "GB-27-window-and-object-timing" and parts[1] in (
                "27-EXPECTATIONS.md", "27-06-SUMMARY.md"):
            path = PHASE27_DIRECTORY + "/" + parts[1]
        else:
            reject("immutable-reference", "logical phase reference is outside the supported Phase 17, Phase 26 and Phase 27 evidence namespaces")
    else:
        reject("immutable-reference", "decision reference uses an unsupported logical namespace")
    content = source_file(repo, revision, path)
    if anchor is not None:
        normalized_anchor = re.sub(r"[^a-z0-9]", "", anchor.lower())
        if not any(normalized_anchor in re.sub(r"[^a-z0-9]", "", line.lower())
                   for line in content.splitlines()):
            reject("immutable-reference", "logical decision reference anchor is absent from the selected commit")
    return path, content


def validate_pin_fixture_wiring(cmake):
    compact = re.sub(r"\s+", " ", cmake)
    requirements = (
        r"add_test\(NAME state_pin_planning\b",
        r"set_tests_properties\(state_pin_planning PROPERTIES LABELS \"planning\" FIXTURES_SETUP gbb_state_pin_evidence\)",
        r"set_tests_properties\(state_portable_pins PROPERTIES FIXTURES_REQUIRED gbb_state_pin_evidence\)",
    )
    if any(not re.search(pattern, compact) for pattern in requirements):
        reject("pin-fixture", "compiled pin test must require the build-free planning evidence fixture")


def parse_json_text(text, what):
    try:
        value = json.loads(text)
    except (TypeError, ValueError) as error:
        reject("%s-format" % what, "%s is not valid JSON: %s" % (what, error))
    if not isinstance(value, dict):
        reject("%s-format" % what, "%s must be a JSON object" % what)
    return value


def state_tokens(repo, revision):
    cmake = source_file(repo, revision, "CMakeLists.txt")
    core = source_file(repo, revision, "src/core/gabbaboy.c")
    version = re.search(r"(?m)^project\(GabbaBoy\s+VERSION\s+(\d+)\.(\d+)\.(\d+)\s+LANGUAGES\s+C\)", cmake)
    format_match = re.search(r"(?m)^#define\s+GBB_STATE_FORMAT_VERSION\s+(\d+)u?\s*$", core)
    behavior_match = re.search(r"(?m)^#define\s+GBB_STATE_BEHAVIOR_VERSION\s+(\d+)u?\s*$", core)
    if not version or bool(format_match) != bool(behavior_match):
        reject("state-token-source", "release token is absent or only one state compatibility token is declared")
    tokens = {
        "release": {"major": int(version.group(1)), "minor": int(version.group(2)),
                    "patch": int(version.group(3))},
        "format_version": int(format_match.group(1)) if format_match else None,
        "behavior_version": int(behavior_match.group(1)) if behavior_match else None,
    }
    if any(component > 65535 for component in tokens["release"].values()):
        reject("state-token-source", "release token exceeds the portable header width")
    return tokens


def validate_pin_document(document, what):
    required = {"schema", "release", "format_version", "behavior_version", "fixtures"}
    if set(document) != required or document.get("schema") != "state-goldens-v1":
        reject("%s-schema" % what, "%s has unknown or missing top-level fields" % what)
    release = document.get("release")
    if not isinstance(release, dict) or set(release) != {"major", "minor", "patch"} or \
            any(type(release[key]) is not int or release[key] < 0 or release[key] > 65535
                for key in ("major", "minor", "patch")):
        reject("%s-schema" % what, "%s release triplet is malformed" % what)
    for token in ("format_version", "behavior_version"):
        if type(document.get(token)) is not int or document[token] < 1 or document[token] > 65535:
            reject("%s-schema" % what, "%s %s must be a positive u16" % (what, token))
    fixtures = document.get("fixtures")
    if not isinstance(fixtures, list) or tuple(row.get("id") for row in fixtures
                                                if isinstance(row, dict)) != FIXTURE_IDS:
        reject("%s-schema" % what, "%s fixture ids differ from the required ordered set" % what)
    keys = {"id", "profile", "mode", "cartridge", "fixture", "state_size",
            "rom_sha256", "state_sha256"}
    for row in fixtures:
        if not isinstance(row, dict) or set(row) != keys:
            reject("%s-schema" % what, "%s fixture has unknown or missing fields" % what)
        if any(not isinstance(row[key], str) or not row[key] for key in
               ("id", "profile", "mode", "cartridge", "fixture")):
            reject("%s-schema" % what, "%s fixture labels must be non-empty strings" % what)
        if type(row["state_size"]) is not int or row["state_size"] < 64 or row["state_size"] > 524352:
            reject("%s-schema" % what, "%s state_size is outside the bounded wire format" % what)
        for key in ("rom_sha256", "state_sha256"):
            if not isinstance(row[key], str) or not re.fullmatch(r"[0-9a-f]{64}", row[key]):
                reject("%s-schema" % what, "%s %s must be 64 lowercase hex digits" % (what, key))
    return document


def document_tokens(document):
    return {"release": document["release"], "format_version": document["format_version"],
            "behavior_version": document["behavior_version"]}


def load_optional_commit_json(repo, revision, path, what):
    text = source_file(repo, revision, path, allow_missing=True)
    return None if text is None else parse_json_text(text, what)


def validate_evidence_record(repo, evidence):
    if not isinstance(evidence, dict) or set(evidence) != {"revision", "summary_path", "description"}:
        reject("disposition-evidence", "continuation evidence must identify a revision, summary and description")
    evidence_revision = immutable_revision(repo, evidence["revision"])
    if evidence["summary_path"] not in (EVIDENCE_REF, PHASE26_EVIDENCE_REF) or \
            not isinstance(evidence["description"], str) or \
            not evidence["description"].strip():
        reject("disposition-evidence", "continuation evidence must cite a supported immutable phase summary")
    return evidence_revision


def is_ancestor(repo, ancestor_revision, descendant_revision):
    return subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor",
                           ancestor_revision, descendant_revision], capture_output=True).returncode == 0


def evidence_precedes_base(repo, base_revision, evidence_revision, current_revision):
    # A whole-milestone PR is based on protected main, which only meets the milestone
    # branch at the selected revision. There the evidence cannot descend from the base;
    # it must instead be an ancestor of the same selected revision as the base. The
    # disposition still binds the base's exact golden, tokens and immutable evidence.
    if is_ancestor(repo, base_revision, evidence_revision):
        return True
    return (base_revision != evidence_revision and
            is_ancestor(repo, base_revision, current_revision) and
            is_ancestor(repo, evidence_revision, current_revision))


def verify_evidence(repo, base_revision, evidence, current_revision=None, initial=False):
    evidence_revision = validate_evidence_record(repo, evidence)
    if evidence["summary_path"] == PHASE26_EVIDENCE_REF:
        if initial or not current_revision:
            reject("disposition-evidence", "Phase 26 continuation evidence requires a selected current revision")
        current_revision = immutable_revision(repo, current_revision)
        if evidence_revision != PHASE26_EVIDENCE_REVISION:
            reject("disposition-evidence-stale", "Phase 26 evidence must use the committed Plan 26-06 handoff revision")
        ancestry_pairs = (
            (evidence_revision, current_revision,
             "Phase 26 evidence is not an ancestor of the selected current revision"),
            (PHASE26_SOURCE_REVISION, evidence_revision,
             "Plan 26-06 source is not present in its summary revision"),
        )
        if not evidence_precedes_base(repo, base_revision, evidence_revision, current_revision):
            reject("disposition-evidence-stale",
                   "Phase 26 evidence does not descend from the exact pre-change base")
        if not evidence_precedes_base(repo, base_revision, PHASE26_SOURCE_REVISION, current_revision):
            reject("disposition-evidence-stale",
                   "Plan 26-06 source does not descend from the exact pre-change base")
        for ancestor_revision, descendant_revision, message in ancestry_pairs:
            ancestor = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor",
                                       ancestor_revision, descendant_revision], capture_output=True)
            if ancestor.returncode != 0:
                reject("disposition-evidence-stale", message)
        summary_path, summary = resolve_immutable_reference(
            repo, evidence_revision, evidence["summary_path"], allow_unanchored=True)
        if summary_path != PHASE26_DIRECTORY + "/26-06-SUMMARY.md":
            reject("disposition-evidence", "Phase 26 continuation evidence resolved to the wrong summary")
        source_head = re.search(r"(?m)^plan_head_after: ([0-9a-f]{40})$", summary)
        if not source_head or source_head.group(1) != PHASE26_SOURCE_REVISION:
            reject("disposition-evidence", "Plan 26-06 summary does not identify the exact committed continuation source")
        if source_file(repo, evidence_revision, summary_path) != source_file(repo, current_revision, summary_path):
            reject("disposition-evidence-stale", "Plan 26-06 summary changed after the pinned evidence revision")
        if "status: complete" not in summary or not any(
                claim in summary for claim in ("207 descriptors", "207-field native state inventory")):
            reject("disposition-evidence", "Plan 26-06 summary lacks its complete 207-descriptor result")
        if any(field not in summary for field in PHASE26_FIELDS) or any(cut not in summary for cut in PHASE26_CUTS):
            reject("disposition-evidence", "Plan 26-06 summary lacks a required fetch field or cut")
        for coverage_id in ("focused-dmg-fetch-cuts", "focused-fetch-latch-omissions"):
            coverage = re.search(r"(?ms)^  - id: " + re.escape(coverage_id) +
                                 r"\n(.*?)(?=^  - id: |\Z)", summary)
            if not coverage or not re.search(r"(?m)^\s+status: pass$", coverage.group(1)):
                reject("disposition-evidence", "Plan 26-06 summary lacks passing cut and omission coverage")
        if ("state_fetch_omission_controls report: nine positive baselines, nine named omissions" not in summary or
                "missing/duplicate/unknown-field/false-kill/wrong-revision controls" not in summary):
            reject("disposition-evidence", "Plan 26-06 summary lacks its positive continuation and omission controls")
        for path in PHASE26_SOURCE_FILES:
            expected = source_file(repo, PHASE26_SOURCE_REVISION, path)
            if source_file(repo, evidence_revision, path) != expected:
                reject("disposition-evidence-stale", "Phase 26 core/fork/manifest source differs from its pinned historical continuation revision")
        return
    if evidence["summary_path"] != EVIDENCE_REF:
        reject("disposition-evidence", "historical continuation evidence must cite the Phase 17 snapshot-fork summary")
    evidence_base = base_revision if not initial else current_revision
    ancestor = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor",
                               evidence_revision, evidence_base], capture_output=True)
    if ancestor.returncode != 0:
        message = ("continuation evidence is not present before the immutable base" if not initial
                   else "initial continuation evidence is not present at the selected source revision")
        reject("disposition-evidence-stale", message)
    if initial:
        base_before_evidence = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor",
                                               base_revision, evidence_revision], capture_output=True)
        if base_before_evidence.returncode != 0:
            reject("disposition-evidence-stale", "initial evidence is not descended from the selected pre-state base")
    summary_path, summary = resolve_immutable_reference(repo, evidence_revision, evidence["summary_path"],
                                                        allow_unanchored=True)
    if summary_path.split("/")[-1] != "17-05-SUMMARY.md":
        reject("disposition-evidence", "continuation evidence resolved to the wrong summary file")
    required_claims = ("status: complete", "198 serialized fields", "14 in-flight categories")
    if any(claim not in summary for claim in required_claims):
        reject("disposition-evidence", "snapshot-fork summary lacks complete field/category evidence")


def verify_current_phase_evidence(repo, base_revision, current_revision, evidence):
    required = {"expectations", "fork_source_revision", "current_fork_source_revision", "summary"}
    if not isinstance(evidence, dict) or set(evidence) != required:
        reject("disposition-current-evidence", "current continuation binding has unknown or missing fields")
    expectations = evidence["expectations"]
    summary_record = evidence["summary"]
    if (not isinstance(expectations, dict) or set(expectations) != {"revision", "reference"} or
            not isinstance(summary_record, dict) or set(summary_record) != {"revision", "reference"} or
            expectations["reference"] != PHASE27_EXPECTATIONS_REF or
            summary_record["reference"] != PHASE27_SUMMARY_REF):
        reject("disposition-current-evidence", "current continuation binding must identify the exact Phase 27 expectation and summary paths")

    expectations_revision = immutable_revision(repo, expectations["revision"])
    source_revision = immutable_revision(repo, evidence["fork_source_revision"])
    current_source_revision = immutable_revision(repo, evidence["current_fork_source_revision"])
    summary_revision = immutable_revision(repo, summary_record["revision"])
    current_revision = immutable_revision(repo, current_revision)
    if (expectations_revision != PHASE27_EXPECTATIONS_REVISION or
            source_revision != PHASE27_SOURCE_REVISION or
            current_source_revision != PHASE28_SOURCE_REVISION or
            summary_revision != PHASE27_SUMMARY_REVISION):
        reject("disposition-current-evidence-stale", "current continuation evidence does not use the pinned Phase 27 records and Phase 28 fork-source revision")

    for pinned_revision, message in (
            (expectations_revision, "Phase 27 expectations do not descend from the exact pre-change base"),
            (source_revision, "Phase 27 fork source does not descend from the exact pre-change base"),
            (summary_revision, "Phase 27 summary does not descend from the exact pre-change base")):
        if not evidence_precedes_base(repo, base_revision, pinned_revision, current_revision):
            reject("disposition-current-evidence-stale", message)
    ancestry_pairs = (
        (expectations_revision, summary_revision, "Phase 27 expectations are not present by the summary revision"),
        (source_revision, summary_revision, "Phase 27 fork source is not present by the summary revision"),
        (summary_revision, current_revision, "Phase 27 summary is not an ancestor of the selected current revision"),
        (summary_revision, current_source_revision, "Phase 28 fork source does not descend from the completed Phase 27 evidence"),
        (current_source_revision, current_revision, "Phase 28 fork source is not an ancestor of the selected current revision"),
    )
    for ancestor_revision, descendant_revision, message in ancestry_pairs:
        result = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor",
                                 ancestor_revision, descendant_revision], capture_output=True)
        if result.returncode != 0:
            reject("disposition-current-evidence-stale", message)

    expectations_path, expectations_text = resolve_immutable_reference(
        repo, expectations_revision, expectations["reference"], allow_unanchored=True)
    current_expectations_path, current_expectations = resolve_immutable_reference(
        repo, current_revision, expectations["reference"], allow_unanchored=True)
    if (expectations_path != PHASE27_DIRECTORY + "/27-EXPECTATIONS.md" or
            current_expectations_path != expectations_path or expectations_text != current_expectations):
        reject("disposition-current-evidence-stale", "Phase 27 independent expectations changed after their pinned revision")
    if any(field not in expectations_text for field in PHASE27_FIELDS) or "2/2 under D-298" not in expectations_text:
        reject("disposition-current-evidence", "Phase 27 expectations lack the complete object/window state witness")

    summary_path, summary = resolve_immutable_reference(
        repo, summary_revision, summary_record["reference"], allow_unanchored=True)
    current_summary_path, current_summary = resolve_immutable_reference(
        repo, current_revision, summary_record["reference"], allow_unanchored=True)
    if (summary_path != PHASE27_DIRECTORY + "/27-06-SUMMARY.md" or
            current_summary_path != summary_path or summary != current_summary):
        reject("disposition-current-evidence-stale", "completed Phase 27 fork summary changed after its pinned revision")
    source_head = re.search(r"(?m)^plan_head_after: ([0-9a-f]{40})$", summary)
    if (not source_head or source_head.group(1) != source_revision or "status: complete" not in summary or
            "15 object/window continuation fields" not in summary or
            "omission coverage for all 15 object/window continuation fields" not in summary):
        reject("disposition-current-evidence", "Phase 27 summary lacks its exact source head or complete continuation/omission result")

    manifest_path = "tests/data/state-forks.json"
    checker_path = "tests/scripts/verify-state-forks.py"
    source_manifest = parse_json_text(source_file(repo, source_revision, manifest_path), "Phase 27 fork manifest")
    source_checker = source_file(repo, source_revision, checker_path)
    if any(source_file(repo, source_revision, path) != source_file(repo, summary_revision, path)
           for path in PHASE27_SOURCE_FILES):
        reject("disposition-current-evidence-stale", "Phase 27 fork implementation, manifest or checker changed before its completed summary")
    if any(source_file(repo, current_source_revision, path) != source_file(repo, current_revision, path)
           for path in PHASE27_SOURCE_FILES):
        reject("disposition-current-evidence-stale", "Phase 28 fork implementation, manifest or checker changed after its pinned source revision")
    mutants = source_manifest.get("field_mutants")
    if not isinstance(mutants, list):
        reject("disposition-current-evidence", "Phase 27 fork manifest has no field-mutant inventory")
    field_rows = {}
    for row in mutants:
        if isinstance(row, dict) and row.get("field") in PHASE27_FIELDS:
            field_rows.setdefault(row["field"], []).append(row)
    for field, expected_case in PHASE27_MUTANT_CASES.items():
        rows = field_rows.get(field, [])
        if len(rows) != 1 or rows[0].get("case") != expected_case:
            reject("disposition-current-evidence", "Phase 27 fork manifest has a missing, duplicate or misbound field witness")
    manifest_fields = {row.get("field") for row in mutants if isinstance(row, dict)}
    for field in PHASE27_FIELDS:
        if field not in source_checker or field not in manifest_fields:
            reject("disposition-current-evidence", "Phase 27 fork checker or manifest omits a required serialized field")


def verify_decision_references(repo, revision, references):
    for reference in references:
        evidence_revision = revision
        if reference in ("DECISIONS.md#D-113", "DECISIONS.md#D-120"):
            entry = run_git(repo, "ls-tree", revision, "--", PLANNING_COMPONENT).split()
            if entry[:2] == ["160000", "commit"]:
                # These two adopted release-policy decisions were published
                # before the planning submodule moved to the private repository.
                pin_path = "tests/data/published-planning-revision.txt"
                evidence_revision = immutable_revision(repo, source_file(repo, revision, pin_path).strip())
                ancestry = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor",
                                           evidence_revision, revision], capture_output=True)
                if ancestry.returncode != 0:
                    reject("immutable-reference", "published planning evidence must precede the release source")
        resolve_immutable_reference(repo, evidence_revision, reference)


def validate_compatibility(repo, base_revision, current_revision, base_golden,
                           current_golden, base_tokens, current_tokens, compatibility,
                           validate_planning_evidence=True):
    if not isinstance(compatibility, dict) or set(compatibility) != {"schema", "dispositions"} or \
            compatibility.get("schema") != "state-compatibility-v1" or \
            not isinstance(compatibility.get("dispositions"), list):
        reject("compatibility-schema", "compatibility data must use state-compatibility-v1 dispositions")
    old_sha = None if base_golden is None else digest_json(base_golden)
    new_sha = digest_json(current_golden)
    matches = [row for row in compatibility["dispositions"]
               if isinstance(row, dict) and row.get("base_revision") == base_revision and
               row.get("old_golden_sha256") == old_sha and row.get("new_golden_sha256") == new_sha and
               row.get("tokens_before") == base_tokens and row.get("tokens_after") == current_tokens]
    if len(matches) != 1:
        reject("compatibility-missing", "changed pins or tokens need one exact immutable-base disposition")
    row = matches[0]
    required = {"id", "kind", "accepted", "approved_by", "approval_basis", "decision_refs",
                "decision", "rationale",
                "base_revision", "old_golden_sha256", "new_golden_sha256", "tokens_before",
                "tokens_after", "affected_semantics", "evidence"}
    if row.get("base_revision") == D298_BASE_REVISION or D298_DECISION_REF in row.get("decision_refs", []):
        required.add("current_phase_evidence")
    if row.get("kind") == "pre-first-state-release-evolution":
        required |= {"base_state_release_exists"}
    else:
        required |= {"required_token"}
    approver = row.get("approved_by")
    if set(row) != required or row.get("accepted") is not True or \
            approver not in ("phase-owner", "delegated-phase-orchestrator") or not row.get("id") or \
            not isinstance(row.get("approval_basis"), str) or not row["approval_basis"].strip() or \
            (approver == "delegated-phase-orchestrator" and OWNER_RULES_FILE not in row["approval_basis"]) or \
            not isinstance(row.get("decision_refs"), list) or not row["decision_refs"] or \
            any(not isinstance(item, str) or not item.strip() for item in row["decision_refs"]) or \
            not isinstance(row.get("decision"), str) or not row["decision"].strip() or \
            not isinstance(row.get("rationale"), str) or not row["rationale"].strip() or \
            not isinstance(row.get("affected_semantics"), list) or not row["affected_semantics"]:
        reject("compatibility-disposition", "disposition is incomplete or has no explicit phase-owner acceptance")
    validate_evidence_record(repo, row["evidence"])
    if validate_planning_evidence:
        verify_evidence(repo, base_revision, row["evidence"], current_revision=current_revision,
                        initial=row["kind"] == "pre-first-state-release-evolution")
        verify_decision_references(repo, current_revision, row["decision_refs"])

    if row["kind"] == "pre-first-state-release-evolution":
        no_prior_tokens = base_tokens["format_version"] is None and base_tokens["behavior_version"] is None
        unchanged_existing_tokens = (base_tokens["format_version"] is not None and
                                     base_tokens["behavior_version"] is not None and
                                     base_tokens == current_tokens)
        if row["base_state_release_exists"] is not False or old_sha is not None or \
                not (no_prior_tokens or unchanged_existing_tokens) or \
                base_tokens["release"] != current_tokens["release"]:
            reject("compatibility-pre-release", "initial state baseline needs no prior pins and either absent or unchanged state tokens")
        if current_tokens["release"] != {"major": 0, "minor": 2, "patch": 1}:
            reject("compatibility-pre-release", "pre-first-release evolution cannot relabel the 0.2.1 pins")
    elif row["kind"] in ("format-change", "behavior-change", "release-change"):
        required_token = {"format-change": "format_version", "behavior-change": "behavior_version",
                          "release-change": "release"}[row["kind"]]
        if row.get("required_token") != required_token or base_tokens[required_token] == current_tokens[required_token]:
            reject("required-token-unchanged", "the disposition's required compatibility token did not change")
    else:
        reject("compatibility-disposition", "unknown compatibility disposition kind")

    base_release = base_tokens["release"]
    current_release = current_tokens["release"]
    d298_transition = (
        base_revision == D298_BASE_REVISION or
        (base_release == {"major": 0, "minor": 4, "patch": 0} and
         base_tokens["format_version"] == 1 and base_tokens["behavior_version"] == 1 and
         current_release == base_release and current_tokens["format_version"] == 2 and
         current_tokens["behavior_version"] == 2) or
        D298_DECISION_REF in row["decision_refs"]
    )
    if d298_transition:
        base_rows = [candidate for candidate in compatibility["dispositions"]
                     if isinstance(candidate, dict) and candidate.get("base_revision") == base_revision]
        if len(base_rows) != 1 or base_rows[0] is not row:
            reject("compatibility-duplicate", "D-298 permits exactly one disposition for its exact base")
        expected_before = {"release": {"major": 0, "minor": 4, "patch": 0},
                           "format_version": 1, "behavior_version": 1}
        expected_after = {"release": {"major": 0, "minor": 4, "patch": 0},
                          "format_version": 2, "behavior_version": 2}
        if row["kind"] != "format-change" or row.get("required_token") != "format_version" or \
                row["tokens_before"] != expected_before or row["tokens_after"] != expected_after:
            reject("compatibility-token-pair", "D-298 requires one 1/1 to 2/2 state-format disposition")
        expected_refs = {
            D298_DECISION_REF,
            PHASE26_PLAN_REF + "#Task-1",
            PHASE26_EVIDENCE_REF + "#focused-fetch-latch-omissions",
        }
        if set(row["decision_refs"]) != expected_refs or row["evidence"]["summary_path"] != PHASE26_EVIDENCE_REF:
            reject("compatibility-evidence", "D-298 disposition must bind its decision, exact plan and completed Phase 26 continuation evidence")
        if validate_planning_evidence:
            verify_current_phase_evidence(repo, base_revision, current_revision,
                                          row["current_phase_evidence"])


def run_emitter(executable):
    if not isinstance(executable, str) or not os.path.isfile(executable):
        reject("compiled-emitter", "--check must name the built test_state_codec executable")
    try:
        result = subprocess.run([executable, "state_portable_pins"], capture_output=True,
                                text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        reject("compiled-emitter", "compiled state-pin emitter could not complete")
    if result.returncode != 0 or result.stderr:
        reject("compiled-emitter", "compiled state-pin emitter returned an error")
    actual = parse_json_text(result.stdout, "compiled-emission")
    required = {"schema", "release", "format_version", "behavior_version", "fixtures"}
    if set(actual) != required or actual.get("schema") != "state-pin-emission-v1":
        reject("compiled-emission", "compiled state-pin output has unknown or missing fields")
    return actual


def verify_snapshot(repo, source_revision, base_revision, actual,
                    validate_planning_evidence=True):
    source_revision = immutable_revision(repo, source_revision)
    base_revision = immutable_revision(repo, base_revision)
    ancestry = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor",
                               base_revision, source_revision], capture_output=True)
    if ancestry.returncode != 0:
        reject("immutable-base", "base revision is not an ancestor of the selected source commit")
    current_golden_text = source_file(repo, source_revision, GOLDEN_PATH)
    validate_pin_fixture_wiring(source_file(repo, source_revision, "tests/CMakeLists.txt"))
    current_golden = validate_pin_document(parse_json_text(current_golden_text, "state-goldens"), "current pins")
    current_tokens = state_tokens(repo, source_revision)
    if document_tokens(current_golden) != current_tokens:
        reject("release-token-mismatch", "golden release/format/behavior tokens differ from immutable source")
    if actual != dict(current_golden, schema="state-pin-emission-v1"):
        reject("pin-mismatch", "compiled canonical state bytes differ from the immutable fixture pins")

    base_golden_text = source_file(repo, base_revision, GOLDEN_PATH, allow_missing=True)
    base_golden = None
    if base_golden_text is not None:
        base_golden = validate_pin_document(parse_json_text(base_golden_text, "base state-goldens"), "base pins")
    base_tokens = state_tokens(repo, base_revision)
    if base_golden is not None and document_tokens(base_golden) != base_tokens:
        reject("base-token-mismatch", "immutable base pins differ from its declared release/format/behavior tokens")
    changed = base_golden != current_golden or base_tokens != current_tokens
    if not changed:
        return {"source_revision": source_revision, "base_revision": base_revision,
                "golden_sha256": digest_json(current_golden), "base_golden_sha256": digest_json(base_golden)
                if base_golden is not None else None}

    compatibility = load_optional_commit_json(repo, source_revision, COMPATIBILITY_PATH,
                                              "state-compatibility")
    if compatibility is None:
        reject("compatibility-missing", "changed pins or tokens need committed state-compatibility.json")
    validate_compatibility(repo, base_revision, source_revision, base_golden,
                           current_golden, base_tokens, current_tokens, compatibility,
                           validate_planning_evidence=validate_planning_evidence)
    return {"source_revision": source_revision, "base_revision": base_revision,
            "golden_sha256": digest_json(current_golden), "base_golden_sha256": digest_json(base_golden)
            if base_golden is not None else None}


def planning_check(repo, source_revision, base_revision):
    source_revision = immutable_revision(repo, source_revision)
    base_revision = immutable_revision(repo, base_revision)
    validate_pin_fixture_wiring(source_file(repo, source_revision, "tests/CMakeLists.txt"))
    ancestry = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor",
                               base_revision, source_revision], capture_output=True)
    if ancestry.returncode != 0:
        reject("immutable-base", "base revision is not an ancestor of the selected source commit")
    current_text = source_file(repo, source_revision, GOLDEN_PATH)
    current = validate_pin_document(parse_json_text(current_text, "state-goldens"), "current pins")
    current_tokens = state_tokens(repo, source_revision)
    if document_tokens(current) != current_tokens:
        reject("release-token-mismatch", "golden release/format/behavior tokens differ from immutable source")
    base_text = source_file(repo, base_revision, GOLDEN_PATH, allow_missing=True)
    base = None if base_text is None else validate_pin_document(
        parse_json_text(base_text, "base state-goldens"), "base pins")
    base_tokens = state_tokens(repo, base_revision)
    if base is not None and document_tokens(base) != base_tokens:
        reject("base-token-mismatch", "immutable base pins differ from its declared compatibility tokens")
    if base == current and base_tokens == current_tokens:
        return {"source_revision": source_revision, "base_revision": base_revision,
                "evidence": "not-required-no-change"}
    compatibility = load_optional_commit_json(repo, source_revision, COMPATIBILITY_PATH,
                                              "state-compatibility")
    if compatibility is None:
        reject("compatibility-missing", "changed pins or tokens need committed state-compatibility.json")
    validate_compatibility(repo, base_revision, source_revision, base, current,
                           base_tokens, current_tokens, compatibility,
                           validate_planning_evidence=True)
    return {"source_revision": source_revision, "base_revision": base_revision,
            "evidence": "immutable-phase-references-and-summary-pass"}


def source_input_digest(repo, revision):
    inputs = {path: digest_bytes(source_file(repo, revision, path).encode("utf-8"))
              for path in SOURCE_INPUTS}
    return digest_json(inputs)


def check_command(repo, source_revision, base_revision, executable):
    actual = run_emitter(executable)
    result = verify_snapshot(repo, source_revision, base_revision, actual,
                             validate_planning_evidence=False)
    return {**result, "source_input_sha256": source_input_digest(repo, source_revision),
            "compiled_executable_sha256": digest_bytes(open(executable, "rb").read()),
            "fixture_count": len(actual["fixtures"]),
            "fixtures": [{key: row[key] for key in
                          ("id", "profile", "mode", "cartridge", "fixture", "state_size",
                           "rom_sha256", "state_sha256")} for row in actual["fixtures"]]}


def write_receipt(path, platform, result):
    if not isinstance(platform, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", platform):
        reject("receipt-platform", "receipt platform must be a short portable label")
    receipt = {
        "schema": "state-pin-receipt-v1",
        "platform": platform,
        "source_revision": result["source_revision"],
        "base_revision": result["base_revision"],
        "golden_sha256": result["golden_sha256"],
        "source_input_sha256": result["source_input_sha256"],
        "compiled_executable_sha256": result["compiled_executable_sha256"],
        "fixture_count": result["fixture_count"],
        "fixtures": result["fixtures"],
    }
    target = os.path.abspath(path)
    parent = os.path.dirname(target)
    if not os.path.isdir(parent):
        reject("receipt-output", "receipt parent directory must already exist")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=parent, prefix=".state-pin-receipt-",
                                         delete=False) as handle:
            temporary = handle.name
            json.dump(receipt, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temporary, target)
    except OSError:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)
        reject("receipt-output", "could not atomically write the state-pin receipt")


def write_git_file(repo, path, content):
    target = os.path.join(repo, path)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    # Write LF exactly; Windows text mode would otherwise translate to CRLF and
    # change the committed fixture bytes that the line-anchored checks inspect.
    with open(target, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)


def commit_fixture(repo, message):
    environment = dict(os.environ)
    environment.update({"GIT_AUTHOR_NAME": "GabbaBoy contributors",
                        "GIT_AUTHOR_EMAIL": "gabbaboy@users.noreply.github.com",
                        "GIT_COMMITTER_NAME": "GabbaBoy contributors",
                        "GIT_COMMITTER_EMAIL": "gabbaboy@users.noreply.github.com",
                        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull})
    for args in (("add", "-A"), ("commit", "-q", "-m", message)):
        result = subprocess.run(["git", "-C", repo, *args], capture_output=True,
                                text=True, env=environment)
        if result.returncode != 0:
            reject("self-test-failed", "synthetic immutable history could not be committed")
    return run_git(repo, "rev-parse", "HEAD").strip()


def fixture_pin_document():
    return {
        "schema": "state-goldens-v1",
        "release": {"major": 0, "minor": 2, "patch": 1},
        "format_version": 1,
        "behavior_version": 1,
        "fixtures": [
            {"id": "dmg-rom-only", "profile": "DMG-CPU-B", "mode": "DMG",
             "cartridge": "ROM-only", "fixture": "state-codec-synthetic-v1", "state_size": 189176,
             "rom_sha256": "a" * 64, "state_sha256": "1" * 64},
            {"id": "cgb-compat-mbc3-rtc-audio", "profile": "CGB-CPU-E",
             "mode": "CGB-DMG-compatibility", "cartridge": "MBC3-RTC-RAM",
             "fixture": "state-codec-synthetic-v1", "state_size": 197368,
             "rom_sha256": "b" * 64, "state_sha256": "2" * 64},
            {"id": "cgb-native-mbc5-hdma-audio", "profile": "CGB-CPU-E", "mode": "CGB-native",
             "cartridge": "MBC5-rumble-RAM", "fixture": "state-codec-synthetic-v1",
             "state_size": 197368, "rom_sha256": "c" * 64, "state_sha256": "3" * 64},
        ],
    }


def initial_disposition(base_revision, golden, evidence_revision, tokens_before=None,
                        tokens_after=None):
    if tokens_after is None:
        tokens_after = {"release": {"major": 0, "minor": 2, "patch": 1},
                        "format_version": 1, "behavior_version": 1}
    if tokens_before is None:
        tokens_before = tokens_after
    return {
        "id": "initial-state-pin-baseline",
        "kind": "pre-first-state-release-evolution",
        "accepted": True,
        "approved_by": "delegated-phase-orchestrator",
        "approval_basis": "Delegated orchestrator approval under " + OWNER_RULES_FILE +
                          " routine in-phase authorization for the initial 0.2.1 state baseline.",
        "decision_refs": [OWNER_RULES_FILE + "#Workflow-contract",
                          "phase:GB-17-native-save-state-core/17-RESEARCH.md#D-01",
                          "phase:GB-17-native-save-state-core/17-06-PLAN.md#Task-1",
                          "phase:GB-17-native-save-state-core/17-06-PLAN.md#Task-3"],
        "decision": "D-01 permits a documented initial baseline before the first state release; this creates the first pins at the existing release version.",
        "rationale": "These 0.2.1 pins establish the initial portable baseline; they do not imply compatibility among arbitrary unreleased builds or infer semantic equivalence.",
        "base_revision": base_revision,
        "old_golden_sha256": None,
        "new_golden_sha256": digest_json(golden),
        "tokens_before": tokens_before,
        "tokens_after": tokens_after,
        "affected_semantics": ["canonical serialized bytes for DMG, CGB compatibility, and native CGB fixtures"],
        "base_state_release_exists": False,
        "evidence": {"revision": evidence_revision, "summary_path": EVIDENCE_REF,
                     "description": "Independent snapshot continuation covers 153 corpus cases, 198 fields, and 14 applicable in-flight categories."},
    }


class Phase26StateTokenTests(unittest.TestCase):
    def test_format_change_requires_both_state_tokens_to_advance(self):
        with tempfile.TemporaryDirectory(prefix="state-pins-phase26-pair-") as scratch:
            repo = os.path.join(scratch, "repo")
            os.makedirs(repo)
            subprocess.run(["git", "-C", repo, "init", "-q", "-b", "main"], check=True)
            write_git_file(repo, "baseline.txt", "exact compatibility base\n")
            base_revision = commit_fixture(repo, "synthetic exact state base")
            before = fixture_pin_document()
            before["release"] = {"major": 0, "minor": 4, "patch": 0}
            after = json.loads(json.dumps(before))
            after["format_version"] = 2
            tokens_before = document_tokens(before)
            tokens_after = document_tokens(after)
            row = {
                "id": "d298-unpaired-format-change",
                "kind": "format-change",
                "accepted": True,
                "approved_by": "phase-owner",
                "approval_basis": "D-298 adopts the incompatible native-state break.",
                "decision_refs": [
                    D298_DECISION_REF,
                    PHASE26_PLAN_REF + "#Task-1",
                    PHASE26_EVIDENCE_REF + "#focused-fetch-latch-omissions",
                ],
                "decision": "Advance both state compatibility tokens together.",
                "rationale": "This fixture deliberately leaves behavior_version unchanged.",
                "base_revision": base_revision,
                "old_golden_sha256": digest_json(before),
                "new_golden_sha256": digest_json(after),
                "tokens_before": tokens_before,
                "tokens_after": tokens_after,
                "affected_semantics": ["portable state bytes"],
                "required_token": "format_version",
                "evidence": {"revision": base_revision, "summary_path": PHASE26_EVIDENCE_REF,
                             "description": "synthetic compatibility evidence"},
            }
            from unittest import mock
            with mock.patch.object(sys.modules[__name__], "D298_BASE_REVISION", base_revision):
                with self.assertRaises(Rejected):
                    validate_compatibility(
                        repo, base_revision, base_revision, before, after,
                        tokens_before, tokens_after,
                        {"schema": "state-compatibility-v1", "dispositions": [row]},
                        validate_planning_evidence=False)

    def test_exact_base_and_current_phase_evidence_controls(self):
        from unittest import mock

        with tempfile.TemporaryDirectory(prefix="state-pins-phase26-evidence-") as scratch:
            repo = os.path.join(scratch, "repo")
            os.makedirs(repo)
            subprocess.run(["git", "-C", repo, "init", "-q", "-b", "main"], check=True)
            write_git_file(repo, "pre-base.txt", "before the adopted state base\n")
            pre_base = commit_fixture(repo, "synthetic pre-base")

            base_golden = fixture_pin_document()
            base_golden["release"] = {"major": 0, "minor": 4, "patch": 0}
            write_git_file(repo, GOLDEN_PATH, json.dumps(base_golden, sort_keys=True) + "\n")
            write_git_file(repo, "src/core/gabbaboy.c",
                           "#define GBB_STATE_FORMAT_VERSION 1u\n#define GBB_STATE_BEHAVIOR_VERSION 1u\n")
            for path in PHASE26_SOURCE_FILES[1:]:
                write_git_file(repo, path, "old phase source\n")
            base_revision = commit_fixture(repo, "synthetic D-298 exact base")

            source_files = (
                "#define GBB_STATE_FORMAT_VERSION 2u\n#define GBB_STATE_BEHAVIOR_VERSION 2u\n",
                "int state_fork_source = 26;\n",
                '{"phase":"GB-26","fields":["ppu_fetch_source"]}\n',
                "def verify_fetch_source():\n    return True\n",
            )
            for path, content in zip(PHASE26_SOURCE_FILES, source_files):
                write_git_file(repo, path, content)
            source_revision = commit_fixture(repo, "synthetic Phase 26 implementation source")

            summary = (
                "---\nstatus: complete\nplan_head_after: " + source_revision + "\n---\n"
                "207 descriptors; 207-field native state inventory.\n"
                + " ".join(PHASE26_FIELDS) + "\n"
                + "Cuts: " + ", ".join(PHASE26_CUTS) + "\n"
                "coverage:\n"
                "  - id: focused-dmg-fetch-cuts\n"
                "    verification:\n"
                "      - kind: integration\n"
                "        ref: synthetic positive public continuations\n"
                "        status: pass\n"
                "  - id: focused-fetch-latch-omissions\n"
                "    verification:\n"
                "      - kind: integration\n"
                "        ref: synthetic target-only omission controls\n"
                "        status: pass\n"
                "state_fetch_omission_controls report: nine positive baselines, nine named omissions, and missing/duplicate/unknown-field/false-kill/wrong-revision controls\n"
            )
            write_git_file(repo, PHASE26_DIRECTORY + "/26-06-SUMMARY.md", summary)
            write_git_file(repo, PHASE26_DIRECTORY + "/26-07-PLAN.md",
                           "<name>Task 1: exact state compatibility</name>\n")
            write_git_file(repo, DECISIONS_FILE, "## D-298 Adopt the 2/2 state break\n")
            evidence_revision = commit_fixture(repo, "synthetic Phase 26 evidence handoff")
            expectations = "Independent expectations, fields: " + " ".join(PHASE27_FIELDS) + "\n2/2 under D-298\n"
            write_git_file(repo, PHASE27_DIRECTORY + "/27-EXPECTATIONS.md", expectations)
            expectations_revision = commit_fixture(repo, "synthetic Phase 27 expectations")
            for path, content in zip(PHASE27_SOURCE_FILES, (
                    "int phase27_fork_source = 27;\n",
                    json.dumps({"field_mutants": [
                        {"field": field, "case": case} for field, case in PHASE27_MUTANT_CASES.items()
                    ]}),
                    "FETCH_CUT_SERIALIZED_FIELDS = " + " ".join(PHASE27_FIELDS) + "\n")):
                write_git_file(repo, path, content)
            phase27_source_revision = commit_fixture(repo, "synthetic Phase 27 fork source")
            phase27_summary = (
                "---\nstatus: complete\nplan_head_after: " + phase27_source_revision + "\n---\n"
                "All 15 object/window continuation fields are covered.\n"
                "Added omission coverage for all 15 object/window continuation fields.\n"
                + " ".join(PHASE27_FIELDS) + "\n"
            )
            write_git_file(repo, PHASE27_DIRECTORY + "/27-06-SUMMARY.md", phase27_summary)
            phase27_summary_revision = commit_fixture(repo, "synthetic Phase 27 fork summary")
            for path, content in zip(PHASE27_SOURCE_FILES, (
                    "int phase28_window_restart_cut = 1;\n",
                    json.dumps({"generated_field_fixtures": [{"id": "dmg_window_restart"}],
                                "field_mutants": [
                                    {"field": field, "case": case}
                                    for field, case in PHASE27_MUTANT_CASES.items()
                                ] + [{"field": "ppu_window_y_triggered",
                                      "case": "generated:dmg_window_restart:dmg"}]}),
                    "FETCH_CUT_SERIALIZED_FIELDS = " + " ".join(PHASE27_FIELDS) + " dmg_window_restart\n")):
                write_git_file(repo, path, content)
            phase28_source_revision = commit_fixture(repo, "synthetic Phase 28 restart fork source")
            write_git_file(repo, "current-marker.txt", "current source after evidence\n")
            current_revision = commit_fixture(repo, "synthetic selected current source")

            subprocess.run(["git", "-C", repo, "checkout", "-qb", "unrelated-evidence", pre_base], check=True)
            write_git_file(repo, "unrelated.txt", "unrelated evidence branch\n")
            unrelated_revision = commit_fixture(repo, "unrelated evidence")
            subprocess.run(["git", "-C", repo, "checkout", "-q", "main"], check=True)
            subprocess.run(["git", "-C", repo, "checkout", "-qb", "future-evidence", current_revision], check=True)
            write_git_file(repo, "future.txt", "future evidence beyond selected current\n")
            future_revision = commit_fixture(repo, "future evidence")
            subprocess.run(["git", "-C", repo, "checkout", "-q", "main"], check=True)
            subprocess.run(["git", "-C", repo, "checkout", "-qb", "stale-phase27-expectations", current_revision], check=True)
            write_git_file(repo, PHASE27_DIRECTORY + "/27-EXPECTATIONS.md",
                           expectations + "rewritten after the pin\n")
            stale_expectations_revision = commit_fixture(repo, "stale Phase 27 expectations")
            subprocess.run(["git", "-C", repo, "checkout", "-q", "main"], check=True)
            subprocess.run(["git", "-C", repo, "checkout", "-qb", "stale-phase28-manifest", current_revision], check=True)
            write_git_file(repo, PHASE27_SOURCE_FILES[1], "{\"field_mutants\": []}\n")
            stale_phase28_manifest_revision = commit_fixture(repo, "stale Phase 28 fork manifest")
            subprocess.run(["git", "-C", repo, "checkout", "-q", "main"], check=True)
            subprocess.run(["git", "-C", repo, "checkout", "-qb", "stale-phase27-summary", current_revision], check=True)
            write_git_file(repo, PHASE27_DIRECTORY + "/27-06-SUMMARY.md",
                           phase27_summary + "rewritten after the pin\n")
            stale_phase27_summary_revision = commit_fixture(repo, "stale Phase 27 summary")
            subprocess.run(["git", "-C", repo, "checkout", "-q", "main"], check=True)
            subprocess.run(["git", "-C", repo, "checkout", "-qb", "stale-source", current_revision], check=True)
            write_git_file(repo, PHASE26_SOURCE_FILES[1], "changed after the pinned continuation\n")
            stale_source_revision = commit_fixture(repo, "stale Phase 26 implementation source")
            subprocess.run(["git", "-C", repo, "checkout", "-q", "main"], check=True)
            subprocess.run(["git", "-C", repo, "checkout", "-qb", "stale-summary", current_revision], check=True)
            write_git_file(repo, PHASE26_DIRECTORY + "/26-06-SUMMARY.md",
                           summary + "This summary was rewritten after the pin.\n")
            stale_summary_revision = commit_fixture(repo, "stale Phase 26 summary")
            subprocess.run(["git", "-C", repo, "checkout", "-q", "main"], check=True)

            current_golden = json.loads(json.dumps(base_golden))
            current_golden["format_version"] = 2
            current_golden["behavior_version"] = 2
            for fixture in current_golden["fixtures"]:
                fixture["state_size"] += 12
                fixture["state_sha256"] = "d" * 64
            base_tokens = document_tokens(base_golden)
            current_tokens = document_tokens(current_golden)
            expected_refs = [
                D298_DECISION_REF,
                PHASE26_PLAN_REF + "#Task-1",
                PHASE26_EVIDENCE_REF + "#focused-fetch-latch-omissions",
            ]
            row = {
                "id": "d298-fetch-latches-format-break",
                "kind": "format-change",
                "accepted": True,
                "approved_by": "phase-owner",
                "approval_basis": "The owner adopted D-298 before Phase 26 implementation.",
                "decision_refs": expected_refs,
                "decision": "D-298 advances both state tokens to reject prior-version native states.",
                "rationale": "The new fetched PPU state has no safe 1/1 migration; battery saves remain unchanged.",
                "base_revision": base_revision,
                "old_golden_sha256": digest_json(base_golden),
                "new_golden_sha256": digest_json(current_golden),
                "tokens_before": base_tokens,
                "tokens_after": current_tokens,
                "affected_semantics": ["fetched PPU bytes in canonical native states"],
                "required_token": "format_version",
                "evidence": {"revision": evidence_revision, "summary_path": PHASE26_EVIDENCE_REF,
                             "description": "Plan 26-06 records nine public continuations and omission controls."},
                "current_phase_evidence": {
                    "expectations": {"revision": expectations_revision,
                                     "reference": PHASE27_EXPECTATIONS_REF},
                    "fork_source_revision": phase27_source_revision,
                    "current_fork_source_revision": phase28_source_revision,
                    "summary": {"revision": phase27_summary_revision,
                                "reference": PHASE27_SUMMARY_REF},
                },
            }
            compatibility = {"schema": "state-compatibility-v1", "dispositions": [row]}
            module = sys.modules[__name__]

            def validate(candidate=compatibility, base=base_revision, current=current_revision,
                         source=source_revision, evidence=evidence_revision):
                with mock.patch.object(module, "D298_BASE_REVISION", base_revision), \
                        mock.patch.object(module, "PHASE26_SOURCE_REVISION", source), \
                        mock.patch.object(module, "PHASE26_EVIDENCE_REVISION", evidence), \
                        mock.patch.object(module, "PHASE27_EXPECTATIONS_REVISION", expectations_revision), \
                        mock.patch.object(module, "PHASE27_SOURCE_REVISION", phase27_source_revision), \
                        mock.patch.object(module, "PHASE27_SUMMARY_REVISION", phase27_summary_revision), \
                        mock.patch.object(module, "PHASE28_SOURCE_REVISION", phase28_source_revision):
                    return validate_compatibility(
                        repo, base, current, base_golden, current_golden,
                        base_tokens, current_tokens, candidate)

            accepted = validate()
            self.assertEqual(accepted, None)

            def rejected(label, expected_code, action):
                with self.subTest(control=label):
                    with self.assertRaises(Rejected) as result:
                        action()
                    self.assertEqual(result.exception.code, expected_code)

            missing = {"schema": "state-compatibility-v1", "dispositions": []}
            rejected("missing disposition", "compatibility-missing", lambda: validate(missing))
            duplicate = {"schema": "state-compatibility-v1", "dispositions": [row, json.loads(json.dumps(row))]}
            rejected("duplicate disposition", "compatibility-missing", lambda: validate(duplicate))
            bad_digest = json.loads(json.dumps(compatibility))
            bad_digest["dispositions"][0]["new_golden_sha256"] = "0" * 64
            rejected("wrong digest", "compatibility-missing", lambda: validate(bad_digest))
            bad_base = json.loads(json.dumps(compatibility))
            bad_base["dispositions"][0]["base_revision"] = pre_base
            rejected("wrong exact base", "compatibility-missing", lambda: validate(bad_base))

            duplicate_base = json.loads(json.dumps(compatibility))
            extra = json.loads(json.dumps(row))
            extra["new_golden_sha256"] = "0" * 64
            duplicate_base["dispositions"].append(extra)
            rejected("overlapping exact-base disposition", "compatibility-duplicate",
                     lambda: validate(duplicate_base))

            for label, format_version, behavior_version, expected_code in (
                    ("1/2 pair", 1, 2, "required-token-unchanged"),
                    ("2/1 pair", 2, 1, "compatibility-token-pair")):
                candidate_golden = json.loads(json.dumps(base_golden))
                candidate_golden["format_version"] = format_version
                candidate_golden["behavior_version"] = behavior_version
                candidate_tokens = document_tokens(candidate_golden)
                candidate_row = json.loads(json.dumps(row))
                candidate_row["new_golden_sha256"] = digest_json(candidate_golden)
                candidate_row["tokens_after"] = candidate_tokens
                candidate = {"schema": "state-compatibility-v1", "dispositions": [candidate_row]}
                with self.subTest(control=label):
                    with self.assertRaises(Rejected) as result:
                        with mock.patch.object(module, "D298_BASE_REVISION", base_revision), \
                                mock.patch.object(module, "PHASE26_SOURCE_REVISION", source_revision), \
                                mock.patch.object(module, "PHASE26_EVIDENCE_REVISION", evidence_revision):
                            validate_compatibility(repo, base_revision, current_revision,
                                                   base_golden, candidate_golden, base_tokens,
                                                   candidate_tokens, candidate)
                    self.assertEqual(result.exception.code, expected_code)

            bad_evidence = json.loads(json.dumps(compatibility))
            bad_evidence["dispositions"][0]["evidence"]["revision"] = unrelated_revision
            rejected("unrelated evidence", "disposition-evidence-stale", lambda: validate(bad_evidence))
            bad_expectations = json.loads(json.dumps(compatibility))
            bad_expectations["dispositions"][0]["current_phase_evidence"]["expectations"]["revision"] = unrelated_revision
            rejected("wrong Phase 27 expectation source", "disposition-current-evidence-stale",
                     lambda: validate(bad_expectations))
            bad_fork_source = json.loads(json.dumps(compatibility))
            bad_fork_source["dispositions"][0]["current_phase_evidence"]["fork_source_revision"] = source_revision
            rejected("wrong Phase 27 fork source", "disposition-current-evidence-stale",
                     lambda: validate(bad_fork_source))
            bad_current_fork_source = json.loads(json.dumps(compatibility))
            bad_current_fork_source["dispositions"][0]["current_phase_evidence"]["current_fork_source_revision"] = phase27_source_revision
            rejected("wrong Phase 28 fork source", "disposition-current-evidence-stale",
                     lambda: validate(bad_current_fork_source))
            bad_summary_revision = json.loads(json.dumps(compatibility))
            bad_summary_revision["dispositions"][0]["current_phase_evidence"]["summary"]["revision"] = current_revision
            rejected("wrong Phase 27 summary revision", "disposition-current-evidence-stale",
                     lambda: validate(bad_summary_revision))
            rejected("rewritten Phase 27 expectations", "disposition-current-evidence-stale",
                     lambda: validate(current=stale_expectations_revision))
            rejected("rewritten Phase 28 manifest", "disposition-current-evidence-stale",
                     lambda: validate(current=stale_phase28_manifest_revision))
            rejected("rewritten Phase 27 summary", "disposition-current-evidence-stale",
                     lambda: validate(current=stale_phase27_summary_revision))
            future_evidence = json.loads(json.dumps(compatibility))
            future_evidence["dispositions"][0]["evidence"]["revision"] = future_revision
            rejected("future evidence", "disposition-evidence-stale",
                     lambda: validate(future_evidence, current=current_revision,
                                      evidence=future_revision))
            rejected("stale continuation source", "disposition-current-evidence-stale",
                     lambda: validate(current=stale_source_revision))
            rejected("rewritten evidence summary", "disposition-evidence-stale",
                     lambda: validate(current=stale_summary_revision))

            subprocess.run(["git", "-C", repo, "checkout", "-qb", "trunk", base_revision], check=True)
            write_git_file(repo, "trunk-marker.txt", "protected trunk with the same pre-state pins\n")
            trunk_base = commit_fixture(repo, "synthetic protected trunk base")
            subprocess.run(["git", "-C", repo, "checkout", "-q", "main"], check=True)
            merge_environment = dict(os.environ)
            merge_environment.update({"GIT_AUTHOR_NAME": "GabbaBoy contributors",
                                      "GIT_AUTHOR_EMAIL": "gabbaboy@users.noreply.github.com",
                                      "GIT_COMMITTER_NAME": "GabbaBoy contributors",
                                      "GIT_COMMITTER_EMAIL": "gabbaboy@users.noreply.github.com",
                                      "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull})
            subprocess.run(["git", "-C", repo, "merge", "--no-ff", "-q", "-m",
                            "merge protected trunk into milestone", "trunk"],
                           check=True, env=merge_environment)
            merged_current = run_git(repo, "rev-parse", "HEAD").strip()
            trunk_row = json.loads(json.dumps(row))
            trunk_row["base_revision"] = trunk_base
            trunk_compatibility = {"schema": "state-compatibility-v1", "dispositions": [trunk_row]}
            with mock.patch.object(module, "D298_BASE_REVISION", base_revision), \
                    mock.patch.object(module, "PHASE26_SOURCE_REVISION", source_revision), \
                    mock.patch.object(module, "PHASE26_EVIDENCE_REVISION", evidence_revision), \
                    mock.patch.object(module, "PHASE27_EXPECTATIONS_REVISION", expectations_revision), \
                    mock.patch.object(module, "PHASE27_SOURCE_REVISION", phase27_source_revision), \
                    mock.patch.object(module, "PHASE27_SUMMARY_REVISION", phase27_summary_revision), \
                    mock.patch.object(module, "PHASE28_SOURCE_REVISION", phase28_source_revision):
                self.assertIsNone(validate_compatibility(
                    repo, trunk_base, merged_current, base_golden, current_golden,
                    base_tokens, current_tokens, trunk_compatibility))

            with self.assertRaises(Rejected) as malformed:
                resolve_immutable_reference(
                    repo, current_revision,
                    "phase:GB-26-fetch-latched-dmg-pixels/26-02-PLAN.md#Task-1")
            self.assertEqual(malformed.exception.code, "immutable-reference")


def run_phase26_tests(stream=None):
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Phase26StateTokenTests)
    return unittest.TextTestRunner(stream=stream or sys.stdout, verbosity=2).run(suite)


def self_test():
    from unittest import mock

    controls = 0
    with tempfile.TemporaryDirectory(prefix="state-pins-selftest-") as scratch:
        repo = os.path.join(scratch, "repo")
        os.makedirs(repo)
        subprocess.run(["git", "-C", repo, "init", "-q", "-b", "main"], check=True)
        valid_wiring = """project(GabbaBoy VERSION 0.2.1 LANGUAGES C)
add_test(NAME state_pin_planning COMMAND verifier --planning-check)
set_tests_properties(state_pin_planning PROPERTIES LABELS "planning" FIXTURES_SETUP gbb_state_pin_evidence)
set_tests_properties(state_portable_pins PROPERTIES FIXTURES_REQUIRED gbb_state_pin_evidence)
"""
        validate_pin_fixture_wiring(valid_wiring)
        controls = 1
        for label, broken in (
            ("omitted immutable-evidence fixture", valid_wiring.replace(
                "FIXTURES_REQUIRED gbb_state_pin_evidence", "FIXTURES_REQUIRED missing_fixture")),
            ("incorrect immutable-evidence fixture", valid_wiring.replace(
                "FIXTURES_SETUP gbb_state_pin_evidence", "FIXTURES_SETUP missing_fixture")),
            ("unlabelled planning evidence test", valid_wiring.replace('LABELS "planning" ', "")),
        ):
            try:
                validate_pin_fixture_wiring(broken)
            except Rejected as error:
                if error.code != "pin-fixture":
                    reject("self-test-failed", "%s produced the wrong rejection" % label)
            else:
                reject("self-test-failed", "%s was accepted" % label)
            controls += 1
        write_git_file(repo, "CMakeLists.txt", valid_wiring)
        write_git_file(repo, os.path.join("tests", "CMakeLists.txt"), valid_wiring)
        write_git_file(repo, OWNER_RULES_FILE, "# Workflow contract\n")
        write_git_file(repo, DECISIONS_FILE,
                       "| D-113 | State compatibility contract |\n"
                       "| D-120 | Release version contract |\n"
                       "| D-UTF8 | Immutable “quoted” decision text |\n")
        write_git_file(repo, "src/core/gabbaboy.c", "/* no state support declared at this base */\n")
        base_revision = commit_fixture(repo, "synthetic pre-state base")
        decision_text = run_git(repo, "show", base_revision + ":" + DECISIONS_FILE)
        if "Immutable “quoted” decision text" not in decision_text:
            reject("self-test-failed", "immutable Git text did not preserve its UTF-8 characters")
        controls += 1

        real_subprocess_run = subprocess.run

        def cp1252_default(*args, **kwargs):
            if kwargs.get("text") and "encoding" not in kwargs:
                kwargs["encoding"] = "cp1252"
            return real_subprocess_run(*args, **kwargs)

        with mock.patch.object(subprocess, "run", side_effect=cp1252_default):
            try:
                windows_decision_text = run_git(repo, "show", base_revision + ":" + DECISIONS_FILE)
            except (UnicodeDecodeError, Rejected):
                reject("self-test-failed", "run_git failed under a simulated Windows cp1252 default")
            if windows_decision_text != decision_text:
                reject("self-test-failed", "run_git changed immutable UTF-8 text under cp1252 simulation")
        controls += 1

        with mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
                ["git"], 0, stdout=b"\x9d", stderr=b"")):
            try:
                run_git(repo, "show", "malformed-utf8-fixture")
            except Rejected as error:
                if error.code != "immutable-source-encoding":
                    reject("self-test-failed", "malformed UTF-8 produced the wrong rejection")
            else:
                reject("self-test-failed", "malformed UTF-8 was accepted or replacement-decoded")
        controls += 1

        missing = run_git(repo, "show", base_revision + ":missing-file", allow_missing=True)
        if missing is not None:
            reject("self-test-failed", "allow_missing Git lookup did not remain absent")
        controls += 1

        resolve_immutable_reference(repo, base_revision, "DECISIONS.md#D-113")
        controls += 1
        try:
            resolve_immutable_reference(repo, base_revision, "DECISIONS.md#D-999")
        except Rejected as error:
            if error.code != "immutable-reference":
                reject("self-test-failed", "missing decision anchor produced the wrong rejection")
        else:
            reject("self-test-failed", "missing decision anchor was accepted")
        controls += 1
        write_git_file(repo, "src/core/gabbaboy.c",
                       "#define GBB_STATE_FORMAT_VERSION 1u\n#define GBB_STATE_BEHAVIOR_VERSION 1u\n")
        summary = "---\nstatus: complete\n---\nSnapshot forks cover 198 serialized fields and 14 in-flight categories.\n"
        phase_summary_path = os.path.join(PLANNING_COMPONENT, PHASES_COMPONENT,
                                          "GB-17-native-save-state-core", "17-05-SUMMARY.md")
        phase_research_path = os.path.join(PLANNING_COMPONENT, PHASES_COMPONENT,
                                           "GB-17-native-save-state-core", "17-RESEARCH.md")
        phase_plan_path = os.path.join(PLANNING_COMPONENT, PHASES_COMPONENT,
                                       "GB-17-native-save-state-core", "17-06-PLAN.md")
        write_git_file(repo, phase_summary_path, summary)
        write_git_file(repo, phase_research_path, "- **D-01: synthetic decision**\n")
        write_git_file(repo, phase_plan_path, "<name>Task 1: synthetic task</name>\n<name>Task 3: synthetic task</name>\n")
        state_support_base = commit_fixture(repo, "synthetic state support without pins")
        golden = fixture_pin_document()
        write_git_file(repo, GOLDEN_PATH, json.dumps(golden, indent=2, sort_keys=True) + "\n")
        no_disposition_revision = commit_fixture(repo, "pins without disposition")
        actual = dict(golden, schema="state-pin-emission-v1")

        def rejected(name, code, action):
            nonlocal controls
            try:
                action()
            except Rejected as error:
                if error.code != code:
                    reject("self-test-failed", "%s produced unexpected rejection %s" % (name, error.code))
            else:
                reject("self-test-failed", "%s unexpectedly passed" % name)
            controls += 1

        rejected("missing pre-release disposition", "compatibility-missing",
                 lambda: verify_snapshot(repo, no_disposition_revision, base_revision, actual))

        current_tokens = document_tokens(golden)
        compatibility = {"schema": "state-compatibility-v1", "dispositions": [
            initial_disposition(base_revision, golden, state_support_base,
                                {"release": {"major": 0, "minor": 2, "patch": 1},
                                 "format_version": None, "behavior_version": None}, current_tokens),
            initial_disposition(state_support_base, golden, state_support_base,
                                current_tokens, current_tokens)]}
        write_git_file(repo, COMPATIBILITY_PATH, json.dumps(compatibility, indent=2, sort_keys=True) + "\n")
        accepted_revision = commit_fixture(repo, "explicit pre-release disposition")
        verified = verify_snapshot(repo, accepted_revision, base_revision, actual)
        if verified["golden_sha256"] != digest_json(golden):
            reject("self-test-failed", "explicit pre-release disposition lost its pin digest")
        controls += 1
        verify_snapshot(repo, accepted_revision, state_support_base, actual)
        controls += 1

        bad_reference = json.loads(json.dumps(compatibility))
        bad_reference["dispositions"][0]["decision_refs"][1] = (
            "phase:GB-17-native-save-state-core/17-99-PLAN.md#Task-1")
        write_git_file(repo, COMPATIBILITY_PATH, json.dumps(bad_reference, indent=2, sort_keys=True) + "\n")
        bad_reference_revision = commit_fixture(repo, "unresolvable immutable phase reference")
        rejected("incorrect immutable phase reference", "immutable-reference",
                 lambda: verify_snapshot(repo, bad_reference_revision, base_revision, actual))

        bad_summary = "---\nstatus: complete\n---\nSnapshot continuation evidence is incomplete.\n"
        write_git_file(repo, phase_summary_path, bad_summary)
        bad_summary_revision = commit_fixture(repo, "incomplete continuation summary")
        bad_evidence = json.loads(json.dumps(compatibility))
        bad_evidence["dispositions"][0]["evidence"]["revision"] = bad_summary_revision
        write_git_file(repo, COMPATIBILITY_PATH, json.dumps(bad_evidence, indent=2, sort_keys=True) + "\n")
        bad_evidence_revision = commit_fixture(repo, "incorrect immutable continuation evidence")
        rejected("incorrect immutable summary evidence", "disposition-evidence",
                 lambda: verify_snapshot(repo, bad_evidence_revision, base_revision, actual))

        write_git_file(repo, phase_summary_path, summary)
        write_git_file(repo, COMPATIBILITY_PATH, json.dumps(compatibility, indent=2, sort_keys=True) + "\n")
        accepted_revision = commit_fixture(repo, "restore accepted phase evidence")

        missing_basis = json.loads(json.dumps(compatibility))
        missing_basis["dispositions"][0]["approval_basis"] = " "
        write_git_file(repo, COMPATIBILITY_PATH, json.dumps(missing_basis, indent=2, sort_keys=True) + "\n")
        missing_basis_revision = commit_fixture(repo, "delegated disposition without approval basis")
        rejected("delegated approval without basis", "compatibility-disposition",
                 lambda: verify_snapshot(repo, missing_basis_revision, base_revision, actual))

        altered_actual = json.loads(json.dumps(actual))
        altered_actual["fixtures"][0]["state_sha256"] = "0" * 64
        rejected("altered compiled pin", "pin-mismatch",
                 lambda: verify_snapshot(repo, accepted_revision, base_revision, altered_actual))

        relabelled_golden = json.loads(json.dumps(golden))
        relabelled_golden["release"]["minor"] = 3
        write_git_file(repo, GOLDEN_PATH,
                       json.dumps(relabelled_golden, indent=2, sort_keys=True) + "\n")
        relabelled_revision = commit_fixture(repo, "relabel 0.2.1 pins as 0.3.0")
        wrong_release = dict(relabelled_golden, schema="state-pin-emission-v1")
        rejected("0.3.0 relabel", "release-token-mismatch",
                 lambda: verify_snapshot(repo, relabelled_revision, base_revision, wrong_release))

        write_git_file(repo, GOLDEN_PATH, json.dumps(golden, indent=2, sort_keys=True) + "\n")
        write_git_file(repo, COMPATIBILITY_PATH,
                       json.dumps(compatibility, indent=2, sort_keys=True) + "\n")
        accepted_revision = commit_fixture(repo, "restore accepted baseline after relabel control")

        subprocess.run(["git", "-C", repo, "checkout", "-qb", "evidence-side", accepted_revision],
                       check=True)
        write_git_file(repo, "unrelated-evidence.txt", "separate evidence branch\n")
        unrelated_evidence = commit_fixture(repo, "unrelated evidence branch")
        subprocess.run(["git", "-C", repo, "checkout", "-q", "main"], check=True)
        stale_compatibility = json.loads(json.dumps(compatibility))
        stale_compatibility["dispositions"][0]["evidence"]["revision"] = unrelated_evidence
        write_git_file(repo, COMPATIBILITY_PATH,
                       json.dumps(stale_compatibility, indent=2, sort_keys=True) + "\n")
        stale_revision = commit_fixture(repo, "stale evidence disposition")
        rejected("stale continuation evidence", "disposition-evidence-stale",
                 lambda: verify_snapshot(repo, stale_revision, base_revision, actual))

        # A subsequent changed golden cannot be accepted under the same tokens once a baseline exists.
        write_git_file(repo, COMPATIBILITY_PATH, json.dumps(compatibility, indent=2, sort_keys=True) + "\n")
        accepted_revision = commit_fixture(repo, "restore accepted disposition")
        base_golden = golden
        changed_golden = json.loads(json.dumps(golden))
        changed_golden["fixtures"][0]["state_sha256"] = "4" * 64
        write_git_file(repo, GOLDEN_PATH, json.dumps(changed_golden, indent=2, sort_keys=True) + "\n")
        changed_without_disposition = commit_fixture(repo, "changed pin without token")
        changed_actual = dict(changed_golden, schema="state-pin-emission-v1")
        rejected("changed pin without disposition", "compatibility-missing",
                 lambda: verify_snapshot(repo, changed_without_disposition, accepted_revision,
                                         changed_actual))

        same_token_row = {
            "id": "bad-same-token-change", "kind": "format-change", "accepted": True,
            "approved_by": "phase-owner", "approval_basis": "explicit synthetic owner approval",
            "decision_refs": [OWNER_RULES_FILE + "#Workflow-contract"], "decision": "format changed",
            "rationale": "test control",
            "base_revision": accepted_revision, "old_golden_sha256": digest_json(base_golden),
            "new_golden_sha256": digest_json(changed_golden),
            "tokens_before": document_tokens(base_golden), "tokens_after": document_tokens(changed_golden),
            "affected_semantics": ["test bytes"], "required_token": "format_version",
            "evidence": {"revision": accepted_revision, "summary_path": EVIDENCE_REF,
                         "description": "independent continuation evidence"},
        }
        write_git_file(repo, COMPATIBILITY_PATH,
                       json.dumps({"schema": "state-compatibility-v1", "dispositions": [same_token_row]},
                                  indent=2, sort_keys=True) + "\n")
        same_token_revision = commit_fixture(repo, "same-token disposition")
        rejected("format disposition without format bump", "required-token-unchanged",
                 lambda: verify_snapshot(repo, same_token_revision, accepted_revision, changed_actual))

        # An unrelated same-baseline control passes and remains source/pin equality based.
        write_git_file(repo, GOLDEN_PATH, json.dumps(golden, indent=2, sort_keys=True) + "\n")
        no_change_revision = commit_fixture(repo, "unchanged baseline")
        result = verify_snapshot(repo, no_change_revision, no_change_revision,
                                 dict(golden, schema="state-pin-emission-v1"))
        if result["source_revision"] != no_change_revision:
            reject("self-test-failed", "unchanged pin control used a different immutable revision")
        controls += 1

        try:
            verify_snapshot(repo, base_revision, no_change_revision, actual)
        except Rejected as error:
            if error.code != "immutable-base":
                reject("self-test-failed", "non-ancestor base control had the wrong diagnostic")
        else:
            reject("self-test-failed", "non-ancestor base revision was accepted")
        controls += 1

        try:
            immutable_revision(repo, "HEAD")
        except Rejected as error:
            if error.code != "immutable-revision":
                reject("self-test-failed", "mutable revision control had the wrong diagnostic")
        else:
            reject("self-test-failed", "mutable HEAD revision was accepted")
        controls += 1

        receipt_dir = os.path.join(scratch, "receipts")
        os.makedirs(receipt_dir)
        receipt_path = os.path.join(receipt_dir, "state-pin-receipt.json")
        receipt_result = {
            "source_revision": no_change_revision,
            "base_revision": base_revision,
            "golden_sha256": digest_json(golden),
            "source_input_sha256": "a" * 64,
            "compiled_executable_sha256": "b" * 64,
            "fixture_count": len(golden["fixtures"]),
            "fixtures": golden["fixtures"],
        }
        write_receipt(receipt_path, "linux-x64", receipt_result)
        with open(receipt_path, encoding="utf-8") as handle:
            receipt = json.load(handle)
        if set(receipt) != {"schema", "platform", "source_revision", "base_revision", "golden_sha256",
                            "source_input_sha256", "compiled_executable_sha256", "fixture_count", "fixtures"} or \
                receipt["schema"] != "state-pin-receipt-v1" or receipt["fixtures"] != golden["fixtures"]:
            reject("self-test-failed", "state-pin receipt omitted a required identity or included unexpected fields")
        controls += 1
        try:
            write_receipt(receipt_path, "../private-host-path", receipt_result)
        except Rejected as error:
            if error.code != "receipt-platform":
                reject("self-test-failed", "invalid receipt platform had the wrong diagnostic")
        else:
            reject("self-test-failed", "invalid receipt platform was accepted")
        controls += 1

    phase26_result = run_phase26_tests()
    if not phase26_result.wasSuccessful():
        reject("self-test-failed", "Phase 26 compatibility controls failed")
    controls += phase26_result.testsRun
    print("state-pin-controls pass controls=%d" % controls)


def main(argv):
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--rev")
    parser.add_argument("--base")
    parser.add_argument("--check")
    parser.add_argument("--receipt")
    parser.add_argument("--platform")
    parser.add_argument("--planning-check", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--self-test-phase26", action="store_true")
    parser.add_argument("--repo", default=ROOT)
    options = parser.parse_args(argv)
    try:
        if options.self_test_phase26:
            result = run_phase26_tests()
            return 0 if result.wasSuccessful() else 1
        if options.self_test:
            self_test()
            return 0
        if options.planning_check:
            if not options.rev or not options.base:
                reject("usage", "--planning-check requires immutable --rev and --base commits")
            result = planning_check(options.repo, options.rev, options.base)
            print("state-pin-planning pass revision=%s base=%s evidence=%s" %
                  (result["source_revision"], result["base_revision"], result["evidence"]))
            return 0
        if not options.rev or not options.base or not options.check:
            reject("usage", "--check requires --rev, --base, and the compiled test_state_codec executable")
        result = check_command(options.repo, options.rev, options.base, options.check)
        receipt_path = options.receipt or os.environ.get("GBB_STATE_PIN_RECEIPT")
        platform = options.platform or os.environ.get("GBB_STATE_PLATFORM")
        if receipt_path:
            if not platform:
                reject("receipt-platform", "a receipt requires --platform or GBB_STATE_PLATFORM")
            write_receipt(receipt_path, platform, result)
        print("state-pins pass revision=%s base=%s fixtures=%d golden_sha256=%s source_input_sha256=%s executable_sha256=%s" %
              (result["source_revision"], result["base_revision"], result["fixture_count"],
               result["golden_sha256"], result["source_input_sha256"],
               result["compiled_executable_sha256"]))
        return 0
    except Rejected as error:
        sys.stderr.write("REJECT %s: %s\n" % (error.code, error))
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
