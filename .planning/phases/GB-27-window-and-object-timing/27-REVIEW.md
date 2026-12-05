---
phase: GB-27-window-and-object-timing
reviewed: 2026-12-05T21:38:33Z
depth: standard
files_reviewed: 2
files_reviewed_list:
  - tests/scripts/verify-ppu-fixtures.py
  - tests/test_dma.c
findings:
  critical: 0
  warning: 0
  info: 0
  total: 0
  necessity: 0
status: clean
---

# Phase 27: Code Review Report

**Reviewed:** 2026-12-05T21:38:33Z
**Depth:** standard
**Files Reviewed:** 2
**Status:** clean

## Summary

Re-reviewed the remediation in commit `86d157f590b25202c153e592a7de993034067ee3`, focusing on the Phase 26/27 immutable boundary-tree exceptions, their negative controls, the Phase 26 synthetic evidence fixture, and DMA reads at T+496. Follow-up evidence disproved the prior WR-01: the current renderer output is 31,641 bytes (SHA-256 `c704dc04090047e312c11eacd558967d2975edcacf1cc54efbfb4f16c0a39c81`), while the report already present at the pinned Phase 26 report revision is 26,352 bytes (SHA-256 `952dd66da1d53115640b376cd2e2514d4f16df3b41a51e19ec560edba3620cf2`), so the fixture commits changed evidence. The recorded `ppu_fetch_evidence_controls` positive also passed after the fix. No remaining correctness, security, or quality findings were identified. No tests were run for this re-review; no hardware or UI claims are made.

## Narrative Findings (AI reviewer)

No findings. The Phase 26/27 exception selector matches only the two pinned core-file blobs and still enforces the Phase 25 boundary tree for every other path; the self-test exercises both pinned phase trees and rejects wrong exception and unlisted-core mutations. The DMA read expectations at T+496 and T+512 now align with the mode-0 boundary and accessible stored values.

---

_Reviewed: 2026-12-05T21:38:33Z_
_Reviewer: the agent (gsd-code-reviewer)_
_Depth: standard_
