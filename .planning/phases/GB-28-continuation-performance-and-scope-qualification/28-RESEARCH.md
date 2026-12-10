# Phase 28: Continuation, Performance, and Scope Qualification - Research

**Researched:** 2026-12-05
**Domain:** Native C PPU continuation, state compatibility, CGB isolation, deterministic cost, and scoped evidence
**Confidence:** MEDIUM

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

### Continuation and native state
- **D-01:** Preserve the adopted native-state format/behavior tokens at 2/2, the existing exact-base compatibility disposition, strict rejection before body application, and unchanged battery persistence. Do not add another state-format transition or migration without a newly demonstrated wire change.
- **D-02:** Reuse the current 222-descriptor ledger, transactional loader, fork harness, field witnesses, and omission/mutation controls. The compatibility break and broad field census are already implemented; Phase 28 closes identified qualification gaps rather than redoing them.
- **D-03:** Bind the PPU-07 proof to the four named categories: background fetch, FIFO push, DMG window restart, and object fetch. Add an explicit DMG window-restart save/load witness because current window-history and later fetch cuts do not establish that transition itself. Compare the restored branch with uninterrupted continuation through future pixels and timing.
- **D-04:** Preserve the origin of each cut. Label guest-reached cuts separately from CRC-valid states seeded through the public loader; a seeded state can prove accepted-state continuation, but it does not prove that a guest naturally reached that boundary. Keep hostile CRC-valid semantic and omitted-field negatives, and verify rejection leaves the receiving instance unchanged.

### CGB regression boundary
- **D-05:** Keep CGB-native and DMG-on-CGB compatibility execution on the existing CGB transfer/render paths. Do not modify CGB timing. Cover the shared mode/STAT/HBlank/bus boundary with an immutable pre-change software snapshot, and exercise existing color, palette, priority, partition/HDMA, frame, and state controls for both relevant execution modes and speeds where applicable.
- **D-06:** Record the exact immutable baseline revision and observed fields before making the comparison. Report this as software regression evidence only; it is not a CGB hardware-timing claim.

### Cost evidence
- **D-07:** Preserve the existing Cachegrind limit, all three workload identities, output/work pins, paired base/head procedure, and evaluator unchanged. A separate PPU-heavy measurement supplements that gate and does not add a new pass/fail ratio.
- **D-08:** Use one fixed original project-owned DMG scene with active background, window, and object output. Freeze its generator/ROM identity, boot/profile/mode, finite work budget, and independent expected pixels/timing before measurement. Reject blank, early-stop, LCD-disabled, changed-output, or otherwise vacuous runs before accepting an Ir receipt.
- **D-09:** Record the exact build/compiler/flags, executable and workload identities, host and Valgrind versions, requested and consumed emulated work, completed frames, pixel and timing digests, Cachegrind command/boundary, raw Ir files, repeated counts, and variation. Run real Ir measurement through the existing Linux CI Valgrind route; do not infer host real-time speed from Ir.

### Support claims and final verification
- **D-10:** Keep Phase 25's external corpus result historical and unchanged: four required Mooneye cases executed, zero passed, with their actual failure outcomes; preserve the five excluded Mealybug cases and their reasons. Do not rerun those ROMs or describe a final-head corpus outcome that was not observed.
- **D-11:** Add a source-bound Phase 28 qualification report and connect it to the current support documentation and its automated checker. Distinguish historical corpus results, project-owned expectations, current software controls, CGB regression comparisons, and cost measurements. Correct the stale wording in `docs/ppu-corpus.md` that presents the Phase 25 run as the current implementation's result.
- **D-12:** Preserve every accepted v0.4 gap, the unreplayed failed Acid2 comparison and its unproven cause, released/archive bytes, and all explicit hardware/gameplay limitations. Do not infer hardware equivalence, broad compatibility, or CGB mode-3 behavior from software controls.

### Verification and owner involvement
- **D-13:** Every new deliverable gets an automated positive check and a meaningful negative control. Use focused checks during implementation and reserve the full integrated suite for the exact Phase 28 final head, with the existing 600-second process limit. Do not use prior phase runs as final-head evidence.
- **D-14:** No owner gameplay, image-reading, or physical-hardware action is planned. Source, rights, provenance, and test investigations are handled by the engineering team. Ask the owner for a hands-on observation only if a real perceptual or hardware requirement cannot be answered through available software evidence.
- **D-15:** Stay within the roadmap's Phase 28 plan cap of eight, including its reserved gap slot. No new phase, fixture, dependency, external test, or CGB timing rewrite is added.

### the agent's Discretion
- Organize the bounded work into plans and choose exact CTest names and implementation seams that follow the existing project patterns.
- Select the precise pre-change commit from repository history and bind it immutably before generating CGB comparison expectations.
- Choose the smallest existing project-owned guest fixture/generator that can provide the fixed non-vacuous PPU cost workload and independent output checks.
- Decide whether the missing window-restart cut can be added to an existing fork fixture or needs a narrowly scoped fixture row, while preserving its evidence origin and the phase cap.

### Deferred Ideas (OUT OF SCOPE)
No new ideas were added. Existing future requirements for physical DMG qualification, CGB mode-3 timing, and broad game compatibility remain deferred in `.planning/REQUIREMENTS.md`.
</user_constraints>

<!-- DATA_f4a39c1e_START -->
The roadmap requires: “Decide the state-format/behavior compatibility policy before changing serialized meaning, and serialize/validate new in-flight fields when introduced. Phase 28 owns final continuation qualification, not permission to leave earlier phase states incomplete.” D-298 and the completed Phase 27 ledger satisfy the upstream compatibility and serialization work; Phase 28 preserves those controls while qualifying the completed pipeline. [VERIFIED: .planning/ROADMAP.md:27; .planning/context/DECISIONS.md:1142-1146; tests/scripts/verify-state-contract.py:1160-1163]

D-297 fixes the external cases to `intr_2_mode3_timing.s`, `intr_2_mode0_timing.s`, `hblank_ly_scx_timing-GS.s`, and `intr_2_mode0_timing_sprites.s`; all four must be admitted and executed. The five Mealybug cases are excluded, never eligible/executed/passed, with their rights/model refusal history preserved. Evidence classes remain Mooneye author-attested expectations, independently authored project controls, and GabbaBoy software execution. [VERIFIED: .planning/context/DECISIONS.md:1132-1140]
<!-- DATA_f4a39c1e_END -->

Use the existing C17/CMake/CTest/Python-standard-library stack. Preserve the existing performance limit, CGB path, physical-hardware exclusion, v0.4 accepted gaps and unreplayed failed Acid2 disposition. No fixture search, author contact, physical-console test, CGB timing rewrite, extra phase/plan slot, or protected-branch bypass is authorized. [VERIFIED: .planning/context/DECISIONS.md:1132-1140; .planning/ROADMAP.md:20-28; .planning/REQUIREMENTS.md:19-40]

## Project Constraints (from AGENTS.md)

The following directives govern planning and execution; this document makes no implementation or test-pass claim. [VERIFIED: AGENTS.md, read this session]

- Communicate plainly; keep detailed IDs, hashes and audit metadata in artifacts. Report the actual outcome, blocker, next action and actor; state when no user action is needed. Give factual progress updates, and ask only for a material scope, authority, risk, resource, cost, irreversible-action or real boundary decision. Apply already authorized routine steps and metadata exceptions without micro-approvals. Record explicit owner corrections durably. [VERIFIED: AGENTS.md, Working preferences]
- Preserve unresolved safety stops, exact resource limits and no-retry instructions. Investigate attributable test failures before retrying; use targeted cleanup rather than whole-machine disruption. Run apps/tests in the background; explain and bound any necessary foreground check, and never enable native full-screen mode without instruction. [VERIFIED: AGENTS.md, Working preferences]
- Use the identity-checked installed OpenGSD runtime. Keep automatic advance/chaining false; respect phase/milestone boundaries, protected review/check/merge gates and exact reviewed revision. New milestone scope is governed by D-297; old v0.4 completion allowances are spent. [VERIFIED: AGENTS.md, Workflow contract; .planning/context/DECISIONS.md:1132-1140]
- Preserve archived v0.4 bytes, its requirement statuses, accepted gaps, source recovery restrictions, and failed Acid2 disposition. Do not reconstruct unavailable sources or run spent phase/milestone completion operations. No later milestone is selected here. [VERIFIED: AGENTS.md, Workflow contract; .planning/ROADMAP.md:16-18]
- Research independent domain/security/test/operations concerns when useful; use existing research unless a concrete gap requires revisiting it. Independent research delegation is authorized; lightweight work prefers the configured efficient model. [VERIFIED: AGENTS.md, Workflow contract]
- Stay within the phase cap and reserved gap slot, two review-fix rounds and one gap round; rescope unresolved correctness/security findings or a 50% overrun. Do not use quotas, clocks or counters as proof. Checkers belong in the shared test-script area, inspect immutable source, and register with CTest. Qualify the final integrated head once. [VERIFIED: AGENTS.md, Workflow contract; .planning/ROADMAP.md:20-28,82-88]
- Every deliverable needs a meaningful automated check and negative control. Do not invent manual UAT. Preserve the required SUMMARY coverage schema; use the shared UAT-closure checker. Boundary checks must inspect boundary-commit facts. [VERIFIED: AGENTS.md, Workflow contract]
- Follow the project CI efficiency policy: cheap local checks first, required hosted coverage/release gates retained. Track and clean only task-owned processes/resources; use task-specific temporary directories and preserve authoritative source packages durably. Never discard another agent's edits or active shared services. [VERIFIED: AGENTS.md, Working preferences and Workflow contract]
- Use phase branches/PRs when a remote exists. Merge only the independently reviewed/tested revision after server protection passes. At a milestone boundary, transfer lessons, refresh the rolling roadmap, reconcile onto clean main and verify cleanup; this research does not perform that boundary. [VERIFIED: AGENTS.md, Workflow contract]
- Maintain an original portable C core, explicit ownership/error behavior, bounded public operations and no hidden globals. Host timing/filesystem/UI/audio/environment belong in adapters. Prefer direct code and explain hardware invariants. Add performance complexity only after evidence with revision/build/hardware/workload/model/digest/warm-up/samples/uncertainty. [VERIFIED: AGENTS.md, Engineering rules]
- Protect ROM/save/state input against overflow, truncation, excess work/allocation and partial mutation. Use explicit portable serialization. Distinguish hardware, differential, metamorphic, regression and private observations; declare applicability/exclusions. Keep unlicensed fixtures, Nintendo boot ROMs, commercial games, private information and mandatory telemetry out of the repository. Pin third-party redistribution rights/digests. [VERIFIED: AGENTS.md, Engineering rules]
- Use ignored local secret storage and automation credentials; do not expose home paths, personal addresses, machine identifiers or secrets. Keep memory/navigation, decisions, roadmap, lessons, source/API/docs/examples/tests/limitations coherent. Inspect current verification and traceability before completion; written documents or a plausible screenshot are insufficient. [VERIFIED: AGENTS.md, Engineering rules and Durable memory]

<phase_requirements>
## Phase Requirements

<!-- DATA_98ca317f_START -->
| ID | Description, verbatim from REQUIREMENTS.md | Research Support |
|---|---|---|
| PPU-07 | A native state saved during a background fetch, FIFO push, window restart, or object fetch resumes with the same future pixels and timing as uninterrupted execution, and the state codec validates every new in-flight field before mutation. | Reuse the complete 222-descriptor census and existing cut/mutation controls; add the missing DMG window-restart save/load witness with origin labels. |
| PPU-08 | The existing CGB rendering/timing path remains outside the DMG timing change and passes focused CGB regression controls at the final milestone head. | Preserve native/compatibility color, live palette, priority, partition, HDMA, frame and state controls; add the pinned pre-change shared-boundary software snapshot. |
| PPU-09 | The existing deterministic Cachegrind instruction-count limit is unchanged, and a fixed representative DMG PPU-heavy workload records its build/model identity, emulated work, output digest, and Ir result. | Preserve immutable legacy gate; add one separately identified PPU workload measurement. |
| PPU-10 | Published documentation identifies the exact admitted corpus and software model results, preserves the v0.4 accepted gaps and failed Acid2 disposition, and makes no physical-hardware, broad-compatibility, or CGB mode-3 claim without separate evidence. | Final source-bound corpus/evidence report and non-claim controls. |
<!-- DATA_98ca317f_END -->

[VERIFIED: .planning/REQUIREMENTS.md:23-26]
</phase_requirements>

## Summary

Phase 27 already introduced and serialized the DMG background/window fetch latches, object-fetch progress and pending pixels. The current native-state tokens are `#define GBB_STATE_FORMAT_VERSION 2u` and `#define GBB_STATE_BEHAVIOR_VERSION 2u`; the current contract has `"222 typed descriptors"`, a maximum admitted body of `320690 bytes`, and a maximum emitted state of `320754 bytes`. Phase 28 should audit that implemented census against continuation witnesses and close only identified coverage gaps; it should not plan another general latch/descriptor introduction. [VERIFIED: src/core/gabbaboy.c:828-829,645-678; tests/scripts/verify-state-contract.py:1160-1163; docs/state-format.md:136-138]

Compatibility policy is already adopted and implemented: D-298 advances format/behavior together from 1/1 to 2/2, rejects version-1 states before body application, and keeps battery persistence unchanged. The exact-base pin disposition and 222-descriptor current contract are already present. Preserve the old CGB-native and compatibility paths behind the physical-profile boundary. Keep the legacy Cachegrind gate unchanged; Phase 28's supplemental PPU-heavy receipt is separate because the legacy workload digest covers WRAM/HRAM and its workloads barely exercise the PPU. [VERIFIED: .planning/context/DECISIONS.md:1142-1146; src/core/gabbaboy.c:828-829,5760-5766; tests/scripts/verify-state-contract.py:1160-1163; tests/baseline/perf-gate-v1.txt:3-25,40-56; tests/measure_core.c:41-47,128-144; .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:27-29]

**Primary recommendation:** within the context's quoted “roadmap's Phase 28 plan cap of eight,” reuse the implemented 2/2 state contract and fork matrix; add the missing DMG window-restart save/load witness, a pinned pre-change CGB timing comparison, and a separate PPU-heavy Ir receipt; then connect a source-bound report to current support docs and its automated checker. Keep existing hostile-state controls and the legacy cost gate intact. This is a planning recommendation, not a pass claim. [VERIFIED: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:39; .planning/ROADMAP.md:82-95; tests/data/state-forks.json:548-1165,3156-; tests/scripts/verify-state-contract.py:1160-1163]

## Architectural Responsibility Map

| Capability | Primary tier | Secondary tier | Rationale |
|---|---|---|---|
| Fetch/FIFO/window/object continuation | Portable core instance | State descriptor/validator | In-flight PPU data and clock phase already belong to the instance. [VERIFIED: src/core/gabbaboy.c:519-549] |
| State acceptance and compatibility | Portable core codec | Build version + immutable pin checker | Decode/validate before apply; exact identity/token checks. [VERIFIED: src/core/gabbaboy.c:4908-4945] |
| Continuation and CGB evidence | CTest C harnesses | Python immutable-source readers | Existing fork harness loads a poisoned target and compares future public outputs. [VERIFIED: tests/test_state_fork.c:961-1045,1100-1174] |
| Cost measurement | Host adapter/tooling | CI Linux runner | Existing profiler driver compiles paired trees and collects counts outside the core. [VERIFIED: tests/scripts/run-perf-gate.sh:72-101,144-162; .github/workflows/ci.yml:635-670] |
| Support claims | Source-bound reports/docs | Automated claim checker | Versioned ledgers and pending evidence are distinct. [VERIFIED: docs/support/unreleased.md:1-7; tests/scripts/verify-support-ledger.py, read relevant rendering/check entry points] |

## Standard Stack

| Component | Version/policy | Use |
|---|---|---|
| Existing portable C core | C17 | Add bounded private state and direct continuation checks; no external library. The targets declare `c_std_17`. [VERIFIED: tests/CMakeLists.txt:928-931,5394-5400] |
| Existing CMake/CTest | Local probe: 4.4.3; project minimum `3.25` | Reuse current build/test presets and timeout/fixture wiring. Local version is an observation, not a new required minimum. [VERIFIED: tool version probe; CMakePresets.json:2-8] |
| Existing Python standard library | Local probe: Python 3.15.2 | Immutable source/report validation and self-tests; do not install dependencies. This is a local availability observation, not a claimed support range. [VERIFIED: tool version probe; tests/scripts/verify-state-forks.py:65-120] |
| Existing Cachegrind driver | Runner-selected Valgrind, exact version recorded in receipt | Unchanged instruction-count gate and separately scoped PPU measurement. [VERIFIED: tests/scripts/run-perf-gate.sh:85-101,139-162] |

**Installation:** none for the core or local controls. Use the already existing Linux CI Valgrind installation for real counts. No external package installation is proposed, so no package-legitimacy audit applies. [VERIFIED: .github/workflows/ci.yml:635-656; .planning/ROADMAP.md:16]

## Architecture Patterns

```mermaid
flowchart TD
    A[Bounded guest execution] --> B{Witness target in-flight cut}
    B -->|not reached| X[Fail setup explicitly]
    B -->|reached| C[Save via public state API]
    C --> D[Continue original instance]
    C --> E[Poison distinct target; load exact bytes]
    E --> F{Header, identity, CRC, fields and relations valid?}
    F -->|no| G[Reject without target mutation]
    F -->|yes| H[Apply; run identical future inputs]
    D --> I[Compare pixels, timing, outputs and final state]
    H --> I
    I --> J[Source-bound final qualification report]
    K[Unchanged CGB controls and Linux Cachegrind gate] --> J
```

This is the recommended composition of the existing public fork and loader seams. [VERIFIED: tests/test_state_fork.c:845-858,961-1045,1100-1174; src/core/gabbaboy.c:4908-4945]

### Source and test seams

| Source seam | Responsibility and planning consequence |
|---|---|
| Core instance + descriptor ledger + transfer functions | The current state is per instance; the 2/2 codec and 222-descriptor census already include Phase 26–27 fetch/object state. Reconcile existing coverage and preserve separate CGB routing. [VERIFIED: src/core/gabbaboy.c:645-678,828-829; tests/scripts/verify-state-contract.py:1160-1163] |
| Scalar and relational validators | Phase 27 already added domains and combined stage/index/occupancy/model invariants before application. Retain hostile CRC-correct and unchanged-target negatives while checking final fork coverage. [VERIFIED: src/core/gabbaboy.c:4337-4360,4557-4649] |
| `test_state_codec` | Round-trip/canonical/malformed/identity/reachable-state and 222-descriptor census already cover the current wire ledger. Reuse these controls; add only a concrete missing invariant found in final integration. [VERIFIED: tests/test_state_codec.c:145-161,714-753; tests/scripts/verify-state-contract.py:1160-1163] |
| `test_state_fork` + immutable fork checker | Existing named background-fetch, FIFO-push, window-history and object-fetch cuts, poisoned targets, continuation comparisons and omitted-field mutants are present. The concrete continuation gap is a DMG window-restart save cut; preserve each row's guest-run versus CRC-valid public-load seeded origin. [VERIFIED: tests/test_state_fork.c:787-829,961-1068,1100-1174; tests/scripts/verify-state-forks.py:65-113; tests/data/state-forks.json:548-1165] |
| State contract and pin readers | D-298's exact-base 1/1→2/2 format-change disposition, current 222-descriptor census and new maximum-size expectations are already recorded. Preserve pin/contract controls and historical evidence; do not plan another transition without a newly evidenced wire change. [VERIFIED: .planning/context/DECISIONS.md:1142-1146; tests/scripts/verify-state-contract.py:1160-1163; docs/state-format.md:136-138] |
| Colour/HDMA/partition C harnesses | Use existing model-specific cases and causal mutants; supplement missing old-path timing observations rather than broadening the model claim. [VERIFIED: tests/CMakeLists.txt:3373-3459,4982-5023; tests/test_cgb_hdma_partition.c:629-637] |
| Legacy performance driver/evaluator | Keep limits, three workloads, consumed-work and output pins unchanged. Add PPU-heavy collection without replacing legacy inputs. [VERIFIED: tests/scripts/run-perf-gate.sh:23-34,89-101,144-162; tests/scripts/verify-perf-gate.py:270-287] |
| PPU inventory/report and support surfaces | The active checker already fixes four admitted Mooneye IDs and five excluded Mealybug IDs; the nine-case manifest is history only. Phase 27 binds the historical Phase 25 baseline to source `9e7458fdf93b458786cc3b2abf35aa74cb0f75f1` and states `4/4 executed, 0/4 passed`; the report records two timeouts and two source assertion-failure signatures. The Phase 27 report says the Phase 28 exact-final-head integrated qualification has not run. Preserve the historical result and make no current-source corpus claim. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-EVIDENCE.md:70-72,179; docs/ppu-corpus.md:20-26; tests/scripts/verify-ppu-fixtures.py:70-90]

### Exact current continuation fields

The following are actual member declarations. Phase 27 appended the fetched-data and object-fetch members shown next; these are already represented in the current descriptor ledger. Use this current census for the continuation audit rather than treating fetch state as future work. [VERIFIED: src/core/gabbaboy.c:546-569,645-678]

<!-- DATA_a58d2f94_START -->
```c
uint64_t frame_generation;
uint64_t frame_completion_half_dots;
uint16_t ppu_dot;
uint8_t ppu_half_phase;
uint8_t ppu_mode;
uint8_t ppu_stat_line;
uint8_t ppu_fifo[GBB_PPU_FIFO_CAPACITY];
uint8_t ppu_fifo_head, ppu_fifo_count;
uint8_t ppu_fetch_stage, ppu_fetch_phase;
uint16_t ppu_fetch_enqueued;
uint8_t ppu_transfer_age, ppu_output_x, ppu_scroll_discard, ppu_fine_scroll;
uint8_t ppu_mode3_stall, ppu_window_started, ppu_transfer_complete;
uint16_t ppu_objects_stalled;
uint32_t ppu_object_tiles_fetched;
uint8_t ppu_selected_objects[GBB_LINE_OBJECT_LIMIT];
uint8_t ppu_selected_y[GBB_LINE_OBJECT_LIMIT];
uint8_t ppu_selected_x[GBB_LINE_OBJECT_LIMIT];
uint8_t ppu_selected_tile[GBB_LINE_OBJECT_LIMIT];
uint8_t ppu_selected_attributes[GBB_LINE_OBJECT_LIMIT];
uint8_t ppu_selected_object_count;
uint8_t ppu_scan_index;
uint8_t ppu_window_line;
uint8_t ppu_window_line_drawn;
uint8_t ppu_window_y_triggered;
uint16_t ppu_fetch_map_address;
uint8_t ppu_fetch_map_row;
uint8_t ppu_fetch_tile;
uint16_t ppu_fetch_low_address;
uint8_t ppu_fetch_low_data;
uint16_t ppu_fetch_high_address;
uint8_t ppu_fetch_high_data;
uint8_t ppu_fetch_source;
uint8_t ppu_fetch_source_cursor;
uint8_t ppu_object_fetch_stage;
uint8_t ppu_object_fetch_slot;
uint8_t ppu_object_fetch_row;
uint8_t ppu_object_fetch_tile;
uint16_t ppu_object_fetch_low_address;
uint8_t ppu_object_fetch_low_data;
uint16_t ppu_object_fetch_high_address;
uint8_t ppu_object_fetch_high_data;
uint8_t ppu_object_pending_raw[GBB_FRAME_WIDTH];
uint8_t ppu_object_pending_attributes[GBB_FRAME_WIDTH];
uint8_t ppu_object_pending_index[GBB_FRAME_WIDTH];
uint8_t ppu_dmg_fetch_owner;
uint8_t ppu_dmg_object_wait;
uint8_t ppu_dmg_object_progress;
```
<!-- DATA_a58d2f94_END -->

The current contract states `"222 typed descriptors"`, `"maximum admitted descriptor body is 320690 bytes"`, and `"maximum emitted state is 320754 bytes"`. These values replace the pre-Phase-27 198-descriptor/320184-byte/320248-byte assumptions below. [VERIFIED: tests/scripts/verify-state-contract.py:1160-1163; docs/state-format.md:136-138]

Remaining **semantic continuation gap**: the existing fork suite has named background-fetch and FIFO-push cuts, window-history coverage, and object-fetch cuts. It still needs a DMG window-restart save cut proving restart state continues identically after public save/load. Preserve each existing row's evidence origin: some cuts are guest-run reached; CRC-valid public-load seeded cuts establish load/continuation behavior, not guest reachability or hardware timing. [VERIFIED: tests/data/state-forks.json:548-1165,3156-; .planning/phases/GB-27-dmg-object-fetch-and-save-continuation/27-06-SUMMARY.md]

Audit the existing descriptor-to-witness/poison/mutant coverage rather than rebuilding it for every field. The Phase 27 fork suite already carries nondefault witnesses and omitted-assignment mutants for its named cuts; add the DMG window-restart cut with a distinguishable continuation and retain the public save/load path. Do not reconstruct sampled values from live VRAM/registers after loading. [VERIFIED: tests/test_state_fork.c:676-742,787-805,981-1068; tests/scripts/verify-state-forks.py:85-113; tests/data/state-forks.json:548-1165,3156-]

### State compatibility — adopted and implemented

<!-- DATA_58f0c932_START -->
The current tokens are `#define GBB_STATE_FORMAT_VERSION 2u` and `#define GBB_STATE_BEHAVIOR_VERSION 2u`. D-298 adopts the single exact-base `format-change` from 1/1 to 2/2; the loader rejects mismatched states as `GBB_STATE_UNSUPPORTED_VERSION` before parsing or applying the body. Battery persistence is unchanged and no state migration is provided. [VERIFIED: src/core/gabbaboy.c:828-829,5760-5766; .planning/context/DECISIONS.md:1142-1146; tests/data/state-compatibility.json:138-182]
<!-- DATA_58f0c932_END -->

The pin disposition and checker update are complete. Phase 28 should preserve that record and its tests; do not plan another token transition without a concrete newly evidenced wire change and immutable-base disposition. [VERIFIED: tests/data/state-compatibility.json:138-182; tests/scripts/verify-state-pins.py:250-307,330-364]

**Completed coupled edits to preserve:** Phase 27 updated the codec census, state-format contract and size limits with independent ordering/width/domain and missing-field negatives for the 222-descriptor ledger. Phase 28 should consume those controls and avoid treating the superseded 198/old-size checks as outstanding work. Do not rewrite historical evidence to claim that old snapshots covered new fields. [VERIFIED: tests/scripts/verify-state-contract.py:1160-1163; docs/state-format.md:136-138; Phase 27 evidence]

<!-- DATA_c4719d83_START -->
The current strict expectations include `"222 typed descriptors"`, `"maximum admitted descriptor body is 320690 bytes"`, and `"maximum emitted state is 320754 bytes"`; the checker also explicitly rejects `"format 1/behavior 1, 1/2, and 2/1 states"` before parsing or applying their bodies. [VERIFIED: tests/scripts/verify-state-contract.py:1160-1163; docs/state-format.md:136-138]
<!-- DATA_c4719d83_END -->

### CGB regression boundary

<!-- DATA_0a2dc8f5_START -->
The existing output dispatch is `if (model_is_dmg(m))`, then `else if (model_is_cgb(m) && m->exec_mode == GBB_MODE_CGB)`, then `else if (model_is_cgb(m))`. The compatibility mode is `GBB_MODE_CGB_DMG_COMPAT`; its allowed physical profile is `GBB_PROFILE_CGB_CPU_E`, while the DMG profile is `GBB_PROFILE_DMG_CPU_B`. [VERIFIED: src/core/gabbaboy.c:3667-3676,4590-4595]
<!-- DATA_0a2dc8f5_END -->

The current transfer code already branches to `ppu_transfer_dot_dmg` only for `model_is_dmg(m)`; CGB-native and CGB-compatibility continue through the pre-existing transfer path. Preserve that separation. The remaining Phase 28 CGB evidence gap is a focused old-path timing snapshot compared with a pinned pre-change source, covering shared mode/STAT/HBlank/bus boundaries. Record the exact baseline revision and observed fields before generating/comparing expectations. Existing color and HDMA partition tests do not alone establish this temporal comparison. No CGB mode-3 rewrite is in scope. [VERIFIED: src/core/gabbaboy.c:4144-4203,4206-4212; tests/test_cgb_hdma_partition.c:629-637; .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:23-24,39]

Reuse native and compatibility color/palette/priority, speed, partition/HDMA, frame, and state controls where applicable. Add the focused old-path timing snapshot against the explicitly pinned pre-change source, covering shared boundaries in both relevant execution modes and speeds where applicable. Report only software regression evidence, not hardware timing qualification. The precise snapshot fields remain a bounded planning choice. [VERIFIED: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:23-24; supporting seams: tests/CMakeLists.txt:3373-3459,4982-5023; tests/test_cgb_hdma_partition.c:629-637]

### Deterministic cost and PPU-heavy workload

<!-- DATA_77ea391b_START -->
Preserve these exact legacy limit values and workload pins: `ir_ratio_limit=110/100`, `ir_floor=100000000`, `determinism_limit=2/10000`, `realtime_floor=4.02`; `rom.tracer.consumed_half_dots=1000000`, `rom.libbet.consumed_half_dots=1000000`, and `rom.visible-demo.consumed_half_dots=999992`. The gated set is `ROMS=(tracer libbet visible-demo)`. [VERIFIED: tests/baseline/perf-gate-v1.txt:40-56; tests/scripts/run-perf-gate.sh:29]
<!-- DATA_77ea391b_END -->

The existing driver uses a same-job v0.2.0 build, one base Ir run and two head Ir runs, plus the native realtime floor. Do not replace a workload, change any correctness/consumption pin, widen tolerance or use a later faster baseline to make the new path pass. Retain seeded-regression and no-op-twin controls. [VERIFIED: tests/scripts/run-perf-gate.sh:144-162; tests/scripts/verify-perf-gate.py:270-287; .github/workflows/ci.yml:654-670]

The old measurement digest covers WRAM/HRAM, not frame pixels. Its own limitation note says the three ROMs barely exercise PPU/sprite/DMA/banking paths. A legacy gate pass therefore does not establish correctness or representative cost of the new PPU pipeline. [VERIFIED: tests/measure_core.c:41-47,128-144; tests/baseline/perf-gate-v1.txt:20-25]

**Remaining supplemental workload:** Reuse the smallest suitable existing project-owned DMG scene with active background, window, and object output. Before measurement, freeze its generator/ROM identity, boot/profile/mode, finite emulated work budget, and independent expected pixels/timing. Reject blank, early-stop, LCD-disabled, changed-output, or otherwise vacuous output. Do not add external fixtures or an Ir pass/fail threshold. [VERIFIED: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:28,41-45; tests/CMakeLists.txt:928-935]

Record the exact source/build/compiler/flags, executable and workload identities, host and Valgrind versions, profile/mode, requested and consumed emulated work, completed frames, pixel and timing digests, Cachegrind command/measurement boundary, raw Ir files, repeated counts and variation. Run the real measurement through Linux CI's existing Valgrind route. Retain raw values; do not infer host real-time speed from Ir. The official manual identifies Ir as executed instructions and recommends optimized profiling; counts are reproducible for fixed programs/inputs, while cache/branch simulation is separate. [VERIFIED: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:29; CITED: https://valgrind.org/docs/manual/cg-manual.html]

For the supplemental workload, measure the whole fixed harness consistently, including any output validation/digest work, and label that boundary. Do not compare it numerically with a core-only interval. A workload with LCD disabled, early stop, blank output or changed digest must fail its correctness/non-vacuity check before its cost is accepted. [VERIFIED: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:28-29]

## Don't Hand-Roll

| Problem | Use instead | Why |
|---|---|---|
| Snapshot encoding | Existing typed descriptor walker, scalar/relation validators and transactional loader | Keeps portable byte order and pre-mutation rejection in one place. [VERIFIED: src/core/gabbaboy.c:4515-4520,4557-4649,4908-4945] |
| Continuation proof | Existing poisoned-target fork and omitted-assignment source seam | A simple save/load/resave can pass when both sides omit a field; nondefault witnesses and a live divergent target discriminate omission. [VERIFIED: tests/test_state_fork.c:787-805,981-1068] |
| Performance judgment | Existing immutable limit ratchet and evaluator | Preserves workload/digest/work-count policy and real paired measurement. [VERIFIED: tests/scripts/verify-perf-gate.py:270-287; tests/scripts/run-perf-gate.sh:144-162] |
| New scene assets | Existing project-owned PPU guest helpers | Avoids reopening excluded external asset/model questions. [VERIFIED: .planning/context/DECISIONS.md:1132-1140; tests/CMakeLists.txt:928-935] |
| Claim acceptance | Add the Phase 28 source-bound report to current support documentation and connect its automated checker | Distinguish historical corpus results, project expectations, current software controls, CGB comparisons and cost receipts. Correct the stale Phase 25-current wording without changing Phase 25 evidence. [VERIFIED: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:32-33; tests/scripts/verify-ppu-fixtures.py:37-73; tests/scripts/verify-support-ledger.py; docs/ppu-corpus.md; docs/support/unreleased.md:1-7] |

## Runtime State Inventory

This is a state-format/behavior migration, not an application rename. No user state files, services, secrets or OS registrations were inspected or changed during research. Unknown external holdings are reported as unknown, not absent. [VERIFIED: this research's read-only command record]

| Category | Items found / observation boundary | Action required |
|---|---|---|
| Stored data | Native snapshot buffers and canonical golden records are part of the public contract; frontend-held states/slots may exist outside the repo and were not enumerated. The D-298 1/1→2/2 break is already recorded. [VERIFIED: docs/state-format.md:3-12,37-44; tests/scripts/verify-state-pins.py:14-15; .planning/context/DECISIONS.md:1142-1146] | Preserve rejection of old tokens before mutation and unchanged battery-save continuity; do not create another migration/disposition absent a new wire change. |
| Live service config | No service-config rename is required by the scoped portable codec change; external service holdings were not queried. [VERIFIED: .planning/REQUIREMENTS.md:23-26] | No service migration proposed. Retain required CI gate wiring. |
| OS-registered state | No registration rename is in scope; registrations were not queried. [VERIFIED: .planning/REQUIREMENTS.md:23-26] | None proposed; do not infer an OS inventory pass. |
| Secrets/env vars | No secret/env rename is in scope; values were not read. [VERIFIED: .planning/REQUIREMENTS.md:23-26] | Preserve existing credential handling; no secret migration. |
| Build artifacts/installed packages | Source-copy mutant executables and immutable-revision readers are generated by CMake. [VERIFIED: tests/CMakeLists.txt:5394-5442] | Reconfigure/rebuild at the final immutable revision; do not reuse artifacts from the old descriptor layout. Preserve released packages. |

## Common Pitfalls

1. **A valid-looking but incomplete snapshot.** Reinitializing latches or reading present VRAM after load loses already sampled bytes. Require witnessed pre/post-fetch cuts, distinct data and omitted-field controls. [VERIFIED: src/core/gabbaboy.c:3535-3561,3664-3678; tests/test_state_fork.c:787-805,981-1068]
2. **Window history mistaken for a restart cut.** Named background-fetch, FIFO-push, window-history and object-fetch rows already exist, but window-history is not a save at the restart boundary. Add the missing DMG window-restart save/load continuation cut; preserve the guest-run or seeded origin label for every case. [VERIFIED: tests/data/state-forks.json:548-1165,3156-; .planning/phases/GB-27-dmg-object-fetch-and-save-continuation/27-06-SUMMARY.md]
3. **Only scalar bounds.** Individually legal phase/index/count values may form an impossible state. Validate combined stage, latch availability, FIFO occupancy, alignment and active-model relationships using the new pipeline's actual reachability rules. Keep reachable-state saveability controls so validation does not reject legitimate states. [VERIFIED: src/core/gabbaboy.c:4557-4649; tests/CMakeLists.txt:5273-5298]
4. **Corrupt CRC masks a missing validator.** Recompute CRC after a semantic mutation so rejection reaches content validation; assert the entire target and observer projections remain unchanged. Existing semantic-bound tests use the unchanged-target rejection helper. [VERIFIED: src/core/gabbaboy.c:4934-4944; tests/test_state_codec.c:730-753]
5. **Default base hides compatibility evolution.** The CMake pin base defaults to the configured source revision; that compares a commit to itself. Qualification must explicitly name the pre-change immutable base and its exact disposition. [VERIFIED: tests/CMakeLists.txt:5301-5313]
6. **CGB pixels pass while timing changes.** The transfer scaffold is shared before output dispatch. Preserve native/compatibility timing and HDMA boundary observations separately from colour truth tables. [VERIFIED: src/core/gabbaboy.c:3517-3678; tests/test_cgb_hdma_partition.c:629-637]
7. **A green checker becomes a corpus pass.** Fixture-admission/refusal controls can pass while required ROM runs fail. Report all required rows and actual outcomes, and require all four eligible/executed cases for final corpus qualification. [VERIFIED: .planning/context/DECISIONS.md:1132-1140]

## Code Examples

These are existing source patterns to preserve, not implementations of the future pipeline.

### Validate before mutation

<!-- DATA_d61f8a03_START -->
```c
const uint8_t *body = bytes + GBB_STATE_HEADER_BYTES;
if (!state_validate(instance, body, body_size)) return GBB_STATE_INVALID_CONTENT;

const uint8_t old_rumble = instance->cart.rumble_on;
const int battery_changed = !state_battery_equal_projected(instance, body, body_size);
state_apply(instance, body, body_size);
state_apply_observers(instance, old_rumble, battery_changed);
return GBB_OK;
```
<!-- DATA_d61f8a03_END -->

[VERIFIED: src/core/gabbaboy.c:4938-4945]

### Assert changed pins against an explicit immutable base

<!-- DATA_eb72f4a9_START -->
Existing CMake test arguments are `--rev "${GBB_STATE_SOURCE_REV}" --base "${GBB_STATE_PIN_BASE_REV}" --check "$<TARGET_FILE:test_state_codec>" --repo "${PROJECT_SOURCE_DIR}"`; planning uses `--planning-check` with the same revision/base binding. Do not substitute current HEAD for both ends. [VERIFIED: tests/CMakeLists.txt:5301-5313]
<!-- DATA_eb72f4a9_END -->

## State of the Art

| Existing project approach | Required v0.5 change | Consequence |
|---|---|---|
| Screen-slot FIFO with live composition | Phase 27 fetched-data FIFO and partial fetch/object latches | Current saved state describes sampled data and progress under 2/2 and the 222-descriptor ledger. [VERIFIED: src/core/gabbaboy.c:645-678,828-829; tests/scripts/verify-state-contract.py:1160-1163] |
| Broad FIFO/window fork category | Named fetch/push/window-history/object cuts plus a missing window-restart save cut | Existing categories must be evaluated by origin and predicate; close the restart boundary specifically. [VERIFIED: tests/data/state-forks.json:548-1165,3156-; .planning/REQUIREMENTS.md:23] |
| Legacy CPU/device-heavy cost tripwire | Same tripwire plus representative PPU measurement | Preserve old limit; add distinct rendering/timing evidence. [VERIFIED: tests/baseline/perf-gate-v1.txt:20-25; .planning/REQUIREMENTS.md:25] |
| Earlier nine-candidate research | Active D-297 four-required/five-excluded checker and historical Phase 25 0/4 result | Keep the nine-candidate manifest as history; final report must not imply the old run applies to the Phase 27 source or turned green. [VERIFIED: tests/scripts/verify-ppu-fixtures.py:70-90; docs/ppu-corpus.md; .planning/context/DECISIONS.md:1132-1140] |

## Final Support and Evidence Wording

The active fixture checker pins exactly four admitted Mooneye identities and five excluded Mealybug identities. The historical Phase 25 report states that all four ran, two timed out and two returned source assertion-failure signatures; Phase 27 binds this result to the older implementation. `docs/ppu-corpus.md` still calls that run the current implementation's bounded run, so Phase 28 should relabel it as the historical Phase 25 source result and add only the final source-bound support statement to the pending/current evidence surface. Report no current-source corpus outcome. The locked scope forbids rerunning the external corpus. [VERIFIED: .planning/phases/GB-27-window-and-object-timing/27-EVIDENCE.md:70-72; docs/ppu-corpus.md:20-26; tests/scripts/verify-ppu-fixtures.py:70-90; docs/support/unreleased.md:1-7; .planning/context/DECISIONS.md:1132-1140]

Required limitations: Mooneye is author-attested suite evidence; project controls are independent software expectations; GabbaBoy observations are software execution under the declared bootless model. No new physical-console observation, hardware-equivalent boot claim, broad game compatibility, or CGB mode-3 qualification follows. Excluded Mealybug images retain their exact refusal reasons outside active totals. [VERIFIED: .planning/context/DECISIONS.md:1132-1140; .planning/REQUIREMENTS.md:26-40]

Preserve all v0.4 gaps independently: FIXT-01 Pending; Phase 24 Task 7 incomplete; Phase 20/21/23.1 verification stale; D-103 final-head gate unfulfilled; failed DMG-on-CGB Acid2 comparison unreplayed with cause unproven. New software tests do not retroactively close those records. Keep published release and archived source bytes untouched; update pending/current evidence surfaces rather than old versioned ledgers. [VERIFIED: .planning/STATE.md, Preserved Limits; .planning/ROADMAP.md:16-18; docs/support/unreleased.md:1-7]

## Environment Availability

| Dependency | Observed availability | Planning consequence |
|---|---|---|
| C compiler | Apple clang 21.0.0 found by version probe | Local compile controls available; no build executed in this research. [VERIFIED: command/version probe] |
| CMake/CTest | Both 4.4.3 | Existing local test tooling available. [VERIFIED: command/version probe] |
| Python | 3.15.2 | Local interpreter found; compatibility/support range was not inferred. [VERIFIED: command/version probe] |
| Valgrind | `command -v valgrind` returned no path | Real Ir measurement cannot be claimed locally. Existing Linux CI installs it and runs the actual gate; use that route. [VERIFIED: availability probe; .github/workflows/ci.yml:635-656] |
| Context7 | No callable tool and no `ctx7` command found | Official Valgrind and OWASP docs fetched with web tooling instead; no install proposed. [VERIFIED: tool inventory and availability probe] |

No external state/service endpoint is needed for continuation correctness. Native graphical apps, physical hardware and private games are unnecessary for the proposed automated qualification. No tests, builds, services or containers were started during this research. [VERIFIED: research command record; .planning/REQUIREMENTS.md:23-40]

## Validation Architecture

Validation is enabled in the active config. The following commands are proposed future validation, not results from this research. Reuse the implemented Phase 26–27 seams and add only the missing restart, pinned CGB timing, supplemental PPU cost, and final report controls. The open A3–A5 selections are resolved in Plans 28-02 through 28-05. [VERIFIED: .planning/config.json, workflow.nyquist_validation; RESOLVED: 28-02 through 28-05]

### Test framework

<!-- DATA_3046bd9a_START -->
The existing preset is `phase1`, with `binaryDir` `${sourceDir}/build`; build and test presets also use `phase1`. [VERIFIED: CMakePresets.json:5,11,17]
<!-- DATA_3046bd9a_END -->

| Property | Value |
|---|---|
| Framework | Existing CMake/CTest and C test programs; Python standard-library contract readers. [VERIFIED: tests/CMakeLists.txt:5273-5316,5394-5441] |
| Quick command | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(state_semantic_bounds\|state_canonical\|state_field_census\|state_portable_pins)$'` — existing test names; build/configure the exact intended revision first. [VERIFIED: tests/CMakeLists.txt:5273-5288,5303-5316] |
| Focused CGB command | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(cgb_attr_.*\|cgb_compat_internal_.*\|cgb_priority_.*\|cgb_hdma_partition_.*\|palette_cram_.*)$'` — supplement with the chosen exact old-path timing cases. [VERIFIED: tests/CMakeLists.txt:507-517,3373-3459] |
| Full suite command | `ctest --preset phase1 --output-on-failure --no-tests=error` after configure/build at the final immutable source. [VERIFIED: CMakePresets.json:17; .planning/config.json, workflow.test_command] |
| Cost command | `bash tests/scripts/run-perf-gate.sh --gate` in the existing Linux job; canned tests establish checker sensitivity, not a real count for the new core. [VERIFIED: .github/workflows/ci.yml:654-673; tests/cmake/perf.cmake:1-5] |

### Phase requirements → test map

| Requirement | Behavior | Test type and seam | Automated command / gap |
|---|---|---|---|
| PPU-07 | Exact future pixels/timing at each in-flight cut | Integration: public state API + fork witness/mutant system | Reuse existing named background-fetch, FIFO-push, window-history, and object-fetch cuts and per-field mutants; add the missing DMG window-restart save cut. Keep seeded public-load cuts distinct from guest-run reachability. CTest fixture dependencies can fan out to existing shards; do not call that whole fixture chain a sub-30-second check. [VERIFIED: tests/CMakeLists.txt:5394-5441,5462-5484; tests/data/state-forks.json:548-1165,3156-] |
| PPU-07 | Hostile fields reject before mutation | Unit/integration: codec bounds/relations and unchanged-target helper | Reuse existing `state_semantic_bounds`, `state_canonical`, `state_field_census`, and `state_portable_pins` CRC-correct scalar/relational negatives for the current descriptors; add a case only if final integration exposes an uncovered invariant. [VERIFIED: tests/CMakeLists.txt:5273-5316; tests/test_state_codec.c:730-753,1605-1616] |
| PPU-08 | Existing CGB native/compat rendering/timing unchanged | Regression/metamorphic: colour/priority/palette, speed/HDMA partitions, state matrix | Existing focused controls remain; the old-path timing snapshot is pinned to the pre-change source for the shared boundaries. [VERIFIED: tests/CMakeLists.txt:3373-3459,4982-5023; RESOLVED: 28-02-PLAN.md] |
| PPU-09 | Legacy budget unchanged and passing | Linux integration with actual Cachegrind plus evaluator negatives | Existing gate command; local `perf_gate_controls`, `perf_gate_canned_ir_over_limit` and `perf_gate_limits_schema` are fast policy controls, not measurement. [VERIFIED: tests/cmake/perf.cmake:73-106] |
| PPU-09 | PPU-heavy cost binds correct finite work/output | Integration + source-bound receipt check | The fixed generated BG/window/object scene and its finite work/output/receipt contract are specified in Plans 28-03/28-04. No existing command claims this coverage. [RESOLVED: 28-03/28-04-PLAN.md] |
| PPU-10 | Exact report rows, denominators, limitations and retained gaps | Contract: immutable final PPU report and claim controls | Reuse the active four/five admission authority and retain the historical 0/4 report accurately; add the final Phase 28 source-bound support result and claim checks without rerunning external fixtures. [VERIFIED: tests/scripts/verify-ppu-fixtures.py:70-90; docs/ppu-corpus.md; .planning/context/DECISIONS.md:1132-1140; RESOLVED: 28-05-PLAN.md] |

**Sampling:** give each new deliverable an automated positive check and meaningful negative control; run cheap field/codec/report controls during implementation and relevant CGB/fork controls per wave. Reserve the full integrated suite for the exact Phase 28 final head under the existing 600-second process limit. Phase 27 runs are not final-head evidence. Keep separate protected PR contexts fresh; do not invent manual UAT for these machine-observable contracts. [VERIFIED: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:37; AGENTS.md, Workflow contract; tests/CMakeLists.txt:5414-5441]

### Wave 0 gaps

- Audit the existing 222-descriptor field/fork matrix and add the missing DMG window-restart save cut; no new test framework or fixture corpus. [VERIFIED: tests/scripts/verify-state-contract.py:1160-1163; tests/data/state-forks.json:548-1165,3156-]
- Preserve the already completed D-298 1/1→2/2 compatibility disposition and its negative controls; no second transition is pending. [VERIFIED: .planning/context/DECISIONS.md:1142-1146; tests/data/state-compatibility.json:138-182]
- Keep plan count at no more than eight, including the reserved gap slot; do not add a phase, external test or dependency. [VERIFIED: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:39]
- Pin the focused CGB old-path timing snapshot to the pre-change source, without adopting hardware expectations. [RESOLVED IN: 28-02-PLAN.md]
- Freeze the separate PPU-heavy workload, output/timing digest and receipt validation; use the existing Linux Valgrind gate environment. The legacy gate remains unchanged and does not replace this separate receipt. [VERIFIED: availability probe; .github/workflows/ci.yml:635-656; .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:27-29; RESOLVED IN: 28-03/28-04-PLAN.md]
- Reuse the active four/five fixture authority and publish a final source-bound support result while preserving the historical Phase 25 0/4 report; do not rerun the external corpus under the locked scope. [VERIFIED: tests/scripts/verify-ppu-fixtures.py:70-90; docs/ppu-corpus.md; .planning/context/DECISIONS.md:1132-1140; RESOLVED IN: 28-05-PLAN.md]

## Security Domain

Security enforcement is enabled. The exposed boundary is untrusted serialized state, plus bounded local reports/fixture metadata, rather than a web login service. Preserve transactional rejection and portable size/index arithmetic. [VERIFIED: .planning/config.json, workflow.security_enforcement; src/core/gabbaboy.c:4908-4945]

ASVS is a web-application standard; use relevant controls as guidance, not a claim of complete ASVS conformance. Version its categories rather than copying the older template numbering. [CITED: https://owasp.org/www-project-application-security-verification-standard/]

| ASVS 5.0.0 area | Applicability to this phase | Standard control |
|---|---|---|
| V1.4 Memory, String, and Unmanaged Code | Yes | Checked bounds/overflow and safe pointer arithmetic for descriptor sizes, FIFO indexes and fixed arrays. |
| V1.5 Safe Deserialization | Yes | Fixed allowed field schema and domains; validate fully before apply. |
| V2 Validation and Business Logic | Yes | Document scalar and contextual/relational state invariants; reject malformed combinations. |
| Authentication/session/authorization | No new such feature | No remote identity/session mechanism is introduced by this native codec work. |
| Cryptography | No new cryptographic design | Existing CRC is corruption detection, ROM SHA is identity; neither authenticates state. |

Category names and unmanaged-code/deserialization guidance are from the official versioned standard. The applicability judgments are this research's mapping to the observed native codec, not certification. [CITED: https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.json] [VERIFIED: docs/state-format.md:37-50; src/core/gabbaboy.c:4908-4945]

| Threat pattern | STRIDE | Mitigation / negative control |
|---|---|---|
| Forged stage/count/index or oversized/truncated body | Tampering / denial of service | Validate sizes and every field/relationship before mutation; CRC-correct hostile fields, truncation and unchanged-target controls. [VERIFIED: src/core/gabbaboy.c:4911-4939; tests/test_state_codec.c:730-753] |
| Valid scalar combination causing invalid object/FIFO indexing | Tampering / denial of service | Extend relational invariants from actual pipeline state; reject before state_apply. [VERIFIED: src/core/gabbaboy.c:4557-4649,4938-4943] |
| Missing restore assignment hidden by reset defaults | Tampering / integrity loss | Nondefault witness, distinct poisoned target, omitted-assignment proof and future-output comparison. [VERIFIED: tests/test_state_fork.c:787-805,981-1068,1150-1174] |
| Report row omission or unsupported claim | Repudiation / evidence integrity | Checker-owned fixed four-ID active inventory, independent counts and causal mutation controls; preserve excluded/history data. [VERIFIED: .planning/context/DECISIONS.md:1132-1140] |

## Assumptions Log

These were implementation details within the discretion explicitly recorded in CONTEXT.md, not owner-approval gates. The plans now select the values below without expanding the locked scope or plan cap. [VERIFIED: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:41-45]

| ID | Claim/recommendation | Where | Risk if wrong |
|---|---|---|---|
| A3 | Resolved in Plan 28-02: per-line mode/STAT/IF/LY/LYC, HBlank and VRAM/OAM bus observations with one LCD-enable origin for native normal/double speed and compatibility normal speed against the pinned pre-change source. | CGB/validation | Colour pass could conceal a shared timing change. |
| A4 | Resolved in Plans 28-03/28-04: one generated BG/window/object scene, exact finite work, independently checked pixel/timing output, and separately reported actual repeated Ir without a new threshold. | Performance/validation | Vacuous workload or incomparable counts. |
| A5 | Resolved in Plan 28-05: tracked `28-EVIDENCE.md`, linked from current corpus/support docs, with a canonical source digest and a separate final-head receipt binding the report blob. | Evidence/validation | Stale report wording or unsubstantiated current-source corpus claims. |

## Open Questions (RESOLVED)

1. **(RESOLVED)** The narrow CGB snapshot records the native and compatibility execution modes, speed where applicable, every active line's mode/STAT/IF/LY/LYC state, HBlank entry, and VRAM/OAM guest bus observations around the shared boundary, plus frame and complete-row digests. It uses one LCD-enable time origin and an immutable pre-change baseline. Plan 28-02 owns the exact frozen schema and comparison. [RESOLVED IN: 28-02-PLAN.md Task 1]
2. **(RESOLVED)** The supplemental workload is a fixed generated guest scene with visible background, window, and objects; it runs for an exact finite half-dot budget and checks public pixels, active frames, and timing rows before any cost result is accepted. The whole fixed measurement executable is the recorded Cachegrind boundary. Actual Ir observations are collected only through the existing Linux Valgrind route, separately from the unchanged legacy gate, with no new threshold. Plans 28-03 and 28-04 own the workload and receipt contracts. [RESOLVED IN: 28-03-PLAN.md Tasks 1–2; 28-04-PLAN.md Tasks 1–3]
3. **(RESOLVED)** The tracked source-bound report is `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md`. It links from `docs/ppu-corpus.md` and `docs/support/unreleased.md`, with contract checks through `verify-ppu-qualification.py` and current support integration through `verify-support-ledger.py --check-ppu-unreleased`. Its canonical source/expectation digest excludes only the report itself and generated receipts; the later exact-final-head receipt binds the report blob and final commit. The historical four/five inventory and Phase 25 0/4 result remain distinct, with no ROM rerun or current-source corpus claim. [RESOLVED IN: 28-05-PLAN.md Tasks 1–3]

## Sources

### Primary local source — verified this session

- Active AGENTS.md, state/project/roadmap/requirements/config, D-297, D-298, current Phase 28 CONTEXT, v0.5 summary/architecture and v0.4 retained-limit sections; current source governs over earlier nine-candidate research. [VERIFIED: files opened during this session; .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:16-45]
- Core instance, transfer/output dispatch, descriptor ledger, scalar/relation validation and public loader; exact line citations appear beside claims. [VERIFIED: src/core/gabbaboy.c:519-549,754-758,854-877,3517-3678,4337-4360,4557-4649,4908-4945]
- State format, compatibility data, codec/fork C tests, immutable pin/fork/contract readers, CMake registration, CGB colour/HDMA/partition tests, performance limits/driver/evaluator and Linux workflow. [VERIFIED: source excerpts cited above]

### Official documentation — MEDIUM confidence

- [Valgrind Cachegrind manual](https://valgrind.org/docs/manual/cg-manual.html): Ir interpretation, reproducibility, optimized profiling and measurement options; read 2026-12-03. [CITED: https://valgrind.org/docs/manual/cg-manual.html]
- [OWASP ASVS project](https://owasp.org/www-project-application-security-verification-standard/) and [version 5.0.0 JSON](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.json): versioned native-memory/deserialization applicability guidance; read 2026-12-03. [CITED: official links]

Research-plan seam selected Context7 for Valgrind and websearch for ASVS. Context7 tool/CLI were unavailable; official documentation was read via web fallback. The confidence classifier returned MEDIUM for verified websearch; digests were cached with that tier. No external package was discovered/recommended. Graph context was disabled. [VERIFIED: research-plan, classify-confidence, research-store, graphify status and availability outputs]

## Metadata

| Area | Confidence | Reason |
|---|---|---|
| Existing stack and codec/test seams | HIGH for directly read local facts | Source and test definitions opened this session; no execution pass inferred. |
| Final field inventory and CGB coverage subset | MEDIUM | Fields and state contract are implemented; Phase 28 still needs the restart witness and final-head CGB snapshot qualification. |
| Performance policy | HIGH for local policy; MEDIUM for official tool interpretation | Exact limits and paired driver read; no local Valgrind measurement available or attempted. |
| Final evidence wording | HIGH for adopted constraints; MEDIUM for report interface | D-297/requirements fix allowed claims; actual corpus outputs remain future evidence. |

**Research date:** 2026-12-05. Reconciled the existing research against the committed Phase 28 CONTEXT and immutable Phase 27 evidence; do not refresh unchanged upstream background or old qualification matrices. No source/test implementation, build or test execution was performed by this research agent. [VERIFIED: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:3-4; task scope and command record]

## D-319 Recovery Research Addendum (2026-12-07)

This dated addendum preserves the 2026-12-05 Phase 28 research above and adds only the newly authorized D-319 preflight route. The owner-locked route is to merge a protected PR containing only the manual preflight workflow, create and review one candidate on the existing dedicated preflight ref, rotate the removed diagnostics key, refresh the source-bound report, dispatch once, and proceed to the still-unspent qualification attempt only if the authenticated preflight readback fully passes. [VERIFIED: .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md:138; .planning/context/DECISIONS.md:1292-1304]

### Official GitHub Actions findings

| Question | Verified behavior | Planning consequence |
|---|---|---|
| Does `workflow_dispatch` work before merge? | The trigger only receives events when its workflow file exists on the repository default branch; GitHub's manual-run page likewise requires the workflow on the default branch. [CITED: [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch); [Manually running a workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)] | First merge the workflow-only bootstrap PR through the existing protected review and checks. Its required PR checks are a separate gate, not evidence for the qualification. The manual-only workflow itself does not run on that PR or merge. |
| Can manual dispatch select a branch? | The Actions UI's Run workflow flow includes a Branch selector. For `workflow_dispatch`, `GITHUB_REF` is the branch or tag receiving dispatch, and `GITHUB_SHA` is the last commit on that selected ref. [CITED: [Manually running a workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow); [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch)] | Use the UI Branch selector for the one authorized preflight and choose the frozen dedicated candidate branch. Before dispatch, verify that branch resolves to the reviewed candidate; afterward require authenticated `head_branch`, full `head_sha`, and record `ref`/`sha` to match the exact expected branch and candidate. |
| Can the dispatch request name a commit SHA directly? | The documented REST `ref` parameter is a branch or tag name; the docs do not define a raw commit SHA as a supported dispatch selector. GitHub also says the run uses the workflow version present at the event's associated SHA/ref. [CITED: [Create a workflow dispatch event](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event); [Workflows](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows)] | Treat the branch/tag as the dispatch selector and the full candidate SHA as a post-dispatch acceptance condition. Do not treat a branch name as proof of exact source. Keep the branch unchanged after review; if the run's SHA/ref or workflow source differs, terminalize without another dispatch. Ensure the candidate ref carries the exact reviewed manual-only workflow because GitHub runs the workflow version associated with that ref. |
| Any dispatch-channel caveat? | The event reference says API/CLI can target any branch or tag once a workflow has run at least once; the manual UI instructions separately document selecting a branch. Running a workflow manually requires repository write access. [CITED: [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch); [Manually running a workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)] | Prefer the documented UI branch selector so the single preflight does not depend on an extra first run through API/CLI. If the candidate branch is not selectable or write access is unavailable, stop; the D-319 budget does not authorize a setup dispatch or alternate trigger. |
| What does a rerun change? | `GITHUB_RUN_ATTEMPT` increments on reruns while `GITHUB_RUN_ID` stays the same. [CITED: [Variables reference](https://docs.github.com/en/actions/reference/workflows-and-actions/variables)] | Keep attempt 1 as an invariant. Do not rerun. A later attempt is not a substitute for the single authorized dispatch. |

### D-319 implementation recommendations

1. **Protected bootstrap PR:** Start from `main` and include only `.github/workflows/phase28-observability-preflight.yml`; configure it for `workflow_dispatch` only. Merge only after the ordinary exact-head required review/check gate. The repository's normal `ci.yml` also listens for `pull_request`, so its bootstrap PR checks remain distinct from the no-test preflight and cannot qualify Phase 28. [VERIFIED: `.planning/context/DECISIONS.md:1296-1298` quotes “First create a bootstrap branch from `main`” and “a protected PR containing only .github/workflows/phase28-observability-preflight.yml, configured for workflow_dispatch only”; `.github/workflows/ci.yml:3-7` quotes `on:`, `pull_request:`, `types: [opened, synchronize, reopened]`, `push:`, and `branches: [main, gsd/phase-28-continuation-performance-and-scope-qualification]`]

2. **One selected-ref dispatch:** After the protected merge, freeze the reviewed candidate on the existing dedicated ref and dispatch it exactly once from the UI. Do not enter the full SHA as a REST `ref`; select the dedicated branch and validate the resulting run against the full candidate SHA. The run must also identify the expected event and ref; any mismatch or unavailable readback is terminal. [CITED: [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch); [REST dispatch endpoint](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event)]

3. **Checker event change without weaker identity checks:** Change only the preflight's expected trigger from the prior push event to the documented manual event in the API query, authenticated run/attempt expectations, artifact record, and synthetic positive fixture. Change the wrong-event negative control to reject a push run. Keep the exact repository, workflow ID/path, dedicated branch/ref, full SHA, attempt 1, unique run, exactly one expected successful job, accessible logs, artifact ID/name/origin/size/digest/archive, and record-to-log-to-run equality checks. Add positive dispatch and negative push/wrong-ref/wrong-SHA controls; do not loosen the exact workflow-path matcher. [VERIFIED: `tests/scripts/verify-ppu-qualification.py:51-62` quotes `QUALIFICATION_REPOSITORY = "szTheory/gabbaboy"`, `PREFLIGHT_BRANCH = "gsd/phase-28-observability-preflight"`, `PREFLIGHT_REF = f"refs/heads/{PREFLIGHT_BRANCH}"`, `PREFLIGHT_WORKFLOW = ".github/workflows/phase28-observability-preflight.yml"`, `PREFLIGHT_JOB = "record"`, and `PREFLIGHT_API_FILES = (\"workflow-run.json\", \"workflow-attempt.json\", \"workflow.json\", \"workflow-jobs.json\", \"workflow-artifacts.json\")`; lines 1032-1035 define exact bare/ref-qualified path forms. Current run expectation is `\"head_branch\": PREFLIGHT_BRANCH, \"event\": \"push\"`, `\"run_attempt\": 1, \"status\": \"completed\", \"conclusion\": \"success\"` at lines 1062-1065; record expectation is `\"event\": \"push\", \"ref\": PREFLIGHT_REF, \"sha\": rev` at lines 1131-1140; the run query/filter is at lines 1230-1240; the synthetic current event and wrong-event control are `\"event\": \"push\"` and `event=\"workflow_dispatch\"` at lines 1330-1336 and 1403-1412.]

4. **Keep the two resource gates separate:** The preflight stays one read-only, no-test job with the existing 15-minute cap, no checkout/build/emulator tests/CTest/profiler/Cachegrind, and a run-bound record artifact. GitHub documents `timeout-minutes` as the maximum job duration before cancellation and supports least-privilege token permissions; preserve the existing `contents: read` scopes without adding credentials or write scopes. Bootstrap PR required CI is still required but is not a preflight receipt. Only after a complete authenticated one-run preflight may the still-unspent single qualification attempt proceed, retaining its existing 60-minute native, 40-minute performance, 600-second Cachegrind, and per-test limits. [VERIFIED: `.github/workflows/phase28-observability-preflight.yml:3-16` values are quoted below; `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md:108` quotes “The preflight job has a 15-minute cap and runs no emulator tests, CTest, build, profiler, or Cachegrind”; `.planning/context/DECISIONS.md:1302` quotes “60-minute native Linux job, 40-minute performance job, 600-second Cachegrind cap, and all per-test limits.” [CITED: [Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)]]

### In-repo values read for this addendum

The existing workflow currently has this push-only trigger; replace its trigger with the manual event in the bootstrap/candidate source while keeping the remaining one-job record/artifact behavior under review:

```yaml
on:
  push:
    branches: [gsd/phase-28-observability-preflight]
```

[VERIFIED: `.github/workflows/phase28-observability-preflight.yml:3-5`]

The current job-level setting is:

```yaml
permissions:
  contents: read
jobs:
  record:
    name: record
    runs-on: ubuntu-22.04
    timeout-minutes: 15
    permissions:
      contents: read
```

Its project-defined steps write and upload the record; the current checker allows these exact names and runner-generated setup/post steps:

```python
required_steps = {
    "Write the run-bound preflight record",
    "Upload the run-bound preflight record",
}
allowed_runner_steps = {"Set up job", "Complete job", "Post Upload the run-bound preflight record"}
```

[VERIFIED: `.github/workflows/phase28-observability-preflight.yml:7-48`; `tests/scripts/verify-ppu-qualification.py:1093-1106`]

The normal CI push allowlist is exactly:

```yaml
on:
  pull_request:
    types: [opened, synchronize, reopened]
  push:
    branches: [main, gsd/phase-28-continuation-performance-and-scope-qualification]
```

Thus the dedicated preflight branch is not in the current push allowlist; recheck the actual reviewed candidate before dispatch. [VERIFIED: `.github/workflows/ci.yml:3-7`]

The checker currently requires the preflight run and artifact record to say `"event": "push"`, and its run listing asks for `event=push`. These are the event fields to change; preserve the other quoted identity values above and the record schema. It also requires the supplied revision to match `HEX40 = re.compile(r"^[0-9a-f]{40}$")` and returns a terminal error instead of permitting a second readback after receipt/terminal evidence exists. [VERIFIED: `tests/scripts/verify-ppu-qualification.py:101,1047-1071,1131-1143,1178-1186,1230-1242`]

### Execution caveats and stop conditions

- Confirm the repository Actions UI exposes the candidate branch after the workflow-only PR is merged. The actual repository write permission, UI availability, and live settings were not accessed during research. If dispatch cannot be made exactly once on the intended branch, stop without testing a fallback.
- Because dispatch runs the workflow revision associated with the selected ref, include and review the exact manual workflow on the candidate branch and keep it covered by the source-bound report. Do not assume that merging the bootstrap copy alone makes a different candidate-ref copy identical.
- A successful bootstrap PR check does not satisfy the preflight. A successful preflight only authorizes the one conditional full qualification attempt; it does not satisfy PPU-07–PPU-10 or waive independent receipt verification and protected product PR review/check/merge gates.
- Missing, duplicated, failed, inaccessible, ambiguous, wrong-event, wrong-ref, wrong-SHA, wrong-workflow, wrong-job, or invalid artifact/log evidence is terminal. Preserve the actual evidence, leave the requirements pending, and do not retry, dispatch a diagnostic, fall back to push, or open the product PR.

### Sources and confidence for this addendum

- **Official GitHub documentation (MEDIUM confidence; primary sources checked 2026-12-07):** [workflow_dispatch event semantics](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch); [manual workflow execution and UI branch selection](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow); [REST dispatch `ref` parameter](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event); [workflow revision associated with event ref](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows); [run variables and attempt semantics](https://docs.github.com/en/actions/reference/workflows-and-actions/variables); [job timeout and permissions syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax). The research confidence seam classified verified websearch as MEDIUM; no claim here depends on an undocumented API behavior.
- **Local constraints (HIGH confidence for the quoted source values):** D-319 decision and Phase 28 CONTEXT were opened directly; the workflow, normal CI filter, Plan 28-06, and checker source lines cited above were read this session. No tests, builds, Actions API calls, credentials, or external state changes were used.
- **No new package install is required.** The workflow continues to use the existing pinned artifact action and Python standard library.

## D-320 Bootstrap Policy-Guard Addendum (2026-12-07)

**Supersedes the D-319 workflow-only bootstrap recommendation above for bootstrap file scope only.** The bootstrap PR must contain exactly two files: `.github/workflows/phase28-observability-preflight.yml` and the narrowly changed `.github/scripts/verify-workflow-policy.py`. D-320 records: “expand only the bootstrap PR to include `.github/workflows/phase28-observability-preflight.yml` and `.github/scripts/verify-workflow-policy.py` with narrowly scoped exact admission for the manual-only workflow and its existing diagnostic-only 15-minute cap.” The dispatch rules and one-run limit above are unchanged. [VERIFIED: `.planning/context/DECISIONS.md:1292-1294`]

### Exact bootstrap policy delta

- In the protected main-based policy, register only the exact preflight workflow path in the closed workflow set and the existing read-only workflow checks. Update its dedicated policy predicate to accept only the exact manual trigger, with no inputs, while continuing to require the existing workflow name/path, read-only permissions, one fixed record job, 15-minute timeout, fixed record/upload steps, and exact artifact contract. Do not add a general workflow exclusion or broaden the allowed trigger/job/action shapes. [VERIFIED: D-320 says “narrowly scoped exact admission for the manual-only workflow”; the current policy's exact workflow-set check compares `present != set(WORKFLOWS)` at `.github/scripts/verify-workflow-policy.py:4562-4568`. Its preflight predicate currently includes `_trigger_names(tree) != {"push"}`, `set(tree["jobs"]) != {"record"}`, `job.get("runs-on") != "ubuntu-22.04"`, `str(job.get("timeout-minutes")) != "15"`, and `job.get("permissions") != {"contents": "read"}` at lines 2324-2342. The plan specifies `on: workflow_dispatch` “with no inputs” at `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md:199`.]
- Register the single `phase28-observability-preflight.yml:record` timeout in the policy checker's existing diagnostic-only treatment: require literal 15 minutes, label it diagnostic-only, and keep it outside measured timing claims. Preserve normal ledger coverage and rejection for all other timed jobs; do not add a fabricated sample/citation or weaken the ledger's closed-world checks. The Phase 28 source already documents the intended precedent: `# D-316 authorizes this one diagnostic-only 15-minute cap without timing claims or a fabricated citation.`, `preflight_key = "phase28-observability-preflight.yml:record"`, and `yaml_timeouts.pop(preflight_key) != 15 or preflight_key in ledger` [VERIFIED: `.github/scripts/verify-workflow-policy.py:3890-3896`]. D-320 requires the bootstrap policy to carry this exact treatment while leaving the timeout ledger active [VERIFIED: `.planning/context/DECISIONS.md:1294`].
- Keep both protections active in the bootstrap PR: the exact closed workflow set and the ordinary timeout-ledger judgment. D-320 records that the observed main base rejects the workflow as unlisted and that the timeout gate also rejects it without its narrowly scoped diagnostic registration; these are correctness gates. [VERIFIED: `.planning/context/DECISIONS.md:1294` quotes “the workflow policy checker treats the new workflow as unlisted, and the timeout ledger requires an explicit row for its `record` job. These are correctness gates, not discretionary checks.”]

### Required policy controls and limits

Add focused policy-checker controls alongside the exact admission. The positive fixture uses the manual-only workflow with the fixed 15-minute diagnostic job. Negative fixtures must demonstrate rejection of an unknown or broadened workflow and mutations to its exact path, trigger/inputs, permissions, job/steps/artifact contract, or timeout; also reject a wider timeout and any ordinary timing-ledger row for the diagnostic-only job. Preserve the existing CI branch-overlap check. These controls establish that only the intended workflow is admitted while both gates still reject nearby unsafe variants. [VERIFIED: `.planning/context/DECISIONS.md:1294` quotes “Include focused positive and negative controls for the exact workflow path/trigger/permissions/job/timeout and unknown or broadened workflows. Keep the closed-world workflow policy and timeout ledger active”; `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md:192-203` details the intended positive/negative directions and protected bootstrap gate.]

Keep the PR diff to those two files; do not edit `.github/ci-timeouts.json`, CI wiring, branch protection, or unrelated workflow rules. The plan requires “an exact two-file diff with no other changes,” and its timeout treatment says “literal 15 minutes and no ledger row.” The bootstrap must pass ordinary protected review and required checks. Its CI checks remain a prerequisite only, not a preflight receipt or qualification result. D-320 adds no plan, phase, retry, review-fix round, qualification attempt, or resource allowance. [VERIFIED: `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md:201-203`; `.planning/context/DECISIONS.md:1294`]

### Dispatch semantics remain unchanged

The manual workflow still must be present on the default branch before it can be dispatched. The UI Branch selector is documented; use it for the candidate branch unless retained authenticated evidence proves the workflow has already run and justifies the documented API/CLI branch selector. In either channel, the run must resolve to the reviewed full candidate SHA. The REST `ref` parameter remains a branch or tag name, and the API/CLI first-run caveat still applies. Choose the channel before submission. **No priming run, dispatch to the default branch, raw commit-SHA `ref`, alternate channel after submission, or second dispatch is authorized.** Make the one candidate dispatch only after the workflow and policy bootstrap PR has passed its protected gates and merged; if the needed branch cannot be selected, stop without an extra run. [CITED: [GitHub manual workflow execution](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow); [workflow_dispatch event and ref semantics](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch); [REST dispatch `ref` contract](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event)] [VERIFIED: `.planning/context/DECISIONS.md:1294` keeps the protected bootstrap gates and one-dispatch route; `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md:215` explicitly prohibits priming, default-branch dispatch, literal SHA refs, alternate channel, and second submission while making CLI conditional on retained authenticated prior-run evidence.]

**D-320 confidence:** HIGH for the recorded scope and local policy facts read this session; GitHub dispatch behavior remains MEDIUM-confidence primary-documentation evidence as cited in the D-319 addendum. No tests, external operations, or credentials were used for this addendum.

## D-321 Coverage-Gate Review Addendum (2026-12-07)

Independent review of the protected bootstrap candidate found that `tests/scripts/verify-workflow-policy-coverage.py` freezes the accepted policy-source AST and the exact six CTest group names. Therefore the D-320 two-file projection cannot pass coverage when the policy checker changes; a local follow-up that removed the seventh group also failed the exact-source coverage assertion. The reviewer additionally found that the proposed controls lacked stable IDs, so the helper group could report success without proving any preflight controls.

The bounded correction keeps the existing six groups and uses the already registered `workflow_policy_group_helpers` test. Instrument the policy checker with stable completion markers for one positive and 15 negative controls, then add exactly those IDs to `tests/data/workflow-policy-controls.json`. Update `tests/scripts/verify-workflow-policy-coverage.py` to admit only the exact reviewed policy-source snapshot and scoped AST delta, independently derive the expected 16 helper rows, and retain the immutable baseline commit/hash, baseline controls, historical lineages, and existing group contract. Commit the policy source first; pin its immutable commit and blob digest from the later coverage/registry commit to avoid self-reference. The plan requires verifying commit reachability and digest both in a disposable projection of the permitted merge mode and from fresh main after protected merge. If branch protection cannot preserve the pin, stop before any dispatch.

No change is made to CMake, `tests/expected-tests.txt`, policy group names, test timeout, workflow/timeout gates, dependency set, protected review/check/merge gates, number of plans, or the manual-preflight and conditional-qualification budgets. This is a four-path bootstrap correction only; the existing six groups and their ordinary gates remain active. The source review was read-only, and no new tests, pushes, merges, credentials, or workflow runs were used to produce this finding.

**D-321 confidence:** HIGH for the repository coverage checker, existing CTest registration, local candidate result, and reviewer findings. Protected merge-method availability and source-pin reachability remain live conditions to verify before and after merge.


## D-322 hosted rerun semantics (2026-12-08)

The installed GitHub CLI documents `gh run rerun RUN_ID --failed` as rerunning failed jobs and their dependencies. GitHub's current documentation says a rerun keeps the original GITHUB_SHA and GITHUB_REF and reruns jobs that depend on the selected failed jobs; jobs outside the rerun retain their previous outputs. This means the D-322 operation is limited to the two failed installed-package jobs plus their dependent preview-package-smoke aggregate, while the successful player job is not rerun. Sources: [GitHub rerun workflow documentation](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs), [GitHub CLI gh run rerun manual](https://cli.github.com/manual/gh_run_rerun). The live run must still be checked against the exact authorized run/head before invocation.
