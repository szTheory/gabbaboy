# Phase 28: Continuation, Performance, and Scope Qualification - Context

**Gathered:** 2026-12-05
**Status:** Ready for planning

<domain>
## Phase Boundary

Qualify the completed DMG fetch/window/object pipeline at the final v0.5 head. Prove public save/load continuation at the required in-flight cuts, protect the existing CGB-native and DMG-compatibility paths with focused software regression evidence, retain the legacy deterministic cost gate while adding a separately reported PPU-heavy measurement, and publish source-bound support wording that states the actual results and limits. This phase does not reopen the external ROM corpus, change the v0.4 dispositions, rewrite CGB mode-3 timing, or qualify physical hardware or broad game compatibility.

</domain>

<decisions>
## Implementation Decisions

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

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Scope, requirements, and adopted decisions
- `.planning/ROADMAP.md` §Planning and Approval Boundary and §Phase 28 — goal, success criteria, plan cap, final-head and milestone boundaries.
- `.planning/REQUIREMENTS.md` — exact PPU-07 through PPU-10 requirements and out-of-scope limits.
- `.planning/context/DECISIONS.md` D-297 — exact four-case/five-exclusion corpus, authorized v0.5 scope, and preserved v0.4 limits.
- `.planning/context/DECISIONS.md` D-298 — adopted 1/1-to-2/2 native-state break and strict old-state rejection.
- `.planning/context/DECISIONS.md` D-308 — final Phase 27 requirement disposition and declared DMG software boundary.
- `.planning/STATE.md` §Preserved Limits and §Owner Handoff — retained v0.4 gaps, current phase, and no-hardware/no-gameplay boundary.
- `AGENTS.md` — test/resource limits, immutable evidence, protected merge, state and milestone workflow requirements.

### Phase 28 research and final Phase 27 evidence
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-RESEARCH.md` — reconciled field census, continuation gaps, CGB boundary, legacy and supplemental performance evidence, and support wording.
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-PATTERNS.md` — closest source/test/report patterns and missing seams.
- `.planning/phases/GB-27-window-and-object-timing/27-VERIFICATION.md` — final Phase 27 goal verification and current requirement status.
- `.planning/phases/GB-27-window-and-object-timing/27-CONTEXT.md` — DMG-only implementation boundary, evidence rules, and state contract carried into this phase.
- `.planning/phases/GB-27-window-and-object-timing/27-EVIDENCE.md` — exact source-bound Phase 27 evidence and support exclusions.
- `.planning/phases/GB-27-window-and-object-timing/27-06-SUMMARY.md` — existing public continuation/fork work and its evidence origin.

### State and continuation implementation
- `src/core/gabbaboy.c` — PPU dispatch, live in-flight fields, descriptor ledger, relational validation, and validate-before-apply loader.
- `docs/state-format.md` — current 2/2 state contract and 222-descriptor size census.
- `tests/test_state_fork.c`, `tests/data/state-forks.json`, `tests/scripts/verify-state-forks.py` — public save/load continuation, witnessed cuts, origin labels, field omission controls, and immutable inventory checks.
- `tests/test_state_codec.c`, `tests/scripts/verify-state-contract.py`, `tests/scripts/verify-state-pins.py` — semantic rejection, state field census, compatibility pins, and transactional behavior.

### CGB, cost, and support-report patterns
- `tests/test_cgb_hdma_partition.c`, `tests/test_cgb_speed_fixture.c`, `tests/test_cgb_colour.c`, and `tests/test_cgb_colour_internal.c` — existing CGB output, speed, HDMA, partition, and state controls.
- `tests/measure_core.c`, `tests/scripts/run-perf-gate.sh`, `tests/scripts/verify-perf-gate.py`, and `tests/baseline/perf-gate-v1.txt` — existing deterministic cost workloads, immutable policy, and receipt evaluation.
- `.github/workflows/ci.yml` — existing Linux Valgrind installation and performance gate route.
- `tests/scripts/verify-ppu-fixtures.py`, `tests/scripts/verify-support-ledger.py`, `docs/ppu-corpus.md`, and `docs/support/unreleased.md` — corpus evidence, support claims, and managed current/unreleased documentation.
- `tests/CMakeLists.txt` and `tests/expected-tests.txt` — automated test registration and immutable inventory patterns.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- The portable core already stores all new PPU state per instance and routes the fetched pipeline only through the supported physical DMG profile.
- The fork harness can run uninterrupted and restored instances through identical future inputs; it already poisons receiving instances and tests field omissions.
- Existing CGB color, speed, state, HDMA, frame-digest, and partition tests provide regression controls for the preserved CGB path.
- The existing Cachegrind driver/evaluator and Linux CI job already produce the unchanged legacy performance qualification.
- The Phase 25 fixture checker and support-ledger validator provide source-bound report and claim-validation patterns.

### Established Patterns
- Serialized state is explicit, portable, validated before application, and compared against an immutable base when format pins change.
- State-fork reports distinguish naturally guest-reached boundaries from CRC-valid public-load seeded states.
- CGB-native and CGB-compatibility paths are selected separately from the physical DMG path; color tests alone do not establish unchanged timing.
- The legacy cost gate is policy-stable. Supplemental Ir is evidence only unless a separate threshold is authorized.
- All requirements use automated checks with causal negative controls; phase closure uses the final verifier and shared UAT-closure checker.

### Integration Points
- Add the missing DMG window-restart witness to the state-fork harness, inventory, and immutable checker without weakening existing per-field controls.
- Compare the focused CGB shared-boundary observations against an explicit immutable pre-change source.
- Add the supplemental PPU-heavy workload and receipt through the existing test/performance tooling and CI Valgrind path.
- Bind the Phase 28 report to final source/results and update the current corpus/support wording without rewriting Phase 25 evidence or archived v0.4 documents.

</code_context>

<specifics>
## Specific Ideas

- The owner prefers source, rights, provenance, and forensic work to be handled independently. Ask for gameplay only if a true hands-on observation is needed, and explain that action in plain terms.
- Treat software tests as evidence about this emulator's declared model. They do not show what a physical console does or prove broad game compatibility.
- Keep failed corpus results visible as failures; admission and checker success do not turn them into passing emulator behavior.

</specifics>

<deferred>
## Deferred Ideas

No new ideas were added. Existing future requirements for physical DMG qualification, CGB mode-3 timing, and broad game compatibility remain deferred in `.planning/REQUIREMENTS.md`.

</deferred>

---

*Phase: 28-Continuation, Performance, and Scope Qualification*
*Context gathered: 2026-12-05*
