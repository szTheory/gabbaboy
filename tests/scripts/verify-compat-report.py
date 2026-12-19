#!/usr/bin/env python3
"""Check the committed compatibility aggregate report and its privacy rules (COMP-02, COMP-06).

The report is an aggregate only: no per-cart rows, filenames, titles, unsalted ROM digests or
absolute paths may cross from the private measurement into the tracked tree. The checker enforces
the schema, the count invariants and the forbidden-content rules, and it never accepts a single
pass/fail in place of the ladder.

Usage:
  verify-compat-report.py --check PATH
  verify-compat-report.py --same PATH_A PATH_B
  verify-compat-report.py --self-test

`--same` is the idempotency check for a second sweep: two reports match only when the corpus date,
corpus digest, cart count, counts and first-fault histogram are equal. The self-test proves a good
report and rejects one named mutant per rule, including the forbidden keys and absolute paths.
"""
import argparse, copy, json, re, sys

SCHEMA = "gabbaboy-compat-report-v1"
RUNGS = ("refused", "admitted", "picture", "changing", "audio", "input",
         "matches-reference", "sustained", "playable")
RUNG_KEYS = {str(index) for index in range(8)}
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
HEX16 = re.compile(r"[0-9a-f]{16}\Z")
REVISION = re.compile(r"[0-9a-f]{40,64}\Z")
FORBIDDEN_KEYS = {"rom_sha256", "path", "paths", "file", "files", "filename", "filenames",
                  "title", "titles"}
FILENAME_KEY = re.compile(r"[^\\/]+\.(?:gb|gbc)\Z", re.IGNORECASE)
CART_ID_KEY = re.compile(r"[0-9a-f]{16}\Z")
# Every object key the schema allows at a fixed level. A dynamic map (the first-fault histogram)
# has no entry here: its keys are class names, validated by `_looks_like_cart_key` instead.
SCHEMA_KEYS = {
    "report": {"schema", "corpus", "build", "ladder", "measurements", "counts",
               "first_fault_histogram", "phase38_gate"},
    "report.corpus": {"date", "digest", "cart_count", "salt_id", "gb_count", "gbc_count"},
    "report.build": {"revision", "core_sha256", "adapter", "dirty"},
    "report.ladder": {"rungs"},
    "report.measurements": {"frame_window", "sample_every", "sustained_frames"},
    "report.counts": {"highest_rung", "passed_rung", "timeout", "reference_unavailable",
                      "playable_pending"},
    "report.counts.highest_rung": RUNG_KEYS,
    "report.counts.passed_rung": RUNG_KEYS,
    "report.phase38_gate": {"dominant_class", "count", "second"},
}


def _looks_like_cart_key(key):
    """A mapping key that names a cart file, a salted cart id or a path is a per-cart row."""
    return bool(FILENAME_KEY.search(key) or CART_ID_KEY.fullmatch(key)
                or "/" in key or "\\" in key)


def _check_keys(value, path, errors):
    """Reject any object key not in the schema at a fixed level."""
    if isinstance(value, dict):
        allowed = SCHEMA_KEYS.get(path)
        for key, item in value.items():
            if isinstance(key, str) and allowed is not None and key not in allowed:
                errors.append("unknown-key:%s.%s" % (path, key))
            _check_keys(item, "%s.%s" % (path, key), errors)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _check_keys(item, "%s[%d]" % (path, index), errors)


class ReportError(Exception):
    pass


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _scan(value, path, errors):
    """Walk the whole document: reject forbidden keys, cart-shaped keys, booleans and paths."""
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                errors.append("non-string-key:%s" % path)
                continue
            lowered = key.lower()
            if lowered in FORBIDDEN_KEYS:
                errors.append("forbidden-key:%s" % lowered)
            if _looks_like_cart_key(key):
                errors.append("forbidden-cart-key:%s" % path)
            if lowered == "passed" and isinstance(item, bool):
                errors.append("boolean-only:passed")
            if lowered == "rungs" and not isinstance(item, (dict, list)):
                errors.append("rungs-not-object")
            _scan(item, "%s.%s" % (path, key), errors)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _scan(item, "%s[%d]" % (path, index), errors)
    elif isinstance(value, str):
        # A report string never legitimately contains a path separator, so reject any embedded
        # absolute path (POSIX, Windows drive or UNC), not only one that starts the string.
        if "/" in value or "\\" in value:
            errors.append("absolute-path:%s" % path)


def _field(mapping, key, label, errors):
    if not isinstance(mapping, dict) or key not in mapping:
        errors.append("missing-%s" % label)
        return None, False
    return mapping[key], True


def check_report(report):
    """Return a list of typed error tokens; an empty list means the report is valid."""
    if not isinstance(report, dict):
        return ["not-an-object"]
    errors = []

    if report.get("schema") != SCHEMA:
        errors.append("missing-schema" if "schema" not in report else "schema-invalid")

    corpus = report.get("corpus")
    if not isinstance(corpus, dict):
        errors.append("missing-corpus" if "corpus" not in report else "corpus-invalid")
        corpus = {}
    date, present = _field(corpus, "date", "corpus.date", errors)
    if present and (not isinstance(date, str) or not date):
        errors.append("corpus.date-invalid")
    digest, present = _field(corpus, "digest", "corpus.digest", errors)
    if present and (not isinstance(digest, str) or not HEX64.fullmatch(digest)):
        errors.append("corpus.digest-invalid")
    cart_count, present = _field(corpus, "cart_count", "corpus.cart_count", errors)
    if present and (not _is_int(cart_count) or cart_count <= 0):
        errors.append("corpus.cart_count-invalid")
    salt_id, present = _field(corpus, "salt_id", "corpus.salt_id", errors)
    if present and (not isinstance(salt_id, str) or not HEX16.fullmatch(salt_id)):
        errors.append("corpus.salt_id-invalid")
    gb_count, gb_present = _field(corpus, "gb_count", "corpus.gb_count", errors)
    if gb_present and (not _is_int(gb_count) or gb_count < 0):
        errors.append("corpus.gb_count-invalid")
    gbc_count, gbc_present = _field(corpus, "gbc_count", "corpus.gbc_count", errors)
    if gbc_present and (not _is_int(gbc_count) or gbc_count < 0):
        errors.append("corpus.gbc_count-invalid")
    if (_is_int(gb_count) and _is_int(gbc_count) and _is_int(cart_count)
            and gb_count + gbc_count != cart_count):
        errors.append("invariant-gbc")

    build = report.get("build")
    if not isinstance(build, dict):
        errors.append("missing-build" if "build" not in report else "build-invalid")
        build = {}
    revision, present = _field(build, "revision", "build.revision", errors)
    if present and (not isinstance(revision, str) or not REVISION.fullmatch(revision)):
        errors.append("build.revision-invalid")
    core_sha256, present = _field(build, "core_sha256", "build.core_sha256", errors)
    if present and (not isinstance(core_sha256, str) or not HEX64.fullmatch(core_sha256)):
        errors.append("build.core_sha256-invalid")
    adapter, present = _field(build, "adapter", "build.adapter", errors)
    if present and (not isinstance(adapter, str) or not adapter):
        errors.append("build.adapter-invalid")
    dirty, present = _field(build, "dirty", "build.dirty", errors)
    if present and not isinstance(dirty, bool):
        errors.append("build.dirty-invalid")

    ladder = report.get("ladder")
    if not isinstance(ladder, dict):
        errors.append("missing-ladder" if "ladder" not in report else "ladder-invalid")
        ladder = {}
    rungs, present = _field(ladder, "rungs", "ladder.rungs", errors)
    if present and rungs != list(RUNGS):
        errors.append("ladder.rungs-invalid")

    measurements = report.get("measurements")
    if not isinstance(measurements, dict):
        errors.append("missing-measurements" if "measurements" not in report
                      else "measurements-invalid")
        measurements = {}
    for key in ("frame_window", "sample_every", "sustained_frames"):
        value, present = _field(measurements, key, "measurements.%s" % key, errors)
        if present and (not _is_int(value) or value <= 0):
            errors.append("measurements.%s-invalid" % key)

    counts = report.get("counts")
    if not isinstance(counts, dict):
        errors.append("missing-counts" if "counts" not in report else "counts-invalid")
        counts = {}
    highest, highest_present = _field(counts, "highest_rung", "counts.highest_rung", errors)
    valid_highest = (highest_present and isinstance(highest, dict)
                     and set(highest) == RUNG_KEYS
                     and all(_is_int(value) and value >= 0 for value in highest.values()))
    if highest_present and not valid_highest:
        errors.append("counts.highest_rung-invalid")
    passed, passed_present = _field(counts, "passed_rung", "counts.passed_rung", errors)
    valid_passed = (passed_present and isinstance(passed, dict)
                    and set(passed) == RUNG_KEYS
                    and all(_is_int(value) and value >= 0 for value in passed.values()))
    if passed_present and not valid_passed:
        errors.append("counts.passed_rung-invalid")
    timeout, present = _field(counts, "timeout", "counts.timeout", errors)
    if present and (not _is_int(timeout) or timeout < 0):
        errors.append("counts.timeout-invalid")
    reference_unavailable, ref_present = _field(
        counts, "reference_unavailable", "counts.reference_unavailable", errors)
    if ref_present and (not _is_int(reference_unavailable) or reference_unavailable < 0):
        errors.append("counts.reference_unavailable-invalid")
    playable_pending, playable_present = _field(
        counts, "playable_pending", "counts.playable_pending", errors)
    if playable_present and (not _is_int(playable_pending) or playable_pending < 0):
        errors.append("counts.playable_pending-invalid")

    histogram = report.get("first_fault_histogram")
    valid_histogram = isinstance(histogram, dict)
    if not valid_histogram:
        errors.append("missing-first_fault_histogram" if "first_fault_histogram" not in report
                      else "first_fault_histogram-invalid")
        histogram = {}
    else:
        for key, value in histogram.items():
            if not isinstance(key, str) or not key:
                errors.append("first_fault_histogram-key-invalid")
            if not _is_int(value) or value < 0:
                errors.append("first_fault_histogram-value-invalid")

    gate = report.get("phase38_gate")
    if not isinstance(gate, dict):
        errors.append("missing-phase38_gate" if "phase38_gate" not in report
                      else "phase38_gate-invalid")
        gate = {}
    dominant, dominant_present = _field(gate, "dominant_class", "phase38_gate.dominant_class",
                                        errors)
    if dominant_present and dominant is not None and (
            not isinstance(dominant, str) or not dominant):
        errors.append("phase38_gate.dominant_class-invalid")
    gate_count, gate_present = _field(gate, "count", "phase38_gate.count", errors)
    if gate_present and (not _is_int(gate_count) or gate_count < 0):
        errors.append("phase38_gate.count-invalid")
    second, second_present = _field(gate, "second", "phase38_gate.second", errors)
    if second_present and second is not None and (not isinstance(second, str) or not second):
        errors.append("phase38_gate.second-invalid")

    if valid_highest and valid_passed and _is_int(timeout) and _is_int(cart_count):
        if sum(highest.values()) + timeout != cart_count:
            errors.append("invariant-highest")
        if passed["0"] != highest["0"]:
            errors.append("invariant-passed0")
        for index in range(1, 8):
            expected = sum(highest[str(m)] for m in range(index, 8))
            if index == 6:
                if not _is_int(reference_unavailable):
                    continue
                expected -= reference_unavailable
            if passed[str(index)] != expected:
                errors.append("invariant-passed%d" % index)
    if valid_highest and _is_int(reference_unavailable):
        if reference_unavailable > highest["7"]:
            errors.append("invariant-reference")
    if _is_int(playable_pending) and _is_int(cart_count) and playable_pending != cart_count:
        errors.append("invariant-playable")
    if valid_histogram and _is_int(cart_count):
        if sum(histogram.values()) > cart_count:
            errors.append("invariant-histogram")
    if _is_int(gate_count) and _is_int(cart_count) and gate_count > cart_count:
        errors.append("invariant-phase38-count")
    if _is_int(gate_count):
        if gate_count == 0 and dominant is not None:
            errors.append("invariant-phase38-dominant")
        if gate_count > 0 and not dominant:
            errors.append("invariant-phase38-dominant")

    _check_keys(report, "report", errors)
    _scan(report, "report", errors)
    return errors


def _get(report, path):
    value = report
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


SAME_FIELDS = ("corpus.date", "corpus.digest", "corpus.cart_count", "counts",
               "first_fault_histogram")


def same_report(left, right):
    """Return [] only when both reports are valid and the five idempotency fields match."""
    errors = check_report(left) + check_report(right)
    if errors:
        return errors
    if any(_get(left, path) != _get(right, path) for path in SAME_FIELDS):
        return ["same-mismatch"]
    return []


def _good_report():
    return {
        "schema": SCHEMA,
        "corpus": {"date": "2026-12-19", "digest": "a" * 64, "cart_count": 4,
                   "salt_id": "b" * 16, "gb_count": 2, "gbc_count": 2},
        "build": {"revision": "c" * 40, "core_sha256": "d" * 64, "adapter": "test",
                  "dirty": False},
        "ladder": {"rungs": list(RUNGS)},
        "measurements": {"frame_window": 600, "sample_every": 15, "sustained_frames": 10751},
        "counts": {
            "highest_rung": {"0": 1, "1": 0, "2": 0, "3": 0, "4": 0, "5": 0, "6": 0, "7": 3},
            "passed_rung": {"0": 1, "1": 3, "2": 3, "3": 3, "4": 3, "5": 3, "6": 3, "7": 3},
            "timeout": 0,
            "reference_unavailable": 0,
            "playable_pending": 4,
        },
        "first_fault_histogram": {"refusal:invalid-rom": 1, "frozen@120": 0},
        "phase38_gate": {"dominant_class": "refusal:invalid-rom", "count": 1, "second": None},
    }


GOOD = _good_report()


def _mutant():
    return copy.deepcopy(GOOD)


def _mutants():
    """(expected token, mutant report) for one mutant per schema, invariant and privacy rule."""
    def variant():
        return _mutant()

    item = variant()
    del item["schema"]
    yield "missing-schema", item
    item = variant()
    item["schema"] = "gabbaboy-compat-report-v2"
    yield "schema-invalid", item

    item = variant()
    del item["corpus"]["date"]
    yield "missing-corpus.date", item
    item = variant()
    del item["corpus"]["digest"]
    yield "missing-corpus.digest", item
    item = variant()
    item["corpus"]["digest"] = "not-a-digest"
    yield "corpus.digest-invalid", item
    item = variant()
    item["corpus"]["cart_count"] = 0
    yield "corpus.cart_count-invalid", item
    item = variant()
    del item["corpus"]["salt_id"]
    yield "missing-corpus.salt_id", item
    item = variant()
    item["corpus"]["salt_id"] = "short"
    yield "corpus.salt_id-invalid", item
    item = variant()
    del item["corpus"]["gb_count"]
    yield "missing-corpus.gb_count", item
    item = variant()
    item["corpus"]["gbc_count"] = -1
    yield "corpus.gbc_count-invalid", item
    item = variant()
    item["corpus"]["gb_count"] = 1
    yield "invariant-gbc", item

    item = variant()
    del item["build"]["revision"]
    yield "missing-build.revision", item
    item = variant()
    item["build"]["revision"] = "abc"
    yield "build.revision-invalid", item
    item = variant()
    del item["build"]["core_sha256"]
    yield "missing-build.core_sha256", item
    item = variant()
    item["build"]["core_sha256"] = "0" * 63
    yield "build.core_sha256-invalid", item
    item = variant()
    del item["build"]["adapter"]
    yield "missing-build.adapter", item
    item = variant()
    del item["build"]["dirty"]
    yield "missing-build.dirty", item
    item = variant()
    item["build"]["dirty"] = "no"
    yield "build.dirty-invalid", item

    item = variant()
    item["ladder"]["rungs"] = list(RUNGS[:-1])
    yield "ladder.rungs-invalid", item

    item = variant()
    del item["measurements"]["frame_window"]
    yield "missing-measurements.frame_window", item
    item = variant()
    del item["measurements"]["sample_every"]
    yield "missing-measurements.sample_every", item
    item = variant()
    del item["measurements"]["sustained_frames"]
    yield "missing-measurements.sustained_frames", item

    item = variant()
    del item["counts"]["highest_rung"]
    yield "missing-counts.highest_rung", item
    item = variant()
    del item["counts"]["highest_rung"]["7"]
    yield "counts.highest_rung-invalid", item
    item = variant()
    item["counts"]["highest_rung"]["8"] = 0
    yield "counts.highest_rung-invalid", item
    item = variant()
    del item["counts"]["passed_rung"]["7"]
    yield "counts.passed_rung-invalid", item
    item = variant()
    del item["counts"]["timeout"]
    yield "missing-counts.timeout", item
    item = variant()
    del item["counts"]["reference_unavailable"]
    yield "missing-counts.reference_unavailable", item
    item = variant()
    del item["counts"]["playable_pending"]
    yield "missing-counts.playable_pending", item

    item = variant()
    item["counts"]["timeout"] = 1
    yield "invariant-highest", item
    item = variant()
    item["counts"]["passed_rung"]["0"] = 0
    yield "invariant-passed0", item
    item = variant()
    item["counts"]["passed_rung"]["3"] = 2
    yield "invariant-passed3", item
    item = variant()
    item["counts"]["reference_unavailable"] = 1
    yield "invariant-passed6", item
    item = variant()
    item["counts"]["highest_rung"] = {"0": 1, "1": 0, "2": 0, "3": 0, "4": 0, "5": 0,
                                      "6": 0, "7": 0}
    item["counts"]["timeout"] = 3
    item["counts"]["reference_unavailable"] = 1
    yield "invariant-reference", item
    item = variant()
    item["counts"]["playable_pending"] = 3
    yield "invariant-playable", item

    item = variant()
    del item["first_fault_histogram"]
    yield "missing-first_fault_histogram", item
    item = variant()
    item["first_fault_histogram"]["frozen@120"] = 99
    yield "invariant-histogram", item

    item = variant()
    del item["phase38_gate"]
    yield "missing-phase38_gate", item
    item = variant()
    del item["phase38_gate"]["dominant_class"]
    yield "missing-phase38_gate.dominant_class", item
    item = variant()
    del item["phase38_gate"]["count"]
    yield "missing-phase38_gate.count", item
    item = variant()
    del item["phase38_gate"]["second"]
    yield "missing-phase38_gate.second", item
    item = variant()
    item["phase38_gate"]["count"] = 9
    yield "invariant-phase38-count", item

    item = variant()
    item["rom_sha256"] = "e" * 64
    yield "forbidden-key:rom_sha256", item
    item = variant()
    item["corpus"]["path"] = "private-cart.gb"
    yield "forbidden-key:path", item
    item = variant()
    item["corpus"]["filename"] = "private-cart.gb"
    yield "forbidden-key:filename", item
    item = variant()
    item["corpus"]["title"] = "A private title"
    yield "forbidden-key:title", item
    item = variant()
    item["build"]["adapter"] = "/usr/local/core.so"
    yield "absolute-path", item
    item = variant()
    item["build"]["adapter"] = "C:\\cores\\gabbaboy.dll"
    yield "absolute-path", item
    item = variant()
    item["passed"] = True
    yield "boolean-only:passed", item
    item = variant()
    item["counts"]["rungs"] = True
    yield "rungs-not-object", item

    # A per-cart row can hide behind a schema-unknown key, a mapping keyed by filenames or cart
    # ids, or an absolute path embedded inside an otherwise innocent string.
    item = variant()
    item["corpus"]["cart_path"] = "Private Title.gb"
    yield "unknown-key:report.corpus.cart_path", item
    item = variant()
    item["carts"] = {"Tetris (World).gb": 191, "Private Title.gbc": 3}
    yield "unknown-key:report.carts", item
    item = variant()
    item["phase38_gate"]["dominant_class"] = "fatal:error at /home/deck/x"
    yield "absolute-path:report.phase38_gate.dominant_class", item
    item = variant()
    item["build"]["adapter"] = "prefix C:\\cores\\x.dll"
    yield "absolute-path:report.build.adapter", item
    item = variant()
    item["first_fault_histogram"]["0123456789abcdef"] = 1
    yield "forbidden-cart-key:report.first_fault_histogram", item


def self_test():
    controls = 0

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    try:
        require(not check_report(GOOD), "the good report was rejected: %s" % check_report(GOOD))
        require(check_report(True) == ["not-an-object"], "a boolean-only report was accepted")
        for expected, mutant in _mutants():
            errors = check_report(mutant)
            require(any(error.startswith(expected) for error in errors),
                    "mutant %r not rejected: %s" % (expected, errors))
        require(not same_report(copy.deepcopy(GOOD), copy.deepcopy(GOOD)),
                "equal reports did not match")
        changed = copy.deepcopy(GOOD)
        changed["counts"]["highest_rung"] = {"0": 1, "1": 0, "2": 0, "3": 0, "4": 0,
                                             "5": 0, "6": 1, "7": 2}
        changed["counts"]["passed_rung"] = {"0": 1, "1": 3, "2": 3, "3": 3, "4": 3,
                                            "5": 3, "6": 3, "7": 2}
        require(any(error.startswith("same-mismatch") for error in same_report(GOOD, changed)),
                "a counts mismatch did not fail --same")
        changed = copy.deepcopy(GOOD)
        changed["first_fault_histogram"]["frozen@120"] = 1
        require(any(error.startswith("same-mismatch") for error in same_report(GOOD, changed)),
                "a histogram mismatch did not fail --same")
        changed = copy.deepcopy(GOOD)
        changed["corpus"]["date"] = "2026-12-20"
        require(any(error.startswith("same-mismatch") for error in same_report(GOOD, changed)),
                "a corpus date mismatch did not fail --same")
        changed = copy.deepcopy(GOOD)
        changed["schema"] = "wrong"
        require(any(error.startswith("schema-invalid") for error in same_report(GOOD, changed)),
                "--same accepted an invalid report")
    except AssertionError as error:
        print("compat-report self-test FAIL %s" % error)
        return 1
    print("compat-report self-test pass controls=%d" % controls)
    return 0


def _load(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", metavar="PATH")
    modes.add_argument("--same", nargs=2, metavar=("PATH_A", "PATH_B"))
    modes.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if args.same:
            left, right = (_load(path) for path in args.same)
            errors = same_report(left, right)
            for error in errors:
                print("compat-report-invalid: %s" % error)
            if errors:
                return 1
            print("compat-report same pass")
            return 0
        report = _load(args.check)
        errors = check_report(report)
        for error in errors:
            print("compat-report-invalid: %s" % error)
        if errors:
            return 1
        print("compat-report pass carts=%d" % report["corpus"]["cart_count"])
        return 0
    except (OSError, ValueError) as error:
        print("compat-report tool-error: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
