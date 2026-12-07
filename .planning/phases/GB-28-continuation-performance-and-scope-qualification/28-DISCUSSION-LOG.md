# Phase 28: Continuation, Performance, and Scope Qualification - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-07
**Phase:** 28-Continuation, Performance, and Scope Qualification
**Areas discussed:** Recovery scope after D-315

---

## Existing context and plan handling

| Option | Description | Selected |
|--------|-------------|----------|
| Update context | Refresh the context to record a new bounded recovery scope. | ✓ |
| Continue and replan | Replan the existing Phase 28 work after the new scope is defined. | ✓ |
| View or cancel | Inspect existing records only or stop the discussion. | |

**User's choice:** Update the context and continue to replan after the scope is defined.
**Notes:** The existing D-315 stop remains in force until the new scope is recorded. These choices do not authorize tests, pushes, diagnostics, or a PR by themselves.

## Recovery scope after D-315

| Option | Description | Selected |
|--------|-------------|----------|
| Preflight, then one attempt | One isolated push-only workflow on a dedicated branch that cannot trigger `ci.yml`, with no tests and a 15-minute cap; only if authenticated job, log, and artifact readbacks succeed, one full exact-head qualification attempt under the existing limits. No retries. | ✓ |
| One qualification attempt only | Spend one full attempt without a preflight; no retries. | |
| Keep Phase 28 stopped | Perform no further recovery; keep PPU-07–PPU-10 pending. | |

**User's choice:** “Preflight, then one attempt (Recommended).”
**Notes:** If the preflight fails or its records are unavailable, stop before qualification. If the full qualification is failed, incomplete, indeterminate, or lacks authoritative evidence, preserve the result, leave the requirements pending, and do not open a PR. Proceed to protected PR gates only after a passing receipt and independent verification.

## the agent's Discretion

- Choose the smallest isolated workflow and artifact contract that can prove Actions job/log/artifact observability without running emulator tests, CTest, or Cachegrind.
- Keep all prior Phase 28 evidence, source pins, model limits, per-test caps, protected PR conditions, and v0.4 dispositions unchanged.

## Deferred Ideas

None — discussion stayed within the Phase 28 boundary.

## Recovery scope after D-316

The owner authorized a new bounded recovery and then approved one narrow exception to the Phase 28 review-fix cap. The D-316 preflight job and artifact were successful, but the checker rejected GitHub's bare workflow path. The same candidate's `ci.yml` failed YAML parsing at its unquoted step-name colon and created no jobs.

| Decision | Selected scope |
|---|---|
| Existing-plan handling | Update context and replan the existing Plan 28-06 slot; do not add a plan or phase. |
| Review cap | One third review-fix round only, after the two rounds already used by D-314 and D-316. This is an exception, not a reset. |
| Source fixes | Accept only the exact bare workflow path with all current independent identity checks intact; correct the CI YAML and add a dependency-free syntax guard plus positive/negative controls in CTest and the expected inventory. |
| Hosted qualification | Exactly one fresh 15-minute-capped, push-only, no-test preflight; only a full authenticated readback at the same candidate permits one full qualification attempt. No retry or extra diagnostic. |
| Autonomy | Continue through remaining v0.5 work without routine phase approvals. Keep auto-advance flags false and preserve all actual verification, protected-PR, resource, correctness, and milestone gates. |

The owner's approval was: “Follow your recommendations. Yeah, I approve that.” If one follow-up review leaves any blocker, or finds an issue outside this exact scope, stop for a new owner decision. Keep PPU-07–PPU-10 pending until exact-head qualification and the protected handoff pass.
