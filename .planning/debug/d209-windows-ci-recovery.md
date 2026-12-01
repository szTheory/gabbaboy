---
status: verifying
trigger: "Owner authorized one additional bounded Windows recovery for both failures in the single D-209 follow-up PR matrix, with one independent review and one new matrix."
created: 2026-12-01
updated: 2026-12-01
symptoms:
  expected: "The exact PR candidate passes the Windows required test inventory, including player_sdl_download and planning_hygiene_controls, and the dependent required checks pass."
  actual: "The Windows required inventory failed both player_sdl_download and planning_hygiene_controls. Native macOS/Linux and the SDL package job passed; dependent preview jobs failed after required-native failed."
  error: "player_sdl_download ran six methods with 16 failed assertions; subprocesses returned 1 with empty stderr. planning_hygiene_controls failed its D-200 spaced-key positive control and reported pinned Phase 22 evidence/history unavailable."
  timeline: "Observed in the one owner-authorized follow-up matrix on 2026-12-01, CI run 46728122571, head 4131e8daf45ca85986c9470d85ac96be3a0327d4."
  reproduction: "Windows job 142931795937; see the completed run's CTest failure output. The exact-host SDL package job passed on the same head."
scope:
  allowed: "Diagnose and fix both Windows failures, run focused local checks, obtain one independent review, and start exactly one new protected PR matrix."
  stop_after: "If the single new matrix fails, stop without another code round, review, push, or matrix until the owner authorizes more work."
---

# Debug Session: D-209 Windows CI Recovery

## Current Focus

- **hypothesis:** Confirmed tool-input byte-format defects: Windows CRLF breaks Git alternates and generated Bash source; native backslash archive arguments conflict with the POSIX stub. Bare Windows `bash` selection is also unconstrained and has the repository's known WSL failure pattern; the failed current run did not preserve shell identity.
- **test:** Scoped fixes and local positive/negative controls are complete. The single independent review passed with no findings; the parent may commit and push the candidate once for the authorized PR matrix.
- **expecting:** The corrected test harnesses exercise unchanged production SDL behavior and immutable planning provenance on all required hosts; current evidence establishes local behavior and platform-format controls, not a Windows-host pass.
- **next_action:** Parent commits the reviewed candidate and starts the single authorized PR matrix. If it fails, stop without another code round, review, push, or matrix until the owner authorizes more work.
- **bug_class:** Deterministic cross-platform harness defects (Bohrbug); target Windows reproduction is only available through the bounded matrix owned by the parent.
- **candidate_causes:** code — bare shell lookup, native path serialization and generated CRLF; environment — Windows WSL launcher precedence or missing Git history; data — malformed historical snapshots.
- **known_pattern_candidate:** GB-CI-014 — native Python can select WSL despite a Git Bash parent shell.

reasoning_checkpoint:
  hypothesis: "Native Windows text/path defaults break POSIX/Git fixture inputs; downloader additionally resolves bare bash rather than the Git installation's bundled shell."
  confirming_evidence:
    - "Real Git resolves the source HEAD through an LF alternates file and fails through the identical path plus CRLF. Both fixture writers currently use default-newline write_text."
    - "Real Bash exits 1 at set -euo pipefail in an otherwise valid CRLF script, before executing its body. Downloader writes generated shell source with default-newline write_text."
    - "Downloader passes native backslash paths, but its fake curl locates its call log with the POSIX slash-only ${SDL_ARCHIVE%/*} operation."
    - "Downloader uses bare bash; retained logs show exit 1, empty stderr and zero fake curl calls. Repository lesson GB-CI-014 previously observed WSL under this exact selection pattern. Current shell identity is unavailable."
  falsification_test: "LF alternates failing to resolve the same known source commit would refute the newline diagnosis. Bundled-Bash/LF/slash-path controls still failing before curl would refute harness sufficiency; the final Windows matrix remains necessary."
  fix_rationale: "Serialize tool inputs in their required formats, use the recognized Git installation's Bash on Windows, and expose child stdout/executable diagnostics. Leave production SDL policy and immutable provenance validation unchanged."
  blind_spots: "No local native Windows executor; WSL selection on the failed current run is inference. The parent owns the only authorized Windows matrix."
  candidate_causes:
    - "code: default-newline writes, native path serialization, bare shell lookup"
    - "environment: WSL versus Git Bash precedence; missing source Git history"
    - "data: malformed pinned history/report snapshots"
  and_gate: "yes for downloader compatibility: usable bundled shell, LF source, and slash-delimited archive paths are all required; alternates CRLF alone reproduces historical-object loss. These are two independent failing harnesses, not one product fault."

## Evidence

- timestamp: 2026-12-01 — Resume inspection found no debug knowledge base or project-defined skills and no configured agent skills. Installed runtime proved `@opengsd/gsd-core` identity. Optional SBFL skipped: no per-test coverage spectrum for these Python harnesses.
- timestamp: 2026-12-01 — Downloader invokes bare `bash`, writes generated shell source with platform-default newlines, passes native `str(Path)` arguments, and includes only stderr in return-code assertion diagnostics. GB-CI-014 records the same bare-shell Windows failure mechanism. Retained current-run logs do not expose the selected executable or stdout; WSL is an inference, not a directly observed current-host fact.
- timestamp: 2026-12-01 — Both alternate-object fixtures convert `git rev-parse --git-path objects` output through native `Path` then serialize with `str`, rather than preserve Git's own absolute path spelling. The source objects are checked before creating the fixture in reconciliation; the reported failure occurs when reading through fixture alternates.
- timestamp: 2026-12-01 — Minimal real-Git experiment: source HEAD is readable as `commit` through source object path + LF, but adding CR before LF produces `object directory ... does not exist; check .git/objects/info/alternates` and no commit. Temporary fixture cleaned. This establishes default Windows text translation as a causal defect; native backslash rewriting is unnecessary and will also be avoided.
- timestamp: 2026-12-01 — Minimal real-Bash experiment: CRLF `set -euo pipefail` exits 1 with invalid-option stderr before reaching the script body. Temporary script cleaned. This is a second deterministic downloader compatibility defect, distinct from the inferred current-run shell choice.
- timestamp: 2026-12-01 — Unmodified downloader's six existing methods pass locally (macOS). This does not establish Windows compatibility. No network release host was contacted; real curl control used only loopback.
- timestamp: 2026-12-01 — New regression controls failed before correction: the unchanged alternates-writing logic rewrote Git path bytes; the downloader with simulated Windows text output exited 1 at `set -euo pipefail`. After correction, both pass. Source historical-object preflight and all original report/handoff mutation controls remain present.
- timestamp: 2026-12-01 — `python3 -I tests/scripts/verify-planning-hygiene.py --self-test --rev 4131e8daf45ca85986c9470d85ac96be3a0327d4 --repo .` exited 0: `planning-hygiene self-test pass controls=641`. The failed matrix's immutable candidate remains the source input; no provenance substitute was introduced.
- timestamp: 2026-12-01 — `python3 -I tests/scripts/test_player_sdl_download.py` exited 0: all 12 methods passed, including the original curl transport/proxy controls, digest refusal, exhaustion/unrelated-error refusal, production pin check and missing-retry negative control. Added controls exercise five supported Git installation layouts, fail-closed missing bundled shell, POSIX lookup preservation, Windows slash/space arguments, selected-child diagnostics and LF source under Windows text translation.
- timestamp: 2026-12-01 — Controlled in-memory mutants at bare-shell selection, native shell path serialization, native script newline writing and native alternates newline writing were each rejected by their new controls. Restoring HEAD's exact original `run_download` method failed the selected-shell/newline controls; reapplying current source passed. No on-disk source changes or unrelated edits were stashed/reverted for this experiment.
- timestamp: 2026-12-01 — Diff inspection confirms only the two Python harness/checker files changed; production `verify-phase3-player.sh`, SDL pin/URL/digest, curl bounds/error gating, partial cleanup and publication assertions are unchanged. Existing missing-historical-object refusal remains intact. `git diff --check` exited 0.
- timestamp: 2026-12-01 — Cleanup: both task-owned asynchronous test commands returned exit 0; their sessions are complete. Downloader's loopback server shutdown/thread join and TemporaryDirectory cleanup ran. Explicit task-specific scratch-prefix inventory is empty. A supplementary system-wide `ps` inventory was denied by the sandbox; no process-list escalation or shared-resource cleanup was attempted. No persistent service, container, build tree, cache, or retained scratch resource was created.

## Eliminated

- hypothesis: "The SDL production retry policy needs another change."
  evidence: "All original transport/stub controls pass with unchanged production source; deterministic failures are at harness shell/byte/path boundaries before or around those controls. No causal evidence supports another retry-policy change."
- hypothesis: "The local immutable source history is absent or malformed."
  evidence: "The same HEAD is readable through LF alternates and unreadable through CRLF; the complete immutable report/handoff self-test passes with unchanged historical pins. No current-host missing-history waiver was added."

## Resolution

root_cause:
  - "planning_hygiene_controls: both fixture alternates files used Windows-default CRLF text output; Git interprets the CR as part of the object-store path. Native Path round-tripping additionally rewrote Git's path spelling."
  - "player_sdl_download: generated Bash scripts used Windows-default CRLF and native backslash paths although the stub uses slash-only POSIX expansion; bare bash can select WSL independently of the job's Git Bash parent. Current-run WSL identity remains unobserved."
fix:
  - "Use one shared fixture writer that obtains Git's absolute object-path bytes and writes exactly an LF terminator at both alternates sites."
  - "Write generated Bash source as UTF-8 bytes, pass slash-form paths, explicitly select bundled Bash from the recognized Git-for-Windows installation, and include selected shell/exit/stdout/stderr in assertion diagnostics."
oracle_type: specified
files_changed:
  - tests/scripts/test_player_sdl_download.py
  - tests/scripts/verify-planning-hygiene.py
verification:
  target_test:
    result: pass
    scope: "Focused local Python checks and deterministic Windows-format controls; target Windows CI pending parent."
  mutation_check:
    result: skipped
    reason_if_skipped: "Stryker is not configured for these Python checks. Supplemental manual seeded mutants were all rejected."
  no_op_deletion:
    result: pass
    deletion_justified_by_rca: true
    detail: "Removed duplicate native-text alternates writers in favor of shared byte-preserving writer; no behavior/provenance assertions removed or weakened."
  adjacent_tests:
    result: pass
    suites_run:
      - "Complete planning-hygiene self-test: original parser/report/handoff negative controls retained"
      - "Complete downloader unit/real-loopback curl suite"
  revert_and_reconfirm:
    result: pass
    bug_returned_on_revert: true
    fixed_on_reapply: true
    method: "Exact original downloader method restored in isolated in-memory module; native newline alternates writer and path writer tested before/after. Working-tree files remained untouched by reversion experiment."
  guardrail_verdict: accepted
  pending: "The independent review is clean; the single authorized protected PR matrix is owned by the parent. No native Windows pass is claimed until it completes."
handoff: "Scoped fixes are reviewed and locally validated; parent owns the one commit/push and single PR matrix. No merge or native Windows pass is claimed."

- timestamp: 2026-12-01 — The Windows log reports 16 failing downloader assertions across the six test methods; each affected child process returns exit 1 with empty stderr. `test_production_call_keeps_pin_and_uses_helper` passed.
- timestamp: 2026-12-01 — The same Windows run reports `planning_hygiene_controls` failure: the D-200 checker did not causally accept a spaced duplicate root key, and the pinned implementation/Phase 22 evidence revisions were unavailable.
- timestamp: 2026-12-01 — macOS native CTest passed on the exact PR head, including the downloader test; Linux native CTest passed. The standalone `macos-player-package` job passed download, build, tests, package creation and artifact retention.
- timestamp: 2026-12-01 — `preview-package-smoke` platform failures are downstream of `wait-exact-head-ci.py` rejecting the failed required-native result; they are not independent product-build failures.

## Constraints

- Keep the pinned SDL version, URL and digest unchanged.
- Preserve curl retry bounds, error gating, partial-file cleanup and digest publication checks.
- Preserve the Windows planning-hygiene check's intended positive and negative controls; do not suppress missing historical provenance.
- Prefer standard-library and shell-native solutions; do not add dependencies.
- The owner authorized one independent review and one new PR matrix for this recovery. Do not exceed that cap.
