#!/usr/bin/env python3
"""Classify one libretro measurement on the compatibility ladder.

This is the minimal tracer slice: rungs 0-2 (refused, admitted, picture) are evaluated and every
other rung is carried as "skip" until the sweep records its signals. The module is pure: no ctypes
and no file reads. `--self-test` proves the classifier rejects a boolean-only result and an
incomplete measurement. `--tracer CORE` generates one authored cart, drives it through the startup
lane with the given module, and prints one sanitized report row (a salted id, header facts and the
rung bitmap; never a filename, title, path or unsalted digest).
"""
import argparse, hashlib, json, os, pathlib, re, secrets, subprocess, sys, tempfile

RUNGS = ("refused", "admitted", "picture", "changing", "audio", "input",
         "matches-reference", "sustained", "playable")
FRAME_WINDOW = 600
SAMPLE_EVERY = 15

# The adapter builds these sentences from fixed text and numbers only (src/libretro/adapter.c).
LOCKUP_LINE = re.compile(r"illegal opcode \$([0-9A-Fa-f]{2}) at PC \$([0-9A-Fa-f]{4})")
FATAL_LINE = re.compile(r"reached a state it cannot continue from \[([^\],]+), code -?\d+\]")
REFUSAL_MARKERS = ("could not start this game", "does not support")


class LadderError(Exception):
    pass


def parse_log(lines):
    """Pure parser for the adapter's raw log lines.

    Returns the fatal stop name, the lockup opcode and PC (uppercase hex), the refusal sentences and
    a `no_log` marker. `no_log` is True when no refusal, fatal or lockup line is present: a cart is
    never assumed clean from silence, so the caller classifies it from its header instead. The
    adapter's informational "loaded ..." line is not diagnostic and does not clear `no_log`.
    """
    lines = list(lines or [])
    stop = None
    lockup = None
    refusal = []
    for line in lines:
        text = line.decode("utf-8", "replace") if isinstance(line, bytes) else str(line)
        match = LOCKUP_LINE.search(text)
        if match:
            lockup = {"opcode": match.group(1).upper(), "pc": match.group(2).upper()}
            stop = "CPU lockup"
        match = FATAL_LINE.search(text)
        if match:
            stop = match.group(1).strip()
        if any(marker in text for marker in REFUSAL_MARKERS):
            refusal.append(text)
    return {
        "stop_reason": stop,
        "lockup": lockup,
        "refusal": refusal,
        "no_log": not (refusal or stop or lockup),
    }


def salted_id(salt, rom):
    """Public cart identity: a salted SHA-256 prefix. The salt never leaves this process."""
    return hashlib.sha256(salt + b"\x00" + rom).hexdigest()[:16]


def _result(rungs, fault):
    bitmap = 0
    highest = -1
    for index, name in enumerate(RUNGS):
        if rungs[name] == "pass":
            bitmap |= 1 << index
            highest = index
    return {"rungs": dict(rungs), "rungs_bitmap": bitmap, "highest_rung": highest, "first_fault": fault}


def classify(measurement, reference=None):
    """Return the tri-state rung map, bitmap, highest passed rung and first fault.

    This slice reads only `load_ok`, `refusal_cause` and `distinct_values`; the remaining fields
    are carried through untouched so 37-02 and 37-03 extend the same contract.
    """
    if not isinstance(measurement, dict) or not isinstance(measurement.get("load_ok"), bool):
        raise LadderError("measurement must be a mapping with a boolean load_ok")
    rungs = {name: "skip" for name in RUNGS}
    if not measurement["load_ok"]:
        rungs["refused"] = "pass"
        cause = measurement.get("refusal_cause") or "unknown"
        return _result(rungs, "refusal:%s" % cause)
    rungs["refused"] = "fail"
    rungs["admitted"] = "pass"
    distinct = measurement.get("distinct_values")
    if not isinstance(distinct, int):
        raise LadderError("measurement.distinct_values must be an integer")
    if distinct >= 2:
        rungs["picture"] = "pass"
        return _result(rungs, None)
    rungs["picture"] = "fail"
    return _result(rungs, "uniform")


def check_result(result):
    """Reject anything that is not a ladder bitmap: the report is never a single pass/fail."""
    if isinstance(result, bool) or not isinstance(result, dict):
        raise LadderError("a classification must be a mapping, not a boolean")
    for key in ("rungs", "rungs_bitmap", "highest_rung", "first_fault"):
        if key not in result:
            raise LadderError("classification is missing %s" % key)
    if not isinstance(result["rungs_bitmap"], int) or result["rungs_bitmap"] < 0:
        raise LadderError("rungs_bitmap must be a non-negative integer")
    if not isinstance(result["highest_rung"], int):
        raise LadderError("highest_rung must be an integer")
    if set(result["rungs"]) != set(RUNGS):
        raise LadderError("rungs must name every ladder rung")
    if any(value not in ("pass", "fail", "skip") for value in result["rungs"].values()):
        raise LadderError("rung values must be pass, fail or skip")
    return result


GOOD = {
    "load_ok": True,
    "refusal_cause": None,
    "log": [],
    "mode": "dmg",
    "frames_run": 120,
    "distinct_values": 4,
    "distinct_digests": None,
    "samples": [],
    "audio": {"peak_l": None, "peak_r": None, "changes": None, "coverage": None},
    "input_response": None,
    "latency_frames": None,
    "wall_ratio": None,
    "stop_reason": None,
    "lockup": None,
}


def self_test():
    controls = 0
    good = check_result(classify(GOOD))
    if good["highest_rung"] != 2 or good["rungs_bitmap"] != (1 << 1) | (1 << 2) or good["first_fault"]:
        print("compat_ladder self-test FAIL good measurement classified wrong: %r" % good)
        return 1
    controls += 1

    refused = check_result(classify({"load_ok": False, "refusal_cause": "invalid-rom"}))
    if refused["highest_rung"] != 0 or refused["first_fault"] != "refusal:invalid-rom":
        print("compat_ladder self-test FAIL refused measurement classified wrong: %r" % refused)
        return 1
    controls += 1

    try:
        check_result(True)
    except LadderError:
        controls += 1
    else:
        print("compat_ladder self-test FAIL boolean-only result was accepted")
        return 1

    try:
        classify({"load_ok": True})
    except LadderError:
        controls += 1
    else:
        print("compat_ladder self-test FAIL incomplete measurement was accepted")
        return 1

    parsed = parse_log(["[GabbaBoy] The game's processor locked up "
                        "[illegal opcode $D3 at PC $0150]"])
    if parsed["lockup"] != {"opcode": "D3", "pc": "0150"} or parsed["stop_reason"] != "CPU lockup":
        print("compat_ladder self-test FAIL lockup line parsed wrong: %r" % parsed)
        return 1
    controls += 1

    parsed = parse_log(["[GabbaBoy] GabbaBoy stopped this game because it reached a state it cannot "
                        "continue from [unsupported bus operation, code 3]"])
    if parsed["stop_reason"] != "unsupported bus operation":
        print("compat_ladder self-test FAIL fatal line parsed wrong: %r" % parsed)
        return 1
    controls += 1

    parsed = parse_log(["[GabbaBoy] GabbaBoy could not start this game because its cartridge header "
                        "does not check out [header checksum $00, 32768 bytes]"])
    if not parsed["refusal"] or parsed["no_log"]:
        print("compat_ladder self-test FAIL refusal line parsed wrong: %r" % parsed)
        return 1
    controls += 1

    parsed = parse_log(["[GabbaBoy] loaded DMG-CPU-B; mapper header $00, 32768 ROM bytes, "
                        "0 save bytes, 0 clock bytes"])
    if not parsed["no_log"] or parsed["stop_reason"] or parsed["lockup"]:
        print("compat_ladder self-test FAIL informational line was treated as diagnostic: %r" % parsed)
        return 1
    controls += 1

    print("compat_ladder self-test pass controls=%d" % controls)
    return 0


def cart():
    """A 32 KiB ROM-only cart that draws a black bar over a white screen.

    The picture has many distinct brightness cells, so the tracer reaches rung 2 without any
    private bytes: the cart is generated here, never committed.
    """
    rom = bytearray(32768)
    rom[0x100:0x104] = bytes((0x00, 0xC3, 0x50, 0x01))
    rom[0x147], rom[0x148], rom[0x149] = 0x00, 0x00, 0x00
    code = [
        0x3E, 0xE4, 0xE0, 0x47,              # BGP: shade 3 is black, shade 0 is white
        0x21, 0x00, 0x80, 0x06, 0x10, 0xAF,  # tile 0: 16 bytes of 0x00
        0x22, 0x05, 0x20, 0xFC,              # LD (HL+),A; DEC B; JR NZ,-4
        0x3E, 0xFF, 0x06, 0x10,              # tile 1: 16 bytes of 0xFF
        0x22, 0x05, 0x20, 0xFC,
        0x21, 0x00, 0x98, 0x3E, 0x01, 0x06, 0x14,  # tile map row 0: 20 entries of tile 1
        0x22, 0x05, 0x20, 0xFC,
        0x3E, 0x91, 0xE0, 0x40,              # LCDC on
        0x18, 0xFE,                          # spin
    ]
    rom[0x150:0x150 + len(code)] = bytes(code)
    rom[0x14D] = (-sum(rom[0x134:0x14D]) - 25) & 0xFF
    return bytes(rom)


def _salt():
    try:
        salt = bytes.fromhex(os.environ.get("GBB_PRIVATE_CORPUS_SALT", ""))
    except ValueError:
        salt = b""
    return salt if len(salt) == 32 else secrets.token_bytes(32)


def tracer(core):
    with tempfile.TemporaryDirectory() as temporary:
        work = pathlib.Path(temporary)
        rom = cart()
        (work / "cart.gb").write_bytes(rom)
        (work / "script.json").write_text(json.dumps([{"run": 120}, {"capture": "final"}]))
        lane = pathlib.Path(__file__).with_name("libretro-startup-lane.py")
        done = subprocess.run(
            [sys.executable, "-I", str(lane), "--core", core, "--rom", str(work / "cart.gb"),
             "--script", str(work / "script.json"), "--out", str(work / "out")],
            capture_output=True, text=True, timeout=120)
        result_path = work / "out" / "result.json"
        if not result_path.exists():
            print("compat_ladder tracer FAIL lane produced no result: %s" % done.stdout.strip()[:200],
                  file=sys.stderr)
            return 1
        result = json.loads(result_path.read_text())

    load_ok = result.get("status") == "pass"
    final = result.get("landmarks", {}).get("final") or []
    measurement = {
        "load_ok": load_ok,
        "refusal_cause": None if load_ok else "core-refused",
        "log": [],
        "mode": "dmg" if rom[0x143] not in (0x80, 0xC0) else "cgb",
        "frames_run": result.get("calls"),
        "distinct_values": len(set(final)),
        "distinct_digests": None,
        "samples": [],
        "audio": {"peak_l": None, "peak_r": None, "changes": None, "coverage": None},
        "input_response": None,
        "latency_frames": None,
        "wall_ratio": None,
        "stop_reason": None,
        "lockup": None,
    }
    classification = check_result(classify(measurement))
    row = {
        "id": salted_id(_salt(), rom),
        "size_bytes": len(rom),
        "mapper_type": rom[0x147],
        "rom_size_code": rom[0x148],
        "ram_size_code": rom[0x149],
        "cgb_flag": rom[0x143],
        "mode": measurement["mode"],
        "rungs_bitmap": classification["rungs_bitmap"],
        "highest_rung": classification["highest_rung"],
        "first_fault": classification["first_fault"],
    }
    print(json.dumps(row, sort_keys=True))
    return 0 if load_ok else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--tracer", metavar="CORE")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        return tracer(args.tracer)
    except LadderError as error:
        print("compat_ladder-invalid: %s" % error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
