# Compatibility measurement

This page defines how GabbaBoy measures a private cartridge corpus. It is a method, not a
compatibility claim: the committed result is an aggregate ladder bitmap and a first-fault
histogram, never a single pass/fail and never a percentage from a rung below `input`. The published
statement is [the compatibility statement](compatibility.md).

The corpus is fixed at measurement time and stays outside Git. Only salted identifiers, sizes,
header fields, measurements and aggregates may be committed.

## The ladder

Rungs are cumulative and ordered. A cart's rung is the highest it passes. Every rung is tri-state:
`pass`, `fail`, or `skip`. Rung 6 skips when no reference core is available; rung 8 is always
`skip` because it is the only human gate.

| Rung | Name | Pass condition | Metric | First-fault class |
|---:|---|---|---|---|
| 0 | `refused` | `retro_load_game` false; the cause comes from the header and the refusal log | `refusal_cause` | `refusal:<cause>` |
| 1 | `admitted` | load ok and the execution mode is known | `mode` | `fatal:<name>` or `lockup:<opcode>@<pc>` when a stop explains the failure |
| 2 | `picture` | a sampled frame in the 600-frame window has at least 2 distinct RGB triples | `distinct_values` | `no-picture` for an empty sample set, else `uniform@<frame>` |
| 3 | `changing` | at least 3 distinct frame digests and the last sample differs from the first | `distinct_digests` | `frozen@<frame>` |
| 4 | `audio` | each channel peaks at 2048 or more and at least 4800 adjacent samples change by 8 LSB or more | `audio_peak_l`, `audio_peak_r`, `audio_changes` | `silent_audio` |
| 5 | `input` | a button pressed from the saved state changes the picture against idling from the same state | `input_response`, `latency_frames` | `no_input_response@<frame>` |
| 6 | `matches-reference` | the 20x18 fingerprint distance to a reference core is at most 12; no reference means `skip` | `reference_distance` | `reference_divergence@<frame>` |
| 7 | `sustained` | 10,751 further unpaced frames (three minutes), no fatal stop, wall ratio at most 1.0 | `wall_ratio`, `stop_reason` | `slow:<ratio>` or `fatal:<name>` |
| 8 | `playable` | owner spot-check on a sample; never automated | `playable` | none |

Rung 5 presses all eight buttons — B, Select, Start, Up, Down, Left, Right and A — for 60 frames
each from the same saved state, and the pass threshold is unchanged: a cart that responds to any
one of them passes. The probe cart's first three cartridge-RAM bytes record both P1 nibbles and IF,
which is the evidence that the core delivered the press rather than the cart ignoring it. The
authored-cart CTest `compat_input_controls` proves the probe record and the three-button versus
eight-button B-only difference; its evidence class is a synthetic in-memory cart, not a private
cart. The 60-frame start/a/right measurement is superseded; the committed first-sweep aggregate is
not rewritten by this phase.

The first fault is the lowest failing rung plus a reason class and the frame where it happened.
When several reasons apply at that rung, the fixed precedence is `timeout`, `refusal`, `fatal`,
`lockup`, `uniform`, `frozen`, `silent_audio`, `no_input_response`, `reference_divergence`,
`slow`. A lockup is not a fatal stop: the picture is static while time, audio and timers keep
advancing. A timeout has no rung and is counted separately.

## Method

- One process per cart, with a hard per-cart timeout and a temporary save directory. A hang
  becomes a `timeout` row; the sweep continues.
- A 600-frame (about 10 second) measurement window, sampling one frame digest every 15 frames.
  Sampling every frame is reserved for the input A/B, where latency is the measurement.
- The input rung saves the core state at the window end, presses each button, restores, and
  idles from the same state. The first presented frame that differs is the latency.
- The sustained rung runs 10,751 further frames unpaced and records the host wall ratio. A fatal
  stop recorded in the log fails the rung; a lockup does not.
- The measurement module is test-only and portable. The release libretro module stays Linux-only;
  the private corpus sweep runs on the owner's Mac against the test module.
- Thresholds are constants in `tests/scripts/compat_ladder.py`. Retuning one changes no stored
  data.

## Report schema

The committed aggregate (`gabbaboy-compat-report-v1`) carries:

- `corpus`: `date`, `digest` (64 hex), `cart_count`, `salt_id` (16 hex), `gb_count`, `gbc_count`.
- `build`: `revision`, `core_sha256` (64 hex), `adapter`, `dirty`.
- `ladder.rungs`: the nine names in order.
- `measurements`: `frame_window`, `sample_every`, `sustained_frames`.
- `counts`: `highest_rung` and `passed_rung` keyed 0-7, `timeout`, `reference_unavailable`,
  `playable_pending`.
- `first_fault_histogram`: first-fault class to count. The frame and PC detail stays in the
  private ledger.
- `phase38_gate`: `dominant_class`, `count`, `second`.

The checker (`tests/scripts/verify-compat-report.py`) enforces:

- `gb_count + gbc_count == cart_count`.
- `sum(highest_rung) + timeout == cart_count`.
- `passed_rung[0] == highest_rung[0]`.
- `passed_rung[n] == sum(highest_rung[m] for m >= n)` for every rung except 6.
- Rung 6 may skip while rung 7 passes; `reference_unavailable` counts the carts that reached
  `sustained` without a reference, so `passed_rung[6] == sum(highest_rung[6..7]) -
  reference_unavailable`.
- `playable_pending == cart_count`.
- `sum(first_fault_histogram) <= cart_count`.

There is no percentage field and no top-level `passed` boolean. A second sweep is idempotent when
`--same` sees the same corpus date, corpus digest, cart count, counts and histogram.

## Privacy rules

- Public cart identity is a salted SHA-256 prefix. The salt is a secret in ignored `.env.local`
  and is never printed.
- Cart bytes, filenames, titles, saves, captures and the unsalted ROM digest never enter Git, CI
  or a public artifact. The checker rejects the unsalted digest key, path, filename and title
  keys, and any absolute path anywhere in the report.
- The per-cart ledger, the corpus registry and the salt stay in the ignored private state
  directory. Only the aggregate report is committed.
- An output path must resolve outside the repository, or inside it and ignored by Git. The guard
  resolves symlinks and `..` first and asks `git check-ignore`; a tracked, public, symlinked or
  escaping path is refused.
- A corpus input must be a regular file inside the corpus directory. A symlink, an escape or a
  directory is refused.

The planted-path control in `tests/scripts/compat_sweep.py --self-test --privacy` proves the
tracked, ignored, outside, symlink and `..` cases.

## Corpus registry and the no-lost-rung ratchet

The sweep fixes the corpus before it runs. On the first run it writes a private registry
(`corpus-v1.json`) under the ignored state directory (`private/corpus/` by default, overridable
with `GBB_PRIVATE_STATE_DIR`). The registry records the corpus salt id, the creation time and,
per cart, a salted id, the private relative filename, the size and the header facts. The filename
stays private; the public report never includes it.

On every later run the sweep re-enumerates the corpus and compares it to the registry. An added,
removed or changed cart, or a changed salt, fails closed and names `--new-baseline`; passing that
flag starts a new baseline instead of silently changing the number. The corpus date and a digest
of the sorted salted ids are pinned in the report and in the ledger, so a later comparison can
tell a real regression from a new corpus.

A complete run also writes a private ledger (`ledger-<date>.json`) mapping each salted id to its
rungs bitmap. The ledger is written only after every cart completes; an interrupted run leaves no
partial report and no new ledger. The ledger is never committed.

The ratchet compares a previous ledger with a current one and fails with a named outcome:

| Outcome | Meaning |
|---|---|
| `salt-change` | the salt id differs, so every id is incomparable |
| `corpus-date-change` | the corpus date differs |
| `corpus-digest-change` | the sorted salted-id digest differs |
| `cart-removed:<id>` | a cart present before is absent now |
| `cart-added:<id>` | a cart absent before is present now |
| `lost-rung:<id>:<from>-to-<to>` | a shared cart's highest rung fell |
| `malformed-ledger:<token>` | the previous or current ledger is unreadable or incomplete |

A clean comparison prints `ratchet pass carts=N`. The checker is committed; the ledger stays
private. Run it with `compat_sweep.py --ratchet PREVIOUS --current CURRENT`.

## Deferred real-corpus re-sweep

The ledger's optional per-cart measurements map and the no-lost-rung ratchet are proven by the
authored pipeline control (`compat_sweep.py --self-test --pipeline`, CTest
`compat_pipeline_controls`) and the planted ratchet controls (CTest `compat_ratchet_controls`).
That proof uses synthetic carts; it claims no real-corpus pass. The v0.7.0 compatibility statement
publishes the committed 2026-12-19 aggregate (`tests/data/compat/first-sweep.json`, 42 carts, build
revision `80f54d1a…`, core sha256 `5f7ddc00…`), labelled as measured before the Phase 38 APU and
frame-boundary fixes. The owner decided on 2026-12-20 to defer the final real-corpus sweep at the
final head rather than hold the release for a quiet host.

The owner runs one sweep when the host's one-minute load average stays below 4.0 for three
consecutive one-minute samples, then compares the previous and current private ledgers and checks
the report:

```bash
python3 -I tests/scripts/compat_sweep.py --ratchet PREVIOUS --current CURRENT
python3 -I tests/scripts/verify-compat-report.py --same tests/data/compat/first-sweep.json <temp>
```

The sweep regenerates the private ledger; the ledger is never committed. Rungs 0-5 are
wall-clock independent and may be compared from any run. Rung 7 (`sustained`) needs the quiet host
and is never claimed from a loaded run. Until the deferred sweep runs, Phase 38 closes on the
authored pipeline evidence and the ratchet controls, never on a claimed real no-lost-rung pass.
When the sweep runs, the statement is regenerated from the new aggregate and the pre-fix label
changes; no final-head count is claimed before then.

## Diagnosing one cart

The histogram names a group; the diagnose script reruns one cart named by its salted id and
prints the first-fault detail needed to plan a fix.

```
python3 -I tests/scripts/compat_diagnose.py --id <salted-id> --core <path/to/core>
```

The script resolves the id against the private registry, runs that cart through the same bounded
one-process measurement as the sweep (600-frame window, hard per-cart timeout), classifies it on
the ladder and prints the salted id, the rung bitmap, the highest rung, the first fault (rung,
reason class and frame) and, when present, the stop name and the lockup opcode and PC. Pass
`--json` for the same record as JSON, or `--out <ignored path>` to write it to a private file.

Refusals are named and never expose private data: `unknown-id` when the id is not in the registry,
`missing-corpus` when the registry or corpus is absent, `private-input` when the cart resolves
outside the corpus, and `tracked-output` when `--out` resolves into the tracked tree. A timeout is
recorded as `timeout`, not a lost result. The output never contains a cart filename, title, corpus
path or unsalted digest.

## What this does not establish

The ladder does not claim hardware accuracy, exact timing, or that a cart is enjoyable. Rung 6
compares a coarse fingerprint, not pixels or timing. Rung 8 is an owner spot-check on a sample.
A published statement may quote the rung counts and the top first-fault classes with their
counts, and must name the corpus date and the build digest; it must not be read as general
compatibility.
