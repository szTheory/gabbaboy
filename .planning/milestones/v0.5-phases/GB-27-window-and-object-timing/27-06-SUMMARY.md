---
phase: GB-27-window-and-object-timing
plan: "06"
subsystem: testing
tags: [C17, CMake, CTest, Python, public-state, continuation]
requires:
  - phase: GB-26-fetch-latched-dmg-pixels
    provides: DMG fetch pipeline and public save/load state contract
provides:
  - Object and window public continuation cuts with explicit origins and observations
  - Per-field omission evidence and malformed-state transactional refusal controls
affects: [GB-27-plan-07, GB-27-plan-08, GB-28-continuation-qualification]
actuals:
  tokens: 22717
  tasks: 2
  commits: 9
plan_head_before: f96813cdd8e0cb10d90dafa08b57fd94cae51ea0
plan_head_after: f67f3acd5ca9f3f5a89ef65e63c3269aaafb3425
tech-stack:
  added: []
  patterns:
    - Public save/load cuts use named predicates, origin labels, and future-observation digests.
    - Omission checks prove effective scalar and per-element mutations, with canonical rejection limited to documented invalid relations.
key-files:
  created: []
  modified:
    - tests/data/state-forks.json
    - tests/scripts/verify-state-forks.py
    - tests/test_state_codec.c
    - tests/test_state_fork.c
key-decisions:
  - Preserve historical continuation fixtures and append distinct current witnesses for changed object/window facts.
  - Keep continuation and mutation evidence within the ordinary software model; Phase 28 retains integrated qualification.
  - Leave PPU-04, PPU-05, and PPU-06 incomplete because GSD returned no ready requirement IDs.
requirements-completed: []
coverage:
  - id: D1
    description: Public object/window cuts restore and partition to matching future observations, including interleaved instances.
    human_judgment: false
    verification:
      - kind: unit
        ref: tests/test_state_fork.c state_fetch_forks and state_slice_invariance at e6b8c0bb; state_fetch_forks at f67f3acd
        status: pass
  - id: D2
    description: Every required object/window state field has an effective omission witness and inventory controls reject incomplete or false evidence.
    human_judgment: false
    verification:
      - kind: integration
        ref: tests/test_state_fork.c and tests/scripts/verify-state-forks.py focused CTest selection at f67f3acd
        status: pass
  - id: D3
    description: CRC-valid malformed object states refuse without mutating the receiver or changing subsequent public observations.
    human_judgment: false
    verification:
      - kind: unit
        ref: tests/test_state_codec.c state_object_tracer, state_object_bounds, and state_semantic_bounds at f67f3acd
        status: pass
duration: 78min
completed: 2026-12-05
status: complete
---

# Phase 27 Plan 06: Public Continuation Forks and Causal Omissions Summary

Public save/load forks now cover the Phase 27 object and window continuation facts, and per-field controls detect omissions or reject malformed states before receiver mutation.

## Performance

- Duration: approximately 78 minutes.
- Started: approximately 2026-12-05 14:40 UTC.
- Completed: 2026-12-05.
- Tasks: 2.
- Source/test files modified: 4.
- Measured task commits: 9, from f96813cdd8e0cb10d90dafa08b57fd94cae51ea0 through f67f3acd5ca9f3f5a89ef65e63c3269aaafb3425.

## Accomplishments

- Added object and window public save/load cuts, exact predicates, cut-origin labels, required boundary values, and future observation digests. Partitioned runs and interleaved instances retain the declared future pixels, events, and canonical state.
- Preserved historical fixture identities and added current witnesses where the old wrapped-ring and seeded-push rows did not represent today's field mapping. Seeded cuts are explicitly public-load evidence and do not claim guest reachability or hardware behavior.
- Added omission coverage for all 15 object/window continuation fields. The controls require effective scalar or per-element array mutations and distinguish causal evidence from skipped mutants, unrelated failures, stale mappings, and false inventory claims.
- Added CRC-valid endpoint, one-outside, incompatible-relation, and inactive-model state checks. Invalid loads compare the full receiver state and subsequent public output against an unchanged peer.

## Focused Verification

- At source revision e6b8c0bbc2f095c28ba9f4f99f39d48f3fa7e673, the Task 1 configure/build and CTest selection for state_fetch_forks, state_slice_invariance, and state_fork_inventory_controls passed 3/3.
- At source revision f67f3acd5ca9f3f5a89ef65e63c3269aaafb3425, configured the phase1 preset with GBB_STATE_SOURCE_REV pinned to that revision and built test_state_fork, test_state_fork_mutant, and test_state_codec.
- At the same final source revision, CTest selection state_fetch_forks, state_fetch_omission_controls, and state_fork_inventory_controls passed 3/3.
- At the same final source revision, CTest selection state_object_tracer, state_object_bounds, and state_semantic_bounds passed 3/3.
- The Task 1 RED control failed at the intended missing dmg_window_history inventory assertion. The Task 2 JUnit RED report was accepted by the GSD evidence checker: state_fetch_omission_controls failed on exactly the 15 missing omission entries while its prerequisite state_fetch_forks passed. Both intended failures were followed by passing final focused checks.
- The integrated Phase 28 suite, historical ROM corpus, gameplay checks, and hardware observations were not run. This is ordinary software-model evidence only.

## Task Commits

1. Task 1, require object and window fork cuts: c9fd3083.
2. Task 1, add object and window continuation cuts: b7fe4e6a.
3. Task 1, retain historical ring cut and add current witness: 35b45fbf.
4. Task 1, add current seeded window push witness: e6b8c0bb.
5. Task 2, enforce object and window omission inventory: 77c754c3.
6. Task 2, verify object omission and malformed-state refusal: 7b85b50f.
7. Task 2, bind legacy cursor omission to current witness: c1968a9a.
8. Task 2, record causal object omission refusals: 7e9d9a49.
9. Task 2, accept per-element omission evidence: f67f3acd.

## Files Modified

- tests/test_state_fork.c — guest/public-load cut construction, restore comparisons, partition and interleaving checks, and omission mutants.
- tests/data/state-forks.json — cut origins, exact field mappings, boundary predicates, and observation identities.
- tests/scripts/verify-state-forks.py — required field inventory and causal witness controls.
- tests/test_state_codec.c — malformed CRC-valid state and unchanged-receiver checks.

## Decisions Made

- Historical continuation rows remain intact; new current witnesses carry changed field semantics and mappings.
- Canonical load refusal counts as omission evidence only where the saved state violates a documented relation. Other fields must produce deterministic continuation evidence, including element-wise array mutations.
- The evidence establishes a bounded software-model contract. It does not establish hardware equivalence or final integrated qualification.
- GSD requirement readiness returned 0/3 for PPU-04, PPU-05, and PPU-06. No requirement was marked complete, and REQUIREMENTS.md was not manually edited.

## Deviations from Plan

### Auto-fixed Issues

1. Rule 1, checker mapping bug: the active object cursor omission case still pointed at the historical wrapped-ring row. Updated it to use a distinct current witness while preserving the historical fixture. Verified with the focused inventory and omission controls; committed in c1968a9a.
2. Rule 1, array omission evidence bug: the checker recognized only scalar mutation markers and rejected valid per-element evidence for pending arrays. It now verifies the complete array mutation count and retained poison values, with a negative control for an unrelated marker. Verified with the final focused omission selection; committed in f67f3acd.

No production core, public API, schema version, registration, dependency, or phase-boundary changes were needed.

## Issues Encountered

The first codec test attempt exposed a test assertion ordering error; it was corrected before the task commit. Final codec and semantic-bound checks passed.

## User Setup Required

None.

## Next Plan Readiness

Plan 27-06 is complete. The next ready plan is Phase 27 Plan 27-07, Wave 7, “Final combined 2/2 schema pins and exact-base compatibility.” Continue only when the orchestrator dispatches that plan. PPU-04, PPU-05, and PPU-06 remain incomplete until their later declared phase work; Phase 28 keeps the integrated cross-platform suite and final qualification. No owner gameplay or hardware check is needed.

---
*Phase: GB-27-window-and-object-timing*
*Plan: 06*
*Completed: 2026-12-05*

## Self-Check: PASSED

The summary exists, the nine measured task commits are ancestors of the current source revision, and the recorded plan commit count matches the persisted ledger.
