#!/usr/bin/env python3
"""Check that docs/compatibility.md is an honest projection of the committed aggregate (REL-01).

The published statement may quote only the committed aggregate `tests/data/compat/first-sweep.json`.
This checker reads that aggregate and requires the document to match it exactly: the corpus date and
size, the build revision and core digest prefixes, every highest/passed rung count, the first-fault
histogram and its arithmetic invariant. It also requires the four honesty labels, a working link to
the method document, and the deferred-sweep trigger and the exact `--same` command. Finally it
rejects a percentage, a hardware-parity or Gambatte-equivalence claim, an "all resolved" claim, a
boolean pass claim, a claim that the sustained carts are playable, and every private identifier
(cart filename, home path, corpus path, `rom_sha256`, `title:`, an unsalted 64-hex digest, the salt).

Usage:
  verify-compatibility-statement.py --check PATH
  verify-compatibility-statement.py --self-test

`--check` prints `compatibility-statement pass carts=<corpus cart_count>`; the self-test accepts a
positive twin and rejects one named mutant per rule. Both run under `python3 -I`.
"""
import argparse
import json
import pathlib
import posixpath
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
AGGREGATE = ROOT / "tests" / "data" / "compat" / "first-sweep.json"

LABELS = (
    ("sample-not-percentage",
     "a sample of a fixed private corpus, not a compatibility percentage"),
    ("not-hardware", "not a hardware-accuracy claim"),
    ("not-equivalence", "not an equivalence with any other emulator, including Gambatte"),
    ("not-all-resolved",
     "does not claim that all freezes, audio faults, or latency issues are resolved"),
)
TRIGGER = ("one-minute load average stays below 4.0 for three consecutive one-minute samples")
COMMAND = ("python3 -I tests/scripts/verify-compat-report.py --same "
           "tests/data/compat/first-sweep.json <temp>")
METHOD_TARGET = "docs/compat-measurement.md"

# The nine-rung pass conditions, quoted verbatim from docs/compat-measurement.md.
PASS_CONDITIONS = (
    "`retro_load_game` false; the cause comes from the header and the refusal log",
    "load ok and the execution mode is known",
    "a sampled frame in the 600-frame window has at least 2 distinct RGB triples",
    "at least 3 distinct frame digests and the last sample differs from the first",
    "each channel peaks at 2048 or more and at least 4800 adjacent samples change by 8 LSB or more",
    "a button pressed from the saved state changes the picture against idling from the same state",
    "the 20x18 fingerprint distance to a reference core is at most 12; no reference means `skip`",
    "10,751 further unpaced frames (three minutes), no fatal stop, wall ratio at most 1.0",
    "owner spot-check on a sample; never automated",
)
# A fixed group must carry the authored-cart control named here.
FIXED_GROUPS = {
    "silent_audio": "compat_audio_controls",
    "no_input_response": "compat_input_controls",
}
PARKED_GROUPS = ("refusal:unsupported-cartridge", "frozen", "slow", "timeout")
PARKED_DATE = "2026-12-19"

LINK = re.compile(r"!?\[([^\]]*)\]\(\s*(?:<([^>]+)>|([^\s)]+))(?:\s+[^)]*)?\)")
HEX64 = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
CART_FILE_RE = re.compile(r"[^\s/\\|]+\.(?:gb|gbc)\b", re.IGNORECASE)
HOME_PATH_RE = re.compile(r"(?:^|[\s(`|])/(?:Users|home)/")
CORPUS_PATH_RE = re.compile(r"[/\\]corpus\b|\bcorpus_dir\b", re.IGNORECASE)
ROM_SHA_RE = re.compile(r"\brom_sha256\b")
TITLE_RE = re.compile(r'\btitle\s*[:=]|"title"', re.IGNORECASE)

FORBIDDEN_CLAIMS = (
    ("hardware-parity", ("hardware-accurate", "hardware accurate", "hardware parity")),
    ("gambatte-equivalence", ("equivalent to gambatte", "matches gambatte")),
    ("all-resolved", ("all freezes resolved", "all audio faults resolved",
                      "all latency issues resolved")),
    ("fully-compatible", ("fully compatible",)),
)
SUSTAINED_PLAYABLE = ("15 playable", "all 15 playable", "the sustained carts are playable")


class StatementError(Exception):
    """A document that cannot be parsed as the expected statement shape."""


def _cells(line):
    line = line.strip()
    if not line.startswith("|"):
        return None
    return [cell.strip() for cell in line.strip("|").split("|")]


def _table(text, required):
    """Return the rows of the table whose header carries every required column, or None."""
    lines = text.splitlines()
    for start, line in enumerate(lines):
        header = _cells(line)
        if header is None:
            continue
        lowered = [cell.lower() for cell in header]
        if not all(column.lower() in lowered for column in required):
            continue
        index = {column.lower(): lowered.index(column.lower()) for column in required}
        rows = []
        for following in lines[start + 1:]:
            row = _cells(following)
            if row is None:
                break
            if all(set(cell) <= set("-: ") for cell in row):
                continue
            rows.append({column: row[index[column.lower()]] for column in required})
        return rows
    return None


def _rung_errors(text, aggregate, errors):
    rows = _table(text, ("Rung", "Name", "Highest rung", "Passed rung"))
    if rows is None:
        errors.append("count-mismatch:rung-table")
        return
    highest = aggregate["counts"]["highest_rung"]
    passed = aggregate["counts"]["passed_rung"]
    rungs = aggregate["ladder"]["rungs"]
    seen = set()
    for row in rows:
        key = row["Rung"].strip()
        if not key.isdigit() or int(key) > 7:
            errors.append("count-mismatch:rung:%s" % key)
            continue
        index = int(key)
        seen.add(str(index))
        if row["Name"].strip().strip("`") != rungs[index]:
            errors.append("count-mismatch:name:%d" % index)
        try:
            actual_highest = int(row["Highest rung"])
        except ValueError:
            errors.append("count-mismatch:highest:%d" % index)
        else:
            if actual_highest != highest[str(index)]:
                errors.append("count-mismatch:highest:%d" % index)
        try:
            actual_passed = int(row["Passed rung"])
        except ValueError:
            errors.append("count-mismatch:passed:%d" % index)
        else:
            if actual_passed != passed[str(index)]:
                errors.append("count-mismatch:passed:%d" % index)
    for index in range(8):
        if str(index) not in seen:
            errors.append("count-mismatch:missing-rung:%d" % index)


def _ladder_errors(text, aggregate, errors):
    rows = _table(text, ("Rung", "Name", "Pass condition"))
    if rows is None:
        errors.append("ladder-missing")
        return
    rungs = aggregate["ladder"]["rungs"]
    seen = set()
    for row in rows:
        key = row["Rung"].strip()
        if not key.isdigit() or int(key) > 8:
            errors.append("ladder-rung:%s" % key)
            continue
        index = int(key)
        seen.add(index)
        if row["Name"].strip().strip("`") != rungs[index]:
            errors.append("ladder-name:%d" % index)
        if row["Pass condition"].strip() != PASS_CONDITIONS[index]:
            errors.append("ladder-pass-condition:%d" % index)
    for index in range(9):
        if index not in seen:
            errors.append("ladder-missing-rung:%d" % index)


def _group_errors(text, aggregate, errors):
    rows = _table(text, ("Group", "Histogram count", "Outcome", "Evidence", "Dated reason"))
    if rows is None:
        errors.append("group-missing")
        return
    histogram = aggregate["first_fault_histogram"]
    slow_total = sum(count for name, count in histogram.items() if name.startswith("slow:"))
    timeout = aggregate["counts"]["timeout"]
    by_group = {row["Group"].strip().strip("`"): row for row in rows}
    for group, control in FIXED_GROUPS.items():
        row = by_group.get(group)
        if row is None:
            errors.append("group-fixed-missing:%s" % group)
            continue
        if row["Outcome"].strip().lower() not in ("fix", "fixed"):
            errors.append("group-outcome:%s" % group)
        if control not in row["Evidence"]:
            errors.append("group-fixed-evidence:%s" % group)
    for group in PARKED_GROUPS:
        row = by_group.get(group)
        if row is None:
            errors.append("group-parked-missing:%s" % group)
            continue
        if row["Outcome"].strip().lower() != "parked":
            errors.append("group-outcome:%s" % group)
        if not row["Dated reason"].strip().startswith(PARKED_DATE):
            errors.append("group-parked-reason:%s" % group)
    for group, row in by_group.items():
        if group == "slow":
            expected = slow_total
        elif group == "timeout":
            expected = timeout
        else:
            expected = histogram.get(group)
        if expected is None:
            errors.append("group-unknown:%s" % group)
            continue
        try:
            actual = int(row["Histogram count"])
        except ValueError:
            errors.append("group-count:%s" % group)
            continue
        if actual != expected:
            errors.append("group-count:%s" % group)


def _histogram_errors(text, aggregate, errors):
    rows = _table(text, ("First-fault class", "Carts"))
    if rows is None:
        errors.append("count-mismatch:histogram-table")
        return
    histogram = aggregate["first_fault_histogram"]
    seen = {}
    for row in rows:
        name = row["First-fault class"].strip().strip("`")
        try:
            seen[name] = int(row["Carts"])
        except ValueError:
            errors.append("count-mismatch:histogram:%s" % name)
    for name, count in histogram.items():
        if seen.get(name) != count:
            errors.append("count-mismatch:histogram:%s" % name)
    for name in seen:
        if name not in histogram:
            errors.append("count-mismatch:histogram:%s" % name)
    total = sum(histogram.values())
    reference = aggregate["counts"]["reference_unavailable"]
    timeout = aggregate["counts"]["timeout"]
    cart_count = aggregate["corpus"]["cart_count"]
    invariant = "%d + %d + %d = %d" % (total, reference, timeout, cart_count)
    if invariant not in text:
        errors.append("count-mismatch:histogram-invariant")


def _identity_errors(text, aggregate, errors):
    corpus = aggregate["corpus"]
    build = aggregate["build"]
    if corpus["date"] not in text:
        errors.append("count-mismatch:corpus-date")
    if "%d carts" % corpus["cart_count"] not in text:
        errors.append("count-mismatch:cart-count")
    if "%d Game Boy" % corpus["gb_count"] not in text:
        errors.append("count-mismatch:gb-count")
    if "%d Game Boy Color" % corpus["gbc_count"] not in text:
        errors.append("count-mismatch:gbc-count")
    if build["revision"][:8] not in text:
        errors.append("count-mismatch:build-revision")
    if build["core_sha256"][:8] not in text:
        errors.append("count-mismatch:core-digest")


def _label_errors(text, errors):
    for name, sentence in LABELS:
        if sentence not in text:
            errors.append("label-missing:%s" % name)


def _relative_source(source):
    """Return the document path relative to the repository root, for link resolution."""
    path = pathlib.Path(source)
    if not path.is_absolute():
        return posixpath.normpath(path.as_posix())
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except (OSError, ValueError):
        return path.as_posix()


def _method_link_errors(text, source, errors):
    source = _relative_source(source)
    for match in LINK.finditer(text):
        target = match.group(2) or match.group(3)
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(source), target))
        if resolved == METHOD_TARGET:
            return
    errors.append("method-link-missing")


def _deferred_errors(text, errors):
    if TRIGGER not in text:
        errors.append("deferred-trigger-missing")
    if COMMAND not in text:
        errors.append("deferred-command-missing")


def _claim_errors(text, errors):
    lowered = text.lower()
    if "%" in text:
        errors.append("forbidden-claim:percentage")
    if re.search(r"\bplays\s+\d+(?:\.\d+)?\s*%", lowered):
        errors.append("forbidden-claim:plays-percent")
    for name, tokens in FORBIDDEN_CLAIMS:
        if any(token in lowered for token in tokens):
            errors.append("forbidden-claim:%s" % name)
    if "42/42" in text:
        errors.append("boolean-pass-claim")
    if any(token in lowered for token in SUSTAINED_PLAYABLE):
        errors.append("sustained-playable-claim")


def _privacy_errors(text, aggregate, errors):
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
    salt = aggregate["corpus"]["salt_id"]
    if salt and salt in text:
        errors.append("privacy-salt")
    allowed = {aggregate["build"]["core_sha256"], aggregate["corpus"]["digest"]}
    for token in HEX64.findall(text):
        if token not in allowed:
            errors.append("privacy-digest")


def check_statement(text, aggregate, source="docs/compatibility.md"):
    """Return a list of typed error tokens; an empty list means the statement is honest."""
    errors = []
    _identity_errors(text, aggregate, errors)
    _ladder_errors(text, aggregate, errors)
    _rung_errors(text, aggregate, errors)
    _histogram_errors(text, aggregate, errors)
    _group_errors(text, aggregate, errors)
    _label_errors(text, errors)
    _method_link_errors(text, source, errors)
    _deferred_errors(text, errors)
    _claim_errors(text, errors)
    _privacy_errors(text, aggregate, errors)
    return errors


def _good_statement(aggregate):
    highest = aggregate["counts"]["highest_rung"]
    passed = aggregate["counts"]["passed_rung"]
    rungs = aggregate["ladder"]["rungs"]
    rows = "\n".join(
        "| %d | %s | %d | %d |" % (index, rungs[index], highest[str(index)], passed[str(index)])
        for index in range(8))
    histogram = aggregate["first_fault_histogram"]
    hist_rows = "\n".join("| %s | %d |" % (name, count) for name, count in histogram.items())
    ladder_rows = "\n".join(
        "| %d | %s | %s |" % (index, rungs[index], PASS_CONDITIONS[index])
        for index in range(9))
    slow_total = sum(count for name, count in histogram.items() if name.startswith("slow:"))
    group_counts = {
        "silent_audio": histogram.get("silent_audio", 0),
        "no_input_response": histogram.get("no_input_response", 0),
        "refusal:unsupported-cartridge": histogram.get("refusal:unsupported-cartridge", 0),
        "frozen": histogram.get("frozen", 0),
        "slow": slow_total,
        "timeout": aggregate["counts"]["timeout"],
    }
    group_rows = "\n".join((
        "| silent_audio | %d | fix | `compat_audio_controls` (authored late-DAC pulse, wave and "
        "noise carts fail rung 4 before the fix and pass after) plus `audio_late_dac_enable` | - |"
        % group_counts["silent_audio"],
        "| no_input_response | %d | fix | `compat_input_controls` (an authored eight-button probe "
        "cart records the press in SRAM; an authored B-only cart fails the three-button list and "
        "passes the eight-button list) | - |" % group_counts["no_input_response"],
        "| refusal:unsupported-cartridge | %d | parked | - | %s: no real cart has been shown to "
        "move a rung, so the mapper row stays out |"
        % (group_counts["refusal:unsupported-cartridge"], PARKED_DATE),
        "| frozen | %d | parked | - | %s: no root cause is named by the histogram; the picture "
        "stops changing, so this is parked rather than fixed speculatively |"
        % (group_counts["frozen"], PARKED_DATE),
        "| slow | %d | parked | - | %s: waits on the owner-directed quiet-window rerun; the first "
        "sweep ran on an oversubscribed host, so the ten slow singleton entries may be "
        "environmental |" % (group_counts["slow"], PARKED_DATE),
        "| timeout | %d | parked | - | %s: re-observe the timeout on the next valid sweep rather "
        "than fix it speculatively |" % (group_counts["timeout"], PARKED_DATE),
    ))
    total = sum(histogram.values())
    corpus = aggregate["corpus"]
    build = aggregate["build"]
    return (
        "# Compatibility statement\n\n"
        "This is a sample of a fixed private corpus, not a compatibility percentage. It records what\n"
        "the committed aggregate says about a fixed, dated set of cartridges and claims nothing more.\n\n"
        "## Corpus and build\n\n"
        "- Corpus date: %s\n"
        "- Corpus size: %d carts (%d Game Boy, %d Game Boy Color)\n"
        "- Build revision: %s\n"
        "- Core SHA-256: %s\n\n"
        "These counts were measured before the Phase 38 APU and frame-boundary fixes. The current\n"
        "core is expected to do better on the two fixed groups, but that improvement is not yet\n"
        "measured on the private corpus.\n\n"
        "## The ladder\n\n"
        "| Rung | Name | Pass condition |\n"
        "|---:|---|---|\n%s\n\n"
        "## Rung counts\n\n"
        "| Rung | Name | Highest rung | Passed rung |\n"
        "|---:|---|---:|---:|\n%s\n\n"
        "`highest_rung` is the highest rung each cart reached. `passed_rung` is cumulative, so every\n"
        "cart that passed a higher rung also counts at each lower rung.\n\n"
        "## First-fault histogram\n\n"
        "| First-fault class | Carts |\n|---|---:|\n%s\n\n"
        "The histogram has %d carts with a first fault; %d carts reached `sustained` with no\n"
        "reference core (rung 6 skipped) and %d timed out, so %d + %d + %d = %d.\n\n"
        "## Fixed and parked groups\n\n"
        "| Group | Histogram count | Outcome | Evidence | Dated reason |\n"
        "|---|---:|---|---|---|\n%s\n\n"
        "## What this does not establish\n\n"
        "- This is not a hardware-accuracy claim.\n"
        "- This is not an equivalence with any other emulator, including Gambatte.\n"
        "- This statement does not claim that all freezes, audio faults, or latency issues are resolved.\n\n"
        "## Method\n\n"
        "The [compatibility measurement method](compat-measurement.md) defines the nine-rung ladder\n"
        "and the aggregate schema. The committed aggregate is `tests/data/compat/first-sweep.json`.\n\n"
        "## Deferred final sweep\n\n"
        "The final real-corpus sweep at the final head is deferred. It runs when the host's\n"
        "one-minute load average stays below 4.0 for three consecutive one-minute samples, then\n"
        "compares the committed aggregate with the new one:\n\n"
        "```bash\n"
        "python3 -I tests/scripts/verify-compat-report.py --same tests/data/compat/first-sweep.json <temp>\n"
        "```\n\n"
        "When the sweep runs, this statement is regenerated from the new aggregate and the pre-fix\n"
        "label changes. No final-head count is claimed before then.\n"
    ) % (corpus["date"], corpus["cart_count"], corpus["gb_count"], corpus["gbc_count"],
         build["revision"], build["core_sha256"], ladder_rows, rows, hist_rows, total,
         aggregate["counts"]["reference_unavailable"], aggregate["counts"]["timeout"],
         total, aggregate["counts"]["reference_unavailable"],
         aggregate["counts"]["timeout"], corpus["cart_count"], group_rows)


def self_test(aggregate):
    controls = 0

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    def rejects(text, expected, label):
        nonlocal controls
        errors = check_statement(text, aggregate)
        if not any(error.startswith(expected) for error in errors):
            raise AssertionError("%s not rejected: %s" % (label, errors))
        controls += 1

    good = _good_statement(aggregate)
    try:
        require(not check_statement(good, aggregate),
                "the positive twin was rejected: %s" % check_statement(good, aggregate))

        rejects(good.replace("| 7 | sustained | 15 | 15 |", "| 7 | sustained | 14 | 15 |"),
                "count-mismatch:highest:7", "a changed highest count")
        rejects(good.replace("| 5 | input | 10 | 25 |", "| 5 | input | 10 | 24 |"),
                "count-mismatch:passed:5", "a changed passed count")
        rejects(good.replace("2026-12-19", "an undated corpus"),
                "count-mismatch:corpus-date", "a missing corpus date")
        rejects(good.replace("5f7ddc00", "not-recorded"),
                "count-mismatch:core-digest", "a missing core digest")
        rejects(good.replace("a sample of a fixed private corpus, not a compatibility percentage",
                             "a compatibility figure"),
                "label-missing:sample-not-percentage", "the sample label removed")
        rejects(good.replace("not a hardware-accuracy claim", "a hardware claim"),
                "label-missing:not-hardware", "the hardware label removed")
        rejects(good.replace("not an equivalence with any other emulator, including Gambatte",
                             "an emulator comparison"),
                "label-missing:not-equivalence", "the equivalence label removed")
        rejects(good.replace(
            "does not claim that all freezes, audio faults, or latency issues are resolved",
            "makes no further claim"),
                "label-missing:not-all-resolved", "the all-resolved label removed")

        rejects(good + "\nIt plays 62% of carts.\n", "forbidden-claim:percentage",
                "a percentage")
        rejects(good + "\nThe core is hardware-accurate.\n", "forbidden-claim:hardware-parity",
                "a hardware-parity claim")
        rejects(good + "\nIt is equivalent to Gambatte.\n",
                "forbidden-claim:gambatte-equivalence", "a Gambatte-equivalence claim")
        rejects(good + "\nAll freezes resolved.\n", "forbidden-claim:all-resolved",
                "an all-resolved claim")
        rejects(good + "\nIt is fully compatible.\n", "forbidden-claim:fully-compatible",
                "a fully-compatible claim")
        rejects(good + "\n42/42 carts pass.\n", "boolean-pass-claim", "a 42/42 pass claim")
        rejects(good + "\nThe 15 playable carts are the sample.\n", "sustained-playable-claim",
                "a sustained-playable claim")

        rejects(good.replace(TRIGGER, "when the host is quiet"),
                "deferred-trigger-missing", "the deferred trigger removed")
        rejects(good.replace(COMMAND, "the comparison command"),
                "deferred-command-missing", "the deferred command removed")
        rejects(good.replace("[compatibility measurement method](compat-measurement.md)",
                             "the method document"),
                "method-link-missing", "the method link removed")

        rejects(good + "\nPrivate cart.gb\n", "privacy-filename", "a .gb filename")
        rejects(good + "\n/Users/owner/private\n", "privacy-home-path", "a home path")
        rejects(good + "\n/srv/private/corpus\n", "privacy-corpus-path", "a corpus path")
        rejects(good + "\nrom_sha256: abc\n", "privacy-rom-key", "a rom_sha256 key")
        rejects(good + "\ntitle: Private\n", "privacy-title", "a title key")
        rejects(good + "\n" + "a" * 64 + "\n", "privacy-digest", "an unsalted 64-hex digest")
        rejects(good + "\n" + aggregate["corpus"]["salt_id"] + "\n", "privacy-salt", "the salt")

        rejects(good.replace("| Rung | Name | Pass condition |",
                             "| Rung | Name | Description |"),
                "ladder-missing", "the ladder table header removed")
        rejects(good.replace(PASS_CONDITIONS[4], "audible output"),
                "ladder-pass-condition:4", "a changed ladder pass condition")
        rejects(good.replace("| Group | Histogram count | Outcome | Evidence | Dated reason |",
                             "| Group | Count | Outcome | Evidence | Dated reason |"),
                "group-missing", "the group table header removed")
        rejects(good.replace("compat_audio_controls", "an authored control"),
                "group-fixed-evidence:silent_audio", "a fixed group's evidence removed")
        rejects(good.replace("2026-12-19: no root cause is named by the histogram",
                             "no root cause is named by the histogram"),
                "group-parked-reason:frozen", "a parked group's dated reason removed")
        rejects(good.replace("| silent_audio | 7 |", "| silent_audio | 6 |"),
                "group-count:silent_audio", "a changed group histogram count")
        rejects(good.replace("| silent_audio | 7 | fix |", "| silent_audio | 7 | parked |"),
                "group-outcome:silent_audio", "a fixed group marked parked")
    except AssertionError as error:
        print("compatibility-statement self-test FAIL %s" % error)
        return 1
    print("compatibility-statement self-test pass controls=%d" % controls)
    return 0


def _load(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", metavar="PATH")
    modes.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    try:
        aggregate = _load(AGGREGATE)
    except (OSError, ValueError) as error:
        print("compatibility-statement tool-error: %s" % error, file=sys.stderr)
        return 2
    if args.self_test:
        return self_test(aggregate)
    try:
        with open(args.check, "r", encoding="utf-8") as handle:
            text = handle.read()
    except OSError as error:
        print("compatibility-statement tool-error: %s" % error, file=sys.stderr)
        return 2
    errors = check_statement(text, aggregate, source=args.check)
    for error in errors:
        print("compatibility-statement-invalid: %s" % error)
    if errors:
        return 1
    print("compatibility-statement pass carts=%d" % aggregate["corpus"]["cart_count"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
