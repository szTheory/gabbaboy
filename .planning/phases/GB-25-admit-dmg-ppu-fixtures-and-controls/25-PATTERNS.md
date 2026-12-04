# Phase 25: Admit DMG PPU Fixtures and Controls - Pattern Map

**Mapped:** 2026-12-03
**Files analyzed:** 10 planned create/modify targets in 25-02 through 25-05
**Analogs found:** 8 / 10 (two targets have no close tracked analog)

## Historical planning gate (superseded by D-297)

The executed 25-01 source audit remains immutable history: all nine original IDs were retained with `source_qualified=0/9` and `eligible=0/9`; no ROM or PNG payload was built or admitted. D-297 now authorizes the active four-case Mooneye route and preserves five Mealybug IDs as excluded/unqualified metadata. Use the active scope in the plans below; the historical nine-case code excerpts in this map are patterns to migrate, not current acceptance rules. This map does not qualify inputs or renderer results.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|---|---|---|---|---|
| `tests/test_ppu_corpus.c` | test | batch, file-I/O, request-response | `tests/test_age_m3.c`; `tests/test_ppu.c` | role-match |
| `tests/scripts/verify-ppu-fixtures.py` | utility | batch, file-I/O, request-response | Same tracked checker; `tests/scripts/verify-age-m3-pixels.py` | exact for admission; role-match for result parsing |
| `tests/CMakeLists.txt` | config | batch | Existing PPU registrations in `tests/CMakeLists.txt` | exact |
| `tests/expected-tests.txt` | config | batch | Existing ordered test inventory in `tests/expected-tests.txt` | exact |
| `CMakeLists.txt` | config | file-I/O / packaging | Existing install allowlist in `CMakeLists.txt` | exact |
| `docs/ppu-corpus.md` | documentation | batch, transform | — | none |
| `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-EVIDENCE.md` | documentation / evidence record | batch | `25-01-SUMMARY.md`; Phase 23 `23-EVIDENCE.md` | role-match |
| `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-BASELINE.json` | config / result ledger | batch, file-I/O | None for an executed, fixed four-case DMG PPU ledger | none |
| `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-VALIDATION.md` | documentation / validation record | batch | Phase 23 `23-VALIDATION.md` | role-match |
| `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/.continue-here.md` | documentation / handoff record | batch | Current `25-CONTINUE.md` | partial; planned path is stale |

## Pattern Assignments

### `tests/test_ppu_corpus.c` (test, batch and file-I/O)

**Analogs:** `tests/test_age_m3.c` and `tests/test_ppu.c`.

`test_age_m3.c` shows a bounded public-core runner: create/load an instance, repeatedly run within a remaining half-dot budget, reject unexpected stop reasons or over-consumption, then copy only a complete frame (lines 179-203, 210-249). Its frame is selected by a source-specific generation marker (lines 234-239), not by taking an arbitrary last frame. The runner also validates CLI bounds and path lengths (lines 291-318).

```c
while (elapsed < max_run_half_dots) {
    const uint64_t remaining = max_run_half_dots - elapsed;
    const uint64_t slice = remaining < RUN_SLICE ? remaining : RUN_SLICE;
    const gbb_run_result run = gbb_run(instance, slice, NULL, 0u);
    if (run.consumed_half_dots > remaining) {
        fprintf(stderr, "age-m3 run-exceeded-bound\n");
        gbb_destroy(instance);
        return 1;
    }
    elapsed += run.consumed_half_dots;
    if (run.reason != GBB_STOP_BUDGET) {
        fprintf(stderr, "age-m3 run-stopped reason=%d\n", (int)run.reason);
        gbb_destroy(instance);
        return 1;
    }
}
```

Use `test_ppu.c`'s small owned guest builder and DMG-CPU-B setup for protocol controls (lines 32-99); its controls compare independent expected frames and preserve outputs on invalid frame-copy calls (lines 657-709). Keep external cases separate from these project-owned control guests. `test_age_m3.c` is a CGB-E AGE runner: do not copy its profile, palette, source marker, or model conclusions into the DMG corpus. Do not change `src/core/gabbaboy.c` or public APIs.

### `tests/scripts/verify-ppu-fixtures.py` (utility, batch/file-I/O)

**Analog:** the same tracked checker is the source-of-truth for inventory and admission. Supplement narrowly from `tests/scripts/verify-age-m3-pixels.py` for bounded image decoding, and from `tests/scripts/verify-fixture-admission.py` only for archive/install boundary checks.

At the original research baseline, the trusted checker hard-coded nine candidate rows (lines 37-50). Under D-297 it must be migrated to four active Mooneye IDs plus a separate five-ID excluded record; the historical snippet below must not be copied as the active inventory:

```python
INVENTORY = (
    ("mealybug:m3_bgp_change", "mealybug", "src/ppu/m3_bgp_change.asm", "author_emulator_image"),
    ("mealybug:m3_scx_low_3_bits", "mealybug", "src/ppu/m3_scx_low_3_bits.asm", "author_emulator_image"),
    ("mealybug:m3_lcdc_tile_sel_change", "mealybug", "src/ppu/m3_lcdc_tile_sel_change.asm", "author_emulator_image"),
    ("mealybug:m3_window_timing_wx_0", "mealybug", "src/ppu/m3_window_timing_wx_0.asm", "author_emulator_image"),
    ("mealybug:m3_lcdc_obj_size_change_scx", "mealybug", "src/ppu/m3_lcdc_obj_size_change_scx.asm", "author_emulator_image"),
    ("mooneye:acceptance/ppu/intr_2_mode3_timing.s", "mooneye", "acceptance/ppu/intr_2_mode3_timing.s", "author_attested_hardware_expectation"),
    ("mooneye:acceptance/ppu/intr_2_mode0_timing.s", "mooneye", "acceptance/ppu/intr_2_mode0_timing.s", "author_attested_hardware_expectation"),
    ("mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s", "mooneye", "acceptance/ppu/hblank_ly_scx_timing-GS.s", "author_attested_hardware_expectation"),
    ("mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s", "mooneye", "acceptance/ppu/intr_2_mode0_timing_sprites.s", "author_attested_hardware_expectation"),
)
EXPECTED_IDS = tuple(row[0] for row in INVENTORY)
```

Strict JSON rejects duplicate keys and non-finite numbers, bounds raw input, and uses exact key sets (lines 80-114). Admission preserves each expected ID in order and turns per-case rejection into an explicit ineligible row instead of shrinking the inventory (lines 362-389):

```python
if not isinstance(rows, list) or len(rows) != len(INVENTORY):
    raise Reject("manifest inventory must contain exactly nine rows")
if [row.get("id") if isinstance(row, dict) else None for row in rows] != list(EXPECTED_IDS):
    raise Reject("manifest inventory IDs/order differ from the fixed nine-case inventory")
```

The original `source_check` printed a nine-case denominator and refused incomplete qualification (lines 471-479). Preserve the fail-closed direction while changing the active denominator to exactly four; keep five exclusions outside the active outcome totals. For report output, use same-directory temporary bytes plus `os.replace`, then remove any leftover temporary file (lines 456-468). Keep eligibility separate from execution and terminal outcome; a protocol-control pass must not become a corpus pass.

Historical analog only: the existing PNG parser bounds input bytes/chunk count/raw dimensions and checks chunk CRC before decoding (`tests/scripts/verify-age-m3-pixels.py`, lines 32-39, 106-145). D-297 excludes Mealybug images from the active route, so do not adapt this parser for Phase 25. Its AGE/CGB palette and model rules are not DMG reference policy.

### `tests/CMakeLists.txt` and `tests/expected-tests.txt` (config, batch)

**Analogs:** current PPU CTest block and matching inventory entries in the same files.

The existing block builds `test_ppu` with strict C17, registers named behavior tests, then gives source/admission controls explicit `ppu_protocol_*` names and finite CTest timeouts (lines 928-943). The exact inventory contains these names in `tests/expected-tests.txt` lines 205-217. Preserve the distinction between a passing protocol control and the raw corpus result. Keep the new runner/control names in the generated/expected test inventory together; never mark the raw non-pass corpus test `WILL_FAIL`, skipped, disabled, or xfail. The existing `cmake/VerifyMooneye.cmake` contract is CPU/timer-only and stays separate and unchanged.

### `CMakeLists.txt` (config, package file-I/O boundary)

**Analog:** current consumer install allowlist in `CMakeLists.txt` lines 252-283.

Install rules enumerate public headers, core/runner binaries, host contract, license, and the three intentionally shipped consumer fixtures. The PPU test corpus, test runner, source tools, and fixture notices are not part of that installed allowlist. Preserve test-fixture exclusion from consumer packages. Source-archive inclusion is a separate boundary; use the bounded `git archive`/path/type/size checks in `tests/scripts/verify-fixture-admission.py` lines 1708-1734 as an analog, not as permission to install the PPU fixtures.

### `docs/ppu-corpus.md` (documentation, batch)

**No close tracked user-facing documentation analog.** `25-CONTEXT.md` supplies the phase boundary and locked evidence terminology; Phase 23 `23-EVIDENCE.md` supplies a tracked pattern for keeping claims and unresolved dispositions separate. These are planning/evidence records, not an existing public corpus guide.

Preserve the amended scope: identify four Mooneye author-attested timing expectations, independent project-owned pixel/timing controls, GabbaBoy software execution, and five excluded Mealybug candidates separately (25-CONTEXT.md D-297). Document exact active input identities and commands only after they are qualified; retain actual `fail`, `invalid`, `wrong_model`, `missing`, and `timeout` outcomes. Do not imply hardware evidence, image-oracle coverage, CGB timing, broad compatibility, or completion from a control pass.

### `25-EVIDENCE.md` and `25-VALIDATION.md` (documentation, batch)

**Analogs:** immutable 25-01 outcome in `25-01-SUMMARY.md`; `23-EVIDENCE.md` and `23-VALIDATION.md` for evidence/validation structure.

The current summary records the exact source-gate refusal and explicitly says no payload was built or run (lines 105-124). Preserve that as a point-in-time outcome; do not rewrite it or convert it into admission. `23-EVIDENCE.md` keeps product, reviewed, and control identities distinct and retains failed attempts and unresolved dispositions (lines 5-18, 39-43). `23-VALIDATION.md` maps each plan/task to evidence and meaningful rejection controls (lines 11-23). Use the structure, not the release-specific claims: list only checks actually performed and keep later protected review/merge as a separate gate.

### `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-BASELINE.json` (result ledger)

**No safe analog for an executed four-case DMG PPU result baseline.** `fixtures/mooneye/pre-admission-baseline.json` records admitted CPU/timer identities and counts, not PPU execution outcomes; `tests/external/cgb-ppu-dispositions.json` is a CGB AGE disposition record, not this DMG corpus. Neither can fill the baseline. Do not create or claim an admitted renderer baseline before the four-case source gate and exact payload admission pass. Keep actual non-pass rows in the later immutable baseline without turning them into success.

### `.continue-here.md` (planned handoff record)

**Current analog:** tracked `25-CONTINUE.md`. Reconcile its former owner-rescope stop to the D-297 plan/review/execute route; do not create a second active handoff that contradicts it.

## Shared Patterns

### Fixed identity and fail-closed qualification

**Sources:** `tests/scripts/verify-ppu-fixtures.py` lines 37-50, 362-389, 471-479; `fixtures/ppu/SOURCES.md`; `25-01-SUMMARY.md` lines 105-124.
**Apply to:** checker, corpus runner, evidence, baseline, and documentation.

Keep exactly four Mooneye IDs active and five Mealybug IDs explicitly excluded. Missing active-case source, rights, model, tool/build identity, ROM bytes, software protocol, or finite budget leaves that case ineligible and blocks downstream execution. Do not infer a Mealybug CPU-B mapping from `DMG-blob`; do not infer asset rights from the repository license. The Mooneye zero-font replacement requires exact recipe and byte evidence.

### Evidence class and outcome integrity

**Sources:** `25-CONTEXT.md` D-03/D-06/D-07; `23-EVIDENCE.md`; `tests/test_ppu.c`.
**Apply to:** ledger, CTest naming, docs, and evidence reports.

Eligibility, execution, terminal outcome, oracle class, and physical evidence are separate facts. A renderer mismatch remains `fail`; test controls establish reporting behavior only. Preserve non-pass outcomes and complete per-case rows before reporting failure. No hardware claim is authorized.

### Bounded and offline operation

**Sources:** `tests/test_age_m3.c` lines 210-249; `verify-ppu-fixtures.py` lines 21-30 and 456-468; `tests/CMakeLists.txt` lines 937-943; `tests/scripts/reproduce-mooneye.sh` lines 1-15.
**Apply to:** any future runner, parser, and packaging controls.

Use independent finite emulated-work and parent wall-time limits, bounded file/child output, strict standard-library parsing, atomic report writes, and task-owned temporary data. Reproduction remains separately invoked; ordinary builds/tests remain offline and need no assembler or new dependency. Under D-297, build only the four pinned Mooneye ROMs after the active source gate passes.

### Test and package boundaries

**Sources:** `tests/CMakeLists.txt` lines 928-943; `CMakeLists.txt` lines 252-283; `cmake/VerifyMooneye.cmake`.
**Apply to:** CTest registrations and packaging checks.

Name protocol controls so they cannot be mistaken for renderer correctness. Preserve the CPU/timer-only Mooneye verifier. Test fixtures may be retained in source archives with their applicable notices while remaining outside consumer installs.

## No Analog Found

| File | Role | Data Flow | Reason |
|---|---|---|---|
| `docs/ppu-corpus.md` | documentation | batch, transform | No tracked public corpus guide exists; the phase context and evidence records define the claims but are not a user-facing corpus manual. |
| `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-BASELINE.json` | result ledger | batch, file-I/O | No existing fixed four-case DMG PPU execution ledger exists; nearest records are either pre-admission CPU/timer metadata or CGB-only dispositions and cannot stand in for it. |

## Metadata

**Analog search scope:** current PPU and AGE tests; PPU/fixture Python checkers; PPU CTest/config inventory; top-level install rules; Mooneye reproduction; fixture source records; tracked phase context/evidence/validation records. Every named analog was verified with `git ls-files`; no ignored/runtime mirror paths are used.
**Pattern extraction date:** 2026-12-03
