# Phase 26: Fetch-Latched DMG Pixels - Research

**Researched:** 2026-12-03
**Domain:** Instance-owned C17 DMG background/window fetch latches, pixel FIFO, and native-state evolution
**Confidence:** MEDIUM overall; local code observations are directly verified, hardware sequencing remains evidence-limited.

## User Constraints

No Phase 26 CONTEXT.md was supplied by `init.phase-op 26`; this research does not invent locked discussion decisions. The active roadmap assigns this phase fetched background/window data, startup/fine-scroll controls, per-instance isolation, and focused partial-pipeline continuation. Phase 27 owns window restart/object timing and Phase 28 owns integrated final qualification. [VERIFIED: .planning/ROADMAP.md:57-93]

The owner-approved D-297 scope governs older research text that still proposes screenshots. In particular, the following source excerpt is binding. [VERIFIED: .planning/context/DECISIONS.md:1136-1140]

<!-- DATA_7b4f9a2c_START -->
> Existing project-owned controls must supply independent expected pixels, timestamps, window/object behavior, and negative controls for the behaviors that the excluded screenshots were intended to inspect. Those expectations must not be derived from the renderer under test.
<!-- DATA_7b4f9a2c_END -->

Use only the four amended Mooneye timing cases as external timing evidence. The five Mealybug cases remain excluded/unqualified; neither screenshots nor their payloads become admitted through this phase. Do not reinterpret Mooneye as pixel-image references or new hardware observations. Preserve CGB timing, the existing CPU/timer-only Mooneye contract, v0.4 accepted gaps, and protected merge gates. Implementation remains contingent on the amended Phase 25 gate; research is not permission to skip admission. [VERIFIED: .planning/context/DECISIONS.md:1134-1140]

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

Use the existing machine timeline and private PPU implementation. The current fetcher advances stages but inserts screen positions into its queue; the output path then calls a compositor that reads current tile-map and plane bytes. A static frame can therefore look right while fetch-time causality is absent. The important change is data ownership: once the relevant stage reads a byte, subsequent fetch/push/output work must consume its latched value. [VERIFIED: src/core/gabbaboy.c:3207-3251,3345-3355,3536-3562,3640-3678]

Keep the existing CGB native and CGB compatibility rendering paths separate from the exact DMG-profile change. Add state descriptors, scalar/relational validation, reset initialization, and focused continuation evidence in the same implementation slice as each new field. The current codec already treats PPU queue contents and fetch progress as public serialized meaning. Deferring that work to Phase 28 would leave an intermediate public API regression. [VERIFIED: src/core/gabbaboy.c:529-545,854-877,3667-3676,4337-4356,4934-4944]

**Primary recommendation:** Make the compatibility decision first, then implement a small DMG-only stage machine with instance-owned tile/plane latches and a bounded FIFO of raw background/window color indices; qualify each boundary with independently authored controls. [VERIFIED: .planning/ROADMAP.md:27-28; src/core/gabbaboy.c:3536-3562,3667-3676]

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
- Use portable original C, explicit ownership/error behavior, bounded operations, no hidden globals; leave filesystem, UI, devices, host time and configuration in adapters. Prefer direct code and evidence before performance complexity. [VERIFIED: AGENTS.md:58-61]
- Protect ROM/save/state input from overflow, excess work/allocation, truncation and partial mutation; serialize explicit portable values rather than C structures. [VERIFIED: AGENTS.md:61]
- Every deliverable needs automated verification and a causal negative control; keep evidence classes/model applicability/exclusions distinct. No manual UAT invented to fill a template. Preserve the required SUMMARY coverage schema and closure checker workflow. [VERIFIED: AGENTS.md:41,62]
- No prohibited ROMs/assets or telemetry; fixture redistribution rights and digests are mandatory. Do not publish home paths, personal identities or secrets. [VERIFIED: AGENTS.md:63-64]
- Run checks in background by default; track and clean only task-owned resources. Keep the user's display usable. [VERIFIED: AGENTS.md:21-22,49-50]
- Use phase PRs and merge only the reviewed/tested revision through required checks and protection. Keep source, docs, examples, tests and limitations coherent; inspect current evidence before completion claims. [VERIFIED: AGENTS.md:51-54]
- Keep durable research, decisions and lessons in the established planning structure. Communicate concrete outcomes/blockers and next actor in plain language. [VERIFIED: AGENTS.md:5-18,68-70]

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
    D --> F[Named map / low / high fetch stages]
    V[VRAM and registers] --> F
    F --> L[Instance tile and plane latches]
    L --> Q{FIFO has push capacity?}
    Q -- no --> W[Wait next dot]
    W --> D
    Q -- yes --> P[Decode and enqueue raw colors]
    P --> X{Initial discard remaining?}
    X -- yes --> R[Pop without visible output]
    X -- no --> O[Palette and existing object composition]
    O --> B[Working frame and output progress]
    S[Native save/load] <--> L
    S <--> P
```

The diagram is a proposed responsibility/data-flow map, grounded in the current coordinator, ring and output seams; it deliberately leaves Phase 27 restart/stall details to that phase. [VERIFIED: src/core/gabbaboy.c:3518-3562,3623-3678,3966-3971; .planning/ROADMAP.md:69-80]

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

Pan Docs describes fetching tile identity and separate plane data before queuing raw colors, with palette lookup at output. It also describes window start as a FIFO clear/fetch restart. Use these as documented design guidance, not hardware qualification. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md]

Scrolling documentation distinguishes tile-fetch scroll sampling from the initial low-bit discard; it additionally describes independently sampled plane Y coordinates on pre-CGB-D models. Therefore do not assume a single latched row address automatically satisfies the supported DMG profile. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/Scrolling.md]

**Prescriptive design:** Write a field-by-field sampling table before implementation: map identity/address inputs, tile number, low-plane address/value, high-plane address/value, fetch X, BG/window source, initial discard, output palette. Distinguish sampled values from values intentionally read later. Avoid latching the final palette shade into the BG FIFO. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md; https://raw.githubusercontent.com/gbdev/pandocs/master/src/Scrolling.md]

**Sequencing limit:** The exact initial dummy-fetch/push cadence and coincident register-write side must be stated as the supported software contract and discriminated by controls before being treated as settled. A four-stage numerical scaffold is not evidence of the correct stage cadence. Pan Docs' fetch description has extra push opportunities, and its issue tracker records unresolved penalty interactions. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md; https://github.com/gbdev/pandocs/issues/578]

## Compatibility Decision Required Before Serialized Meaning Changes

Current literal tokens are `#define GBB_STATE_FORMAT_VERSION 1u` and `#define GBB_STATE_BEHAVIOR_VERSION 1u`; the build declares `project(GabbaBoy VERSION 0.4.0 LANGUAGES C)`. The loader compares format, release components and behavior before body application and returns `GBB_STATE_UNSUPPORTED_VERSION` on mismatch. [VERIFIED: src/core/gabbaboy.c:757-758,4913-4919; CMakeLists.txt:2]

The current queue domain explicitly permits `return raw == UINT8_MAX || raw < GBB_FRAME_WIDTH;`, and the descriptor contains `{ 49u, "ppu_fifo", 1u, GBB_PPU_FIFO_CAPACITY, offsetof(gbb_instance, ppu_fifo), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },`. These are coordinate/sentinel semantics, not raw color semantics. New members change the wire body; changing only interpretation still changes continuation behavior. [VERIFIED: src/core/gabbaboy.c:854,4337-4338,3547-3550]

**Recommendation for the owner-delegated planning decision:** Advance both format and behavior compatibility tokens for the first fetched-data implementation; reject old native states explicitly instead of attempting to reconstruct missing latches. Keep battery persistence unchanged. Record exact before/after tokens, immutable base, affected semantics, accepted authority and canonical pin changes. This recommendation follows the existing same-contract rule and avoids inventing a migration algorithm. It is a proposed compatibility policy, not an already adopted token value. [VERIFIED: docs/state-format.md:37-44,69-75; tests/scripts/verify-state-pins.py:250-308]

The pin checker accepts literal disposition kinds `"format-change"`, `"behavior-change"`, `"release-change"`, mapping them to `"format_version"`, `"behavior_version"`, `"release"`. It requires one exact immutable-base disposition and checks the selected required token changed. A format-change row can document the coupled behavior-token change in affected semantics; do not create ambiguous duplicate rows matching the same base/pins/tokens. [VERIFIED: tests/scripts/verify-state-pins.py:259-264,302-306]

**Important checker gap:** Existing references are intentionally narrow: `EVIDENCE_REF = "phase:GB-17-native-save-state-core/17-05-SUMMARY.md"`; the resolver admits the Phase 17 namespace, and validation expects `("status: complete", "198 serialized fields", "14 in-flight categories")`. The planner must include a narrow, tested extension for current-phase compatibility/continuation evidence or use the supported immutable decision reference while retaining historical proof honestly. Do not rewrite old summaries, fabricate old evidence for new latches, bypass the fixture, or assume regenerating pins alone satisfies compatibility. Add rejection controls for stale evidence, wrong base, unchanged required token and omission of new fields. [VERIFIED: tests/scripts/verify-state-pins.py:16,103-107,212-242,250-308]

**Census/doc/mutant coupling:** The state contract checker literally uses `if len(rows) != 198:` and `list(range(198))`; its required documentation strings include `"| 4 | 2 | Format version | `1` |"`, `"198 typed descriptors"`, `"maximum admitted descriptor body is 320184 bytes"`, and `"maximum emitted state is 320248 bytes"`. Update current documentation and these contracts coherently from the new descriptor census, preserving missing/duplicate/reordered-field rejection rather than deleting checks. The codec mutant generator also contains literal descriptor-order anchors `197u`, `198u`, `199u` for the final production field and test-only additions; review those anchors when appending or inserting descriptors so a missing mutation is not mistaken for a killed mutant. [VERIFIED: tests/scripts/verify-state-contract.py:337-342,368-370,991-1000; tests/scripts/verify-state-mutants.py:134-147]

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
| Stored data | Caller-owned native save-state bytes include PPU fields. | Explicit incompatibility policy, new descriptors, hostile-input and continuation controls; no automatic conversion recommended. [VERIFIED: docs/state-format.md:3-12,60-74] |
| Live service config | No external service is part of the selected fetch/FIFO path. | No service migration in this phase; do not claim an external estate was audited. [VERIFIED: src/core/gabbaboy.c:3518-3678] |
| OS-registered state | No OS registration occurs in the selected fetch/FIFO path. | No re-registration task. [VERIFIED: src/core/gabbaboy.c:3518-3678] |
| Secrets/env vars | Fetch/FIFO work consumes instance memory, not credentials/environment. | No secret renaming; preserve adapter boundary. [VERIFIED: src/core/gabbaboy.c:3518-3678; AGENTS.md:58,64] |
| Build artifacts | Compiled core/test binaries and canonical state pins represent the prior body/behavior. | Rebuild changed targets, regenerate pins after the decision; preserve historical released artifacts. [VERIFIED: tests/CMakeLists.txt:5258-5272,5301-5316; tests/scripts/verify-state-pins.py:328-343] |

## Common Pitfalls

1. **Queueing coordinates under a new name.** The current pipeline's `fetched_slot` reaches the live compositor. A real test must mutate backing data after a specific read and show only later reads see it. Reject a mutant that rereads either plane at push/output. [VERIFIED: src/core/gabbaboy.c:3640-3678,3207-3251]
2. **False-positive VRAM boundary tests.** Guest writes during mode 3 are blocked. Use a private white-box backing-memory mutation control for fetch causality, clearly label it as software injection, and separately check guest register and bus behavior. Never change production bus permissions to make the test convenient. [VERIFIED: src/core/gabbaboy.c:1979-1994; tests/test_state_codec.c:1-5]
3. **Double-applying fine scroll.** The current source helper adds live SCX while the queue separately emits discard sentinels. Once fetching tile-aligned raw data, initial discard and source coordinate advance need independent invariants. [VERIFIED: src/core/gabbaboy.c:3243-3251,3526-3527,3547-3550,3641-3645]
4. **Latching shades instead of colors.** That can hide mid-transfer palette behavior. Preserve palette sampling at composition/output and test it separately. [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md]
5. **Changing CGB by editing shared helpers.** CGB compatibility mode also calls the existing DMG composition helpers. Guard by exact profile, not just non-CGB execution mode; retain legacy branches explicitly. [VERIFIED: src/core/gabbaboy.c:3374-3384,3667-3676]
6. **Window source work quietly expands into all timing quirks.** Phase 26 needs fetched window data and continuation; the restart/stall timing implementation belongs to Phase 27. Specify the boundary and preserve truthful failures until that phase. [VERIFIED: .planning/ROADMAP.md:57-80]
7. **Continuation tests have stale boundary predicates.** Existing DMG and native CGB fixtures target different in-flight states; their old budgets/predicates may move. Update reachable cuts with independent phase assertions, never weaken them to a generic mode-3 check. [VERIFIED: tests/data/state-forks.json:500-545]
8. **Textual mutation anchors disappear during refactoring.** Some existing color mutants replace exact compositor/output statements. Preserve their intended discrimination and update anchors when changing those statements; check that each mutant is actually built and reaches its expected failing assertion. [VERIFIED: tests/CMakeLists.txt:3329-3335,3429-3435]

## Code Examples

These are exact existing seam excerpts, not a proposed field/stage enum. New names and timing values must be chosen in the explicit design contract.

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
| Plane independence | Change only the low byte after its stage, then only the high byte; test before, after, and the declared equal-time ordering separately. | Reuse one live row word or relatch both bytes at push. |
| Register sampling | Author SCX coarse/fine, SCY and tile-address selection changes around named stages; distinguish values sampled now versus later. | Relatch fine discard each tile, or cache all register inputs for the line. |
| Startup/discard | Enumerate initial hidden pops and first visible output times for every supported fine-scroll value; compare exact pixels and timing. | Constant startup shortcut, duplicate/discard wrong pixel, or apply SCX twice. |
| Window data path | Use different BG/window maps and plane patterns; verify queued BG cannot be retroactively reinterpreted as window data. | Output-time source switch with no FIFO ownership transition. |
| FIFO capacity/isolation | Exercise wrap, empty/full/backpressure and two interleaved machines with distinct bytes/registers. Verify invariant preservation and output. | Static fetch latch, dropped push, premature source-cursor increment on blocked push. |
| Partial-state fork | Save at each actual stage/subphase, pending push, wrapped populated ring and partial discard; restore into a poisoned fresh matching machine, then compare future pixels, timestamps and final canonical bytes. | Omit each newly serialized field; checksum-correct invalid bounds/relations must refuse without mutation. |

Use hand-authored expectation tables committed before changing rendering logic. An observer can establish when code claims a read occurred; combine trace checks with changed-input/output consequences so a fabricated trace cannot prove latching by itself. Avoid deriving expected timestamps by calling the production stage logic. [VERIFIED: .planning/context/DECISIONS.md:1138; src/core/gabbaboy.c:1366-1377]

## State of the Art

| Existing approach | Required approach | Impact |
|---|---|---|
| Screen-position queue followed by live BG lookup | Sampled bytes decoded into a bounded raw-color FIFO | Later memory changes cannot rewrite earlier fetched pixels. [VERIFIED: src/core/gabbaboy.c:3536-3552,3664-3668; .planning/REQUIREMENTS.md:16] |
| Existing state body with coordinate domains | Explicit new format/behavior contract and complete in-flight fields | Reject incompatible states instead of silently changing their meaning. [VERIFIED: docs/state-format.md:37-44,69-75] |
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
| PPU-03 | Startup, discard, window data | Integration | Extend existing `ppu_timing_fetch` and independent pixel cases | Partial baseline only |
| PPU-03 | Partial fetch/FIFO continuation | Public-API state integration | Extend state fork/codec targets; use focused case command chosen during implementation | Existing targets; new reachable cuts needed |
| PPU-03 | Version incompatibility and hostile new fields | Contract + negative controls | `ctest --preset phase1 -R '^state_(identity|semantic_bounds|portable_pins|pin_controls|pin_planning)$' --output-on-failure` | Existing registrations; new decision/evidence required |

**Sampling:** Run focused tests per task; phase-appropriate regression checks per wave; integrated final-head suite and cost qualification remain Phase 28's gate. No execution-time claim is made for the proposed quick command; enforce a bounded focused invocation and measure before promising sub-30-second completion. [VERIFIED: .planning/ROADMAP.md:27-28,82-93; AGENTS.md:41,47]

**Wave 0 gaps:** independently authored expectation tables; a private stage/read/output observation or white-box step seam; causal VRAM injection controls; raw-color FIFO and latch omission mutants; fresh DMG fetch/subphase fork cuts; compatibility disposition plus narrow pin-evidence extension. Do not install a framework. [VERIFIED: tests/test_ppu.c:15-64,113-130; tests/test_state_codec.c:1-5; tests/data/state-forks.json:500-545; tests/scripts/verify-state-pins.py:16,103-107,238-242]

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
| A1 | Exact initial fetch/push cadence and same-timestamp register-write side for every selected boundary remain to be fixed by an explicit software contract and independent controls. [ASSUMED] | Correct static pixels with wrong timing or incorrect mid-fetch sampling. |
| A2 | The proposed coupled format/behavior token advance will be adopted before implementation. [ASSUMED] | Planner could regenerate bytes without a valid compatibility disposition. |

No numerical hardware target or new token value is silently selected by this research.

## Open Questions

1. **Compatibility disposition:** Adopt the recommended explicit format/behavior break before new fields/meaning; record it through the already delegated authority if within approved scope. If the owner instead requires old native states to load, that materially changes implementation scope and needs a separate decision. [VERIFIED: docs/state-format.md:37-44,69-75; .planning/ROADMAP.md:27-28]
2. **Sampling table and supported window boundary:** Set exact stage input sampling and minimal Phase 26 window source-reset behavior without claiming Phase 27 restart/stall completeness. Treat unresolved silicon collisions as unsupported rather than guessing. [VERIFIED: .planning/ROADMAP.md:57-80] [CITED: https://raw.githubusercontent.com/gbdev/pandocs/master/src/Scrolling.md]
3. **Upstream artifact status:** Recheck the amended Phase 25 gate before execution; this research does not build/run/admit any Mooneye case. Do not use stale STATE/PROJECT wording to reintroduce the nine-case contract. [VERIFIED: .planning/context/DECISIONS.md:1134-1140]

## Sources and Confidence

- **Primary local authority:** core implementation, typed state descriptors/loader, CMake registrations, state pin checker, current requirements/roadmap/D-297; exact locations appear beside findings. These establish what the code and accepted scope say, not that changed behavior works. [VERIFIED: source reads cited above]
- **Technical documentation:** [Pan Docs FIFO source](https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md), [scroll sampling source](https://raw.githubusercontent.com/gbdev/pandocs/master/src/Scrolling.md), and [open penalty ambiguity issue](https://github.com/gbdev/pandocs/issues/578). Pan Docs is community technical synthesis; issue text is evidence of documented uncertainty. Neither establishes this emulator's hardware correctness. [CITED: linked sources]
- **Security authority:** [ASVS overview](https://asvs.owasp.org/) and versioned [V1](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x10-V1-Encoding-and-Sanitization.md)/[V2](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/en/0x11-V2-Validation-and-Business-Logic.md) source. [CITED: linked sources]
- **Lookup method:** Identity checked OpenGSD runtime; the research-plan seam selected Jina for known URLs, but no Jina tool was available, so built-in web access fetched upstream source. The confidence seam returns LOW for the actual webfetch fallback and MEDIUM for the configured scrape provider; external guidance is therefore cited and not elevated to verified hardware claims. No package registry lookup was needed. [VERIFIED: this session's runtime/research-plan/classify-confidence tool output]

**Confidence breakdown:** local stack and code seams are directly inspected; architectural ownership is supported by current code; detailed DMG timing is evidence-limited. Overall MEDIUM is appropriate for planning, with A1/A2 kept explicit. No implementation test, admission, build or hardware success is claimed. [VERIFIED: source observations above] [ASSUMED] A1/A2.

**Valid until:** refresh at Phase 26 planning/execution if Phase 25 changes control contracts or the core/state baseline changes; otherwise refresh external sequencing guidance within seven days. This is a research-maintenance recommendation.
