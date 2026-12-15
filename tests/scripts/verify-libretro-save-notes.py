#!/usr/bin/env python3
"""Check the libretro save note at one immutable product revision."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
import sys


NOTE_PATH = "docs/support/unreleased.md"
HEADING = "## Libretro battery saves and cartridge clock"
MAX_NOTE_BYTES = 1024 * 1024
FULL_COMMIT = re.compile(r"[0-9a-f]{40}\Z")

# Each short phrase is normalized from the public ledger before comparison. The replacement is an
# unsafe or materially false version of the same claim; self-test also removes every phrase.
CLAIMS = (
    ("raw-ram", "raw cartridge RAM: the header RAM size, or 512 bytes for MBC2, with no clock tail",
     "cartridge RAM combined with the clock tail"),
    ("absent-regions", "both have size zero and no pointer, so RetroArch writes no .srm for them",
     "both expose a writable .srm region"),
    ("rtc-region", "RETRO_MEMORY_RTC is present only for timer cartridges and is fixed at 29 bytes",
     "RETRO_MEMORY_RTC is present for every cartridge and has variable size"),
    ("rtc-layout", "21-byte GBRT version 1 clock block followed by an 8-byte little-endian signed Unix-seconds timestamp",
     "21-byte clock block with no timestamp"),
    ("copy-original", "copy only the .srm file into the new save directory and leave the original in place",
     "move the .srm file into the new save directory and replace the original"),
    ("preview-prefix", "The RAM prefix is kept, but the old clock resets once",
     "The old clock is kept and the RAM prefix is discarded"),
    ("preview-tail", "tail is absent from the rewritten .srm and cannot be recovered by the adapter",
     "tail remains in the rewritten .srm and can be recovered by the adapter"),
    ("once-per-load", "once per game load from a valid host-time sample",
     "on every frame from the current host time"),
    ("valid-time-cutoff", "on or after 2000-01-01",
     "before 2000-01-01"),
    ("saved-time-bound", "a saved timestamp must be nonzero, on or after that date, and no later than the host time",
     "a saved timestamp may be zero, before that date, or later than the host time"),
    ("invalid-times", "Equal time, unreadable host time, host rollback, a missing timestamp, or an unusable timestamp do not advance the clock.",
     "Equal time, unreadable time, host rollback, and unusable timestamps advance the clock."),
    ("future-stamp", "A future saved timestamp suppresses catch-up until host time reaches it.",
     "A future saved timestamp is caught up immediately."),
    ("plausible-corruption", "cannot distinguish a pending clock recovery from a corrupt but plausible timestamp",
     "can distinguish pending clock recovery from every plausible corrupt timestamp"),
    ("halted-clock", "A halted cartridge clock ignores elapsed time",
     "A halted cartridge clock counts elapsed time"),
    ("fast-forward", "fast-forward makes comparison to wall time approximate",
     "fast-forward makes comparison to wall time exact"),
    ("frontend-length", "copies file bytes only up to each exposed region's size and does not tell the core the original file length",
     "passes the original file length to the core and copies all bytes"),
    ("oversized-tail", "oversized .srm or .rtc therefore loses its truncated tail before import",
     "oversized .srm or .rtc retains its truncated tail for later import"),
    ("short-file-suffix", "the untouched suffix remains from the region's prefilled bytes",
     "the untouched suffix is filled from bytes beyond the input file"),
    ("short-srm-suffix", "short .srm keeps the fresh $FF RAM suffix",
     "short .srm keeps the old save's discarded suffix"),
    ("short-rtc-suffix", "short .rtc keeps the adapter's fresh clock block and zero saved-at stamp",
     "short .rtc restores its missing clock bytes from the original file"),
    ("lost-length", "cannot recover the original file length or bytes discarded by truncation",
     "can recover the original file length and all bytes discarded by truncation"),
    ("refusal-buffer", "keeps a refused region's loaded bytes for the session",
     "replaces a refused region's loaded bytes during the session"),
    ("independent-ram", "continue using admitted RAM when the RTC is refused",
     "discard admitted RAM when the RTC is refused"),
    ("whole-region-writeback", "RetroArch writes each entire exposed region back, which the adapter cannot prevent",
     "RetroArch never writes exposed regions back because the adapter prevents it"),
    ("foreign-rtc", "Keep any foreign .rtc as a separate original because RetroArch can rewrite its copy",
     "RetroArch cannot rewrite a foreign .rtc copy and the original need not be kept"),
    ("source-link-121", "[RetroArch v1.21.0 save.c](https://github.com/libretro/RetroArch/blob/v1.21.0/save.c)",
     "[unversioned save source](https://example.invalid/save.c)"),
    ("source-link-122", "[v1.22.2 save.c](https://github.com/libretro/RetroArch/blob/v1.22.2/save.c)",
     "[unversioned save source](https://example.invalid/save.c)"),
    ("harness-scope", "synthetic harness observed the modeled load, truncation, padding, and whole-region write-back sequence",
     "synthetic harness observed an installed RetroArch build and a Steam Deck"),
    ("no-device-run", "did not run an installed RetroArch build or a Steam Deck",
     "ran an installed RetroArch build and a Steam Deck"),
    ("out-of-scope", "makes no claim about save states, installation, release packaging, Deck behavior, or clock-file interoperability",
     "qualifies save states, installation, release packaging, Deck behavior, and clock-file interoperability"),
)


class Reject(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


def normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("`", "")).strip()


def section_from_document(document: str) -> str:
    headings = list(re.finditer(r"(?m)^## Libretro battery saves and cartridge clock\s*$", document))
    if len(headings) != 1:
        raise Reject("note-heading", f"expected exactly one {HEADING!r} section")
    start = headings[0].end()
    following = re.search(r"(?m)^##\s+", document[start:])
    end = start + following.start() if following else len(document)
    return normalized(document[start:end])


def check_section(section: str) -> None:
    missing = [name for name, phrase, _replacement in CLAIMS if phrase not in section]
    if missing:
        raise Reject("note-claim", "section is missing required wording: " + ", ".join(missing))


def run_git(repo: Path, *args: str) -> bytes:
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                                check=False, timeout=10)
    except subprocess.TimeoutExpired as error:
        raise Reject("git-timeout", f"git {' '.join(args[:2])} exceeded 10 seconds") from error
    if result.returncode != 0:
        raise Reject("git-failed", f"git {' '.join(args[:2])} failed")
    return result.stdout


def committed_section(repo: Path, revision: str) -> str:
    if FULL_COMMIT.fullmatch(revision) is None:
        raise Reject("revision-invalid", "--rev must be a full 40-character commit id")
    try:
        resolved = run_git(repo, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}")
    except Reject as error:
        raise Reject("revision-invalid", f"{revision} is not an available commit") from error
    if resolved.decode("ascii", errors="strict").strip() != revision:
        raise Reject("revision-invalid", "--rev did not resolve to the exact full commit id")
    try:
        raw = run_git(repo, "show", f"{revision}:{NOTE_PATH}")
    except Reject as error:
        raise Reject("note-missing", f"{NOTE_PATH} is not present at {revision}") from error
    if len(raw) > MAX_NOTE_BYTES:
        raise Reject("note-size", f"{NOTE_PATH} exceeds {MAX_NOTE_BYTES} bytes")
    try:
        document = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise Reject("note-encoding", f"{NOTE_PATH} is not valid UTF-8") from error
    return section_from_document(document)


def self_test(section: str) -> int:
    # The committed text must pass before mutations are tried.
    check_section(section)
    controls = 0
    for name, phrase, replacement in CLAIMS:
        if section.count(phrase) != 1:
            raise Reject("control-setup", f"{name} must occur exactly once for its mutation controls")
        for label, mutation in (("omission", ""), ("replacement", replacement)):
            mutated = section.replace(phrase, mutation, 1)
            try:
                check_section(mutated)
            except Reject as error:
                if error.code != "note-claim" or name not in error.message:
                    raise Reject("control-wrong-rejection", f"{name} {label} failed for an unrelated reason") from error
            else:
                raise Reject("control-accepted", f"the {name} {label} mutation was accepted")
            controls += 1
    # Required text placed elsewhere in the support ledger cannot satisfy this section's contract.
    try:
        section_from_document("## Other support note\n" + section)
    except Reject as error:
        if error.code != "note-heading":
            raise
    else:
        raise Reject("control-accepted", "claims outside the dedicated heading satisfied the contract")
    return controls + 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rev", required=True, help="full commit whose support ledger is checked")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2],
                        help="repository containing the commit")
    parser.add_argument("--self-test", action="store_true", help="reject each in-memory claim mutation")
    args = parser.parse_args()
    try:
        repo = args.repo.resolve(strict=True)
        section = committed_section(repo, args.rev)
        check_section(section)
        if args.self_test:
            controls = self_test(section)
            print(f"libretro-save-notes controls pass claims={len(CLAIMS)} mutations={controls}")
        else:
            print(f"libretro-save-notes pass revision={args.rev} claims={len(CLAIMS)}")
    except (OSError, Reject, UnicodeError) as error:
        if isinstance(error, Reject):
            print(f"REJECT {error.code}: {error.message}", file=sys.stderr)
        else:
            print(f"REJECT input: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
