---
phase: GB-27-window-and-object-timing
plan: "04"
subsystem: ppu
tags: [dmg, ppu, window-restart, object-coexistence, state-codec]
requires:
  - phase: GB-27 Plan 27-03
    provides: Progress-dependent BG/OBJ ownership, object state relations, and the authored +56/+58 object schedule
provides:
  - Ordinary DMG window restart that clears BG fetch work while preserving output X and object ownership
  - Serialized DMG window trigger history with public continuation and invalid-state refusal
  - Independent before/at/after window-object expectations and causal restart controls
  - Corrected live OBP cutoff evidence aligned to the committed Plan 27-03 object schedule
affects: [GB-27-05, GB-27-06, GB-27-07, GB-27-08, GB-28]
actuals:
  tokens: 18389
  tasks: 2
  commits: 6
commits: 6
plan_head_before: c6e775920048f78abb1ceb13aae1a3af72abc163
plan_head_after: 19bb19549c2a3093b989bf0589e5c6033072724e
tech-stack:
  added: []
  patterns: [DMG frame-history latch, BG-only restart with retained OBJ state, immutable source-copy mutants]
key-files:
  created: []
  modified:
    - .planning/WINDOWS.md
    - .planning/phases/GB-27-window-and-object-timing/27-EXPECTATIONS.md
    - .planning/phases/GB-27-window-and-object-timing/deferred-items.md
    - src/core/gabbaboy.c
    - src/core/gabbaboy_test.h
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
    - tests/scripts/verify-ppu-fixtures.py
    - tests/test_ppu.c
    - tests/test_state_codec.c
key-decisions:
  - "The DMG window trigger is retained frame history and is not reconstructed from later WY values."
  - "Live OBP cutoff expectations follow the committed software schedule: merge +56, first object output +58, write at X=11 +64, and first new-map pixel X=12 +66."
patterns-established:
  - "An ordinary window restart clears BG FIFO and fetch source state while retaining output position and selected or pending object work."
  - "Source-copy mutants must build, launch, and fail at a named independent window or palette assertion."
requirements-completed: []
coverage:
  - id: D1
    description: Ordinary window restart preserves visible output position and object pixels before, at, and after entry.
    human_judgment: false
    verification:
      - kind: unit
        ref: "build/tests/test_ppu ppu_window_restart && build/tests/test_ppu ppu_window_object"
        status: pass
      - kind: unit
        ref: "cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_window_restart && build/tests/test_ppu ppu_window_object && build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds"
        status: pass
  - id: D2
    description: Window trigger and row history survive save/load after WY changes, while CRC-valid invalid states are rejected before mutation.
    human_judgment: false
    verification:
      - kind: unit
        ref: "build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds"
        status: pass
  - id: D3
    description: Named source-copy mutations for stale BG work, output X, object ownership, fetch cursor, and reconstructed WY history are rejected.
    human_judgment: false
    verification:
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_window_(restart|restart_controls|object|object_controls))$' at source 19bb19549c2a3093b989bf0589e5c6033072724e"
        status: pass
  - id: D4
    description: Live OBP palette cutoff matches the authored object timeline and rejects fetch-snapshot, retroactive, early, and late cutoff mutations.
    human_judgment: false
    verification:
      - kind: unit
        ref: "build/tests/test_ppu ppu_object_palette && build/tests/test_ppu ppu_object_palette_controls"
        status: pass
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_owned_pixel_controls|ppu_owned_boundary_controls)$' at source 19bb19549c2a3093b989bf0589e5c6033072724e"
        status: pass
duration: 70min
completed: 2026-12-05
status: complete
---

# Phase 27 Plan 04: Ordinary Window Restart and Retained History Summary

**Ordinary DMG window entry now restarts only BG fetch work, preserves object/output state and saves WY history, with causal restart and palette cutoff controls.**

## Performance

- **Duration:** About 70 minutes
- **Started:** Approximately 2026-12-05T12:06:00Z
- **Completed:** 2026-12-05T13:16:26Z
- **Tasks:** 2
- **Files modified:** 10

## Accomplishments

- Added an instance-owned DMG frame trigger, descriptor 221, state bounds/relations, lifecycle handling, and public save/load continuation after WY changes. Format/behavior stays at 2/2; CGB leaves the field inactive.
- Proved ordinary WX=7, interior, and last-visible window restarts, including object coincidence before, at, and after entry. Restart retires BG queue/latches/cursor while preserving output X and selected/pending object work.
- Added five named restart/history source-copy mutants and one object-coexistence mutant. Each compiles and launches before failing at its intended assertion.
- Reconciled the OBP palette fixture with Plan 27-03's committed schedule. A 23-NOP guest write lands at mode-3+64, where X=11 still uses `$E4`; X=12 at +66 first uses `$CC`.

## Task Commits

1. **Task 1: Restart/history expectations (RED)** — `f11ab6c0` (`test`)
2. **Task 1: Retain window Y trigger history** — `233030ef` (`feat`)
3. **Task 1: Observe ordinary restart boundary** — `63960981` (`test`)
4. **Task 1: Cover before/at/after object ordering** — `5dfbc2b2` (`test`)
5. **Task 2: Add window restart causal controls** — `aa99ece0` (`test`)
6. **Bounded gap round: Align palette cutoff to object timeline** — `19bb1954` (`test`)

## Focused Verification

Task 1 passed:

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_window_restart && build/tests/test_ppu ppu_window_object && build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds
```

The restart rows emitted all 160 pixels and the expected mode-0 boundaries. The WX=10 object cases retained object color 2 over X=2..9, X=3..10, and X=4..11 for before, exact-at, and after entry respectively; window fetch continued at map column 1. This is software-model evidence only.

The direct `build/tests/test_ppu ppu_object_palette` and `build/tests/test_ppu ppu_object_palette_controls` commands passed. The four causal mutation diagnostics were:

```text
palette_at_fetch_capture pixel (12,0): got 2 expected 0
palette_stale_retroactive pixel (8,0): got 3 expected 1
palette_early_cutoff pixel (11,0): got 3 expected 1
palette_late_cutoff pixel (14,0): got 1 expected 3
```

These `got` values are intentionally mutated observations rejected by the named assertions. The correct OBP0/OBP1 samples at X=8..15 are raw/shade pairs `(1,1) (2,2) (3,3) (1,1) (2,0) (2,0) (1,3) (0,1)`.

Task 2 passed after CMake bound the immutable source-copy controls to commit `19bb19549c2a3093b989bf0589e5c6033072724e`:

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_fetch_window && build/tests/test_ppu frame_composition_window && build/tests/test_state_codec state_fetch_tracer && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_owned_pixel_controls|ppu_owned_boundary_controls)$' && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_window_(restart|restart_controls|object|object_controls))$'
```

The owned-pixel and owned-boundary controls passed 2/2. The four Plan 27-04 window positives and controls passed 4/4. The state and window regression commands in the sequence passed. No Phase 28 integrated suite, historical ROM corpus, gameplay/manual check, or hardware observation ran.

The focused `summary_coverage_live` planning CTest passed for the current milestone summaries.

## Deviations from Plan

### Test lifecycle assertion correction

The generic fetch-pipeline emptiness helper incorrectly required the new window trigger to clear at each ordinary line transition. The trigger must persist through the frame. The helper now checks it at LCD-off/reset boundaries and separately confirms in-frame persistence. Verified by `state_fetch_tracer` and the Plan 27-04 focused state tests; committed in `aa99ece0`.

### Bounded gap round

The required owned-pixel control exposed that the 21-NOP palette fixture, authored under Plan 27-02's earlier schedule, wrote at mode-3+48. Plan 27-03's committed one-object X=8 schedule places merge at +56 and first object output at +58, so that write was before merge and could not test a post-merge live-palette cutoff. The fixture now uses 23 NOPs and asserts the +64 X=11 bus/output tie plus X=12 at +66. Only test expectations/evidence changed; renderer behavior did not. The palette positives, four named causal mutations, complete Plan 27-04 Task 2 selector, and owned-pixel selector all pass. The native phase Windows ledger entry 23 is fixed; earlier entries 21 and 22 are unchanged.

## Decisions Made

- Keep the window Y trigger as retained DMG frame history rather than deriving it from later register values.
- Keep palette application live at pixel output and bind the cutoff fixture to the committed software event schedule.
- Preserve the combined local state schema at format/behavior 2/2; no intermediate schema was published.

## Issues Encountered

The first Task 2 attempt failed `ppu_owned_pixel_controls` because the 21-NOP OBP write preceded the object merge after Plan 27-03 changed the authored schedule. The exact record and resolution are in [deferred-items.md](./deferred-items.md). After the bounded fixture correction, the required selector passed.

## User Setup Required

None.

## Next Phase Readiness

Phase GB-27 Plan 27-04 (Wave 4 of 8) is complete. The next plan is **GB-27 Plan 27-05: One shifted HBlank boundary for STAT, LY and CPU access** (Wave 5); its `depends_on` names Plan 27-04. Continue with `$gsd-execute-phase 27 --wave 5` only after this plan's bookkeeping is committed. PPU-04, PPU-05, and PPU-06 remain incomplete; the previously checked ready-ID result was 0/3. Phase 28 remains the next phase after the remaining Phase 27 plans and its gates.

---
*Phase: GB-27-window-and-object-timing*
*Completed: 2026-12-05*

## Self-Check: PASSED

The SUMMARY exists, all six measured plan commits are ancestors of the recorded plan head, and `git diff --check` passed.
