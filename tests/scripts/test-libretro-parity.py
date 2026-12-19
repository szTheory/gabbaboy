#!/usr/bin/env python3
"""Compare the portable test module and the release module on one deterministic authored cart.

The final-frame 20x18 brightness landmark is compared with the startup lane's mean-distance rule.
Both modules are built from the same adapter and core source, so a Linux run must match exactly.
Wave 1 compares the final landmark only; sampled-digest parity is added in 37-02 once the lane
records `samples`. `--self-test` plants a one-cell landmark mismatch and asserts the comparison
fails.
"""
import argparse, json, pathlib, subprocess, sys, tempfile

MATCH = 12
LANE = pathlib.Path(__file__).with_name("libretro-startup-lane.py")


def cart():
    """The same deterministic 32 KiB ROM-only cart the ladder tracer authors."""
    rom = bytearray(32768)
    rom[0x100:0x104] = bytes((0x00, 0xC3, 0x50, 0x01))
    rom[0x147], rom[0x148], rom[0x149] = 0x00, 0x00, 0x00
    code = [
        0x3E, 0xE4, 0xE0, 0x47,
        0x21, 0x00, 0x80, 0x06, 0x10, 0xAF,
        0x22, 0x05, 0x20, 0xFC,
        0x3E, 0xFF, 0x06, 0x10,
        0x22, 0x05, 0x20, 0xFC,
        0x21, 0x00, 0x98, 0x3E, 0x01, 0x06, 0x14,
        0x22, 0x05, 0x20, 0xFC,
        0x3E, 0x91, 0xE0, 0x40,
        0x18, 0xFE,
    ]
    rom[0x150:0x150 + len(code)] = bytes(code)
    rom[0x14D] = (-sum(rom[0x134:0x14D]) - 25) & 0xFF
    return bytes(rom)


def distance(a, b):
    if len(a) != len(b) or not a:
        raise ValueError("landmark lists differ in length")
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def compare(a, b, match=MATCH):
    value = distance(a, b)
    return value, value <= match


def run_core(core, work):
    work.mkdir(parents=True)
    (work / "cart.gb").write_bytes(cart())
    (work / "script.json").write_text(json.dumps([{"run": 60}, {"capture": "final"}]))
    out = work / "out"
    done = subprocess.run(
        [sys.executable, "-I", str(LANE), "--core", core, "--rom", str(work / "cart.gb"),
         "--script", str(work / "script.json"), "--out", str(out)],
        capture_output=True, text=True, timeout=120)
    result_path = out / "result.json"
    if not result_path.exists():
        raise RuntimeError("core %s produced no result: %s"
                           % (pathlib.Path(core).name, done.stdout.strip()[:200]))
    result = json.loads(result_path.read_text())
    if result.get("status") != "pass":
        raise RuntimeError("core %s did not complete the cart: %s"
                           % (pathlib.Path(core).name, result.get("error", "")))
    landmark = result.get("landmarks", {}).get("final")
    if not landmark:
        raise RuntimeError("core %s recorded no final landmark" % pathlib.Path(core).name)
    return landmark


def self_test():
    controls = 0
    good = [0, 64, 128, 255] * 90
    if not compare(good, list(good))[1]:
        print("libretro-parity self-test FAIL identical landmarks rejected")
        return 1
    controls += 1

    # A one-cell landmark mismatch: the single cell differs by more than MATCH.
    if compare([10], [50])[1]:
        print("libretro-parity self-test FAIL planted one-cell mismatch accepted")
        return 1
    controls += 1

    # A whole-landmark divergence must also be rejected, not only the one-cell case.
    mutant = [min(255, value + 40) for value in good]
    if compare(good, mutant)[1]:
        print("libretro-parity self-test FAIL planted full mismatch accepted")
        return 1
    controls += 1

    print("libretro-parity self-test pass controls=%d" % controls)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("cores", nargs="*")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if len(args.cores) != 2:
        parser.error("expected two core paths")
    with tempfile.TemporaryDirectory() as temporary:
        work = pathlib.Path(temporary)
        test_landmark = run_core(args.cores[0], work / "test")
        release_landmark = run_core(args.cores[1], work / "release")
    value, matched = compare(test_landmark, release_landmark)
    if not matched:
        print("FAIL libretro parity landmark=%.2f" % value)
        return 1
    print("PASS libretro parity landmark=%.2f" % value)
    return 0


if __name__ == "__main__":
    sys.exit(main())
