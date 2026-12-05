# Phase GB-27: Window and Object Timing - Pattern Map

**Mapped:** 2026-12-05  
**Files analyzed:** 15 likely implementation, test, state-contract, and inventory files  
**Analogs found:** 15 / 15 (the new DMG object-fetch state has only a partial analog in the background fetcher)

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `src/core/gabbaboy.c` | component | event-driven, transform | Its DMG background fetcher, mode setter, and state codec | partial for object progress; exact for the owners and state boundaries |
| `tests/test_ppu.c` | test | event-driven, transform | Existing original-guest window, sprite, priority, palette, and mode tests | exact |
| `tests/test_dma.c` | test | event-driven, request-response | Existing PPU/OAM-DMA overlap and CPU access guest cases | role-match |
| `tests/test_state_codec.c` | test | request-response, transform | `state_fetch_tracer` and `state_semantic_bounds` cases | exact |
| `tests/test_state_fork.c` | test | request-response | Public save/load continuation and field-omission controls | exact |
| `tests/data/state-forks.json` | test | batch | Existing generated DMG fetch-cut and field-witness inventory | exact |
| `tests/scripts/verify-ppu-fixtures.py` | utility | transform, batch | Owned-pixel and owned-boundary expectation tables and causal mutants | exact for project-owned observation checks |
| `tests/CMakeLists.txt` | config | batch | Focused PPU, DMA, state, census, pin, and fork registrations | exact |
| `tests/expected-tests.txt` | config | batch | Existing immutable test-name inventory | exact |
| `tests/scripts/verify-state-contract.py` | utility | transform | Executable/documented state census and schema-negative controls | exact |
| `docs/state-format.md` | utility | batch | Existing field census, accepted-domain table, and lifecycle table | exact |
| `tests/scripts/verify-state-forks.py` | utility | batch | Generated-boundary and field-witness validation | exact |
| `tests/baseline/state-goldens-v1.json` | test | batch | Existing 2/2 canonical state pins | exact |
| `tests/data/state-compatibility.json` | config | batch | Existing single D-298 1/1-to-2/2 disposition | exact policy anchor; update only if the final 2/2 pin digest requires it |
| `tests/scripts/verify-state-pins.py` | utility | batch | D-298 exact-base, token-pair, and evidence validation | exact policy guard |

The primary implementation and tests are existing files. Do not introduce new external fixtures: Phase 27's expected pixels and event records belong to project-owned original guests and independent tables.

## Pattern Assignments

### `src/core/gabbaboy.c` (component, event-driven/transform)

**Analog:** the existing DMG background fetch/output path, current object selection/composition, and the single mode/STAT owner.

The background FIFO and sampled-byte stages are the closest implementation analog for bounded object progress. This is a partial match: object selection exists, but object planes are currently read during composition and timing uses a scalar stall. Extend the DMG branch with per-instance bounded latches and explicit progress; keep the legacy CGB branch guarded.

**Fetch/output pattern** (lines 3885-3924; output line 3927 onward):

```c
static void ppu_transfer_dot_dmg(gbb_instance *m) {
    if (m->ppu_transfer_complete) {
        ppu_set_mode(m, 0u);
        return;
    }
    if (m->ppu_transfer_age <= m->ppu_fine_scroll)
        m->ppu_fine_scroll = (uint8_t)(m->scx & 7u);
    ppu_fetcher_step_dmg(m);
    const uint8_t startup_dots = (uint8_t)(8u + m->ppu_fine_scroll);
    if (m->ppu_transfer_age < startup_dots) ++m->ppu_transfer_age;
    if (m->ppu_transfer_age < startup_dots) return;
    if (m->ppu_mode3_stall != 0u) {
        --m->ppu_mode3_stall;
        return;
    }
    if (m->ppu_fifo_count == 0u) return;
```

Current `ppu_object_color` scans selected sprites and resolves transparency and rank before returning the winning object's attributes (lines 3416-3455). `ppu_pixel_shade` then applies the winner's behind-background flag and live palette (lines 3463-3475). Preserve that ordering, but source object color/metadata from fetched raw latches. Priority must use raw BG index, not its palette shade.

**Window restart pattern** (inside the DMG transfer loop, lines 3900-3918):

```c
        m->ppu_window_started = 1u;
        /* This supported-DMG window transition discards the pending BG fetch
         * and queued BG pixels; neither may be relabeled as window data. Start
         * the window map cursor and output quota at this source boundary. */
        m->ppu_fifo_head = 0u;
        m->ppu_fifo_count = 0u;
        m->ppu_fetch_enqueued = 0u;
        m->ppu_fetch_stage = PPU_FETCH_STAGE_MAP_ADDRESS;
        m->ppu_fetch_phase = 0u;
        m->ppu_fetch_source_cursor = 0u;
        ppu_fetch_latches_clear(m);
        return;
```

Extend this restart's state only for supported ordinary entry/restart facts, keeping output X and unrelated object metadata intact. Existing code comments and tests expressly avoid claiming complex WX/toggle timing.

**Shared boundary and bus pattern** (`ppu_set_mode` lines 1466-1482; bus predicates lines 2060-2076):

```c
static int cpu_vram_access_allowed(const gbb_instance *m) {
    return (m->lcdc & 0x80u) == 0 || m->ppu_mode != 3u;
}
static int cpu_oam_access_allowed(const gbb_instance *m) {
    return (m->lcdc & 0x80u) == 0 || m->ppu_mode == 0u || m->ppu_mode == 1u;
}
```

Keep one `ppu_set_mode` transition responsible for STAT edge updates and let these mode-derived predicates consume it. Do not add separate HBlank, STAT, LY, or CPU-unlock deadlines. The shared half-dot coordinator remains the ordering owner (lines 4286-4291).

**State pattern** (descriptor examples lines 1043-1051; semantic bounds lines 4993-5029; loader lines 5305-5342):

```c
{ 198u, "ppu_fetch_map_address", 2u, 1u,
  offsetof(gbb_instance, ppu_fetch_map_address), sizeof(uint16_t),
  STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
{ 199u, "ppu_fetch_map_row", 1u, 1u,
  offsetof(gbb_instance, ppu_fetch_map_row), sizeof(uint8_t),
  STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
```

Add each continuation field to the instance, descriptor order, scalar bounds, and cross-field stage/selection relations. Follow the validate-before-apply loader: validate all state before mutating the destination. Keep new DMG state zero/inactive on legacy profiles where the existing model rules require it.

### `tests/test_ppu.c` (test, event-driven/transform)

**Analog:** current independent original-guest palette, window, sprite-composition, priority, and timing cases.

**Hand-authored pixel expectations** (`frame_composition_priority`, lines 1819-1859):

```c
const uint8_t overlap_oam[] = {
    16, 8, 4, 0,       /* transparent, but first in OAM */
    16, 16, 1, 0x80,   /* behind nonzero BG */
    16, 12, 2, 0,      /* smaller X wins in overlap */
    16, 12, 1, 0        /* equal X loses to lower OAM index */
};
...
memset(expected, 1, sizeof(expected));
for (unsigned y = 0; y < 8; ++y)
    for (unsigned x = 4; x < 12; ++x) expected[y * WIDTH + x] = 3;
REQUIRE(run_image("priority_transparency_x_and_oam", &p, 0x93, expected, 0) == 0);
```

Use the same original guest construction and explicit expected buffer style for raw-color transparency, nonidentity palettes, winner-before-background masking, and no-lower-ranked-object leakage. The current sprite and priority tests cover composition, not fetched object timing.

**Fetch mutation and independent window pixels** (`ppu_fetch_window_observation`, lines 1380-1450; `ppu_fetch_window`, lines 1542-1615):

```c
REQUIRE(gbb_test_ppu_inject_after_read(machine, GBB_TEST_PPU_FETCH_MAP_DATA,
                                        0x9C00u, 2u));
REQUIRE(copy_completed_frame(machine, actual) == 0);
...
static const uint8_t expected[16] = {
    1u, 1u, 1u, 2u, 2u, 2u, 2u, 2u,
    2u, 2u, 2u, 3u, 3u, 3u, 3u, 3u
};
```

This supplies the pattern for changing backing bytes after a named capture and proving later output uses the latched byte. Existing window observations explicitly disclaim restart/stall timing; add new source-reset, first-window-output, visible-X, and mode-boundary expectations as distinct cases.

**Boundary assertions** (`ppu_timing_modes`/`ppu_timing_fetch`, lines 1862-1915): use event timestamps relative to the guest LCD-enable write, then check last output, first mode 0, guest VRAM/OAM reads/writes, and next-line cadence. Replace assumptions about scalar object delay with independently authored object-stage/event tables. Do not treat existing timing constants as fresh hardware measurements.

### `tests/test_dma.c` (test, event-driven/request-response)

**Analog:** `load_ppu_dma_overlap_guest` and `dma_oam_entry39` (lines 656-735 and 779-828).

```c
routine[rn++] = 0x7E; /* blocked OAM read, timestamped by test observer */
...
gbb_test_ppu_observer_set(machine, events, 1200u);
REQUIRE(run_frame(machine, pixels) == 0);
REQUIRE(pixels[0] == 1u); /* entry 39 is the only visible sprite */
```

Extend only where the new shared transfer boundary changes an existing DMA/PPU access interaction. Use a real guest bus read/write and its timestamp to prove access; the private backing-memory injection helpers explicitly do not test CPU bus permission.

### `tests/test_state_codec.c` (test, request-response/transform)

**Analog:** `state_fetch_tracer` (lines 820-1006) and `state_semantic_bounds` (roughly lines 1270-1478).

The existing fetch tracer drives reachable startup, BG FIFO, and window-map cuts; saves, publicly loads into another instance, checks canonical resave equality, continues both instances, and checks pixels/final bytes. Use that pattern for each new object fetch/merge and window-history fact that cannot be reconstructed. The state-bounds cases mutate CRC-valid serialized fields and require refusal without changing the receiver; extend them with object/window scalar and relational negatives. Preserve the existing released 1/1 refusal controls.

### `tests/test_state_fork.c` (test, request-response)

**Analog:** `state_fork_case` (lines 1085-1355) and `state_slice_invariance` (line 1543 onward).

```c
const gbb_run_result prefix = gbb_run_audio(source, prefix_budget,
    prefix_audio, FORK_AUDIO_CAPACITY, &prefix_count);
...
const gbb_error loaded = gbb_load_state(target, saved, state_size);
```

Generated public cuts use the public API for save/load and compare continuation observations after restoring state into a deliberately advanced/poisoned receiver. Add public save boundaries where pending object/window facts are visible. Do not substitute direct core field assignments as the continuation proof; the existing `load_seeded_public_state` path is an explicit CRC-valid public load for otherwise unreachable stages.

### `tests/data/state-forks.json` and `tests/scripts/verify-state-forks.py` (test data/utility, batch)

**Analog:** existing `dmg_fetch_drain` generated fixture (data lines 820-882) and generated witness validation (checker lines 1090-1155).

```json
"boundary_origin": "crc-valid-public-load",
"boundary_predicate": "From the guest high-data stage, public load sets drain stage 6 and high-plane byte 0x0F before the next push opportunity",
"seeded_wire_fields": ["ppu_fetch_stage", "ppu_fetch_high_data"],
"required_fields": ["ppu_fetch_stage", "ppu_fetch_map_address", "ppu_fetch_map_row"]
```

```python
expected_values = fixture.get("required_boundary_values", {})
...
if actual_values != expected_values:
    raise ForkError("generated boundary values differ from executable predicate contract ...")
missing_fields = set(fixture.get("required_fields", [])) - witnessed_fields
if missing_fields:
    raise ForkError(...)
```

Describe each new public cut with its exact boundary predicate, model/profile, source, digest, required fields/categories, and causal omission witness. Keep generated fixture identity and observation rules explicit; never use the matrix as a replay of Mooneye expectations.

### `tests/scripts/verify-ppu-fixtures.py` (utility, transform/batch)

**Analog:** `OWNED_PIXEL_EXPECTATIONS` and `OWNED_BOUNDARY_EXPECTATIONS` (lines 4019-4035), plus `compare_owned_observations`/`assert_owned_mutants_rejected` (lines 4081-4113).

```python
OWNED_PIXEL_EXPECTATIONS = {
    "priority_transparency_x_and_oam": [[0, 0, 1], [4, 0, 3], [8, 0, 3], [12, 0, 1]],
    "priority_ten_objects_per_line": [[0, 0, 1], [79, 0, 1], [80, 0, 0]],
}
...
if found[case_id] != samples:
    raise Reject(f"owned {scope} expectation mismatch for {case_id}: {found[case_id]}")
```

The runner emits observations; the separate Python tables supply the expected values. Extend with independent project-owned samples and causal mutations. Preserve the committed Phase 25/26 evidence record, its stated 4/4 executed and 0/4 passed outcome, the five Mealybug exclusions, and the explicit software-only scope. The same file's historical boundary control admits only the exact Phase 26 core exception (lines 1736-1851); keep that check bound to its immutable revision and do not describe Phase 27 source as Phase 26 evidence. Do not recast new project-owned controls as external-ROM or hardware evidence.

### `tests/scripts/verify-state-contract.py` and `docs/state-format.md` (utility/batch)

**Analog:** `parse_census_rows`, `verify_field_census_document`, and `field_census_self_test` (checker lines 319-451), together with the field census/domain/lifecycle tables (doc lines 141-405).

```python
if len(rows) != 207:
    raise ContractError(f"{source} field census must have 207 data rows, found {len(rows)}")
...
omitted_new_field = render(rows[:198] + rows[199:])
...
raise ContractError("new fetch latch omission negative control survived")
```

Add object/window descriptors to the same ordered executable census and the matching documentation table. Update the census width/count and add causal negative controls for omission, width/offset mismatch, and invalid stage/count/address relationships. Keep accepted-domain and model applicability rules next to the census; don't hand-edit offsets independently of executable descriptors.

### `tests/baseline/state-goldens-v1.json`, `tests/data/state-compatibility.json`, and `tests/scripts/verify-state-pins.py` (test/config/utility, batch)

**Analog:** the current golden document is already `format_version: 2`, `behavior_version: 2`; the compatibility checker validates the single D-298 1/1-to-2/2 transition against its exact immutable base and evidence (checker lines 390-420).

```c
#define GBB_STATE_FORMAT_VERSION 2u
#define GBB_STATE_BEHAVIOR_VERSION 2u
```

Recompute canonical state pins after the complete set of Phase 27 fields is present. Keep the combined 2/2 token pair and the one D-298 transition. If the new final 2/2 bytes change the disposition's recorded golden digest, update that existing disposition under the locked policy; do not add a second version break or present a Phase 26-only schema as the merged state format. Preserve the released 1/1 rejection behavior.

### `tests/CMakeLists.txt` and `tests/expected-tests.txt` (config, batch)

**Analog:** PPU case loop (CMake lines 932-943), state/fork registrations (lines 5353-5395 and 5521-5535), and the matching name inventory (expected-tests lines 203-227 and 1595-1603).

```cmake
foreach(case ppu_fetch_tracer ppu_fetch_fifo ... ppu_fetch_window ...
             frame_composition_bg ... ppu_timing_modes ... ppu_timing_fetch)
  add_test(NAME ${case} COMMAND test_ppu ${case})
endforeach()
```

Register each new positive and its negative control at the owning test executable or checker, set a bounded timeout consistent with its neighbors, and add every registration to the immutable expected-test inventory. Keep the integrated cross-platform suite in Phase 28 as specified by CONTEXT.md.

## Shared Patterns

### One transfer boundary

**Source:** `src/core/gabbaboy.c` lines 1466-1498, 2060-2076, 3885-3924, and 4286-4291.  
**Apply to:** PPU progress, mode/STAT/LY observations, CPU VRAM/OAM restrictions, and DMA-adjacent checks.

The existing mode setter owns the mode edge and STAT update; the CPU lock predicates read mode; the common half-dot loop owns ordering. Extend those paths so exactly the 160th emitted pixel schedules the single transfer-to-HBlank transition. Preserve line length and allow longer work to shorten HBlank.

### State continuation and refusal

**Source:** `tests/test_state_codec.c` lines 820-1006; `tests/test_state_fork.c` lines 1085-1355; `src/core/gabbaboy.c` lines 4993-5029 and 5305-5342.  
**Apply to:** every newly serialized window/object progress fact.

Prove a reachable save cut, public load, identical continuation, and an omission or malformed-relation negative. Validate the complete state before applying any field so a refused state leaves the receiver unchanged.

### Independent expectations and evidence class

**Source:** `tests/test_ppu.c` lines 1758-1942 and `tests/scripts/verify-ppu-fixtures.py` lines 4019-4142.  
**Apply to:** original pixel tables, event boundaries, and causal controls.

Expected pixels/events must be authored independently of renderer output. Keep project-owned observations, the four pinned Mooneye suite outcomes, the five excluded Mealybug image cases, and any future hardware evidence separate. Preserve existing failures and timeouts and do not refresh the Phase 25/26 external corpus during this phase.

### State compatibility

**Source:** `tests/data/state-compatibility.json` D-298 disposition and `tests/scripts/verify-state-pins.py` lines 390-420.  
**Apply to:** descriptors, final canonical pins, and documentation.

The active state contract is unreleased 2/2. Complete it with Phase 27 fields before the first protected merge, keep the single 1/1-to-2/2 disposition, and continue rejecting 1/1 states before body application. The current pin guard hardcodes the D-298 base and Phase 26 plan/evidence references; if final 2/2 pins need a Phase 27 evidence update, extend that same disposition/guard as a continuation, preserving one row and the exact 1/1-to-2/2 token pair. Never add another version break. The native schema is explicit field-by-field; never serialize a raw C struct.

## No Analog Found

There is no exact existing object-fetch-progress implementation: current object planes are read live during composition and object timing uses a scalar stall. Use the DMG background byte-latch/FIFO stages in `src/core/gabbaboy.c` as a partial structural analog, then derive object-stage behavior only from the independent Phase 27 controls. Unsupported complex WX/toggle behavior stays unsupported.

## Metadata

**Analog search scope:** DMG PPU core, PPU/DMA/state tests, state census/pin/fork checkers, CTest registrations, and state format documentation.  
**Files scanned:** 15 candidate implementation/test/schema paths; tracked status verified for every named analog with `git ls-files`.  
**Pattern extraction date:** 2026-12-05.  
**Execution boundary:** read-only analysis only; no product tests, builds, or historical ROM runs were started.
