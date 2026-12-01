---
status: resolved
trigger: "Owner authorized one recovery pass after the D-209 closeout PR failed its macOS player package job."
created: 2026-12-01
updated: 2026-12-01
symptoms:
  expected: "The one newly authorized recovery should make the exact PR candidate's protected required checks pass without changing SDL identity or package scope."
  actual: "The reviewed fix made the macOS SDL package job pass, but the one authorized follow-up matrix failed Windows CTest on the new downloader test and a separate planning-hygiene control."
  error: "On Windows, 16 downloader-test assertions failed because child processes returned exit 1 with empty stderr. planning_hygiene_controls again lacked pinned historical evidence."
  timeline: "The original run completed as 46716821838 on e23c7b1d13d909743c0bfd3f821775d8f623189e. The one follow-up run completed as 46728122571 on 4131e8daf45ca85986c9470d85ac96be3a0327d4."
  reproduction: "Run 46728122571, Windows job 142931795937: tests player_sdl_download and planning_hygiene_controls failed. The macOS player package and native macOS/Linux suites passed."
---

# Debug Session: D-209 Player Package Recovery

## Current Focus

- **hypothesis:** Confirmed local retry-policy gap: a proxy CONNECT 502 bypasses curl's default retry classification. Exact original hosted proxy behavior remains unproven. The new regression test also has a Windows-specific execution failure; its shell-level cause is not isolated.
- **test:** The single authorized follow-up matrix completed. The macOS player package, macOS/Linux native inventories, CMake floor, sanitizer checks, performance gate, and fixture reproduction passed. Windows failed `player_sdl_download` and `planning_hygiene_controls`; dependent preview checks failed because `required-native` failed.
- **expecting:** The SDL package recovery is verified on macOS. The PR is not mergeable because the Windows required inventory and dependent preview workflow failed.
- **next_action:** Owner decides whether to authorize a second bounded Windows recovery covering the downloader-test portability failure and the recurring Windows planning-hygiene failure, with one independent review and one new matrix. The existing one-matrix cap is exhausted.
- **bug_class:** Retry-policy omission under a transient proxy failure, followed by a Windows-only regression-test execution failure; the local macOS checks do not cover that shell portability issue.

reasoning_checkpoint:
  hypothesis: curl default retries do not classify CONNECT 502 as retryable; a transient proxy response therefore ends the download immediately.
  confirming_evidence:
    - Local curl 8.7.1 with actual --fail --retry 3 sends one CONNECT and exits 22 with http_connect=502.
    - Without --fail the same controlled proxy yields code 56 and http_connect=502, also without retry.
  falsification_test: A controlled CONNECT 502 retries automatically with the existing flags, or the fallback retries when http_connect is not 502.
  fix_rationale: Retry only independently observed CONNECT 502 with exit 22 or 56, retaining default origin retries and the unchanged digest gate.
  blind_spots: CI lacks captured proxy status and curl version; its exact code-56 origin is unproven. No live download or package build is authorized here.
  candidate_causes:
    - environment: transient proxy CONNECT 502 bypasses curl retry classification (reproduced).
    - code/config: default --retry 3 does not cover the reproduced CONNECT failure.
    - data: incorrect SDL pin (excluded as the observed failure precedes digest validation).
  and_gate: yes; transient network failure and a missing retry classification jointly cause immediate failure. Exact hosted origin remains unknown.


## Evidence

- timestamp: 2026-12-01 — The PR job log is available through the completed job endpoint although its parent CI run is still active. Fixture admission passed; `bash tests/scripts/verify-phase3-player.sh --build-package` then emitted `curl: (56) The requested URL returned error: 502` and exited 56.
- timestamp: 2026-12-01 — The script pins SDL 3.4.18 at SHA-256 `9c75cf16330322c217dedd2e0609f1124f1b54b8633e763467b4684d0f4334a3`, downloads from the SDL GitHub release URL, and passes `--retry 3` to curl. No SDL build or package verification ran in the failed job.
- timestamp: 2026-12-01 — Original run 46716821838 completed with failure. Native macOS, Linux, CMake 3.25.3, performance, and sanitizer jobs passed. `macos-player-package` failed on the reported curl 56 / HTTP 502 download. `native-windows-x64` separately failed `planning_hygiene_controls`: its D-200 spaced-key control was not accepted and pinned Phase 22 history was unavailable. The Windows failure is outside the SDL retry files and needs separate diagnosis if it recurs. No other job failed.

- timestamp: 2026-12-01 — Local Apple curl 8.7.1 controlled loopback CONNECT proxy returned HTTP 502. Existing flags produced code 22, http_connect=502, http_code=000, one attempt; omitting --fail produced code 56. This proves a retry-policy gap but does not prove the hosted failure used CONNECT. Current upstream cf-h1-proxy.c differs again, so exit code alone is insufficient (https://raw.githubusercontent.com/curl/curl/curl-8_7_1/lib/cf-h1-proxy.c). No debug KB or project skills directory exists; agent-skills query returned empty.

- timestamp: 2026-12-01 — Production helper now retains curl default --retry 3 but adds at most three retries only for exit 22/56 together with http_connect=502. Each curl invocation has connect timeout 30 seconds, transfer timeout 120 seconds, and retry-start window 120 seconds. Combined policy is finite (at most four outer invocations and four transfers per invocation); origin HTTP failures do not acquire an outer retry budget. SDL version, URL construction and digest remain unchanged.
- timestamp: 2026-12-01 — `python3 -I tests/scripts/test_player_sdl_download.py` passed twice (six test methods). Real loopback proxy: existing command makes one CONNECT; helper makes exactly four on persistent 502. Real loopback origin HTTP502: exactly four built-in attempts, no outer retries. Controlled transport cases recover after zero/one/three failures for both relevant exits, exhaust at four attempts, reject generic receive errors/other CONNECT statuses/certificate errors, remove partial bytes, and reject digest mismatch without publication.
- timestamp: 2026-12-01 — Negative control changes only retry status 502 to 999: same transient proxy scenario returns code56 after one attempt rather than recovering. Restored helper succeeds; real original-command baseline independently reconfirms missing retry. Stryker unavailable/unconfigured for Bash; explicit retry-site negative control used instead.
- timestamp: 2026-12-01 — `bash -n tests/scripts/verify-phase3-player.sh` and `git diff --check` pass. Isolated CMake harness configured actual CTest registration, and `ctest -N -R ^player_sdl_download$` lists exactly one test. Registered invocation reads production script from immutable --rev; full registered execution awaits reviewed candidate commit and is not claimed passed.
- timestamp: 2026-12-01 — Test HTTP servers shut down and joined; context-managed sockets and per-test temporary directories removed. Isolated CTest harness removed. No SDL download, player/package build, live request, hosted check mutation, project commit, or archive occurred. Existing active CI remains outside this recovery verification claim.

- timestamp: 2026-12-01 — Fresh independent reviewer read the four-file candidate and adjacent package/inventory contracts. No blocking findings: CONNECT status plus exit code gates fallback; four outer attempts and curl time bounds are finite; failed bytes are removed; pin/digest gate remains; origin/nonproxy errors stay terminal. Registration uses configure-time immutable GBB_STATE_SOURCE_REV and the checker reads production function via git show. Fresh direct six-method test execution passed, Bash syntax and diff whitespace checks passed. No candidate code edits were made during review.

- timestamp: 2026-12-01 — Independent reviewer committed only the four scoped candidate code files at 93d1be95acd5042ca16b9b5f839f4e596c2cb43e. Actual committed add_test/set_tests_properties block was extracted verbatim into isolated CMake NONE-language harness. Command: `ctest --test-dir /private/tmp/gbb-d209-independent-kr0afiq8/build --no-tests=error --output-on-failure -V -R ^player_sdl_download$`. CTest showed Python -I checker --rev 93d1be95acd5042ca16b9b5f839f4e596c2cb43e, timeout 60; six methods OK, registered test Passed, 100% tests passed, 8.40 seconds. No main/player/package build, SDL download, live network request or CI mutation occurred.
- timestamp: 2026-12-01 — Review CTest process exited; tests shut down/joined loopback server and removed context-managed per-test directories. Retained result in this debug artifact; isolated harness/log directory and temporary directory locator removed and absence verified. Candidate code tree is clean; debug file remains untracked/pending parent bookkeeping.
- timestamp: 2026-12-01 — Parent accepted the completed local investigation, independent clean review, and immutable candidate CTest result and directed archival without another human checkpoint or any review/test rerun. Local resolution does not establish the original hosted failure's exact mechanism or a protected remote/end-to-end pass. The parent owns the pending protected matrix handoff and final document commit.
- timestamp: 2026-12-01 — Owner authorized one new protected PR matrix after the original run completed. The candidate fix and independent review are ready; the original run's Windows planning-hygiene failure is recorded as an unrelated risk. The authorized follow-up is the only new matrix in this recovery pass.
- timestamp: 2026-12-01 — The one follow-up PR matrix completed at head 4131e8daf45ca85986c9470d85ac96be3a0327d4. `macos-player-package` passed in 6m44s; native macOS passed in 48m57s; native Linux passed in 59m39s; CMake 3.25.3, both sanitizer shards, performance, fixture reproduction, and player gate passed. `native-windows-x64` failed two tests: `player_sdl_download` (16 assertions across the six methods; child processes returned 1 with empty stderr) and `planning_hygiene_controls` (D-200 spaced-key control plus missing pinned historical evidence). The original Windows planning-hygiene failure therefore recurred, and the new downloader test is not portable to that runner as currently written.
- timestamp: 2026-12-01 — `preview-package-smoke` and its platform children failed after `wait-exact-head-ci.py` observed `required-native` failure at the same SHA. These are dependent failures; the exact SDL package-build job itself passed.
- timestamp: 2026-12-01 — The remote PR branch remains at 4131e8daf45ca85986c9470d85ac96be3a0327d4 with `mergeStateStatus=BLOCKED`. The one authorized matrix is exhausted. No further code change, review, push, matrix, or merge was performed.

## Eliminated

- hypothesis: D-209 fixture admission rejected the repository before player configuration.
  evidence: The job's fixture-admission step passed with the expected repository inventory.
- hypothesis: SDL source digest or version verification failed after download.
  evidence: The download command exited on HTTP 502 before hash verification or compilation.

## Resolution

root_cause: Confirmed environmental CONNECT502 trigger plus code/config retry-classification omission; curl default HTTP retry logic does not retry the controlled proxy failure. Hosted curl56/502 is compatible with a network failure but its exact proxy/origin mechanism is unproven.
fix: Add bounded fallback exclusively for CONNECT502 and exit22/56, retaining origin retries, pin and digest verification; remove failed partial downloads before retry and on terminal/hash failure.
oracle_type: specified (proxy-specific retry admission, bounded attempts, unchanged cryptographic publication gate).
files_changed:
  - tests/scripts/verify-phase3-player.sh
  - tests/scripts/test_player_sdl_download.py
  - tests/CMakeLists.txt
  - tests/expected-tests.txt
verification:
  target_test: pass (controlled proxy/transport recovery and refusal)
  mutation_check: skipped (Stryker absent/unconfigured for Bash; targeted status mutant is killed)
  no_op_deletion: pass (adds retry handling; retains digest and publication gate)
  adjacent_tests: pass (real origin502 preserves default retries; digest failure refuses publication; unrelated errors stay terminal; Bash syntax and diff checks pass)
  revert_and_reconfirm: pass (real original-command control fails after one CONNECT; retry-status mutant fails; restored implementation recovers)
  guardrail_verdict: accepted for scoped local behavior after clean independent review and passing immutable candidate CTest; protected remote checks remain pending
candidate_commit: 93d1be95acd5042ca16b9b5f839f4e596c2cb43e
independent_review: clean; no blocking findings and no review edits
registered_ctest: pass; exact registration extracted from candidate tests/CMakeLists.txt into isolated NONE-language CMake harness, source pinned with --rev 93d1be95acd5042ca16b9b5f839f4e596c2cb43e
resolution_scope: Implemented and independently reviewed the bounded retry correction; one protected matrix confirmed macOS packaging but exposed Windows test-lane blockers. Hosted proxy attribution and green end-to-end verification remain unproven.
protected_remote_matrix: complete with failure; the SDL package job passed, but Windows required-native failed the downloader regression and planning-hygiene control; dependent preview checks failed because required-native failed.
pending: Owner decision on a second bounded Windows recovery, independent review, and one new matrix. No merge or milestone completion is claimed.

## Prevention

- **Environment branch:** A controlled proxy CONNECT 502 makes the existing curl invocation terminate without its default retries. The hosted log records code 56/502 but lacks proxy status and curl version, so the local reproduction must not be promoted to an exact hosted diagnosis.
- **Code/config branch:** The download policy relied on curl's default retry classification. The bounded fallback now admits only observed CONNECT 502 with exit 22/56; other failures retain their existing treatment, and the unchanged digest gate still controls publication. Both the environmental trigger and missing retry classification are needed for the reproduced immediate failure.
- **Why not caught:** No dedicated automated gate existed for the proxy CONNECT retry-classification gap; ordinary package success did not exercise this failure path.
- **Recurrence guard:** `tests/scripts/test_player_sdl_download.py`, registered as `player_sdl_download` in `tests/CMakeLists.txt` and `tests/expected-tests.txt`, covers bounded recovery/exhaustion, unrelated-error refusal, partial-download cleanup, and digest refusal. Its immutable candidate execution and retry-site negative control are recorded above; they were not rerun during archival.
- **Ownership:** The parent workflow has completed the authorized recovery pass and recorded the blockers. No further matrix, code change, or merge is authorized by this pass.
