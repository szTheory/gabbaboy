#!/usr/bin/env python3
"""Check the Phase 38 group/cap evidence file (FIX-02).

`38-GROUPS.md` names at most three fix groups, each with at most two plan ids, and parks the
remaining first-fault classes with a dated reason. This pure checker parses the group table and
returns named errors; it also enforces the privacy vocabulary (no cart filename, home path,
rom_sha256 key, title field or private-corpus path). The self-test accepts one good fixture and
rejects one mutant per rule.

Usage:
  verify-phase38-groups.py --check PATH
  verify-phase38-groups.py --self-test
"""
import argparse, re, sys

COLUMNS = ("group", "histogram count", "plan(s)", "outcome", "evidence", "dated reason")
PLAN_RE = re.compile(r"\b38-\d{2}\b")
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
# A fixed row cites an authored-cart control, a `*_cart` generator or a salted-id evidence line.
EVIDENCE_RE = re.compile(r"(?:[A-Za-z0-9_]+_controls\b|salted[- ]id\b|[a-z0-9_]+_cart\b)")
# Group three can only be fixed with a salted real-cart id and a before/after rung move.
GROUP_THREE = "refusal:unsupported-cartridge"
SALTED_ID_RE = re.compile(r"\bsalted[- ]id\b", re.IGNORECASE)
RUNG_MOVE_RE = re.compile(r"\bbefore\s*/\s*after\s+rung\b", re.IGNORECASE)
CART_FILE_RE = re.compile(r"[^\s/\\|]+\.(?:gb|gbc)\b", re.IGNORECASE)
HOME_PATH_RE = re.compile(r"(?:^|[\s(`|])/(?:Users|home)/")
CORPUS_PATH_RE = re.compile(r"[/\\]corpus\b", re.IGNORECASE)
CORPUS_KEY_RE = re.compile(r"\bcorpus_dir\b")
ROM_SHA_RE = re.compile(r"\brom_sha256\b")
TITLE_RE = re.compile(r'\btitle\s*[:=]|"title"', re.IGNORECASE)


class GroupsError(Exception):
    """A malformed fixture: no group table or a header missing a required column."""


def _cells(line):
    line = line.strip()
    if not line.startswith("|"):
        return None
    return [cell.strip() for cell in line.strip("|").split("|")]


def parse_table(text):
    """Find the group table (the one whose header carries every required column) and return its
    rows as {column: cell}. Raise GroupsError when no such table exists."""
    lines = text.splitlines()
    for start, line in enumerate(lines):
        cells = _cells(line)
        if cells is None:
            continue
        lowered = [cell.lower() for cell in cells]
        if not all(column in lowered for column in COLUMNS):
            continue
        index = {column: lowered.index(column) for column in COLUMNS}
        rows = []
        for following in lines[start + 1:]:
            row = _cells(following)
            if row is None:
                break
            if all(set(cell) <= set("-: ") for cell in row):  # separator row
                continue
            if len(row) != len(cells):
                raise GroupsError("a row has %d cells, the header has %d" % (len(row), len(cells)))
            rows.append({column: row[index[column]] for column in COLUMNS})
        return rows
    raise GroupsError("no group table with the required columns")


def check_groups(text):
    """Return (errors, fixed_group_count); an empty error list means the document is valid."""
    rows = parse_table(text)
    errors = []
    fixed = [row for row in rows if row["outcome"].lower() == "fix"]
    parked = [row for row in rows if row["outcome"].lower() == "parked"]
    for row in rows:
        if row["outcome"].lower() not in ("fix", "parked"):
            errors.append("unknown-outcome:%s" % row["group"])
    if len(fixed) > 3:
        errors.append("too-many-groups:%d" % len(fixed))
    for row in fixed:
        plans = PLAN_RE.findall(row["plan(s)"])
        if not plans:
            errors.append("missing-plan:%s" % row["group"])
        elif len(plans) > 2:
            errors.append("too-many-plans:%s" % row["group"])
        if not EVIDENCE_RE.search(row["evidence"]):
            errors.append("missing-evidence:%s" % row["group"])
    for row in parked:
        dated = row["dated reason"]
        if not DATE_RE.search(dated):
            errors.append("undated-park:%s" % row["group"])
            continue
        reason = DATE_RE.sub("", dated).strip(" :-—")
        if not reason:
            errors.append("empty-reason:%s" % row["group"])
    # Group three is parked unless a salted real cart moves a rung. A non-parked row must cite the
    # salted id and a before/after rung move; a parked row is already covered by the date/reason rule.
    for row in rows:
        if row["group"] != GROUP_THREE or row["outcome"].lower() == "parked":
            continue
        if not SALTED_ID_RE.search(row["evidence"]):
            errors.append("group3-missing-salted-id")
        if not RUNG_MOVE_RE.search(row["evidence"]):
            errors.append("group3-missing-rung-move")
    # Privacy vocabulary over the whole document.
    if CART_FILE_RE.search(text):
        errors.append("cart-filename")
    if HOME_PATH_RE.search(text):
        errors.append("home-path")
    if ROM_SHA_RE.search(text):
        errors.append("rom-sha256")
    if TITLE_RE.search(text):
        errors.append("title-field")
    if CORPUS_PATH_RE.search(text) or CORPUS_KEY_RE.search(text):
        errors.append("private-corpus-path")
    return errors, len(fixed)


GOOD = """# Phase 38 groups

| Group | Histogram count | Plan(s) | Outcome | Evidence | Dated reason |
|---|---|---|---|---|---|
| silent_audio | 7 | 38-02 | fix | `compat_audio_controls` | - |
| no_input_response | 5 | 38-03 | fix | `compat_input_controls` | - |
| refusal:unsupported-cartridge | 2 | 38-04 | parked | unknown type row; no cart_type_row added | 2026-12-19: no real cart has been shown to move a rung |
| frozen | 2 | - | parked | - | 2026-12-19: no root cause named by the histogram |
| slow | 10 | - | parked | - | 2026-12-19: waits on the quiet-window rerun |
| timeout | 1 | - | parked | - | 2026-12-19: re-observe on the next valid sweep |
"""


def _mutant(old, new):
    return GOOD.replace(old, new)


def self_test():
    controls = 0

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    def rejects(text, expected, label):
        nonlocal controls
        errors, _ = check_groups(text)
        if not any(error.startswith(expected) for error in errors):
            raise AssertionError("%s not rejected: %s" % (label, errors))
        controls += 1

    try:
        errors, groups = check_groups(GOOD)
        require(not errors, "the good fixture was rejected: %s" % errors)
        require(groups == 2, "the good fixture reported groups=%r" % groups)

        fourth = GOOD + ("| extra_one | 1 | 38-05 | fix | `compat_x_controls` | - |\n"
                         "| extra_two | 1 | 38-06 | fix | `compat_y_controls` | - |\n")
        rejects(fourth, "too-many-groups", "a fourth fix group")

        third_plan = _mutant("| silent_audio | 7 | 38-02 |",
                             "| silent_audio | 7 | 38-02, 38-03, 38-04 |")
        rejects(third_plan, "too-many-plans:silent_audio", "a third plan in one group")

        undated = _mutant("2026-12-19: no root cause named by the histogram",
                          "no root cause named by the histogram")
        rejects(undated, "undated-park:frozen", "an undated park row")

        empty = _mutant("2026-12-19: waits on the quiet-window rerun", "2026-12-19")
        rejects(empty, "empty-reason:slow", "an empty park reason")

        private_path = GOOD + "\nThe registry lives under /srv/private/corpus.\n"
        rejects(private_path, "private-corpus-path", "a private-corpus path")

        gb_name = GOOD + "\nSee Tetris.gb for the reference.\n"
        rejects(gb_name, "cart-filename", "a .gb filename")

        missing = _mutant("| silent_audio | 7 | 38-02 | fix | `compat_audio_controls` |",
                          "| silent_audio | 7 | 38-02 | fix | - |")
        rejects(missing, "missing-evidence:silent_audio", "a fixed row with no evidence")

        # Group three: a non-parked row needs a salted id and a before/after rung move.
        group3_no_rung = _mutant(
            "| refusal:unsupported-cartridge | 2 | 38-04 | parked | unknown type row; "
            "no cart_type_row added | 2026-12-19: no real cart has been shown to move a rung |",
            "| refusal:unsupported-cartridge | 2 | 38-04 | fix | salted-id diagnosis | - |")
        rejects(group3_no_rung, "group3-missing-rung-move",
                "a fixed group three without a before/after rung move")
        group3_no_salted = _mutant(
            "| refusal:unsupported-cartridge | 2 | 38-04 | parked | unknown type row; "
            "no cart_type_row added | 2026-12-19: no real cart has been shown to move a rung |",
            "| refusal:unsupported-cartridge | 2 | 38-04 | fix | before/after rung move | - |")
        rejects(group3_no_salted, "group3-missing-salted-id",
                "a fixed group three without a salted id")
        group3_undated = _mutant(
            "| refusal:unsupported-cartridge | 2 | 38-04 | parked | unknown type row; "
            "no cart_type_row added | 2026-12-19: no real cart has been shown to move a rung |",
            "| refusal:unsupported-cartridge | 2 | 38-04 | parked | unknown type row; "
            "no cart_type_row added | no real cart has been shown to move a rung |")
        rejects(group3_undated, "undated-park:refusal:unsupported-cartridge",
                "a parked group three with no date")

        try:
            check_groups("no table here\n")
        except GroupsError:
            controls += 1
        else:
            raise AssertionError("a document with no group table was accepted")
    except AssertionError as error:
        print("phase38-groups self-test FAIL %s" % error)
        return 1
    print("phase38-groups self-test pass controls=%d" % controls)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", metavar="PATH")
    modes.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        with open(args.check, "r", encoding="utf-8") as handle:
            text = handle.read()
        errors, groups = check_groups(text)
        for error in errors:
            print("phase38-groups-invalid: %s" % error)
        if errors:
            return 1
        print("phase38-groups pass groups=%d" % groups)
        return 0
    except GroupsError as error:
        print("phase38-groups-malformed: %s" % error, file=sys.stderr)
        return 2
    except OSError as error:
        print("phase38-groups tool-error: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
