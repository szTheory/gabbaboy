---
phase: GB-26-fetch-latched-dmg-pixels
plan: "05"
subsystem: ppu
tags: [dmg, pixel-fifo, state-validation, lifecycle, isolation]
requires:
  - phase: GB-26-fetch-latched-dmg-pixels
    provides: Fetch stages, retained window source bytes, and accepted DMG startup contract from Plans 26-01 through 26-04
provides:
  - Bounded wrapped FIFO backpressure and later in-order enqueue controls.
  - Interleaved two-machine output/state isolation and deterministic latch-sharing negative control.
  - Reset, LCD, and line-start lifecycle checks plus stage-aware state validation.
  - Sixteen compiled fetch/startup/FIFO/window negative controls and registered CTests.
affects: [Phase 26 follow-up plans, DMG PPU state codec]
actuals:
  tokens: 10730
  tasks: 2
  commits: 6
commits: 6
plan_head_before: 766615642a3afa67e6454e47d3f05b4610c00398
plan_head_after: 5ad20b2934ec2ec4d2979fc7e409f64376f74bac
tech-stack:
  added: []
  patterns:
    - Assert ring backpressure without advancing the retained fetch group or source cursor.
    - Use a seeded internal interleave cut to prove per-instance latch ownership independently of guest instruction boundaries.
    - Reject state bytes belonging to fetch stages that have not yet sampled them.
key-files:
  created:
    - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-05-EXECUTION-LEDGER.md
  modified:
    - src/core/gabbaboy.c
    - tests/test_ppu.c
    - tests/test_state_codec.c
    - docs/state-format.md
    - tests/scripts/verify-ppu-fixtures.py
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
key-decisions:
  - Future-stage fetch latch bytes must be zero; stage 4 is after low-plane capture and before high-address sampling.
  - LCD off/on clears stale mode-3 stall and window-start flags along with the rest of the fetch pipeline.
  - Full-ring backpressure and the precise interleaved latch cut are seeded software stress cases, not guest-reachable or hardware observations.
requirements-completed: []
coverage:
  - id: bounded-fifo-progress
    description: A wrapped full FIFO refuses a push without changing queued bytes or the fetch cursor, then accepts and drains the group in order.
    human_judgment: false
    verification:
      - kind: unit
        ref: "build/tests/test_state_codec state_fetch_tracer"
        status: pass
      - kind: integration
        ref: "cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_fetch_fifo|ppu_fetch_isolation|ppu_fetch_lifecycle|ppu_fetch_controls|ppu_fetch_mutant_controls|state_identity|state_semantic_bounds|state_canonical)$'"
        status: pass
  - id: per-instance-fetch-isolation
    description: Distinct DMG machines retain their own fetched bytes and match isolated pixel, timing, and canonical-state results under varied run partitions.
    human_judgment: false
    verification:
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_fetch_fifo|ppu_fetch_isolation|ppu_fetch_lifecycle|ppu_fetch_controls|ppu_fetch_mutant_controls|state_identity|state_semantic_bounds|state_canonical)$'"
        status: pass
      - kind: integration
        ref: "ppu_fetch_mutant_controls: committed-source mutant shared-fetch-latches rejected by state_fetch_tracer at the named machine-A pixel assertion"
        status: pass
  - id: lifecycle-and-state-domains
    description: Line start, LCD off/on, repeated reset, reachable fetch stages, and profile-specific FIFO/state domains preserve their documented values.
    human_judgment: false
    verification:
      - kind: integration
        ref: "cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_fetch_fifo && build/tests/test_ppu ppu_fetch_isolation && build/tests/test_ppu ppu_fetch_lifecycle && build/tests/test_state_codec state_semantic_bounds && build/tests/test_state_codec state_fetch_tracer"
        status: pass
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_fetch_fifo|ppu_fetch_isolation|ppu_fetch_lifecycle|ppu_fetch_controls|ppu_fetch_mutant_controls|state_identity|state_semantic_bounds|state_canonical)$'"
        status: pass
  - id: fetch-negative-controls
    description: Compiled source-copy controls reject shared latches, cursor advance on blocked push, dropped wrapped enqueue, stale lifecycle fields, and the existing fetch/window/startup shortcuts.
    human_judgment: false
    verification:
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_fetch_fifo|ppu_fetch_isolation|ppu_fetch_lifecycle|ppu_fetch_controls|ppu_fetch_mutant_controls|state_identity|state_semantic_bounds|state_canonical)$'"
        status: pass
duration: 55min
completed: 2026-12-04
status: complete
---

# Phase 26 Plan 05: FIFO, Lifecycle, and Isolation Summary

**The DMG fetch FIFO now has verified wrapped backpressure, per-instance ownership, lifecycle cleanup, and stage-aware save-state validation.**

## Performance

- **Duration:** about 55 min
- **Started:** 2026-12-04T19:54:03-05:00
- **Completed:** 2026-12-04T20:49:39-05:00
- **Tasks:** 2
- **Files modified:** 8 plan files

## Accomplishments

- Verified a wrapped full FIFO refuses a complete push without changing queued bytes or the source cursor; after space becomes available, the group is appended in order.
- Compared two distinct DMG machines under varied run partitions against isolated execution, including pixels, timestamps, and canonical state. A separate seeded stage cut proves a shared global latch changes machine A's output.
- Verified line-transfer start, LCD disable/enable, and repeated reset clear or initialize the documented fetch state. Fixed LCD transitions that left stale mode-3 stall and window-start flags.
- Tightened native-state validation so future-stage latch bytes are zero and invalid stage/field combinations are refused before applying the state. Positive reachable stage cuts and legacy CGB FIFO value domains remain accepted.
- Added four new source-copy mutants and registered three focused CTests. All 16 fetch, window, startup, FIFO, and lifecycle mutants were killed by their named assertions.

## Task Commits

- **Task 1 RED:** `ac288795` — reject a high-plane address before its sampling stage.
- **Task 1 GREEN:** `a73c03e9` — add FIFO, isolation, lifecycle, and state-domain controls; fix state validation and LCD reset flags.
- **Task 1 ledger:** `99c66830` — record the Task 1 implementation commit.
- **Task 2 RED:** `3b767105` — require the full 16-mutant inventory.
- **Task 2 GREEN:** `400277e6` — add the four missing mutants, deterministic cross-instance latch control, and CTest/inventory entries.
- **Plan evidence:** `5ad20b29` — record the committed-source Task 2 verification and its resolved setup history.

## Files Created/Modified

- `src/core/gabbaboy.c` — reject future-stage latch data and clear stale fetch flags on LCD transitions.
- `tests/test_ppu.c` — add public FIFO progress, run-partition isolation, and LCD lifecycle controls.
- `tests/test_state_codec.c` — add wrapped-ring stress, lifecycle clearing, stage round-trips, and deterministic latch-isolation assertions.
- `docs/state-format.md` — describe stage-aware latch domains, FIFO progress, and lifecycle behavior.
- `tests/scripts/verify-ppu-fixtures.py` — compile and check the expanded 16-mutant suite.
- `tests/CMakeLists.txt` and `tests/expected-tests.txt` — register the three focused PPU controls and keep the test inventory exact.
- `26-05-EXECUTION-LEDGER.md` — preserve task commits and verification history.

## Decisions Made

- Keep full-ring backpressure and the precise cross-instance latch switch labeled as seeded software stress. They are not guest observations, hardware measurements, or same-instance concurrent API claims.
- Preserve the existing state format and compatibility policy; this plan adds stricter validation of fields that should not exist before their fetch stage.
- Phase requirement PPU-03 remains pending until Plans 26-06 and 26-07 and the Phase 26 gates complete.

## Deviations from Plan

### Auto-fixed blockers

1. **Test API contract:** The new frame comparison initially passed a null frame-info pointer. It now supplies valid metadata storage; the Task 1 command passes.
2. **LCD lifecycle cleanup:** A white-box control found the LCD-off branch retained old stall/window flags after clearing the FIFO. The core now clears both on LCD off and on; the exact Task 1 command passes.
3. **Mutation anchor ambiguity:** The blocked-push mutant initially matched two source locations. Its anchor is scoped to the DMG PUSH stage.
4. **Deterministic mutant cut:** Public `gbb_run` does not advance for a one-half-dot budget because it cannot complete an instruction. The shared-latch negative control therefore uses the existing white-box state test to switch machines between plane capture and push. The public interleaved/isolated comparison remains in `test_ppu.c`.
5. **Committed-source requirement:** A mutation run before the Task 2 green commit read the previous pinned HEAD and did not include the new latch control. The run was not counted; after committing `400277e6`, the exact command passed and the checker confirmed all 16 mutants were killed.

**Total deviations:** 5 bounded test/harness corrections. No production dependency, new public API, hardware claim, or scope change was added.

## Verification

- Task 1 exact command passed: configure/build plus FIFO, two-machine isolation, lifecycle, state-domain, and state-fetch controls.
- Task 2 exact command passed all eight selected CTests against committed source `400277e6`; `ppu_fetch_mutant_controls` killed all 16 source-copy mutants.
- The source revision, exact command, all 16 mutant names, and resolved setup history are recorded in `26-05-EXECUTION-LEDGER.md`.
- No external PPU ROMs were run. These results are project-owned software controls, not physical timing evidence.

## User Setup Required

None.

## Next Phase Readiness

Plan 26-05 is complete. FIFO progress, per-instance ownership, lifecycle reset, and state-domain controls are ready for Plan 26-06. PPU-03 remains pending, and no Phase 27 work has started.

---
*Phase: GB-26-fetch-latched-dmg-pixels*
*Completed: 2026-12-04*

## Self-Check: PASSED

- The summary records the six measured commits from the Plan 26-05 base through the task verification ledger.
- All recorded task commits are ancestors of the plan head `5ad20b2934ec2ec4d2979fc7e409f64376f74bac`.
- PPU-03 remains pending; no ROM or hardware evidence is claimed.
