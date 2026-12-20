# Compatibility statement

This is a sample of a fixed private corpus, not a compatibility percentage. It records what the
committed measurement aggregate says about a fixed, dated set of private cartridges and claims
nothing more.

## Corpus and build

- Corpus date: 2026-12-19
- Corpus size: 42 carts (21 Game Boy, 21 Game Boy Color)
- Build revision: 80f54d1a
- Core SHA-256: 5f7ddc00

These counts were measured before the Phase 38 APU and frame-boundary fixes. The current core is
expected to do better on the two fixed groups, but that improvement is not yet measured on the
private corpus.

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
