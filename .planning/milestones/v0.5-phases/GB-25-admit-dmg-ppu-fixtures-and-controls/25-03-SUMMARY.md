---
phase: GB-25-admit-dmg-ppu-fixtures-and-controls
plan: "03"
subsystem: testing
tags:
  - PPU
  - CTest
  - Python
  - C
requires:
  - phase: GB-25 Plan 25-02
    provides: Bounded runner, immutable four-case admission, and production report boundary
provides:
  - Production-path controls for all six terminal outcomes and timeout handling
  - Strict report parsing and atomic publication controls
  - Independent synthetic pixel and timeline expectations with causal negatives
affects:
  - GB-25 Plan 25-04
  - GB-25 Plan 25-05
  - PPU-02
actuals:
  tokens: 19004
  tasks: 3
  commits: 13
plan_head_before: 6ee2cc01514e15b1630144642c14fe5861e3bf09
plan_head_after: 06c65d3f7f2fa967c6215cb79a08616a516a8a29
tech-stack:
  added: []
  patterns:
    - Bounded synthetic reports and real production-path child processes
    - Independent authored PPU expectations with deliberate mutation controls
key-files:
  created: []
  modified:
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
    - tests/scripts/verify-ppu-fixtures.py
    - tests/test_ppu.c
    - .planning/context/DECISIONS.md
    - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-03-CONTINUE.md
key-decisions:
  - Project-owned controls establish software expectations only; they do not establish hardware behavior or qualify an external ROM result.
  - Keep PPU-02 pending until Plan 25-05 records the four actual ROM runs.
  - Correct only synthetic test setup and independently derived expectations; preserve every earlier mismatch and its evidence.
patterns-established:
  - Each named pixel/timeline family has a fixed independent expected record and causal mutation checks.
  - Owned-control execution validates the supplied runner directly with bounded identity and digest checks.
requirements-completed: []
commits: 13
duration: 366min
completed: 2026-12-03
status: complete
coverage:
  - id: production-outcome-controls
    description: Production-path controls distinguish all required result classifications, timeout paths, and retained row identities.
    requirement: PPU-02
    verification:
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error -R '^ppu_protocol_(runner|outcome)_controls$'"
        status: pass
    human_judgment: false
  - id: strict-report-controls
    description: Strict parser and publication controls reject malformed, vacuous, inconsistent, and partially published reports.
    requirement: PPU-02
    verification:
      - kind: integration
        ref: "python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-protocol and CTest ppu_protocol_parser_controls/ppu_protocol_report_controls"
        status: pass
    human_judgment: false
  - id: owned-pixel-and-timeline-controls
    description: Hand-derived pixel and boundary observations pass and causal mutations are rejected.
    requirement: PPU-02
    verification:
      - kind: integration
        ref: "python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-owned-controls --ppu-runner build/tests/test_ppu"
        status: pass
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error -R '^ppu_owned_(pixel|boundary)_controls$'"
        status: pass
    human_judgment: false
  - id: fixture-admission-integrity
    description: Configure-time admission still recognizes exactly the existing three changed files against the pinned baseline.
    verification:
      - kind: integration
        ref: "cmake --preset phase1; PASS fixture admission against baseline 7cc6495e64f3645caa120e7458f754585b788985"
        status: pass
    human_judgment: false
---

# Phase 25 Plan 25-03: Production and Owned PPU Controls Summary

Production report controls now distinguish the required result classes, reject malformed or misleading reports, and preserve atomic publication. Project-authored pixel and timeline controls compare the emulator against independent synthetic expectations and reject deliberate changes. These checks establish software behavior for the named simple cases only.

## Performance

- **Duration:** about 6 hours 6 minutes
- **Started:** 2026-12-03
- **Completed:** 2026-12-03
- **Tasks:** 3
- **Files modified:** 6 plan-scoped files, including the decision and continuation records

## Accomplishments

- Added production-path outcome controls for pass, fail, invalid, wrong-model, missing, and timeout results, including child timeout handling and complete row identity checks.
- Added strict report parser and publication controls for hostile, incomplete, inconsistent, or vacuous data.
- Added original guest pixel and timeline observations with fixed expected records and causal mutations covering scroll, tile planes, window, objects, palettes, priority, and boundary state.
- Kept fixture admission unchanged and explicitly separate from project-owned software controls and any future external ROM results.

## Task Commits

1. **Task 1: Drive terminal outcomes through production execution and complete reports** — `6c18fde0`.
2. **Task 2: Reject malformed, vacuous, and partially published reports** — `0325dcb4`.
3. **Task 3: Exercise independent pixel and timeline expectations** — `ab2eefe7`, `9d6ebe9e`, `26659a1c`, `27c6b8e3`, `cb9ec9b6`, `feb1a279`, `b52a2b03`, `5ed29931`, `59947296`, `06c65d3f`.

The measured plan-head interval contains 13 commits. One concurrent shared-branch commit, `a2831ec9` (`docs(26): record state compatibility policy`), touched the shared decision file and is not part of these Plan 25-03 task commits.

## Files Created/Modified

- `tests/scripts/verify-ppu-fixtures.py` — strict report checks and production-path outcome, parser, publication, pixel, and boundary controls.
- `tests/test_ppu.c` — original synthetic guest patterns, hand-derived frame expectations, and machine-observed pixel/timeline records.
- `tests/CMakeLists.txt` and `tests/expected-tests.txt` — registered named controls and exact test inventory.
- `.planning/context/DECISIONS.md` and `25-03-CONTINUE.md` — authorized correction scope and preserved run chronology.

## Decisions Made

- Synthetic controls are evidence about the emulator's named software cases, not about hardware results or the external Mooneye ROM corpus.
- PPU-02 remains pending until Plan 25-05 records actual runs of the four admitted ROMs.
- Independent guest and register derivations decide expected outputs; observed output is retained as failure evidence and is never used to generate a passing expectation.

## Deviations from Plan

### Owner-authorized, validate-only continuations

Task 3 exposed a guest map-address mistake, three temporary-directory permission failures, a missing CLI argument in configure checks, an incomplete expected-frame generator, and two independently incorrect fixed expectation values. Each issue and its original failure was preserved in the continuation and decision records. Narrow owner-authorized corrections changed only synthetic fixture setup, the direct owned-test harness path, or hand-derived test expectations. No core code, comparator rule, timestamp, external corpus behavior, or product output contract changed. The final permitted configure/build/direct-self-test/CTest sequence passed.

## Issues Encountered

The failure chronology is retained in D-299 through D-303 in [DECISIONS.md](../../context/DECISIONS.md) and [25-03-CONTINUE.md](./25-03-CONTINUE.md):

1. The first pixel control wrote the edge tile at `$9BFF`, while the intended scrolled-map lookup reads `$981F`. The original `(0,0)` shade-3 expectation was independently correct for the intended row-0 fixture; only the guest map address/comment changed.
2. An early configure attempt found that the admission checker used `args.ppu_runner` before the option was registered. That pre-run issue was fixed before control execution.
3. Three attempts to create copied-runner snapshots failed with `PermissionError` under the default task temp directory, `/private/tmp`, and the build directory. No owned assertion ran in those attempts. The approved harness continuation removed temporary snapshotting only from the owned self-test and retained bounded regular-file, executable, size, read, timeout, identity, and digest checks. External corpus snapshot behavior stayed unchanged.
4. The first direct pixel observation then failed at `(1,8)` because the authored full-frame expectation covered only row 0. The map/tile/palette derivation was written independently and the full image expectation was corrected; no actual frame was used to derive it.
5. The next pass found the Python object palette sample at `(24,0)` was stale: object geometry and OBP0 `$E4` independently establish shade 3. The one sample was corrected; the C frame expectation and comparator were unchanged.
6. The next pass found the fixed VBlank IF byte expected `$E1` despite a pending STAT request. Static derivation from STAT `$20`, mode-2 IF bit 1, and VBlank IF bit 0 establishes `$E3`. Only that Python expectation changed.
7. On the sole D-303 verification pass, configure and build passed, the direct owned self-test passed all pixel and boundary records with 9 and 4 causal negatives, and both registered CTests passed.

No external Mooneye ROM was executed. Plan 25-05 owns those runs; no external renderer result is claimed here.

## User Setup Required

None. All Plan 25-03 checks are automated.

## Next Phase Readiness

Plan 25-03 is complete. Continue within Phase 25 at Plan 25-04 for package and offline-boundary checks. Plan 25-05 owns the bounded external ROM executions and the remaining PPU-01/PPU-02 evidence. No phase or milestone boundary is crossed by this summary.

---
*Phase: GB-25-admit-dmg-ppu-fixtures-and-controls*
*Completed: 2026-12-03*

## Self-Check: PASSED

The summary exists, the Task 1, Task 2, and D-303 commits are ancestors of the current branch head, and the final focused owned-control verification output is recorded above and in the continuation note.
