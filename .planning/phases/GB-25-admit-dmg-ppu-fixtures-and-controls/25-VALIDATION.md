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
| **Quick run command** | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^ppu_protocol_'` |
| **Full suite command** | `cmake --preset phase1 && cmake --build --preset phase1 && ctest --preset phase1 --output-on-failure --no-tests=error` |
| **Estimated runtime** | Establish from bounded focused runs; do not invent a runtime estimate |

---

## Sampling Rate

- **After every task commit:** Run the focused checker or CTest cases covering that task.
- **After every plan wave:** Run the focused Phase 25 integration selection.
- **Before `$gsd-verify-work`:** Run the configured full preset gate and inspect the complete nine-row ledger. All protocol and unrelated regressions must pass. Only the unwrapped `ppu_corpus_result` may remain red when its complete validated ledger records actual current-renderer failures; retain that failure and do not mark the corpus green.
- **Max feedback latency:** Each fixture execution has a finite per-case budget recorded in the manifest; no wall-clock estimate is asserted here.

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Threat Ref | Secure Behavior | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|------------|-----------------|-----------|-------------------|-------------|--------|
| 25-01-01 | 01 | 1 | PPU-01, PPU-02 | T-25-01..03 | Exact fixed inventory and bounded audit | integration | `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission` | ❌ Plan01 | ⬜ pending |
| 25-01-02 | 01 | 1 | PPU-01 | T-25-01 | Complete affirmative source/rights/model evidence from current candidate | integration | `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission --candidate-root . --stage source`; postcommit source check gates Task 3 | ❌ Plan01 | ⬜ pending |
| 25-01-03 | 01 | 1 | PPU-01 | T-25-01..03 | Committed source gate, then exact reproduction/byte admission | integration | Precondition: `--check-source --rev HEAD`; verify: reproduction `--self-test fixtures/ppu` and admission `--self-test-admission --candidate-root . --stage admission` | ❌ Plan01 | ⬜ pending |
| 25-02-01 | 02 | 2 | PPU-02 | T-25-04..05 | Committed admission gate before bounded atomic report tracer | integration | Precondition: `--check-admission --rev HEAD`; verify: `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-runner-tracer --runner build/tests/test_ppu_corpus` | ❌ Plan02 | ⬜ pending |
| 25-02-02 | 02 | 2 | PPU-02 | T-25-04..05 | Full inventory and source-qualified result protocol | integration | `ctest --preset phase1 --no-tests=error -R '^ppu_protocol_runner_controls$'` | ❌ Plan02 | ⬜ pending |
| 25-03-01 | 03 | 3 | PPU-02 | T-25-06 | All six causal terminal outcomes | integration | `ctest --preset phase1 --no-tests=error -R '^ppu_protocol_outcome_controls$'` | ❌ Plan03 | ⬜ pending |
| 25-03-02 | 03 | 3 | PPU-02 | T-25-06..07 | Hostile parser/count/publication rejection | integration | `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-protocol` | ❌ Plan03 | ⬜ pending |
| 25-04-01 | 04 | 4 | PPU-01 | T-25-08..09 | Archive/install boundaries | integration | `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-packaging` | ❌ Plan04 | ⬜ pending |
| 25-04-02 | 04 | 4 | PPU-01, PPU-02 | T-25-08 | Offline and CPU/timer preservation | integration | `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-boundaries` | ❌ Plan04 | ⬜ pending |
| 25-05-01 | 05 | 5 | PPU-01, PPU-02 | T-25-10 | Exact current evidence candidate and immutable source binding | integration | `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-evidence --candidate-root .` | ❌ Plan05 | ⬜ pending |
| 25-05-02 | 05 | 5 | PPU-01, PPU-02 | T-25-10 | Committed evidence gate before full suite and raw corpus accounting | integration | Precondition: `--check-evidence --rev HEAD`; full suite command above; inspect exact result membership and ledger | ✅ existing infrastructure | ⬜ pending |

Concrete full command lines live in the corresponding PLAN verify blocks. Every new CLI reference is created by its own task before verification; later plans depend on that task. Keep protocol-control CTests visibly separate from renderer-result tests.

The executor verifies before committing each task. Candidate-aware self-tests snapshot the exact current allowlisted output bytes into bounded isolated Git fixtures, validate those immutable revisions and paired mutations, then clean up. They do not mutate live history/index. The next task repeats each production check against the normal live task commit as an automatic precondition: source before reproduction, admission before fixture consumption, and evidence before finalization. A previous live HEAD is never substituted for the producing task's new artifacts.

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
