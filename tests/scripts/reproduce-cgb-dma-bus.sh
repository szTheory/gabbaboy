#!/usr/bin/env bash
# Reproduce the CGB OAM DMA bus ROMs with the pinned RGBDS: the project's bus guest (bus-cgb.gb,
# bus-dmg-header.gb) and the ported gbc-hw-tests program (dma-valid-sources-cgb.gb,
# dma-valid-sources-compat.gb). Normal build and test runs consume the checked-in, digest-verified
# bytes; nothing is downloaded from the upstream repository.
set -euo pipefail

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
repo_root=$(cd "$script_dir/../.." && pwd -P)
cd "$repo_root"

work_dir=$(mktemp -d "${TMPDIR:-/tmp}/gabbaboy-cgb-dma-bus.XXXXXXXX")
cleanup() { rm -rf -- "$work_dir"; }
trap cleanup EXIT

for tool in rgbasm rgblink rgbfix; do
  command -v "$tool" >/dev/null || {
    echo "required RGBDS tool is not installed: $tool (expected v1.0.1)" >&2
    exit 1
  }
  version_line=$("$tool" --version | sed -n '1p')
  [[ "$version_line" == "$tool v1.0.1" ]] || {
    echo "$tool version mismatch: expected v1.0.1, got ${version_line:-<empty>}" >&2
    exit 1
  }
done

rgbasm -o "$work_dir/bus.o" fixtures/cgb-dma-bus/bus.asm
rgblink -p 0xFF -o "$work_dir/bus.gb" "$work_dir/bus.o"
cp "$work_dir/bus.gb" "$work_dir/bus-cgb.gb"
cp "$work_dir/bus.gb" "$work_dir/bus-dmg-header.gb"
# -f hg fixes the header and global checksums without writing the logo.
rgbfix -c -f hg -m 0x1A -r 0x02 -p 0xFF "$work_dir/bus-cgb.gb"
rgbfix -f hg -m 0x1A -r 0x02 -p 0xFF "$work_dir/bus-dmg-header.gb"

# The ported test sets its own header fields; its two variants differ only in the CGB flag.
rgbasm -o "$work_dir/cgb.o" fixtures/cgb-dma-bus/dma-valid-sources.asm
rgbasm -D COMPAT_MODE -o "$work_dir/compat.o" fixtures/cgb-dma-bus/dma-valid-sources.asm
rgblink -p 0xFF -o "$work_dir/dma-valid-sources-cgb.gb" "$work_dir/cgb.o"
rgblink -p 0xFF -o "$work_dir/dma-valid-sources-compat.gb" "$work_dir/compat.o"
rgbfix -f hg -p 0xFF "$work_dir/dma-valid-sources-cgb.gb"
rgbfix -f hg -p 0xFF "$work_dir/dma-valid-sources-compat.gb"

python3 -I - "$repo_root" "$work_dir" <<'PY'
import hashlib
import json
import os
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
work = pathlib.Path(sys.argv[2])
fixture = root / 'fixtures/cgb-dma-bus'
manifest = json.loads((fixture / 'manifest.json').read_text())
reference = json.loads((root / 'fixtures/mbc5-banking/manifest.json').read_text())

# file -> (CGB flag, cartridge type, RAM size code)
ROMS = {
    'bus-cgb.gb': (0x80, 0x1A, 0x02),
    'bus-dmg-header.gb': (0x00, 0x1A, 0x02),
    'dma-valid-sources-cgb.gb': (0xC0, 0x1B, 0x03),
    'dma-valid-sources-compat.gb': (0x00, 0x1B, 0x03),
}

def fail(message):
    raise SystemExit(message)

build = manifest.get('build', {})
ref = reference.get('build', {})
for key in ('assembler', 'version', 'archive', 'archive_sha256', 'ci_archive', 'ci_archive_sha256'):
    if build.get(key) != ref.get(key):
        fail(f'CGB DMA bus build pin {key} differs from the established MBC5 banking pin')
if build.get('version') != '1.0.1':
    fail('manifest must pin RGBDS v1.0.1')
if manifest.get('id') != 'cgb-dma-bus' or manifest.get('source') != 'bus.asm':
    fail('manifest does not identify the CGB DMA bus fixture source')
if manifest.get('source_identity') != 'Original GabbaBoy project-authored assembly':
    fail('fixture source identity is not project-owned')
if not manifest.get('license', '').startswith('MIT;') or not (fixture / 'LICENSE.txt').is_file():
    fail('fixture redistribution notice or MIT license declaration is missing')
if 'not itself hardware evidence' not in manifest.get('evidence_class', ''):
    fail('fixture evidence class must exclude hardware proof for the authored guest')
if not manifest.get('protocol') or not manifest.get('scope_limits'):
    fail('fixture protocol and scope limits must be recorded')

source_sha = hashlib.sha256((fixture / manifest['source']).read_bytes()).hexdigest()
if source_sha != manifest.get('source_sha256'):
    fail(f'assembly source SHA-256 mismatch: manifest={manifest.get("source_sha256")} actual={source_sha}')
if manifest.get('ported_source') != 'dma-valid-sources.asm':
    fail('manifest does not identify the ported test source')
ported_sha = hashlib.sha256((fixture / manifest['ported_source']).read_bytes()).hexdigest()
if ported_sha != manifest.get('ported_source_sha256'):
    fail(f'ported source SHA-256 mismatch: manifest={manifest.get("ported_source_sha256")} actual={ported_sha}')
for item in manifest.get('third_party', {}).get('upstream_files', []):
    vendored = item.get('vendored_as')
    if vendored and hashlib.sha256((fixture / vendored).read_bytes()).hexdigest() != item.get('sha256'):
        fail(f'{vendored}: differs from the recorded upstream file')

entries = manifest.get('fixtures', [])
if [e.get('file') for e in entries] != list(ROMS):
    fail(f'manifest fixtures[] must list {", ".join(ROMS)} in that order')
for entry in entries:
    name = entry['file']
    rebuilt = (work / name).read_bytes()
    checked_in = (fixture / name).read_bytes()
    actual_sha = hashlib.sha256(rebuilt).hexdigest()
    if entry.get('size_bytes') != 32768 or len(rebuilt) != 32768 or len(checked_in) != 32768:
        fail(f'{name}: rebuilt and checked-in ROMs must be exactly 32 KiB')
    if actual_sha != entry.get('sha256'):
        fail(f'{name}: rebuilt SHA-256 mismatch: manifest={entry.get("sha256")} actual={actual_sha}')
    if hashlib.sha256(checked_in).hexdigest() != entry['sha256'] or rebuilt != checked_in:
        fail(f'{name}: rebuilt ROM differs from the checked-in bytes or manifest digest')
    flag, cartridge_type, ram_size = ROMS[name]
    if (rebuilt[0x143], rebuilt[0x147], rebuilt[0x148], rebuilt[0x149]) != (flag, cartridge_type, 0x00, ram_size):
        fail(f'{name}: header is not the expected 32 KiB image with CGB flag {flag:#04x}')
    if rebuilt[0x104:0x134] != bytes(48):
        fail(f'{name}: the header logo bytes must stay zero')

archive_path = os.environ.get('GBB_RGBDS_ARCHIVE')
if archive_path:
    archive = pathlib.Path(archive_path)
    if not archive.is_file():
        fail('GBB_RGBDS_ARCHIVE does not name a regular file')
    archive_sha = hashlib.sha256(archive.read_bytes()).hexdigest()
    if archive_sha not in {build['archive_sha256'], build['ci_archive_sha256']}:
        fail(f'RGBDS archive SHA-256 is not pinned: {archive_sha}')
    expected_archive_sha = os.environ.get('GBB_RGBDS_ARCHIVE_SHA256')
    if expected_archive_sha and expected_archive_sha != archive_sha:
        fail('downloaded RGBDS archive digest differs from the supplied pin')

print(f"rgbds={build['version']}")
print(f"source_sha256={source_sha}")
for entry in entries:
    print(f"rom={entry['file']} size_bytes={entry['size_bytes']} sha256={entry['sha256']}")
print(f'result=byte-identical roms={len(entries)}')
PY
