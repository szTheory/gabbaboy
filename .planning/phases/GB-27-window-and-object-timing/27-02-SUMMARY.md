---
phase: GB-27-window-and-object-timing
plan: "02"
subsystem: ppu
tags: [dmg, ppu, objects, palette, timing, state]
requires:
  - phase: GB-27-window-and-object-timing
    provides:
      - Bounded fetched-object metadata and public state continuation from Plan 27-01
provides:
  - Independent DMG object raw-index, rank, transparency, and behind-BG composition controls
  - Guest-timed BGP, OBP0, and OBP1 cutoff records with raw indices and final shades
  - Registered composition and palette causal controls with an immutable Phase 26 sample set
affects: [GB-27-03, GB-27-04, GB-27-05, GB-27-07, PPU-04, PPU-05]
actuals:
  tokens: 8316
  tasks: 2
  commits: 2
commits: 2
plan_head_before: d2e8d15530c9d010fa012144b8fe7845be46f4aa
plan_head_after: 7ba0f932ab33bd9ef3117c339435ec18d01a16a9
tech-stack:
  added: []
  patterns:
    - Guest bus writes are checked against named PPU output timestamps and hand-derived raw rows
key-files:
  created: []
  modified:
    - tests/test_ppu.c
    - tests/test_state_codec.c
    - tests/scripts/verify-ppu-fixtures.py
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
    - .planning/phases/GB-27-window-and-object-timing/27-EXPECTATIONS.md
key-decisions: []
patterns-established:
  - Owned pixel palette records preserve each authored raw index beside the emitted shade.
  - Causal controls mutate rank, palette selection, and cutoff independently against fixed expected values.
requirements-completed: []
coverage:
  - id: D1
    description: DMG object composition resolves raw-zero transparency, X/OAM rank, and the winning behind-BG flag in the declared order.
    requirement: PPU-04
    verification:
      - kind: unit
        ref: build/tests/test_ppu ppu_object_composition; build/tests/test_ppu ppu_object_composition_controls
        status: pass
      - kind: unit
        ref: build/tests/test_state_codec state_object_tracer; build/tests/test_state_codec state_object_bounds
        status: pass
      - kind: integration
        ref: ctest --preset phase1 -R '^(ppu_object_(composition|composition_controls)|frame_composition_sprites|frame_composition_priority|ppu_owned_pixel_controls)$'
        status: pass
    human_judgment: false
  - id: D2
    description: Timestamped guest writes update BGP, OBP0, and OBP1 at the independently declared output cutoffs.
    requirement: PPU-05
    verification:
      - kind: unit
        ref: build/tests/test_ppu ppu_object_palette; build/tests/test_ppu ppu_object_palette_controls
        status: pass
      - kind: integration
        ref: ctest --preset phase1 -R '^(ppu_object_(palette|palette_controls)|ppu_fetch_palette|ppu_owned_pixel_controls)$'
        status: pass
    human_judgment: false
  - id: D3
    description: New PPU cases are inventoried while Phase 26's pinned pixel samples remain unchanged.
    verification:
      - kind: other
        ref: ctest --preset phase1 -R '^(ppu_fixed_inventory|ppu_fetch_evidence_controls)$'
        status: pass
    human_judgment: false
duration: "32m (lower bound; executor start timestamp was not carried into continuation)"
completed: 2026-12-05
status: complete
---

# Phase 27 Plan 02: Window and Object Timing Summary

**Fetched DMG objects compose by raw index and rank, with guest-timed BGP/OBP cutoffs and causal controls.**

**Traceability correction:** This plan contributes evidence toward PPU-04 and PPU-05, but later Phase 27 plans still declare both requirements. The plan therefore does not complete either phase-wide requirement; their premature completion marks were withdrawn while the remaining plans run.

## Performance

- **Duration:** 32 minutes from the earliest task-owned check record; the earlier executor start was not persisted across continuation.
- **Started:** 2026-12-05T10:04:42Z (earliest task-owned check record).
- **Completed:** 2026-12-05T10:36:24Z.
- **Tasks:** 2.
- **Files modified:** 6.
- **Task commits:** 2, measured from `plan_head_before` through `plan_head_after`.

## Accomplishments

- Added independent guest fixtures for raw-zero transparency, nonidentity BGP/OBP maps, winner rank before behind-BG, equal-X OAM ties, and a hidden winner that does not expose a lower-ranked object.
- Added real guest BGP, OBP0, and OBP1 writes around object work. The checks record the write timestamps, authored object raw indices, and resulting shades at the expected output cutoffs.
- Registered four object composition/palette checks and causal controls. Kept Phase 26 evidence samples frozen while extending the live owned-pixel checker.
- Retained the public object-state continuation and CRC-valid refusal checks from Task 1; no production core changes were needed in this plan because Plan 27-01 had already supplied the fetched-object implementation.

## Task Commits

1. **Task 1: Expand captured objects to the full declared composition truth table** — `7ddf1bda` (`test(GB-27-02): add fetched object composition controls`).
2. **Task 2: Prove palette writes at real output cutoffs through object work** — `7ba0f932` (`test(GB-27-02): prove object palette cutoffs`).

## Files Modified

- `tests/test_ppu.c` — authored composition truth cases, real guest palette writes, and targeted causal controls.
- `tests/test_state_codec.c` — added invalid pending-object identity refusal coverage.
- `tests/scripts/verify-ppu-fixtures.py` — validates raw/shade records, rejects composition and palette mutants, and preserves Phase 26 samples separately.
- `tests/CMakeLists.txt`, `tests/expected-tests.txt` — registered the four new checks with 60-second timeouts and inventory entries.
- `27-EXPECTATIONS.md` — records the independent pixel rows, public continuation witnesses, guest instruction timing, cutoff derivation, and check results.

## Checks Performed

Task 1 exact command:

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_object_composition && build/tests/test_ppu ppu_object_composition_controls && build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds
```

Result: exit 0. The composition positives, four named composition mutations, object-state continuation, invalid identity/attribute relations, lifecycle, and inactive-model checks passed. Existing `frame_composition_sprites` and `frame_composition_priority` controls also exited 0.

Task 2 exact command:

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_object_(composition|composition_controls|palette|palette_controls)|frame_composition_sprites|frame_composition_priority|ppu_fetch_palette|ppu_owned_pixel_controls)$'
```

Result: all 8 selected CTests passed. The OBP guest write shares output X=10's software timestamp; device advancement precedes the store, so X=10 uses the old palette and X=11 is the first pixel using the new value. This is a software scheduling contract, not a hardware-dot claim.

Supplemental focused checks:

```sh
ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_fixed_inventory|ppu_fetch_evidence_controls)$'
```

Result: both passed. This confirms the new CTest inventory entries and keeps the prior Phase 26 evidence check valid. No integrated cross-platform suite, historical ROM corpus, gameplay action, or hardware measurement was run.

## Decisions Made

None. The declared DMG software-evidence boundary and 2/2 compatibility policy were preserved.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical] Kept historical Phase 26 pixel samples immutable while extending the live owned-pixel records.**

- **Found during:** Task 2.
- **Issue:** The Phase 26 evidence validator and new Phase 27 pixel controls shared one expectation map; adding Phase 27 records there would silently change the accepted historical evidence set.
- **Fix:** Split the frozen Phase 26 samples from the current owned-pixel expectations and validate each against its own fixed table.
- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`.
- **Verification:** `ppu_fetch_evidence_controls` and `ppu_fixed_inventory` passed.
- **Committed in:** `7ba0f932`.

**Total deviations:** 1 correctness-preserving adjustment. No production behavior or scope changed.

## Issues Encountered

- Two Task 1 expected buffers initially covered only row 0, while the OAM fixtures covered eight rows. The expectations were corrected to cover Y=0..7; production code was not changed.
- The first OBP fixture used `$EC`, which left raw color 2 at shade 2 and did not distinguish the desired cutoff. `$CC` was selected from its explicit bit-pair mapping `[0,3,0,3]`; the direct expected-frame check then passed.
- An initial cutoff assumption targeted output X=13/14. The timestamp showed the guest bus write coincided with output X=10. The expected cutoff was corrected using the NOP and `LDH` bus phase schedule and the core's devices-before-store ordering.

## User Setup Required

None. No manual gameplay or hardware verification is required for this plan.

## Known Stubs

None found in the files changed by this plan.

## Deferred Issues

None from this plan. Phase 27's remaining timing cases are still planned work; integrated Phase 28 qualification remains separate.

## Next Phase Readiness

Phase 27 remains active. Plan 27-03 can continue from the current object fetch/composition controls on the authorized branch. No owner action is needed; keep the integrated cross-platform suite for Phase 28.

---
*Phase: GB-27-window-and-object-timing*
*Completed: 2026-12-05*

## Self-Check: PASSED

- Summary file exists at the phase path.
- Task commits `7ddf1bda` and `7ba0f932` are ancestors of the current branch head.
- Initial summary commit `f0bec41a` is present.
