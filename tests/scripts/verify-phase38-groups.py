#!/usr/bin/env python3
"""Check the Phase 38 group/cap evidence file (FIX-02).

`38-GROUPS.md` names at most three fix groups, each with at most two plan ids, and parks the
remaining first-fault classes with a dated reason. This pure checker parses the group table and
returns named errors; it also enforces the privacy vocabulary (no cart filename, home path,
rom_sha256 key, title field or private-corpus path). With `--sweep` it also requires the fixed
groups to be the sweep's dominant classes in rank order. The `--check` output reports the addressed
groups (rows that name a plan, fixed or diagnosed-parked) separately from the fixed groups, so the
"three addressed, two fixed" evidence matches the document. The self-test accepts one good fixture
and rejects one mutant per rule.

Usage:
  verify-phase38-groups.py --check PATH [--sweep tests/data/compat/first-sweep.json]
  verify-phase38-groups.py --check-live
  verify-phase38-groups.py --self-test

`--check-live` runs `--check` on the live `38-GROUPS.md` named by the `GBB_PHASE38_GROUPS`
environment variable, using the committed sweep as the rank-order gate. The path is supplied from
outside so no tracked file names the live phases directory (D-06/D-07); with the variable unset or
the file absent (CI does not check out the planning submodule) it prints a skip and passes.
"""
import argparse, json, os, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]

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


def _rank_order_errors(fixed, gate):
    """The fixed groups are the histogram's dominant classes, in rank order.

    `gate` is the `phase38_gate` record from the committed sweep (`dominant_class` and `second`).
    When it is absent only the non-increasing histogram count order is checked.
    """
    errors = []
    if not fixed:
        return errors
    names = [row["group"] for row in fixed]
    if gate:
        dominant = gate.get("dominant_class")
        second = gate.get("second")
        if dominant and names[0] != dominant:
            errors.append("rank-order:first:%s!=%s" % (names[0], dominant))
        if second and len(names) > 1 and names[1] != second:
            errors.append("rank-order:second:%s!=%s" % (names[1], second))
    counts = []
    for row in fixed:
        try:
            counts.append(int(row["histogram count"]))
        except ValueError:
            errors.append("bad-histogram-count:%s" % row["group"])
    for index in range(1, len(counts)):
        if counts[index] > counts[index - 1]:
            errors.append("rank-order:count:%s>%s" % (fixed[index]["group"], fixed[index - 1]["group"]))
    return errors


def check_groups(text, gate=None):
    """Return (errors, addressed_count, fixed_count); an empty error list means the document is valid.

    `addressed_count` counts rows that name a plan (fixed or parked-with-diagnosis); `fixed_count`
    counts the fixed rows. The two differ because a diagnosed refusal group is parked, not fixed.
    """
    rows = parse_table(text)
    errors = []
    fixed = [row for row in rows if row["outcome"].lower() == "fix"]
    parked = [row for row in rows if row["outcome"].lower() == "parked"]
    addressed = [row for row in rows if PLAN_RE.search(row["plan(s)"])]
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
    errors.extend(_rank_order_errors(fixed, gate))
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
    return errors, len(addressed), len(fixed)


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

# The `phase38_gate` record from the committed first-sweep.json names the dominant classes.
GOOD_GATE = {"dominant_class": "silent_audio", "second": "no_input_response"}


def _mutant(old, new):
    return GOOD.replace(old, new)


def self_test():
    controls = 0

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    def rejects(text, expected, label, gate=None):
        nonlocal controls
        errors, _, _ = check_groups(text, gate)
        if not any(error.startswith(expected) for error in errors):
            raise AssertionError("%s not rejected: %s" % (label, errors))
        controls += 1

    try:
        errors, addressed, fixed = check_groups(GOOD, GOOD_GATE)
        require(not errors, "the good fixture was rejected: %s" % errors)
        require(addressed == 3 and fixed == 2,
                "the good fixture reported addressed=%r fixed=%r" % (addressed, fixed))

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

        # Rank order: the fixed groups must be the gate's dominant classes, in rank order.
        swapped = _mutant(
            "| silent_audio | 7 | 38-02 | fix | `compat_audio_controls` | - |\n"
            "| no_input_response | 5 | 38-03 | fix | `compat_input_controls` | - |",
            "| no_input_response | 5 | 38-03 | fix | `compat_input_controls` | - |\n"
            "| silent_audio | 7 | 38-02 | fix | `compat_audio_controls` | - |")
        rejects(swapped, "rank-order:first", "a fixed group out of dominant rank", GOOD_GATE)
        out_of_order = _mutant("| silent_audio | 7 | 38-02 |",
                               "| silent_audio | 4 | 38-02 |")
        rejects(out_of_order, "rank-order:count", "a fixed group with an out-of-order count", GOOD_GATE)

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
    modes.add_argument("--check-live", action="store_true",
                       help="check the live 38-GROUPS.md named by GBB_PHASE38_GROUPS (skips when unset)")
    modes.add_argument("--self-test", action="store_true")
    parser.add_argument("--sweep", metavar="PATH",
                        help="committed first-sweep.json whose phase38_gate pins the rank order")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if args.check_live:
            doc = os.environ.get("GBB_PHASE38_GROUPS")
            if not doc:
                print("phase38-groups live skip (GBB_PHASE38_GROUPS unset)")
                return 0
            if not os.path.isfile(doc):
                print("phase38-groups live skip (missing %s)" % doc)
                return 0
            args.check = doc
            sweep = ROOT / "tests" / "data" / "compat" / "first-sweep.json"
            if args.sweep is None and sweep.is_file():
                args.sweep = str(sweep)
        gate = None
        if args.sweep:
            try:
                with open(args.sweep, "r", encoding="utf-8") as handle:
                    gate = json.load(handle).get("phase38_gate")
            except ValueError as error:
                print("phase38-groups-invalid: the sweep is not valid JSON: %s" % error,
                      file=sys.stderr)
                return 2
            if not isinstance(gate, dict):
                print("phase38-groups-invalid: the sweep has no phase38_gate record", file=sys.stderr)
                return 2
        with open(args.check, "r", encoding="utf-8") as handle:
            text = handle.read()
        errors, addressed, fixed = check_groups(text, gate)
        for error in errors:
            print("phase38-groups-invalid: %s" % error)
        if errors:
            return 1
        print("phase38-groups pass groups=%d fixed=%d" % (addressed, fixed))
        return 0
    except GroupsError as error:
        print("phase38-groups-malformed: %s" % error, file=sys.stderr)
        return 2
    except OSError as error:
        print("phase38-groups tool-error: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
