# Phase 25: Admit DMG PPU Fixtures and Controls - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-02
**Phase:** 25-Admit DMG PPU Fixtures and Controls
**Areas discussed:** Required corpus, Fixture provenance and rights, Result protocol

**Context update:** 2026-12-03, after plan 25-01 halted at source qualification

---

## Required corpus

| Option | Description | Selected |
|--------|-------------|----------|
| Fixed nine-case corpus | Five Mealybug DMG images and four Mooneye DMG timing cases; all exact IDs remain visible through admission and execution. | ✓ |
| Narrowed subset | Reduce the candidate list while keeping both fixture families and selected behavior coverage. | |
| Broader suite import | Add more suite cases or model variants beyond the researched candidates. | |

**User's choice:** Follow the recommended option after the multi-lens review.
**Notes:** Require exact source, asset, rights, build, model, oracle, capture, and timeout closure for all nine. Stop and rescope if closure fails; do not silently drop or replace cases.

---

## Fixture provenance and rights

| Option | Description | Selected |
|--------|-------------|----------|
| Exact checked-in bytes with separate reproduction | Keep pinned ROM/reference bytes and notices in the repository; reproduce only through an explicit offline-independent workflow. | ✓ |
| Fetch and rebuild during every test run | Resolve upstream and assemble candidates as part of normal CTest execution. | |
| Git LFS or external artifact storage | Add a separate retrieval layer for test inputs. | |

**User's choice:** Follow the recommended option after the multi-lens review.
**Notes:** Ordinary CTest must work offline, and no assembler or image package becomes a build/runtime dependency. Review transitive source and asset rights individually; exclude PPU fixtures and their builders from installed consumer packages.

---

## Result protocol

| Option | Description | Selected |
|--------|-------------|----------|
| Per-case JSON ledger plus concise CTest diagnostics | Make exact row identities and derived counts authoritative; print short diagnostics for local and CI use. | ✓ |
| CTest/JUnit only | Use registered test outcomes and JUnit as the only structured record. | |
| Text-only summary | Emit a human-readable summary without a machine-readable per-case ledger. | |

**User's choice:** Follow the recommended option after the multi-lens review.
**Notes:** Preserve fixed inventory membership and distinct eligible/executed counts and pass/fail/invalid/wrong-model/missing/timeout outcomes. Write the report before non-pass exit; controls prove classifications but cannot imply renderer correctness.

---

## the agent's Discretion

The owner delegated these choices to the recommended options. The planner may select JSON key names, report path, checker decomposition, and concise CTest names within the locked semantics. No new dependency is justified.

## Deferred Ideas

None.

---

## Source qualification follow-up — 2026-12-03

The owner chose to update the existing context and proceed with replanning the five existing plans after being told that the current context was stale and the plans would need replanning to use updated decisions.

No new product gray area was reopened. The fixed nine-case corpus, per-asset rights standard, model qualification, fail-closed result protocol, and stop conditions were already selected in the prior discussion. The new execution evidence is recorded in `25-CONTEXT.md`: 0/9 source-qualified, 0/9 eligible, no payloads admitted, and both PPU requirements remain Pending.

## Inconclusive replan and owner direction — 2026-12-03

| Option | Description | Selected |
|--------|-------------|----------|
| Keep the current goal and stop | Preserve the fixed nine-case corpus and leave execution blocked until required evidence exists. | ✓ |
| Revise the phase contract | Change the goal or candidate boundary through an explicit roadmap/requirements decision. | |

**User's choice:** “follow ur recs.”
**Notes:** The owner followed the recommendation to keep the current goal and execution stop unchanged. No scope revision or evidence waiver was authorized. The replan remains inconclusive with no replacement plans.

## Owner authorization and bounded rescope — 2026-12-03

The owner clarified that they did not understand “qualifying evidence,” that they can play a game for ordinary hands-on validation but cannot perform deep forensic source/rights work, and asked for a recommendation followed by autonomous fan-out and milestone completion.

**Assistant recommendation:** make the four already-pinned Mooneye timing cases the exact active external corpus; retain the five Mealybug IDs and unresolved screenshot/font-rights and model-provenance reasons as explicit exclusions; use independent project-owned pixel/timing controls for image behavior; continue through Phases 25–28 under the existing caps and safety boundaries.

**Owner's choice:** “Go ahead and follow your recommendations. Fan out, unblock us. We need to finish this milestone.”

**Disposition:** D-297 records this as authorization to supersede the fixed-nine active corpus and the prior execution stop. This is a bounded requirements/roadmap revision, not a waiver of evidence. The original 0/9 result and earlier fixed-nine choice remain history. The assistant proceeds with no further routine approval prompt. No human gameplay check is required for source rights or model provenance; the active route uses machine-verifiable evidence and software tests.
