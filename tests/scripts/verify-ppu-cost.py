#!/usr/bin/env python3
"""Validate the fixed, project-owned DMG PPU workload and its source identity."""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKLOAD = ROOT / "tests" / "data" / "ppu-cost-workload.json"
GENERATOR = ROOT / "tests" / "measure_ppu.c"
WIDTH = 160
HEIGHT = 144
FRAME_HALF_DOTS = 154 * 912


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


def generator_digest():
    source = GENERATOR.read_bytes()
    begin = b"/* PPU_WORKLOAD_GENERATOR_BEGIN */\n"
    end = b"/* PPU_WORKLOAD_GENERATOR_END */"
    if source.count(begin) != 1 or source.count(end) != 1:
        raise ValueError("workload generator markers must occur exactly once")
    content = source.split(begin, 1)[1].split(end, 1)[0]
    return hashlib.sha256(content).hexdigest()


class WorkloadContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not WORKLOAD.is_file():
            raise AssertionError("the fixed DMG PPU workload manifest has not been created")
        cls.manifest = json.loads(WORKLOAD.read_text(encoding="utf-8"))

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
        self.assertRegex(data["rom_sha256"], r"^[0-9a-f]{64}$")
        self.assertIsInstance(data["source_blobs"], dict)
        self.assertIn("tests/measure_ppu.c", data["source_blobs"])
        self.assertIn("Cachegrind Ir covers the full measure_ppu process", data["measurement_boundary"])
        self.assertRegex(data["pixel_digest"], r"^[0-9a-f]{16}$")
        self.assertRegex(data["timing_digest"], r"^[0-9a-f]{16}$")


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--generator-sha256", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args, unknown = parser.parse_known_args()
    if unknown or args.generator_sha256 == args.self_test:
        print("usage: verify-ppu-cost.py --generator-sha256 | --self-test", file=sys.stderr)
        return 2
    if args.generator_sha256:
        print(generator_digest())
        return 0
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(WorkloadContractTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        return 1
    print(f"ppu-cost self-test pass workload={WORKLOAD.name} rows={HEIGHT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
