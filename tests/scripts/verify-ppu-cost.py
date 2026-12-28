#!/usr/bin/env python3
"""Validate the fixed, project-owned DMG PPU workload and its source identity."""

import argparse
import copy
import hashlib
import json
import os
import platform
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tarfile
import sys
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKLOAD = ROOT / "tests" / "data" / "ppu-cost-workload.json"
GENERATOR = ROOT / "tests" / "measure_ppu.c"
CORE = ROOT / "src" / "core" / "gabbaboy.c"
WIDTH = 160
HEIGHT = 144
PROBE_MAX_BYTES = 256 * 1024
RECEIPT_MAX_BYTES = 256 * 1024
RAW_MAX_BYTES = 64 * 1024 * 1024
PROFILE_LOG_MAX_BYTES = 1024 * 1024
QUALIFY_DEADLINE_SECONDS = 600
LEGACY_RATCHET_BASE = "947d6a9d177af6c04a5f9ea6abcc2c470ab9be57"
PLAN_SOURCE_BASE = "e77bbfbcebcab6b077ebc78326f0eb27337a6948"
SOURCE_PATHS = (
    "tests/measure_ppu.c",
    "tests/scripts/verify-ppu-cost.py",
    "tests/CMakeLists.txt",
    "tests/expected-tests.txt",
    "src/core/gabbaboy.c",
)
PROCESS_STAGES = (
    "legacy_gate", "cmake_configure", "state_release_check", "compiler_version",
    "build", "valgrind_version", "probe_validate", "cachegrind_repeat_1",
    "cachegrind_repeat_2",
)
RECEIPT_FIELDS = {
    "schema", "source_revision", "source_tree_digest", "workflow_run_id",
    "workflow_attempt", "compiler_version", "compiler_flags", "build_command",
    "executable_sha256", "generator_sha256", "rom_sha256", "workload_id",
    "boot_profile", "physical_profile", "execution_mode", "host_class",
    "valgrind_version", "requested_half_dots", "consumed_half_dots",
    "completed_frames", "frame_digests", "bg_visible_pixels",
    "window_visible_pixels", "object_visible_pixels", "lcd_enabled",
    "program_bytes", "pixel_digest", "timing_digest", "cachegrind_command",
    "profiler_logs",
    "measurement_boundary", "raw_files", "ir_repeats", "ir_min", "ir_max",
    "ir_variation", "process_status", "legacy_receipt_sha256", "completion_status",
}


def fnv_byte(value, byte):
    return ((value ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF


def fnv_u64le(value, number):
    for _ in range(8):
        value = fnv_byte(value, number & 0xFF)
        number >>= 8
    return value


def authored_pixels():
    return [
        "".join(
            str(2 if y < 8 and 24 <= x < 32 else 3 if x >= 80 else 1)
            for x in range(WIDTH)
        )
        for y in range(HEIGHT)
    ]


def authored_timing():
    rows = []
    for ly in range(HEIGHT):
        mode2 = ly * 912
        mode3 = mode2 + 160
        mode0 = mode3 + (378 if ly < 8 else 352)
        rows.append({
            "ly": ly,
            "mode2_half_dots": mode2,
            "mode3_half_dots": mode3,
            "mode0_half_dots": mode0,
            "next_line_half_dots": mode2 + 912,
            "next_mode": 1 if ly == HEIGHT - 1 else 2,
            "first_output_half_dots": mode3 + 16,
            "last_output_half_dots": mode3 + 16 + 318 + (26 if ly < 8 else 0) + 16,
            "stat_samples_min": {"mode2": 1, "mode3": 1, "mode0": 1},
            "ly_samples_min": 1,
        })
    return rows


def digest_pixels(pixels):
    value = 14695981039346656037
    for row in pixels:
        for pixel in row:
            value = fnv_byte(value, int(pixel))
    return f"{value:016x}"


def digest_timing(rows):
    value = 14695981039346656037
    for row in rows:
        value = fnv_byte(value, row["ly"])
        for field in (
            "mode2_half_dots", "mode3_half_dots", "mode0_half_dots",
            "next_line_half_dots", "first_output_half_dots",
            "last_output_half_dots",
        ):
            value = fnv_u64le(value, row[field])
    return f"{value:016x}"


def generator_digest(source=None):
    if source is None:
        source = GENERATOR.read_bytes()
    begin = b"/* PPU_WORKLOAD_GENERATOR_BEGIN */\n"
    end = b"/* PPU_WORKLOAD_GENERATOR_END */"
    if source.count(begin) != 1 or source.count(end) != 1:
        raise ValueError("workload generator markers must occur exactly once")
    content = source.split(begin, 1)[1].split(end, 1)[0]
    return hashlib.sha256(content).hexdigest()


def validate_guest_timing_contract(core_source):
    anchors = (
        b"case 0xC3: return (decoded){3, 32, 1};",
        b"if ((op & 0xCFu) == 0x01u) return (decoded){3, 24, 1};",
        b"if ((op & 0xC7u) == 0x06u) return (decoded){2, (uint8_t)(((op >> 3) & 7u) == 6u ? 24 : 16), 1};",
        b"case 0x02: case 0x0A: case 0x12: case 0x1A:",
        b"case 0x22: case 0x2A: case 0x32: case 0x3A: return (decoded){1, 16, 1};",
        b"case 0xE0: case 0xF0: return (decoded){2, 24, 1};",
        b"case 0x18: return (decoded){2, 24, 1};",
        b"case 0xE0: bus_write(m,(uint16_t)(0xFF00u+instruction_byte(m,pc,1)),m->a,16);",
    )
    require(all(anchor in core_source for anchor in anchors), "guest-timing",
            "core instruction costs or the LCDC bus-write offset changed")


def emit_bytes_half_dots(byte_count):
    return 24 + byte_count * (16 + 16)  # LD HL,nn; then LD A,n and LD [HL+],A


def guest_setup_timing(core_source):
    validate_guest_timing_contract(core_source)
    before_lcdc = (
        32 + 8 + 24 +                  # entry JP; XOR A; initial LCD-off LDH
        3 * emit_bytes_half_dots(16) +  # three solid tiles
        18 * (emit_bytes_half_dots(20) + emit_bytes_half_dots(10)) +
        emit_bytes_half_dots(160) +    # OAM
        7 * (16 + 24)                  # BGP/OBP0, SCX/SCY, WY/WX and STAT
    )
    lcdc_instruction_end = before_lcdc + 16 + 24
    return {
        "lcdc_write_origin": before_lcdc + 16 + 16,
        "loop_start": lcdc_instruction_end,
    }


def exact_instruction_complete_work(core_source, budget=1_000_000):
    setup = guest_setup_timing(core_source)
    elapsed = setup["loop_start"]
    loop_instruction_costs = (24, 24, 24)  # LDH A,[STAT]; LDH A,[LY]; JR -6
    index = 0
    while True:
        cost = loop_instruction_costs[index % len(loop_instruction_costs)]
        if elapsed + cost > budget:
            return elapsed
        elapsed += cost
        index += 1


class WorkloadError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def require(condition, code, message):
    if not condition:
        raise WorkloadError(code, message)


def git_output(repo, *args):
    try:
        result = subprocess.run(
            ["git", "-C", str(repo), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise WorkloadError("source-revision", f"git command failed: {error}") from error
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace")[:500]
        raise WorkloadError("source-revision", f"git {' '.join(args)} failed: {detail}")
    return result.stdout


def read_pinned_workload(repo, rev):
    repo = Path(repo).resolve()
    require(re.fullmatch(r"[0-9a-f]{40}", rev or "") is not None,
            "source-revision", "--rev must be a full 40-character commit ID")
    resolved = git_output(repo, "rev-parse", "--verify", f"{rev}^{{commit}}").decode().strip()
    require(resolved == rev, "source-revision", "--rev did not resolve to the exact commit")
    raw = git_output(repo, "show", f"{rev}:tests/data/ppu-cost-workload.json")
    require(len(raw) <= PROBE_MAX_BYTES, "workload-manifest", "pinned workload manifest exceeds its size bound")
    try:
        data = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkloadError("workload-manifest", f"pinned workload JSON is invalid: {error}") from error

    source_blobs = data.get("source_blobs")
    require(isinstance(source_blobs, dict) and set(source_blobs) == set(SOURCE_PATHS),
            "source-identity", "manifest source_blobs does not contain the exact required source set")
    pinned_sources = {}
    for path in SOURCE_PATHS:
        require(path and not path.startswith("/") and ".." not in Path(path).parts,
                "source-identity", f"unsafe source path: {path!r}")
        blob = git_output(repo, "rev-parse", "--verify", f"{rev}:{path}").decode().strip()
        pinned = source_blobs[path]
        require(re.fullmatch(r"[0-9a-f]{40,64}", pinned or "") is not None and blob == pinned,
                "source-identity",
                f"source blob changed: {path}\n"
                f"  expected (source_blobs): {pinned}\n"
                f"  actual at {rev}: {blob}\n"
                f"  fix: put the output of `git hash-object {path}` into source_blobs in "
                "tests/data/ppu-cost-workload.json, commit, then re-run `cmake --preset phase1` "
                "(the test revision is bound at configure time)")
        contents = git_output(repo, "show", f"{rev}:{path}")
        pinned_sources[path] = contents
    running_checker = Path(__file__).read_bytes()
    require(running_checker == pinned_sources["tests/scripts/verify-ppu-cost.py"],
            "source-identity", "running checker does not match the immutable source revision")
    validate_manifest(data, pinned_sources["tests/measure_ppu.c"],
                      pinned_sources["src/core/gabbaboy.c"])
    return data, pinned_sources


def validate_manifest(data, harness_source=None, core_source=None):
    if core_source is None:
        core_source = CORE.read_bytes()
    setup_timing = guest_setup_timing(core_source)
    expected_work = exact_instruction_complete_work(core_source)
    expected_scene = {
        "width": 160, "height": 144, "background_raw_color": 1,
        "window_raw_color": 3, "object_raw_color": 2, "bgp": 228,
        "obp0": 228, "window_wy": 0, "window_wx_register": 87,
        "window_left": 80, "object_left": 24, "object_top": 0, "lcdc": 243,
    }
    require(data.get("schema") == "ppu-cost-workload-v1" and
            data.get("workload_id") == "dmg-bg-window-object-v1" and
            data.get("scene") == expected_scene,
            "workload-identity", "workload schema, ID, or fixed scene changed")
    require(data.get("boot_profile") == "bootless-dmg-cpu-b" and
            data.get("physical_profile") == "DMG-CPU-B software profile" and
            data.get("execution_mode") == "DMG",
            "workload-identity", "workload profile changed")
    require(data.get("requested_half_dots") == 1_000_000 and
            data.get("consumed_half_dots") == expected_work,
            "work-budget", "requested or instruction-complete work pin changed")
    require(data.get("completed_frames") == 7 and data.get("lcd_enabled") is True and
            data.get("lcd_enable_origin_half_dots") == setup_timing["lcdc_write_origin"] and
            data.get("program_bytes") == 2_405,
            "frame-count", "frame count, LCD setup origin, or guest size changed")
    pixels = authored_pixels()
    require(data.get("expected_pixels") == pixels,
            "pixel-digest", "authored full-frame pixel expectation changed")
    pixel_counts = {shade: sum(row.count(shade) for row in pixels) for shade in "123"}
    require(data.get("bg_visible_pixels") == pixel_counts["1"] == 11_456 and
            data.get("object_visible_pixels") == pixel_counts["2"] == 64 and
            data.get("window_visible_pixels") == pixel_counts["3"] == 11_520 and
            data.get("pixel_digest") == digest_pixels(pixels),
            "pixel-digest", "pixel counts or authored pixel digest changed")
    expected = authored_timing()
    require(data.get("expected_timing") == expected and
            data.get("timing_digest") == digest_timing(expected),
            "timing-rows", "authored per-line timing expectations changed")
    observed = data.get("observed_timing_rows")
    require(isinstance(observed, list) and len(observed) == HEIGHT,
            "timing-rows", "manifest must retain one observed timing row per visible line")
    expected_fields = (
        "ly", "mode2_half_dots", "mode3_half_dots", "mode0_half_dots",
        "next_line_half_dots", "next_mode", "first_output_half_dots",
        "last_output_half_dots",
    )
    for row_number, (expected_row, observed_row) in enumerate(zip(expected, observed)):
        require(isinstance(observed_row, dict) and
                all(observed_row.get(field) == expected_row[field] for field in expected_fields),
                "timing-rows", f"observed boundary differs at LY {row_number}")
        require(set(observed_row) == set(expected_fields) | {"stat_samples", "ly_samples"} and
                isinstance(observed_row["stat_samples"], dict) and
                set(observed_row["stat_samples"]) == {"mode2", "mode3", "mode0"} and
                all(isinstance(observed_row["stat_samples"][mode], int) and
                    observed_row["stat_samples"][mode] >= 1
                    for mode in ("mode2", "mode3", "mode0")) and
                isinstance(observed_row["ly_samples"], int) and observed_row["ly_samples"] >= 1,
                "timing-rows", f"missing guest-visible STAT/LY samples at LY {row_number}")
    require(data.get("measurement_boundary", "").startswith(
        "Cachegrind Ir covers the full measure_ppu process:"),
        "workload-identity", "measurement boundary is not explicit")
    require(re.fullmatch(r"[0-9a-f]{64}", data.get("generator_sha256", "")) is not None and
            re.fullmatch(r"[0-9a-f]{64}", data.get("source_sha256", "")) is not None and
            re.fullmatch(r"[0-9a-f]{64}", data.get("rom_sha256", "")) is not None and
            re.fullmatch(r"[0-9a-f]{16}", data.get("pixel_digest", "")) is not None and
            re.fullmatch(r"[0-9a-f]{16}", data.get("timing_digest", "")) is not None,
            "workload-identity", "workload hashes have invalid format")
    if harness_source is not None:
        require(hashlib.sha256(harness_source).hexdigest() == data["source_sha256"] and
                generator_digest(harness_source) == data["generator_sha256"],
                "source-identity", "harness source or ROM generator hash differs from its pin")


def validate_probe(probe, manifest, harness_source):
    required_keys = {
        "schema", "workload_id", "source_sha256", "generator_sha256", "rom_sha256",
        "boot_profile", "physical_profile", "execution_mode", "requested_half_dots",
        "consumed_half_dots", "completed_frames", "lcd_enabled",
        "lcd_enable_origin_half_dots", "bg_visible_pixels", "window_visible_pixels",
        "object_visible_pixels", "pixel_digest", "timing_digest", "frame_digests",
        "program_bytes", "measurement_boundary", "timing_rows",
    }
    require(isinstance(probe, dict) and set(probe) == required_keys,
            "probe-output", "probe output has missing or unknown fields")
    require(probe["schema"] == "ppu-cost-probe-v1" and
            probe["workload_id"] == manifest["workload_id"] and
            probe["source_sha256"] == hashlib.sha256(harness_source).hexdigest() and
            probe["generator_sha256"] == manifest["generator_sha256"] and
            probe["rom_sha256"] == manifest["rom_sha256"],
            "workload-identity", "probe does not match the pinned source/workload identity")
    for field in ("boot_profile", "physical_profile", "execution_mode", "requested_half_dots"):
        require(probe[field] == manifest[field], "workload-identity", f"probe {field} differs from pin")
    require(probe["consumed_half_dots"] == manifest["consumed_half_dots"],
            "work-budget", "probe consumed work differs from the exact pin")
    require(probe["completed_frames"] == manifest["completed_frames"] and
            probe["lcd_enabled"] is True and
            probe["lcd_enable_origin_half_dots"] == manifest["lcd_enable_origin_half_dots"],
            "frame-count", "probe frame count, LCD state, or enable origin differs")
    require(probe["program_bytes"] == manifest["program_bytes"],
            "workload-identity", "probe guest program size differs")
    require(probe["bg_visible_pixels"] == manifest["bg_visible_pixels"] and
            probe["window_visible_pixels"] == manifest["window_visible_pixels"] and
            probe["object_visible_pixels"] == manifest["object_visible_pixels"] and
            probe["pixel_digest"] == manifest["pixel_digest"] and
            probe["frame_digests"] == [manifest["pixel_digest"], manifest["pixel_digest"]],
            "pixel-digest", "probe frame pixels, layer counts, or digest differs")
    require(probe["timing_digest"] == manifest["timing_digest"] and
            probe["timing_rows"] == manifest["observed_timing_rows"],
            "timing-rows", "probe timing rows or guest-visible sample counts differ")
    require(probe["measurement_boundary"] == manifest["measurement_boundary"],
            "workload-identity", "probe measurement boundary differs")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def write_json_atomic(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def initial_process_status():
    return {name: {"exit_code": None, "timed_out": False} for name in PROCESS_STAGES}


def partial_receipt(rev, run_id, attempt, tree_digest=""):
    return {
        "schema": "ppu-cost-receipt-1", "source_revision": rev,
        "source_tree_digest": tree_digest, "workflow_run_id": str(run_id or ""),
        "workflow_attempt": str(attempt or ""), "compiler_version": "",
        "compiler_flags": [], "build_command": [], "executable_sha256": "",
        "generator_sha256": "", "rom_sha256": "", "workload_id": "",
        "boot_profile": "", "physical_profile": "", "execution_mode": "",
        "host_class": "", "valgrind_version": "", "requested_half_dots": 0,
        "consumed_half_dots": 0, "completed_frames": 0, "frame_digests": [],
        "bg_visible_pixels": 0, "window_visible_pixels": 0,
        "object_visible_pixels": 0, "lcd_enabled": False, "program_bytes": 0,
        "pixel_digest": "", "timing_digest": "", "cachegrind_command": [],
        "measurement_boundary": "", "raw_files": [], "profiler_logs": [], "ir_repeats": 0,
        "ir_min": 0, "ir_max": 0, "ir_variation": 0,
        "process_status": initial_process_status(), "legacy_receipt_sha256": "",
        "completion_status": "partial",
    }


def safe_read(path, maximum, code):
    path = Path(path)
    try:
        info = path.lstat()
        require(not path.is_symlink() and path.is_file(), code,
                f"{path.name} is not a regular file")
        require(info.st_size <= maximum, code, f"{path.name} exceeds its size bound")
        return path.read_bytes()
    except OSError as error:
        raise WorkloadError(code, f"cannot read {path.name}: {error}") from error


FORBIDDEN_PUBLIC_LOG_TEXT = re.compile(
    rb"/Users/|/home/|/tmp/|/private/var/|/var/folders/|"
    rb"[A-Za-z]:[\\/]+Users[\\/]|GITHUB_WORKSPACE|RUNNER_TEMP|"
    rb"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|BEGIN [A-Z ]*PRIVATE KEY"
)


def validate_public_profiler_log(raw, name):
    require(0 < len(raw) <= PROFILE_LOG_MAX_BYTES, "profiler-log-size",
            f"{name} is empty or exceeds the retained log bound")
    require(FORBIDDEN_PUBLIC_LOG_TEXT.search(raw) is None, "profiler-log-private",
            f"{name} contains private path or credential text")
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise WorkloadError("profiler-log-text", f"{name} is not bounded UTF-8 text: {error}") from error
    return raw


def parse_cachegrind_ir(raw, name):
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as error:
        raise WorkloadError("raw-ir", f"{name} is not ASCII Cachegrind output") from error
    events = re.findall(r"^events:\s*(.+?)\s*$", text, re.MULTILINE)
    summaries = re.findall(r"^summary:\s*(\d+)\s*$", text, re.MULTILINE)
    creators = re.findall(r"^creator:\s*(Cachegrind-[^\s]+)\s*$", text, re.MULTILINE)
    commands = re.findall(r"^cmd:\s*(.+?)\s*$", text, re.MULTILINE)
    # Real Valgrind 3.22 with --cache-sim=no omits the creator line; the exact
    # tool identity is recorded separately as valgrind_version. Accept zero or
    # one creator line, but keep the command/events/summary contract.
    require(len(events) == 1 and events[0] == "Ir" and len(summaries) == 1 and
            len(creators) <= 1 and len(commands) == 1 and
            "measure_ppu" in commands[0] and "--measure" in commands[0],
            "raw-ir", f"{name} is not a full-process Cachegrind Ir output")
    value = int(summaries[0])
    require(value > 0, "raw-ir", f"{name} contains no instruction references")
    return value


def _project_release_triplet(repo, rev):
    source = git_output(repo, "show", f"{rev}:CMakeLists.txt")
    match = re.search(rb"project\(\s*\w+\s+VERSION\s+(\d+)\.(\d+)\.(\d+)", source)
    require(match is not None, "build-identity", "pinned CMakeLists.txt has no numeric project version")
    return tuple(int(group) for group in match.groups())


def validate_receipt_data(data, repo, rev, raw_dir, allow_synthetic=False,
                          expected_run_id=None, expected_attempt=None):
    require(isinstance(data, dict), "receipt-schema", "receipt root must be an object")
    allowed = RECEIPT_FIELDS | {"synthetic", "synthetic_notice", "failure_code", "failure_detail"}
    require(RECEIPT_FIELDS.issubset(data) and not (set(data) - allowed),
            "receipt-schema", "receipt fields are missing or unknown")
    require(data.get("schema") == "ppu-cost-receipt-1", "receipt-schema", "receipt schema is not ppu-cost-receipt-1")
    if data.get("synthetic") is True:
        require(allow_synthetic and data.get("synthetic_notice") == "synthetic self-test only",
                "synthetic-receipt", "synthetic data cannot be accepted as measured Ir")
    else:
        require("synthetic" not in data and "synthetic_notice" not in data,
                "receipt-schema", "synthetic marker is malformed")
    require(data.get("completion_status") == "complete", "receipt-incomplete",
            "partial or timed-out collection cannot qualify")
    require(re.fullmatch(r"[0-9a-f]{40}", data.get("source_revision", "")) is not None and
            data["source_revision"] == rev,
            "source-revision", "receipt source revision differs from the selected full commit")
    resolved = git_output(repo, "rev-parse", "--verify", f"{rev}^{{commit}}").decode().strip()
    require(resolved == rev, "source-revision", "--rev did not resolve to the exact commit")
    tree_digest = git_output(repo, "rev-parse", "--verify", f"{rev}^{{tree}}").decode().strip()
    require(data.get("source_tree_digest") == tree_digest,
            "source-tree", "source tree digest differs from the immutable revision")
    manifest, sources = read_pinned_workload(repo, rev)
    require(data.get("source_tree_digest") == tree_digest,
            "source-tree", "source tree digest differs from the immutable revision")

    statuses = data.get("process_status")
    require(isinstance(statuses, dict) and set(statuses) == set(PROCESS_STAGES),
            "process-status", "process status does not contain the exact qualification stages")
    for stage in PROCESS_STAGES:
        status = statuses[stage]
        require(isinstance(status, dict) and set(status) == {"exit_code", "timed_out"},
                "process-status", f"{stage} status is malformed")
        require(isinstance(status["timed_out"], bool), "process-status", f"{stage} timeout flag is malformed")
        require(not status["timed_out"], "process-timeout", f"{stage} exceeded the parent deadline")
        require(isinstance(status["exit_code"], int) and not isinstance(status["exit_code"], bool) and
                status["exit_code"] == 0,
                "process-status", f"{stage} exited unsuccessfully")

    for field in ("workflow_run_id", "workflow_attempt"):
        require(isinstance(data.get(field), str) and re.fullmatch(r"[1-9][0-9]*", data[field]) is not None,
                "run-binding", f"{field} must be a positive decimal string")
    if expected_run_id is not None:
        require(data["workflow_run_id"] == str(expected_run_id), "run-binding", "workflow run id differs from the current run")
    if expected_attempt is not None:
        require(data["workflow_attempt"] == str(expected_attempt), "run-binding", "workflow attempt differs from the current attempt")

    require(data.get("workload_id") == manifest["workload_id"] and
            data.get("boot_profile") == manifest["boot_profile"] and
            data.get("physical_profile") == manifest["physical_profile"] and
            data.get("execution_mode") == manifest["execution_mode"],
            "workload-identity", "receipt workload or profile differs from the pinned manifest")
    require(data.get("lcd_enabled") is True and
            all(isinstance(data.get(field), int) and data[field] > 0 for field in (
                "bg_visible_pixels", "window_visible_pixels", "object_visible_pixels")),
            "workload-vacuity", "receipt does not prove active background, window, and object output")
    for field in ("requested_half_dots", "consumed_half_dots", "completed_frames", "program_bytes",
                  "bg_visible_pixels", "window_visible_pixels", "object_visible_pixels"):
        require(data.get(field) == manifest.get(field), "work-budget" if "half_dots" in field else "workload-identity",
                f"receipt {field} differs from the pinned workload")
    require(data.get("lcd_enabled") is True and
            data["completed_frames"] == manifest["completed_frames"] and
            data["requested_half_dots"] == 1_000_000 and
            data["consumed_half_dots"] == 999_992 and
            data["bg_visible_pixels"] > 0 and data["window_visible_pixels"] > 0 and
            data["object_visible_pixels"] > 0,
            "workload-vacuity", "receipt does not prove the fixed active-layer workload completed")
    require(data.get("frame_digests") == [manifest["pixel_digest"], manifest["pixel_digest"]] and
            data.get("pixel_digest") == manifest["pixel_digest"],
            "pixel-digest", "receipt frame output differs from the authored pixel pin")
    require(data.get("timing_digest") == manifest["timing_digest"],
            "timing-digest", "receipt timing differs from the authored timing pin")
    require(data.get("measurement_boundary") == manifest["measurement_boundary"],
            "measurement-boundary", "receipt does not measure the full fixed executable boundary")
    require(data.get("generator_sha256") == manifest["generator_sha256"] and
            data.get("rom_sha256") == manifest["rom_sha256"],
            "workload-identity", "receipt generator or ROM hash differs from the pinned workload")

    release = _project_release_triplet(repo, rev)
    release_flags = [
        "-std=c17", "-O3", "-DNDEBUG",
        f"-DGBB_STATE_RELEASE_MAJOR={release[0]}",
        f"-DGBB_STATE_RELEASE_MINOR={release[1]}",
        f"-DGBB_STATE_RELEASE_PATCH={release[2]}",
        f'-DGBB_PPU_GENERATOR_SHA256="{manifest["generator_sha256"]}"',
    ]
    flags = data.get("compiler_flags")
    require(isinstance(flags, list) and flags[:len(release_flags)] == release_flags and
            any(flag == "-I$SOURCE/include" for flag in flags) and
            any(flag.startswith("-DGBB_PPU_SOURCE_SHA256=") for flag in flags),
            "build-identity", "compiler flags do not match C17/O3/NDEBUG and source release macros")
    require(isinstance(data.get("compiler_version"), str) and
            1 <= len(data["compiler_version"]) <= 400 and "\n" not in data["compiler_version"],
            "build-identity", "compiler version is missing or malformed")
    require(re.fullmatch(r"[0-9a-f]{64}", data.get("executable_sha256", "")) is not None,
            "build-identity", "executable SHA-256 is malformed")
    require(re.fullmatch(r"[0-9a-f]{16}", data.get("pixel_digest", "")) is not None and
            re.fullmatch(r"[0-9a-f]{16}", data.get("timing_digest", "")) is not None,
            "workload-identity", "pixel or timing digest is malformed")
    require(isinstance(data.get("build_command"), list) and len(data["build_command"]) >= 10 and
            all(isinstance(part, str) and part for part in data["build_command"]),
            "build-identity", "build command is missing its exact C17 source/build inputs")
    host = data.get("host_class", "")
    require(isinstance(host, str) and re.fullmatch(r"linux-(?:x86_64|aarch64)-github-hosted", host) is not None,
            "host-identity", "host metadata is not a privacy-safe Linux hosted-runner class")
    require(isinstance(data.get("valgrind_version"), str) and
            re.fullmatch(r"valgrind-[0-9]+(?:\.[0-9]+)+", data["valgrind_version"]) is not None,
            "profiler-identity", "Valgrind version is missing or malformed")

    commands = data.get("cachegrind_command")
    require(isinstance(commands, list) and len(commands) == 2,
            "repeat-count", "receipt must retain exactly two supplemental command records")
    expected_commands = []
    for repeat in (1, 2):
        expected_commands.append([
            "valgrind", "--tool=cachegrind", "--cache-sim=no",
            f"--log-file=cachegrind.ir.{repeat}.log",
            f"--cachegrind-out-file=cachegrind.ir.{repeat}.out", "$MEASURE_BIN", "--measure",
        ])
    require(commands == expected_commands, "profiler-command", "Cachegrind command or full-process mode changed")
    profiler_logs = data.get("profiler_logs")
    require(isinstance(profiler_logs, list) and len(profiler_logs) == 2,
            "profiler-log", "receipt must retain exactly two Cachegrind tool logs")
    expected_log_names = {f"cachegrind.ir.{repeat}.log" for repeat in (1, 2)}
    seen_logs = set()
    raw_dir = Path(raw_dir).resolve()
    for record in profiler_logs:
        require(isinstance(record, dict) and set(record) == {"name", "bytes", "sha256"},
                "profiler-log", "Cachegrind tool log record is malformed")
        name = record["name"]
        require(isinstance(name, str) and name in expected_log_names and name not in seen_logs,
                "profiler-log-path", "Cachegrind tool log name is unsafe or duplicated")
        seen_logs.add(name)
        raw = safe_read(raw_dir / name, PROFILE_LOG_MAX_BYTES, "profiler-log")
        validate_public_profiler_log(raw, name)
        require(record["bytes"] == len(raw) and record["sha256"] == sha256_bytes(raw),
                "profiler-log-hash", f"{name} size or digest differs from its retained bytes")
    require(seen_logs == expected_log_names,
            "profiler-log", "receipt is missing a Cachegrind tool log")
    require(data.get("ir_repeats") == 2, "repeat-count", "receipt must contain exactly two Ir observations")
    raw_records = data.get("raw_files")
    require(isinstance(raw_records, list) and len(raw_records) == 2,
            "repeat-count", "receipt must contain two raw Cachegrind outputs")
    raw_dir = Path(raw_dir).resolve()
    values = []
    seen = set()
    for record in raw_records:
        require(isinstance(record, dict) and set(record) == {"name", "sha256", "ir"},
                "raw-ir", "raw file record is malformed")
        name = record["name"]
        require(isinstance(name, str) and re.fullmatch(r"cachegrind\.ir\.[12]\.out", name) is not None and
                name not in seen,
                "raw-path", "raw file name is unsafe or duplicated")
        seen.add(name)
        path = raw_dir / name
        try:
            require(path.resolve().parent == raw_dir, "raw-path", f"{name} escapes the raw output directory")
        except OSError as error:
            raise WorkloadError("raw-path", f"cannot resolve {name}: {error}") from error
        raw = safe_read(path, RAW_MAX_BYTES, "raw-file")
        require(record["sha256"] == sha256_bytes(raw), "raw-file-hash", f"{name} digest differs from its receipt")
        actual_ir = parse_cachegrind_ir(raw, name)
        require(record["ir"] == actual_ir, "raw-ir", f"{name} Ir value differs from its raw output")
        values.append(actual_ir)
    require(seen == {"cachegrind.ir.1.out", "cachegrind.ir.2.out"},
            "repeat-count", "receipt is missing a repeated raw file")
    require(data.get("ir_min") == min(values) and data.get("ir_max") == max(values) and
            data.get("ir_variation") == max(values) - min(values),
            "raw-ir", "receipt Ir range or variation differs from raw observations")
    # Supplemental Ir is evidence only: intentionally no ratio or variation threshold is applied.

    legacy = safe_read(raw_dir / "legacy-perf-gate-receipt.json", RECEIPT_MAX_BYTES, "legacy-receipt")
    require(data.get("legacy_receipt_sha256") == sha256_bytes(legacy),
            "legacy-receipt-hash", "legacy gate receipt digest differs from its retained bytes")
    try:
        json.loads(legacy)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkloadError("legacy-receipt", f"legacy gate receipt is not valid JSON: {error}") from error
    return data


def _kill_owned_process_group(process):
    if process.poll() is not None:
        return
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGTERM)
        else:
            process.terminate()
        process.wait(timeout=2)
        return
    except (ProcessLookupError, subprocess.TimeoutExpired):
        pass
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def run_bounded_process(argv, cwd, stdout_path, stderr_path, deadline, env=None):
    stdout_path = Path(stdout_path)
    stderr_path = Path(stderr_path)
    stdout_path.parent.mkdir(parents=True, exist_ok=True)
    stderr_path.parent.mkdir(parents=True, exist_ok=True)
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return {"exit_code": 124, "timed_out": True}
    try:
        with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
            process = subprocess.Popen(
                [str(arg) for arg in argv], cwd=cwd, stdout=stdout, stderr=stderr,
                env=env, start_new_session=(os.name == "posix"),
            )
            try:
                code = process.wait(timeout=remaining)
                return {"exit_code": code, "timed_out": False}
            except subprocess.TimeoutExpired:
                _kill_owned_process_group(process)
                return {"exit_code": 124, "timed_out": True}
    except OSError as error:
        stderr_path.write_text(f"{error}\n", encoding="utf-8")
        return {"exit_code": 127, "timed_out": False}


def _read_probe_files(stdout_path, stderr_path, executable, manifest, harness_source):
    stdout = safe_read(stdout_path, PROBE_MAX_BYTES, "probe-output")
    stderr = safe_read(stderr_path, PROBE_MAX_BYTES, "probe-output") if Path(stderr_path).exists() else b""
    require(not stderr, "probe-run", "measure_ppu wrote diagnostics on the positive path")
    try:
        probe = json.loads(stdout)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkloadError("probe-output", f"measure_ppu did not emit one JSON object: {error}") from error
    validate_probe(probe, manifest, harness_source)
    return probe


def _status_ok(status, stage, statuses, update):
    statuses[stage] = status
    update()
    if status.get("timed_out"):
        raise WorkloadError("process-timeout", f"{stage} exceeded the shared {QUALIFY_DEADLINE_SECONDS}-second parent deadline")
    if status.get("exit_code") != 0:
        raise WorkloadError("process-status", f"{stage} exited with status {status.get('exit_code')}")


def _ensure_deadline(deadline):
    require(time.monotonic() <= deadline, "process-timeout",
            f"collector exceeded the shared {QUALIFY_DEADLINE_SECONDS}-second parent deadline")


def _host_class(machine=None):
    machine = (machine or platform.machine()).lower()
    if machine in ("amd64", "x64"):
        machine = "x86_64"
    require(machine in ("x86_64", "aarch64"), "host-identity", "unsupported hosted-runner architecture")
    return f"linux-{machine}-github-hosted"


def _source_output_check(root, output_dir):
    root = Path(root).resolve()
    output_dir = Path(output_dir).resolve()
    require(output_dir != root and output_dir.is_relative_to(root),
            "output-path", "qualification output must stay inside the repository workspace")
    require(output_dir.is_relative_to(root / "build"),
            "output-path", "qualification output must be under the ignored build directory")
    return output_dir


def check_public_profiler_logs(repo, output_dir):
    repo = Path(repo).resolve()
    candidate = Path(output_dir)
    if not candidate.is_absolute():
        candidate = repo / candidate
    output = _source_output_check(repo, candidate)
    checked = 0
    for repeat in (1, 2):
        name = f"cachegrind.ir.{repeat}.log"
        path = output / name
        if path.is_symlink():
            raise WorkloadError("profiler-log-path", f"{name} is a symlink")
        if not path.exists():
            continue
        raw = safe_read(path, PROFILE_LOG_MAX_BYTES, "profiler-log")
        validate_public_profiler_log(raw, name)
        checked += 1
    print(f"ppu-cost public-log check pass retained={checked}/2 bound={PROFILE_LOG_MAX_BYTES}")
    return checked


def _check_clean_measurement_inputs(repo, rev):
    paths = [
        "CMakeLists.txt", "cmake", "include", "src", "tests/measure_core.c",
        "tests/measure_ppu.c", "tests/scripts/run-perf-gate.sh",
        "tests/scripts/verify-perf-gate.py", "tests/scripts/run-ppu-cost.sh",
        "tests/scripts/verify-ppu-cost.py",
        "tests/scripts/verify-state-contract.py", "tests/baseline/perf-gate-v1.txt",
        "tests/data/perf-gate", "tests/data/ppu-cost-workload.json",
    ]
    result = subprocess.run(["git", "-C", str(repo), "diff", "--quiet", rev, "--", *paths],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=30)
    if result.returncode != 0:
        raise WorkloadError("dirty-inputs", "measurement source inputs differ from --rev")
    untracked = subprocess.run(["git", "-C", str(repo), "ls-files", "--others", "--exclude-standard", "--", *paths],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=30)
    if untracked.returncode != 0 or untracked.stdout.strip():
        raise WorkloadError("dirty-inputs", "untracked measurement inputs are present")


def _cachegrind_raw(ir):
    # Real Valgrind 3.22 --cache-sim=no shape: no creator/pid/part/desc lines.
    return (f"cmd: /tmp/measure_ppu --measure\nevents: Ir\n"
            f"summary: {ir}\n").encode("ascii")


def _synthetic_receipt(manifest, repo, rev, raw_dir, run_id="123456789", attempt="1"):
    tree = git_output(repo, "rev-parse", "--verify", f"{rev}^{{tree}}").decode().strip()
    harness = GENERATOR.read_bytes()
    release = _project_release_triplet(repo, rev)
    generator_sha = generator_digest(harness)
    harness_sha = sha256_bytes(harness)
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    legacy = raw_dir / "legacy-perf-gate-receipt.json"
    legacy.write_text('{"schema":"synthetic-legacy-self-test"}\n', encoding="utf-8")
    values = (1_250_000, 1_250_001)
    records = []
    log_records = []
    for repeat, value in enumerate(values, 1):
        name = f"cachegrind.ir.{repeat}.out"
        raw = _cachegrind_raw(value)
        (raw_dir / name).write_bytes(raw)
        records.append({"name": name, "sha256": sha256_bytes(raw), "ir": value})
        log_name = f"cachegrind.ir.{repeat}.log"
        log_raw = f"Cachegrind tool log for ./measure_ppu repeat={repeat}\n".encode("utf-8")
        (raw_dir / log_name).write_bytes(log_raw)
        log_records.append({"name": log_name, "bytes": len(log_raw), "sha256": sha256_bytes(log_raw)})
    flags = [
        "-std=c17", "-O3", "-DNDEBUG",
        f"-DGBB_STATE_RELEASE_MAJOR={release[0]}",
        f"-DGBB_STATE_RELEASE_MINOR={release[1]}",
        f"-DGBB_STATE_RELEASE_PATCH={release[2]}",
        f'-DGBB_PPU_GENERATOR_SHA256="{generator_sha}"',
        f'-DGBB_PPU_SOURCE_SHA256="{harness_sha}"',
        "-I$SOURCE/include",
    ]
    receipt = {
        "schema": "ppu-cost-receipt-1", "source_revision": rev,
        "source_tree_digest": tree, "workflow_run_id": str(run_id),
        "workflow_attempt": str(attempt), "compiler_version": "cc (synthetic) 1.0",
        "compiler_flags": flags,
        "build_command": ["cc", *flags, "$SOURCE/tests/measure_ppu.c",
                          "$SOURCE/src/core/*.c", "-o", "$MEASURE_BIN"],
        "executable_sha256": "a" * 64, "generator_sha256": generator_sha,
        "rom_sha256": manifest["rom_sha256"], "workload_id": manifest["workload_id"],
        "boot_profile": manifest["boot_profile"], "physical_profile": manifest["physical_profile"],
        "execution_mode": manifest["execution_mode"], "host_class": "linux-x86_64-github-hosted",
        "valgrind_version": "valgrind-3.21.0", "requested_half_dots": manifest["requested_half_dots"],
        "consumed_half_dots": manifest["consumed_half_dots"],
        "completed_frames": manifest["completed_frames"],
        "frame_digests": [manifest["pixel_digest"], manifest["pixel_digest"]],
        "bg_visible_pixels": manifest["bg_visible_pixels"],
        "window_visible_pixels": manifest["window_visible_pixels"],
        "object_visible_pixels": manifest["object_visible_pixels"],
        "lcd_enabled": True, "program_bytes": manifest["program_bytes"],
        "pixel_digest": manifest["pixel_digest"], "timing_digest": manifest["timing_digest"],
        "profiler_logs": log_records,
        "cachegrind_command": [
            ["valgrind", "--tool=cachegrind", "--cache-sim=no",
             "--log-file=cachegrind.ir.1.log",
             "--cachegrind-out-file=cachegrind.ir.1.out", "$MEASURE_BIN", "--measure"],
            ["valgrind", "--tool=cachegrind", "--cache-sim=no",
             "--log-file=cachegrind.ir.2.log",
             "--cachegrind-out-file=cachegrind.ir.2.out", "$MEASURE_BIN", "--measure"],
        ],
        "measurement_boundary": manifest["measurement_boundary"], "raw_files": records,
        "ir_repeats": 2, "ir_min": min(values), "ir_max": max(values),
        "ir_variation": max(values) - min(values),
        "process_status": {stage: {"exit_code": 0, "timed_out": False} for stage in PROCESS_STAGES},
        "legacy_receipt_sha256": sha256_bytes(legacy.read_bytes()),
        "completion_status": "complete", "synthetic": True,
        "synthetic_notice": "synthetic self-test only",
    }
    return receipt


def _clone_synthetic_fixture(manifest, repo, rev, parent):
    root = Path(parent)
    raw_dir = root / "raw"
    receipt = _synthetic_receipt(manifest, repo, rev, raw_dir)
    return receipt, raw_dir


def self_test_receipt(repo, rev):
    manifest, _sources = read_pinned_workload(repo, rev)
    with tempfile.TemporaryDirectory(prefix="gabbaboy-ppu-receipt-controls-") as temporary:
        root = Path(temporary)
        positive, raw_dir = _clone_synthetic_fixture(manifest, repo, rev, root / "positive")
        validate_receipt_data(positive, repo, rev, raw_dir, allow_synthetic=True)
        require(parse_cachegrind_ir(
            b"creator: Cachegrind-3.22.0\ncmd: ./measure_ppu --measure\nevents: Ir\nsummary: 5\n",
            "legacy-creator") == 5,
            "receipt-controls", "legacy creator-present Cachegrind output was rejected")

        def rejected(label, code, mutate, raw_mutate=None, allow_synthetic=True):
            case_dir = root / label
            case_dir.mkdir()
            candidate = copy.deepcopy(positive)
            raw_copy = case_dir / "raw"
            shutil.copytree(raw_dir, raw_copy)
            if raw_mutate is not None:
                raw_mutate(candidate, raw_copy)
            mutate(candidate)
            try:
                validate_receipt_data(candidate, repo, rev, raw_copy, allow_synthetic=allow_synthetic)
            except WorkloadError as error:
                require(error.code == code, "receipt-controls",
                        f"{label} rejected as {error.code}, expected {code}")
                return
            raise WorkloadError("receipt-controls", f"receipt evaluator accepted {label}")

        rejected("wrong-source", "source-revision",
                 lambda item: item.update(source_revision="0" * 40))
        rejected("wrong-work", "work-budget",
                 lambda item: item.update(consumed_half_dots=999_984))
        rejected("wrong-output", "pixel-digest",
                 lambda item: item.update(pixel_digest="0" * 16))
        rejected("vacuous", "workload-vacuity",
                 lambda item: item.update(window_visible_pixels=0))
        rejected("missing-repeat", "repeat-count",
                 lambda item: item.update(raw_files=item["raw_files"][:1]))

        def mutate_private_profiler_log(candidate, raw_copy):
            path = raw_copy / "cachegrind.ir.1.log"
            raw = b"Cachegrind tool log /home/runner/work/private-path\n"
            path.write_bytes(raw)
            candidate["profiler_logs"][0].update(bytes=len(raw), sha256=sha256_bytes(raw))

        rejected("private-profiler-log", "profiler-log-private", lambda item: None,
                 mutate_private_profiler_log)
        rejected("missing-profiler-log", "profiler-log",
                 lambda item: None,
                 lambda _item, raw_copy: (raw_copy / "cachegrind.ir.2.log").unlink())

        def mutate_raw_ir(candidate, raw_copy):
            path = raw_copy / "cachegrind.ir.1.out"
            raw = path.read_bytes().replace(b"1250000", b"1250002")
            path.write_bytes(raw)
            candidate["raw_files"][0]["sha256"] = sha256_bytes(raw)

        rejected("changed-raw-ir", "raw-ir", lambda item: None, mutate_raw_ir)
        rejected("timeout", "process-timeout",
                 lambda item: item["process_status"]["cachegrind_repeat_2"].update(
                     exit_code=124, timed_out=True))
        rejected("nonzero-status", "process-status",
                 lambda item: item["process_status"]["probe_validate"].update(exit_code=1))
        rejected("legacy-tamper", "legacy-receipt-hash", lambda item: None,
                 lambda _item, raw_copy: (raw_copy / "legacy-perf-gate-receipt.json").write_text(
                     '{"schema":"tampered"}\n', encoding="utf-8"))
        rejected("synthetic-as-measured", "synthetic-receipt", lambda item: None,
                 allow_synthetic=False)
        print("ppu-cost receipt controls pass positives=1 mutations=12 threshold=none")


def _probe_from_manifest(manifest, harness_source):
    return {
        "schema": "ppu-cost-probe-v1", "workload_id": manifest["workload_id"],
        "source_sha256": sha256_bytes(harness_source),
        "generator_sha256": manifest["generator_sha256"], "rom_sha256": manifest["rom_sha256"],
        "boot_profile": manifest["boot_profile"], "physical_profile": manifest["physical_profile"],
        "execution_mode": manifest["execution_mode"],
        "requested_half_dots": manifest["requested_half_dots"],
        "consumed_half_dots": manifest["consumed_half_dots"],
        "completed_frames": manifest["completed_frames"], "lcd_enabled": True,
        "lcd_enable_origin_half_dots": manifest["lcd_enable_origin_half_dots"],
        "bg_visible_pixels": manifest["bg_visible_pixels"],
        "window_visible_pixels": manifest["window_visible_pixels"],
        "object_visible_pixels": manifest["object_visible_pixels"],
        "pixel_digest": manifest["pixel_digest"], "timing_digest": manifest["timing_digest"],
        "frame_digests": [manifest["pixel_digest"], manifest["pixel_digest"]],
        "program_bytes": manifest["program_bytes"],
        "measurement_boundary": manifest["measurement_boundary"],
        "timing_rows": manifest["observed_timing_rows"],
    }


def run_qualification(repo, rev, output_dir, environment=None, runner=run_bounded_process,
                      synthetic=False, legacy_receipt_path=None,
                      deadline_seconds=QUALIFY_DEADLINE_SECONDS):
    repo = Path(repo).resolve()
    output_dir = Path(output_dir)
    if not synthetic:
        require(sys.platform.startswith("linux"), "host-identity", "real Ir qualification requires Linux CI")
        output_dir = _source_output_check(repo, output_dir)
    else:
        output_dir = output_dir.resolve()
    environment = dict(os.environ if environment is None else environment)
    started = time.monotonic()
    deadline = started + deadline_seconds
    scratch_root = None
    profile_binary = None
    run_id = environment.get("GBB_PPU_EXPECTED_RUN_ID", environment.get("GITHUB_RUN_ID", ""))
    attempt = environment.get("GBB_PPU_EXPECTED_RUN_ATTEMPT", environment.get("GITHUB_RUN_ATTEMPT", ""))
    statuses = initial_process_status()
    tree_digest = ""
    receipt = partial_receipt(rev, run_id, attempt, tree_digest)
    receipt_path = output_dir / "ppu-cost-receipt.json"
    if not synthetic:
        output_dir.mkdir(parents=True, exist_ok=True)
        owned_names = (
            "ppu-cost-receipt.json", "legacy-perf-gate-receipt.json",
            "cachegrind.ir.1.out", "cachegrind.ir.2.out",
            "cachegrind.ir.1.log", "cachegrind.ir.2.log", "measure_ppu",
            "legacy-gate.stdout.txt", "legacy-gate.stderr.txt",
            "cmake-configure.stdout.txt", "cmake-configure.stderr.txt",
            "state-release.stdout.txt", "state-release.stderr.txt",
            "compiler-version.stdout.txt", "compiler-version.stderr.txt",
            "build.stdout.txt", "build.stderr.txt",
            "valgrind-version.stdout.txt", "valgrind-version.stderr.txt",
            "probe-validate.stdout.txt", "probe-validate.stderr.txt",
            "probe-measure.1.stdout.txt", "probe-measure.1.stderr.txt",
            "probe-measure.2.stdout.txt", "probe-measure.2.stderr.txt",
        )
        require(not any((output_dir / name).exists() for name in owned_names),
                "output-exists", "qualification output already contains task-owned files")
        write_json_atomic(receipt_path, receipt)
    if not synthetic:
        scratch_root = Path(tempfile.mkdtemp(prefix="gabbaboy-ppu-cost-parent-"))
        environment["TMPDIR"] = str(scratch_root)

    def update_partial():
        receipt["process_status"] = copy.deepcopy(statuses)
        if not synthetic:
            write_json_atomic(receipt_path, receipt)

    try:
        _ensure_deadline(deadline)
        require(re.fullmatch(r"[0-9a-f]{40}", rev or "") is not None,
                "source-revision", "--rev must be a full 40-character commit ID")
        resolved = git_output(repo, "rev-parse", "--verify", f"{rev}^{{commit}}").decode().strip()
        require(resolved == rev, "source-revision", "--rev did not resolve to the exact commit")
        tree_digest = git_output(repo, "rev-parse", "--verify", f"{rev}^{{tree}}").decode().strip()
        if not synthetic:
            head = git_output(repo, "rev-parse", "HEAD").decode().strip()
            require(head == rev, "source-revision", "checked-out HEAD differs from --rev")
            require(environment.get("GITHUB_ACTIONS", "").lower() == "true",
                    "run-binding", "real measurement is restricted to the existing GitHub Actions Linux route")
            require(environment.get("GITHUB_SHA") == rev,
                    "run-binding", "GITHUB_SHA differs from the requested source revision")
            require(environment.get("GBB_PPU_EXPECTED_REVISION") == rev,
                    "run-binding", "workflow expected revision binding is missing or differs")
            require(environment.get("GBB_PPU_EXPECTED_RUN_ID") == environment.get("GITHUB_RUN_ID") and
                    environment.get("GBB_PPU_EXPECTED_RUN_ATTEMPT") == environment.get("GITHUB_RUN_ATTEMPT"),
                    "run-binding", "workflow run or attempt binding differs from GitHub defaults")
            require(re.fullmatch(r"[1-9][0-9]*", run_id or "") is not None and
                    re.fullmatch(r"[1-9][0-9]*", attempt or "") is not None,
                    "run-binding", "GitHub run id and attempt must be positive decimal values")
            _check_clean_measurement_inputs(repo, rev)
        receipt["source_tree_digest"] = tree_digest
        receipt["workflow_run_id"] = str(run_id)
        receipt["workflow_attempt"] = str(attempt)
        update_partial()
        _ensure_deadline(deadline)
        manifest, sources = read_pinned_workload(repo, rev)
        _ensure_deadline(deadline)
        harness_source = sources["tests/measure_ppu.c"]
        generator_sha = generator_digest(harness_source)
        harness_sha = sha256_bytes(harness_source)
        receipt.update({
            "generator_sha256": generator_sha, "rom_sha256": manifest["rom_sha256"],
            "workload_id": manifest["workload_id"], "boot_profile": manifest["boot_profile"],
            "physical_profile": manifest["physical_profile"], "execution_mode": manifest["execution_mode"],
            "requested_half_dots": manifest["requested_half_dots"],
            "consumed_half_dots": manifest["consumed_half_dots"],
            "completed_frames": manifest["completed_frames"],
            "frame_digests": [manifest["pixel_digest"], manifest["pixel_digest"]],
            "bg_visible_pixels": manifest["bg_visible_pixels"],
            "window_visible_pixels": manifest["window_visible_pixels"],
            "object_visible_pixels": manifest["object_visible_pixels"], "lcd_enabled": True,
            "program_bytes": manifest["program_bytes"], "pixel_digest": manifest["pixel_digest"],
            "timing_digest": manifest["timing_digest"],
            "measurement_boundary": manifest["measurement_boundary"],
        })
        update_partial()
        legacy_receipt_path = Path(legacy_receipt_path or (repo / "build/perf-gate-receipt.json"))

        def run_stage(stage, argv, stdout_name, stderr_name=None, cwd=None):
            stdout_path = output_dir / stdout_name
            stderr_path = output_dir / (stderr_name or stdout_name.replace(".stdout.txt", ".stderr.txt"))
            outcome = runner(argv, cwd or repo, stdout_path, stderr_path, deadline, environment)
            _status_ok(outcome, stage, statuses, update_partial)
            return stdout_path, stderr_path

        def retain_profiler_log(repeat):
            name = f"cachegrind.ir.{repeat}.log"
            path = output_dir / name
            if not path.exists():
                return
            raw = safe_read(path, PROFILE_LOG_MAX_BYTES, "profiler-log")
            record = {"name": name, "bytes": len(raw), "sha256": sha256_bytes(raw)}
            records = [item for item in receipt["profiler_logs"] if item.get("name") != name]
            receipt["profiler_logs"] = records + [record]
            update_partial()
            validate_public_profiler_log(raw, name)

        # The unchanged cumulative gate runs first and retains its own receipt as a separate artifact.
        legacy_status = runner(["bash", "tests/scripts/run-perf-gate.sh", "--gate"], repo,
                               output_dir / "legacy-gate.stdout.txt",
                               output_dir / "legacy-gate.stderr.txt", deadline, environment)
        statuses["legacy_gate"] = legacy_status
        if legacy_receipt_path.is_file():
            legacy_bytes = safe_read(legacy_receipt_path, RECEIPT_MAX_BYTES, "legacy-receipt")
            (output_dir / "legacy-perf-gate-receipt.json").write_bytes(legacy_bytes)
            receipt["legacy_receipt_sha256"] = sha256_bytes(legacy_bytes)
        update_partial()
        _status_ok(legacy_status, "legacy_gate", statuses, update_partial)
        _ensure_deadline(deadline)
        require((output_dir / "legacy-perf-gate-receipt.json").is_file(),
                "legacy-receipt", "legacy gate passed without retaining its receipt")

        with tempfile.TemporaryDirectory(prefix="gabbaboy-ppu-cost-build-", dir=scratch_root) as scratch_name:
            scratch = Path(scratch_name)
            configure = scratch / "cmake"
            configure.mkdir()
            run_stage("cmake_configure", [
                "cmake", "-S", str(repo), "-B", str(configure),
                "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_TESTING=OFF",
                "-DGABBABOY_BUILD_PLAYER=OFF",
            ], "cmake-configure.stdout.txt", "cmake-configure.stderr.txt")
            cache = configure / "CMakeCache.txt"
            require(cache.is_file(), "build-identity", "CMake configure did not create a version cache")
            run_stage("state_release_check", [
                "python3", "-I", str(repo / "tests/scripts/verify-state-contract.py"),
                "--state-release-from-cache", str(cache),
                "--version-module", str(repo / "cmake/StateVersion.cmake"),
                "--cmake", "cmake", "--rev", rev, "--repo", str(repo),
            ], "state-release.stdout.txt", "state-release.stderr.txt")
            triplet = safe_read(output_dir / "state-release.stdout.txt", 4096, "build-identity").decode().strip()
            require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", triplet) is not None,
                    "build-identity", "StateVersion.cmake did not produce a numeric release triplet")
            release = tuple(int(part) for part in triplet.split("."))
            run_stage("compiler_version", ["cc", "--version"],
                      "compiler-version.stdout.txt", "compiler-version.stderr.txt")
            compiler = safe_read(output_dir / "compiler-version.stdout.txt", 4096, "build-identity")
            compiler_version = compiler.decode("utf-8", "replace").splitlines()[0].strip()
            require(compiler_version, "build-identity", "cc --version returned no version line")
            binary = scratch / "measure_ppu"
            core_sources = sorted((repo / "src/core").glob("*.c"))
            require(core_sources, "build-identity", "core source set is empty")
            flags = [
                "-std=c17", "-O3", "-DNDEBUG",
                f"-DGBB_STATE_RELEASE_MAJOR={release[0]}",
                f"-DGBB_STATE_RELEASE_MINOR={release[1]}",
                f"-DGBB_STATE_RELEASE_PATCH={release[2]}",
                f'-DGBB_PPU_GENERATOR_SHA256="{generator_sha}"',
                f'-DGBB_PPU_SOURCE_SHA256="{harness_sha}"',
                "-I$SOURCE/include",
            ]
            compile_args = [
                "cc", *flags[:-1], f"-I{repo / 'include'}",
                str(repo / "tests/measure_ppu.c"), *[str(path) for path in core_sources],
                "-o", str(binary),
            ]
            run_stage("build", compile_args, "build.stdout.txt", "build.stderr.txt")
            require(binary.is_file() and os.access(binary, os.X_OK),
                    "build-identity", "compiler did not produce an executable measure_ppu")
            receipt["compiler_version"] = compiler_version
            receipt["compiler_flags"] = flags
            receipt["build_command"] = [
                "cc", *flags, "$SOURCE/tests/measure_ppu.c",
                *[f"$SOURCE/src/core/{path.name}" for path in core_sources], "-o", "$MEASURE_BIN",
            ]
            receipt["executable_sha256"] = sha256_bytes(binary.read_bytes())
            run_stage("valgrind_version", ["valgrind", "--version"],
                      "valgrind-version.stdout.txt", "valgrind-version.stderr.txt")
            valgrind = safe_read(output_dir / "valgrind-version.stdout.txt", 4096,
                                 "profiler-identity").decode("utf-8", "replace").splitlines()[0].strip()
            require(re.fullmatch(r"valgrind-[0-9]+(?:\.[0-9]+)+", valgrind) is not None,
                    "profiler-identity", "valgrind --version returned an invalid version")
            receipt["valgrind_version"] = valgrind
            receipt["host_class"] = "linux-x86_64-github-hosted" if synthetic else _host_class()

            validate_stdout, validate_stderr = run_stage(
                "probe_validate", [str(binary), "--validate"],
                "probe-validate.stdout.txt", "probe-validate.stderr.txt")
            validated_probe = _read_probe_files(validate_stdout, validate_stderr,
                                                 binary, manifest, harness_source)
            profile_binary = output_dir / "measure_ppu"
            shutil.copyfile(binary, profile_binary)
            profile_binary.chmod(0o700)
            ir_values = []
            raw_records = []
            commands = []
            for repeat in (1, 2):
                # Recheck the frozen output/work contract immediately before each profile.
                validate_probe(validated_probe, manifest, harness_source)
                raw_name = f"cachegrind.ir.{repeat}.out"
                raw_path = output_dir / raw_name
                require(not raw_path.exists(), "raw-path", f"{raw_name} already exists")
                command = [
                    "valgrind", "--tool=cachegrind", "--cache-sim=no",
                    f"--log-file=cachegrind.ir.{repeat}.log",
                    f"--cachegrind-out-file={raw_name}", "./measure_ppu", "--measure",
                ]
                try:
                    stdout_path, stderr_path = run_stage(
                        f"cachegrind_repeat_{repeat}", command,
                        f"probe-measure.{repeat}.stdout.txt", f"probe-measure.{repeat}.stderr.txt",
                        cwd=output_dir)
                finally:
                    retain_profiler_log(repeat)
                measured = _read_probe_files(stdout_path, stderr_path,
                                             profile_binary, manifest, harness_source)
                require(measured == validated_probe, "probe-output", f"repeat {repeat} output differs from correctness validation")
                raw = safe_read(raw_path, RAW_MAX_BYTES, "raw-file")
                ir = parse_cachegrind_ir(raw, raw_name)
                ir_values.append(ir)
                raw_records.append({"name": raw_name, "sha256": sha256_bytes(raw), "ir": ir})
                commands.append([
                    "valgrind", "--tool=cachegrind", "--cache-sim=no",
                    f"--log-file=cachegrind.ir.{repeat}.log",
                    f"--cachegrind-out-file={raw_name}", "$MEASURE_BIN", "--measure",
                ])
                receipt["raw_files"] = copy.deepcopy(raw_records)
                receipt["ir_repeats"] = len(ir_values)
                receipt["ir_min"] = min(ir_values)
                receipt["ir_max"] = max(ir_values)
                receipt["ir_variation"] = max(ir_values) - min(ir_values)
                update_partial()

        receipt["cachegrind_command"] = commands
        receipt["raw_files"] = raw_records
        receipt["ir_repeats"] = 2
        receipt["ir_min"] = min(ir_values)
        receipt["ir_max"] = max(ir_values)
        receipt["ir_variation"] = max(ir_values) - min(ir_values)
        receipt["completion_status"] = "complete"
        if synthetic:
            receipt["synthetic"] = True
            receipt["synthetic_notice"] = "synthetic self-test only"
        _ensure_deadline(deadline)
        validate_receipt_data(receipt, repo, rev, output_dir, allow_synthetic=synthetic,
                              expected_run_id=run_id, expected_attempt=attempt)
        _ensure_deadline(deadline)
        if not synthetic:
            write_json_atomic(receipt_path, receipt)
        return receipt
    except WorkloadError as error:
        receipt["process_status"] = copy.deepcopy(statuses)
        receipt["completion_status"] = "timeout" if error.code == "process-timeout" else "failed"
        receipt["failure_code"] = error.code
        receipt["failure_detail"] = str(error)[:1000]
        if not synthetic:
            write_json_atomic(receipt_path, receipt)
        raise
    finally:
        if profile_binary is not None:
            try:
                profile_binary.unlink()
            except FileNotFoundError:
                pass
        if scratch_root is not None:
            shutil.rmtree(scratch_root, ignore_errors=False)


class _SyntheticRunner:
    def __init__(self, repo, rev, manifest, harness_source, legacy_path,
                 target_stderr_repeat=None, profiler_log=None):
        self.repo = Path(repo)
        self.rev = rev
        self.manifest = manifest
        self.harness_source = harness_source
        self.legacy_path = Path(legacy_path)
        self.target_stderr_repeat = target_stderr_repeat
        self.profiler_log = profiler_log or b"Cachegrind tool log for ./measure_ppu\n"
        self.calls = []

    def __call__(self, argv, cwd, stdout_path, stderr_path, deadline, env):
        argv = [str(item) for item in argv]
        stdout_path = Path(stdout_path)
        stderr_path = Path(stderr_path)
        stdout_path.parent.mkdir(parents=True, exist_ok=True)
        stderr_path.parent.mkdir(parents=True, exist_ok=True)
        self.calls.append((argv, str(cwd)))
        stdout = ""
        stderr = b""
        if argv[:3] == ["bash", "tests/scripts/run-perf-gate.sh", "--gate"]:
            self.legacy_path.parent.mkdir(parents=True, exist_ok=True)
            self.legacy_path.write_text('{"schema":"synthetic-legacy-self-test"}\n', encoding="utf-8")
        elif argv[:2] == ["cmake", "-S"]:
            configure = Path(argv[argv.index("-B") + 1])
            configure.mkdir(parents=True, exist_ok=True)
            version = ".".join(str(part) for part in _project_release_triplet(self.repo, self.rev))
            (configure / "CMakeCache.txt").write_text(f"CMAKE_PROJECT_VERSION:STATIC={version}\n", encoding="utf-8")
        elif "--state-release-from-cache" in argv:
            stdout = ".".join(str(part) for part in _project_release_triplet(self.repo, self.rev)) + "\n"
        elif argv[:2] == ["cc", "--version"]:
            stdout = "cc (synthetic) 1.0\n"
        elif argv[:2] == ["valgrind", "--version"]:
            stdout = "valgrind-3.21.0\n"
        elif "-o" in argv and argv[0] == "cc":
            binary = Path(argv[argv.index("-o") + 1])
            binary.write_bytes(b"synthetic executable; never profiled by Cachegrind\n")
            binary.chmod(0o755)
        elif argv and argv[-1] == "--validate":
            stdout = json.dumps(_probe_from_manifest(self.manifest, self.harness_source)) + "\n"
        elif argv and argv[0] == "valgrind":
            raw_arg = next((arg for arg in argv if arg.startswith("--cachegrind-out-file=")), "")
            require(raw_arg, "driver-controls", "synthetic Cachegrind call omitted its raw path")
            raw_path = Path(raw_arg.split("=", 1)[1])
            if not raw_path.is_absolute():
                raw_path = Path(cwd) / raw_path
            repeat = 1 if raw_path.name.endswith("1.out") else 2
            raw_path.write_bytes(_cachegrind_raw(1_250_000 + repeat))
            log_arg = next((arg for arg in argv if arg.startswith("--log-file=")), "")
            require(log_arg, "driver-controls", "synthetic Cachegrind call omitted its dedicated tool log")
            log_path = Path(log_arg.split("=", 1)[1])
            if not log_path.is_absolute():
                log_path = Path(cwd) / log_path
            log_path.write_bytes(self.profiler_log)
            stdout = json.dumps(_probe_from_manifest(self.manifest, self.harness_source)) + "\n"
            if repeat == self.target_stderr_repeat:
                stderr = b"target diagnostic on stderr\n"
        stdout_path.write_text(stdout, encoding="utf-8")
        stderr_path.write_bytes(stderr)
        return {"exit_code": 0, "timed_out": False}


def self_test_driver(repo, rev, scratch_parent=None):
    manifest, sources = read_pinned_workload(repo, rev)
    if scratch_parent is not None:
        Path(scratch_parent).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gabbaboy-ppu-driver-controls-", dir=scratch_parent) as temporary:
        root = Path(temporary)
        output_dir = root / "output"
        legacy = root / "build/perf-gate-receipt.json"
        fake = _SyntheticRunner(repo, rev, manifest, sources["tests/measure_ppu.c"], legacy)
        env = {
            "GITHUB_ACTIONS": "true", "GITHUB_SHA": rev,
            "GITHUB_RUN_ID": "987654321", "GITHUB_RUN_ATTEMPT": "2",
            "GBB_PPU_EXPECTED_REVISION": rev,
            "GBB_PPU_EXPECTED_RUN_ID": "987654321",
            "GBB_PPU_EXPECTED_RUN_ATTEMPT": "2",
        }
        receipt = run_qualification(repo, rev, output_dir, environment=env,
                                    runner=fake, synthetic=True, legacy_receipt_path=legacy)
        require(receipt.get("synthetic") is True and
                receipt.get("synthetic_notice") == "synthetic self-test only",
                "driver-controls", "shimmed output is not labeled synthetic")
        require(not (output_dir / "ppu-cost-receipt.json").exists(),
                "driver-controls", "driver self-test emitted a qualification receipt")
        legacy_calls = [call for call, _cwd in fake.calls if call[:3] == ["bash", "tests/scripts/run-perf-gate.sh", "--gate"]]
        profiles = [call for call, _cwd in fake.calls
                    if call[:2] == ["valgrind", "--tool=cachegrind"]]
        require(len(legacy_calls) == 1 and len(profiles) == 2 and
                all(call[1:3] == ["--tool=cachegrind", "--cache-sim=no"] and
                    f"--log-file=cachegrind.ir.{index}.log" in call and
                    f"--cachegrind-out-file=cachegrind.ir.{index}.out" in call and
                    "./measure_ppu" in call
                    for index, call in enumerate(profiles, 1)),
                "driver-controls", "collector skipped the unchanged legacy gate or full-process Ir repeats")
        require([item["name"] for item in receipt["profiler_logs"]] == [
                    "cachegrind.ir.1.log", "cachegrind.ir.2.log"],
                "driver-controls", "tool-only Cachegrind logs were not retained and bound by digest")
        for record in receipt["profiler_logs"]:
            raw = (output_dir / record["name"]).read_bytes()
            require(record["bytes"] == len(raw) and record["sha256"] == sha256_bytes(raw),
                    "driver-controls", "retained Cachegrind log record differs from the tool output")

        failure_output = root / "failure-output"
        failure_fake = _SyntheticRunner(
            repo, rev, manifest, sources["tests/measure_ppu.c"], root / "failure-build/perf-gate-receipt.json",
            target_stderr_repeat=2)
        try:
            run_qualification(repo, rev, failure_output, environment=env, runner=failure_fake,
                              synthetic=True, legacy_receipt_path=root / "failure-build/perf-gate-receipt.json")
        except WorkloadError as error:
            require(error.code == "probe-run", "driver-controls",
                    f"target stderr was rejected as {error.code}, expected probe-run")
        else:
            raise WorkloadError("driver-controls", "collector accepted target stderr on the profiled path")
        require((failure_output / "cachegrind.ir.1.log").is_file() and
                (failure_output / "cachegrind.ir.2.log").is_file() and
                (failure_output / "cachegrind.ir.1.log").read_bytes() ==
                (output_dir / "cachegrind.ir.1.log").read_bytes() and
                (failure_output / "cachegrind.ir.2.log").read_bytes() ==
                (output_dir / "cachegrind.ir.2.log").read_bytes() and
                (failure_output / "probe-measure.2.stderr.txt").read_bytes() ==
                b"target diagnostic on stderr\n",
                "driver-controls", "failed target stderr did not retain both independent tool logs and child stderr")
        require(deadline := QUALIFY_DEADLINE_SECONDS, "driver-controls", "parent deadline is missing")
        require(deadline == 600, "driver-controls", "parent deadline changed from 600 seconds")

        child_file = root / "child.pid"
        code = ("import subprocess,sys,time; "
                "child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)']); "
                "open(sys.argv[1],'w').write(str(child.pid)); time.sleep(30)")
        outcome = run_bounded_process([sys.executable, "-c", code, str(child_file)], repo,
                                      root / "timeout.stdout", root / "timeout.stderr",
                                      time.monotonic() + 0.25)
        require(outcome["timed_out"] and outcome["exit_code"] == 124,
                "driver-controls", "shared deadline did not report a process timeout")
        child_pid = int(child_file.read_text(encoding="utf-8"))
        child_gone = False
        for _attempt in range(20):
            try:
                os.kill(child_pid, 0)
            except ProcessLookupError:
                child_gone = True
                break
            time.sleep(0.05)
        require(child_gone, "driver-controls", "timed-out child process escaped owned-group cleanup")
        print("ppu-cost driver controls pass synthetic=1 legacy=1 repeats=2 logs=2 target-stderr=probe-run deadline=600 cleanup=pass")


def _revision_file(repo, rev, path, maximum=16 * 1024 * 1024):
    raw = git_output(repo, "show", f"{rev}:{path}")
    require(len(raw) <= maximum, "ci-source", f"{path} exceeds its immutable source bound")
    return raw


def _job_text(text, job_id):
    lines = text.splitlines()
    start = next((index for index, line in enumerate(lines) if line == f"  {job_id}:"), None)
    require(start is not None, "ci-route", f"ci workflow is missing the {job_id} job")
    end = len(lines)
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if line.strip() and len(line) - len(line.lstrip()) <= 2:
            end = index
            break
    return "\n".join(lines[start:end])


def _safe_extract_archive(archive_path, destination):
    destination = Path(destination).resolve()
    with tarfile.open(archive_path, "r:") as archive:
        for member in archive.getmembers():
            relative = Path(member.name)
            require(not relative.is_absolute() and ".." not in relative.parts,
                    "ci-source", "immutable source archive contains an unsafe path")
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                source = archive.extractfile(member)
                require(source is not None, "ci-source", f"cannot read archived file {member.name}")
                with source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)
                target.chmod(member.mode & 0o777)
            elif member.issym():
                link_target = Path(member.linkname)
                require(not link_target.is_absolute(), "ci-source", "immutable archive has an absolute symlink")
                resolved_target = (target.parent / link_target).resolve()
                require(resolved_target == destination or resolved_target.is_relative_to(destination),
                        "ci-source", "immutable archive symlink escapes the source tree")
                target.symlink_to(member.linkname)
            elif member.islnk():
                relative_link = Path(member.linkname)
                require(not relative_link.is_absolute() and ".." not in relative_link.parts,
                        "ci-source", "immutable source hard link has an unsafe path")
                link_target = destination / member.linkname
                require(link_target.is_relative_to(destination) and link_target.is_file(),
                        "ci-source", "immutable archive hard link is unsafe or missing")
                shutil.copyfile(link_target, target)
            else:
                raise WorkloadError("ci-source", f"unsupported archived entry type: {member.name}")


def _check_ci_collection_inputs(ci, policy, timeout_raw, wrapper, verifier):
    job = _job_text(ci, "perf-gate")
    route = 'run: bash tests/scripts/run-ppu-cost.sh --qualify --rev "$GITHUB_SHA" --output-dir build/phase28/perf'
    require(route in job, "ci-route", "Linux perf-gate job does not run the bounded collector at GITHUB_SHA")
    require("bash tests/scripts/run-perf-gate.sh --gate" not in job,
            "ci-route", "legacy gate must run inside the bounded collector")
    for binding in (
        "GBB_PPU_EXPECTED_REVISION: ${{ github.sha }}",
        "GBB_PPU_EXPECTED_RUN_ID: ${{ github.run_id }}",
        "GBB_PPU_EXPECTED_RUN_ATTEMPT: ${{ github.run_attempt }}",
    ):
        require(binding in job, "ci-binding", f"perf-gate job lacks exact run identity binding: {binding}")
    require("runs-on: ubuntu-24.04" in job and "timeout-minutes: 40" in job,
            "ci-cap", "perf-gate runner or existing 40-minute job cap changed")
    collector_start = verifier.find("def run_qualification(")
    collector_end = verifier.find("\nclass _SyntheticRunner", collector_start)
    collector = verifier[collector_start:collector_end] if collector_start >= 0 and collector_end > collector_start else ""
    require('["bash", "tests/scripts/run-perf-gate.sh", "--gate"]' in collector and
            "--tool=cachegrind" in verifier and "--cache-sim=no" in verifier and
            "QUALIFY_DEADLINE_SECONDS = 600" in verifier,
            "ci-collector", "bounded collector no longer contains the unchanged legacy route, Ir-only mode, or 600-second cap")
    correctness_at = collector.find("validate_probe(validated_probe, manifest, harness_source)")
    profile_at = collector.find('"valgrind", "--tool=cachegrind"', correctness_at)
    require(correctness_at >= 0 and profile_at > correctness_at,
            "ci-collector", "full correctness validation must precede supplemental profiling")
    require("--log-file=cachegrind.ir.{repeat}.log" in verifier and
            "validate_public_profiler_log" in verifier,
            "ci-profiler-log", "Cachegrind logs must be distinct, bounded, and privacy checked")
    require("--self-test-driver" in job and "--self-test-receipt" in job,
            "ci-controls", "existing receipt-reader control step omits production-path shim controls")
    require("--self-test-ci" in job,
            "ci-controls", "existing receipt-reader control step omits causal CI parser controls")
    for required in (
        "bash tests/scripts/run-perf-gate.sh --seeded-regression",
        "bash tests/scripts/run-perf-gate.sh --noop-twin",
        "python3 -I tests/scripts/verify-perf-gate.py --self-test-receipt",
        "python3 -I tests/scripts/verify-release-gates.py --self-test --rev \"$GITHUB_SHA\"",
    ):
        require(required in job, "ci-controls", f"existing required perf-gate control is missing: {required}")
    privacy = job.find("name: Verify privacy-safe Cachegrind logs")
    upload = job.find("name: Retain the perf-gate receipt on pass or failure")
    gate_at = job.find(route)
    seeded_at = job.find("bash tests/scripts/run-perf-gate.sh --seeded-regression")
    require(privacy >= 0 and upload >= 0 and gate_at < privacy < upload < seeded_at,
            "ci-retention", "privacy check and same-run artifact retention must follow collection before seeded controls")
    privacy_block = job[privacy:upload]
    require("id: perf_privacy" in privacy_block and "if: always()" in privacy_block and
            'run: python3 -I tests/scripts/verify-ppu-cost.py --check-public-logs --repo . --output-dir build/phase28/perf'
            in privacy_block,
            "ci-profiler-log", "the exact privacy checker must run before the perf artifact upload")
    artifact_block = job[upload:seeded_at]
    require("if: ${{ always() && steps.perf_privacy.outcome == 'success' }}" in artifact_block,
            "ci-profiler-log", "public Cachegrind artifact upload is not gated on its privacy check")
    for retained in (
        "build/perf-gate-receipt.json",
        "build/phase28/perf/ppu-cost-receipt.json",
        "build/phase28/perf/legacy-perf-gate-receipt.json",
        "build/phase28/perf/cachegrind.ir.1.out",
        "build/phase28/perf/cachegrind.ir.2.out",
        "build/phase28/perf/cachegrind.ir.1.log",
        "build/phase28/perf/cachegrind.ir.2.log",
        "build/phase28/perf/probe-validate.stdout.txt",
        "build/phase28/perf/probe-measure.1.stdout.txt",
        "build/phase28/perf/probe-measure.2.stdout.txt",
        "if-no-files-found: error", "retention-days: 7",
    ):
        require(retained in artifact_block, "ci-retention", f"failure-retained artifact omits {retained}")
    required_job = _job_text(ci, "required-native")
    require("- perf-gate" in required_job and "PERF_GATE: ${{ needs.perf-gate.result }}" in required_job,
            "ci-required", "aggregate required context no longer consumes the perf-gate result")
    try:
        ledger = json.loads(timeout_raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkloadError("ci-timeout-ledger", f"immutable timeout ledger is invalid: {error}") from error
    require(ledger.get("ci.yml:perf-gate", {}).get("timeout_minutes") == 40,
            "ci-cap", "perf-gate timeout ledger changed or increased")

    evaluator_start = verifier.find("def validate_receipt_data(")
    evaluator_end = verifier.find("\ndef _kill_owned_process_group(", evaluator_start)
    evaluator = verifier[evaluator_start:evaluator_end] if evaluator_start >= 0 and evaluator_end > evaluator_start else ""
    require("ir_ratio_limit" not in evaluator and "ir_variation_limit" not in evaluator and
            "no ratio or variation threshold is applied" in evaluator,
            "supplemental-threshold", "supplemental receipt added an Ir pass threshold")
    policy = policy.decode("utf-8") if isinstance(policy, bytes) else policy
    require("check_ppu_cost_collection_policy" in policy and "ppu-cost" in policy,
            "workflow-policy", "immutable workflow checker does not contain the PPU collection policy")


def self_test_ci_contract(repo):
    repo = Path(repo).resolve()
    inputs = (
        (repo / ".github/workflows/ci.yml").read_text(encoding="utf-8"),
        (repo / ".github/scripts/verify-workflow-policy.py").read_text(encoding="utf-8"),
        (repo / ".github/ci-timeouts.json").read_bytes(),
        (repo / "tests/scripts/run-ppu-cost.sh").read_text(encoding="utf-8"),
        Path(__file__).read_text(encoding="utf-8"),
    )
    _check_ci_collection_inputs(*inputs)
    ci, policy, timeout_raw, wrapper, verifier = inputs
    cases = (
        ("route", "ci-route", (ci.replace('run: bash tests/scripts/run-ppu-cost.sh --qualify --rev \"$GITHUB_SHA\" --output-dir build/phase28/perf',
                                 "run: echo collector removed", 1), policy, timeout_raw, wrapper, verifier)),
        ("retention", "ci-retention", (ci.replace("build/phase28/perf/cachegrind.ir.1.out", "build/phase28/perf/cachegrind.ir.missing.out", 1),
                                        policy, timeout_raw, wrapper, verifier)),
        ("privacy-gate", "ci-profiler-log", (ci.replace("steps.perf_privacy.outcome == 'success'", "steps.perf_privacy.outcome == 'failure'", 1),
                                                policy, timeout_raw, wrapper, verifier)),
        ("deadline", "ci-collector", (ci, policy, timeout_raw, wrapper,
                                        verifier.replace("QUALIFY_DEADLINE_SECONDS = 600", "QUALIFY_DEADLINE_SECONDS = 601"))),
        ("correctness", "ci-collector", (ci, policy, timeout_raw, wrapper,
                                           verifier.replace("validate_probe(validated_probe, manifest, harness_source)",
                                                           "validate_probe_skipped(validated_probe, manifest, harness_source)", 1))),
    )
    for label, expected_code, changed_inputs in cases:
        try:
            _check_ci_collection_inputs(*changed_inputs)
        except WorkloadError as error:
            require(error.code == expected_code, "ci-controls",
                    f"{label} mutation rejected as {error.code}, expected {expected_code}")
        else:
            raise WorkloadError("ci-controls", f"CI contract parser accepted {label} mutation")
    print("ppu-cost CI parser controls pass positive=1 mutations=5")


def check_ci_contract(repo, rev):
    repo = Path(repo).resolve()
    require(re.fullmatch(r"[0-9a-f]{40}", rev or "") is not None,
            "source-revision", "--rev must be a full 40-character commit ID")
    resolved = git_output(repo, "rev-parse", "--verify", f"{rev}^{{commit}}").decode().strip()
    require(resolved == rev, "source-revision", "--rev did not resolve to the exact commit")
    ci = _revision_file(repo, rev, ".github/workflows/ci.yml").decode("utf-8")
    policy = _revision_file(repo, rev, ".github/scripts/verify-workflow-policy.py")
    timeout_raw = _revision_file(repo, rev, ".github/ci-timeouts.json", 1024 * 1024)
    wrapper = _revision_file(repo, rev, "tests/scripts/run-ppu-cost.sh", 128 * 1024).decode("utf-8")
    verifier = _revision_file(repo, rev, "tests/scripts/verify-ppu-cost.py", 1024 * 1024).decode("utf-8")
    _check_ci_collection_inputs(ci, policy, timeout_raw, wrapper, verifier)
    for path in (
        "tests/scripts/run-perf-gate.sh", "tests/scripts/verify-perf-gate.py",
        "tests/baseline/perf-gate-v1.txt", "tests/measure_core.c",
    ):
        baseline = _revision_file(repo, PLAN_SOURCE_BASE, path, 4 * 1024 * 1024)
        current = _revision_file(repo, rev, path, 4 * 1024 * 1024)
        require(current == baseline, "legacy-policy", f"pre-existing legacy cost policy or evaluator changed during Phase 28: {path}")
    ratchet_raw = _revision_file(repo, LEGACY_RATCHET_BASE, "tests/baseline/perf-gate-v1.txt", 4 * 1024 * 1024)
    current_raw = _revision_file(repo, rev, "tests/baseline/perf-gate-v1.txt", 4 * 1024 * 1024)
    def policy_values(raw):
        return {line.split(b"=", 1)[0]: line.split(b"=", 1)[1]
                for line in raw.splitlines() if line and not line.startswith(b"#") and b"=" in line}
    ratchet_values = policy_values(ratchet_raw)
    current_values = policy_values(current_raw)
    require(all(current_values.get(key) == value for key, value in ratchet_values.items()),
            "legacy-policy", "published legacy thresholds or ROM pins differ from the immutable ratchet")
    diff = subprocess.run(["git", "-C", str(repo), "diff", "--quiet", LEGACY_RATCHET_BASE, rev,
                           "--", "tests/data/perf-gate"],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=30)
    require(diff.returncode == 0, "legacy-policy", "legacy ROM, output, or work pins changed")
    with tempfile.TemporaryDirectory(prefix="gabbaboy-ppu-ci-check-") as temporary:
        temp_root = Path(temporary)
        archive_path = temp_root / "source.tar"
        with archive_path.open("wb") as output:
            archived = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", rev],
                                      stdout=output, stderr=subprocess.PIPE, check=False, timeout=120)
        require(archived.returncode == 0, "ci-source", "cannot archive immutable source revision")
        source_root = temp_root / "source"
        source_root.mkdir()
        _safe_extract_archive(archive_path, source_root)
        policy_path = source_root / ".github/scripts/verify-workflow-policy.py"
        result = subprocess.run([
            sys.executable, "-I", str(policy_path), "--check", "--root", str(source_root),
            "--git-root", str(repo), "--main-ref", rev,
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
          check=False, timeout=QUALIFY_DEADLINE_SECONDS)
        require(result.returncode == 0, "workflow-policy",
                f"immutable workflow-policy parser rejected {rev}: {(result.stdout + result.stderr)[:1000]}")
    print(f"ppu-cost CI contract pass revision={rev} legacy=unchanged cap=600 retained=always")


def run_probe(probe_path):
    try:
        result = subprocess.run(
            [str(probe_path), "--measure"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise WorkloadError("probe-run", f"measure_ppu could not run within its bound: {error}") from error
    require(result.returncode == 0 and not result.stderr,
            "probe-run", "measure_ppu failed or wrote diagnostics on the positive path")
    require(len(result.stdout) <= PROBE_MAX_BYTES,
            "probe-output", "probe output exceeds its size bound")
    try:
        return json.loads(result.stdout)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise WorkloadError("probe-output", f"probe did not emit one JSON object: {error}") from error


def run_workload_control(probe_path, name, expected_pattern):
    try:
        result = subprocess.run(
            [str(probe_path), "--control", name],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise WorkloadError("execution-control", f"control {name} exceeded its bound: {error}") from error
    stderr = result.stderr.decode("utf-8", "replace")
    require(result.returncode == 1 and not result.stdout and len(result.stderr) <= 4096 and
            re.search(expected_pattern, stderr) is not None,
            "execution-control", f"control {name} did not fail at its named correctness assertion: {stderr[:400]}")


def expect_probe_rejected(probe, manifest, harness_source, code, label):
    try:
        validate_probe(probe, manifest, harness_source)
    except WorkloadError as error:
        require(error.code == code, "checker-control", f"{label} failed as {error.code}, expected {code}")
        return
    raise WorkloadError("checker-control", f"checker accepted tampered {label}")


def self_test_stale_pin(manifest, sources):
    """A stale source pin is rejected with both blob ids and the next step; a correct one passes."""
    stale_path = "src/core/gabbaboy.c"
    planted = "0123456789" * 4
    # Inherited GIT_* variables would redirect these writes into another repository.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    with tempfile.TemporaryDirectory(prefix="gabbaboy-ppu-pin-control-") as temporary:
        repo = Path(temporary)

        def git(*args):
            subprocess.run(
                ["git", "-C", str(repo), "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false",
                 "-c", f"core.hooksPath={repo / 'no-hooks'}", "-c", "user.name=ppu-cost control",
                 "-c", "user.email=control@example.invalid", *args],
                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=True)

        for path, contents in sources.items():
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            (repo / path).write_bytes(contents)

        def commit(pins):
            write_json_atomic(repo / "tests" / "data" / "ppu-cost-workload.json",
                              {**manifest, "source_blobs": pins})
            git("add", "-A")
            git("commit", "--quiet", "-m", "pin control")
            return git_output(repo, "rev-parse", "HEAD").decode().strip()

        git("init", "--quiet")
        pins = dict(manifest["source_blobs"])
        read_pinned_workload(repo, commit(pins))
        actual = pins[stale_path]
        pins[stale_path] = planted
        stale_rev = commit(pins)
        try:
            read_pinned_workload(repo, stale_rev)
        except WorkloadError as error:
            message = str(error)
            require(error.code == "source-identity" and
                    all(part in message
                        for part in (stale_path, planted, actual, "cmake --preset phase1")),
                    "checker-control", f"stale pin message is not actionable: {message}")
            print(f"ppu-cost stale-pin control rejected: {message}")
            return
        raise WorkloadError("checker-control", "checker accepted a stale source pin")


def self_test_controls(repo, rev, probe_path):
    manifest, sources = read_pinned_workload(repo, rev)
    harness = sources["tests/measure_ppu.c"]
    positive = run_probe(probe_path)
    validate_probe(positive, manifest, harness)

    import copy

    mutations = (
        ("digest", "pixel-digest", lambda probe: probe.update(pixel_digest="0000000000000000")),
        ("frame", "frame-count", lambda probe: probe.update(completed_frames=6)),
        ("work", "work-budget", lambda probe: probe.update(consumed_half_dots=999_984)),
        ("row-omission", "timing-rows", lambda probe: probe["timing_rows"].pop()),
        ("identity", "workload-identity", lambda probe: probe.update(workload_id="forged-workload")),
    )
    for label, code, mutate in mutations:
        changed = copy.deepcopy(positive)
        mutate(changed)
        expect_probe_rejected(changed, manifest, harness, code, label)

    controls = {
        "blank-bg": r"FAIL ppu-cost: pixel frame=1 x=0 y=0 got=0 expected=1",
        "blank-window": r"FAIL ppu-cost: pixel frame=1 x=80 y=0 got=0 expected=3",
        "blank-object": r"FAIL ppu-cost: pixel frame=1 x=24 y=0 got=1 expected=2",
        "bg-disabled": r"FAIL ppu-cost: pixel frame=1 x=0 y=0 got=0 expected=1",
        "window-disabled": r"FAIL ppu-cost: pixel frame=1 x=80 y=0 got=1 expected=3",
        "object-disabled": r"FAIL ppu-cost: pixel frame=1 x=24 y=0 got=1 expected=2",
        "lcd-disabled": r"FAIL ppu-cost: lcd-disabled or LCDC enable write missing",
        "early-stop": r"FAIL ppu-cost: early-stop completed only 0 frame\(s\)",
    }
    for name, pattern in controls.items():
        run_workload_control(probe_path, name, pattern)
    self_test_stale_pin(manifest, sources)
    print(f"ppu-cost controls pass execution={len(controls)} checker={len(mutations)} positives=1")


class WorkloadContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not WORKLOAD.is_file():
            raise AssertionError("the fixed DMG PPU workload manifest has not been created")
        cls.manifest = json.loads(WORKLOAD.read_text(encoding="utf-8"))

    def test_complete_manifest_contract(self):
        validate_manifest(self.manifest, GENERATOR.read_bytes(), CORE.read_bytes())

    def test_instruction_schedule_derives_the_pins(self):
        core = CORE.read_bytes()
        setup = guest_setup_timing(core)
        self.assertEqual(setup["lcdc_write_origin"], 25_272)
        self.assertEqual(setup["loop_start"], 25_280)
        self.assertEqual(exact_instruction_complete_work(core), 999_992)

    def test_workload_identity_and_fixed_work(self):
        data = self.manifest
        self.assertEqual(data["schema"], "ppu-cost-workload-v1")
        self.assertEqual(data["workload_id"], "dmg-bg-window-object-v1")
        self.assertEqual(data["boot_profile"], "bootless-dmg-cpu-b")
        self.assertEqual(data["physical_profile"], "DMG-CPU-B software profile")
        self.assertEqual(data["execution_mode"], "DMG")
        self.assertEqual(data["requested_half_dots"], 1_000_000)
        self.assertEqual(data["consumed_half_dots"], 999_992)
        self.assertEqual(data["completed_frames"], 7)
        self.assertIs(data["lcd_enabled"], True)
        self.assertEqual(data["lcd_enable_origin_half_dots"], 25_272)
        self.assertEqual(data["program_bytes"], 2_405)
        self.assertEqual(data["scene"], {
            "width": 160, "height": 144, "background_raw_color": 1,
            "window_raw_color": 3, "object_raw_color": 2, "bgp": 228,
            "obp0": 228, "window_wy": 0, "window_wx_register": 87,
            "window_left": 80, "object_left": 24, "object_top": 0,
            "lcdc": 243,
        })

    def test_authored_pixel_and_timing_expectations(self):
        data = self.manifest
        pixels = authored_pixels()
        expected_counts = {"1": 11_456, "2": 64, "3": 11_520}
        self.assertEqual(data["expected_pixels"], pixels)
        self.assertEqual(len(pixels), HEIGHT)
        self.assertTrue(all(len(row) == WIDTH for row in pixels))
        self.assertEqual(data["bg_visible_pixels"], expected_counts["1"])
        self.assertEqual(data["object_visible_pixels"], expected_counts["2"])
        self.assertEqual(data["window_visible_pixels"], expected_counts["3"])
        self.assertEqual(data["pixel_digest"], digest_pixels(pixels))

        timing = authored_timing()
        self.assertEqual(data["expected_timing"], timing)
        self.assertEqual(data["timing_digest"], digest_timing(timing))
        self.assertEqual(len(data["expected_timing"]), HEIGHT)
        observed = data["observed_timing_rows"]
        self.assertEqual(len(observed), HEIGHT)
        for expected, actual in zip(timing, observed):
            for field in (
                "ly", "mode2_half_dots", "mode3_half_dots", "mode0_half_dots",
                "next_line_half_dots", "next_mode", "first_output_half_dots",
                "last_output_half_dots",
            ):
                self.assertEqual(actual[field], expected[field], f"{field} at LY {expected['ly']}")
            for mode in ("mode2", "mode3", "mode0"):
                self.assertGreaterEqual(
                    actual["stat_samples"][mode], expected["stat_samples_min"][mode]
                )
            self.assertGreaterEqual(actual["ly_samples"], expected["ly_samples_min"])

    def test_hashes_and_measurement_boundary_are_pinned(self):
        data = self.manifest
        self.assertRegex(data["generator_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(data["generator_sha256"], generator_digest())
        self.assertRegex(data["source_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(data["source_sha256"], hashlib.sha256(GENERATOR.read_bytes()).hexdigest())
        self.assertRegex(data["rom_sha256"], r"^[0-9a-f]{64}$")
        self.assertIsInstance(data["source_blobs"], dict)
        self.assertEqual(set(data["source_blobs"]), set(SOURCE_PATHS))
        self.assertIn("Cachegrind Ir covers the full measure_ppu process", data["measurement_boundary"])
        self.assertRegex(data["pixel_digest"], r"^[0-9a-f]{16}$")
        self.assertRegex(data["timing_digest"], r"^[0-9a-f]{16}$")

    def test_receipt_self_test_controls(self):
        result = subprocess.run(
            [sys.executable, "-I", str(Path(__file__).resolve()), "--self-test-receipt"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=60,
            check=False,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("ppu-cost receipt controls pass", output)


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--generator-sha256", action="store_true")
    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--check-workload", action="store_true")
    modes.add_argument("--check-receipt", action="store_true")
    modes.add_argument("--self-test-receipt", action="store_true")
    modes.add_argument("--check-ci", action="store_true")
    modes.add_argument("--self-test-ci", action="store_true")
    modes.add_argument("--check-public-logs", action="store_true")
    modes.add_argument("--_qualify", action="store_true", help=argparse.SUPPRESS)
    modes.add_argument("--_self-test-driver", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--controls", action="store_true")
    parser.add_argument("--rev")
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--probe", type=Path)
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--scratch-parent", type=Path)
    args = parser.parse_args()
    try:
        if args.generator_sha256:
            print(generator_digest())
            return 0
        if args.check_ci:
            if not args.rev:
                parser.error("--rev is required for --check-ci")
            check_ci_contract(args.repo, args.rev)
            return 0
        if args.self_test_ci:
            self_test_ci_contract(args.repo)
            return 0
        if args.check_public_logs:
            if args.output_dir is None:
                parser.error("--output-dir is required for --check-public-logs")
            check_public_profiler_logs(args.repo, args.output_dir)
            return 0
        if args.check_receipt:
            if not args.rev or args.receipt is None or args.raw_dir is None:
                parser.error("--rev, --receipt, and --raw-dir are required for --check-receipt")
            raw_receipt = safe_read(args.receipt, RECEIPT_MAX_BYTES, "receipt-file")
            try:
                data = json.loads(raw_receipt)
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise WorkloadError("receipt-schema", f"receipt is not valid JSON: {error}") from error
            validate_receipt_data(
                data, args.repo, args.rev, args.raw_dir,
                expected_run_id=os.environ.get("GBB_PPU_EXPECTED_RUN_ID"),
                expected_attempt=os.environ.get("GBB_PPU_EXPECTED_RUN_ATTEMPT"),
            )
            print(f"ppu-cost receipt pass revision={args.rev} Ir={data['ir_min']}..{data['ir_max']} repeats=2")
            return 0
        if args.self_test_receipt:
            rev = args.rev or git_output(args.repo, "rev-parse", "HEAD").decode().strip()
            self_test_receipt(args.repo, rev)
            return 0
        if args._qualify:
            if not args.rev or args.output_dir is None:
                parser.error("--rev and --output-dir are required for qualification")
            data = run_qualification(args.repo, args.rev, args.output_dir)
            print(f"ppu-cost qualification pass revision={args.rev} Ir={data['ir_min']}..{data['ir_max']} repeats=2")
            return 0
        if args._self_test_driver:
            rev = args.rev or git_output(args.repo, "rev-parse", "HEAD").decode().strip()
            self_test_driver(args.repo, rev, args.scratch_parent)
            return 0
        if args.check_workload or args.controls:
            if not args.rev or args.probe is None:
                parser.error("--rev and --probe are required for --check-workload and --self-test --controls")
        if args.self_test:
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(WorkloadContractTests)
            result = unittest.TextTestRunner(verbosity=2).run(suite)
            if not result.wasSuccessful():
                return 1
            if args.controls:
                self_test_controls(args.repo, args.rev, args.probe)
            else:
                print(f"ppu-cost self-test pass workload={WORKLOAD.name} rows={HEIGHT}")
            return 0
        if args.controls and not args.self_test:
            parser.error("--controls is available only with --self-test")
        manifest, sources = read_pinned_workload(args.repo, args.rev)
        probe = run_probe(args.probe)
        validate_probe(probe, manifest, sources["tests/measure_ppu.c"])
        print(f"ppu-cost workload pass id={manifest['workload_id']} frames={probe['completed_frames']} "
              f"pixels={probe['pixel_digest']} timing={probe['timing_digest']}")
        return 0
    except WorkloadError as error:
        print(f"FAIL ppu-cost: {error.code}: {error}", file=sys.stderr)
        return 124 if error.code == "process-timeout" else 1


if __name__ == "__main__":
    raise SystemExit(main())
