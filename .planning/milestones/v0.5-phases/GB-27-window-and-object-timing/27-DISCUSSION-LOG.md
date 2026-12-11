# Phase 27: Window and Object Timing - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the recommendations used.

**Date:** 2026-12-05
**Phase:** 27-Window and Object Timing
**Areas discussed:** window support boundary, object composition and timing, continuation state, evidence limits

---

## Window support boundary

| Option | Description | Selected |
|--------|-------------|----------|
| Guess broader WX/toggle behavior | Extend support using undocumented or excluded image observations. | |
| Conservative, evidence-backed support | Implement ordinary window entry/restart and label unsettled WX/toggle edges unsupported. | ✓ |

**Owner direction:** The owner authorized autonomous v0.5 work and directed the assistant to follow the recommendation (D-297). The conservative support boundary follows Phase 27 research and keeps unsupported behavior explicit.

---

## Object composition and timing

| Option | Description | Selected |
|--------|-------------|----------|
| Formula-based timing | Add a fixed deadline or summed per-object penalty. | |
| Fetch-progress timing | Advance bounded object fetch stages on the shared timeline and derive HBlank from emitted output. | ✓ |

**Decision source:** Phase 27 acceptance criteria, D-297, and the existing Phase 26 timeline. No user-visible or hardware claim was added.

---

## Continuation state and PR boundary

| Option | Description | Selected |
|--------|-------------|----------|
| Publish Phase 26's intermediate 2/2 state schema | Merge before window/object fields, then break compatibility again. | |
| Publish one complete v0.5 2/2 schema | Keep the Phase 26 correction and Phase 27/28 work together until the final protected head. | ✓ |

**Decision source:** D-298's one-way 1/1-to-2/2 break and the D-103 exact-final-head suite boundary. The Phase 26 PR stays unmerged while the remaining milestone phases are completed; required full CI runs at the Phase 28 final head.

---

## Decided autonomously

- [Verification] — Run focused PPU/state/DMA checks per implementation wave; reserve the integrated cross-platform suite for Phase 28's exact final head, per D-103.
- [Evidence] — Keep the four admitted Mooneye identities and five historical Mealybug exclusions unchanged; no gameplay or hardware test is needed for software-only claims.

## Deferred Ideas

- Complex WX/toggle cases without independent expected observations; physical hardware qualification; new fixture searches; CGB timing changes.
