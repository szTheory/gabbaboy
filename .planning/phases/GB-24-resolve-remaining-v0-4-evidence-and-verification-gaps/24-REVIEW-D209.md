---
phase: GB-24-resolve-remaining-v0-4-evidence-and-verification-gaps
reviewed: 2026-12-01T17:46:15Z
depth: standard
files_reviewed: 6
files_reviewed_list:
  - tests/cmake/hygiene.cmake
  - tests/data/state-forks.json
  - tests/scripts/verify-diagnostic-evidence.py
  - tests/scripts/verify-no-phase-paths.py
  - tests/scripts/verify-planning-hygiene.py
  - tests/scripts/verify-workflow-policy-coverage.py
findings:
  critical: 2
  warning: 0
  info: 0
  total: 2
  necessity: 0
status: issues_found
---

# Phase 24: Code Review Report

**Reviewed:** 2026-12-01T17:46:15Z  
**Depth:** standard  
**Files Reviewed:** 6  
**Status:** issues_found

## Summary

The six scoped changes were reviewed against base `cf419c1ce6722167693a95032092d923714bd79a`. Candidate `HEAD` is the same commit; the candidate consists of the six unstaged tracked-file modifications listed below. There was no staged diff. Before this report was created, `git status --short` also showed the unrelated untracked directory `.planning/debug/`. The binary diff for the six reviewed paths has SHA-256 `7b6019b05cb9596525ccc909b4289c0af6f96855b4e6e838cb6d7f491b0a08fb`.

The two blockers are both in the requirement checker: its D-209 current-tracker change breaks the historical boundary mode, and its new prefix comparison does not actually pin original criterion wording. No tests were run as part of this read-only review. The inspected changes preserve FIXT-01 as Pending, retain the un-replayed 19,840-pixel Acid2 mismatch as failed, and keep the existing 30-second CTest timeout and 125-control floor.

Per-file candidate SHA-256 values:

- `tests/cmake/hygiene.cmake`: `5af3af3511d77bb52231eaf9143ef427b29abb68f58c73eb473aadce0a93301d`
- `tests/data/state-forks.json`: `d4f76b80ddfc762b4ee1069cb09cfc6036e12414ade0d613edfc0a694bfdf3ac`
- `tests/scripts/verify-diagnostic-evidence.py`: `a9935e9380d8b8ebb37532940be0358297602a8124370fb52dbce48182fbd54a`
- `tests/scripts/verify-no-phase-paths.py`: `d57d381a9a8639d3f6348f5c7ffdef9bf2600e8062681334e2acf4e032812a9c`
- `tests/scripts/verify-planning-hygiene.py`: `baca9df5828ceb544a88146ced9799a7ce5849f3acbc7f6be81f866c854ca225`
- `tests/scripts/verify-workflow-policy-coverage.py`: `05a16105ddc038c09d0c28a39d46a6063a0f2bd4197db656a805019412ca84f8`

## Critical Issues

### CR-01: Historical boundary mode rejects its valid Phase 22 snapshot

**Classification:** BLOCKER  
**File:** `/private/tmp/gabbaboy-v04-d209-notice-fix/tests/scripts/verify-diagnostic-evidence.py:44,521,1518`

**Issue:** `CURRENT_REQUIREMENTS` now selects `.planning/milestones/v0.4-REQUIREMENTS.md`, and `validate_requirements()` expects the three current dispositions to be Complete. The `--check-boundary` branch still loads only `BOUNDARY_PATHS`, whose requirements input is the historical `.planning/REQUIREMENTS.md`; it validates that snapshot as the Phase 22 boundary and then passes it to the changed `validate_requirements()` at line 1518. That historical snapshot has no archived requirements path and its intended dispositions are Pending. Consequently the explicit historical boundary mode now rejects its valid input, first because the new path is absent and, even if added, because the new Complete expectation contradicts the boundary contract.

**Fix:** Split current-tracker validation from historical-boundary validation, or pass the requirements path and expected dispositions into a shared validator. The current evidence check should read the archived D-209 tracker and require the approved Complete statuses; `--check-boundary` should read `.planning/REQUIREMENTS.md` from its immutable boundary and require the original Pending statuses. Add a positive boundary-mode control so both contracts stay distinct.

### CR-02: Appended text can silently change a completed requirement

**Classification:** BLOCKER  
**File:** `/private/tmp/gabbaboy-v04-d209-notice-fix/tests/scripts/verify-diagnostic-evidence.py:528`

**Issue:** The new `current_defs[key][1].startswith(old_defs[key][1])` check permits any suffix after the baseline criterion. An appended sentence can narrow or weaken a requirement while the checker still accepts its D-209 Complete disposition; for example, a suffix that waives component-specific notice evidence would pass for RIGHTS-01 because the original wording remains a prefix. This defeats the check's stated role of proving that the original criteria were preserved.

**Fix:** Compare each current definition with the exact baseline wording plus only the exact D-209 additions authorized for that requirement, or store the D-209 explanation separately from the criterion. Add a negative control that appends a weakening sentence and require `requirement-definition-changed`.

---

_Reviewed: 2026-12-01T17:46:15Z_  
_Reviewer: the agent (gsd-code-reviewer)_  
_Depth: standard_
