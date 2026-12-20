#!/usr/bin/env python3
"""Prove the lane's log records with core-backed refusal, lockup and no-log controls.

`compat_log_controls` runs each authored cart in its own child process through the built test
module and asserts the canonical measurement record:

- a refusal cart is `load_ok: false` with `invalid-rom`, and the captured line is the adapter's
  refusal sentence;
- the same cart with `--no-log-interface` records zero lines, proving the callback is the source;
- a lockup cart records `illegal opcode $D3 at PC $0150` once and parses the opcode and PC;
- a delayed lockup cart lands inside the 600-frame window and is recorded once, in call order;
- a valid cart with no diagnostic line is `no_log`, never assumed clean;
- the fatal class is parser-only on this core (no reachable IO_DEFERRED_RW register), so the exact
  adapter sentence is parsed as a string and `fatal-parser-only` is printed.
"""
import argparse, importlib.util, pathlib, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import authored_carts
from compat_ladder import parse_log

FATAL_SENTENCE = ("[GabbaBoy] GabbaBoy stopped this game because it reached a state it cannot "
                  "continue from [unsupported bus operation, code 3]")


def load_lane():
    spec = importlib.util.spec_from_file_location("startup_lane", HERE / "libretro-startup-lane.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("core")
    args = parser.parse_args(argv)
    lane = load_lane()
    controls = 0
    try:
        with tempfile.TemporaryDirectory() as temporary:
            work = pathlib.Path(temporary)

            def run(name, rom, **kwargs):
                path = work / (name + ".gb")
                path.write_bytes(rom)
                return lane.run_child(args.core, path, work / name, 600, 60,
                                      sustained_frames=0, probe_input=False, **kwargs)

            refusal = run("refusal", authored_carts.refusal_cart())
            require(refusal.get("load_ok") is False, "refusal cart reported load_ok true: %r" % refusal)
            controls += 1
            require(refusal.get("status") == "fail", "refusal cart status is not fail")
            controls += 1
            require(refusal.get("refusal_cause") == "invalid-rom",
                    "refusal cause is %r, expected invalid-rom" % refusal.get("refusal_cause"))
            controls += 1
            require(refusal.get("refusal_log"), "refusal cart captured no refusal line")
            controls += 1
            require(any("cartridge header does not check out" in line
                        for line in refusal.get("refusal_log", [])),
                    "refusal line does not name the header checksum: %r" % refusal.get("refusal_log"))
            controls += 1
            require(refusal.get("log") == refusal.get("refusal_log"),
                    "the refusal log and the raw log disagree")
            controls += 1

            blind = run("blind", authored_carts.refusal_cart(), no_log_interface=True)
            require(blind.get("load_ok") is False, "blind refusal cart reported load_ok true")
            controls += 1
            require(blind.get("log") == [], "no-command-27 control captured lines: %r" % blind.get("log"))
            controls += 1
            require(blind.get("refusal_log") == [],
                    "no-command-27 control produced a refusal line: %r" % blind.get("refusal_log"))
            controls += 1

            lockup = run("lockup", authored_carts.lockup_cart())
            require(lockup.get("load_ok") is True, "lockup cart was refused: %r" % lockup.get("refusal_cause"))
            controls += 1
            require(any("illegal opcode $D3 at PC $0150" in line for line in lockup.get("log", [])),
                    "lockup sentence is missing: %r" % lockup.get("log"))
            controls += 1
            require(lockup.get("lockup") == {"opcode": "D3", "pc": "0150"},
                    "lockup parse is %r" % lockup.get("lockup"))
            controls += 1

            edge = run("edge", authored_carts.lockup_cart(598))
            lockup_lines = [line for line in edge.get("log", []) if "illegal opcode" in line]
            require(len(lockup_lines) == 1,
                    "the window-edge stop was recorded %d times" % len(lockup_lines))
            controls += 1
            require(edge.get("lockup") == {"opcode": "D3", "pc": "0168"},
                    "edge lockup parse is %r" % edge.get("lockup"))
            controls += 1
            require(edge.get("frames_run") == 600,
                    "edge cart ran %r frames, expected 600" % edge.get("frames_run"))
            controls += 1

            clean = run("clean", authored_carts.uniform_cart())
            parsed = parse_log(clean.get("log", []))
            require(parsed["no_log"] is True, "a cart with no diagnostic line was not marked no_log")
            controls += 1
            require(not parsed["refusal"] and parsed["stop_reason"] is None and parsed["lockup"] is None,
                    "the clean cart produced a diagnostic line: %r" % parsed)
            controls += 1

            require(authored_carts.fatal_cart() is None,
                    "fatal_cart became authorable; add the core-backed fatal control")
            controls += 1
            parsed = parse_log([FATAL_SENTENCE])
            require(parsed["stop_reason"] == "unsupported bus operation",
                    "the fatal sentence did not parse: %r" % parsed)
            controls += 1
            require("GabbaBoy stopped this game because it reached a state it cannot continue from"
                    in FATAL_SENTENCE, "the fatal sentence changed")
            controls += 1
            print("fatal-parser-only: no reachable IO_DEFERRED_RW register on this core")
    except AssertionError as error:
        print("compat-log-controls FAIL: %s" % error, file=sys.stderr)
        return 1
    print("PASS compat log controls controls=%d" % controls)
    return 0


if __name__ == "__main__":
    sys.exit(main())
