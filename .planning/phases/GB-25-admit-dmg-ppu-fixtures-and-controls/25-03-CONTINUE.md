---
phase: "25"
plan: "03"
status: continuation
failure-direction: preserve the initial fixture failure and stop on any corrected-control failure
validate-only: true
---

# Plan 25-03 Continuation — D-299 Fixture Address

## Preserved first result

The first `test_ppu --owned-observations pixel` run passed the existing signed-wrap and unsigned-map cases, then failed `bg_scx_fine_wrap_tile_planes` at screen pixel `(0,0)`: observed shade `0`, expected shade `3`. Preserve this initial failure in the Plan 25-03 summary and D-299 chronology.

Two independent read-only audits found the guest wrote tile 1 to `$9BFF` (map row 31, column 31). At `LY=0`, `SCY=0`, `SCX=255`, and `LCDC=$91`, screen x=0 reads map row 0, column 31 at `$981F`. The expected shade remains `3`; the fixture address was wrong.

## Authorized correction

Change only the guest map write from `$9BFF` to `$981F` and its comment in `tests/test_ppu.c`. Keep all expected pixel shades, timing values, production code, and comparator rules unchanged.

Before the corrected pass, a static source audit found three independently computable interrupt-byte expectations in the new timeline controls were also wrong: the DMG post-boot table starts with IF request bits clear (`$E0` on reads), STAT sets bit 1 (`$E2`), and VBlank sets bit 0 (`$E1`). Update only `stat-mode-interrupts` and `stat-lyc-interrupt` from `$E3` to `$E2`, and the `ly-vblank-wrap` VBlank value from `$E3` to `$E1`. This follows the existing post-boot table and `ppu_update_stat_line`/VBlank bit operations; it changes no core behavior, pixel shade, timestamp, or comparator rule.

This remains `validate-only: true`: the source correction relocates synthetic guest data, and the three expectation-byte corrections align the test contract with statically derived IF bits. Neither changes product behavior.

## Preserved configure-order failure

The first attempt at the corrected command sequence stopped at `cmake --preset phase1` with exit 1 before build or owned controls ran. The configure-time PPU admission check invoked `verify-ppu-fixtures.py --check-admission`; the new CLI dispatch read `args.ppu_runner` before that parser argument had been registered, raising `AttributeError`. CMake's error wrapper truncated the final exception detail, and read-only source inspection identified the missing option. No corrected pixel or boundary assertion ran. This is a task-code CLI wiring failure, not an owned-control result.

The CLI option is now registered. Authorized continuation: commit the exact approved Plan 25-03 test/control files and this D-299 record with the native GSD commit command, then run the prescribed configure/build/owned-control sequence once. If configure still fails or any corrected owned control fails, preserve the output and stop without retrying.

## Corrected verification gate

Run the corrected owned-control command sequence once, including the registered CTests. Any build, known-control, mutation-control, inventory, or CTest failure is preserved and stops Plan 25-03 for rescope; do not retry or alter expectations.

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu && python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-owned-controls --ppu-runner build/tests/test_ppu && ctest --preset phase1 --output-on-failure --no-tests=error -R '^ppu_owned_(pixel|boundary)_controls$'
```

Task 1 and Task 2 remain complete in their existing commits. Do not start Plan 25-04 from this continuation.
