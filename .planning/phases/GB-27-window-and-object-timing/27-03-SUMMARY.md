---
phase: GB-27-window-and-object-timing
plan: "03"
subsystem: ppu
tags: [dmg, ppu, object-arbitration, output-boundary, state-codec]
requires:
  - phase: GB-27 Plan 27-02
    provides: Fetched-object composition, rank, and live palette behavior
provides:
  - Bounded DMG background/object ownership based on fetch progress
  - Public state continuation and relation checks for object owner, wait, and progress
  - Exact 160-pixel output checks with immutable production-source mutant controls
affects: [GB-27-04, GB-27-05, GB-27-06, GB-27-07, GB-27-08, GB-28]
actuals:
  tokens: 13726
  tasks: 2
  commits: 5
commits: 5
plan_head_before: f7143cad46e508c1ef4c990f5a16710d784a31e9
plan_head_after: 6f3a76eebca7e66359425c35896b6ac71a430f8e
tech-stack:
  added: []
  patterns: [bounded BG/OBJ fetch ownership, immutable source-copy mutation controls]
key-files:
  created:
    - .planning/phases/GB-27-window-and-object-timing/27-EXPECTATIONS.md
  modified:
    - src/core/gabbaboy.c
    - src/core/gabbaboy_test.h
    - tests/test_ppu.c
    - tests/test_state_codec.c
    - tests/scripts/verify-ppu-fixtures.py
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
key-decisions:
  - "Object wait and substep expectations describe the bounded DMG software model; they make no hardware-accuracy claim."
  - "The combined local state schema remains format/behavior 2/2 and is not published before the later compatibility plan."
patterns-established:
  - "DMG object progress follows background FIFO readiness and an explicit owner/stage instead of a summed object-delay formula."
  - "Output controls count observed emitted coordinates and compile production-source mutants that must fail named assertions."
requirements-completed: []
coverage:
  - id: D1
    description: Explicit DMG object arbitration, state continuation, and invalid-relation rejection
    verification:
      - kind: unit
        ref: "cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_object_progress && build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds"
        status: pass
      - kind: unit
        ref: "ctest: ppu_object_progress"
        status: pass
    human_judgment: false
  - id: D2
    description: Exactly 160 consecutive visible emissions and progress-dependent transfer boundaries
    verification:
      - kind: unit
        ref: "build/tests/test_ppu ppu_output_160"
        status: pass
      - kind: integration
        ref: "ctest: ppu_output_160 and ppu_timing_fetch"
        status: pass
    human_judgment: false
  - id: D3
    description: Named production-source mutants reject fixed timing, wrong ownership, duplicate work, clipping, and incorrect output boundaries
    verification:
      - kind: integration
        ref: "tests/scripts/verify-ppu-fixtures.py --self-test-object-progress-mutants --rev 6f3a76eebca7e66359425c35896b6ac71a430f8e --repo ."
        status: pass
      - kind: integration
        ref: "tests/scripts/verify-ppu-fixtures.py --self-test-output-160-mutants --rev 6f3a76eebca7e66359425c35896b6ac71a430f8e --repo ."
        status: pass
      - kind: integration
        ref: "ctest: ppu_object_progress_controls and ppu_output_160_controls"
        status: pass
    human_judgment: false
metrics:
  duration: 62min
  completed: 2026-12-05
status: complete
---

# Phase 27 Plan 03: Object Fetch Arbitration and Variable Transfer Progress Summary

**DMG objects now pause background fetching according to the authored progress table, with bounded state continuation and exact output-count controls.**

## Performance

- **Duration:** 62 min
- **Started:** 2026-12-05T10:53:59Z
- **Completed:** 2026-12-05T11:55:39Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments

- Added independent SCX/alignment, overlap, same-X, reversed-OAM, ten-object, disabled-object, and clipped-edge expectations; object fetch ownership, wait, and progress are retained and validated in public state.
- Added output observations proving x=0 through x=159 appear once, plus source-copy controls that compile and reject fixed/summed work, concurrent BG advancement, duplicate same-X work, clipping errors, duplicate/early output, and a shifted mode-0 boundary.
- Reconciled legacy object timing and trace expectations to the authored progress rows after focused tests exposed stale timestamps.

## Source and Expectation Identity

- **Implementation commit:** `6f3a76eebca7e66359425c35896b6ac71a430f8e`
- **Core source blob:** `982d8e55568f2d5031289b1af4c74304ff63b6b8`
- **Expectations blob:** `d7c5b466d483ca39c7ea110d67956ef9735cd923`
- **Expectations SHA-256:** `48b58e5ad75ccbc55f431732883bd010890274bea4a47aa1f1e07b26fa64a948`
- **State schema:** local format/behavior 2/2; no intermediate schema publication
- **Evidence boundary:** ordinary software-model observations only; no hardware-accuracy claim

## Focused Verification

- Task 1 command passed: `cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_object_progress && build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds`.
- Task 2 command passed: `cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_object_(progress|progress_controls)|ppu_output_160|ppu_output_160_controls|ppu_fetch_(startup|partition)|ppu_timing_(fetch|partition)|ppu_owned_boundary_controls)$'` (9/9).
- Fixed inventory check passed: `ctest --preset phase1 --output-on-failure --no-tests=error -R '^ppu_fixed_inventory$'`.
- Immutable object-progress mutations failed the named assertions for fixed mode-3 duration, constant work, summed penalty, BG advancement during object ownership, duplicate same-X fetch, and negative-coordinate clipping.
- Immutable output mutations failed the named assertions for duplicate output coordinates, early transfer completion, and one-dot-late mode-0 entry.

## Task Commits

1. **Task 1 expectations:** `371a7d23` — independent object progress expectations
2. **Task 1 implementation:** `582ee529` — object arbitration and state continuation
3. **Task 2 controls:** `a27c8d4b` — output and object-progress mutant controls
4. **Rule 1 correction:** `c629fec9` — legacy boundary rows and bounded duplicate mutant
5. **Rule 1 correction:** `6f3a76ee` — refreshed object progress boundary evidence

## Files Created/Modified

- `.planning/phases/GB-27-window-and-object-timing/27-EXPECTATIONS.md` — authored stage, wait, output, and continuation expectations.
- `src/core/gabbaboy.c`, `src/core/gabbaboy_test.h` — bounded DMG object ownership and private event/state witnesses.
- `tests/test_state_codec.c` — public continuation cuts and invalid-relation controls.
- `tests/test_ppu.c`, `tests/scripts/verify-ppu-fixtures.py`, `tests/CMakeLists.txt`, `tests/expected-tests.txt` — positive tests, immutable mutations, and fixed inventory registration.

## Decisions Made

- Object arbitration follows the plan's explicit software substeps; timing values do not establish physical Game Boy behavior.
- State format/behavior remains at the combined unreleased 2/2 choice until the later plan updates global compatibility evidence.
- No PPU requirement ID was marked complete because native `requirements ready-ids` returned no ready IDs while dependent plans remain outstanding.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Updated legacy object timing and trace expectations**
- **Found during:** Task 2 focused CTest selection
- **Issue:** Existing `ppu_timing_fetch` and object-trace rows still expected the previous object-delay schedule, so they failed against the new authored alignment table.
- **Fix:** Re-derived the affected mode-0 and object/output timestamps from the plan's stage/wait rows and updated the existing assertions.
- **Files modified:** `tests/test_ppu.c`, `tests/scripts/verify-ppu-fixtures.py`
- **Verification:** Direct object/timing checks and the final focused 9-test selection passed.
- **Committed in:** `c629fec9`, `6f3a76ee`

**2. [Rule 1 - Bug] Made duplicate-fetch mutation bounded**
- **Found during:** Task 2 source-copy mutant controls
- **Issue:** Clearing the processed bit after every merge caused repeated refetching until the bounded guest run ended before mode 0, so the mutant failed without a named assertion.
- **Fix:** Mutate each selected slot to repeat once, then require the expected transfer timestamp assertion to reject the extra fetch.
- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`
- **Verification:** The immutable duplicate mutant now reports `objects=2` against the authored one-fetch mode-0 boundary; all six object and three output mutants are killed by named assertions.
- **Committed in:** `c629fec9`, `6f3a76ee`

**Total deviations:** 2 Rule 1 corrections. No scope, schema-release, dependency, or hardware-evidence changes.

## Issues Encountered

Initial focused runs exposed stale legacy expectations and an unbounded duplicate-fetch mutant. Both were corrected and the final focused selection passed. No checks were left unrun within Plan 27-03.

## User Setup Required

None.

## Next Plan Readiness

Plan **27-04 — Ordinary window restart, object interaction and retained row history** (Wave 4) is next after this plan's bookkeeping. The required readiness query returned no IDs for PPU-04, PPU-05, or PPU-06; those shared requirements remain incomplete. Continue with `$gsd-execute-phase 27 --wave 4`. Phase 28's integrated suite, historical ROM corpus, gameplay/manual checks, and hardware observation were not run.

## Self-Check: PASSED

- Summary file exists at the required phase path.
- All five task/correction commits are ancestors of the recorded plan head.
- The summary source and expectations identities match the committed files.

---
*Phase: GB-27-window-and-object-timing*
*Completed: 2026-12-05*
