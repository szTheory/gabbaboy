# Phase GB-25: Admit DMG PPU Fixtures and Controls — Research Refresh

**Researched:** 2026-12-03
**Domain:** Fixed DMG PPU fixture source qualification and offline result reporting
**Confidence:** MEDIUM

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
### Required corpus
- **D-01:** Require the fixed researched set of nine cases: five Mealybug images (`m3_bgp_change.asm`, `m3_scx_low_3_bits.asm`, `m3_lcdc_tile_sel_change.asm`, `m3_window_timing_wx_0.asm`, `m3_lcdc_obj_size_change_scx.asm`) and four Mooneye timing ROMs (`intr_2_mode3_timing.s`, `intr_2_mode0_timing.s`, `hblank_ly_scx_timing-GS.s`, `intr_2_mode0_timing_sprites.s`). Use only the Mealybug `DMG-CPU B` reference image for each image case and run the Mooneye cases under the declared `DMG-CPU-B` profile. The fixed inventory is five Mealybug plus four Mooneye IDs; preserve each ID even when it is missing or rejected. Do not import whole suites, add CGB claims, or search without a bound for replacements.
- **D-02:** Before any Phase 26 renderer implementation begins, qualify every required case's immutable source and transitive asset closure, build recipe/tool identity, exact ROM/reference bytes, notice and rights, model, boot/capture protocol, and finite execution budget. The Mooneye sprite case requires review of its `common.s`/font helper closure. Use the project's existing generated zero-font replacement precedent only if its exact bytes, layout, recipe, and effect on the test protocol are recorded; do not silently redistribute an asset with unresolved rights. If a required case cannot be fully qualified, stop and rescope before implementation. Do not drop it from the denominator or infer a pass from its absence.
- **D-03:** Preserve evidence classes and current renderer outcomes separately: Mealybug images are author-emulator software expectations, Mooneye results are author-attested expectations for named hardware models, and GabbaBoy results are software execution. A GabbaBoy comparison is not a new hardware observation. A renderer mismatch remains `fail`; do not relabel it as an admission or harness pass.

### Fixture provenance and rights
- **D-04:** Check the exact admitted ROM and expected-image bytes into the repository with per-file size and SHA-256 identities, adjacent applicable notices, and a complete case-level provenance record. Include test fixtures/notices in source archives while keeping them out of installed consumer packages. Review rights for every selected source, helper, submodule, image, font, and other asset; an upstream repository license alone does not close an asset's rights.
- **D-05:** Keep fixture reproduction in an explicit, separately invoked workflow. Pin upstream commits/trees and included source closure, builder source/version, build commands/flags/patches, and generated output digests. Reproduction must compare to the checked-in bytes and report drift; it must not update ordinary test inputs implicitly. Ordinary CTest and core/consumer builds stay offline and do not require RGBDS, WLA-DX, ImageMagick, Pillow, Git LFS, or a new dependency. Continue using Python's standard library for bounded PNG/manifest handling.

### Result protocol
- **D-06:** Make a bounded machine-readable per-case ledger the result authority; use concise CTest diagnostics for navigation. Keep one row for every one of the nine required IDs, including invalid, wrong-model, or missing entries. Derive eligible and executed totals from those rows and require nonzero denominators for both fixture families. No filter, skip, missing file, malformed record, or model mismatch may shrink the fixed candidate inventory or produce a successful corpus run.
- **D-07:** Record each row's family, stable case ID, expected model and oracle class, eligibility, execution, terminal outcome, and bounded reason. Outcomes are exactly `pass`, `fail`, `invalid`, `wrong_model`, `missing`, or `timeout`; eligibility and execution are separate facts. Require exact inventory membership, unique IDs, consistent row/count totals, finite per-case timeouts, and bounded/strict JSON parsing. Write the report atomically before returning failure for any non-pass case. Positive and negative controls must demonstrate a known pass, changed output as fail, and invalid, wrong-model, missing, and timeout classification. Protocol-control CTests must be named so their success cannot be mistaken for renderer correctness.

### the agent's Discretion
- The owner explicitly delegated all three discussion areas to the reviewed recommendations. The planner may choose JSON key names, report file placement under the build tree, checker decomposition, and concise CTest naming within these locked semantics. Prefer existing CMake, C17, and Python standard-library patterns; add no dependency without a demonstrated in-scope need.

### Qualification outcome and replanning boundary
- The first execution of 25-01 halted at Task 2's source gate: `source_qualified=0/9` and `eligible=0/9`. No ROM or PNG payload was built or admitted; PPU-01 and PPU-02 remain Pending. This is a blocked outcome, not phase success.
- Keep the nine fixed IDs and the existing fail-closed admission contract. Replanning may address the missing evidence route, but Tasks 3 and 25-02 through 25-05 must not execute until the source, rights, model, build, boot/capture, and finite-budget prerequisites are evidenced and each fixture family has a nonzero eligible denominator.
- The five Mealybug cases still need affirmative rights for the embedded font and selected screenshots, a source-backed DMG-CPU-B mapping, a pinned RGBDS version, a qualified bootless PPU start/capture protocol, and finite runtime limits. Do not infer these from the repository license, `DMG-blob`, or source filenames.
- The four Mooneye cases have pinned source, rights, model, and tool evidence. Static tracing records a software launch/result protocol and conservative half-dot cap candidates, but no ROM was built or run and no wall-clock limit or output digest exists. The project-owned zero-font generator is only a rights-safe replacement candidate; it does not qualify a ROM or execution profile.
- Preserve all nine IDs as visible and ineligible where evidence is absent. Do not build under the current gate, weaken requirements, add replacement candidates, or claim hardware evidence.

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within Phase 25 scope.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| PPU-01 | Every required external DMG PPU fixture is admitted only with pinned source and transitive asset identities, build tool and recipe, ROM and expected-output digests, license and notices, boot/capture protocol, and stated model applicability; the selected candidate set remains bounded to the researched Mealybug Tearoom and Mooneye cases. | Current pinned-source audit records the nine identities and outstanding rights, model, build, protocol, payload, and budget gates. [VERIFIED: .planning/REQUIREMENTS.md:11; exact quote: “Every required external DMG PPU fixture is admitted only with pinned source and transitive asset identities, build tool and recipe, ROM and expected-output digests, license and notices, boot/capture protocol, and stated model applicability”] |
| PPU-02 | The PPU fixture runner reports explicit eligible, executed, pass, fail, invalid, wrong-model, missing, and timeout outcomes with nonzero denominators and positive and negative controls; Mealybug reference images, Mooneye author-attested expectations, and GabbaBoy software results remain distinct evidence classes. | Existing controls preserve source-stage refusal and the nine identities; the ledger and admitted corpus remain downstream. [VERIFIED: .planning/REQUIREMENTS.md:12; exact quote: “Mealybug reference images, Mooneye author-attested expectations, and GabbaBoy software results remain distinct evidence classes.”] |
</phase_requirements>

## Summary

The first 25-01 execution halted at source qualification: required=9, source_qualified=0, eligible=0; no ROM or PNG payload was built or admitted, and PPU-01/PPU-02 remain pending. [VERIFIED: .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-01-SUMMARY.md:107-112; exact quote: “required=9”, “source_qualified=0”, “eligible=0”, and “No ROM or PNG payload was admitted.”]

**Primary recommendation:** keep the fixed nine IDs and fail-closed gate. No route supported by the reviewed evidence can admit all nine today. Mealybug still lacks affirmative font/screenshot rights and a source-backed DMG-CPU-B image mapping; its builder could be pinned, but no build or output identity exists. A further static trace clarified a possible Mooneye launch/capture protocol and conservative simulation-budget candidates, but it did not build or run those ROMs and does not qualify their output bytes or a wall-clock limit. Do not plan reproduction, payload admission, result-runner work, plans 25-02 through 25-05, or Phase 26 while the fixed corpus has no nonzero eligible denominator. [VERIFIED: 25-CONTEXT.md:33-37; pinned Mooneye roots/helpers; local DMG post-boot profile and half-dot constants.]

The bounded Mooneye source trace is now recorded below. It can clarify the software launch and capture contract, but it cannot create Mealybug rights or turn `DMG-blob` into a CPU-B claim. A game-play check is not needed for any remaining question: the unresolved Mealybug facts concern permission and where the screenshots came from. [CITED: pinned Mealybug README and Mooneye roots/helpers; VERIFIED: fixtures/ppu/SOURCES.md:31-75.]

### Plain-language source follow-up (2026-12-03)

This review traced only the exact pinned source files and the local DMG profile. It did not build or execute any external ROM.

- **Mooneye launch:** three roots wait for LY 143 and then LY 144 before their timing loops. The sprite root safely waits for LY 144 when the LCD is on, resets screen/font data, then explicitly turns the LCD back on. This supports a reproducible software protocol: start at the cartridge entry point under the existing DMG profile, let each ROM synchronize to its own frame boundary, and use its result marker. This is not a new hardware observation. [CITED: pinned `common/macros.s`, `disable_ppu_safe.s`, and four case roots; VERIFIED: `src/core/gabbaboy.c:1576-1590`]
- **Mooneye result capture:** the common reporting helper places the pass signature `3,5,8,13,21,34` in B/C/D/E/H/L and reaches `LD B,B`. A runner can stop at that first marker and read the signature; it need not wait for the later serial/report loop. [CITED: pinned `common/lib/quit.s`; VERIFIED: `fixtures/ppu/SOURCES.md#mooneye-protocol-and-budget`]
- **Conservative simulation-cap candidates:** the local core defines 140,448 half-dots per DMG frame. The two interrupt-timing ROMs could use an 8-frame cap (1,123,584 half-dots); the SCX/HBlank ROM an 80-frame cap (11,235,840 half-dots); and the sprite ROM a 400-frame cap (56,179,200 half-dots). These cover the source's frame/scanline waits, all 105 sprite cases, and result-reporting frames with margin. A stuck wait would hit the cap and become a timeout. These are planning candidates, not measured runs. A finite wall-clock limit still needs to be selected by the runner implementation. [CITED: pinned roots/helpers; VERIFIED: `src/core/gabbaboy.c:144-160,355-359`; 105 sprite case declarations in pinned source lines 70-183]
- **What remains blocked:** this source trace does not produce assembled ROM digests or run results. More decisively, the five Mealybug references still have no affirmative rights record for the embedded font/screenshots and no CPU-B-specific mapping. The pinned README calls the images screenshots from the author's emulator and labels the folder `DMG-blob`; it does not identify CPU-B or grant image rights. Playing a normal game cannot answer either question. No author contact, replacement, ROM build, or ROM execution is authorized by the active Phase 25 decisions. [CITED: pinned Mealybug README and LICENSE; VERIFIED: fixtures/ppu/SOURCES.md:31-51]

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Candidate identities and provenance | Repository fixture metadata | Source archive | Fixed identities, source closure, and notices belong with versioned test data. [VERIFIED: fixtures/ppu/manifest.json:3-12; exact quote includes “id”, “family”, “expected_model”, “oracle_class”, and “status”: “ineligible”.] |
| Qualification and admission | Offline repository checker | Source review | Checker validates pinned fields and fails closed; it cannot infer rights or model facts. [VERIFIED: tests/scripts/verify-ppu-fixtures.py:37-49,269-313; exact quote: “The manifest cannot remove or rename a row.”] |
| Reproduction | Explicit developer preparation | Pinned source/tool archives | Build only after the source gate; ordinary CTest consumes checked-in bytes offline. [VERIFIED: tests/scripts/reproduce-mooneye.sh:1-3; exact quote: “Explicit, networked fixture preparation. Ordinary CTest uses checked-in ROMs.”] |
| Outcomes and ledger | Offline runner / CTest | Existing DMG core | Keep eligibility, execution, result, and oracle class separate; renderer implementation is outside this phase. [VERIFIED: 25-CONTEXT.md:5-10,25-27; exact quote: “eligibility and execution are separate facts” and “it does not implement the new pixel FIFO or variable mode-3 behavior.”] |

## Standard Stack

| Technology | Version / availability | Guidance |
|------------|------------------------|----------|
| Existing C17 core, CMake, CTest | Local CMake/CTest 4.4.3 | Keep project-owned controls in the existing path; PPU tests use strict C17. [VERIFIED: tests/CMakeLists.txt:928-943; exact quote: “target_compile_features(test_ppu PRIVATE c_std_17)” and “add_test(NAME ppu_fixed_inventory”.] |
| Python standard library | Local Python 3.15.2 | Continue bounded JSON/source checks and narrow PNG parsing; do not add a dependency. [VERIFIED: tests/scripts/verify-ppu-fixtures.py:80-145; exact quote: “duplicate JSON key”, “non-finite JSON number”, and “not a safe relative path”.] |
| RGBDS | Local 1.0.4 | Present but not qualified for the fixed Mealybug build. The pinned Makefile names RGBDS commands; project review says no exact version/source/output digest is established. [CITED: [pinned Mealybug README](https://raw.githubusercontent.com/mattcurrie/mealybug-tearoom-tests/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/README.md), [Makefile](https://raw.githubusercontent.com/mattcurrie/mealybug-tearoom-tests/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/Makefile); VERIFIED: fixtures/ppu/SOURCES.md:45-48] |
| WLA-DX | Not installed; pinned source and versions recorded | Use only for separately invoked Mooneye reproduction after boot/profile/budget qualification. PPU sources were not built or byte-compared. [VERIFIED: fixtures/ppu/SOURCES.md:69-75; exact quote: “wla-gb 10.7; wlalink 5.22” and “No PPU source was built or byte-compared in this review.”] |

No new package is proposed, so no package-legitimacy audit applies. Ordinary CTest stays offline and does not require RGBDS, WLA-DX, ImageMagick, Pillow, or Git LFS. [CITED: locked D-05 in 25-CONTEXT.md]

## Fixed Corpus and Qualification State

The trusted checker’s exact inventory and oracle values are quoted below; preserve all IDs. [VERIFIED: tests/scripts/verify-ppu-fixtures.py:37-48]

    ("mealybug:m3_bgp_change", "mealybug", "src/ppu/m3_bgp_change.asm", "author_emulator_image"),
    ("mealybug:m3_scx_low_3_bits", "mealybug", "src/ppu/m3_scx_low_3_bits.asm", "author_emulator_image"),
    ("mealybug:m3_lcdc_tile_sel_change", "mealybug", "src/ppu/m3_lcdc_tile_sel_change.asm", "author_emulator_image"),
    ("mealybug:m3_window_timing_wx_0", "mealybug", "src/ppu/m3_window_timing_wx_0.asm", "author_emulator_image"),
    ("mealybug:m3_lcdc_obj_size_change_scx", "mealybug", "src/ppu/m3_lcdc_obj_size_change_scx.asm", "author_emulator_image"),
    ("mooneye:acceptance/ppu/intr_2_mode3_timing.s", "mooneye", "acceptance/ppu/intr_2_mode3_timing.s", "author_attested_hardware_expectation"),
    ("mooneye:acceptance/ppu/intr_2_mode0_timing.s", "mooneye", "acceptance/ppu/intr_2_mode0_timing.s", "author_attested_hardware_expectation"),
    ("mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s", "mooneye", "acceptance/ppu/hblank_ly_scx_timing-GS.s", "author_attested_hardware_expectation"),
    ("mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s", "mooneye", "acceptance/ppu/intr_2_mode0_timing_sprites.s", "author_attested_hardware_expectation"),

| Family | Evidence class | Current blockers |
|--------|----------------|------------------|
| Five Mealybug IDs above | Author-emulator image expectation; locked DMG-CPU-B target | Font and screenshot rights unresolved; DMG-blob is not mapped to DMG-CPU-B; RGBDS is not pinned; bootless PPU start and finite runtime limits are unqualified. LD B,B after ten vblank frames is a capture marker, not a finite budget. [CITED: pinned Mealybug README/source; VERIFIED: fixtures/ppu/SOURCES.md:31-51; exact quote includes “does not map these outputs to DMG-CPU-B” and “finite maximum half-dot and wall-clock budgets are not established.”] |
| Four Mooneye IDs above | Author-attested hardware expectation; declared DMG-CPU-B software profile | Source, rights, model-family evidence, WLA-DX recipe, and zero-font candidate are recorded. The named DMG-CPU-B fleet evidence is suite-level, not a per-case hardware log. Static tracing supports a software launch/result protocol and candidate half-dot caps, but no PPU ROM was built or run; output digests and wall-clock timeout remain absent. [CITED: pinned Mooneye README/sources; VERIFIED: fixtures/ppu/SOURCES.md:55-75,162-168; `src/core/gabbaboy.c:144-160,355-359`]

A GabbaBoy comparison is software evidence, not a new hardware observation. Keep the Mealybug author-emulator image, Mooneye author-attested expectation, and GabbaBoy result as separate evidence classes. [CITED: pinned Mealybug and Mooneye sources; VERIFIED: 25-CONTEXT.md:18-19; exact quote: “A GabbaBoy comparison is not a new hardware observation.”]

### Bounded planner route

- **Mealybug:** inspect only the exact pinned tree, selected images, and current project records. A later builder pin and byte comparison can qualify build output only after rights/model gates open. A build cannot prove image rights or CPU-B mapping. If the bounded source set has no affirmative evidence, keep all five ineligible and rescope. [VERIFIED: fixtures/ppu/SOURCES.md:31-51; exact quote: “The pinned README and root LICENSE provide no separate image-specific grant.”]
- **Mooneye:** the exact roots/helpers have now been statically traced. Preserve the software launch/result protocol and half-dot cap candidates above for any later, separately authorized implementation. Preserve zero-font bytes/layout/recipe/protocol evidence. Static analysis does not establish runtime behavior or exact output bytes, and the wall-clock cap is still a runner-policy choice. [CITED: pinned Mooneye roots/helpers; VERIFIED: `src/core/gabbaboy.c:144-160,355-359`]
- **Hard gate:** every required case must qualify, and each family must have a nonzero eligible denominator. A nonzero family count does not allow dropping unresolved IDs. [CITED: locked D-02/D-06; VERIFIED: 25-CONTEXT.md:18,26,34-37]

## Architecture Patterns

### System Architecture Diagram

    Fixed nine-ID inventory
          |
          v
    Pinned-source audit ---- missing evidence ----> retain row as ineligible
          |
          | rights/model/tool/protocol/budget qualify
          v
    Explicit reproduction ---- byte drift -------> report drift; do not rewrite inputs
          |
          v
    Immutable ROM/reference bytes
          |
          v
    Offline runner and controls
          |
          v
    Atomic per-case ledger ---- non-pass ---------> retain row and fail corpus run
          |
          v
    Renderer comparison (software outcome only)

This follows the locked admission/reporting contract. [CITED: D-02/D-05/D-06/D-07]

### Pattern: Fixed identity, fail-closed eligibility

Treat the checker’s trusted inventory as authoritative. Missing source, rights, model, tool, protocol, budget, or payload evidence leaves the row visible and ineligible. [VERIFIED: tests/scripts/verify-ppu-fixtures.py:37-49,206-217,269-313; exact quote: “The manifest cannot remove or rename a row.”]

### Anti-Patterns to Avoid

- Infer CPU-B from DMG-blob or a source filename.
- Infer rights for a font/image from repository-level license text.
- Treat a zero-font digest as ROM identity or a qualified PPU profile.
- Treat control success or a GabbaBoy result as hardware evidence.
- Drop an ineligible case or start Phase 26 before the gate passes. [CITED: locked D-01/D-02/D-03/D-06]

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Strict inventory/JSON checks | A generic second framework | Existing Python standard-library checker, extended narrowly after rescope | Already rejects duplicate JSON keys, non-finite values, and unsafe paths. [VERIFIED: tests/scripts/verify-ppu-fixtures.py:80-145; exact quote: “duplicate JSON key”, “non-finite JSON number”, “not a safe relative path.”] |
| PNG parsing | New image dependency | Existing bounded stdlib pattern | Keep the fixed reference set offline; add only formats required by admitted bytes. [VERIFIED: tests/scripts/verify-age-m3-pixels.py:32-39,80-126] |
| Ledger replacement | Partial-write logic | Existing same-directory temporary file and atomic replace | Current source audit uses os.replace. [VERIFIED: tests/scripts/verify-ppu-fixtures.py:456-469; exact quote: “os.replace(tmp, path)”.] |

## Common Pitfalls

1. **Capture marker mistaken for budget:** Mealybug’s ten-frame LD B,B point does not bound runtime; Mooneye PPU waits need explicit finite half-dot and wall caps. [VERIFIED: fixtures/ppu/SOURCES.md:49-51,73-75]
2. **Suite-level attestation mistaken for per-case log:** preserve Mooneye’s broad DMG source labels and its test-author suite evidence separately. [CITED: pinned Mooneye README; VERIFIED: fixtures/ppu/SOURCES.md:65-68]
3. **Zero-font evidence promoted too far:** its exact identity does not qualify a ROM, boot profile, or protocol. [VERIFIED: 25-01-SUMMARY.md:112; exact quote: “This establishes the replacement asset identity only.”]
4. **Aggregate test pass conceals missing rows:** keep every fixed ID and classify missing/wrong-model/invalid/timeout distinctly. [CITED: locked D-06/D-07]

## Code Examples

The pinned Mealybug source compares its frame counter to ten and reaches the screenshot breakpoint; this is only the authored capture point. [CITED: [pinned source](https://raw.githubusercontent.com/mattcurrie/mealybug-tearoom-tests/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/src/ppu/m3_bgp_change.asm)]

    cp 10
    jp nz, .continue
    ld b,b

Existing CTest controls invoke the source/admission checker. Their success is not corpus admission. [VERIFIED: tests/CMakeLists.txt:937-943; exact quote: “add_test(NAME ppu_protocol_admission_controls” and “--self-test-admission”; 25-01-SUMMARY.md:116-122 records expected source refusal.]

    add_test(NAME ppu_protocol_admission_controls
      COMMAND python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission)

## State of the Art

| Old approach | Current approach | Impact |
|--------------|------------------|--------|
| Mutable/generated-on-test fixture bytes | Pinned sources, explicit reproduction, immutable checked-in bytes, drift comparison | Ordinary tests remain offline. [CITED: D-04/D-05] |
| Treating any successful command as renderer evidence | Separate qualification, controls, fixture outcomes, and renderer outcomes | Controls can pass while external cases remain ineligible. [CITED: D-03/D-07] |

**Deprecated:** unqualified branch tips and generated reference bytes during ordinary CTest violate the locked contract. [CITED: D-04/D-05]

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | [ASSUMED] Rights/model evidence might exist outside the exact pinned files and records already reviewed; no wider search or author contact was performed. | Bounded planner route | The stop could be longer than necessary; broader lookup exceeds this task’s scope. |
| A2 | [ASSUMED] Static Mooneye tracing may yield safe finite success-path budgets once boot start is established. | Bounded planner route | A bad limit could timeout valid behavior or allow excess work. |
| A3 | [ASSUMED] Existing DMG post-boot state can be used only if PPU startup fields are separately tied to the declared profile. | Open Questions | Model-unknown startup values could invalidate results. |

## Open Questions

1. **Can Mealybug rights and image-model evidence be established inside the fixed source bound?** If not, keep the five IDs ineligible and rescope; do not substitute or search for replacements. [VERIFIED: fixtures/ppu/SOURCES.md:31-51]
2. **Can Mooneye use a source-qualified bootless PPU start?** Inspect only its four pinned roots/helpers and current DMG profile; do not rely on model-unknown PPU state. [VERIFIED: fixtures/ppu/SOURCES.md:65-75]
3. **What finite per-case half-dot and wall limits safely separate completion from a hung PPU wait?** Derive these from the exact sources only after the boot state is qualified, and preserve timeout as a non-pass. [CITED: D-07; VERIFIED: fixtures/ppu/SOURCES.md:49-51,73-75]

## Environment Availability

| Dependency | Available | Version | Fallback |
|------------|-----------|---------|----------|
| CMake / CTest | Yes | 4.4.3 | None |
| Python 3 | Yes | 3.15.2 | None |
| C compiler | Yes | Apple clang 21.0.0 | None |
| RGBDS | Yes | 1.0.4 | Not source-qualified; pin before use |
| WLA-DX | No | — | Pinned-source build only after gate |
| Network | Available | — | Not required for ordinary CTest |

These were availability probes only. This refresh did not build or execute ROMs or run tests. [VERIFIED: environment probe 2026-12-03; 25-01-SUMMARY.md:107-122]

## Validation Architecture

Nyquist and security enforcement are enabled. The configured command is “cmake --preset phase1 && cmake --build --preset phase1 && ctest --preset phase1 --output-on-failure --no-tests=error”; it was not run during this refresh. [VERIFIED: .planning/config.json:24,48,54; exact quote: “nyquist_validation”: true, “security_enforcement”: true, and the test command above.]

### Test Framework

| Property | Value |
|----------|-------|
| Framework | CMake/CTest and Python standard-library checkers |
| Quick run | Existing ppu_protocol_admission_controls and ppu_fixed_inventory only; no fixture runner command is valid until the source gate opens |
| Full suite | cmake --preset phase1 && cmake --build --preset phase1 && ctest --preset phase1 --output-on-failure --no-tests=error |

### Phase Requirements → Test Map

| ID | Behavior | Current coverage |
|----|----------|------------------|
| PPU-01 | Exact source, rights, model, build, protocol, budget, and payload evidence | Source-refusal controls only; no eligible payload audit |
| PPU-02 | Fixed inventory/refusal now; complete ledger and all outcome controls later | Partial; result runner/ledger remains blocked |

The immutable audit at 73fd983b0954bfc98485791414a0cf44e15f33cb returned the expected refusal with all nine rows retained and 0/9 eligible; that proves the gate rejects incomplete evidence, not requirement completion. [VERIFIED: 25-01-SUMMARY.md:107,120-124; exact quote: “all nine IDs were preserved and 0/9 were eligible.”]

### Sampling Rate and Wave 0 Gaps

- Run focused inventory/source refusal controls after the owner resolves the route; do not build ROMs before qualification.
- Wave 0 remains blocked on Mealybug rights/model/tool evidence, Mooneye bootless start/budgets, exact PPU payload outputs, and the result ledger/runner controls.
- Require every locked case plus nonzero denominators for both families before Phase 26. [CITED: locked D-02/D-06]

## Security Domain

OWASP states ASVS is for web applications/services and lists 5.0.0 as stable. Apply relevant controls by analogy only; this offline checker is not an ASVS certification target. [CITED: [OWASP ASVS overview](https://asvs.owasp.org/), [v5.0.0 standard CSV](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.csv)]

| ASVS 5.0.0 category | Applies | Adapted control |
|---------------------|---------|-----------------|
| V1 Encoding and Sanitization | Yes | Strict UTF-8/JSON, duplicate-key rejection, safe paths. [CITED: ASVS CSV; VERIFIED: verify-ppu-fixtures.py:80-145] |
| V2 Validation and Business Logic | Yes | Fixed IDs, strict schema, finite bounded fields. [CITED: ASVS CSV; VERIFIED: verify-ppu-fixtures.py:210-240,269-313] |
| V5 File Handling | Yes | Bounded bytes, root-contained paths, regular committed blobs, digest checks. [CITED: ASVS CSV; VERIFIED: verify-ppu-fixtures.py:131-138,155-203,315-340] |
| V6 Authentication | No | No authentication surface. |
| V7 Session Management | No | No web session state. |
| V8 Authorization | No | No multi-user authorization surface. |

SHA-256 is content identity only; it does not establish rights, model applicability, or hardware results. [VERIFIED: tests/scripts/verify-ppu-fixtures.py:148-152,324-336]

### Known Threat Patterns

| Pattern | STRIDE | Mitigation |
|---------|--------|------------|
| Oversized/malformed manifest, source, ROM, or PNG | Denial of Service | Bounded reads, strict schema, decompression/runtime limits. [VERIFIED: verify-ppu-fixtures.py:21-28,80-103,125-138; D-07] |
| Path traversal or symlink escape | Tampering | Safe relative paths, root containment, regular committed blobs. [VERIFIED: verify-ppu-fixtures.py:131-138,155-173] |
| Partial ledger after failure | Tampering | Preserve all rows and atomically replace report before failure. [CITED: D-06/D-07; VERIFIED: verify-ppu-fixtures.py:456-469] |

## Project Constraints (from AGENTS.md)

- Game Boy/Game Boy Color only; this phase is DMG-only and must not claim the unimplemented renderer works. [VERIFIED: AGENTS.md:28; exact quote: “GabbaBoy targets Game Boy and Game Boy Color.”]
- Preserve the portable bounded C17 core and prefer small direct helpers. [VERIFIED: AGENTS.md:58-59; exact quote: “Original portable C core” and “Prefer small direct code and targeted abstractions.”]
- No boot ROMs, commercial images, unlicensed homebrew, or private data; third-party fixtures need documented rights and digests. [VERIFIED: AGENTS.md:63; exact quote: “No Nintendo boot ROMs, commercial game images, unlicensed homebrew, private data” and “Every third-party fixture needs documented redistribution rights and a digest.”]
- Guard ROM/fixture handling against overflow, excess work, and partial mutation. [VERIFIED: AGENTS.md:61; exact quote: “Guard ROM/save/state boundaries against overflow, truncation, excess allocation/work, and partial mutation.”]
- Every code deliverable needs an automated check with a negative control; do not invent manual UAT. [VERIFIED: AGENTS.md:41; exact quote: “every deliverable gets an automated check with a negative control” and “Do not invent manual UAT.”]
- Preserve phase caps, bounded review/gap rounds, phase pause, and existing v0.4 dispositions; unresolved correctness/security findings require rescope. [VERIFIED: AGENTS.md:40-43,70; exact quote: “at most 12 plans per phase” and “No phase is complete solely because documents were written, tests were listed”.]
- Include fixtures in source archives and exclude them from consumer packages; add no dependencies without need. [CITED: locked D-04/D-05.]

## Sources

### Primary

- [Pinned Mealybug README](https://raw.githubusercontent.com/mattcurrie/mealybug-tearoom-tests/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/README.md) and [Makefile](https://raw.githubusercontent.com/mattcurrie/mealybug-tearoom-tests/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/Makefile) — screenshot origin/model naming and RGBDS commands.
- [Pinned Mooneye README](https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/README.markdown) and [mode-3 source](https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode3_timing.s) — model labels and result protocol.
- [OWASP ASVS overview](https://asvs.owasp.org/) and [v5.0.0 CSV](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.csv) — standard scope and category names.

### Repository evidence

- 25-CONTEXT.md, 25-01-SUMMARY.md, and 25-CONTINUE.md — current gate, 0/9 halt, and rescope boundary.
- fixtures/ppu/SOURCES.md and fixtures/ppu/manifest.json — source pins and per-family blockers.
- tests/scripts/verify-ppu-fixtures.py and tests/CMakeLists.txt — fixed inventory and source-stage controls.
- fixtures/mooneye/SOURCES.md and tests/scripts/reproduce-mooneye.sh — WLA-DX and zero-font precedent.

## Metadata

**Confidence breakdown:**
- Stack and local controls: HIGH — current CMake/CTest/Python patterns were inspected.
- Fixed inventory and halt result: HIGH — context, manifest, source record, and summary agree.
- Rights/model evidence: MEDIUM — exact pinned sources are cited, but missing grants and per-case hardware logs cannot be inferred from silence.
- Mooneye boot/budget route: LOW — static analysis may help, but bootless startup remains unresolved.

**Research date:** 2026-12-03
**Valid until:** 2027-01-02 for local project structure; revisit only if the fixed source scope changes.
