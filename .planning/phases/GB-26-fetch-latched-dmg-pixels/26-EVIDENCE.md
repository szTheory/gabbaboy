# Phase 26 Software Evidence

This report records the committed software controls and preserves the prior corpus outcomes.

**Implementation revision:** `5ee9f89632cb3b4f077fb9df988744b66b4277f7`

**Source SHA-256:** `e1e328c452ee98c511979cb8079375ecefdcdfc28315dab3c8e3131098c3118d`

## Completed plan source revisions

| Logical plan summary | Source revision | Summary SHA-256 |
|---|---|---|
| `phase:GB-26-fetch-latched-dmg-pixels/26-01-SUMMARY.md` | `c7999ac7e4970a425acf5598e6d09727dc3d6feb` | `e912c2a27f4516d3e88350f18eb9a27fbaba7aa392c5dd7f4da0798bb0976144` |
| `phase:GB-26-fetch-latched-dmg-pixels/26-02-SUMMARY.md` | `40055ff78815b9c9e86b9b605dd888c8ccc011de` | `711b25f8701173f4609411bdf846bc5768c85d626571796c502c27733349973c` |
| `phase:GB-26-fetch-latched-dmg-pixels/26-03-SUMMARY.md` | `2a15e8497c07b597398eb7cd1eca21671b353524` | `6cea54ea87827ea36c19b17ef8a783b84aa6431563d4e91fe3a630b1b799e632` |
| `phase:GB-26-fetch-latched-dmg-pixels/26-04-SUMMARY.md` | `314eef1d86b5d0eea1caa0aad69361ec58c54a1b` | `e7279f1c2bc717d502a4e290149655f9fb0f97f8ef3d435ffc35b23ce1ec341f` |
| `phase:GB-26-fetch-latched-dmg-pixels/26-05-SUMMARY.md` | `5ad20b2934ec2ec4d2979fc7e409f64376f74bac` | `41782c1f8a502b5abb97fbdbe829f0663c251817cd3267d8396c930afe4bb937` |
| `phase:GB-26-fetch-latched-dmg-pixels/26-06-SUMMARY.md` | `459c953c05a64096735bc727d8fb3609cd18fa80` | `c99c8b39fe543035cb28c4d99da0aa7f5e40e9568c1f8e76d3dc714c67eaeb0c` |

## Bound implementation source files

| Bound implementation file | SHA-256 |
|---|---|
| `docs/state-format.md` | `db7b23786c667dd9ad9da07f1683ca5d677393f0957ab84e05dee3c6458b372e` |
| `src/core/gabbaboy.c` | `5fe2a380b786f433ce3bb43c09944e651b403aaf1afb4791ad8a0a5f92dcd397` |
| `tests/CMakeLists.txt` | `ea93eede99ec9f121b1a31e7845205a77cd56ba096a5bbee82ea0c9c3e93abca` |
| `tests/baseline/state-goldens-v1.json` | `d98198db6abce2c029fc518149392e03d7c0295e8139fdf109299219a2d756ed` |
| `tests/data/state-compatibility.json` | `50df823abae678c3ed384ac3c7f33a82dead2293cb299de6469aaff14c7f8e19` |
| `tests/data/state-forks.json` | `007fded6e55a7cf82ec3aa43f422313727b2d22e7246b9060f35967cb288ffee` |
| `tests/expected-tests.txt` | `5056445c9331f455f4836f30067a901be2b45b6f2e67978c74dec78af37a676f` |
| `tests/scripts/verify-ppu-fixtures.py` | `2cfc209a59a95f8f663a396aaceeee67f4d74dad7875e989e843dfe48264440c` |
| `tests/scripts/verify-state-forks.py` | `80765f5c3cfa3cbf5140a4cc03777cf8b8bf288f4a87af3d6711b4df25c99a69` |
| `tests/scripts/verify-state-pins.py` | `78bacba87e02d7f73ca07df87925b97ae4205821a181ff3a1357da29a498a490` |
| `tests/test_ppu.c` | `7a34692cbc1dac975d22ff1c5fcf86ca4495a223ff7fee74825cb85073bff9f0` |
| `tests/test_state_fork.c` | `44bcbc924773998a673ef08d31b120ca57c7fd42e2d470c87a35d04a59ee56b7` |

## Native-state compatibility and pins

The D-298 disposition uses exact base `cd722b8e9b8fccdef1e4e196f0ceef12b020abbd` and changes both native-state tokens together from format/behavior 1/1 to 2/2. The old and new canonical pin digests are `97a54a14637052d63876cb36737adac57b0d7756d63931f1ab662faeaca34979` and `0b6f1c84efd51ab4fb6f830b67c28bab5af9390b9a26a89071879877ab945f54`. The current three-fixture golden document SHA-256 is `d98198db6abce2c029fc518149392e03d7c0295e8139fdf109299219a2d756ed`. Version-1 native states are rejected before applying their body; battery persistence is unchanged. Continuation summary `phase:GB-26-fetch-latched-dmg-pixels/26-06-SUMMARY.md` resolves through evidence revision `2824491d470426bffee3ed2c78cdc6c9425d6711` to implementation revision `459c953c05a64096735bc727d8fb3609cd18fa80`; Plan 26-06 records 207 descriptors, nine clean public continuations, and nine target-only omission controls.

## Focused evidence families

| Evidence family | Registered controls |
|---|---|
| `sampling_startup` | `ppu_fetch_startup`, `ppu_fetch_partition`, `ppu_timing_fetch`, `ppu_timing_partition` |
| `pixels_stage_time` | `ppu_fetch_map`, `ppu_fetch_planes`, `ppu_fetch_registers`, `ppu_fetch_palette`, `ppu_fetch_controls`, `ppu_fetch_mutant_controls`, `frame_composition_bg`, `frame_composition_window`, `ppu_owned_pixel_controls`, `ppu_owned_boundary_controls` |
| `fifo_lifecycle_isolation` | `ppu_fetch_fifo`, `ppu_fetch_lifecycle`, `ppu_fetch_isolation`, `ppu_fetch_controls`, `ppu_fetch_mutant_controls` |
| `public_state_continuation` | `state_fetch_forks`, `state_fetch_omission_controls`, `state_fork_inventory_controls` |
| `state_compatibility` | `state_identity`, `state_fetch_tracer`, `state_semantic_bounds`, `state_canonical`, `state_format_contract`, `state_field_census`, `state_field_census_controls`, `state_codec_mutant_controls`, `state_reachable_saveable_dmg`, `state_reachable_saveable_cgb`, `state_pin_planning`, `state_portable_pins`, `state_pin_controls` |
| `evidence_controls` | `ppu_fetch_evidence_controls` |

## Sampling, startup, pixels, and timing

| Family | Control | Sample | Expected |
|---|---|---|---|
| startup | `fine-0` | first output | 16 half-dots; source column 0; pixel shade 0 |
| startup | `fine-1` | first output | 18 half-dots; source column 1; pixel shade 1 |
| startup | `fine-2` | first output | 20 half-dots; source column 2; pixel shade 2 |
| startup | `fine-3` | first output | 22 half-dots; source column 3; pixel shade 3 |
| startup | `fine-4` | first output | 24 half-dots; source column 4; pixel shade 0 |
| startup | `fine-5` | first output | 26 half-dots; source column 5; pixel shade 1 |
| startup | `fine-6` | first output | 28 half-dots; source column 6; pixel shade 2 |
| startup | `fine-7` | first output | 30 half-dots; source column 7; pixel shade 3 |
| pixel | `bg_scx_fine_wrap_tile_planes` | (0,0) | shade 3 |
| pixel | `bg_scx_fine_wrap_tile_planes` | (1,0) | shade 1 |
| pixel | `bg_scx_fine_wrap_tile_planes` | (2,0) | shade 2 |
| pixel | `bg_scx_fine_wrap_tile_planes` | (8,0) | shade 0 |
| pixel | `bg_scx_fine_wrap_tile_planes` | (9,0) | shade 1 |
| pixel | `bg_scx_fine_wrap_tile_planes` | (10,0) | shade 2 |
| pixel | `window_wx0_wy1_internal_line` | (0,0) | shade 1 |
| pixel | `window_wx0_wy1_internal_line` | (0,1) | shade 2 |
| pixel | `window_wx0_wy1_internal_line` | (1,1) | shade 1 |
| pixel | `window_wx0_wy1_internal_line` | (0,2) | shade 3 |
| timing | `mode-transitions` | mode3 | 160 half-dots; access 4; value 0x03 |
| timing | `mode-transitions` | mode0 | 496 half-dots; access 4; value 0x00 |
| timing | `mode-transitions` | next-mode2 | 912 half-dots; access 4; value 0x02 |
| timing | `stat-mode-interrupts` | mode2-enable | 0 half-dots; access 5; value 0xE2 |
| timing | `stat-mode-interrupts` | mode0 | 496 half-dots; access 5; value 0xE2 |
| timing | `stat-mode-interrupts` | next-mode0 | 1408 half-dots; access 5; value 0xE2 |

## Historical Mooneye timing outcomes

| Historical Mooneye case | Outcome | Consumed half-dots | Recorded result |
|---|---|---:|---|
| `mooneye:acceptance/ppu/intr_2_mode3_timing.s` | timeout | 1123576 | first result marker was absent within the half-dot cap |
| `mooneye:acceptance/ppu/intr_2_mode0_timing.s` | timeout | 1123576 | first result marker was absent within the half-dot cap |
| `mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s` | fail | 1731088 | first LD B,B marker reported the source failure signature |
| `mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s` | fail | 2892160 | first LD B,B marker reported the source failure signature |

## Historical image exclusions

| Historical image case | Disposition |
|---|---|
| `mealybug:m3_bgp_change` | excluded; not executed |
| `mealybug:m3_scx_low_3_bits` | excluded; not executed |
| `mealybug:m3_lcdc_tile_sel_change` | excluded; not executed |
| `mealybug:m3_window_timing_wx_0` | excluded; not executed |
| `mealybug:m3_lcdc_obj_size_change_scx` | excluded; not executed |

## Model and limitations

DMG-CPU-B software profile; public DMG-CPU-B netlist guidance; not measured hardware.

This is software-contract evidence only. No external Mooneye ROM was rerun for this evidence report. No physical Game Boy measurement is claimed. PPU-03 remains pending until the Phase 26 gates complete. The idempotency assumption remains unresolved. The concurrency assumption remains unresolved. Detailed window restart and object stalls remain outside Phase 26.

## Machine-checkable Phase 26 evidence record

```json
{
  "boundary_samples": {
    "ly-vblank-wrap": [
      [
        "vblank",
        131328,
        7,
        227
      ],
      [
        "ly-wrap",
        140448,
        6,
        0
      ]
    ],
    "mode-transitions": [
      [
        "mode3",
        160,
        4,
        3
      ],
      [
        "mode0",
        496,
        4,
        0
      ],
      [
        "next-mode2",
        912,
        4,
        2
      ]
    ],
    "stat-lyc-interrupt": [
      [
        "lyc-equals-one",
        912,
        5,
        226
      ]
    ],
    "stat-mode-interrupts": [
      [
        "mode2-enable",
        0,
        5,
        226
      ],
      [
        "mode0",
        496,
        5,
        226
      ],
      [
        "next-mode0",
        1408,
        5,
        226
      ]
    ]
  },
  "claim_scope": "software-only",
  "compatibility": {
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
  "continuation_source_revision": "459c953c05a64096735bc727d8fb3609cd18fa80",
  "excluded_images": [
    "mealybug:m3_bgp_change",
    "mealybug:m3_scx_low_3_bits",
    "mealybug:m3_lcdc_tile_sel_change",
    "mealybug:m3_window_timing_wx_0",
    "mealybug:m3_lcdc_obj_size_change_scx"
  ],
  "families": {
    "evidence_controls": [
      "ppu_fetch_evidence_controls"
    ],
    "fifo_lifecycle_isolation": [
      "ppu_fetch_fifo",
      "ppu_fetch_lifecycle",
      "ppu_fetch_isolation",
      "ppu_fetch_controls",
      "ppu_fetch_mutant_controls"
    ],
    "pixels_stage_time": [
      "ppu_fetch_map",
      "ppu_fetch_planes",
      "ppu_fetch_registers",
      "ppu_fetch_palette",
      "ppu_fetch_controls",
      "ppu_fetch_mutant_controls",
      "frame_composition_bg",
      "frame_composition_window",
      "ppu_owned_pixel_controls",
      "ppu_owned_boundary_controls"
    ],
    "public_state_continuation": [
      "state_fetch_forks",
      "state_fetch_omission_controls",
      "state_fork_inventory_controls"
    ],
    "sampling_startup": [
      "ppu_fetch_startup",
      "ppu_fetch_partition",
      "ppu_timing_fetch",
      "ppu_timing_partition"
    ],
    "state_compatibility": [
      "state_identity",
      "state_fetch_tracer",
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
      "state_pin_controls"
    ]
  },
  "fetch_samples": {
    "map": {
      "pixels": [
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2
      ],
      "stages": [
        [
          10,
          38912,
          0,
          0
        ],
        [
          11,
          38912,
          0,
          2
        ],
        [
          12,
          32768,
          0,
          4
        ],
        [
          13,
          32768,
          165,
          6
        ],
        [
          14,
          32769,
          0,
          8
        ],
        [
          15,
          32769,
          60,
          10
        ],
        [
          16,
          0,
          0,
          12
        ],
        [
          17,
          1,
          8,
          14
        ]
      ]
    },
    "palette": {
      "pixels": [
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        1,
        0,
        3,
        2
      ],
      "stages": [
        [
          10,
          38912,
          0,
          0
        ],
        [
          11,
          38912,
          0,
          2
        ],
        [
          12,
          32768,
          0,
          4
        ],
        [
          13,
          32768,
          165,
          6
        ],
        [
          14,
          32769,
          0,
          8
        ],
        [
          15,
          32769,
          60,
          10
        ],
        [
          16,
          0,
          0,
          12
        ],
        [
          17,
          1,
          8,
          14
        ]
      ]
    },
    "planes": {
      "pixels": [
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1,
        0,
        0,
        2,
        2,
        2,
        2,
        0,
        0
      ],
      "stages": [
        [
          10,
          38912,
          0,
          0
        ],
        [
          11,
          38912,
          0,
          2
        ],
        [
          12,
          32768,
          0,
          4
        ],
        [
          13,
          32768,
          165,
          6
        ],
        [
          14,
          32769,
          0,
          8
        ],
        [
          15,
          32769,
          60,
          10
        ],
        [
          16,
          0,
          0,
          12
        ],
        [
          17,
          1,
          8,
          14
        ]
      ]
    },
    "registers": {
      "pixels": [
        1,
        0,
        3,
        2,
        2,
        3,
        0,
        1
      ],
      "stages": [
        [
          10,
          38912,
          0,
          0
        ],
        [
          11,
          38912,
          0,
          2
        ],
        [
          12,
          32768,
          0,
          4
        ],
        [
          13,
          32768,
          165,
          6
        ],
        [
          14,
          32769,
          0,
          8
        ],
        [
          15,
          32769,
          60,
          10
        ],
        [
          16,
          0,
          0,
          12
        ],
        [
          17,
          1,
          8,
          14
        ]
      ]
    },
    "window-map": {
      "pixels": [
        1,
        1,
        1,
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        3,
        3,
        3,
        3,
        3
      ],
      "stages": [
        [
          10,
          39936,
          0,
          0
        ],
        [
          11,
          39936,
          1,
          2
        ],
        [
          12,
          32784,
          0,
          4
        ],
        [
          13,
          32784,
          0,
          6
        ],
        [
          14,
          32785,
          0,
          8
        ],
        [
          15,
          32785,
          255,
          10
        ],
        [
          16,
          0,
          0,
          12
        ],
        [
          17,
          1,
          8,
          14
        ]
      ]
    },
    "window-planes": {
      "pixels": [
        1,
        1,
        1,
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        2,
        3,
        3,
        3,
        3,
        3
      ],
      "stages": [
        [
          10,
          39936,
          0,
          0
        ],
        [
          11,
          39936,
          1,
          2
        ],
        [
          12,
          32784,
          0,
          4
        ],
        [
          13,
          32784,
          0,
          6
        ],
        [
          14,
          32785,
          0,
          8
        ],
        [
          15,
          32785,
          255,
          10
        ],
        [
          16,
          0,
          0,
          12
        ],
        [
          17,
          1,
          8,
          14
        ]
      ]
    }
  },
  "implementation_revision": "5ee9f89632cb3b4f077fb9df988744b66b4277f7",
  "model_label": "DMG-CPU-B software profile; public DMG-CPU-B netlist guidance; not measured hardware.",
  "mooneye_outcomes": [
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
  "pixel_samples": {
    "bg_scx_fine_wrap_tile_planes": [
      [
        0,
        0,
        3
      ],
      [
        1,
        0,
        1
      ],
      [
        2,
        0,
        2
      ],
      [
        8,
        0,
        0
      ],
      [
        9,
        0,
        1
      ],
      [
        10,
        0,
        2
      ]
    ],
    "bg_signed_wrap_map_palette": [
      [
        0,
        0,
        2
      ],
      [
        1,
        0,
        0
      ],
      [
        8,
        0,
        0
      ],
      [
        9,
        0,
        2
      ]
    ],
    "bg_unsigned_map_select": [
      [
        0,
        0,
        2
      ],
      [
        7,
        0,
        2
      ],
      [
        8,
        0,
        2
      ]
    ],
    "priority_ten_objects_per_line": [
      [
        0,
        0,
        1
      ],
      [
        79,
        0,
        1
      ],
      [
        80,
        0,
        0
      ]
    ],
    "priority_transparency_x_and_oam": [
      [
        0,
        0,
        1
      ],
      [
        4,
        0,
        3
      ],
      [
        8,
        0,
        3
      ],
      [
        12,
        0,
        1
      ]
    ],
    "sprites_8x16_even_tile": [
      [
        0,
        0,
        1
      ],
      [
        0,
        7,
        1
      ],
      [
        0,
        8,
        3
      ],
      [
        0,
        15,
        3
      ]
    ],
    "sprites_8x16_flip_pair": [
      [
        0,
        0,
        2
      ],
      [
        7,
        0,
        0
      ],
      [
        0,
        15,
        0
      ],
      [
        7,
        15,
        1
      ]
    ],
    "sprites_8x8_flip_palettes": [
      [
        0,
        0,
        2
      ],
      [
        8,
        0,
        0
      ],
      [
        15,
        0,
        2
      ],
      [
        16,
        0,
        3
      ],
      [
        24,
        0,
        3
      ]
    ],
    "window_wx0_wy1_internal_line": [
      [
        0,
        0,
        1
      ],
      [
        0,
        1,
        2
      ],
      [
        1,
        1,
        1
      ],
      [
        0,
        2,
        3
      ]
    ]
  },
  "schema_version": 1,
  "source_files": {
    "docs/state-format.md": "db7b23786c667dd9ad9da07f1683ca5d677393f0957ab84e05dee3c6458b372e",
    "src/core/gabbaboy.c": "5fe2a380b786f433ce3bb43c09944e651b403aaf1afb4791ad8a0a5f92dcd397",
    "tests/CMakeLists.txt": "ea93eede99ec9f121b1a31e7845205a77cd56ba096a5bbee82ea0c9c3e93abca",
    "tests/baseline/state-goldens-v1.json": "d98198db6abce2c029fc518149392e03d7c0295e8139fdf109299219a2d756ed",
    "tests/data/state-compatibility.json": "50df823abae678c3ed384ac3c7f33a82dead2293cb299de6469aaff14c7f8e19",
    "tests/data/state-forks.json": "007fded6e55a7cf82ec3aa43f422313727b2d22e7246b9060f35967cb288ffee",
    "tests/expected-tests.txt": "5056445c9331f455f4836f30067a901be2b45b6f2e67978c74dec78af37a676f",
    "tests/scripts/verify-ppu-fixtures.py": "2cfc209a59a95f8f663a396aaceeee67f4d74dad7875e989e843dfe48264440c",
    "tests/scripts/verify-state-forks.py": "80765f5c3cfa3cbf5140a4cc03777cf8b8bf288f4a87af3d6711b4df25c99a69",
    "tests/scripts/verify-state-pins.py": "78bacba87e02d7f73ca07df87925b97ae4205821a181ff3a1357da29a498a490",
    "tests/test_ppu.c": "7a34692cbc1dac975d22ff1c5fcf86ca4495a223ff7fee74825cb85073bff9f0",
    "tests/test_state_fork.c": "44bcbc924773998a673ef08d31b120ca57c7fd42e2d470c87a35d04a59ee56b7"
  },
  "source_sha256": "e1e328c452ee98c511979cb8079375ecefdcdfc28315dab3c8e3131098c3118d",
  "startup_samples": {
    "after": {
      "first_output_half_dots": 20,
      "first_pixel": 2,
      "first_raw": 2,
      "push_count": 6,
      "source_column": 2
    },
    "before": {
      "first_output_half_dots": 30,
      "first_pixel": 3,
      "first_raw": 3,
      "push_count": 1,
      "source_column": 7
    },
    "fine-0": {
      "first_output_half_dots": 16,
      "first_pixel": 0,
      "first_raw": 0,
      "push_count": 8,
      "source_column": 0
    },
    "fine-1": {
      "first_output_half_dots": 18,
      "first_pixel": 1,
      "first_raw": 1,
      "push_count": 7,
      "source_column": 1
    },
    "fine-2": {
      "first_output_half_dots": 20,
      "first_pixel": 2,
      "first_raw": 2,
      "push_count": 6,
      "source_column": 2
    },
    "fine-3": {
      "first_output_half_dots": 22,
      "first_pixel": 3,
      "first_raw": 3,
      "push_count": 5,
      "source_column": 3
    },
    "fine-4": {
      "first_output_half_dots": 24,
      "first_pixel": 0,
      "first_raw": 0,
      "push_count": 4,
      "source_column": 4
    },
    "fine-5": {
      "first_output_half_dots": 26,
      "first_pixel": 1,
      "first_raw": 1,
      "push_count": 3,
      "source_column": 5
    },
    "fine-6": {
      "first_output_half_dots": 28,
      "first_pixel": 2,
      "first_raw": 2,
      "push_count": 2,
      "source_column": 6
    },
    "fine-7": {
      "first_output_half_dots": 30,
      "first_pixel": 3,
      "first_raw": 3,
      "push_count": 1,
      "source_column": 7
    }
  },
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
```
