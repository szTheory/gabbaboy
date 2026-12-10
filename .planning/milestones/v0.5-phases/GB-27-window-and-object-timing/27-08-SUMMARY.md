---
phase: GB-27-window-and-object-timing
plan: "08"
subsystem: ppu-evidence
tags: [DMG, PPU, immutable-evidence, CMake, CTest]

# Dependency graph
requires:
  - phase: GB-27-window-and-object-timing
    provides: "Plan 27-07 combined 2/2 schema, focused PPU/state controls, and exact compatibility pins"
provides:
  - "Exact-source local evidence report with positive and causal-negative controls"
  - "Immutable evidence checker, self-test, and registered focused CTest controls"
  - "Conservative Phase 27 source audit, validation map, and Phase 28 handoff"
affects: [GB-27-window-and-object-timing, GB-28-continuation-performance-scope]

# Actuals measured from the plan ledger and realized diff (#2632, #3968)
actuals:
  tokens: 28640
  tasks: 2
  commits: 12
commits: 12
plan_head_before: 250e77344857b64a559f069029c6996dacd796b2
plan_head_after: 09f7b58a58ff3b49c99f56744b49ce30adab7f76

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Bind local evidence to exact source, expectation, summary, and focused-test identities"
    - "Exercise evidence rejection paths with causal corruption controls"

key-files:
  created:
    - .planning/phases/GB-27-window-and-object-timing/27-EVIDENCE.md
  modified:
    - tests/scripts/verify-ppu-fixtures.py
    - tests/scripts/verify-state-mutants.py
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
    - .planning/phases/GB-27-window-and-object-timing/27-EXPECTATIONS.md
    - .planning/phases/GB-27-window-and-object-timing/27-VALIDATION.md
    - .planning/phases/GB-27-window-and-object-timing/27-SOURCE-AUDIT.md

key-decisions:
  - "Keep local DMG software evidence separate from historical external-suite and hardware evidence."
  - "Preserve D-297 and D-298; leave integrated final-head qualification to Phase 28."
  - "Keep PPU-04, PPU-05, and PPU-06 incomplete pending their later evidence gates."

patterns-established:
  - "Evidence checker reads immutable committed source and rejects identity or scope drift."
  - "Focused evidence controls are registered and included in the exact scoped CTest selection."

requirements-completed: []
coverage:
  - id: D1
    description: "Immutable current-source evidence report distinguishes local controls, history, and hardware claims."
    human_judgment: false
    verification:
      - kind: unit
        ref: "python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-object-evidence (13 controls)"
        status: pass
      - kind: other
        ref: "python3 -I tests/scripts/verify-ppu-fixtures.py --check-object-evidence --rev 09f7b58a58ff3b49c99f56744b49ce30adab7f76"
        status: pass
  - id: D2
    description: "Phase 27 focused pixel, progress, boundary, and state positives and causal negatives pass."
    human_judgment: false
    verification:
      - kind: integration
        ref: "Focused Phase 27 CTest selection recorded in 27-VALIDATION.md; 64/64 tests passed."
        status: pass
  - id: D3
    description: "The supported software-model scope, unresolved probes, and later Phase 28 qualification boundary are explicit."
    human_judgment: false
    verification:
      - kind: other
        ref: "Immutable evidence checker plus 27-SOURCE-AUDIT.md and 27-VALIDATION.md scope review."
        status: pass

# Metrics
duration: 55min
completed: 2026-12-05
status: complete
---

# Phase 27 Plan 08: Focused Evidence and Automated Handoff Summary

**Exact-source local evidence now binds Phase 27's focused DMG timing controls and conservative claims, while integrated qualification remains reserved for Phase 28.**

## Performance

- **Duration:** 55 min
- **Started:** 2026-12-05T17:06:44Z
- **Completed:** 2026-12-05T18:01:07Z
- **Tasks:** 2
- **Files modified:** 7

## Accomplishments

- Added immutable evidence checking and a 13-control self-test covering exact source identities, authored expectations, prior summaries, test inventory, scope, and causal corruption cases.
- Recorded qualified local evidence: the focused CTest selection passed 64/64 tests, with output digest `21663ab732312ab384093b495d7d4027aa5dc60753774836491487b913489bba`.
- Updated the validation and source-audit records with measured task/test/threat mapping, bounded claims, unresolved probes, and the later Phase 28 qualification boundary.
- Preserved D-297/D-298. PPU-04 and PPU-05 remain Gaps Found; PPU-06 remains Pending. No requirement status was changed.

## Focused Gate

The native execute-plan init/resume gate passed. The RED control failed specifically on the new source-identity assertion, and the native TDD evidence checker accepted that result. After implementation, the self-test passed 13/13 controls and the immutable checker accepted the qualified evidence at the final plan-code head (`09f7b58a`).

The focused gate was run at the recorded implementation revision `2b5dba27dcf1a33cc2803df1e78b91187b0754a0`:

```text
cmake --preset phase1 -DGBB_STATE_PIN_BASE_REV=cd722b8e9b8fccdef1e4e196f0ceef12b020abbd
cmake --build --preset phase1 --target test_ppu test_dma test_state_codec test_state_fork test_state_fork_mutant
ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_object_.*|ppu_window_(restart|restart_controls|object|object_controls)|ppu_output_160(_controls)?|ppu_shared_boundary(_controls)?|ppu_stall_cadence(_controls)?|dma_ppu_shifted_boundary(_controls)?|ppu_fetch_(window|palette|startup|fifo|partition|controls|mutant_controls)|ppu_owned_(pixel|boundary)_controls|frame_composition_(bg|window|sprites|priority)|ppu_timing_(fetch|modes|stat|lcd|partition)|dma_(ppu_overlap|oam_entry39|oam_entry39_reset|active_mode_matrix|ppu_cpu_collision|ppu_word_boundaries)|state_object_(tracer|bounds)|state_fetch_.*|state_identity|state_semantic_bounds|state_canonical|state_format_contract|state_field_census|state_field_census_controls|state_codec_mutant_controls|state_reachable_saveable_dmg|state_reachable_saveable_cgb|state_pin_planning|state_portable_pins|state_pin_controls|state_slice_invariance|state_fork_inventory_controls)$'
python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-object-evidence
python3 -I tests/scripts/verify-ppu-fixtures.py --check-object-evidence --rev 09f7b58a58ff3b49c99f56744b49ce30adab7f76
```

The two stale mutation-control source anchors discovered on the first full focused run were corrected and then passed a targeted 2/2 retest. The complete focused gate subsequently passed 64/64. No historical ROM or Mealybug execution, gameplay, physical-hardware check, manual owner UAT, full preset, or integrated Phase 28 qualification ran.

## Task Commits

The plan ledger measures 12 plan-scoped commits (`250e77344857b64a559f069029c6996dacd796b2` through `09f7b58a58ff3b49c99f56744b49ce30adab7f76`):

1. `207d1b1b` — test(GB-27-08): add failing source identity control
2. `c31d2a04` — feat(GB-27-08): bind immutable object evidence
3. `55e12c4e` — fix(GB-27-08): bind Phase 25 source revision
4. `6af9a706` — docs(GB-27-08): record immutable implementation evidence
5. `82a28321` — fix(GB-27-08): canonicalize evidence rendering
6. `ea191952` — docs(GB-27-08): refresh implementation evidence bindings
7. `5e92dc58` — test(GB-27-08): register object evidence controls
8. `69241afd` — fix(GB-27-08): refresh focused mutant seeds
9. `2b5dba27` — fix(GB-27-08): match actual CTest summary
10. `fde5ee59` — docs(GB-27-08): reconcile focused source coverage
11. `d9463b5c` — docs(GB-27-08): qualify focused local evidence
12. `09f7b58a` — docs(GB-27-08): sign off immutable validation

## Decisions Made

- The report binds the Phase 26 report-tree identity separately from the preserved D-298 continuation evidence and source identities.
- The Phase 25 field binds the baseline producer revision, not an external Mooneye source revision.
- The report and audit claim only the bounded supported DMG software model. PPU-04/05/06 status stays unchanged, and Phase 28 remains responsible for integrated exact-final-head qualification.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Refreshed stale mutation-control source anchors**
- **Found during:** Task 2
- **Issue:** Two existing mutation controls pointed to older window-reset and state-census source anchors, so the first full focused run failed those controls before checking their intended mutations.
- **Fix:** Updated the bounded source seeds to current anchors while preserving the negative-control intent.
- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`, `tests/scripts/verify-state-mutants.py`
- **Verification:** Targeted retest passed 2/2; final focused CTest gate passed 64/64.
- **Committed in:** `69241afd`

**2. [Rule 1 - Bug] Aligned report checks with actual CTest output and stable rendering**
- **Found during:** Task 1
- **Issue:** The gate validator expected a different CTest success string, and evidence rendering needed canonical ordering for stable source-bound results.
- **Fix:** Matched the actual `100% tests passed out of N` line and canonicalized evidence rendering before binding the final report.
- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`, `.planning/phases/GB-27-window-and-object-timing/27-EVIDENCE.md`
- **Verification:** 13-control self-test and immutable report check passed; focused CTest passed 64/64.
- **Committed in:** `82a28321`, `2b5dba27`

---

**Total deviations:** 2 auto-fixed correctness issues (Rule 1).  
**Impact on plan:** Fixes kept the existing focused controls meaningful and their results reproducible; no scope or dependency was added.

## Issues Encountered

The initial full focused run exposed the two stale mutation anchors described above. Both were repaired and retested before the final full gate. No unresolved correctness or security issue remains in this plan's local scope.

## User Setup Required

None. No external service or owner action is required.

## Next Phase Readiness

Phase 27's local evidence and automated source audit are ready for the native phase-verification handoff. PPU-04/05/06 remain incomplete, and Phase 28 — Continuation, Performance, and Scope Qualification — remains separate and unstarted. No owner UAT or gameplay/hardware check is required for this plan.

---
*Phase: GB-27-window-and-object-timing*
*Completed: 2026-12-05*

## Self-Check: PASSED

- The summary and its two primary deliverables (`27-EVIDENCE.md` and `verify-ppu-fixtures.py`) exist.
- All 12 plan commits listed above are ancestors of the recorded plan head.
- The plan-owned `build/phase27-08` logs/intermediates and ignored `.gsd/tdd-evidence/27-08/red.json` were removed after the results were recorded; the shared `.gsd/tdd-evidence/.gitignore` remains.
