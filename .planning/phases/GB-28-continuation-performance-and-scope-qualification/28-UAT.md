---
status: complete
phase: GB-28-continuation-performance-and-scope-qualification
source: 28-01-SUMMARY.md, 28-02-SUMMARY.md, 28-03-SUMMARY.md, 28-04-SUMMARY.md, 28-05-SUMMARY.md, 28-06-SUMMARY.md, 28-07-SUMMARY.md
started: 2026-12-10T04:00:49.502119+00:00
updated: 2026-12-10T04:00:49.502119+00:00
---

## Automated Evidence

Phase 28 was qualified by the single retained hosted run 48442061040 at revision
5c8bfbd473d9c02bb8723400f394a39847130151. The suite receipt is non-synthetic and
successful; suite-junit.xml reports 2007 tests with 0 failures and 0 skips, and
the independent final-receipt verifier passes with 63 source paths, 2007 suite
results, and 24 raw artifacts.

Continuation cuts background_fetch, fifo_push, window_restart, and object_fetch
all pass with their omission controls; CGB modes cgb_native and dmg_compatibility
all pass; the unchanged legacy cost gate passes; and the supplemental Cachegrind
receipt records identical Ir across two repeats with all process statuses exit 0.

The protected product pull request #165 squash-merged to main as 3827ca1e, whose
Git tree is identical to the qualified revision. Every deliverable is automated
software evidence; human_judgment is false for every coverage entry, so this
closure has zero human checkpoints.

## Current Test

[testing complete]

## Tests

### 1. Public save/load at the DMG window-restart cut preserves future observations against uninterrupted execution.
expected: "Public save/load at the DMG window-restart cut preserves future observations against uninterrupted execution."
result: pass
source: automated
summary_file: 28-01-SUMMARY.md
coverage_id: D1
evidence: ["build/tests/test_state_fork generated_fields dmg_window_restart dmg --budget 1000000 at 045d17c89e380bef0dced6da01008e8ee038febe; state_fetch_forks CTest at the same revision"]

### 2. The restart cut is required by the cut inventory, and omission controls reject a history-only witness or ineffective mutation.
expected: "The restart cut is required by the cut inventory, and omission controls reject a history-only witness or ineffective mutation."
result: pass
source: automated
summary_file: 28-01-SUMMARY.md
coverage_id: D2
evidence: ["state_fork_inventory_controls, state_fetch_forks, and state_fetch_omission_controls CTests at 045d17c89e380bef0dced6da01008e8ee038febe"]

### 3. The D-298 2/2 disposition retains its exact base and Phase 27 evidence while refusing stale Phase 28 fork-source edits.
expected: "The D-298 2/2 disposition retains its exact base and Phase 27 evidence while refusing stale Phase 28 fork-source edits."
result: pass
source: automated
summary_file: 28-01-SUMMARY.md
coverage_id: D3
evidence: ["state_pin_controls self-test and state_pin_planning at 045d17c89e380bef0dced6da01008e8ee038febe", "state_identity, state_canonical, state_semantic_bounds, state_field_census, state_field_census_controls, state_portable_pins, and state_pin_controls CTests at 045d17c89e380bef0dced6da01008e8ee038febe"]

### 4. The immutable historical CGB snapshot covers the native normal/double-speed and DMG-compatibility normal-speed cases with full-frame boundary and bus observations.
expected: "The immutable historical CGB snapshot covers the native normal/double-speed and DMG-compatibility normal-speed cases with full-frame boundary and bus observations."
result: pass
source: automated
summary_file: 28-02-SUMMARY.md
coverage_id: D1
evidence: ["python3 -I tests/scripts/verify-cgb-ppu-boundary.py --capture-base --base cd722b8e9b8fccdef1e4e196f0ceef12b020abbd --output tests/data/cgb-ppu-baseline.json; --self-test and post-commit tracer recheck passed at 672ccb8c"]

### 5. Live and immutable comparisons bind the candidate matrix to Phase 27 core/header blobs and preserve the real executable and build identities.
expected: "Live and immutable comparisons bind the candidate matrix to Phase 27 core/header blobs and preserve the real executable and build identities."
result: pass
source: automated
summary_file: 28-02-SUMMARY.md
coverage_id: D2
evidence: ["phase1 configure/build and focused CGB/state CTest selection; 223 selected tests passed with compiled build revision 672ccb8c", "python3 -I tests/scripts/verify-cgb-ppu-boundary.py --check --rev 07df6dd41450f89323906e2ac2c6fc8f125fd6de --test-exe build/tests/test_cgb_ppu_boundary"]

### 6. Controls reject omitted modes, substituted physical profile, wrong identity, shifted mode/STAT/HBlank/LY/time, changed bus values, and candidate-as-baseline use while unchanged cases pass.
expected: "Controls reject omitted modes, substituted physical profile, wrong identity, shifted mode/STAT/HBlank/LY/time, changed bus values, and candidate-as-baseline use while unchanged cases pass."
result: pass
source: automated
summary_file: 28-02-SUMMARY.md
coverage_id: D3
evidence: ["cgb_ppu_boundary_controls CTest and focused unittest test_boundary_row_difference_names_the_changed_field; 10 production-parser negatives rejected and 3 unchanged cases accepted", "cgb_ppu_boundary live comparison and the existing focused CGB palette, priority, HDMA/partition, speed, frame, and reachable-state test selection; all 223 selected tests passed"]

### 7. The generated DMG guest produces independently expected visible background, window, and object pixels plus complete timing rows under a finite work budget.
expected: "The generated DMG guest produces independently expected visible background, window, and object pixels plus complete timing rows under a finite work budget."
result: pass
source: automated
summary_file: 28-03-SUMMARY.md
coverage_id: D1
evidence: ["build/tests/measure_ppu --validate at source commit 24867ecb; 7 frames, 999992/1000000 half-dots, pixel digest c29d7541137edbe5, timing digest 4177fec522aa9187", "build/tests/measure_ppu --measure at source commit 24867ecb; output matched --validate and the recorded full-process measurement boundary"]

### 8. The committed workload manifest and probe are checked against exact source blobs at the immutable Task 2 commit before a result is accepted.
expected: "The committed workload manifest and probe are checked against exact source blobs at the immutable Task 2 commit before a result is accepted."
result: pass
source: automated
summary_file: 28-03-SUMMARY.md
coverage_id: D2
evidence: ["ppu_cost_workload CTest in the required five-test selection at source commit 24867ecb; manifest source blob IDs matched HEAD:path", "python3 -I tests/scripts/verify-ppu-cost.py --self-test at source commit 24867ecb"]

### 9. Actual blank, layer-disabled, LCD-disabled, and early-stop runs, altered output/work/identity evidence, and legacy gate controls are rejected while the unchanged workload passes.
expected: "Actual blank, layer-disabled, LCD-disabled, and early-stop runs, altered output/work/identity evidence, and legacy gate controls are rejected while the unchanged workload passes."
result: pass
source: automated
summary_file: 28-03-SUMMARY.md
coverage_id: D3
evidence: ["ppu_cost_workload_controls CTest and legacy perf_gate_controls, perf_gate_canned_ir_over_limit, perf_gate_limits_schema in the required five-test selection at source commit 24867ecb"]

### 10. The bounded collector exercises the unchanged legacy gate and validates two full-process Cachegrind Ir observations through source-bound receipt controls.
expected: "The bounded collector exercises the unchanged legacy gate and validates two full-process Cachegrind Ir observations through source-bound receipt controls."
result: pass
source: automated
summary_file: 28-04-SUMMARY.md
coverage_id: D1
evidence: ["bash tests/scripts/run-ppu-cost.sh --self-test-driver at commit 53935cea", "python3 -I tests/scripts/verify-ppu-cost.py --self-test-receipt at commit 53935cea"]

### 11. The existing Linux CI job binds the collector to its run identity and retains both receipts, raw Ir files, and probe output on success or failure.
expected: "The existing Linux CI job binds the collector to its run identity and retains both receipts, raw Ir files, and probe output on success or failure."
result: pass
source: automated
summary_file: 28-04-SUMMARY.md
coverage_id: D2
evidence: ["python3 -I tests/scripts/verify-ppu-cost.py --self-test-ci at commit 53935cea", "python3 -I .github/scripts/verify-workflow-policy.py --check --root . at commit 53935cea", "python3 -I tests/scripts/verify-ppu-cost.py --check-ci --rev 53935cea70b15fec7f2628551eead7b3c3e8804f"]

### 12. The report checker binds source and historical evidence and refuses false final qualification claims.
expected: "The report checker binds source and historical evidence and refuses false final qualification claims."
result: pass
source: automated
summary_file: 28-05-SUMMARY.md
coverage_id: D1
evidence: ["python3 -I tests/scripts/verify-ppu-qualification.py --self-test at commit 37652ae173c7149fb45476d55effd2e22f8d6d85; 3 positives and 21 rejection controls passed", "python3 -I tests/scripts/verify-ppu-qualification.py --check-contract --rev 37652ae173c7149fb45476d55effd2e22f8d6d85"]

### 13. Current corpus and support pages retain the exact historical failures, exclusions, accepted gaps, and software-only limits.
expected: "Current corpus and support pages retain the exact historical failures, exclusions, accepted gaps, and software-only limits."
result: pass
source: automated
summary_file: 28-05-SUMMARY.md
coverage_id: D2
evidence: ["python3 -I tests/scripts/verify-support-ledger.py --check-ppu-unreleased --rev 37652ae173c7149fb45476d55effd2e22f8d6d85"]

### 14. Contract and control tests are registered in CMake and the expected-test inventory.
expected: "Contract and control tests are registered in CMake and the expected-test inventory."
result: pass
source: automated
summary_file: 28-05-SUMMARY.md
coverage_id: D3
evidence: ["python3 -I tests/scripts/verify-ppu-qualification.py --self-test at commit 37652ae173c7149fb45476d55effd2e22f8d6d85 validates both registrations"]

### 15. The bounded exact-head collector and its independent verifier are committed and exercise the suite and artifact contracts.
expected: "The bounded exact-head collector and its independent verifier are committed and exercise the suite and artifact contracts."
result: pass
source: automated
summary_file: 28-06-SUMMARY.md
coverage_id: GB-28-06-collector
evidence: ["tests/scripts/run-ppu-qualification.py", "tests/scripts/verify-ppu-qualification.py"]

### 16. The retained scoped repairs and the historical terminal stop boundaries are recorded without replay.
expected: "The retained scoped repairs and the historical terminal stop boundaries are recorded without replay."
result: pass
source: automated
summary_file: 28-06-SUMMARY.md
coverage_id: GB-28-06-recovery
evidence: ["28-06-REVIEW.md", "28-07-SUMMARY.md"]

### 17. The D-319 through D-323 protected bootstrap workflow, timeout registrations, and immutable policy coverage are complete and retained.
expected: "The D-319 through D-323 protected bootstrap workflow, timeout registrations, and immutable policy coverage are complete and retained."
result: pass
source: automated
summary_file: 28-06-SUMMARY.md
coverage_id: GB-28-06-bootstrap
evidence: [".github/scripts/verify-workflow-policy.py", "build/phase28/qualification-recovery/d319-bootstrap-postmerge/pr-merge.json", "build/phase28/qualification-recovery/d323-branch-protection/after-pr-checks.json"]

### 18. The D-334 evidence-proven cost-manifest pin, fresh matching recipient declarations, and immutable reviewed report were frozen before qualification.
expected: "The D-334 evidence-proven cost-manifest pin, fresh matching recipient declarations, and immutable reviewed report were frozen before qualification."
result: pass
source: automated
summary_file: 28-06-SUMMARY.md
coverage_id: GB-28-06-candidate
evidence: ["build/phase28/qualification-recovery/d334/candidate-review.json", "build/phase28/qualification-recovery/d334/focused-candidate-check.log", "tests/data/ppu-cost-workload.json"]

### 19. The D-334 authenticated raw workflow admission matched the protected bootstrap bytes before any intent or ref write.
expected: "The D-334 authenticated raw workflow admission matched the protected bootstrap bytes before any intent or ref write."
result: pass
source: automated
summary_file: 28-06-SUMMARY.md
coverage_id: GB-28-06-admission
evidence: ["build/phase28/qualification-recovery/d334/workflow-admission.json", "build/phase28/qualification-recovery/d334/workflow-byte-comparison.json", "build/phase28/qualification-recovery/d334/preflight-intent-mutated.json", "build/phase28/qualification-recovery/d334/preflight-intent-wrong-tip.json"]

### 20. One dispatch and authenticated no-test preflight pass was recorded for the exact qualification revision.
expected: "One dispatch and authenticated no-test preflight pass was recorded for the exact qualification revision."
result: pass
source: automated
summary_file: 28-06-SUMMARY.md
coverage_id: GB-28-06-preflight
evidence: ["build/phase28/d340-candidate/build/phase28/qualification-recovery/preflight-d330/preflight-receipt.json", "build/phase28/d340-candidate/build/phase28/qualification-recovery/preflight-d330/preflight-intent.json"]

### 21. All four declared DMG continuation cuts and their omission controls pass in the exact-head installed suite.
expected: "All four declared DMG continuation cuts and their omission controls pass in the exact-head installed suite."
result: pass
source: automated
summary_file: 28-06-SUMMARY.md
coverage_id: GB-28-06-ppu-07
evidence: ["build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/final-receipt.json#continuation_results", "build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/suite-junit.xml"]

### 22. Both CGB software modes pass at the exact-head revision and preserve the pinned pre-change boundary.
expected: "Both CGB software modes pass at the exact-head revision and preserve the pinned pre-change boundary."
result: pass
source: automated
summary_file: 28-06-SUMMARY.md
coverage_id: GB-28-06-ppu-08
evidence: ["build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/final-receipt.json#cgb_results", "build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/reports/cgb-ppu-current.json"]

### 23. The unchanged legacy cost gate and the measured supplemental PPU Cachegrind workload both pass in the same hosted run.
expected: "The unchanged legacy cost gate and the measured supplemental PPU Cachegrind workload both pass in the same hosted run."
result: pass
source: automated
summary_file: 28-06-SUMMARY.md
coverage_id: GB-28-06-ppu-09
evidence: ["build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/final-receipt.json#legacy_perf_receipt", "build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/perf/phase28/perf/ppu-cost-receipt.json"]

### 24. The source-bound report and final verifier preserve the exact admitted corpus, software evidence classes, and v0.4 scope limits.
expected: "The source-bound report and final verifier preserve the exact admitted corpus, software evidence classes, and v0.4 scope limits."
result: pass
source: automated
summary_file: 28-06-SUMMARY.md
coverage_id: GB-28-06-ppu-10
evidence: ["28-EVIDENCE.md", "build/phase28/d340-candidate/build/phase28/qualification-recovery/d347-qualification/final-receipt.json#report_blob"]

### 25. The verified receipt preceded a protected product pull request that passed its required checks and squash-merged to main at the qualified tree.
expected: "The verified receipt preceded a protected product pull request that passed its required checks and squash-merged to main at the qualified tree."
result: pass
source: automated
summary_file: 28-06-SUMMARY.md
coverage_id: GB-28-06-protected-handoff
evidence: ["build/phase28/qualification-recovery/d334/product-pr-url.txt", "build/phase28/qualification-recovery/d334/main-protection.json", "build/phase28/qualification-recovery/d334/merged-main-source-projection.json"]

### 26. Task-owned keys, worktrees, and processes were removed while the authenticated evidence and its digests were retained.
expected: "Task-owned keys, worktrees, and processes were removed while the authenticated evidence and its digests were retained."
result: pass
source: automated
summary_file: 28-06-SUMMARY.md
coverage_id: GB-28-06-cleanup
evidence: ["build/phase28/qualification-recovery/d334/cleanup.json", "build/phase28/qualification-recovery/d334/evidence-manifest.json"]

### 27. The qualification route requires the native suite and cost jobs, authenticates their evidence, and preserves the exact native bytes in a private archive.
expected: "The qualification route requires the native suite and cost jobs, authenticates their evidence, and preserves the exact native bytes in a private archive."
result: pass
source: automated
summary_file: 28-07-SUMMARY.md
coverage_id: hosted-evidence-controls
evidence: ["build/phase28/gap-task3-evidence-attempt-scope/driver-offline.log", "build/phase28/gap-task3-evidence-attempt-scope/envelope.log", "build/phase28/gap-task3-evidence-attempt-scope/policy-ci.log"]

### 28. Current DMG continuation cuts, codec size invariants, deterministic input mutations, and model gates exercise the repaired fixtures.
expected: "Current DMG continuation cuts, codec size invariants, deterministic input mutations, and model gates exercise the repaired fixtures."
result: pass
source: automated
summary_file: 28-07-SUMMARY.md
coverage_id: state-continuation-and-codec
evidence: ["build/phase28/gap-task2/Testing/Temporary/LastTest.log"]

### 29. The built CGB harness matches the three pinned mode and speed traces, and rejects a build record from another checkout.
expected: "The built CGB harness matches the three pinned mode and speed traces, and rejects a build record from another checkout."
result: pass
source: automated
summary_file: 28-07-SUMMARY.md
coverage_id: cgb-boundary
evidence: ["build/phase28/gap-task3-evidence-attempt-scope/focused.junit.xml#cgb_ppu_boundary,cgb_ppu_boundary_controls"]

### 30. The fixed workload pins, corpus and release contracts, planning lane, and committed source report pass their focused controls.
expected: "The fixed workload pins, corpus and release contracts, planning lane, and committed source report pass their focused controls."
result: pass
source: automated
summary_file: 28-07-SUMMARY.md
coverage_id: qualification-inputs
evidence: ["build/phase28/gap-task3-evidence-attempt-scope/focused.junit.xml", "build/phase28/gap-task3-evidence-attempt-scope/configure-only.log", "build/phase28/gap-task3-evidence-attempt-scope/source-contract.log"]

## Summary

total: 30
passed: 30
issues: 0
pending: 0
skipped: 0
blocked: 0

## Gaps

[none]
