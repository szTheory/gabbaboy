# Phase 27: Window and Object Timing — Research

**Researched:** 2026-12-03
**Domain:** DMG window/object fetch progress, composition, and transfer boundaries
**Confidence:** MEDIUM
**Scope:** Research only; no implementation, builds, tests, fixture execution, or commit performed.

<user_constraints>
## User Constraints

No Phase 27 CONTEXT was supplied by phase initialization. The following Phase 27 acceptance text is copied verbatim from the active roadmap, read this session. [VERIFIED: .planning/ROADMAP.md:69-80]

<!-- DATA_c86f2a10_START -->
> **Goal**: Supported DMG window/object cases produce their expected pixels and variable transfer boundaries through fetch progress on the shared timeline.
>
> **Depends on**: Phase 26
>
> **Requirements**: PPU-04, PPU-05, PPU-06
>
> **Plan cap**: 10
>
> 1. Independent project-owned window/object/register-write cases match the declared transparency, palette, and priority rules using fetched background/object data. No Mealybug screenshot is treated as admitted evidence.
> 2. Fine-scroll discard, window restart, and supported object fetch stalls produce the expected variable mode-3 duration, and HBlank starts after exactly 160 visible outputs. Negative controls reject fixed-duration or constant per-object substitutes.
> 3. STAT interrupts, mode readback, LY timing, and CPU VRAM/OAM access agree at the observed transfer-to-HBlank boundary, including cases where window/object work moves that boundary.
> 4. Window and object fetch continuation fields are serialized and validated when introduced, and unsupported edge/model behavior remains explicit rather than inferred from unrelated fixture passes.
<!-- DATA_c86f2a10_END -->

D-297 supersedes the earlier nine-case stop. It requires four pinned Mooneye timing ROMs, excludes five Mealybug image cases, requires independent project-owned pixel/timestamp expectations and causal negative controls, and preserves state-compatibility, CGB, archive, review and protected-merge boundaries. Its explicit restriction is: "Those expectations must not be derived from the renderer under test." [VERIFIED: .planning/context/DECISIONS.md:1132-1140]

No Phase 27 discretion/deferred section exists in the received context; do not invent locked choices. Use the existing core and test stack; derive concrete fetch progress from source-backed expectations. No new fixture search, author contact, physical-console test, CGB timing rewrite, or v0.4 replay is authorized by D-297. [VERIFIED: .planning/context/DECISIONS.md:1134-1140]
</user_constraints>

## Summary

Use Phase 26's real background FIFO as the base, add a bounded object-pixel queue and explicit object fetch progress, and reset/refill the background fetcher when the window starts. Preserve the existing machine clock, bus dispatch and single mode-transition owner. This recommendation follows the current source's separation between transfer progress, composition and mode transitions, plus Pan Docs' fetched-data model; it does not assert complete hardware sequencing. [VERIFIED: src/core/gabbaboy.c:3518-3678] [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md]

The required sprite ROM includes clipped/offscreen and overlapping-object timing that the baseline's negative-start skip cannot handle. Those failures cannot be deferred while claiming the full corpus passes. [VERIFIED: src/core/gabbaboy.c:3582-3585] [CITED: https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s]

**Primary recommendation:** Build window/object progress into the existing dot loop, retain output-driven HBlank, and prove data, timing and guest bus effects independently. Do not implement a mode-3 deadline or replace the old object formula with another summed penalty formula. [VERIFIED: .planning/REQUIREMENTS.md:17-19]

## Architectural Responsibility Map

These assignments are recommendations inferred from the inspected ownership seams. [VERIFIED: src/core/gabbaboy.c:525-549,1385-1418,1979-1995,3518-3731,4908-4945]

| Capability | Primary tier | Secondary tier | Rationale |
|---|---|---|---|
| Window condition, restart and line bookkeeping | Private core PPU | Native state codec | Changes fetched data and must survive continuation |
| Object selection, tile fetch and pixel merge | Private core PPU | Native state codec | Uses bounded per-instance selection and future output metadata |
| Palette, transparency and priority | Private core PPU output stage | Guest register/bus layer | Resolve fetched indices against the register state at the declared output point |
| Transfer-to-HBlank transition | Private core PPU | STAT and bus predicates | One transition must drive every observable boundary |
| Half-dot ordering | Machine coordinator | CPU bus phase dispatch | Preserve device advancement before guest memory access |
| Independent expectations and negative controls | Project test executables | CTest/checker layer | Expected data cannot be generated by production rendering |
| Presentation | Existing adapter | — | No adapter timing or image-oracle implementation is required |

<phase_requirements>
## Phase Requirements

Descriptions are verbatim from the source requirement definitions. [VERIFIED: .planning/REQUIREMENTS.md:17-19]

| ID | Description | Research support |
|---|---|---|
| PPU-04 | The supported DMG path composes background and object FIFO data with the declared palette, transparency, and priority rules, and object fetch work is represented as bounded metadata and dot-driven fetch progress. | Object queue, composition truth table, independent fetched-plane controls |
| PPU-05 | Fine-scroll discard, window restart, and supported object fetches advance on the existing emulated dot timeline; mode 0 begins after the 160th visible pixel is emitted, without a fixed or additive mode-3 duration formula. | Explicit fetch ownership, offscreen sprite scope, output-count and shifted-boundary controls |
| PPU-06 | STAT/mode transitions, LY timing, and CPU VRAM/OAM access restrictions follow the same DMG transfer-to-HBlank boundary produced by FIFO progress. | Shared mode setter, aggregate STAT edge, exact bus-access and line-length controls |
</phase_requirements>

## Project Constraints (from AGENTS.md)

- Use the installed identity-checked OpenGSD runtime; apply routine planning hygiene without repeated micro-approval. Preserve real scope, resource, phase and milestone boundaries. Existing independent research authorization does not itself start Phase 27 execution. [VERIFIED: AGENTS.md:32-40]
- Keep the core original, portable and bounded, with explicit ownership/error behavior and no hidden globals. Host clock/filesystem/UI/audio/environment work stays in adapters. Prefer small direct code and explain subtle hardware invariants. [VERIFIED: AGENTS.md:58-59]
- Guard ROM/save/state inputs against overflow, truncation, excess work/allocation and partial mutation; use explicit portable serialization. [VERIFIED: AGENTS.md:61]
- Every deliverable needs an automated check with a negative control. Run cheap checks first; use the existing UAT closure checker and block-style SUMMARY coverage schema. Immutable-boundary checks read boundary-commit facts. Do not invent human UAT. [VERIFIED: AGENTS.md:41]
- Preserve plan/review/gap caps, stop and rescope unresolved correctness/security findings, keep checkers in the existing script layer and register them in CTest, and qualify the integrated final head once. [VERIFIED: AGENTS.md:42-47]
- Distinguish hardware, author/differential, metamorphic, regression and private observations. Keep model applicability, exclusions and failure reasons explicit; no boot ROMs, commercial images, unlicensed fixtures, personal identifiers or secret values. [VERIFIED: AGENTS.md:62-64]
- Obtain performance evidence before adding complexity; retain build/model/workload/output identity and measurement context. [VERIFIED: AGENTS.md:60]
- Keep required evidence durable. Run automated apps/tests in the background, track and clean only task-owned resources, preserve shared services, use reviewed phase PRs and current protected checks, and inspect actual evidence before completion claims. [VERIFIED: AGENTS.md:20-22,49-54]
- Keep durable decisions, research navigation, lessons and active roadmap coherent; historical precedent can be superseded. D-297 is the current v0.5 authority over historical no-v0.5 handoff text. [VERIFIED: AGENTS.md:68-70] [VERIFIED: .planning/context/DECISIONS.md:1134-1140]

## Standard Stack

No external package installation is recommended, so no package-legitimacy gate or registry lookup is applicable. Preserve the existing C17/CMake/CTest/Python-standard-library approach required by the active scope. [VERIFIED: .planning/ROADMAP.md:17] [VERIFIED: .planning/REQUIREMENTS.md:42]

| Component | Existing declaration / observed version | Use |
|---|---|---|
| C17 | `target_compile_features(test_ppu PRIVATE c_std_17)` and `C_EXTENSIONS OFF` | Fixed-size per-instance core and original guest controls [VERIFIED: tests/CMakeLists.txt:928-935] |
| CMake/CTest + Ninja | Preset `"version": 6`, minimum `"major": 3, "minor": 25, "patch": 0`; tool probes observed CMake 4.4.3, Ninja 1.13.2 | Existing build/test entry points [VERIFIED: CMakePresets.json:2-8] [VERIFIED: tool version probes, 2026-12-03] |
| Apple Clang | Tool probe observed 21.0.0 | Available local compiler; no new compiler requirement [VERIFIED: tool version probe, 2026-12-03] |
| Python | Tool probe observed 3.15.2 | Existing bounded repository checkers; no third-party parser/test library [VERIFIED: tool version probe, 2026-12-03] |

Do not add a rendering engine, scheduler, image package or generic state framework. Reuse the existing seams below. This is an architectural recommendation grounded in their present responsibilities. [VERIFIED: src/core/gabbaboy.c:3518-3731,3868-3972,4908-4945]

## Architecture Patterns

### System architecture diagram

Recommended flow, derived from the inspected implementation and required fetched-data behavior. [VERIFIED: src/core/gabbaboy.c:2630-2640,3518-3731,3868-3972] [VERIFIED: .planning/REQUIREMENTS.md:16-19]

```mermaid
flowchart TD
  A[Bounded guest execution and register writes] --> B[Shared half-dot coordinator]
  B --> C[PPU dot progress]
  C --> D{Window restart or object work?}
  D -->|Window| E[Reset BG queue and fetch window bytes]
  D -->|Object| F[Wait for fetch handoff, latch object planes, merge metadata]
  D -->|Background| G[Advance BG fetch stages]
  E --> H[Queued fetched pixels]
  F --> H
  G --> H
  H --> I{Discard, wait or emit?}
  I -->|Wait or discard| C
  I -->|Emit| J[Resolve index, priority and live palette]
  J --> K{Visible line complete?}
  K -->|No| C
  K -->|Yes| L[Single mode transition]
  L --> M[STAT edge, mode readback, CPU bus access]
  N[Admitted Mooneye timing ROMs] --> A
  O[Independent project expectations] --> P[Compare pixels, progress and guest bus events]
  J --> P
  M --> P
```

### Component responsibilities and concrete seams

| Source location | Observed behavior | Planning consequence |
|---|---|---|
| Core lines 3225-3251 | Window eligibility is currently `m->ly < m->wy` rejection; pixel lookup computes a live source coordinate | Do not retain live VRAM lookup in the new DMG output path [VERIFIED: src/core/gabbaboy.c:3225-3251] |
| Core lines 3262-3294 | Bounded mode-2 selection snapshots positions/tile/attributes; comment labels DMA-overlap scan placement policy | Preserve selection bounds; qualify fetch-time metadata separately from scan snapshots [VERIFIED: src/core/gabbaboy.c:3262-3294] |
| Core lines 3297-3355 | Object candidates are read from VRAM during composition; transparent candidates are skipped before X/OAM ranking | Replace repeated live reads with fetched object indices/metadata; retain priority ordering [VERIFIED: src/core/gabbaboy.c:3297-3355] |
| Core lines 3536-3561 | Queue holds coordinate slots; quote: `/* Queue bounded screen-pixel slots; shading stays in the common compositor. */` | Phase 27 depends on Phase 26 replacing this representation; re-read the actual Phase 26 result before planning exact field edits [VERIFIED: src/core/gabbaboy.c:3536-3561] |
| Core lines 3565-3661 | One-shot window flag and scalar delay; object delay from tile-position formula | Replace DMG shortcut with restart/fetch progress, leave the existing CGB route guarded [VERIFIED: src/core/gabbaboy.c:3565-3661] |
| Core lines 3623-3678 | Completion flag transitions mode on the following dot; emission increments output count | Make exact final-pixel/transition phase explicit in tests; avoid changing it accidentally [VERIFIED: src/core/gabbaboy.c:3623-3627,3678-3679] |
| Core lines 1385-1418 | One mode setter observes mode changes and recomputes aggregate STAT line | Keep this owner; never schedule an independent HBlank IRQ [VERIFIED: src/core/gabbaboy.c:1385-1418] |
| Core lines 1979-1995, 2598-2619, 2772-2776 | Mode predicates drive CPU memory permission; readback uses stored mode/LY | Change transfer progress and let existing consumers see its result [VERIFIED: src/core/gabbaboy.c:1979-1995,2598-2619,2772-2776] |
| Core lines 3682-3731 | Line progression, window line bookkeeping, mode-2 scan and transfer dispatch share one dot owner | Keep scanline duration independent of transfer stalls [VERIFIED: src/core/gabbaboy.c:3682-3731] |
| Core lines 3966-3971 | DMA and HDMA advance before the PPU dot | Preserve collision ordering; retain existing DMA regression expectations [VERIFIED: src/core/gabbaboy.c:3966-3971] |

The current bounds are verbatim `#define GBB_LINE_OBJECT_LIMIT 10u` and `#define GBB_PPU_FIFO_CAPACITY 16u`; the line clock is `#define GBB_HALF_DOTS_PER_DOT 2u` and `#define GBB_DOTS_PER_LINE 456u`. Preserve bounded storage and the existing timeline. [VERIFIED: src/core/gabbaboy.c:158-163]

### Window restart and sampling

Pan Docs describes clearing the BG FIFO and restarting its fetcher at window entry. Keep color indices in the queue and palette lookup at output. This is documentation-backed guidance, not measured DMG-CPU-B behavior. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md]

Current Window documentation uses a persistent WY-equality condition, not a live LY-greater-than-WY test. It also describes a separate comparison counter, hidden-window line retention, and special WX behavior. Therefore serialize a distinct vertical-condition latch if this behavior is supported; do not derive it from current registers after load. Keep precise support boundaries for restart-after-toggle and WX edge quirks. The exact documentation snapshot read was Pan Docs commit `c09ba98eb7436ce99e6966b3f8365c353992649a`; no linked example image was fetched or admitted. [CITED: https://github.com/gbdev/pandocs/blob/c09ba98eb7436ce99e6966b3f8365c353992649a/src/Window.md]

Recommendation: first pin independent tables for ordinary entry, entry after fine-scroll, hidden-line continuation, WY changed before/after its equality observation, and palette/register writes around restart. Keep any unsettled WX edge as a named software policy with a limitation rather than extrapolating from excluded images. [ASSUMED: exact supported edge-case policy must be settled against Phase 26's implemented semantics and source-backed controls]

### Object fetch and merge

Use selected-object identity, latched row/plane bytes, bounded fetch stage/phase, and pending-pixel metadata. A transparent object index must not replace an opaque queued object. Resolve object-versus-object drawing order before applying the winning object's background-priority flag; do not let a lower-ranked object show through merely because the winner is behind nonzero BG. Smaller X wins on DMG and ties use OAM order. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/OAM.md]

The pinned sprite suite covers X=0, X=1–7, same-position groups, separated/reversed groups, right-edge X=167 and off-right X=168/169. Retain the full ROM; focused guest subcases cannot replace it. [CITED: https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s]

Pan Docs explicitly leaves some object-fetch timing unresolved, and its penalty-summary issue remains open. Use explicit fetch ownership/progress and qualify the cases actually distinguished by the admitted suite. Do not convert prose penalties or the suite's M-cycle observation windows into claimed exact dot-level hardware traces. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md] [CITED: https://github.com/gbdev/pandocs/issues/578]

### Output and boundary invariants

Recommended invariants, inferred from the requirement and existing boundary consumers. [VERIFIED: .planning/REQUIREMENTS.md:17-19] [VERIFIED: src/core/gabbaboy.c:1385-1418,1979-1995,3623-3731]

1. Every visible emission consumes one fetched BG index and at most one aligned OBJ candidate; fine-scroll/window clipping discards do not advance the visible output count.
2. No additional visible output or object work occurs after line completion. A malformed queue is rejected by state validation; queue corruption must not become an early successful HBlank.
3. Window restart discards stale BG pixels and restarts fetch coordinates; it does not reset visible X or erase unrelated object priority metadata.
4. Object fetch wait depends on real fetch progress; consecutive/same-X objects each progress once without duplicating or skipping pixels.
5. Nontransparent BG means a nonzero raw color index, regardless of its mapped shade. OBJ transparency also uses raw color index before palette lookup.
6. The final visible emission and mode transition have an explicit timestamp relationship; STAT, mode readback and CPU bus locks consume that one transition.
7. Stalls shorten HBlank while the line tick stays fixed; they do not defer LY/LYC progression by the stall duration.
8. State forks preserve every fact needed for these future observations; a reset/LCD-off path clears new continuation fields coherently.

## Don't Hand-Roll

| Problem | Avoid | Use instead | Basis |
|---|---|---|---|
| Time and HBlank scheduling | Second PPU clock or end-dot formula | Existing coordinator and mode setter | [VERIFIED: src/core/gabbaboy.c:1385-1400,3868-3972] |
| State encoding | Raw structure dumps or late Phase 28-only fields | Existing explicit field descriptors, scalar and relational validation, validate-before-apply | [VERIFIED: src/core/gabbaboy.c:751-758,850-877,4337-4360,4578-4649,4938-4944] |
| Image expectations | Production-rendered golden refreshes | Original small guest programs and hand-authored expected indices/palette cutoffs | [VERIFIED: tests/test_ppu.c:289-310,359-398] [VERIFIED: .planning/context/DECISIONS.md:1138] |
| New fixture/image dependency | Recreated screenshot admission route | Existing four-ROM runner plus separate independent controls | [VERIFIED: .planning/context/DECISIONS.md:1136-1140] |

## Runtime State Inventory

This is an internal representation refactor with public native-state consequences. The inventory covers the scoped PPU surface, not an audit of unrelated services or user state files. [VERIFIED: src/core/gabbaboy.c:525-549,850-877,4908-4945]

| Category | Items found / scope observation | Required action |
|---|---|---|
| Stored data | Serialized PPU queue, stages, window fields and selected objects; current macros are `#define GBB_STATE_FORMAT_VERSION 1u` and `#define GBB_STATE_BEHAVIOR_VERSION 1u` [VERIFIED: src/core/gabbaboy.c:757-758,850-877] | Apply Phase 26's approved compatibility policy; add descriptors and validators with each representation change. Do not silently reinterpret old state bytes |
| Live service config | No live-service configuration operation is part of this pure core change; no service inventory was probed | No external service mutation proposed; do not claim a machine-wide absence |
| OS-registered state | No application/service registration operation is proposed | No registration migration; keep adapters untouched under the core ownership constraint [VERIFIED: AGENTS.md:58] |
| Secrets/env vars | No new configuration or credentials are needed for the recommended core/test design | Keep environmental behavior in adapters [VERIFIED: AGENTS.md:58,64] |
| Build artifacts | Existing state test executables compile or inspect the core and codec declarations [VERIFIED: tests/test_state_internal.c:1-7] | Rebuild affected executables after field changes; reconcile state census/fork metadata and compatibility expectations, without rewriting historical release bytes |

## Common Pitfalls

| Pitfall | Failure mechanism | Required prevention / warning sign |
|---|---|---|
| Excluding all left-clipped objects | Baseline `left < 0` shortcut conflicts with required sprite-suite inputs | Add pre-visible scheduling controls; a green static frame does not establish X=0 timing [VERIFIED: src/core/gabbaboy.c:3582-3585] [CITED: https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s] |
| Keeping coordinate FIFO entries | Pixels are reread from mutable VRAM during composition | Check object low/high latches independently of final pixels [VERIFIED: src/core/gabbaboy.c:3217-3221,3322-3324,3547-3550] |
| Keeping old BG pixels across window entry | Correct duration with stale pixels | Nonuniform BG/window rows plus exact first-window-pixel assertion [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md] |
| Comparing mapped shade for priority | Palette can make nonzero BG look like shade zero | Raw-index composition truth table and deliberately nonidentity palettes [VERIFIED: src/core/gabbaboy.c:3324-3330,3345-3355] |
| Recomputing WY eligibility from registers | Live comparison loses a prior equality event | Add a persistent condition control, or explicitly exclude the behavior [CITED: https://github.com/gbdev/pandocs/blob/c09ba98eb7436ce99e6966b3f8365c353992649a/src/Window.md] |
| One-dot boundary drift | Baseline sets completion on output, changes mode next dot | Assert final emission and first HBlank observation separately [VERIFIED: src/core/gabbaboy.c:3623-3627,3678-3679] |
| Separate STAT/memory deadlines | Boundary consumers disagree after window/object delay | One source of mode truth; guest accesses across shifted boundary [VERIFIED: src/core/gabbaboy.c:1385-1418,1979-1995,2630-2640] |
| Leaving codec work for Phase 28 | New state saves omit active fetch facts | Field census, fork and hostile-state checks in the same implementation slice [VERIFIED: .planning/ROADMAP.md:27,80] |

## Code Examples

These are existing patterns, quoted verbatim, not proposed enum values or a replacement implementation.

### Palette index extraction

[VERIFIED: src/core/gabbaboy.c:3340-3342]

```c
/* DATA_028a9be7_START */
static uint8_t ppu_palette_shade(uint8_t palette, uint8_t color) {
    return (uint8_t)((palette >> (color * 2u)) & 3u);
}
/* DATA_028a9be7_END */
```

### The current completion phase that tests must discriminate

[VERIFIED: src/core/gabbaboy.c:3624-3627,3678]

```c
/* DATA_afd06591_START */
    if (m->ppu_transfer_complete) {
        ppu_set_mode(m, 0);
        return;
    }
/* ... emission work ... */
    if (++m->ppu_output_x == GBB_FRAME_WIDTH) m->ppu_transfer_complete = 1;
/* DATA_afd06591_END */
```

### Current test names and command grounding

The registered PPU cases are verbatim `frame_composition_bg frame_composition_window frame_composition_sprites frame_composition_priority`, `ppu_timing_modes ppu_timing_stat ppu_timing_lcd ppu_timing_fetch`, and `ppu_timing_partition frame_copy_failures frame_generation_lifecycle`. The DMA lock cases are `dma_vram_lock dma_oam_lock`. These are real existing case names; additional Phase 27 control names are planner-owned proposals. [VERIFIED: tests/CMakeLists.txt:932-935,949-952]

## State of the Art

| Baseline shortcut | Required direction | Evidence |
|---|---|---|
| Coordinate queue plus live pixel lookup | Fetched raw indices and metadata, composited at output | [VERIFIED: src/core/gabbaboy.c:3536-3553,3666-3676] [VERIFIED: .planning/REQUIREMENTS.md:16-18] |
| Per-object computed scalar stall | Dot-driven fetch arbitration, including required offscreen and overlap cases | [VERIFIED: src/core/gabbaboy.c:3607-3617] [CITED: https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s] |
| Fresh LY/WY inequality as complete window model | Explicit condition/restart state and declared edge limitations | [VERIFIED: src/core/gabbaboy.c:3565-3571] [CITED: https://github.com/gbdev/pandocs/blob/c09ba98eb7436ce99e6966b3f8365c353992649a/src/Window.md] |

Pan Docs' overview and detailed fetcher descriptions have unresolved interactions; issue #578 is still open. Treat prose totals as hypotheses for controls, not executable specification. No date of a corresponding GabbaBoy implementation change is claimed. [CITED: https://github.com/gbdev/pandocs/issues/578]

## Assumptions Log

| # | Assumed claim / choice | Section | Risk if wrong |
|---|---|---|---|
| A1 | Exact support policy for complex WX/window-toggle edges remains to be settled against Phase 26's real output and primary sources | Window restart and sampling | Incorrect new hardware claim or unnecessary expansion; choose and document supported cases before locking tasks |

No exact new object-stage timing values, serialized enum values, or compatibility-version increments are invented here. They must come from Phase 26's approved policy, declared source-backed trace tables and the complete admitted sprite test. [VERIFIED: .planning/ROADMAP.md:27,77-80] [CITED: https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s]

## Open Questions

1. **What exact FIFO/state shape will Phase 26 deliver?** This research observes the pre-Phase-26 baseline. Re-read the actual Phase 26 source and approved state compatibility decision before choosing field edits; do not plan against guessed field names. [VERIFIED: src/core/gabbaboy.c:529-545,757-758,3536-3553] [VERIFIED: .planning/ROADMAP.md:27,72]
2. **What exact fetch handoff matches all sprite subcases?** The suite observes CPU intervals, not every internal dot. Use independent event tables and full-ROM refutation; retain explicit limits for unmeasured cancellation/DMA combinations. [CITED: https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s] [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md]
3. **How far do window edge policies extend?** Current primary documentation is richer than the baseline. Preserve required ordinary window/restart controls, explicitly declare unsupported edge/model cases, and avoid acquiring excluded images or new ROMs. This is the only assumed behavior-policy area above. [CITED: https://github.com/gbdev/pandocs/blob/c09ba98eb7436ce99e6966b3f8365c353992649a/src/Window.md] [VERIFIED: .planning/context/DECISIONS.md:1134-1138]

## Environment Availability

Only command/version probes were run. No compiler/build/test process was launched, and available tools do not establish product correctness. [VERIFIED: tool invocations in this research session, 2026-12-03]

| Dependency | Required by | Available | Observed version | Fallback |
|---|---|---|---|---|
| C compiler | Core/project tests | Yes | Apple Clang 21.0.0 | Existing cross-platform CI after local checks |
| CMake/CTest | Existing build/test path | Yes, CMake probe | CMake 4.4.3 | Existing minimum-version lane remains separate |
| Ninja | Existing preset | Yes | 1.13.2 | Existing direct CMake path if needed |
| Python | Existing repository checkers | Yes | 3.15.2 | Existing CI interpreter; no new package |
| External PPU ROM artifacts | Four-case corpus qualification | Not executed or requalified here | Phase 25 authority | Must complete amended Phase 25 admission first |

Tool versions are direct session observations. Fixture prerequisite comes from the active source boundary, not from an assumed tool installation. No additional dependency is proposed. [VERIFIED: tool version probes, 2026-12-03] [VERIFIED: .planning/context/DECISIONS.md:1140]

## Validation Architecture

Validation remains enabled: the configuration declares `"nyquist_validation": true` and `"security_enforcement": true`. No tests were run for this research. [VERIFIED: .planning/config.json:22-24,48-50]

### Test framework and existing reusable controls

| Property | Value |
|---|---|
| Framework | Existing C17 guest executables registered in CTest; no external test framework [VERIFIED: tests/CMakeLists.txt:928-952] |
| Build preset | `"name": "phase1"`, `"generator": "Ninja"`, `"binaryDir": "${sourceDir}/build"` [VERIFIED: CMakePresets.json:5] |
| Quick focused command | `ctest --preset phase1 -R '^(frame_composition_(window|sprites|priority)|ppu_timing_(fetch|modes|stat|partition)|dma_(vram|oam)_lock)$' --output-on-failure --no-tests=error` — composed from the registered names quoted above; runtime was not measured here |
| State scalar check | `ctest --preset phase1 -R '^state_semantic_bounds$' --output-on-failure --no-tests=error`; registration is `add_test(NAME state_semantic_bounds COMMAND test_state_codec state_semantic_bounds)` [VERIFIED: tests/CMakeLists.txt:5276] |
| Integration gate | Focused new controls plus existing PPU/DMA/state/CGB regression groups; full integrated final-head qualification is Phase 28's responsibility [VERIFIED: .planning/ROADMAP.md:27-28,88-93] |

Existing composition controls author expected arrays directly, including clipping, flipped/8x16 objects, palette selection, transparency, X/OAM priority and the line object limit. Existing timing controls check modes, STAT, LCD lifecycle and split runs. Reuse them as regression anchors, then add the discriminating cases below; their existence is not a claim they currently pass. [VERIFIED: tests/test_ppu.c:289-500,558-650]

Existing lock guests probe fixed baseline positions before and after HBlank, with independent expected byte arrays. They are a strong pattern for guest-visible effects, but need variants where window/object work moves the transition. Existing DMA collision tests also observe fetch boundaries and partition equivalence. [VERIFIED: tests/test_dma.c:910-1009,1144-1232]

### Phase requirements → test map

The following are required control designs, not newly implemented tests. Expected results must be hand-authored from independent source/guest timing tables and checked before production implementation changes. [VERIFIED: .planning/context/DECISIONS.md:1138]

| Requirement | Behavior and independent expected observation | Type / location analog | Causal negative control | Runnable check after implementation |
|---|---|---|---|---|
| PPU-04 | Distinct object low/high planes remain latched; fetch stages expose where each read occurs | Focused C white-box observation plus guest output; PPU/state-test analogs | Reread plane at emit or omit one plane latch; pixels and future state must diverge | Register focused fetched-object CTest; exact name chosen by planner |
| PPU-04 | Transparent raw index never masks; X priority then OAM tie; winning behind-BG object masks lower-ranked objects | Original guest, nonidentity palettes, explicit expected pixels | Compare mapped shade instead of raw index; reverse equal-X winner; apply BG priority before OBJ selection | Existing composition group plus new truth-table/control case |
| PPU-04/05 | Midline BGP/OBP writes shift only the declared output cutoff; static queued indices remain unchanged | Guest bus writes + expected first changed pixel and timestamp | Map palette during fetch or relatch VRAM during output | New registered palette-cutoff case |
| PPU-05 | Window entry flushes old BG, preserves output position and uses independent window row progression | Original nonuniform tile rows, entry/hidden-line/register-write matrix | Skip flush, retain old fetch address, reset visible X or recompute prior WY event | Existing window group plus new restart controls |
| PPU-05 | Same-X, same-tile, different-tile, clipped-left, X=0 and right-edge object work | Independent progress table plus complete admitted sprite ROM | Constant per-object delay; skip negative start; duplicate same-X fetch; sum BG/window/object penalties | Focused object progress controls plus full four-case runner |
| PPU-05 | Exactly one emission for each visible coordinate; no early HBlank on FIFO error | Bounded private emission observation + guest frame comparison | Complete on enqueued count, discard count or fixed dot; emit duplicate coordinate | New output-count/negative control CTest |
| PPU-06 | STAT IRQ, mode readback, VRAM/OAM read/write permission change at the shifted boundary | Guest bus phase matrix, existing PPU/DMA observer pattern | Delay IRQ/unlock by one dot or use old fixed end dot | New boundary matrix plus existing STAT/lock tests |
| PPU-06 | LY/LYC and next mode-2 boundary retain fixed scanline cadence as transfer stretches | Source-backed event table and guest reads | Extend entire scanline by object/window delay; independently retime coincidence | Existing partition/mode tests plus shifted-line cases |
| Phase acceptance/state | Save in window restart, pending object selection, low/high fetch and merge; future pixels/mode/bus traces agree | Public save/load fork + focused descriptor checks | Omit one new latch/stage/queue field; recompute from changed registers | Extend existing state fork and semantic-bound groups |

### Wave 0 gaps and sampling

- Re-read Phase 26's actual field/schema decision. Add new phase-specific case registrations, bounded observers and explicit expected trace tables before production changes. Use project-owned guests; do not introduce an image-oracle dependency. [VERIFIED: .planning/ROADMAP.md:27,77-80] [VERIFIED: .planning/context/DECISIONS.md:1138]
- Add emitted-pixel observation if Phase 26 has not already supplied it. Existing mode/fetch events alone cannot prove no duplicate/missing visible emission. Keep it private and bounded, with failure on observation overflow in the acceptance harness. This is a recommended test seam, not an existing API claim. [VERIFIED: tests/test_ppu.c:20-30,164-199] [VERIFIED: src/core/gabbaboy.c:1368-1377,3601-3606]
- Extend scalar and relational state checks for every new field; ensure CRC-valid hostile combinations reject without mutation. Existing semantic tests mutate queue count, selected-object index, window line and fetch-enqueued bounds. [VERIFIED: tests/test_state_codec.c:714-753]
- Add runtime-state fork cuts that prove the intended phase was reached, rather than copying current elapsed-budget cuts. Existing generated DMG scene includes fine-scroll/window/object activity, but its presence does not qualify new object-stage coverage. [VERIFIED: tests/test_state_fork.c:266-281,443-484]
- Per implementation task, run its focused positive/negative pair and affected existing regressions. Per wave, run the affected PPU/DMA/state/CGB groups. Confirm sub-30-second focused commands by measurement, not assumption; preserve configured limits and leave final integrated qualification to Phase 28. [VERIFIED: AGENTS.md:41,47] [VERIFIED: .planning/ROADMAP.md:28,88-93]

## Security Domain

The scoped threat boundary is untrusted native state and guest-controlled timing/data driving bounded arrays and work. The current loader validates content before applying it. Keep that transaction intact while expanding continuation state. [VERIFIED: src/core/gabbaboy.c:4938-4944] [VERIFIED: AGENTS.md:61]

ASVS is a web-application/service standard; use its relevant concepts as an analogy, not a claim that this native core is ASVS-certified. The stable source is ASVS 5.0.0; the old template's V2-authentication/V5-validation labels must not be carried forward as current numbering. [CITED: https://asvs.owasp.org/] [CITED: https://github.com/OWASP/ASVS/blob/master/5.0/en/0x11-V2-Validation-and-Business-Logic.md]

| ASVS 5 area | Phase applicability | Standard control |
|---|---|---|
| V2 Validation and Business Logic | Analogous to native state/input bounds and stage relations | Validate scalar ranges, related-field consistency and bounded progress before apply |
| V1 safe deserialization concepts | Analogous to explicit binary state format | No native struct dumps; validate identities, size and content before mutation |
| Authentication/session/access-control/cryptography web controls | No web identity or session feature introduced | Do not add a security framework for PPU internals; preserve existing boundary ownership |

This applicability map is a research recommendation from the native scope and official standard, not a full security audit. [VERIFIED: src/core/gabbaboy.c:4908-4945] [CITED: https://asvs.owasp.org/] [CITED: https://github.com/OWASP/ASVS/blob/master/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.xml]

| Threat pattern | STRIDE | Mitigation to verify |
|---|---|---|
| Malformed FIFO head/count or active object index | Tampering / denial of service | Bounds and cross-field validation; CRC-valid corrupt state negative control |
| Infinite wait, repeated restart or repeated same-X fetch | Denial of service | Bounded state transitions and public execution budgets; hostile guest control |
| Partial restoration after rejecting a new field | Tampering | Compare receiving state/output before and after rejection; preserve validate-before-apply |
| Cross-instance shared latch or queue | Information disclosure / tampering | Per-instance storage and interleaved instance-isolation controls |

These threats follow the existing bounded-instance/state obligations; they are prevention targets, not discovered exploitable findings. [VERIFIED: AGENTS.md:58,61] [VERIFIED: src/core/gabbaboy.c:525-549,4938-4944]

## Sources

### Primary source readings

- Core PPU, mode/STAT/bus/time and state-codec definitions at the line references above; original PPU/DMA/state test bodies and registrations were opened this session. These establish the observed baseline only. [VERIFIED: src/core/gabbaboy.c:1385-1418,1979-1995,3207-3731,3868-3972,4908-4945]
- Active roadmap, requirements and D-297 define the current scope; Phase 25 context was read for fixture restrictions and independent evidence semantics. [VERIFIED: .planning/ROADMAP.md:17-28,69-93] [VERIFIED: .planning/context/DECISIONS.md:1132-1140]
- [Pan Docs Pixel FIFO](https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md), [Rendering](https://raw.githubusercontent.com/gbdev/pandocs/master/src/Rendering.md), [OAM](https://raw.githubusercontent.com/gbdev/pandocs/master/src/OAM.md), [Scrolling](https://raw.githubusercontent.com/gbdev/pandocs/master/src/Scrolling.md), [STAT](https://raw.githubusercontent.com/gbdev/pandocs/master/src/STAT.md), [LCDC](https://raw.githubusercontent.com/gbdev/pandocs/master/src/LCDC.md), and [pinned Window](https://github.com/gbdev/pandocs/blob/c09ba98eb7436ce99e6966b3f8365c353992649a/src/Window.md) — community hardware synthesis, accessed 2026-12-03; not new hardware observations. [CITED: https://github.com/gbdev/pandocs]
- [Pan Docs issue 578](https://github.com/gbdev/pandocs/issues/578) — direct evidence of unresolved ambiguity, not a normative timing specification. [CITED: https://github.com/gbdev/pandocs/issues/578]
- Pinned Mooneye [sprite timing source](https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s) and [SCX HBlank/LY source](https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/hblank_ly_scx_timing-GS.s) — actual case coverage, source assertions and observation granularity; no ROM executed here. [CITED: https://github.com/Gekkio/mooneye-test-suite/tree/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu]
- [ASVS official site](https://asvs.owasp.org/) and official V2/structured requirements linked above — native applicability and current category-numbering check. [CITED: https://asvs.owasp.org/]

### Confidence method and limitations

The identity-checked runtime reported OpenGSD 1.24.0. Its research-plan seam selected `websearch`; `classify-confidence --provider websearch --verified` returned `MEDIUM`, and digests were cached with that tier. Direct code reading is the authority for in-repository observations. The same classifier returns LOW for an unknown `codebase` provider, so no provider-derived HIGH or hardware-verification claim is made. [VERIFIED: runtime-identity, research-plan and classify-confidence tool outputs, 2026-12-03]

No third-party packages were recommended; project skill directories were absent during discovery, configured agent skills were empty, and graphify status reported disabled. These are session discovery observations, not compatibility conclusions. [VERIFIED: project discovery and runtime queries, 2026-12-03]

## Metadata

| Area | Confidence | Reason |
|---|---|---|
| Standard stack | MEDIUM | Existing declarations and installed tools inspected; no build or tests run |
| Code seams and baseline invariants | MEDIUM overall; direct source observations verified | Actual definitions and tests opened; Phase 26 will change the baseline |
| Hardware/fetch timing | MEDIUM | Primary suite/documentation inspected; unresolved details and no physical observations |
| Verification design | MEDIUM | Independent causal controls mapped to concrete existing analogs; new cases are not implemented |

**Valid until:** Re-read affected seams after Phase 26 lands; refresh changed primary-source edge claims before locking exact timing tables. No fixed expiry implies a new test or replay authorization. Research complete does not mean the phase or its requirements pass. [VERIFIED: .planning/ROADMAP.md:27,72,88-93] [VERIFIED: AGENTS.md:70]
