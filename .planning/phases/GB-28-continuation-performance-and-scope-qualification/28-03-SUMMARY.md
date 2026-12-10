---
phase: GB-28-continuation-performance-and-scope-qualification
plan: "03"
subsystem: testing
tags: [C17, CMake, CTest, Python, DMG, PPU]
requires:
  - phase: GB-28-continuation-performance-and-scope-qualification
    provides: Fixed Phase 27 DMG window/object software behavior and the Phase 28 evidence boundary
provides:
  - Generated DMG background/window/object cost workload with authored complete-frame pixels, per-line timing, and exact bounded work
  - Immutable source-bound workload manifest and checker with execution and evidence negative controls
  - Focused CTests that preserve the legacy performance policy unchanged
affects: [GB-28-plan-04, GB-28-final-qualification]
actuals:
  tokens: 47455
  tasks: 2
  commits: 3
plan_head_before: e2ae81510905d1751f06808c63eb85f7680575b4
plan_head_after: 24867ecb775031fb48600ac4d595192216e0a276
tech-stack:
  added: []
  patterns:
    - Generate an original bounded guest and independently author its public frame and timing expectations before profiling.
    - Bind workload checks to immutable source blobs and verify actual execution controls before accepting a cost receipt.
key-files:
  created:
    - tests/measure_ppu.c
    - tests/data/ppu-cost-workload.json
    - tests/scripts/verify-ppu-cost.py
  modified:
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
key-decisions:
  - Keep the supplemental workload independent of the legacy three-ROM cost gate and add no Ir pass threshold.
  - Treat 999,992 consumed half-dots as the exact instruction-complete result for a 1,000,000-half-dot request; the guest reaches the final loop boundary with eight half-dots unused.
  - Keep PPU-09 incomplete until the native requirement gate and exact-final-head Phase 28 qualification; this is software workload evidence only.
patterns-established:
  - Compare every visible pixel and per-line timing row against authored expectations before emitting a cost-ready result.
  - Use blank-layer, disabled-LCD, early-stop, and altered-evidence controls to prove the workload is meaningful.
requirements-completed: []
coverage:
  - id: D1
    description: The generated DMG guest produces independently expected visible background, window, and object pixels plus complete timing rows under a finite work budget.
    human_judgment: false
    verification:
      - kind: integration
        ref: build/tests/measure_ppu --validate at source commit 24867ecb; 7 frames, 999992/1000000 half-dots, pixel digest c29d7541137edbe5, timing digest 4177fec522aa9187
        status: pass
      - kind: integration
        ref: build/tests/measure_ppu --measure at source commit 24867ecb; output matched --validate and the recorded full-process measurement boundary
        status: pass
  - id: D2
    description: The committed workload manifest and probe are checked against exact source blobs at the immutable Task 2 commit before a result is accepted.
    human_judgment: false
    verification:
      - kind: integration
        ref: ppu_cost_workload CTest in the required five-test selection at source commit 24867ecb; manifest source blob IDs matched HEAD:path
        status: pass
      - kind: unit
        ref: python3 -I tests/scripts/verify-ppu-cost.py --self-test at source commit 24867ecb
        status: pass
  - id: D3
    description: Actual blank, layer-disabled, LCD-disabled, and early-stop runs, altered output/work/identity evidence, and legacy gate controls are rejected while the unchanged workload passes.
    human_judgment: false
    verification:
      - kind: integration
        ref: ppu_cost_workload_controls CTest and legacy perf_gate_controls, perf_gate_canned_ir_over_limit, perf_gate_limits_schema in the required five-test selection at source commit 24867ecb
        status: pass
duration: 62min
completed: 2026-12-06
status: complete
---

# Phase 28 Plan 03: Fixed PPU Workload Summary

**Added a source-bound DMG background/window/object workload with independently checked pixels, timing, and finite emulated work.**

## Performance

- **Duration:** about 62 minutes.
- **Started:** 2026-12-05T23:07:02-05:00.
- **Completed:** 2026-12-06T00:09:43-05:00.
- **Tasks:** 2.
- **Files modified:** 5.

## Accomplishments

- Added a generated 32-KiB ROM-only DMG guest using distinct background, window, and object colors. It completed seven frames within a request for 1,000,000 half-dots and consumed the exact instruction-complete amount of 999,992 half-dots.
- Froze full-frame pixel expectations and all per-line timing rows in the workload manifest. The resulting pixel digest is `c29d7541137edbe5`; the timing digest is `4177fec522aa9187`.
- Added immutable source checks, workload probes, and causal controls for blank layers, disabled LCD, early stop, changed pixels/timing/work/identity, and omitted evidence. Registered the focused tests without changing the existing three-ROM performance gate or adding an Ir threshold.

## Focused Verification

- `cmake --preset phase1` and `cmake --build --preset phase1 --target measure_ppu` passed.
- `build/tests/measure_ppu --validate` and `--measure` passed with identical workload JSON. ROM generation matched the pinned ROM SHA-256, and the source-bound checker verified every manifest blob against the Task 2 commit.
- The required focused selection passed: `ppu_cost_workload`, `ppu_cost_workload_controls`, `perf_gate_controls`, `perf_gate_canned_ir_over_limit`, and `perf_gate_limits_schema`. This confirms the new workload controls operate while the legacy policy controls remain intact.
- The CTests and self-test exercise the execution and evidence mutations. No Cachegrind measurement, ROM corpus run, hardware test, or gameplay qualification was performed.

## Task Commits

1. **Task 1: Run one fixed scene through public pixels and timing checks** — `262a9caf` (RED contract test), `d15ded19` (implementation).
2. **Task 2: Refuse vacuous workloads and register cheap controls** — `24867ecb`.

**Plan metadata:** recorded in the follow-up plan execution-record commit after ROADMAP and STATE updates.

## Files Created/Modified

- `tests/measure_ppu.c` — fixed guest generator, bounded execution, frame/timing observations, and actual execution controls.
- `tests/data/ppu-cost-workload.json` — workload identity, source blobs, authored pixel/timing expectations, ROM hash, and exact work pins.
- `tests/scripts/verify-ppu-cost.py` — immutable source checker and positive/negative workload controls.
- `tests/CMakeLists.txt` — `measure_ppu` target and bounded workload CTests.
- `tests/expected-tests.txt` — exact inventory entries for the new tests.

## Decisions Made

- Keep the measured executable boundary explicit: ROM generation, instance/load, guest execution, public frame copies, validation, hashing, output formatting, and teardown are inside; build is outside.
- Keep expected scene output and timing independently authored and fixed before later cost profiling.
- Preserve PPU-09 as pending the native requirement gate and final Phase 28 qualification; no measured cost or hardware claim follows from this plan.

## Deviations from Plan

- The `measure_ppu` CMake target was added with Task 1 so its prescribed build/validation command could run, then updated with the source-bound tests in Task 2. The file was listed under Task 2's file set, but the plan's declared artifacts and Task 1 verification require this target. Scope and behavior are unchanged.

## Issues Encountered

- The requested budget ends eight half-dots before the guest's next complete loop boundary. The exact 999,992 consumed amount was derived from the committed instruction schedule and pinned; the probe does not round or claim a full 1,000,000 consumed half-dots.

## User Setup Required

None — no external service or manual setup is required.

## Next Phase Readiness

- Plan 28-03 is complete and unblocks Wave 3 Plan 28-04, which wires the actual workload receipt through the existing Linux CI route. Ir measurement remains deferred to the exact final Phase 28 head.
- Phase 28 remains open; PPU-09 is not marked complete. The next command is `$gsd-execute-phase 28 --wave 3`.
- No owner gameplay, hardware, or manual observation is needed.

---
*Phase: GB-28-continuation-performance-and-scope-qualification*
*Completed: 2026-12-06*

## Self-Check: PASSED
