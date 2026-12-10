# Phase 26: Fetch-Latched DMG Pixels - Context

**Gathered:** 2026-12-04
**Status:** Ready for planning

<domain>
## Phase Boundary

Implement the supported DMG background/window fetch path so map and plane bytes are sampled at named stages, retained in per-instance state, decoded into a bounded raw-color FIFO, and cannot be changed retroactively by later memory/register changes. Specify startup and fine-scroll pixels/timestamps with independent project-owned expectations. Preserve partial-fetch continuation and the explicit native-state compatibility break. Keep CGB behavior, Phase 27 window restart/object timing, and Phase 28 final qualification outside this phase.

This is a declared software behavior target. Project controls and the four admitted Mooneye timing cases do not establish physical DMG hardware equivalence. User gameplay or a human reading of images is not required for these deliverables.

</domain>

<decisions>
## Implementation Decisions

### Supported profile and data ownership
- **D-01:** Apply the fetched-pixel path only to the supported DMG profile. Preserve existing native CGB and DMG-on-CGB compatibility rendering and timing.
- **D-02:** Sample map identity and tile data at named fetch stages; sample low/high plane bytes independently when their stages run. Decode sampled bytes into raw color indices owned by the bounded per-instance FIFO. Keep palette lookup at output/composition so palette behavior is not hidden in the fetch FIFO.
- **D-03:** Use the existing machine dot coordinator and fixed instance storage. Do not add a second scheduler, dynamic queue, or shared scratch state.

### Timing contract and evidence limits
- **D-04:** Use Pan Docs for the broad fetch/FIFO and scroll model, and the public-netlist DMG-CPU-B timing model as an additional software reference for fetch-stage and startup behavior. The latter is a simulation/model reference, not a measured console result or an official Nintendo specification.
- **D-05:** Independently author expected pixels and timestamps before changing rendering logic. Use causal before/after controls to show which later output changes when backing bytes change before versus after the corresponding fetch.
- **D-06:** State the supported startup and fine-scroll contract explicitly. Follow a source only where it supplies a clear ordering at GabbaBoy's modeled time resolution. When exact coincident-write ordering is not established at that resolution, keep it outside the phase's claims; do not present a guessed tie-break as hardware behavior.
- **D-07:** Window map/data selection and its fetched data path are in scope. Detailed window restart/stall timing and object fetch/stall behavior remain Phase 27 work.
- **D-08:** Keep the four pinned Mooneye ROMs as timing observations only. Do not treat their results as pixel-image references, hardware observations, or broad compatibility proof. Keep the five excluded Mealybug cases excluded.

### Native state and verification
- **D-09:** Apply D-298: advance native state format and behavior versions together from `1/1` to `2/2`; reject version-1 states as unsupported before applying the body; do not migrate old coordinate-FIFO state; leave battery persistence unchanged. **Reversibility: one-way** — restoring acceptance of version-1 states after changing serialized PPU meaning would require a migration or a second compatibility break. Update public format documentation, pins, the single exact-base `format-change` disposition, and state contract/pin checkers with positive and negative controls.
- **D-10:** Serialize and validate all introduced partial-fetch/FIFO fields in the same implementation slice. Keep validate-before-apply behavior and prove per-instance isolation with interleaved-machine controls. Use focused save/load forks at reachable partial-pipeline cuts.
- **D-11:** Automate all in-repository checks with negative controls. These source, rights, model, and software-contract checks are assistant-owned; ask the owner to play/test only if a later requirement truly needs a perceptual or physical-hardware observation.

### the agent's Discretion
- Choose the smallest explicit stage/state representation that satisfies the sampling contract and remains bounded.
- Choose focused test placement in existing PPU/state targets and the narrowest useful new checker, preserving existing project conventions.
- Reuse existing source-qualified fixture bytes and standard-library/CMake/CTest tooling; add no dependency or new external fixture.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Scope and adopted decisions
- `.planning/ROADMAP.md` §Phase 26 — phase goal, acceptance criteria, cap, and Phase 27/28 boundary.
- `.planning/REQUIREMENTS.md` — exact PPU-03 requirement.
- `.planning/context/DECISIONS.md` D-297 — supportable software corpus, evidence limits, and preserved v0.4 boundaries.
- `.planning/context/DECISIONS.md` D-298 — adopted `1/1` to `2/2` state break and required checker/doc work.
- `.planning/phases/GB-26-fetch-latched-dmg-pixels/26-RESEARCH.md` — local code seams, risks, tests, and state-compatibility analysis.
- `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-VERIFICATION.md` — truthful current corpus and owned-control outcomes; preserve failures.
- `AGENTS.md` — project safety, scope, workflow, testing, evidence, and protected-merge requirements.

### Core and validation seams
- `src/core/gabbaboy.c` — PPU instance fields, fetch progression, output composition, coordinator ordering, state descriptors/validation, and validate-before-apply load path.
- `tests/test_ppu.c` — current independent pixel and timeline controls.
- `tests/test_state_codec.c` and `tests/test_state_fork.c` — state round-trip and continuation control patterns.
- `tests/data/state-forks.json` — registered state-fork inventory and current PPU cuts.
- `tests/scripts/verify-state-pins.py` — compatibility disposition and evidence binding.
- `tests/scripts/verify-state-contract.py` and `tests/scripts/verify-state-mutants.py` — serialized field census, contract checks, and mutation anchors.
- `tests/CMakeLists.txt` — focused CTest registration and build/test target conventions.
- `docs/state-format.md` — public native-state compatibility contract.

### External timing references (model guidance, not hardware qualification)
- [Pan Docs pixel FIFO](https://raw.githubusercontent.com/gbdev/pandocs/master/src/pixel_fifo.md) — documented fetch/FIFO overview.
- [Pan Docs scrolling](https://raw.githubusercontent.com/gbdev/pandocs/master/src/Scrolling.md) — scroll sampling behavior and model distinctions.
- [DMG timing model: fetcher](https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/fetcher.md) — public-netlist and simulation-derived DMG-CPU-B fetch reference.
- [DMG timing model: startup and fine scroll](https://raw.githubusercontent.com/ajoneil/dmg-timing-spec/main/src/bg-pipeline/startup-fine-scroll.md) — simulation-derived startup/fine-scroll reference.
- [DMG timing model README](https://github.com/ajoneil/dmg-timing-spec) — provenance and limitations of the model; its CC0 licensing does not turn it into an official or measured hardware specification.
- [Pan Docs issue 578](https://github.com/gbdev/pandocs/issues/578) — documents unresolved timing-penalty interactions; do not treat the issue as a settled behavioral oracle.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- The fixed `ppu_fifo` ring and instance-owned PPU fields in `src/core/gabbaboy.c` provide bounded storage and ownership; extend them instead of adding globals or dynamic allocation.
- `tests/test_ppu.c` already builds guest programs and records independent pixel/timeline expectations; extend its white-box observation and causal-control patterns.
- State descriptor, scalar/relational validation, and validate-before-apply paths already exist in `src/core/gabbaboy.c`; update each with every new serialized field.
- Existing `state_fork`/codec fixtures and CTest registrations provide continuation, corruption, and rejection patterns.

### Established Patterns
- Keep one half-dot/dot coordinator; DMA ordering precedes the PPU dot callback.
- Mode-3 guest VRAM writes are blocked, so fetch causality tests need clearly labeled private test-only backing-memory injection plus separate guest bus checks.
- Preserve raw BG color through fetch/output and palette resolution at composition; do not queue final shades or screen coordinates for the DMG fetched path.
- Native state is portable field-by-field serialization. Validate all fields and their relationships before mutating the destination instance.
- State descriptor counts, documentation strings, compatibility pins, old-base dispositions, and mutation anchors are coupled and must change together.

### Integration Points
- DMG-only fetch-stage progression and output composition in `src/core/gabbaboy.c`; explicitly preserve CGB and compatibility-profile paths.
- Reset, line/LCD transitions, and FIFO backpressure must initialize or preserve each new latch/cursor consistently.
- `docs/state-format.md`, state pin/contract checkers, `tests/data/state-forks.json`, and focused PPU/state CTests must remain aligned with the new serialized meaning.

</code_context>

<specifics>
## Specific Ideas

Give the implementation a compact table of which address/register/byte is sampled at each named stage, which value remains live until output, and what the independent test expects. A trace alone is insufficient: pair read observations with changed backing data and resulting output so the trace cannot prove its own correctness. Explicitly separate what the emulator guarantees in its software timeline from what is unknown about same-time physical DMG bus collisions.

</specifics>

<deferred>
## Deferred Ideas

- Detailed window restart/stall and object fetch/stall timing belong to Phase 27.
- Cross-phase final CGB regression, integrated continuation qualification, performance/corpus reporting, and final support claims belong to Phase 28.
- Physical DMG hardware measurements are outside the authorized v0.5 scope; no hardware-equivalence claim is implied.

</deferred>

---

*Phase: 26-Fetch-Latched DMG Pixels*
*Context gathered: 2026-12-04*
