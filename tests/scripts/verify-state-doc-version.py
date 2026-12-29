#!/usr/bin/env python3
"""The behaviour version documented in docs/state-format.md equals the core macro.

Both files are read from one immutable commit:

  verify-state-doc-version.py --rev <40-hex commit> --repo <checkout>
  verify-state-doc-version.py --self-test
"""
import argparse
import re
import subprocess
import sys

CORE_PATH = "src/core/gabbaboy.c"
DOC_PATH = "docs/state-format.md"


class CheckError(Exception):
    pass


def core_version(core):
    found = re.findall(r"(?m)^#define\s+GBB_STATE_BEHAVIOR_VERSION\s+(\d+)u?\s*$", core)
    if len(found) != 1:
        raise CheckError(f"{CORE_PATH} must define GBB_STATE_BEHAVIOR_VERSION once, found {len(found)}")
    return int(found[0])


def documented_version(document):
    rows = [line for line in document.splitlines()
            if line.startswith("|") and "| Behavior version |" in line]
    if len(rows) != 1:
        raise CheckError(f"{DOC_PATH} must have one Behavior version table row, found {len(rows)}")
    value = re.search(r"\| Behavior version \| `(\d+)` \|\s*$", rows[0])
    if value is None:
        raise CheckError(f"{DOC_PATH} Behavior version row has no `<number>` value: {rows[0]}")
    return int(value.group(1))


def check(core, document):
    expected = core_version(core)
    actual = documented_version(document)
    if actual != expected:
        raise CheckError(f"{DOC_PATH} says behaviour version {actual}, {CORE_PATH} says {expected}")
    return expected


def read_blob(repo, rev, path):
    result = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{rev}:{path}"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=False)
    if result.returncode != 0:
        raise CheckError(f"cannot read {path} at {rev}: {result.stderr.decode('utf-8', 'replace')[:300]}")
    return result.stdout.decode("utf-8")


def self_test():
    core = "#define GBB_STATE_BEHAVIOR_VERSION 11u\n"
    row = "| 14 | 2 | Behavior version | `{}` |\n"
    check(core, row.format(11))
    rejected = {
        "stale row": (row.format(9), "says behaviour version 9"),
        "missing row": ("| 4 | 2 | Format version | `2` |\n", "found 0"),
        "duplicated row": (row.format(11) * 2, "found 2"),
    }
    for name, (document, reason) in rejected.items():
        try:
            check(core, document)
        except CheckError as error:
            if reason not in str(error):
                raise CheckError(f"self-test: {name} was rejected for the wrong reason: {error}") from error
            continue
        raise CheckError(f"self-test: {name} was accepted")
    print("state doc version self-test pass matching=accepted stale,missing,duplicated=rejected")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rev")
    parser.add_argument("--repo")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    try:
        if args.self_test:
            self_test()
            return 0
        if args.repo is None or re.fullmatch(r"[0-9a-f]{40}", args.rev or "") is None:
            raise CheckError("--repo and a full 40-character --rev are required")
        version = check(read_blob(args.repo, args.rev, CORE_PATH),
                        read_blob(args.repo, args.rev, DOC_PATH))
    except CheckError as error:
        print(f"state doc version FAIL: {error}", file=sys.stderr)
        return 1
    print(f"state doc version pass source={args.rev} behavior_version={version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
