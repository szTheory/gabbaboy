# Phase 27: Window and Object Timing — Research

**Researched:** 2026-12-05
**Domain:** Supported DMG window/object fetch, composition and transfer boundaries
**Confidence:** MEDIUM
**Refresh scope:** Source/documentation research only; no renderer edits, builds, product tests or historical ROM execution.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

Implementation decisions copied verbatim from the newer phase context. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:14-40]

<!-- DATA_231f9a7d_START -->
### Scope and evidence boundary
- Use exactly the four pinned Mooneye timing ROMs already authorized by D-297; keep the five Mealybug image cases excluded with their recorded reasons. Keep author-attested suite expectations, project-owned controls, and GabbaBoy software output distinct.
- Author independent expected pixels and event tables before changing renderer behavior. Never derive expectations from the renderer under test. Preserve existing failures and timeouts as failures; do not enlarge budgets or claim hardware equivalence.
- Do not add fixtures, contact authors, run physical hardware, change CGB timing, or replay v0.4 evidence.

### Window support
- Build ordinary window entry/restart on the existing background FIFO and shared dot loop. Flush stale background pixels and restart the fetch source while preserving visible output position and unrelated object metadata.
- Support only window and WX/toggle edge cases that have independent expected behavior and source-backed controls. Follow the conservative research recommendation for unsettled complex WX/toggle edges: label them unsupported rather than guess.
- Retain any window condition or line-progress latch needed to reproduce supported behavior after save/load; do not recompute a past event from current registers.

### Object composition and timing
- Fetch object bytes into bounded instance-owned progress/metadata. Use raw color index zero for transparency and nonzero raw background indices for background priority, regardless of palette shade.
- Resolve object rank before applying the winning object's behind-background flag: smaller X wins on DMG and OAM order breaks ties. A lower-ranked object does not show through when the winner is hidden by nonzero background.
- Advance object fetch work on the existing emulated timeline. Keep mode 0 output-driven; do not use a fixed deadline or a summed per-object penalty. The 160th visible emission and the single mode transition own all HBlank, STAT, LY, and CPU access observations.
- Preserve line cadence while transfer stalls shorten HBlank. Do not claim dot-level ordering where the admitted suite only observes M-cycle windows.

### State and implementation shape
- Reuse the fixed background FIFO, per-instance PPU fields, existing coordinator/mode setter, explicit state descriptors, and validate-before-apply loader. Add bounded object/window fields only where required by controls and continuation.
- Extend the unreleased v0.5 state format already advanced to 2/2 by D-298 with Phase 27's complete fields before the first protected merge. Do not publish an intermediate Phase 26-only state schema or add another version break within this milestone; reject older released 1/1 states as already specified.
- Keep core implementation in portable C17 with fixed storage and no new dependency, scheduler, global scratch state, image library, or adapter timing path.

### Verification
- Use original project-owned guests, independent expected pixel/event tables, causal negative controls, public save/load continuation forks, and focused PPU/state/DMA tests. Every deliverable gets an automated check and a negative control.
- Run focused phase checks during implementation. Reserve the integrated cross-platform suite for Phase 28's exact final head and the protected PR route; do not refresh Phase 25's historical ROM run.
- No gameplay, image-reading, or physical-hardware action is required from the owner for these software deliverables.
<!-- DATA_231f9a7d_END -->

### the agent's Discretion

No separate discretion section is specified. Routine field layout, case names and decomposition remain implementation choices within the locked decisions; neither compatibility nor conservative support policy needs a new owner decision. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:14-42]

### Deferred Ideas (OUT OF SCOPE)

Copied verbatim from context. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:73-76]

<!-- DATA_09bea452_START -->
- Complex WX/toggle edge behavior without independent, source-backed expected observations.
- Physical DMG hardware qualification, new external fixture searches, Mealybug screenshots, and any CGB timing changes.
<!-- DATA_09bea452_END -->
</user_constraints>

## Summary

Phase 26 now provides fetched DMG background/window data and named byte-capture/output observations. Replacing the DMG coordinate FIFO is completed baseline work, not a Phase 27 task. The guarded legacy path remains for CGB and must stay unchanged. [VERIFIED: src/core/gabbaboy.c:3684-3825,3936-3993]

The remaining seams are live object plane reads during composition, computed object delays, and timing qualification around the existing ordinary window reset. Window entry already drops stale BG queue/fetch work while preserving visible output position. Extend this mechanism; unsettled complex WX/toggle effects remain unsupported. [VERIFIED: src/core/gabbaboy.c:3416-3475,3838-3933] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:21-35]

**Primary recommendation:** Add bounded instance-owned object fetch/merge progress to the DMG dot loop, combine fetched raw indices/priority metadata with live palettes at output, and derive one HBlank transition from exactly 160 visible emissions. Complete the approved unreleased 2/2 combined state schema as fields are introduced. Use independent original pixel/event controls, without replaying the historical external corpus. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:26-40]

The state handoff records “4/4 Mooneye execution with 0/4 passes” and “do not replay the external corpus.” Preserve this historical result. Static suite-source reading or successful project controls do not turn it into renderer success. [VERIFIED: .planning/STATE.md:65-75]

## Architectural Responsibility Map

Recommended ownership follows inspected code and locked context. [VERIFIED: src/core/gabbaboy.c:1466-1498,2060-2076,3637-4051,5305-5342] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:21-40]

| Capability | Primary tier | Secondary tier | Rationale |
|---|---|---|---|
| Ordinary window condition/restart/row history | Private DMG PPU | State codec | Changes fetch source and future output |
| Object fetch/rank/pending pixels | Private DMG PPU | State codec | Stalls and queued data must continue exactly |
| Transparency/BG priority/live palette | DMG output stage | Register/bus layer | Resolve raw data at emission |
| Transfer-to-HBlank | Existing mode setter | STAT/readback/bus predicates | One transition controls every observer |
| Half-dot/collision ordering | Machine coordinator | CPU bus dispatch | Preserve existing ordering; no new scheduler |
| Independent expectations | Original C tests and CTest/checkers | Immutable inventory | Expected observations never come from production renderer |
| Display/files/host timing | Existing adapters, unchanged | — | Outside this implementation |

<phase_requirements>
## Phase Requirements

Descriptions are verbatim from requirement definitions. [VERIFIED: .planning/REQUIREMENTS.md:17-19]

<!-- DATA_20edc6a1_START -->
| ID | Description | Research Support |
|---|---|---|
| PPU-04 | The supported DMG path composes background and object FIFO data with the declared palette, transparency, and priority rules, and object fetch work is represented as bounded metadata and dot-driven fetch progress. | Object plane latches and metadata, rank-before-BG truth table, live-palette cutoffs |
| PPU-05 | Fine-scroll discard, window restart, and supported object fetches advance on the existing emulated dot timeline; mode 0 begins after the 160th visible pixel is emitted, without a fixed or additive mode-3 duration formula. | Explicit arbitration, ordinary restart, emission-count and moved-boundary controls |
| PPU-06 | STAT/mode transitions, LY timing, and CPU VRAM/OAM access restrictions follow the same DMG transfer-to-HBlank boundary produced by FIFO progress. | One mode owner, aggregate STAT edge, guest-access matrix, fixed line cadence |
<!-- DATA_20edc6a1_END -->
</phase_requirements>

## Project Constraints (from AGENTS.md)

- Use identity-checked OpenGSD; apply routine hygiene without micro-approval while preserving real scope/resource/phase boundaries. Current phase context governs this work over historical no-v0.5 handoff text. [VERIFIED: AGENTS.md:33-41] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:9-40]
- Keep the original portable core bounded, explicit about ownership/errors and free of hidden globals. Host clock/filesystem/UI/audio/environment work stays in adapters. Prefer small direct code with explained invariants. [VERIFIED: AGENTS.md:59-60]
- Guard ROM/save/state inputs against overflow, truncation, excess allocation/work and partial mutation; serialize explicitly rather than dumping structures. [VERIFIED: AGENTS.md:62]
- Every deliverable gets an automated check and causal negative. Preserve prescribed SUMMARY coverage/UAT closure, immutable boundary-commit facts, plan/review/gap caps, rescope rules, CTest checker registration and final-head qualification once. [VERIFIED: AGENTS.md:42-48]
- Distinguish hardware, suite, original software, differential, metamorphic and private observations. Declare limitations; exclude boot ROMs, commercial/unlicensed fixtures, personal identifiers and secrets from public artifacts. [VERIFIED: AGENTS.md:63-65]
- Require evidence before performance complexity; preserve workload/build/model/output identity. Keep main releasable, required checks/protected review/merge and durable evidence. Inspect current proof before completion claims. [VERIFIED: AGENTS.md:50-55,61,69-71]
- Background automated apps/tests; track and clean only attributable resources, preserve shared services, communicate plainly and continue authorized work. Handle provenance research independently; no owner gameplay/image-reading/hardware action is needed here. [VERIFIED: AGENTS.md:7-24,51,55] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:40]

## Standard Stack

Use portable C17, fixed per-instance storage, existing CMake/CTest and Python-standard-library patterns. No package install is proposed, so package-registry/legitimacy gates are not applicable. No new dependency, scheduler, global scratch, image library or adapter timing path is allowed. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:35,38]

| Component | Existing declaration / observation | Use |
|---|---|---|
| C17 | Quote: target_compile_features(test_ppu PRIVATE c_std_17); C_EXTENSIONS OFF | Existing original core/test target [VERIFIED: tests/CMakeLists.txt:928-931] |
| CMake/CTest + Ninja | Preset quotes: "version": 6; "major": 3, "minor": 25, "patch": 0 | Existing build/test route; no upgrade [VERIFIED: CMakePresets.json:2-8] |
| Local tools | Probes: CMake 4.4.3; Ninja 1.13.2; Apple Clang 21.0.0; Python 3.15.2 | Availability observations only, not platform compatibility claims [VERIFIED: version probes, 2026-12-05] |
| Python standard library | Existing imports use standard modules | Existing bounded repository controls [VERIFIED: tests/scripts/verify-ppu-fixtures.py:3-29] |

## Architecture Patterns

### System architecture diagram

Recommended flow preserves existing coordinator, DMG branch and mode consumers. [VERIFIED: src/core/gabbaboy.c:1466-1498,2060-2076,3684-4051,4286-4291]

~~~mermaid
flowchart TD
  A[Guest execution and register writes] --> B[Shared half-dot coordinator]
  B --> C[DMG dot]
  C --> D{Next work?}
  D -->|Window| E[Flush BG and reset source]
  D -->|Object| F[Fetch handoff, latched planes, metadata merge]
  D -->|BG| G[Existing map/plane stages]
  E --> H[Bounded fetched BG and OBJ data]
  F --> H
  G --> H
  H --> I{Emit?}
  I -->|Wait| C
  I -->|Yes| J[Raw rank/priority then live palette]
  J --> K{160 visible outputs?}
  K -->|No| C
  K -->|Yes| L[Single mode transition]
  L --> M[STAT, readback and CPU access]
  N[Independent original pixel/event tables] --> O[Comparisons and causal controls]
  J --> O
  M --> O
~~~

No external-ROM execution entry point belongs in the focused route. Integrated qualification remains Phase 28's exact-head gate; historical Phase 25 execution is not refreshed. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:39]

### Current code seams and responsibilities

Next actions are recommendations derived from current code/context, not existing feature claims. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:21-39]

| Location | Current behavior | Next action |
|---|---|---|
| Core 3684–3792 | DMG map/plane stages latch bytes and push raw indices | Reuse BG capture, integrate object arbitration [VERIFIED: src/core/gabbaboy.c:3684-3792] |
| Core 3795–3825, 3937–3993 | DMG returns before legacy CGB path | Keep new progress DMG-only; preserve CGB/compat timing [VERIFIED: src/core/gabbaboy.c:3795-3825,3937-3993] |
| Core 3885–3918 | Fine-scroll startup and ordinary window queue/latch/source reset | Qualify restart progress without rebuilding source retention [VERIFIED: src/core/gabbaboy.c:3885-3918] |
| Core 3416–3475 | Object planes read live; rank precedes BG priority and palette | Replace DMG live reads with fetched data/metadata, preserve order [VERIFIED: src/core/gabbaboy.c:3416-3475] |
| Core 3838–3882 | Tile/attribute refresh and computed scalar stall | Replace DMG use with bounded fetch steps, preserve legacy branch [VERIFIED: src/core/gabbaboy.c:3838-3882] |
| Core 3927–3933 | Private raw-output observer and visible-X increment | Reuse for distinct emission/count/timestamp checks [VERIFIED: src/core/gabbaboy.c:3927-3933] |
| Core 3886–3888, 3933 | Completion flag on final output, mode change next dot | Explicit last-output/first-mode-0 independent expectation [VERIFIED: src/core/gabbaboy.c:3886-3888,3933] |
| Core 1466–1498, 2060–2076 | One mode/STAT owner; mode-derived CPU locks | Test moved boundary through those consumers, no duplicate deadline [VERIFIED: src/core/gabbaboy.c:1466-1498,2060-2076] |
| Core 3997–4051, 4286–4291 | Line cadence and DMA/PPU ordering already owned | Shorten HBlank, keep line cadence/collision order [VERIFIED: src/core/gabbaboy.c:3997-4051,4286-4291] |
| Core 633–641, 1043–1051, 4657–4693, 4993–5029 | BG descriptors and model-aware scalar/relational bounds exist | Extend complete OBJ/window state and its controls [VERIFIED: src/core/gabbaboy.c:633-641,1043-1051,4657-4693,4993-5029] |

### Source-of-truth values

Values below are quoted verbatim from files opened this refresh. No new object-stage values or wire IDs are invented. [VERIFIED: src/core/gabbaboy.c:158-173,797-798]

<!-- DATA_af71c420_START -->
~~~c
#define GBB_HALF_DOTS_PER_DOT 2u
#define GBB_DOTS_PER_LINE 456u
#define GBB_LINES_PER_FRAME 154u
#define GBB_DMA_BYTE_PERIOD_HALF_DOTS 8u
#define GBB_LINE_OBJECT_LIMIT 10u
#define GBB_PPU_FIFO_CAPACITY 16u
enum {
    PPU_FETCH_STAGE_MAP_ADDRESS = 0,
    PPU_FETCH_STAGE_MAP_DATA,
    PPU_FETCH_STAGE_LOW_ADDRESS,
    PPU_FETCH_STAGE_LOW_DATA,
    PPU_FETCH_STAGE_HIGH_ADDRESS,
    PPU_FETCH_STAGE_HIGH_DATA,
    PPU_FETCH_STAGE_DRAIN,
    PPU_FETCH_STAGE_PUSH
};
#define GBB_STATE_FORMAT_VERSION 2u
#define GBB_STATE_BEHAVIOR_VERSION 2u
~~~
<!-- DATA_af71c420_END -->

Existing latch names are also real definitions, not proposals. [VERIFIED: src/core/gabbaboy.c:633-641]

<!-- DATA_087fbd21_START -->
~~~c
    uint16_t ppu_fetch_map_address;
    uint8_t ppu_fetch_map_row;
    uint8_t ppu_fetch_tile;
    uint16_t ppu_fetch_low_address;
    uint8_t ppu_fetch_low_data;
    uint16_t ppu_fetch_high_address;
    uint8_t ppu_fetch_high_data;
    uint8_t ppu_fetch_source;
    uint8_t ppu_fetch_source_cursor;
~~~
<!-- DATA_087fbd21_END -->

### Window, object and boundary recommendations

**Window:** Pan Docs describes queue/fetch reset at entry and retained vertical history with complex WX/toggle effects. This is model guidance, not fresh DMG-CPU-B measurement. Follow conservative ordinary support; complex prose is not authority to implement unqualified edge behavior. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md] [CITED: https://github.com/gbdev/pandocs/blob/c09ba98eb7436ce99e6966b3f8365c353992649a/src/Window.md] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:21-24,75-76]

Use distinct BG/window rows to discriminate stale queue, wrong source and wrong history. Assert reset action, first window output, visible-X continuity and retained row. Current window tests explicitly say they “do not claim restart/stall timing”; preserve their source-retention checks and add independent timing tables. [VERIFIED: tests/test_ppu.c:1359-1380,1542-1599]

**Objects:** Add conceptual selected identity, row/address/plane latches, fetch substep and pending raw pixels with rank/palette/behind-BG metadata, all instance-owned and bounded. These are responsibilities, not proposed field names. Each continuation fact needs a causal omission control. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:27-35,38]

Resolve transparency/rank before applying the winner's BG flag. A nonzero raw BG index can map to shade zero and still hide a behind-BG object; lower-ranked objects must not leak through. Locked rank is smaller X then OAM order, corroborated by Pan Docs. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:27-28] [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/OAM.md]

Specify BG/OBJ fetch ownership per dot. Current BG advancement occurs before scalar-stall decrement, so merely labeling that counter as object state retains the shortcut. Independently establish when BG waits, progresses and resumes around each supported fetch. [VERIFIED: src/core/gabbaboy.c:3895-3924] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:29-30]

Static pinned sprite source contains clipped/offscreen, overlap, separated/reversed and right-edge observations. It informs supported original controls only: no replay, all-subcase pass claim or universal edge support follows. CPU-observation windows do not establish every internal dot. [CITED: https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:17-19,29-30,39]

**Invariants:** only visible output advances X; exactly 160 distinct coordinates emit once; wait/discard/refill work does not count. Ordinary reset drops BG source facts without erasing output position/unrelated OBJ metadata. Each supported object progresses once. One mode transition owns readback/STAT/CPU unlock; longer transfer shortens HBlank without changing line/LY cadence. Save/load retains restart/object history; reset/LCD-off clears it coherently. These are prescriptions from the locked contract. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:22-39]

**State:** retain the quoted 2/2 tokens. Extend descriptors, bounds, pins, census and docs for the complete unreleased schema in each implementation slice; preserve released 1/1 refusal. No additional version break or owner approval is due. The loader checks tokens before body application and validates content before mutation. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:34] [VERIFIED: src/core/gabbaboy.c:5305-5342]

## Don't Hand-Roll

| Problem | Avoid | Reuse | Basis |
|---|---|---|---|
| Time/HBlank | New scheduler or deadline formula | Existing dot loop/mode setter | [VERIFIED: src/core/gabbaboy.c:1466-1482,3885-4051] |
| BG renderer | Reimplementing fetched BG capture | Current raw FIFO plus bounded OBJ progress | [VERIFIED: src/core/gabbaboy.c:3684-3792,3927-3933] |
| State migration | Reinterpreting released states or another bump | Approved combined unreleased 2/2 schema | [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:34] |
| Oracles | Production-generated goldens | Original independent pixel/event tables and causal controls | [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:18,38] |
| Qualification | Image pipeline or historical ROM replay | Historical ledger and focused original controls | [VERIFIED: .planning/STATE.md:65] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:39] |

## Runtime State Inventory

Scoped private-representation refactor inventory, not an audit of unrelated services/user files. [VERIFIED: src/core/gabbaboy.c:633-641,1043-1051,5305-5342]

| Category | Scoped observation | Action |
|---|---|---|
| Stored data | Existing BG descriptors and quoted 2/2 tokens | Extend combined schema/bounds/pins/docs; preserve old-state refusal, no migration [VERIFIED: src/core/gabbaboy.c:797-798,1043-1051,5310-5316] |
| Live service config | No service operation proposed; no service inventory probed | None in recommended core-only route; no global absence claim |
| OS-registered state | No registration operation proposed | Keep adapters unchanged [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:35,60] |
| Secrets/env vars | No new credential/environment feature proposed | Keep environment outside core, no secret migration [VERIFIED: AGENTS.md:59,65] |
| Build artifacts | Affected executable/report definitions depend on source/schema | Rebuild touched targets during implementation; current schema proof only, no historical replay [VERIFIED: tests/CMakeLists.txt:928-947,5521-5535] |

## Common Pitfalls

- **Old baseline planning:** raw BG FIFO/output observation already exist; reuse them. [VERIFIED: src/core/gabbaboy.c:3684-3792,3927-3933]
- **Scalar delay in disguise:** reject constant-object/fixed-boundary substitutes with independent progress controls. [VERIFIED: src/core/gabbaboy.c:3838-3882] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:29]
- **Pixels presented as timing:** current window data checks exclude restart timing; add first-output and HBlank timestamp expectations. [VERIFIED: tests/test_ppu.c:1378-1380]
- **Shade masking:** use nonidentity palettes and rank-before-BG truth tables. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:27-28]
- **One-dot boundary drift:** last output sets a flag; next dot changes mode. Observe both and actual CPU accesses. [VERIFIED: src/core/gabbaboy.c:3886-3888,3931-3933]
- **Model/state leakage:** preserve DMG guards, model-aware validation and per-slice continuation evidence. [VERIFIED: src/core/gabbaboy.c:3795-3825,3937-3993,4657-4688,5024-5029] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:33-34,38]
- **Historical result relabeling:** original-control success leaves 4/4 executed and 0/4 passed unchanged. [VERIFIED: .planning/STATE.md:65]

## Code Examples

Existing raw-output seam, verbatim; not a fetched-object feature claim. [VERIFIED: src/core/gabbaboy.c:3927-3933]

<!-- DATA_3b761ed0_START -->
~~~c
    const uint8_t raw_background = m->ppu_fifo[m->ppu_fifo_head];
    m->ppu_fifo_head = (uint8_t)((m->ppu_fifo_head + 1u) % GBB_PPU_FIFO_CAPACITY);
    --m->ppu_fifo_count;
    const unsigned pixel_at = (unsigned)m->ly * GBB_FRAME_WIDTH + m->ppu_output_x;
    ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_OUTPUT, m->ppu_output_x, raw_background);
    m->frame_working[pixel_at] = ppu_pixel_shade(m, m->ppu_output_x, raw_background);
    if (++m->ppu_output_x == GBB_FRAME_WIDTH) m->ppu_transfer_complete = 1u;
~~~
<!-- DATA_3b761ed0_END -->

Existing palette lookup, retained after raw-index priority resolution. [VERIFIED: src/core/gabbaboy.c:3459-3461]

<!-- DATA_19c8a2f7_START -->
~~~c
static uint8_t ppu_palette_shade(uint8_t palette, uint8_t color) {
    return (uint8_t)((palette >> (color * 2u)) & 3u);
}
~~~
<!-- DATA_19c8a2f7_END -->

Private backing-VRAM injection “does not advance time and does not alter guest CPU bus permissions.” Use it for latch/reread controls; actual CPU bus accesses must prove permission boundaries. [VERIFIED: src/core/gabbaboy_test.h:42-45]

## State of the Art

| Earlier assumption | Current baseline/direction | Evidence |
|---|---|---|
| DMG coordinate FIFO needs replacement | Raw fetched BG data implemented | [VERIFIED: src/core/gabbaboy.c:3684-3792,3927-3933] |
| Emission observer missing | Private raw-output event exists | [VERIFIED: src/core/gabbaboy.c:3931] |
| All pixels fetched | OBJ planes still live; replace DMG use | [VERIFIED: src/core/gabbaboy.c:3441-3442] |
| State decision unresolved | Current 2/2 plus complete combined-schema policy | [VERIFIED: src/core/gabbaboy.c:797-798] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:34] |

Pan Docs penalty ambiguity remains open. Prose totals are not a complete executable specification; claim only independently controlled supported software behavior. [CITED: https://github.com/gbdev/pandocs/issues/578] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:18,30]

## Assumptions Log

| # | Claim | Section | Risk |
|---|---|---|---|
| — | No claims tagged ASSUMED; exact unmeasured substeps are gaps, not invented facts | Open Questions | No new owner confirmation implied |

Previous complex-edge and state-version questions are settled by conservative exclusion and combined 2/2 policy. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:23,34,75-76] [VERIFIED: src/core/gabbaboy.c:797-798]

## Open Questions (RESOLVED)

These planning questions are resolved at the supported-software-contract level. Their independent event/pixel tables remain required deliverables before renderer edits; they do not assert an exact hardware-dot trace. The separate spec-less edge-probe rows in `27-SOURCE-AUDIT.md` remain unresolved and explicitly flagged.

1. **Supported object handoff — RESOLVED:** Plan 27-01 authors the single-object stage/pixel/event table before renderer changes; Plan 27-03 extends it only for independently specified overlap, alignment, and clipped cases. The accepted source material guides the model but does not establish unmeasured hardware dots. No historical ROM replay is required. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:18,29-30,39] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-01-PLAN.md; .planning/phases/GB-27-window-and-object-timing/27-03-PLAN.md]
2. **Minimum continuation facts — RESOLVED:** Add only fields required by the independent object/window stage and public-cut tables; each introduced field gets a descriptor, scalar/relational validation and a causal omission/refusal check. Plan 27-06 completes the public fork inventory and Plan 27-07 pins the final combined 2/2 schema under D-298. No second format break or new owner policy decision is needed. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:24,33-34,38] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-06-PLAN.md; .planning/phases/GB-27-window-and-object-timing/27-07-PLAN.md]
3. **Ordinary restart timing — RESOLVED:** Support the ordinary window source reset only through an independently authored table that records restart origin, first window output, preserved output X/object metadata and the moved HBlank boundary. Complex WX/toggle edges without independent source-backed controls remain unsupported. [VERIFIED: tests/test_ppu.c:1378-1380] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:22-24] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-04-PLAN.md]

## Environment Availability

Only read-only/source and version probes ran; no build/app/guest process launched. [VERIFIED: refresh invocations, 2026-12-05]

| Dependency | Required by | Available | Version | Fallback |
|---|---|---|---|---|
| Compiler | Existing core/tests | Yes | Apple Clang 21.0.0 | Existing protected CI route |
| CMake | Existing build/test route | Yes | 4.4.3 | Existing minimum-version lane |
| Ninja | Existing preset | Yes | 1.13.2 | Existing direct CMake |
| Python | Existing controls | Yes | 3.15.2 | Existing CI interpreter, no package |
| External ROM execution | Not required here | Historical replay prohibited | Historical evidence only | Independent original controls |

Version observations do not establish untested platform compatibility. No install is proposed. [VERIFIED: version probes, 2026-12-05] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:35,38-40]

## Validation Architecture

Explicit configuration quotes: "nyquist_validation": true and "security_enforcement": true. No product tests ran in this refresh. [VERIFIED: .planning/config.json:24,48]

### Test Framework

| Property | Value |
|---|---|
| Framework | Existing C17 executables, CTest and Python stdlib [VERIFIED: tests/CMakeLists.txt:928-947,5521-5535] |
| Config/inventory | Context names "tests/CMakeLists.txt" and "tests/expected-tests.txt" as the existing seams [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:50] |
| Quick run | Focused command below; constructed from registered names, not run/timed here |
| Full phase gate | New scoped cases/negatives plus affected PPU/state/DMA/model checks; full integrated cross-platform run reserved to Phase 28 exact head [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:38-39] |

Real names quoted from registrations: "ppu_fetch_window", "ppu_fetch_palette", "ppu_fetch_startup", "ppu_fetch_fifo", "ppu_fetch_partition", "frame_composition_sprites", "frame_composition_priority", "ppu_timing_fetch", "ppu_timing_modes", "ppu_timing_stat", "state_fetch_tracer", "state_semantic_bounds"; preset "phase1". Fetch ceilings are TIMEOUT 60, so aggregate sub-30-second runtime is not established. [VERIFIED: tests/CMakeLists.txt:932-943,5353-5356] [VERIFIED: CMakePresets.json:17]

~~~sh
ctest --preset phase1 -R '^(ppu_fetch_(window|palette|startup|fifo|partition)|frame_composition_(sprites|priority)|ppu_timing_(fetch|modes|stat)|state_fetch_tracer|state_semantic_bounds)$' --output-on-failure --no-tests=error
~~~

Existing controls include hand-derived raw-stage tables, live BGP cutoff, before/after startup sampling, window byte retention, public state cuts and omissions. Extend rather than recreate; existence is not fresh pass evidence. [VERIFIED: tests/test_ppu.c:29-40,748-845,1323-1380,1542-1615] [VERIFIED: tests/test_state_codec.c:693-738] [VERIFIED: tests/CMakeLists.txt:5521-5535]

### Phase Requirements → Test Map

Prescribed new controls, not implemented tests or claimed passes. New names/fields remain planner-owned; expectations precede renderer changes. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:18,38]

| Requirement | Independent observation | Type/analog | Causal negative | Command/existence |
|---|---|---|---|---|
| PPU-04 | OBJ low/high remain latched after backing changes | C stage/pixel test; BG plane/injection analog | Reread plane at output or omit latch | New individual test_ppu case; Wave 0 |
| PPU-04 | Raw transparency, BG nonzero priority, X/OAM rank before winner's flag | Original guest truth table/nonidentity palettes | Shade priority, wrong tie or lower-rank leak | Extend sprite/priority analog |
| PPU-04/05 | OBP/BGP guest write changes independent output cutoff through stalls | Bus/raw/palette table | Palette at fetch or stale output palette | New OBJ/stall cutoff; palette analog |
| PPU-05 | Ordinary restart drops stale BG, preserves X/OBJ/history | Nonuniform guest and event table | Skip flush, stale cursor, reset X, lost history | Extend window; new timing pair |
| PPU-05 | Supported overlap/tile/declared clipped-edge work varies with handoff | Independent stage/wait/output table | Constant OBJ delay, fixed HBlank, duplicate fetch | New focused progress tests; no ROM runner |
| PPU-05 | Exactly 160 distinct outputs, then completion | Existing observer + independent count/timestamp | Enqueue/discard completion, duplicate/early output | New output/boundary controls |
| PPU-06 | Mode/STAT/CPU VRAM/OAM read/write agree at shifted boundary | Original guest bus-phase matrix | Old fixed end or early/late unlock/IRQ | New shifted matrix; timing/lock analog |
| PPU-06 | Transfer stalls preserve LY/LYC/next-line cadence | Guest reads + event table | Extend line or independently retime coincidence | Extend modes/STAT/partition |
| State acceptance | Public restart/object wait/plane/merge cuts continue identically | Existing tracer/forks/census/omission route | Omit new fact; CRC-valid hostile relation rejected unchanged | Extend forks/omissions/semantic bounds |

### Sampling Rate

Per task, run its positive/causal-negative pair, touched fetch/composition checks and applicable state bounds. Per wave, run affected focused PPU/state/DMA/model groups within measured existing ceilings. The phase gate requires scoped controls and continuation mapping; integrated exact-final-head qualification remains Phase 28. No corpus replay, larger budget or owner gameplay checkpoint follows. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:18,38-40]

### Wave 0 Gaps

- Author independent object/restart/boundary tables with event origin, raw data, coordinate, fetch step and relevant guest access.
- Register new focused positives/negatives in CMake/inventory; reuse current output/injection seams and add bounded object-stage observation only where needed.
- Add complete descriptors, scalar/relational validation, census/pin/doc updates and each new fact's omission control in its implementation slice. Public cuts must witness intended progress.
- Preserve existing startup/BG/window-data/CGB controls, conservative edge exclusion and historical ledger outcomes.

These are implementation gaps inferred from remaining shortcuts and locked requirements, not missing-metadata compatibility claims. [VERIFIED: src/core/gabbaboy.c:3416-3475,3838-3933] [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:21-40]

## Security Domain

Guest bytes/hostile states drive bounded instance-owned arrays/progress. The loader checks version/identity/size/content before apply. Preserve this transaction. [VERIFIED: src/core/gabbaboy.c:5305-5342]

ASVS 5.0.0 is a web-application/service standard, not native-core certification. Its V2 Validation and Business Logic category offers bounds/related-value analogies; do not reuse old V2-authentication numbering. [CITED: https://asvs.owasp.org/] [CITED: https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x11-V2-Validation-and-Business-Logic.md]

| ASVS area | Applicability | Control |
|---|---|---|
| ASVS 5 V2 validation | By analogy | Bounds and stage/count/address consistency before apply |
| Authentication/session/access control | No web identity/session introduced | No new framework; preserve ownership |
| Cryptography | No new crypto feature | Preserve existing identity/integrity behavior |

Applicability is a native-scope recommendation, not full ASVS audit. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:33-35] [CITED: https://asvs.owasp.org/]

| Threat | STRIDE | Mitigation/negative |
|---|---|---|
| Malformed queue/slot/address/future-stage bytes | Tampering / denial of service | Scalar/relational bounds; CRC-valid rejection unchanged |
| Repeated same-X/restart prevents progress | Denial of service | Bounded explicit steps/public budgets; no-progress control |
| Rejected load partly mutates receiver | Tampering | Validate-before-apply; compare state/output after refusal |
| Shared latch/scratch leaks across instances | Information disclosure / tampering | Per-instance fields, interleaved control and omission evidence |

These are prevention targets, not discovered exploits. [VERIFIED: AGENTS.md:59,62] [VERIFIED: src/core/gabbaboy.c:4993-5029,5305-5342]

## Sources

### Primary local evidence

Current core and tests cited above were opened this refresh, including fetched BG/output, ordinary reset, remaining object shortcuts, mode/bus owners, state schema and validation. Current context is copied verbatim; state handoff preserves historical results. These are source observations, not new product-test passes. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:14-40,73-76] [VERIFIED: .planning/STATE.md:65-75]

### Primary external evidence — MEDIUM confidence

- [Pan Docs FIFO](https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md): reset/fetched data/output and timing uncertainty. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md]
- [Pan Docs OAM](https://raw.githubusercontent.com/gbdev/pandocs/master/src/OAM.md): rank/masking. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/OAM.md]
- [Pinned Window](https://github.com/gbdev/pandocs/blob/c09ba98eb7436ce99e6966b3f8365c353992649a/src/Window.md): history/complex edges; direct text fetch after browser fetch failed, no image fetched. [CITED: https://github.com/gbdev/pandocs/blob/c09ba98eb7436ce99e6966b3f8365c353992649a/src/Window.md]
- [Penalty ambiguity](https://github.com/gbdev/pandocs/issues/578): unresolved synthesis, not normative trace. [CITED: https://github.com/gbdev/pandocs/issues/578]
- [Pinned sprite source](https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s): static source only, no replay or changed outcome. [CITED: https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s]
- [ASVS official](https://asvs.owasp.org/) and [5.0.0 V2](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x11-V2-Validation-and-Business-Logic.md): stable release and category applicability. [CITED: https://asvs.owasp.org/]

## Metadata

| Area | Confidence | Reason |
|---|---|---|
| Standard stack | MEDIUM | Declarations/tool probes, no build |
| Architecture/code seams | MEDIUM overall; direct readings verified | Post-Phase-26 source inspected; new OBJ progress not implemented |
| Timing/model | MEDIUM | Primary guidance, independent supported controls still required; no hardware measurement |
| Validation | MEDIUM | Concrete analogs mapped, new Phase 27 tests remain to implement |

Identity-checked runtime reported OpenGSD 1.24.0. Research-plan selected websearch; stale digests were refreshed. The confidence seam returned MEDIUM for official-source-verified websearch; cached digests use that tier. Configured agent skills were empty, project skill directories absent and graphify disabled. [VERIFIED: runtime/research-plan/confidence/skill/graph outputs, 2026-12-05]

**Valid until:** Recheck affected source after implementation/context changes; freshness never authorizes replay. Ready for planning does not mark Phase 27 requirements complete. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md:4,18,39]
