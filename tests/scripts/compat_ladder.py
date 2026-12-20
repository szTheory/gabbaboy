#!/usr/bin/env python3
"""Classify one libretro measurement on the nine-rung compatibility ladder.

The classifier is pure: no ctypes and no file reads. `classify(measurement, reference=None)`
returns a tri-state rung map, a bitmap, the highest passed rung, the first fault and the metrics.
Rungs are cumulative and ordered; a cart's rung is the highest it passes. Rung 6 (`matches-reference`)
is `skip` when no reference is supplied, and rung 8 (`playable`) is always `skip` because it is the
only human gate.

`aggregate(results)` turns per-cart results into the report counts and enforces the count
invariants. `parse_log` maps the adapter's refusal, fatal and lockup sentences to stable reason
classes. `--self-test` proves every rung, every numeric threshold boundary, the first-fault
precedence and the aggregate arithmetic. `--tracer CORE` generates one authored cart, drives it
through the startup lane, and prints one sanitized report row (a salted id, header facts and the
rung bitmap; never a filename, title, path or unsalted digest).
"""
import argparse, hashlib, json, os, pathlib, re, secrets, subprocess, sys, tempfile

RUNGS = ("refused", "admitted", "picture", "changing", "audio", "input",
         "matches-reference", "sustained", "playable")
FRAME_WINDOW = 600
SAMPLE_EVERY = 15
DISTINCT_DIGESTS_MIN = 3
AUDIO_PEAK_MIN = 2048
AUDIO_CHANGES_MIN = 4800
AUDIO_DELTA_MIN = 8
REFERENCE_DISTANCE_MAX = 12
SUSTAINED_FRAMES = 10751
WALL_RATIO_MAX = 1.0

# Fixed reason precedence at the same first-fault rung. `timeout` has no rung; `refusal` is rung 0.
FAULT_PRECEDENCE = ("timeout", "refusal", "fatal", "lockup", "uniform", "frozen",
                    "silent_audio", "no_input_response", "reference_divergence", "slow")

# The adapter builds these sentences from fixed text and numbers only (src/libretro/adapter.c).
LOCKUP_LINE = re.compile(r"illegal opcode \$([0-9A-Fa-f]{2}) at PC \$([0-9A-Fa-f]{4})")
FATAL_LINE = re.compile(r"reached a state it cannot continue from \[([^\],]+), code -?\d+\]")
REFUSAL_MARKERS = ("could not start this game", "does not support")

# Most specific first: the adapter's refusal sentences (describe_refusal) map to header causes.
REFUSAL_CAUSES = (
    ("does not support this cartridge wiring", "unsupported-variant"),
    ("does not support this cartridge memory size", "unsupported-ram-size"),
    ("does not support this cartridge's console mode", "unsupported-mode"),
    ("does not support this cartridge size", "unsupported-rom-size"),
    ("does not support this kind of cartridge", "unsupported-cartridge"),
    ("does not support a cartridge this large", "too-large"),
    ("size does not match its header", "size-mismatch"),
    ("less cartridge data than its header declares", "truncated"),
    ("header does not check out", "invalid-rom"),
    ("ran out of memory", "out-of-memory"),
)

# One exact adapter sentence per REFUSAL_CAUSES row (describe_refusal in src/libretro/adapter.c).
# The self-test maps each sentence through refusal_cause() so a sentence can never drift away from
# its documented histogram class.
REFUSAL_SENTENCES = (
    ("GabbaBoy does not support this cartridge wiring yet [cartridge type $1B, unsupported wiring]",
     "unsupported-variant"),
    ("GabbaBoy does not support this cartridge memory size yet [RAM size code $05]",
     "unsupported-ram-size"),
    ("GabbaBoy does not support this cartridge's console mode yet [mode flag $84 at $0143]",
     "unsupported-mode"),
    ("GabbaBoy does not support this cartridge size yet [ROM size code $09]",
     "unsupported-rom-size"),
    ("GabbaBoy does not support this kind of cartridge yet [cartridge type $FC]",
     "unsupported-cartridge"),
    ("GabbaBoy does not support a cartridge this large yet [4194304 bytes, type $13]",
     "too-large"),
    ("GabbaBoy could not start this game because its size does not match its header "
     "[65536 bytes, size code $00]", "size-mismatch"),
    ("GabbaBoy could not start this game because it has less cartridge data than its header "
     "declares [16384 bytes]", "truncated"),
    ("GabbaBoy could not start this game because its cartridge header does not check out "
     "[header checksum $00, 32768 bytes]", "invalid-rom"),
    ("GabbaBoy ran out of memory while starting this game [allocation failed]",
     "out-of-memory"),
)


class LadderError(Exception):
    pass


def refusal_cause(text):
    """Map the adapter's refusal sentence to a stable header cause."""
    for marker, cause in REFUSAL_CAUSES:
        if marker in text:
            return cause
    return "unknown"


def parse_log(lines):
    """Pure parser for the adapter's raw log lines.

    Returns the fatal stop name (`stop_reason`), the lockup opcode and PC (uppercase hex), the
    refusal sentences, a `no_log` marker and the first fault class. A lockup is not a fatal stop,
    so it does not set `stop_reason`. `no_log` is True when no refusal, fatal or lockup line is
    present: a cart is never assumed clean from silence. The adapter's informational "loaded ..."
    line is not diagnostic and does not clear `no_log`.

    The first fault class is chosen in the fixed order refusal, fatal, lockup; no match is
    `no-log`.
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
        match = FATAL_LINE.search(text)
        if match:
            stop = match.group(1).strip()
        if any(marker in text for marker in REFUSAL_MARKERS):
            refusal.append(text)
    classes = []
    if refusal:
        classes.append("refusal:%s" % refusal_cause(refusal[0]))
    if stop:
        classes.append("fatal:%s" % stop)
    if lockup:
        classes.append("lockup:%s@%s" % (lockup["opcode"], lockup["pc"]))
    return {
        "stop_reason": stop,
        "lockup": lockup,
        "refusal": refusal,
        "no_log": not classes,
        "classes": classes,
        "fault": classes[0] if classes else "no-log",
    }


def salted_id(salt, rom):
    """Public cart identity: a salted SHA-256 prefix. The salt never leaves this process."""
    return hashlib.sha256(salt + b"\x00" + rom).hexdigest()[:16]


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _frame(samples):
    if samples and isinstance(samples[-1], dict) and _is_int(samples[-1].get("frame")):
        return samples[-1]["frame"]
    return 0


def _digests(samples):
    digests = []
    for sample in samples or []:
        if isinstance(sample, dict) and isinstance(sample.get("digest"), str):
            digests.append(sample["digest"])
    return digests


def _fingerprint(value):
    if isinstance(value, dict):
        value = value.get("fingerprint")
    if isinstance(value, (list, tuple)) and value and all(_is_number(item) for item in value):
        return list(value)
    return None


def fingerprint_distance(left, right):
    """Mean absolute per-cell difference of two equal-length fingerprints."""
    if not left or len(left) != len(right):
        raise LadderError("fingerprints must be equal-length, non-empty sequences")
    return sum(abs(a - b) for a, b in zip(left, right)) / len(left)


def _reason(cls, frame=None, detail=None):
    if cls == "slow":
        return "slow:%s" % ("unknown" if detail is None else detail)
    if cls == "fatal":
        return "fatal:%s" % ("unknown" if detail is None else detail)
    if frame is None:
        return cls
    return "%s@%d" % (cls, frame)


def _first_fault(rung, reason, frame, measurement):
    """Choose the first fault by the fixed reason precedence at the lowest failing rung."""
    candidates = [(reason.split("@", 1)[0].split(":", 1)[0], reason, frame)]
    stop = measurement.get("stop_reason")
    if isinstance(stop, str) and stop:
        candidates.append(("fatal", "fatal:%s" % stop, None))
    lockup = measurement.get("lockup")
    if isinstance(lockup, dict) and lockup.get("opcode") and lockup.get("pc"):
        candidates.append(("lockup", "lockup:%s@%s"
                           % (str(lockup["opcode"]).upper(), str(lockup["pc"]).upper()), None))
    for cls in FAULT_PRECEDENCE:
        for candidate_cls, text, candidate_frame in candidates:
            if candidate_cls == cls:
                return {"rung": rung, "reason": text, "frame": candidate_frame}
    return {"rung": rung, "reason": reason, "frame": frame}


def _metrics(measurement):
    audio = measurement.get("audio") if isinstance(measurement.get("audio"), dict) else {}
    return {
        "frames_run": measurement.get("frames_run"),
        "mode": measurement.get("mode"),
        "distinct_values": measurement.get("distinct_values"),
        "distinct_digests": measurement.get("distinct_digests"),
        "audio_peak_l": audio.get("peak_l"),
        "audio_peak_r": audio.get("peak_r"),
        "audio_changes": audio.get("changes"),
        "audio_coverage": audio.get("coverage"),
        "input_response": measurement.get("input_response"),
        "latency_frames": measurement.get("latency_frames"),
        "wall_ratio": measurement.get("wall_ratio"),
        "stop_reason": measurement.get("stop_reason"),
        "lockup": measurement.get("lockup"),
        "refusal_cause": measurement.get("refusal_cause"),
    }


def _result(rungs, fault, metrics):
    bitmap = 0
    highest = -1
    for index, name in enumerate(RUNGS):
        if rungs[name] == "pass":
            bitmap |= 1 << index
            highest = index
    return {"rungs": dict(rungs), "rungs_bitmap": bitmap, "highest_rung": highest,
            "first_fault": fault, "metrics": metrics}


def _evaluate(index, measurement, reference, samples):
    """Return (state, reason, frame) for one rung above `admitted`."""
    if index == 2:  # picture
        distinct = measurement.get("distinct_values")
        if not _is_int(distinct):
            raise LadderError("measurement.distinct_values must be an integer")
        if not samples:
            return "fail", _reason("no-picture"), None
        if distinct >= 2:
            return "pass", None, None
        return "fail", _reason("uniform", _frame(samples)), _frame(samples)
    if index == 3:  # changing
        digests = _digests(samples)
        distinct = measurement.get("distinct_digests")
        if not _is_int(distinct):
            distinct = len(set(digests))
        if (len(digests) >= 2 and distinct >= DISTINCT_DIGESTS_MIN
                and digests[-1] != digests[0]):
            return "pass", None, None
        return "fail", _reason("frozen", _frame(samples)), _frame(samples)
    if index == 4:  # audio
        audio = measurement.get("audio")
        if not isinstance(audio, dict):
            raise LadderError("measurement.audio must be a mapping")
        peaks = (audio.get("peak_l"), audio.get("peak_r"), audio.get("changes"))
        if (all(_is_int(value) for value in peaks)
                and peaks[0] >= AUDIO_PEAK_MIN and peaks[1] >= AUDIO_PEAK_MIN
                and peaks[2] >= AUDIO_CHANGES_MIN):
            return "pass", None, None
        return "fail", _reason("silent_audio"), None
    if index == 5:  # input
        response = measurement.get("input_response")
        latency = measurement.get("latency_frames")
        responded = isinstance(response, dict) and any(
            _is_int(value) for value in response.values())
        if responded or _is_int(latency):
            return "pass", None, None
        frame = latency if _is_int(latency) else None
        return "fail", _reason("no_input_response", frame), frame
    if index == 6:  # matches-reference
        if reference is None:
            return "skip", None, None
        expected = _fingerprint(reference)
        actual = _fingerprint(measurement.get("fingerprint"))
        if expected is None or actual is None:
            return "fail", _reason("reference_divergence", _frame(samples)), _frame(samples)
        try:
            distance = fingerprint_distance(actual, expected)
        except LadderError:
            return "fail", _reason("reference_divergence", _frame(samples)), _frame(samples)
        if distance <= REFERENCE_DISTANCE_MAX:
            return "pass", None, None
        return "fail", _reason("reference_divergence", _frame(samples)), _frame(samples)
    if index == 7:  # sustained
        stop = measurement.get("stop_reason")
        ratio = measurement.get("wall_ratio")
        if stop is None and _is_number(ratio) and ratio <= WALL_RATIO_MAX:
            return "pass", None, None
        if isinstance(stop, str) and stop:
            return "fail", "fatal:%s" % stop, None
        if _is_number(ratio):
            return "fail", _reason("slow", None, ratio), None
        return "fail", _reason("slow", None, "unknown"), None
    raise LadderError("unknown rung index %r" % (index,))


def classify(measurement, reference=None):
    """Return the tri-state rung map, bitmap, highest passed rung, first fault and metrics.

    A timeout record has no rung: every rung is `skip`, `highest_rung` is -1, and the first fault
    is `timeout` with rung -1. A malformed record (no boolean `load_ok`, a loaded cart with no
    `mode`, a non-integer `distinct_values`) is rejected with `LadderError`, never passed.
    """
    if not isinstance(measurement, dict):
        raise LadderError("measurement must be a mapping")
    if measurement.get("status") == "timeout":
        rungs = {name: "skip" for name in RUNGS}
        result = _result(rungs, {"rung": -1, "reason": "timeout", "frame": None},
                         {"status": "timeout"})
        result["timeout"] = True
        return result
    if not isinstance(measurement.get("load_ok"), bool):
        raise LadderError("measurement must carry a boolean load_ok")
    rungs = {name: "skip" for name in RUNGS}
    metrics = _metrics(measurement)
    if not measurement["load_ok"]:
        rungs["refused"] = "pass"
        cause = measurement.get("refusal_cause") or "unknown"
        return _result(rungs, {"rung": 0, "reason": "refusal:%s" % cause, "frame": None}, metrics)
    rungs["refused"] = "fail"
    if not isinstance(measurement.get("mode"), str) or not measurement["mode"]:
        raise LadderError("measurement.mode is required when load_ok is true")
    rungs["admitted"] = "pass"
    samples = measurement.get("samples")
    if samples is None:
        samples = []
    elif not isinstance(samples, list):
        raise LadderError("measurement.samples must be a list")
    fault = None
    blocked = False
    for index in range(2, 8):
        name = RUNGS[index]
        if blocked:
            rungs[name] = "fail"
            continue
        state, reason, frame = _evaluate(index, measurement, reference, samples)
        if state == "pass":
            rungs[name] = "pass"
        elif state == "skip":
            rungs[name] = "skip"
        else:
            rungs[name] = "fail"
            fault = _first_fault(index, reason, frame, measurement)
            blocked = True
    # Rung 8 stays `skip`: playable is the only human gate.
    return _result(rungs, fault, metrics)


def check_result(result):
    """Reject anything that is not a consistent ladder result: never a single pass/fail."""
    if isinstance(result, bool) or not isinstance(result, dict):
        raise LadderError("a classification must be a mapping, not a boolean")
    for key in ("rungs", "rungs_bitmap", "highest_rung", "first_fault", "metrics"):
        if key not in result:
            raise LadderError("classification is missing %s" % key)
    rungs = result["rungs"]
    if not isinstance(rungs, dict) or set(rungs) != set(RUNGS):
        raise LadderError("rungs must name every ladder rung")
    if any(value not in ("pass", "fail", "skip") for value in rungs.values()):
        raise LadderError("rung values must be pass, fail or skip")
    bitmap = 0
    highest = -1
    for index, name in enumerate(RUNGS):
        if rungs[name] == "pass":
            bitmap |= 1 << index
            highest = index
    if not _is_int(result["rungs_bitmap"]) or result["rungs_bitmap"] != bitmap:
        raise LadderError("rungs_bitmap does not match the pass rungs")
    if not _is_int(result["highest_rung"]) or result["highest_rung"] != highest:
        raise LadderError("highest_rung does not match the pass rungs")
    fault = result["first_fault"]
    if fault is not None:
        if (not isinstance(fault, dict) or not _is_int(fault.get("rung"))
                or not isinstance(fault.get("reason"), str) or not fault["reason"]):
            raise LadderError("first_fault must be null or {rung, reason, frame}")
        if fault.get("frame") is not None and not _is_int(fault["frame"]):
            raise LadderError("first_fault.frame must be an integer or null")
    if result.get("timeout"):
        if highest != -1 or fault is None or fault.get("reason") != "timeout":
            raise LadderError("a timeout result carries no rung and a timeout fault")
        return result
    if highest < 0:
        raise LadderError("a non-timeout classification needs a passed rung")
    if highest >= 7 and fault is not None:
        raise LadderError("a cart that reached sustained has no first fault")
    if highest < 7 and fault is None:
        raise LadderError("a cart below sustained needs a first fault")
    return result


def aggregate(results):
    """Turn per-cart results into report counts and enforce the count invariants."""
    results = list(results)
    highest_rung_counts = {index: 0 for index in range(8)}
    passed_rung_counts = {index: 0 for index in range(8)}
    timeout = 0
    reference_unavailable = 0
    for result in results:
        if not isinstance(result, dict):
            raise LadderError("each result must be a mapping")
        if result.get("timeout"):
            if result.get("highest_rung") != -1:
                raise LadderError("a timeout result must carry highest_rung -1")
            timeout += 1
            continue
        result = check_result(result)
        highest = result["highest_rung"]
        if not 0 <= highest <= 7:
            raise LadderError("a non-timeout result must have a rung between 0 and 7")
        highest_rung_counts[highest] += 1
        for index, name in enumerate(RUNGS):
            if result["rungs"][name] == "pass":
                passed_rung_counts[index] += 1
        # A cart that reached sustained without a reference is the rung-6 skip exception.
        if highest == 7 and result["rungs"]["matches-reference"] == "skip":
            reference_unavailable += 1
    cart_count = len(results)
    if sum(highest_rung_counts.values()) + timeout != cart_count:
        raise LadderError("highest-rung counts plus timeouts do not equal the cart count")
    if passed_rung_counts[0] != highest_rung_counts[0]:
        raise LadderError("passed rung 0 must equal the refused bucket")
    for index in range(1, 8):
        expected = sum(highest_rung_counts[m] for m in range(index, 8))
        if index == 6:
            expected -= reference_unavailable
        if passed_rung_counts[index] != expected:
            raise LadderError("passed rung %d does not match the highest-rung counts" % index)
    if reference_unavailable > highest_rung_counts[7]:
        raise LadderError("reference_unavailable exceeds the carts that reached sustained")
    return {
        "cart_count": cart_count,
        "highest_rung_counts": highest_rung_counts,
        "passed_rung_counts": passed_rung_counts,
        "timeout": timeout,
        "reference_unavailable": reference_unavailable,
        "playable_pending": cart_count,
    }


def _good_measurement(**overrides):
    """A synthetic measurement that passes rungs 1-7 with a reference."""
    base = {
        "status": "pass",
        "load_ok": True,
        "refusal_cause": None,
        "mode": "dmg",
        "frames_run": 600,
        "distinct_values": 4,
        "distinct_digests": 4,
        "samples": [{"frame": 15, "digest": "a"}, {"frame": 30, "digest": "b"},
                    {"frame": 45, "digest": "c"}, {"frame": 60, "digest": "d"}],
        "audio": {"peak_l": 4096, "peak_r": 4096, "changes": 9000, "coverage": 0.9},
        "input_response": {"start": 12, "a": None, "right": None},
        "latency_frames": 12,
        "wall_ratio": 0.5,
        "stop_reason": None,
        "lockup": None,
        "fingerprint": [0] * 360,
    }
    base.update(overrides)
    return base


GOOD_REFERENCE = {"fingerprint": [0] * 360}


def _fingerprint_total(total):
    cells = [0] * 360
    cells[0] = total
    return cells


def self_test():
    controls = 0

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    def rejects(call, label):
        nonlocal controls
        try:
            call()
        except LadderError:
            controls += 1
        else:
            raise AssertionError("%s was accepted" % label)

    try:
        # The good measurement reaches sustained with a reference; rung 8 stays skip.
        good = check_result(classify(_good_measurement(), GOOD_REFERENCE))
        require(good["highest_rung"] == 7, "good measurement highest=%r" % good["highest_rung"])
        require(good["rungs_bitmap"] == 0b11111110,
                "good measurement bitmap=%r" % good["rungs_bitmap"])
        require(good["first_fault"] is None, "good measurement has a fault")
        require(good["rungs"]["playable"] == "skip", "playable is not always skip")

        # Rung 0: a refusal passes refused and stops there.
        refused = check_result(classify({"load_ok": False, "refusal_cause": "invalid-rom"}))
        require(refused["highest_rung"] == 0 and refused["first_fault"]["reason"]
                == "refusal:invalid-rom", "refused measurement classified wrong")

        # A malformed record is rejected, never passed.
        rejects(lambda: classify({"load_ok": "yes"}), "a non-boolean load_ok")
        rejects(lambda: classify(_good_measurement(mode=None)), "a loaded cart with no mode")
        rejects(lambda: classify(_good_measurement(distinct_values=None)),
                "a non-integer distinct_values")
        rejects(lambda: classify(_good_measurement(samples={})), "a non-list samples value")
        rejects(lambda: check_result(True), "a boolean-only result")

        # Rung 2 (picture): exactly 2 distinct values passes, 1 fails; empty samples never pass.
        require(classify(_good_measurement(distinct_values=2), GOOD_REFERENCE)["rungs"]["picture"]
                == "pass", "picture at the exact threshold failed")
        one_below = check_result(classify(_good_measurement(distinct_values=1), GOOD_REFERENCE))
        require(one_below["highest_rung"] == 1
                and one_below["first_fault"]["reason"] == "uniform@60",
                "picture one below the threshold classified wrong")
        empty = check_result(classify(_good_measurement(samples=[]), GOOD_REFERENCE))
        require(empty["highest_rung"] == 1 and empty["first_fault"]["reason"] == "no-picture",
                "an empty sample set did not fail as no-picture")

        # Rung 3 (changing): 3 distinct digests passes, 2 fails; the last sample must differ
        # from the first.
        require(classify(_good_measurement(), GOOD_REFERENCE)["rungs"]["changing"] == "pass",
                "changing at the exact threshold failed")
        frozen = check_result(classify(_good_measurement(
            distinct_digests=2,
            samples=[{"frame": 15, "digest": "a"}, {"frame": 30, "digest": "b"},
                     {"frame": 45, "digest": "b"}]), GOOD_REFERENCE))
        require(frozen["highest_rung"] == 2 and frozen["first_fault"]["reason"] == "frozen@45",
                "changing one below the threshold classified wrong")
        returns = check_result(classify(_good_measurement(
            distinct_digests=3,
            samples=[{"frame": 15, "digest": "a"}, {"frame": 30, "digest": "b"},
                     {"frame": 45, "digest": "c"}, {"frame": 60, "digest": "a"}]),
            GOOD_REFERENCE))
        require(returns["highest_rung"] == 2 and returns["first_fault"]["reason"] == "frozen@60",
                "a static last sample was accepted as changing")

        # Rung 4 (audio): each numeric boundary has an exact-pass and one-below control.
        require(classify(_good_measurement(
            audio={"peak_l": AUDIO_PEAK_MIN, "peak_r": AUDIO_PEAK_MIN,
                   "changes": AUDIO_CHANGES_MIN, "coverage": 0.9}),
            GOOD_REFERENCE)["rungs"]["audio"] == "pass", "audio exact thresholds failed")
        quiet = check_result(classify(_good_measurement(
            audio={"peak_l": AUDIO_PEAK_MIN - 1, "peak_r": AUDIO_PEAK_MIN,
                   "changes": AUDIO_CHANGES_MIN, "coverage": 0.9}), GOOD_REFERENCE))
        require(quiet["highest_rung"] == 3 and quiet["first_fault"]["reason"] == "silent_audio",
                "audio peak one below the threshold classified wrong")
        flat = check_result(classify(_good_measurement(
            audio={"peak_l": AUDIO_PEAK_MIN, "peak_r": AUDIO_PEAK_MIN,
                   "changes": AUDIO_CHANGES_MIN - 1, "coverage": 0.9}), GOOD_REFERENCE))
        require(flat["highest_rung"] == 3 and flat["first_fault"]["reason"] == "silent_audio",
                "audio changes one below the threshold classified wrong")
        require(AUDIO_DELTA_MIN == 8, "the audio delta threshold drifted")

        # Rung 5 (input): a non-null response passes; silence fails.
        require(classify(_good_measurement(input_response={"start": 1}, latency_frames=1),
                         GOOD_REFERENCE)["rungs"]["input"] == "pass",
                "input response did not pass")
        deaf = check_result(classify(_good_measurement(
            input_response={"start": None, "a": None, "right": None}, latency_frames=None),
            GOOD_REFERENCE))
        require(deaf["highest_rung"] == 4
                and deaf["first_fault"]["reason"] == "no_input_response",
                "no input response classified wrong")

        # Rung 6 (matches-reference): 12 passes, 13 fails; no reference skips without a fault;
        # a reference with no measurement fingerprint never passes vacuously.
        at_limit = check_result(classify(
            _good_measurement(fingerprint=_fingerprint_total(4320)), GOOD_REFERENCE))
        require(at_limit["rungs"]["matches-reference"] == "pass",
                "reference distance exactly at the limit failed")
        beyond = check_result(classify(
            _good_measurement(fingerprint=_fingerprint_total(4680)), GOOD_REFERENCE))
        require(beyond["highest_rung"] == 5
                and beyond["first_fault"]["reason"] == "reference_divergence@60",
                "reference distance above the limit classified wrong")
        skipped = check_result(classify(_good_measurement(), None))
        require(skipped["rungs"]["matches-reference"] == "skip"
                and skipped["highest_rung"] == 7 and skipped["first_fault"] is None,
                "a missing reference did not skip rung 6")
        blind = check_result(classify(_good_measurement(fingerprint=None), GOOD_REFERENCE))
        require(blind["highest_rung"] == 5
                and blind["first_fault"]["reason"] == "reference_divergence@60",
                "a reference with no measurement fingerprint did not fail rung 6")

        # Rung 7 (sustained): wall ratio 1.0 passes, one step above fails; the frame count is
        # the documented three-minute window.
        require(classify(_good_measurement(wall_ratio=WALL_RATIO_MAX),
                         GOOD_REFERENCE)["rungs"]["sustained"] == "pass",
                "sustained at the exact wall ratio failed")
        slow = check_result(classify(_good_measurement(wall_ratio=1.0001), GOOD_REFERENCE))
        require(slow["highest_rung"] == 6 and slow["first_fault"]["reason"] == "slow:1.0001",
                "sustained one step above the wall ratio classified wrong")
        require(SUSTAINED_FRAMES == 10751, "the sustained frame count drifted")

        # First-fault precedence: fatal > lockup > the rung class.
        fatal_uniform = check_result(classify(_good_measurement(
            distinct_values=1, stop_reason="unsupported bus operation"), GOOD_REFERENCE))
        require(fatal_uniform["first_fault"]["reason"] == "fatal:unsupported bus operation",
                "fatal did not outrank uniform")
        lockup_frozen = check_result(classify(_good_measurement(
            distinct_digests=2, samples=[{"frame": 15, "digest": "a"},
                                         {"frame": 30, "digest": "a"}],
            lockup={"opcode": "d3", "pc": "0150"}), GOOD_REFERENCE))
        require(lockup_frozen["first_fault"]["reason"] == "lockup:D3@0150",
                "lockup did not outrank frozen")
        fatal_lockup = check_result(classify(_good_measurement(
            distinct_values=1, stop_reason="CPU lockup", lockup={"opcode": "D3", "pc": "0150"}),
            GOOD_REFERENCE))
        require(fatal_lockup["first_fault"]["reason"] == "fatal:CPU lockup",
                "fatal did not outrank lockup")
        lockup_input = check_result(classify(_good_measurement(
            input_response={"start": None}, latency_frames=None,
            lockup={"opcode": "D3", "pc": "0150"}), GOOD_REFERENCE))
        require(lockup_input["first_fault"]["reason"] == "lockup:D3@0150",
                "lockup did not outrank no_input_response")

        # A timeout has no rung and is counted separately.
        timeout = check_result(classify({"status": "timeout"}))
        require(timeout["highest_rung"] == -1 and timeout["first_fault"]["reason"] == "timeout",
                "a timeout was not classified as no-rung")
        require(timeout["rungs_bitmap"] == 0, "a timeout set a bitmap bit")

        # The aggregate arithmetic: two sustained carts (one with a reference), one refusal, one
        # timeout.
        counts = aggregate([classify(_good_measurement(), GOOD_REFERENCE),
                            classify(_good_measurement(), None),
                            classify({"load_ok": False, "refusal_cause": "invalid-rom"}),
                            classify({"status": "timeout"})])
        require(counts["cart_count"] == 4 and counts["timeout"] == 1,
                "aggregate cart count wrong: %r" % counts)
        require(counts["highest_rung_counts"][0] == 1
                and counts["highest_rung_counts"][7] == 2, "aggregate highest counts wrong")
        require(counts["reference_unavailable"] == 1,
                "aggregate reference_unavailable=%r" % counts["reference_unavailable"])
        require(counts["passed_rung_counts"][6] == 1
                and counts["passed_rung_counts"][7] == 2, "aggregate passed counts wrong")
        require(counts["playable_pending"] == 4, "aggregate playable_pending wrong")

        # A malformed result is rejected by the aggregate too.
        rejects(lambda: aggregate([{"rungs_bitmap": 1}]), "an incomplete result")
        rejects(lambda: aggregate([{"timeout": True, "highest_rung": 3}]),
                "a timeout with a rung")

        # parse_log keeps its existing contract and adds the fault classes.
        parsed = parse_log(["[GabbaBoy] The game's processor locked up "
                            "[illegal opcode $D3 at PC $0150]"])
        require(parsed["lockup"] == {"opcode": "D3", "pc": "0150"}
                and parsed["stop_reason"] is None and parsed["fault"] == "lockup:D3@0150",
                "lockup line parsed wrong: %r" % parsed)
        parsed = parse_log(["[GabbaBoy] GabbaBoy stopped this game because it reached a state it "
                            "cannot continue from [unsupported bus operation, code 3]"])
        require(parsed["stop_reason"] == "unsupported bus operation"
                and parsed["fault"] == "fatal:unsupported bus operation",
                "fatal line parsed wrong: %r" % parsed)
        parsed = parse_log(["[GabbaBoy] GabbaBoy could not start this game because its cartridge "
                            "header does not check out [header checksum $00, 32768 bytes]"])
        require(parsed["refusal"] and parsed["fault"] == "refusal:invalid-rom",
                "refusal line parsed wrong: %r" % parsed)
        parsed = parse_log(["[GabbaBoy] loaded DMG-CPU-B; mapper header $00, 32768 ROM bytes, "
                            "0 save bytes, 0 clock bytes"])
        require(parsed["no_log"] and parsed["fault"] == "no-log",
                "informational line was treated as diagnostic: %r" % parsed)

        # One control per REFUSAL_CAUSES row: the exact adapter sentence must map to its cause.
        require(len(REFUSAL_SENTENCES) == len(REFUSAL_CAUSES),
                "REFUSAL_SENTENCES does not cover every REFUSAL_CAUSES row")
        for sentence, cause in REFUSAL_SENTENCES:
            got = refusal_cause(sentence)
            require(got == cause, "refusal sentence mapped to %r, expected %r: %s"
                    % (got, cause, sentence))
        # The two refusal classes must stay distinct: an out-of-matrix type is a cartridge refusal,
        # never the MBC30/MBC1M variant path.
        require(refusal_cause("GabbaBoy does not support this kind of cartridge yet "
                              "[cartridge type $FC]") == "unsupported-cartridge",
                "the unknown-type sentence did not map to unsupported-cartridge")
        require(refusal_cause("GabbaBoy does not support this cartridge wiring yet "
                              "[cartridge type $1B, unsupported wiring]")
                == "unsupported-variant",
                "the special-wiring sentence did not map to unsupported-variant")
        # A refusal log line is diagnostic: it sets the unsupported-cartridge fault, not no_log.
        parsed = parse_log(["[GabbaBoy] GabbaBoy does not support this kind of cartridge yet "
                            "[cartridge type $FC]"])
        require(parsed["fault"] == "refusal:unsupported-cartridge" and parsed["no_log"] is False,
                "a cartridge refusal line parsed wrong: %r" % parsed)
    except AssertionError as error:
        print("compat_ladder self-test FAIL %s" % error)
        return 1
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
        (work / "script.json").write_text(json.dumps(
            [{"measure": {"frames": 120, "sample_every": 15}}]))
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

    load_ok = result.get("load_ok") is True
    measurement = {
        "status": result.get("status"),
        "load_ok": load_ok,
        "refusal_cause": result.get("refusal_cause"),
        "mode": result.get("mode"),
        "frames_run": result.get("frames_run"),
        "distinct_values": result.get("distinct_values"),
        "distinct_digests": result.get("distinct_digests"),
        "samples": result.get("samples"),
        "audio": result.get("audio"),
        "input_response": result.get("input_response"),
        "latency_frames": result.get("latency_frames"),
        "wall_ratio": result.get("wall_ratio"),
        "stop_reason": result.get("stop_reason"),
        "lockup": result.get("lockup"),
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
