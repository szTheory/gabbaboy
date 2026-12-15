#!/usr/bin/env python3
"""Capture and validate a source-pinned CGB shared-boundary software trace."""

import argparse
import contextlib
import difflib
import hashlib
import io
import json
import ntpath
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile


ROOT = pathlib.Path(__file__).resolve().parents[2]
BASELINE_REVISION = "cd722b8e9b8fccdef1e4e196f0ceef12b020abbd"
PHASE27_SOURCE_REVISION = "2e74c7455af72b88eaa0729d2c0b461d5ad2e405"
PHASE28_CORE_SOURCE_REVISION = "e6882981e2be749efd8c6bbf78fa06e06f778c04"
BASELINE_PATH = "tests/data/cgb-ppu-baseline.json"
HARNESS_PATH = "tests/test_cgb_ppu_boundary.c"
CORE_PATH = "src/core/gabbaboy.c"
CASE_MATRIX = (
    ("cgb_native_normal", "cgb_native", "normal"),
    ("cgb_native_double", "cgb_native", "double"),
    ("cgb_dmg_compat_normal", "dmg_compatibility", "normal"),
)
SOURCE_PATHS = (
    "CMakeLists.txt",
    "cmake/StateVersion.cmake",
    "include/gabbaboy/gabbaboy.h",
    "src/core/gabbaboy.c",
    "src/core/gabbaboy_test.h",
    "src/core/gbb_accept_input.h",
)
CANDIDATE_SOURCE_PATHS = (
    "src/core/gabbaboy.c",
    "src/core/gabbaboy_test.h",
    "src/core/gbb_accept_input.h",
    "include/gabbaboy/gabbaboy.h",
    HARNESS_PATH,
)
BUS_ADDRESSES = (0x8000, 0xFE00)
BUS_EXPECTED = {
    "mode3-before": {0x8000: 0xA5, 0xFE00: 0xFF},
    "mode3-at": {0x8000: 0xFF, 0xFE00: 0xFF},
    "mode3-after": {0x8000: 0xFF, 0xFE00: 0xFF},
    "hblank-before": {0x8000: 0xFF, 0xFE00: 0xFF},
    "hblank-at": {0x8000: 0xA5, 0xFE00: 0x5A},
    "hblank-after": {0x8000: 0xA5, 0xFE00: 0x5A},
}
REQUIRED_CASE_KEYS = {
    "case", "profile", "execution_mode", "speed", "origin",
    "origin_time_half_dots", "guest_sha256", "frame_digest", "rows", "rows_digest",
}
REQUIRED_ROW_KEYS = {
    "origin", "line", "time_half_dots", "mode", "stat", "interrupt_flags",
    "ly", "lyc", "hblank_edge", "bus_address", "bus_access", "bus_value", "sample",
}


class SnapshotError(Exception):
    pass


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def require_comment_only_core_successor(old_source, new_source, expected_comments=15):
    if old_source == new_source:
        raise SnapshotError("Phase 28 tagged core successor is not a distinct source blob")
    try:
        old_lines = old_source.decode("ascii").splitlines(keepends=True)
        new_lines = new_source.decode("ascii").splitlines(keepends=True)
    except UnicodeDecodeError as exc:
        raise SnapshotError("Phase 28 tagged core successor is not ASCII source") from exc

    additions = []
    removals = []
    diff = difflib.unified_diff(old_lines, new_lines, fromfile="phase27", tofile="phase28")
    for line in diff:
        if line.startswith(("--- ", "+++ ", "@@")):
            continue
        if line.startswith("+"):
            additions.append(line[1:].rstrip("\r\n"))
        elif line.startswith("-"):
            removals.append(line[1:].rstrip("\r\n"))

    if (removals or len(additions) != expected_comments or
            any(not line.startswith("/* MODEL: ") or not line.endswith(" */")
                for line in additions)):
        raise SnapshotError(
            "Phase 28 tagged core successor must add only the exact standalone MODEL comment lines")


def windows_command_tokens(command):
    """Parse a Windows CRT command line without treating path backslashes as escapes."""
    tokens = []
    token = []
    quoted = False
    index = 0
    while index < len(command):
        char = command[index]
        if char in " \t" and not quoted:
            if token:
                tokens.append("".join(token))
                token = []
            index += 1
            continue
        if char == "\\":
            start = index
            while index < len(command) and command[index] == "\\":
                index += 1
            count = index - start
            if index < len(command) and command[index] == '"':
                token.extend("\\" * (count // 2))
                if count % 2:
                    token.append('"')
                    index += 1
                else:
                    quoted = not quoted
                    index += 1
                continue
            token.extend("\\" * count)
            continue
        if char == '"':
            if quoted and index + 1 < len(command) and command[index + 1] == '"':
                token.append('"')
                index += 2
                continue
            quoted = not quoted
            index += 1
            continue
        token.append(char)
        index += 1
    if quoted:
        raise SnapshotError("configured Windows compile command has an unterminated quote")
    if token:
        tokens.append("".join(token))
    return tokens


def command_tokens(command, *, windows=None):
    if windows is None:
        windows = os.name == "nt"
    if windows:
        return windows_command_tokens(command)
    try:
        return shlex.split(command)
    except ValueError as exc:
        raise SnapshotError(f"cannot parse configured target compile command: {exc}") from exc


def command_path_text(value, *, windows=None):
    if windows is None:
        windows = os.name == "nt"
    text = str(value).replace("\\", "/")
    return text.casefold() if windows else text


def canonical_build_input(value, build_root, *, windows_fixture=False):
    if windows_fixture:
        return ntpath.normcase(ntpath.normpath(ntpath.join(str(build_root), value)))
    return (build_root / value).resolve()


def compile_source_index(tokens, source_path, build_root, *, windows_fixture=False):
    if tokens.count("-c") != 1:
        return None
    index = tokens.index("-c") + 1
    if index == len(tokens):
        return None
    expected = canonical_build_input(source_path, build_root, windows_fixture=windows_fixture)
    actual = canonical_build_input(tokens[index], build_root, windows_fixture=windows_fixture)
    return index if actual == expected else None


def compiled_source_dependencies(output, build_root, source_root):
    dependencies = {
        canonical_build_input(line.strip().replace("\\ ", " "), build_root)
        for line in output.splitlines() if line.startswith((" ", "\t")) and line.strip()
    }
    for path in CANDIDATE_SOURCE_PATHS:
        expected = (source_root / path).resolve()
        if source_root not in expected.parents or expected not in dependencies:
            raise SnapshotError(f"compiled target dependency list omits exact candidate input: {path}")
    return sorted(f"<repo>/{path}" for path in CANDIDATE_SOURCE_PATHS)


def boundary_target_name(*, windows=None):
    if windows is None:
        windows = os.name == "nt"
    return "tests/test_cgb_ppu_boundary.exe" if windows else "tests/test_cgb_ppu_boundary"


def validate_boundary_target_query(query, target):
    executable_name = target.rsplit("/", 1)[-1]
    lines = query.splitlines()
    if (not lines or lines[0].strip() != f"{target}:" or
            "C_EXECUTABLE_LINKER__test_cgb_ppu_boundary" not in query or
            executable_name not in query):
        raise SnapshotError("nearest Ninja build does not register the configured boundary executable target")


def run(command, *, cwd=ROOT, timeout=120, text=True):
    try:
        return subprocess.run(
            command, cwd=cwd, check=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=timeout, text=text,
        )
    except subprocess.CalledProcessError as exc:
        stdout = exc.stdout if isinstance(exc.stdout, str) else (exc.stdout or b"").decode(errors="replace")
        stderr = exc.stderr if isinstance(exc.stderr, str) else (exc.stderr or b"").decode(errors="replace")
        raise SnapshotError(
            f"command failed ({exc.returncode}): {' '.join(map(str, command))}\n{stdout}{stderr}"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise SnapshotError(f"command exceeded {timeout}s: {' '.join(map(str, command))}") from exc


def resolve_commit(revision):
    resolved = resolve_full_commit(revision)
    if resolved != BASELINE_REVISION:
        raise SnapshotError(f"baseline must resolve to {BASELINE_REVISION}, got {resolved}")
    return resolved


def resolve_full_commit(revision):
    full = run(["git", "rev-parse", "--verify", f"{revision}^{{commit}}"])
    resolved = full.stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", resolved):
        raise SnapshotError("revision did not resolve to a full 40-character Git commit")
    return resolved


def git_blob(revision, path):
    blob = run(["git", "rev-parse", f"{revision}:{path}"]).stdout.strip()
    content = run(["git", "show", f"{revision}:{path}"], text=False).stdout
    return {"git_blob": blob, "sha256": sha256(content)}, content


def compiler_path():
    cache = ROOT / "build" / "CMakeCache.txt"
    if cache.is_file():
        text = cache.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"^CMAKE_C_COMPILER:(?:FILEPATH|STRING)=(.+)$", text, re.MULTILINE)
        if match:
            path = pathlib.Path(match.group(1))
            if path.is_file() and os.access(path, os.X_OK):
                return str(path.resolve())
    path = shutil.which("cc")
    if path is None:
        raise SnapshotError("no configured C compiler found in build/CMakeCache.txt or PATH")
    return str(pathlib.Path(path).resolve())


def cache_value(cache_text, key):
    values = re.findall(rf"^{re.escape(key)}:[^=\r\n]+=([^\r\n]*)$", cache_text, re.MULTILINE)
    if len(values) != 1 or not values[0]:
        raise SnapshotError(f"configured boundary build has missing or ambiguous {key}")
    return values[0]


def nearest_cmake_cache(executable):
    for ancestor in pathlib.Path(executable).parents:
        candidate = ancestor / "CMakeCache.txt"
        if candidate.is_file():
            return ancestor.resolve(), candidate
    raise SnapshotError("registered boundary executable has no ancestor CMakeCache.txt")


def validate_cache_roots(build_root, cache_text):
    try:
        source_root = pathlib.Path(cache_value(cache_text, "CMAKE_HOME_DIRECTORY")).resolve(strict=True)
        cached_build_root = pathlib.Path(cache_value(cache_text, "CMAKE_CACHEFILE_DIR")).resolve(strict=True)
    except OSError as exc:
        raise SnapshotError(f"configured boundary cache contains an invalid source/build path: {exc}") from exc
    if source_root != ROOT.resolve():
        raise SnapshotError(f"nearest CMake cache source root differs from repository ROOT: {source_root}")
    if cached_build_root != pathlib.Path(build_root).resolve():
        raise SnapshotError("nearest CMake cache directory differs from its executable ancestor")
    return source_root


def derive_build_context(test_exe):
    supplied_exe = pathlib.Path(test_exe)
    if not supplied_exe.is_absolute():
        raise SnapshotError("registered boundary test executable must be an absolute path")
    try:
        executable = supplied_exe.resolve(strict=True)
    except OSError as exc:
        raise SnapshotError(f"boundary test executable cannot be resolved: {test_exe}") from exc
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise SnapshotError(f"boundary test executable is absent or not executable: {test_exe}")

    build_root, cache_path = nearest_cmake_cache(executable)
    try:
        cache_text = cache_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise SnapshotError(f"cannot read nearest CMake cache {cache_path}: {exc}") from exc

    validate_cache_roots(build_root, cache_text)
    if cache_value(cache_text, "CMAKE_GENERATOR") != "Ninja":
        raise SnapshotError("configured boundary build must use the Ninja generator")

    make_program = pathlib.Path(cache_value(cache_text, "CMAKE_MAKE_PROGRAM")).resolve()
    if not make_program.is_file() or not os.access(make_program, os.X_OK) or \
            make_program.name.lower() not in ("ninja", "ninja.exe"):
        raise SnapshotError("configured boundary cache has no executable Ninja program")
    compiler = pathlib.Path(cache_value(cache_text, "CMAKE_C_COMPILER")).resolve()
    if not compiler.is_file() or not os.access(compiler, os.X_OK):
        raise SnapshotError("configured boundary cache has no executable C compiler")

    target = boundary_target_name()
    executable_name = target.rsplit("/", 1)[-1]
    expected_executable = (build_root / "tests" / executable_name).resolve()
    if executable != expected_executable:
        raise SnapshotError("registered executable is not the configured test_cgb_ppu_boundary target")

    query = run([str(make_program), "-C", str(build_root), "-t", "query", target]).stdout
    validate_boundary_target_query(query, target)
    return build_root, cache_text, make_program, compiler, executable


def canonical_path(value, build_root):
    text = command_path_text(value)
    return (text.replace(command_path_text(build_root), "<build>")
            .replace(command_path_text(ROOT.resolve()), "<repo>"))


def require_phase28_core_pin(record):
    expected, _ = git_blob(PHASE28_CORE_SOURCE_REVISION, CORE_PATH)
    if record != expected:
        raise SnapshotError("candidate core differs from the exact tagged Phase 28 successor blob")


def validate_phase28_core_successor():
    old_revision = resolve_full_commit(PHASE27_SOURCE_REVISION)
    new_revision = resolve_full_commit(PHASE28_CORE_SOURCE_REVISION)
    run(["git", "merge-base", "--is-ancestor", old_revision, new_revision])
    _, old_source = git_blob(old_revision, CORE_PATH)
    successor_record, successor_source = git_blob(new_revision, CORE_PATH)
    require_comment_only_core_successor(old_source, successor_source)
    require_phase28_core_pin(successor_record)


def current_source_records(revision, snapshot):
    """Bind the live candidate to committed bytes and the frozen harness, with no historical blob pin."""
    revision = resolve_full_commit(revision)
    records = {}
    for path in CANDIDATE_SOURCE_PATHS:
        record, committed = git_blob(revision, path)
        if (ROOT / path).read_bytes() != committed:
            raise SnapshotError(f"working source differs from candidate build revision: {path}")
        records[path] = record
    if records[HARNESS_PATH]["sha256"] != snapshot["harness_sha256"]:
        raise SnapshotError("candidate harness differs from the frozen Task 1 harness")
    return records


def candidate_source_records(revision, snapshot):
    """Immutable comparison: the candidate blobs must also equal the Phase 27 and Phase 28 pins."""
    validate_phase28_core_successor()
    records = current_source_records(revision, snapshot)
    for path in CANDIDATE_SOURCE_PATHS[:-1]:
        expected_revision = PHASE28_CORE_SOURCE_REVISION if path == CORE_PATH else PHASE27_SOURCE_REVISION
        expected, _ = git_blob(expected_revision, path)
        if records[path] != expected:
            if path == CORE_PATH:
                raise SnapshotError("candidate core differs from the exact tagged Phase 28 successor blob")
            raise SnapshotError(f"candidate source blob differs from final Phase 27 pin: {path}")
    return records


def build_identity(test_exe):
    build_dir, cache_text, ninja, configured_compiler, executable = derive_build_context(test_exe)
    target = boundary_target_name()
    commands = run([str(ninja), "-C", str(build_dir), "-t", "commands", target])
    source_root = ROOT.resolve()
    harness = (source_root / HARNESS_PATH).resolve()
    if source_root not in harness.parents:
        raise SnapshotError("configured boundary harness resolves outside the repository")
    matched_commands = []
    for line in commands.stdout.splitlines():
        candidate = command_tokens(line)
        source_index = compile_source_index(candidate, str(harness), build_dir)
        if source_index is not None:
            matched_commands.append((candidate, source_index))
    if len(matched_commands) != 1:
        raise SnapshotError("configured Ninja target lacks one compile command for the exact boundary harness")
    tokens, source_index = matched_commands[0]
    compiler = str(pathlib.Path(tokens[0]).resolve())
    if pathlib.Path(compiler) != configured_compiler:
        raise SnapshotError("Ninja compile command compiler differs from the configured CMake compiler")
    definitions = {}
    for token in tokens:
        if token.startswith("-D") and "=" in token:
            name, value = token[2:].split("=", 1)
            definitions[name] = value.strip('"').replace('\\"', '"')
    revision_text = definitions.get("GBB_BUILD_REVISION", "")
    revision = resolve_full_commit(revision_text)
    qualified_text = definitions.get("GBB_BUILD_QUALIFIED")
    if qualified_text not in ("0", "1"):
        raise SnapshotError("configured boundary target omits a valid GBB_BUILD_QUALIFIED definition")
    core_path = definitions.get("GBB_CORE_SOURCE_PATH", "").strip('"')
    core = (source_root / CORE_PATH).resolve()
    if source_root not in core.parents or canonical_build_input(core_path, build_dir) != core:
        raise SnapshotError("configured boundary target does not include the pinned core source")

    object_path = None
    for index, token in enumerate(tokens[:-1]):
        if token == "-o":
            object_path = tokens[index + 1]
            break
        if token.lower().startswith("/fo") and len(token) > 3:
            object_path = token[3:]
            break
    if object_path is None:
        raise SnapshotError("configured target compile command omits its object output")
    object_name = pathlib.PurePosixPath(HARNESS_PATH).name + (".obj" if os.name == "nt" else ".o")
    expected_object = build_dir / "tests" / "CMakeFiles" / "test_cgb_ppu_boundary.dir" / object_name
    actual_object = canonical_build_input(object_path, build_dir)
    if actual_object != expected_object or build_dir not in actual_object.parents:
        raise SnapshotError("configured boundary object differs from the exact Ninja build target")
    dependencies = run([str(ninja), "-C", str(build_dir), "-t", "deps", object_path]).stdout
    compiled_dependencies = compiled_source_dependencies(dependencies, build_dir, source_root)
    source_records = {}
    for path in CANDIDATE_SOURCE_PATHS:
        source_records[path], committed = git_blob(revision, path)
        if (ROOT / path).read_bytes() != committed:
            raise SnapshotError(f"compiled candidate input differs from build revision: {path}")
    version = run([compiler, "--version"]).stdout.splitlines()[0]
    args = []
    skip_next = False
    for index, token in enumerate(tokens[1:], 1):
        if skip_next:
            skip_next = False
            continue
        if token == "-o":
            skip_next = True
            continue
        if token == "-c" or index == source_index:
            continue
        args.append(canonical_path(token, build_dir))
    config_match = re.search(r"^CMAKE_BUILD_TYPE:STRING=(.*)$", cache_text, re.MULTILINE)
    return revision, {
        "build_revision": revision,
        "build_qualified": int(qualified_text),
        "compiler": canonical_path(compiler, build_dir),
        "compiler_version": version,
        "compiler_flags": args,
        "cmake_build_type": config_match.group(1) if config_match else "",
        "compiled_dependencies": compiled_dependencies,
        "compiled_source_blobs": source_records,
        "executable_sha256": sha256(executable.read_bytes()),
    }


def committed_snapshot(revision, *, require_clean_inputs):
    snapshot_record, snapshot_bytes = git_blob(revision, BASELINE_PATH)
    harness_record, harness_bytes = git_blob(revision, HARNESS_PATH)
    if require_clean_inputs:
        for path, content in ((BASELINE_PATH, snapshot_bytes), (HARNESS_PATH, harness_bytes)):
            if (ROOT / path).read_bytes() != content:
                raise SnapshotError(f"working tree differs from committed immutable input: {path}")
    try:
        snapshot = json.loads(snapshot_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SnapshotError(f"committed CGB PPU baseline is malformed: {exc}") from exc
    validate_snapshot(snapshot, sha256(harness_bytes))
    if harness_record["sha256"] != snapshot["harness_sha256"]:
        raise SnapshotError("committed harness blob differs from frozen snapshot identity")
    return snapshot, snapshot_record


def observe_candidate(snapshot, test_exe):
    executable = pathlib.Path(test_exe)
    if not executable.is_absolute():
        executable = ROOT / executable
    run([str(executable), "--controls"], timeout=60)
    cases = []
    for name, _, _ in CASE_MATRIX:
        observed = run([str(executable), "--observe", name], timeout=180)
        actual = parse_observation(observed.stdout, name)
        validate_case(actual)
        expected = next(case for case in snapshot["cases"] if case["case"] == name)
        compare_case(expected, actual)
        cases.append(actual)
    return cases


def output_path(path):
    value = pathlib.Path(path)
    return value if value.is_absolute() else ROOT / value


def write_json_report(path, report):
    destination = output_path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    temporary.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(destination)


def check_current(test_exe, report_path, revision_arg):
    if revision_arg is not None:
        raise SnapshotError("--check-current refuses --rev; it is a live focused comparison only")
    head = resolve_full_commit("HEAD")
    snapshot, snapshot_record = committed_snapshot(head, require_clean_inputs=True)
    build_rev, build = build_identity(test_exe)
    if build_rev != head:
        raise SnapshotError("live focused build revision differs from current HEAD; reconfigure and rebuild")
    sources = current_source_records(build_rev, snapshot)
    cases = observe_candidate(snapshot, test_exe)
    report = {
        "schema": "cgb-ppu-comparison-v1",
        "comparison_kind": "live-focused",
        "baseline_revision": snapshot["baseline_revision"],
        "baseline_blob": snapshot_record["git_blob"],
        "candidate_build_revision": build_rev,
        "candidate_source_blobs": sources,
        "candidate_build_identity": build,
        "candidate_executable_sha256": build["executable_sha256"],
        "cases": cases,
    }
    write_json_report(report_path, report)
    print(f"cgb-ppu live focused comparison pass cases={len(cases)} build={build_rev}")


def check_committed(revision_arg, test_exe, report_path):
    if revision_arg is None or not re.fullmatch(r"[0-9a-f]{40}", revision_arg):
        raise SnapshotError("--check requires --rev with a full 40-character commit")
    revision = resolve_full_commit(revision_arg)
    head = resolve_full_commit("HEAD")
    if revision != head:
        raise SnapshotError(f"--check revision must be current committed HEAD ({head}), got {revision}")
    snapshot, snapshot_record = committed_snapshot(revision, require_clean_inputs=True)
    _, checker_bytes = git_blob(revision, "tests/scripts/verify-cgb-ppu-boundary.py")
    if pathlib.Path(__file__).read_bytes() != checker_bytes:
        raise SnapshotError("working checker differs from the committed immutable comparison tool")
    report_file = output_path(report_path)
    try:
        report = json.loads(report_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SnapshotError(f"cannot read Task 2 live comparison receipt {report_file}: {exc}") from exc
    if report.get("schema") != "cgb-ppu-comparison-v1" or report.get("comparison_kind") != "live-focused":
        raise SnapshotError("Task 2 receipt is not a live-focused CGB comparison")
    if report.get("baseline_revision") != BASELINE_REVISION or report.get("baseline_blob") != snapshot_record["git_blob"]:
        raise SnapshotError("Task 2 receipt baseline source identity differs from the frozen committed baseline")
    build_rev = resolve_full_commit(report.get("candidate_build_revision", ""))
    run(["git", "merge-base", "--is-ancestor", build_rev, revision])
    if report.get("candidate_build_identity", {}).get("build_revision") != build_rev:
        raise SnapshotError("Task 2 receipt relabels its actual compiler build revision")
    sources = candidate_source_records(revision, snapshot)
    if report.get("candidate_source_blobs") != sources:
        raise SnapshotError("Task 2 receipt candidate source identities differ from committed HEAD")
    current_build_rev, current_build = build_identity(test_exe)
    if current_build_rev != build_rev or report.get("candidate_build_identity") != current_build:
        raise SnapshotError("Task 2 receipt compiler, flags or compiled inputs differ from the current executable")
    if report.get("candidate_executable_sha256") != current_build["executable_sha256"]:
        raise SnapshotError("Task 2 receipt executable hash differs from the current executable")
    cases = observe_candidate(snapshot, test_exe)
    if report.get("cases") != cases:
        raise SnapshotError("committed candidate observations differ from the Task 2 receipt")
    print(f"cgb-ppu immutable comparison pass cases={len(cases)} baseline={BASELINE_REVISION} "
          f"candidate={revision} build={build_rev}")


def derive_release_macros(scratch, cmake_lists, state_version):
    text = cmake_lists.decode("utf-8")
    match = re.search(r"project\(GabbaBoy\s+VERSION\s+([0-9]+\.[0-9]+\.[0-9]+)", text)
    if not match:
        raise SnapshotError("baseline CMakeLists.txt has no parseable GabbaBoy project version")
    version = match.group(1)
    cmake_dir = scratch / "cmake"
    cmake_dir.mkdir(parents=True, exist_ok=True)
    (cmake_dir / "StateVersion.cmake").write_bytes(state_version)
    output = scratch / "release-macros.txt"
    script = scratch / "derive-state-version.cmake"
    script.write_text(
        f'include("{(cmake_dir / "StateVersion.cmake").as_posix()}")\n'
        f'gbb_parse_state_release_version("{version}" GBB_STATE_RELEASE_MAJOR '
        'GBB_STATE_RELEASE_MINOR GBB_STATE_RELEASE_PATCH)\n'
        f'file(WRITE "{output.as_posix()}" '
        '"${GBB_STATE_RELEASE_MAJOR};${GBB_STATE_RELEASE_MINOR};${GBB_STATE_RELEASE_PATCH}")\n',
        encoding="utf-8",
    )
    run(["cmake", "-P", str(script)], cwd=scratch)
    parts = output.read_text(encoding="utf-8").split(";")
    if len(parts) != 3 or not all(part.isdecimal() for part in parts):
        raise SnapshotError("baseline StateVersion.cmake did not derive three numeric release macros")
    return {"version": version, "major": int(parts[0]), "minor": int(parts[1]), "patch": int(parts[2])}


def compile_baseline(revision, harness_bytes, source_records, source_bytes, scratch):
    source_root = scratch / "baseline"
    for path, content in source_bytes.items():
        destination = source_root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    harness = source_root / HARNESS_PATH
    harness.parent.mkdir(parents=True, exist_ok=True)
    harness.write_bytes(harness_bytes)
    compiler = compiler_path()
    version = run([compiler, "--version"]).stdout.splitlines()[0]
    macros = derive_release_macros(scratch, source_bytes["CMakeLists.txt"],
                                   source_bytes["cmake/StateVersion.cmake"])
    exe = scratch / "test_cgb_ppu_boundary_baseline"
    source_root_literal = (source_root / "src/core/gabbaboy.c").as_posix()
    command = [
        compiler, "-std=c17", "-O3", "-DNDEBUG",
        f"-DGBB_STATE_RELEASE_MAJOR={macros['major']}",
        f"-DGBB_STATE_RELEASE_MINOR={macros['minor']}",
        f"-DGBB_STATE_RELEASE_PATCH={macros['patch']}",
        f'-DGBB_CORE_SOURCE_PATH="{source_root_literal}"',
        f"-I{(source_root / 'include').as_posix()}",
        f"-I{(source_root / 'src/core').as_posix()}",
        str(harness), "-o", str(exe),
    ]
    run(command, cwd=scratch, timeout=180)
    exe_hash = sha256(exe.read_bytes())
    flags = [
        "-std=c17", "-O3", "-DNDEBUG", "-I<baseline>/include", "-I<baseline>/src/core",
        f"-DGBB_STATE_RELEASE_MAJOR={macros['major']}",
        f"-DGBB_STATE_RELEASE_MINOR={macros['minor']}",
        f"-DGBB_STATE_RELEASE_PATCH={macros['patch']}",
        '-DGBB_CORE_SOURCE_PATH="<baseline>/src/core/gabbaboy.c"',
    ]
    return exe, {
        "build_revision": revision,
        "compiler": compiler,
        "compiler_version": version,
        "compiler_flags": flags,
        "state_release_macros": macros,
        "compiled_source_blobs": source_records,
        "harness_sha256": sha256(harness_bytes),
        "executable_sha256": exe_hash,
    }


def parse_observation(stdout, expected_case):
    try:
        item = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise SnapshotError(f"harness returned malformed JSON for {expected_case}: {exc}") from exc
    if item.get("case") != expected_case:
        raise SnapshotError(f"harness returned wrong case {item.get('case')!r}, expected {expected_case}")
    item["rows_digest"] = sha256(json.dumps(item.get("rows"), sort_keys=True,
                                              separators=(",", ":")).encode("utf-8"))
    return item


def validate_case(item):
    missing = REQUIRED_CASE_KEYS - item.keys()
    if missing:
        raise SnapshotError(f"{item.get('case', '<unknown>')}: missing case fields {sorted(missing)}")
    case = item["case"]
    expected = next((entry for entry in CASE_MATRIX if entry[0] == case), None)
    if expected is None:
        raise SnapshotError(f"unexpected CGB boundary case {case!r}")
    _, mode, speed = expected
    if (item["profile"], item["execution_mode"], item["speed"], item["origin"]) != (
        "cgb_cpu_e", mode, speed, "lcd-enable"
    ):
        raise SnapshotError(f"{case}: wrong profile/mode/speed/origin identity")
    rows = item["rows"]
    if not isinstance(rows, list) or not rows:
        raise SnapshotError(f"{case}: observations are empty or malformed")
    if any(not isinstance(row, dict) or REQUIRED_ROW_KEYS - row.keys() for row in rows):
        raise SnapshotError(f"{case}: an observation row is incomplete")
    transitions = [row for row in rows if row["sample"] == "mode-transition"]
    hblank = [row for row in transitions if row["hblank_edge"]]
    if {row["line"] for row in transitions} != set(range(154)):
        raise SnapshotError(f"{case}: transition rows do not cover all LY values 0..153")
    if len(hblank) != 144 or {row["line"] for row in hblank} != set(range(144)):
        raise SnapshotError(f"{case}: HBlank entry coverage is incomplete")
    probe_rows = [row for row in rows if row["bus_access"] != 0]
    expected_probes = 144 * 2 * 3 * len(BUS_ADDRESSES)
    if len(probe_rows) != expected_probes:
        raise SnapshotError(f"{case}: expected {expected_probes} named bus observations, got {len(probe_rows)}")
    seen = set()
    for row in probe_rows:
        sample = row["sample"]
        if sample not in BUS_EXPECTED or row["bus_address"] not in BUS_ADDRESSES:
            raise SnapshotError(f"{case}: unknown bus sample identity")
        key = (row["line"], sample, row["bus_address"])
        if key in seen:
            raise SnapshotError(f"{case}: duplicate bus observation {key}")
        seen.add(key)
        if row["bus_access"] != 1 or row["bus_value"] != BUS_EXPECTED[sample][row["bus_address"]]:
            raise SnapshotError(f"{case}: wrong CPU bus result at {sample} ${row['bus_address']:04x}")
        if row["ly"] != row["line"]:
            raise SnapshotError(f"{case}: bus observation line and LY differ")
        if row["hblank_edge"] != (sample == "hblank-at"):
            raise SnapshotError(f"{case}: HBlank edge marker mismatch at {sample}")
    if len(seen) != expected_probes:
        raise SnapshotError(f"{case}: named bus sample matrix is incomplete")
    digest = sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    if item["rows_digest"] != digest:
        raise SnapshotError(f"{case}: rows digest does not match complete observation rows")
    for field in ("guest_sha256", "frame_digest", "rows_digest"):
        if not isinstance(item[field], str) or not re.fullmatch(r"[0-9a-f]{64}", item[field]):
            raise SnapshotError(f"{case}: invalid {field}")


def validate_snapshot(snapshot, expected_harness_hash=None):
    if snapshot.get("schema") != "cgb-ppu-baseline-v1":
        raise SnapshotError("wrong CGB PPU baseline schema")
    if snapshot.get("baseline_revision") != BASELINE_REVISION:
        raise SnapshotError("baseline revision identity changed")
    blobs = snapshot.get("baseline_source_blobs")
    if not isinstance(blobs, dict) or set(blobs) != set(SOURCE_PATHS):
        raise SnapshotError("baseline source blob inventory is incomplete or changed")
    for path, identity in blobs.items():
        if not isinstance(identity, dict) or set(identity) != {"git_blob", "sha256"}:
            raise SnapshotError(f"invalid immutable source identity for {path}")
        if not re.fullmatch(r"[0-9a-f]{40}", identity["git_blob"]) or not re.fullmatch(r"[0-9a-f]{64}", identity["sha256"]):
            raise SnapshotError(f"malformed immutable source identity for {path}")
    harness = snapshot.get("harness_sha256")
    if not isinstance(harness, str) or not re.fullmatch(r"[0-9a-f]{64}", harness):
        raise SnapshotError("invalid immutable harness identity")
    if expected_harness_hash is not None and harness != expected_harness_hash:
        raise SnapshotError("baseline harness bytes differ from the committed harness")
    harness_source = snapshot.get("baseline_harness")
    if (not isinstance(harness_source, dict) or harness_source.get("git_blob") is not None or
            harness_source.get("sha256") != harness):
        raise SnapshotError("baseline harness identity is incomplete or does not match its bytes")
    if snapshot.get("capture_tool_sha256") is None:
        raise SnapshotError("missing capture tool identity")
    build = snapshot.get("build_identity")
    if not isinstance(build, dict) or build.get("build_revision") != BASELINE_REVISION:
        raise SnapshotError("baseline compiler/build identity is missing or wrong")
    if build.get("compiled_source_blobs") != blobs or build.get("harness_sha256") != harness:
        raise SnapshotError("baseline compiler inputs do not match immutable source identities")
    cases = snapshot.get("cases")
    if not isinstance(cases, list) or [case.get("case") for case in cases] != [entry[0] for entry in CASE_MATRIX]:
        raise SnapshotError("baseline mode/speed matrix is incomplete or reordered")
    for case in cases:
        validate_case(case)


def compare_case(expected, actual):
    if expected.get("case") != actual.get("case"):
        raise SnapshotError("case identity mismatch")
    for field in ("profile", "execution_mode", "speed", "origin", "origin_time_half_dots",
                  "guest_sha256"):
        if expected.get(field) != actual.get(field):
            raise SnapshotError(f"{expected['case']}: {field} changed")
    if expected.get("rows") != actual.get("rows"):
        old = expected.get("rows", [])
        new = actual.get("rows", [])
        for index, (left, right) in enumerate(zip(old, new)):
            if left != right:
                keys = [key for key in sorted(set(left) | set(right)) if left.get(key) != right.get(key)]
                raise SnapshotError(f"{expected['case']}: row {index} changed fields {keys}")
        raise SnapshotError(f"{expected['case']}: row count changed")
    for field in ("frame_digest", "rows_digest"):
        if expected.get(field) != actual.get(field):
            raise SnapshotError(f"{expected['case']}: {field} changed")


def capture_base(revision, output_path):
    resolved = resolve_commit(revision)
    if resolved != BASELINE_REVISION:
        raise SnapshotError("candidate source cannot be used to create the immutable baseline")
    harness_bytes = (ROOT / HARNESS_PATH).read_bytes()
    source_records = {}
    source_bytes = {}
    for path in SOURCE_PATHS:
        source_records[path], source_bytes[path] = git_blob(resolved, path)
    source_records_with_harness = dict(source_records)
    source_records_with_harness[HARNESS_PATH] = {
        "git_blob": None,
        "sha256": sha256(harness_bytes),
    }
    task_tmp = os.environ.get("GBB_GB28_02_TMPDIR")
    with tempfile.TemporaryDirectory(prefix="gabbaboy-gb28-02-", dir=task_tmp) as temp_name:
        scratch = pathlib.Path(temp_name)
        exe, build = compile_baseline(resolved, harness_bytes, source_records,
                                      source_bytes, scratch)
        cases = []
        for name, _, _ in CASE_MATRIX:
            result = run([str(exe), "--observe", name], cwd=scratch, timeout=180)
            cases.append(parse_observation(result.stdout, name))
        for case in cases:
            validate_case(case)
    snapshot = {
        "schema": "cgb-ppu-baseline-v1",
        "baseline_revision": resolved,
        "baseline_source_blobs": source_records,
        "baseline_harness": source_records_with_harness[HARNESS_PATH],
        "harness_sha256": sha256(harness_bytes),
        "capture_tool_sha256": sha256(pathlib.Path(__file__).read_bytes()),
        "build_identity": build,
        "cases": cases,
    }
    validate_snapshot(snapshot, sha256(harness_bytes))
    payload = (json.dumps(snapshot, indent=2, sort_keys=True) + "\n").encode("utf-8")
    output_path = pathlib.Path(output_path)
    if not output_path.is_absolute():
        output_path = ROOT / output_path
    if output_path.exists():
        if output_path.read_bytes() != payload:
            raise SnapshotError("refusing to replace a frozen baseline with different captured bytes")
        print(f"cgb-ppu baseline capture verified unchanged: {output_path.relative_to(ROOT)}")
        return
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_name(output_path.name + ".tmp")
    temporary.write_bytes(payload)
    temporary.replace(output_path)
    print(f"cgb-ppu baseline captured: cases={len(cases)} rows="
          f"{sum(len(case['rows']) for case in cases)} source={resolved}")


def current_check_controls(snapshot, expect_rejection):
    """Drive the production --check-current path with a stand-in executable and source checkout."""
    head = resolve_full_commit("HEAD")
    record = {"git_blob": "0" * 40, "sha256": "0" * 64}
    observed = {case["case"]: case for case in snapshot["cases"]}
    real_run = run

    def fake_run(command, **options):
        if command[0] == "git":
            return real_run(command, **options)
        return subprocess.CompletedProcess(command, 0, command[-1], "")

    with tempfile.TemporaryDirectory(prefix="gabbaboy-cgb-current-") as temp_name:
        temporary = pathlib.Path(temp_name)
        checkout = temporary / "checkout"
        for path in CANDIDATE_SOURCE_PATHS:
            destination = checkout / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(git_blob(head, path)[1])
        harness_digest = sha256((checkout / HARNESS_PATH).read_bytes())
        replacements = {
            "ROOT": checkout,
            "run": fake_run,
            "committed_snapshot": lambda revision, **_: (
                dict(snapshot, harness_sha256=harness_digest), record),
            "build_identity": lambda test_exe: (head, {"executable_sha256": "0" * 64}),
            "parse_observation": lambda stdout, name: json.loads(json.dumps(observed[name])),
        }
        originals = {name: globals()[name] for name in replacements}
        report = temporary / "report.json"

        def check():
            with contextlib.redirect_stdout(io.StringIO()):
                check_current("boundary-stand-in", report, None)

        try:
            globals().update(replacements)
            check()

            first = CASE_MATRIX[0][0]
            frozen = observed[first]
            digest = frozen["frame_digest"]
            observed[first] = dict(frozen, frame_digest=("1" if digest[0] == "0" else "0") + digest[1:])
            expect_rejection("current-observation-drift", check, "frame_digest changed")
            observed[first] = frozen

            with (checkout / CORE_PATH).open("ab") as handle:
                handle.write(b"\n")
            expect_rejection("dirty-candidate-source", check,
                             f"working source differs from candidate build revision: {CORE_PATH}")
        finally:
            globals().update(originals)


def self_test():
    path = ROOT / BASELINE_PATH
    try:
        snapshot = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SnapshotError(f"cannot read immutable baseline {BASELINE_PATH}: {exc}") from exc
    validate_snapshot(snapshot, sha256((ROOT / HARNESS_PATH).read_bytes()))
    cases = snapshot["cases"]
    for expected in cases:
        compare_case(expected, json.loads(json.dumps(expected)))
    mutants = []

    def expect_rejection(name, callback, expected_text):
        try:
            callback()
        except SnapshotError as exc:
            if expected_text not in str(exc):
                raise SnapshotError(f"{name}: rejected for the wrong reason: {exc}") from exc
            mutants.append(name)
            return
        raise SnapshotError(f"{name}: mutation was accepted")

    def command_controls():
        retained_windows_command = (
            r'C:\mingw64\bin\cc.exe -DGBB_BUILD_QUALIFIED=0 '
            r'-DGBB_BUILD_REVISION=\"p13-mutants\" '
            r'-DGBB_CORE_SOURCE_PATH=\"D:/a/gabbaboy/gabbaboy/src/core/gabbaboy.c\" '
            r'-ID:/a/gabbaboy/gabbaboy/src/core -ID:/a/gabbaboy/gabbaboy/include '
            r'-g -std=c17 -MD -MT tests/CMakeFiles/test_cgb_hdma.dir/test_cgb_hdma.c.obj '
            r'-MF tests\CMakeFiles\test_cgb_hdma.dir\test_cgb_hdma.c.obj.d '
            r'-o tests/CMakeFiles/test_cgb_hdma.dir/test_cgb_hdma.c.obj '
            r'-c D:/a/gabbaboy/gabbaboy/tests/test_cgb_hdma.c'
        )
        tokens = command_tokens(retained_windows_command, windows=True)
        windows_repo = r"D:\a\gabbaboy\gabbaboy"
        windows_build = windows_repo + r"\build"
        hdma_source = windows_repo + r"\tests\test_cgb_hdma.c"
        if (tokens[0] != r"C:\mingw64\bin\cc.exe" or "-c" not in tokens or
                compile_source_index(tokens, hdma_source, windows_build, windows_fixture=True) is None or
                '-DGBB_BUILD_REVISION="p13-mutants"' not in tokens or
                '-DGBB_CORE_SOURCE_PATH="D:/a/gabbaboy/gabbaboy/src/core/gabbaboy.c"' not in tokens or
                tokens[tokens.index("-o") + 1] !=
                "tests/CMakeFiles/test_cgb_hdma.dir/test_cgb_hdma.c.obj"):
            raise SnapshotError("retained Windows Ninja command shape was not parsed correctly")
        mutated_tokens = command_tokens(
            retained_windows_command.replace("test_cgb_hdma.c", "test_ppu.c"), windows=True)
        if compile_source_index(mutated_tokens, hdma_source, windows_build, windows_fixture=True) is not None:
            raise SnapshotError("retained Windows compile source mutation was accepted")
        mutants.append("windows-source-mutation")

        windows_target = boundary_target_name(windows=True)
        windows_query = (
            f"{windows_target}:\n"
            "  input: C_EXECUTABLE_LINKER__test_cgb_ppu_boundary\n"
            f"  output: {windows_target}\n")
        validate_boundary_target_query(windows_query, windows_target)
        expect_rejection(
            "windows-target-mismatch",
            lambda: validate_boundary_target_query(
                windows_query.replace(".exe:", ":", 1), windows_target),
            "does not register the configured boundary executable target")
        if not pathlib.PurePosixPath(windows_target).name.endswith(".exe"):
            raise SnapshotError("Windows boundary target fixture lost its .exe suffix")
        windows_boundary_compile = (
            r'C:\mingw64\bin\cc.exe -DGBB_BUILD_QUALIFIED=0 '
            r'-DGBB_CORE_SOURCE_PATH=\"D:/A/GabbaBoy/gabbaboy/src/core/gabbaboy.c\" '
            r'-o tests/CMakeFiles/test_cgb_ppu_boundary.dir/test_cgb_ppu_boundary.c.obj '
            r'-c D:/A/GabbaBoy/gabbaboy/tests/test_cgb_ppu_boundary.c')
        boundary_tokens = command_tokens(windows_boundary_compile, windows=True)
        harness = ntpath.join(windows_repo, HARNESS_PATH)
        if (compile_source_index(boundary_tokens, harness, windows_build, windows_fixture=True) is None or
                boundary_tokens[boundary_tokens.index("-o") + 1] !=
                "tests/CMakeFiles/test_cgb_ppu_boundary.dir/test_cgb_ppu_boundary.c.obj"):
            raise SnapshotError("Windows CGB boundary command lost its .obj/source identity")
        foreign_tokens = boundary_tokens[:-1] + [ntpath.join(r"E:\checkout", HARNESS_PATH), harness]
        if compile_source_index(foreign_tokens, harness, windows_build, windows_fixture=True) is not None:
            raise SnapshotError("a matching token hid a foreign Windows compiler input")
        mutants.append("windows-foreign-compiler-input")
        expect_rejection(
            "windows-unclosed-command",
            lambda: command_tokens(windows_boundary_compile + ' "', windows=True),
            "unterminated quote",
        )

        with tempfile.TemporaryDirectory(prefix="gabbaboy-gb28-02-build-root-") as temp_name:
            temporary = pathlib.Path(temp_name)
            build_root = temporary / "configured-build"
            executable = build_root / "tests" / ("test_cgb_ppu_boundary.exe" if os.name == "nt"
                                                  else "test_cgb_ppu_boundary")
            executable.parent.mkdir(parents=True)
            executable.write_bytes(b"test executable")
            cache = build_root / "CMakeCache.txt"
            build_root.mkdir(exist_ok=True)
            cache.write_text(
                f"CMAKE_HOME_DIRECTORY:INTERNAL={ROOT.resolve()}\n"
                f"CMAKE_CACHEFILE_DIR:INTERNAL={build_root.resolve()}\n",
                encoding="utf-8")
            found_root, _ = nearest_cmake_cache(executable)
            if found_root != build_root.resolve():
                raise SnapshotError("registered executable did not select its nearest configured build root")
            validate_cache_roots(found_root, cache.read_text(encoding="utf-8"))

            harness = str(ROOT / HARNESS_PATH)
            if compile_source_index(["cc", "-c", harness], harness, build_root) != 2:
                raise SnapshotError("valid compile source path did not match")
            foreign = str(temporary / "foreign" / HARNESS_PATH)
            if compile_source_index(["cc", "-c", foreign, harness], harness, build_root) is not None:
                raise SnapshotError("a matching token hid a foreign compiler input")
            mutants.append("foreign-compiler-input")
            deps = [str(ROOT / path) for path in CANDIDATE_SOURCE_PATHS]
            dependency_output = "\n".join(f"    {line}" for line in deps)
            if len(compiled_source_dependencies(dependency_output, build_root, ROOT)) != len(deps):
                raise SnapshotError("valid source dependencies did not match")
            foreign_dependencies = dependency_output.replace(harness, foreign)
            expect_rejection(
                "foreign-build-dependency",
                lambda: compiled_source_dependencies(foreign_dependencies, build_root, ROOT),
                "omits exact candidate input",
            )

            unconfigured = temporary / "unconfigured" / "tests" / executable.name
            unconfigured.parent.mkdir(parents=True)
            unconfigured.write_bytes(b"test executable")
            expect_rejection("unconfigured-build-root", lambda: nearest_cmake_cache(unconfigured),
                             "no ancestor CMakeCache.txt")

            wrong_source = temporary / "wrong-source"
            wrong_source.mkdir()
            wrong_cache = (
                f"CMAKE_HOME_DIRECTORY:INTERNAL={wrong_source.resolve()}\n"
                f"CMAKE_CACHEFILE_DIR:INTERNAL={build_root.resolve()}\n")
            expect_rejection("wrong-build-source-root",
                             lambda: validate_cache_roots(found_root, wrong_cache),
                             "source root differs from repository ROOT")

    missing = json.loads(json.dumps(snapshot))
    missing["cases"].pop()
    expect_rejection("mode-omission", lambda: validate_snapshot(missing), "matrix is incomplete")
    changed_identity = json.loads(json.dumps(snapshot))
    changed_identity["baseline_revision"] = "0" * 40
    expect_rejection("wrong-identity", lambda: validate_snapshot(changed_identity), "revision identity changed")
    physical_profile = json.loads(json.dumps(cases[2]))
    physical_profile["profile"] = "dmg"
    expect_rejection("physical-profile", lambda: compare_case(cases[2], physical_profile), "profile changed")
    changed_bus = json.loads(json.dumps(cases[0]))
    bus_row = next(row for row in changed_bus["rows"] if row["bus_access"] != 0)
    bus_row["bus_value"] ^= 1
    changed_bus["rows_digest"] = sha256(json.dumps(changed_bus["rows"], sort_keys=True,
                                                      separators=(",", ":")).encode("utf-8"))
    expect_rejection("changed-bus", lambda: validate_case(changed_bus), "wrong CPU bus result")
    for name, field in (("mode-shift", "mode"), ("stat-shift", "stat"),
                        ("hblank-shift", "hblank_edge"), ("ly-shift", "ly"),
                        ("half-dot-shift", "time_half_dots")):
        shifted = json.loads(json.dumps(cases[0]))
        shifted["rows"][0][field] = not shifted["rows"][0][field] if field == "hblank_edge" else shifted["rows"][0][field] + 1
        shifted["rows_digest"] = sha256(json.dumps(shifted["rows"], sort_keys=True,
                                                   separators=(",", ":")).encode("utf-8"))
        expect_rejection(name, lambda expected=cases[0], actual=shifted: compare_case(expected, actual),
                         f"row 0 changed fields ['{field}']")
    expect_rejection("candidate-as-baseline", lambda: resolve_commit(PHASE27_SOURCE_REVISION),
                     "baseline must resolve to")
    old_core = b"int stable(void) { return 1; }\n"
    tagged_core = (b'/* MODEL: BOTH GATE-00 basis="fixture classification" */\n'
                   b"int stable(void) { return 1; }\n")
    require_comment_only_core_successor(old_core, tagged_core, expected_comments=1)
    expect_rejection("code-token-change",
                     lambda: require_comment_only_core_successor(
                         old_core, tagged_core.replace(b"return 1", b"return 2"),
                         expected_comments=1),
                     "must add only the exact standalone MODEL comment lines")
    expect_rejection("code-token-addition",
                     lambda: require_comment_only_core_successor(
                         old_core, tagged_core + b"int injected;\n", expected_comments=1),
                     "must add only the exact standalone MODEL comment lines")
    expect_rejection("code-token-deletion",
                     lambda: require_comment_only_core_successor(
                         old_core + b"int removed;\n", tagged_core, expected_comments=1),
                     "must add only the exact standalone MODEL comment lines")
    validate_phase28_core_successor()
    command_controls()
    current_check_controls(snapshot, expect_rejection)
    if mutants != ["mode-omission", "wrong-identity", "physical-profile", "changed-bus",
                   "mode-shift", "stat-shift", "hblank-shift", "ly-shift", "half-dot-shift",
                   "candidate-as-baseline", "code-token-change", "code-token-addition",
                   "code-token-deletion",
                   "windows-source-mutation", "windows-target-mismatch",
                   "windows-foreign-compiler-input", "windows-unclosed-command",
                   "foreign-compiler-input", "foreign-build-dependency",
                   "unconfigured-build-root", "wrong-build-source-root",
                   "current-observation-drift", "dirty-candidate-source"]:
        raise SnapshotError(f"production comparator controls failed: {mutants}")
    print(f"cgb-ppu comparator self-test pass cases=3 controls={len(mutants)} accepted_controls=8")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture-base", action="store_true")
    parser.add_argument("--check-current", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--base")
    parser.add_argument("--rev")
    parser.add_argument("--test-exe")
    parser.add_argument("--output", default="build/cgb-ppu-current.json")
    args = parser.parse_args(argv)
    try:
        selected = sum((args.capture_base, args.check_current, args.check, args.self_test))
        if selected == 0:
            parser.error("select --capture-base, --check-current, --check or --self-test")
        if selected > 1:
            raise SnapshotError("select only one checker mode")
        if args.capture_base:
            if args.base is None:
                raise SnapshotError("--capture-base requires --base with the full immutable commit")
            capture_base(args.base, BASELINE_PATH if args.output == "build/cgb-ppu-current.json" else args.output)
        if args.check_current:
            if args.test_exe is None:
                raise SnapshotError("--check-current requires --test-exe")
            check_current(args.test_exe, args.output, args.rev)
        if args.check:
            if args.test_exe is None:
                raise SnapshotError("--check requires --test-exe")
            check_committed(args.rev, args.test_exe, args.output)
        if args.self_test:
            self_test()
    except SnapshotError as exc:
        print(f"cgb-ppu boundary rejected: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
