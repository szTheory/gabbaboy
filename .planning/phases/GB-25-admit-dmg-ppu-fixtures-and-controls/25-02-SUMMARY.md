---
phase: GB-25-admit-dmg-ppu-fixtures-and-controls
plan: "02"
subsystem: testing
tags: [ppu, fixtures, mooneye, bounded-runner, report-validation]
requires: []
provides:
  - Four source-qualified and repeat-built Mooneye DMG PPU ROM inputs with pinned identities
  - An immutable admission check and bounded offline runner/report protocol
affects: [25-03, 25-04, 25-05, phase-26]
actuals:
  tokens: 50185
  tasks: 3
  commits: 6
plan_head_before: f5903b49850dab826c91f174d4d2538c88c0d654
plan_head_after: 7549c348c8dfc24d7aeb7665f0907295b63ff732
tech-stack:
  added: []
  patterns:
    - "Fixed source and payload allowlists delegate PPU admission to an immutable-revision checker"
    - "The external guest runner is a build-only C target; owned controls verify reporting without registering ROM runs in CTest"
key-files:
  created:
    - fixtures/ppu/NOTICES.txt
    - fixtures/ppu/payloads/mooneye/intr_2_mode3_timing.gb
    - fixtures/ppu/payloads/mooneye/intr_2_mode0_timing.gb
    - fixtures/ppu/payloads/mooneye/hblank_ly_scx_timing-GS.gb
    - fixtures/ppu/payloads/mooneye/intr_2_mode0_timing_sprites.gb
    - tests/scripts/reproduce-ppu-mooneye.sh
    - tests/test_ppu_corpus.c
  modified:
    - .gitignore
    - fixtures/ppu/manifest.json
    - fixtures/ppu/SOURCES.md
    - tests/CMakeLists.txt
    - tests/scripts/verify-fixture-admission.py
    - tests/scripts/verify-ppu-fixtures.py
key-decisions: []
patterns-established:
  - "Each active fixture binds source, license, model, build recipe, output digest, software protocol, and fixed budgets before execution"
  - "A guest result is accepted only at the first result marker with the complete expected register signature"
metrics:
  duration: 76min
  completed: 2026-12-03
  status: complete
status: complete
requirements-completed: []
coverage:
  - id: D1
    description: "Only four pinned Mooneye timing cases are active; the five Mealybug image cases remain separate exclusions with their unresolved reasons preserved."
    human_judgment: false
    verification:
      - kind: integration
        ref: "python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission --candidate-root . --stage source"
        status: pass
      - kind: integration
        ref: "python3 -I tests/scripts/verify-ppu-fixtures.py --check-admission --rev 7549c348c8dfc24d7aeb7665f0907295b63ff732"
        status: pass
  - id: D2
    description: "The four admitted ROM files have pinned source and notices, deterministic repeat-build evidence, and recorded sizes and SHA-256 digests."
    human_judgment: false
    verification:
      - kind: integration
        ref: "bash tests/scripts/reproduce-ppu-mooneye.sh --self-test-recipe"
        status: pass
      - kind: integration
        ref: "bash tests/scripts/reproduce-ppu-mooneye.sh --candidate-repeat-check"
        status: pass
      - kind: integration
        ref: "bash tests/scripts/reproduce-ppu-mooneye.sh --compare"
        status: pass
  - id: D3
    description: "A bounded offline runner validates admission and publishes truthful per-case results; owned controls prove full-signature success and reject a changed signature."
    human_judgment: false
    verification:
      - kind: integration
        ref: "cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu_corpus"
        status: pass
      - kind: integration
        ref: "python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-runner-tracer --runner build/tests/test_ppu_corpus"
        status: pass
      - kind: integration
        ref: "python3 -I tests/scripts/verify-fixture-admission.py --self-test"
        status: pass
      - kind: integration
        ref: "python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root ."
        status: pass
      - kind: integration
        ref: "python3 -I tests/scripts/verify-ppu-fixtures.py --check-admission --rev 7549c348c8dfc24d7aeb7665f0907295b63ff732"
        status: pass
---

# Phase 25 Plan 02: Four Mooneye Inputs and a Bounded Runner

## Summary

**Four pinned Mooneye PPU timing ROMs now have repeatable build identities and a bounded software runner, with all five Mealybug screenshot cases still excluded.**

## Performance

- **Duration:** 76 min
- **Started:** 2026-12-03T18:33:10Z
- **Completed:** 2026-12-03T19:49:11Z
- **Tasks:** 3
- **Files modified:** 13

## Accomplishments

- Qualified the exact four Mooneye source/helper closures, notices, model statements, software launch/result protocol, and finite execution budgets. Preserved the original nine-case 0/9 result as history and kept the five Mealybug image cases out of active totals because their image/font rights and CPU-B image provenance remain unresolved.
- Repeat-built four 32 KiB ROMs from pinned Mooneye and WLA-DX inputs. Two clean builds matched byte-for-byte; an independent rebuild matched the recorded output digests. The upstream font art was not copied: the sprite ROM uses the project-generated zero-filled, layout-preserving asset.
- Added immutable 4/4 admission and bounded C/Python runner/report controls. A project-owned guest passed only with the complete expected register signature, while a changed signature failed. The repository fixture gate admits only the fixed PPU file set and delegates validation to the PPU-specific checker.
- Kept external ROM execution out of this plan. The runner’s timing limits and result protocol are prepared for the explicit run plan; no Mooneye renderer result or physical-hardware claim is made. No gameplay or manual play test was needed for the source, rights, build, or owned-runner checks.

## Task Commits

1. **Task 1: Four-case source contract and immutable controls** — `288e160d` (`test(25-02): qualify licensed DMG PPU timing fixtures`)
2. **Task 2: Repeat-build and bind the four ROMs** — `a770fee6` (`test(25-02): repeat-build four Mooneye PPU fixtures`)
3. **Task 3: Bounded runner, admission, and report controls** — `7549c348` (`test(25-02): add bounded Mooneye runner`)

**Plan metadata commits:** `b4513cfa`, `40daebb0`, `e8fda2d3` record the exact ROM allowlist, required build target, repository admission gate, and narrow plan-size exception.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Explicitly allow the approved ROM paths through `.gitignore`**
- **Found during:** Task 2 (repeat-build outputs)
- **Issue:** The repository-wide `*.gb` rule hid the approved ROM outputs from Git.
- **Fix:** Added exceptions for exactly the four planned PPU ROM paths and recorded the necessary one-plan size exception.
- **Verification:** The repeated builds and independent `--compare` matched all four recorded payloads; extra PPU paths remain rejected.
- **Committed in:** `a770fee6` (with plan metadata in `b4513cfa`)

**2. [Rule 3 - Blocking] Add the test runner’s build-only CMake target**
- **Found during:** Task 3 (planned configure/build verification)
- **Issue:** The plan’s required `test_ppu_corpus` build command had no CMake target.
- **Fix:** Added a strict C17 target without adding the external corpus to CTest; the ordinary CTest registration remains for Plan 25-03.
- **Verification:** `cmake --preset phase1` and the target build passed.
- **Committed in:** `7549c348` (plan metadata in `40daebb0`)

**3. [Rule 3 - Blocking] Update the repository-wide PPU fixture gate**
- **Found during:** Task 3 (CMake configure)
- **Issue:** The existing gate only allowed the two source-stage PPU files and rejected the newly admitted payload inventory.
- **Fix:** Restricted it to the eight exact PPU metadata/history/payload paths and delegated semantic checks to immutable PPU admission validation. Other fixture/product rules and rejection controls remain intact.
- **Verification:** The repository self-test and check passed; an extra unqualified PPU ROM remains rejected.
- **Committed in:** `7549c348` (plan metadata in `e8fda2d3`)

**Total deviations:** 3 auto-fixed (Rule 3 - blocking)
**Impact on plan:** These changes were required for the approved outputs and planned verification command. They add no PPU case, renderer behavior, execution budget, or external CTest registration.

## Issues Encountered

- The source-only inventory check rejects payload files after Task 2 because that mode validates the pre-build source inventory. The new immutable `--check-admission` mode is the post-build check and passed on the committed revision.
- Initial sub-agent GSD staging hit the sandbox’s index-write restriction. The parent completed each already-authorized task using the standard GSD commit route; no raw Git staging fallback was used.

## Decisions Made

None — the execution preserved D-297’s four-case scope and deferred external ROM execution to Plan 25-05.

## Next Phase Readiness

Plan 25-02 is complete. Phase 25 remains in progress: Plan 25-03 owns control coverage and CTest inventory, Plan 25-04 owns distribution/offline checks, and Plan 25-05 owns the explicit bounded ROM run and its truthful ledger. PPU-01 and PPU-02 remain pending until their complete eligibility and execution evidence exists. Phase 26 must wait for the Phase 25 handoff.

---
*Phase: GB-25-admit-dmg-ppu-fixtures-and-controls*
*Plan: 02*
*Completed: 2026-12-03*

## Self-Check: PASSED

- Summary exists and GSD extracts the substantive one-liner.
- All six implementation and planning metadata commits are present in this branch's history.
- The three automated acceptance groups recorded above passed on the committed implementation; no external Mooneye ROM was executed.
