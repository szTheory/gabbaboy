# Phase 28: Continuation, Performance, and Scope Qualification - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-05
**Phase:** 28-Continuation, Performance, and Scope Qualification
**Areas discussed:** Continuation proof, CGB regression boundary, PPU cost evidence, final support claims

---

The owner had already authorized autonomous v0.5 completion, asked the engineering team to follow its recommendations, and clarified that source/provenance investigation should be handled by the team. No unresolved product choice required a new question. The selected directions below carry forward the adopted roadmap and the owner's authorization.

## Continuation proof

| Option | Description | Selected |
|--------|-------------|----------|
| Broad FIFO/window category | Keep existing broad window/FIFO coverage without proving the restart transition itself. | |
| Explicit cut matrix | Prove background fetch, FIFO push, DMG window restart, and object fetch; label guest-reached and public-load-seeded cuts separately. | ✓ |

**User's choice:** Follow the existing recommendation and complete Phase 28 autonomously.
**Notes:** State tokens remain 2/2. Use the existing field/omission controls and add the missing DMG window-restart save/load witness.

---

## CGB regression boundary

| Option | Description | Selected |
|--------|-------------|----------|
| Rendering-only checks | Use color and palette tests without an old-path timing baseline. | |
| Pinned temporal comparison | Preserve the current path and compare focused shared timing/bus boundaries with an immutable pre-change source. | ✓ |

**User's choice:** Follow the evidence-backed Phase 28 recommendation.
**Notes:** Keep this as software regression evidence and do not change CGB timing.

---

## PPU cost evidence

| Option | Description | Selected |
|--------|-------------|----------|
| Legacy gate only | Keep the existing CPU/device-heavy Cachegrind workloads as the only cost evidence. | |
| Separate PPU measurement | Preserve the legacy gate and add a fixed, independently checked PPU-heavy scene with a separate Ir receipt and no new threshold. | ✓ |

**User's choice:** Follow the existing recommendation.
**Notes:** Use the existing project-owned scene/test helpers and Linux CI Valgrind route; do not add an external fixture or claim host real-time speed from Ir.

---

## Final support claims

| Option | Description | Selected |
|--------|-------------|----------|
| Reuse historical wording | Continue describing the Phase 25 ROM run as the current implementation result. | |
| Separate immutable evidence | Preserve Phase 25's 4/4 executed, 0/4 passed result as history and publish Phase 28's source-bound software qualification separately. | ✓ |

**User's choice:** Follow the recommendation and finish the authorized milestone.
**Notes:** Preserve five fixture exclusions, v0.4 accepted gaps, the unreplayed Acid2 result, and all hardware/gameplay limits.

---

## the agent's Discretion

- Exact plan decomposition and test names within the eight-plan cap.
- Choosing and pinning the correct pre-change source revision for CGB comparison.
- Selecting the smallest existing project-owned guest generator for the fixed PPU-heavy workload.
- Reusing or adding the narrowest fixture row needed to witness window restart.

## Deferred Ideas

- Physical DMG qualification, CGB mode-3 timing, new external fixtures, and broad game-compatibility claims remain outside this phase.

## Execution correction — D-298 current-source pin

The final Plan 28-01 pin check found that the D-298 guard required the current fork files to remain byte-for-byte equal to Phase 27, even after the authorized Phase 28 restart witness extended those same files. Preserve the exact D-298 base, 2/2 disposition, and all Phase 27 expectation, fork-source, and summary references. Bind the current Phase 28 fork files to immutable source revision `715ee068b64bc89efea5bf02e2f2919f51c0e870`, verify its ancestry from the completed Phase 27 evidence, and reject any later change to those pinned files. This is a source-evidence correction within Plan 28-01; it changes no serialized meaning, compatibility token, operation budget, or phase scope.
