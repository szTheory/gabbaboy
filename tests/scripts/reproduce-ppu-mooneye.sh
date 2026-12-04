#!/usr/bin/env bash
# Explicit networked reproduction of the four pinned Phase 25 PPU ROMs.
set -euo pipefail

if [[ $# != 1 || ( $1 != --candidate-repeat-check && $1 != --compare && $1 != --self-test-recipe ) ]]; then
  echo "usage: $0 --candidate-repeat-check|--compare|--self-test-recipe" >&2
  exit 2
fi

repo_root=$(git rev-parse --show-toplevel)
exec python3 -I - "$repo_root" "$1" <<'PY'
from __future__ import annotations

import copy
import hashlib
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import tempfile


ROOT = pathlib.Path(sys.argv[1]).resolve(strict=True)
MODE = sys.argv[2]
FIXTURE = ROOT / "fixtures/ppu"
MANIFEST_PATH = FIXTURE / "manifest.json"
SOURCES_PATH = FIXTURE / "SOURCES.md"
SCRIPT_PATH = ROOT / "tests/scripts/reproduce-ppu-mooneye.sh"
SOURCE_CHECKER = ROOT / "tests/scripts/verify-ppu-fixtures.py"
FONT_SOURCE = ROOT / "fixtures/mooneye/font-source.c"
FONT_SOURCE_SHA256 = "5e5b21a1ff66f226e0e3d3ea1630ad4e2d16edbc9fcbb76b70a26b44c2271f52"
FONT_SHA256 = "23ba65cb93433b65e7ddcae5f8a7dd2ca232491793848644e625875c6dd6ae43"
FONT_SIZE = 2032
NOTICES_SHA256 = "6e8bd303287a95d6dc992533fe3263345fdd07939cfd36e33c991cfc2e55dd0b"
MOONEYE_REV = "31510e12eea6286d36eea060a6adde755e1067aa"
MOONEYE_TREE = "2b8c52424a49a2a7466cf631fd8992c53d0de2fa"
MOONEYE_LICENSE_SHA256 = "8a9a9fe1603b7566d56978c89a6442ae1db2dd96042fb94c20b9647c47afae88"
MOONEYE_README_SHA256 = "8873a0a68c843fc4397307d33855b532b69ed6d0f96762bd9e34128fbb81bebd"
MOONEYE_MAKEFILE_SHA256 = "58460fece8f818241566428e271e03853bdca61dd5c7b895cfec2672f3ee5bb8"
WLA_REV = "91c52b1f4ef3cc8ba3c0638f7536539579af6a9f"
WLA_TREE = "8495d61b96847950e65b1809bf9c7daaccdbd20b"
WLA_ARCHIVE_SHA256 = "24a95d77a79feeb70d1de87d66749c006e37337308ce9c00e44efac4c46ab976"
WLA_VERSION = "wla-gb 10.7; wlalink 5.22"
LEGACY_MANIFEST = FIXTURE / "history/phase25-original-nine-case-manifest.json"
MEALYBUG_REV = "70e88fb90b59d19dfbb9c3ac36c64105202bb1f4"
MEALYBUG_TREE = "a512db5fa7e09abb34046e754e989dfb928aec0e"
MEALYBUG_RIGHTS_REASON = "Selected screenshot and embedded font redistribution rights remain unresolved."
MEALYBUG_MODEL_REASON = "DMG-blob screenshot labels do not establish DMG-CPU-B applicability."
CASES = (
    ("mooneye:acceptance/ppu/intr_2_mode3_timing.s", "acceptance/ppu/intr_2_mode3_timing.s"),
    ("mooneye:acceptance/ppu/intr_2_mode0_timing.s", "acceptance/ppu/intr_2_mode0_timing.s"),
    ("mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s", "acceptance/ppu/hblank_ly_scx_timing-GS.s"),
    ("mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s", "acceptance/ppu/intr_2_mode0_timing_sprites.s"),
)
SOURCE_REFS = (
    "SOURCES.md#mooneye-intr-2-mode3-timing",
    "SOURCES.md#mooneye-intr-2-mode0-timing",
    "SOURCES.md#mooneye-hblank-ly-scx-timing-gs",
    "SOURCES.md#mooneye-intr-2-mode0-timing-sprites",
)
EXCLUDED = (
    "mealybug:m3_bgp_change", "mealybug:m3_scx_low_3_bits",
    "mealybug:m3_lcdc_tile_sel_change", "mealybug:m3_window_timing_wx_0",
    "mealybug:m3_lcdc_obj_size_change_scx",
)
HALF_DOT_CAPS = (1_123_584, 1_123_584, 11_235_840, 56_179_200)
WALL_CAP_SECONDS = 60
MAX_ROM_BYTES = 1024 * 1024
MAX_LOG_BYTES = 2 * 1024 * 1024
FETCH_TIMEOUT = 180
BUILD_TIMEOUT = 300
HEX64 = re.compile(r"^[0-9a-f]{64}$")


class Refusal(Exception):
    pass


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def regular_bytes(path: pathlib.Path, limit: int) -> bytes:
    try:
        info = path.lstat()
    except OSError as error:
        raise Refusal(f"missing input {path.relative_to(ROOT)}: {error.strerror}") from None
    if path.is_symlink() or not path.is_file() or info.st_size > limit:
        raise Refusal(f"input is not a bounded regular file: {path.relative_to(ROOT)}")
    raw = path.read_bytes()
    if len(raw) != info.st_size:
        raise Refusal(f"input changed while being read: {path.relative_to(ROOT)}")
    return raw


def parse_json(raw: bytes, label: str):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise Refusal(f"duplicate JSON key in {label}: {key}")
            result[key] = value
        return result
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                          parse_constant=lambda value: (_ for _ in ()).throw(Refusal(f"non-finite value in {label}: {value}")))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise Refusal(f"invalid {label}: {error}") from None


def output_path(source_path: str) -> str:
    return "fixtures/ppu/payloads/mooneye/" + pathlib.PurePosixPath(source_path).stem + ".gb"


def assert_digest(raw: bytes, size: int, expected_sha: str, label: str) -> None:
    if len(raw) != size or sha256(raw) != expected_sha:
        raise Refusal(f"pinned bytes differ: {label}")


def validate_metadata(manifest: dict, sources: str, notices: bytes, require_payload_state: str | None = None):
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 2:
        raise Refusal("manifest schema is not 2")
    rows = manifest.get("inventory")
    if not isinstance(rows, list) or len(rows) != 4:
        raise Refusal("active manifest must contain exactly four cases")
    if [row.get("id") if isinstance(row, dict) else None for row in rows] != [item[0] for item in CASES]:
        raise Refusal("active case IDs or ordering changed")
    excluded = manifest.get("excluded")
    if not isinstance(excluded, list) or [item.get("id") for item in excluded if isinstance(item, dict)] != list(EXCLUDED):
        raise Refusal("the five excluded Mealybug identities changed")
    expected_excluded_paths = (
        "src/ppu/m3_bgp_change.asm", "src/ppu/m3_scx_low_3_bits.asm",
        "src/ppu/m3_lcdc_tile_sel_change.asm", "src/ppu/m3_window_timing_wx_0.asm",
        "src/ppu/m3_lcdc_obj_size_change_scx.asm",
    )
    for case_id, source_path, item in zip(EXCLUDED, expected_excluded_paths, excluded):
        if item != {
            "id": case_id, "family": "mealybug", "source_path": source_path,
            "source_commit": MEALYBUG_REV, "source_tree": MEALYBUG_TREE,
            "expected_model": "DMG-CPU-B", "oracle_class": "author_emulator_image",
            "eligible": False, "executed": False,
            "rights_reason": MEALYBUG_RIGHTS_REASON, "model_reason": MEALYBUG_MODEL_REASON,
        }:
            raise Refusal("excluded Mealybug identity, pin, or refusal reason changed")
    if sha256(notices) != NOTICES_SHA256 or NOTICES_SHA256 not in sources:
        raise Refusal("pinned Mooneye/project notices changed")
    if sha256(regular_bytes(FONT_SOURCE, 4096)) != FONT_SOURCE_SHA256:
        raise Refusal("project zero-font generator changed")
    legacy = parse_json(regular_bytes(LEGACY_MANIFEST, 1024 * 1024), "preserved schema-1 manifest")
    legacy_by_id = {row.get("id"): row for row in legacy.get("inventory", []) if isinstance(row, dict)}
    states = set()
    for index, ((case_id, source_path), source_ref, case) in enumerate(zip(CASES, SOURCE_REFS, rows)):
        if (case.get("family"), case.get("source_path"), case.get("expected_model"), case.get("oracle_class")) != (
            "mooneye", source_path, "DMG-CPU-B", "author_attested_hardware_expectation"
        ):
            raise Refusal(f"fixed identity/model changed: {case_id}")
        qualification = case.get("qualification")
        if not isinstance(qualification, dict):
            raise Refusal(f"missing qualification record: {case_id}")
        source = qualification.get("source", {})
        if (source.get("commit"), source.get("tree")) != (MOONEYE_REV, MOONEYE_TREE):
            raise Refusal(f"wrong source commit/tree: {case_id}")
        if source.get("evidence_ref") != source_ref or source_ref not in sources:
            raise Refusal(f"source evidence reference changed: {case_id}")
        legacy_case = legacy_by_id.get(case_id)
        if not legacy_case:
            raise Refusal(f"active source identity is absent from preserved history: {case_id}")
        legacy_closure = {
            item["path"]: item for item in legacy_case["qualification"]["source"]["closure"]
            if item.get("path") != "common/font.bin"
        }
        rights = qualification.get("rights", {})
        if (rights.get("status"), rights.get("notice_sha256")) != ("affirmative", NOTICES_SHA256):
            raise Refusal(f"rights notice not bound: {case_id}")
        if (rights.get("evidence_ref"), rights.get("notice_ref")) != (
            "SOURCES.md#mooneye-source-license", "SOURCES.md#mooneye-notices"
        ):
            raise Refusal(f"rights evidence reference changed: {case_id}")
        model = qualification.get("model", {})
        if model.get("status") != "affirmative" or model.get("expected_model") != "DMG-CPU-B":
            raise Refusal(f"model record changed: {case_id}")
        if (model.get("evidence_ref"), model.get("claim")) != (
            "SOURCES.md#mooneye-model",
            "Mooneye source headers report DMG pass; the README names a DMG-CPU-B test unit, not an individual per-case hardware log."
        ):
            raise Refusal(f"model evidence reference/claim changed: {case_id}")
        tool = qualification.get("tool", {})
        if (tool.get("name"), tool.get("revision"), tool.get("tree"), tool.get("archive_sha256"), tool.get("version")) != (
            "WLA-DX", WLA_REV, WLA_TREE, WLA_ARCHIVE_SHA256, WLA_VERSION
        ):
            raise Refusal(f"wrong WLA-DX pin/version: {case_id}")
        if tool.get("patches") != [] or tool.get("flags") != ["-I <suite>/common", "-o <object>", "-nS", "-d", "-S"]:
            raise Refusal(f"WLA-DX build flags or patches changed: {case_id}")
        expected_command = "wla-gb -I <suite>/common -o <object> <source>; wlalink -nS -d -S <link-file> <rom>"
        if tool.get("command") != expected_command:
            raise Refusal(f"WLA-DX command changed: {case_id}")
        if tool.get("source_ref") != "SOURCES.md#mooneye-builder":
            raise Refusal(f"WLA-DX evidence reference changed: {case_id}")
        protocol = qualification.get("protocol", {})
        if protocol.get("boot_path") != "GabbaBoy DMG-CPU-B software profile; start at cartridge entry 0x0100; not measured hardware power-on.":
            raise Refusal(f"software launch profile changed: {case_id}")
        if protocol.get("capture_protocol") != "Start at 0x0100, follow the guest's PPU synchronization, and inspect registers at the first LD B,B marker before its report loop.":
            raise Refusal(f"software marker protocol changed: {case_id}")
        if protocol.get("result_signature") != "Pass: B,C,D,E,H,L = 3,5,8,13,21,34; fail: B,C,D,E,H,L = six 0x42 bytes.":
            raise Refusal(f"register signature changed: {case_id}")
        budget = qualification.get("budget", {})
        if budget.get("max_half_dots") != HALF_DOT_CAPS[index] or budget.get("wall_timeout_seconds") != WALL_CAP_SECONDS:
            raise Refusal(f"software execution cap changed: {case_id}")
        closure = source.get("closure")
        if not isinstance(closure, list):
            raise Refusal(f"source closure is missing: {case_id}")
        expected_root = source_path
        entries = {entry.get("path"): entry for entry in closure if isinstance(entry, dict)}
        if expected_root not in entries or "common/font.bin" not in entries:
            raise Refusal(f"source closure omits root or generated font: {case_id}")
        generator = entries.get("fixtures/mooneye/font-source.c")
        if not generator or (generator.get("size_bytes"), generator.get("sha256")) != (873, FONT_SOURCE_SHA256):
            raise Refusal(f"zero-font generator is not closure-bound: {case_id}")
        generated_font = entries["common/font.bin"]
        if ((generated_font.get("size_bytes"), generated_font.get("sha256"), generated_font.get("notice_ref")) !=
                (FONT_SIZE, FONT_SHA256, "SOURCES.md#mooneye-font-replacement")):
            raise Refusal(f"zero-font asset is not closure-bound: {case_id}")
        if ((generator.get("notice_ref"), entries[source_path].get("notice_ref")) !=
                ("SOURCES.md#mooneye-font-replacement", "SOURCES.md#mooneye-source-license")):
            raise Refusal(f"source notice references changed: {case_id}")
        current_closure = {
            entry["path"]: entry for entry in closure
            if entry["path"] != "common/font.bin"
        }
        if current_closure != legacy_closure:
            differing = sorted(set(current_closure) | set(legacy_closure))
            first = next((path for path in differing if current_closure.get(path) != legacy_closure.get(path)), "unknown")
            raise Refusal(f"source/helper closure differs from preserved history: {case_id}:{first}")
        for entry in closure:
            if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                raise Refusal(f"invalid closure entry: {case_id}")
            relative = pathlib.PurePosixPath(entry["path"])
            if (relative.is_absolute() or "\\" in entry["path"] or
                    any(part in ("", ".", "..") for part in relative.parts) or
                    str(relative) != entry["path"]):
                raise Refusal(f"unsafe closure path: {case_id}")
            if not isinstance(entry.get("size_bytes"), int) or entry["size_bytes"] <= 0:
                raise Refusal(f"invalid closure file size: {case_id}")
            if not isinstance(entry.get("sha256"), str) or not HEX64.fullmatch(entry["sha256"]):
                raise Refusal(f"invalid closure file digest: {case_id}")
            if entry["path"] not in ("common/font.bin", "fixtures/mooneye/font-source.c") and entry.get("notice_ref") != "SOURCES.md#mooneye-source-license":
                raise Refusal(f"source file notice reference changed: {case_id}:{entry['path']}")
        eligibility = case.get("eligibility", {})
        payload = qualification.get("payload", {})
        states.add((eligibility.get("status"), payload.get("status")))
        if require_payload_state == "pending":
            if eligibility != {"status": "ineligible", "reason": "ROM output bytes are pending two clean reproduction builds."}:
                raise Refusal(f"payload already changed before repeat build: {case_id}")
            if payload.get("status") != "pending" or any(payload.get(key) is not None for key in (
                "rom_path", "rom_size_bytes", "rom_sha256", "reference_path", "reference_size_bytes", "reference_sha256"
            )):
                raise Refusal(f"pending payload metadata is not empty: {case_id}")
        elif require_payload_state == "admitted":
            if eligibility.get("status") != "eligible" or payload.get("status") != "admitted":
                raise Refusal(f"payload admission is incomplete: {case_id}")
            if any(payload.get(key) is not None for key in ("reference_path", "reference_size_bytes", "reference_sha256")):
                raise Refusal(f"Mooneye row contains an image reference: {case_id}")
        elif require_payload_state is None:
            if (eligibility.get("status"), payload.get("status")) not in (
                ("ineligible", "pending"), ("eligible", "admitted")
            ):
                raise Refusal(f"inconsistent payload state: {case_id}")
    if len(states) != 1:
        raise Refusal("the four rows do not share one consistent payload state")
    return rows


def run_bounded(argv, cwd: pathlib.Path, log: pathlib.Path, timeout: int, env: dict | None = None):
    merged_env = os.environ.copy()
    merged_env["GIT_TERMINAL_PROMPT"] = "0"
    if env:
        merged_env.update(env)
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("wb") as output:
        process = subprocess.Popen(argv, cwd=cwd, env=merged_env, stdout=output,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            raise Refusal(f"command exceeded {timeout}s and its process group was stopped: {argv[0]}") from None
    if log.stat().st_size > MAX_LOG_BYTES:
        raise Refusal(f"bounded command log exceeds {MAX_LOG_BYTES} bytes: {argv[0]}")
    if code:
        detail = log.read_bytes()[-4096:].decode("utf-8", "replace")
        raise Refusal(f"command failed ({code}): {argv[0]}\n{detail}")


def capture(argv, cwd: pathlib.Path, timeout: int = 10, limit: int = 16 * 1024 * 1024) -> bytes:
    try:
        result = subprocess.run(argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        raise Refusal(f"command timed out: {argv[0]}") from None
    if len(result.stdout) > limit or len(result.stderr) > 4096:
        raise Refusal(f"command output exceeded its bound: {argv[0]}")
    if result.returncode:
        detail = result.stderr[-2048:].decode("utf-8", "replace")
        raise Refusal(f"command failed ({result.returncode}): {argv[0]} {detail}")
    return result.stdout


def fetch_repo(name: str, url: str, revision: str, tree: str, work: pathlib.Path) -> pathlib.Path:
    git_dir = work / f"{name}.git"
    run_bounded(["git", "init", "--quiet", str(git_dir)], work, work / f"{name}-init.log", 30)
    run_bounded(["git", "-C", str(git_dir), "remote", "add", "origin", url], work,
                work / f"{name}-remote.log", 30)
    run_bounded(["git", "-C", str(git_dir), "-c", "http.lowSpeedLimit=1000", "-c",
                 "http.lowSpeedTime=30", "fetch", "--quiet", "--no-tags", "--depth=1",
                 "origin", revision], work, work / f"{name}-fetch.log", FETCH_TIMEOUT)
    actual_commit = capture(["git", "-C", str(git_dir), "rev-parse", "FETCH_HEAD"], work).decode().strip()
    actual_tree = capture(["git", "-C", str(git_dir), "rev-parse", "FETCH_HEAD^{tree}"], work).decode().strip()
    if actual_commit != revision or actual_tree != tree:
        raise Refusal(f"{name} source commit/tree pin mismatch")
    return git_dir


def blob_at(git_dir: pathlib.Path, rel: str) -> bytes:
    listing = capture(["git", "-C", str(git_dir), "ls-tree", "-z", "FETCH_HEAD", "--", rel], git_dir.parent)
    records = [record for record in listing.split(b"\0") if record]
    if len(records) != 1:
        raise Refusal(f"pinned source file is absent or ambiguous: {rel}")
    try:
        meta, path = records[0].split(b"\t", 1)
        mode, kind, object_id = meta.decode("ascii").split(" ")
    except (ValueError, UnicodeDecodeError):
        raise Refusal(f"invalid Git source record: {rel}") from None
    if path.decode("utf-8") != rel or mode not in ("100644", "100755") or kind != "blob":
        raise Refusal(f"source path is not a regular file: {rel}")
    return capture(["git", "-C", str(git_dir), "cat-file", "blob", object_id], git_dir.parent)


def write_source_file(root: pathlib.Path, rel: str, raw: bytes) -> pathlib.Path:
    path = root.joinpath(*pathlib.PurePosixPath(rel).parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return path


def fetch_and_prepare(manifest: dict, rows: list, work: pathlib.Path):
    tool = fetch_repo("wla-dx", "https://github.com/vhelin/wla-dx.git", WLA_REV, WLA_TREE, work)
    archive = work / "wla-dx-source.tar"
    run_bounded(["git", "-C", str(tool), "archive", "--output", str(archive), "FETCH_HEAD"],
                work, work / "wla-archive.log", 30)
    assert_digest(archive.read_bytes(), archive.stat().st_size, WLA_ARCHIVE_SHA256, "WLA-DX source archive")
    wla_source = work / "wla-dx-source"
    wla_source.mkdir()
    run_bounded(["tar", "-xf", str(archive), "-C", str(wla_source)], work,
                work / "wla-extract.log", 30)

    suite = fetch_repo("mooneye", "https://github.com/Gekkio/mooneye-test-suite.git",
                       MOONEYE_REV, MOONEYE_TREE, work)
    for path, expected_sha in (
        ("LICENSE", MOONEYE_LICENSE_SHA256),
        ("README.markdown", MOONEYE_README_SHA256),
        ("Makefile", MOONEYE_MAKEFILE_SHA256),
    ):
        raw = blob_at(suite, path)
        if sha256(raw) != expected_sha:
            raise Refusal(f"pinned Mooneye provenance file changed: {path}")

    suite_source = work / "mooneye-source"
    for case, (case_id, source_rel) in zip(rows, CASES):
        closure = case["qualification"]["source"]["closure"]
        for entry in closure:
            rel = entry["path"]
            if rel in ("common/font.bin", FONT_SOURCE.as_posix().removeprefix(ROOT.as_posix() + "/")):
                continue
            if rel == "fixtures/mooneye/FONT-LICENSE.txt":
                continue
            if rel.startswith("fixtures/"):
                continue
            if rel == "common/font.bin":
                continue
            raw = blob_at(suite, rel)
            assert_digest(raw, entry["size_bytes"], entry["sha256"], f"{case_id}:{rel}")
            write_source_file(suite_source, rel, raw)
        if not (suite_source / source_rel).is_file():
            raise Refusal(f"selected Mooneye root was not extracted: {source_rel}")

    font_binary = work / "font-source"
    run_bounded(["cc", "-std=c17", "-O2", str(FONT_SOURCE), "-o", str(font_binary)],
                ROOT, work / "font-compile.log", 30)
    common = suite_source / "common"
    common.mkdir(parents=True, exist_ok=True)
    generated_font = common / "font.bin"
    run_bounded([str(font_binary), str(generated_font)], ROOT, work / "font-generate.log", 30)
    assert_digest(generated_font.read_bytes(), FONT_SIZE, FONT_SHA256, "project zero-font output")

    build = work / "wla-dx-build"
    install = work / "wla-dx-install"
    run_bounded(["cmake", "-S", str(wla_source), "-B", str(build), "-DCMAKE_BUILD_TYPE=Release",
                 f"-DCMAKE_INSTALL_PREFIX={install}"], work, work / "cmake-configure.log", BUILD_TIMEOUT)
    run_bounded(["cmake", "--build", str(build), "--config", "Release", "--target", "wla-gb",
                 "wlalink", "-j4"], work, work / "cmake-build.log", BUILD_TIMEOUT)
    assembler = build / "binaries/wla-gb"
    linker = build / "binaries/wlalink"
    if not assembler.is_file() or not linker.is_file():
        raise Refusal("pinned WLA-DX build did not produce both required executables")
    return suite, suite_source, assembler, linker


def tool_version(executable: pathlib.Path, label: str, work: pathlib.Path) -> str:
    log = work / f"{label}-version.log"
    process = subprocess.run([str(executable)], cwd=ROOT, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, timeout=10, check=False)
    if len(process.stdout) > 4096:
        raise Refusal(f"{label} version output exceeded 4096 bytes")
    log.write_bytes(process.stdout)
    lines = process.stdout.decode("utf-8", "replace").splitlines()
    version = next((line.strip() for line in lines if "$VER:" in line), "")
    if not version:
        raise Refusal(f"{label} did not report its version")
    return version


def build_set(suite_source: pathlib.Path, assembler: pathlib.Path, linker: pathlib.Path,
              destination: pathlib.Path, rows: list):
    outputs = {}
    common = suite_source / "common"
    for (case_id, source_rel), case in zip(CASES, rows):
        name = pathlib.PurePosixPath(source_rel).stem
        case_dir = destination / name
        case_dir.mkdir(parents=True)
        source = suite_source / source_rel
        obj = case_dir / f"{name}.o"
        link_file = case_dir / f"{name}.link"
        rom = case_dir / f"{name}.gb"
        run_bounded([str(assembler), "-I", str(common), "-o", str(obj), str(source)],
                    ROOT, case_dir / "assembler.log", 30)
        link_file.write_text(f"[objects]\n{obj}\n", encoding="utf-8")
        run_bounded([str(linker), "-nS", "-d", "-S", str(link_file), str(rom)],
                    ROOT, case_dir / "linker.log", 30)
        raw = rom.read_bytes()
        if not raw or len(raw) > MAX_ROM_BYTES:
            raise Refusal(f"ROM output size is invalid: {case_id}")
        outputs[case_id] = raw
    return outputs


def compare_repeat_outputs(first: dict[str, bytes], second: dict[str, bytes]) -> dict[str, dict]:
    if list(first) != [item[0] for item in CASES] or list(second) != [item[0] for item in CASES]:
        raise Refusal("repeat outputs do not contain the exact four active IDs in order")
    compared = {}
    for case_id, _ in CASES:
        a, b = first[case_id], second[case_id]
        if a != b:
            offset = next((index for index, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            raise Refusal(f"repeat builds differ for {case_id} at byte {offset}")
        if not a or len(a) > MAX_ROM_BYTES:
            raise Refusal(f"repeat output size is invalid: {case_id}")
        compared[case_id] = {"size_bytes": len(a), "sha256": sha256(a)}
    return compared


def compare_to_payload(rows: list, outputs: dict[str, bytes]) -> None:
    for (case_id, source_rel), case in zip(CASES, rows):
        payload = case["qualification"]["payload"]
        if payload.get("status") != "admitted" or payload.get("rom_path") != output_path(source_rel):
            raise Refusal(f"payload is not bound to the fixed ROM path: {case_id}")
        raw = outputs[case_id]
        try:
            expected_sha = payload["rom_sha256"]
            expected_size = payload["rom_size_bytes"]
        except KeyError:
            raise Refusal(f"payload digest/size missing: {case_id}") from None
        if len(raw) != expected_size or sha256(raw) != expected_sha:
            raise Refusal(f"rebuilt ROM differs from the recorded bytes: {case_id}")
        canonical = ROOT.joinpath(*pathlib.PurePosixPath(payload["rom_path"]).parts)
        canonical_bytes = regular_bytes(canonical, MAX_ROM_BYTES)
        if canonical_bytes != raw:
            raise Refusal(f"checked-in ROM differs from the rebuilt output: {case_id}")


def recipe_evidence(manifest: dict, rows: list) -> str:
    script_sha = sha256(regular_bytes(SCRIPT_PATH, 256 * 1024))
    lines = [
        "## Phase 25 repeat-build record",
        "",
        f"The dedicated reproduction script has SHA-256 `{script_sha}`. The suite source is Mooneye commit `{MOONEYE_REV}` (tree `{MOONEYE_TREE}`); the builder is WLA-DX commit `{WLA_REV}` (tree `{WLA_TREE}`, Git archive SHA-256 `{WLA_ARCHIVE_SHA256}`). WLA-DX is built from that source with CMake Release and `-j4`; no source patch is applied. The recorded versions are `{WLA_VERSION}`.",
        "",
        "The script checks every selected root/helper closure byte against the manifest before assembly. It extracts only the four selected roots and their listed helpers from the pinned Mooneye Git objects; it does not extract the upstream font. It compiles `fixtures/mooneye/font-source.c` with `cc -std=c17 -O2` and generates exactly 2,032 zero bytes for `common/font.bin`, preserving the include length and ROM layout without glyph data.",
        "",
        "Each ROM is assembled with `wla-gb -I <suite>/common -o <object> <source>` and linked with `wlalink -nS -d -S <link-file> <rom>`. Two fresh output directories produced byte-identical ROMs for all four cases. The recipe checks the SHA-256 and size again during `--compare`; it performs no ordinary-input edits in that mode.",
        "",
        "| Active ID | Checked-in ROM | Bytes | SHA-256 |",
        "|---|---|---:|---|",
    ]
    for (case_id, source_rel), case in zip(CASES, rows):
        payload = case["qualification"]["payload"]
        lines.append(f"| `{case_id}` | `{payload['rom_path']}` | {payload['rom_size_bytes']} | `{payload['rom_sha256']}` |")
    return "\n".join(lines) + "\n"


def atomic_update(updates: dict[pathlib.Path, bytes]):
    staged = {}
    old = {}
    replaced = []
    try:
        for target, data in updates.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() and (target.is_symlink() or not target.is_file()):
                raise Refusal(f"refusing to replace non-regular output: {target}")
            old[target] = target.read_bytes() if target.exists() else None
            fd, name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
            staged[target] = pathlib.Path(name)
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        for target, temporary in staged.items():
            os.replace(temporary, target)
            replaced.append(target)
    except Exception:
        for target in reversed(replaced):
            previous = old[target]
            if previous is None:
                target.unlink(missing_ok=True)
            else:
                fd, name = tempfile.mkstemp(prefix=f".{target.name}.rollback.", dir=target.parent)
                with os.fdopen(fd, "wb") as stream:
                    stream.write(previous)
                os.replace(name, target)
        raise
    finally:
        for temporary in staged.values():
            temporary.unlink(missing_ok=True)


def qualify_payloads(manifest: dict, rows: list, outputs: dict[str, bytes], comparisons: dict[str, dict]):
    next_manifest = copy.deepcopy(manifest)
    new_rows = next_manifest["inventory"]
    updates = {}
    for index, ((case_id, source_rel), case) in enumerate(zip(CASES, new_rows)):
        raw = outputs[case_id]
        rel = output_path(source_rel)
        destination = ROOT.joinpath(*pathlib.PurePosixPath(rel).parts)
        digest = comparisons[case_id]
        case["eligibility"] = {
            "status": "eligible",
            "reason": "The source-qualified ROM was built twice with identical bytes and its exact output digest is recorded.",
        }
        case["qualification"]["payload"] = {
            "status": "admitted", "rom_path": rel, "rom_size_bytes": len(raw),
            "rom_sha256": digest["sha256"], "reference_path": None,
            "reference_size_bytes": None, "reference_sha256": None,
        }
        updates[destination] = raw
    sources_raw = regular_bytes(SOURCES_PATH, 256 * 1024)
    sources = sources_raw.decode("utf-8", "strict")
    evidence = recipe_evidence(next_manifest, next_manifest["inventory"])
    if "## Phase 25 repeat-build record" in sources:
        raise Refusal("repeat-build evidence already exists while payloads were pending")
    updates[SOURCES_PATH] = (sources.rstrip() + "\n\n" + evidence).encode("utf-8")
    updates[MANIFEST_PATH] = (json.dumps(next_manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    atomic_update(updates)


def source_gate_before_fetch():
    head = capture(["git", "rev-parse", "HEAD"], ROOT).decode("ascii").strip()
    if not re.fullmatch(r"[0-9a-f]{40}", head):
        raise Refusal("current source-gate revision is not a full commit SHA")
    result = subprocess.run([sys.executable, "-I", str(SOURCE_CHECKER), "--check-source", "--rev", head],
                            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            timeout=30, check=False)
    if len(result.stdout) > 64 * 1024:
        raise Refusal("source-gate output exceeded 64 KiB")
    print(result.stdout.decode("utf-8", "replace").rstrip())
    if result.returncode:
        raise Refusal("committed source gate refused; no source fetch or build was started")


def self_test(manifest: dict, rows: list, sources: str, notices: bytes):
    validate_metadata(manifest, sources, notices)
    wrong_pin = copy.deepcopy(manifest)
    wrong_pin["inventory"][0]["qualification"]["tool"]["revision"] = "0" * 40
    try:
        validate_metadata(wrong_pin, sources, notices)
    except Refusal:
        pass
    else:
        raise Refusal("self-test accepted a mutated tool pin")
    entry = rows[0]["qualification"]["source"]["closure"][0]
    original = b"pinned bytes"
    try:
        assert_digest(original + b"!", len(original), "0" * 64, entry["path"])
    except Refusal:
        pass
    else:
        raise Refusal("self-test accepted altered closure bytes")
    good = {case_id: f"repeat {case_id}".encode() for case_id, _ in CASES}
    compare_repeat_outputs(good, dict(good))
    bad = dict(good)
    bad[CASES[2][0]] += b"altered"
    try:
        compare_repeat_outputs(good, bad)
    except Refusal:
        pass
    else:
        raise Refusal("self-test accepted unequal repeat output")
    print("PASS: pinned recipe controls reject a wrong tool pin, altered source bytes, and unequal repeat ROMs")


def load_inputs():
    manifest_raw = regular_bytes(MANIFEST_PATH, 1024 * 1024)
    sources_raw = regular_bytes(SOURCES_PATH, 256 * 1024)
    notices = regular_bytes(FIXTURE / "NOTICES.txt", 16 * 1024)
    manifest = parse_json(manifest_raw, "PPU manifest")
    sources = sources_raw.decode("utf-8", "strict")
    return manifest, sources, notices


def execute():
    if ROOT != pathlib.Path(os.getcwd()).resolve() and not (ROOT / "AGENTS.md").is_file():
        raise Refusal("repository root could not be confirmed")
    manifest, sources, notices = load_inputs()
    rows = validate_metadata(manifest, sources, notices)
    if MODE == "--self-test-recipe":
        self_test(manifest, rows, sources, notices)
        return

    pending = all((case["eligibility"]["status"], case["qualification"]["payload"]["status"]) == ("ineligible", "pending") for case in rows)
    admitted = all((case["eligibility"]["status"], case["qualification"]["payload"]["status"]) == ("eligible", "admitted") for case in rows)
    if MODE == "--candidate-repeat-check" and not (pending or admitted):
        raise Refusal("candidate repeat check requires four pending rows or four complete admitted rows")
    if MODE == "--compare" and not admitted:
        raise Refusal("--compare requires all four previously admitted ROM records")
    if MODE == "--candidate-repeat-check" and pending:
        source_gate_before_fetch()
    else:
        expected = recipe_evidence(manifest, rows)
        if expected not in sources:
            raise Refusal("durable repeat-build record does not match the manifest and script")

    work = pathlib.Path(tempfile.mkdtemp(prefix="gabbaboy-gb25-25-02-", dir=os.environ.get("TMPDIR", "/tmp")))
    try:
        suite, suite_source, assembler, linker = fetch_and_prepare(manifest, rows, work)
        assembler_version = tool_version(assembler, "assembler", work)
        linker_version = tool_version(linker, "linker", work)
        if "wla-gb 10.7 (28.6.2026)" not in assembler_version or "wlalink 5.22 (28.6.2026)" not in linker_version:
            raise Refusal("pinned WLA-DX executables reported unexpected versions")
        if MODE == "--candidate-repeat-check":
            first = build_set(suite_source, assembler, linker, work / "repeat-1", rows)
            second = build_set(suite_source, assembler, linker, work / "repeat-2", rows)
            compared = compare_repeat_outputs(first, second)
            if admitted:
                compare_to_payload(rows, first)
                compare_to_payload(rows, second)
                print("PASS: two fresh pinned builds match all four checked-in ROMs byte-for-byte")
            else:
                qualify_payloads(manifest, rows, first, compared)
                print("PASS: two fresh pinned builds were identical; four exact ROMs and hashes are now bound")
        else:
            rebuilt = build_set(suite_source, assembler, linker, work / "compare", rows)
            compare_to_payload(rows, rebuilt)
            print("PASS: pinned rebuild matches all four checked-in ROMs and recorded SHA-256 values")
    finally:
        shutil.rmtree(work, ignore_errors=False)


try:
    execute()
except (Refusal, OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
    print(f"REJECT: {str(error)[:2048]}", file=sys.stderr)
    raise SystemExit(1)
PY
