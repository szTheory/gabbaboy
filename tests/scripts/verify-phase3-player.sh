#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
SDL_VERSION="3.4.18"
SDL_SHA256="9c75cf16330322c217dedd2e0609f1124f1b54b8633e763467b4684d0f4334a3"
SDL_URL="https://github.com/libsdl-org/SDL/releases/download/release-${SDL_VERSION}/SDL3-${SDL_VERSION}.tar.gz"
BUILD_ROOT="${ROOT_DIR}/build/phase3-player"
SDL_ARCHIVE="${BUILD_ROOT}/SDL3-${SDL_VERSION}.tar.gz"
SDL_SOURCE="${BUILD_ROOT}/SDL3-${SDL_VERSION}"
SDL_BUILD="${BUILD_ROOT}/SDL3-build"
SDL_PREFIX="${BUILD_ROOT}/prefix"
APP_BUILD="${BUILD_ROOT}/gabbaboy"
ARTIFACT_DIR="${BUILD_ROOT}/preview-candidate"
# CI sets GBB_VERIFIED_OUTPUT_DIR under the runner temp directory for every
# --verify-package call; --build-package never publishes to this directory.
# The fallback below only matters for local --verify-package runs. With TMPDIR
# unset it lands in the shared /tmp, so set GBB_VERIFIED_OUTPUT_DIR to a private
# directory. The helper's no-follow open and fixed-name unlink contain the risk.
FINAL_ARTIFACT_TEMP_ROOT="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
FINAL_ARTIFACT_DIR="${GBB_VERIFIED_OUTPUT_DIR:-${FINAL_ARTIFACT_TEMP_ROOT}/gabbaboy-preview-verified-artifact}"
EXTRACT_DIR="${BUILD_ROOT}/downloaded-package"
EXPECTED_SOURCE_REVISION="${GBB_EXPECTED_SOURCE_REVISION:-}"
PLAYER_SMOKE_HOME=""

fail() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

cleanup_player_smoke_home() {
  if [[ -n "$PLAYER_SMOKE_HOME" && -d "$PLAYER_SMOKE_HOME" ]]; then
    rm -rf -- "$PLAYER_SMOKE_HOME"
  fi
}
trap cleanup_player_smoke_home EXIT

sha256_file() {
  shasum -a 256 "$1" | awk '{print $1}'
}

# curl's default HTTP retries do not cover a proxy's failed CONNECT. Inspect
# the proxy status separately: an origin 502 or an unrelated receive error
# must not acquire another retry budget. Never publish unverified bytes.
download_sdl_archive() {
  local attempt connect_status status
  for attempt in 1 2 3 4; do
    rm -f -- "$SDL_ARCHIVE.partial"
    if connect_status=$(curl --fail --location --retry 3 --silent --show-error \
        --connect-timeout 30 --max-time 120 --retry-max-time 120 \
        --write-out '%{http_connect}' \
        --output "$SDL_ARCHIVE.partial" "$SDL_URL"); then
      if printf '%s  %s\n' "$SDL_SHA256" "$SDL_ARCHIVE.partial" | shasum -a 256 --check; then
        mv "$SDL_ARCHIVE.partial" "$SDL_ARCHIVE"
        return 0
      fi
      rm -f -- "$SDL_ARCHIVE.partial"
      return 1
    else
      status=$?
    fi
    rm -f -- "$SDL_ARCHIVE.partial"
    if [[ "$connect_status" != 502 || ( "$status" != 22 && "$status" != 56 ) || "$attempt" -eq 4 ]]; then
      return "$status"
    fi
    printf 'SDL download: proxy CONNECT 502; retrying (%s/3)\n' "$attempt" >&2
    sleep "$attempt"
  done
}

verify_checkout() {
  SOURCE_REVISION=$(git -C "$ROOT_DIR" rev-parse HEAD)
  if [[ -n "$EXPECTED_SOURCE_REVISION" ]]; then
    [[ "$EXPECTED_SOURCE_REVISION" =~ ^[0-9a-f]{40}$ ]] ||
      fail 'GBB_EXPECTED_SOURCE_REVISION must be a full lowercase Git SHA'
    [[ "$SOURCE_REVISION" == "$EXPECTED_SOURCE_REVISION" ]] ||
      fail "checkout SHA $SOURCE_REVISION does not match expected $EXPECTED_SOURCE_REVISION"
    if [[ -n "$(git -C "$ROOT_DIR" status --porcelain --untracked-files=all -- \
        .gitignore CMakeLists.txt LICENSE include src tests cmake fixtures docs/preview.md \
        .github/scripts/safe_extract_package.py \
        .github/workflows/ci.yml .github/workflows/fixture-repro.yml \
        .github/workflows/preview.yml \
        tests/scripts/verify-phase3-player.sh)" ]]; then
      fail 'source tree or index has changes relative to the expected revision'
    fi
    SOURCE_TREE_STATE=clean
  elif [[ -z "$(git -C "$ROOT_DIR" status --porcelain --untracked-files=all -- \
      .gitignore CMakeLists.txt LICENSE include src tests cmake fixtures docs/preview.md \
      .github/scripts/safe_extract_package.py \
      .github/workflows/ci.yml .github/workflows/fixture-repro.yml \
      .github/workflows/preview.yml \
      tests/scripts/verify-phase3-player.sh)" ]]; then
    SOURCE_TREE_STATE=clean
  else
    SOURCE_TREE_STATE=dirty
  fi
}

check_package_policy() {
  local prefix=$1
  shift
  if [[ "$prefix" != /* ]]; then
    prefix="$ROOT_DIR/$prefix"
  fi
  local -a command=(python3 -I "$ROOT_DIR/tests/scripts/verify-fixture-admission.py"
    --check-product-tree "$prefix" --layout player --repo-root "$ROOT_DIR")
  if [[ $# -gt 0 ]]; then
    command+=("$@")
  fi
  "${command[@]}"
}

expect_package_policy_rejection() (
  local source_prefix=$1 label=$2 relative_path=$3 mutation=$4 expected_reason=$5
  local expected_path=${6:-$relative_path}
  local control_root control_prefix target output status
  control_root=$(mktemp -d "${TMPDIR:-/tmp}/gabbaboy-player-policy-${label}.XXXXXX") ||
    fail 'could not create an isolated player policy control directory'
  trap 'rm -rf -- "$control_root"' EXIT
  control_prefix="$control_root/installed-prefix"
  cp -R "$source_prefix" "$control_prefix"
  target="$control_prefix/$relative_path"
  mkdir -p "$(dirname "$target")"
  case "$mutation" in
    extra)
      printf 'unregistered player product member\n' > "$target"
      ;;
    known)
      cp "$ROOT_DIR/fixtures/mooneye-cgb/boot_regs-cgb.gb" "$target"
      ;;
    remove)
      rm -f -- "$target"
      ;;
    change)
      printf 'controlled player product mutation\n' >> "$target"
      ;;
    *)
      fail "unknown player package policy mutation: $mutation"
      ;;
  esac
  if output=$(bash "$ROOT_DIR/tests/scripts/verify-phase3-player.sh" \
      --check-package-policy "$control_prefix" 2>&1); then
    status=0
  else
    status=$?
  fi
  if [[ "$status" -eq 0 ]]; then
    fail "player package policy accepted control '$label'"
  fi
  if [[ "$output" != *"REJECT ${expected_reason}: ${expected_path}"* ]]; then
    printf '%s\n' "$output" >&2
    fail "player policy control '$label' failed without expected rejection ${expected_reason}: ${expected_path} (exit $status)"
  fi
  if [[ "$output" == *"PASS: fixture admission product"* ]]; then
    printf '%s\n' "$output" >&2
    fail "player policy control '$label' printed a success result after rejection"
  fi
  printf 'player package policy rejected %s (%s)\n' "$label" "$expected_reason"
)

self_test_package_policy() (
  local prefix=$1 control_root positive_output
  if [[ "$prefix" != /* ]]; then
    prefix="$ROOT_DIR/$prefix"
  fi
  [[ -d "$prefix" ]] || fail "player package policy prefix does not exist: $prefix"

  positive_output=$(bash "$ROOT_DIR/tests/scripts/verify-phase3-player.sh" \
      --check-package-policy "$prefix" 2>&1) || {
    printf '%s\n' "$positive_output" >&2
    fail 'clean player package policy prefix failed the production wrapper'
  }
  [[ "$positive_output" == *"PASS: fixture admission product"* ]] || {
    printf '%s\n' "$positive_output" >&2
    fail 'clean player package policy prefix did not report a policy pass'
  }
  printf '%s\n' "$positive_output"

  control_root=$(mktemp -d "${TMPDIR:-/tmp}/gabbaboy-player-policy-inventory.XXXXXX") ||
    fail 'could not create an isolated player package policy inventory directory'
  trap 'rm -rf -- "$control_root"' EXIT
  check_package_policy "$prefix" --write-inventory "$control_root/before.json" >/dev/null

  expect_package_policy_rejection "$prefix" renamed-root-known \
    share/renamed.payload known product-fixture-leak
  expect_package_policy_rejection "$prefix" suffixless-root-known \
    share/suffixless known product-fixture-leak
  expect_package_policy_rejection "$prefix" renamed-visible-demo-known \
    share/gabbaboy/fixtures/visible-demo/renamed.payload known product-fixture-leak
  expect_package_policy_rejection "$prefix" suffixless-visible-demo-known \
    share/gabbaboy/fixtures/visible-demo/suffixless known product-fixture-leak
  expect_package_policy_rejection "$prefix" renamed-mbc1-known \
    share/gabbaboy/fixtures/mbc1-continuation/renamed.payload known product-fixture-leak
  expect_package_policy_rejection "$prefix" suffixless-mbc1-known \
    share/gabbaboy/fixtures/mbc1-continuation/suffixless known product-fixture-leak
  expect_package_policy_rejection "$prefix" extra-visible-demo-member \
    share/gabbaboy/fixtures/visible-demo/unregistered.bin extra product-path-unknown
  expect_package_policy_rejection "$prefix" extra-mbc1-member \
    share/gabbaboy/fixtures/mbc1-continuation/unregistered.bin extra product-path-unknown
  expect_package_policy_rejection "$prefix" disallowed-tracer-subtree \
    share/gabbaboy/fixtures/tracer/known.gb known product-path-unknown \
    share/gabbaboy/fixtures/tracer
  expect_package_policy_rejection "$prefix" changed-demo-rom \
    share/gabbaboy/fixtures/visible-demo/demo.gb change product-identity-mismatch
  expect_package_policy_rejection "$prefix" changed-demo-manifest \
    share/gabbaboy/fixtures/visible-demo/manifest.json change product-identity-mismatch
  expect_package_policy_rejection "$prefix" missing-visible-demo-notice \
    share/licenses/GabbaBoy/visible-demo-LICENSE.txt remove product-path-missing
  expect_package_policy_rejection "$prefix" changed-visible-demo-notice \
    share/licenses/GabbaBoy/visible-demo-LICENSE.txt change product-identity-mismatch
  expect_package_policy_rejection "$prefix" missing-mbc1-fixture-notice \
    share/gabbaboy/fixtures/mbc1-continuation/LICENSE.txt remove product-path-missing
  expect_package_policy_rejection "$prefix" changed-mbc1-fixture-notice \
    share/gabbaboy/fixtures/mbc1-continuation/LICENSE.txt change product-identity-mismatch
  expect_package_policy_rejection "$prefix" missing-mbc1-central-notice \
    share/licenses/GabbaBoy/mbc1-continuation-LICENSE.txt remove product-path-missing
  expect_package_policy_rejection "$prefix" changed-mbc1-central-notice \
    share/licenses/GabbaBoy/mbc1-continuation-LICENSE.txt change product-identity-mismatch
  expect_package_policy_rejection "$prefix" missing-gabbaboy-notice \
    share/licenses/GabbaBoy/LICENSE.txt remove product-path-missing
  expect_package_policy_rejection "$prefix" changed-gabbaboy-notice \
    share/licenses/GabbaBoy/LICENSE.txt change product-identity-mismatch
  expect_package_policy_rejection "$prefix" missing-sdl-notice \
    share/licenses/SDL3/LICENSE.txt remove product-path-missing
  expect_package_policy_rejection "$prefix" changed-sdl-notice \
    share/licenses/SDL3/LICENSE.txt change product-identity-mismatch

  check_package_policy "$prefix" --write-inventory "$control_root/after.json" >/dev/null
  cmp -s "$control_root/before.json" "$control_root/after.json" ||
    fail 'player package policy controls changed the original candidate prefix'
  printf 'player package policy controls preserved the original prefix inventory\n'
)

verify_package() {
  local candidate_dir=$1 write_final_receipt=$2 inventory_path=${3:-}
  local archive="$candidate_dir/gabbaboy-preview-macos-arm64.tar.gz"
  local build_receipt="$candidate_dir/build-receipt.json"
  [[ -s "$archive" ]] || fail 'candidate package archive is missing or empty'
  [[ -s "$build_receipt" ]] || fail 'candidate build receipt is missing or empty'

  local expected_sha
  expected_sha=${EXPECTED_SOURCE_REVISION:-$SOURCE_REVISION}
  local require_clean_source=false
  if [[ -n "$EXPECTED_SOURCE_REVISION" ]]; then
    require_clean_source=true
  fi
  python3 - "$archive" "$build_receipt" "$expected_sha" \
    "$require_clean_source" <<'PY'
import hashlib
import json
import pathlib
import sys

archive_path, receipt_path = map(pathlib.Path, sys.argv[1:3])
expected_sha = sys.argv[3]
require_clean_source = sys.argv[4] == 'true'
try:
    receipt = json.loads(receipt_path.read_text())
except (OSError, json.JSONDecodeError) as error:
    raise SystemExit(f'candidate build receipt is unreadable: {error}')
digest = hashlib.sha256()
with archive_path.open('rb') as stream:
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(chunk)
if receipt.get('schema_version') != 1 or receipt.get('result') != 'passed':
    raise SystemExit('candidate build receipt has an unsupported schema or non-passing result')
if receipt.get('source_revision') != expected_sha:
    raise SystemExit('candidate package source revision differs from the exact checkout')
if require_clean_source and receipt.get('source_tree_state') != 'clean':
    raise SystemExit('candidate package was not built from a clean exact-revision source tree')
if receipt.get('package_sha256') != digest.hexdigest():
    raise SystemExit('candidate package archive digest differs from its build receipt')
PY
  rm -rf -- "$EXTRACT_DIR"
  mkdir -p "$EXTRACT_DIR"
  python3 "$ROOT_DIR/.github/scripts/safe_extract_package.py" "$archive" "$EXTRACT_DIR"
  local prefix="$EXTRACT_DIR/installed-prefix"
  if [[ -n "$inventory_path" ]]; then
    check_package_policy "$prefix" --inventory "$inventory_path"
  else
    check_package_policy "$prefix"
  fi
  self_test_package_policy "$prefix"
  local player_bin="$prefix/bin/gabbaboy-player"
  local demo_rom="$prefix/share/gabbaboy/fixtures/visible-demo/demo.gb"
  local fixture_manifest="$prefix/share/gabbaboy/fixtures/visible-demo/manifest.json"
  local battery_rom="$prefix/share/gabbaboy/fixtures/mbc1-continuation/continuation.gb"
  local battery_source="$prefix/share/gabbaboy/fixtures/mbc1-continuation/continuation.asm"
  local battery_manifest="$prefix/share/gabbaboy/fixtures/mbc1-continuation/manifest.json"
  local battery_fixture_license="$prefix/share/gabbaboy/fixtures/mbc1-continuation/LICENSE.txt"
  local demo_license="$prefix/share/licenses/GabbaBoy/visible-demo-LICENSE.txt"
  local battery_license="$prefix/share/licenses/GabbaBoy/mbc1-continuation-LICENSE.txt"
  local project_license="$prefix/share/licenses/GabbaBoy/LICENSE.txt"
  local sdl_license="$prefix/share/licenses/SDL3/LICENSE.txt"
  local package_metadata="$prefix/share/gabbaboy/preview-metadata.json"
  [[ -x "$player_bin" ]] || fail 'extracted package has no executable player'
  [[ -s "$prefix/lib/libSDL3.0.dylib" ]] || fail 'extracted package has no SDL3 runtime library'
  [[ -s "$demo_rom" && -s "$fixture_manifest" ]] || fail 'extracted package is missing the demo fixture'
  [[ -s "$battery_rom" && -s "$battery_source" && -s "$battery_manifest" && \
     -s "$battery_fixture_license" ]] ||
    fail 'extracted package is missing the MBC1 continuation fixture source or bytes'
  [[ -s "$demo_license" && -s "$battery_license" && \
     -s "$project_license" && -s "$sdl_license" ]] ||
    fail 'extracted package is missing a license notice'
  [[ -s "$package_metadata" ]] || fail 'extracted package is missing source and SDL metadata'
  # Redistribution guard (T-07-43): the third-party Libbet ROM is read from the checkout by the
  # scripted smoke below and must never be carried inside the player package.
  local scan_output
  scan_output=$(python3 -I "$ROOT_DIR/tests/scripts/verify-libbet-admission.py" \
      --scan-dir "$EXTRACT_DIR" 2>&1) || {
    printf '%s\n' "$scan_output" >&2
    fail 'extracted package contains the third-party Libbet ROM'
  }
  grep -Fq 'libbet absent from scanned tree' <<< "$scan_output" ||
    fail 'extracted package ROM-absence scan did not report a clean tree'
  printf '%s\n' "$scan_output"
  # Repository-only policy (D-32): the sibling Mooneye MBC ROMs, including the 4 MiB and 8 MiB
  # derivatives, must not reach the player package either.
  local mbc_scan_output
  mbc_scan_output=$(cmake -DGBB_SCAN_DIR="$EXTRACT_DIR" \
      -DGBB_FORBIDDEN_MANIFEST="$ROOT_DIR/fixtures/mooneye-mbc/manifest.json" \
      -P "$ROOT_DIR/cmake/ScanForbiddenFixtures.cmake" 2>&1) || {
    printf '%s\n' "$mbc_scan_output" >&2
    fail 'extracted package contains a sibling Mooneye MBC ROM'
  }
  grep -Fq 'mooneye-mbc absent from scanned tree' <<< "$mbc_scan_output" ||
    fail 'extracted package Mooneye MBC absence scan did not report a clean tree'
  printf '%s\n' "$mbc_scan_output"
  local package_help="$BUILD_ROOT/downloaded-package-help.txt"
  "$player_bin" --help >"$package_help" 2>&1 || {
    cat "$package_help" >&2
    fail 'extracted package player help did not run'
  }
  grep -Fq '48 kHz signed 16-bit interleaved stereo' "$package_help" ||
    fail 'extracted package help does not state the PCM format'
  grep -Fq 'default 100%, range 0%-200%' "$package_help" ||
    fail 'extracted package help does not state the host gain default and range'
  grep -Fq 'Gamepad: D-pad moves; bottom/South maps to A, right/East maps to B; Start/Back map to Start/Select.' \
    "$package_help" ||
    fail 'extracted package help does not document the supported gamepad mapping'
  grep -Fq 'window title keeps the current gain visible' "$package_help" ||
    fail 'extracted package help does not state the persistent title gain indicator'
  grep -Fq 'application PCM underflow is not hardware starvation' "$package_help" ||
    fail 'extracted package help omits the application-underflow evidence boundary'
  otool -L "$player_bin" | grep -Fq '@rpath/libSDL3.0.dylib' ||
    fail 'packaged executable does not reference its bundled SDL3 library'
  packaged_rpaths=$(otool -l "$player_bin" | awk '
    /cmd LC_RPATH/ { getline; getline; if ($1 == "path") { $1 = ""; sub(/^ /, ""); sub(/ \(offset.*/, ""); print } }
  ')
  [[ "$packaged_rpaths" == '@executable_path/../lib' ]] ||
    fail "packaged executable must have only the bundled SDL RPATH (found: ${packaged_rpaths:-none})"

  python3 - "$ROOT_DIR" "$archive" "$build_receipt" "$fixture_manifest" \
    "$demo_rom" "$demo_license" "$project_license" "$sdl_license" "$package_metadata" \
    "$battery_manifest" "$battery_rom" "$battery_source" "$battery_fixture_license" \
    "$battery_license" "$expected_sha" "$require_clean_source" <<'PY'
import hashlib
import json
import pathlib
import sys

root, archive, receipt_path, fixture_manifest_path, rom_path, demo_license_path, project_license_path, sdl_license_path, metadata_path = map(pathlib.Path, sys.argv[1:10])
battery_manifest_path, battery_rom_path, battery_source_path, battery_fixture_license_path, battery_license_path = map(pathlib.Path, sys.argv[10:15])
expected_sha = sys.argv[15]
require_clean_source = sys.argv[16] == 'true'
receipt = json.loads(receipt_path.read_text())
metadata = json.loads(metadata_path.read_text())
fixture_manifest = json.loads(fixture_manifest_path.read_text())
repository_manifest = json.loads((root / 'fixtures/visible-demo/manifest.json').read_text())
battery_manifest = json.loads(battery_manifest_path.read_text())
repository_battery_manifest = json.loads((root / 'fixtures/mbc1-continuation/manifest.json').read_text())
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()

if receipt.get('schema_version') != 1 or receipt.get('result') != 'passed':
    raise SystemExit('candidate build receipt has an unsupported schema or non-passing result')
if receipt.get('source_revision') != str(expected_sha):
    raise SystemExit('candidate package source revision differs from the exact checkout')
if receipt.get('source_tree_state') != metadata.get('source_tree_state'):
    raise SystemExit('build receipt and package metadata disagree about source-tree cleanliness')
if require_clean_source and receipt.get('source_tree_state') != 'clean':
    raise SystemExit('candidate package was not built from a clean exact-revision source tree')
if metadata.get('source_revision') != str(expected_sha):
    raise SystemExit('package metadata source revision differs from the exact checkout')
if metadata.get('sdl_version') != '3.4.18' or receipt.get('sdl_version') != '3.4.18':
    raise SystemExit('candidate package does not identify the pinned SDL3 version')
if metadata.get('sdl_archive_sha256') != '9c75cf16330322c217dedd2e0609f1124f1b54b8633e763467b4684d0f4334a3':
    raise SystemExit('package metadata SDL source archive digest differs from the pin')
if receipt.get('sdl_archive_sha256') != metadata.get('sdl_archive_sha256'):
    raise SystemExit('candidate receipt and package SDL archive identities differ')
if digest(sdl_license_path) != metadata.get('sdl_license_sha256') or receipt.get('sdl_license_sha256') != metadata.get('sdl_license_sha256'):
    raise SystemExit('bundled SDL license digest does not match package metadata')
if not demo_license_path.is_file() or metadata.get('demo_license') != 'MIT':
    raise SystemExit('package is missing the original fixture MIT notice')
if digest(demo_license_path) != digest(root / 'fixtures/visible-demo/LICENSE.txt'):
    raise SystemExit('bundled demo license differs from the checked-in fixture notice')
if digest(project_license_path) != digest(root / 'LICENSE'):
    raise SystemExit('bundled project license differs from the checked-in license')
if digest(rom_path) != repository_manifest.get('sha256') or digest(rom_path) != fixture_manifest.get('sha256'):
    raise SystemExit('extracted demo ROM does not match its exact manifest digest')
if len(rom_path.read_bytes()) != 32768 or metadata.get('demo_rom_sha256') != digest(rom_path):
    raise SystemExit('extracted demo ROM size or package metadata digest is incorrect')
if metadata.get('demo_source_sha256') != repository_manifest.get('source_sha256'):
    raise SystemExit('package metadata assembly source digest differs from the repository manifest')
if digest(battery_rom_path) != repository_battery_manifest.get('sha256') or digest(battery_rom_path) != battery_manifest.get('sha256'):
    raise SystemExit('extracted MBC1 continuation ROM does not match its exact manifest digest')
if len(battery_rom_path.read_bytes()) != 32768 or battery_rom_path.read_bytes()[0x147:0x14A] != bytes((0x03, 0x00, 0x02)):
    raise SystemExit('packaged continuation fixture is not the declared 32 KiB MBC1 type $03/8 KiB image')
if digest(battery_source_path) != repository_battery_manifest.get('source_sha256') or digest(battery_source_path) != battery_manifest.get('source_sha256'):
    raise SystemExit('packaged MBC1 assembly source digest differs from its manifest')
if digest(battery_fixture_license_path) != digest(root / 'fixtures/mbc1-continuation/LICENSE.txt'):
    raise SystemExit('packaged MBC1 fixture notice differs from the checked-in rights notice')
if digest(battery_license_path) != digest(battery_fixture_license_path):
    raise SystemExit('packaged MBC1 fixture notice differs from the installed license receipt')
expected_battery_scope = 'standard MBC1 type 0x03 with 8 KiB battery RAM; exact-ROM identity; atomic save and recovery; software fixture continuation'
if metadata.get('battery_persistence_scope') != expected_battery_scope:
    raise SystemExit('package metadata does not state the implemented MBC1 battery scope')
if metadata.get('battery_fixture_sha256') != digest(battery_rom_path) or receipt.get('battery_fixture_sha256') != digest(battery_rom_path):
    raise SystemExit('MBC1 fixture digest is absent or inconsistent in package metadata and receipt')
if metadata.get('battery_fixture_source_sha256') != digest(battery_source_path) or receipt.get('battery_fixture_source_sha256') != digest(battery_source_path):
    raise SystemExit('MBC1 source digest is absent or inconsistent in package metadata and receipt')
if metadata.get('signed') is not False or metadata.get('notarized') is not False:
    raise SystemExit('preview package metadata must not claim signing or notarization')
if metadata.get('hardware_qualified') is not False:
    raise SystemExit('preview package metadata must not claim hardware qualification')
if metadata.get('audio_implemented') is not True:
    raise SystemExit('preview package metadata must report the implemented DMG audio path')
if metadata.get('audio_model_scope') != 'DMG-CPU-B scoped digital APU model; no CGB/VIN or hardware/revision qualification':
    raise SystemExit('preview package audio model scope is missing or inaccurate')
if metadata.get('audio_format') != '48000 Hz signed 16-bit interleaved stereo':
    raise SystemExit('preview package audio format is missing or inaccurate')
if metadata.get('audio_gain_default_percent') != 100 or metadata.get('audio_gain_range_percent') != [0, 200]:
    raise SystemExit('preview package audio gain metadata is missing or inaccurate')
if metadata.get('battery_persistence_implemented') is not True:
    raise SystemExit('preview package metadata battery_persistence_implemented must be JSON true because the MBC1 battery path is implemented')
if receipt.get('github_run_id') != metadata.get('github_run_id') or receipt.get('github_run_attempt') != metadata.get('github_run_attempt'):
    raise SystemExit('candidate receipt and package metadata run identities differ')
print(f"candidate_package_sha256={digest(archive)}")
print(f"sdl_license_sha256={digest(sdl_license_path)}")
print(f"source_revision={expected_sha}")
PY

  local smoke_output="$BUILD_ROOT/downloaded-package-smoke.txt"
  "$player_bin" --smoke-package "$demo_license" >"$smoke_output" 2>&1 || {
    cat "$smoke_output" >&2
    fail 'downloaded package guest event/frame smoke failed'
  }
  grep -Fq 'player smoke passed:' "$smoke_output" || {
    cat "$smoke_output" >&2
    fail 'downloaded package smoke did not report its guest frame result'
  }
  grep -Fq 'packaged MBC1 continuation fixture resumed in a fresh process' "$smoke_output" || {
    cat "$smoke_output" >&2
    fail 'downloaded package smoke did not reopen the packaged MBC1 fixture in a fresh process'
  }
  cat "$smoke_output"

  # D-36: replay the Libbet script through the packaged player's keyboard input path. The ROM and
  # script are read from the checkout (the package does not ship the third-party ROM); the PCM
  # digest must equal the headless runner's for the same script.
  local headless_runner="$APP_BUILD/gabbaboy-runner"
  if [[ ! -x "$headless_runner" ]]; then
    # --verify-package may run where only the downloaded package exists: build the runner alone,
    # which needs no SDL.
    local runner_build="$BUILD_ROOT/runner-only"
    cmake --log-level=WARNING -S "$ROOT_DIR" -B "$runner_build" -G Ninja \
      -DCMAKE_BUILD_TYPE=Release -DGABBABOY_BUILD_PLAYER=OFF -DBUILD_TESTING=OFF >/dev/null
    cmake --build "$runner_build" --target gabbaboy-runner --parallel >/dev/null
    headless_runner="$runner_build/gabbaboy-runner"
  fi
  [[ -x "$headless_runner" ]] || fail 'headless runner is unavailable for the PCM comparison'
  local headless_output expected_pcm
  headless_output=$(cd "$ROOT_DIR" && "$headless_runner" --acceptance tests/acceptance/cases.txt \
      --case libbet --observe 2>&1) || {
    printf '%s\n' "$headless_output" >&2
    fail 'headless Libbet acceptance observation failed'
  }
  expected_pcm=$(awk -F '\t' '$1 == "acceptance.libbet.pcm_sha256" { print $2 }' <<< "$headless_output")
  [[ "$expected_pcm" =~ ^[0-9a-f]{64}$ ]] ||
    fail 'headless observation did not report acceptance.libbet.pcm_sha256'
  local script_output="$BUILD_ROOT/downloaded-package-script-smoke.txt"
  "$player_bin" --smoke-package "$demo_license" \
      --input-script "$ROOT_DIR/tests/acceptance/inputs/libbet-tutorial.input" \
      "$ROOT_DIR/fixtures/libbet/libbet.gb" >"$script_output" 2>&1 || {
    cat "$script_output" >&2
    fail 'packaged player scripted Libbet smoke failed'
  }
  grep -Fq 'smoke_report rom_sha256=3607412031c8287cf878299ce96e581e85b852dde703806343b95576fa3ff1a9 ' \
      "$script_output" || {
    cat "$script_output" >&2
    fail 'packaged player scripted smoke did not report the pinned Libbet ROM digest'
  }
  grep -Fq "predicate=pass pcm_nonsilent=1 pcm_sha256=$expected_pcm" "$script_output" || {
    cat "$script_output" >&2
    fail "packaged player scripted smoke did not pass with the headless PCM digest $expected_pcm"
  }
  cat "$script_output"

  # D-36 negative control: the same timeline with no button events must exit non-zero and report
  # predicate=fail, so the scripted smoke above is proven able to fail through the package.
  local control_output="$BUILD_ROOT/downloaded-package-script-no-input.txt"
  local control_status=0
  "$player_bin" --smoke-package "$demo_license" \
      --input-script "$ROOT_DIR/tests/acceptance/inputs/libbet-no-input.input" \
      "$ROOT_DIR/fixtures/libbet/libbet.gb" >"$control_output" 2>&1 || control_status=$?
  if [[ "$control_status" -eq 0 ]]; then
    cat "$control_output" >&2
    fail 'packaged no-input control exited zero; the scripted smoke cannot fail'
  fi
  grep -Fq 'predicate=fail' "$control_output" || {
    cat "$control_output" >&2
    fail 'packaged no-input control did not report predicate=fail'
  }
  printf 'packaged no-input control failed as expected (exit %s)\n' "$control_status"
  cat "$control_output"

  if [[ "$write_final_receipt" == true ]]; then
    local candidate_package_sha build_run_id build_run_attempt consumer_run_id consumer_run_attempt
    local package_sdl_version package_sdl_archive_sha package_sdl_license_sha package_demo_rom_sha
    local package_battery_fixture_sha package_battery_source_sha source_tree_state
    local -a package_claims=()
    while IFS= read -r claim; do
      package_claims+=("$claim")
    done < <(python3 - "$build_receipt" <<'PY'
import json, pathlib, sys
receipt = json.loads(pathlib.Path(sys.argv[1]).read_text())
for key in ('package_sha256', 'github_run_id', 'github_run_attempt', 'sdl_version',
            'sdl_archive_sha256', 'sdl_license_sha256', 'demo_rom_sha256',
            'battery_fixture_sha256', 'battery_fixture_source_sha256',
            'source_tree_state'):
    print(receipt[key])
PY
)
    candidate_package_sha=${package_claims[0]}
    build_run_id=${package_claims[1]}
    build_run_attempt=${package_claims[2]}
    package_sdl_version=${package_claims[3]}
    package_sdl_archive_sha=${package_claims[4]}
    package_sdl_license_sha=${package_claims[5]}
    package_demo_rom_sha=${package_claims[6]}
    package_battery_fixture_sha=${package_claims[7]}
    package_battery_source_sha=${package_claims[8]}
    source_tree_state=${package_claims[9]}
    consumer_run_id=${GITHUB_RUN_ID:-local}
    consumer_run_attempt=${GITHUB_RUN_ATTEMPT:-local}
    if [[ -n "${GBB_EXPECTED_BUILD_RUN_ID:-}" &&
          "$build_run_id" != "$GBB_EXPECTED_BUILD_RUN_ID" ]]; then
      fail 'candidate package build run ID differs from the successful CI run selected by preview workflow'
    fi
    if [[ -n "${GBB_EXPECTED_BUILD_RUN_ATTEMPT:-}" &&
          "$build_run_attempt" != "$GBB_EXPECTED_BUILD_RUN_ATTEMPT" ]]; then
      fail 'candidate package build attempt differs from the selected CI run attempt'
    fi
    FINAL_ARTIFACT_DIR=$(python3 "$ROOT_DIR/tests/scripts/verified_player_output_dir.py" \
      --publish "$ROOT_DIR" "$candidate_dir" "$FINAL_ARTIFACT_DIR" "$archive" \
      "$candidate_package_sha" "$expected_sha" "$build_run_id" "$build_run_attempt" \
      "$consumer_run_id" "$consumer_run_attempt" "$package_sdl_version" \
      "$package_sdl_archive_sha" "$package_sdl_license_sha" \
      "$package_demo_rom_sha" "$package_battery_fixture_sha" \
      "$package_battery_source_sha" "$source_tree_state") ||
      fail 'could not safely publish the verified package and receipt'
    printf 'Downloaded package smoke passed for source %s; final artifact is ready.\n' "$expected_sha"
  fi
}

mode=${1:---build-package}
case "$mode" in
  --check-package-policy)
    [[ $# -eq 2 ]] || fail 'usage: verify-phase3-player.sh --check-package-policy PREFIX'
    check_package_policy "$2"
    exit 0
    ;;
  --self-test-package-policy)
    [[ $# -eq 2 ]] || fail 'usage: verify-phase3-player.sh --self-test-package-policy PREFIX'
    self_test_package_policy "$2"
    exit 0
    ;;
  --build-package)
    [[ $# -le 1 ]] || fail 'usage: verify-phase3-player.sh [--build-package] | --verify-package ARTIFACT-DIR | --check-package-policy PREFIX | --self-test-package-policy PREFIX'
    ;;
  --verify-package)
    [[ $# -eq 2 ]] || fail 'usage: verify-phase3-player.sh [--build-package] | --verify-package ARTIFACT-DIR | --check-package-policy PREFIX | --self-test-package-policy PREFIX'
    ;;
  *) fail 'usage: verify-phase3-player.sh [--build-package] | --verify-package ARTIFACT-DIR | --check-package-policy PREFIX | --self-test-package-policy PREFIX' ;;
esac

# The package lane qualifies only SDL's scripted software path, never physical
# presentation, hotplug, or audible output. Force both virtual backends before
# any player/test process can initialize SDL so the downloaded-package receipt
# is independent of the runner's attached devices.
export SDL_AUDIO_DRIVER=dummy
export SDL_VIDEO_DRIVER=dummy

for tool in python3 shasum otool; do
  command -v "$tool" >/dev/null 2>&1 || fail "required macOS verification tool is missing: $tool"
done
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] ||
  fail 'the optional SDL3 player package and consumer smoke require macOS arm64'
verify_checkout
PLAYER_SMOKE_HOME=$(mktemp -d "${TMPDIR:-/tmp}/gabbaboy-player-smoke-home.XXXXXX") ||
  fail 'could not create isolated player smoke preferences'
export HOME="$PLAYER_SMOKE_HOME"
export CFFIXED_USER_HOME="$PLAYER_SMOKE_HOME"

if [[ "$mode" == --verify-package ]]; then
  verify_package "$2" true
  exit 0
fi

for tool in cmake ninja curl tar install_name_tool; do
  command -v "$tool" >/dev/null 2>&1 || fail "required player build tool is missing: $tool"
done
[[ -s "$ROOT_DIR/tests/player/expected-tests.txt" ]] || fail 'optional player test inventory is empty'
PLAYER_TEST_COUNT=$(awk 'NF && $1 !~ /^#/ { count++ } END { print count + 0 }' \
  "$ROOT_DIR/tests/player/expected-tests.txt")
[[ "$PLAYER_TEST_COUNT" -gt 0 ]] || fail 'optional player test selection is empty'

mkdir -p "$BUILD_ROOT"
if [[ ! -f "$SDL_ARCHIVE" ]] ||
   ! printf '%s  %s\n' "$SDL_SHA256" "$SDL_ARCHIVE" | shasum -a 256 --check --status; then
  rm -f "$SDL_ARCHIVE" "$SDL_ARCHIVE.partial"
  download_sdl_archive
fi
printf '%s  %s\n' "$SDL_SHA256" "$SDL_ARCHIVE" | shasum -a 256 --check

rm -rf -- "$SDL_SOURCE"
mkdir -p "$SDL_SOURCE"
tar -xzf "$SDL_ARCHIVE" --strip-components=1 -C "$SDL_SOURCE"
rm -rf -- "$SDL_PREFIX"
cmake --log-level=WARNING -S "$SDL_SOURCE" -B "$SDL_BUILD" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX="$SDL_PREFIX" \
  -DSDL_SHARED=ON \
  -DSDL_STATIC=OFF \
  -DSDL_TEST_LIBRARY=OFF \
  -DSDL_TESTS=OFF \
  -DSDL_INSTALL_TESTS=OFF \
  -DSDL_INSTALL_DOCS=OFF
cmake --build "$SDL_BUILD" --parallel
cmake --install "$SDL_BUILD" >/dev/null
[[ -s "$SDL_SOURCE/LICENSE.txt" ]] || fail 'official SDL source archive has no LICENSE.txt'

cmake --log-level=WARNING -S "$ROOT_DIR" -B "$APP_BUILD" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_PREFIX_PATH="$SDL_PREFIX" \
  -DGABBABOY_BUILD_PLAYER=ON \
  -DBUILD_TESTING=ON
cmake --build "$APP_BUILD" --parallel
ctest --test-dir "$APP_BUILD" --output-on-failure --no-tests=error -R '^player_' \
  --output-junit "$APP_BUILD/ctest-player.xml"
bash "$ROOT_DIR/tests/scripts/verify-dmg-baseline.sh" --build-dir "$APP_BUILD" \
  --junit "$APP_BUILD/ctest-player.xml" --inventory player

# The optimized package build omits debug records that verify-core-linkage.py uses to identify the
# finished core member. Keep package settings Release, and run linkage against a separate Debug
# player build so both its real link lines and binary identities remain inspectable.
LINKAGE_BUILD="$BUILD_ROOT/gabbaboy-linkage"
cmake --log-level=WARNING -S "$ROOT_DIR" -B "$LINKAGE_BUILD" -G Ninja \
  -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_PREFIX_PATH="$SDL_PREFIX" \
  -DGABBABOY_BUILD_PLAYER=ON \
  -DBUILD_TESTING=ON
cmake --build "$LINKAGE_BUILD" --parallel
ctest --test-dir "$LINKAGE_BUILD" --output-on-failure --no-tests=error -R '^(player_|core_linkage_)'
python3 -I "$ROOT_DIR/tests/scripts/verify-core-linkage.py" --check --build-dir "$LINKAGE_BUILD"

SDL_LICENSE_SHA256=$(sha256_file "$SDL_SOURCE/LICENSE.txt")
PLAYER_BIN="$APP_BUILD/gabbaboy-player"
[[ -x "$PLAYER_BIN" ]] || fail 'player build did not produce gabbaboy-player'
[[ -s "$SDL_PREFIX/lib/libSDL3.0.dylib" ]] || fail 'pinned SDL build did not install libSDL3.0.dylib'
DUMMY_AUDIO_OUTPUT=$("$PLAYER_BIN" --audio-dummy-smoke 2>&1) || {
  printf '%s\n' "$DUMMY_AUDIO_OUTPUT" >&2
  fail 'built player could not open, stream, close, and recover on SDL dummy audio'
}
printf '%s\n' "$DUMMY_AUDIO_OUTPUT"
grep -Fq 'audio dummy smoke passed: driver=dummy open/stream/close/recovery' \
  <<< "$DUMMY_AUDIO_OUTPUT" ||
  fail 'built player did not expose the forced SDL dummy backend smoke receipt'

PLAYER_HELP_OUTPUT=$("$PLAYER_BIN" --help 2>&1) || {
  printf '%s\n' "$PLAYER_HELP_OUTPUT" >&2
  fail 'built player help did not run'
}
grep -Fq '48 kHz signed 16-bit interleaved stereo' <<< "$PLAYER_HELP_OUTPUT" ||
  fail 'built player help does not state the PCM format'
grep -Fq 'default 100%, range 0%-200%' <<< "$PLAYER_HELP_OUTPUT" ||
  fail 'built player help does not state the host gain default and range'
grep -Fq 'Gamepad: D-pad moves; bottom/South maps to A, right/East maps to B; Start/Back map to Start/Select.' \
  <<< "$PLAYER_HELP_OUTPUT" ||
  fail 'built player help does not document the supported gamepad mapping'
grep -Fq 'S saves or retries a failed background save' <<< "$PLAYER_HELP_OUTPUT" ||
  fail 'built player help does not distinguish background-save retry from transition retry'
grep -Fq 'R retries; C continues without saving; Escape cancels' <<< "$PLAYER_HELP_OUTPUT" ||
  fail 'built player help does not document blocked-transition save recovery'
grep -Fq 'window title keeps the current gain visible' <<< "$PLAYER_HELP_OUTPUT" ||
  fail 'built player help does not state the persistent title gain indicator'
grep -Fq 'application PCM underflow is not hardware starvation' <<< "$PLAYER_HELP_OUTPUT" ||
  fail 'built player help omits the application-underflow evidence boundary'

STAGE_ROOT="$BUILD_ROOT/package-stage"
PACKAGE_PREFIX="$STAGE_ROOT/installed-prefix"
PACKAGE_BIN="$PACKAGE_PREFIX/bin/gabbaboy-player"
PACKAGE_LIB="$PACKAGE_PREFIX/lib/libSDL3.0.dylib"
PACKAGE_SHARE="$PACKAGE_PREFIX/share/gabbaboy"
rm -rf -- "$STAGE_ROOT" "$ARTIFACT_DIR" "$EXTRACT_DIR"
mkdir -p "$PACKAGE_PREFIX/bin" "$PACKAGE_PREFIX/lib" \
  "$PACKAGE_SHARE/fixtures/visible-demo" \
  "$PACKAGE_SHARE/fixtures/mbc1-continuation" \
  "$PACKAGE_PREFIX/share/licenses/GabbaBoy" \
  "$PACKAGE_PREFIX/share/licenses/SDL3" \
  "$PACKAGE_PREFIX/share/doc/GabbaBoy" "$ARTIFACT_DIR"
cp "$PLAYER_BIN" "$PACKAGE_BIN"
cp -L "$SDL_PREFIX/lib/libSDL3.0.dylib" "$PACKAGE_LIB"
cp "$ROOT_DIR/fixtures/visible-demo/demo.gb" \
  "$PACKAGE_SHARE/fixtures/visible-demo/demo.gb"
cp "$ROOT_DIR/fixtures/visible-demo/manifest.json" \
  "$PACKAGE_SHARE/fixtures/visible-demo/manifest.json"
cp "$ROOT_DIR/fixtures/visible-demo/LICENSE.txt" \
  "$PACKAGE_PREFIX/share/licenses/GabbaBoy/visible-demo-LICENSE.txt"
cp "$ROOT_DIR/fixtures/mbc1-continuation/continuation.asm" \
  "$PACKAGE_SHARE/fixtures/mbc1-continuation/continuation.asm"
cp "$ROOT_DIR/fixtures/mbc1-continuation/continuation.gb" \
  "$PACKAGE_SHARE/fixtures/mbc1-continuation/continuation.gb"
cp "$ROOT_DIR/fixtures/mbc1-continuation/manifest.json" \
  "$PACKAGE_SHARE/fixtures/mbc1-continuation/manifest.json"
cp "$ROOT_DIR/fixtures/mbc1-continuation/LICENSE.txt" \
  "$PACKAGE_SHARE/fixtures/mbc1-continuation/LICENSE.txt"
cp "$ROOT_DIR/fixtures/mbc1-continuation/LICENSE.txt" \
  "$PACKAGE_PREFIX/share/licenses/GabbaBoy/mbc1-continuation-LICENSE.txt"
cp "$ROOT_DIR/LICENSE" "$PACKAGE_PREFIX/share/licenses/GabbaBoy/LICENSE.txt"
cp "$SDL_SOURCE/LICENSE.txt" "$PACKAGE_PREFIX/share/licenses/SDL3/LICENSE.txt"
cp "$ROOT_DIR/docs/preview.md" "$PACKAGE_PREFIX/share/doc/GabbaBoy/preview.md"
chmod 755 "$PACKAGE_BIN"

existing_rpaths=$(otool -l "$PACKAGE_BIN" | awk '
  /cmd LC_RPATH/ { getline; getline; if ($1 == "path") { $1 = ""; sub(/^ /, ""); sub(/ \(offset.*/, ""); print } }
')
while IFS= read -r old_rpath; do
  [[ -z "$old_rpath" ]] || install_name_tool -delete_rpath "$old_rpath" "$PACKAGE_BIN"
done <<< "$existing_rpaths"
install_name_tool -add_rpath '@executable_path/../lib' "$PACKAGE_BIN"

SOURCE_REVISION=${SOURCE_REVISION:-$(git -C "$ROOT_DIR" rev-parse HEAD)}
python3 - "$ROOT_DIR" "$PACKAGE_SHARE" "$PACKAGE_PREFIX" \
  "$SOURCE_REVISION" "$SOURCE_TREE_STATE" "$SDL_VERSION" "$SDL_SHA256" \
  "$SDL_LICENSE_SHA256" "${GITHUB_RUN_ID:-local}" \
  "${GITHUB_RUN_ATTEMPT:-local}" "$PLAYER_TEST_COUNT" <<'PY'
import hashlib
import json
import pathlib
import sys

root, share, prefix = map(pathlib.Path, sys.argv[1:4])
source_revision, source_state, sdl_version, sdl_archive_sha, sdl_license_sha = sys.argv[4:9]
run_id, attempt, test_count = sys.argv[9:12]
manifest = json.loads((root / 'fixtures/visible-demo/manifest.json').read_text())
rom = share / 'fixtures/visible-demo/demo.gb'
battery_manifest = json.loads((root / 'fixtures/mbc1-continuation/manifest.json').read_text())
battery_source = share / 'fixtures/mbc1-continuation/continuation.asm'
battery_rom = share / 'fixtures/mbc1-continuation/continuation.gb'
battery_license = share / 'fixtures/mbc1-continuation/LICENSE.txt'
license_file = prefix / 'share/licenses/SDL3/LICENSE.txt'
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
if digest(rom) != manifest.get('sha256') or len(rom.read_bytes()) != 32768:
    raise SystemExit('staged package demo ROM differs from the checked-in manifest')
if digest(root / 'fixtures/visible-demo/demo.asm') != manifest.get('source_sha256'):
    raise SystemExit('demo assembly source differs from its manifest digest')
if digest(battery_source) != battery_manifest.get('source_sha256'):
    raise SystemExit('staged MBC1 assembly source differs from its manifest digest')
if digest(battery_rom) != battery_manifest.get('sha256') or len(battery_rom.read_bytes()) != 32768:
    raise SystemExit('staged MBC1 continuation ROM differs from its manifest')
if battery_rom.read_bytes()[0x147:0x14A] != bytes((0x03, 0x00, 0x02)):
    raise SystemExit('staged continuation ROM header differs from standard MBC1 type $03/8 KiB')
if digest(battery_license) != digest(root / 'fixtures/mbc1-continuation/LICENSE.txt'):
    raise SystemExit('staged MBC1 fixture notice differs from the checked-in rights notice')
if digest(license_file) != sdl_license_sha:
    raise SystemExit('staged SDL license differs from the recorded license digest')
metadata = {
    'schema_version': 1,
    'source_revision': source_revision,
    'source_tree_state': source_state,
    'platform': 'macos-arm64',
    'sdl_version': sdl_version,
    'sdl_archive_sha256': sdl_archive_sha,
    'sdl_license_sha256': sdl_license_sha,
    'demo_profile': 'bootless DMG-CPU-B',
    'demo_source_sha256': manifest['source_sha256'],
    'demo_rom_sha256': manifest['sha256'],
    'demo_rom_size_bytes': manifest['size_bytes'],
    'demo_license': 'MIT',
    'audio_implemented': True,
    'audio_model_scope': 'DMG-CPU-B scoped digital APU model; no CGB/VIN or hardware/revision qualification',
    'audio_format': '48000 Hz signed 16-bit interleaved stereo',
    'audio_gain_default_percent': 100,
    'audio_gain_range_percent': [0, 200],
    'battery_persistence_implemented': True,
    'battery_persistence_scope': 'standard MBC1 type 0x03 with 8 KiB battery RAM; exact-ROM identity; atomic save and recovery; software fixture continuation',
    'battery_fixture_sha256': battery_manifest['sha256'],
    'battery_fixture_source_sha256': battery_manifest['source_sha256'],
    'signed': False,
    'notarized': False,
    'hardware_qualified': False,
    'github_run_id': run_id,
    'github_run_attempt': attempt,
}
metadata_path = share / 'preview-metadata.json'
metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + '\n')
PY

PLAYER_STAGE_INVENTORY="$BUILD_ROOT/player-stage-inventory.json"
rm -f -- "$PLAYER_STAGE_INVENTORY"
check_package_policy "$PACKAGE_PREFIX" --write-inventory "$PLAYER_STAGE_INVENTORY"

PACKAGE_ARCHIVE="$ARTIFACT_DIR/gabbaboy-preview-macos-arm64.tar.gz"
tar -czf "$PACKAGE_ARCHIVE" -C "$STAGE_ROOT" installed-prefix
PACKAGE_SHA256=$(sha256_file "$PACKAGE_ARCHIVE")
python3 - "$ROOT_DIR" "$ARTIFACT_DIR/build-receipt.json" \
  "$PACKAGE_ARCHIVE" "$PACKAGE_SHA256" "$SOURCE_REVISION" \
  "$SOURCE_TREE_STATE" "$SDL_VERSION" "$SDL_SHA256" \
  "$SDL_LICENSE_SHA256" "${GITHUB_RUN_ID:-local}" \
  "${GITHUB_RUN_ATTEMPT:-local}" "$PLAYER_TEST_COUNT" <<'PY'
import hashlib
import json
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
receipt_path = pathlib.Path(sys.argv[2])
archive = pathlib.Path(sys.argv[3])
package_sha, source_revision, source_state, sdl_version, sdl_archive_sha, sdl_license_sha = sys.argv[4:10]
run_id, attempt, test_count = sys.argv[10:13]
manifest = json.loads((root / 'fixtures/visible-demo/manifest.json').read_text())
battery_manifest = json.loads((root / 'fixtures/mbc1-continuation/manifest.json').read_text())
if hashlib.sha256(archive.read_bytes()).hexdigest() != package_sha:
    raise SystemExit('package digest changed while writing build receipt')
receipt = {
    'schema_version': 1,
    'result': 'passed',
    'source_revision': source_revision,
    'source_tree_state': source_state,
    'github_run_id': run_id,
    'github_run_attempt': attempt,
    'package': archive.name,
    'package_sha256': package_sha,
    'sdl_version': sdl_version,
    'sdl_archive_sha256': sdl_archive_sha,
    'sdl_license_sha256': sdl_license_sha,
    'demo_source_sha256': manifest['source_sha256'],
    'demo_rom_sha256': manifest['sha256'],
    'battery_fixture_sha256': battery_manifest['sha256'],
    'battery_fixture_source_sha256': battery_manifest['source_sha256'],
    'player_test_count': int(test_count),
    'build_smoke': 'SDL event/frame smoke plus fresh-process MBC1 battery continuation passed',
}
receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
PY

verify_package "$ARTIFACT_DIR" false "$PLAYER_STAGE_INVENTORY"
printf 'Player package built and extracted-byte smoke passed for SDL %s; package SHA-256 %s\n' \
  "$SDL_VERSION" "$PACKAGE_SHA256"
