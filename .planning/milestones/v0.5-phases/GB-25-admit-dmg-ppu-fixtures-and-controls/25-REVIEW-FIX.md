---
phase: GB-25-admit-dmg-ppu-fixtures-and-controls
fixed_at: 2026-12-03T15:03:57Z
review_path: .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-REVIEW.md
iteration: 1
findings_in_scope: 3
fixed: 3
skipped: 0
status: all_fixed
---

# Phase GB-25: Code Review Fix Report

**Fixed at:** 2026-12-03T15:03:57Z
**Source review:** `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-REVIEW.md`
**Iteration:** 1

**Summary:**
- Findings in scope: 3
- Fixed: 3
- Skipped: 0

## Fixed Issues

### CR-01: Audit accepts payload claims without verifying committed bytes

- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`
- **Commit:** `65919037`
- **Applied fix:** The audit reads ROM and image-reference blobs from the audited commit at fixed PPU paths, then checks actual byte lengths and SHA-256 digests before marking payloads admitted. Synthetic controls cover valid bytes, a missing blob, a mismatched digest, and a redirected path.
- **Status:** fixed: requires human verification (logic finding)

### WR-01: Repository gate accepts malformed PPU inventory metadata

- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`, `tests/scripts/verify-fixture-admission.py`, `tests/CMakeLists.txt`, `tests/expected-tests.txt`
- **Commit:** `b31cc9ed`
- **Applied fix:** Added candidate inventory validation for the nine fixed IDs and their bound source-closure evidence while requiring payloads to remain pending and cases to remain ineligible. Wired the check into CTest and the repository admission gate, and updated the expected CTest inventory and admitted-change count.
- **Status:** fixed: requires human verification (gate logic finding)

### WR-02: SOURCES.md records the wrong Mooneye tree hash

- **Files modified:** `fixtures/ppu/SOURCES.md`
- **Commit:** `634facf7`
- **Applied fix:** Corrected the Mooneye tree value to `2b8c52424a49a2a7466cf631fd8992c53d0de2fa`, matching the fixed manifest and checker pin and the Phase 25 research record.
- **Status:** fixed

## Verification

Verification ran in the main checkout because `workflow.use_worktrees` is `false`. CMake used a temporary build directory, which was removed after the checks.

- Python syntax checks passed for both modified checker scripts.
- `verify-ppu-fixtures.py --self-test-admission` passed, including committed payload and malformed inventory controls.
- `verify-ppu-fixtures.py --check-inventory --candidate-root .` passed with all nine fixed IDs.
- `verify-fixture-admission.py --check-repository --repo-root .` passed.
- CMake configuration passed and validated the registered test inventory.
- Focused CTest run passed: `ppu_protocol_admission_controls`, `ppu_fixed_inventory`, and `fixture_admission_repository`.
- The Mooneye commit/tree pair matched the manifest, checker, source record, and Phase 25 research.

All nine PPU cases remain ineligible. The source qualification halt remains active; this fix did not change licensing, toolchain, or bootless-profile evidence.

---

_Fixed: 2026-12-03T15:03:57Z_
_Fixer: the agent (gsd-code-fixer)_
_Iteration: 1_
