#!/usr/bin/env python3
"""Run one bounded, sanitized LAT-02 measurement on the owner's Steam Deck.

The agent cannot run the target device, so this script is the one bounded command the owner runs in
Desktop Mode's terminal:

  python3 -I tests/scripts/compat_deck.py --core <installed .so> --frames 600 --log deck-log.txt

It generates the authored line-72 cart in memory (no cart file is staged or transferred), drives the
line-72 deferred and immediate variants and the four responsiveness axes through the startup lane
against the installed Linux core, and writes a `key: value` log. The run is headless and windowed:
the script never launches RetroArch, never enters full-screen mode and never changes the device mode.
It is bounded by a fixed frame budget and a per-run timeout.

Privacy contract (T-37-33, T-37-36):

* The core is identified by its basename and `core_sha256` only; no absolute core path is printed.
* The log path goes through `compat_sweep.require_private_output`: a path inside this checkout that
  is not git-ignored is refused, while a path outside the checkout (the Deck copy, which has no
  `.git`) is allowed and recorded as `outside-repo`.
* Home-directory prefixes, the repository root, the temporary cart directory and the core path are
  redacted before anything is written.
* No cartridge title, filename, corpus path, ROM digest or per-cart row is recorded.

The decision is a pure function of the line-72 counts. Two rules are kept: the pre-fix rule is
history (the Phase 37 measurement), and the post-fix rule judges the v0.7.0 candidate:

  pre-fix   in-scope iff line72_deferred == 3 and every line72_immediate == 1   (default)
  post-fix  in-scope iff line72_deferred == 2 and every line72_immediate == 1   (--post-fix)

Both are `out-of-scope` otherwise; a missing count is `out-of-scope` with an `inconclusive` reason.
`--post-fix` also selects the post-fix rule for `--check`, which re-judges a sanitized log. A
pre-fix log (deferred 3) therefore fails the post-fix check, so old bytes cannot be presented as
post-fix evidence.

`within_budget(ratio, precision=2)` rounds a wall ratio to the stated precision and treats exactly
1.0 as within budget, so a ratio that displays as 1.00 is not reported as over budget.

Usage:
  compat_deck.py --core CORE --log LOG [--cart CART] [--frames N] [--post-fix]
  compat_deck.py --check LOG [--post-fix]
  compat_deck.py --self-test
"""
import argparse
import hashlib
import importlib.util
import json
import pathlib
import platform
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
LANE = HERE / "libretro-startup-lane.py"
DEFAULT_FRAMES = 600
MAX_FRAMES = 3600
RUN_TIMEOUT_SECONDS = 120
FRAME_HZ = 59.7275
FRAME_NS = 1_000_000_000 / FRAME_HZ
LINE72_MODES = ("deferred", "immediate_112", "immediate_113", "immediate_143")
IMMEDIATE_MODES = LINE72_MODES[1:]
LOG_SCHEMA = "gabbaboy-compat-deck-log-v1"
DECISION_RULE = "in-scope iff line72_deferred == 3 and every line72_immediate == 1"
POST_FIX_DECISION_RULE = (
    "post-fix in-scope iff line72_deferred == 2 and every line72_immediate == 1")

sys.path.insert(0, str(HERE))
import authored_carts  # noqa: E402  (the lane's fixture generators)


class Refused(Exception):
    pass


def _is_relative_to(path, root):
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _count(value, label):
    if isinstance(value, bool) or not isinstance(value, int):
        raise Refused("%s must be an integer count" % label)
    if value < 0:
        raise Refused("%s must not be negative" % label)
    return value


def decision(deferred, immediates):
    """Return `in-scope` only for deferred 3 with immediates 1,1,1; `out-of-scope` otherwise.

    Pure: no I/O, no globals. A missing or malformed field raises `Refused` rather than guessing.
    """
    if deferred is None:
        raise Refused("missing deferred")
    if immediates is None:
        raise Refused("missing immediates")
    if not isinstance(immediates, (list, tuple)) or len(immediates) != 3:
        raise Refused("immediates must be three counts")
    deferred = _count(deferred, "deferred")
    immediates = [_count(value, "immediates") for value in immediates]
    if deferred <= 2:
        return "out-of-scope"
    if deferred == 3 and all(value == 1 for value in immediates):
        return "in-scope"
    return "out-of-scope"


def decision_detail(deferred, immediates):
    """Return the decision and a human-readable reason that names the deciding numbers."""
    result = decision(deferred, immediates)
    if result == "in-scope":
        return result, "deferred 3 and immediates 1,1,1"
    if deferred <= 2:
        return result, "deferred %d is at most 2" % deferred
    return result, "inconclusive: deferred %d, immediates %s" % (
        deferred, ",".join(str(value) for value in immediates))


def post_fix_decision(deferred, immediates):
    """Return `in-scope` only for post-fix deferred 2 with immediates 1,1,1.

    The Phase 37 pre-fix rule accepted deferred 3; after the frame-boundary fix the authored control
    reads 2. This rule is deliberately separate from `decision` so the historical rule stays
    reproducible and a pre-fix log cannot satisfy the post-fix check. A missing or malformed field
    raises `Refused` rather than guessing.
    """
    if deferred is None:
        raise Refused("missing deferred")
    if immediates is None:
        raise Refused("missing immediates")
    if not isinstance(immediates, (list, tuple)) or len(immediates) != 3:
        raise Refused("immediates must be three counts")
    deferred = _count(deferred, "deferred")
    immediates = [_count(value, "immediates") for value in immediates]
    if deferred == 2 and all(value == 1 for value in immediates):
        return "in-scope"
    return "out-of-scope"


def post_fix_decision_detail(deferred, immediates):
    """Return the post-fix decision and a reason that names the deciding numbers."""
    result = post_fix_decision(deferred, immediates)
    if result == "in-scope":
        return result, "post-fix deferred 2 and immediates 1,1,1"
    if deferred == 3:
        return result, "deferred 3 is the pre-fix measurement"
    if deferred <= 1:
        return result, "deferred %d is at most 1" % deferred
    return result, "inconclusive: deferred %d, immediates %s" % (
        deferred, ",".join(str(value) for value in immediates))


def parse_log_counts(text):
    """Read the line-72 counts from a sanitized `key: value` log; raise `Refused` if absent."""
    fields = {}
    for line in str(text).splitlines():
        key, separator, value = line.partition(":")
        if not separator:
            continue
        key = key.strip()
        if key.startswith("line72_"):
            fields[key] = value.strip()

    def count(name):
        raw = fields.get(name)
        if raw is None:
            raise Refused("missing %s" % name)
        if raw == "blocked":
            raise Refused("%s is blocked" % name)
        try:
            return int(raw)
        except ValueError:
            raise Refused("%s is not an integer count" % name)

    deferred = count("line72_deferred")
    immediates = [count("line72_" + mode) for mode in IMMEDIATE_MODES]
    return deferred, immediates


def check_text(text, post_fix):
    """Return `(decision, reason)` for a sanitized log under the selected rule."""
    deferred, immediates = parse_log_counts(text)
    if post_fix:
        return post_fix_decision_detail(deferred, immediates)
    return decision_detail(deferred, immediates)


def within_budget(ratio, precision=2):
    """Round a wall ratio to the stated precision; exactly 1.0 counts as within budget."""
    if ratio is None:
        raise Refused("missing ratio")
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)):
        raise Refused("ratio must be a number")
    if ratio < 0:
        raise Refused("ratio must not be negative")
    return round(float(ratio), precision) <= 1.0


def load_sweep():
    """Load the sibling `compat_sweep.py` module for its privacy guard."""
    path = pathlib.Path(__file__).with_name("compat_sweep.py")
    spec = importlib.util.spec_from_file_location("compat_sweep", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def guard_log_path(log, repo):
    """Resolve the log path and return `(resolved, provenance)`.

    A tracked path inside a checkout is refused by `compat_sweep.require_private_output`. A path
    outside the checkout is allowed as `outside-repo`. A checkout with no `.git` (a Deck copy
    outside a Git checkout) is also allowed as `outside-repo`, matching the plan's contract.
    """
    repo = pathlib.Path(repo).resolve()
    resolved = pathlib.Path(log).resolve()
    if not (repo / ".git").exists() and _is_relative_to(resolved, repo):
        return resolved, "outside-repo"
    sweep = load_sweep()
    try:
        sweep.require_private_output(resolved, repo)
    except sweep.PrivacyError as error:
        # Convert the sibling module's exception into this script's named refusal so main() prints
        # `compat-deck refused: ...` instead of a traceback that echoes the resolved path.
        raise Refused(str(error))
    return resolved, ("ignored" if _is_relative_to(resolved, repo) else "outside-repo")


def redact(text, replacements=()):
    """Replace known private prefixes and any home-directory prefix with a stable token."""
    text = str(text)
    for value, token in replacements:
        if value:
            text = text.replace(str(value), token)
    home = str(pathlib.Path.home())
    if home:
        text = text.replace(home, "<home>")
    text = re.sub(r"/home/[^/\s:'\"]+", "<home>", text)
    text = re.sub(r"/Users/[^/\s:'\"]+", "<home>", text)
    text = re.sub(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s:'\"]+", "<home>", text)
    return text


def run_lane(core, work, tag, rom, steps, frames, timeout=RUN_TIMEOUT_SECONDS):
    """Measure one cart in a child process; return the lane's `result.json` record."""
    rom_path = work / (tag + ".gb")
    rom_path.write_bytes(rom)
    script = work / (tag + ".json")
    script.write_text(json.dumps(steps))
    out = work / tag
    command = [sys.executable, "-I", str(LANE), "--core", str(core), "--rom", str(rom_path),
               "--script", str(script), "--out", str(out), "--frames", str(frames),
               "--counts-only"]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                              check=False)
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    result = out / "result.json"
    if done.returncode != 0 or not result.exists():
        return {"status": "crash", "error": (done.stderr or done.stdout).strip()[-400:]}
    return json.loads(result.read_text())


def latency_count(record):
    if record.get("status") != "pass":
        return None, "%s run %s" % (record.get("status", "failed"),
                                    record.get("error", "") or "no record")
    value = (record.get("latency") or {}).get("a")
    if not isinstance(value, int):
        return None, "latency was not recorded"
    return value, None


def measure(core, cart, frames, work, replacements):
    """Run the line-72 carts and the four axes; return a sanitized field mapping."""
    fields = {"blocked": [], "axes": {}}
    deferred_rom = pathlib.Path(cart).read_bytes() if cart else authored_carts.line72_cart("deferred")
    line72 = {"deferred": deferred_rom}
    for mode in IMMEDIATE_MODES:
        line72[mode] = authored_carts.line72_cart(mode)

    steps = [{"run": 20}, {"latency": {"button": "a", "frames": 40, "name": "a"}}]
    for mode in LINE72_MODES:
        record = run_lane(core, work, mode, line72[mode], steps, frames)
        value, error = latency_count(record)
        if value is None:
            fields["blocked"].append("line72_%s (%s)" % (mode, redact(error, replacements)))
            fields["line72_" + mode] = None
        else:
            fields["line72_" + mode] = value

    tone_steps = [{"pacing": {"frames": frames}},
                  {"latency": {"button": "a", "frames": 40, "name": "a"}},
                  {"input_to_audio": {"button": "a", "frames": 40}}]
    tone = run_lane(core, work, "tone", authored_carts.tone_cart(), tone_steps, frames)
    if tone.get("status") != "pass":
        fields["blocked"].append("axes (%s)" % redact(tone.get("error") or tone.get("status"),
                                                      replacements))
        fields["axes"] = {}
    else:
        latency, error = latency_count(tone)
        if latency is None:
            fields["blocked"].append("axis_input_to_frame (%s)" % redact(error, replacements))
        pacing = tone.get("pacing") or {}
        mean_ns = (pacing.get("wall_ns") or {}).get("mean_ns")
        ratio = round(mean_ns / FRAME_NS, 2) if isinstance(mean_ns, (int, float)) else None
        audio = (tone.get("input_to_audio") or {}).get("first_changed")
        fields["axes"] = {
            "input_to_frame": latency,
            "input_to_audio": audio,
            "pacing_mean_ms": round(mean_ns / 1_000_000, 3) if isinstance(mean_ns, (int, float)) else None,
            "pacing_ratio": ratio,
            "pacing_within_budget": within_budget(ratio) if ratio is not None else None,
        }
        if ratio is None:
            fields["blocked"].append("axis_pacing (no wall interval recorded)")
        if audio is None:
            fields["blocked"].append("axis_input_to_audio (no changed batch recorded)")

    timer = run_lane(core, work, "timer", authored_carts.timer_cart(),
                     [{"timer": {"frames": frames}}], frames)
    if timer.get("status") != "pass":
        fields["blocked"].append("axis_timer (%s)" % redact(timer.get("error") or timer.get("status"),
                                                            replacements))
    else:
        spec = timer.get("timer") or {}
        counter = spec.get("counter")
        timer_frames = spec.get("frames")
        ratio = round(counter / timer_frames, 2) if isinstance(counter, int) and timer_frames else None
        fields["axes"].update({
            "timer_counter": counter,
            "timer_frames": timer_frames,
            "timer_ratio": ratio,
            "timer_within_budget": within_budget(ratio) if ratio is not None else None,
        })
        if ratio is None:
            fields["blocked"].append("axis_timer (no SRAM counter recorded)")
    return fields


def render_log(core, frames, cart_supplied, fields, provenance, post_fix=False):
    """Build the sanitized `key: value` log text. No absolute path, title or ROM digest."""
    core_path = pathlib.Path(core)
    digest = hashlib.sha256(core_path.read_bytes()).hexdigest()
    immediates = [fields.get("line72_" + mode) for mode in IMMEDIATE_MODES]
    rule_text = POST_FIX_DECISION_RULE if post_fix else DECISION_RULE
    if any(value is None for value in immediates) or fields.get("line72_deferred") is None:
        value, reason = "out-of-scope", "inconclusive; missing line-72 counts: %s" % (
            "; ".join(fields["blocked"]) or "unrecorded")
    elif post_fix:
        value, reason = post_fix_decision_detail(fields["line72_deferred"], immediates)
    else:
        value, reason = decision_detail(fields["line72_deferred"], immediates)

    axes = fields["axes"]
    lines = [
        LOG_SCHEMA,
        "platform: %s %s %s" % (platform.system(), platform.release(), platform.machine()),
        "core_basename: %s" % core_path.name,
        "core_sha256: %s" % digest,
        "frames: %d" % frames,
        "cart: %s" % ("owner-supplied --cart" if cart_supplied else "authored line-72 (generated)"),
        "line72_deferred: %s" % _show(fields.get("line72_deferred")),
    ]
    for mode in IMMEDIATE_MODES:
        lines.append("line72_%s: %s" % (mode, _show(fields.get("line72_" + mode))))
    for name in ("pacing_mean_ms", "pacing_ratio", "pacing_within_budget", "input_to_frame",
                 "input_to_audio", "timer_counter", "timer_frames", "timer_ratio",
                 "timer_within_budget"):
        lines.append("axis_%s: %s" % (name, _show(axes.get(name))))
    for blocked in fields["blocked"]:
        lines.append("blocked: %s" % blocked)
    lines.extend([
        "decision_rule: %s" % rule_text,
        "decision: %s" % value,
        "decision_reason: %s" % reason,
        "log_provenance: %s" % provenance,
    ])
    return "\n".join(lines) + "\n", value


def _show(value):
    if value is None:
        return "blocked"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def measurement(core, cart, frames, log, post_fix=False):
    resolved, provenance = guard_log_path(log, REPO)
    with tempfile.TemporaryDirectory() as temporary:
        work = pathlib.Path(temporary)
        replacements = [(str(work), "<temp>"), (str(pathlib.Path(core).resolve()), "<core>"),
                        (str(pathlib.Path(core).resolve().parent), "<core-dir>"),
                        (str(REPO), "<repo>")]
        fields = measure(core, cart, frames, work, replacements)
        text, value = render_log(core, frames, bool(cart), fields, provenance, post_fix)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(redact(text, replacements), encoding="utf-8")
    shown = redact(str(resolved), [(str(REPO), "<repo>")])
    print("compat-deck measurement log=%s decision=%s" % (shown, value))
    return 0 if not fields["blocked"] else 1


def check_log(path, post_fix=False):
    """Re-judge a sanitized log under the selected rule; return 0 only for `in-scope`."""
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8")
    except OSError as error:
        print("compat-deck tool-error: %s" % error, file=sys.stderr)
        return 2
    value, reason = check_text(text, post_fix)
    rule = "post-fix" if post_fix else "pre-fix"
    print("compat-deck check rule=%s decision=%s reason=%s" % (rule, value, reason))
    return 0 if value == "in-scope" else 1


def self_test():
    controls = 0

    def expect(condition, message):
        nonlocal controls
        if not condition:
            print("compat-deck self-test FAIL: %s" % message, file=sys.stderr)
            raise AssertionError(message)
        controls += 1

    def refuses(call, message):
        nonlocal controls
        try:
            call()
        except Refused:
            controls += 1
            return
        print("compat-deck self-test FAIL: %s was accepted" % message, file=sys.stderr)
        raise AssertionError(message)

    expect(decision(2, [1, 1, 1]) == "out-of-scope", "deferred 2 must be out of scope")
    expect(decision(3, [1, 1, 1]) == "in-scope", "deferred 3 with 1,1,1 must be in scope")
    expect(decision(3, [1, 2, 1]) == "out-of-scope", "immediate 2 must be out of scope")
    expect(decision(3, [2, 1, 1]) == "out-of-scope", "immediate 2 first must be out of scope")
    expect(decision(3, [1, 1, 2]) == "out-of-scope", "immediate 2 last must be out of scope")
    expect(decision(4, [1, 1, 1]) == "out-of-scope", "deferred 4 must be out of scope")
    refuses(lambda: decision(None, [1, 1, 1]), "missing deferred")
    refuses(lambda: decision(3, None), "missing immediates")
    refuses(lambda: decision(3, [1, 1]), "two immediates")
    refuses(lambda: decision(True, [1, 1, 1]), "a boolean deferred")
    refuses(lambda: decision(3, [1, "1", 1]), "a string immediate")
    expect(decision_detail(3, [1, 1, 1])[0] == "in-scope", "detail agrees with the decision")
    expect("inconclusive" in decision_detail(4, [1, 1, 1])[1], "deferred 4 names inconclusive")
    expect(within_budget(1.0) is True, "a ratio exactly 1.0 is within budget")
    expect(within_budget(1.01) is False, "1.01 is over budget at precision 2")
    expect(within_budget(1.004) is True, "1.004 rounds to 1.00 and is within budget")
    expect(within_budget(0.998) is True, "0.998 rounds to 1.00 and is within budget")
    refuses(lambda: within_budget(None), "missing ratio")
    refuses(lambda: within_budget("1.0"), "a string ratio")

    # Post-fix rule: deferred 2 with immediates 1,1,1 is in scope; the pre-fix deferred 3 is not.
    expect(post_fix_decision(2, [1, 1, 1]) == "in-scope",
           "post-fix deferred 2 with 1,1,1 must be in scope")
    expect(post_fix_decision(3, [1, 1, 1]) == "out-of-scope",
           "post-fix must refuse the pre-fix deferred 3")
    expect(post_fix_decision(2, [1, 1, 0]) == "out-of-scope",
           "post-fix must refuse an immediate other than 1")
    expect(post_fix_decision(1, [1, 1, 1]) == "out-of-scope",
           "post-fix must refuse deferred 1")
    refuses(lambda: post_fix_decision(2, [1, None, 1]), "post-fix with a missing immediate")
    refuses(lambda: post_fix_decision(-1, [1, 1, 1]), "post-fix with a negative count")
    expect(post_fix_decision_detail(2, [1, 1, 1])[0] == "in-scope",
           "post-fix detail agrees with the decision")

    post_fix_log = "\n".join([
        LOG_SCHEMA,
        "line72_deferred: 2",
        "line72_immediate_112: 1",
        "line72_immediate_113: 1",
        "line72_immediate_143: 1",
        "decision: in-scope",
    ]) + "\n"
    pre_fix_log = post_fix_log.replace("line72_deferred: 2", "line72_deferred: 3")
    expect(check_text(post_fix_log, True)[0] == "in-scope",
           "the post-fix check accepts a 2/1,1,1 log")
    expect(check_text(pre_fix_log, True)[0] == "out-of-scope",
           "the post-fix check refuses a pre-fix 3/1,1,1 log")
    expect(check_text(post_fix_log, False)[0] == "out-of-scope",
           "the default pre-fix check keeps the historical rule")
    refuses(lambda: check_text(LOG_SCHEMA + "\n", True), "a log with no line-72 counts")

    with tempfile.TemporaryDirectory() as temporary:
        outside = pathlib.Path(temporary) / "deck-log.txt"
        resolved, provenance = guard_log_path(outside, REPO)
        expect(resolved == outside.resolve() and provenance == "outside-repo",
               "an outside-repo log path is allowed")

        # Build a throwaway Git checkout so the tracked-path control holds in an extracted source
        # archive too, where REPO itself has no .git.
        git_repo = pathlib.Path(temporary) / "git-repo"
        git_repo.mkdir()
        (git_repo / ".gitignore").write_text("private/\n")
        (git_repo / "tracked.txt").write_text("tracked\n")
        subprocess.run(["git", "-C", str(git_repo), "init", "-q"], check=True,
                       capture_output=True)
        refuses(lambda: guard_log_path(git_repo / "tracked.txt", git_repo),
                "a tracked log path is refused by the privacy guard")
        _, provenance = guard_log_path(git_repo / "private" / "deck-log.txt", git_repo)
        expect(provenance == "ignored",
               "an ignored log path inside a checkout is allowed as ignored")

        fake = pathlib.Path(temporary) / "deck-copy"
        fake.mkdir()
        _, provenance = guard_log_path(fake / "deck-log.txt", fake)
        expect(provenance == "outside-repo", "a checkout without .git is allowed as outside-repo")

    text = redact("loaded /home/deck/cores/x.so and /Users/someone/y.so at C:\\Users\\someone\\z",
                  [])
    expect("/home/" not in text and "/Users/" not in text and "C:\\Users\\" not in text,
           "home-directory prefixes are redacted")
    expect("<home>" in text, "redaction leaves a stable token")
    expect("abc123" in redact("digest abc123", []), "redaction keeps a plain digest intact")

    print("compat-deck self-test pass controls=%d" % controls)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--core", help="path to the installed gabbaboy_libretro.so")
    parser.add_argument("--cart", help="optional cart to use for the deferred measurement")
    parser.add_argument("--frames", type=int, default=DEFAULT_FRAMES,
                        help="fixed frame budget (default %d, at most %d)" % (DEFAULT_FRAMES, MAX_FRAMES))
    parser.add_argument("--log", help="log path; inside the checkout it must be git-ignored")
    parser.add_argument("--check", metavar="LOG",
                        help="re-judge a sanitized log under the selected rule")
    parser.add_argument("--post-fix", action="store_true",
                        help="use the post-fix rule (deferred 2) for the measurement or --check")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            return self_test()
        if args.check:
            return check_log(args.check, args.post_fix)
        if not args.core or not args.log:
            parser.error("--core and --log are required for a measurement")
        if args.frames < 1 or args.frames > MAX_FRAMES:
            parser.error("--frames must be between 1 and %d" % MAX_FRAMES)
        core = pathlib.Path(args.core)
        if not core.is_file():
            raise Refused("core path is not a file")
        if args.cart and not pathlib.Path(args.cart).is_file():
            raise Refused("cart path is not a file")
        return measurement(core, args.cart, args.frames, args.log, args.post_fix)
    except Refused as error:
        print("compat-deck refused: %s" % error, file=sys.stderr)
        return 1
    except (OSError, subprocess.SubprocessError) as error:
        print("compat-deck tool-error: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
