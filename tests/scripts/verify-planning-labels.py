#!/usr/bin/env python3
"""Planning-label lint over the real ctest json-v1 inventory (Phase 16 plan 04, D-22).

The planning-only CI lane configures without building and runs `ctest -L planning`. That is only sound when

* every test that reads `.planning/` or `AGENTS.md` carries the `planning` label (else a planning change would
  skip a test that depends on it), and
* no `planning`-labelled test needs a built artifact (else the unbuilt lane fails with "Could not find executable").
  A narrowly classified CTest-inventory reader may name its configured build directory because `ctest --show-only`
  reads the configured test list without requiring compiled artifacts.

`--build-dir DIR` runs `ctest --test-dir DIR --show-only=json-v1`. A test is a planning reader when any command
argument names `.planning` or ends with `AGENTS.md`, or when a repository file the command references (a script,
one level deep; documented limitation: a script that merely calls another script is not followed) mentions
`.planning` or `AGENTS.md`. A labelled test is a build user when any argument (also inside `-DNAME=a;b` options)
names a path under the build directory.

Prints `planning-labels pass tests=N planning=M` once. `--self-test` drives fixture inventories through the same
rules and prints `planning-labels self-test pass controls=N` once.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if not __debug__ or sys.flags.optimize:
    raise SystemExit("verify-planning-labels must not run with python -O")

ROOT = Path(__file__).resolve().parents[2]
_SIMULATE_WINDOWS_PATH_CASES = False
# A path below .planning/ or the AGENTS.md file; a bare ".planning" word (an exclusion list, "needs.planning-checks")
# is not a read.
PLANNING_TEXT = re.compile(r"\.planning/|AGENTS\.md")
SCRIPT_SUFFIXES = {".py", ".sh", ".cmake", ".cjs", ".js", ".txt"}
MAX_SCRIPT_BYTES = 4 * 1024 * 1024


class Reject(Exception):
    pass


def _tokens(command: list[str]) -> list[str]:
    """Arguments plus the pieces of `-DNAME=a;b;c` style options, so a wrapped script path is still seen."""
    pieces: list[str] = []
    for argument in command:
        pieces.append(argument)
        for part in re.split(r"[;=]", argument):
            if part and part != argument:
                pieces.append(part)
    return pieces


def _norm(path: str) -> str:
    normalized = path.replace("\\", "/")
    # Windows paths are case-insensitive on the hosted runner. Normalize them
    # with the host path rules before comparing the fixed build-tree exception.
    if os.name == "nt":
        normalized = os.path.normcase(normalized).replace("\\", "/")
    elif _SIMULATE_WINDOWS_PATH_CASES:
        normalized = normalized.casefold()
    return normalized


def _same_file(left: str, right: str) -> bool:
    try:
        return os.path.samefile(left, right)
    except (OSError, RuntimeError):
        return False


def _windows_case_variant(path: str) -> str | None:
    """Change one directory letter after a Windows drive/root prefix."""
    index = next((index for index, char in enumerate(path) if index > 2 and char.isalpha()), None)
    if index is None:
        return None
    return path[:index] + path[index].swapcase() + path[index + 1:]


def _under(path: str, directory: str) -> bool:
    path, directory = _norm(path), _norm(directory).rstrip("/")
    return path == directory or path.startswith(directory + "/")


def _reads_planning_text(path: Path) -> bool:
    try:
        if path.suffix not in SCRIPT_SUFFIXES or not path.is_file() or path.stat().st_size > MAX_SCRIPT_BYTES:
            return False
        return bool(PLANNING_TEXT.search(path.read_text(encoding="utf-8", errors="replace")))
    except OSError:
        return False


def is_planning_reader(command: list[str], source: str, build: str) -> bool:
    for token in _tokens(command):
        text = _norm(token)
        if "/.planning/" in text or text.endswith("/.planning") or text == ".planning" or text.endswith("AGENTS.md"):
            return True
        if text.startswith("/") or re.match(r"^[A-Za-z]:/", text):
            if _under(text, source) and not _under(text, build) and _reads_planning_text(Path(token)):
                return True
    return False


PPU_PHASE27_SCRATCH_MODES = {
    "ppu_window_restart_controls": "--self-test-window-restart-mutants",
    "ppu_window_object_controls": "--self-test-window-object-mutants",
    "ppu_object_progress_controls": "--self-test-object-progress-mutants",
    "ppu_output_160_controls": "--self-test-output-160-mutants",
}
PPU_PHASE27_BUILT_SCOPES = {
    "ppu_shared_boundary_controls": "shared-boundary",
    "ppu_stall_cadence_controls": "cadence",
}
PPU_CHECKER_TESTS = {
    "ppu_protocol_admission_controls", "ppu_protocol_packaging_controls",
    "ppu_protocol_offline_controls", "ppu_protocol_offline_build_controls",
    "ppu_protocol_boundary_controls",
    "ppu_fixed_inventory", "ppu_protocol_runner_controls", "ppu_protocol_outcome_controls",
    "ppu_protocol_parser_controls", "ppu_protocol_report_controls",
    "ppu_protocol_evidence_controls", "ppu_protocol_baseline_evidence_controls",
    "ppu_owned_pixel_controls", "ppu_owned_boundary_controls",
    "ppu_fetch_controls", "ppu_fetch_mutant_controls", "ppu_fetch_evidence_controls",
    *PPU_PHASE27_SCRATCH_MODES, *PPU_PHASE27_BUILT_SCOPES,
}


def is_ppu_fixture_planning_reader(name: str, command: list[str], source: str, build: str,
                                   source_revision: str) -> bool | None:
    """Classify only complete, known PPU checker invocations; malformed cases stay conservative."""
    if name not in PPU_CHECKER_TESTS:
        return None
    if len(command) < 3 or command[1] != "-I":
        return True
    expected_script = _norm(str(Path(source) / "tests/scripts/verify-ppu-fixtures.py"))
    if _norm(command[2]) != expected_script or not _same_file(command[0], sys.executable):
        return True
    tail = command[3:]
    source_path = _norm(source)
    build_path = _norm(build)
    static_modes: dict[str, tuple[list[str], bool]] = {
        "ppu_protocol_admission_controls": (["--self-test-admission"], False),
        "ppu_protocol_offline_controls": (["--self-test-offline"], True),
        "ppu_protocol_offline_build_controls": (["--self-test-offline-build"], False),
        "ppu_protocol_boundary_controls": (["--self-test-boundaries"], True),
        "ppu_fixed_inventory": (["--check-inventory", "--candidate-root", source_path], False),
        "ppu_protocol_parser_controls": (["--self-test-protocol", "--protocol-scope", "parser"], False),
        "ppu_protocol_report_controls": (["--self-test-protocol", "--protocol-scope", "report"], False),
        "ppu_protocol_evidence_controls": (["--self-test-evidence", "--candidate-root", source_path], True),
        "ppu_protocol_baseline_evidence_controls": (["--self-test-baseline-evidence"], True),
        "ppu_fetch_evidence_controls": (["--self-test-fetch-evidence"], True),
    }
    if name in static_modes:
        expected, reads_planning = static_modes[name]
        normalized_tail = [_norm(value) if value.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:[/\\]", value)
                           else value for value in tail]
        return reads_planning if normalized_tail == expected else True

    def is_build_target(value: str, target: str) -> bool:
        normalized = _norm(value)
        basename = normalized.rsplit("/", 1)[-1]
        return _under(normalized, build_path) and basename in {target, target + ".exe"}

    if name == "ppu_protocol_packaging_controls":
        if (len(tail) == 3 and tail[:2] == ["--self-test-packaging", "--build-dir"] and
                _norm(tail[2]) == build_path):
            return False
        return True
    if name == "ppu_fetch_mutant_controls":
        if (len(tail) == 5 and tail[:2] == ["--self-test-fetch-mutants", "--rev"] and
                re.fullmatch(r"[0-9a-f]{40}", tail[2]) and tail[3] == "--repo" and
                _norm(tail[4]) == source_path):
            return False
        return True
    if name in PPU_PHASE27_SCRATCH_MODES:
        valid = (len(tail) == 5 and tail[:2] == [PPU_PHASE27_SCRATCH_MODES[name], "--rev"] and
                 re.fullmatch(r"[0-9a-f]{40}", tail[2]) and tail[2] == source_revision and
                 tail[3] == "--repo" and _norm(tail[4]) == source_path)
        return not valid
    if name in PPU_PHASE27_BUILT_SCOPES:
        target = _norm(str(Path(build) / "tests" / "test_ppu"))
        valid = (len(tail) == 5 and
                 tail[:4] == ["--self-test-owned-controls", "--owned-scope", PPU_PHASE27_BUILT_SCOPES[name],
                              "--ppu-runner"] and _norm(tail[4]) in {target, target + ".exe"})
        return not valid
    target_modes = {
        "ppu_fetch_controls": ("--self-test-fetch-controls", "--ppu-runner", "test_ppu"),
        "ppu_protocol_runner_controls": ("--self-test-runner-tracer", "--runner", "test_ppu_corpus"),
        "ppu_protocol_outcome_controls": ("--self-test-outcomes", "--runner", "test_ppu_corpus"),
        "ppu_owned_pixel_controls": ("--self-test-owned-controls", "--ppu-runner", "test_ppu"),
        "ppu_owned_boundary_controls": ("--self-test-owned-controls", "--ppu-runner", "test_ppu"),
    }
    if name in target_modes:
        mode, runner_flag, target = target_modes[name]
        if mode == "--self-test-owned-controls":
            scope = "pixel" if name == "ppu_owned_pixel_controls" else "boundary"
            expected_prefix = [mode, "--owned-scope", scope, runner_flag]
        else:
            expected_prefix = [mode, runner_flag]
        if (len(tail) == len(expected_prefix) + 1 and tail[:-1] == expected_prefix and
                is_build_target(tail[-1], target)):
            return False
        return True
    return True


def uses_build_tree(command: list[str], build: str) -> bool:
    return any(_under(token, build) for token in _tokens(command))


def is_published_phase21_runner(name: str, command: list[str], source: str, source_revision: str) -> bool:
    expected_script = _norm(str(Path(source) / "tests/scripts/verify-cgb-game-evidence.py"))
    return (name == "phase21_game_evidence" and len(command) == 16 and
            _same_file(command[0], sys.executable) and command[1] == "-I" and
            _norm(command[2]) == expected_script and command[3:5] == ["--check", "--runner"] and
            command[6] == "--current-build-qualification" and command[8] == "--repo-root" and
            _norm(command[9]) == _norm(source) and command[10:13] ==
            ["--source-revision", source_revision, "--planning-revision"] and
            re.fullmatch(r"[0-9a-f]{40}", command[13]) is not None and command[14] == "--write-evidence")


def is_phase22_inventory_reader(name: str, command: list[str], labels: list[str],
                                source: str, build: str) -> bool:
    """Allow the Phase 22 contract to inspect CTest's configured inventory, not compiled artifacts."""
    if name != "phase22_evidence_contract" or "planning" not in labels or "ctest-inventory-only" not in labels:
        return False
    expected_script = _norm(str(Path(source) / "tests/scripts/verify-diagnostic-evidence.py"))
    normalized = [_norm(token) for token in command]
    if normalized.count(expected_script) != 1:
        return False
    script_index = normalized.index(expected_script)
    if script_index != 2 or command[1] != "-I":
        return False
    interpreter = _norm(command[0])
    if not (interpreter.startswith("/") or re.match(r"^[A-Za-z]:/", interpreter)):
        return False
    try:
        if Path(command[0]).resolve(strict=True) != Path(sys.executable).resolve(strict=True):
            return False
    except (OSError, RuntimeError):
        return False
    expected_tail = ["--check", "--repo-root", _norm(source), "--source-revision"]
    tail = normalized[script_index + 1:]
    if len(tail) != 7 or tail[:4] != expected_tail or tail[5] != "--build-dir":
        return False
    source_revision = tail[4]
    build_value = tail[6]
    if not re.fullmatch(r"[0-9a-f]{40}", source_revision):
        return False
    if _norm(build_value) != _norm(build):
        return False
    build_tokens = [_norm(token) for token in _tokens(command) if _under(token, build)]
    return build_tokens == [_norm(build_value)]


def is_release_notes_v04_output_only(name: str, command: list[str], labels: list[str],
                                    source: str, build: str, cmake_executable: str,
                                    source_revision: str) -> bool:
    """Allow the v0.4 planning check to write its one fixed output under build/."""
    if name != "release_notes_v04" or "planning" not in labels or "v02" not in labels:
        return False
    if len(command) != 6:
        return False
    if not _same_file(command[0], cmake_executable):
        return False
    expected_regex = "-DGBB_EXPECT_REGEX=release-notes-preface pass version=0.4.0 candidates=2 diagnostics=513/7/0/0 ledger=docs/support/v0.4.0.md rev=[0-9a-f]+"
    if command[2] != "-DGBB_EXPECT_CODE=0" or command[3] != expected_regex:
        return False
    expected_exit = _norm(str(Path(source) / "tests/expect_exit.cmake"))
    if command[4] != "-P" or _norm(command[5]) != expected_exit or not command[1].startswith("-DGBB_CMD="):
        return False
    wrapped = command[1][len("-DGBB_CMD="):].split(";")
    expected_script = _norm(str(Path(source) / "tests/scripts/verify-support-ledger.py"))
    expected_output = _norm(str(Path(build) / "release-notes-v0.4.0-preface.md"))
    if len(wrapped) != 12 or wrapped[1] != "-I" or _norm(wrapped[2]) != expected_script:
        return False
    if not _same_file(wrapped[0], sys.executable):
        return False
    if wrapped[3:7] != ["--render-release-notes-preface", "--claims-version", "0.4.0", "--rev"]:
        return False
    if wrapped[7] != source_revision or wrapped[8] != "--repo" \
            or _norm(wrapped[9]) != _norm(source) or wrapped[10] != "--output" \
            or _norm(wrapped[11]) != expected_output:
        return False
    build_tokens = [_norm(token) for token in _tokens(command) if _under(token, build)]
    return build_tokens == [expected_output]


def judge(tests: list[dict], source: str, build: str, cmake_executable: str,
          source_revision: str) -> tuple[int, int]:
    planning = 0
    for test in tests:
        name = test.get("name", "?")
        command = [str(item) for item in test.get("command", [])]
        labels: list[str] = []
        for prop in test.get("properties", []):
            if prop.get("name") == "LABELS":
                value = prop.get("value")
                labels = [str(v) for v in value] if isinstance(value, list) else [str(value)]
        labelled = "planning" in labels
        if labelled:
            planning += 1
            if name in PPU_PHASE27_SCRATCH_MODES:
                raise Reject(f"REJECT planning-test-wrong-lane: {name} compiles a private test runner outside the planning lane")
            if uses_build_tree(command, build) \
                    and not is_phase22_inventory_reader(name, command, labels, source, build) \
                    and not is_release_notes_v04_output_only(name, command, labels, source, build,
                                                              cmake_executable, source_revision):
                raise Reject(f"REJECT planning-test-needs-build: {name} is labelled planning but its command references the build directory")
        else:
            detected = is_ppu_fixture_planning_reader(name, command, source, build, source_revision)
            if detected is True or (detected is None and is_planning_reader(command, source, build) and
                                    not is_published_phase21_runner(name, command, source, source_revision)):
                raise Reject(f"REJECT unlabelled-planning-reader: {name} reads .planning/ or AGENTS.md but lacks the planning label")
    return len(tests), planning


def load(build_dir: Path) -> list[dict]:
    result = subprocess.run(["ctest", "--test-dir", str(build_dir), "--show-only=json-v1"], capture_output=True, text=True,
                            check=False, timeout=300)
    if result.returncode != 0:
        raise Reject(f"REJECT inventory-unreadable: ctest exited {result.returncode}: {result.stderr.strip()[:200]}")
    try:
        tests = json.loads(result.stdout)["tests"]
    except (ValueError, KeyError, TypeError) as exc:
        raise Reject(f"REJECT inventory-unreadable: json-v1 did not parse: {exc}") from exc
    if not tests:
        raise Reject("REJECT vacuous: ctest json-v1 listed no tests")
    return tests


def configured_cmake(build_dir: Path) -> str:
    """Return the CMake executable recorded by the build that generated the CTest inventory."""
    cache = build_dir / "CMakeCache.txt"
    try:
        contents = cache.read_text(encoding="utf-8")
    except OSError as exc:
        raise Reject(f"REJECT inventory-unreadable: cannot read configured CMake identity: {exc}") from exc
    match = re.search(r"(?m)^CMAKE_COMMAND:INTERNAL=(.+)$", contents)
    if match is None:
        raise Reject("REJECT inventory-unreadable: configured CMake identity is missing")
    try:
        return str(Path(match.group(1)).resolve(strict=True))
    except (OSError, RuntimeError) as exc:
        raise Reject(f"REJECT inventory-unreadable: configured CMake executable is unavailable: {exc}") from exc


def configured_source_revision(tests: list[dict], source: str, cmake_executable: str) -> str:
    """Read the configure-time source revision from the immutable review contract's CTest command."""
    contracts = [test for test in tests if test.get("name") == "phase23_review_evidence_contract"]
    if len(contracts) != 1:
        raise Reject("REJECT inventory-unreadable: unique review-evidence contract is missing")
    command = [str(item) for item in contracts[0].get("command", [])]
    if len(command) != 6:
        raise Reject("REJECT inventory-unreadable: review-evidence contract command shape changed")
    if not _same_file(command[0], cmake_executable):
        raise Reject("REJECT inventory-unreadable: review-evidence contract uses another CMake executable")
    if not command[1].startswith("-DGBB_CMD=") or command[2] != "-DGBB_EXPECT_CODE=0" \
            or command[4] != "-P" or _norm(command[5]) != _norm(str(Path(source) / "tests/expect_exit.cmake")):
        raise Reject("REJECT inventory-unreadable: review-evidence contract wrapper changed")
    wrapped = command[1][len("-DGBB_CMD="):].split(";")
    expected_script = _norm(str(Path(source) / "tests/scripts/verify-review-evidence.py"))
    try:
        interpreter_matches = _same_file(wrapped[0], sys.executable)
    except (IndexError, OSError, RuntimeError):
        interpreter_matches = False
    if len(wrapped) != 8 or not interpreter_matches or wrapped[1] != "-I" \
            or _norm(wrapped[2]) != expected_script or wrapped[3:5] != ["--check", "--rev"] \
            or wrapped[6] != "--repo" or _norm(wrapped[7]) != _norm(source) \
            or not re.fullmatch(r"[0-9a-f]{40}", wrapped[5]):
        raise Reject("REJECT inventory-unreadable: review-evidence source revision is invalid")
    return wrapped[5]


def self_test() -> int:
    controls = 0
    with tempfile.TemporaryDirectory(prefix="gbb-planning-labels.") as directory:
        source = Path(directory).resolve() / "src"
        build = source / "build"
        (source / "tests").mkdir(parents=True)
        build.mkdir()
        reader = source / "tests" / "reads-planning.py"
        reader.write_text("open('.planning/STATE.md')\n", encoding="utf-8")
        agents = source / "tests" / "reads-agents.sh"
        agents.write_text("cat AGENTS.md\n", encoding="utf-8")
        clean = source / "tests" / "clean.py"
        clean.write_text("print('ok')\n", encoding="utf-8")
        evidence = source / "tests/scripts" / "verify-diagnostic-evidence.py"
        evidence.parent.mkdir(parents=True, exist_ok=True)
        evidence.write_text("open('.planning/STATE.md')\n", encoding="utf-8")
        ppu_script = source / "tests/scripts/verify-ppu-fixtures.py"
        ppu_script.write_text("open('.planning/STATE.md')\n", encoding="utf-8")
        ledger = source / "tests/scripts" / "verify-support-ledger.py"
        ledger.write_text("open('.planning/STATE.md')\n", encoding="utf-8")
        expect_exit = source / "tests" / "expect_exit.cmake"
        expect_exit.write_text("message(STATUS 'ok')\n", encoding="utf-8")

        def test(name: str, command: list[str], labels: list[str] | None = None) -> dict:
            props = [{"name": "LABELS", "value": labels}] if labels else []
            return {"name": name, "command": command, "properties": props}

        py = sys.executable
        fake_python = source / "python-stub"
        fake_python.write_text("#!/bin/sh\nprintf 'diagnostic evidence pass\\n'\n", encoding="utf-8")
        fake_python.chmod(0o755)
        windows_command = [
            py, "-I", str(evidence).replace("/", "\\"), "--check", "--repo-root",
            str(source).replace("/", "\\"), "--source-revision", "a" * 40,
            "--build-dir", str(build).replace("/", "\\"),
        ]
        mixed_separator_command = [
            py, "-I", str(evidence).replace("/", "\\"), "--check", "--repo-root",
            str(source), "--source-revision", "a" * 40,
            "--build-dir", str(build).replace("/", "\\"),
        ]
        release_notes_regex = "-DGBB_EXPECT_REGEX=release-notes-preface pass version=0.4.0 candidates=2 diagnostics=513/7/0/0 ledger=docs/support/v0.4.0.md rev=[0-9a-f]+"

        cmake_executable = shutil.which("cmake")
        if not cmake_executable:
            raise SystemExit("planning-labels self-test: configured CMake executable is unavailable")

        def release_notes_command(output: Path, revision: str = "a" * 40) -> list[str]:
            wrapped = [py, "-I", str(ledger), "--render-release-notes-preface", "--claims-version", "0.4.0",
                       "--rev", revision, "--repo", str(source), "--output", str(output)]
            return [cmake_executable, "-DGBB_CMD=" + ";".join(wrapped),
                    "-DGBB_EXPECT_CODE=0", release_notes_regex,
                    "-P", str(expect_exit)]

        release_notes_writer = release_notes_command(build / "release-notes-v0.4.0-preface.md")
        release_notes_wrong_output = release_notes_command(build / "unexpected.md")
        release_notes_wrong_repo = list(release_notes_writer)
        wrong_repo_command = release_notes_wrong_repo[1][len("-DGBB_CMD="):].split(";")
        wrong_repo_command[9] = str(source / "unexpected-repo")
        release_notes_wrong_repo[1] = "-DGBB_CMD=" + ";".join(wrong_repo_command)
        release_notes_stale_revision = release_notes_command(build / "release-notes-v0.4.0-preface.md", "b" * 40)
        release_notes_extra_artifact = list(release_notes_writer)
        release_notes_extra_artifact[1] += f";{build}/gabbaboy-runner"
        fake_cmake_dir = source / "untrusted-cmake"
        fake_cmake_dir.mkdir()
        fake_cmake = fake_cmake_dir / "cmake"
        fake_cmake.write_text("#!/bin/sh\nprintf 'release-notes-preface pass\\n'\n", encoding="utf-8")
        fake_cmake.chmod(0o755)
        release_notes_fake_cmake = list(release_notes_writer)
        release_notes_fake_cmake[0] = str(fake_cmake)
        wrong_windows_build = str(build / "unexpected").replace("/", "\\")
        ppu_command = lambda *arguments: [py, "-I", str(ppu_script), *arguments]
        ppu_runner = str(build / "test_ppu_corpus")
        ppu_built_command = ppu_command("--self-test-runner-tracer", "--runner", ppu_runner)
        ppu_evidence_command = ppu_command("--self-test-evidence", "--candidate-root", str(source))
        ppu_fetch_evidence_command = ppu_command("--self-test-fetch-evidence")
        ppu_fetch_mutants_command = ppu_command(
            "--self-test-fetch-mutants", "--rev", "a" * 40, "--repo", str(source))
        cases = [
            ("unlabelled test reading .planning/ is rejected", [test("a", [py, str(reader)])], "unlabelled-planning-reader"),
            ("unlabelled test passing a .planning path is rejected", [test("a", [py, str(clean), f"{source}/.planning/STATE.md"])],
             "unlabelled-planning-reader"),
            ("unlabelled test reading AGENTS.md through a script is rejected", [test("a", ["bash", str(agents)])], "unlabelled-planning-reader"),
            ("reader hidden inside a -D option is rejected", [test("a", ["cmake", f"-DGBB_CMD={py};{reader}", "-P", "x.cmake"])],
             "unlabelled-planning-reader"),
            ("labelled test running a built binary is rejected", [test("a", [str(build / "tests" / "test_api")], ["planning"])],
             "planning-test-needs-build"),
            ("labelled test with a built binary inside a -D option is rejected",
             [test("a", ["cmake", f"-DGBB_CMD={build}/gabbaboy-runner;--x"], ["planning"])], "planning-test-needs-build"),
            ("labelled test reading planning from sources is accepted", [test("a", [py, str(reader)], ["planning"])], None),
            ("unlabelled test that reads nothing planning is accepted", [test("a", [py, str(clean)])], None),
            ("a sibling directory named like the build dir is not the build dir",
             [test("a", [py, f"{build}-other/x"], ["planning"])], None),
            ("the exact Phase 22 planning contract may read its configured CTest inventory",
             [test("phase22_evidence_contract",
                   [py, "-I", str(evidence), "--check", "--repo-root", str(source), "--source-revision", "a" * 40,
                    "--build-dir", str(build)], ["planning", "ctest-inventory-only"])], None),
            ("the exact Phase 22 planning contract accepts simulated Windows separators",
             [test("phase22_evidence_contract", windows_command, ["planning", "ctest-inventory-only"])], None),
            ("the exact Phase 22 planning contract accepts mixed path separators",
             [test("phase22_evidence_contract", mixed_separator_command, ["planning", "ctest-inventory-only"])], None),
            ("inventory-only classification rejects a configured build directory with a Windows-spelled substitution",
             [test("phase22_evidence_contract",
                   [*mixed_separator_command[:-1], wrong_windows_build], ["planning", "ctest-inventory-only"])],
             "planning-test-needs-build"),
            ("the inventory-only classification is required for build-tree access",
             [test("phase22_evidence_contract",
                   [py, "-I", str(evidence), "--check", "--repo-root", str(source), "--source-revision", "a" * 40,
                    "--build-dir", str(build)], ["planning"])], "planning-test-needs-build"),
            ("inventory-only cannot smuggle a built executable into the command",
             [test("phase22_evidence_contract",
                   [py, "-I", str(evidence), "--check", "--repo-root", str(source), "--source-revision", "a" * 40,
                    "--build-dir", str(build), str(build / "gabbaboy-runner")],
                   ["planning", "ctest-inventory-only"])], "planning-test-needs-build"),
            ("inventory-only classification cannot be reused by another test",
             [test("other_contract",
                   [py, "-I", str(evidence), "--check", "--repo-root", str(source), "--source-revision", "a" * 40,
                    "--build-dir", str(build)], ["planning", "ctest-inventory-only"])], "planning-test-needs-build"),
            ("inventory-only classification rejects extra output or approval flags",
             [test("phase22_evidence_contract",
                   [py, "-I", str(evidence), "--check", "--repo-root", str(source), "--source-revision", "a" * 40,
                    "--build-dir", str(build), "--write-evidence", "unexpected.json"],
                   ["planning", "ctest-inventory-only"])], "planning-test-needs-build"),
            ("inventory-only classification rejects a Python -c pass-output bypass",
             [test("phase22_evidence_contract",
                   [py, "-c", "print('diagnostic evidence pass')", str(evidence), "--check", "--repo-root",
                    str(source), "--source-revision", "a" * 40, "--build-dir", str(build)],
                   ["planning", "ctest-inventory-only"])], "planning-test-needs-build"),
            ("inventory-only classification rejects an absolute Python stub",
             [test("phase22_evidence_contract",
                   [str(fake_python), "-I", str(evidence), "--check", "--repo-root", str(source),
                    "--source-revision", "a" * 40, "--build-dir", str(build)],
                   ["planning", "ctest-inventory-only"])], "planning-test-needs-build"),
            ("the exact v0.4 notes renderer may write its fixed output under build",
             [test("release_notes_v04", release_notes_writer, ["v02", "planning"])], None),
            ("the release-notes output exception cannot be reused by another test",
             [test("other_release_notes", release_notes_writer, ["v02", "planning"])], "planning-test-needs-build"),
            ("the release-notes output exception rejects an unexpected output path",
             [test("release_notes_v04", release_notes_wrong_output, ["v02", "planning"])], "planning-test-needs-build"),
            ("the release-notes output exception rejects an unexpected repository path",
             [test("release_notes_v04", release_notes_wrong_repo, ["v02", "planning"])], "planning-test-needs-build"),
            ("the release-notes output exception rejects a valid but stale source revision",
             [test("release_notes_v04", release_notes_stale_revision, ["v02", "planning"])], "planning-test-needs-build"),
            ("the release-notes output exception cannot smuggle a built executable",
             [test("release_notes_v04", release_notes_extra_artifact, ["v02", "planning"])], "planning-test-needs-build"),
            ("the release-notes output exception rejects a fake outer CMake executable",
             [test("release_notes_v04", release_notes_fake_cmake, ["v02", "planning"])], "planning-test-needs-build"),
            ("the release-notes output renderer must remain in the planning lane",
             [test("release_notes_v04", release_notes_writer, ["v02"])], "unlabelled-planning-reader"),
            ("the exact PPU admission mode does not read planning evidence",
             [test("ppu_protocol_admission_controls", ppu_command("--self-test-admission"))], None),
            ("the exact PPU packaging mode stays outside the unbuilt lane",
             [test("ppu_protocol_packaging_controls",
                   ppu_command("--self-test-packaging", "--build-dir", str(build)))], None),
            ("the exact PPU runner mode may use its built runner outside the planning lane",
             [test("ppu_protocol_runner_controls", ppu_built_command)], None),
            ("the PPU offline control is labelled because it runs planning boundary controls",
             [test("ppu_protocol_offline_controls", ppu_command("--self-test-offline"),
                   ["ppu", "fixture-controls", "planning"])], None),
            ("the PPU offline runner build stays out of the unbuilt planning lane",
             [test("ppu_protocol_offline_build_controls", ppu_command("--self-test-offline-build"),
                   ["ppu", "fixture-controls"])], None),
            ("the PPU boundary control is labelled for its planning evidence reads",
             [test("ppu_protocol_boundary_controls", ppu_command("--self-test-boundaries"),
                   ["ppu", "fixture-controls", "planning"])], None),
            ("the PPU evidence control is labelled for its planning evidence reads",
             [test("ppu_protocol_evidence_controls", ppu_evidence_command,
                   ["ppu", "fixture-controls", "planning"])], None),
            ("the PPU baseline evidence control is labelled for its planning evidence reads",
             [test("ppu_protocol_baseline_evidence_controls",
                   ppu_command("--self-test-baseline-evidence"),
                   ["ppu", "fixture-controls", "planning"])], None),
            ("the Phase 26 evidence self-test is labelled for its immutable planning inputs",
             [test("ppu_fetch_evidence_controls", ppu_fetch_evidence_command,
                   ["ppu", "fixture-controls", "planning"])], None),
            ("the exact fetch-mutant revision control stays outside the planning lane",
             [test("ppu_fetch_mutant_controls", ppu_fetch_mutants_command)], None),
            ("fetch-mutant controls reject a malformed immutable revision",
             [test("ppu_fetch_mutant_controls",
                   ppu_command("--self-test-fetch-mutants", "--rev", "stale", "--repo", str(source)))],
             "unlabelled-planning-reader"),
            ("an unlabelled Phase 26 evidence self-test remains a planning reader",
             [test("ppu_fetch_evidence_controls", ppu_fetch_evidence_command)],
             "unlabelled-planning-reader"),
            ("an extra Phase 26 checker argument is conservatively classified",
             [test("ppu_fetch_evidence_controls",
                   ppu_command("--self-test-fetch-evidence", "--candidate-root", str(source)),
                   )], "unlabelled-planning-reader"),
            ("an unlabelled PPU boundary control is still a planning reader",
             [test("ppu_protocol_boundary_controls", ppu_command("--self-test-boundaries"))],
             "unlabelled-planning-reader"),
            ("the PPU offline runner build does not need the planning label",
             [test("ppu_protocol_offline_build_controls", ppu_command("--self-test-offline-build"))],
             None),
            ("an unlabelled PPU baseline evidence control is still a planning reader",
             [test("ppu_protocol_baseline_evidence_controls",
                   ppu_command("--self-test-baseline-evidence"))], "unlabelled-planning-reader"),
            ("an omitted PPU mode stays conservatively classified",
             [test("ppu_protocol_admission_controls", [py, "-I", str(ppu_script)])],
             "unlabelled-planning-reader"),
            ("an extra PPU argument stays conservatively classified",
             [test("ppu_protocol_admission_controls",
                   ppu_command("--self-test-admission", "--candidate-root", str(source)))],
             "unlabelled-planning-reader"),
            ("a wrong PPU mode stays conservatively classified",
             [test("ppu_protocol_admission_controls", ppu_command("--self-test-offline"))],
             "unlabelled-planning-reader"),
            ("combined PPU modes stay conservatively classified",
             [test("ppu_protocol_admission_controls",
                   ppu_command("--self-test-admission", "--self-test-evidence"))],
             "unlabelled-planning-reader"),
            ("a changed PPU script stays conservatively classified by its test name",
             [test("ppu_protocol_admission_controls", [py, "-I", str(clean), "--self-test-admission"])],
             "unlabelled-planning-reader"),
            ("a changed PPU interpreter stays conservatively classified by its test name",
             [test("ppu_protocol_admission_controls",
                   [str(fake_python), "-I", str(ppu_script), "--self-test-admission"])],
             "unlabelled-planning-reader"),
            ("a PPU planning mode cannot smuggle a built runner",
             [test("ppu_protocol_evidence_controls",
                   [*ppu_evidence_command, "--runner", ppu_runner], ["planning"])],
             "planning-test-needs-build"),
            ("a PPU build mode cannot be placed in the planning lane",
             [test("ppu_protocol_runner_controls", ppu_built_command, ["planning"])],
             "planning-test-needs-build"),
        ]
        for name, mode in PPU_PHASE27_SCRATCH_MODES.items():
            exact = ppu_command(mode, "--rev", "a" * 40, "--repo", str(source))
            cases.extend((
                ("exact Phase 27 scratch mode", [test(name, exact)], None),
                ("stale Phase 27 scratch revision",
                 [test(name, ppu_command(mode, "--rev", "b" * 40, "--repo", str(source)))],
                 "unlabelled-planning-reader"),
                ("alternate Phase 27 scratch repository",
                 [test(name, ppu_command(mode, "--rev", "a" * 40, "--repo", str(source / "elsewhere")))],
                 "unlabelled-planning-reader"),
                ("Phase 27 scratch mode labelled planning", [test(name, exact, ["planning"])],
                 "planning-test-wrong-lane"),
            ))
        for name, scope in PPU_PHASE27_BUILT_SCOPES.items():
            args = ("--self-test-owned-controls", "--owned-scope", scope, "--ppu-runner")
            exact = ppu_command(*args, str(build / "tests" / "test_ppu"))
            cases.extend((
                ("exact Phase 27 compiled mode", [test(name, exact)], None),
                ("Phase 27 compiled mode uses a different runner",
                 [test(name, ppu_command(*args, str(build / "elsewhere" / "test_ppu")))],
                 "unlabelled-planning-reader"),
                ("Phase 27 compiled mode labelled planning", [test(name, exact, ["planning"])],
                 "planning-test-needs-build"),
            ))
        review_command = [py, "-I", str(source / "tests/scripts/verify-review-evidence.py"),
                          "--check", "--rev", "a" * 40, "--repo", str(source)]
        review_cmake = [cmake_executable, "-DGBB_CMD=" + ";".join(review_command),
                        "-DGBB_EXPECT_CODE=0", "review-evidence pass", "-P", str(expect_exit)]
        if os.name == "nt":
            # CMake and Python may preserve different spellings of the same Windows
            # paths. Exercise the exact path arguments and executable identities.
            for label, argument in (
                ("the fixed renderer output accepts Windows path casing", "--output"),
                ("the fixed renderer repository accepts Windows path casing", "--repo"),
            ):
                variant = list(release_notes_writer)
                wrapped = variant[1][len("-DGBB_CMD="):].split(";")
                index = wrapped.index(argument) + 1
                changed = _windows_case_variant(wrapped[index])
                if changed is not None:
                    wrapped[index] = changed
                    variant[1] = "-DGBB_CMD=" + ";".join(wrapped)
                    cases.append((label, [test("release_notes_v04", variant, ["v02", "planning"])], None))

            for label, position, inner_index in (
                ("the fixed renderer interpreter accepts Windows path casing", 1, 0),
                ("the fixed renderer CMake accepts Windows path casing", 0, None),
            ):
                variant = list(release_notes_writer)
                if inner_index is None:
                    original = variant[position]
                    changed = _windows_case_variant(original)
                    if changed is None:
                        continue
                    variant[position] = changed
                else:
                    wrapped = variant[position][len("-DGBB_CMD="):].split(";")
                    changed = _windows_case_variant(wrapped[inner_index])
                    if changed is None:
                        continue
                    wrapped[inner_index] = changed
                    variant[position] = "-DGBB_CMD=" + ";".join(wrapped)
                cases.append((label, [test("release_notes_v04", variant, ["v02", "planning"])], None))

            review_variant = list(review_cmake)
            review_wrapped = review_variant[1][len("-DGBB_CMD="):].split(";")
            review_wrapped[7] = _windows_case_variant(review_wrapped[7]) or review_wrapped[7]
            review_variant[1] = "-DGBB_CMD=" + ";".join(review_wrapped)
            try:
                revision = configured_source_revision(
                    [test("phase23_review_evidence_contract", review_variant)], str(source), cmake_executable)
            except Reject as exc:
                raise SystemExit(f"planning-labels self-test: Windows-cased review repository: {exc}") from exc
            if revision != "a" * 40:
                raise SystemExit("planning-labels self-test: Windows-cased review repository changed revision")
            controls += 1
        else:
            # Simulate Windows' case-insensitive path comparison on local POSIX
            # hosts so the platform-specific path controls can run before CI.
            global _SIMULATE_WINDOWS_PATH_CASES
            _SIMULATE_WINDOWS_PATH_CASES = True
            try:
                for label, argument in (
                    ("simulated Windows renderer output casing", "--output"),
                    ("simulated Windows renderer repository casing", "--repo"),
                ):
                    variant = list(release_notes_writer)
                    wrapped = variant[1][len("-DGBB_CMD="):].split(";")
                    index = wrapped.index(argument) + 1
                    changed = _windows_case_variant(wrapped[index])
                    if changed is None:
                        continue
                    wrapped[index] = changed
                    variant[1] = "-DGBB_CMD=" + ";".join(wrapped)
                    try:
                        judge([test("release_notes_v04", variant, ["v02", "planning"])],
                              str(source), str(build), cmake_executable, "a" * 40)
                    except Reject as exc:
                        raise SystemExit(f"planning-labels self-test: {label}: unexpected {exc}") from exc
                    controls += 1
                review_variant = list(review_cmake)
                review_wrapped = review_variant[1][len("-DGBB_CMD="):].split(";")
                changed = _windows_case_variant(review_wrapped[7])
                if changed is not None:
                    review_wrapped[7] = changed
                    review_variant[1] = "-DGBB_CMD=" + ";".join(review_wrapped)
                    try:
                        revision = configured_source_revision(
                            [test("phase23_review_evidence_contract", review_variant)], str(source), cmake_executable)
                    except Reject as exc:
                        raise SystemExit(f"planning-labels self-test: simulated Windows review repository: {exc}") from exc
                    if revision != "a" * 40:
                        raise SystemExit("planning-labels self-test: simulated Windows review repository changed revision")
                    controls += 1
            finally:
                _SIMULATE_WINDOWS_PATH_CASES = False

        for label, tests, expected in cases:
            try:
                judge(tests, str(source), str(build), cmake_executable, "a" * 40)
            except Reject as exc:
                if expected is None or f"REJECT {expected}:" not in str(exc):
                    raise SystemExit(f"planning-labels self-test: {label}: unexpected {exc}")
            else:
                if expected is not None:
                    raise SystemExit(f"planning-labels self-test: {label}: accepted, wanted REJECT {expected}")
            controls += 1
        try:
            revision = configured_source_revision(
                [test("phase23_review_evidence_contract", review_cmake)], str(source), cmake_executable)
        except Reject as exc:
            raise SystemExit(f"planning-labels self-test: configured review source revision: {exc}") from exc
        if revision != "a" * 40:
            raise SystemExit("planning-labels self-test: configured review source revision changed")
        controls += 1
        wrong_review_repo = list(review_cmake)
        wrong_review_command = wrong_review_repo[1][len("-DGBB_CMD="):].split(";")
        wrong_review_command[7] = str(source / "unexpected-repo")
        wrong_review_repo[1] = "-DGBB_CMD=" + ";".join(wrong_review_command)
        try:
            configured_source_revision(
                [test("phase23_review_evidence_contract", wrong_review_repo)], str(source), cmake_executable)
        except Reject as exc:
            if "REJECT inventory-unreadable: review-evidence source revision is invalid" not in str(exc):
                raise SystemExit(f"planning-labels self-test: wrong review repository: unexpected {exc}") from exc
        else:
            raise SystemExit("planning-labels self-test: wrong review repository was accepted")
        controls += 1
        total, planning = judge([test("a", [py, str(reader)], ["planning"]), test("b", [py, str(clean)])],
                                str(source), str(build), cmake_executable, "a" * 40)
        if (total, planning) != (2, 1):
            raise SystemExit("planning-labels self-test: counts are wrong")
        controls += 1
    print(f"planning-labels self-test pass controls={controls}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--build-dir", type=Path)
    parser.add_argument("--source-revision", help="configure-time revision of the product source")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if args.build_dir is None:
        parser.error("--build-dir or --self-test is required")
    build = args.build_dir.resolve()
    try:
        tests = load(build)
        cmake_executable = configured_cmake(build)
        source_revision = args.source_revision or configured_source_revision(tests, str(ROOT), cmake_executable)
        if not re.fullmatch(r"[0-9a-f]{40}", source_revision):
            raise Reject("REJECT inventory-unreadable: configure-time source revision is invalid")
        total, planning = judge(tests, str(ROOT), str(build), cmake_executable, source_revision)
    except Reject as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"planning-labels pass tests={total} planning={planning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
