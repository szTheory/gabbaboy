# Plan 26-03 Legacy Owned-Control Comparison

This note preserves the two required legacy owned-control failures without changing their expected outputs or counting them as Plan 26-03 acceptance. D-304 routes repair and re-pass of these scopes to Plan 26-04. Plan 26-03 acceptance remains the startup/partition controls and their independent source mutants.

## Exact-Revision Results

For the historical source checks, the runner was compiled from each revision's exact `tests/test_ppu.c`, `src/core/gabbaboy.c`, `src/core/gabbaboy_test.h`, `src/core/gbb_accept_input.h`, and `include/gabbaboy/gabbaboy.h` blobs with the repository C17 compile flags:

```sh
cc -std=c17 -DGBB_STATE_RELEASE_MAJOR=0 -DGBB_STATE_RELEASE_MINOR=4 \
  -DGBB_STATE_RELEASE_PATCH=0 -I "$snapshot/include" -I "$snapshot/src/core" \
  "$snapshot/tests/test_ppu.c" "$snapshot/src/core/gabbaboy.c" -o "$runner"
"$runner" --owned-observations pixel
"$runner" --owned-observations boundary
```

| Revision | Pixel scope | Boundary scope |
| --- | --- | --- |
| Protected Phase 25 head `cd722b8e` | Pass, exit 0; all nine fixed pixel records emitted. | Pass, exit 0; all four fixed boundary records emitted. |
| Phase 26-01 final head `9f65ebd68cb51c4bfe791f779538106360c72a3e` | Fail, exit 1: `window_wx0_wy1_internal_line` pixel `(1,1)` got shade 2, expected 1. | Fail, exit 1: `mode3 != NULL && mode0 != NULL && next_mode2 != NULL`. |
| Plan 26-02 base `d3fe9997c56cb402fe3dd770ff7019d93c390bd5` | Same window pixel failure: got shade 2, expected 1. | Same missing mode-transition assertion. |
| Current Plan 26-03 head `cb5746a5e52294f80ee13737de3563255133efd7` | CTest `ppu_owned_pixel_controls` fails with the same `(1,1)` result. | CTest `ppu_owned_boundary_controls` fails with the same mode-transition assertion. |

The current-head result used:

```sh
ctest --preset phase1 --output-on-failure --no-tests=error \
  -R '^ppu_owned_(pixel|boundary)_controls$'
```

It exited 8 with both tests failed. The pixel failure is in the `WX=0` window fixture. Phase 26-01 replaced per-screen-coordinate background/window sampling with a fetched window FIFO, but the new window source begins at source column zero without accounting for the seven clipped columns at `WX=0`. That failure is owned by the Phase 26 window path.

The boundary failure is in `ppu_timing_modes`. D-305's later read-only diagnosis found that the 64-entry PPU-event observer saturates: the fetch-driven implementation emits at least 320 fetch/output records before the mode-0 and next-mode-2 transitions. The combined assertion therefore cannot establish that the PPU failed to reach either mode. After capturing enough events, the fixed no-window/no-object startup8 contract derives mode 0 at enable+496 half-dots; the old +504 assumed startup12. Plan 26-04 updates only the mode-0 event expectations to +496, the SCX=0 status read at +496 to mode0, and the SCX=3 status read at +504 to mode0; it preserves mode3 +160 and next mode2 +912 and adds an explicit no-saturation check. The original pixel expectation remains unchanged.

**D-306 follow-up:** The first boundary rerun after D-305 exposed a separate repeated STAT-request expectation at enable+1416. Under the accepted startup8 software contract, the next mode2 remains +912 and the next mode0 is +912+496 = +1408; the combined mode0/mode2 STAT line reasserts at that next mode0. Plan 26-04 updates only that fixed interrupt observation to +1408 and labels it `next-mode0`. This is a derived software expectation, not a hardware measurement; the historical comparison above is unchanged.

**D-307 follow-up:** The Task 1 rerun then reached the existing window-mode `fetch_mode0_dot` assertion: mode 0 existed, but the old SCX=0/WX=7 expectation 258 did not match the startup8 fetch path. A read-only derivation found all five existing synthetic window/object mode-0 offsets predate that path; Plan 26-04 updates only those fixed values to 256, 266, 259, 254, and 265 for their named fixtures. The full-frame partition control also uses too small an observer buffer for its VBlank/LY-wrap events after line-0 fetch records; it now requires bounded capacity and an explicit no-saturation check. These remain software controls, not hardware or generalized penalty claims. The earlier comparison outcomes remain unchanged.

The startup-specific group passes on the current implementation:

```sh
ctest --preset phase1 --output-on-failure --no-tests=error \
  -R '^ppu_fetch_(startup|partition|controls|mutant_controls)$'
```

Result: all four selected tests passed, including the 8 stable fine-scroll rows, strict before/after callback-boundary controls, partition equivalence, and eight source mutants. This does not convert either legacy owned-control failure to a pass.
