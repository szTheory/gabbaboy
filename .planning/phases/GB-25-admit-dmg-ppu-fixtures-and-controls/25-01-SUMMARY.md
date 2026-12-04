---
phase: GB-25-admit-dmg-ppu-fixtures-and-controls
plan: "01"
subsystem: fixtures
tags:
  - ppu
  - fixture-admission
  - source-provenance
requires: []
provides:
  - Fixed nine-case PPU inventory with immutable source-stage refusal controls
  - Hash-bound pinned source and asset evidence with an explicit qualification blocker
affects:
  - GB-25 plans 25-02 through 25-05 remain blocked by this halted source gate
actuals:
  tokens: 32536
  tasks: 1
  commits: 4
tech-stack:
  added: []
  patterns:
    - Fixed inventory constants with bounded immutable Git-blob checks
    - Metadata-only fixture manifest admission until source qualification passes
key-files:
  created:
    - fixtures/ppu/manifest.json
    - fixtures/ppu/SOURCES.md
    - tests/scripts/verify-ppu-fixtures.py
  modified:
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
    - tests/scripts/verify-fixture-admission.py
key-decisions:
  - Keep all nine identities ineligible until every required rights, model, boot, budget, and payload fact is qualified.
  - Treat the Mooneye zero-font recipe as a source-qualified replacement candidate, but do not build PPU ROMs while the boot profile and finite budgets remain unresolved.
  - Do not substitute the Mealybug font or infer DMG-CPU-B from the DMG-blob label.
patterns-established:
  - The offline PPU audit reads only bounded blobs from a full immutable commit ID and preserves its fixed inventory on refusal.
requirements-completed: []
coverage:
  - id: D1
    description: Fixed inventory audit and hostile-input controls refuse missing or unqualified source evidence while preserving all nine IDs.
    human_judgment: false
    verification:
      - kind: integration
        ref: python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission
        status: pass
      - kind: integration
        ref: ctest --test-dir /private/tmp/gabbaboy-gb25-01.euUT23/cmake --output-on-failure -R '^ppu_protocol_admission_controls$'
        status: pass
  - id: D2
    description: The immutable historical audit records the original nine-case source gate at 0/9 and preserves its refusal without treating it as admission; this checks the recorded halt and does not re-adjudicate rights or hardware behavior.
    human_judgment: false
    verification:
      - kind: integration
        ref: python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission --candidate-root . --stage source (expected exit 1; 0/9 source-qualified)
        status: pass
      - kind: integration
        ref: python3 -I tests/scripts/verify-ppu-fixtures.py --audit --rev 73fd983b0954bfc98485791414a0cf44e15f33cb --report <task-temp>/ppu-audit.json (expected exit 1; 0/9 eligible)
        status: pass
      - kind: other
        ref: "25-01-SUMMARY.md remains status: halted; its immutable audit record preserves all nine identities and reports required=9, source_qualified=0, eligible=0."
        status: pass
commits: 4
plan_head_before: 75615ddffcf74e422d4a501df530f374e4dca4fe
plan_head_after: 73fd983b0954bfc98485791414a0cf44e15f33cb
duration: 56m
completed: 2026-12-03
status: halted
---

# Phase GB-25 Plan 01: Admit DMG PPU Fixtures and Controls Summary

**Fail-closed PPU admission controls preserve the nine-case inventory and halt before ROM reproduction while source rights and bounded execution profiles remain unresolved.**

## Performance

- **Duration:** approximately 56 minutes
- **Started:** approximately 2026-12-02T23:35:00-05:00 (start time was not persisted)
- **Completed:** 2026-12-03
- **Tasks:** 1 of 3 complete; Task 2 halted at its source gate; Task 3 not started
- **Files modified:** 6 implementation/evidence files, plus this summary and the phase deferred-items note

## Accomplishments

- Added a fixed nine-ID inventory, bounded immutable source audit, `--check-source`, hostile-input controls, and a finite CTest entry.
- Updated the generic fixture repository gate to allow only the PPU metadata manifest and source record before qualification; it rejects PPU payload files at this stage.
- Reviewed the pinned Mealybug and Mooneye source trees and directly linked notices, recorded all selected source closures and reference image digests, and verified the existing Mooneye zero-font generator output.
- Preserved all nine cases as ineligible. The source checker reports five Mealybug rights blockers and four Mooneye boot-profile blockers; no ROM or PNG payload was admitted and no requirement was completed.

## Task Commits

1. **Task 1: Audit all nine required identities through an offline immutable command** — `0e3a52fe` (`feat`)
2. **Task 2: Record the source qualification blockers** — `fc0fbc04` (`docs`)
3. **Task 2 correction: Restore per-case source evidence bindings** — `5d37a853` (`docs`)
4. **Task 2 correction: Bind the exact Mooneye tool recipe** — `73fd983b` (`docs`)

## Files Created/Modified

- `fixtures/ppu/manifest.json` — all nine fixed IDs, pinned closures, evidence fields, and ineligible status.
- `fixtures/ppu/SOURCES.md` — pinned provenance, notices, per-case evidence, closure digests, and precise blockers.
- `tests/scripts/verify-ppu-fixtures.py` — immutable source audit, source qualification gate, and rejection controls.
- `tests/scripts/verify-fixture-admission.py` — permits only the PPU metadata-only manifest before source qualification.
- `tests/CMakeLists.txt` and `tests/expected-tests.txt` — register the bounded offline admission control.
- `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/deferred-items.md` — records why the existing cross-phase defect ledger could not accept the unrun reproduction verification.

## Qualification Result

The plan’s hard stop applies. The immutable audit at `73fd983b0954bfc98485791414a0cf44e15f33cb` reported `required=9`, `source_qualified=0`, and `eligible=0` with a nonzero result. The per-case blockers were:

- **Five Mealybug cases:** no affirmative rights evidence for the embedded `old_skool_outline_thick` font or selected screenshots; `DMG-blob` does not identify DMG-CPU-B; RGBDS has no pinned version; bootless PPU initialization and finite runtime limits are not established.
- **Four Mooneye cases:** source, rights, model, and tool evidence were recorded, but no bootless PPU start profile or finite per-case execution budgets were established. No selected PPU ROM was built, byte-checked, or run through the result protocol.

The Mooneye zero-font generator emitted 2,032 bytes with the pinned expected SHA-256. The upstream Darkrose font bytes were not copied into the repository. This establishes the replacement asset identity only; it does not qualify a PPU ROM or the unresolved execution profile.

## Verification

- `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission` — passed: synthetic complete source record accepted; source-binding and immutable-audit negatives rejected.
- `python3 -I -c 'import runpy; module = runpy.run_path("tests/scripts/verify-fixture-admission.py"); print("repository controls passed:", module["_run_repository_controls"]())'` — passed, 7 repository controls.
- `cmake -S . -B /private/tmp/gabbaboy-gb25-01.euUT23/cmake -DBUILD_TESTING=ON` — passed.
- `ctest --test-dir /private/tmp/gabbaboy-gb25-01.euUT23/cmake --output-on-failure -R '^ppu_protocol_admission_controls$'` — passed, 1/1.
- `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission --candidate-root . --stage source` — intentionally returned 1; candidate remained 0/9 source-qualified.
- `python3 -I tests/scripts/verify-ppu-fixtures.py --check-source --rev 73fd983b0954bfc98485791414a0cf44e15f33cb` — intentionally returned 1; 0/9 source-qualified.
- `python3 -I tests/scripts/verify-ppu-fixtures.py --audit --rev 73fd983b0954bfc98485791414a0cf44e15f33cb --report <task-temp>/ppu-audit.json` — intentionally returned 1; all nine IDs were preserved and 0/9 were eligible.

The literal `--rev HEAD` precondition form was tried and rejected because this checker requires a full lowercase commit ID. The same check was rerun successfully against the immutable full ID above and returned the expected qualification refusal.

## Decisions Made

- The Mooneye README’s statement that all test ROMs were manually run on listed devices, together with the four DMG pass headers, supports those cases on the named DMG-CPU-B device. This is an author-attested suite claim, not a per-case hardware log.
- The Mooneye zero-font replacement preserves the include size and result protocol based on source inspection; no PPU ROM was built under the blocked source gate.
- Mealybug’s font and image rights remain unresolved. The plan forbids substituting that font, so those cases cannot advance.
- Requirements PPU-01 and PPU-02 remain pending. The refusal is not successful fixture admission.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking issue] Allowed the metadata-only PPU manifest through the generic fixture gate**
- **Found during:** Task 1
- **Issue:** CMake preconfiguration treated `fixtures/ppu/manifest.json` as a generic product fixture manifest and rejected its PPU-specific schema.
- **Fix:** Added an explicit metadata-only PPU exception and a negative control rejecting unqualified PPU payload paths.
- **Verification:** Generic repository controls passed; CMake configuration and `ppu_protocol_admission_controls` passed.
- **Committed in:** `0e3a52fe`.

**2. [Rule 1 - Bug] Bound the source evidence anchors and exact tool recipe used by the immutable audit**
- **Found during:** Task 2
- **Issue:** The first immutable audit found that the per-case evidence anchors and combined WLA-DX version/command strings were not bound in `SOURCES.md`.
- **Fix:** Restored case-specific source sections and a literal binding for the pinned WLA-DX identity and command.
- **Verification:** The final immutable audit reaches the documented rights and boot-profile blockers for all nine cases and retains the fixed inventory.
- **Committed in:** `5d37a853`, `73fd983b`.

**Total deviations:** 2 auto-fixed (Rule 3: 1; Rule 1: 1)
**Impact on plan:** These fixes made the fail-closed audit usable. They did not admit any external payload or change emulator behavior.

## Issues Encountered

- The existing `.planning/WINDOWS.md` has a pre-existing entry with status `resolved` that the ledger append command rejects. The optional `unrun-verify` append made no change; the issue is recorded in `deferred-items.md`.
- The `--rev HEAD` alias is rejected by the immutable checker; the full commit ID form works and was used for the final qualification check.

## User Setup Required

None.

## Next Phase Readiness

Phase GB-25 plan 25-01 is halted; the phase is not complete. Do not start Task 3 or dependent plans until the source rights, model, bootless PPU state, and finite budgets are resolved. The plan recommends an owner rescope with `$gsd-discuss-phase 25`; no user action is needed merely to keep this stop in place.

---
*Phase: GB-25-admit-dmg-ppu-fixtures-and-controls*
*Completed: 2026-12-03 (halted at the planned source qualification gate)*

## Self-Check: PASSED
