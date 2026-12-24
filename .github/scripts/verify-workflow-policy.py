#!/usr/bin/env python3
"""Judge the privilege and trust wiring of the release workflows.

This is deliberately not a general YAML or shell parser. It reads the one block
shape these workflows use (mappings, sequences, literal and folded block scalars,
simple flow lists), refuses everything else (anchors, aliases, tags, tabs, flow
maps, duplicate keys, multi-line plain scalars) and then classifies every job by
role: unprivileged producer, trusted reader, minimal attacher, or a named
residual. Residual jobs still keep write authority (an owner decision) but are not
exempt from credential checks: every checkout is non-persisted, jobs that run tagged
code hold the token only on gh steps and overlay the trusted verifiers, and the
job-level token exemption is the named TOKEN_SCOPE_EXEMPT data with its reasons. Roles are enforced from jobs, permissions, needs, checkout inputs and
artifact steps, never from substrings of the file.

The judge never imports or executes anything from the tree it judges. Run it from
a trusted checkout and pass the subject tree as --root (data only).
"""

from __future__ import annotations

import argparse
import ast
from contextlib import contextmanager
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import tarfile
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path
from pathlib import PurePosixPath
from unittest.mock import call, patch


class Reject(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"REJECT {code}: {message}")


MAX_PRODUCT_ARCHIVE_BYTES = 1_073_741_824
MAX_PRODUCT_ARCHIVE_MEMBERS = 16_384
MAX_PRODUCT_ARCHIVE_EXPANDED_BYTES = 1_073_741_824
MAX_PRODUCT_ARCHIVE_FILE_BYTES = 536_870_912
MAX_PRODUCT_ARCHIVE_STREAM_BYTES = 1_207_959_552
MAX_PRODUCT_ARCHIVE_EXTENSION_BYTES = 65_536
MAX_PRODUCT_ARCHIVE_TOTAL_EXTENSION_BYTES = 4_194_304
MAX_PRODUCT_ARCHIVE_EXTENSION_HEADERS = 128
MAX_PRODUCT_ARCHIVE_READ_BYTES = 65_536


def _load_trusted_archive_helper():
    helper_path = Path(__file__).resolve().with_name("safe_extract_package.py")
    if not helper_path.is_file() or helper_path.is_symlink():
        raise RuntimeError("trusted bounded archive helper is unavailable")
    spec = importlib.util.spec_from_file_location("gbb_safe_extract_package", helper_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("trusted bounded archive helper could not be loaded")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper


_SAFE_ARCHIVE = _load_trusted_archive_helper()


def _archive_member_path(name: str) -> str:
    if not name or "\\" in name or "\x00" in name or name.startswith("/"):
        raise Reject("product-archive-path", f"invalid archive member {name!r}")
    is_directory = name.endswith("/")
    candidate = name[:-1] if is_directory else name
    path = PurePosixPath(candidate)
    if (not candidate or str(path) != candidate or path.is_absolute()
            or any(":" in part for part in candidate.split("/"))
            or any(part in ("", ".", "..") for part in candidate.split("/"))):
        raise Reject("product-archive-path", f"invalid archive member {name!r}")
    return candidate


def _product_archive_target(destination_root: Path, target: Path, relative: str) -> Path:
    """Prove the native target and its existing ancestry stay inside the private extraction root."""
    try:
        root = destination_root.resolve(strict=True)
        lexical_root = destination_root.absolute()
        resolved = target.resolve(strict=False)
    except OSError as error:
        raise Reject("product-archive-path", f"cannot resolve archive target {relative!r}: {error.strerror}") from None
    if root.drive.casefold() != resolved.drive.casefold() or root.anchor.casefold() != resolved.anchor.casefold():
        raise Reject("product-archive-path", f"archive target changes drive or anchor: {relative!r}")
    try:
        resolved.relative_to(root)
    except ValueError:
        raise Reject("product-archive-path", f"archive target escapes extraction root: {relative!r}") from None

    cursor = target
    while cursor != lexical_root:
        try:
            if cursor.is_symlink():
                raise Reject("product-archive-path", f"archive target traverses a symlink: {relative!r}")
            if cursor != target and cursor.exists() and not cursor.is_dir():
                raise Reject("product-archive-path", f"archive target traverses a non-directory: {relative!r}")
            parent = cursor.parent
            if parent == cursor:
                raise Reject("product-archive-path", f"archive target has no extraction-root ancestor: {relative!r}")
            parent_resolved = parent.resolve(strict=False)
            parent_resolved.relative_to(root)
            cursor = parent
        except Reject:
            raise
        except (OSError, ValueError):
            raise Reject("product-archive-path", f"archive target ancestry escapes extraction root: {relative!r}") from None
    return resolved


def _extract_product_archive(archive: Path, destination: Path) -> int:
    """Materialize a bounded tar.gz without following archive-controlled paths or links."""
    try:
        if archive.is_symlink() or not archive.is_file() or archive.stat().st_size > MAX_PRODUCT_ARCHIVE_BYTES:
            raise Reject("product-archive-size", "archive is missing, linked, or exceeds its byte limit")
    except OSError as error:
        raise Reject("product-archive-unavailable", error.strerror or "stat failed") from None
    if destination.exists() or destination.is_symlink():
        raise Reject("product-archive-destination", "destination must not exist before extraction")
    records: list[tuple[bytes, str, int, int]] = []
    names: set[str] = set()
    folded: set[str] = set()
    total = 0
    try:
        limits = {
            "stream_limit": MAX_PRODUCT_ARCHIVE_STREAM_BYTES,
            "extension_headers": MAX_PRODUCT_ARCHIVE_EXTENSION_HEADERS,
            "extension_bytes": MAX_PRODUCT_ARCHIVE_EXTENSION_BYTES,
            "total_extension_bytes": MAX_PRODUCT_ARCHIVE_TOTAL_EXTENSION_BYTES,
            "max_request": MAX_PRODUCT_ARCHIVE_READ_BYTES,
        }
        # Pass one validates the complete stream and records only bounded metadata.
        with _SAFE_ARCHIVE.open_bounded_tar(archive, **limits) as (bundle, bounded_file):
            for member in bundle:
                if len(records) >= MAX_PRODUCT_ARCHIVE_MEMBERS:
                    raise Reject("product-archive-members", "archive has too many members")
                relative = _archive_member_path(member.name)
                folded_name = relative.casefold()
                if relative in names or folded_name in folded:
                    raise Reject("product-archive-duplicate", relative)
                names.add(relative)
                folded.add(folded_name)
                if member.isdir():
                    records.append((member.type, relative, member.size, member.mode))
                    continue
                if not member.isreg():
                    raise Reject("product-archive-special", relative)
                if member.size < 0 or member.size > MAX_PRODUCT_ARCHIVE_FILE_BYTES:
                    raise Reject("product-archive-file-size", relative)
                total += member.size
                if total > MAX_PRODUCT_ARCHIVE_EXPANDED_BYTES:
                    raise Reject("product-archive-expanded-size", "archive expands beyond its total byte limit")
                records.append((member.type, relative, member.size, member.mode))
            _drain_product_tar_stream(bounded_file)

        paths = {relative: (kind, size, mode) for kind, relative, size, mode in records}
        for _kind, relative, _size, _mode in records:
            parts = PurePosixPath(relative).parts
            for index in range(1, len(parts)):
                parent = PurePosixPath(*parts[:index]).as_posix()
                existing = paths.get(parent)
                if existing is not None and existing[0] != tarfile.DIRTYPE:
                    raise Reject("product-archive-path", relative)

        # Pass two revalidates the same inventory before materializing each entry.
        destination.mkdir(parents=True)
        destination_root = destination
        with _SAFE_ARCHIVE.open_bounded_tar(archive, **limits) as (bundle, bounded_file):
            seen_count = 0
            for member in bundle:
                if seen_count >= len(records):
                    raise Reject("product-archive-drift", "archive gained entries after validation")
                kind, relative, size, mode = records[seen_count]
                seen_count += 1
                if (_archive_member_path(member.name) != relative or
                        (member.type, member.size, member.mode) != (kind, size, mode)):
                    raise Reject("product-archive-drift", relative)
                target = destination.joinpath(*relative.split("/"))
                target = _product_archive_target(destination_root, target, relative)
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                stream = bundle.extractfile(member)
                if stream is None:
                    raise Reject("product-archive-member-read", relative)
                copied = 0
                with stream, target.open("xb") as output:
                    while True:
                        chunk = stream.read(min(MAX_PRODUCT_ARCHIVE_READ_BYTES, size - copied + 1))
                        if not chunk:
                            break
                        copied += len(chunk)
                        if copied > size:
                            raise Reject("product-archive-file-size", relative)
                        output.write(chunk)
                if copied != size:
                    raise Reject("product-archive-file-size", relative)
            if seen_count != len(records):
                raise Reject("product-archive-drift", "archive lost entries after validation")
            _drain_product_tar_stream(bounded_file)
    except Reject:
        shutil.rmtree(destination, ignore_errors=True)
        raise
    except getattr(_SAFE_ARCHIVE, "ArchiveLimitError") as error:
        shutil.rmtree(destination, ignore_errors=True)
        reason = {
            "stream": "product-archive-stream-limit",
            "extension-header": "product-archive-extension-header-limit",
            "extension-total": "product-archive-extension-total-limit",
            "extension-count": "product-archive-extension-count-limit",
        }.get(error.reason, "product-archive-invalid")
        raise Reject(reason, str(error)[:240]) from None
    except (OSError, tarfile.TarError, EOFError) as error:
        shutil.rmtree(destination, ignore_errors=True)
        raise Reject("product-archive-invalid", str(error)[:240]) from None
    except ValueError as error:
        shutil.rmtree(destination, ignore_errors=True)
        raise Reject("product-archive-invalid", str(error)[:240]) from None
    return len(records)


def _drain_product_tar_stream(bounded_file) -> None:
    while bounded_file.read(MAX_PRODUCT_ARCHIVE_READ_BYTES):
        pass


def check_product_archive(archive: Path, expected_name: str, layout: str,
                          repo_root: Path, destination: Path) -> None:
    if archive.name != expected_name or layout not in ("core", "player"):
        raise Reject("product-archive-identity", "archive name or product layout is not authorized")
    checker = repo_root / "tests/scripts/verify-fixture-admission.py"
    if not checker.is_file():
        raise Reject("product-archive-trusted-checker", "trusted fixture checker is unavailable")
    created = False
    try:
        _extract_product_archive(archive, destination)
        created = True
        product_root = destination
        if layout == "player":
            product_root = destination / "installed-prefix"
            if (sorted(path.name for path in destination.iterdir()) != ["installed-prefix"]
                    or not product_root.is_dir() or product_root.is_symlink()):
                raise Reject("product-archive-player-prefix", "player archive must contain only its installed-prefix directory")
        result = subprocess.run(
            [sys.executable, "-I", str(checker), "--check-product-tree", str(product_root),
             "--layout", layout, "--repo-root", str(repo_root)],
            cwd=repo_root, capture_output=True, text=True, check=False, timeout=90,
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip().replace(str(repo_root), "<trusted-root>")[:500]
            raise Reject("product-archive-policy", detail or "trusted product checker refused archive")
    except subprocess.TimeoutExpired:
        raise Reject("product-archive-policy-timeout", "trusted product checker exceeded its time limit") from None
    finally:
        if created:
            shutil.rmtree(destination, ignore_errors=True)


def _write_control_archive(path: Path, members: list[tuple[str, bytes, str]]) -> None:
    with tarfile.open(path, "w:gz") as bundle:
        for name, data, kind in members:
            info = tarfile.TarInfo(name)
            if kind == "symlink":
                info.type = tarfile.SYMTYPE
                info.linkname = "../../outside"
                bundle.addfile(info)
            elif kind == "directory":
                info.type = tarfile.DIRTYPE
                bundle.addfile(info)
            else:
                info.size = len(data)
                bundle.addfile(info, io.BytesIO(data))


def _product_archive_controls(root: Path, build_dir: Path) -> None:
    """Exercise the publisher's production archive gate using real installed product bytes."""
    for label in _SAFE_ARCHIVE.self_test():
        _mark_policy_control("helper", "product-archive-path", label)

    with tempfile.TemporaryDirectory(prefix="gbb-product-archive-controls.") as directory:
        scratch = Path(directory)
        prefix = scratch / "prefix"
        try:
            subprocess.run(["cmake", "--install", str(build_dir), "--prefix", str(prefix)],
                           cwd=root, capture_output=True, text=True, check=True, timeout=60)
        except (OSError, subprocess.SubprocessError) as error:
            detail = ""
            if isinstance(error, subprocess.CalledProcessError):
                detail = f" stdout={error.stdout!r} stderr={error.stderr!r}"
            raise SystemExit(f"product-archive control setup failed: CMake install: {error}{detail}") from None

        def pax_archive(path: Path, count: int, comment_size: int, payload_size: int = 0) -> None:
            with tarfile.open(path, mode="w:gz", format=tarfile.PAX_FORMAT) as bundle:
                root_info = tarfile.TarInfo("installed-prefix/")
                root_info.type = tarfile.DIRTYPE
                bundle.addfile(root_info)
                for index in range(count):
                    info = tarfile.TarInfo(f"installed-prefix/file-{index:03d}.bin")
                    info.size = payload_size
                    info.pax_headers = {"comment": "x" * comment_size}
                    bundle.addfile(info, io.BytesIO(b"x" * payload_size))

        def expected_resource_rejection(label: str, archive: Path, destination: Path,
                                        expected: str) -> None:
            try:
                _extract_product_archive(archive, destination)
            except Reject as error:
                if error.code != expected:
                    raise SystemExit(f"{label} rejected for wrong reason: {error}") from None
            else:
                raise SystemExit(f"{label} was accepted")
            if destination.exists():
                raise SystemExit(f"{label} left an extraction destination")
            _mark_policy_control("helper", "product-archive-resource", label)
        def archive_tree(source: Path, destination: Path, additions: dict[str, bytes] | None = None) -> None:
            files = sorted(path for path in source.rglob("*") if path.is_file())
            members = [(path.relative_to(source).as_posix(), path.read_bytes(), "file") for path in files]
            members.extend((name, data, "file") for name, data in (additions or {}).items())
            _write_control_archive(destination, members)

        valid = scratch / "gabbaboy-core-macos-arm64.tar.gz"
        archive_tree(prefix, valid)
        check_product_archive(valid, valid.name, "core", root, scratch / "valid-extracted")
        valid_windows = scratch / "gabbaboy-core-windows-x64.tar.gz"
        archive_tree(prefix, valid_windows)
        check_product_archive(valid_windows, valid_windows.name, "core", root, scratch / "valid-windows-extracted")
        _mark_policy_control("mutation", "downloaded product archive controls", "fixture-product-trust")

        missing_checker_root = scratch / "trusted-root-without-checker"
        missing_checker_root.mkdir()
        retry_destination = scratch / "missing-checker-retry"
        try:
            check_product_archive(valid, valid.name, "core", missing_checker_root, retry_destination)
        except Reject as error:
            if error.code != "product-archive-trusted-checker" or retry_destination.exists():
                raise SystemExit(f"missing trusted checker cleanup failed: {error}") from None
        else:
            raise SystemExit("missing trusted checker was accepted")
        _mark_policy_control("helper", "product-archive-cleanup", "missing checker leaves destination absent")
        check_product_archive(valid, valid.name, "core", root, retry_destination)
        if retry_destination.exists():
            raise SystemExit("successful same-destination retry did not clean its extraction tree")
        _mark_policy_control("helper", "product-archive-cleanup", "trusted checker retry succeeds")

        allowed_pax = scratch / "allowed-pax.tar.gz"
        pax_archive(allowed_pax, 1, 32, 8)
        allowed_destination = scratch / "allowed-pax-extracted"
        if _extract_product_archive(allowed_pax, allowed_destination) != 2:
            raise SystemExit("small permitted PAX metadata did not preserve its two members")
        shutil.rmtree(allowed_destination)
        _mark_policy_control("helper", "product-archive-resource", "small extension accepted")

        large_pax = scratch / "large-pax-comment.tar.gz"
        pax_archive(large_pax, 1, 70_000, 1)
        expected_resource_rejection("70,000-byte PAX comment", large_pax,
                                    scratch / "large-pax-extracted", "product-archive-extension-header-limit")

        aggregate_pax = scratch / "aggregate-pax.tar.gz"
        pax_archive(aggregate_pax, 3, 60_000, 1)
        with patch(__name__ + ".MAX_PRODUCT_ARCHIVE_TOTAL_EXTENSION_BYTES", 128 * 1024):
            expected_resource_rejection("aggregate PAX metadata", aggregate_pax,
                                        scratch / "aggregate-pax-extracted", "product-archive-extension-total-limit")

        count_pax = scratch / "count-pax.tar.gz"
        pax_archive(count_pax, 3, 8, 1)
        with patch(__name__ + ".MAX_PRODUCT_ARCHIVE_EXTENSION_HEADERS", 2):
            expected_resource_rejection("PAX extension count", count_pax,
                                        scratch / "count-pax-extracted", "product-archive-extension-count-limit")

        stream_archive = scratch / "stream-cap.tar.gz"
        pax_archive(stream_archive, 1, 0, 16 * 1024)
        if stream_archive.stat().st_size >= 16 * 1024:
            raise SystemExit("stream-cap control is not a small compressed archive")
        with patch(__name__ + ".MAX_PRODUCT_ARCHIVE_STREAM_BYTES", 4096):
            expected_resource_rejection("decompressed tar stream", stream_archive,
                                        scratch / "stream-cap-extracted", "product-archive-stream-limit")

        late_archive = scratch / "late-stream-cap.tar.gz"
        _write_control_archive(late_archive, [
            ("installed-prefix/", b"", "directory"),
            ("installed-prefix/first.bin", b"first", "file"),
            ("installed-prefix/later.bin", b"z" * 32_768, "file"),
        ])
        late_destination = scratch / "late-stream-cap-extracted"
        original_open = _SAFE_ARCHIVE.open_bounded_tar
        open_count = 0

        @contextmanager
        def fail_second_stream(*args, **kwargs):
            nonlocal open_count
            open_count += 1
            if open_count == 2:
                kwargs["stream_limit"] = 10_240
            with original_open(*args, **kwargs) as opened:
                try:
                    yield opened
                except _SAFE_ARCHIVE.ArchiveLimitError as error:
                    if not (late_destination / "installed-prefix/first.bin").is_file():
                        raise SystemExit("late stream rejection occurred before one file was extracted") from error
                    raise

        with patch.object(_SAFE_ARCHIVE, "open_bounded_tar", fail_second_stream):
            try:
                check_product_archive(late_archive, late_archive.name, "core", root, late_destination)
            except Reject as error:
                if error.code != "product-archive-stream-limit" or late_destination.exists():
                    raise SystemExit(f"late stream cleanup failed: {error}") from None
            else:
                raise SystemExit("late stream rejection control was accepted")
        _mark_policy_control("helper", "product-archive-cleanup", "late resource rejection removes partial extraction")

        altered_prefix = scratch / "altered-prefix"
        shutil.copytree(prefix, altered_prefix)
        (altered_prefix / "share/gabbaboy/fixtures/tracer/tracer.gb").write_bytes(b"altered controlled ROM")
        altered = scratch / "gabbaboy-core-windows-x64.tar.gz"
        archive_tree(altered_prefix, altered)
        try:
            check_product_archive(altered, altered.name, "core", root, scratch / "altered-extracted")
        except Reject as error:
            if error.code != "product-archive-policy" or "product-identity-mismatch" not in str(error):
                raise SystemExit(f"altered fixture archive rejected for wrong reason: {error}") from None
        else:
            raise SystemExit("altered controlled fixture bytes were accepted in a product archive")

        forbidden = root / "fixtures/mooneye-cgb/boot_regs-cgb.gb"
        injected = scratch / "gabbaboy-core-windows-x64.tar.gz"
        archive_tree(prefix, injected, {"share/gabbaboy/injected.bin": forbidden.read_bytes()})
        try:
            check_product_archive(injected, injected.name, "core", root, scratch / "extra-extracted")
        except Reject as error:
            if error.code != "product-archive-policy" or "product-fixture-leak" not in str(error):
                raise SystemExit(f"extra controlled fixture bytes rejected for wrong reason: {error}") from None
        else:
            raise SystemExit("extra controlled fixture bytes were accepted in a product archive")

        marker = scratch / "tagged-checker-ran"
        hostile = scratch / "gabbaboy-core-macos-arm64.tar.gz"
        archive_tree(prefix, hostile, {
            "tests/scripts/verify-fixture-admission.py":
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\n".encode(),
            "cmake/FixtureAdmissionPolicy.json": b'{"products":{"files":{}}}\n',
        })
        try:
            check_product_archive(hostile, hostile.name, "core", root, scratch / "hostile-extracted")
        except Reject as error:
            if error.code != "product-archive-policy" or "product-path-unknown" not in str(error):
                raise SystemExit(f"hostile archive checker/policy rejected for wrong reason: {error}") from None
        else:
            raise SystemExit("hostile archive checker/policy was accepted")
        if marker.exists():
            raise SystemExit("publisher executed a checker copied from the tagged archive")

        cases = (
            ("../escape", b"x", "file", "product-archive-path"),
            ("link", b"", "symlink", "product-archive-special"),
            ("one//two", b"x", "file", "product-archive-path"),
            ("Case/Name", b"first", "file", "product-archive-duplicate"),
            ("case/name", b"second", "file", "product-archive-duplicate"),
        )
        for index, (name, data, kind, code) in enumerate(cases[:3]):
            hostile_path = scratch / f"hostile-{index}.tar.gz"
            _write_control_archive(hostile_path, [(name, data, kind)])
            try:
                _extract_product_archive(hostile_path, scratch / f"hostile-{index}-out")
            except Reject as error:
                if error.code != code:
                    raise SystemExit(f"unsafe archive member {name!r} rejected for wrong reason: {error}") from None
            else:
                raise SystemExit(f"unsafe archive member {name!r} was accepted")

        drive_names = (
            ("D:/outside/", b"", "directory"),
            ("D:/outside/file", b"x", "file"),
            ("D:outside/file", b"x", "file"),
            ("nested/d:/outside/", b"", "directory"),
            ("nested/d:/outside/file", b"x", "file"),
        )
        for index, (name, data, kind) in enumerate(drive_names):
            hostile_path = scratch / f"drive-path-{index}.tar.gz"
            destination = scratch / f"drive-path-{index}-out"
            _write_control_archive(hostile_path, [(name, data, kind)])
            try:
                _extract_product_archive(hostile_path, destination)
            except Reject as error:
                if error.code != "product-archive-path":
                    raise SystemExit(f"drive archive member {name!r} rejected for wrong reason: {error}") from None
            else:
                raise SystemExit(f"drive archive member {name!r} was accepted")
            if destination.exists():
                raise SystemExit(f"drive archive member {name!r} left an extraction destination")
        _mark_policy_control("helper", "product-archive-path", "drive-qualified and nested drive paths rejected")

        ads_names = (
            "share/file:stream",
            "share:stream/file",
            "SHARE:Stream/FILE",
        )
        for index, name in enumerate(ads_names):
            hostile_path = scratch / f"ads-path-{index}.tar.gz"
            destination = scratch / f"ads-path-{index}-out"
            _write_control_archive(hostile_path, [(name, b"x", "file")])
            try:
                _extract_product_archive(hostile_path, destination)
            except Reject as error:
                if error.code != "product-archive-path":
                    raise SystemExit(f"ADS archive member {name!r} rejected for wrong reason: {error}") from None
            else:
                raise SystemExit(f"ADS archive member {name!r} was accepted")
            if destination.exists():
                raise SystemExit(f"ADS archive member {name!r} left an extraction destination")
        _mark_policy_control("helper", "product-archive-path", "NTFS alternate stream components rejected")

        def injected_escape_control(label: str, member: str, injected_parts: tuple[str, ...], directory: bool) -> None:
            archive_path = scratch / f"{label.replace(' ', '-')}.tar.gz"
            destination = scratch / f"{label.replace(' ', '-')}-destination"
            outside = scratch / f"{label.replace(' ', '-')}-outside"
            outside.mkdir()
            sentinel = outside / "sentinel.txt"
            sentinel.write_text("preserve", encoding="utf-8")
            _write_control_archive(archive_path, [(member, b"" if directory else b"x",
                                                  "directory" if directory else "file")])
            escaped_target = outside / "escaped" if directory else outside / "parent/file.bin"
            attempted_outside_writes: list[str] = []
            original_joinpath = Path.joinpath
            original_mkdir = Path.mkdir
            original_open = Path.open

            def joinpath(path: Path, *parts: str) -> Path:
                if path == destination and tuple(parts) == injected_parts:
                    return escaped_target
                return original_joinpath(path, *parts)

            def mkdir(path: Path, *args, **kwargs):
                if path == outside or outside in path.parents:
                    attempted_outside_writes.append(f"mkdir:{path}")
                    raise OSError("test prevented an outside mkdir")
                return original_mkdir(path, *args, **kwargs)

            def open_path(path: Path, *args, **kwargs):
                if path == outside or outside in path.parents:
                    attempted_outside_writes.append(f"open:{path}")
                    raise OSError("test prevented an outside open")
                return original_open(path, *args, **kwargs)

            with patch.object(Path, "joinpath", joinpath), patch.object(Path, "mkdir", mkdir), \
                    patch.object(Path, "open", open_path):
                try:
                    _extract_product_archive(archive_path, destination)
                except Reject as error:
                    if error.code != "product-archive-path":
                        raise SystemExit(f"{label} rejected for wrong reason: {error}") from None
                else:
                    raise SystemExit(f"{label} was accepted")
            if attempted_outside_writes:
                raise SystemExit(f"{label} attempted outside writes: {attempted_outside_writes}")
            if sentinel.read_text(encoding="utf-8") != "preserve" or destination.exists():
                raise SystemExit(f"{label} changed the sentinel or left an extraction destination")
            _mark_policy_control("helper", "product-archive-path", label)

        injected_escape_control("directory containment before create", "safe-dir/", ("safe-dir",), True)
        injected_escape_control("regular parent containment before create", "safe-parent/file.bin",
                                ("safe-parent", "file.bin"), False)
        duplicate = scratch / "duplicate.tar.gz"
        _write_control_archive(duplicate, [(name, data, kind) for name, data, kind, _code in cases[3:]])
        try:
            _extract_product_archive(duplicate, scratch / "duplicate-out")
        except Reject as error:
            if error.code != "product-archive-duplicate":
                raise SystemExit(f"case-fold duplicate archive paths rejected for wrong reason: {error}") from None
        else:
            raise SystemExit("case-fold duplicate archive paths were accepted")


# --------------------------------------------------------------------------- reader
_KEY = re.compile(r"""^([A-Za-z0-9_][A-Za-z0-9_.-]*):(?:\s+(.*))?$""")
_BLOCK = {"|", "|-", "|+", ">", ">-", ">+"}


def _unsupported(name: str, what: str) -> Reject:
    return Reject("workflow-unsupported-yaml", f"{name}: {what}")


def _scalar(raw: str, name: str) -> str:
    value = raw.strip()
    if not value:
        return ""
    if value[0] in "&*!@`%{" or value.startswith("<<"):
        raise _unsupported(name, f"unsupported value {value[:30]!r}")
    if value[0] in "'\"":
        end = value.find(value[0], 1)
        if end < 0 or value[end + 1 :].strip() not in ("",) and not value[end + 1 :].strip().startswith("#"):
            raise _unsupported(name, f"unsupported quoted value {value[:30]!r}")
        return value[1:end]
    cut = value.find(" #")
    plain = value[:cut].rstrip() if cut >= 0 else value
    if re.search(r":(?:\s|$)", plain):
        raise _unsupported(name, f"unquoted scalar contains a colon followed by whitespace: {plain[:40]!r}")
    return plain


def _flow_list(raw: str, name: str) -> list[str]:
    inner = raw.strip()[1:-1]
    if any(ch in inner for ch in "[]{}"):
        raise _unsupported(name, f"unsupported flow list {raw[:40]!r}")
    return [_scalar(part, name) for part in inner.split(",") if part.strip()]


class _Reader:
    def __init__(self, text: str, name: str) -> None:
        if "\t" in text or "\r" in text:
            raise _unsupported(name, "tabs and carriage returns are unsupported")
        self.name = name
        self.lines = text.split("\n")
        self.i = 0

    def peek(self) -> tuple[int, str] | None:
        while self.i < len(self.lines):
            line = self.lines[self.i]
            body = line.strip()
            if not body or body.startswith("#"):
                self.i += 1
                continue
            return len(line) - len(line.lstrip(" ")), body
        return None

    def block_scalar(self, indent: int) -> str:
        collected: list[str] = []
        block_indent = None
        while self.i < len(self.lines):
            line = self.lines[self.i]
            if line.strip():
                width = len(line) - len(line.lstrip(" "))
                if width <= indent:
                    break
                block_indent = width if block_indent is None else min(block_indent, width)
            collected.append(line)
            self.i += 1
        width = block_indent or 0
        return "\n".join(line[width:] if line.strip() else "" for line in collected).rstrip("\n")

    def mapping(self, indent: int) -> dict:
        result: dict = {}
        while True:
            head = self.peek()
            if head is None or head[0] < indent:
                return result
            if head[0] > indent:
                raise _unsupported(self.name, f"unexpected indentation near {head[1][:50]!r}")
            body = head[1]
            if body.startswith("- "):
                raise _unsupported(self.name, f"unexpected sequence item near {body[:50]!r}")
            match = _KEY.match(body)
            if not match:
                raise _unsupported(self.name, f"unsupported mapping row {body[:50]!r}")
            key, raw = match.group(1), match.group(2) or ""
            if key in result:
                raise Reject("workflow-duplicate-key", f"{self.name}: duplicate key {key}")
            self.i += 1
            stripped = raw.strip()
            if stripped in _BLOCK:
                result[key] = self.block_scalar(indent)
            elif stripped.startswith("["):
                if not stripped.endswith("]"):
                    raise _unsupported(self.name, f"unterminated flow list for {key}")
                result[key] = _flow_list(stripped, self.name)
            elif stripped == "" or stripped.startswith("#"):
                nxt = self.peek()
                if nxt is not None and (nxt[0] > indent or (nxt[0] == indent and nxt[1].startswith("- "))):
                    result[key] = self.sequence(nxt[0]) if nxt[1].startswith("- ") else self.mapping(nxt[0])
                else:
                    result[key] = ""
            else:
                result[key] = _scalar(raw, self.name)

    def sequence(self, indent: int) -> list:
        result: list = []
        while True:
            head = self.peek()
            if head is None or head[0] != indent or not head[1].startswith("- "):
                if head is not None and head[0] > indent:
                    raise _unsupported(self.name, f"unexpected indentation near {head[1][:50]!r}")
                return result
            rest = head[1][2:]
            if _KEY.match(rest):
                self.lines[self.i] = " " * (indent + 2) + rest
                result.append(self.mapping(indent + 2))
            else:
                if rest.strip()[:1] in "[{":
                    raise _unsupported(self.name, "nested flow collections are unsupported")
                result.append(_scalar(rest, self.name))
                self.i += 1


def _parse_workflow(text: str, name: str) -> dict:
    reader = _Reader(text, name)
    tree = reader.mapping(0)
    if reader.peek() is not None:
        raise _unsupported(name, "content after the root mapping")
    jobs = tree.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        raise _unsupported(name, "missing jobs mapping")
    for job_id, job in jobs.items():
        if not isinstance(job, dict):
            raise _unsupported(name, f"job {job_id} is not a mapping")
        steps = job.get("steps", [])
        if not isinstance(steps, list) or not all(isinstance(step, dict) for step in steps):
            raise _unsupported(name, f"job {job_id} steps are not a list of mappings")
    return tree


def read_workflow(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Reject("workflow-unavailable", f"cannot read {path.name}: {exc.strerror}") from exc
    return _parse_workflow(text, path.name)


def self_test_yaml_syntax(root: Path) -> None:
    positive = """name: syntax positive
on:
  push:
jobs:
  syntax:
    steps:
      - name: "Attest installed CTest inventory outcome: ${{ steps.check.outcome }}"
        run: echo ok
"""
    tree = _parse_workflow(positive, "positive.yml")
    steps = tree.get("jobs", {}).get("syntax", {}).get("steps")
    if not isinstance(steps, list) or not steps:
        raise SystemExit("workflow YAML syntax positive control did not produce a parsed job")
    negative = positive.replace(
        '"Attest installed CTest inventory outcome: ${{ steps.check.outcome }}"',
        "Attest installed CTest inventory outcome: ${{ steps.check.outcome }}")
    try:
        _parse_workflow(negative, "negative.yml")
    except Reject as error:
        if error.code != "workflow-unsupported-yaml" or "colon followed by whitespace" not in str(error):
            raise SystemExit(f"workflow YAML syntax negative control rejected for the wrong reason: {error}") from None
    else:
        raise SystemExit("workflow YAML syntax negative control accepted an unquoted colon")
    read_workflow(root / ".github/workflows/ci.yml")
    print("PASS: workflow YAML syntax controls positive=1 negative_controls=1")


# --------------------------------------------------------------------------- helpers
def _needs(job: dict) -> set[str]:
    needs = job.get("needs", [])
    return set(needs) if isinstance(needs, list) else ({needs} if needs else set())


def _permissions(job: dict, top: dict) -> dict[str, str]:
    """GitHub grants only what a job lists once it lists any; an omitted block inherits the top level."""
    declared = job["permissions"] if "permissions" in job else top.get("permissions", {})
    if isinstance(declared, str):
        # read-all/write-all or an empty block: treat the broad forms as writable, fail closed.
        return {"*": "write"} if declared == "write-all" else ({"*": "read"} if declared == "read-all" else {})
    return dict(declared)


def _writes(perms: dict[str, str]) -> bool:
    return any(value == "write" for value in perms.values())


def _checkouts(job: dict) -> list[dict]:
    return [step for step in job.get("steps", []) if str(step.get("uses", "")).startswith("actions/checkout@")]


def _artifact_steps(job: dict, kind: str) -> list[dict]:
    return [step for step in job.get("steps", []) if str(step.get("uses", "")).startswith(f"actions/{kind}-artifact@")]


_TOKEN = re.compile(r"github\.token|secrets\.|GH_TOKEN|GITHUB_TOKEN")
_WRITE_COMMAND = re.compile(r"(?m)(?:^|[\s;&|(])(?:gh\s+(?:release|api|pr|issue|run|workflow)|git\s+(?:push|remote|credential))\b")


def _strings(value) -> list[str]:
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings(item)]
    if isinstance(value, list):
        return [text for item in value for text in _strings(item)]
    return [str(value)]


def _where(workflow: str, job_id: str) -> str:
    return f"{workflow}.{job_id}"


def _check_actions(workflow: str, tree: dict) -> None:
    for job_id, job in tree["jobs"].items():
        for step in job.get("steps", []):
            uses = str(step.get("uses", ""))
            if uses and not uses.startswith("./") and not re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", uses):
                raise Reject("workflow-unpinned-action", f"{_where(workflow, job_id)} uses an action not pinned to a full commit: {uses}")
        if "uses" in job and not str(job["uses"]).startswith("./"):
            raise Reject("workflow-unpinned-action", f"{_where(workflow, job_id)} calls an unpinned reusable workflow")


# A run body is shell text; an expression spliced into it bypasses shell quoting (IN-07). These three are
# workflow-controlled, fixed-shape values and the only ones a run body may interpolate; every step output,
# input or event field has to arrive through step-level env instead.
RUN_EXPRESSION_ALLOWED = ("github.run_id", "github.run_attempt", "github.sha")
_EXPRESSION = re.compile(r"\$\{\{(.*?)\}\}", re.S)


def _check_run_expressions(workflow: str, tree: dict) -> None:
    for job_id, job in tree["jobs"].items():
        for step in job.get("steps", []):
            for expression in _EXPRESSION.findall(str(step.get("run", ""))):
                if expression.strip() not in RUN_EXPRESSION_ALLOWED:
                    raise Reject("run-expression", f"{_where(workflow, job_id)} step {step.get('name', '?')!r} interpolates "
                                 f"${{{{ {expression.strip()} }}}} into a run body; pass it through step-level env")


def _substitutions(text: str) -> list[str]:
    """Bodies of the `$(...)` command substitutions in one shell word (arithmetic `$((...))` holds no command)."""
    bodies, i = [], 0
    while True:
        i = text.find("$(", i)
        if i < 0:
            return bodies
        if text.startswith("$((", i):
            i += 3
            continue
        k = _match(text, i + 1, "(", ")")
        bodies.append(text[i + 2 : k])
        i = k + 1


def _commands(script: str) -> list[list[str]]:
    """Every command the script runs, including those inside command substitutions, as word lists."""
    found = []
    for event in shell_events(script):
        found.append(event.words)
        for text in [*event.words, *event.assigns]:
            for body in _substitutions(text):
                found.extend(_commands(body))
    return found


def _head_operand(word: str) -> bool:
    return word == "HEAD" or word.startswith(("HEAD^", "HEAD~"))


def _check_fuzz_source_binding(workflow: str, tree: dict) -> None:
    """The fuzz reader's judge is the trusted checkout (HEAD) and its subject is the release commit. The subject is
    bound by the tag API check and the trusted hosted verifier; on a retry main has moved, so nothing may compare
    the subject with HEAD or ask for its ancestry against HEAD (WR-04)."""
    job = _require_job(workflow, tree, "candidate-fuzz")
    for step in job.get("steps", []):
        for words in _commands(str(step.get("run", ""))):
            if words[:2] == ["git", "rev-parse"] and any(_head_operand(word) for word in words[2:]):
                raise Reject("fuzz-source-binding", f"{_where(workflow, 'candidate-fuzz')} step {step.get('name', '?')!r} reads HEAD; "
                             "source identity comes from the tag API check and the trusted verifier, never the moving checkout")
            if words[:1] == ["git"] and ("merge-base" in words[1:3] or "--is-ancestor" in words[1:]):
                raise Reject("fuzz-source-binding", f"{_where(workflow, 'candidate-fuzz')} step {step.get('name', '?')!r} asserts ancestry "
                             "against the moving checkout; main membership is the API push-run record at the source SHA")


FUZZ_BUDGET_NAMES = ("CI_RUN_WAIT_ATTEMPTS", "CI_RUN_WAIT_SECONDS", "CI_RUN_WAIT_DEADLINE_SECONDS",
                     "CI_RUN_REQUEST_TIMEOUT_SECONDS", "HOSTED_POLL_SECONDS")
# Checkout with full history, run download, artifact upload, verifier startup and the verifier's final-iteration overshoot.
FUZZ_BUDGET_MARGIN_SECONDS = 900


def _budget_value(env: dict, name: str, where: str) -> int:
    """A positive integer literal; the workflow reader may hand scalars back as text."""
    value = env.get(name)
    if isinstance(value, bool) or not (isinstance(value, int) or (isinstance(value, str) and re.fullmatch(r"[0-9]+", value))) or int(value) <= 0:
        raise Reject("fuzz-wait-budget", f"{where} {name} must be a positive integer literal")
    return int(value)


def _check_fuzz_wait_budget(workflow: str, tree: dict) -> None:
    """The CI-run poll ends by an elapsed-time deadline plus one bounded request, and the whole job fits its timeout."""
    job = _require_job(workflow, tree, "candidate-fuzz")
    where = _where(workflow, "candidate-fuzz")
    env = job.get("env", {}) if isinstance(job.get("env"), dict) else {}
    attempts, interval, deadline, request, hosted = (_budget_value(env, name, where) for name in FUZZ_BUDGET_NAMES)
    minutes = _budget_value(job, "timeout-minutes", where)
    if deadline < attempts * interval:
        raise Reject("fuzz-wait-budget", f"{where} deadline {deadline}s is below attempts x interval {attempts * interval}s, which would silently shorten the poll")
    worst = deadline + request + interval + hosted + FUZZ_BUDGET_MARGIN_SECONDS
    if worst > minutes * 60:
        raise Reject("fuzz-wait-budget", f"{where} worst case {worst}s exceeds timeout-minutes {minutes} ({minutes * 60}s)")
    guarded = lookups = 0
    for step in job.get("steps", []):
        script = str(step.get("run", ""))
        events = shell_events(script)
        for at, event in enumerate(events):
            if (event.words[:1] in (["[["], ["["], ["test"]) and "-ge" in event.words
                    and any(re.search(r"\$\(\(.*\bSECONDS\b", word) for word in event.words)
                    and any(word in ("$CI_RUN_WAIT_DEADLINE_SECONDS", "${CI_RUN_WAIT_DEADLINE_SECONDS}") for word in event.words)
                    and any(frame[0] == "loop" for frame in event.frames)
                    and at + 1 < len(events) and events[at + 1].words == ["break"]):
                guarded += 1
        for words in _commands(script):
            for position in range(len(words) - 1):
                if words[position : position + 2] == ["gh", "api"] and any("actions/workflows/ci.yml/runs" in word for word in words):
                    lookups += 1
                    if not (position == 2 and words[0] == "timeout"
                            and words[1] in ("$CI_RUN_REQUEST_TIMEOUT_SECONDS", "${CI_RUN_REQUEST_TIMEOUT_SECONDS}")):
                        raise Reject("fuzz-wait-budget", f"{where} runs-lookup gh api call must run under timeout $CI_RUN_REQUEST_TIMEOUT_SECONDS")
    if not guarded:
        raise Reject("fuzz-wait-budget", f"{where} poll loop must break when elapsed SECONDS reaches CI_RUN_WAIT_DEADLINE_SECONDS")
    if not lookups:
        raise Reject("fuzz-wait-budget", f"{where} has no ci.yml runs lookup for the budget to bound")


def _check_checkout_credentials(workflow: str, tree: dict, job_ids) -> None:
    for job_id in job_ids:
        for step in _checkouts(tree["jobs"][job_id]):
            if str(step.get("with", {}).get("persist-credentials", "")).lower() != "false":
                raise Reject("checkout-credentials", f"{_where(workflow, job_id)} checkout must set persist-credentials: false")


def _upload(job: dict, workflow: str, job_id: str, name: str, must_contain: tuple[str, ...], retain_on_failure: bool = False) -> None:
    uploads = _artifact_steps(job, "upload")
    matching = [step for step in uploads if step.get("with", {}).get("name") == name]
    if len(matching) != 1:
        raise Reject("artifact-flow", f"{_where(workflow, job_id)} must retain exactly one artifact named {name}")
    inputs = matching[0]["with"]
    if inputs.get("if-no-files-found") != "error" or any(item not in str(inputs.get("path", "")) for item in must_contain):
        raise Reject("artifact-flow", f"{_where(workflow, job_id)} artifact {name} must fail on a missing file and carry {must_contain}")
    allowed = ("", "${{ success() }}") + (("always()", "${{ always() }}") if retain_on_failure else ())
    if str(matching[0].get("if", "")).strip() not in allowed:
        raise Reject("artifact-flow", f"{_where(workflow, job_id)} artifact upload must not be conditional")


def _download(job: dict, workflow: str, job_id: str, name: str) -> None:
    if not any(step.get("with", {}).get("name") == name for step in _artifact_steps(job, "download")):
        raise Reject("artifact-flow", f"{_where(workflow, job_id)} must download retained artifact {name}")


def perf_gate_artifact_name(ci_tree: dict, release_tree: dict) -> None:
    """Bind the release reader's run-scoped artifact name to the CI producer's exact upload name."""
    ci_job = _require_job("ci.yml", ci_tree, "perf-gate")
    release_job = _require_job("release.yml", release_tree, "candidate-fuzz")
    uploads = [step for step in _artifact_steps(ci_job, "upload")
               if str(step.get("with", {}).get("name", "")).startswith("perf-gate-")]
    download_commands = [line for step in release_job.get("steps", [])
                         for line in str(step.get("run", "")).splitlines()
                         if 'gh run download "$run_id"' in line and '--name "perf-gate-' in line]
    downloads = [re.search(r'--name\s+"([^"]+)"', command) for command in download_commands]
    downloads = [match.group(1) for match in downloads if match is not None]
    if len(uploads) != 1 or len(downloads) != 1:
        raise Reject("perf-gate-artifact-name", "CI must upload and candidate-fuzz must select exactly one run-scoped perf-gate artifact")
    produced = str(uploads[0].get("with", {}).get("name", ""))
    expected = produced.replace("${{ github.run_id }}", "$run_id").replace("${{ github.run_attempt }}", "$attempt")
    if downloads[0] != expected:
        raise Reject("perf-gate-artifact-name", f"candidate-fuzz selects {downloads[0]!r}, but CI uploads {expected!r}")


PRE_PUBLISH_INVENTORY_NAME = "release-pre-publish-inventory-${{ github.run_id }}-${{ github.run_attempt }}"
PRE_PUBLISH_INVENTORY_PATH = "build/release-final/pre-publish-inventory.json"


def _check_pre_publish_inventory(workflow: str, publisher: dict) -> None:
    uploads = [step for step in _artifact_steps(publisher, "upload")
               if step.get("with", {}).get("name") == PRE_PUBLISH_INVENTORY_NAME]
    steps = publisher.get("steps", [])
    final_gate = [i for i, step in enumerate(steps)
                  if "--check-draft-final" in str(step.get("run", ""))]
    nightly = [i for i, step in enumerate(steps)
               if step.get("name") == "Require the successful exact-tree nightly ASan replay"]
    publish = [i for i, step in enumerate(steps)
               if step.get("name") == "Publish the one qualified draft"]
    if len(uploads) != 1 or len(final_gate) != 1 or len(nightly) != 1 or len(publish) != 1:
        raise Reject("pre-publish-inventory-order", "the publisher needs one inventory upload between final-gate and nightly-gate")
    upload = uploads[0]
    inputs = upload.get("with", {})
    if (inputs.get("path") != PRE_PUBLISH_INVENTORY_PATH or inputs.get("if-no-files-found") != "error"
            or str(inputs.get("retention-days")) != "90"
            or not final_gate[0] < steps.index(upload) < nightly[0] < publish[0]
            or steps.index(upload) != final_gate[0] + 1):
        raise Reject("pre-publish-inventory-order", "the sorted inventory artifact must be required directly after final-gate and before publication")


# Release reuses a successful rehearsal receipt for the exact tag tree. Paired wall-clock timing itself is advisory,
# so rehearsal producer jobs have no decision input or tokened measurement-fetch step.
PERFORMANCE_TOKEN_STEPS = {
    ("release", "candidate-performance"): "Fetch the newest successful rehearsal run's performance receipt for this tag",
}
_GH_READ = re.compile(r"gh\s+run\s+(?:view|download|list)\b")
# The two read-only listings the rehearsal-reuse selection judges (WR-01): the rehearsal workflow's successful runs on this tag's
# branch, and one run's artifacts. Any other `gh api` form, method flag or path stays a repository-write/API command.
_GH_API_READ = re.compile(r'gh\s+api\s+"repos/\$GITHUB_REPOSITORY/actions/(?:workflows/release-rehearsal\.yml/runs\?[A-Za-z0-9_=&/$]+'
                          r'|runs/\$run_id/artifacts\?per_page=100)"')


def _gh_reads(text: str, replacement: str) -> str:
    return _GH_API_READ.sub(replacement, _GH_READ.sub(replacement, text))


def _check_unprivileged(workflow: str, tree: dict, job_id: str) -> None:
    """A producer runs subject code with a read-only job token and no token it could use or leak."""
    job = tree["jobs"][job_id]
    token_step = PERFORMANCE_TOKEN_STEPS.get((workflow, job_id))
    perms = _permissions(job, tree.get("permissions", {}))
    if _writes(perms):
        raise Reject("producer-write-authority", f"{_where(workflow, job_id)} runs producer work with write authority")
    allowed = {"contents": "read", "actions": "read"} if token_step else {"contents": "read"}
    if token_step and perms != allowed:
        raise Reject("producer-permissions", f"{_where(workflow, job_id)} must hold exactly contents: read and actions: read")
    if "permissions" in job and perms != allowed:
        raise Reject("producer-permissions", f"{_where(workflow, job_id)} must hold only contents: read")
    scanned = {k: v for k, v in job.items() if k != "name"}
    steps = [dict(step) for step in job.get("steps", [])]
    if token_step:
        holders = [step for step in steps if step.get("name") == token_step]
        if len(holders) != 1 or holders[0].get("env", {}).get("GH_TOKEN") != "${{ github.token }}":
            raise Reject("producer-token", f"{_where(workflow, job_id)} step {token_step!r} must be the one step holding GH_TOKEN: ${{{{ github.token }}}}")
        holder = holders[0]
        holder["env"] = {key: value for key, value in holder["env"].items() if key != "GH_TOKEN"}
        if _TOKEN.search(str(holder.get("run", ""))) or SUBJECT_EXECUTION.search(_gh_reads(str(holder.get("run", "")), "")):
            raise Reject("producer-token", f"{_where(workflow, job_id)} step {token_step!r} runs tagged-tree code while holding the token")
        holder["run"] = _gh_reads(str(holder.get("run", "")), "gh-read")
        scanned = {k: (steps if k == "steps" else v) for k, v in scanned.items()}
    if any(_TOKEN.search(text) for text in _strings(scanned)):
        raise Reject("producer-token", f"{_where(workflow, job_id)} references the job token or a secret")
    if any(_WRITE_COMMAND.search(step.get("run", "")) for step in steps):
        raise Reject("producer-write-command", f"{_where(workflow, job_id)} runs a repository-write or API command")


def _check_trusted_checkout(workflow: str, job_id: str, job: dict, expected_ref: str, expected_path: str,
                            optional: bool = False) -> None:
    """A judge, reader or attacher checks out only the trusted workflow revision, never the subject ref."""
    steps = _checkouts(job)
    if optional and not steps:
        return
    if len(steps) != 1:
        raise Reject("judge-trust", f"{_where(workflow, job_id)} needs exactly one trusted checkout")
    inputs = steps[0].get("with", {})
    if inputs.get("ref") != expected_ref or inputs.get("path") != expected_path:
        raise Reject("judge-trust", f"{_where(workflow, job_id)} trusted checkout must be ref {expected_ref} at path {expected_path}")


def _require_needs(workflow: str, job_id: str, job: dict, needed: set[str], code: str) -> None:
    missing = needed - _needs(job)
    if missing:
        raise Reject(code, f"{_where(workflow, job_id)} must depend on {sorted(missing)}")


def _require_job(workflow: str, tree: dict, job_id: str) -> dict:
    job = tree["jobs"].get(job_id)
    if job is None:
        raise Reject("workflow-job-missing", f"{workflow} is missing job {job_id}")
    return job



# --------------------------------------------------------------------------- shell intent
# A bounded reader for the plain bash these workflows use. It recovers commands, their enclosing
# if/loop/function/group frames, list connectors and `|| ...` guards so that a required command can be
# proved reachable and fatal. Anything it cannot place (case, background jobs, unterminated quotes) is
# rejected as ambiguous rather than guessed.
_WORD_END = set(" \t\n;&|()<>")
_REDIRECTS = {">", ">>", "<", "<<", "<<-", "<<<", ">&", "<&", "&>"}


def _ambiguous(what: str) -> Reject:
    return Reject("shell-unsupported", what)


def _match(text: str, start: int, opener: str, closer: str) -> int:
    depth = 0
    i = start
    while i < len(text):
        c = text[i]
        if c in "'\"":
            end = text.find(c, i + 1)
            if end < 0:
                raise _ambiguous("unterminated quote")
            i = end
        elif c == opener:
            depth += 1
        elif c == closer:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise _ambiguous(f"unterminated {opener}{closer}")


def _tokens(script: str, *, extended: bool = False, heredoc_log: list | None = None) -> list[tuple[str, str]]:
    """Shell words and operators. `extended` is used only by the token-step judge: it also reads `(( ))` commands and
    `name=( ... )` arrays as single words and logs every heredoc as (delimiter, quoted, body) in `heredoc_log`."""
    out: list[tuple[str, str]] = []
    heredocs: list[tuple[str, bool, bool]] = []
    i, n = 0, len(script)
    while i < n:
        c = script[i]
        if c == "\\" and script[i + 1 : i + 2] == "\n":
            i += 2
        elif c in " \t":
            i += 1
        elif c == "\n":
            out.append(("op", "\n"))
            i += 1
            for delimiter, strip, quoted in heredocs:
                body: list[str] = []
                while i < n:
                    end = script.find("\n", i)
                    line = script[i : end if end >= 0 else n]
                    i = end + 1 if end >= 0 else n
                    if (line.strip() if strip else line) == delimiter:
                        break
                    body.append(line)
                if heredoc_log is not None:
                    heredoc_log.append((delimiter, quoted, "\n".join(body)))
            heredocs = []
        elif c == "#":
            while i < n and script[i] != "\n":
                i += 1
        elif extended and script.startswith("((", i):
            k = _match(script, i, "(", ")")
            if script[k - 1] != ")":
                raise _ambiguous("unreadable (( )) command")
            out.append(("w", script[i : k + 1]))
            i = k + 1
        elif c in ";&|<>()":
            op = next((cand for cand in ("<<<", "<<-", "&&", "||", ";;", ">>", "<<", ">&", "<&", "&>") if script.startswith(cand, i)), c)
            out.append(("op", op))
            i += len(op)
            if op in ("<<", "<<-"):
                j = i
                while j < n and script[j] in " \t":
                    j += 1
                k = j
                while k < n and script[k] not in " \t\n;&|()<>":
                    k += 1
                raw = script[j:k]
                heredocs.append((raw.strip("'\""), op == "<<-", any(ch in raw for ch in "'\"\\")))
        else:
            parts: list[str] = []
            while i < n:
                c = script[i]
                if c == "'":
                    end = script.find("'", i + 1)
                    if end < 0:
                        raise _ambiguous("unterminated quote")
                    parts.append(script[i + 1 : end])
                    i = end + 1
                elif c == '"':
                    j = i + 1
                    while j < n and script[j] != '"':
                        if script[j] == "\\" and j + 1 < n:
                            parts.append(script[j + 1] if script[j + 1] in '"\\$`' else script[j : j + 2])
                            j += 2
                        elif script[j] == "$" and script[j + 1 : j + 2] in ("(", "{"):
                            opener, closer = ("(", ")") if script[j + 1] == "(" else ("{", "}")
                            k = _match(script, j + 1, opener, closer)
                            parts.append(script[j : k + 1])
                            j = k + 1
                        else:
                            parts.append(script[j])
                            j += 1
                    if j >= n:
                        raise _ambiguous("unterminated quote")
                    i = j + 1
                elif c == "\\" and i + 1 < n:
                    parts.append(script[i + 1])
                    i += 2
                elif c == "$" and script[i + 1 : i + 2] in ("(", "{"):
                    opener, closer = ("(", ")") if script[i + 1] == "(" else ("{", "}")
                    k = _match(script, i + 1, opener, closer)
                    parts.append(script[i : k + 1])
                    i = k + 1
                elif c == "`":
                    end = script.find("`", i + 1)
                    if end < 0:
                        raise _ambiguous("unterminated backtick")
                    parts.append(script[i : end + 1])
                    i = end + 1
                elif extended and c == "(" and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\+?=", "".join(parts)):
                    k = _match(script, i, "(", ")")
                    parts.append(script[i : k + 1])
                    i = k + 1
                elif c in _WORD_END:
                    break
                else:
                    parts.append(c)
                    i += 1
            word = "".join(parts)
            if word.isdigit() and i < n and script[i] in "<>":
                continue  # file-descriptor prefix of a redirection
            out.append(("w", word))
    return out


class Event:
    __slots__ = ("words", "assigns", "frames", "connector", "guard", "index", "line_end")

    def __init__(self, words, assigns, frames, connector, index):
        self.words, self.assigns, self.frames, self.connector, self.index = words, assigns, frames, connector, index
        self.guard: list[list[str]] = []  # commands on the right of `||` that decide what a failure does


def _const(words: list[str]):
    """True/False for a literal condition, None when it depends on runtime state."""
    if words in (["true"], [":"]):
        return True
    if words == ["false"]:
        return False
    body = words
    if body and body[0] in ("[[", "[", "test"):
        body = body[1:-1] if body[0] in ("[[", "[") else body[1:]
        if len(body) == 3 and not any("$" in w or "`" in w for w in body):
            left, op, right = body
            if op in ("==", "=", "-eq"):
                return left == right
            if op in ("!=", "-ne"):
                return left != right
    return None


def shell_events(script: str, *, extended: bool = False) -> list[Event]:
    tokens = _tokens(script, extended=extended)
    events: list[Event] = []
    frames: list[dict] = []
    state = {"cur": [], "connector": None, "last": None, "or_owner": None, "or_depth": 0, "func": None, "skip": False,
             "force_conn": None}

    def snapshot():
        return tuple((f["kind"], f["phase"], f["dead"], f.get("name", "")) for f in frames)

    def emit(words: list[str], connector):
        assigns = []
        while words and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\+?=.*" if extended else r"[A-Za-z_][A-Za-z0-9_]*=.*", words[0], re.S if extended else 0):
            assigns.append(words.pop(0))
        if not words and not assigns:
            return
        if connector is None and state["force_conn"]:
            connector, state["force_conn"] = state["force_conn"], None
        event = Event(list(words), assigns, snapshot(), connector, len(events))
        events.append(event)
        state["last"] = event
        if connector == "||" and state["or_owner"] is None and state["prev"] is not None:
            state["or_owner"], state["or_depth"] = state["prev"], len(frames)
        if state["or_owner"] is not None and event is not state["or_owner"] and words:
            state["or_owner"].guard.append(list(words))
        if frames and frames[-1]["kind"] in ("if", "loop") and frames[-1]["phase"] in ("cond", "header") and words:
            frames[-1].setdefault("cond", []).append(list(words))

    state["prev"] = None

    def command(words: list[str], connector):
        if not words:
            return
        head = words[0]
        if head in ("case", "function", "select", "coproc"):
            raise _ambiguous(f"unsupported shell construct {head}")
        if head == "if":
            frames.append({"kind": "if", "phase": "cond", "dead": False, "const": None})
            return command(words[1:], connector) if len(words) > 1 else None
        if head == "elif":
            frames[-1].update(phase="cond", dead=False, const=None, cond=[])
            return command(words[1:], connector) if len(words) > 1 else None
        if head == "then":
            frame = frames[-1]
            conds = frame.get("cond", [])
            frame["const"] = _const(conds[0]) if len(conds) == 1 else None
            frame.update(phase="then", dead=frame["const"] is False)
            return command(words[1:], connector) if len(words) > 1 else None
        if head == "else":
            frame = frames[-1]
            frame.update(phase="else", dead=frame["const"] is True)
            return command(words[1:], connector) if len(words) > 1 else None
        if head == "fi":
            frames.pop()
            return
        if head in ("for", "while", "until"):
            frames.append({"kind": "loop", "phase": "header", "dead": False})
            if head != "for" and len(words) > 1:
                emit(list(words[1:]), connector)
            return
        if head == "do":
            frames[-1]["phase"] = "body"
            return command(words[1:], connector) if len(words) > 1 else None
        if head == "done":
            frames.pop()
            return
        if head == "{":
            name = state["func"]
            frames.append({"kind": "func" if name else "group", "phase": "body", "dead": False, "name": name or ""})
            state["func"] = None
            if len(words) == 1 and connector == "||":
                state["force_conn"] = connector
            return command(words[1:], connector) if len(words) > 1 else None
        if head == "}":
            frames.pop()
            return
        emit(list(words), connector)

    def flush(next_connector):
        words, connector = state["cur"], state["connector"]
        state["cur"] = []
        command(words, connector)
        state["prev"] = state["last"]
        state["connector"] = next_connector

    i = 0
    while i < len(tokens):
        kind, value = tokens[i]
        if state["skip"]:
            state["skip"] = False
            i += 1
            continue
        if kind == "w":
            state["cur"].append(value)
        elif value in _REDIRECTS:
            state["skip"] = True
        elif value == "(":
            if len(state["cur"]) == 1 and tokens[i + 1 : i + 2] == [("op", ")")]:
                state["func"] = state["cur"][0]
                state["cur"] = []
                i += 1
            else:
                raise _ambiguous("subshells are unsupported")
        elif value in ("&&", "||", "|"):
            flush(value)
        elif value in ("\n", ";"):
            flush(None)
            state["last"] = None if value == "\n" or True else state["last"]
            state["prev"] = None
            if state["or_owner"] is not None and len(frames) <= state["or_depth"]:
                state["or_owner"] = None
        elif value in ("&", ";;", ")", "&>"):
            raise _ambiguous(f"unsupported shell operator {value}")
        i += 1
    flush(None)
    if frames:
        raise _ambiguous("unterminated shell block")
    return events


_ERREXIT_OFF = re.compile(r"^\+[a-zA-Z]*e[a-zA-Z]*$")


def _ignores_failure(event: Event) -> bool:
    if not event.guard:
        return False
    return not any(words[0] in ("exit", "return") and len(words) > 1 and words[1] != "0" for words in event.guard) \
        and not any(words == ["false"] for words in event.guard)


def _reachable(event: Event, events: list[Event], conditional: bool, errexit_off: bool, _seen=()) -> bool:
    for kind, phase, dead, name in event.frames:
        if dead:
            return False
        if kind == "func":
            if name in _seen or not any(
                other.words and other.words[0] == name and other is not event
                and _reachable(other, events, conditional, errexit_off, _seen + (name,)) for other in events
            ):
                return False
        elif kind in ("if", "loop"):
            if not conditional or phase in ("cond", "header"):
                return False
        elif kind == "group" and not conditional:
            return False
    if event.connector in ("&&", "||") or _ignores_failure(event):
        return False
    for earlier in events[: event.index]:
        if earlier.frames or earlier.connector:
            continue
        if earlier.words[:1] in (["exit"], ["return"]):
            return False
        if not errexit_off and earlier.words[:1] == ["set"] and any(_ERREXIT_OFF.match(w) or w == "+o" for w in earlier.words[1:]):
            return False
    return True


def expected_command(text: str) -> tuple[list[str], list[str]]:
    events = shell_events(text)
    return events[0].words, events[0].assigns


def _const_false(expression) -> bool:
    text = re.sub(r"^\$\{\{|\}\}$", "", str(expression).strip()).strip()
    return text in ("false", "0", "''", '""', "null") or bool(re.match(r"^false\s*&&", text))


def _check_disabled(workflow: str, tree: dict) -> None:
    for job_id, job in tree["jobs"].items():
        if _const_false(job["if"]) if "if" in job else False:
            raise Reject("disabled-gate", f"{_where(workflow, job_id)} is disabled by a constant-false condition")
        for step in job.get("steps", []):
            if "if" in step and _const_false(step["if"]):
                raise Reject("disabled-gate", f"{_where(workflow, job_id)} step {step.get('name', '?')!r} is disabled by a constant-false condition")


_DOWNLOAD_TOOLS = {"curl", "wget"}


def _check_bounded_downloads(workflow: str, tree: dict) -> None:
    """Artifact downloads go through the bounded streaming helper; a bare curl or wget has no time or byte contract."""
    for job_id, job in tree["jobs"].items():
        for step in job.get("steps", []):
            for event in _step_events(step):
                if event.words and event.words[0].rsplit("/", 1)[-1] in _DOWNLOAD_TOOLS:
                    raise Reject("unbounded-download", f"{_where(workflow, job_id)} downloads with {event.words[0]!r}; use download-release-artifact.py")


def _runs_under_errexit(step: dict) -> bool:
    shell = str(step.get("shell", "bash")).strip()
    return shell in ("bash", "bash -e {0}", "bash --noprofile --norc -eo pipefail {0}") and str(step.get("continue-on-error", "false")).lower() in ("", "false")


def _step_events(step: dict) -> list[Event]:
    try:
        return shell_events(step.get("run", ""))
    except Reject:
        return []


def require_call(workflow: str, job_id: str, job: dict, command_text: str, *, conditional: bool = False,
                 errexit_off: bool = False, status_var: str = "", after_step: int = 0, allow_always: bool = False,
                 contains: tuple[str, ...] = (), step_guard: str = "") -> tuple[int, int]:
    """Prove the job runs `command_text` as a reachable, fatal statement; return its (step, statement) position."""
    words, assigns = expected_command(command_text)
    for number, step in enumerate(job.get("steps", [])):
        always = allow_always and str(step.get("if", "")).strip() in ("always()", "${{ always() }}")
        guard_matches = _normalise_if(step.get("if", "")) == step_guard if step_guard else "if" not in step or always
        if number < after_step or not guard_matches or not _runs_under_errexit(step) or not step.get("run"):
            continue
        events = _step_events(step)
        for event in events:
            if event.words[: len(words)] != words or not set(assigns) <= set(event.assigns):
                continue
            if not set(contains) <= set(event.words):
                continue
            if not _reachable(event, events, conditional, errexit_off):
                continue
            if status_var:
                following = events[event.index + 1] if event.index + 1 < len(events) else None
                if not (following and not following.words and f"{status_var}=$?" in following.assigns):
                    continue
                if not any(e.words[:3] == ["test", f"${status_var}", "-eq"] and e.words[3:4] == ["0"]
                           and _reachable(e, events, False, True) for e in events[event.index + 1 :]):
                    continue
            return number, event.index
    raise Reject("required-command-not-executed", f"{_where(workflow, job_id)} does not run a reachable, fatal: {command_text}")


def _check_ignored_failures(workflow: str, tree: dict) -> None:
    for job_id, job in tree["jobs"].items():
        if str(job.get("continue-on-error", "false")).lower() not in ("", "false"):
            raise Reject("ignored-gate", f"{_where(workflow, job_id)} ignores job failure with continue-on-error")
        for number, step in enumerate(job.get("steps", [])):
            if str(step.get("continue-on-error", "false")).lower() in ("", "false"):
                continue
            step_id = step.get("id", "")
            if (step_id == "installed_inventory" and
                    step.get("name") == "Capture installed CTest inventory for Phase 28" and
                    step.get("run") == "ctest --test-dir build --show-only=json-v1 > build/phase28-installed-inventory.json" and
                    _normalise_if(step.get("if", "")) == CI_QUALIFICATION_PUSH):
                gates = [later for later in job["steps"][number + 1 :]
                         if later.get("name") == "Require Phase 28 qualification inventory capture"]
                expected_env = {
                    "INSTALLED_INVENTORY_OUTCOME": "${{ steps.installed_inventory.outcome }}",
                    "REQUIRED_INVENTORY_OUTCOME": "${{ steps.required_inventory.outcome }}",
                    "FULL_CTEST_OUTCOME": "${{ steps.full_ctest.outcome }}",
                }
                expected_run = (
                    'test "$INSTALLED_INVENTORY_OUTCOME" = success\n'
                    'test "$REQUIRED_INVENTORY_OUTCOME" = success\n'
                    'test "$FULL_CTEST_OUTCOME" = success'
                )
                if (len(gates) == 1 and _normalise_if(gates[0].get("if", "")) ==
                        "always() && " + CI_QUALIFICATION_PUSH and
                        gates[0].get("env") == expected_env and gates[0].get("run") == expected_run and
                        "continue-on-error" not in gates[0]):
                    continue
            gate_vars = [key for later in job["steps"][number + 1 :] for key, value in later.get("env", {}).items()
                         if step_id and value == "${{ steps." + step_id + ".outcome }}"]
            gated = False
            for var in gate_vars:
                try:
                    require_call(workflow, job_id, job, f'test "${var}" = success', after_step=number + 1, allow_always=True)
                    gated = True
                except Reject:
                    continue
            if not gated:
                raise Reject("ignored-gate", f"{_where(workflow, job_id)} step {step.get('name', '?')!r} continues on error without a fatal outcome gate")



_TRUSTED_OPERANDS = ("trusted/", "$RUNNER_TEMP/", "build/verify-release-gates.sh")
_BUILD_TOOLS = {"cmake", "ctest", "make", "ninja", "cc", "gcc", "clang"}


def _check_no_subject_execution(workflow: str, job_id: str, job: dict) -> None:
    """A write-holding judge runs interpreters only on trusted-checkout files, inline stdin, or files cut from
    the trusted workflow revision; never on a script or build tool from the tagged workspace."""
    for step in job.get("steps", []):
        for event in shell_events(step.get("run", "")):
            if not event.words:
                continue
            head = event.words[0]
            if head in _BUILD_TOOLS or head.startswith((".", "tests/", ".github/", "build/")):
                raise Reject("subject-judge-execution", f"{_where(workflow, job_id)} executes {head!r} from the tagged workspace under write authority")
            if head in ("bash", "sh", "python3", "python"):
                if any(word in ("-c", "-m") for word in event.words[1:]):
                    continue
                operands = [word for word in event.words[1:] if word == "-" or not word.startswith("-")]
                script = operands[0] if operands else "-"
                if script != "-" and not script.startswith(_TRUSTED_OPERANDS):
                    raise Reject("subject-judge-execution", f"{_where(workflow, job_id)} runs {script!r}, which is not trusted judge code")


# A run body that builds or runs code from the tagged workspace: a build tool as a command, or a tests/scripts path.
SUBJECT_EXECUTION = re.compile(r"(?m)(?:^|[\s;&|(])(?:cmake|ctest|make|ninja)\s|(?:^|[\s\"'=])(?:\./)?tests/scripts/")
_TOKEN_NAMES = ("GH_TOKEN", "GITHUB_TOKEN")


def _names_token(env) -> bool:
    return isinstance(env, dict) and any(key in _TOKEN_NAMES or _TOKEN.search(str(value)) for key, value in env.items())


def _check_token_scope(workflow: str, job_id: str, job: dict) -> None:
    """A job that runs tagged-tree code must not hold the write token job-wide; only gh steps may carry it."""
    if _names_token(job.get("env", {})):
        raise Reject("token-scope", f"{_where(workflow, job_id)} declares GH_TOKEN or GITHUB_TOKEN at job level; scope it to the gh steps")


def _check_token_subject_execution(workflow: str, job_id: str, job: dict, job_wide: bool = False) -> None:
    """No step that holds the token (its own env, or every step when the job holds it) builds or runs tagged code."""
    for step in job.get("steps", []):
        if (job_wide or _names_token(step.get("env", {}))) and SUBJECT_EXECUTION.search(step.get("run", "")):
            raise Reject("token-subject-execution", f"{_where(workflow, job_id)} step {step.get('name', '?')!r} holds the token and runs build or tagged-script commands")


# Plain command words a tokened residual step may run. Enumerated from the real release.yml with the extended parser
# (heads of every step that holds the token in the five residual-role jobs, plus the heads nested in $(...) and
# backtick bodies). None of them runs a program named by its own operands: that rules out bash, sh, python*, node,
# the build tools, eval, exec, source, env, xargs, command, builtin, timeout, nohup, find and any word that holds a
# slash, a dollar sign or a backtick. `gh`, `jq` and `sed` can still execute code through their own features; that
# is the residual GR-WR-03(a)-R, not judged here.
TOKEN_STEP_COMMANDS = frozenset({
    "gh", "jq", "cmp", "echo", "printf", "set", "exit", "mkdir", "cp", "cat", "read", "basename", "base64", "head", "sed",
})
# Operands a tokened residual step may hand to bash or python3: the trusted workflow checkout, and the one
# verifier cut from the workflow revision into the build directory. The build/ entry is equality, not a prefix.
TOKEN_STEP_TRUSTED_OPERANDS = ("trusted/", "build/verify-release-gates.sh")


def _backticks(word: str) -> list[str]:
    """Bodies of the backtick substitutions in one shell word; an unpaired backtick cannot be judged."""
    parts = word.split("`")
    if len(parts) % 2 == 0:
        raise Reject("token-subject-execution", f"unpaired backtick in word {word!r}")
    return parts[1::2]


def _token_trusted_operand(word: str) -> bool:
    if ".." in word.split("/"):
        return False
    return word == TOKEN_STEP_TRUSTED_OPERANDS[1] or word.startswith(TOKEN_STEP_TRUSTED_OPERANDS[0])


def _token_command_allowed(words: list[str]) -> bool:
    head = words[0]
    if head in TOKEN_STEP_COMMANDS:
        return True
    if head == "git":
        return (len(words) == 3 and words[1] == "show" and words[2].startswith("${GITHUB_SHA}:")) or words[1:2] in (["rev-parse"], ["status"])
    if head == "bash":
        return len(words) > 1 and _token_trusted_operand(words[1])
    if head == "python3":
        at = 1
        while at < len(words) and words[at] == "-I":
            at += 1
        return at < len(words) and (words[at] == "-" or _token_trusted_operand(words[at]))
    return False


def _token_step_commands(script: str) -> list[list[str]]:
    """Every command the script runs, including those nested in $(...) and backtick bodies of any word, as word lists.
    Anything the reader cannot place is rejected (fail closed): the default reader's empty answer must not read as safe."""
    heredocs: list[tuple[str, bool, str]] = []
    try:
        events = shell_events(script, extended=True)
        tokens = _tokens(script, extended=True, heredoc_log=heredocs)
    except Reject as exc:
        raise Reject("token-subject-execution", f"a tokened step cannot be read, so it cannot be judged: {exc}") from None
    found: list[list[str]] = []
    in_conditional = False
    for event in events:
        words = event.words
        if not words:
            continue  # bare assignment
        if in_conditional or words[0] == "[[":
            # `[[ a && b ]]` arrives split at && and ||; the operands are not commands.
            in_conditional = words[-1] != "]]"
        elif not words[0].startswith("(("):
            found.append(words)
    if in_conditional:
        raise Reject("token-subject-execution", "a tokened step opens [[ without closing it")
    for delimiter, quoted, body in heredocs:
        if not quoted and ("$(" in body or "`" in body):
            raise Reject("token-subject-execution", f"unquoted heredoc {delimiter!r} expands a command substitution")
    for kind, word in tokens:
        if kind == "w":
            for body in [*_substitutions(word), *_backticks(word)]:
                found.extend(_token_step_commands(body))
    return found


# Defense in depth for the command-execution channel only. It judges which command heads a token-holding step runs,
# not what an allowlisted program does with its own features (script sources read from data, writes into trusted
# paths, environment hijack, gh alias or extension, arithmetic evaluation, sed e); those stay the owner-decided
# residual LIM-RESIDUAL-WRITE-JOBS, whose structural fix is removing the token from jobs that read the tagged tree.
def _check_token_step_commands(workflow: str, job_id: str, job: dict, job_wide: bool = False) -> None:
    for step in job.get("steps", []):
        if not ((job_wide or _names_token(step.get("env", {}))) and step.get("run")):
            continue
        where = f"{_where(workflow, job_id)} step {step.get('name', '?')!r} holds the token"
        try:
            commands = _token_step_commands(str(step["run"]))
        except Reject as exc:
            raise Reject("token-subject-execution", f"{where}: {exc}") from None
        for words in commands:
            if not _token_command_allowed(words):
                raise Reject("token-subject-execution", f"{where} and runs {words[0]!r}, which is not an allowed tokened-step command")


def _check_trusted_overlay(workflow: str, job_id: str, job: dict, paths: tuple[str, ...]) -> None:
    """Each tagged-tree verifier in `paths` is replaced by the workflow commit's copy in an earlier, unconditional,
    fatal step than the first step that invokes any of them. verify-release-candidate.sh runs the others, so
    calling it counts as first use of every path."""
    overlay_at = {}
    for path in paths:
        try:
            overlay_at[path] = require_call(workflow, job_id, job, f'git show "${{GITHUB_SHA}}:{path}"')[0]
        except Reject:
            raise Reject("trusted-verifier-overlay", f"{_where(workflow, job_id)} must overlay {path} from GITHUB_SHA in an unconditional step") from None
    last_overlay = max(overlay_at.values())
    names = {path: path.rsplit("/", 1)[-1] for path in paths}
    for number, step in enumerate(job.get("steps", [])):
        if number <= last_overlay:
            # A step the default reader cannot place would hide a verifier call from it (it returns no events), so
            # every step up to the last overlay is read with the extended reader and an unreadable one is refused.
            try:
                events = shell_events(str(step.get("run", "")), extended=True)
            except Reject as exc:
                raise Reject("trusted-verifier-overlay", f"{_where(workflow, job_id)} step {step.get('name', '?')!r} cannot be read, "
                             f"so it cannot be shown to precede the trusted overlay: {exc}") from None
        else:
            events = _step_events(step)
        # The overlay step's own `git show` operand names the verifier without running it.
        used = {path for event in events if event.words[:2] != ["git", "show"] for word in event.words for path in paths
                if word in (path, "./" + path) or _overlay_basename(word) == names[path]}
        if "tests/scripts/verify-release-candidate.sh" in used:
            used = set(paths)
        late = sorted(path for path in used if overlay_at[path] >= number)
        if late:
            raise Reject("trusted-verifier-overlay", f"{_where(workflow, job_id)} step {step.get('name', '?')!r} runs {late[0]} before the trusted overlay")


def _overlay_basename(word: str) -> str:
    """The file name a path word ends in, without quotes or a leading variable such as $DIR or ${DIR}."""
    base = word.strip("'\"").rsplit("/", 1)[-1]
    return re.sub(r"^(?:\$\{[^}]*\}|\$[A-Za-z_][A-Za-z0-9_]*)+", "", base)


# --------------------------------------------------------------------------- policy
REHEARSAL_PRODUCERS = ("corpus", "fuzz", "performance", "perf-gate", "package", "aggregate")
REHEARSAL_FUZZ_ARTIFACT = "rehearsal-fuzz-${{ github.run_id }}-${{ github.run_attempt }}"
DEFAULT_BRANCH_REF = "${{ github.event.repository.default_branch }}"
TRUSTED_SHA_REF = "${{ github.sha }}"

RELEASE_ROLES = {
    "release": "release-please",
    "candidate": "residual",
    "candidate-macos": "residual",
    "candidate-windows": "residual",
    "candidate-platform-manifest": "residual",
    "publish-qualified-release": "residual",
    "candidate-corpus": "producer",
    "candidate-performance": "producer",
    "candidate-libretro": "producer",
    "candidate-fuzz": "trusted-reader",
    "attach-v02-evidence": "attacher",
    "platform-tests": "platform",
    "platform-preview": "platform",
}
# Residual jobs that build or run tagged-tree code while holding contents: write. The overlay paths are the
# tagged-tree verifiers each one must replace with the workflow commit's copy before first use.
_VERIFIER_PAIR = ("tests/scripts/verify-release-candidate.sh", "tests/scripts/verify-v02-consumers.py")
TRUSTED_OVERLAYS = {
    "candidate": ("tests/scripts/verify-release-candidate.sh", "tests/scripts/verify-v02-source-archive.py",
                  "tests/scripts/verify-v02-consumers.py", "tests/scripts/test_installed_host.py",
                  "cmake/VerifyReleaseReceipt.cmake"),
    # verify-release-candidate.sh --extract reaches verify-v02-consumers.py, so both are overlaid before either runs.
    "candidate-macos": (*_VERIFIER_PAIR, "tests/scripts/test_installed_host.py"),
    "candidate-windows": _VERIFIER_PAIR,
}
# Residual jobs that run tagged-tree code: no job-wide token, the token only on gh steps.
RESIDUAL_SUBJECT_JOBS = ("candidate", "candidate-macos", "candidate-windows")
# Residual jobs that keep a job-level token, with the reason. They are not exempt from the step rule: with the
# token job-wide, none of their steps may build or run tagged code.
TOKEN_SCOPE_EXEMPT = {
    "candidate-platform-manifest": "runs only trusted judge code (_check_no_subject_execution and the trusted-checkout rule) "
                                   "and needs the token across its gh-only steps",
    "publish-qualified-release": "runs only trusted judge code (_check_no_subject_execution and the trusted-checkout rule) "
                                 "and needs the token across its gh-only release steps",
}
RELEASE_ARTIFACTS = {
    "candidate-corpus": ("release-evidence-corpus", ("build/cgb-corpus-receipt.json", "build/support-ledger.json")),
    "candidate-performance": ("release-evidence-performance", ("build/v02-performance-receipt.json",)),
    "candidate-libretro": ("release-evidence-libretro", (
        "build/libretro-assets/gabbaboy-libretro-linux-x64.tar.gz",
        "build/libretro-assets/gabbaboy-libretro-linux-x64.tar.gz.sha256",
        "build/libretro-assets/gabbaboy-libretro-linux-x64-build-receipt.json",
    )),
    "candidate-fuzz": ("release-evidence-fuzz", ("build/ci-fuzz/v02-fuzz-receipt.json",
                                                   "build/ci-fuzz/perf-gate/perf-gate-receipt.json",
                                                   "build/ci-fuzz/perf-gate-run.json")),
}
SUBJECT_REF = "${{ env.SOURCE_SHA }}"
JUDGE_CALL_POLICY = "python3 -I trusted-judge/.github/scripts/verify-workflow-policy.py --check --root subject --release-head --git-root trusted-judge"
PRODUCER_SCRIPT = ".github/scripts/produce-release-evidence.sh"
PRODUCER_SCRIPT_REQUIRED = (
    'same_commit "$head" "$source_sha"',
    'same_commit "$tagged" "$source_sha"',
    'git -C "$subject" tag -f "$tag" "$source_sha"',
    "cmake --preset phase1",
    "cmake --build --preset phase1",
    "cmake --install build --prefix build/package-prefix",
    'bash "$gate" --check-v02-evidence "$evidence" "$tag" "$source_sha" "$archive"',
)
_SHARED = "bash " + PRODUCER_SCRIPT
# The rehearsal tag is derived from the rehearsal/vX.Y.Z ref and the tree's own version, never a fixed default (D-28).
_DERIVE_TAG = 'python3 -I tests/scripts/verify-support-ledger.py --derive-rehearsal-tag "$GITHUB_REF_NAME"'
_REHEARSAL_TAG = _SHARED + ' verify-subject --subject . --source-sha "$GITHUB_SHA" --tag "$REHEARSAL_TAG" --local-tag'
_RELEASE_SUBJECT = _SHARED + ' verify-subject --subject . --source-sha "$SOURCE_SHA" --tag "$RELEASE_TAG"'
_CORPUS_BUILD = _SHARED + " corpus-build --subject ."
_LEDGER_BASE = 'python3 -I tests/scripts/verify-support-ledger.py --tag "$RELEASE_TAG" --source-sha "$SOURCE_SHA" --receipt build/cgb-corpus-receipt.json'
# The hosted cumulative performance gate (Phase 16, D-14..D-16): the gate itself and both seeded controls.
PERF_GATE_COMMANDS = (
    "bash tests/scripts/run-perf-gate.sh --gate",
    "bash tests/scripts/run-perf-gate.sh --seeded-regression",
    "bash tests/scripts/run-perf-gate.sh --noop-twin",
    # RM-030: the release gate controls (eight owner-approval and six nightly mutants plus the extras) run beside the gate.
    'python3 -I tests/scripts/verify-release-gates.py --self-test --rev "$GITHUB_SHA"',
)
PERFORMANCE_MEASURE = "bash tests/scripts/measure-release-baseline.sh --qualify-v02 --output build/v02-performance-receipt.json"
PERFORMANCE_UPLOAD = "rehearsal-performance-${{ github.run_id }}-${{ github.run_attempt }}"
REHEARSAL_REQUIRED = {
    "perf-gate": PERF_GATE_COMMANDS,
    "corpus": (
        _DERIVE_TAG,
        _REHEARSAL_TAG,
        _CORPUS_BUILD,
        "python3 -I tests/scripts/verify-cgb-corpus-report.py --begin-run --build-dir build --receipt build/cgb-corpus-receipt.json",
        "python3 -I tests/scripts/verify-cgb-corpus-report.py --from-ctest --build-dir build --receipt build/cgb-corpus-receipt.json",
        "python3 -I tests/scripts/verify-cgb-corpus-claims.py --receipt build/cgb-corpus-receipt.json",
        "python3 -I tests/scripts/verify-support-ledger.py --check-current --receipt build/cgb-corpus-receipt.json",
        "bash .github/scripts/verify-test-inventory.sh",
        _LEDGER_BASE + " --output build/support-ledger.json",
        _LEDGER_BASE + " --verify-sidecar build/support-ledger.json",
    ),
    "fuzz": (
        "GBB_BUILD_DIR=build-asan bash tests/scripts/run-bounded-fuzz.sh --explore --receipt build-asan/v02-fuzz-receipt.json",
        "python3 -I tests/scripts/verify-v02-fuzz.py --verify build-asan/v02-fuzz-receipt.json",
        "GBB_BUILD_DIR=build-asan bash tests/scripts/run-bounded-fuzz.sh --self-test",
    ),
    "performance": (
        "bash tests/scripts/measure-release-baseline.sh --qualify-v02 --output build/v02-performance-receipt.json",
        "python3 -I tests/scripts/verify-v02-performance.py --verify build/v02-performance-receipt.json",
    ),
    "package": (
        _DERIVE_TAG,
        _REHEARSAL_TAG,
        'bash tests/scripts/verify-release-candidate.sh --extract build/gabbaboy-core-linux-x64.tar.gz "$RUNNER_TEMP/v02-extracted"',
        'python3 -I tests/scripts/verify-v02-consumers.py --write-candidate-manifest "$RUNNER_TEMP/candidate-manifest.json" --archive build/gabbaboy-core-linux-x64.tar.gz --source-sha "$SOURCE_SHA" --build-receipt build/release/CMakeCache.txt',
        'python3 -I tests/scripts/verify-v02-consumers.py --prefix "$RUNNER_TEMP/v02-extracted" --archive build/gabbaboy-core-linux-x64.tar.gz --candidate-manifest "$RUNNER_TEMP/candidate-manifest.json" --platform linux-x64 --host-smoke-receipt build/host-smoke-receipt.json --output build/v02-consumer-receipt.json',
        'python3 -I tests/scripts/verify-v02-source-archive.py --archive "$archive" --tag "$RELEASE_TAG" --source-sha "$SOURCE_SHA" --repo . --output build/source-archive-receipt.json',
        'python3 -I tests/scripts/verify-v02-source-archive.py --check-receipt build/source-archive-receipt.json --archive "$archive" --tag "$RELEASE_TAG" --source-sha "$SOURCE_SHA" --repo .',
    ),
    "aggregate": (
        _DERIVE_TAG,
        _REHEARSAL_TAG,
        _CORPUS_BUILD,
        _SHARED + " collect --subject . --output build/evidence",
        _SHARED + ' verify --judge . --subject . --source-sha "$SOURCE_SHA" --tag "$RELEASE_TAG" --evidence build/evidence --archive "$RUNNER_TEMP/source-archive.tar.gz" --rehearsal',
        "python3 -I tests/scripts/verify-cgb-corpus-claims.py --receipt build/cgb-corpus-receipt.json",
        "GBB_BUILD_DIR=build-asan bash tests/scripts/run-bounded-fuzz.sh --explore --receipt build-asan/v02-fuzz-receipt.json",
        "python3 -I tests/scripts/verify-v02-fuzz.py --verify build-asan/v02-fuzz-receipt.json",
        "python3 -I tests/scripts/verify-v02-performance.py --verify build/v02-performance-receipt.json",
    ),
    "judge": (
        JUDGE_CALL_POLICY,
        'python3 -I trusted-judge/tests/scripts/verify-v02-fuzz.py --verify-source rehearsal-evidence/v02-fuzz-receipt.json --source-sha "$GITHUB_SHA"',
        'python3 -I trusted-judge/tests/scripts/verify-support-ledger.py --derive-rehearsal-tag "$GITHUB_REF_NAME" --root subject',
    ),
}
# RM-030 (D-22): the exact-tree nightly ASan replay gate runs from the trusted revision, bound to the tagged source, after the
# final downloaded-byte gate and before the one publication transition.
NIGHTLY_GATE_CALL = ('python3 -I trusted/tests/scripts/verify-release-gates.py --nightly-gate --runs-json "$RUNNER_TEMP/nightly-runs.json" '
                     '--run-json "$RUNNER_TEMP/nightly-run.json" --head "$head" --rev "$SOURCE_SHA" --branch "rehearsal/$RELEASE_TAG" '
                     '--output "$RUNNER_TEMP/nightly-gate-receipt.json"')
_PUBLISH_INVENTORY = 'python3 -I trusted/.github/scripts/verify-published-release-assets.py --inventory "$RUNNER_TEMP/expected-inventory.json" build/release-final'
_PUBLISH_RECOVERY = ('bash trusted/.github/scripts/verify-release-gates.sh --check-recovery "$RELEASE_ID" "$RELEASE_TAG" "$SOURCE_SHA" '
                     '"$RUNNER_TEMP/expected-inventory.json" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" full')
_ATTACH_INVENTORY = ('python3 -I trusted/.github/scripts/verify-published-release-assets.py --inventory "$RUNNER_TEMP/expected-inventory.json" '
                     'build/evidence-corpus/support-ledger.json build/evidence-corpus/cgb-corpus-receipt.json '
                     'build/evidence-fuzz/v02-fuzz-receipt.json build/evidence-performance/v02-performance-receipt.json')
_ATTACH_RECOVERY = ('bash trusted/.github/scripts/verify-release-gates.sh --check-recovery "$release_id" "$RELEASE_TAG" "$SOURCE_SHA" '
                    '"$RUNNER_TEMP/expected-inventory.json" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" subset')
# The GitHub-generated source archive is streamed with a byte and time cap by the standard-library helper; the
# residual candidate job runs the copy cut from the workflow revision, the manifest job the trusted checkout.
_DOWNLOAD_BOUNDS = '--max-bytes 1073741824 --total-timeout 600'
_CANDIDATE_ARCHIVE_DOWNLOAD = ('python3 -I "$RUNNER_TEMP/download-release-artifact.py" "https://github.com/$GH_REPO/archive/refs/tags/$RELEASE_TAG.tar.gz" "$archive" '
                               + _DOWNLOAD_BOUNDS)
_MANIFEST_ARCHIVE_DOWNLOAD = ('python3 -I trusted/.github/scripts/download-release-artifact.py "https://github.com/$GH_REPO/archive/refs/tags/$RELEASE_TAG.tar.gz" '
                              '"$RUNNER_TEMP/source-archive.tar.gz" ' + _DOWNLOAD_BOUNDS)
RELEASE_REQUIRED = {
    "candidate-corpus": (_RELEASE_SUBJECT, _CORPUS_BUILD) + REHEARSAL_REQUIRED["corpus"][2:],
    "candidate-performance": (_RELEASE_SUBJECT,) + REHEARSAL_REQUIRED["performance"],
    "candidate-libretro": (
        'python3 -I -B .github/scripts/package-libretro.py build --source-root . --source-sha "$SOURCE_SHA" --directory build/libretro-assets',
    ),
    "candidate-fuzz": (
        '[[ "$(gh api "repos/$GH_REPO/commits/$RELEASE_TAG" --jq .sha)" == "$SOURCE_SHA" ]]',
        'gh run download "$run_id" --repo "$GH_REPO" --name "v02-fuzz-$run_id-$attempt" --dir build/ci-fuzz',
        'python3 -I tests/scripts/verify-v02-fuzz.py --verify-hosted --source-sha "$SOURCE_SHA" --run-id "$run_id" --attempt "$attempt" --receipt build/ci-fuzz/v02-fuzz-receipt.json --poll-seconds "$HOSTED_POLL_SECONDS"',
        'gh api "repos/$GH_REPO/actions/runs/$run_id" > build/ci-fuzz/perf-gate-run.json',
        'gh run download "$run_id" --repo "$GH_REPO" --name "perf-gate-$run_id-$attempt" --dir build/ci-fuzz/perf-gate',
        'python3 -I tests/scripts/verify-perf-gate.py --verify-receipt build/ci-fuzz/perf-gate/perf-gate-receipt.json --source-sha "$SOURCE_SHA" --run-json build/ci-fuzz/perf-gate-run.json --run-id "$run_id" --attempt "$attempt" --repo .',
    ),
    "candidate-platform-manifest": (
        _MANIFEST_ARCHIVE_DOWNLOAD,
        'bash trusted/.github/scripts/verify-release-gates.sh --check-v02-evidence build/evidence-validation "$RELEASE_TAG" "$SOURCE_SHA" "$RUNNER_TEMP/source-archive.tar.gz"',
    ),
    "publish-qualified-release": (
        'bash trusted/.github/scripts/verify-release-gates.sh --check-draft "$RELEASE_ID" "$RELEASE_TAG" "$SOURCE_SHA"',
        'bash trusted/.github/scripts/verify-release-gates.sh --check-merged-source "$SOURCE_SHA" "$RELEASE_TAG" "$RELEASE_ID" build/release-final/source-receipt.json "$RUNNER_TEMP/verify-release-source-proof.py"',
        'bash trusted/.github/scripts/verify-release-gates.sh --check-draft-final "$RELEASE_ID" "$RELEASE_TAG" "$SOURCE_SHA"',
        "python3 -I trusted/.github/scripts/verify-published-release-assets.py",
        'gh release edit "$RELEASE_TAG" --repo "$GH_REPO" --draft=false --verify-tag',
        _PUBLISH_INVENTORY,
        _PUBLISH_RECOVERY,
    ),
    "attach-v02-evidence": (_ATTACH_INVENTORY, _ATTACH_RECOVERY),
    "candidate": (_CANDIDATE_ARCHIVE_DOWNLOAD,),
}
# Downloaded-byte platform smoke in the residual candidate jobs: (command prefix, words that must also appear).
RELEASE_SMOKE_REQUIRED = {
    "candidate": (
        ("bash tests/scripts/verify-release-candidate.sh --verify", ()),
        ("bash tests/scripts/verify-release-candidate.sh --verify-final", ()),
        ("cmake", ("-P", "cmake/VerifyInstalledPackage.cmake")),
    ),
    "candidate-macos": (
        ('bash "$RUNNER_TEMP/verify-release-gates.sh" --check-digest-sidecar build/downloaded-core/gabbaboy-core-macos-arm64.tar.gz.sha256 build/downloaded-core/gabbaboy-core-macos-arm64.tar.gz', ()),
        ("bash tests/scripts/verify-release-candidate.sh --extract build/downloaded-core/gabbaboy-core-macos-arm64.tar.gz build/extracted-core", ()),
        ("cmake", ("-P", "cmake/VerifyInstalledPackage.cmake")),
        ('GBB_VERIFIED_OUTPUT_DIR="$RUNNER_TEMP/release-player-downloaded" bash tests/scripts/verify-phase3-player.sh --verify-package build/downloaded-player', ()),
    ),
    "candidate-windows": (
        ("bash build/verify-release-gates.sh --check-digest-sidecar build/downloaded/gabbaboy-core-windows-x64.tar.gz.sha256 build/downloaded/gabbaboy-core-windows-x64.tar.gz", ()),
        ("bash tests/scripts/verify-release-candidate.sh --extract build/downloaded/gabbaboy-core-windows-x64.tar.gz build/extracted", ()),
        ("cmake", ("-P", "cmake/VerifyInstalledPackage.cmake")),
    ),
}
# Wiring facts of release.yml that no other table pins, judged from the parsed job: (kind, ...) items per job.
#   ("env", key)                   the job env defines key
#   ("if", fragment)               the job-level if: expression contains fragment
#   ("step-if", step name, frag)   the named step is guarded by an if: expression containing fragment
#   ("call", command, conditional) the job runs command as a reachable, fatal statement (conditional allows branches/loops)
#   ("step-lines", step name, lines) the unconditional, errexit step runs these consecutive non-comment script lines; used only
#                                  where the shell reader rejects the step (the candidate-selection steps use `(( ))`)
_REUSE_MACOS_GUARD = "env.REUSE_MACOS_CANDIDATE != 'true'"
_REUSE_WINDOWS_GUARD = "env.REUSE_WINDOWS_CANDIDATE != 'true'"
# The guard expressions that decide whether a release job or a reuse-sensitive step runs, pinned in normalised form
# (outer ${{ }} removed, whitespace collapsed) and compared for equality: a substring test accepts `|| true` or an
# `always() || ...` rewrite that keeps the old text as a fragment. Key: (job id,) or (job id, step name).
RELEASE_GUARD_EXPRESSIONS = {
    ("candidate",): "always() && ((inputs.retry == true) || (needs.release.result == 'success' && needs.release.outputs.release_created == 'true'))",
    ("candidate-macos",): "always() && needs.candidate.result == 'success' && ((inputs.retry == true) || (needs.release.result == 'success' && needs.release.outputs.release_created == 'true'))",
    ("candidate-windows",): "always() && needs.candidate-macos.result == 'success' && ((inputs.retry == true) || (needs.release.result == 'success' && needs.release.outputs.release_created == 'true'))",
    ("publish-qualified-release",): "always() && needs.candidate.result == 'success' && needs.candidate-macos.result == 'success' && needs.platform-tests.result == 'success' && needs.platform-tests.outputs.platform_verdict == 'pass' && needs.platform-preview.result == 'success' && needs.platform-preview.outputs.platform_verdict == 'pass' && needs.candidate-windows.result == 'success' && needs.candidate-fuzz.result == 'success' && needs.candidate-platform-manifest.result == 'success' && ((inputs.retry == true) || (needs.release.result == 'success' && needs.release.outputs.release_created == 'true'))",
    ("publish-qualified-release", "Publish the one qualified draft"): "env.RELEASE_TAG != 'v0.7.1'",
    ("candidate-macos", "Build and package macOS arm64 core once"): _REUSE_MACOS_GUARD,
    ("candidate-macos", "Build pinned SDL player and verify extracted package"): _REUSE_MACOS_GUARD,
    ("candidate-macos", "Attach macOS candidate bytes to the unpublished draft"): _REUSE_MACOS_GUARD,
    ("candidate-windows", "Build and package Windows x64 core once"): _REUSE_WINDOWS_GUARD,
    ("candidate-windows", "Attach Windows bytes to the unpublished draft"): _REUSE_WINDOWS_GUARD,
}
LEGACY_PUBLICATION_GUARD = RELEASE_GUARD_EXPRESSIONS[("publish-qualified-release", "Publish the one qualified draft")]
LIBRETRO_BUILD_CALL = ('python3 -I -B .github/scripts/package-libretro.py build --source-root . '
                       '--source-sha "$SOURCE_SHA" --directory build/libretro-assets')
LIBRETRO_VERIFY_CALL = ('python3 -I trusted/.github/scripts/package-libretro.py verify --source-root trusted '
                        '--source-sha "$SOURCE_SHA" --directory ')


def _normalise_if(expression) -> str:
    text = str(expression).strip()
    wrapped = re.fullmatch(r"\$\{\{(.*)\}\}", text, re.S)
    return " ".join((wrapped.group(1) if wrapped else text).split())


RELEASE_PRESENCE = {
    "candidate": (
        ("if", "needs.release.outputs.release_created == 'true'"),
        ("env", "RETRY"),
        ("call", 'api_commit=$(gh api "repos/$GH_REPO/commits/$RELEASE_TAG" --jq \'.sha\')', False),
        ("call", 'draft=$(jq --arg tag "$RELEASE_TAG" -r \'.[] | select(.tag_name == $tag) | .draft\' <<<"$release_json")', False),
        ("call", 'prs=$(gh api "repos/$GH_REPO/commits/$SOURCE_SHA/pulls")', False),
        ("call", 'required=$(gh pr checks "$pr_number" --required --json name,bucket)', False),
    ),
    "candidate-macos": (
        ("step-if", "Build and package macOS arm64 core once", _REUSE_MACOS_GUARD),
        ("step-if", "Build pinned SDL player and verify extracted package", _REUSE_MACOS_GUARD),
        ("step-if", "Attach macOS candidate bytes to the unpublished draft", _REUSE_MACOS_GUARD),
        ("step-lines", "Select a complete existing macOS candidate or a clean build",
         ('echo "Draft contains a partial macOS candidate asset set; refusing to rebuild or replace bytes." >&2', "exit 1")),
        ("call", 'gh release download "$RELEASE_TAG" --repo "$GH_REPO" --pattern gabbaboy-preview-macos-arm64.tar.gz', False),
    ),
    "candidate-windows": (
        ("step-if", "Build and package Windows x64 core once", _REUSE_WINDOWS_GUARD),
        ("step-if", "Attach Windows bytes to the unpublished draft", _REUSE_WINDOWS_GUARD),
        ("step-lines", "Select an existing Windows archive or a clean build",
         ('echo "Draft contains a partial Windows candidate asset set; refusing to rebuild or replace bytes." >&2', "exit 1")),
        ("call", 'cmake -S "tests/consumers/$language" -B "build/consumer-work/$language" -G "Visual Studio 17 2022" -A x64', True),
    ),
    "candidate-platform-manifest": (
        ("call", 'gh release upload "$RELEASE_TAG" build/candidate-platform-manifest.json --repo "$GH_REPO"', True),
    ),
}
# Hosted Mac qualification uses the pinned Apple silicon macOS 15 image in all five producer/consumer jobs.
MACOS_QUALIFICATION_RUNNER = "macos-15"
MACOS_QUALIFICATION_JOBS = {
    ("ci.yml", "native-macos"): MACOS_QUALIFICATION_RUNNER,
    ("ci.yml", "macos-player-package"): MACOS_QUALIFICATION_RUNNER,
    ("preview.yml", "installed-package-smoke-macos-arm64"): MACOS_QUALIFICATION_RUNNER,
    ("ci.yml", "player-package-smoke-macos"): MACOS_QUALIFICATION_RUNNER,
    ("release.yml", "candidate-macos"): MACOS_QUALIFICATION_RUNNER,
}
RELEASE_MACOS_BUILD_STEP = "Build and package macOS arm64 core once"
RELEASE_MACOS_RECEIPT_PATH = "build/gabbaboy-build-receipt-macos-arm64.json"
RELEASE_MACOS_RECEIPT_PRODUCER = r'''import json, os, pathlib, platform, subprocess
cc = subprocess.run(["cc", "--version"], check=True, text=True, capture_output=True).stdout.splitlines()[0]
cmake = subprocess.run(["cmake", "--version"], check=True, text=True, capture_output=True).stdout.splitlines()[0]
pathlib.Path("build/gabbaboy-build-receipt-macos-arm64.json").write_text(json.dumps({
    "schema_version": 1, "platform": "macos-arm64", "runner": "macos-15",
    "os": platform.platform(), "architecture": platform.machine(), "compiler": cc,
    "cmake": cmake, "configuration": "Release", "source_sha": os.environ["SOURCE_SHA"]
}, indent=2) + "\n")'''
# Hosted runner images of the native downloaded-archive lanes; a silently different image changes what was qualified.
RELEASE_RUNNERS = {"candidate-macos": MACOS_QUALIFICATION_RUNNER, "candidate-windows": "windows-2022"}
# The only events that may start release.yml: it is a reusable workflow, so a privileged event of its own
# (pull_request_target, release, push) would run the draft-writing jobs outside the release-please entrypoint.
RELEASE_TRIGGERS = frozenset({"workflow_call"})
# The one caller of release.yml, so that release-please outputs and the candidate jobs run in a single workflow run.
RELEASE_ENTRYPOINT_WORKFLOW = "release-please.yml"
RELEASE_LOCAL_PATH = "./.github/workflows/release.yml"
CI_REQUIRED = (
    "cmake --preset phase1-asan -DGBB_TEST_INSTALL_PREFIX=",
    "cmake --build --preset phase1-asan",
    "GBB_BUILD_DIR=build-asan bash tests/scripts/run-bounded-fuzz.sh --fast",
)
STATE_PIN_NATIVE_JOBS = {
    "native-linux": ("linux-x64", "state-pins-linux"),
    "native-macos": ("macos-arm64", "state-pins-macos"),
    "native-windows": ("windows-x64", "state-pins-windows"),
}
STATE_PIN_TEST_COMMAND = "ctest --test-dir build -R '^state_portable_pins$' --output-on-failure --no-tests=error"
# The state pin base step body, pinned byte for byte (17-REVIEW WR-C02): a substring check let an inserted
# `base=$(git rev-parse HEAD)` keep every token while the ratchet compared HEAD with itself. A push parent that is all
# zeros or no longer reachable (a rebase or force-push, WR-C05) falls back to the merge base with origin/main, as the
# budget base step does; anything else that does not resolve fails the step.
STATE_PIN_BASE_RUN = (
    'if [ "$EVENT_NAME" = "pull_request" ]; then\n'
    '  base="$PR_BASE"\n'
    '  test -n "$base"\n'
    'elif [ "$EVENT_NAME" = "push" ]; then\n'
    '  base="$PUSH_BEFORE"\n'
    '  test -n "$base"\n'
    '  if [ -z "${base//0/}" ] || ! git cat-file -e "${base}^{commit}"; then\n'
    '    base=$(git merge-base HEAD origin/main)\n'
    '  fi\n'
    'elif [ "$EVENT_NAME" = "schedule" ] || [ "$EVENT_NAME" = "workflow_dispatch" ]; then\n'
    '  base=$(git rev-parse --verify HEAD^)\n'
    'else\n'
    '  echo "Unsupported CI event for immutable state pin base: $EVENT_NAME" >&2\n'
    '  exit 1\n'
    'fi\n'
    'git cat-file -e "${base}^{commit}"\n'
    'echo "base=$base" >> "$GITHUB_OUTPUT"'
)
# The ASan inventory runs in two jobs apart from the fuzz campaign, which keeps its pinned 45-minute bound. Their
# exact filters are complementary, and each checks exactly its slice of the expected inventory (LESSONS GB-CI-010).
_ASAN_SHARD_BUILD = ("cmake --preset phase1-asan -DGBB_TEST_INSTALL_PREFIX=", "cmake --build --preset phase1-asan")
_ASAN_SHARD_INVENTORY = "bash .github/scripts/verify-test-inventory.sh build-asan/ctest.xml build-asan/expected-shard.txt"
_ASAN_ACCEPTANCE = "'^acceptance_'"
_ASAN_NOT_TESTS = "'^(acceptance_|v02_adoption_docs_controls$|phase23_docs_controls_shard_[0-9]+$)'"
# The docs checker's own self-tests run once per pull request, in linux-docs-controls, and only when an input changed.
CI_DOCS_JOB = "linux-docs-controls"
CI_DOCS_ALL = "'^(v02_adoption_docs_controls|phase23_docs_controls_shard_[0-9]+)$'"
CI_DOCS_HALVES = ("${{ matrix.half == 'even' && '^phase23_docs_controls_shard_[0-9]*[02468]$' || "
                  "'^(v02_adoption_docs_controls|phase23_docs_controls_shard_[0-9]*[13579])$' }}")
CI_DOCS_LANE_ENV = {
    "native-linux": ("DOCS_CONTROLS_EXCLUDE", "${{ github.event_name == 'pull_request' && " + CI_DOCS_ALL + " || '^$' }}"),
    "cmake-floor-3-25-3": ("GBB_CTEST_EXCLUDE", CI_DOCS_ALL.strip("'")),
}
CI_DOCS_COMMANDS = (
    "cmake --preset phase1 -DGBB_TEST_INSTALL_PREFIX=",
    'ctest --test-dir build -R "$DOCS_CONTROLS_HALF" --parallel 4 --output-on-failure --no-tests=error --output-junit docs-controls.xml',
    'grep -E "$DOCS_CONTROLS_HALF" tests/expected-tests.txt > build/expected-docs.txt',
    "bash .github/scripts/verify-test-inventory.sh build/docs-controls.xml build/expected-docs.txt",
)
# The docs-input check runs in `changes`, the job whose filter decides whether linux-docs-controls is selected, so
# filter drift is caught even when the docs job never runs.
CI_CHANGES_COMMANDS = (
    "python3 -I .github/scripts/classify-changes.py --check-docs-inputs",
)
_ASAN_NIGHTLY_ONLY = "'^acceptance_stall_diagnosis(_replay_[12])?$'"
_ASAN_SHARD_RESULT = "--output-on-failure --no-tests=error --output-junit ctest.xml"
# CIQ-05: tests/CMakeLists.txt labels the declared Python-only tests `python-only`, so each shard
# excludes them with -LE and subtracts their first column from its expected list.
_ASAN_PYTHON_ONLY_CUT = "cut -f1 tests/asan-python-only-tests.txt > build-asan/python-only.txt"
_ASAN_PYTHON_ONLY_EXCLUDE = "grep -vFxf build-asan/python-only.txt"
_ASAN_SHARD_A_EXPECTED = (
    f"grep -vE {_ASAN_NOT_TESTS} tests/expected-tests.txt | "
    f"{_ASAN_PYTHON_ONLY_EXCLUDE} > build-asan/expected-shard.txt"
)
_ASAN_ACCEPTANCE_EXPECTED = (
    f"grep -E {_ASAN_ACCEPTANCE} tests/expected-tests.txt | "
    f"grep -vE {_ASAN_NIGHTLY_ONLY} | "
    f"{_ASAN_PYTHON_ONLY_EXCLUDE} > build-asan/expected-shard.txt"
)
CI_SANITIZER_SHARDS = {
    "linux-sanitizers-tests": _ASAN_SHARD_BUILD + (
        f"ctest --preset phase1-asan --parallel 4 -E {_ASAN_NOT_TESTS} -LE python-only {_ASAN_SHARD_RESULT}",
        _ASAN_PYTHON_ONLY_CUT,
        _ASAN_SHARD_A_EXPECTED,
        _ASAN_SHARD_INVENTORY),
    "linux-sanitizers-acceptance": _ASAN_SHARD_BUILD + (
        f"ctest --preset phase1-asan --parallel 4 -R {_ASAN_ACCEPTANCE} -E {_ASAN_NIGHTLY_ONLY} -LE python-only {_ASAN_SHARD_RESULT}",
        _ASAN_PYTHON_ONLY_CUT,
        _ASAN_ACCEPTANCE_EXPECTED,
        _ASAN_SHARD_INVENTORY),
}
# (command, status variable, conditional by design): the sanitizer step runs under set +e so it can always retain
# evidence, then must assert every recorded status after errexit is restored.
CI_STATUS_CALLS = (
    ("GBB_BUILD_DIR=build-asan bash tests/scripts/run-bounded-fuzz.sh --explore --receipt build-asan/v02-fuzz-receipt.json", "campaign_status", False),
    ("python3 -I tests/scripts/verify-v02-fuzz.py --verify build-asan/v02-fuzz-receipt.json", "verify_status", True),
    ("GBB_BUILD_DIR=build-asan bash tests/scripts/run-bounded-fuzz.sh --self-test", "self_test_status", True),
)
# The per-test TIMEOUT ratchet (D-18): the native-linux job passes the PR base or push parent as --base so a change
# cannot judge its own allowlist against itself.
CI_BUDGET_COMMANDS = (
    'git show "$BUDGET_BASE:tests/scripts/verify-test-budget.py" > "$RUNNER_TEMP/verify-test-budget.py"',
    'python3 -I "$RUNNER_TEMP/verify-test-budget.py" --build-dir build --base "$BUDGET_BASE" --repo "$GITHUB_WORKSPACE"',
    'python3 -I tests/scripts/verify-test-budget.py --self-test',
)
# The budget base falls back to the merge base with origin/main when the push parent is all-zero or no longer a
# reachable commit (rebased and force-pushed branch), and still fails closed on an unresolvable final base.
CI_BUDGET_BASE_PINS = (
    '! git cat-file -e "${base}^{commit}"',
    'base=$(git merge-base HEAD origin/main)',
    'git cat-file -e "${base}^{commit}"\n',
)
# Every job the planning-only classification may skip (D-21): each needs `changes` and runs only for kind == 'full'.
CI_HEAVY_JOBS = ("native-linux", "native-macos", "native-windows", "linux-sanitizers", "linux-sanitizers-tests",
                 "linux-sanitizers-acceptance", "cmake-floor-3-25-3", "perf-gate", "macos-player-package",
                 "player-package-smoke-macos")
# macOS and Windows: never on a pull request or a push, only when a caller asks for platform qualification.
CI_PLATFORM_JOBS = ("native-macos", "native-windows", "macos-player-package", "player-package-smoke-macos")
CI_PLATFORM_CONDITION = "inputs.platform_only"
CI_FULL_CONDITION = "needs.changes.outputs.kind == 'full'"
CI_QUALIFICATION_BRANCH = "gsd/phase-28-continuation-performance-and-scope-qualification"
CI_PULL_REQUEST_FULL_CONDITION = f"github.event_name == 'pull_request' && {CI_FULL_CONDITION}"
CI_QUALIFICATION_PUSH = (
    f"github.event_name == 'push' && github.ref == 'refs/heads/{CI_QUALIFICATION_BRANCH}'"
)
CI_PERF_GATE_CONDITION = (
    f"({CI_QUALIFICATION_PUSH}) || ({CI_PULL_REQUEST_FULL_CONDITION})"
)
CI_RELEASE_PUSH = "github.event_name == 'push' && github.ref == 'refs/heads/main'"
CI_RELEASE_PUSH_STEP_CONDITION = f"!inputs.platform_only && {CI_RELEASE_PUSH}"
CI_RELEASE_EVIDENCE_CONDITION = f"{CI_RELEASE_PUSH} && needs.changes.outputs.qualified_release == 'true'"
CI_RELEASE_PUSH_SCRIPT = """\
set -euo pipefail
if ! git cat-file -e "${PUSH_BEFORE}^{commit}" 2>/dev/null; then exit 0; fi
before=$(git show "$PUSH_BEFORE:.release-please-manifest.json" | jq -er '.["."]')
after=$(git show "$GITHUB_SHA:.release-please-manifest.json" | jq -er '.["."]')
if [[ "$before:$after" == 0.4.0:0.5.0 || "$before:$after" == 0.6.0:0.6.1 || "$before:$after" == 0.6.1:0.6.2 || "$before:$after" == 0.6.2:0.7.0 || "$before:$after" == 0.7.0:0.7.1 ]]; then
  echo 'qualified_release=true' >> "$GITHUB_OUTPUT"
fi
"""
CI_REQUIRED_NATIVE_NEEDS = set(CI_HEAVY_JOBS) | {"changes", "planning-checks", CI_DOCS_JOB}
# The classifier is the copy stored at the base commit, so a change cannot loosen the rule that judges it. A base
# that has no copy, cannot be resolved or has an all-zero parent classifies as full (D-21).
CI_CLASSIFIER_PINS = (
    'if [ -z "${base//0/}" ] || ! git cat-file -e "${base}^{commit}"; then',
    'elif git show "$base:.github/scripts/classify-changes.py" > "$RUNNER_TEMP/classify-changes.py"; then',
    'python3 -I "$RUNNER_TEMP/classify-changes.py" --base "$base" --head "$GITHUB_SHA" --ref "$GITHUB_REF"',
    'if [ "$verdict" = "kind=planning" ]; then',
    'docs=$(python3 -I "$RUNNER_TEMP/classify-changes.py" --docs-controls --base "$base" --head "$GITHUB_SHA" '
    '|| echo "docs-controls=run reason=classifier-error")',
    'docs_controls=true\n',
    'if [ "$docs" = "docs-controls=skip" ]; then\n',
    'echo "docs_controls=$docs_controls" >> "$GITHUB_OUTPUT"',
)
CI_PLANNING_COMMANDS = (
    "cmake --preset phase1 -DGBB_TEST_INSTALL_PREFIX=",
    "ctest --test-dir build -L planning --no-tests=error --output-on-failure",
)
CI_AGGREGATOR_ENV = {
    "KIND": "${{ needs.changes.outputs.kind }}",
    "CHANGES": "${{ needs.changes.result }}",
    "PLANNING_CHECKS": "${{ needs.planning-checks.result }}",
    "DOCS_CONTROLS_NEEDED": "${{ needs.changes.outputs.docs_controls }}",
    "DOCS_CONTROLS": "${{ needs.linux-docs-controls.result }}",
}


_FORBIDDEN_PRODUCER_HEADS = {"gh", "curl", "wget", "ssh", "scp"}
_PRODUCER_GIT_WRITES = {"push", "remote", "credential", "config", "send-email"}


def check_producer_script(root: Path) -> None:
    """The shared producer runs under the same read-only authority as the jobs that call it: no token, no network
    publication, no remote or credential edits, fail-fast from its first statement."""
    path = root / PRODUCER_SCRIPT
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise Reject("producer-script-missing", f"{PRODUCER_SCRIPT} is missing") from None
    if _TOKEN.search(text):
        raise Reject("producer-token", f"{PRODUCER_SCRIPT} references a GitHub token or secret")
    events = shell_events(text)
    if not events or events[0].words != ["set", "-euo", "pipefail"]:
        raise Reject("producer-script-failfast", f"{PRODUCER_SCRIPT} must begin with set -euo pipefail")
    for event in events:
        words = event.words
        if words[:1] and (words[0] in _FORBIDDEN_PRODUCER_HEADS):
            raise Reject("producer-write-command", f"{PRODUCER_SCRIPT} runs {words[0]}, which can publish or change repository state")
        if words[:1] == ["git"]:
            subcommand = next((w for w in words[1:] if not w.startswith("-") and w != "-C" and not w.startswith(("$", '"'))), "")
            if any(w in _PRODUCER_GIT_WRITES for w in words[1:3]) or subcommand in _PRODUCER_GIT_WRITES:
                raise Reject("producer-write-command", f"{PRODUCER_SCRIPT} runs git {subcommand}, which can publish or change credentials")
    for command in PRODUCER_SCRIPT_REQUIRED:
        require_script_call(command, text)


def require_script_call(command_text: str, text: str) -> None:
    words, assigns = expected_command(command_text)
    events = shell_events(text)
    if not any(e.words[: len(words)] == words and set(assigns) <= set(e.assigns) and _reachable(e, events, True, False) for e in events):
        raise Reject("required-command-not-executed", f"{PRODUCER_SCRIPT} does not run a reachable, fatal: {command_text}")


def _check_no_duplicate_setup(workflow: str, tree: dict) -> None:
    """Rehearsal tag setup lives only in the shared producer; an inline copy would drift from it."""
    for job_id, job in tree["jobs"].items():
        for step in job.get("steps", []):
            for event in shell_events(step.get("run", "")):
                if event.words[:1] == ["git"] and "tag" in event.words[1:3]:
                    raise Reject("duplicate-rehearsal-setup", f"{_where(workflow, job_id)} sets up a tag inline; use {PRODUCER_SCRIPT} verify-subject")


def _flat(step: dict) -> str:
    return " ".join(str(step.get("run", "")).split())


def _check_performance_qualification(workflow: str, job: dict, job_id: str) -> None:
    if workflow != "release-rehearsal" or job_id not in ("performance", "aggregate"):
        raise Reject("performance-advisory-path", f"unexpected advisory performance job {workflow}.{job_id}")
    steps = job.get("steps", [])
    flattened = " ".join(_flat(step) for step in steps)
    if any(token in flattened for token in ("--apply-decision", "performance_decision", "measurement_run_id",
                                           "pending-investigation")):
        raise Reject("performance-advisory-path", f"{_where(workflow, job_id)} routes ordinary timing through review approval")
    measures = [step for step in steps if PERFORMANCE_MEASURE in _flat(step)]
    verify_command = "python3 -I tests/scripts/verify-v02-performance.py --verify build/v02-performance-receipt.json"
    verifies = [step for step in steps if verify_command in _flat(step)]
    valid_order = len(measures) == 1 and len(verifies) == 1
    if valid_order:
        measure_step, verify_step = measures[0], verifies[0]
        valid_order = steps.index(measure_step) <= steps.index(verify_step)
        if valid_order and measure_step is verify_step:
            valid_order = _flat(measure_step).index(PERFORMANCE_MEASURE) < _flat(verify_step).index(verify_command)
    if not valid_order:
        raise Reject("performance-advisory-path", f"{_where(workflow, job_id)} must measure and verify one advisory receipt unconditionally")
    if job_id == "performance":
        uploads = [step for step in _artifact_steps(job, "upload") if step.get("with", {}).get("name") == PERFORMANCE_UPLOAD]
        if len(uploads) != 1 or str(uploads[0].get("if", "")).strip() not in ("always()", "${{ always() }}") \
                or uploads[0]["with"].get("path") != "build/v02-performance-receipt.json":
            raise Reject("artifact-flow", f"{_where(workflow, job_id)} must retain the advisory receipt with if: always()")


def _check_release_performance_consumer(job: dict) -> None:
    steps = job.get("steps", [])
    flattened = " ".join(_flat(step) for step in steps)
    if "--apply-decision" in flattened or "performance_decision" in flattened or "pending-investigation" in flattened:
        raise Reject("performance-advisory-path", "release candidate-performance routes ordinary timing through review approval")
    consumer = [step for step in steps if "--verify build/v02-performance-receipt.json" in _flat(step)]
    if len(consumer) != 1:
        raise Reject("performance-advisory-consumer", "release candidate-performance must verify the final advisory receipt")
    producer = [step for step in steps if PERFORMANCE_MEASURE in _flat(step)]
    reuse = [step for step in steps if "--verify-reuse" in _flat(step)]
    if len(producer) != 1 or len(reuse) != 1 or producer[0] is not reuse[0] or \
            steps.index(consumer[0]) < steps.index(reuse[0]):
        raise Reject("performance-advisory-consumer", "release candidate-performance must verify either the exact-tree reused receipt or a measured advisory receipt")


def _check_performance_reuse(workflow: str, job: dict) -> None:
    """release.yml reuses a rehearsal receipt only through --verify-reuse with the tag's tree, from a successful rehearsal run of this tag."""
    steps = job.get("steps", [])
    fetch = [step for step in steps if step.get("name") == PERFORMANCE_TOKEN_STEPS[(workflow, "candidate-performance")]]
    run = _flat(fetch[0]) if len(fetch) == 1 else ""
    judge = '"$RUNNER_TEMP/verify-release-source-proof.py"'
    for pin in ('git show "${GITHUB_SHA}:.github/scripts/verify-release-source-proof.py" > ' + judge,
                "release-rehearsal.yml/runs?branch=rehearsal/$RELEASE_TAG&status=success",
                f"if run_id=$(python3 -I {judge} --select-performance-run ",
                '--tag "$RELEASE_TAG" --source-sha "$SOURCE_SHA" --repo "$GITHUB_REPOSITORY" --selected-run ',
                "actions/runs/$run_id/artifacts?per_page=100",
                f"if artifact=$(python3 -I {judge} --select-performance-artifact ",
                'gh run download "$run_id"', '--name "$artifact"'):
        if pin not in run:
            raise Reject("performance-reuse-unbound", f"{_where(workflow, 'candidate-performance')} must fetch only the validated artifact of a successful rehearsal run of this tag, judged by the trusted revision: {pin}")
    if re.search(r"python3?\s+(?:-\w+\s+)*\.?/?\.github/scripts/verify-release-source-proof\.py|\|\|\s*true", run):
        raise Reject("performance-reuse-unbound", f"{_where(workflow, 'candidate-performance')} must not judge reuse with the tagged tree's copy or swallow a refusal")
    reuse = [step for step in steps if "--verify-reuse" in _flat(step)]
    if len(reuse) != 1 or '--tag-tree "$tag_tree"' not in _flat(reuse[0]) or 'tag_tree=$(git rev-parse "$SOURCE_SHA^{tree}")' not in _flat(reuse[0]) \
            or reuse[0].get("env", {}).get("GH_TOKEN"):
        raise Reject("performance-reuse-unbound", f"{_where(workflow, 'candidate-performance')} must reuse a rehearsal receipt only through --verify-reuse with the tag's tree")


REHEARSAL_FETCH_STEP_NAME = "Fetch the rehearsal run and its attempt jobs for binding"
REHEARSAL_BIND_STEP_NAME = "Bind the exact-tag rehearsal to the version PR head"
REHEARSAL_BIND_COMMAND = ('python3 -I "$RUNNER_TEMP/verify-release-source-proof.py" --bind-rehearsal-run '
                          '"$RUNNER_TEMP/rehearsal-runs.json" --tag "$RELEASE_TAG" --source-sha "$SOURCE_SHA" '
                          '--repo "$GH_REPO" --selected-run "$RUNNER_TEMP/rehearsal-run.json" '
                          '--pr-head "$PR_HEAD_SHA" --merged-at "$PR_MERGED_AT" '
                          '--attempt-jobs "$RUNNER_TEMP/rehearsal-attempt-jobs.json"')


def _check_candidate_rehearsal_binding(workflow: str, job: dict) -> None:
    steps = job.get("steps", [])
    proofs = [step for step in steps if step.get("name") == "Verify merged PR exact-head required evidence"]
    fetches = [step for step in steps if step.get("name") == REHEARSAL_FETCH_STEP_NAME]
    bindings = [step for step in steps if step.get("name") == REHEARSAL_BIND_STEP_NAME]
    if (len(proofs) != 1 or len(fetches) != 1 or len(bindings) != 1
            or steps.index(fetches[0]) != steps.index(proofs[0]) + 1
            or steps.index(bindings[0]) != steps.index(fetches[0]) + 1):
        raise Reject("rehearsal-binding-order", "release candidate must bind rehearsal immediately after the merged PR proof")
    proof_text = proofs[0].get("run", "")
    if ("merged_at=$(jq -r '.merged_at' <<<\"$pr\")" not in proof_text
            or "merged_at=%s\\n" not in proof_text):
        raise Reject("rehearsal-binding-unbound", "release candidate must output the server-recorded merged_at of its exact PR")
    fetch = fetches[0]
    fetch_text = fetch.get("run", "")
    fetch_pins = (
        "actions/workflows/release-rehearsal.yml/runs?branch=rehearsal/$RELEASE_TAG&status=success&per_page=100",
        'actions/runs/$run_id/attempts/$attempt/jobs?per_page=100',
        'max_by(.id)',
    )
    if fetch.get("env", {}).get("GH_TOKEN") != "${{ github.token }}" or any(pin not in fetch_text for pin in fetch_pins):
        raise Reject("rehearsal-binding-unbound", "release candidate must fetch the newest rehearsal and its selected attempt jobs")
    bind = bindings[0]
    if bind.get("env", {}).get("PR_HEAD_SHA") != "${{ steps.proof.outputs.head_sha }}" \
            or bind.get("env", {}).get("PR_MERGED_AT") != "${{ steps.proof.outputs.merged_at }}" \
            or bind.get("env", {}).get("GH_TOKEN"):
        raise Reject("rehearsal-binding-unbound", "release candidate must bind the proof step's PR head and merged_at outputs")
    text = bind.get("run", "")
    pins = (
        'git show "${GITHUB_SHA}:.github/scripts/verify-release-source-proof.py" > "$RUNNER_TEMP/verify-release-source-proof.py"',
    )
    if any(pin not in text for pin in pins) or "set -euo pipefail" not in text or "|| true" in text:
        raise Reject("rehearsal-binding-unbound", "release candidate must fetch and judge the newest rehearsal and its attempt jobs without a fallback")
    require_call(workflow, "candidate", {"steps": [bind]}, REHEARSAL_BIND_COMMAND)


def _check_host_smoke_wiring(workflow: str, job_id: str, job: dict, platform_id: str,
                             *, smoke_required: bool) -> None:
    smoke_at = None
    if smoke_required:
        smoke_at = require_call(
            workflow, job_id, job, "python3 -I tests/scripts/test_installed_host.py",
            contains=("--prefix", "$RUNNER_TEMP/v02-extracted", "--work", "$RUNNER_TEMP/host-smoke",
                      "--source-contract", "docs/host-contract.json", "--receipt", "build/host-smoke-receipt.json"))
    host_option = "--host-smoke-not-applicable" if platform_id == "windows-x64" else "--host-smoke-receipt"
    consumer_contains = ("--prefix", "$RUNNER_TEMP/v02-extracted", "--candidate-manifest", "--platform", platform_id,
                        host_option, "--output")
    if platform_id != "windows-x64":
        consumer_contains += ("build/host-smoke-receipt.json",)
    consumer_at = require_call(
        workflow, job_id, job, "python3 -I tests/scripts/verify-v02-consumers.py",
        contains=consumer_contains)
    if smoke_at is not None and smoke_at >= consumer_at:
        raise Reject("consumer-host-smoke", f"{_where(workflow, job_id)} must run installed-host smoke before writing its consumer receipt")


LIBRETRO_SMOKE_STEP = "Smoke the verified libretro package in a disposable Flatpak"
LIBRETRO_SMOKE_SCRIPT = """\
if ! command -v flatpak >/dev/null || ! command -v xvfb-run >/dev/null; then
  if ! timeout 120s sudo apt-get -qq update || ! timeout 120s sudo apt-get -y -qq install flatpak xvfb; then
    echo 'libretro-flatpak unavailable: the runner could not provision the Flatpak client or virtual display' >&2
    exit 1
  fi
fi
bash .github/scripts/smoke-libretro-flatpak.sh build/libretro-assets
"""


def check_rehearsal(root: Path) -> None:
    name = "release-rehearsal"
    tree = read_workflow(root / ".github/workflows/release-rehearsal.yml")
    if tree.get("permissions") != {"contents": "read"}:
        raise Reject("workflow-permissions", f"{name} must declare only top-level contents: read")
    _check_actions(name, tree)
    _check_disabled(name, tree)
    _check_bounded_downloads(name, tree)
    _check_ignored_failures(name, tree)
    _check_run_expressions(name, tree)
    _check_no_duplicate_setup(name, tree)
    _check_checkout_credentials(name, tree, tree["jobs"])
    _check_host_smoke_wiring(name, "package", _require_job(name, tree, "package"), "linux-x64",
                             smoke_required=True)
    _check_host_smoke_wiring(name, "aggregate", _require_job(name, tree, "aggregate"), "linux-x64",
                             smoke_required=True)
    dispatch = tree.get("on", {}).get("workflow_dispatch", {})
    inputs = dispatch.get("inputs", {}) if isinstance(dispatch, dict) else {}
    if isinstance(inputs, dict) and {"performance_decision", "measurement_run_id"} & set(inputs):
        raise Reject("performance-advisory-path", "release rehearsal must not expose ordinary timing decision inputs")
    for job_id, job in tree["jobs"].items():
        if _writes(_permissions(job, tree["permissions"])):
            raise Reject("producer-write-authority", f"{_where(name, job_id)} holds write authority in a non-publishing rehearsal")
    for job_id in REHEARSAL_PRODUCERS:
        _require_job(name, tree, job_id)
        _check_unprivileged(name, tree, job_id)
    _upload(tree["jobs"]["fuzz"], name, "fuzz", REHEARSAL_FUZZ_ARTIFACT, ("build-asan/v02-fuzz-receipt.json",))

    judge = _require_job(name, tree, "judge")
    _require_needs(name, "judge", judge, set(REHEARSAL_PRODUCERS), "workflow-dependency")
    if "if" in judge:
        raise Reject("workflow-dependency", f"{_where(name, 'judge')} must run unconditionally after every producer")
    _check_unprivileged(name, tree, "judge")
    judge_steps = judge.get("steps", [])
    tag_guard = judge_steps[0] if judge_steps else {}
    tag_guard_run = tag_guard.get("run", "")
    required_tag_guard = (
        'TAG="${GITHUB_REF_NAME#rehearsal/}"',
        'if [[ "$TAG" =~ ^v[0-9]+\\.[0-9]+\\.[0-9]+$ ]]; then',
        'git ls-remote --tags "https://github.com/$GITHUB_REPOSITORY" "refs/tags/$TAG"',
        'Tag $TAG already exists; a rehearsal after the tag cannot bind a release.',
        'if [[ -n "$tag_ref" ]]; then',
        "exit 1",
    )
    if tag_guard.get("name") != "Refuse rehearsal after its release tag exists" \
            or any(pin not in tag_guard_run for pin in required_tag_guard) or not _runs_under_errexit(tag_guard):
        raise Reject("rehearsal-tag-exists", "the rehearsal judge must first refuse a release-shaped branch whose tag already exists")
    checkouts = {step.get("with", {}).get("path"): step.get("with", {}) for step in _checkouts(judge)}
    if set(checkouts) != {"trusted-judge", "subject"}:
        raise Reject("judge-trust", f"{_where(name, 'judge')} needs one trusted-judge checkout and one subject-data checkout")
    if checkouts["trusted-judge"].get("ref") != DEFAULT_BRANCH_REF:
        raise Reject("judge-trust", f"{_where(name, 'judge')} judge code must come from the default branch, not the rehearsed subject")
    if checkouts["trusted-judge"].get("fetch-depth") not in (0, "0"):
        raise Reject("judge-history-shallow", f"{_where(name, 'judge')} trusted-judge checkout must use fetch-depth: 0 for release-head object checks")
    if checkouts["subject"].get("ref", TRUSTED_SHA_REF) != TRUSTED_SHA_REF:
        raise Reject("judge-trust", f"{_where(name, 'judge')} subject data must be the rehearsed commit")
    _download(judge, name, "judge", REHEARSAL_FUZZ_ARTIFACT)
    for step in judge.get("steps", []):
        if re.search(r"(?:^|[\s=\"'])\.?/?subject/", step.get("run", "")):
            raise Reject("judge-subject-execution", f"{_where(name, 'judge')} names a path inside the subject tree; subject files are data only")
    for job_id, commands in REHEARSAL_REQUIRED.items():
        for command in commands:
            require_call(name, job_id, tree["jobs"][job_id], command)
    require_call(name, "package", tree["jobs"]["package"], LIBRETRO_BUILD_CALL,
                 step_guard="env.RELEASE_TAG == 'v0.7.1'")
    require_call(name, "package", tree["jobs"]["package"],
                 "bash .github/scripts/smoke-libretro-flatpak.sh build/libretro-assets",
                 step_guard="env.RELEASE_TAG == 'v0.7.1'")
    smoke = [step for step in tree["jobs"]["package"].get("steps", [])
             if step.get("name") == LIBRETRO_SMOKE_STEP]
    if len(smoke) != 1 or smoke[0].get("run", "").strip() != LIBRETRO_SMOKE_SCRIPT.strip():
        raise Reject("libretro-smoke-fail-open",
                     f"{_where(name, 'package')} Flatpak smoke step must fail when the client or display cannot be provisioned")
    for job_id in ("performance", "aggregate"):
        _check_performance_qualification(name, tree["jobs"][job_id], job_id)


# Read-only workflows must not leave the checkout token in .git/config for later steps (IN-08). A job that truly
# needs the persisted credential is listed here as (workflow file, job id) -> reason; none does today, because the
# jobs authenticate gh through an explicit step-level token and fetch only public sources.
READONLY_WORKFLOWS = ("ci.yml", "fixture-repro.yml", "preview.yml", "perf-attribution.yml", "libbet-repro.yml",
                      "phase28-observability-preflight.yml")
CREDENTIAL_EXEMPT: dict[tuple[str, str], str] = {}


PHASE28_PREFLIGHT = "phase28-observability-preflight.yml"
PHASE28_PREFLIGHT_TIMEOUTS = {f"{PHASE28_PREFLIGHT}:record": 15}
PHASE28_PREFLIGHT_RECORD_RUN = """python3 - <<'PY'
import json
import os
from pathlib import Path

record = {
    "schema": "gabbaboy.phase28-observability-preflight.v1",
    "repository": os.environ["GITHUB_REPOSITORY"],
    "workflow_path": ".github/workflows/phase28-observability-preflight.yml",
    "workflow_ref": os.environ["GITHUB_WORKFLOW_REF"],
    "run_id": int(os.environ["GITHUB_RUN_ID"]),
    "run_attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
    "event": os.environ["GITHUB_EVENT_NAME"],
    "ref": os.environ["GITHUB_REF"],
    "sha": os.environ["GITHUB_SHA"],
}
target = Path("build/phase28/preflight/preflight-record.json")
target.parent.mkdir(parents=True, exist_ok=True)
raw = json.dumps(record, sort_keys=True, separators=(",", ":")) + "\\n"
target.write_text(raw, encoding="utf-8")
print("PHASE28_PREFLIGHT_RECORD " + raw.rstrip())
PY"""


def check_phase28_preflight(root: Path) -> None:
    """Keep the recovery preflight manual, read-only, bounded and limited to one run-bound record."""
    workflow = PHASE28_PREFLIGHT
    tree = read_workflow(root / ".github/workflows" / workflow)
    if set(tree) != {"name", "on", "permissions", "jobs"} or tree.get("name") != "phase28-observability-preflight":
        raise Reject("phase28-preflight-contract", f"{workflow} must keep its exact workflow identity and top-level shape")
    if _trigger_names(tree) != {"workflow_dispatch"}:
        raise Reject("workflow-trigger", f"{workflow} must trigger on workflow_dispatch only; push selectors overlap normal CI runs")
    dispatch = tree.get("on", {}).get("workflow_dispatch") if isinstance(tree.get("on"), dict) else None
    if dispatch != "":
        raise Reject("phase28-preflight-inputs", f"{workflow} workflow_dispatch must not define inputs")
    if tree.get("permissions") != {"contents": "read"}:
        raise Reject("phase28-preflight-permissions", f"{workflow} top-level permissions must be exactly contents: read")
    jobs = tree.get("jobs")
    if not isinstance(jobs, dict) or set(jobs) != {"record"}:
        raise Reject("phase28-preflight-job", f"{workflow} must contain only the record job")
    job = jobs["record"]
    if set(job) - {"timeout-minutes"} != {"name", "runs-on", "permissions", "steps"} \
            or job.get("name") != "record" or job.get("runs-on") != "ubuntu-22.04":
        raise Reject("phase28-preflight-job", f"{workflow}:record must keep its exact name, runner and job shape")
    if job.get("permissions") != {"contents": "read"}:
        raise Reject("phase28-preflight-permissions", f"{workflow}:record permissions must be exactly contents: read")
    steps = job.get("steps")
    if not isinstance(steps, list) or len(steps) != 2:
        raise Reject("phase28-preflight-steps", f"{workflow}:record must have exactly the record writer and pinned artifact upload steps")
    record, upload = steps
    if set(record) != {"name", "run"} or record.get("name") != "Write the run-bound preflight record" \
            or record.get("run") != PHASE28_PREFLIGHT_RECORD_RUN:
        raise Reject("phase28-preflight-record", f"{workflow}:record must write only the fixed run-bound JSON record")
    expected_upload = {
        "name": "Upload the run-bound preflight record",
        "uses": "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02",
        "with": {
            "name": "phase28-observability-preflight-${{ github.run_id }}-${{ github.run_attempt }}",
            "path": "build/phase28/preflight/preflight-record.json",
            "if-no-files-found": "error",
            "retention-days": "7",
        },
    }
    if upload != expected_upload:
        raise Reject("phase28-preflight-artifact", f"{workflow}:record must upload the exact run-bound artifact with seven-day retention")


def check_readonly_workflows(root: Path, exempt=None) -> None:
    exempt = CREDENTIAL_EXEMPT if exempt is None else exempt
    trees = {item: read_workflow(root / ".github/workflows" / item) for item in READONLY_WORKFLOWS}
    for (workflow, job_id), reason in exempt.items():
        if workflow not in trees or job_id not in trees[workflow]["jobs"]:
            raise Reject("checkout-credentials", f"CREDENTIAL_EXEMPT names {workflow}.{job_id}, which does not exist")
        if not str(reason).strip():
            raise Reject("checkout-credentials", f"CREDENTIAL_EXEMPT entry {workflow}.{job_id} has no reason")
    for workflow, tree in trees.items():
        _check_checkout_credentials(workflow, tree, [job_id for job_id in tree["jobs"] if (workflow, job_id) not in exempt])


# macOS and Windows leave pull requests (owner decision 2026-12-16). ci.yml and preview.yml run their jobs only when
# called with platform_only; release.yml calls both on the tagged source and publishes only on their verdicts;
# platform-nightly.yml calls both on a changed main. No workflow here waits for another by polling.
PLATFORM_WORKFLOW = "platform-nightly.yml"
PLATFORM_CALLS = {"platform-tests": "./.github/workflows/ci.yml", "platform-preview": "./.github/workflows/preview.yml"}
PLATFORM_RESULT_ENV = {
    "CHANGES": "${{ needs.changes.result }}",
    "NATIVE_MACOS": "${{ needs.native-macos.result }}",
    "NATIVE_WINDOWS": "${{ needs.native-windows.result }}",
    "PLAYER_RESULT": "${{ needs.macos-player-package.result }}",
    "PLAYER_SMOKE": "${{ needs.player-package-smoke-macos.result }}",
}
PREVIEW_RESULT_ENV = {
    "PLATFORM_ONLY": "${{ inputs.platform_only }}",
    "LINUX_X64": "${{ needs.installed-package-smoke-linux-x64.result }}",
    "MACOS_ARM64": "${{ needs.installed-package-smoke-macos-arm64.result }}",
}
RELEASE_PLATFORM_SOURCE = "${{ inputs.retry && inputs.source_sha || needs.release.outputs.sha }}"
PLATFORM_CHANGED_PINS = (
    "gh run list --workflow platform-nightly.yml --branch main --status success --limit 1 --json headSha",
    'if [[ "$EVENT_NAME" == schedule && "$last" == "$GITHUB_SHA" ]]; then',
)


def _check_platform_call(workflow: str, tree: dict, job_id: str, source: str) -> dict:
    job = _require_job(workflow, tree, job_id)
    if job.get("uses") != PLATFORM_CALLS[job_id] or job.get("with") != {"platform_only": "true", "source_sha": source}:
        raise Reject("platform-lane", f"{_where(workflow, job_id)} must call {PLATFORM_CALLS[job_id]} for platforms on {source}")
    return job


def check_platform_lanes(root: Path) -> None:
    ci = read_workflow(root / ".github/workflows/ci.yml")
    preview = read_workflow(root / ".github/workflows/preview.yml")
    if "wait-exact-head-ci.py --sha" in " ".join(str(step.get("run", "")) for job in preview["jobs"].values()
                                                 for step in job.get("steps", [])).replace("\\\n", " "):
        raise Reject("platform-lane", "preview.yml must not hold a runner polling another workflow")
    for job_id, condition in (("installed-package-smoke-linux-x64", "!inputs.platform_only"),
                              ("installed-package-smoke-macos-arm64", CI_PLATFORM_CONDITION)):
        if _normalise_if(_require_job("preview.yml", preview, job_id).get("if", "")) != condition:
            raise Reject("platform-lane", f"preview.{job_id} must run only when {condition}")
    for workflow, tree, gate_id, needs, condition, variables, command, output_id, output in (
            ("ci.yml", ci, "platform-result", {"changes", *CI_PLATFORM_JOBS}, "always() && inputs.platform_only",
             PLATFORM_RESULT_ENV, "python3 -I .github/scripts/check-required-native.py --platform",
             "platform_verdict", "${{ jobs.platform-result.outputs.verdict }}"),
            ("preview.yml", preview, "preview-package-smoke",
             {"installed-package-smoke-linux-x64", "installed-package-smoke-macos-arm64"}, "always()",
             PREVIEW_RESULT_ENV, "python3 -I .github/scripts/check-required-native.py --preview",
             "platform_verdict", "${{ jobs.preview-package-smoke.outputs.verdict }}")):
        gate = _require_job(workflow, tree, gate_id)
        _require_needs(workflow, gate_id, gate, needs, "platform-lane")
        if _normalise_if(gate.get("if", "")) != condition:
            raise Reject("platform-lane", f"{_where(workflow, gate_id)} must run {condition}, so a skipped platform job fails")
        mapped = {key: value for step in gate.get("steps", []) for key, value in (step.get("env") or {}).items()}
        if mapped != variables:
            raise Reject("platform-lane", f"{_where(workflow, gate_id)} must judge every job result")
        require_call(workflow, gate_id, gate, command)
        call = tree.get("on", {}).get("workflow_call") or {}
        if call.get("outputs", {}).get(output_id, {}).get("value") != output \
                or gate.get("outputs", {}).get("verdict") != "${{ steps.judge.outputs.verdict }}":
            raise Reject("platform-lane", f"{workflow} must report the {gate_id} verdict to its caller")

    release = read_workflow(root / ".github/workflows/release.yml")
    publisher = _require_job("release.yml", release, "publish-qualified-release")
    guard = _normalise_if(publisher.get("if", ""))
    for job_id in PLATFORM_CALLS:
        _check_platform_call("release.yml", release, job_id, RELEASE_PLATFORM_SOURCE)
        if job_id not in _needs(publisher) or f"needs.{job_id}.result == 'success'" not in guard \
                or f"needs.{job_id}.outputs.platform_verdict == 'pass'" not in guard:
            raise Reject("platform-lane", f"release publication must depend on the {job_id} verdict")

    nightly = read_workflow(root / ".github/workflows" / PLATFORM_WORKFLOW)
    if _trigger_names(nightly) != {"schedule", "workflow_dispatch"}:
        raise Reject("workflow-trigger", f"{PLATFORM_WORKFLOW} must run on schedule and manual dispatch only")
    changed = _require_job(PLATFORM_WORKFLOW, nightly, "changed")
    body = "\n".join(str(step.get("run", "")) for step in changed.get("steps", []))
    for pin in PLATFORM_CHANGED_PINS:
        if pin not in body:
            raise Reject("platform-lane", f"{PLATFORM_WORKFLOW} must skip only an unchanged, already successful main")
    for job_id in PLATFORM_CALLS:
        job = _check_platform_call(PLATFORM_WORKFLOW, nightly, job_id, "${{ github.sha }}")
        if _normalise_if(job.get("if", "")) != "needs.changed.outputs.run == 'true'":
            raise Reject("platform-lane", f"{PLATFORM_WORKFLOW}:{job_id} must run whenever main changed")
    report = _require_job(PLATFORM_WORKFLOW, nightly, "report-red")
    _require_needs(PLATFORM_WORKFLOW, "report-red", report, {"changed", *PLATFORM_CALLS}, "platform-lane")
    if _normalise_if(report.get("if", "")) != "failure()" or _permissions(report, nightly["permissions"]) != {"issues": "write"} \
            or _checkouts(report):
        raise Reject("platform-lane", f"{PLATFORM_WORKFLOW} must report a red run from a job that runs no repository code")


FIXTURE_ADMISSION_REPOSITORY_CALL = (
    "python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root ."
)
FIXTURE_ADMISSION_TRUSTED_SCRIPT = 'python3 -I "$RUNNER_TEMP/verify-fixture-admission.py"'
CORE_PRODUCT_INVENTORY = "build/core-product-inventory.json"


def _fixture_step(workflow: str, job_id: str, job: dict, name: str) -> dict:
    matches = [step for step in job.get("steps", []) if step.get("name") == name]
    if len(matches) != 1:
        raise Reject("fixture-admission-workflow", f"{_where(workflow, job_id)} needs one {name!r} step")
    return matches[0]


def _fixture_call(workflow: str, job_id: str, job: dict, command: str, code: str, **options):
    try:
        return require_call(workflow, job_id, job, command, **options)
    except Reject as error:
        raise Reject(code, f"{_where(workflow, job_id)}: {error}") from None


def _fixture_call_exact(workflow: str, job_id: str, job: dict, command: str, code: str) -> tuple[int, int]:
    """Require one reachable repository-admission invocation with no extra words or assignments."""
    words, assigns = expected_command(command)
    matches: list[tuple[int, int, Event]] = []
    for step_number, step in enumerate(job.get("steps", [])):
        if "if" in step or not _runs_under_errexit(step) or not step.get("run"):
            continue
        events = _step_events(step)
        for event in events:
            if (event.words[:len(words)] == words
                    and _reachable(event, events, False, False)):
                matches.append((step_number, event.index, event))
    if len(matches) != 1:
        raise Reject(code, f"{_where(workflow, job_id)} must contain exactly one reachable repository-admission command")
    step_number, event_number, event = matches[0]
    if event.words != words or event.assigns != assigns or words.count("--repo-root") != 1:
        raise Reject(code, f"{_where(workflow, job_id)} repository-admission command has extra arguments or assignments")
    repo_index = words.index("--repo-root")
    if words[repo_index + 1:repo_index + 2] != ["."]:
        raise Reject(code, f"{_where(workflow, job_id)} repository-admission root must be exactly dot")
    return step_number, event_number


def _fixture_step_event(workflow: str, job_id: str, job: dict, step_name: str, command: str,
                        code: str, *, contains: tuple[str, ...] = (), conditional: bool = False,
                        exact: bool = False):
    step = _fixture_step(workflow, job_id, job, step_name)
    if not step.get("run") or not _runs_under_errexit(step):
        raise Reject(code, f"{_where(workflow, job_id)} step {step_name!r} must run under fatal shell settings")
    try:
        events = shell_events(step.get("run", ""))
        words, assigns = expected_command(command)
    except Reject as error:
        raise Reject(code, f"{_where(workflow, job_id)} step {step_name!r}: {error}") from None
    for event in events:
        command_matches = event.words == words if exact else event.words[:len(words)] == words
        assignments_match = event.assigns == assigns if exact else set(assigns) <= set(event.assigns)
        if (command_matches and assignments_match
                and set(contains) <= set(event.words)
                and _reachable(event, events, conditional, False)):
            return (job["steps"].index(step), event.index)
    raise Reject(code, f"{_where(workflow, job_id)} step {step_name!r} does not run a reachable, fatal {command}")


def check_fixture_admission_workflows(root: Path) -> None:
    """Keep immutable baseline objects and actual-byte admission ahead of fixture consumers."""
    ci = read_workflow(root / ".github/workflows/ci.yml")
    history_jobs = (
        "planning-checks", "native-linux", "native-macos", "native-windows", "linux-sanitizers",
        "linux-sanitizers-tests", "linux-sanitizers-acceptance", "cmake-floor-3-25-3", "macos-player-package",
        "player-package-smoke-macos", CI_DOCS_JOB,
    )
    for job_id in history_jobs:
        job = _require_job("ci", ci, job_id)
        checkouts = _checkouts(job)
        if not checkouts or any(str(step.get("with", {}).get("fetch-depth")) != "0" for step in checkouts):
            raise Reject("fixture-admission-history", f"ci.{job_id} must check out full history for the immutable baseline")
    package = _require_job("ci", ci, "macos-player-package")
    package_gate = _fixture_call_exact("ci", "macos-player-package", package,
                                       FIXTURE_ADMISSION_REPOSITORY_CALL, "fixture-admission-gate")
    package_build = _fixture_call("ci", "macos-player-package", package,
                                  "bash tests/scripts/verify-phase3-player.sh --build-package",
                                  "fixture-admission-gate")
    if package_gate >= package_build:
        raise Reject("fixture-admission-gate", "ci.macos-player-package must check admission before package configuration")

    repro = read_workflow(root / ".github/workflows/fixture-repro.yml")
    repro_job = _require_job("fixture-repro", repro, "fixture-repro")
    checkouts = _checkouts(repro_job)
    if len(checkouts) != 1 or str(checkouts[0].get("with", {}).get("fetch-depth")) != "0":
        raise Reject("fixture-admission-history", "fixture-repro must check out full history for immutable admission pins")
    gate = _fixture_call_exact("fixture-repro", "fixture-repro", repro_job,
                               FIXTURE_ADMISSION_REPOSITORY_CALL, "fixture-admission-gate")
    downloader = _fixture_step("fixture-repro", "fixture-repro", repro_job, "Download pinned RGBDS release")
    if gate[0] >= repro_job["steps"].index(downloader):
        raise Reject("fixture-admission-gate", "fixture-repro admission must run before the first fixture tool download")

    release = read_workflow(root / ".github/workflows/release.yml")
    policies = (
        ("candidate", "Configure and build cache-free release core", "build/release-stage",
         "tar --sort=name", "Smoke relocated C/C++ consumers from the downloaded bytes", "build/extracted",
         'cmake -DGBB_INSTALL_PREFIX="$prefix"', "Revalidate a previously qualified candidate before retry",
         "build/reuse/gabbaboy-core-linux-x64.tar.gz", "build/reuse-extracted"),
        ("candidate-macos", "Build and package macOS arm64 core once", "build/release-stage",
         'python3 "$RUNNER_TEMP/create-deterministic-archive.py"',
         "Smoke the downloaded player archive and relocated C/C++ consumers", "build/extracted-core",
         'cmake -DGBB_INSTALL_PREFIX="$prefix"', "Validate reused macOS core package",
         "build/reuse/gabbaboy-core-macos-arm64.tar.gz", "build/reuse-extracted-core"),
        ("candidate-windows", "Build and package Windows x64 core once", "build/release-stage",
         "tar -czf build/gabbaboy-core-windows-x64.tar.gz", "Qualify Windows release archive using the existing native consumer lane",
         "build/extracted", 'cmake -DGBB_INSTALL_PREFIX="$prefix"', "Validate reused Windows core package",
         "build/reuse/gabbaboy-core-windows-x64.tar.gz", "build/reuse-extracted"),
    )
    for (job_id, stage_name, stage_path, archive_command, smoke_name, extracted_path,
         consumer_command, reuse_name, reuse_archive, reuse_tree) in policies:
        job = _require_job("release", release, job_id)
        checkout = _checkouts(job)
        if len(checkout) != 1 or str(checkout[0].get("with", {}).get("fetch-depth")) != "0":
            raise Reject("fixture-admission-history", f"release.{job_id} must check out full history for immutable policy objects")
        stage_step = _fixture_step("release", job_id, job, stage_name)
        stage_command = (f'{FIXTURE_ADMISSION_TRUSTED_SCRIPT} --check-product-tree {stage_path} '
                         f'--layout core --repo-root . --write-inventory {CORE_PRODUCT_INVENTORY}')
        stage_call = _fixture_step_event("release", job_id, job, stage_name, stage_command,
                                         "fixture-product-stage",
                                         contains=("--layout", "core", "--repo-root", ".", "--write-inventory",
                                                   CORE_PRODUCT_INVENTORY), exact=True)
        archive_call = _fixture_step_event("release", job_id, job, stage_name, archive_command,
                                           "fixture-product-stage")
        if stage_call >= archive_call:
            raise Reject("fixture-product-stage", f"release.{job_id} must validate installed bytes before archive creation")

        smoke_step = _fixture_step("release", job_id, job, smoke_name)
        extract_call = _fixture_step_event("release", job_id, job, smoke_name,
                                           "bash tests/scripts/verify-release-candidate.sh --extract",
                                           "fixture-product-inventory-binding")
        extracted_command = (f'{FIXTURE_ADMISSION_TRUSTED_SCRIPT} --check-product-tree {extracted_path} '
                             f'--layout core --repo-root . --inventory {CORE_PRODUCT_INVENTORY}')
        extracted_call = _fixture_step_event("release", job_id, job, smoke_name, extracted_command,
                                             "fixture-product-inventory-binding",
                                             contains=("--layout", "core", "--repo-root", ".", "--inventory",
                                                       CORE_PRODUCT_INVENTORY), exact=True)
        consumer_call = _fixture_step_event("release", job_id, job, smoke_name, consumer_command,
                                            "fixture-product-inventory-binding")
        if not extract_call < extracted_call < consumer_call:
            raise Reject("fixture-product-inventory-binding", f"release.{job_id} must compare extracted bytes before consumers run")

        reuse_step = _fixture_step("release", job_id, job, reuse_name)
        reuse_extract = _fixture_step_event("release", job_id, job, reuse_name,
                                            f"bash tests/scripts/verify-release-candidate.sh --extract {reuse_archive}",
                                            "fixture-product-reuse", conditional=True)
        reuse_command = (f'{FIXTURE_ADMISSION_TRUSTED_SCRIPT} --check-product-tree {reuse_tree} '
                         f'--layout core --repo-root . --write-inventory {CORE_PRODUCT_INVENTORY}')
        reuse_call = _fixture_step_event("release", job_id, job, reuse_name, reuse_command, "fixture-product-reuse",
                                         contains=("--layout", "core", "--repo-root", ".", "--write-inventory",
                                                   CORE_PRODUCT_INVENTORY), conditional=True, exact=True)
        if reuse_extract >= reuse_call:
            raise Reject("fixture-product-reuse", f"release.{job_id} must validate reused bytes after safe extraction")

        overlay = [step for step in job.get("steps", [])
                   if f'git show "${{GITHUB_SHA}}:tests/scripts/verify-fixture-admission.py"' in str(step.get("run", ""))]
        if (len(overlay) != 1 or "if" in overlay[0] or
                job["steps"].index(overlay[0]) >= min(job["steps"].index(reuse_step), job["steps"].index(stage_step))):
            raise Reject("fixture-product-trust", f"release.{job_id} must load both trusted fixture checkers before reuse or build")
        # The admission checker invokes its sibling for committed PPU payloads.
        # Both scripts must come from the trusted workflow commit on every platform.
        for script in ("verify-fixture-admission.py", "verify-ppu-fixtures.py"):
            command = f'git show "${{GITHUB_SHA}}:tests/scripts/{script}" > "$RUNNER_TEMP/{script}"'
            _fixture_step_event("release", job_id, job, overlay[0]["name"], command,
                                "fixture-product-trust", exact=True)

    # The publisher is a separate job from the tagged candidate build. It reads only uploaded draft bytes into the
    # trusted checkout and runs the check without a token; the producer's GITHUB_ENV and RUNNER_TEMP cannot cross jobs.
    publisher = _require_job("release", release, "publish-qualified-release")
    trusted_checkouts = [step for step in _checkouts(publisher)
                         if step.get("with", {}).get("path") == "trusted"]
    if len(trusted_checkouts) != 1 or trusted_checkouts[0].get("with", {}).get("ref") != TRUSTED_SHA_REF \
            or str(trusted_checkouts[0].get("with", {}).get("fetch-depth")) != "0":
        raise Reject("fixture-product-trust", "release publisher must check out the full trusted workflow revision under trusted/")
    download = _fixture_step("release", "publish-qualified-release", publisher,
                             "Download uploaded Linux candidate for an isolated product check")
    verify = _fixture_step("release", "publish-qualified-release", publisher,
                           "Verify the uploaded Linux candidate with trusted checkers")
    platform_download = _fixture_step("release", "publish-qualified-release", publisher,
                                      "Download exact macOS and Windows product archives")
    platform_verify = _fixture_step("release", "publish-qualified-release", publisher,
                                    "Verify downloaded macOS and Windows product bytes with trusted policy")
    validate = _fixture_step("release", "publish-qualified-release", publisher,
                             "Validate draft candidate and all downloaded platform bytes")
    platform_commands = (
        ('gabbaboy-core-macos-arm64.tar.gz', 'gabbaboy-core-macos-arm64.tar.gz', 'core', 'macos-core'),
        ('gabbaboy-preview-macos-arm64.tar.gz', 'gabbaboy-preview-macos-arm64.tar.gz', 'player', 'macos-player'),
        ('gabbaboy-core-windows-x64.tar.gz', 'gabbaboy-core-windows-x64.tar.gz', 'core', 'windows-core'),
    )
    for archive_path, expected_name, product_layout, extraction_name in platform_commands:
        command = (f'python3 -I trusted/.github/scripts/verify-workflow-policy.py --check-product-archive '
                   f'build/platform-products/downloaded/{archive_path} --expected-name {expected_name} '
                   f'--layout {product_layout} --repo-root trusted '
                   f'--destination build/platform-products/extracted/{extraction_name}')
        _fixture_step_event("release", "publish-qualified-release", publisher, platform_verify["name"],
                            command, "fixture-product-trust", exact=True)
    if not _runs_under_errexit(platform_download) or not _runs_under_errexit(platform_verify) \
            or _names_token(platform_verify.get("env", {})) \
            or not all(name in platform_download.get("run", "") for name, *_ in platform_commands):
        raise Reject("fixture-product-trust", "downloaded macOS/Windows products must be data checked by a token-free trusted validator")
    platform_order = [publisher["steps"].index(step) for step in
                      (trusted_checkouts[0], platform_download, platform_verify, validate)]
    if platform_order != sorted(platform_order):
        raise Reject("fixture-product-trust", "macOS/Windows downloaded-byte validation must precede draft validation")
    expected_verify = ('bash trusted/tests/scripts/verify-release-candidate.sh --verify '
                       'trusted/build/linux-product/candidate-receipt.json '
                       'trusted/build/linux-product/gabbaboy-core-linux-x64.tar.gz '
                       '"$release_version" "$RELEASE_TAG" "$SOURCE_SHA" "$RELEASE_ID" '
                       'trusted/build/linux-product/gabbaboy-notices.txt '
                       'trusted/build/linux-product/source-receipt.json trusted/build/linux-product/build-receipt.json')
    _fixture_step_event("release", "publish-qualified-release", publisher, verify["name"],
                                      expected_verify, "fixture-product-trust", exact=True)
    if not _runs_under_errexit(download) or not _runs_under_errexit(verify) \
            or not _flat(download).count('gh release download "$RELEASE_TAG"') \
            or 'product_dir=trusted/build/linux-product' not in download.get("run", "") \
            or not all(f"--pattern {name}" in download.get("run", "") for name in (
                "candidate-receipt.json", "gabbaboy-core-linux-x64.tar.gz", "gabbaboy-notices.txt",
                "source-receipt.json", "build-receipt.json")) \
            or download.get("env", {}).get("GH_TOKEN") != "${{ github.token }}" \
            or _names_token(verify.get("env", {})) or _names_token(publisher.get("env", {})):
        raise Reject("fixture-product-trust", "Linux product verification must download every uploaded input and run without an ambient token")
    order = [publisher["steps"].index(step) for step in (trusted_checkouts[0], download, verify, validate)]
    if order != sorted(order):
        raise Reject("fixture-product-trust", "Linux product verification must use downloaded bytes after the trusted checkout and before publication")
    candidate_wrapper = (root / "tests/scripts/verify-release-candidate.sh").read_text(encoding="utf-8")
    if 'fixture_checker="$ROOT_DIR/tests/scripts/verify-fixture-admission.py"' not in candidate_wrapper \
            or 'fixture_checker=${GBB_FIXTURE_ADMISSION_CHECKER' in candidate_wrapper \
            or 'fixture_checker="$RUNNER_TEMP/verify-fixture-admission.py"' in candidate_wrapper:
        raise Reject("fixture-product-trust", "release candidate verifier must use only its checked-out trusted sibling checker")


def release_fixture_checker_path_controls(root: Path) -> int:
    """Prove ambient env and RUNNER_TEMP checker replacements cannot redirect the release verifier."""
    wrapper = root / "tests/scripts/verify-release-candidate.sh"
    bash = _trusted_bash_executable()
    with tempfile.TemporaryDirectory(prefix="gbb-release-checker-path-") as directory:
        scratch = Path(directory)
        fake_env_checker = scratch / "from-environment.py"
        fake_env_checker.write_text("raise SystemExit('environment checker was executed')\n", encoding="utf-8")
        cases = (
            ("conflicting environment override", {"GBB_FIXTURE_ADMISSION_CHECKER": str(fake_env_checker)}, False),
            ("replaced temporary checker", {}, True),
        )
        for label, extra_env, replace_temp in cases:
            runner_temp = scratch / ("runner-temp-replaced" if replace_temp else "runner-temp-empty")
            runner_temp.mkdir(exist_ok=True)
            temp_checker = runner_temp / "verify-fixture-admission.py"
            if replace_temp:
                temp_checker.write_text("raise SystemExit('temporary checker was executed')\n", encoding="utf-8")
            elif temp_checker.exists():
                temp_checker.unlink()
            environment = os.environ.copy()
            environment.pop("GBB_FIXTURE_ADMISSION_CHECKER", None)
            environment.update(extra_env)
            environment["RUNNER_TEMP"] = str(runner_temp)
            result = subprocess.run([bash, str(wrapper), "--self-test-trusted-checker"], cwd=root,
                                    env=environment, capture_output=True, text=True, check=False, timeout=10)
            expected = str(root / "tests/scripts/verify-fixture-admission.py").replace("\\", "/")
            if os.name == "nt" and len(expected) > 2 and expected[1:3] == ":/":
                expected = f"/{expected[0].lower()}{expected[2:]}"
            if result.returncode != 0 or f"PASS: trusted fixture checker path {expected}" not in result.stdout:
                raise SystemExit(f"release checker path control failed ({label}): "
                                 f"exit={result.returncode} stdout={result.stdout!r} stderr={result.stderr!r}")
            _mark_policy_control("helper", "fixture-checker-path", label)
    return len(cases)


def _trusted_bash_executable() -> str:
    """Select Git for Windows' Bash, avoiding the unrelated System32 WSL launcher."""
    if os.name != "nt":
        return "bash"
    result = subprocess.run(["git", "--exec-path"], capture_output=True, text=True, check=False, timeout=10)
    if result.returncode != 0:
        raise SystemExit(f"Git Bash discovery failed: {result.stderr.strip() or result.returncode}")
    exec_path = Path(result.stdout.strip()).resolve()
    if len(exec_path.parents) < 3:
        raise SystemExit(f"Git Bash discovery returned an unexpected Git exec path: {exec_path}")
    candidate = exec_path.parents[2] / "bin" / "bash.exe"
    if not candidate.is_file():
        raise SystemExit(f"Git Bash is missing beside the installed Git for Windows: {candidate}")
    return str(candidate)


def _check_ci_planning_lane(workflow: str, tree: dict) -> None:
    """The planning-only lane (D-21): a read-only classifier on the base commit's copy, a real planning-checks job, and
    the full-matrix condition on every heavy job. required-native itself is judged by check_ci."""
    triggers = tree.get("on")
    if not isinstance(triggers, dict) or set(triggers) != {"pull_request", "push", "workflow_call"} \
            or triggers.get("pull_request") != {"types": ["opened", "synchronize", "reopened"]} \
            or triggers.get("push") != {"branches": ["main", CI_QUALIFICATION_BRANCH]}:
        raise Reject("workflow-trigger", f"{workflow} must run on PR updates and pushes to main plus the exact Phase 28 qualification branch")
    changes = _require_job(workflow, tree, "changes")
    if _permissions(changes, tree["permissions"]) != {"contents": "read"}:
        raise Reject("producer-write-authority", "ci.changes must hold only contents: read")
    if changes.get("outputs", {}).get("kind") != "${{ steps.classify.outputs.kind }}":
        raise Reject("planning-lane", "ci.changes must publish kind from its classify step")
    release_steps = [step for step in changes.get("steps", []) if step.get("id") == "release_push"]
    if (changes.get("outputs", {}).get("qualified_release") != "${{ steps.release_push.outputs.qualified_release }}"
            or len(release_steps) != 1
            or _normalise_if(release_steps[0].get("if", "")) != CI_RELEASE_PUSH_STEP_CONDITION
            or release_steps[0].get("env") != {"PUSH_BEFORE": "${{ github.event.before }}"}
            or release_steps[0].get("shell") != "bash"
            or release_steps[0].get("run", "").strip() != CI_RELEASE_PUSH_SCRIPT.strip()):
        raise Reject("release-push-selector", "ci.changes must identify only the qualified version transitions on a main push")
    classify = [step for step in changes.get("steps", []) if step.get("id") == "classify"]
    run = str(classify[0].get("run", "")) if len(classify) == 1 else ""
    for pin in CI_CLASSIFIER_PINS:
        if pin not in run:
            raise Reject("classifier-source", f"ci.changes classify step must contain: {pin}")
    checkout = _checkouts(changes)
    if len(checkout) != 1 or str(checkout[0].get("with", {}).get("fetch-depth")) != "0":
        raise Reject("planning-lane", "ci.changes must check out the full history so the base commit can be read")
    for command in CI_CHANGES_COMMANDS:
        require_call(workflow, "changes", changes, command)
    lane = _require_job(workflow, tree, "planning-checks")
    if _needs(lane) != {"changes"} or _normalise_if(lane.get("if", "")) != \
            "github.event_name == 'pull_request' && needs.changes.outputs.kind == 'planning'":
        raise Reject("planning-lane", "ci.planning-checks must need changes and run only for pull-request planning changes")
    if _permissions(lane, tree["permissions"]) != {"contents": "read"}:
        raise Reject("producer-write-authority", "ci.planning-checks must hold only contents: read")
    for command in CI_PLANNING_COMMANDS:
        require_call(workflow, "planning-checks", lane, command)
    for job_id in CI_HEAVY_JOBS:
        job = _require_job(workflow, tree, job_id)
        if job_id == "native-linux":
            expected_condition = CI_PERF_GATE_CONDITION
        elif job_id == "perf-gate":
            expected_condition = f"{CI_PERF_GATE_CONDITION} || ({CI_RELEASE_EVIDENCE_CONDITION})"
        elif job_id == "linux-sanitizers":
            expected_condition = f"({CI_PULL_REQUEST_FULL_CONDITION}) || ({CI_RELEASE_EVIDENCE_CONDITION})"
        elif job_id in CI_PLATFORM_JOBS:
            expected_condition = CI_PLATFORM_CONDITION
        else:
            expected_condition = CI_PULL_REQUEST_FULL_CONDITION
        if "changes" not in _needs(job) or _normalise_if(job.get("if", "")) != expected_condition:
            raise Reject("planning-lane-condition", f"ci.{job_id} must need changes and use its exact approved PR/push guard")


def _check_ci_docs_lane(workflow: str, tree: dict) -> None:
    """The docs checker self-tests leave the other lanes only because one job runs all of them unless the base-commit
    classifier said nothing they read has changed. Unknown is run."""
    changes = _require_job(workflow, tree, "changes")
    if changes.get("outputs", {}).get("docs_controls") != "${{ steps.classify.outputs.docs_controls }}":
        raise Reject("docs-lane", "ci.changes must publish docs_controls from its classify step")
    lane = _require_job(workflow, tree, CI_DOCS_JOB)
    if _needs(lane) != {"changes"} or _normalise_if(lane.get("if", "")) != \
            f"{CI_PULL_REQUEST_FULL_CONDITION} && needs.changes.outputs.docs_controls != 'false'":
        raise Reject("docs-lane", f"ci.{CI_DOCS_JOB} must need changes and run unless the classifier said false")
    if _permissions(lane, tree["permissions"]) != {"contents": "read"}:
        raise Reject("producer-write-authority", f"ci.{CI_DOCS_JOB} must hold only contents: read")
    strategy = lane.get("strategy")
    if not isinstance(strategy, dict) or strategy.get("matrix") != {"half": ["even", "odd"]} or \
            lane.get("env") != {"DOCS_CONTROLS_HALF": CI_DOCS_HALVES}:
        raise Reject("docs-lane", f"ci.{CI_DOCS_JOB} must run both complementary halves of the docs self-tests")
    for command in CI_DOCS_COMMANDS:
        require_call(workflow, CI_DOCS_JOB, lane, command)
    for job_id, (name, value) in CI_DOCS_LANE_ENV.items():
        if _require_job(workflow, tree, job_id).get("env", {}).get(name) != value:
            raise Reject("docs-lane", f"ci.{job_id} must exclude exactly the docs self-tests through {name}")
    require_call(workflow, "native-linux", tree["jobs"]["native-linux"],
                 'grep -vE "$DOCS_CONTROLS_EXCLUDE" tests/expected-tests.txt > build/expected-lane.txt',
                 allow_always=True)


def _check_hosted_ppu_suite(native_linux: dict) -> None:
    """Separate passing suite evidence from failure-only encrypted diagnostics."""
    steps = native_linux["steps"]
    names = (
        "Capture installed CTest inventory for Phase 28", "Run the full CTest stream once",
        "Verify required test inventory from the same CTest output",
        "Attest installed CTest inventory outcome: ${{ steps.installed_inventory.outcome }}",
        "Record Phase 28 native failure diagnostics", "Verify privacy-safe Phase 28 failure diagnostics",
        "Retain Phase 28 native failure diagnostics", "Require the full CTest run to pass",
        "Require Phase 28 qualification inventory capture",
        "Record the Phase 28 native suite", "Retain the Phase 28 native suite",
    )
    found = [[index for index, step in enumerate(steps) if step.get("name") == name] for name in names]
    if any(len(indices) != 1 for indices in found) or [x[0] for x in found] != sorted(x[0] for x in found):
        raise Reject("ppu-qualification-suite", "ci.native-linux must capture and validate the same full CTest run before upload")
    (inventory, suite, verify, attest_inventory, diagnostics, privacy, diagnostic_upload, require_full,
     require_inventory, record, upload) = (steps[indices[0]] for indices in found)
    failure_if = (
        "always() && " + CI_QUALIFICATION_PUSH + " && "
        "(steps.installed_inventory.outcome != 'success' || "
        "steps.required_inventory.outcome != 'success' || "
        "steps.full_ctest.outcome != 'success')"
    )
    success_if = (
        CI_QUALIFICATION_PUSH + " && steps.installed_inventory.outcome == 'success' && "
        "steps.required_inventory.outcome == 'success' && steps.full_ctest.outcome == 'success'"
    )
    if (inventory.get("run") != "ctest --test-dir build --show-only=json-v1 > build/phase28-installed-inventory.json" or
            inventory.get("id") != "installed_inventory" or
            _normalise_if(inventory.get("if", "")) != CI_QUALIFICATION_PUSH or
            str(inventory.get("continue-on-error", "false")).lower() != "true" or
            attest_inventory.get("id") != "attest_installed_inventory" or
            _normalise_if(attest_inventory.get("if", "")) != "always() && " + CI_QUALIFICATION_PUSH or
            attest_inventory.get("env") != {
                "INSTALLED_INVENTORY_OUTCOME": "${{ steps.installed_inventory.outcome }}"} or
            attest_inventory.get("run") != 'test "$INSTALLED_INVENTORY_OUTCOME" = success' or
            "continue-on-error" in attest_inventory or
            suite.get("id") != "full_ctest" or suite.get("run") !=
            'ctest --test-dir build -E "$DOCS_CONTROLS_EXCLUDE" -T Test --no-compress-output --test-output-size-passed 16777216 '
            '--output-on-failure --no-tests=error --output-junit "cgb-corpus-ctest-${{ steps.corpus_run.outputs.run_nonce }}.xml" '
            "${{ github.event_name == 'pull_request' && '--stop-on-failure' || '' }}" or
            str(suite.get("continue-on-error", "false")).lower() != "true" or
            verify.get("id") != "required_inventory" or
            _normalise_if(verify.get("if", "")) != "always()" or
            str(verify.get("run", "")).strip() !=
            'grep -vE "$DOCS_CONTROLS_EXCLUDE" tests/expected-tests.txt > build/expected-lane.txt\n'
            'bash .github/scripts/verify-test-inventory.sh "build/cgb-corpus-ctest-${{ steps.corpus_run.outputs.run_nonce }}.xml" build/expected-lane.txt --installed' or
            _normalise_if(require_full.get("if", "")) != "always()" or
            require_full.get("env") != {"FULL_CTEST_OUTCOME": "${{ steps.full_ctest.outcome }}"} or
            require_full.get("run") != 'test "$FULL_CTEST_OUTCOME" = success' or "continue-on-error" in require_full):
        raise Reject("ppu-qualification-suite", "ci.native-linux must run the unfiltered suite and enforce its outcome and inventory")
    if (_normalise_if(diagnostics.get("if", "")) != failure_if or
            diagnostics.get("run") !=
            'python3 -I tests/scripts/run-ppu-qualification.py --record-hosted-diagnostics\n'
            '--rev "$GITHUB_SHA" --artifact-dir build/phase28/native-qualification\n'
            '--nonce "$CORPUS_RUN_NONCE"' or
            set(diagnostics.get("env", {})) != {
                "INSTALLED_INVENTORY_OUTCOME", "REQUIRED_INVENTORY_OUTCOME", "FULL_CTEST_OUTCOME",
                "CORPUS_RUN_NONCE", "GBB_PPU_SUITE_CERTIFICATE",
            } or
            diagnostics["env"].get("INSTALLED_INVENTORY_OUTCOME") != "${{ steps.installed_inventory.outcome }}" or
            diagnostics["env"].get("REQUIRED_INVENTORY_OUTCOME") != "${{ steps.required_inventory.outcome }}" or
            diagnostics["env"].get("FULL_CTEST_OUTCOME") != "${{ steps.full_ctest.outcome }}" or
            diagnostics["env"].get("CORPUS_RUN_NONCE") != "${{ steps.corpus_run.outputs.run_nonce }}" or
            not re.fullmatch(r"-----BEGIN CERTIFICATE-----\n(?:[A-Za-z0-9+/=]+\n)+-----END CERTIFICATE-----\s*",
                             str(diagnostics["env"].get("GBB_PPU_SUITE_CERTIFICATE", ""))) or
            "continue-on-error" in diagnostics):
        raise Reject("ppu-qualification-diagnostics", "failure diagnostics must bind actual outcomes, original files, exact source and certificate")
    if (_normalise_if(privacy.get("if", "")) != failure_if or privacy.get("id") != "native_diagnostics_privacy" or
            privacy.get("run") !=
            'python3 -I tests/scripts/run-ppu-qualification.py --check-hosted-diagnostics --rev "$GITHUB_SHA" '
            '--artifact-dir build/phase28/native-qualification --nonce "$CORPUS_RUN_NONCE"' or
            privacy.get("env", {}).get("INSTALLED_INVENTORY_OUTCOME") != "${{ steps.installed_inventory.outcome }}" or
            privacy.get("env", {}).get("REQUIRED_INVENTORY_OUTCOME") != "${{ steps.required_inventory.outcome }}" or
            privacy.get("env", {}).get("FULL_CTEST_OUTCOME") != "${{ steps.full_ctest.outcome }}" or
            privacy.get("env", {}).get("CORPUS_RUN_NONCE") != "${{ steps.corpus_run.outputs.run_nonce }}" or
            "continue-on-error" in privacy):
        raise Reject("ppu-qualification-diagnostics", "failure diagnostics must pass the exact public privacy/package check before upload")
    diagnostic_paths = ["build/phase28/native-qualification/diagnostics.json",
                        "build/phase28/native-qualification/diagnostics-originals.cms"]
    diagnostic_inputs = diagnostic_upload.get("with", {})
    expected_diagnostic_if = failure_if + " && steps.native_diagnostics_privacy.outcome == 'success'"
    if (_normalise_if(diagnostic_upload.get("if", "")) != expected_diagnostic_if or
            diagnostic_upload.get("uses") != "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02" or
            diagnostic_inputs.get("name") != "ppu-qualification-native-diagnostics-${{ github.run_id }}-${{ github.run_attempt }}" or
            str(diagnostic_inputs.get("path", "")).splitlines() != diagnostic_paths or
            diagnostic_inputs.get("if-no-files-found") != "error" or
            str(diagnostic_inputs.get("retention-days")) != "7"):
        raise Reject("ppu-qualification-diagnostics", "failure artifact upload must be exact, encrypted-only and privacy-gated")
    expected_outcomes = {
        "INSTALLED_INVENTORY_OUTCOME": "${{ steps.installed_inventory.outcome }}",
        "REQUIRED_INVENTORY_OUTCOME": "${{ steps.required_inventory.outcome }}",
        "FULL_CTEST_OUTCOME": "${{ steps.full_ctest.outcome }}",
    }
    if (_normalise_if(require_inventory.get("if", "")) != "always() && " + CI_QUALIFICATION_PUSH or
            require_inventory.get("env") != expected_outcomes or
            require_inventory.get("run") !=
            'test "$INSTALLED_INVENTORY_OUTCOME" = success\n'
            'test "$REQUIRED_INVENTORY_OUTCOME" = success\n'
            'test "$FULL_CTEST_OUTCOME" = success' or "continue-on-error" in require_inventory):
        raise Reject("ppu-qualification-suite", "qualification push must enforce capture, inventory and suite outcomes")
    for step in (record, upload):
        if _normalise_if(step.get("if", "")) != success_if or "continue-on-error" in step:
            raise Reject("ppu-qualification-suite", "passing suite records and receipts require successful exact inventory and suite outcomes")
    env = record.get("env", {})
    if (set(env) != {"FULL_CTEST_OUTCOME", "CORPUS_RUN_NONCE", "GBB_PPU_SUITE_CERTIFICATE"} or
            env["FULL_CTEST_OUTCOME"] != "${{ steps.full_ctest.outcome }}" or
            env["CORPUS_RUN_NONCE"] != "${{ steps.corpus_run.outputs.run_nonce }}" or
            not re.fullmatch(r"-----BEGIN CERTIFICATE-----\n(?:[A-Za-z0-9+/=]+\n)+-----END CERTIFICATE-----\s*",
                             str(env["GBB_PPU_SUITE_CERTIFICATE"])) or
            record.get("run") != 'python3 -I tests/scripts/run-ppu-qualification.py --record-hosted-suite '
            '--rev "$GITHUB_SHA" --artifact-dir build/phase28/native-qualification'):
        raise Reject("ppu-qualification-suite", "ci.native-linux must record its observed CTest outcome for the exact source")
    expected_paths = ["build/phase28/native-qualification/suite-receipt.json",
                      "build/phase28/native-qualification/suite-originals.cms"]
    inputs = upload.get("with", {})
    if (not str(upload.get("uses", "")).startswith("actions/upload-artifact@") or
            inputs.get("name") != "ppu-qualification-suite-${{ github.run_id }}-${{ github.run_attempt }}" or
            str(inputs.get("path", "")).splitlines() != expected_paths or
            inputs.get("if-no-files-found") != "error" or str(inputs.get("retention-days")) != "7"):
        raise Reject("ppu-qualification-suite", "ci.native-linux must upload the exact encrypted evidence, without raw CTest files")


def check_ci(root: Path) -> None:
    name = "ci"
    tree = read_workflow(root / ".github/workflows/ci.yml")
    if tree.get("permissions") != {"contents": "read"}:
        raise Reject("workflow-permissions", "ci must declare only top-level contents: read")
    _check_actions(name, tree)
    _check_disabled(name, tree)
    _check_bounded_downloads(name, tree)
    _check_ignored_failures(name, tree)
    job = _require_job(name, tree, "linux-sanitizers")
    perms = _permissions(job, tree["permissions"])
    if perms != {"actions": "read", "contents": "read"}:
        raise Reject("fuzz-producer-permissions", "ci.linux-sanitizers must hold only actions: read and contents: read")
    _check_checkout_credentials(name, tree, ("linux-sanitizers",))
    _upload(job, name, "linux-sanitizers", "v02-fuzz-${{ github.run_id }}-${{ github.run_attempt }}",
            ("build-asan/v02-fuzz-receipt.json", "build-asan/fuzz-artifacts/"), retain_on_failure=True)
    if any(_writes(_permissions(item, tree["permissions"])) for item in tree["jobs"].values()):
        raise Reject("producer-write-authority", "ci must not grant write authority to any job")
    gate = _require_job(name, tree, "required-native")
    _require_needs(name, "required-native", gate, CI_REQUIRED_NATIVE_NEEDS, "workflow-dependency")
    if _normalise_if(gate.get("if", "")) != "github.event_name == 'pull_request' && always()":
        raise Reject("workflow-dependency", "ci.required-native must run always() for PRs and stay skipped on the qualification push")
    for var, lane in (("LINUX_SANITIZERS", "linux-sanitizers"), ("LINUX_SANITIZER_TESTS", "linux-sanitizers-tests"),
                       ("LINUX_SANITIZER_ACCEPTANCE", "linux-sanitizers-acceptance"),
                       ("NATIVE_LINUX", "native-linux"), ("CMAKE_FLOOR", "cmake-floor-3-25-3"),
                       ("PERF_GATE", "perf-gate")):
        mapped = [step.get("env", {}).get(var) for step in gate.get("steps", [])]
        if "${{ needs." + lane + ".result }}" not in mapped:
            raise Reject("workflow-dependency", f"ci.required-native must read the {lane} result")
    for var, expression in CI_AGGREGATOR_ENV.items():
        if expression not in [step.get("env", {}).get(var) for step in gate.get("steps", [])]:
            raise Reject("workflow-dependency", f"ci.required-native must pass {var}: {expression}")
    require_call(name, "required-native", gate, "python3 -I .github/scripts/check-required-native.py")
    _check_ci_planning_lane(name, tree)
    _check_ci_docs_lane(name, tree)
    for command in CI_REQUIRED:
        require_call(name, "linux-sanitizers", job, command)
    native_linux = _require_job(name, tree, "native-linux")
    for command in CI_BUDGET_COMMANDS:
        require_call(name, "native-linux", native_linux, command)
    base_steps = [step for step in native_linux.get("steps", []) if step.get("id") == "budget_base"]
    base_run = str(base_steps[0].get("run", "")) if len(base_steps) == 1 else ""
    for needle in CI_BUDGET_BASE_PINS:
        if needle not in base_run:
            raise Reject("budget-base-fallback", f"ci.native-linux budget_base step must contain: {needle}")
    perf_job = _require_job(name, tree, "perf-gate")
    if perf_job.get("runs-on") != "ubuntu-24.04":
        raise Reject("runner-image", "ci.perf-gate must run on the pinned ubuntu-24.04 image")
    for command in PERF_GATE_COMMANDS[1:]:
        require_call(name, "perf-gate", perf_job, command)
    require_call(name, "perf-gate", perf_job, "python3 -I tests/scripts/verify-perf-gate.py --self-test-receipt")
    check_ppu_cost_collection_policy(root, tree, perf_job)
    gate_at = require_call(name, "perf-gate", perf_job,
                           'bash tests/scripts/run-ppu-cost.sh --qualify --rev "$GITHUB_SHA" --output-dir build/phase28/perf')
    seeded_at = require_call(name, "perf-gate", perf_job, "bash tests/scripts/run-perf-gate.sh --seeded-regression")
    receipt_uploads = [step for step in _artifact_steps(perf_job, "upload")
                       if step.get("with", {}).get("name") == "perf-gate-${{ github.run_id }}-${{ github.run_attempt }}"]
    privacy_steps = [step for step in perf_job.get("steps", [])
                     if step.get("id") == "perf_privacy" and step.get("name") == "Verify privacy-safe Cachegrind logs"]
    expected_upload_if = "${{ always() && steps.perf_privacy.outcome == 'success' }}"
    if (len(receipt_uploads) != 1 or len(privacy_steps) != 1 or
            receipt_uploads[0].get("if") != expected_upload_if):
        raise Reject("artifact-flow", "ci.perf-gate must retain same-run receipts only after the Cachegrind privacy check")
    upload_at = perf_job["steps"].index(receipt_uploads[0])
    privacy_at = perf_job["steps"].index(privacy_steps[0])
    if not gate_at[0] < privacy_at < upload_at < seeded_at[0]:
        raise Reject("artifact-flow", "ci.perf-gate must retain its receipt after the deciding gate and before seeded controls")
    for shard, commands in CI_SANITIZER_SHARDS.items():
        shard_job = _require_job(name, tree, shard)
        for command in commands:
            require_call(name, shard, shard_job, command)
    for command, var, conditional in CI_STATUS_CALLS:
        require_call(name, "linux-sanitizers", job, command, conditional=conditional, errexit_off=True, status_var=var)
    _check_state_pin_native_jobs(root, tree)
    _check_hosted_ppu_suite(native_linux)


def check_ppu_cost_collection_policy(root: Path, workflow_tree: dict, job: dict) -> None:
    """Bind bounded PPU collection, its run identity, and retained evidence to the existing Linux job."""
    wrapper_path = root / "tests/scripts/run-ppu-cost.sh"
    verifier_path = root / "tests/scripts/verify-ppu-cost.py"
    try:
        wrapper = wrapper_path.read_text(encoding="utf-8")
        verifier = verifier_path.read_text(encoding="utf-8")
    except OSError as error:
        raise Reject("ppu-cost-collector", "bounded PPU collector source is missing") from error

    route = 'bash tests/scripts/run-ppu-cost.sh --qualify --rev "$GITHUB_SHA" --output-dir build/phase28/perf'
    route_at = require_call("ci", "perf-gate", job, route)
    if any("bash tests/scripts/run-perf-gate.sh --gate" in str(step.get("run", ""))
           for step in job.get("steps", [])):
        raise Reject("ppu-cost-collector", "ci.perf-gate must reach the legacy gate through the bounded collector")
    if "QUALIFY_DEADLINE_SECONDS = 600" not in verifier or "--_qualify" not in wrapper:
        raise Reject("ppu-cost-cap", "bounded collector must keep its single 600-second parent deadline")
    collector_start = verifier.find("def run_qualification(")
    collector_end = verifier.find("\nclass _SyntheticRunner", collector_start)
    collector = verifier[collector_start:collector_end] if collector_start >= 0 and collector_end > collector_start else ""
    correctness_at = collector.find("validate_probe(validated_probe, manifest, harness_source)")
    profile_at = collector.find('"valgrind", "--tool=cachegrind"', correctness_at)
    if correctness_at < 0 or profile_at <= correctness_at:
        raise Reject("ppu-cost-correctness", "full correctness validation must precede both Cachegrind repeats")
    for required in ("start_new_session=(os.name == \"posix\")", "os.killpg(process.pid, signal.SIGTERM)",
                     "--cache-sim=no"):
        if required not in verifier:
            raise Reject("ppu-cost-collector", "collector lost owned-process cleanup or full-process Ir mode")
    evaluator_start = verifier.find("def validate_receipt_data(")
    evaluator_end = verifier.find("\ndef _kill_owned_process_group(", evaluator_start)
    evaluator = verifier[evaluator_start:evaluator_end] if evaluator_start >= 0 and evaluator_end > evaluator_start else ""
    if "ir_variation_limit" in evaluator or "ir_ratio_limit" in evaluator:
        raise Reject("ppu-cost-collector", "supplemental Ir must not gain a variation threshold")

    bindings = {
        "GBB_PPU_EXPECTED_REVISION": "${{ github.sha }}",
        "GBB_PPU_EXPECTED_RUN_ID": "${{ github.run_id }}",
        "GBB_PPU_EXPECTED_RUN_ATTEMPT": "${{ github.run_attempt }}",
    }
    steps = job.get("steps", [])
    for key, value in bindings.items():
        if not any(step.get("env", {}).get(key) == value for step in steps):
            raise Reject("ppu-cost-binding", f"ci.perf-gate must bind {key} to {value}")
    for command in (
        "bash tests/scripts/run-ppu-cost.sh --self-test-driver",
        "python3 -I tests/scripts/verify-ppu-cost.py --self-test-receipt",
        "python3 -I tests/scripts/verify-ppu-cost.py --self-test-ci",
    ):
        require_call("ci", "perf-gate", job, command)

    artifact_name = "perf-gate-${{ github.run_id }}-${{ github.run_attempt }}"
    retained_paths = (
        "build/perf-gate-receipt.json", "build/phase28/perf/ppu-cost-receipt.json",
        "build/phase28/perf/legacy-perf-gate-receipt.json",
        "build/phase28/perf/cachegrind.ir.1.out", "build/phase28/perf/cachegrind.ir.2.out",
        "build/phase28/perf/cachegrind.ir.1.log", "build/phase28/perf/cachegrind.ir.2.log",
        "build/phase28/perf/probe-validate.stdout.txt",
        "build/phase28/perf/probe-measure.1.stdout.txt",
        "build/phase28/perf/probe-measure.2.stdout.txt",
    )
    privacy_steps = [step for step in steps if step.get("name") == "Verify privacy-safe Cachegrind logs"]
    if (len(privacy_steps) != 1 or privacy_steps[0].get("id") != "perf_privacy" or
            _normalise_if(privacy_steps[0].get("if", "")) != "always()" or
            privacy_steps[0].get("run") !=
            "python3 -I tests/scripts/verify-ppu-cost.py --check-public-logs --repo . --output-dir build/phase28/perf"):
        raise Reject("artifact-flow", "ci.perf-gate must privacy-check separate Cachegrind logs before retention")
    uploads = [step for step in _artifact_steps(job, "upload")
               if step.get("with", {}).get("name") == artifact_name]
    if len(uploads) != 1:
        raise Reject("artifact-flow", "ci.perf-gate must retain exactly one run-scoped perf artifact")
    upload = uploads[0]
    upload_paths = str(upload.get("with", {}).get("path", "")).splitlines()
    if (upload.get("with", {}).get("if-no-files-found") != "error" or
            not set(retained_paths) <= set(upload_paths) or
            _normalise_if(upload.get("if", "")) !=
            "always() && steps.perf_privacy.outcome == 'success'"):
        raise Reject("artifact-flow", "ci.perf-gate artifact must retain the separate logs only after the privacy check")
    if str(upload.get("with", {}).get("retention-days")) != "7" or job["steps"].index(upload) <= route_at[0]:
        raise Reject("ppu-cost-retention", "supplemental and legacy evidence must be retained for seven days after collection")


def _check_state_pin_native_jobs(root: Path, tree: dict) -> None:
    """Require immutable-base state pins and installed package consumers on each existing native OS lane."""
    workflow = "ci"
    expected_path = root / "tests/expected-tests.txt"
    try:
        expected_tests = set(expected_path.read_text(encoding="utf-8").splitlines())
    except OSError as error:
        raise Reject("state-pin-inventory", "tests/expected-tests.txt is unavailable") from error
    required_inventory = {"state_portable_pins", "state_pin_controls", "installed_consumer_c",
                          "installed_consumer_cpp", "preview_package_smoke"}
    if not required_inventory <= expected_tests:
        raise Reject("state-pin-inventory", "expected test inventory omits a state pin control or installed consumer")

    for job_id, (platform, artifact_prefix) in STATE_PIN_NATIVE_JOBS.items():
        job = _require_job(workflow, tree, job_id)
        checkout = _checkouts(job)
        if len(checkout) != 1 or str(checkout[0].get("with", {}).get("fetch-depth")) != "0":
            raise Reject("state-pin-base", f"ci.{job_id} must fetch full history for an immutable PR/push base")
        base_steps = [step for step in job.get("steps", []) if step.get("id") == "state_pin_base"]
        if len(base_steps) != 1:
            raise Reject("state-pin-base", f"ci.{job_id} must resolve exactly one immutable state pin base")
        base_step = base_steps[0]
        base_env = base_step.get("env", {})
        base_run = str(base_step.get("run", ""))
        for key, expression in (("EVENT_NAME", "${{ github.event_name }}"),
                                ("PR_BASE", "${{ github.event.pull_request.base.sha }}"),
                                ("PUSH_BEFORE", "${{ github.event.before }}")):
            if base_env.get(key) != expression:
                raise Reject("state-pin-base", f"ci.{job_id} state pin base must read the immutable PR/push event SHA")
        if base_run.strip("\n") != STATE_PIN_BASE_RUN or set(base_env) != {"EVENT_NAME", "PR_BASE", "PUSH_BEFORE"} or \
                set(base_step) - {"name", "id", "shell", "env", "run"} or base_step.get("shell", "bash") != "bash":
            raise Reject("state-pin-base", f"ci.{job_id} state pin base must be exactly the pinned event-base resolution")
        configure = [step for step in job.get("steps", []) if step.get("name") == "Configure"]
        if len(configure) != 1 or configure[0].get("env", {}).get("STATE_PIN_BASE") != \
                "${{ steps.state_pin_base.outputs.base }}":
            raise Reject("state-pin-base", f"ci.{job_id} Configure must consume the resolved immutable base")
        configure_run = str(configure[0].get("run", ""))
        if job_id == "native-windows":
            base_arg = '-DGBB_STATE_PIN_BASE_REV="$env:STATE_PIN_BASE"'
        else:
            base_arg = '-DGBB_STATE_PIN_BASE_REV="$STATE_PIN_BASE"'
        if base_arg not in configure_run:
            raise Reject("state-pin-base", f"ci.{job_id} Configure must pass the event base into the pin ratchet")

        pin_steps = [step for step in job.get("steps", [])
                     if step.get("name") == "Run state pins against the immutable event base"]
        if len(pin_steps) != 1 or STATE_PIN_TEST_COMMAND not in str(pin_steps[0].get("run", "")):
            raise Reject("state-pin-target", f"ci.{job_id} must execute the compiled state_portable_pins target")
        pin_env = pin_steps[0].get("env", {})
        if pin_env.get("GBB_STATE_PIN_RECEIPT") != "${{ github.workspace }}/build/state-pin-receipt.json" or \
                pin_env.get("GBB_STATE_PLATFORM") != platform:
            raise Reject("state-pin-receipt", f"ci.{job_id} must write a path-free, platform-labelled pin receipt")
        require_call(workflow, job_id, job, STATE_PIN_TEST_COMMAND)

        uploads = [step for step in _artifact_steps(job, "upload")
                   if str(step.get("with", {}).get("name", "")).startswith(artifact_prefix + "-")]
        if len(uploads) != 1:
            raise Reject("state-pin-receipt", f"ci.{job_id} must retain exactly one platform pin receipt")
        upload = uploads[0]
        details = upload.get("with", {})
        if upload.get("if") != "always()" or details.get("path") != "build/state-pin-receipt.json" or \
                details.get("if-no-files-found") != "error" or str(details.get("retention-days")) != "7" or \
                "${{ github.run_id }}" not in details.get("name", "") or \
                "${{ github.run_attempt }}" not in details.get("name", ""):
            raise Reject("state-pin-receipt", f"ci.{job_id} pin receipt artifact must be run-scoped and retained")

        require_call(workflow, job_id, job, "cmake --install build --prefix build/package-prefix")
        require_call(workflow, job_id, job, "ctest --test-dir build")
        # Each native lane reads the ledger that names exactly what it runs: the positive Windows ledger,
        # the append-only POSIX inventory for macOS, and the derived lane file for the full Linux stream.
        inventory_expected = {
            "native-linux": "build/expected-lane.txt",
            "native-macos": "tests/expected-tests.txt",
            "native-windows": "tests/expected-tests-windows.txt",
        }[job_id]
        require_call(workflow, job_id, job, "bash .github/scripts/verify-test-inventory.sh",
                     contains=(inventory_expected, "--installed"),
                     allow_always=(job_id == "native-linux"))


PERF_ATTRIBUTION_COMMANDS = (
    "bash tests/scripts/run-perf-gate.sh --attribution-dry-run",
    "bash tests/scripts/run-perf-gate.sh --attribution",
)


def check_perf_attribution(root: Path) -> None:
    """The dispatched D-17 measurement job: manual trigger only, read-only, never pushes (D-02a)."""
    name = "perf-attribution"
    tree = read_workflow(root / ".github/workflows/perf-attribution.yml")
    if _trigger_names(tree) != {"workflow_dispatch"}:
        raise Reject("workflow-trigger", "perf-attribution must trigger on workflow_dispatch only")
    if tree.get("permissions") != {"contents": "read"}:
        raise Reject("workflow-permissions", "perf-attribution must declare only top-level contents: read")
    _check_actions(name, tree)
    _check_disabled(name, tree)
    _check_bounded_downloads(name, tree)
    _check_ignored_failures(name, tree)
    _check_run_expressions(name, tree)
    _check_checkout_credentials(name, tree, tree["jobs"])
    if set(tree["jobs"]) != {"attribution"}:
        raise Reject("job-unclassified", "perf-attribution must hold exactly the attribution job")
    job = tree["jobs"]["attribution"]
    if _writes(_permissions(job, tree["permissions"])) or "permissions" in job:
        raise Reject("producer-write-authority", "perf-attribution.attribution must not hold or widen permissions")
    _check_unprivileged(name, tree, "attribution")
    if job.get("runs-on") != "ubuntu-24.04":
        raise Reject("runner-image", "perf-attribution must run on the pinned ubuntu-24.04 image")
    for command in PERF_ATTRIBUTION_COMMANDS:
        require_call(name, "attribution", job, command)


NIGHTLY_COMMANDS = (
    "cmake --preset phase1-asan -DGBB_TEST_INSTALL_PREFIX=",
    "cmake --build --preset phase1-asan",
    "ctest --preset phase1-asan --parallel 2 -R '^acceptance_stall_diagnosis(_replay_[12])?$' --output-on-failure --no-tests=error",
)


# The red report (IN-03). The replay is skipped by the dry run, which runs the same reporting body with every write replaced by a
# recorded line; the open issue is reused only on an exact title AND the label, never on a title phrase.
NIGHTLY_REPLAY_IF = "${{ !inputs.report_red_dry_run }}"
NIGHTLY_REPORT_IF = "${{ failure() || (always() && inputs.report_red_dry_run) }}"
NIGHTLY_ISSUE_TITLE = "nightly-red: asan-full-replay"
NIGHTLY_ISSUE_LABEL = "nightly-red"
NIGHTLY_DRY_RUN_ENV = "${{ inputs.report_red_dry_run && 'true' || 'false' }}"
NIGHTLY_DEDUPE_FILTER = "[.[] | select(.title == env.ISSUE_TITLE and any(.labels[]; .name == env.ISSUE_LABEL))]"
NIGHTLY_REPORT_STEP_TIMEOUT_MAX = 5
_NIGHTLY_BARE_WRITE = re.compile(r"(?m)^\s*(?:gh\s+(?:issue\s+(?:create|comment|edit|close|reopen)|label\s+(?:create|edit|delete))\b)")


def _check_nightly_report(job: dict) -> None:
    where = "nightly-asan.report-red"
    if _needs(job) != {"asan-full-replay"} or str(job.get("if", "")).strip() != NIGHTLY_REPORT_IF:
        raise Reject("nightly-report-trigger", f"{where} must need asan-full-replay and run only if: {NIGHTLY_REPORT_IF}")
    if job.get("permissions") != {"issues": "write"}:
        raise Reject("nightly-report-permissions", f"{where} must hold issues: write as its only permission")
    if _checkouts(job) or any("uses" in step for step in job.get("steps", [])):
        raise Reject("nightly-report-checkout", f"{where} must not check out source or use any action")
    # The job's own timeout needs a ledger row citing a completed report-red run, and none exists until the dry run has been
    # dispatched on a pushed head (the job has only ever been skipped). Until then the bound is the reporting step's; once the
    # row is cited, the job-level timeout-minutes and its ledger row are judged by check_timeout_ledger like any other job.
    steps = job.get("steps", [])
    if len(steps) != 1:
        raise Reject("nightly-report-body", f"{where} must hold exactly the one reporting step")
    step = steps[0]
    minutes = str(step.get("timeout-minutes", ""))
    if not minutes.isdigit() or not 1 <= int(minutes) <= NIGHTLY_REPORT_STEP_TIMEOUT_MAX:
        raise Reject("nightly-report-timeout", f"{where} reporting step needs a timeout-minutes of at most {NIGHTLY_REPORT_STEP_TIMEOUT_MAX}")
    env = step.get("env", {})
    if env.get("ISSUE_TITLE") != NIGHTLY_ISSUE_TITLE or env.get("ISSUE_LABEL") != NIGHTLY_ISSUE_LABEL \
            or env.get("DRY_RUN") != NIGHTLY_DRY_RUN_ENV:
        raise Reject("nightly-report-body", f"{where} must pass the exact title, the label and the dry-run flag through env")
    run = str(step.get("run", ""))
    flat = _flat(step)
    if NIGHTLY_DEDUPE_FILTER not in run or 'gh issue list --state open --label "$ISSUE_LABEL" --limit 100 ' not in run \
            or "--search" in run or "in:title" in run:
        raise Reject("nightly-report-dedupe", f"{where} must find the open issue by exact title and label, not by a title phrase search")
    if 'issue_write issue create --title "$ISSUE_TITLE" --label "$ISSUE_LABEL"' not in run \
            or 'issue_write issue comment "$number"' not in run or "issue_write label create" not in run:
        raise Reject("nightly-report-dedupe", f"{where} must create the issue with the label, comment on a match and create the label when it is missing")
    if 'if [ "$DRY_RUN" = true ]; then' not in run or "DRY-RUN not sent" not in run or 'gh "$@"' not in run:
        raise Reject("nightly-report-dry-run", f"{where} must route every write through issue_write, which only records it in a dry run")
    if _NIGHTLY_BARE_WRITE.search(run.replace('gh "$@"', "")) or re.search(r"\|\|\s*true", flat) \
            or str(step.get("continue-on-error", "false")).lower() not in ("", "false"):
        raise Reject("nightly-report-dry-run", f"{where} writes to GitHub outside issue_write or ignores a failure")


def check_nightly(root: Path) -> None:
    """The scheduled full ASan stall replay (D-19, D-108): two triggers, a read-only replay job that runs the repository
    code, and a separate report job that alone holds issues: write, has no checkout and runs no repository code (T-16-07)."""
    name = "nightly-asan"
    tree = read_workflow(root / ".github/workflows/nightly-asan.yml")
    if _trigger_names(tree) != {"schedule", "workflow_dispatch"}:
        raise Reject("workflow-trigger", "nightly-asan must trigger on schedule and workflow_dispatch only")
    dispatch = tree["on"].get("workflow_dispatch") if isinstance(tree.get("on"), dict) else None
    inputs = dispatch.get("inputs") if isinstance(dispatch, dict) else None
    if not isinstance(inputs, dict) or set(inputs) != {"report_red_dry_run"} or not isinstance(inputs["report_red_dry_run"], dict) \
            or inputs["report_red_dry_run"].get("type") != "boolean" or str(inputs["report_red_dry_run"].get("default")) != "false":
        raise Reject("workflow-trigger", "nightly-asan workflow_dispatch may take only the boolean report_red_dry_run input, default false")
    if tree.get("permissions") != {"contents": "read"}:
        raise Reject("workflow-permissions", "nightly-asan must declare only top-level contents: read")
    _check_actions(name, tree)
    _check_disabled(name, tree)
    _check_bounded_downloads(name, tree)
    _check_ignored_failures(name, tree)
    _check_run_expressions(name, tree)
    if set(tree["jobs"]) != {"asan-full-replay", "report-red"}:
        raise Reject("job-unclassified", "nightly-asan must hold exactly the asan-full-replay and report-red jobs")
    replay = tree["jobs"]["asan-full-replay"]
    if "permissions" in replay or _writes(_permissions(replay, tree["permissions"])):
        raise Reject("producer-write-authority", "nightly-asan.asan-full-replay must not hold or widen permissions")
    _check_unprivileged(name, tree, "asan-full-replay")
    _check_checkout_credentials(name, tree, ("asan-full-replay",))
    if replay.get("runs-on") != "ubuntu-24.04":
        raise Reject("runner-image", "nightly-asan.asan-full-replay must run on the pinned ubuntu-24.04 image")
    if "timeout-minutes" not in replay:
        raise Reject("job-timeout", "nightly-asan.asan-full-replay must carry timeout-minutes")
    if str(replay.get("if", "")).strip() != NIGHTLY_REPLAY_IF:
        raise Reject("nightly-replay-trigger", f"nightly-asan.asan-full-replay may be skipped only by the dry run: if: {NIGHTLY_REPLAY_IF}")
    for command in NIGHTLY_COMMANDS:
        require_call(name, "asan-full-replay", replay, command)
    _check_nightly_report(tree["jobs"]["report-red"])


def _check_residual_classification(roles=None, subject=None, exempt=None, overlays=None) -> None:
    """Every residual job is named once: it runs tagged code (job token forbidden) or is a reasoned exemption."""
    roles = RELEASE_ROLES if roles is None else roles
    subject = RESIDUAL_SUBJECT_JOBS if subject is None else subject
    exempt = TOKEN_SCOPE_EXEMPT if exempt is None else exempt
    overlays = TRUSTED_OVERLAYS if overlays is None else overlays
    residual = {job_id for job_id, role in roles.items() if role == "residual"}
    if set(subject) & set(exempt) or residual != set(subject) | set(exempt) or len(set(subject)) != len(subject):
        raise Reject("residual-classification", "every residual job must be in exactly one of RESIDUAL_SUBJECT_JOBS or TOKEN_SCOPE_EXEMPT")
    if any(not isinstance(reason, str) or not reason.strip() for reason in exempt.values()):
        raise Reject("residual-classification", "every TOKEN_SCOPE_EXEMPT job needs a non-empty reason")
    if not set(overlays) <= set(subject):
        raise Reject("residual-classification", "TRUSTED_OVERLAYS may name only RESIDUAL_SUBJECT_JOBS")


def _check_release_presence(workflow: str, tree: dict) -> None:
    jobs = tree["jobs"]
    for job_id, items in RELEASE_PRESENCE.items():
        job = _require_job(workflow, tree, job_id)
        for item in items:
            kind = item[0]
            if kind == "env":
                if item[1] not in (job.get("env") or {}):
                    raise Reject("release-presence", f"{_where(workflow, job_id)} does not define env {item[1]}")
            elif kind == "if":
                if item[1] not in str(job.get("if", "")):
                    raise Reject("release-presence", f"{_where(workflow, job_id)} job if: lacks {item[1]}")
            elif kind == "step-if":
                guarded = [step for step in job.get("steps", []) if step.get("name") == item[1]]
                if len(guarded) != 1 or item[2] not in str(guarded[0].get("if", "")):
                    raise Reject("release-presence", f"{_where(workflow, job_id)} step {item[1]!r} is not guarded by {item[2]}")
            elif kind == "step-lines":
                named = [step for step in job.get("steps", []) if step.get("name") == item[1]]
                lines = []
                if len(named) == 1 and "if" not in named[0] and _runs_under_errexit(named[0]):
                    lines = [line.strip() for line in str(named[0].get("run", "")).splitlines()
                             if line.strip() and not line.strip().startswith("#")]
                wanted = list(item[2])
                if not any(lines[at:at + len(wanted)] == wanted for at in range(len(lines))):
                    raise Reject("release-presence", f"{_where(workflow, job_id)} step {item[1]!r} does not refuse a partial candidate set")
            else:
                try:
                    require_call(workflow, job_id, jobs[job_id], item[1], conditional=item[2])
                except Reject as exc:
                    raise Reject("release-presence", f"{_where(workflow, job_id)} lacks required wiring: {exc}") from exc
    for key, expected in RELEASE_GUARD_EXPRESSIONS.items():
        job = _require_job(workflow, tree, key[0])
        if len(key) == 1:
            actual, subject = job.get("if", ""), "job if:"
        else:
            named = [step for step in job.get("steps", []) if step.get("name") == key[1]]
            actual, subject = (named[0].get("if", "") if len(named) == 1 else ""), f"step {key[1]!r} if:"
        if _normalise_if(actual) != _normalise_if(expected):
            raise Reject("release-presence", f"{_where(workflow, key[0])} {subject} is not exactly the pinned guard {expected!r}")
    for job_id, runner in RELEASE_RUNNERS.items():
        actual = _require_job(workflow, tree, job_id).get("runs-on")
        if actual != runner:
            raise Reject("runner-image", f"{_where(workflow, job_id)} must run on {runner}, not {actual or 'an unset image'}")


def _check_macos_runner_pin(root: Path, workflow: str, job_id: str, expected: str) -> None:
    tree = read_workflow(root / ".github/workflows" / workflow)
    actual = _require_job(workflow, tree, job_id).get("runs-on")
    if actual != expected:
        raise Reject("runner-image", f"{_where(workflow, job_id)} must run on {expected}, not {actual or 'an unset image'}")


def _check_release_macos_receipt_runner(root: Path) -> None:
    workflow = "release.yml"
    tree = read_workflow(root / ".github/workflows" / workflow)
    job = _require_job(workflow, tree, "candidate-macos")
    steps = [step for step in job.get("steps", []) if step.get("name") == RELEASE_MACOS_BUILD_STEP]
    run = str(steps[0].get("run", "")) if len(steps) == 1 else ""
    commands = [index for index, line in enumerate(run.splitlines()) if line == "python3 - <<'PY'"]
    lines = run.splitlines()
    endings = [index for index, line in enumerate(lines) if line == "PY"]
    if len(steps) != 1 or len(commands) != 1 or len(endings) != 1 or endings[0] <= commands[0] \
            or any(line.strip() for line in lines[endings[0] + 1:]):
        raise Reject("runner-image", "release.candidate-macos must have one terminal receipt-producing Python heredoc")
    try:
        producer = ast.parse("\n".join(lines[commands[0] + 1:endings[0]]))
        canonical_producer = ast.parse(RELEASE_MACOS_RECEIPT_PRODUCER)
    except SyntaxError as exc:
        raise Reject("runner-image", "release.candidate-macos receipt producer is not valid Python") from exc
    if ast.dump(producer, include_attributes=False) != ast.dump(canonical_producer, include_attributes=False):
        raise Reject("runner-image", "release.candidate-macos receipt producer differs from the trusted canonical producer")

    def is_path_call(node) -> bool:
        return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "Path"
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "pathlib"
                and len(node.args) == 1 and isinstance(node.args[0], ast.Constant)
                and node.args[0].value == RELEASE_MACOS_RECEIPT_PATH)

    writers = [node for node in ast.walk(producer)
               if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "write_text"
               and is_path_call(node.func.value)]
    top_level_writers = [node.value for node in producer.body if isinstance(node, ast.Expr)
                         and isinstance(node.value, ast.Call) and node.value in writers]
    if len(writers) != 1 or len(top_level_writers) != 1 or top_level_writers[0] is not writers[0] or not writers[0].args:
        raise Reject("runner-image", "release.candidate-macos must write one macOS build receipt to its pinned path")
    payload = writers[0].args[0]
    if not (isinstance(payload, ast.BinOp) and isinstance(payload.op, ast.Add)
            and isinstance(payload.right, ast.Constant) and payload.right.value == "\n"):
        raise Reject("runner-image", "release.candidate-macos receipt writer must append one newline to its JSON payload")
    dump = payload.left
    if not (isinstance(dump, ast.Call) and isinstance(dump.func, ast.Attribute) and dump.func.attr == "dumps"
            and isinstance(dump.func.value, ast.Name) and dump.func.value.id == "json" and dump.args
            and isinstance(dump.args[0], ast.Dict)):
        raise Reject("runner-image", "release.candidate-macos receipt writer must serialize a literal JSON object")
    receipt = dump.args[0]
    if any(not isinstance(key, ast.Constant) or not isinstance(key.value, str) for key in receipt.keys):
        raise Reject("runner-image", "release.candidate-macos receipt object must not use computed or expanded keys")

    def field_values(name: str):
        return [value for key, value in zip(receipt.keys, receipt.values) if key.value == name]

    runner = field_values("runner")
    platform = field_values("platform")
    if (len(runner) != 1 or not isinstance(runner[0], ast.Constant)
            or runner[0].value != MACOS_QUALIFICATION_RUNNER or len(platform) != 1
            or not isinstance(platform[0], ast.Constant) or platform[0].value != "macos-arm64"):
        raise Reject("runner-image", "release.candidate-macos build receipt must bind its macos-arm64 runner to macos-15")


def _check_macos_qualification_runners(root: Path) -> None:
    for (workflow, job_id), expected in MACOS_QUALIFICATION_JOBS.items():
        _check_macos_runner_pin(root, workflow, job_id, expected)
    _check_release_macos_receipt_runner(root)


def _trigger_names(tree: dict) -> set[str]:
    on = tree.get("on")
    if isinstance(on, dict):
        return set(on)
    if isinstance(on, list):
        return {str(item) for item in on}
    if isinstance(on, str) and on:
        return {on}
    return set()


def _check_release_triggers(workflow: str, tree: dict) -> None:
    extra = _trigger_names(tree) - RELEASE_TRIGGERS
    if extra:
        raise Reject("workflow-trigger", f"{workflow} may only be started by {sorted(RELEASE_TRIGGERS)}, not {sorted(extra)}")


def _check_release_entrypoint(root: Path) -> None:
    """release.yml is reusable, and the release-please workflow must call it as a job so that the release outputs and
    the candidate jobs live in one workflow run."""
    release = read_workflow(root / ".github/workflows/release.yml")
    if "workflow_call" not in _trigger_names(release):
        raise Reject("release-entrypoint", "release.yml must be a reusable workflow (workflow_call)")
    entry = read_workflow(root / ".github/workflows" / RELEASE_ENTRYPOINT_WORKFLOW)
    if not any(job.get("uses") == RELEASE_LOCAL_PATH for job in entry["jobs"].values()):
        raise Reject("release-entrypoint", f"{RELEASE_ENTRYPOINT_WORKFLOW} must call {RELEASE_LOCAL_PATH} from a job")


# --------------------------------------------------------------------------- release lifecycle script (RM-028, D-20)
# The attach, manifest, final-gate and publication steps of release.yml are bodies of .github/scripts/release-evidence-lifecycle.sh,
# so the production workflow and the local replay run the same commands. The judge therefore reads each step that calls the
# script as if its body were inline: every rule below (command reachability, order, trusted-judge paths, token scope) keeps
# judging the exact text that runs. A mode that is not called, called from the wrong job, called with a path outside the trusted
# checkout, or defined twice is rejected, so extracted code can never be unused or substituted.
LIFECYCLE_SCRIPT = ".github/scripts/release-evidence-lifecycle.sh"
LIFECYCLE_MODES = {
    "attach-evidence": "attach-v02-evidence",
    "validate-evidence": "candidate-platform-manifest",
    "build-manifest": "candidate-platform-manifest",
    "validate-draft": "publish-qualified-release",
    "final-gate": "publish-qualified-release",
    "nightly-gate": "publish-qualified-release",
    "publish-draft": "publish-qualified-release",
}
_LIFECYCLE_CALL = re.compile(r"^bash trusted/\.github/scripts/release-evidence-lifecycle\.sh ([a-z-]+)$")


def lifecycle_regions(text: str) -> dict[str, str]:
    """The verbatim body of every mode: the lines between its BEGIN and END markers, each defined exactly once."""
    regions: dict[str, str] = {}
    for mode in LIFECYCLE_MODES:
        begin, end = f"\n# BEGIN {mode}\n", f"\n# END {mode}\n"
        if text.count(begin) != 1 or text.count(end) != 1 or text.find(begin) > text.find(end):
            raise Reject("lifecycle-wiring", f"{LIFECYCLE_SCRIPT} must define the mode {mode} exactly once between its BEGIN and END markers")
        function = f"\nlifecycle_{mode.replace('-', '_')}() {{{begin}"
        if text.count(function) != 1:
            raise Reject("lifecycle-wiring", f"{LIFECYCLE_SCRIPT} mode {mode} must be the body of its own function")
        if f"\n  {mode}) lifecycle_{mode.replace('-', '_')} ;;\n" not in text:
            raise Reject("lifecycle-wiring", f"{LIFECYCLE_SCRIPT} does not dispatch the mode {mode} to its function")
        regions[mode] = text[text.find(begin) + len(begin):text.find(end)]
    _check_lifecycle_skeleton(text)
    return regions


# WR-C02: the script outside the regions is a pinned skeleton. Without it a function override (`python3() { return 0; }`),
# a `trap 'exit 0' ERR`, or an extra first `case` arm (`nightly-gate) exit 0 ;;`, which bash takes before the real one)
# kept every region and dispatch line intact while the gates never ran. Comment and blank lines are free.
LIFECYCLE_USAGE_ARM = ("  *) printf 'usage: release-evidence-lifecycle.sh " + "|".join(LIFECYCLE_MODES) +
                       "\\n' >&2; exit 2 ;;")


def _check_lifecycle_skeleton(text: str) -> None:
    outside = text
    for mode in LIFECYCLE_MODES:
        begin, end = f"\n# BEGIN {mode}\n", f"\n# END {mode}\n"
        start, stop = outside.find(begin), outside.find(end)
        outside = outside[:start + 1] + outside[stop + len(end):]
    lines = [line.rstrip() for line in outside.split("\n") if line.strip() and not line.lstrip().startswith("#")]
    functions = [f"lifecycle_{mode.replace('-', '_')}" for mode in LIFECYCLE_MODES]
    expected = ["set -euo pipefail"]
    for function in functions:
        expected += [f"{function}() {{", "}"]
    expected.append('case "${1:-}" in')
    expected += [f"  {mode}) {function} ;;" for mode, function in zip(LIFECYCLE_MODES, functions)]
    expected += [LIFECYCLE_USAGE_ARM, "esac"]
    if lines != expected:
        first = next((index for index, (got, want) in enumerate(zip(lines, expected)) if got != want), min(len(lines), len(expected)))
        got = lines[first] if first < len(lines) else "<end of script>"
        want = expected[first] if first < len(expected) else "<end of script>"
        raise Reject("lifecycle-wiring", f"{LIFECYCLE_SCRIPT} outside its mode regions must be the pinned skeleton: "
                     f"found {got[:80]!r} where {want[:80]!r} belongs")


def expand_lifecycle(workflow: str, tree: dict, root: Path) -> None:
    path = root / LIFECYCLE_SCRIPT
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise Reject("lifecycle-wiring", f"{workflow} calls {LIFECYCLE_SCRIPT}, which cannot be read: {exc.strerror}") from exc
    regions = lifecycle_regions(text)
    called: dict[str, str] = {}
    for job_id, job in tree["jobs"].items():
        for step in job.get("steps", []):
            run = str(step.get("run", "")).strip()
            if "release-evidence-lifecycle.sh" not in run:
                continue
            match = _LIFECYCLE_CALL.fullmatch(run)
            if not match or match.group(1) not in LIFECYCLE_MODES:
                raise Reject("lifecycle-wiring", f"{_where(workflow, job_id)} must call the lifecycle script exactly as "
                             "'bash trusted/.github/scripts/release-evidence-lifecycle.sh MODE' with a known mode")
            mode = match.group(1)
            if LIFECYCLE_MODES[mode] != job_id or mode in called:
                raise Reject("lifecycle-wiring", f"{_where(workflow, job_id)} must not call the lifecycle mode {mode}: "
                             f"it belongs to {LIFECYCLE_MODES[mode]} and runs once")
            called[mode] = job_id
            step["run"] = regions[mode]
    missing = sorted(set(LIFECYCLE_MODES) - set(called))
    if missing:
        raise Reject("lifecycle-wiring", f"{workflow} never calls the extracted lifecycle mode(s) {', '.join(missing)}: extracted code must be executed by the workflow")


ATTACH_REUSE_GUARD = 'if [[ "${RETRY:-}" == true ]]; then'
ATTACH_REUSE_DOWNLOAD = 'gh release download "$RELEASE_TAG" --repo "$GH_REPO" --pattern "$name" --dir "$RUNNER_TEMP/attached-$name"'


# IN-01: the attached bytes are judged on their own BEFORE any regenerated copy is replaced. The check reads the attachments
# (downloaded first) and the live asset list; a refusal must leave the regenerated evidence untouched, so it precedes the
# copy that reuses the attachments and the recovery decision.
ATTACH_TAMPER_CHECK = ('bash trusted/.github/scripts/verify-release-gates.sh --check-attached-evidence "$RELEASE_TAG" "$SOURCE_SHA" '
                       '"$RUNNER_TEMP/attached-assets.json" "$RUNNER_TEMP"')
ATTACH_REUSE_COPY = 'cp "$RUNNER_TEMP/attached-$name/$name" "$dir/$name"'


def _check_attach_reuse(workflow: str, job: dict) -> None:
    """Evidence already attached to the draft replaces regenerated bytes only on a retry, after an independent tamper check
    of the attached bytes and before the recovery decision, and without any write; the downstream owner validators then
    judge those bytes against the tag source."""
    if job.get("env", {}).get("RETRY") != "${{ inputs.retry }}":
        raise Reject("attach-reuse-env", f"{_where(workflow, 'attach-v02-evidence')} RETRY must be the workflow's inputs.retry")
    runs = [step.get("run", "") for step in job.get("steps", []) if "attach evidence without replacing any asset" in step.get("name", "")]
    if len(runs) != 1:
        raise Reject("attach-reuse-unguarded", f"{_where(workflow, 'attach-v02-evidence')} needs exactly one attach step")
    text = runs[0]
    guard, download, decision = text.find(ATTACH_REUSE_GUARD), text.find(ATTACH_REUSE_DOWNLOAD), text.find("--check-recovery")
    if guard < 0 or download < guard or not (guard < decision):
        raise Reject("attach-reuse-unguarded", f"{_where(workflow, 'attach-v02-evidence')} must take attached evidence only inside the retry guard and before the recovery decision")
    block = text[guard:decision]
    if re.search(r"gh release (upload|edit|delete)|gh api[^\n]*(-X|--method)", block):
        raise Reject("attach-reuse-write", f"{_where(workflow, 'attach-v02-evidence')} reuse of attached evidence must not write to the release")
    check, copy = text.find(ATTACH_TAMPER_CHECK), text.find(ATTACH_REUSE_COPY)
    if check < 0 or copy < 0 or text.count(ATTACH_TAMPER_CHECK) != 1 or text.count(ATTACH_REUSE_COPY) != 1:
        raise Reject("attach-tamper-order", f"{_where(workflow, 'attach-v02-evidence')} must judge the attached evidence with --check-attached-evidence "
                     "once and reuse it with one copy")
    if not (guard < download < check < copy < decision):
        raise Reject("attach-tamper-order", f"{_where(workflow, 'attach-v02-evidence')} must download the attached evidence, run the independent "
                     "tamper check, and only then replace the regenerated copies, all before the recovery decision")


def check_release(root: Path) -> None:
    name = "release"
    _check_residual_classification()
    tree = read_workflow(root / ".github/workflows/release.yml")
    expand_lifecycle(name, tree, root)
    if tree.get("permissions") != {"contents": "read"}:
        raise Reject("workflow-permissions", "release must declare only top-level contents: read")
    _check_release_triggers(name, tree)
    _check_actions(name, tree)
    _check_disabled(name, tree)
    _check_bounded_downloads(name, tree)
    _check_ignored_failures(name, tree)
    _check_run_expressions(name, tree)
    jobs = tree["jobs"]
    perf_gate_artifact_name(read_workflow(root / ".github/workflows/ci.yml"), tree)
    for job_id in jobs:
        if job_id not in RELEASE_ROLES:
            raise Reject("job-unclassified", f"{_where(name, job_id)} has no declared trust role; classify it in the policy")
    for job_id, role in RELEASE_ROLES.items():
        job = _require_job(name, tree, job_id)
        perms = _permissions(job, tree["permissions"])
        if role in ("producer", "trusted-reader") and _writes(perms):
            raise Reject("producer-write-authority", f"{_where(name, job_id)} runs {role} work with write authority")
        if role == "producer":
            _check_unprivileged(name, tree, job_id)
            _check_checkout_credentials(name, tree, (job_id,))
            _require_needs(name, job_id, job, {"release", "candidate"}, "workflow-dependency")
            checkouts = _checkouts(job)
            if len(checkouts) != 1 or checkouts[0].get("with", {}).get("ref") != SUBJECT_REF:
                raise Reject("producer-checkout", f"{_where(name, job_id)} must check out exactly the tagged source")
            artifact, files = RELEASE_ARTIFACTS[job_id]
            _upload(job, name, job_id, artifact, files)
        elif role == "trusted-reader":
            if perms != {"actions": "read", "contents": "read"}:
                raise Reject("reader-permissions", f"{_where(name, job_id)} needs only actions: read and contents: read")
            _check_checkout_credentials(name, tree, (job_id,))
            _check_trusted_checkout(name, job_id, job, TRUSTED_SHA_REF, "trusted")
            _require_needs(name, job_id, job, {"release", "candidate"}, "workflow-dependency")
            artifact, files = RELEASE_ARTIFACTS[job_id]
            _upload(job, name, job_id, artifact, files)
        elif role == "residual":
            _check_checkout_credentials(name, tree, (job_id,))
            _check_token_subject_execution(name, job_id, job, job_wide=job_id in TOKEN_SCOPE_EXEMPT)
            if job_id in RESIDUAL_SUBJECT_JOBS:
                _check_token_scope(name, job_id, job)
            if job_id in TRUSTED_OVERLAYS:
                _check_trusted_overlay(name, job_id, job, TRUSTED_OVERLAYS[job_id])
        elif role == "platform":
            # A called workflow with read-only authority; check_platform_lanes judges what it calls and on which source.
            if _writes(perms) or "steps" in job:
                raise Reject("producer-write-authority", f"{_where(name, job_id)} must be a read-only platform call")
            _require_needs(name, job_id, job, {"release", "candidate"}, "workflow-dependency")
        elif role == "attacher":
            if perms != {"contents": "write"}:
                raise Reject("attacher-permissions", f"{_where(name, job_id)} must hold exactly contents: write")
            _check_checkout_credentials(name, tree, (job_id,))
            _check_trusted_checkout(name, job_id, job, TRUSTED_SHA_REF, "trusted", optional=True)
            _require_needs(name, job_id, job, {"release", "candidate", "candidate-corpus", "candidate-fuzz", "candidate-performance", "candidate-libretro"}, "attacher-dependencies")
            for producer in ("candidate-corpus", "candidate-fuzz", "candidate-performance", "candidate-libretro"):
                _download(job, name, job_id, RELEASE_ARTIFACTS[producer][0])
                if f"needs.{producer}.result == 'success'" not in str(job.get("if", "")):
                    raise Reject("attacher-dependencies", f"{_where(name, job_id)} must run only after {producer} succeeded")
            if any(SUBJECT_EXECUTION.search(step.get("run", "")) for step in job.get("steps", [])):
                raise Reject("attacher-subject-execution", f"{_where(name, job_id)} must execute trusted code only")
    _require_needs(name, "candidate-platform-manifest", jobs["candidate-platform-manifest"], {"attach-v02-evidence"}, "workflow-dependency")
    _require_needs(name, "publish-qualified-release", jobs["publish-qualified-release"], {"candidate-platform-manifest"}, "workflow-dependency")
    _require_needs(name, "publish-qualified-release", jobs["publish-qualified-release"], {"candidate-fuzz"}, "workflow-dependency")
    if "needs.candidate-fuzz.result == 'success'" not in str(jobs["publish-qualified-release"].get("if", "")):
        raise Reject("workflow-dependency", "release publisher must wait for the exact-source performance receipt producer")
    for job_id in ("candidate-platform-manifest", "publish-qualified-release"):
        job = jobs[job_id]
        _check_checkout_credentials(name, tree, (job_id,))
        trusted = [step for step in _checkouts(job) if step.get("with", {}).get("path") == "trusted"]
        if len(trusted) != 1 or trusted[0]["with"].get("ref") != TRUSTED_SHA_REF:
            raise Reject("judge-trust", f"{_where(name, job_id)} needs one trusted checkout of ref {TRUSTED_SHA_REF} at path trusted")
        _check_no_subject_execution(name, job_id, job)
    for job_id, commands in RELEASE_REQUIRED.items():
        for command in commands:
            if job_id == "publish-qualified-release" and command in (commands[2], commands[4]):
                continue  # Final validation and publication positions are checked together below.
            require_call(name, job_id, jobs[job_id], command, conditional=command == PERFORMANCE_MEASURE and job_id == "candidate-performance")
    _check_performance_reuse(name, jobs["candidate-performance"])
    _check_release_performance_consumer(jobs["candidate-performance"])
    _check_candidate_rehearsal_binding(name, jobs["candidate"])
    _check_host_smoke_wiring(name, "candidate", jobs["candidate"], "linux-x64", smoke_required=True)
    _check_host_smoke_wiring(name, "candidate-macos", jobs["candidate-macos"], "macos-arm64", smoke_required=True)
    _check_host_smoke_wiring(name, "candidate-windows", jobs["candidate-windows"], "windows-x64",
                             smoke_required=False)
    window_copy_at = require_call(name, "candidate", jobs["candidate"], VERSION_WINDOW_SOURCE_COPY)
    window_check_at = require_call(name, "candidate", jobs["candidate"], VERSION_WINDOW_SOURCE_CALL)
    if window_copy_at >= window_check_at:
        raise Reject("judge-trust", "release candidate must copy the trusted version-window checker before requiring the active record")
    _check_attach_reuse(name, jobs["attach-v02-evidence"])
    attacher = jobs["attach-v02-evidence"]
    libretro_attach_check = require_call(name, "attach-v02-evidence", attacher,
                                         LIBRETRO_VERIFY_CALL + "build/libretro-assets")
    libretro_inventory = require_call(
        name, "attach-v02-evidence", attacher,
        'python3 -I trusted/.github/scripts/verify-published-release-assets.py --inventory "$RUNNER_TEMP/libretro-inventory.json"',
        conditional=True,
    )
    if libretro_attach_check >= libretro_inventory:
        raise Reject("release-presence", "the attacher must qualify the libretro producer bytes before any attachment")
    _check_fuzz_source_binding(name, tree)
    _check_fuzz_wait_budget(name, tree)
    publisher = jobs["publish-qualified-release"]
    gate_command = RELEASE_REQUIRED["publish-qualified-release"][2]
    try:
        gate_at = require_call(name, "publish-qualified-release", publisher, gate_command)
    except Reject as missing_gate:
        try:
            require_call(name, "publish-qualified-release", publisher, gate_command, step_guard=LEGACY_PUBLICATION_GUARD)
        except Reject:
            raise missing_gate from None
        raise Reject("publication-order", "the final downloaded-byte gate must run before the guarded publication step") from None
    libretro_final_check = require_call(name, "publish-qualified-release", publisher,
                                        LIBRETRO_VERIFY_CALL + "build/release-final")
    if libretro_final_check >= gate_at:
        raise Reject("publication-order", "release qualification must verify the downloaded libretro package before the final byte gate")
    publish_at = require_call(name, "publish-qualified-release", publisher,
                              RELEASE_REQUIRED["publish-qualified-release"][4], step_guard=LEGACY_PUBLICATION_GUARD)
    for index, step in enumerate(publisher["steps"]):
        if index != publish_at[0] and any(event.words[:3] == ["gh", "release", "edit"] for event in _step_events(step)):
            raise Reject("publication-order", "release edit is outside the qualified and guarded publisher step")
    if gate_at >= publish_at:
        raise Reject("publication-order", f"{_where(name, 'publish-qualified-release')} must run the final downloaded-byte gate before the one publication transition")
    _download(publisher, name, "publish-qualified-release", RELEASE_ARTIFACTS["candidate-fuzz"][0])
    _check_pre_publish_inventory(name, publisher)
    # Recovery decides from independently read live state BEFORE any retry write (P15-09): inventory, then the decision,
    # then the upload; and the published-asset readback only after the one publication transition.
    upload = 'gh release upload "$RELEASE_TAG" "build/release-final/$name" --repo "$GH_REPO"'
    inventory_at = require_call(name, "publish-qualified-release", publisher, _PUBLISH_INVENTORY)
    recovery_at = require_call(name, "publish-qualified-release", publisher, _PUBLISH_RECOVERY)
    upload_at = require_call(name, "publish-qualified-release", publisher, upload, conditional=True)
    if not inventory_at < recovery_at < upload_at:
        raise Reject("recovery-order", f"{_where(name, 'publish-qualified-release')} must decide recovery from live state before any final-metadata upload")
    nightly_at = require_call(name, "publish-qualified-release", publisher, NIGHTLY_GATE_CALL)
    if not gate_at < nightly_at < publish_at:
        raise Reject("nightly-gate-order", f"{_where(name, 'publish-qualified-release')} must run the nightly ASan replay gate after the final "
                     "downloaded-byte gate and before the one publication transition")
    if _permissions(publisher, tree["permissions"]).get("actions") != "read":
        raise Reject("nightly-gate-permissions", f"{_where(name, 'publish-qualified-release')} needs exactly actions: read to list the nightly runs")
    readback_at = require_call(name, "publish-qualified-release", publisher,
                               RELEASE_REQUIRED["publish-qualified-release"][3] + ' "$assets" build/release-final/api-assets.json',
                               step_guard=LEGACY_PUBLICATION_GUARD)
    if readback_at <= publish_at:
        raise Reject("publication-order", f"{_where(name, 'publish-qualified-release')} must read published assets back after the publication transition")
    for job_id, calls in RELEASE_SMOKE_REQUIRED.items():
        for command, extra in calls:
            require_call(name, job_id, jobs[job_id], command, contains=extra, conditional=True)
    _check_release_presence(name, tree)
    _require_needs(name, "candidate-windows", _require_job(name, tree, "candidate-windows"), {"release", "candidate-macos"}, "workflow-dependency")
    _check_release_entrypoint(root)
    attach = jobs["attach-v02-evidence"]
    require_call(name, "attach-v02-evidence", attach, 'gh release upload "$RELEASE_TAG" "$1/$2" --repo "$GH_REPO"', conditional=True)
    require_call(name, "attach-v02-evidence", attach, ATTACH_TAMPER_CHECK, conditional=True)
    attach_call = require_call(name, "attach-v02-evidence", attach, 'attach "$dir" "$name"', conditional=True)
    attach_inventory_at = require_call(name, "attach-v02-evidence", attach, _ATTACH_INVENTORY)
    attach_recovery_at = require_call(name, "attach-v02-evidence", attach, _ATTACH_RECOVERY)
    if not attach_inventory_at < attach_recovery_at < attach_call:
        raise Reject("recovery-order", f"{_where(name, 'attach-v02-evidence')} must decide recovery from live state before any evidence upload")
    # Last, so every other rule's diagnostic keeps priority over this one.
    # Scope: only these five jobs check out and build the tagged tree while a step holds the token. The
    # trusted-reader (candidate-fuzz) and the attacher (attach-v02-evidence) check out only the trusted
    # workflow revision (ref github.sha, path trusted, persist-credentials false, _check_trusted_checkout),
    # never run the tagged tree, and read producer artifacts as data through trusted verifiers.
    for job_id, role in RELEASE_ROLES.items():
        if role == "residual":
            _check_token_step_commands(name, job_id, jobs[job_id], job_wide=job_id in TOKEN_SCOPE_EXEMPT)


# --------------------------------------------------------------------------- timeout ledger (D-20)
LEDGER_PATH = ".github/ci-timeouts.json"
LEDGER_WHOLE_RUN_MINUTES = Fraction(30)
LEDGER_NORMAL_FIELDS = frozenset({"timeout_minutes", "cited_run_id", "cited_sha", "p50_minutes", "samples", "provisional"})
LEDGER_NORMAL_OPTIONAL = frozenset({"tree_equal_sha", "cited_tree", "cited_job_name", "disclosure"})
LEDGER_BOUND_FIELDS = frozenset({"timeout_minutes", "release_bound", "provisional", "sizing_basis"})
# D-20 'release-bound ledger row (Phase 16)': no release_bound row remains after RM-027. Keep the narrow legacy whitelist and
# expiry rule so any row reintroduced at VERSION > 0.2.1 is refused; a generic skip is never allowed.
LEDGER_RELEASE_BOUND_KEYS = ("release.yml:attach-v02-evidence", "release.yml:candidate-fuzz", "release-rehearsal.yml:judge",
                             # D-111: the rehearsal producers that cannot pass until the version-bound ledger and the owner-recorded
                             # performance review exist; a provisional row would make the rehearsal judge's own --release-head check circular.
                             "release-rehearsal.yml:corpus", "release-rehearsal.yml:aggregate")
LEDGER_BOUND_LAST_VERSION = (0, 2, 1)
_P50 = re.compile(r"^[0-9]+(?:\.[0-9]+)?$")
_SHA40 = re.compile(r"^[0-9a-f]{40}$")
_LEDGER_JOB_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._()/-]{0,99}$")
_LEDGER_DISCLOSURE = re.compile(r"^[\x20-\x7e]{1,400}$")


def _ledger_pairs(pairs):
    seen: dict = {}
    for key, value in pairs:
        if key in seen:
            raise Reject("timeout-ledger-schema", f"{LEDGER_PATH} repeats the key {key!r}")
        seen[key] = value
    return seen


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _project_version(root: Path) -> tuple[int, int, int]:
    try:
        text = (root / "CMakeLists.txt").read_text(encoding="utf-8")
    except OSError as exc:
        raise Reject("timeout-ledger-release-bound", f"cannot read CMakeLists.txt to check the release-bound expiry: {exc.strerror}") from exc
    match = re.search(r"project\(\s*\w+\s+VERSION\s+(\d+)\.(\d+)\.(\d+)", text)
    if not match:
        raise Reject("timeout-ledger-release-bound", "CMakeLists.txt has no project VERSION to check the release-bound expiry against")
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def _run_git(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run one bounded git query against the explicitly selected object database."""
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False, timeout=30)


def _workflow_job_block(text: str | None, job_id: str) -> str | None:
    """Return one top-level workflow job block, or None when the workflow/job is absent."""
    if text is None:
        return None
    lines = text.splitlines()
    start = next((index for index, line in enumerate(lines) if line == f"  {job_id}:"), None)
    if start is None:
        return None
    end = len(lines)
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if line.strip() and len(line) - len(line.lstrip()) <= 2:
            end = index
            break
    return "\n".join(lines[start:end])


def check_ledger_git_objects(ledger, git_root: Path, main_ref: str, release_head: bool,
                             git=_run_git, disclosure_base: str | None = None,
                             workflow_root: Path | None = None) -> None:
    """Prove tree-equal citations against a fixed git object database; optional disclosure checks compare job blocks."""
    anchors = [(key, row) for key, row in ledger.items() if isinstance(row, dict) and "tree_equal_sha" in row]
    if not anchors and not (release_head and any(isinstance(row, dict) and "tree_equal_sha" in row for row in ledger.values())) \
            and disclosure_base is None:
        return

    def run(*args: str, code: str = "timeout-ledger-git-unavailable", key: str | None = None):
        try:
            result = git(*args, cwd=git_root)
        except (OSError, subprocess.SubprocessError) as exc:
            subject = f"{key}: " if key else ""
            raise Reject(code, f"{subject}git {' '.join(args)} failed: {exc}") from exc
        if result.returncode != 0:
            subject = f"{key}: " if key else ""
            detail = result.stderr.strip()[:200] if result.stderr else f"exit {result.returncode}"
            raise Reject(code, f"{subject}git {' '.join(args)} failed: {detail}")
        return result

    resolved_main = None
    if anchors:
        resolved_main = run("rev-parse", "--verify", "--end-of-options", f"{main_ref}^{{commit}}").stdout.strip()
        if not _SHA40.fullmatch(resolved_main):
            raise Reject("timeout-ledger-git-unavailable", f"git did not resolve {main_ref!r} to a commit id")
        for key, row in anchors:
            anchor = row["tree_equal_sha"]
            tree = run("rev-parse", "--verify", "--end-of-options", f"{anchor}^{{tree}}", key=key).stdout.strip()
            if not _SHA40.fullmatch(tree):
                raise Reject("timeout-ledger-git-unavailable", f"{key}: git did not resolve the tree-equal anchor to a tree id")
            if tree != row["cited_tree"]:
                raise Reject("timeout-ledger-tree-mismatch", f"{key}: cited_tree {row['cited_tree']} differs from anchor tree {tree}")
            try:
                ancestor = git("merge-base", "--is-ancestor", anchor, resolved_main, cwd=git_root)
            except (OSError, subprocess.SubprocessError) as exc:
                raise Reject("timeout-ledger-git-unavailable", f"{key}: git merge-base failed: {exc}") from exc
            if ancestor.returncode == 1:
                raise Reject("timeout-ledger-anchor-not-on-main", f"{key}: tree-equal anchor is not an ancestor of {main_ref}")
            if ancestor.returncode != 0:
                detail = ancestor.stderr.strip()[:200] if ancestor.stderr else f"exit {ancestor.returncode}"
                raise Reject("timeout-ledger-git-unavailable", f"{key}: git merge-base --is-ancestor failed: {detail}")

    if release_head:
        for key, row in anchors:
            cited_sha = row["cited_sha"]
            try:
                readable = git("cat-file", "-e", f"{cited_sha}^{{commit}}", cwd=git_root)
                if readable.returncode != 0:
                    detail = readable.stderr.strip()[:200] if readable.stderr else f"exit {readable.returncode}"
                    raise Reject("timeout-ledger-cited-object-missing", f"{key}: cited run head {cited_sha} is unreadable: {detail}")
                cited_tree = git("rev-parse", "--verify", "--end-of-options", f"{cited_sha}^{{tree}}", cwd=git_root)
            except (OSError, subprocess.SubprocessError) as exc:
                raise Reject("timeout-ledger-cited-object-missing", f"{key}: cited run head is unreadable: {exc}") from exc
            if cited_tree.returncode != 0 or not _SHA40.fullmatch(cited_tree.stdout.strip()) \
                    or cited_tree.stdout.strip() != row["cited_tree"]:
                detail = cited_tree.stderr.strip()[:200] if cited_tree.stderr else "cited tree is unreadable or differs"
                raise Reject("timeout-ledger-cited-object-missing", f"{key}: cited run head {cited_sha} is unreadable or has the wrong tree: {detail}")

    if disclosure_base is not None:
        if workflow_root is None:
            workflow_root = git_root
        base_commit = run("rev-parse", "--verify", "--end-of-options", f"{disclosure_base}^{{commit}}").stdout.strip()
        if not _SHA40.fullmatch(base_commit):
            raise Reject("timeout-ledger-git-unavailable", f"git did not resolve disclosure base {disclosure_base!r} to a commit id")

        def workflow_at_commit(path: str) -> str | None:
            listed = run("ls-tree", "-z", "--name-only", base_commit, "--", path)
            if not listed.stdout:
                return None
            shown = run("show", f"{base_commit}:{path}")
            return shown.stdout

        for key, row in ledger.items():
            workflow, separator, job_id = key.partition(":")
            if not separator:
                continue
            relative = f".github/workflows/{workflow}"
            base_text = workflow_at_commit(relative)
            try:
                current_text = (workflow_root / relative).read_text(encoding="utf-8")
            except FileNotFoundError:
                current_text = None
            except OSError as exc:
                raise Reject("timeout-ledger-git-unavailable", f"{key}: cannot read current workflow: {exc.strerror}") from exc
            if _workflow_job_block(base_text, job_id) != _workflow_job_block(current_text, job_id):
                disclosure = row.get("disclosure") if isinstance(row, dict) else None
                if not isinstance(disclosure, str) or "changed this job's body after the cited run" not in disclosure:
                    raise Reject("timeout-ledger-body-undisclosed", f"{key}: changed this job's body after the cited run; add the required disclosure")


def judge_timeout_ledger(ledger, yaml_timeouts: dict[str, int], gating: set[str], version: tuple[int, int, int],
                         release_head: bool) -> None:
    """Judge parsed ledger data against {workflow:job -> YAML timeout}; gating names the jobs behind required-native."""
    if not isinstance(ledger, dict) or not ledger:
        raise Reject("timeout-ledger-schema", f"{LEDGER_PATH} must be a non-empty object of workflow:job rows")
    for key in yaml_timeouts:
        if key not in ledger:
            raise Reject("timeout-ledger-missing-row", f"{key} has timeout-minutes but no row in {LEDGER_PATH}")
    for key in ledger:
        if key not in yaml_timeouts:
            raise Reject("timeout-ledger-stale", f"{LEDGER_PATH} row {key} names a job with no timeout-minutes")
    longest = Fraction(0)
    for key, row in ledger.items():
        if not isinstance(row, dict):
            raise Reject("timeout-ledger-schema", f"{key}: a row must be an object")
        if "release_bound" in row:
            if key not in LEDGER_RELEASE_BOUND_KEYS:
                raise Reject("timeout-ledger-release-bound", f"{key}: release_bound is legal only under {', '.join(LEDGER_RELEASE_BOUND_KEYS)}")
            if version > LEDGER_BOUND_LAST_VERSION:
                raise Reject("timeout-ledger-release-bound",
                             f"{key}: release_bound expired when the project VERSION passed {'.'.join(map(str, LEDGER_BOUND_LAST_VERSION))}; re-cite it from the release run")
            if set(row) != LEDGER_BOUND_FIELDS or row["release_bound"] is not True or row["provisional"] is not False \
                    or not isinstance(row["sizing_basis"], str) or not row["sizing_basis"].strip() or not _is_int(row["timeout_minutes"]):
                raise Reject("timeout-ledger-schema", f"{key}: a release_bound row holds exactly timeout_minutes, release_bound true, "
                             "provisional false and a non-empty sizing_basis, and none of cited_run_id, cited_sha, p50_minutes or samples")
            if row["timeout_minutes"] != yaml_timeouts[key]:
                raise Reject("timeout-ledger-stale", f"{key}: ledger timeout {row['timeout_minutes']} differs from the workflow's {yaml_timeouts[key]}")
            continue
        if not LEDGER_NORMAL_FIELDS.issubset(row) or set(row) - (LEDGER_NORMAL_FIELDS | LEDGER_NORMAL_OPTIONAL):
            raise Reject("timeout-ledger-schema", f"{key}: a row holds required {sorted(LEDGER_NORMAL_FIELDS)} and only optional {sorted(LEDGER_NORMAL_OPTIONAL)}")
        if ("tree_equal_sha" in row) != ("cited_tree" in row):
            raise Reject("timeout-ledger-schema", f"{key}: tree_equal_sha and cited_tree must appear together")
        if not _is_int(row["timeout_minutes"]) or not _is_int(row["cited_run_id"]) or row["cited_run_id"] <= 0 \
                or not _is_int(row["samples"]) or row["samples"] < 1 or not isinstance(row["provisional"], bool) \
                or not isinstance(row["cited_sha"], str) or not _SHA40.match(row["cited_sha"]) \
                or not isinstance(row["p50_minutes"], str) or not _P50.match(row["p50_minutes"]) \
                or ("tree_equal_sha" in row and (not isinstance(row["tree_equal_sha"], str) or not _SHA40.fullmatch(row["tree_equal_sha"]))) \
                or ("cited_tree" in row and (not isinstance(row["cited_tree"], str) or not _SHA40.fullmatch(row["cited_tree"]))) \
                or ("cited_job_name" in row and (not isinstance(row["cited_job_name"], str) or not _LEDGER_JOB_NAME.fullmatch(row["cited_job_name"]))) \
                or ("disclosure" in row and (not isinstance(row["disclosure"], str) or not _LEDGER_DISCLOSURE.fullmatch(row["disclosure"]))):
            raise Reject("timeout-ledger-schema", f"{key}: malformed field (timeout and samples integers, cited_sha 40 hex, p50 a decimal string)")
        if row["timeout_minutes"] != yaml_timeouts[key]:
            raise Reject("timeout-ledger-stale", f"{key}: ledger timeout {row['timeout_minutes']} differs from the workflow's {yaml_timeouts[key]}")
        p50 = Fraction(row["p50_minutes"])
        if row["timeout_minutes"] < math.ceil(2 * p50):
            raise Reject("timeout-ledger-ratio", f"{key}: timeout {row['timeout_minutes']} is below ceil(2 x p50 {row['p50_minutes']}) = {math.ceil(2 * p50)}")
        if release_head and row["provisional"]:
            raise Reject("timeout-ledger-provisional", f"{key}: a provisional row cannot stand at the release head; re-cite it from a main run")
        if key in gating and p50 > longest:
            longest = p50
    if longest > LEDGER_WHOLE_RUN_MINUTES:
        raise Reject("timeout-ledger-whole-run", f"the longest p50 behind required-native is {float(longest):g} min, over {LEDGER_WHOLE_RUN_MINUTES}")


def check_timeout_ledger(root: Path, release_head: bool = False, git_root: Path | None = None,
                         main_ref: str = "HEAD", disclosure_base: str | None = None) -> None:
    try:
        text = (root / LEDGER_PATH).read_text(encoding="utf-8")
        ledger = json.loads(text, object_pairs_hook=_ledger_pairs)
    except OSError as exc:
        raise Reject("timeout-ledger-schema", f"cannot read {LEDGER_PATH}: {exc.strerror}") from exc
    except ValueError as exc:
        raise Reject("timeout-ledger-schema", f"{LEDGER_PATH} is not valid JSON: {exc}") from exc
    yaml_timeouts: dict[str, int] = {}
    trees = {}
    for path in sorted((root / ".github/workflows").glob("*.yml")):
        tree = read_workflow(path)
        trees[path.name] = tree
        for job_id, job in tree["jobs"].items():
            if "timeout-minutes" in job:
                raw = str(job["timeout-minutes"])
                if not raw.isdigit():
                    raise Reject("timeout-ledger-schema", f"{path.name}:{job_id} timeout-minutes must be an integer literal")
                yaml_timeouts[f"{path.name}:{job_id}"] = int(raw)
    for key, expected in PHASE28_PREFLIGHT_TIMEOUTS.items():
        if key not in yaml_timeouts or yaml_timeouts[key] != expected:
            raise Reject("timeout-ledger-diagnostic", f"{key} must keep its policy-registered diagnostic timeout of {expected} minutes")
        if key in ledger:
            raise Reject("timeout-ledger-diagnostic", f"{key} is diagnostic-only and must not have a ledger row")
    ledger_timeouts = {key: minutes for key, minutes in yaml_timeouts.items() if key not in PHASE28_PREFLIGHT_TIMEOUTS}
    gating = {f"ci.yml:{need}" for need in _needs(trees["ci.yml"]["jobs"]["required-native"])} if "ci.yml" in trees else set()
    judge_timeout_ledger(ledger, ledger_timeouts, gating, _project_version(root), release_head)
    check_ledger_git_objects(ledger, git_root or root, main_ref, release_head,
                             disclosure_base=disclosure_base, workflow_root=root)



def verify_cited(root: Path) -> int:
    """Online, advisory (D-20): confirm each ledger citation through gh. Never runs in CTest."""
    def gh(*args: str):
        result = subprocess.run(["gh", "api", *args], capture_output=True, text=True, check=False, timeout=120)
        if result.returncode != 0:
            raise Reject("timeout-ledger-cited", f"gh api {' '.join(args)} failed: {result.stderr.strip()[:200]}")
        return json.loads(result.stdout)

    ledger = json.loads((root / LEDGER_PATH).read_text(encoding="utf-8"), object_pairs_hook=_ledger_pairs)
    display: dict[str, str] = {}
    for path in sorted((root / ".github/workflows").glob("*.yml")):
        for job_id, job in read_workflow(path)["jobs"].items():
            name = str(job.get("name", job_id))
            display[f"{path.name}:{job_id}"] = f"release-candidate / {name}" if path.name == "release.yml" else name
    failures = 0
    for key, row in ledger.items():
        if "release_bound" in row:
            print(f"skip {key}: release_bound ({row['sizing_basis'][:60]})")
            continue
        try:
            run = gh("repos/{owner}/{repo}/actions/runs/%d" % row["cited_run_id"])
            jobs = gh("repos/{owner}/{repo}/actions/runs/%d/jobs?per_page=100" % row["cited_run_id"], "--paginate")
            cited_job_name = row.get("cited_job_name")
            expected_job = (f"release-candidate / {cited_job_name}" if key.startswith("release.yml:") else cited_job_name) \
                if cited_job_name is not None else display[key]
            found = [j for page in ([jobs] if isinstance(jobs, dict) else jobs) for j in page.get("jobs", []) if j["name"] == expected_job]
            problems = []
            if run["head_sha"] != row["cited_sha"]:
                problems.append(f"run head {run['head_sha'][:8]} is not the cited sha")
            if not found or found[0]["conclusion"] != "success":
                problems.append("job missing or not successful")
            else:
                started = found[0]["started_at"], found[0]["completed_at"]
                from datetime import datetime
                seconds = (datetime.strptime(started[1], "%Y-%m-%dT%H:%M:%SZ") - datetime.strptime(started[0], "%Y-%m-%dT%H:%M:%SZ")).total_seconds()
                if Fraction(math.ceil(Fraction(seconds) / 60 * 100), 100) != Fraction(row["p50_minutes"]):
                    problems.append(f"cited job lasted {seconds / 60:.2f} min, not p50 {row['p50_minutes']}")
            if "tree_equal_sha" in row:
                commit = gh("repos/{owner}/{repo}/git/commits/%s" % run["head_sha"])
                api_tree = commit.get("tree", {}).get("sha")
                if api_tree != row["cited_tree"]:
                    problems.append(f"run head tree {api_tree!r} does not match cited_tree {row['cited_tree']}")
                provisional = False
            elif run["event"] == "pull_request":
                pulls = gh("repos/{owner}/{repo}/commits/%s/pulls" % row["cited_sha"])
                provisional = not any(item.get("merged_at") for item in pulls)
            else:
                ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", row["cited_sha"], "origin/main"], cwd=root, check=False).returncode == 0
                provisional = not ancestor
            if provisional != row["provisional"]:
                problems.append(f"provisional should be {str(provisional).lower()} for a {run['event']} run")
        except Reject as exc:
            problems = [str(exc)]
        for problem in problems:
            print(f"FAIL {key}: {problem}")
        failures += bool(problems)
        if not problems:
            print(f"ok {key}")
    print(f"verify-cited rows={len(ledger)} failures={failures}")
    return 1 if failures else 0


REHEARSAL_FLAG = re.compile(r"(?<![\w-])--rehearsal(?![\w-])")


def check_rehearsal_flag_scope(root: Path) -> None:
    """--rehearsal turns the fuzz receipt check into a source-bound one, because no hosted ci.yml run on main exists
    for a rehearsed branch commit. It is allowed in exactly one place, the rehearsal aggregate's verify call; the release
    and every other workflow keep the strict hosted binding."""
    for path in sorted((root / ".github/workflows").glob("*.yml")):
        if path.name != "release-rehearsal.yml":
            if REHEARSAL_FLAG.search(path.read_text(encoding="utf-8")):
                raise Reject("rehearsal-flag-scope", f"{path.name} must not pass --rehearsal; only the rehearsal aggregate may")
    # The release steps now live in the lifecycle script, so the same rule covers it.
    lifecycle = root / LIFECYCLE_SCRIPT
    if lifecycle.is_file() and REHEARSAL_FLAG.search(lifecycle.read_text(encoding="utf-8")):
        raise Reject("rehearsal-flag-scope", f"{LIFECYCLE_SCRIPT} must not pass --rehearsal; only the rehearsal aggregate may")
    tree = read_workflow(root / ".github/workflows/release-rehearsal.yml")
    for job_id, job in tree["jobs"].items():
        for step in job.get("steps", []):
            if job_id != "aggregate" and REHEARSAL_FLAG.search(step.get("run", "")):
                raise Reject("rehearsal-flag-scope", f"release-rehearsal.{job_id} must not pass --rehearsal; only the aggregate may")


# --------------------------------------------------------------------------- version-PR content window (RM-028, D-19)
# release-please regenerates the version PR (body, changelog, version files) and the ledger is rendered from managed
# inputs, so a reviewed window is judged AFTER regeneration by the trusted checker, with the version-PR head read as
# Git objects and never executed. The gate is fatal, runs even when the release job fails, keeps the push trigger
# unfiltered and the release-note paths in release-please's own change set. It does not open or merge a version PR.
WINDOW_WORKFLOW = "release-please.yml"
WINDOW_JOB = "version-window"
WINDOW_IF = "${{ !cancelled() && inputs.retry != true }}"
WINDOW_CHECKER = "tests/scripts/verify-version-window.py"
WINDOW_RECORD = "tests/data/version-window.json"
WINDOW_CONFIG = "release-please-config.json"
VERSION_PR_BRANCH = "release-please--branches--main--components--GabbaBoy"
WINDOW_DISCOVERY_STEP = "Find the open version PR and its regenerated body"
WINDOW_PR_LIST_LIMIT = 100
WINDOW_DISCOVERY_BRANCH = f"branch={VERSION_PR_BRANCH}"
WINDOW_DISCOVERY_CALL = ('candidates=$(gh pr list --repo "$GH_REPO" --head "$branch" --base main --state open '
                         '--limit 100 --json number,headRefName,baseRefName,isCrossRepository)')
WINDOW_DISCOVERY_SELECT = '''pr=$(jq -r --arg head "$branch" --argjson page_limit 100 '
  def valid_pr:
    if type != "object" then false
    elif (.number | type) != "number" then false
    elif .number <= 0 or (.number | floor) != .number then false
    elif (.headRefName | type) != "string" then false
    elif (.baseRefName | type) != "string" then false
    elif (.isCrossRepository | type) != "boolean" then false
    else true
    end;
  if type != "array" then error("expected PR array")
  elif length >= $page_limit then error("PR list reached its limit")
  elif any(.[]; valid_pr | not) then error("malformed PR entry")
  else
    [.[] | select(.headRefName == $head and .baseRefName == "main" and .isCrossRepository == false)]
    | if length > 1 then error("multiple canonical component PRs")
      elif length == 1 then .[0].number
      else empty
      end
  end
' <<< "$candidates")'''
WINDOW_DISCOVERY_PRESENT_FALSE = 'echo "present=false" >> "$GITHUB_OUTPUT"'
WINDOW_DISCOVERY_PRESENT_TRUE = 'echo "present=true" >> "$GITHUB_OUTPUT"'
WINDOW_DISCOVERY_EMPTY_LOG = 'echo "No open version PR, so no window is frozen."'
WINDOW_DISCOVERY_HEAD = 'head=$(gh api "repos/$GH_REPO/pulls/$pr" --jq .head.sha)'
WINDOW_DISCOVERY_BODY = 'gh api "repos/$GH_REPO/pulls/$pr" --jq \'.body // ""\' > "$RUNNER_TEMP/version-pr-body.md"'
WINDOW_DISCOVERY_RUN = "\n".join((
    "set -euo pipefail",
    WINDOW_DISCOVERY_BRANCH,
    WINDOW_DISCOVERY_CALL,
    WINDOW_DISCOVERY_SELECT,
    'if [[ -z "$pr" ]]; then',
    f"  {WINDOW_DISCOVERY_PRESENT_FALSE}",
    f"  {WINDOW_DISCOVERY_EMPTY_LOG}",
    "  exit 0",
    "fi",
    WINDOW_DISCOVERY_HEAD,
    WINDOW_DISCOVERY_BODY,
    WINDOW_DISCOVERY_PRESENT_TRUE,
    'echo "head=$head" >> "$GITHUB_OUTPUT"',
))
WINDOW_DISCOVERED_IF = "${{ steps.discover.outputs.present == 'true' }}"
WINDOW_JUDGE_STEP = "Judge the regenerated version PR against its frozen window"
WINDOW_JUDGE_SKIP = 'if [[ "$PRESENT" != true ]]; then'
WINDOW_JUDGE_ABSENT_BLOCK = (WINDOW_JUDGE_SKIP + '\n'
                             + '  echo "No open version PR; normal development keeps the existing release policy."\n'
                             + '  exit 0\nfi')
WINDOW_CALL = ('python3 -I trusted/tests/scripts/verify-version-window.py --repo version-pr --rev "$PR_HEAD" '
               '--base "$MAIN_SHA" --check tests/data/version-window.json --body "$RUNNER_TEMP/version-pr-body.md"')
WINDOW_JUDGE_RUN = "\n".join((
    "set -euo pipefail",
    WINDOW_JUDGE_ABSENT_BLOCK,
    WINDOW_CALL,
))
WINDOW_PERMISSIONS = {"contents": "read", "pull-requests": "read"}
WINDOW_STEP_TIMEOUT_MAX = 10
VERSION_PR_WORKFLOW = "version-pr-gate.yml"
VERSION_PR_JOB = "pre-tag-gate"
VERSION_PR_IF = ("${{ github.event.pull_request.head.ref == '" + VERSION_PR_BRANCH + "' "
                 "&& github.event.pull_request.head.repo.full_name == github.repository }}")
VERSION_PR_WINDOW_CALL = ('python3 -I trusted/tests/scripts/verify-version-window.py --repo version-pr --rev "$PR_HEAD" '
                          '--base "$BASE_SHA" --check tests/data/version-window.json --body "$RUNNER_TEMP/version-pr-body.md"')
VERSION_PR_BODY_WRITE = "printf '%s' \"$PR_BODY\" > \"$RUNNER_TEMP/version-pr-body.md\""
VERSION_PR_RUNS_API = ('gh api "repos/$GH_REPO/actions/workflows/release-rehearsal.yml/runs?'
                       'branch=rehearsal/$RELEASE_TAG&per_page=100"')
VERSION_PR_BIND_CALL = ('python3 -I .github/scripts/verify-release-source-proof.py --bind-rehearsal-run '
                        '"$RUNNER_TEMP/rehearsal-runs.json" --tag "$RELEASE_TAG" --source-sha "$PR_HEAD" '
                        '--repo "$GH_REPO" --selected-run "$RUNNER_TEMP/rehearsal-run.json" --pr-head "$PR_HEAD"')
VERSION_WINDOW_SOURCE_COPY = ('git show "${GITHUB_SHA}:tests/scripts/verify-version-window.py" > '
                              '"$RUNNER_TEMP/verify-version-window.py"')
VERSION_WINDOW_SOURCE_CALL = ('python3 -I "$RUNNER_TEMP/verify-version-window.py" --check-tracked '
                              '--rev "$SOURCE_SHA" --require-active --repo .')
VERSION_PR_STEP_NAMES = {
    "trusted": "Check out the trusted PR base",
    "head": "Check out the version PR head as data",
    "body": "Write the event's reviewed PR body",
    "window": "Judge the version window on the exact PR base",
    "state": "Select rehearsal only for an active window",
    "fetch": "Fetch rehearsal runs for the active version window",
    "bind": "Bind the rehearsal to the reviewed version PR head",
}
# release-please already ignores its own workflow and script paths when attributing commits; anything wider would hide
# a source, release-note or generator-input change from the version PR the window freezes.
WINDOW_EXCLUDED_PATHS_ALLOWED = (".github/workflows", ".github/scripts")


def _check_window_config(root: Path) -> None:
    try:
        config = json.loads((root / WINDOW_CONFIG).read_text(encoding="utf-8"), object_pairs_hook=_ledger_pairs)
    except OSError as exc:
        raise Reject("window-config", f"cannot read {WINDOW_CONFIG}: {exc.strerror}") from exc
    except (ValueError, Reject) as exc:
        raise Reject("window-config", f"{WINDOW_CONFIG} is not strict JSON: {exc}") from exc
    package = config.get("packages", {}).get(".") if isinstance(config, dict) else None
    if not isinstance(package, dict):
        raise Reject("window-config", f"{WINDOW_CONFIG} must configure the root package")
    for scope, holder in (("top level", config), ("root package", package)):
        excluded = holder.get("exclude-paths", [])
        if not isinstance(excluded, list) or any(path not in WINDOW_EXCLUDED_PATHS_ALLOWED for path in excluded):
            raise Reject("window-path-excluded",
                         f"{WINDOW_CONFIG} {scope} exclude-paths may only be {list(WINDOW_EXCLUDED_PATHS_ALLOWED)}, not {excluded!r}: "
                         "excluding source, release-note or generator-input paths hides changes from the version PR")
        if holder.get("skip-changelog") not in (None, False) or holder.get("skip-github-release") not in (None, False):
            raise Reject("window-config", f"{WINDOW_CONFIG} {scope} may not skip the changelog or the GitHub release")
    if package.get("changelog-path") != "CHANGELOG.md" or "CMakeLists.txt" not in package.get("extra-files", []):
        raise Reject("window-config", f"{WINDOW_CONFIG} must keep CHANGELOG.md and the CMakeLists.txt version file under release-please")


def check_version_window(root: Path) -> None:
    name = WINDOW_WORKFLOW
    tree = read_workflow(root / ".github/workflows" / WINDOW_WORKFLOW)
    for path in (WINDOW_CHECKER, WINDOW_RECORD):
        if not (root / path).is_file():
            raise Reject("window-gate-missing", f"{path} is required by the {WINDOW_JOB} gate and is not in the tree")
    push = tree.get("on", {}).get("push") if isinstance(tree.get("on"), dict) else None
    if not isinstance(push, dict) or push.get("branches") != ["main"] or {"paths", "paths-ignore"} & set(push):
        raise Reject("window-trigger-filtered", f"{name} must start on every push to main; a paths filter would let a relevant change skip regeneration")
    job = tree["jobs"].get(WINDOW_JOB)
    if job is None:
        raise Reject("window-gate-missing", f"{name} has no {WINDOW_JOB} job, so a regenerated version PR is never judged against its window")
    if _needs(job) != {"release"}:
        raise Reject("window-gate-order", f"{_where(name, WINDOW_JOB)} must depend on exactly the release job so it judges the PR after regeneration")
    if str(job.get("if", "")).strip() != WINDOW_IF:
        raise Reject("window-gate-skipped", f"{_where(name, WINDOW_JOB)} must run with {WINDOW_IF}, so a failed release job cannot skip it")
    if _permissions(job, tree.get("permissions", {})) != WINDOW_PERMISSIONS:
        raise Reject("window-gate-permissions", f"{_where(name, WINDOW_JOB)} needs exactly {WINDOW_PERMISSIONS}")
    discover_steps = [step for step in job.get("steps", []) if step.get("id") == "discover"]
    if (len(discover_steps) != 1 or discover_steps[0].get("name") != WINDOW_DISCOVERY_STEP
            or discover_steps[0].get("env") != {"GH_TOKEN": "${{ github.token }}"}):
        raise Reject("window-discovery", f"{_where(name, WINDOW_JOB)} must keep one named, token-scoped version-PR discovery step")
    discover_text = discover_steps[0].get("run", "")
    if discover_text != WINDOW_DISCOVERY_RUN:
        raise Reject("window-discovery", f"{_where(name, WINDOW_JOB)} must discover the configured component branch and expose absent/present outputs")
    _check_window_discovery_contract(discover_text)
    require_call(name, WINDOW_JOB, {"steps": [discover_steps[0]]}, WINDOW_DISCOVERY_CALL)
    _check_checkout_credentials(name, tree, (WINDOW_JOB,))
    checkouts = _checkouts(job)
    by_path = {step.get("with", {}).get("path"): step.get("with", {}) for step in checkouts}
    if len(checkouts) != 2 or set(by_path) != {"trusted", "version-pr"}:
        raise Reject("window-gate-trust", f"{_where(name, WINDOW_JOB)} needs exactly a trusted checkout and a version-pr data checkout")
    if by_path["trusted"].get("ref") != TRUSTED_SHA_REF:
        raise Reject("window-gate-trust", f"{_where(name, WINDOW_JOB)} must take the checker from the trusted main commit {TRUSTED_SHA_REF}")
    if str(by_path["version-pr"].get("fetch-depth", "")) != "0":
        raise Reject("window-gate-history", f"{_where(name, WINDOW_JOB)} needs the full history of the version PR to prove ancestry")
    version_checkout = next(step for step in checkouts if step.get("with", {}).get("path") == "version-pr")
    judge_steps = [step for step in job.get("steps", []) if step.get("name") == WINDOW_JUDGE_STEP]
    if (version_checkout.get("if") != WINDOW_DISCOVERED_IF or len(judge_steps) != 1
            or judge_steps[0].get("env") != {
                "PRESENT": "${{ steps.discover.outputs.present }}",
                "PR_HEAD": "${{ steps.discover.outputs.head }}",
                "MAIN_SHA": "${{ github.sha }}",
            }):
        raise Reject("window-discovery", f"{_where(name, WINDOW_JOB)} must route the discovered PR head to the trusted judge only when present")
    judge_text = judge_steps[0].get("run", "")
    absent_at = judge_text.find(WINDOW_JUDGE_ABSENT_BLOCK)
    if absent_at < 0 or judge_text.count(WINDOW_JUDGE_ABSENT_BLOCK) != 1:
        raise Reject("window-discovery", f"{_where(name, WINDOW_JOB)} must skip only when absent and propagate the trusted judge result")
    for step in job.get("steps", []):
        minutes = str(step.get("timeout-minutes", ""))
        if not minutes.isdigit() or not 1 <= int(minutes) <= WINDOW_STEP_TIMEOUT_MAX:
            raise Reject("window-gate-timeout", f"{_where(name, WINDOW_JOB)} step {step.get('name', '?')!r} needs a timeout-minutes of at most {WINDOW_STEP_TIMEOUT_MAX}")
    _check_actions(name, tree)
    _check_disabled(name, tree)
    _check_ignored_failures(name, tree)
    _check_run_expressions(name, tree)
    _check_bounded_downloads(name, tree)
    require_call(name, WINDOW_JOB, job, WINDOW_CALL, conditional=True)
    require_call(name, WINDOW_JOB, {"steps": [judge_steps[0]]}, WINDOW_CALL, conditional=True)
    expected_judge_run = WINDOW_JUDGE_RUN + (
        '\npython3 -I trusted/tests/scripts/verify-version-window.py --check-tracked '
        '--rev "$PR_HEAD" --expect-version 0.7.1 --repo version-pr'
        '\npython3 -I trusted/tests/scripts/verify-v02-adoption.py --release-notes '
        '"$RUNNER_TEMP/version-pr-body.md" --repo version-pr --rev "$PR_HEAD"'
    )
    if judge_text != expected_judge_run:
        raise Reject("window-discovery", f"{_where(name, WINDOW_JOB)} judge body must match the trusted absent/present routing contract")
    _check_window_config(root)


def _check_window_discovery_contract(discover_text: str) -> None:
    if discover_text != WINDOW_DISCOVERY_RUN:
        raise Reject("window-discovery", "version-window discovery must use the canonical same-repository, main-base, unique component-PR lookup")


def _window_discovery_shell_controls() -> tuple[int, int]:
    """Run only trusted canonical bodies with local shims; never execute run text from the judged subject tree."""
    if os.name == "nt":
        print("SKIP: controlled version-window shell routing is POSIX-only; the production gate runs on Ubuntu")
        return 0, 0

    legacy_branch = "release-please--branches--main"
    jq_binary = shutil.which("jq")
    if jq_binary is None:
        raise SystemExit("self-test requires the jq executable used by the Ubuntu version-window job")
    with tempfile.TemporaryDirectory(prefix="gbb-window-discovery.") as directory:
        work = Path(directory)
        shims = work / "bin"
        runner_temp = work / "runner"
        shims.mkdir()
        runner_temp.mkdir()
        gh = shims / "gh"
        gh.write_text("""#!/bin/sh
set -eu
printf '%s\\n' "$*" >> "${WINDOW_CONTROL_GH_LOG:?}"
if [ "${1:-}" = pr ] && [ "${2:-}" = list ]; then
  shift 2
  requested_branch=
  requested_base=
  while [ "$#" -gt 0 ]; do
    case "$1" in
      --head) shift; [ "$#" -gt 0 ] || exit 91; requested_branch=$1 ;;
      --base) shift; [ "$#" -gt 0 ] || exit 91; requested_base=$1 ;;
    esac
    shift
  done
  if [ "$requested_branch" != "$WINDOW_CONTROL_BRANCH" ] || [ "$requested_base" != main ]; then
    printf '[]\\n'
  else
    cat "${WINDOW_CONTROL_RESPONSE_FILE:?}"
  fi
  exit 0
fi
if [ "${1:-}" = api ]; then
  printf '%s\\n' "$*" >> "${WINDOW_CONTROL_API_LOG:?}"
  [ "${2:-}" = "repos/$GH_REPO/pulls/131" ] || exit 92
  case "${4:-}" in
    .head.sha) printf '%s\\n' "$WINDOW_CONTROL_PR_HEAD" ;;
    '.body // ""') printf '%s\\n' 'controlled release notes' ;;
    *) exit 93 ;;
  esac
  exit 0
fi
exit 94
""", encoding="utf-8")
        checker = shims / "python3"
        checker.write_text("""#!/bin/sh
set -eu
[ "${1:-}" = -I ] || exit 94
[ "${2:-}" = trusted/tests/scripts/verify-version-window.py ] || exit 95
printf '%s:%s\\n' "${WINDOW_CONTROL_RECORD:?}" "${6:-}" >> "${WINDOW_CONTROL_CHECKER_LOG:?}"
case "$WINDOW_CONTROL_RECORD" in
  inactive) printf '%s\\n' 'version-window inactive pass controlled' ;;
  active-valid) printf '%s\\n' 'version-window active pass controlled' ;;
  active-stale) printf '%s\\n' 'REJECT window-stale controlled' >&2; exit 47 ;;
  *) exit 96 ;;
esac
""", encoding="utf-8")
        gh.chmod(0o755)
        checker.chmod(0o755)

        def control_env(label: str, record_state: str, response: str) -> dict[str, str]:
            return {
                "PATH": os.pathsep.join((str(shims), str(Path(jq_binary).parent), os.defpath)),
                "GH_REPO": "control/repo",
                "GH_TOKEN": "controlled-token",
                "GITHUB_OUTPUT": str(work / f"{label}.output"),
                "RUNNER_TEMP": str(runner_temp),
                "WINDOW_CONTROL_BRANCH": VERSION_PR_BRANCH,
                "WINDOW_CONTROL_RESPONSE_FILE": str(work / f"{label}.response.json"),
                "WINDOW_CONTROL_PR_HEAD": "control-pr-head",
                "WINDOW_CONTROL_RECORD": record_state,
                "WINDOW_CONTROL_GH_LOG": str(work / f"{label}.gh.log"),
                "WINDOW_CONTROL_API_LOG": str(work / f"{label}.api.log"),
                "WINDOW_CONTROL_CHECKER_LOG": str(work / f"{label}.checker.log"),
                "MAIN_SHA": "control-main-head",
            }

        def discover(label: str, record_state: str, response: str, *, body: str = WINDOW_DISCOVERY_RUN,
                     expected_status: int = 0):
            env = control_env(label, record_state, response)
            Path(env["WINDOW_CONTROL_RESPONSE_FILE"]).write_text(response, encoding="utf-8")
            Path(env["GITHUB_OUTPUT"]).write_text("", encoding="utf-8")
            result = subprocess.run(["/bin/bash", "-e", "-o", "pipefail", "-c", body],
                                    capture_output=True, text=True, check=False, cwd=work, env=env, timeout=10)
            if (result.returncode == 0 if expected_status == -1 else result.returncode != expected_status):
                raise SystemExit(f"self-test trusted discovery body {label!r} returned {result.returncode}, "
                                 f"expected {expected_status}: {result.stderr.strip()!r}")
            outputs = {}
            for line in Path(env["GITHUB_OUTPUT"]).read_text(encoding="utf-8").splitlines():
                key, separator, value = line.partition("=")
                if not separator or key in outputs:
                    raise SystemExit(f"self-test trusted discovery body {label!r} wrote malformed outputs")
                outputs[key] = value
            gh_calls = Path(env["WINDOW_CONTROL_GH_LOG"]).read_text(encoding="utf-8").splitlines()
            expected_list_call = (f"pr list --repo control/repo --head {VERSION_PR_BRANCH} --base main --state open "
                                  "--limit 100 --json number,headRefName,baseRefName,isCrossRepository")
            if body == WINDOW_DISCOVERY_RUN and gh_calls[:1] != [expected_list_call]:
                raise SystemExit(f"self-test canonical discovery argv changed: {gh_calls!r}")
            return env, outputs

        def judge(label: str, env: dict[str, str], outputs: dict[str, str]):
            env = {**env, "PRESENT": outputs.get("present", ""), "PR_HEAD": outputs.get("head", "")}
            result = subprocess.run(["/bin/bash", "-e", "-o", "pipefail", "-c", WINDOW_JUDGE_RUN],
                                    capture_output=True, text=True, check=False, cwd=work, env=env, timeout=10)
            calls_path = Path(env["WINDOW_CONTROL_CHECKER_LOG"])
            calls = calls_path.read_text(encoding="utf-8").splitlines() if calls_path.exists() else []
            return result, calls

        def row(number: int, *, branch: str = VERSION_PR_BRANCH, base: str = "main",
                cross_repository: bool = False) -> dict[str, object]:
            return {"number": number, "headRefName": branch, "baseRefName": base,
                    "isCrossRepository": cross_repository}

        canonical = [row(131)]
        decoys_and_canonical = [row(132, cross_repository=True), row(133, base="develop"), row(131)]
        positive = 0
        negative = 0
        for label, state, response_rows, expected_present, expected_status, expected_verdict, expected_calls in (
            ("absent", "active-stale", [], "false", 0, "", []),
            ("inactive", "inactive", canonical, "true", 0, "version-window inactive pass controlled", ["inactive:control-pr-head"]),
            ("active-valid", "active-valid", canonical, "true", 0, "version-window active pass controlled", ["active-valid:control-pr-head"]),
            ("active-valid-after-decoys", "active-valid", decoys_and_canonical, "true", 0,
             "version-window active pass controlled", ["active-valid:control-pr-head"]),
            ("active-stale", "active-stale", canonical, "true", 47, "REJECT window-stale controlled",
             ["active-stale:control-pr-head"]),
        ):
            env, outputs = discover(label, state, json.dumps(response_rows))
            if outputs.get("present") != expected_present or (expected_present == "true" and outputs.get("head") != "control-pr-head"):
                raise SystemExit(f"self-test discovery output {label!r} differs: {outputs!r}")
            result, calls = judge(label, env, outputs)
            observed_verdict = result.stdout.strip() if expected_status == 0 and calls else result.stderr.strip()
            if result.returncode != expected_status or calls != expected_calls or observed_verdict != expected_verdict:
                raise SystemExit(f"self-test shell route {label!r} failed: exit={result.returncode}, calls={calls!r}, "
                                 f"stdout={result.stdout.strip()!r}, stderr={result.stderr.strip()!r}")
            api_path = Path(env["WINDOW_CONTROL_API_LOG"])
            api_calls = api_path.read_text(encoding="utf-8").splitlines() if api_path.exists() else []
            expected_api_calls = ([] if label == "absent" else [
                "api repos/control/repo/pulls/131 --jq .head.sha",
                'api repos/control/repo/pulls/131 --jq .body // ""',
            ])
            if api_calls != expected_api_calls:
                raise SystemExit(f"self-test route {label!r} fetched the wrong PR identity: {api_calls!r}")
            if label == "active-stale":
                negative += 1
            else:
                positive += 1
            _mark_policy_control("helper", "window-discovery", label)

        legacy_body = WINDOW_DISCOVERY_RUN.replace(WINDOW_DISCOVERY_BRANCH,
                                                   f"branch={legacy_branch}")
        env, legacy_outputs = discover("legacy-query", "active-stale", json.dumps(canonical), body=legacy_body)
        legacy_result, legacy_calls = judge("legacy-query", env, legacy_outputs)
        if (legacy_outputs.get("present") != "false" or legacy_result.returncode != 0
                or legacy_calls or legacy_result.stderr):
            raise SystemExit("self-test legacy shell query did not reproduce its successful skipped-checker route")
        try:
            _check_window_discovery_contract(legacy_body)
        except Reject as exc:
            if exc.code != "window-discovery":
                raise SystemExit(f"self-test legacy discovery mutant refused with the wrong code: {exc.code}") from exc
            negative += 1
        else:
            raise SystemExit("self-test legacy shell query was not rejected by the static discovery contract")
        _mark_policy_control("helper", "window-discovery", "legacy-query")

        invalid_cases = (
            ("ambiguous", json.dumps([row(131), row(134)])),
            ("malformed-json", "{"),
            ("malformed-row", json.dumps([{"number": "131", "headRefName": VERSION_PR_BRANCH,
                                            "baseRefName": "main", "isCrossRepository": False}])),
            ("full-page", json.dumps([row(131, base="develop"), *[row(number + 200, base="develop")
                                                                      for number in range(WINDOW_PR_LIST_LIMIT - 1)]])),
        )
        for label, response in invalid_cases:
            env, outputs = discover(label, "active-valid", response, expected_status=-1)
            if outputs:
                raise SystemExit(f"self-test invalid discovery {label!r} exposed a successful output: {outputs!r}")
            api_path = Path(env["WINDOW_CONTROL_API_LOG"])
            checker_path = Path(env["WINDOW_CONTROL_CHECKER_LOG"])
            if api_path.exists() or checker_path.exists():
                raise SystemExit(f"self-test invalid discovery {label!r} reached the PR API or window checker")
            negative += 1
            _mark_policy_control("helper", "window-discovery", label)

    print("PASS: canonical Bash/jq routing covers absent, inactive, active-valid, fork/non-main decoys and stale-active; "
          "ambiguous, malformed and full-page discovery fail closed; legacy query skips the checker and fails its contract")
    return negative, positive


def check_version_pr_gate(root: Path) -> None:
    name = VERSION_PR_WORKFLOW
    tree = read_workflow(root / ".github/workflows" / VERSION_PR_WORKFLOW)
    triggers = tree.get("on")
    expected_types = ["opened", "synchronize", "reopened", "edited"]
    pull_request = triggers.get("pull_request") if isinstance(triggers, dict) else None
    if (set(triggers or {}) != {"pull_request"} or not isinstance(pull_request, dict)
            or pull_request.get("types") != expected_types or pull_request.get("branches") != ["main"]):
        raise Reject("version-pr-gate-trigger", f"{name} must run only on opened, synchronized, reopened or edited PRs to main")
    if tree.get("permissions") != {"contents": "read"}:
        raise Reject("version-pr-gate-permissions", f"{name} needs top-level contents: read only")
    jobs = tree.get("jobs", {})
    if set(jobs) != {VERSION_PR_JOB}:
        raise Reject("version-pr-gate-trust", f"{name} must contain exactly the pre-tag gate job")
    job = jobs[VERSION_PR_JOB]
    if _permissions(job, tree["permissions"]) != {"actions": "read", "contents": "read"}:
        raise Reject("version-pr-gate-permissions", f"{_where(name, VERSION_PR_JOB)} needs exactly actions: read and contents: read")
    if (job.get("name") != "version-pr-pre-tag-gate" or str(job.get("if", "")).strip() != VERSION_PR_IF
            or job.get("runs-on") != "ubuntu-22.04" or "needs" in job):
        raise Reject("version-pr-gate-trust", f"{_where(name, VERSION_PR_JOB)} must run only for the same-repository release-please version PR")
    if "timeout-minutes" in job:
        raise Reject("version-pr-gate-timeout", f"{_where(name, VERSION_PR_JOB)} must have per-step timeouts and no job-level timeout")
    steps = job.get("steps", [])
    expected_names = [VERSION_PR_STEP_NAMES[key] for key in ("trusted", "head", "body", "window", "state", "fetch", "bind")]
    if len(steps) != len(expected_names) or [step.get("name") for step in steps] != expected_names:
        raise Reject("version-pr-gate-trust", f"{_where(name, VERSION_PR_JOB)} must keep the trusted, data, window and R2 steps in order")
    for step in steps:
        minutes = str(step.get("timeout-minutes", ""))
        if not minutes.isdigit() or not 1 <= int(minutes) <= WINDOW_STEP_TIMEOUT_MAX:
            raise Reject("version-pr-gate-timeout", f"{_where(name, VERSION_PR_JOB)} step {step.get('name', '?')!r} needs a timeout from 1 to {WINDOW_STEP_TIMEOUT_MAX} minutes")
    _check_actions(name, tree)
    _check_disabled(name, tree)
    _check_ignored_failures(name, tree)
    _check_run_expressions(name, tree)
    _check_bounded_downloads(name, tree)
    _check_checkout_credentials(name, tree, (VERSION_PR_JOB,))
    _check_token_scope(name, VERSION_PR_JOB, job)
    _check_token_subject_execution(name, VERSION_PR_JOB, job)

    if job.get("env") != {
        "GH_REPO": "${{ github.repository }}",
        "PR_HEAD": "${{ github.event.pull_request.head.sha }}",
    }:
        raise Reject("version-pr-gate-trust", f"{_where(name, VERSION_PR_JOB)} must use the exact PR base and head identities")
    checkouts = _checkouts(job)
    by_path = {step.get("with", {}).get("path"): step.get("with", {}) for step in checkouts}
    if len(checkouts) != 2 or set(by_path) != {"trusted", "version-pr"}:
        raise Reject("version-pr-gate-trust", f"{_where(name, VERSION_PR_JOB)} needs one trusted base checkout and one version-pr data checkout")
    if (by_path["trusted"].get("ref") != "${{ github.event.pull_request.base.sha }}"
            or by_path["version-pr"].get("ref") != "${{ github.event.pull_request.head.sha }}"
            or any(str(by_path[path].get("fetch-depth", "")) != "0" for path in ("trusted", "version-pr"))):
        raise Reject("version-pr-gate-trust", f"{_where(name, VERSION_PR_JOB)} must trust the immutable PR base and read the full PR-head history as data")

    body = steps[2]
    if body.get("env", {}).get("PR_BODY") != "${{ github.event.pull_request.body }}":
        raise Reject("version-pr-gate-trust", "the PR body must pass through an environment variable before writing to a file")
    require_call(name, VERSION_PR_JOB, {"steps": [body]}, VERSION_PR_BODY_WRITE)

    window = steps[3]
    window_text = window.get("run", "")
    if "python3 -I version-pr/" in window_text:
        raise Reject("version-pr-gate-trust", "the version PR head is data and cannot provide the window checker")
    if "BASE_SHA=$(git -C trusted rev-parse HEAD)" not in window_text:
        raise Reject("version-pr-gate-trust", "the window base must be the immutable trusted PR-base checkout")
    require_call(name, VERSION_PR_JOB, {"steps": [window]}, VERSION_PR_WINDOW_CALL)
    require_call(name, VERSION_PR_JOB, {"steps": [window]},
                 'python3 -I trusted/tests/scripts/verify-version-window.py --check-tracked '
                 '--rev "$PR_HEAD" --expect-version 0.7.1 --repo version-pr')
    require_call(name, VERSION_PR_JOB, {"steps": [window]},
                 'python3 -I trusted/tests/scripts/verify-v02-adoption.py --release-notes '
                 '"$RUNNER_TEMP/version-pr-body.md" --repo version-pr --rev "$PR_HEAD"')
    state = steps[4]
    if state.get("id") != "window":
        raise Reject("version-pr-gate-trust", "the window state step must expose whether a valid active record exists")
    window_text = state.get("run", "")
    for pin in ('"version-window inactive pass "*', '"version-window active pass "*', 'active=false', 'active=true'):
        if pin not in window_text:
            raise Reject("version-pr-gate-trust", "the window step must pass an inactive record and gate rehearsal only for an active record")

    fetch = steps[5]
    active_if = "${{ steps.window.outputs.active == 'true' }}"
    if fetch.get("id") != "rehearsal" or fetch.get("if") != active_if \
            or fetch.get("env", {}).get("GH_TOKEN") != "${{ github.token }}":
        raise Reject("version-pr-gate-trust", "the rehearsal API read must run only after an active window using actions: read")
    fetch_text = fetch.get("run", "")
    for pin in ('version-pr/tests/data/version-window.json', 'RELEASE_TAG="v$version"',
                'printf \'tag=%s\\n\' "$RELEASE_TAG" >> "$GITHUB_OUTPUT"'):
        if pin not in fetch_text:
            raise Reject("version-pr-gate-trust", "the active version must select and name the rehearsal branch")
    fetch_job = {"steps": [{key: value for key, value in fetch.items() if key != "if"}]}
    require_call(name, VERSION_PR_JOB, fetch_job, VERSION_PR_RUNS_API)
    _check_token_step_commands(name, VERSION_PR_JOB, fetch_job)

    bind = steps[6]
    if (bind.get("if") != active_if or bind.get("working-directory") != "trusted"
            or bind.get("env", {}).get("RELEASE_TAG") != "${{ steps.rehearsal.outputs.tag }}"):
        raise Reject("version-pr-gate-trust", "the rehearsal judge must use trusted base code and run only for an active window")
    bind_job = {"steps": [{key: value for key, value in bind.items() if key != "if"}]}
    require_call(name, VERSION_PR_JOB, bind_job, VERSION_PR_BIND_CALL)



PERF_GATE_SCRIPT = "tests/scripts/run-perf-gate.sh"
RELEASE_GATES_CLI = "tests/scripts/verify-release-gates.py"
PERF_GATE_APPROVAL_PARTS = (
    # (fragment, how many times it must appear, the reason)
    ('--emit-exception-measurement "$WORK/exception-measurement.json"', 1, "the evaluator must write the measurement the owner approves"),
    ('python3 -I "$GATES" --review-approval --comment-json "$GBB_IR_EXCEPTION_COMMENT_JSON"', 1, "the release gate must verify the owner comment"),
    ('--measurement "$WORK/exception-measurement.json" \\\n      --rev "$head_revision" --output "$WORK/exception-decision.json" --exception-receipt "$WORK/exception-receipt.json" \\\n'
     '      --repository "${GITHUB_REPOSITORY:-szTheory/gabbaboy}" ||\n      fail exception-approval-refused', 1,
     "the approval must be bound to the measurement, the head and this repository, and its refusal must be fatal"),
    ('args+=(--exception-receipt "$WORK/exception-receipt.json")', 1, "only the receipt the gate wrote may reach the evaluator"),
)


def check_release_gate_wiring(root: Path) -> None:
    """RM-030: the actual conditional Ir exception path verifies an OWNER approval before the ratchet sees a receipt."""
    try:
        text = (root / PERF_GATE_SCRIPT).read_text(encoding="utf-8")
    except OSError as exc:
        raise Reject("release-gate-wiring", f"{PERF_GATE_SCRIPT} cannot be read: {exc.strerror}") from exc
    if not (root / RELEASE_GATES_CLI).is_file():
        raise Reject("release-gate-wiring", f"{RELEASE_GATES_CLI} is absent, so the approval path is defined but cannot run")
    for fragment, count, reason in PERF_GATE_APPROVAL_PARTS:
        if text.count(fragment) != count:
            raise Reject("release-gate-wiring", f"{PERF_GATE_SCRIPT}: {reason} (expected {count} of: {fragment[:70]})")
    if "GBB_PERF_EXCEPTION_RECEIPT" in text or text.count("--exception-receipt") != 2:
        raise Reject("release-gate-wiring", f"{PERF_GATE_SCRIPT} must not accept an exception receipt that the approval gate did not write")
    emit, review, handed = (text.find(part) for part in ('--emit-exception-measurement "$WORK', 'python3 -I "$GATES" --review-approval',
                                                          'args+=(--exception-receipt'))
    if not 0 < emit < review < handed:
        raise Reject("release-gate-wiring", f"{PERF_GATE_SCRIPT} must emit the measurement, verify the approval and only then hand over the receipt")


# CR-C01: the owner-approval inputs of a widened Ir limit reach run-perf-gate.sh only through these two environment
# names, and no workflow has a legitimate reason to supply them: an approval is verified locally by the owner, and no
# trusted step fetches the comment from the API. A workflow, job or step `env:`, a `$GITHUB_ENV` write, or any other
# text naming them (a split name included, so the suffixes are matched on their own, and case-insensitively because
# Windows environment names are) is refused in every workflow file, listed or not. The expected review repository
# comes from $GITHUB_REPOSITORY, so a workflow that assigns that name is refused too. With both rules, a hosted run
# fails closed for a widened limit.
IR_EXCEPTION_ENV = re.compile(r"GBB_IR_EXCEPTION|EXCEPTION_COMMENT_JSON|EXCEPTION_DECISION|GITHUB_REPOSITORY\s*[:=]", re.I)


def check_ir_exception_env(root: Path) -> None:
    directory = root / ".github/workflows"
    for path in sorted([*directory.glob("*.yml"), *directory.glob("*.yaml")]):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise Reject("ir-exception-env", f"{path.name} cannot be read: {exc.strerror}") from exc
        found = IR_EXCEPTION_ENV.search(text)
        if found:
            line = text.count("\n", 0, found.start()) + 1
            raise Reject("ir-exception-env", f"{path.name}:{line}: a workflow must not supply the Ir exception approval inputs "
                         f"or the expected review repository ({found.group(0)!r}); hosted runs fail closed for a widened limit")


# WR-C01: rules for every workflow file, including ones the specific checks above do not know. The workflow set is
# closed, so a new file is refused until it is listed and judged. No workflow may use a trigger that runs with the base
# repository's token on contributed code (pull_request_target, workflow_run), forward secrets to a called workflow, or
# interpolate event text an outsider controls (a branch name, a title, a body) into a run body. A write permission is
# allowed only where it is listed below, scope by scope; every top level is read-only.
WORKFLOW_FORBIDDEN_TRIGGERS = frozenset({"pull_request_target", "workflow_run"})
WORKFLOW_WRITE_ALLOWLIST = {
    ("release.yml", "release"): frozenset({"contents", "issues", "pull-requests"}),
    ("release.yml", "candidate"): frozenset({"contents"}),
    ("release.yml", "candidate-macos"): frozenset({"contents"}),
    ("release.yml", "candidate-windows"): frozenset({"contents"}),
    ("release.yml", "attach-v02-evidence"): frozenset({"contents"}),
    ("release.yml", "candidate-platform-manifest"): frozenset({"contents"}),
    ("release.yml", "publish-qualified-release"): frozenset({"contents"}),
    ("release-please.yml", "release"): frozenset({"contents", "issues", "pull-requests"}),
    ("nightly-asan.yml", "report-red"): frozenset({"issues"}),
    ("platform-nightly.yml", "report-red"): frozenset({"issues"}),
}
# Event fields whose values are commit ids, not text an outsider writes; anything else under github.event, and
# github.head_ref, reaches a run body only through env:.
_EVENT_TEXT = re.compile(r"github\.head_ref|github\.event\.(?!(?:pull_request\.(?:head|base)\.sha|before|after)\b)\w")


def check_workflow_set(root: Path) -> None:
    """Runs first: an unlisted or vanished workflow file is refused before any rule reads a listed one."""
    directory = root / ".github/workflows"
    present = {path.name for path in [*directory.glob("*.yml"), *directory.glob("*.yaml")]}
    if present != set(WORKFLOWS):
        unknown, missing = sorted(present - set(WORKFLOWS)), sorted(set(WORKFLOWS) - present)
        raise Reject("workflow-unlisted", f"the workflow set must be exactly the judged list: unlisted {unknown}, missing {missing}")


def check_workflow_closed_world(root: Path) -> None:
    """Runs last, so a defect a specific rule names keeps that rule's code."""
    directory = root / ".github/workflows"
    for name in WORKFLOWS:
        tree = read_workflow(directory / name)
        forbidden = sorted(_trigger_names(tree) & WORKFLOW_FORBIDDEN_TRIGGERS)
        if forbidden:
            raise Reject("workflow-trigger", f"{name} must not run on {', '.join(forbidden)}")
        top = tree.get("permissions", {})
        if not isinstance(top, dict) or _writes(top):
            raise Reject("workflow-write-permissions", f"{name} top-level permissions must be an explicit read-only map")
        for job_id, job in tree["jobs"].items():
            if "secrets" in job:
                raise Reject("workflow-secrets", f"{_where(name, job_id)} must not forward secrets to a called workflow")
            perms = _permissions(job, tree)
            writes = {scope for scope, value in perms.items() if value == "write"}
            allowed = WORKFLOW_WRITE_ALLOWLIST.get((name, job_id), frozenset())
            if writes - allowed:
                raise Reject("workflow-write-permissions", f"{_where(name, job_id)} gains write access it is not listed for: "
                             f"{', '.join(sorted(writes - allowed))}")
            for step in job.get("steps", []):
                for expression in _EXPRESSION.findall(str(step.get("run", ""))):
                    if _EVENT_TEXT.search(expression):
                        raise Reject("run-expression", f"{_where(name, job_id)} step {step.get('name', '?')!r} interpolates "
                                     f"${{{{ {expression.strip()} }}}} into a run body; pass it through step-level env")


def check_all(root: Path, release_head: bool = False, git_root: Path | None = None, main_ref: str = "HEAD",
              disclosure_base: str | None = None) -> dict[str, int]:
    check_workflow_set(root)
    check_producer_script(root)
    check_ir_exception_env(root)
    check_rehearsal_flag_scope(root)
    check_rehearsal(root)
    check_ci(root)
    _check_macos_qualification_runners(root)
    check_perf_attribution(root)
    check_nightly(root)
    check_readonly_workflows(root)
    check_phase28_preflight(root)
    check_platform_lanes(root)
    check_release(root)
    check_fixture_admission_workflows(root)
    check_release_gate_wiring(root)
    check_version_window(root)
    check_version_pr_gate(root)
    check_timeout_ledger(root, release_head, git_root, main_ref, disclosure_base)
    check_workflow_closed_world(root)
    residual = sorted(job_id for job_id, role in RELEASE_ROLES.items() if role == "residual")
    return {"residual": len(residual)}


# --------------------------------------------------------------------------- red-report body replay (IN-03)
# The reporting step's own run body is executed under bash against a `gh` stand-in that serves fixture-shaped label and issue
# lists (applying the body's own --jq with the real jq), refuses every other call with exit 97 and records the calls that would
# change GitHub. A comment is credited only for the exact title carrying the label, and a dry run must send nothing at all.
_REPORT_RED_STUB = r"""#!/usr/bin/env bash
set -eu
expr=""
previous=""
for argument in "$@"; do
  if [ "$previous" = "--jq" ]; then expr=$argument; fi
  previous=$argument
done
case "$1 ${2:-}" in
  "label list") printf '%s' "$STUB_LABELS" | jq -r "$expr" ;;
  "issue list") printf '%s' "$STUB_ISSUES" | jq -r "$expr" ;;
  "label create"|"issue create"|"issue comment") printf 'SENT gh %s\n' "$*" >> "$STUB_LOG" ;;
  *) printf 'unexpected gh call: %s\n' "$*" >&2; exit 97 ;;
esac
"""
_VERIFY_CITED_STUB = r"""#!/usr/bin/env bash
set -eu
case "${1:-} ${2:-}" in
  "api repos/{owner}/{repo}/actions/runs/40257161612")
    printf '{"head_sha":"%s","event":"workflow_dispatch"}\n' "$STUB_HEAD_SHA" ;;
  "api repos/{owner}/{repo}/actions/runs/40257161612/jobs?per_page=100")
    printf '{"jobs":[{"name":"%s","conclusion":"success","started_at":"2026-10-26T02:02:59Z","completed_at":"2026-10-26T02:03:07Z"}]}\n' "$STUB_JOB_NAME" ;;
  "api repos/{owner}/{repo}/git/commits/c6dc575b6a84cf51a56688948fce9241ba323400")
    printf '{"tree":{"sha":"%s"}}\n' "$STUB_TREE" ;;
  *) printf 'unexpected gh route: %s\n' "$*" >&2; exit 97 ;;
esac
"""
_REPORT_TITLE = "nightly-red: asan-full-replay"
_REPORT_LABEL = "nightly-red"


def _report_issue(number: int, title: str, labels: tuple[str, ...]) -> dict:
    return {"number": number, "title": title, "labels": [{"name": name, "color": "b60205", "description": ""} for name in labels]}


# name, open issues the stand-in serves, labels that exist, dry run -> the calls expected (sent, then recorded-not-sent)
_REPORT_SCENARIOS = (
    ("no open issue creates one with the label", [], [_REPORT_LABEL], False,
     [f"issue create --title {_REPORT_TITLE} --label {_REPORT_LABEL} --body"], []),
    ("the exact title with the label is reused", [_report_issue(7, _REPORT_TITLE, (_REPORT_LABEL,))], [_REPORT_LABEL], False,
     ["issue comment 7 --body"], []),
    ("the lowest-numbered exact match is reused", [_report_issue(9, _REPORT_TITLE, (_REPORT_LABEL,)), _report_issue(4, _REPORT_TITLE, (_REPORT_LABEL, "bug"))],
     [_REPORT_LABEL], False, ["issue comment 4 --body"], []),
    ("an unrelated title containing the phrase opens a new issue", [_report_issue(7, f"Investigate {_REPORT_TITLE} flake", (_REPORT_LABEL,))],
     [_REPORT_LABEL], False, [f"issue create --title {_REPORT_TITLE} --label {_REPORT_LABEL} --body"], []),
    ("a title that only starts with the phrase opens a new issue", [_report_issue(7, _REPORT_TITLE + " (old)", (_REPORT_LABEL,))],
     [_REPORT_LABEL], False, [f"issue create --title {_REPORT_TITLE} --label {_REPORT_LABEL} --body"], []),
    ("the exact title under another label opens a new issue", [_report_issue(7, _REPORT_TITLE, ("bug",))],
     [_REPORT_LABEL], False, [f"issue create --title {_REPORT_TITLE} --label {_REPORT_LABEL} --body"], []),
    ("the exact title with no label at all opens a new issue", [_report_issue(7, _REPORT_TITLE, ())],
     [_REPORT_LABEL], False, [f"issue create --title {_REPORT_TITLE} --label {_REPORT_LABEL} --body"], []),
    ("a missing label is created before the issue", [], [], False,
     [f"label create {_REPORT_LABEL} --description Nightly ASan stall replay failed --color B60205",
      f"issue create --title {_REPORT_TITLE} --label {_REPORT_LABEL} --body"], []),
    ("a dry run with no open issue sends nothing", [], [_REPORT_LABEL], True, [],
     [f"issue create --title {_REPORT_TITLE} --label {_REPORT_LABEL} --body"]),
    ("a dry run with a match sends nothing", [_report_issue(7, _REPORT_TITLE, (_REPORT_LABEL,))], [_REPORT_LABEL], True, [],
     ["issue comment 7 --body"]),
    ("a dry run with a missing label sends nothing", [], [], True, [],
     [f"label create {_REPORT_LABEL} --description Nightly ASan stall replay failed --color B60205",
      f"issue create --title {_REPORT_TITLE} --label {_REPORT_LABEL} --body"]),
)


def _replay_report_body(body: str, scratch: Path, issues: list, labels: list[str], dry_run: bool) -> tuple[list[str], list[str], int]:
    """Run the body once. Returns (calls sent, calls recorded but not sent, exit status), each call cut before its --body text."""
    stub_dir = scratch / "bin"
    stub_dir.mkdir(exist_ok=True)
    stub = stub_dir / "gh"
    stub.write_bytes(_REPORT_RED_STUB.encode("utf-8"))
    stub.chmod(0o755)
    log = scratch / "calls.log"
    log.write_bytes(b"")
    env = {key: value for key, value in os.environ.items() if key in ("PATH", "TMPDIR", "HOME", "LANG")}
    env.update(PATH=f"{stub_dir}{os.pathsep}{env.get('PATH', '')}", STUB_LOG=str(log),
               STUB_ISSUES=json.dumps(issues), STUB_LABELS=json.dumps([{"name": name} for name in labels]),
               RUN_URL="https://example.invalid/runs/1", ISSUE_TITLE=_REPORT_TITLE, ISSUE_LABEL=_REPORT_LABEL,
               DRY_RUN="true" if dry_run else "false", GH_TOKEN="stub", GH_REPO="owner/repo")
    done = subprocess.run(["bash", "-c", body], capture_output=True, text=True, check=False, env=env, timeout=30)

    def cut(line: str) -> str:
        line = line.split(" gh ", 1)[1] if " gh " in line else line
        return line.split("--body", 1)[0].strip() + (" --body" if "--body" in line else "")
    sent = [cut(line) for line in log.read_text(encoding="utf-8").splitlines() if line.startswith("SENT gh ")]
    recorded = [cut(line) for line in done.stdout.splitlines() if line.startswith("DRY-RUN not sent: gh ")]
    return sent, recorded, done.returncode


def report_red_replay_controls(root: Path) -> int:
    """Positive scenarios on the production body and body mutants that the scenarios must tell apart. POSIX only: the body is
    bash and the stand-in applies its jq filters with the real jq."""
    if os.name == "nt":
        print("skipped: red-report body replay (needs bash and jq; the static report-red rules above still apply)")
        return 0
    if shutil.which("bash") is None or shutil.which("jq") is None:
        raise SystemExit("self-test red-report replay needs bash and jq on PATH")
    tree = read_workflow(root / ".github/workflows/nightly-asan.yml")
    steps = tree["jobs"]["report-red"]["steps"]
    body = str(steps[0]["run"])
    controls = 0
    with tempfile.TemporaryDirectory(prefix="gbb-report-red.") as directory:
        scratch = Path(directory)

        def outcome(text: str, scenario: tuple) -> tuple[list[str], list[str], int]:
            return _replay_report_body(text, scratch, scenario[1], scenario[2], scenario[3])

        for scenario in _REPORT_SCENARIOS:
            sent, recorded, status = outcome(body, scenario)
            if status != 0 or sent != scenario[4] or recorded != scenario[5]:
                raise SystemExit(f"self-test red-report replay: {scenario[0]}: exit={status} sent={sent} recorded={recorded}, "
                                 f"wanted sent={scenario[4]} recorded={scenario[5]}")
            controls += 1
            _mark_policy_control("helper", "red-report-scenario", scenario[0])
        # Each mutant must behave differently from the production body on the scenario that exists to catch it.
        by_name = {scenario[0]: scenario for scenario in _REPORT_SCENARIOS}
        mutants = (
            ("a title phrase match", "select(.title == env.ISSUE_TITLE and", "select((.title | contains(env.ISSUE_TITLE)) and",
             "an unrelated title containing the phrase opens a new issue"),
            ("a title prefix match", "select(.title == env.ISSUE_TITLE and", "select((.title | startswith(env.ISSUE_TITLE)) and",
             "a title that only starts with the phrase opens a new issue"),
            ("no label match", " and any(.labels[]; .name == env.ISSUE_LABEL))]", ")]",
             "the exact title under another label opens a new issue"),
            ("a label match on any label", "any(.labels[]; .name == env.ISSUE_LABEL)", "(.labels | length) > 0",
             "the exact title under another label opens a new issue"),
            ("the newest match", "sort_by(.number) | .[0].number", "sort_by(.number) | .[-1].number",
             "the lowest-numbered exact match is reused"),
            ("an issue write outside the wrapper", 'issue_write issue create --title', 'gh issue create --title',
             "a dry run with no open issue sends nothing"),
            ("a wrapper that always sends", 'if [ "$DRY_RUN" = true ]; then', 'if [ "$DRY_RUN" = never ]; then',
             "a dry run with a match sends nothing"),
            ("a missing label that is never created", '!= true ]; then\n', '!= true ] && false; then\n',
             "a missing label is created before the issue"),
        )
        for label, old, new, scenario_name in mutants:
            if body.count(old) < 1:
                raise SystemExit(f"self-test red-report replay: mutant anchor for {label!r} is absent from the production body")
            scenario = by_name[scenario_name]
            sent, recorded, status = outcome(body.replace(old, new, 1), scenario)
            if status == 0 and sent == scenario[4] and recorded == scenario[5]:
                raise SystemExit(f"self-test red-report replay: the mutant {label!r} behaved like the production body on {scenario_name!r}")
            controls += 1
            _mark_policy_control("helper", "red-report-mutant", label)
    print(f"rejected: red-report body replay holds {len(_REPORT_SCENARIOS)} scenarios and refuses {len(mutants)} mutants")
    return controls


# --------------------------------------------------------------------------- self-test
WORKFLOWS = ("release-rehearsal.yml", "release.yml", "release-please.yml", "version-pr-gate.yml", "ci.yml", "fixture-repro.yml", "preview.yml", "perf-attribution.yml", "nightly-asan.yml", "libbet-repro.yml", PHASE28_PREFLIGHT,
             "platform-nightly.yml")

_POLICY_PARTITION_GROUPS = ("ci", "release_jobs", "release_support", "rehearsal", "ledger", "helpers")
_ACTIVE_POLICY_GROUP: str | None = None
_ACTIVE_POLICY_CONTROLS: dict[str, dict] = {}
_COMPLETED_POLICY_CONTROLS: set[str] = set()


def _policy_control_id(kind: str, *parts: str) -> str:
    payload = json.dumps([kind, *parts], ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    return f"{kind}-{hashlib.sha256(payload).hexdigest()[:20]}"


def _record_policy_completion(completed: set[str], control_id: str, control: dict | None,
                              active_group: str, platform: str) -> None:
    if control is None:
        raise SystemExit(f"self-test completed an unknown control ID: {control_id}")
    if platform not in control["platforms"]:
        raise SystemExit(f"self-test completed a wrong-platform control ID: {control_id}")
    if active_group != "all" and control["group"] != active_group:
        raise SystemExit(f"self-test completed an out-of-group control ID: {control_id}")
    if control_id in completed:
        raise SystemExit(f"self-test control completed more than once: {control_id}")
    completed.add(control_id)


def _mark_policy_control(kind: str, *parts: str) -> None:
    """Record a control only after its original assertion has completed successfully."""
    if _ACTIVE_POLICY_GROUP is None:
        return
    control_id = _policy_control_id(kind, *parts)
    control = _ACTIVE_POLICY_CONTROLS.get(control_id)
    platform = "windows" if os.name == "nt" else "posix"
    _record_policy_completion(_COMPLETED_POLICY_CONTROLS, control_id, control, _ACTIVE_POLICY_GROUP, platform)


def run_policy_self_test(root: Path, group: str = "all", completed_file: Path | None = None,
                         build_dir: Path | None = None) -> None:
    """Run the unchanged complete self-test, optionally selecting one frozen mutation family."""
    global _ACTIVE_POLICY_GROUP, _ACTIVE_POLICY_CONTROLS, _COMPLETED_POLICY_CONTROLS
    if group not in (*_POLICY_PARTITION_GROUPS, "all"):
        raise SystemExit(f"unknown workflow-policy control group: {group}")
    product_build_dir = (build_dir if build_dir is not None else root / "build").resolve()
    if group in ("all", "release_jobs") and not (product_build_dir / "cmake_install.cmake").is_file():
        raise SystemExit(f"workflow-policy product controls require a configured build directory: {product_build_dir}")
    repository = Path(__file__).resolve().parents[2]
    manifest_path = repository / "tests/data/workflow-policy-controls.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        controls = manifest["controls"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"workflow-policy control inventory is unavailable: {error}") from error
    platform = "windows" if os.name == "nt" else "posix"
    active_rows = [row for row in controls if platform in row["platforms"]]
    _ACTIVE_POLICY_CONTROLS = {row["id"]: row for row in active_rows}
    if len(_ACTIVE_POLICY_CONTROLS) != len(active_rows):
        raise SystemExit("workflow-policy control inventory contains duplicate stable IDs")
    _ACTIVE_POLICY_GROUP = group
    _COMPLETED_POLICY_CONTROLS = set()

    generator_names = ("_mutations", "_window_mutations", "_version_pr_gate_mutations", "_ledger_mutations")
    original_generators = {name: globals()[name] for name in generator_names}
    if group != "all":
        for name in generator_names:
            original = original_generators[name]
            is_ledger = name == "_ledger_mutations"

            def selected(*args, _original=original, _is_ledger=is_ledger):
                if group == "helpers":
                    return []
                result = []
                for row in _original(*args):
                    label, expected = row[0], row[-1]
                    kind = "ledger-mutation" if _is_ledger else "mutation"
                    control_id = _policy_control_id(kind, label, expected)
                    control = _ACTIVE_POLICY_CONTROLS.get(control_id)
                    if control is None:
                        raise SystemExit(f"generated control is absent from the frozen inventory: {control_id}")
                    if control["group"] == group:
                        result.append(row)
                return result

            globals()[name] = selected
    try:
        self_test(root, product_build_dir)
    finally:
        for name, original in original_generators.items():
            globals()[name] = original

    expected_ids = {
        row["id"] for row in active_rows
        if group == "all" or row["group"] == group
    }
    actual_ids = set(_COMPLETED_POLICY_CONTROLS)
    if actual_ids != expected_ids:
        missing = sorted(expected_ids - actual_ids)
        unexpected = sorted(actual_ids - expected_ids)
        raise SystemExit(f"workflow-policy group {group} coverage mismatch: missing={missing} unexpected={unexpected}")
    id_digest = hashlib.sha256("\n".join(sorted(actual_ids)).encode("ascii")).hexdigest()
    if completed_file is not None:
        completed_file.parent.mkdir(parents=True, exist_ok=True)
        completed_file.write_text(json.dumps({
            "baseline_commit": manifest["baseline_commit"],
            "group": group,
            "platform": platform,
            "control_ids": sorted(actual_ids),
            "ids_sha256": id_digest,
        }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"PASS: workflow policy group {group} controls={len(actual_ids)} ids_sha256={id_digest}")


def _workflow_subject_inputs() -> tuple[str, ...]:
    return (*(f".github/workflows/{item}" for item in WORKFLOWS), LEDGER_PATH, "CMakeLists.txt",
            "tests/expected-tests.txt", WINDOW_CONFIG, WINDOW_CHECKER, WINDOW_RECORD,
            LIFECYCLE_SCRIPT, PERF_GATE_SCRIPT, RELEASE_GATES_CLI,
            "tests/scripts/verify-release-candidate.sh", "tests/scripts/run-ppu-cost.sh",
            "tests/scripts/verify-ppu-cost.py", PRODUCER_SCRIPT)


def _copy_fixture(root: Path, target: Path) -> None:
    required = _workflow_subject_inputs()
    extra_inputs = required[len(WORKFLOWS):]
    missing = [item for item in required if not (root / item).is_file()]
    if missing:
        raise Reject("workflow-fixture-incomplete", f"required subject source is missing: {missing[0]}")
    for item in WORKFLOWS:
        destination = target / ".github/workflows" / item
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((root / ".github/workflows" / item).read_bytes())
    for extra in extra_inputs[:-1]:
        (target / extra).parent.mkdir(parents=True, exist_ok=True)
        (target / extra).write_bytes((root / extra).read_bytes())
    script = target / PRODUCER_SCRIPT
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_bytes((root / PRODUCER_SCRIPT).read_bytes())
    candidate_script = target / "tests/scripts/verify-release-candidate.sh"
    candidate_script.parent.mkdir(parents=True, exist_ok=True)
    candidate_script.write_bytes((root / "tests/scripts/verify-release-candidate.sh").read_bytes())


def _incomplete_subject_control() -> None:
    with tempfile.TemporaryDirectory(prefix="gbb-workflow-incomplete-source.") as directory:
        source = Path(directory) / "source"
        source.mkdir()
        missing = "tests/scripts/verify-release-candidate.sh"
        for relative in _workflow_subject_inputs():
            if relative == missing:
                continue
            path = source / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("subject input\n", encoding="utf-8")
        target = Path(directory) / "subject"
        try:
            _copy_fixture(source, target)
        except Reject as error:
            if error.code != "workflow-fixture-incomplete" or missing not in str(error):
                raise SystemExit(f"incomplete-subject control rejected for wrong reason: {error}") from None
        else:
            raise SystemExit("incomplete-subject control accepted a missing checker input")
        if target.exists():
            raise SystemExit("incomplete-subject control partially materialized an invalid subject")
        if not (source / ".github/workflows/ci.yml").read_text(encoding="utf-8").startswith("subject input"):
            raise SystemExit("incomplete-subject control mutated its source tree")
        _mark_policy_control("helper", "incomplete-subject", "missing verifier source")


def _run_cli(fixture: Path, cwd: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(Path(__file__).resolve()), "--check", "--root", str(fixture),
         "--git-root", str(Path(__file__).resolve().parents[2]), *extra],
        capture_output=True, text=True, check=False, cwd=cwd, timeout=60,
    )


def _m(label: str, workflow: str, after: str, old: str, new: str, expected: str):
    return (label, workflow, [(after, old, new)], expected)


JUDGE_CALL = "python3 -I trusted-judge/.github/scripts/verify-workflow-policy.py --check --root subject --release-head --git-root trusted-judge"
_REHEARSAL_TAG_LINE = "bash .github/scripts/produce-release-evidence.sh verify-subject --subject . --source-sha \"$GITHUB_SHA\" --tag \"$REHEARSAL_TAG\" --local-tag"
JUDGE_STEP = "      - name: Judge workflow privilege and trust wiring from the trusted checkout\n"
REHEARSAL_TAG_EXISTS_STEP = (
    '      - name: Refuse rehearsal after its release tag exists\n'
    '        shell: bash\n'
    '        run: |\n'
    '          set -euo pipefail\n'
    '          TAG="${GITHUB_REF_NAME#rehearsal/}"\n'
    '          if [[ "$TAG" =~ ^v[0-9]+\\.[0-9]+\\.[0-9]+$ ]]; then\n'
    '            tag_ref=$(git ls-remote --tags "https://github.com/$GITHUB_REPOSITORY" "refs/tags/$TAG")\n'
    '            if [[ -n "$tag_ref" ]]; then\n'
    '              echo "Tag $TAG already exists; a rehearsal after the tag cannot bind a release." >&2\n'
    '              exit 1\n'
    '            fi\n'
    '          fi\n'
)
FUZZ_TAG_CHECK = '[[ "$(gh api "repos/$GH_REPO/commits/$RELEASE_TAG" --jq .sha)" == "$SOURCE_SHA" ]] || {'


_TOKEN_STEP_ANCHOR = "mkdir -p build/downloaded build/consumer-work"


def _token_step_mutations():
    """Fifteen forms inserted into the tokened candidate step "Download the exact draft bytes", each expected to be
    refused as token-subject-execution. Only the command-head judge can reject them: none names a build tool or a
    tests/scripts path, and the step already holds the token."""
    cases = (
        ("bare python3 on a tagged script", "python3 -I .github/scripts/x.py"),
        ("bare bash on a tagged script", "bash build/consumer.sh"),
        ("bare tagged binary", "./build/gabbaboy-cli --version"),
        ("tagged binary inside an echo argument substitution", 'echo "$(./build/gabbaboy-cli --version)"'),
        ("tagged script inside an assignment substitution", "x=$(bash build/consumer.sh)"),
        ("tagged script inside a gh --jq substitution", 'gh api x --jq "$(python3 -I .github/scripts/x.py)"'),
        ("tagged binary inside an arithmetic command", "(( $(./build/gabbaboy-cli --version) > 0 ))"),
        ("tagged script inside a backtick substitution", "echo `bash build/consumer.sh`"),
        ("tagged binary inside a here-string", 'jq . <<<"$(./build/gabbaboy-cli --version)"'),
        ("tagged binary inside an unquoted heredoc body", "cat <<EOF\n{I}$(./build/gabbaboy-cli --version)\n{I}EOF"),
        ("tagged binary inside a for list", 'for v in "$(./build/gabbaboy-cli --version)"; do echo "$v"; done'),
        ("tagged binary inside an array element", 'names=( a "$(./build/gabbaboy-cli --version)" )'),
        ("trusted operand escaped with a dot-dot segment", "bash trusted/../build/consumer.sh"),
        ("variable command head", 'run=./build/gabbaboy-cli\n{I}"$run" --version'),
        ("bare subshell the reader cannot place", "( ./build/gabbaboy-cli --version )"),
    )
    return [_m(f"release candidate tokened download step runs {label}", "release.yml", "Download the exact draft bytes", _TOKEN_STEP_ANCHOR,
               f"{line}\n{{I}}{_TOKEN_STEP_ANCHOR}", "token-subject-execution") for label, line in cases]


def _mutations():
    """(label, workflow, [(after, old, new)], expected code). Each edit replaces the first `old` following `after`
    (or the file start); `{I}` in `new` stands for the indentation of the line that holds `old`."""
    reh = "release-rehearsal.yml"
    rel = "release.yml"
    return [
        _m("P20 fixture-repro admission gate is removed", "fixture-repro.yml", "  fixture-repro:\n",
           "python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root .",
           "echo admission gate removed", "fixture-admission-gate"),
        ("P20 fixture-repro admission gate moved after tool download", "fixture-repro.yml", [
            ("  fixture-repro:\n", "      - name: Check fixture admission before reproduction\n"
             "        run: python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root .\n", ""),
            ("  fixture-repro:\n", "      - name: Confirm assembler version and reproduce fixture bytes\n",
             "      - name: Check fixture admission before reproduction\n"
             "        run: python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root .\n"
             "      - name: Confirm assembler version and reproduce fixture bytes\n")], "fixture-admission-gate"),
        _m("P20 macOS package checkout becomes shallow", "ci.yml", "  macos-player-package:\n",
           "          fetch-depth: 0\n", "          # immutable fixture baseline unavailable\n", "fixture-admission-history"),
        _m("P20 macOS package admission gate is removed", "ci.yml", "  macos-player-package:\n",
           "python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root .",
           "echo admission gate removed", "fixture-admission-gate"),
        _m("P20 downloaded platform archive gate is removed", rel, "  publish-qualified-release:\n",
           "--check-product-archive build/platform-products/downloaded/gabbaboy-preview-macos-arm64.tar.gz",
           "--check-product-tree build/platform-products/downloaded/gabbaboy-preview-macos-arm64.tar.gz",
           "fixture-product-trust"),
        _m("P20 downloaded platform archive gate selects candidate checker", rel,
           "      - name: Verify downloaded macOS and Windows product bytes with trusted policy\n",
           "python3 -I trusted/.github/scripts/verify-workflow-policy.py \\\n            --check-product-archive",
           "python3 -I .github/scripts/verify-workflow-policy.py \\\n            --check-product-archive",
           "subject-judge-execution"),
        ("P20 downloaded platform validation moves after draft validation", rel, [
            ("  publish-qualified-release:\n", "      - name: Verify downloaded macOS and Windows product bytes with trusted policy\n"
             "        shell: bash\n        run: |\n          set -euo pipefail\n"
             "          python3 -I trusted/.github/scripts/verify-workflow-policy.py \\\n"
             "            --check-product-archive build/platform-products/downloaded/gabbaboy-core-macos-arm64.tar.gz \\\n"
             "            --expected-name gabbaboy-core-macos-arm64.tar.gz --layout core --repo-root trusted \\\n"
             "            --destination build/platform-products/extracted/macos-core\n"
             "          python3 -I trusted/.github/scripts/verify-workflow-policy.py \\\n"
             "            --check-product-archive build/platform-products/downloaded/gabbaboy-preview-macos-arm64.tar.gz \\\n"
             "            --expected-name gabbaboy-preview-macos-arm64.tar.gz --layout player --repo-root trusted \\\n"
             "            --destination build/platform-products/extracted/macos-player\n"
             "          python3 -I trusted/.github/scripts/verify-workflow-policy.py \\\n"
             "            --check-product-archive build/platform-products/downloaded/gabbaboy-core-windows-x64.tar.gz \\\n"
             "            --expected-name gabbaboy-core-windows-x64.tar.gz --layout core --repo-root trusted \\\n"
             "            --destination build/platform-products/extracted/windows-core\n", ""),
            ("  publish-qualified-release:\n", "      - name: Validate draft candidate and all downloaded platform bytes\n"
             "        env:\n          GH_TOKEN: ${{ github.token }}\n        shell: bash\n"
             "        run: bash trusted/.github/scripts/release-evidence-lifecycle.sh validate-draft\n",
             "      - name: Validate draft candidate and all downloaded platform bytes\n"
             "        env:\n          GH_TOKEN: ${{ github.token }}\n        shell: bash\n"
             "        run: bash trusted/.github/scripts/release-evidence-lifecycle.sh validate-draft\n"
             "      - name: Verify downloaded macOS and Windows product bytes with trusted policy\n"
             "        shell: bash\n        run: |\n          set -euo pipefail\n"
             "          python3 -I trusted/.github/scripts/verify-workflow-policy.py \\\n"
             "            --check-product-archive build/platform-products/downloaded/gabbaboy-core-macos-arm64.tar.gz \\\n"
             "            --expected-name gabbaboy-core-macos-arm64.tar.gz --layout core --repo-root trusted \\\n"
             "            --destination build/platform-products/extracted/macos-core\n"
             "          python3 -I trusted/.github/scripts/verify-workflow-policy.py \\\n"
             "            --check-product-archive build/platform-products/downloaded/gabbaboy-preview-macos-arm64.tar.gz \\\n"
             "            --expected-name gabbaboy-preview-macos-arm64.tar.gz --layout player --repo-root trusted \\\n"
             "            --destination build/platform-products/extracted/macos-player\n"
             "          python3 -I trusted/.github/scripts/verify-workflow-policy.py \\\n"
             "            --check-product-archive build/platform-products/downloaded/gabbaboy-core-windows-x64.tar.gz \\\n"
             "            --expected-name gabbaboy-core-windows-x64.tar.gz --layout core --repo-root trusted \\\n"
             "            --destination build/platform-products/extracted/windows-core\n")], "fixture-product-trust"),
        _m("P20 fixture-repro admission command gets a PATH assignment", "fixture-repro.yml", "  fixture-repro:\n",
           "python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root .",
           "PATH=/tmp/attacker python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root .",
           "fixture-admission-gate"),
        _m("P20 fixture-repro admission command gets a duplicate repository root", "fixture-repro.yml", "  fixture-repro:\n",
           "python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root .",
           "python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root . --repo-root /tmp/other",
           "fixture-admission-gate"),
        _m("P20 macOS admission command gets a PATH assignment", "ci.yml", "  macos-player-package:\n",
           "python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root .",
           "PATH=/tmp/attacker python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root .",
           "fixture-admission-gate"),
        _m("P20 macOS admission command gets a duplicate repository root", "ci.yml", "  macos-player-package:\n",
           "python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root .",
           "python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root . --repo-root /tmp/other",
           "fixture-admission-gate"),
        _m("P20 Linux core stage policy call is removed", rel, "  candidate:\n",
           "--check-product-tree build/release-stage", "--skip-product-tree build/release-stage",
           "fixture-product-stage"),
        ("P20 Linux core stage policy runs after archive creation", rel, [
            ("  candidate:\n", '          python3 -I "$RUNNER_TEMP/verify-fixture-admission.py" --check-product-tree build/release-stage \\\n'
             "            --layout core --repo-root . --write-inventory build/core-product-inventory.json\n", ""),
            ("  candidate:\n", "  -czf build/gabbaboy-core-linux-x64.tar.gz -C build/release-stage include lib bin share\n",
             "  -czf build/gabbaboy-core-linux-x64.tar.gz -C build/release-stage include lib bin share\n"
             '          python3 -I "$RUNNER_TEMP/verify-fixture-admission.py" --check-product-tree build/release-stage \\\n'
             "            --layout core --repo-root . --write-inventory build/core-product-inventory.json\n")],
         "fixture-product-stage"),
        _m("P20 Linux stage gate redirects the repository policy root", rel,
           "      - name: Configure and build cache-free release core\n",
           "--repo-root . --write-inventory build/core-product-inventory.json",
           "--write-inventory build/core-product-inventory.json", "fixture-product-stage"),
        _m("P20 Linux stage gate repeats the repository root option", rel,
           "      - name: Configure and build cache-free release core\n",
           "--repo-root . --write-inventory build/core-product-inventory.json",
           "--repo-root . --write-inventory build/core-product-inventory.json --repo-root /tmp/other",
           "fixture-product-stage"),
        _m("P20 Linux stage gate appends a second product tree", rel,
           "      - name: Configure and build cache-free release core\n",
           "--layout core --repo-root . --write-inventory build/core-product-inventory.json",
           "--layout core --repo-root . --write-inventory build/core-product-inventory.json --check-product-tree /tmp/other",
           "fixture-product-stage"),
        _m("P20 Linux stage gate prefixes an untrusted PATH assignment", rel, "  candidate:\n",
           'python3 -I "$RUNNER_TEMP/verify-fixture-admission.py" --check-product-tree build/release-stage',
           'PATH=/tmp/attacker python3 -I "$RUNNER_TEMP/verify-fixture-admission.py" --check-product-tree build/release-stage',
           "fixture-product-stage"),
        _m("P20 macOS reused core skips actual-byte validation", rel, "  candidate-macos:\n",
           "--check-product-tree build/reuse-extracted-core", "--skip-product-tree build/reuse-extracted-core",
           "fixture-product-reuse"),
        _m("P20 downloaded Linux core skips stage-inventory equality", rel, "  candidate:\n",
           "--inventory build/core-product-inventory.json", "--write-inventory build/core-product-inventory.json",
           "fixture-product-inventory-binding"),
        _m("P20 isolated Linux product verifier is removed", rel, "  publish-qualified-release:\n",
           "bash trusted/tests/scripts/verify-release-candidate.sh --verify",
           "echo trusted product check removed", "fixture-product-trust"),
        _m("rehearsal package omits installed-host smoke", reh, "  package:\n",
           "python3 -I tests/scripts/test_installed_host.py", "# installed-host smoke removed", "required-command-not-executed"),
        _m("rehearsal aggregate omits installed-host smoke", reh, "  aggregate:\n",
           "python3 -I tests/scripts/test_installed_host.py", "# installed-host smoke removed", "required-command-not-executed"),
        _m("rehearsal aggregate consumer omits platform-bound host-smoke receipt", reh, "  aggregate:\n",
           "--host-smoke-receipt build/host-smoke-receipt.json", "", "required-command-not-executed"),
        _m("release candidate omits installed-host smoke", rel, "  candidate:\n",
           "python3 -I tests/scripts/test_installed_host.py", "# installed-host smoke removed", "required-command-not-executed"),
        _m("release macOS candidate omits installed-host smoke", rel, "  candidate-macos:\n",
           "python3 -I tests/scripts/test_installed_host.py", "# installed-host smoke removed", "required-command-not-executed"),
        _m("release Windows candidate omits host-mode exclusion", rel, "  candidate-windows:\n",
           "--host-smoke-not-applicable", "--host-smoke-receipt", "required-command-not-executed"),
        _m("release candidate stops binding the host-smoke receipt", rel, "  candidate:\n",
           "--host-smoke-receipt build/host-smoke-receipt.json", "--host-smoke-receipt build/other.json",
           "required-command-not-executed"),
        _m("release candidate perf gate receipt verifier is removed", rel, "  candidate-fuzz:\n",
           "python3 -I tests/scripts/verify-perf-gate.py --verify-receipt",
           "# python3 -I tests/scripts/verify-perf-gate.py --verify-receipt", "required-command-not-executed"),
        _m("release candidate renames the same-run perf-gate artifact", rel, "  candidate-fuzz:\n",
           '--name "perf-gate-$run_id-$attempt"', '--name "perf-gate-$run_id"', "perf-gate-artifact-name"),
        _m("release publisher stops downloading the verified perf-gate artifact", rel, "  publish-qualified-release:\n",
           "uses: actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093",
           "uses: actions/upload-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093", "artifact-flow"),
        ("release publisher removes the persisted pre-publish inventory", rel, [
            ("  publish-qualified-release:\n", "      - name: Persist the exact pre-publish asset inventory\n"
             "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2\n"
             "        with:\n"
             "          name: release-pre-publish-inventory-${{ github.run_id }}-${{ github.run_attempt }}\n"
             "          path: build/release-final/pre-publish-inventory.json\n"
             "          if-no-files-found: error\n"
             "          retention-days: 90\n", "")], "pre-publish-inventory-order"),
        ("release publisher uploads the inventory after the publish decision", rel, [
            ("  publish-qualified-release:\n", "      - name: Persist the exact pre-publish asset inventory\n"
             "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2\n"
             "        with:\n"
             "          name: release-pre-publish-inventory-${{ github.run_id }}-${{ github.run_attempt }}\n"
             "          path: build/release-final/pre-publish-inventory.json\n"
             "          if-no-files-found: error\n"
             "          retention-days: 90\n", ""),
            ("  publish-qualified-release:\n", "      - name: Publish the one qualified draft\n"
             "        if: ${{ env.RELEASE_TAG != 'v0.7.1' }}\n"
             "        env:\n"
             "          GH_TOKEN: ${{ github.token }}\n"
             "        shell: bash\n"
             "        run: bash trusted/.github/scripts/release-evidence-lifecycle.sh publish-draft\n",
             "      - name: Publish the one qualified draft\n"
             "        if: ${{ env.RELEASE_TAG != 'v0.7.1' }}\n"
             "        env:\n"
             "          GH_TOKEN: ${{ github.token }}\n"
             "        shell: bash\n"
             "        run: bash trusted/.github/scripts/release-evidence-lifecycle.sh publish-draft\n"
             "      - name: Persist the exact pre-publish asset inventory\n"
             "        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2\n"
             "        with:\n"
             "          name: release-pre-publish-inventory-${{ github.run_id }}-${{ github.run_attempt }}\n"
             "          path: build/release-final/pre-publish-inventory.json\n"
             "          if-no-files-found: error\n"
             "          retention-days: 90\n")], "pre-publish-inventory-order"),
        _m("CI perf gate receipt upload is not retained on failure", "ci.yml", "  perf-gate:\n",
           "if: ${{ always() && steps.perf_privacy.outcome == 'success' }}",
           "if: success()", "artifact-flow"),
        _m("CI perf gate receipt upload is removed", "ci.yml", "  perf-gate:\n",
           "uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02",
           "uses: actions/download-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02", "artifact-flow"),
        ("CI perf gate receipt upload is delayed until after the seeded control", "ci.yml", [
            ("  perf-gate:\n", "      - name: Retain the perf-gate receipt on pass or failure\n        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2\n        if: ${{ always() && steps.perf_privacy.outcome == 'success' }}\n        with:\n          name: perf-gate-${{ github.run_id }}-${{ github.run_attempt }}\n          path: |\n            build/perf-gate-receipt.json\n            build/phase28/perf/ppu-cost-receipt.json\n            build/phase28/perf/legacy-perf-gate-receipt.json\n            build/phase28/perf/cachegrind.ir.1.out\n            build/phase28/perf/cachegrind.ir.2.out\n            build/phase28/perf/cachegrind.ir.1.log\n            build/phase28/perf/cachegrind.ir.2.log\n            build/phase28/perf/probe-validate.stdout.txt\n            build/phase28/perf/probe-measure.1.stdout.txt\n            build/phase28/perf/probe-measure.2.stdout.txt\n          if-no-files-found: error\n          retention-days: 7\n", ""),
            ("  perf-gate:\n", "      - name: Prove the gate rejects a seeded regression\n        shell: bash\n        run: bash tests/scripts/run-perf-gate.sh --seeded-regression\n", "      - name: Prove the gate rejects a seeded regression\n        shell: bash\n        run: bash tests/scripts/run-perf-gate.sh --seeded-regression\n      - name: Retain the perf-gate receipt on pass or failure\n        uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2\n        if: ${{ always() && steps.perf_privacy.outcome == 'success' }}\n        with:\n          name: perf-gate-${{ github.run_id }}-${{ github.run_attempt }}\n          path: |\n            build/perf-gate-receipt.json\n            build/phase28/perf/ppu-cost-receipt.json\n            build/phase28/perf/legacy-perf-gate-receipt.json\n            build/phase28/perf/cachegrind.ir.1.out\n            build/phase28/perf/cachegrind.ir.2.out\n            build/phase28/perf/cachegrind.ir.1.log\n            build/phase28/perf/cachegrind.ir.2.log\n            build/phase28/perf/probe-validate.stdout.txt\n            build/phase28/perf/probe-measure.1.stdout.txt\n            build/phase28/perf/probe-measure.2.stdout.txt\n          if-no-files-found: error\n          retention-days: 7\n")], "artifact-flow"),
        _m("release attacher takes attached evidence on every run", rel, "  attach-v02-evidence:\n",
           ATTACH_REUSE_GUARD, "if true; then", "attach-reuse-unguarded"),
        _m("release attacher retry flag is a constant", rel, "  attach-v02-evidence:\n",
           "      RETRY: ${{ inputs.retry }}", "      RETRY: 'true'", "attach-reuse-env"),
        _m("release attacher reuse block uploads", rel, "  attach-v02-evidence:\n",
           '                cp "$RUNNER_TEMP/attached-$name/$name" "$dir/$name"',
           '                cp "$RUNNER_TEMP/attached-$name/$name" "$dir/$name"\n                gh release upload "$RELEASE_TAG" "$dir/$name" --clobber --repo "$GH_REPO"', "attach-reuse-write"),
        _m("rehearsal Flatpak smoke continues when provisioning fails", reh, "  package:\n",
           "virtual display' >&2\n              exit 1\n", "virtual display' >&2\n",
           "libretro-smoke-fail-open"),
        _m("rehearsal aggregate verifies fuzz as the hosted release does", reh, "  aggregate:\n",
           '"$RUNNER_TEMP/source-archive.tar.gz" --rehearsal', '"$RUNNER_TEMP/source-archive.tar.gz"', "required-command-not-executed"),
        _m("rehearsal judge verifies the fuzz receipt without its source", reh, "  judge:\n",
           ' --source-sha "$GITHUB_SHA"', "", "required-command-not-executed"),
        _m("release passes --rehearsal to the evidence gate", "lifecycle", "# BEGIN validate-evidence\n",
           '"$RUNNER_TEMP/source-archive.tar.gz"\n# END validate-evidence',
           '"$RUNNER_TEMP/source-archive.tar.gz" --rehearsal\n# END validate-evidence', "rehearsal-flag-scope"),
        _m("a rehearsal producer job passes --rehearsal", reh, "  fuzz:\n",
           "run-bounded-fuzz.sh --self-test", "run-bounded-fuzz.sh --self-test --rehearsal", "rehearsal-flag-scope"),
        _m("rehearsal fuzz producer gains contents: write", reh, "  fuzz:\n", "    runs-on: ubuntu-24.04\n",
         "    runs-on: ubuntu-24.04\n    permissions:\n      contents: write\n", "producer-write-authority"),
        _m("rehearsal top-level write", reh, "", "permissions:\n  contents: read\n", "permissions:\n  contents: write\n",
         "workflow-permissions"),
        _m("rehearsal judge reads judge code from the subject", reh, "  judge:\n", f"ref: {DEFAULT_BRANCH_REF}",
         f"ref: {TRUSTED_SHA_REF}", "judge-trust"),
        _m("rehearsal judge runs a path inside the subject tree", reh, "  judge:\n",
         "python3 -I trusted-judge/.github/scripts/verify-workflow-policy.py --check --root subject",
         "python3 -I subject/.github/scripts/verify-workflow-policy.py --check --root subject", "judge-subject-execution"),
        _m("rehearsal judge stops waiting for the fuzz producer", reh, "  judge:\n",
         "needs: [corpus, fuzz, performance, perf-gate, package, aggregate]", "needs: [corpus, fuzz, performance, package, aggregate]",
         "workflow-dependency"),
        _m("rehearsal judge stops waiting for the perf-gate producer", reh, "  judge:\n",
         "needs: [corpus, fuzz, performance, perf-gate, package, aggregate]", "needs: [corpus, fuzz, performance, package, aggregate]",
         "workflow-dependency"),
        _m("rehearsal perf-gate deterministic and realtime gate removed", reh, "  perf-gate:\n",
         "bash tests/scripts/run-perf-gate.sh --gate", "true", "required-command-not-executed"),
        _m("rehearsal perf-gate seeded-regression control removed", reh, "  perf-gate:\n",
         "bash tests/scripts/run-perf-gate.sh --seeded-regression", "true", "required-command-not-executed"),
        # Planning-only lane (16-04, D-21): each mutation removes one piece of the fail-toward-full wiring.
        _m("classifier step stops reading the base commit's copy", "ci.yml", "  changes:\n",
           'git show "$base:.github/scripts/classify-changes.py" > "$RUNNER_TEMP/classify-changes.py"',
           'cat .github/scripts/classify-changes.py > "$RUNNER_TEMP/classify-changes.py"', "classifier-source"),
        _m("classifier step runs the head's own copy", "ci.yml", "  changes:\n",
           'python3 -I "$RUNNER_TEMP/classify-changes.py"', 'python3 -I .github/scripts/classify-changes.py', "classifier-source"),
        _m("heavy job loses the kind condition", "ci.yml", "  perf-gate:\n",
           "github.event_name == 'pull_request' && needs.changes.outputs.kind == 'full'",
           "github.event_name == 'pull_request'", "planning-lane-condition"),
        _m("heavy job runs for kind planning", "ci.yml", "  linux-sanitizers-tests:\n",
           "github.event_name == 'pull_request' && needs.changes.outputs.kind == 'full'",
           "needs.changes.outputs.kind == 'full'", "planning-lane-condition"),
        _m("heavy job stops needing changes", "ci.yml", "  cmake-floor-3-25-3:\n", "    needs: changes\n", "", "planning-lane-condition"),
        _m("native macOS state pin lane is missing", "ci.yml", "", "  native-macos:\n", "  native-macos-disabled:\n", "workflow-job-missing"),
        _m("native state pin ratchet uses its own source as the base", "ci.yml", "  native-linux:\n",
           '-DGBB_STATE_PIN_BASE_REV="$STATE_PIN_BASE"', '-DGBB_STATE_PIN_BASE_REV="$GITHUB_SHA"',
           "state-pin-base"),
        _m("ordinary push state pin base bypasses its event before SHA", "ci.yml", "  native-linux:\n",
           'base="$PUSH_BEFORE"', 'base=$(git merge-base HEAD origin/main)', "state-pin-base"),
        # WR-C05: an unreachable push parent (a rebase or force-push) must fall back to the merge base, not fail.
        _m("WR-C05 state pin base fails on an unreachable push parent", "ci.yml", "  native-macos:\n",
           'if [ -z "${base//0/}" ] || ! git cat-file -e "${base}^{commit}"; then', 'if [ -z "${base//0/}" ]; then',
           "state-pin-base"),
        # WR-C02: every token kept, but the resolved base is replaced by HEAD (the ratchet compares HEAD with itself).
        _m("WR-C02 state pin base overwritten with HEAD after validation", "ci.yml", "  native-windows:\n",
           'echo "base=$base" >> "$GITHUB_OUTPUT"', 'base=$(git rev-parse HEAD)\n{I}echo "base=$base" >> "$GITHUB_OUTPUT"',
           "state-pin-base"),
        _m("WR-C02 state pin base gains an environment override", "ci.yml", "  native-linux:\n",
           "          PUSH_BEFORE: ${{ github.event.before }}\n        run: |\n          if [ \"$EVENT_NAME\"",
           "          PUSH_BEFORE: ${{ github.event.before }}\n          BASH_ENV: build/override.sh\n        run: |\n          if [ \"$EVENT_NAME\"",
           "state-pin-base"),
        _m("native state pin target is replaced by its controls test", "ci.yml", "  native-linux:\n",
           "state_portable_pins", "state_pin_controls", "state-pin-target"),
        _m("native installed consumer route drops its inventory gate", "ci.yml", "  native-linux:\n",
           "--installed", "", "required-command-not-executed"),
        _m("required-native loses if: always()", "ci.yml", "  required-native:\n",
           "github.event_name == 'pull_request' && always()", "always()", "workflow-dependency"),
        _m("required-native stops waiting for planning-checks", "ci.yml", "  required-native:\n", "      - planning-checks\n", "", "workflow-dependency"),
        _m("required-native stops reading the classification", "ci.yml", "  required-native:\n",
           "          KIND: ${{ needs.changes.outputs.kind }}\n", "", "workflow-dependency"),
        _m("required-native stops running the aggregator script", "ci.yml", "  required-native:\n",
           "python3 -I .github/scripts/check-required-native.py", "true", "required-command-not-executed"),
        _m("changes job gains a write permission", "ci.yml", "  changes:\n", "    permissions:\n      contents: read\n",
           "    permissions:\n      contents: write\n", "producer-write-authority"),
        _m("planning-checks job gains a write permission", "ci.yml", "  planning-checks:\n", "    permissions:\n      contents: read\n",
           "    permissions:\n      contents: write\n", "producer-write-authority"),
        _m("planning-checks stops running the planning label", "ci.yml", "  planning-checks:\n", "-L planning", "-L unit",
           "required-command-not-executed"),
        _m("planning-checks runs for every kind", "ci.yml", "  planning-checks:\n",
           "github.event_name == 'pull_request' && needs.changes.outputs.kind == 'planning'",
           "github.event_name == 'pull_request' && needs.changes.outputs.kind == 'full'", "planning-lane"),
        _m("ci gains pull_request_target", "ci.yml", "", f"  push:\n    branches: [main, {CI_QUALIFICATION_BRANCH}]\n",
           f"  pull_request_target:\n  push:\n    branches: [main, {CI_QUALIFICATION_BRANCH}]\n", "workflow-trigger"),
        _m("ci push trigger runs on every branch", "ci.yml", "",
           f"branches: [main, {CI_QUALIFICATION_BRANCH}]",
           "branches: [main, other-phase-branch]", "workflow-trigger"),
        _m("required-native stops waiting for perf-gate", "ci.yml", "  required-native:\n", "      - perf-gate\n", "", "workflow-dependency"),
        _m("required-native ignores the perf-gate result", "ci.yml", "  required-native:\n",
           "          PERF_GATE: ${{ needs.perf-gate.result }}\n", "", "workflow-dependency"),
        _m("ci perf-gate gate command replaced by echo", "ci.yml", "  perf-gate:\n",
           'run: bash tests/scripts/run-ppu-cost.sh --qualify --rev "$GITHUB_SHA" --output-dir build/phase28/perf',
           'run: echo bash tests/scripts/run-ppu-cost.sh --qualify --rev "$GITHUB_SHA" --output-dir build/phase28/perf',
           "required-command-not-executed"),
        _m("ci budget ratchet drops --base", "ci.yml", "  native-linux:\n",
           'python3 -I "$RUNNER_TEMP/verify-test-budget.py" --build-dir build --base "$BUDGET_BASE" --repo "$GITHUB_WORKSPACE"',
           'python3 -I "$RUNNER_TEMP/verify-test-budget.py" --build-dir build --repo "$GITHUB_WORKSPACE"',
           "required-command-not-executed"),
        _m("ci budget ratchet runs the head copy instead of the base copy", "ci.yml", "  native-linux:\n",
           'python3 -I "$RUNNER_TEMP/verify-test-budget.py" --build-dir build --base "$BUDGET_BASE" --repo "$GITHUB_WORKSPACE"',
           'python3 -I tests/scripts/verify-test-budget.py --build-dir build --base "$BUDGET_BASE"', "required-command-not-executed"),
        _m("ci budget checker self-test is removed", "ci.yml", "  native-linux:\n",
           "python3 -I tests/scripts/verify-test-budget.py --self-test", "echo budget self-test removed",
           "required-command-not-executed"),
        _m("ci budget base loses the unreachable-parent fallback", "ci.yml", "      - name: Resolve the per-test budget base commit\n",
           ' || ! git cat-file -e "${base}^{commit}"; then', "; then", "budget-base-fallback"),
        _m("ci budget base stops failing closed", "ci.yml", "      - name: Resolve the per-test budget base commit\n",
           '          git cat-file -e "${base}^{commit}"\n          echo', "          echo", "budget-base-fallback"),
        _m("nightly gains a pull_request trigger", "nightly-asan.yml", "", "  workflow_dispatch:\n",
           "  workflow_dispatch:\n  pull_request:\n", "workflow-trigger"),
        _m("nightly replay job gains issues: write", "nightly-asan.yml", "  asan-full-replay:\n", "    runs-on: ubuntu-24.04\n",
           "    runs-on: ubuntu-24.04\n    permissions:\n      issues: write\n", "producer-write-authority"),
        _m("nightly report job gains a checkout", "nightly-asan.yml", "  report-red:\n", "    steps:\n",
           "    steps:\n      - name: Check out source\n        uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683\n"
           "        with:\n          persist-credentials: false\n", "nightly-report-checkout"),
        _m("nightly replay drops the full-replay ctest filter", "nightly-asan.yml", "  asan-full-replay:\n",
           "-R '^acceptance_stall_diagnosis(_replay_[12])?$'", "-R '^acceptance_'", "required-command-not-executed"),
        _m("nightly report step loses its timeout", "nightly-asan.yml", "  report-red:\n", "        timeout-minutes: 5\n", "", "nightly-report-timeout"),
        _m("nightly report step timeout is an hour", "nightly-asan.yml", "  report-red:\n", "        timeout-minutes: 5", "        timeout-minutes: 60", "nightly-report-timeout"),
        _m("nightly report job loses its ledgered timeout", "nightly-asan.yml", "  report-red:\n", "    runs-on: ubuntu-24.04\n    timeout-minutes: 5\n",
           "    runs-on: ubuntu-24.04\n", "timeout-ledger-stale"),
        _m("nightly report dedupes on a title phrase search", "nightly-asan.yml", "  report-red:\n",
           "--state open --label", "--state open --search \"$ISSUE_TITLE in:title\" --label", "nightly-report-dedupe"),
        _m("nightly report matches the title as a substring", "nightly-asan.yml", "  report-red:\n",
           "select(.title == env.ISSUE_TITLE and", "select((.title | contains(env.ISSUE_TITLE)) and", "nightly-report-dedupe"),
        _m("nightly report ignores the label when matching", "nightly-asan.yml", "  report-red:\n",
           " and any(.labels[]; .name == env.ISSUE_LABEL))]", ")]", "nightly-report-dedupe"),
        _m("nightly report lists without the label filter", "nightly-asan.yml", "  report-red:\n",
           '--state open --label "$ISSUE_LABEL" --limit', "--state open --limit", "nightly-report-dedupe"),
        _m("nightly report creates the issue without the label", "nightly-asan.yml", "  report-red:\n",
           'issue_write issue create --title "$ISSUE_TITLE" --label "$ISSUE_LABEL"', 'issue_write issue create --title "$ISSUE_TITLE"', "nightly-report-dedupe"),
        _m("nightly report title is another phrase", "nightly-asan.yml", "  report-red:\n",
           'ISSUE_TITLE: "nightly-red: asan-full-replay"', 'ISSUE_TITLE: "nightly-red"', "nightly-report-body"),
        _m("nightly report label is another label", "nightly-asan.yml", "  report-red:\n",
           "ISSUE_LABEL: nightly-red", "ISSUE_LABEL: bug", "nightly-report-body"),
        _m("nightly report dry-run flag is ignored", "nightly-asan.yml", "  report-red:\n",
           "DRY_RUN: ${{ inputs.report_red_dry_run && 'true' || 'false' }}", "DRY_RUN: 'false'", "nightly-report-body"),
        _m("nightly report writes the issue outside the recording wrapper", "nightly-asan.yml", "  report-red:\n",
           'issue_write issue comment "$number" --body "$body"', 'gh issue comment "$number" --body "$body"', "nightly-report-dedupe"),
        _m("nightly report wrapper always sends", "nightly-asan.yml", "  report-red:\n",
           'if [ "$DRY_RUN" = true ]; then', 'if [ "$DRY_RUN" = never ]; then', "nightly-report-dry-run"),
        _m("nightly report swallows a failed write", "nightly-asan.yml", "  report-red:\n",
           '              gh "$@"\n', '              gh "$@" || true\n', "nightly-report-dry-run"),
        _m("nightly report step continues on error", "nightly-asan.yml", "  report-red:\n",
           "        timeout-minutes: 5\n", "        timeout-minutes: 5\n        continue-on-error: true\n", "ignored-gate"),
        _m("nightly report runs on every success too", "nightly-asan.yml", "  report-red:\n",
           "if: ${{ failure() || (always() && inputs.report_red_dry_run) }}", "if: ${{ always() }}", "nightly-report-trigger"),
        _m("nightly report no longer needs the replay", "nightly-asan.yml", "  report-red:\n",
           "    needs: asan-full-replay\n", "", "nightly-report-trigger"),
        _m("nightly replay can be skipped by anything", "nightly-asan.yml", "  asan-full-replay:\n",
           "if: ${{ !inputs.report_red_dry_run }}", "if: ${{ github.event_name == 'schedule' }}", "nightly-replay-trigger"),
        _m("nightly dispatch gains a free-form input", "nightly-asan.yml", "",
           "        default: false\n", "        default: false\n      note:\n        description: x\n        type: string\n", "workflow-trigger"),
        _m("nightly dry run defaults to on", "nightly-asan.yml", "", "        default: false\n", "        default: true\n", "workflow-trigger"),
        _m("ci perf-gate no-op twin control removed", "ci.yml", "  perf-gate:\n",
           "bash tests/scripts/run-perf-gate.sh --noop-twin", "true", "required-command-not-executed"),
        _m("ci perf-gate checkout persists credentials", "ci.yml", "  perf-gate:\n", "persist-credentials: false",
           "persist-credentials: true", "checkout-credentials"),
        _m("ci perf-gate gains contents: write", "ci.yml", "  perf-gate:\n", "    runs-on: ubuntu-24.04\n",
           "    runs-on: ubuntu-24.04\n    permissions:\n      contents: write\n", "producer-write-authority"),
        _m("perf-attribution gains a push trigger", "perf-attribution.yml", "", "on:\n  workflow_dispatch:\n",
           "on:\n  workflow_dispatch:\n  push:\n    branches: [main]\n", "workflow-trigger"),
        _m("perf-attribution top-level write", "perf-attribution.yml", "", "permissions:\n  contents: read\n",
           "permissions:\n  contents: write\n", "workflow-permissions"),
        _m("perf-attribution job gains contents: write", "perf-attribution.yml", "  attribution:\n", "    runs-on: ubuntu-24.04\n",
           "    runs-on: ubuntu-24.04\n    permissions:\n      contents: write\n", "producer-write-authority"),
        _m("perf-attribution checkout persists credentials", "perf-attribution.yml", "  attribution:\n", "persist-credentials: false",
           "persist-credentials: true", "checkout-credentials"),
        _m("libbet-repro checkout persists credentials", "libbet-repro.yml", "  libbet-repro:\n", "persist-credentials: false",
           "persist-credentials: true", "checkout-credentials"),
        _m("perf-attribution dry run before cachegrind work removed", "perf-attribution.yml", "  attribution:\n",
           "run: bash tests/scripts/run-perf-gate.sh --attribution-dry-run", "run: true", "required-command-not-executed"),
        _m("rehearsal fuzz artifact no longer retained", reh, "  fuzz:\n", "name: " + REHEARSAL_FUZZ_ARTIFACT,
         "name: renamed-" + REHEARSAL_FUZZ_ARTIFACT, "artifact-flow"),
        _m("rehearsal checkout persists credentials", reh, "  corpus:\n", "persist-credentials: false",
         "persist-credentials: true", "checkout-credentials"),
        _m("unpinned action", reh, "", "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02",
         "actions/upload-artifact@v4", "workflow-unpinned-action"),
        _m("YAML anchor", reh, "", "  cancel-in-progress: true\n", "  cancel-in-progress: &stop true\n", "workflow-unsupported-yaml"),
        _m("release corpus producer gains contents: write", rel, "  candidate-corpus:\n", "      contents: read\n",
         "      contents: write\n", "producer-write-authority"),
        _m("release corpus producer receives the job token", rel, "  candidate-corpus:\n", "    env:\n",
         "    env:\n      GH_TOKEN: ${{ github.token }}\n", "producer-token"),
        _m("release performance checkout persists credentials", rel, "  candidate-performance:\n",
         "persist-credentials: false", "persist-credentials: true", "checkout-credentials"),
        _m("release candidate rehearsal binding call removed", rel, "  candidate:\n",
           REHEARSAL_BIND_COMMAND, "true", "required-command-not-executed"),
        _m("release candidate rehearsal binding loses --pr-head", rel, "  candidate:\n",
           REHEARSAL_BIND_COMMAND, REHEARSAL_BIND_COMMAND.replace(' --pr-head "$PR_HEAD_SHA"', ""),
           "required-command-not-executed"),
        _m("release candidate rehearsal binding loses --merged-at", rel, "  candidate:\n",
           REHEARSAL_BIND_COMMAND, REHEARSAL_BIND_COMMAND.replace(' --merged-at "$PR_MERGED_AT"', ""),
           "required-command-not-executed"),
        _m("release candidate rehearsal binding loses --attempt-jobs", rel, "  candidate:\n",
           REHEARSAL_BIND_COMMAND,
           REHEARSAL_BIND_COMMAND.replace(' --attempt-jobs "$RUNNER_TEMP/rehearsal-attempt-jobs.json"', ""),
           "required-command-not-executed"),
        _m("release fuzz reader checks out the tagged subject", rel, "  candidate-fuzz:\n", "ref: ${{ github.sha }}",
         "ref: ${{ env.SOURCE_SHA }}", "judge-trust"),
        _m("release attacher checks out the tagged subject", rel, "  attach-v02-evidence:\n", "    steps:\n",
         "    steps:\n      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683 # v4.2.2\n        with:\n          ref: ${{ env.SOURCE_SHA }}\n          persist-credentials: false\n",
         "judge-trust"),
        _m("release attacher stops waiting for the corpus producer", rel, "  attach-v02-evidence:\n",
         "needs: [release, candidate, candidate-corpus, candidate-fuzz, candidate-performance, candidate-libretro]",
         "needs: [release, candidate, candidate-fuzz, candidate-performance, candidate-libretro]", "attacher-dependencies"),
        _m("release attacher gains a second permission", rel, "  attach-v02-evidence:\n", "      contents: write\n",
         "      contents: write\n      actions: write\n", "attacher-permissions"),
        _m("release manifest no longer waits for the attacher", rel, "  candidate-platform-manifest:\n",
         "candidate-performance, attach-v02-evidence]", "candidate-performance]", "workflow-dependency"),
        _m("new unclassified release job", rel, "", "\njobs:\n",
         "\njobs:\n  surprise:\n    runs-on: ubuntu-22.04\n    steps:\n      - run: true\n", "job-unclassified"),
        # Textual decoys and disabled gates (P15-10): the required call is present as text but never runs.
        # Run 39634983581: the consumer verifier needs a candidate manifest, so the stale prefix-only call must not pass.
        _m("package consumer call without a candidate manifest", reh, "  package:\n", " --candidate-manifest \"$RUNNER_TEMP/candidate-manifest.json\"", "", "required-command-not-executed"),
        _m("package candidate manifest never written", reh, "  package:\n", "--write-candidate-manifest", "--no-manifest", "required-command-not-executed"),
        # Run 39641384657: --check-receipt refuses to qualify a receipt without an independent Git-tree repo.
        _m("source archive receipt check without a repo", reh, "  package:\n", " --source-sha \"$SOURCE_SHA\" --repo .\n", " --source-sha \"$SOURCE_SHA\"\n", "required-command-not-executed"),
        _m("comment instead of the judge call", "release-rehearsal.yml", "  judge:\n", JUDGE_CALL, "# " + JUDGE_CALL, "required-command-not-executed"),
        _m("echo instead of the judge call", "release-rehearsal.yml", "  judge:\n", JUDGE_CALL, "echo " + JUDGE_CALL, "required-command-not-executed"),
        ("dead if false branch", "release-rehearsal.yml", [("  judge:\n", JUDGE_CALL, "if false; then\n{I}  " + JUDGE_CALL + "\n{I}fi")], "required-command-not-executed"),
        ("dead constant comparison branch", "release-rehearsal.yml", [("  judge:\n", JUDGE_CALL, "if [[ 0 == 1 ]]; then\n{I}  " + JUDGE_CALL + "\n{I}fi")], "required-command-not-executed"),
        _m("failure swallowed with || true", "release-rehearsal.yml", "  judge:\n", JUDGE_CALL, JUDGE_CALL + " || true", "required-command-not-executed"),
        _m("guarded by a false && list", "release-rehearsal.yml", "  judge:\n", JUDGE_CALL, "false && " + JUDGE_CALL, "required-command-not-executed"),
        _m("errexit disabled before the call", "release-rehearsal.yml", "  judge:\n", JUDGE_CALL, "set +e\n{I}" + JUDGE_CALL, "required-command-not-executed"),
        _m("exit before the call", "release-rehearsal.yml", "  judge:\n", JUDGE_CALL, "exit 0\n{I}" + JUDGE_CALL, "required-command-not-executed"),
        _m("continue-on-error on the judge step", "release-rehearsal.yml", "  judge:\n", JUDGE_STEP, JUDGE_STEP + "        continue-on-error: true\n", "ignored-gate"),
        _m("rehearsal judge tag-existence refusal removed", reh, "  judge:\n", REHEARSAL_TAG_EXISTS_STEP, "",
           "rehearsal-tag-exists"),
        _m("step disabled with if false", "release-rehearsal.yml", "  judge:\n", JUDGE_STEP, JUDGE_STEP + "        if: ${{ false }}\n", "disabled-gate"),
        _m("judge job disabled with if false", "release-rehearsal.yml", "  judge:\n", "    runs-on: ubuntu-24.04\n", "    if: ${{ false }}\n    runs-on: ubuntu-24.04\n", "disabled-gate"),
        _m("trusted judge checkout loses full history", "release-rehearsal.yml", "  judge:\n",
           "          path: trusted-judge\n          fetch-depth: 0\n", "          path: trusted-judge\n", "judge-history-shallow"),
        _m("release-head judge call loses explicit git root", "release-rehearsal.yml", "  judge:\n",
           JUDGE_CALL, JUDGE_CALL.removesuffix(" --git-root trusted-judge"), "required-command-not-executed"),
        ("call moved to the wrong job", "release-rehearsal.yml", [
            ("  judge:\n", JUDGE_CALL, "true"),
            ("  package:\n", "# does not exist yet, so build the equivalent from the local-only tag and run the same checker.\n",
             "# does not exist yet, so build the equivalent from the local-only tag and run the same checker.\n{I}" + JUDGE_CALL + "\n")],
         "required-command-not-executed"),
        _m("fuzz verifier replaced by echo", "release-rehearsal.yml", "  fuzz:\n", "python3 -I tests/scripts/verify-v02-fuzz.py --verify build-asan",
           "echo python3 -I tests/scripts/verify-v02-fuzz.py --verify build-asan", "required-command-not-executed"),
        _m("release corpus claims verifier commented out", "release.yml", "  candidate-corpus:\n", "python3 -I tests/scripts/verify-cgb-corpus-claims.py",
           "# python3 -I tests/scripts/verify-cgb-corpus-claims.py", "required-command-not-executed"),
        _m("release corpus CTest failure no longer gated", "release.yml", "  candidate-corpus:\n", 'run: test "$FULL_CTEST_OUTCOME" = success',
           'run: echo "$FULL_CTEST_OUTCOME"', "ignored-gate"),
        _m("release hosted fuzz verifier loses its run identity", "release.yml", "  candidate-fuzz:\n", '--run-id "$run_id" --attempt "$attempt"',
           '--attempt "$attempt"', "required-command-not-executed"),
        # Fuzz reader binds the release commit without the moving checkout and bounds its wait (WR-04).
        _m("release fuzz reader compares HEAD with the source SHA", rel, "  candidate-fuzz:\n", FUZZ_TAG_CHECK,
           '[[ "$(git rev-parse HEAD)" == "$SOURCE_SHA" ]] || exit 1\n{I}' + FUZZ_TAG_CHECK, "fuzz-source-binding"),
        _m("release fuzz reader asserts ancestry of the source against HEAD", rel, "  candidate-fuzz:\n", FUZZ_TAG_CHECK,
           'git merge-base --is-ancestor "$SOURCE_SHA" HEAD || exit 1\n{I}' + FUZZ_TAG_CHECK, "fuzz-source-binding"),
        _m("release fuzz reader tag API check replaced by a no-op", rel, "  candidate-fuzz:\n", FUZZ_TAG_CHECK,
           "true || {", "required-command-not-executed"),
        _m("release fuzz reader job timeout below its worst-case wait", rel, "  candidate-fuzz:\n", "timeout-minutes: 147",
           "timeout-minutes: 120", "fuzz-wait-budget"),
        _m("release fuzz reader attempts budget deleted", rel, "  candidate-fuzz:\n", "      CI_RUN_WAIT_ATTEMPTS: 170\n", "", "fuzz-wait-budget"),
        _m("release fuzz reader elapsed-time deadline comparison deleted", rel, "  candidate-fuzz:\n",
           '            if [[ $((SECONDS - poll_start)) -ge "$CI_RUN_WAIT_DEADLINE_SECONDS" ]]; then break; fi\n', "", "fuzz-wait-budget"),
        _m("release fuzz reader deadline below attempts times interval", rel, "  candidate-fuzz:\n", "CI_RUN_WAIT_DEADLINE_SECONDS: 5100",
           "CI_RUN_WAIT_DEADLINE_SECONDS: 2400", "fuzz-wait-budget"),
        _m("release fuzz reader runs lookup loses its request timeout", rel, "  candidate-fuzz:\n",
           'runs=$(timeout "$CI_RUN_REQUEST_TIMEOUT_SECONDS" gh api', "runs=$(gh api", "fuzz-wait-budget"),
        _m("release fuzz reader hosted poll no longer takes the budget", rel, "  candidate-fuzz:\n",
           ' \\\n            --poll-seconds "$HOSTED_POLL_SECONDS"', "", "required-command-not-executed"),
        _m("rehearsal ctest step interpolates the run nonce into its run body", "release-rehearsal.yml",
           "Run the full CTest stream once", '${RUN_NONCE}.xml"', '${{ steps.corpus_run.outputs.run_nonce }}.xml"', "run-expression"),
        _m("release performance verifier skipped by if false", "release.yml", "  candidate-performance:\n",
           "      - name: Reuse the qualified rehearsal receipt of this exact tree, else measure the clean paired v0.1.0 baseline and exact-tag candidate\n",
           "      - name: Reuse the qualified rehearsal receipt of this exact tree, else measure the clean paired v0.1.0 baseline and exact-tag candidate\n        if: ${{ false }}\n", "disabled-gate"),
        _m("rehearsal dispatch restores ordinary timing approval input", reh, "  workflow_dispatch:\n", "permissions:\n",
           "    inputs:\n      performance_decision:\n        required: false\n        type: string\npermissions:\n", "performance-advisory-path"),
        *[_m(f"rehearsal {job} restores an ordinary timing decision", reh, f"  {job}:\n",
             "          bash tests/scripts/measure-release-baseline.sh --qualify-v02 --output build/v02-performance-receipt.json\n",
             "          bash tests/scripts/measure-release-baseline.sh --qualify-v02 --output build/v02-performance-receipt.json\n          python3 -I tests/scripts/verify-v02-performance.py --apply-decision --measurement m --decision d --output build/v02-performance-receipt.json\n",
             "performance-advisory-path") for job in ("performance", "aggregate")],
        *[_m(f"rehearsal {job} gains actions: write", reh, f"  {job}:\n", "      contents: read\n",
             "      contents: read\n      actions: write\n", "producer-write-authority")
          for job in ("performance", "aggregate")],
        *[_m(f"rehearsal {job} gains actions: read", reh, f"  {job}:\n", "      contents: read\n",
             "      contents: read\n      actions: read\n", "producer-permissions")
          for job in ("performance", "aggregate")],
        _m("rehearsal performance receipt retained only on success", reh, "  performance:\n", "        if: ${{ always() }}\n", "", "artifact-flow"),
        _m("release candidate performance route requires the advisory verifier", "release.yml", "  candidate-performance:\n",
           "python3 -I tests/scripts/verify-v02-performance.py --verify build/v02-performance-receipt.json",
           "true", "required-command-not-executed"),
        _m("release candidate performance route adds timing review approval", "release.yml", "  candidate-performance:\n",
           "bash tests/scripts/measure-release-baseline.sh --qualify-v02 --output build/v02-performance-receipt.json",
           "bash tests/scripts/measure-release-baseline.sh --qualify-v02 --output build/v02-performance-receipt.json\n            python3 -I tests/scripts/verify-v02-performance.py --apply-decision --measurement m --decision d --output build/v02-performance-receipt.json",
           "performance-advisory-path"),
        _m("rehearsal judge stops cross-checking the tree version", reh, "  judge:\n", '--derive-rehearsal-tag "$GITHUB_REF_NAME" --root subject',
           '--derive-rehearsal-tag "rehearsal/v0.2.0" --root subject', "required-command-not-executed"),
        _m("rehearsal corpus falls back to a fixed tag", reh, "  corpus:\n", '--derive-rehearsal-tag "$GITHUB_REF_NAME"',
           '--derive-rehearsal-tag "rehearsal/v0.2.0"', "required-command-not-executed"),
        _m("release reuses a rehearsal receipt without --verify-reuse", "release.yml", "  candidate-performance:\n",
           '--verify-reuse "$found" --tag-tree "$tag_tree"', '--verify "$found"', "performance-reuse-unbound"),
        _m("release reuse compares against the wrong tree", "release.yml", "  candidate-performance:\n",
           'tag_tree=$(git rev-parse "$SOURCE_SHA^{tree}")', 'tag_tree=$(git rev-parse "HEAD^{tree}")', "performance-reuse-unbound"),
        _m("release fetches the receipt from any branch", "release.yml", "  candidate-performance:\n",
           "runs?branch=rehearsal/$RELEASE_TAG&", "runs?branch=main&", "performance-reuse-unbound"),
        _m("release fetches the receipt of an unsuccessful run", "release.yml", "  candidate-performance:\n",
           "&status=success&", "&status=failure&", "performance-reuse-unbound"),
        _m("release picks the newest run without judging it", "release.yml", "  candidate-performance:\n",
           'if run_id=$(python3 -I "$RUNNER_TEMP/verify-release-source-proof.py" --select-performance-run "$RUNNER_TEMP/rehearsal-runs.json"',
           'if run_id=$(jq -r ".workflow_runs[0].id" "$RUNNER_TEMP/rehearsal-runs.json"; true',
           "performance-reuse-unbound"),
        _m("release judges the run with the tagged tree's copy", "release.yml", "  candidate-performance:\n",
           'if run_id=$(python3 -I "$RUNNER_TEMP/verify-release-source-proof.py"', "if run_id=$(python3 -I .github/scripts/verify-release-source-proof.py",
           "performance-reuse-unbound"),
        _m("release stops binding the run to the tag source", "release.yml", "  candidate-performance:\n",
           '--tag "$RELEASE_TAG" --source-sha "$SOURCE_SHA" --repo', '--tag "$RELEASE_TAG" --source-sha "$GITHUB_SHA" --repo',
           "performance-reuse-unbound"),
        _m("release downloads any rehearsal artifact of the run", "release.yml", "  candidate-performance:\n",
           '--name "$artifact"', "--pattern 'rehearsal-performance-*'", "performance-reuse-unbound"),
        _m("release skips the artifact binding", "release.yml", "  candidate-performance:\n",
           'if artifact=$(python3 -I "$RUNNER_TEMP/verify-release-source-proof.py" --select-performance-artifact',
           'if artifact=$(echo rehearsal-performance-x; true', "performance-reuse-unbound"),
        _m("release swallows a refused selection", "release.yml", "  candidate-performance:\n",
           '--selected-run "$RUNNER_TEMP/rehearsal-run.json"); then', '--selected-run "$RUNNER_TEMP/rehearsal-run.json" || true); then',
           "performance-reuse-unbound"),
        _m("release fetch step gains a write API call", "release.yml", "  candidate-performance:\n",
           'mkdir -p "$RUNNER_TEMP/rehearsal-performance"\n', 'mkdir -p "$RUNNER_TEMP/rehearsal-performance"\n          gh api -X POST "repos/$GITHUB_REPOSITORY/issues" -f title=x\n',
           "producer-write-command"),
        _m("release fetch step reads an unlisted API path", "release.yml", "  candidate-performance:\n",
           'mkdir -p "$RUNNER_TEMP/rehearsal-performance"\n', 'mkdir -p "$RUNNER_TEMP/rehearsal-performance"\n          gh api "repos/$GITHUB_REPOSITORY/issues?per_page=100" > x\n',
           "producer-write-command"),
        _m("release performance job gains actions: write", "release.yml", "  candidate-performance:\n", "      actions: read\n", "      actions: write\n",
           "producer-write-authority"),
        _m("release performance job gains contents: write", "release.yml", "  candidate-performance:\n", "      actions: read\n", "      actions: read\n      pull-requests: write\n",
           "producer-write-authority"),
        _m("release fetch step runs tagged code while holding the token", "release.yml", "  candidate-performance:\n",
           'mkdir -p "$RUNNER_TEMP/rehearsal-performance"\n', 'mkdir -p "$RUNNER_TEMP/rehearsal-performance"\n          bash tests/scripts/measure-release-baseline.sh\n', "producer-token"),
        _m("release attacher upload commented out", "release.yml", "  attach-v02-evidence:\n", 'gh release upload "$RELEASE_TAG" "$1/$2"',
           '# gh release upload "$RELEASE_TAG" "$1/$2"', "required-command-not-executed"),
        _m("release manifest judge call replaced by echo", "release.yml", "  candidate-platform-manifest:\n", 'bash trusted/.github/scripts/verify-release-gates.sh --check-v02-evidence',
           'echo bash trusted/.github/scripts/verify-release-gates.sh --check-v02-evidence', "required-command-not-executed"),
        _m("release manifest judge taken from the subject checkout", "release.yml", "  candidate-platform-manifest:\n", 'bash trusted/.github/scripts/verify-release-gates.sh --check-v02-evidence',
           'bash .github/scripts/verify-release-gates.sh --check-v02-evidence', "subject-judge-execution"),
        _m("release manifest trusted checkout points at the tag", "release.yml", "  candidate-platform-manifest:\n", "          ref: ${{ github.sha }}\n          path: trusted",
           "          ref: ${{ env.SOURCE_SHA }}\n          path: trusted", "judge-trust"),
        _m("release publisher final gate taken from the subject checkout", "release.yml", "  publish-qualified-release:\n", 'bash trusted/.github/scripts/verify-release-gates.sh --check-draft-final',
           'bash .github/scripts/verify-release-gates.sh --check-draft-final', "subject-judge-execution"),
        _m("release publisher published-asset verifier taken from the subject checkout", "release.yml", "  publish-qualified-release:\n", "python3 -I trusted/.github/scripts/verify-published-release-assets.py",
           "python3 .github/scripts/verify-published-release-assets.py", "subject-judge-execution"),
        ("release publication runs before the final downloaded-byte gate", "release.yml", [
            ("  publish-qualified-release:\n", 'bash trusted/.github/scripts/verify-release-gates.sh --check-draft-final "$RELEASE_ID" "$RELEASE_TAG" "$SOURCE_SHA"', "true"),
            ("  publish-qualified-release:\n", 'echo "Published the exact qualified release', 'bash trusted/.github/scripts/verify-release-gates.sh --check-draft-final "$RELEASE_ID" "$RELEASE_TAG" "$SOURCE_SHA"\n{I}echo "Published the exact qualified release')],
         "publication-order"),
        _m("release publisher does not wait for the manifest judge", "release.yml", "  publish-qualified-release:\n", "candidate-windows, candidate-fuzz, candidate-platform-manifest]",
           "candidate-windows, candidate-fuzz]", "workflow-dependency"),
        _m("required-native stops waiting for the sanitizer lane", "ci.yml", "  required-native:\n", "      - linux-sanitizers\n", "", "workflow-dependency"),
        _m("required-native stops waiting for the sanitizer test lane", "ci.yml", "  required-native:\n", "      - linux-sanitizers-tests\n", "",
           "workflow-dependency"),
        _m("required-native ignores the sanitizer test lane result", "ci.yml", "  required-native:\n",
           "          LINUX_SANITIZER_TESTS: ${{ needs.linux-sanitizers-tests.result }}\n", "", "workflow-dependency"),
        _m("sanitizer test lane drops its inventory check", "ci.yml", "  linux-sanitizers-tests:\n",
           "          bash .github/scripts/verify-test-inventory.sh build-asan/ctest.xml build-asan/expected-shard.txt\n", "", "required-command-not-executed"),
        _m("required-native stops waiting for the sanitizer acceptance shard", "ci.yml", "  required-native:\n",
           "      - linux-sanitizers-acceptance\n", "", "workflow-dependency"),
        _m("sanitizer shards stop being complementary", "ci.yml", "  linux-sanitizers-acceptance:\n",
           f"-R {_ASAN_ACCEPTANCE}", "-R '^acceptance_libbet'", "required-command-not-executed"),
        _m("docs self-tests job skips when the need is unknown", "ci.yml", "  linux-docs-controls:\n",
           "needs.changes.outputs.docs_controls != 'false'", "needs.changes.outputs.docs_controls == 'true'", "docs-lane"),
        _m("docs self-tests job drops one half", "ci.yml", "  linux-docs-controls:\n",
           "half: [even, odd]", "half: [even]", "docs-lane"),
        _m("changes job stops checking its path filter", "ci.yml", "  changes:\n",
           "python3 -I .github/scripts/classify-changes.py --check-docs-inputs", "true", "required-command-not-executed"),
        _m("docs self-tests job drops its inventory check", "ci.yml", "  linux-docs-controls:\n",
           "          bash .github/scripts/verify-test-inventory.sh build/docs-controls.xml build/expected-docs.txt\n", "",
           "required-command-not-executed"),
        _m("floor lane excludes more than the docs self-tests", "ci.yml", "  cmake-floor-3-25-3:\n",
           f"GBB_CTEST_EXCLUDE: {CI_DOCS_ALL}", "GBB_CTEST_EXCLUDE: '^v02_'", "docs-lane"),
        _m("docs classification defaults to skip", "ci.yml", "  changes:\n",
           "docs_controls=true\n", "docs_controls=false\n", "classifier-source"),
        _m("required-native stops waiting for the docs self-tests", "ci.yml", "  required-native:\n",
           "      - linux-docs-controls\n", "", "workflow-dependency"),
        _m("required-native ignores the docs self-test need", "ci.yml", "  required-native:\n",
           "          DOCS_CONTROLS_NEEDED: ${{ needs.changes.outputs.docs_controls }}\n", "", "workflow-dependency"),
        _m("sanitizer acceptance shard checks the whole inventory instead of its slice", "ci.yml", "  linux-sanitizers-acceptance:\n",
           f"          {_ASAN_ACCEPTANCE_EXPECTED}\n",
           "          cp tests/expected-tests.txt build-asan/expected-shard.txt\n",
           "required-command-not-executed"),
        _m("sanitizer acceptance shard keeps the full stall replay", "ci.yml", "  linux-sanitizers-acceptance:\n",
           " -E '^acceptance_stall_diagnosis(_replay_[12])?$'", "", "required-command-not-executed"),
        _m("sanitizer acceptance shard excludes the bounded stall replay", "ci.yml", "  linux-sanitizers-acceptance:\n",
           "'^acceptance_stall_diagnosis(_replay_[12])?$' -LE python-only --output-on-failure",
           "'^acceptance_stall_' -LE python-only --output-on-failure",
           "required-command-not-executed"),
        # Shared unprivileged producer contract (P15-15).
        _m("rehearsal corpus re-inlines the local tag setup", "release-rehearsal.yml", "  corpus:\n", _REHEARSAL_TAG_LINE,
           'git tag -f "$REHEARSAL_TAG" "$GITHUB_SHA"', "duplicate-rehearsal-setup"),
        _m("rehearsal tag setup receives a mismatched source", "release-rehearsal.yml", "  package:\n", '--source-sha "$GITHUB_SHA"',
           '--source-sha "$GITHUB_REF"', "required-command-not-executed"),
        _m("rehearsal tag setup loses its local-only flag", "release-rehearsal.yml", "  package:\n", '"$REHEARSAL_TAG" --local-tag', '"$REHEARSAL_TAG"',
           "required-command-not-executed"),
        _m("rehearsal aggregate judge root is not explicit", "release-rehearsal.yml", "  aggregate:\n", " --judge . --subject .", " --subject .",
           "required-command-not-executed"),
        _m("rehearsal aggregate evidence collection replaced by echo", "release-rehearsal.yml", "  aggregate:\n",
           "bash .github/scripts/produce-release-evidence.sh collect", "echo bash .github/scripts/produce-release-evidence.sh collect",
           "required-command-not-executed"),
        _m("release corpus drops the shared subject check", "release.yml", "  candidate-corpus:\n", "bash .github/scripts/produce-release-evidence.sh verify-subject",
           "true bash .github/scripts/produce-release-evidence.sh verify-subject", "required-command-not-executed"),
        _m("release performance subject check source mismatch", "release.yml", "  candidate-performance:\n", '--source-sha "$SOURCE_SHA"',
           '--source-sha "$RELEASE_TAG"', "required-command-not-executed"),
        ("producer script publishes with gh", "script", [("", "cmd_corpus_build() {\n", "cmd_corpus_build() {\n  gh release upload v0.0.0 x\n")],
         "producer-write-command"),
        ("producer script pushes the rehearsal tag", "script", [("", 'git -C "$subject" tag -f', 'git -C "$subject" push origin tag -f')],
         "producer-write-command"),
        ("producer script reads the job token", "script", [("", "set -euo pipefail\n", "set -euo pipefail\ntoken=$GH_TOKEN\n")],
         "producer-token"),
        ("producer script is not fail-fast", "script", [("", "set -euo pipefail\n", "set -u\n")], "producer-script-failfast"),
        ("producer script loses its source-binding check", "script", [("", 'same_commit "$head" "$source_sha"', 'true same_commit "$head" "$source_sha"')],
         "required-command-not-executed"),
        # Retry recovery is decided from live state before any retry write (P15-09).
        _m("release publisher recovery decision replaced by echo", "release.yml", "  publish-qualified-release:\n",
           "bash trusted/.github/scripts/verify-release-gates.sh --check-recovery", "echo bash trusted/.github/scripts/verify-release-gates.sh --check-recovery",
           "required-command-not-executed"),
        _m("release publisher recovery taken from the subject checkout", "release.yml", "  publish-qualified-release:\n",
           "bash trusted/.github/scripts/verify-release-gates.sh --check-recovery", "bash .github/scripts/verify-release-gates.sh --check-recovery",
           "subject-judge-execution"),
        _m("release publisher recovery loses the run attempt", "release.yml", "  publish-qualified-release:\n",
           ' "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" full >', ' "$GITHUB_RUN_ID" full >', "required-command-not-executed"),
        _m("release publisher recovery swallows its failure", "release.yml", "  publish-qualified-release:\n",
           '"$GITHUB_RUN_ATTEMPT" full > "$RUNNER_TEMP/recovery-decision.txt"', '"$GITHUB_RUN_ATTEMPT" full > "$RUNNER_TEMP/recovery-decision.txt" || true',
           "required-command-not-executed"),
        ("release publisher inventory is built after the recovery decision", "release.yml", [
            ("  publish-qualified-release:\n", _PUBLISH_INVENTORY, "true"),
            ("  publish-qualified-release:\n", '> "$RUNNER_TEMP/recovery-decision.txt"', '> "$RUNNER_TEMP/recovery-decision.txt"\n{I}' + _PUBLISH_INVENTORY)],
         "recovery-order"),
        _m("release publisher published-asset readback removed", "release.yml", "  publish-qualified-release:\n",
           'python3 -I trusted/.github/scripts/verify-published-release-assets.py "$assets" build/release-final/api-assets.json',
           'true "$assets" build/release-final/api-assets.json', "required-command-not-executed"),
        _m("release attacher recovery decision replaced by echo", "release.yml", "  attach-v02-evidence:\n",
           "bash trusted/.github/scripts/verify-release-gates.sh --check-recovery", "echo bash trusted/.github/scripts/verify-release-gates.sh --check-recovery",
           "required-command-not-executed"),
        _m("release attacher recovery loses the subset scope", "release.yml", "  attach-v02-evidence:\n",
           ' "$GITHUB_RUN_ATTEMPT" subset >', ' "$GITHUB_RUN_ATTEMPT" >', "required-command-not-executed"),
        ("release attacher uploads evidence before it decides recovery", "release.yml", [
            ("  attach-v02-evidence:\n", _ATTACH_INVENTORY, "true"),
            ("  attach-v02-evidence:\n", '> "$RUNNER_TEMP/recovery-decision.txt"', '> "$RUNNER_TEMP/recovery-decision.txt"\n{I}' + _ATTACH_INVENTORY)],
         "recovery-order"),
        _m("release attacher recovery judge checkout points at the tag", "release.yml", "  attach-v02-evidence:\n", "          ref: ${{ github.sha }}\n          path: trusted",
           "          ref: ${{ env.SOURCE_SHA }}\n          path: trusted", "judge-trust"),
        # Bounded artifact downloads (P15-13).
        _m("release candidate downloads the source archive with curl", "release.yml", "  candidate:\n", "python3 -I \"$RUNNER_TEMP/download-release-artifact.py\"",
           "curl --fail --output \"$archive\" # ", "unbounded-download"),
        _m("release candidate download loses its byte cap", "release.yml", "  candidate:\n", " --max-bytes 1073741824 --total-timeout 600", " --total-timeout 600",
           "required-command-not-executed"),
        _m("release candidate download helper replaced by echo", "release.yml", "  candidate:\n", 'python3 -I "$RUNNER_TEMP/download-release-artifact.py"',
           'echo python3 -I "$RUNNER_TEMP/download-release-artifact.py"', "required-command-not-executed"),
        _m("release manifest download loses its time bound", "release.yml", "  candidate-platform-manifest:\n", " --max-bytes 1073741824 --total-timeout 600",
           " --max-bytes 1073741824", "required-command-not-executed"),
        _m("release manifest download helper taken from the subject checkout", "release.yml", "  candidate-platform-manifest:\n",
           "python3 -I trusted/.github/scripts/download-release-artifact.py", "python3 -I .github/scripts/download-release-artifact.py", "subject-judge-execution"),
        _m("release manifest downloads with wget", "release.yml", "  candidate-platform-manifest:\n",
           'python3 -I trusted/.github/scripts/download-release-artifact.py "https://github.com/$GH_REPO/archive/refs/tags/$RELEASE_TAG.tar.gz" "$RUNNER_TEMP/source-archive.tar.gz" --max-bytes 1073741824 --total-timeout 600',
           'wget -O "$RUNNER_TEMP/source-archive.tar.gz" "https://github.com/$GH_REPO/archive/refs/tags/$RELEASE_TAG.tar.gz"', "unbounded-download"),
        _m("windows downloaded consumer behavior no longer verified", "release.yml", "  candidate-windows:\n", "-P cmake/VerifyInstalledPackage.cmake",
           "-P cmake/Renamed.cmake", "required-command-not-executed"),
        _m("macos downloaded player smoke commented out", "release.yml", "  candidate-macos:\n",
           'GBB_VERIFIED_OUTPUT_DIR="$RUNNER_TEMP/release-player-downloaded" bash',
           '# GBB_VERIFIED_OUTPUT_DIR="$RUNNER_TEMP/release-player-downloaded" bash', "required-command-not-executed"),
        # Residual write jobs: no persisted credential, no job-wide token, trusted verifier overlay (WR-01).
        _m("windows residual checkout persists credentials", rel, "  candidate-windows:\n", "persist-credentials: false",
           "persist-credentials: true", "checkout-credentials"),
        _m("windows residual job env holds the write token", rel, "  candidate-windows:\n", "    env:\n",
           "    env:\n      GH_TOKEN: ${{ github.token }}\n", "token-scope"),
        _m("windows residual build step holds the write token", rel, "  candidate-windows:\n",
           "      - name: Build and package Windows x64 core once\n        if: env.REUSE_WINDOWS_CANDIDATE != 'true'\n",
           "      - name: Build and package Windows x64 core once\n        if: env.REUSE_WINDOWS_CANDIDATE != 'true'\n        env:\n          GH_TOKEN: ${{ github.token }}\n",
           "token-subject-execution"),
        _m("windows residual trusted verifier overlay removed", rel, "  candidate-windows:\n",
           'git show "${GITHUB_SHA}:tests/scripts/verify-release-candidate.sh" > tests/scripts/verify-release-candidate.sh',
           "true", "trusted-verifier-overlay"),
        ("windows residual overlay runs only in the step that first uses the verifier", rel, [
            ("  candidate-windows:\n", 'git show "${GITHUB_SHA}:tests/scripts/verify-release-candidate.sh" > tests/scripts/verify-release-candidate.sh', "true"),
            ("  candidate-windows:\n", 'git show "${GITHUB_SHA}:tests/scripts/verify-v02-consumers.py" > tests/scripts/verify-v02-consumers.py', "true"),
            ("  candidate-windows:\n", "bash tests/scripts/verify-release-candidate.sh --extract",
             'git show "${GITHUB_SHA}:tests/scripts/verify-release-candidate.sh" > tests/scripts/verify-release-candidate.sh\n{I}git show "${GITHUB_SHA}:tests/scripts/verify-v02-consumers.py" > tests/scripts/verify-v02-consumers.py\n{I}bash tests/scripts/verify-release-candidate.sh --extract')],
         "trusted-verifier-overlay"),
        _m("candidate residual checkout persists credentials", rel, "  candidate:\n", "persist-credentials: false",
           "persist-credentials: true", "checkout-credentials"),
        _m("candidate residual job env holds the write token", rel, "  candidate:\n", "    env:\n",
           "    env:\n      GH_TOKEN: ${{ github.token }}\n", "token-scope"),
        _m("candidate residual cache-free build step holds the write token", rel, "  candidate:\n",
           "      - name: Configure and build cache-free release core\n        if: env.CANDIDATE_REUSED != 'true'\n        env:\n",
           "      - name: Configure and build cache-free release core\n        if: env.CANDIDATE_REUSED != 'true'\n        env:\n          GH_TOKEN: ${{ github.token }}\n",
           "token-subject-execution"),
        _m("candidate residual tokened step runs the consumer verifier", rel, "  candidate:\n",
           "      - name: Prove downloaded relocated C and C++ consumer behavior\n        env:\n",
           "      - name: Prove downloaded relocated C and C++ consumer behavior\n        env:\n          GH_TOKEN: ${{ github.token }}\n",
           "token-subject-execution"),
        _m("candidate residual trusted verifier overlay removed", rel, "  candidate:\n",
           'git show "${GITHUB_SHA}:tests/scripts/verify-v02-source-archive.py" > tests/scripts/verify-v02-source-archive.py',
           "true", "trusted-verifier-overlay"),
        _m("candidate residual overlay omits the consumer verifier", rel, "  candidate:\n",
           'git show "${GITHUB_SHA}:tests/scripts/verify-v02-consumers.py" > tests/scripts/verify-v02-consumers.py',
           "true", "trusted-verifier-overlay"),
        _m("macos residual checkout persists credentials", rel, "  candidate-macos:\n", "persist-credentials: false",
           "persist-credentials: true", "checkout-credentials"),
        _m("macos residual job env holds the write token", rel, "  candidate-macos:\n", "    env:\n",
           "    env:\n      GH_TOKEN: ${{ github.token }}\n", "token-scope"),
        _m("macos residual smoke step holds the write token", rel, "  candidate-macos:\n",
           "      - name: Smoke the downloaded player archive and relocated C/C++ consumers\n",
           "      - name: Smoke the downloaded player archive and relocated C/C++ consumers\n        env:\n          GH_TOKEN: ${{ github.token }}\n",
           "token-subject-execution"),
        _m("macos residual trusted verifier overlay removed", rel, "  candidate-macos:\n",
           'git show "${GITHUB_SHA}:tests/scripts/verify-release-candidate.sh" > tests/scripts/verify-release-candidate.sh',
           "true", "trusted-verifier-overlay"),
        _m("macos residual overlay omits only the consumer verifier", rel, "  candidate-macos:\n",
           'git show "${GITHUB_SHA}:tests/scripts/verify-v02-consumers.py" > tests/scripts/verify-v02-consumers.py',
           "true", "trusted-verifier-overlay"),
        _m("platform manifest exempt job gains a token step running tagged scripts", rel, "  candidate-platform-manifest:\n",
           "    steps:\n", "    steps:\n      - name: Run a tagged script\n        run: python3 -I tests/scripts/verify-v02-consumers.py\n",
           "token-subject-execution"),
        # The tokened-step command judge (GR-WR-03a): every head, nested ones included, in the five residual-role jobs.
        *_token_step_mutations(),
        # Overlay first use is matched by basename and read fail-closed up to the last overlay step (GR-WR-03b); the
        # inserted lines sit in untokened steps, so only the overlay rule can refuse them.
        _m("candidate verifier called through cd and a bare file name before the overlay", rel, "Load trusted control-plane receipt verifier",
           "set -euo pipefail", "set -euo pipefail\n{I}cd tests/scripts && bash verify-release-candidate.sh", "trusted-verifier-overlay"),
        _m("candidate verifier called through a variable directory before the overlay", rel, "Load trusted control-plane receipt verifier",
           "set -euo pipefail", 'set -euo pipefail\n{I}bash "$SCRIPTS/verify-release-candidate.sh"', "trusted-verifier-overlay"),
        _m("windows verifier hidden behind an unreadable (( )) line before the overlay", rel, "Verify checked out source version",
           "set -euo pipefail", "set -euo pipefail\n{I}(( 1 ))\n{I}bash tests/scripts/verify-release-candidate.sh --extract build/x build/y", "trusted-verifier-overlay"),
        _m("windows verifier hidden in a bare subshell before the overlay", rel, "Verify checked out source version",
           "set -euo pipefail", "set -euo pipefail\n{I}( bash tests/scripts/verify-release-candidate.sh --extract build/x build/y )", "trusted-verifier-overlay"),
        # Guard expressions are compared exactly after normalisation (GR-WR-03c).
        _m("macOS build reuse guard weakened with || true", rel, "Build and package macOS arm64 core once",
           "if: env.REUSE_MACOS_CANDIDATE != 'true'\n", "if: env.REUSE_MACOS_CANDIDATE != 'true' || true\n", "release-presence"),
        _m("candidate job guard rewritten as always() || ...", rel, "  candidate:\n",
           "if: ${{ always() && ((inputs.retry == true) || (needs.release.result == 'success' && needs.release.outputs.release_created == 'true')) }}",
           "if: ${{ always() || needs.release.outputs.release_created == 'true' }}", "release-presence"),
        _m("platform manifest checkout persists credentials", rel, "  candidate-platform-manifest:\n", "persist-credentials: false",
           "persist-credentials: true", "checkout-credentials"),
        _m("release source-version comparison interpolates a step output into its run body", "release.yml",
           "Configure and build cache-free release core", '"$RELEASE_VERSION_OUT" ]]', '"${{ steps.identity.outputs.version }}" ]]', "run-expression"),
        _m("release ctest step interpolates the run nonce into its run body", "release.yml",
           "Run the full CTest stream once", '${RUN_NONCE}.xml"', '${{ steps.corpus_run.outputs.run_nonce }}.xml"', "run-expression"),
        _m("ci native-linux checkout persists credentials", "ci.yml", "  native-linux:\n",
           "          persist-credentials: false\n", "", "checkout-credentials"),
        _m("preview installed-package-smoke checkout persists credentials", "preview.yml", "  installed-package-smoke-linux-x64:\n",
           "          persist-credentials: false\n", "", "checkout-credentials"),
        _m('publisher stops needing the platform tests', 'release.yml', '  publish-qualified-release:\n',
           'platform-tests, platform-preview, ', 'platform-preview, ', 'platform-lane'),
        _m('publisher accepts a skipped platform test run', 'release.yml', '  publish-qualified-release:\n',
           "needs.platform-tests.result == 'success' && ", '', 'platform-lane'),
        _m('publisher ignores the platform test verdict', 'release.yml', '  publish-qualified-release:\n',
           "needs.platform-tests.outputs.platform_verdict == 'pass' && ", '', 'platform-lane'),
        _m('publisher ignores the Mac package verdict', 'release.yml', '  publish-qualified-release:\n',
           "needs.platform-preview.outputs.platform_verdict == 'pass' && ", '', 'platform-lane'),
        _m('release platform call turns platforms off', 'release.yml', '  platform-tests:\n',
           'platform_only: true', 'platform_only: false', 'platform-lane'),
        _m('release platform call qualifies another source', 'release.yml', '  platform-tests:\n',
           'source_sha: ${{ inputs.retry && inputs.source_sha || needs.release.outputs.sha }}', 'source_sha: ${{ github.sha }}', 'platform-lane'),
        _m('platform verdict stops waiting for Windows', 'ci.yml', '  platform-result:\n',
           '      - native-windows\n', '', 'platform-lane'),
        _m('platform verdict ignores the macOS result', 'ci.yml', '  platform-result:\n',
           '          NATIVE_MACOS: ${{ needs.native-macos.result }}\n', '', 'platform-lane'),
        _m('platform verdict is skipped instead of failing', 'ci.yml', '  platform-result:\n',
           'always() && inputs.platform_only', 'inputs.platform_only', 'platform-lane'),
        _m('platform judge is replaced', 'ci.yml', '  platform-result:\n',
           'python3 -I .github/scripts/check-required-native.py --platform', 'true', 'required-command-not-executed'),
        _m('Mac package smoke runs on pull requests', 'preview.yml', '  installed-package-smoke-macos-arm64:\n',
           'if: ${{ inputs.platform_only }}', 'if: always()', 'platform-lane'),
        _m('nightly platform lane skips a changed main', 'platform-nightly.yml', '  changed:\n',
           '"$last" == "$GITHUB_SHA"', '"$last" != "$GITHUB_SHA"', 'platform-lane'),
        _m('nightly platform call is disabled', 'platform-nightly.yml', '  platform-preview:\n',
           "needs.changed.outputs.run == 'true'", "needs.changed.outputs.run == 'never'", 'platform-lane'),
        _m('nightly platform failure goes unreported', 'platform-nightly.yml', '  report-red:\n',
           'if: ${{ failure() }}', 'if: ${{ cancelled() }}', 'platform-lane'),
        _m("native macOS runs on pull requests", "ci.yml", "  native-macos:\n",
           "if: ${{ inputs.platform_only }}", "if: ${{ github.event_name == 'pull_request' }}", "planning-lane-condition"),
        _m("ci campaign status no longer asserted", "ci.yml", "  linux-sanitizers:\n", 'test "$verify_status" -eq 0', 'echo test "$verify_status" -eq 0', "required-command-not-executed"),
        _m("ci campaign verifier removed", "ci.yml", "  linux-sanitizers:\n", "python3 -I tests/scripts/verify-v02-fuzz.py --verify build-asan/v02-fuzz-receipt.json\n            verify_status=$?",
           "true\n            verify_status=$?", "required-command-not-executed"),
        # Release-candidate wiring formerly pinned as text in verify-release-candidate.sh (WR-06, W6-03..W6-11).
        _m("W6-03 release-please action unpinned", rel, "", "googleapis/release-please-action@45996ed1f6d02564a971a2fa1b5860e934307cf7",
           "googleapis/release-please-action@v5", "workflow-unpinned-action"),
        _m("W6-04 candidate drops gh pr checks", rel, "  candidate:\n", 'required=$(gh pr checks "$pr_number" --required --json name,bucket)',
           "required='[]'", "release-presence"),
        _m("W6-04b candidate drops the tag-to-source comparison input", rel, "  candidate:\n", 'api_commit=$(gh api "repos/$GH_REPO/commits/$RELEASE_TAG" --jq \'.sha\')',
           "api_commit=$SOURCE_SHA", "release-presence"),
        _m("W6-04c candidate drops the merged-PR lookup", rel, "  candidate:\n", 'prs=$(gh api "repos/$GH_REPO/commits/$SOURCE_SHA/pulls")',
           "prs='[]'", "release-presence"),
        _m("candidate skips the exact-source active version-window check", rel, "  candidate:\n",
           VERSION_WINDOW_SOURCE_CALL, "true", "required-command-not-executed"),
        _m("W6-04d candidate stops requiring release_created", rel, "  candidate:\n", " && needs.release.outputs.release_created == 'true'",
           "", "release-presence"),
        _m("W6-04e candidate loses its retry input", rel, "  candidate:\n", "      RETRY: ${{ inputs.retry }}\n", "", "release-presence"),
        _m("D126 ci native-macos runner pin changed", "ci.yml", "  native-macos:\n", "runs-on: macos-15", "runs-on: macos-14", "runner-image"),
        _m("D126 ci macos-player-package runner pin changed", "ci.yml", "  macos-player-package:\n", "runs-on: macos-15", "runs-on: macos-14", "runner-image"),
        _m("D126 preview installed-package Mac runner pin changed", "preview.yml", "  installed-package-smoke-macos-arm64:\n",
           "runs-on: macos-15", "runs-on: macos-14", "runner-image"),
        _m("D126 preview player-package Mac runner pin changed", "ci.yml", "  player-package-smoke-macos:\n",
           "runs-on: macos-15", "runs-on: macos-14", "runner-image"),
        _m("D126 macOS runner pin contains surrounding whitespace", "ci.yml", "  native-macos:\n",
           "runs-on: macos-15", "runs-on: ' macos-15 '", "runner-image"),
        _m("D126 macOS runner pin is a list instead of one scalar", "ci.yml", "  native-macos:\n",
           "runs-on: macos-15", "runs-on: [macos-15]", "runner-image"),
        _m("D126 macOS runner pin is an expression instead of one scalar", "ci.yml", "  native-macos:\n",
           "runs-on: macos-15", "runs-on: ${{ vars.MACOS_RUNNER }}", "runner-image"),
        _m("W6-05a candidate-macos runner changed", rel, "  candidate-macos:\n", "runs-on: macos-15", "runs-on: macos-14", "runner-image"),
        _m("D126 release macOS build receipt runner drifted", rel, f"name: {RELEASE_MACOS_BUILD_STEP}\n",
           '"runner": "macos-15"', '"runner": "macos-14"', "runner-image"),
        ("D126 stale receipt runner is not hidden by an expected-value comment decoy", rel, [
            (f"name: {RELEASE_MACOS_BUILD_STEP}\n", '"runner": "macos-15"', '"runner": "macos-14"'),
            (f"name: {RELEASE_MACOS_BUILD_STEP}\n", "import json, os, pathlib, platform, subprocess\n",
             'import json, os, pathlib, platform, subprocess\n{I}# decoy: "schema_version": 1, "platform": "macos-arm64", "runner": "macos-15",\n'),
        ], "runner-image"),
        ("D126 duplicate receipt runner key cannot override the pinned value", rel, [
            (f"name: {RELEASE_MACOS_BUILD_STEP}\n", '"runner": "macos-15",',
             '"runner": "macos-15",\n{I}"runner": "macos-14",'),
        ], "runner-image"),
        ("D126 receipt producer cannot rebind json.dumps before writing", rel, [
            (f"name: {RELEASE_MACOS_BUILD_STEP}\n", "import json, os, pathlib, platform, subprocess\n",
             "import json, os, pathlib, platform, subprocess\n{I}json.dumps = lambda *_args, **_kwargs: '{\"schema_version\":1,\"platform\":\"macos-arm64\",\"runner\":\"macos-14\"}'\n"),
        ], "runner-image"),
        _m("W6-05b candidate-windows runner changed", rel, "  candidate-windows:\n", "runs-on: windows-2022", "runs-on: windows-latest", "runner-image"),
        _m("W6-06 windows archive name changed in the extract call", rel, "  candidate-windows:\n",
           "bash tests/scripts/verify-release-candidate.sh --extract build/downloaded/gabbaboy-core-windows-x64.tar.gz",
           "bash tests/scripts/verify-release-candidate.sh --extract build/downloaded/gabbaboy-core-windows-arm64.tar.gz", "required-command-not-executed"),
        _m("W6-07 platform manifest name changed", rel, "  candidate-platform-manifest:\n",
           'gh release upload "$RELEASE_TAG" build/candidate-platform-manifest.json', 'gh release upload "$RELEASE_TAG" build/candidate-renamed-manifest.json',
           "release-presence"),
        _m("W6-07b macOS preview archive name changed in the player download", rel, "  candidate-macos:\n",
           'gh release download "$RELEASE_TAG" --repo "$GH_REPO" --pattern gabbaboy-preview-macos-arm64.tar.gz',
           'gh release download "$RELEASE_TAG" --repo "$GH_REPO" --pattern gabbaboy-preview-renamed.tar.gz', "release-presence"),
        _m("W6-08 verify-package call neutered", rel, "  candidate-macos:\n",
           "bash tests/scripts/verify-phase3-player.sh --verify-package build/downloaded-player",
           "bash tests/scripts/verify-phase3-player.sh --help build/downloaded-player", "required-command-not-executed"),
        _m("W6-09 windows generator changed", rel, "  candidate-windows:\n", '-G "Visual Studio 17 2022"', '-G "Ninja"', "release-presence"),
        _m("W6-11a macOS build step loses its reuse guard", rel, "  candidate-macos:\n",
           "      - name: Build and package macOS arm64 core once\n        if: env.REUSE_MACOS_CANDIDATE != 'true'\n",
           "      - name: Build and package macOS arm64 core once\n", "release-presence"),
        _m("W6-11b windows refusal message removed", rel, "  candidate-windows:\n",
           'echo "Draft contains a partial Windows candidate asset set; refusing to rebuild or replace bytes." >&2',
           'echo "Draft contains a partial Windows candidate asset set; continuing." >&2', "release-presence"),
        # Release-candidate wiring formerly pinned as text in verify-release-candidate.sh (WR-06, W6-12..W6-19).
        _m("W6-12 windows no longer needs macOS", rel, "  candidate-windows:\n", "needs: [release, candidate-macos]", "needs: [release]", "workflow-dependency"),
        _m("W6-14 release gains pull_request_target", rel, "", "  workflow_call:\n", "  pull_request_target:\n    branches: [main]\n  workflow_call:\n", "workflow-trigger"),
        ("W6-15 final gate moved after publish", rel, [
            ("  publish-qualified-release:\n", 'bash trusted/.github/scripts/verify-release-gates.sh --check-draft-final "$RELEASE_ID" "$RELEASE_TAG" "$SOURCE_SHA"', "true"),
            ("  publish-qualified-release:\n", 'gh release edit "$RELEASE_TAG" --repo "$GH_REPO" --draft=false --verify-tag',
             'gh release edit "$RELEASE_TAG" --repo "$GH_REPO" --draft=false --verify-tag\n{I}bash trusted/.github/scripts/verify-release-gates.sh --check-draft-final "$RELEASE_ID" "$RELEASE_TAG" "$SOURCE_SHA"')],
         "publication-order"),
        _m("W6-16 published asset verifier neutered", rel, "  publish-qualified-release:\n",
           'python3 -I trusted/.github/scripts/verify-published-release-assets.py "$assets" build/release-final/api-assets.json',
           'python3 -I trusted/.github/scripts/verify-published-release-assets.py --help "$assets" build/release-final/api-assets.json',
           "required-command-not-executed"),
        _m("W6-19 entrypoint stops calling release.yml", "release-please.yml", "", "uses: ./.github/workflows/release.yml",
           "uses: ./.github/workflows/release-renamed.yml", "release-entrypoint"),
        # RM-030 (17-11): the nightly gate and the owner-approval gate are called by the real paths, in order, from the trusted revision.
        _m("G17-01 workflow stops calling the nightly gate", rel, "  publish-qualified-release:\n",
           "run: bash trusted/.github/scripts/release-evidence-lifecycle.sh nightly-gate", "run: true", "lifecycle-wiring"),
        _m("G17-02 nightly gate replaced by echo", "lifecycle", "# BEGIN nightly-gate\n",
           "python3 -I trusted/tests/scripts/verify-release-gates.py --nightly-gate", "echo python3 -I trusted/tests/scripts/verify-release-gates.py --nightly-gate",
           "required-command-not-executed"),
        _m("G17-03 nightly gate taken from the tagged checkout", "lifecycle", "# BEGIN nightly-gate\n",
           "python3 -I trusted/tests/scripts/verify-release-gates.py --nightly-gate", "python3 -I tests/scripts/verify-release-gates.py --nightly-gate",
           "token-subject-execution"),
        _m("G17-04 nightly gate failure swallowed", "lifecycle", "# BEGIN nightly-gate\n",
           '--output "$RUNNER_TEMP/nightly-gate-receipt.json"\n', '--output "$RUNNER_TEMP/nightly-gate-receipt.json" || true\n',
           "required-command-not-executed"),
        _m("G17-05 nightly gate loses the tagged-source binding", "lifecycle", "# BEGIN nightly-gate\n",
           ' --rev "$SOURCE_SHA" --branch', ' --branch', "required-command-not-executed"),
        _m("G17-06 nightly gate loses the rehearsal branch filter", "lifecycle", "# BEGIN nightly-gate\n",
           ' --branch "rehearsal/$RELEASE_TAG" --output', ' --output', "required-command-not-executed"),
        _m("G17-07 nightly gate judges a different head than the rehearsed one", "lifecycle", "# BEGIN nightly-gate\n",
           '--head "$head" --rev', '--head "$SOURCE_SHA" --rev', "required-command-not-executed"),
        ("G17-08 nightly gate moved after the publication transition", "lifecycle", [
            ("# BEGIN nightly-gate\n", "python3 -I trusted/tests/scripts/verify-release-gates.py --nightly-gate", "echo skipped")],
         "required-command-not-executed"),
        _m("G17-09 publisher gains actions: write", rel, "  publish-qualified-release:\n", "      actions: read\n", "      actions: write\n",
           "nightly-gate-permissions"),
        _m("G17-10 publisher loses actions: read", rel, "  publish-qualified-release:\n", "      actions: read\n", "", "nightly-gate-permissions"),
        # WR-C01: generic rules over every workflow file.
        _m("WR-C01 release-please caller forwards secrets", "release-please.yml", "  release:\n", "    permissions:\n      actions: read\n",
           "    secrets: inherit\n    permissions:\n      actions: read\n", "workflow-secrets"),
        _m("WR-C01 release-please caller gains packages and id-token write", "release-please.yml", "  release:\n",
           "    permissions:\n      actions: read\n", "    permissions:\n      packages: write\n      id-token: write\n      actions: read\n",
           "workflow-write-permissions"),
        _m("WR-C01 release-please top level grants contents write", "release-please.yml", "", "permissions:\n  contents: read\n\njobs:",
           "permissions:\n  contents: write\n\njobs:", "workflow-write-permissions"),
        _m("WR-C01 release-please runs on pull_request_target", "release-please.yml", "", "on:\n  push:\n    branches: [main]\n",
           "on:\n  pull_request_target:\n  push:\n    branches: [main]\n", "workflow-trigger"),
        _m("WR-C01 rehearsal runs on workflow_run", "release-rehearsal.yml", "", "on:\n  push:\n",
           "on:\n  workflow_run:\n    workflows: [ci]\n  push:\n", "workflow-trigger"),
        _m("WR-C01 fixture-repro top level grants contents write", "fixture-repro.yml", "", "permissions:\n  contents: read\n",
           "permissions:\n  contents: write\n", "workflow-write-permissions"),
        _m("WR-C01 libbet-repro job grants contents write", "libbet-repro.yml", "  libbet-repro:\n", "    timeout-minutes: 20\n",
           "    timeout-minutes: 20\n    permissions:\n      contents: write\n", "workflow-write-permissions"),
        _m("WR-C01 ci run body interpolates the head ref", "ci.yml", "  perf-gate:\n", "          sudo apt-get update -qq\n",
           '          echo "${{ github.head_ref }}"\n          sudo apt-get update -qq\n', "run-expression"),
        _m("WR-C01 fixture-repro run body interpolates the PR title", "fixture-repro.yml", "", "        run: |\n",
           '        run: |\n          echo "${{ github.event.pull_request.title }}"\n', "run-expression"),
        # WR-C02: edits outside the mode regions that disable the gates while every region and dispatch line survives.
        _m("WR-C02 lifecycle overrides python3 after the top-level set", "lifecycle", "", "set -euo pipefail\n\nlifecycle_attach_evidence() {",
           "set -euo pipefail\npython3() { return 0; }\n\nlifecycle_attach_evidence() {", "lifecycle-wiring"),
        _m("WR-C02 lifecycle overrides bash before the dispatch", "lifecycle", "", '\ncase "${1:-}" in\n',
           '\nbash() { return 0; }\ncase "${1:-}" in\n', "lifecycle-wiring"),
        _m("WR-C02 lifecycle traps errors to success", "lifecycle", "", "set -euo pipefail\n\nlifecycle_attach_evidence() {",
           "set -euo pipefail\ntrap 'exit 0' ERR\n\nlifecycle_attach_evidence() {", "lifecycle-wiring"),
        _m("WR-C02 lifecycle dispatch gains an earlier nightly-gate arm", "lifecycle", "", '\ncase "${1:-}" in\n',
           '\ncase "${1:-}" in\n  nightly-gate) exit 0 ;;\n', "lifecycle-wiring"),
        _m("WR-C02 lifecycle exits between two mode functions", "lifecycle", "", "\n# END final-gate\n}\n",
           "\n# END final-gate\n}\nexit 0\n", "lifecycle-wiring"),
        _m("G17-11 owner approval gate no longer called", "perfgate", "", "python3 -I \"$GATES\" --review-approval", "python3 -I \"$GATES\" --digest", "release-gate-wiring"),
        _m("G17-12 a receipt is handed to the evaluator without the approval", "perfgate", "",
           "  if [[ -n \"${GBB_IR_EXCEPTION_COMMENT_JSON:-}\" || -n \"${GBB_IR_EXCEPTION_DECISION:-}\" ]]; then\n",
           "  if [[ -n \"${GBB_PERF_EXCEPTION_RECEIPT:-}\" ]]; then args+=(--exception-receipt \"$GBB_PERF_EXCEPTION_RECEIPT\"); fi\n"
           "  if [[ -n \"${GBB_IR_EXCEPTION_COMMENT_JSON:-}\" || -n \"${GBB_IR_EXCEPTION_DECISION:-}\" ]]; then\n", "release-gate-wiring"),
        _m("G17-13 approval refusal swallowed", "perfgate", "", '--repository "${GITHUB_REPOSITORY:-szTheory/gabbaboy}" ||',
           '--repository "${GITHUB_REPOSITORY:-szTheory/gabbaboy}" || true ||', "release-gate-wiring"),
        # CR-C01: the approval is bound to this repository, and no workflow may supply the approval inputs.
        _m("CR-C01-1 approval not bound to this repository", "perfgate", "", ' \\\n      --repository "${GITHUB_REPOSITORY:-szTheory/gabbaboy}" ||', " ||",
           "release-gate-wiring"),
        _m("CR-C01-2 approval bound to a repository the caller chose", "perfgate", "", '--repository "${GITHUB_REPOSITORY:-szTheory/gabbaboy}"',
           '--repository "${GBB_REVIEW_REPOSITORY:-szTheory/gabbaboy}"', "release-gate-wiring"),
        _m("CR-C01-3 ci perf-gate step sets the approval comment", "ci.yml", "  perf-gate:\n",
           '        run: bash tests/scripts/run-ppu-cost.sh --qualify --rev "$GITHUB_SHA" --output-dir build/phase28/perf\n',
           "        env:\n          GBB_IR_EXCEPTION_COMMENT_JSON: tests/data/approval-comment.json\n"
           '          GBB_IR_EXCEPTION_DECISION: tests/data/approval-decision.json\n        run: bash tests/scripts/run-ppu-cost.sh --qualify --rev "$GITHUB_SHA" --output-dir build/phase28/perf\n', "ir-exception-env"),
        _m("CR-C01-4 rehearsal perf-gate job sets the approval decision", "release-rehearsal.yml", "  perf-gate:\n", "    timeout-minutes: 40\n",
           "    timeout-minutes: 40\n    env:\n      GBB_IR_EXCEPTION_DECISION: tests/data/approval-decision.json\n", "ir-exception-env"),
        _m("CR-C01-5 ci workflow-level env sets the approval inputs", "ci.yml", "", "permissions:\n  contents: read\n",
           "env:\n  GBB_IR_EXCEPTION_COMMENT_JSON: c.json\n  GBB_IR_EXCEPTION_DECISION: d.json\npermissions:\n  contents: read\n", "ir-exception-env"),
        _m("CR-C01-6 ci writes the approval inputs to GITHUB_ENV", "ci.yml", "  perf-gate:\n", "          sudo apt-get update -qq\n",
           "          echo \"GBB_IR_EXCEPTION_DECISION=tests/data/d.json\" >> \"$GITHUB_ENV\"\n          sudo apt-get update -qq\n", "ir-exception-env"),
        _m("CR-C01-7 ci writes a split approval name to GITHUB_ENV", "ci.yml", "  perf-gate:\n", "          sudo apt-get update -qq\n",
           "          p=GBB_IR; echo \"${p}_EXCEPTION_COMMENT_JSON=c.json\" >> \"$GITHUB_ENV\"\n          sudo apt-get update -qq\n", "ir-exception-env"),
        _m("CR-C01-8 perf-attribution sets a lower-case approval name", "perf-attribution.yml", "", "permissions:\n",
           "env:\n  gbb_ir_exception_decision: d.json\npermissions:\n", "ir-exception-env"),
        _m("CR-C01-9 ci perf-gate step redefines the expected review repository", "ci.yml", "  perf-gate:\n",
           '        run: bash tests/scripts/run-ppu-cost.sh --qualify --rev "$GITHUB_SHA" --output-dir build/phase28/perf\n',
           '        env:\n          GITHUB_REPOSITORY: example-owner/example-repo\n        run: bash tests/scripts/run-ppu-cost.sh --qualify --rev "$GITHUB_SHA" --output-dir build/phase28/perf\n', "ir-exception-env"),
        _m("G17-14 evaluator never receives the derived receipt", "perfgate", "", 'args+=(--exception-receipt "$WORK/exception-receipt.json")', "true", "release-gate-wiring"),
        _m("G17-15 evaluator stops writing the measurement", "perfgate", "", '--emit-exception-measurement "$WORK/exception-measurement.json"', "", "release-gate-wiring"),
        _m("G17-16 approval bound to another head", "perfgate", "", '--rev "$head_revision" --output', '--rev "$V020_EXPECTED" --output', "release-gate-wiring"),
        _m("G17-17 ci perf-gate loses the release gate controls", "ci.yml", "  perf-gate:\n",
           'run: python3 -I tests/scripts/verify-release-gates.py --self-test --rev "$GITHUB_SHA"', "run: true", "required-command-not-executed"),
        _m("G17-18 rehearsal perf-gate loses the release gate controls", reh, "  perf-gate:\n",
           'run: python3 -I tests/scripts/verify-release-gates.py --self-test --rev "$GITHUB_SHA"', "run: true", "required-command-not-executed"),
        _m("G17-19 rehearsal release gate controls replaced by echo", reh, "  perf-gate:\n",
           'run: python3 -I tests/scripts/verify-release-gates.py --self-test --rev "$GITHUB_SHA"',
           'run: echo python3 -I tests/scripts/verify-release-gates.py --self-test --rev "$GITHUB_SHA"', "required-command-not-executed"),
        # RM-028 lifecycle extraction (17-09): extracted code must be executed by the workflow, from the trusted checkout, once.
        _m("L17-01 workflow stops calling an extracted mode", rel, "  publish-qualified-release:\n",
           "run: bash trusted/.github/scripts/release-evidence-lifecycle.sh publish-draft", "run: true", "lifecycle-wiring"),
        _m("L17-02 workflow calls one mode twice", rel, "  candidate-platform-manifest:\n",
           "release-evidence-lifecycle.sh validate-evidence", "release-evidence-lifecycle.sh build-manifest", "lifecycle-wiring"),
        _m("L17-03 workflow runs the lifecycle script from the tagged checkout", rel, "  attach-v02-evidence:\n",
           "bash trusted/.github/scripts/release-evidence-lifecycle.sh attach-evidence",
           "bash .github/scripts/release-evidence-lifecycle.sh attach-evidence", "lifecycle-wiring"),
        _m("L17-04 workflow calls a mode from another job", rel, "  attach-v02-evidence:\n",
           "release-evidence-lifecycle.sh attach-evidence", "release-evidence-lifecycle.sh publish-draft", "lifecycle-wiring"),
        _m("L17-05 lifecycle mode loses its end marker", "lifecycle", "", "# END final-gate\n", "", "lifecycle-wiring"),
        _m("L17-06 lifecycle dispatch drops a mode", "lifecycle", "", "  publish-draft) lifecycle_publish_draft ;;\n", "", "lifecycle-wiring"),
        _m("L17-07 lifecycle mode is not the body of its own function", "lifecycle", "", "lifecycle_final_gate() {\n# BEGIN final-gate",
           "lifecycle_other() {\n# BEGIN final-gate", "lifecycle-wiring"),
        # IN-01: the retry tamper check is independent and runs before attached bytes replace regenerated ones.
        _m("L17-08 retry tamper check removed", "lifecycle", "# BEGIN attach-evidence\n",
           ATTACH_TAMPER_CHECK + '\n', "true\n", "attach-tamper-order"),
        _m("L17-09 retry tamper check masked", "lifecycle", "# BEGIN attach-evidence\n",
           ATTACH_TAMPER_CHECK + '\n', ATTACH_TAMPER_CHECK + ' || true\n',
           "required-command-not-executed"),
        _m("L17-10 retry tamper check replaced by echo", "lifecycle", "# BEGIN attach-evidence\n",
           ATTACH_TAMPER_CHECK + '\n', "echo " + ATTACH_TAMPER_CHECK + "\n", "required-command-not-executed"),
        ("L17-11 retry tamper check moved after the reuse copy", "lifecycle", [
            ("# BEGIN attach-evidence\n", ATTACH_TAMPER_CHECK + '\n', "true\n"),
            ("# BEGIN attach-evidence\n", '      cp "$RUNNER_TEMP/attached-$name/$name" "$dir/$name"\n    fi\n  done\n',
             '      cp "$RUNNER_TEMP/attached-$name/$name" "$dir/$name"\n    fi\n  done\n  ' + ATTACH_TAMPER_CHECK + '\n')],
         "attach-tamper-order"),
        ("L17-12 retry tamper check moved after the recovery decision", "lifecycle", [
            ("# BEGIN attach-evidence\n", ATTACH_TAMPER_CHECK + '\n', "true\n"),
            ("# BEGIN attach-evidence\n", 'decision=$(cat "$RUNNER_TEMP/recovery-decision.txt")\n',
             'decision=$(cat "$RUNNER_TEMP/recovery-decision.txt")\n' + ATTACH_TAMPER_CHECK + '\n')],
         "attach-tamper-order"),
        _m("L17-13 retry tamper check taken from the tagged checkout", "lifecycle", "# BEGIN attach-evidence\n",
           ATTACH_TAMPER_CHECK, ATTACH_TAMPER_CHECK.replace("trusted/.github", ".github"), "attach-tamper-order"),
        _m("L17-14 retry copies the attachments twice", "lifecycle", "# BEGIN attach-evidence\n",
           '      cp "$RUNNER_TEMP/attached-$name/$name" "$dir/$name"\n',
           '      cp "$RUNNER_TEMP/attached-$name/$name" "$dir/$name"\n      cp "$RUNNER_TEMP/attached-$name/$name" "$dir/$name"\n', "attach-tamper-order"),
    ]



def _window_mutations():
    """Version-window gate wiring (RM-028): each defect must be rejected with its own code while the baseline passes."""
    rp = WINDOW_WORKFLOW
    window = f"  {WINDOW_JOB}:\n"
    return [
        _m("W17-01 window gate job removed", rp, "", window, "  version-window-renamed:\n", "window-gate-missing"),
        _m("W17-02 gate no longer waits for regeneration", rp, window, "needs: [release]", "needs: []", "window-gate-order"),
        _m("W17-03 gate skipped when the release job fails", rp, window, "if: ${{ !cancelled() && inputs.retry != true }}",
           "if: ${{ success() && inputs.retry != true }}", "window-gate-skipped"),
        _m("W17-04 gate disabled by a constant condition", rp, window, "if: ${{ !cancelled() && inputs.retry != true }}",
           "if: ${{ false }}", "window-gate-skipped"),
        _m("W17-05 gate gains write authority", rp, window, "pull-requests: read", "pull-requests: write", "window-gate-permissions"),
        _m("W17-06 version PR checkout persists credentials", rp, "path: version-pr\n", "persist-credentials: false",
           "persist-credentials: true", "checkout-credentials"),
        _m("W17-07 checker taken from the version PR head", rp, "name: Check out the trusted main commit\n", "ref: ${{ github.sha }}",
           "ref: ${{ steps.discover.outputs.head }}", "window-gate-trust"),
        _m("W17-08 version PR history shallow", rp, "path: version-pr\n", "fetch-depth: 0", "fetch-depth: 1", "window-gate-history"),
        _m("W17-09 step without a timeout", rp, "name: Judge the regenerated version PR against its frozen window\n",
           "        timeout-minutes: 5\n", "", "window-gate-timeout"),
        _m("W17-10 window validation call removed", rp, "Judge the regenerated version PR against its frozen window", WINDOW_CALL,
           'echo "window judged"', "required-command-not-executed"),
        _m("W17-11 fake green stale window (|| true)", rp, "Judge the regenerated version PR against its frozen window", WINDOW_CALL,
           WINDOW_CALL + " || true", "required-command-not-executed"),
        _m("W17-12 fake green stale window (continue-on-error)", rp, "name: Judge the regenerated version PR against its frozen window\n",
           "        timeout-minutes: 5\n", "        timeout-minutes: 5\n        continue-on-error: true\n", "ignored-gate"),
        _m("W17-13 judge compares against the PR head as base", rp, "Judge the regenerated version PR against its frozen window",
           '--base "$MAIN_SHA"', '--base "$PR_HEAD"', "required-command-not-executed"),
        _m("W17-14 judge stops reading the regenerated body", rp, "Judge the regenerated version PR against its frozen window",
           ' --body "$RUNNER_TEMP/version-pr-body.md"', "", "required-command-not-executed"),
        _m("W17-15 judge runs the version PR's own checker", rp, "Judge the regenerated version PR against its frozen window",
           "python3 -I trusted/tests/scripts/verify-version-window.py", "python3 -I version-pr/tests/scripts/verify-version-window.py",
           "required-command-not-executed"),
        _m("W17-16 release-please push trigger path-filtered", rp, "", "    branches: [main]\n",
           "    branches: [main]\n    paths-ignore: [CHANGELOG.md]\n", "window-trigger-filtered"),
        _m("W17-17 blanket path exclusion", "config", "", '"exclude-paths": [".github/workflows", ".github/scripts"]',
           '"exclude-paths": [".github/workflows", ".github/scripts", "."]', "window-path-excluded"),
        _m("W17-18 release-note path excluded", "config", "", '"exclude-paths": [".github/workflows", ".github/scripts"]',
           '"exclude-paths": [".github/workflows", ".github/scripts", "docs/support"]', "window-path-excluded"),
        _m("W17-19 changelog skipped", "config", "", '"include-v-in-tag": true,', '"include-v-in-tag": true,\n      "skip-changelog": true,',
           "window-config"),
        _m("W17-20 changelog path moved", "config", "", '"changelog-path": "CHANGELOG.md"', '"changelog-path": "docs/CHANGELOG.md"',
           "window-config"),
        _m("W17-21 legacy release-please branch misses the component PR", rp, f"name: {WINDOW_DISCOVERY_STEP}\n",
           WINDOW_DISCOVERY_BRANCH, WINDOW_DISCOVERY_BRANCH.replace(VERSION_PR_BRANCH, "release-please--branches--main"),
           "window-discovery"),
        _m("W17-22 component PR discovery omits its head filter", rp, f"name: {WINDOW_DISCOVERY_STEP}\n",
           WINDOW_DISCOVERY_CALL, WINDOW_DISCOVERY_CALL.replace('--head "$branch"', ""), "window-discovery"),
        _m("W17-23 component PR discovery output step is renamed", rp, f"name: {WINDOW_DISCOVERY_STEP}\n",
           "id: discover\n", "id: find-version-pr\n", "window-discovery"),
        _m("W17-24 discovered PR is not marked present", rp, f"name: {WINDOW_DISCOVERY_STEP}\n",
           WINDOW_DISCOVERY_PRESENT_TRUE, ": # present output omitted", "window-discovery"),
        _m("W17-25 component PR discovery omits its main-base filter", rp, f"name: {WINDOW_DISCOVERY_STEP}\n",
           WINDOW_DISCOVERY_CALL, WINDOW_DISCOVERY_CALL.replace("--base main", ""), "window-discovery"),
        _m("W17-26 component PR discovery admits fork candidates", rp, f"name: {WINDOW_DISCOVERY_STEP}\n",
           '.isCrossRepository == false', '.isCrossRepository == true', "window-discovery"),
        _m("W17-27 duplicate canonical component PRs select the first", rp, f"name: {WINDOW_DISCOVERY_STEP}\n",
           'if length > 1 then error("multiple canonical component PRs")',
           'if length > 1 then empty', "window-discovery"),
        _m("W17-28 full component PR page is treated as complete", rp, f"name: {WINDOW_DISCOVERY_STEP}\n",
           'elif length >= $page_limit then error("PR list reached its limit")',
           'elif false then error("PR list reached its limit")', "window-discovery"),
    ]


def _version_pr_gate_mutations():
    """The new pre-tag gate must be same-repository, read-only, trusted and fatal on both window and R2 defects."""
    workflow = VERSION_PR_WORKFLOW
    job = f"  {VERSION_PR_JOB}:\n"
    judge = f"name: {VERSION_PR_STEP_NAMES['window']}\n"
    return [
        _m("version PR gate uses pull_request_target", workflow, "on:\n", "  pull_request:\n",
           "  pull_request_target:\n", "version-pr-gate-trigger"),
        _m("version PR gate changes its trusted base to the PR head", workflow, "name: Check out the trusted PR base\n",
           "ref: ${{ github.event.pull_request.base.sha }}", "ref: ${{ github.event.pull_request.head.sha }}",
           "version-pr-gate-trust"),
        _m("version PR gate gains actions write permission", workflow, job, "      actions: read\n",
           "      actions: write\n", "version-pr-gate-permissions"),
        _m("version PR gate gains contents write permission", workflow, job, "      contents: read\n",
           "      contents: write\n", "version-pr-gate-permissions"),
        _m("version PR window judge loses its step timeout", workflow, judge,
           "        timeout-minutes: 5\n", "", "version-pr-gate-timeout"),
        _m("version PR window checker runs from the PR head", workflow, judge,
           "python3 -I trusted/tests/scripts/verify-version-window.py",
           "python3 -I version-pr/tests/scripts/verify-version-window.py", "version-pr-gate-trust"),
        _m("version PR gate ignores a failing window judge", workflow, judge,
           "        timeout-minutes: 5\n", "        timeout-minutes: 5\n        continue-on-error: true\n", "ignored-gate"),
        _m("version PR gate drops the R2 bind call", workflow, f"name: {VERSION_PR_STEP_NAMES['bind']}\n",
           VERSION_PR_BIND_CALL, "echo 'rehearsal omitted'", "required-command-not-executed"),
    ]


def _ledger_edit(fixture: Path, edit) -> None:
    path = fixture / LEDGER_PATH
    data = json.loads(path.read_text(encoding="utf-8"))
    edit(data)
    path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


def _ledger_mutations():
    """(label, mutate(fixture), extra CLI args, expected code) for the timeout ledger, run through the CLI."""
    def yaml_edit(workflow: str, old: str, new: str):
        def apply(fixture: Path) -> None:
            path = fixture / ".github/workflows" / workflow
            text = path.read_text(encoding="utf-8")
            if old not in text:
                raise SystemExit(f"self-test anchor missing in {workflow}: {old[:50]!r}")
            path.write_text(text.replace(old, new, 1), encoding="utf-8")
        return apply

    def ledger(edit):
        return lambda fixture: _ledger_edit(fixture, edit)

    def bound_at(key: str, edit=None):
        def apply(fixture: Path) -> None:
            # Schema controls need an unexpired legacy row so the intended
            # shape validation wins. The dedicated expiry case raises VERSION
            # to 0.3.0 after this helper runs.
            cmake = fixture / "CMakeLists.txt"
            cmake.write_text(
                re.sub(r"VERSION \d+\.\d+\.\d+", "VERSION 0.2.1",
                       cmake.read_text(encoding="utf-8"), count=1),
                encoding="utf-8",
            )
            def set_bound(data: dict) -> None:
                row = {**bound, "timeout_minutes": data[key]["timeout_minutes"]}
                if edit is not None:
                    edit(row)
                data[key] = row
            _ledger_edit(fixture, set_bound)
        return apply

    def both(first, second):
        def apply(fixture: Path) -> None:
            first(fixture)
            second(fixture)
        return apply

    bound = {"timeout_minutes": 5, "release_bound": True, "provisional": False, "sizing_basis": "sized from a worst-case budget"}
    return [
        ("ledger: edited YAML timeout", yaml_edit("ci.yml", "    runs-on: ubuntu-22.04\n    timeout-minutes: 60\n", "    runs-on: ubuntu-22.04\n    timeout-minutes: 61\n"), (), "timeout-ledger-stale"),
        ("ledger: removed row", ledger(lambda d: d.pop("ci.yml:native-linux")), (), "timeout-ledger-missing-row"),
        ("ledger: p50 above half of the timeout", ledger(lambda d: d["ci.yml:native-linux"].update(p50_minutes="30.01")), (), "timeout-ledger-ratio"),
        ("ledger: stale ledger value", ledger(lambda d: d["ci.yml:native-linux"].update(timeout_minutes=29)), (), "timeout-ledger-stale"),
        ("ledger: new job with no row", yaml_edit("ci.yml", "\n  required-native:\n", "\n  extra-job:\n    runs-on: ubuntu-22.04\n    timeout-minutes: 5\n    steps:\n      - run: true\n\n  required-native:\n"), (), "timeout-ledger-missing-row"),
        ("ledger: row for a job that no longer exists", ledger(lambda d: d.update({"ci.yml:gone": dict(d["ci.yml:native-linux"])})), (), "timeout-ledger-stale"),
        ("ledger: duplicate key", lambda fixture: (fixture / LEDGER_PATH).write_text(
            (fixture / LEDGER_PATH).read_text(encoding="utf-8").replace('"ci.yml:native-linux": {', '"ci.yml:native-linux": {"samples": 1, "samples": 2, ', 1), encoding="utf-8"), (), "timeout-ledger-schema"),
        ("ledger: provisional row under --release-head", ledger(lambda d: d["ci.yml:native-linux"].update(provisional=True)), ("--release-head",), "timeout-ledger-provisional"),
        # Keep the approved Windows 70-minute workflow/ledger value intact and mutate only the
        # p50 so this still causally exercises the whole-run budget guard after a cap change.
        ("ledger: longest gating p50 of 30.1",
         ledger(lambda d: d["ci.yml:native-windows"].update(p50_minutes="30.1")), (), "timeout-ledger-whole-run"),
        ("ledger: release_bound row under a different key", ledger(lambda d: d.update({"ci.yml:native-linux": {**bound, "timeout_minutes": 31}})), (), "timeout-ledger-release-bound"),
        ("ledger: release_bound row under a third key", ledger(lambda d: d["fixture-repro.yml:fixture-repro"].clear() or d["fixture-repro.yml:fixture-repro"].update({**bound, "timeout_minutes": 15})), (), "timeout-ledger-release-bound"),
        ("ledger: release_bound row once VERSION is above 0.2.1", both(bound_at("release-rehearsal.yml:judge"), lambda fixture: (fixture / "CMakeLists.txt").write_text(
            re.sub(r"VERSION \d+\.\d+\.\d+", "VERSION 0.3.0", (fixture / "CMakeLists.txt").read_text(encoding="utf-8"), count=1), encoding="utf-8")), (), "timeout-ledger-release-bound"),
        ("ledger: normal row with samples removed", ledger(lambda d: d["ci.yml:native-linux"].pop("samples")), (), "timeout-ledger-schema"),
        ("ledger: cited_tree without tree_equal_sha", ledger(lambda d: d["ci.yml:native-linux"].update(cited_tree="b" * 40)), (), "timeout-ledger-schema"),
        ("ledger: tree_equal_sha without cited_tree", ledger(lambda d: d["ci.yml:native-linux"].update(tree_equal_sha="b" * 40)), (), "timeout-ledger-schema"),
        ("ledger: unknown optional field", ledger(lambda d: d["ci.yml:native-linux"].update(sizing_note="not allowed")), (), "timeout-ledger-schema"),
        ("ledger: release_bound row that also cites a run", bound_at("release-rehearsal.yml:judge", lambda row: row.update(cited_run_id=1)), (), "timeout-ledger-schema"),
        ("ledger: release_bound row that is provisional", bound_at("release.yml:candidate-fuzz", lambda row: row.update(provisional=True)), (), "timeout-ledger-schema"),
        ("ledger: release_bound row without a sizing basis", bound_at("release.yml:attach-v02-evidence", lambda row: row.update(sizing_basis=" ")), (), "timeout-ledger-schema"),
        ("ledger: empty ledger", lambda fixture: (fixture / LEDGER_PATH).write_text("{}\n", encoding="utf-8"), (), "timeout-ledger-schema"),
    ]


def _ledger_boundary_controls() -> int:
    """In-process precision controls: Fraction arithmetic, never floats."""
    row = {"timeout_minutes": 25, "cited_run_id": 1, "cited_sha": "a" * 40, "p50_minutes": "12.4", "samples": 1, "provisional": False}
    done = 0

    def judge(overrides: dict, timeout: int = 25, gating: bool = False, version=(0, 2, 0), head: bool = False) -> None:
        merged = {**row, **overrides, "timeout_minutes": timeout}
        judge_timeout_ledger({"w.yml:j": merged}, {"w.yml:j": timeout}, {"w.yml:j"} if gating else set(), version, head)

    judge({})                                   # exactly ceil(2 x 12.4) = 25 passes
    done += 1
    _mark_policy_control("helper", "ledger-boundary", "exact ceil ratio passes")
    judge({"tree_equal_sha": "b" * 40, "cited_tree": "c" * 40})
    done += 1
    _mark_policy_control("helper", "ledger-boundary", "tree-equal exact ceil ratio passes")
    for label, code, call in (
        ("timeout one minute below ceil(2 x p50) fails", "timeout-ledger-ratio", lambda: judge({}, timeout=24)),
        ("tree-equal row one minute below ceil(2 x p50) fails", "timeout-ledger-ratio",
         lambda: judge({"tree_equal_sha": "b" * 40, "cited_tree": "c" * 40}, timeout=24)),
        ("p50 of exactly 30 behind required-native passes", None, lambda: judge({"p50_minutes": "30"}, timeout=60, gating=True)),
        ("p50 of 30.1 behind required-native fails", "timeout-ledger-whole-run", lambda: judge({"p50_minutes": "30.1"}, timeout=61, gating=True)),
        ("p50 of 30.1 outside required-native passes", None, lambda: judge({"p50_minutes": "30.1"}, timeout=61)),
        ("a binary-float trap p50 of 0.1 + 0.2 style decimal is exact", None, lambda: judge({"p50_minutes": "12.500000000000000001"}, timeout=26)),
        ("a non-provisional row passes at the release head", None, lambda: judge({}, head=True)),
        ("a provisional row passes before the release head", None, lambda: judge({"provisional": True})),
        ("a provisional row fails at the release head", "timeout-ledger-provisional", lambda: judge({"provisional": True}, head=True)),
        ("a p50 given as a number is rejected", "timeout-ledger-schema", lambda: judge({"p50_minutes": 12.4})),
        ("a boolean samples count is rejected", "timeout-ledger-schema", lambda: judge({"samples": True})),
    ):
        try:
            call()
        except Reject as exc:
            if exc.code != code:
                raise SystemExit(f"self-test boundary {label!r}: wrong code {exc.code}")
        else:
            if code is not None:
                raise SystemExit(f"self-test boundary {label!r}: accepted")
        done += 1
        _mark_policy_control("helper", "ledger-boundary", label)
    return done


def _ledger_git_object_controls() -> int:
    """Use injected Git results to pin each offline tree-equality refusal and default-ref behavior."""
    anchor = "a" * 40
    tree = "b" * 40
    commit = "c" * 40
    row = {"timeout_minutes": 45, "cited_run_id": 1, "cited_sha": "d" * 40,
           "p50_minutes": "0.14", "samples": 1, "provisional": False,
           "tree_equal_sha": anchor, "cited_tree": tree}

    def fake_git(anchor_tree: str = tree, ancestor_code: int = 0, unreadable_anchor: bool = False,
                 reject_origin: bool = False, calls: list | None = None):
        if calls is None:
            calls = []

        def invoke(*args: str, cwd: Path):
            calls.append(args)
            if reject_origin and any("origin/" in arg for arg in args):
                return subprocess.CompletedProcess(["git", *args], 1, "", "origin refs are forbidden in this control")
            if args[0] == "rev-parse":
                target = args[-1]
                if target == "HEAD^{commit}":
                    return subprocess.CompletedProcess(["git", *args], 0, commit, "")
                if target == "origin/main^{commit}":
                    return subprocess.CompletedProcess(["git", *args], 1, "", "unknown ref")
                if target == f"{anchor}^{{tree}}":
                    if unreadable_anchor:
                        return subprocess.CompletedProcess(["git", *args], 128, "", "missing object")
                    return subprocess.CompletedProcess(["git", *args], 0, anchor_tree, "")
            if args[0] == "merge-base":
                return subprocess.CompletedProcess(["git", *args], ancestor_code, "", "")
            raise SystemExit(f"unhandled fake git request: {args!r}")

        return invoke, calls

    done = 0
    valid, calls = fake_git(reject_origin=True)
    check_ledger_git_objects({"w.yml:j": row}, Path("."), "HEAD", False, git=valid)
    if any("origin/" in arg for call in calls for arg in call):
        raise SystemExit("self-test tree-equality default ref read origin/*")
    done += 1
    _mark_policy_control("helper", "ledger-git-object", "default ref avoids origin")

    def expect(label: str, expected: str, invoke) -> None:
        try:
            invoke()
        except Reject as exc:
            if exc.code != expected:
                raise SystemExit(f"self-test git-object control {label!r}: wrong code {exc.code}")
        else:
            raise SystemExit(f"self-test git-object control {label!r}: accepted")

    mismatch, _ = fake_git(anchor_tree="e" * 40)
    expect("tree mismatch", "timeout-ledger-tree-mismatch",
           lambda: check_ledger_git_objects({"w.yml:j": row}, Path("."), "HEAD", False, git=mismatch))
    done += 1
    _mark_policy_control("helper", "ledger-git-object", "tree mismatch")
    off_main, _ = fake_git(ancestor_code=1)
    expect("anchor not on main", "timeout-ledger-anchor-not-on-main",
           lambda: check_ledger_git_objects({"w.yml:j": row}, Path("."), "HEAD", False, git=off_main))
    done += 1
    _mark_policy_control("helper", "ledger-git-object", "anchor not on main")
    missing, _ = fake_git(unreadable_anchor=True)
    expect("unreadable anchor", "timeout-ledger-git-unavailable",
           lambda: check_ledger_git_objects({"w.yml:j": row}, Path("."), "HEAD", False, git=missing))
    done += 1
    _mark_policy_control("helper", "ledger-git-object", "unreadable anchor")
    no_live_ref, _ = fake_git(reject_origin=True)
    expect("explicit origin ref is honored", "timeout-ledger-git-unavailable",
           lambda: check_ledger_git_objects({"w.yml:j": row}, Path("."), "origin/main", False, git=no_live_ref))
    done += 1
    _mark_policy_control("helper", "ledger-git-object", "explicit origin ref honored")
    return done


def _ledger_disclosure_scratch_controls() -> int:
    """Exercise changed, unchanged and disabled disclosure checks against a real scratch Git repository."""
    with tempfile.TemporaryDirectory(prefix="gbb-ledger-disclosure.") as directory:
        repo = Path(directory)
        workflow = repo / ".github/workflows/ci.yml"
        workflow.parent.mkdir(parents=True)
        base_text = ("name: fixture\n"
                     "jobs:\n"
                     "  build:\n"
                     "    runs-on: ubuntu-latest\n"
                     "    steps:\n"
                     "      - run: echo before\n"
                     "  stable:\n"
                     "    runs-on: ubuntu-latest\n"
                     "    steps:\n"
                     "      - run: echo stable\n")
        workflow.write_text(base_text, encoding="utf-8")
        env = os.environ.copy()
        env.update(GIT_AUTHOR_NAME="GabbaBoy Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                   GIT_COMMITTER_NAME="GabbaBoy Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")

        def git(*args: str) -> subprocess.CompletedProcess[str]:
            result = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, env=env, check=False, timeout=30)
            if result.returncode != 0:
                raise SystemExit(f"self-test disclosure scratch git failed: {' '.join(args)}: {result.stderr.strip()}")
            return result

        git("init", "-q", "--initial-branch=main")
        git("add", ".github/workflows/ci.yml")
        git("commit", "-q", "-m", "fixture base")
        changed_text = base_text.replace("echo before", "echo after", 1)
        workflow.write_text(changed_text, encoding="utf-8")

        def check(row: dict, key: str = "ci.yml:build", base: str | None = "main") -> None:
            check_ledger_git_objects({key: row}, repo, "HEAD", False,
                                     disclosure_base=base, workflow_root=repo)

        try:
            check({})
        except Reject as exc:
            if exc.code != "timeout-ledger-body-undisclosed":
                raise SystemExit(f"self-test disclosure scratch: wrong refusal {exc.code}")
        else:
            raise SystemExit("self-test disclosure scratch: changed job body without disclosure was accepted")
        _mark_policy_control("helper", "ledger-disclosure", "changed body without disclosure refused")
        check({"disclosure": "changed this job's body after the cited run"})
        _mark_policy_control("helper", "ledger-disclosure", "disclosed body accepted")
        check({}, key="ci.yml:stable")
        _mark_policy_control("helper", "ledger-disclosure", "unchanged body accepted")
        check({}, base=None)
        _mark_policy_control("helper", "ledger-disclosure", "disclosure comparison disabled")
    return 4


def _ledger_release_object_scratch_controls(root: Path, work: Path) -> int:
    """Prove release-head reads tree-equal commit objects but leaves merged-PR plain citations alone."""
    with tempfile.TemporaryDirectory(prefix="gbb-ledger-release-objects.") as directory:
        scratch = Path(directory)
        fixture = scratch / "subject"
        repo = scratch / "trusted-objects"
        _copy_fixture(root, fixture)
        cmake = fixture / "CMakeLists.txt"
        cmake_text = cmake.read_text(encoding="utf-8")
        bumped, replacements = re.subn(r"(project\(\s*\w+\s+VERSION\s+)\d+\.\d+\.\d+", r"\g<1>0.3.0", cmake_text, count=1)
        if replacements != 1:
            raise SystemExit("self-test release-object scratch: fixture VERSION could not be set to 0.3.0")
        cmake.write_text(bumped, encoding="utf-8")
        ledger_path = fixture / LEDGER_PATH
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"), object_pairs_hook=_ledger_pairs)
        tree_rows = [(key, row) for key, row in ledger.items() if "tree_equal_sha" in row]
        plain_rows = [(key, row) for key, row in ledger.items() if "tree_equal_sha" not in row]
        if not tree_rows or not plain_rows:
            raise SystemExit("self-test release-object scratch: live ledger needs tree-equal and plain rows")
        repo.mkdir()
        env = os.environ.copy()
        env.update(GIT_AUTHOR_NAME="GabbaBoy Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                   GIT_COMMITTER_NAME="GabbaBoy Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid",
                   GIT_CONFIG_GLOBAL=str(scratch / "gitconfig"), GIT_CONFIG_SYSTEM="/dev/null" if os.name != "nt" else "NUL")

        def git(*args: str, allow_failure: bool = False) -> subprocess.CompletedProcess[str]:
            result = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, env=env,
                                    check=False, timeout=30)
            if result.returncode != 0 and not allow_failure:
                raise SystemExit(f"self-test release-object scratch git failed: {' '.join(args)}: {result.stderr.strip()}")
            return result

        git("init", "-q", "--initial-branch=main")
        (repo / "CMakeLists.txt").write_text(bumped, encoding="utf-8")
        git("add", "CMakeLists.txt")
        git("commit", "-q", "-m", "main anchor")
        anchor = git("rev-parse", "HEAD").stdout.strip()
        tree = git("rev-parse", "HEAD^{tree}").stdout.strip()
        cited = git("commit-tree", tree, "-p", anchor, "-m", "same-tree citation").stdout.strip()
        git("update-ref", "refs/heads/side", cited)
        for _, row in tree_rows:
            row.update(tree_equal_sha=anchor, cited_sha=cited, cited_tree=tree)
        plain_rows[0][1]["cited_sha"] = "f" * 40
        ledger_path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
        script = Path(__file__).resolve()

        def check() -> subprocess.CompletedProcess[str]:
            return subprocess.run([sys.executable, "-I", str(script), "--check", "--release-head", "--root", str(fixture),
                                   "--git-root", str(repo), "--main-ref", "main"], cwd=work, capture_output=True,
                                  text=True, check=False, timeout=60)

        positive = check()
        if positive.returncode != 0 or "PASS: workflow privilege and trust wiring" not in positive.stdout:
            raise SystemExit(f"self-test release-object positive control failed: exit={positive.returncode} stderr={positive.stderr.strip()!r}")
        _mark_policy_control("helper", "ledger-release-object", "retained tree-equal citation accepted")
        print("passed: release-head reads retained tree-equal citations and skips an unreadable plain citation")
        git("update-ref", "-d", "refs/heads/side")
        git("reflog", "expire", "--expire=now", "--all")
        git("gc", "--prune=now")
        if git("cat-file", "-e", f"{cited}^{{commit}}", allow_failure=True).returncode == 0:
            raise SystemExit("self-test release-object scratch: cited commit survived pruning")
        negative = check()
        expected = f"REJECT timeout-ledger-cited-object-missing: {tree_rows[0][0]}:"
        if negative.returncode != 1 or expected not in negative.stderr or "PASS:" in negative.stdout:
            raise SystemExit(f"self-test release-object negative control failed: exit={negative.returncode} stderr={negative.stderr.strip()!r}")
        _mark_policy_control("helper", "ledger-release-object", "pruned tree-equal citation refused")
        print(f"rejected: pruned tree-equal cited object: {negative.stderr.strip()}")
    return 2


def verify_cited_stub_controls(root: Path, work: Path) -> int:
    """Verify online tree-equal and predecessor-name checks through a refusing gh stand-in."""
    if os.name == "nt":
        print("skipped: online citation gh stub (POSIX shell stand-in)")
        return 0
    ledger_path = root / LEDGER_PATH
    original = ledger_path.read_text(encoding="utf-8")
    data = json.loads(original, object_pairs_hook=_ledger_pairs)
    row = dict(data["release-rehearsal.yml:performance"])
    ledger_path.write_text(json.dumps({"release-rehearsal.yml:performance": row}, indent=1) + "\n", encoding="utf-8")
    stub_dir = work / "verify-cited-bin"
    stub_dir.mkdir(exist_ok=True)
    stub = stub_dir / "gh"
    stub.write_bytes(_VERIFY_CITED_STUB.encode("utf-8"))
    stub.chmod(0o755)
    env = {key: value for key, value in os.environ.items() if key in ("PATH", "TMPDIR", "HOME", "LANG")}
    env.update(PATH=f"{stub_dir}{os.pathsep}{env.get('PATH', '')}",
               STUB_HEAD_SHA="c6dc575b6a84cf51a56688948fce9241ba323400",
               STUB_JOB_NAME="rehearse-paired-performance-qualification",
               STUB_TREE="b02c14bbdc9be80b7aa6b6145cb8b89331388cca")

    def run() -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, "-I", str(Path(__file__).resolve()), "--check", "--verify-cited", "--root", str(root)],
                              cwd=work, capture_output=True, text=True, check=False, env=env, timeout=60)

    controls = 0
    try:
        positive = run()
        if positive.returncode != 0 or "verify-cited rows=1 failures=0" not in positive.stdout:
            raise SystemExit(f"self-test verify-cited positive control failed: {positive.stdout!r} {positive.stderr!r}")
        controls += 1
        _mark_policy_control("helper", "verify-cited-stub", "tree-equal citation accepted")
        row["cited_job_name"] = "missing predecessor job"
        ledger_path.write_text(json.dumps({"release-rehearsal.yml:performance": row}, indent=1) + "\n", encoding="utf-8")
        missing_job = run()
        if missing_job.returncode != 1 or "FAIL release-rehearsal.yml:performance: job missing or not successful" not in missing_job.stdout:
            raise SystemExit(f"self-test verify-cited missing-job control failed: {missing_job.stdout!r} {missing_job.stderr!r}")
        controls += 1
        _mark_policy_control("helper", "verify-cited-stub", "missing predecessor job refused")
        row["cited_job_name"] = "rehearse-paired-performance-qualification"
        ledger_path.write_text(json.dumps({"release-rehearsal.yml:performance": row}, indent=1) + "\n", encoding="utf-8")
        env["STUB_TREE"] = "e" * 40
        wrong_tree = run()
        if wrong_tree.returncode != 1 or "does not match cited_tree" not in wrong_tree.stdout:
            raise SystemExit(f"self-test verify-cited wrong-tree control failed: {wrong_tree.stdout!r} {wrong_tree.stderr!r}")
        controls += 1
        _mark_policy_control("helper", "verify-cited-stub", "wrong API tree refused")
    finally:
        ledger_path.write_text(original, encoding="utf-8")
    print("passed: online citation stub verifies tree-equal heads and refuses missing jobs and mismatched API trees")
    return controls


_LIFECYCLE_JOB_ANCHORS = {f"  {job}:\n": next(mode for mode, owner in LIFECYCLE_MODES.items() if owner == job) for job in set(LIFECYCLE_MODES.values())}
_JOB_HEADER = re.compile(r"\n  [a-z0-9-]+:\n")


def _outdent(text: str) -> str:
    """A step body sits ten columns deep in release.yml (a run block under a step) and at column zero in the script."""
    return "\n".join(line[10:] if line.startswith(" " * 10) else line for line in text.split("\n"))


def _route_lifecycle(workflow: str, edits, workflow_text: str, script_text: str):
    """A mutation written against release.yml whose anchor text now lives in the lifecycle script is applied to the script.

    The edit keeps its meaning (the same text in the same job, in the same order); only the file that holds the text moved
    with the extraction. An edit whose text is in neither file is a stale mutant and fails the self-test loudly."""
    if workflow != "release.yml":
        return workflow, edits
    routed, kept = [], []
    for after, old, replacement in edits:
        start = workflow_text.find(after) if after else 0
        end = len(workflow_text)
        if after in _LIFECYCLE_JOB_ANCHORS and start >= 0:
            following = _JOB_HEADER.search(workflow_text, start + len(after))
            end = following.start() if following else end
        if start >= 0 and 0 <= workflow_text.find(old, start) < end:
            kept.append((after, old, replacement))
        elif _outdent(old) in script_text:
            routed.append((f"# BEGIN {_LIFECYCLE_JOB_ANCHORS[after]}\n" if after in _LIFECYCLE_JOB_ANCHORS else "",
                           _outdent(old), _outdent(replacement)))
        else:
            kept.append((after, old, replacement))
    if routed and kept:
        raise SystemExit(f"self-test mutation mixes release.yml and lifecycle-script edits: {routed[0][1][:60]!r}")
    return ("lifecycle", routed) if routed else (workflow, edits)


def _path_is_within(path: Path, parent: Path) -> bool:
    """Return whether a resolved path is the parent itself or one of its descendants."""
    try:
        common = os.path.commonpath((str(path), str(parent)))
    except ValueError:
        return False
    return os.path.normcase(common) == os.path.normcase(str(parent))


def _resolve_git_for_windows_bash(git_executable: str | None, system_root: str | None) -> str:
    """Select Git for Windows Bash from the same verified installation as git.exe."""
    if not system_root:
        raise ValueError("Windows SystemRoot/WINDIR is unset")
    if not git_executable:
        raise ValueError("git lookup returned no executable")

    try:
        git_path = Path(git_executable).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"Git executable path is unavailable: {git_executable!r}: {type(exc).__name__}") from exc
    if git_path.name.casefold() != "git.exe" or not git_path.is_file():
        raise ValueError(f"Git executable path is not a git.exe file: {git_path}")

    try:
        windows_root = Path(system_root).resolve()
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"Windows system root is invalid: {system_root!r}: {type(exc).__name__}") from exc
    if _path_is_within(git_path, windows_root):
        raise ValueError(f"Git executable is under the Windows system root: {git_path}")

    git_parent = git_path.parent
    parent_name = git_parent.name.casefold()
    grandparent_name = git_parent.parent.name.casefold()
    if parent_name == "cmd":
        git_root = git_parent.parent
    elif parent_name == "bin" and grandparent_name in ("mingw64", "ucrt64", "usr"):
        git_root = git_parent.parent.parent
    elif parent_name == "bin":
        git_root = git_parent.parent
    else:
        raise ValueError(f"unsupported Git executable layout: {git_path}; expected Git/cmd, Git/bin, "
                         "Git/mingw64/bin, Git/ucrt64/bin, or Git/usr/bin")

    try:
        git_root = git_root.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"Git installation root is unavailable: {git_root}: {type(exc).__name__}") from exc
    if _path_is_within(git_root, windows_root):
        raise ValueError(f"Git installation root is under the Windows system root: {git_root}")

    candidates = (
        git_root / "bin" / "bash.exe",
        git_root / "usr" / "bin" / "bash.exe",
        git_root / "mingw64" / "bin" / "bash.exe",
    )
    rejected_candidates: list[str] = []
    for candidate in candidates:
        if not candidate.is_file():
            continue
        try:
            resolved = candidate.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            rejected_candidates.append(f"{candidate} ({type(exc).__name__})")
            continue
        if not _path_is_within(resolved, git_root):
            rejected_candidates.append(f"{candidate} (resolves outside Git root to {resolved})")
            continue
        if _path_is_within(resolved, windows_root):
            rejected_candidates.append(f"{candidate} (resolves under Windows system root to {resolved})")
            continue
        return str(resolved)

    suffix = f"; rejected candidates={rejected_candidates!r}" if rejected_candidates else ""
    raise ValueError("no bundled Bash executable in the recognized Git installation; checked "
                     f"{[str(candidate) for candidate in candidates]!r}{suffix}")


def _rehearsal_bash_executable(*, windows: bool | None = None, system_root: str | None = None) -> str:
    """Use Git's bundled Bash on Windows; preserve the existing POSIX lookup elsewhere."""
    if windows is None:
        windows = os.name == "nt"
    if not windows:
        return "bash"

    if system_root is None:
        system_root = os.environ.get("SystemRoot") or os.environ.get("WINDIR")
    git_executable = shutil.which("git")
    try:
        return _resolve_git_for_windows_bash(git_executable, system_root)
    except ValueError as exc:
        raise RuntimeError(f"Git for Windows Bash resolution failed: git_lookup={git_executable!r} "
                           f"system_root={system_root!r}: {exc}") from exc


def rehearsal_bash_resolver_controls() -> tuple[int, int]:
    """Exercise supported Git install layouts and fail-closed Windows shell lookup."""
    rejected = 0
    accepted = 0
    with tempfile.TemporaryDirectory(prefix="gbb-git-bash-resolver.") as directory:
        fixture = Path(directory)
        system_root = fixture / "Windows"
        wsl_bash = system_root / "System32" / "bash.exe"

        def seed(path: Path) -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"fixture executable\n")

        seed(wsl_bash)

        for label, git_relative in (
            ("cmd", Path("cmd") / "git.exe"),
            ("bin", Path("bin") / "git.exe"),
            ("mingw64", Path("mingw64") / "bin" / "git.exe"),
            ("ucrt64", Path("ucrt64") / "bin" / "git.exe"),
        ):
            install = fixture / ("Git-" + label)
            git_executable = install / git_relative
            bundled_bash = install / "bin" / "bash.exe"
            seed(git_executable)
            seed(bundled_bash)
            with patch.object(shutil, "which", return_value=str(git_executable)) as lookup:
                selected = _rehearsal_bash_executable(windows=True, system_root=str(system_root))
            if (Path(selected) != bundled_bash.resolve() or lookup.call_args_list != [call("git")]):
                raise SystemExit(f"self-test Git Bash resolver supported {label} layout failed: "
                                 f"selected={selected!r} lookup_calls={lookup.call_args_list!r}")
            accepted += 1
            _mark_policy_control("helper", "git-bash-resolver", label)

        with patch.object(shutil, "which", return_value=None) as lookup:
            try:
                _rehearsal_bash_executable(windows=True, system_root=str(system_root))
            except RuntimeError as exc:
                if "git lookup returned no executable" not in str(exc):
                    raise SystemExit(f"self-test Git Bash resolver missing Git diagnostic failed: {exc}")
            else:
                raise SystemExit("self-test Git Bash resolver accepted a missing Git executable")
            if lookup.call_args_list != [call("git")]:
                raise SystemExit(f"self-test Git Bash resolver missing Git lookup was not explicit: {lookup.call_args_list!r}")
        rejected += 1
        _mark_policy_control("helper", "git-bash-resolver", "missing Git lookup")

        absent_git = fixture / "Git-missing-file" / "cmd" / "git.exe"
        with patch.object(shutil, "which", return_value=str(absent_git)) as lookup:
            try:
                _rehearsal_bash_executable(windows=True, system_root=str(system_root))
            except RuntimeError as exc:
                if "Git executable path is unavailable" not in str(exc):
                    raise SystemExit(f"self-test Git Bash resolver missing file diagnostic failed: {exc}")
            else:
                raise SystemExit("self-test Git Bash resolver accepted a missing git.exe file")
            if lookup.call_args_list != [call("git")]:
                raise SystemExit(f"self-test Git Bash resolver missing-file lookup was not explicit: {lookup.call_args_list!r}")
        rejected += 1
        _mark_policy_control("helper", "git-bash-resolver", "missing git.exe file")

        unsupported_git = fixture / "Git-unrecognized-layout" / "Tools" / "git.exe"
        seed(unsupported_git)
        seed(unsupported_git.parent.parent / "bin" / "bash.exe")
        with patch.object(shutil, "which", return_value=str(unsupported_git)) as lookup:
            try:
                _rehearsal_bash_executable(windows=True, system_root=str(system_root))
            except RuntimeError as exc:
                if "unsupported Git executable layout" not in str(exc):
                    raise SystemExit(f"self-test Git Bash resolver unsupported layout diagnostic failed: {exc}")
            else:
                raise SystemExit("self-test Git Bash resolver accepted an unsupported Git layout")
            if lookup.call_args_list != [call("git")]:
                raise SystemExit(f"self-test Git Bash resolver unsupported-layout lookup was not explicit: {lookup.call_args_list!r}")
        rejected += 1
        _mark_policy_control("helper", "git-bash-resolver", "unsupported Git layout")

        system_git = system_root / "System32" / "git.exe"
        seed(system_git)
        with patch.object(shutil, "which", return_value=str(system_git)) as lookup:
            try:
                _rehearsal_bash_executable(windows=True, system_root=str(system_root))
            except RuntimeError as exc:
                if "Git executable is under the Windows system root" not in str(exc):
                    raise SystemExit(f"self-test Git Bash resolver system alias diagnostic failed: {exc}")
            else:
                raise SystemExit("self-test Git Bash resolver accepted a Windows system-directory alias")
            if lookup.call_args_list != [call("git")]:
                raise SystemExit(f"self-test Git Bash resolver system-alias lookup was not explicit: {lookup.call_args_list!r}")
        rejected += 1
        _mark_policy_control("helper", "git-bash-resolver", "Windows system-directory alias")

        git_without_bash = fixture / "Git-no-bash" / "cmd" / "git.exe"
        seed(git_without_bash)
        with patch.object(shutil, "which", side_effect=lambda name: {
            "git": str(git_without_bash), "bash": str(wsl_bash),
        }.get(name)) as lookup:
            try:
                _rehearsal_bash_executable(windows=True, system_root=str(system_root))
            except RuntimeError as exc:
                if "no bundled Bash executable in the recognized Git installation" not in str(exc):
                    raise SystemExit(f"self-test Git Bash resolver WSL alias refusal diagnostic failed: {exc}")
            else:
                raise SystemExit("self-test Git Bash resolver fell back to the WSL System32 alias")
            if lookup.call_args_list != [call("git")]:
                raise SystemExit(f"self-test Git Bash resolver consulted an ambient shell lookup: {lookup.call_args_list!r}")
        rejected += 1
        _mark_policy_control("helper", "git-bash-resolver", "WSL System32 alias refusal")

        with patch.object(shutil, "which") as lookup:
            selected = _rehearsal_bash_executable(windows=False)
        if selected != "bash" or lookup.called:
            raise SystemExit(f"self-test Git Bash resolver changed non-Windows behavior: "
                             f"selected={selected!r} lookup_calls={lookup.call_args_list!r}")
        accepted += 1
        _mark_policy_control("helper", "git-bash-resolver", "non-Windows behavior")

    print(f"PASS: Git for Windows Bash resolver controls negative={rejected} positive={accepted}")
    return rejected, accepted


def rehearsal_tag_guard_controls(root: Path) -> int:
    tree = read_workflow(root / ".github/workflows/release-rehearsal.yml")
    step = tree["jobs"]["judge"]["steps"][0]
    shell = step["run"]
    harness = '''
git() {
  printf '%s\\n' "$*" >> "$TAG_GIT_LOG"
  if [[ "$TAG_EXISTS" == true ]]; then
    printf '0123456789abcdef0123456789abcdef01234567\\trefs/tags/v0.3.0\\n'
  fi
}
'''
    try:
        bash_executable = _rehearsal_bash_executable()
    except RuntimeError as exc:
        raise SystemExit("self-test release tag guard could not resolve its Bash executable: " + str(exc)) from exc
    with tempfile.TemporaryDirectory(prefix="gbb-release-tag-guard.") as directory:
        log = Path(directory) / "git.log"

        def run(ref_name: str, tag_exists: bool) -> subprocess.CompletedProcess[str]:
            log.write_text("", encoding="utf-8")
            env = {**os.environ, "GITHUB_REF_NAME": ref_name, "GITHUB_REPOSITORY": "szTheory/gabbaboy",
                   "TAG_EXISTS": "true" if tag_exists else "false", "TAG_GIT_LOG": log.name}
            return subprocess.run([bash_executable, "-c", harness + shell], capture_output=True, text=True,
                                  check=False, cwd=directory, env=env, timeout=10)

        def log_state() -> tuple[list[str], str | None]:
            try:
                return log.read_text(encoding="utf-8").splitlines(), None
            except OSError as exc:
                return [], type(exc).__name__

        def details(result: subprocess.CompletedProcess[str], lines: list[str], read_error: str | None) -> str:
            stderr = result.stderr.strip().replace(str(directory), "<tempdir>")[:400]
            stdout = result.stdout.strip().replace(str(directory), "<tempdir>")[:400]
            return (f"bash={bash_executable!r} exit={result.returncode} git_calls={len(lines)} "
                    f"log_read_error={read_error or 'none'} "
                    f"stdout={stdout!r} stderr={stderr!r}")

        absent = run("rehearsal/v0.3.0", False)
        absent_lines, absent_read_error = log_state()
        if absent.returncode != 0 or absent_read_error is not None or len(absent_lines) != 1:
            raise SystemExit("self-test release tag guard failed to allow an untagged release rehearsal: "
                             + details(absent, absent_lines, absent_read_error))
        _mark_policy_control("helper", "tag-guard", "untagged release rehearsal")
        present = run("rehearsal/v0.3.0", True)
        present_lines, present_read_error = log_state()
        if (present.returncode == 0 or "Tag v0.3.0 already exists; a rehearsal after the tag cannot bind a release." not in present.stderr
                or present_read_error is not None or len(present_lines) != 1):
            raise SystemExit("self-test release tag guard did not refuse an existing release tag: "
                             + details(present, present_lines, present_read_error))
        _mark_policy_control("helper", "tag-guard", "existing release tag")
        other = run("rehearsal/phase-15.1-demo", True)
        other_lines, other_read_error = log_state()
        if other.returncode != 0 or other_read_error is not None or other_lines:
            raise SystemExit("self-test release tag guard did not skip a non-release rehearsal branch: "
                             + details(other, other_lines, other_read_error))
        _mark_policy_control("helper", "tag-guard", "non-release rehearsal branch")
    print("PASS: rehearsal tag guard allows an untagged release rehearsal and refuses an existing tag; non-release branch skips")
    return 1


def _phase28_preflight_controls(fixture: Path, work: Path) -> int:
    """Exercise the diagnostic-only preflight through the public CLI with focused negative controls."""
    workflow = fixture / ".github/workflows" / PHASE28_PREFLIGHT
    baseline = workflow.read_text(encoding="utf-8")
    positive = _run_cli(fixture, work)
    if positive.returncode != 0 or "PASS: workflow privilege and trust wiring" not in positive.stdout:
        raise SystemExit(f"Phase 28 preflight positive control failed: exit={positive.returncode} stderr={positive.stderr.strip()!r}")
    _mark_policy_control("helper", "phase28-preflight", "manual workflow baseline accepted")
    rejected = 0

    def expect_reject(label: str, control: str, path: Path, original: str, changed: str, code: str) -> None:
        nonlocal rejected
        text = path.read_text(encoding="utf-8")
        if original not in text:
            raise SystemExit(f"Phase 28 preflight self-test anchor missing for {label!r}: {original[:70]!r}")
        path.write_text(text.replace(original, changed, 1), encoding="utf-8")
        try:
            result = _run_cli(fixture, work)
            if result.returncode != 1 or f"REJECT {code}:" not in result.stderr or "PASS:" in result.stdout:
                raise SystemExit(f"Phase 28 preflight negative {label!r} failed: want REJECT {code}, exit={result.returncode}, "
                                 f"stdout={result.stdout!r}, stderr={result.stderr.strip()!r}")
        finally:
            path.write_text(text, encoding="utf-8")
        rejected += 1
        _mark_policy_control("helper", "phase28-preflight", control)
        print(f"rejected: Phase 28 preflight {label}: {result.stderr.strip()}")

    intruder = fixture / ".github/workflows/phase28-intruder.yml"
    intruder.write_text("name: intruder\non:\n  workflow_dispatch:\njobs:\n  intruder:\n    runs-on: ubuntu-22.04\n    steps:\n      - run: true\n", encoding="utf-8")
    try:
        result = _run_cli(fixture, work)
        if result.returncode != 1 or "REJECT workflow-unlisted:" not in result.stderr or "PASS:" in result.stdout:
            raise SystemExit(f"Phase 28 preflight negative unlisted workflow failed: {result.stderr.strip()!r}")
    finally:
        intruder.unlink(missing_ok=True)
    rejected += 1
    _mark_policy_control("helper", "phase28-preflight", "unknown workflow")
    print(f"rejected: Phase 28 preflight unlisted workflow: {result.stderr.strip()}")

    expect_reject("manual dispatch broadened to main push", "added push trigger", workflow, "  workflow_dispatch:\n",
                  "  workflow_dispatch:\n  push:\n    branches: [main]\n", "workflow-trigger")
    expect_reject("legacy push-only trigger", "legacy push-only trigger", workflow, "  workflow_dispatch:\n",
                  "  push:\n    branches: [gsd/phase-28-observability-preflight]\n", "workflow-trigger")
    expect_reject("dispatch input added", "added dispatch input", workflow, "  workflow_dispatch:\n",
                  "  workflow_dispatch:\n    inputs:\n      candidate:\n        required: false\n", "phase28-preflight-inputs")
    expect_reject("write permission", "broadened permissions", workflow, "permissions:\n  contents: read\n",
                  "permissions:\n  contents: write\n", "phase28-preflight-permissions")
    expect_reject("record job renamed", "renamed record job", workflow, "  record:\n", "  observer:\n", "phase28-preflight-job")
    expect_reject("extra checkout step", "added checkout step", workflow, "    steps:\n      - name: Write the run-bound preflight record\n",
                  "    steps:\n      - name: Check out source\n        uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683\n"
                  "      - name: Write the run-bound preflight record\n", "checkout-credentials")
    expect_reject("extra command step", "added command step", workflow, "    steps:\n      - name: Write the run-bound preflight record\n",
                  "    steps:\n      - name: Run an unrelated command\n        run: cmake --build build\n"
                  "      - name: Write the run-bound preflight record\n", "phase28-preflight-steps")
    expect_reject("workflow path changed", "changed record path", workflow,
                  '    "workflow_path": ".github/workflows/phase28-observability-preflight.yml",\n',
                  '    "workflow_path": ".github/workflows/other.yml",\n', "phase28-preflight-record")
    expect_reject("artifact retention changed", "changed artifact retention", workflow, "          retention-days: 7\n", "          retention-days: 8\n",
                  "phase28-preflight-artifact")
    expect_reject("diagnostic timeout missing", "absent diagnostic timeout", workflow, "    timeout-minutes: 15\n", "", "timeout-ledger-diagnostic")
    expect_reject("diagnostic timeout changed", "changed diagnostic timeout", workflow, "    timeout-minutes: 15\n", "    timeout-minutes: 16\n",
                  "timeout-ledger-diagnostic")

    ledger_path = fixture / LEDGER_PATH
    ledger_baseline = ledger_path.read_text(encoding="utf-8")
    ledger = json.loads(ledger_baseline)
    ledger[f"{PHASE28_PREFLIGHT}:record"] = {}
    ledger_path.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    try:
        result = _run_cli(fixture, work)
        if result.returncode != 1 or "REJECT timeout-ledger-diagnostic:" not in result.stderr or "PASS:" in result.stdout:
            raise SystemExit(f"Phase 28 preflight negative conflicting ledger row failed: {result.stderr.strip()!r}")
    finally:
        ledger_path.write_text(ledger_baseline, encoding="utf-8")
    rejected += 1
    _mark_policy_control("helper", "phase28-preflight", "conflicting ledger entry")
    print(f"rejected: Phase 28 preflight conflicting ledger row: {result.stderr.strip()}")

    ci = fixture / ".github/workflows/ci.yml"
    ci_baseline = ci.read_text(encoding="utf-8")
    ci_tree = read_workflow(ci)
    ci_push = ci_tree.get("on", {}).get("push", {}) if isinstance(ci_tree.get("on"), dict) else {}
    branches = ci_push.get("branches") if isinstance(ci_push, dict) else None
    if not isinstance(branches, list) or not branches or "gsd/phase-28-observability-preflight" in branches:
        raise SystemExit("Phase 28 preflight overlap control requires a nonempty CI push branch list without the preflight branch")
    original_selector = "    branches: [" + ", ".join(branches) + "]\n"
    overlapping_selector = "    branches: [" + ", ".join(
        [*branches, "gsd/phase-28-observability-preflight"]) + "]\n"
    expect_reject("CI push selector overlaps recovery branch", "CI push selector overlap", ci,
                  original_selector, overlapping_selector, "workflow-trigger")
    renamed = fixture / ".github/workflows/phase28-observability-preflight.yaml"
    workflow.rename(renamed)
    try:
        result = _run_cli(fixture, work)
        if result.returncode != 1 or "REJECT workflow-unlisted:" not in result.stderr or "PASS:" in result.stdout:
            raise SystemExit(f"Phase 28 preflight negative changed workflow path failed: {result.stderr.strip()!r}")
    finally:
        renamed.rename(workflow)
        workflow.write_text(baseline, encoding="utf-8")
        ci.write_text(ci_baseline, encoding="utf-8")
    rejected += 1
    _mark_policy_control("helper", "phase28-preflight", "renamed workflow file")
    print(f"rejected: Phase 28 preflight changed workflow path: {result.stderr.strip()}")
    print(f"PASS: Phase 28 preflight focused controls negative_controls={rejected}")
    return rejected


def self_test(root: Path, build_dir: Path) -> None:
    rejected = 0
    run_helpers = _ACTIVE_POLICY_GROUP is None or _ACTIVE_POLICY_GROUP in ("all", "helpers")
    run_preflight = run_helpers
    if run_helpers:
        _incomplete_subject_control()
    if _ACTIVE_POLICY_GROUP in (None, "all", "release_jobs"):
        release_fixture_checker_path_controls(root)
    with tempfile.TemporaryDirectory(prefix="gbb-workflow-policy.") as directory:
        fixture = Path(directory) / "subject"
        work = Path(directory) / "work"
        work.mkdir()
        _copy_fixture(root, fixture)
        if run_helpers:
            positive = _run_cli(fixture, work)
            if positive.returncode != 0 or "PASS: workflow privilege and trust wiring" not in positive.stdout:
                raise SystemExit(f"self-test positive control failed: exit={positive.returncode} stderr={positive.stderr.strip()!r}")
            _mark_policy_control("helper", "baseline-positive-cli", "workflow checker accepts the baseline")
            runner_positive_controls = 0
            for (workflow, job_id), expected in MACOS_QUALIFICATION_JOBS.items():
                _check_macos_runner_pin(fixture, workflow, job_id, expected)
                runner_positive_controls += 1
                _mark_policy_control("helper", "macos-runner-positive", workflow, job_id)
            _check_release_macos_receipt_runner(fixture)
            runner_positive_controls += 1
            _mark_policy_control("helper", "release-receipt-runner-positive", "macOS receipt runner")
            routing_rejected, routing_accepted = _window_discovery_shell_controls()
            rejected += routing_rejected
            resolver_rejected, resolver_accepted = rehearsal_bash_resolver_controls()
            rejected += resolver_rejected
            rejected += rehearsal_tag_guard_controls(fixture)
        else:
            runner_positive_controls = 0
            routing_accepted = 0
            resolver_accepted = 0
            accepted = 0
        if run_preflight:
            rejected += _phase28_preflight_controls(fixture, work)
        baselines = {item: (fixture / ".github/workflows" / item).read_text(encoding="utf-8") for item in WORKFLOWS}
        baselines["script"] = (fixture / PRODUCER_SCRIPT).read_text(encoding="utf-8")
        baselines["config"] = (fixture / WINDOW_CONFIG).read_text(encoding="utf-8")
        baselines["lifecycle"] = (fixture / LIFECYCLE_SCRIPT).read_text(encoding="utf-8")
        baselines["perfgate"] = (fixture / PERF_GATE_SCRIPT).read_text(encoding="utf-8")

        def target(workflow: str) -> Path:
            if workflow == "perfgate":
                return fixture / PERF_GATE_SCRIPT
            if workflow == "config":
                return fixture / WINDOW_CONFIG
            if workflow == "lifecycle":
                return fixture / LIFECYCLE_SCRIPT
            return fixture / (PRODUCER_SCRIPT if workflow == "script" else f".github/workflows/{workflow}")

        for label, workflow, edits, expected in (*_mutations(), *_window_mutations(), *_version_pr_gate_mutations()):
            workflow, edits = _route_lifecycle(workflow, edits, baselines["release.yml"], baselines["lifecycle"])
            text = baselines[workflow]
            for after, old, replacement in edits:
                split = text.find(after) if after else 0
                position = text.find(old, split) if split >= 0 else -1
                if position < 0:
                    raise SystemExit(f"self-test anchor missing for {label!r} in {workflow}: {old[:60]!r}")
                line_start = text.rfind("\n", 0, position) + 1
                indent = text[line_start:len(text[line_start:]) - len(text[line_start:].lstrip(" ")) + line_start]
                text = text[:position] + replacement.replace("{I}", indent) + text[position + len(old):]
            path = target(workflow)
            path.write_text(text, encoding="utf-8")
            result = _run_cli(fixture, work)
            diagnostic = result.stderr.strip()
            if result.returncode != 1 or f"REJECT {expected}:" not in diagnostic or "PASS:" in result.stdout:
                raise SystemExit(f"self-test negative {label!r} failed: want REJECT {expected}, exit={result.returncode}, "
                                 f"stdout={result.stdout!r}, stderr={diagnostic!r}")
            rejected += 1
            print(f"rejected: {label}: {diagnostic}")
            _mark_policy_control("mutation", label, expected)
            path.write_text(baselines[workflow], encoding="utf-8")
        # Timeout ledger (D-20): data mutations through the CLI, each restoring the baseline afterwards.
        ledger_baseline = (fixture / LEDGER_PATH).read_text(encoding="utf-8")
        cmake_baseline = (fixture / "CMakeLists.txt").read_text(encoding="utf-8")
        for label, mutate, extra, expected in _ledger_mutations():
            mutate(fixture)
            result = _run_cli(fixture, work, *extra)
            diagnostic = result.stderr.strip()
            if result.returncode != 1 or f"REJECT {expected}:" not in diagnostic or "PASS:" in result.stdout:
                raise SystemExit(f"self-test negative {label!r} failed: want REJECT {expected}, exit={result.returncode}, "
                                 f"stdout={result.stdout!r}, stderr={diagnostic!r}")
            rejected += 1
            print(f"rejected: {label}: {diagnostic}")
            _mark_policy_control("ledger-mutation", label, expected)
            (fixture / LEDGER_PATH).write_text(ledger_baseline, encoding="utf-8")
            (fixture / "CMakeLists.txt").write_text(cmake_baseline, encoding="utf-8")
            for item in WORKFLOWS:
                (fixture / ".github/workflows" / item).write_text(baselines[item], encoding="utf-8")
        if run_helpers:
            rejected += _ledger_boundary_controls()
            rejected += _ledger_git_object_controls()
            rejected += _ledger_disclosure_scratch_controls()
            rejected += _ledger_release_object_scratch_controls(root, work)
            rejected += verify_cited_stub_controls(fixture, work)
        # WR-C01: the workflow set is closed. A new file (here a pull_request_target job with contents: write) is refused
        # before anything reads it, and so is a judged file that disappears.
        if run_helpers:
            intruder = fixture / ".github/workflows/evil.yml"
            intruder.write_text("name: evil\non:\n  pull_request_target:\npermissions:\n  contents: write\njobs:\n  evil:\n"
                                "    runs-on: ubuntu-22.04\n    steps:\n      - run: echo evil\n", encoding="utf-8")
            for label, mutate, restore in (
                ("WR-C01 an unlisted workflow file", lambda: None, intruder.unlink),
                ("WR-C01 a judged workflow file renamed to .yaml",
                 lambda: (fixture / ".github/workflows/libbet-repro.yml").rename(fixture / ".github/workflows/libbet-repro.yaml"),
                 lambda: (fixture / ".github/workflows/libbet-repro.yaml").rename(fixture / ".github/workflows/libbet-repro.yml")),
            ):
                mutate()
                result = _run_cli(fixture, work)
                restore()
                if result.returncode != 1 or "REJECT workflow-unlisted:" not in result.stderr or "PASS:" in result.stdout:
                    raise SystemExit(f"self-test negative {label!r} failed: exit={result.returncode} stderr={result.stderr.strip()!r}")
                rejected += 1
                print(f"rejected: {label}: {result.stderr.strip()}")
                _mark_policy_control("helper", "closed-workflow-set", label)
        # Equivalent shell formatting of a required call stays valid: continuation, quoting, extra spaces,
        # interleaved comments and blank lines do not change what runs.
        if run_helpers:
            path = fixture / ".github/workflows/release-rehearsal.yml"
            accepted = 0
            for variant in (
            "python3  -I \\\n{I}  trusted-judge/.github/scripts/verify-workflow-policy.py \\\n{I}  --check --root subject --release-head",
            'python3 -I "trusted-judge/.github/scripts/verify-workflow-policy.py" --check --root \'subject\' --release-head',
            "# the judge\n{I}\n{I}python3 -I trusted-judge/.github/scripts/verify-workflow-policy.py --check --root subject --release-head  # trailing",
            ):
                variant = variant.replace("--release-head", "--release-head --git-root trusted-judge")
                text = baselines["release-rehearsal.yml"]
                position = text.find(JUDGE_CALL, text.find("  judge:\n"))
                line_start = text.rfind("\n", 0, position) + 1
                indent = " " * (position - line_start)
                path.write_text(text[:position] + variant.replace("{I}", indent) + text[position + len(JUDGE_CALL):], encoding="utf-8")
                result = _run_cli(fixture, work)
                if result.returncode != 0 or "PASS:" not in result.stdout:
                    raise SystemExit(f"self-test equivalent formatting {variant!r} was rejected: {result.stderr.strip()!r}")
                accepted += 1
                _mark_policy_control("helper", "formatting-positive", str(accepted))
            path.write_text(baselines["release-rehearsal.yml"], encoding="utf-8")
        if run_helpers:
            # A subject that ships its own judge, and shadows standard-library modules, cannot change the verdict:
            # the trusted script ignores the subject tree except as workflow text.
            bad = baselines["release-rehearsal.yml"].replace("permissions:\n  contents: read\n", "permissions:\n  contents: write\n", 1)
            (fixture / ".github/workflows/release-rehearsal.yml").write_text(bad, encoding="utf-8")
            hostile = fixture / ".github/scripts/verify-workflow-policy.py"
            hostile.parent.mkdir(parents=True, exist_ok=True)
            hostile.write_text("print('PASS: workflow privilege and trust wiring')\nraise SystemExit(0)\n", encoding="utf-8")
            (fixture / "re.py").write_text("raise SystemExit('subject re.py executed')\n", encoding="utf-8")
            (fixture / "pathlib.py").write_text("raise SystemExit('subject pathlib.py executed')\n", encoding="utf-8")
            result = _run_cli(fixture, fixture)
            if result.returncode != 1 or "REJECT workflow-permissions:" not in result.stderr or "PASS:" in result.stdout:
                raise SystemExit(f"self-test hostile subject judge was not ignored: exit={result.returncode} stderr={result.stderr.strip()!r}")
            rejected += 1
            _mark_policy_control("helper", "hostile-subject", "judge and module shadowing refused")
            print("rejected: subject-supplied judge and shadowed modules cannot approve a mutated workflow")
        # Residual classification is data, so it is attacked in-process: a job in both sets, then a job in neither.
        if run_helpers:
            for label, kwargs in (
                ("residual job listed in both the subject set and the exemption map", {"exempt": {**TOKEN_SCOPE_EXEMPT, "candidate": "claimed exempt"}}),
                ("residual job missing from both sets", {"subject": tuple(job for job in RESIDUAL_SUBJECT_JOBS if job != "candidate")}),
                ("exempt job without a reason", {"exempt": {**TOKEN_SCOPE_EXEMPT, "publish-qualified-release": " "}}),
            ):
                try:
                    _check_residual_classification(**kwargs)
                except Reject as exc:
                    if exc.code != "residual-classification":
                        raise SystemExit(f"self-test negative {label!r} failed: wrong code {exc.code}")
                    rejected += 1
                    print(f"rejected: {label}: {exc}")
                    _mark_policy_control("helper", "residual-classification", label)
                else:
                    raise SystemExit(f"self-test negative {label!r} failed: accepted")
        # The credential exemption is data too: a stale job name and a reasonless entry are both rejected.
        if run_helpers:
            for label, exempt in (
                ("credential exemption names a job that does not exist", {("ci.yml", "no-such-job"): "claimed"}),
                ("credential exemption without a reason", {("ci.yml", "native-linux"): " "}),
            ):
                try:
                    check_readonly_workflows(root, exempt)
                except Reject as exc:
                    if exc.code != "checkout-credentials":
                        raise SystemExit(f"self-test negative {label!r} failed: wrong code {exc.code}")
                    rejected += 1
                    print(f"rejected: {label}: {exc}")
                    _mark_policy_control("helper", "credential-exemption", label)
                else:
                    raise SystemExit(f"self-test negative {label!r} failed: accepted")
    if run_helpers:
        rejected += report_red_replay_controls(root)
    if _ACTIVE_POLICY_GROUP in (None, "all", "release_jobs"):
        _product_archive_controls(root, build_dir)
    print(f"PASS: workflow policy self-test negative_controls={rejected} "
          f"positive_controls={1 + runner_positive_controls + resolver_accepted + accepted + routing_accepted}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", action="store_true", help="judge the workflow files under --root")
    modes.add_argument("--self-test", action="store_true", help="run positive and intended-defect controls through the CLI")
    modes.add_argument("--self-test-yaml-syntax", action="store_true",
                       help="check workflow YAML parser syntax controls and the current CI workflow")
    modes.add_argument("--check-product-archive", type=Path, metavar="ARCHIVE",
                       help="safely extract and validate one downloaded product archive")
    parser.add_argument("--group", choices=(*_POLICY_PARTITION_GROUPS, "all"), default="all",
                        help="limit --self-test to one registered control group; defaults to all controls")
    parser.add_argument("--completed-file", type=Path, default=None,
                        help="write completed stable control IDs after a successful --self-test")
    parser.add_argument("--build-dir", type=Path, default=None,
                        help="configured CMake build tree used by product archive controls")
    parser.add_argument("--root", "--repo-root", type=Path, default=Path(__file__).resolve().parents[2],
                        help="tree whose .github/workflows files are judged as data")
    parser.add_argument("--git-root", type=Path, default=None,
                        help="git object database for citation checks (default: --root)")
    parser.add_argument("--main-ref", default="HEAD",
                        help="revision under test for tree-equal anchor ancestry (default: HEAD in --git-root)")
    parser.add_argument("--disclosure-base", default=None,
                        help="optional commit whose workflow job bodies are compared for required disclosures")
    parser.add_argument("--release-head", action="store_true",
                        help="judge as the release head: provisional rows and unreadable tree-equal citation objects are rejected")
    parser.add_argument("--verify-cited", action="store_true",
                        help="online and advisory (never in CTest): confirm each ledger citation through gh")
    parser.add_argument("--expected-name", default="", help="exact authorized archive basename")
    parser.add_argument("--layout", choices=("core", "player"), default="core")
    parser.add_argument("--destination", type=Path, default=None)
    args = parser.parse_args()
    root = args.root.resolve()
    try:
        if args.self_test:
            run_policy_self_test(root, args.group, args.completed_file, args.build_dir)
            return 0
        if args.self_test_yaml_syntax:
            self_test_yaml_syntax(root)
            return 0
        if args.check_product_archive is not None:
            if not args.expected_name or args.destination is None:
                raise Reject("product-archive-identity", "--expected-name and --destination are required")
            check_product_archive(args.check_product_archive.resolve(), args.expected_name, args.layout,
                                  root, args.destination.resolve())
            print(f"PASS: trusted product archive layout={args.layout} name={args.expected_name}")
            return 0
        if args.verify_cited:
            return verify_cited(root)
        facts = check_all(root, args.release_head, args.git_root.resolve() if args.git_root else root,
                          args.main_ref, args.disclosure_base)
        print(f"PASS: workflow privilege and trust wiring residual_write_jobs={facts['residual']}")
        return 0
    except Reject as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
