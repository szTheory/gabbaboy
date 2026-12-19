#!/usr/bin/env python3
"""Generate the authored compatibility carts in memory.

Every generator returns bytes and writes nothing: the caller writes them into a temporary directory,
so no cart bytes are ever committed. Each cart is a 32 KiB ROM with a valid MBC0 header and a
computed header checksum at $014D, except `refusal_cart()`, whose checksum is deliberately wrong.

`fatal_cart()` returns None: this core has no reachable `IO_DEFERRED_RW` register, so an
unsupported-bus stop cannot be authored. The fatal class is covered by the log parser control
(`compat_log_controls` prints `fatal-parser-only`), and the limitation is recorded in the phase
summary.
"""
import argparse, sys

ROM_BYTES = 32768
ENTRY = bytes((0x00, 0xC3, 0x50, 0x01))  # NOP; JP $0150


def cart(code, mapper=0x00, rom_size_code=0x00, ram_size_code=0x00, cgb_flag=0x00, size=ROM_BYTES):
    """Build one ROM with the entry jump, header facts and the computed header checksum."""
    rom = bytearray(size)
    rom[0x100:0x104] = ENTRY
    rom[0x143] = cgb_flag
    rom[0x147] = mapper
    rom[0x148] = rom_size_code
    rom[0x149] = ram_size_code
    rom[0x150:0x150 + len(code)] = bytes(code)
    rom[0x14D] = (-sum(rom[0x134:0x14D]) - 25) & 0xFF
    return bytes(rom)


def _pattern_code():
    """Draw one black bar over a white screen, then spin."""
    return [
        0x3E, 0xE4, 0xE0, 0x47,              # BGP: shade 3 black, shade 0 white
        0x21, 0x00, 0x80, 0x06, 0x10, 0xAF,  # tile 0: 16 bytes of $00
        0x22, 0x05, 0x20, 0xFC,              # LD (HL+),A; DEC B; JR NZ,-4
        0x3E, 0xFF, 0x06, 0x10,              # tile 1: 16 bytes of $FF
        0x22, 0x05, 0x20, 0xFC,
        0x21, 0x00, 0x98, 0x3E, 0x01, 0x06, 0x14,  # tile map row 0: 20 entries of tile 1
        0x22, 0x05, 0x20, 0xFC,
        0x3E, 0x91, 0xE0, 0x40,              # LCDC on
    ]


def refusal_cart():
    """A valid picture cart whose header checksum is wrong, so the core refuses it."""
    rom = bytearray(uniform_cart())
    rom[0x14D] ^= 0xFF
    return bytes(rom)


def uniform_cart():
    """LCD on, one shade: a picture with a single distinct RGB triple."""
    return cart([
        0x3E, 0xE4, 0xE0, 0x47,              # BGP: all shades white
        0x3E, 0x91, 0xE0, 0x40,              # LCDC on
        0x18, 0xFE,                          # spin
    ])


def frozen_cart():
    """A fixed pattern that never changes: distinct values but a constant digest."""
    return cart(_pattern_code() + [0x18, 0xFE])


def no_input_cart():
    """A fixed pattern that reads the joypad and ignores it, so no button changes the picture."""
    return cart(_pattern_code() + [
        0x3E, 0x10, 0xE0, 0x00,              # select action buttons
        0xF0, 0x00,                          # read JOYP and discard
        0x18, 0xFE,                          # spin
    ])


def lockup_cart(vblanks=0):
    """Execute illegal opcode $D3 at $0150, or after `vblanks` VBlank waits.

    The delayed form polls LY ($FF44) so the stop lands at a chosen frame edge; the adapter logs
    the lockup sentence once and keeps running frames.
    """
    if vblanks <= 0:
        return cart([0xD3])
    if vblanks > 0xFFFF:
        raise ValueError("vblanks must fit in 16 bits")
    code = [
        0x3E, 0x91, 0xE0, 0x40,              # LCDC on
        0x01, vblanks & 0xFF, vblanks >> 8,  # LD BC,vblanks
        # 0x157: wait until LY != 144 (leave VBlank)
        0xF0, 0x44, 0xFE, 0x90, 0x28, 0xFA,
        # 0x15D: wait until LY == 144 (enter the next VBlank)
        0xF0, 0x44, 0xFE, 0x90, 0x20, 0xFA,
        0x0B,                                # DEC BC
        0x78, 0xB1,                          # LD A,B; OR C
        0x20, 0xEF,                          # JR NZ, 0x157
        0xD3,                                # illegal opcode at the edge
    ]
    return cart(code)


def fatal_cart():
    """None: no reachable IO_DEFERRED_RW register exists, so a fatal bus stop cannot be authored."""
    return None


def header_checksum(rom):
    return (-sum(rom[0x134:0x14D]) - 25) & 0xFF


def self_test():
    controls = 0
    cases = (
        ("uniform", uniform_cart(), True),
        ("frozen", frozen_cart(), True),
        ("no-input", no_input_cart(), True),
        ("lockup", lockup_cart(), True),
        ("edge", lockup_cart(598), True),
        ("refusal", refusal_cart(), False),
    )
    for name, rom, valid in cases:
        if len(rom) != ROM_BYTES:
            print("authored-carts self-test FAIL %s size=%d" % (name, len(rom)))
            return 1
        if (header_checksum(rom) == rom[0x14D]) != valid:
            print("authored-carts self-test FAIL %s checksum validity wrong" % name)
            return 1
        controls += 1
    if lockup_cart()[0x150] != 0xD3 or lockup_cart(598)[0x168] != 0xD3:
        print("authored-carts self-test FAIL lockup opcode is not at the expected offset")
        return 1
    controls += 1
    if fatal_cart() is not None:
        print("authored-carts self-test FAIL fatal_cart must be None on this core")
        return 1
    controls += 1
    print("PASS authored carts controls=%d" % controls)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    parser.error("--self-test is the only mode; generators are imported by the tests")
    return 2


if __name__ == "__main__":
    sys.exit(main())
