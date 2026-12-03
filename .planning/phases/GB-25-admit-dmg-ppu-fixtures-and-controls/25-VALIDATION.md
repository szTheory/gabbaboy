---
phase: "GB-25"
slug: "admit-dmg-ppu-fixtures-and-controls"
status: draft
nyquist_compliant: false
wave_0_complete: false
created: "2026-12-02"
---

# Phase GB-25 — Validation Strategy

> Planning refresh is inconclusive: the locked all-nine admission goal has no evidence-backed route in the current reviewed record. Execution remains stopped; this document records existing controls and missing validation, not a runnable replacement plan set.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | CMake/CTest, project-owned C17 tests, and Python standard library checkers |
| **Config file** | `tests/CMakeLists.txt`; repository preset `phase1` |
| **Existing source-control selection** | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_protocol_admission_controls|ppu_fixed_inventory)$'` |
| **Full suite command** | `cmake --preset phase1 && cmake --build --preset phase1 && ctest --preset phase1 --output-on-failure --no-tests=error` |
| **Current eligibility** | Mealybug 0/5; Mooneye 0/4; total 0/9 |
| **Runtime limits** | Existing admission controls have a 60-second CTest timeout; fixed-inventory controls have 30 seconds. External-case budgets remain unqualified. |

These commands are infrastructure references only. No verification command, build, ROM execution, or payload admission was run during this planning refresh. Historical checks belong to `25-01-SUMMARY.md`; they are not fresh final-head evidence. Source-control success proves rejection and identity preservation, not fixture admission, renderer correctness, or completion of PPU-01/PPU-02.

---

## Execution Stop and Sampling

25-01 Task 1 completed; Task 2 halted at source qualification; Task 3 never started. Preserve `25-01-PLAN.md` and `25-01-SUMMARY.md` unchanged. The original 25-02 through 25-05 records remain unstarted and blocked; no replacement tasks or waves were produced by this refresh. Their previous task/command map is withdrawn below. Do not resume them, verify the phase as complete, or start Phase 26.

Sampling for downstream tasks cannot be assigned until an owner-approved, evidence-backed route exists and replacement plans are reviewed. Full-suite success alone cannot open source/rights/model/build/boot/capture/budget gates. A future complete ledger must retain actual renderer failures and all nine required identities; a protocol-control pass must never substitute for a corpus result.

---

## Existing Verification and Historical Task Map

| Scope | Requirement | Threat Ref | Existing command | What it establishes | Status |
|-------|-------------|------------|------------------|---------------------|--------|
| 25-01 Task 1 | PPU-01, PPU-02 partial | T-25-01..03 | `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission` | Synthetic source/payload positives and hostile-input/refusal controls; retains fixed IDs | Historical pass; not rerun |
| Current source-only inventory | PPU-01, PPU-02 partial | T-25-01 | `python3 -I tests/scripts/verify-ppu-fixtures.py --check-inventory --candidate-root .` | Exact nine metadata rows and metadata-only tracked input boundary; no qualification assertion | Implemented; not run in refresh |
| 25-01 Task 2 | PPU-01 incomplete | T-25-01 | `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission --candidate-root . --stage source` | Candidate source qualification through an isolated immutable snapshot | Historical exit 1; blocking refusal at 0/9 |
| Historical immutable source gate | PPU-01 incomplete | T-25-01 | `python3 -I tests/scripts/verify-ppu-fixtures.py --check-source --rev 73fd983b0954bfc98485791414a0cf44e15f33cb` | Exact historical source record is incomplete | Historical exit 1; not rerun |
| 25-01 Task 3 | PPU-01 incomplete | T-25-01..03 | None scheduled | Reproduction/payload admission never started | Blocked |
| 25-02 through 25-05 | PPU-01, PPU-02 incomplete | No new threat allocation | None scheduled | No runnable replacement task set exists | Blocked; old task map withdrawn |

For existing self-tests and inventory checks, nonzero exit is failure; incomplete evidence must remain rejected. For the historical source gate, exit 1 demonstrates refusal, not qualification success. The immutable checker requires a full lowercase commit ID; `HEAD` is not an accepted revision argument. Future checks must bind the actual reviewed producing revision rather than substitute the historical commit above.

The current checker implements only source-stage audit/inventory controls. Its synthetic payload positive verifies committed-byte binding, not real fixture admission or execution. Result runner, PNG comparison, all six terminal-outcome controls, packaging controls, and executed baseline are not implemented by those source checks. No unsupported future CLI mode is a current validation command.

## Goal-Backward and Multi-Source Coverage Audit

| Source | Required item | Existing coverage / missing evidence | Planning disposition |
|--------|---------------|--------------------------------------|---------------------|
| GOAL | Reproducible, interpretable fixed DMG corpus | Source-only controls; no admitted bytes or executed results | Unreachable from current reviewed evidence; no complete plan set |
| GOAL | All required identities and nonzero eligible families | Nine IDs retained; Mealybug 0/5 and Mooneye 0/4 eligible | Blocking qualification gap |
| GOAL | Offline runner, hand-authored controls, separate result report | No external runner/complete ledger baseline | Blocked by admission gate |
| REQ PPU-01 | Complete source/rights/model/build/byte/boot/capture admission | Neither family qualifies; no payload admitted | Pending |
| REQ PPU-02 | Complete bounded ledger and outcome controls | Partial identity/refusal controls only | Pending |
| RESEARCH | Mealybug source/asset and CPU-B evidence | Font/image grants and CPU-B mapping absent; builder, boot, budgets unresolved | Missing information; cannot infer or waive |
| RESEARCH | Four Mooneye roots/helpers, startup, zero-font route | Source/rights/model/tool record exists; bootless profile, finite budgets, output identities unresolved | Static follow-up could inform only Mooneye; cannot close phase goal |
| RESEARCH | Standard-library, offline, bounded, atomic controls | Existing source checker establishes only its narrow contract | Preserve; downstream coverage missing |
| CONTEXT D-01 | Fixed nine IDs, CPU-B, no replacements | Code-owned inventory and metadata retain identities | Preserved; qualification incomplete |
| CONTEXT D-02 | Full qualification before downstream execution | Hard stop remains active | Preserved; prerequisites missing |
| CONTEXT D-03 | Evidence classes and truthful renderer results | Mealybug author-emulator and Mooneye author-attested classes retained; no GabbaBoy execution | Preserved; renderer outcomes absent |
| CONTEXT D-04 | Exact checked-in qualified bytes, notices, package boundaries | No payload admitted | Missing deliverable; blocked |
| CONTEXT D-05 | Explicit reproducibility, pinned tools, no ordinary-test dependencies | Reproduction never started; no new dependency | Missing deliverable; blocked |
| CONTEXT D-06 | Fixed ledger, per-family nonzero eligibility | Fixed source-audit rows retained; both eligible denominators zero | Missing result deliverable; blocked |
| CONTEXT D-07 | Strict bounded result protocol and six causal outcome controls | Source-refusal controls only | Missing result deliverable; blocked |

No deferred ideas are excluded from this audit: CONTEXT lists none. The bounded Mooneye static follow-up cannot supply Mealybug affirmative rights or its selected-image CPU-B mapping. More plan capacity does not resolve this missing information. Preserve five ordinary plan files and the sixth reserved gap slot; no phase split, cap increase, requirement change, or source-gate exception is proposed.

## Spec-Less Edge-Probe Assumptions

No SPEC exists. Preserve all four applicable edge-probe items as unresolved flagged assumptions: 4 applicable, 0 resolved, including 1 unclassified item. This refresh does not assign invented resolutions or silently exclude the unclassified item. No replacement plans exist to consume or discharge them; carry the complete probe record into the next owner-approved planning route.

---

## Wave 0 Requirements

- [x] Define the exact nine-ID inventory and strict, bounded source-audit schema while preserving the existing CPU/timer-only Mooneye admission contract. This is existing partial coverage, not complete result validation.
- [ ] Resolve exact source closure, rights/notices, model applicability, toolchain/build recipe, ROM/reference bytes, boot/capture protocol, and finite budgets. Any unresolved required case remains present but ineligible and blocks the Phase 26 handoff pending rescope.
- [ ] Add pinned fixtures/notices only after those rights and identity gates pass; keep them in source archives and out of installed consumer packages.
- [ ] Add narrowly scoped packed-grayscale PNG handling and corruption, format, and bounds controls.
- [ ] Add the atomic per-case ledger and protocol controls for known pass, changed output, invalid, wrong-model, missing, and timeout outcomes.

---

## Owner Decision and Security Boundary

The assistant completed the bounded source-only review; no gameplay check or owner-provided forensic work is needed. The five Mealybug cases remain blocked because the pinned evidence does not establish rights to redistribute the screenshots/embedded font or tie the `DMG-blob` screenshots to DMG-CPU-B. If the owner wants to move forward without that evidence, the required next step is a separate scope discussion that explicitly changes the corpus or evidence rules. Otherwise the current stop remains and no action is needed. No author contact, replacements, ROM build/execution, CGB/hardware claims, or weakened gates are authorized here.

Security enforcement remains active with applicable ASVS level 1 controls by analogy and high severity as blocking. Existing preserved 25-01 threats remain unchanged. Any future replacement plan must use fresh threat numbers after T-25-03 and retain T-25-SC; none are allocated by this inconclusive attempt. Preserve all v0.4 dispositions and both disabled automatic-advance flags.

---

## Validation Sign-Off

- [ ] If the owner chooses to change scope, the revised phase contract and requirement effects are reviewed and approved.
- [ ] Pending replacement tasks receive concrete verification, acceptance criteria, and failure direction after that decision.
- [ ] Wave 0 closes the missing qualification and result-control evidence before downstream work.
- [ ] `nyquist_compliant: true` only after implementation validation establishes every required check.

**Approval:** planning inconclusive; phase incomplete. No user action is needed to preserve the stop. If the owner wants a scope change, start it with `$gsd-discuss-phase 25`; do not run execution or completion commands.
