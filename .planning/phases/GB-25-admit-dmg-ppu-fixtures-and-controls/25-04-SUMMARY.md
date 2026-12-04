---
phase: GB-25-admit-dmg-ppu-fixtures-and-controls
plan: "04"
subsystem: testing
tags: [ppu-fixtures, source-archive, install-boundary, offline-build, mooneye]

requires:
  - phase: GB-25-admit-dmg-ppu-fixtures-and-controls
    provides: Four immutable, admitted PPU ROMs and production runner/report controls from Plans 25-02 and 25-03
provides:
  - Exact source archive and consumer installation boundary checks
  - Offline configure/build controls with recursive Python socket denial
  - Immutable CPU/timer, core, CGB, and v0.4 preservation controls
affects: [Plan 25-05, fixture-admission, packaging, offline-builds]

actuals:
  tokens: 12628
  tasks: 2
  commits: 5
  plan_head_before: afc96630b2222d07288f88bac67389d293aced27
  plan_head_after: 54f338671f36ec2a8c7fbbdd31ff042dacfe1bf8

tech-stack:
  added: []
  patterns: [Immutable Git blob identity checks, task-owned install prefix, rejecting command shims, recursive Python socket denial]

key-files:
  created: []
  modified:
    - tests/scripts/verify-ppu-fixtures.py
    - tests/scripts/verify-fixture-admission.py
    - tests/CMakeLists.txt
    - tests/expected-tests.txt

key-decisions:
  - "Bind archive and install evidence to a full resolved commit and the configured build tree's exact consumer product allowlist."
  - "Describe offline evidence narrowly: rejecting command shims plus recursive Python socket denial prove these build/test paths do not use the blocked routes."
  - "Keep PPU-01 and PPU-02 pending; Plan 25-05 owns actual external ROM execution."

patterns-established:
  - "Source archive checks compare each bounded member with its immutable Git blob without extracting the archive."
  - "Preservation checks compare immutable path, mode, and object identities and reject dirty or untracked protected worktree paths."

requirements-completed: []

coverage:
  - id: D1
    description: "The source archive contains the four admitted PPU ROMs and their manifest, notice, source, and PPU reproduction evidence with exact committed bytes."
    verification:
      - kind: integration
        ref: "python3 -I tests/scripts/verify-ppu-fixtures.py --check-packaging --rev 54f338671f36ec2a8c7fbbdd31ff042dacfe1bf8 --build-dir build --install-prefix build/ppu/packaging-install"
        status: pass
    human_judgment: false
  - id: D2
    description: "A real consumer install contains only the existing allowed core products, with no PPU inputs, builders, or test binaries."
    verification:
      - kind: integration
        ref: "Committed-candidate packaging check: 13 archive files, 19 installed files; ppu_protocol_packaging_controls passed."
        status: pass
    human_judgment: false
  - id: D3
    description: "The isolated configure, consumer build, and named controls succeed while network commands and assemblers are rejected and Python sockets are denied recursively."
    verification:
      - kind: integration
        ref: "ppu_protocol_offline_controls; nested packaging and boundary CTests passed inside the isolated offline build."
        status: pass
    human_judgment: false
  - id: D4
    description: "CPU/timer verifier inputs, core/public API, CGB sources, and protected v0.4 records retain their immutable baseline identity; excluded Mealybug payload promotion is rejected."
    verification:
      - kind: integration
        ref: "python3 -I tests/scripts/verify-ppu-fixtures.py --check-boundaries --rev 54f338671f36ec2a8c7fbbdd31ff042dacfe1bf8"
        status: pass
      - kind: integration
        ref: "ppu_protocol_boundary_controls and verify-fixture-admission.py --self-test-ppu-boundary"
        status: pass
    human_judgment: false

duration: 40min
completed: 2026-12-03
status: complete
---

# Phase 25 Plan 04: Packaging and Offline Boundary Summary

**Committed source archives retain the exact PPU fixture evidence while consumer installs stay limited to core products, and offline controls preserve the CPU/timer and core boundaries.**

## Performance

- **Duration:** about 40 minutes
- **Started:** 2026-12-03T21:48:45-05:00 (first task commit)
- **Completed:** 2026-12-03T22:28:33-05:00
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments

- Bound the source archive to 13 exact committed files, including all four admitted ROMs, their manifest, applicable notices and source records, plus `tests/scripts/reproduce-ppu-mooneye.sh`. Archive contents were byte-compared with Git blobs at the requested full revision.
- Installed the committed candidate into the task-owned prefix and checked its actual manifest and files. The 19 installed files match the existing core product boundary; no PPU ROM, builder, or test binary is present.
- Added CTests for offline operation and immutable boundaries. The offline control configures an isolated build, builds `gabbaboy-runner`, rejects `curl`, `wget`, `fetch`, FTP/SSH/SCP/SFTP and netcat-family tools, Git network verbs, and WLA-DX/RGBDS assembler commands, and denies Python socket and DNS calls in both the parent and spawned Python child.
- Compared protected path/mode/object identities to pre-Phase-25 commit `8c6a7be351476d9f757ecb99626b2aeba4467e7a`, verified the existing CPU/timer Mooneye verifier without changing its policy, and rejected promotion of an excluded Mealybug ROM.
- Re-ran the final focused suite on `54f338671f36ec2a8c7fbbdd31ff042dacfe1bf8`: packaging passed in 9.47 seconds, offline controls in 28.85 seconds, and boundary controls in 0.34 seconds (3/3 passed). The direct full-SHA boundary check and real packaging check also passed on that same head.

## Task Commits

1. **Task 1: Check committed source archives and installed consumer file boundaries** — `4ae892dd`, `58fd2182`, `c7754d70` (archive allowlist, PPU reproducer identity, and strict product/install binding).
2. **Task 2: Demonstrate offline execution and preserve CPU/timer admission** — `978a1d48`, `54f33867`.

## Files Modified

- `tests/scripts/verify-ppu-fixtures.py` — archive/install checks, offline controls, and immutable boundary checks.
- `tests/scripts/verify-fixture-admission.py` — fixed PPU allowlist helper and excluded-payload negative control.
- `tests/CMakeLists.txt` — registered packaging, offline, and boundary controls with bounded timeouts.
- `tests/expected-tests.txt` — exact test inventory entries.

## Decisions Made

- The installed-file assertion uses the existing exact core product allowlist, so a copied PPU ROM under a renamed path still fails the product check.
- The offline result is limited to the commands and Python socket paths exercised by the test; it does not claim universal operating-system network isolation.
- PPU-01 and PPU-02 remain pending because no external ROM was run in this plan. Plan 25-05 owns those runs.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical] Build the installable consumer in the nested offline control**
- **Found during:** Task 2
- **Issue:** The first nested packaging/boundary run failed with `offline named packaging/boundary controls failed (8)`; CTest reported `ppu_protocol_packaging_controls` failed at 0.0 seconds. The isolated build had built `test_ppu_corpus` but not the installable `gabbaboy-runner`, so the packaging control could not exercise a consumer install.
- **Fix:** Build `gabbaboy-runner` in the isolated directory, then run only the named packaging and boundary controls.
- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`
- **Verification:** The post-fix offline CTest passed in 29.50 seconds, and the complete focused group passed 3/3.
- **Committed in:** `978a1d48`.

**2. [Rule 2 - Missing Critical] Reject dirty protected worktree inputs before boundary claims**
- **Found during:** Task 2 review
- **Issue:** Comparing only committed baseline objects would still allow a dirty core or public header to be used by the isolated build.
- **Fix:** Compare all scoped protected paths against the resolved candidate and reject tracked or untracked differences before running the CPU/timer verifier.
- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`
- **Verification:** Direct full-SHA boundary check and `ppu_protocol_boundary_controls` passed.
- **Committed in:** `978a1d48`.

**3. [Rule 2 - Missing Critical] Use a valid Git identity in the policy mutation control**
- **Found during:** Task 2 final review
- **Issue:** The initial negative passed an invalid suffix-appended object ID to the identity comparator, so it did not model a real changed Git blob.
- **Fix:** Compute the SHA-1 Git blob identity for a one-byte-mutated policy blob and verify it differs from the baseline object identity.
- **Files modified:** `tests/scripts/verify-ppu-fixtures.py`
- **Verification:** Final `--self-test-boundaries`, direct full-SHA check, and `ppu_protocol_boundary_controls` passed.
- **Committed in:** `54f33867`.

---

**Total deviations:** 3 auto-fixed (Rule 2: 3).  
**Impact on plan:** Both changes close correctness gaps in the planned install and immutable-boundary evidence; no product behavior or plan scope changed.

## Issues Encountered and Deferred Follow-up

- The first nested offline packaging check failed as documented above; the cause was fixed and the same control passed after rebuilding the installable consumer.
- `fixtures/ppu/SOURCES.md` still says the four ROM payloads are not yet qualified even though the manifest now admits them. The file was outside Plan 25-04's ownership; Plan 25-05 should reconcile this wording while updating reproduction/evidence documentation.
- The Windows `.cmd` launcher and rejecting-shim branch was added, but runtime verification occurred on macOS; Windows CI must exercise that branch.
- After recording archive/install evidence, removed the task-owned `build/ppu/packaging-install` prefix and confirmed no `offline-controls-*` workspace remained. The shared build tree was retained.

## User Setup Required

None.

## Next Phase Readiness

Plan 25-04 is complete. Plan 25-05 is next and owns the four explicit external ROM runs, including preservation of any actual renderer failures. No gameplay observation or owner action is needed for this source, packaging, and offline-boundary work. Keep PPU-01 and PPU-02 pending until Plan 25-05 establishes actual-run evidence.

---
*Phase: GB-25-admit-dmg-ppu-fixtures-and-controls*
*Completed: 2026-12-03*

## Self-Check: PASSED

- The summary file exists and `summary_coverage` passed with its required block schema.
- All four modified source/test files are committed; the five plan commits are ancestors of `plan_head_after`.
- The persisted ledger measures five commits from `plan_head_before` to `plan_head_after`.
