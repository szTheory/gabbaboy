# GabbaBoy unreleased support-ledger entries

The chronological Phase 8–14 support notes have been reconciled into the
[versioned v0.2.0 support ledger](v0.2.0.md). This file carries no additional
release qualification. Add future pending evidence here only with its source,
model, execution mode, rights, result disposition, and intended versioned-ledger
destination; do not use it as evidence for a tagged release.

The v0.2.0 ledger records the current CGB software-model corpus receipt and the
explicit absence of CGB game-level evidence. Physical CGB-E remains
UNKNOWN/POLICY. The separate DMG Libbet acceptance and prior mapper, save, RTC,
CGB profile, colour, speed, HDMA, and digital APU scope are summarized with
their boundaries in that ledger.

GDMA and HBlank DMA remain implemented under the selected bootless CGB-CPU-E
software model, with the cancellation, timing and physical-evidence limits in
the versioned ledger and [CGB profile guide](../cgb-profile.md).

Optional Mealybug CGB-C cases are `not-run:rights-gate-G1`, informational only, and outside the CGB-E denominator. Physical CGB-E remains UNKNOWN/POLICY.

## v0.8.0 release note

Earlier Mac players quit on games that HALT every frame, printing a "Guest stopped" line: the
player ended the session on any stop other than a spent time budget or a full audio buffer. This is
fixed. The player now keeps running through HALT, STOP and a locked-up processor, by the same rule
as the libretro core. A locked-up processor freezes the picture, so the window title now says
"Game locked up, press R to reset" until the game is reset, replaced or restored from a save-state
slot. The checks use authored test cartridges and make no claim about any particular game.

The host runner had a related fault: it made one core run call per frame, so a game that halts the
CPU many times per frame got far less guest time than the frames it was asked for. It now runs whole
frames. A locked-up game also no longer makes the runner exit with code 1. A lockup is not a core stop:
the runner prints one `gbb-host: lockup` line and runs the requested frames. Scripts that relied on
exit code 1 for a locked game must read that line.

A Game Boy Color sprite copy (OAM DMA) now blocks only the memory it reads, not everything but high
RAM, so games that keep running from cartridge code during the copy no longer hang there. Save states
from earlier versions are refused; battery saves carry over.

## Phase 21 — native-CGB harness and game-candidate outcome

No CGB game-level evidence exists. The original native-CGB harness passed on the CGB-CPU-E
software model in native mode and remains harness-only. Neither ordered candidate was admitted.
Potion Panic's pinned source and creator-published ROM metadata are observed, but its required
build invokes the D-207-excluded WLE converter and the downloaded ROM has no build receipt binding
it to that source commit. µCity 1.3 stopped at the required `source/engine/hardware.inc` component,
for which no identified grant or notice establishes repository/public-CI scope. These are
rights/source-scope no-go findings, not license prohibitions. No candidate build, admission, native
mode, game execution, progress, observations, or receipts were produced; the creator ROM and
bootless derivative remain ignored local metadata. The unreleased result does not qualify physical
CGB-E, mode-3 timing, perceptual output, or general game compatibility. See [the source-bound
outcome and reproduction commands](../game-acceptance.md#phase-21-outcome).

## Reconciled into v0.3.0

Reconciled into v0.3.0: the save-state and host-contract entries are scoped claims in `tests/data/support-claims-v0.3.json`, rendered into `docs/support/v0.3.0.md` by the version PR.

## Phase 28 — current software qualification record

The Phase 28 evidence record, `28-EVIDENCE.md`, records the historical corpus result, the current
software evidence classes, and the final-head receipt contract. The contract check validates the
claims and source identities. Final qualification of PPU-07–PPU-10 requires independent validation
of the hosted suite and cost receipt at `build/phase28/qualification-hosted/final-receipt.json`.

The historical Phase 25 run at
`9e7458fdf93b458786cc3b2abf35aa74cb0f75f1` executed 4/4 eligible cases and passed 0/4. Two
timed out before a result marker and two reported their source assertion-failure signature. The
five Mealybug cases remain excluded for unresolved image/font rights and DMG-CPU-B provenance.
No external ROM was rerun for this report.

The current evidence is software-only. Project-owned pixels and timestamps, public save/load
continuation, and pinned CGB baseline comparisons establish only their declared software
contracts. A CRC-valid public-loader seed establishes accepted-state continuation, not that guest
execution naturally reached that cut. Phase 28-04's receipt controls used synthetic data; no real
Cachegrind qualification was run, and instruction-reference counts do not establish host
real-time speed. No physical-console, gameplay, perceptual, broad-compatibility, or CGB mode-3
timing result is claimed.

The failed 19,840-pixel DMG-on-CGB Acid2 comparison remains unreplayed and its cause remains
unproven. The accepted v0.4 gaps remain unchanged: seven requirements are Complete, FIXT-01 is
Pending, Phase 24 Task 7 is incomplete, Phase 20/21/23.1 verification is stale, and the D-103
exact-final-head gate remains unfulfilled. No owner gameplay, image-reading, or physical-hardware
action is expected.

## Phase 31 — play does not halt

This section records what the development core does now where it used to stop the session, and what
no evidence yet covers. It is an unreleased note, not a qualification of any release.

What changed, former stop by former stop:

- A read from cartridge RAM that is not present, from unused I/O and from the unusable range
  `$FEA0-$FEFF` now returns a documented value and the guest keeps running on the DMG and CGB
  profiles. Every address can be read and written without ending the run.
- A write to the serial registers while a transfer is pending, with no link partner, is applied
  instead of ending the run. A control write cancels or restarts the transfer, and an external clock
  stays pending. Save and load continue identically.
- STOP wakes on a press of a selected joypad button with no host wake event. STOP while a selected
  button is already held does not stop the machine; it halts, or does nothing when an enabled
  interrupt is pending.
- An illegal opcode locks the CPU, and the clock, picture, sound and timers keep running. The
  lockup is cleared by reset.
- A VRAM DMA with an unusable source reads `$FF`, and a destination outside the selected VRAM bank
  folds back into it. The invalid-block stop is gone.
- The libretro core delivers one frame and its audio per call even for a game that halts the CPU
  many times per frame, keeps running through STOP and a locked-up game, and shows an on-screen
  message with the reason when a game or battery import cannot load.
- Native states now carry behavior version 3 with format version 2. States written by behavior
  version 2 are refused; battery saves are unaffected.

Choices made without hardware evidence (software choices): the serial restart and cancel behavior,
the values read from the unusable range and unused I/O, the destination wrap of a VRAM DMA, the
decision that STOP with a held button halts or does nothing, and the timing of the CPU lockup.

Not covered:

- DMG sprite DMA from ROM or cartridge RAM was not changed.
- The invalid-state fatal stop in the libretro adapter has no automated test, because public calls
  cannot reach that state.
- The owner-game replay of the title-screen stop passed on the libretro adapter (3600 frames, with and
  without input, no stop or message). The optional library refusal sweep has not run.
- The Linux shared-library build and the Steam Deck install belong to the release phase and have not
  run. No Deck check has been performed.
- Real saves must not be used with a development core until the save phase.

## Libretro battery saves and cartridge clock

This note explains the libretro save files and the limits of moving a Preview 1 save. It describes
the adapter contract, not a release or device qualification.

### Save files and migration

`RETRO_MEMORY_SAVE_RAM` is raw cartridge RAM: the header RAM size, or 512 bytes for MBC2, with no
clock tail. Timer-only `$0F` cartridges have no RAM, and cartridges without a battery expose no
battery region; both have size zero and no pointer, so RetroArch writes no `.srm` for them.

`RETRO_MEMORY_RTC` is present only for timer cartridges and is fixed at 29 bytes: the core's
21-byte `GBRT` version 1 clock block followed by an 8-byte little-endian signed Unix-seconds
timestamp recording when the save was made (zero means no timestamp). Other cartridges expose no
RTC region.

To move a Preview 1 timer save, copy only the `.srm` file into the new save directory and leave
the original in place. Preview 1 stored RAM followed by a 21-byte clock tail in that file.
RetroArch truncates the old clock tail at load because the new `.srm` region is only raw RAM. The
RAM prefix is kept, but the old clock resets once; the tail is absent from the rewritten `.srm` and
cannot be recovered by the adapter. Keep any foreign `.rtc` as a separate original because
RetroArch can rewrite its copy; this adapter does not guarantee its preservation.

### Closed-time and refusal limits

Closed-time catch-up runs once per game load from a valid host-time sample and the saved timestamp.
The host sample must be on or after 2000-01-01; a saved timestamp must be nonzero, on or after
that date, and no later than the host time. Equal time, unreadable host time, host rollback, a
missing timestamp, or an unusable timestamp do not advance the clock. A future saved timestamp
suppresses catch-up until host time reaches it.
The adapter cannot distinguish a pending clock recovery from a corrupt but plausible timestamp.
A halted cartridge clock ignores elapsed time, and fast-forward makes comparison to wall time
approximate.

RetroArch copies file bytes only up to each exposed region's size and does not tell the core the
original file length. An oversized `.srm` or `.rtc` therefore loses its truncated tail before
import. For a short file, the untouched suffix remains from the region's prefilled bytes: a short
`.srm` keeps the fresh `$FF` RAM suffix, and a short `.rtc` keeps the adapter's fresh clock block
and zero saved-at stamp. The core cannot recover the original file length or bytes discarded by
truncation. The adapter keeps a refused region's loaded bytes for the session and can continue
using admitted RAM when the RTC is refused. At unload, RetroArch writes each entire exposed region
back, which the adapter cannot prevent; a refused region is not guaranteed to survive on disk.

These limits are grounded in the pinned [RetroArch v1.21.0 `save.c`](https://github.com/libretro/RetroArch/blob/v1.21.0/save.c)
and [v1.22.2 `save.c`](https://github.com/libretro/RetroArch/blob/v1.22.2/save.c) source behavior.
The synthetic harness observed the modeled load, truncation, padding, and whole-region write-back
sequence; it did not run an installed RetroArch build or a Steam Deck. This section makes no claim
about save states, installation, release packaging, Deck behavior, or clock-file interoperability.

## Libretro save states

GabbaBoy refuses a state unless it was written by the exact GabbaBoy release and game ROM. Use the
game's in-game save when moving between releases. Keep its `.srm` file across updates.

A successful older state from the same release restores the cartridge RAM and RTC from that point,
so loading it can roll back saved progress and game time. A frontend that opts into save-memory
preservation can copy its existing `RETRO_MEMORY_SAVE_RAM` and `RETRO_MEMORY_RTC` regions before
the state callback and write those same buffers back afterwards. The adapter reconciles changed,
previously published regions at the next valid serialize or first run. Without that frontend
writeback, the loaded state's RAM and RTC can replace the current save data. The synthetic C
frontend harness reproduced the save-memory backup, state load, and restore order in the pinned
[RetroArch v1.22.2 state-load callback](https://github.com/libretro/RetroArch/blob/69a4f0ea1e8aaf442ae4858f2e7f2b31a1776576/tasks/task_save.c#L968-L1035).

No installed RetroArch build or Steam Deck was run. Phase 34 owns those acceptance checks and
publication.

The local optimized synthetic callback workload at source revision
`a5d1575a78eb10634679f9709ee29dc3bfb0225e` used AppleClang 21.0.0.21000101 on macOS arm64. After
two warm-up batches of 32 calls each, five measured batches of 32 production `retro_serialize` calls gave a
3.63–4.00 ms per-call range with a 3.78 ms median for a 197,894-byte synthetic DMG MBC1 battery
state, and a 2.40–2.43 ms range with a 2.41 ms median for a 189,702-byte synthetic CGB MBC3
timer-only state. These figures characterize this synthetic `retro_serialize` workload on macOS
arm64. The harness excludes real display and audio-device costs. These measurements do not qualify
rewind, run-ahead, or netplay performance.

### Ready-to-publish release note — Phase 34 handoff

> GabbaBoy refuses save states from another release or game ROM. Use in-game saves to carry
> progress between releases. Keep
> the game's `.srm` file across updates. Restoring an older same-release state also restores its
> older cartridge RAM and RTC and can roll that data back. If your frontend enables save-memory
> preservation and writes the pre-load RAM and RTC buffers back after the state callback, it can
> keep those existing saves.

## Reconciled into v0.6.1

Reconciled into v0.6.1: the pulse and noise loudness, audio edge timing, and sound pitch and power-up mixer
entries are recorded in the v0.6.1 release notes, the [v0.6.1 support ledger](v0.6.1.md) and
[the state format history](../state-format.md). They remain software-model evidence only.

## Phase 35 — DMG OAM DMA source correction

This section records a software-model correction under D-355 that is pending the v0.6.2 ledger. It
adds no release qualification.

- Source: the pinned Pan Docs permit OAM DMA source pages `$00–$DF` and describe cartridge ROM
  (`$0000–$7FFF`) and cartridge RAM (`$A000–$BFFF`) sources. The reproduced retail observation is
  Super Mario Land 2 (Rev B) on the owner's Steam Deck: an OAM DMA from page `$A1` (cartridge RAM)
  under the v0.6.1 draft core filled OAM with `$FF`, so every sprite sat off-screen while the
  background and HUD rendered.
- Model and execution mode: DMG-CPU-B as a software model, exercised in the DMG and
  CGB-DMG-compatibility execution modes. This corrects the shared DMA source map; it is not a
  hardware measurement.
- Rights: the regression tests use authored in-memory cartridges and the repository's admitted
  synthetic fixtures. The retail game bytes are not stored; see the phase's `35-DMA-EVIDENCE.md`.
- Result disposition: one shared OAM DMA source map now reads cartridge ROM and cartridge RAM
  through the cartridge and keeps `$E000–$FFFF` at `$FF`. `dmg_dma_cart_ram_source`,
  `dmg_dma_rom_source`, `dmg_dma_source_bounds` and `dma_source_mapping` pass, and the permanent
  `dmg_dma_source_legacy_mutant` rejects the old `$FF`-only map while `dmg_dma_source_legacy_control`
  still passes.
- Intended versioned-ledger destination: `docs/support/v0.6.2.md`.

This section claims no physical DMG evidence and no release qualification.
