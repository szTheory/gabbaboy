# Roadmap: GabbaBoy

## Milestones

- ✅ **v0.1 Limited DMG Preview** — Phases 1–6 and 06.1; shipped 2026-10-10; [archive](milestones/v0.1-ROADMAP.md).
- ✅ **v0.2 Color & Cartridge Breadth** — Phases 7–15 and 15.1; shipped 2026-10-24; [archive](milestones/v0.2-ROADMAP.md).
- ✅ **v0.3 Save States & Host Contract** — Phases 16–19; shipped 2026-10-31; [archive](milestones/v0.3-ROADMAP.md).
- ⚠️ **v0.4 Evidence Floor** — administratively closed 2026-11-17 after the qualified v0.4.0 release. Seven of eight requirements are complete; FIXT-01 remains Pending. Phase 24 Task 7, current verification for Phases 20/21/23.1, and D-103's exact-final-head suite are deferred and disclosed; [archive](milestones/v0.4-ROADMAP.md).

## Next
PR #157 completed the approved 21-path protected-main handoff at `ddae0a1e3c44962c13465d35c1fd219231136b97`; all three required contexts passed. OpenGSD 1.24.0 found verification stale because covered `24-02-PLAN.md` was absent. D-292’s first PR #159 head restored it but failed the immutable plan-cap check: 41 plan files and two active Phase 24 plans exceed archived D-205’s 40/one limits. D-293 keeps the exact bytes as `24-02-PLAN.record`, refreshes verification, and retains only the original active Phase 24 plan. Require fresh same-head review, current required contexts, server protection, and clean-main readback. No lifecycle/archive or v0.5 action follows.
## Recovery Phase

## Progress

**Scope:** Current v0.4 closeout across the five preserved phases, Phase 24, and its completed saved-evidence Phase 24.1 record. Archived milestones and requirement dispositions remain unchanged.

| Milestone | Phase | Plans Complete | Status | Completed |
|-----------|-------|----------------|--------|-----------|
| v0.4 | 20. Fixture Admission Tune-up | 9/9 | Complete | 2026-11-01 |
| v0.4 | 21. CGB Game Progress and Scene Regressions | 8/8 | Complete | 2026-11-02 |
| v0.4 | 22. Synthetic Composition and Diagnostic Gate Assessment | 5/5 | Complete | 2026-11-03 |
| v0.4 | 23. Qualified v0.4.0 Release | 9/9 | Complete | 2026-11-13 |
| v0.4 | 23.1. Close v0.4 requirement and verification gaps | 1/1 | Complete | 2026-11-16 |
| v0.4 | 24. Resolve remaining v0.4 evidence and verification gaps | 2/2 | Complete    | 2026-12-02 |
| v0.4 | 24.1. Authenticate the Phase 24 receipt locally | 4/4 | Complete | 2026-12-02 |

### Phase 24: Resolve remaining v0.4 evidence and verification gaps

**Status:** Phase 24’s local transition and six-truth verification are complete. PR #157 merged the approved handoff. D-293 corrects PR #159 after active restoration violated archived D-205’s plan-cap check. D-294 keeps the original exact plan in the untouched durable recovery checkout and publishes a non-active `24-02-PLAN.record` with only three machine-specific install prefixes replaced. OpenGSD verification status passes; the committed candidate must still pass the immutable plan-cap check. Preserve D-209 requirements/archive bytes, accepted gaps, and all terminal records.
**Goal:** Reconcile the already-published v0.4 D-209 disposition into current phase evidence and finish the approved docs-only main handoff without changing qualification or requirement status.
**Requirements:** []
**Requirement boundary:** Leave the archived v0.4 tracker authoritative: seven requirements Complete, FIXT-01 Pending. Phase 24's `requirements-completed` stays empty.
**Depends on:** Phase 23.1 (historical)
**Plan cap**: 1
**Plans:** Exactly one ordinary plan (`24-01-PLAN.md`); no Phase 24 gap reserve.
- [x] 24-01-PLAN.md — Halted before preflight; no implementation or qualification work ran.

**Success Criteria** (what must be TRUE):
  1. The Phase 24 record accurately preserves D-209's seven-Complete/one-Pending requirement disposition, FIXT-01 Pending, failed unreplayed 19,840-pixel Acid2 comparison with cause unproven, deferred Task 7, unfulfilled D-103, and stale Phase 20/21/23.1 verification. It makes no D269 qualification or release claim.
  2. Phase 24.1 formal verification is based on the four saved plan summaries and original transcript evidence for both Plan 04 outcomes; the prelaunch refusal remains unspent, the verifier success ran once, and no one-shot is replayed.
  3. Active project, roadmap, state, context, lessons, continuation and audit records agree on the D-283–D-294 route and final limitations. Required sibling-core/Playstead lesson scan and read-only issue/PR triage are recorded.
  4. The Phase 24 summary, automated UAT closure and native six-truth administrative verification pass with `requirements-completed: []` and schema-valid coverage; negative controls reject false completion or protected-state changes. The live PR remains a separate final handoff gate.
  5. Before transition, `.planning/state.json` matched its recorded starting digest. The D-285/D-287 transition changed only `.planning/ROADMAP.md`, `.planning/STATE.md`, and `.planning/state.json`, and removed only the exact expired ignored `.planning/milestone.lock`; D-290 reconciled the current status and progress text to the authoritative 7/7 phase, 38/38 plan table. D-291 projection comparison found ROADMAP byte-exact, STATE byte-exact after normalizing only its generated frontmatter `last_updated`, and state.json byte-exact after normalizing only `updated_at`; both real timestamps are UTC and within the native command interval. Both pinned v0.4 archive blobs remain unchanged. Include only the actual reviewed state output in the protected PR because live main tracks that generated path; keep the ignored lock local. Do not run native milestone archive because v0.4 is already archived under D-209.
  6. The approved docs-only changes reconcile to the expected `main` head with branch protection satisfied; unrelated work is preserved and no unreviewed files are staged.
**Plans:** 2/2 plan records closed
- [x] 24-01-PLAN.md — Halted before preflight; no implementation or qualification work ran.
- [x] 24-02 administrative outcome record — D283 closeout and D291 local transition are complete; the summary and closeout retain the outcome, and D294 preserves the original source in the durable recovery checkout and publishes only its path-sanitized `24-02-PLAN.record` outside active plan discovery.
