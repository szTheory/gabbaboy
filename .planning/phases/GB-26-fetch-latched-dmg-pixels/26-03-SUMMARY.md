---
phase: GB-26-fetch-latched-dmg-pixels
plan: "03"
subsystem: ppu
tags: [dmg, fine-scroll, startup, state-codec, partition, mutation-controls]
requires:
  - phase: GB-26-fetch-latched-dmg-pixels Plan 02
    provides: Causal DMG fetch samples, independent pixel/stage observations, and immutable source mutants
provides:
  - Eight independently fixed DMG startup times and first source columns
  - Strict callback-before/callback-after SCX capture controls and split-run equivalence
  - Reachable pre/post startup state cuts and an impossible pre-startup output refusal
  - Independent startup/capture comparator and eight bounded source mutants
affects: [GB-26-fetch-latched-dmg-pixels Plan 04, PPU-03]
actuals:
  tokens: 15341
  tasks: 2
  commits: 9
plan_head_before: d3fe9997c56cb402fe3dd770ff7019d93c390bd5
plan_head_after: 2a15e8497c07b597398eb7cd1eca21671b353524
tech-stack:
  added: []
  patterns:
    - Startup observations use fixed AVAP-aligned mode-3 offsets and strict JSON records independent of production timing code.
    - Private SCX scheduling applies test writes between named PPU callbacks without claiming same-callback ordering.
    - Partition comparisons use the same actually consumed time boundary and carry sub-instruction budget remainder.
key-files:
  created:
    - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-03-LEGACY-OWNED-COMPARISON.md
    - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-03-SUMMARY.md
  modified:
    - src/core/gabbaboy.c
    - src/core/gabbaboy_test.h
    - tests/test_ppu.c
    - tests/test_state_codec.c
    - docs/state-format.md
    - tests/scripts/verify-ppu-fixtures.py
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
    - .planning/context/DECISIONS.md
    - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-03-PLAN.md
    - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-04-PLAN.md
key-decisions:
  - "Treat 8+N whole dots and 16+2N half-dots as a declared DMG-CPU-B software discretization from the mode-3 entry callback, not a measured hardware timestamp."
  - "Keep SCX low bits live through the named count-N callback, freeze them after that callback, and apply source-column N once."
  - "Preserve the two Phase 26-01 owned-control failures and route their repair to Plan 26-04 under D-304."
  - "D-305: reconcile legacy mode-0 timestamps with the accepted startup contract while preserving pixel outputs, mode-3 time, and next-mode-2 time."
patterns-established:
  - "A separate startup observation family binds actual first-output time, first source column, push count, raw color and pixel to a fixed table."
  - "Source mutants must fail the named startup assertion and expose the changed observation; setup failures do not count as kills."
requirements-completed: []
coverage:
  - id: D1
    description: Stable SCX fine values 0 through 7 produce the independently expected first-output time and first source column; strict before/after callback writes preserve the declared capture contract.
    requirement: PPU-03
    verification:
      - kind: unit
        ref: "CTest ppu_fetch_startup at 2a15e8497c07b597398eb7cd1eca21671b353524"
        status: pass
      - kind: integration
        ref: "verify-ppu-fixtures.py --self-test-fetch-controls --ppu-runner build/tests/test_ppu; ten fixed rows and 65 altered/malformed observation controls"
        status: pass
    human_judgment: false
  - id: D2
    description: Varied run partitions preserve startup events, timestamps, frame pixels and metadata, and reachable pre/post startup state cuts round-trip canonically.
    requirement: PPU-03
    verification:
      - kind: unit
        ref: "CTest ppu_fetch_partition at 2a15e8497c07b597398eb7cd1eca21671b353524"
        status: pass
      - kind: integration
        ref: "build/tests/test_state_codec state_fetch_tracer"
        status: pass
    human_judgment: false
  - id: D3
    description: Constant startup delay, delay plus second discard, repeated SCX sampling, premature capture, and four existing fetch-source defects fail at their named pixel/time assertions.
    requirement: PPU-03
    verification:
      - kind: other
        ref: "verify-ppu-fixtures.py --self-test-fetch-mutants --rev 2a15e8497c07b597398eb7cd1eca21671b353524; eight named source mutants killed"
        status: pass
      - kind: integration
        ref: "CTest ppu_fetch_mutant_controls at 2a15e8497c07b597398eb7cd1eca21671b353524"
        status: pass
    human_judgment: false
duration: "not recorded"
completed: 2026-12-04
status: complete
---

# Phase 26 Plan 03: DMG Startup and Fine-Scroll Summary

**DMG fine-scroll startup follows the fixed 8+N software timeline, captures live SCX at named callback boundaries, and has independent pixel/time/state and mutation controls.**

## Performance

- **Duration:** Not recorded; execution started before the first task commit.
- **Started:** Not recorded.
- **Completed:** 2026-12-04T23:09:48Z
- **Tasks:** 2
- **Files modified:** 12 tracked files since the plan ledger base, before this summary was created.

## Accomplishments

- Fixed the eight stable fine-scroll cases independently at 8..15 whole dots, or 16..30 half-dots, from the named mode-3 entry callback. The first source columns are independently fixed at 0..7 and use asymmetric raw colors.
- Corrected DMG startup sampling so SCX low bits remain live through the current value's count-N callback and cannot change timing or the first source column afterward. CGB startup remains on its existing path.
- Added strict before/after callback-boundary writes, split-run comparison, and reachable pre/post startup save/load cuts. A checksum-correct state with output already started before the minimum startup age is refused.
- Added a fixed JSON startup comparator and eight bounded source-copy mutants. The controls reject constant delay, a second source discard, repeated SCX sampling and premature capture, in addition to the four existing fetch mutants.
- Updated the state-format contract and recorded the D-304 owned-control comparison separately from passing coverage.

## Test Results

At final plan head `2a15e8497c07b597398eb7cd1eca21671b353524`, the Task 1 command passed: configure/build, `ppu_fetch_startup`, `ppu_fetch_partition`, and `state_fetch_tracer`. The Task 2 direct controls passed: ten fixed startup/capture rows matched, 65 altered/malformed observation controls were rejected, and all eight source mutants failed at their intended assertions. The focused startup CTest group passed all four selected tests (`ppu_fetch_startup`, `ppu_fetch_partition`, `ppu_fetch_controls`, and `ppu_fetch_mutant_controls`).

The RED record at `.gsd/tdd-evidence/GB-26-03/red.json` was classified `RED_EVIDENCE_OK`: the named startup test failed on the intended strict-before SCX output assertion before the implementation change. No external PPU ROM was run.

The owned pixel and boundary CTests were run as D-304 diagnostics at the final head and both remain failures. The exact Phase 25 / Phase 26-01 / Phase 26-02 / current comparison, outputs and Plan 26-04 route are in [26-03-LEGACY-OWNED-COMPARISON.md](./26-03-LEGACY-OWNED-COMPARISON.md). These failures are not passing coverage for this plan.

## TDD Gate Compliance

- **RED:** Passed. `ppu_fetch_startup` failed before implementation because a strictly-before count-N SCX write retained the old source column and produced an output one dot late. The JUnit record passed `gsd_run check tdd-red-evidence` with `RED_EVIDENCE_OK`.
- **GREEN:** Passed. The startup implementation commit follows the RED test commits, and the exact Task 1 verification passed on the final code.
- **REFACTOR:** Not required.
- An early state mutation attempt did not establish an impossible pre-capture state and was discarded as invalid RED evidence. The committed state control instead saves a reachable age-1 pre-capture state, refuses nonzero output there, and round-trips both pre/post startup cuts.

## Task Commits

The plan ledger measures nine commits from `d3fe9997c56cb402fe3dd770ff7019d93c390bd5` through `2a15e8497c07b597398eb7cd1eca21671b353524`:

1. `6db7749d` — `test(GB-26-03): add startup capture expectations`
2. `766c4236` — `test(GB-26-03): verify startup state cuts`
3. `32862b27` — `fix(GB-26-03): latch DMG fine scroll at startup`
4. `0ee3d3db` — `test(GB-26-03): add independent DMG startup controls`
5. `cb5746a5` — `test(GB-26-03): align SCX capture boundary controls`
6. `23bbc669` — `docs(26): route owned-window regressions through plan 26-04`
7. `0da00af6` — `docs(GB-26-03): preserve owned-control comparison`
8. `03f4c378` — `docs(26-03): define owned-window diagnostic gate`
9. `2a15e849` — `docs(26-03): fix fetch-control verification command`

The route and exact-plan command commits are included in the measured ledger count. The parent executor owns STATE/ROADMAP reconciliation and the separate metadata commit.

## Files Created/Modified

- `src/core/gabbaboy.c` — Live SCX sampling through the count-N callback, a DMG startup state relation, and a private callback-boundary test seam.
- `src/core/gabbaboy_test.h` — Private SCX scheduling declarations for before/after callback controls.
- `tests/test_ppu.c` — Eight startup cases, callback-boundary controls, actual startup records, and partition equivalence.
- `tests/test_state_codec.c` — Reachable startup state cuts and impossible pre-startup output refusal.
- `tests/scripts/verify-ppu-fixtures.py` — Fixed startup observations, altered-observation controls and four additional source mutants.
- `tests/CMakeLists.txt` and `tests/expected-tests.txt` — Startup and partition registration in the test inventory.
- `docs/state-format.md` — Startup capture and output-age relation.
- `26-03-LEGACY-OWNED-COMPARISON.md` — Exact-revision diagnostic evidence for D-304.
- `26-03-PLAN.md`, `26-04-PLAN.md`, and `.planning/context/DECISIONS.md` — D-304 route, failure direction, and exact verification command.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Test harness] Added a callback-aligned SCX write seam for a discriminating capture control.**

- **Found during:** Task 2 mutant controls.
- **Issue:** The public run API advances at CPU instruction boundaries, so the original “before” write landed several PPU callbacks before count N; the premature-capture mutant survived.
- **Fix:** Added a private test-only scheduled write that applies immediately after the named transfer-age callback and before the next callback. The strict-before and strict-after cases now kill premature and repeated-sampling mutants.
- **Files modified:** `src/core/gabbaboy.c`, `src/core/gabbaboy_test.h`, `tests/test_ppu.c`, `tests/scripts/verify-ppu-fixtures.py`.
- **Verification:** The startup comparator and mutant controls passed; the premature-capture mutant failed at the named `before` assertion.
- **Committed in:** `cb5746a5`.

**2. [Rule 3 - Test harness] Compared partitioned runs at the actual consumed time boundary.**

- **Found during:** Task 1 partition checks.
- **Issue:** A single 180000-half-dot budget completed at 179992 because the next CPU operation could not fit the remainder; requiring exact budget consumption was invalid.
- **Fix:** Compare the split run at the one-shot run's actual consumed boundary and carry sub-instruction slice budgets across calls.
- **Files modified:** `tests/test_ppu.c`.
- **Verification:** `ppu_fetch_partition` passed for all eight fine-scroll values.
- **Committed in:** `32862b27`.

**Total deviations:** 2 test-harness corrections. No public API, serialized field, dependency, CGB behavior, or external ROM scope was added.

## Known Failures Routed to Plan 26-04

At final head `2a15e8497c07b597398eb7cd1eca21671b353524`, the diagnostic `ppu_owned_pixel_controls` still reports the `WX=0` window pixel `(1,1)` as shade 2 instead of 1. `ppu_owned_boundary_controls` still cannot find the combined expected mode-3/mode-0/next-mode-2 transition set. Both pass at protected Phase 25 head `cd722b8e9b8fccdef1e4e196f0ceef12b020abbd` and fail at Phase 26-01 head `9f65ebd68cb51c4bfe791f779538106360c72a3e` and Plan 26-02 base `d3fe9997c56cb402fe3dd770ff7019d93c390bd5`. D-304 assigned both to Plan 26-04; D-305 through D-307 supersede its unchanged-expectation rule only for enumerated mode-0 timing/status expectations. The window pixel expectation, mode3 +160, and next mode2 +912 stay unchanged. Mode0 is derived as +496 for SCX=0; the repeated next mode0 STAT request is +1408. The existing synthetic window/object mode0 values are updated only for the specific fixture cases listed in D-307. These software-model corrections are not hardware evidence.

## Next Phase Readiness

Plan 26-03 is complete. The next existing slot is Plan 26-04, which owns the window-source and timing repair for the two D-304 failures. Do not mark those failures passed or start another plan from this summary; the parent executor owns phase-state reconciliation and the next handoff.

---
*Phase: GB-26-fetch-latched-dmg-pixels*
*Completed: 2026-12-04*

## Self-Check: PASSED

- SUMMARY exists at `.planning/phases/GB-26-fetch-latched-dmg-pixels/26-03-SUMMARY.md`.
- Diagnostic comparison note exists at `.planning/phases/GB-26-fetch-latched-dmg-pixels/26-03-LEGACY-OWNED-COMPARISON.md`.
- RED evidence exists at `.gsd/tdd-evidence/GB-26-03/red.json`.
- All nine plan-ledger commits listed above are ancestors of the final plan head `2a15e8497c07b597398eb7cd1eca21671b353524`.
