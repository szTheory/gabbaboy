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
d316_candidate_review:
  reviewed: 2026-12-07T17:05:14Z
  depth: standard
  candidate: 0580eac86ccc77f08433e01f6af9de17c0aba0f2
  base: 16956a6e62f4c4481e20e348b3207a285190190c
  files_reviewed: 5
  files_reviewed_list:
    - .github/scripts/verify-workflow-policy.py
    - .github/workflows/ci.yml
    - .github/workflows/phase28-observability-preflight.yml
    - tests/scripts/verify-ppu-qualification.py
    - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md
  findings:
    critical: 2
    warning: 0
    info: 0
    total: 2
  status: issues_found
d316_followup_review:
  reviewed: 2026-12-07T17:20:10Z
  candidate: 2dd070f6d81f722667b31dde88f09599b5f33df6
  base: 0580eac86ccc77f08433e01f6af9de17c0aba0f2
  files_reviewed: 2
  files_reviewed_list:
    - tests/scripts/verify-ppu-qualification.py
    - .planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md
  findings:
    critical: 0
    warning: 0
    info: 0
    total: 0
  status: clean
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
**File:** `/home/user/projects/gabbaboy/tests/scripts/run-ppu-qualification.py:1289-1310`
**Issue:** Extraction validates the GitHub run and artifact, then discards the returned run identity at line 1291. It validates the embedded manifest with `expected_outcomes=manifest.get("outcomes")`, which only compares the manifest to itself. Later it compares the required-inventory and full-CTest gate outcomes, but never compares the manifest's `run_id`, `repository_id`, and `attempt` to the authenticated API identity, and never checks `installed_inventory` against the authenticated `Capture installed CTest inventory for Phase 28` step. A failure artifact for the correct run can therefore be accepted with misbound run metadata or an inaccurate inventory-capture outcome, weakening the promised provenance of retained diagnostics.
**Fix:** Keep the identity returned by `validate_native_diagnostics_workflow` and pass its run ID, repository ID, and attempt as expected values to manifest validation; require strict integer types (excluding booleans). Derive all three outcomes from the authenticated native job step conclusions and compare the complete outcomes mapping before decrypting or retaining the originals.

### CR-02: Fetch-child output limit is checked after unbounded buffering

**Severity:** BLOCKER
**File:** `/home/user/projects/gabbaboy/tests/scripts/verify-state-forks.py:761-789`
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

## D-316 Candidate Review — 0580eac86ccc77f08433e01f6af9de17c0aba0f2

**Reviewed:** 2026-12-07T17:05:14Z
**Base:** `16956a6e62f4c4481e20e348b3207a285190190c`
**Files Reviewed:** 5
**Status:** issues_found

Reviewed the exact D-316 candidate commit against its specified parent. The preflight cannot accept a legitimate GitHub run because its run-path comparisons discard GitHub's `@ref` suffix. The one-use evidence guard is also not atomic, so concurrent invocations can leave both pass and failure terminal records while one process returns success. No tests were run and no implementation files were changed during review.

### Critical Issues

#### CR-03: Workflow-run path comparison rejects GitHub's documented `@ref` form

**Severity:** BLOCKER
**File:** `tests/scripts/verify-ppu-qualification.py:1046-1053, 1209-1211, 1224-1227`

**Issue:** The run-list filter and subsequent run/attempt validator require `path == .github/workflows/phase28-observability-preflight.yml`. GitHub's workflow-runs API represents this field with the workflow ref appended (for example, `.github/workflows/build.yml@main` in the [official response example](https://docs.github.com/en/rest/actions/workflow-runs)). Therefore an otherwise successful run for the dedicated branch is filtered out at line 1209; if only that filter were adjusted, lines 1046-1053 would still reject the run and attempt. `check_preflight` writes a terminal failure and the approved qualification push is blocked on every valid run.

**Fix:** Parse the API run path into workflow filename and ref, and require the exact expected workflow plus the dedicated branch's API ref representation. Keep the workflow-definition endpoint check against its bare filename. Apply the same helper to the run list, run, and attempt records, and make the fixtures use the actual API shape.

```python
def is_preflight_run_path(value: object) -> bool:
    if not isinstance(value, str):
        return False
    workflow_path, sep, ref = value.rpartition("@")
    return sep == "@" and workflow_path == PREFLIGHT_WORKFLOW and ref in {
        PREFLIGHT_BRANCH, PREFLIGHT_REF,
    }
```

#### CR-04: Concurrent readbacks can produce conflicting terminal outcomes

**Severity:** BLOCKER
**File:** `tests/scripts/verify-ppu-qualification.py:1165-1181, 1276-1292`

**Issue:** The receipt/terminal check and the directory scan are separate, non-exclusive operations. If two invocations start before either writes evidence, both pass the one-use guard and perform the authenticated readback. One can write `terminal.json` after a transient API/readback failure while the other later writes `preflight-receipt.json` and returns success; the success path never checks whether a terminal record appeared meanwhile. The directory can then contain both outcomes, and a passing process can authorize qualification despite the other invocation having failed. This violates D-316's single-attempt, fail-stop condition.

**Fix:** Atomically claim the preflight before the first API request with exclusive creation (`O_CREAT | O_EXCL`). Refuse a second process without changing the first process's evidence, and let only the claimant write either the receipt or the terminal failure record. Keep the claim as a spent marker so interrupted attempts cannot silently restart.

```python
claim_fd = os.open(claim_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
with os.fdopen(claim_fd, "w", encoding="utf-8") as claim:
    json.dump({"qualification_revision": rev}, claim)
    claim.write("\n")
```

## D-316 Exact-Head Follow-up — 2dd070f6d81f722667b31dde88f09599b5f33df6

**Reviewed:** 2026-12-07T17:20:10Z
**Base:** `0580eac86ccc77f08433e01f6af9de17c0aba0f2`
**Checked files:** `tests/scripts/verify-ppu-qualification.py`, `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md`
**Verdict:** CR-03 and CR-04 are resolved; no new blocker was found in this changed slice.

CR-03 is resolved: the path matcher accepts only the exact workflow filename with the dedicated branch suffix or its full `refs/heads/` form, and it is applied to the run listing, run record, and attempt record. The workflow-definition endpoint still checks the bare workflow filename, and the run record must match the listing's path exactly.

CR-04 is resolved for concurrent invocations: the `O_CREAT | O_EXCL` claim is created and fsynced before the first API request. A competing invocation cannot claim or write terminal evidence; only the claimant writes the receipt or failure terminal.

The refreshed evidence binding names the candidate verifier blob `f1b6f4bf4481d2cbaa462d2d46156bca5e160f08`. I checked that all 61 declared source blob identities match the exact candidate commit and that their canonical digest equals the report's `d4a97e699cb9fc2c9d72a71a8779bc1397ab7cd9089f24b0ea38dda8dd7ddf7d` value. No tests were run.

## D-317 Candidate Review — working tree based on `5f14afec8a6f60f6777f51cb8a6cb11d8424e265`

**Reviewed:** 2026-12-07T18:40:16Z
**Depth:** standard
**Files reviewed:** 5
**Working-tree state:** The five scoped source/configuration files were modified and unstaged against the recorded base. `.planning/config.json` was also modified in the worktree but was unrelated and excluded from this review.
**Findings:** 0 blocker, 0 warning, 0 info, 0 necessity
**Verdict:** clean

Reviewed only the current D-317 diff in these files:

- `.github/scripts/verify-workflow-policy.py`
- `.github/workflows/ci.yml`
- `tests/cmake/ci-lanes.cmake`
- `tests/expected-tests.txt`
- `tests/scripts/verify-ppu-qualification.py`

The bare-path matcher is exact and is used by the preflight run-list filter, preflight run/attempt validation, and hosted qualification validation. Each caller still independently checks the expected workflow identity and path, run and attempt, event, branch, SHA, jobs/checks, logs, artifacts, and records. The parser rejects a plain scalar with a colon-space ambiguity while preserving quoted values and block scalars. Its positive and malformed-colon controls are registered as a separate CTest and expected-inventory entry. The CI step name is quoted without changing its value. No finding was established in the scoped diff.

_Reviewed: 2026-12-07T18:40:16Z_
_Reviewer: the agent (gsd-code-reviewer)_
_Depth: standard_

## D-317 Follow-up Review — source-bound report refresh

**Reviewed:** 2026-12-07T18:43:40Z
**Depth:** standard
**Files reviewed:** 6
**Base:** `5f14afec8a6f60f6777f51cb8a6cb11d8424e265`
**Working-tree state:** The same five D-317 source/configuration files remain modified with the same diff as the initial D-317 review. `28-EVIDENCE.md` is refreshed; `.planning/config.json` remains an unrelated local modification and is excluded.
**Findings:** 0 blocker, 0 warning, 0 info, 0 necessity
**Verdict:** clean

Reviewed these exact files:

- `.github/scripts/verify-workflow-policy.py`
- `.github/workflows/ci.yml`
- `tests/cmake/ci-lanes.cmake`
- `tests/expected-tests.txt`
- `tests/scripts/verify-ppu-qualification.py`
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md`

The five code/configuration diffs are unchanged from the initial D-317 review. The refreshed report contains 62 unique, sorted source paths and 62 matching source identity entries; both `tests/cmake/ci-lanes.cmake` and `tests/expected-tests.txt` are present. All 62 recorded blob IDs and file modes match the current worktree, and the reported canonical source-tree digest recomputes exactly. The report continues to mark the final receipt `not-collected`, says the preflight is diagnostic-only, and preserves the pending/unqualified limits for PPU-07 through PPU-10. No residual finding or scope expansion was found; the follow-up review is clean.

_Reviewed: 2026-12-07T18:43:40Z_
_Reviewer: the agent (gsd-code-reviewer)_
_Depth: standard_

## D-318 Final Review — diagnostics certificate rotation

**Reviewed:** 2026-12-07T19:08:10Z
**Depth:** standard
**Files reviewed:** 5
**Base:** `345a623218a322bb0b30c7f58447cfb6c0308dd0`
**Working-tree state:** The five scoped D-318 files are modified and unstaged against the requested base. `.planning/config.json` is an unrelated pre-existing modification and remains excluded. The task-owned key was checked by filesystem metadata only; private-key bytes were not read or inspected.
**Findings:** 0 blocker, 0 warning, 0 info, 0 necessity
**Verdict:** clean

Reviewed these exact files:

- `.github/workflows/ci.yml`
- `.planning/context/DECISIONS.md`
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-CONTEXT.md`
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md`
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md`

The `ci.yml` diff normalizes exactly to the base after replacing its two existing certificate blocks, so no other workflow bytes changed. Both blocks contain identical public certificates; the public PEM SHA-256 is `04cc97f27073bc6fcab85667cdd4cfef0b2d0ed2d929badb3413e0d5801426b8`. The certificate is a project-only self-signed RSA certificate and is valid at review time. The key path is the planned ignored location, with a caller-owned regular mode-0600 file inside a caller-owned mode-0700 directory; its ancestors are real directories and the key remains ignored and untracked.

D-318 bounds the change to the fresh diagnostics key, the two public certificate declarations, the refreshed report, and one final review with no fix allowance. The decision and plan direct any finding or scope expansion to stop before either push. The report contains 62 unique sorted source paths and 62 matching identities, including the updated workflow, decision, and plan. All recorded blob IDs and modes match the current worktree and the canonical digest recomputes. The report still marks the final receipt `not-collected`, describes the preflight as diagnostic-only, and makes no final-qualification claim. No scope expansion or residual finding was found.

_Reviewed: 2026-12-07T19:08:10Z_
_Reviewer: the agent (gsd-code-reviewer)_
_Depth: standard_


## D-319 Candidate Inline Review — 6eb9ee4fd8313f0e7a840ca510cb7be35c9ee6e2

**Base:** `c52e01bee73862ba65f7e6d5f2af5e39daeb6da0`
**Review mode:** Inline no-fix review by the task agent, following the owner's direction that a separate independent reviewer is unnecessary for this sole-developer repository.
**Verdict:** No actionable findings in the frozen candidate.

The review checked the manual-only, read-only 15-minute preflight workflow and pinned artifact; authenticated run, attempt, repository, workflow, event, branch, SHA, sole-job, log and artifact bindings; the one-use intent/claim and terminal failure behavior; the D-321 policy lineage and D-324 removal of the obsolete push-only guard; and the active API response cap. The exact candidate's policy CTest slice, driver controls, preflight controls, report controls, immutable source contract and recovery-key binding passed. No source change was made after this review.

This is a local source review record, not a GitHub approving review. The repository's `main` approval count is zero under D-323; required checks, strict branch protection and admin enforcement remain active.

## D-327 Candidate Inline Review — f6c6bbf9c3d9ca1cb4da7b632e99917142145985

**Reviewed:** 2026-12-08T14:34:58Z
**Base:** `a00afca7d94e0b4b5f1f0337398d38f8d741f51c`
**Review mode:** Inline no-fix review by the task agent, following the owner's sole-developer direction.
**Files reviewed:** 3
**Findings:** 0 blocker, 0 warning, 0 info
**Verdict:** Clean; no fixes needed.

Reviewed the exact candidate diff in:

- `.github/workflows/ci.yml`
- `tests/scripts/verify-ppu-qualification.py`
- `.planning/phases/GB-28-continuation-performance-and-scope-qualification/28-EVIDENCE.md`

The escape-sequence option is added only when the caller opts in and only for a full match of the repository's positive Actions job-log endpoint. The existing bounded stdout pipe, byte cap, deadline, and suppressed stderr remain in place, so the downloaded logs are captured without reaching the terminal. Artifact and other endpoint use of the option is rejected. The new control checks the flagged download bytes, the unflagged refusal, and the artifact-endpoint refusal. The preflight evidence directory changes to `preflight-d327`; the historical D-319 evidence path is untouched.

The workflow diff replaces the same public certificate in exactly two existing declarations. The candidate key-binding check passed and confirmed that the matching private key remains local and unread. The source-bound report check passed for 63 paths and the committed tree digest; the report keeps final qualification unclaimed and PPU-07 through PPU-10 Pending. D-328's one authorized retry of `workflow_policy_coverage_controls` passed on this unchanged candidate. The review excluded `.planning/config.json` and the post-candidate progress/stop notes; no candidate source change was made.

This is an inline local review record, not a GitHub approving review. The sole-developer route requires no separate reviewer; the main approval count remains zero while protected required checks and admin enforcement remain active.

## D-331 Key-Bound Successor Inline Review — e64f28b464cb60e8cc59c3c71507249c71738e3d

**Reviewed:** 2026-12-08
**Base:** `f6c6bbf9c3d9ca1cb4da7b632e99917142145985`
**Review mode:** Inline no-fix review by the task agent, following the owner's sole-developer direction.
**Files reviewed:** The complete candidate diff, including the preflight verifier, CI certificate declarations, source-bound evidence report, and recovery status records.
**Findings:** 1 blocker, 0 warning, 0 info
**Verdict:** Blocked; no fixes or remote operations performed.

### BLOCKER — Symlink guard checks the retired preflight directory

**File:** `tests/scripts/verify-ppu-qualification.py` (`check_preflight`)

The candidate requires evidence under `build/phase28/qualification-recovery/preflight-d330`, but its component-by-component symlink check still walks `build/phase28/qualification-recovery/preflight-d319`. A symlink at the actual `preflight-d330` destination is therefore not rejected. `mkdir(exist_ok=True)` and subsequent evidence writes can follow that link and place authenticated records outside the exact ignored recovery directory.

The path guard must be derived from the same expected directory used by the exact-path check, and the new destination must be rejected when any component is a symlink. The current D-331 scope permits no additional code correction, so this finding is terminal for candidate `e64f28b464cb60e8cc59c3c71507249c71738e3d`; it was not edited, pushed, or dispatched.

The source-bound report contract and fresh recovery-key binding passed at this exact candidate. The four policy CTests passed across the D-330 slice and D-331's one authorized retry. These checks do not clear the path-safety finding or qualify Phase 28. PPU-07 through PPU-10 remain Pending.

This is an inline local review record, not a GitHub approving review. No separate reviewer was requested or required.

## D-332 Candidate Inline Review — b00b0f8bf89fbd1c996e67213df3777548ebd9b4

**Reviewed:** 2026-12-08
**Base:** `e64f28b464cb60e8cc59c3c71507249c71738e3d`
**Review mode:** Inline no-fix exact-head review by the task agent, following the owner's sole-developer direction.
**Files reviewed:** The complete five-file candidate diff.
**Findings:** 0 blocker, 0 warning, 0 info
**Verdict:** Clean; no fixes needed.

The verifier derives the guarded path from the same fixed `preflight-d330` directory used by the exact destination check. It checks each component before directory creation, claim creation, or API access. The focused negative control simulates a symlink at the actual evidence destination and confirms rejection before the checker creates evidence or reaches external reads; the ordinary exact path remains accepted. The terminal failure writer is claim-gated, so this early refusal does not write through the rejected path.

The candidate changes only the two existing matching public certificate declarations, the verifier, the source-bound evidence report, the active plan, and D-332. The immutable report check passed for all 63 declared paths with digest `ce66a338c5968f8a1b0057e5aa931c26b7004af7a035045215546188fcd989fd`; the recovery-key checker confirmed the private key matches the frozen certificate and remains local. Focused preflight controls passed with 30 negative controls, and the existing `ppu_qualification_controls` CTest and workflow YAML syntax control passed. No private-key bytes were staged or emitted. No residual finding or scope expansion was found.

This is an inline local review record, not a GitHub approving review. Main remains protected with strict required checks and admin enforcement; the approval-count setting remains zero.

## D-333 Candidate Inline Review — e12a42e8fb32579b1c43b201aefe1dead95e21fe

**Reviewed:** 2026-12-08
**Base:** `9ce2a67bfe6d543077341a2501b6fd5eb5c8365c`
**Review mode:** Inline no-fix exact-head review by the task agent, following the sole-developer route.
**Files reviewed:** `.github/workflows/ci.yml`, `tests/data/ppu-cost-workload.json`, and the refreshed `28-EVIDENCE.md`.
**Findings:** 0 blocker, 0 warning, 0 info
**Verdict:** Clean; no fixes needed.

The complete candidate diff contains only the workload manifest, its two matching CI certificate declarations, and the regenerated report. In the manifest, the sole value change is `source_blobs["tests/expected-tests.txt"]`, from the stale D-332 pin `a33b4e1e6b7126634b6b99b69b0696ea046d7703` to the exact candidate-input blob `8acd1e37a5bf1a740e1f01ccb5eaf0e8e95e6a0a`. Replacing the new value with the old one restores the base manifest byte-for-byte. The retained D-332 performance receipt identifies `source-identity` for that file and contains no raw measurements, so it supports only this source-pin correction.

No native inventory, CTest, evaluator, diagnostics, continuation, CGB, or timeout behavior changed. The authenticated D-332 artifact list contains no encrypted native-failure archive, so the native failure cause remains unresolved. The two CI certificate blocks match exactly; restoring the prior blocks makes `ci.yml` byte-identical to the base. The new key matches the new certificate, differs from the prior recipient, is ignored and mode 0600 in its mode-0700 directory, and passed the recovery-key checker. The private key was not read into terminal output or staged.

The refreshed report binds 63 source paths at digest `fccd577e0136ba392465c8e63c6bbdd6a965695e1a27fc4a9e8fa770f0175ebe`. Its immutable contract check passed; the machine-readable contract remains intact and the narrative records D-333 while leaving the final receipt `not-collected` and PPU-07–PPU-10 Pending. Focused cost receipt controls (1 positive, 12 mutations), the unchanged legacy CI contract and 600-second cap, YAML syntax control, preflight controls (1 positive, 30 negatives), and recovery-key binding passed. The preflight run/path artifacts and remote ref have not been created or updated; no dispatch or qualification operation has occurred.

No candidate source change was made after review. This is a local inline source review, not a GitHub approving review; protected required checks and merge conditions remain in force.
