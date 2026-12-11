# Phase 28 qualification evidence

This report records historical and source-bound software evidence. A contract pass validates claims and identities only; it does not qualify the exact final head. The final receipt is collected separately after the report commits.

The Phase 25 corpus result below is historical: four cases executed and none passed. The five Mealybug cases remain excluded for the documented rights and model-provenance reasons. No external ROM was replayed for this report.

## Evidence origins and current software scope

| Evidence | What it establishes | Limit |
|---|---|---|
| Mooneye expectations | Source headers attest DMG results and the README names a DMG-CPU-B test unit. | Author-attested expectation, not a per-case hardware log or a new hardware observation. |
| Phase 25 corpus | The pinned four-case DMG software run entered all cases and retained two timeouts and two assertion failures. | Historical result at the pinned Phase 25 implementation; it is not a current-source rerun. |
| Project-owned controls | Authored pixels, timestamps, state continuation and mutation controls exercise GabbaBoy software contracts. | A passing control validates its software contract, not an external ROM pass or silicon behavior. |
| CGB regression | Phase 28 compares the candidate software boundary with a pinned pre-change baseline. | Software regression only; no CGB mode-3 timing qualification. |
| Performance evidence | Phase 28-04 receipt and CI controls were exercised with synthetic data. | No real Cachegrind qualification run has been performed; Ir is separate from host real-time speed. |

The Phase 27 implementation evidence covers its declared DMG software scope. Phase 28 continuation includes a CRC-valid public-loader-seeded restart cut; that proves accepted-state continuation, not that normal guest execution reached that exact cut. No physical-console, gameplay, perceptual-output, or broad-compatibility claim follows.

## Requirement evidence and final receipt mapping

| Requirement | Existing scoped evidence | Observed check | Required final receipt fields |
|---|---|---|---|
| PPU-07 | `28-01-SUMMARY.md` — focused public save/load continuation; exact final-head qualification pending | state_fetch_forks, state_fetch_omission_controls, and the dmg_window_restart runner passed; the restart seed remains public-loader-seeded | `continuation_results` |
| PPU-08 | `28-02-SUMMARY.md` — pinned CGB software regression; hardware timing unqualified | verify-cgb-ppu-boundary.py --check compared the pinned candidate and pre-change software baseline | `cgb_results` |
| PPU-09 | `28-04-SUMMARY.md` — bounded receipt controls passed; no real Cachegrind qualification run | synthetic receipt and CI controls passed; no real Cachegrind qualification run | `legacy_perf_receipt`, `supplemental_perf_receipt` |
| PPU-10 | `28-05-PLAN.md` — historical corpus and support limits; no new external ROM execution | verify-ppu-qualification.py --self-test and immutable --check-contract; no new external ROM execution | `report_blob`, `suite_inventory`, `suite_results` |

## Machine-checkable report record

The sorted `source_paths` allowlist and its mode/blob identities bind source and expectation inputs. Its canonical SHA-256 digest covers each sorted repository-relative path, mode, and Git blob identity. Only this report and the later generated receipt are outside the digest. Mutable GSD progress files are not evidence inputs because plan and phase bookkeeping changes them after this report is committed.

Before the one additional qualification push, D-332 permits one narrow path-guard correction after the D-331 review finding, then the still-unspent D-330 manual workflow_dispatch no-test Actions record preflight because D-327's authenticated readback is terminal. The new run, sole job, timestamped output record and run-bound artifact must agree on the same full candidate SHA and dedicated ref; echoed workflow source is excluded and a push run at that SHA is rejected. The preflight is diagnostic-only and cannot satisfy a Phase 28 requirement or substitute for the final suite and performance receipt.

The exact final-head receipt is `not-collected` here. It must bind the post-report commit, report blob, complete unfiltered suite inventory/results, four continuation categories, both CGB software modes, unchanged legacy and supplemental performance receipts, retained raw artifact hashes, process statuses, and cleanup. Without that receipt, final qualification remains unclaimed.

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
    "hosted_workflow": "authenticated GitHub run and attempt records plus attempt-1 job, check, and artifact readbacks bind native-linux-x64 and perf-gate to the same successful push",
    "legacy_cost": "actual unchanged legacy evaluator receipt with pass verdict",
    "legacy_receipt": "path, SHA-256, and exact workflow run/attempt response validated by verify-perf-gate.py",
    "next_plan_source_updates": [],
    "preflight": "D-332 permits one narrow path-guard correction after the D-331 review finding, then the still-unspent single D-330 no-test workflow_dispatch record preflight after the terminal D-327 readback. Its authenticated exact-run, single-job, timestamped output-log, and run-bound artifact checks must pass before the qualification push; it is not qualification evidence",
    "preflight_receipt": "build/phase28/qualification-recovery/preflight-d330/preflight-receipt.json",
    "raw_artifacts": "artifact-dir-relative paths with SHA-256 values checked against retained bytes",
    "receipt_path": "build/phase28/qualification-recovery/final-receipt.json",
    "required_fields": [
      "build_identity",
      "cgb_results",
      "continuation_results",
      "final_revision",
      "hosted_workflow",
      "legacy_perf_receipt",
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
      "--test-dir",
      "build",
      "-T",
      "Test",
      "--no-compress-output",
      "--test-output-size-passed",
      "16777216",
      "--output-on-failure",
      "--no-tests=error",
      "--output-junit",
      "cgb-corpus-ctest-<observed-run-nonce>.xml"
    ],
    "suite_deadline": "existing 60-minute native-linux job; separate 600-second Cachegrind cap",
    "supplemental_cost": "two actual raw Cachegrind Ir observations; evidence only, no new threshold",
    "supplemental_receipt": "path, SHA-256, run/attempt, and raw Ir files validated by verify-ppu-cost.py"
  },
  "historical_corpus": {
    "cases": [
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
      "final_receipt_fields": [
        "continuation_results"
      ],
      "observed_check": "state_fetch_forks, state_fetch_omission_controls, and the dmg_window_restart runner passed; the restart seed remains public-loader-seeded",
      "ref": "28-01-SUMMARY.md",
      "scope": "focused public save/load continuation; exact final-head qualification pending"
    },
    "PPU-08": {
      "final_receipt_fields": [
        "cgb_results"
      ],
      "observed_check": "verify-cgb-ppu-boundary.py --check compared the pinned candidate and pre-change software baseline",
      "ref": "28-02-SUMMARY.md",
      "scope": "pinned CGB software regression; hardware timing unqualified"
    },
    "PPU-09": {
      "final_receipt_fields": [
        "legacy_perf_receipt",
        "supplemental_perf_receipt"
      ],
      "observed_check": "synthetic receipt and CI controls passed; no real Cachegrind qualification run",
      "ref": "28-04-SUMMARY.md",
      "scope": "bounded receipt controls passed; no real Cachegrind qualification run"
    },
    "PPU-10": {
      "final_receipt_fields": [
        "report_blob",
        "suite_inventory",
        "suite_results"
      ],
      "observed_check": "verify-ppu-qualification.py --self-test and immutable --check-contract; no new external ROM execution",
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
    ".github/scripts/verify-test-inventory.sh": {
      "blob": "9b3767fd7d9ff3c67e2becbf70734e76b73d5412",
      "mode": "100644"
    },
    ".github/scripts/verify-workflow-policy.py": {
      "blob": "547bb90a795dfb89e532cd7d4c20e7aaee0fd93b",
      "mode": "100644"
    },
    ".github/workflows/ci.yml": {
      "blob": "b39df4ccbad8c9f043b76188b2a04ed18fbdf74c",
      "mode": "100644"
    },
    ".github/workflows/phase28-observability-preflight.yml": {
      "blob": "ad5dbf82f06ecca05b64b20dea88996bbe21c3a4",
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
    ".planning/milestones/v0.5-phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-BASELINE.json": {
      "blob": "1864e6ff6a640335c509d1b07034e40a22d1c762",
      "mode": "100644"
    },
    ".planning/milestones/v0.5-phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-EVIDENCE.md": {
      "blob": "2a6a0a615e231194a29075eea86aeb9f23b03dba",
      "mode": "100644"
    },
    ".planning/milestones/v0.5-phases/GB-27-window-and-object-timing/27-06-SUMMARY.md": {
      "blob": "252f34f8cfda7ceeda0840b668c608e828d8a56d",
      "mode": "100644"
    },
    ".planning/milestones/v0.5-phases/GB-27-window-and-object-timing/27-EVIDENCE.md": {
      "blob": "29a40df443eb7a44ed27985b43b4d2a9c3fb2552",
      "mode": "100644"
    },
    ".planning/milestones/v0.5-phases/GB-27-window-and-object-timing/27-VERIFICATION.md": {
      "blob": "5e8fe6215871b1cf8c5ad74d1ac7fa3883604917",
      "mode": "100644"
    },
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-01-SUMMARY.md": {
      "blob": "8c7f66a08d30d2d082894a2e3c282ac97abb2f86",
      "mode": "100644"
    },
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-02-SUMMARY.md": {
      "blob": "77e249563c3066caa03fce722e8f5933633b6fd6",
      "mode": "100644"
    },
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-03-SUMMARY.md": {
      "blob": "e40736b067559b10e2db5ea9f8281e3d18e74480",
      "mode": "100644"
    },
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-04-SUMMARY.md": {
      "blob": "815b0a5039dc6b2773308ac030bad4a419c2e804",
      "mode": "100644"
    },
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-05-PLAN.md": {
      "blob": "fb2919a99dc944e9ef27cf9f69a6188735a21d23",
      "mode": "100644"
    },
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md": {
      "blob": "f7dfef13dd24b235fc0281ee4ccacc8ed96c6a64",
      "mode": "100644"
    },
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-07-PLAN.md": {
      "blob": "23ab2a925fd27709bfe36e459ad59de15d2ff238",
      "mode": "100644"
    },
    "docs/model-gates.md": {
      "blob": "42fad130d96421dd40532cf3660844622592571f",
      "mode": "100644"
    },
    "docs/ppu-corpus.md": {
      "blob": "53c49aa34deafdd8dc8675c0ed74235a0801c98c",
      "mode": "100644"
    },
    "docs/state-format.md": {
      "blob": "130edf7102ec114667f349896f318d650fec960e",
      "mode": "100644"
    },
    "docs/support/unreleased.md": {
      "blob": "6e69fb62f3fff1cfa0e607359fb0350b0bfdaa7a",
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
      "blob": "aee0db8e67199944f170aefb89200773d8d8f8eb",
      "mode": "100644"
    },
    "src/core/gabbaboy_test.h": {
      "blob": "c9f57db0b8e8a06a3eca09db91ac0849ab88523c",
      "mode": "100644"
    },
    "src/core/gbb_accept_input.h": {
      "blob": "1b51a6f147ceb946fc2ae37c37944dc1ed8c4b0b",
      "mode": "100644"
    },
    "tests/CMakeLists.txt": {
      "blob": "95cdfd5b00d485822625c579f2def66859e9297c",
      "mode": "100644"
    },
    "tests/baseline/perf-gate-v1.txt": {
      "blob": "d32967a96b834a2ea6e95953bdaa6107093d7fed",
      "mode": "100644"
    },
    "tests/cmake/ci-lanes.cmake": {
      "blob": "4808f6c0a14d758136350b72b983e0cb44a6db87",
      "mode": "100644"
    },
    "tests/data/cgb-ppu-baseline.json": {
      "blob": "e5c90469ece3cf610f3358034c6d19c78ae3f726",
      "mode": "100644"
    },
    "tests/data/ppu-cost-workload.json": {
      "blob": "e4c3cb339f6921a2afe314e5cdf734e6679fa02c",
      "mode": "100644"
    },
    "tests/data/state-compatibility.json": {
      "blob": "2efa8a192e55c26dc2ab7db1d27d6a38af538a97",
      "mode": "100644"
    },
    "tests/data/state-forks.json": {
      "blob": "44a14eb3d5cd0ef1a3aaa42fbbc7e2636bd70b0c",
      "mode": "100644"
    },
    "tests/data/workflow-policy-controls.json": {
      "blob": "cae2dbe77687b082d4bbe6d3cfcba8d426a18898",
      "mode": "100644"
    },
    "tests/expected-tests.txt": {
      "blob": "8acd1e37a5bf1a740e1f01ccb5eaf0e8e95e6a0a",
      "mode": "100644"
    },
    "tests/fuzz_core.c": {
      "blob": "4932b1ca3f058b7a47d8f124112777524729b5a4",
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
    "tests/scripts/run-ppu-qualification.py": {
      "blob": "98b0c03e4367a922d705afe7e722c4ecb4d45026",
      "mode": "100644"
    },
    "tests/scripts/verify-cgb-ppu-boundary.py": {
      "blob": "2e0da4710d0d5d3f24c55c11d5363c672021bc4b",
      "mode": "100644"
    },
    "tests/scripts/verify-perf-gate.py": {
      "blob": "349ad7bff1e86e6d10f29c76e84613fe46007f60",
      "mode": "100644"
    },
    "tests/scripts/verify-planning-labels.py": {
      "blob": "7f6a936bfbf784d4a648e515c2a34e651e1416dc",
      "mode": "100644"
    },
    "tests/scripts/verify-ppu-cost.py": {
      "blob": "9ccc437f77b3cb0b9460f6b455ffd30c9a68f166",
      "mode": "100644"
    },
    "tests/scripts/verify-ppu-fixtures.py": {
      "blob": "a47b71d52c4460570d86c6249d0c8eede3880735",
      "mode": "100644"
    },
    "tests/scripts/verify-ppu-qualification.py": {
      "blob": "418150eb3b8aace9e4f68b512bc9e54bf94ec80c",
      "mode": "100644"
    },
    "tests/scripts/verify-state-contract.py": {
      "blob": "0c6a53db087ffff19d213a0cff2f59aa739122d4",
      "mode": "100644"
    },
    "tests/scripts/verify-state-forks.py": {
      "blob": "70dd06be11884d66a6f28acc6814d2f62df979dd",
      "mode": "100644"
    },
    "tests/scripts/verify-state-pins.py": {
      "blob": "efc819a533b7eda9a2fb0cf2beb9cf1779b99d06",
      "mode": "100644"
    },
    "tests/scripts/verify-support-ledger.py": {
      "blob": "9fcc49a05d23545191a74f732190adf3387bbbdd",
      "mode": "100755"
    },
    "tests/scripts/verify-workflow-policy-coverage.py": {
      "blob": "7b73780cdae7d85e244c298b57cb07cf52695d77",
      "mode": "100644"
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
      "blob": "0dfe3deaf6784b5c1ac989706ac82931e69e05eb",
      "mode": "100644"
    },
    "tests/test_state_fork.c": {
      "blob": "4d229a34a6b12007553170cb04fe87258dc0733d",
      "mode": "100644"
    }
  },
  "source_paths": [
    ".github/ci-timeouts.json",
    ".github/scripts/verify-test-inventory.sh",
    ".github/scripts/verify-workflow-policy.py",
    ".github/workflows/ci.yml",
    ".github/workflows/phase28-observability-preflight.yml",
    ".planning/milestones/v0.4-REQUIREMENTS.md",
    ".planning/milestones/v0.4-ROADMAP.md",
    ".planning/milestones/v0.5-phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-BASELINE.json",
    ".planning/milestones/v0.5-phases/GB-25-admit-dmg-ppu-fixtures-and-controls/25-EVIDENCE.md",
    ".planning/milestones/v0.5-phases/GB-27-window-and-object-timing/27-06-SUMMARY.md",
    ".planning/milestones/v0.5-phases/GB-27-window-and-object-timing/27-EVIDENCE.md",
    ".planning/milestones/v0.5-phases/GB-27-window-and-object-timing/27-VERIFICATION.md",
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-01-SUMMARY.md",
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-02-SUMMARY.md",
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-03-SUMMARY.md",
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-04-SUMMARY.md",
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-05-PLAN.md",
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-06-PLAN.md",
    ".planning/milestones/v0.5-phases/GB-28-continuation-performance-and-scope-qualification/28-07-PLAN.md",
    "docs/model-gates.md",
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
    "src/core/gbb_accept_input.h",
    "tests/CMakeLists.txt",
    "tests/baseline/perf-gate-v1.txt",
    "tests/cmake/ci-lanes.cmake",
    "tests/data/cgb-ppu-baseline.json",
    "tests/data/ppu-cost-workload.json",
    "tests/data/state-compatibility.json",
    "tests/data/state-forks.json",
    "tests/data/workflow-policy-controls.json",
    "tests/expected-tests.txt",
    "tests/fuzz_core.c",
    "tests/measure_core.c",
    "tests/measure_ppu.c",
    "tests/scripts/run-perf-gate.sh",
    "tests/scripts/run-ppu-cost.sh",
    "tests/scripts/run-ppu-qualification.py",
    "tests/scripts/verify-cgb-ppu-boundary.py",
    "tests/scripts/verify-perf-gate.py",
    "tests/scripts/verify-planning-labels.py",
    "tests/scripts/verify-ppu-cost.py",
    "tests/scripts/verify-ppu-fixtures.py",
    "tests/scripts/verify-ppu-qualification.py",
    "tests/scripts/verify-state-contract.py",
    "tests/scripts/verify-state-forks.py",
    "tests/scripts/verify-state-pins.py",
    "tests/scripts/verify-support-ledger.py",
    "tests/scripts/verify-workflow-policy-coverage.py",
    "tests/test_cgb_ppu_boundary.c",
    "tests/test_ppu.c",
    "tests/test_ppu_corpus.c",
    "tests/test_state_codec.c",
    "tests/test_state_fork.c"
  ],
  "source_tree_digest": "ae7559806c0d1c1d42fa52b39f080c5e554d19a16082b261e07501e5ffe0db8a"
}
```
