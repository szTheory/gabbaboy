# Roadmap: GabbaBoy

## Milestones

- ✅ **v0.1 Limited DMG Preview** — Phases 1–6 and 06.1; shipped 2026-10-10; [archive](milestones/v0.1-ROADMAP.md).
- ✅ **v0.2 Color & Cartridge Breadth** — Phases 7–15 and 15.1; shipped 2026-10-24; [archive](milestones/v0.2-ROADMAP.md).
- ✅ **v0.3 Save States & Host Contract** — Phases 16–19; shipped 2026-10-31; [archive](milestones/v0.3-ROADMAP.md).
- ⚠️ **v0.4 Evidence Floor** — administratively closed with accepted gaps after the qualified v0.4.0 release; [archive](milestones/v0.4-ROADMAP.md).
- 📋 **v0.5 DMG PPU Timing** — Phases 25–28; owner-approved 2026-12-02 and boundedly rescoped under D-297 on 2026-12-03. The owner authorized autonomous completion of this milestone.

## v0.5 — DMG PPU Timing

**Status:** Owner-approved 2026-12-02 and boundedly rescoped under D-297 on 2026-12-03. Phase 25 admitted and executed all four pinned Mooneye cases; 0/4 passed, and that failure ledger remains explicit. PPU-01/02 are complete as admission, protocol, and evidence requirements. Phase 26 is complete with PPU-03 complete. Phase 27 is complete with PPU-04/05/06 verified for the declared supported DMG software model. Phase 28 is incomplete: Plans 28-01 through 28-05, Plan 28-07, and Plan 28-06 Tasks 1–2 are complete. The D-309 hosted qualification at `57c79e6b` and D-310 attempt at `c52e01b` remain failures; the latter had no jobs, artifacts, or accessible log. D-318's exact-candidate push/readback is also terminal: authenticated listing showed zero Actions runs, no qualification push occurred, and no cause is claimed. D-319–D-321 added the manual-only workflow, policy checker, exact coverage checker, and stable control registry through protected bootstrap PR #163. The existing six-group CTest contract carries 16 stable helper controls. D-322's one authorized preview retry passed; D-323 set only `main`'s required approving review count to zero. PR #163 merged normally at `b7f73d261591b33c91878d5cb7a7e1ca7b58992c`; all three strict required contexts passed, branch protection remains enabled, and the pinned policy source remains in main history. Candidate `6eb9ee4fd8313f0e7a840ca510cb7be35c9ee6e2` received an inline review and one manual `workflow_dispatch`. Run `47983065165` and its sole job succeeded at the exact SHA, and the downloaded artifact matched its authenticated digest, but the local `gh api` terminal-escape guard blocked the one log readback. D-319 remains terminal with no qualification push or product PR. Under D-327, candidate `f6c6bbf9c3d9ca1cb4da7b632e99917142145985` passed local checks and inline review; run `48085713235` succeeded, but its one authenticated readback failed to verify the unique job-log record and wrote a terminal failure with no receipt. D-328's CTest retry and D-329's leased update passed. No qualification push or product PR occurred. PPU-07–PPU-10 remain Pending. No physical-hardware, broad compatibility, or gameplay claim is made.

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
- [x] **Phase 26: Fetch-Latched DMG Pixels** — Emit background/window pixels from bounded fetched-data FIFOs with observable fetch-time sampling. (completed 2026-12-05)
- [x] **Phase 27: Window and Object Timing** — Make supported restart/stall behavior and the HBlank boundary follow pixel-transfer progress. (completed 2026-12-05)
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
**Plans**: 7/7 plans complete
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

**Wave 7**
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
**Plans**: 8/8 plans complete
- [x] 27-01-PLAN.md
- [x] 27-02-PLAN.md
- [x] 27-03-PLAN.md
- [x] 27-04-PLAN.md
- [x] 27-05-PLAN.md
- [x] 27-06-PLAN.md
- [x] 27-07-PLAN.md
- [x] 27-08-PLAN.md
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
**Plans**: 6/7 plans executed; Plan 28-07 uses the single gap slot within the cap of 8
**Wave 1**
- [x] 28-01-PLAN.md — Public window-restart continuation and causal state controls
- [x] 28-02-PLAN.md — Immutable pre-change CGB shared-boundary regression

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 28-03-PLAN.md — Fixed PPU workload with independent output and timing

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 28-04-PLAN.md — Bounded Linux legacy and supplemental cost receipts

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 28-05-PLAN.md — Source-bound report, historical outcomes, and support claims

**Wave 5** *(requires completed Waves 1–4 and committed 28-06 Task 1)*
- [x] 28-07-PLAN.md — Repair retained suite failures and prepare the hosted qualification path (D-309)

**Wave 6** *(D-319–D-330 route; bootstrap merged; D-327 terminal; D-331 one CTest retry authorized; see 28-06-STOP.md)*
- [ ] 28-06-PLAN.md — Exact-final-head integrated software qualification (Tasks 1–2 complete; the protected bootstrap and D-322 retry are completed evidence. D-328's local retry and D-329's leased update passed. D-330 candidate 07e3f8b7d0fa8188420f9a7706847dca9bf6b30e passed source/report/key controls but failed `workflow_policy_coverage_controls` during Git worktree creation. D-331's one same-candidate retry passed; the other three policy CTests already passed. Rotate the deleted key/certificate once, refresh the report, review one successor candidate, then continue only through the unspent preflight route. See [28-06-STOP.md](phases/GB-28-continuation-performance-and-scope-qualification/28-06-STOP.md).)

**Success Criteria** (what must be TRUE):
  1. Final-head forks saved during background fetch, FIFO push, window restart, and object fetch produce the same future pixels and timing as uninterrupted execution; hostile/omitted-field controls reject invalid states before mutation.
  2. Focused CGB regression controls pass at the final milestone head and show the DMG implementation did not alter the existing CGB rendering/timing path.
  3. The existing deterministic Cachegrind instruction-count limit passes unchanged, and a fixed PPU-heavy DMG workload records its build/model, emulated work, output digest, and Ir result without trading correctness for cost.
  4. The final corpus report and support documentation name the exact admitted inputs, model, eligible/executed outcomes, remaining exclusions, and software evidence classes while retaining every accepted v0.4 gap and failed Acid2 disposition.

## Progress

Phases execute in numeric order. The 2026-12-06 owner correction authorizes the remaining v0.5 route through its actual verification, protected handoff and milestone gates without routine phase pauses.

| Phase | Milestone | Plans Summarized | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 25. Admit DMG PPU Fixtures and Controls | v0.5 | 6/6 | Complete    | 2026-12-04 |
| 26. Fetch-Latched DMG Pixels | v0.5 | 7/7 | Complete    | 2026-12-05 |
| 27. Window and Object Timing | v0.5 | 8/8 | Complete    | 2026-12-05 |
| 28. Continuation, Performance, and Scope Qualification | v0.5 | 6/7 | In Progress | — |

## Next

**Current stage:** D-333 scope is recorded and the revised existing Plan 28-06 passed independent planning review and decision coverage (26/26). No source change or hosted job has started. D-332 candidate `b00b0f8bf89fbd1c996e67213df3777548ebd9b4` and qualification run 48117869759 remain terminal history; the performance source-identity failure is understood from retained evidence, while the native CTest/inventory cause remains unknown because no encrypted diagnostic archive was retained.

**Completed stage:** Phase 28 Plans 28-01 through 28-05, Plan 28-06 Tasks 1–2, Plan 28-07, the protected bootstrap handoff, and the D-333 replan/check of Plan 28-06 Task 3. Phase 28 remains incomplete.

**Next phase:** Phase 28 — Continuation, Performance, and Scope Qualification remains the current incomplete phase; v0.5 has no later phase to enter before it closes.

**Next command:** `$gsd-execute-phase 28` to execute the sole remaining D-333 recovery task under its existing limits.

**Next plan:** Plan 28-06 Task 3 has one bounded D-333 recovery cycle. Correct only the stale `tests/expected-tests.txt` blob pin in the PPU cost workload; keep the native inventory and diagnostics contract unchanged without direct evidence. Focused checks and one no-fix review gate one leased preflight update/dispatch/readback. A complete readback gates one exact-SHA qualification rerun. Any failed or ambiguous gate ends the cycle with PPU-07–PPU-10 Pending and no product PR.

**Next route:** Preserve D-332 and all earlier evidence. Execute D-333 only in its isolated checkout and evidence namespace, with the existing 15-minute preflight, 60-minute native, 40-minute performance, 600-second Cachegrind, and per-test caps. A pass still requires independent receipt verification and the protected product PR/check/merge gates. Branch protection and strict checks remain active; requirements stay Pending until all gates pass; both automatic-advance settings remain false.

PPU-07–PPU-10 remain pending. The four historical Mooneye outcomes and hardware/gameplay limits remain as recorded.
