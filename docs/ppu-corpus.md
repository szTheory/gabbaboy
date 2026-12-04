# PPU fixture corpus

The active external software set contains four pinned Mooneye DMG PPU timing ROMs. Their build sources, output digests, notices, model notes, and bounded limits are in [fixtures/ppu/SOURCES.md](../fixtures/ppu/SOURCES.md) and [the manifest](../fixtures/ppu/manifest.json). The runner accepts exactly these four identities. Five historical Mealybug candidates remain excluded because their image/font rights and DMG-CPU-B mapping are unresolved; they are not included in the active count.

## Reproduction

The commands below are explicit and separate. Run them from the repository root with the pinned tools described in `fixtures/ppu/SOURCES.md`:

```sh
bash tests/scripts/reproduce-ppu-mooneye.sh --compare
python3 -I tests/scripts/verify-ppu-fixtures.py --check-admission --rev <full-commit-sha>
python3 -I tests/scripts/verify-ppu-fixtures.py --run --runner build/tests/test_ppu_corpus --rev <full-commit-sha> --report build/ppu/ledger.json
python3 -I tests/scripts/verify-ppu-fixtures.py --check-report --rev <same-full-commit-sha> --report build/ppu/ledger.json
```

The reproduction script's `--compare` mode rebuilds the ROM payloads and compares them with the committed outputs. `--check-admission` verifies the fixed four-case input set and its immutable source evidence. `--run` performs bounded software execution and writes the full report. `--check-report` independently validates that report against the same committed inputs and runner revision. Preserve the actual process status and report even when the result is non-pass; do not wrap the run to turn a failure into success or repeat it to seek a different result.

## What the evidence means

There are three distinct kinds of evidence:

- **Author-attested test expectations:** the pinned Mooneye source headers and README report DMG results and identify a DMG-CPU-B test unit. This is a suite-level source claim, not a per-case log from that unit.
- **Project-owned controls:** protocol, pixel, timing, report, admission, and immutable-boundary tests check GabbaBoy's own contracts. A passing control shows that the check detects its intended mutation; it does not make an external ROM pass.
- **GabbaBoy software observations:** the retained four-case baseline records the current implementation's bounded run. The 2026-12-03 run executed all four: two cases timed out before a result marker and two reported their source assertion-failure signature. The run exited nonzero, all outcomes remain visible in [25-EVIDENCE.md](../.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-EVIDENCE.md), and none passed.

The run uses GabbaBoy's DMG-CPU-B software startup profile and source-defined register signatures. It is not a boot-ROM test, physical Game Boy measurement, image comparison, CGB timing result, or general compatibility claim. A qualified payload can therefore have a valid admission record and still fail or time out in this software observation. Such results are evidence about the current implementation and remain nonzero; they are not converted into green corpus tests.
