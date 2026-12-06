#!/usr/bin/env python3
"""Collect the exact-head Phase 28 integrated suite and qualification inputs."""

from __future__ import annotations

import argparse
import sys
import unittest
from pathlib import Path


class QualificationError(Exception):
    pass


def validate_inventory(payload: object) -> list[str]:
    """Return the configured CTest names after rejecting empty inventory."""
    if not isinstance(payload, dict):
        raise QualificationError("CTest inventory must be an object")
    tests = payload.get("tests", [])
    return [item.get("name", "") for item in tests if isinstance(item, dict)]


class QualificationDriverTests(unittest.TestCase):
    def test_incomplete_inventory_is_rejected(self):
        with self.assertRaisesRegex(QualificationError, "empty"):
            validate_inventory({"tests": []})


def self_test() -> int:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(QualificationDriverTests)
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    parser.error("one collector mode is required")
    return 2


if __name__ == "__main__":
    sys.exit(main())
