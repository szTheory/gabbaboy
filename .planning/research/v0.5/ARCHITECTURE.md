# Architecture Patterns

**Project:** GabbaBoy v0.5 DMG PPU Timing  
**Domain:** Pixel fetch timing in a deterministic Game Boy emulator core  
**Researched:** 2026-12-02  
**Code inspected:** working tree HEAD `20160bfb18e730e00185ad2e3caa5bfe60f3e5f7`  
**Confidence:** MEDIUM

This is milestone-scoped integration guidance, not implementation or qualification evidence. The approved v0.5 target is a software-qualified DMG-CPU-B path; it does not authorize CGB timing changes or a hardware claim. ([PROJECT.md](../../PROJECT.md))

## Recommended Architecture

Keep the current instance-owned, half-dot coordinator and implement the DMG FIFO/fetcher inside the existing private PPU path in `src/core/gabbaboy.c`. Replace the coordinate-slot simulation with fetched pixel data and explicit BG/OBJ FIFO state. Do not add a general event scheduler, another runtime dependency, a public PPU API, or a second machine-wide timing mode.

The existing pipeline already runs once per PPU dot, starts transfer at dot 80, produces pixels over a variable mode 3, and enters HBlank when 160 visible pixels are done. The key gap is what the queue contains: `ppu_fetcher_step` advances synthetic two-dot phases and enqueues X coordinates; `ppu_pixel_shade` and `ppu_object_color` still calculate pixel data from the current VRAM/register values at output time. The current FIFO is therefore a timing skeleton rather than a tile-data FIFO. ([core timing constants](../../../src/core/gabbaboy.c#L144), [BG lookup](../../../src/core/gabbaboy.c#L3233), [OBJ lookup](../../../src/core/gabbaboy.c#L3297), [fetch queue](../../../src/core/gabbaboy.c#L3518), [dot state machine](../../../src/core/gabbaboy.c#L3682))

Promote this state machine in place:

1. Keep mode 2's bounded line object selection. At the fixed mode-3 entry, clear the BG and OBJ FIFOs, initialize the fetcher, and retain the line's fine-scroll/window bookkeeping.
2. On each DMG PPU dot, run named fetch steps that latch the selected map byte and the two tile-data bytes, then decode/push the eight corresponding color indices when FIFO space permits. Pan Docs describes five fetch steps—tile, low byte, high byte, sleep, push—with retrying push behavior; this gives the current four-state scheduler a direct implementation reference. ([Pan Docs: pixel FIFO](https://github.com/gbdev/pandocs/blob/master/src/pixel_fifo.md#fifo-pixel-fetcher))
3. Discard the SCX low-bit pixels from the fetched BG row. When the window begins, reset the BG fetch path and model its fetch delay at that boundary. Fetch each selected object at its screen-X boundary into an OBJ FIFO and pause output for the supported fetch stalls.
4. Emit a pixel by consuming FIFO entries, applying the DMG priority and palette rules at the stage supported by the evidence, and writing the existing `frame_working` buffer. End mode 3 after 160 visible outputs plus the pipeline's actual startup, discard, window and object stalls. Do not derive a single fixed mode-3 duration from a sum of independent worst-case penalties.

The coordinator remains a fixed per-half-dot loop: `advance_devices_to` advances other devices, advances OAM DMA on a CPU tick, then toggles `ppu_half_phase` and calls `ppu_advance_dot` on every second half-dot. CPU bus operations first advance to their timestamp, then consult the mode-based VRAM/OAM access predicates. The PPU can therefore expose the longer VRAM/OAM lock interval through its existing mode transition; there is no need for a second lock timer or another schedule. ([device loop](../../../src/core/gabbaboy.c#L3868), [CPU VRAM/OAM rules](../../../src/core/gabbaboy.c#L1979), [timed bus read](../../../src/core/gabbaboy.c#L2632), [timed bus write](../../../src/core/gabbaboy.c#L3062))

```text
CPU memory operation at half-dot T
  -> advance_devices_to(T)
       -> timers / serial / audio
       -> OAM DMA on CPU ticks, then CGB HDMA in its existing slot
       -> PPU dot on every second half-dot
            -> mode 2 object selection
            -> DMG mode 3 BG fetch + BG/OBJ FIFOs + visible pixel output
            -> mode 0 after the 160th output; line still ends at dot 456
  -> bus applies current mode's access restriction
```

Pan Docs describes mode 2 as 80 dots, mode 3 as 172–289 dots, and mode 0 as the remainder of a fixed 456-dot line. Its rendering page attributes added mode-3 time to fine SCX discard, window setup, and object fetches; the pixel-FIFO page gives further edge behavior. Those sources are community technical synthesis, not a complete circuit specification, and the opened Pan Docs issue reports that some described penalty totals are ambiguous. Treat the FIFO sequence as an implementation model and pin the exact subset with fixtures; do not claim every DMG revision or every undocumented collision. ([Pan Docs: rendering modes and penalties](https://github.com/gbdev/pandocs/blob/master/src/Rendering.md#ppu-modes), [Pan Docs: FIFO operation](https://github.com/gbdev/pandocs/blob/master/src/pixel_fifo.md#mode-3-operation), [mode-3 penalty ambiguity](https://github.com/gbdev/pandocs/issues/578))

### Component Boundaries

| Component | Responsibility | Integration boundary |
|---|---|---|
| Machine timeline | Owns `time_half_dots`, device ordering, CPU speed projection and bounded execution | CPU bus helpers advance devices to the bus operation timestamp; the PPU does not create independent time |
| DMG PPU | Owns dot/mode/line, object selection, BG and OBJ FIFOs, fetch latches, window line state and frame pixels | Private state and helpers in `gabbaboy.c`; fixed-size arrays, no allocation and no host callbacks |
| Bus ownership | Enforces CPU access to VRAM/OAM from current LCD mode and OAM DMA state | Keep existing address read/write checks; changed mode-3 exit determines when access returns |
| CGB PPU paths | Preserve current CGB-E native and compatibility behavior | Guard new timing/data-fetch semantics with the exact DMG profile predicate; v0.5 is not CGB PPU qualification |
| State codec | Serializes the full in-flight pipeline for exact continuation | Update the treatment inventory, ordered field descriptors, bounds/relations and fork cases when FIFO/fetcher state changes |
| Acceptance/performance harness | Runs source-pinned fixtures under a named profile and fixed emulated budgets | Reuse the existing runner/manifest and CTest machinery; keep fixture evidence distinct from core regression tests and performance receipts |

### Data Flow

Mode-2 OAM samples produce at most the existing bounded set of line objects. In mode 3, the BG fetcher latches tile inputs and supplies a BG pixel FIFO; object fetches overlay a separate, priority-aware OBJ FIFO. SCX discard, window restart, FIFO underflow, and object fetch stalls affect when output can proceed. Once a pixel is emitted, the existing DMG compositor/palette logic stores the shade in `frame_working`. When transfer ends, `ppu_set_mode` updates STAT and mode 0; the remaining dots in the scanline stay in HBlank. The per-half-dot coordinator continues to own OAM DMA ordering and all CPU-visible deadlines. ([line scan and transfer](../../../src/core/gabbaboy.c#L3262), [mode transitions](../../../src/core/gabbaboy.c#L3682), [STAT/HBlank boundary](../../../src/core/gabbaboy.c#L1385))

## Patterns to Follow

### Pattern 1: Preserve the half-dot clock contract

**What:** One unsigned master half-dot clock represents normal and CGB double-speed CPU timing; the PPU advances once per two half-dots. All bus-visible timing stays in the existing device loop.  
**When:** Always for this PPU work.  
**Why:** CPU register writes, DMA progress, STAT edges, frame timing and output partitioning already share this coordinator. A per-dot FIFO is a local device transition, not a reason to replace the clock model. ([timeline contract](../../../src/core/gabbaboy.c#L144), [per-dot dispatch](../../../src/core/gabbaboy.c#L3868))

### Pattern 2: Store fetched values, not future coordinates

**What:** A FIFO entry must represent pixel information produced by a fetch that occurred at an earlier PPU step. Keep the fetch stage, phase, tile/plane latches, queue indices, window state and object fetch state explicit and instance-owned. Keep queue size statically bounded.  
**When:** BG/window fetch, object fetch, and resumable states inside mode 3.  
**Why:** The current queue contains X positions and sentinel slots, while color is sampled when output occurs. Mealybug's mode-3 register writes are specifically intended to expose when BG/object data is fetched; screen-coordinate lookup at output cannot represent all those observations. ([local FIFO representation](../../../src/core/gabbaboy.c#L529), [current fetcher](../../../src/core/gabbaboy.c#L3536), [Mealybug scope](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/master/README.md#about))

### Pattern 3: Let PPU mode remain the bus lock source

**What:** Mode 3 stays active until the FIFO has emitted all 160 visible pixels; its exit drives the existing mode/STAT/HBlank path. Keep CPU access restrictions in the bus helpers rather than copying lock state into DMA or CPU code.  
**When:** Fine scroll, window, or OBJ fetches extend mode 3.  
**Why:** Pan Docs identifies mode 3 as the period with no video-memory access and mode 0 as the return of VRAM/OAM access. The existing core already checks current mode at the CPU memory access. ([Pan Docs mode table](https://github.com/gbdev/pandocs/blob/master/src/Rendering.md#ppu-modes), [core predicates](../../../src/core/gabbaboy.c#L1979))

### Pattern 4: Carry complete in-flight PPU state through snapshots

**What:** Include newly introduced FIFO entries, fetch latches and object/window phase in the native state descriptor and semantic validation. Save/restore tests should fork at partial BG fetch, pending FIFO push, active object fetch, window restart and near mode-3 exit; continuation must match output and timing.  
**When:** Any representation change to the PPU pipeline.  
**Why:** The current codec explicitly inventories every PPU field and its validator bounds FIFO/fetch progress. The current format and behavior versions are both 1, so decide the wire/behavior compatibility version before changing serialized layout or field meaning. ([state versions](../../../src/core/gabbaboy.c#L757), [PPU descriptors](../../../src/core/gabbaboy.c#L849), [state invariants](../../../src/core/gabbaboy.c#L4611), [state-fork coverage](../../../tests/test_state_fork.c#L822))

### Pattern 5: Make model applicability explicit at the fixture boundary

**What:** Each upstream PPU fixture has a source revision, build recipe/tool version, exact ROM and expected-output hashes, license/notice, boot path, DMG model applicability and finite budget. Results retain the eligible denominator and the declared test protocol.  
**When:** Admitting Mooneye or Mealybug artifacts and generating receipts.  
**Why:** Mooneye test names distinguish console models and SoC revisions. Mealybug documents different expected output for DMG and CGB-C/D, and asks for the screenshot at the LD B,B software breakpoint. Its expected images were produced by the author’s emulator; they are useful software-oracle evidence, not a hardware capture. ([Mooneye model/test policy](https://github.com/Gekkio/mooneye-test-suite#test-naming), [Mooneye PPU cases](https://github.com/Gekkio/mooneye-test-suite/tree/main/acceptance/ppu), [Mealybug expected images and capture protocol](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/master/README.md#usage))

## Acceptance and Performance Integration

The existing project test structure is sufficient, with narrow extensions. `tests/test_ppu.c` already has independent project-owned scenes, exact mode-0 timestamps for SCX/window/object cases, frame composition, and whole-run versus partitioned-run equivalence. Extend those tests around fetch-latched bytes and register-write boundaries, keep a negative control for each new timing/output contract, and add source-qualified fixture cases for external oracles. ([PPU timing tests](../../../tests/test_ppu.c#L164), [fetch timing cases](../../../tests/test_ppu.c#L402), [partition equivalence](../../../tests/test_ppu.c#L558))

Use the existing model-aware runner rather than a new executable framework: `acceptance.c` resolves the model/profile and maintains eligible/executed/excluded counts; the Mooneye runner already reads digest-bound fixture manifests; the generic acceptance case parser supports `frame-digest@ldbb` and reference digests. For Mealybug, compare canonical DMG pixels from the pinned expected screenshot against the frame captured at the breakpoint and retain a failure image/diff. The current generic frame-digest verdict is explicitly classified as regression-only; add a small oracle classification or companion image comparator before describing a Mealybug match as independent source-image acceptance. Keep the Mooneye register protocol, image comparison and local unit tests as separate evidence classes. ([profile mapping](../../../src/runner/acceptance.c#L38), [model/digest case parser](../../../src/runner/cases.c#L164), [frame digest evidence class](../../../src/runner/acceptance.c#L1042), [Mooneye manifest entries](../../../src/runner/main.c#L63))

Preserve the current deterministic performance gate and make it sensitive to the changed work. The current gate compares cachegrind Ir against a v0.2.0 build for three DMG ROMs at 1,000,000 half-dots, retains output-digest and consumed-time pins, and caps the Ir ratio at 110/100. Its own limit note says PPU, sprite and DMA paths are barely exercised. Add one deterministic PPU-heavy workload with exact output/consumption pins to the performance evidence or gate; keep the existing base, floor and regression limit unchanged. If the intended DMG renderer changes an old digest, record that as an expected correctness change with the PPU oracle evidence, not as a performance exception. ([perf gate contract](../../../tests/baseline/perf-gate-v1.txt#L1), [Ir and workload limits](../../../tests/baseline/perf-gate-v1.txt#L41), [gate driver](../../../tests/scripts/run-perf-gate.sh#L89), [digest policy](../../../tests/scripts/verify-perf-gate.py#L228))

## Anti-Patterns to Avoid

### Recomputing tile data when a pixel is emitted

**What:** Keep queuing X positions, then read current SCX/LCDC/VRAM/OAM and calculate the pixel at output time.  
**Why bad:** It makes a register or VRAM write affect data that the fetcher should already have latched, and it does not model FIFO underflow/retry or object FIFO overlay.  
**Instead:** Fetch and retain the values in the PPU phase when they are sampled; resolve output from FIFO state.

### Hard-coding one mode-3 duration formula

**What:** Set mode 0 after a fixed dot count or add independent maximum penalties without following fetch/output state.  
**Why bad:** Mode 3 depends on pixel fetch progress, fine scroll, window restart and object fetch interaction. Pan Docs itself documents open ambiguity in penalty wording and totals.  
**Instead:** Let the in-flight state determine when the 160th visible pixel is emitted; pin each admitted edge with a source-qualified test.

### Broadening CGB PPU behavior in a DMG milestone

**What:** Change the shared transfer helper unconditionally or treat CGB compatibility mode as the DMG-CPU-B profile.  
**Why bad:** The core supports separate DMG CPU-B, CGB CPU-E native and CGB compatibility execution paths, while v0.5 acceptance is DMG-only. CGB mode-3 timing is explicitly deferred.  
**Instead:** Use the exact DMG profile predicate for new timing semantics and preserve the existing CGB branches and their claims. ([model predicates](../../../src/core/gabbaboy.c#L1439), [profile selection](../../../src/runner/acceptance.c#L38))

### Reordering DMA or adding a generic scheduler

**What:** Move OAM DMA/HDMA relative to the PPU, add a heap/event framework, or add a second lock clock for the longer transfer.  
**Why bad:** The current half-dot loop owns deterministic ordering and the bus checks consume current PPU mode. Reordering risks unrelated CGB DMA effects; a generic queue adds no evidence-backed capability for this fixed device set.  
**Instead:** Keep the existing order. Add a narrowly scoped DMG regression only where a selected fixture makes an OAM-DMA/PPU tie observable. ([half-dot device ordering](../../../src/core/gabbaboy.c#L3868), [Pan Docs DMA timing and bus behavior](https://github.com/gbdev/pandocs/blob/master/src/OAM_DMA_Transfer.md#ff46--dma-oam-dma-source-address--start))

### Treating screenshots or the current perf gate as broader proof

**What:** Turn an Acid2/Mealybug image pass into general PPU or hardware qualification, or use the existing three-ROM performance gate as evidence of new sprite/window throughput.  
**Why bad:** The test authors scope these images to exact modes, and the project gate states that its current PPU workload is weak. Mealybug expected screenshots are emulator-derived.  
**Instead:** Report only the pinned fixture/model/output result and a dedicated PPU-heavy Ir/throughput measurement; state the software-only evidence limit.

## Scalability Considerations

| Load | Recommended approach |
|---|---|
| One emulated instance | Fixed-size per-instance FIFO/latch arrays; no fetch-time allocation or host callback |
| Several instances in one process | Preserve all PPU state inside each `gbb_instance`; hosts may run instances independently without shared FIFO state |
| Long runs and save/restore | Bound all indices and fetched counts; serialize the active pipeline so resuming mid-line is deterministic |
| Performance-sensitive embedding | Retain per-dot state transitions for the DMG path and optimize only after a representative PPU-heavy workload demonstrates a bottleneck |

The current architecture already advances every half-dot and tests partitioned execution, so the expected change is bounded state work inside an existing step. It should not change public run budget semantics, CPU model selection, frame buffer ownership, or API allocation behavior. ([timeline loop](../../../src/core/gabbaboy.c#L3868), [partitioned PPU test](../../../tests/test_ppu.c#L558))

## Phase-Specific Research Flags

- The exact DMG startup, window restart, overlapping-object and same-boundary DMA behavior must be decided from the exact admitted fixtures and cited sources; keep unsupported edges as explicit limitations.
- Mooneye distinguishes SoC revisions; record only the actual applicability declared for every selected ROM. Do not give DMG-CPU-B a test pass merely because a different hardware suffix passes.
- Mealybug expected screenshots are a software oracle. A direct identified-hardware capture is still absent, so this milestone cannot claim hardware qualification.
- Frame-hash changes under the improved DMG model may be intentional. Preserve the v0.2.0 deterministic Ir policy while separately documenting affected correctness pins and their source oracle.

## Sources

- [Pan Docs: Rendering](https://github.com/gbdev/pandocs/blob/master/src/Rendering.md) — modes, line length, variable transfer and penalties.
- [Pan Docs: Pixel FIFO](https://github.com/gbdev/pandocs/blob/master/src/pixel_fifo.md) — fetcher steps, FIFO pushes, window restart, object fetch and access notes.
- [Pan Docs: OAM DMA](https://github.com/gbdev/pandocs/blob/master/src/OAM_DMA_Transfer.md) — transfer duration, DMG CPU restriction and PPU/OAM interaction.
- [Pan Docs issue 578](https://github.com/gbdev/pandocs/issues/578) — unresolved ambiguity in mode-3 penalty wording/totals.
- [Mooneye Test Suite README](https://github.com/Gekkio/mooneye-test-suite) and [acceptance PPU sources](https://github.com/Gekkio/mooneye-test-suite/tree/main/acceptance/ppu) — model/revision labels and PPU test candidates.
- [Mealybug Tearoom README](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/master/README.md) — mode-3 register timing, model-specific images and breakpoint capture instructions.
- Local source facts are linked inline to `src/core/gabbaboy.c`, `src/runner/`, `tests/` and `tests/baseline/perf-gate-v1.txt`. Upstream GitHub branch links are discovery URLs; fixture admission must pin exact revisions, bytes, build recipes and notices.

**Confidence assessment:** MEDIUM. Primary upstream documentation and fixture-author references were checked against the current project source. Pan Docs records open ambiguities, Mealybug expected images are emulator-produced, and no physical hardware was examined. The classifier result for cross-checked web research is MEDIUM.
