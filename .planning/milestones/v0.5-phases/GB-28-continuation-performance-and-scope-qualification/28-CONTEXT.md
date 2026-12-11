# Phase 28: Continuation, Performance, and Scope Qualification - Context

**Gathered:** 2026-12-08 (D-333 bounded recovery scope)
**Status:** Updated under D-334–D-336; final plan review passed and the existing 28-06 slot is ready for execution

<domain>
## Phase Boundary

Qualify the completed DMG fetch/window/object pipeline at the final v0.5 head. Prove public save/load continuation at the required in-flight cuts, protect the existing CGB-native and DMG-compatibility paths with focused software regression evidence, retain the legacy deterministic cost gate while adding a separately reported PPU-heavy measurement, and publish source-bound support wording that states the actual results and limits. This phase does not reopen the external ROM corpus, change the v0.4 dispositions, rewrite CGB mode-3 timing, or qualify physical hardware or broad game compatibility.

</domain>

<decisions>
## Implementation Decisions

### Continuation and native state
- **D-01:** Preserve the adopted native-state format/behavior tokens at 2/2, the existing exact-base compatibility disposition, strict rejection before body application, and unchanged battery persistence. Do not add another state-format transition or migration without a newly demonstrated wire change.
- **D-02:** Reuse the current 222-descriptor ledger, transactional loader, fork harness, field witnesses, and omission/mutation controls. The compatibility break and broad field census are already implemented; Phase 28 closes identified qualification gaps rather than redoing them.
- **D-03:** Bind the PPU-07 proof to the four named categories: background fetch, FIFO push, DMG window restart, and object fetch. Add an explicit DMG window-restart save/load witness because current window-history and later fetch cuts do not establish that transition itself. Compare the restored branch with uninterrupted continuation through future pixels and timing.
- **D-04:** Preserve the origin of each cut. Label guest-reached cuts separately from CRC-valid states seeded through the public loader; a seeded state can prove accepted-state continuation, but it does not prove that a guest naturally reached that boundary. Keep hostile CRC-valid semantic and omitted-field negatives, and verify rejection leaves the receiving instance unchanged.

### CGB regression boundary
- **D-05:** Keep CGB-native and DMG-on-CGB compatibility execution on the existing CGB transfer/render paths. Do not modify CGB timing. Cover the shared mode/STAT/HBlank/bus boundary with an immutable pre-change software snapshot, and exercise existing color, palette, priority, partition/HDMA, frame, and state controls for both relevant execution modes and speeds where applicable.
- **D-06:** Record the exact immutable baseline revision and observed fields before making the comparison. Report this as software regression evidence only; it is not a CGB hardware-timing claim.

### Cost evidence
- **D-07:** Preserve the existing Cachegrind limit, all three workload identities, output/work pins, paired base/head procedure, and evaluator unchanged. A separate PPU-heavy measurement supplements that gate and does not add a new pass/fail ratio.
- **D-08:** Use one fixed original project-owned DMG scene with active background, window, and object output. Freeze its generator/ROM identity, boot/profile/mode, finite work budget, and independent expected pixels/timing before measurement. Reject blank, early-stop, LCD-disabled, changed-output, or otherwise vacuous runs before accepting an Ir receipt.
- **D-09:** Record the exact build/compiler/flags, executable and workload identities, host and Valgrind versions, requested and consumed emulated work, completed frames, pixel and timing digests, Cachegrind command/boundary, raw Ir files, repeated counts, and variation. Run real Ir measurement through the existing Linux CI Valgrind route; do not infer host real-time speed from Ir.

### Support claims and final verification
- **D-10:** Keep Phase 25's external corpus result historical and unchanged: four required Mooneye cases executed, zero passed, with their actual failure outcomes; preserve the five excluded Mealybug cases and their reasons. Do not rerun those ROMs or describe a final-head corpus outcome that was not observed.
- **D-11:** Add a source-bound Phase 28 qualification report and connect it to the current support documentation and its automated checker. Distinguish historical corpus results, project-owned expectations, current software controls, CGB regression comparisons, and cost measurements. Correct the stale wording in `docs/ppu-corpus.md` that presents the Phase 25 run as the current implementation's result.
- **D-12:** Preserve every accepted v0.4 gap, the unreplayed failed Acid2 comparison and its unproven cause, released/archive bytes, and all explicit hardware/gameplay limitations. Do not infer hardware equivalence, broad compatibility, or CGB mode-3 behavior from software controls.

### Verification and owner involvement
- **D-13:** Every new deliverable gets an automated positive check and a meaningful negative control. Use focused checks during implementation and reserve the full integrated suite for the exact Phase 28 final head, with the existing 600-second process limit. Do not use prior phase runs as final-head evidence.
- **D-14:** No owner gameplay, image-reading, or physical-hardware action is planned. Source, rights, provenance, and test investigations are handled by the engineering team. Ask the owner for a hands-on observation only if a real perceptual or hardware requirement cannot be answered through available software evidence.
- **D-15:** Stay within the roadmap's Phase 28 plan cap of eight, including its reserved gap slot. No new phase, fixture, dependency, external test, or CGB timing rewrite is added.

### Owner-authorized recovery cycle
- **D-16:** The owner authorized one bounded recovery cycle after the first hosted qualification failed. Continue within the existing incomplete Plan 28-06 slot; do not add a plan or phase. Repair the observed state-fork fixture/verifier mismatch, isolate the `ppu_fetch_high_address` omission-control failure with one focused Linux reproduction and bounded child-output diagnostics, add only the exact Phase 28 source pin to the PPU boundary checker, and separate Valgrind's own log from the probe's stderr. Retain a distinct failure-diagnostics artifact even when CTest or inventory fails, while keeping the successful qualification artifact and final receipt gated on a fully passing run.
- **D-17:** After one implementation/review/fix round and its focused checks, update the source-bound Phase 28 report and make exactly one new hosted qualification attempt at the reviewed exact head. Create a fresh local artifact-encryption keypair for this attempt: publish only its certificate in the workflow, keep the private key ignored at mode 0600 in a mode 0700 task-owned directory, verify the pair before push, and remove only that key after evidence capture/decryption. Keep the native Linux job at 60 minutes, `perf-gate` at 40 minutes, and the Cachegrind process at 600 seconds. Do not replay the failed local suite, run local Cachegrind, rerun the four historical ROM cases, or retry the new hosted attempt. If it fails, retain evidence and stop for a new owner decision.
- **D-18:** The new qualification must still pass the full unfiltered suite and real cost gates. Failure diagnostics are not a qualification receipt and cannot satisfy PPU-07–PPU-10. If qualification passes, continue independent receipt verification and the already-required protected PR review/check/merge gates. Preserve corpus history, v0.4 dispositions, hardware/gameplay limits, and both disabled automatic-advance settings.
- **D-19:** After the D-310 focused command stopped before invoking the mutant because its pinned cached image lacked CMake, the owner approved a narrow runner correction. For that one focused historical reproduction only, use the already-cached Linux AMD64 image `libfuturo-phase7-toolchain:20261121221028-45707` pinned by image ID `sha256:41af4faa1fb80ece04cf401bb607c70b906f75b1bed2e04035ef57d1b7d46d91` (CMake 3.28.3 and GCC 13.3.0). Keep `--pull never`, `--network none`, the same source/case/budget/output bounds, and no package installation. This local diagnostic image does not change the hosted qualification runner or any suite, Cachegrind, review, or phase limit. The earlier setup attempt produced no mutant observation; exactly one actual invocation remains authorized.
- **D-313:** D-312's isolated hosted run passed but did not explain the prior rejection. The owner authorized one additional same-source diagnostic under the original four-worker CTest schedule, selecting only `state_fetch_omission_controls`, `phase23_docs_controls_shard_01`, and `state_fork_inventory_controls`, plus the omission test's required `state_fetch_forks` fixture. Retain exact child streams/status and CTest log. Keep the 15-minute `ubuntu-22.04` cap, one workflow attempt, no full suite/perf/Cachegrind/qualification retry, and delete the exact isolated branch after artifact verification. If it establishes a cause, use only the remaining D-310 correction/review/qualification allowances; otherwise stop.
- **D-313 outcome:** The exact four-worker overlap ran once and passed all four selected/required tests. The expected mutant discrepancy and continuation were present in separate streams, but the historical rejection did not recur; no cause was established. Preserve the stop before candidate or qualification. Exact run and artifact evidence are in [28-06-STOP.md](28-06-STOP.md) and `build/phase28/qualification-recovery/d313/`.
- **D-314:** The owner approved following the bounded recovery recommendation. Amend only Plan 28-06 and use its single correction/review round for failure causes already supported by retained evidence: remove the vacuous `ppu_fifo` scalar witness requirement while retaining the real boundary and array-omission controls; add the exact Phase 28 core pin to the immutable PPU boundary checker; and separate Valgrind's own Cachegrind output from `measure_ppu` stderr while retaining the profiler log. Keep `ppu_fetch_high_address` acceptance/invariant unchanged and do not run another diagnostic. D-313 passed the exact same four-worker overlap with the expected discrepancy/continuation behavior; retain this as a no-change disposition without claiming the historical cause is known. The one qualification attempt is conditional on directly correcting every other recorded failure group. If any other group lacks support, stop before key creation, candidate push, full CI, perf, or Cachegrind; preserve all PPU requirements as pending.
- **D-20 (central D-316):** D-315 spent D-310's sole qualification attempt and recorded that the failed run had no jobs, artifacts, or accessible run log. The owner authorized one new bounded recovery sequence in the existing Plan 28-06 slot: first run exactly one isolated, push-only Actions record preflight workflow on a dedicated branch that cannot trigger the normal `ci.yml`, with a 15-minute job cap and no emulator tests, CTest, or Cachegrind. Continue only if authenticated readbacks prove the exact preflight run has a job record, accessible logs, and its expected artifact. If any record or readback is missing, ambiguous, or failed, preserve the evidence and stop before qualification. After a successful preflight, allow exactly one new full exact-head qualification attempt through the existing native and performance lanes, retaining the 60-minute native job, 40-minute performance job, 600-second Cachegrind process, and all existing per-test limits. No other diagnostic or retry is authorized. An incomplete/failed/indeterminate qualification or unavailable evidence leaves PPU-07–PPU-10 pending and produces no PR. Only after a passing exact-head receipt and independent verification may the already-required protected PR review, checks, and merge proceed. Preserve D-313's no-change disposition for the omission invariant, all prior evidence and v0.4 limits, and both disabled auto-advance flags.
- **D-317 — One bounded correction after D-316:** The owner approved one third and final review-fix round in Phase 28, beyond the two normal rounds already used by D-314 and D-316. Fix only the exact bare-workflow-path matcher while retaining independent run/workflow ID, path, event, branch/ref, SHA, job, log, and artifact checks; correct the invalid CI step-name YAML and add a dependency-free parser guard with positive and negative controls wired into CTest and the expected-test inventory. Do not add a phase or plan; replan only the existing 28-06 slot. After focused checks, one independent review and one follow-up, refresh the source-bound report and run exactly one fresh 15-minute-capped, push-only, no-test preflight. If every authenticated exact-run/workflow/job/log/artifact readback passes for the same immutable candidate, make exactly one full exact-head qualification attempt under D-317's unchanged 60-minute native, 40-minute performance, 600-second Cachegrind, and per-test limits. Any failed or ambiguous gate is terminal; no retry, extra diagnostic, or PR after failed qualification. A new/out-of-scope review finding or unresolved finding at the follow-up stops the phase for a new owner decision. Keep PPU-07–PPU-10 Pending until the exact-head receipt and protected PR gates pass.
- **D-318 — Fresh diagnostics recipient:** The prior private key was deleted after the terminal qualification attempt. In the same Plan 28-06 slot, create a fresh ignored RSA keypair and update only the two matching public-certificate declarations in `ci.yml`; preserve CMS encryption behavior. Refresh the source report and run one final independent review of the exact key-bound candidate. This does not create another fix round; any finding stops before push. Preserve the current local model-profile change without staging it, and keep all attempt caps and pending requirements unchanged.
### the agent's Discretion
- Organize the bounded work into plans and choose exact CTest names and implementation seams that follow the existing project patterns.
- Select the precise pre-change commit from repository history and bind it immutably before generating CGB comparison expectations.
- Choose the smallest existing project-owned guest fixture/generator that can provide the fixed non-vacuous PPU cost workload and independent output checks.
- Decide whether the missing window-restart cut can be added to an existing fork fixture or needs a narrowly scoped fixture row, while preserving its evidence origin and the phase cap.

- **D-333 — One bounded recovery cycle after the D-332 qualification failure:** Continue only in the existing Plan 28-06 slot; add no plan or phase. Inspect only retained evidence for the failed performance and native Linux gates. Correct only the evidence-proven stale `tests/expected-tests.txt` source pin in `tests/data/ppu-cost-workload.json`; preserve the unrelated native inventory/CTest contract because its detailed diagnostic archive was unavailable. Prepare one fresh diagnostics key/certificate and report-bound candidate, run focused checks and one inline exact-head no-fix review, then make one leased preflight-ref update and exactly one 15-minute no-test dispatch/readback for that SHA. Only a complete authenticated preflight pass permits exactly one qualification rerun at the same SHA under the existing 60-minute native, 40-minute performance, 600-second Cachegrind, and per-test caps. Any failed, missing, or ambiguous gate is terminal for this cycle. If qualification passes, continue through exact-receipt verification and the existing protected product PR/check/merge gates; otherwise do not open a product PR or change PPU status. Keep all requirements Pending until their evidence and protected handoff pass.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Scope, requirements, and adopted decisions
- `.planning/ROADMAP.md` §Planning and Approval Boundary and §Phase 28 — goal, success criteria, plan cap, final-head and milestone boundaries.
- `.planning/REQUIREMENTS.md` — exact PPU-07 through PPU-10 requirements and out-of-scope limits.
- `.planning/context/DECISIONS.md` D-297 — exact four-case/five-exclusion corpus, authorized v0.5 scope, and preserved v0.4 limits.
- `.planning/context/DECISIONS.md` D-298 — adopted 1/1-to-2/2 native-state break and strict old-state rejection.
- `.planning/context/DECISIONS.md` D-308 — final Phase 27 requirement disposition and declared DMG software boundary.
- `.planning/context/DECISIONS.md` D-311 — approved cached CMake-equipped runner for the one focused reproduction; no qualification-lane or resource-cap change.
- `.planning/context/DECISIONS.md` D-312 and D-313 — isolated diagnosis followed by one approved four-worker overlap reproduction; both are separate from the one D-310 recovery qualification attempt.
- `.planning/STATE.md` §Preserved Limits and §Owner Handoff — retained v0.4 gaps, current phase, and no-hardware/no-gameplay boundary.
- `AGENTS.md` — test/resource limits, immutable evidence, protected merge, state and milestone workflow requirements.

### Phase 28 research and final Phase 27 evidence
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-RESEARCH.md` — reconciled field census, continuation gaps, CGB boundary, legacy and supplemental performance evidence, and support wording.
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-STOP.md` — exact hosted failures, retained evidence, and D-332/D-333 recovery boundaries.
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md` — existing Plan 28-06 slot revised under D-333.
- `.planning/context/DECISIONS.md` D-315 and D-316 — spent-attempt stop and the newly owner-approved, one-preflight/one-qualification recovery sequence.
- `.planning/context/DECISIONS.md` D-332 and D-333 — exact path-guard candidate outcome and the newly authorized one-cycle recovery boundary.
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-07-SUMMARY.md` — earlier gap repair and focused evidence; not a substitute for the newly authorized recovery.
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-PATTERNS.md` — closest source/test/report patterns and missing seams.
- `.planning/phases/GB-27-window-and-object-timing/27-VERIFICATION.md` — final Phase 27 goal verification and current requirement status.
- `.planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md` — DMG-only implementation boundary, evidence rules, and state contract carried into this phase.
- `.planning/phases/GB-27-window-and-object-timing/27-EVIDENCE.md` — exact source-bound Phase 27 evidence and support exclusions.
- `.planning/phases/GB-27-window-and-object-timing/27-06-SUMMARY.md` — existing public continuation/fork work and its evidence origin.

### State and continuation implementation
- `src/core/gabbaboy.c` — PPU dispatch, live in-flight fields, descriptor ledger, relational validation, and validate-before-apply loader.
- `docs/state-format.md` — current 2/2 state contract and 222-descriptor size census.
- `tests/test_state_fork.c`, `tests/data/state-forks.json`, `tests/scripts/verify-state-forks.py` — public save/load continuation, witnessed cuts, origin labels, field omission controls, and immutable inventory checks.
- `tests/test_state_codec.c`, `tests/scripts/verify-state-contract.py`, `tests/scripts/verify-state-pins.py` — semantic rejection, state field census, compatibility pins, and transactional behavior.

### CGB, cost, and support-report patterns
- `tests/test_cgb_hdma_partition.c`, `tests/test_cgb_speed_fixture.c`, `tests/test_cgb_colour.c`, and `tests/test_cgb_colour_internal.c` — existing CGB output, speed, HDMA, partition, and state controls.
- `tests/measure_core.c`, `tests/scripts/run-perf-gate.sh`, `tests/scripts/verify-perf-gate.py`, and `tests/baseline/perf-gate-v1.txt` — existing deterministic cost workloads, immutable policy, and receipt evaluation.
- `.github/workflows/ci.yml` — existing Linux Valgrind/performance route and encrypted job-failure diagnostics, which run only after the native job starts and cannot capture a run that produces no jobs.
- `tests/scripts/verify-ppu-fixtures.py`, `tests/scripts/verify-support-ledger.py`, `docs/ppu-corpus.md`, and `docs/support/unreleased.md` — corpus evidence, support claims, and managed current/unreleased documentation.
- `tests/scripts/verify-state-forks.py`, `tests/scripts/verify-ppu-cost.py`, and `tests/scripts/run-ppu-qualification.py` — hosted failure causes and the bounded positive/failure artifact contracts to repair.
- `tests/data/ppu-cost-workload.json` — exact source-blob pins consumed by the failing performance receipt; the retained receipt identifies the stale expected-test pin.
- `.github/scripts/verify-test-inventory.sh` — full native CTest inventory contract; the failed run's detailed diagnostic archive was unavailable, so its cause must not be guessed.
- `tests/CMakeLists.txt` and `tests/expected-tests.txt` — automated test registration and immutable inventory patterns.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- The portable core already stores all new PPU state per instance and routes the fetched pipeline only through the supported physical DMG profile.
- The fork harness can run uninterrupted and restored instances through identical future inputs; it already poisons receiving instances and tests field omissions.
- Existing CGB color, speed, state, HDMA, frame-digest, and partition tests provide regression controls for the preserved CGB path.
- The existing Cachegrind driver/evaluator and Linux CI job already produce the unchanged legacy performance qualification.
- The CI job records encrypted failure diagnostics after the native job starts. D-315 had no jobs/artifacts/log. D-316's preflight job and artifact succeeded, but its consumer rejected GitHub's bare workflow path; the candidate CI workflow also failed YAML parsing before creating jobs. D-317 fixes those two proven causes before one fresh preflight can gate the full qualification attempt.
- The retained D-332 cost receipt proves that only `tests/expected-tests.txt` differs from the exact blob pinned by `tests/data/ppu-cost-workload.json`; its source-identity gate exits before the performance measurement starts. The native job has no encrypted diagnostic artifact in the authenticated listing, so the full CTest/inventory cause remains unknown.
- The Phase 25 fixture checker and support-ledger validator provide source-bound report and claim-validation patterns.

### Established Patterns
- Serialized state is explicit, portable, validated before application, and compared against an immutable base when format pins change.
- State-fork reports distinguish naturally guest-reached boundaries from CRC-valid public-load seeded states.
- CGB-native and CGB-compatibility paths are selected separately from the physical DMG path; color tests alone do not establish unchanged timing.
- The legacy cost gate is policy-stable. Supplemental Ir is evidence only unless a separate threshold is authorized.
- All requirements use automated checks with causal negative controls; phase closure uses the final verifier and shared UAT-closure checker.

### Integration Points
- Add the missing DMG window-restart witness to the state-fork harness, inventory, and immutable checker without weakening existing per-field controls.
- Compare the focused CGB shared-boundary observations against an explicit immutable pre-change source.
- Add the supplemental PPU-heavy workload and receipt through the existing test/performance tooling and CI Valgrind path.
- Bind the Phase 28 report to final source/results and update the current corpus/support wording without rewriting Phase 25 evidence or archived v0.4 documents.
- Correct the two D-316 causes, then run one isolated no-test Actions record preflight before the one conditional exact-head qualification attempt; use authenticated run/workflow/job/log/artifact readbacks and stop if any are unavailable.
- Under D-333, correct only the one stale cost-manifest blob pin; keep the native inventory and diagnostics policy unchanged without direct evidence. Use one fresh candidate-bound diagnostics certificate, one exact-head review, one new preflight at that SHA, and one qualification rerun; any failed or ambiguous gate is terminal.
- **D-334:** Preserve D-333's admission stop and all of its evidence. The response body was not retained, so do not claim its exact encoding or repeat its decoder. GitHub documents that Contents API JSON may line-wrap Base64 and offers `application/vnd.github.raw+json` for raw file bytes ([Contents API](https://docs.github.com/en/rest/repos/contents), [GitHub CLI `gh api`](https://cli.github.com/manual/gh_api)). For one new candidate, verify the authenticated `main` commit and active workflow metadata, request the workflow bytes with that raw media type pinned to the full `main` SHA, and compare the bytes to the exact protected bootstrap blob. Any missing identity, fetch error, or byte mismatch stops before a preflight-ref update. The old D-333 candidate is historical evidence only; create one fresh candidate and diagnostics key/certificate because its private key was removed. Keep the proven manifest-pin correction and leave the unexplained native CTest/inventory contract unchanged.
- **D-334 recovery boundary:** In the existing 28-06 slot, allow one focused local candidate check and one inline exact-head no-fix review, followed by at most one leased preflight-ref update, one 15-minute-capped manual no-test dispatch, and one authenticated terminal readback. Only a complete exact-SHA pass permits one qualification push at the identical SHA under the existing 60-minute native, 40-minute performance, 600-second Cachegrind, and per-test caps. Preserve branch protection, strict required checks, the zero required-approval setting, all requirements as Pending until exact receipt and protected handoff, and both disabled automatic-advance settings. Any failed, unavailable, incomplete, or ambiguous gate is terminal for D-334, with no follow-up retry, diagnostic, requirement change, or phase completion.
- **D-335 protected handoff clarification:** After the plan checker found the projected-squash and merged-main source/policy proof was prose-only, the owner authorized a narrow correction to the existing Task 3D. Add executable projection checks before PR creation and immediately before squash, comparing every report-listed source blob plus the report blob and validating all four workflow-policy pin digests/ancestry on candidate and authenticated current `main`. After merge, authenticate `main ==` the PR merge commit and repeat the source/report equality and four-pin digest/ancestry checks against merged `main`. This adds no implementation, tests, dependency, candidate, hosted attempt, resource allowance, or policy/phase boundary; D-334's limits and terminal behavior remain unchanged.
- **D-336 receipt-path clarification:** The owner authorized one small plan-only correction after final review found receipt assembly used an unbound `QUALIFICATION_EVIDENCE` path while later gates consumed `D334_EVIDENCE`. Set one absolute `D334_EVIDENCE` from the primary workspace before creating the candidate worktree and use that same path for receipt assembly, verification, and later gates. Do not create a second root or copy. This adds no implementation, test, candidate, hosted action, retry, budget, or boundary; the confirming plan review must pass before execution.
- **D-337 new bounded recovery:** D-334 is terminal and cannot be retried. The owner authorized one plan-only correction in the existing 28-06 slot and one exact confirming plan review to bind authenticated `main_sha` using only the existing nine-field v2 intent schema, without weakening validation, and to require a retained candidate inline-review receipt. Do not change the validator; if the nine-field schema cannot carry the binding or the review evidence remains ambiguous, stop before candidate creation. Only after the corrected plan review passes, permit one fresh candidate (not D-334's commit), its focused check and exact-head no-fix review with retained evidence, one authenticated raw-workflow admission, one leased preflight-ref update, one 15-minute-capped no-test dispatch/readback, and one conditional same-SHA qualification under unchanged 60-minute native, 40-minute performance, 600-second Cachegrind, and per-test limits. Any failed or ambiguous gate is terminal. A passing qualification still requires the exact receipt and existing protected PR/check/squash/merged-main gates. PPU-07–PPU-10 remain pending until that handoff passes. No extra diagnostic, retry, plan, review-fix round, branch-protection exception, or milestone boundary is authorized.

</code_context>

<specifics>
## Specific Ideas

- The owner prefers source, rights, provenance, and forensic work to be handled independently. Ask for gameplay only if a true hands-on observation is needed, and explain that action in plain terms.
- Treat software tests as evidence about this emulator's declared model. They do not show what a physical console does or prove broad game compatibility.
- Keep failed corpus results visible as failures; admission and checker success do not turn them into passing emulator behavior.
- The owner approved one fresh 15-minute-capped no-test preflight followed, only after complete authenticated readback, by exactly one full qualification attempt under existing limits. D-317 spends one explicit third review-fix round; D-318 permits one final no-fix review of the fresh diagnostics certificate binding, and any finding stops the attempt.
- D-333 authorizes one bounded recovery in the existing 28-06 slot: inspect retained evidence only, correct the proven stale cost-manifest pin, refresh the report and diagnostics key, complete focused checks and an inline exact-head no-fix review, then use one leased preflight update/dispatch/readback and one exact-SHA qualification rerun under unchanged limits. The native CTest cause is unresolved because its failure archive is absent. Failure at any gate ends this cycle; no further retry, diagnostics, PR, or requirement change follows.
- D-333 ended before any ref update because exact default-branch workflow bytes were not verified. D-334 supersedes only that stopped admission route: use raw authenticated workflow bytes pinned to the authenticated default-branch SHA, and retain all other D-333 limits and terminal behavior. The D-333 response bytes were not retained, so the decoder's exact cause remains unproven.
- **D-319–D-321 — terminal preflight recovery:** D-318's push and zero-run readback remain terminal. The owner authorized autonomous milestone continuation and self-unblocking. Replan only existing Plan 28-06. D-321 supersedes D-320's two-file cap with exactly four bootstrap paths: the manual-only no-test preflight workflow, workflow-policy checker, policy-coverage checker, and stable control registry. Preserve both closed-world workflow and timeout checks, the immutable policy baseline, and all six CTest groups; register one positive and 15 negative controls by stable ID under the existing `helpers` group and its current 180-second test cap. Commit the instrumented policy source before the checker/registry pin its exact commit and digest. Prove that source remains reachable with matching bytes through the permitted protected merge mode; if not, stop before dispatch. Then create one reviewed exact-SHA candidate, with the checker accepting only the exact `workflow_dispatch` event while retaining all identity/job/log/artifact checks. Because the D-318 private key was removed, rotate to a fresh certificate before freezing the candidate, refresh the source-bound report, and use one independent no-fix source review; any finding stops before dispatch. After the bootstrap PR's normal protected merge, dispatch exactly one 15-minute no-test preflight against that candidate. Only a full authenticated pass permits the still-unspent single D-317 qualification attempt. No fallback push, second dispatch, diagnostic, or retry. Preserve the 60-minute native, 40-minute performance, 600-second Cachegrind and per-test caps, pending requirements, protected product PR gates, plan count, and both disabled auto-advance flags. The bootstrap PR's required checks are separate and do not qualify Phase 28.

</specifics>

<deferred>
## Deferred Ideas

No new ideas were added. Existing future requirements for physical DMG qualification, CGB mode-3 timing, and broad game compatibility remain deferred in `.planning/REQUIREMENTS.md`.

</deferred>

---

*Phase: 28-Continuation, Performance, and Scope Qualification*
*Context gathered: 2026-12-08*


## D-322 — Authorized one-time protected-check retry (2026-12-08)

The owner authorized one CI-only recovery on PR #163 at its unchanged reviewed head, after same-head required CI run 47936219412 passed. Revalidate the exact PR base/head and preview workflow attempt 1 before the operation. Rerun only the failed preview workflow jobs once; this includes the two installed-package waiters and their dependent aggregate gate. The rerun uses the original SHA/ref. If it fails or is ambiguous, stop without another retry, source push, preflight, qualification, or product PR. If it passes, preserve D-321 branch protection and continue the existing Phase 28 route. This changes no code, qualification budget, preflight budget, test/resource cap, or plan count.
