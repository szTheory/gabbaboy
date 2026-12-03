---
phase: "GB-25"
slug: "admit-dmg-ppu-fixtures-and-controls"
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-12-02"
---

# Phase GB-25 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | CMake/CTest, project-owned C17 tests, and Python standard library checkers |
| **Config file** | `tests/CMakeLists.txt`; repository preset `phase1` |
| **Quick run command** | Focused Phase 25 CTest names, fixed in `25-01-PLAN.md` after planning |
| **Full suite command** | `cmake --preset phase1 && cmake --build --preset phase1 && ctest --preset phase1 --output-on-failure --no-tests=error` |
| **Estimated runtime** | Establish from bounded focused runs; do not invent a runtime estimate |

---

## Sampling Rate

- **After every task commit:** Run the focused checker or CTest cases covering that task.
- **After every plan wave:** Run the focused Phase 25 integration selection.
- **Before `$gsd-verify-work`:** Run the configured Phase 25/full preset gate and inspect the complete nine-row result ledger, including renderer failures.
- **Max feedback latency:** Each fixture execution has a finite per-case budget recorded in the manifest; no wall-clock estimate is asserted here.

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| TBD | 01 | 1 | PPU-01 | — | Exact fixed inventory, path containment, rights and identity fail closed | integration | Defined by the plan's manifest/admission checker | ❌ W0 | ⬜ pending |
| TBD | 01 | 1 | PPU-02 | — | Every fixed ID remains in the ledger; strict bounded parsing and atomic report | integration | Defined by the plan's runner/control CTests | ❌ W0 | ⬜ pending |
| TBD | 01 | 1 | PPU-01, PPU-02 | — | Known pass and changed-output, invalid, wrong-model, missing, timeout controls discriminate outcomes | integration | Defined by the plan's named protocol-control CTests | ❌ W0 | ⬜ pending |
| TBD | 01 | 1 | PPU-01 | — | CPU/timer-only Mooneye policy and installed-package boundary remain intact | automated | Existing focused admission/package checks selected by the plan | ✅ baseline | ⬜ pending |

The planner must replace `TBD` and command descriptions with each task's concrete test name and runnable command. Keep protocol-control CTests visibly separate from renderer-result tests.

---

## Wave 0 Requirements

- [ ] Define the exact nine-ID inventory and strict, bounded schema while preserving the existing CPU/timer-only Mooneye admission contract.
- [ ] Resolve exact source closure, rights/notices, model applicability, toolchain/build recipe, ROM/reference bytes, boot/capture protocol, and finite budgets. Any unresolved required case remains present but ineligible and blocks the Phase 26 handoff pending rescope.
- [ ] Add pinned fixtures/notices only after those rights and identity gates pass; keep them in source archives and out of installed consumer packages.
- [ ] Add narrowly scoped packed-grayscale PNG handling and corruption, format, and bounds controls.
- [ ] Add the atomic per-case ledger and protocol controls for known pass, changed output, invalid, wrong-model, missing, and timeout outcomes.

---

## Manual-Only Verifications

All phase behaviors should have automated checks. Source/license review may require human judgment, but the plan must make the review evidence and explicit stop/rescope decision part of the repository record; do not substitute a manual visual test for the ledger and parser controls.

---

## Validation Sign-Off

- [ ] Every planned task has an `<automated>` verification or an explicit Wave 0 dependency.
- [ ] Sampling continuity: no three consecutive tasks without automated verification.
- [ ] Wave 0 covers new checker/runner references before they are used.
- [ ] No watch-mode flags.
- [ ] `nyquist_compliant: true` only after implementation validation establishes every required check.

**Approval:** pending planning and implementation.
