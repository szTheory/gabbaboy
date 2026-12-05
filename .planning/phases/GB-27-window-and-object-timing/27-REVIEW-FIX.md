---
phase: GB-27-window-and-object-timing
fixed_at: "2026-12-05T19:58:14Z"
review_path: .planning/phases/GB-27-window-and-object-timing/27-REVIEW.md
iteration: 2
findings_in_scope: 1
fixed: 1
skipped: 0
status: all_fixed
---

# Phase 27: Code Review Fix Report

**Fixed at:** 2026-12-05T19:58:14Z
**Source review:** `.planning/phases/GB-27-window-and-object-timing/27-REVIEW.md`
**Iteration:** 2

**Current iteration summary:**
- Findings in scope: 1
- Fixed: 1
- Skipped: 0

The prior iteration's CR-01 and WR-01 fixes remain recorded below.

## Iteration 1: Fixed Issues

### CR-01: A crafted state can read and write past frame buffers

**Files modified:** `src/core/gabbaboy.c`, `tests/test_state_codec.c`  
**Commit:** `1171607c051c32f2736b6603b29a69a4c54728cf`  
**Status:** fixed: requires human verification

**Applied fix:** State validation now requires DMG mode-3 output x=160 exactly when transfer is complete. Defensive output/frame bounds checks run before transfer accesses. The new CRC-valid malformed-state control proves load refusal leaves the receiving machine unchanged; its valid x=160/complete=1 counterpart proves legal continuation.

**Checks:** `state_semantic_bounds` passed 1/1. The final Phase 27 focused gate also passed 64/64 at implementation revision `16f7941298fd499a028c040fab7904bedd928328`.

### WR-01: Qualified evidence accepts fabricated gate results

**Files modified:** `tests/scripts/verify-ppu-fixtures.py`, `27-EVIDENCE.md`, `27-VALIDATION.md`, `27-GATE-TRANSCRIPT-v1.json`, and seven bounded output artifacts under `27-gate-transcript-v1/`  
**Commits:** `38318541`, `9efc1b26`, `16f79412`, `e9450f53`, `b41be56b`  
**Status:** fixed: requires human verification

**Applied fix:** Qualification now executes the fixed configure, build and CTest commands at the checker implementation head. It stores a versioned transcript and bounded output artifacts, replacing only the exact checkout-root bytes with `@PROJECT_ROOT@` before hashing. The checker validates artifact hashes, command and exit records, the CTest summary, and exact selected/pass entries from CTest's `LastTest.log`. Its controls reject fabricated digests, summaries and names, plus missing, failed and duplicate result rows.

**Checks:** Configure, build and the full focused CTest gate passed at implementation revision `16f7941298fd499a028c040fab7904bedd928328` (64/64 CTests). The committed evidence check passed at final documentation head `b41be56b`. `ppu_object_evidence_controls` passed 1/1; its 14 self-tests passed with no skips, including acceptance of the genuine transcript and rejection of forged digest, summary and passed-name fields.

#### Follow-on: exact post-implementation bookkeeping allowlist

The immutable-diff check now explicitly permits only `27-REVIEW.md`, `27-REVIEW-FIX.md`, and `27-UAT.md` as post-implementation bookkeeping. No disposition report was created. Controls accept each of these exact paths and reject the plan path, source path, and nonexistent disposition path; no directory wildcard was added.

**Additional commits:** `3a5acbbc` (allowlist and controls), `dde38907` (safe refresh of unchanged committed gate artifacts), `98b54f92` (fresh transcript and evidence).

**Checks:** The final gate passed at implementation revision `dde38907043cc3daf5b1d7aceb9e61487ea8adc2` (64/64 CTests). The immutable check passed at evidence commit `98b54f92`; `ppu_object_evidence_controls` passed 1/1 and all 15 checker tests passed without skips. `27-UAT.md` was regenerated only through `verify-uat-closure.py` and now names that final implementation revision; the closure check passed for 25 automated deliverables and the UAT self-test passed with 21 controls.

## Iteration 2: Fixed Issues

### WR-02: The evidence check rejects the required review disposition artifact

**File modified:** `tests/scripts/verify-ppu-fixtures.py`
**Checker commit:** `72b066b9`
**Status:** fixed: requires human verification

**Applied fix:** Added only the exact `.planning/phases/GB-27-window-and-object-timing/27-REVIEW-DISPOSITION.md` path to the post-implementation bookkeeping allowlist and its per-path positive control. Negative controls still reject arbitrary Phase 27 paperwork, a plan path, and a source path.

**Checks:** Python AST parse and `git diff --check` passed. `--check-object-evidence --rev f2a3313c9c126dff68374476c0413da84baa9a61` passed with the working checker. `--self-test-object-evidence` passed 15/15 with no skips.

## Skipped Issues (Iteration 2)

None.

---

_Fixed: 2026-12-05T19:58:14Z_
_Fixer: the agent (gsd-code-fixer)_  
_Iteration: 2_
