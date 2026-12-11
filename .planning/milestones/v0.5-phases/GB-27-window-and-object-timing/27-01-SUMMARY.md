---
phase: GB-27-window-and-object-timing
plan: "01"
subsystem: ppu
tags: [DMG, PPU, object-fetch, state-codec]

requires:
  - phase: GB-26
    provides: Per-instance DMG background fetch/output, mode ownership, and public state codec
provides:
  - Bounded per-instance DMG object fetch, raw plane latches, and merge/output progress
  - Public save/restore validation for object fetch state and pending pixels
  - Independent object pixel/event expectations with causal-negative controls
affects: [GB-27 subsequent plans, Phase 28 final integration]

actuals:
  tokens: 16593
  tasks: 2
  commits: 4
commits: 4
plan_head_before: 337c467345475e7f4253bad9efba57af58b31c3d
plan_head_after: c0c83218b866fcfb798fcc70dc42e331a7881f71

tech-stack:
  added: []
  patterns: [bounded per-instance fetch stages, captured raw object rows, validate-before-apply state loading]

key-files:
  created:
    - .planning/phases/GB-27-window-and-object-timing/27-EXPECTATIONS.md
    - .planning/phases/GB-27-window-and-object-timing/deferred-items.md
  modified:
    - src/core/gabbaboy.c
    - src/core/gabbaboy_test.h
    - tests/test_ppu.c
    - tests/test_state_codec.c
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
    - tests/scripts/verify-ppu-fixtures.py

key-decisions:
  - "Keep object fetch as a bounded DMG-only software timing model; this plan makes no hardware-equivalence claim."
  - "Capture object plane bytes at their fetch reads, then compose the retained raw pixels with live palette and priority inputs."

patterns-established:
  - "Name object wait, plane-read, merge, and output events so pixel and transfer-boundary evidence share an explicit origin."
  - "Validate serialized object identity, stage, address, and pending-pixel relationships before applying any restored state."

requirements-completed: []
coverage:
  - id: D1
    description: "A single ordinary DMG object emits its independently expected raw row from captured plane bytes and advances the transfer timeline."
    verification:
      - kind: unit
        ref: "build/tests/test_ppu ppu_object_tracer"
        status: pass
      - kind: unit
        ref: "build/tests/test_ppu ppu_object_latch_controls"
        status: pass
      - kind: integration
        ref: "ctest --preset phase1 -R ^ppu_owned_pixel_controls$"
        status: pass
    human_judgment: false
  - id: D2
    description: "Public restore across object fetch cuts preserves future pixels and the same single HBlank event; invalid relations reject before mutation."
    verification:
      - kind: unit
        ref: "build/tests/test_state_codec state_object_tracer"
        status: pass
      - kind: unit
        ref: "build/tests/test_state_codec state_object_bounds"
        status: pass
    human_judgment: false
  - id: D3
    description: "The registered owned-observation controls compare independent object samples and reject stale-plane and incorrect-boundary mutations."
    verification:
      - kind: other
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_object_tracer|ppu_object_latch_controls|state_object_tracer|state_object_bounds|ppu_owned_pixel_controls|ppu_owned_boundary_controls)$' (pixel negatives=10; boundary negatives=5)"
        status: pass
    human_judgment: false

duration: 58min
completed: 2026-12-05
status: complete
---

# Phase 27 Plan 01: Window and Object Timing Summary

**DMG object fetch now latches raw plane bytes through output and public restore, with independent pixel, event, and causal-negative controls**

## Performance

- **Duration:** 58 min
- **Started:** 2026-12-05T08:35:22Z
- **Completed:** 2026-12-05T09:33:00Z
- **Tasks:** 2
- **Plan files changed:** 8
- **Source revision for focused controls:** c0c83218b866fcfb798fcc70dc42e331a7881f71

## Accomplishments

- Added a bounded, per-instance DMG object fetch schedule with captured low/high plane bytes, pending raw pixels, merge, and output events. Reset, LCD-off, and line lifecycle clear the added state.
- Added public save/restore continuation checks across object fetch cuts and CRC-valid relation checks that reject invalid state before mutation.
- Added independent raw-pixel and event expectations plus six focused CTest registrations. The owned pixel comparator rejected 10 causal mutations; the owned boundary comparator rejected 5.

## Task Commits

Task 1 was committed in three focused slices:

1. 98aec196 — pin independent object tracer rows
2. 5c488ca6 — model DMG object fetch latches
3. 3306ff15 — record object latch evidence

Task 2:

4. c0c83218 — register object timing controls

## Files Created/Modified

- 27-EXPECTATIONS.md — independent expected raw row, fetch event offsets, and source origin.
- deferred-items.md — records a pre-existing workflow-ledger parsing issue.
- src/core/gabbaboy.c — object fetch state, stage progression, output composition, serialization, and validation.
- src/core/gabbaboy_test.h — named object capture and output observations.
- tests/test_ppu.c — guest-reached row, latch, palette, and timing controls.
- tests/test_state_codec.c — public continuation and invalid-state controls.
- tests/CMakeLists.txt, tests/expected-tests.txt, tests/scripts/verify-ppu-fixtures.py — focused selection, inventory, and independent comparator controls.

## Decisions Made

- Object fetch remains DMG-only and is documented as a software timing contract. This plan makes no hardware-equivalence claim.
- The raw object row is fixed at its plane reads; palette and priority are applied during later composition.
- PPU-04, PPU-05, and PPU-06 remain phase-wide requirements and are not marked complete by this first plan.

## Verification

Task 1 focused direct checks:

    cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_object_tracer && build/tests/test_ppu ppu_object_latch_controls && build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds

Task 2 exact CTest selection, rerun at the recorded source revision:

    cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_object_tracer|ppu_object_latch_controls|state_object_tracer|state_object_bounds|ppu_owned_pixel_controls|ppu_owned_boundary_controls)$'

All six selected tests passed. Positive controls cover the object raw row, fetch/output events, state continuation, and bounds validation. The causal controls reported 10 pixel and 5 boundary mutations rejected by their intended assertions. The owned software timing check also passed with the revised object-FIFO boundary values. No integrated cross-platform suite, historical ROM corpus, or hardware test was run.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Clear object state during reset**
- **Found during:** Task 1
- **Issue:** The newly introduced object-fetch fields were not included in the existing reset path, allowing old latch progress to survive reset.
- **Fix:** Route reset through the object-pipeline clear helper and exercise lifecycle clearing in the focused controls.
- **Files modified:** src/core/gabbaboy.c, tests/test_ppu.c
- **Verification:** Task 1 direct controls and the six-test CTest selection passed.
- **Committed in:** 5c488ca6

**2. [Rule 1 - Regression] Update software boundary expectations for object FIFO progress**
- **Found during:** Task 1
- **Issue:** An existing owned timing assertion still encoded the replaced fixed object-delay model.
- **Fix:** Update the test's object boundary values to follow the observed dot-progressed object output while keeping expectations explicitly software-scoped.
- **Files modified:** tests/test_ppu.c
- **Verification:** build/tests/test_ppu ppu_timing_fetch and the focused CTest selection passed.
- **Committed in:** c0c83218

**3. [Rule 1 - Test harness bug] Separate pixel and boundary observation records**
- **Found during:** Task 2
- **Issue:** The owned observation mode could mix pixel and boundary records, preventing the independent boundary comparator from consuming only its declared records.
- **Fix:** Keep pixel and boundary observation scopes separate and compare each against its own expected contract.
- **Files modified:** tests/test_ppu.c, tests/scripts/verify-ppu-fixtures.py
- **Verification:** The focused CTest selection passed; causal-negative output reported 10 pixel and 5 boundary rejections.
- **Committed in:** c0c83218

**Total deviations:** 3 auto-fixed (3 Rule 1).  
**Impact on plan:** These fixes were required for reset correctness and for the focused controls to assert the new timing behavior. No package, API, adapter, CGB-timing, or external-ROM scope was added.

## Issues Encountered

- gsd_run windows append could not record the deviations because the pre-existing .planning/WINDOWS.md ledger contains an invalid status value (resolved) on entry 19. This unrelated ledger was left unchanged and recorded in deferred-items.md.
- No authentication gates occurred. No test was skipped or left unrun from the plan's focused verification.

## Known Stubs

None. The stub scan only matched explicit empty-value mutations used by the fixture verifier's negative controls.

## Threat Flags

None. The added state fields and validation remain within the plan's guest-memory-to-fetch and public-state trust boundaries.

## Requirements and Next Phase Readiness

This plan contributes object behavior and timing evidence toward PPU-04, PPU-05, and PPU-06. Those phase-wide requirements remain pending for the remaining Phase 27 plans. The next plan can build on the captured-row and named-event contract; no owner gameplay, hardware, or manual UAT action is required.

---
*Phase: GB-27-window-and-object-timing*  
*Plan: 01*  
*Completed: 2026-12-05*

## Self-Check: PASSED

- Summary and deferred-items files exist.
- All four task commits and the summary commit are ancestors of the current HEAD.
