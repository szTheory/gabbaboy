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

## Recovery-cycle deferred ideas

- Physical DMG qualification, CGB mode-3 timing, new external fixtures, and broad game-compatibility claims remain outside this phase.

## Execution correction — D-298 current-source pin

The final Plan 28-01 pin check found that the D-298 guard required the current fork files to remain byte-for-byte equal to Phase 27, even after the authorized Phase 28 restart witness extended those same files. Preserve the exact D-298 base, 2/2 disposition, and all Phase 27 expectation, fork-source, and summary references. Bind the current Phase 28 fork files to immutable source revision `715ee068b64bc89efea5bf02e2f2919f51c0e870`, verify its ancestry from the completed Phase 27 evidence, and reject any later change to those pinned files. This is a source-evidence correction within Plan 28-01; it changes no serialized meaning, compatibility token, operation budget, or phase scope.

## Owner-authorized recovery cycle — D-310

The first exact-head hosted qualification failed: the native job reported 21 failing tests and two dependent skips, while `perf-gate` produced no valid cost receipt. The owner then authorized one recovery cycle.

| Option | Description | Selected |
|--------|-------------|----------|
| Stop at the failed attempt | Keep Phase 28 stopped and require a new decision before changes or qualification. | |
| One bounded recovery cycle | Repair the recorded failures in the existing Plan 28-06 slot, run focused checks and one independent review/fix round, then make one exact-head hosted attempt under the same job and Cachegrind caps. | ✓ |

**User's choice:** “Authorize one recovery cycle.”
**Notes:** Preserve protected PR gates. Keep the existing 60-minute native job, 40-minute perf job, and 600-second Cachegrind limit. Do not retry the next hosted attempt if it fails. PPU-07–PPU-10 remain pending until their final gates pass.

### the agent's Discretion

- Diagnose the one unresolved high-address omission-control failure with the narrowest focused Linux invocation and retain its bounded output.
- Keep failed CTest diagnostics distinct from the success-only qualification artifact and receipt.

## Deferred Ideas

- None added; hardware qualification, broad compatibility, and external ROM reruns remain outside this recovery.

## Owner-approved setup correction — D-311

The D-310 focused command stopped before build because its pinned cached Ubuntu image lacked CMake. The user approved the narrow plan correction and asked to continue.

| Option | Description | Selected |
|--------|-------------|----------|
| Stop and request a separate recovery scope | Preserve D-310 as stopped before any mutant execution. | |
| Pin an already-cached CMake-equipped Linux AMD64 image for the focused diagnosis | Keep the same offline container boundary, source, mutant, budget, output bounds and hosted qualification caps. | ✓ |

**User's choice:** “Yes, I approve it. Keep going.”
**Notes:** Use only the immutable `libfuturo-phase7-toolchain` image ID recorded in D-311. Do not pull or install packages. The prior attempt never invoked the mutant; one actual focused invocation remains authorized. The hosted runner and single hosted-attempt budget are unchanged.

## Owner-approved hosted diagnosis — D-312

The local focused mutant behaved as expected, but the prior `ubuntu-22.04` CTest failure did not retain the child status or streams. The user authorized one bounded hosted diagnosis to capture those facts on the matching runner.

| Option | Description | Selected |
|--------|-------------|----------|
| Stop with the cause unresolved | Preserve the local passing reproduction and leave Phase 28 blocked. | |
| Add bounded diagnostics and run only the failing CTest path once | Capture separate child streams/status on `ubuntu-22.04`, including only its required fixture setup; keep D-310's full qualification attempt untouched. | ✓ |

**User's choice:** “yeah go for it.”
**Notes:** The run must use an isolated diagnostic branch/workflow and only `state_fetch_forks` plus `state_fetch_omission_controls`, with a 15-minute job cap. No full suite, perf gate, Cachegrind, retry, PR, or merge is authorized by this diagnosis. If it does not establish a narrow cause, stop before candidate freeze and final qualification. If it does, continue within D-310's already-approved one implementation/review/fix round and one full exact-head qualification attempt.


## Owner-approved parallel-context diagnostic rescope — D-313

The D-312 hosted run passed in isolation, while the prior failure occurred during the full CTest job with `CTEST_PARALLEL_LEVEL=4` and two specific tests active. The frozen validator's pass/fail function is byte-identical to the instrumented version, so separate stream capture did not create the pass. The two contemporaneous tests were `phase23_docs_controls_shard_01` (45.26 seconds) and `state_fork_inventory_controls` (0.34 seconds).

| Option | Description | Selected |
|--------|-------------|----------|
| Keep the cause unresolved | Preserve the D-312 stop and do not run another hosted diagnostic. | |

### D-313 execution outcome

The one approved four-worker run selected the omission controls with the contemporaneous docs shard and inventory controls. CTest added only the required fetch fixture; the omission test overlapped the docs shard and all four passed. The clean child exited 0; the high-address mutant exited 1 with the expected canonical-byte discrepancy and continuation markers on separate streams. The historical rejection was not reproduced, so the diagnostic established no narrow cause. Per D-313, the run is terminal before candidate creation or qualification. The exact run-bound artifact and readback are retained under `build/phase28/qualification-recovery/d313/`; the isolated branch was deleted after exact-head artifact verification.
| One bounded parallel-context reproduction | Amend and independently review Plan 28-06, then run the omission test alongside the two exact contemporaneous tests at the same frozen source and four-worker setting. | ✓ |

**User's choice:** “Approve this diagnostic rescope.”
**Notes:** One `ubuntu-22.04` workflow run, 15-minute cap, exact child status and separate streams, full CTest log, run-bound 30-day artifact, then exact branch deletion. No full suite, Cachegrind, perf gate, candidate freeze, qualification attempt, PR, merge, or retry is included. If a cause is established, only the existing D-310 fix/review/qualification allowances may follow; otherwise stop.

## Owner-approved correction continuation — D-314

The owner approved following the bounded recommendation after D-313. Continue only inside Plan 28-06's single existing implementation/review/fix round, applying corrections backed by the retained D-309 failures: the `dmg_ppu_pipeline` required-field mismatch, missing exact Phase 28 core exception in the immutable PPU boundary checker, and Valgrind output incorrectly treated as probe stderr. Preserve the omission invariant and do not run another diagnostic. D-313 passed the exact same four-worker overlap with expected mutation/discrepancy/continuation behavior; retain that as a no-change disposition, while keeping the historical cause explicitly unknown.

Keep the one D-310 exact-head qualification attempt conditional on directly correcting every other recorded D-309 failure group. D-313's exact same-context pass is the retained no-change disposition for the omission invariant; it does not explain the historical cause. Do not create the recovery key or enter Task 3 if any other failure group remains unsupported; retain the pre-freeze fixes and stop with PPU-07–PPU-10 pending. Existing suite/perf/Cachegrind/PR caps and protections are unchanged.
