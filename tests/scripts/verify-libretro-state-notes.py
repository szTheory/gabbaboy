#!/usr/bin/env python3
"""Check libretro state metadata at one immutable product revision."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
import sys


INFO_PATH = "src/libretro/gabbaboy_libretro.info"
NOTE_PATH = "docs/support/unreleased.md"
NOTE_HEADING = "## Libretro save states"
RELEASE_HEADING = "### Ready-to-publish release note — Phase 34 handoff"
MAX_INFO_BYTES = 256 * 1024
MAX_NOTE_BYTES = 1024 * 1024
FULL_COMMIT = re.compile(r"[0-9a-f]{40}\Z")
METADATA = (
    ("savestate", "true", "false"),
    ("savestate_features", "serialized", "run-ahead"),
)
NOTE_CLAIMS = (
    ("exact-release-refusal", "GabbaBoy refuses a state unless it was written by the exact GabbaBoy release and game ROM.",
     "GabbaBoy loads any state regardless of release or game ROM."),
    ("in-game-save", "Use the game's in-game save when moving between releases.",
     "Use a save state when moving between releases"),
    ("durable-srm", "Keep its .srm file across updates.",
     "and delete its .srm file after each update."),
    ("rollback-risk", "so loading it can roll back saved progress and game time.",
     "so loading it can never roll back saved progress or game time."),
    ("frontend-opt-in", "A frontend that opts into save-memory preservation can copy its existing RETRO_MEMORY_SAVE_RAM and RETRO_MEMORY_RTC regions before the state callback and write those same buffers back afterwards.",
     "A frontend always preserves its RAM and RTC without opting in or writing buffers back."),
    ("writeback-boundary", "The adapter reconciles changed, previously published regions at the next valid serialize or first run.",
     "The adapter immediately writes its state over all frontend regions."),
    ("no-writeback-risk", "Without that frontend writeback, the loaded state's RAM and RTC can replace the current save data.",
     "Without frontend writeback, the current save data is always protected."),
    ("pinned-frontend-order", "The synthetic C frontend harness reproduced the save-memory backup, state load, and restore order in the pinned [RetroArch v1.22.2 state-load callback](https://github.com/libretro/RetroArch/blob/69a4f0ea1e8aaf442ae4858f2e7f2b31a1776576/tasks/task_save.c#L968-L1035).",
     "The synthetic C frontend harness reproduced the save-memory backup, state load, and restore order in pinned [RetroArch v1.22.2 core setup](https://github.com/libretro/RetroArch/blob/69a4f0ea1e8aaf442ae4858f2e7f2b31a1776576/runloop.c#L4257-L4367)."),
    ("phase34-acceptance", "No installed RetroArch build or Steam Deck was run. Phase 34 owns those acceptance checks and publication.",
     "Phase 34 already passed installed RetroArch and Steam Deck acceptance."),
    ("dmg-cost", "3.63–4.00 ms per-call range with a 3.78 ms median for a 197,894-byte synthetic DMG MBC1 battery state",
     "below 1 ms per call for an installed game state"),
    ("cgb-cost", "2.40–2.43 ms range with a 2.41 ms median for a 189,702-byte synthetic CGB MBC3 timer-only state",
     "below 1 ms per call for an installed game state"),
    ("measurement-method", "two warm-up batches of 32 calls each, five measured batches of 32 production retro_serialize calls",
     "one unmeasured sample of test-only adapter calls"),
    ("hardware-scope", "used AppleClang 21.0.0.21000101 on macOS arm64.",
     "used a Steam Deck with a production RetroArch frontend."),
    ("performance-limit", "These figures characterize this synthetic retro_serialize workload on macOS arm64. The harness excludes real display and audio-device costs. These measurements do not qualify rewind, run-ahead, or netplay performance.",
     "These measurements qualify rewind, run-ahead, netplay, installed RetroArch, and Steam Deck performance."),
)
RELEASE_CLAIMS = (
    ("release-refusal", "GabbaBoy refuses save states from another release or game ROM.",
     "GabbaBoy accepts save states from every release and game ROM."),
    ("release-srm", "Use in-game saves to carry progress between releases. Keep the game's .srm file across updates.",
     "To carry progress between releases, keep a save-state file."),
    ("release-rollback", "Restoring an older same-release state also restores its older cartridge RAM and RTC and can roll that data back.",
     "Restoring an older same-release state never changes cartridge RAM or RTC."),
    ("release-frontend-opt-in", "If your frontend enables save-memory preservation and writes the pre-load RAM and RTC buffers back after the state callback, it can keep those existing saves.",
     "Your frontend always protects saves without opting in or writing buffers back."),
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


def normalized(text: str) -> str:
    text = re.sub(r"(?m)^\s*>\s?", "", text)
    return re.sub(r"\s+", " ", text.replace("`", "")).strip()


def section_from_document(document: str) -> str:
    headings = list(re.finditer(r"(?m)^## Libretro save states\s*$", document))
    if len(headings) != 1:
        raise Reject("notes-heading", f"expected exactly one {NOTE_HEADING!r} section")
    start = headings[0].end()
    following = re.search(r"(?m)^##\s+", document[start:])
    end = start + following.start() if following else len(document)
    return document[start:end]


def release_note_from_section(section: str) -> str:
    headings = list(re.finditer(r"(?m)^### Ready-to-publish release note — Phase 34 handoff\s*$", section))
    if len(headings) != 1:
        raise Reject("release-note-heading", f"expected exactly one {RELEASE_HEADING!r} section")
    start = headings[0].end()
    following = re.search(r"(?m)^###\s+", section[start:])
    end = start + following.start() if following else len(section)
    return section[start:end]


def check_claims(text: str, claims: tuple[tuple[str, str, str], ...], label: str) -> None:
    missing = [name for name, phrase, _replacement in claims if text.count(phrase) != 1]
    if missing:
        raise Reject("notes-claim", f"{label} is missing or duplicates required wording: " + ", ".join(missing))


def check_notes(document: str) -> None:
    section = section_from_document(document)
    release_note = release_note_from_section(section)
    check_claims(normalized(section), NOTE_CLAIMS, "state note")
    check_claims(normalized(release_note), RELEASE_CLAIMS, "release note")


def run_git(repo: Path, *args: str) -> bytes:
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                                check=False, timeout=10)
    except subprocess.TimeoutExpired as error:
        raise Reject("git-timeout", f"git {' '.join(args[:2])} exceeded 10 seconds") from error
    if result.returncode != 0:
        raise Reject("git-failed", f"git {' '.join(args[:2])} failed")
    return result.stdout


def committed_source(repo: Path, revision: str, path: str) -> str:
    if FULL_COMMIT.fullmatch(revision) is None:
        raise Reject("revision-invalid", "--rev must be a full 40-character commit id")
    try:
        resolved = run_git(repo, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}")
    except Reject as error:
        raise Reject("revision-invalid", f"{revision} is not an available commit") from error
    if resolved.decode("ascii", errors="strict").strip() != revision:
        raise Reject("revision-invalid", "--rev did not resolve to the exact full commit id")
    try:
        raw = run_git(repo, "show", f"{revision}:{path}")
    except Reject as error:
        raise Reject("source-missing", f"{path} is not present at {revision}") from error
    maximum = MAX_INFO_BYTES if path == INFO_PATH else MAX_NOTE_BYTES
    if len(raw) > maximum:
        raise Reject("source-size", f"{path} exceeds {maximum} bytes")
    try:
        return raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise Reject("source-encoding", f"{path} is not valid UTF-8") from error


def self_test_metadata(document: str) -> int:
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


def self_test_notes(document: str) -> int:
    check_notes(document)
    section = normalized(section_from_document(document))
    release_note = normalized(release_note_from_section(section_from_document(document)))
    controls = 0
    for label, text, claims in (
        ("state note", section, NOTE_CLAIMS),
        ("release note", release_note, RELEASE_CLAIMS),
    ):
        for name, phrase, replacement in claims:
            if text.count(phrase) != 1:
                raise Reject("control-setup", f"{name} must occur exactly once in the {label}")
            for mutation_name, mutated in (
                ("omission", text.replace(phrase, "", 1)),
                ("misleading wording", text.replace(phrase, replacement, 1)),
            ):
                try:
                    check_claims(mutated, claims, label)
                except Reject as error:
                    if error.code != "notes-claim" or name not in error.message:
                        raise Reject("control-wrong-rejection",
                                     f"{name} {mutation_name} failed for an unrelated reason") from error
                else:
                    raise Reject("control-accepted", f"the {name} {mutation_name} mutation was accepted")
                controls += 1
    return controls


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rev", required=True, help="full commit whose info or support note is checked")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2],
                        help="repository containing the commit")
    parser.add_argument("--mode", choices=("metadata", "notes"), default="metadata")
    parser.add_argument("--self-test", action="store_true", help="reject weakened source claims")
    args = parser.parse_args()
    try:
        repo = args.repo.resolve(strict=True)
        source_path = INFO_PATH if args.mode == "metadata" else NOTE_PATH
        document = committed_source(repo, args.rev, source_path)
        if args.self_test:
            if args.mode == "metadata":
                check_metadata(document)
                controls = self_test_metadata(document)
            else:
                check_notes(document)
                controls = self_test_notes(document)
            print(f"libretro-state-notes controls pass mode={args.mode} mutations={controls}")
        else:
            if args.mode == "metadata":
                check_metadata(document)
                print(f"libretro-state-metadata pass revision={args.rev} keys={len(METADATA)}")
            else:
                check_notes(document)
                print(f"libretro-state-notes pass revision={args.rev} claims={len(NOTE_CLAIMS) + len(RELEASE_CLAIMS)}")
    except (OSError, Reject, UnicodeError) as error:
        if isinstance(error, Reject):
            print(f"REJECT {error.code}: {error.message}", file=sys.stderr)
        else:
            print(f"REJECT input: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
