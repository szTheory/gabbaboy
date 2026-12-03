# Roadmap: GabbaBoy

## Milestones

- ✅ **v0.1 Limited DMG Preview** — Phases 1–6 and 06.1; shipped 2026-10-10; [archive](milestones/v0.1-ROADMAP.md).
- ✅ **v0.2 Color & Cartridge Breadth** — Phases 7–15 and 15.1; shipped 2026-10-24; [archive](milestones/v0.2-ROADMAP.md).
- ✅ **v0.3 Save States & Host Contract** — Phases 16–19; shipped 2026-10-31; [archive](milestones/v0.3-ROADMAP.md).
- ⚠️ **v0.4 Evidence Floor** — administratively closed with accepted gaps after the qualified v0.4.0 release; [archive](milestones/v0.4-ROADMAP.md).
- 📋 **v0.5 DMG PPU Timing** — Phases 25–28; owner-approved 2026-12-02. Phase 25 execution is halted at the 25-01 source qualification gate; owner rescope is next.

## v0.5 — DMG PPU Timing

**Status:** Owner-approved 2026-12-02; Phase 25 plan 25-01 is halted at source qualification, with owner rescope next.

## Overview

v0.5 qualifies a bounded DMG software corpus, then replaces the synthetic transfer queue with fetched pixel data and dot-driven background, window, and object progress. The last phase qualifies exact state continuation, CGB isolation, deterministic cost, and the limits of the resulting software evidence. The existing C17 core, half-dot machine coordinator, CMake/CTest, and Python standard library remain the implementation seams. Research is [recorded here](research/v0.5/SUMMARY.md); requirements are [tracked here](REQUIREMENTS.md).

v0.4 remains closed with seven complete requirements and FIXT-01 Pending. Its unreplayed failed DMG-on-CGB Acid2 comparison, deferred Phase 24 Task 7, stale Phase 20/21/23.1 verification, and unfulfilled D-103 final-head gate remain disclosed. PR #159 completed the protected-main administrative handoff. The exact archived v0.4 roadmap/requirements, six retained phase directories, and non-active `24-02-PLAN.record` keep their existing bytes and paths.

## Planning and Approval Boundary

- This roadmap proposes four phases with plan caps totaling 32. Each cap includes one slot reserved for the single gap round; no phase has more than 12 plans. At most two review-fix rounds and one gap round apply per phase. A 50% overrun or unresolved correctness/security finding requires a rescope.
- Phase 25 execution started; plan 25-01 halted at source qualification with 0/9 eligible cases. Plans 25-02 through 25-05 and Phase 26 remain blocked pending owner rescope. Both automatic-advance flags remain false, and each completed phase stops before the next phase begins.
- **D-295 prerequisite:** The immutable plan-cap gate passed on the committed, approved roadmap revision before Phase 25 discussion. It validates the retained v0.4 tree against its exact archived authority, distinguishes only those six known directories from v0.5 plans, and rejects unknown orphans. This remains a bounded continuation prerequisite, not a product requirement or permission to move/rewrite v0.4 records or bypass the cap.
- Phase 25 must admit a nonzero model-applicable denominator for both external fixture families, including cases that discriminate the required background/window/object behavior. If source, rights, build, model, or oracle closure cannot support the planned behavior, stop and rescope before implementation; a missing case is not a pass and no unbounded replacement search is authorized.
- Public save states and model boundaries must remain coherent at each implementation phase. Decide the state-format/behavior compatibility policy before changing serialized meaning, and serialize/validate new in-flight fields when introduced. Phase 28 owns final continuation qualification, not permission to leave earlier phase states incomplete.
- Keep routine controls local and focused, with negative controls. Qualify the integrated final implementation head once; preserve earlier phase evidence without repeatedly refreshing it. Protected PR review and required checks remain separate merge gates.

## Phases

- [ ] **Phase 25: Admit DMG PPU Fixtures and Controls** — Establish exact eligible inputs and a bounded runner that reports real failures.
- [ ] **Phase 26: Fetch-Latched DMG Pixels** — Emit background/window pixels from bounded fetched-data FIFOs with observable fetch-time sampling.
- [ ] **Phase 27: Window and Object Timing** — Make supported restart/stall behavior and the HBlank boundary follow pixel-transfer progress.
- [ ] **Phase 28: Continuation, Performance, and Scope Qualification** — Establish continuation and model regression evidence at the final head within the existing cost policy.

## Phase Details

### Phase 25: Admit DMG PPU Fixtures and Controls

**Goal**: Developers can reproduce and interpret a fixed DMG PPU test corpus whose identities, rights, models, and result protocol are explicit.
**Depends on**: Nothing
**Requirements**: PPU-01, PPU-02
**Plan cap**: 6
**Plans**: 1/5 plans summarized; 25-01 is halted, and 25-02 through 25-05 are not started
- [x] 25-01-PLAN.md
- [ ] 25-02-PLAN.md
- [ ] 25-03-PLAN.md
- [ ] 25-04-PLAN.md
- [ ] 25-05-PLAN.md
**Success Criteria** (what must be TRUE):
  1. Each required Mealybug/Mooneye case has immutable source/asset, toolchain/build, ROM/reference, notice, model, boot, capture, and finite-budget identities; the eligible denominator is nonzero for each family.
  2. The offline PPU runner records eligible/executed totals and distinct pass, fail, invalid, wrong-model, missing, and timeout results. Missing inputs and deliberately wrong outputs cannot produce a successful run.
  3. Hand-authored GabbaBoy timing/pixel controls prove the harness accepts a known result and rejects a changed result, and the existing CPU/timer-only Mooneye admission contract remains intact.
  4. A report labels Mealybug author-emulator images, Mooneye author-attested model expectations, and GabbaBoy software execution separately, and records current renderer outcomes without converting failures into passes or silently excluding them.

### Phase 26: Fetch-Latched DMG Pixels

**Goal**: Supported DMG background/window pixels reflect the bytes fetched on the machine timeline, including register-write and fine-scroll boundary cases.
**Depends on**: Phase 25
**Requirements**: PPU-03
**Plan cap**: 8
**Plans**: TBD
**Success Criteria** (what must be TRUE):
  1. Project-owned boundary cases demonstrate that tile-map and low/high plane-byte writes affect only data whose fetch has not yet occurred; changing VRAM after fetch cannot rewrite queued pixels.
  2. The supported DMG background/window path emits decoded pixel data from a bounded per-instance FIFO, with startup and fine-scroll discard matching independent expected pixels/timestamps and admitted baseline/fine-scroll references.
  3. Split execution and focused state save/load checks preserve partial fetch and FIFO state as it is introduced, under an explicit format/behavior compatibility decision; per-instance controls reject hidden cross-instance state.

### Phase 27: Window and Object Timing

**Goal**: Supported DMG window/object cases produce their expected pixels and variable transfer boundaries through fetch progress on the shared timeline.
**Depends on**: Phase 26
**Requirements**: PPU-04, PPU-05, PPU-06
**Plan cap**: 10
**Plans**: TBD
**Success Criteria** (what must be TRUE):
  1. Admitted window/object/register-write cases and independent controls match the declared transparency, palette, and priority rules using fetched background/object data.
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

| Phase | Milestone | Plans Complete | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 25. Admit DMG PPU Fixtures and Controls | v0.5 | 1/5 | In Progress | — |
| 26. Fetch-Latched DMG Pixels | v0.5 | 0/TBD | Not started | — |
| 27. Window and Object Timing | v0.5 | 0/TBD | Not started | — |
| 28. Continuation, Performance, and Scope Qualification | v0.5 | 0/TBD | Not started | — |

## Next

**Current stage:** Phase 25 plan 25-01 halted at source qualification with 0/9 eligible cases. All three review findings were fixed and the independent re-review is clean. Plans 25-02 through 25-05 remain blocked; no fixture payloads were admitted.

**Next phase:** Phase 25 — owner rescope before execution resumes. Phase 26 remains blocked.

**Next command:** `$gsd-discuss-phase 25`.

Phase 25 planning produced five plans. Execution added metadata-only audit controls and halted before source qualification; no fixture payloads, hardware test, or release have been admitted. Phase 26 remains blocked until Phase 25 qualifies a nonzero eligible denominator for both fixture families with complete source, rights, model, and result evidence.
