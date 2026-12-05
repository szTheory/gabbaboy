# Phase 27 source coverage and execution evidence

The matrix below preserves the original source-to-plan/task mapping. Its “COVERED” status means the requirement was assigned to concrete implementation work; execution results are reconciled after the matrix. Planning ran no product build, test or ROM. Phase 27 has eight sequential slices and 16 tasks; Plan cap 10 remains preserved. The review-fix and gap-round caps remain unchanged.

## Discovery and grounding

- Identity-checked installed OpenGSD: package @opengsd/gsd-core, version 1.24.0.
- Current phase/state authority is v0.5 Phase 27 and D-297/D-298; stale v0.4 stop prose does not cancel this explicit route.
- Agent-skills query returned empty. Project skill directories are absent. Graphify is disabled.
- Discovery is internal-pattern reuse with existing phase research and a focused primary-source check; no new dependency/integration/architecture selection or package install.
- Source map: 27-PATTERNS.md identifies the current BG FIFO, ordinary restart, object live-read/scalar-delay seams, single mode owner, public transactional codec and existing tests.
- Static source reading confirmed the remaining live OBJ composition and scalar delay in the DMG loop. The core's existing 2/2 descriptors and private output observer are reused.
- Primary source review: [FIFO guidance](https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md) and [pinned sprite source](https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s). The former leaves ordering uncertainty; the latter records CPU-cycle observations. Neither supplies a complete hardware-dot oracle. No ROM was executed.
- Calibration: factor 1, zero samples, confidence low. Per-plan raw estimates include source reads, implementation, state-contract maintenance and focused controls.
- Existing focused Phase 26 commands are retained verbatim where the check story is unchanged. New names are explicit implementation obligations, dispatched before direct invocation and registered before CTest selection.
- This runtime has no dedicated filesystem Read/Write/Edit tools. Files were read via bounded shell reads and created/edited with apply_patch, the available structured filesystem mutation tool; no shell/heredoc file authoring was used.

## Dependency graph and artifacts

| Plan | Needs | Creates/refines | Wave |
|------|-------|-----------------|------|
| 27-01 | Phase 26 BG/output/mode/state seams | One-object end-to-end capture/output/boundary/public state tracer | 1 |
| 27-02 | Captured raw entries and codec | Full raw priority/rank/flip/size/live-palette composition | 2 |
| 27-03 | Object row composition | BG/OBJ ownership, alignment/overlap/clipping progress, exactly 160 outputs | 3 |
| 27-04 | Work-driven arbitration | Ordinary window restart, OBJ coexistence and retained history | 4 |
| 27-05 | Independently controlled moved transfer ends | Actual guest bus/STAT/LY/DMA shared-boundary observations | 5 |
| 27-06 | Complete production fields/cuts | All new-fact public forks, partitions, interleaving and omissions | 6 |
| 27-07 | Complete schema and field witnesses | Final combined 2/2 pins, sole exact-base disposition and lifecycle contract | 7 |
| 27-08 | All focused controls and schema evidence | Immutable software evidence, scope/negative checks and automated handoff | 8 |

Shared production/test/schema/registration files force sequencing. There is no useful same-wave mutation ownership split. Every task changes at most five files. Each field-introducing slice retains its C serialization fields, explicit descriptors, relational validation, per-field tests and causal omission/refusal controls before that plan closes. Plan 27-07 alone refreshes final docs/state-format.md, the state-contract checker, baselines, compatibility data and canonical pins after all fields exist; this consolidates duplicate global work without postponing serialization. No protected merge may publish an intermediate Phase 26-only schema.

## Current plan-review revision

The independent checker scope warnings are addressed by consolidating the four repeated global schema/pin tasks into Plan 27-07's existing final qualification. Plans 27-01 through 27-04 now contain two tasks each; Plan 27-01's registration task is renumbered from 3 to 2. All eight plans contain two tasks, list at most eight unique modified files (the requested ceiling is ten), and retain the sequential dependencies/waves because production/test/registration ownership still overlaps. The C continuation facts and their causal tests remain in the field-introducing plan. The removed tasks' exact verification command is already present in Plan 27-07, and their failure signals are retained there. No goal, deliverable, test, operation/resource budget, estimate token allowance or phase/plan cap changes.

Research's three technical questions are now explicitly RESOLVED at the supported-software-contract level: independent object handoff tables, necessary continuation facts and ordinary-window restart tables. These implementation obligations remain in Plans 27-01/03, 27-06/07 and 27-04 respectively. They do not resolve the four separate spec-less edge probes below, which remain explicitly unresolved/unclassified.

## Plan-authoring validate-only command checks (historical)

The orchestrator parsed all 20 original automated bodies with sanctioned `bash -n`; every parser exited 0 and no body was executed. After consolidation, this planner independently parsed all 16 retained exact bodies through `bash -n` on stdin: all exited 0. Each retained command now has one observed VALIDATED record inside its verify block, immediately after its unchanged failure-direction statement. The existing `tests/scripts/verify-ppu-fixtures.py` target also parsed through the sanctioned isolated Python AST form with exit 0; both Plan 27-08 records distinguish that current-target parse from future edits.

These plan-authoring results establish syntax only. At that time no CLI flags, CMake configure, build, CTest selection, project checker mode, ROM or product test was executed. The planning-only command-path and failure-direction probes reported no blockers or warnings. This section is historical; final implementation and test outcomes are recorded below.

## Multi-source coverage audit

D27-01–D27-16 are phase-local parser IDs for the 16 unchanged context bullets, replacing the former C01–C16 trace labels in the same order. They support decision-coverage parsing only: they are not new decisions or entries in global DECISIONS.md. Existing D-297/D-298 citations identify adopted global authorities. The status column below records planned task coverage; executed controls for these row groups are listed next.

| Source | ID | Required outcome/constraint | Plan/task coverage | Status |
|--------|----|-----------------------------|--------------------|--------|
| GOAL | G1 | Supported DMG expected pixels and variable transfer boundaries through shared fetch progress | 01.1, 02.1–2, 03.1–2, 04.1–2, 05.1–2 | COVERED |
| GOAL | SC1 | Independent window/object/register pixels, raw priority and excluded image scope | 02.1–2, 04.1–2, 08.1 | COVERED |
| GOAL | SC2 | Fine scroll/restart/object work, 160 outputs, fixed/constant substitute negatives | 03.1–2, 04.1–2 | COVERED |
| GOAL | SC3 | STAT/mode/LY/VRAM/OAM agree on moved boundary | 05.1–2 | COVERED |
| GOAL | SC4 | Serialize/validate fields as introduced and declare unsupported edges | 01.1, 02.1, 03.1, 04.1, 06, 07, 08.1 | COVERED |
| REQ | PPU-04 | Compose fetched BG/OBJ raw data, bounded metadata and dot progress | 01, 02, 03, 04, 06, 07, 08 | COVERED |
| REQ | PPU-05 | Fine scroll/window/object on dot clock; mode0 after 160 outputs without duration formula | 01, 02, 03, 04, 05, 06, 07, 08 | COVERED |
| REQ | PPU-06 | STAT/mode/LY/CPU restrictions share FIFO-produced boundary | 01, 03, 04, 05, 06, 07, 08 | COVERED |
| RESEARCH | R01 | Reuse current BG FIFO/output, ordinary reset, dot loop/mode setter | 01.1, 03.1, 04.1, 05.1 | COVERED |
| RESEARCH | R02 | Replace remaining DMG live object plane reads with explicit low/high latches | 01.1, 02.1 | COVERED |
| RESEARCH | R03 | Raw index transparency, rank before BG flag, no lower-rank leak | 02.1–2 | COVERED |
| RESEARCH | R04 | OBP/BGP writes observed live at independently derived output cutoff | 02.2 | COVERED |
| RESEARCH | R05 | Explicit BG/OBJ ownership per dot; no scalar delay in disguise | 03.1–2 | COVERED |
| RESEARCH | R06 | Source-backed clipped/offscreen/overlap/separated/reversed/right-edge controls | 03.1–2 | COVERED |
| RESEARCH | R07 | Ordinary source-reset/first-window/X/history tables and object preservation | 04.1–2 | COVERED |
| RESEARCH | R08 | Retained condition/row history instead of reconstructing past events | 04.1, 06.1–2 | COVERED |
| RESEARCH | R09 | 160 distinct outputs; waits/refills/discards do not count | 03.2, 05.1 | COVERED |
| RESEARCH | R10 | Last-output flag versus next-callback mode transition origin | 05.1–2 | COVERED |
| RESEARCH | R11 | Real guest bus matrix and aggregate STAT edge; one mode owner | 05.1–2 | COVERED |
| RESEARCH | R12 | Fixed line/LY/LYC cadence and unchanged DMA collision ordering | 05.1–2 | COVERED |
| RESEARCH | R13 | Fixed bounded per-instance progress; reset/LCD-off and non-DMG inactivity | 01.1, 02.1, 03.1, 04.1, 07.2 | COVERED |
| RESEARCH | R14 | Each introduced field has descriptors/scalar/relations/omissions/docs/pins | 01.1, 02.1, 03.1, 04.1, 06, 07 | COVERED |
| RESEARCH | R15 | Public restore into advanced receiver, honest seeded cut origins | 01.1, 04.1, 06.1–2 | COVERED |
| RESEARCH | R16 | Partition/interleaved instance controls reject shared scratch | 03.2, 06.1 | COVERED |
| RESEARCH | R17 | Census widths/order/offsets, exact-base pins, one D-298 2/2 break | 07.1–2 (final global refresh); per-field C descriptors/validation in 01–04 | COVERED |
| RESEARCH | R18 | Old/mixed refusal before body apply and no partial mutation | 01.1, 06.2, 07.1–2 | COVERED |
| RESEARCH | R19 | Preserve four failed historical runs, five exclusions and immutable Phase 26 proof | 01.2, 07.1, 08.1–2 | COVERED |
| RESEARCH | R20 | Independent expectations precede edits and causal mutations have specific failures | Every behavior task, 01.2, 03.2, 04.2, 05.2, 08.1 | COVERED |
| RESEARCH | R21 | Focused registered C17/CTest/Python tests and exact inventory | 01.2, 02.2, 03.2, 04.2, 05.2, 06.2, 07.2, 08.2 | COVERED |
| RESEARCH | R22 | Native guest/state bounds, no-progress and instance trust boundaries | All threat models, 03.1–2, 06.2, 07.2 | COVERED |
| RESEARCH | R23 | Final software scope/evidence integrity; integrated qualification later | 08.1–2; all plan verification rules | COVERED |
| CONTEXT | D27-01 | Exactly four pinned Mooneye identities/five excluded Mealybug; separate evidence classes | 01.2, 08.1 | COVERED |
| CONTEXT | D27-02 | Independent expectations first, preserve failures/budgets, no hardware equivalence | All behavior tasks, 08.1 | COVERED |
| CONTEXT | D27-03 | No fixture/contact/hardware/CGB/v0.4 scope expansion | All plan verification rules, 08.1–2 | COVERED |
| CONTEXT | D27-04 | Existing FIFO ordinary restart, BG-only flush preserves X/OBJ | 04.1–2 | COVERED |
| CONTEXT | D27-05 | Independently supported window edges only; conservative unsupported complex cases | 04.1, 08.1 | COVERED |
| CONTEXT | D27-06 | Retain window condition/line history for restore | 04.1, 06.1–2 | COVERED |
| CONTEXT | D27-07 | Bounded captured object bytes and raw-index priority/transparency | 01.1, 02.1 | COVERED |
| CONTEXT | D27-08 | Smaller X then OAM order before winner behind flag; no runner-up leak | 02.1–2 | COVERED |
| CONTEXT | D27-09 | Object work on dot loop, no deadline/sum, exactly160 and one boundary owner | 03.1–2, 05.1–2 | COVERED |
| CONTEXT | D27-10 | Fixed line cadence, shortened HBlank, no source-window-to-dot overclaim | 03.1, 05.1, 08.1 | COVERED |
| CONTEXT | D27-11 | Reuse per-instance FIFO/coordinator/mode/descriptors/transactional loader | 01.1, 03.1, 04.1, 05.1 | COVERED |
| CONTEXT | D27-12 | Complete unreleased combined2/2, no second break/intermediate publication | 01–04 per-field C state; 07.1–2 final combined schema/disposition | COVERED |
| CONTEXT | D27-13 | PortableC17, fixed storage, no dependencies/globals/scheduler/image/adapter path | 01.1, 03.1, all threat models and verification rules | COVERED |
| CONTEXT | D27-14 | Original guests, independent tables, causal negatives, public forks, focused DMA/state | All behavior tasks, 05, 06 | COVERED |
| CONTEXT | D27-15 | Focused local phase checks, Phase28 integrated exact head, no ROM refresh | All verification rules, 08.2 | COVERED |
| CONTEXT | D27-16 | No owner gameplay/image/hardware action | All verification rules; no human checkpoint | COVERED |

Excluded from coverage obligations: context Deferred Ideas (unsupported complex WX/toggles, physical hardware qualification, new external searches, Mealybug screenshots and CGB timing). PPU-07–10 final continuation/model/performance/public support qualification belongs to Phase 28; new-state validity in this phase remains fully covered.

## Execution evidence reconciliation

The complete selected/pass list, exact CTest output digest, source/expectation identities and scope record are in `27-EVIDENCE.md`. The final focused run used implementation commit `2b5dba27dcf1a33cc2803df1e78b91187b0754a0`; all 64 selected tests passed. The qualified report at evidence revision `d9463b5c1b268b15f7fc6d3df372f6dd490fca42` passed `--check-object-evidence`, binding 17 source/test blobs and seven prior summaries.

| Original source rows | Executed task/control mapping | Positive and negative result | Evidence location |
|----------------------|------------------------------|----------------------------|-------------------|
| G1, SC1, REQ PPU-04, RESEARCH R02–R04, CONTEXT D27-07–D27-08 | Plans 27-01 through 27-03; pixel family including object tracer/composition/palette and owned-pixel controls | Authored raw pixels and rank/priority controls passed; wrong-rank, palette and source-reread mutations remain rejecting controls. | `27-EVIDENCE.md`, pixel family and 64-test result |
| SC2, REQ PPU-05, RESEARCH R05–R09/R13, CONTEXT D27-04–D27-10 | Plans 27-03/04; progress, 160-output and ordinary-window restart/object controls | Progress and exactly-160-output controls passed; fixed-duration, duplicate-output, stale-FIFO/cursor and repeat-trigger mutations are rejected. | `27-EVIDENCE.md`, progress/control families |
| SC3, REQ PPU-06, RESEARCH R10–R12, CONTEXT D27-09–D27-10 | Plan 27-05; shared/shifted boundary, cadence, mode/STAT/LY and DMA-neighbor controls | All selected boundary and collision tests passed; early/late/duplicate completion and cadence mutations fail their controls. | `27-EVIDENCE.md`, boundary family |
| SC4, REQ PPU-04/05/06, RESEARCH R14–R18/R22, CONTEXT D27-06/D27-11–D27-13 | Plans 27-01/04/06/07; object/fetch state tracer, fork/omission, descriptor, pin and wire controls | Public continuation, field census, exact pins and transactional refusal tests passed; omitted/invalid state, stale pin and test-only-wire mutations remain rejecting. | `27-EVIDENCE.md`, new-state family and historical record |
| RESEARCH R19/R20/R23, CONTEXT D27-01–D27-03/D27-14–D27-16 | Plan 27-08 Task 1: 13 self-tests in `ppu_object_evidence_controls`; immutable `--check-object-evidence` | Eleven evidence corruptions reject with exact diagnostics; implementation and qualified-record positive controls pass. Phase 25/26 bytes and scope claims stay distinct. | `27-EVIDENCE.md`, evidence-corruption table and exact history |
| RESEARCH R21, CONTEXT D27-15 | Plan 27-08 Task 2: CTest registration and exact expected-test inventory | The planned selector found exactly 64 registered tests; the final run passed 64/64 with no omitted selected test. | `27-EVIDENCE.md`, focused gate result and selected names |

The first scoped run exposed stale mutation-seed anchors in `ppu_fetch_mutant_controls` and `state_codec_mutant_controls`: the window branch and state census had changed in earlier Phase 27 plans. The test-only anchors were retargeted without product changes; both affected tests passed on a focused retest, and the final implementation-head gate passed 64/64. The evidence checker was also corrected to match CTest's actual success-summary format; its synthetic qualified-record control passes.

The four flagged edge probes below remain unresolved. The three transparency prohibitions retain their planned exact-head judgment dispositions, explicitly not a mechanical pass, owner decision or manual UAT. Phase 28 integrated qualification has not run.

## Edge probes — retained flagged assumptions

The orchestrator supplied these exact unresolved records after the spec-less edge probe. They remain unresolved, even where software controls narrow a contract. No implicit owner decision is inferred.

| Requirement | Category | Status | Verification | Resolution | Reason | Probe | Plan treatment |
|-------------|----------|--------|--------------|------------|--------|-------|----------------|
| PPU-04 | concurrency | unresolved | null | null | null | If interrupted or run in parallel, what is guaranteed? | 06.1 tests public partitions/interleaving of distinct instances; no host-thread/concurrent-one-instance API promise |
| PPU-05 | unclassified | unresolved | null | null | null | unclassified — review manually | 03/04 independently specify ordinary supported cases, 08 records unclassified limitation |
| PPU-06 | boundary | unresolved | null | null | null | What happens exactly at each min/max/threshold — and one step either side? | 03/05 explicit output, clipping, mode/STAT/LY/bus neighbor tables; hardware ordering stays unqualified |
| PPU-06 | precision | unresolved | null | null | null | Where can precision loss, overflow, or rounding/tie-breaking occur — and what is the exact contract (e.g. half-up vs half-to-even, ceil/floor/truncate)? | 03/05 integer half-dot origin, signed bounds, rank/ties and software callback convention; no unmeasured hardware precision claim |

## Prohibition probe — two-stage recall then precision

Applied the required prohibition-probe.md protocol to verbatim PPU-04/05/06, after the supplied edge probes. Per requirement the adversarial question was: **What could this feature silently become that the author would NOT want, but the spec does not forbid?**

### Stage 1 — recall

| Requirement | Raw candidates, deliberately broad |
|-------------|------------------------------------|
| PPU-04 | Renderer-derived goldens; palette shade used for priority; raw zero opaque; wrong X/OAM tie; lower-ranked leak; live plane reread; shared global latches; unbounded slots; CGB behavior rewrite; software pixels misrepresented as admitted images/hardware evidence |
| PPU-05 | Fixed mode3 deadline; summed object penalty; BG advances under object ownership; duplicate output; x reset at window; stale queue; endless same-X work; lost history after restore; budget enlargement; uncontrolled WX/toggle or M-cycle source guidance silently marketed as dot-qualified hardware support |
| PPU-06 | Early CPU unlock; stale STAT deadline; duplicate IRQ edge; extended line; wrong LY/LYC coincidence; one-dot drift; observer overflow; altered DMA tie; arithmetic overflow; passing local controls used to relabel failed external timing evidence |

### Stage 2 — precision

Drop all ordinary correctness/hygiene candidates (raw index/rank, memory/queue bounds, stale latches, ownership, output, line cadence, overflow, observer capacity, state refusal and bus ordering): they belong to requirement/edge tests and STRIDE review already planned. CGB rewrite and budgets are existing explicit scope constraints, not newly elicited prohibitions. Keep only bespoke evidence/scope transparency intent below. No generic privacy/fairness/security canon candidate remains, so no canon item is minted; native validation/security stays with the phase threat models and secure-phase review.

| Requirement | Category | Kept must-NOT | Status | Verification | Existing resolution authority / review |
|-------------|----------|---------------|--------|--------------|----------------------------------------|
| PPU-04 | transparency | Must not present original software pixels as admitted Mealybug images or physical hardware evidence | resolved | judgment | D-297 and locked evidence boundary; 08.1 exact-head source/evidence review |
| PPU-05 | transparency | Must not promote unsupported complex WX/toggle behavior or M-cycle source windows into qualified dot-level hardware support | resolved | judgment | Locked conservative context and D-297; 08.1 source/scope review |
| PPU-06 | transparency | Must not relabel historical external timing failures as passes when local boundary controls pass | resolved | judgment | D-297 and immutable historical ledger; 08.1 evidence review |

The full flat projection is in 27-08-PLAN.md `must_haves.prohibitions`, with requirement_id/category/statement/status/verification/resolution/reason. There is no check descriptor because these are judgment-tier claims, not node-test/lint-rule claims. Existing Python negative evidence checks provide supporting mechanical evidence but do not masquerade as a deterministic prohibition-enforcement producer. Judgment review is never silently greened or converted into owner manual UAT; unresolved review observations remain visible.

Prohibition coverage: applicable 3; resolved 3; unresolved 0; byVerification.test 0; byVerification.judgment 3. These are existing owner intent constraints, not new owner decisions. The four separate edge-probe records above remain unresolved.

## Planning checks (historical)

Revision validation completed: OpenGSD frontmatter and plan-structure checks passed on all eight revised files. A separate structural pass confirmed 16 tasks, one observed validate-only record per runnable command after automated/fails_when, at most five files per task and eight per plan, exact declared/task file ownership, all three required IDs, sequential waves/dependencies, unique ordinary threat IDs, artifact sections and complete closing output tags. All 20 original failure-direction statements remain present; the four consolidated schema-task signals now accompany Plan 27-07's final gate. No continuation sentinel remains. Final Plan 27-07 pin gates consume already-committed per-field continuation proof and completed Plan 27-06 fork evidence rather than a future summary/evidence file. These statements describe planning-time structural checks only; they do not replace the executed evidence above. Plan 27-08 was subsequently executed by the phase executor.
