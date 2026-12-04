# Technology Stack

**Project:** GabbaBoy — v0.5 DMG PPU Timing  
**Researched:** 2026-12-02  
**Scope:** DMG pixel FIFO/fetcher and variable mode-3 work, exact Mealybug Tearoom/Mooneye fixture admission, project-owned controls, and the existing deterministic performance budget. No hardware claim is made.

## Recommendation

Add **no runtime dependency and no new test framework**. Keep the renderer in the existing portable C17 core and express new PPU behavior with its CTest tests and project-owned C fixtures. Keep CMake/CTest, Python's standard library for bounded image parsing, and the existing Cachegrind `Ir` gate.

Fixture reproduction is a separate preparation toolchain. Mooneye's already-pinned WLA-DX builder can be extended for selected PPU sources. Mealybug's own README says RGBDS is required when building its ROMs from source; its Makefile uses `rgbasm`, `rgblink`, and `rgbfix`. Pin that toolchain and exact source closure only if a selected fixture needs rebuilding. Neither assembler is a core or consumer runtime dependency. The upstream Mealybug README mentions ImageMagick for pixel comparisons, but the project already has a bounded Python/zlib PNG decoder and comparator, so no ImageMagick or Pillow dependency is needed.

**Confidence: MEDIUM.** The recommendation is grounded in the live project code and the suites' own repository files. The exact v0.5 fixture identities and Mealybug RGBDS version have not yet been selected; upstream's README does not specify an RGBDS version, and a future admission must inspect each selected fixture's complete source/submodule and asset closure before declaring redistribution rights.

## Recommended Stack

### Core and test infrastructure

| Technology | Version | Purpose | Why |
|---|---|---|---|
| ISO C | C17, extensions off | Existing emulator core, PPU logic and project-owned guest controls | The core is already a C17 static target. `gabbaboy.c` has per-instance FIFO, fetch stage/phase, transfer age and mode-3 stall state; `ppu_fetcher_step`, `ppu_transfer_dot` and `ppu_advance_dot` are direct seams for the timing work. Keep the model in this code path rather than adding a renderer framework. [Core target](../../../CMakeLists.txt#L73), [PPU pipeline](../../../src/core/gabbaboy.c#L3518) |
| CMake + CTest | Existing project floor: CMake 3.25 | Build and register unit/integration tests | `test_ppu.c` already emits small guest programs and checks mode timing with private observers; `tests/CMakeLists.txt` registers PPU timing cases as CTest tests. CTest is supplied by CMake, so another test runner is unnecessary. [PPU tests](../../../tests/CMakeLists.txt#L928), [CTest tutorial](https://cmake.org/cmake/help/latest/guide/tutorial/Testing%20and%20CTest.html) |
| Python 3 standard library | Existing test tooling | Bounded fixture manifests, image decoding/comparison and admission checks | The existing AGE mode-3 verifier decodes a restricted PNG format with `struct` and `zlib`, then compares pixels and records mismatch signatures. Extend that pattern for selected DMG references when their exact format is pinned; do not add ImageMagick/Pillow just to compare fixture images. [AGE PPU verifier](../../../tests/scripts/verify-age-m3-pixels.py) |
| Valgrind Cachegrind | Existing performance tooling | Deterministic retired-instruction (`Ir`) regression checks | The current gate compares fixed DMG workloads and enforces the recorded limit. Keep its budget policy unchanged. Its own notes say its existing workloads barely exercise PPU/sprite/DMA paths, so v0.5 needs a bounded, project-owned PPU-heavy workload with fixed emulated work and output digest in the same deterministic gate (or an equally strict adjacent gate); the current baseline alone cannot show the new path's cost. [Performance driver](../../../tests/scripts/run-perf-gate.sh), [gate limits and blind spots](../../../tests/baseline/perf-gate-v1.txt) |

### Fixture reproduction only — not a runtime dependency

| Tooling | Version / status | Purpose | Recommendation |
|---|---|---|---|
| WLA-DX (`wla-gb`, `wlalink`) | Already pinned in the Mooneye fixture recipe: 10.7 / 5.22 | Rebuild selected Mooneye source into candidate ROM bytes | Extend the existing reproduction and provenance pattern for the PPU subset. Normal CTest should continue consuming only checked-in, digest-pinned bytes and remain offline. [Pinned Mooneye inputs](../../../fixtures/mooneye/SOURCES.md), [reproduction script](../../../tests/scripts/reproduce-mooneye.sh), [Mooneye Makefile at the source pin](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/Makefile) |
| RGBDS (`rgbasm`, `rgblink`, `rgbfix`) | Needed only when rebuilding Mealybug ROMs; upstream README states no version | Reproduce selected Mealybug test ROMs and verify their outputs | Add an isolated, pinned fixture-preparation recipe only if source rebuild is part of the admission contract. The upstream Makefile also passes `mgblib/` as an include path, so review the exact selected source closure and submodule notices independently. Do not add RGBDS to GabbaBoy's normal build, package, or runtime. [Mealybug README at the reviewed source revision](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/README.md), [Mealybug Makefile](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/Makefile) |

The Mooneye upstream Makefile calls `wla-gb` and `wlalink`; GabbaBoy already records a pinned WLA-DX source archive and versions for its admitted Mooneye fixtures. The source-built fixture preparation step is therefore a development/reproducibility toolchain. It is not linked into the C core or needed to run ordinary CTest. [Mooneye Makefile](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/Makefile), [GabbaBoy Mooneye source record](../../../fixtures/mooneye/SOURCES.md)

### Licensing and redistribution boundary

| Repository | Upstream evidence | Stack consequence |
|---|---|---|
| Mooneye Test Suite | The pinned repository `LICENSE` and assembly source headers contain MIT terms. The README separates acceptance, emulator-only, manual-only, and other suites. [LICENSE](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/LICENSE), [README](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/README.markdown) | Keep the pinned source and license notice with the exact admitted case. Reuse the project's source-closure, model/applicability, output digest, and negative-control record shape. The full suite's license is not a substitute for checking any included assets. |
| Mealybug Tearoom Tests | The repository root `LICENSE` is MIT and requires retention of its copyright and permission notice. The pinned README describes separate DMG and CGB expectations and describes expected screenshots as results from the author's emulator. [LICENSE](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/master/LICENSE), [README at reviewed source revision](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/README.md) | Preserve the root notice, pin exact source and output bytes, and separately inspect selected source dependencies such as the `mgblib` include/submodule. Do not claim the entire repository closure is cleared based only on the root license. |

### Existing implementation and test seams

- [`src/core/gabbaboy.c`](../../../src/core/gabbaboy.c#L3518) already models a fetcher, bounded FIFO, transfer age, scroll discard, window/object stalls, and mode transitions. The code itself labels some timing details unknown; this is an implementation seam, not evidence that the requested DMG timing is already complete.
- [`tests/test_ppu.c`](../../../tests/test_ppu.c) generates small ROM programs directly in C and observes bus/PPU events. Use it for project-owned positive controls and mutations, avoiding an assembler for controls whose purpose is to isolate a timing rule.
- [`tests/CMakeLists.txt`](../../../tests/CMakeLists.txt#L928) already makes those PPU checks ordinary CTest cases.
- [`tests/scripts/verify-age-m3-pixels.py`](../../../tests/scripts/verify-age-m3-pixels.py) demonstrates bounded PNG input and pixel-level comparison using Python standard-library modules.
- [`tests/scripts/run-perf-gate.sh`](../../../tests/scripts/run-perf-gate.sh) and [`tests/baseline/perf-gate-v1.txt`](../../../tests/baseline/perf-gate-v1.txt) are the existing deterministic budget seam. Preserve the recorded limit; add PPU-relevant measured work and correctness-digest checks rather than relaxing the ratio or treating the existing workloads as PPU coverage.

## Alternatives Considered

| Category | Recommended | Alternative | Why not |
|---|---|---|---|
| PPU implementation | Extend the existing C17 per-instance pipeline | Add a PPU emulation library or generic rendering framework | The current pipeline already sits on the core's clock and bus timing path; a separate framework would add a dependency and boundary without solving the DMG timing model. |
| Unit/integration tests | CTest plus the existing C tests | Add a third-party C test framework | Current tests are registered and run through CTest, and project-owned PPU ROMs can be generated in C. No uncovered need justifies another framework. |
| Mealybug image comparison | Existing bounded Python/zlib comparator adapted to exact pinned references | ImageMagick or Pillow | Upstream documents ImageMagick as a usage option, while the project already owns a constrained PNG parser/comparator. A new image package does not improve runtime or fixture provenance. |
| External fixture builds | Separate source-pinned preparation commands; checked-in admitted ROMs for ordinary CI | Fetch, assemble or download the suite during every CTest run | It couples routine tests to the network and upstream tool availability. Existing fixture practice separates byte reproduction/admission from offline emulator runs. |

## Installation and Use

No product dependency installation is required. Continue using the repository's existing CMake preset and CTest workflow:

```bash
cmake --preset phase1
cmake --build --preset phase1
ctest --preset phase1 --output-on-failure --no-tests=error
```

Run the pinned WLA-DX/Mooneye and any newly added RGBDS/Mealybug commands only from explicit fixture reproduction workflows. Do not attach either assembler to the installed `GabbaBoy::core` target or require them for ordinary builds, runtime use, or CTest execution.

## Sources

Primary upstream sources, checked 2026-12-02:

- [Mealybug Tearoom README at `70e88fb90b59d19dfbb9c3ac36c64105202bb1f4`](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/README.md) — suite purpose, model-specific expectations, RGBDS requirement, expected image comparison approach.
- [Mealybug Tearoom Makefile at the same revision](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/70e88fb90b59d19dfbb9c3ac36c64105202bb1f4/Makefile) — actual assembler/linker/fixer commands and include path.
- [Mealybug Tearoom repository LICENSE](https://github.com/mattcurrie/mealybug-tearoom-tests/blob/master/LICENSE) — MIT terms and notice requirement; exact selected revision still requires fixture-level rights verification.
- [Mooneye README at `31510e12eea6286d36eea060a6adde755e1067aa`](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/README.markdown), [LICENSE](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/LICENSE), and [Makefile](https://github.com/Gekkio/mooneye-test-suite/blob/31510e12eea6286d36eea060a6adde755e1067aa/Makefile) — suite organization, MIT terms and actual WLA-DX builder commands.
- [CMake CTest tutorial](https://cmake.org/cmake/help/latest/guide/tutorial/Testing%20and%20CTest.html) and [target compile-features tutorial](https://cmake.org/cmake/help/latest/guide/tutorial/In-Depth%20CMake%20Target%20Commands.html) — official CMake test registration and target-scoped language standard support.

Local implementation evidence: [CMakeLists.txt](../../../CMakeLists.txt), [src/core/gabbaboy.c](../../../src/core/gabbaboy.c), [tests/test_ppu.c](../../../tests/test_ppu.c), [tests/CMakeLists.txt](../../../tests/CMakeLists.txt), [Mooneye source record](../../../fixtures/mooneye/SOURCES.md), [Mooneye reproduction script](../../../tests/scripts/reproduce-mooneye.sh), [AGE PPU verifier](../../../tests/scripts/verify-age-m3-pixels.py), [performance gate](../../../tests/baseline/perf-gate-v1.txt).
