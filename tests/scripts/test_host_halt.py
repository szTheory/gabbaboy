#!/usr/bin/env python3
"""HALT-per-frame, stopped and locked guests in gabbaboy-runner host mode (HOST-02, D-08, D-09).

    python3 -I test_host_halt.py --runner PATH --work DIR --scenario NAME

Each scenario runs a real runner process on an authored cart and prints `host-halt scenario=<name> pass`
or `FAIL <name>: <why>` (exit 1). The HALT carts count VBlanks in cartridge RAM, so the saved file shows
how much guest time the requested frames covered.
"""
from __future__ import annotations

import argparse
import importlib.util
import shutil
import sys
from pathlib import Path

if not __debug__:
    raise SystemExit("test_host_halt refuses to run under python -O")

_spec = importlib.util.spec_from_file_location(
    "host_fixture", Path(__file__).resolve().with_name("host_fixture.py"))
host_fixture = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(host_fixture)

MBC1_RAM_BATTERY = 0x03
RAM_8K = 0x02
RUN_TIMEOUT = 40.0
HALT_FRAMES = 120
FEWEST_VBLANKS = 118
MOST_VBLANKS = 121
# Short of the 16-frame quiet flush, so the final flush is the one that writes the image.
QUIET_FRAMES = 10


class Failure(Exception):
    pass


def require(condition: bool, why: str) -> None:
    if not condition:
        raise Failure(why)


def run(runner: str, work: Path, kind: str, frames: int) -> tuple[str, bytes]:
    """Runs `kind` for `frames` frames on a fresh save; returns (stderr, saved image)."""
    base = work / kind
    saves = base / "saves"
    saves.mkdir(parents=True)
    rom = base / f"{kind}.gb"
    rom.write_bytes(host_fixture.build_rom(kind, MBC1_RAM_BATTERY, RAM_8K))
    code, _out, err = host_fixture.run_runner(
        runner, ["--rom", str(rom), "--save-dir", str(saves), "--frames", str(frames)],
        str(base), RUN_TIMEOUT)
    require(code == 0, f"{kind}: exit {code}, expected 0: {err.strip()!r}")
    require(f"gbb-host: exit status=clean reason=frames stopped_at_frame={frames} " in err,
            f"{kind}: the run did not end after {frames} frames: {err.strip()!r}")
    image = saves / f"{kind}.sav"
    require(image.is_file(), f"{kind}: no .sav")
    return err, image.read_bytes()


def halt_frames(runner: str, work: Path, kind: str) -> None:
    _err, image = run(runner, work, kind, HALT_FRAMES)
    counted = image[0] | image[1] << 8
    require(FEWEST_VBLANKS <= counted <= MOST_VBLANKS,
            f"counted {counted} VBlanks in {HALT_FRAMES} frames, "
            f"expected {FEWEST_VBLANKS}..{MOST_VBLANKS}")


def frames_vblank(runner: str, work: Path) -> None:
    halt_frames(runner, work, "halt-vblank")


def frames_timer(runner: str, work: Path) -> None:
    halt_frames(runner, work, "halt-vblank-timer")


def lockup_continues(runner: str, work: Path) -> None:
    """A locked or stopped guest runs the requested frames; only the lockup is reported, once."""
    err, image = run(runner, work, "illegal-opcode", QUIET_FRAMES)
    lockups = [line for line in err.splitlines() if line.startswith("gbb-host: lockup ")]
    require(lockups == ["gbb-host: lockup opcode=0xD3 pc=0x015A"],
            f"expected one lockup line, got {lockups}")
    require(f"gbb-host: flush reason=final frame={QUIET_FRAMES} result=written" in err,
            f"the final flush was not written: {err.strip()!r}")
    require(image[0] == 0x5A, "the guest's write before the lockup was not flushed")

    err, image = run(runner, work, "stop", QUIET_FRAMES)
    require("gbb-host: lockup " not in err, f"a stopped guest reported a lockup: {err.strip()!r}")
    require(image[0] == 0x5A, "the guest's write before STOP was not flushed")


SCENARIOS = {
    "frames-vblank": frames_vblank,
    "frames-timer": frames_timer,
    "lockup-continues": lockup_continues,
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runner", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--scenario", required=True, choices=sorted(SCENARIOS))
    options = parser.parse_args()
    work = Path(options.work)
    try:
        if work.exists():
            shutil.rmtree(work)
        work.mkdir(parents=True)
        SCENARIOS[options.scenario](options.runner, work)
    except Failure as failure:
        print(f"FAIL {options.scenario}: {failure}")
        return 1
    except Exception as error:  # a harness defect must fail loudly, never pass
        print(f"FAIL {options.scenario}: {type(error).__name__}: {error}")
        return 1
    print(f"host-halt scenario={options.scenario} pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
