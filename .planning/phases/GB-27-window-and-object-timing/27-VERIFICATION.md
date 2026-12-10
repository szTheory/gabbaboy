---
phase: GB-27-window-and-object-timing
verified: 2026-12-05T22:23:51Z
status: passed
score: 28/28 must-haves verified
covered_files:
  - .planning/REQUIREMENTS.md
  - .planning/ROADMAP.md
  - .planning/phases/GB-27-window-and-object-timing/27-01-PLAN.md
  - .planning/phases/GB-27-window-and-object-timing/27-01-SUMMARY.md
  - .planning/phases/GB-27-window-and-object-timing/27-02-PLAN.md
  - .planning/phases/GB-27-window-and-object-timing/27-02-SUMMARY.md
  - .planning/phases/GB-27-window-and-object-timing/27-03-PLAN.md
  - .planning/phases/GB-27-window-and-object-timing/27-03-SUMMARY.md
  - .planning/phases/GB-27-window-and-object-timing/27-04-PLAN.md
  - .planning/phases/GB-27-window-and-object-timing/27-04-SUMMARY.md
  - .planning/phases/GB-27-window-and-object-timing/27-05-PLAN.md
  - .planning/phases/GB-27-window-and-object-timing/27-05-SUMMARY.md
  - .planning/phases/GB-27-window-and-object-timing/27-06-PLAN.md
  - .planning/phases/GB-27-window-and-object-timing/27-06-SUMMARY.md
  - .planning/phases/GB-27-window-and-object-timing/27-07-PLAN.md
  - .planning/phases/GB-27-window-and-object-timing/27-07-SUMMARY.md
  - .planning/phases/GB-27-window-and-object-timing/27-08-PLAN.md
  - .planning/phases/GB-27-window-and-object-timing/27-08-SUMMARY.md
  - .planning/phases/GB-27-window-and-object-timing/27-CONTINUE.md
  - .planning/phases/GB-27-window-and-object-timing/27-EVIDENCE.md
  - .planning/phases/GB-27-window-and-object-timing/27-EXPECTATIONS.md
  - .planning/phases/GB-27-window-and-object-timing/27-GATE-TRANSCRIPT-v1.json
  - .planning/phases/GB-27-window-and-object-timing/27-REVIEW-DISPOSITION.md
  - .planning/phases/GB-27-window-and-object-timing/27-REVIEW-FIX.md
  - .planning/phases/GB-27-window-and-object-timing/27-REVIEW.md
  - .planning/phases/GB-27-window-and-object-timing/27-SECURITY.md
  - .planning/phases/GB-27-window-and-object-timing/27-SOURCE-AUDIT.md
  - .planning/phases/GB-27-window-and-object-timing/27-UAT.md
  - .planning/phases/GB-27-window-and-object-timing/27-VALIDATION.md
  - .planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/build.stderr.txt
  - .planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/build.stdout.txt
  - .planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/configure.stderr.txt
  - .planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/configure.stdout.txt
  - .planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/ctest.last-test-log.txt
  - .planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/ctest.stderr.txt
  - .planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/ctest.stdout.txt
  - .planning/phases/GB-27-window-and-object-timing/deferred-items.md
  - docs/state-format.md
  - include/gabbaboy/gabbaboy.h
  - src/core/gabbaboy.c
  - src/core/gabbaboy_test.h
  - tests/CMakeLists.txt
  - tests/baseline/state-goldens-v1.json
  - tests/consumers/c/main.c
  - tests/consumers/cpp/main.cpp
  - tests/data/state-compatibility.json
  - tests/data/state-forks.json
  - tests/expected-tests.txt
  - tests/scripts/verify-ppu-fixtures.py
  - tests/scripts/verify-state-contract.py
  - tests/scripts/verify-state-forks.py
  - tests/scripts/verify-state-mutants.py
  - tests/scripts/verify-state-pins.py
  - tests/test_dma.c
  - tests/test_ppu.c
  - tests/test_state_codec.c
  - tests/test_state_fork.c
covered_digest: "v4:sha256:05986f988f36dea367cc98b9f94473c2ae39567b5405c5f6aa4de2e59262dcd2"
behavior_unverified: 0
overrides_applied: 0
re_verification:
  previous_status: gaps_found
  previous_score: 28/28
  gaps_closed:
    - "PPU-04 concurrency probe: the public API specifies one thread per instance and independent state across separate instances."
    - "PPU-05 unclassified probe: the supported ordinary cases have explicit expectations and tests; the probe names no missing required behavior."
    - "PPU-06 boundary/precision probes: software boundary and tick-resolution controls cover the stated contract; silicon precision remains out of scope."
  gaps_remaining: []
  regressions: []
---

# Phase 27: Window and Object Timing Verification Report

**Phase Goal:** Supported DMG window/object cases produce their expected pixels and variable transfer boundaries through fetch progress on the shared timeline.
**Verified:** 2026-12-05T22:23:51Z
**Status:** passed
**Re-verification:** Yes — after requirement gate update

## Goal Achievement

The supported software cases in the phase goal are implemented and evidenced: object pixels use fetched raw data, window restarts and object fetch work advance transfer progress, and the resulting software boundary is consumed by mode/STAT and CPU bus rules. The updated requirements ledger marks PPU-04/05/06 complete. Reassessment confirms the four carried probe labels do not identify missing behavior required by the declared DMG software scope. This verification does not run a phase-completion transition or edit the roadmap.

### Re-verification Assessment

The previous report treated every unresolved probe label as a phase blocker. Checking each against its requirement and current source/test contract shows that was too broad:

| Probe | Current evidence | Disposition |
|---|---|---|
| PPU-04 concurrency | The public API says each instance may be called by one thread at a time, separate instances have no shared mutable state, and save/load calls on one instance must be externally serialized (`include/gabbaboy/gabbaboy.h:135–145, 177–186`). | Resolved at the API contract boundary. Same-instance concurrent calls are not promised by PPU-04 and are not claimed here. |
| PPU-05 unclassified | The roadmap and requirement define supported behavior; authored expectations cover ordinary object/window cases, while `27-EVIDENCE.md` names unsupported WX/toggle edges. The 64-test capture includes object composition, window restart, progress, 160-output and causal-control families. | The probe label supplies no concrete missing behavior inside the declared supported set. Treat it as a scope-classification reminder, not a blocker. |
| PPU-06 boundary | `ppu_shared_boundary` asserts exact software timestamps, output index 159, mode-0 transition, CPU reads/writes and STAT neighbors (`tests/test_ppu.c:260–327`); `dma_ppu_shifted_boundary` pins the shifted mode/last-output/bus/DMA event deltas (`tests/test_dma.c:1365–1478`). | Covered for the DMG software timing model. |
| PPU-06 precision | Tests use exact half-dot tick timestamps and callback/output ordering; the evidence explicitly excludes using CPU/M-cycle observations as an internal-dot oracle. The documented model uses one shared dot callback; physical dot ordering and silicon precision remain out of scope. | No remaining software-contract gap is evidenced. Hardware precision remains unqualified and is not a PPU-06 requirement. |

`27-EVIDENCE.md`, `27-SOURCE-AUDIT.md`, and the 27-08 summary retain their earlier wording that the requirements were incomplete. Those records predate the current native requirement gate; their unresolved-probe inventory is preserved as scope history, not treated as proof of an unmet required behavior.

### Observable Truths

| # | Truth | Status | Evidence |
|---|---|---|---|
| 1 | Independent supported window/object/register-write cases produce the declared fetched-pixel results without relying on Mealybug screenshots. | ✓ VERIFIED | `27-EXPECTATIONS.md` supplies authored expected values; `test_ppu` cases exercise guest memory/register writes and compare output; source-bound evidence validator passes. |
| 2 | Fine-scroll, ordinary window restart and object fetch progress share the dot timeline; mode 0 follows 160 emitted outputs rather than a fixed duration substitute. | ✓ VERIFIED | `ppu_transfer_dot_dmg` advances fetch/wait/emission state (`src/core/gabbaboy.c:4144`); named `ppu_object_progress`, `ppu_shared_boundary`, and DMA shifted-boundary checks pass. |
| 3 | Software mode/STAT/LY and CPU VRAM/OAM access observe the moved transfer boundary. | ✓ VERIFIED | `ppu_set_mode` is the shared mode transition owner (`src/core/gabbaboy.c:1514`); `ppu_shared_boundary` and `dma_ppu_shifted_boundary` pass. This verifies the declared software model only. |
| 4 | Window/object continuation state is serialized and validated, with unsupported cases explicit. | ✓ VERIFIED | State descriptors and validators include the added in-flight fields (`src/core/gabbaboy.c:1083–1093`, `4967+`, `5296+`); `state_object_tracer` passes; scope/exclusions are explicit in `27-EVIDENCE.md`. |
| 5 | A single ordinary DMG object renders captured raw plane bytes and changes transfer progress on the existing timeline. | ✓ VERIFIED | `ppu_object_fetch_dot_dmg` captures plane bytes and merges fetched rows (`src/core/gabbaboy.c:3991–4105`); `ppu_object_progress` and the exact captured gate exercise it. |
| 6 | Publicly restoring after object-plane capture preserves later pixels and the HBlank boundary. | ✓ VERIFIED | Public save/load continuation fields and `state_object_tracer` are included in the exact 64-test transcript; the prior verification reran the named test. |
| 7 | Later backing-memory writes cannot rewrite captured object rows; hostile field relationships are rejected before mutation. | ✓ VERIFIED | Captured low/high planes feed pending object pixels; descriptor/relation validation precedes load (`src/core/gabbaboy.c:4062+`, `4967+`, `5296+`); state bounds/mutation controls are in the captured gate. |
| 8 | Transparent OBJ raw index zero reveals BG; opaque DMG rank and OAM tie order select the winner before its behind-BG flag is applied. | ✓ VERIFIED | `ppu_pixel_shade` and pending raw-object selection implement these rules (`src/core/gabbaboy.c:3545+`, `4105+`); authored composition controls are in `27-EXPECTATIONS.md` and the captured gate. |
| 9 | A winning behind-BG object hidden by nonzero raw BG does not expose a lower-ranked object; palette registers are sampled at emission. | ✓ VERIFIED | Composer uses raw indices, winning metadata and current palettes at output; source path and independent composition/palette controls were checked. |
| 10 | Each supported selected object performs witnessed fetch work once on the shared dot timeline. | ✓ VERIFIED | Bounded owner/stage/wait logic is in `ppu_object_fetch_dot_dmg` (`src/core/gabbaboy.c:3991+`); progress tests assert fetch events and completion. |
| 11 | Object/BG handoff depends on actual fetch progress, so alignment can change the boundary even with equal object counts. | ✓ VERIFIED | `ppu_transfer_dot_dmg` resumes from fetch/FIFO state; independent progress controls compare alignments and are included in the captured gate. |
| 12 | Fine-scroll startup, refill, waits and clipping do not count as visible output; each line emits x=0..159 once. | ✓ VERIFIED | The transfer output counter advances only on emitted pixels and completes after 160 (`src/core/gabbaboy.c:4144+`); `ppu_output_160` and controls are in the captured gate. |
| 13 | Ordinary window entry retires stale BG work, preserves output X and unrelated object entries, then resumes from the window source. | ✓ VERIFIED | Window restart/fetch path is wired into the shared transfer loop; `ppu_window_restart`/`ppu_window_object` authored controls are in the captured gate. |
| 14 | Window condition and row history survive save/load instead of being reconstructed from later register values. | ✓ VERIFIED | Window history is represented in serialized in-flight fields; public continuation and malformed-state tests are captured. |
| 15 | Supported ordinary-window/object coincidences produce expected first-window pixels and HBlank events; complex WX/toggle cases remain explicit exclusions. | ✓ VERIFIED | `27-EVIDENCE.md` names WX 7/10/166 and authored coincidences as covered, and complex WX/toggle cases as unsupported; source-bound check passes. |
| 16 | The 160th visible output completes transfer and the next shared dot callback performs one mode-0 transition under the Phase 26 discretization. | ✓ VERIFIED | Output completion and `ppu_set_mode` transition are separate ordered steps (`src/core/gabbaboy.c:4144+`); shared-boundary test passes. |
| 17 | Mode readback, aggregate STAT requests and actual CPU VRAM/OAM reads and writes agree on the moved boundary. | ✓ VERIFIED | `ppu_shared_boundary` and `dma_ppu_shifted_boundary` exercise register and bus observations at the shared software transition; both named checks pass. |
| 18 | Object/window work shortens HBlank while preserving line cadence, LY/LYC behavior and DMA collision ordering. | ✓ VERIFIED | `ppu_stall_cadence` and DMA boundary/collision tests are in the exact capture; the 456-dot coordinator and LY/LYC path were traced. |
| 19 | Public save/load at supported object/window cuts preserves future pixels, event times, bus outcomes and canonical future state. | ✓ VERIFIED | `state_fork` fixtures bind explicit cut origins and public save/load predicates; state fork inventory and execution are in the captured gate. |
| 20 | Interleaved instances and varied run partitions preserve supported output and boundary behavior. | ✓ VERIFIED | Per-instance PPU state plus partition/interleaving test cases are present; the exact gate includes the focused state/partition regressions. |
| 21 | Omitting required continuation data or loading CRC-valid malformed relations is detected without partial receiver mutation. | ✓ VERIFIED | Mutation/omission validators and state-fork controls exercise rejection before receiver mutation; source and tests are included in the exact capture. |
| 22 | The complete Phase 26+27 schema emits/accepts the approved unreleased 2/2 pair with object/window continuation fields. | ✓ VERIFIED | `docs/state-format.md`, golden data and compatibility data agree with the executable descriptor census; state contract/pin checks are in the exact gate. |
| 23 | The D-298 1/1-to-2/2 disposition preserves exact historical base/pin evidence and binds the current schema. | ✓ VERIFIED | `tests/data/state-compatibility.json` and `verify-state-pins.py` bind the historical base and current golden identity; verified in the captured checks. |
| 24 | Descriptor census, domains, lifecycle, pins and hostile-state controls agree on the final state representation. | ✓ VERIFIED | State descriptor/codecs, `docs/state-format.md`, goldens and contract/mutation checkers were cross-read and exercised by the captured gate. |
| 25 | Current software controls bind exact source/expectation identities and stay distinct from historical external-suite and hardware evidence. | ✓ VERIFIED | `verify-ppu-fixtures.py --check-object-evidence` passes against current HEAD; it validates source blobs and keeps evidence classes separate. |
| 26 | Focused phase pixel/progress/boundary/state positives and causal negatives pass at the reviewed implementation head. | ✓ VERIFIED | Immutable transcript `27-GATE-TRANSCRIPT-v1.json` reports 64/64 at remediation commit `86d157f590b25202c153e592a7de993034067ee3`; source-bound validation passes. The recorded 66/66 scoped regression gate is not represented as a second exact transcript here. |
| 27 | Ordinary-window/object supported scope and unresolved probes stay explicit; Phase 28 retains exact-final-head integration qualification. | ✓ VERIFIED | `27-EVIDENCE.md` explicitly lists support boundaries/open probes and Phase 28 qualification; checked against the roadmap. |
| 28 | Hardware equivalence, gameplay compatibility and image-based claims are not inferred from the software controls. | ✓ VERIFIED | No such claim appears in phase evidence; hardware precision, unsupported WX/toggle cases and concurrency are explicitly excluded. |

**Score:** 28/28 truths verified (0 present, behavior-unverified). The score covers the roadmap and plan truths; all three mapped requirements are satisfied for the declared software scope.

### Required Artifacts

| Artifact group | Expected | Status | Details |
|---|---|---|---|
| `src/core/gabbaboy.c`, `src/core/gabbaboy_test.h` | DMG fetched-object/window pipeline, named observations, shared boundary and state validation | ✓ VERIFIED | Existing, substantive implementation; traced from the dot callback through pixel output, mode transition and test observation. |
| `tests/test_ppu.c`, `tests/test_dma.c`, `tests/test_state_codec.c`, `tests/test_state_fork.c`, `tests/CMakeLists.txt` | Positive cases, causal negatives, guest bus behavior and save/load continuation wired into CTest | ✓ VERIFIED | Present and registered; exact captured gate and four named spot checks pass. |
| `27-EXPECTATIONS.md`, `tests/scripts/verify-ppu-fixtures.py`, `27-EVIDENCE.md`, `27-VALIDATION.md` | Independent expectations and immutable source-bound results with honest support limits | ✓ VERIFIED | Source/evidence checker passed on current HEAD; transcript binds the exact 64-test run. |
| `docs/state-format.md`, state golden/compatibility/fork data and state verification scripts | Complete state field contract, exact pins, continuation and rejection checks | ✓ VERIFIED | Files are substantive and connected to serializer/validator/tests; state contract/pin/fork checks appear in the exact gate. |
| All eight `27-*-PLAN.md` / `27-*-SUMMARY.md` pairs | Declared deliverables, verification and requirement traceability | ✓ VERIFIED | Read all pairs; all declared artifact checks passed. Summary statements were corroborated against source, tests and immutable evidence. |

### Key Link Verification

| From | To | Via | Status | Details |
|---|---|---|---|---|
| `src/core/gabbaboy.c` | same file | Dot transfer → bounded object capture/merge → output → `ppu_set_mode` | ✓ WIRED | Manually traced in implementation; direct self-links are not reliably recognized by the generic literal-reference checker. |
| `tests/test_ppu.c` | `src/core/gabbaboy_test.h` | Named capture/output and guest bus observations | ✓ WIRED | Test calls the private observation APIs and asserts guest-visible behavior. |
| `tests/test_state_codec.c` | `src/core/gabbaboy.c` | Public save/load at witnessed capture cuts | ✓ WIRED | Codec tests invoke public API; state descriptors/validators are in core. |
| `src/core/gabbaboy.c` | same file | Raw-object rank → winning behind flag → current OBP/BGP palette | ✓ WIRED | Composer path traced from merge into output shade. |
| `tests/test_ppu.c` | `tests/scripts/verify-ppu-fixtures.py` | Guest observations versus separate authored expectations | ✓ WIRED | Fixture checker validates expected rows and source identity. |
| `src/core/gabbaboy.c` | same file | BG fetch/FIFO readiness → object ownership/wait → resume → emission count | ✓ WIRED | All stages are called by the DMG transfer callback. |
| `tests/test_ppu.c` | `src/core/gabbaboy_test.h` | Waits, reads, merges, output/mode events | ✓ WIRED | Named controls assert the trace events. |
| `src/core/gabbaboy.c` | same file | Window trigger → stale BG retirement → window fetch → output completion | ✓ WIRED | Restart path retains X/history and rejoins transfer processing. |
| `tests/test_state_codec.c` | `src/core/gabbaboy.c` | Save/load retained window history with object metadata | ✓ WIRED | Public state path plus continuation tests. |
| `include/gabbaboy/gabbaboy.h` | API callers | One thread at a time per instance; external serialization for state operations | ✓ WIRED | Public contract explicitly bounds concurrency expectations; separate instances have independent mutable state. |
| `src/core/gabbaboy.c` | same file | Final output → transfer complete → mode/STAT and CPU access predicates | ✓ WIRED | Transition feeds mode-derived bus restrictions and STAT update. |
| `tests/test_dma.c` | `src/core/gabbaboy.c` | Guest VRAM/OAM bus phases through device advancement order | ✓ WIRED | Named DMA boundary check passes. |
| `tests/data/state-forks.json` | `tests/test_state_fork.c` | Generated cuts → predicates → public save/load | ✓ WIRED | Inventory maps fields to nonzero cuts and assertions. |
| `tests/scripts/verify-state-forks.py` | `tests/data/state-forks.json` | Field coverage and causal omission witnesses | ✓ WIRED | Checker validates the declarative inventory and runs in the test contract. |
| `tests/test_state_fork.c` | `src/core/gabbaboy.c` | Public run/save/load on advanced receiver | ✓ WIRED | Exercises actual public APIs. |
| `src/core/gabbaboy.c` | `docs/state-format.md` | Executable descriptor order/width/offset → documented state contract | ✓ WIRED | Descriptor census agrees with documentation and golden schema. |
| `tests/scripts/verify-state-pins.py` | `tests/data/state-compatibility.json` | Historical base and evidence → current complete golden identity | ✓ WIRED | Exact identity checks are part of captured state gate. |
| `tests/scripts/verify-ppu-fixtures.py` | `27-EVIDENCE.md` | Immutable source/expectation/summary bindings | ✓ WIRED | `--check-object-evidence` passes on current source. |
| `tests/CMakeLists.txt` | `tests/scripts/verify-ppu-fixtures.py` | Evidence control CTest positive and corruption negatives | ✓ WIRED | Registered `ppu_object_evidence_controls` entry runs the checker controls. |

The generic link query flagged some file relationships because plans describe function/test/data-flow links rather than literal include strings. Manual source and test tracing above resolves those cases; no artifact is orphaned.

### Data-Flow Trace (Level 4)

| Artifact | Data variable | Source | Produces real data | Status |
|---|---|---|---|---|
| DMG object composer | raw BG/OBJ indices and captured plane bytes | Guest VRAM reads at fetch stages; current palette registers at emission | Yes | ✓ FLOWING |
| Transfer boundary | FIFO/progress/emitted-X state | Per-dot BG/window/object fetch, wait and output transitions | Yes | ✓ FLOWING |
| STAT and bus outcomes | PPU mode/LY and access predicates | Shared PPU transition plus actual guest register/bus accesses | Yes | ✓ FLOWING |
| Save/load continuation | Serialized in-flight fetch/window/object fields | Public codec descriptors and validated receiver state | Yes | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|---|---|---|---|
| Object fetch progress changes the output boundary | `test_ppu ppu_object_progress` | Exit 0 | ✓ PASS |
| Output-driven mode/STAT/CPU boundary | `test_ppu ppu_shared_boundary` | Exit 0 | ✓ PASS |
| DMA observes the shifted PPU boundary | `test_dma dma_ppu_shifted_boundary` | Exit 0 | ✓ PASS |
| Object continuation through public state codec | `test_state_codec state_object_tracer` | Exit 0 | ✓ PASS |
| Current source/expectation identities match immutable phase evidence | `python3 -I tests/scripts/verify-ppu-fixtures.py --check-object-evidence --rev 2e50dc9c88fb7f7a934a0fe37eb65846687d88da` | Exit 0; source-bound evidence stage qualified, 17 source blobs checked | ✓ PASS |

The immutable phase transcript records its exact 64-test capture at remediation commit `86d157f590b25202c153e592a7de993034067ee3`. The phase evidence also records a 66/66 scoped regression gate. This re-verification reviewed those existing results and source/test evidence; it ran no tests. The 1,993-test Phase 28 preset was not run and is not claimed as passing.

### Probe Execution

| Probe | Command | Result | Status |
|---|---|---|---|
| No phase-declared or applicable conventional `probe-*.sh` was found | Not applicable | This is not a migration/tooling phase; no probe paths are declared by the plans | N/A |

### Requirements Coverage

| Requirement | Source plan | Description | Status | Evidence |
|---|---|---|---|---|
| PPU-04 | 27-01 through 27-08 | Supported DMG BG/OBJ composition, palette/priority and bounded dot-driven object fetch | ✓ SATISFIED | Current requirements ledger marks Complete; independent pixel/progress controls and source-bound evidence cover the stated software scope. The public header specifies same-instance serialization. |
| PPU-05 | 27-01 through 27-08 | Fine scroll/window/object fetch on dot timeline and output-driven mode 0 | ✓ SATISFIED | Current requirements ledger marks Complete; progress, window, exactly-160-output and causal negative controls pass in the immutable capture. Unsupported edges remain named. |
| PPU-06 | 27-01 through 27-08 | STAT/mode/LY/CPU access on shared transfer-to-HBlank boundary | ✓ SATISFIED | Current requirements ledger marks Complete; exact software boundary, register/bus and DMA-neighbor controls pass. This makes no physical-silicon timing claim. |

No additional requirement is mapped to Phase 27 without a corresponding plan claim. Phase 28's exact-final-head gate remains separate and is not claimed as passed here.

### Advisory (New Scope, Unevidenced)

None. This re-verification found no new-scope concern with deterministic evidence that needs an advisory entry.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|---|---:|---|---|---|
| — | — | None found in modified implementation/test files | — | No unreferenced debt markers, empty user-facing implementations, or disabled tests were found. |

### Human Verification Required

None. No perceptual or owner-only UAT is needed for the scoped software contract; no manual hardware, gameplay or image review is represented as evidence.

### Gaps Summary

No blocking gaps remain for the Phase 27 goal and its current mapped requirements. The API contract scopes calls to one thread per instance; the “unclassified” note does not name an unmet behavior in the supported set; and boundary/tick evidence proves the software contract. Physical silicon ordering/precision, complex WX/toggle behavior, broad gameplay compatibility and image-based claims remain explicitly unsupported. No full Phase 28 suite is claimed.

---

_Verified: 2026-12-05T22:23:51Z_  
_Verifier: the agent (gsd-verifier)_
