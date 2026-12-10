---
status: complete
phase: GB-25-admit-dmg-ppu-fixtures-and-controls
source: 25-01-SUMMARY.md, 25-02-SUMMARY.md, 25-03-SUMMARY.md, 25-04-SUMMARY.md, 25-05-SUMMARY.md, 25-06-SUMMARY.md
started: 2026-12-04T07:48:08.260775+00:00
updated: 2026-12-04T07:48:08.260775+00:00
---

## Automated Evidence

# Phase 25 Automated Closure Evidence

This phase's acceptance evidence is available from committed fixture identities, source and notice records, production runner/report controls, independently authored software pixel/timeline controls, package/offline checks, immutable boundary checks, and the complete ordinary CTest suite. The evidence is generated from each plan summary's passing machine-checkable references; no owner gameplay check is required for these source, rights, model, and repository claims.

The one-shot Mooneye corpus observation is not a renderer pass: 4/4 cases were eligible and executed, with two timeouts, two reported failures, and zero passes. Its raw ledger is preserved at `25-BASELINE.json` with SHA-256 `0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3`. No ROM rerun occurred. The five Mealybug cases remain excluded, and the original Plan 25-01 0/9 halt remains historical.

After the reserved integration corrections, configure and build passed and the complete ordinary suite passed at implementation head `6968b422d550be35e01f32dafcfcc5c5a6903cad`: 1,958 passed, zero failed, and zero not run. This suite result covers repository controls and regressions; it does not change the separate 0/4 renderer result. Immutable CPU/timer/core, CGB, and v0.4 boundaries were checked and retained.

The generated `25-UAT.md` records automated coverage for all plan-summary coverage entries. It is not a manual gameplay report and does not promote software expectations to hardware evidence.

## Current Test

[testing complete]

## Tests

### 1. Fixed inventory audit and hostile-input controls refuse missing or unqualified source evidence while preserving all nine IDs.
expected: "Fixed inventory audit and hostile-input controls refuse missing or unqualified source evidence while preserving all nine IDs."
result: pass
source: automated
summary_file: 25-01-SUMMARY.md
coverage_id: D1
evidence: ["python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission", "ctest --test-dir /private/tmp/gabbaboy-gb25-01.euUT23/cmake --output-on-failure -R '^ppu_protocol_admission_controls$'"]

### 2. The immutable historical audit records the original nine-case source gate at 0/9 and preserves its refusal without treating it as admission; this checks the recorded halt and does not re-adjudicate rights or hardware behavior.
expected: "The immutable historical audit records the original nine-case source gate at 0/9 and preserves its refusal without treating it as admission; this checks the recorded halt and does not re-adjudicate rights or hardware behavior."
result: pass
source: automated
summary_file: 25-01-SUMMARY.md
coverage_id: D2
evidence: ["python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission --candidate-root . --stage source (expected exit 1; 0/9 source-qualified)", "python3 -I tests/scripts/verify-ppu-fixtures.py --audit --rev 73fd983b0954bfc98485791414a0cf44e15f33cb --report <task-temp>/ppu-audit.json (expected exit 1; 0/9 eligible)", "25-01-SUMMARY.md remains status: halted; its immutable audit record preserves all nine identities and reports required=9, source_qualified=0, eligible=0."]

### 3. Only four pinned Mooneye timing cases are active; the five Mealybug image cases remain separate exclusions with their unresolved reasons preserved.
expected: "Only four pinned Mooneye timing cases are active; the five Mealybug image cases remain separate exclusions with their unresolved reasons preserved."
result: pass
source: automated
summary_file: 25-02-SUMMARY.md
coverage_id: D1
evidence: ["python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-admission --candidate-root . --stage source", "python3 -I tests/scripts/verify-ppu-fixtures.py --check-admission --rev 7549c348c8dfc24d7aeb7665f0907295b63ff732"]

### 4. The four admitted ROM files have pinned source and notices, deterministic repeat-build evidence, and recorded sizes and SHA-256 digests.
expected: "The four admitted ROM files have pinned source and notices, deterministic repeat-build evidence, and recorded sizes and SHA-256 digests."
result: pass
source: automated
summary_file: 25-02-SUMMARY.md
coverage_id: D2
evidence: ["bash tests/scripts/reproduce-ppu-mooneye.sh --self-test-recipe", "bash tests/scripts/reproduce-ppu-mooneye.sh --candidate-repeat-check", "bash tests/scripts/reproduce-ppu-mooneye.sh --compare"]

### 5. A bounded offline runner validates admission and publishes truthful per-case results; owned controls prove full-signature success and reject a changed signature.
expected: "A bounded offline runner validates admission and publishes truthful per-case results; owned controls prove full-signature success and reject a changed signature."
result: pass
source: automated
summary_file: 25-02-SUMMARY.md
coverage_id: D3
evidence: ["cmake --preset phase1 && cmake --build --preset phase1 --target test_ppu_corpus", "python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-runner-tracer --runner build/tests/test_ppu_corpus", "python3 -I tests/scripts/verify-fixture-admission.py --self-test", "python3 -I tests/scripts/verify-fixture-admission.py --check-repository --repo-root .", "python3 -I tests/scripts/verify-ppu-fixtures.py --check-admission --rev 7549c348c8dfc24d7aeb7665f0907295b63ff732"]

### 6. Production-path controls distinguish all required result classifications, timeout paths, and retained row identities.
expected: "Production-path controls distinguish all required result classifications, timeout paths, and retained row identities."
result: pass
source: automated
summary_file: 25-03-SUMMARY.md
coverage_id: production-outcome-controls
evidence: ["ctest --preset phase1 --output-on-failure --no-tests=error -R '^ppu_protocol_(runner|outcome)_controls$'"]

### 7. Strict parser and publication controls reject malformed, vacuous, inconsistent, and partially published reports.
expected: "Strict parser and publication controls reject malformed, vacuous, inconsistent, and partially published reports."
result: pass
source: automated
summary_file: 25-03-SUMMARY.md
coverage_id: strict-report-controls
evidence: ["python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-protocol and CTest ppu_protocol_parser_controls/ppu_protocol_report_controls"]

### 8. Hand-derived pixel and boundary observations pass and causal mutations are rejected.
expected: "Hand-derived pixel and boundary observations pass and causal mutations are rejected."
result: pass
source: automated
summary_file: 25-03-SUMMARY.md
coverage_id: owned-pixel-and-timeline-controls
evidence: ["python3 -I tests/scripts/verify-ppu-fixtures.py --self-test-owned-controls --ppu-runner build/tests/test_ppu", "ctest --preset phase1 --output-on-failure --no-tests=error -R '^ppu_owned_(pixel|boundary)_controls$'"]

### 9. Configure-time admission still recognizes exactly the existing three changed files against the pinned baseline.
expected: "Configure-time admission still recognizes exactly the existing three changed files against the pinned baseline."
result: pass
source: automated
summary_file: 25-03-SUMMARY.md
coverage_id: fixture-admission-integrity
evidence: ["cmake --preset phase1; PASS fixture admission against baseline 7cc6495e64f3645caa120e7458f754585b788985"]

### 10. The source archive contains the four admitted PPU ROMs and their manifest, notice, source, and PPU reproduction evidence with exact committed bytes.
expected: "The source archive contains the four admitted PPU ROMs and their manifest, notice, source, and PPU reproduction evidence with exact committed bytes."
result: pass
source: automated
summary_file: 25-04-SUMMARY.md
coverage_id: D1
evidence: ["python3 -I tests/scripts/verify-ppu-fixtures.py --check-packaging --rev 54f338671f36ec2a8c7fbbdd31ff042dacfe1bf8 --build-dir build --install-prefix build/ppu/packaging-install"]

### 11. A real consumer install contains only the existing allowed core products, with no PPU inputs, builders, or test binaries.
expected: "A real consumer install contains only the existing allowed core products, with no PPU inputs, builders, or test binaries."
result: pass
source: automated
summary_file: 25-04-SUMMARY.md
coverage_id: D2
evidence: ["Committed-candidate packaging check: 13 archive files, 19 installed files; ppu_protocol_packaging_controls passed."]

### 12. The isolated configure, consumer build, and named controls succeed while network commands and assemblers are rejected and Python sockets are denied recursively.
expected: "The isolated configure, consumer build, and named controls succeed while network commands and assemblers are rejected and Python sockets are denied recursively."
result: pass
source: automated
summary_file: 25-04-SUMMARY.md
coverage_id: D3
evidence: ["ppu_protocol_offline_controls; nested packaging and boundary CTests passed inside the isolated offline build."]

### 13. CPU/timer verifier inputs, core/public API, CGB sources, and protected v0.4 records retain their immutable baseline identity; excluded Mealybug payload promotion is rejected.
expected: "CPU/timer verifier inputs, core/public API, CGB sources, and protected v0.4 records retain their immutable baseline identity; excluded Mealybug payload promotion is rejected."
result: pass
source: automated
summary_file: 25-04-SUMMARY.md
coverage_id: D4
evidence: ["python3 -I tests/scripts/verify-ppu-fixtures.py --check-boundaries --rev 54f338671f36ec2a8c7fbbdd31ff042dacfe1bf8", "ppu_protocol_boundary_controls and verify-fixture-admission.py --self-test-ppu-boundary"]

### 14. Exactly the four pinned Mooneye cases have complete source, notice, model, build, ROM, runner, and finite-budget identities, and each has one retained execution row; the five Mealybug cases remain excluded.
expected: "Exactly the four pinned Mooneye cases have complete source, notice, model, build, ROM, runner, and finite-budget identities, and each has one retained execution row; the five Mealybug cases remain excluded."
result: pass
source: automated
summary_file: 25-05-SUMMARY.md
coverage_id: exact-admission-and-run
evidence: ["verify-ppu-fixtures.py --check-admission at the producing revision; immutable --check-evidence at 6968b422d550be35e01f32dafcfcc5c5a6903cad.", "25-BASELINE.json and 25-EVIDENCE.md bind the four admitted rows and five separate exclusions to the exact source, payload, model, build, runner, and budgets."]

### 15. All four actual software outcomes and raw process statuses are retained as a complete non-pass observation; report validation does not turn the result into a renderer pass.
expected: "All four actual software outcomes and raw process statuses are retained as a complete non-pass observation; report validation does not turn the result into a renderer pass."
result: pass
source: automated
summary_file: 25-05-SUMMARY.md
coverage_id: honest-renderer-observation
evidence: ["verify-ppu-fixtures.py --check-evidence and --check-boundaries at implementation head 6968b422d550be35e01f32dafcfcc5c5a6903cad.", "Immutable baseline SHA-256 0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3; actual corpus and report-check exits are both 1, with two timeouts, two failures, and zero passes."]

### 16. Project-owned pixel/timeline and protocol controls remain distinct from the author-attested corpus, and all ordinary repository regressions pass after the reserved integration gap fixes.
expected: "Project-owned pixel/timeline and protocol controls remain distinct from the author-attested corpus, and all ordinary repository regressions pass after the reserved integration gap fixes."
result: pass
source: automated
summary_file: 25-05-SUMMARY.md
coverage_id: independent-controls-and-integration
evidence: ["Plan 25-03 protocol, owned-pixel, owned-boundary, and mutation controls; Plan 25-06 focused notice, planning, state-fork, and compatibility controls passed.", "ctest --preset phase1 --output-on-failure --no-tests=error at 6968b422d550be35e01f32dafcfcc5c5a6903cad: 1,958 passed, 0 failed, 0 not run.", "verify-ppu-fixtures.py --check-boundaries at 6968b422d550be35e01f32dafcfcc5c5a6903cad; CPU/timer/core, CGB, and v0.4 boundaries retained."]

### 17. Historical D-209 inputs and the exact Phase 25 notice/checker alternatives retain byte pins and causal refusals.
expected: "Historical D-209 inputs and the exact Phase 25 notice/checker alternatives retain byte pins and causal refusals."
result: pass
source: automated
summary_file: 25-06-SUMMARY.md
coverage_id: D1
evidence: ["Focused immutable-source CTests: v02_support_ledger, v02_support_ledger_controls, release_lifecycle_post_tag_recovery_controls, phase22_evidence_contract, phase22_evidence_controls, workflow_policy_coverage_controls; 6/6 passed."]

### 18. Planning labels follow exact PPU runtime modes, and active executing v0.5 state receives the same retained-v0.4 checks.
expected: "Planning labels follow exact PPU runtime modes, and active executing v0.5 state receives the same retained-v0.4 checks."
result: pass
source: automated
summary_file: 25-06-SUMMARY.md
coverage_id: D2
evidence: ["planning_labels, planning_labels_controls, plan_cap, planning_hygiene_controls, and state_fork_inventory_controls; 5/5 passed.", "verify-no-phase-paths.py --check --report and --self-test; verify-planning-labels.py --self-test; 21 path-lint controls and 50 label controls passed."]

### 19. The four PPU ROM identities and five exclusions are validated as metadata without entering the state-fork execution work list.
expected: "The four PPU ROM identities and five exclusions are validated as metadata without entering the state-fork execution work list."
result: pass
source: automated
summary_file: 25-06-SUMMARY.md
coverage_id: D3
evidence: ["state_fork_inventory_controls: four active, five excluded, seven negative controls; continuation remains 153.", "Complete state_fork_ CTest dependency chain: 38/38 passed."]

### 20. The documented 0.4.0 compatibility base is used while the original non-pass PPU result and its immutable boundaries remain unchanged.
expected: "The documented 0.4.0 compatibility base is used while the original non-pass PPU result and its immutable boundaries remain unchanged."
result: pass
source: automated
summary_file: 25-06-SUMMARY.md
coverage_id: D4
evidence: ["state_pin_planning, state_portable_pins, and state_fork_inventory_controls; 3/3 passed after configuring with base 6c3ffafb0976e5832863976b1bc1786c88c33753.", "verify-ppu-fixtures.py --check-evidence and --check-boundaries passed at implementation head 6968b422d550be35e01f32dafcfcc5c5a6903cad.", "ctest --preset phase1 --output-on-failure --no-tests=error; 1,958 passed, 0 failed, 0 not run, exit 0."]

## Summary

total: 20
passed: 20
issues: 0
pending: 0
skipped: 0
blocked: 0

## Gaps

[none]
