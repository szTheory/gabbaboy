---
gsd_state_version: "1.0"
milestone: v0.5
milestone_name: DMG PPU Timing
current_phase: 28
current_phase_name: Continuation, Performance, and Scope Qualification
current_plan: 6
status: The D-330 offline inspection proved the D-327 marker matcher counted an echoed source line and the actual timestamped record. One parser correction and fresh candidate are in progress; no new ref update or workflow dispatch has occurred.
stopped_at: D-327 run 48085713235 remains terminal with no receipt. D-330 inspection evidence is conclusive; only the timestamped marker parser correction, fresh reviewed candidate, leased preflight-ref update, one manual dispatch/readback and conditional qualification route are in scope.
last_updated: "2026-12-08T16:03:01Z"
last_activity: 2026-12-08
state_head: f6c6bbf9c3d9ca1cb4da7b632e99917142145985
progress:
  total_phases: 4
  completed_phases: 3
  total_plans: 28
  completed_plans: 27
  percent: 75
last_activity_desc: The one offline D-330 inspection proved an echoed-source marker false positive; the artifact projection mismatch was not a production contract failure. The timestamp-anchored parser correction and fresh candidate are being prepared. No old evidence reread, external request, preflight ref update, dispatch, or qualification push has occurred.
---

# Project State

## Project Reference

See [PROJECT.md](PROJECT.md) and the [v0.5 research summary](research/v0.5/SUMMARY.md).

**Core value:** Run Game Boy software faithfully through a deterministic, understandable core that frontends can embed without surprises.
**Current focus:** Phase GB-28 — Continuation, Performance, and Scope Qualification

## Current Position

Phase: 28 (Continuation, Performance, and Scope Qualification)
Current Plan: 6
Total Plans in Phase: 7
Plan: 6 of 7 (Tasks 1–2 and Plan 28-07 are complete; the protected D-321 bootstrap and D-322 rerun are completed evidence; D-323 set only main's GitHub approval count to zero; D-324 reconciliation and the final four policy CTests passed; D-319 remains terminal; D-328 local retry, D-329 leased update and D-327 preflight/readback are terminal; D-330 authorizes one evidence-backed parser correction and fresh preflight.)
Status: PR #163 merged as b7f73d261591b33c91878d5cb7a7e1ca7b58992c after all required checks passed. Branch protection, strict contexts, and admin enforcement remain active; required approval count is zero. D-327 candidate f6c6bbf9c3d9ca1cb4da7b632e99917142145985 and run 48085713235 remain terminal, with no preflight receipt or qualification push. The one D-330 offline inspection proved the matcher counted an echoed source line and actual record; the artifact mismatch was only an inspection projection error. One parser correction and fresh candidate are in progress. PPU-07–10 remain Pending and Phase 28 remains incomplete.
Last activity: 2026-12-08

Progress: [███████░░░] 75%

## Qualified Release

[v0.4.0](https://github.com/szTheory/gabbaboy/releases/tag/v0.4.0) was published 2026-11-14T00:04:34Z by [43526085579, attempt 1](https://github.com/szTheory/gabbaboy/actions/runs/43526085579). Product/tag source S is `3de1b0e427f37a202be4469dd818266f359c8b20`; trusted publication control G5 is `fbea1e2cc70f7c2ab9ea5820fa92ca18ddf997e8`. These are distinct from the later documentation/lesson/boundary commits.

Fresh readback reconciles all 22 public downloads, actual pre-publish inventory, preserved original 20 tuples/notes, source archive, final receipt/checksums, product positives/game-insertion refusals, six owner evidence families and actual native consumer byte bindings. REL-01 is complete. The one conditional publication request is spent; no retry, tag move or asset replacement is authorized. [23-EVIDENCE.md](phases/GB-23-qualified-v0-4-0-release/23-EVIDENCE.md) records the actual source/run/receipt links and retained failure chronology.

## Deferred Items

Items acknowledged at the v0.4 closeout, most recent first:

| Category | Item | Status | Deferred At | Milestone |
|----------|------|--------|-------------|-----------|
| uat_gaps | GB-21 / 21-UAT-EVIDENCE.md | unknown; no open scenarios | 2026-11-17 | v0.4 |
| uat_gaps | GB-23 / 23-UAT-EVIDENCE.md | unknown; no open scenarios | 2026-11-17 | v0.4 |
| deferred_items | GB-21 / deferred-items.md: hosted PR qualification protocol | acknowledged; carried-forward note | 2026-11-17 | v0.4 |

Two items had already been acknowledged by an earlier closeout; the audit recorded five acknowledged items total after this close.

## Preserved Limits

FIXT-01 remains Pending: neither Potion Panic nor µCity has a complete source/build/ROM/header/mode/runtime chain. Do not introduce a third game candidate under the v0.4 requirement. Do not replay the Acid2 comparison or claim its cause. The v0.4.0 tag/assets and published claims remain unchanged.

The exact-final-head D-103 gate remains unfulfilled. Phase 20, 21, and 23.1 verification is stale; Phase 24 Task 7 is incomplete. These remain gaps, not passes. Preserve all historical failures and spent candidate/matrix evidence without replay. D-241 direct attempt, D-242 one-shot attempt, D-243 T56/T54, and T58 remain terminal as recorded; do not replay or repair them. D-283 does not reopen a candidate or promotion path. Keep branch protection, D-209 dispositions, released/archive bytes, and all remaining phase/milestone stops. Keep both automatic-advance flags false.

## Owner Handoff

**Completed stage:** Phase 28 Plans 28-01 through 28-05, Plan 28-06 Tasks 1–2, Plan 28-07, the protected bootstrap merge, D-324 policy reconciliation, D-319 terminal preflight, D-328 local retry, D-329 leased update, D-327 inline review, and D-327 terminal preflight readback are complete.
**Next plan:** Finish the single D-330 timestamped marker-parser correction, fresh source-bound report/key candidate, focused checks and inline no-fix review. If those pass, update the preflight ref once by lease, dispatch once, and read back once. Only a complete pass permits the existing D-317 qualification attempt.
**Next phase:** Phase 28 — Continuation, Performance, and Scope Qualification remains incomplete; no later v0.5 phase is available.
**Who acts next:** The current agent continues the owner-authorized D-330 recovery; no user action is needed.
**Next command:** `$gsd-autonomous --from 28` if this active continuation is interrupted.

Preserve terminal D-319 and D-327 evidence, candidate SHA, branch protection with zero required approvals and strict required checks, all PPU requirements as Pending, the v0.4 dispositions, and both disabled automatic-advance flags. The D-330 offline inspection is complete and proves only the marker-parser defect described in 28-06-STOP.md. One correction and one fresh candidate are authorized; no D-330 ref update or dispatch has occurred.

D-297 and D-309 continue the authorized v0.5 route. Preserve the v0.4 dispositions, work/phase caps, protected-main conditions, and both disabled automatic advance flags.

## Accumulated Context

The following Phase 23/24 routes and decisions are historical records, retained without replay. The active v0.5 route is the Owner Handoff above and [ROADMAP.md](ROADMAP.md).

- Historical Phase 24 D247 review: The tracer revision was blocked by a second launch. The corrected auto-task revision passed independent review. The native resume compatibility finding was the active stop at that point; D281 later ended terminally on unavailable source bytes, and D283 redirected the remaining work to source-independent D209 reconciliation.
- Phase 24.1 Plan 04: saved transcript evidence confirms the prelaunch refusal remained unspent, the reviewed verifier succeeded once, and the original checkout was restored. Formal verification passed 17/17 without replay. Phase 24 qualification remains separate; see the current Owner Handoff.

### Roadmap Evolution

- Historical pre-D-209 route: after the refreshed `gaps_found` audit, the owner chose to keep v0.4 open and authorized one Phase 24 rescope under D-205. The earlier plan passed independent review, but that execution route is superseded by D-212. No requirement gaps were accepted and no milestone archival is authorized.
- Phase 23.1 inserted after Phase 23: Close v0.4 requirement and verification gaps (URGENT)
- Phase 23.1 Task 5 and the sole D-196 review completed; two Critical checker issues remain open. Owner acts next with `$gsd-discuss-phase 23.1` to define bounded recovery, then `$gsd-autonomous --from 23.1` after scope authorization. The milestone remains open; finish on a clean `main` after approved reconciliation.
- Phase 23.1 recovery-scoped: D-198 records one Task 6 and one independent review for CR-01/CR-02; next route is $gsd-autonomous --from 23.1.
- Phase 23.1 D-198 Task 6 and its sole review completed. The review found a Critical YAML block-scalar U+2028 bypass; the cap is exhausted, Phase 23.1 is incomplete, and no verifier ran. Owner next runs `$gsd-discuss-phase 23.1` to decide on a new scope; no next phase/milestone is selected.
- Phase 23.1 recovery scope authorized: D-199 completes the recovery discussion and authorizes exactly one final same-plan Task 7 plus one independent review for the D-198 YAML block-scalar bypass. Resume with $gsd-autonomous --from 23.1; if the review finds a Critical or new blocker, stop before phase verification.
- Phase 23.1 D-200 recovery authorized: One same-plan Task 8 and one exact-candidate review; plan 4fbc33d passed static plan checks. Task 8 implementation has not started; next: $gsd-autonomous --from 23.1.
- Phase 23.1 blocked after Phase 23: D-200 sole exact-candidate review found Critical CR-03 and CR-04 after closing D-199 CR-01 and D-196 CR-02; the one-review allowance is exhausted, no phase verifier or further correction/review follows, and the owner acts next with $gsd-discuss-phase 23.1.
- Phase 23.1 verification stopped: Task 11 and the sole D-203 independent review are complete and clean; Nyquist/security pass and the existing Phase 23 UAT has no gaps. Stop at Phase 23.1's configured regression gate because it runs the broad phase1 build and full CTest suite, prohibited by D-103/D-203. Owner next: -discuss-phase 23.1 to decide a bounded gate or explicit scope change; no phase verifier ran.
- Phase 23.1 verification stopped: Task 11 and the sole D-203 independent review are complete and clean; Nyquist/security pass and the existing Phase 23 UAT has no gaps. Stop at Phase 23.1 regression gate because the configured command runs the broad full preset suite prohibited by D-103/D-203. Owner next: $gsd-discuss-phase 23.1 to decide a bounded gate or explicit scope change; no phase verifier ran.
- Phase 23.1 focused regression gate passed: The approved one-time gate override ran only plan_cap and planning_hygiene_controls; both passed. The original full-suite workflow.test_command was restored, the prohibited broad suite did not run, and the phase verifier is next. All four requirements remain Pending and v0.4 open.
- Phase 24 edited: edited fields: goal, success_criteria, plan_label for D-224 exact inherited-gate and replacement-diff recovery; phase number and all other phase/roadmap text preserved.
- Phase 24 edited: reconciled active Phase 24 Status and root Next route to D-224 after independent plan check found stale D-223 guidance; no other milestone/phase content changed.
- Phase 24 updated: Reconciled active Phase 24 route from D-226 to D-227. The checked boundary, exact raw-marker contract, staged direct/bootstrap and receipt-seam immutable gates, unchanged source pins, and downstream T29 qualification route are recorded; prior evidence and all limits remain unchanged.
- Phase 24 edited: D-227 plan check passed; next commit checked boundary on febaa91, then run T27 direct/bootstrap and gated T28 receipt control
- Historical D-231 handoff (superseded by D-232): D-230 T36/T37 passed; T38's candidate-one push/readback denial and failed exact-head matrix are preserved as spent. D-231 T39 gate/bootstrap passed; T40's one frozen seam rejected and is spent. D-232 is now the active bounded fixture correction: one checked boundary, one gate replacement, distinct receipt, and one new seam; then resume the existing five-file corrections and candidate-two route. Preserve D-209 and all candidate/review/matrix/closure limits.
- Phase 24 D-232 route reconciled: T42→T43→retained T41; D-231 seam rejected history stays unreplayed. Checked boundary parent is 45b62066e88f56bfc5de85b140508e93d0d77674 with gate blob 3517d774bf306979d4763616b73bf473ac22ce6d/100644 and D-231 receipt SHA-256 651fada51d9a6271550976d44ecf88e5fe58f6529127268b15b1aed03225dbee.
- Phase 24 edited: Updated active Phase 24 route and success criterion for D-236 derived invocation recovery; preserved phase number, milestone scope, accepted gaps and every candidate/review/matrix limit.
- Phase 24 edited: D-237 active route recorded after terminal D-236 immutable self-test failure; same-plan correction only, preserving candidate/review/matrix limits.

- Phase 24 D-241 terminal outcome: the final reviewed D-240 gate `037d9fb` had all pre-freeze checks pass, but its single frozen direct invocation returned 127 before the Python runner launched because zsh loop variable `path` shadowed the special `$PATH` array. Preserve `build/phase24/d240-frozen-direct.txt`/`.rc`; no receipt, writer/verifier, seam, T54, T41 or remote action occurred. The one-shot limit is spent; owner next uses `$gsd-discuss-phase 24` only if authorizing a separate scope.
- Phase 24 edited: D246 route reconciliation: Next, status, goal, success criteria 1-2, sole-plan row; criteria 3-8 and milestone scope preserved
- Phase 24 edited: Reconciled Phase 24 roadmap to the owner-authorized D280 route in the existing 24-02 slot; preserved D277-D279 terminal boundaries and all existing budgets.

## Performance Metrics

| Plan | Duration | Tasks | Files |
|------|----------|-------|-------|
| Phase 23.1 P01 | about 57 min | 3 tasks | 9 files |
| Phase GB-23.1 P01 | about 34 min (D-194 amendment) | 3 tasks | 9 files |
| Phase 24 P01 | 98 min | 3 tasks | 8 files |
| Phase 25 P02 | 76min | 3 tasks | 13 files |
| Phase 25 P03 | 366 | 3 tasks | 6 files |
| Phase 25 P04 | 34min | 2 tasks | 4 files |
| Phase 26 P01 | 57min | 2 tasks | 9 files |
| Phase 26 P02 | about 19 min (commit span; start unrecorded) | 2 tasks | 4 files |
| Phase 26 P03 | not recorded | 2 tasks | 12 files |
| Phase 26 P04 | 70 min | 2 tasks | 12 files |
| Phase 26 P05 | 55 min | 2 tasks | 8 files |
| Phase 26 P06 | 85 min | 2 tasks | 6 files |
| Phase GB-26 P26-07 | 103min | 3 tasks | 12 files |
| Phase 27 P01 | 58min | 2 tasks | 8 files |
| Phase 27 P02 | 32m | 2 tasks | 6 files |
| Phase GB-27 P03 | 62min | 2 tasks | 8 files |
| Phase 27 P04 | 77 min | 2 tasks | 10 files |
| Phase GB-27 P05 | 67min | 2 tasks | 7 files |
| Phase 27 P06 | 78 min | 2 tasks | 4 files |
| Phase 27 P07 | 38min | 2 tasks | 6 files |
| Phase GB-27 P08 | 55m | 2 tasks | 7 files |
| Phase GB-28 P02 | 37min | 3 tasks | 5 files |
| Phase GB-28 P04 | 55min | 3 tasks | 6 files |
| Phase GB-28 P05 | 36 | 3 tasks | 7 files |
| Phase GB-28 P07 | 91min | 3 tasks | 23 files |

## Decisions

- [Phase 23.1]: D-193 permits only the exact active v0.4 phase set and cap allocation; all normal caps remain unchanged.
- [Phase 23.1]: D-141's historical synthetic-plus-metadata scope is documented without satisfying FIXT-01, RIGHTS-01, DIAG-01, or DIAG-02.
- [Phase GB-23.1]: D-194 permits exactly one same-plan correction and independent review for CR-01, CR-02, and WR-01; all other D-193 stops remain.
- [Phase 23.1]: D-195: one final same-plan CR-01/CR-02 recovery and independent review authorized; preserve all other stops; next route is -plan-phase 23.1 --skip-research.
- [Phase 23.1]: D-195: one final same-plan CR-01/CR-02 recovery and independent review authorized; preserve all other stops; next route is $gsd-plan-phase 23.1 --skip-research. Use this corrected route; the immediately preceding note had a shell-expanded command.
- [Phase 23.1]: D-196 authorizes exactly one same-plan Task 5 for the two D-195 findings, followed by one independent review of its committed candidate. The plan passed review; next: -execute-phase 23.1 (Task 5 only). Any unresolved Critical/correctness/security finding or new blocker stops the phase without further code, review, or phase verification.
- [Phase 23.1]: D-196 route correction: an earlier state-entry attempt expanded the literal dollar sign. The exact current command is `$gsd-execute-phase 23.1`, resuming Task 5 only.
- [Phase 23.1]: D-198 authorizes one same-plan Task 6 for the two D-196 Critical findings and one independent review; next: $gsd-autonomous --from 23.1.
- [Phase 23.1]: D-198 Task 6 checks passed, but the sole review at `12fcb174885d7682cade9c88a5316c00fa4b0c0a` found a Critical YAML block-scalar U+2028 bypass. The review cap is exhausted; no fix or verifier follows. Owner next: `$gsd-discuss-phase 23.1`.
- [Phase 23.1]: D-199 authorizes exactly one same-plan Task 7 for the D-198 YAML block-scalar bypass and one independent review. The current Critical remains open; next: $gsd-autonomous --from 23.1. Stop before phase verification if review finds any Critical or new blocker. — This preserves the one-plan cap and all D-193–D-198 limits while allowing the owner-directed v0.4 continuation. At milestone closeout, reconcile reviewed work to main and verify a clean worktree.
- [Phase 23.1]: D-201 authorizes one formal rescope of the existing plan for CR-03/CR-04, with one correction task and one independent review. — Keep the fixed Phase 22 report contract and standard-library checker; preserve every unrelated D-193–D-200 limit and stop before verification if any Critical remains.
- [Phase 23.1]: D-202 authorizes one same-plan Task 10 for CR-05/CR-06 and one exact-candidate independent review. — Keep the fixed Phase 22 report schema and standard-library checker; preserve all other D-193–D-201 limits and stop before verification if any Critical or new blocker remains.
- [Phase 23.1]: D-203 authorizes exactly one same-plan Task 11 correction for CR-07 and one independent exact-candidate review; preserve every other D-193–D-202 stop and budget. — The owner directed a multi-perspective fan-out and instructed the agent to follow the synthesized recommendation.
- [Phase 24]: Phase 24 assessment keeps each original v0.4 criterion, owner, tracker status, audit status, historical outcome, freshness, boundary, and remaining gate distinct.
- [Phase 24]: D-205 remains the exact one-plan Phase 24 exception within the 40-plan ceiling; the assessment completes no original requirement and does not satisfy D-103.
- [Phase 24]: D-210 authorizes exactly Task 8 in the existing plan: static validation of the exact recorded Acid2 mismatch, exact notice-index reconciliation, and explicit diagnostic `--receipt` refusal. One independent review and one protected PR matrix follow; failures stop without retry. FIXT-01, Task 7, and other D-209 gaps remain.
- [Phase 24]: The configured phase1 tests are restricted to plan_cap and planning_hygiene_controls at the committed candidate; preserve the 30-second timeout and 125-control floor.
- [Phase 24]: D-07–D-10 authorized exactly one same-plan Task 4 and one independent exact-candidate review for the BOM plan-cap bypass. Task 4, the clean review, the two focused CTests, and Phase 24 verification passed; all phase plans are complete. Continue the existing v0.4 authorization with `$gsd-autonomous --from 23.1`, preserving the four Pending requirements and D-103 stop.
- [Phase 23.1]: Phase 23.1 verification remains a historical 18/18 result and stale after Phase 24 changed the shared checker; no new recovery scope is authorized. — Phase 24 passed its own focused checks and verification under D-205. Refreshing Phase 23.1 would conflate its former fifth-phase criterion with the approved six-phase cap. Keep the four requirements Pending, v0.4 open, and D-103 unfulfilled.
- [v0.4 closeout]: D-209 closes the milestone with accepted gaps. RIGHTS-01, DIAG-01, and DIAG-02 are complete for the exact admitted diagnostics; FIXT-01 remains Pending. Phase 24 Task 7, stale verification, and D-103 remain disclosed. The next command is `$gsd-new-milestone` for v0.5 DMG PPU Timing.
- [Phase 24]: D-211 authorizes one same-plan correction, one exact-candidate review, and one protected matrix for already-admitted game/fixture ROM cases; Acid2 remains excluded. — This is the bounded response to D-210 review findings. Any blocker or required-context failure stops without retry; Task 7 and v0.4 dispositions remain unchanged.
- [Phase 24]: D-213 replans the same sole recovery plan after the D-212 T10 stop. Planning passed an independent check; execution remains unapproved. A later authorized local round may iterate scoped diagnoses/fixes/retests until focused gates pass, then spend at most one fresh review and one protected matrix. The exact D-209 gaps, Acid2 failure/exclusion, Task 7 deferral and other boundaries remain.
- [Phase 24]: D-214 authorizes the fresh D-213 T10–T12 execution, local unpushed planning-boundary commit, scoped local convergence, one fresh exact-head review and one protected matrix. The old T10 attempt stays stopped; all D-209 limits and exclusions remain. Merge, phase verification, milestone closure and v0.5 are not authorized here.
- [Phase 24]: D-217 extends the sole plan to five findings across six checker files and authorizes the remaining T13 correction followed by T12. The first correction/re-review pass is spent; exactly one final pass and the existing single protected matrix remain. Preserve all D-209 statuses, no-retry boundaries, excluded ROMs, Task 7 deferral and separate closure limits.
- [Phase 24]: D-218 authorizes one correction for three D-217 static-proof blockers, one new review, and one protected matrix after clean review; no retry or phase closure — Close the reviewed runtime namespace/regex mutation and validated-revision rebinding gaps while preserving all D-209, D-103, Task 7, CI coverage, and milestone boundaries.
- [Phase 24, historical]: D-219 authorized the sole-plan integrated recovery after D-218, including its two-pass review limit. D-219's final candidate was NO-GO; D-220 supersedes that exhausted limit for the same fixed trust boundary.
- [Phase 24, historical planning checkpoint]: D-220 initially authorized planning only for scope-bounded convergence within the six-checker source boundary. The sole plan passed independent checking and the owner later authorized execution; T18/T19 and initial T20 work are complete. The current exact-head review NO-GO and continuation route are recorded above. Preserve D-209 gaps, FIXT-01 Pending, failed unreplayed Acid2, Task 7, D-103 and separate closure boundaries.
- [Phase 24]: D-222 replaces the active D-221 route with a sole-plan integrated recovery: T24 freezes the immutable local promotion gate, T25 fixes valid duplicate-name fixtures and bounds waiter subprocesses, and T26 qualifies the exact reviewed head for protected promotion. The local gate does not claim server-side enforcement; candidate two still requires a concrete in-scope first-matrix failure and causal fix. Continue the already authorized `$gsd-autonomous --from 24` after the independent plan check and planning-boundary commit; preserve D-209 and all closure/execution exclusions.
- [Phase 24]: D-225 replaces the active D-224 gate path: keep the lexical scanner strict, use pinned raw-tree lookup, preserve the D-221 source baseline and two-file T25 correction allowlist, and make one gate-only replacement. — The D-224 frozen gate failed the required no_phase_paths check. After T24 passes, T25 may adapt only the existing direct receipt seam; inherited waiter logic stays verification-only. Continue the existing autonomous Phase 24 authorization and preserve all D-209 and protected-matrix limits.
- [Phase 24]: D-225 is the active Phase 24 recovery route. D-222 promotion conditions remain inherited: at most two changed, locally qualified and freshly reviewed candidates; candidate two requires a concrete in-scope first-matrix failure and causal fix. D-225 adds one gate-only replacement before T25/T26 and does not reset candidate, review, matrix, D-209, D-103 or Task 7 limits.
- [Phase 24]: D-225 frozen result: the sole gate-only replacement e1f072f failed bootstrap with d221_source_drift on both exact correction-allowlisted sources. Five other source paths match D-221. The frozen scope stops without replacement, post-freeze immutable testing, T25/T26, review, push, matrix or merge. A new bounded scope requires owner authorization.
- [Phase 24]: D-226 authorized: keep D-221 source pins for the five non-correction paths; require the two correction-allowlisted plan blobs to equal exact original-object entries at pinned parent 7761, including mode/type/OID and parent/tree identity. Keep source/correction allowlists and candidate validation unchanged. One same-plan update, one independent check, and one gate-only replacement; frozen failure stops without another replacement.
- [Phase 24]: D-229 supersedes the D-228 route only for one new checked boundary and one gate-only replacement. D-228 T30's 39-control direct pass/bootstrap denial and T31/T32 not-started remain immutable history. D-229 adds canonical exact-map receipt construction/preflight as T33, the existing immutable seam as T34, and inherited guarded qualification as T35; no candidate/review/matrix/CI/merge/closure limits reset. Active route artifacts are reconciled; the independent plan check and checked boundary are next.
- [Phase 24]: D-231 replaces only the spent D-230 candidate-one route with one bounded candidate-two recovery. Preserve candidate one, its readback denial and failed exact-head run as immutable history; exact-reconcile matrix results on original action IDs, fix the three measured test causes with only the authorized scanner/inventory support, then use one remaining matrix and conditional same-head merge. Current plan-check boundary is a sole-parent child of d4afec00eea0a1242e4a55d7aaf77f897839b9f0 preserving gate 250d9e2f41f0b9160f9cf2f8bd61fb7f9168d67e/mode 100644.

- [Phase 24]: D-234 corrects the frozen CTest inventory selector after preserving T42/T43 outcomes; T44→T45→T46→retained T41 is the checked route. After protected reconciliation, an active-scope summary/UAT closure may record only authorized completed work with `requirements-completed: []` and Task 7 explicitly deferred; it cannot claim archived requirements or D-103 complete. — This resolves the prior plan closeout ambiguity without changing candidate, review, matrix, D-209 or release boundaries.
- [Phase 24]: D-235 preserves the D-234 `d234_checkout_head_mismatch` denial and four-row ledger without replay. After a checked docs boundary directly on D-234 gate 513037b, separate strict checkout admission at receipt creation from immutable receipt verification after the exact five source files are committed. Keep candidate-scope proof strict, one seam, and every inherited candidate/review/matrix/D-209 limit unchanged.
- [Phase 24]: D-238 separately recovers the terminal D-237 receipt-lifecycle seam failure. Preserve completed T50 and failed T48 evidence without replay; check one direct-child docs boundary, then one reviewed gate-only successor/direct/bootstrap/immediate-verifier sequence, one new seam, and only after PASS the retained inventory/exact-five-path commit. No candidate/review/matrix/remote allowance resets; D-209 gaps, Task 7, D-103, FIXT-01 Pending, Acid2 exclusion and release bytes remain unchanged.
- [Phase 24]: D-239's independent verifier-only scope passed once for candidate 7603570 after a clean read-only review; it did not authorize T41. Preserve the initial D-238 verifier failure and do not replay D-238 or D-239 operations.
- [Phase 24]: D-240 preserves authenticated receipt edition through semantic normalization and routes candidate scope through a D-240-specific validator. Keep legacy validators/allowlists, the exact five-source set, constrained adapter rebinding, closeout-only validation, and all candidate-two/review/matrix/remote/merge and D-209 limits unchanged. The pre-freeze scanner failed on four committed D-238 and eight current gate path literals; keep it unchanged and switch plan-diff pins to exact raw-path SHA-256 identities with full metadata and ten-name-set verification. Amend provisional boundary 793ad6c only after independent plan recheck.
- [Phase 24]: D-241 authorizes one final marker-only correction after clean review of unexecuted gate d0553d0; preserve that gate/review, require a nonzero D-240 marker only for the authenticated tuple, preserve D-237/D-238 markers, pass one positive/negative control, recheck the plan, amend the same ten-path docs/gate route, and obtain one final exact-diff review. No further correction/review; the frozen sequence remains unspent.
- [Phase 24, D-241 execution outcome; superseded for current routing by D-242]: the sole frozen D-240 direct invocation returned 127 before the runner launched because zsh variable `path` shadowed `$PATH`; preserve exact output/rc and never replay that operation. D-241 did not authorize T54/T41; D-242 now separately permits its bounded route.
- [Phase 24, D-242 execution outcome; current route is a fresh recovery discussion]: D-242’s one frozen direct invocation returned exit 2 with `DENY: gate_pin_not_literal`; the runner requires literal D240_PLAN_PARENT and D240_PLAN_PATH_SHA256 values while the gate aliases them to D-238 constants. Preserve `build/phase24/d242-terminal-stop.json` and exact output/rc. D-242 is terminal and authorizes no retry, repair, second review, T54/T41, candidate, or remote action.
- [Phase 24, D-243]: The owner authorized one fresh literal-pin-checked gate attempt plus conditional T54/T41; the sole plan passed independent review. The owner separately authorized exactly one docs-only protected PR after candidate-two reconciliation, limited to the five closeout records with required reviews/checks and one exact-head merge. Keep D-242 terminal. No candidate, review, matrix, or D-243 retry allowance resets.
- [Phase 24, D-243 execution outcome]: T56 passed at gate `032649e8`; the single T54 immutable seam failed terminally with `REJECT workflow-policy-coverage: Phase 24 bootstrap receipt is missing or oversized` (exit 1). Preserve `build/phase24/d243-t54-immutable-seam.txt` and `.rc`. No T54 retry/repair, candidate commit/check, T41, hosted action, or remote action followed. D-243 is spent; a new recovery discussion requires owner authorization. The docs-only PR is not eligible until candidate-two merge/reconciliation.
- [Phase 24]: D-244 uses exact D-243 receipt predecessor link — Owner authorized preserving the canonical receipt byte-for-byte and verifying its exact D-243 gate tuple read-only; only the precise D-240 cap/control delta and this provenance link may be admitted by the existing five-source predicate. No receipt writer, reissue, retry, or budget reset.
- [Phase 24, D-244 execution outcome]: The corrected sole plan passed independent checking, but the fresh T57 range stopped terminally in static preflight at `build/phase24/d244-gate-pin-preflight.py:512` (`NameError: old_mode is not defined`). Preserve `build/phase24/d244-terminal-stop.json` and `build/phase24/d244-range-a-result.json`; no branch move, review, freeze, gate self-test, direct verifier, T54, candidate predicate, or T41 ran. The frozen gate operation remains unconsumed, but this plan authorizes no repair/retry after static-preflight failure. A new `$gsd-discuss-phase 24` decision is required before any new checked scope or execution.
- [Phase 24]: D253: preserved D252 blocked review; one bounded plan correction added exact D251 verify-bootstrap dispatch and an append-only one-shot ledger in the existing 45-path summary; exact-plan review passed; all candidate/CI/remote limits unchanged.
- [Phase 24]: D254: T65 preflight stopped before object creation because no D251 runner source was pinned; one plan-fenced runner correction and exact review authorized, with no new path or operation budget.
- [Phase 24]: D255: plan review passed; fenced runner emits gate-call records while the outer collector alone owns the append-only summary ledger; T66/T67 were verified against the archived D254 plan.
- [Phase 24]: D256 authorizes one 24-02 plan correction and one exact-byte review to bind D251 issuance and the adapter span to authenticated source bytes; no operation budget added
- [Phase 24]: D256 exact-byte plan review PASS at pinned 24-02 bytes; T65 may resume read-only preflight, while tuple review/freeze/spend remain gated
- [Phase 24]: D256 T65 pre-spend stop: D231 direct-control validator cannot truthfully validate D251 runner/ledger evidence; no operation spent; further plan correction/review requires owner authorization
- [Phase 24]: D276: one bounded correction after D275 terminal BLOCK; one exact-byte/boundary review; all prior budgets preserved
- [Phase 24]: D277: preserve terminal D276; correct only anchor_order and predecessor_auth_guard fixture expectations in a fresh D269-derived package; obtain one exact-byte/boundary review with no cap or operation reset
- [Phase 24 D277 execution outcome]: the plan checker passed, but the sole exact-byte/boundary review returned terminal BLOCK because module-scope pattern and exception binders can rebind protected pins without being detected. Preserve the frozen D277 package and verdict; no controls or operations ran, and no D277 correction/review/launch may follow. Owner next authorizes any new scope through `$gsd-discuss-phase 24`.
- [Phase 25]: Plan 25-03: independent synthetic pixel/timeline controls and production report controls pass; PPU-02 stays pending until Plan 25-05 records actual external ROM runs.
- [Phase 25]: Bind archive and install evidence to a full resolved commit and the exact consumer product allowlist.
- [Phase 25]: Treat offline evidence as scoped command-shim and recursive Python-socket controls, not universal OS network isolation.
- [Phase 25]: Keep PPU-01 and PPU-02 pending until Plan 25-05 records actual external ROM execution.
- [Phase 26]: Keep the fetch-latched pixel path and its claims scoped to the supported DMG profile; do not broaden this slice to CGB.
- [Phase 26]: Adopt state format/behavior 2/2 and refuse 1/1, 1/2, and 2/1 headers before body application, without migration.
- [Phase 26]: Plan 26-02: No production change was necessary because Plan 26-01 already met the new hand-derived sampling cases; use immutable source mutants as negative controls. — The focused cases passed on the unchanged committed core. Introducing a defect solely to obtain RED evidence would misstate the implementation.
- [Phase 26]: Plan 26-03 defines first output at 8+N whole dots as a supported-DMG software contract, not a hardware measurement.
- [Phase 26]: Plan 26-03 captures SCX low bits at the named count-N callback and applies source-column N once.
- [Phase 26]: D-304 preserves the two existing owned-window failures for Plan 26-04 repair and unchanged-value re-pass.
- [Phase 26]: Plan 26-04 fixes WX<7 window clipping and verifies fetch-retained window source bytes, reachable save/load continuation, and 12 negative controls. D-305 through D-307 change only derived software boundary observations and bounded capture, not production timing or pixel expectations.
- [Phase 26]: Plan 26-05 keeps the FIFO bounded on a wrapped blocked push, preserves per-instance fetch latches through interleaving, and validates stage-specific state fields. A seeded internal cross-instance cut is software stress only; all 16 source-copy mutants are rejected.
- [Phase GB-26]: Keep guest-reached fetch cuts separate from CRC-valid public-load cuts and name their respective boundary origins.
- [Phase GB-26]: Use a distinct legal receiver value for address and cursor omissions where the accepted state permits it, so canonical-byte differences are not invalid-state false positives.
- [Phase GB-26]: Keep Phase 26 continuation as software-only evidence; PPU-03 stays pending until Plan 26-07 and the Phase 26 gates, with Phase 28 final qualification separate.
- [Phase GB-26]: D-298: accept only the exact base-bound native-state 1/1 to 2/2 compatibility disposition; reject older states without migration.
- [Phase GB-26]: Plan 26-07: permit only the exact gabbaboy.c and gabbaboy_test.h blobs from 26-06 source 459c953c in the current Phase 25 boundary check; preserve every other boundary path.
- [Phase GB-26]: Plan 26-07: preserve the four historical Mooneye non-pass outcomes and five Mealybug exclusions; make software-only claims and leave PPU-03 pending for phase gates.
- [Phase GB-26]: Native phase verification passed 19/19 truths and completed PPU-03 on 2026-12-05; source review, security, Nyquist, and the focused 33-test PPU regression passed. Preserve the historical ROM non-pass result, keep hardware equivalence unclaimed, and proceed to Phase 27 after the protected Phase 26 merge.
- [Phase 27]: Keep object fetch as a bounded DMG-only software timing model; make no hardware-equivalence claim.
- [Phase 27]: Capture raw object plane bytes at fetch reads and apply live palette and priority during later composition.
- [Phase 27]: Plan 27-03: Object fetch arbitration follows BG FIFO readiness and bounded DMG owner/stage progress; timing is a software-model contract only.
- [Phase 27]: Plan 27-03: Keep the combined local state schema at 2/2 until Plan 27-07 updates compatibility documentation and pins.
- [Phase 27]: Keep the DMG window Y trigger as retained frame history rather than deriving it from later register values.
- [Phase 27]: Keep palette application live at pixel output and bind the cutoff fixture to the committed software event schedule.
- [Phase 27]: Preserve the combined local state schema at format/behavior 2/2 until Plan 27-07.
- [Phase GB-27]: Keep mode-0 ownership on the existing shared callback after final output completion; consumers read the same mode state.
- [Phase GB-27]: Keep event offsets and tie observations scoped to the bounded DMG software model.
- [Phase 27]: Plan 27-06 preserves historical continuation rows and appends distinct current witnesses for changed object/window facts.
- [Phase 27]: Plan 27-06 establishes ordinary software-model continuation evidence only; final integrated qualification remains Phase 28.
- [Phase 27]: PPU-04, PPU-05, and PPU-06 remain incomplete because GSD requirement readiness returned 0/3.
- [Phase 27]: Continue D-298 with a current Phase 27 evidence binding while preserving the original Phase 26 pin and source identities. — The final combined state schema remains one unreleased 2/2 compatibility transition at the exact approved base.
- [Phase GB-27]: Plan 27-08: Bind current local DMG timing evidence to exact source and expectation identities; preserve D-297/D-298 and the separate Phase 28 integrated qualification boundary.
- [Phase GB-27 final verification]: The native requirement gate found PPU-04/05/06 ready after all eight summaries and passing scoped tests. Fresh goal verification passed 28/28 and dispositioned the concurrency, unclassified, boundary, and precision probe labels against the stated software contract. Historical evidence/audit records remain intact; physical silicon precision and unsupported WX/toggle behavior remain out of scope. See [27-VERIFICATION.md](phases/GB-27-window-and-object-timing/27-VERIFICATION.md) and D-308.
- [Phase GB-28]: Keep the CGB PPU baseline pinned to the fixed pre-change source and candidate core/header pinned to final Phase 27 blobs.
- [Phase GB-28]: Keep live focused receipts separate from exact committed-source qualification and preserve the actual earlier build revision.
- [Phase GB-28]: Treat the boundary comparison as software regression evidence only; PPU-08 remains pending the native requirement and final Phase 28 qualification gates.
- [Phase GB-28]: Plan 28-04 runs the unchanged cumulative cost gate before supplemental PPU Ir; the two new observations have no added threshold.
- [Phase GB-28]: Plan 28-04 binds retained CI receipts to exact source, run, workload, output, and raw-file identities; PPU-09 remains pending native readiness.
- [Phase GB-28]: Keep Phase 25's four non-passing corpus outcomes and five Mealybug exclusions at their exact historical source and reasons; do not rerun the corpus.
- [Phase GB-28]: Keep contract-only source/report validation distinct from exact-final-head qualification; PPU-07–PPU-10 remain unqualified until the separate measured receipt passes.
- [Phase GB-28]: Exclude mutable GSD progress files from the source digest so required tracking updates cannot stale the committed report; keep implementation and evidence inputs pinned.
- [Phase GB-28]: Bind the one hosted push to authenticated GitHub attempt-1 evidence and retain separate protected PR acceptance.

## Session

**Last session:** 2026-12-08T01:18:39Z
**Stopped at:** D-323 changed only main required_approving_review_count from 1 to 0; all strict contexts and the unchanged PR head still pass; merge-commit is next after final readback.
**Next command:** `$gsd-autonomous --from 28` after an independent collaborator records one approving GitHub review on PR #163's unchanged head.
**Resume file:** .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md

### Blockers

- PPU-07–PPU-10 remain Pending. D-322 attempt 2 passed on the unchanged PR head and all three strict required contexts are green. The gate-preserving merge-commit route is selected; the squash projection did not preserve the required source ancestry. GitHub requires one approval, but the authenticated user is also PR author and sole repository collaborator, so no independent reviewer is available. The owner must add an eligible reviewer; do not self-approve or bypass protection. D-318 remains terminal and is not retried.
