---
phase: GB-26-fetch-latched-dmg-pixels
plan: "01"
subsystem: ppu
tags: [dmg, ppu, fetcher, save-state, ctest]
requires:
  - phase: 25
    provides: PPU timing baseline and preserved software evidence
provides:
  - Supported-DMG background fetch tracer with retained map and plane bytes
  - Partial-fetch native save/load continuation under state format 2/2
  - Immutable state-field census and mutation controls for the new descriptors
affects: [GB-26-fetch-latched-dmg-pixels]
actuals:
  tokens: 17657
  tasks: 2
  commits: 3
plan_head_before: 24251211ae8ee512c7035a2eeb9899b0f51663aa
plan_head_after: c7999ac7e4970a425acf5598e6d09727dc3d6feb
tech-stack:
  added: []
  patterns:
    - Named DMG fetch stages retain sampled bytes until FIFO output.
    - State contract checkers bind their census to an immutable revision.
key-files:
  created:
    - src/core/gabbaboy_test.h
  modified:
    - src/core/gabbaboy.c
    - tests/test_ppu.c
    - tests/test_state_codec.c
    - docs/state-format.md
    - tests/scripts/verify-state-contract.py
    - tests/scripts/verify-state-mutants.py
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
key-decisions:
  - "Keep the fetch-latched pixel path and claims scoped to the supported DMG profile; CGB behavior remains outside this slice."
  - "Emit and accept state format 2/2, refusing mixed or old 1/1, 1/2, and 2/1 tokens before applying a body."
patterns-established:
  - "Fetch-stage latches are per-instance state, explicitly serialized and domain-checked."
  - "Tracer expectations use hand-derived pixel colors and public machine-run boundaries."
requirements-completed: []
coverage:
  - id: D1
    description: Supported-DMG background fetch retains sampled map and plane bytes and emits the hand-derived eight-color group.
    requirement: PPU-03
    verification:
      - kind: e2e
        ref: "build/tests/test_ppu ppu_fetch_tracer; CTest ppu_fetch_tracer"
        status: pass
    human_judgment: false
  - id: D2
    description: A public-run partial fetch resumes through native save/load, and invalid latch/version states are rejected without mutating the destination.
    requirement: PPU-03
    verification:
      - kind: integration
        ref: "CTest state_fetch_tracer, state_identity, state_semantic_bounds, state_reachable_saveable_dmg, state_reachable_saveable_cgb"
        status: pass
      - kind: unit
        ref: "build/tests/test_state_codec state_fetch_tracer"
        status: pass
    human_judgment: false
  - id: D3
    description: The exact 207-field state census and new-field omission/domain negative controls agree with the 2/2 documentation.
    verification:
      - kind: other
        ref: "CTest state_format_contract, state_field_census, state_field_census_controls, state_codec_mutant_controls"
        status: pass
    human_judgment: false
duration: 57min
completed: 2026-12-04
status: complete
---

# Phase 26 Plan 01: Fetch-Latched DMG Pixels Summary

**A supported-DMG background fetch now preserves its sampled bytes through pixel output and a public-run partial-state save/load under the 2/2 state contract.**

## Performance

- **Duration:** 57 min
- **Started:** 2026-12-04T19:50:22Z
- **Completed:** 2026-12-04T20:46:49Z
- **Tasks:** 2
- **Files modified:** 9

## Accomplishments

- Added named DMG map/low/high fetch stages, per-instance retained bytes, a raw-color FIFO path, and live palette resolution at output. A one-shot post-read backing-byte change demonstrates that the fetched group uses its sampled values.
- Added a public-run save/load tracer at stage 4, where low-plane data is retained and high-plane address sampling is still pending. Continuation preserves the expected pixels and canonical state bytes.
- Updated native states to format/behavior 2/2, added fetch-state serialization and validation, and documented the 207-descriptor field census and size bounds. Old or mixed version headers refuse before body application, including a checksum-correct hostile body, with destination state and owned buffers unchanged.
- Added immutable census and mutation anchors, registered both tracer tests, and updated the expected-test inventory.

## Verification

On immutable commit `c7999ac7e4970a425acf5598e6d09727dc3d6feb`, the focused CTest selection passed all 10 selected tests. Both direct tracer invocations also passed: `build/tests/test_ppu ppu_fetch_tracer` and `build/tests/test_state_codec state_fetch_tracer`. The contract controls checked the exact census and confirmed that omitted or misdomained new fields are rejected.

This evidence establishes the planned software tracer and state-contract behavior for the supported DMG slice. It does not establish hardware equivalence or finish the broader PPU-03 requirement; the remaining Phase 26 plans cover further cases.

## Task Commits

1. **Task 1 RED expectation:** `7e255ed2` (`test(26-01): add fetch tracer expectations`)
2. **Task 1 implementation:** `06d61007` (`feat(26-01): implement fetch-latched pixel tracer`)
3. **Task 2 contract controls:** `c7999ac7` (`test(26-01): register state fetch contract controls`)

The plan ledger measures three commits from `24251211ae8ee512c7035a2eeb9899b0f51663aa` through `c7999ac7e4970a425acf5598e6d09727dc3d6feb`. The summary and state/roadmap progress updates are not yet committed; the parent executor owns that metadata commit.

## Files Created/Modified

- `src/core/gabbaboy.c` — DMG fetch stages, sampled-byte latches, FIFO output, and state descriptors/validation.
- `src/core/gabbaboy_test.h` — private fetch observer and bounded test injection seam.
- `tests/test_ppu.c` — independent expected pixels and post-read backing-byte change tracer.
- `tests/test_state_codec.c` — partial-fetch continuation, version refusal, transactionality, and descriptor census checks.
- `docs/state-format.md` — 2/2 wire contract, bounds, and updated field census.
- `tests/scripts/verify-state-contract.py` — immutable census, domain, and size checks.
- `tests/scripts/verify-state-mutants.py` — updated descriptor anchors and mutation controls.
- `tests/CMakeLists.txt` — registered tracer and checker tests with timeouts.
- `tests/expected-tests.txt` — expected-test inventory entries.

## Decisions Made

- Keep the implementation and evidence limited to the supported DMG profile. CGB paths retain their existing coordinate representation; this plan does not make a CGB renderer claim.
- Adopt state format/behavior 2/2 and refuse 1/1, 1/2, and 2/1 without migration.
- Keep stage 4 described as retained low data with the high-plane address pending; the cut is observed through the shared public run path.

## Deviations from Plan

None. The intended test-first RED was preserved in `7e255ed2`. A pre-commit immutable-census invocation correctly refused to compare the live Task 2 CMake registration against its selected revision; after `c7999ac7` committed the exact checker and registration, the plan's full 10-test selection passed.

## Issues Encountered

The immutable census guard refused the first Task 2 check while the checker and CMake registration were still uncommitted. The exact planned command was rerun against the committed revision and passed, including `state_field_census`.

## User Setup Required

None. No external service or manual setup is required.

## Next Plan Readiness

Plan 26-01 is complete. PPU-03 remains pending because this is the first slice of the seven-plan Phase 26 route. Plan 26-02 is the next runnable plan; do not infer full phase completion from this tracer. No owner gameplay check was needed.

---
*Phase: GB-26-fetch-latched-dmg-pixels*
*Completed: 2026-12-04*

## Self-Check: PASSED

- Summary file exists.
- Task commits `7e255ed2`, `06d61007`, and `c7999ac7` are ancestors of the recorded plan head.
