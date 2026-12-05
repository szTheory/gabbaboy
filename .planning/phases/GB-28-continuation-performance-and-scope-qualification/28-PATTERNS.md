# Phase 28: Continuation, Performance, and Scope Qualification - Pattern Map

**Mapped:** 2026-12-05  
**Files analyzed:** 14 likely or proposed artifacts across four deliverables  
**Analogs found:** 12 / 14

Phase 28 has no `28-CONTEXT.md` yet. The paths below are research-derived likely touch points, not locked implementation decisions. All named source analogs were verified as tracked with `git ls-files`.

## File Classification

| New/Modified File or Artifact | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `tests/test_state_fork.c` | test | state save/load, fork, output comparison | same file's generated PPU-cut cases | exact |
| `tests/data/state-forks.json` | config/test data | fixture-to-cut mapping | same file's current 153-case matrix | exact |
| `tests/scripts/verify-state-forks.py` | utility | immutable source/report validation | same file's field/cut/omission contracts | exact |
| `tests/test_state_codec.c`; `tests/scripts/verify-state-contract.py`; `tests/scripts/verify-state-pins.py` | test/utility | state transform and validation | current schema/domain/pin controls | role-match |
| CGB regression tests and `tests/CMakeLists.txt` | test/config | partitioned execution and output comparison | `tests/test_cgb_hdma_partition.c`, `tests/test_cgb_speed_fixture.c` | role-match |
| PPU-heavy measurement harness (path TBD); `tests/scripts/run-perf-gate.sh`; `tests/scripts/verify-perf-gate.py` | test/utility | batch measurement and receipt evaluation | `tests/measure_core.c` plus the existing driver/evaluator | partial |
| Phase report (likely `28-EVIDENCE.md`); `docs/ppu-corpus.md`; `docs/support/unreleased.md`; report checker | report/docs/utility | immutable source-to-result and claim validation | `27-EVIDENCE.md`, `25-EVIDENCE.md`, `verify-ppu-fixtures.py` | partial |

## Pattern Assignments

### Continuation controls — `tests/test_state_fork.c`, `tests/data/state-forks.json`, `tests/scripts/verify-state-forks.py`

**Analog:** existing Phase 26–27 PPU cuts in these tracked files.

The current matrix already has named startup, map/plane, seeded FIFO-push, drain, object-fetch-stage, and window-history cases. Preserve its guest-run witness and public API flow:

```c
size_t prefix_count = 0u;
const gbb_run_result prefix = gbb_run_audio(source, prefix_budget,
    prefix_audio, FORK_AUDIO_CAPACITY, &prefix_count);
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

**Source:** `tests/test_state_fork.c:1385-1399,1452-1504,1585-1597`.

After load, the harness requires canonical bytes and compares future run results, PCM, and frames across bounded slices; the mutant path first poisons the receiving target and verifies omitted assignments retain a distinct legal poison. **Source:** `tests/test_state_fork.c:1629-1655,1699-1714`; omission contracts: `tests/scripts/verify-state-forks.py:96-130,1476-1503`.

The checker owns exact fixture IDs and required fields instead of trusting labels emitted by the C harness:

```python
FETCH_CUT_FIXTURE_IDS = (
    "dmg_fetch_startup", "dmg_fetch_map_address", "dmg_fetch_low_address",
    "dmg_fetch_low_data", "dmg_fetch_high_address", "dmg_fetch_latched_window",
    "dmg_fetch_wrapped_ring_current", "dmg_fetch_seeded_push_current", "dmg_fetch_drain",
    "dmg_object_wait", "dmg_object_low_address", "dmg_object_low_data",
    "dmg_object_high_address", "dmg_object_high_data", "dmg_object_merge",
    "dmg_object_overlap", "dmg_window_history",
)
```

**Source:** `tests/scripts/verify-state-forks.py:38-57`.

**Gap to carry into planning:** `dmg_window_history` saves at the end of a visible line after the window row advances (`tests/data/state-forks.json:1165-1182`); `dmg_fetch_latched_window` saves later in high-data fetch (`:706-746`). Neither is explicitly a save at the window restart transition. If Phase 28's required cut means the restart itself, add an actual restart predicate/witness and an omission consequence; do not count the broad `ppu_fifo_window` category as proof. Keep field-specific hostile-state controls in `tests/test_state_codec.c` and preserve the already adopted state compatibility pins.

### CGB regression — existing CGB C harnesses and `tests/CMakeLists.txt`

**Closest analogs:**

- `tests/test_cgb_hdma_partition.c:629-638` compares audio and timestamped trace across cuts in both speed modes:

```c
for (unsigned speed = 0u; speed <= 1u; ++speed) {
    REQUIRE(hdma_compare_audio(speed, cuts,
        sizeof(cuts) / sizeof(cuts[0]), 0, NULL) == 0);
    REQUIRE(hdma_compare_trace(speed, cuts,
        sizeof(cuts) / sizeof(cuts[0])) == 0);
}
```

- `tests/test_cgb_speed_fixture.c:396-430,457-472` uses public frame-copy metadata and a pinned RGB555 digest. Its CTest registration includes frame-digest mutation and clean-control pairs (`tests/CMakeLists.txt:4999-5027`).

Reuse both-mode/speed comparisons, bounded partition cuts, stable output digests, and an effective mutation control. The existing suite covers colour/priority/palette, speed, HDMA and frame output; no current Phase 27 artifact was found that pins the old CGB per-line mode/STAT/HBlank timestamp sequence across the DMG transfer changes. If Phase 28 claims those shared timing paths remain unchanged, add a comparison against an explicit immutable pre-change source and record its exact observed boundary fields. Keep CGB timing claims software-only.

### Deterministic cost — measurement harness, existing gate driver, and evaluator

**Analogs:** `tests/measure_core.c`, `tests/scripts/run-perf-gate.sh`, `tests/scripts/verify-perf-gate.py`, `tests/baseline/perf-gate-v1.txt`.

The existing driver uses one fixed optimized compiler command, Cachegrind Ir-only measurement, a pinned base build, two head runs, and a separate evaluator. **Sources:** `tests/scripts/run-perf-gate.sh:72-102,144-162`; limit-drift rejection: `tests/scripts/verify-perf-gate.py:270-287`.

```c
static uint64_t guest_digest(const gbb_instance *machine) {
    uint64_t hash = UINT64_C(14695981039346656037);
    for (uint32_t address = 0xc000; address <= 0xdfff; ++address)
        hash = digest_byte(hash, gbb_peek_ram(machine, (uint16_t)address));
    for (uint32_t address = 0xff80; address <= 0xfffe; ++address)
        hash = digest_byte(hash, gbb_peek_ram(machine, (uint16_t)address));
    return hash;
}
```

**Source:** `tests/measure_core.c:41-47`; its output records requested/consumed half-dots and digest at `:128-149`.

Keep the existing three workloads, cumulative base, Ir/repeat limits, consumed-work pins and output hashes unchanged. The current harness measures the `original-wram-tracer-1m-half-dots-v1` workload and hashes WRAM/HRAM; it does not provide a PPU-heavy scene, frame digest, or frame/timing metadata. Add a separately identified measurement and receipt/control path; do not fold a new threshold into the legacy policy. Research observed no local Valgrind executable, while the established hosted measurement is the Linux perf-gate job, so real Ir evidence must come from that supported runner.

### Final support report — immutable evidence plus pending support docs

**Analogs:** `.planning/phases/GB-27-window-and-object-timing/27-EVIDENCE.md`, `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-EVIDENCE.md`, `tests/scripts/verify-ppu-fixtures.py`, and `tests/scripts/verify-support-ledger.py`.

Use the phase evidence pattern to bind exact source/build, per-case result rows, denominators, actual process statuses, focused-control outcomes and explicit limits. The Phase 25 report checker demonstrates cross-checking the JSON counts, captured command result, and rendered Markdown table (`tests/scripts/verify-ppu-fixtures.py:2864-2921`). The managed support-ledger generator validates structured claims and renders versioned ledgers; pending entries belong in `docs/support/unreleased.md` with source, model, execution mode, rights, disposition and destination (`docs/support/unreleased.md:1-8`).

Do not overwrite Phase 25's 4/4-executed, 0/4-passed baseline. Add a distinct final-head result binding/check so the historical baseline and Phase 28 run remain separately queryable. `docs/ppu-corpus.md` currently describes that historical baseline; changing its current-results wording requires a corresponding checker update. Keep the five Mealybug exclusions and v0.4 accepted gaps as exclusions/limitations, not zero-result rows or inferred closures.

## Shared Patterns

### Source and report identity

Use immutable Git blobs and explicit source revisions for checks; report validators should cross-check actual output bytes, run statuses and rendered tables. Preserve exact historical source/result identities. Existing reference: `tests/scripts/verify-ppu-fixtures.py:269-280,2864-2921`.

### CTest negative controls

Register focused positives and causal negatives together in `tests/CMakeLists.txt`; a mutant must fail for the intended diagnostic and its control case must still pass. Existing CGB pattern: `tests/CMakeLists.txt:4999-5027`.

### Profile separation

The new fetch path is DMG-physical-profile scoped; CGB native and CGB-DMG-compat paths stay on their existing dispatch. Keep model, execution mode and hardware qualification explicit in evidence.

## Stale Research Assumptions and Missing Seams

- **State policy is already adopted.** D-298 established the single combined unreleased 2/2 state-format/behavior transition before the Phase 26–27 pipeline edits; Phase 27's final state inventory is 222 descriptors. Treat A2 as completed history, not an open compatibility decision or extra pin change.
- **The active corpus checker is not a nine-row checker.** It fixes four active Mooneye IDs and five exclusions (`tests/scripts/verify-ppu-fixtures.py:88-107,595-603`). The nine-row structure is retained only as historical manifest provenance. A5's instruction not to treat the checker as current D-297 authority is stale.
- **Continuation coverage is no longer just a broad FIFO/window category.** The checker contains 17 named current PPU cut fixtures and required field contracts. Refine the remaining exact transition question: no fixture explicitly names the window restart cut.
- **Phase 27 has now exposed the CGB shared seams.** A3 can be finalized from the changed shared transfer/mode path. Existing CGB tests offer trace/audio partition and frame digest patterns, but not an old-path per-line mode/STAT/HBlank snapshot.
- **Phase 27's final status differs from its plan-time summary prose.** Current `.planning/STATE.md` and `27-VERIFICATION.md` say PPU-04/05/06 are complete within the declared software scope and Phase 27 is verified; the `27-08-SUMMARY.md` accomplishment paragraph still carries the pre-verification “gaps/pending” status. Use the final verification/state for scope context, not that stale paragraph.

## No Analog Found

| File/behavior | Reason |
|---|---|
| PPU-heavy Cachegrind receipt that binds frame pixels and timing metadata | Existing `measure_core.c` digests only WRAM/HRAM; the old gate has no PPU workload identity. |
| CGB old-path per-line mode/STAT/HBlank snapshot against a pre-change source | Current CGB regression tests cover colour/frame output and partitioned HDMA/audio/trace, not this exact PPU-boundary baseline. |
| Phase 28 final-run report checker distinct from Phase 25 historical evidence | Existing PPU `--check-evidence` pins Phase 25 baseline facts; a separate current final-head binding is needed. |

## Metadata

**Analog search scope:** `src/core`, `tests/`, `docs/`, `.planning/phases/GB-25*`, `.planning/phases/GB-27*`, `.planning/phases/GB-28*`  
**Files scanned:** 14 direct analog/source files plus current phase records  
**Pattern extraction date:** 2026-12-05
