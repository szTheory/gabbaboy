---
phase: GB-28-continuation-performance-and-scope-qualification
plan: "05"
subsystem: testing
tags: [C17, CMake, CTest, Python, PPU, support]
requires:
  - phase: GB-28-01
    provides: Public save/load continuation evidence and witnessed cut origins
  - phase: GB-28-02
    provides: Pinned CGB software regression evidence
  - phase: GB-28-04
    provides: Bounded synthetic receipt controls and unchanged performance policy
provides:
  - Immutable source-bound Phase 28 PPU evidence report and final receipt contract
  - Current corpus and unreleased support wording for historical results and software limits
  - Focused production-parser controls and immutable report/support checks
affects: [GB-28-06 final qualification]
actuals:
  tokens: 24649
  tasks: 3
  commits: 2
plan_head_before: 8828286f99d07b0f88275a425707d048dd87fb91
plan_head_after: 37652ae173c7149fb45476d55effd2e22f8d6d85
commits: 2
tech-stack:
  added: []
  patterns:
    - Bounded standard-library Git blob reading and canonical path/mode/blob digest
    - Separate contract-only report validation from exact-final-head measured receipts
key-files:
  created:
    - tests/scripts/verify-ppu-qualification.py
    - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md
  modified:
    - tests/scripts/verify-support-ledger.py
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
    - docs/ppu-corpus.md
    - docs/support/unreleased.md
key-decisions:
  - Keep the four-case Phase 25 result historical at its exact implementation revision and preserve its non-pass status.
  - Keep mutable GSD progress files outside the report digest so required plan bookkeeping cannot stale the report.
  - Keep PPU-07–PPU-10 unqualified at the final head until the separate exact-head receipt exists.
patterns-established:
  - Validate report claims and source identities from immutable Git blobs, with causal in-memory rejection controls.
  - Bind final raw artifacts to the measured receipt by relative path and SHA-256 without running producers in the checker.
requirements-completed: []
coverage:
  - id: D1
    description: The report checker binds source and historical evidence and refuses false final qualification claims.
    requirement: PPU-10
    human_judgment: false
    verification:
      - kind: unit
        ref: python3 -I tests/scripts/verify-ppu-qualification.py --self-test at commit 37652ae173c7149fb45476d55effd2e22f8d6d85; 3 positives and 21 rejection controls passed
        status: pass
      - kind: integration
        ref: python3 -I tests/scripts/verify-ppu-qualification.py --check-contract --rev 37652ae173c7149fb45476d55effd2e22f8d6d85
        status: pass
  - id: D2
    description: Current corpus and support pages retain the exact historical failures, exclusions, accepted gaps, and software-only limits.
    requirement: PPU-10
    human_judgment: false
    verification:
      - kind: integration
        ref: python3 -I tests/scripts/verify-support-ledger.py --check-ppu-unreleased --rev 37652ae173c7149fb45476d55effd2e22f8d6d85
        status: pass
  - id: D3
    description: Contract and control tests are registered in CMake and the expected-test inventory.
    requirement: PPU-10
    human_judgment: false
    verification:
      - kind: unit
        ref: python3 -I tests/scripts/verify-ppu-qualification.py --self-test at commit 37652ae173c7149fb45476d55effd2e22f8d6d85 validates both registrations
        status: pass
duration: 36min
completed: 2026-12-06
status: complete
metrics:
  duration: 36min
  files: 7
---

# Phase GB-28 Plan 05: Source-Bound PPU Evidence Summary

**The source-bound report preserves the historical 4/4-executed, 0/4-passed corpus result and keeps final qualification pending its separate measured receipt.**

## Performance

- **Duration:** about 36 minutes; start estimated from the prior plan handoff timestamp.
- **Started:** approximately 2026-12-06 16:37 UTC.
- **Completed:** 2026-12-06 17:13 UTC.
- **Tasks:** 3, including the read-only final task.
- **Files modified:** 7.

## Accomplishments

- Added a bounded immutable report checker with a canonical 52-path source/mode/blob digest, historical corpus authority, exact Mealybug exclusions, source-origin mapping, and a separate final receipt contract.
- Added the unreleased-only support checker mode and registered bounded contract/control tests without changing versioned or released support ledgers.
- Updated current documentation with the four exact historical outcomes and consumed-work values, five exclusions and reasons, accepted v0.4 gaps, the unreplayed Acid2 result, and software-only claim limits.

## Task Commits

1. **Task 1: Reject false qualification claims through an immutable report/checker path** — `2ee0fbd9` (`feat`).
2. **Task 2: Publish exact historical outcomes and current software evidence limits** — `37652ae1` (`docs`).
3. **Task 3: Verify the committed report and current support contract read-only** — no source commit.

The separate GSD metadata commit is created after this summary and captures the summary plus phase tracking updates.

## Files Created/Modified

- `tests/scripts/verify-ppu-qualification.py` — immutable source/report validation, causal controls, and exact-head receipt validation.
- `tests/scripts/verify-support-ledger.py` — current unreleased PPU validation bridge; tagged ledger paths remain unchanged.
- `tests/CMakeLists.txt`, `tests/expected-tests.txt` — bounded report contract and control registration.
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md` — source-bound evidence record and not-collected final receipt contract.
- `docs/ppu-corpus.md`, `docs/support/unreleased.md` — exact historical results, exclusions, evidence origins, and scope limits.

## Decisions Made

- Preserve the exact Phase 25 source revision, four case outcomes, five exclusions and their reasons, and nonzero historical disposition. No corpus was rerun.
- Keep the contract-only check separate from final qualification; PPU-07–PPU-10 remain unqualified until the final exact-head receipt is collected and validates.
- Exclude mutable active GSD progress files from the report digest because required plan bookkeeping changes them after the report commit; immutable v0.4 archives and implementation/evidence inputs remain source-bound.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Keep the report digest stable across GSD progress updates**

- **Found during:** Task 1.
- **Issue:** Binding active `.planning/STATE.md`, `.planning/ROADMAP.md`, and `.planning/REQUIREMENTS.md` would make the committed report fail immutable validation after the plan's required tracking updates.
- **Fix:** Removed those mutable progress files from the evidence-input allowlist. The checker still binds implementation, expectations, historical records, immutable v0.4 archives, support pages, tests, workflows, and the report's task plans.
- **Files modified:** `tests/scripts/verify-ppu-qualification.py`, `28-EVIDENCE.md`.
- **Verification:** Production-parser self-test and both immutable Task 3 checks passed.
- **Committed in:** `2ee0fbd9` and `37652ae1`.

**Total deviations:** 1 auto-fixed correctness issue. No scope, resource, or phase boundary changed.

## Checks

- Task 1 self-test and post-commit tracer rerun passed: 2 positive paths and 18 rejection controls.
- Task 2 production-parser self-test passed: 3 positive paths and 21 rejection controls.
- Task 3 `--check-contract --rev 37652ae173c7149fb45476d55effd2e22f8d6d85` passed against the committed source tree.
- Task 3 `--check-ppu-unreleased --rev 37652ae173c7149fb45476d55effd2e22f8d6d85` passed against the same commit.
- A placeholder/stub scan found no TODO, FIXME, placeholder, or “coming soon” text in the files changed by this plan.
- No full integrated suite, external ROM rerun, real Cachegrind qualification, hardware action, phase-level verification, or requirement completion was performed.

## Next Plan Readiness

Plan 28-06 can extend the source allowlist with its collector and final registrations, then freeze the final report head before its own measured suite and cost qualification. The committed contract and support checks are ready. No owner gameplay or hardware action is needed; this plan makes no final-head qualification claim.

---
*Phase: GB-28-continuation-performance-and-scope-qualification*
*Completed: 2026-12-06*

## Self-Check: PASSED

- Summary exists and its coverage classifier reports all three deliverables auto-covered.
- Task commits `2ee0fbd9` and `37652ae1` are ancestors of the current plan head.
