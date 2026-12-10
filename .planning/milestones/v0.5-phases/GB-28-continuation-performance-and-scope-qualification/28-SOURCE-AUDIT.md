# Phase 28 source coverage and execution boundary

Planning basis: D-297 autonomous bounded v0.5 scope, adopted D-298 compatibility policy, D-308 Phase 27 software disposition, and Phase 28 D-01–D-15. No requirement is marked complete by this plan set.

## Plan/wave and dependency map

| Wave | Plans | Tasks and execution order | Needs | Produces |
|---|---|---|---|---|
| 1 | 28-01 | 2 tasks | Existing state ledger/fork/codec | Explicit restart cut plus origin, omission and transactional controls |
| 1 | 28-02 | 3 tasks: full immutable pre-change capture → live candidate matrix/controls → post-commit immutable read-only comparison | Immutable pre-DMG source and existing CGB seams | Frozen native/compat per-line timing snapshot and comparator |
| 2 | 28-03 | 2 tasks | 28-02 CMake/inventory ownership released | Fixed original BG/window/object workload and independent output/timing guards |
| 3 | 28-04 | 3 tasks: driver → CI edits/live controls → post-commit immutable read-only check | 28-03 workload/validator | Bounded actual-collection route and Linux artifact retention |
| 4 | 28-05 | 3 tasks: checker/report → support edits/live controls → post-commit immutable read-only checks | 28-01–04 source/expectation contracts finalized | Immutable report/support checker and truthful current docs |
| 5 | 28-06 | 3 tasks | All previous outputs plus accepted internal-review fixes | Frozen final head, actual integrated/cost receipt, independent final validation and automated closure |

Plans 28-01 and 28-02 have disjoint modified files. Shared CMake/inventory/checker files make subsequent waves sequential. 28-05 also depends on 28-04 because its canonical digest reads the profiler workflow and driver: this read/write coupling cannot run in parallel merely because their modified-file sets differ.

Six plans are created. One reserved gap slot remains within the cap of eight; the other unused capacity is not authority to expand scope. No empty reserved PLAN file is created. No branch is created/switched. Both automatic-advance/chaining flags remain false.

## Multi-source coverage audit

| Source | ID | Required feature or constraint | Plan(s) | Status |
|---|---|---|---|---|
| GOAL | Phase 28 | Embedders can rely on DMG continuation and declared model results with measured cost and explicit limits | 01–06 | COVERED |
| REQ | PPU-07 | Background fetch/FIFO push/window restart/object fetch preserve future pixels/timing; validate new in-flight fields before mutation | 01,06 | COVERED |
| REQ | PPU-08 | Existing CGB rendering/timing path preserved with focused final-head controls | 02,06 | COVERED |
| REQ | PPU-09 | Unchanged deterministic limit plus fixed representative PPU workload and build/model/work/output/Ir receipt | 03,04,06 | COVERED |
| REQ | PPU-10 | Exact corpus/results, accepted v0.4 gaps, failed Acid2 disposition and scoped software claims | 05,06 | COVERED |
| CONTEXT | D-01 | Preserve native 2/2, exact-base compatibility, strict old-token rejection and battery persistence | 01,06 | COVERED |
| CONTEXT | D-02 | Reuse 222 descriptors, transactional loader, existing fork/field/omission machinery | 01 | COVERED |
| CONTEXT | D-03 | Four categories and explicit restart-transition witness with future behavior | 01,06 | COVERED |
| CONTEXT | D-04 | Guest-reached versus CRC-valid public-load seeds; semantic/omission negatives and unchanged receiver | 01,05,06 | COVERED |
| CONTEXT | D-05 | Native/DMG-compat CGB path, shared timing snapshot, palette/priority/HDMA/partition/frame/state/speed controls | 02,06 | COVERED |
| CONTEXT | D-06 | Exact immutable baseline before comparison; software regression only | 02,05,06 | COVERED |
| CONTEXT | D-07 | Unchanged legacy threshold, workload/output/work pins, paired base/head and evaluator | 03,04,06 | COVERED |
| CONTEXT | D-08 | Fixed original active BG/window/object scene, independent pixels/timing and vacuity refusals | 03,04,06 | COVERED |
| CONTEXT | D-09 | Actual Linux Ir; exact build/executable/workload/host/tool/work/frame/digests/raw/repeats/variation | 04,06 | COVERED |
| CONTEXT | D-10 | Historical 4/4 executed, 0/4 passed and five exclusions; no ROM rerun | 05,06 | COVERED |
| CONTEXT | D-11 | Source-bound report linked to current support and automated checker; correct stale corpus wording | 05,06 | COVERED |
| CONTEXT | D-12 | Retain accepted gaps, failed unreplayed Acid2/unproven cause, archives/releases and hardware/gameplay limits | 05,06 | COVERED |
| CONTEXT | D-13 | Positive/causal negatives; cheap early controls; final exact-head full suite and 600-second ceiling | 01–06 | COVERED |
| CONTEXT | D-14 | No owner gameplay/image/hardware action expected | 05,06 | COVERED |
| CONTEXT | D-15 | Cap eight including gap slot; no new phase/dependency/external fixture/test/CGB rewrite | 01–06 | COVERED |
| RESEARCH | State census | Preserve complete 222-descriptor implemented ledger; no broad redesign or second migration | 01 | COVERED |
| RESEARCH | Restart gap | Existing window-history/high-data cuts are not restart-transition continuation | 01 | COVERED |
| RESEARCH | Cut origins | Require actual predicate, correct origin, poisoned receiver and effective per-field mutations | 01,05 | COVERED |
| RESEARCH | Hostile input | CRC-valid semantic/relational/omission controls and full unchanged-target proof | 01 | COVERED |
| RESEARCH | A3 CGB timing gap | Fixed pre-change source with per-line mode/STAT/IF/LY/LYC/HBlank/bus rows, both modes and applicable speeds | 02 | COVERED |
| RESEARCH | Existing CGB matrix | Color/live palette/priority/HDMA/partition/frame/state regressions retained | 02,06 | COVERED |
| RESEARCH | Legacy policy | Exact 110/100, 100000000, 2/10000, 4.02 and all three work/output pins, v0.2.0 pair and ratchet base | 04,06 | COVERED |
| RESEARCH | A4 workload gap | Fixed original 32-KiB active BG/window/object scene, authored full pixels/timing and finite work | 03 | COVERED |
| RESEARCH | Measurement | Real Linux Valgrind path; exact boundary/build/output/raw receipts; two repeats and variation; no supplemental threshold or Ir-to-realtime inference | 04,06 | COVERED |
| RESEARCH | A5 report gap | Source-bound current qualification separate from historical Phase 25 non-pass ledger | 05,06 | COVERED |
| RESEARCH | Corpus authority | Four fixed IDs, actual outcomes, five fixed exclusions/reasons and preserved rights/source history | 05 | COVERED |
| RESEARCH | Final evidence | Full integrated suite at exact final report/source head only; prior phase passes insufficient | 06 | COVERED |
| RESEARCH | Security | ASVS level 1 guidance, high blocking threshold, typed bounded readers, immutable source and exact outputs | 01–06 threat models | COVERED |
| RESEARCH | Stack/install | Existing C17/CMake/CTest/Python; no local Valgrind claim or dependency installation | 01–06 | COVERED |
| RESEARCH | Operations/closure | Background processes, bounded descendants, durable evidence, owned cleanup, shared UAT producer and exact SUMMARY block schema | 04,06 | COVERED |
| RESEARCH | Protected handoff | Current-revision review/required contexts/server merge remain separate from local report verification | 04,06 | COVERED |

No required source item is missing. Deferred physical DMG qualification, CGB mode-3 timing and broad game compatibility remain excluded, not planned omissions.

## Concrete discretion resolutions

The three research questions A3 (CGB snapshot fields/baseline), A4 (fixed PPU workload/boundary), and A5 (report/checker binding) are resolved by these concrete plan choices; the orchestrator records the matching resolutions in 28-RESEARCH.md. They are implementation choices within locked scope, not unanswered owner decisions.

- CGB baseline: cd722b8e9b8fccdef1e4e196f0ceef12b020abbd, before Phase 26 DMG pipeline changes. The capture checker fixes this identity and rejects candidate-derived expectations.
- Workload: reuse existing original guest-emitter patterns; fixed BG=1/window=3/object=2 raw colors, WX=87, WY=0, visible object x=24/y=0, DMG-CPU-B bootless software profile, 1,000,000 requested half-dots. Exact output/work/timing pins are authored and frozen before measurement, not copied from renderer results.
- Restart witness: append a distinct generated case; guest-reached if observed at an exact guest/public boundary, otherwise explicitly CRC-valid public-load seeded. The latter proves accepted-state continuation, not natural guest reachability.
- Report location: 28-EVIDENCE.md in this phase. Canonical source/expectation path/mode/blob digest excludes only report/generated receipt self-reference; the separate real final-head receipt binds exact post-report SHA and report blob.
- Complete suite: preserve all tests applicable to the existing 1,993-test configuration plus new controls. The 1,999 non-comment rows observed in tests/expected-tests.txt include conditional entries and are not the configured suite denominator. The final collector compares actual CTest inventory and executed results, never fabricates a count.

## Report and final-head lifecycle

In 28-02, 28-04 and 28-05, edited deliverables first pass live pre-commit production-parser positive/negative controls. OpenGSD then commits each completed task atomically. Task 3 in each plan is read-only and binds its immutable HEAD check to the Task 2 commit containing all relevant edits. For 28-02, Task 1 first captures and validates the full native-normal/native-double/compatibility-normal baseline solely against cd722b8e9b8fccdef1e4e196f0ceef12b020abbd; the baseline/harness then remain frozen. Task 2 uses live current-source controls only, and Task 3 verifies committed candidate source/header blobs against the completed Phase 27 tree at phase entry 2e74c7455af72b88eaa0729d2c0b461d5ad2e405 while comparing the full frozen boundary matrix. A check of the prior task commit cannot satisfy this gate; no manual mid-task commit or post-check source edit is required.

The tracked report/support/checker and final collector are committed before qualification. The report makes source/scope claims bound to an exact canonical input digest and declares the real-receipt acceptance contract; contract success alone is not final qualification. Actual suite/perf outputs are retained in durable workspace/CI artifacts. The independent final receipt records exact post-report qualification HEAD, report blob and observed outputs. No implementation, expectation, support, report, checker or workflow edit follows that freeze while keeping those results valid. Later administrative bookkeeping preserves the measured revision instead of relabeling it.

This resolves the self-referential future-hash problem without committing measured report bytes after the full-suite gate. The complete suite process tree and the existing Linux cost qualification process tree each retain their inherited 600-second ceiling; stages cannot reset their parent's deadline. A timeout never grants a retry or larger limit.

## Planning validation

- Runtime identity observed: installed @opengsd/gsd-core 1.24.0.
- Estimate calibration: factor 1, zero samples, confidence low. Estimates use that returned factor/confidence.
- Discovery: existing stack and implementation seams; refreshed research/pattern map supplies the missing seam analysis. No new external library/API discovery or install is required.
- Agent skills mapping is empty; project skill directories/codebase/graph context are absent or disabled.
- Task counts are 2/3/2/3/3/3 across plans 28-01–06. Each plan stays within the three-task ceiling; no plan or gap slot was added. Plans 28-02/04/05 estimates include their read-only gates (30,000, 23,500 and 31,500 raw/calibrated tokens, factor 1, confidence low).
- Every task has read_first, action, automated verification with immediately following fails_when, acceptance_criteria and done.
- All proposed shell command bodies were parsed with bash -n, exit 0. New target/mode bodies are explicitly unvalidatable until implemented; no claimed execution.
- No code/test edit, configure, build, test, ROM run, gameplay session or profiler run occurred during planning.

