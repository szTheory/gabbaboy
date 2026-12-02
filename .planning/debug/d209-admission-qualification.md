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

- **resolution:** The six D-209 repository-contract corrections are committed in `b28c9a9`; the planning-hygiene fixture speedup is in `28c9a2c`. The one independent review's CR-01 and CR-02 are fixed, with evidence and remaining review limitation recorded in `24-REVIEW-D209-DISPOSITION.md`.
- **validation:** Commit `d9d569f` passed the focused local CTest set: 22/22 tests in 72.47 seconds. Planning-hygiene controls passed in 13.62 seconds within their unchanged 30-second limit; its direct run also passed all 637 controls in 13.09 seconds. The protected PR matrix remains the sole approved remote matrix.
- **next_action:** Push the finished branch once, then run the one protected PR matrix for that exact head; stop if any required check fails, is skipped, stale, or unavailable. Do not merge the final candidate without the required exact-revision review.

## Evidence

- timestamp: 2026-12-01 — The focused `acceptance_dense_input_controls` CTest passed on D-211 candidate before the protected matrix.
- timestamp: 2026-12-01 — Independent standards and spec review passed on exact candidate `cf419c1`.
- timestamp: 2026-12-01 — `native-macos-arm64` test inventory reported 43 failures; the affected state-fork shards all showed the same two missing manifest paths.
- timestamp: 2026-12-01 — Remaining CI and preview-package workflows were canceled after the first required failure. Their cancellation statuses are not test evidence.
- timestamp: 2026-12-01 — The D-209 correction filled the two zero-ROM package manifests, preserved the historical Phase 22 requirements boundary separately from the current archived tracker, pinned the exact D-207 notes, narrowed the trusted checker to the exact D-209 overlay, and guarded the accepted-gap plan-cap layout.
- timestamp: 2026-12-01 — The single independent review found two blockers in requirement-path/status validation and criterion suffix handling. Both were fixed in the same scoped checker; direct self-test controls and the immutable historical boundary command passed.
- timestamp: 2026-12-01 — Focused CTest exposed three additional D-209 integration defects after the review: the current checker rejected the authorized notice overlay, its controls assumed the process working directory was the repository root, and immutable-path validation rejected the changed fixture checker. The correction pins the exact notice and historical checker blobs with mutation controls, and passes the repository path into controls. See the disposition artifact.
- timestamp: 2026-12-01 — The unchanged 30-second planning-hygiene CTest limit exposed test-fixture overhead. The self-test now uses deterministic in-memory commit snapshots for ordinary mutations while keeping the canonical boundary, historical-checker mutants, and accepted handoff fixture as real Git commits. All 637 controls pass directly in 13.09 seconds; the final CTest run is pending.
- timestamp: 2026-12-01 — Focused local CTest on `d9d569f2b07862bdcc73f12bd006512491ad7bcd` passed all 22 selected tests in 72.47 seconds, including all 16 state-fork shards, both Phase 22 evidence checks, path and workflow guards, plan cap, and planning hygiene (13.62 seconds).

## Eliminated

- hypothesis: The D-211 acceptance harness fix itself is failing under macOS.
  evidence: `acceptance_dense_input_controls` passed in the macOS full run after 66.77 seconds.
- hypothesis: All 43 failures are distinct failures.
  evidence: Many failures repeat the same absent manifests or `.planning/REQUIREMENTS.md` contract; dependency tests were marked not run after failed shards.
- hypothesis: The new archived requirements path can be used for historical boundary checks.
  evidence: The independent review showed the historical boundary contains `.planning/REQUIREMENTS.md` with original Pending dispositions; the corrected validator now accepts that path and status independently from the current Complete tracker, verified by `--check-boundary` against the immutable Phase 22 boundary commit.

