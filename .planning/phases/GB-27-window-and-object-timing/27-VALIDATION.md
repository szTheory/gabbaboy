---
phase: "27"
slug: "window-and-object-timing"
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-12-05"
---

# Phase 27 — Validation Strategy

> Focused automated checks for supported DMG window/object timing. The integrated cross-platform suite remains reserved for Phase 28 at the exact final head.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | Existing C17 test executables, CTest and Python standard library |
| **Config file** | `tests/CMakeLists.txt`, inventory `tests/expected-tests.txt`, preset `CMakePresets.json` |
| **Quick run command** | `ctest --preset phase1 -R '^(ppu_fetch_(window|palette|startup|fifo|partition)|frame_composition_(sprites|priority)|ppu_timing_(fetch|modes|stat)|state_fetch_tracer|state_semantic_bounds)$' --output-on-failure --no-tests=error` |
| **Phase gate command** | The scoped CTest command above plus all newly added Phase 27 positive/negative cases, focused state-fork/omission checks, and affected DMA/model checks. Do not run the integrated cross-platform suite here. |
| **Estimated runtime** | Not measured; research found per-test timeout values but no aggregate timing evidence. Measure during execution without treating runtime as a correctness claim. |

---

## Sampling Rate

- **After each task commit:** Run that task's positive case and causal negative control, plus the directly touched fetch/composition and state-bound checks.
- **After each plan wave:** Run the affected focused PPU/state/DMA/model groups, including the new Phase 27 cases. Keep the command scoped; the integrated suite is Phase 28's exact-final-head gate.
- **Before `$gsd-verify-work`:** Run the Phase 27 scoped gate and its negative controls. Record the exact command and result in phase evidence.
- **Feedback latency:** No aggregate runtime is established yet; gather it from the first focused execution and keep checks bounded by existing per-test limits.

---

## Per-Requirement Verification Map

The planner assigns concrete plan/task IDs. Every row below must be represented by an executable task check before that task changes renderer behavior; a listed control is a requirement, not evidence that it already exists or passes.

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| Planner assigns | TBD | TBD | PPU-04 | T-27-01 | Bounded object fetch slots; raw transparency and rank/priority validated | unit | `build/tests/test_ppu <new-object-latch-case>` and its stale-plane reread negative | ❌ Wave 0 | ⬜ pending |
| Planner assigns | TBD | TBD | PPU-04 | T-27-01 | Reject malformed object metadata and preserve per-instance ownership | unit | `ctest --preset phase1 -R '^(<new-object-control>|state_semantic_bounds)$' --output-on-failure --no-tests=error` | ❌ Wave 0 | ⬜ pending |
| Planner assigns | TBD | TBD | PPU-04 | — | Use raw BG/OBJ indices for transparency and priority; choose rank before the winner's behind-BG flag | unit | `build/tests/test_ppu <new-object-composition-case>` and palette-shade/rank negative controls | ❌ Wave 0 | ⬜ pending |
| Planner assigns | TBD | TBD | PPU-05 | T-27-02 | Window restart drops stale BG FIFO data while preserving output X and object metadata | unit | `build/tests/test_ppu <new-window-restart-case>` and stale-FIFO/reset-X negatives | ❌ Wave 0 | ⬜ pending |
| Planner assigns | TBD | TBD | PPU-05 | T-27-02 | Object/window fetch progress changes transfer length through witnessed work, not a fixed deadline or summed penalty | unit | `build/tests/test_ppu <new-fetch-progress-case>` and fixed-duration/constant-stall negatives | ❌ Wave 0 | ⬜ pending |
| Planner assigns | TBD | TBD | PPU-05 | T-27-02 | Exactly 160 distinct visible outputs complete transfer once | unit | `build/tests/test_ppu <new-160-output-boundary-case>` and early/duplicate-output negatives | ❌ Wave 0 | ⬜ pending |
| Planner assigns | TBD | TBD | PPU-06 | T-27-03 | Single transfer-completion transition owns HBlank, STAT, LY and CPU access observations | integration | `build/tests/test_ppu <new-shifted-boundary-case>` plus affected timing/bus CTest cases | ❌ Wave 0 | ⬜ pending |
| Planner assigns | TBD | TBD | PPU-06 | T-27-03 | Transfer stalls preserve scanline cadence and LYC coincidence behavior | integration | `build/tests/test_ppu <new-stall-cadence-case>` plus mode/STAT partition checks | ❌ Wave 0 | ⬜ pending |
| Planner assigns | TBD | TBD | PPU-04, PPU-05 | T-27-04 | Save/load resumes pending object/window progress identically; invalid or omitted new fields reject before mutation | integration | `ctest --preset phase1 -R '^(<new-fetch-fork-case>|<new-omission-control>|state_semantic_bounds)$' --output-on-failure --no-tests=error` | ❌ Wave 0 | ⬜ pending |

Existing focused analogs to include when relevant are `ppu_fetch_window`, `ppu_fetch_palette`, `ppu_fetch_startup`, `ppu_fetch_fifo`, `ppu_fetch_partition`, `frame_composition_sprites`, `frame_composition_priority`, `ppu_timing_fetch`, `ppu_timing_modes`, `ppu_timing_stat`, `state_fetch_tracer`, and `state_semantic_bounds`. Existing cases are not fresh pass evidence.

---

## Wave 0 Requirements

- [ ] Derive independent object, ordinary-window-restart, and shifted-boundary event/pixel tables before changing renderer behavior. Include event origin, raw values, coordinates, fetch progress and relevant guest access.
- [ ] Register new focused positive/negative cases in `tests/CMakeLists.txt` and `tests/expected-tests.txt`; use the existing C17/CTest infrastructure without adding dependencies.
- [ ] Extend the private PPU observer only where an independent control cannot observe the required bounded fetch progress through existing seams.
- [ ] Define public save-state cuts and omission/hostile-state controls for each new continuation fact before treating it as serialized behavior.

---

## Manual-Only Verifications

All Phase 27 behaviors are software-observable through original project-owned guests, independent expected pixel/event tables, bus observations, and public save/load tests. No owner gameplay, screenshot reading, or physical-hardware test is required. Do not replay the historical Mooneye corpus or use excluded Mealybug images.

---

## Validation Sign-Off

- [ ] Every plan task has a focused automated verify command and a failure-direction/negative control.
- [ ] Sampling continuity is preserved; no three consecutive implementation tasks lack automated verification.
- [ ] Wave 0 completes before renderer behavior changes.
- [ ] No watch-mode flags are used.
- [ ] Phase 27 remains scoped; the integrated final-head suite runs only in Phase 28.
- [ ] `nyquist_compliant: true` is set only after the plan's verification coverage is confirmed.

**Approval:** pending execution of the documented controls
