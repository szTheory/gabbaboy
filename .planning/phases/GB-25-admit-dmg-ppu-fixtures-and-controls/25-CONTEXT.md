# Phase 25: Admit DMG PPU Fixtures and Controls - Context

**Gathered:** 2026-12-03
**Status:** Updated under D-297; four-case Mooneye scope approved and milestone work authorized

<domain>
## Phase Boundary

Admit the four pinned Mooneye DMG PPU timing ROMs and provide an offline runner that preserves each case's identity and reports truthful outcomes. Keep the five Mealybug identities and their unresolved rights/model evidence in the historical/excluded inventory. This phase qualifies inputs and the reporting/control contract; it does not implement the new pixel FIFO or variable mode-3 behavior. The renderer's current results must be recorded as observed, including failures. Keep v0.4's accepted gaps, failed Acid2 disposition, archive bytes, and CGB timing boundary unchanged. No physical-hardware claim is in scope.

</domain>

<decisions>
## Implementation Decisions

### Required corpus
- **D-01 (amended by D-297):** Require exactly the four already-researched Mooneye DMG timing ROMs: `intr_2_mode3_timing.s`, `intr_2_mode0_timing.s`, `hblank_ly_scx_timing-GS.s`, and `intr_2_mode0_timing_sprites.s`. The trusted active inventory is exactly these four IDs. Preserve all five Mealybug IDs in the durable excluded/history inventory with their source pins and unresolved rights/model reasons; they are outside the active denominator, never eligible, executed, or passed. Do not import suites, add CGB claims, contact authors, or search for replacements.
- **D-02 (amended by D-297):** Before a case is admitted or consumed, qualify its immutable source and helper closure, build tool and recipe, exact ROM bytes, notice/rights, author-stated model applicability, software launch/result protocol, and finite emulated-time and wall-clock limits. Use half-dot caps of 1,123,584 for each interrupt-timing case, 11,235,840 for `hblank_ly_scx_timing-GS.s`, and 56,179,200 for the sprite case, plus a 60-second parent wall cap per case. These source-derived limits are conservative software-work policies, not measured runtime claims; a timeout remains a timeout and does not authorize a larger cap. For the sprite case, record the exact project-generated zero-font bytes, layout, recipe, notice, and why its visual content does not affect test assertions. Build and repeat-build the four ROMs with the pinned WLA-DX tool, then bind their exact sizes/digests before setting them eligible. Any missing source, rights, model, protocol, budget, or payload evidence leaves that row ineligible and blocks admission. The software boot profile is not a hardware power-on claim.
- **D-03 (retained and clarified by D-297):** Preserve evidence classes and renderer outcomes separately: Mooneye results are author-attested suite expectations for named models, project-owned controls are independent software expectations, and GabbaBoy results are software execution. A GabbaBoy comparison is not a new hardware observation. A renderer mismatch remains `fail`; never relabel it as an admission or harness pass. Project-owned controls must independently cover pixel/fetch, window, object, palette/priority, and boundary behavior previously associated with Mealybug images.

### Fixture provenance and rights
- **D-04 (amended by D-297):** Check the exact admitted ROM bytes, and any expected-output bytes actually selected by a future authorized corpus, into the repository with per-file size and SHA-256 identities, adjacent applicable notices, and a complete case-level provenance record. Include test fixtures/notices in source archives while keeping them out of installed consumer packages. Review rights for every selected source, helper, submodule, font, and other asset; an upstream repository license alone does not close an asset's rights.
- **D-05:** Keep fixture reproduction in an explicit, separately invoked workflow. Pin upstream commits/trees and included source closure, builder source/version, build commands/flags/patches, and generated output digests. Reproduction must compare to the checked-in bytes and report drift; it must not update ordinary test inputs implicitly. Ordinary CTest and core/consumer builds stay offline and do not require RGBDS, WLA-DX, ImageMagick, Pillow, Git LFS, or a new dependency. Continue using Python's standard library for bounded PNG/manifest handling.

### Result protocol
- **D-06 (amended by D-297):** Make a bounded machine-readable per-case ledger the result authority; use concise CTest diagnostics for navigation. Keep one row for every one of the four required Mooneye IDs, including invalid, wrong-model, or missing entries. Derive totals from those rows. Successful admission and corpus execution require exactly four eligible and four executed rows. No filter, skip, missing file, malformed record, or model mismatch may shrink the active inventory or produce success. Report the five excluded Mealybug IDs separately as excluded/unqualified; do not calculate an active pass percentage for them.
- **D-07:** Record each row's family, stable case ID, expected model and oracle class, eligibility, execution, terminal outcome, and bounded reason. Outcomes are exactly `pass`, `fail`, `invalid`, `wrong_model`, `missing`, or `timeout`; eligibility and execution are separate facts. Require exact inventory membership, unique IDs, consistent row/count totals, finite per-case timeouts, and bounded/strict JSON parsing. Write the report atomically before returning failure for any non-pass case. Positive and negative controls must demonstrate a known pass, changed output as fail, and invalid, wrong-model, missing, and timeout classification. Protocol-control CTests must be named so their success cannot be mistaken for renderer correctness.

### the agent's Discretion
- The owner explicitly delegated all three discussion areas to the reviewed recommendations. The planner may choose JSON key names, report file placement under the build tree, checker decomposition, and concise CTest naming within these locked semantics. Prefer existing CMake, C17, and Python standard-library patterns; add no dependency without a demonstrated in-scope need.

### Qualification outcome and replanning boundary (historical record; current route is D-297)
- Historical outcome: the first execution of 25-01 halted at Task 2's source gate with `source_qualified=0/9` and `eligible=0/9`. No external payload was admitted and PPU-01/02 were Pending. This remains the truthful outcome under the original nine-case contract; it is not retroactively converted to a pass.
- Current route under D-297: the owner authorized a bounded contract revision and autonomous milestone continuation. Only the four pinned Mooneye cases are active requirements. Their source review supports scoped reproduction, but they remain 0/4 eligible until exact ROM outputs, exercised protocol, and both finite budgets are recorded. Build/reproduction may proceed under the replacement plan; execution must remain capped and report all four rows. No Phase 26 implementation starts until the amended Phase 25 gate passes.
- The five Mealybug cases still need affirmative rights for the embedded font and selected screenshots, a source-backed DMG-CPU-B mapping, a pinned RGBDS version, a qualified bootless PPU start/capture protocol, and finite runtime limits. Do not infer these from the repository license, `DMG-blob`, or source filenames.
- The four Mooneye cases have pinned source, rights, model, and tool evidence. Static tracing now records a software launch/result protocol and conservative half-dot cap candidates, but those candidates are not yet qualified manifest values: no PPU ROM was built or run, and no wall-clock limit or ROM output digest exists. The project-owned zero-font generator is only a rights-safe replacement candidate; it does not qualify a ROM or execution profile.
- Preserve all five Mealybug IDs and refusal reasons in historical/excluded records. Do not use their payloads, infer rights/model provenance, or treat exclusion as qualification. No new candidates, author contact, boot ROM, physical-hardware evidence, or CGB timing claims are allowed.
- The original nine-case planning discussion and 0/9 outcome remain in the discussion log and 25-01 summary. Project-owned controls and later requirements remain independently required; four timing ROMs do not prove rendered pixel correctness.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Scope and project constraints
- `.planning/ROADMAP.md` — Phase 25 goal, success criteria, fixed candidate boundary, plan cap, and stop/rescope conditions.
- `.planning/REQUIREMENTS.md` — PPU-01 and PPU-02 admission and result requirements.
- `.planning/PROJECT.md` — DMG/CGB product boundary and unchanged v0.4 disposition.
- `.planning/STATE.md` — current project state and accepted v0.4 gaps.
- `.planning/context/DECISIONS.md` — D-096 dependency preference, D-099 source/model-qualified corpus protocol, D-100 evidence-class distinctions, and active archival constraints.
- `.planning/phases/GB-23-qualified-v0-4-0-release/23-CONTEXT.md` — component-level fixture rights, evidence claims, and consumer-package exclusion policy.
- `.planning/phases/GB-23.1-close-v0-4-requirement-and-verification-gaps/23.1-CONTEXT.md` — fail-closed standard-library checker and narrowly scoped control conventions.
- `.planning/phases/GB-24-resolve-remaining-v0-4-evidence-and-verification-gaps/24-CONTEXT.md` — v0.4 closeout limits and retained dispositions.

### v0.5 evidence and implementation seams
- `.planning/research/v0.5/SUMMARY.md` — synthesis and immutable primary-source links for the candidate suites and technical background.
- `.planning/research/v0.5/FEATURES.md` — candidate behavior coverage and evidence limits.
- `.planning/research/v0.5/STACK.md` — no-dependency stack and existing fixture/build patterns.
- `.planning/research/v0.5/PITFALLS.md` — denominator, provenance, model, and outcome failure modes.
- `fixtures/mooneye/SOURCES.md`, `fixtures/mooneye/manifest.json`, `fixtures/mooneye/LICENSE.txt`, and `fixtures/mooneye/FONT-LICENSE.txt` — existing Mooneye pin, source closure, rights record, and generated font replacement precedent.
- `fixtures/ppu/SOURCES.md` and `fixtures/ppu/manifest.json` — pinned source evidence, the original nine-case audit, the D-297 four-case active inventory, and explicit exclusions/blockers.
- `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-01-SUMMARY.md` and `25-CONTINUE.md` — immutable execution outcome, review status, and the current source-gate stop.
- `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-RESEARCH.md` — refreshed source review and the evidence limits behind the inconclusive plan.
- `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-PATTERNS.md` — current tracked analogs and blocked downstream targets.
- `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-VALIDATION.md` — current controls, missing coverage, and withdrawn task map.
- `tests/scripts/verify-ppu-fixtures.py` — bounded active-inventory checker and source qualification gate; after migration its refusal controls must preserve exactly four required identities and five separate historical exclusions.
- `cmake/VerifyMooneye.cmake` — existing CPU/timer-only Mooneye admission contract; keep it separate and intact.
- `tests/scripts/reproduce-mooneye.sh` — existing pinned WLA-DX reproduction pattern.
- `tests/scripts/verify-age-m3-pixels.py` — bounded standard-library PNG parsing and comparison pattern.
- `tests/scripts/verify-fixture-admission.py` — existing immutable fixture/product admission patterns; reuse narrowly rather than copying its unrelated product policy wholesale.
- `tests/test_ppu.c` and `tests/CMakeLists.txt` — project-owned guest controls and CTest registration patterns.
- `src/core/gabbaboy.c` — current PPU timing implementation for understanding the baseline whose outcomes Phase 25 records; implementation changes belong to later phases.
- `CMakeLists.txt` — source/test fixture installation boundary and project build setup.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `tests/scripts/verify-age-m3-pixels.py` already contains a bounded PNG decoder using Python's standard library; adapt it for only the pinned Mealybug format and bytes.
- `tests/scripts/verify-fixture-admission.py` provides patterns for strict identities, allow-listed paths, and fail-closed admission; keep the new PPU policy small and separate from product-fixture rules.
- `fixtures/mooneye/` and `tests/scripts/reproduce-mooneye.sh` establish exact source/builder/notice records and a separately invoked WLA-DX reproduction path.
- `tests/test_ppu.c` creates small guest programs and independent expectations without an assembler, suitable for positive and negative harness controls.

### Established Patterns
- CMake/CTest and project-owned C tests are the normal test path. Python stdlib is used for bounded repository checkers and image parsing; do not add a parser, test framework, or image package.
- External fixture identities and source closures are pinned; ordinary tests consume checked-in bytes without network or toolchain downloads.
- Guest observation, evaluator result, author expectation, model applicability, and hardware evidence remain distinct. Test output cannot upgrade one evidence class into another.
- The source audit is deliberately metadata-only before qualification. Its self-tests prove refusal and identity preservation, not fixture admission or renderer correctness.

### Integration Points
- Keep PPU cases in a new, separate inventory/runner. `cmake/VerifyMooneye.cmake` is deliberately CPU/timer-only and must not be widened to PPU cases.
- Register admission/protocol checks alongside the existing PPU CTest patterns. Keep the current renderer's corpus result visible even when it fails, while naming protocol-control tests so their pass only establishes reporting behavior.
- The runner reads existing core behavior through the current test interface; Phase 25 does not alter `src/core/gabbaboy.c` or public APIs.
- Existing CMake install rules keep project test fixtures out of consumer packages; preserve that boundary for the new corpus.
- `src/core/gabbaboy.c` has a DMG-CPU-B post-boot profile, but its PPU mode/LY/STAT startup values are explicitly marked model-unknown; `tests/test_ppu.c` demonstrates bounded guest runs and observer-based project-owned controls, not qualification of external ROM startup assumptions.

</code_context>

<specifics>
## Specific Ideas

- All recommendations are DMG-only and software-evidence-only. No CGB PPU qualification, physical-hardware claim, v0.4 gap change, or Acid2 replay is authorized by this phase.
- Keep the active required corpus at exactly four Mooneye DMG timing ROMs. Preserve the five Mealybug DMG image candidates as excluded historical records with their unresolved rights/model blockers. Do not claim image-oracle coverage from Mooneye or infer pixel behavior from the renderer itself.
- Preserve the owner's preference from D-096: another small local helper is preferable to another dependency when it remains clear and maintainable.
</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within Phase 25 scope.

</deferred>

---

*Phase: 25-Admit DMG PPU Fixtures and Controls*
*Context gathered: 2026-12-03*
