---
phase: "25"
plan: "03"
status: continuation
failure-direction: "preserve all earlier failures and stop on any new failure"
validate-only: true
---

# Plan 25-03 Continuation — D-299 Fixture, D-300 Runner, D-301/302 Expectations

## Preserved first result

The first `test_ppu --owned-observations pixel` run passed the existing signed-wrap and unsigned-map cases, then failed `bg_scx_fine_wrap_tile_planes` at screen pixel `(0,0)`: observed shade `0`, expected shade `3`. Preserve this initial failure in the Plan 25-03 summary and D-299 chronology.

Two independent read-only audits found the guest wrote tile 1 to `$9BFF` (map row 31, column 31). At `LY=0`, `SCY=0`, `SCX=255`, and `LCDC=$91`, screen x=0 reads map row 0, column 31 at `$981F`. The expected shade remains `3`; the fixture address was wrong.

## Authorized correction

Change only the guest map write from `$9BFF` to `$981F` and its comment in `tests/test_ppu.c`. Keep all expected pixel shades, timing values, production code, and comparator rules unchanged.

Before the corrected pass, a static source audit found three independently computable interrupt-byte expectations in the new timeline controls were also wrong: the DMG post-boot table starts with IF request bits clear (`$E0` on reads), STAT sets bit 1 (`$E2`), and VBlank sets bit 0 (`$E1`). Update only `stat-mode-interrupts` and `stat-lyc-interrupt` from `$E3` to `$E2`, and the `ly-vblank-wrap` VBlank value from `$E3` to `$E1`. This follows the existing post-boot table and `ppu_update_stat_line`/VBlank bit operations; it changes no core behavior, pixel shade, timestamp, or comparator rule.

This remains `validate-only: true`: the source correction relocates synthetic guest data, and the three expectation-byte corrections align the test contract with statically derived IF bits. Neither changes product behavior.

## Preserved configure-order failure

The first attempt at the corrected command sequence stopped at `cmake --preset phase1` with exit 1 before build or owned controls ran. The configure-time PPU admission check invoked `verify-ppu-fixtures.py --check-admission`; the new CLI dispatch read `args.ppu_runner` before that parser argument had been registered, raising `AttributeError`. CMake's error wrapper truncated the final exception detail, and read-only source inspection identified the missing option. No corrected pixel or boundary assertion ran. This is a task-code CLI wiring failure, not an owned-control result.

The CLI option is now registered. The approved Plan 25-03 test/control files and D-299 record were committed, then configure and target build passed.

## Preserved owned-control setup failure

After the approved commit, `cmake --preset phase1` and `cmake --build --preset phase1 --target test_ppu` both passed. The direct command `python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-owned-controls --ppu-runner build/tests/test_ppu` exited 1 before launching the copied runner with `PPU owned controls failed: [Errno 13] Permission denied` while creating/writing its `gabbaboy-gb25-25-03-owned-*` temporary workspace under the default `/var/folders/.../T` task temp. A first environment-only attempt with `TMPDIR=/private/tmp` also exited 1 before launch with `PermissionError: [Errno 13]` at `/private/tmp/gabbaboy-gb25-25-03-owned-*`. Neither attempt launched `test_ppu`, emitted observations, or ran the two CTests.

The parent authorized one final environment-only continuation using `TMPDIR=/Users/jon/projects/gabbaboy/build`, an existing project build directory. That direct command exited 1 before the copied runner launched: `PPU owned controls failed: [Errno 13] Permission denied` at `build/gabbaboy-gb25-25-03-owned-*`. No pixel or boundary observation/assertion ran, and CTest was not started. This was the final allowed temp-root attempt; stop with no further path changes or retries. No code or core changes are authorized for this temp-path issue.

## Preserved D-300 result

The direct D-300 run failed at `bg_scx_fine_wrap_tile_planes`, pixel `(1,8)`: `got 1 expected 0`. The runner launched; this failure is retained, and no boundary observations or CTests ran.

## D-301 narrow correction

Static derivation from the original guest fixture shows the expected image only fills row 0. Generate every visible pixel independently: `sourceX=(x+255)&255`, `sourceY=y`; use map base `$9800`, zero map entries except row 0/column 31 = tile 1; select map row/column from the upper source coordinates; select tile-local row/column from the low three bits; decode the low/high planes from `tile_zero` and `edge_tile`; and apply `$E4` palette mapping. In particular, sourceY 8 uses map row 1 and tile-local row 0, so tile 0's `$80/$40` bytes produce color 1 and shade 1 at `(1,8)`. This conclusion comes from the authored guest data, not actual frame bytes.

Change only the incomplete expected-frame generator in `tests/test_ppu.c` to this full-frame calculation. Preserve all earlier failures; keep core, other expected values, timing/IF records, and comparator rules unchanged. This is `validate-only: true`. Commit only `tests/test_ppu.c`, `.planning/context/DECISIONS.md`, and this continuation note via native GSD. Then run configure/build/direct self-test and the two registered CTests once at the committed head. Any new failure is retained and stops without retry; no external ROMs or Plan 25-04.

The single corrected verification route is:

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu && python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-owned-controls --ppu-runner build/tests/test_ppu && ctest --preset phase1 --output-on-failure --no-tests=error -R '^ppu_owned_(pixel|boundary)_controls$'
```

The D-300 result above is historical. Do not repeat it; the D-301 pass is the only authorized corrected attempt.

**Observed D-301 result:** Configure and build passed. The direct runner launched, then the fixed pixel observation comparator rejected `sprites_8x8_flip_palettes`: `(24,0)` expected shade 2 but the runner emitted shade 3 (`[[0,0,2],[8,0,0],[15,0,2],[16,0,3],[24,0,3]]`). The direct self-test exited 1; no boundary control or CTest ran. This failure is outside the authorized full-frame generator correction. Preserve it and stop with no retry or other edits.

## D-302 narrow correction

Static guest derivation: OAM object 3 covers x=16..23; object 4 begins at x=24 and uses solid raw color 3; OBP0 `$E4` maps raw color 3 to shade 3. The existing C full-frame expectation agrees. Change only the Python `OWNED_PIXEL_EXPECTATIONS['sprites_8x8_flip_palettes']` sample from `[24,0,2]` to `[24,0,3]`. Preserve the D-301 mismatch and every earlier failure; do not change core, C frame expectation, other samples, comparator, or external corpus. `failure-direction` remains `preserve all earlier failures and stop on any new failure`; `validate-only: true`.

Commit only the Python checker and these D-302 records with native GSD, then run configure/build/direct owned self-test/registered pixel+boundary CTests once. Any new failure is retained and stops with no retry. If all pass, complete Plan 25-03 summary and state/roadmap bookkeeping, then stop before Plan 25-04.

**Observed D-302 result:** Configure and build passed. The direct self-test passed all pixel observations and 9 causal negatives, then failed the fixed `ly-vblank-wrap` boundary expectation: emitted VBlank record `["vblank",131328,7,227]` ($E3) versus expected `$E1`; LY wrap `["ly-wrap",140448,6,0]` matched. No registered CTest ran. This is outside the D-302 sample-only authorization; preserve the failure and stop without retry or IF/core edits.

## D-303 narrow correction

The owner authorized this narrow correction after D-302. Independent static source analysis establishes the expected VBlank IF value: the guest writes STAT=$20 before LCD enable; entering mode 2 sets IF bit 1 ($E2), the halted guest does not service it, and VBlank adds bit 0, yielding $E3. Change only `OWNED_BOUNDARY_EXPECTATIONS['ly-vblank-wrap']`'s VBlank value from `$E1` to `$E3`. Preserve the D-302 failure and every earlier result. Do not edit core, timestamps, the LY-wrap sample, other expectations, comparator rules, or external corpus. Keep `failure-direction: preserve all earlier failures and stop on any new failure` and `validate-only: true`.

Commit only `tests/scripts/verify-ppu-fixtures.py`, `.planning/context/DECISIONS.md`, and this continuation note through native GSD. Then run configure, build, the direct owned self-test, and the registered pixel and boundary CTests exactly once at the committed head. The owned runner executes directly and creates no temporary directory. Any configure, build, setup, assertion, or CTest failure is preserved and stops with no retry. Do not run external ROMs or start Plan 25-04.

**Observed D-303 one-time result:** Configure and build passed; immutable fixture admission remained 3 changed files against baseline `7cc6495e64f3645caa120e7458f754585b788985`. The direct owned self-test passed all independent pixel and boundary records, including 9 pixel and 4 boundary causal negatives. Both registered owned-control CTests passed. The D-302 mismatch remains recorded above as its historical result; no external ROM was run. Plan 25-03 may now close after summary/state/roadmap bookkeeping; do not start Plan 25-04 from this continuation.

Task 1 and Task 2 remain complete in their existing commits. Do not start Plan 25-04 from this continuation.
