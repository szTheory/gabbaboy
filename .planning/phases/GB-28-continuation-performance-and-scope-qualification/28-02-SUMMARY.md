---
phase: GB-28-continuation-performance-and-scope-qualification
plan: "02"
subsystem: testing
tags: [C17, CMake, CTest, Python, CGB, PPU]
requires:
  - phase: GB-27-window-and-object-timing
    provides: Final Phase 27 CGB core/header source pin and preserved CGB execution path
provides:
  - Immutable pre-change CGB PPU boundary observations for native normal/double speed and compatibility normal speed
  - Live and committed-source comparators with exact build, executable, and source identities
  - Focused parser, model, timing, bus, and candidate-as-baseline negative controls
affects: [GB-28-plan-03, GB-28-final-qualification]
actuals:
  tokens: 613479
  tasks: 3
  commits: 2
plan_head_before: 63be4d0cc22b91ba3b6df9421250b7036a892086
plan_head_after: 07df6dd41450f89323906e2ac2c6fc8f125fd6de
tech-stack:
  added: []
  patterns:
    - Baseline observations are compiled only from a fixed historical source commit and cannot be regenerated from the candidate.
    - Live focused receipts preserve their actual build revision and compiled input identities for a separate immutable commit check.
key-files:
  created:
    - tests/test_cgb_ppu_boundary.c
    - tests/data/cgb-ppu-baseline.json
    - tests/scripts/verify-cgb-ppu-boundary.py
  modified:
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
key-decisions:
  - Keep the baseline pinned to pre-change source cd722b8e9b8fccdef1e4e196f0ceef12b020abbd and the candidate core/header pinned to final Phase 27 source 2e74c7455af72b88eaa0729d2c0b461d5ad2e405.
  - Keep live --check-current receipts distinct from --check evidence; the latter requires the exact committed Task 2 head and verifies the earlier build revision without relabeling it.
  - Treat this as software regression evidence only; PPU-08 remains pending its native requirement gate and Phase 28 integrated qualification.
patterns-established:
  - Compare complete per-line transition and bus observations before digest summaries so a timing regression reports the changed row and field.
  - Record compiler flags, compile dependencies, executable digest, and candidate source blobs alongside live observations.
requirements-completed: []
coverage:
  - id: D1
    description: The immutable historical CGB snapshot covers the native normal/double-speed and DMG-compatibility normal-speed cases with full-frame boundary and bus observations.
    human_judgment: false
    verification:
      - kind: integration
        ref: python3 -I tests/scripts/verify-cgb-ppu-boundary.py --capture-base --base cd722b8e9b8fccdef1e4e196f0ceef12b020abbd --output tests/data/cgb-ppu-baseline.json; --self-test and post-commit tracer recheck passed at 672ccb8c
        status: pass
  - id: D2
    description: Live and immutable comparisons bind the candidate matrix to Phase 27 core/header blobs and preserve the real executable and build identities.
    human_judgment: false
    verification:
      - kind: integration
        ref: phase1 configure/build and focused CGB/state CTest selection; 223 selected tests passed with compiled build revision 672ccb8c
        status: pass
      - kind: integration
        ref: python3 -I tests/scripts/verify-cgb-ppu-boundary.py --check --rev 07df6dd41450f89323906e2ac2c6fc8f125fd6de --test-exe build/tests/test_cgb_ppu_boundary
        status: pass
  - id: D3
    description: Controls reject omitted modes, substituted physical profile, wrong identity, shifted mode/STAT/HBlank/LY/time, changed bus values, and candidate-as-baseline use while unchanged cases pass.
    human_judgment: false
    verification:
      - kind: unit
        ref: cgb_ppu_boundary_controls CTest and focused unittest test_boundary_row_difference_names_the_changed_field; 10 production-parser negatives rejected and 3 unchanged cases accepted
        status: pass
      - kind: integration
        ref: cgb_ppu_boundary live comparison and the existing focused CGB palette, priority, HDMA/partition, speed, frame, and reachable-state test selection; all 223 selected tests passed
        status: pass
duration: 37min
completed: 2026-12-05
status: complete
---

# Phase 28 Plan 02: Immutable CGB Boundary Comparison Summary

**Captured 6,510 pre-change CGB boundary rows and added live plus exact-commit comparisons for both CGB execution modes.**

## Performance

- Duration: about 37 minutes.
- Started: 2026-12-06T03:10:48Z.
- Completed: 2026-12-06T03:47:31Z.
- Tasks: 3.
- Source/test files created or modified: 5.

## Accomplishments

- Captured and froze three full-frame cases from the exact pre-change source: CGB-native normal speed, CGB-native double speed, and CGB-profile DMG compatibility at normal speed. The snapshot records 6,510 transition and CPU bus rows, mode/STAT/IF/LY/LYC state, HBlank entry, guest/frame digests, and historical source/build identities.
- Added a live focused comparison that checks every row against the frozen baseline, verifies the candidate core/header against the final Phase 27 source blobs, and records its actual compiler, flags, dependencies, executable digest, and build revision.
- Preserved the live build identity and complete observation receipt in `build/cgb-ppu-current.json` for Task 3's read-only comparison.
- Ran the committed-source check against Task 2 commit `07df6dd4`. It verified the candidate inputs and observations while retaining build revision `672ccb8c` as the actual earlier compilation revision.
- Kept this result scoped to software regression evidence. No ROM, hardware, or gameplay qualification was run, and PPU-08 remains incomplete.

## Focused Verification

- Task 1's immutable capture, parser controls, and post-commit tracer recheck passed. The frozen snapshot and harness remained byte-identical afterward.
- The phase1 configure/build and prescribed focused CGB/state suite passed all 223 selected tests, including the live boundary comparison, its controls, palette/priority, HDMA/partition, speed/frame, and reachable-state controls.
- The post-Task 2 immutable `--check` passed for all three matrix cases at exact HEAD `07df6dd41450f89323906e2ac2c6fc8f125fd6de`.
- The live checker also rejected `--check-current --rev HEAD`, preserving the separation between focused live observations and immutable commit evidence.

## Task Commits

1. **Task 1: Capture and validate the complete immutable pre-change CGB snapshot** — `672ccb8c` (`feat`).
2. **Task 2: Cover CGB-native speed and DMG-compatibility plus existing regressions** — `07df6dd4` (`feat`).
3. **Task 3: Compare the committed CGB candidate and frozen baseline read-only** — read-only verification; no source commit.

**Plan metadata:** included in the final execution-record commit after sequential ROADMAP and STATE updates.

## Files Created/Modified

- `tests/test_cgb_ppu_boundary.c` — bounded white-box guest and shared-boundary observer with native/compatibility mode, speed, and partition controls.
- `tests/data/cgb-ppu-baseline.json` — immutable historical source, build, guest, frame, and complete observation identities.
- `tests/scripts/verify-cgb-ppu-boundary.py` — capture guard, live and immutable comparators, build identity receipt, and causal parser controls.
- `tests/CMakeLists.txt` — boundary target metadata and focused live/parser CTests.
- `tests/expected-tests.txt` — exact inventory entries for the focused boundary tests.

## Decisions Made

- Retain the exact pre-change source as the sole baseline origin and the Phase 27 source commit as the candidate core/header pin.
- Treat compatibility double speed as inapplicable; compare its supported normal-speed mode on the CGB physical profile.
- Preserve the actual build revision separately from the later Task 2 commit. Do not infer hardware equivalence or complete PPU-08 from these tests.

## TDD Evidence

- **RED:** `test_boundary_row_difference_names_the_changed_field` failed against the committed comparator because a changed `mode` row was reported only as `rows_digest changed`. The assertion required a named row/field diagnosis. OpenGSD's `tdd-red-evidence` check accepted the preserved unittest output as `RED_EVIDENCE_OK` after the record used the exact method name emitted by Python.
- **GREEN:** The comparator now checks complete rows before digest fields and reports `row 0 changed fields ['mode']`; the same unittest passed. The production parser self-test passed ten intended negatives while accepting three unchanged cases.

## Deviations from Plan

The sequential GSD closeout needed a small metadata repair: `state.advance-plan` could not parse the existing prose-only plan position, and the installed ROADMAP handler did not recognize the legacy `Plans Summarized` table column. I added the canonical numeric STATE fields, advanced the position to Plan 28-03, and synchronized the legacy roadmap count and next-route text. No implementation files, plan scope, or evidence boundaries changed.

## Issues Encountered

- The first TDD evidence classification did not match the target because its record used the class-qualified name while the unittest reporter emitted the method name. The record was corrected against the unchanged test report, then the classifier returned `RED_EVIDENCE_OK`; no test was replayed to alter the result.
- Sequential state advancement initially returned `plan_position_unreadable` because STATE.md had only a prose plan position. The canonical numeric fields let the handler advance Plan 2 to Plan 3. The roadmap handler updated the phase detail to 2/6, but its legacy progress table used an unsupported column label; I synchronized that row and the handoff text manually.

## User Setup Required

None — no external service or manual setup is required.

## Next Phase Readiness

- Phase 28 Plan 28-02 is complete. The next ordered plan is Phase 28 Plan 28-03 — Fixed PPU workload with independent output and timing. This executor did not run that plan or phase-level verification.
- Next command after the orchestrator accepts this plan handoff: `$gsd-execute-phase 28 --wave 2`.
- PPU-08 remains pending its native requirement gate and the exact-final-head Phase 28 qualification; these boundary results establish only software behavior at the pinned revisions.

---
*Phase: GB-28-continuation-performance-and-scope-qualification*
*Completed: 2026-12-05*

## Self-Check: PASSED
