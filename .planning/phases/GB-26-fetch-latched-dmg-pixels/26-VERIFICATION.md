---
phase: GB-26-fetch-latched-dmg-pixels
verified: 2026-12-05T06:22:42Z
status: passed
score: 19/19 must-haves verified
covered_files:
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-01-PLAN.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-01-SUMMARY.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-02-PLAN.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-02-SUMMARY.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-03-PLAN.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-03-SUMMARY.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-04-PLAN.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-04-SUMMARY.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-05-PLAN.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-05-SUMMARY.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-06-PLAN.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-06-SUMMARY.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-07-PLAN.md
  - .planning/phases/GB-26-fetch-latched-dmg-pixels/26-07-SUMMARY.md
  - docs/state-format.md
  - src/core/gabbaboy.c
  - src/core/gabbaboy_test.h
  - tests/CMakeLists.txt
  - tests/baseline/state-goldens-v1.json
  - tests/data/state-compatibility.json
  - tests/data/state-forks.json
  - tests/expected-tests.txt
  - tests/scripts/test-state-fork-mutant-controls.py
  - tests/scripts/verify-planning-labels.py
  - tests/scripts/verify-ppu-fixtures.py
  - tests/scripts/verify-state-contract.py
  - tests/scripts/verify-state-forks.py
  - tests/scripts/verify-state-mutants.py
  - tests/scripts/verify-state-pins.py
  - tests/test_ppu.c
  - tests/test_state_codec.c
  - tests/test_state_fork.c
covered_digest: "v4:sha256:4ee633bade1902ae042f5c4c318da80951b240424f145bd8303dca08084690d8"
behavior_unverified: 0
overrides_applied: 0
decision_coverage:
  honored: 11
  total: 11
  not_honored: []
human_verification: []
---

# Phase 26: Fetch-Latched DMG Pixels Verification Report

**Phase Goal:** Supported DMG background/window pixels reflect the bytes fetched on the machine timeline, including register-write and fine-scroll boundary cases.
**Verified:** 2026-12-05T06:22:42Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|---|---|---|
| 1 | Tile-map and low/high plane writes affect only data whose fetch has not yet occurred; changing VRAM after fetch cannot rewrite queued pixels. | ✓ VERIFIED | `ppu_fetcher_step_dmg` reads and retains map, low-plane, and high-plane values at separate stages (`src/core/gabbaboy.c:3684–3750`). Current-head map/plane/register controls in the focused PPU CTest selection passed. The compiled shared-latch mutant was rejected by `ppu_fetch_mutant_controls`. |
| 2 | The supported DMG background/window path emits decoded pixel data from a bounded per-instance FIFO, with startup/fine-scroll discard matching independent expected pixels and timestamps; the four Mooneye cases are timing observations, not pixel references. | ✓ VERIFIED | Per-instance fixed-capacity FIFO stores decoded raw colors; output shades the dequeued color with the live palette (`src/core/gabbaboy.c:3757–3790`, `3885–3935`). The current-head `^ppu_` selection passed 33/33 in 65.73 seconds; current `frame_composition_bg` and `frame_composition_window` cases also passed directly. Independent expectations and source-copy negative controls are in `tests/test_ppu.c` and `tests/scripts/verify-ppu-fixtures.py`. |
| 3 | Split execution and focused save/load preserve partial fetch/FIFO state under an explicit format/behavior compatibility decision; per-instance controls reject hidden cross-instance state. | ✓ VERIFIED | Current builds passed `state_fetch_tracer`, `state_semantic_bounds`, and the nine-cut `state_fetch_forks` checker. The nine state-fork inputs are byte-identical to the current source head. The state format is explicitly 2/2 and load validates the complete body before applying it. |
| 4 | Map identity, coarse scroll, and row are sampled at the map-address stage; low/high plane bytes and their LCDC.4/fine-SCY inputs are sampled separately, so later changes affect only future fetches. | ✓ VERIFIED | Stage-specific addresses and retained bytes are visible in `src/core/gabbaboy.c`; independent before/after scenes and value checks run through `ppu_fetch_map`, `ppu_fetch_planes`, and `ppu_fetch_registers` in the passing current-head PPU selection. |
| 5 | Queued pixels retain raw color identity while BGP remains live at output, and the guest bus still blocks mode-3 VRAM writes. | ✓ VERIFIED | The FIFO stores two-bit colors; `ppu_pixel_shade` is called when output is consumed. Guest-mode access and palette cases are part of the passing `ppu_fetch_palette` and `ppu_fetch_controls` checks. |
| 6 | Stable fine-scroll values N=0..7 produce the first output 8+N dots / 16+2N half-dots after the declared origin, from source column N. | ✓ VERIFIED | The eight fixed output/time/source-column expectations are independent values in `tests/scripts/verify-ppu-fixtures.py` and `tests/test_ppu.c`; startup and timing controls passed in the current-head PPU selection. |
| 7 | Fine-scroll delay and source adjustment occur once; strict before/after startup writes follow the declared software contract, partitioning preserves output/timestamps, and exact same-callback ordering remains unclaimed. | ✓ VERIFIED | `ppu_transfer_dot_dmg` retains the startup fine-scroll value after the declared callback boundary. Startup, partition, and timing controls passed. The code and evidence do not make a same-callback bus-collision claim. |
| 8 | Window pixels use the selected window map and separately sampled planes, with independent expectations across WX/WY/internal window line and signed/unsigned tile-data/map choices. | ✓ VERIFIED | Window source selection and the fetch latches are in the DMG fetch path. The passing PPU selection covers map, plane, and window controls; the current `frame_composition_window` case also passed against fixed expected pixels. |
| 9 | Window source transitions and partial fetched data remain serializable; detailed restart/stall and object behavior stay outside this phase's claims. | ✓ VERIFIED | The live window source and cursor are validated and serialized. Current `state_fetch_tracer` and nine-cut state-fork checks pass; the phase evidence explicitly keeps detailed restart/object timing in Phase 27. |
| 10 | FIFO empty/full/wrapped/pending-push states remain bounded; a refused push retains sampled bytes and cursor until capacity returns. | ✓ VERIFIED | Capacity and cursor guards precede enqueue progress in `ppu_fetcher_step_dmg`. FIFO, lifecycle, and named mutation controls passed in the current-head PPU selection. |
| 11 | Two DMG machines interleaved over different run partitions produce the same individual outputs and state as isolated machines. | ✓ VERIFIED | The current-head `ppu_fetch_mutant_controls` test rejects the shared-latch mutant at its machine-A pixel assertion; the passing PPU selection also includes `ppu_fetch_isolation`. |
| 12 | Reset, LCD disable/enable, and line transitions initialize or retain fetch state as specified; CGB and DMG-on-CGB profiles remain outside the new DMG-only path. | ✓ VERIFIED | Lifecycle tests passed. The new fetcher is gated by `model_is_dmg(m)`; other profiles remain on the pre-existing fetch path. The current Phase 25 boundary checker passed with only the exact pinned Phase 26 core blobs permitted. Phase 26 does not claim new CGB output qualification. |
| 13 | Each reachable fetch address/data stage, pending push, populated wrapped ring, and partial fine-scroll startup has a witnessed public save cut. | ✓ VERIFIED | A fresh run of `verify-state-forks.py --fetch-forks --rev 459c953c05a64096735bc727d8fb3609cd18fa80` passed all nine cuts. The core, test, manifest, and checker inputs are byte-identical to the current source head. |
| 14 | A separately advanced and poisoned matching receiver resumes with identical future pixels, timestamps, run/audio results, and canonical state bytes. | ✓ VERIFIED | The focused public state tracer passed stage-4 partial-fetch continuation, including expected pixels and canonical-byte equality. The nine-cut fork checker also passed its clean public continuations. |
| 15 | Every new serialized fetch member has a meaningful witness and an omission control that fails at its named discrepancy; setup failure, crash, or timeout cannot count as a semantic kill. | ✓ VERIFIED | The current-source fetch-fork omission self-test passed its missing, duplicate, unknown-field, false-kill, and wrong-revision controls. The 26-06 report records nine clean baselines and nine target-only omissions. |
| 16 | Native state changes exactly from format/behavior 1/1 to 2/2; old/mixed versions are rejected before body application without changing the destination or battery persistence. | ✓ VERIFIED | `state_fetch_tracer` passed old-token and checksum-correct hostile-body refusals with unchanged instance/RAM/ROM. `state_semantic_bounds` passed non-mutating refusal. The 2/2 public contract and unchanged battery policy are in `docs/state-format.md`. |
| 17 | All introduced latch/cursor fields are serialized, domain-checked, initialized, and documented; the updated state inventory is complete. | ✓ VERIFIED | Current-head field-census check passed with 207 rows. The state format document describes the 2/2 field inventory and bounds; current state tracer and semantic-bound tests passed. |
| 18 | One exact-base D-298 disposition binds the coupled 1/1-to-2/2 token/pin change and rejects stale, mixed, missing, duplicate, or unrelated evidence. | ✓ VERIFIED | `verify-state-pins.py --self-test-phase26` passed both compatibility-control cases (including the requirement that both tokens advance together). `verify-ppu-fixtures.py --check-fetch-evidence --rev 097e30e600846871299d2d3ea7366a8e0d1f1108` passed against current source. |
| 19 | Phase evidence preserves the actual software outcomes, historical four Mooneye non-passes, five excluded image cases, and Phase 27/28 boundaries without implying hardware equivalence. | ✓ VERIFIED | Current-head evidence check passed with six source-bound summaries, six evidence families, four historical outcomes, and five exclusions. The boundary check passed. No external ROM was run during this verification. |

**Score:** 19/19 truths verified (0 present, behavior-unverified).

### Scope Prohibitions Retained

Plan 26-01 retains two descriptor-less transparency prohibitions as `status: unresolved` with `verification: null`. I checked each against the phase goal, source, evidence record, and current controls; both constrain claims rather than add user-facing behavior:

| Prohibition | Verification evidence | Disposition |
|---|---|---|
| Do not present modeled software pixels or Mooneye observations as measured hardware truth. | The goal is explicitly software-timeline behavior. `26-EVIDENCE.md` labels the claim `software-only` and the model “not measured hardware”; `docs/ppu-corpus.md` says the ROM results are not physical measurements. The immutable evidence checker requires that model/scope and its controls reject relabeling it as a hardware measurement. | The prohibited claim is absent and the limit is verified. The plan's descriptor-less flag remains visible; no hardware observation is required. |
| Do not broaden the supported-DMG claim to CGB or excluded image cases. | The new fetch path is called only under `model_is_dmg(m)`, with the existing CGB path kept separate. The current boundary check permits only the exact pinned Phase 26 core blobs; evidence preserves all five image exclusions and controls reject changed exclusions. | The supported-profile boundary is verified and retained. The plan's descriptor-less flag remains visible; no CGB gameplay or image review is required. |

These flags remain recorded as unresolved in the plan; this report does not promote the support claim or remove either limit. The evidence is sufficient to establish that the Phase 26 implementation and reports respect both limits, so they do not require a human gameplay or perception check.

## Required Artifacts

| Artifact | Expected | Status | Details |
|---|---|---|---|
| `src/core/gabbaboy.c`, `src/core/gabbaboy_test.h` | DMG stage fetch, per-instance raw-color FIFO, composition, state descriptors and private test seam | ✓ VERIFIED | Substantive implementation is called from the existing dot coordinator; CGB remains on the separate legacy path. |
| `tests/test_ppu.c`, `tests/scripts/verify-ppu-fixtures.py` | Independent pixels/timings, causal boundary controls, and source-copy semantic mutants | ✓ VERIFIED | Registered PPU controls passed 33/33; expected pixels and timestamps are checked independently of runtime output. |
| `tests/test_state_codec.c` | Partial-fetch restore, state version refusal, semantic bounds and transactional behavior | ✓ VERIFIED | Fresh named `state_fetch_tracer` and `state_semantic_bounds` invocations passed. |
| `tests/test_state_fork.c`, `tests/data/state-forks.json`, `tests/scripts/verify-state-forks.py` | Reachable fetch cuts, continuations, field omission controls | ✓ VERIFIED | Nine current-source cuts passed; negative controls rejected false evidence. |
| `docs/state-format.md`, `tests/scripts/verify-state-contract.py`, `tests/scripts/verify-state-mutants.py` | 2/2 state contract, field census, domain and omission controls | ✓ VERIFIED | Current-head field census passed with 207 rows; state docs and descriptors agree. |
| `tests/scripts/verify-state-pins.py`, `tests/data/state-compatibility.json`, `tests/baseline/state-goldens-v1.json` | Exact-base compatibility disposition and canonical pins | ✓ VERIFIED | Phase 26 token/disposition self-tests passed; evidence binds the three fixture pins. |
| `tests/CMakeLists.txt`, `tests/expected-tests.txt`, `tests/scripts/verify-planning-labels.py` | Registered focused checks and expected test inventory | ✓ VERIFIED | Named controls are registered; planning-label controls and current focused suite agree. |
| `.planning/phases/GB-26-fetch-latched-dmg-pixels/26-EVIDENCE.md` | Software-only, source-bound results and retained historical scope | ✓ VERIFIED | Current-head check validates the evidence summary, families, ROM outcomes, and exclusions. |

## Key Link Verification

| From | To | Via | Status | Details |
|---|---|---|---|---|
| DMG fetch stages in `src/core/gabbaboy.c` | `tests/test_ppu.c` | Private observations plus backing-byte mutations and guest bus access | ✓ WIRED | The CTest registrations execute map, plane, register, palette, window, startup, FIFO, isolation, and lifecycle cases. |
| DMG fetch state descriptors and `gbb_load_state` | `tests/test_state_codec.c` / `tests/test_state_fork.c` | Public save/load and validate-before-apply | ✓ WIRED | Named tracer, semantic-bound, and nine-cut fork checks passed against current source bytes. |
| `tests/data/state-forks.json` | `tests/test_state_fork.c` | Checker-generated exact predicates, witnesses, and omission cases | ✓ WIRED | `verify-state-forks.py` ran all nine cuts; current inputs match the pinned source. |
| State compatibility data and goldens | `tests/scripts/verify-state-pins.py` | Exact base, coupled version tokens, and canonical fixture identities | ✓ WIRED | Phase 26 state-pin controls passed; the negative controls refuse malformed token tuples. |
| `tests/scripts/verify-ppu-fixtures.py` | `26-EVIDENCE.md` | Current source closure, required evidence families, model and claim scope | ✓ WIRED | The current-head `--check-fetch-evidence` and boundary checks passed. |
| `tests/CMakeLists.txt` | Test and evidence commands above | CTest targets, labels, bounded timeouts, and expected-test inventory | ✓ WIRED | The fresh focused `^ppu_` selection passed 33/33. State tracer/fork and pin checks were also run by name. |

The GSD direct-reference checker could not infer several source-to-test or JSON-to-checker links because they are connected through CTest registrations and checker arguments rather than literal source-file references. I traced those paths through `tests/CMakeLists.txt` and ran the corresponding targets; none are orphaned.

## Data-Flow Trace (Level 4)

| Artifact | Data | Source | Produces real data | Status |
|---|---|---|---|---|
| `ppu_fetcher_step_dmg` → `ppu_transfer_dot_dmg` | VRAM map/planes → retained stage latches → decoded raw FIFO colors → output-time BGP shade → `frame_working` | The current per-instance `m->vram` bytes and sampled registers | Yes | ✓ FLOWING |
| Native state codec | Stage, latch, FIFO, cursor, and machine fields | The live `gbb_instance`, serialized field-by-field and validated before apply | Yes | ✓ FLOWING |

This is a native C core; no network/database data-flow path applies. Values rendered by the DMG pipeline come from the machine's VRAM and sampled fetch state, not a static response or mock.

## Behavioral Spot-Checks

| Behavior | Command/evidence | Result | Status |
|---|---|---|---|
| Current-head supported-DMG PPU cases | `cmake --build --preset phase1 --target test_ppu test_ppu_corpus`; isolated CTest selection `-R '^ppu_'`; direct `test_ppu frame_composition_bg` and `frame_composition_window` | 33/33 selected CTests passed in 65.73s; both direct composition cases passed; `ppu_fetch_mutant_controls` rejected the shared-latch mutant in 6.34s; source/test/checker inputs match current HEAD | ✓ PASS |
| Partial fetch public save/load | `build/tests/test_state_codec state_fetch_tracer` | Passed; expected pixels, partial stage continuation, prior-version refusal, hostile-body non-mutation | ✓ PASS |
| Invalid state bounds | `build/tests/test_state_codec state_semantic_bounds` | Passed; checksum-correct refusal left the destination unchanged | ✓ PASS |
| Reachable save/load cuts | `verify-state-forks.py --fetch-forks --rev 459c953c05a64096735bc727d8fb3609cd18fa80` | Nine cuts passed; relevant implementation and test inputs are byte-identical to current HEAD | ✓ PASS |
| Omission checker negative controls | `verify-state-forks.py --self-test-fetch-omission-controls --rev 459c953c05a64096735bc727d8fb3609cd18fa80` | Missing, duplicate, unknown field, false kill, and wrong revision all refused | ✓ PASS |
| State field census | `verify-state-contract.py --field-census --rev 097e30e600846871299d2d3ea7366a8e0d1f1108` | 207 state fields passed against current committed source and current executable | ✓ PASS |
| Compatibility pin controls | `verify-state-pins.py --self-test-phase26` | Both exact-base and paired-token tests passed | ✓ PASS |
| Phase evidence and scope | `verify-ppu-fixtures.py --check-fetch-evidence --rev 097e30e600846871299d2d3ea7366a8e0d1f1108` and `--check-boundaries` | Current software evidence and Phase 25 boundaries passed; four historical ROM non-passes and five image exclusions preserved | ✓ PASS |

The attempt to run the field-census checker against the older 26-06 commit was correctly refused because its `tests/CMakeLists.txt` did not include later 26-07 registrations. I reran the census against the immutable current Phase 26 head and it passed. No external ROM or corpus was executed.

## Probe Execution

No Phase 26 plan or summary declares a `probe-*.sh` script; probe execution is not applicable. The documented checks are the named CTest and source-bound checker controls above.

## Test Quality Audit

| Test File | Linked Requirement | Active | Skipped | Circular | Assertion Level | Verdict |
|---|---|---|---|---|---|---|
| `tests/test_ppu.c` | PPU-03 | Active named scenarios | 0 disabled | No | Value and multi-step behavior | PASS — fixed pixels/timestamps plus causal before/after mutations |
| `tests/test_state_codec.c` | PPU-03 | Active named state cases | 0 disabled | No | Value and multi-step behavior | PASS — public continuation, transactional refusal, expected/canonical bytes |
| `tests/test_state_fork.c` and `tests/data/state-forks.json` | PPU-03 | 9 fetch cuts | 0 disabled | No | Behavioral | PASS — required field witnesses and semantic omission outcomes |
| `tests/scripts/verify-ppu-fixtures.py`, `verify-state-contract.py`, `verify-state-forks.py`, `verify-state-pins.py` | PPU-03 | Active checker/negative-control modes | 0 disabled | No | Value/protocol | PASS — fixed expected data, immutable source binding, and refusal controls |
| `tests/scripts/test-state-fork-mutant-controls.py` | PPU-03 | Full-matrix or fetch-focused mode | 5 conditional skips divide the two modes; each mode runs its own controls | No | Behavioral/protocol | PASS — the conditional decorators select complementary test classes; no requirement check is unconditionally disabled |

**Disabled requirement tests:** 0 unconditional → no blocker. **Circular expected-value generation:** 0. **Insufficient assertions:** 0. Expected pixels/timestamps are fixed project-owned values; test tooling creates temporary mutant inputs but does not derive expected pixels from the system under test. No external hardware/image oracle is claimed or required by PPU-03.

## Requirements Coverage

| Requirement | Source plans | Description | Status | Evidence |
|---|---|---|---|---|
| PPU-03 | 26-01 through 26-07 | Supported-DMG BG/window fetch stages latch bytes and feed a bounded per-instance raw-color FIFO so later VRAM/register writes cannot change fetched pixels. | ✓ SATISFIED by Phase 26 implementation | Current focused PPU tests, independent expected pixels/timestamps, partial state tracer, nine public state cuts, and current evidence/scope checks pass. `.planning/REQUIREMENTS.md` remains Pending until the phase workflow commits its completion transition. |

No Phase 26-mapped requirement was absent from all plans; no orphaned requirement was found.

## Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|---|---|---|---|---|

No unresolved `TBD`, `FIXME`, or `XXX` markers, empty implementation stubs, ignored output values, or console-only handlers were found in the modified implementation/test files. The empty-list and early-return matches in helper code are control/error paths, not missing behavior.

## Human Verification Required

None. The phase is a core-library implementation with no user-facing gameplay acceptance criterion. The two descriptor-less plan flags are disclosed above; their scope limits are established by source, fixed evidence, and negative controls. No gameplay, image-perception, physical-hardware, or external-ROM action is needed.

## Gaps Summary

No Phase 26 goal gaps remain. The current code and focused controls establish the supported-DMG software behavior and preserve the scoped state compatibility break. Exact same-callback ordering remains unclaimed. The historical Phase 25 Mooneye result remains 4/4 executed and 0/4 passing, with no rerun; five image cases remain excluded. Phase 27 owns detailed window restart/object timing, and Phase 28 owns final integrated qualification and performance reporting. None of these limits are silently promoted to hardware or broad compatibility claims.

---

_Verified: 2026-12-05T06:22:42Z_  
_Verifier: the agent (gsd-verifier)_
