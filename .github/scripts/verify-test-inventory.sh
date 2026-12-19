#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

_self_test_inventory_cases() {
  inventory_selftest_dir=$(mktemp -d "${TMPDIR:-/tmp}/gabbaboy-inventory-selftest.XXXXXXXXXX")
  trap 'rm -rf -- "$inventory_selftest_dir"' EXIT
  repo_root=$(cd "$script_dir/../.." && pwd)
  python3 -I "$repo_root/tests/scripts/verify-platform-ledgers.py" --check --repo-root "$repo_root" || {
    echo 'inventory self-test rejected the repository platform ledgers' >&2
    return 1
  }

  printf '%s\n' age_stall_window cgb_speed_fixture_digest > "$inventory_selftest_dir/required"
  cat > "$inventory_selftest_dir/complete.xml" <<'XML'
<testsuites><testsuite>
  <testcase name="age_stall_window"/>
  <testcase name="cgb_speed_fixture_digest"/>
</testsuite></testsuites>
XML
  bash "$0" "$inventory_selftest_dir/complete.xml" "$inventory_selftest_dir/required" --core-only >/dev/null || {
    echo 'inventory self-test rejected a complete required report' >&2
    return 1
  }
  cat > "$inventory_selftest_dir/missing.xml" <<'XML'
<testsuites><testsuite><testcase name="cgb_speed_fixture_digest"/></testsuite></testsuites>
XML
  if bash "$0" "$inventory_selftest_dir/missing.xml" "$inventory_selftest_dir/required" --core-only >/dev/null 2>&1; then
    echo 'inventory self-test accepted a genuinely missing required test' >&2
    return 1
  fi
  # A partial PR run records only the tests it executed; an extra unrelated case must not mask the missing name.
  cat > "$inventory_selftest_dir/partial.xml" <<'XML'
<testsuites><testsuite>
  <testcase name="age_stall_window"/>
  <testcase name="unrelated_extra"/>
</testsuite></testsuites>
XML
  if bash "$0" "$inventory_selftest_dir/partial.xml" "$inventory_selftest_dir/required" --core-only >/dev/null 2>&1; then
    echo 'inventory self-test accepted a partial report that omits one required test' >&2
    return 1
  fi
  # The Windows ledger is documentation plus names. A comment header (including an indented
  # comment) must be skipped, not compared as a required test name.
  cat > "$inventory_selftest_dir/commented-required" <<'LEDGER'
# Positive Windows CTest inventory ledger (header comment).
#   indented comment
age_stall_window
cgb_speed_fixture_digest
LEDGER
  bash "$0" "$inventory_selftest_dir/complete.xml" "$inventory_selftest_dir/commented-required" --core-only >/dev/null || {
    echo 'inventory self-test rejected a commented required ledger' >&2
    return 1
  }
  # A comment-only ledger contributes no names, so a nonempty passing report must be rejected.
  printf '%s\n' '# only a header' > "$inventory_selftest_dir/comment-only"
  if bash "$0" "$inventory_selftest_dir/complete.xml" "$inventory_selftest_dir/comment-only" --core-only >/dev/null 2>&1; then
    echo 'inventory self-test accepted a comment-only required ledger' >&2
    return 1
  fi
  echo 'CTest platform inventory self-test passed; real-ledger equation, complete-report acceptance, commented-ledger acceptance, missing-test rejection, comment-only rejection, and partial-report rejection verified.'
}

self_test_inventory() {
  _self_test_inventory_cases
  bash "$script_dir/test-inventory-cleanup.sh" "$0"
}

if [[ $# -eq 1 && "$1" == '--self-test-core' ]]; then
  _self_test_inventory_cases
  exit 0
fi

if [[ $# -eq 1 && "$1" == '--self-test' ]]; then
  self_test_inventory
  exit 0
fi

if [[ $# -lt 2 || $# -gt 3 ]]; then
  echo "Usage: $0 <junit-report> <expected-tests-file> [--core-only|--installed] | --self-test" >&2
  exit 2
fi

report=$1
expected_file=$2
inventory=${3:---core-only}
[[ -s "$report" ]] || { echo "Missing or empty CTest report: $report" >&2; exit 1; }
[[ -s "$expected_file" ]] || { echo "Missing or empty expected inventory: $expected_file" >&2; exit 1; }

if grep -Eq '<(failure|error)([[:space:]>]|/)' "$report"; then
  echo "CTest report contains failed or errored cases" >&2
  exit 1
fi

if grep -Eq '<skipped([[:space:]>]|/)' "$report"; then
  echo "CTest report contains skipped cases" >&2
  exit 1
fi

expected=$(mktemp)
actual=$(mktemp)
trap 'rm -f "$expected" "$actual"' EXIT
awk '{ sub(/\r$/, ""); if ($0 == "" || $0 ~ /^[[:space:]]*#/) next; print }' "$expected_file" > "$expected"
if [[ "$inventory" == "--core-only" ]]; then
  sed -i.bak '/^installed_/d' "$expected"
  rm -f "$expected.bak"
elif [[ "$inventory" != "--installed" ]]; then
  echo "Unknown inventory mode: $inventory" >&2
  exit 2
fi

sed -nE 's/.*<testcase[^>]*name="([^"]+)".*/\1/p' "$report" | LC_ALL=C sort > "$actual"
LC_ALL=C sort -o "$expected" "$expected"
if ! diff -u "$expected" "$actual"; then
  echo "Executed CTest inventory differs from the required inventory" >&2
  exit 1
fi

echo "Verified $(wc -l < "$actual" | tr -d ' ') executed CTest cases; none skipped."
