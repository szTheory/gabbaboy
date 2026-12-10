---
phase: GB-25-admit-dmg-ppu-fixtures-and-controls
plan: "05"
subsystem: testing
tags: [ppu, mooneye, evidence, baseline, integration]

requires:
  - phase: GB-25-admit-dmg-ppu-fixtures-and-controls
    provides: Four admitted fixtures, production runner/report controls, independent owned-pixel/timeline controls, and package/offline boundary evidence
provides:
  - One complete, immutable, source-bound execution ledger for the four admitted Mooneye cases
  - Truthful non-pass outcome and result classification, with all five Mealybug cases separate
  - Reproduction and evidence documentation that distinguishes author-attested expectations, project-owned controls, and software execution
  - Complete passing ordinary-suite result after the reserved Plan 25-06 integration corrections
affects: [Phase 25 closeout, PPU-01, PPU-02, Phase 26]

actuals:
  tasks: 2
  commits: 3
  plan_head_before: 54f338671f36ec2a8c7fbbdd31ff042dacfe1bf8
  plan_head_after: d6a2839a483138135c3622e0d340952b1ef108f5

tech-stack:
  added: []
  patterns:
    - Immutable report and source identity checks retain actual process status without converting a renderer failure to success
    - Complete non-pass observations remain separate from ordinary regression-suite results

key-files:
  created:
    - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-BASELINE.json
  modified:
    - tests/scripts/verify-ppu-fixtures.py
    - tests/scripts/verify-fixture-admission.py
    - docs/ppu-corpus.md
    - fixtures/ppu/LICENSE.txt
    - fixtures/ppu/SOURCES.md
    - THIRD_PARTY_NOTICES.md
    - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-EVIDENCE.md
    - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-VALIDATION.md
    - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-PLAN-EXCEPTION.md

key-decisions:
  - "Keep the one-shot corpus result as 4/4 eligible and executed, 0/4 passed; preserve two timeouts and two source-signature failures without rerun or inversion."
  - "Keep all five Mealybug cases excluded and retain the original 0/9 Plan 25-01 halt as historical evidence."
  - "Use the one reserved Plan 25-06 gap round to resolve integration findings; the first incomplete/failed ordinary-suite chronology remains disclosed."

requirements-completed: [PPU-01, PPU-02]

coverage:
  - id: exact-admission-and-run
    description: "Exactly the four pinned Mooneye cases have complete source, notice, model, build, ROM, runner, and finite-budget identities, and each has one retained execution row; the five Mealybug cases remain excluded."
    requirement: PPU-01
    human_judgment: false
    verification:
      - kind: integration
        ref: "verify-ppu-fixtures.py --check-admission at the producing revision; immutable --check-evidence at 6968b422d550be35e01f32dafcfcc5c5a6903cad."
        status: pass
      - kind: other
        ref: "25-BASELINE.json and 25-EVIDENCE.md bind the four admitted rows and five separate exclusions to the exact source, payload, model, build, runner, and budgets."
        status: pass
  - id: honest-renderer-observation
    description: "All four actual software outcomes and raw process statuses are retained as a complete non-pass observation; report validation does not turn the result into a renderer pass."
    requirement: PPU-02
    human_judgment: false
    verification:
      - kind: integration
        ref: "verify-ppu-fixtures.py --check-evidence and --check-boundaries at implementation head 6968b422d550be35e01f32dafcfcc5c5a6903cad."
        status: pass
      - kind: other
        ref: "Immutable baseline SHA-256 0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3; actual corpus and report-check exits are both 1, with two timeouts, two failures, and zero passes."
        status: pass
  - id: independent-controls-and-integration
    description: "Project-owned pixel/timeline and protocol controls remain distinct from the author-attested corpus, and all ordinary repository regressions pass after the reserved integration gap fixes."
    requirement: PPU-02
    human_judgment: false
    verification:
      - kind: integration
        ref: "Plan 25-03 protocol, owned-pixel, owned-boundary, and mutation controls; Plan 25-06 focused notice, planning, state-fork, and compatibility controls passed."
        status: pass
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error at 6968b422d550be35e01f32dafcfcc5c5a6903cad: 1,958 passed, 0 failed, 0 not run."
        status: pass
      - kind: other
        ref: "verify-ppu-fixtures.py --check-boundaries at 6968b422d550be35e01f32dafcfcc5c5a6903cad; CPU/timer/core, CGB, and v0.4 boundaries retained."
        status: pass

duration: 81min
completed: 2026-12-04
status: complete
---

# Phase 25 Plan 05: One-Shot PPU Baseline Summary

**The four admitted ROMs were executed once and produced a complete non-pass software observation; the ordinary regression suite now passes after the reserved integration repair.**

## Accomplishments

- Ran the exact four-case Mooneye corpus once at implementation revision `9e7458fdf93b458786cc3b2abf35aa74cb0f75f1`. All four cases were eligible and executed. Two timed out and two reported the source failure signature; none passed. The raw run and report checker both returned 1, and no corpus rerun was made.
- Preserved the exact 6,828-byte ledger with SHA-256 `0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3`. The five Mealybug cases remain separate exclusions, and the old 0/9 Plan 25-01 halt remains historical.
- Added immutable report/claim controls and clarified reproduction, licensing, model, and evidence limits. The report validator accepts the complete non-pass record as truthful evidence without claiming renderer correctness.
- The initial ordinary suite exposed cross-phase fixture, planning, and compatibility contracts. Those were resolved within the reserved Plan 25-06 gap round; the exact initial failure inventory remains preserved in `25-EVIDENCE.md` and `25-VALIDATION.md`.
- After those repairs, configure/build and the complete ordinary suite passed at `6968b422d550be35e01f32dafcfcc5c5a6903cad`: 1,958 tests passed, none failed, and none were left unrun. The corpus was not rerun.

## Task Commits

1. **Task 1: Publish the source-bound baseline and actual exit status** — `4e856607`, `7e6618d0`.
2. **Task 2: Record ordinary-suite evidence and the protected handoff boundary** — `d6a2839a`.

## Phase Boundary

Plan 25-05 and its gap repair are complete. Phase 25 still requires generated UAT closure, phase-level verification, and the separate protected PR/review/required-check/merge handoff. The 0/4 renderer result remains visible and does not block accurate admission/protocol claims, but Phase 26 must retain it as an implementation target rather than treating the ordinary suite as a renderer pass.
