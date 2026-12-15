#!/usr/bin/env python3
"""Keep committed RED evidence free of absolute workstation paths."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]
# Completed-milestone record: read from the v0.2 archive, never the live phases directory (Phase 16 TUNE-01).
PHASE = ".planning/milestones/v0.2-phases/GB-14-cgb-e-model-qualification-and-corpus"
RED_RECORDS = (
    "14-07-task3-red-evidence.json",
    "14-09-red-task1.json",
    "14-09-red-task2.json",
    "14-10-red-task1.json",
    "14-10-red-task2.json",
)
ABSOLUTE_PATH = re.compile(r"(?<![A-Za-z0-9_.])/(?:Users|home|private|tmp)/[^\s\"'<>]+")


def has_absolute_path(output: str) -> bool:
    return ABSOLUTE_PATH.search(output) is not None


class RedEvidencePrivacyTests(unittest.TestCase):
    published_revision = None

    def test_records_have_only_repository_relative_paths(self) -> None:
        leaking_records = []
        for filename in RED_RECORDS:
            try:
                path = f"{PHASE}/{filename}"
                if self.published_revision:
                    raw = subprocess.check_output(["git", "show", f"{self.published_revision}:{path}"],
                                                  cwd=ROOT, timeout=15)
                else:
                    raw = (ROOT / path).read_bytes()
                record = json.loads(raw)
            except (OSError, UnicodeError, json.JSONDecodeError, subprocess.SubprocessError):
                self.fail(f"RED evidence record is unavailable or invalid: {filename}")
            output = record.get("output")
            if type(output) is not str:
                self.fail(f"RED evidence output is missing: {filename}")
            if has_absolute_path(output):
                leaking_records.append(filename)
        self.assertFalse(leaking_records,
                         "absolute workstation paths remain in RED records: " +
                         ", ".join(leaking_records))

    def test_classifier_detects_a_synthetic_absolute_path(self) -> None:
        self.assertTrue(has_absolute_path(
            'Traceback: File "/home/example/project/tests/test_case.py", line 4'))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--published-rev", help="read RED records from this exact public commit")
    options, remaining = parser.parse_known_args()
    if options.published_rev and not re.fullmatch(r"[0-9a-f]{40}", options.published_rev):
        parser.error("--published-rev must be a full commit SHA")
    RedEvidencePrivacyTests.published_revision = options.published_rev
    unittest.main(argv=[__file__, *remaining], verbosity=2)
