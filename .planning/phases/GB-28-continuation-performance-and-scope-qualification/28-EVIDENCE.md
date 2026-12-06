# Phase 28 qualification evidence

This report records historical and source-bound software evidence. A contract pass validates claims and identities only; it does not qualify the exact final head. The final receipt is collected separately after the report commits.

The Phase 25 corpus result below is historical: four cases executed and none passed. The five Mealybug cases remain excluded for the documented rights and model-provenance reasons. No external ROM was replayed for this report.

## Machine-checkable report record

```json
{
  "excluded_cases": [
    {
      "id": "mealybug:m3_bgp_change",
      "reasons": [
        "Selected screenshot and embedded font redistribution rights remain unresolved.",
        "DMG-blob screenshot labels do not establish DMG-CPU-B applicability."
      ]
    },
    {
      "id": "mealybug:m3_scx_low_3_bits",
      "reasons": [
        "Selected screenshot and embedded font redistribution rights remain unresolved.",
        "DMG-blob screenshot labels do not establish DMG-CPU-B applicability."
      ]
    },
    {
      "id": "mealybug:m3_lcdc_tile_sel_change",
      "reasons": [
        "Selected screenshot and embedded font redistribution rights remain unresolved.",
        "DMG-blob screenshot labels do not establish DMG-CPU-B applicability."
      ]
    },
    {
      "id": "mealybug:m3_window_timing_wx_0",
      "reasons": [
        "Selected screenshot and embedded font redistribution rights remain unresolved.",
        "DMG-blob screenshot labels do not establish DMG-CPU-B applicability."
      ]
    },
    {
      "id": "mealybug:m3_lcdc_obj_size_change_scx",
      "reasons": [
        "Selected screenshot and embedded font redistribution rights remain unresolved.",
        "DMG-blob screenshot labels do not establish DMG-CPU-B applicability."
      ]
    }
  ],
  "expectation_origins": {
    "cgb": "software regression against the pinned pre-change baseline only",
    "continuation_guest": "guest-run witness proves the guest reached the cut",
    "continuation_seeded": "CRC-valid public-loader seed proves accepted-state continuation only",
    "cost": "deterministic Cachegrind Ir observations; not host real-time speed",
    "mooneye": "author-attested source expectations; not a new hardware observation",
    "project_controls": "independently authored pixels, timestamps, and mutation controls"
  },
  "final_receipt_contract": {
    "cgb_modes": [
      "cgb_native",
      "dmg_compatibility"
    ],
    "cleanup_status": "owned processes and scratch resources verified clean",
    "continuation_cases": [
      "background_fetch",
      "fifo_push",
      "window_restart",
      "object_fetch"
    ],
    "continuation_origins": [
      "guest_reached",
      "public_loader_seeded"
    ],
    "contract_only_is_final_qualification": false,
    "exact_final_head": true,
    "legacy_cost": "actual unchanged legacy evaluator receipt with pass verdict",
    "legacy_receipt": "path, SHA-256, and exact workflow run/attempt response validated by verify-perf-gate.py",
    "next_plan_source_updates": [
      "tests/scripts/run-ppu-qualification.py",
      "ppu_qualification_driver_controls"
    ],
    "process_statuses": "every collected process exits 0; timeout is not success",
    "raw_artifacts": "artifact-dir-relative paths with SHA-256 values checked against retained bytes",
    "receipt_path": ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-FINAL-RECEIPT.json",
    "required_fields": [
      "build_identity",
      "cgb_results",
      "cleanup_status",
      "continuation_results",
      "final_revision",
      "legacy_perf_receipt",
      "process_statuses",
      "raw_artifact_hashes",
      "report_blob",
      "source_tree_digest",
      "suite_inventory",
      "suite_results",
      "supplemental_perf_receipt"
    ],
    "status": "not-collected",
    "suite": "complete configured unfiltered CTest inventory; one pass and exit 0 for every entry",
    "suite_artifacts": [
      "suite-inventory.json",
      "suite-junit.xml"
    ],
    "suite_command": [
      "--preset",
      "phase1",
      "--output-on-failure",
      "--no-tests=error",
      "--parallel",
      "4"
    ],
    "supplemental_cost": "two actual raw Cachegrind Ir observations; evidence only, no new threshold",
    "supplemental_receipt": "path, SHA-256, run/attempt, and raw Ir files validated by verify-ppu-cost.py"
  },
  "historical_corpus": {
    "cases": [
      {
        "id": "mooneye:acceptance/ppu/intr_2_mode3_timing.s",
        "outcome": "timeout",
        "reason": "first result marker was absent within the half-dot cap"
      },
      {
        "id": "mooneye:acceptance/ppu/intr_2_mode0_timing.s",
        "outcome": "timeout",
        "reason": "first result marker was absent within the half-dot cap"
      },
      {
        "id": "mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s",
        "outcome": "fail",
        "reason": "first LD B,B marker reported the source failure signature"
      },
      {
        "id": "mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s",
        "outcome": "fail",
        "reason": "first LD B,B marker reported the source failure signature"
      }
    ],
    "executed": 4,
    "implementation_revision": "9e7458fdf93b458786cc3b2abf35aa74cb0f75f1",
    "passed": 0,
    "required": 4
  },
  "preserved_limits": {
    "acid2": "The failed 19,840-pixel DMG-on-CGB Acid2 comparison remains unreplayed and its cause remains unproven.",
    "owner_action": "No owner gameplay, image-reading, or physical-hardware action is expected.",
    "scope": "Evidence is software-only: it does not qualify a physical console, gameplay, perceptual output, broad compatibility, or CGB mode-3 timing.",
    "v04": "D-209 accepted gaps remain unchanged: seven requirements are Complete, FIXT-01 is Pending, Phase 24 Task 7 is incomplete, Phase 20/21/23.1 verification is stale, and D-103 exact-final-head verification remains unfulfilled."
  },
  "requirement_evidence": {
    "PPU-07": {
      "ref": "28-01-SUMMARY.md",
      "scope": "focused public save/load continuation; exact final-head qualification pending"
    },
    "PPU-08": {
      "ref": "28-02-SUMMARY.md",
      "scope": "pinned CGB software regression; hardware timing unqualified"
    },
    "PPU-09": {
      "ref": "28-04-SUMMARY.md",
      "scope": "bounded receipt controls passed; no real Cachegrind qualification run"
    },
    "PPU-10": {
      "ref": "28-05-PLAN.md",
      "scope": "historical corpus and support limits; no new external ROM execution"
    }
  },
  "schema": "gabbaboy.ppu-qualification.v1",
  "source_blob_identities": {
    ".github/ci-timeouts.json": {
      "blob": "c24620074bbba0262ea42b2fa66855825301145e",
      "mode": "100644"
    },
    ".github/scripts/verify-workflow-policy.py": {
      "blob": "d9d76f1c5f28ca359af14d598d6fce28454c74b7",
      "mode": "100644"
    },
    ".github/workflows/ci.yml": {
      "blob": "1f8e65604403d0b3ea30dd264d6b34a6be7683e6",
      "mode": "100644"
    },
    ".planning/context/DECISIONS.md": {
      "blob": "bc94b1c382c709985222f4e0115bea3800ec7f2d",
      "mode": "100644"
    },
    ".planning/milestones/v0.4-REQUIREMENTS.md": {
      "blob": "fc86255cef47ac9296cb62bbc0a3038f733acf0a",
      "mode": "100644"
    },
    ".planning/milestones/v0.4-ROADMAP.md": {
      "blob": "bd710ffb3158b9fef42b531560c29445637a6cb3",
      "mode": "100644"
    },
    ".planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-BASELINE.json": {
      "blob": "1864e6ff6a640335c509d1b07034e40a22d1c762",
      "mode": "100644"
    },
    ".planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-EVIDENCE.md": {
      "blob": "2a6a0a615e231194a29075eea86aeb9f23b03dba",
      "mode": "100644"
    },
    ".planning/phases/GB-27-window-and-object-timing/27-06-SUMMARY.md": {
      "blob": "252f34f8cfda7ceeda0840b668c608e828d8a56d",
      "mode": "100644"
    },
    ".planning/phases/GB-27-window-and-object-timing/27-EVIDENCE.md": {
      "blob": "29a40df443eb7a44ed27985b43b4d2a9c3fb2552",
      "mode": "100644"
    },
    ".planning/phases/GB-27-window-and-object-timing/27-VERIFICATION.md": {
      "blob": "5e8fe6215871b1cf8c5ad74d1ac7fa3883604917",
      "mode": "100644"
    },
    ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-01-SUMMARY.md": {
      "blob": "8c7f66a08d30d2d082894a2e3c282ac97abb2f86",
      "mode": "100644"
    },
    ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-02-SUMMARY.md": {
      "blob": "77e249563c3066caa03fce722e8f5933633b6fd6",
      "mode": "100644"
    },
    ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-03-SUMMARY.md": {
      "blob": "e40736b067559b10e2db5ea9f8281e3d18e74480",
      "mode": "100644"
    },
    ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-04-SUMMARY.md": {
      "blob": "815b0a5039dc6b2773308ac030bad4a419c2e804",
      "mode": "100644"
    },
    ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-05-PLAN.md": {
      "blob": "fb2919a99dc944e9ef27cf9f69a6188735a21d23",
      "mode": "100644"
    },
    ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md": {
      "blob": "d87cb7c8b98799ad8605d632b1c49e4d36813499",
      "mode": "100644"
    },
    "docs/ppu-corpus.md": {
      "blob": "a3a5fbaa101857f5783fda1d76df09c8d68cb969",
      "mode": "100644"
    },
    "docs/state-format.md": {
      "blob": "130edf7102ec114667f349896f318d650fec960e",
      "mode": "100644"
    },
    "docs/support/unreleased.md": {
      "blob": "8b663de06be12043a496f7d0df9ca2183cea0bce",
      "mode": "100644"
    },
    "docs/support/v0.4.0.md": {
      "blob": "9beb2946de2386be3e7b79bbed2ec21d10c8837a",
      "mode": "100644"
    },
    "fixtures/ppu/SOURCES.md": {
      "blob": "f70c6d4c35e05d41fd9eb5bbed1038a0b5a7b18e",
      "mode": "100644"
    },
    "fixtures/ppu/history/phase25-original-nine-case-manifest.json": {
      "blob": "f883fb7fb47e1c9724a32f74f08e31fc29c37795",
      "mode": "100644"
    },
    "fixtures/ppu/manifest.json": {
      "blob": "e86e76f8a17cce416ada8a8b152c871001fc758c",
      "mode": "100644"
    },
    "include/gabbaboy/gabbaboy.h": {
      "blob": "e272664e3fc05c33b21a80d86f2d5961f59c8c4d",
      "mode": "100644"
    },
    "src/core/gabbaboy.c": {
      "blob": "f976e4cd9108ad3f69702fbf33f341ccf6fa2e41",
      "mode": "100644"
    },
    "src/core/gabbaboy_test.h": {
      "blob": "c9f57db0b8e8a06a3eca09db91ac0849ab88523c",
      "mode": "100644"
    },
    "tests/CMakeLists.txt": {
      "blob": "2aa0f3d5c7728bfe5b843428719b1b6709ed4c75",
      "mode": "100644"
    },
    "tests/baseline/perf-gate-v1.txt": {
      "blob": "d32967a96b834a2ea6e95953bdaa6107093d7fed",
      "mode": "100644"
    },
    "tests/data/cgb-ppu-baseline.json": {
      "blob": "e5c90469ece3cf610f3358034c6d19c78ae3f726",
      "mode": "100644"
    },
    "tests/data/ppu-cost-workload.json": {
      "blob": "b4bc5081d0e70bf16a84f5d92076fc2e0a776bcc",
      "mode": "100644"
    },
    "tests/data/state-compatibility.json": {
      "blob": "55ebb6b412509ebd55ce01cb823236384477cc95",
      "mode": "100644"
    },
    "tests/data/state-forks.json": {
      "blob": "c0a3eef5f94c87d3669dcfd2ecc921ef9c0605c6",
      "mode": "100644"
    },
    "tests/expected-tests.txt": {
      "blob": "d991d1dd58034dbc6101b3798f101c5f57cb0f6b",
      "mode": "100644"
    },
    "tests/measure_core.c": {
      "blob": "a514b5f8b0980e85d4665602659b63f79c3b0002",
      "mode": "100644"
    },
    "tests/measure_ppu.c": {
      "blob": "59fbc00c9ec1c41fc1449eec56765f0cfebdd371",
      "mode": "100644"
    },
    "tests/scripts/run-perf-gate.sh": {
      "blob": "55d16c0eb0cc7777544e4c33f055db5a523d6efb",
      "mode": "100755"
    },
    "tests/scripts/run-ppu-cost.sh": {
      "blob": "4cef66a8406091144dae8d3c8964876cbb731c33",
      "mode": "100644"
    },
    "tests/scripts/verify-cgb-ppu-boundary.py": {
      "blob": "288343e463b857bd9c27fe612098860a8b03bd44",
      "mode": "100644"
    },
    "tests/scripts/verify-perf-gate.py": {
      "blob": "349ad7bff1e86e6d10f29c76e84613fe46007f60",
      "mode": "100644"
    },
    "tests/scripts/verify-ppu-cost.py": {
      "blob": "4c2ebcc9e0e28b9b15528242a97aaef95a94bbce",
      "mode": "100644"
    },
    "tests/scripts/verify-ppu-fixtures.py": {
      "blob": "820c66cfb1c5fcf53da559c77dd745505b272217",
      "mode": "100644"
    },
    "tests/scripts/verify-ppu-qualification.py": {
      "blob": "d5315d725aec72c8dcea5e87a01cdfc20cad417b",
      "mode": "100644"
    },
    "tests/scripts/verify-state-contract.py": {
      "blob": "0c6a53db087ffff19d213a0cff2f59aa739122d4",
      "mode": "100644"
    },
    "tests/scripts/verify-state-forks.py": {
      "blob": "c41548fdc97a17eb1af3cbbaaac614450725618a",
      "mode": "100644"
    },
    "tests/scripts/verify-state-pins.py": {
      "blob": "bed6c7123e840ecfcd5123114afa8c05448e0280",
      "mode": "100644"
    },
    "tests/scripts/verify-support-ledger.py": {
      "blob": "9fcc49a05d23545191a74f732190adf3387bbbdd",
      "mode": "100755"
    },
    "tests/test_cgb_ppu_boundary.c": {
      "blob": "2307f9618217b5ad08cc2784b30a77aaccc45e24",
      "mode": "100644"
    },
    "tests/test_ppu.c": {
      "blob": "c4635da23ba48754e89fc46be91c30aa79319e61",
      "mode": "100644"
    },
    "tests/test_ppu_corpus.c": {
      "blob": "8cd8e392bb973199ab898dae63a5c2d90fd8dc1b",
      "mode": "100644"
    },
    "tests/test_state_codec.c": {
      "blob": "8ea0942338e71d0845439eab6c8b1159bc1bda7a",
      "mode": "100644"
    },
    "tests/test_state_fork.c": {
      "blob": "4d229a34a6b12007553170cb04fe87258dc0733d",
      "mode": "100644"
    }
  },
  "source_paths": [
    ".github/ci-timeouts.json",
    ".github/scripts/verify-workflow-policy.py",
    ".github/workflows/ci.yml",
    ".planning/context/DECISIONS.md",
    ".planning/milestones/v0.4-REQUIREMENTS.md",
    ".planning/milestones/v0.4-ROADMAP.md",
    ".planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-BASELINE.json",
    ".planning/phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-EVIDENCE.md",
    ".planning/phases/GB-27-window-and-object-timing/27-06-SUMMARY.md",
    ".planning/phases/GB-27-window-and-object-timing/27-EVIDENCE.md",
    ".planning/phases/GB-27-window-and-object-timing/27-VERIFICATION.md",
    ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-01-SUMMARY.md",
    ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-02-SUMMARY.md",
    ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-03-SUMMARY.md",
    ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-04-SUMMARY.md",
    ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-05-PLAN.md",
    ".planning/phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md",
    "docs/ppu-corpus.md",
    "docs/state-format.md",
    "docs/support/unreleased.md",
    "docs/support/v0.4.0.md",
    "fixtures/ppu/SOURCES.md",
    "fixtures/ppu/history/phase25-original-nine-case-manifest.json",
    "fixtures/ppu/manifest.json",
    "include/gabbaboy/gabbaboy.h",
    "src/core/gabbaboy.c",
    "src/core/gabbaboy_test.h",
    "tests/CMakeLists.txt",
    "tests/baseline/perf-gate-v1.txt",
    "tests/data/cgb-ppu-baseline.json",
    "tests/data/ppu-cost-workload.json",
    "tests/data/state-compatibility.json",
    "tests/data/state-forks.json",
    "tests/expected-tests.txt",
    "tests/measure_core.c",
    "tests/measure_ppu.c",
    "tests/scripts/run-perf-gate.sh",
    "tests/scripts/run-ppu-cost.sh",
    "tests/scripts/verify-cgb-ppu-boundary.py",
    "tests/scripts/verify-perf-gate.py",
    "tests/scripts/verify-ppu-cost.py",
    "tests/scripts/verify-ppu-fixtures.py",
    "tests/scripts/verify-ppu-qualification.py",
    "tests/scripts/verify-state-contract.py",
    "tests/scripts/verify-state-forks.py",
    "tests/scripts/verify-state-pins.py",
    "tests/scripts/verify-support-ledger.py",
    "tests/test_cgb_ppu_boundary.c",
    "tests/test_ppu.c",
    "tests/test_ppu_corpus.c",
    "tests/test_state_codec.c",
    "tests/test_state_fork.c"
  ],
  "source_tree_digest": "b9a9b59cf5812bae7675a051c9ca4f2a85ceb72d1e99ae69db569b84e920bd8d"
}
```
