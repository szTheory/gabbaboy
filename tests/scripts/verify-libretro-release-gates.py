#!/usr/bin/env python3
"""Prove the libretro release gates fail closed: the Flatpak smoke, the promotion refusals and the release notes."""

from __future__ import annotations

import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
SMOKE = ROOT / ".github/scripts/smoke-libretro-flatpak.sh"
PROMOTE = ROOT / ".github/scripts/promote-libretro-draft.py"
ARCHIVE = "gabbaboy-libretro-linux-x64.tar.gz"
# Everything the smoke script runs before it looks for Flatpak. sha256sum is supplied below, not borrowed.
SMOKE_TOOLS = ("bash", "dirname", "mktemp", "rm")


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise SystemExit(f"FAIL: libretro release gates: {reason}")


def smoke_without_flatpak(scratch: Path) -> None:
    tools = scratch / "bin"
    tools.mkdir()
    for name in SMOKE_TOOLS:
        found = shutil.which(name)
        require(found is not None, f"host tool is unavailable: {name}")
        (tools / name).symlink_to(found)
    sha256sum = tools / "sha256sum"
    sha256sum.write_text(f"#!{sys.executable}\nimport hashlib, sys\n"
                         "print(hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest() + '  ' + sys.argv[1])\n")
    sha256sum.chmod(0o700)
    package = scratch / "package"
    package.mkdir()
    (package / ARCHIVE).write_bytes(b"dummy package\n")
    digest = hashlib.sha256(b"dummy package\n").hexdigest()
    (package / f"{ARCHIVE}.sha256").write_text(f"{digest}  {ARCHIVE}\n")
    environment = {"PATH": str(tools), "TMPDIR": str(scratch), "HOME": str(scratch)}
    result = subprocess.run([str(tools / "bash"), str(SMOKE), str(package)], capture_output=True, text=True,
                            check=False, timeout=30, env=environment)
    require(result.returncode != 0, "the package smoke passed with Flatpak absent")
    require("libretro-flatpak unavailable: Flatpak is absent from the runner" in result.stderr,
            "the package smoke failed for another reason: " + result.stderr.strip()[:300])


def release_notes_require_correction(scratch: Path) -> None:
    path = ROOT / "tests/scripts/verify-v02-adoption.py"
    spec = importlib.util.spec_from_file_location("gbb_adoption", path)
    require(spec is not None and spec.loader is not None, "the adoption checker could not be loaded")
    adoption = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adoption)
    support = adoption.support_ledger_module()
    version = "0.6.1"
    notes = adoption.release_notes_self_test_fixture(ROOT, ROOT, None, version, f"docs/support/v{version}.md")
    target = scratch / "notes.md"
    for sentence, reason in (
        (None, None),
        (support.V061_PITCH_SENTENCE, "release-notes-pitch-correction-missing"),
        (support.V061_UNPUBLISHED_SENTENCE, "release-notes-unpublished-draft-missing"),
    ):
        if sentence is not None:
            require(notes.count(sentence) == 1, "the release-notes fixture lost a required sentence")
        target.write_text(notes if sentence is None else notes.replace(sentence, ""), encoding="utf-8")
        try:
            adoption.check_release_notes(target, ROOT, version_override=version)
        except adoption.ContractError as error:
            require(reason is not None and reason in str(error), f"release notes were refused for: {error}")
        else:
            require(reason is None, f"release notes without a required sentence passed: {reason}")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="gabbaboy-release-gates.") as temporary:
        scratch = Path(temporary)
        smoke_without_flatpak(scratch)
        release_notes_require_correction(scratch)
    result = subprocess.run([sys.executable, "-I", "-B", str(PROMOTE), "--self-test"],
                            capture_output=True, text=True, check=False, timeout=240)
    require(result.returncode == 0, "promotion self-test failed: " + (result.stdout + result.stderr).strip()[-500:])
    print(result.stdout.strip())
    print("PASS: libretro release gates smoke=fail-closed release_notes_controls=2")
    return 0


if __name__ == "__main__":
    sys.exit(main())
