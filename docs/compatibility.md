# Compatibility statement

This is a sample of a fixed private corpus, not a compatibility percentage. It records what the
committed measurement aggregate says about a fixed, dated set of private cartridges and claims
nothing more.

## Corpus and build

- Corpus date: 2026-12-19
- Corpus size: 42 carts (21 Game Boy, 21 Game Boy Color)
- Build revision: 80f54d1a51dd8278a9a9d7ff2d641969db93de64
- Core SHA-256: 5f7ddc00266d279d1d10e59d16abb1e70872235e8019d1d8b83b4aa0f3b94c3b

These counts were measured before the Phase 38 APU and frame-boundary fixes. The current core is
expected to do better on the two fixed groups, but that improvement is not yet measured on the
private corpus.

## The ladder

| Rung | Name | Pass condition |
|---:|---|---|
| 0 | refused | `retro_load_game` false; the cause comes from the header and the refusal log |
| 1 | admitted | load ok and the execution mode is known |
| 2 | picture | a sampled frame in the 600-frame window has at least 2 distinct RGB triples |
| 3 | changing | at least 3 distinct frame digests and the last sample differs from the first |
| 4 | audio | each channel peaks at 2048 or more and at least 4800 adjacent samples change by 8 LSB or more |
| 5 | input | a button pressed from the saved state changes the picture against idling from the same state |
| 6 | matches-reference | the 20x18 fingerprint distance to a reference core is at most 12; no reference means `skip` |
| 7 | sustained | 10,751 further unpaced frames (three minutes), no fatal stop, wall ratio at most 1.0 |
| 8 | playable | owner spot-check on a sample; never automated |

The pass conditions are quoted from the [compatibility measurement method](compat-measurement.md),
which also defines the metric and the first-fault class for each rung. Rung 6 skips when no reference
core is available; rung 8 is never automated.

## Rung counts

| Rung | Name | Highest rung | Passed rung |
|---:|---|---:|---:|
| 0 | refused | 2 | 2 |
| 1 | admitted | 0 | 39 |
| 2 | picture | 2 | 39 |
| 3 | changing | 7 | 37 |
| 4 | audio | 5 | 30 |
| 5 | input | 10 | 25 |
| 6 | matches-reference | 0 | 0 |
| 7 | sustained | 15 | 15 |

`highest_rung` is the highest rung each cart reached. `passed_rung` is cumulative, so every cart
that passed a higher rung also counts at each lower rung.

## First-fault histogram

| First-fault class | Carts |
|---|---:|
| frozen | 2 |
| no_input_response | 5 |
| refusal:unsupported-cartridge | 2 |
| silent_audio | 7 |
| slow:1.0034 | 1 |
| slow:1.0071 | 1 |
| slow:1.008 | 1 |
| slow:1.0827 | 1 |
| slow:1.0957 | 1 |
| slow:1.1042 | 1 |
| slow:1.1455 | 1 |
| slow:1.1957 | 1 |
| slow:1.228 | 1 |
| slow:1.2708 | 1 |

The histogram has 26 carts with a first fault; 15 carts reached `sustained` with no reference core
(rung 6 skipped) and 1 timed out, so 26 + 15 + 1 = 42.

## Fixed and parked groups

The two fixed groups have authored-cart controls that fail the same rung before the fix and pass
after it. The parked groups carry the dated reason they remain unfixed; none of them was fixed
speculatively.

| Group | Histogram count | Outcome | Evidence | Dated reason |
|---|---:|---|---|---|
| silent_audio | 7 | fix | `compat_audio_controls` (authored late-DAC pulse, wave and noise carts fail rung 4 before the fix and pass after) plus `audio_late_dac_enable` | - |
| no_input_response | 5 | fix | `compat_input_controls` (an authored eight-button probe cart records the press in SRAM; an authored B-only cart fails the three-button list and passes the eight-button list) | - |
| refusal:unsupported-cartridge | 2 | parked | - | 2026-12-19: no real cart has been shown to move a rung, so the mapper row stays out |
| frozen | 2 | parked | - | 2026-12-19: no root cause is named by the histogram; the picture stops changing, so this is parked rather than fixed speculatively |
| slow | 10 | parked | - | 2026-12-19: waits on the owner-directed quiet-window rerun; the first sweep ran on an oversubscribed host, so the ten slow singleton entries may be environmental |
| timeout | 1 | parked | - | 2026-12-19: re-observe the timeout on the next valid sweep rather than fix it speculatively |

The Phase 38 fixes are landed and tested by authored carts. That is not a measured gain on the
private corpus: the seven silent carts are not claimed to play now, and the 15 sustained carts are
not claimed playable.

## What this does not establish

- This is not a hardware-accuracy claim.
- This is not an equivalence with any other emulator, including Gambatte.
- This statement does not claim that all freezes, audio faults, or latency issues are resolved.

## Method

The [compatibility measurement method](compat-measurement.md) defines the nine-rung ladder and the
aggregate schema. The committed aggregate is `tests/data/compat/first-sweep.json`.

## Deferred final sweep

The final real-corpus sweep at the final head is deferred. The owner decided on 2026-12-20 to
publish the committed 2026-12-19 aggregate labelled pre-fix and carry this sweep as a deferred item
rather than hold the release for a quiet host. It runs when the host's
one-minute load average stays below 4.0 for three consecutive one-minute samples, then compares the
committed aggregate with the new one:

```bash
python3 -I tests/scripts/verify-compat-report.py --same tests/data/compat/first-sweep.json <temp>
```

When the sweep runs, this statement is regenerated from the new aggregate and the pre-fix label
changes. No final-head count is claimed before then.
