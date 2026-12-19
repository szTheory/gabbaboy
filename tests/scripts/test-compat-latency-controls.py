#!/usr/bin/env python3
"""Prove the four responsiveness axes with core-backed change and non-change controls.

`compat_latency_controls` drives the authored carts through the built test module and asserts:

- a one-frame input delay shifts input-to-frame by exactly one and the first changed audio batch
  by exactly one call, while pacing and the timer stay unchanged;
- zero delay is the baseline;
- `--pace 50` changes the wall-clock pacing but not guest time per call or the timer count;
- the timer counter equals the cart's known one-per-VBlank value, and the delay does not change it;
- a muted cart produces no audio change and a no-input cart produces no response;
- the recorded sample frames are strictly increasing.
"""
import argparse, json, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
LANE = HERE / "libretro-startup-lane.py"
sys.path.insert(0, str(HERE))
import authored_carts


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def run_lane(core, work, name, rom, steps, *extra, timeout=60):
    rom_path = work / (name + ".gb")
    rom_path.write_bytes(rom)
    script = work / (name + ".json")
    script.write_text(json.dumps(steps))
    out = work / name
    done = subprocess.run(
        [sys.executable, "-I", str(LANE), "--core", core, "--rom", str(rom_path),
         "--script", str(script), "--out", str(out), "--counts-only", *extra],
        capture_output=True, text=True, timeout=timeout)
    require(done.returncode == 0,
            "lane %s exited %d: %s" % (name, done.returncode, (done.stderr or done.stdout)[-400:]))
    result = out / "result.json"
    require(result.exists(), "lane %s wrote no record: %s" % (name, (done.stderr or done.stdout)[-400:]))
    return json.loads(result.read_text())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("core")
    args = parser.parse_args(argv)
    controls = 0
    try:
        with tempfile.TemporaryDirectory() as temporary:
            work = pathlib.Path(temporary)
            tone = authored_carts.tone_cart()
            silence = authored_carts.silence_cart()
            timer = authored_carts.timer_cart()
            no_input = authored_carts.no_input_cart()

            # Input-to-frame: a one-call delay shifts the first presented response frame by one.
            frame_steps = [{"run": 10},
                           {"latency": {"button": "a", "frames": 30, "name": "a"}}]
            frame0 = run_lane(args.core, work, "frame0", tone, frame_steps)
            frame1 = run_lane(args.core, work, "frame1", tone, frame_steps, "--delay-input", "1")
            require(frame0["status"] == "pass", "delay-0 latency run failed: %r" % frame0.get("error"))
            controls += 1
            require(frame1["status"] == "pass", "delay-1 latency run failed: %r" % frame1.get("error"))
            controls += 1
            require(frame1["latency"]["a"] == frame0["latency"]["a"] + 1,
                    "input-to-frame shift is %r -> %r, expected exactly one"
                    % (frame0["latency"]["a"], frame1["latency"]["a"]))
            controls += 1
            require(isinstance(frame0.get("latency_phase", {}).get("a"), dict),
                    "the saved-state phase was not recorded: %r" % frame0.get("latency_phase"))
            controls += 1

            # Pacing: --pace changes wall time only; --delay-input changes neither guest time nor calls.
            pacing_steps = [{"pacing": {"frames": 20}}]
            pace_off = run_lane(args.core, work, "paceoff", tone, pacing_steps)
            pace_on = run_lane(args.core, work, "paceon", tone, pacing_steps, "--pace", "50")
            delay_on = run_lane(args.core, work, "pacedelay", tone, pacing_steps, "--delay-input", "1")
            require(pace_off["pacing"]["guest_half_dots_per_call"]
                    == pace_on["pacing"]["guest_half_dots_per_call"],
                    "--pace changed guest half-dots per call: %r vs %r"
                    % (pace_off["pacing"], pace_on["pacing"]))
            controls += 1
            require(pace_on["pacing"]["wall_ns"]["mean_ns"] > pace_off["pacing"]["wall_ns"]["mean_ns"],
                    "--pace did not change the wall intervals: %r vs %r"
                    % (pace_off["pacing"]["wall_ns"], pace_on["pacing"]["wall_ns"]))
            controls += 1
            require(delay_on["pacing"]["guest_half_dots_per_call"]
                    == pace_off["pacing"]["guest_half_dots_per_call"],
                    "--delay-input changed guest half-dots per call: %r vs %r"
                    % (pace_off["pacing"], delay_on["pacing"]))
            controls += 1
            require(delay_on["calls"] == pace_off["calls"],
                    "--delay-input changed the call count: %r vs %r"
                    % (pace_off["calls"], delay_on["calls"]))
            controls += 1

            # Timer: the cart increments once per VBlank; delay and pace leave the count unchanged.
            timer_steps = [{"timer": {"frames": 600}}]
            timer_plain = run_lane(args.core, work, "timerplain", timer, timer_steps)
            require(timer_plain["timer"]["counter"] is not None,
                    "the timer cart exposed no SRAM counter: %r" % timer_plain["timer"])
            controls += 1
            require(abs(timer_plain["timer"]["counter"] - 600) <= 1,
                    "timer counter %r is not the one-per-VBlank value for 600 frames"
                    % timer_plain["timer"]["counter"])
            controls += 1
            timer_delay = run_lane(args.core, work, "timerdelay", timer, timer_steps,
                                   "--delay-input", "1")
            require(timer_delay["timer"]["counter"] == timer_plain["timer"]["counter"],
                    "--delay-input changed the timer counter: %r vs %r"
                    % (timer_plain["timer"]["counter"], timer_delay["timer"]["counter"]))
            controls += 1
            paced_frames = 200
            paced_steps = [{"timer": {"frames": paced_frames}}]
            timer_paced = run_lane(args.core, work, "timerpaced", timer, paced_steps, "--pace", "50")
            require(timer_paced["timer"]["wall_seconds"] >= paced_frames / 50 - 0.05,
                    "paced timer elapsed %r is below %r seconds"
                    % (timer_paced["timer"]["wall_seconds"], paced_frames / 50))
            controls += 1
            timer_unpaced = run_lane(args.core, work, "timerunpaced", timer, paced_steps)
            require(abs(timer_paced["timer"]["counter"] - timer_unpaced["timer"]["counter"]) <= 1,
                    "paced timer counter %r differs from unpaced %r"
                    % (timer_paced["timer"]["counter"], timer_unpaced["timer"]["counter"]))
            controls += 1

            # Input-to-audio: the delay shifts the first changed batch by one; silence never changes.
            audio_steps = [{"run": 10},
                           {"input_to_audio": {"button": "a", "frames": 30}}]
            audio0 = run_lane(args.core, work, "audio0", tone, audio_steps)
            audio1 = run_lane(args.core, work, "audio1", tone, audio_steps, "--delay-input", "1")
            require(audio0["status"] == "pass", "delay-0 audio run failed: %r" % audio0.get("error"))
            controls += 1
            require(audio0["input_to_audio"]["first_changed"] is not None,
                    "the tone cart produced no changed audio batch: %r" % audio0["input_to_audio"])
            controls += 1
            require(audio1["input_to_audio"]["first_changed"]
                    == audio0["input_to_audio"]["first_changed"] + 1,
                    "input-to-audio shift is %r -> %r, expected exactly one"
                    % (audio0["input_to_audio"]["first_changed"],
                       audio1["input_to_audio"]["first_changed"]))
            controls += 1
            require(0 <= audio0["input_to_audio"]["audio_coverage"] <= 1,
                    "audio coverage is not a fraction: %r" % audio0["input_to_audio"]["audio_coverage"])
            controls += 1
            sample_frames = [sample["frame"] for sample in audio0["input_to_audio"]["samples"]]
            require(all(a < b for a, b in zip(sample_frames, sample_frames[1:])),
                    "the recorded sample frames are not strictly increasing: %r" % sample_frames)
            controls += 1
            silent = run_lane(args.core, work, "silent", silence, audio_steps)
            require(silent["input_to_audio"]["first_changed"] is None,
                    "the muted cart changed audio: %r" % silent["input_to_audio"])
            controls += 1

            # No input: an idle run on a cart that ignores the joypad has no response.
            idle_steps = [{"run": 10},
                          {"latency": {"button": "a", "frames": 30, "name": "a"}}]
            idle = run_lane(args.core, work, "noinput", no_input, idle_steps, "--idle")
            require(idle["status"] == "fail" and "no visible response" in (idle.get("error") or ""),
                    "the no-input cart produced a response: %r" % idle)
            controls += 1
    except AssertionError as error:
        print("compat-latency-controls FAIL: %s" % error, file=sys.stderr)
        return 1
    print("PASS compat latency controls controls=%d" % controls)
    return 0


if __name__ == "__main__":
    sys.exit(main())
