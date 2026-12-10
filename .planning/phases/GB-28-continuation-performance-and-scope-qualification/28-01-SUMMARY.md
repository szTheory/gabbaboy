---
phase: GB-28-continuation-performance-and-scope-qualification
plan: "01"
subsystem: testing
tags: [C17, CMake, CTest, Python, public-state, continuation]
requires:
  - phase: GB-27-window-and-object-timing
    provides: DMG window/object timing state and public continuation controls
provides:
  - DMG window-restart public-state continuation witness and four-category cut inventory
  - Restart-specific causal omission evidence and current-source compatibility pin
affects: [GB-28-plan-02, GB-28-final-qualification]
actuals:
  tokens: 13697
  tasks: 2
  commits: 6
plan_head_before: 3eee864c8e36690862931676f15217fbef632ab0
plan_head_after: 045d17c89e380bef0dced6da01008e8ee038febe
tech-stack:
  added: []
  patterns:
    - Public-load-seeded continuation cuts state their evidence origin and observed transition predicate.
    - Current compatibility evidence pins an extended source separately from immutable historical phase evidence.
key-files:
  created: []
  modified:
    - tests/data/state-forks.json
    - tests/data/state-compatibility.json
    - tests/scripts/verify-state-forks.py
    - tests/scripts/verify-state-pins.py
    - tests/test_state_codec.c
    - tests/test_state_fork.c
key-decisions:
  - Preserve the exact D-298 base and 2/2 tokens while binding the Phase 28 fork extension to its own immutable source revision.
  - Mark the restart witness as CRC-valid public-load-seeded evidence; do not claim guest reachability for the seeded cut.
requirements-completed: []
coverage:
  - id: D1
    description: Public save/load at the DMG window-restart cut preserves future observations against uninterrupted execution.
    requirement: PPU-07
    human_judgment: false
    verification:
      - kind: integration
        ref: build/tests/test_state_fork generated_fields dmg_window_restart dmg --budget 1000000 at 045d17c89e380bef0dced6da01008e8ee038febe; state_fetch_forks CTest at the same revision
        status: pass
  - id: D2
    description: The restart cut is required by the cut inventory, and omission controls reject a history-only witness or ineffective mutation.
    requirement: PPU-07
    human_judgment: false
    verification:
      - kind: integration
        ref: state_fork_inventory_controls, state_fetch_forks, and state_fetch_omission_controls CTests at 045d17c89e380bef0dced6da01008e8ee038febe
        status: pass
  - id: D3
    description: The D-298 2/2 disposition retains its exact base and Phase 27 evidence while refusing stale Phase 28 fork-source edits.
    requirement: PPU-07
    human_judgment: false
    verification:
      - kind: unit
        ref: state_pin_controls self-test and state_pin_planning at 045d17c89e380bef0dced6da01008e8ee038febe
        status: pass
      - kind: integration
        ref: state_identity, state_canonical, state_semantic_bounds, state_field_census, state_field_census_controls, state_portable_pins, and state_pin_controls CTests at 045d17c89e380bef0dced6da01008e8ee038febe
        status: pass
duration: 100min
completed: 2026-12-05
status: complete
---

# Phase 28 Plan 01: Window-Restart Continuation Summary

**DMG window-restart state now has an explicit public save/load continuation witness, causal omission checks, and an exact current-source compatibility pin.**

## Performance

- Duration: about 100 minutes from the first Plan 28-01 implementation commit through final focused checks.
- Started: 2026-12-05 19:51 local time.
- Completed: 2026-12-05.
- Tasks: 2.
- Source and test files modified: 6.

## Accomplishments

- Added the `dmg_window_restart` generated DMG cut. The CRC-valid public-load seed is labeled accurately, observes the restart event at half-dot 3062/output X 2, confirms prior BG fetch latches were retired while pending object work survived, and passes future public-state continuation.
- Required explicit background-fetch, FIFO-PUSH, window-restart, and object-fetch categories. The restart row cannot be replaced by the older window-history witness.
- Bound the `ppu_window_y_triggered` omission witness to the restart cut and retained the existing scalar, array, hostile-state, and whole-receiver-preservation controls.
- Preserved the exact D-298 base and 2/2 compatibility tokens. The immutable Phase 27 expectation/source/summary evidence remains intact; Phase 28's extended fork files are pinned to source revision `715ee068b64bc89efea5bf02e2f2919f51c0e870`.

## Focused Verification

- The direct `dmg_window_restart` runner passed at `045d17c89e380bef0dced6da01008e8ee038febe`; it observed the seeded restart boundary, emitted the required restart category, and completed the continuation comparison.
- `state_fork_inventory_controls`, `state_fetch_forks`, and `state_fetch_omission_controls` passed 3/3 at that revision.
- `state_object_tracer`, `state_object_bounds`, and `state_semantic_bounds` passed 3/3 at that revision.
- The exact-base pin selection passed 8/8 at that revision, including `state_pin_planning`, `state_portable_pins`, and `state_pin_controls`.
- The pin-control self-test passed 28 controls, including wrong-current-source and post-pin source-edit refusals.
- The full Phase 28 suite, ROM corpus, hardware checks, and final cost qualification were not run; those remain assigned to later Phase 28 work.

## Task Commits

1. **Task 1: Require and add the window-restart cut** — `004069e3`, `1cadcc50`, `41aae6ce`.
2. **Task 2: Enforce causal restart omissions and preserve compatibility** — `f01706a4`, `715ee068`, `045d17c8`.

**Plan metadata:** `41579168` records the bounded D-298 source-evidence correction.

## Files Created/Modified

- `tests/test_state_fork.c` — restart seed, boundary observations, and public continuation comparison.
- `tests/data/state-forks.json` — restart cut, origin, witness values, category, and omission mapping.
- `tests/scripts/verify-state-forks.py` — restart-specific inventory and omission checks.
- `tests/test_state_codec.c` — transactional hostile-state refusal coverage retained with the focused codec checks.
- `tests/scripts/verify-state-pins.py` and `tests/data/state-compatibility.json` — separate immutable Phase 28 fork-source binding while preserving Phase 27 history and the exact D-298 base.

## Decisions Made

- Keep the restart cut's CRC-valid public-load-seeded origin explicit; the positive continuation proves the public state seam without claiming that an instruction boundary naturally exposes that cut.
- Retain Phase 27's pinned records as historical evidence and pin the Phase 28 extension independently. No serialized meaning, version token, or battery format changed.
- Leave PPU-07 incomplete until the final Phase 28 qualification gate.

## Deviations from Plan

The final D-298 pin check required one narrow planning-metadata correction within Task 2. D-298 already directs a current-phase evidence extension that preserves historical checks. The plan now records the two evidence files and exact Phase 28 source pin; the exact base, behavior, operation budget, task deliverables, and phase scope did not change.

## Issues Encountered

- The first inventory run failed because the manifest/emitter omitted `ppu_window_restart`; adding the category made the inventory and fork controls pass.
- The first omission-control retry rejected the generic pre-restart witness because `ppu_window_y_triggered` still pointed to the older history cut. Rebinding it to `dmg_window_restart` made the causal omission controls pass.
- The first exact-base run rejected the legitimate Phase 28 extension because the D-298 checker required live fork files to equal Phase 27 bytes. The narrow current-source pin preserved the historical Phase 27 checks and exact base; the complete pin selection then passed 8/8.

## User Setup Required

None.

## Next Plan Readiness

Plan 28-01 is complete. Phase 28 remains in progress; the next plan is **28-02: Immutable pre-change CGB shared-boundary regression** in Wave 1. Its baseline capture and controls are ready to run. PPU-07 and the phase-wide verification remain open, and the integrated suite and cost qualification stay reserved for Plan 28-06.

---
*Phase: GB-28-continuation-performance-and-scope-qualification*
*Plan: 01*
*Completed: 2026-12-05*

## Self-Check: PASSED

Native OpenGSD summary verification passed; the six task commits are ancestors of `plan_head_after`, and the summary preserves the plan's pending PPU-07 status.
