# Phase 25 source coverage — D-297 replacement route

Phase 25 has six plan slots: five ordinary plans and one reserved gap plan. Plan 25-01 and its original halted 0/9 outcome are historical and unchanged; all six plans now have summaries, and the shared automated UAT closure is complete. Nyquist and security verification are complete; the remaining local gate is Phase 25 goal verification, followed by protected PR review, required checks, and merge. At most two review-fix rounds and one gap round apply; this route does not renew spent reviews, operations or budgets.

Exactly four pinned Mooneye timing IDs are active, and all four are source-qualified and admitted. The five original Mealybug IDs remain excluded/unqualified metadata with their exact pins and reasons. Exclusion is an explicit owner-approved scope revision under D-297, not qualification or retroactive success. The one-shot baseline has 4/4 eligible and executed, 0/4 passed, with two timeouts and two source-signature failures. Preserve that nonzero result; no ROM rerun is authorized.

## Multi-source audit

| Source | Required item | Concrete coverage | Status |
|---|---|---|---|
| GOAL | Reproducible and interpretable fixed DMG corpus | 02/1–3 source/reproduction/runner; 05/1 evidence/docs; 06/1–3 integration/accounting | COVERED |
| GOAL | Exactly four admitted inputs and five disclosed exclusions | 02/1–3; 03/2; 05/1; 06/2–3 preserve exact inventories/results | COVERED |
| GOAL | Independent pixel/timing controls and intact CPU/timer contract | 03/3; 04/2 | COVERED |
| REQ | PPU-01 source/helper, tool/recipe, ROM, rights, model, software protocol, finite-budget bindings | 02/1–3; 04/1; 05/1; 06/1–2 preserve exact notice/package/manifest checks | COVERED |
| REQ | PPU-02 four-row ledger, exact 4/4 admission/execution, classifications and controls | 02/3; 03/1–3; 05/1–2; 06/2–3 preserve metadata and verify evidence without replay | COVERED |
| CONTEXT | D-01 amended: exact four Mooneye IDs, five excluded histories, no replacements | 02/1–3; 03/2; 05/1; 06/2–3 preserve the fixed denominator | COVERED |
| CONTEXT | D-02 amended: qualify source/helper/tool/rights/model/protocol/budgets and exact zero-font/output identities before consumption | 02/1 source gate; 02/2 repeat-build; 02/3 admission; 05/1 execution gate; 06/1 exact source alternatives | COVERED |
| CONTEXT | D-03: software/author-attested evidence and honest renderer failures; independent pixel/fetch/window/object/palette/priority/boundary controls | 03/3 independent expectations/mutations; 02/3 raw exits; 05/1 labels/baseline; 06/2–3 metadata-only and baseline preservation | COVERED |
| CONTEXT | D-04: exact checked-in bytes/notices, source archive inclusion, consumer exclusion | 02/1–2; 04/1 real archive/install; 06/1 exact notice/package overlays | COVERED |
| CONTEXT | D-05: separately invoked pinned reproduction; offline/no-new-dependency ordinary builds | 02/2; 04/2; 06/3 fresh ordinary suite | COVERED |
| CONTEXT | D-06 amended: complete fixed four-row ledger, derived totals, 4/4 admission/execution, separate five exclusions | 02/3; 03/1–2; 05/1; 06/2–3 preserve exact rows and exclusions | COVERED |
| CONTEXT | D-07: six terminal outcomes, eligibility/execution independence, strict bounded JSON, atomic write, causal positive/negative controls | 02/3; 03/1–2; 06/1–3 retain exact evidence alternatives and controls | COVERED |
| RESEARCH | Pinned Mooneye roots/helper closures/tool/version/zero-font candidate | 02/1–2 exact source gate and repeat comparator | COVERED |
| RESEARCH | Source-backed launch and first result marker/Fibonacci register protocol | 02/1 source policy; 02/3 owned protocol execution; 03/1 altered signature | COVERED |
| RESEARCH | Conservative half-dot cap candidates and missing finite wall policy/output hashes | 02/1 fixes finite policy; 02/2 measures ROM hashes; 02/3 enforces both caps | COVERED |
| RESEARCH | Mealybug rights/model/build/boot/reference uncertainties | 02/1 preserves excluded reasons; 03/2 rejects promotion; 05/1 discloses limits | COVERED as exclusions per D-297 |
| RESEARCH | Strict identities, immutable source snapshots, JSON/path/process bounds and causal negatives | 02/1–3; 03/1–2; 04/1 | COVERED |
| RESEARCH | CPU/timer-only verifier/reproduction and core/public/CGB/v0.4 preservation | 04/2 immutable boundary check; 06/3 final baseline-boundary check | COVERED |
| RESEARCH | Source-archive/install boundary, offline operation | 04/1–2 actual checks plus mutation controls | COVERED |
| RESEARCH | Phase-local evidence, fixed scope and no hardware claim | 05/1–2; 06/1–3 evidence integration and cleanup | COVERED |

No CONTEXT deferred ideas exist. Superseded research instructions requiring nine active admissions or Mealybug image decoding are historical constraints replaced by D-297; no selected image bytes, PNG decoder, RGBDS build, image oracle or physical hardware qualification is planned. The original fixed-nine source outcome is preserved, not claimed covered by a new four-case success. Downstream fetch-latching, variable mode-3, state/performance/final CGB requirements remain assigned to Phases 26–28.

## Dependency and ownership graph

| Plan/task | Needs | Creates | Checkpoint | Wave |
|---|---|---|---|---|
| 02/1 source tracer | D-297 and existing pinned source record | Four-active/five-excluded source contract and current candidate source gate | No | 1 |
| 02/2 repeat-build | 02/1 committed source gate passes | Four exact ROMs, measured hashes, repeat recipe/evidence | No; fail closed on mismatch | 1 |
| 02/3 runner | 02/2 committed payload evidence | Offline adapter, immutable admission, complete ledger and owned tracer | No | 1 |
| 03/1 outcomes | 02 runner contract | Six causal outcomes and timeout reaping controls | No | 2 |
| 03/2 strict reports | 03/1 process/report path | Parser/count/exclusion/atomic negatives | No | 2 |
| 03/3 independent observations | Existing original test_ppu guest/observer patterns | Owned pixel/window/object/priority/boundary expectations and mutations | No | 2 |
| 04/1 package boundaries | Qualified committed inputs | Actual immutable archive/install checks and generic fixture-admission allowlist | No | 3 |
| 04/2 offline/boundaries | 04/1 and preceding controls | Offline operation, exact preserved baseline and causal negatives | No | 3 |
| 05/1 actual baseline | 4/4 admission and all focused controls | Explicit raw execution status, four-row baseline, five exclusions, docs/evidence | No; missing execution blocks | 4 |
| 05/2 verification/handoff | Committed 05/1 evidence | Passing ordinary suite and separately recorded baseline, cleanup and handoff | No | 4 |
| 06/1 historical/package repair | Committed 25-05 failure chronology and pinned source revisions | Exact missing Git objects, exact Phase 25 notice/checker alternatives, retained D-209 paths | No; origin fetch failure stops | 4, selected alone with `--gaps-only` |
| 06/2 metadata/CTest integration | 25-04 completion and committed PPU manifest | Exact planning modes, executing-state control, metadata-only PPU inventory, unchanged 153 continuation cases | No; no PPU ROM execution | 4, selected alone with `--gaps-only` |
| 06/3 compatibility/full suite | Tasks 06/1–2 committed; exact release-0.4.0 base | Correct ignored cache pin, targeted gates, one fresh full ordinary suite, cleanup/updated evidence | No; any red test keeps 25-05 open | 4, selected alone with `--gaps-only` |

All plans share the production checker and CTest inventory, so no same-wave parallelism is safe. The implementation dependency chain is 25-02 → 25-03 → 25-04 → 25-05. Plan 25-06 depends on completed 25-04 and the committed failure evidence from 25-05, but is selected only with `$gsd-execute-phase 25 --gaps-only`; this lets it repair the failed 25-05 gate without waiting on a missing 25-05 summary or running both plans in parallel. Plan 25-02 has no dependency on 25-01: the latter remains halted historical evidence, not a demand to complete or rewrite it. Plan 25-02 starts from D-297 and the pinned source records, and later plans assert concrete committed prerequisites rather than presuming the original gate passed.

## Verification direction and baseline placement

Ordinary CTests contain named protocol controls, independent owned controls and existing regressions. Every registered test must pass. During Phase 25 the actual corpus is **not registered as CTest**: no failing corpus exception, exclusion, skip, WILL_FAIL or inversion. Plan 05 explicitly invokes production --run, saves the true exit status, and publishes the complete ledger. Any fail/timeout remains a raw nonzero corpus result; --check-report/--check-evidence validate truthful identity-bound evidence without representing the renderer as passing. Missing/invalid/wrong-model, fewer than 4/4 eligible/executed, corrupt protocol or launch/publication failure blocks completion.

Every --rev argument resolves to a full lowercase immutable SHA using git rev-parse HEAD; literal HEAD is invalid. The unchanged implementation/CPU-timer/v0.4 baseline remains pre-Phase25 parent `8c6a7be351476d9f757ecb99626b2aeba4467e7a`, never a moving current HEAD. Baseline-producing implementation revision and later evidence commit remain distinct. Final Phase 28 integration qualification is not repeated here.

## Narrow task sizing exception

The narrow plan-size exceptions are recorded in `25-PLAN-EXCEPTION.md`. Plan 25-02's 13-file source/reproduction/runner contract remains unchanged. Plan 25-06 uses one seven-file task for coupled checker/spec/CTest inventory updates and updates evidence, validation, coverage, and continuation records. It consumes the existing sixth slot and one gap round; it adds no candidate, renderer behavior, operation/resource budget, review allowance, phase cap or milestone cap. No exception authorizes a failed source gate, a larger execution cap, or missing evidence.

Calibration returned factor 1, sample_count 0, confidence low. Estimates therefore equal raw projections and use low confidence; this is measured calibration metadata, not a self-rated prediction.

## Summary coverage contract

Each new summary uses block-style coverage entries with id, description, human_judgment: false, and block verification entries with kind from unit/integration/e2e/automated_ui/other, concrete ref and status: pass. No flow mappings, ctest kind or inline comments. Passing evidence checks describe only their evidence contract. Preserve halted 25-01's historical summary unchanged; do not rewrite its rights judgment or source refusal as a new pass. Automated UAT closure was generated from 25-CLOSURE-EVIDENCE.md into 25-UAT.md; the normal check and `--self-test` both pass.

## Remaining gates

Plan 25-01 remains the historical 0/9 halt. Plans 25-02 through 25-06 have summaries; Plan 25-05's source, four-case admission, one-shot baseline, and ordinary-suite gate are recorded as repository evidence after the gap fixes. Plan 25-06's focused controls, unchanged 153-case continuation matrix, one fresh full suite (1,958/1,958), and immutable baseline/boundary checks passed. Automated UAT closure, Nyquist validation, and security verification are complete. Remaining gates: Phase 25 goal verification, then protected review, required checks, and merge. The renderer baseline remains a truthful 0/4 pass observation; Phase 25-06 did not rerun its ROMs. No emulator behavior change, native-app use, or dependency install occurred.
