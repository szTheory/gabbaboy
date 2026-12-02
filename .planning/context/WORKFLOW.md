# OpenGSD workflow and operating policy

Recorded 2026-10-02. Authority: the owner's founding request and confirmed endpoint. This policy applies to GabbaBoy, not to other projects.

## Runtime and reproducibility

The installed runtime returned `{"packageName":"@opengsd/gsd-core","version":"1.14.0"}` from `runtime-identity --raw` during initialization. The installed `gsd-new-project` skill and `new-project.md` workflow were read. [OpenGSD's official repository](https://github.com/open-gsd/gsd-core) describes the discuss → plan → execute → verify → ship loop and the `@opengsd/gsd-core` package (retrieved 2026-10-02). Local installed behavior is the authority for the current session; recheck upstream changes at a future upgrade.

During Phase 1 planning on 2026-10-02, the active `gsd_run` PATH launcher reported version 1.15.0, while a separately invoked direct tool path reported 1.14.0. All phase workflow actions and final plan-structure checks use `gsd_run` 1.15.0; the alternate-path invocation was read-only and is not the workflow runtime. Recheck `gsd_run runtime-identity` if the launcher or runtime path changes.

Use Codex skill commands such as `$gsd-progress`, `$gsd-discuss-phase 1`, and `$gsd-plan-phase 1`. Do not rerun `$gsd-new-project` against a completed initialization. Do not install a similarly named predecessor or silently upgrade the working runtime as part of emulator implementation.

## Authorized execution and stopping rule

The owner approved adopting recommended defaults, parallel research, automated verification, PRs, green-check merges, and frequent releases. Therefore project setup does not need repetitive approvals for the brief, recommended requirements, or roadmap. The owner separately confirmed that this task ends **before Phase 1**.

For each later phase, execute the authorized scope and applicable research/review/verification/ship work, then stop unless the owner explicitly authorizes an autonomous multi-phase run. Never interpret `mode: yolo` alone as permission to start the next phase. Maintain both `workflow.auto_advance: false` and `workflow._auto_chain_active: false`; GSD Autonomous can manage its explicitly authorized sequence without enabling these flags.

### Owner directive for the remaining v0.4 milestone (2026-11-15)

The owner authorized `$gsd-autonomous` through the remaining v0.4 closeout. D-282 terminated D281 source recovery because the exact D269 bytes and upstream D263-D268 source chain are unavailable. D-283 redirects the existing Phase 24-02 slot to D-209 administrative reconciliation; D-284 separates its local verification from the protected-main handoff. Under D-285, the current route is to refresh existing audit/verification evidence, prove the one bounded Phase 24 lifecycle transition in a disposable projection under the identity-checked GSD 1.24.0 runtime, then continue the exact docs-only protected-main handoff. Preserve the D-209 archive/requirement bytes and accepted gaps, keep all automatic advance/prune flags false, and do not run native milestone archival. Do not restart Phase 23.1, D281 source recovery, candidate/qualification work, or v0.5.

On 2026-11-15, the owner supplied the Phase 23.1 recovery discussion and verification defaults. That recovery is historical and complete. D-206 authorized a bounded Phase 24 closeout; D-282 supersedes its current route by ending D281 source recovery and restoring the existing D-209 administrative closeout. Keep D-103's limits, no extra full retry, third lifecycle retest, release/tag/asset changes, or requirement promotion unchanged. Stop if any original criterion, required right, correctness/security finding, or required gate remains open. At any future milestone closeout, reconcile through the approved PR/merge flow, return to `main`, verify the expected merged head and clean working tree, and close/remove only the clean worktree.

The configuration uses `model_profile: inherit` so a new session's model choice carries into research and execution. Hardcoded model aliases from older installations must not override that choice. Use `git.branching_strategy: phase`, the canonical nested setting; a legacy top-level setting can conflict with defaults.

### OpenGSD approval hygiene (2026-11-27)

When the owner has authorized the active phase route, do not ask again for routine metadata needed by OpenGSD checks, such as `<fails_when>` and validate-only records. A narrowly documented one-plan exception to a generic plan-size threshold may also be applied without a new checkpoint when it changes no task deliverable, implementation behavior, operation/resource budget, or phase/milestone cap. Record the exact exception in the phase context and discussion log. Preserve all real execution, security, correctness, candidate, CI, remote, and release gates.

## Verification without unnecessary UAT

1. Turn observable acceptance criteria into executable assertions at the appropriate boundary: core, headless runner, installed consumer, or packaged player.
2. Use legal deterministic fixtures and record revision, model, inputs, seeds/time, pass protocol, output digest, and timeout. Missing fixtures are setup failures rather than green skips in required lanes.
3. Exercise the actual release artifact from a clean extraction/install, not only the build tree.
4. Compare perceptual audio/video manually only when automation cannot establish the intended quality; keep routine mechanics automated. Hardware experiments are a separate evidence class.
5. Distinguish a user's requested phase pause from a software acceptance gate. Phase completion still needs evidence; a pause never justifies marking unverified behavior complete.

`workflow.human_verify_mode: end-of-phase` is the runtime's supported setting. No fictional `none` value is introduced. Planning instructions instead suppress unnecessary human-check tasks and reserve them for genuinely irreducible work.

## CI/CD efficiency

Owner directive renewed at Phase 19 verification (2026-10-31); D-069 remains the standing automation-first policy. Apply this section whenever observing an active or finished CI run, changing workflows, preparing a PR, or qualifying a release/CD handoff.

1. Inspect available job/step durations, queue/dependency waits and timeout headroom. Identify cheap, evidence-supported improvements: repeated setup/build/download work, serial independent checks, redundant full streams, oversized fetches/artifacts and unnecessary polling. Record the relevant run/revision and finding once in the phase evidence; an active run supports only provisional timing conclusions.
2. Prefer existing unit, integration, seam, e2e and smoke checks with meaningful negative controls. Move a check into existing CI when it prevents a recurring regression; keep one-off closure bookkeeping local. Reuse completed, unchanged UAT and source-bound receipts. Reopen only changed covered behavior, concrete failures or newly discovered evidence gaps. After configuration, run Python checks with the interpreter recorded in `CMakeCache.txt` and prepend its binary directory when checks launch `python3` children. Record the interpreter/environment with results; a different interpreter’s source-check pass does not establish configured CTest timing.
3. Implement a small improvement within authorized scope when measured benefit is clear, then run its affected contracts and negative controls. Preserve test membership, platform/configuration coverage, sanitizer/fuzz policy, source/artifact binding, required checks and release authority. Assess cache correctness and all downstream waiter deadlines before changing scheduling or reuse.
4. When an improvement needs broader scope or lacks evidence, record a bounded follow-up with its trigger and expected benefit. A finding of no justified safe change is a valid outcome. Never retry an unchanged timed-out run as a substitute for diagnosis or inflate deadlines merely to hide wasted work.
5. At handoff, report material bottlenecks or the absence of an actionable change in one sentence; retain detailed timings in linked evidence. Human work is limited to irreducible perception/hardware/credential constraints and owner decisions. Required owner-decision and blocker pauses remain in force; an explicitly authorized GSD Autonomous run may cross routine phase boundaries only within its declared scope.
6. Before proposing a targeted job retry, inspect consumers of artifacts named by run attempt. A copied successful job record may carry a newer attempt label while its execution times, artifact name and verified receipt still identify the old producer. Check the actual frozen waiter selection and artifact/receipt binding before spending consumer jobs. Include any necessary producer refresh in the concrete bounded budget proposal; never relabel old bytes, waive identity checks, count copied records as new executions, or extend an exact attempt limit through this guidance.
7. Within current task authority, stop obsolete prerequisite-only waiters when their upstream attempt cannot qualify and an approved recovery will run their required consumers after upstream success. Preserve a pre-cancel snapshot establishing that product work did not run, keep every required consumer gate, and start the approved consumer recovery only after upstream qualification. Cancellation is resource cleanup, not a pass or a renewed retry allowance.

8. At a repeated release-recovery frontier, preflight the actual remaining executable commands against all existing digest-checked products before consuming another expensive hosted attempt. Include option parsing, real archive roots, the same trusted checker path, and refusal controls for added game bytes or outer payloads. A static wiring pass and a helper-only test do not establish that the real command can consume the real package. Record measured execution separately from projected savings; preserve protected CI, source identity, all limits and the explicit retry allowance.

9. Before spending hosted CI on a reviewed change, run cheap syntax, scope, inventory and configuration checks, then reproduce the affected workflow build, test or package commands locally with the relevant toolchain and inputs where practical. Use [act](https://nektosact.com/usage/index.html) for compatible Linux workflow wiring when it adds coverage. Use trusted workflow revisions, local fixtures and no production credentials. Record what ran, what needs a native runner, and what can only be verified on GitHub. Keep required hosted checks, artifact provenance and release authorization. See [act limitations](https://nektosact.com/not_supported.html).
10. Give temporary Docker containers, volumes and networks names like `gabbaboy-<purpose>-<run>` and tag project-built images accordingly. Add project and run [labels](https://docs.docker.com/engine/manage-resources/labels/) where supported. When a tool chooses names itself, record the exact resources it creates and use project-specific names where configurable. At teardown, including failures, remove the unused containers, images, volumes and networks owned by that run and verify cleanup. Preserve shared, pre-existing and user-owned resources. Avoid global prune.
11. For every resource-intensive local operation, record the processes and temporary resources it starts, including builds, tests, fuzzers, local services, and databases. At completion or failure, stop only attributable processes and remove only resources created by that run; verify the cleanup and leave shared or pre-existing processes and resources untouched. If the environment prevents process inspection, report that limitation and do not guess ownership or kill by a broad name match.
12. Do not store the only copy of source bytes needed for an independent review, exact reproduction, or downstream gate in `/tmp` or another cleanup-prone location. Keep the authoritative snapshot in durable versioned project evidence or a controlled artifact store; use temp directories for rebuildable scratch only, and delay cleanup until the durable copy and its consumers have been verified.
13. Before dispatching a one-shot gate, runner, CI attempt, or other terminal operation, compare its exact identity and inputs with immutable receipts and the terminal-operation ledger. A failure is spent whenever the active policy says terminal, even if a shell error prevented the child from starting. Changing shells, checkouts, or worktrees does not renew an allowance; stop and obtain a newly authorized scope before a replacement attempt.

## Discuss and verification defaults

- For each substantive phase discussion, adapt the owner's fan-out prompt to the project's actual technical domain. Consider independent stakeholder and engineering lenses, useful primary sources, pros/cons, common footguns, established patterns, and an adversarial pass. Continue parallel exploration only while it yields independent information, then give one synthesized recommendation. Prefer existing APIs and small standard-library implementations before adding dependencies.
- For verification, automate observable contracts early and include meaningful negative controls. Run cheap consistency checks before expensive suites. Use throwaway local checks when they provide useful feedback; put checks in CI when they prevent recurring regressions, not merely to make every local check permanent. Reserve human validation for genuine perception, hardware, credential, or owner decisions.
- When CI or release runs occur, inspect measured queue/dependency/run durations and critical paths, recommend only evidence-supported savings, and preserve all required coverage and release gates.

## Git, PRs, and releases

- Apply [CI/CD efficiency](#cicd-efficiency) before a hosted qualification run and at the release handoff.
- Initial local planning is committed with a generic project author. Future public commits should retain privacy-safe metadata; never copy a local identity into documentation.
- Phase 1 establishes the remote and actual CI/release automation. Until that exists, document that remote checks, protection, and release status are unavailable.
- Use PRs after bootstrap. Review the actual diff; require passing checks for the relevant head/merge revision and ensure branch/ruleset requirements are respected.
- Bot-triggered CI and release chaining must be verified on the target repository. Current GitHub event/token details belong in `research/QUALITY-AND-DELIVERY.md`; do not perpetuate older assumptions from sibling projects.
- Prefer the smallest scoped GitHub App permission set when unattended bot PR checks need it. Keep untrusted fork execution away from write credentials. Local secrets stay in ignored `.env.local`, never in `.planning/`.
- Promote verified bytes; record artifact digest, source revision, version, license inventory, release notes, and rollback path. Do not describe signing/notarization as configured until credentials and successful checks exist.
- At milestone closeout, reconcile reviewed/required work onto `main` using the established branch/PR flow, then leave the milestone worktree and verify the expected merged `main` head plus a clean working tree. Close/remove the milestone worktree only after reconciliation and only when it has no uncommitted work; retain evidence of the final branch, head, and clean status.

## Continuous maintenance

At every phase: assess the weakest relevant quality dimension, fix a high-value gap within scope or add a concrete follow-up, update docs, inspect issue/PR status if a remote exists, and retain failure evidence. Do not run a full expensive audit simply because a phase ended.

At every milestone: review the support matrix, correctness corpus coverage, performance/CI trends, adoption friction, API/state evolution, security boundaries, and release reliability. Refresh the current and proposed future milestones. Keep numerical goals grounded in recorded measurements rather than invented precision.

## Simplicity reference

The requested [Ponytail reference](https://ponytail.dev/) advocates avoiding speculative functionality and preferring existing or standard mechanisms before adding code (retrieved 2026-10-02). GabbaBoy adopts that principle as design judgment. It does not adopt promotional benchmark claims or minimize code at the expense of safety, hardware correctness, or readability.
