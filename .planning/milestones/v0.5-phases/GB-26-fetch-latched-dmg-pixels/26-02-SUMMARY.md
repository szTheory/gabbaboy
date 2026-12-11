---
phase: GB-26-fetch-latched-dmg-pixels
plan: "02"
subsystem: ppu
tags: [dmg, ppu, fetcher, tests, mutation-controls]
requires:
  - phase: GB-26-fetch-latched-dmg-pixels Plan 01
    provides: Supported-DMG fetch stages, retained tile/plane bytes, tracer and private injection seam
provides:
  - Causal map, separate bitplane, register sampling, live-palette and guest VRAM-lock cases
  - Independent fixed pixel/stage observation controls and bounded immutable source-copy mutants
affects: [GB-26-fetch-latched-dmg-pixels, PPU-03]
actuals:
  tokens: 13586
  tasks: 2
  commits: 3
plan_head_before: 9f65ebd68cb51c4bfe791f779538106360c72a3e
plan_head_after: 40055ff78815b9c9e86b9b605dd888c8ccc011de
tech-stack:
  added: []
  patterns:
    - Fetch observation records bind actual pixels to independently checked address/value/relative-time stage samples.
    - Mutation controls count only bounded failures at the intended pixel assertion; trace-only evidence cannot excuse wrong output.
key-files:
  created:
    - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-02-SUMMARY.md
  modified:
    - tests/test_ppu.c
    - tests/scripts/verify-ppu-fixtures.py
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
key-decisions:
  - "No production edit was needed: the Plan 26-01 implementation already passed the new hand-derived sampling cases, so no historical RED is claimed."
  - "Keep PPU-03 pending until the full Phase 26 route is complete; this plan supplies its next verified slice."
patterns-established:
  - "Fetch controls use a separate strict JSON family and compare actual output against independently authored pixel and stage-time tables."
  - "Immutable core-source mutants compile in disposable bounded directories and must fail at a named pixel assertion."
requirements-completed: []
coverage:
  - id: D1
    description: Map, plane, register, palette and guest VRAM-lock cases discriminate retained fetch inputs from later changes.
    requirement: PPU-03
    verification:
      - kind: unit
        ref: "CTest ppu_fetch_map, ppu_fetch_planes, ppu_fetch_registers, ppu_fetch_palette"
        status: pass
      - kind: e2e
        ref: "tests/test_ppu.c#ppu_fetch_tracer"
        status: pass
    human_judgment: false
  - id: D2
    description: The fetch checker validates real runner pixels and stage tuples and rejects malformed, missing, duplicate, extra and altered observations.
    requirement: PPU-03
    verification:
      - kind: integration
        ref: "CTest ppu_fetch_controls at 40055ff78815b9c9e86b9b605dd888c8ccc011de"
        status: pass
    human_judgment: false
  - id: D3
    description: Delayed map sampling, merged planes, push-time rereads and correct traces paired with wrong output are killed by the intended pixel assertion.
    requirement: PPU-03
    verification:
      - kind: other
        ref: "CTest ppu_fetch_mutant_controls and direct immutable source-copy run at 40055ff78815b9c9e86b9b605dd888c8ccc011de"
        status: pass
    human_judgment: false
duration: "not recorded"
completed: 2026-12-04
status: complete
---

# Phase 26 Plan 02: Causal Fetch Sampling Summary

**Hand-derived DMG fetch cases now discriminate map, bitplane, register and live-palette sampling, with fixed pixel/stage controls and four source-copy defect kills.**

## Performance

- **Duration:** Not recorded. The first Task 1 commit and final Task 2 commit span about 19 minutes; execution began before the first commit.
- **Started:** Not recorded.
- **Completed:** 2026-12-04T21:49:33Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- Added independent expected-pixel and fetch-event checks for map identity, independent low/high bytes, separately sampled row/address registers, output-time BGP changes, and guest mode-3 VRAM write blocking.
- Added a fetch-specific bounded JSON observation path. The checker compares actual output pixels and fetch addresses, values and relative times against fixed expectations, and rejects malformed or altered records.
- Added clean immutable-source baseline compilation and four semantic mutants. Each mutant dies at the intended pixel assertion; the wrong-output mutant retains the correct fetch-stage trace and is still rejected.
- Registered all four fetch cases and both control tests with 60-second limits and updated the expected-test inventory.

## Issues Encountered

An early mutant CTest run failed while resolving the repository from CTest's build-directory working path. This was setup failure, not a semantic mutant kill. After adding explicit repository-root binding, the focused suite and direct final-revision mutant run passed.

## Verification

At final immutable revision `40055ff78815b9c9e86b9b605dd888c8ccc011de`, the focused CTest selection passed all six planned tests: map, planes, registers, palette, fetch controls and fetch mutant controls. The expected-test inventory check and `verify-summary-coverage.py --file .planning/phases/GB-26-fetch-latched-dmg-pixels/26-02-SUMMARY.md` passed. A direct mutant-control run at the same revision reported named pixel kills for delayed map sampling, merged plane bytes, a push-time VRAM reread, and a correct trace paired with incorrect pixels. The clean source-copy baseline passed all four cases before mutants were applied.

Task 1's direct map, planes, registers, palette and tracer cases also passed against the unchanged Plan 26-01 core. No external PPU ROM or corpus was run. This establishes software-level causal coverage for the Plan 26-02 slice; PPU-03 remains pending until the Phase 26 plans are complete.

## Task Commits

1. **Task 1: Discriminate map, bitplane, register and live-palette boundaries** - `654293d3` (`test(GB-26-02): add causal fetch sampling cases`)
2. **Task 2: Reject live-reread and fabricated-trace implementations** - `e28a2af6` (`test(GB-26-02): add independent fetch controls and mutants`)
3. **Task 2 follow-up: Pin the CTest Git root** - `40055ff7` (`test(GB-26-02): pin mutant checker repository root`)

The plan ledger measures three commits from `9f65ebd68cb51c4bfe791f779538106360c72a3e` through `40055ff78815b9c9e86b9b605dd888c8ccc011de`. The parent executor owns roadmap/state reconciliation and the separate planning metadata commit.

## Files Created/Modified

- `tests/test_ppu.c` - Causal sampling cases and machine-readable actual pixel/fetch-stage observations.
- `tests/scripts/verify-ppu-fixtures.py` - Fixed observation contracts, malformed-input negatives, bounded child execution and immutable source-copy mutants.
- `tests/CMakeLists.txt` - Registered fetch cases and control suites with explicit timeouts and repository-root binding.
- `tests/expected-tests.txt` - Added the four cases and two controls to the expected inventory.
- `.planning/phases/GB-26-fetch-latched-dmg-pixels/26-02-SUMMARY.md` - This execution record.

## Decisions Made

- The new behavior cases were committed as hand-derived expectations first. Since the prior plan's implementation already satisfies them, no production edit or historical RED is claimed.
- Add the small test-runner observation reporter so the checker can compare actual rendered pixels and fetch-stage events independently.
- Keep PPU-03 pending; Phase 26 has further planned slices.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Pass the source repository root to the mutant CTest**
- **Found during:** Task 2
- **Issue:** CTest runs from the build directory, so the first mutant-test invocation could not read immutable source with `git show` from its default working directory.
- **Fix:** Added an optional `--repo` argument and pass `${PROJECT_SOURCE_DIR}` from CMake.
- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`, `tests/CMakeLists.txt`
- **Verification:** All six focused fetch CTests passed after reconfiguration at final HEAD; the direct immutable mutant run passed too.
- **Committed in:** `40055ff7`.

### Other Adjustments

- Added the machine-readable fetch reporter in `tests/test_ppu.c` during Task 2 so the checker can verify actual pixel output and stage records together. The task's checker-only file list did not include this needed test harness surface.
- The task's initial injection attempt was armed before the guest's LCDC setup, which clears private injection state. The test now arms after observing the guest LCDC enable write; this was a harness setup correction, not a production defect.
- No pre-existing compositor source-mutation anchors were present in the PPU CMake registrations, so none required adjustment.
- The TDD behavior expectations pass on the Plan 26-01 implementation. No artificial source defect was introduced to manufacture a RED; the four immutable mutants provide the negative controls.

**Total deviations:** 1 blocking harness correction and 3 scoped test-evidence adjustments.
**Impact on plan:** The adjustments make the planned checker independently observe pixels and stages, preserve honest RED evidence, and let CTest locate the immutable repository. No emulator production code or external corpus scope changed.

## User Setup Required

None. No external service, credential or manual setup is required.

## Next Plan Readiness

Plan 26-02 is complete. Phase 26 and PPU-03 remain open. Plan 26-03 covers fine-scroll startup/capture boundaries and is the next planned slice; it was not started here. The parent executor owns the phase state/roadmap update and next-plan handoff.

---
*Phase: GB-26-fetch-latched-dmg-pixels*
*Completed: 2026-12-04*

## Self-Check: PASSED

- Summary file exists and its coverage block passes the project coverage checker.
- Task commits `654293d3`, `e28a2af6`, and `40055ff7` are ancestors of plan head `40055ff78815b9c9e86b9b605dd888c8ccc011de`.
- The plan ledger records three commits from `9f65ebd68cb51c4bfe791f779538106360c72a3e`.
