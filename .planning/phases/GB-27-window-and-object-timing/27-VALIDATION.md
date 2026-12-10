---
phase: "27"
slug: "window-and-object-timing"
status: validated
nyquist_compliant: true
wave_0_complete: true
created: "2026-12-05"
updated: "2026-12-05"
---

# Phase 27 — Validation Strategy

> Focused automated evidence for supported DMG window/object timing. The integrated cross-platform suite remains reserved for Phase 28 at its exact final head.

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | Existing C17 test executables, CTest and Python standard library |
| **Config file** | `tests/CMakeLists.txt`, inventory `tests/expected-tests.txt`, preset `CMakePresets.json` |
| **Quick run command** | `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_object_(tracer|composition|palette|progress|evidence_controls)|ppu_window_(restart|object)|ppu_shared_boundary|state_object_(tracer|bounds))$'` |
| **Phase gate command** | At the final implementation revision, run `python3 -I tests/scripts/verify-ppu-fixtures.py --capture-phase27-gate --rev "$(git rev-parse HEAD)"` to execute and capture the exact configure, build and CTest commands below. Commit the generated transcript, output artifacts and evidence report, then run `python3 -I tests/scripts/verify-ppu-fixtures.py --check-object-evidence --rev "$(git rev-parse HEAD)"`. |
| **Observed CTest runtime** | 51.774 seconds on the final review-disposition allowlist implementation revision; timing is operational context, not correctness evidence. |

## Per-Plan Verification Map

The threat IDs below are the unique mitigations listed in each owning plan. Positive and causal-negative controls ran at implementation head `2b5dba27dcf1a33cc2803df1e78b91187b0754a0` as part of the 64-test selection.

| Plan/task, wave | Requirement | Threat ref | Positive controls | Causal-negative signal | Result |
|-----------------|-------------|-------------|-------------------|------------------------|--------|
| 27-01 Tasks 1–2, Wave 1 | PPU-04 | T-27-01, T-27-02, T-27-03 | `ppu_object_tracer`, `ppu_object_latch_controls`, `state_object_tracer`, `state_object_bounds` | Distinct latch/ownership observations and hostile object-state bounds must reject or differ as declared. | PASS |
| 27-02 Tasks 1–2, Wave 2 | PPU-04 | T-27-04, T-27-05 | `ppu_object_composition`, `ppu_object_composition_controls`, `ppu_object_palette`, `ppu_object_palette_controls`, `ppu_owned_pixel_controls` | Wrong rank, transparency, palette and lower-ranked-object mutations must be detected. | PASS |
| 27-03 Tasks 1–2, Wave 3 | PPU-04, PPU-05 | T-27-06, T-27-07, T-27-08 | `ppu_object_progress`, `ppu_object_progress_controls`, `ppu_output_160`, `ppu_output_160_controls`, `ppu_owned_pixel_controls` | Duplicate/no-progress, fixed-duration, early completion and incorrect clipping mutations must fail. | PASS |
| 27-04 Tasks 1–2, Wave 4 | PPU-05 | T-27-09, T-27-10, T-27-11 | `ppu_window_restart`, `ppu_window_restart_controls`, `ppu_window_object`, `ppu_window_object_controls` | Stale FIFO/cursor, X reset, repeat trigger and lost-history mutations must fail. | PASS |
| 27-05 Tasks 1–2, Wave 5 | PPU-06 | T-27-12, T-27-13 | `ppu_shared_boundary`, `ppu_shared_boundary_controls`, `dma_ppu_shifted_boundary`, `dma_ppu_shifted_boundary_controls`, `ppu_stall_cadence_controls`, mode/STAT/LY and DMA collision tests | Early/late/duplicate boundary, altered cadence and DMA-neighbor mutations must fail. | PASS |
| 27-06 Tasks 1–2, Wave 6 | PPU-04, PPU-05, PPU-06 | T-27-14, T-27-15, T-27-16 | `state_fetch_forks`, `state_fetch_omission_controls`, `state_fork_inventory_controls`, `state_identity`, `state_semantic_bounds`, `state_object_tracer` | Omitted or malformed continuation fields and receiver-state divergence must reject before apply. | PASS |
| 27-07 Tasks 1–2, Wave 7 | PPU-04, PPU-05, PPU-06 | T-27-17, T-27-18 | `state_field_census`, `state_field_census_controls`, `state_codec_mutant_controls`, `state_pin_planning`, `state_portable_pins`, `state_pin_controls`, `state_format_contract`, `state_canonical` | Wrong descriptor order/width, leaked test-only fields, stale/mixed pins and invalid wire bytes must fail. | PASS |
| 27-08 Tasks 1–2, Wave 8 | PPU-04, PPU-05, PPU-06 | T-27-19, T-27-20 | `ppu_object_evidence_controls`, all four required families, immutable `--check-object-evidence` | Wrong source/expectation, missing or ineffective negative, broadened/hardware/image claim, changed historical identity, missing new-state control and stale CTest selection must reject with the declared diagnostics. | PASS |

All 64 selected CTests passed. The exact selected and passing name lists, output artifacts, transcript digest and command observations are in `27-EVIDENCE.md`.

## Initial Exact Focused Gate (Historical Record)

The implementation and test-registration commit is `2b5dba27dcf1a33cc2803df1e78b91187b0754a0`. Configuration was run after that commit so immutable CTest helpers captured the exact implementation revision.

```sh
cmake --preset phase1 -DGBB_STATE_PIN_BASE_REV=cd722b8e9b8fccdef1e4e196f0ceef12b020abbd
cmake --build --preset phase1 --target test_ppu test_dma test_state_codec test_state_fork test_state_fork_mutant
ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_object_.*|ppu_window_(restart|restart_controls|object|object_controls)|ppu_output_160(_controls)?|ppu_shared_boundary(_controls)?|ppu_stall_cadence(_controls)?|dma_ppu_shifted_boundary(_controls)?|ppu_fetch_(window|palette|startup|fifo|partition|controls|mutant_controls)|ppu_owned_(pixel|boundary)_controls|frame_composition_(bg|window|sprites|priority)|ppu_timing_(fetch|modes|stat|lcd|partition)|dma_(ppu_overlap|oam_entry39|oam_entry39_reset|active_mode_matrix|ppu_cpu_collision|ppu_word_boundaries)|state_object_(tracer|bounds)|state_fetch_.*|state_identity|state_semantic_bounds|state_canonical|state_format_contract|state_field_census|state_field_census_controls|state_codec_mutant_controls|state_reachable_saveable_dmg|state_reachable_saveable_cgb|state_pin_planning|state_portable_pins|state_pin_controls|state_slice_invariance|state_fork_inventory_controls)$'
python3 -I tests/scripts/verify-ppu-fixtures.py --check-object-evidence --rev "$(git rev-parse HEAD)"
```

| Command | Exit | Observed seconds | Result |
|---------|------|------------------|--------|
| Configure | 0 | 18.244 | Required Phase 26 baseline pin configured. |
| Build | 0 | 0.533 | All five requested test targets built. |
| CTest | 0 | 64.555 | `100% tests passed out of 64`; 64 selected, 64 passed, 0 failed. |
| Immutable evidence check | 0 | 13.729 including 13 self-tests | Qualified report accepted with 17 bound source/test blobs, seven prior summaries and declared scope/history. |

CTest output SHA-256: `21663ab732312ab384093b495d7d4027aa5dc60753774836491487b913489bba`. Runtime is recorded as an observation and not treated as a pass signal.

## Failure Diagnosis and Bounded Retest

The first prescribed CTest run selected 64 tests and exposed two stale mutation-seed anchors: `ppu_fetch_mutant_controls` still targeted the pre-window-restart source block, and `state_codec_mutant_controls` still targeted the old 206-field census. The intended cursor-reset and test-only-wire-leak negatives were unchanged. The seeds were retargeted to the current committed window branch and the final 221-field descriptor, and `verify-state-mutants.py` was added to the immutable source identity set.

The two affected tests then passed together in 14.60 seconds. The final exact-head run passed all 64 tests. A separate evidence-format issue found while validating the result was also corrected: the evidence checker now expects CTest’s actual success line, and its synthetic qualified-record test proves the same format is accepted.

## Previous Review-fix Gate Capture

The final review-fix implementation and checker revision is `16f7941298fd499a028c040fab7904bedd928328`. The capture command ran the fixed configure, build and 64-test CTest commands above sequentially, then stored their bounded output and CTest's generated `LastTest.log` in the versioned Phase 27 transcript artifact set.

Only occurrences of the exact resolved checkout-root bytes were replaced with `@PROJECT_ROOT@` before output hashing. The version 1 transcript records this rule, exact commands, exit statuses, test names and result lists. The checker validates the committed artifact hashes, the CTest summary and the selected/pass rows parsed from `LastTest.log`.

| Command | Exit | Observed seconds | Result |
|---------|------|------------------|--------|
| Configure | 0 | 15.721 | Required Phase 26 baseline pin configured. |
| Build | 0 | 0.409 | All five requested test targets built. |
| CTest | 0 | 59.459 | `100% tests passed out of 64`; 64 selected, 64 passed, 0 failed. |

Transcript SHA-256: `adea760a9b92cafe3caff61604fdc7298e88be4842dd7f1618432a285ab0315d`. The CTest `LastTest.log` artifact is 54,947 bytes; its SHA-256 is `c9d6c9d4ebcf7f5b40efead2ca3321463b616ea81397491743ccbd7f800ccfb2`.

After the transcript and report were committed at `e9450f53`, `--check-object-evidence` accepted the immutable Phase 27 evidence. The registered `ppu_object_evidence_controls` CTest passed, and its 14 self-tests all passed, including a genuine transcript positive and rejection of forged digest, summary and passed-name fields.

## Prior Bookkeeping-allowlist Gate Capture (before the disposition finding)

The final checker implementation revision is `dde38907043cc3daf5b1d7aceb9e61487ea8adc2`. The capture command ran the fixed configure, build and 64-test CTest commands above sequentially, then refreshed the versioned transcript and bounded output artifacts from their unchanged committed predecessors.

Only occurrences of the exact resolved checkout-root bytes were replaced with `@PROJECT_ROOT@` before output hashing. The version 1 transcript records this rule, exact commands, exit statuses, test names and result lists. The checker accepts only the exact Phase 27 review, review-fix and UAT paths as added post-implementation bookkeeping; no disposition report was created.

| Command | Exit | Observed seconds | Result |
|---------|------|------------------|--------|
| Configure | 0 | 14.715 | Required Phase 26 baseline pin configured. |
| Build | 0 | 0.281 | All five requested test targets built. |
| CTest | 0 | 53.369 | `100% tests passed out of 64`; 64 selected, 64 passed, 0 failed. |

Transcript SHA-256: `038e40e830357a005616e646799e391cc88f4d0d07bc06e6bac54952cd823d4d`. The CTest `LastTest.log` artifact is 55,119 bytes; its SHA-256 is `d53a8b0f72e909f334a888a024e867365cfc1ec6edd5ae014b57d39d52b70153`.

At evidence commit `98b54f92`, the immutable evidence check passed and `ppu_object_evidence_controls` passed 1/1; its 15 checker tests passed with no skips. The automated UAT closure was regenerated through `verify-uat-closure.py` with implementation revision `dde38907043cc3daf5b1d7aceb9e61487ea8adc2`; its closure check passed for 25 automated deliverables, and its self-test passed with 21 controls.

## Final Review-disposition Gate Capture

The final checker implementation revision is `72b066b9781103b166afd2267de5d34d69796671`. It explicitly allows the exact `27-REVIEW-DISPOSITION.md` path and still rejects unrelated phase paperwork, plan paths, and source paths. The fresh configure, build, and focused CTest capture ran at that exact revision. The evidence-only commit was then integrated onto the existing Phase 26 branch at `4a693cce791955548ceeab32ca623f68341f82e4`, preserving the review and disposition history.

| Command | Exit | Observed seconds | Result |
|---------|------|------------------|--------|
| Configure | 0 | 15.405 | Required Phase 26 baseline pin configured. |
| Build | 0 | 0.363 | All five requested test targets built. |
| CTest | 0 | 51.774 | `100% tests passed out of 64`; 64 selected, 64 passed, 0 failed. |

Transcript SHA-256: `26c807efbc39024c1c9405e89a15ea7a95019b359cecb86b02b722d646e3741a`. The CTest `LastTest.log` artifact is 55,119 bytes; its SHA-256 is `4b0d8e22b755d78302c15f4066861b093ba84a1fcc4f7b5215f73d8d37432524`.

At integrated evidence commit `4a693cce`, the immutable object-evidence check passed with 17 bound source/test blobs, seven prior summaries, and all 64 focused tests recorded. The registered `ppu_object_evidence_controls` CTest passed 1/1; all 15 checker controls passed with no skips. The automated UAT closure was regenerated through `verify-uat-closure.py` against implementation revision `72b066b9781103b166afd2267de5d34d69796671`; its closure check passed with 25 automated deliverables, zero human checkpoints and zero gaps, and its self-test passed with 21 controls.

## Cross-phase Regression Follow-up (2026-12-05)

The configured `phase1` CTest preset contains 1,993 tests. A bounded run under its existing 600-second limit reached 640 tests and then timed out; five failures had appeared before the timeout. The run is incomplete and is not reported as a suite pass. The phase contract reserves this full preset for Phase 28's exact final head, so Phase 27 does not repeat it.

The five failures were traced and corrected:

- `ppu_protocol_offline_controls` and `ppu_protocol_boundary_controls` rejected Phase 27's intentional core update because their frozen Phase 25 boundary check only recognized the Phase 26 source. The check now selects exact pinned Phase 26 or Phase 27 core blobs and does not infer the boundary exception from live ancestry.
- `dma_vram_lock` and `dma_oam_lock` expected the bus to remain locked at T+496. That sample is the first HBlank read; the test expectations now match the values already produced by the pinned Phase 26 core (`0x33` for VRAM and `0x55` for OAM). No production timing code changed.
- `ppu_fetch_evidence_controls` constructed historical Phase 26 evidence from the current Phase 27 checkout. Its synthetic repository now starts from the pinned Phase 26 report revision and binds the report to the pinned Phase 26 implementation.

The five corrected controls passed together, and the bounded cross-phase selection passed 66/66 in 64.99 seconds with CTest parallelism set to four. That selection included all 64 focused Phase 27 cases and the C and C++ consumer-contract controls. This establishes those targeted regressions are corrected; it does not establish that all 1,993 tests pass.

## Final Exact Gate Capture

The final implementation revision is `86d157f590b25202c153e592a7de993034067ee3`. The capture reran configure, the five required test targets, and the exact 64-test Phase 27 selection at that committed revision.

| Command | Exit | Observed seconds | Result |
|---------|------|------------------|--------|
| Configure | 0 | 14.495 | Required Phase 26 baseline pin configured. |
| Build | 0 | 0.276 | All five requested test targets built. |
| CTest | 0 | 53.057 | `100% tests passed out of 64`; 64 selected, 64 passed, 0 failed. |

Transcript SHA-256: `9ce91f12862b25038e7a6a73728063e0e2b57f0572e336057669a0d339d59bd7`. The CTest `LastTest.log` artifact is 55,119 bytes; its SHA-256 is `bf39a01cc242c2b8f9cb824fbd41a2cebf81b9eeb31f8154e38d10e027140b62`.

At evidence commit `aee06ebaf5c41cb7f3c640570a15c00a4c380166`, `--check-object-evidence` passed against the committed tree: 17 source/test blobs, seven prior summaries, and all 64 captured tests matched. The registered `ppu_object_evidence_controls` CTest passed 1/1, and all 15 evidence-checker controls passed. Integrated qualification remains reserved for Phase 28.

## Wave 0 Requirements

- [x] Independent object/window/boundary tables and negative controls were authored in their owning plans before implementation; their final local test families are listed above.
- [x] New focused controls were registered in `tests/CMakeLists.txt` and `tests/expected-tests.txt` without adding dependencies.
- [x] Existing private PPU observer seams and per-instance production state were reused; this plan added no observer or product behavior.
- [x] Public save-state cuts and omission/refusal controls are included in the selected state families.

## Scope and Evidence Limits

- The test run covers original project-owned software controls and serialized-state behavior at the stated implementation revision.
- Phase 25 remains 4/4 executed and 0/4 passing; all five historical Mealybug candidates remain excluded. Neither corpus was replayed.
- The model is the DMG-CPU-B software timing model. No physical-hardware measurement or equivalence is claimed.
- PPU-04 concurrency, PPU-05 unclassified behavior, and PPU-06 boundary/precision remain unresolved probes.
- PPU-04/05/06 remain incomplete; Phase 28 owns integrated exact-final-head qualification.
- No gameplay, manual owner UAT, historical ROM, Mealybug image or hardware check ran.

## Validation Sign-Off

- [x] Every plan maps to an owning task, named tests, threat references and a causal-negative signal.
- [x] Wave 0 obligations are represented by independently authored controls and registered test inventory.
- [x] Focused positives and negatives pass at the committed implementation head.
- [x] The integrated final-head suite remains reserved for Phase 28.
- [x] No watch-mode flags were used.
- [x] Qualified evidence report passes the immutable checker at its committed evidence revision.
- [x] Nyquist coverage is complete for this phase’s local software scope.

**Approval:** The focused software gate and immutable evidence check passed; protected PR review/check/merge conditions remain downstream.

## Validation Audit 2026-12-05

| Metric | Count |
|---|---|
| Gaps found | 0 |
| Resolved | 0 |
| Escalated | 0 |
