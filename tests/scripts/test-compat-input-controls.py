#!/usr/bin/env python3
"""Prove the core delivers all eight buttons and the rung-5 measurement covers them.

`compat_input_controls` drives the authored probe cart through the built test module:

- the probe cart records both P1 nibbles and IF in cartridge RAM, and each of the eight buttons
  leaves its documented active-low bit low in the matching nibble;
- the picture changes for each of the eight buttons, and an idle run leaves both nibbles at $0F.

The carts are synthetic bytes generated in memory; only nibbles, a button name and counts are
printed. No cart bytes, filename or private data leave the temporary directory.
"""
import argparse, json, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
LANE = HERE / "libretro-startup-lane.py"
sys.path.insert(0, str(HERE))
import authored_carts

EIGHT_BUTTONS = ["b", "select", "start", "up", "down", "left", "right", "a"]
# P1 action nibble: bit0 A, bit1 B, bit2 Select, bit3 Start.
ACTION_BIT = {"a": 0x01, "b": 0x02, "select": 0x04, "start": 0x08}
# P1 direction nibble: bit0 Right, bit1 Left, bit2 Up, bit3 Down.
DIRECTION_BIT = {"right": 0x01, "left": 0x02, "up": 0x04, "down": 0x08}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def run_lane(core, work, tag, rom, steps, *extra, timeout=60):
    rom_path = work / (tag + ".gb")
    rom_path.write_bytes(rom)
    script = work / (tag + ".json")
    script.write_text(json.dumps(steps))
    out = work / tag
    done = subprocess.run(
        [sys.executable, "-I", str(LANE), "--core", core, "--rom", str(rom_path),
         "--script", str(script), "--out", str(out), "--counts-only", *extra],
        capture_output=True, text=True, timeout=timeout)
    require(done.returncode == 0,
            "lane %s exited %d: %s" % (tag, done.returncode, (done.stderr or done.stdout)[-400:]))
    result = out / "result.json"
    require(result.exists(), "lane %s wrote no record: %s"
            % (tag, (done.stderr or done.stdout)[-400:]))
    return json.loads(result.read_text())


def probe_control(core, work, controls):
    """Each button leaves its documented active-low bit low; an idle run leaves both nibbles high."""
    steps = [{"run": 2},
             {"input_probe": {"buttons": EIGHT_BUTTONS, "frames": 20}},
             {"input_ab": {"buttons": EIGHT_BUTTONS, "frames": 20}}]
    record = run_lane(core, work, "probe", authored_carts.input_probe_cart(), steps)
    require(record["status"] == "pass" and record["load_ok"] is True,
            "the probe run failed: %r" % record.get("error"))
    controls += 1
    probe = record.get("input_probe") or {}
    require(set(probe) == set(EIGHT_BUTTONS),
            "the probe record does not name all eight buttons: %r" % sorted(probe))
    controls += 1
    response = record.get("input_response") or {}
    for button in EIGHT_BUTTONS:
        entry = probe[button]
        require(isinstance(entry.get("action"), int) and isinstance(entry.get("direction"), int),
                "%s recorded no nibbles: %r" % (button, entry))
        if button in ACTION_BIT:
            expected_action = 0x0F & ~ACTION_BIT[button]
            require(entry["action"] == expected_action,
                    "%s action nibble is $%02X, expected $%02X"
                    % (button, entry["action"], expected_action))
            require(entry["direction"] == 0x0F,
                    "%s changed the direction nibble: $%02X" % (button, entry["direction"]))
        else:
            expected_direction = 0x0F & ~DIRECTION_BIT[button]
            require(entry["direction"] == expected_direction,
                    "%s direction nibble is $%02X, expected $%02X"
                    % (button, entry["direction"], expected_direction))
            require(entry["action"] == 0x0F,
                    "%s changed the action nibble: $%02X" % (button, entry["action"]))
        controls += 1
        require(isinstance(response.get(button), int) and response[button] > 0,
                "%s did not change the probe picture: %r" % (button, response.get(button)))
        controls += 1

    idle_steps = [{"run": 2}, {"input_probe": {"buttons": EIGHT_BUTTONS, "frames": 20}}]
    idle = run_lane(core, work, "probeidle", authored_carts.input_probe_cart(), idle_steps, "--idle")
    require(idle["status"] == "pass", "the idle probe run failed: %r" % idle.get("error"))
    controls += 1
    for button in EIGHT_BUTTONS:
        entry = idle["input_probe"][button]
        require(entry["action"] == 0x0F and entry["direction"] == 0x0F,
                "the idle run shows a pressed bit for %s: %r" % (button, entry))
        controls += 1
    return controls


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("core")
    args = parser.parse_args(argv)
    controls = 0
    try:
        with tempfile.TemporaryDirectory() as temporary:
            work = pathlib.Path(temporary)
            controls = probe_control(args.core, work, controls)
    except AssertionError as error:
        print("compat-input-controls FAIL: %s" % error, file=sys.stderr)
        return 1
    print("PASS compat input controls buttons=8 controls=%d" % controls)
    return 0


if __name__ == "__main__":
    sys.exit(main())
