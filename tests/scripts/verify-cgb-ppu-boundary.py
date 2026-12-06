#!/usr/bin/env python3
"""Capture and validate a source-pinned CGB shared-boundary software trace."""

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile


ROOT = pathlib.Path(__file__).resolve().parents[2]
BASELINE_REVISION = "cd722b8e9b8fccdef1e4e196f0ceef12b020abbd"
BASELINE_PATH = "tests/data/cgb-ppu-baseline.json"
HARNESS_PATH = "tests/test_cgb_ppu_boundary.c"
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
    full = run(["git", "rev-parse", "--verify", f"{revision}^{{commit}}"])
    resolved = full.stdout.strip()
    if resolved != BASELINE_REVISION:
        raise SnapshotError(f"baseline must resolve to {BASELINE_REVISION}, got {resolved}")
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
                  "guest_sha256", "frame_digest", "rows_digest"):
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
    missing = json.loads(json.dumps(snapshot))
    missing["cases"][0]["rows"].pop()
    try:
        validate_snapshot(missing)
    except SnapshotError:
        mutants.append("missing-row")
    changed_identity = json.loads(json.dumps(snapshot))
    changed_identity["baseline_revision"] = "0" * 40
    try:
        validate_snapshot(changed_identity)
    except SnapshotError:
        mutants.append("wrong-identity")
    changed_bus = json.loads(json.dumps(cases[0]))
    bus_row = next(row for row in changed_bus["rows"] if row["bus_access"] != 0)
    bus_row["bus_value"] ^= 1
    changed_bus["rows_digest"] = sha256(json.dumps(changed_bus["rows"], sort_keys=True,
                                                      separators=(",", ":")).encode("utf-8"))
    try:
        validate_case(changed_bus)
    except SnapshotError:
        mutants.append("changed-bus")
    shifted = json.loads(json.dumps(cases[0]))
    shifted["rows"][0]["time_half_dots"] += 1
    shifted["rows_digest"] = sha256(json.dumps(shifted["rows"], sort_keys=True,
                                               separators=(",", ":")).encode("utf-8"))
    try:
        compare_case(cases[0], shifted)
    except SnapshotError:
        mutants.append("half-dot-shift")
    if mutants != ["missing-row", "wrong-identity", "changed-bus", "half-dot-shift"]:
        raise SnapshotError(f"production comparator controls failed: {mutants}")
    print("cgb-ppu baseline self-test pass cases=3 controls=4 accepted_controls=1")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture-base", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--base")
    parser.add_argument("--output", default=BASELINE_PATH)
    args = parser.parse_args(argv)
    try:
        if args.capture_base:
            if args.base is None:
                raise SnapshotError("--capture-base requires --base with the full immutable commit")
            capture_base(args.base, args.output)
        if args.self_test:
            self_test()
        if not args.capture_base and not args.self_test:
            parser.error("select --capture-base or --self-test")
    except SnapshotError as exc:
        print(f"cgb-ppu boundary rejected: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
