# Requirements: GabbaBoy

**Defined:** 2026-12-02  
**Milestone:** v0.5 DMG PPU Timing  
**Core Value:** Run Game Boy software faithfully through a deterministic, understandable core that frontends can embed without surprises.

## v1 Requirements

### DMG PPU Fixtures and Evidence

- [ ] **PPU-01 (amended by D-297)**: Each of the four required external DMG PPU fixtures is admitted only with pinned source and transitive asset identities, build tool and recipe, ROM digest, license and notices, software launch/result protocol, finite execution budgets, and stated author-attested model applicability. The active set is exactly the four researched Mooneye timing cases. The five researched Mealybug image cases remain documented as excluded because their selected image/font rights and DMG-CPU-B image provenance are unresolved; they are not required inputs and cannot be counted as eligible or passed.
- [ ] **PPU-02 (amended by D-297)**: The PPU fixture runner retains one row for each of the four required Mooneye IDs and reports eligible, executed, pass, fail, invalid, wrong-model, missing, and timeout outcomes with exact 4/4 admission and execution denominators and positive/negative controls. Mooneye author-attested expectations, independent project-owned software controls, and GabbaBoy software results remain distinct evidence classes; the excluded Mealybug cases remain outside active totals.

### DMG Pixel Pipeline and Timing

- [x] **PPU-03**: On the supported DMG profile, the background/window fetcher reads tile-map and tile-plane bytes at named fetch stages, latches them, and pushes decoded pixels into a bounded per-instance FIFO so later VRAM/register changes cannot alter pixels already fetched.
- [ ] **PPU-04**: The supported DMG path composes background and object FIFO data with the declared palette, transparency, and priority rules, and object fetch work is represented as bounded metadata and dot-driven fetch progress.
- [ ] **PPU-05**: Fine-scroll discard, window restart, and supported object fetches advance on the existing emulated dot timeline; mode 0 begins after the 160th visible pixel is emitted, without a fixed or additive mode-3 duration formula.
- [ ] **PPU-06**: STAT/mode transitions, LY timing, and CPU VRAM/OAM access restrictions follow the same DMG transfer-to-HBlank boundary produced by FIFO progress.

### State, Model Boundaries, and Performance

- [ ] **PPU-07**: A native state saved during a background fetch, FIFO push, window restart, or object fetch resumes with the same future pixels and timing as uninterrupted execution, and the state codec validates every new in-flight field before mutation.
- [ ] **PPU-08**: The existing CGB rendering/timing path remains outside the DMG timing change and passes focused CGB regression controls at the final milestone head.
- [ ] **PPU-09**: The existing deterministic Cachegrind instruction-count limit is unchanged, and a fixed representative DMG PPU-heavy workload records its build/model identity, emulated work, output digest, and Ir result.
- [ ] **PPU-10**: Published documentation identifies the exact admitted corpus and software model results, preserves the v0.4 accepted gaps and failed Acid2 disposition, and makes no physical-hardware, broad-compatibility, or CGB mode-3 claim without separate evidence.

## Future Requirements

- Physical DMG hardware capture and qualification of unmeasured silicon-specific PPU behavior.
- CGB mode-3 timing and CGB revision-specific PPU behavior.
- Broad game compatibility claims beyond the admitted corpus.

## Out of Scope

| Feature | Reason |
|---------|--------|
| CGB mode-3 timing rewrite | RM-006 remains a later milestone; this change guards the existing CGB path as a regression boundary. |
| Physical hardware qualification | No physical-console observation is part of the scoped research or available evidence. |
| New game-fixture search, including FIXT-01 candidates | FIXT-01 remains Pending under the accepted v0.4 closeout and is not reopened by PPU fixture research. |
| Replaying or explaining the failed DMG-on-CGB Acid2 comparison | Its recorded failure and unproven cause remain unchanged. |
| Unreviewed bulk imports, third-party assets, or new runtime/test frameworks | Only the bounded candidate cases and existing C17/CMake/CTest/Python-standard-library stack are in scope. |
| Broad compatibility or support claims | Acceptance is limited to the exact admitted DMG corpus, declared software profile, and automated project controls. |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| PPU-01 | Phase 25 | Complete |
| PPU-02 | Phase 25 | Complete |
| PPU-03 | Phase 26 | Complete |
| PPU-04 | Phase 27 | Gaps Found |
| PPU-05 | Phase 27 | Gaps Found |
| PPU-06 | Phase 27 | Pending |
| PPU-07 | Phase 28 | Pending |
| PPU-08 | Phase 28 | Pending |
| PPU-09 | Phase 28 | Pending |
| PPU-10 | Phase 28 | Pending |

**Coverage:**
- v1 requirements: 10 total
- Mapped to phases: 10
- Unmapped: 0

---
*Requirements defined: 2026-12-02*  
*Last updated: 2026-12-02 after owner approval of the Phase 25–28 roadmap and Phase 25 discussion; all requirements remain Pending.*
