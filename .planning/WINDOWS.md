---
schema_version: 1
open_count: 21
waived_count: 0
fixed_count: 3
total_count: 24
last_updated: 2026-12-05T14:29:43.602Z
---

# Broken Windows Ledger

> Cross-phase defect register. With `workflow.windows_enforce` enabled, `/gsd-ship` blocks while `open_count > 0`.
> Waive with `gsd-tools windows waive <id> "<reason>"` (reason required).
> Mark fixed with `gsd-tools windows fixed <id>`.

| id | phase | kind | file | line | description | status | reason | recorded_at | resolved_at |
|----|-------|------|------|------|-------------|--------|--------|-------------|-------------|
| 1 | 02 | deviation | tests/test_cpu.c |  | Updated opcode matrix expectations for explicit HALT/STOP outcomes and IE register reads. | open |  | 2026-10-06T19:26:33.657Z |  |
| 2 | 02 | deviation | fixtures/mooneye/manifest.json |  | Raised DAA's finite execution budget from 200000 to 2000000 half-dots after pinned source workload analysis showed 4096 cases require at least 1343488 half-dots before setup and completion protocol. | open |  | 2026-10-06T20:51:58.126Z |  |
| 3 | 05 | deviation | src/player/audio.c |  | Ring-full producer stalls are counted with lock-free 64-bit backpressure events. | open |  | 2026-10-08T13:03:33.944Z |  |
| 4 | 05 | deviation | tests/test_apu.c |  | Corrected the wave guest program DAC register address and trigger setup after its PCM assertion stayed silent. | open |  | 2026-10-08T13:44:31.478Z |  |
| 5 | 05 | deviation | tests/test_apu.c |  | Moved the generated channel-mask program past ROM header checksum offset 0x14D so checksum generation cannot alter instructions. | open |  | 2026-10-08T13:44:31.569Z |  |
| 6 | 05 | deviation | tests/test_apu.c |  | Extended the reset-test run budget so the guest completes the wave-RAM readback instead of observing only cleared work RAM. | open |  | 2026-10-08T13:47:03.408Z |  |
| 7 | 05 | deviation | src/player/input.c |  | The Task 1 input implementation was staged in its RED test commit after the failing assertion was captured; behavior and classifier evidence still verified before the GREEN commit. | open |  | 2026-10-08T15:55:21.063Z |  |
| 8 | 05 | deviation | tests/player/test_input.c |  | The reconnect queue-full fixture now loads the demo ROM so its retry case has a live guest timeline. | open |  | 2026-10-08T15:55:37.132Z |  |
| 9 | 05 | deviation | src/player/audio.h |  | Added the existing internal adapter header to the task scope so new audio transition functions have declarations shared by main and tests. | open |  | 2026-10-08T16:00:39.497Z |  |
| 10 | 05 | deviation | .github/workflows/preview.yml |  | Corrected stale preview capability claims and package metadata to describe the implemented scoped DMG audio contract. | open |  | 2026-10-08T16:24:49.415Z |  |
| 11 | 12 | deviation | tests/scripts/test-reproduce-age.sh |  | The byte-difference negative control mutates the scratch rebuilt ROM because mutating the committed fixture is rejected first by self-check. | open |  | 2026-10-13T17:06:18.785Z |  |
| 12 | 12 | deviation | cmake/P12Mutants.cmake |  | Adjusted the M3 mutant because divider_phase remains zero and its initial normal-speed phase replacement was equivalent in double speed. | open |  | 2026-10-13T18:02:22.258Z |  |
| 13 | 12 | deviation | cmake/P12Mutants.cmake |  | Made the generated M12 RTC fault use an explicit double_speed local while keeping production RTC code outside that trust domain. | open |  | 2026-10-13T18:02:22.362Z |  |
| 14 | 12 | deviation | tests/expected-tests.txt |  | The planned broad AGE selector includes the pre-existing div timeout negative control (14 tests total; 13 ROM disposition tests). | open |  | 2026-10-14T01:20:16.619Z |  |
| 15 | 12 | deviation | cmake/P12Mutants.cmake |  | M28 mutant scope corrected to double-speed destinations after the AGE sweep measured mode-0 discrimination. | open |  | 2026-10-14T01:52:45.826Z |  |
| 16 | 14 | deviation | tests/scripts/verify-cgb-corpus-inventory.py |  | Manifest lookup by basename rejected nested SameSuite APU outputs despite admitted manifest-relative bytes. | open |  | 2026-10-15T21:11:05.368Z |  |
| 17 | 14 | deviation | tests/external/cgb-corpus-inventory.json |  | Six AGE ROM outputs were marked pending despite pinned ROM, source, and PNG admission evidence; image cases remain pending execution. | open |  | 2026-10-15T21:11:05.476Z |  |
| 18 | 14 | deviation | tests/scripts/verify-age-phase14-contract.py |  | Added hostile AGE fixture bound controls and strict integer bounds after trust-boundary review. | open |  | 2026-10-15T22:11:30.748Z |  |
| 19 | 14 | deviation | tests/scripts/verify-cgb-corpus-inventory.py |  | Updated the corpus selection self-test expected first unbound case after binding all 19 AGE identities. | open |  | 2026-10-15T22:11:43.086Z |  |
| 20 | 17 | unrun-verify | .github/ci-timeouts.json |  | IN-03: report-red has no job-level timeout-minutes ledger row because it has never executed (all 8 nightly runs skipped it); dispatch nightly-asan.yml with report_red_dry_run=true on the pushed head, then add timeout-minutes 5 to the job and a ci-timeouts row citing that run | fixed | dry run 40749683012 at fe4c932 (report-red success, 4 s); job timeout-minutes 5 and provisional ci-timeouts row added | 2026-10-28T18:41:39.658Z | 2026-10-28T18:57:05.000Z |
| 21 | 27 | deviation | tests/test_ppu.c |  | Updated legacy object timing boundaries to match Plan 27-03 authored wait rows. | open |  | 2026-12-05T11:59:31.108Z |  |
| 22 | 27 | deviation | tests/scripts/verify-ppu-fixtures.py |  | Bound the same-X duplicate-fetch mutant to one repeat so the named timing assertion detects it. | open |  | 2026-12-05T11:59:35.101Z |  |
| 23 | 27 | deviation | .planning/phases/GB-27-window-and-object-timing/27-EXPECTATIONS.md |  | Plan 27-04 bounded gap round moved the OBP write to mode-3+64, after the Plan 27-03 object merge at +56, and reran owned-pixel controls successfully. | fixed |  | 2026-12-05T13:11:54.528Z | 2026-12-05T13:12:12.286Z |
| 24 | 27 | deviation | tests/test_dma.c |  | Retimed the stale access-8 DMA PPU word-boundary witness to current access-20 object-wait and access-22 low-data stages while preserving the ±2 half-dot and pixel expectations. | fixed |  | 2026-12-05T14:29:32.706Z | 2026-12-05T14:29:43.602Z |

````json
[
  {
    "id": 1,
    "kind": "deviation",
    "phase": "02",
    "file": "tests/test_cpu.c",
    "line": null,
    "description": "Updated opcode matrix expectations for explicit HALT/STOP outcomes and IE register reads.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-06T19:26:33.657Z",
    "resolved_at": null,
    "milestone": "v0.1"
  },
  {
    "id": 2,
    "kind": "deviation",
    "phase": "02",
    "file": "fixtures/mooneye/manifest.json",
    "line": null,
    "description": "Raised DAA's finite execution budget from 200000 to 2000000 half-dots after pinned source workload analysis showed 4096 cases require at least 1343488 half-dots before setup and completion protocol.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-06T20:51:58.126Z",
    "resolved_at": null,
    "milestone": "v0.1"
  },
  {
    "id": 3,
    "kind": "deviation",
    "phase": "05",
    "file": "src/player/audio.c",
    "line": null,
    "description": "Ring-full producer stalls are counted with lock-free 64-bit backpressure events.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-08T13:03:33.944Z",
    "resolved_at": null,
    "milestone": "v0.1"
  },
  {
    "id": 4,
    "kind": "deviation",
    "phase": "05",
    "file": "tests/test_apu.c",
    "line": null,
    "description": "Corrected the wave guest program DAC register address and trigger setup after its PCM assertion stayed silent.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-08T13:44:31.478Z",
    "resolved_at": null,
    "milestone": "v0.1"
  },
  {
    "id": 5,
    "kind": "deviation",
    "phase": "05",
    "file": "tests/test_apu.c",
    "line": null,
    "description": "Moved the generated channel-mask program past ROM header checksum offset 0x14D so checksum generation cannot alter instructions.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-08T13:44:31.569Z",
    "resolved_at": null,
    "milestone": "v0.1"
  },
  {
    "id": 6,
    "kind": "deviation",
    "phase": "05",
    "file": "tests/test_apu.c",
    "line": null,
    "description": "Extended the reset-test run budget so the guest completes the wave-RAM readback instead of observing only cleared work RAM.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-08T13:47:03.408Z",
    "resolved_at": null,
    "milestone": "v0.1"
  },
  {
    "id": 7,
    "kind": "deviation",
    "phase": "05",
    "file": "src/player/input.c",
    "line": null,
    "description": "The Task 1 input implementation was staged in its RED test commit after the failing assertion was captured; behavior and classifier evidence still verified before the GREEN commit.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-08T15:55:21.063Z",
    "resolved_at": null,
    "milestone": "v0.1"
  },
  {
    "id": 8,
    "kind": "deviation",
    "phase": "05",
    "file": "tests/player/test_input.c",
    "line": null,
    "description": "The reconnect queue-full fixture now loads the demo ROM so its retry case has a live guest timeline.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-08T15:55:37.132Z",
    "resolved_at": null,
    "milestone": "v0.1"
  },
  {
    "id": 9,
    "kind": "deviation",
    "phase": "05",
    "file": "src/player/audio.h",
    "line": null,
    "description": "Added the existing internal adapter header to the task scope so new audio transition functions have declarations shared by main and tests.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-08T16:00:39.497Z",
    "resolved_at": null,
    "milestone": "v0.1"
  },
  {
    "id": 10,
    "kind": "deviation",
    "phase": "05",
    "file": ".github/workflows/preview.yml",
    "line": null,
    "description": "Corrected stale preview capability claims and package metadata to describe the implemented scoped DMG audio contract.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-08T16:24:49.415Z",
    "resolved_at": null,
    "milestone": "v0.1"
  },
  {
    "id": 11,
    "kind": "deviation",
    "phase": "12",
    "file": "tests/scripts/test-reproduce-age.sh",
    "line": null,
    "description": "The byte-difference negative control mutates the scratch rebuilt ROM because mutating the committed fixture is rejected first by self-check.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-13T17:06:18.785Z",
    "resolved_at": null,
    "milestone": "v0.2"
  },
  {
    "id": 12,
    "kind": "deviation",
    "phase": "12",
    "file": "cmake/P12Mutants.cmake",
    "line": null,
    "description": "Adjusted the M3 mutant because divider_phase remains zero and its initial normal-speed phase replacement was equivalent in double speed.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-13T18:02:22.258Z",
    "resolved_at": null,
    "milestone": "v0.2"
  },
  {
    "id": 13,
    "kind": "deviation",
    "phase": "12",
    "file": "cmake/P12Mutants.cmake",
    "line": null,
    "description": "Made the generated M12 RTC fault use an explicit double_speed local while keeping production RTC code outside that trust domain.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-13T18:02:22.362Z",
    "resolved_at": null,
    "milestone": "v0.2"
  },
  {
    "id": 14,
    "kind": "deviation",
    "phase": "12",
    "file": "tests/expected-tests.txt",
    "line": null,
    "description": "The planned broad AGE selector includes the pre-existing div timeout negative control (14 tests total; 13 ROM disposition tests).",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-14T01:20:16.619Z",
    "resolved_at": null,
    "milestone": "v0.2"
  },
  {
    "id": 15,
    "kind": "deviation",
    "phase": "12",
    "file": "cmake/P12Mutants.cmake",
    "line": null,
    "description": "M28 mutant scope corrected to double-speed destinations after the AGE sweep measured mode-0 discrimination.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-14T01:52:45.826Z",
    "resolved_at": null,
    "milestone": "v0.2"
  },
  {
    "id": 16,
    "kind": "deviation",
    "phase": "14",
    "file": "tests/scripts/verify-cgb-corpus-inventory.py",
    "line": null,
    "description": "Manifest lookup by basename rejected nested SameSuite APU outputs despite admitted manifest-relative bytes.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-15T21:11:05.368Z",
    "resolved_at": null,
    "milestone": "v0.2"
  },
  {
    "id": 17,
    "kind": "deviation",
    "phase": "14",
    "file": "tests/external/cgb-corpus-inventory.json",
    "line": null,
    "description": "Six AGE ROM outputs were marked pending despite pinned ROM, source, and PNG admission evidence; image cases remain pending execution.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-15T21:11:05.476Z",
    "resolved_at": null,
    "milestone": "v0.2"
  },
  {
    "id": 18,
    "kind": "deviation",
    "phase": "14",
    "file": "tests/scripts/verify-age-phase14-contract.py",
    "line": null,
    "description": "Added hostile AGE fixture bound controls and strict integer bounds after trust-boundary review.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-15T22:11:30.748Z",
    "resolved_at": null,
    "milestone": "v0.2"
  },
  {
    "id": 19,
    "kind": "deviation",
    "phase": "14",
    "file": "tests/scripts/verify-cgb-corpus-inventory.py",
    "line": null,
    "description": "Updated the corpus selection self-test expected first unbound case after binding all 19 AGE identities.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-10-15T22:11:43.086Z",
    "resolved_at": null,
    "milestone": "v0.2"
  },
  {
    "id": 20,
    "kind": "unrun-verify",
    "phase": "17",
    "file": ".github/ci-timeouts.json",
    "line": null,
    "description": "IN-03: report-red has no job-level timeout-minutes ledger row because it has never executed (all 8 nightly runs skipped it); dispatch nightly-asan.yml with report_red_dry_run=true on the pushed head, then add timeout-minutes 5 to the job and a ci-timeouts row citing that run",
    "status": "fixed",
    "reason": "dry run 40749683012 at fe4c932 (report-red success, 4 s); job timeout-minutes 5 and provisional ci-timeouts row added",
    "recorded_at": "2026-10-28T18:41:39.658Z",
    "resolved_at": "2026-10-28T18:57:05.000Z",
    "milestone": "v0.3"
  },
  {
    "id": 21,
    "kind": "deviation",
    "phase": "27",
    "file": "tests/test_ppu.c",
    "line": null,
    "description": "Updated legacy object timing boundaries to match Plan 27-03 authored wait rows.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-05T11:59:31.108Z",
    "resolved_at": null,
    "milestone": "v0.5"
  },
  {
    "id": 22,
    "kind": "deviation",
    "phase": "27",
    "file": "tests/scripts/verify-ppu-fixtures.py",
    "line": null,
    "description": "Bound the same-X duplicate-fetch mutant to one repeat so the named timing assertion detects it.",
    "status": "open",
    "reason": "",
    "recorded_at": "2026-12-05T11:59:35.101Z",
    "resolved_at": null,
    "milestone": "v0.5"
  },
  {
    "id": 23,
    "kind": "deviation",
    "phase": "27",
    "file": ".planning/phases/GB-27-window-and-object-timing/27-EXPECTATIONS.md",
    "line": null,
    "description": "Plan 27-04 bounded gap round moved the OBP write to mode-3+64, after the Plan 27-03 object merge at +56, and reran owned-pixel controls successfully.",
    "status": "fixed",
    "reason": "",
    "recorded_at": "2026-12-05T13:11:54.528Z",
    "resolved_at": "2026-12-05T13:12:12.286Z",
    "milestone": "v0.5"
  },
  {
    "id": 24,
    "kind": "deviation",
    "phase": "27",
    "file": "tests/test_dma.c",
    "line": null,
    "description": "Retimed the stale access-8 DMA PPU word-boundary witness to current access-20 object-wait and access-22 low-data stages while preserving the ±2 half-dot and pixel expectations.",
    "status": "fixed",
    "reason": "",
    "recorded_at": "2026-12-05T14:29:32.706Z",
    "resolved_at": "2026-12-05T14:29:43.602Z",
    "milestone": "v0.5"
  }
]
````
