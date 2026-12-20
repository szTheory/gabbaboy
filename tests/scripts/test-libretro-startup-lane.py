#!/usr/bin/env python3
"""Self-test of the startup lane against a real core and an authored battery cart, with failing controls.

`--features` proves the measurement surface (log, audio, samples, input A/B, wall ratio, phase).
`--child-probe` proves the per-cart subprocess contract: a refused cart is a measurement with its
log, and a child that outlives the timeout is recorded as `timeout`.
"""
import argparse, ctypes as C, importlib.util, json, pathlib, subprocess, sys, tempfile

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


def run_lane(core, work, name, steps, *extra):
    (work / f"{name}.json").write_text(json.dumps(steps))
    done = subprocess.run([sys.executable, "-I", str(LANE), "--core", core, "--rom", str(work / "cart.gb"),
                           "--script", str(work / f"{name}.json"), "--out", str(work / name), *extra],
                          capture_output=True, text=True, timeout=600)
    return done.returncode, json.loads((work / name / "result.json").read_text())


def load_ladder():
    spec = importlib.util.spec_from_file_location("compat_ladder", LANE.with_name("compat_ladder.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def base(core):
    with tempfile.TemporaryDirectory() as temporary:
        work = pathlib.Path(temporary)
        (work / "cart.gb").write_bytes(cart())

        def run(name, steps, *extra):
            return run_lane(core, work, name, steps, *extra)

        play = [{"settle": 10}, {"capture": "title"},
                {"latency": {"button": "start", "frames": 30, "name": "start"}},
                {"capture": "playing"}, {"press": ["a"], "frames": 20}, {"capture": "saved"}, {"restore": 20},
                {"measure": {"frames": 30, "sample_every": 15}}]
        code, first = run("first", play)
        assert code == 0, first
        assert first["status"] == "pass" and first["load_ok"] is True, first
        assert first["latency"]["start"] == 1, first["latency"]
        # Rung 6 reads the measurement's final-frame fingerprint; a real lane record compared with
        # itself must pass matches-reference, and a missing fingerprint must not pass vacuously.
        assert isinstance(first.get("fingerprint"), list) and first["fingerprint"], \
            "the measure step did not record the final-frame fingerprint"
        ladder = load_ladder()
        state, reason, frame = ladder._evaluate(6, first, first, first["samples"])
        assert state == "pass", (state, reason, frame)
        saved = (work / "first" / "battery.srm").read_bytes()
        assert saved[1] == 0xA5, "pressing A did not write the in-game save"
        code, again = run("again", [{"until": "saved", "max": 60}], "--sram-in", str(work / "first" / "battery.srm"),
                          "--landmarks", str(work / "first" / "result.json"))
        assert code == 0, again
        resumed = (work / "again" / "battery.srm").read_bytes()[0]
        assert resumed == (saved[0] + 1) % 256, "relaunch did not resume the save"
        # A failed script is still a measurement: result.json is written and the exit code is 0.
        code, idle = run("idle", play, "--idle")
        assert code == 0 and idle["status"] == "fail" and "no visible response" in idle["error"], idle
        code, lost = run("lost", [{"until": "saved", "max": 30}], "--landmarks", str(work / "first" / "result.json"))
        assert code == 0 and lost["status"] == "fail" and "never reached" in lost["error"], lost
        (work / "short.srm").write_bytes(saved[:-1])
        code, short = run("short", [{"run": 1}], "--sram-in", str(work / "short.srm"))
        assert code == 0 and short["status"] == "fail" and "battery RAM" in short["error"], short
    print("PASS startup lane: play, respond, in-game save, restore, relaunch; idle, no-save and short-save controls refused")


def features(core):
    with tempfile.TemporaryDirectory() as temporary:
        work = pathlib.Path(temporary)
        (work / "cart.gb").write_bytes(cart())
        steps = [{"measure": {"frames": 60, "sample_every": 15}},
                 {"input_ab": {"buttons": ["start", "a", "right"], "frames": 60}},
                 {"sustained": {"frames": 120}}]
        code, record = run_lane(core, work, "features", steps, "--frames", "600", "--sample-every", "15",
                                "--counts-only")
        sys.path.insert(0, str(LANE.parent))
        import authored_carts
        (work / "cart.gb").write_bytes(authored_carts.input_probe_cart())
        probe_steps = [{"run": 2}, {"input_probe": {"buttons": ["b"], "frames": 20}}]
        probe_code, probe = run_lane(core, work, "probe", probe_steps, "--counts-only")
    assert code == 0, record
    checks = 0
    lib = C.CDLL(str(pathlib.Path(core).resolve()))
    assert hasattr(lib, "gbb_libretro_test_frame_phase"), "test module does not export the phase symbol"
    checks += 1
    assert record["status"] == "pass" and record["load_ok"] is True, record
    checks += 1
    assert isinstance(record["log"], list) and record["log"], "the log interface captured no lines"
    checks += 1
    assert record["samples"], "no sampled frame digests"
    checks += 1
    assert {"peak_l", "peak_r", "changes", "coverage"} <= set(record["audio"]), record["audio"]
    checks += 1
    assert isinstance(record["input_response"], dict), record["input_response"]
    checks += 1
    assert record["input_response"].get("start") is not None, "Start did not change the title screen"
    checks += 1
    assert record["input_response"].get("right") is None, "Right changed a screen that ignores it"
    checks += 1
    assert isinstance(record["wall_ratio"], (int, float)), record["wall_ratio"]
    checks += 1
    assert isinstance(record["phase"], dict) and record["phase"], record["phase"]
    checks += 1
    assert probe_code == 0, probe
    checks += 1
    assert isinstance(probe.get("input_probe"), dict) and "b" in probe["input_probe"], \
        probe.get("input_probe")
    checks += 1
    pressed = probe["input_probe"]["b"]
    assert isinstance(pressed.get("action"), int) and (pressed["action"] & 0x02) == 0, \
        "the probe cart did not record the B press: %r" % pressed
    checks += 1
    print("PASS startup lane features=%d" % checks)
    return 0


def child_probe(core):
    sys.path.insert(0, str(LANE.parent))
    spec = importlib.util.spec_from_file_location("startup_lane", LANE)
    lane = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lane)
    import authored_carts
    controls = 0
    with tempfile.TemporaryDirectory() as temporary:
        work = pathlib.Path(temporary)
        (work / "refusal.gb").write_bytes(authored_carts.refusal_cart())
        record = lane.run_child(core, work / "refusal.gb", work / "refusal", 60, 60, sustained_frames=0)
    assert record.get("load_ok") is False, record
    controls += 1
    assert record.get("status") == "fail", record
    controls += 1
    assert record.get("refusal_cause"), record
    controls += 1
    assert record.get("refusal_log"), record
    controls += 1
    assert record.get("log"), record
    controls += 1
    timeout = lane.bounded_run([sys.executable, "-I", "-c", "import time; time.sleep(3)"], 0.5)
    assert timeout == {"status": "timeout"}, timeout
    controls += 1
    print("PASS startup lane child-probe controls=%d" % controls)
    return 0


def smoke_latency(core):
    """Run pacing, input_to_audio and timer on the authored cart with a delayed input and pacing.

    Proves the three records exist and that --pace changes wall-clock intervals without changing
    guest half-dots per call.
    """
    controls = 0
    with tempfile.TemporaryDirectory() as temporary:
        work = pathlib.Path(temporary)
        (work / "cart.gb").write_bytes(cart())
        steps = [{"pacing": {"frames": 10}},
                 {"input_to_audio": {"button": "a", "frames": 10}},
                 {"timer": {"frames": 10}}]
        code, paced = run_lane(core, work, "paced", steps, "--delay-input", "1", "--pace", "50",
                               "--counts-only")
        assert code == 0, paced
        for key in ("pacing", "input_to_audio", "timer"):
            assert isinstance(paced.get(key), dict), "%s record is missing: %r" % (key, paced)
            controls += 1
        code, unpaced = run_lane(core, work, "unpaced", steps, "--delay-input", "1", "--counts-only")
        assert code == 0, unpaced
        assert (paced["pacing"]["guest_half_dots_per_call"]
                == unpaced["pacing"]["guest_half_dots_per_call"]), (
                    "guest half-dots per call changed with --pace: %r vs %r"
                    % (paced["pacing"], unpaced["pacing"]))
        controls += 1
        assert paced["pacing"]["wall_ns"]["mean_ns"] > unpaced["pacing"]["wall_ns"]["mean_ns"], (
            "paced wall intervals are not larger: %r vs %r"
            % (paced["pacing"]["wall_ns"], unpaced["pacing"]["wall_ns"]))
        controls += 1
    print("PASS startup lane latency-smoke controls=%d" % controls)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core")
    parser.add_argument("--features", action="store_true")
    parser.add_argument("--child-probe", action="store_true")
    parser.add_argument("--smoke-latency", action="store_true")
    args = parser.parse_args(argv)
    if args.features:
        return features(args.core)
    if args.child_probe:
        return child_probe(args.core)
    if args.smoke_latency:
        return smoke_latency(args.core)
    return base(args.core)


if __name__ == "__main__":
    sys.exit(main())
