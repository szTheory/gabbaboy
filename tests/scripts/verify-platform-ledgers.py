#!/usr/bin/env python3
"""Check that the per-platform CTest ledgers form one disjoint, duplicate-free union (CIQ-01).

tests/expected-tests.txt == tests/expected-tests-windows.txt (disjoint union)
                            tests/posix-only-tests.txt

The Windows ledger is the positive list of names the Windows lane runs; the POSIX-only ledger is
`name<TAB>reason` for every name that exists only on POSIX. A name removed from the Windows ledger
must therefore appear on the POSIX-only side with a reason, and a test added under `if(NOT WIN32)`
must be declared there. The equation is checked at CMake configure time, so a drift fails in
seconds before any build.

Names compare by exact bytes under `LC_ALL=C`: both new ledgers must be sorted and
`tests/expected-tests.txt` is read as a set and never re-sorted or rewritten (it is append-only and
already unsorted). Every name must also match `[A-Za-z0-9_-]+`, the grammar the CMake Windows
reader accepts; a name outside it would pass this equation but be silently dropped at configure
time, so the checker rejects it as `bad-name` instead.

Usage:
  verify-platform-ledgers.py --check [--repo-root DIR]
  verify-platform-ledgers.py --self-test
"""

import argparse
import os
import re
import sys

EXPECTED_FILE = "tests/expected-tests.txt"
WINDOWS_FILE = "tests/expected-tests-windows.txt"
POSIX_FILE = "tests/posix-only-tests.txt"
NAME_RE = re.compile(r"[A-Za-z0-9_-]+")


def read_text(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def names(text):
    """Return the test names in a one-name-per-line ledger, skipping comments and blanks."""
    result = []
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        result.append(line)
    return result


def posix_rows(text, errors):
    """Return [(name, reason)] from a name<TAB>reason ledger, rejecting malformed rows."""
    rows = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) != 2:
            errors.append("malformed-row: line %d needs exactly name<TAB>reason" % number)
            continue
        name, reason = fields
        if not name:
            errors.append("malformed-row: line %d has an empty name" % number)
            continue
        if not reason.strip():
            errors.append("blank-reason: %s" % name)
            continue
        rows.append((name, reason))
    return rows


def check_text(expected_text, windows_text, posix_text):
    """Return (counts, errors) for the three ledger texts. Pure: no file or environment input."""
    errors = []
    expected = names(expected_text)
    windows = names(windows_text)
    rows = posix_rows(posix_text, errors)
    posix = [name for name, _ in rows]

    if not expected:
        errors.append("empty: %s" % EXPECTED_FILE)
    if not windows:
        errors.append("empty: %s" % WINDOWS_FILE)
    if not posix:
        errors.append("empty: %s" % POSIX_FILE)

    for label, entries in (("windows", windows), ("posix-only", posix)):
        if entries != sorted(entries):
            errors.append("unsorted: %s ledger" % label)

    # The configure-time Windows reader filters with REGEX "^[A-Za-z0-9_-]+$". Enforce the same
    # grammar here so a name it would silently drop fails the equation instead.
    for label, entries in (("expected", expected), ("windows", windows), ("posix-only", posix)):
        for name in entries:
            if not NAME_RE.fullmatch(name):
                errors.append("bad-name: %s in %s ledger" % (name, label))

    for label, entries in (("expected", expected), ("windows", windows), ("posix-only", posix)):
        seen = set()
        for name in entries:
            if name in seen:
                errors.append("duplicate: %s in %s ledger" % (name, label))
            seen.add(name)

    expected_set = set(expected)
    windows_set = set(windows)
    posix_set = set(posix)

    for name in sorted(windows_set & posix_set):
        errors.append("overlap: %s" % name)
    for name in sorted(expected_set - (windows_set | posix_set)):
        errors.append("missing: %s" % name)
    for name in sorted((windows_set | posix_set) - expected_set):
        errors.append("unknown-name: %s" % name)

    counts = {
        "expected": len(expected),
        "windows": len(windows),
        "posix_only": len(posix),
    }
    return counts, errors


GOOD_EXPECTED = "alpha\nbeta\ngamma\n"
GOOD_WINDOWS = "# positive Windows inventory ledger\nalpha\ngamma\n"
GOOD_POSIX = "# name<TAB>reason\nbeta\tPOSIX-only host control\n"

MUTANTS = (
    ("empty", GOOD_EXPECTED, "# only a header\n", GOOD_POSIX),
    ("malformed-row", GOOD_EXPECTED, GOOD_WINDOWS, "# header\nbeta POSIX-only host control\n"),
    ("unknown-name", GOOD_EXPECTED, "# header\nalpha\ngamma\nzeta\n", GOOD_POSIX),
    ("missing", GOOD_EXPECTED, "# header\ngamma\n", GOOD_POSIX),
    ("blank-reason", GOOD_EXPECTED, GOOD_WINDOWS, "# header\nbeta\t\n"),
    ("duplicate", GOOD_EXPECTED, "# header\nalpha\nalpha\ngamma\n", GOOD_POSIX),
    ("overlap", GOOD_EXPECTED, GOOD_WINDOWS,
     "# header\nalpha\talso in windows\nbeta\tPOSIX-only host control\n"),
    ("unsorted", GOOD_EXPECTED, "# header\ngamma\nalpha\n", GOOD_POSIX),
    # A name the CMake Windows reader's regex would drop must fail here, not silently configure.
    ("bad-name", GOOD_EXPECTED + "delta.bad\n", GOOD_WINDOWS, GOOD_POSIX),
)


def self_test():
    counts, errors = check_text(GOOD_EXPECTED, GOOD_WINDOWS, GOOD_POSIX)
    if errors or counts != {"expected": 3, "windows": 2, "posix_only": 1}:
        print("platform-ledger self-test FAIL good counts=%s errors=%s" % (counts, errors))
        return 1
    for expected, expected_text, windows_text, posix_text in MUTANTS:
        if (expected_text, windows_text, posix_text) == (
                GOOD_EXPECTED, GOOD_WINDOWS, GOOD_POSIX):
            print("platform-ledger self-test FAIL mutant unchanged: %s" % expected)
            return 1
        _, mutant_errors = check_text(expected_text, windows_text, posix_text)
        if not any(error.startswith(expected) for error in mutant_errors):
            print("platform-ledger self-test FAIL mutant %r not rejected: %s"
                  % (expected, mutant_errors))
            return 1
    print("platform-ledger self-test pass controls=%d" % len(MUTANTS))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--repo-root", default=".")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.check:
        parser.error("one of --check or --self-test is required")
    try:
        expected = read_text(os.path.join(args.repo_root, EXPECTED_FILE))
        windows = read_text(os.path.join(args.repo_root, WINDOWS_FILE))
        posix = read_text(os.path.join(args.repo_root, POSIX_FILE))
    except OSError as exc:
        print("platform-ledger-invalid: unreadable ledger: %s" % exc)
        return 1
    counts, errors = check_text(expected, windows, posix)
    for error in errors:
        print("platform-ledger-invalid: %s" % error)
    if errors:
        return 1
    print("platform-ledger pass expected=%d windows=%d posix_only=%d"
          % (counts["expected"], counts["windows"], counts["posix_only"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
