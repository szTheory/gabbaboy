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

The missing notice is corrected under the bounded exception in `25-PLAN-EXCEPTION.md`. The fresh full ordinary suite was then run once after the focused adoption/docs and PPU packaging checks passed; the one-shot ROM corpus run above was not repeated.

## Fresh full ordinary-suite result

**Command:** `ctest --preset phase1 --output-on-failure --no-tests=error`

The run completed at source head `7e6618d097286107db16f259db9041ed8104c91b` with exit status `8` after 2,472.07 seconds. It reported 1,910 passed, 26 failed, and 21 not run due to dependency failures. The run used the previously diagnosed narrow permission needed only for the trusted validator's disposable checkout below `.git/worktrees`. `v02_delivery_controls` passed in this run; the default-sandbox denial and the isolated elevated checkout success are recorded above as distinct environment results.

| Result | Tests | Exact cause |
|---|---|---|
| Failed | `v02_support_ledger`, `v02_support_ledger_controls` | The active v0.4 producer revision `852f0c12224f7310d745a5d93713fcc668273001` is absent from the local Git object store. The prior direct object probe used the different v0.2.1 producer and does not establish availability of this producer. |
| Failed | `no_phase_paths` | `docs/ppu-corpus.md` linked to an internal planning path. The link was removed afterward; a subsequent focused scanner run advanced to a separate `verify-planning-hygiene.py` allowlist overage (two hits with one pinned). |
| Failed | `phase22_evidence_contract` | The fixture-source boundary checker rejected the required changes to `THIRD_PARTY_NOTICES.md`. |
| Failed | `workflow_policy_coverage_controls` | The release recovery fixture checker rejected its trusted snapshot mismatch with the exact D-209 overlay. |
| Failed | `planning_labels` | The newly registered `ppu_protocol_admission_controls` test lacks its required `planning` label. |
| Failed | `plan_cap` | Archived planning directories for GB-20 through GB-24 have no corresponding active roadmap headings. |
| Failed | `state_pin_planning` | The checker found changed pins/tokens without one exact immutable-base disposition. |
| Failed | `state_fork_matrix_shard_0` through `state_fork_matrix_shard_15` | Immutable fixture union is missing `fixtures/ppu/manifest.json`. |
| Failed | `release_lifecycle_post_tag_recovery_controls` | The pinned producer revision `40a70f3f63c9b18e96a94d61ecbd13dd09d3a01c` lacks `tests/scripts/verify-v02-adoption.py`. |

**Failed test count:** 26. This includes the two support-ledger tests, the individual failures listed above, and all 16 state-fork matrix shards. **Not-run test count:** 21: `state_portable_pins`; `state_fork_matrix`; `state_fork_census`; `state_fork_census_controls`; `state_fork_mutant_controls`; `state_fork_mutants_shard_0` through `_15`; and `state_fork_mutants`. These depend on the failed planning or matrix-shard gates. The later Plan 25-06 CTest run replaced CTest's rolling logs; this exact failed and dependent-not-run inventory remains preserved here and in `25-VALIDATION.md`.

The required committed evidence command passed after the suite:

```text
python3 -I tests/scripts/verify-ppu-fixtures.py --check-evidence --rev 7e6618d097286107db16f259db9041ed8104c91b
PASS: committed PPU evidence is truthful and source-bound; 4/4 eligible, 4/4 executed, 0/4 passed; raw outcome remains complete_nonpass_observation
```

The first completed suite did not meet the plan's all-tests-pass gate. No failure was inverted, skipped or retried, and no second corpus execution was made at that time. The directly observed public-doc path was removed; the remaining integration findings were addressed by the reserved Plan 25-06 gap round described below.

## Plan 25-06 integration result

The gap plan completed at implementation head `6968b422d550be35e01f32dafcfcc5c5a6903cad`. The two Task 2 commits are `c47d3b80` and `6968b422`; Task 1's historical-source and notice-path changes are in `86b53372`, `a7663bf0`, and `26b72950`. The exact compatibility record names base `6c3ffafb0976e5832863976b1bc1786c88c33753`; the ignored build cache previously held stale base `f2b05c9fb3ba314cfe46959b64073ce9441724ca`. Only `GBB_STATE_PIN_BASE_REV` was corrected. `GBB_SAVE_FORMATS_REV` remained `9a25eb92d842fc49d6cc554dabcd19d8a9ae0605`.

The compatibility record's old and new state-golden digests matched the immutable base and current source, and the release token advances from 0.3.0 to 0.4.0 while format and behavior remain 1. The base is an ancestor of the implementation head. Configure and build both passed.

Task 1's six focused tests passed after one default-sandbox denial of the trusted validator's temporary Git worktree control was rerun with the required elevation. Task 2's direct inventory self-test passed with four active payloads, five exclusions, no scheduled or executed PPU ROMs, and the existing 153 continuation cases unchanged. Its five focused CTests passed. The state-pin pair plus inventory control passed 3/3; the existing state-fork matrix, census and mutant dependency chain passed 38/38.

The CTest inventory contained 1,958 tests. The 29 PPU-named and 38 state-fork tests had finite timeouts; none was marked disabled or `WILL_FAIL`, and no CTest command directly launched `test_ppu_corpus`. The PPU unit tests and checker controls do not replay the external ROM corpus.

An initial full-suite attempt in the default sandbox was stopped at 595/1,958 with exit 130 before the previously diagnosed worktree-writing control. It was an incomplete attempt, not a test result. The complete command `ctest --preset phase1 --output-on-failure --no-tests=error` then ran with the previously approved permission for the trusted validator's disposable Git worktree. It completed from `2026-12-04T01:44:59-05:00` to `2026-12-04T02:26:38-05:00` in 2,498.65 seconds: **1,958 passed, 0 failed, 0 not run; exit 0**. This is the fresh full-suite result at the committed implementation head.

After the suite, `verify-ppu-fixtures.py --check-evidence` passed against the same source head and confirmed 4/4 eligible, 4/4 executed, 0/4 passed with `complete_nonpass_observation`. `--check-boundaries` passed for the existing CPU/timer, core, public API, CGB, and v0.4 boundaries. The original baseline remains 6,828 bytes with SHA-256 `0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3`; no PPU ROM was run again.

The final suite's task-local output and the interrupted attempt log are disposable and will be removed after these results are committed. The only PPU offline-shim directory found, `build/ppu/offline-run-plan25-05`, predates this gap plan and remains untouched. The CTest session exited, and `git worktree list` showed only the project worktree.

## Protected PR Windows portability repair

PR #160's first hosted CI run at head `4a1dba1572b27531fe8c58c6ac2bb3938cb85027` failed only in Windows PPU harness controls: the offline command probe selected the platform `curl.exe` instead of its `.cmd` deny shim; Python control scripts were launched as Win32 images; and the owned-runner identity comparison included Windows path-derived executable mode bits that differ from `fstat`. The report-control `KeyError` was a follow-on from the failed overflow-runner launch. The read-only source diagnosis and exact locations are in the CI job log and the collaboration diagnosis; no renderer ROM was rerun.

Before canceling stale package consumers, the versioned snapshot [25-PR160-PRECANCEL.json](25-PR160-PRECANCEL.json) recorded run `47301642126` at the same PR head: its Linux and macOS installed-package jobs were waiting for a matching successful native CI run, and the macOS player-package consumer was waiting for the matching build. Only runner setup/source checkout and each exact-head wait had completed; no package configure/build, smoke test, artifact download, or upload had started. This native run already had a Windows failure, and the harness fix changes the PR head, so these consumers could not qualify and were stopped before product work. All three package-consumer gates remain required for the fixed head.

After the harness fix, the five affected controls passed locally on the configured macOS build: `ppu_protocol_offline_controls`, `ppu_protocol_outcome_controls`, `ppu_protocol_report_controls`, `ppu_owned_pixel_controls`, and `ppu_owned_boundary_controls` (5/5; 39.01 seconds). The configured checker interpreter is recorded in `build/CMakeCache.txt` as Python 3.14.4. Hosted Windows validation is still required because the three defects depend on Windows command resolution and stat behavior.

## PR #160 cross-platform CI follow-up

The macOS native job timed out only `ppu_protocol_offline_controls` at its registered 60-second CTest limit on PR head `26d66c1c5411f51a367bf9dba52674274a966f95` (run `47310847862`, job `144965551146`; 60.21 seconds). The original PR head `4a1dba1572b27531fe8c58c6ac2bb3938cb85027` showed the same timeout at 60.07 seconds (run `47301642124`, job `144934453868`). The Windows-only harness branches are inactive on macOS, so this timeout was independent of the Windows fix.

The Windows run on head `26d66c1c` found three failures in its 1,820-test inventory: `ppu_owned_pixel_controls`, `ppu_owned_boundary_controls`, and `ppu_protocol_offline_controls` (run `47310847862`, job `144965551081`). The owned-runner controls reached the path-to-descriptor identity check and rejected an unchanged runner because Python on Windows can report different `st_ctime_ns` values from `lstat()` and `fstat()` for the same file. CPython documents this behavior in [issue #157671](https://github.com/python/cpython/issues/157671); its [Python 3.14 `os.stat_result` documentation](https://docs.python.org/3.14/library/os.html#os.stat_result.st_ctime_ns) deprecates Windows `st_ctime_ns`. The comparison now omits that field when comparing path and descriptor metadata, then still compares change time from two descriptor reads to catch an in-place change while reading.

The offline test also could not fit its old sequence into the approved 60-second outer timeout. On Windows, the ordinary CI configure step took 48 seconds and build took 37 seconds; `ppu_protocol_packaging_controls` took 42.93 seconds. The original offline self-test repeated a fresh configure/build and then ran both packaging and boundary controls in its nested CTest. The final harness splits that work into two serial CTests, each retaining the 60-second cap: `ppu_protocol_offline_controls` performs a `BUILD_TESTING=ON` configure under the rejecting shims and runs the named boundary self-test; `ppu_protocol_offline_build_controls` performs a `BUILD_TESTING=OFF` configure and builds `gabbaboy-runner` under the same shims. The boundary self-test now launches the real Python interpreter directly, so a timeout cannot kill only a Windows `cmd.exe` wrapper and leave its Python child running. The separate `ppu_protocol_packaging_controls` CTest remains required for archive/install assertions; the follow-up does not claim that package check runs under the offline shims. Existing 120-second configure and 300-second build subprocess bounds are unchanged.

That exact-head Linux job completed the full required CTest stream with 1,958 passed and 0 failed in 3,310.43 seconds, then reached its existing 60-minute job limit during the final DMG baseline check (run `47310847862`, job `144965550948`). Its preceding `Self-test the release gates` step took 192 seconds and does not depend on the native build. The unchanged check moved to the existing `linux-asan-ubsan` job, which completed in 184 seconds on this run and has a 45-minute cap. This retains the same check once per full CI run while freeing 192 seconds in the native Linux lane; all test, baseline, and artifact checks remain required.

The first relocation attempt on PR head `ed49913869a210496713dcc99eb7a4a985696e2a` failed in `linux-asan-ubsan` before its compile step (run `47326514245`, job `145019006293`): the workflow-policy check requires a configured CTest tree at `build/`, while that job initially configured only `build-asan/`. A configure-only tree let the next run advance farther, but its product-archive control then failed because it also installs the built `libgabbaboy_core.a` and the extra tree had not been compiled (run `47327760324`, job `145023291215`). The final adjustment runs the self-test after the sanitizer build and passes its configured `build-asan/` path through `GBB_WORKFLOW_POLICY_BUILD_DIR` to both policy checks. The full release-gate self-test passed locally with the explicit build path; hosted exact-head verification is still required.

After the split, reconfiguration and a four-worker selection of the PPU offline, boundary, packaging, admission, and CI-workflow controls passed 6/6 in 43.02 seconds. The test-enabled offline configure/boundary control passed in 14.94 seconds while running alone; the separate offline runner build passed in 0.81 seconds; packaging passed in 12.93 seconds; `workflow_policy_group_ci` passed in 14.31 seconds. The policy check confirms the build-only control stays out of the unbuilt planning lane. Python compilation and `git diff --check` passed. These local checks do not substitute for the protected Windows/macOS/Linux matrix. No renderer ROM was rerun.

## PR #160 Windows runner-identity correction

On exact PR head `07445970b4ae78b8fb3c3904eaa37c2687265aaf`, Windows completed all 1,821 registered tests but failed `ppu_owned_pixel_controls` and `ppu_owned_boundary_controls` (run `47328945375`, job `145027361727`). Both failed before observation assertions with `owned PPU runner changed or was truncated while being read`; the other 1,819 tests passed.

The false rejection came from comparing `after_fd.st_ctime_ns` with an earlier `fstat()` value after the verifier had read the executable. CPython 3.14's Windows `stat(path)` and `fstat(fd)` can give different `st_ctime_ns` meanings for the same file ([CPython issue #157671](https://github.com/python/cpython/issues/157671)); Windows can update `FILE_BASIC_INFORMATION.ChangeTime` after I/O ([Microsoft documentation](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/ns-wdm-_file_basic_information)). The verifier's read could therefore change the timestamp it treated as evidence of mutation.

The correction removes only that Windows change-time comparison. The guard still checks regular-file type, file identity, size, modification time, exact byte count, and digest; the before/after execution check still requires the runner's identity and digest to match. A simulated Windows metadata self-test now accepts change-time drift and rejects six causal mutations: descriptor ID, path ID, file type, size, modification time, and truncated read. It also confirms non-Windows change-time comparison remains active. This is a continuation of the existing Phase 25 validation-integration gate; it adds no plan, gap round, review round, CTest registration, ROM run, or operation/resource budget.

The direct-run checks detect persistent runner changes and bind each observed run to the same file identity and digest. They do not make a direct file read and launch atomic against a separate process that changes bytes and restores the content metadata during the observation. D-300's bounded direct-run contract remains in force; stronger Windows locking or snapshot semantics require a separate design and are not claimed here.

**Red/green evidence:** Before removing the timestamp equality, `ctest --test-dir build --output-on-failure --no-tests=error -R '^ppu_owned_pixel_controls$'` failed in 0.13 seconds with the simulated Windows change-time drift. After the correction, `ctest --test-dir build --output-on-failure --no-tests=error -R '^ppu_owned_(pixel|boundary)_controls$'` passed 2/2 in 0.25 seconds. Each CTest also ran the Windows-metadata positive case and six negative controls before its real pixel or boundary observations. `git diff --check` passed. The hosted matrix must still qualify the resulting exact commit; no PPU ROM was rerun.

## Superseded PR #160 consumer waiters

Before stopping the old-head CI/package runs, [25-PR160-PRECANCEL-07445970.json](25-PR160-PRECANCEL-07445970.json) captured exact head `07445970b4ae78b8fb3c3904eaa37c2687265aaf`, all three package-consumer job steps, and the two queued macOS producer jobs. The Linux and macOS installed-package consumers had only completed setup and checkout and were waiting for matching required CI; the player consumer was waiting to locate the exact package build. No package configure/build, smoke test, artifact download, or upload had started. The Windows failure means this head cannot satisfy the upstream requirement.

After preserving the snapshot, cancellation was submitted for old CI run `47328945375` and preview-package run `47328945425`. Both reached terminal `cancelled` status. The old CI's Windows job remained failed on the two runner-identity controls; its Linux and sanitizer jobs had already passed, and its queued macOS jobs were cancelled. All three package-consumer jobs were cancelled before product work began. These old-head outcomes do not qualify PR #160; all required checks must pass on the corrected head.

## PR #160 Windows binary-read follow-up

The next exact-head run, `47341271739` at `15a1c81d48b62172f360337872a71ea6ff7578ac`, again failed only `ppu_owned_pixel_controls` and `ppu_owned_boundary_controls` on Windows (tests 423 and 424); the other 1,819 of 1,821 tests passed. Both failures reached the post-read guard and reported `owned PPU runner changed or was truncated while being read`. The log does not expose which of the three predicates failed (byte count, descriptor identity, or path identity), so the Windows read-length cause is a source-backed hypothesis rather than a field-level observation.

The owned-runner path opens the PE file with `os.open()` and reads it through raw `os.read()`. The [Python 3.14 `os.open` documentation](https://docs.python.org/3.14/library/os.html#os.open) requires `O_BINARY` on Windows for binary reads. Without it, Windows text-mode translation can change the byte count or treat a control byte as end-of-file. The verifier now includes `O_BINARY` when available for both bounded runner reads and owned-runner reads, and the existing owned-control self-test checks the flag on Windows. The post-read failure now reports only three pass/fail booleans (length, descriptor identity, path identity) so a later failure can be isolated without publishing file paths or identifiers. The direct-run identity, size, mtime, digest, and before/after checks remain intact.

The local focused owned-runner CTests passed 2/2 after the change; Python source compilation and `git diff --check` passed. No PPU ROM was rerun. At this point, fresh hosted Windows validation was still required; the following section records its result.

The same exact-head CI run passed native Linux, native macOS, the CMake floor, the sanitizer build/release-gate check, and the macOS player package. Its ASan/UBSan inventory completed 1,869/1,869 tests with no failures in 4,399.16 seconds (73m19s), and the inventory verifier printed that all 1,869 ran with none skipped. The prior exact-head run took 4,337.18 seconds (72m17s) for the same inventory and completed successfully. This run reached the unchanged 75-minute cap at the same time the test-and-inventory shell step was finishing, so Actions marked the step/job cancelled despite those successful outputs; the cap was not increased. The required-native aggregate failed on the Windows result and cancelled sanitizer job. All three preview consumers then failed their exact-run wait because required CI had not succeeded; their product package checks did not run. These exact-head statuses are recorded in CI run `47341271739` and preview run `47341271518`; fixture reproduction run `47341271504` passed.

## PR #160 corrected Windows read and fresh protected CI result

The next exact head, `2b7140233c836b542aec0ced52d5c15850cc3dcd`, uses `O_BINARY` for the verifier's Windows runner reads. Its full Windows inventory passed 1,821/1,821 with none skipped in 4,106.77 seconds. Specifically, `ppu_owned_pixel_controls` passed in 0.49 seconds and `ppu_owned_boundary_controls` passed in 0.34 seconds. This hosted result confirms the corrected guard works; the prior generic error did not expose which predicate had failed. No PPU ROM was rerun.

On the same head, the ASan/UBSan inventory passed 1,869/1,869 with none skipped in 2,525.13 seconds, under its unchanged 75-minute cap. Native Linux and macOS, CMake floor, sanitizer build and acceptance jobs, macOS player package, required-native aggregate, and fixture reproduction all passed. Exact-head CI run `47356383937` and fixture run `47356383878` are green. Preview run `47356384564` completed successfully: Linux x64 installed-package smoke, macOS ARM64 installed-package smoke, and the macOS player consumer receipt check all passed. The exact PR head has every required protected context and GitHub reports a clean merge state; no package failure remains.
