---
phase: GB-26-fetch-latched-dmg-pixels
plan: "07"
subsystem: testing
tags: [ppu, native-state, immutable-evidence, ctest, python]

requires:
  - phase: GB-26-06
    provides: nine fetch-latch continuation cuts, omission controls, and the 207-field state census
provides:
  - one exact-base D-298 native-state compatibility disposition from 1/1 to 2/2
  - source-bound Phase 26 software evidence and refusal controls
  - fail-closed Phase 25 boundary checks with only the exact two-file Phase 26 core exception
affects: [phase-26-gates, phase-27-planning]

actuals:
  tokens: 33840
  tasks: 3
  commits: 15
commits: 15
plan_head_before: 2824491d470426bffee3ed2c78cdc6c9425d6711
plan_head_after: 12a4a295b4ff4aedb96d2a88a07259949cca1e50

tech-stack:
  added: []
  patterns:
    - "Bind compatibility and evidence claims to exact immutable Git object identities."
    - "Keep a point-in-time boundary baseline and pin narrowly approved later source blobs."

key-files:
  created:
    - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-EVIDENCE.md
    - .planning/phases/GB-26-fetch-latched-dmg-pixels/deferred-items.md
  modified:
    - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-VALIDATION.md
    - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-CONTINUE.md
    - docs/state-format.md
    - tests/scripts/verify-state-pins.py
    - tests/baseline/state-goldens-v1.json
    - tests/data/state-compatibility.json
    - tests/scripts/verify-ppu-fixtures.py
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
    - tests/scripts/verify-planning-labels.py

key-decisions:
  - "Apply D-298 only at exact base cd722b8e9b8fccdef1e4e196f0ceef12b020abbd, requiring both tokens to change from 1/1 to 2/2 with exact golden identities."
  - "Allow the two Phase 26 core blobs only when byte-identical to immutable commit 459c953c05a64096735bc727d8fb3609cd18fa80; all other Phase 25 boundary paths stay unchanged."
  - "Keep the four historical Mooneye timing failures and five Mealybug image exclusions unchanged; make no external ROM or hardware claim."

requirements-completed: []

coverage:
  - id: exact-state-compatibility
    description: "The sole D-298 disposition binds exact old/new state tokens and pins to the current 26-06 continuation evidence; malformed, stale, duplicate, and mixed-token cases refuse."
    human_judgment: false
    verification:
      - kind: integration
        ref: "CTest state_pin_planning, state_portable_pins, state_pin_controls, state_identity, state_fetch_tracer; all five passed in the focused Plan 26-07 run."
        status: pass
      - kind: unit
        ref: "verify-state-pins.py --self-test; positive exact tuple and targeted wrong-base, digest, token, duplicate, stale-source, and prior-version refusal controls."
        status: pass
  - id: honest-evidence-controls
    description: "Phase 26 evidence stays bound to six committed plan summaries, exact source bytes, required control families, the declared software model, and unchanged historical outcomes."
    human_judgment: false
    verification:
      - kind: integration
        ref: "CTest ppu_fetch_evidence_controls; synthetic positive and seven targeted negative evidence mutations passed."
        status: pass
      - kind: other
        ref: "verify-no-phase-paths.py reported 622 files and 15 allowlisted references; its 21 negative controls and verify-planning-labels.py's 57 controls passed."
        status: pass
  - id: focused-phase-handoff
    description: "The final focused fetch, FIFO, window, timing, state, evidence, and boundary checks pass without replaying external ROMs or changing Phase 27 scope."
    human_judgment: false
    verification:
      - kind: integration
        ref: "Final Plan 26-07 focused regression selection passed 37/37 CTests in 29.62 seconds."
        status: pass
      - kind: other
        ref: "At final committed source, --check-fetch-evidence and --check-boundaries passed; --check-evidence preserved 4/4 eligible, 4/4 executed, 0/4 passing historical Mooneye results."
        status: pass
      - kind: integration
        ref: "ppu_protocol_boundary_controls passed wrong-blob and unlisted-core-path negative controls; a detached Phase 25 snapshot also passed its strict baseline check."
        status: pass

duration: 103min
completed: 2026-12-05
status: complete
---

# Phase GB-26 Plan 07: Exact State Pins and Phase Evidence Summary

**D-298's coupled 2/2 state pins and source-bound Phase 26 evidence now pass focused software checks.**

## Performance

- **Duration:** 103 min
- **Started:** 2026-12-05T03:54:03Z
- **Completed:** 2026-12-05T05:36:49Z
- **Tasks:** 3
- **Files modified:** 12 unique files (nine declared plan paths plus two required documentation updates and one deferred-item record; one declared hygiene file needed no change)

## Accomplishments

- Added one exact-base D-298 compatibility row. Both state tokens change together from 1/1 to 2/2, the three-fixture v1 schema remains intact, and actual version-1 loads refuse before applying their body.
- Added bounded Phase 26 evidence acceptance and negative controls. The report binds all six completed plan summaries, current implementation bytes, native-state pins, measured software samples, and the four prior Mooneye outcomes/five Mealybug exclusions.
- Resolved the current boundary check using only the exact `src/core/gabbaboy.c` and `src/core/gabbaboy_test.h` blobs from immutable Plan 26-06 source `459c953c05a64096735bc727d8fb3609cd18fa80`; every other Phase 25 boundary path remains unchanged.
- Updated validation and continuation notes with actual results and routed next to Phase 26 gates. PPU-03 remains pending until those gates complete.

## Task Commits

1. **Task 1: Accept exactly the authorized state break with current continuation evidence** — `df31559c` (RED), `142db538` (implementation).
2. **Task 2: Reject incomplete or misleading phase evidence through registered controls** — `89a6cad3` (RED), `f4261fa2` (implementation), `e18e23b7` and `3edf769a` (blocking fixes).
3. **Task 3: Record and validate the focused Phase 26 handoff** — `0323ed58`, `9af3a852`, `4f962923`, `5ee9f896`, `7ea94deb`, `495d9ea6`, `53faefcc`, `a7a0149e`, and `12a4a295` (evidence, checker, validation, continuation, and deferred-item commits).

The measured plan commit count is 15 from `plan_head_before` through `plan_head_after`; the final GSD metadata commit is separate.

## Files Created/Modified

- `26-EVIDENCE.md` — machine-checkable software-only Phase 26 evidence and source identities.
- `26-VALIDATION.md` — actual plan results, measured focused feedback, exact boundary rule, and still-pending external gates.
- `26-CONTINUE.md` — gate-first continuation route after Plan 26-07.
- `deferred-items.md` — pre-existing invalid OpenGSD Windows-ledger status that prevented a native deviation append.
- `verify-state-pins.py`, `state-goldens-v1.json`, `state-compatibility.json` — exact-base coupled-token compatibility and pins.
- `verify-ppu-fixtures.py`, `tests/CMakeLists.txt`, `expected-tests.txt`, `verify-planning-labels.py` — evidence acceptance modes, CTest registration/classification, and precise boundary exceptions.
- `docs/state-format.md` — exact Stage 4 state-field description required by the descriptor census.

## Decisions Made

- Keep the native-state break exactly at D-298's immutable Phase 25 base; do not migrate v1 states or alter battery persistence.
- Keep current Phase 26 evidence restricted to software observations and exact source bytes.
- Preserve the previous four Mooneye non-pass outcomes and five image exclusions without replay.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking issue] Synthetic evidence validation needed a committed source snapshot.**
- **Found during:** Task 2
- **Issue:** The evidence self-test's temporary repository did not expose the selected implementation bytes as a committed revision.
- **Fix:** Create the exact synthetic implementation commit before building the acceptance fixture.
- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`
- **Verification:** Final evidence self-test and its synthetic positive/negative cases passed.
- **Committed in:** `e18e23b7`

**2. [Rule 3 - Blocking issue] The evidence checker did not surface the exact state-pin facts.**
- **Found during:** Task 2
- **Issue:** The synthetic report could not prove the D-298 pin tuple and continuation controls were bound together.
- **Fix:** Add the required pin and refusal evidence to the source-bound Phase 26 record and validation path.
- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`
- **Verification:** `ppu_fetch_evidence_controls` plus the final 37-test focused regression passed.
- **Committed in:** `3edf769a`

**3. [Rule 3 - Blocking issue] The state-field census rejected an imprecise Stage 4 description.**
- **Found during:** Task 3
- **Issue:** The documentation did not state the exact retained-low-plane/pre-high-address boundary asserted by the census.
- **Fix:** Clarify the public field description and include that document in the immutable evidence source set.
- **Files modified:** `docs/state-format.md`, `tests/scripts/verify-ppu-fixtures.py`
- **Verification:** `state_field_census` and the final focused regression passed.
- **Committed in:** `9af3a852`

**4. [Rule 3 - Blocking issue] The current boundary check treated Phase 26's PPU core changes as an unrelated Phase 25 mutation.**
- **Found during:** Task 3
- **Issue:** The recursive Phase 25 boundary comparison rejected the expected Phase 26 core source.
- **Fix:** Permit exactly two core files only at their exact blobs from Plan 26-06 source `459c953c05a64096735bc727d8fb3609cd18fa80`. All other boundary paths remain immutable. Add wrong-blob and unlisted-core-path negative controls.
- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`
- **Verification:** Current boundary check and `ppu_protocol_boundary_controls` pass; the detached historical Phase 25 snapshot still passes strict baseline comparison.
- **Committed in:** `5ee9f896`

**5. Metadata-only handoff update:** Updated `26-CONTINUE.md` because project instructions require the next phase route in both state and continuation notes. This adds no behavior, dependency, test scope, or budget.

**Total deviations:** 4 blocking fixes and 1 metadata-only handoff update.
**Impact on plan:** No product behavior, corpus, operation limit, plan slot, or milestone cap changed. The documented Phase 26 boundary exception is limited to two pinned core blobs.

## Issues Encountered

- The Task 3 acceptance command initially exposed the Stage 4 wording issue and the Phase 25/Phase 26 boundary mismatch; both were corrected and all final focused checks passed.
- The installed OpenGSD `windows status` command refuses the pre-existing `.planning/WINDOWS.md` entry 19 status `resolved`. The native append could not be used, so the unrelated ledger was left unchanged and recorded in `deferred-items.md`. `workflow.windows_enforce` is false.
- No authentication gate occurred.

## User Setup Required

None.

## Next Phase Readiness

Plan 26-07 is complete. The orchestrator now runs the Phase 26 verification, review, required CI, and protected-merge gates. PPU-03 remains pending until those gates finish. Only then continue to Phase 27 — Window and Object Timing. No owner gameplay check or external ROM rerun is needed.

---
*Phase: GB-26-fetch-latched-dmg-pixels*
*Completed: 2026-12-05*

## Self-Check: PASSED

- Summary file exists.
- All 15 task commits are ancestors of the current branch head.
- Coverage classification passed with all three deliverables automatically covered.
