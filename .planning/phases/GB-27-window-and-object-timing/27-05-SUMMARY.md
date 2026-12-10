---
phase: GB-27-window-and-object-timing
plan: "05"
subsystem: ppu-timing
tags: [dmg, ppu, hblank, stat, ly, dma, boundary-controls]
requires:
  - phase: GB-27 Plan 27-04
    provides: Bounded DMG window/object stall schedule and the committed event timeline
provides:
  - Independent half-dot mode, STAT, LY/LYC, and CPU bus boundary observations
  - Causal controls for shifted HBlank ownership, cadence, and DMA ordering
affects: [GB-27-06, GB-27-07, GB-27-08, GB-28]
actuals:
  tokens: 16902
  tasks: 2
  commits: 3
commits: 3
plan_head_before: bde53e592cddacb4afb13da6dc868d03067ad31f
plan_head_after: 0ff396dab8caa36d29eed7165e5f504ee30060cc
tech-stack:
  added: []
  patterns: [output-driven shared mode transition, guest-reached boundary bus checks, causal source-copy controls]
key-files:
  created: []
  modified:
    - .planning/WINDOWS.md
    - .planning/phases/GB-27-window-and-object-timing/27-EXPECTATIONS.md
    - tests/CMakeLists.txt
    - tests/expected-tests.txt
    - tests/scripts/verify-ppu-fixtures.py
    - tests/test_dma.c
    - tests/test_ppu.c
key-decisions:
  - "The final visible output owns transfer completion; the next shared callback performs one mode-0 transition and drives mode-derived bus access."
  - "Boundary offsets and ordering are software-model evidence only; no physical timing or hardware equivalence is claimed."
patterns-established:
  - "Express moved mode, STAT, LY/LYC, and guest bus outcomes against one half-dot event table with explicit before/at/after samples."
  - "Negative controls must build and launch, then fail their named boundary assertion rather than setup."
requirements-completed: []
coverage:
  - id: D1
    description: Mode, STAT, CPU VRAM/OAM access, line cadence, LY/LYC, and DMA ordering agree at shifted HBlank boundaries.
    human_judgment: false
    verification:
      - kind: unit
        ref: "build/tests/test_ppu ppu_shared_boundary && build/tests/test_ppu ppu_stall_cadence && build/tests/test_dma dma_ppu_shifted_boundary && build/tests/test_dma dma_ppu_cpu_collision"
        status: pass
      - kind: integration
        ref: "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_shared_boundary(_controls)?|ppu_stall_cadence(_controls)?|dma_ppu_shifted_boundary(_controls)?|ppu_timing_(modes|stat|lcd|fetch|partition)|dma_(ppu_overlap|oam_entry39|oam_entry39_reset|active_mode_matrix|ppu_cpu_collision|ppu_word_boundaries)|ppu_owned_boundary_controls)$' at source 0ff396dab8caa36d29eed7165e5f504ee30060cc"
        status: pass
  - id: D2
    description: Named controls reject early or late unlocks, stale boundaries, duplicate or missing STAT transitions, displaced LY/LYC, and altered DMA collision order.
    human_judgment: false
    verification:
      - kind: integration
        ref: "18-test focused phase1 CTest selector at source 0ff396dab8caa36d29eed7165e5f504ee30060cc; 18/18 passed"
        status: pass
duration: 67min
completed: 2026-12-05
status: complete
---

# Phase 27 Plan 05: Shifted HBlank Boundary Summary

**Shifted HBlank mode, STAT, bus, and line-cadence observations now share one output-driven event contract with causal software-model controls.**

## Performance

- **Duration:** About 67 minutes
- **Started:** 2026-12-05, approximately 13:27 UTC
- **Completed:** 2026-12-05
- **Tasks:** 2
- **Files modified:** 7, including the broken-windows entry

## Accomplishments

- Added independent half-dot event and bus matrices for no-work, object-only, window-only, and mixed transfer stalls, including final visible pixels, the mode-0 callback, actual guest VRAM/OAM accesses, STAT sources, LY/LYC, line cadence, and DMA overlap.
- Added named boundary, cadence, and DMA mutation controls that reject shifted unlocks, stale or duplicate transitions, displaced LY/LYC behavior, and changed DMA ordering.
- Confirmed that the existing output-driven completion path already performs one shared mode-0 transition and that the current boundary tables match its mode, STAT, bus, and line behavior; no production-core change or added continuation field was needed.
- Retimed the obsolete DMA PPU word-boundary guest witness from access 8 to the current access-20 object-wait and access-22 low-data stages. The ±2 half-dot samples and expected pixels remain intact.

## Focused Verification

Task 1 passed:

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_dma && build/tests/test_ppu ppu_shared_boundary && build/tests/test_ppu ppu_stall_cadence && build/tests/test_dma dma_ppu_shifted_boundary && build/tests/test_dma dma_ppu_cpu_collision
```

Task 2 passed at source `0ff396dab8caa36d29eed7165e5f504ee30060cc`:

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_dma && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_shared_boundary(_controls)?|ppu_stall_cadence(_controls)?|dma_ppu_shifted_boundary(_controls)?|ppu_timing_(modes|stat|lcd|fetch|partition)|dma_(ppu_overlap|oam_entry39|oam_entry39_reset|active_mode_matrix|ppu_cpu_collision|ppu_word_boundaries)|ppu_owned_boundary_controls)$'
```

The focused selector passed 18/18, including the retimed `dma_ppu_word_boundaries` witness. Its −2 half-dot object-wait sample uses access 20; the +2 low-data sample uses access 22 after three additional NOPs and still produces shade 2. The named causal controls were registered and included in the selector. Evidence establishes the current bounded software model only; no Phase 28 integrated suite, historical ROM corpus, gameplay/manual check, or hardware observation ran.

## Task Commits

1. **Task 1: Verify all boundary consumers one callback before, at and after completion** — `d023fcef` (`test`)
2. **Task 2: Install causal boundary-consumer and cadence controls** — `75974aee` (`test`)
3. **Rule 1 fix: Retime the stale DMA word-boundary witness** — `0ff396da` (`fix`)

## Files Created/Modified

- `.planning/WINDOWS.md` — recorded the repaired stale DMA witness as fixed.
- `.planning/phases/GB-27-window-and-object-timing/27-EXPECTATIONS.md` — recorded independent moved-boundary event and bus rows.
- `tests/test_ppu.c` — added boundary, cadence, and causal controls.
- `tests/test_dma.c` — added shifted-boundary observations and controls; retimed the stale word-boundary guest.
- `tests/scripts/verify-ppu-fixtures.py` — added independent expected records and corruption controls.
- `tests/CMakeLists.txt` and `tests/expected-tests.txt` — registered the focused cases and exact inventory.

## Decisions Made

- Keep mode-0 ownership on the existing shared callback after final output completion; consumers read the same mode state.
- Keep these event offsets and tie observations scoped to the bounded DMG software model.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Retimed the stale DMA PPU word-boundary witness**
- **Found during:** Task 2 selector
- **Issue:** `dma_ppu_word_boundaries` still targeted removed access-8 timing after the committed object-fetch schedule moved the relevant stages.
- **Fix:** Moved the pre-write witness to access 20 and added three NOPs so the post-write witness reaches access 22, preserving the documented ±2 half-dot offsets and pixel expectations.
- **Files modified:** `tests/test_dma.c`
- **Verification:** `dma_ppu_word_boundaries` and the full 18-test focused selector passed.
- **Committed in:** `0ff396da`

**Total deviations:** 1 auto-fixed (Rule 1)
**Impact on plan:** The correction updates only a stale test observer; production timing and expected boundary behavior remain unchanged.

## Issues Encountered

The first focused selector run exposed the obsolete access-8 observer. After retiming the guest, the narrowed test and then the full selector passed. The Windows ledger entry for this deviation is fixed.

## User Setup Required

None.

## Next Phase Readiness

Plan GB-27-05 (Wave 5 of 8) is complete. The next ready plan is **GB-27 Plan 27-06, Wave 6: Public continuation forks and causal omissions for all new progress**. Continue with `$gsd-execute-phase 27 --wave 6` after this plan's bookkeeping commit. PPU-04, PPU-05, and PPU-06 remain incomplete because later plans still own their completion; the GSD ready-ID result was 0/3. Phase 28 remains outside this plan.

---
*Phase: GB-27-window-and-object-timing*
*Completed: 2026-12-05*

## Self-Check: PASSED

The SUMMARY exists; all three measured task commits are ancestors of the recorded plan head; the focused 18-test selector, `summary_coverage_live`, and `git diff --check` passed.
