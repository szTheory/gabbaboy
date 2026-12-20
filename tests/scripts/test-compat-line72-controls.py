#!/usr/bin/env python3
"""Prove the line-72 frame-alignment differential with core-backed controls.

`compat_line72_controls` drives the authored frame-alignment carts through the built test module and
asserts, after `retro_run` ends at the frame-complete event:

- the deferred cart (poll LY 72, write the visible change from the VBlank handler after line 144)
  presents its first changed frame 2 calls after the press;
- each immediate cart (poll 112, 113 or 143, write straight after the poll) presents it after 1 call;
- two runs of the deferred cart agree, so the baseline is deterministic;
- the test-only phase export is available, so the call boundary is a recorded fact.

The pre-fix deferred value was 3; the move to 2 is the boundary change this control measures.
"""
import argparse, json, pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
LANE = HERE / "libretro-startup-lane.py"
sys.path.insert(0, str(HERE))
import authored_carts

IMMEDIATE_MODES = ("immediate_112", "immediate_113", "immediate_143")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def run_lane(core, work, tag, rom, timeout=60):
    rom_path = work / (tag + ".gb")
    rom_path.write_bytes(rom)
    script = work / (tag + ".json")
    script.write_text(json.dumps([{"run": 20},
                                  {"latency": {"button": "a", "frames": 40, "name": "a"}}]))
    out = work / tag
    done = subprocess.run(
        [sys.executable, "-I", str(LANE), "--core", core, "--rom", str(rom_path),
         "--script", str(script), "--out", str(out), "--counts-only"],
        capture_output=True, text=True, timeout=timeout)
    require(done.returncode == 0,
            "lane %s exited %d: %s" % (tag, done.returncode, (done.stderr or done.stdout)[-400:]))
    result = out / "result.json"
    require(result.exists(), "lane %s wrote no record: %s" % (tag, (done.stderr or done.stdout)[-400:]))
    return json.loads(result.read_text())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("core")
    args = parser.parse_args(argv)
    controls = 0
    immediates = []
    try:
        with tempfile.TemporaryDirectory() as temporary:
            work = pathlib.Path(temporary)
            deferred = authored_carts.line72_cart("deferred")

            first = run_lane(args.core, work, "deferred_a", deferred)
            require(first["status"] == "pass", "the deferred run failed: %r" % first.get("error"))
            controls += 1
            require(first.get("latency", {}).get("a") == 2,
                    "deferred latency is %r, expected 2 (the post-fix baseline)"
                    % first.get("latency"))
            controls += 1
            require(isinstance(first.get("latency_phase", {}).get("a"), dict),
                    "the test-only phase export was not recorded: %r" % first.get("latency_phase"))
            controls += 1

            second = run_lane(args.core, work, "deferred_b", deferred)
            require(second.get("latency", {}).get("a") == first.get("latency", {}).get("a"),
                    "two deferred runs disagree: %r vs %r"
                    % (first.get("latency"), second.get("latency")))
            controls += 1

            for mode in IMMEDIATE_MODES:
                record = run_lane(args.core, work, mode, authored_carts.line72_cart(mode))
                require(record["status"] == "pass",
                        "the %s run failed: %r" % (mode, record.get("error")))
                controls += 1
                value = record.get("latency", {}).get("a")
                require(value == 1, "%s latency is %r, expected 1" % (mode, value))
                controls += 1
                immediates.append(value)

            require(first.get("latency", {}).get("a") != immediates[0],
                    "the deferred and immediate counts are not distinct: %r vs %r"
                    % (first.get("latency", {}).get("a"), immediates[0]))
            controls += 1
    except AssertionError as error:
        print("compat-line72-controls FAIL: %s" % error, file=sys.stderr)
        return 1
    print("PASS compat line72 controls deferred=2 immediate=%s controls=%d"
          % (",".join(str(value) for value in immediates), controls))
    return 0


if __name__ == "__main__":
    sys.exit(main())
