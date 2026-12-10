---
phase: GB-28-continuation-performance-and-scope-qualification
plan: "07"
subsystem: testing
tags: [ppu, state, ctest, github-actions, provenance]
requires:
  - phase: GB-28
    provides: Plans 28-01 through 28-05 and the stopped qualification in Plan 28-06
provides:
  - Causal repairs and focused coverage for all 25 failures recorded by the partial local suite
  - Reviewed source report and authenticated evidence collection for one hosted qualification
affects: [28-06, PPU-07, PPU-08, PPU-09, PPU-10]
actuals:
  tokens: 72082
  tasks: 3
  commits: 24
commits: 24
plan_head_before: 3f2a8ed5ef6a497c52eea779a63ec453cb5d1597
plan_head_after: 84b4992c9aa75c4f6184f9e33efb5323640b9221
tech-stack:
  added: []
  patterns:
    - Exact hosted CTest originals enclosed in authenticated OpenSSL CMS and bound to Actions archive digests
    - Live authenticated GitHub readbacks matched to retained evidence before qualification
key-files:
  created: [28-REVIEW-FIX.md]
  modified:
    - .github/workflows/ci.yml
    - .github/scripts/verify-workflow-policy.py
    - tests/scripts/run-ppu-qualification.py
    - tests/scripts/verify-ppu-qualification.py
    - tests/scripts/verify-cgb-ppu-boundary.py
    - tests/data/state-forks.json
    - tests/fuzz_core.c
    - tests/test_state_codec.c
    - tests/scripts/verify-ppu-fixtures.py
    - tests/scripts/verify-planning-labels.py
    - tests/data/ppu-cost-workload.json
    - 28-EVIDENCE.md
key-decisions:
  - The hosted qualification uses the approved branch push once, with protected PR acceptance handled separately.
  - GitHub establishes job attempt identity through its authenticated attempt-1 jobs endpoint and explicit attempt-1 run records.
  - Keep failed historical cases and their successor evidence independently identified.
requirements-completed: []
coverage:
  - id: hosted-evidence-controls
    description: The qualification route requires the native suite and cost jobs, authenticates their evidence, and preserves the exact native bytes in a private archive.
    human_judgment: false
    verification:
      - kind: integration
        ref: "build/phase28/gap-task3-evidence-attempt-scope/driver-offline.log"
        status: pass
      - kind: integration
        ref: "build/phase28/gap-task3-evidence-attempt-scope/envelope.log"
        status: pass
      - kind: integration
        ref: "build/phase28/gap-task3-evidence-attempt-scope/policy-ci.log"
        status: pass
  - id: state-continuation-and-codec
    description: Current DMG continuation cuts, codec size invariants, deterministic input mutations, and model gates exercise the repaired fixtures.
    human_judgment: false
    verification:
      - kind: integration
        ref: "build/phase28/gap-task2/Testing/Temporary/LastTest.log"
        status: pass
  - id: cgb-boundary
    description: The built CGB harness matches the three pinned mode and speed traces, and rejects a build record from another checkout.
    human_judgment: false
    verification:
      - kind: integration
        ref: "build/phase28/gap-task3-evidence-attempt-scope/focused.junit.xml#cgb_ppu_boundary,cgb_ppu_boundary_controls"
        status: pass
  - id: qualification-inputs
    description: The fixed workload pins, corpus and release contracts, planning lane, and committed source report pass their focused controls.
    human_judgment: false
    verification:
      - kind: integration
        ref: "build/phase28/gap-task3-evidence-attempt-scope/focused.junit.xml"
        status: pass
      - kind: integration
        ref: "build/phase28/gap-task3-evidence-attempt-scope/configure-only.log"
        status: pass
      - kind: other
        ref: "build/phase28/gap-task3-evidence-attempt-scope/source-contract.log"
        status: pass
duration: 91min
completed: 2026-12-06
status: complete
---

# Phase 28 Plan 07 — Retained Failure Repairs and Hosted Qualification Preparation

Every observed failure in the stopped local suite has a causal fix or environment diagnosis and a focused passing check. The committed evidence report and hosted collection path passed source and security review.

## Observed failures

| Tests from the stopped suite | Cause and focused result |
| --- | --- |
| `state_fork_matrix_shard_5`, `state_fork_matrix_shard_7` | The old guest cut missed its wrapped FIFO predicate, and the old seeded public load lacked the matching high-plane address. The manifest preserves both failures at the original revision and exercises the separately identified current guest and public-load cuts. Both shards passed along with the focused continuation and omission controls. |
| `state_codec_matrix`, `state_fuzz_controls`, `state_load_fuzz` | The synthetic DMG size trial exceeded the fine-scroll-zero transfer-age bound. The fuzz target required the retired format-1 header. The corrected tests exercise a legal size cut and the pinned format and behavior 2/2, including existing semantic mutations. |
| `model_gates`, `model_gates_real_deleted_tag`, `model_gates_real_untagged_function`, `model_gates_real_doc_mismatch`, `model_gates_release_blocked` | The private DMG PPU seam lacked model classification. The related helper census and model documentation were reconciled with standalone source comments. The positive census and four intended negative diagnostics passed. |
| `ppu_object_evidence_controls` | The historical self-test conflated the pre-D308 requirement state with the later archived closure. The checker now verifies both exact revisions and retains the archive and mutation controls. |
| `ppu_protocol_evidence_controls`, `ppu_protocol_baseline_evidence_controls`, `no_phase_paths` | Corpus documentation lost the required historical zero-pass wording and kept live phase-directory references. Restored the historical wording and removed the forbidden live references from the support pages and checker inputs. |
| `ppu_cost_workload`, `ppu_cost_workload_controls` | The workload pins predated the CMake qualification registrations and their three additive inventory rows. Refreshed the exact pins with the source-tag, workload, and expected-output controls intact. |
| `workflow_policy_coverage`, `workflow_policy_coverage_controls` | The coverage fixture lacked the reviewed branch-scoped native job and collector. It now checks that route, required suite success, artifact retention, and the existing protected PR conditions. |
| `v02_delivery_controls`, `v02_performance_controls`, `release_review_approval`, `perf_advisory_controls`, `perf_advisory_pipeline` | The local sandbox blocked creation of the tests' disposable Git worktrees. All five passed in the task-owned scratch directory with permission for that operation. The release and advisory checkers required no edits. |
| `planning_labels`, `state_size` | A script-wide label heuristic confused built, scratch, and plan-reader invocations, and STATE exceeded 250 lines. The classifier now checks the invocations, the real readers carry their label, and STATE fits the existing limit. The configure-only planning lane passed before compiling product targets. |

These rows account for all 25 failures in `build/phase28/qualification/suite.log`. The original run stopped after 1,165 of 2,000 reported rows and included 21 dependency skips. Its retained receipt, inventory, log, and separate preflight stop remain the original evidence. The repaired matrix dependents still belong in the integrated suite.

## Verification and review

- The 18 state, model, pin, and CGB controls passed at `1e89ed128a37de18246c2b21c75f7b35f9a78415`. The CGB comparator also passed at the final reviewed source with all three unchanged baseline cases. It checks the canonical compiler input, object, and source dependencies, including the Windows Ninja shape and foreign-checkout refusals.
- The final focused CTest run passed 22 tests at `84b4992c9aa75c4f6184f9e33efb5323640b9221`. The same checkout passed the five configure-only checks, CI policy controls, installed inventory controls, CMS byte preservation and ciphertext refusal, and exact report binding. Logs, JUnit, and the CGB result are in `build/phase28/gap-task3-evidence-attempt-scope/`.
- The [original code review](28-REVIEW.md) records the initial CGB and job-attempt findings. The [follow-up](28-REVIEW-FIX.md) closed both and found no new issues. The independent security follow-up returned SECURED for the same source. Both production commands require new authenticated GitHub reads, checking the exact successful run, explicit run and attempt identities, and the attempt-1 job endpoint before trusting retained results or ZIP digests. A job may omit its optional attempt field. Any explicit job attempt must be integer 1. The local controls exercise the optional field against a mocked attempt-scoped response, and reject missing required run fields and invalid explicit values.
- The [committed report](28-EVIDENCE.md) binds 60 source paths and preserves the Phase 25 four executed, zero passing outcomes and the earlier release dispositions. The CGB observations remain software comparison evidence.

## Task commits and deviations

1. Hosted route, exact artifacts, and receipt contract — `4b6cf52e`, `77edefcf`, `d409cf85`.
2. State, codec, model, and CGB compatibility controls — `a8d89a9e`, `9e9f7c83`, `bbe79500`, `e6882981`, `cdfd0dd4`, `1e89ed12`.
3. Corpus and planning contracts, exact workload pins, and review repairs — `d4e5f6af`, `4eeabfa2`, `68dd11a1`, `50566496`, `84b4992c`.

The original hosted collector control refused a performance-only run. The subsequent review expanded exact provenance checking inside the existing scripts and confirmed the optional job-field interpretation against GitHub's documented schema. The existing single-plan sizing exception covered the independent retained failures. The measured diff exceeded the planning estimate and used 23 tracked implementation, report, review-history, and plan files before completion metadata. The one hosted attempt and the original operation limits remain available.

## Follow-up

Plan 28-06 Task 2 freezes the post-metadata revision, checks the designated private key against the committed public certificate, and runs the one approved phase-branch qualification. Task 3 checks the retained suite and cost receipt against a fresh authenticated GitHub read. The native and performance jobs retain their 60- and 40-minute caps, and Cachegrind retains its separate 600-second process limit. The protected PR and its required checks remain downstream gates.

This plan ran scoped local controls. The integrated suite and real Cachegrind observations are pending on the hosted candidate, and PPU-07 through PPU-10 remain pending. Task-owned build scratch and disposable Git worktrees were removed. The original suite artifacts, focused results, and ignored private key remain available for their planned use. The orchestrator resumes with `$gsd-execute-phase 28 --wave 6`. No owner action is needed.

## Self-Check: PASSED

Verified the implementation commits and review records, the summary coverage schema, the retained failure and focused evidence, and the measured commit ledger.
