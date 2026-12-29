# CGB profile: post-boot state and evidence classes

This document publishes where each post-boot value of the three profile columns comes from
(DECISIONS D-06) and how strong that evidence is (D-07). The table below is a mirror of the
`post_boot[]` table in `src/core/gabbaboy.c`. `test_cgb_tables` parses it and fails on any
difference from the code, in either direction, so the doc cannot drift quietly.

The columns are: DMG (the DMG-CPU-B profile; the value this core implements, byte-pinned by the
v0.1 baseline), CGB (the CGB-CPU-E profile running a CGB-mode ROM) and COMPAT (the CGB-CPU-E
profile running in DMG compatibility mode, which is also the state with no ROM loaded).

## Adopter summary: models, modes and limits

<!-- adopter-model-summary-begin -->
A host selects one of two software models with `gbb_create`: `GBB_PROFILE_DMG_CPU_B` or
`GBB_PROFILE_CGB_CPU_E`. `gbb_probe_rom` reports whether a header fits a profile, and
`gbb_get_info` reports the loaded cartridge. Both models start in a bootless post-boot state;
boot ROMs are skipped and the startup values are emulator policy, not a hardware measurement. On
the CGB-CPU-E software model the cartridge header at `$143` selects native CGB mode or DMG
compatibility mode; with no ROM loaded the instance is in compatibility mode.

Video leaves the core as raw RGB555 values through `gbb_copy_frame_rgb555`; the core applies no
colour correction, and a DMG game in compatibility mode resolves its shades through the instance
palette set with `gbb_set_compat_palette`. Audio leaves the core as digital PCM from
`gbb_run_audio`: 48 kHz signed 16-bit interleaved stereo from the DMG APU model on both profiles.
In native CGB mode a guest reads the digital DAC inputs at `$FF76` and `$FF77`; CGB compatibility
mode reads `$FF`. Double-speed switching, GDMA and HBlank DMA run on the selected software model
and keep their budgets in master half-dots.

These are limits, not omissions. No CGB game-level evidence exists: the CGB test-ROM corpus is
software-model evidence, not game acceptance. Phase 21 passed the original native-CGB harness
under the CGB-CPU-E software model in native mode; that result is harness-only and does not add an
admitted game. Potion Panic and µCity 1.3 both ended in documented rights/source-scope no-go
outcomes; the component evidence and unobserved downstream facts are in
[game acceptance](game-acceptance.md). Physical CGB-E remains UNKNOWN/POLICY. CGB mode-3 timing is
not claimed. No physical or perceptual audio/color qualification is claimed, and nothing here
describes general game compatibility. The evidence rows below say which cells rest on a
hardware-derived test, a document, a differential oracle or project policy.
<!-- adopter-model-summary-end -->

## Phase 22 diagnostic evidence

| Claim area | Phase 22 disposition |
|---|---|
| synthetic composition | supported: original synthetic DMG composition and controls passed |
| source metadata | supported: metadata-only assessment retained all 513 source/ROM names |
| real diagnostic bytes/results | unsupported: no real diagnostic payload or real diagnostic result exists |
| rights and profile applicability | unresolved: the metadata does not supply output rights or model qualification |
| DIAG/RIGHTS requirement completion | pending: DIAG-01 and DIAG-02 remain Pending; RIGHTS-01 remains Pending under Phase 20 ownership |

The original synthetic DMG composition and controls passed. The metadata-only assessment retained all
513 source/ROM names. No real upstream diagnostic payload was fetched, retained, built, run, or
admitted. No real diagnostic result exists.

The seven unresolved gates are acid2_derivative_build_reproducibility,
acid2_component_rights_and_output_scope, acid2_profile_applicability,
gbmicrotest_component_rights_and_output_scope, gbmicrotest_prebuilt_rom_sha256,
gbmicrotest_case_applicability, and gbmicrotest_independent_oracle.

The inventory retains 480 shared-macro verdict cases, two inline FF80–FF82 cases, 31 initial
exclusions, and 482 blocked and not observed protocol candidates. There are zero admitted
and zero executed cases; final suite accounting is incomplete. Git blob IDs and sizes do not provide
ROM SHA-256 values, reproducibility, or redistribution rights.

The source review's DMG-CPU-08 statement is uncertain and suite-wide only. It does not establish
per-case applicability to DMG-CPU-B or CGB-CPU-E. The synthetic result establishes only its
project-authored mask and comparison control; glyph rendering, mode-3 timing, hardware
qualification, game behavior, and broad compatibility remain unqualified. This is insufficient
evidence and does not conclude that license terms prohibit use.

D-141 accepts the revised Phase 22 acceptance criteria only. The original DIAG-01 and DIAG-02
definitions remain unchanged and Pending, and RIGHTS-01 remains Pending under Phase 20 ownership.
Any future real-fixture attempt requires new source-backed evidence and a separately selected scope.

## Evidence classes

| Class | Meaning | Where allowed |
|-------|---------|---------------|
| `HW_TEST` | A named Mooneye hardware test pins the value. | COMPAT column only. |
| `PANDOCS` | Pan Docs documentation. It is prose, not a hardware measurement. | Any column. |
| `ORACLE_SAMEBOY` | A differential oracle (SameBoy). An emulator is not hardware evidence. | Any column. |
| `POLICY` | A deterministic project choice. Every such cell carries a reason. | Any column. |
| `HEADER_DERIVED` | Computed from the ROM header; the cell holds the base value. | Any column. |

Only COMPAT cells carry `HW_TEST`: no hardware test in this project covers CGB mode, and the DMG
column records implemented behaviour, which may differ from Pan Docs (a reason beginning
`diverges-from-pandocs` says so). The `boot_div-cgbABCDE` test applies to CGB revisions A-E, so
the DIV-phase cells are a CGB A-E claim and not a CGB-E-only claim. SameBoy and Pan Docs cells are
never hardware evidence. Values are written `$XX` or `$XXXX`; a header-derived cell shows its
base value and the rule in its reason.

## Post-boot table

<!-- cgb-post-boot-begin -->
| field | column | value | prov | src | reason |
|-------|--------|-------|------|-----|--------|
| a | DMG | $01 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| a | CGB | $11 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| a | COMPAT | $11 | HW_TEST | 4 | Mooneye boot_regs-cgb, compat mode |
| f | DMG | $80 | HEADER_DERIVED | 3 | $B0 when header byte $14D is non-zero, else $80 |
| f | CGB | $80 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| f | COMPAT | $80 | HW_TEST | 4 | Mooneye boot_regs-cgb, compat mode |
| b | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| b | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| b | COMPAT | $00 | PANDOCS | 1 | Pan Docs: B is the title-byte sum when the licensee is $01 (or $33 with new licensee "01"), else $00; header-derived |
| c | DMG | $13 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| c | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| c | COMPAT | $00 | HW_TEST | 4 | Mooneye boot_regs-cgb, compat mode |
| d | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| d | CGB | $FF | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| d | COMPAT | $00 | HW_TEST | 4 | Mooneye boot_regs-cgb, compat mode |
| e | DMG | $D8 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| e | CGB | $56 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| e | COMPAT | $08 | HW_TEST | 4 | Mooneye boot_regs-cgb, compat mode |
| h | DMG | $01 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| h | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| h | COMPAT | $00 | HW_TEST | 4 | Mooneye boot_regs-cgb, compat mode |
| l | DMG | $4D | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| l | CGB | $0D | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| l | COMPAT | $7C | HW_TEST | 4 | Mooneye boot_regs-cgb, compat mode |
| sp | DMG | $FFFE | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| sp | CGB | $FFFE | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| sp | COMPAT | $FFFE | HW_TEST | 4 | Mooneye boot_regs-cgb, compat mode |
| pc | DMG | $0100 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| pc | CGB | $0100 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| pc | COMPAT | $0100 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| div | DMG | $AB | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| div | CGB | $26 | POLICY | 8 | no hardware oracle for CGB mode; real hardware varies with the header and held buttons |
| div | COMPAT | $26 | HW_TEST | 6 | Mooneye boot_div-cgbABCDE; applicability CGB A-E, not a CGB-E-only claim |
| divider_counter | DMG | $AB00 | POLICY | 2 | internal 16-bit counter whose high byte is DIV |
| divider_counter | CGB | $2678 | POLICY | 8 | no hardware oracle for CGB mode; real hardware varies with the header and held buttons |
| divider_counter | COMPAT | $2678 | HW_TEST | 6 | Mooneye boot_div-cgbABCDE; applicability CGB A-E, not a CGB-E-only claim |
| divider_phase | DMG | $00 | POLICY | 2 | sub-tick phase of the divider counter starts aligned |
| divider_phase | CGB | $00 | POLICY | 8 | no hardware oracle for CGB mode; real hardware varies with the header and held buttons |
| divider_phase | COMPAT | $00 | HW_TEST | 6 | Mooneye boot_div-cgbABCDE; applicability CGB A-E, not a CGB-E-only claim |
| tima | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| tima | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| tima | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| tma | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| tma | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| tma | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| tac | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| tac | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| tac | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| serial_data | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| serial_data | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| serial_data | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| serial_control | DMG | $7E | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| serial_control | CGB | $7F | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| serial_control | COMPAT | $7E | HW_TEST | 5 | Mooneye boot_hwio-C, compat mode |
| ie | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| ie | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| ie | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| if | DMG | $00 | POLICY | 2 | diverges-from-pandocs: IF reads $E0 here; Pan Docs lists $E1 |
| if | CGB | $01 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| if | COMPAT | $01 | HW_TEST | 5 | Mooneye boot_hwio-C, compat mode |
| ime | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| ime | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| ime | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| nr11 | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| nr11 | CGB | $80 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| nr11 | COMPAT | $80 | HW_TEST | 5 | Mooneye boot_hwio-C, compat mode |
| nr12 | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| nr12 | CGB | $F3 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| nr12 | COMPAT | $F3 | HW_TEST | 5 | Mooneye boot_hwio-C, compat mode |
| ch1_enabled | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| ch1_enabled | CGB | $01 | POLICY | 8 | channel 1 enabled-but-silent: current volume 0, no boot chime is synthesised (A2) |
| ch1_enabled | COMPAT | $01 | POLICY | 8 | channel 1 enabled-but-silent: current volume 0, no boot chime is synthesised (A2) |
| nr50 | DMG | $77 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| nr50 | CGB | $77 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| nr50 | COMPAT | $77 | HW_TEST | 5 | Mooneye boot_hwio-C, compat mode |
| nr51 | DMG | $F3 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| nr51 | CGB | $F3 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| nr51 | COMPAT | $F3 | HW_TEST | 5 | Mooneye boot_hwio-C, compat mode |
| apu_power | DMG | $01 | POLICY | 2 | diverges-from-pandocs: NR52 reads $F0 here; Pan Docs lists $F1 (channel 1 on) |
| apu_power | CGB | $01 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| apu_power | COMPAT | $01 | HW_TEST | 5 | Mooneye boot_hwio-C, compat mode |
| dma_register | DMG | $FF | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| dma_register | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| dma_register | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| lcdc | DMG | $91 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| lcdc | CGB | $91 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| lcdc | COMPAT | $91 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| stat | DMG | $00 | POLICY | 2 | diverges-from-pandocs: stored STAT bits are 0 and the mode/LY below make STAT read $86; Pan Docs lists $85 |
| stat | CGB | $00 | POLICY | 8 | no hardware oracle for CGB mode; real hardware varies with the header and held buttons |
| stat | COMPAT | $00 | POLICY | 8 | no hardware oracle for CGB mode; real hardware varies with the header and held buttons |
| ly | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| ly | CGB | $00 | POLICY | 8 | no hardware oracle for CGB mode; real hardware varies with the header and held buttons |
| ly | COMPAT | $00 | POLICY | 8 | no hardware oracle for CGB mode; real hardware varies with the header and held buttons |
| lyc | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| lyc | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| lyc | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| scx | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| scx | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| scx | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| scy | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| scy | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| scy | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| wx | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| wx | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| wx | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| wy | DMG | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| wy | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| wy | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| bgp | DMG | $FC | PANDOCS | 1 | Pan Docs Power Up Sequence, DMG |
| bgp | CGB | $FC | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| bgp | COMPAT | $FC | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| obp0 | DMG | $FF | POLICY | 2 | diverges-from-pandocs: OBP0 is $FF here; Pan Docs does not give a fixed value |
| obp0 | CGB | $FF | POLICY | 8 | same value as the DMG cell; Pan Docs gives no CGB-specific value |
| obp0 | COMPAT | $FF | POLICY | 8 | same value as the DMG cell; Pan Docs gives no CGB-specific value |
| obp1 | DMG | $FF | POLICY | 2 | diverges-from-pandocs: OBP1 is $FF here; Pan Docs does not give a fixed value |
| obp1 | CGB | $FF | POLICY | 8 | same value as the DMG cell; Pan Docs gives no CGB-specific value |
| obp1 | COMPAT | $FF | POLICY | 8 | same value as the DMG cell; Pan Docs gives no CGB-specific value |
| ppu_mode | DMG | $02 | POLICY | 2 | diverges-from-pandocs: starts in mode 2 at line 0; Pan Docs STAT $85 implies vblank |
| ppu_mode | CGB | $02 | POLICY | 8 | no hardware oracle for CGB mode; real hardware varies with the header and held buttons |
| ppu_mode | COMPAT | $02 | POLICY | 8 | no hardware oracle for CGB mode; real hardware varies with the header and held buttons |
| joypad_select | DMG | $30 | POLICY | 2 | diverges-from-pandocs: P1 reads $FF here; Pan Docs lists $CF |
| joypad_select | CGB | $30 | ORACLE_SAMEBOY | 7 | SameBoy CGB boot state: P1 reads $FF |
| joypad_select | COMPAT | $30 | HW_TEST | 5 | Mooneye boot_hwio-C, compat mode |
| joypad_buttons | DMG | $00 | POLICY | 2 | no button held at power-on |
| joypad_buttons | CGB | $00 | POLICY | 8 | no button held at power-on |
| joypad_buttons | COMPAT | $00 | POLICY | 8 | no button held at power-on |
| key1 | DMG | $00 | POLICY | 2 | not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored) |
| key1 | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| key1 | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| vram_bank | DMG | $00 | POLICY | 2 | the DMG profile pins the VRAM bank at 0 |
| vram_bank | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| vram_bank | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| svbk | DMG | $00 | POLICY | 2 | not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored) |
| svbk | CGB | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| svbk | COMPAT | $00 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| wram_bank | DMG | $01 | POLICY | 2 | the DMG profile pins the switchable WRAM bank at 1 |
| wram_bank | CGB | $01 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| wram_bank | COMPAT | $01 | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB in compatibility mode |
| bcps | DMG | $00 | POLICY | 2 | not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored) |
| bcps | CGB | $C0 | POLICY | 8 | no hardware oracle for CGB-mode index |
| bcps | COMPAT | $C8 | HW_TEST | 5 | Mooneye boot_hwio-C, compat mode |
| ocps | DMG | $00 | POLICY | 2 | not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored) |
| ocps | CGB | $C0 | POLICY | 8 | no hardware oracle for CGB-mode index |
| ocps | COMPAT | $D0 | HW_TEST | 5 | Mooneye boot_hwio-C, compat mode |
| ff56 | DMG | $00 | POLICY | 2 | not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored) |
| ff56 | CGB | $00 | POLICY | 8 | FF56 latch starts clear; LED and receiver-enable off; read mask is separate D-07 policy |
| ff56 | COMPAT | $00 | POLICY | 8 | compat mode does not decode FF56: reads $FF, writes ignored; internal latch remains 0 |
| ff72 | DMG | $00 | POLICY | 2 | not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored) |
| ff72 | CGB | $00 | POLICY | 8 | initial $00 per D-10; no hardware oracle for this CGB register |
| ff72 | COMPAT | $00 | POLICY | 8 | initial $00 per D-10; no hardware oracle for this CGB register |
| ff73 | DMG | $00 | POLICY | 2 | not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored) |
| ff73 | CGB | $00 | POLICY | 8 | initial $00 per D-10; no hardware oracle for this CGB register |
| ff73 | COMPAT | $00 | POLICY | 8 | initial $00 per D-10; no hardware oracle for this CGB register |
| ff74 | DMG | $00 | POLICY | 2 | not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored) |
| ff74 | CGB | $00 | POLICY | 8 | initial $00 per D-10; no hardware oracle for this CGB register |
| ff74 | COMPAT | $00 | POLICY | 8 | compat mode does not decode FF74: reads $FF, writes ignored; stored value stays 0 |
| ff75 | DMG | $00 | POLICY | 2 | not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored) |
| ff75 | CGB | $00 | POLICY | 8 | bits 4-6 stored; reads $8F with them clear |
| ff75 | COMPAT | $00 | POLICY | 8 | bits 4-6 stored; reads $8F with them clear |
| bg_cram_fill | DMG | $00 | POLICY | 2 | not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored) |
| bg_cram_fill | CGB | $7FFF | PANDOCS | 1 | Pan Docs Power Up Sequence, CGB |
| bg_cram_fill | COMPAT | $7FFF | POLICY | 8 | the compat renderer never reads CRAM and the data ports read $FF in compat mode; deterministic fill only |
| obj_cram_fill | DMG | $00 | POLICY | 2 | not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored) |
| obj_cram_fill | CGB | $7FFF | POLICY | 8 | Pan Docs calls OBJ CRAM uninitialised; white by policy (D-14) |
| obj_cram_fill | COMPAT | $7FFF | POLICY | 8 | the compat renderer never reads CRAM and the data ports read $FF in compat mode; deterministic fill only |
| opri | DMG | $00 | POLICY | 2 | not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored) |
| opri | CGB | $00 | POLICY | 8 | boot ROM leaves priority by OAM index; no hardware oracle (D-08) |
| opri | COMPAT | $00 | POLICY | 8 | compat mode reads OPRI as $FF; stored value inert |
| ram_fill | DMG | $00 | POLICY | 2 | D-025 deterministic fill |
| ram_fill | CGB | $00 | POLICY | 8 | D-025 deterministic fill |
| ram_fill | COMPAT | $00 | POLICY | 8 | D-025 deterministic fill |
<!-- cgb-post-boot-end -->

Palette RAM is filled with white (`$7FFF` words, low byte first) on every reset and ROM load (D-14).
VRAM bank 1 is zero after every reset and ROM load (POLICY, D-40); attribute tests rely on this, and
no uninitialised CRAM or VRAM value is asserted against another emulator.

## Register visibility (FF00-FF7F)

`io_visibility[]` in `src/core/gabbaboy.c` holds one row per address with DMG, CGB and COMPAT
cells. On the CGB profile FF4C-FF7F is decoded from it: KEY0 reads `$FF`; KEY1 reads `$7E` or the
armed bit in CGB mode; VBK reads `$FE` or the bank in both modes and selects VRAM only in CGB mode;
SVBK (CGB mode) reads `$F8` or the raw 3 bits and selects WRAM bank 1-7 (0 selects 1); BCPS and OCPS
store a byte and read it with bit 6 set; BCPD (FF69) and OCPD (FF6B) in CGB mode store a write at
index `BCPS & $3F` (`OCPS & $3F`) and read that byte back, and when the index register's bit 7 is set
every write advances the index (wrapping 63 to 0, bit 7 kept) even when the mode-3 lock blocked the
write; a blocked read returns `$FF` and a read never advances the index; all 8 bits of each byte are
stored. OPRI (FF6C) stores bit 0 and reads `$FE` or that bit; it has no effect on object priority
after boot (the execution mode latch decides that, D-08). In compat mode FF69, FF6B and FF6C read `$FF`
and ignore writes with no index increment. FF72-FF75 are plain registers (FF75 stores bits 4-6 only).
Unused addresses read `$FF` and ignore writes. On the CGB profile, FF51-FF54 program private HDMA
source/destination latches while reads stay `$FF` by POLICY; the source low nibble, destination high
three bits and destination low nibble are masked. Idle writes also reprogram only the corresponding
internal cursor bits. Starts after completion or cancellation continue those cursors unless the
software reprograms them. Writes to FF51-FF54 during an active transfer are ignored by policy.

FF55 implements this bounded state table:

| State and write | Selected software behavior | FF55 readback |
| --- | --- | --- |
| Idle, bit 7 clear | Start GDMA for `low7 + 1` blocks; the CPU is held until all blocks finish. | Remaining blocks minus one while active; `$FF` at completion. |
| Idle, bit 7 set | Arm HDMA for `low7 + 1` blocks. LCD-off or visible mode 0 grants one initial block; otherwise wait for a visible mode-3-to-0 edge. | Remaining blocks minus one while active; `$FF` at completion. |
| Waiting HDMA, bit 7 clear | Cancel the request, discard its remaining work, and retain the advanced cursors. | `$80 | written_low7`; the adopted `$00` sequence reads `$80`. |
| Waiting HDMA, bit 7 set | Replace the remaining block count at the current cursors; keep the existing wait state and do not grant another initial block. | New count minus one. |
| Active block or active GDMA, synthetic register write | Ignore FF51-FF55 writes; normal guest code cannot execute while the modeled steal is active. | Transfer status is unchanged. |

An initial LCD-off/mode-0 kick is one-shot: repeated mode-0 levels and LCD-off time do not drain
remaining HDMA blocks. Later blocks require a genuine visible-line mode-3-to-0 edge; VBlank never
admits one. Disabling LCD while HDMA is waiting discards an unadmitted edge but leaves the request
armed; enabling LCD waits for the next visible edge without a kick. The current guest instruction
retires before a latched edge is serviced, before IRQ dispatch or another opcode.

The selected D-06 software behavior follows the exact SameSuite `hdma_lcd_off` and `hdma_mode0`
sequence: write `$83`, transfer one initial block, read `$02`, cancel with `$00`, then read `$80`.
SameBoy agrees with that sequence. Pan Docs instead describes FF55 cancellation as retaining the
remaining length in the low bits and warns against starting during mode 0; this project preserves
that contradiction and does not modify the upstream expected values. The adopted sequence is tagged
UNKNOWN / author-test plus emulator differential for physical CGB-E, not a hardware result. See
[Pan Docs FF55](https://gbdev.io/pandocs/CGB_Registers.html#ff55--hdma5-cgb-mode-only-vram-dma-lengthmode-start)
and the Phase 13 research record.

### CGB HDMA fixture execution and evidence boundary

The executed CGB HDMA set is the four source- and ROM-pinned SameSuite cases at
`f15645fb049a47ea235f6d2c9a033e72d8087901`, plus MagenTests `hblank_vram_dma` from release
0.5.0. SameSuite rows assert the author-encoded guest result and copied bytes; Magen remains
SameBoy-assisted differential evidence. These results apply to the bootless selected CGB-CPU-E
software model and are not independent physical CGB-E measurements. The D-06 `hdma_lcd_off` and
`hdma_mode0` sequence stays `$83` -> `$02` -> `$00` -> `$80` despite the separate Pan Docs
description; its physical behavior remains UNKNOWN/POLICY. Optional Mealybug CGB-C ROMs remain
`not-run:rights-gate-G1`, informational only, and outside the CGB-E denominator.

<!-- cgb-hdma-dispositions-begin -->
| suite | case | disposition | reason | owner phase | pinned_by |
| --- | --- | --- | --- | --- | --- |
| samesuite | gbc_dma_cont | pass | selected software model pass; physical CGB-E remains UNKNOWN/POLICY | 13 | samesuite_hdma_gbc_dma_cont |
| samesuite | gdma_addr_mask | pass | selected software model pass; physical CGB-E remains UNKNOWN/POLICY | 13 | samesuite_hdma_gdma_addr_mask |
| samesuite | hdma_lcd_off | pass | selected software model pass; physical CGB-E remains UNKNOWN/POLICY | 13 | samesuite_hdma_hdma_lcd_off |
| samesuite | hdma_mode0 | pass | selected software model pass; physical CGB-E remains UNKNOWN/POLICY | 13 | samesuite_hdma_hdma_mode0 |
| magentests | hblank_vram_dma | pass | selected software model pass; MagenTests differential evidence; physical CGB-E remains UNKNOWN/POLICY | 13 | magentests_hblank_vram_dma |
| mealybug-cgb-c | hdma_timing-C | not-run:rights-gate-G1 | not-run:rights-gate-G1 | 13 | - |
| mealybug-cgb-c | hdma_during_halt-C | not-run:rights-gate-G1 | not-run:rights-gate-G1 | 13 | - |
<!-- cgb-hdma-dispositions-end -->

`tests/external/cgb-hdma-dispositions.json` is the provenance and result record; the disposition
verifier checks its fixture pins, denominator, CTest registrations, and this mirror. A missing
optional ROM is not a failure or a pass, and no result here resolves physical CGB-E UNKNOWN/POLICY.

### HDMA source map and overflow policy

Every requested 16-byte block is admitted; no source or destination setup stops the run. The
CGB-only source windows are ROM `$0000-$7FFF`, cartridge mapping `$A000-$BFFF`, and direct WRAM
`$C000-$DFFF`; bytes use `cart_read` or the banked `wram_byte` helper without CPU-bus lockouts.
Missing or disabled cartridge RAM is still a mapped source and returns `$FF` through `cart_read`.
A source in VRAM, echo RAM, OAM, FEA0-FEFF, I/O, HRAM or past `$FFFF` is an invalid transfer: each of
its bytes reads `$FF` without touching host memory, the block completes, and FF55 reports the
usual remaining count. The source cursor keeps counting and wraps at `$FFFF`. The address and overflow
matrices exercise these cells as UNKNOWN / software POLICY, not a physical CGB-E result.

Destination `$9FF0` is legal and commits its 16 bytes. The cursor then represents `$A000`; address
overflow is handled at the next admitted block, which folds the destination back to `$8000` of the
same VRAM bank. A destination that was never written (cursor 0) is folded the same way, so no write
leaves `$8000-$9FFF` of the selected bank. The destination wrap is UNKNOWN on hardware. Mapper ROM,
cartridge RAM, WRAM and VBK are sampled for each newly admitted block, so changes between blocks
affect the next source/destination bank. `cgb_hdma_address_matrix` and `cgb_hdma_overflow_policy`
pin these software choices.

Each byte commits every four master half-dots, for 64 per block with no modeled startup/teardown.
The policy test checks every half-dot around all 16 byte edges at normal and double CPU speed; shifts
of -8, -4, -2, -1, +1, +2, +4 and +8 half-dots fail the sampled-edge contract, with no software blind
window around those edges. The transfer boundary, cadence and sampling phase remain UNKNOWN for
physical CGB-E. Native CGB-mode FF56 stores LED and receiver-enable bits 7-6 and 0; the disconnected
receiver reports no signal, so bit 1 reads high whether reception is disabled or enabled. Bits 5-2
read high as a deterministic project policy because the pinned Pan Docs source leaves them
unspecified. The post-boot table records the FF56 latch's initial value as zero in the CGB policy
column; the read mask is applied at the bus and is not a hardware power-up measurement. Compatibility
mode reads `$FF` and ignores writes; the DMG profile reads `$FF` and ignores writes. There is no host signal, network, peer link or physical IR
path. CGB-mode FF76/FF77 expose read-only digital DAC inputs for channel pairs 2:1 and 4:3;
compatibility mode reads `$FF` and ignores writes. These are software-model qualifications based on
the pinned Pan Docs register description, not physical CGB-E measurements.

<!-- cgb-apu-claims-begin -->
FF76/FF77 expose read-only digital DAC inputs in native CGB mode; CGB compatibility mode reads
`$FF` and ignores writes. The CH3 sample latch keeps its prior value until the next wave fetch.
The pinned SameSuite APU roster contains 70 source-encoded cases, admitted for the CGB-CPU-E
software model in native CGB mode. The `cgb-apu-dispositions.json` records keep each author's
pass expectation separate from the software evaluator's result; current pass, matched-xfail, and
assertion totals come from the current complete receipt in `cgb-corpus-receipt.json`, not this
static profile page. These results qualify only the named digital register behavior and software
transitions. They are not physical CGB-E audio measurements. See
[`cgb-apu-dispositions.json`](../tests/external/cgb-apu-dispositions.json),
[`cgb-corpus-inventory.json`](../tests/external/cgb-corpus-inventory.json), and the private,
versioned receipt produced by `verify-cgb-corpus-report.py`.
<!-- cgb-apu-claims-end -->

In the selected software model, a manually HALTed CPU does not admit new ordinary HBlank blocks.
An already admitted block continues, a timer IF/IE condition wakes HALT, and IME-on wake follows the
normal interrupt vector before the guest resumes. The edge observed during HALT is not replayed;
the guest waits for a later visible HBlank. Public guest tests check FF55 at wake and then observe the
remaining transfer. This behavior is tested at the CGB-CPU-E model boundary only; HALT/DMA arbitration
and exact edge timing remain UNKNOWN for physical CGB-E hardware.

STOP sleep retains an admitted or pending HDMA block and its byte phase while the oscillator is
paused. The stopped run advances the master timeline and applies a queued wake event, but freezes
HDMA, OAM DMA, PPU, timer/DIV, serial and APU state; wake resumes the retained work without creating
a missed HBlank edge. The RTC has no hidden core clock: it changes only through the explicit
catch-up operation, so STOP wall time does not mutate its remainder. These are selected software
policies covered by `cgb_hdma_stop_policy` and its waiting-edge control, not physical CGB-E results.

During an armed speed-switch pause, OAM DMA and HDMA advance alongside the independent speed-pause
remainder. With active or pending HDMA the scheduler commits bounded one-half-dot master ticks;
timer IF/IE can end the switch pause only at its M-cycle boundary, then the admitted block finishes
before interrupt dispatch or guest execution. Completing a block never invokes speed-only
realignment. On a shared half-dot, the established order remains OAM commit, HDMA commit, then PPU
advance and HBlank request. The competing-stall controls exercise both speed directions, timer
wake, OAM, serial, APU and PPU progress, and the unchanged RTC remainder. `cgb_hdma_competing_stalls`
and `cgb_hdma_oam_order` pin this deterministic software policy; collision and speed-pause timing
remain UNKNOWN for physical CGB-E.
The DMG profile never enters this decode: its FF4C-FF7F reads return `$FF` and its writes are silent
no-ops. IE bits 5-7 are stored and read back on the CGB profile only (owner veto item 6).

### Published matrix

The block below is the machine-checked mirror of `io_visibility[]`. `test_cgb_tables io` fails on
any difference in either direction, and a mutated copy of this file is kept as a negative control.
`tests/test_cgb_visibility.c` runs the same cells through the public API from an independent
table written from the D-10 decision, so this block, the code and the behaviour test must all agree.
Addresses handled by the pre-CGB code (FF00-FF02, FF04-FF07, FF0F-FF14, FF16-FF1E, FF20-FF26 and
FF30-FF4B) behave the same on every profile and are not listed. Columns: read and write describe the
cell; `IMPL` means implemented, `DEFERRED(n)` means owned by phase n and failing closed; the last
column is the evidence class (Pan Docs, Mooneye hardware test, SameBoy, or project policy).

<!-- cgb-io-visibility-begin -->
| address | column | read | write | status | src |
|---------|--------|------|-------|--------|-----|
| $FF03 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF03 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF03 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF08 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF08 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF08 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF09 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF09 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF09 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF0A | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF0A | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF0A | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF0B | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF0B | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF0B | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF0C | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF0C | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF0C | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF0D | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF0D | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF0D | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF0E | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF0E | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF0E | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF15 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF15 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF15 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF1F | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF1F | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF1F | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF27 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF27 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF27 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF28 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF28 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF28 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF29 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF29 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF29 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF2A | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF2A | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF2A | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF2B | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF2B | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF2B | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF2C | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF2C | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF2C | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF2D | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF2D | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF2D | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF2E | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF2E | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF2E | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF2F | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF2F | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF2F | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF4C | DMG | $FF | ignored | IMPL | PANDOCS |
| $FF4C | CGB | $FF | ignored | IMPL | PANDOCS |
| $FF4C | COMPAT | $FF | ignored | IMPL | PANDOCS |
| $FF4D | DMG | $FF | ignored | IMPL | PANDOCS |
| $FF4D | CGB | $7E, bit 7 speed, bit 0 armed | bit 0 arms the switch | IMPL | PANDOCS |
| $FF4D | COMPAT | $FF | ignored | IMPL | PANDOCS |
| $FF4E | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF4E | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF4E | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF4F | DMG | $FF | ignored | IMPL | PANDOCS |
| $FF4F | CGB | $FE or bank | bit 0 selects the bank | IMPL | PANDOCS |
| $FF4F | COMPAT | $FE or bank | ignored, bank stays 0 | IMPL | PANDOCS |
| $FF50 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF50 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF50 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF51 | DMG | $FF | ignored | IMPL | POLICY |
| $FF51 | CGB | stored or $FF | stored and $FF | IMPL | POLICY |
| $FF51 | COMPAT | $FF | ignored | IMPL | POLICY |
| $FF52 | DMG | $FF | ignored | IMPL | POLICY |
| $FF52 | CGB | stored or $FF | stored and $F0 | IMPL | POLICY |
| $FF52 | COMPAT | $FF | ignored | IMPL | POLICY |
| $FF53 | DMG | $FF | ignored | IMPL | POLICY |
| $FF53 | CGB | stored or $FF | stored and $1F | IMPL | POLICY |
| $FF53 | COMPAT | $FF | ignored | IMPL | POLICY |
| $FF54 | DMG | $FF | ignored | IMPL | POLICY |
| $FF54 | CGB | stored or $FF | stored and $F0 | IMPL | POLICY |
| $FF54 | COMPAT | $FF | ignored | IMPL | POLICY |
| $FF55 | DMG | $FF | ignored | IMPL | POLICY |
| $FF55 | CGB | stored or $00 | stored and $FF | IMPL | POLICY |
| $FF55 | COMPAT | $FF | ignored | IMPL | POLICY |
| $FF56 | DMG | $FF | ignored | IMPL | POLICY |
| $FF56 | CGB | stored or $3E | stored and $C1 | IMPL | POLICY |
| $FF56 | COMPAT | $FF | ignored | IMPL | POLICY |
| $FF57 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF57 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF57 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF58 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF58 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF58 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF59 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF59 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF59 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF5A | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF5A | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF5A | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF5B | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF5B | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF5B | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF5C | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF5C | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF5C | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF5D | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF5D | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF5D | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF5E | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF5E | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF5E | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF5F | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF5F | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF5F | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF60 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF60 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF60 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF61 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF61 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF61 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF62 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF62 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF62 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF63 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF63 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF63 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF64 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF64 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF64 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF65 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF65 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF65 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF66 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF66 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF66 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF67 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF67 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF67 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF68 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF68 | CGB | stored or $40 | stored and $BF | IMPL | HW_TEST |
| $FF68 | COMPAT | stored or $40 | stored and $BF | IMPL | HW_TEST |
| $FF69 | DMG | $FF | ignored | IMPL | PANDOCS |
| $FF69 | CGB | palette byte at index, $FF while mode 3 | stores at index, auto-increments even when blocked | IMPL | PANDOCS |
| $FF69 | COMPAT | $FF | ignored | IMPL | PANDOCS |
| $FF6A | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF6A | CGB | stored or $40 | stored and $BF | IMPL | HW_TEST |
| $FF6A | COMPAT | stored or $40 | stored and $BF | IMPL | HW_TEST |
| $FF6B | DMG | $FF | ignored | IMPL | PANDOCS |
| $FF6B | CGB | palette byte at index, $FF while mode 3 | stores at index, auto-increments even when blocked | IMPL | PANDOCS |
| $FF6B | COMPAT | $FF | ignored | IMPL | PANDOCS |
| $FF6C | DMG | $FF | ignored | IMPL | SAMEBOY |
| $FF6C | CGB | $FE or bit 0 | bit 0 stored, no priority effect after boot | IMPL | SAMEBOY |
| $FF6C | COMPAT | $FF | ignored | IMPL | SAMEBOY |
| $FF6D | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF6D | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF6D | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF6E | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF6E | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF6E | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF6F | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF6F | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF6F | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF70 | DMG | $FF | ignored | IMPL | PANDOCS |
| $FF70 | CGB | $F8 or raw bank bits | raw 3 bits stored, 0 selects bank 1 | IMPL | PANDOCS |
| $FF70 | COMPAT | $FF | ignored | IMPL | PANDOCS |
| $FF71 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF71 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF71 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF72 | DMG | $FF | ignored | IMPL | SAMEBOY |
| $FF72 | CGB | stored or $00 | stored and $FF | IMPL | SAMEBOY |
| $FF72 | COMPAT | stored or $00 | stored and $FF | IMPL | SAMEBOY |
| $FF73 | DMG | $FF | ignored | IMPL | SAMEBOY |
| $FF73 | CGB | stored or $00 | stored and $FF | IMPL | SAMEBOY |
| $FF73 | COMPAT | stored or $00 | stored and $FF | IMPL | SAMEBOY |
| $FF74 | DMG | $FF | ignored | IMPL | SAMEBOY |
| $FF74 | CGB | stored or $00 | stored and $FF | IMPL | SAMEBOY |
| $FF74 | COMPAT | $FF | ignored | IMPL | SAMEBOY |
| $FF75 | DMG | $FF | ignored | IMPL | PANDOCS |
| $FF75 | CGB | stored or $8F | stored and $70 | IMPL | PANDOCS |
| $FF75 | COMPAT | stored or $8F | stored and $70 | IMPL | PANDOCS |
| $FF76 | DMG | $FF | ignored | IMPL | PANDOCS |
| $FF76 | CGB | channel 2:channel 1 digital DAC values | ignored | IMPL | PANDOCS |
| $FF76 | COMPAT | $FF | ignored | IMPL | PANDOCS |
| $FF77 | DMG | $FF | ignored | IMPL | PANDOCS |
| $FF77 | CGB | channel 4:channel 3 digital DAC values | ignored | IMPL | PANDOCS |
| $FF77 | COMPAT | $FF | ignored | IMPL | PANDOCS |
| $FF78 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF78 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF78 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF79 | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF79 | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF79 | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF7A | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF7A | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF7A | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF7B | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF7B | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF7B | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF7C | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF7C | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF7C | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF7D | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF7D | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF7D | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF7E | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF7E | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF7E | COMPAT | $FF | ignored | IMPL | HW_TEST |
| $FF7F | DMG | $FF | ignored | IMPL | HW_TEST |
| $FF7F | CGB | $FF | ignored | IMPL | HW_TEST |
| $FF7F | COMPAT | $FF | ignored | IMPL | HW_TEST |
<!-- cgb-io-visibility-end -->

### Deferred accesses

No register is deferred any more: every address on both profiles completes a read and a write, so a
guest is only ever stopped by its budget, a HALT with nothing to wake it, or full output buffers. The
`DEFERRED` cell kinds and the read pre-flight stay in the core so a later register can still fail
closed before it changes state, but no published cell uses them. A write to an unused or
unusable address changes nothing.

### STOP with KEY1 armed

D-01 gates the speed-switch path on the CGB profile, CGB execution mode and KEY1 bit 0 armed. At
STOP, the implementation evaluates the D-02 decision table before preflighting the bytes that case
actually reads. The table is based on SameBoy `stop()` and triangulated with the named AGE rows;
SameBoy details without an independent hardware pin remain explicitly qualified below.

| Case | Condition when STOP is evaluated | Implemented outcome | Basis and boundary |
| --- | --- | --- | --- |
| 1 | A selected joypad line is low; no enabled interrupt is pending | No switch; KEY1 stays armed and DIV is not reset. STOP reads its operand, advances PC by two, and enters the normal HALT path. | `ORACLE_SAMEBOY`; held-button behavior is `expected-failure:speed-switch-held-button-oracle-only`. |
| 2 | A selected joypad line is low; an enabled interrupt is pending | No switch or stall; STOP is one byte and does not halt. | `ORACLE_SAMEBOY`; one-byte handling is not independently pinned. |
| 3 | No selected joypad line is low; an enabled interrupt is pending | Speed flips, KEY1 bit 0 clears and DIV resets at STOP retire. There is no stall and STOP is one byte, so the next byte executes as an opcode; with IME set, interrupt dispatch proceeds normally. | AGE `caution/spsw-interrupts*` author-attests no pause and the DIV reset; speed-flip and length details are `ORACLE_SAMEBOY` only, named `expected-failure:speed-switch-pending-irq-oracle-only`. |
| 4 | No selected joypad line is low; no enabled interrupt is pending | STOP reads its operand, advances PC by two, flips speed, clears KEY1 bit 0, resets DIV and loads the persisted speed-switch stall. | AGE `spsw-stop-prefetch-cgbBCE` and `spsw-div-cgbBCE` author-attest the fetch and reset; `spsw-tima` contributes stall evidence. |

The switching STOP in cases 3 and 4 costs two CPU M-cycles through
`GBB_STOP_SWITCH_COST_HALF_DOTS` (D-38). DMG, compat, unarmed and held-button STOP keep their
existing cost. Only cases that read an operand preflight it; cases 2 and 3 never read that byte.
The operand value is ignored, so `$00` and `$FF` produce the same STOP result (D-04).

The stall is persisted machine state, consumed by a dedicated branch after the stopped check and
before interrupt dispatch. Without competing HDMA it advances devices in one CPU M-cycle quantum;
with active or pending HDMA it uses one-half-dot ticks and decrements the independent switch
remainder on those same ticks. It obeys the caller budget and output/headroom checks, and reports
`GBB_STOP_BUDGET` when a call ends mid-stall;
it never reports `GBB_STOP_STOPPED` or `GBB_STOP_HALTED_IDLE`, and never sets `stopped`. PPU, APU,
DIV/TIMA, serial and OAM DMA continue advancing while the CPU is stalled. An enabled interrupt
ends the stall at the next M-cycle boundary; IME dispatches the handler, while IME clear resumes
after STOP (D-08/D-34). The IME-on AGE row is author-attested but warns of CGB-E instability; the
other wake details remain `expected-failure:speed-switch-wake-oracle-only`.

On every entry into normal speed, D-09 adds a four-half-dot persisted realignment tail when master
time is four modulo eight. This applies at the normal-speed switch with no long stall, at a stall
completion and at an early wake. The policy is deterministic; odd PPU-mode phase behavior remains
`expected-failure:speed-switch-odd-mode-alignment`. The difference between armed and unarmed held
button handling is recorded as `expected-failure:unarmed-stop-held-button` (D-36). The remaining
DMG, compat and unarmed STOP path reports `GBB_STOP_STOPPED` as before.

### Speed-switch stall length

The stall length is measured in CPU T-cycles at the destination speed. The pre-run derivation used
the distance between DIV reset at STOP retire and CPU resume: SameBoy's `0x20008` minus the 4 T
SameBoy removes at IME=0 gives `0x20004`. That was a working model pending the committed-core AGE
run, not a hardware-datasheet claim.

Measured window. On committed core revision `2e78a48`, the pinned AGE `spsw-div-cgbBCE` software
fixture passes all five rows for the inclusive stall window `[0x20004, 0x20007]` T. The
`age_stall_window` CTest re-measures the four boundary points on every run: `0x20003` fails,
`0x20004` passes, `0x20007` passes, and `0x20008` fails. The committed
`GBB_SPEED_SWITCH_STALL_T` remains `0x20004` T and counts CPU T-cycles at the destination speed;
it is the only M-aligned value inside that window and equals SameBoy's `0x20008` minus the 4 T
adjustment.
The conversion is `T × 1` half-dot per T when switching to double speed and `T × 2` half-dots per
T when switching to normal speed. At `0x20004`, the measured model advances 131076 half-dots to
double and 262152 to normal, or 32769 M-cycles in either direction. A +1 half-dot M28 mutant stays
inside the `spsw-div-cgbBCE` window, so that ROM alone does not distinguish the low bits. The full
D-21 AGE sweep also shows `spsw-mode0-cgbBCE` changes its result under M28; this is recorded as
discriminating evidence, not as a reason to fit the constant. These are software measurements from
the pinned, author-attested AGE corpus; no physical hardware measurement is claimed. The 2050 M /
8200 T (`0x2008`) alternative and the claim that DIV does not tick are
inconsistent with the AGE `spsw-tima` and `spsw-div` observations. SameBoy uses a `0x20008` T
countdown; Gambatte uses `0x20000` T to double and `0x20008` T to normal. Direction-dependent
real-time asymmetry remains `expected-failure:speed-switch-stall-direction-asymmetry`.

### Future save-state fields

The v0.3 state format will need `double_speed`, `cpu_stall_half_dots`, `cpu_stall_kind` and
`key1_armed` so it can resume through a switch or during its stall.

The following behavior remains explicitly unmodelled or outside this profile: PPU output during
the pause (`expected-failure:speed-switch-pause-ppu-output`); odd-mode realignment
(`expected-failure:speed-switch-odd-mode-alignment`); APU length-counter delay after a switch
(`expected-failure:apu-lc-delay-after-switch`, Phase 14); the CGB-E immediate TIMA increment after
DIV reset (`expected-failure:cgb-e-div-reset-immediate-increment-delay`, D-35); DMG double-speed
LCD/CPU alignment (`expected-failure:ds-lcd-cpu-alignment`); CGB mode-3 length
(`expected-failure:cgb-mode3-length`, Phase 14); the selected armed-HDMA/speed-pause overlap policy
is exercised by `cgb_hdma_competing_stalls`, while physical collision and timing remain UNKNOWN;
and the STOP/OAM bug on a speed switch (`expected-failure:speed-switch-stop-oam-bug`, Phase 14).

<!-- cgb-speed-dispositions-begin -->
| suite | case | disposition | reason | owner phase | pinned_by |
|-------|------|-------------|--------|-------------|-----------|
| age-test-roms | spsw-div-cgbBCE | pass | - | 12 | age_spsw_div_cgbBCE |
| age-test-roms | spsw-tima-cgbE | expected-failure | expected-failure:cgb-e-div-reset-immediate-increment-delay | 12 | age_spsw_tima_cgbE |
| age-test-roms | spsw-tima-cgbBC | expected-failure | expected-failure:cgb-e-div-reset-immediate-increment-delay | 12 | age_spsw_tima_cgbBC |
| age-test-roms | spsw-stop-prefetch-cgbBCE | pass | - | 12 | age_spsw_stop_prefetch_cgbBCE |
| age-test-roms | spsw-interrupts-cgbE | expected-failure | expected-failure:cgb-e-div-reset-immediate-increment-delay | 12 | age_spsw_interrupts_cgbE |
| age-test-roms | spsw-mode0-cgbBCE | expected-failure | expected-failure:cgb-mode3-length | 14 | age_spsw_mode0_cgbBCE |
| age-test-roms | spsw-ch2-lc-delay-cgbBCE | expected-failure | expected-failure:apu-lc-delay-after-switch | 14 | age_spsw_ch2_lc_delay_cgbBCE |
| age-test-roms | stat-mode-ds-cgbBCE | expected-failure | expected-failure:cgb-mode3-length | 14 | age_stat_mode_ds_cgbBCE |
| age-test-roms | stat-mode-cgbE | expected-failure | expected-failure:cgb-mode3-length | 14 | age_stat_mode_cgbE |
| age-test-roms | stat-mode-sprites-ds-cgbBCE | expected-failure | expected-failure:cgb-mode3-length | 14 | age_stat_mode_sprites_ds_cgbBCE |
| age-test-roms | stat-mode-sprites-dmgC-cgbBCE | expected-failure | expected-failure:cgb-mode3-length | 14 | age_stat_mode_sprites_dmgC_cgbBCE |
| age-test-roms | stat-mode-window-ds-cgbBCE | expected-failure | expected-failure:cgb-mode3-length | 14 | age_stat_mode_window_ds_cgbBCE |
| age-test-roms | stat-mode-window-cgbBCE | expected-failure | expected-failure:cgb-mode3-length | 14 | age_stat_mode_window_cgbBCE |
| age-test-roms | spsw-interrupts-cgbBC | digest-only | not-vendored | 12 | - |
| gabbaboy-model | speed-switch-stall-direction-asymmetry | expected-failure | expected-failure:speed-switch-stall-direction-asymmetry | 12 | cgb_speed_stall_length |
| gabbaboy-model | speed-switch-pause-ppu-output | expected-failure | expected-failure:speed-switch-pause-ppu-output | 12 | cgb_speed_xfail_pause_ppu_output |
| gabbaboy-model | speed-switch-odd-mode-alignment | expected-failure | expected-failure:speed-switch-odd-mode-alignment | 12 | cgb_speed_realign |
| gabbaboy-model | apu-lc-delay-after-switch | expected-failure | expected-failure:apu-lc-delay-after-switch | 14 | age_spsw_ch2_lc_delay_cgbBCE |
| gabbaboy-model | cgb-dma-restart-oracle-only | expected-failure | expected-failure:cgb-dma-restart-oracle-only | 12 | cgb_speed_xfail_dma_restart |
| gabbaboy-model | cgb-e-div-reset-immediate-increment-delay-tima | expected-failure | expected-failure:cgb-e-div-reset-immediate-increment-delay | 12 | age_spsw_tima_cgbE |
| gabbaboy-model | cgb-e-div-reset-immediate-increment-delay-interrupts | expected-failure | expected-failure:cgb-e-div-reset-immediate-increment-delay | 12 | age_spsw_interrupts_cgbE |
| gabbaboy-model | unarmed-stop-held-button | expected-failure | expected-failure:unarmed-stop-held-button | 12 | cgb_speed_dmg_unarmed_unchanged |
| gabbaboy-model | speed-switch-hdma-hblank-across-stall | pass | - | 13 | cgb_hdma_competing_stalls |
| gabbaboy-model | speed-switch-stop-oam-bug | expected-failure | expected-failure:speed-switch-stop-oam-bug | 14 | cgb_speed_xfail_stop_oam_unchanged |
| gabbaboy-model | ds-lcd-cpu-alignment | expected-failure | expected-failure:ds-lcd-cpu-alignment | 14 | age_spsw_mode0_cgbBCE |
| gabbaboy-model | cgb-mode3-length | expected-failure | expected-failure:cgb-mode3-length | 14 | age_stat_mode_cgbE |
| gabbaboy-model | speed-switch-held-button-oracle-only | expected-failure | expected-failure:speed-switch-held-button-oracle-only | 12 | cgb_speed_stop_cases |
| gabbaboy-model | speed-switch-pending-irq-oracle-only | expected-failure | expected-failure:speed-switch-pending-irq-oracle-only | 12 | cgb_speed_stop_cases |
| gabbaboy-model | speed-switch-wake-oracle-only | expected-failure | expected-failure:speed-switch-wake-oracle-only | 12 | cgb_speed_wake_ime_off |
| gabbaboy-model | cgb-dma-write-conflict-oam | expected-failure | expected-failure:cgb-dma-write-conflict-oam | 41 | cgb_dma_xfail_write_conflict_oam |
| gabbaboy-model | cgb-dma-e0-source-cells | expected-failure | expected-failure:cgb-dma-e0-source-cells | 41 | cgb_dma_xfail_e0_source |
| gabbaboy-model | cgb-dma-operand-sample-time | expected-failure | expected-failure:cgb-dma-operand-sample-time | 41 | cgb_dma_xfail_operand_sample_time |
| gabbaboy-model | cgb-dma-double-speed-uncaptured | expected-failure | expected-failure:cgb-dma-double-speed-uncaptured | 41 | cgb_dma_xfail_double_speed |
| gabbaboy-model | cgb-dma-hdma-overlap | expected-failure | expected-failure:cgb-dma-hdma-overlap | 41 | cgb_dma_overlap_gdma |
| gabbaboy-model | cgb-dma-capture-joyp-post-boot | expected-failure | expected-failure:cgb-dma-capture-joyp-post-boot | 41 | cgb_dma_xfail_joyp_post_boot |
| gambatte | speedchange | not-admitted | gpl-2.0-cgb-c-results | 12 | - |
| not-applicable | mooneye | not-applicable | no-applicable-cgb-speed-switch-tests | 12 | - |
| not-applicable | blargg | not-applicable | no-applicable-cgb-speed-switch-tests | 12 | - |
| not-applicable | acid2 | not-applicable | no-applicable-cgb-speed-switch-tests | 12 | - |
<!-- cgb-speed-dispositions-end -->

AGE rows cover the 13 admitted ROMs listed in `fixtures/age/manifest.json`; `spsw-interrupts-cgbBC` remains source-digest-only and is not vendored. The Phase 11 dispositions retain `m3-bg-*` as `vendored: false`. The D-21 sweep records that `spsw-div-cgbBCE` is insensitive to M28, while `spsw-mode0-cgbBCE` changes its measured result.

AGE rows cover the 13 admitted ROMs listed in `fixtures/age/manifest.json`; `spsw-interrupts-cgbBC` remains source-digest-only and is not vendored. The Phase 11 dispositions retain `m3-bg-*` as `vendored: false`.

AGE rows cover the 13 admitted ROMs listed in `fixtures/age/manifest.json`; `spsw-interrupts-cgbBC` remains source-digest-only and is not vendored. The Phase 11 dispositions retain `m3-bg-*` as `vendored: false`.

AGE rows cover the 13 admitted ROMs listed in `fixtures/age/manifest.json`; `spsw-interrupts-cgbBC` remains source-digest-only and is not vendored. The Phase 11 dispositions retain `m3-bg-*` as `vendored: false`.

### Phase 14 inherited AGE timing assertions

The pinned AGE `stat-mode.inc` labels all 14 normal-speed STAT rows by mode and SCX value. The
`stat-mode-cgbE` record binds those source labels to the exact expected bytes in its ROM table and
the observed bytes, row verdicts, mask `0D11`, and signature
`529c3f4d3b1571437d88b1c4806ada4dfa786b4740751b3128628df6abe8ffe9`. Five rows match and nine
fail. The complete ROM remains an expected failure; row-level passes do not promote the guest.

`age_stat_mode_cgbE_phase14_controls` checks the unchanged guest against that record, then applies a
one-dot mode-3 startup defect to a private test-core copy. The twin must produce a mismatch for a
named source row. This verifies assertion sensitivity and does not select a production timing
correction. The current AGE comparison does not isolate one PPU event well enough to justify
changing `ppu_update_stat_line`, window timing, or fetch/stall behavior; those gates retain their
specific evidence limits.

### IE bits 5-7

On the CGB profile (both modes) IE stores and reads back all 8 bits. On the DMG profile IE keeps
`& $1F` and bits 5-7 read as 1. Interrupt dispatch masks with `$1F` on both profiles, so the extra
bits never vector.

### Unused and unusable addresses

- **FEA0-FEFF (unusable range).** While OAM is blocked (LCD on in mode 2 or 3) a read returns `$FF`
  on both profiles. While OAM is accessible, the DMG profile reads `$00` and the CGB profile reads
  the high nibble of the low address byte in both nibbles (`$FEA0` reads `$AA`, `$FEBC` reads `$BB`,
  `$FEFF` reads `$FF`). Writes are ignored and OAM is never changed.
- **DMG FF4C-FF7F and the other unused I/O addresses.** Reads return `$FF` and writes are ignored
  (Pan Docs memory map; Mooneye `unused_hwio-GS` records the same default). The `unused_hwio-GS` ROM
  is not admitted.
- **Cartridge RAM that is absent or disabled.** Reads return `$FF`.

These unused-address values are documented or software choices, not hardware measurements. The
CGB-E nibble rule and the DMG `$00` are software choices for the revisions this project models; the
`$FF` values follow Pan Docs.

## Banked memory and OAM DMA sources

The CGB profile in CGB mode has two VRAM banks (VBK, FF4F) and eight 4 KiB work RAM banks (SVBK,
FF70). C000-CFFF and its echo E000-EFFF are always bank 0; D000-DFFF and its echo F000-FDFF are
the bank SVBK selects, and SVBK 0 selects bank 1. In compatibility mode and on the DMG profile
the banks never move. `banking_*` cases prove this through guest code, with a core mutant for the
echo range (`banking_mutant_echo_ignores_bank`).

### OAM DMA sources

The DMG and CGB columns share one source map under D-355; the CGB column applies to both CGB
modes (D-16). Page numbers are the high byte written to FF46.

| Pages | DMG | CGB | CGB provenance |
|-------|-----|-----|----------------|
| 00-7F | ROM through the mapper (`cart_read`) | ROM through the mapper (`cart_read`) | PANDOCS, not hardware-verified |
| 80-9F | VRAM | VRAM bank `VBK` | PANDOCS |
| A0-BF | cartridge RAM or RTC through the mapper (`cart_read`; `$FF` when disabled) | cartridge RAM or RTC through the mapper (`cart_read`; `$FF` when disabled) | PANDOCS, not hardware-verified |
| C0-CF | WRAM | WRAM bank 0 | PANDOCS |
| D0-DF | WRAM | WRAM bank `SVBK` (0 reads as 1) | PANDOCS |
| E0-FF | `$FF` | `$FF` | ORACLE_SAMEBOY, not hardware-verified |

The cartridge and E0-FF cells are documentation or oracle claims. They are not hardware-verified for
CGB-E, and no document, test or release note may describe them as such. `banking_dma_rom_page`,
`banking_dma_cart_ram` and `banking_dma_high_pages` pin the implemented values.

### OAM DMA bus conflicts

On the CGB profile, in both CGB modes, the cartridge (ROM and RAM), work RAM and VRAM are three
separate buses, and a CPU access conflicts with an OAM DMA only on the bus the DMA reads. Pages
00-7F, A0-BF and E0-FF are cartridge sources, 80-9F is VRAM and C0-DF is work RAM.

| CPU access during the transfer | Result |
|--------------------------------|--------|
| The DMA's own bus | a read returns the byte being copied; a write is lost |
| Work RAM or echo, cartridge source | the access goes ahead, with address bit 12 taken from the source page |
| Any other bus | the access goes ahead |
| OAM and FEA0-FEFF | a read returns `$FF`; a write is lost |
| FF00-FFFF (I/O, HRAM, IE) | the access goes ahead |

During a VRAM-sourced transfer the PPU's mode-3 VRAM lock still comes first. The rule follows the
hardware captures in AntonioND `gbc-hw-tests` (MIT) and applies to the profile, not the execution
mode. The DMG profile is unchanged: only HRAM and FF46 answer during a transfer. The gate rows are
GATE-16 (read) and GATE-25 (write) in `docs/model-gates.md`, and the `cgb_dma_*` cases check the
rule through guest code.

### Limitations

Each limit is a named expected failure in the disposition table above, with a case that pins the
current behaviour so a later change is deliberate.

- **cgb-dma-write-conflict-oam.** A lost write does not corrupt the OAM byte being copied. Hardware
  can, and the sources disagree on how.
- **cgb-dma-e0-source-cells.** E0-FF pages copy `$FF`. The capture cartridge decodes those addresses
  as cartridge RAM, so 32 of its 120 cells for these sources differ.
- **cgb-dma-operand-sample-time.** Operand bytes are read as of the start of the instruction. Code
  running from the DMA's own bus can therefore see the byte of a neighbouring M-cycle.
- **cgb-dma-double-speed-uncaptured.** The captures are single speed. Double speed applies the same
  rule without a measurement.
- **cgb-dma-hdma-overlap.** GDMA or HDMA during an OAM DMA runs independently of it. Hardware has
  special behaviour there that is not modelled.
- **cgb-dma-capture-joyp-post-boot.** The capture reads JOYP as `$CF`; this core's bootless
  post-boot value reads `$FF`. This is not a bus conflict.

## Compatibility palette

In compatibility mode a DMG game's shade indices are resolved per pixel through an instance palette
instead of CRAM: three sets (background, OBJ0, OBJ1) of four RGB555 values. One rule generates the
default: a brightness ramp Y = 31, 21, 11, 1 for shades 0 to 3, with R = Y, G = Y - (Y >> 3) and
B = Y - (Y >> 2), packed `R | G << 5 | B << 10` with bit 15 clear. The same ramp seeds all three
sets. A host can override the palette with `gbb_set_compat_palette`; the override survives reset and
ROM load.

<!-- cgb-compat-palette-begin -->
| set | shade 0 | shade 1 | shade 2 | shade 3 |
| --- | --- | --- | --- | --- |
| BG | $639F | $4275 | $254B | $0421 |
| OBJ0 | $639F | $4275 | $254B | $0421 |
| OBJ1 | $639F | $4275 | $254B | $0421 |
<!-- cgb-compat-palette-end -->

These values were authored for GabbaBoy from the rule above without reference to any boot-ROM,
title-hash, peer-emulator or other third-party palette table (rights gate G4). The look is an owner
veto item (D-18). `cgb_tables_compat_palette` compares this block with the code and with the rule.

## Colour path scope

CGB mode-3 length, WX and window-range timing differences are not claimed (D-09). The one
timing-adjacent difference that is modelled is that CGB mode enables the window by LCDC bit 5 alone;
when LCDC bit 0 is clear that changes the window-start stall, and it is recorded in the GATE-81 row of
`docs/model-gates.md`. The colour path reads PPU dot time only (D-36): it resolves each pixel against
the live palette RAM at the dot it is produced and never consults a wall clock or a host-side frame
boundary. The renderer reads VRAM through an explicit bank argument rather than through the CPU
`VBK` selection, so a CPU bank switch cannot change what the renderer draws. The Phase 13 HDMA
tracer samples VBK at block admission; other HDMA behavior remains outside the colour path. AGE
has no CGB colour, attribute or priority ROM at its pinned commit, so it is not Phase 11 colour
evidence (D-20). Phase 14 executed its six mode-3 image targets against pinned source references;
all six remain author pass targets and currently record exact expected-failure RGB555 signatures.

### LY=153 register reset (Phase 40)

The guest-visible `LY` register resets to 0 shortly after line 153 begins, even though VBlank mode
1 runs to the end of that line. Pan Docs Rendering states this directly ("Line 153 is hatched
because LY is reset to 0 early shortly after that line begins, even though VBlank lasts until the
end of the line"), and Gambatte `getLyReg` models the same reset (immediate in normal speed, within
8 cc of the increment in double speed). The core applies the reset to the `$FF44` read only, at
PPU dot 4 onward on line 153, in double speed; the internal `LY` counter, the mode-1 VBlank window
and the line-0 boundary are untouched, so rendering and serialized state do not change. The reset
is scoped to double speed so the DMG path and the DMG `measure_ppu` workload (which have no double
speed) are unchanged; this is a `BOTH GATE-00` basis in `read8`, not a DMG/CGB split. A
palette-rewriting double-speed cart that waits for `LY == 0` therefore starts two VBlank batches per
frame in the reference and now does so in the core, closing the per-frame palette drift; the
authored handler replica in `tests/trace_cram_raster.c --handler-replica` pins the 144-block
reference count.

### Bounded Phase 38 mode-3 attempt (parked 2026-12-19)

Phase 38 tested whether a CGB-branch mode-3 startup change alone could flip the two named AGE
cases. The pre-change baseline is unchanged: `spsw-mode0-cgbBCE` passes 3/15 rows with mask
`01C0` and signature `d2410ea8…33e82`; `stat-mode-ds-cgbBCE` passes 0/14 rows with mask `0000`
and signature `fae5d30c…a3edae`. Three CGB-only startup candidates were measured with `test_age`
on the same fixtures: adding the Pan Docs `SCX % 8` startup pause (`spsw` 1/15, mask `0040`;
`stat` 0/14, mask `0000`), a one-dot-longer 13-dot startup (`spsw` 6/15, mask `7E00`; `stat`
0/14, mask `0000`), and a one-dot-shorter 11-dot startup (`spsw` 0/15, mask `0000`; `stat` 0/14,
mask `0000`). No candidate reached either full mask (`7FFF` / `3FFF`). The `spsw-mode0` rows need
opposite shifts in their early and late segments, so a fixed startup constant cannot satisfy them;
the remaining `LY` differences are the separate `ds-lcd-cpu-alignment` family, not mode-3 length.

The CGB change was therefore reverted in the same task. No speculative constant is kept, and the
speed record, inventory and mirror rows are unchanged. This is a measured park, not a claimed fix.
`verify-cgb-speed-dispositions.py` passes with the unchanged record (34 rows), and
`cgb_age_assertion_identity` and `cgb_research14_dispositions` pass, so their pinned counts stay at
13 cases / 142 rows / 105 mode-0 semantic rows / 19 age identities and 31 gates / 27 unknown.

The guards pass unchanged after the revert: `verify-dmg-baseline.sh` reports 2231 inventory keys,
15 Mooneye keys, 20 acceptance keys, 2 bench keys and 1939 change rows, and the three canned
`perf_gate_canned_*` controls pass. The hosted `perf-gate` job is not claimed, because the named
rows did not flip and no hosted gate is due for a reverted change. No DMG digest and no perf
control regressed; the park reason is the no-flip row masks above.

## External CGB PPU suites not run in Phase 11

Phase 11 did not run two external CGB PPU suites. Phase 14 later ran the six admitted AGE cases
against their independent pinned images; those software-model observations do not contribute to
the Phase 11 colour claim. No Mealybug file is stored in the repository (rights gate G1; D-09,
D-20).

- **AGE `m3-bg-lcdc` and `m3-bg-scx`** at `c-sp/age-test-roms` commit `1f5bc10e` are mode-3
  pixel-timing tests, each in the `cgbBCE`, `ds-cgbBCE` and `nocgb-ncmBCE` variants. This core
  produced six exact `expected-failure` image comparisons on the CGB-E software model. Each record
  preserves its source, ROM, reference, model, mode, speed, mismatch count, and SHA-256 signature;
  the author expectation remains pass. AGE has no CGB colour, attribute or priority ROM at this
  pin, so these are not Phase 11 evidence (D-20).
- **Mealybug Tearoom Tests `ppu/m3_*`** at `mattcurrie/mealybug-tearoom-tests` commit `70e88fb9`
  are `unsupported-model`: the upstream expected images were captured on CGB-C and CGB-D
  steppings only, and the project profile is CGB-CPU-E, for which upstream has no expectation.

`tests/external/cgb-ppu-dispositions.json` is the record; `cgb_external_dispositions` compares it
with the table below and with the tracked file list, and `cgb_external_dispositions_mutated`
proves that a changed reason is caught.

<!-- cgb-external-dispositions-begin -->
| suite | case | disposition | reason |
| --- | --- | --- | --- |
| age | m3-bg-lcdc-cgbBCE | expected-failure | expected-failure:cgb-e-mode3-reference-mismatch |
| age | m3-bg-lcdc-ds-cgbBCE | expected-failure | expected-failure:cgb-e-mode3-reference-mismatch |
| age | m3-bg-lcdc-nocgb-ncmBCE | expected-failure | expected-failure:cgb-e-mode3-reference-mismatch |
| age | m3-bg-scx-cgbBCE | expected-failure | expected-failure:cgb-e-mode3-reference-mismatch |
| age | m3-bg-scx-ds-cgbBCE | expected-failure | expected-failure:cgb-e-mode3-reference-mismatch |
| age | m3-bg-scx-nocgb-ncmBCE | expected-failure | expected-failure:cgb-e-mode3-reference-mismatch |
| mealybug | m3_bgp_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_bgp_change_sprites | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_bg_en_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_bg_en_change2 | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_bg_map_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_bg_map_change2 | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_obj_en_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_obj_en_change_variant | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_obj_size_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_obj_size_change_scx | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_tile_sel_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_tile_sel_change2 | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_tile_sel_win_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_tile_sel_win_change2 | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_win_en_change_multiple | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_win_en_change_multiple_wx | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_win_map_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_lcdc_win_map_change2 | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_obp0_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_scx_high_5_bits | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_scx_high_5_bits_change2 | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_scx_low_3_bits | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_scy_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_scy_change2 | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_window_timing | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_window_timing_wx_0 | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_wx_4_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_wx_4_change_sprites | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_wx_5_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
| mealybug | m3_wx_6_change | unsupported-model | upstream expected images cover CGB-C/D steppings only; no CGB-E expectation |
<!-- cgb-external-dispositions-end -->

## Optional acid2 local runs

`cgb-acid2` v1.1 and `dmg-acid2` v1.0 (both MIT licensed, by Matt Currie) are not vendored and never
run in required CI: rights gate G1 (the mgblib font in the images) is open (D-24). They can be run
locally against the upstream release files, whose SHA-256 values are pinned in
`tests/acid2/manifest.json` together with the profile and the comparison rule:

```
python3 -I tests/scripts/run-acid2-local.py --rom cgb-acid2.gbc --reference reference.png \
  --runner build/gabbaboy-runner --rom-kind cgb-acid2
```

The script refuses (exit 2, `acid2 refused`) any ROM or reference PNG that is not the pinned file,
runs the ROM on the manifest's model to its `ld b,b` through `gabbaboy-runner --failure-dir`, and
compares the frame pixel by pixel (`acid2 result=match`, or `acid2 result=differs pixels=N` with exit
1). `cgb-acid2` runs on the CGB profile with the `(c << 3) | (c >> 2)` expansion, `dmg-acid2` on
DMG-CPU-B with the greyscale shade map. A local match is a differential check against the upstream
reference image, not hardware evidence. Required CI runs `cgb_acid2_local_selftest` (synthetic PNG,
PPM, one-pixel mismatch and fake ROM) and `cgb_acid2_local_refuses_unpinned` only.

## Half-dot timeline (D-070)

The `uint64_t` half-dot master timeline is the single clock for normal and double speed, and
`GBB_MASTER_HALF_DOTS_PER_SECOND` is 2^23. A CPU T-cycle is `GBB_HALF_DOTS_PER_T_NORMAL` (2) half-dots at normal speed and `GBB_HALF_DOTS_PER_T_DOUBLE` (1) at double speed, and an M-cycle is `GBB_T_PER_M` (4) T-cycles, so 8 or 4 half-dots. A PPU dot is always `GBB_HALF_DOTS_PER_DOT` (2) half-dots, and a frame is `GBB_DOTS_PER_LINE` times `GBB_LINES_PER_FRAME` dots, 140448 half-dots. The APU, HDMA and RTC are constant in master time; the RTC stays at 2^23 half-dots per second and never reads `double_speed`. Only CPU-side devices (timer and DIV, serial, the OAM DMA byte period `GBB_DMA_BYTE_PERIOD_HALF_DOTS`, TIMA reload, instruction cost, bus offsets, and interrupt/HALT literals) scale through `cpu_ticks(t) = t >> double_speed`. PPU dots, APU channel time and RTC stay in master half-dots; the APU frame-sequencer tap is DIV bit 12 at normal speed and bit 13 at double speed, keeping its master-time rate unchanged. Timer and serial countdowns retain their remaining CPU ticks across a switch. STOP resets DIV and divider phase at retire through shared `divider_reset`, before the speed bit flips and before the destination-speed stall is loaded, so the APU edge uses the pre-switch tap. The stall is counted at the destination speed.

Rejected alternatives remain a quarter-dot unit and a speed multiplier on the master clock (V2-03). SameBoy uses the same 8 MHz-unit model (differential oracle, not hardware). The APU tap and DIV reset order follow the implemented CGB switch path; no CGB-E one-M-cycle quirk is claimed as modelled behavior.

## Sources

The numbers are the `src` ids in the table and in `post_boot_source` in the code.

1. Pan Docs, Power Up Sequence (documentation, not hardware evidence).
2. v0.1 DMG-CPU-B policy, DECISIONS D-025 (project choice).
3. Cartridge header byte `$14D` (header-derived).
4. Mooneye `boot_regs-cgb` at 31510e12 (hardware test, compatibility mode CPU registers).
5. Mooneye `boot_hwio-C` at 31510e12 (hardware test, compatibility mode I/O registers).
6. Mooneye `boot_div-cgbABCDE` at 31510e12 (hardware test, applicability CGB A-E).
7. SameBoy `Core/memory.c` at c71f110e (differential oracle, not hardware).
8. CGB-profile policy, phase 10 D-06 and D-07 (project choice).
