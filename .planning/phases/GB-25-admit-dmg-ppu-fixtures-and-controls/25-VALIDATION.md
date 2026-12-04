---
phase: "GB-25"
slug: "admit-dmg-ppu-fixtures-and-controls"
status: validated
nyquist_compliant: true
wave_0_complete: true
created: "2026-12-02"
updated: "2026-12-04"
---

# Phase GB-25 — D-297 validation record

D-297 authorizes exactly four pinned Mooneye timing cases. The original 25-01 source refusal at 0/9 remains unchanged historical evidence; all five Mealybug identities remain excluded/unqualified, outside active denominators. Plans 25-02 through 25-06 completed the four-case admission, controls, and evidence work. The retained one-shot result is 4/4 eligible and executed, 0/4 passed; it is an honest non-pass renderer observation, not a renderer qualification. No external ROM was run during this validation audit.

This map was reconciled against all six plan summaries and the generated UAT closure. A fresh focused selection at docs-only HEAD `593dea8b9b380f13fc6c59e32c5758b94a1daf30` passed all 18 `ppu_*` CTests. At the same immutable revision, `--check-evidence` and `--check-boundaries` passed. No behavioral coverage gap remained, so this audit added no new test file. The complete ordinary suite result remains the recorded 1,958/1,958 pass at implementation head `6968b422d550be35e01f32dafcfcc5c5a6903cad`; it was not repeated.

`status: validated` describes this automated validation map only. It does not change requirement tracking, complete the phase's protected PR/review/check/merge handoff, or qualify the renderer; those boundaries and the 0/4 result remain as recorded.

## Infrastructure and result separation

Use existing C17, CMake/CTest phase1 and Python standard library. Configure/build paths are grounded in CMakePresets.json: build/tests/test_ppu_corpus and build/tests/test_ppu. No new package, PNG decoder, RGBDS or ordinary-test WLA-DX requirement. Every --rev resolves to a full lowercase immutable SHA with git rev-parse HEAD; literal HEAD is rejected by the existing checker.

Ordinary CTests must all pass: protocol controls prove classification/reporting, owned controls prove independent original software expectations, and existing regressions preserve behavior. **Do not register a raw corpus CTest during Phase 25.** The actual baseline is explicitly invoked separately; a fail/timeout remains nonzero with a complete durable ledger. It is never passing, skipped, WILL_FAIL or exempted from a failed ordinary test suite. Report/evidence validation proves identity and honesty, not renderer correctness.

## Task-level sampling map

Commands assume repository root. Status distinguishes passing controls from the retained non-pass external observation; the latter is never described as a test pass. Full command bodies and failure directions are in their task plans.

| Task | Requirement / threat | Concrete automated command | Failure direction / evidence | Status |
|---|---|---|---|---|
| 02/1 source tracer | PPU-01/02; T-25-04 | `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission --candidate-root . --stage source` | Four active source records and five excluded identities are checked; missing bindings and excluded promotion are rejected | Pass in Plan 25-02; immutable admission reports exactly 4/4 eligible |
| 02/2 explicit reproduction | PPU-01; T-25-04 | `bash -n tests/scripts/reproduce-ppu-mooneye.sh && bash tests/scripts/reproduce-ppu-mooneye.sh --self-test-recipe && bash tests/scripts/reproduce-ppu-mooneye.sh --candidate-repeat-check && bash tests/scripts/reproduce-ppu-mooneye.sh --compare` | Pin mismatch, unequal repeats, recipe mutation, or measured output drift blocks | Pass in Plan 25-02; two clean builds matched and committed payload digests matched reproduction |
| 02/3 runner | PPU-01/02; T-25-05 | `cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu_corpus && python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-runner-tracer --runner build/tests/test_ppu_corpus && python3 -I tests/scripts/verify-ppu-fixtures.py --check-admission --rev 7549c348c8dfc24d7aeb7665f0907295b63ff732` | The owned tracer and immutable 4/4 admission pass; raw non-pass results remain nonzero | Pass in Plan 25-02; raw outcome protocol remains separate from synthetic controls |
| 03/1 outcomes | PPU-02; T-25-06/07 | `ctest --test-dir build --output-on-failure --no-tests=error -R '^ppu_protocol_(runner|outcome)_controls$'` | Pass requires all six classifications, both timeout paths, complete identities, and exact exit behavior | Pass in Plan 25-03 and in the focused 18-test audit run |
| 03/2 parser/report | PPU-02; T-25-06/07 | `ctest --test-dir build --output-on-failure --no-tests=error -R '^ppu_protocol_(parser|report)_controls$'` | Lost/promoted IDs, forged totals, malformed input, and broken atomic replacement are rejected | Pass in Plan 25-03 and in the focused 18-test audit run |
| 03/3 owned expectations | PPU-02; T-25-06 | `ctest --test-dir build --output-on-failure --no-tests=error -R '^ppu_owned_(pixel|boundary)_controls$'` | Hand-authored pixel/timeline expectations pass and causal shade/priority/timestamp mutations fail | Pass in Plan 25-03 and in the focused 18-test audit run; software controls only |
| 04/1 packaging | PPU-01/02; T-25-08/09 | `python3 -I tests/scripts/verify-ppu-fixtures.py --check-packaging --rev 54f338671f36ec2a8c7fbbdd31ff042dacfe1bf8 --build-dir build --install-prefix build/ppu/packaging-install` | Exact archive bindings and actual installed-file exclusion are required | Pass in Plan 25-04; archive had 13 files and consumer install had 19 permitted files |
| 04/2 boundaries/offline | PPU-01/02; T-25-08/09 | `python3 -I tests/scripts/verify-ppu-fixtures.py --check-boundaries --rev 593dea8b9b380f13fc6c59e32c5758b94a1daf30` and `ctest --test-dir build --output-on-failure --no-tests=error -R '^ppu_protocol_(offline|boundary)_controls$'` | Immutable CPU/timer/core/CGB/v0.4 changes and the exercised prohibited tool/network routes are rejected | Pass at current audit HEAD; direct boundary check passed and both focused controls passed |
| 05/1 raw baseline | PPU-01/02; T-25-10 | The single command is recorded in `25-EVIDENCE.md`; do not replay it | Four rows must remain complete and actual exits/outcomes truthful; renderer failures remain nonzero | Observed non-pass once: 4/4 eligible and executed, 0/4 passed; 2 timeouts, 2 failures; raw and report-check exits were 1. Not a green test and never CTest |
| 05/1 evidence | PPU-01/02; T-25-10 | `python3 -I tests/scripts/verify-ppu-fixtures.py --check-evidence --rev 593dea8b9b380f13fc6c59e32c5758b94a1daf30` | Exact input/result identities and result claims must validate without changing the stored baseline | Pass at current audit HEAD; retains the original one-shot non-pass record |
| 05/2 ordinary suite | PPU-01/02; T-25-10 | `ctest --preset phase1 --output-on-failure --no-tests=error` | All registered controls/regressions must pass; raw corpus must not be hidden, skipped, inverted, or registered | Pass at implementation head `6968b422`; 1,958 passed, 0 failed, 0 not run; not repeated in this audit |
| 06/1 historical sources and notices | PPU-01/02; T-25-11 | Six focused immutable-source and notice CTests | Exact historical bytes and current notice/checker alternatives pass; altered bytes, anchors, and identities refuse | Pass, 6/6 in Plan 25-06 |
| 06/2 planning labels and metadata inventory | PPU-01/02; T-25-12 | Direct path/label/inventory controls plus `planning_labels`, `planning_labels_controls`, `plan_cap`, `planning_hygiene_controls`, and `state_fork_inventory_controls` | Exact known PPU modes are classified; malformed argv remains conservative; PPU metadata does not enter continuation execution | Pass, 5/5 CTests; inventory self-test reports 4 active, 5 excluded, and 153 continuation cases |
| 06/3 compatibility and full ordinary suite | PPU-01/02; T-25-13 | State-pin/inventory pair, `ctest --preset phase1 --output-on-failure --no-tests=error -R '^state_fork_'`, complete `phase1` CTest, evidence and boundary checks | Exact release base and complete suite pass; raw baseline bytes/results remain unchanged | Pass: 3/3 focused, 38/38 state-fork, 1,958/1,958 full suite at implementation head `6968b422` |

Historical checks from 25-01 remain historical, including its exact nine-ID refusal controls and source gate. The future four-active/five-excluded checker must not reinterpret their original denominator. Old source-only synthetic payload positives do not prove ROM admission/execution.

## Finite budgets and negative controls

02/1 fixes source-supported half-dot policies: two interrupt timing cases 1,123,584 each; SCX/HBlank 11,235,840; sprite timing 56,179,200. Parent wall limit is 60 seconds per case. A timeout is truthful timeout, never a request for an automatic larger cap. Raw child output and ledger are each at most 256 KiB; reasons at most 256 characters. Every new named CTest has a finite timeout; the metadata-only inventory control uses 30 seconds. Production full corpus is at most four per-case wall limits plus bounded validation/publication overhead. Reproduction remains explicit and separate from normal testing.

Required negatives cover excluded promotion, missing/duplicate IDs, altered source/tool/notice/output identity, unequal repeat builds, changed signature/shade/priority/timestamp, invalid/wrong-model/missing inputs, emulated and parent timeout, hostile JSON/counts and atomic publication. Expected pixels/timestamps are independently authored from original guest bytes and named current supported rules; no captured actual output becomes its own oracle. Fetch-latched/variable-transfer implementation belongs to Phases 26/27.

## Wave 0 and evidence gates

- [x] Existing source-audit infrastructure and original nine-ID refusal history exist.
- [x] D-297 candidate source contract and exact four-active/five-excluded controls pass.
- [x] Four repeat-built ROMs, exact hashes/notices/protocol and both finite budgets qualify; admission is exactly 4/4.
- [x] Runner and strict parser/publication controls pass; five exclusions cannot be promoted.
- [x] Independent original pixel/fetch, scroll, window, object, palette/priority and boundary controls pass with causal negatives.
- [x] Actual immutable archive/install/offline and preserved CPU/timer/core/CGB/v0.4 boundaries pass.
- [x] Explicit raw baseline retains 4/4 executed rows and honest actual status; durable evidence validates.
- [x] All ordinary registered tests pass; summaries use GSD block coverage; generated UAT closure passes after summaries exist.

Every future summary coverage entry has block fields id, description, human_judgment: false, verification with allowed kind unit/integration/e2e/automated_ui/other, concrete ref and status: pass; no flow maps, ctest kind or inline comments. Preserve the original halted 25-01 summary. Use `python3 -I tests/scripts/verify-uat-closure.py .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls --write .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-UAT-EVIDENCE.md` and its `--self-test` after summaries exist; do not invent manual UAT. Protected PR exact-head review, required contexts and server merge are separate downstream acceptance gates.

## Scope, assumptions and sign-off

The full GOAL/REQ/RESEARCH/CONTEXT audit and dependency graph are in 25-PLAN-COVERAGE.md. Five ordinary plans plus the reserved sixth slot remain unchanged, with at most two review-fix rounds and one gap round; no spent allowance is renewed. The narrow seven-file 02/2 recipe/output exception changes only generic task sizing. Preserve fixed budgets, disabled auto flags, all v0.4 accepted gaps/archive bytes, CGB scope and no hardware claims. Each executor stops this phase before another begins; the orchestrator owns the authorized D-297 autonomous boundary.

No SPEC exists. This validation map now records completed implementation checks and the later Plan 25-06 integration repair. The Plan 25-05 result records exact four-case admission, source-bound reproduction and the complete one-shot software observation; it does not establish physical-hardware results. The five Mealybug rights/model gaps remain explicit exclusions, not unresolved active requirements.

## Plan 25-05 execution results

The source-bound four-case report is complete, and the committed evidence check passes at implementation/evidence candidate `7e6618d097286107db16f259db9041ed8104c91b`. It confirms 4/4 eligible and executed, 0/4 passed, and preserves the non-pass result. The one-shot external `--run` was not repeated.

The first completed full ordinary suite was run at `7e6618d097286107db16f259db9041ed8104c91b` with the permission required for the trusted validator's temporary Git worktree. It completed in 2,472.07 seconds with exit 8: 1,910 passed, 26 failed, and 21 were not run because their prerequisites failed. This remains the original gap source; the fresh passing suite after the Plan 25-06 repairs is recorded below. `v02_delivery_controls` passed under the elevated run; its earlier default-sandbox Git worktree denial and successful isolated elevated diagnostic remain separate environment evidence.

The 26 failing tests were:

- `v02_support_ledger`, `v02_support_ledger_controls`: the active v0.4 ledger producer `852f0c12224f7310d745a5d93713fcc668273001` is not available in the local Git object store.
- `no_phase_paths`: the initial failed suite found an internal planning path in the public PPU corpus page. That link was removed; the scanner then exposed the distinct inventory overage documented here. Plan 25-06 later reconciled the measured hits, and its path-lint controls passed as recorded below.
- `phase22_evidence_contract`: exact source-package boundary changed at `THIRD_PARTY_NOTICES.md` after the newly required PPU license rows.
- `workflow_policy_coverage_controls`: the release recovery fixture checker no longer matches the exact D-209 overlay of its tagged trusted snapshot.
- `planning_labels`: `ppu_protocol_admission_controls` reads planning inputs but is missing the `planning` label.
- `plan_cap`: archived GB-20 through GB-24 planning directories do not match active roadmap headings.
- `state_pin_planning`: changed pins/tokens lack an exact immutable-base compatibility disposition.
- `state_fork_matrix_shard_0` through `state_fork_matrix_shard_15`: the immutable fixture union does not include the newly admitted `fixtures/ppu/manifest.json`.
- `release_lifecycle_post_tag_recovery_controls`: its pinned producer revision `40a70f3f63c9b18e96a94d61ecbd13dd09d3a01c` does not contain `tests/scripts/verify-v02-adoption.py`.

The 21 not-run tests were `state_portable_pins`; `state_fork_matrix`, `state_fork_census`, `state_fork_census_controls`, and `state_fork_mutant_controls`; all 16 `state_fork_mutants_shard_*`; and `state_fork_mutants`. They were blocked by the failed `state_pin_planning` or `state_fork_matrix_shard_*` prerequisites. The full output is retained in ignored `build/Testing/Temporary/LastTest.log`; the exact non-pass inventory is in `build/Testing/Temporary/LastTestsFailed.log`.

At this initial failed-suite head, these cross-phase integration failures were not treated as passing exceptions and the ordinary-suite gate remained open. Plan 25-06 resolved the recorded integration failures and completed the fresh ordinary suite below. At the time of the initial run, `build/ppu/packaging-install`, `build/ppu/offline-controls-*`, and the trusted-validator temporary Git worktree were absent, and no task-owned process remained.

## Plan 25-05 execution record

### One-shot baseline

The single authorized `--run` invocation completed at committed implementation revision `9e7458fdf93b458786cc3b2abf35aa74cb0f75f1`: 4/4 eligible and executed, 0 passed, 2 timed out and 2 reported the expected source assertion-failure signature. The raw command returned 1, and `--check-report` returned 1 while validating the complete truthful non-pass ledger. The report is retained as `25-BASELINE.json`; no corpus rerun is authorized or planned.

### First full-suite attempt and bounded integration correction

The first ordinary `phase1` CTest attempt was interrupted after about nine minutes at approximately test 880 of 1,957. It was not a completed suite result. The first observed failure was test 591, `v02_adoption_docs`, with `notice-fixture-missing:ppu`; the 199 `phase23_docs_controls_shard_*` failures repeated the same missing `fixtures/ppu/LICENSE.txt` contract after PPU's manifest made that fixture directory visible. Other notice-dependent v0.2 contracts also reported that PPU was absent from the notice inventory. The evidence and timing are retained here; the partial CTest log remains under ignored `build/Testing/Temporary/` and is not source evidence.

The run also exposed test 810, `v02_delivery_controls`, as a separate environment issue. Its exact diagnostic was `REJECT judge-checkout: trusted judge repository cannot check out the source commit`. An isolated low-level reproduction of its trusted-validator `git worktree add --detach` exited 128 in the default sandbox with `fatal: could not create leading directories of '.git/worktrees/tree': Operation not permitted`. The same exact checkout succeeded with the narrowly elevated permission; `git worktree remove` succeeded and the diagnostic temporary parent was removed and verified absent. This distinguishes sandbox denial of writes under `.git/worktrees` from a missing commit, dirty checkout, build output, or denied temporary directory. Run the one fresh full suite with permission limited to this required Git worktree operation, and retain the default-sandbox failure and elevated diagnostic success as separate evidence.

The narrow file-scope adjustment is recorded in `25-PLAN-EXCEPTION.md`: copy the pinned Mooneye license into PPU's required per-directory notice location, add exact manifest/license digests to the existing notice tables, and extend only the existing exact PPU metadata/archive inventory. It does not alter emulator behavior, ROM identities, execution results, budgets, or phase-plan allowances.

The focused adoption docs checker passed all 490 current checks after the notice-table rows were added. The repository fixture-admission check then found a second exact integration contract: the historical Acid2 admission pin only allowed its one reviewed status-line update in `THIRD_PARTY_NOTICES.md`. The Plan 25-05 adjustment extends that existing overlay with only the exact PPU material and digest rows, pins the resulting complete notice bytes, and retains negative checks for altered PPU digests and unrelated notice edits. This preserves the prior D-209 snapshot and rejects any other index change.

Security remains enforced, with fresh plan threat IDs T-25-04 through T-25-10 and recurring T-25-SC; historical T-25-01 through T-25-03 are unchanged. No user fixture inspection, hardware activity, author contact or replacement search was needed.

## Plan 25-06 execution results

The Phase 25 gap plan completed at implementation head `6968b422d550be35e01f32dafcfcc5c5a6903cad`. Its exact state compatibility disposition matched base `6c3ffafb0976e5832863976b1bc1786c88c33753`, old/new golden SHA-256 values `b5d9b3404b627a776268304551d2c2d86cae69f580752d11e3d22fd5666d3750` and `97a54a14637052d63876cb36737adac57b0d7756d63931f1ab662faeaca34979`, and tokens 0.3.0 → 0.4.0 with format/behavior 1. The ignored cache base was corrected from `f2b05c9fb3ba314cfe46959b64073ce9441724ca`; the release-format snapshot remained `9a25eb92d842fc49d6cc554dabcd19d8a9ae0605`.

Task 1's six CTests passed; Task 2's five focused CTests and seven inventory negative controls passed. The state-pin/inventory selection passed 3/3 and the state-fork matrix/census/mutant chain passed 38/38. Configure and build succeeded.

An initial full-suite attempt in the default sandbox was stopped at 595/1,958 with exit 130 before the trusted-checkout control. It was incomplete and is not counted as a test result. The complete command `ctest --preset phase1 --output-on-failure --no-tests=error` then passed at the same implementation head with exit 0 in 2,498.65 seconds: 1,958 passed, 0 failed, and 0 not run. It used the previously approved permission for the validator's temporary Git worktree.

The final CTest inventory had 1,958 registered tests. All 29 PPU-named and 38 state-fork tests had finite timeouts; none was marked disabled or `WILL_FAIL`, and no CTest command directly launched `test_ppu_corpus`. The post-suite immutable PPU evidence and boundary checks passed. The preserved renderer baseline remains 4/4 eligible and executed, 0/4 passed, with the same 6,828 bytes and SHA-256 `0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3`. No external PPU ROM was run again.
