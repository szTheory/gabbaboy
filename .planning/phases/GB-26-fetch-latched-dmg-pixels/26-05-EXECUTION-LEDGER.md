# Phase 26 Plan 05 Execution Ledger

Plan base: `766615642a3afa67e6454e47d3f05b4610c00398`.

## Task 1: FIFO, isolation, lifecycle, and state domains

- TDD RED test commit: `ac288795`.
- RED target: `state_fetch_tracer` in `tests/test_state_codec.c`.
- RED evidence: `.gsd/tdd-evidence/GB-26-05/red.json` and `red.xml`; the classifier returned `RED_EVIDENCE_OK` for the checksum-correct future high-address assertion.
- GREEN files: `src/core/gabbaboy.c`, `tests/test_ppu.c`, `tests/test_state_codec.c`, and `docs/state-format.md`.
- Exact Task 1 verification passed: configure/build, `ppu_fetch_fifo`, `ppu_fetch_isolation`, `ppu_fetch_lifecycle`, `state_semantic_bounds`, and `state_fetch_tracer`.
- Task 1 GREEN commit: `a73c03e9`.
- Diagnosed test/lifecycle failures before final pass: an isolation assertion passed a null frame-info pointer; the corrected control then exposed stale mode-3 stall/window-start state on LCD disable. The harness now passes a valid frame-info pointer, and the core clears both fields on LCD off/on.

## Task 2: Comparator mutants and CTest inventory

- TDD RED commit: `3b767105`; the expected-16 assertion proved the committed comparator only contained 12 mutants. RED evidence is `.gsd/tdd-evidence/GB-26-05/task2-red.json` and `task2-red.xml` (`RED_EVIDENCE_OK`).
- GREEN commit: `400277e6`; adds four fetch FIFO/isolation/lifecycle mutants, the deterministic internal cross-instance latch cut, and the three PPU CTest/inventory entries.
- Exact Task 2 configure/build/CTest command passed all eight selected cases against committed source revision `400277e6`. The source-copy controls killed all 16 mutants, including shared latches, advance-before-blocked-push, dropped wrapped enqueue, and stale LCD lifecycle state.
- The complete killed-mutant inventory is: `delayed-map-sampling`, `merged-plane-bytes`, `late-reread-at-push`, `correct-trace-wrong-output`, `window-delayed-map-sampling`, `window-late-reread-at-push`, `output-time-source-switch`, `stale-window-cursor`, `constant-startup-delay`, `delay-plus-second-discard`, `repeated-scroll-sampling`, `premature-scroll-capture`, `shared-fetch-latches`, `advance-on-blocked-push`, `drop-wrapped-enqueue`, and `stale-lcd-lifecycle`.
- The first Task 2 run stopped at a duplicate blocked-push source anchor; it was narrowed to the DMG PUSH branch. A subsequent run before the GREEN commit read the source revision pinned in `HEAD`, so the shared-latch mutant did not include the new control; that run was not counted. After commit, the immutable source-copy suite passed.
- A public `gbb_run` slice of one half-dot made no CPU progress, so the deterministic negative-control cut is seeded in the existing white-box state test. It switches machines between plane capture and FIFO push and is labeled as internal software stress, not hardware timing or concurrent API evidence.
- All task-owned source-copy build directories were created under Python temporary directories and removed by the harness. No test process remains.
