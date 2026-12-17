#!/usr/bin/env python3
"""Classify a change as planning-only or full (D-21, TUNE-04).

kind=planning means every changed path sits under .planning/ or is exactly AGENTS.md, so the heavy native,
sanitizer, performance and package jobs may be skipped. Everything else, and anything this script cannot judge
with certainty, is kind=full: the safe answer is always to run the whole matrix.

    classify-changes.py --base SHA --head SHA --ref REF   judge `git diff --raw --no-renames -z BASE HEAD`
    classify-changes.py --from-raw FILE [FILE ...]        judge recorded raw diffs (fixtures), one line per file
    classify-changes.py --self-test                       run every control

The workflow runs the copy of this file stored at the base commit (`git show BASE:.github/scripts/...`), so a
change cannot loosen the rule that judges it. Prints exactly one line: `kind=planning` or `kind=full reason=CODE`.

`--docs-controls --base SHA --head SHA` decides whether the docs checker's self-tests (the linux-docs-controls job) can
be skipped: `docs-controls=skip` only when every changed path is outside the checker's inputs, `docs-controls=run
reason=CODE` for everything else. `--check-docs-inputs` traces the checker and rejects a repository file it reads that
the input list does not cover.
"""

from __future__ import annotations

import argparse
import atexit
import itertools
import os
import random
import re
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_FILES = 300
PLANNING_ROOT = ".planning"
PLANNING_FILE = "AGENTS.md"
# git's all-zero object name stands for "no commit": a new branch or tag push has no parent to diff against.
_ZERO = re.compile(r"^0+$")
_META = re.compile(r"^:(\d{6}) (\d{6}) ([0-9a-f]{4,64}) ([0-9a-f]{4,64}) ([A-Z])(\d*)$")
# Entry modes that are never plain files: a symlink or a submodule can point anywhere.
_LINK_MODES = {"120000", "160000"}
# What the docs checker's self-tests read or are built from: the checker and the two scripts it loads, every public
# document and ledger, the fixtures its notices bind, the symbol sources, and the build and workflow files that define
# the shards. --check-docs-inputs keeps this list honest against the checker itself.
DOCS_INPUT_PREFIXES = (".github/", "docs/", "fixtures/", "tests/baseline/")
DOCS_INPUT_FILES = (
    ".release-please-manifest.json", "CMakeLists.txt", "CMakePresets.json", "README.md", "THIRD_PARTY_NOTICES.md",
    "include/gabbaboy/gabbaboy.h", "tests/CMakeLists.txt", "tests/expect_exit.cmake",
    "tests/expected-tests.txt", "tests/scripts/measure-audio-playback.sh", "tests/scripts/verify-cgb-corpus-claims.py",
    "tests/scripts/verify-support-ledger.py", "tests/scripts/verify-v02-adoption.py",
)
# Read, but not a trigger: the self-tests only need the internal symbol names to exist, and `--check docs` asserts that
# on the real tree in every lane. No control mutates this file.
CHECKED_ELSEWHERE = ("src/core/gabbaboy.c",)
DOCS_CHECKER = "tests/scripts/verify-v02-adoption.py"


class Full(Exception):
    """The change is not provably planning-only; `code` is the reason printed after kind=full."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def parse_raw(data: bytes) -> list[tuple[str, str]]:
    """Split a `git diff --raw -z` stream into (meta, path) pairs.

    Fixtures store the stream with newlines in place of NUL bytes so they stay ordinary LF text files; a path
    that holds a newline cannot be written that way, and the live stream is always NUL-separated.
    """
    if b"\0" in data:
        fields = data.split(b"\0")
        if fields and fields[-1] == b"":
            fields.pop()
    else:
        fields = data.split(b"\n")
        while fields and fields[-1] == b"":
            fields.pop()
    if len(fields) % 2:
        raise Full("malformed-diff")
    try:
        decoded = [field.decode("utf-8") for field in fields]
    except UnicodeDecodeError:
        raise Full("non-utf8-path") from None
    return [(decoded[i], decoded[i + 1]) for i in range(0, len(decoded), 2)]


def _allowed(path: str) -> bool:
    if not path or path.startswith("/") or "\\" in path or any(ord(char) < 0x20 or ord(char) == 0x7F for char in path):
        return False
    segments = path.split("/")
    if any(segment in ("", ".", "..") for segment in segments):
        return False
    # Case-sensitive on purpose: .Planning/ or agents.md are different paths on Linux and the same path on a
    # case-folding checkout, which is exactly the ambiguity that must not skip the heavy jobs.
    if path == PLANNING_FILE:
        return True
    return segments[0] == PLANNING_ROOT and len(segments) > 1


def is_docs_input(path: str) -> bool:
    # Case-folded so that a case variant of an input runs the job rather than skipping it.
    folded = path.casefold()
    return (folded.startswith(tuple(prefix.casefold() for prefix in DOCS_INPUT_PREFIXES))
            or folded in {name.casefold() for name in DOCS_INPUT_FILES})


def classify_pairs(pairs: list[tuple[str, str]], allowed=None, outside: str = "path-outside-planning") -> None:
    """Raise Full unless every pair is a plain-file change to an allowed path (planning-only by default)."""
    allowed = allowed or _allowed
    if not pairs:
        raise Full("empty-diff")
    if len(pairs) > MAX_FILES:
        raise Full("too-many-files")
    for meta, path in pairs:
        match = _META.match(meta)
        if not match:
            raise Full("malformed-diff")
        old_mode, new_mode, status = match.group(1), match.group(2), match.group(5)
        if status not in "AMDT":
            # With --no-renames a rename or copy never appears; one that does came from a different command.
            raise Full("unexpected-status")
        if old_mode in _LINK_MODES or new_mode in _LINK_MODES:
            raise Full("symlink-or-submodule")
        if not allowed(path):
            raise Full(outside)


def classify_raw(data: bytes) -> str:
    try:
        classify_pairs(parse_raw(data))
    except Full as exc:
        return f"kind=full reason={exc.code}"
    return "kind=planning"


def _unrelated_to_docs(path: str) -> bool:
    # A path this script cannot read plainly is never proof that the inputs are unchanged.
    plain = not (path.startswith("/") or "\\" in path or any(ord(char) < 0x20 or ord(char) == 0x7F for char in path)
                 or any(segment in ("", ".", "..") for segment in path.split("/")))
    return plain and not is_docs_input(path)


def docs_raw(data: bytes) -> str:
    try:
        classify_pairs(parse_raw(data), _unrelated_to_docs, "docs-input-changed")
    except Full as exc:
        return f"docs-controls=run reason={exc.code}"
    return "docs-controls=skip"


def docs_range(base: str, head: str, cwd: str | None = None) -> str:
    try:
        return docs_raw(_range_diff(base, head, cwd))
    except Full as exc:
        return f"docs-controls=run reason={exc.code}"


def _git(*args: str, cwd: str | None = None) -> subprocess.CompletedProcess[bytes]:
    env = dict(os.environ)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return subprocess.run(["git", *args], capture_output=True, check=False, cwd=cwd, env=env, timeout=120)


def classify_range(base: str, head: str, ref: str, cwd: str | None = None) -> str:
    if ref.startswith("refs/tags/") or ref.startswith("tags/"):
        return "kind=full reason=tag-ref"
    try:
        return classify_raw(_range_diff(base, head, cwd))
    except Full as exc:
        return f"kind=full reason={exc.code}"


def _range_diff(base: str, head: str, cwd: str | None) -> bytes:
    if not base or _ZERO.match(base):
        raise Full("no-base")
    for name, value in (("base", base), ("head", head)):
        if not re.fullmatch(r"[0-9a-fA-F]{7,64}", value or ""):
            raise Full(f"bad-{name}")
        if _git("cat-file", "-e", f"{value}^{{commit}}", cwd=cwd).returncode != 0:
            raise Full(f"unresolvable-{name}")
    result = _git("diff", "--raw", "--no-renames", "--no-ext-diff", "--no-textconv", "--ignore-submodules=none",
                  "--no-abbrev", "-z", base, head, "--", cwd=cwd)
    if result.returncode != 0:
        raise Full("diff-failed")
    return result.stdout


# --------------------------------------------------------------------------- input tracing
def _trace(root: str, out: str, command: list[str]) -> None:
    """Run a Python script in this interpreter and record every repository path it opens, lists or reads through git."""
    seen: set[str] = set()

    def hook(event: str, args: tuple) -> None:
        # Relative names are dir_fd-based cleanup of the checker's temporary copies; the checker reads by absolute path.
        if (event in ("open", "os.listdir", "os.scandir") and args and isinstance(args[0], (str, os.PathLike))
                and os.path.isabs(os.fsdecode(args[0]))):
            path = os.path.realpath(os.fsdecode(args[0]))
            if path.startswith(root + os.sep):
                relative = path[len(root) + 1:].replace(os.sep, "/")
                seen.add(relative if event == "open" else relative + "/")
        elif event == "subprocess.Popen":
            for word in [str(item) for item in args[1]]:
                match = re.match(r"^[0-9a-f]{40}:(.+)$", word)
                if match:
                    seen.add(match.group(1))

    atexit.register(lambda: Path(out).write_text("\n".join(sorted(seen)), encoding="utf-8"))
    sys.addaudithook(hook)
    sys.argv = command
    runpy.run_path(command[0], run_name="__main__")


def uncovered_inputs(reads: set[str]) -> list[str]:
    # Bytecode caches are build output; a listed directory is covered when its own prefix is.
    return sorted(path for path in reads
                  if "__pycache__" not in path and path not in CHECKED_ELSEWHERE and not (is_docs_input(path) or (path.endswith("/") and
                  any(prefix.startswith(path) or path.startswith(prefix) for prefix in DOCS_INPUT_PREFIXES))))


def check_docs_inputs() -> int:
    root = os.path.realpath(Path(__file__).resolve().parents[2])
    head = _git("rev-parse", "HEAD", cwd=root).stdout.decode().strip()
    checker = os.path.join(root, DOCS_CHECKER)
    reads: set[str] = set()
    with tempfile.TemporaryDirectory(prefix="gbb-docs-inputs.") as directory:
        # The plain check, then one self-test slice: it copies every input and builds the release-note fixtures.
        for index, arguments in enumerate((["--check", "docs"],
                                           ["--self-test", "docs", "--shard", "0", "200", "--rev", head, "--repo", root])):
            out = os.path.join(directory, str(index))
            result = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--trace", root, out, checker, *arguments],
                                    capture_output=True, text=True, check=False, cwd=root, timeout=300)
            if result.returncode != 0:
                print(f"docs-inputs fail: traced checker exited {result.returncode}: {result.stderr.strip()[-400:]}", file=sys.stderr)
                return 1
            reads |= set(Path(out).read_text(encoding="utf-8").splitlines())
    # A trace that saw nothing would prove nothing.
    for required in (DOCS_CHECKER, "README.md", "tests/baseline/perf-attribution-v1.json", "fixtures/"):
        if required not in reads:
            print(f"docs-inputs fail: the trace did not observe {required}", file=sys.stderr)
            return 1
    missing = uncovered_inputs(reads)
    if missing:
        print(f"docs-inputs fail: the checker reads paths the input list does not cover: {', '.join(missing)}", file=sys.stderr)
        return 1
    print(f"docs-inputs pass reads={len(reads)}")
    return 0


# --------------------------------------------------------------------------- self-test
def _raw(*entries: tuple[str, str, str, str], nul: bool = True) -> bytes:
    """(old mode, new mode, status, path) -> a raw diff stream."""
    fields: list[str] = []
    for old_mode, new_mode, status, path in entries:
        fields.append(f":{old_mode} {new_mode} {'0' * 40} {'1' * 40} {status}")
        fields.append(path)
    return ("\0".join(fields) + "\0" if nul else "\n".join(fields) + "\n").encode("utf-8")


def _edit(path: str, status: str = "M", old_mode: str = "100644", new_mode: str = "100644") -> tuple[str, str, str, str]:
    return (old_mode, new_mode, status, path)


def _repo_controls(controls: list[str]) -> None:
    """Drive the real `git diff` path in a throwaway repository: renames, links and unusable bases."""
    git_env = ["-c", "user.name=classify", "-c", "user.email=classify@example.invalid", "-c", "commit.gpgsign=false",
               "-c", "core.autocrlf=false"]

    with tempfile.TemporaryDirectory(prefix="gbb-classify.") as directory:
        def git(*args: str) -> str:
            result = subprocess.run(["git", *git_env, *args], capture_output=True, text=True, check=False, cwd=directory, timeout=60)
            if result.returncode != 0:
                raise SystemExit(f"classify-changes self-test: git {' '.join(args)} failed: {result.stderr.strip()}")
            return result.stdout.strip()

        def write(path: str, text: str) -> None:
            target = Path(directory) / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")

        def commit(message: str) -> str:
            git("add", "-A")
            git("commit", "-q", "--allow-empty", "-m", message)
            return git("rev-parse", "HEAD")

        git("init", "-q")
        write("src/a.c", "int a;\n")
        write("tests/t.txt", "t\n")
        write(".planning/x.md", "x\n")
        write("AGENTS.md", "a\n")
        base = commit("base")

        def verdict(label: str, expected: str, head: str, ref: str = "refs/heads/work", the_base: str | None = None) -> None:
            actual = classify_range(base if the_base is None else the_base, head, ref, cwd=directory)
            if actual != expected:
                raise SystemExit(f"classify-changes self-test: {label}: want {expected!r}, got {actual!r}")
            controls.append(label)

        write(".planning/x.md", "changed\n")
        write("AGENTS.md", "changed\n")
        planning = commit("planning only")
        verdict("repo: planning-only change", "kind=planning", planning)
        verdict("repo: a tag ref is never planning", "kind=full reason=tag-ref", planning, ref="refs/tags/v9")
        verdict("repo: an all-zero base is never planning", "kind=full reason=no-base", planning, the_base="0" * 40)
        verdict("repo: an unresolvable base is never planning", "kind=full reason=unresolvable-base", planning, the_base="1" * 40)
        verdict("repo: an empty diff is never planning", "kind=full reason=empty-diff", planning, the_base=planning)
        git("mv", "src/a.c", ".planning/a.c")
        renamed = commit("rename out of src")
        verdict("repo: a rename out of src/ is a delete under src/", "kind=full reason=path-outside-planning", renamed)
        link_blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], input="../src/a.c", capture_output=True, text=True,
                                   check=True, cwd=directory, timeout=60).stdout.strip()
        git("update-index", "--add", "--cacheinfo", f"120000,{link_blob},.planning/link")
        # `git add -A` would drop an index-only entry, so commit the index as it stands.
        git("commit", "-q", "-m", "symlink under .planning")
        symlinked = git("rev-parse", "HEAD")
        verdict("repo: a symlink entry under .planning/ is full", "kind=full reason=symlink-or-submodule", symlinked, the_base=renamed)


def _docs_controls(controls: list[str]) -> None:
    def expect(label: str, expected: str, actual: object) -> None:
        if actual != expected:
            raise SystemExit(f"classify-changes self-test: {label}: want {expected!r}, got {actual!r}")
        controls.append(label)

    run = "docs-controls=run reason=docs-input-changed"
    for path in (*DOCS_INPUT_FILES, "docs/release.md", "docs/support/v9.9.9.md", "fixtures/new/manifest.json",
                 "tests/baseline/perf-attribution-v1.json", ".github/workflows/ci.yml", "readme.md", "Docs/x.md"):
        expect(f"docs input {path} runs the controls", run, docs_raw(_raw(_edit(path))))
    expect("unrelated sources skip the controls", "docs-controls=skip",
           docs_raw(_raw(_edit("src/runner/main.c"), _edit("tests/test_age.c", "A"), _edit(".planning/x.md", "D"))))
    expect("one input among unrelated files runs", run, docs_raw(_raw(_edit("src/runner/main.c"), _edit("README.md"))))
    expect("an input renamed away still runs", run, docs_raw(_raw(_edit("docs/a.md", "D"), _edit("src/a.md", "A"))))
    expect("an unreadable path runs", run, docs_raw(_raw(_edit("src/../docs/a.md"))))
    expect("an empty diff runs", "docs-controls=run reason=empty-diff", docs_raw(b""))
    expect("a malformed diff runs", "docs-controls=run reason=malformed-diff", docs_raw(b"junk\0src/a.c\0"))
    expect("a symlink runs", "docs-controls=run reason=symlink-or-submodule",
           docs_raw(_raw(_edit("src/link", "A", "000000", "120000"))))
    expect("no base runs", "docs-controls=run reason=no-base", docs_range("0" * 40, "1" * 40))
    expect("an unlisted read is reported", "src/other.c",
           ",".join(uncovered_inputs({"README.md", "src/other.c", "docs/", "tests/scripts/__pycache__/x.pyc"})))


def self_test() -> int:
    controls: list[str] = []

    def expect(label: str, expected: str, data: bytes) -> None:
        actual = classify_raw(data)
        if actual != expected:
            raise SystemExit(f"classify-changes self-test: {label}: want {expected!r}, got {actual!r}")
        controls.append(label)

    planning_only = [_edit(".planning/x.md", "A"), _edit(".planning/a/b.md"), _edit("AGENTS.md")]
    expect("planning and AGENTS.md only", "kind=planning", _raw(*planning_only))
    expect("planning and AGENTS.md only, newline-separated fixture form", "kind=planning", _raw(*planning_only, nul=False))
    expect("nested .planning/a/b.md alone", "kind=planning", _raw(_edit(".planning/a/b.md")))
    expect("a deleted planning file", "kind=planning", _raw(_edit(".planning/old.md", "D")))
    for path in ("src/core/gabbaboy.c", "include/gabbaboy.h", "tests/CMakeLists.txt", "cmake/x.cmake", ".github/workflows/ci.yml",
                 "docs/guide.md", "README.md", "CMakeLists.txt"):
        expect(f"{path} is full", "kind=full reason=path-outside-planning", _raw(_edit(path)))
    expect("planning plus one src change is full", "kind=full reason=path-outside-planning",
           _raw(_edit(".planning/x.md"), _edit("src/a.c")))
    # A rename from src/ into .planning/ shows up as delete plus add under --no-renames.
    expect("rename src/a.c -> .planning/a.c is full", "kind=full reason=path-outside-planning",
           _raw(_edit("src/a.c", "D"), _edit(".planning/a.c", "A")))
    expect("an R status is full", "kind=full reason=unexpected-status", _raw(_edit(".planning/a.c", "R")))
    for label, path in (("dot-dot segment", ".planning/../src/a.c"), ("leading dot-dot", "../x"), ("dot segment", ".planning/./x.md"),
                        ("empty segment", ".planning//x.md"), ("absolute path", "/etc/passwd"), ("backslash", ".planning\\x.md"),
                        ("trailing slash", ".planning/"), ("control character", ".planning/x\x01.md"),
                        ("case variant .Planning/", ".Planning/x.md"), ("case variant .PLANNING/", ".PLANNING/x.md"),
                        ("a file named .planning", ".planning"), ("prefix collision .planningX/", ".planningX/x.md"),
                        ("AGENTS.md.orig", "AGENTS.md.orig"), ("docs/AGENTS.md", "docs/AGENTS.md"), ("agents.md", "agents.md"),
                        ("Agents.md", "Agents.md"), ("nested .planning under src", "src/.planning/x.md")):
        expect(f"{label} is full", "kind=full reason=path-outside-planning", _raw(_edit(path)))
    expect("symlink mode in a planning path is full", "kind=full reason=symlink-or-submodule",
           _raw(_edit(".planning/link", "A", "000000", "120000")))
    expect("submodule mode in a planning path is full", "kind=full reason=symlink-or-submodule",
           _raw(_edit(".planning/mod", "A", "000000", "160000")))
    expect("a file turned into a symlink is full", "kind=full reason=symlink-or-submodule",
           _raw(_edit("AGENTS.md", "T", "100644", "120000")))
    expect("an empty diff is full", "kind=full reason=empty-diff", b"")
    exact = [_edit(f".planning/{n}.md", "A") for n in range(MAX_FILES)]
    expect(f"{MAX_FILES} files stay planning", "kind=planning", _raw(*exact))
    expect(f"{MAX_FILES + 1} files are full", "kind=full reason=too-many-files",
           _raw(*exact, _edit(f".planning/{MAX_FILES}.md", "A")))
    expect("an odd field count is full", "kind=full reason=malformed-diff", _raw(_edit("AGENTS.md")) + b"extra\0")
    expect("a malformed meta line is full", "kind=full reason=malformed-diff", b"not-a-meta\0AGENTS.md\0")
    expect("non-UTF-8 bytes are full", "kind=full reason=non-utf8-path", _raw(_edit(".planning/x.md"))[:-1] + b"\xff\0")
    # The verdict depends on the set of paths, never on their order.
    mixed = [_edit(".planning/x.md"), _edit("AGENTS.md"), _edit("src/a.c"), _edit(".planning/y.md")]
    reference = classify_raw(_raw(*mixed))
    rng = random.Random(16)
    shuffled = list(mixed)
    for _ in range(5):
        rng.shuffle(shuffled)
        if classify_raw(_raw(*shuffled)) != reference:
            raise SystemExit("classify-changes self-test: shuffled order changed the verdict")
    for permutation in itertools.permutations(planning_only):
        if classify_raw(_raw(*permutation)) != "kind=planning":
            raise SystemExit("classify-changes self-test: permuted planning-only order changed the verdict")
    controls.append("verdict independent of path order")
    _repo_controls(controls)
    _docs_controls(controls)
    print(f"classify-changes self-test pass controls={len(controls)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--from-raw", type=Path, nargs="+", metavar="FILE", help="classify recorded raw diffs")
    modes.add_argument("--check-docs-inputs", action="store_true", help="trace the docs checker against the input list")
    modes.add_argument("--trace", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    parser.add_argument("--docs-controls", action="store_true", help="judge whether the docs self-tests may be skipped")
    parser.add_argument("--base", default="")
    parser.add_argument("--head", default="")
    parser.add_argument("--ref", default="")
    args = parser.parse_args()
    if sys.flags.optimize:
        print("classify-changes: refusing to run under python -O", file=sys.stderr)
        return 2
    if args.self_test:
        return self_test()
    if args.check_docs_inputs:
        return check_docs_inputs()
    if args.trace is not None:
        _trace(args.trace[0], args.trace[1], args.trace[2:])
        return 0
    if args.from_raw is not None:
        for path in args.from_raw:
            try:
                data = path.read_bytes()
            except OSError as exc:
                print(f"kind=full reason=unreadable-raw ({exc.strerror})")
                continue
            print(classify_raw(data))
        return 0
    if args.docs_controls:
        print(docs_range(args.base, args.head))
    else:
        print(classify_range(args.base, args.head, args.ref))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
