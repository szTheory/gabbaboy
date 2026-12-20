#!/usr/bin/env python3
"""Rerun one cart named by its salted id and print a sanitized first-fault report (COMP-04).

The compatibility histogram names a group of carts; this helper turns one salted id from that
group into the first-fault detail needed to plan a fix. It is a thin read-only rerun over the
private registry and the existing per-cart driver: it never builds a census probe, adds a module
target or counts per region.

The rerun is bounded exactly like the sweep (one child process, a hard per-cart timeout and the
600-frame window) and the output is sanitized: the salted id, the nine-rung bitmap, the highest
rung, the first fault (rung, reason class, frame), the per-cart numbers the ladder already
carries (audio peak/changes/coverage, input response, latency, wall ratio, distinct values and
distinct digests) and, when present, the stop name and the lockup opcode and PC. A cart filename,
title, corpus path or unsalted digest never leaves this process.

Usage:
  compat_diagnose.py --id <salted> --core CORE [--out OUT] [--json]
  compat_diagnose.py --self-test
"""
import argparse, importlib.util, json, os, pathlib, subprocess, sys, tempfile

DIAGNOSE_SCHEMA = "gabbaboy-compat-diagnose-v1"


class Refused(Exception):
    """A named, sanitized refusal. The message is the token printed after `compat-diagnose-invalid:`."""


def _load_sibling(name, filename):
    spec = importlib.util.spec_from_file_location(
        name, pathlib.Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sanitized_record(cart_id, result):
    """Keep only public fields: the salted id, the bitmap, the rungs, the first-fault detail and
    the per-cart numbers the ladder already carries. A missing number stays None, never a
    fabricated zero."""
    fault = result.get("first_fault") or {}
    metrics = result.get("metrics") or {}
    stop = metrics.get("stop_reason")
    lockup = metrics.get("lockup")
    record = {
        "schema": DIAGNOSE_SCHEMA,
        "id": cart_id,
        "rungs_bitmap": result["rungs_bitmap"],
        "highest_rung": result["highest_rung"],
        "first_fault": {
            "rung": fault.get("rung"),
            "reason": fault.get("reason"),
            "frame": fault.get("frame"),
        },
        "stop_reason": stop if isinstance(stop, str) and stop else None,
        "lockup": ({"opcode": str(lockup["opcode"]).upper(), "pc": str(lockup["pc"]).upper()}
                   if isinstance(lockup, dict) and lockup.get("opcode") and lockup.get("pc")
                   else None),
        "audio": {
            "peak_l": metrics.get("audio_peak_l"),
            "peak_r": metrics.get("audio_peak_r"),
            "changes": metrics.get("audio_changes"),
            "coverage": metrics.get("audio_coverage"),
        },
        "input_response": metrics.get("input_response"),
        "latency_frames": metrics.get("latency_frames"),
        "wall_ratio": metrics.get("wall_ratio"),
        "distinct_values": metrics.get("distinct_values"),
        "distinct_digests": metrics.get("distinct_digests"),
    }
    if result.get("timeout"):
        record["status"] = "timeout"
    return record


def _part(value):
    """Render one metric value; a None renders as the word none, never a fabricated zero."""
    return "none" if value is None else value


def _input_text(value):
    """Render the input-response map deterministically; a None renders as none."""
    if value is None:
        return "none"
    if isinstance(value, dict):
        return ",".join("%s:%s" % (key, _part(item)) for key, item in sorted(value.items()))
    return str(value)


def render(record):
    """Render the sanitized record as one machine-readable line beginning with the pass token."""
    fault = record["first_fault"]
    frame = fault.get("frame")
    rung = fault.get("rung")
    lockup = record.get("lockup")
    lockup_text = "%s@%s" % (lockup["opcode"], lockup["pc"]) if lockup else "none"
    audio = record.get("audio") or {}
    parts = [
        "compat-diagnose pass",
        "id=%s" % record["id"],
        "bitmap=%d" % record["rungs_bitmap"],
        "highest=%d" % record["highest_rung"],
        "fault=%s" % fault["reason"],
        "rung=%s" % ("none" if rung is None else rung),
        "frame=%s" % ("none" if frame is None else frame),
        "stop=%s" % (record.get("stop_reason") or "none"),
        "lockup=%s" % lockup_text,
        "peak_l=%s" % _part(audio.get("peak_l")),
        "peak_r=%s" % _part(audio.get("peak_r")),
        "changes=%s" % _part(audio.get("changes")),
        "coverage=%s" % _part(audio.get("coverage")),
        "input=%s" % _input_text(record.get("input_response")),
        "latency=%s" % _part(record.get("latency_frames")),
        "wall=%s" % _part(record.get("wall_ratio")),
        "distinct=%s" % _part(record.get("distinct_values")),
        "digests=%s" % _part(record.get("distinct_digests")),
    ]
    if record.get("status") == "timeout":
        parts.append("status=timeout")
    return " ".join(parts)


def diagnose(config, cart_id, core, out=None, repo=None, frames=600, sustained_frames=10751,
             timeout=300, runner=None, sweep=None):
    """Resolve one salted id in the private registry, rerun it bounded, and return a sanitized record.

    Refuses an unknown id, a missing registry, a private-input escape and a tracked output path with
    a named token. A timeout is recorded as `status: timeout`, never a lost result.
    """
    sweep = sweep or _load_sibling("compat_sweep", "compat_sweep.py")
    ladder = _load_sibling("compat_ladder", "compat_ladder.py")

    registry = sweep.load_registry(config["state_dir"])
    if registry is None:
        raise Refused("missing-corpus")
    cart = next((entry for entry in registry.get("carts", [])
                 if entry.get("id") == cart_id), None)
    if cart is None or not cart.get("file"):
        raise Refused("unknown-id")

    if out is not None:
        try:
            out = sweep.require_private_output(out, repo)
        except sweep.PrivacyError:
            raise Refused("tracked-output")

    try:
        resolved = sweep.require_private_input(config["corpus_dir"] / cart["file"],
                                              config["corpus_dir"])
    except sweep.PrivacyError:
        raise Refused("private-input")

    if runner is None:
        runner = _load_sibling("libretro_startup_lane",
                               "libretro-startup-lane.py").run_child
    with tempfile.TemporaryDirectory() as work:
        measurement = runner(core, resolved, work, frames, timeout, sustained_frames)
    measurement = sweep._normalize_measurement(measurement)
    result = ladder.check_result(ladder.classify(measurement))
    record = sanitized_record(cart_id, result)

    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        temporary = out.with_name(out.name + ".tmp")
        try:
            temporary.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n",
                                 encoding="utf-8")
            os.replace(temporary, out)
        finally:
            if temporary.exists():
                temporary.unlink()
    return record


def self_test():
    controls = 0

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    def refuses(call, token, label):
        nonlocal controls
        try:
            call()
        except Refused as error:
            if str(error) != token:
                raise AssertionError("%s raised %r, expected %r" % (label, str(error), token))
            controls += 1
        else:
            raise AssertionError("%s was accepted" % label)

    sweep = _load_sibling("compat_sweep", "compat_sweep.py")
    with tempfile.TemporaryDirectory() as temporary:
        root = pathlib.Path(temporary)
        repo = root / "repo"
        repo.mkdir()
        (repo / ".gitignore").write_text("private/\n")
        (repo / "tracked.json").write_text("tracked\n")
        subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=test@example.com",
                        "-c", "user.name=Test", "commit", "-qm", "init"], check=True,
                       capture_output=True)

        corpus = root / "corpus"
        corpus.mkdir()
        rom = bytearray(0x150)
        rom[0x147] = 0x00
        rom_bytes = bytes(rom)
        (corpus / "private-cart.gb").write_bytes(rom_bytes)
        salt = bytes(range(32))
        salt_id = sweep.salt_id_of(salt)
        cart_id = sweep.salted_id(salt, rom_bytes)
        state = root / "state"
        sweep.write_registry(state, {
            "schema": sweep.REGISTRY_SCHEMA,
            "created_utc": "2026-12-19T00:00:00Z",
            "salt_id": salt_id,
            "carts": [{"id": cart_id, "file": "private-cart.gb", "size_bytes": len(rom_bytes),
                       "mapper_type": 0, "rom_size_code": 0, "ram_size_code": 0, "cgb_flag": 0}],
        })
        config = {"corpus_dir": corpus, "salt": salt, "salt_id": salt_id, "state_dir": state}
        core = root / "core"
        core.write_bytes(b"core")

        def refusal_runner(core_path, rom_path, work, frames, timeout, sustained_frames):
            return {"status": "fail", "load_ok": False, "refusal_cause": "invalid-rom"}

        # A known id prints the bitmap and first fault, and nothing private.
        record = diagnose(config, cart_id, core, repo=repo, runner=refusal_runner, sweep=sweep)
        require(record["id"] == cart_id, "the salted id was not echoed")
        require(record["rungs_bitmap"] == 1 and record["highest_rung"] == 0,
                "the refusal bitmap is wrong")
        require(record["first_fault"]["reason"] == "refusal:invalid-rom",
                "the first fault was not the refusal")
        rendered = render(record) + json.dumps(record, sort_keys=True)
        require("private-cart.gb" not in rendered and str(corpus) not in rendered
                and "rom_sha256" not in rendered and '"path"' not in rendered,
                "the record leaked a private field")

        # A known measurement carries every per-cart number into the record and the rendered line.
        def metrics_runner(core_path, rom_path, work, frames, timeout, sustained_frames):
            return {
                "status": "pass", "load_ok": True, "mode": "dmg", "frames_run": 600,
                "distinct_values": 7, "distinct_digests": 3,
                "samples": [{"frame": 15, "digest": "a"}, {"frame": 30, "digest": "b"},
                            {"frame": 45, "digest": "c"}],
                "audio": {"peak_l": 3000, "peak_r": 0, "changes": 120, "coverage": 0.25},
                "input_response": {"a": 4}, "latency_frames": 4, "wall_ratio": 0.98,
                "stop_reason": None, "lockup": None,
            }

        metrics = diagnose(config, cart_id, core, repo=repo, runner=metrics_runner, sweep=sweep)
        require(metrics["audio"]["peak_l"] == 3000, "peak_l was not carried")
        require(metrics["audio"]["peak_r"] == 0, "peak_r was not carried")
        require(metrics["audio"]["changes"] == 120, "changes was not carried")
        require(metrics["audio"]["coverage"] == 0.25, "coverage was not carried")
        require(metrics["input_response"] == {"a": 4}, "input_response was not carried")
        require(metrics["latency_frames"] == 4, "latency_frames was not carried")
        require(metrics["wall_ratio"] == 0.98, "wall_ratio was not carried")
        require(metrics["distinct_values"] == 7, "distinct_values was not carried")
        require(metrics["distinct_digests"] == 3, "distinct_digests was not carried")
        line = render(metrics)
        for part in ("peak_l=3000", "peak_r=0", "changes=120", "coverage=0.25",
                     "input=a:4", "latency=4", "wall=0.98", "distinct=7", "digests=3"):
            require(part in line, "the rendered line lacks %s: %s" % (part, line))
        rendered = line + json.dumps(metrics, sort_keys=True)
        require("private-cart.gb" not in rendered and str(corpus) not in rendered
                and "rom_sha256" not in rendered and '"path"' not in rendered,
                "the metrics record leaked a private field")

        # An unknown id, a missing registry and a tracked output path are named refusals.
        refuses(lambda: diagnose(config, "0" * 16, core, repo=repo, runner=refusal_runner,
                                 sweep=sweep), "unknown-id", "an unknown id")
        refuses(lambda: diagnose(dict(config, state_dir=root / "empty-state"), cart_id, core,
                                 repo=repo, runner=refusal_runner, sweep=sweep),
                "missing-corpus", "a missing registry")
        refuses(lambda: diagnose(config, cart_id, core, out=repo / "tracked.json", repo=repo,
                                 runner=refusal_runner, sweep=sweep),
                "tracked-output", "a tracked output path")

        # A timeout is recorded and printed, never lost.
        timeout_record = diagnose(config, cart_id, core, repo=repo,
                                  runner=lambda *arguments: {"status": "timeout"}, sweep=sweep)
        require(timeout_record.get("status") == "timeout", "a timeout was not recorded")
        require(timeout_record["highest_rung"] == -1 and timeout_record["rungs_bitmap"] == 0,
                "a timeout set a rung")
        require("timeout" in render(timeout_record), "the timeout was not printed")

        # An ignored output path is accepted and written.
        ignored = repo / "private" / "diagnose.json"
        diagnose(config, cart_id, core, out=ignored, repo=repo, runner=refusal_runner, sweep=sweep)
        require(ignored.exists(), "an ignored output path was not written")
    print("compat-diagnose self-test pass controls=%d" % controls)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--id", dest="cart_id", metavar="SALTED", help="the salted cart id to rerun")
    parser.add_argument("--core", help="the libretro core to measure")
    parser.add_argument("--out", type=pathlib.Path, help="a private path for the JSON record")
    parser.add_argument("--json", action="store_true", help="print the record as JSON")
    parser.add_argument("--repo", type=pathlib.Path,
                        default=pathlib.Path(__file__).resolve().parents[2])
    parser.add_argument("--frames", type=int, default=600)
    parser.add_argument("--sustained-frames", type=int, default=10751)
    parser.add_argument("--timeout", type=float, default=300)
    args = parser.parse_args(argv)

    try:
        if args.self_test:
            return self_test()
        if not args.cart_id or not args.core:
            parser.error("--id and --core are required (or use --self-test)")
        sweep = _load_sibling("compat_sweep", "compat_sweep.py")
        try:
            config = sweep.load_config(args.repo)
        except sweep.ConfigError:
            raise Refused("missing-corpus")
        record = diagnose(config, args.cart_id, args.core, out=args.out, repo=args.repo,
                          frames=args.frames, sustained_frames=args.sustained_frames,
                          timeout=args.timeout, sweep=sweep)
        print(json.dumps(record, sort_keys=True) if args.json else render(record))
        return 0
    except Refused as error:
        print("compat-diagnose-invalid: %s" % error, file=sys.stderr)
        return 1
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print("compat-diagnose tool-error: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
