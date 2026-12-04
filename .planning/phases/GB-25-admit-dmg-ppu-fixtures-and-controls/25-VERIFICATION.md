---
phase: GB-25-admit-dmg-ppu-fixtures-and-controls
verified: 2026-12-04T08:35:27.585Z
status: passed
score: 13/13 must-haves verified
covered_files:
  - .gitignore
  - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-01-PLAN.md
  - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-01-SUMMARY.md
  - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-02-PLAN.md
  - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-02-SUMMARY.md
  - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-03-PLAN.md
  - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-03-SUMMARY.md
  - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-04-PLAN.md
  - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-04-SUMMARY.md
  - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-05-PLAN.md
  - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-05-SUMMARY.md
  - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-06-PLAN.md
  - .planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-06-SUMMARY.md
  - THIRD_PARTY_NOTICES.md
  - docs/ppu-corpus.md
  - fixtures/ppu/LICENSE.txt
  - fixtures/ppu/NOTICES.txt
  - fixtures/ppu/SOURCES.md
  - fixtures/ppu/manifest.json
  - tests/CMakeLists.txt
  - tests/data/state-forks.json
  - tests/expected-tests.txt
  - tests/scripts/reproduce-ppu-mooneye.sh
  - tests/scripts/verify-diagnostic-evidence.py
  - tests/scripts/verify-fixture-admission.py
  - tests/scripts/verify-no-phase-paths.py
  - tests/scripts/verify-planning-hygiene.py
  - tests/scripts/verify-planning-labels.py
  - tests/scripts/verify-ppu-fixtures.py
  - tests/scripts/verify-state-forks.py
  - tests/scripts/verify-workflow-policy-coverage.py
  - tests/test_ppu.c
  - tests/test_ppu_corpus.c
covered_digest: "v4:sha256:019c67165728dacad0c3f86656094bfdc45c2c295af955b92025bdf90e04f1ae"
behavior_unverified: 0
overrides_applied: 2
overrides:
  - must_have: "fixtures/ppu/manifest.json provides a fixed nine-case admission record"
    reason: "Owner-approved D-297 replaced the active nine-case scope with four pinned Mooneye cases and retained all five Mealybug cases as excluded history. The exact original nine-case record is preserved at fixtures/ppu/history/phase25-original-nine-case-manifest.json; the active manifest now has four eligible rows and five excluded rows."
    accepted_by: owner
    accepted_at: "2026-12-03T13:29:32-05:00"
  - must_have: "tests/scripts/reproduce-ppu-fixtures.sh provides an explicit pinned reproduction and compare command"
    reason: "Owner-approved D-297 replaced the original nine-case reproduction route with tests/scripts/reproduce-ppu-mooneye.sh for the four active cases. That script validates the pinned source closure, repeat-builds outputs, compares exact bytes, and does not modify ordinary inputs in compare mode."
    accepted_by: owner
    accepted_at: "2026-12-03T13:29:32-05:00"
---

# Phase 25: Admit DMG PPU Fixtures and Controls — Verification Report

**Phase Goal:** Developers can reproduce and interpret a fixed DMG PPU test corpus whose identities, rights, models, and result protocol are explicit.
**Verified:** 2026-12-04T08:35:27.585Z
**Status:** passed
**Re-verification:** No — initial goal-backward verification.

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Exactly four pinned Mooneye cases are active and eligible; all five Mealybug cases remain excluded with their rights/model reasons. | ✓ VERIFIED | Current-head admission check passes: four exact committed Mooneye payloads are eligible and five Mealybug cases are excluded. |
| 2 | Each active case has immutable source/helper, notice/rights, model, build-tool/recipe, payload, software protocol, and finite-budget identities before admission. | ✓ VERIFIED | Admission check at a17740ccb83a23cf67c673ab4e79ff4fa5ac12da passes against committed blobs. Manifest and SOURCES.md bind source closure, notices, WLA-DX, payload digests, protocol, half-dot caps, and 60-second wall caps. |
| 3 | The historical nine-case refusal remains visible as 0/9 evidence; unqualified cases cannot enter the active eligible set. | ✓ VERIFIED | 25-01 remains halted at 0/9; the original manifest is preserved under fixtures/ppu/history/. Current inventory still accounts for all nine IDs and only four can be eligible. Superseded original-plan artifacts are recorded as D-297 overrides. |
| 4 | Qualified inputs can be explicitly reproduced and checked for drift without ordinary tests rewriting fixtures. | ✓ VERIFIED | reproduce-ppu-mooneye.sh --compare reads the fixed manifest/source closure, repeats builds, and compares output digests without changing ordinary inputs. Two matching builds and exact byte comparison are recorded in Phase 25 validation. |
| 5 | The bounded runner preserves one row per active case, distinguishes all six outcomes, and cannot report success for missing or incorrect results. | ✓ VERIFIED | tests/test_ppu_corpus.c fixes the four IDs, validates ROM size/model, applies finite per-case half-dot caps, and emits distinct outcomes/nonzero exits. The Python parent bounds child time/output, reaps timed-out children, derives row totals, and publishes atomically. Runner, outcome, parser, report, and evidence controls passed in the final full suite. |
| 6 | Independent project-owned software expectations cover fetch/scroll, window, object, palette/priority, and boundary behavior, and reject changed observations. | ✓ VERIFIED | tests/test_ppu.c creates known scenes and emits samples. Separate Python expected-pixel/timeline values cover these behaviors; mutation controls reject changed pixels/timestamps. |
| 7 | The existing CPU/timer-only Mooneye admission contract and core/CGB/v0.4 behavior boundaries remain intact. | ✓ VERIFIED | Current-head boundary check passed against pre-Phase-25 base 8c6a7be351476d9f757ecb99626b2aeba4467e7a and reports the existing CPU/timer verifier passed. |
| 8 | Historical D-209 source/notice alternatives remain byte-pinned while Phase 25 notice/checker changes have causal refusals. | ✓ VERIFIED | The six focused immutable-source tests and changed-byte negatives passed as recorded in 25-VALIDATION.md; the security audit found no open threats. |
| 9 | Source archives include selected PPU inputs/notices, installed consumer packages exclude them, and ordinary tests/builds stay offline. | ✓ VERIFIED | Plan 25-04 archive/install and offline checks passed. CMake builds the runner without registering the external corpus as a CTest. |
| 10 | The actual corpus report retains exact input, core, runner, budget, row, output, and process-status identities, including the original nonzero result. | ✓ VERIFIED | The one run at implementation 9e7458fdf93b458786cc3b2abf35aa74cb0f75f1 was 4/4 eligible and executed, 0/4 passed: two timeouts and two source-signature failures. Current-head evidence check passed and confirmed a complete non-pass observation; baseline SHA-256 is 0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3. The corpus was not rerun. |
| 11 | Reports distinguish Mooneye author-attested expectations, project-owned controls, and GabbaBoy software results, and preserve exclusions/failures. | ✓ VERIFIED | docs/ppu-corpus.md, fixtures/ppu/SOURCES.md, 25-EVIDENCE.md, and 25-BASELINE.json distinguish evidence classes and make no hardware, image-oracle, or broad compatibility claim. |
| 12 | Planning/state-fork integration treats PPU cases as metadata and leaves the existing continuation matrix unchanged. | ✓ VERIFIED | Plan 25-06 inventory controls report four active payloads, five exclusions, no PPU scheduling/execution, and the existing 153 continuation cases. |
| 13 | Every configured ordinary test passes independently of the non-pass renderer observation. | ✓ VERIFIED | The final suite at implementation head 6968b422d550be35e01f32dafcfcc5c5a6903cad recorded 1,958 passed, 0 failed, 0 not run. No source/test code changed after that head; current admission, evidence, and boundary checks also pass. |

**Score:** 13/13 truths verified (0 present, behavior-unverified).

The 0/4 renderer pass result is not a renderer qualification, but it does not block this phase. Phase 25 establishes a fixed corpus, bounded truthful runner, and independent controls; D-297 and the acceptance criteria require actual failures/timeouts to remain visible. Renderer changes belong to later phases.

## Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| fixtures/ppu/manifest.json, fixtures/ppu/SOURCES.md, notices, four committed Mooneye ROMs | Exact identities and qualification evidence | ✓ VERIFIED | Current-head immutable admission check validates active membership, source/helper closure, rights, model, tool, protocol, limits, and payload digests. |
| fixtures/ppu/history/phase25-original-nine-case-manifest.json | Original audit input | ✓ VERIFIED | Preserves the original nine-case route; 25-01 still records its 0/9 halt. |
| tests/scripts/verify-ppu-fixtures.py | Admission, runner, report, evidence, and boundary checks | ✓ VERIFIED | Substantive checker wired to CMake controls and explicit production commands. |
| tests/scripts/reproduce-ppu-mooneye.sh | Four-case pinned repeat-build and compare | ✓ VERIFIED | Reads manifest/closure and compares exact outputs without changing ordinary inputs. |
| tests/scripts/reproduce-ppu-fixtures.sh | Original nine-case reproduction artifact | ✓ PASSED (override) | Absent because D-297 superseded that route. |
| tests/test_ppu_corpus.c | Bounded DMG-CPU-B process runner | ✓ VERIFIED | Fixed IDs, finite limits, marker protocol, exact failure classes and nonzero exits. |
| tests/test_ppu.c, tests/CMakeLists.txt | Independent controls and build/test wiring | ✓ VERIFIED | Owned outputs are checked against separate expectations; CMake builds the runner and registers controls without running the corpus. |
| docs/ppu-corpus.md, 25-EVIDENCE.md, 25-BASELINE.json | Reproduction instructions and honest one-shot results | ✓ VERIFIED | Identity-bound report passes current evidence checking; the original nonzero process outcome is retained. |
| verify-diagnostic-evidence.py, verify-workflow-policy-coverage.py | Exact Phase 25/historical D-209 bytes and negative controls | ✓ VERIFIED | Focused source controls pass with byte pins and changed-byte refusals. |
| verify-state-forks.py, state-forks.json, planning-label/hygiene/path checkers, expected-tests.txt | Metadata-only inventory and repository integration | ✓ VERIFIED | PPU cases are not scheduled for continuation execution; the 153-case matrix and suite inventory remain accounted for. |
| 25-VALIDATION.md | Focused/full validation history and failure chronology | ✓ VERIFIED | Distinguishes earlier failed suite from final pass, preserves the one-shot baseline, and records immutable checks. |
| fixtures/ppu/manifest.json as a fixed nine-case admission record | Original plan artifact | ✓ PASSED (override) | Current manifest uses four active plus five excluded; exact original bytes are preserved under fixtures/ppu/history/. |

**Artifacts:** all current artifacts verified; two superseded original-plan artifacts are covered by D-297 overrides.

## Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| verify-ppu-fixtures.py | fixtures/ppu/manifest.json | Immutable admission/evidence reads | ✓ WIRED | Current-head admission and evidence checks pass. |
| reproduce-ppu-mooneye.sh | fixtures/ppu/manifest.json | Repeat-build and byte comparison | ✓ WIRED | Script loads the fixed manifest and source closure and validates the four exact IDs. |
| verify-ppu-fixtures.py | test_ppu_corpus.c | CMake-built executable passed to --run | ✓ WIRED | CMake builds the target; CLI invokes it with fixed case/ROM arguments and bounded child execution. |
| tests/CMakeLists.txt | verify-ppu-fixtures.py | Named protocol/evidence/pixel controls | ✓ WIRED | CTest entries call production CLI paths; final full-suite evidence includes them. |
| tests/test_ppu.c | verify-ppu-fixtures.py | Owned observations checked against independent expected values | ✓ WIRED | C emits observations; Python compares exact samples and rejects mutations. |
| verify-ppu-fixtures.py | 25-BASELINE.json | Fixed phase path read from immutable Git blob | ✓ WIRED | The checker uses a fixed path and current-head evidence check passes. |
| docs/ppu-corpus.md | fixtures/ppu/manifest.json | Markdown link and inventory | ✓ WIRED | Direct link is present. |
| verify-ppu-fixtures.py | CMakeLists.txt | Archive/install verification | ✓ WIRED | Plan 25-04 packaging controls passed. |
| verify-diagnostic-evidence.py | verify-fixture-admission.py | Exact checker/notice alternative pins | ✓ WIRED | Focused immutable-source controls passed. |
| verify-planning-labels.py | tests/CMakeLists.txt | Configured test argv/labels | ✓ WIRED | Plan 25-06 controls check the actual CTest inventory. |
| verify-state-forks.py | fixtures/ppu/manifest.json | Metadata inventory, excluded from scheduling | ✓ WIRED | Inventory controls confirm the manifest is metadata only. |

Some plan links cross a CMake target or emitted observation, so the GSD direct-reference checker could not prove the connection by looking for a direct filename reference. I traced the calls and data through the configured test entries and production CLI.

## Data-Flow Trace (Level 4)

| Artifact | Data | Source | Real data | Status |
|----------|------|--------|-----------|--------|
| --run | Committed ROM → bounded DMG-CPU-B child → JSON rows → atomic report | Fixture bytes, emulator core, child result markers | Yes | ✓ FLOWING |
| --check-evidence | Manifest/source/runner/baseline/process fields | Git blobs at exact revisions | Yes | ✓ FLOWING |
| Owned controls | Test scenes → sampled pixels/timing → separate expected tuples | test_ppu.c plus fixed Python expectations | Yes | ✓ FLOWING |

## Behavioral Spot-Checks

| Behavior | Command/evidence | Result | Status |
|----------|------------------|--------|--------|
| Four-case admission and exclusions | --check-admission --rev a17740ccb83a23cf67c673ab4e79ff4fa5ac12da | 4/4 eligible, five excluded | ✓ PASS |
| Baseline/report truthfulness (no replay) | --check-evidence --rev a17740ccb83a23cf67c673ab4e79ff4fa5ac12da | 4/4 eligible/executed, 0/4 passed, complete non-pass record | ✓ PASS |
| Preserved CPU/timer/core/CGB/v0.4 boundaries | --check-boundaries --rev a17740ccb83a23cf67c673ab4e79ff4fa5ac12da | All declared boundaries match | ✓ PASS |
| Complete ordinary suite | Recorded ctest --preset phase1 --output-on-failure --no-tests=error at 6968b422 | 1,958 passed, 0 failed, 0 not run; not repeated | ✓ PASS |

No ROM was run in this verification pass. Current-head checks read committed evidence only.

## Probe Execution

No probe scripts are declared by the Phase 25 plans; not applicable.

## Requirements Coverage

| Requirement | Source plans | Status | Evidence |
|-------------|--------------|--------|----------|
| PPU-01 | 25-02, 25-04, 25-05 | ✓ SATISFIED | Four admitted fixtures have source, rights/notices, tool, model, protocol, budget and payload evidence. REQUIREMENTS.md remains Pending until the approved native phase-completion transition. |
| PPU-02 | 25-02, 25-03, 25-05, 25-06 | ✓ SATISFIED | Four-row protocol, exact denominators, outcome distinctions, negative controls and truthful non-pass evidence are verified. Tracker status remains Pending until the native transition. |

**Coverage:** 2/2 in-repository requirements satisfied; project tracking awaits protected handoff and native phase transition.

## Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| — | — | None in the Phase 25 implementation files | — | No unresolved source/test debt markers or placeholder behavior found. Historical summaries retain their completion-time notes. |

## Human Verification Required

None — source, rights, model, runner, package, and test claims are established by pinned records and automated checks. A gameplay observation would not establish these claims.

## Gaps Summary

No in-repository Phase 25 goal gaps remain. The 0/4 pass result is a non-pass renderer observation (two timeouts, two source-signature failures), as required. The ROADMAP.md and REQUIREMENTS.md lifecycle fields still show pre-completion progress; the native phase transition must reconcile them after protected PR review and required checks. This report does not claim that external handoff is complete.

---

_Verified: 2026-12-04T08:35:27.585Z_  
_Verifier: the agent (gsd-verifier)_
