#!/usr/bin/env python3
"""Compare the portable test module and the release module on one deterministic authored cart.

The default mode compares the final-frame 20x18 brightness landmark with the startup lane's
mean-distance rule. `--digests` compares the sampled frame digest lists the lane records in a
600-frame measurement window. Both modules are built from the same adapter and core source, so a
Linux run must match exactly. `--self-test` plants a one-cell landmark mismatch, a full landmark
mismatch and a one-digest mismatch, and rejects an empty digest list.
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


def final_landmark(record):
    """Extract the `final` capture from the lane's `landmarks` mapping.

    The lane records `landmarks` as a dict keyed by capture name, so the default parity mode must
    unwrap the named capture before comparing. A missing or malformed entry is a hard error, never
    an empty comparison that would silently pass.
    """
    if not isinstance(record, dict) or "final" not in record:
        raise ValueError("landmark record has no 'final' capture")
    value = record["final"]
    if not isinstance(value, list) or not value:
        raise ValueError("'final' landmark is not a non-empty list")
    return value


def compare(a, b, match=MATCH):
    value = distance(a, b)
    return value, value <= match


def compare_digests(a, b):
    """Sampled digests must be the same length and equal item by item; an empty list proves nothing."""
    if not a or not b or len(a) != len(b):
        return False
    return all(left == right for left, right in zip(a, b))


def run_core(core, work, steps, key):
    work.mkdir(parents=True)
    (work / "cart.gb").write_bytes(cart())
    (work / "script.json").write_text(json.dumps(steps))
    out = work / "out"
    done = subprocess.run(
        [sys.executable, "-I", str(LANE), "--core", core, "--rom", str(work / "cart.gb"),
         "--script", str(work / "script.json"), "--out", str(out), "--frames", "600", "--sample-every", "15"],
        capture_output=True, text=True, timeout=120)
    result_path = out / "result.json"
    if not result_path.exists():
        raise RuntimeError("core %s produced no result: %s"
                           % (pathlib.Path(core).name, done.stdout.strip()[:200]))
    result = json.loads(result_path.read_text())
    if result.get("status") != "pass":
        raise RuntimeError("core %s did not complete the cart: %s"
                           % (pathlib.Path(core).name, result.get("error", "")))
    value = result.get(key)
    if not value:
        raise RuntimeError("core %s recorded no %s" % (pathlib.Path(core).name, key))
    return value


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

    digests = ["%064x" % index for index in range(4)]
    if not compare_digests(digests, list(digests)):
        print("libretro-parity self-test FAIL identical digest lists rejected")
        return 1
    controls += 1
    planted = list(digests)
    planted[2] = "f" * 64
    if compare_digests(digests, planted):
        print("libretro-parity self-test FAIL planted digest mismatch accepted")
        return 1
    controls += 1
    if compare_digests([], []):
        print("libretro-parity self-test FAIL empty digest lists accepted")
        return 1
    controls += 1

    # The default mode unwraps the lane's named `final` capture before comparing; a mapping
    # without it must fail rather than compare an empty list.
    if final_landmark({"final": good}) != good:
        print("libretro-parity self-test FAIL final landmark was not unwrapped")
        return 1
    controls += 1
    try:
        final_landmark({"start": good})
    except ValueError:
        controls += 1
    else:
        print("libretro-parity self-test FAIL landmark mapping without final was accepted")
        return 1
    try:
        final_landmark({"final": []})
    except ValueError:
        controls += 1
    else:
        print("libretro-parity self-test FAIL empty final landmark was accepted")
        return 1

    print("libretro-parity self-test pass controls=%d" % controls)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--digests", action="store_true",
                        help="compare sampled frame digest lists instead of the final landmark")
    parser.add_argument("cores", nargs="*")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if len(args.cores) != 2:
        parser.error("expected two core paths")
    steps = ([{"measure": {"frames": 60, "sample_every": 15}}] if args.digests
             else [{"run": 60}, {"capture": "final"}])
    key = "samples" if args.digests else "landmarks"
    with tempfile.TemporaryDirectory() as temporary:
        work = pathlib.Path(temporary)
        first = run_core(args.cores[0], work / "test", steps, key)
        second = run_core(args.cores[1], work / "release", steps, key)
    if args.digests:
        first = [sample["digest"] for sample in first]
        second = [sample["digest"] for sample in second]
        if not compare_digests(first, second):
            print("FAIL libretro parity digests samples=%d" % min(len(first), len(second)))
            return 1
        print("PASS libretro parity digests samples=%d" % len(first))
        return 0
    first = final_landmark(first)
    second = final_landmark(second)
    value, matched = compare(first, second)
    if not matched:
        print("FAIL libretro parity landmark=%.2f" % value)
        return 1
    print("PASS libretro parity landmark=%.2f" % value)
    return 0


if __name__ == "__main__":
    sys.exit(main())
