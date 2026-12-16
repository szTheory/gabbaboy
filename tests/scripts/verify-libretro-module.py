#!/usr/bin/env python3
"""Statically qualify the Linux x86-64 libretro module before an optional load probe."""
from __future__ import annotations

import argparse
import ctypes
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys


MAX_MODULE_BYTES = 256 * 1024 * 1024
MAX_INFO_BYTES = 256 * 1024
GLIBC_FLOOR = (2, 35)
EXPECTED_INFO = {
    "display_name": "Nintendo - Game Boy / Color (GabbaBoy)",
    "corename": "GabbaBoy",
    "supported_extensions": "gb|gbc|dmg|cgb",
    "systemname": "Game Boy / Game Boy Color",
    "manufacturer": "Nintendo",
    "categories": "Emulator",
    "license": "MIT",
    "supports_no_game": "false",
    "database": "Nintendo - Game Boy|Nintendo - Game Boy Color",
    "savestate": "true",
    "savestate_features": "serialized",
    "cheats": "false",
    "firmware_count": "0",
}
EXPECTED_EXPORTS = frozenset({
    "retro_api_version",
    "retro_cheat_reset",
    "retro_cheat_set",
    "retro_deinit",
    "retro_get_memory_data",
    "retro_get_memory_size",
    "retro_get_region",
    "retro_get_system_av_info",
    "retro_get_system_info",
    "retro_init",
    "retro_load_game",
    "retro_load_game_special",
    "retro_reset",
    "retro_run",
    "retro_serialize",
    "retro_serialize_size",
    "retro_set_audio_sample",
    "retro_set_audio_sample_batch",
    "retro_set_controller_port_device",
    "retro_set_environment",
    "retro_set_input_poll",
    "retro_set_input_state",
    "retro_set_video_refresh",
    "retro_unload_game",
    "retro_unserialize",
})
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+\Z")


class Reject(Exception):
    """A module or metadata contract was not met."""


def run_tool(argv: list[str]) -> str:
    try:
        result = subprocess.run(argv, capture_output=True, text=True, check=False, timeout=10)
    except FileNotFoundError as error:
        raise Reject(f"required inspection tool is unavailable: {argv[0]}") from error
    except subprocess.TimeoutExpired as error:
        raise Reject(f"inspection command timed out: {argv[0]}") from error
    if result.returncode != 0:
        detail = result.stderr.strip()[:400]
        raise Reject(f"inspection command failed ({argv[0]}): {detail}")
    return result.stdout


def read_regular_file(path: Path, maximum: int) -> bytes:
    try:
        if path.is_symlink():
            raise Reject(f"refusing symlink input: {path}")
        metadata = path.stat()
        if not stat.S_ISREG(metadata.st_mode):
            raise Reject(f"input is not a regular file: {path}")
        if metadata.st_size <= 0 or metadata.st_size > maximum:
            raise Reject(f"input size is outside 1..{maximum} bytes: {path}")
        with path.open("rb") as stream:
            data = stream.read(maximum + 1)
        if len(data) != metadata.st_size:
            raise Reject(f"input size changed during inspection: {path}")
        return data
    except OSError as error:
        raise Reject(f"cannot read input {path}: {error.strerror}") from error


def check_elf_header(data: bytes) -> None:
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise Reject("input is not a complete ELF file")
    if data[4] != 2:
        raise Reject("module must be ELF64")
    if data[5] != 1:
        raise Reject("module must be little-endian ELF")
    if data[6] != 1:
        raise Reject("module has an unsupported ELF identification version")
    elf_type, machine = struct.unpack_from("<HH", data, 16)
    if elf_type != 3:
        raise Reject("input is not a loadable ELF shared object (ET_DYN)")
    if machine != 62:
        raise Reject("module architecture is not x86-64")


def parse_info(data: bytes) -> dict[str, str]:
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise Reject("core info is not valid UTF-8") from error
    fields: dict[str, str] = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = re.fullmatch(r"([a-z][a-z0-9_]*)\s*=\s*(?:\"([^\"]*)\"|([0-9]+))", stripped)
        if match is None:
            raise Reject(f"malformed core info entry on line {line_number}")
        key = match.group(1)
        if key in fields:
            raise Reject(f"duplicate core info key: {key}")
        fields[key] = match.group(2) if match.group(2) is not None else match.group(3)
    expected_keys = set(EXPECTED_INFO) | {"display_version"}
    if set(fields) != expected_keys:
        missing = sorted(expected_keys - set(fields))
        extra = sorted(set(fields) - expected_keys)
        raise Reject(f"core info keys differ (missing={missing}, extra={extra})")
    for key, expected in EXPECTED_INFO.items():
        if fields[key] != expected:
            raise Reject(f"core info {key} must remain {expected!r}")
    if VERSION.fullmatch(fields["display_version"]) is None:
        raise Reject("core info display_version must be a numeric X.Y.Z version")
    return fields


def check_exports(dynamic_symbols: str) -> None:
    exported: set[str] = set()
    for line in dynamic_symbols.splitlines():
        match = re.match(
            r"\s*\d+:\s+\S+\s+\d+\s+(\w+)\s+(\w+)\s+(\w+)\s+(\S+)\s*(.*?)\s*$",
            line,
        )
        if match is None:
            continue
        symbol_type, binding, visibility, section, name = match.groups()
        if section == "UND" or binding not in {"GLOBAL", "WEAK", "UNIQUE"}:
            continue
        if visibility not in {"DEFAULT", "PROTECTED"}:
            continue
        if symbol_type != "FUNC" or not name:
            raise Reject(f"unexpected exported symbol kind: {symbol_type} {name}")
        exported.add(name)
    if exported != EXPECTED_EXPORTS:
        missing = sorted(EXPECTED_EXPORTS - exported)
        unexpected = sorted(exported - EXPECTED_EXPORTS)
        raise Reject(f"dynamic exports differ from the 25-entry libretro ABI (missing={missing}, unexpected={unexpected})")


def check_glibc_floor(dynamic_symbols: str) -> None:
    if "GLIBC_PRIVATE" in dynamic_symbols:
        raise Reject("module imports a private glibc symbol")
    versions = [tuple(int(component) for component in match.split("."))
                for match in re.findall(r"@GLIBC_([0-9]+(?:\.[0-9]+)+)", dynamic_symbols)]
    if not versions:
        raise Reject("module has no versioned glibc imports to qualify")
    required = max(versions)
    if required > GLIBC_FLOOR:
        dotted = ".".join(str(part) for part in required)
        raise Reject(f"module requires GLIBC_{dotted}; the maximum supported ABI is GLIBC_2.35")


def check_module(path: Path) -> str:
    data = read_regular_file(path, MAX_MODULE_BYTES)
    check_elf_header(data)
    absolute = str(path.resolve(strict=True))
    program_headers = run_tool(["readelf", "--wide", "--program-headers", absolute])
    stack_lines = re.findall(r"(?m)^\s*GNU_STACK\b([^\n]*)$", program_headers)
    if len(stack_lines) != 1:
        raise Reject("ELF must contain exactly one GNU_STACK program header")
    stack_tail = stack_lines[0]
    stack_flags = re.search(r"\s(RWE|RW|RE|R)\s+0x[0-9a-fA-F]+\s*$", stack_tail)
    if stack_flags is None or "E" in stack_flags.group(1):
        raise Reject("ELF stack is executable or its GNU_STACK flags are malformed")
    if len(re.findall(r"(?m)^\s*GNU_RELRO\b", program_headers)) != 1:
        raise Reject("ELF must contain exactly one GNU_RELRO program header")

    dynamic = run_tool(["readelf", "--wide", "--dynamic", absolute])
    if not re.search(r"\(BIND_NOW\)|\(FLAGS\).*\bBIND_NOW\b|\(FLAGS_1\).*\bNOW\b", dynamic):
        raise Reject("ELF does not enable immediate binding (NOW)")
    needed = re.findall(r"\(NEEDED\)\s+Shared library: \[([^\]]+)\]", dynamic)
    if not needed or set(needed) != {"libc.so.6"}:
        raise Reject(f"module runtime dependencies must be only libc.so.6; found {needed}")

    symbols = run_tool(["readelf", "--wide", "--dyn-syms", absolute])
    check_exports(symbols)
    check_glibc_floor(symbols)
    return symbols


def check_runtime_metadata(info: dict[str, str], name: str, version: str, extensions: str,
                           need_fullpath: bool, block_extract: bool) -> None:
    if name != info["corename"]:
        raise Reject("loaded core name does not match the configured .info")
    if version != info["display_version"]:
        raise Reject("loaded library_version does not match the configured .info display_version")
    if extensions != info["supported_extensions"]:
        raise Reject("loaded extensions do not match the configured .info")
    if need_fullpath:
        raise Reject("loaded module need_fullpath must allow the frontend to supply ROM bytes")
    if block_extract:
        raise Reject("loaded module block_extract must allow frontend archive extraction")


def verify_runtime_info(module_path: Path, info: dict[str, str]) -> None:
    class RetroSystemInfo(ctypes.Structure):
        _fields_ = [
            ("library_name", ctypes.c_char_p),
            ("library_version", ctypes.c_char_p),
            ("valid_extensions", ctypes.c_char_p),
            ("need_fullpath", ctypes.c_bool),
            ("block_extract", ctypes.c_bool),
        ]

    def decode(value: bytes | None, field: str) -> str:
        if value is None:
            raise Reject(f"loaded module returned a null {field}")
        try:
            return value.decode("utf-8", errors="strict")
        except UnicodeDecodeError as error:
            raise Reject(f"loaded module returned invalid UTF-8 for {field}") from error

    try:
        library = ctypes.CDLL(str(module_path.resolve(strict=True)), mode=ctypes.RTLD_LOCAL)
        get_info = library.retro_get_system_info
        get_info.argtypes = [ctypes.POINTER(RetroSystemInfo)]
        get_info.restype = None
        actual = RetroSystemInfo()
        get_info(ctypes.byref(actual))
    except (OSError, AttributeError) as error:
        raise Reject(f"verified module could not be loaded or queried: {error}") from error
    name = decode(actual.library_name, "library_name")
    version = decode(actual.library_version, "library_version")
    extensions = decode(actual.valid_extensions, "valid_extensions")
    check_runtime_metadata(info, name, version, extensions, actual.need_fullpath, actual.block_extract)


def verify_paths(module_path: Path, info_path: Path, load: bool) -> None:
    info_data = read_regular_file(info_path, MAX_INFO_BYTES)
    info = parse_info(info_data)
    # Do every static check before ctypes is allowed to load the candidate.
    check_module(module_path)
    if load:
        verify_runtime_info(module_path, info)


def self_test() -> None:
    controls = 0
    for data in (b"not an ELF", b"\x7fELF" + bytes(60)):
        try:
            check_elf_header(data)
        except Reject:
            controls += 1
        else:
            raise Reject("wrong-binary refusal control was accepted")
    try:
        check_glibc_floor("UND __example@GLIBC_2.36\n")
    except Reject as error:
        if "GLIBC_2.35" not in str(error):
            raise Reject("glibc-floor control failed for an unrelated reason") from error
        controls += 1
    else:
        raise Reject("glibc-floor refusal control was accepted")
    try:
        check_runtime_metadata({"corename": "GabbaBoy", "display_version": "0.5.0",
                                "supported_extensions": "gb|gbc|dmg|cgb"},
                               "GabbaBoy", "0.5.1", "gb|gbc|dmg|cgb", False, False)
    except Reject as error:
        if "display_version" not in str(error):
            raise Reject("version mismatch control failed for an unrelated reason") from error
        controls += 1
    else:
        raise Reject("version mismatch refusal control was accepted")
    metadata = {"corename": "GabbaBoy", "display_version": "0.5.0", "supported_extensions": "gb|gbc|dmg|cgb"}
    for need_fullpath, block_extract, field in ((True, False, "need_fullpath"), (False, True, "block_extract")):
        try:
            check_runtime_metadata(metadata, "GabbaBoy", "0.5.0", "gb|gbc|dmg|cgb", need_fullpath, block_extract)
        except Reject as error:
            if field not in str(error):
                raise Reject(f"{field} control failed for an unrelated reason") from error
            controls += 1
        else:
            raise Reject(f"{field} refusal control was accepted")
    try:
        check_exports("  1: 0000000000000000 0 FUNC GLOBAL DEFAULT 1 retro_api_version\n")
    except Reject as error:
        if "25-entry" not in str(error):
            raise Reject("wrong-export control failed for an unrelated reason") from error
        controls += 1
    else:
        raise Reject("wrong-export refusal control was accepted")
    symbols = "\n".join(f"  1: 0000000000000000 0 FUNC GLOBAL DEFAULT 1 {name}" for name in EXPECTED_EXPORTS)
    check_exports(symbols)
    try:
        check_exports(symbols + "\n  2: 0000000000000000 4 OBJECT GLOBAL DEFAULT 2 unexpected_data")
    except Reject as error:
        if "unexpected exported symbol kind" not in str(error):
            raise Reject("data-export control failed for an unrelated reason") from error
        controls += 1
    else:
        raise Reject("unexpected data export was accepted")
    print(f"libretro-module controls pass controls={controls}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", nargs="?", type=Path, help="Linux x86-64 libretro ELF module")
    parser.add_argument("info", nargs="?", type=Path, help="configured gabbaboy_libretro.info")
    parser.add_argument("--load", action="store_true", help="load only after static checks and compare adapter info")
    parser.add_argument("--self-test", action="store_true", help="run wrong-binary, version, export, and floor controls")
    args = parser.parse_args(argv)
    try:
        if args.self_test:
            if args.module is not None or args.info is not None or args.load:
                raise Reject("--self-test cannot be combined with module paths or --load")
            self_test()
            return 0
        if args.module is None or args.info is None:
            parser.error("module and info paths are required unless --self-test is used")
        verify_paths(args.module, args.info, args.load)
    except Reject as error:
        print(f"libretro-module: {error}", file=sys.stderr)
        return 1
    print(f"libretro-module pass module={args.module.name} load={'yes' if args.load else 'no'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
