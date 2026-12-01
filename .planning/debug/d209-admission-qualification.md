---
status: resolved
trigger: "The authorized replacement PR matrix failed on macOS; diagnose the full failure set and prepare a scoped repair."
created: 2026-12-01
updated: 2026-12-01
---

# Debug Session: D-209 Admission Qualification

## Symptoms

- **Expected:** PR #155 head `cf419c1ce6722167693a95032092d923714bd79a` passes required protected checks after the D-211 harness correction.
- **Actual:** `native-macos-arm64` completed 1,943 tests with 43 failures. Other active matrix jobs were canceled after this first required failure.
- **Errors:** State-fork shards report missing `fixtures/acid2/manifest.json` and `fixtures/gbmicrotest/manifest.json`; Phase 22 evidence tests refuse missing `.planning/REQUIREMENTS.md`; `no_phase_paths` rejects a live `phases` path in `tests/data/v04-closeout.json:488`; workflow-policy coverage differs from its trusted snapshot; `plan_cap` reports no `## Phase Details`; planning-hygiene controls time out.
- **Timeline:** The failure occurred in the one authorized replacement matrix on 2026-12-01 after about 40 minutes, following a focused D-211 fix, review, and matrix reauthorization.
- **Reproduction:** One full protected matrix on exact PR head `cf419c1`; inspect the retained GitHub Actions logs for run `46677559070`, job `142749669805`. The previous local targeted CTest only covered `acceptance_dense_input_controls` and passed.

## Current Focus

- **resolution:** The failure set was explained by six repository-contract issues, not a macOS-only defect. The six scoped corrections are recorded in the candidate diff and the independent review is in `24-REVIEW-D209.md`.
- **validation:** Targeted checker controls passed, including the historical Phase 22 boundary path after CR-01 was corrected and an appended-criterion weakening mutant after CR-02 was corrected. The protected matrix remains the final approved gate.
- **next_action:** Complete the single replacement protected matrix for the exact candidate; stop if any required check fails, is skipped, stale, or unavailable.

## Evidence

- timestamp: 2026-12-01 — The focused `acceptance_dense_input_controls` CTest passed on D-211 candidate before the protected matrix.
- timestamp: 2026-12-01 — Independent standards and spec review passed on exact candidate `cf419c1`.
- timestamp: 2026-12-01 — `native-macos-arm64` test inventory reported 43 failures; the affected state-fork shards all showed the same two missing manifest paths.
- timestamp: 2026-12-01 — Remaining CI and preview-package workflows were canceled after the first required failure. Their cancellation statuses are not test evidence.
- timestamp: 2026-12-01 — The D-209 correction filled the two zero-ROM package manifests, preserved the historical Phase 22 requirements boundary separately from the current archived tracker, pinned the exact D-207 notes, narrowed the trusted checker to the exact D-209 overlay, and guarded the accepted-gap plan-cap layout.
- timestamp: 2026-12-01 — The single independent review found two blockers in requirement-path/status validation and criterion suffix handling. Both were fixed in the same scoped checker; direct self-test controls and the immutable historical boundary command passed.

## Eliminated

- hypothesis: The D-211 acceptance harness fix itself is failing under macOS.
  evidence: `acceptance_dense_input_controls` passed in the macOS full run after 66.77 seconds.
- hypothesis: All 43 failures are distinct failures.
  evidence: Many failures repeat the same absent manifests or `.planning/REQUIREMENTS.md` contract; dependency tests were marked not run after failed shards.
- hypothesis: The new archived requirements path can be used for historical boundary checks.
  evidence: The independent review showed the historical boundary contains `.planning/REQUIREMENTS.md` with original Pending dispositions; the corrected validator now accepts that path and status independently from the current Complete tracker, verified by `--check-boundary` against the immutable Phase 22 boundary commit.

