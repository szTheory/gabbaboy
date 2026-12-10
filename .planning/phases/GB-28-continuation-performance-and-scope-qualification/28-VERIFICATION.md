---
phase: GB-28-continuation-performance-and-scope-qualification
verified: 2026-12-10T03:50:30Z
status: gaps_found
score: 7/8 must-haves verified
covered_files:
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
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-07-PLAN.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-07-SUMMARY.md
  - build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/final-receipt.json
  - build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/suite-receipt.json
  - docs/ppu-corpus.md
  - docs/state-format.md
  - docs/support/unreleased.md
  - src/core/gabbaboy.c
  - src/core/gabbaboy_test.h
  - tests/CMakeLists.txt
  - tests/data/cgb-ppu-baseline.json
  - tests/data/ppu-cost-workload.json
  - tests/data/state-forks.json
  - tests/measure_ppu.c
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
covered_digest: "v4:sha256:efb4c10347be979d6d30c19c8be3ad524189f345ebf75e98a236aaaf95fbf688"
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: gaps_found
  previous_score: 2/8
  gaps_closed:
    - "The complete integrated Phase 28 suite passes at the exact final qualification commit."
    - "All declared DMG continuation cuts and refusal controls pass at the frozen head."
    - "The fixed DMG workload and measured legacy/supplemental cost evidence qualify at the final head."
    - "The published support evidence passes its corpus/documentation contracts and preserves the required scope limits."
    - "Continuation, CGB, legacy cost, and supplemental cost receipts are assembled against the same final source and report."
  gaps_remaining:
    - "Automated final closure records observed software evidence and completes requirement traceability."
  regressions: []
gaps:
  - truth: "Requirement traceability records PPU-07 through PPU-10 as complete after the protected handoff, and the milestone/phase state reflects the merged qualification."
    status: failed
    reason: "The protected handoff merged on main as 3827ca1e with a passing exact-head receipt, but the tracked requirement and planning records still say Phase 28 is incomplete and all four requirements are Pending. The condition that kept them Pending ('until the protected handoff passes') is now satisfied, so this is a stale completion record, not missing implementation."
    artifacts:
      - path: ".planning/REQUIREMENTS.md"
        issue: "Lines 23–26 still show unchecked PPU-07..PPU-10; the traceability table at lines 55–58 still records all four as Pending."
      - path: ".planning/ROADMAP.md"
        issue: "Line 13 says Phase 28 is incomplete; line 137 leaves 28-06 unchecked; lines 160–170 still route from the superseded D-333 stop and say PPU-07–PPU-10 remain Pending."
      - path: ".planning/STATE.md"
        issue: "Still records Phase 28 INCOMPLETE, stopped at the D-340 fix cycle, with 27/28 plans complete."
      - path: ".planning/state.json"
        issue: "Phase 28 status remains 'in_progress' with the next command '/gsd-progress --next'."
    missing:
      - "Mark PPU-07, PPU-08, PPU-09, and PPU-10 Complete, or run the native requirement gate that accepts the passing final receipt."
      - "Mark Phase 28 complete in ROADMAP.md, STATE.md, and state.json and replace the stale D-333/D-340 next-route text with the merge outcome."
  - truth: "The phase plan's own closure artifacts are generated after the successful protected readback."
    status: failed
    reason: "Plan 28-06 Task 3D and its done condition require 28-06-SUMMARY.md and the shared-checker-generated 28-UAT.md after the protected readback. Both are absent from merged main, and the final merged-main projection proof file was not persisted."
    artifacts:
      - path: ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-SUMMARY.md"
        issue: "Missing; the plan requires it on success."
      - path: ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-UAT.md"
        issue: "Missing; the plan requires the shared-checker-generated closure."
      - path: "build/phase28/qualification-recovery/d334/merged-main-source-projection.json"
        issue: "Missing; the plan requires this readback artifact. Its substance was independently re-established by the empty tree diff and receipt verification recorded below."
    missing:
      - "Generate 28-06-SUMMARY.md with the GSD block-style coverage entries for the observed deliverables."
      - "Generate 28-UAT.md with tests/scripts/verify-uat-closure.py --write after the summary exists."
      - "Persist the merged-main source/report and policy-pin readback for 3827ca1e."
deferred: []
advisory:
  - finding: "docs/ppu-corpus.md:39 and docs/support/unreleased.md still say no real Cachegrind qualification was run and point to build/phase28/qualification-hosted/final-receipt.json, which does not exist; the passing receipt lives at build/phase28/qualification-recovery/d347-qualification/final-receipt.json."
    category: documentation
    reason: "Those documents are two of the 63 source_paths bound by the verified report/receipt, so editing them after qualification would invalidate the exact receipt that proves the phase. They describe the pre-receipt contract and are superseded by the separately verified receipt; a follow-up may record the receipt location without re-writing the frozen qualification inputs."
    evidence_status: "observed in the merged tree and bound by the receipt's source_paths"
human_verification: []
---

# Phase 28: Continuation, Performance, and Scope Qualification — Verification Report

**Phase Goal:** Embedders can rely on the new DMG pipeline's continuation and declared model results, with measured cost and explicit evidence limits.

**Verified:** 2026-12-10T03:50:30Z
**Status:** gaps_found — implementation and protected handoff verified; completion/requirement bookkeeping remains.
**Re-verification:** Yes — after the D-340–D-347 fix and qualification cycle and the PR #165 squash merge.
**Qualified revision:** `5c8bfbd473d9c02bb8723400f394a39847130151` (PR head); **merged main:** `3827ca1ee5d2bc902aacad83da57b41ae3ea9a54`; `git diff 5c8bfbd4 3827ca1e` is empty, so the verified tree is the merged tree.

The prior report's six implementation gaps are closed. The qualified receipt verifies in-process against the repository's own checker, and its source tree equals merged `main`. The phase goal is achieved in code and evidence. The remaining failures are the post-merge completion records: requirements and milestone state were not advanced, and the plan's SUMMARY/UAT closure artifacts were not generated. Those must be closed before the v0.5 milestone is archived.

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|---|---|---|
| 1 | The complete integrated suite passes at the exact final qualification revision. | ✓ VERIFIED | `final-receipt.json` binds `suite_inventory` and `suite_results` to 2,007 identical test names, all `pass`; `suite-junit.xml` reports `tests=2007 failures=0 skipped=0` in 3,372 s. Prior 1,165/2,000 timeout is closed. |
| 2 | All declared DMG continuation cuts and refusal controls preserve continuation at the final head. | ✓ VERIFIED | Receipt `continuation_results` are `background_fetch`, `fifo_push`, `window_restart`, `object_fetch`, all `pass`, each via `state_fetch_forks` + `state_fetch_omission_controls`; 21 `state_fork_matrix` shards all pass in the JUnit. |
| 3 | Focused CGB regression controls pass at the final head. | ✓ VERIFIED | Receipt `cgb_results` = `cgb_native` and `dmg_compatibility`, both `pass`; `cgb_ppu_boundary` and `cgb_ppu_boundary_controls` pass in the suite. |
| 4 | The fixed PPU workload, unchanged legacy cost gate, and supplemental cost evidence qualify at the final head. | ✓ VERIFIED | `legacy_perf_receipt.status=pass` (run 48442061040, limits blob `d32967a9…` from `tests/baseline/perf-gate-v1.txt`); supplemental `ppu-cost-receipt.json` records a real Cachegrind run: 2 repeats, Ir 268,793,715 identical, `ir_variation=0`, pixel digest `c29d7541137edbe5`, tree `30830447…`, all process statuses exit 0. |
| 5 | Support documentation and evidence contracts preserve the exact historical corpus, accepted gaps, and evidence limits. | ✓ VERIFIED | All documentation/evidence controls (`ppu_object_evidence_controls`, `ppu_protocol_evidence_controls`, `ppu_protocol_baseline_evidence_controls`, `no_phase_paths`, `support_ledger_*`, `v02_support_ledger*`) are in the 2,007-test suite and pass. `docs/ppu-corpus.md` keeps four Mooneye inputs, five Mealybug exclusions, and the v0.4/Acid2 limits. |
| 6 | A contract-only report pass remains distinguishable from final-head qualification. | ✓ VERIFIED | `verify-ppu-qualification.py --check-final --rev 5c8bfbd4 --receipt … --artifact-dir …` prints `final pass … source_paths=63 suite=2007 artifacts=24`; the report itself still declares `contract_only_is_final_qualification: false`. |
| 7 | Continuation, CGB, legacy cost, and supplemental cost results are assembled against the same exact source and report. | ✓ VERIFIED | Receipt `final_revision=5c8bfbd4…`, `build_identity.source_git_tree=30830447…` equals merged `3827ca1e^{tree}`; `report_blob=b6eb67b4…` equals merged `28-EVIDENCE.md`; 24 raw artifact hashes are validated by the checker. |
| 8 | Automated final closure records observed software evidence and completes requirement traceability. | ✗ FAILED | `REQUIREMENTS.md` still marks PPU-07–10 Pending; ROADMAP/STATE/state.json still say Phase 28 incomplete; `28-06-SUMMARY.md` and `28-UAT.md` are absent. |

**Score:** 7/8 truths verified (0 present-but-behavior-unverified).

### Deferred Items

None. Phase 28 is the last v0.5 phase; no later phase could legitimately own these gaps.

### Advisory (New Scope, Unevidenced)

| # | Finding | Category | Why Advisory |
|---|---|---|---|
| 1 | `docs/ppu-corpus.md:39` / `docs/support/unreleased.md` still say no real Cachegrind run occurred and name a nonexistent hosted receipt path. | documentation | Both files are bound inputs (source_paths) of the passing receipt; editing them now invalidates the exact qualification. The passing receipt supersedes the pre-receipt wording. |

### Required Artifacts

| Artifact | Expected | Status | Details |
|---|---|---|---|
| `src/core/gabbaboy.c`, `src/core/gabbaboy_test.h` | Serialize and validate DMG in-flight fetch/FIFO/window/object fields | ✓ VERIFIED | Descriptors 49–72, 198–220 (e.g. `ppu_fetch_stage` at 929, `ppu_object_fetch_stage` at 1084, `ppu_dmg_fetch_owner` at 1095); loader validation paths at 4944–4947. |
| `tests/test_state_fork.c`, `tests/data/state-forks.json`, `tests/scripts/verify-state-forks.py` | Public continuation cuts and omission/refusal controls | ✓ VERIFIED | Same-future-run equivalence at `test_state_fork.c:1965–1973`; omission proof at 1879; generated cut categories in `state-forks.json`; all tests and 21 shards pass. |
| `tests/test_cgb_ppu_boundary.c`, `tests/data/cgb-ppu-baseline.json`, `tests/scripts/verify-cgb-ppu-boundary.py` | Immutable CGB boundary observer/comparator | ✓ VERIFIED | Registered at `tests/CMakeLists.txt:3425–3441`; both modes pass. |
| `tests/measure_ppu.c`, `tests/data/ppu-cost-workload.json`, `tests/scripts/verify-ppu-cost.py` | Fixed DMG workload with source-bound measurement | ✓ VERIFIED | Manifest pins `verify-ppu-cost.py` blob `9ccc437f…` matching merged tree; real Cachegrind receipt verified. |
| `tests/scripts/run-ppu-cost.sh`, `tests/scripts/verify-ppu-cost.py`, `.github/workflows/ci.yml` | Unchanged legacy gate plus supplemental Linux cost lane | ✓ VERIFIED | Legacy pass + supplemental pass in the same hosted run; unchanged limits blob. |
| `tests/scripts/verify-ppu-qualification.py`, `28-EVIDENCE.md`, `docs/ppu-corpus.md`, `docs/support/unreleased.md` | Source-bound report, corpus history, exclusions, scope limits | ✓ VERIFIED | `--check-final` passes; report/limits preserved; documentation controls pass. |
| `tests/scripts/run-ppu-qualification.py` | Exact-head suite collector and receipt assembler | ✓ VERIFIED | Suite receipt `synthetic:false`, `outcome:success`, run 48442061040, workflow SHA 5c8bfbd4. |
| `build/phase28/qualification-recovery/d347-qualification/final-receipt.json` | Independently validated final receipt | ✓ VERIFIED | 361 KB receipt, 2,007 results, 24 artifacts, checker exit 0. |
| `28-06-SUMMARY.md`, `28-UAT.md` | Automated closure | ✗ MISSING | Absent from merged main; plan requires them after readback. |
| `merged-main-source-projection.json` | Merged-main source/report/policy proof | ✗ MISSING | Not persisted; substance independently re-proven by empty `git diff` and `--check-final`. |

### Key Link Verification

| From | To | Via | Status | Details |
|---|---|---|---|---|
| `tests/CMakeLists.txt` | `tests/test_state_fork.c` | `state_fetch_forks` / `state_fetch_omission_controls` | ✓ WIRED | Registered at 5634–5648; both pass in the 2,007 suite. |
| `tests/CMakeLists.txt` | `tests/test_cgb_ppu_boundary.c` | `cgb_ppu_boundary` / `_controls` | ✓ WIRED | Registered at 3425–3441; both pass. |
| `tests/CMakeLists.txt` | `verify-ppu-cost.py` | `ppu_cost_workload` / `_controls` | ✓ WIRED | Registered at 1601–1609; both pass against the merged pins. |
| `tests/scripts/run-ppu-qualification.py` | `verify-ppu-qualification.py` | final receipt validation | ✓ WIRED | Suite receipt produced by run 48442061040; `--check-final` exits 0. |
| `verify-ppu-qualification.py` | `verify-perf-gate.py` | legacy receipt validation | ✓ WIRED | Legacy receipt validated and reachable from the final receipt. |
| `verify-uat-closure.py` | `28-06-SUMMARY.md` / `28-UAT.md` | closure generation | ✗ NOT COMPLETED | Targets absent; closure never ran. |

### Data-Flow Trace (Level 4)

Not applicable: this phase delivers a C core, test harnesses, and evidence artifacts; no rendered dynamic data. The qualification result is sourced from the retained hosted CTest run and real Cachegrind outputs, not a static fallback.

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|---|---|---|---|
| Final receipt verifies at the qualified revision | `python3 -I tests/scripts/verify-ppu-qualification.py --check-final --rev 5c8bfbd4… --receipt …/final-receipt.json --artifact-dir …` | `final pass rev=5c8bfbd4… source_paths=63 suite=2007 artifacts=24` | ✓ PASS |
| JUnit has no failures or skips | parse `suite-junit.xml` | `tests=2007 failures=0 skipped=0`, 0 failing testcases | ✓ PASS |
| Merged tree equals qualified tree | `git diff 5c8bfbd4 3827ca1e` | empty (0 files) | ✓ PASS |
| Receipt inventory equals results | JSON cross-check | 2,007 names, sets identical | ✓ PASS |

No local suite, Cachegrind run, build, or hosted operation was started by this verification.

### Probe Execution

Not applicable. The phase declares no `probe-*.sh`; the qualification is a CTest + Cachegrind receipt, exercised above.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|---|---|---|---|---|
| PPU-07 | 28-01, 28-06 | In-flight state continuation and transactional validation across fetch/FIFO/window/object | ✓ DELIVERED (record: Pending) | Receipt `continuation_results` 4/4 pass; omission controls pass; fields at `src/core/gabbaboy.c:926–946,1075–1097`; `tests/test_state_fork.c:1879,1965–1973`. Not yet marked Complete in `REQUIREMENTS.md:23`. |
| PPU-08 | 28-02, 28-06 | CGB path unchanged and CGB regression controls pass at final head | ✓ DELIVERED (record: Pending) | Receipt `cgb_results` 2/2 pass; `tests/CMakeLists.txt:3425–3441`. Not yet marked Complete at `REQUIREMENTS.md:24`. |
| PPU-09 | 28-03, 28-04, 28-06 | Unchanged deterministic Cachegrind limit plus fixed PPU-heavy workload identity/work/Ir | ✓ DELIVERED (record: Pending) | Legacy receipt pass with unchanged limits blob; supplemental receipt Ir=268,793,715 ×2, digest, tree, process statuses. Not yet marked Complete at `REQUIREMENTS.md:25`. |
| PPU-10 | 28-05, 28-06 | Published documentation identifies corpus/model/results, preserves v0.4 gaps and Acid2, no overclaims | ✓ DELIVERED (record: Pending) | Documentation controls all pass; limits preserved at `docs/ppu-corpus.md:3,30–42` and `docs/support/unreleased.md` Phase 28 section. Advisory stale wording noted above. Not yet marked Complete at `REQUIREMENTS.md:26`. |

No other phase requirement maps to Phase 28. The four requirements are implemented and qualified; only their recorded status is outstanding.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|---|---:|---|---|---|
| — | — | No `TBD`/`FIXME`/`XXX`/`TODO`/`HACK`/`PLACEHOLDER` markers in the changed implementation, tests, or checkers. | — | No blocker. |

### Human Verification Required

None. This phase is deterministic software evidence; no gameplay, perceptual, physical-hardware, or owner judgment is used. Zero human checkpoints, consistent with the project's automation policy.

### Gaps Summary

The Phase 28 goal is achieved at merged `main`: the exact-head hosted suite is 2,007/2,007 green, the four continuation cuts and their omission controls pass, both CGB software modes pass, and both the unchanged legacy cost gate and the real supplemental Cachegrind workload pass with binding identity and output digests. The repository's own final-receipt checker passes on the receipt whose `source_tree_digest` equals merged `main`'s tree, and the merged tree is byte-identical to the qualified PR head.

What remains is completion bookkeeping, not implementation. `REQUIREMENTS.md` still records PPU-07–PPU-10 as Pending, ROADMAP/STATE/state.json still call Phase 28 incomplete and route from the old D-333/D-340 stops, and Plan 28-06's required `28-06-SUMMARY.md` and `28-UAT.md` were never generated after the protected readback. These must be closed before the v0.5 milestone closeout; no code, test, cost, or scope-limit gap blocks it.

---

_Verified: 2026-12-10T03:50:30Z_
_Verifier: Claude (gsd-verifier)_
