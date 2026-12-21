#!/usr/bin/env python3
"""Check the salted-id owner spot-check record's shape and privacy (REL-02).

The owner plays a sample of five carts and records, per salted id, whether the picture, audio,
input and timer behaved. The record is planning evidence: it may contain salted ids and pass/fail
cells only. This checker requires the exact five-row table, a 16-hex salted id per row and a
pass/fail value in every axis and in Result. It rejects every private identifier (cart filename,
home path, corpus path, `rom_sha256`, `title:`, an unsalted 64-hex digest, and the corpus salt).

Usage:
  verify-owner-spot-check.py --check PATH
  verify-owner-spot-check.py --check-live
  verify-owner-spot-check.py --self-test

`--check-live` reads the record path from the `GBB_OWNER_SPOT_CHECK` environment variable; with it
unset or the file absent it prints a skip and returns 0, so CI never needs the private planning
file. The self-test accepts a good five-row fixture and rejects one mutant per rule.
"""
import argparse
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
AGGREGATE = ROOT / "tests" / "data" / "compat" / "first-sweep.json"

COLUMNS = ("Salted id", "Picture", "Audio", "Input", "Timer", "Result")
AXES = COLUMNS[1:]
EXPECTED_ROWS = 5
SALTED_ID_RE = re.compile(r"[0-9a-f]{16}\Z")
HEX64 = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
CART_FILE_RE = re.compile(r"[^\s/\\|]+\.(?:gb|gbc)\b", re.IGNORECASE)
HOME_PATH_RE = re.compile(r"(?:^|[\s(`|])/(?:Users|home)/")
CORPUS_PATH_RE = re.compile(r"[/\\]corpus\b|\bcorpus_dir\b", re.IGNORECASE)
ROM_SHA_RE = re.compile(r"\brom_sha256\b")
TITLE_RE = re.compile(r'\btitle\s*[:=]|"title"', re.IGNORECASE)


class SpotCheckError(Exception):
    """A record that has no spot-check table or a row with the wrong cell count."""


def _cells(line):
    line = line.strip()
    if not line.startswith("|"):
        return None
    return [cell.strip() for cell in line.strip("|").split("|")]


def parse_rows(text):
    """Return the data rows of the exact spot-check table. Raise SpotCheckError if absent."""
    lines = text.splitlines()
    for start, line in enumerate(lines):
        header = _cells(line)
        if header is None:
            continue
        if tuple(header) != COLUMNS:
            continue
        rows = []
        for following in lines[start + 1:]:
            row = _cells(following)
            if row is None:
                break
            if all(set(cell) <= set("-: ") for cell in row):
                continue
            if len(row) != len(COLUMNS):
                raise SpotCheckError("a row has %d cells, the header has %d"
                                     % (len(row), len(COLUMNS)))
            rows.append(dict(zip(COLUMNS, row)))
        return rows
    raise SpotCheckError("no table with the exact spot-check header")


def _load_salt():
    try:
        with open(AGGREGATE, "r", encoding="utf-8") as handle:
            return json.load(handle)["corpus"]["salt_id"]
    except (OSError, ValueError, KeyError):
        return None


def check_record(text, salt=None):
    """Return a list of typed error tokens; an empty list means the record is valid."""
    errors = []
    try:
        rows = parse_rows(text)
    except SpotCheckError:
        return ["malformed-table"]
    if len(rows) != EXPECTED_ROWS:
        errors.append("row-count:%d" % len(rows))
    for row in rows:
        salted = row["Salted id"]
        if not SALTED_ID_RE.fullmatch(salted):
            errors.append("bad-id:%s" % salted)
        for axis in AXES:
            if row[axis] not in ("pass", "fail"):
                if axis == "Result":
                    errors.append("bad-result:%s" % row[axis])
                else:
                    errors.append("bad-axis:%s" % axis)
    if CART_FILE_RE.search(text):
        errors.append("privacy-filename")
    if HOME_PATH_RE.search(text):
        errors.append("privacy-home-path")
    if CORPUS_PATH_RE.search(text):
        errors.append("privacy-corpus-path")
    if ROM_SHA_RE.search(text):
        errors.append("privacy-rom-key")
    if TITLE_RE.search(text):
        errors.append("privacy-title")
    if salt and salt in text:
        errors.append("privacy-salt")
    if HEX64.search(text):
        errors.append("privacy-digest")
    return errors


GOOD = """# Owner spot-check

| Salted id | Picture | Audio | Input | Timer | Result |
|---|---|---|---|---|---|
| 0123456789abcdef | pass | pass | pass | pass | pass |
| fedcba9876543210 | pass | fail | pass | pass | fail |
| 0011223344556677 | pass | pass | fail | pass | fail |
| aabbccddeeff0011 | pass | pass | pass | fail | fail |
| 99aabbccddeeff00 | pass | pass | pass | pass | pass |
"""


def _mutant(old, new):
    return GOOD.replace(old, new)


def self_test():
    controls = 0
    salt = "b7e89f79199658ad"

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    def rejects(text, expected, label):
        nonlocal controls
        errors = check_record(text, salt)
        if not any(error.startswith(expected) for error in errors):
            raise AssertionError("%s not rejected: %s" % (label, errors))
        controls += 1

    try:
        require(not check_record(GOOD, salt),
                "the good fixture was rejected: %s" % check_record(GOOD, salt))
        rejects(GOOD + "| 1234567890abcdef | pass | pass | pass | pass | pass |\n",
                "row-count:6", "a sixth row")
        rejects(_mutant("| 0123456789abcdef |", "| 0123456789abcdeZ |"),
                "bad-id:", "a non-16-hex id")
        rejects(_mutant("| 0123456789abcdef | pass | pass |", "| 0123456789abcdef | maybe | pass |"),
                "bad-axis:Picture", "a bad axis cell")
        rejects(_mutant("| 0123456789abcdef | pass | pass | pass | pass | pass |",
                        "| 0123456789abcdef | pass | pass | pass | pass | maybe |"),
                "bad-result:maybe", "a bad Result cell")
        rejects(GOOD + "\nPrivate cart.gb\n", "privacy-filename", "a .gb filename")
        rejects(GOOD + "\n/Users/owner/private\n", "privacy-home-path", "a home path")
        rejects(GOOD + "\n/srv/private/corpus\n", "privacy-corpus-path", "a corpus path")
        rejects(GOOD + "\nrom_sha256: abc\n", "privacy-rom-key", "a rom_sha256 key")
        rejects(GOOD + "\ntitle: Private\n", "privacy-title", "a title key")
        rejects(GOOD + "\n" + "a" * 64 + "\n", "privacy-digest", "an unsalted 64-hex digest")
        rejects(GOOD + "\n" + salt + "\n", "privacy-salt", "the corpus salt")
        rejects("no table here\n", "malformed-table", "a record with no spot-check table")
    except AssertionError as error:
        print("owner-spot-check self-test FAIL %s" % error)
        return 1
    print("owner-spot-check self-test pass controls=%d" % controls)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", metavar="PATH")
    modes.add_argument("--check-live", action="store_true",
                       help="check the record named by GBB_OWNER_SPOT_CHECK (skips when unset)")
    modes.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.check_live:
        record = os.environ.get("GBB_OWNER_SPOT_CHECK")
        if not record:
            print("owner-spot-check live skip (GBB_OWNER_SPOT_CHECK unset)")
            return 0
        if not pathlib.Path(record).is_file():
            print("owner-spot-check live skip (GBB_OWNER_SPOT_CHECK missing)")
            return 0
        args.check = record
    try:
        with open(args.check, "r", encoding="utf-8") as handle:
            text = handle.read()
    except OSError as error:
        print("owner-spot-check tool-error: %s" % error, file=sys.stderr)
        return 2
    errors = check_record(text, _load_salt())
    for error in errors:
        print("owner-spot-check-invalid: %s" % error)
    if errors:
        return 1
    print("owner-spot-check pass rows=%d" % EXPECTED_ROWS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
