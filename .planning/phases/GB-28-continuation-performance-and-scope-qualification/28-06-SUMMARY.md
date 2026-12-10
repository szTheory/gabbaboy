---
phase: GB-28-continuation-performance-and-scope-qualification
plan: "06"
subsystem: testing
tags: [ppu, state, cgb, cachegrind, github-actions, provenance, qualification]
requires:
  - phase: GB-28
    provides: Plans 28-01 through 28-05 and 28-07, and the D-310 through D-333 recovery history
provides:
  - One exact-head integrated DMG continuation, CGB, and cost qualification receipt at 5c8bfbd4
  - Protected product handoff squash-merged to main as 3827ca1e with an empty tree diff
affects: [PPU-07, PPU-08, PPU-09, PPU-10]
tech-stack:
  added: []
  patterns:
    - One authenticated exact-revision hosted suite and real Cachegrind receipt independently verified in-process
    - Merged-main source projection proved by an empty tree diff against the qualified revision
key-files:
  created:
    - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-SUMMARY.md
    - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-UAT.md
    - build/phase28/qualification-recovery/d334/merged-main-source-projection.json
  modified:
    - .planning/REQUIREMENTS.md
    - .planning/ROADMAP.md
key-decisions:
  - The exact-head hosted qualification is the retained run 48442061040 at revision 5c8bfbd4; 2007 tests and 24 raw artifacts.
  - PR #165 squash-merged to main as 3827ca1e, whose Git tree equals the qualified revision tree 30830447.
  - D-340, D-341, D-343, and D-344 are the bounded in-phase repairs that let the exact-head matrix and qualification pass.
requirements-completed: [PPU-07, PPU-08, PPU-09, PPU-10]
coverage:
  - id: GB-28-06-collector
    description: The bounded exact-head collector and its independent verifier are committed and exercise the suite and artifact contracts.
    human_judgment: false
    verification:
      - kind: integration
        ref: "tests/scripts/run-ppu-qualification.py"
        status: pass
      - kind: integration
        ref: "tests/scripts/verify-ppu-qualification.py"
        status: pass
  - id: GB-28-06-recovery
    description: The retained scoped repairs and the historical terminal stop boundaries are recorded without replay.
    human_judgment: false
    verification:
      - kind: other
        ref: "28-06-REVIEW.md"
        status: pass
      - kind: other
        ref: "28-07-SUMMARY.md"
        status: pass
  - id: GB-28-06-bootstrap
    description: The D-319 through D-323 protected bootstrap workflow, timeout registrations, and immutable policy coverage are complete and retained.
    human_judgment: false
    verification:
      - kind: integration
        ref: ".github/scripts/verify-workflow-policy.py"
        status: pass
      - kind: integration
        ref: "build/phase28/qualification-recovery/d319-bootstrap-postmerge/pr-merge.json"
        status: pass
      - kind: integration
        ref: "build/phase28/qualification-recovery/d323-branch-protection/after-pr-checks.json"
        status: pass
  - id: GB-28-06-candidate
    description: The D-334 evidence-proven cost-manifest pin, fresh matching recipient declarations, and immutable reviewed report were frozen before qualification.
    human_judgment: false
    verification:
      - kind: integration
        ref: "build/phase28/qualification-recovery/d334/candidate-review.json"
        status: pass
      - kind: integration
        ref: "build/phase28/qualification-recovery/d334/focused-candidate-check.log"
        status: pass
      - kind: integration
        ref: "tests/data/ppu-cost-workload.json"
        status: pass
  - id: GB-28-06-admission
    description: The D-334 authenticated raw workflow admission matched the protected bootstrap bytes before any intent or ref write.
    human_judgment: false
    verification:
      - kind: integration
        ref: "build/phase28/qualification-recovery/d334/workflow-admission.json"
        status: pass
      - kind: integration
        ref: "build/phase28/qualification-recovery/d334/workflow-byte-comparison.json"
        status: pass
      - kind: integration
        ref: "build/phase28/qualification-recovery/d334/preflight-intent-mutated.json"
        status: pass
      - kind: integration
        ref: "build/phase28/qualification-recovery/d334/preflight-intent-wrong-tip.json"
        status: pass
  - id: GB-28-06-preflight
    description: One dispatch and authenticated no-test preflight pass was recorded for the exact qualification revision.
    human_judgment: false
    verification:
      - kind: integration
        ref: "build/phase28/d340-candidate/build/phase28/qualification-recovery/preflight-d330/preflight-receipt.json"
        status: pass
      - kind: integration
        ref: "build/phase28/d340-candidate/build/phase28/qualification-recovery/preflight-d330/preflight-intent.json"
        status: pass
  - id: GB-28-06-ppu-07
    description: All four declared DMG continuation cuts and their omission controls pass in the exact-head installed suite.
    human_judgment: false
    verification:
      - kind: integration
        ref: "build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/final-receipt.json#continuation_results"
        status: pass
      - kind: integration
        ref: "build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/suite-junit.xml"
        status: pass
  - id: GB-28-06-ppu-08
    description: Both CGB software modes pass at the exact-head revision and preserve the pinned pre-change boundary.
    human_judgment: false
    verification:
      - kind: integration
        ref: "build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/final-receipt.json#cgb_results"
        status: pass
      - kind: integration
        ref: "build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/reports/cgb-ppu-current.json"
        status: pass
  - id: GB-28-06-ppu-09
    description: The unchanged legacy cost gate and the measured supplemental PPU Cachegrind workload both pass in the same hosted run.
    human_judgment: false
    verification:
      - kind: integration
        ref: "build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/final-receipt.json#legacy_perf_receipt"
        status: pass
      - kind: integration
        ref: "build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/perf/phase28/perf/ppu-cost-receipt.json"
        status: pass
  - id: GB-28-06-ppu-10
    description: The source-bound report and final verifier preserve the exact admitted corpus, software evidence classes, and v0.4 scope limits.
    human_judgment: false
    verification:
      - kind: other
        ref: "28-EVIDENCE.md"
        status: pass
      - kind: integration
        ref: "build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/final-receipt.json#report_blob"
        status: pass
  - id: GB-28-06-protected-handoff
    description: The verified receipt preceded a protected product pull request that passed its required checks and squash-merged to main at the qualified tree.
    human_judgment: false
    verification:
      - kind: integration
        ref: "build/phase28/qualification-recovery/d334/product-pr-url.txt"
        status: pass
      - kind: integration
        ref: "build/phase28/qualification-recovery/d334/main-protection.json"
        status: pass
      - kind: integration
        ref: "build/phase28/qualification-recovery/d334/merged-main-source-projection.json"
        status: pass
  - id: GB-28-06-cleanup
    description: Task-owned keys, worktrees, and processes were removed while the authenticated evidence and its digests were retained.
    human_judgment: false
    verification:
      - kind: other
        ref: "build/phase28/qualification-recovery/d334/cleanup.json"
        status: pass
      - kind: other
        ref: "build/phase28/qualification-recovery/d334/evidence-manifest.json"
        status: pass
duration: not recorded
completed: 2026-12-10
status: complete
---

# Phase 28 Plan 06 — Exact-Final-Head Integrated Software Qualification

The exact-head hosted qualification passed at `5c8bfbd473d9c02bb8723400f394a39847130151` and the protected product handoff squash-merged to `main` as `3827ca1ee5d2bc902aacad83da57b41ae3ea9a54`. The merged tree is byte-identical to the qualified revision: `git diff 5c8bfbd4 3827ca1e` reports no files, and both revisions resolve to Git tree `3083044733c88e2fcbb0df120d0de9f48f6d9ab8`.

## Qualification evidence

- The single retained qualification run is `48442061040`, attempt 1. Its suite receipt is `synthetic:false`, `outcome:success`; `suite-junit.xml` reports `tests=2007 failures=0 skipped=0`.
- The full `final-receipt.json` binds 2,007 identical `suite_inventory` and `suite_results` names, all `pass`, plus 24 raw artifact hashes. The independent verifier prints `final pass rev=5c8bfbd4 source_paths=63 suite=2007 artifacts=24`.
- Continuation: `background_fetch`, `fifo_push`, `window_restart`, and `object_fetch` are all `pass` through `state_fetch_forks` and `state_fetch_omission_controls`; the 21 `state_fork_matrix` shards pass in the JUnit.
- CGB: `cgb_native` and `dmg_compatibility` are both `pass` through `cgb_ppu_boundary` and `cgb_ppu_boundary_controls`.
- Cost: the unchanged legacy gate records `status=pass`, and the supplemental receipt records a real Cachegrind run with identical Ir across two repeats (268,793,715), `ir_variation=0`, pixel digest `c29d7541137edbe5`, and all process statuses exit 0.
- Preflight: the final no-test preflight run `48441801735` passed at the same revision, and its receipt binds `qualification_revision=5c8bfbd4`.

## Repairs that released qualification

The D-340 through D-344 bounded in-phase repairs were necessary for the exact-head matrix and qualification to pass:

- D-340 accepted the real Valgrind 3.22 `--cache-sim=no` Cachegrind header (which omits the `creator:` line) and parsed CTest's real three-line TAG files, then refreshed the cost-manifest pin and source-bound report.
- D-341 made a push to the phase branch always run the native and perf lanes, enforcing the same guard in the pinned workflow-policy engine.
- D-343 accepted a protected-trunk PR base in the state-pin checker while keeping every golden, token, evidence, and source binding.
- D-344 made the four Phase 28 checker scripts platform-correct on the exact-head Linux, macOS, and Windows matrix without relaxing any control.

The earlier failing attempts and their terminal records are preserved unchanged and were not replayed.

## Protected handoff

The product pull request is [PR #165](https://github.com/szTheory/gabbaboy/pull/165). Its exact-head required contexts passed, and it squash-merged to `main` as `3827ca1e`. The merged-main source projection is retained at `build/phase28/qualification-recovery/d334/merged-main-source-projection.json` and records `candidate_sha=5c8bfbd4`, `merged_main_sha=3827ca1e`, and the empty tree diff.

## Bookkeeping closure

This closeout adds the missing Plan 28-06 SUMMARY, generates `28-UAT.md` with the shared checker, persists the merged-main projection, and advances requirement and roadmap traceability. No source, test, receipt, or qualification artifact was modified.

## Known limits

- `docs/ppu-corpus.md` and `docs/support/unreleased.md` retain their pre-receipt wording and the older hosted receipt path. They are bound source inputs of the passing receipt, so editing them after qualification would invalidate that exact receipt. The advisory is recorded in `28-VERIFICATION.md`.
- The four historical Mooneye corpus outcomes remain four executed and zero passed at the pinned Phase 25 implementation; no hardware, broad-compatibility, or CGB mode-3 claim is made.
