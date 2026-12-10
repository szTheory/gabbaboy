# Milestones

## v0.5 DMG PPU Timing (Shipped: 2026-12-10)

**Phases completed:** 4 phases, 28 plans, 49 tasks

**Key accomplishments:**
- Fail-closed PPU admission controls preserve the nine-case inventory and halt before ROM reproduction while source rights and bounded execution profiles remain unresolved.
- Four pinned Mooneye PPU timing ROMs now have repeatable build identities and a bounded software runner, with all five Mealybug screenshot cases still excluded.
- Committed source archives retain the exact PPU fixture evidence while consumer installs stay limited to core products, and offline controls preserve the CPU/timer and core boundaries.
- The four admitted ROMs were executed once and produced a complete non-pass software observation; the ordinary regression suite now passes after the reserved integration repair.
- The retained notice, planning, state-fork, and compatibility checks now account for the PPU package, and all 1,958 ordinary tests pass without repeating the ROM run.
- A supported-DMG background fetch now preserves its sampled bytes through pixel output and a public-run partial-state save/load under the 2/2 state contract.
- Hand-derived DMG fetch cases now discriminate map, bitplane, register and live-palette sampling, with fixed pixel/stage controls and four source-copy defect kills.
- DMG fine-scroll startup follows the fixed 8+N software timeline, captures live SCX at named callback boundaries, and has independent pixel/time/state and mutation controls.
- Window map, tile, and plane bytes now drive DMG pixels through retained source state, with serialization and fixed-pixel controls.
- The DMG fetch FIFO now has verified wrapped backpressure, per-instance ownership, lifecycle cleanup, and stage-aware save-state validation.
- Nine DMG fetch latches now have focused public save/load continuation cuts and committed-source omission controls.
- D-298's coupled 2/2 state pins and source-bound Phase 26 evidence now pass focused software checks.
- DMG object fetch now latches raw plane bytes through output and public restore, with independent pixel, event, and causal-negative controls
- Fetched DMG objects compose by raw index and rank, with guest-timed BGP/OBP cutoffs and causal controls.
- DMG objects now pause background fetching according to the authored progress table, with bounded state continuation and exact output-count controls.
- Ordinary DMG window entry now restarts only BG fetch work, preserves object/output state and saves WY history, with causal restart and palette cutoff controls.
- Shifted HBlank mode, STAT, bus, and line-cadence observations now share one output-driven event contract with causal software-model controls.
- The complete 222-descriptor Phase 26+27 state schema now has final 2/2 pins and current continuation evidence attached to the existing D-298 disposition.
- Exact-source local evidence now binds Phase 27's focused DMG timing controls and conservative claims, while integrated qualification remains reserved for Phase 28.
- DMG window-restart state now has an explicit public save/load continuation witness, causal omission checks, and an exact current-source compatibility pin.
- Captured 6,510 pre-change CGB boundary rows and added live plus exact-commit comparisons for both CGB execution modes.
- Added a source-bound DMG background/window/object workload with independently checked pixels, timing, and finite emulated work.
- The existing Linux perf-gate route now invokes a source-bound collector with one 600-second parent deadline and always-retained legacy and supplemental evidence.
- The source-bound report preserves the historical 4/4-executed, 0/4-passed corpus result and keeps final qualification pending its separate measured receipt.

---

## v0.5 DMG PPU Timing (Planning; owner-approved 2026-12-02)

**Status:** The owner approved the four-phase roadmap on 2026-12-02. Phase 25 discussion is complete; no implementation has started.
**Goal:** Implement fetch-latched DMG BG/window rendering and dot-driven mode-3 timing, qualified by a bounded, rights-checked software corpus and project-owned controls.
**Proposed phases:** Phase 25 admits fixtures and controls; Phase 26 implements fetch-latched pixels; Phase 27 adds window/object timing and shared boundaries; Phase 28 covers continuation, performance, and scope qualification. The combined cap is 32 plans across four phases.
**Boundaries:** DMG timing only; CGB timing remains unchanged. No physical hardware claim is made. Preserve every v0.4 accepted gap, release artifact, and the unreplayed failed Acid2 comparison. Before Phase 25 planning, the immutable plan-cap gate must distinguish the six retained v0.4 directories while rejecting unknown orphans.
**Next:** Plan Phase 25 — Admit DMG PPU Fixtures and Controls with `$gsd-plan-phase 25`.

**Research:** [v0.5 synthesis](research/v0.5/SUMMARY.md) · [requirements](REQUIREMENTS.md) · [decisions](context/DECISIONS.md).

## v0.4 Evidence Floor (Closed with accepted gaps: 2026-11-17)

**Product release:** Qualified `v0.4.0` was published on 2026-11-14 and was not changed by this closeout.

**Phases and plans:** Six phases, 33 plans; 32 plan summaries remain. Phase 24 Task 7 was not completed.
**Requirements:** 7/8 original v1 requirements are complete. FIXT-01 remains Pending and is deferred; see the archived traceability table.
**Closeout type:** `override_closeout`, directed by the owner on 2026-11-17. This records an administrative milestone close, not a claim that every phase verification is current.
**Known verification overrides:** 3 newly acknowledged, 2 carried forward from an earlier close (see STATE.md Deferred Items).
**Known gaps:** Phase 20, 21, and 23.1 verification is stale; Phase 24 Task 7 is incomplete; D-103's exact-final-head broad-suite gate is unfulfilled; FIXT-01 is Pending. The DMG-on-CGB Acid2 comparison remains failed at 19,840/19,840 pixels and was not replayed.

**Key accomplishments:**
- Published and independently reconciled the qualified v0.4.0 release.
- Delivered CGB progress and scene-feedback contracts.
- Admitted exact Acid2 controlled-composition derivatives and one model-scoped gbmicrotest case; kept the cross-model failure and all exclusions visible.
- Recorded source/rights no-go reasons for both named game candidates without inferring a license prohibition.
- Set the next recommended emulator scope to DMG PPU FIFO/fetcher and mode-3 timing, using a narrow source-qualified oracle set.

**Archive:** [roadmap](milestones/v0.4-ROADMAP.md) · [requirements](milestones/v0.4-REQUIREMENTS.md) · [audit](v0.4-MILESTONE-AUDIT.md) · [Phase 24 closeout](phases/GB-24-resolve-remaining-v0-4-evidence-and-verification-gaps/24-CLOSEOUT.md).
**Next:** v0.5 DMG PPU Timing is active above; its Phase 25 fixture admission plan is next.

## v0.3 Save States & Host Contract (Shipped: 2026-10-31)

**Delivered:** Exact-continuation native save states, numbered player slots, a safe POSIX host-process contract, v0.2 delivery-debt closure, and the qualified v0.3.0 release.

**Phases completed:** 4 phases (16–19), 35 plans, 105 recorded actual tasks.
**Closeout type:** override_closeout, explicitly selected by the owner on 2026-10-31. All 17 requirements are satisfied; audit `tech_debt`, integration 9/9 and flows 8/8. Phases 16–18 retain their original passed boundary reports despite the runtime projecting stale covered-file digests. Final implementation-head qualification and all four automated UAT closures are retained.
**Known verification overrides:** 1 newly acknowledged, 1 carried forward. The newly acknowledged standalone closeout-scan self-test still fails two cases outside CTest; the carried-forward Phase 14 clean-review acknowledgment remains disclosed.
**Known deferred items:** nine nonblocking audit debts plus the standalone helper failure (ten items); prior clean-review suppression is scanner bookkeeping, not additional product debt. [Exact dispositions](milestones/v0.3-CLOSEOUT.md).

**Key accomplishments:**
- Closed v0.2 release debt, archived its phase records, wired dormant checks, and added cumulative performance and CI/planning-budget gates; published v0.2.1.
- Added bounded portable native state APIs with transactional rejection and exact DMG/CGB continuation, including in-flight devices, RTC and cartridge RAM.
- Proved state completeness and continuation with corpus forks, field-omission mutants, hostile-load fuzzing and cross-platform canonical pins.
- Added numbered player slots, undo, failure-safe loading and input re-anchoring through the public API.
- Added atomic raw saves, bounded imports, periodic flush, frame-boundary SIGTERM save-and-exit, exit codes and machine-readable save formats to the host runner.
- Published v0.3.0 with scoped model/corpus/platform claims, exact-source receipts and a reconciled 22-asset readback; preserved the failed initial release and separately approved recovery.

**Stats:** 2026-10-24 → 2026-10-31 (8 calendar days), 32 commits through the audit head; 993 changed files, +290,082/−1,833 lines, dominated by evidence and fixtures. C source/headers under src/ and include/: 18,631 lines. Git range: v0.2 → 18a487a3. Task total comes from all 35 SUMMARY actuals records; the runtime reports 93 from body-text heuristics. Historical summaries, including frozen 19-06, are unchanged and task counts are not acceptance evidence.

**Archive:** [roadmap](milestones/v0.3-ROADMAP.md) · [requirements](milestones/v0.3-REQUIREMENTS.md) · [audit](milestones/v0.3-MILESTONE-AUDIT.md) · [integration audit](milestones/v0.3-INTEGRATION-AUDIT.md) · [phases](milestones/v0.3-phases/) · [state history](milestones/v0.3-STATE-ARCHIVE.md).

**Next:** proposed v0.4 Evidence Floor, not started. Owner-selected command: `/gsd-new-milestone`; fresh requirements and phases are defined there.

---

## v0.2 Color & Cartridge Breadth (Shipped: 2026-10-24)

**Delivered:** One rights-clear DMG game (Libbet) proven end to end, both headless and in the packaged player, against a frozen DMG-CPU-B regression baseline. MBC5, MBC2 and MBC3 cartridges were added, with a deterministic emulated-time RTC and a versioned battery block. One CGB silicon revision (CGB-CPU-E) runs in CGB and DMG-compatibility modes, with colour rendering, double speed and HDMA. All of it was published as the corpus- and model-qualified `v0.2.0` release.

**Phases completed:** 10 phases (7–15 plus inserted 15.1), 170 plans, 172 tasks
**Closeout type:** override_closeout. 28/28 requirements are satisfied and the audit is `tech_debt` with no blockers (integration 14/15, flows 6/6, all 10 phases Nyquist-compliant). The override is needed because the runtime reports the VERIFICATION.md files for Phases 7–15 as `stale`: later phases changed files those reports cover. Phase 15.1 is fresh. The owner chose to proceed on the re-audit at `5356d38`, which re-ran the cross-phase evidence (acceptance 74/74, focused cross-phase slice 290/290, DMG baseline pass, main push CI run 40114394844 green).
**Known verification overrides:** 1 newly acknowledged, 0 carried forward (see STATE.md Deferred Items). The open-artifact scanner reads Phase 14's `14-UAT-REVIEW.md`, a clean code review with 0 findings and 0 pending scenarios, as a UAT gap.

**Stats:**
- Timeline: 2026-10-10 → 2026-10-24 (15 days), 137 commits
- Git range: `2cfa221` (v0.1 archive) → `07204ac` (v0.2 re-audit)
- Change: 1,075 files, +406,951 / −1,111 lines (most of it pinned fixtures, receipts and planning evidence)
- Code: 14,644 lines of C in `src/` + `include/` (7,029 at v0.1); 54,384 lines of tracked C/C++ in total

**Key accomplishments:**
- **DMG game acceptance and frozen baseline.** Libbet v0.08 is admitted behind a fail-closed rights manifest and replayed by a shared gbinput stepper, both headless and through the packaged SDL3 player, to a guest-memory predicate with identical PCM digests. A 313-name DMG-CPU-B ledger was frozen and is gated by the live `dmg_baseline` CTest from Phase 8 onward.
- **Cartridge breadth.** A type-table mapper seam (MBC1 with no observable change) carries MBC5, MBC2 and MBC3. The MBC3 RTC runs on emulated time with explicit host catch-up and a versioned GBRT battery block. Evidence: Mooneye mbc2/mbc5 15/15 and rtc3test v004 transcripts that match the author's values.
- **CGB-CPU-E profile.** Model-gated banking, register visibility, RGB555 attribute and palette rendering, a DMG-compatibility palette and `--model` in the player. All 126 core functions carry MODEL tags and 66 GATE ids, mirrored in `docs/model-gates.md`.
- **Double speed and HDMA.** KEY1/STOP speed switching with a measured stall window (AGE 13/13) and general-purpose and HBlank HDMA (SameSuite 4/4). Split-run machine-state digests match uninterrupted runs.
- **Qualified v0.2.0 release.** A receipt-bound ledger covers 107 CGB cases (25 guest passes, 82 matched expected failures) and states explicitly that no CGB game-level evidence exists. The release also carries relocated C/C++ consumers, a disclosed 23.96% median DMG slowdown and a hosted 60-second libFuzzer campaign.
- **Release hardening (15.1).** Closeout scan and disposition ledgers. Point-in-time boundary verifiers (strict-head replay at boundary commits). An automated UAT closure that needs zero human checkpoints. Nyquist validation 82/82.

**Accepted tech debt (21 items, non-blocking):** see the `tech_debt` list in [v0.2-MILESTONE-AUDIT.md](milestones/v0.2-MILESTONE-AUDIT.md). Highlights:
- Twelve open LIM rows need an owner decision, and none was accepted (LIM-HIST-AUDIO-RED, LIM-HIST-M7 and LIM-SHIP11-UNCLASSIFIED were due at this audit). The hosted release rehearsal stays `not_verified`.
- Nothing in CTest or CI runs the Phase 8 contract verifiers.
- Some cell padding was stripped from the Phase 13 verification prose.
- Seven 15.1 validation rows read live state.
- Summaries 15.1-31..33 use the wrong frontmatter key.
- Review findings GR-IN-03 and GR2-IN-01 are deferred.
- Open PRs #75 and #78–92 (including release-please 0.2.1) are untriaged.

**Phase records not moved:** the phase directories for Phases 7–15.1 stay in `.planning/phases/`. `tests/CMakeLists.txt` and the closeout verifiers read files there (for example `GB-13-cgb-hdma/verify-hdma-closure.py` and the GB-15 UAT-closure phase), so moving them would break the test suite on main. Before these directories can be archived, the helpers they hold must move into `tests/`. Do that in the next milestone, or archive the directories with `/gsd-cleanup` once nothing references them. **Update:** Phase 16 moved them to `.planning/milestones/v0.2-phases/` and retargeted every reader.

**Archive:** [roadmap](milestones/v0.2-ROADMAP.md) · [requirements](milestones/v0.2-REQUIREMENTS.md) · [audit](milestones/v0.2-MILESTONE-AUDIT.md) · [integration audit](milestones/v0.2-INTEGRATION-AUDIT.md) · [phases](milestones/v0.2-phases/) · [quick tasks](milestones/v0.2-quick/)

---

## v0.1 Limited DMG Preview (Shipped: 2026-10-10)

**Delivered:** An installable, bounded C17 DMG core and optional SDL3 macOS player that run declared ROM-only/MBC1 software with timed video, input, scoped audio, and safe battery continuation, published as the qualified `v0.1.0` release.

**Phases completed:** 7 phases (1–6 plus inserted 06.1), 64 plans, 104 tasks
**Closeout type:** verified_closeout — all 7 phases `passed`, 35/35 requirements, audit `passed` (12/12 integration, 5/5 flows)
**Known verification overrides:** 0 newly acknowledged, 0 carried forward. The one open artifact (a Phase 5 `-Wunsequenced` deferred item) was confirmed fixed by `9436db0` and a clean warning-free rebuild, then marked `status: resolved`.

**Stats:**
- Timeline: 2026-10-02 → 2026-10-10 (9 days), 389 commits
- Git range: `fcfbd53` (initial) → `c21631a` (re-audit)
- Change: 393 files, +60,834 / −20 lines
- Code: 17,960 lines of C/C++ tracked (7,029 in `src/` + `include/`)

**Key accomplishments:**
- Relocatable `GabbaBoy::core` CMake package with opaque, bounded instances, typed ROM rejection, and relocated C/C++ consumers; required CI enforces an exact executed-test inventory and sanitizers.
- Timed SM83 CPU (base + CB sets), interrupts, HALT/STOP, divider/timer edges, and serial on a deterministic event timeline, qualified against a pinned, rights-cleared Mooneye CPU/timer subset.
- Timed PPU, OAM DMA, JOYP, and an optional SDL3 player running a byte-reproducible original interactive demo, with integer presentation and explicit model limits (D-025).
- MBC1 banking and fresh-process battery continuation that never corrupts a good save (bounded autosave, explicit final-save failure handling).
- Four-channel scoped DMG APU producing 48 kHz caller-owned PCM through a bounded SPSC ring, with clean host focus/device transitions.
- Exact-tag `v0.1.0` release: three core archives and a smoke-qualified macOS player, support ledger, performance receipt, fuzzing, and a downloaded-byte reconciled inventory.

**Accepted tech debt (info-level or declared scope limits):** see the audit's `tech_debt` list in [v0.1-MILESTONE-AUDIT.md](milestones/v0.1-MILESTONE-AUDIT.md). Highlights: wait-exact-head-ci.py info items (fail closed), physical CPU-B timing unmeasured, Windows archive-level package smoke re-deferred, Release-Please PR #41 (0.1.1) awaiting maintainer approval.

**Archive:** [roadmap](milestones/v0.1-ROADMAP.md) · [requirements](milestones/v0.1-REQUIREMENTS.md) · [phases](milestones/v0.1-phases/) · [quick tasks](milestones/v0.1-quick/)

---
