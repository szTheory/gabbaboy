# Phase 26 — Source Coverage and Execution Contract

All mappings below are planned coverage, not implementation or test-pass claims. PPU-03 is the only assigned requirement. Seven plans use seven of eight phase slots; slot eight stays reserved for the single permitted gap round. No new phase or milestone slot is created.

## Artifacts this phase produces

- Supported-DMG named map/plane latches, bounded raw-color FIFO and output-time palette composition in the existing core.
- Independent project-owned sampling/startup/window/FIFO/isolation scenes and immutable standard-library checker controls.
- Complete 2/2 state descriptors/domains/docs, explicit pre-apply version-1 refusal, focused partial-pipeline continuation/omission evidence and one exact-base compatibility disposition with compiled pins.
- Execution summaries with block-schema automated coverage, focused 26-EVIDENCE.md and actual-result validation updates. UAT closure and protected PR review/check/merge follow through their existing workflows.

## Dependency and ownership graph

| Plan | Needs | Creates | Wave | Checkpoint |
|------|-------|---------|------|------------|
| 26-01 | Merged Phase 25 handoff, existing core/codec | Real fetched scene and complete initial 2/2 state contract | 1 | None; D-09/D-298 already settled |
| 26-02 | Tracer latches/observation seam | Causal map/plane/register/palette controls and source mutants | 2 | None |
| 26-03 | Causal sampling proof | Explicit eight-value startup/capture/partition contract | 3 | None |
| 26-04 | Startup/source representation | Current window fetched data and source-transition controls | 4 | None |
| 26-05 | Complete BG/window path | FIFO/lifecycle/isolation and hostile-state closure | 5 | None |
| 26-06 | Final phase-local fields/behavior | Exact reachable cuts, field witnesses and omission evidence | 6 | None |
| 26-07 | Immutable completed 26-06 summary | Exact-base pins/disposition and auditable evidence handoff | 7 | None |

Plans 26-01 through 26-05 repeatedly modify the sole core and PPU test translation units; all plans share CMake/test inventory or dependent evidence. Parallel execution would create file ownership conflicts or validate stale behavior. Each task modifies at most five files. The first tracer commits expectations before renderer changes and includes serialization/validation immediately; expansion tasks prove additional runnable behavior. No dependency is inferred merely from plan numbering.

## Narrow scope-threshold exception

Accept one exception to the generic 5–8-files-per-plan target for 26-07, which names 10 files across three sequential bounded tasks touching 3, 5, and 2 files. The extra files bind the already-approved 2/2 state disposition, evidence checker registrations, and final phase evidence into the same auditable handoff; they add no behavior, deliverable, operation, resource budget, or plan slot. Keep seven plans and preserve slot eight for the single permitted gap round. This exception addresses only the generic per-plan file target; it does not raise any phase or milestone cap.

## Multi-Source Coverage Audit

| SOURCE | ID | Feature / constraint | Plan / task | Status |
|--------|----|----------------------|-------------|--------|
| GOAL | Phase 26 | Timeline-fetched supported-DMG BG/window pixels including register/fine-scroll boundaries | 01–05 | COVERED |
| GOAL | SC1 | Before/after map and independent plane writes affect only unfetched data | 02.1–02.2 | COVERED |
| GOAL | SC2 | Bounded instance FIFO, startup/source pixels/timestamps and truthful timing-only corpus | 01.1, 03, 04, 05, 07.3 | COVERED |
| GOAL | SC3 | Split execution, partial-state continuation, compatibility policy and instance isolation | 01, 03.1, 05, 06, 07.1 | COVERED |
| REQ | PPU-03 | Named map/plane reads, retained bytes, bounded decoded colors and no late reinterpretation | 01–07 | COVERED |
| RESEARCH | R-01 | Existing C17/CMake/CTest/std-library stack, exact DMG profile, shared coordinator | 01.1, all threat registers | COVERED |
| RESEARCH | R-02 | Six address/data positions, separate retained addresses/bytes, drain/push retry | 01.1, 02.1, 03.1, 05.1 | COVERED |
| RESEARCH | R-03 | Coarse SCX/SCY/map at map-address and independent LCDC.4/fine-SCY plane addressing | 02.1 | COVERED |
| RESEARCH | R-04 | Raw colors, output palette/current object rules; no live BG lookup at output | 01.1, 02 | COVERED |
| RESEARCH | R-05 | Modeled startup 8+N whole dots/16+2N half-dots, source column N, live-until-capture | 03 | COVERED |
| RESEARCH | R-06 | Expressible stage order only, independent expectation commits, no equal-time/hardware inference | 01.1, 02, 03, 07.3 | COVERED |
| RESEARCH | R-07 | Window map/data capture, queued-source ownership, current WX/WY/window line | 04 | COVERED |
| RESEARCH | R-08 | Guest VRAM bus blocking separate from bounded private backing injection | 01.1, 02 | COVERED |
| RESEARCH | R-09 | Ring capacity/wrap/empty/full/backpressure, reset/LCD/line lifecycle | 01.1, 05 | COVERED |
| RESEARCH | R-10 | Per-instance fields, interleaved machines and split-run equivalence | 03.1, 05 | COVERED |
| RESEARCH | R-11 | 2/2 tokens, no old-state migration, pre-apply refusal and unchanged battery semantics | 01, 07.1 | COVERED |
| RESEARCH | R-12 | Immediate serialization/domains, profile-specific FIFO domains and inactive legacy values | 01.1, 03.1, 04.1, 05.1 | COVERED |
| RESEARCH | R-13 | Descriptor census/order/maxima/docs and final-descriptor mutant anchors move together | 01.2 | COVERED |
| RESEARCH | R-14 | Exact reachable partial cuts, poisoned receiver, every new field witnessed/omitted | 06 | COVERED |
| RESEARCH | R-15 | One exact-base format-change row, paired-token positives/negatives and emitted pins | 07.1 | COVERED |
| RESEARCH | R-16 | Narrow Phase 26 evidence namespace/ancestry/source equality; preserve Phase 17 history | 07.1 | COVERED |
| RESEARCH | R-17 | Existing compositor mutation anchors retain intended discrimination | 02.2 | COVERED |
| RESEARCH | R-18 | Source-qualified four-ROM corpus/results and five excluded image cases unchanged | 01.1 prerequisite, 02.2, 04.2, 06.1, 07 | COVERED |
| RESEARCH | R-19 | Fixed storage/input bounds/transactional load; native-applicable ASVS controls | 01, 05, all threat registers | COVERED |
| RESEARCH | R-20 | Automated negative controls, immutable source binding, bounded subprocesses and cleanup | 02.2, 05.2, 06.2, 07 | COVERED |
| RESEARCH | R-21 | Focused local feedback, measured latency; final integrated qualification belongs to Phase 28 | All verify blocks, 07.3 | COVERED |
| CONTEXT | D-01 | Exact supported-DMG gate; both legacy CGB paths preserved | 01.1, 02.1, 03.1, 04.1, 05 | COVERED |
| CONTEXT | D-02 | Staged map/independent planes to retained raw colors, palette live at output | 01.1, 02, 04 | COVERED |
| CONTEXT | D-03 | Existing dot coordinator, bounded instance storage, no global scratch | 01.1, 05 | COVERED |
| CONTEXT | D-04 | Pan Docs overview plus accurately labeled public-netlist model guidance | 02.1, 03, 07.3 | COVERED |
| CONTEXT | D-05 | Independently committed expectations before rendering edits and causal negatives | 01.1, 02–05 | COVERED |
| CONTEXT | D-06 | Explicit startup/fine-scroll contract, expressible ordering, ambiguous ties unclaimed | 02, 03, 07.3 | COVERED |
| CONTEXT | D-07 | Current window map/data only, Phase 27 timing boundary | 04 | COVERED |
| CONTEXT | D-08 | Four timing observations only; five image exclusions preserved | 02.2, 04.2, 06.1, 07 | COVERED |
| CONTEXT | D-09 | Adopted one-way 2/2 break, old refusal, docs/pins/exact disposition/checker controls | 01, 07.1 | COVERED |
| CONTEXT | D-10 | Same-slice serialization/validation, interleaving and focused continuation | 01.1, 03.1, 04.1, 05, 06 | COVERED |
| CONTEXT | D-11 | Assistant-owned automated controls; no fabricated gameplay/image UAT | All tasks, 07.3 | COVERED |

No source item is missing. Research's architectural responsibility map is respected: the machine coordinator owns time, instance PPU owns fetch/FIFO, composition owns palette/current objects, codec owns restore, and independent tests own expected output.

## Explicit exclusions

Deferred Phase 27 detailed window restart/stall and object-fetch/stall work, Phase 28 integrated continuation/final CGB/performance/corpus qualification, physical hardware measurements and broad support claims are excluded. No fixture/dependency/service/schema/API integration is added. Existing object behavior is preserved as composition context, not newly qualified timing.

## Spec-less fallback: assumptions remain unresolved

| Requirement | Category | Status | Planned evidence, not resolution |
|-------------|----------|--------|----------------------------------|
| PPU-03 | idempotency | unresolved | Repeated scene/reset and one-shot/split comparisons in 03/05 |
| PPU-03 | concurrency | unresolved | Externally serialized interleaved independent machines in 05; same-instance parallel calls are not authorized |

Neither item is converted into a pass by planning. Preserve the flags for independent review and later actual evidence.

Prohibition recall considered late rereads, shared state, unbounded queues, stale state, false hardware claims, broadened model support, excluded fixtures, new dependencies, telemetry and manual image approval. Precision drops routine correctness/engineering concerns into task checks and refers canonical unmanaged memory/input security to the phase threat model. Kept bespoke transparency constraints are: software/model evidence must not become hardware truth; exact DMG evidence must not become CGB/excluded-image support. They are descriptor-less, flagged-unverified items under 26-01 must_haves.prohibitions, with no invented check descriptors.

## Planning contributions and checks

- API detector ran over the final nonempty phase scope and returned detected:false; api-coverage.verify-pre also passed with no integration detected. No coverage matrix or API task applies. This source audit uses a SOURCE-AUDIT filename so the runtime does not mistake it for an API capability matrix.
- Assumption-delta detector returned detected:false for this phase; no singular-to-plural decision is invented.
- No supplied ORM path matches exist in the phase files/scope; no schema push applies.
- ASVS Level 1/block-high threat registers use unique T-26-01 through T-26-19 plus reserved T-26-SC.
- Discovery uses current 26-RESEARCH.md and 26-PATTERNS.md; no new package/API/doc syntax decision is needed. The external model is supplied guidance, never hardware qualification.
- Estimate calibration returned factor 1, sample_count 0, confidence low. Estimates are raw projections multiplied by 1; low is measured-history confidence, not a self-rating.
- REVERSIBILITY_GATES=false and adopted D-09/D-298 settle the one-way action; a generic validator warning cannot reopen the owner's decision.
- Prior verification commands are reused where applicable. The old fixed state-pin base command is intentionally not reused: Phase 26's exact pre-change base is cd722b8e9b8fccdef1e4e196f0ceef12b020abbd, so the new configure command supplies that actual base. Full ordinary-suite/CI/protected-merge checks remain required downstream; focused phase evidence does not replace them.
- No implementation build/test or source edit occurred during planning.
- Planning validation: all seven frontmatter/structure checks passed; all 11 trackable decisions are covered; all 16 automated command bodies passed bash -n on stdin, with matching failure-direction and validation records. Failure-direction probe reports no blockers/warnings. Generic one-way warnings in 26-01/26-07 refer to the already settled D-09/D-298 action and do not require renewed permission. Command-path probe is not applicable to this CMake/C command shape; paths/targets were grounded in current CMake/patterns or explicitly created by tasks.

