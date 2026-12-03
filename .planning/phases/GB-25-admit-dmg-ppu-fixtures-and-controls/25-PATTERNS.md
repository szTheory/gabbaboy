# Phase GB-25: Admit DMG PPU Fixtures and Controls — Pattern Map

**Mapped:** 2026-12-02  
**Files analyzed:** 7 likely new or modified file groups  
**Analogs found:** 6 / 7 (the fixed PPU ledger has no direct existing analog)

The paths below are candidate names inferred from the locked phase scope. The planner may choose names and split files, but should keep these boundaries and use the cited analogs. All analog paths were confirmed tracked with `git ls-files`.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `fixtures/ppu/manifest.json`, source/build records, fixture bytes and notices | config/data | file I/O, immutable inputs to batch checks | `fixtures/mooneye/manifest.json`, `SOURCES.md`, `LICENSE.txt`, `FONT-LICENSE.txt` | domain match; different corpus |
| `tests/scripts/reproduce-ppu-fixtures.sh` | utility | explicit batch file I/O and upstream build | `tests/scripts/reproduce-mooneye.sh` | role and flow match |
| `tests/scripts/verify-ppu-fixtures.py` | utility | batch file I/O, parsing, image transform, emulator execution/result report | `tests/scripts/verify-age-m3-pixels.py`; `tests/scripts/verify-fixture-admission.py` | partial matches; new PPU ledger is distinct |
| `tests/CMakeLists.txt` | config | event-driven test registration | PPU registration block at lines 928–935 | exact |
| `tests/test_ppu.c` (if extended for independent controls) | test | generated guest → core execution → frame/timing assertions | same file, guest builder at lines 32–99 | exact |
| `CMakeLists.txt` (only if packaging or source-archive checks need registration) | config | build/package inputs and installed files | install rules at lines 252–275; archive check in `verify-fixture-admission.py` lines 1690–1708 | role match |
| New CTest/check for preserving current Mooneye contract | test/config | batch contract check | `cmake/VerifyMooneye.cmake` and its existing verifier tests | guard only; do not widen or modify the CPU/timer policy |

## Pattern Assignments

### `fixtures/ppu/manifest.json` and provenance files (config/data, file I/O)

**Analog:** `fixtures/mooneye/manifest.json`, `fixtures/mooneye/SOURCES.md`, and the adjacent notice files.

`SOURCES.md` records the exact suite and builder commits/trees, build commands, tool versions, and separate font rights decision (lines 3–16). The manifest stores the replacement-asset digest and builder identity, then gives each fixture its own provenance and run metadata. Keep the Phase 25 inventory fixed at nine IDs and retain unresolved items as ineligible; the current Mooneye manifest's eligible-only schema is not a template for the new ledger's missing/invalid rows.

**Source closure and rights pattern** (`fixtures/mooneye/SOURCES.md`, lines 9–16):

> Each `source_closure` in `manifest.json` lists the acceptance source and every file included by its `common/common.s` at the pinned suite revision. The assembly source and common helper files carry the suite's MIT header. `common/font.bin` is the sole substituted asset.

Use adjacent notices and per-file hashes. Do not copy the existing Mooneye corpus's eligible-only assumption or its CPU/timer policy into the PPU corpus.

**Replacement-asset pattern:** `fixtures/mooneye/FONT-LICENSE.txt` explains the exact size-preserving zero-font replacement and why the upstream artwork is not redistributed. `fixtures/mooneye/font-source.c` is the tracked generator analog. Phase 25 must independently establish the selected PPU cases' helper/font closure and protocol effect before adopting any replacement.

### `tests/scripts/reproduce-ppu-fixtures.sh` (utility, batch file I/O)

**Analog:** `tests/scripts/reproduce-mooneye.sh`.

The script starts with strict shell behavior, validates an explicit mode and exact fixture directory, and defines a digest check (`lines 1–16`). It fetches only manifest-pinned commits, verifies source trees/archive bytes (`lines 139–155`), builds the pinned WLA-DX tool into its workspace (`lines 163–171`), and makes comparison/reporting a separate mode. Ordinary CTest consumes checked-in data and never invokes the network or assemblers.

**Argument/path guard** (`lines 3–16`):

```bash
set -euo pipefail
if [[ $# != 2 || ( $1 != --diagnose && $1 != --compare && $1 != --candidate &&
    $1 != --capture-baseline && $1 != --candidate-repeat-check &&
    $1 != --candidate-compare ) ]]; then
  echo "usage: $0 --diagnose|--compare|... fixtures/mooneye" >&2
  exit 2
fi
fixture_dir=$(cd "$2" && pwd -P)
repo_root=$(git rev-parse --show-toplevel)
[[ "$fixture_dir" == "$repo_root/fixtures/mooneye" ]] || exit 2
```

Adapt this into one deliberately invoked, bounded reproduction workflow. Pin source closure, builder/toolchain, flags/patches and expected output digests; a reproduction mismatch reports drift and never replaces checked-in bytes. Avoid copying unrelated diagnostic/candidate modes from the existing mature script.

### `tests/scripts/verify-ppu-fixtures.py` (utility, file I/O and batch evaluation)

**Analogs:** `tests/scripts/verify-age-m3-pixels.py` and `tests/scripts/verify-fixture-admission.py`.

Use the AGE checker for bounded standard-library PNG handling and reference comparison; it bounds reads (`verify-age-m3-pixels.py:80–103`) and validates PNG chunk lengths and CRCs before decoding (`:106–140`). Extend only for the exact pinned grayscale forms identified by the fixture bytes; preserve strict input, decompression, dimensions and output bounds.

Use the fixture admission checker narrowly for strict JSON, duplicate-key/non-finite rejection, root-confined paths and explicit schema validation (`verify-fixture-admission.py:86–120`, `:330–388`). Its current product/notice rules are separate policy and should not be copied wholesale.

**Strict JSON and path pattern** (`verify-fixture-admission.py`, lines 86–120):

```python
value = json.loads(
    text, object_pairs_hook=unique_pairs, parse_constant=reject_constant
)
path = PurePosixPath(value)
if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
    raise Reject("path-invalid", where)
```

There is no exact existing analog for a nine-row per-case ledger with separate eligibility/execution facts, six terminal outcomes, family denominators, and renderer failures. Design that schema directly from `25-CONTEXT.md` D-06/D-07; derive counts from the fixed rows, preserve all IDs, write atomically before returning non-pass status, and name protocol controls so their success is not described as renderer correctness. Existing atomic replacement is demonstrated by `_write_inventory` in `verify-fixture-admission.py:1227–1244` (`NamedTemporaryFile` in the destination directory, followed by `os.replace`).

### `tests/test_ppu.c` and `tests/CMakeLists.txt` (test/config, generated guest and CTest)

**Analog:** existing Phase 25-adjacent PPU controls already in `tests/test_ppu.c`.

The test owns a bounded 4 KiB guest program, small emit helpers, and checks capacity before constructing a 32 KiB cartridge (`tests/test_ppu.c:11–18`, `:32–48`, `:73–99`). It selects `GBB_PROFILE_DMG_CPU_B`, checks returned statuses with `REQUIRE`, and destroys the instance on failure. Reuse this project-owned guest seam for independent controls; do not change the core or public API in this phase.

**Guest setup excerpt** (`tests/test_ppu.c:73–99`):

```c
static gbb_instance *load_guest_with_tail(const guest_program *p, uint8_t lcdc,
                                          const uint8_t *tail, size_t tail_size) {
    if (p->size > sizeof(p->bytes) - 4u || tail_size > sizeof(p->bytes) - p->size - 4u)
        return NULL;
    uint8_t rom[32768] = {0};
    /* Keep the guest body beyond the cartridge header and checksum bytes. */
    ...
    if (gbb_create(GBB_PROFILE_DMG_CPU_B, &machine) != GBB_OK ||
        gbb_load_rom(machine, rom, sizeof(rom)) != GBB_OK) {
        gbb_destroy(machine);
        return NULL;
    }
```

CTest compiles that target as strict C17 and registers each named case by passing its case name (`tests/CMakeLists.txt:928–935`). Keep protocol-control test names explicit and separate from the live corpus comparison.

### `CMakeLists.txt` package boundary (config)

**Analog:** current explicit fixture install allow-list (`CMakeLists.txt:252–275`).

The install rules enumerate only the three consumer fixtures and their required files. External test-only PPU bytes and notices should remain out of these install lists. If source-archive or product-exclusion checks are changed, use `verify-fixture-admission.py:1690–1708` for the existing bounded `git archive` extraction pattern and the fixture-free product policy checks; add a specific negative control for accidentally installing PPU fixtures.

### Existing Mooneye CPU/timer contract (preserve unchanged)

**Guard:** `cmake/VerifyMooneye.cmake` is the existing CPU/timer admission boundary. It reads the manifest, requires immutable metadata, validates positive finite budgets and byte hashes, and rejects categories outside `cpu`/`timer` (`lines 61–112`). Keep the PPU inventory in a separate verifier/runner so this contract remains intact.

## Shared Patterns

### Exact identities and fail-closed input handling

**Sources:** `fixtures/mooneye/manifest.json`; `tests/scripts/verify-fixture-admission.py:82–120,330–388`; `tests/scripts/verify-age-m3-pixels.py:80–140`.

Apply to the new manifest, source-closure inventory, byte reader, PNG decoder, and report parser. Bound reads and allocations before use, reject unknown/duplicate IDs or fields, and never let malformed, missing, or wrong-model rows shrink the required set.

### Explicit preparation versus offline test execution

**Source:** `tests/scripts/reproduce-mooneye.sh:1–16,139–171` and `fixtures/mooneye/SOURCES.md`.

Keep network access and assembler/toolchain work in a separate explicit command. CTest should consume only pinned checked-in inputs and produce the actual per-case result record.

### Test-only files versus installed product

**Source:** `CMakeLists.txt:252–275`; source archive fixture pattern in `tests/scripts/verify-fixture-admission.py:1690–1708`.

Update source archive inclusion and package exclusion together, and add negative checks so PPU fixtures/notices cannot leak into installed consumer packages.

## No Analog Found

| File/Capability | Role | Data Flow | Reason |
|-----------------|------|-----------|--------|
| Nine-ID PPU result ledger and outcome evaluator | utility/data model | batch | Existing AGE checks compare image frames and Mooneye admission checks fixture inputs; neither models all required PPU rows, eligibility/execution separation, model/oracle classes, and six outcomes. Use the D-06/D-07 contract directly. |

## Metadata

**Analog search scope:** tracked fixture metadata, Mooneye reproduction/verifier, PPU tests and CTest registration, AGE image checker, fixture admission checker, and install/archive boundaries.  
**Files scanned:** 10 targeted tracked analogs  
**Pattern extraction date:** 2026-12-02
