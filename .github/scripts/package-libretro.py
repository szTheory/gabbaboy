#!/usr/bin/env python3
"""Build and verify the exact Linux libretro release package."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path


TRUSTED_ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = "gabbaboy-libretro-linux-x64.tar.gz"
CHECKSUM = ARCHIVE + ".sha256"
RECEIPT = "gabbaboy-libretro-linux-x64-build-receipt.json"
MODULE = "gabbaboy_libretro.so"
INFO = "gabbaboy_libretro.info"
NOTICE = "libretro.h.notice.md"
PREFIX = "installed-prefix"
PRODUCT_FILES = ("LICENSE", MODULE, INFO, NOTICE)
MAX_ARCHIVE_BYTES = 8 * 1024 * 1024
MAX_RECEIPT_BYTES = 16 * 1024


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *args], text=True, timeout=20)


def source_version(root: Path, revision: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("expected a full, lower-case source commit")
    if git(root, "rev-parse", f"{revision}^{{commit}}").strip() != revision:
        raise ValueError("source revision must name an exact commit")
    source = git(root, "show", f"{revision}:CMakeLists.txt")
    matches = re.findall(r"^project\(GabbaBoy VERSION (\d+\.\d+\.\d+) LANGUAGES C\)", source, re.M)
    if len(matches) != 1:
        raise ValueError("source version could not be determined")
    return matches[0]


def read_bytes(path: Path, limit: int) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected a regular file: {path.name}")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError(f"file outside size limit: {path.name}")
    return data


def run_checker(path: str, *args: str) -> None:
    subprocess.run([sys.executable, "-I", "-B", str(TRUSTED_ROOT / path), *args], check=True, timeout=90)


def check_tree(tree: Path, version: str, inventory: Path, *, load: bool = False) -> dict:
    run_checker("tests/scripts/verify-fixture-admission.py", "--check-product-tree", str(tree),
                "--layout", "libretro", "--repo-root", str(TRUSTED_ROOT), "--write-inventory", str(inventory))
    run_checker("tests/scripts/verify-libretro-module.py", str(tree / MODULE), str(tree / INFO),
                *("--load",) if load else ())
    info = read_bytes(tree / INFO, 64 * 1024).decode("utf-8")
    versions = re.findall(r'^\s*display_version\s*=\s*"([^"\r\n]+)"\s*$', info, re.M)
    if versions != [version]:
        raise ValueError("core info version differs from exact source")
    return json.loads(read_bytes(inventory, MAX_RECEIPT_BYTES))


def receipt_bytes(revision: str, version: str, digest: str, inventory: dict) -> bytes:
    receipt = {"schema_version": 1, "source_revision": revision, "version": version, "result": "passed",
               "archive": ARCHIVE, "archive_sha256": digest, "product_inventory": inventory}
    return (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8")


def checksum_bytes(digest: str) -> bytes:
    return f"{digest}  {ARCHIVE}\n".encode("ascii")


def verify(directory: Path, revision: str, version: str) -> None:
    archive = directory / ARCHIVE
    digest = hashlib.sha256(read_bytes(archive, MAX_ARCHIVE_BYTES)).hexdigest()
    if read_bytes(directory / CHECKSUM, 256) != checksum_bytes(digest):
        raise ValueError("archive checksum differs from its sidecar")
    with tempfile.TemporaryDirectory(prefix="gabbaboy-libretro-verify-") as temporary:
        work = Path(temporary)
        extract = work / "extracted"
        run_checker(".github/scripts/safe_extract_package.py", str(archive), str(extract))
        if hashlib.sha256(read_bytes(archive, MAX_ARCHIVE_BYTES)).hexdigest() != digest:
            raise ValueError("archive bytes changed during verification")
        inventory = check_tree(extract / PREFIX, version, work / "inventory.json")
    if read_bytes(directory / RECEIPT, MAX_RECEIPT_BYTES) != receipt_bytes(revision, version, digest, inventory):
        raise ValueError("archive, source or extracted file identity differs from its build receipt")
    print(f"PASS: libretro release package version={version} source={revision} sha256={digest}")


def pack(tree: Path, archive: Path, epoch: int) -> None:
    with archive.open("xb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w", format=tarfile.USTAR_FORMAT) as bundle:
            directory = tarfile.TarInfo(PREFIX)
            directory.type = tarfile.DIRTYPE
            directory.mode = 0o755
            directory.mtime = epoch
            bundle.addfile(directory)
            for name in sorted(PRODUCT_FILES):
                path = tree / name
                info = tarfile.TarInfo(f"{PREFIX}/{name}")
                info.mode = 0o644
                info.mtime = epoch
                with path.open("rb") as source:
                    info.size = path.stat().st_size
                    bundle.addfile(info, source)


def build(root: Path, output: Path, revision: str, version: str) -> None:
    if root != TRUSTED_ROOT or git(root, "rev-parse", "HEAD").strip() != revision:
        raise ValueError("build and verification tools must come from the exact source checkout")
    if git(root, "status", "--porcelain", "--untracked-files=all", "--", "CMakeLists.txt", "cmake", "src",
           "include", "fixtures", "LICENSE", "THIRD_PARTY_NOTICES.md", ".github/scripts", "tests/scripts"):
        raise ValueError("build inputs or verification tools contain staged, modified or untracked paths")
    if output.exists() or output.is_symlink():
        raise ValueError("package output directory already exists")
    epoch = int(git(root, "show", "-s", "--format=%ct", revision).strip())
    with tempfile.TemporaryDirectory(prefix=".gabbaboy-libretro-build-", dir=output.parent) as temporary:
        work = Path(temporary)
        build_dir = work / "build"
        subprocess.run(["cmake", "-S", str(root), "-B", str(build_dir), "-G", "Ninja",
                        "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_TESTING=OFF", "-DGABBABOY_BUILD_LIBRETRO=ON"],
                       check=True, timeout=120)
        subprocess.run(["cmake", "--build", str(build_dir), "--parallel", "2", "--target", "gabbaboy_libretro"],
                       check=True, timeout=180)
        tree = work / "stage"
        tree.mkdir()
        for source in (root / "LICENSE", root / "src/libretro" / NOTICE, build_dir / MODULE, build_dir / INFO):
            shutil.copyfile(source, tree / source.name)
        inventory = check_tree(tree, version, work / "inventory.json", load=True)
        assets = work / "assets"
        assets.mkdir()
        archive = assets / ARCHIVE
        pack(tree, archive, epoch)
        digest = hashlib.sha256(read_bytes(archive, MAX_ARCHIVE_BYTES)).hexdigest()
        (assets / CHECKSUM).write_bytes(checksum_bytes(digest))
        (assets / RECEIPT).write_bytes(receipt_bytes(revision, version, digest, inventory))
        verify(assets, revision, version)
        assets.rename(output)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("build", "verify"))
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    try:
        root = args.source_root.resolve(strict=True)
        directory = args.directory.absolute()
        version = source_version(root, args.source_sha)
        if args.mode == "build":
            build(root, directory, args.source_sha, version)
        else:
            verify(directory, args.source_sha, version)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"REJECT: libretro release package: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
