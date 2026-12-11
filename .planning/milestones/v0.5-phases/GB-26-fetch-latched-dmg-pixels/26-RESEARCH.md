# Phase 26: Fetch-Latched DMG Pixels - Research

**Researched:** 2026-12-04
**Domain:** Instance-owned C17 DMG background/window fetch latches, pixel FIFO, and native-state evolution
**Confidence:** MEDIUM overall; local code observations are directly verified, hardware sequencing remains evidence-limited.

<user_constraints>
## User Constraints (from CONTEXT.md)

<!-- DATA_0fc87a31_START -->
### Locked Decisions

- **D-01:** Apply the fetched-pixel path only to the supported DMG profile. Preserve existing native CGB and DMG-on-CGB compatibility rendering and timing.
- **D-02:** Sample map identity and tile data at named fetch stages; sample low/high plane bytes independently when their stages run. Decode sampled bytes into raw color indices owned by the bounded per-instance FIFO. Keep palette lookup at output/composition so palette behavior is not hidden in the fetch FIFO.
- **D-03:** Use the existing machine dot coordinator and fixed instance storage. Do not add a second scheduler, dynamic queue, or shared scratch state.
- **D-04:** Use Pan Docs for the broad fetch/FIFO and scroll model, and the public-netlist DMG-CPU-B timing model as an additional software reference for fetch-stage and startup behavior. The latter is a simulation/model reference, not a measured console result or an official Nintendo specification.
- **D-05:** Independently author expected pixels and timestamps before changing rendering logic. Use causal before/after controls to show which later output changes when backing bytes change before versus after the corresponding fetch.
- **D-06:** State the supported startup and fine-scroll contract explicitly. Follow a source only where it supplies a clear ordering at GabbaBoy's modeled time resolution. When exact coincident-write ordering is not established at that resolution, keep it outside the phase's claims; do not present a guessed tie-break as hardware behavior.
- **D-07:** Window map/data selection and its fetched data path are in scope. Detailed window restart/stall timing and object fetch/stall behavior remain Phase 27 work.
- **D-08:** Keep the four pinned Mooneye ROMs as timing observations only. Do not treat their results as pixel-image references, hardware observations, or broad compatibility proof. Keep the five excluded Mealybug cases excluded.
- **D-09:** Apply D-298: advance native state format and behavior versions together from `1/1` to `2/2`; reject version-1 states as unsupported before applying the body; do not migrate old coordinate-FIFO state; leave battery persistence unchanged. **Reversibility: one-way** — restoring acceptance of version-1 states after changing serialized PPU meaning would require a migration or a second compatibility break. Update public format documentation, pins, the single exact-base `format-change` disposition, and state contract/pin checkers with positive and negative controls.
- **D-10:** Serialize and validate all introduced partial-fetch/FIFO fields in the same implementation slice. Keep validate-before-apply behavior and prove per-instance isolation with interleaved-machine controls. Use focused save/load forks at reachable partial-pipeline cuts.
- **D-11:** Automate all in-repository checks with negative controls. These source, rights, model, and software-contract checks are assistant-owned; ask the owner to play/test only if a later requirement truly needs a perceptual or physical-hardware observation.
<!-- DATA_0fc87a31_END -->

<!-- DATA_5e2c913a_START -->
### the agent's Discretion

- Choose the smallest explicit stage/state representation that satisfies the sampling contract and remains bounded.
- Choose focused test placement in existing PPU/state targets and the narrowest useful new checker, preserving existing project conventions.
- Reuse existing source-qualified fixture bytes and standard-library/CMake/CTest tooling; add no dependency or new external fixture.
<!-- DATA_5e2c913a_END -->

<!-- DATA_4a8cd031_START -->
### Deferred Ideas (OUT OF SCOPE)

- Detailed window restart/stall and object fetch/stall timing belong to Phase 27.
- Cross-phase final CGB regression, integrated continuation qualification, performance/corpus reporting, and final support claims belong to Phase 28.
- Physical DMG hardware measurements are outside the authorized v0.5 scope; no hardware-equivalence claim is implied.
<!-- DATA_4a8cd031_END -->
</user_constraints>

The locked decisions, discretion areas, and deferred items above are copied verbatim from this file. [VERIFIED: .planning/phases/GB-26-fetch-latched-dmg-pixels/26-CONTEXT.md]

The D-297 corpus authority remains exactly four pinned Mooneye timing cases: `intr_2_mode3_timing.s`, `intr_2_mode0_timing.s`, `hblank_ly_scx_timing-GS.s`, and `intr_2_mode0_timing_sprites.s`. Their outcomes are software timing observations only. The five researched Mealybug cases remain excluded. Keep Phase 25's admitted corpus and renderer results truthful; its protected verification handoff still precedes Phase 26 execution. Do not use fixture results as a pixel oracle, hardware observation, or broad compatibility claim. [VERIFIED: .planning/context/DECISIONS.md:1136-1140; .planning/STATE.md:13-26]

<phase_requirements>
## Phase Requirements

<!-- DATA_3c90d1e7_START -->
| ID | Description | Research Support |
|---|---|---|
| PPU-03 | On the supported DMG profile, the background/window fetcher reads tile-map and tile-plane bytes at named fetch stages, latches them, and pushes decoded pixels into a bounded per-instance FIFO so later VRAM/register changes cannot alter pixels already fetched. | Replace coordinate tokens with raw color indices; make sampling boundaries observable; independently specify pixels/timestamps; serialize and validate all partial-fetch state immediately. |
<!-- DATA_3c90d1e7_END -->

Requirement text above is copied verbatim. [VERIFIED: .planning/REQUIREMENTS.md:16]
</phase_requirements>

## Summary

Use the existing machine timeline and private PPU implementation. The current four-position scaffold inserts screen positions into its queue; DMG output then resolves the live tile-map and plane bytes, so a static frame can look right without fetch-time causality. Replace that data flow only for the supported DMG profile: named map/plane stages capture their inputs, independent low/high plane reads feed raw color decoding, and queued colors remain stable through output. Keep native CGB and DMG-on-CGB compatibility paths unchanged. [VERIFIED: src/core/gabbaboy.c:3207-3251,3345-3355,3536-3562,3640-3678; .planning/phases/GB-26-fetch-latched-dmg-pixels/26-CONTEXT.md]

Keep the existing CGB-native and DMG-on-CGB compatibility paths separate from the supported-DMG change. Add state descriptors, scalar/relational validation, reset initialization, and focused continuation evidence with every new field. The current codec already serializes PPU queue contents and fetch progress. D-298 now locks the compatibility break: advance format and behavior together from `1/1` to `2/2`, reject version-1 states before body application, and leave battery persistence unchanged. The decision is adopted; the tokens and documentation have not yet changed in source. [VERIFIED: src/core/gabbaboy.c:529-545,757-758,854-877,3667-3676,4337-4356,4934-4944; .planning/context/DECISIONS.md:1142-1146]

**Primary recommendation:** Plan a compact DMG-only fetch machine around the DMG-CPU-B model's explicit map/low/high address-and-data stages, with each plane sampled independently, a bounded per-instance raw-color FIFO, and a startup output gate derived from its fine-scroll model. Convert the model's sub-dot startup event to the first whole-dot callback at or after it, and test software timestamps at that declared resolution. Author independent pixel/time expectations before code; exclude unresolved same-time writes and physical-hardware claims. Implement the locked `1/1` to `2/2` native-state break in the same slice as new fields. [CITED: https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/fetcher.md; https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/startup-fine-scroll.md] [VERIFIED: .planning/context/DECISIONS.md:1142-1146; src/core/gabbaboy.c:3966-3971]

## Architectural Responsibility Map

Design recommendations derived from the existing ownership boundaries. [VERIFIED: src/core/gabbaboy.c:525-545,3868-3874,3966-3971,4908-4944]

| Capability | Primary Tier | Secondary Tier | Rationale |
|---|---|---|---|
| Time and device collision order | Core machine coordinator | DMG PPU | Advance fetch work through the existing dot callback; no second scheduler. |
| Map/plane sampling and decoded FIFO | Per-instance DMG PPU | VRAM/register storage | Own the bytes and progress needed after a read. |
| Palette and existing object composition | Pixel output/compositor | DMG FIFO | Consume raw BG color without rereading BG VRAM. |
| Native-state continuation | Core codec | PPU state | Persist in-flight fields, validate before applying. |
| Expected pixels/timestamps | Project-owned tests | Private observation seam | Expectations are independent inputs, not captured renderer outputs. |

## Project Constraints (from AGENTS.md)

The following directives apply to planning and execution; this research-only assignment writes no implementation, plans, or commits. [VERIFIED: AGENTS.md:5-70; parent assignment]

- Use the identity-checked installed OpenGSD runtime; preserve automatic-advance stops and real scope/resource/security boundaries. The newer owner-authorized D-297 rescope supersedes the older no-v0.5 statement retained in AGENTS.md. [VERIFIED: AGENTS.md:32-40; .planning/context/DECISIONS.md:1134-1140]
- Keep plans within phase/milestone caps, no more than two review-fix rounds and one gap round; rescope unresolved correctness/security findings. Keep checkers in the test-script area, bound to immutable revisions and wired into CTest. [VERIFIED: AGENTS.md:41-47]
- Phase 26 has an eight-plan cap; retain the required reviews, negative controls, and continuation work inside that cap. [VERIFIED: .planning/ROADMAP.md:57-64; AGENTS.md:41-45]
- Use portable original C, explicit ownership/error behavior, bounded operations, no hidden globals; leave filesystem, UI, devices, host time and configuration in adapters. Prefer direct code and evidence before performance complexity. [VERIFIED: AGENTS.md:58-61]
- Protect ROM/save/state input from overflow, excess work/allocation, truncation and partial mutation; serialize explicit portable values rather than C structures. [VERIFIED: AGENTS.md:61]
- Every deliverable needs automated verification and a causal negative control; keep evidence classes/model applicability/exclusions distinct. No manual UAT invented to fill a template. Preserve the required SUMMARY coverage schema and closure checker workflow. [VERIFIED: AGENTS.md:41,62]
- No prohibited ROMs/assets or telemetry; fixture redistribution rights and digests are mandatory. Do not publish home paths, personal identities or secrets. [VERIFIED: AGENTS.md:63-64]
- Run checks in background by default; track and clean only task-owned resources. Keep the user's display usable. [VERIFIED: AGENTS.md:21-22,49-50]
- Use phase PRs and merge only the reviewed/tested revision through required checks and protection. Keep source, docs, examples, tests and limitations coherent; inspect current evidence before completion claims. [VERIFIED: AGENTS.md:51-54]
- Keep durable research, decisions and lessons in the established planning structure. Communicate concrete outcomes/blockers and next actor in plain language. [VERIFIED: AGENTS.md:5-18,68-70]
- Keep this work limited to PPU-03 and the Phase 26 boundary: no new fixture, dependency, physical-hardware test, CGB timing change, Phase 27 restart/object timing, or Phase 28 qualification. The current Phase 25 verification handoff remains an execution prerequisite. [VERIFIED: .planning/phases/GB-26-fetch-latched-dmg-pixels/26-CONTEXT.md; .planning/context/DECISIONS.md:1134-1140; .planning/ROADMAP.md:57-93]

## Standard Stack

| Component | Adopted version or floor | Purpose | Provenance |
|---|---|---|---|
| ISO C | `c_std_17`, `C_EXTENSIONS OFF` | Core and C controls | These are literal target settings. [VERIFIED: CMakeLists.txt:73-79; tests/CMakeLists.txt:928-931] |
| CMake / CTest | `cmake_minimum_required(VERSION 3.25)` | Existing configure/build/test integration | Literal declared floor. [VERIFIED: CMakeLists.txt:1,32] |
| Ninja | Existing preset generator | Local build | Preset excerpt: `"name": "phase1", "generator": "Ninja", "binaryDir": "${sourceDir}/build"`. [VERIFIED: CMakePresets.json:5] |
| Python standard library | Existing checker convention | Bound reports and immutable evidence checks | Existing state checker imports and subprocess usage. [VERIFIED: tests/scripts/verify-state-pins.py:1-13,56-84] |

No external package install is recommended; registry-version and package-legitimacy installation gates are not applicable. No PPU framework, dynamic queue, image dependency, or test framework is needed for this change. This is a prescriptive scope choice based on the existing core and tests, not a claim that other packages cannot work. [VERIFIED: CMakeLists.txt:73-79; tests/CMakeLists.txt:928-935; .planning/REQUIREMENTS.md:38-43]

## Architecture Patterns

```mermaid
flowchart LR
    E[Existing half-dot coordinator] --> D[DMG dot step]
    D --> F[Map address and tile latch]
    F --> L[Low-plane address and byte latch]
    L --> H[High-plane address and byte latch]
    V[VRAM and registers] --> F
    H --> P[Decode sampled plane bytes]
    P --> Q{FIFO can accept at named push point?}
    Q -- no --> W[Wait next dot]
    W --> D
    Q -- yes --> R[Enqueue raw colors]
    R --> X{Startup fine-scroll output gate open?}
    X -- no --> G[Wait for modeled SCX offset]
    G --> D
    X -- yes --> O[Palette and existing object composition]
    O --> B[Working frame and output progress]
    S[Native save/load] <--> L
    S <--> P
```

The diagram is the recommended software design, not the current implementation. It follows the model's distinct address/data stage ordering and its startup fine-scroll clock suppression; it leaves detailed window restart/stall and object fetch/stall timing to Phase 27. [CITED: https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/fetcher.md; https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/startup-fine-scroll.md] [VERIFIED: src/core/gabbaboy.c:3518-3562,3623-3678,3966-3971; .planning/ROADMAP.md:69-80]

### Component Responsibilities and Code Seams

| Component | Read location | Concrete planning consequence |
|---|---|---|
| Instance PPU members | core lines 525-545 | Add bounded fields here, never static scratch latches. Existing exact declarations include `uint8_t ppu_fifo[GBB_PPU_FIFO_CAPACITY];` and `uint8_t ppu_fetch_stage, ppu_fetch_phase;`. [VERIFIED: src/core/gabbaboy.c:525-545] |
| Ring/time bounds | core lines 158-163 | Existing constants are `#define GBB_HALF_DOTS_PER_DOT 2u` and `#define GBB_PPU_FIFO_CAPACITY 16u`. Preserve bounded storage and explicit unit conversion. [VERIFIED: src/core/gabbaboy.c:158-163] |
| Fetch stage scaffold | core lines 3536-3562 | Replace coordinate production on the DMG branch; do not silently change the shared CGB queue. Current push condition is `m->ppu_fetch_stage == 3u && m->ppu_fetch_phase == 1u`. [VERIFIED: src/core/gabbaboy.c:3536-3562] |
| Output composition | core lines 3345-3355 and 3664-3678 | Accept a fetched BG index while retaining output-time palette resolution and existing object behavior until Phase 27. Existing statement `m->frame_working[pixel_at] = ppu_pixel_shade(m, fetched_slot);` exposes the current reread. [VERIFIED: src/core/gabbaboy.c:3345-3355,3664-3678] |
| Reset/start/LCD transitions | core lines 2164-2186, 2861-2885, 3518-3533 | Initialize every new latch and source cursor consistently for create/reset, LCD changes and new lines; do not retain stale window data. [VERIFIED: src/core/gabbaboy.c:2164-2186,2861-2885,3518-3533] |
| Device ordering | core lines 3868-3874 and 3966-3971 | DMA/HDMA precede the PPU callback; retain this ordering when making reads observable. Exact call is `if (m->ppu_half_phase == 0) ppu_advance_dot(m);`. [VERIFIED: src/core/gabbaboy.c:3868-3874,3966-3971] |
| CPU bus restrictions | core lines 1979-1994 | CPU mode-3 VRAM writes are blocked by `return (m->lcdc & 0x80u) == 0 || m->ppu_mode != 3u;`; a CPU write-only latching control can pass for the wrong reason. [VERIFIED: src/core/gabbaboy.c:1979-1994] |
| State fields and validation | core lines 854-877, 4337-4356, 4580-4589 | Extend descriptors and scalar/relational checks with every introduced field; do not merely widen the old token domain. [VERIFIED: src/core/gabbaboy.c:854-877,4337-4356,4580-4589] |

### Sampling Contract

Pan Docs supplies the broad FIFO model: tile identity and two plane bytes feed raw color pixels, while DMG palette lookup occurs as the pixel is emitted. Its fetcher description is a higher-level five-step algorithm with push retries; do not treat those five conceptual steps as ordinal equivalents of the lower-level timing model's six address/data counter positions. Use Pan Docs for FIFO/color semantics and the public-netlist model for the finer fetch-stage/startup schedule. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md; https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/fetcher.md]

**Recommended stage/input table:** Implement an explicit software contract based on the model's address/data sequence. The numeric states below describe the external DMG-CPU-B model; they are not selected C enum values or a claim about another revision. [CITED: https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/fetcher.md]

| Model position | Address or data event | Inputs/data to retain in instance state | Independent boundary control |
|---:|---|---|---|
| 0 | Map address is driven | Select BG/window map and derive tile X/Y/address from the currently applicable source and scroll inputs. | Change map-select/coarse scroll before and after this named point; verify only later map reads follow the change. |
| 1 | Tile-map data arrives | Read and retain the tile number used by both plane stages. | Change the backing map byte after this read; the current fetch keeps the old tile and the next fetch may see the new tile. |
| 2 | Low-plane address is driven | Derive the low-plane address using the retained map byte and the then-current tile-data selection/row inputs. | Change LCDC.4/SCY before and after this point; do not merge it with the later high-plane sample. |
| 3 | Low-plane data arrives | Read and retain the low bitplane byte. | Change only this VRAM byte after this point; current decoded colors keep the sampled byte. |
| 4 | High-plane address is driven | Independently derive the high-plane address, including the model's second LCDC.4 and fine-SCY sample. | Change LCDC.4/SCY between positions 2 and 4; the software control distinguishes low/high sourcing. |
| 5 | High-plane data arrives | Read and retain the high bitplane byte; once both plane latches exist, decode eight raw colors for the next named FIFO push opportunity. | Change only this VRAM byte after this point; current decoded colors keep the sampled byte. |

The model reports an eight-dot tile cadence (six address/data counter positions plus two drain/restart dots); its address/data pairing assumes external asynchronous SRAM timing, which the netlist does not determine. It also describes SCX coarse position at map address, SCY coarse row at map address, and separate LCDC.4/fine-SCY inputs at low/high address positions. Sample BG/window map selection at the map-address position for each fetch and preserve that fetch's latched tile/data so output never re-reads a live map/source selector; this does not add a line-wide window-source latch or claim detailed restart/stall behavior, which remains Phase 27. Use a distinct named push opportunity after data is ready, apply bounded FIFO backpressure there, and retain the partial fetch/push state if it cannot advance. The six counter positions plus drain cadence are the modeled reference; Pan Docs supplies the broader rule to retry a blocked push. These are model/software facts, not hardware guarantees. [CITED: https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/fetcher.md; https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md]

Scrolling documentation says coarse `SCX`/`SCY` are reread for tile fetches, the low three `SCX` bits control line startup, and pre-CGB-D models can sample the Y coordinate separately for each bitplane. Preserve independent low/high row sampling instead of assuming one line-wide row latch. Keep palette live at output/composition; never enqueue final shades. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/Scrolling.md; https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md]

**Startup/fine-scroll software contract:** The DMG-CPU-B model describes startup as output-clock suppression, not hidden FIFO pushes followed by `SCX & 7` sentinel pops. With stable `SCX`, it reports first pixel-clock at `7.026 + N` dots after AVAP, where `N = SCX & 7`; each fine-scroll step adds exactly one modeled dot. GabbaBoy advances the PPU at whole-dot callbacks on a half-dot master clock, so use the first reachable callback at or after the reference event as the declared software timestamp. With AVAP aligned to the dot origin, the independently authored first-output expectation is dot `8 + N` (half-dots `16 + 2N`), for N 0 through 7, while the first BG source column is `N`. This is a deterministic discretization for GabbaBoy's software contract, not a statement that physical hardware changes at an integer dot. Verify the first source pixel/color separately so delay and source-coordinate adjustment are not both applied twice. [CITED: https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/startup-fine-scroll.md; https://raw.githubusercontent.com/gbdev/pandocs/master/src/Scrolling.md] [VERIFIED: src/core/gabbaboy.c:158-163,3966-3971]

| `SCX & 7` | Model first pixel-clock after AVAP (dots) | GabbaBoy first-output callback (dots) | First BG source column |
|---:|---:|---:|---:|
| 0 | 7.026 | 8 | 0 |
| 1 | 8.026 | 9 | 1 |
| 2 | 9.026 | 10 | 2 |
| 3 | 10.026 | 11 | 3 |
| 4 | 11.026 | 12 | 4 |
| 5 | 12.026 | 13 | 5 |
| 6 | 13.026 | 14 | 6 |
| 7 | 14.026 | 15 | 7 |

The model's SCX-low-bit comparator is described as live until its count-N capture edge; Pan Docs gives the broader rule that low bits are read at scanline startup. For this phase, use the model's named startup sample point only for writes clearly before or after the corresponding software callback. Do not define or test a same-callback tie-break where the model's sub-dot ordering cannot be represented by GabbaBoy's half-dot input schedule. Such cases remain outside the claim set under D-06. Pan Docs also documents unresolved mode-3 penalty interactions; those and detailed window restart/object timing are not Phase 26 targets. [CITED: https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/startup-fine-scroll.md; https://raw.githubusercontent.com/gbdev/pandocs/master/src/Scrolling.md; https://github.com/gbdev/pandocs/issues/578]

### Adopted Serialized Compatibility Break

The current source still declares `#define GBB_STATE_FORMAT_VERSION 1u` and `#define GBB_STATE_BEHAVIOR_VERSION 1u`; `docs/state-format.md` likewise documents format and behavior as `1`. D-298 adopts the future pair `2/2`; neither source token nor docs have been updated yet. The loader checks format/release/behavior identity before `state_apply` and returns `GBB_STATE_UNSUPPORTED_VERSION` for a version mismatch. [VERIFIED: src/core/gabbaboy.c:757-758,4913-4919; docs/state-format.md:20-40; CMakeLists.txt:2]

The current queue domain explicitly permits `return raw == UINT8_MAX || raw < GBB_FRAME_WIDTH;`, and the descriptor contains `{ 49u, "ppu_fifo", 1u, GBB_PPU_FIFO_CAPACITY, offsetof(gbb_instance, ppu_fifo), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },`. These are coordinate/sentinel semantics, not raw color semantics. New members change the wire body; changing only interpretation still changes continuation behavior. [VERIFIED: src/core/gabbaboy.c:854,4337-4338,3547-3550]

<!-- DATA_69c2ef41_START -->
> Following the owner's instruction to follow the recommendation, adopt an explicit native save-state compatibility break before Phase 26 changes serialized PPU meaning: advance the format and behavior tokens together from `1/1` to `2/2`, and reject version-1 states as unsupported before applying their body. Do not invent a migration for missing fetch latches or reinterpret the old coordinate FIFO as fetched color data. Battery persistence remains unchanged.
<!-- DATA_69c2ef41_END -->

This is adopted policy, not a proposed decision. Implement one exact-base `format-change` row and make the pin checker require both the format and behavior tokens to change together to `2/2`; its current `format-change` check only verifies that the required format token changed. Keep the single-row disposition, bind it to exact old/new pin digests and the immutable base, cite D-298, and add positive/negative controls proving that leaving either token unchanged is rejected. The codec must reject version-1 states before applying their body and must not migrate old coordinate tokens into color data. Battery persistence stays unchanged. [VERIFIED: .planning/context/DECISIONS.md:1142-1146; tests/scripts/verify-state-pins.py:250-308; src/core/gabbaboy.c:4913-4944]

The checker accepts one disposition per exact immutable base/pin/token tuple. Its current `format-change` kind maps to `format_version` and checks only that token; Phase 26 must extend this specific positive/negative contract so the coupled `behavior_version` change is also enforced while retaining exactly one `format-change` row. Do not add a second overlapping row or weaken exact-base, stale-evidence, or fixture checks. [VERIFIED: tests/scripts/verify-state-pins.py:250-308]

**Required narrow evidence extension:** Existing pin evidence is bound to `phase:GB-17-native-save-state-core/17-05-SUMMARY.md`; resolver and summary checks currently admit only the Phase 17 namespace and hard-code its `198 serialized fields` / `14 in-flight categories` proof. D-298 explicitly requires extending resolution narrowly for current-phase continuation evidence. Preserve the Phase 17 historical validation unchanged; add an allowlisted current Phase 26 evidence form and controls rather than rewriting historical summaries, fabricating old evidence, or weakening stale-base validation. The pinned evidence must demonstrate partial-fetch/fifo continuation for the new fields. [VERIFIED: tests/scripts/verify-state-pins.py:14-16,90-127,212-242; .planning/context/DECISIONS.md:1144-1146]

**Census/doc/mutant coupling:** The state contract checker currently requires `198` descriptor rows and consecutive orders `0` through `197`; its documentation assertions hard-code format `1`, `198 typed descriptors`, `maximum admitted descriptor body is 320184 bytes`, and `maximum emitted state is 320248 bytes`. Adding instance latches changes the census/body-size contract, so update those documentation/checker values from the emitted inventory while preserving missing/duplicate/reordered-field rejection. The codec mutant builder has a textual anchor for order `197u` plus test-only orders `198u`/`199u`; update that anchor to the new final production descriptor without weakening the leak-detection mutation. [VERIFIED: tests/scripts/verify-state-contract.py:337-342,368-370,991-1004; tests/scripts/verify-state-mutants.py:134-147]

**Model-specific domains:** If one serialized queue member serves both new DMG colors and legacy CGB coordinate tokens, validate its domain by destination profile or split the representation explicitly. The scalar validator already receives `const gbb_instance *instance`; do not narrow the shared old domain globally and make reachable CGB saves unsaveable. New DMG-only fields should have declared inactive-state values on the legacy path. [VERIFIED: src/core/gabbaboy.c:4278-4281,4337-4338,3667-3676]

## Don't Hand-Roll

| Problem | Don't build | Use instead | Basis |
|---|---|---|---|
| PPU timing | Second event clock or copied penalty total | Existing dot coordinator and explicit fetch progress | [VERIFIED: src/core/gabbaboy.c:3966-3971] |
| Pixel queue | Allocating container or global scratch | Fixed instance-owned ring | [VERIFIED: src/core/gabbaboy.c:529-534,3544-3552] |
| Save states | Raw structures or best-effort old-state recovery | Typed descriptors and transactional validation | [VERIFIED: src/core/gabbaboy.c:854-877,4934-4944] |
| Pixel oracle | Captured current renderer as expected output | Hand-authored tile bytes, expected indices and timestamps | [VERIFIED: .planning/context/DECISIONS.md:1138] |
| Hardware confidence | Screenshot or Mooneye pass as universal PPU proof | Separate evidence labels and bounded behavior claims | [VERIFIED: .planning/context/DECISIONS.md:1136-1140] |

## Runtime State Inventory

This is an in-process representation refactor; the persisted native state boundary is relevant even without a service migration. The following is a scoped ownership inventory, not a machine-wide service/secret inspection. [VERIFIED: docs/state-format.md:3-5,37-44]

| Category | Items found / scope | Action required |
|---|---|---|
| Stored data | Caller-owned native save-state bytes include PPU fields. | Apply D-298's explicit rejection of version 1, update descriptors/pins, and add hostile-input/continuation controls; old coordinate-FIFO states are not migrated. [VERIFIED: docs/state-format.md:3-12,60-74; .planning/context/DECISIONS.md:1142-1146] |
| Live service config | No external service is part of the selected fetch/FIFO path. | No service migration in this phase; do not claim an external estate was audited. [VERIFIED: src/core/gabbaboy.c:3518-3678] |
| OS-registered state | No OS registration occurs in the selected fetch/FIFO path. | No re-registration task. [VERIFIED: src/core/gabbaboy.c:3518-3678] |
| Secrets/env vars | Fetch/FIFO work consumes instance memory, not credentials/environment. | No secret renaming; preserve adapter boundary. [VERIFIED: src/core/gabbaboy.c:3518-3678; AGENTS.md:58,64] |
| Build artifacts | Compiled core/test binaries and canonical state pins represent the prior body/behavior. | Rebuild changed targets, regenerate pins after the decision; preserve historical released artifacts. [VERIFIED: tests/CMakeLists.txt:5258-5272,5301-5316; tests/scripts/verify-state-pins.py:328-343] |

## Common Pitfalls

1. **Queueing coordinates under a new name.** The current pipeline's `fetched_slot` reaches the live compositor. A real test must mutate backing data after a specific read and show only later reads see it. Reject a mutant that rereads either plane at push/output. [VERIFIED: src/core/gabbaboy.c:3640-3678,3207-3251]
2. **False-positive VRAM boundary tests.** Guest writes during mode 3 are blocked. Use a private white-box backing-memory mutation control for fetch causality, clearly label it as software injection, and separately check guest register and bus behavior. Never change production bus permissions to make the test convenient. [VERIFIED: src/core/gabbaboy.c:1979-1994; tests/test_state_codec.c:1-5]
3. **Double-applying fine scroll.** The current source helper folds live `SCX` into screen-coordinate reads while the queue separately emits discard sentinels. The model describes fine scroll as delayed output-clock start. In the new supported-DMG path, avoid applying both a startup delay and `SCX & 7` hidden FIFO pops; test the first output timestamp and source pixel independently. Preserve the old CGB/compatibility branch. [VERIFIED: src/core/gabbaboy.c:3243-3251,3526-3527,3547-3550,3641-3645] [CITED: https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/startup-fine-scroll.md]
4. **Latching shades instead of colors.** That can hide mid-transfer palette behavior. Preserve palette sampling at composition/output and test it separately. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md]
5. **Changing CGB by editing shared helpers.** CGB compatibility mode also calls the existing DMG composition helpers. Guard by exact profile, not just non-CGB execution mode; retain legacy branches explicitly. [VERIFIED: src/core/gabbaboy.c:3374-3384,3667-3676]
6. **Window source work quietly expands into all timing quirks.** Phase 26 needs fetched window data and continuation; the restart/stall timing implementation belongs to Phase 27. Specify the boundary and preserve truthful failures until that phase. [VERIFIED: .planning/ROADMAP.md:57-80]
7. **Continuation tests have stale boundary predicates.** Existing DMG and native CGB fixtures target different in-flight states; their old budgets/predicates may move. Update reachable cuts with independent phase assertions, never weaken them to a generic mode-3 check. [VERIFIED: tests/data/state-forks.json:500-545]
8. **Textual mutation anchors disappear during refactoring.** Some existing color mutants replace exact compositor/output statements. Preserve their intended discrimination and update anchors when changing those statements; check that each mutant is actually built and reaches its expected failing assertion. [VERIFIED: tests/CMakeLists.txt:3329-3335,3429-3435]

## Code Examples

These are exact existing seam excerpts, not a proposed field/stage enum. The timing reference is set out in the stage/startup tables above; implementation-specific field names remain at the agent's discretion.

### Current coordinate-producing push (replace for DMG)

[VERIFIED: src/core/gabbaboy.c:3547-3550]

<!-- DATA_a5d8c104_START -->
```c
/* Queue bounded screen-pixel slots; shading stays in the common compositor. */
m->ppu_fifo[tail] = m->ppu_fetch_enqueued < m->ppu_fine_scroll
    ? UINT8_MAX
    : (uint8_t)(m->ppu_fetch_enqueued - m->ppu_fine_scroll);
```
<!-- DATA_a5d8c104_END -->

### Preserve validate-before-apply ordering

[VERIFIED: src/core/gabbaboy.c:4938-4944]

<!-- DATA_8e67fa31_START -->
```c
const uint8_t *body = bytes + GBB_STATE_HEADER_BYTES;
if (!state_validate(instance, body, body_size)) return GBB_STATE_INVALID_CONTENT;

const uint8_t old_rumble = instance->cart.rumble_on;
const int battery_changed = !state_battery_equal_projected(instance, body, body_size);
state_apply(instance, body, body_size);
state_apply_observers(instance, old_rumble, battery_changed);
```
<!-- DATA_8e67fa31_END -->

## Independent Verification Patterns

Prescriptive controls below implement the D-297 independent-expectation rule using the existing guest builder/observer and white-box codec patterns. They are proposed tests, not claims that coverage exists or passes. [VERIFIED: .planning/context/DECISIONS.md:1138; tests/test_ppu.c:15-64,113-130,164-199; tests/test_state_codec.c:1-5]

| Control | Independent expected result | Causal negative control |
|---|---|---|
| Bitplane decoding | Hand-selected asymmetric low/high bytes yield a manually enumerated raw-color sequence, with nonzero colors in different positions. | Swap planes, reverse bit order, or reread VRAM at output. |
| Map fetch boundary | Two distinct tiles and before/after map-byte changes discriminate whether the tile number was already read. Check trace address/value/time and resulting pixels. | Delay map sampling until plane stage. |
| Plane independence | Change only the low byte after its read stage, then only the high byte; test changes strictly before and after each distinct stage. Omit equal-time writes where half-dot ordering cannot express the model event. | Reuse one live row word or relatch both bytes at push. |
| Register sampling | Author SCX coarse, SCX fine, SCY, LCDC map/data selection changes around named stages; distinguish values sampled now versus later. Keep unsupported equal-time ties out of the claim. | Relatch fine scroll every tile, or cache all register inputs for the line. |
| Startup/fine scroll | Enumerate all eight low-bit values, exact first-output dot from the adopted resolution rule, and first source-pixel value. | Constant startup shortcut, double delay plus hidden pops, or apply SCX twice. |
| Window data path | Use different BG/window maps and plane patterns; verify queued BG cannot be retroactively reinterpreted as window data. | Output-time source switch with no FIFO ownership transition. |
| FIFO capacity/isolation | Exercise wrap, empty/full/backpressure and two interleaved machines with distinct bytes/registers. Verify invariant preservation and output. | Static fetch latch, dropped push, premature source-cursor increment on blocked push. |
| Partial-state fork | Save at each actual stage/subphase, pending push, wrapped populated ring and partial discard; restore into a poisoned fresh matching machine, then compare future pixels, timestamps and final canonical bytes. | Omit each newly serialized field; checksum-correct invalid bounds/relations must refuse without mutation. |

Use hand-authored expectation tables committed before changing rendering logic. An observer can establish when code claims a read occurred; combine trace checks with changed-input/output consequences so a fabricated trace cannot prove latching by itself. Avoid deriving expected timestamps by calling the production stage logic. D-297 admits exactly four pinned Mooneye cases as timing observations, not color/image expectations; do not expand or replace that corpus. [VERIFIED: .planning/context/DECISIONS.md:1136-1140; src/core/gabbaboy.c:1366-1377]

## State of the Art

| Existing approach | Required approach | Impact |
|---|---|---|
| Screen-position queue followed by live BG lookup | Sampled bytes decoded into a bounded raw-color FIFO | Later memory changes cannot rewrite earlier fetched pixels. [VERIFIED: src/core/gabbaboy.c:3536-3552,3664-3668; .planning/REQUIREMENTS.md:16] |
| Existing state body with coordinate domains and tokens `1/1` | D-298 locked format/behavior pair `2/2`, complete new in-flight fields, and pre-apply rejection of version-1 states | Reject incompatible states instead of silently changing their meaning; no coordinate-to-color migration. [VERIFIED: .planning/context/DECISIONS.md:1142-1146; src/core/gabbaboy.c:757-758,4913-4944] |
| Older nine-case research proposal | D-297 four-case timing corpus plus project-owned pixels/timestamps | Excluded screenshots never become an implicit oracle. [VERIFIED: .planning/context/DECISIONS.md:1136-1140] |

## Environment Availability

Read-only probes performed during this research found CMake 4.4.3, Ninja 1.13.2, Apple Clang 21.0.0 and Python 3.15.2. These are availability observations, not a build/test pass or a new supported platform floor. [VERIFIED: tool output from `cmake --version`, `ninja --version`, `clang --version`, `python3 --version`, 2026-12-03]

| Dependency | Required by | Available | Fallback |
|---|---|---|---|
| C compiler, CMake, Ninja | Local build and controls | Yes; versions above | Existing project CI/toolchain floors remain authoritative. |
| Python | Existing contract checkers | Yes; version above | Validate against project CI rather than asserting compatibility from availability. |
| External assembler/image library | None for new project-owned C controls | Not required/probed | Reuse Phase 25 admitted ROM bytes; no new build dependency. |

No task-owned app, build, service or test process was launched. [VERIFIED: this session's tool actions]

## Validation Architecture

Validation is enabled: the configuration literally contains `"nyquist_validation": true` and `"security_enforcement": true`. [VERIFIED: .planning/config.json:24,48]

Existing test registrations literally include `frame_composition_bg`, `frame_composition_window`, `ppu_timing_fetch`, `ppu_timing_partition`, `state_identity`, `state_codec_matrix`, `state_canonical`, `state_semantic_bounds`, `state_slice_invariance`, `state_portable_pins`, `state_pin_controls`, and `state_pin_planning`. Commands below select these existing names and proposed test targets, not unverified new case IDs. [VERIFIED: tests/CMakeLists.txt:932-935,5273-5276,5303-5315,5401]

| Property | Value |
|---|---|
| Framework | Existing C executable assertions plus CTest and Python standard-library contract checks. [VERIFIED: tests/CMakeLists.txt:928-943,5258-5316] |
| Config | Existing CMake test registration; quoted preset `"name": "phase1"` is declared for configure/build/test. [VERIFIED: CMakePresets.json:5,11,17] |
| Quick command | `ctest --preset phase1 -R '^(frame_composition_bg|frame_composition_window|ppu_timing_fetch|ppu_timing_partition|state_identity|state_semantic_bounds)$' --output-on-failure` |
| Full command | `ctest --preset phase1 --output-on-failure --no-tests=error` |

| Requirement | Behavior | Test type | Automated command / planned extension | Exists? |
|---|---|---|---|---|
| PPU-03 | Named fetches and immutable queued pixels | White-box integration + guest integration | Extend PPU executable with boundary controls; register focused CTests | Existing target; new boundary cases needed |
| PPU-03 | Startup/fine scroll and fetched window data | Integration | Extend `ppu_timing_fetch` and independent pixel/timeline controls using the stage and integer-dot expectations above | Partial baseline only |
| PPU-03 | Partial fetch/FIFO continuation | Public-API state integration | Extend state fork/codec targets; use focused case command chosen during implementation | Existing targets; new reachable cuts needed |
| PPU-03 | Version-1 rejection, new field domains, exact-base coupled `2/2` pins | Codec + contract + negative controls | `ctest --preset phase1 -R '^(state_identity|state_semantic_bounds|state_format_contract|state_field_census|state_field_census_controls|state_portable_pins|state_pin_controls|state_pin_planning)$' --output-on-failure` | Existing registrations; extend assertions/fixtures for D-298 and new fields |

**Sampling:** Run focused tests per task; phase-appropriate regression checks per wave; integrated final-head suite and cost qualification remain Phase 28's gate. No execution-time claim is made for the proposed quick command; enforce a bounded focused invocation and measure before promising sub-30-second completion. [VERIFIED: .planning/ROADMAP.md:27-28,82-93; AGENTS.md:41,47]

**Wave 0 gaps:** commit the independent stage/pixel/timestamp tables before the implementation; add or extend a private read/output observation seam with causal backing-memory controls; add raw-color FIFO/latch omission mutants; add DMG save/load cuts that actually pause in each newly introduced reachable stage/subphase and populated FIFO; update the exact-base pin disposition, paired-token controls, and narrow phase-evidence resolver. Do not install a framework or dependency. The existing `dmg_ppu_pipeline` row is a DMG mode-3/window/output cut and does not by itself prove the new fetch-latch cuts. [VERIFIED: tests/test_ppu.c:15-64,113-130; tests/test_state_codec.c:1-5; tests/data/state-forks.json:524-545; tests/scripts/verify-state-pins.py:14-16,90-127,212-242]

## Security Domain

ASVS is a web application/service verification standard; this phase is native unmanaged code. Use its memory-safety and validation controls as a cross-check without inventing authentication/session work. The old template's category numbers are not the current ASVS numbering: version 5.0.0 calls validation V2 and includes unmanaged memory safety in V1.4. [CITED: https://asvs.owasp.org/; https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x10-V1-Encoding-and-Sanitization.md; https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x11-V2-Validation-and-Business-Logic.md]

| Applicable category | Applies | Standard control for this phase |
|---|---|---|
| ASVS 5 V1.4 Memory, String, and Unmanaged Code | Yes | Fixed storage, checked ring/address arithmetic, defined shifts, existing sanitizer CI. |
| ASVS 5 V2 Validation and Business Logic | Yes | Validate serialized latch domains and cross-field relations before mutation; bound per-dot work. |
| Authentication, sessions, authorization | No new surface in selected core path | Preserve existing host boundary; do not add web infrastructure. [VERIFIED: src/core/gabbaboy.c:3518-3678] |
| Cryptography | No new algorithm | Retain state identity/integrity mechanisms and their existing limits. [VERIFIED: docs/state-format.md:40-50] |

| Threat | STRIDE | Required mitigation / negative control |
|---|---|---|
| Hostile state creates invalid head/count/stage/address | Tampering / denial of service | Validate scalar and relational domains; checksum-correct invalid fixture refuses with destination unchanged. [VERIFIED: src/core/gabbaboy.c:4337-4356,4580-4589,4934-4944] |
| FIFO push loop exceeds storage or never progresses | Tampering / denial of service | Fixed push bound, no source increment on rejected push; empty/full controls. [VERIFIED: src/core/gabbaboy.c:3541-3556] |
| Shared latch leaks one instance's state into another | Information disclosure / tampering | Instance fields and interleaved distinct-machine control. [VERIFIED: src/core/gabbaboy.c:525-545; AGENTS.md:58] |

## Assumptions Log

| # | Claim needing confirmation or discriminating evidence | Risk if wrong |
|---|---|---|
| — | None. The stage/startup model is explicitly treated as software guidance; D-298 locks the compatibility pair; unresolved same-time/physical behavior is excluded from claims. | — |

No implementation, test pass, fixture re-run, or hardware observation is claimed. The integer-dot expectation is a declared project software contract derived from the cited model event and current callback resolution, not a hardware measurement.

## Open Questions

1. **Same-time writes:** The public-netlist model reports sub-dot capture positions, while GabbaBoy schedules PPU work at whole-dot callbacks and host inputs on a half-dot timeline. Exact coincident writes are intentionally left unclaimed under D-06; tests should bracket a stage with clearly earlier/later writes only. [VERIFIED: src/core/gabbaboy.c:158-163,3966-3971; .planning/phases/GB-26-fetch-latched-dmg-pixels/26-CONTEXT.md] [CITED: https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/startup-fine-scroll.md]
2. **Phase 25 handoff:** State currently records a protected verification refresh PR before Phase 26 execution. Recheck its merged/accepted gate at the Phase 26 execution boundary; do not rerun or reinterpret the four-case corpus as pixel evidence. [VERIFIED: .planning/STATE.md:13-26; .planning/context/DECISIONS.md:1136-1140]

## Sources and Confidence

- **Primary local authority:** core implementation, typed state descriptors/loader, CMake registrations, state pin checker, current requirements/roadmap/D-297; exact locations appear beside findings. These establish what the code and accepted scope say, not that changed behavior works. [VERIFIED: source reads cited above]
- **Technical documentation:** [Pan Docs FIFO source](https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md), [scroll sampling source](https://raw.githubusercontent.com/gbdev/pandocs/master/src/Scrolling.md), and [open penalty ambiguity issue](https://github.com/gbdev/pandocs/issues/578). Pan Docs is community technical synthesis; issue text is evidence of documented uncertainty. Neither establishes this emulator's hardware correctness. [CITED: linked sources]
- **DMG-CPU-B software model:** [Model README and provenance](https://github.com/ajoneil/dmg-timing-spec), [fetcher stages](https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/fetcher.md), and [startup/fine-scroll data](https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/startup-fine-scroll.md). The README presents a gate-level specification derived from the public DMG-CPU-B netlist, says dynamic figures come from msinger's public simulation, records substantial AI assistance, and says emulator output was not used as hardware truth. The fetcher page also states that external VRAM timing is assumed. Treat its stage/timestamp findings as a model reference for GabbaBoy's declared software contract, never official Nintendo documentation, measured PPU-bus data, or general DMG/CGB truth. [CITED: linked sources]
- **Security authority:** [ASVS overview](https://asvs.owasp.org/) and versioned [V1](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x10-V1-Encoding-and-Sanitization.md)/[V2](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x11-V2-Validation-and-Business-Logic.md) source. [CITED: linked sources]
- **Lookup method:** Identity-checked OpenGSD runtime. The research-plan seam selected `websearch` for model provenance and `jina` for direct-source questions; no Jina tool was available, so built-in web access opened the model's public README and raw source files. The confidence seam rates `websearch` LOW and `websearch --verified` MEDIUM. Model guidance is therefore cited at the source and not elevated to verified hardware claims. No package registry lookup was needed because no external package is recommended. [VERIFIED: this session's runtime/research-plan/classify-confidence tool output]

**Confidence breakdown:** Standard stack and current code seams are directly inspected. Architecture is HIGH for the existing ownership/coordinator patterns and MEDIUM for the proposed modeled stage/startup contract. The external DMG model's stated provenance/data are MEDIUM cited evidence about what that model reports, while its relation to physical silicon remains unqualified. Overall MEDIUM is appropriate for planning. No implementation test, admission, build or hardware success is claimed.

**Valid until:** refresh at Phase 26 planning/execution if Phase 25 changes control contracts or the core/state baseline changes; otherwise refresh external sequencing guidance within seven days. This is a research-maintenance recommendation.
