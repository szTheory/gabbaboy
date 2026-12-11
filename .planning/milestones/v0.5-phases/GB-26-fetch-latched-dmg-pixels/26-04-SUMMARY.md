---
phase: GB-26-fetch-latched-dmg-pixels
plan: "04"
subsystem: ppu
tags: [dmg, window-fetch, pixel-pipeline, state-codec]
requires:
  - phase: GB-26-fetch-latched-dmg-pixels
    provides: fetch-stage state and accepted DMG startup contract from Plans 26-01 through 26-03
provides:
  - Window map and tile-plane bytes drive pixels from fetch-time retained data.
  - Window source transition retires pending BG fetch/output and begins a fresh window cursor.
  - Reachable window-source save/load continuation and invalid source/cursor relation controls.
  - Fixed window fetch records, compiled mutants, and registered owned controls.
affects: [Phase 26 follow-up plans, DMG window fetch]
actuals:
  tokens: 14492
  tasks: 2
  commits: 11
commits: 11
plan_head_before: 098e1fb6d04c3af08ebf8cdaec8980621cd0a76e
plan_head_after: 314eef1d86b5d0eea1caa0aad69361ec58c54a1b
tech-stack:
  added: []
  patterns:
    - Sample window source and map at map-address, then retain tile and plane data through push.
    - Use fixed pixel and stage observations with source-copy mutants for fetch ownership.
key-files:
  created: []
  modified:
    - src/core/gabbaboy.c
    - tests/test_ppu.c
    - tests/test_state_codec.c
    - tests/scripts/verify-ppu-fixtures.py
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
    - docs/state-format.md
    - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-PATTERNS.md
key-decisions:
  - Window transition retires invalid pending BG work and queued pixels, then resets the fetch cursor for the window source.
  - D-305 through D-307 align only software boundary expectations and observer capacity with the accepted startup contract; no production timing or pixel expectation changes were made for the boundary correction.
requirements-completed: []
coverage:
  - id: window-fetch-pixels
    description: Window map, tile, and plane bytes produce the fixed expected DMG pixels through the retained fetch path.
    human_judgment: false
    verification:
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_fetch_window|ppu_fetch_controls|ppu_fetch_mutant_controls|frame_composition_window|ppu_owned_pixel_controls|ppu_owned_boundary_controls)$'"
        status: pass
  - id: window-state-continuation
    description: Reachable window-source state survives save/load continuation and invalid source/cursor relations are rejected.
    human_judgment: false
    verification:
      - kind: unit
        ref: "build/tests/test_state_codec state_fetch_tracer"
        status: pass
  - id: independent-window-mutants
    description: Fixed observations reject late map/plane sampling, output-time BG substitution, and stale window cursor reuse.
    human_judgment: false
    verification:
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_fetch_window|ppu_fetch_controls|ppu_fetch_mutant_controls|frame_composition_window|ppu_owned_pixel_controls|ppu_owned_boundary_controls)$'"
        status: pass
  - id: owned-window-and-boundary-controls
    description: Owned pixel expectations remain unchanged and boundary controls pass with bounded non-saturating capture.
    human_judgment: false
    verification:
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_fetch_window|ppu_fetch_controls|ppu_fetch_mutant_controls|frame_composition_window|ppu_owned_pixel_controls|ppu_owned_boundary_controls)$'"
        status: pass
duration: 70min
completed: 2026-12-04
status: complete
---

# Phase 26 Plan 04: Fetch-Latched DMG Pixels Summary

**Window map, tile, and plane bytes now drive DMG pixels through retained source state, with serialization and fixed-pixel controls.**

## Performance

- **Duration:** about 70 min
- **Started:** 2026-12-04T18:34:08-05:00
- **Completed:** 2026-12-04T19:43:54-05:00
- **Tasks:** 2
- **Files modified:** 12 across the plan commits

## Accomplishments

- Fixed the WX<7 first-window-column clipping defect while preserving the original expected window pixels, including the shade at `(1,1)`.
- Routed window map selection, tile identity, and both plane bytes through the fetch-time retained data. After-read map and plane injections prove that the current fetch stays stable while later fetches see the changed backing memory.
- Added a reachable window-source save/load continuation case and checksum-correct invalid source/cursor relation checks without adding a state field.
- Added fixed first-row window observations and four window-specific compiled mutants for delayed map sampling, late plane reread, output-time BG substitution, and stale cursor reuse.
- Repaired event capture capacity and updated only the accepted software mode-0 boundary values. Pixel expectations and core timing remain unchanged; no ROMs were run and no CGB or hardware-equivalence claim is made.

## Task Commits

**Task 1: Emit window data from the source retained at fetch time**

- `f198be2c` — Add independent window source expectations.
- `ca417495` — Cover reachable window fetch state.
- `321ac4ca` — Retain clipped window fetch data.
- `98872eae` — Align fetch boundary expectations.

**Task 2: Reject output-time window substitution and stale-source reuse**

- `f60f0ec6` — Add fixed window fetch observations, mutants, and test registration.
- `0a3fa66d` — Rename the window observation pointer to resolve a compile error.
- `314eef1d` — Update the existing startup mutant anchor for the current BG branch.

**Accepted plan amendments:** D-305 through D-307 are recorded in the decisions ledger and plan. They update the derived software boundary observations and enlarge long-run observer buffers with explicit saturation checks. The measured plan commit count above includes those decision commits.

## Files Created/Modified

- `src/core/gabbaboy.c` — Clip the first window tile at WX<7 and validate reachable window-source state relations.
- `tests/test_ppu.c` — Add window source, map/plane mutation, fixed boundary, and observer saturation controls.
- `tests/test_state_codec.c` — Add reachable window state save/load and invalid relation controls.
- `tests/scripts/verify-ppu-fixtures.py` — Add fixed window/boundary records and compiled source mutants.
- `tests/CMakeLists.txt` and `tests/expected-tests.txt` — Register and inventory the window fetch control.
- `docs/state-format.md` and `26-PATTERNS.md` — Document source-state relations and implementation patterns.

## Decisions Made

- A window source transition retires the pending BG fetch and queued BG pixels; window output begins only after the window's own map and plane fetches.
- The boundary controls describe the accepted software startup contract. Mode 3 remains at +160 half-dots, mode 0 is +496, and next mode 2 remains +912; the repeated mode-0 STAT interrupt is +1408. The five window/object completion-dot expectations are updated as recorded in D-307. These are not hardware observations.
- PPU-03 remains pending at the phase level until the remaining Phase 26 plans and gates complete; this plan delivers the window-fetch slice.

## Deviations from Plan

### Accepted plan amendments

D-305 through D-307 narrowed the boundary correction to test expectations and bounded event-buffer capacity. The exact derived values and scope are recorded in `.planning/context/DECISIONS.md`; production timing, pixels, resources, dependencies, and phase limits did not change.

### Auto-fixed blocking issues

1. **Rule 3 — Test compile error:** The new observation helper used `window_map` for both tile-map bytes and an event pointer. Renamed the event pointer to `window_map_event`. Verified by the passing Task 2 build and CTest run. Commit: `0a3fa66d`.
2. **Rule 3 — Mutant setup anchor drift:** The existing second-discard mutant still targeted the pre-window `first_column` expression. Updated its unique anchor to mutate only the BG fine-scroll branch while preserving the window clipping branch. Verified by the passing 12-mutant control. Commit: `314eef1d`.

**Total deviations:** 2 auto-fixed blockers plus the accepted D-305 through D-307 test-contract amendments.

## Verification

- Task 1 exact command passed: configure/build, `ppu_fetch_window`, `frame_composition_window`, `state_fetch_tracer`, and owned pixel/boundary CTests.
- Task 2 exact command passed: configure/build and all six selected CTests, including fixed fetch controls, 12 compiled mutants, frame composition, and owned pixel/boundary controls.
- The fixed pixel controls retain their original expected shades. The final boundary captures were below their configured capacities.

## Issues Encountered

The original owned-window pixel assertion exposed the WX<7 clipping bug. The original boundary event assertion first exposed observer saturation, followed by stale mode-0 expectations under the accepted startup contract. D-305 through D-307 resolved those diagnostics without changing production timing. An initial Task 2 build found the helper naming collision; its corrected run then found the stale startup-mutant anchor. Both were fixed within the plan and the final required checks passed.

## User Setup Required

None.

## Next Phase Readiness

Plan 26-04 is complete. The window fetch path, serialized window-source state, and owned controls are ready for the remaining Phase 26 work. The phase-level PPU-03 requirement remains pending; Plan 26-05 was not started.

---
*Phase: GB-26-fetch-latched-dmg-pixels*
*Completed: 2026-12-04*
## Self-Check: PASSED

- Summary file exists at the required phase path.
- All 11 measured plan commits are ancestors of the recorded plan head.
- The recorded pre-summary head and commit count match the persisted plan ledger.
