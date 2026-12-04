# Phase 25 Plan 25-05 — Raw Baseline Evidence

## Preconditions

- Immutable admission check at `9e7458fdf93b458786cc3b2abf35aa74cb0f75f1` reported exactly **4/4 eligible**; the five Mealybug cases remained excluded.
- The focused protocol/offline/boundary/owned-control selection passed **10/10** tests: `ppu_protocol_(admission|packaging|offline|boundary|runner|outcome|parser|report)_controls` and `ppu_owned_(pixel|boundary)_controls`.
- The one-shot command used Plan 25-04's offline launcher and rejecting shims. Direct and nested Python socket attempts were denied; `curl`, WLA-DX, and Git `fetch` probes were rejected before the run.

## One-shot external corpus command

Implementation revision: `9e7458fdf93b458786cc3b2abf35aa74cb0f75f1` (the committed source tree used by the run). The runner was `build/tests/test_ppu_corpus`; the raw report path was `build/ppu/ledger.json`.

```text
python3 -I tests/scripts/verify-ppu-fixtures.py --run --runner build/tests/test_ppu_corpus --rev 9e7458fdf93b458786cc3b2abf35aa74cb0f75f1 --report build/ppu/ledger.json
```

**Actual process exit status:** `1`

**Captured command output:**

```text
PPU runner ledger: 0/4 passed; 4/4 entered execution; 5 excluded; report=build/ppu/ledger.json
```

This is a non-pass renderer observation. All four cases entered execution, none passed, and the five exclusions remain separate. The nonzero status is retained without retry or conversion to a passing result.

## Validated report and preserved ledger

**Actual --check-report process exit status:** `1`

**Captured --check-report output:**

```text
PPU runner ledger valid: 0/4 passed; 4/4 executed; 5 excluded
```

This nonzero status is the checker’s required result for a valid ledger whose renderer outcomes are not all passing. The checker accepted the identities, complete four-row inventory, execution counts, budgets, and separate exclusions; it did not convert the raw renderer status into success.

| Case | Outcome | Consumed half-dots | Recorded reason |
|---|---|---:|---|
| `mooneye:acceptance/ppu/intr_2_mode3_timing.s` | `timeout` | 1,123,576 | first result marker was absent within the half-dot cap |
| `mooneye:acceptance/ppu/intr_2_mode0_timing.s` | `timeout` | 1,123,576 | first result marker was absent within the half-dot cap |
| `mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s` | `fail` | 1,731,088 | first LD B,B marker reported the source failure signature |
| `mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s` | `fail` | 2,892,160 | first LD B,B marker reported the source failure signature |

The raw ledger and `.planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-BASELINE.json` are byte-identical: 6,828 bytes, SHA-256 `0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3`. The ledger binds the runner to SHA-256 `441e48242a67d94da4805134369f63f91a58592482a8f7897d4f03cb9c9476cb` (193,920 bytes), core source to `6fbd6fc031d93a6992d0e5d295e0c77397b8f6219f9860f3403176754f117c05`, and build configuration to `7295f974c186e8e46d9fe01b023f823b738c77bd56fe597f1575e3442660e642`.

No blocked network or assembler command was attempted during the run. The separate Plan 25-04 offline negative probes remain recorded above; this result does not claim universal operating-system network isolation.

## Result classification

The admission/execution evidence is complete: exactly 4/4 cases were eligible and executed, and the report validator accepted all four rows and five separate exclusions. The baseline itself is a **complete non-pass software observation**: two timeouts and two assertion failures, with zero passes. The raw command and report checker both returned nonzero, as required for these observed outcomes. No corpus retry was made, and this evidence does not claim that the renderer passed.

`fixtures/ppu/SOURCES.md` and `docs/ppu-corpus.md` now describe the admitted inputs and these outcomes. The evidence checker binds their case rows and claims to the exact report bytes.

## Machine-checkable evidence record

```json
{
  "schema_version": 1,
  "implementation_revision": "9e7458fdf93b458786cc3b2abf35aa74cb0f75f1",
  "raw_run_exit_status": 1,
  "raw_run_stdout": "PPU runner ledger: 0/4 passed; 4/4 entered execution; 5 excluded; report=build/ppu/ledger.json\n",
  "raw_run_stderr": "",
  "check_report_exit_status": 1,
  "check_report_stdout": "PPU runner ledger valid: 0/4 passed; 4/4 executed; 5 excluded\n",
  "check_report_stderr": "",
  "baseline_size_bytes": 6828,
  "baseline_sha256": "0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3",
  "counts": {
    "required": 4,
    "eligible": 4,
    "executed": 4,
    "passed": 0,
    "excluded": 5
  },
  "case_results": [
    {
      "id": "mooneye:acceptance/ppu/intr_2_mode3_timing.s",
      "outcome": "timeout",
      "consumed_half_dots": 1123576,
      "reason": "first result marker was absent within the half-dot cap"
    },
    {
      "id": "mooneye:acceptance/ppu/intr_2_mode0_timing.s",
      "outcome": "timeout",
      "consumed_half_dots": 1123576,
      "reason": "first result marker was absent within the half-dot cap"
    },
    {
      "id": "mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s",
      "outcome": "fail",
      "consumed_half_dots": 1731088,
      "reason": "first LD B,B marker reported the source failure signature"
    },
    {
      "id": "mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s",
      "outcome": "fail",
      "consumed_half_dots": 2892160,
      "reason": "first LD B,B marker reported the source failure signature"
    }
  ],
  "result_claim": "complete_nonpass_observation"
}
```

## Ordinary-suite integration finding

The first configured ordinary CTest run was stopped after approximately nine minutes at roughly test 880 of 1,957, once the common fixture-notice defect had been identified. It was not a completed suite result. The first observed failure was test 591, `v02_adoption_docs`, with `notice-fixture-missing:ppu`; 199 `phase23_docs_controls_shard_*` failures repeated the same missing `fixtures/ppu/LICENSE.txt` condition. The PPU manifest made this fixture directory visible to the shared notice inventory, which requires one `LICENSE.txt` per fixture directory and a matching notice-table row. The partial log remains in ignored `build/Testing/Temporary/LastTest.log.tmp23d9b`; it is diagnostic output, not a passed or complete suite.

Test 810, `v02_delivery_controls`, failed separately because the trusted validator could not create its temporary Git worktree in the default sandbox. The exact low-level `git worktree add --detach` attempt returned 128 with `fatal: could not create leading directories of '.git/worktrees/tree': Operation not permitted`; the same checkout succeeded under narrowly elevated permission, and its worktree plus temporary parent were removed and verified absent. The final full ordinary suite must use that narrow permission for this trusted-validator worktree operation. This environmental adjustment does not change the ROM baseline or any test behavior.

The missing notice is corrected under the bounded exception in `25-PLAN-EXCEPTION.md`. The full ordinary suite will be attempted once after the focused adoption/docs and PPU packaging checks pass; the one-shot ROM corpus run above will not be repeated.
