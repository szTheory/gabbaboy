---
phase: GB-26-fetch-latched-dmg-pixels
plan: "06"
subsystem: testing
tags:
  - dmg
  - ppu
  - save-state
  - state-forks
requires:
  - phase: GB-26-fetch-latched-dmg-pixels
    provides:
      - DMG fetch-stage latches, FIFO behavior, and stage-aware state validation from Plans 26-01 through 26-05
provides:
  - Guest-run and CRC-valid public-load continuation cuts across the DMG fetch pipeline and FIFO.
  - Target-only omission controls with a clean public save/load continuation for each of the nine new serialized latches.
  - Immutable reports binding all focused cuts and omissions to source revision 459c953c05a64096735bc727d8fb3609cd18fa80.
affects:
  - Phase 26 Plan 26-07 exact-base pin evidence
  - DMG PPU state codec verification
actuals:
  tokens: 16061
  tasks: 2
  commits: 5
commits: 5
plan_head_before: cd5c0c72e95421adfd9e808a9fd461257354d23a
plan_head_after: 459c953c05a64096735bc727d8fb3609cd18fa80
tech-stack:
  added: []
  patterns:
    - Keep a distinct legal receiver value for address and cursor omissions so the public canonical comparison observes the omitted assignment.
    - Treat only the exact source/window relation rejection as a semantic save-rejection outcome; all other focused mutants reach continuation.
key-files:
  created:
    - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-06-SUMMARY.md
  modified:
    - tests/test_state_fork.c
    - tests/data/state-forks.json
    - tests/scripts/verify-state-forks.py
    - tests/scripts/test-state-fork-mutant-controls.py
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
key-decisions:
  - Keep guest-reached cuts distinct from explicitly seeded CRC-valid load cuts, with each origin named in the manifest.
  - Keep Phase 26 focused continuation software evidence separate from Phase 28 final qualification; PPU-03 remains pending.
  - Preserve strict source/window validation; the ppu_fetch_source omission is the one exact new latch relation that rejects at canonical save.
patterns-established:
  - Each new state descriptor has a non-default field witness, a matching clean public continuation, and a named committed-source omission discrepancy.
  - Omission controls reject unarmed runs, setup failures, timeouts, unknown or duplicate fields, and source-revision mismatch as evidence.
requirements-completed: []
coverage:
  - id: focused-dmg-fetch-cuts
    description: "Nine new state descriptors are covered within the 207-field native state inventory: ppu_fetch_map_address, ppu_fetch_map_row, ppu_fetch_tile, ppu_fetch_low_address, ppu_fetch_low_data, ppu_fetch_high_address, ppu_fetch_high_data, ppu_fetch_source, and ppu_fetch_source_cursor. The cuts are startup, map address, low address, low data, high address, latched window, wrapped ring, pending push, and drain."
    human_judgment: false
    verification:
      - kind: unit
        ref: "build/tests/test_state_api size_bound: fields=207, body_max=320196, total_max=320260"
        status: pass
      - kind: integration
        ref: "cmake --preset phase1 && cmake --build --preset phase1 --target test_state_fork && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_fetch_forks|state_slice_invariance|state_fork_inventory_controls)$'"
        status: pass
  - id: focused-fetch-latch-omissions
    description: "At immutable source revision 459c953c05a64096735bc727d8fb3609cd18fa80, each of the nine named fields has a clean native save/load continuation and a target-only omission that produces its declared canonical discrepancy. The exact ppu_fetch_source/window_started relation is rejected by canonical save."
    human_judgment: false
    verification:
      - kind: integration
        ref: "cmake --preset phase1 && cmake --build --preset phase1 --target test_state_fork test_state_fork_mutant && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_fetch_forks|state_fetch_omission_controls|state_fork_inventory_controls)$'"
        status: pass
      - kind: integration
        ref: "state_fetch_omission_controls report: nine positive baselines, nine named omissions, and missing/duplicate/unknown-field/false-kill/wrong-revision controls; all bound to revision 459c953c05a64096735bc727d8fb3609cd18fa80"
        status: pass
duration: 85min
completed: 2026-12-04
status: complete
---

# Phase 26 Plan 06: Fetch-Latched DMG State Forks Summary

**Nine DMG fetch latches now have focused public save/load continuation cuts and committed-source omission controls.**

## Performance

- **Duration:** 85 min
- **Started:** 2026-12-04T21:07:26-05:00
- **Completed:** 2026-12-04T22:31:56-05:00
- **Tasks:** 2
- **Files modified:** 6 plan files

## Accomplishments

- Exercised startup, map-address, low-address, low-data, high-address, latched-window, wrapped-ring, pending-push, and drain cuts. The cuts distinguish guest-run saves from explicitly seeded CRC-valid public-load saves.
- Added exact non-default witnesses and omission entries for `ppu_fetch_map_address`, `ppu_fetch_map_row`, `ppu_fetch_tile`, `ppu_fetch_low_address`, `ppu_fetch_low_data`, `ppu_fetch_high_address`, `ppu_fetch_high_data`, `ppu_fetch_source`, and `ppu_fetch_source_cursor`.
- Ran a clean public save/load continuation for every omission case. Eight distinct omissions retain legal alternate values and fail the immediate canonical comparison before continuing; the source omission is refused by the exact source/window state invariant.
- Added focused controls that refuse missing, duplicate, unknown-field, unarmed, false-kill, and wrong-revision evidence. Both immutable reports name the committed implementation revision.

## Task Commits

1. **Task 1 RED:** `605af2f1` — add failing DMG fetch-cut inventory gate.
2. **Task 1 GREEN:** `b369c3ec` — cover every DMG fetch state in public forks.
3. **Task 1 fix:** `15de5b78` — keep zero startup values as predicates only.
4. **Task 2 RED:** `51ff5ebb` — require focused omissions for fetch latches.
5. **Task 2 GREEN:** `459c953c` — prove focused fetch-latch omissions.

## Files Created/Modified

- `tests/test_state_fork.c` — exact cut predicates, positive public continuations, and target-only omission poisoning.
- `tests/data/state-forks.json` — nine fetch-field omission contracts while preserving historical fixture identities.
- `tests/scripts/verify-state-forks.py` — immutable report binding, focused baseline/mutant execution, and negative evidence controls.
- `tests/scripts/test-state-fork-mutant-controls.py` — missing, duplicate, unknown-field, false-kill, and wrong-revision checks.
- `tests/CMakeLists.txt` and `tests/expected-tests.txt` — focused test registration and inventory.

## Decisions Made

- Keep the fetch source tied to `ppu_window_started`; a source-only omission breaks that exact accepted-state relation and is reported as a named canonical-save rejection.
- Use a distinct legal alternate value for address and cursor mutants when the state relation permits it. This tests the omitted assignment without turning an invalid receiver value into a misleading semantic kill.
- Keep this evidence limited to current-phase software continuation. It does not qualify external ROMs, physical hardware timing, or the full Phase 28 state-pinning gate.
- PPU-03 remains pending until Plan 26-07 and the Phase 26 gates complete.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Preserve zero-valued startup state as an exact predicate**
- **Found during:** Task 1
- **Issue:** The first witness check treated a zero-valued startup latch as though it needed a non-default witness, although zero is the intended stage-0 value.
- **Fix:** Kept stage-0 zero in the exact boundary predicate and required non-default witnesses only where the fetch cut has sampled a latch.
- **Files modified:** `tests/test_state_fork.c`, `tests/data/state-forks.json`, `tests/scripts/verify-state-forks.py`
- **Verification:** Task 1 focused fetch-fork command passed; Task 2's committed-source controls also passed.
- **Committed in:** `15de5b78`

**Total deviations:** 1 auto-fixed bug.
**Impact on plan:** This preserved the reachable startup contract without weakening any sampled-field witness or omission check.

## Issues Encountered

- The first Task 2 mutant build referenced a nonexistent descriptor `count` member. It was corrected to use the existing per-instance descriptor-count helper before the implementation commit; the committed build and focused tests passed.
- The first attempt to inspect the descriptor limit used an older existing binary. Rebuilding `test_state_api` against the committed revision reported the current total of 207 descriptors.

## Verification

- Task 1 exact configure/build/CTest command passed all three selected checks: focused cuts, run-slice invariance, and inventory controls.
- Task 2 exact configure/build/CTest command passed all three selected checks: focused cuts, nine omission controls, and inventory controls.
- The Task 2 report records nine passing clean baselines and nine named omission discrepancies at immutable revision `459c953c05a64096735bc727d8fb3609cd18fa80`.
- `state_size_bound` passed with 207 descriptors and a 320260-byte total bound.
- No external PPU ROMs were run. No hardware behavior is claimed. Historical fixture rows and admitted PPU dispositions were preserved.

## User Setup Required

None.

## Next Phase Readiness

Plan 26-06 is complete. Plan 26-07 is next and will consume this summary as focused pin evidence. PPU-03 remains pending; no Phase 27 work or Phase 28 final qualification has started.

---
*Phase: GB-26-fetch-latched-dmg-pixels*
*Completed: 2026-12-04*

## Self-Check: PASSED

- The summary file exists and records all five task commits measured from `plan_head_before` `cd5c0c72e95421adfd9e808a9fd461257354d23a` through `plan_head_after` `459c953c05a64096735bc727d8fb3609cd18fa80`.
- Each task commit is an ancestor of the current plan head.
- The focused fetch and omission reports both bind to the same committed source revision.
- PPU-03 remains pending; no external ROM or hardware evidence is claimed.
