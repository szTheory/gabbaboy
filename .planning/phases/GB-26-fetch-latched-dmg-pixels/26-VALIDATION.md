---
phase: "26"
slug: "fetch-latched-dmg-pixels"
status: validated
nyquist_compliant: true
wave_0_complete: true
created: "2026-12-04"
---

# Phase 26 — Validation Strategy

Plans 26-01 through 26-07 have complete summaries with passing coverage. The orchestrator ran `ctest --test-dir <isolated CTest root> --output-on-failure --no-tests=error -R '^ppu_'`: all 33 tests passed in 65.73 seconds, including `ppu_fetch_mutant_controls` in 6.34 seconds. That registered test reads immutable source `7ea94deb1ed6cee8be392bf2d927a27f1db31961`; its implementation, test, and checker inputs are byte-identical to current HEAD `097e30e600846871299d2d3ea7366a8e0d1f1108`. This report is software-contract evidence; Phase 26 sign-off and PPU-03 remain pending until the other orchestrator-owned gates complete. Source authority is 26-CONTEXT.md; see 26-SOURCE-AUDIT.md for complete source mapping.

## Infrastructure and sampling

Existing C17 assertion executables, CMake/CTest and Python standard-library immutable checkers are sufficient. No dependency, fixture, hardware/image oracle or owner gameplay check is required. Configure/build task commands are in each plan; commands below select the exact intended controls after implementation.

- Expectations are committed before renderer edits in the leading tracer and every behavior expansion.
- After each task, run its full focused build/verify command with its causal negative controls at the committed implementation revision. Each runnable automated command has an immediately following fails_when description in its plan.
- After each wave, rerun the affected focused controls and record the measured feedback latency. Final Plan 26-07 measurements and results are listed below; earlier plan summaries retain their own run evidence.
- Plan 26-07 Task 3's complete focused regression/evidence command passed on committed source. Ordinary configured tests, CI, review and protected merge remain separate required workflow gates. Phase 28 retains final integrated qualification.
- Source-copy mutants require baseline success, exact unique anchors and intended semantic assertion failure. Timeout/crash/setup error is failure, never a semantic kill. Keep each newly registered CTest at most 60 seconds; use bounded shards where required.

## Per-task verification map

| Task | Wave | Requirement | Threat ref | Secure / observable behavior | Exact focused command | Evidence present | Causal negative controls | Status |
|------|------|-------------|------------|------------------------------|-----------------------|---------|--------------------------|--------|
| 26-01.1 | 1 | PPU-03 | T-26-01/T-26-02 | Fetch/state tracer and old-version pre-apply refusal | `build/tests/test_ppu ppu_fetch_tracer && build/tests/test_state_codec state_fetch_tracer` | Complete; 26-01 summary | Post-read backing change; CRC-correct hostile latch; 1/1,1/2,2/1 unchanged-target refusal | pass |
| 26-01.2 | 1 | PPU-03 | T-26-03 | Exact descriptor/docs/override contract | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_format_contract|state_field_census|state_field_census_controls)$'` | Complete; 26-01 summary | Omitted/reordered/misdomained new field and override leakage | pass |
| 26-02.1 | 2 | PPU-03 | T-26-06 | Causal map/planes/registers/palette and guest bus isolation | `build/tests/test_ppu ppu_fetch_map && build/tests/test_ppu ppu_fetch_planes && build/tests/test_ppu ppu_fetch_registers && build/tests/test_ppu ppu_fetch_palette` | Complete; 26-02 summary | Distinct before/after each capture and guest-blocked versus private injection | pass |
| 26-02.2 | 2 | PPU-03 | T-26-04/T-26-05 | Independent records and compiled semantic kills | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^ppu_fetch_(controls|mutant_controls)$'` | Complete; 26-02 summary | Late map/plane reread; merged planes; forged trace plus wrong pixels; missing/duplicate samples | pass |
| 26-03.1 | 3 | PPU-03 | T-26-07/T-26-08 | All eight startup values and partition state | `build/tests/test_ppu ppu_fetch_startup && build/tests/test_ppu ppu_fetch_partition && build/tests/test_state_codec state_fetch_tracer` | Complete; 26-03 summary | Wrong source column/double scroll; strict before/after startup capture | pass |
| 26-03.2 | 3 | PPU-03 | T-26-09 | Independent timing and owned regression | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^ppu_fetch_(startup|partition|controls|mutant_controls)$'` | Complete; 26-03 summary | Constant startup, hidden discard, repeated SCX, premature capture | pass |
| 26-04.1 | 4 | PPU-03 | T-26-10/T-26-11 | Retained current window map/data and restore | `build/tests/test_ppu ppu_fetch_window && build/tests/test_ppu frame_composition_window && build/tests/test_state_codec state_fetch_tracer` | Complete; 26-04 summary | Strict before/after source/map/plane changes and invalid source relations | pass |
| 26-04.2 | 4 | PPU-03 | T-26-10 | Window source ownership mutants and owned boundary controls | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_fetch_window|ppu_fetch_controls|ppu_fetch_mutant_controls|frame_composition_window|ppu_owned_pixel_controls|ppu_owned_boundary_controls)$'` | Complete; 26-04 summary; all six selected CTests passed | Output-time live window substitution, stale cursor, and boundary timing regressions | pass |
| 26-05.1 | 5 | PPU-03 | T-26-12/T-26-13/T-26-14 | Bounded FIFO, lifecycle, isolation and hostile restore | `build/tests/test_ppu ppu_fetch_fifo && build/tests/test_ppu ppu_fetch_isolation && build/tests/test_ppu ppu_fetch_lifecycle && build/tests/test_state_codec state_semantic_bounds` | Complete; 26-05 summary | Full/wrapped/empty/pending ring, wrong-profile domains, bad stage/address/cursor with unchanged target | pass |
| 26-05.2 | 5 | PPU-03 | T-26-12/T-26-13 | Instance/progress/lifecycle semantic kills | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_fetch_fifo|ppu_fetch_isolation|ppu_fetch_lifecycle|ppu_fetch_controls|ppu_fetch_mutant_controls|state_identity|state_semantic_bounds|state_canonical)$'` | Complete; 26-05 summary; focused phase-gate selection passed 33/33, including `ppu_fetch_mutant_controls` at pinned source `7ea94deb1ed6cee8be392bf2d927a27f1db31961` | Shared-latch mutant must fail at the machine-A pixel assertion; advance on blocked push, dropped enqueue, stale initialization | pass |
| 26-06.1 | 6 | PPU-03 | T-26-15 | Exact reachable public-restore cuts | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_fetch_forks|state_slice_invariance|state_fork_inventory_controls)$'` | Complete; 26-06 summary | Missing/wrong cut predicate, absent witness and varied split comparisons | pass |
| 26-06.2 | 6 | PPU-03 | T-26-15/T-26-16 | Every new field omission matters | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_fetch_forks|state_fetch_omission_controls|state_fork_inventory_controls)$'` | Complete; 26-06 summary | Each exact field omitted; duplicate/missing records; unarmed/setup-only false kills | pass |
| 26-07.1 | 7 | PPU-03 | T-26-17/T-26-18 | Exact-base coupled tokens/pins/current evidence | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_pin_planning|state_portable_pins|state_pin_controls|state_identity|state_fetch_tracer)$'` | Complete; committed final source | Wrong base/digests/1-2/2-1, missing/duplicate disposition, stale/future/unrelated evidence | pass |
| 26-07.2 | 7 | PPU-03 | T-26-19 | Bounded honest evidence and hygiene modes | `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-fetch-evidence && python3 -I tests/scripts/verify-no-phase-paths.py --self-test && python3 -I tests/scripts/verify-planning-labels.py --self-test` | Complete; committed final source | Missing family, relabeled model, forged old ROM pass and rebound revision | pass |
| 26-07.3 | 7 | PPU-03 | T-26-19 | Focused evidence handoff | `python3 -I tests/scripts/verify-ppu-fixtures.py --check-fetch-evidence --rev "$(git rev-parse HEAD)"` | Complete; evidence bound to 5ee9f896 | Actual evidence plus checker mutations; full focused command in 26-07 Task 3 | pass |

## Wave 0 and feedback

26-01 Task 1 first committed expected pixels and stage times and introduced executable ppu_fetch_tracer/state_fetch_tracer controls before rendering changes. Task 2 registered them and updated the coupled census/mutation contract. Later plans extended the same infrastructure. No separate unowned Wave 0 task or framework install was needed. Wave 0 is complete.

The exact state-pin base for this phase is `cd722b8e9b8fccdef1e4e196f0ceef12b020abbd`. Plan 26-07 accepts exactly one 1/1 to 2/2 disposition bound to the completed 26-06 continuation summary and selected 2/2 source; these facts pass the pin and evidence controls.

Plan 26-07 resolved the current-head boundary mismatch with a narrow checker exception: `src/core/gabbaboy.c` and `src/core/gabbaboy_test.h` are accepted only when their exact blobs match immutable source commit `459c953c05a64096735bc727d8fb3609cd18fa80`. Every other Phase 25 boundary path remains byte-identical, and negative controls reject a different blob or any unlisted core path. The current Phase 26 boundary check passes under that exact rule. Separately, a detached Phase 25 snapshot at `593dea8b9b380f13fc6c59e32c5758b94a1daf30` passes the original strict Phase 25 boundary check. This does not claim Phase 26 core matches Phase 25.

Measured feedback from committed-source checks: the Phase 26 PPU gate selection completed 33/33 in 65.73 seconds, with the shared-latch mutant control taking 6.34 seconds. Plan 26-07 Task 2's focused CTest selection completed in 11.28 seconds; Task 3's focused regression selection completed in 29.62 seconds; the registered boundary controls completed in 0.71 seconds. The final Task 3 command passed all 37 selected CTests, current fetch evidence, the preserved Phase 25 corpus report (four historical cases, 0/4 passes), and the bounded current Phase 26 boundary check.

## Unresolved assumptions and claim limits

The spec-less idempotency and same-instance concurrency probes remain unresolved; repeat/split and interleaved-machine controls do not close or authorize them. The two descriptor-less transparency prohibitions in 26-01 remain flagged-unverified with no invented check descriptor. These explicit limits were preserved by the evidence contract; they are not reported as passed test coverage.

The DMG-CPU-B netlist/simulation model is declared software guidance. Stable fine-scroll first-output expectations are dots 8+N and half-dots 16+2N after the AVAP-aligned origin, with source column N. Exact same-callback bus collisions are unclaimed. Detailed window/object restart/stalls and Phase 28 final qualification are excluded. Four historical Mooneye timing outcomes and five excluded image cases remain truthful and unreplayed.

## Sign-off

- [x] All planned controls implemented and executed with negative controls.
- [x] Every new descriptor has domains, meaningful witness and omission discrepancy.
- [x] Actual focused latency recorded; the 33-test PPU selection took 65.73 seconds.
- [x] Exact-base disposition/current evidence and historical evidence checks pass.
- [ ] Required ordinary/CI/review/protected-merge gates completed by orchestrator.
- [x] No task-owned processes or obsolete scratch remain.
- [x] nyquist_compliant updated from the completed coverage audit and passing fresh negative control.

## Validation Audit 2026-12-05

| Metric | Count |
|---|---|
| Gaps found | 0 |
| Resolved | 0 |
| Escalated | 0 |
