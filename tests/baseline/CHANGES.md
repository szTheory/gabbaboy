# DMG-CPU-B baseline change record (D-34)

`tests/baseline/dmg-cpu-b-v1.txt` is the frozen DMG-CPU-B regression ledger (EVID-02). The CTest
`dmg_baseline` recomputes every observation and fails if any frozen line differs. This file is the
only way a frozen line may legitimately change.

## Protocol

- There is no update mode. `bash tests/scripts/verify-dmg-baseline.sh --print-candidate` writes a
  candidate ledger to standard output only; a baseline moves only through a reviewed edit of the
  ledger together with one row below.
- A change lands in a dedicated commit whose subject starts `baseline:` and which touches nothing
  under `src/`. The source change that causes it lands in an earlier commit, so the reason and the
  evidence can be reviewed separately from the new bytes.
- Add exactly one table row per changed ledger line, oldest first, with these cells: key, old value,
  new value (`<absent>` for a line that was added or removed), reason, evidence class and citation,
  approver. Every cell is required. The evidence class is one of hardware-backed, differential
  oracle, metamorphic property, regression fixture, or private game observation, with a citation a
  reviewer can follow. A regression-class line alone is not evidence that the new bytes are right.
- The comparator reverse-applies the rows, newest first, to the ledger body and the result must
  reproduce `frozen_body_sha256`. A changed digest without a row fails as `unrecorded-change`; a row
  that does not match the ledger fails as `changes-inconsistent`; a row with equal old and new
  values fails as `changes-noop`.
- Header keys (`schema`, `model`, `frozen_revision`, `frozen_date`, `frozen_body_sha256`,
  `coverage`) are not changed through this table. `bench.advisory.*` lines are provenance, not
  identity, and are never compared.
- Default for Phase 8 and Phases 11 and later: zero changed lines. Output for DMG must stay
  byte-identical to the ledger. A phase that must change a line records the row and its evidence
  first.

## Changes

| key | old | new | reason | evidence class and citation | approver |
| --- | --- | --- | --- | --- | --- |
| acceptance.libbet.pcm.window.left.changes | 164822 | 156975 | pulse and noise now swing around zero by the channel volume, so mixed PCM changes | metamorphic property: CTest `audio_volume` (peak rises with channel volume and an idle channel stays at zero; it fails on the previous mixer); the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm.window.left.peak_to_peak | 20290 | 21462 | pulse and noise now swing around zero by the channel volume, so mixed PCM changes | metamorphic property: CTest `audio_volume` (peak rises with channel volume and an idle channel stays at zero; it fails on the previous mixer); the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm.window.right.changes | 164822 | 156975 | pulse and noise now swing around zero by the channel volume, so mixed PCM changes | metamorphic property: CTest `audio_volume` (peak rises with channel volume and an idle channel stays at zero; it fails on the previous mixer); the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm.window.right.peak_to_peak | 20290 | 21462 | pulse and noise now swing around zero by the channel volume, so mixed PCM changes | metamorphic property: CTest `audio_volume` (peak rises with channel volume and an idle channel stays at zero; it fails on the previous mixer); the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm_sha256 | 3d051cb0a0a4ced82706126c5cbcaddcd22dbe2cc2e61c92d0c5717f1e8aaae5 | 4264c247f7031a56e41b44d407c0c010f6b1dce7119fda950f4dda4ec4eeb954 | pulse and noise now swing around zero by the channel volume, so mixed PCM changes | metamorphic property: CTest `audio_volume` (peak rises with channel volume and an idle channel stays at zero; it fails on the previous mixer); the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm.window.left.changes | 156975 | 157048 | the eighth audio step row places edges that were 16 samples late, so mixed PCM changes | metamorphic property: CTest `audio_fractional_edges` (every phase shows a later step than the one before and settles within the 16-sample queue; it fails on the seven-row table); the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm.window.left.peak_to_peak | 21462 | 21406 | the eighth audio step row places edges that were 16 samples late, so mixed PCM changes | metamorphic property: CTest `audio_fractional_edges` (every phase shows a later step than the one before and settles within the 16-sample queue; it fails on the seven-row table); the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm.window.right.changes | 156975 | 157048 | the eighth audio step row places edges that were 16 samples late, so mixed PCM changes | metamorphic property: CTest `audio_fractional_edges` (every phase shows a later step than the one before and settles within the 16-sample queue; it fails on the seven-row table); the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm.window.right.peak_to_peak | 21462 | 21406 | the eighth audio step row places edges that were 16 samples late, so mixed PCM changes | metamorphic property: CTest `audio_fractional_edges` (every phase shows a later step than the one before and settles within the 16-sample queue; it fails on the seven-row table); the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm_sha256 | 4264c247f7031a56e41b44d407c0c010f6b1dce7119fda950f4dda4ec4eeb954 | 5c8b08588c125bf9cec12cc7d0a28ba4c19e8b5502777c3e969e33632aa781cd | the eighth audio step row places edges that were 16 samples late, so mixed PCM changes | metamorphic property: CTest `audio_fractional_edges` (every phase shows a later step than the one before and settles within the 16-sample queue; it fails on the seven-row table); the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm.window.left.changes | 157048 | 156729 | audio edges now use an evenly spaced band-limited step and boundary edges go to the next sample, so mixed PCM changes | metamorphic property: CTest `audio_fractional_edges` (each phase delays an edge by exactly one eighth of a sample more and settles exactly) and `audio_boundary_edges` (edges stay in time order across a sample boundary); both fail on the previous table; the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm.window.left.peak_to_peak | 21406 | 22741 | audio edges now use an evenly spaced band-limited step and boundary edges go to the next sample, so mixed PCM changes | metamorphic property: CTest `audio_fractional_edges` (each phase delays an edge by exactly one eighth of a sample more and settles exactly) and `audio_boundary_edges` (edges stay in time order across a sample boundary); both fail on the previous table; the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm.window.right.changes | 157048 | 156729 | audio edges now use an evenly spaced band-limited step and boundary edges go to the next sample, so mixed PCM changes | metamorphic property: CTest `audio_fractional_edges` (each phase delays an edge by exactly one eighth of a sample more and settles exactly) and `audio_boundary_edges` (edges stay in time order across a sample boundary); both fail on the previous table; the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm.window.right.peak_to_peak | 21406 | 22741 | audio edges now use an evenly spaced band-limited step and boundary edges go to the next sample, so mixed PCM changes | metamorphic property: CTest `audio_fractional_edges` (each phase delays an edge by exactly one eighth of a sample more and settles exactly) and `audio_boundary_edges` (edges stay in time order across a sample boundary); both fail on the previous table; the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
| acceptance.libbet.pcm_sha256 | 5c8b08588c125bf9cec12cc7d0a28ba4c19e8b5502777c3e969e33632aa781cd | 996a9a3bc9672c536d5c307968a6045b23e205f7ac5fde752f47f07ae7842649 | audio edges now use an evenly spaced band-limited step and boundary edges go to the next sample, so mixed PCM changes | metamorphic property: CTest `audio_fractional_edges` (each phase delays an edge by exactly one eighth of a sample more and settles exactly) and `audio_boundary_edges` (edges stay in time order across a sample boundary); both fail on the previous table; the candidate ledger shows no video, cycle or inventory line changed | delegated phase orchestrator |
