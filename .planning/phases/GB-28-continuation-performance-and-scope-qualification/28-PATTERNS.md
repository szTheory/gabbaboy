# Phase 28: Continuation, Performance, and Scope Qualification - Pattern Map

**Mapped:** 2026-12-05
**Context:** `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md`
**Artifact groups classified:** 12 across PPU-07–10
**Tracked analogs:** every existing source path named below was verified with `git ls-files`

## File Classification

| New/Modified File or Artifact | Role | Data Flow | Closest Tracked Analog | Match Quality |
|---|---|---|---|---|
| `tests/test_state_fork.c` | test | state save/load and future-output comparison | existing generated DMG fetch/object/window cuts | exact |
| `tests/data/state-forks.json` | config/test data | cut identity, origin and observed-field inventory | current 153-case fork manifest | exact |
| `tests/scripts/verify-state-forks.py` | utility | immutable inventory/witness validation | existing required-field and omission contracts | exact |
| `tests/test_state_codec.c` | test | malformed-state rejection before mutation | CRC-correct semantic-bound and receiver-preservation cases | role-match |
| CGB boundary comparison (new or extended C harness; name TBD) | test | baseline-to-current output/timing comparison | `tests/test_cgb_hdma_partition.c`, `tests/test_cgb_speed_fixture.c` | partial |
| `tests/data/cgb-ppu-baseline.json` (or equivalent; name TBD) | test data | immutable pre-change snapshot | exact-base state pin inputs and CGB fixture digests | partial |
| `tests/measure_core.c` (extend or add a supplemental PPU harness) | test/harness | finite emulated work and output digest | existing core measurement harness | partial |
| `tests/scripts/run-perf-gate.sh`, `tests/scripts/verify-perf-gate.py` | utility | batch Cachegrind collection and receipt evaluation | unchanged legacy gate | exact for legacy; partial for PPU workload |
| `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md` | report | final-head source/result binding | Phase 25/27 evidence records | role-match |
| `docs/ppu-corpus.md`, `docs/support/unreleased.md` | docs | historical and current software support wording | existing evidence and pending-support entries | role-match |
| report checker (extend or add; path TBD) | utility | immutable report/document claim validation | `verify-ppu-fixtures.py`, `verify-support-ledger.py` | partial |
| `tests/CMakeLists.txt`, `tests/expected-tests.txt`, `.github/workflows/ci.yml` | config | registration, inventory, Linux cost route | existing CTest and perf-gate wiring | exact |

These are research/context-derived targets, not additional scope. Choose the smallest existing harness seam, keep the Phase 28 cap at eight plans, and do not add fixtures, dependencies, external tests, or a CGB timing rewrite.

## Pattern Assignments

### D-01–D-04: Public continuation and native state

**Analogs:** `tests/test_state_fork.c`, `tests/data/state-forks.json`, `tests/scripts/verify-state-forks.py`, `tests/test_state_codec.c`, `docs/state-format.md`.

Keep state at the adopted 2/2 format/behavior tokens, the one exact-base disposition, strict rejection before body application, and unchanged battery persistence. Reuse the current 222-descriptor ledger and transactional loader; a new state-format decision is out of scope unless a newly demonstrated wire change requires one.

The fork harness runs a source to a witness, records public state, restores into a poisoned receiver, then compares the continuing branches. Existing source pattern (`tests/test_state_fork.c:1385-1399,1452-1504,1585-1597`):

```c
const gbb_run_result prefix = gbb_run_audio(source, prefix_budget,
    prefix_audio, FORK_AUDIO_CAPACITY, &prefix_count);
...
if (!seed_generated_boundary(case_id, source)) {
    gbb_destroy(target);
    gbb_destroy(baseline);
    gbb_destroy(source);
    return 2;
}
...
const gbb_error save_status = saved == NULL ? GBB_OUT_OF_MEMORY
    : gbb_save_state(source, saved, state_size);
...
const gbb_error loaded = gbb_load_state(target, saved, state_size);
```

After load, preserve the canonical-state comparison and future run/PCM/frame comparisons (`tests/test_state_fork.c:1629-1655,1699-1714`). Keep each cut's origin explicit in `tests/data/state-forks.json`: guest-run witnesses prove reachability; CRC-valid public-load seeds prove accepted-state continuation only. Preserve causal omission controls and CRC-correct invalid-state checks that compare the receiver against its unchanged projection (`tests/scripts/verify-state-forks.py:96-130,1476-1503`; `tests/test_state_codec.c:730-753`).

The current checker owns named background-fetch, FIFO-push, object-fetch, and window-history/fetch rows (`tests/scripts/verify-state-forks.py:38-57`). **Required missing seam:** add a DMG window-restart save/load witness at the restart transition itself. `dmg_window_history` is at the end of a line after the row advances (`tests/data/state-forks.json:1165-1182`); `dmg_fetch_latched_window` is a later high-data fetch cut (`:706-746`). Neither establishes a save at the transition. Compare the restored branch to uninterrupted pixels and timing, and label the witness origin.

### D-05–D-06: CGB-native and DMG-compat regression boundary

**Analogs:** `tests/test_cgb_hdma_partition.c`, `tests/test_cgb_speed_fixture.c`, `tests/test_cgb_colour.c`, `tests/test_cgb_colour_internal.c`, `tests/scripts/verify-state-pins.py`.

Preserve existing CGB path dispatch; do not alter CGB timing. Reuse partitioned output checks and frame digest controls:

```c
for (unsigned speed = 0u; speed <= 1u; ++speed) {
    REQUIRE(hdma_compare_audio(speed, cuts,
        sizeof(cuts) / sizeof(cuts[0]), 0, NULL) == 0);
    REQUIRE(hdma_compare_trace(speed, cuts,
        sizeof(cuts) / sizeof(cuts[0])) == 0);
}
```

**Source:** `tests/test_cgb_hdma_partition.c:629-638`. Public RGB555 frame copying and digest pinning are in `tests/test_cgb_speed_fixture.c:396-430,457-472`; CTest has matching frame-digest mutant/control pairs at `tests/CMakeLists.txt:4999-5027`.

Before producing expectations, select and record the exact immutable pre-change revision, then bind every observation to that revision. Follow the explicit `--rev`/`--base` identity pattern in `tests/CMakeLists.txt:5301-5313` and `tests/scripts/verify-state-pins.py:250-307,330-364`. **Required missing seam:** existing tests cover colour, palette, priority, speed, frame digest, HDMA and partition traces, but no Phase 27 record pins old CGB per-line mode/STAT/HBlank/bus-boundary observations against the pre-change source. Add only the shared-boundary fields needed to show the DMG work left both CGB-native and CGB-DMG-compat behavior unchanged. This is software regression evidence, not hardware timing evidence.

### D-07–D-09: Legacy gate plus separate PPU-heavy Ir measurement

**Analogs:** `tests/measure_core.c`, `tests/scripts/run-perf-gate.sh`, `tests/scripts/verify-perf-gate.py`, `tests/baseline/perf-gate-v1.txt`, `.github/workflows/ci.yml`.

Keep the legacy limit, its three ROM identities, correctness/work pins, paired base/head procedure and evaluator unchanged. The driver builds with a fixed optimized command, measures Cachegrind Ir only, pins build identities, and collects the legacy runs (`tests/scripts/run-perf-gate.sh:72-102,144-162`). The evaluator rejects changed limits or workload pins (`tests/scripts/verify-perf-gate.py:270-287`).

The current harness digest covers WRAM/HRAM only (`tests/measure_core.c:41-47`); its output includes requested and consumed half-dots plus the digest (`:128-149`). **Required missing seam:** add a separately identified, project-owned DMG scene with active background, window and object output; bind its generator/ROM, boot/profile/mode, finite work, independent expected pixels/timing, completed frames, output digests and Ir receipt. Reject blank, disabled-LCD, early-stop or changed-output runs before accepting cost evidence. Record compiler/flags, executable and workload identities, host/Valgrind versions, exact Cachegrind boundary, raw Ir files, repeat counts and variation. Do not add a new pass/fail ratio or infer wall-clock speed from Ir. Real Ir runs use the existing Linux Valgrind CI route (`.github/workflows/ci.yml:635-670`).

### D-10–D-12: Current support report and preserved historical scope

**Analogs:** `.planning/phases/GB-27-window-and-object-timing/27-EVIDENCE.md`, `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-EVIDENCE.md`, `tests/scripts/verify-ppu-fixtures.py`, `tests/scripts/verify-support-ledger.py`, `docs/ppu-corpus.md`, `docs/support/unreleased.md`.

Keep Phase 25's exact four-case historical corpus result (4/4 executed, 0/4 passed with the recorded outcomes) and the five Mealybug exclusions. Do not rerun the external ROMs. The active checker already fixes four current IDs and five exclusions; the nine-case list is preserved historical manifest data (`tests/scripts/verify-ppu-fixtures.py:88-107,595-603`). The old report checker cross-checks structured result counts, process status and rendered rows (`:2864-2921`).

Add a distinct source-bound Phase 28 evidence/report check for observed final-head controls, CGB comparison, cost receipt and claim limits. Update `docs/ppu-corpus.md` to mark the Phase 25 run as historical rather than the current implementation result; connect the new claims to `docs/support/unreleased.md` and the automated support checker. Do not rewrite `25-EVIDENCE.md` or infer a new corpus outcome. Preserve the five exclusions/reasons, all v0.4 accepted gaps, the unreplayed failed Acid2 comparison and unproven cause, archived/released bytes, and physical-hardware/gameplay/CGB-mode-3 limitations.

## Shared Patterns

### Immutable identity and evidence origin

Report exact source revisions and distinguish guest-reached cuts from public-load seeds. Use immutable Git blobs and explicit base/revision identities. Never substitute current HEAD for both baseline and candidate.

### Positive and causal negative controls

Register deliverables in `tests/CMakeLists.txt` and `tests/expected-tests.txt`. Pair each positive with a negative that fails for its intended diagnostic and a passing control; keep test inventory complete. For final qualification, reserve the full integrated suite for the exact Phase 28 head and retain the existing 600-second process limit. Do not treat prior phase runs as final-head proof.

### Model and scope labels

Keep physical DMG, CGB-native, and CGB-DMG-compat paths explicit. Project expectations, current software execution, author-attested historical corpus outcomes, and cost observations are separate evidence classes. No physical hardware, broad compatibility, or CGB mode-3 claim follows.

## No Analog Found

| File/behavior | Reason |
|---|---|
| Save/load at the DMG window restart transition | Current fork cuts cover window history and later fetch, not the restart itself. |
| Immutable old-CGB per-line PPU boundary snapshot | Existing tests have frame/colour and HDMA/audio/trace patterns, but no pinned pre-change mode/STAT/HBlank/bus comparison. |
| PPU-heavy Cachegrind receipt with independent pixel and timing digests | Existing `measure_core.c` hashes WRAM/HRAM and its gate has no representative PPU workload. |
| Phase 28 current-result checker that preserves the Phase 25 historical baseline | Current PPU evidence check is tied to Phase 25; final current support needs a separate source-bound result path. |

## Metadata

**Analog search scope:** `src/core`, `tests/`, `docs/`, `.github/workflows/ci.yml`, Phase 25–28 artifacts
**Search gate:** every named existing code analog verified with `git ls-files`
**Pattern extraction date:** 2026-12-05
