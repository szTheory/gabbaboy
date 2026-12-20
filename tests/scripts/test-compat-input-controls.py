#!/usr/bin/env python3
"""Prove the core delivers all eight buttons and the rung-5 measurement covers them.

`compat_input_controls` drives the authored probe and B-only carts through the built test module:

- the probe cart records both P1 nibbles and IF in cartridge RAM, and each of the eight buttons
  leaves its documented active-low bit low in the matching nibble;
- the picture changes for each of the eight buttons, and an idle run leaves both nibbles at $0F;
- a cart that answers only B fails the three-button (start/a/right) measurement and passes the
  eight-button measurement, with the ladder thresholds and rung-5 predicate unchanged;
- `run_child` writes all eight button names into its child script;
- `no_input_cart` still shows no picture change under the eight-button measurement.

The carts are synthetic bytes generated in memory; only nibbles, a button name and counts are
printed. No cart bytes, filename or private data leave the temporary directory.
"""
import argparse, importlib.util, json, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
LANE = HERE / "libretro-startup-lane.py"
sys.path.insert(0, str(HERE))
import authored_carts

EIGHT_BUTTONS = ["b", "select", "start", "up", "down", "left", "right", "a"]
THREE_BUTTONS = ["start", "a", "right"]
# P1 action nibble: bit0 A, bit1 B, bit2 Select, bit3 Start.
ACTION_BIT = {"a": 0x01, "b": 0x02, "select": 0x04, "start": 0x08}
# P1 direction nibble: bit0 Right, bit1 Left, bit2 Up, bit3 Down.
DIRECTION_BIT = {"right": 0x01, "left": 0x02, "up": 0x04, "down": 0x08}
# The floor equals the emitted checks, so a dropped check cannot leave a smaller count green.
EXPECTED_CONTROLS = 40


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def load_ladder():
    spec = importlib.util.spec_from_file_location("compat_ladder", LANE.with_name("compat_ladder.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


def ladder_control(controls):
    """The thresholds and the rung-5 predicate are unchanged: a B response passes, none fails."""
    ladder = load_ladder()
    require(ladder.AUDIO_PEAK_MIN == 2048 and ladder.AUDIO_CHANGES_MIN == 4800,
            "the ladder audio thresholds moved: %r/%r"
            % (ladder.AUDIO_PEAK_MIN, ladder.AUDIO_CHANGES_MIN))
    controls += 1
    state, reason, _ = ladder._evaluate(5, {"input_response": {"b": 1}, "latency_frames": 1}, None, [])
    require(state == "pass", "rung 5 no longer passes a B response: %r" % ((state, reason),))
    controls += 1
    state, reason, _ = ladder._evaluate(5, {"input_response": {"b": None}, "latency_frames": None}, None, [])
    require(state == "fail" and reason == "no_input_response",
            "rung 5 no longer fails a deaf measurement: %r" % ((state, reason),))
    controls += 1
    return controls


def before_after_control(core, work, controls):
    """A B-only cart fails the three-button measurement and passes the eight-button measurement."""
    b_only = authored_carts.b_only_cart()
    three_steps = [{"run": 2}, {"input_ab": {"buttons": THREE_BUTTONS, "frames": 60}}]
    three = run_lane(core, work, "bonly_three", b_only, three_steps)
    require(three["status"] == "pass", "the three-button B-only run failed: %r" % three.get("error"))
    controls += 1
    three_response = three.get("input_response") or {}
    require(set(three_response) == set(THREE_BUTTONS),
            "the three-button record does not name its buttons: %r" % sorted(three_response))
    require(all(value is None for value in three_response.values()),
            "the three-button measurement reported a B-only response: %r" % three_response)
    controls += 1
    ladder = load_ladder()
    state, reason, _ = ladder._evaluate(5, three, None, [])
    require(state == "fail" and reason == "no_input_response",
            "the three-button B-only cart did not fail rung 5: %r" % ((state, reason),))
    controls += 1

    eight_steps = [{"run": 2}, {"input_ab": {"buttons": EIGHT_BUTTONS, "frames": 60}}]
    eight = run_lane(core, work, "bonly_eight", b_only, eight_steps)
    require(eight["status"] == "pass", "the eight-button B-only run failed: %r" % eight.get("error"))
    controls += 1
    eight_response = eight.get("input_response") or {}
    require(isinstance(eight_response.get("b"), int) and eight_response["b"] > 0,
            "the eight-button measurement reported no B response: %r" % eight_response)
    controls += 1
    state, reason, _ = ladder._evaluate(5, eight, None, [])
    require(state == "pass", "the eight-button B-only cart did not pass rung 5: %r" % ((state, reason),))
    controls += 1
    return three_response, eight_response, controls


def child_script_control(core, work, controls):
    """run_child's written child script names all eight buttons."""
    spec = importlib.util.spec_from_file_location("startup_lane", LANE)
    lane = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lane)
    captured = {}

    def capture(command, timeout):
        script_path = pathlib.Path(command[command.index("--script") + 1])
        captured["script"] = json.loads(script_path.read_text())
        return {"status": "timeout"}

    previous = lane.bounded_run
    lane.bounded_run = capture
    try:
        with tempfile.TemporaryDirectory() as temporary:
            outcome = lane.run_child(core, work / "bonly.gb", pathlib.Path(temporary), 600, 30,
                                     sustained_frames=0)
    finally:
        lane.bounded_run = previous
    require(outcome == {"status": "timeout"},
            "the captured child run did not stop at the stub: %r" % outcome)
    controls += 1
    script = captured.get("script") or []
    require(len(script) == 2 and script[1].get("input_ab", {}).get("buttons") == EIGHT_BUTTONS,
            "run_child did not write all eight buttons: %r" % script)
    controls += 1
    return controls


def no_input_control(core, work, controls):
    """A cart that ignores the joypad shows no picture change under the eight-button measurement."""
    steps = [{"run": 2}, {"input_ab": {"buttons": EIGHT_BUTTONS, "frames": 20}}]
    record = run_lane(core, work, "noinput_eight", authored_carts.no_input_cart(), steps)
    require(record["status"] == "pass", "the no-input run failed: %r" % record.get("error"))
    controls += 1
    response = record.get("input_response") or {}
    require(set(response) == set(EIGHT_BUTTONS),
            "the no-input record does not name all eight buttons: %r" % sorted(response))
    require(all(value is None for value in response.values()),
            "the no-input cart changed the picture: %r" % response)
    controls += 1
    return controls


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("core")
    args = parser.parse_args(argv)
    controls = 0
    three, eight = {}, {}
    try:
        with tempfile.TemporaryDirectory() as temporary:
            work = pathlib.Path(temporary)
            controls = ladder_control(controls)
            controls = probe_control(args.core, work, controls)
            three, eight, controls = before_after_control(args.core, work, controls)
            controls = child_script_control(args.core, work, controls)
            controls = no_input_control(args.core, work, controls)
    except AssertionError as error:
        print("compat-input-controls FAIL: %s" % error, file=sys.stderr)
        return 1
    if controls < EXPECTED_CONTROLS:
        print("compat-input-controls FAIL: controls=%d below the %d floor"
              % (controls, EXPECTED_CONTROLS), file=sys.stderr)
        return 1
    before = "none" if all(value is None for value in three.values()) else three
    print("PASS compat input controls buttons=8 three=%s eight=%s controls=%d"
          % (before, eight.get("b"), controls))
    return 0


if __name__ == "__main__":
    sys.exit(main())
