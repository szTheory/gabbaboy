#!/usr/bin/env python3
"""Validate the fixed, project-owned DMG PPU workload and its source identity."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKLOAD = ROOT / "tests" / "data" / "ppu-cost-workload.json"
GENERATOR = ROOT / "tests" / "measure_ppu.c"
CORE = ROOT / "src" / "core" / "gabbaboy.c"
WIDTH = 160
HEIGHT = 144
PROBE_MAX_BYTES = 256 * 1024
SOURCE_PATHS = (
    "tests/measure_ppu.c",
    "tests/scripts/verify-ppu-cost.py",
    "tests/CMakeLists.txt",
    "tests/expected-tests.txt",
    "src/core/gabbaboy.c",
)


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
        require(re.fullmatch(r"[0-9a-f]{40,64}", source_blobs[path] or "") is not None and
                blob == source_blobs[path], "source-identity", f"source blob changed: {path}")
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
    parser.add_argument("--generator-sha256", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--check-workload", action="store_true")
    parser.add_argument("--controls", action="store_true")
    parser.add_argument("--rev")
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--probe", type=Path)
    args = parser.parse_args()
    modes = sum((args.generator_sha256, args.self_test, args.check_workload))
    if modes != 1 or (args.controls and not args.self_test):
        parser.error("choose --generator-sha256, --self-test, or --check-workload")
    try:
        if args.generator_sha256:
            print(generator_digest())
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
        manifest, sources = read_pinned_workload(args.repo, args.rev)
        probe = run_probe(args.probe)
        validate_probe(probe, manifest, sources["tests/measure_ppu.c"])
        print(f"ppu-cost workload pass id={manifest['workload_id']} frames={probe['completed_frames']} "
              f"pixels={probe['pixel_digest']} timing={probe['timing_digest']}")
        return 0
    except WorkloadError as error:
        print(f"FAIL ppu-cost: {error.code}: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
