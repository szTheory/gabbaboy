#!/usr/bin/env bash
# Bounded Linux collection: retain the unchanged legacy gate, then two source-checked PPU Ir observations.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
CHECKER="$ROOT/tests/scripts/verify-ppu-cost.py"
MODE=""
REV=""
OUTPUT_DIR=""

usage() {
  echo "usage: run-ppu-cost.sh --qualify --rev FULL_SHA [--output-dir DIR] | --self-test-driver [--rev FULL_SHA] [--output-dir DIR]" >&2
}

while (($#)); do
  case "$1" in
    --qualify|--self-test-driver)
      [[ -z "$MODE" ]] || { usage; exit 2; }
      MODE=$1
      shift
      ;;
    --rev)
      (($# >= 2)) || { usage; exit 2; }
      REV=$2
      shift 2
      ;;
    --output-dir)
      (($# >= 2)) || { usage; exit 2; }
      OUTPUT_DIR=$2
      shift 2
      ;;
    *) usage; exit 2 ;;
  esac
done

[[ -n "$MODE" ]] || { usage; exit 2; }
if [[ "$MODE" == --self-test-driver && -z "$REV" ]]; then
  REV=$(git -C "$ROOT" rev-parse HEAD)
fi
[[ "$REV" =~ ^[0-9a-f]{40}$ ]] || { echo "REJECT source-revision: --rev must be a full commit ID" >&2; exit 2; }

if [[ "$MODE" == --qualify ]]; then
  [[ -n "$OUTPUT_DIR" ]] || OUTPUT_DIR="$ROOT/build/phase28/perf"
  [[ "$OUTPUT_DIR" = /* ]] || OUTPUT_DIR="$ROOT/$OUTPUT_DIR"
  exec python3 -I "$CHECKER" --_qualify --rev "$REV" --repo "$ROOT" --output-dir "$OUTPUT_DIR"
fi

if [[ -n "$OUTPUT_DIR" ]]; then
  [[ "$OUTPUT_DIR" = /* ]] || OUTPUT_DIR="$ROOT/$OUTPUT_DIR"
  exec python3 -I "$CHECKER" --_self-test-driver --rev "$REV" --repo "$ROOT" --scratch-parent "$OUTPUT_DIR"
fi
exec python3 -I "$CHECKER" --_self-test-driver --rev "$REV" --repo "$ROOT"
