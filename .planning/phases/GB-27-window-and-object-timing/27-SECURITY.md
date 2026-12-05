---
phase: "27"
slug: "window-and-object-timing"
status: verified
threats_open: 0
asvs_level: 1
register_authored_at_plan_time: true
created: "2026-12-05"
updated: "2026-12-05"
---

# Phase 27 — Security

> Per-phase security contract: threat register, accepted risks, and audit trail.

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| Guest ROM/OAM/VRAM to private DMG fetch | Untrusted guest bytes and registers select bounded private addresses, slots, and progress. | ROM bytes, OAM/VRAM values, guest register writes. |
| Public state bytes to instance | CRC-valid hostile fields are fully validated before application. | Caller-provided save-state bytes and instance state. |
| Executable observations to evidence | Current controls, expected values, and historical claims use distinct immutable identities. | Test output, expectation tables, source/evidence records. |

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Mitigation | Status |
|-----------|----------|-----------|----------|-------------|------------|--------|
| T-27-01 | Tampering | Object selection/plane state | high | mitigate | Bound selected identity, slots, raw indices and addresses; CRC-valid invalid relations reject unchanged. Evidence: `ppu_object_tracer`, `ppu_object_latch_controls`, `state_object_tracer`, `state_object_bounds` pass; negative controls: Distinct latch/ownership observations and hostile object-state bounds must reject or differ as declared.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-02 | Information disclosure | Object latch ownership | medium | mitigate | Use per-instance storage and public restore into a different instance; no shared scratch. Evidence: `ppu_object_tracer`, `ppu_object_latch_controls`, `state_object_tracer`, `state_object_bounds` pass; negative controls: Distinct latch/ownership observations and hostile object-state bounds must reject or differ as declared.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-03 | Denial of service | One-object dot progression | high | mitigate | Finite stage/merge progression and original guest budget; stale or repeated work is rejected by event/count controls. Evidence: `ppu_object_tracer`, `ppu_object_latch_controls`, `state_object_tracer`, `state_object_bounds` pass; negative controls: Distinct latch/ownership observations and hostile object-state bounds must reject or differ as declared.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-04 | Tampering | Raw object merge/rank | high | mitigate | Bounds and valid bits on pending entries plus wrong-rank, raw-priority and invalid-state controls. Evidence: `ppu_object_composition`, `ppu_object_composition_controls`, `ppu_object_palette`, `ppu_object_palette_controls`, `ppu_owned_pixel_controls` pass; negative controls: Wrong rank, transparency, palette and lower-ranked-object mutations must be detected.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-05 | Information disclosure | Line object metadata lifecycle | medium | mitigate | Clear/revalidate per-instance state at line/LCD/reset boundaries; public fork tests discriminate stale receiver metadata. Evidence: `ppu_object_composition`, `ppu_object_composition_controls`, `ppu_object_palette`, `ppu_object_palette_controls`, `ppu_owned_pixel_controls` pass; negative controls: Wrong rank, transparency, palette and lower-ranked-object mutations must be detected.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-06 | Denial of service | Same-X/overlap arbitration | high | mitigate | Bounded processed set/stages, guest-budget controls and duplicate/no-progress mutations. Evidence: `ppu_object_progress`, `ppu_object_progress_controls`, `ppu_output_160`, `ppu_output_160_controls`, `ppu_owned_pixel_controls` pass; negative controls: Duplicate/no-progress, fixed-duration, early completion and incorrect clipping mutations must fail.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-07 | Tampering | BG/OBJ owner and output count | high | mitigate | Validate owner/stage/count relationships before apply; independent emission and wait/resume controls. Evidence: `ppu_object_progress`, `ppu_object_progress_controls`, `ppu_output_160`, `ppu_output_160_controls`, `ppu_owned_pixel_controls` pass; negative controls: Duplicate/no-progress, fixed-duration, early completion and incorrect clipping mutations must fail.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-08 | Tampering | Clipping/address arithmetic | high | mitigate | Signed coordinate checks before indexing, bounded rows/planes/slots, min/max and one-outside controls. Evidence: `ppu_object_progress`, `ppu_object_progress_controls`, `ppu_output_160`, `ppu_output_160_controls`, `ppu_owned_pixel_controls` pass; negative controls: Duplicate/no-progress, fixed-duration, early completion and incorrect clipping mutations must fail.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-09 | Tampering | Window restart ownership | high | mitigate | BG-only invalidation with independent x/OBJ preservation mutations and model-aware state relations. Evidence: `ppu_window_restart`, `ppu_window_restart_controls`, `ppu_window_object`, `ppu_window_object_controls` pass; negative controls: Stale FIFO/cursor, X reset, repeat trigger and lost-history mutations must fail.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-10 | Denial of service | Repeated trigger/refill | high | mitigate | Consume ordinary start once, bound fetch progress, and reject repeat-trigger/nonprogress controls. Evidence: `ppu_window_restart`, `ppu_window_restart_controls`, `ppu_window_object`, `ppu_window_object_controls` pass; negative controls: Stale FIFO/cursor, X reset, repeat trigger and lost-history mutations must fail.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-11 | Tampering | Retained window history | high | mitigate | Capture event history once, serialize/validate it and reject omissions/recomputed-history divergence. Evidence: `ppu_window_restart`, `ppu_window_restart_controls`, `ppu_window_object`, `ppu_window_object_controls` pass; negative controls: Stale FIFO/cursor, X reset, repeat trigger and lost-history mutations must fail.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-12 | Tampering | Mode/STAT/CPU lock boundary | high | mitigate | One setter, timestamped guest bus matrix and early/late/multiple-transition negatives. Evidence: `ppu_shared_boundary`, `ppu_shared_boundary_controls`, `dma_ppu_shifted_boundary`, `dma_ppu_shifted_boundary_controls`, `ppu_stall_cadence_controls`, mode/STAT/LY and DMA collision tests pass; negative controls: Early/late/duplicate boundary, altered cadence and DMA-neighbor mutations must fail.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-13 | Denial of service | Line/LY progression | high | mitigate | Fixed coordinator cadence and wrap/LYC controls reject extended lines and repeated completion. Evidence: `ppu_shared_boundary`, `ppu_shared_boundary_controls`, `dma_ppu_shifted_boundary`, `dma_ppu_shifted_boundary_controls`, `ppu_stall_cadence_controls`, mode/STAT/LY and DMA collision tests pass; negative controls: Early/late/duplicate boundary, altered cadence and DMA-neighbor mutations must fail.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-14 | Tampering | Public load relational validation | high | mitigate | CRC-valid hostile states and full receiver before/after comparison prove transactional refusal. Evidence: `state_fetch_forks`, `state_fetch_omission_controls`, `state_fork_inventory_controls`, `state_identity`, `state_semantic_bounds`, `state_object_tracer` pass; negative controls: Omitted or malformed continuation fields and receiver-state divergence must reject before apply.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-15 | Information disclosure | Interleaved instances/advanced receiver | medium | mitigate | Distinct per-instance progress and public restore/partition observations discriminate shared or stale state. Evidence: `state_fetch_forks`, `state_fetch_omission_controls`, `state_fork_inventory_controls`, `state_identity`, `state_semantic_bounds`, `state_object_tracer` pass; negative controls: Omitted or malformed continuation fields and receiver-state divergence must reject before apply.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-16 | Repudiation | Cut/omission evidence | medium | mitigate | Exact immutable source, explicit origins/predicates and controls reject skipped or fabricated witnesses. Evidence: `state_fetch_forks`, `state_fetch_omission_controls`, `state_fork_inventory_controls`, `state_identity`, `state_semantic_bounds`, `state_object_tracer` pass; negative controls: Omitted or malformed continuation fields and receiver-state divergence must reject before apply.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-17 | Tampering | State compatibility evidence | high | mitigate | Exact immutable baseline, single disposition and wrong-source/token/digest/duplicate negatives. Evidence: `state_field_census`, `state_field_census_controls`, `state_codec_mutant_controls`, `state_pin_planning`, `state_portable_pins`, `state_pin_controls`, `state_format_contract`, `state_canonical` pass; negative controls: Wrong descriptor order/width, leaked test-only fields, stale/mixed pins and invalid wire bytes must fail.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-18 | Tampering | Descriptor/lifecycle mismatch | high | mitigate | Executable census, complete field witnesses and state refusal checks detect missing/incorrect wire meaning. Evidence: `state_field_census`, `state_field_census_controls`, `state_codec_mutant_controls`, `state_pin_planning`, `state_portable_pins`, `state_pin_controls`, `state_format_contract`, `state_canonical` pass; negative controls: Wrong descriptor order/width, leaked test-only fields, stale/mixed pins and invalid wire bytes must fail.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-19 | Repudiation | Current/historical evidence separation | high | mitigate | Immutable source/result bindings and wrong-source/history/claim negatives; old evidence meanings remain fixed. Evidence: `ppu_object_evidence_controls`, all four required families, immutable `--check-object-evidence` pass; negative controls: Wrong source/expectation, missing or ineffective negative, broadened/hardware/image claim, changed historical identity, missing new-state control and stale CTest selection must reject with the declared diagnostics.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-20 | Tampering | Focused verification selection | medium | mitigate | Exact registered inventory and required family checks reject missing controls or stale configured source. Evidence: `ppu_object_evidence_controls`, all four required families, immutable `--check-object-evidence` pass; negative controls: Wrong source/expectation, missing or ineffective negative, broadened/hardware/image claim, changed historical identity, missing new-state control and stale CTest selection must reject with the declared diagnostics.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |
| T-27-SC | Tampering | Package installs | high | mitigate | No package install is authorized; preserve existing C17/CMake/Python stack. Any proposed install requires the package-legitimacy gate before use. Evidence: No package/install files changed in the inspected Phase 25/26 baseline-to-Phase 27 revision range; existing C17/CMake/Python stack preserved.; exact-head focused gate passed 64/64 at 72b066b9781103b166afd2267de5d34d69796671. | closed |

*Status: open · closed · open — below high threshold (non-blocking).*
*Severity: critical > high > medium > low — only open threats at or above the configured high threshold count toward `threats_open`.*
*Disposition: mitigate (implementation required) · accept (documented risk) · transfer (third-party).*

## Accepted Risks Log

No accepted risks.

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** Verified 2026-12-05 — all 21 planned mitigations map to passing controls; no blocking threat remains.

## Security Audit 2026-12-05

| Metric | Count |
|---|---|
| Threats found | 21 |
| Closed | 21 |
| Open | 0 |
