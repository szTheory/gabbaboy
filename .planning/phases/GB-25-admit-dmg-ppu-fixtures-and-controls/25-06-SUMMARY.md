---
phase: GB-25-admit-dmg-ppu-fixtures-and-controls
plan: "06"
subsystem: testing
tags: [ppu, ctest, planning-labels, state-forks]

requires:
  - phase: GB-25-admit-dmg-ppu-fixtures-and-controls
    provides: Committed PPU evidence, finite execution ledger, and prior complete-suite failure inventory
provides:
  - Exact historical notice/source alternatives and causal refusals
  - Exact PPU planning-mode classification and retention coverage for executing v0.5 state
  - Immutable metadata-only PPU inventory separate from the unchanged 153-case state-fork corpus
  - Passing complete ordinary-suite result with the exact compatibility base
affects: [Phase 25 closeout, planning hygiene, state-fork inventory, CTest]

actuals:
  tokens: 21058
  tasks: 3
  commits: 6
  plan_head_before: 749b7b31fb6d59dc84df0c4e9f7424a92d701b94
  plan_head_after: 6968b422d550be35e01f32dafcfcc5c5a6903cad

tech-stack:
  added: []
  patterns: [Bounded immutable Git blob reads, exact CTest argv classification, metadata-only fixture inventory]

key-files:
  created:
    - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/.continue-here.md
  modified:
    - tests/scripts/verify-diagnostic-evidence.py
    - tests/scripts/verify-workflow-policy-coverage.py
    - tests/scripts/verify-no-phase-paths.py
    - tests/scripts/verify-planning-labels.py
    - tests/scripts/verify-planning-hygiene.py
    - tests/scripts/verify-state-forks.py
    - tests/data/state-forks.json
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
    - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-PLAN-COVERAGE.md
    - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-EVIDENCE.md
    - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-VALIDATION.md
    - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-CONTINUE.md

key-decisions:
  - "Keep all four PPU ROM identities and five exclusions in metadata; preserve the existing 153-case continuation work list and do not rerun the ROMs."
  - "Correct only the ignored GBB_STATE_PIN_BASE_REV cache value to the immutable release disposition base."

patterns-established:
  - "Validate only exact known PPU checker modes; unknown or malformed command arguments remain conservatively classified as planning readers."
  - "Read pinned manifest and payload blobs with byte caps and finite Git subprocess timeouts."

requirements-completed: [PPU-01, PPU-02]

coverage:
  - id: D1
    description: "Historical D-209 inputs and the exact Phase 25 notice/checker alternatives retain byte pins and causal refusals."
    requirement: PPU-01
    human_judgment: false
    verification:
      - kind: integration
        ref: "Focused immutable-source CTests: v02_support_ledger, v02_support_ledger_controls, release_lifecycle_post_tag_recovery_controls, phase22_evidence_contract, phase22_evidence_controls, workflow_policy_coverage_controls; 6/6 passed."
        status: pass
  - id: D2
    description: "Planning labels follow exact PPU runtime modes, and active executing v0.5 state receives the same retained-v0.4 checks."
    human_judgment: false
    verification:
      - kind: integration
        ref: "planning_labels, planning_labels_controls, plan_cap, planning_hygiene_controls, and state_fork_inventory_controls; 5/5 passed."
        status: pass
      - kind: other
        ref: "verify-no-phase-paths.py --check --report and --self-test; verify-planning-labels.py --self-test; 21 path-lint controls and 50 label controls passed."
        status: pass
  - id: D3
    description: "The four PPU ROM identities and five exclusions are validated as metadata without entering the state-fork execution work list."
    requirement: PPU-02
    human_judgment: false
    verification:
      - kind: integration
        ref: "state_fork_inventory_controls: four active, five excluded, seven negative controls; continuation remains 153."
        status: pass
      - kind: integration
        ref: "Complete state_fork_ CTest dependency chain: 38/38 passed."
        status: pass
  - id: D4
    description: "The documented 0.4.0 compatibility base is used while the original non-pass PPU result and its immutable boundaries remain unchanged."
    human_judgment: false
    verification:
      - kind: integration
        ref: "state_pin_planning, state_portable_pins, and state_fork_inventory_controls; 3/3 passed after configuring with base 6c3ffafb0976e5832863976b1bc1786c88c33753."
        status: pass
      - kind: other
        ref: "verify-ppu-fixtures.py --check-evidence and --check-boundaries passed at implementation head 6968b422d550be35e01f32dafcfcc5c5a6903cad."
        status: pass
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error; 1,958 passed, 0 failed, 0 not run, exit 0."
        status: pass

duration: 92min
completed: 2026-12-04
status: complete
---

# Phase 25 Plan 06: Integration Gap Summary

**The retained notice, planning, state-fork, and compatibility checks now account for the PPU package, and all 1,958 ordinary tests pass without repeating the ROM run.**

## Performance

- **Duration:** about 92 minutes from the first Task 1 commit to this summary
- **Started:** 2026-12-04T01:00:24-05:00
- **Completed:** 2026-12-04T02:32:00-05:00
- **Tasks:** 3
- **Files modified:** 14, plus this summary

## Accomplishments

- Restored the exact source alternatives and repaired the notice-to-package validation path while preserving D-209 historical bytes and negative controls.
- Added strict planning-lane classification for the PPU checker, taught retained-plan checks about `status: executing`, and pinned the live-phase references to their measured count.
- Added bounded immutable metadata validation for the PPU manifest and all four payload identities, kept its five exclusions explicit, and preserved all 153 existing continuation cases without scheduling the PPU ROMs.
- Corrected the ignored local state-pin base to the exact 0.4.0 disposition, rebuilt, passed the state-fork and compatibility checks, and passed the fresh full 1,958-test suite.
- Revalidated the original non-pass ledger and preserved CPU/timer/core/CGB/v0.4 boundaries. The ledger remains 4/4 eligible and executed, 0/4 passed, unchanged at 6,828 bytes and SHA-256 `0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3`.

## Task Commits

1. **Task 1: Restore exact historical inputs and close the notice-to-package validation path** — `86b53372`, `a7663bf0`, `26b72950`.
2. **Task 2: Account for PPU metadata in planning and continuation test inventories** — `c47d3b80`, `6968b422`.
3. **Task 3: Repair the stale local baseline setting and verify the complete ordinary suite** — `26879bb8` (evidence and continuation records).

## Decisions Made

- PPU ROMs remain metadata-only for continuation checks; Phase 28 still owns their continuation qualification.
- The only compatibility setting changed was the ignored cache's `GBB_STATE_PIN_BASE_REV`; the format, behavior, golden and release disposition files were left unchanged.
- The one complete suite used the previously established permission required by a trusted validator's temporary Git worktree. A default-sandbox attempt was stopped at 595/1,958 before that control and is recorded as incomplete, not as a failure result.

## Issues Encountered

- The first Task 1 run had five of six selected tests pass; the remaining trusted-validator control was blocked from creating `.git/worktrees` in the default sandbox. Its isolated elevated rerun passed, and the six-test group is complete.
- The PPU inventory self-test initially expected the wrong rejection message for an excluded-case promotion. The production checker rejected the promotion correctly; the assertion was corrected and committed in `6968b422`.
- The first default-sandbox full-suite attempt was intentionally stopped before the known worktree control. The final complete elevated run passed all 1,958 tests in 2,498.65 seconds.

## User Setup Required

None. Source, rights, and evidence checks were performed from the pinned files and Git history; no game-playing observation was required.

## Next Phase Readiness

Plan 25-06 is complete, but Phase 25 still needs the parent-owned Plan 25-05 summary, automated UAT closure, phase verification, and protected PR/review/required-check/merge handoff. Phase 26 — Fetch-Latched DMG Pixels — remains unstarted until those gates finish. The original 0/4 renderer result remains explicit and unchanged.

---
*Phase: GB-25-admit-dmg-ppu-fixtures-and-controls*
*Completed: 2026-12-04*
