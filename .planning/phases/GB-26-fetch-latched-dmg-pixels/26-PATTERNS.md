# Phase 26: Fetch-Latched DMG Pixels - Pattern Map

**Mapped:** 2026-12-04
**Files analyzed:** 15 existing or directly implied files
**Analogs found:** 15 / 15 (all are current in-tree analogs; the new causal fetch behavior itself has no exact implementation analog)

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| src/core/gabbaboy.c | model / PPU and state codec | event-driven | src/core/gabbaboy.c | role + flow; current DMG queue stores coordinates |
| src/core/gabbaboy_test.h | test interface | request-response | src/core/gabbaboy_test.h | role-match; existing read-only private getters |
| tests/test_ppu.c | test | event-driven | tests/test_ppu.c | role + flow; pixel/timeline controls, not fetch causality |
| tests/scripts/verify-ppu-fixtures.py | test checker | batch | tests/scripts/verify-ppu-fixtures.py | exact checker pattern for independent observations and negative controls |
| tests/test_state_codec.c | test | request-response | tests/test_state_codec.c | exact save/load rejection and canonicalization patterns |
| tests/test_state_fork.c | test | event-driven | tests/test_state_fork.c | exact continuation harness; new DMG pipeline cuts are needed |
| tests/data/state-forks.json | config / test inventory | batch | tests/data/state-forks.json | exact manifest pattern |
| tests/scripts/verify-state-forks.py | test checker | batch | tests/scripts/verify-state-forks.py | exact immutable inventory and witness validation |
| tests/baseline/state-goldens-v1.json | config / state pin data | batch | tests/baseline/state-goldens-v1.json | exact pin-document pattern |
| tests/data/state-compatibility.json | config / compatibility disposition | batch | tests/data/state-compatibility.json | exact disposition schema; add one exact-base format-change row |
| tests/scripts/verify-state-pins.py | test checker | batch | tests/scripts/verify-state-pins.py | exact compatibility validation and negative-control pattern |
| tests/scripts/verify-state-contract.py | test checker | transform | tests/scripts/verify-state-contract.py | exact descriptor-to-document census pattern |
| tests/scripts/verify-state-mutants.py | test checker | batch | tests/scripts/verify-state-mutants.py | exact source-mutant compile/kill pattern; update shifted descriptor anchor |
| tests/CMakeLists.txt | config / test wiring | batch | tests/CMakeLists.txt | exact CTest target, checker, and timeout conventions |
| docs/state-format.md | documentation | transform | docs/state-format.md | exact wire contract, field census, and accepted-domain pattern |

The list combines the named Phase 26 seams in CONTEXT.md and RESEARCH.md with directly implied state-pin and fork files. D-09 makes the state golden and compatibility record necessary; D-10 makes the state-fork implementation and manifest necessary. No public API header, new dependency, or new external fixture is implied.

## Pattern Assignments

### src/core/gabbaboy.c (model, event-driven)

**Analog:** the same file. This is the sole PPU implementation and state codec. The new DMG data path has no exact analog because the current FIFO carries screen coordinates and composition reads live tile data.

**Imports** (lines 1-6):

~~~~c
#include "gabbaboy/gabbaboy.h"
#include "gabbaboy_test.h"
#include "gbb_accept_input.h"

#include <stdlib.h>
#include <string.h>
~~~~

**Per-instance ownership and bounded queue** (lines 486-545):

~~~~c
uint8_t ppu_fifo[GBB_PPU_FIFO_CAPACITY];
uint8_t ppu_fifo_head, ppu_fifo_count;
uint8_t ppu_fetch_stage, ppu_fetch_phase;
uint16_t ppu_fetch_enqueued;
uint8_t ppu_transfer_age, ppu_output_x, ppu_scroll_discard, ppu_fine_scroll;
~~~~

Use the instance structure and existing fixed-capacity FIFO as the ownership and memory-bound pattern. Reset and transfer initialization are separate sites (lines 2168-2173 and 3518-3524); every introduced latch/cursor must be initialized consistently there and on LCD/line transitions.

**Fetcher/backpressure pattern** (lines 3536-3561):

~~~~c
if (m->ppu_fetch_stage == 3u && m->ppu_fetch_phase == 1u) {
    if (m->ppu_fifo_count > 8u) return;
    uint16_t remaining = (uint16_t)(needed - m->ppu_fetch_enqueued);
    uint8_t push_count = (uint8_t)(remaining < 8u ? remaining : 8u);
    for (uint8_t i = 0; i < push_count; ++i) {
        uint8_t tail = (uint8_t)((m->ppu_fifo_head + m->ppu_fifo_count) %
                                 GBB_PPU_FIFO_CAPACITY);
        m->ppu_fifo[tail] = m->ppu_fetch_enqueued < m->ppu_fine_scroll
            ? UINT8_MAX
            : (uint8_t)(m->ppu_fetch_enqueued - m->ppu_fine_scroll);
        ++m->ppu_fifo_count;
        ++m->ppu_fetch_enqueued;
    }
    m->ppu_fetch_phase = 0;
    m->ppu_fetch_stage = 0;
    return;
}
~~~~

This is the current bounded-push and blocked-push pattern, but its payload is a coordinate token. Keep its capacity checks and progress rules; replace the DMG payload and sampling path with the locked raw-color data ownership. Do not carry screen coordinates or final shades in the new DMG FIFO.

**Model split and output seam** (lines 3628-3678): one existing dot callback advances the fetcher, handles startup/discard, and consumes one FIFO item. DMG output currently calls the live compositor, while the CGB-native and CGB-compatibility branches are explicitly separate. Keep the exact supported-profile gate and preserve both CGB branches.

**State descriptors and validation** (lines 757-758, 804-862, 4337-4351, 4557-4610):

~~~~c
#define GBB_STATE_FORMAT_VERSION 1u
#define GBB_STATE_BEHAVIOR_VERSION 1u

{ 49u, "ppu_fifo", 1u, GBB_PPU_FIFO_CAPACITY, offsetof(gbb_instance, ppu_fifo),
  sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
{ 50u, "ppu_fifo_head", 1u, 1u, offsetof(gbb_instance, ppu_fifo_head),
  sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
{ 51u, "ppu_fifo_count", 1u, 1u, offsetof(gbb_instance, ppu_fifo_count),
  sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
{ 52u, "ppu_fetch_stage", 1u, 1u, offsetof(gbb_instance, ppu_fetch_stage),
  sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
~~~~

Every new serialized field must be in the descriptor ledger, have a scalar accepted domain and any cross-field relation, and be included in the per-instance load/apply path. Existing loading validates the body before mutation (lines 4934-4944); retain that ordering. D-09 requires format and behavior tokens to move together to 2/2 and the old 1/1 state to return unsupported-version before body application. The fixed state field order is wire order, so update the documentation and pins with the descriptor change.

**Error handling:** state parsing reports the existing typed GBB state errors. Add rejection cases through those helpers; do not silently normalize a new latch or accept a malformed stage/FIFO relation.

### src/core/gabbaboy_test.h (test interface, request-response)

**Analog:** the same private test header (lines 1-34).

~~~~c
/* Private test seams of the core. Not public ABI and not installed: the in-tree runner and tests
 * include this header so a signature change fails to compile instead of mis-linking. */
uint16_t gbb_test_last_unsupported_address(const gbb_instance *m);
uint64_t gbb_test_master_time_half_dots(const gbb_instance *m);
~~~~

Keep any fetch/read/output observation or deterministic backing-memory injection here as a private test seam, with a narrow signature and no installed/public ABI change. The existing header has no PPU fetch-stage or VRAM-injection function, so there is no exact behavior to copy; the getter-only shape and visibility contract are the pattern.

### tests/test_ppu.c (test, event-driven)

**Analog:** the same file (imports at lines 1-32, guest builder at lines 35-107).

**Independent pixel expectations** (lines 316-378): the tests create original guest writes and hand-derived expected pixels. For the asymmetric bitplane example, low/high bits are decoded directly from the authored tile bytes:

~~~~c
const unsigned bit = 7u - tile_x;
const unsigned color =
    ((tile_data[plane_offset] >> bit) & 1u) |
    (((tile_data[plane_offset + 1u] >> bit) & 1u) << 1u);
expected[(size_t)y * WIDTH + x] = (uint8_t)((0xE4u >> (color * 2u)) & 3u);
~~~~

Extend this style with expectations authored independently of the production fetch logic. Pair the observation/read trace with causal before/after backing-byte changes and output pixels, so a trace alone cannot prove its own correctness. Keep guest bus blocking checks separate from any private test-only memory injection.

**Timeline pattern** (lines 516-529): ppu_timing_fetch asserts named scenarios against fixed dots (e.g. stat sample and fine-scroll fetch completion); ppu_timing_modes locates PPU events relative to the guest LCD-enable event (lines 531-566). Use exact independent startup/fine-scroll pixels and timestamps, and leave ambiguous same-time bus ordering outside the stated contract.

**Error handling:** local REQUIRE/REQUIRE_CASE assertions report the failing expression and source line. Existing frame-copy tests also check error results and unchanged destination bytes (lines 791-846); follow them for bounded test setup and cleanup.

### tests/scripts/verify-ppu-fixtures.py (test checker, batch)

**Analog:** the same checker; its owned-control contract is independent of the runner implementation.

**Fixed expected pixel/timeline values** (lines 3400-3423):

~~~~python
OWNED_PIXEL_EXPECTATIONS = {
    "bg_scx_fine_wrap_tile_planes": [[0, 0, 3], [1, 0, 1], [2, 0, 2],
                                      [8, 0, 0], [9, 0, 1], [10, 0, 2]],
}
OWNED_BOUNDARY_EXPECTATIONS = {
    "mode-transitions": [["mode3", 160, 4, 3], ["mode0", 496, 4, 0],
                         ["next-mode2", 912, 4, 2]],
    "stat-mode-interrupts": [["mode2-enable", 0, 5, 0xE2], ["mode0", 496, 5, 0xE2],
                              ["next-mode0", 1408, 5, 0xE2]],
}
~~~~

The checker parses bounded runner observations, compares exact IDs and samples to fixed expectations (lines 3424-3475), then mutates observations and requires rejection (lines 3477-3493). Add new expectations and negative controls through this split instead of letting the runner define expected values. Keep the checker’s current no-new-fixture/rights boundary intact.

The existing `ppu_timing_fetch` owned cases also check these individual synthetic mode-0 software offsets: SCX=0/WX=7 window 256 dots, SCX=3/WX=0 clipped window 266 dots, one object at X=8 259 dots, one object at X=14 254 dots, and the same-tile object pair 265 dots. These expectations follow the current startup8 plus retained fetch/stall state for each fixed fixture; they do not establish hardware timing or general window/object penalties. The full-frame `ppu_timing_partition` observer uses bounded 2048-entry PPU event arrays and checks both streams remained unsaturated before comparing captured events.

### tests/test_state_codec.c (test, request-response)

**Imports and harness:** this translation unit deliberately includes the core (lines 1-15) so tests can create checksum-correct hostile bodies and inspect descriptor offsets. This is test-only; production consumers do not link through this arrangement.

**Checksum-correct refusal and unchanged destination** (lines 171-290):

~~~~c
const gbb_error got = wrote ? loader(target, mutant, size) : GBB_INVALID_ARGUMENT;
const int unchanged = test_snapshot_unchanged(target, &backup);
return wrote && got == GBB_STATE_INVALID_CONTENT && unchanged;
~~~~

test_snapshot_unchanged includes the instance object and separately owned ROM/RAM bytes. Add invalid latch bounds and cross-field combinations to the existing state_semantic_bounds family (starting at line 714), with positive controls for reachable partial stages where needed.

**Header version refusal** (lines 901-971): state_identity already mutates format and behavior header offsets through test_header_rejection and expects GBB_STATE_UNSUPPORTED_VERSION. After moving to 2/2, add explicit version-1 format and behavior cases, and extend the check to prove rejection leaves the target untouched before any body apply.

**Census:** test_state_field_census and the state_field_census command (lines 152-169, 1315-1335, 1601-1610) are the executable source for the public descriptor ledger. Every new field must appear in the census.

### tests/test_state_fork.c (test, event-driven)

**Analog:** same public save/load continuation harness. The generated DMG scene and ROM registration are at lines 266-339; the scenario exercises SCX discard, window and object state.

The fork case saves a source instance, loads a separately advanced/poisoned receiver, then compares future run results, audio/frame output and final canonical bytes. The continuation comparison is at lines 1150-1272. Add focused reachable cuts for each new fetch substage, pending push, FIFO wrap/backpressure and partial fine-scroll discard. Preserve exact predicates; do not weaken them to a generic mode-3 check.

### tests/data/state-forks.json (config, batch)

**Analog:** the same tracked manifest. Its existing dmg_ppu_pipeline entry starts at line 524 and records the generated source, exact prefix budget, boundary predicate, required fields and category. Extend or add rows using that schema and bind every new serialized latch/cursor needed at the saved cut.

### tests/scripts/verify-state-forks.py (test checker, batch)

**Analog:** the same checker. load_spec validates the immutable manifest schema (lines 135-145); matrix validation checks expected count, per-fixture boundary predicates, required field witnesses and category witnesses (lines 693-755). Add new cuts to the inventory and checker expectations together. Keep all source/boundary facts tied to the immutable revision.

### tests/baseline/state-goldens-v1.json (config, batch)

**Analog:** the current compiled state pin document (lines 1-40). It stores the release, format/behavior tokens, fixture identity, serialized size and digest. Refresh its emitted values after the state contract changes. Do not infer a versioned filename/schema rename from the format token change.

### tests/data/state-compatibility.json (config, batch)

**Analog:** existing compatibility dispositions, especially the prior release-change rows (lines 88-184). Add exactly one accepted format-change row for the exact immutable base and before/after pin digests/tokens, with evidence and decision references required by the current schema. Record the 1/1 to 2/2 semantics together; do not create broad compatibility for old state bodies.

### tests/scripts/verify-state-pins.py (test checker, batch)

**Imports and source binding** (lines 1-30): standard-library argparse/JSON/hash/process modules; source inputs are read from immutable Git revisions.

**Exact compatibility validation** (lines 250-310):

~~~~python
matches = [row for row in compatibility["dispositions"]
           if isinstance(row, dict) and row.get("base_revision") == base_revision and
           row.get("old_golden_sha256") == old_sha and row.get("new_golden_sha256") == new_sha and
           row.get("tokens_before") == base_tokens and row.get("tokens_after") == current_tokens]
if len(matches) != 1:
    reject("compatibility-missing", "changed pins or tokens need one exact immutable-base disposition")
~~~~

The existing format-change path requires the format token to change (lines 302-310); self-tests reject a format disposition without that token change (lines 738-756). Extend it with a passing exact-base 1/1→2/2 case and negative controls for wrong base, wrong token pair, missing/duplicate disposition, and unsupported prior-version acceptance as required by the locked contract.

### tests/scripts/verify-state-contract.py (test checker, transform)

**Descriptor census contract** (lines 301-317, 346-366): the checker parses ordered STATE_FIELDS rows and requires the docs field census to match the executable census exactly. run_field_census binds core, codec test, CMake, docs and executable to one immutable revision (lines 397-416).

~~~~python
if documented != emitted:
    mismatch = next((index for index, pair in enumerate(zip(documented, emitted))
                     if pair[0] != pair[1]), None)
    raise ContractError(f"documented field census differs at row {mismatch}: "
                        f"document={expected}, executable={actual}")
~~~~

Update its fixed census expectations and any textual state-version contract checks alongside the descriptor count. Add a negative control that removes or misdomains one new field so docs, descriptors and executable cannot drift independently.

### tests/scripts/verify-state-mutants.py (test checker, batch)

**Analog:** same file (lines 1-163). It reads immutable core/test source, changes one uniquely anchored implementation statement, builds a disposable codec harness, proves the baseline controls pass, then requires each mutant to fail at its intended assertion. Its hard-coded final-descriptor anchor (lines 135-141) currently names descriptor 197; inserting serialized PPU fields shifts that order, so update the exact anchor and retain the test-override leakage control.

Use this compile-and-kill pattern for state validation/latching mutations. If the phase adds PPU fetch mutants, keep them in a focused PPU checker/control rather than weakening the state-codec mutant suite.

### tests/CMakeLists.txt (config, batch)

**Analog:** the current PPU and state registrations (lines 928-1000, 5318-5378, 5454-5477). Targets are C17 with extensions disabled; focused CTest names select test cases. Python checker controls are separately registered with explicit timeouts/labels. Keep pixel, boundary, codec, pin, contract, and fork checks separately selectable.

~~~~cmake
add_executable(test_state_codec test_state_codec.c)
target_compile_features(test_state_codec PRIVATE c_std_17)
add_test(NAME state_identity COMMAND test_state_codec state_identity)
add_test(NAME state_semantic_bounds COMMAND test_state_codec state_semantic_bounds)
~~~~

Register every new focused executable/checker control. Follow existing bounded timeouts and do not register external corpus execution as an ordinary test.

### docs/state-format.md (documentation, transform)

**Analog:** the current wire contract at lines 15-44 and body/field rules at lines 47-83, 136 onward. The header states the compatibility tokens and refusal contract; the body census documents descriptor order, offset, width, count and treatment. The existing PPU FIFO rows are at lines 191-200.

~~~~markdown
| 49 | ppu_fifo | 318972 | 16 | 1 | serialize |
| 50 | ppu_fifo_head | 318988 | 1 | 1 | serialize |
| 51 | ppu_fifo_count | 318989 | 1 | 1 | serialize |
| 52 | ppu_fetch_stage | 318990 | 1 | 1 | serialize |
~~~~

Document 2/2, explicit version-1 rejection, all new serializable fields and accepted domains, and any field relationships. Let the contract checker verify the table from executable descriptor output.

## Shared Patterns

### DMG-only behavior and coordinator ordering

**Source:** src/core/gabbaboy.c, lines 3628-3678.
**Apply to:** fetch progression and pixel output.

Keep the existing dot coordinator and isolate the new path behind the supported DMG model/profile gate. Preserve native CGB and DMG-on-CGB compatibility branches. The PPU behavior contract is the emulator’s declared software ordering; the sources do not establish physical same-timestamp DMG bus-collision ordering.

### Instance ownership, bounds and state validation

**Source:** src/core/gabbaboy.c, lines 486-545, 804-862, 4337-4351, 4557-4610, 4934-4944.
**Apply to:** every new latch, FIFO cursor and per-stage progress field.

All storage stays fixed and per instance. Validate scalar domains and relational invariants before state application. Serialize bytes explicitly through descriptors; never dump C structures. Keep battery persistence unchanged.

### Independent expectations and negative controls

**Source:** tests/test_ppu.c, lines 316-414 and 516-568; tests/scripts/verify-ppu-fixtures.py, lines 3400-3493.
**Apply to:** map/plane sampling boundaries, register sampling, raw-color output, startup/fine-scroll timing and window data.

Expected values must be authored outside the renderer path. Combine stage/read observations with modified backing bytes and visible consequences. Mutate a reported sample and require the comparator to reject it.

### Native-state evolution and pins

**Source:** tests/test_state_codec.c, tests/scripts/verify-state-pins.py, tests/scripts/verify-state-contract.py, tests/scripts/verify-state-mutants.py.
**Apply to:** version changes, new serialized fields, format docs and compatibility evidence.

Version 1 states are rejected before body application. The exact-base disposition, emitted golden bytes, descriptor census, scalar/relational negatives and field-omission mutants move together in this phase.

### Partial-pipeline continuation

**Source:** tests/test_state_fork.c, tests/data/state-forks.json, tests/scripts/verify-state-forks.py.
**Apply to:** all reachable in-flight fetch cuts.

Save at a verified cut, restore into the separately advanced receiver, compare future timestamps/pixels and canonical bytes, and require each new state field to have a witnessed value. The result establishes continuation of this software model, not hardware equivalence.

## No Analog Found

| Behavior or potential file | Role | Data Flow | Reason |
|----------------------------|------|-----------|--------|
| DMG map/plane byte latching that causally changes later output | model behavior | event-driven | Current production DMG rendering queues coordinates and rereads live tile bytes at output. No implementation proves immutable sampled bytes yet. |
| New stage/read/output test seam or direct causal VRAM injection API | test interface | request-response | src/core/gabbaboy_test.h has read-only getters but no PPU stage observer or memory-injection control. Add only a private seam if the independent controls require it. |
| A separate fetch-contract checker, if one is chosen | test checker | batch | No dedicated checker exists. Prefer extending the owned PPU expectation/control path unless that makes the scope harder to audit. No new file is mandated by the phase context. |

## Metadata

**Analog search scope:** src/core, tests, tests/data, tests/baseline, tests/scripts and docs.
**Files scanned:** 15 focused, git-tracked analog files plus targeted pattern searches.
**Tracked-source gate:** every analog path above was verified with git ls-files; no ignored install/runtime mirror paths are used.
**Pattern extraction date:** 2026-12-04
