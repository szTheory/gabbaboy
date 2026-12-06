# PPU fixture corpus

The active external software set contains four pinned Mooneye DMG PPU timing ROMs. Their build sources, output digests, notices, model notes, and bounded limits are in [fixtures/ppu/SOURCES.md](../fixtures/ppu/SOURCES.md) and [the manifest](../fixtures/ppu/manifest.json). The runner accepts exactly these four identities. Five historical Mealybug candidates remain excluded and are not included in the active count.

## Reproduction

The commands below are descriptive and separate. Run them from the repository root with the pinned tools described in `fixtures/ppu/SOURCES.md`:

```sh
bash tests/scripts/reproduce-ppu-mooneye.sh --compare
python3 -I tests/scripts/verify-ppu-fixtures.py --check-admission --rev <full-commit-sha>
python3 -I tests/scripts/verify-ppu-fixtures.py --run --runner build/tests/test_ppu_corpus --rev <full-commit-sha> --report build/ppu/ledger.json
python3 -I tests/scripts/verify-ppu-fixtures.py --check-report --rev <same-full-commit-sha> --report build/ppu/ledger.json
```

The reproduction script's `--compare` mode rebuilds the ROM payloads and compares them with the committed outputs. `--check-admission` verifies the fixed four-case input set and its immutable source evidence. `--run` performs bounded software execution and writes the full report. `--check-report` independently validates that report against the same committed inputs and runner revision. Preserve the actual process status and report even when the result is non-pass; do not wrap the run to turn a failure into success or repeat it to seek a different result. No corpus, fixture rebuild, or ROM command was run for Phase 28.

## Historical Phase 25 result

The **historical Phase 25 run at `9e7458fdf93b458786cc3b2abf35aa74cb0f75f1`** is the only run represented below. It used the GabbaBoy DMG-CPU-B software startup profile and source-defined register signatures. Exactly **4/4 executed, 0/4 passed** (all four were eligible), and the process returned status 1. Its report checker also returned status 1 because non-pass outcomes are preserved. This is not a run at the current source revision.

| Case | Outcome | Consumed half-dots | Recorded reason |
|---|---|---:|---|
| `mooneye:acceptance/ppu/intr_2_mode3_timing.s` | `timeout` | 1123576 | first result marker was absent within the half-dot cap |
| `mooneye:acceptance/ppu/intr_2_mode0_timing.s` | `timeout` | 1123576 | first result marker was absent within the half-dot cap |
| `mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s` | `fail` | 1731088 | first LD B,B marker reported the source failure signature |
| `mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s` | `fail` | 2892160 | first LD B,B marker reported the source failure signature |

The five excluded Mealybug IDs remain `mealybug:m3_bgp_change`, `mealybug:m3_scx_low_3_bits`, `mealybug:m3_lcdc_tile_sel_change`, `mealybug:m3_window_timing_wx_0`, and `mealybug:m3_lcdc_obj_size_change_scx`. For every case, the existing reasons are: **Selected screenshot and embedded font redistribution rights remain unresolved.** **DMG-blob screenshot labels do not establish DMG-CPU-B applicability.** None is eligible or executed.

## Evidence classes and limits

- **Author-attested Mooneye expectations:** pinned source headers report DMG results and the README names a DMG-CPU-B test unit. This is a source-level suite claim, not per-case hardware evidence.
- **Project-owned pixels and timestamps:** authored inputs and independent expected values exercise GabbaBoy's software rendering and timing contracts. Their controls validate those contracts only.
- **Current GabbaBoy controls:** Phase 27 and Phase 28 checks cover declared DMG software behavior and public state continuation. The CRC-valid restart seed proves accepted-state continuation; it does not prove normal guest execution reached that exact cut.
- **CGB baseline comparisons:** the pinned before/after comparison is a software regression check only.
- **Cost observations:** Phase 28-04's synthetic receipt/CI controls passed; no real Cachegrind qualification was run. Instruction-reference counts do not measure host real-time speed.

The report at [28-EVIDENCE.md](../.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md) binds the source/expectation inputs and the exact historical record. Its contract-only pass is not final-head qualification. The future [final-head receipt](../.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-FINAL-RECEIPT.json) must bind the committed report and unfiltered suite, continuation, CGB, cost, raw-artifact, process, and cleanup evidence. Until that receipt exists and validates, final qualification remains unclaimed.

This is software-only evidence, not a hardware qualification. It is not a boot-ROM test, physical Game Boy measurement, perceptual image review, gameplay result, broad compatibility claim, or CGB mode-3 timing qualification. The failed 19,840-pixel DMG-on-CGB Acid2 comparison remains unreplayed and its cause remains unproven. No owner gameplay, image-reading, or physical-hardware action is expected.
