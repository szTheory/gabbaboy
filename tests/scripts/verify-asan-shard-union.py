#!/usr/bin/env python3
"""Prove the ASan shard partition equals the remaining CTest inventory (CIQ-05).

tests/expected-tests.txt is the disjoint union of

  shard A   the linux-sanitizers-tests selector, minus the docs/nightly selectors and the
            declared Python-only tests
  shard B   the linux-sanitizers-acceptance selector, minus the nightly-only names and the
            declared Python-only tests
  docs      v02_adoption_docs_controls and phase23_docs_controls_shard_*
  nightly   acceptance_stall_diagnosis, _replay_1 and _replay_2
  declared  the name<TAB>reason rows of tests/asan-python-only-tests.txt

The declared set is re-derived from the configured inventory: a test whose command[0] basename
starts with `python` and no argument names the build directory or a built artifact. A declared row
must have exactly two non-empty tab-separated fields; a blank reason is rejected by name.

The live check reads tests/expected-tests.txt, tests/asan-python-only-tests.txt and
.github/workflows/ci.yml from an immutable --rev commit with `git show`, never the mutable working
tree, and reads the configured inventory from `ctest --show-only=json-v1` on --build-dir. The
selectors are parsed by slicing the two job blocks, with no YAML parser.

Usage:
  verify-asan-shard-union.py --check --rev <commit> --build-dir <dir>
  verify-asan-shard-union.py --self-test
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_FILE = "tests/expected-tests.txt"
DECLARED_FILE = "tests/asan-python-only-tests.txt"
CI_FILE = ".github/workflows/ci.yml"
SHARD_A_JOB = "linux-sanitizers-tests"
SHARD_B_JOB = "linux-sanitizers-acceptance"
CTEST_PREFIX = "ctest --preset phase1-asan --parallel 4"
CTEST_SUFFIX = "--output-on-failure --no-tests=error --output-junit ctest.xml"
LABEL_EXCLUDE = "-LE python-only"
PYTHON_ONLY_CUT = "cut -f1 tests/asan-python-only-tests.txt > build-asan/python-only.txt"
PYTHON_ONLY_GREP = "grep -vFxf build-asan/python-only.txt"
DOCS_RE = re.compile(r"^(v02_adoption_docs_controls|phase23_docs_controls_shard_[0-9]+)$")
NIGHTLY_RE = re.compile(r"^acceptance_stall_diagnosis(_replay_[12])?$")
REPO_ROOT = Path(__file__).resolve().parents[2]


class CheckError(Exception):
    """A rejected live check; the message is the printed diagnostic token."""


def names(text):
    """Return the test names in a one-name-per-line ledger, skipping comments and blanks."""
    return [line for line in text.splitlines() if line and not line.startswith("#")]


def parse_declared(text):
    """Return (rows, errors) for a name<TAB>reason ledger; rows are (name, reason)."""
    rows = []
    errors = []
    seen = set()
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
            errors.append("empty-reason: %s" % name)
            continue
        if name in seen:
            errors.append("duplicate: %s" % name)
            continue
        seen.add(name)
        rows.append((name, reason))
    return rows, errors


def _norm(path):
    """Normalize case and separator direction to one comparable form.

    CTest's `--show-only=json-v1` command list uses forward slashes even on Windows, while
    `os.path.realpath` returns backslashes there. `normcase` lowercases on Windows and maps
    separators to the platform form, so replace any remaining backslashes afterwards; both
    sides then compare as lowercase forward-slash text and `build_dir + "/"` is correct.
    """
    return os.path.normcase(str(path)).replace("\\", "/")


def _references_build(argument, build_dir):
    value = _norm(argument)
    build_dir = _norm(os.path.realpath(build_dir))
    if value == build_dir or value.startswith(build_dir + "/"):
        return True
    build_name = os.path.basename(build_dir)
    for prefix in (build_name, "./" + build_name):
        if value == prefix or value.startswith(prefix + "/"):
            return True
    return False


def _is_fixture_setup(test):
    """Return True when CTest may force this test to run as a fixture setup."""
    for prop in test.get("properties") or []:
        if prop.get("name") == "FIXTURES_SETUP" and prop.get("value"):
            return True
    return False


def derive_declared(tests, build_dir):
    """Return the Python-first names whose command references no build directory or artifact."""
    derived = set()
    for test in tests:
        command = test.get("command") or []
        if not command:
            continue
        if not os.path.basename(str(command[0])).startswith("python"):
            continue
        if any(_references_build(argument, build_dir) for argument in command[1:]):
            continue
        # A fixture setup cannot be dropped by -LE: CTest runs it whenever a dependent
        # test in the shard runs, so declaring it would break the union equation.
        if _is_fixture_setup(test):
            continue
        derived.add(test["name"])
    return derived


def check_declared_subset(declared, expected):
    return ["unknown-declared: %s" % name for name in sorted(set(declared) - set(expected))]


def check_union(expected, shard_a, shard_b, docs, nightly, declared):
    """Return errors for a five-part partition: pairwise disjoint and exactly the expected set."""
    errors = []
    parts = (
        ("shard-a", set(shard_a)),
        ("shard-b", set(shard_b)),
        ("docs-controls", set(docs)),
        ("nightly-only", set(nightly)),
        ("declared", set(declared)),
    )
    for (left_name, left), (right_name, right) in itertools.combinations(parts, 2):
        for name in sorted(left & right):
            errors.append("overlap: %s in %s and %s" % (name, left_name, right_name))
    union = set()
    for _, part in parts:
        union |= part
    for name in sorted(set(expected) - union):
        errors.append("union-missing: %s" % name)
    for name in sorted(union - set(expected)):
        errors.append("union-unknown: %s" % name)
    return errors


def _job_block(ci_text, job_id):
    start = ci_text.find("\n  %s:\n" % job_id)
    if start < 0:
        raise CheckError("asan-shard-union-invalid: job block is missing: %s" % job_id)
    rest = ci_text[start + 1:]
    end = re.search(r"\n  [A-Za-z0-9_.-]+:\n", rest)
    return rest[: end.start()] if end else rest


def _flag_values(line, flag):
    return re.findall(r"%s ('[^']*')" % re.escape(flag), line)


def _unquote(token):
    return token[1:-1]


def _selectors(ci_text):
    """Parse the two shard selectors and require the runtime label exclusion and ledger wiring."""
    shard_a = _job_block(ci_text, SHARD_A_JOB)
    shard_b = _job_block(ci_text, SHARD_B_JOB)

    a_lines = [line.strip() for line in shard_a.splitlines() if line.strip().startswith(CTEST_PREFIX)]
    b_lines = [line.strip() for line in shard_b.splitlines() if line.strip().startswith(CTEST_PREFIX)]
    if len(a_lines) != 1 or len(b_lines) != 1:
        raise CheckError("asan-shard-union-invalid: each shard needs exactly one ctest line")
    a_ctest, b_ctest = a_lines[0], b_lines[0]
    for line in (a_ctest, b_ctest):
        if LABEL_EXCLUDE not in line or not line.endswith(CTEST_SUFFIX):
            raise CheckError("asan-shard-union-invalid: shard ctest line must exclude python-only and keep its suffix")

    a_exclude = _flag_values(a_ctest, "-E")
    if len(a_exclude) != 1:
        raise CheckError("asan-shard-union-invalid: shard A needs exactly one -E selector")
    b_include = _flag_values(b_ctest, "-R")
    b_exclude = _flag_values(b_ctest, "-E")
    if len(b_include) != 1 or len(b_exclude) != 1:
        raise CheckError("asan-shard-union-invalid: shard B needs exactly one -R and one -E selector")

    if PYTHON_ONLY_CUT not in shard_a or PYTHON_ONLY_CUT not in shard_b:
        raise CheckError("asan-shard-union-invalid: each shard must derive the declared first column")

    a_expected = [
        line.strip() for line in shard_a.splitlines()
        if line.strip().startswith("grep ") and line.strip().endswith("> build-asan/expected-shard.txt")
    ]
    b_expected = [
        line.strip() for line in shard_b.splitlines()
        if line.strip().startswith("grep ") and line.strip().endswith("> build-asan/expected-shard.txt")
    ]
    if len(a_expected) != 1 or len(b_expected) != 1:
        raise CheckError("asan-shard-union-invalid: each shard needs one expected-list derivation")
    if PYTHON_ONLY_GREP not in a_expected[0] or PYTHON_ONLY_GREP not in b_expected[0]:
        raise CheckError("asan-shard-union-invalid: expected lists must subtract the declared tests")

    if _flag_values(a_expected[0], "-vE") != a_exclude:
        raise CheckError("asan-shard-union-invalid: shard A expectation and selector disagree")
    if _flag_values(b_expected[0], "-E") != b_include:
        raise CheckError("asan-shard-union-invalid: shard B expectation and selector disagree")
    if _flag_values(b_expected[0], "-vE") != b_exclude:
        raise CheckError("asan-shard-union-invalid: shard B exclusion and selector disagree")

    return (
        re.compile(_unquote(a_exclude[0])),
        re.compile(_unquote(b_include[0])),
        re.compile(_unquote(b_exclude[0])),
    )


def resolve_commit(root, revision):
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", "%s^{commit}" % revision],
        cwd=root, capture_output=True, text=True, check=False, timeout=15,
    )
    commit = result.stdout.strip()
    if result.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40,64}", commit):
        raise CheckError("asan-shard-union-invalid: revision is not an immutable commit: %s" % revision)
    return commit


def git_show(root, commit, path):
    result = subprocess.run(
        ["git", "show", "%s:%s" % (commit, path)],
        cwd=root, capture_output=True, check=False, timeout=15,
    )
    if result.returncode != 0:
        raise CheckError("asan-shard-union-invalid: immutable source is unavailable: %s:%s" % (commit, path))
    return result.stdout.decode("utf-8")


def configured_inventory(build_dir):
    result = subprocess.run(
        ["ctest", "--test-dir", str(build_dir), "--show-only=json-v1"],
        capture_output=True, text=True, check=False, timeout=60,
    )
    if result.returncode != 0:
        raise CheckError("asan-shard-union-invalid: configured inventory is unavailable: %s"
                         % result.stderr.strip())
    try:
        return json.loads(result.stdout)["tests"]
    except (ValueError, KeyError, TypeError) as error:
        raise CheckError("asan-shard-union-invalid: configured inventory is malformed: %s" % error)


def check_live(revision, build_dir):
    commit = resolve_commit(REPO_ROOT, revision)
    expected_text = git_show(REPO_ROOT, commit, EXPECTED_FILE)
    declared_text = git_show(REPO_ROOT, commit, DECLARED_FILE)
    ci_text = git_show(REPO_ROOT, commit, CI_FILE)

    rows, errors = parse_declared(declared_text)
    for error in errors:
        print("asan-shard-union-invalid: %s" % error)
    if errors:
        return 1
    expected = names(expected_text)
    expected_set = set(expected)
    declared = {name for name, _ in rows}
    for error in check_declared_subset(declared, expected_set):
        print("asan-shard-union-invalid: %s" % error)
    if check_declared_subset(declared, expected_set):
        return 1

    tests = configured_inventory(build_dir)
    configured = {test["name"] for test in tests}
    derived = derive_declared(tests, str(build_dir))
    wanted = declared & configured
    if derived != wanted:
        missing = sorted(wanted - derived)
        extra = sorted(derived - wanted)
        print("asan-shard-union-invalid: derived set differs from the declared inventory: "
              "missing-from-derivation=%s undeclared-derived=%s" % (missing, extra))
        return 1

    try:
        not_re, acceptance_re, nightly_re = _selectors(ci_text)
    except CheckError as error:
        print(str(error))
        return 1

    docs = {name for name in expected if DOCS_RE.search(name)}
    nightly = {name for name in expected if NIGHTLY_RE.search(name)}
    shard_a = {name for name in expected if not not_re.search(name)} - declared
    shard_b = {name for name in expected
               if acceptance_re.search(name) and not nightly_re.search(name)} - declared

    errors = check_union(expected_set, shard_a, shard_b, docs, nightly, declared)
    for error in errors:
        print("asan-shard-union-invalid: %s" % error)
    if errors:
        return 1
    print("asan-shard-union pass expected=%d shard_a=%d shard_b=%d docs=%d nightly=%d declared=%d"
          % (len(expected), len(shard_a), len(shard_b), len(docs), len(nightly), len(declared)))
    return 0


GOOD_EXPECTED = ["a", "b", "c", "d", "e", "f"]
GOOD_SHARD_A = ["a", "b"]
GOOD_SHARD_B = ["c"]
GOOD_DOCS = ["d"]
GOOD_NIGHTLY = ["e"]
GOOD_DECLARED = ["f"]

# Minimal two-job ci.yml shape for the selector parser: one ctest line per shard, the declared
# first-column derivation, and the expected-list subtraction.
GOOD_CI = """jobs:
  linux-sanitizers-tests:
    steps:
      - run: |
          ctest --preset phase1-asan --parallel 4 -E '^(a|b)$' -LE python-only --output-on-failure --no-tests=error --output-junit ctest.xml
          cut -f1 tests/asan-python-only-tests.txt > build-asan/python-only.txt
          grep -vE '^(a|b)$' tests/expected-tests.txt | grep -vFxf build-asan/python-only.txt > build-asan/expected-shard.txt
  linux-sanitizers-acceptance:
    steps:
      - run: |
          ctest --preset phase1-asan --parallel 4 -R '^c_' -E '^d$' -LE python-only --output-on-failure --no-tests=error --output-junit ctest.xml
          cut -f1 tests/asan-python-only-tests.txt > build-asan/python-only.txt
          grep -E '^c_' tests/expected-tests.txt | grep -vE '^d$' | grep -vFxf build-asan/python-only.txt > build-asan/expected-shard.txt
"""


def _mutants():
    """(expected token, check callable). Each mutant must be rejected with the named token."""
    return (
        ("union-missing", lambda: check_union(
            GOOD_EXPECTED, ["b"], GOOD_SHARD_B, GOOD_DOCS, GOOD_NIGHTLY, GOOD_DECLARED)),
        ("overlap", lambda: check_union(
            GOOD_EXPECTED, ["a", "b", "c"], GOOD_SHARD_B, GOOD_DOCS, GOOD_NIGHTLY, GOOD_DECLARED)),
        ("overlap", lambda: check_union(
            GOOD_EXPECTED, GOOD_SHARD_A, GOOD_SHARD_B, GOOD_DOCS, GOOD_NIGHTLY, ["a", "f"])),
        ("unknown-declared", lambda: check_declared_subset(["f", "z"], GOOD_EXPECTED)),
        ("empty-reason", lambda: parse_declared("f\t\n")[1]),
    )


def self_test():
    controls = 0
    baseline = check_union(
        GOOD_EXPECTED, GOOD_SHARD_A, GOOD_SHARD_B, GOOD_DOCS, GOOD_NIGHTLY, GOOD_DECLARED)
    if baseline or check_declared_subset(GOOD_DECLARED, GOOD_EXPECTED):
        print("asan-shard-union self-test FAIL good errors=%s" % baseline)
        return 1
    controls += 1
    rows, parse_errors = parse_declared("f\tPython-first self-test\n")
    if parse_errors or rows != [("f", "Python-first self-test")]:
        print("asan-shard-union self-test FAIL good ledger rows=%s errors=%s" % (rows, parse_errors))
        return 1
    controls += 1
    mutants = _mutants()
    for token, call in mutants:
        errors = call()
        if not any(error.startswith(token) for error in errors):
            print("asan-shard-union self-test FAIL mutant %r not rejected: %s" % (token, errors))
            return 1
        controls += 1
    fixture_tests = [
        {"name": "setup", "command": ["python3", "-I", "setup.py"],
         "properties": [{"name": "FIXTURES_SETUP", "value": ["fixture"]}]},
        {"name": "plain", "command": ["python3", "-I", "plain.py"], "properties": []},
    ]
    derived = derive_declared(fixture_tests, "/tmp/build")
    if derived != {"plain"}:
        print("asan-shard-union self-test FAIL fixture-setup derivation=%s" % sorted(derived))
        return 1
    controls += 1
    # The build-reference rule must exclude an absolute argument in both separator shapes and the
    # relative build-name fallback, while keeping a command that names no built artifact.
    with tempfile.TemporaryDirectory() as root:
        build_dir = os.path.join(root, "build-asan")
        os.makedirs(build_dir)
        resolved = os.path.realpath(build_dir)
        absolute = resolved + "/tests/tool"
        build_tests = [
            {"name": "slash", "command": ["python3", "-I", absolute], "properties": []},
            {"name": "backslash", "command": ["python3", "-I", absolute.replace("/", "\\")],
             "properties": []},
            {"name": "relative", "command": ["python3", "-I", "build-asan/tests/tool"],
             "properties": []},
            {"name": "clean", "command": ["python3", "-I", "tests/script.py"], "properties": []},
        ]
        derived = derive_declared(build_tests, build_dir)
    if derived != {"clean"}:
        print("asan-shard-union self-test FAIL build-reference derivation=%s" % sorted(derived))
        return 1
    controls += 1
    # The selector parser must accept the documented shape and reject a dropped runtime label
    # exclusion or an expectation/selector disagreement.
    try:
        _selectors(GOOD_CI)
    except CheckError as error:
        print("asan-shard-union self-test FAIL selector fixture rejected: %s" % error)
        return 1
    controls += 1
    selector_mutants = (
        ("missing-label-exclusion", GOOD_CI.replace(" -LE python-only", "")),
        ("selector-disagreement", GOOD_CI.replace("-vE '^(a|b)$'", "-vE '^(a|c)$'", 1)),
    )
    for name, mutant in selector_mutants:
        if mutant == GOOD_CI:
            print("asan-shard-union self-test FAIL selector mutant unchanged: %s" % name)
            return 1
        try:
            _selectors(mutant)
        except CheckError as error:
            if not str(error).startswith("asan-shard-union-invalid"):
                print("asan-shard-union self-test FAIL selector mutant %r wrong diagnostic: %s"
                      % (name, error))
                return 1
        else:
            print("asan-shard-union self-test FAIL selector mutant %r not rejected" % name)
            return 1
        controls += 1
    print("asan-shard-union self-test pass controls=%d" % controls)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--rev")
    parser.add_argument("--build-dir")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.check:
        parser.error("one of --check or --self-test is required")
    if not args.rev or not args.build_dir:
        parser.error("--check requires --rev and --build-dir")
    try:
        return check_live(args.rev, args.build_dir)
    except CheckError as error:
        print(str(error))
        return 1


if __name__ == "__main__":
    sys.exit(main())
