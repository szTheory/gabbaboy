---
phase: GB-27-window-and-object-timing
plan: "07"
subsystem: state-format
tags: [C17, CMake, CTest, Python, PPU, save-state]
requires:
  - phase: GB-26-fetch-latched-dmg-pixels
    provides: fetched BG state and the existing D-298 combined 2/2 compatibility disposition
provides:
  - Final documented 222-descriptor Phase 26+27 native-state layout and lifecycle contract
  - Canonical complete-schema 2/2 pins bound to one exact-base D-298 disposition
  - Object/window reset, LCD lifecycle, inactive-model, and descriptor-census state controls
affects: [GB-27-plan-08, GB-28-continuation-qualification]
actuals:
  tokens: 10016
  tasks: 2
  commits: 4
plan_head_before: b2dedf5e0f0744497408dd00a0c52ff63364cda7
plan_head_after: 34531d2443042f51cf00d18ae2efbf60bfc472ec
tech-stack:
  added: []
  patterns:
    - Preserve prior compatibility evidence at its immutable historical source and bind later continuation evidence separately.
    - Verify empty object state through lifecycle transitions by canonical save/load/resave.
key-files:
  created: []
  modified:
    - docs/state-format.md
    - tests/scripts/verify-state-contract.py
    - tests/baseline/state-goldens-v1.json
    - tests/data/state-compatibility.json
    - tests/scripts/verify-state-pins.py
    - tests/test_state_codec.c
key-decisions:
  - Continue D-298's single exact-base 1/1-to-2/2 disposition with immutable Phase 27 continuation bindings; preserve all historical Phase 26 identities.
requirements-completed: []
coverage:
  - id: D1
    description: The final BG/window/object state schema documents its complete descriptor census, accepted domains, clipping, and lifecycle.
    human_judgment: false
    verification:
      - kind: unit
        ref: state_format_contract, state_field_census, and state_field_census_controls at final source revision 34531d2443042f51cf00d18ae2efbf60bfc472ec
        status: pass
  - id: D2
    description: The single D-298 disposition binds the current complete 2/2 pins and rejects stale, mixed, or duplicate evidence.
    human_judgment: false
    verification:
      - kind: integration
        ref: state_pin_planning, state_portable_pins, and state_pin_controls at final source revision 34531d2443042f51cf00d18ae2efbf60bfc472ec
        status: pass
  - id: D3
    description: Object/window state stays canonical and saveable through reset, LCD off/on, and inactive CGB models.
    human_judgment: false
    verification:
      - kind: integration
        ref: state_object_tracer, state_object_bounds, state_identity, state_canonical, state_semantic_bounds, and both reachable-saveability controls
        status: pass
  - id: D4
    description: Current public continuation forks, per-field omissions, and inventory controls agree with the final serialized fields.
    human_judgment: false
    verification:
      - kind: integration
        ref: state_fetch_forks, state_fetch_omission_controls, and state_fork_inventory_controls at final source revision 34531d2443042f51cf00d18ae2efbf60bfc472ec
        status: pass
duration: 38min
completed: 2026-12-05
status: complete
---

# Phase 27 Plan 07: Final Combined State Schema and Compatibility Pins Summary

**The complete 222-descriptor Phase 26+27 state schema now has final 2/2 pins and current continuation evidence attached to the existing D-298 disposition.**

## Performance

- **Duration:** 38 minutes.
- **Started:** 2026-12-05T16:07:29Z.
- **Completed:** 2026-12-05T16:45:29Z.
- **Tasks:** 2.
- **Files modified:** 6.

## Accomplishments

- Updated the native state contract and executable census to all 222 descriptors. The added rows describe the fixed 160-pixel pending arrays, signed OAM clipping, object row/tile/address relations, zero future-stage bytes, processed-slot state, window history, reset/LCD lifecycle, and inactive-model rules. The maximum descriptor body is 320690 bytes and the maximum state including its header is 320754 bytes.
- Regenerated canonical pins from the compiled emitter. The three final state sizes are 189682, 197874, and 197874 bytes; the canonical golden JSON digest is `75a3deb228df54e7b7ba136a035f5c9a1a3fb327b30b915dc6e9de94546eb39e`.
- Continued the single D-298 disposition at exact base `cd722b8e9b8fccdef1e4e196f0ceef12b020abbd`. Its 1/1-to-2/2 tokens and original Phase 26 pin/source/evidence remain intact. The final 2/2 golden digest changed to the value above, and the same row now binds the immutable Phase 27 expectations and completed Plan 27-06 fork source/summary. The published 1/1 schema and mixed pairs remain refused before state-body application; no intermediate schema was published.
- Updated the state tests to require 222 fields and round-trip empty object state after LCD-off, LCD-on, and reset. LCD-on at WY=0 correctly sets the window-history latch while leaving object fetch state and processed slots empty. CGB compatibility and native states keep the DMG-only object/window data inactive and round-trip unchanged.

## Focused Verification

At final source revision `34531d2443042f51cf00d18ae2efbf60bfc472ec`, Task 1's exact focused selection passed **8/8**:

```sh
cmake --preset phase1 -DGBB_STATE_PIN_BASE_REV=cd722b8e9b8fccdef1e4e196f0ceef12b020abbd && cmake --build --preset phase1 --target test_state_codec && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_identity|state_canonical|state_semantic_bounds|state_field_census|state_field_census_controls|state_pin_planning|state_portable_pins|state_pin_controls)$'
```

Task 2's final focused selection passed **13/13**, covering object continuation/lifecycle, census and pin checks, DMG/CGB reachable saveability, fork continuations, omissions, and inventory controls:

```sh
cmake --preset phase1 -DGBB_STATE_PIN_BASE_REV=cd722b8e9b8fccdef1e4e196f0ceef12b020abbd && cmake --build --preset phase1 --target test_state_codec test_state_fork test_state_fork_mutant && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_object_(tracer|bounds)|state_identity|state_canonical|state_semantic_bounds|state_format_contract|state_field_census|state_field_census_controls|state_reachable_saveable_dmg|state_reachable_saveable_cgb|state_fetch_forks|state_fetch_omission_controls|state_fork_inventory_controls)$'
```

`state_pin_controls` passed 28 synthetic positive/negative controls. The independent field-census controls rejected omitted, reordered, wrong-width, and wrong-offset rows. PPU-04, PPU-05, and PPU-06 remain incomplete (native readiness 0/3); the evidence is bounded to the supported software model. No hardware/gameplay/ROM check, manual UAT, integrated Phase 28 suite, or milestone qualification was run.

## TDD Evidence

- **RED:** `state_identity` ran and failed at `test_state_field_census(source)` because the helper still required 207 descriptors while the committed implementation exposed 222. The JUnit-backed evidence returned `RED_EVIDENCE_OK` with `target_test_failed` and an assertion failure; the target executed and the failure was the intended stale-census assertion, not setup or discovery. The temporary machine-readable record was removed after preserving this result here.
- **GREEN:** The helper and census emitter now share `TEST_STATE_DESCRIPTOR_COUNT == 222`; the focused identity and field-census tests pass. The lifecycle assertions also round-trip the empty object pipeline through LCD off/on and reset, including the expected WY history on enable.
- **REFACTOR:** No production-core change was required; the already implemented pipeline was exercised by the expanded tests.

## Task Commits

1. **Task 1: Finalize schema and exact-base disposition** — `af404969` (`fix`).
2. **Task 1 checker correction** — `27eeddd7` (`fix`).
3. **Task 2: Census and lifecycle controls** — `bde85602` (`test`).
4. **Task 2 LCD-on expectation correction** — `34531d24` (`test`).

The four commits above are measured from `plan_head_before`; the plan summary/state metadata commit follows separately.

## Decisions Made

D-298 remains the sole exact-base compatibility disposition. The original Phase 26 binding is preserved at source `459c953c05a64096735bc727d8fb3609cd18fa80` and evidence revision `2824491d470426bffee3ed2c78cdc6c9425d6711`; current Phase 27 evidence binds expectations revision `d023fcef6639a18843433260d7cee4cccdb845d1`, fork source `f67f3acd5ca9f3f5a89ef65e63c3269aaafb3425`, and Plan 27-06 summary revision `b2dedf5e0f0744497408dd00a0c52ff63364cda7`. Published 1/1 pins and PPU requirement status are unchanged.

## Deviations from Plan

None. Existing CMake/CTest registrations already include the affected state controls with bounded timeouts, so no registration or inventory edits were needed.

## Issues Encountered

- The first current-evidence checker draft required all 15 field names to be repeated in the Plan 27-06 summary. The immutable expectations and fork manifest already carry those names; the checker now validates the summary's exact source and complete omission result while validating each field against those two artifacts. Synthetic stale-source, changed-manifest, and rewritten-summary controls pass.
- The first LCD-on assertion expected the window-history latch to stay clear. The supported model samples WY immediately when the LCD is enabled at LY=0; the test now expects that latch to be set and separately verifies that the object pipeline stays empty and saveable.

## User Setup Required

None.

## Next Plan Readiness

Plan 27-07 is complete; Phase 27 remains open. Plan 27-08 is the next sequential plan. Phase 28 — Continuation, Performance, and Scope Qualification — remains the next phase after Phase 27 and retains integrated qualification at the final head. No user action is needed; the orchestrator continues with Wave 8. PPU-04, PPU-05, and PPU-06 remain incomplete.

---
*Phase: GB-27-window-and-object-timing*
*Plan: 07*
*Completed: 2026-12-05*

## Self-Check: PASSED

The summary exists, all four measured plan commits are ancestors of the final task source revision, and native summary validation passed.
