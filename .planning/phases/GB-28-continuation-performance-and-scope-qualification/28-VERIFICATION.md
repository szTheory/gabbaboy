---
phase: GB-28-continuation-performance-and-scope-qualification
verified: 2026-12-06T19:11:22Z
status: gaps_found
score: 2/8 must-haves verified
covered_files:
  - .github/ci-timeouts.json
  - .github/scripts/verify-workflow-policy.py
  - .github/workflows/ci.yml
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-01-PLAN.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-01-SUMMARY.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-02-PLAN.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-02-SUMMARY.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-03-PLAN.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-03-SUMMARY.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-04-PLAN.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-04-SUMMARY.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-05-PLAN.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-05-SUMMARY.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md
  - build/phase28/qualification-preflight-stop.json
  - build/phase28/qualification/qualification-check.log
  - build/phase28/qualification/suite-inventory.json
  - build/phase28/qualification/suite-receipt.json
  - build/phase28/qualification/suite.log
  - docs/ppu-corpus.md
  - docs/support/unreleased.md
  - tests/CMakeLists.txt
  - tests/data/cgb-ppu-baseline.json
  - tests/data/ppu-cost-workload.json
  - tests/data/state-compatibility.json
  - tests/data/state-forks.json
  - tests/expected-tests.txt
  - tests/measure_ppu.c
  - tests/scripts/run-ppu-cost.sh
  - tests/scripts/run-ppu-qualification.py
  - tests/scripts/verify-cgb-ppu-boundary.py
  - tests/scripts/verify-ppu-cost.py
  - tests/scripts/verify-ppu-qualification.py
  - tests/scripts/verify-state-forks.py
  - tests/scripts/verify-state-pins.py
  - tests/scripts/verify-support-ledger.py
  - tests/test_cgb_ppu_boundary.c
  - tests/test_state_codec.c
  - tests/test_state_fork.c
covered_digest: "v4:sha256:3292775db6d466f54c6f2c1c9a402308ee1365e6662244e7ed51f30b0a1ebe0f"
behavior_unverified: 0
overrides_applied: 0
gaps:
  - truth: "The complete integrated Phase 28 suite passes at the exact final qualification commit."
    status: failed
    reason: "The retained CTest run timed out under the 600-second deadline after 1,165/2,000 results, with 25 actual failed rows and 21 dependency-skipped rows. The receipt is failed and has no complete JUnit report."
    artifacts:
      - path: build/phase28/qualification/suite-receipt.json
        issue: "status=failed, suite exit_status=124, timed_out=true, and error=CTest JUnit report is malformed; cleanup_status=true."
      - path: build/phase28/qualification/suite.log
        issue: "The last observed progress is 1165/2000. It contains 25 ***Failed rows and 21 ***Not Run dependency rows."
      - path: build/phase28/qualification/suite-inventory.json
        issue: "It enumerates the 2,000-test configured inventory; the remaining rows have no observed result."
    missing:
      - "A complete successful exact-head integrated suite result and valid complete JUnit report."
  - truth: "The final DMG continuation matrix demonstrates all declared cuts and refusal controls at the frozen head."
    status: failed
    reason: "Two state_fork_matrix shards failed on generated DMG cut cases. The log records a boundary-predicate failure for dmg_fetch_wrapped_ring and refusal of the public-state seed for dmg_fetch_seeded_push. Their underlying causes are unclassified; these observations do not by themselves establish a core defect."
    artifacts:
      - path: build/phase28/qualification/suite.log
        issue: "Rows 8/2000 and 9/2000 fail as state_fork_matrix_shard_5 and state_fork_matrix_shard_7. Sixteen dependent fork-matrix/mutant rows plus the matrix/census controls were skipped after dependency failures."
      - path: tests/test_state_fork.c
        issue: "The final matrix includes cuts whose observed boundary/seed setup did not satisfy the generated case contracts."
      - path: tests/data/state-forks.json
        issue: "Two declared generated cut cases are implicated by the retained failure diagnostics."
    missing:
      - "A passing final-head matrix for the declared background-fetch, FIFO-PUSH, window-restart, and object-fetch cuts."
  - truth: "The fixed DMG workload and measured legacy/supplemental cost evidence qualify at the final head."
    status: failed
    reason: "The workload checker rejects a source identity for tests/CMakeLists.txt, and its control suite's receipt self-test fails on the same source-identity check. No real Cachegrind run or final-head cost receipt exists."
    artifacts:
      - path: build/phase28/qualification/suite.log
        issue: "ppu_cost_workload fails with source-identity: source blob changed: tests/CMakeLists.txt; ppu_cost_workload_controls has one failing receipt self-test with the same diagnostic."
      - path: tests/scripts/verify-ppu-cost.py
        issue: "The final-head workload/receipt checks are registered but their observed CTest results are not passing."
      - path: build/phase28/qualification
        issue: "No exact-head legacy Cachegrind receipt, supplemental Cachegrind receipt, or raw Ir output is present."
    missing:
      - "A passing final-head workload contract and real exact-head legacy and supplemental Cachegrind receipts with raw evidence."
  - truth: "The published support evidence passes its current corpus/documentation contracts and preserves all required scope limits."
    status: failed
    reason: "The contract-only qualification check passes and correctly reports final=not-qualified, but three separate documentation controls fail. The observed controls report a PPU-04 status conflict and missing evidence-class/reproduction/limitation text. The cause of each mismatch is not inferred here."
    artifacts:
      - path: build/phase28/qualification/suite.log
        issue: "ppu_object_evidence_controls rejects that Phase 27 PPU-04 was completed or rewritten; ppu_protocol_evidence_controls and ppu_protocol_baseline_evidence_controls report missing documentation evidence."
      - path: docs/ppu-corpus.md
        issue: "The retained no-phase-path control also reports a literal live phases-directory path at line 39."
      - path: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md
        issue: "The source-bound contract-only check passes, but this does not replace the failing documentation controls or the missing final receipt."
    missing:
      - "A passing exact-head support/evidence contract while retaining the historical outcomes, accepted gaps, unreplayed Acid2 disposition, and software-only limits."
  - truth: "Final continuation, CGB, legacy cost, and supplemental cost receipts are assembled and bound to the same final report/source revision."
    status: failed
    reason: "The suite receipt records only the failed partial test run. No final receipt assembly or downloaded exact-head CI performance artifact is present."
    artifacts:
      - path: build/phase28/qualification/final-receipt.json
        issue: "Missing."
      - path: build/phase28/qualification/suite-receipt.json
        issue: "This is a failed suite-process receipt, not the final qualification receipt."
    missing:
      - "An assembled and independently validated final-receipt.json bound to the final source, report, complete suite, continuation, CGB, and real cost results."
  - truth: "Automated final closure records only observed software evidence and preserves historical limitations."
    status: failed
    reason: "The final receipt gate did not pass, and the Phase 28 summary/UAT closure task was not completed."
    artifacts:
      - path: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-SUMMARY.md
        issue: "Missing."
      - path: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-UAT.md
        issue: "Missing; no UAT closure was written."
      - path: build/phase28/qualification/suite-junit.xml
        issue: "Missing; the timed-out run did not produce a complete JUnit report."
    missing:
      - "Automated closure generated from a valid final receipt, with all PPU requirements still pending until the native requirement gate accepts them."
---

# Phase 28: Continuation, Performance, and Scope Qualification — Verification Report

**Phase Goal:** Embedders can rely on the new DMG pipeline's continuation and declared model results, with measured cost and explicit evidence limits.

**Verified:** 2026-12-06T19:11:22Z
**Status:** gaps_found
**Frozen implementation revision:** `5e09a26eb268038b00a7f66edd9c92c8d7f6d6aa`
**Re-verification:** No — initial exact-head verification; no previous Phase 28 VERIFICATION.md existed.

The phase goal is **not verified**. The full qualification did not pass. Requirements PPU-07 through PPU-10 remain pending. This report is an exact-head failure analysis, not a completion or acceptance record.

The checkout HEAD matches the frozen revision. The only pre-existing working-tree edits observed were `.planning/config.json` and `.planning/state.json`; they were left untouched and are not implementation evidence. No tests, builds, GitHub actions, Cachegrind runs, source changes, PR/push operations, receipt assembly, or UAT closure were initiated for this verification. Existing logs and reports were inspected read-only.

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|---|---|---|
| 1 | The complete integrated suite passes at the exact final qualification revision. | ✗ FAILED | The configured inventory has 2,000 tests. The retained run observed 1,165 rows, then timed out; it records 25 failed rows and 21 dependency skips. No complete JUnit or successful final receipt exists. |
| 2 | All declared DMG state cuts and refusal controls preserve continuation at the final head. | ✗ FAILED | `state_fork_matrix_shard_5` and `_shard_7` fail on `dmg_fetch_wrapped_ring` and `dmg_fetch_seeded_push`. The focused `state_fetch_forks` and `state_fetch_omission_controls` rows passed, but do not cover the failed matrix outcomes. |
| 3 | Focused CGB shared-boundary regression controls pass at the final head. | ✓ VERIFIED | Retained `suite.log` rows 177 and 197 show `cgb_ppu_boundary` and `cgb_ppu_boundary_controls` passed at the frozen source revision. This establishes software regression evidence only. |
| 4 | The fixed PPU workload, unchanged legacy cost gate, and supplemental cost evidence qualify at the final head. | ✗ FAILED | `ppu_cost_workload` fails its pinned source identity for `tests/CMakeLists.txt`; its control suite also has a failing receipt self-test. No real Cachegrind run or cost receipts were produced. |
| 5 | Support documentation and evidence contracts preserve the exact historical corpus, accepted gaps, and evidence limits. | ✗ FAILED | The contract-only report check passes with `final=not-qualified`, but `ppu_object_evidence_controls` and two PPU protocol documentation controls fail. |
| 6 | A contract-only report pass remains distinguishable from final-head qualification. | ✓ VERIFIED | `qualification-check.log` records `contract-only pass ... final=not-qualified`; it does not claim that missing suite or cost receipts passed. |
| 7 | Continuation, CGB, legacy cost, and supplemental cost results are assembled against the same exact source and report. | ✗ FAILED | The collector and checker exist and are wired, but `build/phase28/qualification/final-receipt.json` is absent. |
| 8 | Automated closure records observed software evidence and preserves the historical and hardware/gameplay limits. | ✗ FAILED | `28-06-SUMMARY.md`, `28-UAT.md`, and the final receipt are absent; the closure step did not occur. |

**Score:** 2/8 truths verified. The two passing truths are the focused CGB software comparison and the report's contract-only disposition; neither qualifies the phase goal.

### Exact-Head Suite Outcome

The retained suite evidence is under `build/phase28/qualification/`:

| Evidence | Observed result |
|---|---|
| `suite-inventory.json` | Complete configured inventory of 2,000 tests. |
| `suite-receipt.json` | `status: failed`; one 600-second parent deadline; CTest status 124 after 572.058 seconds; `timed_out: true`; error `CTest JUnit report is malformed`. Configure, build, inventory, and the contract-only qualification check exited 0. |
| `suite.log` | 1,165/2,000 result rows observed; 25 `***Failed` rows and 21 dependency `***Not Run` rows. Remaining inventory is unevaluated. |
| `qualification-check.log` | `ppu-qualification contract-only pass ... final=not-qualified`. This validates the report contract only; it is not final qualification. |
| `suite-junit.xml` | Absent; no complete JUnit report was produced. |
| `final-receipt.json` | Absent; receipt assembly and independent final validation did not happen. |

The receipt states `cleanup_status: true`, `cleanup_verified: true`, and `unexpected_process_group_survivor: false`; the timed-out process group was cleaned up.

The 25 actual failed rows fall into these distinct observed groups. They are test outcomes and diagnostics, not a conclusion that every row identifies a product defect:

| Group | Rows | Concrete retained diagnostics |
|---|---:|---|
| DMG state-fork matrix | 2 | `state_fork_matrix_shard_5`: boundary predicate failed for `dmg_fetch_wrapped_ring` at mode 3/dot 136. `state_fork_matrix_shard_7`: public-state seed refused for `dmg_fetch_seeded_push` at mode 3/LY 1/dot 136. The causes are unclassified. |
| PPU evidence and workload contracts | 5 | `ppu_object_evidence_controls` reports Phase 27 PPU-04 was completed or rewritten; `ppu_protocol_evidence_controls` and `ppu_protocol_baseline_evidence_controls` report missing evidence-class/reproduction/limitation text; `ppu_cost_workload` and `ppu_cost_workload_controls` report the `tests/CMakeLists.txt` source blob changed. |
| State codec and fuzz controls | 3 | `state_fuzz_controls` reports its deterministic target positive control failed; `state_codec_matrix` reports unstable state size at a CPU/device boundary; `state_load_fuzz` reports a state semantic fixture is not the qualified format-v1 body and the header-only control failed. Causes are not inferred. |
| Project policy, planning, release, and performance controls | 15 | Includes `workflow_policy_coverage_controls`, `workflow_policy_coverage`, `v02_delivery_controls`, `v02_performance_controls`, `release_review_approval`, `perf_advisory_controls`, `perf_advisory_pipeline`, `no_phase_paths`, `planning_labels`, `state_size`, and `model_gates` plus its four real diagnostic/release controls. Recorded messages include a workflow-policy source mismatch, a live phases-directory literal in `docs/ppu-corpus.md:39`, missing planning label for `ppu_shared_boundary_controls`, `.planning/STATE.md` at 259 lines against a 250-line limit, and an earlier `ppu_fetch_latches_clear` model-gate diagnostic masking four expected negative-control messages. Other roots remain unclassified. |

The 21 dependency-skipped rows are not counted as actual failures. They comprise `state_fork_matrix`, its 16 shard-mutant rows, `state_fork_mutant_controls`, `state_fork_census_controls`, `state_fork_mutants`, and `state_fork_census`; the matrix dependency chain was not eligible after shard failures.

The separate preflight stop is `build/phase28/qualification-preflight-stop.json`. It records the earlier invalid candidate `d273db310aadb0052352e66b65be2b1200c251cb` stopping before configure, build, inventory, suite, or cost work because `.planning/config.json` was parsed as `planning/config.json`; `retry_authorized` was false. The prompt's alternate path `build/phase28/qualification/qualification-preflight-stop.json` is absent. This earlier stop is not a qualification attempt or evidence about the frozen `5e09a26…` suite result.

### Required Artifacts

| Artifact | Expected | Status | Details |
|---|---|---|---|
| `tests/test_state_fork.c`, `tests/data/state-forks.json`, `tests/scripts/verify-state-forks.py` | Public continuation and explicit four-category cut inventory | Present; substantive; wired | Plan 28-01 artifact and key-link queries pass. Focused `state_fetch_forks` and omission-control rows passed, while two matrix shards fail and dependent rows are skipped. |
| `tests/test_cgb_ppu_boundary.c`, `tests/data/cgb-ppu-baseline.json`, `tests/scripts/verify-cgb-ppu-boundary.py` | Immutable CGB boundary observer and comparator | Present; substantive; wired | CMake registers both controls; exact-head `cgb_ppu_boundary` and `cgb_ppu_boundary_controls` passed in the retained log. |
| `tests/measure_ppu.c`, `tests/data/ppu-cost-workload.json`, `tests/scripts/verify-ppu-cost.py` | Fixed correct DMG workload and source-bound measurement check | Present; substantive; partial | Declared artifacts exist. The exact-head workload and one control fail on the `tests/CMakeLists.txt` source identity. No actual cost result is available. |
| `tests/scripts/run-ppu-cost.sh`, `tests/scripts/verify-ppu-cost.py`, `.github/workflows/ci.yml` | Unchanged legacy gate followed by supplemental Linux Cachegrind collection | Present; substantive; wired | The wrapper dispatches to the verifier; the verifier's collector calls `run-perf-gate.sh --gate` first and records two Cachegrind runs. No real Phase 28 Cachegrind/CI receipt was collected. |
| `tests/scripts/verify-ppu-qualification.py`, `28-EVIDENCE.md`, `docs/ppu-corpus.md`, `docs/support/unreleased.md` | Source-bound report, historical corpus outcomes, exclusions, and scope limits | Present; substantive; partially validated | Contract-only check passed and says `final=not-qualified`; PPU evidence/documentation controls failed as listed above. |
| `tests/scripts/run-ppu-qualification.py` | Single-deadline exact-head suite collector and receipt assembler | Present; substantive; wired | Collector/control CTest row passed. The retained suite receipt is failed; no final receipt was assembled. |
| `build/phase28/qualification/final-receipt.json` | Independently validated final exact-head receipt | Missing | No complete suite, CI Cachegrind artifacts, or receipt assembly. |
| `28-06-SUMMARY.md`, `28-UAT.md`, `build/phase28/qualification/suite-junit.xml` | Automated closure and complete suite record | Missing | The final qualification/closure task did not complete. |

The static artifact queries found every declared implementation artifact for Plans 28-01 through 28-06 present and substantive. Artifact existence does not override the failing runtime evidence or missing final receipt.

### Key Link Verification

| From | To | Via | Status | Details |
|---|---|---|---|---|
| `tests/CMakeLists.txt` | `tests/test_cgb_ppu_boundary.c` | Registered `cgb_ppu_boundary` target and controls | WIRED | Direct CMake source registration; both corresponding final-head rows passed. |
| `tests/measure_ppu.c` | `include/gabbaboy/gabbaboy.h` | Public DMG lifecycle/run/frame APIs | WIRED | Source includes and calls the public API. The workload checker still rejects the current source identity. |
| `tests/scripts/run-ppu-cost.sh` | `tests/scripts/run-perf-gate.sh` | Delegates to `verify-ppu-cost.py`; collector runs unchanged `--gate` first | WIRED | Static source trace confirms the chain. It was not exercised as a real cost run in this qualification. |
| `tests/scripts/run-ppu-qualification.py` | `tests/scripts/verify-ppu-qualification.py` | Final source/report/suite/cost receipt validation | WIRED | Collector declares and invokes the checker; its driver-control row passed. |
| `tests/scripts/verify-ppu-qualification.py` | `tests/scripts/verify-perf-gate.py` | Independent legacy receipt validation | WIRED | The checker loads and calls the immutable legacy validator when validating a final receipt; no final receipt reached that path. |
| `tests/scripts/verify-uat-closure.py` | `28-06-SUMMARY.md` | Exact summary coverage and observed automated references | NOT COMPLETED | The target summary and `28-UAT.md` are absent, and closure was not run. |

### Data-Flow Trace (Level 4)

Not applicable to this phase's C core, test harnesses, checkers, and evidence artifacts: none renders dynamic application data. The qualification result itself is sourced from the retained CTest run, inventory, and collector receipt, not a static success fallback.

### Behavioral Spot-Checks

No checks were run or rerun by this verifier. The following results are read from the retained exact-head `suite.log` only:

| Behavior | Retained result | Status |
|---|---|---|
| `cgb_ppu_boundary` and `cgb_ppu_boundary_controls` | Both passed at rows 177 and 197 of the 2,000-test inventory. | ✓ PASS |
| `state_fetch_forks` and `state_fetch_omission_controls` | Both passed at rows 35 and 185. | ✓ PASS |
| `ppu_qualification_contract` and `ppu_qualification_controls` | Both passed at rows 203 and 216; this is contract/control evidence, not final qualification. | ✓ PASS |
| `ppu_qualification_driver_controls` | Passed at row 200. | ✓ PASS |
| `state_fork_matrix_shard_5` and `state_fork_matrix_shard_7` | Both failed with the concrete DMG cut diagnostics above. | ✗ FAIL |
| `ppu_cost_workload` and `ppu_cost_workload_controls` | Both failed source-identity validation; the controls include one failing receipt self-test. | ✗ FAIL |

### Probe Execution

Not applicable. Plans 28-01 through 28-06 and their summaries do not declare a `probe-*.sh` phase probe.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|---|---|---|---|---|
| PPU-07 | 28-01, 28-06 | Public in-flight state continuation and transactional validation | BLOCKED — pending | Two state-fork matrix shards failed, 21 dependent rows were skipped, and no final receipt exists. |
| PPU-08 | 28-02, 28-06 | CGB preservation at the final milestone head | BLOCKED — pending | The two focused CGB boundary rows passed at the frozen revision; final integrated qualification failed and the native requirement gate remains uncompleted. |
| PPU-09 | 28-03, 28-04, 28-06 | Unchanged legacy cost limit and measured fixed-workload Ir evidence | BLOCKED — pending | Workload source-identity checks failed; no real final-head Cachegrind receipt or raw Ir data exists. |
| PPU-10 | 28-05, 28-06 | Historical corpus report, accepted gaps, and evidence limits | BLOCKED — pending | Contract-only report validation passed, but evidence/documentation controls failed and final automated closure is missing. |

The roadmap and phase plans map no additional requirements to Phase 28. The milestone roadmap has no later Phase 28 successor, so no failures are deferred.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|---|---:|---|---|---|
| — | — | No TODO/FIXME/XXX/TBD/HACK/PLACEHOLDER or user-visible stub patterns found in the phase's changed source files. Matches for `return NULL` and empty-list returns are in test/helper error paths and are not empty implementations. | — | No blocker from the static anti-pattern scan. |

### Human Verification Required

None. The outstanding items are deterministic suite, source-identity, documentation-contract, and missing-receipt failures. No gameplay, visual judgment, physical hardware, or owner UAT action is used to substitute for them.

### Gaps Summary

Phase 28 is blocked by the failed and incomplete exact-head qualification. The most direct continuation failures are the two generated DMG state-fork cases; the broader retained log also contains PPU evidence/workload, state codec/fuzz, and project policy/planning/release/performance control failures. Their diagnostics are preserved above and in `build/phase28/qualification/suite.log`; root causes not established by those diagnostics remain explicitly unclassified.

The CGB boundary pair and report contract/control rows did pass at the frozen revision. They do not establish the missing full suite or measured cost evidence. No real Cachegrind run, PR/push qualification run, final receipt assembly, UAT closure, or requirement completion occurred. Keep PPU-07 through PPU-10 pending; do not treat every failed control row as a product defect without first classifying its cause.

---

_Verified: 2026-12-06T19:11:22Z_
_Verifier: gsd-verifier_
