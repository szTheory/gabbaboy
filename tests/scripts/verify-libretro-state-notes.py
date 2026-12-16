#!/usr/bin/env python3
"""Check libretro state metadata at one immutable product revision."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
import sys


INFO_PATH = "src/libretro/gabbaboy_libretro.info"
MAX_INFO_BYTES = 256 * 1024
FULL_COMMIT = re.compile(r"[0-9a-f]{40}\Z")
METADATA = (
    ("savestate", "true", "false"),
    ("savestate_features", "serialized", "run-ahead"),
)


class Reject(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


def key_lines(document: str, key: str) -> list[str]:
    pattern = re.compile(rf"^\s*{re.escape(key)}(?:\s|=).*$")
    return [line for line in document.splitlines()
            if not line.lstrip().startswith("#") and pattern.fullmatch(line)]


def check_metadata(document: str) -> None:
    for key, expected, _replacement in METADATA:
        lines = key_lines(document, key)
        if len(lines) != 1:
            raise Reject("metadata-key", f"expected exactly one {key!r} entry, found {len(lines)}")
        match = re.fullmatch(rf'\s*{re.escape(key)}\s*=\s*"([^"]*)"\s*', lines[0])
        if match is None or match.group(1) != expected:
            actual = match.group(1) if match is not None else "unquoted or malformed"
            raise Reject("metadata-value", f"{key!r} must be quoted exactly as {expected!r}; found {actual!r}")


def run_git(repo: Path, *args: str) -> bytes:
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                                check=False, timeout=10)
    except subprocess.TimeoutExpired as error:
        raise Reject("git-timeout", f"git {' '.join(args[:2])} exceeded 10 seconds") from error
    if result.returncode != 0:
        raise Reject("git-failed", f"git {' '.join(args[:2])} failed")
    return result.stdout


def committed_info(repo: Path, revision: str) -> str:
    if FULL_COMMIT.fullmatch(revision) is None:
        raise Reject("revision-invalid", "--rev must be a full 40-character commit id")
    try:
        resolved = run_git(repo, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}")
    except Reject as error:
        raise Reject("revision-invalid", f"{revision} is not an available commit") from error
    if resolved.decode("ascii", errors="strict").strip() != revision:
        raise Reject("revision-invalid", "--rev did not resolve to the exact full commit id")
    try:
        raw = run_git(repo, "show", f"{revision}:{INFO_PATH}")
    except Reject as error:
        raise Reject("metadata-missing", f"{INFO_PATH} is not present at {revision}") from error
    if len(raw) > MAX_INFO_BYTES:
        raise Reject("metadata-size", f"{INFO_PATH} exceeds {MAX_INFO_BYTES} bytes")
    try:
        return raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise Reject("metadata-encoding", f"{INFO_PATH} is not valid UTF-8") from error


def self_test(document: str) -> int:
    check_metadata(document)
    controls = 0
    source_lines = document.splitlines(keepends=True)
    for key, _expected, replacement in METADATA:
        lines = key_lines(document, key)
        if len(lines) != 1:
            raise Reject("control-setup", f"{key} must occur exactly once for its mutation controls")
        line = lines[0]
        positions = [index for index, candidate in enumerate(source_lines)
                     if candidate.rstrip("\r\n") == line]
        if len(positions) != 1:
            raise Reject("control-setup", f"could not locate the unique {key} line")
        position = positions[0]
        ending = source_lines[position][len(line):]
        omitted_lines = source_lines[:position] + source_lines[position + 1:]
        duplicate_line = source_lines[position]
        if not duplicate_line.endswith(("\n", "\r")):
            duplicate_line += "\r\n" if "\r\n" in document else "\n"
        duplicate_lines = source_lines[:position] + [duplicate_line, duplicate_line] + source_lines[position + 1:]
        wrong_line = f'{key} = "{replacement}"{ending}'
        wrong_lines = source_lines.copy()
        wrong_lines[position] = wrong_line
        for label, mutated in (
            ("omission", "".join(omitted_lines)),
            ("duplicate", "".join(duplicate_lines)),
            ("wrong-value", "".join(wrong_lines)),
        ):
            try:
                check_metadata(mutated)
            except Reject as error:
                expected_code = "metadata-key" if label in ("omission", "duplicate") else "metadata-value"
                if error.code != expected_code or key not in error.message:
                    raise Reject("control-wrong-rejection", f"{key} {label} failed for an unrelated reason") from error
            else:
                raise Reject("control-accepted", f"the {key} {label} mutation was accepted")
            controls += 1
    return controls


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rev", required=True, help="full commit whose info file is checked")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2],
                        help="repository containing the commit")
    parser.add_argument("--mode", choices=("metadata",), default="metadata")
    parser.add_argument("--self-test", action="store_true", help="reject missing, duplicate and wrong values")
    args = parser.parse_args()
    try:
        repo = args.repo.resolve(strict=True)
        document = committed_info(repo, args.rev)
        check_metadata(document)
        if args.self_test:
            controls = self_test(document)
            print(f"libretro-state-metadata controls pass keys={len(METADATA)} mutations={controls}")
        else:
            print(f"libretro-state-metadata pass revision={args.rev} keys={len(METADATA)}")
    except (OSError, Reject, UnicodeError) as error:
        if isinstance(error, Reject):
            print(f"REJECT {error.code}: {error.message}", file=sys.stderr)
        else:
            print(f"REJECT input: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
