---
phase: GB-28-continuation-performance-and-scope-qualification
plan: "04"
subsystem: testing
tags: [performance, cachegrind, receipts, linux-ci]

requires:
  - phase: GB-28-03
    provides: Fixed DMG PPU workload, authored output pins, and source identity manifest
provides:
  - Bounded legacy-plus-supplemental PPU cost collector and source-bound receipt evaluator
  - Linux perf-gate CI route with failure-retained legacy and supplemental evidence
  - Immutable route, cap, retention, and legacy-policy checks
affects: [GB-28-05, GB-28-06, performance-ci]

actuals:
  tokens: 19003.5
  tasks: 3
  commits: 9

tech-stack:
  added: []
  patterns:
    - One shared monotonic deadline for collector subprocesses and owned process-group cleanup
    - Source-bound receipt validation with raw Cachegrind evidence and no supplemental threshold

key-files:
  created:
    - tests/scripts/run-ppu-cost.sh
  modified:
    - tests/scripts/verify-ppu-cost.py
    - tests/data/ppu-cost-workload.json
    - .github/workflows/ci.yml
    - .github/scripts/verify-workflow-policy.py
    - .github/ci-timeouts.json

key-decisions:
  - "Run the unchanged cumulative cost gate before collecting supplemental PPU Ir observations."
  - "Keep supplemental Ir as evidence only; preserve the existing legacy thresholds and 40-minute CI cap."

patterns-established:
  - "Bind measured receipts to the full source revision, source tree, workload, output digests, raw files, and legacy receipt."
  - "Use an immutable commit check for CI wiring and compare pre-existing legacy machinery against the plan-entry revision."

requirements-completed: []

coverage:
  - id: D1
    description: "The bounded collector exercises the unchanged legacy gate and validates two full-process Cachegrind Ir observations through source-bound receipt controls."
    human_judgment: false
    verification:
      - kind: integration
        ref: "bash tests/scripts/run-ppu-cost.sh --self-test-driver at commit 53935cea"
        status: pass
      - kind: unit
        ref: "python3 -I tests/scripts/verify-ppu-cost.py --self-test-receipt at commit 53935cea"
        status: pass
  - id: D2
    description: "The existing Linux CI job binds the collector to its run identity and retains both receipts, raw Ir files, and probe output on success or failure."
    human_judgment: false
    verification:
      - kind: unit
        ref: "python3 -I tests/scripts/verify-ppu-cost.py --self-test-ci at commit 53935cea"
        status: pass
      - kind: integration
        ref: "python3 -I .github/scripts/verify-workflow-policy.py --check --root . at commit 53935cea"
        status: pass
      - kind: integration
        ref: "python3 -I tests/scripts/verify-ppu-cost.py --check-ci --rev 53935cea70b15fec7f2628551eead7b3c3e8804f"
        status: pass

duration: 55min
completed: 2026-12-06
status: complete
---

# Phase GB-28 Plan 04: Bounded Linux Cost Receipts Summary

**The existing Linux perf-gate route now invokes a source-bound collector with one 600-second parent deadline and always-retained legacy and supplemental evidence.**

## Performance

- **Duration:** about 55 minutes
- **Started:** 2026-12-06T15:37:30Z
- **Completed:** 2026-12-06
- **Tasks:** 3
- **Files modified:** 6

## Accomplishments

- Added a collector that runs the unchanged legacy gate first, builds the fixed PPU workload with the source release macros, validates output before profiling, and records two full-process `--tool=cachegrind --cache-sim=no` Ir observations under one shared deadline.
- Added receipt checks that bind the source revision/tree, build identity, workload and output digests, raw Cachegrind files, run identity, and retained legacy receipt. Supplemental Ir remains observational and has no new ratio or variation threshold.
- Wired the collector into the existing Ubuntu 24.04 perf-gate job, retaining the legacy receipt, supplemental receipt, both raw files, and correctness/profiling stdout on pass or failure. The existing 40-minute job cap and required aggregate remain unchanged.
- Verified the committed route, its causal negatives, the workflow policy, and the immutable final Task 3 source. No real Cachegrind qualification was run; that is reserved for Plan 28-06.

## Task Commits

1. **Task 1: Receipt collector and evaluator** — `337328e4` (TDD RED), `f4a1d49c` (collector), `decabdab`, `9871845d`, `e4c16f1f`, `992a2e96` (tracer fixes).
2. **Task 2: Linux CI route and retention** — `92cc65cd`.
3. **Task 3: Immutable committed-route check** — `5b379e8d`, `53935cea` (checker fixes).

## Files Created/Modified

- `tests/scripts/run-ppu-cost.sh` — bounded wrapper for the legacy and supplemental collection path.
- `tests/scripts/verify-ppu-cost.py` — receipt evaluator, synthetic driver controls, and immutable CI contract checker.
- `tests/data/ppu-cost-workload.json` — updated verifier blob pin for source-bound checks; workload and ROM/output pins remain unchanged.
- `.github/workflows/ci.yml` — existing Linux perf-gate job, run bindings, receipt controls, and failure-retained artifacts.
- `.github/scripts/verify-workflow-policy.py` — production policy checks for collector, order, identity, retention, and cap.
- `.github/ci-timeouts.json` — documents the unchanged outer cap and the collector's 600-second deadline.

## Decisions Made

- Preserve the existing cumulative Cachegrind thresholds, workloads, legacy receipt evaluator, seeded regression control, no-op twin, and required CI aggregate.
- Keep supplemental Ir as measured evidence only, with no additional pass threshold.
- Leave PPU-09 pending; this plan does not establish native requirement readiness or a real cost qualification.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Keep synthetic host metadata independent from the developer host**
- **Found during:** Task 1 tracer gate
- **Issue:** The synthetic path queried the current host and rejected the non-Linux development host.
- **Fix:** Give synthetic-only receipts a fixed Linux runner label; real collection still requires Linux and records the hosted architecture class.
- **Files modified:** `tests/scripts/verify-ppu-cost.py`, `tests/data/ppu-cost-workload.json`
- **Verification:** Driver and receipt controls passed.
- **Committed in:** `decabdab`

**2. [Rule 1 - Bug] Derive shimmed StateVersion output from the selected source**
- **Found during:** Task 1 tracer gate
- **Issue:** The synthetic CMake runner hardcoded version 0.5.0, but the immutable source is 0.4.0, so release-macro validation rejected its receipt.
- **Fix:** Generate the synthetic cache and release-check output from the selected commit's project version.
- **Files modified:** `tests/scripts/verify-ppu-cost.py`, `tests/data/ppu-cost-workload.json`
- **Verification:** Driver and receipt controls passed.
- **Committed in:** `9871845d`

**3. [Rule 1 - Bug] Match the PPU pixel digest width**
- **Found during:** Task 1 tracer gate
- **Issue:** The evaluator expected a 64-hex pixel digest while the pinned PPU workload uses a 16-hex digest.
- **Fix:** Validate the established 16-hex pixel and timing digest formats.
- **Files modified:** `tests/scripts/verify-ppu-cost.py`, `tests/data/ppu-cost-workload.json`
- **Verification:** Receipt controls passed all 10 negative cases and the positive synthetic receipt.
- **Committed in:** `e4c16f1f`

**4. [Rule 1 - Bug] Count only Cachegrind profiling calls in the driver control**
- **Found during:** Task 1 tracer gate
- **Issue:** The control counted `valgrind --version` as one of the two profiling repeats.
- **Fix:** Restrict the repeat count to `valgrind --tool=cachegrind` invocations.
- **Files modified:** `tests/scripts/verify-ppu-cost.py`, `tests/data/ppu-cost-workload.json`
- **Verification:** Driver controls passed and confirmed exactly two synthetic profiling calls.
- **Committed in:** `992a2e96`

**5. [Rule 1 - Bug] Scope static assertions to production collector and receipt code**
- **Found during:** Tasks 2–3
- **Issue:** Checks over the whole checker source matched their own negative-control strings, causing false rejects or allowing a correctness mutation to escape.
- **Fix:** Scope correctness-order checks to `run_qualification` and threshold checks to `validate_receipt_data`; keep route, retention, correctness, and cap mutations on the shared production parser.
- **Files modified:** `tests/scripts/verify-ppu-cost.py`, `.github/scripts/verify-workflow-policy.py`, `tests/data/ppu-cost-workload.json`
- **Verification:** All four CI parser mutations rejected; workflow policy and immutable CI checks passed.
- **Committed in:** `53935cea` (with supporting changes in `92cc65cd`)

**6. [Rule 1 - Bug] Compare mature legacy code at the correct baseline**
- **Found during:** Task 3 immutable check
- **Issue:** The checker compared legacy driver/evaluator files byte-for-byte with the older 947d ratchet, although those files already contained later controls before this plan began.
- **Fix:** Require legacy source files to match the Phase 28 plan-entry revision, while independently binding the published thresholds/ROM pins and legacy fixture data to the immutable 947d ratchet.
- **Files modified:** `tests/scripts/verify-ppu-cost.py`, `tests/data/ppu-cost-workload.json`
- **Verification:** Immutable `--check-ci` passed at `53935cea`.
- **Committed in:** `5b379e8d`

**7. [Rule 3 - Path correction] Use the repository's existing workflow-policy checker**
- **Found during:** Task 2
- **Issue:** The plan names `tests/scripts/verify-workflow-policy.py`, but the repository's canonical checker is `.github/scripts/verify-workflow-policy.py`.
- **Fix:** Extended the existing checker and its fixture inputs without creating a duplicate path.
- **Files modified:** `.github/scripts/verify-workflow-policy.py`
- **Verification:** The checker passed its live policy run and the immutable CI check.
- **Committed in:** `92cc65cd`

### Verification Order Adjustment

Task 2's route/retention/correctness/cap controls and workflow parser ran against the edited worktree before commit. Receipt and driver controls were rerun after commit because they intentionally require the running verifier bytes to match the immutable HEAD source pin. All controls passed on the committed tree.

**Total deviations:** 7 auto-fixed issues (6 Rule 1, 1 Rule 3 path correction), plus one verification-order adjustment.
**Impact on plan:** Corrections preserve scope and existing legacy policy. No dependency, CI cap, measurement threshold, external operation, or requirement status changed.

## Issues Encountered

The immutable policy check initially rejected the historic legacy ratchet comparison and the broad threshold scan. Both were narrowed to the intended plan-entry and production-receipt contracts; the final immutable check passes.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

Plan 28-04 is complete and ready for **Plan 28-05: Source-bound report, historical outcomes, and support claims** in Phase 28, Continuation, Performance, and Scope Qualification. PPU-09 remains pending and real Cachegrind qualification remains reserved for Plan 28-06. The already-authorized autonomous route continues with `$gsd-autonomous --from 28`; no user action is needed.

---
*Phase: GB-28-continuation-performance-and-scope-qualification*
*Completed: 2026-12-06*

## Self-Check: PASSED

The summary file exists, and all 9 measured plan commits are ancestors of the current HEAD.
