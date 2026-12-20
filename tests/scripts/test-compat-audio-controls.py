#!/usr/bin/env python3
"""Prove the late-DAC audio defect with core-backed controls.

`compat_audio_controls` drives the authored late-DAC carts through the built test module and
asserts, on the unmodified core (`--expect before`), that each cart reaches rung 4 and fails it:

- the picture passes rungs 2 and 3 (distinct values and distinct digests), so the failure is the
  audio rung and not a static or uniform screen;
- the audio rung fails because the channel triggered before its DAC-on write stays disabled, so a
  peak is below the threshold or the change count is below the threshold;
- `silence_cart` stays at peak 0 and changes 0, so the measurement is not fabricating audio.

With `--expect after` the three carts must pass rung 4 (both peaks and the change count at the
threshold), and the one-sided routing carts must keep one silent side: a routing artifact is never
counted as a fix.

The carts are synthetic bytes generated in memory; the control prints only peaks, changes and a
count. No cart bytes, filename or private data are written outside the temporary directory.
"""
import argparse, json, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
LANE = HERE / "libretro-startup-lane.py"
sys.path.insert(0, str(HERE))
import authored_carts

AUDIO_PEAK_MIN = 2048
AUDIO_CHANGES_MIN = 4800
LATE_DAC_CARTS = (
    ("late_dac_pulse", "late_dac_pulse_cart"),
    ("late_dac_wave", "late_dac_wave_cart"),
    ("late_dac_noise", "late_dac_noise_cart"),
)
ONE_SIDED_CARTS = (
    ("stereo_pan", "stereo_pan_cart"),
    ("wave_only", "wave_only_cart"),
)
# The floor equals the emitted checks per mode, so a dropped check cannot leave a smaller count green.
EXPECTED_CONTROLS = {"before": 14, "after": 20}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def run_lane(core, work, tag, rom, timeout=60):
    rom_path = work / (tag + ".gb")
    rom_path.write_bytes(rom)
    script = work / (tag + ".json")
    script.write_text(json.dumps([{"measure": {"frames": 600, "sample_every": 15}}]))
    out = work / tag
    done = subprocess.run(
        [sys.executable, "-I", str(LANE), "--core", core, "--rom", str(rom_path),
         "--script", str(script), "--out", str(out), "--counts-only"],
        capture_output=True, text=True, timeout=timeout)
    require(done.returncode == 0,
            "lane %s exited %d: %s" % (tag, done.returncode, (done.stderr or done.stdout)[-400:]))
    result = out / "result.json"
    require(result.exists(), "lane %s wrote no record: %s"
            % (tag, (done.stderr or done.stdout)[-400:]))
    return json.loads(result.read_text())


def measure(core, work, tag, rom):
    record = run_lane(core, work, tag, rom)
    require(record["status"] == "pass", "the %s run failed: %r" % (tag, record.get("error")))
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--expect", choices=("before", "after"), default="before")
    parser.add_argument("core")
    args = parser.parse_args(argv)
    controls = 0
    try:
        with tempfile.TemporaryDirectory() as temporary:
            work = pathlib.Path(temporary)

            for tag, generator in LATE_DAC_CARTS:
                record = measure(args.core, work, tag, getattr(authored_carts, generator)())
                controls += 1
                require(record.get("distinct_values", 0) >= 2,
                        "%s did not pass rung 2: distinct_values=%r"
                        % (tag, record.get("distinct_values")))
                controls += 1
                require(record.get("distinct_digests", 0) >= 3,
                        "%s did not pass rung 3: distinct_digests=%r"
                        % (tag, record.get("distinct_digests")))
                controls += 1
                audio = record.get("audio") or {}
                if args.expect == "before":
                    require(audio.get("peak_l", 0) < AUDIO_PEAK_MIN
                            or audio.get("peak_r", 0) < AUDIO_PEAK_MIN
                            or audio.get("changes", 0) < AUDIO_CHANGES_MIN,
                            "%s reached rung 4 on the unmodified core: %r" % (tag, audio))
                else:
                    require(audio.get("peak_l", 0) >= AUDIO_PEAK_MIN
                            and audio.get("peak_r", 0) >= AUDIO_PEAK_MIN
                            and audio.get("changes", 0) >= AUDIO_CHANGES_MIN,
                            "%s still fails rung 4 after the fix: %r" % (tag, audio))
                controls += 1

            silence = measure(args.core, work, "silence", authored_carts.silence_cart())
            controls += 1
            silent_audio = silence.get("audio") or {}
            require(silent_audio.get("peak_l") == 0 and silent_audio.get("peak_r") == 0
                    and silent_audio.get("changes") == 0,
                    "silence_cart is not silent: %r" % silent_audio)
            controls += 1

            if args.expect == "after":
                for tag, generator in ONE_SIDED_CARTS:
                    record = measure(args.core, work, tag, getattr(authored_carts, generator)())
                    controls += 1
                    require(record.get("distinct_values", 0) >= 2
                            and record.get("distinct_digests", 0) >= 3,
                            "%s did not pass rungs 2 and 3: %r"
                            % (tag, (record.get("distinct_values"), record.get("distinct_digests"))))
                    controls += 1
                    audio = record.get("audio") or {}
                    left_quiet = audio.get("peak_l", 0) < AUDIO_PEAK_MIN
                    right_quiet = audio.get("peak_r", 0) < AUDIO_PEAK_MIN
                    require(left_quiet != right_quiet,
                            "%s is not one-sided: %r" % (tag, audio))
                    require(max(audio.get("peak_l", 0), audio.get("peak_r", 0)) >= AUDIO_PEAK_MIN
                            and audio.get("changes", 0) >= AUDIO_CHANGES_MIN,
                            "%s has no audible routed side: %r" % (tag, audio))
                    controls += 1
    except AssertionError as error:
        print("compat-audio-controls FAIL: %s" % error, file=sys.stderr)
        return 1
    expected_controls = EXPECTED_CONTROLS[args.expect]
    if controls < expected_controls:
        print("compat-audio-controls FAIL: controls=%d below the %d floor for --expect %s"
              % (controls, expected_controls, args.expect), file=sys.stderr)
        return 1
    print("PASS compat audio controls %s controls=%d" % (args.expect, controls))
    return 0


if __name__ == "__main__":
    sys.exit(main())
