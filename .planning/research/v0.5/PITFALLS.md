# Domain Pitfalls: v0.5 DMG PPU Timing

**Project:** GabbaBoy  
**Domain:** DMG pixel transfer, FIFO/fetcher timing, and source-qualified PPU test fixtures  
**Researched:** 2026-12-02  
**Overall confidence:** MEDIUM

This report is limited to v0.5's DMG-CPU-B software-model work. Current source observations are based on the exact local tree. External claims use Pan Docs and the test authors' repositories. Pan Docs is a community hardware synthesis, not a complete specification; Mealybug images and Mooneye test runs have different oracle strength. No new fixture was admitted and no hardware was tested. Do not reopen v0.4's accepted gaps or replay its failed cross-model Acid2 case.

## Critical Pitfalls

### PPU-01 — Calling the current slot queue a completed pixel FIFO

**What goes wrong:** A queue exists and advances per dot, so it is easy to treat the renderer as fetcher-based even though its queued bytes are screen-X slots (or fine-scroll discard markers). Tile/map data, palettes, and object composition are read by `ppu_pixel_shade()` when the output pixel is emitted. Register and VRAM changes therefore do not necessarily take effect at the hardware fetch stage.

**Why it happens:** The current transfer loop has real timing state, but the queue does not hold fetched pixel values and metadata. `ppu_fetcher_step()` cycles through phases and enqueues pixel positions; output calls the existing pixel compositor against live machine state. This is visible in [gabbaboy.c](../../../src/core/gabbaboy.c#L3518) and [gabbaboy.c](../../../src/core/gabbaboy.c#L3535).

**Consequences:** A renderer can pass composition images and simple duration checks while still sampling mid-scanline writes, tile bytes, window state, or object data at the wrong time. A “FIFO implemented” claim would exceed the behavior delivered.

**Prevention:** Treat this as a data-flow change, not a constant adjustment. The DMG path needs fetch-stage state and queued pixel properties that are latched when fetched, with BG/window and object composition preserving the relevant source/priority state. Keep CGB mode-3 timing out of v0.5, and preserve its current explicitly unqualified boundary.

**Detection:** Use a mid-mode-3 BGP/SCX/WX/LCDC write fixture captured at the named breakpoint, plus a PPU-owned register-write negative control. Existing project tests cover composition and a few timing points, not the timing corpus: [test_ppu.c](../../../tests/test_ppu.c#L402).

### PPU-02 — Replacing variable timing with a fixed scanline formula

**What goes wrong:** A fixed 172-dot mode 3, a fixed per-sprite increment, or an additive formula copied directly from prose can still draw a plausible frame while producing wrong mode-0 entry, LY increment, STAT IRQ, and CPU-access windows.

**Why it happens:** Mode 3 depends on startup fetch, SCX low bits, window restart and object-fetch stalls. Pan Docs describes a 172-dot minimum and 172–289-dot range, but the exact interaction is subtle. Its current mode-3 penalty issue remains open and identifies an unresolved arithmetic discrepancy between the documented maximum duration and a sum of the listed penalties. That is a warning against treating a prose sum as an independent oracle, not proof that the report or issue is itself the final answer. See [Rendering](https://github.com/gbdev/pandocs/blob/master/src/Rendering.md), [Pixel FIFO](https://github.com/gbdev/pandocs/blob/master/src/pixel_fifo.md), and [Pan Docs issue #578](https://github.com/gbdev/pandocs/issues/578).

**Consequences:** A wrong transition dot shifts HBlank and LY edges and changes guest-visible register access and interrupt timing. Existing local checks pin selected points such as mode 3 at 80 dots and one baseline mode-0 edge; those are regression facts for the current implementation, not independent validation of every duration [test_ppu.c](../../../tests/test_ppu.c#L417).

**Prevention:** Keep a single explicit dot/half-dot conversion and advance the fetcher and mode transitions at the same observable boundary. Model penalties as consequences of fetcher/FIFO progress rather than summing a per-line estimate. Preserve separate mode-3, STAT/LY and pixel-image evidence.

**Detection:** A useful narrow Mooneye set is `intr_2_mode3_timing.s` for the no-sprite/no-scroll/no-window baseline and `hblank_ly_scx_timing-GS.s` for the DMG SCX-dependent LY edge. The latter's source explicitly expects different behavior on CGB, so it must be DMG-qualified. Add a sprite timing source only after reviewing its setup helpers and source closure. [Mode-3 test](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode3_timing.s), [SCX test](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/hblank_ly_scx_timing-GS.s).

### PPU-03 — Flattening object and window stalls into “N sprites means N dots”

**What goes wrong:** Applying a constant stall per selected object misses position, fine scroll, already-fetched background tile, transparency, window position, and object ordering effects. The first selected object count is not enough to predict mode-3 duration.

**Why it happens:** On DMG, the object fetch penalty depends on where the object's leftmost pixel meets the background/window fetcher. Pan Docs describes a 6-dot fetch plus a wait component; the same source documents window restart behavior. The Mealybug set has dedicated sprite, window, SCX, and register-write cases. The local code currently computes a stall from X and a tile mask and explicitly leaves wholly offscreen/negative-X and some DMA cases as model limitations; see [gabbaboy.c](../../../src/core/gabbaboy.c#L3575).

**Consequences:** One line can look right while later pixels, mode 0, or object overlap differ. A fabricated “all sprites” regression can hide the exact branch that is wrong.

**Prevention:** Advance one transfer dot at a time and retain distinct fetched BG/window and object state. Document the supported DMG boundary for X=0, negative/offscreen objects, OAM scan selection, and OAM-DMA overlap. Do not generalize CGB-C/D or CGB-E behavior from this DMG implementation.

**Detection:** Use a small case matrix, not one aggregate image: `m3_scx_low_3_bits`, `m3_window_timing`, `m3_window_timing_wx_0`, and a sprite/BGP-change case are good Mealybug candidates because the author lists them under the DMG expected-image set. The Mooneye `intr_2_mode0_timing_sprites.s` source also exercises sprite count and position, but its full common setup and report helpers must be included in the build review. [Mealybug test list and capture instructions](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/master/README.md), [Mooneye sprite timing test](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s).

### PPU-04 — Admitting a fixture under the wrong model or wrong source identity

**What goes wrong:** A corpus row is counted as eligible because its ROM exists, while the selected image, model family, source revision, build recipe, or result protocol belongs to a different test. CGB expectations can then become false DMG requirements, or a required test can disappear without reducing a visible count.

**Why it happens:** The suites deliberately distinguish target hardware. Mealybug expected results differ for DMG, CGB-C and CGB-D. Mooneye uses model/revision names and groups; the pinned SCX test passes on DMG-family targets but is expected to fail on CGB/AGB/AGS. A root MIT license does not identify the output bytes or cover unrelated helper assets automatically. Mealybug requires RGBDS to rebuild, and Mooneye helper sources can bring in a font asset with separate rights considerations.

**Consequences:** The renderer can be penalized for correct DMG behavior, or a fixture claim may rely on bytes that cannot be reproduced or redistributed. A passing subset with a missing denominator becomes misleading.

**Prevention:** For each selected case, pin immutable upstream commit/tree, root and transitive source closure, assembler/tool version and source, built ROM SHA-256, expected image SHA-256, exact MIT notice path, any replacement/third-party asset record, target model/revision, boot path, oracle class, capture breakpoint and timeout. Keep DMG-CPU-B, CGB-C/D and inapplicable outcomes in separate rows. Do not reuse the existing Mooneye CPU/timer manifest as though it already admits PPU cases.

**Detection:** The existing [Mooneye verifier](../../../cmake/VerifyMooneye.cmake#L79) accepts only CPU/timer categories and hardcodes DMG-CPU-B; its reproduction inventory is exactly three CPU/timer ROMs [reproduce-mooneye.sh](../../../tests/scripts/reproduce-mooneye.sh#L30). Give PPU cases a separate, explicit denominator or a deliberately generalized schema with controls for wrong model, missing case, changed ROM, changed expected image, and failed/timeout status.

### PPU-05 — Treating every test oracle as physical hardware evidence

**What goes wrong:** A green result is described as “hardware validated” without stating whether the expected output came from a console, a test author's emulator, a software model, or the project itself.

**Why it happens:** Mooneye acceptance tests are documented as hardware-easy and its author lists manual testing on named DMG revisions including DMG-CPU-B. Mealybug says its expected screenshots are from the author's emulator (believed correct), with device photos kept separately. Those sources do not have the same evidentiary status.

**Consequences:** Independent software agreement can be mistaken for a physical observation; confidence and compatibility claims then exceed the evidence. Pan Docs' synthesis and its unresolved timing discussion also do not convert an implementation assumption into a hardware measurement.

**Prevention:** Label Mooneye as test-author hardware-attested expectations where the exact source states that applicability, Mealybug image comparisons as emulator-derived expected-image checks, and local controls as project regression evidence. Report only the named DMG-CPU-B software-model cases passed. A physical GabbaBoy hardware claim requires a separate, identified hardware run and retained evidence.

**Detection:** Every result record stores oracle class separately from runner result. Review the source's `Verified results` or expected-image provenance before assigning the class; never infer it from the repository name. [Mooneye README](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/README.markdown), [Mealybug README](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/master/README.md).

### PPU-06 — A green test harness that does not prove the fixture ran correctly

**What goes wrong:** A skipped, missing, wrong-model or timed-out ROM is counted as pass; a mutated expected image still passes; or the runner treats any `LD B,B` instruction as a Mooneye success.

**Why it happens:** Existing PPU tests are project-authored point checks, while existing Mooneye candidate tooling has a no-PPU access assertion because it was built for CPU/timer candidates. Neither harness alone establishes PPU fixture identity and behavior. Mooneye's pass/fail protocol is fixture-scoped: the `LD B,B` breakpoint carries success or failure register signatures.

**Consequences:** Corpus percentages become vacuous, mutations can survive the suite, and ordinary guest code could be mistaken for test completion.

**Prevention:** Run only the immutable admitted fixture list; require nonzero per-family denominators and explicit `pass`, `fail`, `timeout`, `missing`, `unsupported-model` and `invalid-fixture` outcomes. Capture Mealybug pixels at its documented breakpoint in canonical DMG grayscale with no display correction. Treat `LD B,B` as a breakpoint only while a selected Mooneye fixture is active and validate its full result signature.

**Detection:** Pair every positive with a negative: mutate one expected image pixel, remove or alter one required fixture, force the Mooneye failure signature, and introduce a small timing/fetcher mutant that each selected case is meant to reject. The current [candidate probe](../../../tests/scripts/probe-mooneye-candidate.sh#L98) explicitly rejects PPU bus access; replace or scope that constraint for a PPU-specific runner rather than weakening its CPU/timer contract.

## Moderate Pitfalls

### PPU-07 — Breaking exact continuation while changing in-flight FIFO state

**What goes wrong:** Save states made during mode 3 restore a pixel output position but lose fetch stage, FIFO contents, sprite/window stall, or pending fetched bytes.

**Prevention:** Keep every new in-flight PPU field in the state descriptor and validation rules; test save/destroy/load/fork equivalence at mode-3 startup, window restart and object fetch. A rejected state must leave the instance unchanged. The current state already serializes the FIFO/fetcher fields in [gabbaboy.c](../../../src/core/gabbaboy.c#L529) and descriptors nearby; a representation change must update those contracts together.

### PPU-08 — Passing the current performance gate while regressing the new hot path

**What goes wrong:** The deterministic gate stays green, so a much slower per-dot renderer appears budget-safe.

**Why it happens:** The existing [perf-gate-v1 baseline](../../../tests/baseline/perf-gate-v1.txt#L1) pins a 10% deterministic Ir limit and workload identities, but documents that PPU/sprite/DMA are barely exercised and most Ir belongs to device catch-up. It is a tripwire, not representative PPU performance evidence.

**Prevention:** Preserve the existing limit and workload. Add a fixed DMG PPU-heavy measurement with the source/core revision, model, build mode, fixture SHA, emulated duration, image/digest, warm-up and repeated Ir results. Keep wall-clock results advisory on shared hosts. Do not reduce fetcher accuracy to make a workload pass; profile first and optimize only paths shown to be hot.

## Phase-Specific Warnings

| Phase topic | Likely pitfall | Mitigation |
|---|---|---|
| Fixture admission | Reusing the CPU/timer Mooneye candidate guard or admitting branch-head artifacts without a full pin | Add exact Mealybug DMG and Mooneye PPU rows, source closure, builder, ROM/reference hashes, rights/notices, model and positive/negative controls before using results as a gate. |
| Fetcher/FIFO implementation | Pixel slots and live-state composition masquerade as fetched pixel data | Queue latched DMG pixel properties and add register-write/fetch-time tests. Keep CGB mode-3 claims excluded. |
| Variable mode 3 | A copied additive penalty formula disagrees at edge combinations | Use dot-level progress and independently observed case results; keep unresolved Pan Docs detail visible. |
| Performance and claims | Existing core benchmark misses the work being added | Keep the v0.4 gaps and failed Acid2 result untouched, retain the deterministic budget, add a representative PPU workload, and call results software-model qualification only. |

## Source Confidence

| Area | Confidence | Notes |
|---|---|---|
| Local implementation and admission boundaries | HIGH | Read from the exact workspace source; these are current code facts, not correctness judgments. |
| DMG FIFO/mode-3 behavior | MEDIUM | Pan Docs provides detailed maintained synthesis, but explicitly uncertain interactions remain and issue #578 is open. |
| Mooneye applicability and protocol | MEDIUM | Primary pinned suite README and individual assembly headers; upstream test-author results do not constitute a new GabbaBoy hardware run. |
| Mealybug expected-image scope and provenance | MEDIUM | Primary author README and MIT license; expected PNGs are author-emulator outputs and must be pinned per artifact. |
| Performance risk | HIGH | The checked-in budget file itself records its workload blind spots and unchanged limits. |

## Sources

- [Pan Docs Pixel FIFO](https://github.com/gbdev/pandocs/blob/master/src/pixel_fifo.md) and [Rendering](https://github.com/gbdev/pandocs/blob/master/src/Rendering.md) — maintained hardware synthesis; MEDIUM confidence for edge interactions.
- [Pan Docs issue #578](https://github.com/gbdev/pandocs/issues/578) — open community report of ambiguity in the published penalty description; evidence of unresolved documentation detail, not a hardware verdict.
- [Mealybug Tearoom README](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/master/README.md) and [MIT license](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/master/LICENSE) — author-described targets, image provenance, capture procedure, build requirements and attribution.
- [Mooneye README at the locally used source revision](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/README.markdown), [mode-3 timing fixture](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode3_timing.s), [SCX fixture](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/hblank_ly_scx_timing-GS.s), [sprite timing fixture](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s), and [MIT license](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/LICENSE) — author model notes, test protocol, source-level expected behavior and rights.
- Local source: [PPU implementation](../../../src/core/gabbaboy.c), [PPU tests](../../../tests/test_ppu.c), [Mooneye verifier](../../../cmake/VerifyMooneye.cmake), [Mooneye reproduction](../../../tests/scripts/reproduce-mooneye.sh), and [performance limits](../../../tests/baseline/perf-gate-v1.txt).
