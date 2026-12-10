# Phase 27: Window and Object Timing - Context

**Gathered:** 2026-12-05
**Status:** Ready for planning

<domain>
## Phase Boundary

Implement supported DMG window and object fetch progress on the Phase 26 machine timeline. Compose fetched background/object data with the declared transparency, palette, and priority rules; derive mode 0 from exactly 160 emitted pixels; and make STAT, LY, and CPU VRAM/OAM access observe that same transfer boundary. Serialize and validate new continuation state. Keep unsupported edge/model behavior explicit. This is software-model evidence, not physical hardware qualification.

</domain>

<decisions>
## Implementation Decisions

### Scope and evidence boundary
- **D27-01:** Use exactly the four pinned Mooneye timing ROMs already authorized by D-297; keep the five Mealybug image cases excluded with their recorded reasons. Keep author-attested suite expectations, project-owned controls, and GabbaBoy software output distinct.
- **D27-02:** Author independent expected pixels and event tables before changing renderer behavior. Never derive expectations from the renderer under test. Preserve existing failures and timeouts as failures; do not enlarge budgets or claim hardware equivalence.
- **D27-03:** Do not add fixtures, contact authors, run physical hardware, change CGB timing, or replay v0.4 evidence.

### Window support
- **D27-04:** Build ordinary window entry/restart on the existing background FIFO and shared dot loop. Flush stale background pixels and restart the fetch source while preserving visible output position and unrelated object metadata.
- **D27-05:** Support only window and WX/toggle edge cases that have independent expected behavior and source-backed controls. Follow the conservative research recommendation for unsettled complex WX/toggle edges: label them unsupported rather than guess.
- **D27-06:** Retain any window condition or line-progress latch needed to reproduce supported behavior after save/load; do not recompute a past event from current registers.

### Object composition and timing
- **D27-07:** Fetch object bytes into bounded instance-owned progress/metadata. Use raw color index zero for transparency and nonzero raw background indices for background priority, regardless of palette shade.
- **D27-08:** Resolve object rank before applying the winning object's behind-background flag: smaller X wins on DMG and OAM order breaks ties. A lower-ranked object does not show through when the winner is hidden by nonzero background.
- **D27-09:** Advance object fetch work on the existing emulated timeline. Keep mode 0 output-driven; do not use a fixed deadline or a summed per-object penalty. The 160th visible emission and the single mode transition own all HBlank, STAT, LY, and CPU access observations.
- **D27-10:** Preserve line cadence while transfer stalls shorten HBlank. Do not claim dot-level ordering where the admitted suite only observes M-cycle windows.

### State and implementation shape
- **D27-11:** Reuse the fixed background FIFO, per-instance PPU fields, existing coordinator/mode setter, explicit state descriptors, and validate-before-apply loader. Add bounded object/window fields only where required by controls and continuation.
- **D27-12:** Extend the unreleased v0.5 state format already advanced to 2/2 by D-298 with Phase 27's complete fields before the first protected merge. Do not publish an intermediate Phase 26-only state schema or add another version break within this milestone; reject older released 1/1 states as already specified.
- **D27-13:** Keep core implementation in portable C17 with fixed storage and no new dependency, scheduler, global scratch state, image library, or adapter timing path.

### Verification
- **D27-14:** Use original project-owned guests, independent expected pixel/event tables, causal negative controls, public save/load continuation forks, and focused PPU/state/DMA tests. Every deliverable gets an automated check and a negative control.
- **D27-15:** Run focused phase checks during implementation. Reserve the integrated cross-platform suite for Phase 28's exact final head and the protected PR route; do not refresh Phase 25's historical ROM run.
- **D27-16:** No gameplay, image-reading, or physical-hardware action is required from the owner for these software deliverables.

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `src/core/gabbaboy.c` has the instance-owned background FIFO, dot progress, window/object scan data, output stage, mode setter, state descriptors, and validate-before-apply load path.
- `tests/test_ppu.c` builds original guests and checks pixels, timestamps, register writes, and mode boundaries; `tests/test_state_codec.c` and `tests/test_state_fork.c` cover hostile states and reachable continuation cuts.
- `tests/CMakeLists.txt` and `tests/expected-tests.txt` are the existing focused test registration and immutable inventory seams.

### Established Patterns
- Keep one machine clock and one owner for the transfer-to-HBlank transition.
- Store fetched raw color indices and object metadata; apply live palette values at output. Keep state per instance and explicitly serialized.
- Use fixed-size bounded queues, validate field ranges and relationships before state apply, and test corruption without partial mutation.
- Treat Mooneye as author-attested software-suite evidence and project-owned pixel/timestamp expectations as a separate evidence class.

### Integration Points
- The DMG-only PPU fetch/output path in `src/core/gabbaboy.c` must integrate with CPU bus restrictions, STAT/LY behavior, reset/LCD paths, and native-state codec validation.
- Extend the existing PPU/state tests and checkers; leave public API, player/adapter timing, CGB behavior, and fixture admission policy unchanged.

</code_context>

<specifics>
## Specific Ideas

- Treat `.planning/phases/GB-27-window-and-object-timing/27-RESEARCH.md` and D-297/D-298 in `.planning/context/DECISIONS.md` as the existing implementation and compatibility authority.
- Use the cited Pan Docs pixel FIFO, Window, and OAM references only as documented model guidance; use the pinned Mooneye sprite timing source for the declared CPU observation windows, not as a hardware trace.

</specifics>

<deferred>
## Deferred Ideas

- Complex WX/toggle edge behavior without independent, source-backed expected observations.
- Physical DMG hardware qualification, new external fixture searches, Mealybug screenshots, and any CGB timing changes.

</deferred>
