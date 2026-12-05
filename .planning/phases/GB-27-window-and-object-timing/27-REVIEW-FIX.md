---
phase: GB-27-window-and-object-timing
fixed_at: "2026-12-05T19:26:06Z"
review_path: .planning/phases/GB-27-window-and-object-timing/27-REVIEW.md
iteration: 1
findings_in_scope: 2
fixed: 2
skipped: 0
status: all_fixed
---

# Phase 27: Code Review Fix Report

**Fixed at:** 2026-12-05T19:26:06Z  
**Source review:** `.planning/phases/GB-27-window-and-object-timing/27-REVIEW.md`  
**Iteration:** 1

**Summary:**
- Findings in scope: 2
- Fixed: 2
- Skipped: 0

## Fixed Issues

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

## Skipped Issues

None.

---

_Fixed: 2026-12-05T19:26:06Z_  
_Fixer: the agent (gsd-code-fixer)_  
_Iteration: 1_
