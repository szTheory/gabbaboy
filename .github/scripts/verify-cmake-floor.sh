#!/usr/bin/env bash
set -euo pipefail

readonly version=3.25.3
# Unset means nothing is excluded. ci.yml names the docs checker self-tests, which linux-docs-controls runs.
readonly docs_exclude="${GBB_CTEST_EXCLUDE:-^\$}"
readonly archive_name="cmake-${version}-linux-x86_64.tar.gz"
readonly archive_sha256=d4d2ba83301b215857d3b6590cd4434a414fa151c5807693abe587bd6c03581e
readonly checksum_url="https://cmake.org/files/v3.25/cmake-${version}-SHA-256.txt"
readonly archive_url="https://cmake.org/files/v3.25/${archive_name}"

if [[ "$(uname -s)" != Linux || "$(uname -m)" != x86_64 ]]; then
  echo "The CMake floor verifier requires Linux x86_64 (received $(uname -s) $(uname -m))." >&2
  exit 2
fi

repo_root=$(cd "$(dirname "$0")/../.." && pwd)
temp_root=$(mktemp -d "${TMPDIR:-/tmp}/gabbaboy-cmake-floor.XXXXXX")
trap 'rm -rf "$temp_root"' EXIT
archive="$temp_root/$archive_name"
checksum_file="$temp_root/cmake-SHA-256.txt"

curl --fail --location --silent --show-error "$checksum_url" -o "$checksum_file"
grep -Eq "^${archive_sha256}[[:space:]]+\*?${archive_name}$" "$checksum_file" || {
  echo "The official CMake checksum file does not publish the pinned digest for $archive_name" >&2
  exit 1
}
curl --fail --location --silent --show-error "$archive_url" -o "$archive"
printf '%s  %s\n' "$archive_sha256" "$archive" | sha256sum --check --status || {
  echo "CMake $version archive SHA-256 mismatch" >&2
  exit 1
}

tar -xzf "$archive" -C "$temp_root"
readonly cmake_bin="$temp_root/cmake-${version}-linux-x86_64/bin/cmake"
readonly ctest_bin="$temp_root/cmake-${version}-linux-x86_64/bin/ctest"
[[ -x "$cmake_bin" && -x "$ctest_bin" ]] || {
  echo "Verified CMake archive is missing cmake or ctest" >&2
  exit 1
}
"$cmake_bin" --version | head -n 1 | grep -F "cmake version $version"

stage="$temp_root/package-prefix"
relocated="$repo_root/build-cmake-3.25.3/package-prefix-relocated"
"$cmake_bin" --preset cmake-3.25.3 -S "$repo_root" \
  -B "$repo_root/build-cmake-3.25.3" -DCMAKE_INSTALL_PREFIX="$stage"
"$cmake_bin" --build "$repo_root/build-cmake-3.25.3" --verbose
# Keep the Phase 14 adapter path checks early in this slow hosted floor job.
"$ctest_bin" --test-dir "$repo_root/build-cmake-3.25.3" \
  -R '^(cgb_samesuite_apu_membership|cgb_samesuite_apu_controls|cgb_corpus_report_tracer|cgb_corpus_report_tracer_controls|cgb_corpus_report_controls|cgb_corpus_report_platform_controls)$' \
  --no-tests=error --output-on-failure
# Print the no-host-clock result so the job log records which symbol tool this leg used.
"$ctest_bin" --test-dir "$repo_root/build-cmake-3.25.3" \
  -R '^no_host_clock$' --no-tests=error -V
"$cmake_bin" --install "$repo_root/build-cmake-3.25.3" --prefix "$stage"

rm -rf "$relocated"
mv "$stage" "$relocated"
"$cmake_bin" --preset cmake-3.25.3-relocated -S "$repo_root"
"$cmake_bin" --build "$repo_root/build-cmake-3.25.3-relocated" --verbose
# Run the full suite once against the relocated CMake-floor build. This covers the complete expected inventory
# and the installed consumers while avoiding a duplicate 20-40 minute stream against the pre-install tree.
"$ctest_bin" --test-dir "$repo_root/build-cmake-3.25.3-relocated" \
  -E "$docs_exclude" --output-on-failure --no-tests=error --output-junit "$temp_root/relocated-tests.xml"
grep -vE "$docs_exclude" "$repo_root/tests/expected-tests.txt" > "$temp_root/expected-lane.txt"
bash "$repo_root/.github/scripts/verify-test-inventory.sh" \
  "$temp_root/relocated-tests.xml" "$temp_root/expected-lane.txt" --installed
