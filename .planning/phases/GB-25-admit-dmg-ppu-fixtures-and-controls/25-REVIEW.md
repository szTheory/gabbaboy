---
phase: GB-25-admit-dmg-ppu-fixtures-and-controls
reviewed: 2026-12-03T14:45:52Z
depth: standard
files_reviewed: 6
files_reviewed_list:
  - fixtures/ppu/SOURCES.md
  - fixtures/ppu/manifest.json
  - tests/CMakeLists.txt
  - tests/expected-tests.txt
  - tests/scripts/verify-fixture-admission.py
  - tests/scripts/verify-ppu-fixtures.py
findings:
  critical: 1
  warning: 2
  info: 0
  total: 3
  necessity: 0
status: issues_found
---

# Phase GB-25: Code Review Report

**Reviewed:** 2026-12-03T14:45:52Z  
**Depth:** standard  
**Files Reviewed:** 6  
**Status:** issues_found

## Summary

Reviewed the six scoped source files and the Phase 25 fixture-admission contract. The fixed nine-row inventory is present and currently remains ineligible, but the audit can trust a manifest's payload claims without checking the committed bytes, and the registered repository gate does not validate the live PPU manifest. The documented Mooneye tree pin also disagrees with the checker and phase research.

## Critical Issues

### CR-01: [BLOCKER] Audit accepts payload claims without verifying committed bytes

**File:** `tests/scripts/verify-ppu-fixtures.py:306-322`
**Classification:** BLOCKER
**Issue:** `case_record` marks a payload admitted when the manifest says `status: admitted` and supplies syntactically valid paths, sizes, and SHA-256 strings. It never reads the ROM or reference blobs from `--rev` or compares their actual sizes and hashes. Setting the record to `eligible` therefore lets `--audit` report success for missing, unrelated, or changed payload bytes. This defeats the required immutable byte-identity check.
**Fix:** Read each admitted payload with `bounded_git_blob(root, rev, path, limit)`, constrain paths to the fixed PPU payload locations, and compare the returned byte count and SHA-256 before setting `payload_admitted` or `eligible`. Until that check exists, reject `status: admitted` and keep every case ineligible.

## Warnings

### WR-01: [WARNING] Repository gate accepts malformed PPU inventory metadata

**File:** `tests/scripts/verify-fixture-admission.py:855-863`; `tests/CMakeLists.txt:937-939`
**Classification:** WARNING
**Issue:** The repository gate accepts any contents for `manifest.json` and `SOURCES.md` as long as those are the only two files under `fixtures/ppu`. The new CTest runs `--self-test-admission`, which exercises synthetic manifests but never checks the repository's actual manifest. Removing or duplicating a fixed ID, or replacing the live manifest with invalid JSON, therefore does not fail these gates even though keeping all nine IDs visible is a Phase 25 requirement.
**Fix:** Add an inventory-validation mode that checks the actual candidate PPU manifest and evidence files while allowing their documented ineligible status, then register that check in CTest and call it from the repository admission gate.

### WR-02: [WARNING] SOURCES.md records the wrong Mooneye tree hash

**File:** `fixtures/ppu/SOURCES.md:11`
**Classification:** WARNING
**Issue:** The Mooneye tree is recorded as `2b8c52424a49a2a7466eea060a6adde755e1067aa`, but the manifest and checker pin `2b8c52424a49a2a7466cf631fd8992c53d0de2fa` (`fixtures/ppu/manifest.json:437`, `tests/scripts/verify-ppu-fixtures.py:35`), matching the Phase 25 research record. The source ledger therefore identifies a different tree from the one the checker accepts.
**Fix:** Correct the tree value in `SOURCES.md` to the reviewed pin and cross-check the commit/tree pair before changing the source record.

---

_Reviewed: 2026-12-03T14:45:52Z_  
_Reviewer: the agent (gsd-code-reviewer)_  
_Depth: standard_
