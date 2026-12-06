#!/usr/bin/env python3
"""Validate the fixed, project-owned PPU cost workload."""

from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKLOAD = ROOT / "tests" / "data" / "ppu-cost-workload.json"


class WorkloadContractTests(unittest.TestCase):
    def test_workload_manifest_exists_and_declares_identity(self):
        self.assertTrue(
            WORKLOAD.is_file(),
            "the fixed DMG PPU workload manifest has not been created",
        )
        self.fail("workload identity validation is not implemented yet")


if __name__ == "__main__":
    if sys.argv[1:] != ["--self-test"]:
        print("usage: verify-ppu-cost.py --self-test", file=sys.stderr)
        raise SystemExit(2)
    unittest.main(argv=[sys.argv[0]], verbosity=2)
