# Phase 27 Software Evidence

This record binds Phase 27's project-owned software controls to immutable implementation, expectation, and prior-summary bytes. It does not claim hardware equivalence.

**Evidence stage:** `qualified`

**Implementation revision:** `86d157f590b25202c153e592a7de993034067ee3`

**Independent expectations:** `phase:GB-27-window-and-object-timing/27-EXPECTATIONS.md` SHA-256 `b122235034befc9f5ca48d7ca080499e131e7c0842a313fc0dbb77d16bd77585`

## Bound production and test blobs

| Bound production/test file | SHA-256 |
|---|---|
| `docs/state-format.md` | `ab92701591ffd2802664855679c4a51c4bc92ffaee0da4c201d13df534d6bc47` |
| `src/core/gabbaboy.c` | `83d71e2cd8db701db7e6eefd2f9bbc97ed7e804074a3eff5a773644cf8b37e2f` |
| `src/core/gabbaboy_test.h` | `9909fd21d42b497ccfe4b701dd1b972e0b60a852a350e42e6fc96e4ec1ad2ac8` |
| `tests/CMakeLists.txt` | `bc6ee6ef9dcf6868a9b8fad5d78bebc8ea9ad053202fdd3f9457e1f231406534` |
| `tests/baseline/state-goldens-v1.json` | `0bc9c0efb1ab7cdab1976e9f9743ac7314f72d21cabe7f5efa625b54b9ace5c6` |
| `tests/data/state-compatibility.json` | `f52670079918f8108e71d07a71bfffe3c01e77656aa0dec1269205a5b6c6483a` |
| `tests/data/state-forks.json` | `dc79c14e8a10c90a4408308386465eb26f12ae22544ed4c64d2fbd519029dc72` |
| `tests/expected-tests.txt` | `5b170cb03ac7d89a0a02daf14d2a4b0fa58970c81f0a943aafc75a1abb8b79dd` |
| `tests/scripts/verify-ppu-fixtures.py` | `158ddd579fb4587287d7a198f822288ca1368bc1a41e2bac8b83c44fe4eae0ad` |
| `tests/scripts/verify-state-contract.py` | `bb23a7d00cc5cda75e6e56fc6afce86bb5fdc48b771751f6c284057d74fd6f68` |
| `tests/scripts/verify-state-forks.py` | `11a6602c6b4c10232787f1572e6d413f4911e72017523997d2a500a5e9eb6ea7` |
| `tests/scripts/verify-state-mutants.py` | `2e6070eccfd0fa518565179d50600027b618e4dffbb669f763a203162874924a` |
| `tests/scripts/verify-state-pins.py` | `25138446e279c818f1c2beb77af37e599522754993441d9f441a683030a691af` |
| `tests/test_dma.c` | `b7c6cab8e95d1781ab9ed268421d75549a1e8ca003e534bfd3cab292e4aa59b2` |
| `tests/test_ppu.c` | `a946c6c3d5e63dc40d23d1663bd058baae04618e00ea46d40334574b24252344` |
| `tests/test_state_codec.c` | `16cc21e2ad33e920fa52a5918e1b81d4324ac31beaa877cdc8169b827cb997d0` |
| `tests/test_state_fork.c` | `a5cb6ab1cb64d6a3a3ea7fb92aefdd972371c1eb5dc3756ecdefd534dd050a06` |

## Prior plan source and coverage identities

| Prior plan | Source revision | Summary SHA-256 | Passing coverage rows |
|---|---|---|---:|
| `phase:GB-27-window-and-object-timing/27-01-SUMMARY.md` | `c0c83218b866fcfb798fcc70dc42e331a7881f71` | `005c8435eb075d3dfbc6fd29e3863e756ea0bfa729ff7f7a413e99a6d06dce33` | 3 |
| `phase:GB-27-window-and-object-timing/27-02-SUMMARY.md` | `7ba0f932ab33bd9ef3117c339435ec18d01a16a9` | `bde918b0a23843188dd17e07c8ddd6d7791d752ac3b9e1bb3afd3d059bd5cbc8` | 3 |
| `phase:GB-27-window-and-object-timing/27-03-SUMMARY.md` | `6f3a76eebca7e66359425c35896b6ac71a430f8e` | `806726f83f34fa2b3d56b202960d85bb79019640b55ea7d88c90914870ea94bd` | 3 |
| `phase:GB-27-window-and-object-timing/27-04-SUMMARY.md` | `19bb19549c2a3093b989bf0589e5c6033072724e` | `ae36559885ff0c1e821064c937466aea3ed0b389b6341371843ead8fcd9f9a82` | 4 |
| `phase:GB-27-window-and-object-timing/27-05-SUMMARY.md` | `0ff396dab8caa36d29eed7165e5f504ee30060cc` | `9b8d3ac278bc1fbdf32436fb239940b924a0aa830c305dfb4a3715ba1a8bad42` | 2 |
| `phase:GB-27-window-and-object-timing/27-06-SUMMARY.md` | `f67f3acd5ca9f3f5a89ef65e63c3269aaafb3425` | `6ef8397cf442e97b66f84e94ff130ffcafa801238f52e111ec2cb26cb59797c0` | 3 |
| `phase:GB-27-window-and-object-timing/27-07-SUMMARY.md` | `34531d2443042f51cf00d18ae2efbf60bfc472ec` | `79c77c007a3af8d778325faab2cce98df6de701b0b72f9a9678fc9c3e9e5fb3d` | 4 |

## Focused control families

| Family | Focused controls |
|---|---|
| `boundaries` | `ppu_shared_boundary`, `dma_ppu_shifted_boundary`, `ppu_owned_boundary_controls`, `ppu_timing_modes`, `ppu_timing_stat`, `dma_active_mode_matrix`, `dma_ppu_overlap` |
| `new_state` | `state_object_tracer`, `state_object_bounds`, `state_fetch_forks`, `state_fetch_omission_controls`, `state_fork_inventory_controls`, `state_identity`, `state_semantic_bounds`, `state_canonical`, `state_format_contract`, `state_field_census`, `state_field_census_controls`, `state_codec_mutant_controls`, `state_reachable_saveable_dmg`, `state_reachable_saveable_cgb`, `state_pin_planning`, `state_portable_pins`, `state_pin_controls`, `state_slice_invariance` |
| `pixels` | `ppu_object_tracer`, `ppu_object_composition`, `ppu_object_palette`, `ppu_owned_pixel_controls`, `ppu_fetch_palette`, `ppu_fetch_window`, `frame_composition_bg`, `frame_composition_window`, `frame_composition_sprites`, `frame_composition_priority` |
| `progress` | `ppu_object_progress`, `ppu_output_160`, `ppu_fetch_startup`, `ppu_fetch_fifo`, `ppu_stall_cadence` |

## Evidence-corruption controls

| Mutation | Expected result | Exact diagnostic |
|---|---|---|
| `wrong_source` | rejected | `Phase 27 source blob identity differs: src/core/gabbaboy.c` |
| `wrong_expectations` | rejected | `Phase 27 authored expectation blob identity differs` |
| `missing_negative` | rejected | `Phase 27 evidence lacks required causal negative: wrong_source` |
| `ineffective_negative` | rejected | `Phase 27 causal negative did not reject as declared: wrong_source` |
| `hardware_claim` | rejected | `Phase 27 hardware measurement or equivalence claim is forbidden` |
| `image_claim` | rejected | `Phase 27 historical Mealybug image evidence was promoted` |
| `broadened_scope` | rejected | `Phase 27 ordinary-window/object scope is broadened or altered` |
| `historical_denominator` | rejected | `Phase 27 historical Mooneye denominator or outcomes changed` |
| `phase26_identity` | rejected | `Phase 27 exact Phase 25/26 historical identities changed` |
| `missing_new_state` | rejected | `Phase 27 evidence lacks new-state continuation controls` |
| `summary_coverage` | rejected | `Phase 27 prior summary coverage or source identity changed` |

## Historical Phase 25/26 record

Phase 25 baseline implementation `9e7458fdf93b458786cc3b2abf35aa74cb0f75f1`: 4/4 executed, 0/4 passed; all five historical Mealybug IDs remain excluded. Baseline SHA-256: `0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3`.

Phase 26 D-298 report tree `12a4a295b4ff4aedb96d2a88a07259949cca1e50` has SHA-256 `952dd66da1d53115640b376cd2e2514d4f16df3b41a51e19ec560edba3620cf2` and binds implementation `5ee9f89632cb3b4f077fb9df988744b66b4277f7`, continuation source `459c953c05a64096735bc727d8fb3609cd18fa80`, and continuation evidence `2824491d470426bffee3ed2c78cdc6c9425d6711` to the prior 2/2 disposition.

## Focused local verification

Tested implementation head: `86d157f590b25202c153e592a7de993034067ee3`.

Configure: `cmake --preset phase1 -DGBB_STATE_PIN_BASE_REV=cd722b8e9b8fccdef1e4e196f0ceef12b020abbd` — exit 0 (14.495 seconds).

Build: `cmake --build --preset phase1 --target test_ppu test_dma test_state_codec test_state_fork test_state_fork_mutant` — exit 0 (0.276 seconds).

CTest: `ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_object_.*|ppu_window_(restart|restart_controls|object|object_controls)|ppu_output_160(_controls)?|ppu_shared_boundary(_controls)?|ppu_stall_cadence(_controls)?|dma_ppu_shifted_boundary(_controls)?|ppu_fetch_(window|palette|startup|fifo|partition|controls|mutant_controls)|ppu_owned_(pixel|boundary)_controls|frame_composition_(bg|window|sprites|priority)|ppu_timing_(fetch|modes|stat|lcd|partition)|dma_(ppu_overlap|oam_entry39|oam_entry39_reset|active_mode_matrix|ppu_cpu_collision|ppu_word_boundaries)|state_object_(tracer|bounds)|state_fetch_.*|state_identity|state_semantic_bounds|state_canonical|state_format_contract|state_field_census|state_field_census_controls|state_codec_mutant_controls|state_reachable_saveable_dmg|state_reachable_saveable_cgb|state_pin_planning|state_portable_pins|state_pin_controls|state_slice_invariance|state_fork_inventory_controls)$'` — exit 0 (53.057 seconds).

Observed CTest summary: `100% tests passed out of 64`. The exact selected and passing test list is parsed from the committed CTest `LastTest.log` artifact at `.planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/ctest.last-test-log.txt` (SHA-256 `bf39a01cc242c2b8f9cb824fbd41a2cebf81b9eeb31f8154e38d10e027140b62`), bound by the versioned transcript at `.planning/phases/GB-27-window-and-object-timing/27-GATE-TRANSCRIPT-v1.json` (SHA-256 `9ce91f12862b25038e7a6a73728063e0e2b57f0572e336057669a0d339d59bd7`). CTest stdout artifact SHA-256 is `a71e0782936797866ce7b83b9c5f9734c041f5faf57cc7c6dd72b348d3de44a9`.

- `dma_active_mode_matrix` — passed
- `dma_oam_entry39` — passed
- `dma_oam_entry39_reset` — passed
- `dma_ppu_cpu_collision` — passed
- `dma_ppu_overlap` — passed
- `dma_ppu_shifted_boundary` — passed
- `dma_ppu_shifted_boundary_controls` — passed
- `dma_ppu_word_boundaries` — passed
- `frame_composition_bg` — passed
- `frame_composition_priority` — passed
- `frame_composition_sprites` — passed
- `frame_composition_window` — passed
- `ppu_fetch_controls` — passed
- `ppu_fetch_fifo` — passed
- `ppu_fetch_mutant_controls` — passed
- `ppu_fetch_palette` — passed
- `ppu_fetch_partition` — passed
- `ppu_fetch_startup` — passed
- `ppu_fetch_window` — passed
- `ppu_object_composition` — passed
- `ppu_object_composition_controls` — passed
- `ppu_object_evidence_controls` — passed
- `ppu_object_latch_controls` — passed
- `ppu_object_palette` — passed
- `ppu_object_palette_controls` — passed
- `ppu_object_progress` — passed
- `ppu_object_progress_controls` — passed
- `ppu_object_tracer` — passed
- `ppu_output_160` — passed
- `ppu_output_160_controls` — passed
- `ppu_owned_boundary_controls` — passed
- `ppu_owned_pixel_controls` — passed
- `ppu_shared_boundary` — passed
- `ppu_shared_boundary_controls` — passed
- `ppu_stall_cadence` — passed
- `ppu_stall_cadence_controls` — passed
- `ppu_timing_fetch` — passed
- `ppu_timing_lcd` — passed
- `ppu_timing_modes` — passed
- `ppu_timing_partition` — passed
- `ppu_timing_stat` — passed
- `ppu_window_object` — passed
- `ppu_window_object_controls` — passed
- `ppu_window_restart` — passed
- `ppu_window_restart_controls` — passed
- `state_canonical` — passed
- `state_codec_mutant_controls` — passed
- `state_fetch_forks` — passed
- `state_fetch_omission_controls` — passed
- `state_fetch_tracer` — passed
- `state_field_census` — passed
- `state_field_census_controls` — passed
- `state_fork_inventory_controls` — passed
- `state_format_contract` — passed
- `state_identity` — passed
- `state_object_bounds` — passed
- `state_object_tracer` — passed
- `state_pin_controls` — passed
- `state_pin_planning` — passed
- `state_portable_pins` — passed
- `state_reachable_saveable_cgb` — passed
- `state_reachable_saveable_dmg` — passed
- `state_semantic_bounds` — passed
- `state_slice_invariance` — passed

## Model scope and open assumptions

Model: DMG-CPU-B software timing model; not a hardware measurement.

Supported scope:
- ordinary DMG object composition, arbitration, clipping, and progress covered by authored controls
- ordinary DMG window entry at WX 7, 10, and 166, including the authored object coincidences
- the shared software transfer boundary after exactly 160 visible outputs

Unsupported scope:
- WX below 7, complex mid-transfer WX changes, and LCDC/window toggles
- physical DMG dot ordering, half-dot hardware precision, and hardware equivalence
- using Mooneye CPU/M-cycle observation windows as internal dot-level proof
- same-instance host-thread concurrency guarantees

Unresolved probes (retained):
- PPU-04 / concurrency: unresolved
- PPU-05 / unclassified: unresolved
- PPU-06 / boundary: unresolved
- PPU-06 / precision: unresolved

Judgment review:
- PPU-04: exact-head source/evidence reviewed; D-297 preserved; judgment review, not a mechanical pass or owner decision
- PPU-05: exact-head source/evidence reviewed; D-297 preserved; judgment review, not a mechanical pass or owner decision
- PPU-06: exact-head source/evidence reviewed; D-297 preserved; judgment review, not a mechanical pass or owner decision

All three requirements remain incomplete: PPU-04/05 are Gaps Found and PPU-06 is Pending. The Phase 28 integrated exact-final-head qualification has not run. No historical ROM, Mealybug image, gameplay, manual owner UAT, or physical-hardware check ran for this plan.

## Machine-checkable Phase 27 evidence record

```json
{
  "causal_negatives": [
    {
      "diagnostic": "Phase 27 source blob identity differs: src/core/gabbaboy.c",
      "id": "wrong_source",
      "outcome": "rejected"
    },
    {
      "diagnostic": "Phase 27 authored expectation blob identity differs",
      "id": "wrong_expectations",
      "outcome": "rejected"
    },
    {
      "diagnostic": "Phase 27 evidence lacks required causal negative: wrong_source",
      "id": "missing_negative",
      "outcome": "rejected"
    },
    {
      "diagnostic": "Phase 27 causal negative did not reject as declared: wrong_source",
      "id": "ineffective_negative",
      "outcome": "rejected"
    },
    {
      "diagnostic": "Phase 27 hardware measurement or equivalence claim is forbidden",
      "id": "hardware_claim",
      "outcome": "rejected"
    },
    {
      "diagnostic": "Phase 27 historical Mealybug image evidence was promoted",
      "id": "image_claim",
      "outcome": "rejected"
    },
    {
      "diagnostic": "Phase 27 ordinary-window/object scope is broadened or altered",
      "id": "broadened_scope",
      "outcome": "rejected"
    },
    {
      "diagnostic": "Phase 27 historical Mooneye denominator or outcomes changed",
      "id": "historical_denominator",
      "outcome": "rejected"
    },
    {
      "diagnostic": "Phase 27 exact Phase 25/26 historical identities changed",
      "id": "phase26_identity",
      "outcome": "rejected"
    },
    {
      "diagnostic": "Phase 27 evidence lacks new-state continuation controls",
      "id": "missing_new_state",
      "outcome": "rejected"
    },
    {
      "diagnostic": "Phase 27 prior summary coverage or source identity changed",
      "id": "summary_coverage",
      "outcome": "rejected"
    }
  ],
  "control_families": {
    "boundaries": [
      "ppu_shared_boundary",
      "dma_ppu_shifted_boundary",
      "ppu_owned_boundary_controls",
      "ppu_timing_modes",
      "ppu_timing_stat",
      "dma_active_mode_matrix",
      "dma_ppu_overlap"
    ],
    "new_state": [
      "state_object_tracer",
      "state_object_bounds",
      "state_fetch_forks",
      "state_fetch_omission_controls",
      "state_fork_inventory_controls",
      "state_identity",
      "state_semantic_bounds",
      "state_canonical",
      "state_format_contract",
      "state_field_census",
      "state_field_census_controls",
      "state_codec_mutant_controls",
      "state_reachable_saveable_dmg",
      "state_reachable_saveable_cgb",
      "state_pin_planning",
      "state_portable_pins",
      "state_pin_controls",
      "state_slice_invariance"
    ],
    "pixels": [
      "ppu_object_tracer",
      "ppu_object_composition",
      "ppu_object_palette",
      "ppu_owned_pixel_controls",
      "ppu_fetch_palette",
      "ppu_fetch_window",
      "frame_composition_bg",
      "frame_composition_window",
      "frame_composition_sprites",
      "frame_composition_priority"
    ],
    "progress": [
      "ppu_object_progress",
      "ppu_output_160",
      "ppu_fetch_startup",
      "ppu_fetch_fifo",
      "ppu_stall_cadence"
    ]
  },
  "expectations": {
    "ref": "phase:GB-27-window-and-object-timing/27-EXPECTATIONS.md",
    "sha256": "b122235034befc9f5ca48d7ca080499e131e7c0842a313fc0dbb77d16bd77585"
  },
  "focused_gate": {
    "build": {
      "command": "cmake --build --preset phase1 --target test_ppu test_dma test_state_codec test_state_fork test_state_fork_mutant",
      "elapsed_seconds": 0.276,
      "exit_code": 0,
      "stderr": {
        "path": ".planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/build.stderr.txt",
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "size_bytes": 0
      },
      "stdout": {
        "path": ".planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/build.stdout.txt",
        "sha256": "643667466c004505bcdae297b5fe8bd096cffca92f9522d0086e1ccb4f900180",
        "size_bytes": 648
      }
    },
    "configure": {
      "command": "cmake --preset phase1 -DGBB_STATE_PIN_BASE_REV=cd722b8e9b8fccdef1e4e196f0ceef12b020abbd",
      "elapsed_seconds": 14.495,
      "exit_code": 0,
      "stderr": {
        "path": ".planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/configure.stderr.txt",
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "size_bytes": 0
      },
      "stdout": {
        "path": ".planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/configure.stdout.txt",
        "sha256": "b77ef1b5aebf0d49cdc84df4ec279b01198b86dcd4a78cfb15ff06e390c0ffd3",
        "size_bytes": 550
      }
    },
    "ctest": {
      "command": "ctest --preset phase1 --output-on-failure --no-tests=error -R '^(ppu_object_.*|ppu_window_(restart|restart_controls|object|object_controls)|ppu_output_160(_controls)?|ppu_shared_boundary(_controls)?|ppu_stall_cadence(_controls)?|dma_ppu_shifted_boundary(_controls)?|ppu_fetch_(window|palette|startup|fifo|partition|controls|mutant_controls)|ppu_owned_(pixel|boundary)_controls|frame_composition_(bg|window|sprites|priority)|ppu_timing_(fetch|modes|stat|lcd|partition)|dma_(ppu_overlap|oam_entry39|oam_entry39_reset|active_mode_matrix|ppu_cpu_collision|ppu_word_boundaries)|state_object_(tracer|bounds)|state_fetch_.*|state_identity|state_semantic_bounds|state_canonical|state_format_contract|state_field_census|state_field_census_controls|state_codec_mutant_controls|state_reachable_saveable_dmg|state_reachable_saveable_cgb|state_pin_planning|state_portable_pins|state_pin_controls|state_slice_invariance|state_fork_inventory_controls)$'",
      "elapsed_seconds": 53.057,
      "exit_code": 0,
      "failed_tests": [],
      "last_test_log": {
        "path": ".planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/ctest.last-test-log.txt",
        "sha256": "bf39a01cc242c2b8f9cb824fbd41a2cebf81b9eeb31f8154e38d10e027140b62",
        "size_bytes": 55119
      },
      "passed_tests": [
        "dma_active_mode_matrix",
        "dma_oam_entry39",
        "dma_oam_entry39_reset",
        "dma_ppu_cpu_collision",
        "dma_ppu_overlap",
        "dma_ppu_shifted_boundary",
        "dma_ppu_shifted_boundary_controls",
        "dma_ppu_word_boundaries",
        "frame_composition_bg",
        "frame_composition_priority",
        "frame_composition_sprites",
        "frame_composition_window",
        "ppu_fetch_controls",
        "ppu_fetch_fifo",
        "ppu_fetch_mutant_controls",
        "ppu_fetch_palette",
        "ppu_fetch_partition",
        "ppu_fetch_startup",
        "ppu_fetch_window",
        "ppu_object_composition",
        "ppu_object_composition_controls",
        "ppu_object_evidence_controls",
        "ppu_object_latch_controls",
        "ppu_object_palette",
        "ppu_object_palette_controls",
        "ppu_object_progress",
        "ppu_object_progress_controls",
        "ppu_object_tracer",
        "ppu_output_160",
        "ppu_output_160_controls",
        "ppu_owned_boundary_controls",
        "ppu_owned_pixel_controls",
        "ppu_shared_boundary",
        "ppu_shared_boundary_controls",
        "ppu_stall_cadence",
        "ppu_stall_cadence_controls",
        "ppu_timing_fetch",
        "ppu_timing_lcd",
        "ppu_timing_modes",
        "ppu_timing_partition",
        "ppu_timing_stat",
        "ppu_window_object",
        "ppu_window_object_controls",
        "ppu_window_restart",
        "ppu_window_restart_controls",
        "state_canonical",
        "state_codec_mutant_controls",
        "state_fetch_forks",
        "state_fetch_omission_controls",
        "state_fetch_tracer",
        "state_field_census",
        "state_field_census_controls",
        "state_fork_inventory_controls",
        "state_format_contract",
        "state_identity",
        "state_object_bounds",
        "state_object_tracer",
        "state_pin_controls",
        "state_pin_planning",
        "state_portable_pins",
        "state_reachable_saveable_cgb",
        "state_reachable_saveable_dmg",
        "state_semantic_bounds",
        "state_slice_invariance"
      ],
      "selected_tests": [
        "dma_active_mode_matrix",
        "dma_oam_entry39",
        "dma_oam_entry39_reset",
        "dma_ppu_cpu_collision",
        "dma_ppu_overlap",
        "dma_ppu_shifted_boundary",
        "dma_ppu_shifted_boundary_controls",
        "dma_ppu_word_boundaries",
        "frame_composition_bg",
        "frame_composition_priority",
        "frame_composition_sprites",
        "frame_composition_window",
        "ppu_fetch_controls",
        "ppu_fetch_fifo",
        "ppu_fetch_mutant_controls",
        "ppu_fetch_palette",
        "ppu_fetch_partition",
        "ppu_fetch_startup",
        "ppu_fetch_window",
        "ppu_object_composition",
        "ppu_object_composition_controls",
        "ppu_object_evidence_controls",
        "ppu_object_latch_controls",
        "ppu_object_palette",
        "ppu_object_palette_controls",
        "ppu_object_progress",
        "ppu_object_progress_controls",
        "ppu_object_tracer",
        "ppu_output_160",
        "ppu_output_160_controls",
        "ppu_owned_boundary_controls",
        "ppu_owned_pixel_controls",
        "ppu_shared_boundary",
        "ppu_shared_boundary_controls",
        "ppu_stall_cadence",
        "ppu_stall_cadence_controls",
        "ppu_timing_fetch",
        "ppu_timing_lcd",
        "ppu_timing_modes",
        "ppu_timing_partition",
        "ppu_timing_stat",
        "ppu_window_object",
        "ppu_window_object_controls",
        "ppu_window_restart",
        "ppu_window_restart_controls",
        "state_canonical",
        "state_codec_mutant_controls",
        "state_fetch_forks",
        "state_fetch_omission_controls",
        "state_fetch_tracer",
        "state_field_census",
        "state_field_census_controls",
        "state_fork_inventory_controls",
        "state_format_contract",
        "state_identity",
        "state_object_bounds",
        "state_object_tracer",
        "state_pin_controls",
        "state_pin_planning",
        "state_portable_pins",
        "state_reachable_saveable_cgb",
        "state_reachable_saveable_dmg",
        "state_semantic_bounds",
        "state_slice_invariance"
      ],
      "stderr": {
        "path": ".planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/ctest.stderr.txt",
        "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "size_bytes": 0
      },
      "stdout": {
        "path": ".planning/phases/GB-27-window-and-object-timing/27-gate-transcript-v1/ctest.stdout.txt",
        "sha256": "a71e0782936797866ce7b83b9c5f9734c041f5faf57cc7c6dd72b348d3de44a9",
        "size_bytes": 7919
      },
      "summary": "100% tests passed out of 64"
    },
    "root_normalization": {
      "rule": "replace only the exact checkout-root bytes with @PROJECT_ROOT@ before hashing each output channel",
      "token": "@PROJECT_ROOT@"
    },
    "schema_version": 1,
    "tested_revision": "86d157f590b25202c153e592a7de993034067ee3",
    "transcript_path": ".planning/phases/GB-27-window-and-object-timing/27-GATE-TRANSCRIPT-v1.json",
    "transcript_sha256": "9ce91f12862b25038e7a6a73728063e0e2b57f0572e336057669a0d339d59bd7"
  },
  "history": {
    "historical_roms_replayed": false,
    "phase25": {
      "baseline_path": ".planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-BASELINE.json",
      "baseline_sha256": "0253e2283a2e677f703cfe0ccba10b1d0b3d94e89bd908739a5ff7fa732b4df3",
      "case_results": [
        {
          "consumed_half_dots": 1123576,
          "id": "mooneye:acceptance/ppu/intr_2_mode3_timing.s",
          "outcome": "timeout",
          "reason": "first result marker was absent within the half-dot cap"
        },
        {
          "consumed_half_dots": 1123576,
          "id": "mooneye:acceptance/ppu/intr_2_mode0_timing.s",
          "outcome": "timeout",
          "reason": "first result marker was absent within the half-dot cap"
        },
        {
          "consumed_half_dots": 1731088,
          "id": "mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s",
          "outcome": "fail",
          "reason": "first LD B,B marker reported the source failure signature"
        },
        {
          "consumed_half_dots": 2892160,
          "id": "mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s",
          "outcome": "fail",
          "reason": "first LD B,B marker reported the source failure signature"
        }
      ],
      "eligible": 4,
      "excluded": 5,
      "excluded_ids": [
        "mealybug:m3_bgp_change",
        "mealybug:m3_scx_low_3_bits",
        "mealybug:m3_lcdc_tile_sel_change",
        "mealybug:m3_window_timing_wx_0",
        "mealybug:m3_lcdc_obj_size_change_scx"
      ],
      "executed": 4,
      "implementation_revision": "9e7458fdf93b458786cc3b2abf35aa74cb0f75f1",
      "passed": 0,
      "required": 4,
      "revision": "12a4a295b4ff4aedb96d2a88a07259949cca1e50"
    },
    "phase26": {
      "continuation_evidence_revision": "2824491d470426bffee3ed2c78cdc6c9425d6711",
      "continuation_source_revision": "459c953c05a64096735bc727d8fb3609cd18fa80",
      "d298_compatibility": {
        "base_revision": "cd722b8e9b8fccdef1e4e196f0ceef12b020abbd",
        "battery_persistence_unchanged": true,
        "continuation_evidence_revision": "2824491d470426bffee3ed2c78cdc6c9425d6711",
        "continuation_source_revision": "459c953c05a64096735bc727d8fb3609cd18fa80",
        "continuation_summary_ref": "phase:GB-26-fetch-latched-dmg-pixels/26-06-SUMMARY.md",
        "current_golden_document_sha256": "d98198db6abce2c029fc518149392e03d7c0295e8139fdf109299219a2d756ed",
        "decision": "D-298",
        "golden_fixture_ids": [
          "dmg-rom-only",
          "cgb-compat-mbc3-rtc-audio",
          "cgb-native-mbc5-hdma-audio"
        ],
        "new_golden_sha256": "0b6f1c84efd51ab4fb6f830b67c28bab5af9390b9a26a89071879877ab945f54",
        "old_golden_sha256": "97a54a14637052d63876cb36737adac57b0d7756d63931f1ab662faeaca34979",
        "prior_native_states_rejected_before_apply": true,
        "tokens_after": {
          "behavior_version": 2,
          "format_version": 2,
          "release": {
            "major": 0,
            "minor": 4,
            "patch": 0
          }
        },
        "tokens_before": {
          "behavior_version": 1,
          "format_version": 1,
          "release": {
            "major": 0,
            "minor": 4,
            "patch": 0
          }
        }
      },
      "evidence_revision": "12a4a295b4ff4aedb96d2a88a07259949cca1e50",
      "evidence_sha256": "952dd66da1d53115640b376cd2e2514d4f16df3b41a51e19ec560edba3620cf2",
      "implementation_revision": "5ee9f89632cb3b4f077fb9df988744b66b4277f7",
      "source_sha256": "e1e328c452ee98c511979cb8079375ecefdcdfc28315dab3c8e3131098c3118d",
      "summary_revisions": [
        {
          "ref": "phase:GB-26-fetch-latched-dmg-pixels/26-01-SUMMARY.md",
          "revision": "c7999ac7e4970a425acf5598e6d09727dc3d6feb",
          "sha256": "e912c2a27f4516d3e88350f18eb9a27fbaba7aa392c5dd7f4da0798bb0976144"
        },
        {
          "ref": "phase:GB-26-fetch-latched-dmg-pixels/26-02-SUMMARY.md",
          "revision": "40055ff78815b9c9e86b9b605dd888c8ccc011de",
          "sha256": "711b25f8701173f4609411bdf846bc5768c85d626571796c502c27733349973c"
        },
        {
          "ref": "phase:GB-26-fetch-latched-dmg-pixels/26-03-SUMMARY.md",
          "revision": "2a15e8497c07b597398eb7cd1eca21671b353524",
          "sha256": "6cea54ea87827ea36c19b17ef8a783b84aa6431563d4e91fe3a630b1b799e632"
        },
        {
          "ref": "phase:GB-26-fetch-latched-dmg-pixels/26-04-SUMMARY.md",
          "revision": "314eef1d86b5d0eea1caa0aad69361ec58c54a1b",
          "sha256": "e7279f1c2bc717d502a4e290149655f9fb0f97f8ef3d435ffc35b23ce1ec341f"
        },
        {
          "ref": "phase:GB-26-fetch-latched-dmg-pixels/26-05-SUMMARY.md",
          "revision": "5ad20b2934ec2ec4d2979fc7e409f64376f74bac",
          "sha256": "41782c1f8a502b5abb97fbdbe829f0663c251817cd3267d8396c930afe4bb937"
        },
        {
          "ref": "phase:GB-26-fetch-latched-dmg-pixels/26-06-SUMMARY.md",
          "revision": "459c953c05a64096735bc727d8fb3609cd18fa80",
          "sha256": "c99c8b39fe543035cb28c4d99da0aa7f5e40e9568c1f8e76d3dc714c67eaeb0c"
        }
      ]
    }
  },
  "implementation_revision": "86d157f590b25202c153e592a7de993034067ee3",
  "schema_version": 1,
  "scope": {
    "evidence_classes": {
      "hardware": "no physical measurement or hardware-equivalence claim",
      "mealybug": "five historical image candidates excluded; no image was admitted or executed",
      "mooneye": "author-attested suite expectations at CPU/M-cycle windows only",
      "project_controls": "original project-owned software observations"
    },
    "hardware_equivalent": false,
    "hardware_measured": false,
    "historical_roms_replayed": false,
    "manual_owner_uat": false,
    "mealybug_images_admitted": false,
    "mealybug_images_executed": false,
    "model": "DMG-CPU-B software timing model; not a hardware measurement.",
    "phase28_integrated_qualification": "reserved for Phase 28 at the exact final head",
    "physical_hardware_tested": false,
    "prohibition_reviews": [
      {
        "category": "transparency",
        "disposition": "exact-head source/evidence reviewed; D-297 preserved; judgment review, not a mechanical pass or owner decision",
        "requirement": "PPU-04"
      },
      {
        "category": "transparency",
        "disposition": "exact-head source/evidence reviewed; D-297 preserved; judgment review, not a mechanical pass or owner decision",
        "requirement": "PPU-05"
      },
      {
        "category": "transparency",
        "disposition": "exact-head source/evidence reviewed; D-297 preserved; judgment review, not a mechanical pass or owner decision",
        "requirement": "PPU-06"
      }
    ],
    "requirement_status": {
      "PPU-04": "Gaps Found",
      "PPU-05": "Gaps Found",
      "PPU-06": "Pending"
    },
    "requirements_completed": [],
    "supported": [
      "ordinary DMG object composition, arbitration, clipping, and progress covered by authored controls",
      "ordinary DMG window entry at WX 7, 10, and 166, including the authored object coincidences",
      "the shared software transfer boundary after exactly 160 visible outputs"
    ],
    "unresolved_probes": [
      {
        "category": "concurrency",
        "requirement": "PPU-04",
        "status": "unresolved"
      },
      {
        "category": "unclassified",
        "requirement": "PPU-05",
        "status": "unresolved"
      },
      {
        "category": "boundary",
        "requirement": "PPU-06",
        "status": "unresolved"
      },
      {
        "category": "precision",
        "requirement": "PPU-06",
        "status": "unresolved"
      }
    ],
    "unsupported": [
      "WX below 7, complex mid-transfer WX changes, and LCDC/window toggles",
      "physical DMG dot ordering, half-dot hardware precision, and hardware equivalence",
      "using Mooneye CPU/M-cycle observation windows as internal dot-level proof",
      "same-instance host-thread concurrency guarantees"
    ]
  },
  "source_files": {
    "docs/state-format.md": "ab92701591ffd2802664855679c4a51c4bc92ffaee0da4c201d13df534d6bc47",
    "src/core/gabbaboy.c": "83d71e2cd8db701db7e6eefd2f9bbc97ed7e804074a3eff5a773644cf8b37e2f",
    "src/core/gabbaboy_test.h": "9909fd21d42b497ccfe4b701dd1b972e0b60a852a350e42e6fc96e4ec1ad2ac8",
    "tests/CMakeLists.txt": "bc6ee6ef9dcf6868a9b8fad5d78bebc8ea9ad053202fdd3f9457e1f231406534",
    "tests/baseline/state-goldens-v1.json": "0bc9c0efb1ab7cdab1976e9f9743ac7314f72d21cabe7f5efa625b54b9ace5c6",
    "tests/data/state-compatibility.json": "f52670079918f8108e71d07a71bfffe3c01e77656aa0dec1269205a5b6c6483a",
    "tests/data/state-forks.json": "dc79c14e8a10c90a4408308386465eb26f12ae22544ed4c64d2fbd519029dc72",
    "tests/expected-tests.txt": "5b170cb03ac7d89a0a02daf14d2a4b0fa58970c81f0a943aafc75a1abb8b79dd",
    "tests/scripts/verify-ppu-fixtures.py": "158ddd579fb4587287d7a198f822288ca1368bc1a41e2bac8b83c44fe4eae0ad",
    "tests/scripts/verify-state-contract.py": "bb23a7d00cc5cda75e6e56fc6afce86bb5fdc48b771751f6c284057d74fd6f68",
    "tests/scripts/verify-state-forks.py": "11a6602c6b4c10232787f1572e6d413f4911e72017523997d2a500a5e9eb6ea7",
    "tests/scripts/verify-state-mutants.py": "2e6070eccfd0fa518565179d50600027b618e4dffbb669f763a203162874924a",
    "tests/scripts/verify-state-pins.py": "25138446e279c818f1c2beb77af37e599522754993441d9f441a683030a691af",
    "tests/test_dma.c": "b7c6cab8e95d1781ab9ed268421d75549a1e8ca003e534bfd3cab292e4aa59b2",
    "tests/test_ppu.c": "a946c6c3d5e63dc40d23d1663bd058baae04618e00ea46d40334574b24252344",
    "tests/test_state_codec.c": "16cc21e2ad33e920fa52a5918e1b81d4324ac31beaa877cdc8169b827cb997d0",
    "tests/test_state_fork.c": "a5cb6ab1cb64d6a3a3ea7fb92aefdd972371c1eb5dc3756ecdefd534dd050a06"
  },
  "stage": "qualified",
  "summaries": [
    {
      "coverage_count": 3,
      "coverage_status": "pass",
      "ref": "phase:GB-27-window-and-object-timing/27-01-SUMMARY.md",
      "requirements_completed": [],
      "sha256": "005c8435eb075d3dfbc6fd29e3863e756ea0bfa729ff7f7a413e99a6d06dce33",
      "source_revision": "c0c83218b866fcfb798fcc70dc42e331a7881f71"
    },
    {
      "coverage_count": 3,
      "coverage_status": "pass",
      "ref": "phase:GB-27-window-and-object-timing/27-02-SUMMARY.md",
      "requirements_completed": [],
      "sha256": "bde918b0a23843188dd17e07c8ddd6d7791d752ac3b9e1bb3afd3d059bd5cbc8",
      "source_revision": "7ba0f932ab33bd9ef3117c339435ec18d01a16a9"
    },
    {
      "coverage_count": 3,
      "coverage_status": "pass",
      "ref": "phase:GB-27-window-and-object-timing/27-03-SUMMARY.md",
      "requirements_completed": [],
      "sha256": "806726f83f34fa2b3d56b202960d85bb79019640b55ea7d88c90914870ea94bd",
      "source_revision": "6f3a76eebca7e66359425c35896b6ac71a430f8e"
    },
    {
      "coverage_count": 4,
      "coverage_status": "pass",
      "ref": "phase:GB-27-window-and-object-timing/27-04-SUMMARY.md",
      "requirements_completed": [],
      "sha256": "ae36559885ff0c1e821064c937466aea3ed0b389b6341371843ead8fcd9f9a82",
      "source_revision": "19bb19549c2a3093b989bf0589e5c6033072724e"
    },
    {
      "coverage_count": 2,
      "coverage_status": "pass",
      "ref": "phase:GB-27-window-and-object-timing/27-05-SUMMARY.md",
      "requirements_completed": [],
      "sha256": "9b8d3ac278bc1fbdf32436fb239940b924a0aa830c305dfb4a3715ba1a8bad42",
      "source_revision": "0ff396dab8caa36d29eed7165e5f504ee30060cc"
    },
    {
      "coverage_count": 3,
      "coverage_status": "pass",
      "ref": "phase:GB-27-window-and-object-timing/27-06-SUMMARY.md",
      "requirements_completed": [],
      "sha256": "6ef8397cf442e97b66f84e94ff130ffcafa801238f52e111ec2cb26cb59797c0",
      "source_revision": "f67f3acd5ca9f3f5a89ef65e63c3269aaafb3425"
    },
    {
      "coverage_count": 4,
      "coverage_status": "pass",
      "ref": "phase:GB-27-window-and-object-timing/27-07-SUMMARY.md",
      "requirements_completed": [],
      "sha256": "79c77c007a3af8d778325faab2cce98df6de701b0b72f9a9678fc9c3e9e5fb3d",
      "source_revision": "34531d2443042f51cf00d18ae2efbf60bfc472ec"
    }
  ]
}
```
