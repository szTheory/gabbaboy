---
phase: "28"
slug: "continuation-performance-and-scope-qualification"
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-12-05"
---

# Phase 28 — Validation Strategy

> Validation contract for continuation, CGB regression, measured cost, and evidence limits. Plan 28-01's focused continuation, omission, codec, and pin checks passed. The protected four-path D-321 bootstrap and candidate policy checks passed. The single manual preflight run succeeded, but its authenticated log readback failed terminally; the integrated suite and cost qualification were not started.

## Test Infrastructure

| Property | Value |
|---|---|
| **Framework** | Existing C17 test programs, CMake/CTest, Python standard library, and the existing Linux Valgrind route |
| **Config file** | `CMakePresets.json`, `tests/CMakeLists.txt`, `tests/expected-tests.txt`, `.github/workflows/ci.yml` |
| **Quick run command** | `python3 -I tests/scripts/run-ppu-qualification.py --self-test && python3 -I tests/scripts/verify-ppu-qualification.py --self-test` |
| **Full suite command** | `python3 -I tests/scripts/run-ppu-qualification.py --run-suite --rev "$(git rev-parse HEAD)" --artifact-dir build/phase28/qualification` |
| **Estimated runtime** | The manual preflight job is capped at 15 minutes. Final native and performance jobs retain 60- and 40-minute caps. Cachegrind keeps its 600-second ceiling. D-321 uses the existing helpers CTest's 180-second cap and the existing deadlines for the other policy checks. |

## Sampling Rate

- After each implementation task commit, run that task's `<automated>` command and record the exact revision in its summary.
- After each wave, run the affected continuation, CGB, workload, or report controls from the owning plans. Keep immutable `--rev` checks in a task that runs after the commit containing the inputs it reads.
- Before updating the existing bootstrap PR, configure on its exact committed four-file projection and run the existing policy CTests, including the fresh helpers completion check. Review the immutable source commit and digest, the covered AST delta and all 16 new helper IDs. Confirm the source commit will remain reachable through the protected merge. Read back its ancestry, digest and all four accepted blobs on main before preparing the candidate.
- After the protected bootstrap merge, repeat the focused policy checks on the committed Phase 28 candidate, with its exact reachable policy pin where the source differs. Dispatch the isolated no-test `workflow_dispatch` preflight once after its independent review passes. Run the complete integrated suite and actual Linux cost collection only at the same frozen SHA and after authenticated preflight run, job, log, and artifact readbacks pass.
- Before phase verification, validate the final qualification receipt and generate/check the shared automated UAT closure. No human gameplay, hardware, or perceptual checkpoint is expected.
- **Maximum feedback latency:** 600 seconds for the bounded final process tree; newly registered individual CTests are limited to 60 seconds.

## Per-Task Verification Map

| Task | Wave | Requirement | Threat ref | Secure / observable behavior | Automated command | File status | Result |
|---|---:|---|---|---|---|---|---|
| 28-01 Task 1 | 1 | PPU-07 | T-28-01, T-28-02 | A public-load-seeded DMG window-restart cut saves and resumes with the same future observations. | `cmake --preset phase1 && cmake --build --preset phase1 --target test_state_fork && build/tests/test_state_fork generated_fields dmg_window_restart dmg --budget 1000000` | Restart cut and witness committed | pass |
| 28-01 Task 2 | 1 | PPU-07 | T-28-01, T-28-02 | Omitted fields, hostile state, stale source, and incompatible state fail before receiver mutation; 2/2 remains unchanged. | See exact state-fork, omission, codec, and pin commands in `28-01-PLAN.md` Task 2. | Restart controls and Phase 28 source pin committed | pass |
| 28-02 Task 1 | 1 | PPU-08 | T-28-03, T-28-04 | The pinned pre-change source produces the complete native normal/double-speed and DMG-compatibility snapshot; local controls reject incomplete or mutated evidence. | `python3 -I tests/scripts/verify-cgb-ppu-boundary.py --capture-base --base cd722b8e9b8fccdef1e4e196f0ceef12b020abbd --output tests/data/cgb-ppu-baseline.json && python3 -I tests/scripts/verify-cgb-ppu-boundary.py --self-test` | New harness, baseline, checker pending | pending |
| 28-02 Task 2 | 1 | PPU-08 | T-28-03, T-28-04 | Native CGB and DMG compatibility candidate paths keep the pinned software observations across applicable speed/state cases. | See CGB boundary and regression CTest command in `28-02-PLAN.md` Task 2. | New CTests pending; existing regression tests present | pending |
| 28-02 Task 3 | 1 | PPU-08 | T-28-03, T-28-04 | The immutable comparison reads the committed candidate and frozen baseline only after all checker inputs are committed. | `python3 -I tests/scripts/verify-cgb-ppu-boundary.py --check --rev "$(git rev-parse HEAD)" --test-exe build/tests/test_cgb_ppu_boundary` | New checker and baseline pending | pending |
| 28-03 Task 1 | 2 | PPU-09 | T-28-05, T-28-06 | The fixed guest produces independently expected BG/window/object pixels, active frames, exact work, and timing rows. | `cmake --preset phase1 && cmake --build --preset phase1 --target measure_ppu && build/tests/measure_ppu --validate` | New harness and authored workload pending | pending |
| 28-03 Task 2 | 2 | PPU-09 | T-28-05, T-28-06 | Vacuous layers, early stop, wrong digest/work, and changed workload identity fail with a passing unchanged twin. | See `ppu_cost_workload` and `ppu_cost_workload_controls` CTest command in `28-03-PLAN.md` Task 2. | New CTests pending | pending |
| 28-04 Task 1 | 3 | PPU-09 | T-28-07, T-28-08, T-28-09 | Receipt collection rejects synthetic, partial, stale, wrong-source/work/output, and uncapped-process evidence. | `bash tests/scripts/run-ppu-cost.sh --self-test-driver && python3 -I tests/scripts/verify-ppu-cost.py --self-test-receipt` | New collector/checker pending | pending |
| 28-04 Task 2 | 3 | PPU-09 | T-28-07, T-28-08, T-28-SC | CI wiring preserves the existing gate, aggregate required checks, artifact retention, and timeout policy. | `python3 -I tests/scripts/verify-ppu-cost.py --self-test-receipt && bash tests/scripts/run-ppu-cost.sh --self-test-driver` | Workflow/policy updates pending | pending |
| 28-04 Task 3 | 3 | PPU-09 | T-28-07, T-28-SC | The committed Linux workflow is checked immutably after the deliverable commit. | `python3 -I tests/scripts/verify-ppu-cost.py --check-ci --rev "$(git rev-parse HEAD)"` | New checker pending | pending |
| 28-05 Task 1 | 4 | PPU-10 | T-28-10, T-28-11, T-28-12 | The local checker controls reject false report mutations; immutable report checking waits until the report inputs are committed. | `python3 -I tests/scripts/verify-ppu-qualification.py --self-test` | New report/checker pending | pending |
| 28-05 Task 2 | 4 | PPU-10 | T-28-10, T-28-11, T-28-12 | Current support wording preserves all historical failures, exclusions, v0.4 gaps, and software-only limits. | `python3 -I tests/scripts/verify-ppu-qualification.py --self-test` | Support/report edits pending | pending |
| 28-05 Task 3 | 4 | PPU-10 | T-28-10, T-28-11, T-28-12 | Immutable report and support checks read the commit containing the new text and checker inputs. | `python3 -I tests/scripts/verify-ppu-qualification.py --check-contract --rev "$(git rev-parse HEAD)" && python3 -I tests/scripts/verify-support-ledger.py --check-ppu-unreleased --rev "$(git rev-parse HEAD)"` | New checker/support mode pending | pending |
| 28-06 Task 1 | 5 | PPU-07–10 | T-28-13, T-28-14 | Positive and negative controls prove the final collector refuses stale or forged evidence without launching the full suite or profiler. | `python3 -I tests/scripts/run-ppu-qualification.py --self-test && python3 -I tests/scripts/verify-ppu-qualification.py --self-test` | Completed collector/checker and source-bound inputs | pass |
| 28-06 Task 2 | 5 | PPU-07–10 | T-28-13, T-28-14, T-28-23 | Evidence-backed corrections to the other recorded failure groups, focused controls, independent review, and immutable report check pass; the omission invariant remains unchanged. | See the focused commands and exact revisions recorded in `28-06-REVIEW.md`; do not replay the D-310 reproduction or D-312/D-313 diagnostics. | Completed corrections and review; hosted qualification remains pending | pass |
| 28-06 Task 3 — protected bootstrap | 6 | PPU-07–10 | T-28-26 | PR #163's exact four paths passed the existing workflow, timeout and coverage gates. The policy-source commit remains reachable after protected merge and the fresh helpers result contains the original ID set plus one positive and 15 negatives. The D-322 failed-job retry passed and all three strict contexts passed before normal merge. | Configure on the exact committed revision with `cmake --preset phase1 -B "$POLICY_BUILD"`, then select `workflow_policy_check`, `workflow_policy_group_helpers`, `workflow_policy_coverage` and `workflow_policy_coverage_controls` as in Plan 28-06 Task 3. Verify protected checks and merged-main source ancestry/digest. | PR #163 merged at `b7f73d261591b33c91878d5cb7a7e1ca7b58992c`; post-merge source and workflow readback passed | pass |
| 28-06 Task 3 — D-324 policy reconciliation | 6 | PPU-07–10 | T-28-26–29 | The obsolete push-only guard is removed, D-321's manual guard and all 16 registered IDs remain, and the dynamic CI overlap control rejects the current selector with the intended policy code. | Fresh `phase1` CMake configure and exact four-test CTest slice: `workflow_policy_check`, `workflow_policy_group_helpers`, `workflow_policy_coverage`, and `workflow_policy_coverage_controls`. | Source pin `81acc5f11c115e399c1c507a199aa11357d11b58` with digest `325b1ec50002c75dbbb6b0c4c8daf3bf4d11ac1a55cee7bfe8d891a868a7e579`; all four CTests passed | pass |
| 28-06 Task 3 — API response bound control | 6 | PPU-07–10 | T-28-26–29 | The runner's actual authenticated API byte cap is applied by the caller, and the oversized-response control reaches the size refusal instead of parsing a truncated/uncapped body. | Configured Python 3.14 isolated `test_github_api_transport_is_bounded_and_omits_cli_diagnostics`, then `tests/scripts/run-ppu-qualification.py --self-test`. | Isolated control passed; all 22 runner controls passed on candidate `6eb9ee4`; the four policy CTests and recovery-key check also passed on that exact SHA. | pass |
| 28-06 Task 3 — preflight | 6 | PPU-07–10 | T-28-24, T-28-26–29 | One manual-only no-test `workflow_dispatch` returns the reviewed candidate SHA, one job, accessible logs and the expected run-bound artifact. The first missing or ambiguous binding stops the route. | `python3.14 -I tests/scripts/verify-ppu-qualification.py --self-test-preflight` and the one authenticated `--check-preflight` readback in Plan 28-06 Task 3. | Run `47983065165` attempt 1 and its sole job succeeded at candidate `6eb9ee4`; artifact bytes matched authenticated metadata, but the one log read failed and `terminal.json` was written. No receipt; no retry. | terminal |
| 28-06 Task 3 — qualification | 6 | PPU-07–10 | T-28-13, T-28-14, T-28-15 | The identical frozen head passes the complete configured CTest inventory and actual Linux legacy/supplemental cost checks; exact receipt and automated closure validate independently. | Run the `--assemble`, `--check-final`, and shared `verify-uat-closure.py` commands in `28-06-PLAN.md` Task 3 only after the full preflight receipt passes. | Not run: the D-319 preflight stopped terminally before any qualification push; the one conditional attempt remains unusable under this scope. | blocked |

## Wave 0 Requirements

- Existing C17/CMake/CTest/Python infrastructure is sufficient; no framework, dependency, external fixture, or ROM is added.
- Plan 28-01 Task 1 leads with the missing natural DMG restart witness, then expands the public-load/fork and omission controls.
- The new CGB snapshot, PPU workload, cost receipt, and qualification report each have a positive path and a meaningful negative control in their owning plan.
- Every new CTest is registered in `tests/CMakeLists.txt` and `tests/expected-tests.txt`; command-level immutable checks run only after the source commit they inspect.

## Manual-Only Verifications

All Phase 28 behavior is machine-observable. No gameplay, hardware, screenshot, or perceptual check is required.

## Validation Sign-Off

- [ ] Each task has an automated positive and causal-negative check or a named Wave 0 dependency.
- [ ] New CTests have explicit timeouts and exact inventory entries.
- [ ] Immutable checks point at a committed revision containing their deliverables.
- [ ] The protected D-321/D-322 bootstrap has the exact four-path diff, reachable reviewed policy pin, fresh workflow-policy and helpers/coverage results, the one authorized same-head failed-jobs rerun passed, and fresh required checks and protected merge evidence. (The protected handoff and final candidate policy checks are complete; the suite and cost gates remain blocked by the terminal preflight result.)
- [ ] Complete configured suite and actual cost receipts pass at the exact final Phase 28 head after the single manual preflight.
- [ ] The protected product handoff preserves the measured source and any Phase 28 successor policy pin remains reachable at its reviewed digest.
- [ ] Final receipt and shared automated UAT closure pass.
- [ ] No unsupported ROM, hardware, gameplay, or broad compatibility claim is introduced.
- [ ] `nyquist_compliant: true` is set only after the validation and final-head gates complete.

**Approval:** Pending Phase 28 implementation and exact-final-head evidence.
