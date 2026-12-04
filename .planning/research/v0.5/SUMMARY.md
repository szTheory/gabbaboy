# Project Research Summary

**Project:** GabbaBoy  
**Domain:** DMG Game Boy pixel fetch, FIFO, and variable mode-3 timing  
**Researched:** 2026-12-02  
**Confidence:** MEDIUM

## Executive Summary

v0.5 is a narrow correction to GabbaBoy's existing DMG transfer pipeline. The core already has a per-instance fetch-stage scaffold and a half-dot clock, but its queue represents screen positions; pixel composition still reads current VRAM and registers as pixels are emitted. Implement a real DMG background/window pixel FIFO, object FIFO metadata, and fetch latches in the existing C17 PPU path. Let fetch and output progress determine the mode-3/HBlank boundary, so STAT and CPU video-memory access continue to follow the shared machine timeline. Keep CGB mode-3 behavior outside this change.

Gate the work on a small, immutable corpus and a harness that can prove both passes and failures. Mealybug expected images are author-emulator software oracles; Mooneye cases are author-attested expectations for the named hardware revisions, but a GabbaBoy run remains a software result. Neither is a new physical-hardware observation. Pan Docs is valuable implementation guidance, but it is community synthesis with unresolved penalty interactions. Preserve the existing deterministic instruction budget, add one representative PPU-heavy workload, and state only the named software-model results. No new runtime or test dependency is justified.

## Key Findings

### Recommended Stack

[STACK.md](./STACK.md) provides the detailed recommendation. Keep the portable core in ISO C17, build and register tests with existing CMake/CTest, and use Python's standard library for bounded image decoding and fixture manifest checks. Do not add a PPU library, graphics framework, image package, or third-party C test framework.

**Core technologies:**

- **C17 and the existing core:** per-instance PPU state already advances on the machine's half-dot coordinator.
- **CMake/CTest and `tests/test_ppu.c`:** existing project-owned tests can emit small guest programs and observe timing without an assembler.
- **Python standard library:** extend the existing bounded PNG comparison pattern for exact pinned Mealybug images; ImageMagick/Pillow are unnecessary.
- **Cachegrind `Ir`:** retain the existing deterministic performance policy and add a fixed PPU-heavy workload with output and consumed-work pins.
- **Fixture-only assemblers:** keep the already-pinned WLA-DX recipe for Mooneye; use a separately pinned RGBDS preparation recipe only if rebuilding selected Mealybug ROMs. Neither belongs to core, consumer, or ordinary offline CTest dependencies.

### Expected Features

[FEATURES.md](./FEATURES.md) recommends a fixed, model-qualified software corpus and a true data-flow correction.

**Must have (table stakes):**

- DMG fetch-time BG/window tile and plane-byte latches feeding a fixed-size pixel FIFO; separate object FIFO metadata and correct output priority/palette behavior for the supported scope.
- Dot-driven SCX discard, window restart, and object fetch stalls, with mode 0 entered after the 160th visible output rather than a copied fixed/additive duration formula.
- Source-qualified, model-specific fixtures with immutable source/build/ROM/reference identities, rights and notices, expected result protocol, and positive/negative controls.
- Correct CPU VRAM/OAM access, STAT/HBlank and LY timing at the new mode boundary; exact continuation of in-flight FIFO/fetch state; unchanged CGB behavior as a regression boundary.
- Existing deterministic Ir limit retained, with a measured PPU-heavy workload and an explicit software-only evidence statement.

**Recommended fixed candidate set, pending admission:**

- **Mealybug image cases:** `m3_bgp_change.asm`, `m3_scx_low_3_bits.asm`, `m3_lcdc_tile_sel_change.asm`, `m3_window_timing_wx_0.asm`, and `m3_lcdc_obj_size_change_scx.asm`, each paired only with its DMG-CPU B expected image.
- **Mooneye timing cases:** `intr_2_mode3_timing.s`, `intr_2_mode0_timing.s`, `hblank_ly_scx_timing-GS.s`, and `intr_2_mode0_timing_sprites.s`, each admitted only for the hardware models stated by its source. Review the sprite test's helper/source closure before making it required.

These are candidates, not admitted fixtures: the research did not build or run them, and branch links do not fix artifact identity. An admission record must pin upstream commit/tree, transitive source and asset closure, toolchain and build recipe, ROM and expected-image digests, notice/license, model and boot path, oracle class, capture/breakpoint protocol, and finite execution budget. Require nonzero per-family denominators and explicit missing, timeout, wrong-model, invalid-fixture, pass, and fail outcomes. Keep Mooneye PPU admission separate from the current CPU/timer-only manifest/probe; do not weaken that probe's no-PPU contract.

**Should have (differentiators):**

- Small GabbaBoy-owned fetch-boundary controls with independent, hand-authored expected pixels/timestamps and a negative control for each timing/output contract.
- Failure diagnostics that can report fixture, model, dot, fetch stage and output coordinate without changing the public API.
- Snapshot/fork equivalence while a tile fetch, FIFO push, window restart or object stall is in flight.

**Defer:**

- CGB mode-3 timing or CGB revisions/compatibility quirks, broad game compatibility, arbitrary silicon quirks, and physical-hardware claims.
- Bulk suite imports and unreviewed submodules/assets; generic render frameworks; new runtime dependencies.
- FIXT-01, any v0.4 disposition change, and the failed DMG-on-CGB Acid2 comparison. Keep the recorded v0.4 gap and 19,840-pixel mismatch disposition intact.

### Architecture Approach

[ARCHITECTURE.md](./ARCHITECTURE.md) recommends replacing the synthetic queue in the existing private PPU path, not creating another timing system. Preserve the half-dot coordinator, dot order, CPU bus predicates, mode-2 bounded object selection, frame buffer ownership, and CGB branches. On the exact DMG profile, fetch map/tile bytes on named stages, decode/push bounded pixel data, discard fine-scroll pixels, restart for the window, fetch selected objects at their screen-X boundary, then emit from FIFO state. Mode transition remains the source for STAT and bus locks. Serialize every new in-flight field and validate its bounds/relations; make the state format/behavior version decision before changing serialized meaning.

**Major components:**

1. **Machine timeline:** keeps half-dot time, device ordering and timed bus accesses; PPU does not schedule itself independently.
2. **Private DMG PPU:** owns fixed-size BG/OBJ FIFOs, fetch latches, mode/line, window bookkeeping and pixels per instance.
3. **Bus ownership:** continues to enforce VRAM/OAM restrictions from current PPU mode and DMA state.
4. **State codec:** serializes and validates partial fetch/FIFO/window/object state for exact continuation.
5. **Acceptance/performance tooling:** adds a distinct PPU fixture set and a representative deterministic workload while preserving the existing CPU/timer contract and budget.

### Critical Pitfalls

[PITFALLS.md](./PITFALLS.md) identifies these high-risk failure modes:

1. **Treating coordinate slots as a real FIFO:** latch fetched tile/pixel data at fetch time so mid-scanline writes affect only data not already fetched.
2. **Hard-coding mode-3 duration or summing prose penalties:** advance transfer by dots and let the 160th FIFO output determine HBlank; Pan Docs' penalty interactions remain ambiguous.
3. **Flattening window/object stalls into constant costs:** preserve fetch boundaries and ordering; keep unsupported edge cases explicit instead of claiming all DMG revisions.
4. **Mixing model or oracle evidence:** label Mealybug, Mooneye and project controls separately; wrong-model goldens and skipped/missing fixtures must fail admission rather than disappear from denominators.
5. **Passing an irrelevant performance gate or losing save-state continuation:** keep the current Ir limit, add PPU-heavy measured work, and test serialized partial pipeline state.

## Implications for Roadmap

This milestone should have four small, dependency-ordered phases. These are planning boundaries, not broader authorization to change the v0.4 archive or requirements.

### Phase 1: Admit DMG PPU Fixtures and Controls

**Rationale:** Establish exact artifact identity, rights, model applicability and harness behavior before external ROMs or screenshots can become required evidence.  
**Delivers:** A small fixed Mealybug/Mooneye denominator, offline checked-in bytes, source/build/notice manifest, DMG-only result labels, bounded PPU runner/comparator, and admission positive/negative controls. First clear the simple baseline and SCX Mooneye cases; make the sprite case required only after its complete helpers/assets are reviewed.  
**Addresses:** fixture identity, independent image/timing oracles, explicit evidence classes.  
**Avoids:** wrong-model expectations, missing cases counted as passes, altered goldens, unpinned branch-head artifacts, rights gaps, and accidental weakening of CPU/timer candidate constraints.

### Phase 2: Fetch-Latched DMG Background Pixels

**Rationale:** A timing correction needs real fetched data before variable penalties can be trusted.  
**Delivers:** Existing DMG profile path reads tile map/low/high bytes on fetch stages, stores decoded pixels in bounded per-instance FIFO entries, handles startup and SCX low-bit discard, and uses small project-owned boundary controls plus admitted baseline/fine-scroll oracles. Keep the CGB transfer path guarded.  
**Addresses:** table-stakes fetch-time data, baseline duration and raster register sampling.  
**Avoids:** retaining screen-coordinate markers, sampling mutable VRAM at output, or treating a matching static frame as timing proof.

### Phase 3: Window, Object Fetch, and Variable Mode 3

**Rationale:** Window restart and object fetch affect FIFO progress and share the mode-0/STAT boundary, so implement their stalls against the working BG pipeline.  
**Delivers:** Window FIFO restart and supported DMG edge behavior; selected-object fetch and priority metadata; dot-driven stalls; mode 0 after 160 visible outputs; timing/image checks for window, object and register-write cases. Tie HBlank, STAT, LY and CPU VRAM/OAM availability to the changed transition.  
**Addresses:** variable transfer length, Mealybug raster/window/sprite images and Mooneye SCX/sprite anchors.  
**Avoids:** constant per-object penalties, unverified penalty sums, and accidental CGB timing changes.

### Phase 4: Continuation, Performance, and Scope Qualification

**Rationale:** Verify that the changed in-flight representation survives the public state contract and that the per-dot path fits the existing cost policy after behavior stabilizes.  
**Delivers:** State descriptor/version updates and fork-equivalence checks at partial BG fetch, push, window restart and object fetch; unchanged CGB non-regression controls; retained original performance budget plus a fixed DMG PPU-heavy Cachegrind workload with workload identity, emulated work and output digest; support/evidence limits documented.  
**Addresses:** exact continuation, whole-machine integration and deterministic cost.  
**Avoids:** stale state layout, an irrelevant green baseline, unsupported hardware claims, and relaxing the budget to hide a regression.

### Phase Ordering Rationale

- Admit inputs and prove the harness before relying on third-party outcomes.
- Implement real fetch-latched background data before adding stalls; then make mode transitions consequences of FIFO progress rather than formulas.
- Keep the one half-dot clock, bus locking and existing state codec boundaries. Save-state and performance qualification follow the representation and behavior change.
- Preserve v0.4's accepted gaps and failed cross-model comparison; this milestone does not revisit them.

### Research Flags

Phases likely needing focused research during planning:

- **Phase 1:** exact pinned Mealybug source/submodule/output closure, RGBDS version/source, Mooneye helper/font closure, and DMG-CPU-B applicability for each selected case.
- **Phases 2–3:** the exact first-fetch/window/object ordering and any edge behavior not discriminated by admitted oracles; keep Pan Docs' unresolved interactions visible and do not generalize them.
- **Phase 4:** inspect state version compatibility and choose the exact PPU-heavy workload and digest/Ir measurement contract. Avoid a broad benchmark redesign.

Standard patterns that need no broad ecosystem research:

- C17 fixed-size per-instance state, CMake/CTest integration, Python standard-library image comparison, and existing Cachegrind gate mechanics.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | MEDIUM | Local implementation/test seams and upstream build files support the no-dependency choice; exact selected fixture set and Mealybug RGBDS pin remain open. |
| Features | MEDIUM | Test-author sources name useful DMG cases, but Pan Docs records unresolved interactions and no new fixture was run. |
| Architecture | MEDIUM | Existing timing and state-codec boundaries were inspected; exact DMG edge sequencing is not established across all revisions. |
| Pitfalls | HIGH for local boundaries; MEDIUM for hardware behavior | Local harness/performance blind spots are explicit; external timing synthesis is incomplete and no physical test was performed. |

**Overall confidence:** MEDIUM. The direction is clear; implementation details at undocumented fetch collisions remain evidence-limited.

### Gaps to Address

- **Fixture admission:** exact hashes, full transitive source/asset closure, tool versions, model applicability and license notices are not yet recorded for these candidate cases.
- **Mealybug dependency:** the reviewed README requires RGBDS but does not specify its version; the `mgblib` submodule needs its own pin and notice review.
- **Mode-3 edge rules:** Pan Docs issue #578 records ambiguity in penalty descriptions; use accepted test cases to qualify only the rules they distinguish.
- **Hardware evidence:** no identified physical console capture was performed. The milestone can report software comparisons only.
- **Performance representation:** choose one fixed, meaningful PPU-heavy workload and pin its build/model/emulated work/output before interpreting Ir changes.

Existing project context remains binding: v0.4 stays closed with its accepted gaps; FIXT-01 remains Pending; do not replay or explain the failed Acid2 comparison; CGB PPU timing remains out of scope. See [PROJECT.md](../../PROJECT.md), [STATE.md](../../STATE.md), and the existing [project research summary](../SUMMARY.md) for product history.

## Sources

### Primary project and test-author sources

- [GabbaBoy PPU implementation](../../../src/core/gabbaboy.c), [PPU tests](../../../tests/test_ppu.c), [Mooneye verifier](../../../cmake/VerifyMooneye.cmake), [Mooneye reproduction](../../../tests/scripts/reproduce-mooneye.sh), [AGE image verifier](../../../tests/scripts/verify-age-m3-pixels.py), and [performance gate baseline](../../../tests/baseline/perf-gate-v1.txt) — current code and tooling seams/limits.
- [Mooneye README at `31510e12eea6286d36eea060a6adde755e1067aa`](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/README.markdown), [MIT license](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/LICENSE), [mode-3 timing test](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode3_timing.s), [mode-0 timing test](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing.s), [DMG SCX test](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/hblank_ly_scx_timing-GS.s), and [sprite test](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s) — model labels, fixture protocol and test-author hardware expectations.
- [Mealybug README at `70e88fb90b59d19dfbb9c3ac36c64105202bb1f4`](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/README.md), [Makefile](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/Makefile), and [license](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/LICENSE) — capture breakpoint, model-specific expected images, RGBDS build commands, and notice requirements. The expected PNGs are author-emulator outputs, not hardware captures.

### Technical synthesis and standards

- Pan Docs [Rendering](https://github.com/gbdev/pandocs/blob/master/src/Rendering.md), [Pixel FIFO](https://github.com/gbdev/pandocs/blob/master/src/pixel_fifo.md), [OAM DMA](https://github.com/gbdev/pandocs/blob/master/src/OAM_DMA_Transfer.md), and [open mode-3 penalty issue #578](https://github.com/gbdev/pandocs/issues/578) — community hardware synthesis and known uncertainty; not a physical measurement.
- [Gekkio's Game Boy Complete Technical Reference, revision 192](https://gekkio.fi/files/gb-docs/gbctr.pdf) — hardware-oriented background reference; not a complete official specification.
- CMake [CTest tutorial](https://cmake.org/cmake/help/latest/guide/tutorial/Testing%20and%20CTest.html) — existing test registration pattern.

---
*Research completed: 2026-12-02*  
*Ready for roadmap: yes*
