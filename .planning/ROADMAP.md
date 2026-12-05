# Roadmap: GabbaBoy

## Milestones

- ✅ **v0.1 Limited DMG Preview** — Phases 1–6 and 06.1; shipped 2026-10-10; [archive](milestones/v0.1-ROADMAP.md).
- ✅ **v0.2 Color & Cartridge Breadth** — Phases 7–15 and 15.1; shipped 2026-10-24; [archive](milestones/v0.2-ROADMAP.md).
- ✅ **v0.3 Save States & Host Contract** — Phases 16–19; shipped 2026-10-31; [archive](milestones/v0.3-ROADMAP.md).
- ⚠️ **v0.4 Evidence Floor** — administratively closed with accepted gaps after the qualified v0.4.0 release; [archive](milestones/v0.4-ROADMAP.md).
- 📋 **v0.5 DMG PPU Timing** — Phases 25–28; owner-approved 2026-12-02 and boundedly rescoped under D-297 on 2026-12-03. The owner authorized autonomous completion of this milestone.

## v0.5 — DMG PPU Timing

**Status:** Owner-approved 2026-12-02 and boundedly rescoped under D-297 on 2026-12-03. Plan 25-01's original halt remains historical. Plan 25-02 completed source qualification, repeat-build, and immutable admission for four pinned Mooneye ROMs; Plan 25-03's report and project-owned timing controls passed; Plan 25-04's archive/install, offline, and immutable boundary checks passed. No external ROM has been executed, and PPU-01/PPU-02 remain pending for Plan 25-05.

## Overview

v0.5 qualifies exactly four pinned Mooneye DMG timing ROMs, then replaces the synthetic transfer queue with fetched pixel data and dot-driven background, window, and object progress. The five researched Mealybug screenshot cases remain recorded as excluded because their image/font rights and DMG-CPU-B provenance are unresolved. Independent project-owned pixel and timing controls cover rendered behavior; Mooneye timing results do not stand in for image comparisons. The last phase qualifies exact state continuation, CGB isolation, deterministic cost, and the limits of the resulting software evidence. The existing C17 core, half-dot machine coordinator, CMake/CTest, and Python standard library remain the implementation seams. Research is [recorded here](research/v0.5/SUMMARY.md); requirements are [tracked here](REQUIREMENTS.md).

v0.4 remains closed with seven complete requirements and FIXT-01 Pending. Its unreplayed failed DMG-on-CGB Acid2 comparison, deferred Phase 24 Task 7, stale Phase 20/21/23.1 verification, and unfulfilled D-103 final-head gate remain disclosed. PR #159 completed the protected-main administrative handoff. The exact archived v0.4 roadmap/requirements, six retained phase directories, and non-active `24-02-PLAN.record` keep their existing bytes and paths.

## Planning and Approval Boundary

- This roadmap proposes four phases with plan caps totaling 32. Each cap includes one slot reserved for the single gap round; no phase has more than 12 plans. At most two review-fix rounds and one gap round apply per phase. A 50% overrun or unresolved correctness/security finding requires a rescope.
- Phase 25 plan 25-01 recorded the original fixed-nine source gate stopping at 0/9. D-297 explicitly supersedes that active corpus boundary with exactly four Mooneye cases while preserving the Mealybug refusal history. Revise only the four unstarted Phase 25 plans; retain the existing plan cap and reserved gap slot. Both automatic-advance flags remain false, and each completed phase stops before the next phase begins under this explicit autonomous milestone authorization.
- **D-295 prerequisite:** The immutable plan-cap gate passed on the committed, approved roadmap revision before Phase 25 discussion. It validates the retained v0.4 tree against its exact archived authority, distinguishes only those six known directories from v0.5 plans, and rejects unknown orphans. This remains a bounded continuation prerequisite, not a product requirement or permission to move/rewrite v0.4 records or bypass the cap.
- Phase 25 must bind and admit all four exact Mooneye cases with source, rights, build, model, software protocol, payload, and finite-budget evidence. Preserve all five Mealybug cases as excluded/unqualified history; do not count them toward active denominators. Project-owned independent expected pixels/timestamps and causal negative controls cover image behaviors; no external image-oracle claim is made. A missing or failed required Mooneye case is not a pass and no replacement search is authorized.
- Public save states and model boundaries must remain coherent at each implementation phase. Decide the state-format/behavior compatibility policy before changing serialized meaning, and serialize/validate new in-flight fields when introduced. Phase 28 owns final continuation qualification, not permission to leave earlier phase states incomplete.
- Keep routine controls local and focused, with negative controls. Qualify the integrated final implementation head once; preserve earlier phase evidence without repeatedly refreshing it. Protected PR review and required checks remain separate merge gates.

## Phases

- [x] **Phase 25: Admit DMG PPU Fixtures and Controls** — Establish exact eligible inputs and a bounded runner that reports real failures. (completed 2026-12-04)
- [ ] **Phase 26: Fetch-Latched DMG Pixels** — Emit background/window pixels from bounded fetched-data FIFOs with observable fetch-time sampling.
- [ ] **Phase 27: Window and Object Timing** — Make supported restart/stall behavior and the HBlank boundary follow pixel-transfer progress.
- [ ] **Phase 28: Continuation, Performance, and Scope Qualification** — Establish continuation and model regression evidence at the final head within the existing cost policy.

## Phase Details

### Phase 25: Admit DMG PPU Fixtures and Controls

**Goal**: Developers can reproduce and interpret a fixed DMG PPU test corpus whose identities, rights, models, and result protocol are explicit.
**Depends on**: Nothing
**Requirements**: PPU-01, PPU-02
**Plan cap**: 6
**Plans**: All five active plans (25-02 through 25-06) are complete; 25-01 remains a historical 0/9 halt under the superseded scope.
- [x] 25-01-PLAN.md
- [x] 25-02-PLAN.md
- [x] 25-03-PLAN.md
- [x] 25-04-PLAN.md
- [x] 25-05-PLAN.md
- [x] 25-06-PLAN.md (reserved gap plan)
**Success Criteria** (what must be TRUE):
  1. All four required Mooneye cases have immutable source/helper, tool/build, ROM, notice, model, software launch/result protocol, and finite-budget identities; exactly four of four are admitted. The five Mealybug cases remain in the excluded inventory with their unresolved rights/model reasons.
  2. The offline PPU runner records all four rows and derived eligible/executed totals with distinct pass, fail, invalid, wrong-model, missing, and timeout outcomes. Missing inputs and deliberately wrong outputs cannot produce a successful run.
  3. Independent project-owned timing/pixel controls accept known outputs and reject changed outputs across fetch, scroll, window, object, palette/priority, and boundary behavior; the existing CPU/timer-only Mooneye admission contract remains intact.
  4. Reports label Mooneye author-attested model expectations, project-owned software controls, and GabbaBoy software execution separately; they disclose excluded Mealybug cases and retain current renderer failures without converting them into passes.

**Current progress**: Plans 25-02 through 25-06 completed the four-case admission and reproduction record, independent pixel/timeline controls, package/offline/boundary gates, one-shot corpus execution and truthful result ledger, and the reserved integration gap fixes. All four pinned Mooneye cases are eligible and executed; zero passed, with two timeouts and two source-signature failures. This is the required honest software result, not a renderer pass. The five Mealybug cases remain excluded with their reasons. PPU-01 and PPU-02 are complete as admission, protocol, and evidence requirements. The original Plan 25-01 0/9 halt remains historical under the superseded scope.

### Phase 26: Fetch-Latched DMG Pixels

**Goal**: Supported DMG background/window pixels reflect the bytes fetched on the machine timeline, including register-write and fine-scroll boundary cases.
**Depends on**: Phase 25
**Requirements**: PPU-03
**Plan cap**: 8
**Plans**: 7/7 plans executed
**Wave 1**
- [x] 26-01-PLAN.md

**Wave 2**
- [x] 26-02-PLAN.md

**Wave 3**
- [x] 26-03-PLAN.md

**Wave 4**
- [x] 26-04-PLAN.md

**Wave 5**
- [x] 26-05-PLAN.md

**Wave 6**
- [x] 26-06-PLAN.md

**Wave 7** *(current)*
- [x] 26-07-PLAN.md
**Success Criteria** (what must be TRUE):
  1. Project-owned boundary cases demonstrate that tile-map and low/high plane-byte writes affect only data whose fetch has not yet occurred; changing VRAM after fetch cannot rewrite queued pixels.
  2. The supported DMG background/window path emits decoded pixel data from a bounded per-instance FIFO, with startup and fine-scroll discard matching independent project-owned expected pixels/timestamps. The four Mooneye ROMs provide timing observations only and are not represented as pixel-image references.
  3. Split execution and focused state save/load checks preserve partial fetch and FIFO state as it is introduced, under an explicit format/behavior compatibility decision; per-instance controls reject hidden cross-instance state.

### Phase 27: Window and Object Timing

**Goal**: Supported DMG window/object cases produce their expected pixels and variable transfer boundaries through fetch progress on the shared timeline.
**Depends on**: Phase 26
**Requirements**: PPU-04, PPU-05, PPU-06
**Plan cap**: 10
**Plans**: TBD
**Success Criteria** (what must be TRUE):
  1. Independent project-owned window/object/register-write cases match the declared transparency, palette, and priority rules using fetched background/object data. No Mealybug screenshot is treated as admitted evidence.
  2. Fine-scroll discard, window restart, and supported object fetch stalls produce the expected variable mode-3 duration, and HBlank starts after exactly 160 visible outputs. Negative controls reject fixed-duration or constant per-object substitutes.
  3. STAT interrupts, mode readback, LY timing, and CPU VRAM/OAM access agree at the observed transfer-to-HBlank boundary, including cases where window/object work moves that boundary.
  4. Window and object fetch continuation fields are serialized and validated when introduced, and unsupported edge/model behavior remains explicit rather than inferred from unrelated fixture passes.

### Phase 28: Continuation, Performance, and Scope Qualification

**Goal**: Embedders can rely on the new DMG pipeline's continuation and declared model results, with measured cost and explicit evidence limits.
**Depends on**: Phase 27
**Requirements**: PPU-07, PPU-08, PPU-09, PPU-10
**Plan cap**: 8
**Plans**: TBD
**Success Criteria** (what must be TRUE):
  1. Final-head forks saved during background fetch, FIFO push, window restart, and object fetch produce the same future pixels and timing as uninterrupted execution; hostile/omitted-field controls reject invalid states before mutation.
  2. Focused CGB regression controls pass at the final milestone head and show the DMG implementation did not alter the existing CGB rendering/timing path.
  3. The existing deterministic Cachegrind instruction-count limit passes unchanged, and a fixed PPU-heavy DMG workload records its build/model, emulated work, output digest, and Ir result without trading correctness for cost.
  4. The final corpus report and support documentation name the exact admitted inputs, model, eligible/executed outcomes, remaining exclusions, and software evidence classes while retaining every accepted v0.4 gap and failed Acid2 disposition.

## Progress

Phases execute in numeric order, with an owner boundary after each phase.

| Phase | Milestone | Plans Summarized | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 25. Admit DMG PPU Fixtures and Controls | v0.5 | 6/6 | Complete    | 2026-12-04 |
| 26. Fetch-Latched DMG Pixels | v0.5 | 7/7 | In Progress | — |
| 27. Window and Object Timing | v0.5 | 0/TBD | Not started | — |
| 28. Continuation, Performance, and Scope Qualification | v0.5 | 0/TBD | Not started | — |

## Next

**Current stage:** Phase 25 is complete after protected PR #161 merged. Preserve its historical Plan 25-01 0/9 halt and actual four-case timing result of 4/4 executed, 0/4 passing; this is not renderer success. Phase 26 Plans 26-01 through 26-07 are complete. Plans 26-01 through 26-03 established and checked the supported-DMG fetch/state path and startup contract. Plan 26-04 fixed WX<7 window clipping and verified retained window bytes and continuation. Plan 26-05 verifies wrapped FIFO backpressure, per-instance isolation, lifecycle cleanup, and state domains; all 16 source-copy mutants were rejected at committed source `400277e6`. Plan 26-06 adds guest-reached and seeded public save/load continuation cuts for the nine new fetch latches; all focused positives, omissions, and inventory controls pass at committed source `459c953c`. Plan 26-07 binds the exact-base 1/1-to-2/2 state compatibility decision and software evidence; its current boundary check allows only the exact `gabbaboy.c` and `gabbaboy_test.h` blobs from `459c953c`, with negative controls for a wrong blob and any other core path. The separate historical Phase 25 snapshot still passes its original strict check. PPU-03 remains pending until the Phase 26 gates complete.

**Next phase:** Phase 27 — Window and Object Timing — after Phase 26 gates pass.

**Next route:** The Phase 26 orchestrator completes the required verification and review gates. If they pass, continue to Phase 27 under the existing v0.5 milestone authorization; keep PPU-03 pending until then.

**Next command:** `$gsd-verify-work 26`.

No owner gameplay check is needed for the source, rights, or model provenance. Do not infer renderer success from build or project-owned runner controls.
