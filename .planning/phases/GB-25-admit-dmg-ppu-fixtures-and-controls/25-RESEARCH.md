# Phase 25: Admit DMG PPU Fixtures and Controls - Research

**Researched:** 2026-12-02  
**Domain:** Fixed Game Boy DMG PPU test-corpus qualification and offline test reporting  
**Confidence:** MEDIUM

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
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

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within Phase 25 scope.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| PPU-01 | Every required external DMG PPU fixture is admitted only with pinned source and transitive asset identities, build tool and recipe, ROM and expected-output digests, license and notices, boot/capture protocol, and stated model applicability; the selected candidate set remains bounded to the researched Mealybug Tearoom and Mooneye cases. | Pin survey below gives source revisions/tree, currently accessible image identities, builder precedent, helper/font rights, and the outstanding per-ROM/source-closure gaps that must gate Phase 26. |
| PPU-02 | The PPU fixture runner reports explicit eligible, executed, pass, fail, invalid, wrong-model, missing, and timeout outcomes with nonzero denominators and positive and negative controls; Mealybug reference images, Mooneye author-attested expectations, and GabbaBoy software results remain distinct evidence classes. | Use a separate fixed nine-row manifest/ledger and offline runner; preserve current local CMake/CTest and standard-library Python patterns and add controls for all terminal classifications. |
</phase_requirements>

## Summary

Use a separate, fixed nine-case PPU inventory and runner. Keep the existing Mooneye CPU/timer admission verifier and its no-PPU contract intact. Store exact checked-in inputs, per-case source/asset/build/rights/model/protocol evidence, and one bounded result row per required ID. The result ledger is authoritative; CTest cases should only point to the ledger and should distinguish protocol controls from renderer outcomes. Existing project patterns support CMake/CTest, project-owned C tests, and Python standard-library parsing without adding packages. [VERIFIED: `cmake/VerifyMooneye.cmake:61-100`; exact quoted values: `"cpu"`, `"timer"`, and `"DMG-CPU-B"`; `tests/CMakeLists.txt:928-935`; `.planning/config.json:24,54`]

The primary-source review found an important source/model ambiguity that planning must keep visible. Mealybug's pinned README places the selected screenshots under `expected/DMG-blob/` and calls them DMG results from the author's emulator, while the phase lock calls them `DMG-CPU B` references. The reviewed README does not define `DMG-blob` as the DMG-CPU-B revision. Keep the locked profile and filenames, but do not assert that mapping is source-qualified until a bounded primary-source check resolves it. Mooneye's source tags these tests at the broad `DMG` family; its README distinguishes DMG SoC revisions, but these sources do not individually claim DMG-CPU-B-specific results. [CITED: Mealybug pinned README; Mooneye pinned README and case sources]

The current source and reference-byte survey does not qualify all nine ROM payloads. Five Mealybug expected PNGs have exact hashes available; one older project research record reports a hash for `m3_bgp_change.gb`, but the five current case ROM outputs have not been freshly reproduced and the four PPU Mooneye ROM outputs are not checked in. A more serious Mealybug rights gap is documented locally: the `old_skool_outline_thick` font is reported in all Mealybug ROMs with author/source/license “not stated.” Do not check in a ROM containing those font bytes unless rights are resolved or an authorized source derivative is planned and independently qualified. The pinned Mealybug Makefile does not pin RGBDS. Local RGBDS is available, but WLA-DX is not. Therefore Phase 25 must include a hard source/build/output/rights/model/protocol gate; if any case remains unqualified, stop and rescope before Phase 26. Do not mark the corpus requirement complete by retaining missing cases as nominally eligible. [VERIFIED: `.planning/research/v0.2/STACK.md:90` quote: `"author, source and license are not stated"`; `.planning/research/v0.2/STACK.md:198` quote: `` `ppu/m3_bgp_change.gb` `52151476d16b04654123e64bd2c22702571c529761d9c9bc2f485ca2538fc035` ``; environment probes 2026-12-02]

**Primary recommendation:** plan one bounded admission inventory and reproduction record for these exact nine IDs, one offline evaluator/ledger, and project-owned positive and negative protocol controls. Make the last task an immutable evidence review that stops before Phase 26 unless every case is source-, rights-, model-, and byte-qualified.

## Architectural Responsibility Map

This phase is repository tooling, not a web application; browser, SSR, API, CDN, and database tiers do not apply. The relevant owners are the checked-in fixture layer, explicit preparation tooling, offline test runner, and build-tree result report. [VERIFIED: `CMakeLists.txt:252-275`; exact installed fixture paths shown there are `fixtures/tracer`, `fixtures/visible-demo`, and `fixtures/mbc1-continuation`]

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Immutable fixture/source/notices | Repository test-data layer | Source archive | Test inputs and their notices are versioned; they must be included in source archives and excluded from installed consumer packages. |
| Reproduction and drift report | Developer preparation tooling | Upstream source/toolchain | Pinned source builds happen only in an explicit workflow; routine builds consume checked-in bytes offline. |
| PPU execution and result classes | Test runner / CTest | Existing emulator core | Run the current DMG software profile and preserve true renderer failures; keep policy distinct from CPU/timer Mooneye admission. |
| Result ledger | Build-tree test output | CTest diagnostics | One atomic machine-readable ledger is the authority; concise test output points to it. |

## Standard Stack

### Core

| Technology | Version | Purpose | Why Standard |
|------------|---------|---------|--------------|
| C17 project core and owned guest controls | Existing project standard | Execute fixtures and make small independent timing/pixel controls | The runner/core already uses the portable C core; current PPU tests are registered through CMake/CTest. [VERIFIED: `tests/CMakeLists.txt:928-935`; exact quote: `target_compile_features(test_ppu PRIVATE c_std_17)` and `set_target_properties(test_ppu PROPERTIES C_EXTENSIONS OFF)`] |
| CMake and CTest | Installed CMake/CTest 4.4.3 | Build, register corpus/control tests, and keep source/test boundaries | Existing project tests use this path; `phase1` is the configured phase test command. [VERIFIED: `.planning/config.json:54`; exact quote: `"cmake --preset phase1 && cmake --build --preset phase1 && ctest --preset phase1 --output-on-failure --no-tests=error"`] |
| Python standard library (`json`, `hashlib`, `struct`, `zlib`, `pathlib`) | Installed Python 3.15.2 | Strict bounded manifest, identity, and narrow PNG handling | Existing checkers already use stdlib JSON duplicate-key rejection, root-confined paths, bounded reads, and `zlib`; add only the exact PNG forms needed by the admitted files. [VERIFIED: `tests/scripts/verify-fixture-admission.py:56-104`; `tests/scripts/verify-age-m3-pixels.py:32-39,80-103,106-125`]

### Supporting — separate fixture reproduction only

| Tool | Version/evidence | Purpose | When to Use |
|------|------------------|---------|-------------|
| RGBDS (`rgbasm`, `rgblink`, `rgbfix`) | The reviewed Mealybug Makefile uses these commands but gives no version. Existing project research reports the selected Mealybug source plus `mgblib` pin reproducing under RGBDS 0.4.2 and 0.5.1; local `rgbasm` reports 1.0.4. Do not treat local 1.0.4 as qualified. [CITED: Mealybug pinned Makefile; VERIFIED: `.planning/research/v0.2/STACK.md:181` and environment probe] | Rebuild the five Mealybug source ROMs, then compare the outputs to checked-in bytes | Only in the explicit reproduction workflow; first choose and verify one source-pinned builder/tool identity and record exact invocation/patches. |
| WLA-DX (`wla-gb`, `wlalink`) | Existing Mooneye preparation record pins source commit/tree and reports `wla-gb 10.7`, `wlalink 5.22`; these executables are absent in the current environment. [VERIFIED: `fixtures/mooneye/SOURCES.md:5-8`; exact quoted tool outputs in `fixtures/mooneye/manifest.json:16-25`] | Build the four selected Mooneye ROMs from the pinned source | Only in a separately invoked reproduction workflow. Reuse the pinned tool source and ordering controls; do not add WLA-DX to ordinary CTest or the consumer package. |

No new package or test framework is needed. The package legitimacy gate does not apply because this phase installs no external package. [CITED: locked D-05; local project stack in `.planning/research/v0.5/STACK.md`]

## Fixed Corpus Survey

Keep the following nine IDs exactly. The current CGB-era inventories use Mealybug case stems and Mooneye IDs of the form `mooneye:acceptance/ppu/<source>`; retain these identifiers and do not let an unsupported model, malformed input, absent file, or failed comparison remove a row. [VERIFIED: `tests/external/cgb-ppu-dispositions.json:156-167`; `tests/external/cgb-corpus-inventory.json:49498-49512,49614-49628`; exact quoted IDs include `"m3_bgp_change"` and `"mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s"`]

| Stable ID | Pinned source | Locked expectation/profile | Evidence found | Qualification gap before Phase 26 |
|-----------|---------------|----------------------------|-----------------|------------------------------------|
| `m3_bgp_change` | Mealybug `src/ppu/m3_bgp_change.asm` | DMG-CPU B image | Source and `DMG-blob` PNG identities available; one older ROM digest is recorded below. | Primary source does not connect `DMG-blob` to DMG-CPU B; rebuild exact ROM and close helper/submodule rights. |
| `m3_scx_low_3_bits` | Mealybug `src/ppu/m3_scx_low_3_bits.asm` | DMG-CPU B image | Source and `DMG-blob` PNG identities available. | Same model-label ambiguity; exact ROM bytes and complete inclusion closure still need a reproduction record. |
| `m3_lcdc_tile_sel_change` | Mealybug `src/ppu/m3_lcdc_tile_sel_change.asm` | DMG-CPU B image | Source and `DMG-blob` PNG identities available. | Same model-label ambiguity; exact ROM bytes and complete inclusion closure still need a reproduction record. |
| `m3_window_timing_wx_0` | Mealybug `src/ppu/m3_window_timing_wx_0.asm` | DMG-CPU B image | Source and `DMG-blob` PNG identities available. | Same model-label ambiguity; exact ROM bytes and complete inclusion closure still need a reproduction record. |
| `m3_lcdc_obj_size_change_scx` | Mealybug `src/ppu/m3_lcdc_obj_size_change_scx.asm` | DMG-CPU B image | Source and `DMG-blob` PNG identities available. | Same model-label ambiguity; exact ROM bytes and complete inclusion closure still need a reproduction record. |
| `mooneye:acceptance/ppu/intr_2_mode3_timing.s` | Mooneye pinned PPU acceptance source | DMG-CPU-B software profile | Source declares `DMG` pass; README says DMG includes revisions 0/A/B/C and describes the common result protocol. | Broad DMG family applicability is not an exact DMG-CPU-B-only attestation; build exact ROM and close `common.s`/asset/helper chain. |
| `mooneye:acceptance/ppu/intr_2_mode0_timing.s` | Mooneye pinned PPU acceptance source | DMG-CPU-B software profile | Source declares `DMG` pass and measures transfer to mode 0 with no sprites, scroll, or window. | Same revision limit; build exact ROM and close transitive source/assets. |
| `mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s` | Mooneye pinned PPU acceptance source | DMG-CPU-B software profile | Source declares DMG/MGB/SGB/SGB2 pass and CGB/AGB/AGS fail. | Same revision limit; preserve its fail-model list; build exact ROM and close transitive source/assets. |
| `mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s` | Mooneye pinned PPU acceptance source | DMG-CPU-B software profile | Source declares `DMG` pass; it calls `print_load_font`, so its common/font closure is material. | Same revision limit; record exact zero-font bytes/recipe/effect, build exact ROM, and close all helpers/assets. |

Source IDs and header claims are from the pinned primary sources; broad family claims must not be rewritten as exact revision claims. The Mealybug screenshots are author-emulator expectations. Mooneye's result headers are author-attested hardware applicability. A GabbaBoy execution is software evidence only. [CITED: Mealybug README; Mooneye README lines 181-220 and pinned fixture headers]

### Source pins and currently available byte identities

**Mealybug source pin:** repository commit `70e88fb90b59d19dfbb9c3ac36c64105202bb1f4`, tree `a512db5fa7e09abb34046e754e989dfb928aec0e`; its `mgblib` submodule is pinned at `1d9045a4b4cbd1ec5223e672a1cef965e9fcd194`. Project research says the submodule is needed at that exact pin for old RGBDS builds and the `old_skool_outline_thick` asset's provenance is unresolved. The upstream Makefile adds `mgblib/` as an include directory, while selected ROM sources include `inc/hardware.inc` and `inc/utils.asm`, which brings the font helper into the candidate source closure. The local audit states the font ends up in “all Mealybug ROMs”; the phase must verify exact linkage for each selected case. Do not treat `mgblib`'s MIT code license as a font grant. [VERIFIED: `.planning/research/v0.2/STACK.md:65,90,181`; exact quote for the rights gap: `"author, source and license are not stated"`; CITED: pinned Mealybug Makefile and selected sources]

The five selected source Git blob IDs are:

| Source | Git blob ID (SHA-1 object ID; not SHA-256) |
|--------|-------------------------------------------|
| `src/ppu/m3_bgp_change.asm` | `b39bec010522a9074faaabf577223f92fadc4c0b` |
| `src/ppu/m3_scx_low_3_bits.asm` | `f44b935cf63c0062c522c27d32efbe5dd52b81de` |
| `src/ppu/m3_lcdc_tile_sel_change.asm` | `8432918ecc949a507a72964be14600b3a0710ce7` |
| `src/ppu/m3_window_timing_wx_0.asm` | `f57555d313d280e6e946892a46c79e849bd0ad78` |
| `src/ppu/m3_lcdc_obj_size_change_scx.asm` | `a5509c3c2cb06f5acc4442b8743bfad23e7c5bf9` |

These are immutable source-object identities; the admitted manifest still needs per-file SHA-256 and exact inclusion hashes. The repository root has an MIT license, but the selected screenshots and embedded old-skool font require their own rights assessment; do not infer that every image/font is cleared by the root notice. [VERIFIED: pinned Mealybug tree/source blob survey; revision/tree cross-referenced in `.planning/research/v0.5/SUMMARY.md`; CITED: pinned Mealybug LICENSE and `mgblib` source]

The pinned Makefile's exact build shape is `rgbasm -i mgblib/ -M <depfile> -o <object> <source>`, then `rgblink -n <symfile> -m <mapfile> -o <rom> <object>`, then `rgbfix -v -p 255 <rom>`. Its source names no RGBDS version. The earlier project record reports byte-identical builds with RGBDS 0.4.2 and 0.5.1 for the repository at this pin, but the selected outputs still need to be rebuilt, hashed, and rights-reviewed. [CITED: pinned Mealybug Makefile; VERIFIED: `.planning/research/v0.2/STACK.md:181`]

The five available reference images resolve in the pinned tree to `expected/DMG-blob/`. Their exact raw-file identities are:

| Reference file | Size | SHA-256 | PNG form |
|----------------|------|---------|----------|
| `m3_bgp_change.png` | 404 B | `c46133683a51f6eed3c79deb99cb0aa516f147918276c73f335c2b7d5d821f98` | 160x144 grayscale, packed 1/2-bit |
| `m3_scx_low_3_bits.png` | 328 B | `a05cd516b63ee547f6a8fa373bdecf46308baa5806be7f55f3eba207c3c03d21` | 160x144 grayscale, packed 1/2-bit |
| `m3_lcdc_tile_sel_change.png` | 506 B | `89a93cff7409b0b884a4549c4eceb2b246a68e10e0f70a3429842001b9577dd9` | 160x144 grayscale, packed 1/2-bit |
| `m3_window_timing_wx_0.png` | 307 B | `12d9d8d6124ec45524b8d0e5b5745c5f5481feea9080d557c9a182132538c869` | 160x144 grayscale, packed 1/2-bit |
| `m3_lcdc_obj_size_change_scx.png` | 421 B | `a32dcd889e89623fc6225f1044043bddec22be533626517ad0d2cb2f3447f11a` | 160x144 grayscale, packed 1/2-bit |

All five pinned files are author-emulator screenshots; the README separately describes real-device photos as blurry. Preserve this oracle class and do not use those photos to imply the PNGs are device captures. The existing AGE comparator accepts 8-bit RGB/RGBA only, so it cannot consume these packed grayscale references unchanged. Implement the smallest strict stdlib PNG extension for the verified input forms, or convert once in a separately recorded admission step and pin both original and canonical bytes; do not introduce Pillow/ImageMagick into normal tests. [VERIFIED: raw image bytes at the pinned Mealybug tree, SHA-256 and IHDR survey; CITED: pinned Mealybug README; VERIFIED: `tests/scripts/verify-age-m3-pixels.py:32-39,106-125`, which quotes `bit_depth != 8` and `color_type not in (2, 6)`]

One earlier project research record contains the exact value `` `ppu/m3_bgp_change.gb` `52151476d16b04654123e64bd2c22702571c529761d9c9bc2f485ca2538fc035` `` and reports it under Mealybug RGBDS 0.4.2 / 0.5.1. Treat it as a historical lead, not a replacement for the current per-case reproduction: the other four ROM hashes, full build records, and a current-byte verification are absent from that record. [VERIFIED: `.planning/research/v0.2/STACK.md:196-199`]

**Mooneye source pin:** commit `31510e12eea6286d36eea060a6adde755e1067aa`, tree `2b8c52424a49a2a7466cf631fd8992c53d0de2fa`. The four selected source Git blob IDs are `333181508f5c4c5e198e07fe7b9cb4f3336ac8e4` (`intr_2_mode3_timing.s`), `bdbe4cf3fc2c1b8779388dee6cbb4819d0ff7018` (`intr_2_mode0_timing.s`), `a27c8fba793b69b1e452212503821d7148979f5f` (`hblank_ly_scx_timing-GS.s`), and `39b646a982c2fc03e592fb15e670ba5d7f668ac6` (`intr_2_mode0_timing_sprites.s`). These 40-character Git object IDs are not the required fixture SHA-256 values. The PPU ROMs are not currently in `fixtures/mooneye/`; their exact output bytes and per-ROM SHA-256 are not established here. [VERIFIED: pinned Mooneye tree/source blob survey; local inventory inspected]

The existing Mooneye build record uses `wla-gb -I <absolute common directory> -o <object> <source>`, followed by a link file listing the object under `[objects]` and `wlalink -d -S <link file> <ROM>`. The cross-host note records nondeterministic section ordering for the upstream linker path; existing reproduction tooling uses a source-order strategy for candidate comparisons. For these PPU cases, pin and record the selected ordering strategy and its exact output bytes; do not assume the CPU/timer candidate patch is appropriate for PPU sources. [VERIFIED: `fixtures/mooneye/SOURCES.md:5-8,26-36`; `tests/scripts/reproduce-mooneye.sh:157-196`]

## Architecture Patterns

### Data flow

```text
Pinned source + reviewed notices
        │ explicit reproduction command
        ▼
Pinned builder + exact source/helper closure ──► candidate ROM/image bytes
        │                                         │
        │                                         ▼
        │                                  SHA-256 matches pin?
        │                                    /          \\
        │                                  yes           no
        │                                   │             └─► bounded drift report; stop admission
        │                                   ▼
        └──────────────────────────────► checked-in fixture inputs + manifest
                                                  │ offline, fixed inventory
                                                  ▼
DMG-CPU-B software profile ──► bounded run ──► per-case result ledger
       │                         │                     │
       │                         ├─ Mealybug: frame at its documented breakpoint
       │                         └─ Mooneye: source-defined result protocol
       └── software outcome only                        ├─ all pass ─► corpus result reflects observations
                                                       └─ any non-pass ─► atomic ledger, then CTest failure
```

The reproduction step must never rewrite normal test inputs automatically. Keep Mealybug image expectation, Mooneye author-attested expectation, and GabbaBoy actual output/result as separate fields and evidence classes. [CITED: locked D-03/D-05; Mealybug README; Mooneye README]

### Recommended project structure

Keep the new inventory and inputs under a dedicated PPU fixture directory, with adjacent source/provenance/notice documentation. Keep the new PPU validator and explicit reproduction script in `tests/scripts/`, register focused tests in `tests/CMakeLists.txt`, and leave `cmake/VerifyMooneye.cmake` CPU/timer-only. Add an archive membership check to the existing Git-generated source archive rehearsal so the fixtures and notices are present there, while preserving the explicit CMake install allow-list so they stay out of consumer packages. Exact new paths are within the agent's discretion; do not add them to installed consumer targets. [VERIFIED: `.github/workflows/release-rehearsal.yml:237-248` runs `git archive` and source-archive checkers; `CMakeLists.txt:252-275` explicitly installs the named `fixtures/tracer`, `fixtures/visible-demo`, and `fixtures/mbc1-continuation` inputs; `cmake/VerifyMooneye.cmake:82-100` accepts only the quoted categories `"cpu"` and `"timer"]

### Pattern 1: Fixed inventory, separate eligibility/execution, terminal outcome

**What:** The manifest defines exactly the nine locked IDs. Each run emits exactly one bounded row per ID, even for missing or rejected inputs. Compute all family and aggregate counts from rows, not separate mutable counters. Eligibility and actual execution are independent facts; one of the six locked terminal outcomes records the final state. [CITED: locked D-06/D-07]

**When to use:** Every PPU corpus invocation, including admission/protocol controls.

**Example:** The schema may name fields as the planner chooses, but it should represent `family`, stable `id`, expected `model`, `oracle_class`, eligibility, execution, terminal outcome, and bounded reason, then derive counts. No filter may silently remove a candidate. [CITED: locked D-06/D-07]

### Pattern 2: Offline execution; explicit reproduction

The current Mooneye source workflow is a useful model: an explicit preparation command pins suite/tool sources and trees, builds in an isolated work directory, hashes outputs, and compares them to the checked-in files. The ordinary test path consumes only repository bytes and does not fetch or assemble. The existing PPU implementation tests are C17 CTest cases and can host independent guest controls without an assembler. [VERIFIED: `tests/scripts/reproduce-mooneye.sh:1-16,120-177`; `tests/CMakeLists.txt:928-935`]

### Pattern 3: Strict bounded data parsing

Use project stdlib patterns for duplicate-key rejection, finite JSON values, file size bounds, root-contained allow-listed paths, and bounded decompressed pixel data. The current AGE parser explicitly limits dimensions and rejects unsupported bit depth/color type; extend only for the exact pinned PNG forms. The project fixture checker already defines an identity/hash helper and rejects duplicate object keys. [VERIFIED: `tests/scripts/verify-fixture-admission.py:56-104`; `tests/scripts/verify-age-m3-pixels.py:32-39,80-103,106-125`]

### Anti-patterns to avoid

- Reuse the CPU/timer Mooneye manifest as the PPU inventory or widen its verifier to PPU. Keep separate eligibility/reporting policy. [VERIFIED: `cmake/VerifyMooneye.cmake:61-100`; exact quoted accepted categories: `"cpu"` and `"timer"`]
- Count only files present on disk, or let `skip`/filter remove a locked ID; this makes missing or wrong-model files disappear from the denominator. [CITED: locked D-06]
- Convert a renderer mismatch into a harness/admission pass. A successful negative-control test verifies the control path, not renderer correctness. [CITED: locked D-03/D-07]
- Trust a repository-wide license as sufficient for images, submodules, fonts, or other embedded assets. Review every included item and preserve applicable notices. [CITED: locked D-04; Mooneye `SOURCES.md` and `FONT-LICENSE.txt`]
- Run reproduction/download/build logic from ordinary CTest or consumer builds; it breaks the offline contract. [CITED: locked D-05]

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| General image framework | A broad image library or a custom general-purpose PNG stack | Existing Python stdlib/zlib checker, narrowly extended for pinned packed grayscale bytes | Required corpus is small and known; strict supported-format handling is easier to bound and keeps normal tests offline. |
| JSON parser | A handwritten parser | Python stdlib `json` with duplicate-key rejection and explicit size/depth/shape checks | Existing code already uses this pattern for untrusted manifests. |
| Assembly toolchain | In-tree assembler or runtime ROM generation | Pinned RGBDS/WLA-DX only in separately invoked reproduction scripts | The emulator test path should execute admitted bytes, not depend on assembly tooling. |
| Fixture identity | A mutable generated fixture directory as oracle | Checked-in bytes plus SHA-256 pins and a drift-reporting reproduction action | Regeneration must not silently redefine expectations. |
| Result accounting | Independent hard-coded counters | Counts derived from the exact fixed ledger rows | This prevents skipped/missing IDs from shrinking the denominator. |

**Key insight:** The expensive failure here is an untraceable or wrongly labeled oracle, not insufficient parser generality. Keep the parser narrow and the evidence record complete; stop if the exact fixed set cannot be qualified. [CITED: D-02/D-06/D-07]

## Common Pitfalls

### Pitfall 1: Calling `DMG-blob` a DMG-CPU-B capture without a source link

**What goes wrong:** The expected PNGs are assigned a narrower hardware model than the primary source demonstrates. **Why:** The lock names `DMG-CPU B`, while the README labels screenshot paths `DMG-blob` and says they are the author's emulator outputs. **How to avoid:** Preserve locked IDs and intended profile, but qualify the mapping from an authoritative pinned source before admitting; do not substitute another image or widen the candidate search. **Warning sign:** Manifest has `DMG-CPU-B` while provenance only says `expected/DMG-blob`. [CITED: pinned Mealybug README; D-01/D-02]

### Pitfall 2: Treating Mooneye `DMG` as an exact DMG-CPU-B claim

**What goes wrong:** Broad model applicability is presented as revision-specific evidence. **Why:** The pinned Mooneye README says DMG includes revisions 0/A/B/C; the selected test headers say `DMG`, not `DMG-CPU-B`. **How to avoid:** Record test-author DMG-family applicability separately from the emulator's selected DMG-CPU-B software profile. Preserve the SCX test's explicit fail list. **Warning sign:** Per-case source evidence claims one CPU revision when the source only names DMG. [CITED: pinned Mooneye README lines 181-203 and selected source headers]

### Pitfall 3: Sprite helper/font closure is omitted

**What goes wrong:** The sprite ROM's build or redistributed bytes contain an unqualified font/helper asset. **Why:** `intr_2_mode0_timing_sprites.s` calls `print_load_font`; Mooneye's `common.s` includes a font whose upstream source tree has no separate font-specific license. **How to avoid:** Use the project's 2032-byte zero replacement only after recording its exact bytes/hash, source recipe, layout, and unchanged protocol. Close every helper include for each case. **Warning sign:** Rights record only cites Mooneye's repository MIT license. [VERIFIED: `fixtures/mooneye/SOURCES.md:10-16` and `fixtures/mooneye/FONT-LICENSE.txt:1-10`; exact quote: `"2032 zero bytes generated by font-source.c"`]

### Pitfall 4: Assuming checked-in sources prove ROM identity

**What goes wrong:** Output bytes vary with assembler/linker version or order while the same `.asm` source is cited. **Why:** Mealybug's Makefile names the assembler tools but not RGBDS version; the existing Mooneye notes document linker ordering sensitivity. **How to avoid:** Pin builder source/version and flags, retain exact generated outputs, compare byte-for-byte, and report drift without replacing fixtures. **Warning sign:** Manifest has source commit and output filename but no output SHA-256 or full recipe. [CITED: Mealybug pinned Makefile; VERIFIED: `fixtures/mooneye/SOURCES.md:5-8,26-36`]

### Pitfall 5: Existing image parser rejects the selected PNGs

**What goes wrong:** Valid references are treated as malformed or the parser silently accepts data outside the pin. **Why:** Current AGE decoder accepts only 8-bit RGB/RGBA; selected images use packed grayscale. **How to avoid:** Add only verified 1/2-bit grayscale handling, maintain decompression/chunk/input bounds and exact digests, and use negative controls for bad CRC, unsupported mode, oversized output, and changed expected bytes. **Warning sign:** Reuse of `verify-age-m3-pixels.py` without a format test. [VERIFIED: `tests/scripts/verify-age-m3-pixels.py:106-125`; exact quote includes `bit_depth != 8` and `color_type not in (2, 6)`]

### Pitfall 6: Confusing protocol-control green with PPU correctness

**What goes wrong:** A control test passing is reported as an external fixture or renderer pass. **Why:** It proves only that a harness branch classified a designed input. **How to avoid:** Use test names that say protocol/control; keep current real-corpus results and failures in the ledger. Add known-pass, changed-output fail, invalid, wrong-model, missing, and timeout probes. **Warning sign:** Aggregate CTest success is the only corpus report. [CITED: D-03/D-07]

## Code Examples

### Existing PPU CTest pattern

The current project-owned tests compile as strict C17 and register named cases through CTest; this is the established place for independent controls. [VERIFIED: `tests/CMakeLists.txt:928-935`; exact quoted source: `add_executable(test_ppu test_ppu.c)`, `target_compile_features(test_ppu PRIVATE c_std_17)`, `set_target_properties(test_ppu PROPERTIES C_EXTENSIONS OFF)`, `add_test(NAME ${case} COMMAND test_ppu ${case})`]

```cmake
add_executable(test_ppu test_ppu.c)
target_link_libraries(test_ppu PRIVATE GabbaBoy::core)
target_compile_features(test_ppu PRIVATE c_std_17)
set_target_properties(test_ppu PROPERTIES C_EXTENSIONS OFF)
foreach(case frame_composition_bg frame_composition_window frame_composition_sprites frame_composition_priority
             ppu_timing_modes ppu_timing_stat ppu_timing_lcd ppu_timing_fetch
             ppu_timing_partition frame_copy_failures frame_generation_lifecycle)
  add_test(NAME ${case} COMMAND test_ppu ${case})
endforeach()
```

### Bounded stdlib parsing pattern

For the new manifest, adapt the project's duplicate-key and non-finite-number rejection and resolve each relative path under the repository/fixture root. Do not copy unrelated product-package policy from the general fixture admission checker. [VERIFIED: `tests/scripts/verify-fixture-admission.py:82-104`; quoted pattern: `object_pairs_hook=unique_pairs`, `parse_constant=reject_constant`, and `MAX_MANIFEST_BYTES`]

```python
value = json.loads(
    text,
    object_pairs_hook=unique_pairs,
    parse_constant=reject_constant,
)
```

### Mooneye result interpretation

The pinned suite's documented success protocol uses the six-register Fibonacci sentinel at `LD B,B`; its failure sentinel is a repeated `0x42` byte. Read and validate the complete result signature only at the expected protocol point, and retain timeout as a distinct outcome. These values classify author-test output; they do not prove physical behavior on the current machine. [CITED: pinned Mooneye README, pass/fail reporting]

## State of the Art

No new emulator architecture or dependency is required for this admission phase. The important current practice is to treat fixture reproduction as a separate preparation workflow and regular tests as offline consumption of immutable bytes. [CITED: D-05; `fixtures/mooneye/SOURCES.md`]

**Deprecated/outdated:** Using a mutable branch head or a generated-on-test fixture as an oracle is outside the locked admission contract; pin source/tree, toolchain, recipe, and output bytes instead. [CITED: D-04/D-05]

## Assumptions Log

| # | Claim needing confirmation | Section | Risk if Wrong |
|---|----------------------------|---------|---------------|
| A1 | `[ASSUMED]` Mealybug `expected/DMG-blob/` images are the phase's DMG-CPU-B expectations. The pinned README does not establish this name mapping; do not lock it without a primary-source basis. | Fixed Corpus Survey | Wrong-model oracle could produce a false renderer result; this is a Phase 26 stop/rescope condition. |
| A2 | `[ASSUMED]` Mooneye's broad `DMG` source labels are sufficient to compare against the selected DMG-CPU-B software profile for this phase. Treat source applicability and execution profile as distinct until owner-reviewed. | Fixed Corpus Survey | Can overstate revision-specific coverage. |
| A3 | `[ASSUMED]` The pinned Mealybug builder recipe can produce all five exact ROM bytes using one chosen RGBDS version and the pinned `mgblib` submodule. No current five-ROM reproduction record was found. | Supporting Stack | Tool drift or unqualified bytes may invalidate the fixture identity. |
| A4 | `[ASSUMED]` The existing generated zero-font replacement preserves the sprite timing ROM's relevant protocol when used with the exact PPU helper closure. The existing CPU/timer precedent says it does not alter assertions/reporting, but Phase 25 must verify this specific ROM closure. | Common Pitfalls | Font/helper edits could alter the test ROM or reporting behavior. |
| A5 | `[ASSUMED]` The Mealybug repository's root MIT notice covers the selected PNGs and any embedded font bytes. The selected asset-level grant has not been established here. | Fixed Corpus Survey | Rights cannot be declared complete; affected entries remain unqualified and trigger the D-02 stop if unresolved. |

## Open Questions

1. **Can `DMG-blob` be authoritatively tied to the locked DMG-CPU-B reference target?**
   - What we know: the pinned Mealybug README places DMG examples under `expected/DMG-blob/` and characterizes them as the author's emulator screenshots; `photos/` are separate device evidence.
   - What's unclear: the README does not state that `DMG-blob` denotes DMG-CPU B.
   - Recommendation: make this the first bounded source-qualification task. If no primary-source mapping is found, retain the case in the denominator as unqualified and stop/rescope before Phase 26.
2. **What are the exact five Mealybug ROM bytes and the four Mooneye PPU ROM bytes for the selected pins?**
   - What we know: source pins and source object identities are available; one historical Mealybug ROM digest exists; existing WLA-DX source/builder pins exist for Mooneye.
   - What's unclear: a current byte-by-byte reproduction record for all nine ROMs and a per-case exact build recipe are not available.
   - Recommendation: reproduce through isolated, pinned scripts, retain source/build/output evidence, and fail closed on any mismatch. Do not adopt a binary archive or rebuild silently.
3. **What is the complete transitive source/asset closure per selected case?**
   - What we know: Mealybug includes project helpers and Makefile searches `mgblib/`; Mooneye cases include `common.s`, and the sprite case loads the font helper. The project already records a pinned zero-font replacement.
   - What's unclear: every helper/include actually consumed by each of these nine cases; the Mealybug font's exact inclusion and rights; and rights/notice coverage for each selected image and submodule path still need the phase manifest.
   - Recommendation: derive closure from the immutable source tree, hash each included file, cite every notice, and fail admission for a missing rights grant or unexplained dependency. The existing project record says the Mealybug font's author/source/license are not stated; if it is embedded in selected ROM bytes and no license evidence closes this gap, stop/rescope before Phase 26 rather than redistribute it.
4. **What are the boot/capture and finite time budgets for each PPU ROM?**
   - What we know: Mealybug README documents screenshot capture at `LD B,B`; Mooneye defines its result signature and the current project has explicit bootless Mooneye profile precedent.
   - What's unclear: per-case boot setup, capture point, and safe source-derived maximum run duration for this fixed PPU set.
   - Recommendation: derive each protocol from source and runner behavior; include a bounded timeout per row and an explicit timeout control.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|-------------|-----------|---------|----------|
| CMake / CTest | Ordinary offline build and test registration | Yes | 4.4.3 | None needed |
| Python | Bounded manifest and PNG checks | Yes | 3.15.2 | None needed |
| RGBDS | Mealybug reproduction only | `rgbasm` available | 1.0.4 | Pin/obtain the explicitly qualified legacy builder in the separate preparation workflow; do not use 1.0.4 without byte qualification |
| WLA-DX (`wla-gb`, `wlalink`) | Mooneye reproduction only | No | — | Build from the existing pinned source in the explicit preparation workflow; no ordinary CTest fallback required |
| Network access | Explicit pinned source retrieval/reproduction only | Not needed for ordinary CTest | — | Checked-in source/ROM/reference bytes |

**Missing dependencies with no fallback:** None for ordinary offline build/CTest.  
**Missing dependencies with fallback:** WLA-DX is unavailable locally; the existing pinned-source build workflow is the fallback for reproduction.

## Validation Architecture

Nyquist validation is enabled in `.planning/config.json:24` (`"nyquist_validation": true`). The configured quick/full command is `cmake --preset phase1 && cmake --build --preset phase1 && ctest --preset phase1 --output-on-failure --no-tests=error` from `.planning/config.json:54`. It was not run during this research task.

### Test Framework

| Property | Value |
|----------|-------|
| Framework | CMake/CTest with project-owned C17 tests and Python stdlib checkers |
| Config file | `tests/CMakeLists.txt`; repository preset `phase1` |
| Quick run command | Focused Phase 25 CTest selection after planning defines stable names; keep it within the project-configured normal build |
| Full suite command | `cmake --preset phase1 && cmake --build --preset phase1 && ctest --preset phase1 --output-on-failure --no-tests=error` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| PPU-01 | Exact fixed inventory and immutable identities; source closure, rights, tool recipe, byte hashes, model and protocol metadata are complete; missing/invalid input cannot disappear | Integration/checker | New dedicated PPU manifest checker invoked via CTest | No — Wave 0/new implementation |
| PPU-02 | Ledger has one row per fixed ID, consistent nonzero family totals, all six terminal outcomes, atomic write, and controls for known pass/changed output/invalid/wrong-model/missing/timeout | Integration/protocol controls | New dedicated PPU runner/control CTests | No — Wave 0/new implementation |

### Sampling Rate

- Per task: run focused new inventory/parser/control tests after their targets are registered.
- Per phase gate: run the configured Phase 25 suite and inspect the committed result ledger, including the actual renderer outcomes.
- Fixture reproduction is separately invoked and does not become an ordinary CTest dependency.

### Wave 0 Gaps

- [ ] Define a fixed nine-ID inventory and strict schema while keeping the existing Mooneye CPU/timer verifier unchanged.
- [ ] Add pinned fixture/notice files and exact per-case reproduction metadata after the rights/model/byte gates are resolved.
- [ ] Add packed grayscale PNG handling for the pinned reference form, with corruption/format/bounds negative controls.
- [ ] Add atomic ledger writer and synthetic positive/negative controls for all locked outcome classes.
- [ ] Register independent test names so protocol-control CTests cannot be mistaken for renderer passes.

## Security Domain

Security enforcement is enabled in `.planning/config.json:48`. ASVS is a web application standard, so this local offline fixture tool is not ASVS-certified; the relevant adapted control is strict handling of untrusted fixture/manifest bytes. The current OWASP ASVS stable release is 5.0.0. [CITED: OWASP ASVS official overview, https://asvs.owasp.org/]

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | No | No user authentication surface in the offline runner. |
| V3 Session Management | No | No user/session state. |
| V4 Access Control | Limited | Resolve fixture paths under an allow-listed repository root; do not permit manifest-selected arbitrary filesystem paths or commands. |
| V5 Input Validation | Yes | Bound byte/count/dimension/decompression/time limits; reject duplicate JSON keys, non-finite values, malformed schema, invalid PNG CRC/chunks, and unknown IDs. |
| V6 Cryptography | No | SHA-256 is used for integrity identity only; do not add cryptographic protocols or secrets. |

### Known Threat Patterns for the Offline Python/CMake Harness

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Oversized or crafted ROM/PNG/JSON input | Denial of Service | Per-file/total/count/decompression bounds, finite execution budget and timeout; reject excess before allocation/use. |
| Manifest path traversal or symlink escape | Elevation of privilege / Tampering | Relative-path grammar plus resolved-path containment under the fixture root; no manifest-controlled command execution. |
| Duplicate/conflicting JSON fields or forged counts | Tampering | Strict JSON parser with duplicate-key rejection; derive totals from exact rows; compare exact fixed ID set. |
| Partial report after timeout/failure | Tampering / Repudiation | Write to a sibling temporary file, flush/close, atomic replace, then return failure; retain bounded reason and one row per ID. |

## Project Constraints (from AGENTS.md)

- Target Game Boy and Game Boy Color; copied NES/Neo Geo examples are not requirements. Keep this phase DMG-only and never claim the unimplemented renderer works.
- Preserve an original portable C17 core, explicit ownership/error behavior, bounded operations, and adapters around host-specific concerns.
- Prefer small direct helpers and standard-library patterns; do not add a dependency without a demonstrated need.
- No Nintendo boot ROMs, commercial images, unlicensed homebrew, private data, or mandatory telemetry. Every third-party fixture needs documented redistribution rights and a digest.
- Guard ROM/test-data boundaries against overflow, truncation, excess work, and partial mutation. Use explicit bounded parsing.
- Keep local test fixtures/notices in source archives but out of installed consumer packages; update source packaging and install policy together.
- Every deliverable needs an automated check with a negative control. Do not substitute manual UAT for a contract checker.
- Keep phase size within the 12-plan limit; unresolved correctness or security findings require rescope. Stop after the phase by default and preserve v0.4 accepted gaps, the failed Acid2 disposition, and all archival constraints.
- Use privacy-safe automation identity for any commit; never add personal paths, emails, machine identifiers, or secret values to public artifacts.

## Sources

### Primary sources

- [Mealybug README at pinned commit `70e88fb90b59d19dfbb9c3ac36c64105202bb1f4`](https://raw.githubusercontent.com/mattcurrie/mealybug-tearoom-tests/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/README.md) — screenshot naming/provenance, test intent, capture breakpoint, and RGBDS requirement.
- [Mealybug Makefile at the same commit](https://raw.githubusercontent.com/mattcurrie/mealybug-tearoom-tests/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/Makefile) — `rgbasm`, `rgblink`, `rgbfix` and the `mgblib/` include path.
- [Mealybug selected source example](https://raw.githubusercontent.com/mattcurrie/mealybug-tearoom-tests/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/src/ppu/m3_bgp_change.asm) — source header and screenshot breakpoint example.
- [Mooneye README at pinned commit `31510e12eea6286d36eea060a6adde755e1067aa`](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/README.markdown) — family/revision distinctions, pass/fail protocol, hardware test-author scope, and MIT license.
- [Mooneye mode-3 baseline source](https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode3_timing.s) and [sprite timing source](https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/acceptance/ppu/intr_2_mode0_timing_sprites.s) — source headers, `common.s`, and sprite/font helper call.
- [OWASP ASVS official overview](https://asvs.owasp.org/) — current stable standard/version and its web-application scope.

### Repository evidence

- `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-CONTEXT.md` — locked corpus, protocol, and stop/rescope conditions.
- `.planning/research/v0.5/{SUMMARY,FEATURES,STACK,PITFALLS,ARCHITECTURE}.md` — prior bounded candidate research and technical seams.
- `fixtures/mooneye/{SOURCES.md,manifest.json,FONT-LICENSE.txt}` and `tests/scripts/reproduce-mooneye.sh` — existing pinned source, builder, zero-font, and offline/reproduction precedent.
- `cmake/VerifyMooneye.cmake`, `tests/scripts/verify-fixture-admission.py`, `tests/scripts/verify-age-m3-pixels.py`, `tests/test_ppu.c`, `tests/CMakeLists.txt`, and `CMakeLists.txt` — current verifier separation, strict/bounded parsing, image handling, controls, CTest, and package boundary.
- `.planning/research/v0.2/STACK.md` — historical Mealybug builder/output record, explicitly not a substitute for the current complete reproduction.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — existing source/test/build patterns are directly inspected; no new package is required.
- Architecture: HIGH — phase context fixes the runner boundary and current CMake/CTest seams are present.
- Corpus identity/model/rights: MEDIUM — source pins and some hashes are available, but the Mealybug model-directory mapping and exact current ROM bytes are unresolved.
- Pitfalls: HIGH for ledger/offline/rights constraints; MEDIUM for external per-case source/build qualification.

**Research date:** 2026-12-02  
**Valid until:** 2027-01-01 for local architecture; recheck upstream pins only if new source evidence is considered.
