---
status: complete
phase: GB-27-window-and-object-timing
source: 27-01-SUMMARY.md, 27-02-SUMMARY.md, 27-03-SUMMARY.md, 27-04-SUMMARY.md, 27-05-SUMMARY.md, 27-06-SUMMARY.md, 27-07-SUMMARY.md, 27-08-SUMMARY.md
started: 2026-12-05T19:41:52.363856+00:00
updated: 2026-12-05T19:41:52.363856+00:00
---

## Automated Evidence

Phase 27 automated closure evidence:

- All eight plan summaries retain passing automated coverage and their exact verification references.
- The final review-fix configure/build/focused CTest gate passed at implementation revision `dde38907043cc3daf5b1d7aceb9e61487ea8adc2`; all 64 selected tests passed.
- The state-boundary regression rejects a CRC-valid x=160/transfer-incomplete save without changing the receiver and accepts the valid terminal continuation (`state_semantic_bounds` passed 1/1).
- At evidence commit `98b54f92`, the immutable object-evidence check passed, the registered `ppu_object_evidence_controls` test passed 1/1, and all 15 checker controls passed, including exact bookkeeping allowlist positives, unrelated/source-path negatives, a genuine transcript positive, and forged-result negatives.
- No owner gameplay, ROM, or physical-hardware observation is claimed. PPU-04/05/06 remain unchecked and incomplete; integrated qualification remains for Phase 28.

## Current Test

[testing complete]

## Tests

### 1. A single ordinary DMG object emits its independently expected raw row from captured plane bytes and advances the transfer timeline.
expected: "A single ordinary DMG object emits its independently expected raw row from captured plane bytes and advances the transfer timeline."
result: pass
source: automated
summary_file: 27-01-SUMMARY.md
coverage_id: D1
evidence: ["build/tests/test_ppu ppu_object_tracer", "build/tests/test_ppu ppu_object_latch_controls", "ctest --preset phase1 -R ^ppu_owned_pixel_controls$"]

### 2. Public restore across object fetch cuts preserves future pixels and the same single HBlank event; invalid relations reject before mutation.
expected: "Public restore across object fetch cuts preserves future pixels and the same single HBlank event; invalid relations reject before mutation."
result: pass
source: automated
summary_file: 27-01-SUMMARY.md
coverage_id: D2
evidence: ["build/tests/test_state_codec state_object_tracer", "build/tests/test_state_codec state_object_bounds"]

### 3. The registered owned-observation controls compare independent object samples and reject stale-plane and incorrect-boundary mutations.
expected: "The registered owned-observation controls compare independent object samples and reject stale-plane and incorrect-boundary mutations."
result: pass
source: automated
summary_file: 27-01-SUMMARY.md
coverage_id: D3
evidence: ["ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_object_tracer|ppu_object_latch_controls|state_object_tracer|state_object_bounds|ppu_owned_pixel_controls|ppu_owned_boundary_controls)$' (pixel negatives=10; boundary negatives=5)"]

### 4. DMG object composition resolves raw-zero transparency, X/OAM rank, and the winning behind-BG flag in the declared order.
expected: "DMG object composition resolves raw-zero transparency, X/OAM rank, and the winning behind-BG flag in the declared order."
result: pass
source: automated
summary_file: 27-02-SUMMARY.md
coverage_id: D1
evidence: ["build/tests/test_ppu ppu_object_composition; build/tests/test_ppu ppu_object_composition_controls", "build/tests/test_state_codec state_object_tracer; build/tests/test_state_codec state_object_bounds", "ctest --preset phase1 -R '^(ppu_object_(composition|composition_controls)|frame_composition_sprites|frame_composition_priority|ppu_owned_pixel_controls)$'"]

### 5. Timestamped guest writes update BGP, OBP0, and OBP1 at the independently declared output cutoffs.
expected: "Timestamped guest writes update BGP, OBP0, and OBP1 at the independently declared output cutoffs."
result: pass
source: automated
summary_file: 27-02-SUMMARY.md
coverage_id: D2
evidence: ["build/tests/test_ppu ppu_object_palette; build/tests/test_ppu ppu_object_palette_controls", "ctest --preset phase1 -R '^(ppu_object_(palette|palette_controls)|ppu_fetch_palette|ppu_owned_pixel_controls)$'"]

### 6. New PPU cases are inventoried while Phase 26's pinned pixel samples remain unchanged.
expected: "New PPU cases are inventoried while Phase 26's pinned pixel samples remain unchanged."
result: pass
source: automated
summary_file: 27-02-SUMMARY.md
coverage_id: D3
evidence: ["ctest --preset phase1 -R '^(ppu_fixed_inventory|ppu_fetch_evidence_controls)$'"]

### 7. Explicit DMG object arbitration, state continuation, and invalid-relation rejection
expected: "Explicit DMG object arbitration, state continuation, and invalid-relation rejection"
result: pass
source: automated
summary_file: 27-03-SUMMARY.md
coverage_id: D1
evidence: ["cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_object_progress && build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds", "ctest: ppu_object_progress"]

### 8. Exactly 160 consecutive visible emissions and progress-dependent transfer boundaries
expected: "Exactly 160 consecutive visible emissions and progress-dependent transfer boundaries"
result: pass
source: automated
summary_file: 27-03-SUMMARY.md
coverage_id: D2
evidence: ["build/tests/test_ppu ppu_output_160", "ctest: ppu_output_160 and ppu_timing_fetch"]

### 9. Named production-source mutants reject fixed timing, wrong ownership, duplicate work, clipping, and incorrect output boundaries
expected: "Named production-source mutants reject fixed timing, wrong ownership, duplicate work, clipping, and incorrect output boundaries"
result: pass
source: automated
summary_file: 27-03-SUMMARY.md
coverage_id: D3
evidence: ["tests/scripts/verify-ppu-fixtures.py --self-test-object-progress-mutants --rev 6f3a76eebca7e66359425c35896b6ac71a430f8e --repo .", "tests/scripts/verify-ppu-fixtures.py --self-test-output-160-mutants --rev 6f3a76eebca7e66359425c35896b6ac71a430f8e --repo .", "ctest: ppu_object_progress_controls and ppu_output_160_controls"]

### 10. Ordinary window restart preserves visible output position and object pixels before, at, and after entry.
expected: "Ordinary window restart preserves visible output position and object pixels before, at, and after entry."
result: pass
source: automated
summary_file: 27-04-SUMMARY.md
coverage_id: D1
evidence: ["build/tests/test_ppu ppu_window_restart && build/tests/test_ppu ppu_window_object", "cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu test_state_codec && build/tests/test_ppu ppu_window_restart && build/tests/test_ppu ppu_window_object && build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds"]

### 11. Window trigger and row history survive save/load after WY changes, while CRC-valid invalid states are rejected before mutation.
expected: "Window trigger and row history survive save/load after WY changes, while CRC-valid invalid states are rejected before mutation."
result: pass
source: automated
summary_file: 27-04-SUMMARY.md
coverage_id: D2
evidence: ["build/tests/test_state_codec state_object_tracer && build/tests/test_state_codec state_object_bounds"]

### 12. Named source-copy mutations for stale BG work, output X, object ownership, fetch cursor, and reconstructed WY history are rejected.
expected: "Named source-copy mutations for stale BG work, output X, object ownership, fetch cursor, and reconstructed WY history are rejected."
result: pass
source: automated
summary_file: 27-04-SUMMARY.md
coverage_id: D3
evidence: ["ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_window_(restart|restart_controls|object|object_controls))$' at source 19bb19549c2a3093b989bf0589e5c6033072724e"]

### 13. Live OBP palette cutoff matches the authored object timeline and rejects fetch-snapshot, retroactive, early, and late cutoff mutations.
expected: "Live OBP palette cutoff matches the authored object timeline and rejects fetch-snapshot, retroactive, early, and late cutoff mutations."
result: pass
source: automated
summary_file: 27-04-SUMMARY.md
coverage_id: D4
evidence: ["build/tests/test_ppu ppu_object_palette && build/tests/test_ppu ppu_object_palette_controls", "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_owned_pixel_controls|ppu_owned_boundary_controls)$' at source 19bb19549c2a3093b989bf0589e5c6033072724e"]

### 14. Mode, STAT, CPU VRAM/OAM access, line cadence, LY/LYC, and DMA ordering agree at shifted HBlank boundaries.
expected: "Mode, STAT, CPU VRAM/OAM access, line cadence, LY/LYC, and DMA ordering agree at shifted HBlank boundaries."
result: pass
source: automated
summary_file: 27-05-SUMMARY.md
coverage_id: D1
evidence: ["build/tests/test_ppu ppu_shared_boundary && build/tests/test_ppu ppu_stall_cadence && build/tests/test_dma dma_ppu_shifted_boundary && build/tests/test_dma dma_ppu_cpu_collision", "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_shared_boundary(_controls)?|ppu_stall_cadence(_controls)?|dma_ppu_shifted_boundary(_controls)?|ppu_timing_(modes|stat|lcd|fetch|partition)|dma_(ppu_overlap|oam_entry39|oam_entry39_reset|active_mode_matrix|ppu_cpu_collision|ppu_word_boundaries)|ppu_owned_boundary_controls)$' at source 0ff396dab8caa36d29eed7165e5f504ee30060cc"]

### 15. Named controls reject early or late unlocks, stale boundaries, duplicate or missing STAT transitions, displaced LY/LYC, and altered DMA collision order.
expected: "Named controls reject early or late unlocks, stale boundaries, duplicate or missing STAT transitions, displaced LY/LYC, and altered DMA collision order."
result: pass
source: automated
summary_file: 27-05-SUMMARY.md
coverage_id: D2
evidence: ["18-test focused phase1 CTest selector at source 0ff396dab8caa36d29eed7165e5f504ee30060cc; 18/18 passed"]

### 16. Public object/window cuts restore and partition to matching future observations, including interleaved instances.
expected: "Public object/window cuts restore and partition to matching future observations, including interleaved instances."
result: pass
source: automated
summary_file: 27-06-SUMMARY.md
coverage_id: D1
evidence: ["tests/test_state_fork.c state_fetch_forks and state_slice_invariance at e6b8c0bb; state_fetch_forks at f67f3acd"]

### 17. Every required object/window state field has an effective omission witness and inventory controls reject incomplete or false evidence.
expected: "Every required object/window state field has an effective omission witness and inventory controls reject incomplete or false evidence."
result: pass
source: automated
summary_file: 27-06-SUMMARY.md
coverage_id: D2
evidence: ["tests/test_state_fork.c and tests/scripts/verify-state-forks.py focused CTest selection at f67f3acd"]

### 18. CRC-valid malformed object states refuse without mutating the receiver or changing subsequent public observations.
expected: "CRC-valid malformed object states refuse without mutating the receiver or changing subsequent public observations."
result: pass
source: automated
summary_file: 27-06-SUMMARY.md
coverage_id: D3
evidence: ["tests/test_state_codec.c state_object_tracer, state_object_bounds, and state_semantic_bounds at f67f3acd"]

### 19. The final BG/window/object state schema documents its complete descriptor census, accepted domains, clipping, and lifecycle.
expected: "The final BG/window/object state schema documents its complete descriptor census, accepted domains, clipping, and lifecycle."
result: pass
source: automated
summary_file: 27-07-SUMMARY.md
coverage_id: D1
evidence: ["state_format_contract, state_field_census, and state_field_census_controls at final source revision 34531d2443042f51cf00d18ae2efbf60bfc472ec"]

### 20. The single D-298 disposition binds the current complete 2/2 pins and rejects stale, mixed, or duplicate evidence.
expected: "The single D-298 disposition binds the current complete 2/2 pins and rejects stale, mixed, or duplicate evidence."
result: pass
source: automated
summary_file: 27-07-SUMMARY.md
coverage_id: D2
evidence: ["state_pin_planning, state_portable_pins, and state_pin_controls at final source revision 34531d2443042f51cf00d18ae2efbf60bfc472ec"]

### 21. Object/window state stays canonical and saveable through reset, LCD off/on, and inactive CGB models.
expected: "Object/window state stays canonical and saveable through reset, LCD off/on, and inactive CGB models."
result: pass
source: automated
summary_file: 27-07-SUMMARY.md
coverage_id: D3
evidence: ["state_object_tracer, state_object_bounds, state_identity, state_canonical, state_semantic_bounds, and both reachable-saveability controls"]

### 22. Current public continuation forks, per-field omissions, and inventory controls agree with the final serialized fields.
expected: "Current public continuation forks, per-field omissions, and inventory controls agree with the final serialized fields."
result: pass
source: automated
summary_file: 27-07-SUMMARY.md
coverage_id: D4
evidence: ["state_fetch_forks, state_fetch_omission_controls, and state_fork_inventory_controls at final source revision 34531d2443042f51cf00d18ae2efbf60bfc472ec"]

### 23. Immutable current-source evidence report distinguishes local controls, history, and hardware claims.
expected: "Immutable current-source evidence report distinguishes local controls, history, and hardware claims."
result: pass
source: automated
summary_file: 27-08-SUMMARY.md
coverage_id: D1
evidence: ["python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-object-evidence (13 controls)", "python3 -I tests/scripts/verify-ppu-fixtures.py --check-object-evidence --rev 09f7b58a58ff3b49c99f56744b49ce30adab7f76"]

### 24. Phase 27 focused pixel, progress, boundary, and state positives and causal negatives pass.
expected: "Phase 27 focused pixel, progress, boundary, and state positives and causal negatives pass."
result: pass
source: automated
summary_file: 27-08-SUMMARY.md
coverage_id: D2
evidence: ["Focused Phase 27 CTest selection recorded in 27-VALIDATION.md; 64/64 tests passed."]

### 25. The supported software-model scope, unresolved probes, and later Phase 28 qualification boundary are explicit.
expected: "The supported software-model scope, unresolved probes, and later Phase 28 qualification boundary are explicit."
result: pass
source: automated
summary_file: 27-08-SUMMARY.md
coverage_id: D3
evidence: ["Immutable evidence checker plus 27-SOURCE-AUDIT.md and 27-VALIDATION.md scope review."]

## Summary

total: 25
passed: 25
issues: 0
pending: 0
skipped: 0
blocked: 0

## Gaps

[none]
