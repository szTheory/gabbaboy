---
phase: "26"
slug: "fetch-latched-dmg-pixels"
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-12-04"
---

# Phase 26 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | Existing C assertion executables, CTest, and Python standard-library contract checkers |
| **Config file** | `CMakePresets.json`, `tests/CMakeLists.txt` |
| **Quick run command** | `cmake --build --preset phase1 --target test_ppu test_state_codec test_state_fork && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(frame_composition_bg|frame_composition_window|ppu_timing_fetch|ppu_timing_partition|state_identity|state_semantic_bounds|state_portable_pins|state_pin_controls|state_pin_planning)$'` |
| **Phase regression command** | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(frame_composition_bg|frame_composition_window|ppu_timing_fetch|ppu_timing_partition|state_identity|state_semantic_bounds|state_portable_pins|state_pin_controls|state_pin_planning)$'` plus the new PPU fetch-latch and state-fork controls added by the plans |
| **Estimated runtime** | Not measured for this focused set; record it on the first run rather than assuming a duration. |

---

## Sampling Rate

- **After every task commit:** Run the task's focused build/test/check command, including its negative control.
- **After every plan wave:** Run the phase regression command above plus all newly registered Phase 26 controls.
- **Before `$gsd-verify-work`:** Run the final focused Phase 26 regression and state-compatibility checks at the candidate commit.
- **Feedback latency:** Measure during the first focused run; no timing claim is made in advance.

---

## Per-Task Verification Map

The planner must replace these behavior-level rows with concrete plan/task IDs and exact newly added controls. The commands below are existing baseline registrations, not evidence that the new behavior already passes.

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| Planned task | Planned plan | Planned wave | PPU-03 | T-26-SC | Address arithmetic, stage domains, and FIFO bounds stay validated | integration | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_timing_fetch|ppu_timing_partition)$'` plus independent stage-boundary controls | Baseline exists; new controls pending | ⬜ pending |
| Planned task | Planned plan | Planned wave | PPU-03 | T-26-SC | Later map/plane writes cannot alter bytes already sampled into queued pixels | integration | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(frame_composition_bg|ppu_timing_fetch)$'` plus causal before/after controls | Baseline exists; new controls pending | ⬜ pending |
| Planned task | Planned plan | Planned wave | PPU-03 | T-26-SC | Startup/fine-scroll and current window data selection match independent pixels/timestamps | integration | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(frame_composition_bg|frame_composition_window|ppu_timing_partition)$'` plus hand-authored expectations | Baseline exists; new controls pending | ⬜ pending |
| Planned task | Planned plan | Planned wave | PPU-03 | T-26-SC | Partial fetch/FIFO state resumes identically; invalid/incompatible state is rejected before mutation | integration | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_identity|state_semantic_bounds|state_portable_pins|state_pin_controls|state_pin_planning)$'` plus new fetch-stage fork cuts | Baseline exists; new controls pending | ⬜ pending |

---

## Wave 0 Requirements

- Existing C/CTest and standard-library checker infrastructure covers this phase; plans must extend it with independent fetch, scroll, FIFO, and continuation expectations and causal negative controls.
- Add focused CTest registrations for every new control. Do not derive expected pixels/timestamps from the production renderer or use an external ROM result as a pixel oracle.

---

## Manual-Only Verifications

All in-scope software behavior has automated verification. No gameplay or screenshot review is required. Physical DMG hardware measurement is outside Phase 26 and the authorized v0.5 scope.

---

## Validation Sign-Off

- [ ] Every plan task has an automated verify command or a declared Wave 0 dependency.
- [ ] Every deliverable has a causal negative control.
- [ ] Focused tests cover fetch causality, scroll/startup, window data ownership, state continuation, and version rejection.
- [ ] New state fields are checked before application and omitted/corrupt variants refuse without destination mutation.
- [ ] No watch-mode flags.
- [ ] Measure focused feedback latency; update the recorded value from actual execution.
- [ ] `nyquist_compliant: true` set only after validation is complete.

**Approval:** Pending plan and validation review.
