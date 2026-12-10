---
phase: 28-continuation-performance-and-scope-qualification
reviewed: 2026-12-06T20:46:58Z
depth: deep
files_reviewed: 19
files_reviewed_list:
  - .github/scripts/verify-workflow-policy.py
  - .github/workflows/ci.yml
  - docs/model-gates.md
  - docs/ppu-corpus.md
  - docs/support/unreleased.md
  - src/core/gabbaboy.c
  - tests/CMakeLists.txt
  - tests/data/ppu-cost-workload.json
  - tests/data/state-compatibility.json
  - tests/data/state-forks.json
  - tests/fuzz_core.c
  - tests/scripts/run-ppu-qualification.py
  - tests/scripts/verify-cgb-ppu-boundary.py
  - tests/scripts/verify-planning-labels.py
  - tests/scripts/verify-ppu-fixtures.py
  - tests/scripts/verify-ppu-qualification.py
  - tests/scripts/verify-state-pins.py
  - tests/scripts/verify-workflow-policy-coverage.py
  - tests/test_state_codec.c
findings:
  critical: 2
  warning: 0
  info: 0
  total: 2
  necessity: 0
status: issues_found
---

# Phase 28: Code Review Report

**Reviewed:** 2026-12-06T20:46:58Z
**Depth:** deep
**Files Reviewed:** 19
**Status:** issues_found

## Summary

Reviewed the Phase 28 gap source changes from `5e09a26` through `68dd11a1`, including the final workload inventory pin and report input binding. The state/core changes are comment-only or test/evidence adjustments, and the CI route remains branch-scoped with the existing PR checks. Two blockers remain in the evidence validators: the CGB checker can accept a compile input from a different source tree, and the hosted receipt checker accepts job records with no attempt identity. No tests or CI were run as part of this review.

## Critical Issues

### CR-01: CGB build identity accepts source files from another tree

**Severity:** BLOCKER
**File:** `tests/scripts/verify-cgb-ppu-boundary.py:166`
**Issue:** `command_has_source` accepts any compiler argument ending in `/tests/test_cgb_ppu_boundary.c`, and the dependency check at line 394 accepts any dependency ending in each pinned relative path. The source argument is then omitted from the recorded compiler arguments by the same suffix check at line 411. The CMake cache is checked against the repository root, but these suffix comparisons do not prove that Ninja compiled the repository's source files. A build tree can therefore compile matching-named files from elsewhere while the report separately records the pinned Git blobs as its source identity; forged or stale executable observations could pass as a CGB comparison of the reviewed sources.

**Fix:** Resolve the compile source argument and each dependency against the actual Ninja working directory/build root, normalize platform case/separators, and require exact canonical paths under `ROOT` for every candidate source. Record and validate those resolved paths instead of dropping a source token based on its suffix.

### CR-02: Missing job attempt identity is treated as attempt 1

**Severity:** BLOCKER
**File:** `tests/scripts/verify-ppu-qualification.py:962`
**Issue:** `job.get("run_attempt", 1) != 1` treats an omitted `run_attempt` field as proof that the job belongs to attempt 1. The rest of the check binds the job to the run ID, SHA, and check suite, but it does not independently establish which attempt produced that job record. An incomplete or cross-attempt API readback can therefore be paired with attempt-1 artifacts and accepted as exact-attempt evidence, contrary to the no-retry qualification contract.

**Fix:** Require `type(job.get("run_attempt")) is int` and `job["run_attempt"] == 1`; add a negative control that removes the field and requires rejection.

## Warnings

## Info

---

_Reviewed: 2026-12-06T20:46:58Z_
_Reviewer: the agent (gsd-code-reviewer)_
_Depth: deep_
