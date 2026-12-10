---
phase: "GB-25"
slug: "admit-dmg-ppu-fixtures-and-controls"
status: verified
threats_open: 0
asvs_level: 1
created: "2026-12-04"
updated: "2026-12-04"
---

# Phase GB-25 — Security

> Per-phase security contract: threat register, accepted risks, and audit trail.

## Trust Boundaries

| Boundary | Description | Data Crossing |
|-----------|-------------|---------------|
| Upstream source to repository inputs | Pinned external source/helper files and their notices are admitted through a fixed, immutable inventory. | Source blobs, license notices, manifests, ROM bytes, and model claims |
| Test runner to durable result claims | Bounded child output and exit status become a ledger and public reproduction/evidence statements. | Per-case result markers, time/resource usage, report rows, hashes, and evidence-class labels |
| Source archive to consumer installation | Test-only fixtures and builders may appear in source archives but must not leak into installed core products. | Archive members, install prefix contents, manifests, and paths |
| Planning inventory to continuation execution | PPU identity metadata is visible to planning and verification checks but excluded from the state-fork runnable inventory. | Manifest identities and bounded metadata; no PPU ROM execution rows |
| Trusted build/reproduction tools to fixture outputs | Explicit pinned tools produce checked inputs; manifest data is not executed as shell code. | Tool source, recipe arguments, temporary outputs, and byte digests |

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Mitigation | Status |
|-----------|----------|-----------|----------|-------------|------------|--------|
| T-25-01 | Tampering | Admission manifest and qualification claims | high | mitigate | Fixed active/excluded identities, source/rights/model bindings, immutable payload hashes, and causal refusals; `verify-ppu-fixtures.py:348,370,573,1061` | closed |
| T-25-02 | Denial of service | JSON and reproduction subprocesses | high | mitigate | Pre-read size caps, bounded Git reads, finite subprocess waits, and process-group cleanup; `verify-ppu-fixtures.py:30,193,261,863`; `reproduce-ppu-mooneye.sh:278` | closed |
| T-25-03 | Elevation of privilege | Fixture paths and build recipe | high | mitigate | Reject unsafe paths and non-regular blobs; enforce exact candidate paths and fixed recipe arguments; `verify-ppu-fixtures.py:237,261,863,944` | closed |
| T-25-04 | Tampering | Reproduced and admitted fixture bytes | high | mitigate | Immutable source/tool pins, exact four-case active list, five-case refusal list, output digest comparisons, and mutation controls; `verify-ppu-fixtures.py:48,348,573`; `reproduce-ppu-mooneye.sh` | closed |
| T-25-05 | Denial of service | PPU corpus runner | high | mitigate | Per-case half-dot and wall-clock caps, bounded output/ledger, timeout termination and reaping, atomic publication; `test_ppu_corpus.c:27`; `verify-ppu-fixtures.py:2149,2172,2431,2438` | closed |
| T-25-06 | Tampering | Result protocol and independent software expectations | high | mitigate | Strict row-derived report validation, separate evidence classes, fixed expected records, and causal output mutations; `verify-ppu-fixtures.py:2455,3172,3269,3331,3346`; `test_ppu.c:318` | closed |
| T-25-07 | Denial of service | Report parsing and child execution | high | mitigate | Pre-read/report/output caps, bounded execution, timeout/reaping controls, and finite CTest timeouts; `verify-ppu-fixtures.py:863,2172,2455,3046,3152,3172`; `tests/CMakeLists.txt:937` | closed |
| T-25-08 | Tampering | Source archive and consumer install | high | mitigate | Compare every archive member with committed bytes, verify actual install tree against the product allowlist, and reject missing notices or leaked fixtures; `verify-ppu-fixtures.py:1395,1413,1468,1557,1646` | closed |
| T-25-09 | Elevation of privilege | Archive member and install-prefix paths | high | mitigate | Validate archive paths/types/duplicates and bounds without extracting untrusted paths; reject linked or pre-existing install-prefix paths; `verify-ppu-fixtures.py:1413,1538` | closed |
| T-25-10 | Tampering | Baseline ledger and public result claims | high | mitigate | Bind immutable implementation/input identity, exact rows/counts, raw process statuses, outcomes, exclusions, and evidence-class claims; causal mutations reject false success; `verify-ppu-fixtures.py:2602,2740,2810`; corpus runner remains build-only at `tests/CMakeLists.txt:957` | closed |
| T-25-11 | Tampering | Historical notice and trusted-checker alternatives | high | mitigate | Pin exact notice/checker bytes, allow only the fixed two-row overlay, preserve historical alternatives, and reject unrelated changes; `verify-diagnostic-evidence.py:37,970,1012,1023,1555`; `verify-workflow-policy-coverage.py:276` | closed |
| T-25-12 | Elevation of privilege | Planning labels and continuation metadata | high | mitigate | Classify exact interpreter/script/mode/argument shapes, conservatively treat unknown forms, and validate bounded hash-pinned metadata without scheduling PPU ROMs; `verify-planning-labels.py:121,250`; `verify-state-forks.py:194,450,1232` | closed |
| T-25-13 | Repudiation | Compatibility disposition and evidence history | high | mitigate | Match the exact immutable base, before/after golden digests, and release tokens; preserve distinct failed-suite and passing-suite chronology; `verify-state-pins.py:250`, `tests/data/state-compatibility.json:147`, `verify-ppu-fixtures.py:2602` | closed |
| T-25-SC | Tampering | Build and reproduction dependencies (Plans 25-01 through 25-06) | high | mitigate | Use the existing C17/standard-library stack and pin the explicit WLA-DX source/build inputs; no package-manager install path was introduced. The six repeated declarations are consolidated here. | closed |

*Status: open · closed · open — below high threshold (non-blocking)*
*Severity ordering: critical > high > medium > low; only open threats at or above `block_on: high` count toward `threats_open`.*

## Accepted Risks Log

No accepted risks.

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-12-04 | 14 distinct (19 register entries) | 14 | 0 | gsd-security-auditor and orchestrator |

The read-only ASVS L1 audit covered commit `39b73900c4a296a37187d7a0fd038077af7e05bc`. All declared mitigations were present; no summary threat flags were unregistered. Fresh byte inspection confirmed the retained baseline is 6,828 bytes with SHA-256 `0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3`: four eligible and executed cases, zero passes, two timeouts, and two failures. This audit did not run ROMs, builds, or test suites and does not qualify the renderer.

## Sign-Off

- [x] All declared threats have a disposition.
- [x] No accepted risks were declared.
- [x] `threats_open: 0` confirmed.
- [x] `status: verified` set in frontmatter.

**Approval:** verified 2026-12-04
