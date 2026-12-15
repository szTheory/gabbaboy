#!/usr/bin/env bash
set -euo pipefail

if (( $# < 2 )); then
  echo 'Usage: scripts/commit-planning.sh "commit message" .planning/file [...]' >&2
  exit 2
fi

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
cd -- "$root"
planning="$root/.planning"
link=$(git ls-files --stage -- .planning)
if [[ "$link" != '160000 '*$' 0\t.planning' || "$link" == *$'\n'* ]] ||
    [[ "$(git -C "$planning" rev-parse --show-toplevel 2>/dev/null)" != "$planning" ]]; then
  echo 'Initialize the private planning submodule before committing planning files.' >&2
  exit 1
fi
if git -C "$planning" rev-parse --verify --quiet MERGE_HEAD > /dev/null; then
  echo 'Resolve the merge inside the planning submodule before making a scoped planning commit.' >&2
  exit 1
fi

message=$1
shift
for file in "$@"; do
  relative=${file#.planning/}
  if [[ "$relative" == "$file" || -d "$file" ]]; then
    echo "Name an explicit planning file under .planning/ ($file)." >&2
    exit 2
  fi
  case "$relative" in
    ''|/*|*/|*//*|./*|*/./*|../*|*/../*|*/..|-*|:*)
      echo "Use a literal submodule-relative filename ($file)." >&2
      exit 2
      ;;
  esac
done

before=$(git -C "$planning" rev-parse HEAD)
GIT_LITERAL_PATHSPECS=1 gsd_run commit-to-subrepo "$message" --files "$@"
if [[ "$(git -C "$planning" rev-parse HEAD)" == "$before" ]]; then
  echo 'No planning commit was created.' >&2
  exit 1
fi
