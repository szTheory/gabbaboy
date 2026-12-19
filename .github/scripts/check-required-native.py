#!/usr/bin/env python3
"""Judge the `required-native` aggregator verdict from the classification and every job result (D-21).

The ci.yml aggregator passes this script the classifier output (KIND) and each needed job's result through
environment variables. The rules fail toward the full matrix:

  kind=planning  `changes` and `planning-checks` succeeded and every heavy job is exactly `skipped`.
  anything else  (kind=full, empty, unknown) is treated as full: `changes` succeeded, every Linux job succeeded
                 and `planning-checks` was skipped.

`linux-docs-controls` must succeed unless the classifier said exactly `false` (DOCS_CONTROLS_NEEDED), in which case
it must be `skipped`; a planning-only change never runs it.

A pull request never runs macOS or Windows, so their jobs must be `skipped` there. `--platform` judges the run that
does execute them (every one `success`), and `--preview` judges the package smoke aggregate for either run kind.

Prints one verdict line and exits 1 on rejection. `--self-test` drives the rules through the CLI.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

# environment variable -> job it carries the result of
HEAVY = {
    "NATIVE_LINUX": "native-linux",
    "LINUX_SANITIZERS": "linux-sanitizers",
    "LINUX_SANITIZER_TESTS": "linux-sanitizers-tests",
    "LINUX_SANITIZER_ACCEPTANCE": "linux-sanitizers-acceptance",
    "CMAKE_FLOOR": "cmake-floor-3-25-3",
    "PERF_GATE": "perf-gate",
}
# macOS and Windows jobs. A pull-request run must show them skipped: it is never proof for those platforms.
PLATFORM = {
    "NATIVE_MACOS": "native-macos",
    "NATIVE_WINDOWS": "native-windows",
    "PLAYER_RESULT": "macos-player-package",
    "PLAYER_SMOKE": "player-package-smoke-macos",
}


def judge(env: dict[str, str]) -> tuple[bool, str]:
    kind = env.get("KIND", "")
    changes = env.get("CHANGES", "")
    planning_checks = env.get("PLANNING_CHECKS", "")
    if changes != "success":
        return False, f"REJECT changes job result is '{changes}', not success"
    for var, job in PLATFORM.items():
        result = env.get(var, "")
        if result != "skipped":
            return False, f"REJECT platform job {job} result is '{result}' on a pull request, not skipped"
    if kind == "planning":
        if planning_checks != "success":
            return False, f"REJECT kind=planning but planning-checks result is '{planning_checks}', not success"
        for var, job in HEAVY.items():
            result = env.get(var, "")
            if result != "skipped":
                return False, f"REJECT kind=planning but heavy job {job} result is '{result}', not skipped"
        if env.get("DOCS_CONTROLS", "") != "skipped":
            return False, f"REJECT kind=planning but linux-docs-controls result is '{env.get('DOCS_CONTROLS', '')}', not skipped"
        return True, "required-native pass kind=planning platforms=not-run"
    # Full is the default for any other value, so a classifier that printed something unexpected can only add work.
    shown = kind or "<empty>"
    if planning_checks != "skipped":
        return False, f"REJECT kind={shown} (full) but planning-checks result is '{planning_checks}', not skipped"
    for var, job in HEAVY.items():
        result = env.get(var, "")
        if result != "success":
            return False, f"REJECT kind={shown} (full) but required job {job} result is '{result}', not success"
    needed, docs = env.get("DOCS_CONTROLS_NEEDED", ""), env.get("DOCS_CONTROLS", "")
    want = "skipped" if needed == "false" else "success"
    if docs != want:
        return False, (f"REJECT DOCS_CONTROLS_NEEDED='{needed or '<empty>'}' but linux-docs-controls result is '{docs}', "
                       f"not {want}")
    return True, "required-native pass kind=full platforms=not-run"


def judge_platform(env: dict[str, str]) -> tuple[bool, str]:
    for var, job in {"CHANGES": "changes", **PLATFORM}.items():
        result = env.get(var, "")
        if result != "success":
            return False, f"REJECT platform job {job} result is '{result}', not success"
    return True, "platform-result pass"


def judge_preview(env: dict[str, str]) -> tuple[bool, str]:
    platform_only = env.get("PLATFORM_ONLY", "") == "true"
    want = {"LINUX_X64": "skipped" if platform_only else "success",
            "MACOS_ARM64": "success" if platform_only else "skipped"}
    for var, expected in want.items():
        result = env.get(var, "")
        if result != expected:
            return False, f"REJECT package smoke {var} result is '{result}', not {expected}"
    return True, "preview-package-smoke pass " + ("platform=macos-arm64" if platform_only else "platform=linux-x64")


def self_test() -> int:
    skipped = {var: "skipped" for var in PLATFORM}
    full = {"KIND": "full", "CHANGES": "success", "PLANNING_CHECKS": "skipped", **skipped,
            "DOCS_CONTROLS_NEEDED": "true", "DOCS_CONTROLS": "success",
            **{var: "success" for var in HEAVY}}
    planning = {"KIND": "planning", "CHANGES": "success", "PLANNING_CHECKS": "success", **skipped,
                "DOCS_CONTROLS_NEEDED": "true", "DOCS_CONTROLS": "skipped",
                **{var: "skipped" for var in HEAVY}}
    platform = {"CHANGES": "success", **{var: "success" for var in PLATFORM}}
    preview_pr = {"PLATFORM_ONLY": "", "LINUX_X64": "success", "MACOS_ARM64": "skipped"}
    preview_platform = {"PLATFORM_ONLY": "true", "LINUX_X64": "skipped", "MACOS_ARM64": "success"}

    def variant(base: dict[str, str], **changes: str) -> dict[str, str]:
        return {**base, **changes}

    cases = [
        ("", "full, every Linux job succeeded", full, True),
        ("", "full, one heavy job skipped", variant(full, PERF_GATE="skipped"), False),
        ("", "full, one heavy job failed", variant(full, NATIVE_LINUX="failure"), False),
        ("", "full, one heavy job cancelled", variant(full, LINUX_SANITIZERS="cancelled"), False),
        ("", "full, the ASan inventory shard is skipped", variant(full, LINUX_SANITIZER_TESTS="skipped"), False),
        ("", "full, the ASan acceptance shard is failed", variant(full, LINUX_SANITIZER_ACCEPTANCE="failure"), False),
        ("", "full, a platform job ran on a pull request", variant(full, NATIVE_WINDOWS="success"), False),
        ("", "full, planning-checks ran", variant(full, PLANNING_CHECKS="success"), False),
        ("", "full, changes failed", variant(full, CHANGES="failure"), False),
        ("", "full, changes skipped", variant(full, CHANGES="skipped"), False),
        ("", "planning, every heavy job skipped", planning, True),
        ("", "planning, one heavy job succeeded", variant(planning, NATIVE_LINUX="success"), False),
        ("", "planning, player package ran", variant(planning, PLAYER_RESULT="success"), False),
        ("", "planning, planning-checks failed", variant(planning, PLANNING_CHECKS="failure"), False),
        ("", "planning, planning-checks skipped", variant(planning, PLANNING_CHECKS="skipped"), False),
        ("", "planning, changes failed", variant(planning, CHANGES="failure"), False),
        ("", "unknown kind with a full-success run is full", variant(full, KIND="surprise"), True),
        ("", "empty kind with a full-success run is full", variant(full, KIND=""), True),
        ("", "unknown kind with skipped heavy jobs is rejected", variant(planning, KIND="surprise"), False),
        ("", "unknown kind with planning-checks success is rejected", variant(full, KIND="Planning", PLANNING_CHECKS="success"), False),
        ("", "a missing result is not success", {k: v for k, v in full.items() if k != "CMAKE_FLOOR"}, False),
        ("", "docs controls needed but skipped", variant(full, DOCS_CONTROLS="skipped"), False),
        ("", "docs controls needed but failed", variant(full, DOCS_CONTROLS="failure"), False),
        ("", "docs controls needed but cancelled", variant(full, DOCS_CONTROLS="cancelled"), False),
        ("", "docs controls unknown need and skipped", variant(full, DOCS_CONTROLS_NEEDED="", DOCS_CONTROLS="skipped"), False),
        ("", "docs controls unknown need and succeeded", variant(full, DOCS_CONTROLS_NEEDED=""), True),
        ("", "docs controls not needed and skipped", variant(full, DOCS_CONTROLS_NEEDED="false", DOCS_CONTROLS="skipped"), True),
        ("", "docs controls not needed but failed", variant(full, DOCS_CONTROLS_NEEDED="false", DOCS_CONTROLS="failure"), False),
        ("", "planning, docs controls ran", variant(planning, DOCS_CONTROLS="success"), False),
        ("--platform", "every platform job succeeded", platform, True),
        ("--platform", "a skipped Mac job is not proof", variant(platform, NATIVE_MACOS="skipped"), False),
        ("--platform", "a cancelled Windows job is not proof", variant(platform, NATIVE_WINDOWS="cancelled"), False),
        ("--platform", "a failed player package is not proof", variant(platform, PLAYER_RESULT="failure"), False),
        ("--platform", "a skipped player verification is not proof", variant(platform, PLAYER_SMOKE="skipped"), False),
        ("--platform", "an absent result is not proof", {k: v for k, v in platform.items() if k != "PLAYER_SMOKE"}, False),
        ("--platform", "every platform job skipped is not proof", variant(platform, **skipped), False),
        ("--preview", "pull request smokes Linux only", preview_pr, True),
        ("--preview", "pull request with a skipped Linux smoke", variant(preview_pr, LINUX_X64="skipped"), False),
        ("--preview", "platform run with a successful Mac smoke", preview_platform, True),
        ("--preview", "platform run with a skipped Mac smoke", variant(preview_platform, MACOS_ARM64="skipped"), False),
        ("--preview", "platform run with a cancelled Mac smoke", variant(preview_platform, MACOS_ARM64="cancelled"), False),
    ]
    controls = 0
    for mode, label, env, want_pass in cases:
        # Through the CLI with a scrubbed environment, so the exit status and verdict line are what the workflow sees.
        child_env = {key: value for key, value in os.environ.items() if key in ("PATH", "SYSTEMROOT")}
        child_env.update(env)
        result = subprocess.run([sys.executable, "-I", os.path.abspath(__file__), *([mode] if mode else [])],
                                capture_output=True, text=True, check=False, env=child_env, timeout=30)
        output = (result.stdout + result.stderr).strip()
        passed = result.returncode == 0 and " pass" in output.splitlines()[0]
        rejected = result.returncode == 1 and output.startswith("REJECT")
        if want_pass != passed or want_pass == rejected:
            raise SystemExit(f"required-native self-test: {label}: exit={result.returncode} output={output!r}")
        controls += 1
    print(f"required-native self-test pass controls={controls}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--self-test", action="store_true")
    mode.add_argument("--platform", action="store_true", help="judge the macOS and Windows jobs of a platform run")
    mode.add_argument("--preview", action="store_true", help="judge the package smoke jobs")
    args = parser.parse_args()
    if sys.flags.optimize:
        print("check-required-native: refusing to run under python -O", file=sys.stderr)
        return 2
    if args.self_test:
        return self_test()
    chosen = judge_platform if args.platform else judge_preview if args.preview else judge
    ok, line = chosen(dict(os.environ))
    print(line, file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
