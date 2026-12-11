---
phase: "GB-26"
slug: "fetch-latched-dmg-pixels"
status: verified
threats_open: 0
asvs_level: 1
created: "2026-12-05"
updated: "2026-12-05"
---

# Phase GB-26 — Security

> Per-phase security contract: threat register, accepted risks, and audit trail.

## Trust Boundaries

| Boundary | Description | Data Crossing |
|-----------|-------------|---------------|
| Guest bus and PPU fetcher | Guest VRAM writes and the timeline-driven fetcher meet at explicit access and capture boundaries. | Guest writes, map/plane bytes, fetched pixels, and bounded private test injection |
| Core state and portable state codec | Untrusted serialized bytes are validated before they are applied to a live instance. | Profile identity, lengths, checksum, PPU stages/latches/FIFO, and owned memory |
| Test-only seams and installed API | White-box fetch injection and observation support tests but are not public consumer API. | Private declarations, CMake build/install products, and test calls |
| Evidence checker and source history | Source-bound reports convert committed test outputs into documented software claims. | Git revisions/blobs, fixed observations, mutant outcomes, and evidence metadata |
| Mutation harness and temporary builds | Compiled source-copy mutants run in bounded test-only workspaces. | Temporary source/build files, child output, exit status, and cleanup |

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Mitigation | Status |
|-----------|----------|-----------|----------|-------------|------------|--------|
| T-26-01 | Tampering | Portable state restore | high | mitigate | Validate identity, exact size, CRC, scalar fields and relations before applying state; checksum-correct hostile-state controls verify the destination and owned buffers remain unchanged (`src/core/gabbaboy.c:5305`; `tests/test_state_codec.c:233,262`). | closed |
| T-26-02 | Denial of service | Fetch stages and bounded FIFO | high | mitigate | Bound stages and ring capacity; refuse a blocked push before advancing; validate address domains (`src/core/gabbaboy.c:3684,3760,4660`). | closed |
| T-26-03 | Tampering | State descriptor inventory | medium | mitigate | Enforce consecutive descriptor order, exact census size and test-override isolation (`tests/scripts/verify-state-contract.py:301,319`; `tests/scripts/verify-state-mutants.py:134,147`). | closed |
| T-26-04 | Tampering | Fixed PPU observations | medium | mitigate | Parse exact samples and reject malformed, missing, duplicate, or wrong-pixel observations even when traces are unchanged (`tests/scripts/verify-ppu-fixtures.py:4235,4274,4295`). | closed |
| T-26-05 | Denial of service | Evidence subprocesses and source mutants | medium | mitigate | Bound child time/output, terminate and reap attributable children, require a clean baseline, and use scoped temporary storage (`tests/scripts/verify-ppu-fixtures.py:4414,4652`). | closed |
| T-26-06 | Tampering | Guest VRAM access and private injection | high | mitigate | Exercise a guest write during mode 3 and verify captured pixels remain; private injection validates profile, access kind and VRAM address, and installation exports public headers only (`tests/test_ppu.c:1289`; `src/core/gabbaboy.c:1381`; `CMakeLists.txt:255`). | closed |
| T-26-07 | Denial of service | Fine-scroll startup and partitioning | high | mitigate | Check all eight fine-scroll values and split-run equivalence; named startup and repeated-discard mutants are compiled and rejected (`tests/test_ppu.c:793,1060`; `tests/scripts/verify-ppu-fixtures.py:4822`). | closed |
| T-26-08 | Tampering | Startup state relation | high | mitigate | Reject output before startup completion and test both reachable capture cuts and impossible early output (`src/core/gabbaboy.c:5043`; `tests/test_state_codec.c:847,873`). | closed |
| T-26-09 | Repudiation | Modeled timing claims | low | mitigate | Label startup observations as DMG CPU B software timing and explicitly exclude equal-callback ordering (`tests/scripts/verify-ppu-fixtures.py:4202`; `tests/test_ppu.c:822`). | closed |
| T-26-10 | Tampering | Window source and cursor | high | mitigate | Validate active window source/cursor relations and test reachable continuation plus retained pixels (`src/core/gabbaboy.c:5011`; `tests/test_state_codec.c:950`; `tests/test_ppu.c:1542`). | closed |
| T-26-11 | Denial of service | Window restart and transfer completion | high | mitigate | Advance through bounded callbacks, retire BG work on window start, and require the expected completed-frame pixels (`src/core/gabbaboy.c:3884`; `tests/test_ppu.c:1542`). | closed |
| T-26-12 | Information disclosure | Per-instance fetch latches | high | mitigate | Keep latches on each machine instance; compare interleaved and isolated machines and deterministically interleave plane capture/push. The shared-latch source mutant is rejected by the current registered control (`src/core/gabbaboy.c:632`; `tests/test_ppu.c:960`; `tests/test_state_codec.c:665`; `tests/scripts/verify-ppu-fixtures.py:4829`). | closed |
| T-26-13 | Denial of service | FIFO progress and lifecycle | high | mitigate | Verify full/wrapped FIFO refusal, drain/enqueue progress and reset/LCD cleanup; named blocked-push, dropped-enqueue and stale-lifecycle mutants are registered (`tests/test_state_codec.c:500,574`; `tests/scripts/verify-ppu-fixtures.py:4831`). | closed |
| T-26-14 | Tampering | Profile-specific serialized domains | high | mitigate | Validate model-specific FIFO/scalar bounds, future stages and source relations; require inactive legacy-profile latches to remain zero (`src/core/gabbaboy.c:4657,4993,5024`; `tests/test_state_codec.c:764`). | closed |
| T-26-15 | Tampering | Public restore continuation cuts | high | mitigate | Require exact public restore cuts, field witnesses, nine positive baselines and semantic omission controls; reject missing/duplicate inventory (`tests/scripts/verify-state-forks.py:191,280,458`). | closed |
| T-26-16 | Repudiation | State-fork omission evidence | medium | mitigate | Bind source/spec/revision and cut inventory; reject setup/load failures and require an armed omission with its declared semantic discrepancy (`tests/scripts/verify-state-forks.py:332,344`). | closed |
| T-26-17 | Tampering | State compatibility decision | high | mitigate | Require exact base, one compatibility disposition and coupled 1/1 to 2/2 format/behavior tokens (`tests/scripts/verify-state-pins.py:402,406,413`). | closed |
| T-26-18 | Repudiation | Phase evidence ancestry | high | mitigate | Allowlist the exact continuation summary/revision, verify source/evidence ancestry and compare current relevant source bytes with the pinned continuation (`tests/scripts/verify-state-pins.py:251`). | closed |
| T-26-19 | Tampering | Phase evidence and model labels | medium | mitigate | Validate source identity and compatibility facts; negative controls reject missing families, changed digests/timestamps/tokens, model relabeling, forged historical passes and revision rebinding (`tests/scripts/verify-ppu-fixtures.py:3334,3433`). | closed |
| T-26-SC | Tampering | Build and checker dependencies | high | mitigate | The phase adds no dependency manifests or acquisition path; implementation remains C17/CMake/CTest and the evidence checkers use the Python standard library. | closed |

## Accepted Risks Log

No accepted risks.

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-12-05 | 20 distinct | 20 | 0 | gsd-security-auditor and orchestrator |

The read-only ASVS Level 1 audit inspected commit `097e30e600846871299d2d3ea7366a8e0d1f1108`. It found all declared mitigations present, no accepted or transferred risks, and no unregistered threat flags. The independent current-head PPU regression run passed all 33 selected CTests, including `ppu_fetch_mutant_controls`; that control rejected the shared-latch mutant. The build and tests did not execute an external ROM. These checks establish the declared software boundaries and negative controls, not hardware equivalence.

## Sign-Off

- [x] All declared threats have a disposition.
- [x] No accepted risks were declared.
- [x] `threats_open: 0` confirmed.
- [x] `status: verified` set in frontmatter.

**Approval:** verified 2026-12-05
