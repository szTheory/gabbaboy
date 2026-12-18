#!/usr/bin/env python3
"""Self-test of the startup lane against a real core and an authored battery cart, with failing controls."""
import json, pathlib, subprocess, sys, tempfile

LANE = pathlib.Path(__file__).with_name("libretro-startup-lane.py")


def cart():
    """MBC1+RAM+BATTERY cart: counts launches, saves a marker when A is pressed, shows it on relaunch.

    Screens: white title, black after Start, dark grey once the in-game save is written. A relaunch
    that finds the marker at 0xA001 boots straight to the grey screen, so the saved value, not the
    boot count, decides what the player sees.
    """
    rom = bytearray(32768)
    rom[0x100:0x104] = bytes((0x00, 0xC3, 0x50, 0x01))
    rom[0x147], rom[0x149] = 0x03, 0x02
    code = [0x3E, 0x0A, 0xEA, 0x00, 0x00,        # enable cartridge RAM
            0xFA, 0x00, 0xA0, 0x3C, 0xEA, 0x00, 0xA0,  # launches += 1
            0x3E, 0x91, 0xE0, 0x40,              # LCD on
            0xFA, 0x01, 0xA0, 0xFE, 0xA5, 0x28, 0x23,  # saved marker? jump to resumed
            0x3E, 0x00, 0xE0, 0x47,              # white
            0x3E, 0x10, 0xE0, 0x00,              # select action buttons
            0xF0, 0x00, 0xE6, 0x08, 0x20, 0xFA,  # wait for Start
            0x3E, 0xFF, 0xE0, 0x47,              # black
            0xF0, 0x00, 0xE6, 0x01, 0x20, 0xFA,  # wait for A
            0x3E, 0xA5, 0xEA, 0x01, 0xA0,        # write the in-game save marker
            0x3E, 0x02, 0xE0, 0x47,              # dark grey: saved
            0x18, 0xFE,
            0x3E, 0x02, 0xE0, 0x47,              # resumed: dark grey from the save
            0x18, 0xFE]
    rom[0x150:0x150 + len(code)] = bytes(code)
    rom[0x14D] = (-sum(rom[0x134:0x14D]) - 25) & 0xFF
    return bytes(rom)


def main(core):
    with tempfile.TemporaryDirectory() as temporary:
        work = pathlib.Path(temporary)
        (work / "cart.gb").write_bytes(cart())

        def run(name, steps, *extra):
            (work / f"{name}.json").write_text(json.dumps(steps))
            done = subprocess.run([sys.executable, str(LANE), "--core", core, "--rom", str(work / "cart.gb"),
                                   "--script", str(work / f"{name}.json"), "--out", str(work / name), *extra],
                                  capture_output=True, text=True, timeout=600)
            return done.returncode, json.loads((work / name / "result.json").read_text())

        play = [{"settle": 10}, {"capture": "title"},
                {"latency": {"button": "start", "frames": 30, "name": "start"}},
                {"capture": "playing"}, {"press": ["a"], "frames": 20}, {"capture": "saved"}, {"restore": 20}]
        code, first = run("first", play)
        assert code == 0, first
        assert first["latency"]["start"] == 1, first["latency"]
        saved = (work / "first" / "battery.srm").read_bytes()
        assert saved[1] == 0xA5, "pressing A did not write the in-game save"
        code, again = run("again", [{"until": "saved", "max": 60}], "--sram-in", str(work / "first" / "battery.srm"),
                          "--landmarks", str(work / "first" / "result.json"))
        assert code == 0, again
        resumed = (work / "again" / "battery.srm").read_bytes()[0]
        assert resumed == (saved[0] + 1) % 256, "relaunch did not resume the save"
        code, idle = run("idle", play, "--idle")
        assert code == 1 and "no visible response" in idle["error"], idle
        code, lost = run("lost", [{"until": "saved", "max": 30}], "--landmarks", str(work / "first" / "result.json"))
        assert code == 1 and "never reached" in lost["error"], lost
        (work / "short.srm").write_bytes(saved[:-1])
        code, short = run("short", [{"run": 1}], "--sram-in", str(work / "short.srm"))
        assert code == 1 and "battery RAM" in short["error"], short
    print("PASS startup lane: play, respond, in-game save, restore, relaunch; idle, no-save and short-save controls refused")


if __name__ == "__main__":
    main(sys.argv[1])
