---
phase: GB-27-window-and-object-timing
reviewed: 2026-12-05T19:51:36Z
depth: standard
files_reviewed: 3
files_reviewed_list:
  - src/core/gabbaboy.c
  - tests/test_state_codec.c
  - tests/scripts/verify-ppu-fixtures.py
findings:
  critical: 0
  warning: 1
  info: 0
  total: 1
  necessity: 0
status: issues_found
---

# Phase 27: Code Review Report

**Reviewed:** 2026-12-05T19:51:36Z
**Depth:** standard
**Files Reviewed:** 3
**Status:** issues_found

## Summary

This follow-up review inspected the three source files changed by the previous review fixes. The earlier frame-buffer bounds finding (CR-01) is fixed: the state validator ties terminal x=160 to the completion latch, and both transfer paths check x and line bounds before output. The earlier evidence finding (WR-01) is substantially addressed by capturing bounded configure, build, CTest and `LastTest.log` outputs and validating their hashes and parsed results.

One workflow integration defect remains in the evidence checker: the required code-review disposition step can create an exact phase artifact that the checker currently rejects. No tests were run during this review.

This review makes no hardware, gameplay, historical ROM/Mealybug, or integrated Phase 28 claim. PPU-04/05/06 remain incomplete.

## Warnings

### WR-02: The evidence check rejects the required review disposition artifact

**File:** `tests/scripts/verify-ppu-fixtures.py:3676-3688, 4594-4611`
**Issue:** The Phase 27 evidence allowlist includes the review report, review-fix report, and UAT, but omits `27-REVIEW-DISPOSITION.md`; its self-test explicitly rejects that path. The phase verification workflow writes this disposition file whenever the current review has findings. Therefore, after the required disposition step, the immutable evidence check rejects the evidence commit as containing an undeclared path, preventing the phase from passing its registered evidence gate.
**Fix:** Add this one exact path to the post-implementation bookkeeping allowlist, change the control to accept it while continuing to reject an unrelated phase artifact, then regenerate the exact-head focused gate because the evidence checker itself is source-bound.

---

_Reviewed: 2026-12-05T19:51:36Z_
_Reviewer: the agent (gsd-code-reviewer)_
_Depth: standard_
