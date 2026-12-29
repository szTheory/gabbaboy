"""Original synthetic ROMs and a bounded runner helper shared by the host-mode harnesses.

Stdlib only. Load it from a `python3 -I` script with importlib (isolated mode disables sibling
imports):

    spec = importlib.util.spec_from_file_location("host_fixture", Path(__file__).with_name("host_fixture.py"))

Every ROM is generated here from a few bytes of hand-assembled Game Boy code, so no third-party
image is involved and nothing binary is committed. A build step that needs one ROM on disk runs
`python3 -I host_fixture.py <kind> <cart-type> <ram-code> <out>`.
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys

if not __debug__:  # the harnesses check explicitly, never with assert, but -O is refused anyway
    raise SystemExit("host_fixture refuses to run under python -O")

KINDS = ("counter", "write5a", "idle", "spin-increment", "illegal-opcode",
         "halt-vblank", "halt-vblank-timer", "stop")

# Hand-assembled SM83 programs placed at $0150. Each enables cartridge RAM
# (ld a,$0A; ld ($0000),a); unless noted it ends in a one-instruction spin (jr -2).
_ENABLE_RAM = bytes([0x3E, 0x0A, 0xEA, 0x00, 0x00])
_SPIN = bytes([0x18, 0xFE])


def _halt_loop(tac: int, ie: int) -> bytes:
    """A guest that sleeps in HALT and is woken by the interrupts named in `ie`."""
    return (bytes([0xF3, 0x31, 0xFF, 0xDF])        # di; ld sp,$DFFF
            + _ENABLE_RAM
            + bytes([0xAF,                         # xor a
                     0xEA, 0x00, 0xA0,             # ld ($A000),a
                     0xEA, 0x01, 0xA0,             # ld ($A001),a
                     0xE0, 0x06,                   # ldh (TMA),a
                     0xE0, 0x0F,                   # ldh (IF),a
                     0x3E, tac, 0xE0, 0x07,        # ld a,tac; ldh (TAC),a
                     0x3E, ie, 0xE0, 0xFF,         # ld a,ie; ldh (IE),a
                     0xFB,                         # ei
                     0x76, 0x18, 0xFD]))           # halt; jr -3


_PROGRAMS = {
    # ld a,($A000); inc a; jr nz,+2; ld a,$01; ld ($A000),a; spin.
    # 0xFF wraps to 0x00 and is replaced by 0x01, so the counter never stores 0.
    "counter": _ENABLE_RAM + bytes([0xFA, 0x00, 0xA0, 0x3C, 0x20, 0x02, 0x3E, 0x01,
                                    0xEA, 0x00, 0xA0]) + _SPIN,
    # ld a,$5A; ld ($A000),a; spin.
    "write5a": _ENABLE_RAM + bytes([0x3E, 0x5A, 0xEA, 0x00, 0xA0]) + _SPIN,
    # Touches no cartridge RAM.
    "idle": _SPIN,
    # Never settles: increments the 16-bit little-endian value at $A000/$A001 in a tight loop, so
    # cartridge RAM differs at every frame boundary (the signal rows need an image that a partial
    # frame, a missed flush or a stale flush would visibly change).
    #   loop: ld a,($A000); inc a; ld ($A000),a; jr nz,loop; ld a,($A001); inc a; ld ($A001),a; jr loop
    "spin-increment": _ENABLE_RAM + bytes([0xFA, 0x00, 0xA0, 0x3C, 0xEA, 0x00, 0xA0, 0x20, 0xF7,
                                           0xFA, 0x01, 0xA0, 0x3C, 0xEA, 0x01, 0xA0, 0x18, 0xEE]),
    # ld a,$5A; ld ($A000),a; then opcode $D3, which the SM83 leaves undefined: the core stops.
    "illegal-opcode": _ENABLE_RAM + bytes([0x3E, 0x5A, 0xEA, 0x00, 0xA0, 0xD3]),
    # HALT once per frame: only VBlank wakes the CPU.
    "halt-vblank": _halt_loop(0x00, 0x01),
    # About eighteen HALTs per frame: the timer (TAC $05) also wakes the CPU.
    "halt-vblank-timer": _halt_loop(0x05, 0x05),
    # ld a,$5A; ld ($A000),a; stop. No button is held, so the machine stays stopped.
    "stop": _ENABLE_RAM + bytes([0x3E, 0x5A, 0xEA, 0x00, 0xA0, 0x10, 0x00]) + _SPIN,
}

# Both HALT guests count VBlanks in the little-endian word at $A000/$A001, so cartridge RAM shows
# how many guest frames ran. $0040 jumps to the counter at $0200; the timer handler only returns.
_HALT_VECTORS = {
    0x40: bytes([0xC3, 0x00, 0x02]),                     # jp $0200
    0x50: bytes([0xD9]),                                 # reti
    0x200: bytes([0xF5, 0xE5, 0x21, 0x00, 0xA0, 0x34,    # push af; push hl; ld hl,$A000; inc (hl)
                  0x20, 0x02, 0x23, 0x34,                # jr nz,+2; inc hl; inc (hl)
                  0xE1, 0xF1, 0xD9]),                    # pop hl; pop af; reti
}
_VECTORS = {"halt-vblank": _HALT_VECTORS, "halt-vblank-timer": _HALT_VECTORS}


def header_checksum(rom: bytearray) -> int:
    """Header checksum over $0134..$014C, as the boot ROM computes it."""
    total = 0
    for index in range(0x134, 0x14D):
        total = (total - rom[index] - 1) & 0xFF
    return total


def build_rom(kind: str, cart_type: int, ram_code: int, rom_code: int = 0) -> bytes:
    """A header-valid ROM of 32768 << rom_code bytes whose program is `kind`."""
    if kind not in _PROGRAMS:
        raise ValueError(f"unknown ROM kind {kind!r}")
    if not 0 <= rom_code <= 8:
        raise ValueError("rom_code out of range")
    rom = bytearray(32768 << rom_code)
    rom[0x100:0x104] = bytes([0x00, 0xC3, 0x50, 0x01])  # nop; jp $0150
    rom[0x147] = cart_type
    rom[0x148] = rom_code
    rom[0x149] = ram_code
    program = _PROGRAMS[kind]
    rom[0x150:0x150 + len(program)] = program
    for address, code in _VECTORS.get(kind, {}).items():
        rom[address:address + len(code)] = code
    rom[0x14D] = header_checksum(rom)
    return bytes(rom)


def run_runner(runner: str, args: list[str], cwd: str, timeout: float) -> tuple[int, str, str]:
    """Runs the runner with a hard time bound. On expiry the whole process group is killed and
    TimeoutError is raised, so a hung runner can never wedge a test."""
    process = subprocess.Popen(
        [runner, *args],
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=(os.name != "nt"),
    )
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as error:
        try:
            if os.name == "nt":
                process.kill()
            else:
                os.killpg(process.pid, signal.SIGKILL)
        except OSError:
            pass
        process.communicate()
        raise TimeoutError(f"runner exceeded {timeout} s") from error
    return process.returncode, stdout, stderr


def main(argv: list[str]) -> int:
    if len(argv) != 5:
        print("usage: host_fixture.py <kind> <cart-type> <ram-code> <out>", file=sys.stderr)
        return 2
    with open(argv[4], "wb") as handle:
        handle.write(build_rom(argv[1], int(argv[2], 0), int(argv[3], 0)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
