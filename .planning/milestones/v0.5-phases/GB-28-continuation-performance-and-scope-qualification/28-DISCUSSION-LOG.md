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

## Recovery scope after D-318

| Decision | Selected scope |
|---|---|
| Existing-plan handling | Auto-selected “Update context and replan” for the existing Plan 28-06 slot; keep all seven plans and the phase count unchanged. |
| Preflight trigger | Auto-selected the recommended protected `workflow_dispatch` route after the D-318 push produced no authenticated run. First put the manual-only preflight workflow on `main` through a protected workflow-only PR. |
| Candidate and readback | One fresh reviewed exact-SHA candidate and exactly one 15-minute no-test dispatch. Checker must bind the exact manual event/ref/SHA, workflow identity, one job, logs, artifact, and artifact record. No push fallback, second dispatch, diagnostic, or retry. |
| Diagnostics key | Generate a fresh ignored keypair because D-318's private key was removed; update only the two certificate declarations, refresh the report, then conduct one independent no-fix source review. Any finding stops before dispatch. |
| Qualification | Only a passing authenticated preflight permits the still-unspent D-317 one-time exact-head qualification attempt with unchanged native/performance/Cachegrind/per-test caps. |
| Protected gates | Bootstrap PR must pass normal required review/checks before merge. A passing qualification still requires independent verification and the existing protected Phase 28 product PR gates. |
| Autonomy | Continue the remaining v0.5 milestone without routine prompts. Keep `workflow.auto_advance` and `workflow._auto_chain_active` false. |

This route was selected automatically under the owner's explicit GSD-autonomous milestone authorization and the latest evidence. D-318 remains historical terminal evidence; its attempt is not revived. GitHub documents that `workflow_dispatch` requires the workflow file on the default branch and can be dispatched against another branch; see [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch). The `ci.yml` push selector currently lists only `main` and the Phase 28 qualification branch, so the dedicated preflight ref remains outside that push-triggered CI lane; the plan must verify this against the frozen candidate.

## Bounded bootstrap-policy extension after plan preflight (D-320)

The independent plan preflight found that main's exact workflow policy rejects the new workflow path and the timeout ledger rejects its new 15-minute job without a registered row. Auto-selected the bounded recommendation: the protected bootstrap PR contains exactly the manual-only preflight workflow and the existing workflow-policy checker update for its exact path and diagnostic-only timeout, with focused positive and negative controls. Both existing gates remain active. No broad allowlist, skipped check, branch-protection change, retry, additional plan, or review-fix round is permitted. Any independent source-review finding stops before dispatch.

## Coverage-gate correction (D-321)

Independent review of the current PR #163 head found its workflow-policy source changes fail the frozen coverage checker, and the controls were not represented by stable registry IDs. The autonomous recommendation is accepted: revise only the current Plan 28-06 bootstrap to exactly four paths (workflow, policy checker, coverage checker, and policy-control registry), retain all six existing test groups, and register one positive plus 15 causal negatives in the existing `helpers` group. Commit the marked policy source before the coverage checker and registry pin its exact commit and digest. Verify source-commit reachability and digest through the actual protected merge mode before dispatch. Keep all normal gates and the single preflight/conditional qualification limits unchanged; no CTest names, expected inventory, timeout budget, retry, or extra review-fix round is added. Continue the rest of v0.5 autonomously without routine prompts; stop at any failed/ambiguous gate or actual phase/milestone boundary.


## D-322 — Owner authorization (2026-12-08)

The owner accepted the recommendation to rerun the two failed preview-package waiters once, on unchanged PR #163 head, after confirming the exact-head CI run is successful. This authorization adds only that single CI operation. The dependent preview-package-smoke aggregate is part of the same failed-job rerun. No source changes, branch-protection changes, extra preflight dispatch, qualification attempt, or further retry are authorized. If any rerun result fails or is ambiguous, stop. If all required contexts pass, continue autonomously through the existing protected merge, preflight, qualification, receipt, and product-handoff gates.

## D-323 — Sole-developer review-count setting and bootstrap merge (2026-12-08)

At the owner's direction, changed only classic `main` branch protection's required approving review count from 1 to 0. The rule remains enabled with strict `required-native`, `fixture-repro`, and `preview-package-smoke` checks and admin enforcement; a fresh read found no overlapping rulesets. D-322's single retry passed both installed-package jobs and their aggregate. PR #163 then merged normally at `b7f73d261591b33c91878d5cb7a7e1ca7b58992c`. Post-merge reads confirmed the exact four bootstrap paths, active manual workflow, and reachable policy source commit/digest. Local exact-head source review, strict CI, the one manual preflight, and the conditional one-time qualification remain separate gates. Preflight and qualification are still unspent; proceed with candidate preparation without another protection change.

## D-324 — Reconcile the manual preflight policy on the Phase 28 line (2026-12-08)

The protected bootstrap's manual-only workflow exposed an obsolete push-only guard retained by the older Phase 28 branch. The live policy check rejected the protected workflow before any preflight dispatch. Removed that duplicate guard and its stale self-test, kept D-321's exact manual guard and all 16 stable controls, and made the CI-overlap mutation operate on the branch list actually configured on this line. The branch-aware helper's exact source bytes and the sole allowed policy-function removals are pinned in `verify-workflow-policy-coverage.py`. The policy source commit is `81acc5f11c115e399c1c507a199aa11357d11b58`; its SHA-256 is `325b1ec50002c75dbbb6b0c4c8daf3bf4d11ac1a55cee7bfe8d891a868a7e579`. The fresh configured four-test policy CTest slice passed. This pre-freeze correction uses no dispatch or qualification attempt and changes no resource or phase cap.


## D-333 — One bounded recovery cycle after the D-332 qualification failure (2026-12-08)

The owner authorized one new bounded cycle in the existing Plan 28-06 slot. Retained evidence proves that the performance gate stopped before measurement because the `tests/expected-tests.txt` source pin in `tests/data/ppu-cost-workload.json` is stale. The native failure archive is absent, so its CTest/inventory cause remains unknown and must not be guessed.

| Decision | Selected scope |
|---|---|
| Existing-plan handling | Update context and replan only existing Plan 28-06; keep seven plans and the phase count unchanged. |
| Evidence and correction | Use retained evidence only; update only the proven stale manifest blob pin. Preserve the native inventory and diagnostics contract without unsupported edits. |
| Candidate gates | Prepare one fresh diagnostics key/certificate and source-bound report, run focused checks, and complete one inline exact-head no-fix review. |
| Preflight | After local gates pass, make one leased preflight-ref update and one 15-minute-capped no-test dispatch/readback at the corrected exact SHA. |
| Qualification | Only a complete authenticated preflight pass permits one qualification rerun at that same SHA under the existing 60-minute native, 40-minute performance, 600-second Cachegrind, and per-test caps. Any failed, missing, or ambiguous gate is terminal. |
| Handoff | On qualification pass, continue exact-receipt verification and the existing protected product PR/check/merge route. Otherwise leave PPU-07–PPU-10 Pending and open no product PR. |

The owner selected the recommended bounded recovery and confirmed the fresh preflight scope. This does not add a plan or phase, reset a resource limit, or permit another retry after failure.
