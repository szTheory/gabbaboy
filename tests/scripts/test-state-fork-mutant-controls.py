#!/usr/bin/env python3
"""Assert that the immutable fork checker exercises both mutation negatives."""

from __future__ import annotations

import subprocess
import sys
import unittest


CHECKER, REPO, REV = sys.argv[1:4]
FETCH_OMISSION_MODE = len(sys.argv) > 4 and sys.argv[4] == "--fetch-omissions"
REPORT = None if FETCH_OMISSION_MODE else sys.argv[4]


def run_controls() -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", CHECKER, "--mutant-controls", "--rev", REV,
         "--repo", REPO, "--check", REPORT],
        cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, check=False,
    )


def run_fetch_omission_controls() -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", CHECKER, "--self-test-fetch-omission-controls",
         "--rev", REV, "--repo", REPO],
        cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, check=False,
    )


class StateForkMutantControls(unittest.TestCase):
    @unittest.skipIf(FETCH_OMISSION_MODE, "full matrix controls are not in focused mode")
    def test_missing_mutant_record_is_refused(self) -> None:
        result = run_controls()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("missing-record=refused", result.stdout)

    @unittest.skipIf(FETCH_OMISSION_MODE, "full matrix controls are not in focused mode")
    def test_unexercising_fixture_is_refused(self) -> None:
        result = run_controls()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("unexercising-fixture=refused", result.stdout)

    @unittest.skipIf(FETCH_OMISSION_MODE, "full matrix controls are not in focused mode")
    def test_windows_git_paths_are_normalized(self) -> None:
        result = run_controls()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("windows-git-path=normalized", result.stdout)

    @unittest.skipIf(FETCH_OMISSION_MODE, "full matrix controls are not in focused mode")
    def test_generic_malformed_target_reason_is_refused(self) -> None:
        result = run_controls()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("malformed-invariant-reason=refused", result.stdout)


class StateFetchOmissionControls(unittest.TestCase):
    @unittest.skipUnless(FETCH_OMISSION_MODE, "focused controls run in fetch mode")
    def test_missing_duplicate_new_field_false_kill_and_wrong_revision_are_refused(self) -> None:
        result = run_fetch_omission_controls()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("missing=refused", result.stdout)
        self.assertIn("duplicate=refused", result.stdout)
        self.assertIn("unknown-field=refused", result.stdout)
        self.assertIn("false-kill=refused", result.stdout)
        self.assertIn("wrong-revision=refused", result.stdout)


if __name__ == "__main__":
    if FETCH_OMISSION_MODE:
        unittest.main(argv=[sys.argv[0]], defaultTest="StateFetchOmissionControls")
    else:
        unittest.main(argv=[sys.argv[0], *sys.argv[5:]])
