#!/usr/bin/env python3
"""Generate the authored compatibility carts in memory.

Every generator returns bytes and writes nothing: the caller writes them into a temporary directory,
so no cart bytes are ever committed. Each cart is a 32 KiB ROM with a valid MBC0 header and a
computed header checksum at $014D, except `refusal_cart()`, whose checksum is deliberately wrong,
and `timer_cart()`, which declares MBC1+RAM+BATTERY so it can expose an SRAM counter.

The responsiveness carts are `tone_cart()` (a square wave and picture that follow A),
`silence_cart()` (a fixed picture with no APU writes) and `timer_cart()` (one counter increment per
VBlank, mirrored into SRAM).

`input_probe_cart()` records both P1 nibbles and IF in cartridge RAM, so the lane can prove the core
delivered each press; `b_only_cart()` answers only the B button, so it fails the three-button
measurement and passes the eight-button one.

`line72_cart(mode)` is the frame-alignment cart: `deferred` polls LY at line 72 and writes the visible
change from the VBlank handler after line 144; `immediate_112`, `immediate_113` and `immediate_143`
poll that line and write the change immediately. A bounded LCD-off delay before the LCD is enabled
sets the fixed-tick call boundary into the mid-frame window (line ~72..112) that the diagnosed
frame-complete defect describes, so the deferred cart presents 3 frames against the immediate cases'
1 on the pre-fix core. The cart only measures; it never changes the core or the state format.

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


def input_probe_cart():
    """Record both P1 nibbles and IF in cartridge RAM, and black the screen on any press.

    Each pass selects the action buttons, reads P1, selects the directions, reads P1, and stores
    the two active-low nibbles plus IF ($FF0F) at SRAM $A000-$A002. The header declares
    MBC1+RAM+BATTERY with 8 KiB of RAM, and the cart enables cartridge RAM before the loop, so the
    lane can read the record through `retro_get_memory_data`. BGP is black when any of the eight
    bits is low and white otherwise, so any delivered press changes the picture.
    """
    return cart([
        0x3E, 0x0A, 0xEA, 0x00, 0x00,        # enable cartridge RAM
        0x3E, 0x91, 0xE0, 0x40,              # LCDC on
        0x3E, 0x10, 0xE0, 0x00,              # loop: select action buttons
        0xF0, 0x00, 0xE6, 0x0F,              # A = P1 & $0F (action nibble)
        0xEA, 0x00, 0xA0,                    # SRAM $A000 = action nibble
        0x47,                                # B = action nibble
        0x3E, 0x20, 0xE0, 0x00,              # select directions
        0xF0, 0x00, 0xE6, 0x0F,              # A = P1 & $0F (direction nibble)
        0xEA, 0x01, 0xA0,                    # SRAM $A001 = direction nibble
        0x4F,                                # C = direction nibble
        0xF0, 0x0F, 0xEA, 0x02, 0xA0,        # SRAM $A002 = IF
        0x78, 0xA1, 0xFE, 0x0F,              # A = B&C; CP $0F (both nibbles active-low)
        0x3E, 0xE4,                          # assume white
        0x28, 0x02,                          # JR Z, draw (no bit low)
        0x3E, 0xFF,                          # any press: black
        0xE0, 0x47,                          # draw: BGP
        0x18, 0xD5,                          # JR loop
    ], mapper=0x03, ram_size_code=0x02)


def b_only_cart():
    """Animate SCX and answer only the B button, so a three-button measurement misses the response.

    Rungs 2 and 3 pass because SCX increments every pass. The BGP is white while B is held and black
    while it is released; the cart never reads Start, A or a direction, so those presses change nothing.
    """
    return cart(_pattern_code() + [
        0xF0, 0x43,                          # loop: A = SCX
        0x3C,                                # INC A
        0xE0, 0x43,                          # SCX = A
        0x3E, 0x10, 0xE0, 0x00,              # select action buttons
        0xF0, 0x00, 0xE6, 0x02,              # A = P1 & $02 (B): zero while B is held
        0x28, 0x06,                          # JR Z, held
        0x3E, 0xFF, 0xE0, 0x47,              # released: BGP black
        0x18, 0xEB,                          # JR loop
        0x3E, 0xE4, 0xE0, 0x47,              # held: BGP white
        0x18, 0xE5,                          # JR loop
    ])


def tone_cart():
    """A square wave whose pitch and picture follow A, so input changes both frame and audio.

    The APU is triggered once at boot; the loop only writes when the button state changes, so an
    idle run keeps one continuous tone. A press mutes channel 1 and blacks the screen; a release
    re-triggers the tone and restores white. The previous state lives in WRAM $C000.
    """
    return cart([
        0x3E, 0xE4, 0xE0, 0x47,              # 0x150: BGP white
        0x3E, 0xF3, 0xE0, 0x12,              # 0x154: NR12 envelope, volume 15
        0x3E, 0x00, 0xE0, 0x13,              # 0x158: NR13 frequency low
        0x3E, 0x87, 0xE0, 0x14,              # 0x15C: NR14 trigger, frequency high
        0xAF,                                # 0x160: XOR A
        0xEA, 0x00, 0xC0,                    # 0x161: previous state = 0
        0x3E, 0x10, 0xE0, 0x00,              # 0x164: loop: select action buttons
        0xF0, 0x00,                          # 0x168: read JOYP
        0xE6, 0x01,                          # 0x16A: A button bit
        0x47,                                # 0x16C: B = current
        0xFA, 0x00, 0xC0,                    # 0x16D: A = previous
        0xB8,                                # 0x170: CP B
        0x28, 0x1D,                          # 0x171: JR Z, skip (0x190)
        0x78,                                # 0x173: A = current
        0xEA, 0x00, 0xC0,                    # 0x174: previous = current
        0x78,                                # 0x177: A = current
        0xA7,                                # 0x178: AND A
        0x28, 0x09,                          # 0x179: JR Z, released (0x184)
        0x3E, 0xFF, 0xE0, 0x47,              # 0x17B: pressed: BGP black
        0xAF,                                # 0x17F: XOR A
        0xE0, 0x12,                          # 0x180: NR12 = 0 (mute)
        0x18, 0x0C,                          # 0x182: JR skip (0x190)
        0x3E, 0xE4, 0xE0, 0x47,              # 0x184: released: BGP white
        0x3E, 0xF3, 0xE0, 0x12,              # 0x188: NR12 envelope
        0x3E, 0x87, 0xE0, 0x14,              # 0x18C: NR14 trigger
        0x18, 0xD2,                          # 0x190: JR loop (0x164)
    ])


def silence_cart():
    """LCD on and a fixed picture with no APU writes, so the audio path stays silent."""
    return cart(_pattern_code() + [0x18, 0xFE])


def _scroll_loop():
    """Increment SCX every pass so the measured picture keeps changing."""
    return [
        0xF0, 0x43,                          # A = SCX
        0x3C,                                # INC A
        0xE0, 0x43,                          # SCX = A
        0x18, 0xF9,                          # JR loop
    ]


def _late_dac_pulse_code(nr51=0xFF):
    """Channel 1 triggered with its DAC off, then a late DAC-on NR12 write and a scrolling loop."""
    return _pattern_code() + [
        0x3E, 0x80, 0xE0, 0x26,              # NR52 on
        0x3E, 0x77, 0xE0, 0x24,              # NR50 $77
        0x3E, nr51, 0xE0, 0x25,              # NR51
        0x3E, 0x00, 0xE0, 0x13,              # NR13 = 0
        0xAF, 0xE0, 0x12,                    # NR12 = 0 (DAC off)
        0x3E, 0x87, 0xE0, 0x14,              # NR14 trigger
        0x3E, 0xF3, 0xE0, 0x12,              # NR12 = $F3 (DAC on, after the trigger)
        0x3E, 0xF3, 0xE0, 0x12,              # loop: refresh NR12 (late DAC on)
    ] + _scroll_loop()[:-2] + [
        0x18, 0xF5,                          # JR loop
    ]


def late_dac_pulse_cart():
    """Trigger channel 1 with its DAC off, then turn the DAC on in a later write.

    The trigger (NR14 = $87) happens while NR12 is 0, so the channel is disabled at the trigger.
    The later NR12 = $F3 is the DAC-on write that must re-enable the triggered channel. The loop
    refreshes NR12 so the envelope never runs down, and increments SCX so rungs 2 and 3 pass.
    """
    return cart(_late_dac_pulse_code(0xFF))


def stereo_pan_cart():
    """The late-DAC pulse routed to one side only, so a rung-4 pass cannot be a routing artifact."""
    return cart(_late_dac_pulse_code(0x01))


def _late_dac_wave_code(nr51=0xFF):
    """Channel 3 triggered with its DAC off, then a late DAC-on NR30 write and a scrolling loop."""
    head = _pattern_code() + [
        0x3E, 0x80, 0xE0, 0x26,              # NR52 on
        0x3E, 0x77, 0xE0, 0x24,              # NR50 $77
    ]
    if nr51 is not None:
        head += [0x3E, nr51, 0xE0, 0x25]      # NR51 (omitted leaves boot $F3)
    return head + [
        0x21, 0x30, 0xFF, 0x06, 0x08, 0x3E, 0xFF,  # wave RAM: 8 bytes $FF
        0x22, 0x05, 0x20, 0xFC,
        0x06, 0x08, 0xAF, 0x22, 0x05, 0x20, 0xFC,  # wave RAM: 8 bytes $00
        0x3E, 0x00, 0xE0, 0x1A,              # NR30 = 0 (DAC off)
        0x3E, 0x00, 0xE0, 0x1D,              # NR33 = 0
        0x3E, 0x87, 0xE0, 0x1E,              # NR34 trigger
        0x3E, 0x80, 0xE0, 0x1A,              # NR30 = $80 (DAC on, after the trigger)
        0x3E, 0x20, 0xE0, 0x1C,              # NR32 level
    ] + _scroll_loop()


def late_dac_wave_cart():
    """Trigger channel 3 with its DAC off, then turn the DAC on in a later write.

    The trigger (NR34 = $87) happens while NR30 is 0, so the channel is disabled at the trigger.
    The later NR30 = $80 must re-enable it. Wave RAM is a square pattern so the pitch is visible.
    """
    return cart(_late_dac_wave_code(0xFF))


def wave_only_cart():
    """The late-DAC wave channel with no NR51 write: boot $F3 routes CH3 left only."""
    return cart(_late_dac_wave_code(None))


def late_dac_noise_cart():
    """Trigger the noise channel with its DAC off, then turn the DAC on in a later write.

    The trigger (NR44 = $80) happens while NR42 is 0, so the channel is disabled at the trigger.
    The later NR42 = $F3 must re-enable it. The loop refreshes NR42 so the envelope never runs down.
    """
    return cart(_pattern_code() + [
        0x3E, 0x80, 0xE0, 0x26,              # NR52 on
        0x3E, 0x77, 0xE0, 0x24,              # NR50 $77
        0x3E, 0xFF, 0xE0, 0x25,              # NR51 $FF
        0xAF, 0xE0, 0x21,                    # NR42 = 0 (DAC off)
        0x3E, 0x69, 0xE0, 0x22,              # NR43 polynomial
        0x3E, 0x80, 0xE0, 0x23,              # NR44 trigger
        0x3E, 0xF3, 0xE0, 0x21,              # NR42 = $F3 (DAC on, after the trigger)
        0x3E, 0xF3, 0xE0, 0x21,              # loop: refresh NR42 (late DAC on)
    ] + _scroll_loop()[:-2] + [
        0x18, 0xF5,                          # JR loop
    ])


def timer_cart():
    """Increment a 16-bit WRAM counter every VBlank and mirror both bytes into cartridge RAM.

    The timer step reads the little-endian counter from SRAM, so the cart's known one-per-VBlank
    rate pins the expected value over hundreds of frames. The header declares MBC1+RAM+BATTERY
    with 8 KiB of cartridge RAM.
    """
    return cart([
        0x3E, 0x0A, 0xEA, 0x00, 0x00,        # 0x150: enable cartridge RAM
        0xF0, 0x44,                          # 0x155: loop: A = LY
        0xFE, 0x90,                          # 0x157: CP $90
        0x20, 0xFA,                          # 0x159: JR NZ, loop
        0xFA, 0x00, 0xC0,                    # 0x15B: A = counter low
        0x3C,                                # 0x15E: counter low += 1
        0xEA, 0x00, 0xC0,                    # 0x15F: WRAM low = A
        0xEA, 0x00, 0xA0,                    # 0x162: SRAM low = A
        0x20, 0x0A,                          # 0x165: JR NZ, done (no carry)
        0xFA, 0x01, 0xC0,                    # 0x167: A = counter high
        0x3C,                                # 0x16A: counter high += 1
        0xEA, 0x01, 0xC0,                    # 0x16B: WRAM high = A
        0xEA, 0x01, 0xA0,                    # 0x16E: SRAM high = A
        0xF0, 0x44,                          # 0x171: done: wait for LY to leave VBlank
        0xFE, 0x90,                          # 0x173: CP $90
        0x28, 0xFA,                          # 0x175: JR Z, 0x171
        0x18, 0xDC,                          # 0x177: JR loop (0x155)
    ], mapper=0x03, ram_size_code=0x02)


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


LINE72_BASE = 0x150
# LCD-off delay iterations. The run loop consumes a fixed FRAME_TICKS per call, so a cart that keeps
# the LCD on lands its call boundary at line ~0; holding the LCD off for part of the first call moves
# that boundary to line ~92, the mid-frame phase the frame-complete defect describes. That window
# (line 72..112) makes the deferred poll at 72 fall after line 144 while the immediate polls at
# 112/113/143 stay before it, which is exactly the 3-vs-1 differential.
LINE72_PHASE_DELAY = 1000


def _assemble(items):
    """Resolve a tiny label list to code bytes: ('label', name), ('bytes', [...]), ('jr', cond, name)."""
    labels, address = {}, LINE72_BASE
    for item in items:
        if item[0] == "label":
            labels[item[1]] = address
        elif item[0] == "bytes":
            address += len(item[1])
        else:  # ("jr", cond, name)
            address += 2
    code, address = [], LINE72_BASE
    for item in items:
        if item[0] == "label":
            continue
        if item[0] == "bytes":
            code += item[1]
            address += len(item[1])
        else:
            _, condition, name = item
            offset = labels[name] - (address + 2)
            if not -128 <= offset <= 127:
                raise ValueError("line72 JR out of range to %s" % name)
            code += [{"nz": 0x20, "z": 0x28, "": 0x18}[condition], offset & 0xFF]
            address += 2
    return code


def _line72_init():
    """Hold the PPU off for a bounded delay, then enable the LCD, setting the call-boundary phase."""
    n = LINE72_PHASE_DELAY
    return [
        ("bytes", [0x3E, 0x00, 0xE0, 0x40]),            # LCDC=0: freeze the PPU for the delay
        ("bytes", [0x01, n & 0xFF, n >> 8]),            # LD BC, delay
        ("label", "delay"),
        ("bytes", [0x0B, 0x78, 0xB1]),                  # DEC BC; LD A,B; OR C
        ("jr", "nz", "delay"),
        ("bytes", [0x3E, 0x91, 0xE0, 0x40]),            # LCDC=0x91: LCD on
    ]


def _line72_poll(line):
    """Poll LY ($FF44) until `line`, then read the A button into A."""
    return [
        ("label", "wait"),
        ("bytes", [0xF0, 0x44, 0xFE, line]),            # A = LY; CP line
        ("jr", "nz", "wait"),
        ("bytes", [0x3E, 0x10, 0xE0, 0x00, 0xF0, 0x00, 0xE6, 0x01]),  # read the A button
    ]


def _line72_deferred_code():
    """Poll line 72, remember the press, and write the change from the VBlank handler after line 144."""
    return _line72_init() + _line72_poll(72) + [
        ("bytes", [0xEA, 0x00, 0xC0]),                  # pending = A (WRAM)
        ("label", "vblank"),
        ("bytes", [0xF0, 0x44, 0xFE, 0x90]),            # A = LY; CP 144
        ("jr", "nz", "vblank"),
        ("bytes", [0xFA, 0x00, 0xC0, 0xA7]),            # A = pending; AND A
        ("jr", "z", "white"),
        ("bytes", [0x3E, 0xFF, 0xE0, 0x47]),            # pressed: BGP black
        ("jr", "", "loop"),
        ("label", "white"),
        ("bytes", [0x3E, 0xE4, 0xE0, 0x47]),            # released: BGP white
        ("label", "loop"),
        ("jr", "", "wait"),
    ]


def _line72_immediate_code(line):
    """Poll `line` and write the change straight after the poll."""
    return _line72_init() + _line72_poll(line) + [
        ("bytes", [0xA7]),                              # AND A
        ("jr", "z", "white"),
        ("bytes", [0x3E, 0xFF, 0xE0, 0x47]),            # pressed: BGP black
        ("jr", "", "loop"),
        ("label", "white"),
        ("bytes", [0x3E, 0xE4, 0xE0, 0x47]),            # released: BGP white
        ("label", "loop"),
        ("jr", "", "wait"),
    ]


def line72_cart(mode):
    """Build the frame-alignment cart for `deferred`, `immediate_112`, `immediate_113` or `immediate_143`."""
    if mode == "deferred":
        code = _line72_deferred_code()
    elif mode.startswith("immediate_"):
        code = _line72_immediate_code(int(mode.split("_", 1)[1]))
    else:
        raise ValueError("unknown line72 mode: %s" % mode)
    return cart(_assemble(code))



def header_checksum(rom):
    return (-sum(rom[0x134:0x14D]) - 25) & 0xFF


def self_test():
    controls = 0
    cases = (
        ("uniform", uniform_cart(), True),
        ("frozen", frozen_cart(), True),
        ("no-input", no_input_cart(), True),
        ("input-probe", input_probe_cart(), True),
        ("b-only", b_only_cart(), True),
        ("tone", tone_cart(), True),
        ("silence", silence_cart(), True),
        ("late-dac-pulse", late_dac_pulse_cart(), True),
        ("late-dac-wave", late_dac_wave_cart(), True),
        ("late-dac-noise", late_dac_noise_cart(), True),
        ("stereo-pan", stereo_pan_cart(), True),
        ("wave-only", wave_only_cart(), True),
        ("timer", timer_cart(), True),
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
    if b"\xE0\x12" not in tone_cart() or b"\xE0\x47" not in tone_cart():
        print("authored-carts self-test FAIL tone cart does not write NR12 and BGP")
        return 1
    controls += 1
    if (timer_cart()[0x147] != 0x03 or timer_cart()[0x149] != 0x02
            or b"\xEA\x00\xA0" not in timer_cart() or b"\xEA\x01\xA0" not in timer_cart()):
        print("authored-carts self-test FAIL timer cart header or SRAM write is wrong")
        return 1
    controls += 1
    probe = input_probe_cart()
    if (probe[0x147] != 0x03 or probe[0x149] != 0x02
            or b"\xEA\x00\xA0" not in probe or b"\xEA\x01\xA0" not in probe
            or b"\xEA\x02\xA0" not in probe):
        print("authored-carts self-test FAIL probe cart header or SRAM writes are wrong")
        return 1
    controls += 1
    b_only = b_only_cart()
    if b"\xF0\x43" not in b_only or b"\xE6\x02" not in b_only or b"\xE0\x47" not in b_only:
        print("authored-carts self-test FAIL b-only cart does not scroll and read B")
        return 1
    controls += 1
    for name, rom, trigger, dac in (
            ("late-dac-pulse", late_dac_pulse_cart(), 0x14, 0x12),
            ("late-dac-wave", late_dac_wave_cart(), 0x1E, 0x1A),
            ("late-dac-noise", late_dac_noise_cart(), 0x23, 0x21),
            ("stereo-pan", stereo_pan_cart(), 0x14, 0x12),
            ("wave-only", wave_only_cart(), 0x1E, 0x1A)):
        trigger_at = rom.find(bytes((0xE0, trigger)))
        dac_on_at = rom.rfind(bytes((0xE0, dac)))
        if trigger_at < 0 or dac_on_at <= trigger_at:
            print("authored-carts self-test FAIL %s DAC-on write does not follow the trigger" % name)
            return 1
        controls += 1
    if fatal_cart() is not None:
        print("authored-carts self-test FAIL fatal_cart must be None on this core")
        return 1
    controls += 1
    for mode in ("deferred", "immediate_112", "immediate_113", "immediate_143"):
        rom = line72_cart(mode)
        if len(rom) != ROM_BYTES:
            print("authored-carts self-test FAIL line72 %s size=%d" % (mode, len(rom)))
            return 1
        if header_checksum(rom) != rom[0x14D]:
            print("authored-carts self-test FAIL line72 %s header checksum is wrong" % mode)
            return 1
        controls += 1
    if line72_cart("deferred") == line72_cart("immediate_112"):
        print("authored-carts self-test FAIL the deferred and immediate line72 carts are identical")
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
