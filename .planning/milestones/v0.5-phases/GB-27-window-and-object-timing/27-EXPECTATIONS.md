# Phase 27 independent object expectations

These values were authored from the guest bytes below and the accepted Phase 26
startup contract before changing the object renderer. They are software-model
expectations, not a hardware trace. The PPU events use the first mode-3 callback
as their origin; the source suite supplies CPU/M-cycle observations only.

## Guest fixture

- DMG-CPU-B, LCDC `$93`, SCX/SCY/WY `0`, WX `167`; the window is disabled.
- Background map `$9800` selects tile 0, whose bytes are zero, and BGP `$E4`
  maps raw background color 0 to shade 0.
- OAM entry 0 is `{Y=$10, X=$10, tile=$01, attributes=$00}`. Thus its ordinary
  unflipped 8x8 row begins at visible X=8 on LY=0.
- Object tile 1 row 0 is low `$B2`, high `$6C`; OBP0 `$E4` is identity mapping.
- In left-to-right bit order the independently decoded raw object colors are
  `[1,2,3,1,2,2,1,0]`. Raw zero is transparent, so the expected visible shades
  at X=8..15 are `[1,2,3,1,2,2,1,0]`; every other pixel on LY=0 is shade 0.

## Pixel and event rows

The no-object Phase 26 row begins output X=0 sixteen half-dots after mode 3
starts. At output X=8 the object owns six consecutive modeled dot callbacks:

| Event | Address | Value | Half-dots from mode-3 callback |
|---|---:|---:|---:|
| object wait/selection | `$FE00` | OAM index 0 | 32 |
| low-plane address | `$8010` | row 0 | 34 |
| low-plane capture | `$8010` | `$B2` | 36 |
| high-plane address | `$8011` | row 0 | 38 |
| high-plane capture | `$8011` | `$6C` | 40 |
| merge into pending raw row | X=8 | raw color 1 | 42 |
| output X=8 | X=8 | raw color 1 | 44 |
| output X=15 | X=15 | raw color 0 | 58 |
| output X=159 | X=159 | raw background color 0 | 346 |
| mode 0 | — | mode 0 | 348 |

Each event timestamp is a declared whole-dot software step on the existing
machine timeline. This table intentionally does not claim that internal
substeps have those physical DMG dot positions.

## Latch and palette controls

The backing-memory control changes `$8010` immediately after low-plane capture
and `$8011` immediately after high-plane capture. The captured first object's
row must remain `[1,2,3,1,2,2,1,0]`. A later fetch of the same tile must read the
changed bytes. A guest OBP0 write to `$1B` between merge and emission must map
the retained nonzero raw colors to `[2,1,0,2,1,1,2]`; raw color zero remains
transparent and shows the BGP shade. These values distinguish retained raw
plane data from pre-palettized pixels.

## Evidence origin

- Startup origin and no-object cadence: Phase 26 Plan 26-03's accepted
  `mode3-entry-callback`/`8+N` whole-dot contract and D-305's derived mode-0
  boundary.
- Object rank and raw-zero transparency: Phase 27 D27-07/D27-08 and the pinned
  Pan Docs OAM guidance referenced from `27-RESEARCH.md`.
- Internal object-step spacing: an explicit supported software-model choice
  for this tracer only. The pinned Mooneye sprite test is compared only at its
  CPU/M-cycle observation windows; it is not a dot-level oracle.

## Public continuation and field evidence

The implementation source is commit
`5c488ca6696d3dffd6a33f1e2b1104da90038408`. Its appended state descriptors in
`src/core/gabbaboy.c` are IDs 207–217 in this order: fetch stage, selection slot,
row, tile, low address/data, high address/data, pending raw pixels, pending
attributes, and pending OAM-index codes. Existing format/behavior tokens remain
2/2 under D-298.

The public state witness is an explicitly seeded supported-DMG mode-3 cut at
LY=1/output X=8. It selects visible OAM slot 1 after an off-screen slot 0, uses
row 1 and OBP1 attributes `$10`, and starts immediately after low-plane capture
with stage `HIGH_ADDRESS`, tile 1, low address `$8012`, and low byte `$B2`. The
test then round-trips further cuts with high address `$8013`, high byte `$6C`,
and merged pending pixels at X=8. These seeds make each new field nonzero where
the field has a nonzero reachable value; public `gbb_save_state`/
`gbb_load_state` must produce byte-identical canonical resaves at every cut.
This is a labeled software-state witness, not a guest/hardware trace.

| Descriptor | Nonzero witness | Omission or hostile-state control |
|---|---|---|
| 207 `ppu_object_fetch_stage` | `HIGH_ADDRESS`, `HIGH_DATA`, `MERGE` | Stage 6 and an idle stage with active latches reject without receiver mutation. |
| 208 `ppu_object_fetch_slot` | Slot 1 | Slot 0 does not match the selected visible X and is rejected. |
| 209 `ppu_object_fetch_row` | Row 1 | Row 0 conflicts with LY/OAM and is rejected. |
| 210 `ppu_object_fetch_tile` | Tile 1 | Tile 0 conflicts with selected OAM and is rejected. |
| 211 `ppu_object_fetch_low_address` | `$8012` | `$7FFF` and the aligned but unrelated `$8014` are rejected. |
| 212 `ppu_object_fetch_low_data` | `$B2` | Zero is accepted as a structurally valid omission; continuation changes `[1,2,3,1,2,2,1,0]` to `[0,2,2,0,2,2,0,0]` while retaining the same HBlank edge. |
| 213 `ppu_object_fetch_high_address` | `$8013` | Removing the address at `HIGH_DATA` is rejected. |
| 214 `ppu_object_fetch_high_data` | `$6C` | Zero is accepted at `MERGE`; continuation changes the X=9 object pixel from shade 2 to background shade 0. |
| 215 `ppu_object_pending_raw` | X=8 raw color 1 | Values above 3 reject; a valid raw change to 2 changes future X=8 output from shade 1 to shade 2. |
| 216 `ppu_object_pending_attributes` | X=8 attributes `$10` | Removing the palette metadata while the raw/index entry remains is rejected. |
| 217 `ppu_object_pending_index` | X=8 OAM index code 2 | Removing the identity metadata or using index code 41 is rejected. |

The PPU guest controls inject low-byte `$8010`→`$00` and high-byte `$8011`→`$FF`
only after the original reads. The first object's row stays unchanged, while a
second object fetch of the same tile reflects the modified bytes. A guest OBP0
write of `$1B` occurs after merge and before later row output: the independent
pixels retain the old palette before the write and apply the `$1B` mapping after
it; raw color zero remains transparent. LCD-off and reset controls clear every
new latch and pending array. CGB compatibility and CGB state round-trips keep
the DMG-only fields inactive. Every CRC-valid invalid relation is refused with
the complete receiver snapshot unchanged.

Exact focused command and result:

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_object_tracer && build/tests/test_ppu ppu_object_latch_controls && build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds
```

Result: exit 0. This verifies the software model, public state continuation,
causal mutations, and local mode-0 boundary only; it is not hardware timing or
integrated Phase 28 qualification.

## Registered observation controls

The project-owned pixel comparator now includes all eight independently
decoded object shades at X=8..15. Its boundary comparator records the mode-3
origin, object wait/captures/merge, output samples and mode-0 event using the
same relative timestamps as the table above. The checker rejects a mutated
object pixel sample and a shifted source-origin timestamp. The pixel control
also runs the low/high stale-plane injections and the live `$1B` palette write;
those controls fail on altered captured-row or emitted-pixel expectations.

Replacing the former computed scalar object delay changed the existing owned
software-model timing observations: the one-object X=8 case now reaches mode 0
at enable+254 dots, X=14 remains enable+254, and two objects at X=8/12 reach
mode 0 at enable+260. These update the local regression contract only; they
are not hardware measurements.

Exact registered command and result:

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_object_tracer|ppu_object_latch_controls|state_object_tracer|state_object_bounds|ppu_owned_pixel_controls|ppu_owned_boundary_controls)$'
```

Result: all six selected tests passed, including the independent pixel and
boundary comparator mutation controls and the pre-existing owned controls.

## Independent composition expectations (Plan 27-02)

These rows are derived from the original guest bytes, OAM attributes, and
DMG palette register encoding before the Plan 27-02 renderer changes. They
remain software-model expectations, not hardware observations.

| Guest case | Independent input derivation | Expected visible samples | Causal wrong result |
|---|---|---|---|
| `objects_raw_zero_transparent` | BG tile 0 is raw 1; BGP `$F8` maps raw 1 to shade 2. Object tile 1 is all zero; OBP0 `$03` maps raw zero to shade 3. | X=8..15 remain BG shade 2. | Treating OBJ raw zero as opaque emits shade 3. |
| `objects_raw_bg_priority` | BG tile 0 is raw 1; BGP `$E0` maps raw 1 to shade 0. Object tile 1 is raw 1; OBP0 `$0C` maps raw 1 to shade 3; OAM priority bit 7 is set. | X=8..15 remain BG shade 0 because the BG raw index is nonzero. | Comparing palette shade instead of raw BG index emits OBJ shade 3. |
| `objects_rank_before_behind` | BG raw 1 maps to shade 0. OAM 0 is X=20/tile 2/raw 2/foreground; OAM 1 is X=16/tile 3/raw 3/behind. | On each covered row Y=0..7, X=8..15 shade 0; X=12..15 stay shade 0 because the smaller-X winner is hidden; X=16..19 shade 2 from OAM 0. | Choosing OAM 0 at X=12..15 by OAM order alone emits shade 2. |
| `objects_equal_x_oam_tie` | BG raw 1 maps to shade 0. OAM 0 and 1 both start at X=8; OAM 0 is tile 3/raw 3/behind and OAM 1 is tile 2/raw 2/foreground. | X=8..15 stay shade 0; the lower OAM index wins before its behind-BG flag and no runner-up leaks through. | Showing OAM 1 emits shade 2. |
| `objects_behind_transparent_bg` | BG tile 0 is raw zero and BGP `$01` maps raw zero to shade 1. Object tile 1 is raw 2; OBP0 `$20` maps raw 2 to shade 2; priority bit 7 is set. | On each covered row Y=0..7, X=8..15 are OBJ shade 2 because raw BG zero does not hide a behind object. | Applying the behind flag without checking raw BG emits shade 1. |

The rank fixture uses OAM screen-left coordinates `X-8`; its overlap is
therefore X=12..15. Its expected values follow from rank first, then the
winning object's behind bit, then the live palette. Existing hand-authored
`sprites_8x8_flip_palettes`, `sprites_8x16_even_tile`,
`sprites_8x16_flip_pair`, and `priority_ten_objects_per_line` rows remain the
8x8/8x16, odd-tile-mask, X/Y-flip, palette, and ten-selected-object controls.

The four checker mutations are deliberately distinct: raw-zero opacity changes
the first case at X=8 from 2 to 3; shade-based BG priority changes the second
case at X=8 from 0 to 3; wrong smaller-X rank changes the third case at X=12
from 0 to 2; and lower-ranked leakage changes the equal-X case at X=8 from 0
to 2. Each mutation must be rejected at its named sample.

### Task 1 public continuation and causal-state proof

The object serialization implementation remains the source introduced in
`5c488ca6696d3dffd6a33f1e2b1104da90038408` (`src/core/gabbaboy.c` Git blob
`27b5d744df4dd382f7971332252fffc13e9d1ee5`; descriptors 207–217; format and
behavior 2/2). The seeded public-load cut remains the supported-DMG mode-3
state at LY=1/output X=8 with visible OAM slot 1, row 1, OBP1 attributes
`$10`, stage `HIGH_ADDRESS`, low address `$8012`, and captured low byte `$B2`.
The descriptor table above records each nonzero witness and its omission or
hostile-state signal.

The updated `state_object_bounds` control adds a CRC-valid pending index code 1
mutation. It names selected OAM entry 0, which is off-screen and cannot own
pending X=8; load must reject it. The existing pending-attribute mutation to
`$00` disagrees with selected entry 1's `$10` attribute and is also rejected.
Both use the full receiver snapshot comparison in the state test helper, so a
refusal that partly mutates the instance fails.

Exact Task 1 command and result:

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_object_composition && build/tests/test_ppu ppu_object_composition_controls && build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds
```

Result: exit 0. The five hand-authored composition cases and four targeted
mutations passed; the public object-state continuation, omission, invalid-rank,
invalid-attribute, lifecycle, and inactive-model checks passed. Additional
existing controls `build/tests/test_ppu frame_composition_sprites` and
`build/tests/test_ppu frame_composition_priority` both exited 0, retaining the
8x8/8x16 tile, flip, palette, and ten-selected-object checks.

Two earlier attempts exposed test-expectation setup errors, not renderer
failures: `(16,1)` reported shade 2 against an expected 0, then `(8,1)` reported
shade 2 against an expected 1. The OAM fixtures cover rows 0–7, while those
initial expected buffers changed only row 0. The independent expectations now
cover the full 8-pixel object height; production code was not changed in
response to those reports.

## Object palette cutoff expectations (Plan 27-02)

These palette rows use a separate guest fixture. The background tile is solid
raw 1, object tile row 0 is `$B2/$6C` (raw indices `[1,2,3,1,2,2,1,0]`),
and the initial BGP, OBP0 and OBP1 values are all `$E4`. Object entry 0 starts
at screen X=8; the OBP1 case sets attribute `$10`.

The pre-object BGP case writes `$F8` from the guest tail immediately after the
LCDC enable instruction. Its bus timestamp precedes the first mode-3 callback,
the first object merge and output X=0. Thus background raw 1 maps to shade 2
throughout the frame, while the object row still uses the initial identity
OBP0: X=8..14 are `[1,2,3,1,2,2,1]`, and transparent object raw 0 at X=15
reveals background shade 2. The records preserve object raw indices next to
the final shades, including raw 0 at that transparent pixel.

For each object palette case, the guest tail contains 23 NOP instructions,
then `LD A,$CC` and `LDH [$48 or $49],A`. The earlier 21-NOP row was based on
the pre-arbitration +42/+44 object schedule. Under Plan 27-03's committed
schedule, 21 NOPs place the write at mode-3+48, before this object's merge;
Plan 27-04's bounded evidence-gap round moves the guest write two NOPs later.
The instruction decoder assigns
8 half-dots to each NOP and to `LD A,n`; the `LDH` store has a 24 half-dot
instruction cost and performs its bus write at offset 16. Plan 27-03's named
one-object X=8 timeline gives merge at mode-3+56 and first object output at
+58, with one output every 2 half-dots. The 23-NOP write lands at mode-3+64,
the timestamp for output X=11; output X=12 follows at +66. `bus_write` advances
devices through the store timestamp before updating the register, so X=11
uses the old `$E4` map and X=12 is the first pixel using `$CC`. These coordinates
are derived from the authored NOP/instruction sequence and the committed
software event schedule, not selected by looking for a favorable rendered
shade. No physical same-dot ordering is claimed.

`$CC` maps raw colors 0..3 to shades `[0,3,0,3]`. The first row's hand-derived
OBP0/OBP1 samples are therefore: X=8..11 old-map shades `[1,2,3,1]`; X=12..14
new-map shades `[0,0,3]`; and X=15 object raw 0 reveals background shade 1.
The output checker records both the independently decoded object raw index and
the final shade for each sample, including X=11 at the write timestamp and X=12
as the first following output.

| Observation | Guest write and expected cutoff | Sample raw indices → shades |
|---|---|---|
| `objects_palette_bg_before` | BGP `$E4→$F8` before mode 3 and all object work | X=8 raw 1→shade 1; X=14 raw 1→shade 1; X=15 raw 0→BG shade 2 |
| `objects_palette_obp0_live` | OBP0 `$E4→$CC` after merge, at output X=11's timestamp; X=11 stays old and X=12 first uses new map | X=8: 1→1; X=9: 2→2; X=10: 3→3; X=11: 1→1; X=12: 2→0; X=13: 2→0; X=14: 1→3; X=15: 0→BG shade 1 |
| `objects_palette_obp1_live` | OBP1 `$E4→$CC` after merge, at output X=11's timestamp; selected object uses attribute `$10` | Same raw-index/shade rows as OBP0 |

The four causal palette mutants are independent comparisons: snapshotting the
palette at fetch leaves X=12 at old-map shade 2; retroactively applying `$CC`
changes pre-write X=8 from shade 1 to 3; an early cutoff changes X=11 from old
shade 1 to new shade 3; and a late cutoff leaves X=14 at old-map shade 1. The
existing composition controls continue to reject raw-zero opacity, shade-based
BG priority, wrong X rank and lower-ranked leakage.

The Phase 26 evidence record keeps its original immutable pixel sample set.
The live owned-pixel comparator adds the five composition records and these
three palette records without rewriting the historical samples.

Exact Task 2 command and result:

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu && ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_object_(composition|composition_controls|palette|palette_controls)|frame_composition_sprites|frame_composition_priority|ppu_fetch_palette|ppu_owned_pixel_controls)$'
```

Result: all eight selected tests passed. This includes the raw-index/shade
expectations, live BGP/OBP0/OBP1 timestamps, composition/palette causal
mutations, the existing fetch-palette control, and the sprite/priority fixture
regressions. The supplemental `ppu_fixed_inventory` and
`ppu_fetch_evidence_controls` checks also passed, confirming all four new CTest
names are inventoried and the frozen Phase 26 evidence remains valid.

## Plan 27-03 arbitration expectations (authored before renderer changes)

The pinned sprite source is read statically at
`31510e12eea6286d36eea060a6adde755e1067aa`. It contains same-X groups,
overlapping and separated positions, reversed OAM order, and right-edge and
offscreen coordinates. Its observations are CPU instruction windows around
mode 2/0; they do not set internal dot values here. Pan Docs' FIFO guidance says
the background fetcher advances during object handoff and describes the BG FIFO
and its push boundary. For this supported software model, an object reserves
its selected OAM slot, keeps BG ownership until the fetcher reaches its PUSH
stage, then owns the five existing object address/read/merge steps. BG fetch
state is frozen during those object steps and resumes at PUSH after merge. This
choice deliberately makes wait work depend on the current BG stage; it is not
a hardware-accuracy claim.

For a single visible object, after the BG step at visible X, the authored
stage is `(SCX + X) mod 8` in the stage order below. Wait work is the number of
subsequent BG steps needed to reach PUSH. The no-object boundary is mode-3
origin +336 half-dots at SCX=0 and shifts by two half-dots per fine-scroll pixel
under the accepted `8+N` startup schedule. The object adds two half-dots for its
selection callback, each BG wait step, and each of five OBJ steps:
`336 + 2*SCX + 2*(1 + wait + 5) = 348 + 2*(SCX + wait)`.

| Stage index | BG stage | SCX=0, X=0..7 wait dots |
|---:|---|---|
| 0 | map address | 7, 6, 5, 4, 3, 2, 1, 0 |
| 1 | map data | 6, 5, 4, 3, 2, 1, 0, 7 |
| 2 | low address | 5, 4, 3, 2, 1, 0, 7, 6 |
| 3 | low data | 4, 3, 2, 1, 0, 7, 6, 5 |
| 4 | high address | 3, 2, 1, 0, 7, 6, 5, 4 |
| 5 | high data | 2, 1, 0, 7, 6, 5, 4, 3 |
| 6 | drain | 1, 0, 7, 6, 5, 4, 3, 2 |
| 7 | PUSH | 0, 7, 6, 5, 4, 3, 2, 1 |

The full test table uses the same eight rows for each SCX value 0..7, with
the row offset by SCX: the expected wait for each X is
`(7 - ((SCX + X) mod 8)) mod 8`. It records the wait event at the ordinary
output callback time, exactly `mode3 + 16 + 2*SCX + 2*X`; `n` subsequent BG stage
observations and no visible outputs occur before low-address; low-data,
high-address, high-data, and merge follow on consecutive two-half-dot callbacks
after that. No BG stage observation occurs during the five OBJ work callbacks.
After merge, BG ownership resumes at PUSH; existing FIFO backpressure can keep
the stage at PUSH until enough queued pixels drain. The matched SCX=0 pair at
X=7 and X=8 has one object each but wait 0 vs 7 and mode-0 boundaries
`mode3+348` vs `mode3+362`.

Multi-object rows extend the same rule, recalculating stage from the actual BG
stage when each selected object starts:

| Case | OAM order (stored X) | Visible starts | Wait dots | Mode 0 from mode-3 origin |
|---|---|---|---|---:|
| Same-X | 16, 16 | 8, 8 | 7, 7 | 388 half-dots |
| Overlap | 16, 20 | 8, 12 | 7, 3 | 380 half-dots |
| Adjacent tiles | 16, 24 | 8, 16 | 7, 7 | 388 half-dots |
| Reversed OAM | 24, 16 | 16, 8 | 7, 7 | 388 half-dots |
| Ten selected at same X | ten entries at 16 | ten at 8 | 7, 7, then 0 for eight objects | 484 half-dots |

The ten-object row includes the retained FIFO backpressure rule: after two
same-X objects the BG FIFO has more than eight queued pixels, so a resumed PUSH
does not advance the fetch stage. Remaining same-X objects are selected while
the stage is still PUSH and have zero BG wait; output begins after all ten are
merged. The boundary is therefore `336 + 2*(10*6 + 7 + 7) = 484`. This refines
the earlier pre-implementation draft row, which omitted PUSH backpressure; the
canonical expected row is this FIFO-derived schedule, not a measured dot claim.

Each row expects one selection/read/merge sequence per selected visible OAM
entry and one output record for every X from 0 through 159. The ten-entry row
stays within the existing fixed line cadence; it does not claim a hardware
dot-level result.

Clipping expectations use an original guest with a solid raw-color-1 object
row, BGP/OBP0 `$E4`, and zero BG. OAM selection still counts offscreen X
entries, while fetch work is done only where a pixel can reach the line:

| Stored OAM X | Visible left | Fetch at visible X | Visible raw-1 pixels |
|---:|---:|---:|---|
| 0 | -8 | no | none |
| 1 | -7 | 0 | 0 |
| 2 | -6 | 0 | 0..1 |
| 3 | -5 | 0 | 0..2 |
| 4 | -4 | 0 | 0..3 |
| 5 | -3 | 0 | 0..4 |
| 6 | -2 | 0 | 0..5 |
| 7 | -1 | 0 | 0..6 |
| 8 | 0 | 0 | 0..7 |
| 167 | 159 | 159 | 159 |
| 168 | 160 | no | none |

For the visible clipped rows the expected object fetch is still one bounded
five-stage read/merge, and only in-range columns are merged. Each focused guest
must emit exactly 160 unique output coordinates. Complex mid-fetch LCDC
changes and unsupported WX/toggle cases remain outside this table. At stored
X=167, output X=159 follows the final enqueued BG pixel; because no BG PUSH
remains after the 160-pixel fetch quota, this software model hands the dot to
the object immediately with zero wait rather than waiting for an unreachable
PUSH stage.

### Plan 27-03 public continuation and state controls

The exact implementation source blob is `src/core/gabbaboy.c`
`982d8e55568f2d5031289b1af4c74304ff63b6b8`. Its appended native-state
descriptors are 218 `ppu_dmg_fetch_owner`, 219 `ppu_dmg_object_wait`, and 220
`ppu_dmg_object_progress`; the object stage enum adds `WAIT=6` while keeping
the local format/behavior tokens at 2/2. These artifacts remain local to the
unreleased milestone and are not a published compatibility schema.

The positive BG-owned public-load witness is explicitly seeded at LY=1/output
X=8 with selected OAM slot 1, stage WAIT, BG owner 0, fetch stage LOW_DATA=3,
wait 4, and remaining progress 5. Both public loads resume through a 1000-unit
run with identical results and canonical state. The existing active
HIGH_ADDRESS cut separately witnesses object owner 1 and remaining progress 3.
CRC-valid refusal controls independently alter owner, wait, progress, or the
processed-object slot bit; every load is rejected before mutation by comparing
the target's complete pre/post state.

Exact Task 1 focused command:

```sh
cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_object_progress && build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds
```

Result: exit 0. The progress matrix covers all SCX low bits and X alignments,
same-X/overlap/adjacent/reversed/ten-object cases, disabled objects, and the
declared left/right clipping boundaries. All rows emit X=0..159 once; the
aligned one-object pair moves mode 0 by 14 half-dots according to the authored
wait table. State continuation, per-field invalid-relation refusal, lifecycle,
and inactive CGB-state controls passed. Evidence is ordinary software-model
behavior; no hardware dot-accuracy or historical ROM result is claimed.

## Plan 27-04 ordinary-window restart expectations (authored before renderer changes)

These rows define the supported ordinary DMG software schedule on the shared
fetch timeline. The fixed-size BG FIFO is emptied at the window source boundary;
the first window tile then traverses map address/data, low address/data, high
address/data, drain, and push before its first pixel can be emitted. That one
tile refill adds eight dots (16 half-dots) to the no-window transfer boundary.
The cited FIFO guidance establishes why stale queued pixels cannot become
window pixels; the values below define GabbaBoy's deterministic model only and
do not claim measured hardware timing. The starting boundary reference is the
Plan 27-03 no-object, zero-fine-scroll result of mode 0 at `mode3 + 336`
half-dots.

| WX | First visible window X | BG outputs before restart | First window output X | Window source cursor at first output | Mode 0 from mode-3 origin |
|---:|---:|---:|---:|---:|---:|
| 7 | 0 | 0 | 0 | 0 | 352 half-dots |
| 10 | 3 | 3 | 3 | 0 | 352 half-dots |
| 166 | 159 | 159 | 159 | 0 | 352 half-dots |

At each row, the restart preserves the visible `output_x`, retires only the BG
FIFO and pending BG map/plane latches, resets the window fetch cursor to map
column 0, and preserves selected-object rank and any already merged object
pixels. Exactly 160 output records must still appear in increasing screen-X
order. A row-0 BG tail uses color 1; the window's first tile uses color 3 and its
second tile uses color 1, so an old BG tail, wrong window cursor, or reset output
position changes an independently authored pixel.

The object-coincidence row uses WX=10 (window start X=3) and one object with
stored OAM X=11, so both the window and object first become visible at X=3. The
window map's first tile is raw color 3, the object tile is raw color 2, and the
next window tile is raw color 1. The object must cover only X=3..10 while the
window source continues at map column 1 for X=11; dropping object metadata or
restarting the window source cursor changes those pixels. After the first window
tile push the BG cursor is at MAP_ADDRESS; the object owns one selection
callback, waits seven BG steps to PUSH, then performs five bounded fetch steps.
Thus this model row expects mode 0 at `mode3 + 16 + 2*(1 + 7 + 5) = 378`
half-dots. The first map-address event is at `mode3 + 24` half-dots and the
first emitted window-background value at X=3 follows object selection, seven
wait steps and five fetch steps at `mode3 + 64` half-dots (40 after that map
address). These stage counts are internal software-model expectations, not
dot-level hardware evidence.

The object-order matrix uses the same WX=10 start at screen X=3. Stored OAM X
10, 11, and 12 place the object start at screen X=2 (before), X=3 (at), and
X=4 (after) window entry. The authored BG stage order gives PUSH waits of five,
seven, and six callbacks respectively. One object selection callback plus the
wait and five object steps therefore add 11, 13, and 12 dots; adding each to
the 352-half-dot ordinary-window boundary predicts mode 0 at 374, 378, and
376 half-dots from mode-3 origin. Before and after entry, the first window
background output at X=3 follows its map event by 14 half-dots; exact-at-entry
object work makes that interval 40 half-dots. The raw background event remains
3 even where the object compositor covers the visible pixel with raw color 2.

For retained history, line 0 first satisfies `LY >= WY` with WY=0 and emits a
window pixel. On the following ordinary line, the row counter is 1 and the
condition remains latched even if WY is later changed to 100. The line-1 window
fetch uses source row 1 (a distinct raw-color-3 tile row), and a public save/load
cut before the next entry must reproduce the same first output and HBlank event
after that register change. Complex mid-line WX/LCDC toggles, WX<7 behavior, and
unsettled restart ordering remain unsupported and are not inferred from these
rows.

### Plan 27-04 public continuation and state-field proof

Task 1 focused command:

```sh
cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_window_restart && build/tests/test_ppu ppu_window_object && build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds
```

Result: exit 0. The source-backed WX=7/10/166 rows each emitted 160 ordered
pixels and mode 0 at mode-3 plus 352 half-dots. The WX=10 object-order cases
retain raw object coverage before (X=2..9), at (X=3..10), and after (X=4..11)
entry; window fetch continues at map column 1. Their mode-0 boundaries are
mode-3 plus 374, 378, and 376 half-dots. This is deterministic software-model
evidence only.

The new state field is descriptor 221, `ppu_window_y_triggered`, appended to
`STATE_FIELDS` in `src/core/gabbaboy.c`. Exact tested source bytes:
`3ab3995453242818e407e1314d8055cfac20c8208b1c1e548b07998119a8083e`;
exact state-test bytes:
`356a4230ac1c017af5ea2de5a395f068e03ced4b5c77d3a20a3ce9532531091c`.
The explicitly seeded public-load cut is at LY=1, window row 1, before the
ordinary WX=7 entry. Both loaded instances retain row 1 after WY changes to
100, emit the authored window pixel, reach the same HBlank time, and serialize
to identical canonical state. The valid CRC-recomputed omission control zeroes
descriptor 221 in the receiver: the first pixel changes from raw color 3 to 0
and its HBlank time changes, demonstrating the field's causal effect. Separate
CRC-valid refusal controls reject an active window start with the trigger
omitted, a non-Boolean DMG value, and a nonzero value on CGB before apply;
receiver-state comparisons remain unchanged.

### Plan 27-04 causal restart and coexistence controls

The immutable control source is commit
`5dfbc2b2856b70b4b26ab33c1a28cbfa1ead2fde`. The new CTest entries are
`ppu_window_restart`, `ppu_window_object`, `ppu_window_restart_controls`, and
`ppu_window_object_controls`; each has a 60-second timeout and appears in
`tests/expected-tests.txt`.

The restart control compiled five isolated source copies. Each built and
launched successfully, then failed its named assertion: skipping the BG FIFO
flush changed the first WX=7 pixel (1 instead of 3); retaining BG latches
reported dirty latch state at restart; resetting output X changed WX=10 pixel
0 (3 instead of 1); retaining the BG cursor changed the first WX=7 pixel; and
recomputing WY history from the live register failed the public continuation
after WY changed. The object control compiled and launched successfully, then
dropped selected objects and already-merged pending object entries. Its
before-entry WX=10/X=3 witness changed from object color 2 to window color 3.
These are causal ordinary-DMG software-model controls.

Plan 27-04 used its one bounded gap round to reconcile the Plan 27-02 palette
fixture with Plan 27-03's committed object schedule. The 21-NOP guest wrote at
mode-3+48, before the X=8 object's +56 merge; the corrected 23-NOP guest writes
at +64, coincident with X=11 output. The test now checks merge +56, first
object output X=8 at +58, old-map output X=11 at +64, and first new-map output
X=12 at +66. It records OBP0 and OBP1 shades `[1,2,3,1,0,0,3]` at X=8..14;
the raw object colors are `[1,2,3,1,2,2,1]`.

The direct `ppu_object_palette` and `ppu_object_palette_controls` commands
passed. Their four named causal mutations were rejected at the expected
samples: fetch-time capture at X=12 (2 instead of 0), retroactive recoloring at
X=8 (3 instead of 1), early cutoff at X=11 (3 instead of 1), and late cutoff at
X=14 (1 instead of 3). The required owned-pixel and owned-boundary CTests both
passed (2/2); the full Plan 27-04 Task 2 command then passed, including
`ppu_fetch_window`, `frame_composition_window`, `state_fetch_tracer`, and all
four window positives/controls (4/4). No renderer behavior changed. The gap
round is a documented Plan 27-04 deviation; its resolved record is in
`deferred-items.md` and the phase Windows ledger.

No integrated Phase 28 suite, historical ROM corpus, gameplay/manual check, or
hardware observation was run; none of these results establish hardware timing.

## Plan 27-05 output-driven HBlank expectations

These boundary rows are independently derived from the accepted Phase 26
`8+N` startup, Plan 27-03's fetch/object work tables, and Plan 27-04's
ordinary-window refill table above. Times are half-dots relative to the first
mode-3 callback. They define the supported software model; CPU/M-cycle source
observations and these finer internal steps do not establish physical DMG dot
ordering.

The final output callback is the sole transfer-completion owner. It emits X=159
and sets completion; the following shared PPU callback changes to mode 0. X=158
is one output callback earlier, and there is no X=160 output event.

| Work | Authored inputs | X=158 | X=159 and completion | First mode-0 callback | Next mode-2 callback | HBlank |
|---|---|---:|---:|---:|---:|---:|
| None | SCX=0, window/object off | +332 | +334 | +336 | +752 | 416 half-dots |
| Object only | OAM X=8, visible X=0, wait 7 | +358 | +360 | +362 | +752 | 390 half-dots |
| Object only | OAM X=14, visible X=6, wait 1 | +346 | +348 | +350 | +752 | 402 half-dots |
| Window only | WY=0, WX=7 | +348 | +350 | +352 | +752 | 400 half-dots |
| Window + object before entry | WX=10, object starts X=2 | +370 | +372 | +374 | +752 | 378 half-dots |
| Window + object at entry | WX=10, object starts X=3 | +374 | +376 | +378 | +752 | 374 half-dots |
| Window + object after entry | WX=10, object starts X=4 | +372 | +374 | +376 | +752 | 376 half-dots |

The next mode-2 event stays 752 half-dots after mode-3 entry for every row;
only the start of HBlank moves. The no-work row is D-305/D-306's accepted
baseline. Object-only mode-0 values use the explicit `348 + 2*(SCX + wait)`
formula and the preauthored wait table. OAM's stored X is eight greater than
the visible left edge. Window rows add the single 16-half-dot
window tile refill to the no-window boundary; mixed rows then add the
preauthored selection, wait and five object-work callbacks. The existing
Plan 27-04 pixel, object, palette, and window tables remain the source for
those inputs.

## Boundary consumers and cadence

`ppu_set_mode` owns the one mode-0 transition, aggregate STAT edge and
mode-derived VRAM/OAM access predicates. The event record expects the last
output at `mode0 - 2` and one mode-0 event at `mode0`; the first output at X=160
is absent. The accepted D-305 STAT sample at the same timestamp as the baseline
mode-0 callback reads mode 0. Guest VRAM/OAM reads and writes are checked at
their actual bus phases on both sides of each shifted boundary; the phase at
the mode-0 callback observes the newly unlocked mode. Tests use guest
instructions for all VRAM/OAM accesses, not private memory injection.

With mode-0 and mode-2 STAT sources enabled together, the initial mode-2 edge
and the moved mode-0 edge request STAT once each; the immediately following
mode-2 source keeps the combined line high and does not create a duplicate
request. With only LYC=1 enabled, the line-1 coincidence remains at
`enable + 912` half-dots. A visible window stall on line 143 does not move the
line-143-to-144 VBlank edge or the line-153-to-0 LY wrap: these remain at
`enable + 144*912` and `enable + 154*912` respectively.

The OAM-DMA companion row keeps its existing deterministic coordinator order:
the DMA first byte remains one byte period after the `$FF46` start event, the
last byte remains at byte 159, and a same-half-dot CPU/PPU/DMA collision keeps
the recorded DMA-first result. DMA work may overlap the moved transfer, but it
must not extend the fixed 456-dot line.

All rows are software contract expectations. They add no hardware equivalence,
new fixture, physical observation, or historical ROM result.
