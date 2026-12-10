---
phase: 27
review: 27-REVIEW.md
titles: json
findings:
  - id: WR-02
    severity: warning
    disposition: fixed
    title: "The evidence check rejects the required review disposition artifact"
  - id: CR-01
    severity: critical
    disposition: fixed
    title: "A crafted state can read and write past frame buffers"
  - id: WR-01
    severity: warning
    disposition: fixed
    title: "Qualified evidence accepts fabricated gate results"
open: 0
total: 3
recorded: 2026-12-05T20:24:14.580Z
---

# Phase 27: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| WR-02 | warning | fixed | 27-REVIEW-FIX.md (not in the current review) |
| CR-01 | critical | fixed | 27-REVIEW-FIX.md (not in the current review) |
| WR-01 | warning | fixed | 27-REVIEW-FIX.md (not in the current review) |

Dispositions: `open` (recorded, not yet triaged), `fixed`, `skipped`, `deferred`.
Set `deferred` by hand and put the reason in the Source cell; both are preserved. A `|` in the reason is kept as prose and escaped on the next run.
Re-running the gate keeps every row it can. A row the current review no longer reports is kept and its Source cell flagged, so a finding does not leave this record silently. ONE exception: when a finding id is REUSED by a different finding, the earlier decision cannot keep a row — the id is taken — and it is dropped. A RECORDED decision (anything but `open`) is named on the console when that happens; a row still at `open` is replaced silently, because `open` records no decision to lose.
