---
phase: 28-continuation-performance-and-scope-qualification
reviewed: 2026-12-07T06:28:34Z
depth: standard
files_reviewed: 10
files_reviewed_list:
  - .github/scripts/verify-workflow-policy.py
  - .github/workflows/ci.yml
  - tests/data/ppu-cost-workload.json
  - tests/data/state-forks.json
  - tests/scripts/run-ppu-qualification.py
  - tests/scripts/verify-ppu-cost.py
  - tests/scripts/verify-ppu-fixtures.py
  - tests/scripts/verify-ppu-qualification.py
  - tests/scripts/verify-state-forks.py
  - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md
findings:
  critical: 2
  warning: 0
  info: 0
  total: 2
  necessity: 0
status: issues_found
---

# Phase 28: Code Review Report

**Reviewed:** 2026-12-07
**Depth:** standard
**Files Reviewed:** 10
**Status:** issues_found

## Summary

Reviewed the Phase 28 source diff from the frozen failure base through the exact candidate head, including the workflow policy, native failure-diagnostics path, PPU qualification/report contract, and committed evidence. The evaluation-scope resolver was degraded (`no-task-commits-since`); its supplied source list was reviewed, along with the explicitly requested evidence report. Two blocking findings remain: diagnostic extraction does not bind all embedded manifest identity/outcome fields to authenticated GitHub readbacks, and the fetch-child output cap is enforced only after full output has been buffered. I also checked the CTest TAG path: the native job's only dashboard-mode invocation is its single full-suite `ctest -T Test`; earlier listed CTest calls do not use dashboard mode. A stale TAG was not established as a finding. No necessity finding was established. This was a read-only review; no tests or diagnostics were run.

## Critical Issues

### CR-01: Failure diagnostics manifest is not fully bound to the authenticated run

**Severity:** BLOCKER
**File:** `/Users/jon/projects/gabbaboy/tests/scripts/run-ppu-qualification.py:1289-1310`
**Issue:** Extraction validates the GitHub run and artifact, then discards the returned run identity at line 1291. It validates the embedded manifest with `expected_outcomes=manifest.get("outcomes")`, which only compares the manifest to itself. Later it compares the required-inventory and full-CTest gate outcomes, but never compares the manifest's `run_id`, `repository_id`, and `attempt` to the authenticated API identity, and never checks `installed_inventory` against the authenticated `Capture installed CTest inventory for Phase 28` step. A failure artifact for the correct run can therefore be accepted with misbound run metadata or an inaccurate inventory-capture outcome, weakening the promised provenance of retained diagnostics.
**Fix:** Keep the identity returned by `validate_native_diagnostics_workflow` and pass its run ID, repository ID, and attempt as expected values to manifest validation; require strict integer types (excluding booleans). Derive all three outcomes from the authenticated native job step conclusions and compare the complete outcomes mapping before decrypting or retaining the originals.

### CR-02: Fetch-child output limit is checked after unbounded buffering

**Severity:** BLOCKER
**File:** `/Users/jon/projects/gabbaboy/tests/scripts/verify-state-forks.py:761-789`
**Issue:** `subprocess.run(..., stdout=PIPE, stderr=PIPE)` buffers both child streams completely in memory. The 32 KiB checks in `decode_fetch_child_output` happen only after the subprocess exits, and timeout exceptions can also retain accumulated output. A faulty or runaway child can consume the runner's memory before the advertised output bound is applied; the optional diagnostic-retention path also writes the buffered streams before the check.
**Fix:** Drain stdout and stderr concurrently with bounded buffers, stop and reap the child when either stream exceeds its limit, and retain only the permitted bounded bytes plus counts/digests. Apply the same cap before writing optional diagnostics.

---

_Reviewed: 2026-12-07_
_Reviewer: the agent (gsd-code-reviewer)_
_Depth: standard_

## D-314 remediation disposition

The two original blockers were addressed within the accepted fix round. CR-01 now binds manifest identity and all three outcomes to authenticated workflow readbacks, including the installed-inventory attestation and the direct CTest conclusion when it is skipped or cancelled. A mismatched authenticated outcome is rejected before decryption or retention. CR-02 now drains child streams concurrently, retains bounded bytes/counts/digests, stops and reaps on overflow, and caps optional diagnostic writes. The original findings above remain the sole review record; no second review was run.

Focused evidence: source fixes are in `8ce5a7e2` and `f7d76df2`; the skipped/cancelled mapping and mismatch control are in `2f634a2e`. The exact 38-test Task 2 slice passed 37/38; its sole failure was the subsequently corrected undefined `require()` helper in `state_fetch_omission_controls`. The bounded retest of `state_fetch_omission_controls` plus required `state_fetch_forks` passed 2/2. Final collector self-test passed 22/22; workflow policy passed 112 negative and 1 positive control. The final source-bound report at `b506d928` passes its immutable contract and self-test with 60 source paths and digest `0b6670ab06f0da25dcd957e9c2cb1ff930143b45d9a29371acb7080a58dc8d09`.

D-313 remains the no-change disposition for the omission invariant: its same-context run passed, but the historical rejection cause remains unknown. No acceptance or invariant change was made. The root gate audit accepted the scoped fixes and activated the existing single D-310 qualification attempt; the attempt has not yet been dispatched in this disposition.
