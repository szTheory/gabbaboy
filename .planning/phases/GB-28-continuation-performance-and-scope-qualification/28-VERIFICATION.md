---
phase: GB-28-continuation-performance-and-scope-qualification
verified: 2026-12-10T04:11:16Z
status: passed
score: 8/8 must-haves verified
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
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-SUMMARY.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-07-PLAN.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-07-SUMMARY.md
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-UAT.md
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
covered_digest: "v4:sha256:db2f61dcdfcbabbf9abc1e6bdf9ed760eda81a83328c4766c4d61664803dc013"
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: gaps_found
  previous_score: 7/8
  gaps_closed:
    - "Requirement traceability records PPU-07 through PPU-10 as complete after the protected handoff."
    - "The phase plan's own closure artifacts (28-06-SUMMARY.md and shared-checker 28-UAT.md) exist and pass their schemas."
  gaps_remaining: []
  regressions: []
advisory:
  - finding: "docs/ppu-corpus.md:38,40 and docs/support/unreleased.md:55-57,63 still say no real Cachegrind run occurred and name build/phase28/qualification-hosted/final-receipt.json, which does not exist; the passing receipt is at build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/final-receipt.json."
    category: documentation
    reason: "Both documents are bound source_paths of the passing receipt; editing them after qualification would invalidate the exact receipt that proves the phase. The passing receipt supersedes the pre-receipt wording. A follow-up may record the receipt location without rewriting the frozen qualification inputs."
    evidence_status: "observed in the merged tree and bound by the receipt's source_paths"
human_verification: []
---

# Phase 28: Continuation, Performance, and Scope Qualification — Verification Report

**Phase Goal:** Embedders can rely on the new DMG pipeline's continuation and declared model results, with measured cost and explicit evidence limits.

**Verified:** 2026-12-10T04:11:16Z
**Status:** passed
**Re-verification:** Yes — after the bookkeeping closeout (28-06-SUMMARY.md, 28-UAT.md, merged-main projection, and requirement/roadmap traceability).
**Qualified revision:** `5c8bfbd473d9c02bb8723400f394a39847130151` (PR head); **merged main:** `3827ca1ee5d2bc902aacad83da57b41ae3ea9a54`; `git diff 5c8bfbd4 3827ca1e` is empty and both resolve to Git tree `3083044733c88e2fcbb0df120d0de9f48f6d9ab8`.

The prior report's implementation truths (1–7) remain verified and regress cleanly. The one remaining failed truth (bookkeeping/traceability) is now closed: PPU-07 through PPU-10 are marked Complete in `REQUIREMENTS.md`, Phase 28 is Complete in `ROADMAP.md`, `28-06-SUMMARY.md` and the shared-checker `28-UAT.md` exist and pass their validators, and the merged-main source projection is retained. The phase goal is achieved.

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|---|---|---|
| 1 | The complete integrated suite passes at the exact final qualification revision. | ✓ VERIFIED | `final-receipt.json` binds 2,007 identical `suite_inventory`/`suite_results` names, all `pass`; `suite-junit.xml` has 2,007 `<testcase>` entries with `tests=2007 failures=0 skipped=0`. |
| 2 | All declared DMG continuation cuts and refusal controls preserve continuation at the final head. | ✓ VERIFIED | Receipt `continuation_results`: `background_fetch`, `fifo_push`, `window_restart`, `object_fetch` all `pass` via `state_fetch_forks` + `state_fetch_omission_controls`; omission proof at `tests/test_state_fork.c:1879`, future-equivalence at `1965–1973`. |
| 3 | Focused CGB regression controls pass at the final head. | ✓ VERIFIED | Receipt `cgb_results`: `cgb_native`, `dmg_compatibility` both `pass`; `cgb_ppu_boundary`/`_controls` registered at `tests/CMakeLists.txt:3425–3441`. |
| 4 | The fixed PPU workload, unchanged legacy cost gate, and supplemental cost evidence qualify at the final head. | ✓ VERIFIED | `legacy_perf_receipt.status=pass`; supplemental receipt: `ir_min=ir_max=268,793,715`, `ir_repeats=2`, `ir_variation=0`, pixel digest `c29d7541137edbe5`, all 9 `process_status` exit 0, `completion_status=complete`. |
| 5 | Support documentation and evidence contracts preserve the exact historical corpus, accepted gaps, and evidence limits. | ✓ VERIFIED | `docs/ppu-corpus.md:3,30–42` keeps four Mooneye inputs, five Mealybug exclusions, and the v0.4/Acid2 no-overclaim limits; the 2,007-test suite includes the support/ledger/corpus controls. |
| 6 | A contract-only report pass remains distinguishable from final-head qualification. | ✓ VERIFIED | `verify-ppu-qualification.py --check-final --rev 5c8bfbd4` prints `final pass rev=5c8bfbd4… source_paths=63 suite=2007 artifacts=24` (exit 0); the report still declares `contract_only_is_final_qualification: false`. |
| 7 | Continuation, CGB, legacy cost, and supplemental cost results are assembled against the same exact source and report. | ✓ VERIFIED | Receipt `final_revision=5c8bfbd4…`; `build_identity.source_git_tree=30830447…` equals merged `3827ca1e^{tree}`; `report_blob=b6eb67b4…` equals merged `28-EVIDENCE.md` blob `b6eb67b458911fab778dc85aedefdf954b2d684d`; 24 raw artifact hashes validated by the checker. |
| 8 | Automated final closure records observed software evidence and completes requirement traceability. | ✓ VERIFIED | `REQUIREMENTS.md:23–26` PPU-07..PPU-10 `[x]` and `:55–58` Complete; `ROADMAP.md:13,35,137,154` Phase 28 complete; `28-06-SUMMARY.md` passes `verify-summary-coverage.py` (7 files, 30 entries); `28-UAT.md` passes `verify-uat-closure.py` (`automated=30 human=0 gaps=0`); merged-main projection records `candidate_sha`, `merged_main_sha`, and `empty_tree_diff=true`. |

**Score:** 8/8 truths verified (0 present-but-behavior-unverified).

### Deferred Items

None. Phase 28 is the last v0.5 phase; no later phase could legitimately own these items.

### Advisory (New Scope, Unevidenced)

| # | Finding | Category | Why Advisory |
|---|---|---|---|
| 1 | `docs/ppu-corpus.md:38,40` / `docs/support/unreleased.md:55-57,63` still describe the pre-receipt contract and name the nonexistent `build/phase28/qualification-hosted/final-receipt.json`. | documentation | Both files are bound `source_paths` of the passing receipt; editing them now invalidates the exact qualification. The passing d347 receipt supersedes the wording. |

### Required Artifacts

| Artifact | Expected | Status | Details |
|---|---|---|---|
| `src/core/gabbaboy.c`, `src/core/gabbaboy_test.h` | Serialize/validate DMG in-flight fetch/FIFO/window/object fields | ✓ VERIFIED | Descriptors at `gabbaboy.c:926–928` (`ppu_fifo*`), fields `ppu_fetch_stage`/`ppu_object_fetch_stage`/`ppu_dmg_fetch_owner` at `552–676`; loader validation paths exercised by the codec tests. |
| `tests/test_state_fork.c`, `tests/data/state-forks.json`, `tests/scripts/verify-state-forks.py` | Public continuation cuts and omission/refusal controls | ✓ VERIFIED | Future-equivalence at `test_state_fork.c:1965–1973`; omission proof at `1879`; all cuts and 21 matrix shards pass in the 2,007 suite. |
| `tests/test_cgb_ppu_boundary.c`, `tests/data/cgb-ppu-baseline.json`, `tests/scripts/verify-cgb-ppu-boundary.py` | Immutable CGB boundary observer/comparator | ✓ VERIFIED | Registered at `tests/CMakeLists.txt:3425–3441`; both modes pass. |
| `tests/measure_ppu.c`, `tests/data/ppu-cost-workload.json`, `tests/scripts/verify-ppu-cost.py` | Fixed DMG workload with source-bound measurement | ✓ VERIFIED | `ppu_cost_workload`/`_controls` registered at `tests/CMakeLists.txt:1601–1609`; real Cachegrind receipt verified. |
| `tests/scripts/run-ppu-cost.sh`, `tests/scripts/verify-ppu-cost.py`, `.github/workflows/ci.yml` | Unchanged legacy gate plus supplemental Linux cost lane | ✓ VERIFIED | Legacy pass + supplemental pass in the same hosted run; unchanged limits. |
| `tests/scripts/run-ppu-qualification.py`, `tests/scripts/verify-ppu-qualification.py` | Exact-head collector and independent verifier | ✓ VERIFIED | Suite receipt `synthetic:false`; `--check-final` exits 0. |
| `28-EVIDENCE.md`, `docs/ppu-corpus.md`, `docs/support/unreleased.md` | Source-bound report, corpus history, exclusions, scope limits | ✓ VERIFIED | Report blob equals merged blob; contract controls preserved. |
| `28-06-SUMMARY.md` | Plan closure with GSD block-schema coverage | ✓ VERIFIED | `verify-summary-coverage.py`: `summary-coverage pass files=7 entries=30`. |
| `28-UAT.md` | Shared-checker closure | ✓ VERIFIED | `verify-uat-closure.py`: `uat-closure pass automated=30 human=0 gaps=0`. |
| `merged-main-source-projection.json` | Merged-main source/report proof | ✓ VERIFIED | Present in the main checkout working tree (gitignored `build/`): `candidate_sha=5c8bfbd4`, `merged_main_sha=3827ca1e`, both trees `30830447…`, `empty_tree_diff=true`, `report_blob=b6eb67b4…`. |

### Key Link Verification

| From | To | Via | Status | Details |
|---|---|---|---|---|
| `tests/CMakeLists.txt` | `tests/test_state_fork.c` | `state_fetch_forks` / `state_fetch_omission_controls` | ✓ WIRED | Registered and passing in the 2,007 suite. |
| `tests/CMakeLists.txt` | `tests/test_cgb_ppu_boundary.c` | `cgb_ppu_boundary` / `_controls` | ✓ WIRED | Registered at `3425–3441`; both pass. |
| `tests/CMakeLists.txt` | `verify-ppu-cost.py` | `ppu_cost_workload` / `_controls` | ✓ WIRED | Registered at `1601–1609`; both pass. |
| `run-ppu-qualification.py` | `verify-ppu-qualification.py` | final receipt validation | ✓ WIRED | `--check-final` exits 0 on the d347 receipt. |
| `verify-ppu-qualification.py` | `verify-perf-gate.py` | legacy receipt validation | ✓ WIRED | Legacy receipt validated and reachable from the final receipt. |
| `verify-uat-closure.py` | `28-06-SUMMARY.md` / `28-UAT.md` | closure generation/check | ✓ WIRED | `28-UAT.md` regenerates/checks to 30 automated, 0 human, 0 gaps. |

### Data-Flow Trace (Level 4)

Not applicable: this phase delivers a C core, test harnesses, and evidence artifacts; no rendered dynamic data. Qualification results are sourced from the retained hosted CTest run and real Cachegrind outputs, not a static fallback.

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|---|---|---|---|
| Final receipt verifies at the qualified revision | `verify-ppu-qualification.py --check-final --rev 5c8bfbd4 --receipt <d347>/final-receipt.json --artifact-dir <d347>` | `final pass rev=5c8bfbd4… source_paths=63 suite=2007 artifacts=24` | ✓ PASS |
| SUMMARY coverage schema | `verify-summary-coverage.py --phases-dir .planning/phases --since 28` | `summary-coverage pass files=7 entries=30` | ✓ PASS |
| UAT closure schema | `verify-uat-closure.py <phase-dir>` | `uat-closure pass automated=30 human=0 gaps=0` | ✓ PASS |
| Merged tree equals qualified tree | `git diff 5c8bfbd4 3827ca1e` / tree hashes | empty diff; both `30830447…` | ✓ PASS |
| Receipt suite inventory = results | receipt cross-check | 2,007 names, all `pass`; JUnit 2,007 testcases, 0 failures | ✓ PASS |

No local suite, Cachegrind run, build, or hosted operation was started by this verification.

### Probe Execution

Not applicable. The phase declares no `probe-*.sh`; the qualification is a CTest + Cachegrind receipt, exercised above.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|---|---|---|---|---|
| PPU-07 | 28-01, 28-06 | In-flight state continuation and transactional validation across fetch/FIFO/window/object | ✓ SATISFIED (Complete) | Receipt `continuation_results` 4/4 pass; omission controls pass; `REQUIREMENTS.md:23,55` Complete. |
| PPU-08 | 28-02, 28-06 | CGB path unchanged and CGB regression controls pass at final head | ✓ SATISFIED (Complete) | Receipt `cgb_results` 2/2 pass; `REQUIREMENTS.md:24,56` Complete. |
| PPU-09 | 28-03, 28-04, 28-06 | Unchanged deterministic Cachegrind limit plus fixed PPU-heavy workload identity/work/Ir | ✓ SATISFIED (Complete) | Legacy pass; supplemental Ir 268,793,715 ×2, variation 0; `REQUIREMENTS.md:25,57` Complete. |
| PPU-10 | 28-05, 28-06 | Published documentation identifies corpus/model/results, preserves v0.4 gaps and Acid2, no overclaims | ✓ SATISFIED (Complete) | Documentation controls pass; limits preserved; advisory stale wording noted; `REQUIREMENTS.md:26,58` Complete. |

No other phase requirement maps to Phase 28.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|---|---:|---|---|---|
| — | — | No `TBD`/`FIXME`/`XXX`/`TODO`/`HACK`/`PLACEHOLDER` markers in the changed implementation, tests, or checkers. | — | No blocker. |

### Human Verification Required

None. This phase is deterministic software evidence; no gameplay, perceptual, physical-hardware, or owner judgment is used. Zero human checkpoints, consistent with D-069.

### Gaps Summary

None. The Phase 28 goal is achieved at merged `main`: the exact-head hosted suite is 2,007/2,007 green, the four continuation cuts and their omission controls pass, both CGB software modes pass, and both the unchanged legacy cost gate and the real supplemental Cachegrind workload pass with binding identity and output digests. The repository's own final-receipt checker passes on the receipt whose `source_git_tree` equals merged `main`'s tree, and the merged tree is byte-identical to the qualified PR head.

The bookkeeping gaps from the prior report are closed: requirement traceability marks PPU-07..PPU-10 Complete, ROADMAP records Phase 28 complete, and the plan's `28-06-SUMMARY.md` and shared-checker `28-UAT.md` exist and pass their validators. `STATE.md`/`state.json` intentionally remain at `in_progress`; advancing them is the native ``phase.complete`` transition that this passing verification now unblocks, not a verifier obligation.

---

_Verified: 2026-12-10T04:11:16Z_
_Verifier: Claude (gsd-verifier)_
