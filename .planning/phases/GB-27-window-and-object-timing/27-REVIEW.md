---
phase: GB-27-window-and-object-timing
reviewed: 2026-12-05T18:31:20Z
depth: standard
files_reviewed: 17
files_reviewed_list:
  - src/core/gabbaboy.c
  - src/core/gabbaboy_test.h
  - tests/CMakeLists.txt
  - tests/baseline/state-goldens-v1.json
  - tests/data/state-compatibility.json
  - tests/data/state-forks.json
  - tests/expected-tests.txt
  - tests/scripts/verify-ppu-fixtures.py
  - tests/scripts/verify-state-contract.py
  - tests/scripts/verify-state-forks.py
  - tests/scripts/verify-state-mutants.py
  - tests/scripts/verify-state-pins.py
  - tests/test_dma.c
  - tests/test_ppu.c
  - tests/test_state_codec.c
  - tests/test_state_fork.c
  - docs/state-format.md
findings:
  critical: 1
  warning: 1
  info: 0
  total: 2
  necessity: 0
status: issues_found
---

# Phase 27: Code Review Report

**Reviewed:** 2026-12-05T18:31:20Z  
**Depth:** standard  
**Files Reviewed:** 17  
**Status:** issues_found

## Summary

Reviewed the 17 scoped source, test, fixture, and documentation files, all eight Phase 27 summaries, and the relevant plans. The DMG object/window pipeline is bounded to the documented software cases, but a CRC-valid state can still reach an out-of-bounds pixel access. The final evidence checker also accepts self-reported test success without verifying the claimed output bytes. No tests were run as instructed.

This review makes no hardware, gameplay, historical ROM/Mealybug, or integrated Phase 28 claim. D-297/D-298 remain in force; PPU-04/05/06 remain unchecked, and Phase 28 remains a later gate.

## Critical Issues

### CR-01: BLOCKER — A crafted state can read and write past frame buffers

**Severity:** BLOCKER  
**File:** `src/core/gabbaboy.c:3549-3550, 4200-4201, 4958, 5237-5487`

**Issue:** `ppu_pixel_shade()` indexes the new 160-entry pending-object arrays with `x` without checking its range, then the transfer path writes `frame_working[ly * 160 + x]`. State validation accepts `ppu_output_x == 160` and does not read or cross-check `ppu_transfer_complete`. A CRC-valid DMG state can therefore set mode 3, output x 160, transfer-complete 0, enqueued 160, and a nonempty FIFO while keeping the remaining latches and counts valid. On the next PPU dot, the transfer path reaches the array reads at index 160 and the frame write at `ly * 160 + 160`; on the last visible line that write is past `frame_working`.

**Fix:** Read and validate `ppu_transfer_complete` in `state_validate_relations()`. For DMG mode 3, reject inconsistent terminal progress (x 160 without completion, or completion before x 160), and add a defensive `x < GBB_FRAME_WIDTH` check before pending-array and frame-buffer access. Add a CRC-valid malformed-state control that verifies refusal leaves the receiver unchanged.

## Warnings

### WR-01: WARNING — Qualified evidence accepts fabricated gate results

**Severity:** WARNING  
**File:** `tests/scripts/verify-ppu-fixtures.py:3914-3926, 4250-4281`

**Issue:** `validate_phase27_gate()` trusts the recorded zero exit codes, selected/passed test-name lists, and summary. It only checks that `output_sha256` is a 64-character hex value; it never reads or hashes CTest output. The checker’s own qualified-gate positive control supplies an all-zero digest and zero elapsed times and expects qualification. Configure and build results are likewise unbound to output bytes. The committed evidence at `27-EVIDENCE.md:76-86` records only the asserted hash and summary, not the output. Thus the `qualified` stage establishes that metadata matches the declared inventory, not that the focused commands ran and passed.

**Fix:** Have the qualification step execute the fixed configure, build, and CTest commands and derive the record from their captured results. If results are consumed later, preserve the bounded output artifacts and verify their actual hashes and parsed test outcomes instead of accepting a digest-shaped string.

---

_Reviewed: 2026-12-05T18:31:20Z_  
_Reviewer: the agent (gsd-code-reviewer)_  
_Depth: standard_
