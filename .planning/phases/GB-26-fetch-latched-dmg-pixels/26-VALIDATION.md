---
phase: "26"
slug: "fetch-latched-dmg-pixels"
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-12-04"
---

# Phase 26 — Validation Strategy

All rows are planned and pending. No new behavior/test is claimed to exist or pass. Source authority is 26-CONTEXT.md; see 26-SOURCE-AUDIT.md for complete source mapping.

## Infrastructure and sampling

Existing C17 assertion executables, CMake/CTest and Python standard-library immutable checkers are sufficient. No dependency, fixture, hardware/image oracle or owner gameplay check is required. Configure/build task commands are in each plan; commands below select the exact intended controls after implementation.

- Expectations are committed before renderer edits in the leading tracer and every behavior expansion.
- After each task, run its full focused build/verify command with its causal negative controls at the committed implementation revision. Each runnable automated command has an immediately following fails_when description in its plan.
- After each wave, rerun the affected focused controls; measure actual feedback latency on the first run. No duration has been measured or promised in planning.
- Before phase verification, run 26-07 Task 3's complete focused regression/evidence command. Ordinary configured tests, CI, review and protected merge remain separate required workflow gates. Phase 28 retains final integrated qualification.
- Source-copy mutants require baseline success, exact unique anchors and intended semantic assertion failure. Timeout/crash/setup error is failure, never a semantic kill. Keep each newly registered CTest at most 60 seconds; use bounded shards where required.

## Per-task verification map

| Task | Wave | Requirement | Threat ref | Secure / observable behavior | Exact focused command | Exists? | Causal negative controls | Status |
|------|------|-------------|------------|------------------------------|-----------------------|---------|--------------------------|--------|
| 26-01.1 | 1 | PPU-03 | T-26-01/T-26-02 | Fetch/state tracer and old-version pre-apply refusal | `build/tests/test_ppu ppu_fetch_tracer && build/tests/test_state_codec state_fetch_tracer` | New scene/codec cases pending | Post-read backing change; CRC-correct hostile latch; 1/1,1/2,2/1 unchanged-target refusal | pending |
| 26-01.2 | 1 | PPU-03 | T-26-03 | Exact descriptor/docs/override contract | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_format_contract|state_field_census|state_field_census_controls)$'` | Existing registrations; extended assertions pending | Omitted/reordered/misdomained new field and override leakage | pending |
| 26-02.1 | 2 | PPU-03 | T-26-06 | Causal map/planes/registers/palette and guest bus isolation | `build/tests/test_ppu ppu_fetch_map && build/tests/test_ppu ppu_fetch_planes && build/tests/test_ppu ppu_fetch_registers && build/tests/test_ppu ppu_fetch_palette` | New cases pending | Distinct before/after each capture and guest-blocked versus private injection | pending |
| 26-02.2 | 2 | PPU-03 | T-26-04/T-26-05 | Independent records and compiled semantic kills | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^ppu_fetch_(controls|mutant_controls)$'` | New registrations pending | Late map/plane reread; merged planes; forged trace plus wrong pixels; missing/duplicate samples | pending |
| 26-03.1 | 3 | PPU-03 | T-26-07/T-26-08 | All eight startup values and partition state | `build/tests/test_ppu ppu_fetch_startup && build/tests/test_ppu ppu_fetch_partition && build/tests/test_state_codec state_fetch_tracer` | New/extended cases pending | Wrong source column/double scroll; strict before/after startup capture | pending |
| 26-03.2 | 3 | PPU-03 | T-26-09 | Independent timing and owned regression | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^ppu_fetch_(startup|partition|controls|mutant_controls)$'` | New registrations pending | Constant startup, hidden discard, repeated SCX, premature capture | pending |
| 26-04.1 | 4 | PPU-03 | T-26-10/T-26-11 | Retained current window map/data and restore | `build/tests/test_ppu ppu_fetch_window && build/tests/test_ppu frame_composition_window && build/tests/test_state_codec state_fetch_tracer` | New/extended cases pending | Strict before/after source/map/plane changes and invalid source relations | pending |
| 26-04.2 | 4 | PPU-03 | T-26-10 | Window source ownership mutants | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_fetch_window|ppu_fetch_controls|ppu_fetch_mutant_controls|frame_composition_window|ppu_owned_pixel_controls)$'` | New/extended registrations pending | Output-time live window substitution and stale cursor | pending |
| 26-05.1 | 5 | PPU-03 | T-26-12/T-26-13/T-26-14 | Bounded FIFO, lifecycle, isolation and hostile restore | `build/tests/test_ppu ppu_fetch_fifo && build/tests/test_ppu ppu_fetch_isolation && build/tests/test_ppu ppu_fetch_lifecycle && build/tests/test_state_codec state_semantic_bounds` | New/extended cases pending | Full/wrapped/empty/pending ring, wrong-profile domains, bad stage/address/cursor with unchanged target | pending |
| 26-05.2 | 5 | PPU-03 | T-26-12/T-26-13 | Instance/progress/lifecycle semantic kills | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_fetch_fifo|ppu_fetch_isolation|ppu_fetch_lifecycle|ppu_fetch_controls|ppu_fetch_mutant_controls|state_identity|state_semantic_bounds|state_canonical)$'` | New/extended registrations pending | Shared latch, advance on blocked push, dropped enqueue, stale initialization | pending |
| 26-06.1 | 6 | PPU-03 | T-26-15 | Exact reachable public-restore cuts | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_fetch_forks|state_slice_invariance|state_fork_inventory_controls)$'` | New focused fork registration pending | Missing/wrong cut predicate, absent witness and varied split comparisons | pending |
| 26-06.2 | 6 | PPU-03 | T-26-15/T-26-16 | Every new field omission matters | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_fetch_forks|state_fetch_omission_controls|state_fork_inventory_controls)$'` | New focused omission registration pending | Each exact field omitted; duplicate/missing records; unarmed/setup-only false kills | pending |
| 26-07.1 | 7 | PPU-03 | T-26-17/T-26-18 | Exact-base coupled tokens/pins/current evidence | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_pin_planning|state_portable_pins|state_pin_controls|state_identity|state_fetch_tracer)$'` | Existing registrations; new disposition/checks pending | Wrong base/digests/1-2/2-1, missing/duplicate disposition, stale/future/unrelated evidence | pending |
| 26-07.2 | 7 | PPU-03 | T-26-19 | Bounded honest evidence and hygiene modes | `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-fetch-evidence && python3 -I tests/scripts/verify-no-phase-paths.py --self-test && python3 -I tests/scripts/verify-planning-labels.py --self-test` | New mode pending; existing hygiene controls | Missing family, relabeled model, forged old ROM pass and rebound revision | pending |
| 26-07.3 | 7 | PPU-03 | T-26-19 | Focused evidence handoff | `python3 -I tests/scripts/verify-ppu-fixtures.py --check-fetch-evidence --rev "$(git rev-parse HEAD)"` | New evidence/check mode pending | Actual evidence plus checker mutations; full focused command in 26-07 Task 3 | pending |

## Wave 0 and feedback

26-01 Task 1 first authors/commits expected pixels and stage times and introduces executable ppu_fetch_tracer/state_fetch_tracer controls before rendering changes. Task 2 registers them and updates the coupled census/mutation contract. Later plans extend the same infrastructure. No separate unowned Wave 0 task or framework install is needed. Keep wave_0_complete false until executed.

The exact state-pin base for this phase is `cd722b8e9b8fccdef1e4e196f0ceef12b020abbd`; use the explicit configure setting in 26-07. Earlier 1/1 pin checks are deliberately a downstream acceptance gate until the completed 26-06 continuation summary can bind the single authorized disposition. They may not be suppressed at phase qualification.

## Unresolved assumptions and claim limits

The spec-less idempotency and concurrency probes remain unresolved. Planned repeat/split and interleaved-machine controls offer evidence for review; planning does not close them or authorize simultaneous calls on one instance. The two descriptor-less transparency prohibitions in 26-01 remain flagged-unverified with no invented check descriptor.

The DMG-CPU-B netlist/simulation model is declared software guidance. Stable fine-scroll first-output expectations are dots 8+N and half-dots 16+2N after the AVAP-aligned origin, with source column N. Exact same-callback bus collisions are unclaimed. Detailed window/object restart/stalls and Phase 28 final qualification are excluded. Four historical Mooneye timing outcomes and five excluded image cases remain truthful and unreplayed.

## Sign-off

- [ ] All planned controls implemented and executed with negative controls.
- [ ] Every new descriptor has domains, meaningful witness and omission discrepancy.
- [ ] Actual focused latency recorded.
- [ ] Exact-base disposition/current evidence and historical evidence checks pass.
- [ ] Required ordinary/CI/review/protected-merge gates completed by orchestrator.
- [ ] No task-owned processes or obsolete scratch remain.
- [ ] nyquist_compliant updated only from actual validation.
