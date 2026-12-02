# Phase 24: Resolve remaining v0.4 evidence and verification gaps - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in `24-CONTEXT.md` — this log preserves the alternatives considered.

**Date:** 2026-11-17; updated 2026-11-21 and 2026-11-30
**Phase:** 24-Resolve remaining v0.4 evidence and verification gaps
**Areas discussed:** Additive verification evidence, requirement closure with gaps, bounded recovery, Python immutable-loader execution context, source provenance, review and protected-CI controls, CI efficiency, automated verification, conditional merge, and D-209-compatible milestone closeout

---

## BOM normalization and plan-cap regression

| Option | Description | Selected |
|--------|-------------|----------|
| Strip one leading BOM and reject a repeated BOM | Normalize exactly one leading U+FEFF before the canonical frontmatter fence; fail closed if a second remains. | ✓ |
| Reject every BOM | Fail closed without normalization, which would reject BOM-prefixed plans accepted by the upstream reader. | |
| Decode all plan inputs with UTF-8-SIG | Centralize BOM removal at decoding, but changes multiple reader paths instead of the narrow classifier. | |

**User's choice:** The owner said to follow the bounded recovery recommendation after the fresh Critical review. This locks one same-plan correction and one clean independent review.

## D-206 bounded v0.4 closeout

The owner authorized a bounded closeout after asking how to finish the milestone and return to `main` through a PR. The decision reuses Phase 24's sole existing plan, preserves all eight original acceptance criteria and owners, uses only the named Potion Panic/µCity/Acid2/gbmicrotest sources, requires component-specific rights and notices before repository/public-CI staging, and spends one full exact-candidate PR CI matrix only after the candidate is frozen. Unresolved criteria remain Pending; no gap acceptance, extra plan/phase, broad local suite, additional full-CI retry, third lifecycle retest, release/tag/asset change, or unauthorized worktree removal is allowed. The exact route is `$gsd-execute-phase 24` after independent plan approval, then `$gsd-autonomous --from 24` for the remaining authorized milestone lifecycle.
**Notes:** The BOM policy stays local to the existing Python standard-library plan classifier. The independent advisor found that a repeated leading BOM must fail closed or it could remain unrecognized. Python's official [UTF-8-SIG codec documentation](https://docs.python.org/3.13/library/codecs.html#encodings.utf_8_sig) describes BOM handling at the start of the byte stream.

| Option | Description | Selected |
|--------|-------------|----------|
| Immutable production-CLI paired controls | Use the same BOM-prefixed Phase 24 plan path and fixture; vary only gap_closure true/false and require the specific D-205 gap refusal or ordinary-plan pass. | ✓ |
| Helper-only classifier control | Checks the parser helper but not immutable input, the D-205 rule, or CLI refusal behavior. | |
| Add a new CTest identity | Makes the gate surface larger despite an existing self-test and focused CTest. | |

**User's choice:** Follow the production-CLI regression recommendation and preserve the existing two CTest identities.
**Notes:** The negative must require the exact plan-cap-d205-phase24-gap refusal; the ordinary-plan twin must pass. Run only plan_cap and planning_hygiene_controls after cheap direct checks, retaining their existing timeout and control floor. A separate Critical or blocker found by the one fresh review returns the phase to the owner.

---

## Additive verification evidence

| Option | Description | Selected |
|--------|-------------|----------|
| Add focused current evidence additively | Write a commit-pinned point-in-time Phase 24 record, preserve the historical Phase 20/21 reports and stale statuses, and avoid the prohibited broad suite. | ✓ |
| Defer all freshness work to the final milestone gate | Leave the stale coverage unexplored until the exact-final-head D-103 gate. | |

**User's choice:** The owner selected this discussion area and instructed a multi-role fan-out with automatic adoption of the synthesized recommendation. The additive evidence recommendation was adopted.
**Notes:** Focused checks are not full Phase 20/21 re-verification. The broad-suite gate remains separate and unresolved.

---

## Read-only candidate research

| Option | Description | Selected |
|--------|-------------|----------|
| Repository records only | Use committed candidate and diagnostic records without new source-page research. | |
| First-party metadata for existing items | Consult only creator/upstream metadata for the existing candidates and diagnostic sources; do not fetch payloads, make a rights decision, or add candidates. | ✓ |

**User's choice:** The owner selected this discussion area and instructed automatic adoption of the synthesized recommendation. The bounded first-party metadata recommendation was adopted.
**Notes:** The Potion Panic creator page links to Codeberg and displays page-level license labels; linked Codeberg pages for Potion Panic and µCity could not be fetched by the browser. The µCity GitHub v1.3 release page exposes tag metadata and a short commit prefix. These observations do not establish payload identity, component rights, or permission.

---

## Phase exit with gaps

| Option | Description | Selected |
|--------|-------------|----------|
| Require original requirement criteria to be satisfied | Keep Phase 24 blocked until the four Pending requirements meet their original evidence criteria, which needs separate fixture/rights authority and more evidence. | |
| Complete the bounded reassessment with gaps retained | Complete Phase 24 only when its additive evidence map and controls pass; keep all four requirements Pending and v0.4 open. | ✓ |

**User's choice:** The owner selected this discussion area and instructed automatic adoption of the synthesized recommendation. The bounded reassessment recommendation was adopted.
**Notes:** Phase completion does not imply requirement satisfaction or milestone completion. The existing 40-plan total ceiling remains in force; Phase 24 has one plan slot.

---

## the agent's Discretion

- Choose existing focused CTest targets based on the covered files and claims touched by the one plan; keep identities stable and run cheap checks first.
- Use exact-commit evidence and automated negative controls to prevent false requirement-completion or milestone-closure claims.
- Reuse existing Python standard-library and CMake/CTest patterns; add no dependency without demonstrated need.

## Deferred Ideas

- Candidate-specific rights determination and any fixture/source payload acquisition, build, run, or admission require separate explicit authorization.
- The D-103 exact-final-head broad suite and v0.4 milestone archival remain separate owner-controlled gates.

---

## Post-T6 results and original-criterion reconciliation (2026-11-17)

The owner directed a full fan-out across the relevant product, rights/security, emulator/rendering, QA, architecture, and operations perspectives, and asked to follow the synthesized recommendations. Read-only source inspection and three independent criterion reviews completed. No code implementation edits, tests, emulator runs, or rights outreach occurred in this discussion.

### Acid2 mismatch: preserve the failure, separate the criterion

| Option | Description | Selected |
|--------|-------------|----------|
| Require all three profile comparisons to pass DIAG-01 | Treat the 19,840/19,840 DMG-on-CGB mismatch as a blocker for the original requirement. This matches the active plan's stricter gate but adds a condition absent from the original criterion. | |
| Apply DIAG-01 literally; track the cross-model result separately | Keep the mismatch as a failed runtime result; reconcile the requirement against admitted derivatives, glyph replacement, text mask, provenance, rights, and composition labeling. Do not claim a cross-model pass or timing qualification. | ✓ |
| Rerun, modify the mask, or change the reference | Could produce more diagnostic information but repeats a prohibited Acid2 run or changes independently pinned evidence. | |

**Owner direction:** Follow the literal-criterion recommendation. The exact DMG-on-CGB comparison remains failed. Static inspection found the recorded fixed DMG compatibility palette has no colors in common with the pinned CGB reference after RGB expansion, which can explain the all-pixel result through color encoding. Because the temporary rendered PPM was deleted and no pixel map is retained, that explanation is an inference, not a verified geometry diagnosis. The active plan's all-profile match gate must be explicitly reconciled before formal DIAG-01 status promotion; no replay, mask/reference edit, or core fix is authorized.

### RIGHTS-01 and DIAG-02

| Requirement | Option selected | Scope and boundary |
|---|---|---|
| RIGHTS-01 | Mark Complete in formal reconciliation using the admitted diagnostic alternative under D-207. | Applies only to exact admitted Acid2/gbmicrotest diagnostic components and recorded notices/package exclusions; it does not clear unadmitted games or other cases. D-207 is an owner-accepted bounded interpretation. |
| DIAG-02 | Mark Complete in formal reconciliation for the selected case and roster accounting. | One eligible/executed `div_inc_timing_a` case, 512 explicit exclusions, exact source/bytes/terms, and DMG-CPU-B software scope; no full-suite or hardware claim. |

**Owner direction:** Adopt both literal-criterion recommendations and retain their original Phase 20/22 owners. The tracker remains unchanged until the authorized formal reconciliation updates all linked records consistently.

### FIXT-01 remains the blocking owner decision

| Option | Description | Selected |
|--------|-------------|----------|
| Preserve FIXT-01 and stop with the gap visible | Keep it Pending because neither named candidate has all required build/ROM/header/mode/runtime evidence. Keep excluded inputs excluded and v0.4 open. | ✓ |
| Treat current no-go records as satisfying FIXT-01 | Would claim evidence the criterion explicitly requires but the records do not contain. | |
| Expand or relax the candidate/acceptance scope | Changes the original requirement boundary or requires using excluded material; needs a separate explicit owner decision. | |

**Owner direction:** Follow the recommendation to preserve the original criterion and Pending disposition, leaving v0.4 open. Task 7 cannot start under the current plan. No third candidate, excluded converter, unlicensed `hardware.inc`, or other gap acceptance is inferred. Revisit only if the owner later directs a material change to the FIXT-01 acceptance/scope policy.

**Additional closeout note:** `THIRD_PARTY_NOTICES.md` still contains a pre-T6 sentence saying no Acid2 comparison occurred; update it to the recorded three-profile result during any later authorized closeout. Keep the fixed compatibility palette and reference fixture untouched in the meantime.

---

## D-206 bounded closeout authorization (2026-11-16)

| Lens | Evidence / risk | Adopted direction |
|---|---|---|
| Product | The v0.4 acceptance criteria already name a bounded game pair and diagnostic sources. | Keep the original eight criteria and requirement owners; no candidate expansion or gap acceptance. |
| Rights/security | Page labels do not establish every embedded component grant; unreviewed binaries or submodules can cross the public-repository/CI boundary. | Check pinned component terms/notices first; admit only exact, rights-supported payloads. Record no-go without inferring a license ban. |
| Architecture | Existing fixture admission, CGB candidate, RGBDS, acid2 mask, diagnostic, and immutable evidence tooling already cover most seams. | Extend existing standard-library/CMake/CTest paths; add no dependencies and reuse the existing Phase 24 plan. |
| QA | Phase 20/21 reports are historical and current GSD freshness is stale; focused checks and the final suite prove different things. | Add causal negatives, keep evidence labels distinct, run cheap checks first, and use one exact final-head CI matrix for D-103. |
| Operations | Opening the current branch as a PR triggers full CI; no current PR can safely precede the closeout. | Open the PR only after the final candidate and evidence are ready; merge after independent review and required checks, then verify clean `main`. |

**Owner choice:** “Authorize bounded closeout.” D-206 records reuse of the sole Phase 24 plan, the exact named candidate set, component-level rights review, one final required CI matrix, and the 40-plan ceiling. Existing Phase 24 evidence remains historical; no requirement is complete until its original criterion passes.

**Research already underway:** canonical Potion Panic and µCity source refs and exact µCity v1.3 commit were confirmed from upstream metadata. Acid2 v1.0/v1.1 and pinned gbmicrotest root LICENSE files are MIT, but these labels do not alone resolve font, image, ROM-header, or build-input scope. Those components remain under review.

## D-211 protected CI boundary and fresh recovery (2026-11-17)

| Lens | Evidence / risk | Adopted direction |
|---|---|---|
| Product | Avoid widening the original v0.4 requirements or adding game compatibility claims. | Permit only already-admitted fixture ROM cases in the existing required PR matrix. |
| Emulator QA | The Acid2 cross-model comparison is a recorded failure and must not replay. | Keep `phase22_admission_assessment` static; Acid2 remains excluded from all execution. |
| Security / test integrity | WR-01 double-counts positives as negatives and repeats one positive. | Count only rejected overlay cases and remove the redundant positive control. |
| Operations | Required CI cannot be bypassed; a new run after failure would exceed the bounded scope. | Allow one fresh exact-candidate review and one protected matrix; merge only the identical reviewed/tested head; any blocker stops without retry. |
| Architecture | The existing checker and sole plan already provide the right seams. | Reuse them without a dependency, new CTest identity, fixture, or local ROM run. |

**User's choice:** The owner said “follow your recommendations,” authorizing the revised bounded recovery. D-211 supersedes D-210 only for the existing protected matrix's already-admitted game/fixture ROM execution and the new one-review/one-matrix allowance. Task 7, Phase 24 verification, milestone audit/archive, requirement changes, broad local suite, Acid2 replay, and release changes remain unauthorized.

**Next route:** `$gsd-plan-phase 24` to replan the same `24-01-PLAN.md`; then execute only the D-211 correction task. The current recovery checkout remains active until the protected merge is reconciled to clean `main`.

## D-212 post-matrix integrated gap scope (2026-11-17)

The owner selected the integrated recovery scope after the one D-211 protected matrix attempt exposed blockers outside Task 9. This selection authorizes scoping/planning only; no implementation, push, review, second matrix, or merge is authorized here. PR #154 remains open and frozen at `96d502d`; run `44189691301` has hard required-job failures, including the CMake-floor job, while Windows is still running its required test-inventory step. Related package-preview run `44189691412` is waiting for successful matching CI. The candidate will remain unchanged until the original attempt concludes.

### Fan-out synthesis

| Lens | Finding | Adopted constraint |
|---|---|---|
| QA / test harness | The dense-input mutant source copy has no `.git`; the separate object store contains only the fixed baseline, while fixture admission must resolve pin commits and ancestry. | Repair only the harness Git context; keep admission pin and ancestry checks strict; prove the temporary context before CMake configure. |
| Planning / product | Evidence readers still require root requirements and roadmap data although D-209 keeps v0.4 closed and stores its detailed records in the v0.4 archive. | Keep D-209 authoritative; resolve exact archived records without restoring an active root tracker or promoting requirements. |
| Emulator validation | State-fork inventory demands all manifests, but adding Acid2 and gbmicrotest as ordinary cases would execute prohibited/unapproved diagnostic ROMs. | Track the two diagnostic manifests as explicit non-executed exclusions with exact identities/reasons; do not replay Acid2, `div_inc_timing_a`, or any of the 512 excluded gbmicrotest cases. |
| Security / provenance | The workflow-policy self-test detects that the current fixture checker differs from the v0.4.0 tagged trusted snapshot. | Preserve the tagged trust root; do not waive or refresh its pin. If the overlay cannot be separated while preserving this boundary, stop and return the issue. |
| CI / operations | A single planning-hygiene self-test timed out under a parallel macOS job; dependent state-fork tests were skipped after the manifest mismatch. | Diagnose time and failure ordering; do not blindly raise the timeout. Treat dependent skips as consequences, not additional root causes. |
| Architecture / dependency policy | Existing Python/CMake/CTest seams cover the recovery; no new runtime dependency is warranted. | Reuse the sole plan and existing test identities where possible; no new dependency, fixture, or broad local suite. |

**Chosen boundary:** Plan one integrated gap round in Phase 24's existing plan. If execution is later authorized, use cheap consistency checks before focused existing CTests, then at most one fresh exact-head review and one new protected PR matrix after the original run ends. Any focused failure, unresolved review finding, undiagnosed timeout, or failed/missing/skipped/stale required context stops without another fix/review/matrix. Keep the current recovery worktree until successful protected reconciliation to clean `main`; v0.5 remains unstarted. The next command is `$gsd-plan-phase 24`.

## 2026-11-17 — D-209 owner closeout decision

The owner chose to close v0.4 with remaining gaps recorded, rather than keep the milestone open for FIXT-01. The original tracker now completes RIGHTS-01, DIAG-01, and DIAG-02 for the exact admitted diagnostic scope; FIXT-01 remains Pending. The Acid2 cross-model comparison stays failed (19,840/19,840 differing pixels) and was not replayed. Phase 24 Task 7 and D-103's exact-final-head suite remain incomplete; stale verification is disclosed. Recommend `$gsd-new-milestone` for v0.5 DMG PPU Timing.

## D-213 — Post-T10 recovery gameplan (2026-11-18)

The owner asked for a full review of three areas and directed the agent to follow the synthesized recommendations. Independent advisor reviews covered the linter contract, immutable candidate boundary, and recovery scope. The current checkout and failed T10 edits remain untouched by implementation; this record updates planning context only.

| Area | Options considered | Recommendation | Adversarial check |
|---|---|---|---|
| Path linter | Raise the per-file count to 30; suppress the target file; structurally classify the finite safe occurrences | Keep the general lexical scanner. Replace only the target file's count-only pin with a standard-library structural/context contract for immutable Git reads and disposable self-test fixtures. Keep unknown and live filesystem reads rejected. | A same-count substitution from an approved fixture to a live `open`/`Path.read_*` use must fail. Also reject a new unclassified occurrence, a changed historical path, and a changed immutable revision. |
| Candidate boundary | Read the current dirty worktree; fold the roadmap into the T10 code commit; create a planning-boundary commit first | Allow a local, unpushed documentation-only commit with the active Phase 24 root route and coherent plan/state/handoff, then require the implementation commit to descend from it. Stage only approved `.planning/` files and prove no T10 source edits were swept in. | `git show <rev>:<path>` reads the committed object. Verify the root route, sole-plan pointer, archived v0.4 inputs, and ancestry at exact commits before configure or long tests. |
| Recovery after T10 | Resume T11/T12; abandon; or replan the integrated recovery | Keep the failed T10–T12 attempt spent. Replan the sole plan for the six D-212 blockers plus the stale count and route prerequisite. In a later authorized round, allow local diagnose/fix/retest cycles until scoped checks pass; retain one final exact-head review and one protected matrix. | A new trust/correctness issue outside scope, unresolved final review finding, or missing/failed required CI context stops. Do not promote requirements, run Task 7, replay excluded ROMs, or start milestone closure. |
| CI/CD efficiency | Reduce required tests; add unmeasured caches/concurrency; shift cheap gates before long work and record observed waits | Preserve the full matrix. Preflight changed contracts locally before pushing. Record measured job/step timing and keep a separate follow-up for safe early failure of dependent preview waiters. | Keep SHA/run/attempt identity, debounce/rerun handling, artifact binding, all required contexts, and the repository's ban on `workflow_run`. |

The source records establish that T10 saw 30 path spellings against a pin of 1: 28 were in the existing candidate and two were added by T10; the two additions were removed without a rerun. The exact candidate lacks the dirty root Phase 24 route. The former D-211 protected runs are now conclusively complete: CI lasted about 70 minutes; Linux's 1,943-test stream lasted about 37 minutes and reported 44 failures; three preview consumers each waited about 70 minutes, then skipped package work after the upstream run failed. The wait behavior is measured evidence, not authority to weaken branch protection or required checks.

**Policy references:** The standing [CI/CD efficiency policy](../../context/WORKFLOW.md#cicd-efficiency) requires measured timings and cheap checks before long suites. Git's [`<rev>:<path>` syntax](https://git-scm.com/docs/gitrevisions) reads a path from a committed object. The proposed structural check can use Python's standard-library [AST module](https://docs.python.org/3/library/ast.html), but it must test actual use sites and cannot treat parsing alone as proof of safe behavior.

**Scope and next route:** Discussion and replanning only; no tests, code edits, commits, review, push, new CI, merge, phase verification, or milestone close. Reuse the existing plan with `$gsd-plan-phase 24 --skip-research`. After plan verification, the owner decides separately whether to authorize execution with `$gsd-execute-phase 24`.

## D-214 — Execution authorization (2026-11-18)

After reviewing the D-213 plan and its independent plan-check result, the owner explicitly authorized the new T10–T12 execution. This authorizes one local, unpushed planning-boundary commit from the exact plan whitelist, in-scope local diagnosis/fix/retest convergence without an arbitrary numeric cap, then at most one exact-head review and one protected PR matrix after all local checks pass. The prior D-212 T10 attempt remains stopped. D-209 statuses and gaps, Task 7 deferral, Acid2 and excluded-ROM limits, D-103, the broad-suite stop, and worktree boundary remain unchanged. Merge, Phase 24 verification, milestone audit/archive, v0.5, and cleanup are not part of this execution authorization.

**Route:** The agent runs `$gsd-execute-phase 24`, starting with the explicit-whitelist local planning-boundary commit and full-tree preflight. No D-214 source check or CI run had started when this authorization record was written.

## D-215 recovery scope and review authority (2026-11-18)

| Option | Description | Selected |
|--------|-------------|----------|
| All six findings | Correct CR-01–CR-04 and WR-01–WR-02 together in the existing Phase 24 plan. | ✓ |
| Four blockers only | Leave the two Git-context warnings unaddressed. | |
| Different scope | Owner-defined alternative. | |

**User's choice:** All six findings.
**Notes:** The candidate reviewed was `feb195f5e50eb4669b5bdb8b62e50459ec84121d`, tree `a28ca6b6644e90bde15b7ecc5c6e10bc94e7e0a6`. The review found three path-contract bypasses, a paired-archive fallback that skips current-route validation, raw pin parsing weakness, and inherited Git environment redirection.

| Option | Description | Selected |
|--------|-------------|----------|
| Request a narrow phase-local exception | Reuse the sole plan for these six findings; change no global caps and add no plan. | ✓ |
| Preserve the stop | Make no further recovery proposal. | |
| Different boundary | Owner-defined alternative. | |

**User's choice:** Request the narrow exception; this discussion authorizes planning only, not execution.

| Option | Description | Selected |
|--------|-------------|----------|
| Up to two scoped review-fix passes | Local diagnosis/retest is uncapped; if review finds scoped issues, use the second pass; stop on out-of-scope issues or unresolved findings after two. | ✓ |
| One pass, then stop | One fix/review pass for the six findings. | |
| Different bound | Owner-defined alternative. | |

**User's choice:** Up to two passes.

## D-215 protected qualification and merge boundary

| Option | Description | Selected |
|--------|-------------|----------|
| One full protected PR matrix after a clean review | Preserve every required context; stop on failed, skipped, stale, or missing contexts. | ✓ |
| Stop before CI | Do not run the new matrix. | |
| Different boundary | Owner-defined alternative. | |

**User's choice:** One full protected matrix after a clean final review.

| Option | Description | Selected |
|--------|-------------|----------|
| Conditional merge | Merge/reconcile the exact reviewed and matrix-tested head through branch protection if all required checks pass. | ✓ |
| Stop after matrix | Keep merge as a separate owner decision. | |
| Different boundary | Owner-defined alternative. | |

**User's choice:** Conditional merge to `main`; phase verification, Task 7, milestone audit/archive, D-103, and v0.5 remain separate.

## CI efficiency and required coverage

**Owner direction carried forward:** Measure actual CI job/step times, queue/dependency waits, and timeout headroom. Run cheap checks before long gates. Preserve the complete required matrix and branch protection. Record run-specific findings in Phase 24 evidence and keep package-waiter workflow redesign separate from this checker recovery. The standing policy is `.planning/context/WORKFLOW.md#cicd-efficiency`.

## D-216 — Extend and execute the four-finding recovery (2026-11-18)

The fresh independent D-215 review is bound to candidate `e1d3200b1568fb619759c0f31cf4a8605e57ea06` / tree `1dd6999e95076662c21eb79c63c4baf3188cdb1e`. It found the following exact gaps; the receipt is [D-215 review](../../../build/phase24/d215-review-e1d3200b.md):

| Finding | Risk | Recommendation | Control |
|---|---|---|---|
| Protected path built by `chr()` plus literal concatenation is invisible to the path checker's protected-value seed | A live phase path reader can evade the semantic check while adding no protected string literal | Fold only a one-argument integer-literal `chr()` call in the bounded constant evaluator; keep all other calls unresolved and fail closed at readers | Production-source mutant `Path(chr(46) + "planning/phases/private.md").read_text()` must be refused specifically as a live-phase reader; the approved source/read positives stay accepted |
| A helper named `git_run` is exempt without body inspection | An adapter can introduce a live filesystem traversal while retaining its trusted name | Validate the helper body against the narrow approved immutable-Git adapter behavior; do not treat names alone as trust | Mutate the real `git_run(*args)` body to read/traverse `(repo / args[-1])`; require a causal refusal even with lexical count held constant |
| Diagnostic boundary control inherits `GIT_DIR` and `GIT_WORK_TREE` into synthetic repo writes | Git may select or mutate a decoy/external repository during an isolation control | Isolate Git subprocesses through a small environment allowlist; leave non-Git `run()` behavior unchanged | Inject hostile vars with candidate and decoy repos; assert subject absolute Git-dir/HEAD before writes and unchanged decoy refs/index/status; restore env in `finally` |
| State-fork inventory uses newline-delimited text path output | Git quoting/splitting may omit a tracked manifest whose filename contains a newline | Enumerate with `git ls-tree -rz --name-only`, parse NUL-delimited bytes, and strictly decode manifest paths | Add a synthetic newline-bearing non-manifest positive and newline-bearing manifest negative in the existing non-executing inventory-control seam; preserve exact 153 real cases and exclusions |

**Owner choice:** “Extend and execute.” The D-215 review marked the census finding out of scope under the earlier plan; this explicit extension covers that exact finding and no broader fixture or admission work. Update the existing context and sole plan, add one same-plan correction task, execute the four corrections and focused local retests, then obtain a fresh review with the remaining two review-fix passes available for in-scope follow-up. One full protected matrix remains available only after a clean final review, and conditional merge is allowed only for the identical head with every required context passing. Existing branch protection and all prior stop conditions remain.

**Unchanged boundaries:** Do not modify the fixture specification or fixture bytes, execute any Acid2 or excluded gbmicrotest case, alter production admission policy/rights, change requirements, widen the PR matrix or change workflow triggers/coverage/timeouts/caches/concurrency. Task 7, phase verification, D-103, milestone audit/archive, v0.5 and worktree cleanup remain separate. Local checks and CTests must stay ordered cheap-to-expensive; after the protected run, use measured timings to record either a safe concrete CI efficiency change or “no justified safe change.”

**Next route:** The owner has authorized the extended correction and execution. Update/check the existing sole plan, commit the coherent planning boundary, then execute the new D-216 correction task followed by final T12 qualification. The exact handoff is `$gsd-execute-phase 24` in this same worktree.

**Independent plan check:** PASS after correcting the first review's route/status mismatch and adding T12's immutable-head dense-input control. The checker confirmed only T13 then T12 are active; T10/T11 are historical; the dense-input Git/raw-pin and exact inventory controls run against `PHASE24_D216_REV`; and all seven existing CTests, floors, timeouts, exclusions, and protected qualification limits remain consistent. This was a read-only document review; no tests, configure, build, or CI ran during planning.

## Cross-role synthesis

- **Security and static analysis:** Decode AST literal values, track protected paths through local helper arguments, and reject dynamic or parent/absolute path forms that cannot be proven beneath the temporary root.
- **Evidence integrity:** Require the archive pair and active route for current candidates; permit historical checks only at an explicit full-revision boundary.
- **Git reliability:** Validate pin blobs as raw bytes containing exactly 40 lowercase hex ASCII bytes, optionally followed by LF or CRLF (or with no terminator); reject bare CR and any extra/invalid bytes. Sanitize repository-redirection environment variables and assert the temporary subject repository identity.
- **QA and CI operations:** Add causal positive and negative controls in existing CTest/self-test seams, run cheap checks first, preserve full matrix membership, and inspect measured run timing rather than changing coverage by guesswork.
- **Dependency policy:** Reuse Python standard-library AST/path tools and Git; add no package or CTest identity.

## D-218 — Three-blocker recovery discussion and owner authorization (2026-11-18)

D-217's final independent review of `4239a8bdb0ddd33d0904c8e05eb30bc5787302fb` found three blockers in the path checker's proof of runtime trust and revision identity. The owner directed the agent to fan out, synthesize the best bounded recovery, and proceed under that recommendation.

### Fan-out findings

| Lens | Recommendation | Trade-off considered |
|---|---|---|
| Security / namespace trust | Fail closed on reflective namespace writes that can replace the approved Git adapter, including direct namespace-dict methods and builtin-dict forms; reject reflective mutation of the imported regex module regardless of attribute key. | This may refuse future reflection in the proof-bearing checker, which is preferable to silently trusting mutable runtime bindings; general alias analysis would be larger and harder to audit. |
| Python / AST semantics | Explicitly model the finite binding fields in `MatchAs`, `MatchStar`, and `MatchMapping.rest`; verify the exact validated revision passes through the known helper chain and guard again at the archive Git-reader boundary. | A closed helper-specific contract requires deliberate maintenance if the route changes, but avoids building a broad Python data-flow engine or adding a dependency. |
| QA / recovery governance | Add causal controls for all three issues, preserve the seven existing focused tests and their time limits, use one clean independent go/no-go review, then one protected matrix; stop after any blocker. | One new explicit exception acknowledges the spent D-217 limit without converting it into a general cap increase or retry loop. |
| CI / release operations | Measure queue, job/step and dependency waits, timeout headroom, and package-step behavior during the protected matrix; retain full coverage and existing release gates. | Make efficiency changes only when the run data proves a safe improvement; keep the package-waiter redesign separate. |

The Python primary sources confirm that `globals()` exposes the current module namespace dictionary, `setattr` mutates the selected attribute, and match patterns bind names. Links and implementation implications are recorded in the D-218 section of `24-CONTEXT.md` and the D-218 addendum in `24-RESEARCH.md`.

### Adopted D-218 scope

The owner authorizes one correction in the two existing checkers `verify-no-phase-paths.py` and `verify-planning-hygiene.py`, causal positive/negative controls, the same seven focused CTests, one new independent exact-head review, one protected PR matrix only after a clean review, and conditional protected merge of that identical head if all required checks pass. Any review blocker or failed/skipped/stale/missing required context stops without another correction, review, or matrix. This is a one-time Phase 24 exception, not a global allowance reset.

No new plan, dependency, analyzer framework, CTest identity, source payload, fixture, admission change, release change, broad suite, Acid2/ROM replay, Task 7, Phase 24 verification, milestone audit/archive, v0.5 start, or worktree cleanup is authorized. Keep FIXT-01 Pending, all D-209 dispositions, the D-217 blocked review, D-211 failures, and D-103 unchanged.

The CI/CD efficiency policy is already discoverable from `AGENTS.md` through `.planning/context/WORKFLOW.md#cicd-efficiency`; D-218 requires measured run evidence, preserves all required contexts, and does not authorize speculative workflow changes.

**Next route:** The sole plan was revised as T14 correction followed by T12 qualification. Independent plan checking passed with no findings. Commit the reviewed D-218 planning boundary, run its immutable-route preflight, then execute `$gsd-execute-phase 24` in this worktree. Phase 24 and v0.4 remain open.

## D-219 — Integrated recovery after the D-218 NO-GO

**Date:** 2026-11-18
**Areas discussed:** Python proof boundary and revision integrity; Git environment isolation and inventory-mode CLI; bounded recovery and CI efficiency

### Python proof boundary and revision integrity

| Option | Description | Selected |
|---|---|---|
| Alias/provenance tracking | Resolve arbitrary Python import aliases, function-global references, scopes, and value flow | |
| Closed AST contract | Reject unmodeled aliases/reflection in the fixed proof surfaces, refactor global-mutating self-tests, and preserve exact positive/negative controls | ✓ |
| General analysis dependency | Add a broad static-analysis library to model Python semantics | |

**Owner's direction:** Follow the synthesized recommendation. Keep the proof surface finite and standard-library-only. Close aliased `import_module`, function `__globals__`, reflective archive-pin writes, and revision rebinding at every protected Git reader. Refactor test fixtures away from module-global mutation where practical.

### Git environment isolation and inventory-mode CLI

| Option | Description | Selected |
|---|---|---|
| Working-directory isolation | Rely on `-C` and expected repository layout | |
| Minimal Git environment | Keep explicit `--no-replace-objects`, remove Git-controlled repository/index/object redirection, assert the subject object identity, and reject inventory-mode conflicts before side effects | ✓ |
| General Git wrapper | Add a broad wrapper abstraction around every Git invocation | |

**Owner's direction:** Apply the recommendation across affected checker adapters. Retain replacement-ref protections, add decoy/index/object redirection controls, and ensure state-fork inventory mode rejects all conflicting operations and mode-specific inputs before Git or output effects.

### Bounded recovery and CI efficiency

| Option | Description | Selected |
|---|---|---|
| One correction/review pass | Lowest review cost; a new finding ends the attempt | |
| Up to two correction/review passes | One in-scope re-review if the first D-219 candidate review finds a fixable in-scope issue; keep hosted matrix to one clean-review-gated run | ✓ |
| Multiple protected matrices | Retry hosted qualification after a failure | |

**Owner's direction:** Follow the two-pass recommendation, consistent with the owner's prior up-to-two-pass choice. The D-218 NO-GO is historical and does not consume this new exception. Use one protected matrix after a clean final review, and merge only the same reviewed/passing head through branch protection. The user's earlier “extend and execute” authorization applies after the sole plan is updated, independently checked, and committed. Preserve all other stop conditions.

**CI efficiency:** D-218 did not reach CI, so no current timing or optimization claim is available. If the authorized matrix runs, record actual queue, job/step, dependency-wait, package-step, and timeout-headroom data. Keep the existing `.planning/context/WORKFLOW.md#cicd-efficiency` policy and required coverage; make no speculative workflow changes. The D-211 package-waiter redesign remains separate.

**Deferred:** No broader analyzer, dependency, CTest identity, CI topology change, Task 7, Phase 24 closure, milestone audit/archive, v0.5 start, or worktree cleanup.

**Next route:** Update and independently check the sole Phase 24 plan with D-219's integrated findings, commit the planning boundary without `.planning/state.json`, then execute only the scoped recovery and existing focused qualification. The current handoff is `$gsd-plan-phase 24` in this worktree.


## D-220 — Scope-bounded convergence after D-219 pass-two NO-GO

| Option | Description | Selected |
|--------|-------------|----------|
| Scope-bounded convergence | Reuse the same six-checker trust boundary; let local corrections and exact-head review converge on evidence without a numeric pass cap; retain one matrix only after a clean review. | ✓ |
| One more fixed correction/review cycle | Permit one final attempt, then stop even if the same invariant remains open. | |
| Keep the NO-GO stop | Make no further recovery proposal. | |

**User's choice:** Scope-bounded convergence.
**Notes:** The D-219 two-pass allowance is exhausted. This selection authorizes updating context and replanning only, not code changes or CI. Keep each cycle tied to a concrete review finding or failing causal control and a changed candidate; stop for owner discussion if scope expands, a correction makes no concrete progress, or a new dependency/test identity/broader claim is required. A fresh independent exact-head review remains mandatory before the one protected matrix; a failed, skipped, stale, or missing required context ends that matrix route without retry. Conditional merge applies only to the identical reviewed and fully passing head under branch protection.

### Cross-role synthesis

| Lens | Recommendation |
|---|---|
| Security / Python runtime | Reject unmodeled dynamic namespace access in the proof-bearing source; do not grow an exact-spelling blacklist. Python documents arbitrary string names for `getattr` and write-through optimized-scope `frame.f_locals` since 3.13 ([`getattr`](https://docs.python.org/3.14/library/functions.html#getattr), [PEP 667](https://peps.python.org/pep-0667/)). |
| Test design | Add source-only causal mutants for aliased `getattr` plus split names targeting `git_run` and the D-209 pin, and post-guard local mutation in `read_rev`, `commit_snapshot`, and `immutable_blob`; assert the intended refusal before Git access and keep approved positives. |
| Maintainability | Keep the existing Python standard-library AST contract; avoid a general alias-analysis dependency and preserve all six checker boundaries. |
| CI / operations | Run cheap source/scope checks before the same seven focused CTests, then review the frozen exact head. Do not spend hosted CI before clean review; measure real job and wait timings if the matrix runs. |

**Retained limits:** one existing Phase 24 plan; same six checker files plus additive closeout evidence; no new dependency, CTest identity, timeout, weakened control floor, broad suite, ROM/fixture/Acid2 replay, Task 7, phase/milestone closure, v0.5, or worktree cleanup. D-209 dispositions remain unchanged; FIXT-01 stays Pending and Acid2 remains failed/unreplayed.

**Next route:** `$gsd-plan-phase 24` updates the existing plan. Execution requires a separately authorized handoff after plan review.


## D-221 failure-informed recovery scope

**Date:** 2026-11-19
**Areas discussed:** portable hosted-test failures; exact-head package-waiter efficiency; bounded qualification authority

| Option | Description | Selected |
|--------|-------------|----------|
| Raise the path timeout or trim controls | Quickest way to suppress one failure, but hides variance or reduces coverage | |
| Preserve 201 controls and current timeout; remove measured duplicate work | Diagnose first and reuse the existing parsed AST only where it addresses the measured hot path | ✓ |
| Rebuild the Git fixture with an owned object database | Avoid alternates and verify the exact pinned commit is available | ✓ |
| Keep a filesystem newline filename | Works on POSIX but cannot be created on Windows for control characters | |
| Represent the newline path directly in Git index/tree data | Retain the manifest refusal contract without an OS-invalid file | ✓ |
| Wait only for the final aggregate | Preserves semantics but repeats 69–73 minutes of known package-runner waste | |
| Fail fast on a debounced exact-head required-component failure | Saves wait time but keeps aggregate/player success as the only path to package work | ✓ |
| One new protected matrix candidate | Cheapest, but an unrelated in-scope platform failure would stop recovery again | |
| Up to two changed, reviewed matrix candidates | Permit one concrete in-scope correction after the first new matrix; never replay an unchanged head | ✓ |
| Uncounted matrix convergence | Allows ongoing recovery but leaves hosted compute spend open-ended | |

**Owner's choice:** Follow the recommendation and use up to two matrix candidates under D-221. The second is permitted only after a concrete in-scope failure, a causal fix, focused qualification, and fresh independent code/security review of the changed candidate. No execution or matrix has yet been authorized by this discussion response; the plan must be updated and independently checked first.

### Cross-role synthesis

| Lens | Recommendation | Trade-off |
|---|---|---|
| Test engineering | Preserve all 201 path controls and the 60-second timeout; remove demonstrated duplicate parsing before considering broader optimization. | Reusing AST state needs source/tree identity discipline; profiling must confirm it addresses runtime variance. |
| Windows/Git portability | Own the required pinned object in the temporary fixture; exercise newline paths through Git index/tree plumbing. | More fixture setup, but deterministic across OS filesystems and no missing alternate object store. |
| CI operations | Debounce current-attempt component failures and stop preview waiters early; require aggregate and player receipts for success. | Polling can save runner time; incomplete API data must still wait and fail closed at the existing deadline. |
| Security/release | Preserve all three protected contexts, exact-head binding, artifact receipts, and branch protection. | No gate reduction; only earlier failure reporting changes. |
| Product/scope | Keep this in Phase 24's sole plan and preserve D-209/v0.4 closeout dispositions. | Fixes the blocked closeout path without reopening FIXT-01 or v0.5. |

**Deferred:** No matrix topology, required-context, timeout, trigger, cache or concurrency change; no dependency, new CTest identity, broad suite, ROM replay, Task 7, phase closure, milestone closure, v0.5 start or worktree cleanup.

## D-222 — Enforceable promotion gate after the D-221 review stop

**Date:** 2026-11-20
**Areas discussed:** trusted promotion boundary; exact-head review and CI evidence; bounded repair of the fresh review findings

| Option | Description | Selected |
|---|---|---|
| Keep D-221 stopped | Preserve the rejected 9bab candidate and do not attempt to qualify it | |
| Replan integrated gate | Add an executable, least-privilege promotion guard to the sole Phase 24 plan; fix the two direct review defects and preserve existing contexts and candidate cap | ✓ |

**Owner's choice:** Replan integrated gate.
**Notes:** The owner authorized updating and independently checking the sole Phase 24 plan. The previously authorized GSD Autonomous route continues only within the expanded boundary. No push or matrix until clean fresh code/security reviews on the same SHA/tree; no live GitHub protection/ruleset changes, GitHub App creation, or new credentials under this authorization.

### Cross-role synthesis

| Lens | Recommendation | Trade-off |
|---|---|---|
| Security / trust boundary | Load a local promotion guard from the immutable D-222 planning commit, not the candidate's editable copy. Bind review receipts, exact SHA/tree, current protected contexts, and candidate history. Stop if reviewers require server-side enforcement. | Controls the authorized GSD actor's path and prevents accidental promotion; it cannot stop a separate manual bypass or malicious PR that rewrites its workflow. |
| GitHub Actions / DevOps | Preserve the three required contexts and all existing jobs. Avoid `workflow_run` and `pull_request_target` with PR code; GitHub warns these privileged triggers can expose secrets and write tokens. | A PR workflow can run a gate early but cannot be its independent trust root if the PR can edit that workflow. |
| Test engineering | Correct duplicate-job fixtures with valid records, distinct IDs, and incremented `total_count`; prove the named duplicate guard is reached. Convert `TimeoutExpired` to transient uncertainty and stop by the existing waiter deadline. | Reuses existing self-test and CTest identities, no dependency, no timeout extension. |
| Operations / CI efficiency | Run cheap identity, syntax, and causal checks before focused suites; read current protection and matrix results before any costly hosted run. Measure actual job/wait/headroom if a matrix is reached. | Adds a local preflight step but avoids spending runner time on an unpromotable candidate. |
| Maintainability | Prefer the standard library and existing policy/control seams; keep the old candidate/review/matrix records immutable. | The guard requires explicit updates when the Phase 24 promotion contract changes, but avoids a general workflow framework or dependency. |

Primary references: [GitHub secure-use guidance](https://docs.github.com/en/actions/reference/security/secure-use), [branch-protection API](https://docs.github.com/en/rest/branches/branch-protection), and [ruleset available rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets). These show the risk of privileged workflows with untrusted PR content and the external nature of app-bound checks/ruleset gates.

**Retained limits:** One existing Phase 24 plan; no external protection/app/credential changes; preserve three required contexts and at most two changed protected matrix candidates. Candidate two requires a concrete in-scope first-matrix failure and causal fix. Keep FIXT-01 Pending, the Acid2 mismatch failed and unreplayed, D-103, Task 7, all ROM/fixture exclusions, no broad suite, and separate phase/milestone closure.

**Next route:** `$gsd-plan-phase 24` updates and independently checks the sole plan. Then continue `$gsd-autonomous --from 24` only if the repo-only guard can be independently reviewed without an unresolved security finding. If the stronger external gate is required, stop and ask before changing GitHub settings or creating an app.

## D-223 — Repair the immutable gate launcher and finish the owner-authorized milestone route

**Date:** 2026-11-20
**Areas discussed:** Python module execution context; immutable source and test provenance; phase/milestone closeout boundaries

| Option | Description | Selected |
|---|---|---|
| Keep D-222 stopped | Preserve its direct test pass and immutable-loader failure without another gate attempt | |
| Same-plan loader correction and one replacement gate | Fix module registration and pinned-byte self-test behavior, independently check/commit the existing sole plan, then freeze one replacement gate and retain all promotion limits | ✓ |
| Repeatedly repin until it passes | Permit multiple committed replacement gates if fresh-process tests keep failing | |

**Owner's choice:** The owner authorized the recommended D-223 replan and directed GSD Autonomous through the v0.4 milestone finish. The existing sole plan is the only plan to update.

### Evidence and root cause

The direct command `python3 -I .github/scripts/phase24-promotion-gate.py --self-test` passed all 26 controls. The same original gate bytes run through the immutable loader failed 17 subcases. The loader passed a fresh globals dictionary named `__main__`, but `unittest.mock.patch` resolves the registered module from `sys.modules`; the test fixture also expects `__file__`. The remedy must make the executing namespace a real, registered module without reading candidate files. `build/phase24/d222-t24-red.json` captures an earlier red-stage failure where `fixed_push_argv` was incomplete; it remains historical and is not the latest direct-test result.

### Cross-role synthesis

| Lens | Finding | Selected recommendation |
|---|---|---|
| Python runtime | `exec` can populate an explicit namespace, but that dictionary is not automatically the registered import target. Reusing `__main__` would put gate internals in the wrapper namespace. | Create a unique `types.ModuleType`; inject the already verified gate bytes and a sentinel `__file__`, set `__package__`, register it before execution, execute into its `__dict__`, then call `module.main()` with the intended argv. |
| Security | A correct module context must not permit a second source read from the candidate checkout or execute bytes different from the pinned digest. | Immutable self-tests use `__phase24_gate_bytes__`; only direct `__main__` mode may read the local script. A missing injected byte value in immutable mode denies. Controls cover exact byte identity, module registration, mock target resolution, candidate-copy refusal, and zero mutation. |
| Test engineering | The runtime loader path itself is the failed seam, so a direct self-test cannot prove it. | Run cheap syntax/source-identity checks, the direct suite, then the exact fresh-process immutable loader suite before freezing. After one replacement gate commit, verify its receipt and repeat immutable self-test against the original object. No protected matrix slot is consumed by this local fix. |
| Operations / CI | A deterministic local loader error does not justify hosted CI or a workflow redesign. | Keep current contexts and all ten T26 CTests. Measure queue/job/step/dependency waits and timeout headroom if the authorized protected matrix runs; do not trade away coverage. `act` may be useful only where its semantics match the relevant workflow and can never replace hosted required checks. |
| Product / milestone | The owner's broad authorization supersedes the earlier prohibition on milestone audit/completion/cleanup, but accepted D-209 evidence gaps remain accepted. | After exact merge reconciliation, run objective automated Phase 24 verification and the milestone audit/completion/cleanup. Keep FIXT-01 Pending, Task 7 deferred, D-103 unfulfilled, the Acid2 result failed/unreplayed, and v0.4 claims/assets unchanged. Do not run the historical source/rights/ROM work or start v0.5. |

### Authorization boundary

First independently check and commit the D-223 update to the sole plan. Before the replacement gate is frozen, local diagnosis and retesting may correct the known module-context issue within the exact gate/loader boundary. Commit one gate-only child, write `build/phase24/d223-bootstrap.json` without replacing the D-222 receipt, and require both direct and immutable tests to pass. A frozen replacement failure stops without a second repin. Then resume existing T25/T26: valid duplicate-name fixtures, absolute-deadline subprocess behavior, cheap checks before the same ten serial CTests, distinct clean same-SHA/tree code and security reviews, current protection readback, existing candidate/matrix limits, and conditional exact-head merge. No live protection/app/credential change, new dependency, CTest identity, replay, broad suite, or weaker gate.

**Next route:** Independent plan check and planning-boundary commit; then `$gsd-autonomous --from 24`. After successful T24–T26 and exact merge, run automated phase verification and D-209-compatible milestone audit/completion/cleanup, reconcile onto main, and finish with clean status. No user action is needed while these gates pass; a fresh blocker or failed protected check stops at its gate.

## D-224 — Inherited gate commit-boundary proof

**Date:** 2026-11-20
**Areas discussed:** Discussion-boundary tree inheritance; exact replacement-gate diff and causal fixture fidelity

| Option | Description | Selected |
|---|---|---|
| Reject any discussion commit tree containing the gate; require the next gate diff to be an addition | Simple checks, but incompatible with this history because the planning commit inherits the prior gate and the replacement modifies it | |
| Trust pinned commit/tree/blob values without checking the parent delta | Minimal logic, but does not directly prove the gate stayed unchanged between the pinned parent and discussion commit | |
| Pin a single parent; compare complete original-object diffs; allow unchanged inheritance and require one exact old-to-new regular-file modification | Matches actual Git history, proves the discussion commit left the gate unchanged, and binds the replacement transition to its expected old blob | ✓ |
| Generalize to arbitrary roots, merges, renames, and file types | More flexible but broadens the trusted boundary without serving this recovery | |

**Owner's choice:** The owner authorized one D-224 recovery scope. The synthesized recommendation is to correct both adjacent predicates and test the true inherited-file transition together in the sole plan.

### Evidence and exact boundary

The D-223 planning commit `06d2e06…` inherited `.github/scripts/phase24-promotion-gate.py` from its parent; its gate entry was unchanged. The frozen D-223 replacement at `d6c33ec…` remains at the current Phase 24 head as regular file mode `100644`, blob `575b450769b395f7df6b28caabed294f32b3efee`, SHA-256 `8820ce491597d98d9985b474602c28890e20349d28746b119cc65efb57f1f64a`. Thus checking for path absence rejects the real discussion boundary, and expecting `A` rejects the real gate-only replacement. The existing test fixture hid both contradictions by modeling no inherited gate and a fabricated add.

### Cross-role synthesis

| Lens | Finding | Recommendation |
|---|---|---|
| Git/object model | A commit tree is a snapshot, so inherited path presence does not imply the commit changed the path. Comparing two trees/commits exposes mode/content transitions; merge comparisons have different semantics. | Pin the discussion commit's exact single parent and compare the full parent-to-commit delta. Reject any change to the gate entry while allowing the identical pinned file to be inherited. |
| Security/trust boundary | Tree pinning alone leaves the no-change claim implicit; ambiguous rename/type/mode transitions or a wrong base blob could otherwise satisfy an incomplete predicate. | Use original-object reads and the existing full raw NUL diff with `--no-renames`; require the exact D-223 old blob/mode and reject merge/root topology, gate deletion/rename/type/mode changes, malformed diff, and replacement refs. |
| Test engineering | The current `FixtureGit` claims the gate is absent and synthesizes an added file, so the self-test does not match the production history. | Add production-predicate positives for inherited unchanged gate and one exact `M 100644→100644`; add causal negatives for changed/deleted/renamed/type/mode-changed discussion file, wrong prior blob, `A`/`D`/`T`, extra path, invalid parent count, and malformed diff; prove rejected cases call no action. |
| Operations/OpenGSD | A post-freeze failure cannot be repaired by silently changing the pinned source; CI is not useful to detect an offline deterministic predicate failure. | Diagnose and test both seams locally before the single freeze; after freeze, verify the receipt and stop without repinning if any gate check fails. Keep T25/T26 and all promotion gates behind success. |
| Product/scope | This is a recovery-path defect, not a reason to reopen v0.4 requirements or change release claims. | Preserve D-209 status, FIXT-01 Pending, Acid2 failed/unreplayed, Task 7, D-103, current branch protection, and later exact-merge/phase/milestone boundaries. |
| Maintainability/CI | The existing Git adapter and standard library can express the contract; speculative parser or workflow changes create risk without evidence. | Reuse the original-object/raw-diff seam, add no dependency, CTest identity, or CI topology change. If a hosted matrix is later reached, measure actual queue, job/step, dependency-wait and package-work timing without weakening checks. `act` can assist locally but cannot replace hosted protected results. |

Official [Git `diff-tree` documentation](https://git-scm.com/docs/git-diff-tree) describes raw changes, file modes/status, NUL-terminated path output, and special merge behavior. Official [replacement-ref documentation](https://git-scm.com/docs/git-replace) supports explicit `--no-replace-objects` for original-object reads. These primary sources support the narrow comparison; no dependency or generalized Git framework is needed.

**Authorization boundary:** This scope authorizes the same-plan D-224 replan, independent plan check, and one gate-only replacement commit. It does not authorize T25/T26 until that frozen gate passes bootstrap verification and immutable self-test. Once those gates pass, the earlier GSD Autonomous authorization continues under its existing matrix, review, merge, requirement, and closeout limits. No additional gate freeze, repin, CI run, matrix, or branch switch is created by this discussion.


## D-225 — Preserve the lexical path gate with immutable tree lookup

**Date:** 2026-11-20
**Areas discussed:** Scanner/gate compatibility; immutable Git object selection; local verification order; bounded recovery and autonomous routing

### Trigger and evidence

D-224 T26 stopped at required `no_phase_paths` on candidate `7761be6f90041efd0bb6928279c002a369962d7f`. The scanner rejected the gate's Phase 24 path spelling at line 33 in 2.81 seconds; the receipt records the actual CTest output. The same source has three planning-file constants and one matching path in the embedded fresh-process loader. The gate currently reads pinned Git objects, but the lexical checker rejects the source spelling before its semantic controls run. D-224's gate, its failed result, and all earlier receipts remain immutable history. No reviews, push, matrix, merge, or phase/milestone closeout ran for this candidate.

### Options considered

| Option | Benefits | Costs / failure mode | Decision |
|---|---|---|---|
| Keep the failed gate unchanged | No source change or new risk | The mandatory scanner continues to fail, so Phase 24 cannot advance | Reject |
| Add exact scanner allowlist entries or exempt the gate | Smallest immediate diff | Weakens the repository-wide lexical contract and teaches future code to bypass the guard at its trust boundary | Reject |
| Split/escape/hex-encode path strings | Avoids the raw scanner match with little Git code | Conceals security-sensitive paths from reviewers and makes correctness depend on a decode path the scanner cannot see | Reject |
| Broaden or redesign the lexical scanner | Could recognize immutable reads structurally | Expands a gate-only recovery into scanner behavior and its 201-control surface; risks false confidence without solving exact object selection | Reject |
| Select files by pinned path digest from immutable Git tree metadata, then read the verified blob by OID | Keeps the scanner strict; proves tree membership, uniqueness, file mode/type and exact content identity; needs no dependency | Adds a small NUL-safe tree-record resolver, bounded output handling and denial tests | **Select** |
| Re-anchor all seven source pins to incoming candidate 7761 | Appears to match the latest candidate state | Would make the D-221/PLAN_REV baseline inconsistent or require a circular exception; it could pin out the existing two-path correction allowance and block a causal candidate-two fix | Reject |
| Keep the existing D-221/PLAN_REV source pins and two-path T25 correction allowlist | Preserves the proven five-unchanged/two-correction structure, allows exactly the existing waiter/coverage corrections, and keeps candidate-two causal fixes in scope | Requires keeping the source baseline distinct from the new D-225 execution-route commit | **Select** |
| Reuse or overwrite the D-224 bootstrap receipt for D-225 | Avoids touching the existing direct-control receipt consumer | Mislabels a new gate/plan boundary or destroys immutable failure history; receipts must remain distinguishable by boundary | Reject |
| Keep the T24 gate replacement commit gate-only, then adapt only the existing receipt path/kind/schema/handoff in the already-allowlisted coverage direct seam after T24 passes | Preserves D-224 evidence and keeps the new bootstrap identity truthful while using an existing correction path | Requires a sequential, narrowly scoped T25 integration edit | **Select** |

### Cross-role synthesis

| Lens | Adversarial finding | Recommendation |
|---|---|---|
| Security / trust boundary | A lexical exception or hidden path encoding would make the scanner's source-level promise weaker exactly where the promotion guard is most sensitive. Path selection must not fall back to a worktree, revision expression, replacement ref, or redirected Git environment. Rebinding baseline pins to the current candidate could also weaken the candidate boundary. | Leave scanner and allowlist unchanged. Select one entry by a pinned SHA-256 of its raw path bytes from a pinned original commit, validate `100644 blob` and the exact expected object ID, then read only with `git cat-file blob`. Use sanitized Git environment and `--no-replace-objects`; preserve D-221/PLAN_REV pins and the exact two-file correction allowlist. |
| Git / architecture | `ls-tree -z` preserves path bytes and NUL-terminates records; paths cannot safely be split on newline or decoded under host path conventions. A commit tree is the authoritative immutable namespace. | Parse output as bytes and split only on NUL and the first metadata/path tab. Hash the entire raw path byte string. Require exactly one digest match; avoid path reconstruction and ordinary filesystem joins. Keep the helper narrowly scoped to the three pinned planning blobs. |
| Test engineering | A helper-only test could pass while production still uses a path-bearing `rev:path` read, or malformed tree output could be mistaken for a usable entry. | Tests must call the production resolver and immutable gate path. Cover exact positive selection plus missing/duplicate digest, malformed NUL/header, wrong mode/type/OID, bounded-output refusal, hostile Git environment and replacement-ref cases; assert every refusal causes zero promotion calls. |
| Test/receipt integration | Reusing the old receipt path would overwrite or mislabel immutable D-224 evidence; the existing direct-control consumer expects its D-224 schema. | Keep the T24 source commit gate-only. Only after its immutable checks pass, adapt the existing coverage direct seam's receipt path/kind/schema and trusted handoff within its already-approved correction path; retain its CTest IDs and do not replay waiter logic. |
| Operations / GSD | The failed test was cheap, while the preceding self-test controls cost substantially more. Waiting for the full focused suite to discover this lexical failure wastes iteration time. | Before the next freeze, run syntax/direct controls and `verify-no-phase-paths.py --check`; only then freeze one gate-only child and require bootstrap plus immutable self-test. Run the existing ten CTests serially in their established order. A new frozen failure stops without another replacement. |
| CI / release engineering | A local pass cannot satisfy the three hosted protected contexts, and shorter wall time is not justification to remove coverage. CI delays need measured attribution. | Preserve matrix membership, contexts, timeout budgets and protected merge. If the hosted matrix runs, record queue, job/step, dependency wait and package execution/skips; propose only an evidenced change that preserves release proof. `act` remains an optional local approximation, never hosted status evidence. |
| Product / scope | This blocker is in the recovery guard and does not change emulation behavior, accepted release claims or requirement evidence. | Preserve D-209 dispositions, FIXT-01 Pending, the failed unreplayed Acid2 result, Task 7, D-103, released bytes, archive pins, and all phase/milestone boundaries. Do not begin v0.5. |
| Maintainability | A general Git abstraction or new dependency would add surface without solving a broader product need. | Use the existing original-object Git adapter and Python standard library; retain one existing plan, CTest identities and CI topology. |

### Immutable path pins

The selected resolver compares raw Git path bytes against these SHA-256 pins and then validates the pinned blob object: plan `981d088bc4d660fbb67e39db130bb8ec6bba081e6717b99ab9ec825388cdc72e`; closeout `56f44d6804c1ae7ca224578d88d51d10a3bc086f9844bae48bcfaae0f044f703`; discussion `c0600dcc6a37ca945963f6e2d89a3c0509c324cca4c07f143f92916e49703657`. The failed candidate remains `7761be6f90041efd0bb6928279c002a369962d7f`; the frozen D-224 gate is `dc321ba3fe51a7391ed9d1c9680cfc621d626d9d`, with old blob `a97a45121d2c4550a853febff6674cbeb32ccd34` and mode `100644`. The D-225 planning commit must inherit that gate unchanged; the sole replacement child must contain exactly one gate-source `M 100644→100644` from the old blob. Keep the existing D-221/PLAN_REV baseline and exact two-file T25 correction allowlist. T25 changes already in 7761 remain in scope for T26 qualification and are not replayed; the new D-225 route commit does not re-anchor source pins. Once the T24 receipt passes, T25 may update only the already-allowlisted direct seam to consume the distinct D-225 receipt; preserve the D-224 receipt.

Primary references: Git documents verbatim NUL-delimited output and recursive full-tree listing in [`git ls-tree`](https://git-scm.com/docs/git-ls-tree), and raw object-ID reads in [`git cat-file`](https://git-scm.com/docs/git-cat-file). The existing adapter's `--no-replace-objects` behavior is grounded in [`git replace`](https://git-scm.com/docs/git-replace). These references support the narrow object protocol; they do not justify a generalized scanner exception.

**Owner's choice:** The owner approved the new bounded recovery and instructed the agent to follow the synthesized recommendation autonomously. Use the immutable tree resolver; do not ask another preference question.

**Authorization boundary:** This discussion authorizes one same-plan D-225 replan, one independent plan check, and one new gate-only replacement after local checks pass. The failing D-224 receipt remains unchanged; do not retry the unchanged candidate. Before the replacement is committed, local diagnosis and retesting may converge within the resolver and gate-source boundary. After it is frozen, any direct, bootstrap, immutable, or required qualification failure stops without another replacement. After T24 passes, T25 may update only the existing direct receipt seam in the already-allowlisted coverage file to consume the new receipt; it does not reopen waiter logic. No new dependency, plan, CTest, CI context, scanner exception, protected matrix candidate, or candidate-two entitlement is created. Once the gate passes, continue the previously authorized `$gsd-autonomous --from 24` route through existing T25/T26, clean same-head code/security reviews, the protected matrix, conditional merge, active-scope automated verification, and D-209-compatible milestone closure. Finish on clean `main` after approved reconciliation.

### D-225 frozen outcome — stopped

The single gate-only replacement `e1f072f23d2d6a6fcfb328f0b30f224fe006c533` has the expected parent and exact one-file raw diff, but bootstrap denied `d221_source_drift` before writing `d225-bootstrap.json`. The two mismatched sources are precisely the existing correction-allowlisted paths; their D-221 expected and D-225 actual OIDs, plus the six matching pins and pre-freeze checks, are recorded in [`d225-bootstrap-denied.md`](../../../build/phase24/d225-bootstrap-denied.md). `validate_plan_anchor` enforces the D-221 pins unconditionally, exposing a mismatch with the stated two-path correction allowance.

The frozen-failure stop applies: no gate edit/replacement, post-freeze immutable test, T25/T26, review, push, matrix, merge, verification, or milestone closeout ran. D-222 and D-224 receipts remain unchanged. Any further correction needs a new owner-approved scope; this discussion does not authorize another replacement.

## D-226 — Bind correction pins to the original parent

**Date:** 2026-11-20
**Areas discussed:** Source-baseline provenance; gate boundary identity; adversarial controls; bounded execution and stop rule

### Trigger and evidence

D-225's sole gate-only replacement `e1f072f23d2d6a6fcfb328f0b30f224fe006c533` passed its pre-freeze checks but its frozen bootstrap denied `d221_source_drift` before writing a receipt. The first mismatch is `.github/scripts/wait-exact-head-ci.py`: D-221 expects `67c78ff306e3338cfefbabe8b6512dc7a62da6b8`, while pinned source parent `7761be6f90041efd0bb6928279c002a369962d7f` contains `0eda5971bf059cbdba560c3b9d9bd8d6cb1ecb8d`. The second is `tests/scripts/verify-workflow-policy-coverage.py`: D-221 expects `81b388795eec982d5b73b1dc71e007af70b597ba`, while parent 7761 contains `771e64dd919f91dcdb8ef4163d985c517b82e6cb`. Both are exactly the existing correction-allowlisted paths; the other five of seven source paths match D-221. The gate's `validate_plan_anchor` compares all seven to D-221 unconditionally. The frozen failure and absence of a D-225 bootstrap receipt are preserved in [`d225-bootstrap-denied.md`](../../../build/phase24/d225-bootstrap-denied.md).

The source-pin audit also inspected candidate qualification: `_verify_candidate_scope` bases candidate content on the checked plan revision and exempts only the two exact correction paths. Therefore re-anchoring to parent 7761 is not needed to preserve candidate-two eligibility; the reason to keep D-221 is its historical baseline role and the narrower, auditable proof.

### Options considered

| Option | Benefits | Costs / failure mode | Decision |
|---|---|---|---|
| Re-anchor all seven source pins to parent 7761 | Removes the immediate mismatch | Rewrites the historical D-221 source baseline even though five files are identical; expands trust changes beyond the two intended corrections | Reject |
| Skip the D-221 comparison for any correction-allowlisted path | Small code change | Accepts any content at those paths without proving which already-admitted correction object is intended | Reject |
| Keep D-221 for five files; require the two plan blobs to equal exact original-object entries in pinned parent 7761 | Preserves historical provenance and exactly admits existing correction bytes; no new manifest or dependency | Must pin and verify the separate source parent/tree and two modes/OIDs, distinct from the new D-226 planning boundary | **Select** |
| Add a new correction manifest or broader source abstraction | Could externalize source facts | Adds another mutable artifact and more trust wiring without improving on three exact constants in the existing gate | Reject |

### Cross-role synthesis

| Lens | Adversarial finding | Recommendation |
|---|---|---|
| Security / provenance | A path-only exemption leaves correction contents mutable; comparing to the mutable checked plan itself would make the assertion circular. | Read the exact parent `7761be6...` as an original commit, verify its tree and both path entries' mode/type/OID, then require the checked plan's two correction entries to match those exact objects. Keep D-221 comparisons for the other five paths. |
| Architecture / Git boundary | The D-226 documentation boundary is a child of the D-225 stop commit, while source corrections originate at 7761. Treating these as one parent would confuse execution-route identity with source provenance. | Pin separate constants: D-226 plan revision and immediate parent for the route boundary; source parent/tree 7761 for the two correction blobs; D-221 remains the five-file baseline. |
| Candidate qualification | The current candidate validator compares candidate blobs to `PLAN_REV` and permits only the two fixed correction paths; the candidate-two rule independently requires an in-scope first-matrix failure and causal path. | Leave `_verify_candidate_scope`, source allowlist, correction allowlist and candidate-two rules unchanged. Do not claim a full re-anchor is required to keep candidate two eligible. |
| Test engineering | A broad positive could mask accepting arbitrary bytes at correction paths; a fixture-only test could miss production use. | Exercise the production `validate_plan_anchor` path. Prove exact parent-bound positives plus causal refusal for wrong parent/tree, changed correction OID, wrong mode/type, any of five non-correction drift, allowlist drift, and redirected/malformed Git reads; assert zero promotion calls. |
| Operations / GSD | The frozen failure has a strict stop; expensive local CTests or CI cannot fix it after freeze. | Before the single new replacement, run syntax/scope/direct controls and the unchanged cheap scanner. After freeze, T27 requires direct and bootstrap checks; T28 then runs the existing receipt seam against the immutable D-227 gate. Only if all pass continue T29. Any failure stops with no further replacement. |
| Maintainability / cost | A new package, manifest, or scanner exception would widen the trust surface. | Add the two exact pins to the existing standard-library gate and reuse its current test seam. Add no dependency, CTest, CI context, or workflow topology change. |
| Product / release | This is a promotion-proof defect, not new emulation evidence. | Keep D-209 dispositions, FIXT-01 Pending, failed unreplayed Acid2, Task 7, D-103, release bytes, archives, branch protection and milestone boundary unchanged. |

**Owner's choice:** The owner selected **Authorize D226** on 2026-11-20. The approved bounded scope is one same-plan update, one independent plan check, and one gate-only replacement using D-221 for five files and exact parent-bound objects for two correction files.

**Authorization boundary:** D-226 supersedes D-225's no-further-replacement stop only for one new gate-only replacement after the D-226 checked planning boundary. It does not alter the failed D-225 replacement or receipt state. Pre-freeze local diagnosis may converge within the described gate proof. After freeze, any direct, bootstrap, immutable, or required qualification failure stops without another replacement. T25/T26 stay held until frozen direct/bootstrap/immutable checks pass. All D-209, D-103, Task 7, Acid2, candidate, review, matrix, CI, merge and cleanup limits remain unchanged. If T24 passes, resume the existing authorized `$gsd-autonomous --from 24` route.

## D-227 — Correct the frozen direct-control marker contract

**Date:** 2026-11-20

**Areas discussed:** Raw marker contract; immutable recovery boundary; final qualification and stop behavior

### Trigger

D-226's exact final candidate `febaa91c969daf2f82ac85424eb4623684ecdfc7` (tree `5f903b66071ec9f2bdbc6d007e9b917c4079c45c`) failed the frozen gate's `promotion_coverage_controls` direct-control check. The exact fixed command exited zero and its preserved raw transcript `build/phase24/d226-t26-promotion_coverage_controls.log` contains `PASS: phase24-promotion-controls gate=<64 lowercase hex> controls=<integer>`. The gate's matcher instead expects `phase24-promotion-controls pass gate=… controls=…`; `_validate_direct_control` refuses with `qualification_direct_marker_missing`. The D-226 gate replacement is `f9ccf6b4a211bc33270f6f8172e40a4e4cb22cba`, blob `d37be8847ca654b0b318103fef07e130ad918a56`, SHA-256 `ea6c281eee7f3161235b235d6d67e9f4d11ebcbb230f42b9a51ee491a85afb9e`. The final-candidate CTests did not start. Preserve the candidate, gate, raw transcript, digest and ignored stop report without edits.

### Options considered

| Option | Benefits | Cost / failure mode | Decision |
|---|---|---|---|
| Change the immutable gate consumer/sample to match the actual raw PASS line, then rebind the existing direct coverage seam to D-227's receipt after freeze | Fixes the stale marker and keeps the existing direct seam connected to the new immutable gate receipt; preserves producer output and raw evidence | Requires one gate-only freeze followed by one already-allowlisted correction-path update | **Select** |
| Change the coverage checker to emit the gate's stale synthetic wording | Satisfies the existing expression | Changes a correct producer and increases scope across the already-qualified correction seam | Reject |
| Rewrite/normalize/append transcript text before validation | Can manufacture a matching line | Digest would no longer attest to exact command output; weakens evidence provenance | Reject |
| Retry the unchanged D-226 candidate or remove the control | Avoids a new gate commit | Repeats deterministic failure or weakens the gate | Reject |

### Cross-role synthesis

| Lens | Concern | Selected control |
|---|---|---|
| Security/provenance | A transformed transcript or loosely matched substring could accept output different from the fixed command's exact evidence. | Anchor the complete expected line: literal `PASS:`, exact marker name, 64 lowercase hex gate digest and integer count. Preserve exact command, raw transcript bytes, SHA-256, exit code and declared marker list. |
| Architecture/integration | Only the gate's marker grammar is stale, but the existing coverage seam also pins the D-226 receipt and gate identities. Updating only the matcher would leave the next actual direct-control command bound to old bootstrap evidence. | Keep producer output unchanged; after the D-227 gate freeze, update only the coverage seam receipt path/kind/schema/plan/gate pins in its existing correction allowance. Preserve D-226's receipt and leave waiter logic untouched. |
| Test engineering | The embedded sample shared the same stale grammar, so the direct suite was self-consistent but not representative. | Use the actual captured line as a positive and reject the former synthetic line, missing marker, bad digest, nonzero result and altered fixed command. Assert no reservation/promotion side effect on refusal. |
| Operations/CI | The mismatch was found before CTest and remote qualification. Hosted CI adds no diagnostic value until the frozen local gate is clean. | Run cheap syntax/scope/direct controls plus the unchanged scanner check before freeze. After freeze T27 requires direct self-test and bootstrap verification; T28 then runs the existing receipt seam against original immutable bytes, followed by the existing ten CTests serially. Measure real queue/job/step/dependency/package time only if the protected matrix runs; preserve every required check. |
| Maintainability/supply chain | New parsing dependencies, transcript filters or CTest identities add maintenance and trust surface without recurring value. | Use the existing Python standard library and current self-test/CTest seams; add no dependency or workflow change. |
| Product/release | A gate-format defect does not create new PPU/emulator evidence or change the accepted milestone gaps. | Retain D-209 requirement dispositions, FIXT-01 Pending, failed unreplayed Acid2, Task 7, D-103, released bytes and archive pins. |

### Owner direction and bounded route

The owner instructed the agent to follow the synthesized recommendations and continue through the milestone. The D-227 scope is one same-plan update, one independent plan check and one gate-only replacement after the checked documentation boundary. That boundary is a single-parent child of the D-226 stop candidate and proves inherited D-226 gate blob `d37be8847ca654b0b318103fef07e130ad918a56`/mode `100644` unchanged while revalidating the historical D-225→D-226 chain. The replacement is its single-parent child with exactly one raw NUL-diff `M 100644→100644` entry on `.github/scripts/phase24-promotion-gate.py`. Refresh gate plan/discussion pins from the checked boundary; do not change the raw-path resolver or source baseline. After T27 freezes D-227 and its direct self-test plus bootstrap verification pass, T28 updates only the existing coverage direct seam to consume `d227-bootstrap.json` and exact D-227 pins. That call executes the immutable self-test against original gate bytes; preserve the D-226 receipt and do not replay waiter code.

D-227 does not reset candidate, review, matrix, required-context, or merge limits. A failed frozen direct/bootstrap/immutable check ends the attempt without another replacement, retry, CI run, promotion or closure claim. Once the existing receipt seam passes with D-227 evidence, resume exact-head qualification, all ten existing focused CTests, fresh independent code/security reviews, the one existing protected matrix, and conditional merge of the identical reviewed head. Then run active-scope automated Phase 24 verification and D-209-compatible milestone audit/completion/cleanup after approved reconciliation to `main`. Do not start v0.5, run D-103, replay ROM/Acid2, execute Task 7, change requirements, or alter protected coverage.

**Canonical references:** `.github/scripts/phase24-promotion-gate.py`; `tests/scripts/verify-workflow-policy-coverage.py`; `build/phase24/d226-t26-promotion_coverage_controls.log`; `build/phase24/d226-t26-frozen-gate-marker-stop.json`; `.planning/phases/GB-24-resolve-remaining-v0-4-evidence-and-verification-gaps/24-01-PLAN.md`; `.planning/context/WORKFLOW.md#cicd-efficiency`.

## D-228 — Match the CTest JSON-v1 inventory version contract

**Date:** 2026-11-20

**Areas discussed:** Producer schema, fail-closed version validation, bounded correction, qualification order

### Trigger

D-227 T27/T28 passed, but T29 stopped before CTest when the immutable validator required a `patch` key. The retained raw CTest 4.4.3 `json-v1` inventory has `version: {major: 1, minor: 0}`. The official CMake 3.25 documentation and published schema define these as the model-version fields and allow additional properties. The raw inventory and stop receipt are retained at the paths and digests in 24-CONTEXT.md; no CTests or remote/promotional actions occurred.

### Options and selected recommendation

Require an object containing integer major 1 and minor 0, reject booleans and all missing/mistyped/wrong values, and neither require nor interpret `patch`. The official JSON Schema does not forbid extra properties, so ignore an inert extra field such as `patch` while continuing to validate every other inventory field exactly. Reject an exact-two-key policy as unnecessarily stricter than the producer schema; reject an optional/synthesized patch because that model component is not documented; reject broad version acceptance because it would hide schema drift.

### Cross-role synthesis

| Lens | Risk | Recommendation |
|---|---|---|
| Security/evidence | Weakening the version gate could admit an unsupported inventory model. | Strict JSON parser; exact integer major/minor checks; unchanged strict inventory cardinality, identity, command, properties and duplicate-key contracts; refusal controls before action. |
| Architecture | Confusing CTest's 4.4.3 binary version with JSON model 1.0 couples unrelated version domains. | Keep producer, command and raw transcript unchanged; correct only consumer/sample/controls. |
| Testing | Synthetic samples can hide a real producer/schema mismatch. | Promote the preserved raw transcript as the positive; negative tests cover missing, wrong, mistyped, negative, boolean, and obsolete synthetic versions; extra-property acceptance matches the official schema. |
| Operations | Running long qualification or CI before a cheap schema preflight wastes feedback time. | Syntax/scope/schema/self-tests/scanner first; frozen direct/bootstrap, then existing immutable seam, then the same focused serial tests. No check is removed or reordered inside protected CI. |
| Supply chain/maintenance | A general schema library would add dependency surface for a two-integer check. | Use existing Python stdlib and current test seams; no new dependency, CTest, or workflow. |
| Product/release | The checker defect is not new emulator proof. | Preserve every D-209 disposition, accepted gap, failure and published byte. |

The owner authorized one same-plan D-228 update, independent check and gate-only correction and directed continuation through the existing autonomous milestone route. The checked boundary is the sole-parent child of D-227 stop candidate `2e9d8cf1ed3e9889dd0199a9d30acdb06635661d`, inheriting gate blob `ac061190a7696134dd777d114fcce5228c58036d`. D-228 permits no retry or second gate replacement and resets no candidate/review/matrix/context/merge/closure limit. The existing receipt seam may be rebound after the gate freeze; T29's ten focused serial CTests remain blocked until both frozen gate and immutable seam checks pass. Continue to exact-head reviews, the existing eligible protected matrix and conditional merge only after qualification. Then verify the active Phase 24 scope, reconcile to main, and run the already-authorized D-209-compatible closeout. No v0.5, D-103, Task 7, ROM, or Acid2 replay.

**Sources:** [CMake 3.25 CTest JSON object model](https://cmake.org/cmake/help/v3.25/manual/ctest.1.html#show-as-json-object-model); [official CTest JSON schema](https://cmake.org/cmake/help/latest/_downloads/a23288746b718529293c28c8c3fad9df/show-only-schema.json).

## D-229 — Canonical receipt construction before the next gate freeze

**Date:** 2026-11-20
**Areas discussed:** Immutable recovery boundary; bootstrap receipt generation and validation; preflight order; inherited qualification limits

### Trigger

D-228 froze one gate-only replacement and passed its 39-control direct self-test. Its bootstrap receipt then failed with `bootstrap_historical_pins_mismatch` because a manually copied D-227 receipt omitted 21 D-227 history pins. D-228 forbids retry or replacement. The new recovery must preserve that stop and make the next receipt contract verifiable before freezing another gate.

### Options considered

| Option | Benefit | Risk / cost | Decision |
|---|---|---|---|
| Retry D-228 with a manually edited receipt | Minimal code change | Forbidden by D-228; repeats the brittle copy path | Reject |
| Accept omitted history pins in the gate | May pass the current generated receipt | Weakens provenance and makes incomplete history valid | Reject |
| Add a separate generator/dependency | Clear code separation | Duplicates trusted schema/pins and increases maintenance/trust surface | Reject |
| Build and verify the next receipt in the standard-library gate; independently assert exact map and causal refusals before freeze | Prevents receipt omissions before the immutable boundary, with a single production authority | Adds a narrow CLI mode and exclusive output behavior | ✓ |

### Cross-role synthesis

| Lens | Finding | Recommendation |
|---|---|---|
| Security/provenance | A generator and verifier can share an incorrect map; manual/candidate-derived receipt fields can redirect trusted identities. | Construct from pinned original objects; exact schema/map equality; independent expected pin inventory; missing/extra/changed-pin negatives; zero-action refusal. |
| Architecture | Copying the predecessor JSON misses pins introduced by later boundaries; a second script duplicates the contract. | A canonical `--write-bootstrap` mode in the new gate emits a distinct ignored receipt from its own constants and validated object reads. |
| Test engineering | A superficial schema check can miss an omitted history key. | Exercise production generation and normal verification before freeze; compare expected keys and values independently; test no-overwrite and failure controls. |
| Operations | Post-freeze diagnosis burns a bounded recovery even if the defect is cheap to catch. | Run syntax, identity/scope, direct self-test, receipt controls, and the unchanged scanner before freeze. Preserve all checks after freeze and stop on any failure. |
| Maintainability/supply chain | A schema library or parallel generator adds dependencies and duplicated truth. | Python standard library and existing seams; no new dependency, CTest, workflow context, or scanner exception. |
| Product/release | Receipt plumbing is not emulator evidence. | Keep D-209 states and every Phase 24 exclusion/budget unchanged. |

**Owner's choice:** The owner directed the agent to follow its synthesized recommendations autonomously. The selected route is one new D-229 scope, one checked same-plan boundary, one gate-only replacement, a canonical no-overwrite receipt builder, exact-map preflight, then the already-authorized unchanged qualification path if all stops pass.

**Authorization boundary:** D-229 supersedes D-228's stop only for one new checked boundary and one new gate-only replacement. It does not reopen or rewrite D-228 or its receipt. Any D-229 frozen direct/bootstrap/immutable or subsequent required qualification failure stops without retry/replacement and resets no candidate, review, matrix, CI, merge, or closure allowance. Keep all D-209 dispositions, FIXT-01 Pending, failed unreplayed Acid2, Task 7, D-103, release bytes, ten CTest identities/order, current required contexts, and protected merge rules. No broad suite, ROM/Acid2 replay, v0.5, or global auto-advance setting change.

## Historical D-230 — Close the unaccounted Git push side-effect paths

**Date:** 2026-11-21
**Mode:** Autonomous owner-directed discussion and independent fan-out
**Inputs:** D-229 exact candidate `e6926b69fde285917c2a6cedc42188085420a427`, tree `230cae0d099106f35759bc5773f2d6e840196f0f`; clean code review; security review OPEN_THREATS with two high findings; no push, matrix, merge, or closure.

### Blocking anti-pattern check

- **Anti-pattern:** Reuse a predecessor bootstrap receipt as though it already described a later immutable gate.
- **Manifestation:** D-228's direct self-test passed, but bootstrap verification denied because the hand-copied receipt omitted 21 required D-227 history pins.
- **Structural prevention:** Each frozen gate has its own fixed, distinct, ignored receipt path; the pinned gate constructs it from its own canonical original-object contract, tests the full map against independent literal expected values, refuses overwrite, and immediately verifies it. D-230 must use `d230-bootstrap.json` and preserve D-229's receipt.

### Exact security findings

The D-229 review found that the promotion gate's fixed push can invoke a configured `pre-push` hook, which can make unledgered remote changes, and can trigger configured recursive submodule pushes. `_verify_origin()` validates the origin URL, push URL, follow-tags, mirror, and effective URL, but not these behaviors; the reservation is durable before the fixed push dispatch. The executor ran ten existing serial CTests (~95 seconds) and exact-head code review, then stopped at the open security result. The final local candidate has no remote mutation. The D-229 gate replacement and its result are immutable and spent.

### Options and decision

| Option | Trade-off | Decision |
|---|---|---|
| Reject any default/alternate hook or recursive config during preflight | More configuration inspection; remains vulnerable to a check/action race and requires platform-specific handling of `core.hooksPath` | Reject |
| Add command-scoped `--no-verify` and `--recurse-submodules=no`, and test with actual isolated local Git repositories | Directly constrains Git at the mutation; uses existing standard Git behavior and standard-library fixtures | **Select** |
| Test only a mocked argv | Cheap, but cannot see a nested hook push or submodule remote update | Insufficient alone |
| Add a Git wrapper, dependency, test registration, or CI context | Generalizes a narrow gate defect and increases trust surface | Reject |

### Independent lenses

| Lens | Adversarial pass / result | Recommendation |
|---|---|---|
| Git security | Both risks stem from behaviors Git may execute after the gate records a single push. Checking `core.hooksPath` is incomplete because the setting can choose another directory. | Use Git's explicit command flags; keep one destination/refspec, exact reservation, and remote readback. |
| Architecture | `fixed_push_argv()` is the single mutation seam; the existing exact-argv tests already assert one direct call, but fake runners cannot observe nested Git processes. | Keep mitigation at that seam; extend its production self-test with hook and submodule local-repository behavior. |
| Test engineering | Controls must be non-vacuous and cover both enabled behavior and its disabled result. | Create local bare target/sentinel remotes; demonstrate legacy hook/recursion controls can mutate sentinels, then assert hardened calls update only the intended ref and preserve sentinels. Test default hook and `core.hooksPath`; test `push.recurseSubmodules=on-demand` plus `submodule.recurse=true`. Omitted flags must fail the production argv contract or reproduce the local side effect. No network or real credentials. |
| Operations / CI | The D-229 failure is local and was caught before hosted CI. Long checks are not useful for iterating on two argv options. | Put syntax, exact diff/scope, gate self-test/local Git fixtures, and unchanged path scan before freeze. Preserve all ten serial CTests and required hosted contexts; if hosted CI runs, inspect actual timings per WORKFLOW.md. No CI redesign or speculative cache/concurrency. |
| Product / release | The change is local promotion control, not new emulator functionality. Bypassing `pre-push` must not bypass required remote CI or branch protection. | Preserve all current required contexts, merge protection, release bytes, requirement statuses, and D-209 outcome. |
| Supply chain / maintainability | New dependencies and wrappers create more code and code-resolution surfaces. | Use Python standard library and current Git CLI only; add no dependency, CTest ID, workflow, CI context, source path, or broad abstraction. |
| Host trust boundary | A hostile host or executable `PATH` can subvert Python/Git before repository-level checks and is not an input this gate can safely attest cross-platform. | Keep the existing GSD host/toolchain/PATH trusted assumption explicit; scope this fix to untrusted repository-local hooks and configuration. |

Git primary-source checks: [`git push`](https://git-scm.com/docs/git-push) documents that `--no-verify` bypasses `pre-push` and `--recurse-submodules=no` overrides recursive push configuration; [`git config`](https://git-scm.com/docs/git-config) documents `core.hooksPath` and `push.recurseSubmodules`; [`githooks`](https://git-scm.com/docs/githooks) describes the pre-push execution point. Local Git 2.41 help confirms the accepted recursion syntax. Independent local source audits were returned by `push_route_audit`, `push_controls_audit`, and `scope_boundary_adversary`; all recommended command-scoped controls, causal local fixtures, and preserving downstream caps. The route audit also surfaced host `PATH` as an adjacent trust assumption; it is documented, not expanded into this repository-local recovery.

### Authorization and next route

The owner has already directed: follow recommendations and keep GSD Autonomous running through the milestone. That is sufficient authority for this exact local recovery and routine required checks. D-230 makes one narrow exception to D-229's spent replacement stop: one same-plan D-230 context/replan, independent plan check, checked sole-parent boundary, and exactly one gate-only replacement. After its direct/bootstrap/immutable controls pass, rebind only the existing allowlisted coverage seam to a distinct D-230 receipt. Requalify and obtain new separate clean code/security reviews for the resulting exact head before a guarded remote action. Preserve all earlier failures and budgets; no D-229 receipt, candidate, or review becomes a pass. Any unresolved final review, failed frozen gate/seam, invalid or stale required context, ambiguous remote state, or exhausted inherited budget stops without retry.

No resets to the D-222 two-candidate ceiling, candidate-two causal prerequisite, review allowances, existing ten-test gate, protected matrix cap, required contexts, branch protection, or matching-head merge. D-230 completed its one candidate-one push and matrix; preserve the candidate, readback denial, run, and every context outcome. D-231 below authorizes the one remaining causally required candidate and matrix. Preserve D-209/FIXT-01/Acid2/Task 7/D-103/release-byte/requirement boundaries; do not run broad tests, ROMs, v0.5, or change auto-advance settings.

## D-231 — Recover candidate two from the completed D-230 matrix

**Date:** 2026-11-21
**Mode:** Autonomous owner-directed discussion with independent security, test-performance, and Windows-fixture fan-out
**Input:** D-230 exact candidate `d4afec00eea0a1242e4a55d7aaf77f897839b9f0` / tree `a4e7460b6f50815c4ec83fc4deb5fb06c8f7712c`; the guarded push succeeded, immediate PR GET readback denied, and the one candidate-one matrix reached terminal failure. The PR remains open at that exact head.

### Exact evidence

- GitHub PR #154 remains open, head `d4afec00eea0a1242e4a55d7aaf77f897839b9f0`, base `c2f1279fd6c24bbb2264ed8789e154f8d053a6fe`. The D-230 append-only history has one reservation and its corresponding `push_result=pushed`, but no `matrix_result` because the pinned gate denied `post_push_head_readback_mismatch` after the push.
- The exact protected run was `44906951929`, attempt 1, for that SHA. `fixture-repro` passed; `required-native` failed; `preview-package-smoke` failed downstream. Native macOS, Windows, and the CMake-floor jobs each failed `no_phase_paths_controls` at its unchanged 60-second timeout; Windows also failed `planning_hygiene_controls` and `state_fork_census_controls`. ASan, acceptance, perf-gate, fixtures, and macOS package work passed. Linux was canceled after the same CTest failure and the job reached its 60-minute ceiling.
- `no_phase_paths_controls` preserves 201 controls and passed alone locally in 36.23 seconds; another isolated timing was 52.06 seconds. The CI run executes full suites at parallel level 4. This supports CPU contention as the common timeout cause. The expensive AST proof is security-sensitive, so refactoring its traversal is not justified by this evidence.
- The Windows planning-hygiene failure occurs while resolving an alternate Git object directory written by `verify-planning-hygiene.py`; the Windows runner resolves it as a nonexistent `.../.git/objects?` location and `update-ref` rejects the missing commit. The state-fork production census already parses NUL-delimited tree paths, but its synthetic newline path is absent from the committed fixture tree on Windows because the `update-index --index-info -z` record omits explicit stage zero and the fixture lacks an exact raw-tree postcondition.
- Native macOS ran about 45 minutes, Windows about 55 minutes, CMake-floor about 57 minutes, and Linux was canceled at about 60 minutes. Queue time was negligible. Preview runners allocated jobs and waited roughly 45 minutes for exact-head CI before the native failure made package work impossible. Preserve these timings in the closeout evidence. The current run provides no evidence for reducing matrix coverage or changing its required contexts.

### Area 1 — Push readback and first-matrix history

| Option | Description | Selected |
|---|---|---|
| Retry the same push/readback or re-run candidate one | Might make GitHub's head visible or produce another matrix result | Reject: the push already succeeded, candidate one and its matrix are spent, and a retry could create duplicate remote actions |
| Keep a single immediate GET and abandon candidate two | Preserves a simple gate | Reject: the only observed mismatch is a post-push stale read, and the matrix did run; GET-only remote evidence plus one append-only local result can preserve provenance without another remote mutation |
| Add a bounded exact-head GET poll and reconcile the actual terminal first-matrix result before authorizing candidate two | Handles read-after-write delay while proving exact PR state; records only the real failed run | **Select** |

**Independent security synthesis:** After the new push is recorded, the poll may treat only the manifest's exact `prior_head_sha` as transient. Use one 30-second monotonic total deadline, rechecking time after each child returns and capping each `gh api` child timeout by remaining time. Return allow only for the exact candidate SHA plus expected PR number/state, head/base repositories, branch, base ref and base SHA. A third SHA, changed metadata, malformed response or timeout denies immediately. It never calls the push again. The first-run reconciliation must validate the exact current terminal run, attempt 1, pull request, SHA/tree, branch, base, expected app/workflow, required context and failed job from GitHub; only then append one hash-chained failure record bound to the original reservation/action. Reruns, duplicate runs, partial contexts or stale identities deny.

### Area 2 — Cross-platform test failures

| Option | Description | Selected |
|---|---|---|
| Raise the 60-second timeout or reduce the 201 controls | Makes the observed timeout less likely or the test faster | Reject: hides the scheduling cause or weakens security coverage; also gives no assurance against further contention |
| Refactor/cache repeated AST analyses in the lexical checker | May cut CPU time | Defer: the change would touch security-sensitive parsing and the isolated pass timings show the control itself is within its current limit |
| Reserve all four CTest slots for the CPU-heavy control; fix the two Windows fixture constructions using owned Git metadata | Addresses measured contention and platform-specific fixture causes without weakening the production census | **Select** |

**Independent test/operations synthesis:** Set `PROCESSORS 4` on the existing `no_phase_paths_controls` entry because CI uses CTest parallel level 4. Retain the test ID, every one of its 201 controls, its existing 60-second timeout, and the complete native matrix. For the Windows planning-hygiene fixture, fetch only the exact pinned source commit into the owned temporary repository and verify the commit/tree before `update-ref`; avoid alternates paths. For the state-fork fixture, use explicit stage zero in NUL-delimited index-info and verify the exact raw path exists in the committed tree before asking the production NUL census to reject it. The production census remains unchanged.

The official [CTest `PROCESSORS` property](https://cmake.org/cmake/help/latest/prop_test/PROCESSORS.html) defines process-slot reservations used with parallel CTest runs. Git's official [`update-index` documentation](https://git-scm.com/docs/git-update-index) documents NUL path separators and index-info record formats; using explicit stage zero makes this metadata-only fixture unambiguous across supported Git versions.

### Area 3 — CI efficiency without reducing quality

| Option | Description | Selected |
|---|---|---|
| Reduce required matrix jobs or cancel preview consumers on any upstream failure | Could reduce one expensive run | Reject: changes protected coverage and release evidence |
| Redesign preview scheduling or add caches/concurrency in this recovery | Could reduce runner time spent waiting on upstream CI | Defer as a measured follow-up: cross-workflow scheduling changes the trust/trigger surface, and this failure does not establish its safe successful-path savings |
| Fix the root timeout with existing CTest slots, keep all required jobs, and document measured preview wait | Prevents a repeat of the known false timeout while preserving protection; retains the workflow redesign question with real timing data | **Select** |

**Cross-role synthesis:** Security and release roles retain all three protected contexts and the full matrix. Test engineering uses cheap syntax, object/fixture, property-inventory and targeted production controls before the ten focused serial CTests; the protected full suites still run once on candidate two. Operations records queue, job, step, dependency and preview wait evidence and considers changes only where they preserve exact-SHA validation. The measured preview wait is a follow-up, not a new workflow change in this candidate. No dependency is warranted; standard Git, CTest, Python, and the existing promotion gate are sufficient.

### Authorization and exact stop boundary

The owner directed the agent to follow the recommendation and self-unblock without routine approval. D-231 authorizes one same-plan discussion/replan and independent plan check; one checked boundary directly on D-230 candidate one while preserving gate blob `250d9e2f41f0b9160f9cf2f8bd61fb7f9168d67e`/mode `100644`; at most one gate-only replacement with a distinct D-231 receipt and the existing seam rebind; one integrated, locally qualified candidate two; fresh distinct exact-head code and security reviews; the one remaining protected matrix; and conditional merge of the identical reviewed/matrix-passing head. This supersedes D-230's stop only for that bounded recovery. No same-SHA push or matrix rerun, third candidate, third matrix, protection bypass, branch-rule change, broad CTest run, ROM/Acid2 replay, Task 7, D-103, requirement/release-byte change, v0.5, or auto-advance setting change. Any D-231 frozen gate/seam failure, unresolved review finding, failed/skipped/stale/missing required context, ambiguous remote state, or exhausted limit stops with evidence and no further retry.

**Worktree route:** Keep this recovery worktree while PR #154 is open and candidate two is being qualified. Move back to `main` only after the guarded exact-head merge and full reconciliation; finish there with the expected merged head and clean status, then remove the worktree only when clean.

**Deferred follow-up:** Evaluate whether preview workflows can avoid holding runners while they wait for exact-head CI, using the measured 45-minute wait as the trigger. Any future change must retain pull-request SHA binding, all required contexts, branch protection, artifact and package checks, and current failure semantics. No cache or schedule change is accepted here.

### Area 4 — Supporting pins, inventories and append-only ledger transitions

The three observed test defects are the only causal candidate-two changes. Two supporting source paths are necessary for those fixes to pass the repository's existing immutable admission checks: the planning-hygiene checker changes bytes and therefore its already-pinned digest literal must be rebound; the test now reserves four CTest slots and the existing gate/coverage inventory must agree with that one versioned property. Keep the scanner executable and behavior unchanged, preserve all 201 controls and every other test property, preserve D-230 constants as history, and enforce exact path modes. Treat the scanner literal and reservation inventory/seam updates as supporting plumbing, not additional causal fixes. No generalized repinning or allowlist expansion is selected.

The current hash-chain validator also imposes two necessary transition constraints. First, the completed candidate-one failure and the eventual candidate-two result must each be appended exactly once, from the exact live run/attempt/PR/context evidence, under that candidate's original push reservation/action ID. The candidate-one row records the actual failed `required-native` context; all protected contexts must be independently validated before append. Second, the merge reservation/result must reuse candidate two's original push action ID because each action group must retain exactly one original reservation. Add positive/negative transition controls and reject duplicates, reruns, stale or partial evidence. This performs no new remote action and creates no reservation or allowance.

| Lens | Risk / alternative | Recommendation |
|---|---|---|
| Security and provenance | Broadly rewrite source pins or accept caller-supplied IDs to make recovery easier. | Version only D-231's exact processor inventory; keep D-230 pins and all prior history immutable. Derive every reconciliation identity from the fixed contract and live read-only API facts. |
| Test architecture | Add a new checker or duplicate the CTest inventory in another subsystem. | Extend only the existing gate and coverage seam with matching versioned constants; preserve all other inventories and test identities. |
| Reliability | Treat a push action and merge action as independent IDs despite the validator's one-reservation grouping rule. | Reuse the candidate-two push action ID for merge reservation/result and test the complete state transition before remote execution. |
| Operations | Discover source-pin or ledger-schema mismatch after the one gate freeze or protected matrix. | Check exact modes/digests, all 201 controls, processor inventory, and complete positive/negative ledger transitions in cheap local controls before freezing or spending CI. |

**Selected boundary:** D-231 admits three causal paths, two narrowly constrained support paths, and additive closeout evidence. Candidate one and its matrix remain spent. One D-231 gate replacement, one candidate-two protected matrix, and conditional same-head merge remain the only remaining allowances; no retry or extra budget is implied.

## D-232 — Correct the D-231 frozen seam self-test defects

**Date:** 2026-11-21
**Mode:** Owner-directed autonomous replan with independent fixture/provenance analysis
**Input:** D-231 gate-only child `45b62066e88f56bfc5de85b140508e93d0d77674`, tree `d71238eec0a98c599092403099125b1e8d7da6d3`; gate blob `3517d774bf306979d4763616b73bf473ac22ce6d`, SHA-256 `63745528bdacf84d16c8b4609a4343c21b06bdec8121bb60aed97b414837ed0e`; D-231 bootstrap SHA-256 `651fada51d9a6271550976d44ecf88e5fe58f6529127268b15b1aed03225dbee`.

### Exact T40 outcome

- T40 changed only its five authorized files. Local syntax, the planning-hygiene self-test (641 controls), state-fork inventory controls (153 cases; runner/build/configure all zero), coverage self-test (748 controls), scanner digest literal check, and the cheap scanner check passed. The longer scanner self-test exceeded its 30-second window and was stopped; T40 did not rerun it, and the exact literal diff plus `--check` supplied the relevant evidence.
- The one D-231 immutable seam ran once with the frozen gate and receipt, then returned `REJECT` after 56 gate contract tests. It failed `test_d231_receipt_inventory_is_additive_and_publication_never_overwrites` and `test_strict_manifest_receipts_and_candidate_scope_run_before_actions`; the former wrongly required the real published D-231 receipt not to exist, and the latter's legacy synthetic D-230 fixture read the changed live hygiene file instead of the pinned historical object. The 54 other reported contracts passed. No CMake inventory/show-only check, candidate commit, remote API, push, matrix, review, merge or lifecycle closeout occurred. T40's five-file diff remains uncommitted.

### Options and recommendation

| Option | Trade-off | Decision |
|---|---|---|
| Rerun the failed D-231 seam unchanged | Would verify the same known rejection but cannot repair the immutable gate's two self-test assumptions. | Reject: D-231's sole seam attempt is spent. |
| Relax the D-230 hygiene digest or widen D-231 candidate admission | Could make the mutable worktree fixture pass, but would weaken historical provenance and D-231's exact change boundary. | Reject: production D-230 pin is correct; preserve it. |
| Add one newly checked D-232 gate-only correction for the two hermetic fixture defects, with a distinct receipt and one new seam qualification | Adds one bounded gate replacement; keeps D-231 failure immutable and preserves candidate/review/matrix ceilings. | **Select under the owner's standing self-unblock authorization.** |

**Minimal fixes:** (1) remove the no-overwrite test's current-working-tree assertion that `build/phase24/d231-bootstrap.json` is absent. Keep the no-clobber publication negative under a `TemporaryDirectory`; optionally snapshot the real receipt and assert its bytes remain unchanged. (2) In the D-230 legacy strict-manifest fixture, return planning-hygiene bytes from `source_git.blob(D230_PLAN_REV, path)` rather than `Path.cwd()`, keeping `PLANNING_HYGIENE_SHA256`, all D-230 production validators, and the D-231-specific candidate predicate unchanged.

### Independent lenses

| Lens | Adversarial concern | Recommendation |
|---|---|---|
| Security / provenance | A weakened historical digest would allow mutable bytes to masquerade as the old D-230 source. | Keep the production digest and scope predicates exact; make only the historical test fixture read its pinned original object. |
| Test isolation | A no-overwrite test that assumes a required real receipt is absent is not hermetic and fails after legitimate publication. | Exercise collision/refusal entirely in a fresh temporary destination; separately assert any real D-231 receipt remains byte-identical. |
| Architecture | A second general receipt framework or new test dependency increases trusted code. | Reuse existing pinned-blob and temporary-directory helpers; no dependency or new service. |
| Operations | Repeating the failed immutable seam would burn time without changing the committed gate. | Preserve D-231 rejection; preflight the two corrected controls and all inherited self-tests before one D-232 freeze, then execute its direct/bootstrap/seam sequence once. |
| Release / CI | The D-231 failure occurred locally before qualification; reducing remote checks would not address it. | Keep candidate two, all three protected contexts, exact-head reviews and the one remaining matrix unchanged. |

### Bounded D-232 authority

The owner directed the agent to follow recommendations and self-unblock through the v0.4 milestone without routine approvals. This authorizes one D-232 same-plan update/check, a checked boundary directly on D-231 gate `45b62066e88f56bfc5de85b140508e93d0d77674` preserving blob `3517d774bf306979d4763616b73bf473ac22ce6d`/mode `100644`, at most one gate-only correction and distinct `d232-bootstrap.json`, and exactly one D-232 immutable seam run after direct/bootstrap pass. Do not retry or rewrite D-231's failed seam, gate, or receipt. If D-232 direct/bootstrap/seam fails, stop with the evidence and make no further replacement.

This grants no candidate, code/security review, protected matrix, CI, merge, phase-closeout, requirement, or release reset. D-230 candidate one and its matrix are spent; D-231's seam is spent; candidate two and its one protected matrix remain the only available promotion path. Preserve branch protection, all D-209 dispositions, FIXT-01 Pending, failed unreplayed Acid2, Task 7, D-103, released bytes, and the no-v0.5 boundary. The already-modified five T40 files remain the exact authorized correction set; T41's candidate qualification/promotion contract remains unchanged.

**Next route:** Update and independently check the existing sole Phase 24 plan and coordinated route records, commit one checked D-232 boundary as a direct child of `45b62066e88f56bfc5de85b140508e93d0d77674`, then execute only the newly authorized gate correction, resume the five-file T40 qualification once, and proceed to candidate two only after the D-232 seam passes. No user action is needed for routine execution under this bounded scope.

## D-233 — Recover from the orchestrator-interrupted D-232 direct check

| Option | Benefit | Risk / cost | Decision |
|---|---|---|---|
| Preserve the interruption and stop permanently | Honors the literal D-232 no-retry boundary | Leaves T43 blocked even though the frozen gate did not return a failure and the owner directed autonomous self-unblocking | Reject under the owner’s standing authorization |
| Treat the pre-freeze 57/57 or partial frozen run as a pass | Avoids another local run | Misstates frozen-object evidence; neither is a terminal frozen result | Reject |
| Reuse the exact frozen D-232 gate for one complete, explicitly renewed invocation | Adds no implementation or receipt schema, preserves the exact gate object, and obtains the missing terminal result | The renewal must be disclosed and cannot be called a D-232 replay/pass | **Select** |

**Owner direction:** Follow the recommendation and self-unblock without asking for routine approval. This explicitly authorizes one fresh invocation of the same frozen D-232 gate and, only after PASS, its one still-absent `d232-bootstrap.json` write/immediate verification. Preserve the first interruption as incomplete history. No gate source changes, additional direct invocation, D-232 receipt overwrite, candidate/review/matrix/CI/merge reset, or remote action is authorized.

**Outcome:** The complete immutable invocation passed 57/57; the D-232 receipt writer returned `ALLOW` and preserved the D-231 receipt. The D-232 seam remained unused at that point. The user-facing execution record and exact artifact digests are in `24-CONTEXT.md` under D-233.

## D-234 — Correct the D-232 inventory-version selector defect

### Options

| Option | Benefit | Risk / cost | Decision |
|---|---|---|---|
| Keep T43 stopped | Preserves D-232’s exact frozen object and avoids another gate boundary | The required D-231 four-slot candidate inventory cannot pass; the phase remains blocked despite T43’s correct source inventory | Reject under the owner’s standing self-unblock direction |
| Reduce `PROCESSORS=4` or alter the expected inventory to match the broken gate | Avoids touching the frozen validator | Reverses the measured D-231 timeout fix or weakens the inventory contract | Reject |
| Correct only the selector shadowing in a new checked gate revision and add missing contract controls | Restores the intended versioned predicate while retaining D-230 and D-231 inventories | Requires a new boundary, gate receipt, and one new immutable seam | **Select** |

### Cross-role synthesis

| Lens | Adversarial concern | Adopted control |
|---|---|---|
| Security / promotion integrity | A gate that has never accepted the eligible candidate’s exact inventory cannot safely qualify it; loosening processor checks could admit the wrong execution schedule. | Keep D-230 and D-231 maps distinct. Rename the JSON version local, preserve the trusted generation selector, and reject D-231 listings with one or missing reserved slots. |
| Test engineering | The existing 57-control suite tested only the D-230 default branch and therefore missed the production D-231 path. | Add one D-230 positive and D-231 four-slot positive/one-slot or missing-slot negatives before freeze; retain all schema/command/deadline/label controls. |
| Architecture / maintainability | Another receipt framework or dependency would enlarge this trust boundary for a variable-shadowing defect. | Extend the existing standard-library gate and receipt seam; no new package, CTest identity, or workflow. |
| Operations / CI efficiency | Re-running the broad suite or hosted matrix would be expensive and would not diagnose the branch-selection bug. | Use narrow producer/inventory controls before freeze, then one frozen direct check, one new receipt/seam, and the exact existing ten-test inventory. Keep the full protected matrix for the eventual final candidate. |
| Product / release | This correction is promotion plumbing, not new emulator or fixture evidence. | Keep v0.4 claims, releases, D-209 gaps, candidate-two scope, and merge criteria unchanged. |

**Authorization:** The owner explicitly directed autonomous continuation and self-unblocking. This D-234 addendum applies that standing authorization to the one confirmed frozen inventory-predicate defect. It permits a checked documentation boundary directly after frozen D-232 gate `842c109cbc4d4fa2941436801e1dff8cade13c6c`, preserving blob `b3cd3764da5edc327c2cdef3becf9ff0e8c48256`/mode `100644`; one gate-only correction; distinct `d234-bootstrap.json`; one fresh D-234 immutable seam; and resumption of the existing five T40 corrections. D-232’s interruption, direct PASS, bootstrap, seam PASS, and later inventory rejection remain separate immutable history.

No candidate, exact-head review, hosted CI, protected matrix, push, merge, requirement, release, or phase/milestone budget resets. Candidate two, its fresh exact-head code/security reviews, one remaining protected matrix, branch protection, and same-head conditional merge remain unchanged. Do not replay D-232 direct/bootstrap/seam or D-232’s failed inventory predicate. For any later frozen refusal, preserve the exact object/result and use a separately recorded and checked scope before a new revision; never rerun the same immutable object.

## D-234 plan-check resolution

The independent plan checker first blocked on ambiguity about whether an active-scope SUMMARY/UAT record could be written while Task 7 remained deferred. The plan now allows that record only after protected reconciliation, requires `requirements-completed: []`, keeps Task 7 deferred, makes no claim that archived requirements or D-103 passed, and stops if the audit/GSD gates refuse. Independent recheck: **PASS**. No execution, candidate, review, matrix, or release allowance changed.

## D-235 — Bootstrap issuance versus later receipt use

| Option | Description | Selected |
|---|---|---|
| Retry the frozen D-234 object after rewinding the checkout | Reuse D-234's exact gate and transient checkout state | |
| Expand candidate scope to include gate/plan changes | Avoid reapplying source corrections but broaden promotion trust | |
| Separate strict receipt-creation checkout admission from immutable later receipt verification | Preserve bootstrap-time source-state checks and validate the committed candidate through candidate-scope proofs | ✓ |

**Owner's choice:** Follow the recommendation under the standing self-unblock authorization; preserve the D-234 terminal denial and use a separately recorded, independently checked D-235 scope.
**Notes:** The corrected local parser passed an offline proof; fresh PR/run/jobs/protection reads matched. The actual D-234 trusted reconciliation then denied `d234_checkout_head_mismatch` before ledger mutation. The four-row ledger and all remote state remain unchanged. Reuse the existing five source paths after a D-235 gate baseline; do not reset candidate-two's single matrix or any other allowance.

### Cross-role synthesis

- **Security:** Keep source/history/repository/scope receipt pins on every use; enforce exact gate-head and dirty-source state only while issuing a receipt; keep exact-candidate ancestry/path/mode/frozen-gate/clean-checkout checks in candidate qualification.
- **Architecture:** Separate snapshot admission from persistent receipt validity so a committed candidate can consume the receipt it was generated to support.
- **Testing:** Add lifecycle positives and negatives for bootstrap creation, post-commit receipt verification, and candidate rejection; run cheap controls before freezing.
- **Operations:** Never replay D-234 or candidate-one CI. Use one D-235 gate sequence/seam and one local append-only failed-matrix reconciliation after fresh exact GitHub GET proof.
- **Maintainability:** Extend the existing standard-library gate/seam; add no dependency, test identity, workflow context, or candidate path.
- **Product:** Keep every D-209 gap, release byte, protected check, and the no-v0.5 boundary unchanged.

## D-236 — Recover the invocation boundary without replaying D-235

| Option | Description | Selected |
|---|---|---|
| Correct the plan blob argument and replay D-235's frozen writer | Fastest local retry, but contradicts the frozen refusal stop | |
| Stop Phase 24 with D-235's denial | Preserves the stop but gives up the authorized route even though no receipt or remote action occurred | |
| Create a checked D-236 boundary, new gate/receipt/seam, and derive the full invocation tuple from Git objects before frozen execution | Preserves D-235 history while preventing manual digest transcription from reaching a new writer | ✓ |

**Owner's choice:** Follow the recommendation under the standing autonomous self-unblock authorization. D-235 remains spent and is never invoked again.
**Trigger:** The one D-235 direct self-test passed 66 controls. Its one `--write-bootstrap` call was denied before receipt creation because `PHASE24_D235_PLAN_BLOB` was supplied as 41 characters instead of the pinned 40-character value. The preserved denial/correction are `build/phase24/d235-bootstrap-write-denied.json` and `build/phase24/d235-bootstrap-write-denied-correction.json`. No verification, seam, ledger update, remote action, or candidate action followed.

### Cross-role synthesis

- **Security/provenance:** Compute and verify plan/gate rev, parent, tree, mode, blob and content hashes from original Git objects with replacement objects disabled; compare the complete NUL diff and runner fence/hash before execution. Refuse malformed, missing, extra, stale or mismatched fields before reaching the frozen runner.
- **Operations:** The D-236 runner constructs a clean allowlisted child environment from validated object values; no plan/gate digest is typed into the frozen command. D-236 gets a distinct receipt and one direct/bootstrap sequence plus immediate verification and one seam. A frozen D-236 refusal/interruption is preserved without replay.
- **Testing:** Before freeze, send correct and negative tuples through the same preflight against a dummy runner sentinel; all rejected tuples must stop before sentinel/output/receipt creation. Run cheap syntax, identity/scope and focused controls before freezing.
- **Architecture/maintainability:** Reuse the existing standard-library gate, original-object loader pattern, and coverage seam. Add no dependency, CTest identity, workflow, candidate path, or second receipt framework.
- **Product/release:** Preserve all five T46 source changes, existing ten-test qualification, protected checks, accepted D-209 gaps and release bytes. This does not add emulator evidence or change requirement status.
- **CI efficiency:** D-236 is local-only. The later single protected matrix retains all checks and branch protection; measure actual queue, dependency, job/step, package and timeout headroom as recorded in `.planning/context/WORKFLOW.md#cicd-efficiency`.

**Route:** D-236 boundary directly after gate `ae95be8dcbeaf1396ccb86acb8388fe8c442e48d`, preserving blob `a4ec6a7bd6155afb1ddb57ca4c556b5168686d47`/mode `100644`; one gate-only replacement, one independent review, and one D-236 original-object direct/bootstrap with immediate receipt verification. T49 owns no seam. After T49 passes, T48 rebinds the existing coverage adapter and confirms the exact five T46 file bytes, runs the single immutable seam and retained inventory acceptance before committing those five paths post-gate, then T41 resumes the unchanged candidate-two flow. No remote mutation or budget reset is authorized.


**Plan-check convergence (2026-11-21):** The independent checker found that the first draft assigned the same D-236 seam to both T49 and T48 and put a stale D-234 gate ID in the checked-boundary source audit. Keep exactly one seam in T48: after T49 direct/bootstrap, rebind the existing coverage adapter, verify the five pinned T46 bytes, run the seam and retained inventory before committing those five paths post-gate. T49 owns only the new gate's direct/bootstrap sequence. The checked documentation boundary is directly after D-235 gate `ae95be8dcbeaf1396ccb86acb8388fe8c442e48d`; D-236 no-replay and all candidate/review/matrix limits remain unchanged. A second check caught a stale T49 verb instructing the executor to add the runner fence after the boundary; T49 now consumes the existing pinned fence and explicitly leaves the plan unchanged.

## D-237 — Preserve immutable self-test loading and runner status (2026-11-21)

The D-236 terminal report identifies two independent correctness defects: its pin-contract test reads the synthetic immutable module filename, and the runner footer ignores the gate's returned status. The source helper already supports exact registered bytes, while the gate's `_run_self_test()` correctly returns nonzero on test failure. Independent debugger, code-review, and authority audits agree on those causes and the smallest remedies; no frozen object was rerun and no files were changed during those audits.

| Decision point | Selected recommendation | Rejected alternative |
|---|---|---|
| Source bytes during immutable execution | Use `executing_source_bytes()` against the registered module and exact supplied gate bytes; test missing/mismatched registration negatively | Change synthetic `__file__` to a checkout path or add fallback disk reads |
| Runner terminal status | Make the process exit with `derive_and_run()`'s return value and add an explicit D-237 edition marker branch; require both exit 0 and exact D-237 PASS output before accepting direct self-test success | Trust exit 0 alone, which the D-236 failure proved unsound |
| Scope and recovery | Add one D-237 task to the existing sole plan, one new gate-only replacement, distinct receipt and one clean review; T48 owns the one seam | Replay D-236, add another plan, or reset candidate/CI allowances |
| Efficiency and dependencies | Use standard-library isolated controls first; preserve required tests and measure actual CI waits at the protected boundary | Add a dependency, speculative cache/concurrency, or weaken branch protection |

**Authorization:** The owner directed autonomous continuation and self-unblocking without routine approvals. D-237 is a separately recorded scope after D-236's terminal failure. It changes no global review/recovery caps and adds no retry after a frozen D-237 failure.

**Route:** Independently check the updated sole plan; commit a docs-only direct child of D-236 gate `78cacf8119bbe987f97c02245305032bcb85b7a8` preserving blob `45507265d499db9e1cbb3beca38ed7ca7df5db95`/mode `100644`; then execute T50, T48, and retained T41 sequentially. Preserve all earlier failures and accepted gaps.

## D-238 — Align receipt lifecycle tests with post-issuance state (2026-11-21)

**Trigger:** T50 issued and immediately verified the canonical D-237 receipt. T48's single immutable seam then failed two controls (84/86 passed): `test_d237_bootstrap_writer_rejects_missing_derived_handoff` correctly rejected the write but asserted the already-issued D-237 receipt path was absent; `test_d237_predecessor_terminal_evidence_and_receipt_absences_are_preserved` likewise expected D-237 absence instead of preserving D-235/D-236 absence while validating D-237. The terminal output and status are `build/phase24/d237-immutable-seam.txt` (SHA-256 `ffc04d21b3bb8b40133832eb53aeb9342ff4d219b24bd296673ec76e489437cc`) and `build/phase24/d237-immutable-seam.rc` (SHA-256 `4355a46b19d348dc2f57c046f8ef63d4538ebb936000f3c9ee954a27460dd865`).

| Area | Selected decision | Rationale |
|---|---|---|
| Refused writer behavior | Compare exact pre/post receipt presence and bytes; denial must leave a pre-existing receipt unchanged and must not create an absent one. | Proves the no-overwrite contract in both lifecycle states. |
| Historical evidence | Keep D-235/D-236 receipts absent, validate D-237's canonical receipt, and validate D-238 when present while accepting its absence before issuance. | Direct/bootstrap and post-issuance seam run against different legitimate filesystem states. |
| Recovery boundary | Use one separately checked D-238 gate/receipt/direct/bootstrap/seam; preserve D-237's failed seam without replay. | The D-237 scope is terminal, while the user explicitly authorized a distinct recovery. |

**Cross-role synthesis:** Security keeps exact predecessor receipt/digest checks and denies overwrite; test engineering covers before/after issuance and compares bytes rather than existence alone; architecture models absent versus canonical-present receipts; operations retains one frozen invocation/seam and stops on failure; maintainability reuses the standard library and current gate; CI keeps the full protected matrix and existing efficiency policy without running a broad local suite.

**Authorization:** The owner explicitly authorized D-238. It allows one checked planning boundary directly after D-237 gate `aa86363937f9ebc0637795d6bbc2ac1a451f1e13`/blob `a600e781a9fd3787ff5f7f95d943a881081a8102`, one reviewed gate-only successor, a distinct `d238-bootstrap.json`, one direct/bootstrap/immediate-verification sequence and one D-238 seam. No D-237 object is replayed; no candidate, review, matrix, remote, or merge allowance resets.

**Route:** Update and independently check the sole Phase 24 plan, commit the docs-only boundary without `.planning/state.json` or the five pending source paths, then execute D-238 gate recovery, D-238 seam plus exact five-path continuation, and retained T41 sequentially. If any D-238 frozen operation fails or is interrupted, preserve it and stop.
## CTest route identity and D265 stop/continue boundary

| Option | Description | Selected |
|--------|-------------|----------|
| Map `python` to the configured interpreter | Add the missing category-to-identity entry using the already configured, cache-pinned Python identity; preserve the separate `python3` alias policy. | ✓ |
| Remove `python` from the route policy | Remove it from all ten routes and revise the route contract, changing an explicit existing policy. | |
| Add `python` as a PATH alias | Expand executable resolution and the closed PATH policy. | |
| Ignore unmapped route categories | Weaken fail-closed route validation and permit future unmapped labels. | |

**Owner direction:** The owner authorized a new bounded Phase 24 rescope and previously directed the agent to fan out and follow its recommendations.
**Selected recommendation:** Make only the missing mapping and corresponding controls in the existing static source contract. Obtain one independent exact-byte/boundary review before any ODB or test launch. A PASS allows the already authorized T65 route to continue under its existing budgets; a BLOCK ends D265.
**Notes:** The independent source analysis found that the configured Python identity already exists and that the missing dictionary entry alone triggers `KeyError: 'python'`. The wider options would alter route policy or weaken validation without solving an additional demonstrated need. No test, CTest, gate, runner, ODB, CI, or remote operation ran during discussion.

---

## D267-D278 agent discretion addendum

- The precise source expression and in-memory positive/negative controls for mapping the existing `python` label to the configured interpreter identity, while preserving the current route and `python3` behavior.
- Cheap static checks before the independent review, within the existing plan and without adding a recurring CTest identity.

## D267-D278 deferred ideas addendum

None. The discussion stayed within Phase 24's existing qualification scope.


## D267 plan-pin and T66 manifest reconciliation

| Option | Description | Selected |
|--------|-------------|----------|
| Propagate the final plan identity through its exact consumers | Update the D251 gate, adapter, adapter-span helper, preparer, collector and source-control pins in a fresh D267 copy; declare the already-described ignored T66 manifest path. | ✓ |
| Loosen the preparer to accept multiple plan tuples | Preserve a stale identity branch and widen admission without evidence that it is needed. | |
| Revert the plan to older bytes | Discard the D265 route correction and restore an obsolete review boundary. | |

**Owner direction:** The owner authorized the bounded D267 rescope and explicitly answered yes to including only `build/phase24/d251-candidate-two-manifest.json` as an ignored temporary input in T66's declared files.
**Selected recommendation:** Freeze the plan first, propagate its exact SHA/blob/length through the acyclic D251 trust chain, point static controls at the same fresh D267 package, and obtain one independent exact-byte/boundary review before ODB or tests. Keep T67 and the ordered 45-path list exact against D254; keep the embedded runner exact against frozen D265 and the D263-authorized corrected identity; permit only the single T66 `<files>` addition compared with D254. A D267 BLOCK ends this route. No T65, tuple-review, candidate, CI, remote, PR, merge, release or other budget increases.
**Notes:** The existing prose already specifies the temporary input and cleanup, but the T66 task file list omitted it. The append-only evidence log is a distinct output. The local path is ignored by `/build/`; no manifest was created during discussion.

**D254 archive clarification:** Its embedded runner is the pre-D263 17,957-byte version. D267 carries the 19,507-byte corrected runner unchanged from frozen D265; compare T67 and the ordered 45 paths to D254, but compare the current runner to D265 and D263’s authorized identity.

## D268 process-boundary identity correction

| Option | Description | Selected |
|--------|-------------|----------|
| Reconcile both exact boundary pins and refresh the reviewed plan identity chain | In the sole existing 24-02 plan, record D268, bind its new exact plan bytes through required consumers, and update the collector/static-controls SHA pins to the unchanged D265 boundary. Review the complete package before any ODB or test. | ✓ |
| Change only the static-controls SHA | Leaves the collector enforcing D264's stale SHA, so the package remains internally inconsistent. | |
| Weaken or remove the boundary hash check | Reduces source identity assurance without fixing the mismatch. | |

**Owner direction:** The owner authorized a fresh bounded rescope after D267's terminal BLOCK and directed continued emulator development through OpenGSD.
**Selected recommendation:** Keep D263–D267 terminal evidence unchanged. Rebuild the D268 package from frozen D265 in a fresh task-scoped directory, correct only the collector and static-controls boundary SHA plus exact plan-identity pins required by the amended plan, and obtain one independent exact-byte/boundary review before ODB/test activity. Preserve T65 and D259 as unspent, all candidate/CI/remote/PR/merge/release limits, the existing T66 manifest authorization, T67's D254 path list and the unchanged runner.
**Notes:** The process-boundary file remains exactly 78,549 bytes with SHA-256 `d730f4b5d659c3a72c88f8b7e65d7ff8e9e1487af2dd9d2423213c8c7f9f5e66`. The collector checks its own boundary pin; static controls require that pin to equal their boundary pin. Changing only one would still fail closed. D268 receives its own review; D267's terminal BLOCK remains historical.

## D269 static proof compatibility after the D268 pre-ODB refusal

| Option | Description | Selected |
|--------|-------------|----------|
| Reconcile the related D251 static proofs together | Positively prove the existing exact runtime path/kind map and validate D251-specific selector/helper paths without changing production dispatch. Add causal source-mutation negatives and one fresh exact review. | ✓ |
| Remove the D251 path/kind entry | Makes valid D251 promotion fail closed before authentication. | |
| Fix only the first assertion | Leaves the already-identified adapter selector and closed-schema checks incompatible with the real source, causing another predictable pre-ODB refusal. | |
| Loosen or remove source checks | Reduces trust-boundary proof without evidence that the runtime behavior is wrong. | |

**Owner direction:** The owner authorized a bounded rescope and instructed continued Phase 24 development through OpenGSD.
**Selected recommendation:** Keep the production gate and adapter behavior byte-for-byte unchanged. In one fresh D269 copy, reconcile the static controls, D251 gate static contract, and D251 adapter static contract as one source-proof boundary. Assert the unique literal path-kind map and early fail-closed validation; inspect the separate D251 static adapter reader and closed-schema helper closure; scope read-only dispatch checks to the verifier branch. Add causal in-memory negatives for a missing/wrong/duplicate map entry and bypassed/late path validation. Update only the exact source/plan identity chain needed for this plan revision, then obtain one independent exact-byte/boundary review before ODB or test activity.
**Notes:** D268's first T65 pre-ODB check refused at `D251-path-kind-map-not-literal`; no ODB, object write, test, CTest, build, runner, gate, bootstrap, qualification, CI, or remote action ran. T65 and D259 remain unspent. The targeted security review confirms the production map is required and is checked before D251 receipt authentication and promotion actions. The review scope is the reported boundary only, not whole-phase security clearance. No path, dependency, test identity, CTest route, candidate, CI attempt, remote operation, or operation allowance is added.

The planner's source walk found one additional assertion mismatch within this same boundary: the static CLI closure treats any method call named `run` as an action, although the unchanged authenticated D231 semantic reader uses `git.run("diff-tree", ...)` for a read-only source query. The plan must bind the exact `Git.run`/`run_result` implementation and read-only argv at the reachable call site, while keeping arbitrary, indirect, write, remote, and unbounded process calls rejected. This does not change the production gate.

## D270 canonical parse-role proof

| Option | Description | Selected |
|--------|-------------|----------|
| Prove both exact parse calls and their receipt roles | Bind `anchor_raw` / `"successor anchor"` and `old_raw` / `"D240 predecessor receipt"`, with bounded read, authentication, schema, and ordering relations; leave the adapter unchanged. | ✓ |
| Change only the expected count to two | Accepts a second call without proving that it parses the predecessor bytes with the correct role or ordering. | |
| Refactor the adapter to share one parse call site | Changes the implementation being authenticated and obscures the distinct receipt inputs. | |

**Owner direction:** The owner said to continue emulator development through OpenGSD and to work autonomously through blockers without routine prompts. This authorizes a new bounded same-plan scope after D269's terminal BLOCK; it does not authorize further work under D269.
**Selected recommendation:** Make one integrated correction to the D251 verification-only static proof and its in-memory controls, bind exactly the two existing parse calls to their distinct raw variables and labels, and add causal negatives for missing, duplicate, swapped, mislabeled, or misordered calls. Propagate only the plan/source identity pins needed for one independent exact-byte review. A BLOCK ends D270; no static control, ODB, build, test, CTest, or T65 action may run before review PASS.
**Fan-out synthesis:** Both read-only assessments agreed that a count-only change is insufficient. The adapter call sites are necessary and production behavior should remain byte-identical; the new proof must identify each receipt role and preserve the authentication/order boundary. T65 and D259 remain unspent.

## D271 GSD failure-signal metadata exception

| Option | Description | Selected |
|--------|-------------|----------|
| Add only four `<fails_when>` siblings | Satisfy OpenGSD's deterministic failure-direction gate while preserving task actions, command text, files, paths and budgets. | ✓ |
| Keep T66/T67 byte-identical | Leaves four concrete plan-verification blockers unresolved and prevents the D270 plan from advancing. | |

**Owner direction:** The owner approved the recommended metadata-only exception after the independent plan checker confirmed the OpenGSD blockers.
**Selected recommendation:** Add one concrete `<fails_when>` sibling after each of the four affected T65/T66/T67 `<automated>` items. Preserve every existing task action, `<automated>` string/command, file list, task order and T67's exact ordered 45-path list. The only relaxation is those four additive verification elements when comparing the task blocks to D269. No runtime, candidate, test identity, CTest route, operation, resource or remote budget changes.
**Notes:** `verify-command-paths` reported no blockers or warnings. `verify-failure-directions` reported four missing statements; two are in T66/T67 and therefore required an explicit owner decision because D270 had required exact-byte task equality. No source controls, ODB, build, test, CTest or T65 action ran while resolving this planning conflict.

## D272 One-plan scope exception and validate-only dispositions

| Option | Description | Selected |
|--------|-------------|----------|
| Accept a one-plan exception to the 15-file threshold | Keep the existing 24-02 T65/T66/T67 deliverables and the D249 two-plan/no-new-phase cap; record the 36-file exception and keep every execution budget. | ✓ |
| Split or reduce the plan | Requires changing D249's fixed plan/phase boundary or omitting required outputs. | |

**Owner direction:** The owner approved the one-time exception for this existing plan and directed future runs not to pause for equivalent plan-metadata approvals.
**Selected recommendation:** Preserve the 36 actual planned outputs and exact task/file contracts; record an exception only for Phase 24's existing 24-02 plan. Keep the low-confidence 78,000-token estimate visible; its calibrated check reports no over-budget recommendation. Add a specific `[UNVALIDATABLE]` record for T66's live protected merge. T67's shell syntax was safely checked with `bash -n` (exit 0), so record `[VALIDATED: bash -n exit 0]`; the CTest command itself remains unrun and gated by D270 review. No implementation, candidate, CI, remote, phase, milestone, or resource budget changes.
**Notes:** No plan count, phase count, task action, path list, command, output, or runtime behavior is removed. The owner preference is durable in `AGENTS.md`, `.planning/context/WORKFLOW.md`, and lesson CI-058.


## D273 proof-only recovery scope

| Option | Description | Selected |
|--------|-------------|----------|
| One fresh verification-only correction in existing `24-02`, then one exact-byte/boundary review; preserve adapter behavior and make actual source plus causal fixtures pass through one structural proof | Addresses all three D270 findings without changing authentication behavior, adding dependencies, or increasing operation budgets. A new review BLOCK remains terminal. | ✓ |
| Refactor the adapter to fit the checker | Changes production receipt behavior without evidence that the adapter is defective and expands the source/review boundary. | |
| Reduce the proof to a count or source-fragment check | Leaves receipt roles, result bindings, and authentication/order relationships unproven. | |
| Keep Phase 24 halted | Preserves the stop but does not use the newly authorized bounded continuation. | |

**User's choice:** The owner selected all areas and explicitly directed that the synthesized recommendations be followed.
**Notes:** Preserve D270 as terminal history. Correct its gate pin and proof/fixture contract only in a fresh D273 package and the existing `24-02` plan. Require one independent exact-byte/boundary PASS before source controls, ODB/object writes, build, test, CTest, or T65. A subsequent BLOCK ends this scope.

## D273 post-review continuation boundary

| Option | Description | Selected |
|--------|-------------|----------|
| On exact review PASS, run only the approved chain: shared static controls, actual-object preflight, D259's one unused tuple review, then the same T65 operation once if all gates pass | Continues the previously bounded Phase 24 route without increasing or resetting any allowance. | ✓ |
| Stop after review PASS and request another owner decision before static controls or the existing T65 chain | Adds a routine pause after the owner directed autonomous continuation. | |
| Expand or recreate the T65, candidate, CI, remote, PR, or merge budgets | Exceeds the preserved phase and milestone boundaries. | |

**User's choice:** Follow the synthesized recommendation, with each later action still conditional on its existing exact gate. D259 PASS remains required before T65; any failure is terminal and unreplayed.
**Fan-out synthesis:** The security lens prioritized receipt role/order and preserved authentication; the test-design lens recommended semantic AST checks and causal fixtures through one predicate; the workflow lens required one new correction/review boundary and preserved every one-shot limit. All three recommended no new dependency and no adapter refactor.
**Primary research:** D270's immutable review report and preserved package are the controlling local evidence. The [Python 3.14 AST reference](https://docs.python.org/3.14/library/ast.html#ast.unparse) confirms that unparsed output is not guaranteed to reproduce original source text.


## D273 gate identity-contract erratum

**Erratum:** Remove the fixed D270 gate blob literal from the D273 final-package requirement. Preserve it only as D270 historical evidence. In the existing acyclic trust chain, freeze the final plan and all authorized upstream source identities/pins first, derive the final gate blob from exact frozen gate bytes afterward, then bind that computed identity in the existing downstream consumers. A gate blob observed before propagation completes remains intermediate and is not accepted as final. This changed only identity derivation order; source/proof behavior, files, operation/resource/review budgets, and phase/milestone limits stayed unchanged. The one D273 exact-byte/boundary review has now been spent and returned terminal BLOCK. No source, tests, controls, ODB, .planning/state.json, or .git were touched.

## D273 exact-byte/boundary review outcome — terminal BLOCK

The plan recheck passed, then the single independent exact-byte/boundary review blocked the frozen plan/package. The fixtures test a separate predicate from the gate; nested guards can be unreachable while satisfying order checks; and conditional module-level rebindings can bypass the literal pin proof. No control, fixture, script, build, test, CTest, ODB, T65, D259 review, or remote operation ran. This BLOCK is terminal under D273; the owner must authorize a new bounded Phase 24 scope before further work. Full evidence is in `24-02-PLAN-CHECK-FOLLOWUP.md`.

## D274 post-D273 discussion update

**Date:** 2026-11-27
**Areas discussed:** Shared predicate and fixture contract; guard reachability and pin integrity; post-D273 scope and limits.

The owner selected all areas and directed: “discuss all then follow ur recs.” Three read-only follow-up perspectives covered security/adversarial proof, test architecture, and OpenGSD operations/scope. No UI or emulator product behavior decision applies to this static evidence task.

### Shared predicate and fixture contract

| Option | Description | Selected |
|--------|-------------|----------|
| Call the one side-effect-free predicate in the exact pinned gate on the unchanged adapter and each causal mutant; prove the live gate uses and honors this function's result. | Removes the separate-oracle failure found by D273 and keeps tests bound to the real gate implementation. | ✓ |
| Keep a separate reference checker and compare its outcomes with the gate. | Offers some independent comparison, but can drift and does not establish which predicate the gate enforces. | |

**User's choice:** Follow the shared-predicate recommendation. Import the exact pinned gate module only if initialization is safe; otherwise invoke the uniquely identified helper from exact pinned bytes without copying logic. The review must reject test-only/unused helpers, shadow or ambient module loading, discarded or inverted results, fallback predicates, and mutations rejected for an unrelated reason. An independent oracle may supplement expected outcomes but cannot be the gate proof.

### Guard reachability and pin integrity

| Option | Description | Selected |
|--------|-------------|----------|
| Use a closed, fail-closed AST contract with explicit ordered statement lists and scope-aware checks for stores, deletes, global rebinding, and relevant dynamic namespace writes. | Small standard-library proof; deliberately rejects unmodeled syntax and impossible nested guards. | ✓ |
| Add a bounded control-flow and reaching-definition analyzer. | Handles more branches but creates a new security-sensitive partial Python interpreter. | |
| Keep helper-name, call-count, source-fragment, or rendered-AST checks. | Does not prove reachability, parent/guard relationships, or binding identity. | |

**User's choice:** Follow the closed structural contract. Preserve exact receipt roles, labels, results, bounded reads, and authentication/schema ordering. Keep the unchanged source as the positive; make one syntactically valid causal mutant per property, including an unreachable `if False` guard, conditional pin reassignment, deletion, and relevant dynamic rebinding. If the actual unchanged source cannot fit the bounded contract, stop; do not add a custom analyzer under this scope.

### Post-D273 scope and limits

| Option | Description | Selected |
|--------|-------------|----------|
| One fresh verification-only correction and one independent exact-byte/boundary review in the existing `24-02` slot. Preserve D273 and create a separate 14-file package from read-only D269 inputs; keep 36 declared outputs and every existing operation/candidate budget. | Uses the existing active plan slot while keeping all terminal records and one-shot allowances intact. A BLOCK is terminal. | ✓ |
| Proof-only work that stops before T65. | Leaves Phase 24 incomplete and candidate two unused. | |
| Keep Phase 24 stopped. | Preserves all evidence but makes no further progress. | |

**User's choice:** Follow the fresh bounded recovery recommendation. Before replacing active plan bytes, preserve D273's exact reviewed plan in the existing append-only plan-review evidence and leave its `/private/tmp` package untouched. Replace only the D273 temporary paths in the existing 36-output list; retain D272's exception and no new plan. Preserve T65/D259 as their original unspent, single-use allowances. After exact review PASS, run the shared-predicate controls, then actual-object preflight, D259, and T65 in order. Do not run controls or operations before review PASS, retry any terminal outcome, change adapter behavior, add dependencies, or change candidate, CI, remote, PR, merge, release, requirement, or v0.5 scope.

**Fan-out synthesis:** Security and test architecture converge on one gate predicate and a deliberately closed AST language. Operations confirms the route can fit the existing active plan slot only if the new package/output identity is explicit and D272's exact 36-output exception is preserved. A broader analyzer, source/runtime refactor, or expanded budget adds proof and scope risk without evidence of need.

**Primary source:** [Python 3.14 AST documentation](https://docs.python.org/3.14/library/ast.html) states that `ast.walk()` has no specified order; [compound statements](https://docs.python.org/3.14/reference/compound_stmts.html) defines suites as statements controlled by their clause. No dependency is needed.

**Evidence boundary:** No source, control, build, test, CTest, ODB/object, T65, D259, CI, or remote operation ran during this discussion.


## D275 fresh autonomous discussion — 2026-11-29

**Areas selected:** All identified areas, by the owner’s instruction to fan out and auto-decide.

### D274 proof closure and fresh scope

**Decision:** D275 is one fresh, tightly bounded rescope of existing plan 24-02. The owner authorized autonomous continuation through the v0.4 milestone. The normal two review-fix rounds and one gap round remain recorded as spent; this is one explicit D275-only phase-local exception, not a reset. No new plan, output path, dependency, test identity, candidate, CI, remote, PR, merge, release, requirement, phase, or operation budget is created. The D274 and D273 source packages remain untouched; D275 is prepared from read-only D269 inputs in its own temporary directory.

**Options considered:**

| Approach | Security and test effect | Cost / risk | Decision |
|---|---|---|---|
| General alias/data-flow analyzer | Could model more Python alias shapes | Broad, hard to audit, risks becoming an incomplete interpreter | Reject; unsupported complexity for this fixed gate contract |
| Closed standard-library AST contract | Rejects unknown namespace escapes and all extra predicate bindings in relevant lexical scopes; verifies exact reachable call/result/refusal order | Can fail closed on harmless new syntax; must carefully distinguish unrelated nested locals | Select |
| New third-party static-analysis dependency | Offers broader analysis abstractions | Adds dependency and version surface without proving this exact gate contract | Reject |

**Implementation decisions auto-selected:**

- Detect a `globals` alias at the `Name` load, not only a direct `globals()` call. Reject aliasing of the returned namespace and any unmodeled namespace/reflection escape in the protected scopes; allow only exact direct forms required by the pinned source.
- Prove the one gate-owned predicate definition and direct production call, checked result, and fail-closed refusal. Reject local/module/conditional stores, deletes, imports, parameters, nested definitions, and `global`/`nonlocal` bindings that could shadow it. Analyze compound suites for writes separately from direct reachable guard order.
- Use the same extracted side-effect-free gate predicate for the actual adapter AST and every causal mutation. Add single-property negative controls for function aliasing, returned-map aliasing where relevant, conditional helper reassignment, deletion, and unreachable guard. Assert the named property failure; retain an unchanged-source positive and a non-shadowing scope positive.
- Use existing Python standard-library AST support; no dependency or test identity. Package pin/inventory/syntax checks run before long operations; independent exact-byte review PASS is the gate before source controls and all later operations.
- If a complete narrow contract cannot express the unchanged source without broad control-flow analysis or production behavior change, stop with the reason; do not weaken the proof.

**Fan-out:** Security recommended capability-based rejection and scope-aware binding checks. Test architecture recommended causal one-property mutants through the exact extracted predicate and named failure assertions. GSD scope review confirmed the prior caps are spent and the current owner instruction must be recorded as one D275 exception, with all previous limits preserved. No interactive clarification was needed under the owner’s auto-decision instruction.

**Primary references:** [Python AST name contexts](https://docs.python.org/3.13/library/ast.html#ast.Name), [AST global/nonlocal nodes](https://docs.python.org/3.13/library/ast.html#ast.Global), [AST traversal-order contract](https://docs.python.org/3.13/library/ast.html#ast.walk), and [Python globals semantics](https://docs.python.org/3/library/functions.html#globals). These are primary Python documentation; they support the AST and namespace assumptions but do not prove the project gate implementation.

**Next:** finish the bounded 24-02 replan/review/execution route; verify saved Phase 24.1 evidence at the final head without rerunning its one-shot verifier; continue `$gsd-autonomous --from 24` through v0.4 lifecycle.


## D275 plan-check correction — closure and saved-evidence gate (2026-11-29)

The independent plan check found that the active plan must regenerate and self-test Phase 24.1's existing UAT closure from all four saved summaries, and must make final verification conditional on the actual sufficiency of the saved Plan 04 result. The UAT file is already present and already included in T67's immutable 45-path allowlist. Keep the 36 `files_modified` slots unchanged by assigning the existing UAT path to the slot for the byte-identical copied process-boundary file; the boundary remains in the 14-file D275 package with its exact identity. This is a plan-metadata correction only: no new project path, package member, dependency, test, operation, or budget.

The raw Plan 04 outcome file was absent from its temporary location. Do not recreate or replay it. The saved-evidence Phase 24.1 verifier must use the permanent summary and original transcript facts to establish the one-shot result and checkout preservation; if those facts are insufficient, keep the milestone incomplete and stop before the audit/PR/completion sequence.


## D275 Plan 04 transcript evidence recovery (2026-11-29)

The referenced temporary Plan 04 outcome file is absent. A read-only inspection of the original 2026-11-24 Codex execution transcript found the exact JSON bytes in the captured original `cat` output. Decoding the first JSON object in memory and appending its original LF reproduces the recorded post-run SHA-256 `5ad79ee1d1409183e6686835901f09ce0e71c48de9c5e9454e1f7287ef58cb89`. The parsed record shows exit 0, `success_contract_passed: true`, exact equality between expected and parsed 11-field payloads, restored checkout, and matching protected inputs. Its stdout/stderr digests match the same-session hash listing (`7c10b7c37f1aeb8087706689182caf7004fda6b7bf8808a6f5252977754f985f` and the empty-file digest `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`). No temporary file was recreated and Plan 04 was not rerun. Native final-head verification must independently validate these exact transcript facts; otherwise leave Phase 24.1 and the milestone incomplete.

The same original transcript exposes the initial spent-terminal attempt-state JSON and the later verified transition. The initial JSON-plus-LF matches `c3c6fb34ad168350d68bc664259e36913f317266fb33dd2c50ad8dd7e1ddfdec` and binds operation `phase24.1-04-verify-successor`; the logged transition asserts that operation/state and records final verified-state digest `0fee94d516781eb0bf9c23cbf4697a011cbd955d3c184add4ff96053f677abdf`, which matches the later shasum. The final verifier must check these too.

Resolve this proof from the local Codex session store using the 2026-11-24 date partition and the captured original cat/transition/shasum command sequence; exactly one matching record is required. Do not write the session path or UUID into project artifacts.


## D276 bounded correction discussion — 2026-11-29

**Owner direction:** The owner invoked `$gsd-discuss-phase 24`, asked to discuss all relevant areas, and directed that the synthesized recommendations be followed. This opens one fresh D276 correction/review after D275's terminal BLOCK; it does not reopen D275 or reset any generic or operational budget.

### D276 authority and preserved limits

| Option | Description | Selected |
|---|---|---|
| Retry or repair D275 | Would violate its terminal review disposition | |
| One fresh correction in existing 24-02, then one independent exact-byte/boundary review | Preserves D275 as immutable history and uses no new plan, path, dependency, test identity, output slot, or operation | ✓ |
| Stop Phase 24 | Safe, but does not follow the owner's current autonomous continuation direction | |

**Decision:** D276 is one correction and one review. Keep the two-plan cap, 36 output slots, 14-file package, one-review allowance, all T65/D259/candidate/CI/remote/PR/merge/release budgets, the original `.git` boundary, protected state digest, and 24-01 halted status unchanged. Any D276 BLOCK is terminal.

### T67 task and saved-evidence fidelity

| Option | Description | Selected |
|---|---|---|
| Keep the shortened D275 text | Leaves out authenticated Plan 04 recovery details | |
| Restore T67 from the authenticated archived D273 plan, with only inherited D271/D272 metadata/failure-signal exceptions | Preserves exact task intent, ordered 45 paths, and the detailed transcript/UAT recovery procedure | ✓ |
| Rewrite T67 from current understanding | Risks drifting from the authenticated task and inventing recovery steps | |

**Decision:** Restore the complete authenticated task and `fails_when` content; keep its ordered paths unchanged. Do not recreate missing temporary evidence or rerun the single-use verifier.

### Reachable AST guards and guard conditions

| Option | Description | Selected |
|---|---|---|
| Recursive descendant search and source fragments | Can count unreachable nested reads/guards and does not bind condition to refusal | |
| Direct reachable statement-list relationships; check condition and refusal body | Establishes the fixed gate's required order with a small standard-library contract and rejects `if False` | ✓ |
| General control-flow analyzer | Models a wider language subset but adds substantial proof complexity | |

**Decision:** Use direct statement positions for required reads, parse/schema/authentication, and refusal checks. Verify each guard's condition and refusal body. Do not count a descendant under an arbitrary compound statement as executed; fail closed if relevant source shape is unsupported.

### Scope-aware bindings and causal controls

| Option | Description | Selected |
|---|---|---|
| Ignore comprehension bodies or reject every nested write | Misses `NamedExpr` containment or produces false positives for local iteration/lambda scopes | |
| Extend the narrow visitor for comprehension `NamedExpr` scope rules and preserve lambda/function boundaries | Captures the D275 binding gap while keeping the proof auditable | ✓ |
| Add a general data-flow dependency | Covers broader cases at added dependency and maintenance cost | |

**Decision:** Count assignment-expression targets in comprehensions as writes to the containing scope, but do not count comprehension iteration targets as module writes. Keep function/lambda scope boundaries. Run same-predicate, one-property causal controls only after exact review PASS; assert the named failure reason, plus unchanged-source and unrelated-local positive cases.

**Fan-out synthesis:** The Python research perspective supports checking direct suites and PEP 572 target scope. The security perspective favors matching issue IDs, reachable statements, condition-plus-refusal structure, and fail-closed behavior. The phase/scope perspective confirms this is a fresh bounded correction, not a D275 retry or cap reset. Existing standard-library AST machinery is sufficient; no UI/product behavior change or new dependency is warranted.

**Primary sources:** [Python 3.13 AST documentation](https://docs.python.org/3.13/library/ast.html), [Python 3.13 compound statements](https://docs.python.org/3.13/reference/compound_stmts.html), and [PEP 572 scope of the target](https://peps.python.org/pep-0572/#scope-of-the-target).

**Evidence boundary and route:** This discussion ran read-only. No source controls, object preparation, build, test, CTest, T65/D259, CI, or remote operation ran. Next: replan existing 24-02, obtain the one D276 exact-byte/boundary review, and stop on any BLOCK; a PASS opens only the preexisting gated chain.


## D277 bounded discussion — 2026-11-30

**Owner direction:** The owner has persistently authorized autonomous continuation and self-unblocking through the v0.4 milestone, and directed that recommendations be auto-followed. The current D276 terminal result is preserved. This discussion authorizes no D276 retry; it synthesizes one fresh D277 scope-local correction and one review exception in the same 24-02 plan slot.

### D276 terminal finding

The one D276 exact-byte/boundary review returned BLOCK because two valid reorder mutants asserted stale issue names. The anchor fixture expects `anchor_read_statement` while the exact predicate returns `anchor_order`; the predecessor fixture expects `predecessor_read_statement` while the predicate returns `predecessor_auth_guard`. The exact report is appended in `24-02-PLAN-CHECK-FOLLOWUP.md`. No controls, ODB/object preparation, build, test, CTest, T65, Git write, CI, or remote action ran. D276 is terminal.

### Scope, authority, and limits

| Option | Description | Selected |
|---|---|---|
| Continue within D276 | Would violate its terminal review disposition | |
| Fresh D277 correction and one independent exact-byte/boundary review in existing 24-02 | Uses the owner's autonomous/self-unblocking direction; records one explicit review exception because generic review/gap caps are spent; preserves all operational budgets | ✓ |
| Stop v0.4 closeout | Keeps the terminal state but does not follow the owner's continuing milestone direction | |

**Decision:** D277 is one correction plus one exact review, not a generic cap reset. Keep exactly two plans, 36 output slots, 14 package members, no new dependency/test identity/path/output, T65/D259 unspent, all candidate/CI/remote/PR/merge/release limits, protected state/Git boundaries, no-v0.5, and all D-209 dispositions. A D277 BLOCK is terminal.

### Exact causal issue alignment

| Option | Description | Selected |
|---|---|---|
| Change the gate predicate to emit the old fixture labels | Alters the accepted proof behavior solely to satisfy stale assertions | |
| Use prefix matching or generic non-null rejection | Allows an unrelated earlier issue to masquerade as the intended failure | |
| Keep the predicate; assert `anchor_order` and `predecessor_auth_guard` exactly in fresh D269-derived controls | Preserves production proof semantics and causal specificity | ✓ |

**Decision:** Rebuild a fresh 14-file package solely from read-only D269 inputs. Do not inspect or reuse the frozen D276 package. Re-establish the complete D276 proof contract, D273-authenticated T66/T67 bytes and 45 paths, and the plan-level saved Plan 04 transcript/UAT recovery gate. Make only the two issue-expectation corrections and required identities. The independent reviewer must prove each mutation changes only its intended order property and that the complete returned issue is exact.

### Testing and operational sequence

**Decision:** Use a cheap text-only consistency check to ensure the two expected issue strings exist in the exact predicate before package freeze, without executing controls. The one independent exact review comes next and must recheck the full package, pins, D269 boundary, D273 task archive, complete proof coverage, and both causal issues. No controls or operations before PASS. After PASS, the single existing same-predicate control invocation begins with these two cases; only complete PASS opens the existing read-only object preflight, preparation, D259 review, and T65 route.

### Assumption-delta checkpoint

The workflow detector matched phrases about an “additional plan” and “candidate two.” This is workflow multiplicity inside a fixed cap, not a domain identity transition. **Decision:** `no-change`; retain the existing emulator/domain model and do not add a generalized multi-candidate abstraction. This is recorded in D277-05 in `24-CONTEXT.md`.

**Fan-out synthesis:** Scope analysis confirmed D277 is supported by the existing autonomous milestone authorization only as a fresh bounded exception. Security analysis rejects weakening the predicate or assertions. Test-design analysis recommends exact full issue matching and a fresh package because D276 is terminal. Operations confirms all existing resource/remote budgets and sequencing can remain unchanged. No emulator behavior, UI, or dependency decision applies.

**Evidence boundary and next route:** This discussion used only durable D276 report/plan records and other nonterminal planning documents. No frozen D276 package was inspected. No code, control, syntax check, object, build, test, CTest, T65/D259, Git write, CI, or remote action ran. Next: replan existing 24-02 for D277, independently check the plan, then freeze/review the fresh package; stop on any D277 BLOCK.


## D278 bounded discussion — protected-pin binder completeness

**Owner direction:** The owner invoked $gsd-discuss-phase 24, asked to discuss all relevant areas, and directed automatic adoption of the recommendations under the standing v0.4 autonomous self-unblock authorization. This defines D278 as a fresh scope. D277 and its review remain terminal.

### Scope and authority

| Option | Description | Selected |
|---|---|---|
| Reopen or repair D277 | Would violate D277's terminal review disposition | |
| One new correction and one exact-byte/boundary review in existing 24-02 | Preserves D277 while creating a separately bounded D278 exception; no existing limit resets | ✓ |
| Stop after discussion | Leaves the finding unresolved despite the standing autonomous direction | |

**Decision:** D278 is limited to one verification-only correction and one independent review. Preserve the current D277 plan bytes before editing. Keep two plans, 36 output slots, 14 members, six changed/eight identical package members, 45 ordered T67 paths, T65/D259, and every external/resource/branch/release boundary unchanged. A D278 review BLOCK is terminal.

### Binder coverage

| Option | Description | Selected |
|---|---|---|
| Patch only MatchAs, MatchStar, and ExceptHandler | Fixes reported examples but may miss adjacent string-valued capture fields | |
| Use an explicit scope-aware standard-library AST binder inventory, including MatchAs.name, MatchStar.name, MatchMapping.rest, and ExceptHandler.name | Covers the reported paths and related pattern capture while preserving nested-scope distinctions | ✓ |
| Add a generic analyzer or dependency | Broadens language modeling at added complexity and dependency cost | |

**Decision:** Keep the gate-owned predicate and existing proof clauses; extend the narrow AST inventory, audit other module-binding forms against the Python 3.13 schema, and fail closed on relevant unsupported syntax. Preserve existing comprehension NamedExpr scope rules. Do not broaden the claim beyond the existing authenticated checks for global writes or namespace reflection.

### Causal controls and sequencing

| Option | Description | Selected |
|---|---|---|
| Generic rejection or prefix-matched issue assertions | Easy to maintain but can accept unrelated earlier failures | |
| Same-predicate one-property mutants with exact issue IDs plus safe positive cases | Demonstrates each binding path is causal and preserves useful scope distinctions | ✓ |

**Decision:** Include module-level capture/as-capture, star capture, mapping rest capture, and exception target mutants for protected names; unchanged source and safe unrelated/nested-local positives; exact full issue IDs; and fail-closed malformed/unmodeled cases. Run only cheap text checks before freeze. The one exact-byte review must pass before evaluating controls or proceeding to objects, builds, tests, D259, or T65.

**Fan-out synthesis:** Independent AST, security, and operations lenses support the explicit scope-aware AST approach with no dependency. The official Python AST schema confirms the string fields; PEP 634 confirms the binding semantics. Existing tracked gate and test code provide a direct AST/source-mutant pattern. The recommendation avoids both an incomplete three-node patch and an unnecessarily general analyzer.

**Primary sources:** [Python 3.13 AST](https://docs.python.org/3.13/library/ast.html), [compound statements](https://docs.python.org/3.13/reference/compound_stmts.html), [PEP 634](https://peps.python.org/pep-0634/), [PEP 572](https://peps.python.org/pep-0572/#scope-of-the-target), and [CPython 3.13 AST schema](https://github.com/python/cpython/blob/3.13/Parser/Python.asdl).

**Evidence boundary:** No frozen terminal package was inspected. No controls, syntax checks, builds, tests, CTests, object preparation, T65/D259, Git writes, CI, or remote actions ran during D278 discussion.


## D279 scope and authority

| Option | Description | Selected |
|---|---|---|
| Fresh D279-only correction and one independent package review in existing `24-02` | Preserves the D278 terminal verdict and uses a scope-local review exception without resetting operation or milestone limits | ✓ |
| Leave Phase 24 stopped after D278 | Preserves limits but declines the owner's fresh discussion and continuing autonomous direction | |

**Owner's choice:** Follow the bounded recommendation under the standing instruction to discuss all relevant angles and automatically follow the synthesized recommendation.
**Notes:** D278 is terminal. This does not repair, retry, or re-review its frozen package. One D279 review BLOCK/refusal is terminal. The fresh D279 package path replaces existing package path entries in the same 36 output slots; no slot or tracked path is added.

## D269-derived package inventory

| Option | Description | Selected |
|---|---|---|
| Reconstruct the exact six planned changes from D269, preserve eight identical members, and check the manifest before freeze | Keeps the plan's explicit inventory and catches an incomplete package before the sole review | ✓ |
| Relax the six/eight contract to accept the observed one/thirteen inventory | Avoids reconstructing the coupled files but changes the already approved boundary without evidence that the proof contract is complete | |

**Owner's choice:** Follow the exact six/eight recommendation.
**Notes:** The six members are `d263-prepare-private-odb.py`, `d263-proposed-adapter-span.py`, `d263-proposed-adapter.py`, `d263-proposed-gate.py`, `d263-static-source-controls.py`, and `t65-outer-collector-d263.py`. Use only the permitted read-only D269 baseline; do not access the D277 or D278 frozen packages. Add no dependency, test identity, package member, tracked path, plan, or output slot.

## Review and operation sequencing

| Option | Description | Selected |
|---|---|---|
| Read-only plan, pin, and inventory checks before freezing and submitting the candidate to the one review | Prevents spending the review on an avoidable inventory mismatch while keeping semantic proof behind the independent review | ✓ |
| Submit the candidate directly to review | Saves local checks but risks another terminal BLOCK on package identity before proof review | |

**Owner's choice:** Follow the read-only pre-freeze check recommendation.
**Notes:** Native plan check first. Before review, only read-only byte/mode/digest/manifest/member/pin/source-data checks and text-only expected-issue consistency are allowed. No package imports, predicate evaluation, fixtures or controls, syntax probe, ODB/object action, build, test, CTest, D259 review, or T65 action before review PASS. After PASS, the existing once-only controls and gated preflight/preparation/D259/T65 sequence remains unchanged. No fresh external research was needed for a local package-count mismatch; inherited Python AST semantics remain linked in the Phase 24 context.

## Claude's Discretion

- Keep the D279 discussion within the existing 24-02 plan and output-slot boundaries; no emulator product, UI, or graphics scope applies.
- Use the standard-library/read-only inventory approach and existing AST/source-inspection patterns; do not add dependencies or abstractions.

## Deferred Ideas

None. The discussion stayed within Phase 24's evidence and verification scope.

## D280 route after the D279 terminal BLOCK

| Option | Description | Selected |
|---|---|---|
| Edit or retry the frozen D279 package | Would reuse a candidate whose independent review found source-proof defects | |
| Stop Phase 24 | Preserves limits but leaves the verified security proof gap unresolved despite the owner's autonomous continuation instruction | |
| Use one fresh correction in existing `24-02`, followed by one independent exact-byte/boundary review | Preserves D279 as terminal history and bounds recovery to the existing plan and output slots | ✓ |

**Owner's choice:** Follow the bounded recommendation automatically under the existing instruction to self-unblock and complete the remaining v0.4 milestone.
**Notes:** This is a new D280 scope, not a D279 retry. No phase, plan, package, output path, dependency, test identity, candidate, CI/matrix, remote, PR, merge, release, or resource allowance is added. T65 and D259 retain their original unspent single-use limits.

## D280 security proof scope

| Option | Description | Selected |
|---|---|---|
| Patch only the three latest D279 findings | Smaller source delta but risks retaining the earlier protected-pin binder bypass | |
| Close the three D279 findings and re-establish the D277 binder proof in one D280 candidate | Covers the full demonstrated failure set against one gate-owned predicate and preserves standard-library scope | ✓ |
| Replace the AST contract with regexes or a generic analyzer dependency | Changes the trust model, adds fragility or dependency surface | |

**Owner's choice:** Follow the complete, standard-library proof recommendation.
**Notes:** Cover `MatchAs.name`, `MatchStar.name`, `MatchMapping.rest`, `ExceptHandler.name`, existing Name Store/Del and scope rules; all 13 wrapped Git reads; node-type-safe `.value` access; and `match_case.guard`. Use positive and causal-negative controls for each property after review PASS. Production adapter/runtime behavior stays unchanged.

## D280 checks and downstream gate ordering

| Option | Description | Selected |
|---|---|---|
| Run only read-only plan, inventory, pin, and text-consistency checks before freeze/review; controls follow only after review PASS | Finds cheap identity errors without executing unreviewed source or crossing the safety boundary | ✓ |
| Run code controls or syntax probes before review | Gives earlier executable feedback but spends operations on an unreviewed candidate and violates the phase boundary | |

**Owner's choice:** Follow the review-first gate with cheap read-only consistency checks.
**Notes:** A D280 review BLOCK/refusal is terminal. Only PASS permits the existing same-predicate controls once, then the unchanged preflight/preparation/D259/T65 sequence. Phase 24.1 Plan 04's passed verifier is not rerun.

## the agent's Discretion

- No product, UI, or graphics decisions apply; published emulator behavior and claims stay unchanged.
- Prefer direct standard-library code over dependencies and generic abstractions.

## Deferred Ideas

None. The discussion stayed within the existing Phase 24 evidence and verification boundary.

## D281 — Fresh Phase 24 correction and PR #155 timeout

### Phase 24 namespace correction

| Option | Benefit | Cost / risk | Decision |
|---|---|---|---|
| Add only `bytes`, `float`, `bool`, and `__build_class__` to the closed static-control builtin namespace | Directly supports the pinned predicate's observed constructors and class definition while keeping the namespace narrow | The reviewer must inspect the exact class body and ensure it only walks parsed AST nodes | Select |
| Replace `_BindingAudit` with function-only traversal | Avoids exposing class construction | Broadens the AST implementation and scope-control surface | Reject |
| Expose the full builtins mapping | Avoids future missing-name failures | Unnecessarily broadens execution and does not improve the pinned-source trust model | Reject |

**Owner's choice:** Follow the minimum closed-namespace correction and one fresh independent exact-byte/boundary review.
**Notes:** D280 and its package remain terminal and immutable. Rebuild only from permitted D269 inputs in the existing 24-02 plan slot; preserve the 14-member/six-change/eight-identical package, 36 output slots, 45 ordered T67 paths, and all budgets. The exact review precedes any package execution or controls. Python's official 3.13 builtins documentation warns that restricting `__builtins__` does not sandbox arbitrary `exec`; treat this map as an execution constraint and rely on pinned source, exact review, and same-predicate controls for the trust boundary.

### PR #155 Windows planning-hygiene timeout

| Option | Benefit | Cost / risk | Decision |
|---|---|---|---|
| Raise only `planning_hygiene_controls` from 30 to the existing 60-second CTest base budget | Matches other planning checks and the project's per-test ceiling without changing test coverage or serial ordering | Adds at most 30 seconds to this one test's bound | Select |
| Optimize/remove controls or lower the control-count floor | Could reduce runtime | Weakens the existing control coverage | Reject |
| Re-run the same 30-second matrix | No source or timeout change | Repeats a timeout at the exact prior head | Reject |

**Owner's choice:** Make the one timeout correction on PR #155, run the cheap timeout-budget check and its self-test, then spend exactly one new exact-head matrix. Keep `RUN_SERIAL TRUE` and the control-count floor. Do not update PR metadata or merge before all new same-head checks and reviews pass.

**Evidence and separation:** The previous exact-head Actions run shows the Windows job reached test 1,803/1,806 before `planning_hygiene_controls` timed out at 30.01 seconds; all earlier tests passed. Three package-smoke jobs stopped at required-CI dependency checks, so they establish no package result. D281's Phase 24 candidate/review scope and this separate PR matrix do not reset each other's limits. No frozen package was accessed and no source test or remote write ran during this discussion.

## D282 — Stop D281 and return to the D-209 v0.4 closeout

The owner authorized source forensics and directed a rescope if the original D269 bytes could not be recovered. The local forensic report records why exact-byte recovery was unavailable; it is not part of the public closeout.

| Option | Benefit | Cost / risk | Decision |
|---|---|---|---|
| Wait for the owner to restore the original 14 files at the plan-approved temp path | Would preserve the existing D281 plan unchanged | The authorized D269 path and upstream D268/D265/D264/D263 source paths are absent; it leaves the milestone route idle | Reject for the current route |
| Replay Codex patch history and fill gaps from the hash manifest | Reuses available history | D269 depends on D268 and D265, whose builder copied D263; retained transcripts are not a complete source snapshot and hashes cannot reconstruct content | Reject |
| Reuse a later frozen D277-D280 package | Could supply descendant source bytes | Violates the explicit frozen-package boundary and would not be the original D269 bytes | Reject |
| Terminate D281 and return v0.4 to D-209's existing administrative closeout | Preserves the release, accepted gap dispositions, and all remaining operation limits | Phase 24 remains incomplete and the qualification gap remains disclosed | Select |

The exact D269 source is unrecoverable from the authorized, retained sources. The recorded cleanup targeted D267, not the D263-D269 source chain, so the specific deletion cause is unknown; keeping the only known authoritative package in `/private/tmp` was still an avoidable durability failure. The Game Boy emulator source remains tracked; the missing data is the Phase 24 evidence package.

No D281 package, controls, review, T65 action, D259 review, CI, or remote action ran. T65 and D259 remain unspent. Preserve FIXT-01 Pending, all D-209 gaps, the unreplayed Acid2 result, Task 7, D-103, Phase 24.1 Plan 04's terminal result, the v0.4 release/archive, and no-v0.5. No further GSD command is due unless exact D269 source arrives through a durable approved location under a new scope.

## 2026-12-02 — D-283 bounded rescope

The owner directed us to cut losses on unavailable D269 bytes, replan, and complete the remaining v0.4 milestone closeout. Independent rescope analysis and verification review recommend reusing the existing 24-02 plan slot for a source-independent administrative reconciliation. The plan must retain D-209's accepted gaps and all historical stop evidence; it must not claim qualification, recreate the package from partial transcript fragments, or replay the Phase 24.1 one-shot.

The existing v0.4 release and canonical archive are already recorded. A second native milestone archive would overwrite pinned archive bytes, so the supported route is to complete the active closeout records and reconcile the approved docs-only result through the protected PR path, leaving the original archive intact. No new runtime dependency or product code is needed.

## 2026-12-02 — D-284 execution adjustment

The D283 formal verifier's only open item was the downstream protected-main merge, while the plan required that verifier to pass before the PR could be opened. That circular order cannot converge. The recommendation is to make formal verification certify the six administrative truths only and reserve the PR, required checks, same-head review, merge, and clean-main proof for Task 3. No qualification, requirement, release, source, or resource boundary changes.

The bounded plan review found a file-ownership mismatch; the unchanged path was removed and the halted 24-01 summary was explicitly declared. Native plan structure and a deterministic ownership check are the remaining internal plan checks. The review cap is exhausted, so the route does not start another plan-review cycle. The protected PR retains its full independent review and CI gates.

## 2026-12-02 — D-285 lifecycle scope correction

Independent runtime and adversarial planning reviews converge on one bounded continuation: permit the current identity-checked GSD runtime to record the existing Phase 24 lifecycle transition in ROADMAP.md, STATE.md, and local generated state.json, while preserving D-209 archive/requirement bytes, all accepted gaps, and disabled auto-advance/pruning. No emulator/source action or native milestone archive is needed. The current `gsd_run` is 1.24.0; the prior 1.23 projection is historical. The scratch projection omitted existing audit files, so its “missing” warnings were not reliable; the live `24-VALIDATION.md` has since been updated to `validated` with the D-285 audit recorded, and `24-SECURITY.md` is verified with zero threats. The fresh 1.24 projection remains pending. The local state.json is not on remote main and remains outside the docs-only PR. The review cap remains closed; run structural and ownership checks only. This is the recommended execution of the owner's explicit cut-loss/rescope/autonomous instruction.

### D-286 evidence correction — 2026-12-02

Exact live-main readback at `73bdc6f0869fe90ff61091d00567c325ebc58717` shows `.planning/state.json` is tracked as blob `2695d2f249a5d0aa2bfa5b8f1818a76599552d66`; it records Phase 24 as `in_progress`. The prior sentence claiming the path was absent was wrong. D-286 therefore adds the exact projected/real D-285 state output as the sole extra Task 3 allowlist path so the protected planning state stays consistent. No other path, phase, plan, requirement, operation, or resource allowance changes. Continue with structural/path ownership checks only; the plan-review cap remains closed.
