# PPU fixture source qualification

The fixed Phase 25 inventory contains five Mealybug image cases and four Mooneye PPU timing cases. No ROM, screenshot, font, or other upstream payload is admitted by this record.

## Pinned repositories

- Mealybug Tearoom Tests commit `70e88fb90b59d19dfbb9c3ac36c64105202bb1f4`, tree `a512db5fa7e09abb34046e754e989dfb928aec0e`.
- Mooneye Test Suite commit `31510e12eea6286d36eea060a6adde755e1067aa`, tree `2b8c52424a49a2a7466cf631fd8992c53d0de2fa`.

The pins retain candidate identity only. They do not establish source closure, rights, exact revision applicability, toolchain, ROM bytes, or fixture eligibility.

## Fixed source mapping and open evidence

| ID | Upstream source | Current status |
|---|---|---|
| `mealybug:m3_bgp_change` | `src/ppu/m3_bgp_change.asm` | Ineligible pending source closure, notice/rights, DMG-CPU-B model evidence, build/protocol, and payload qualification. |
| `mealybug:m3_scx_low_3_bits` | `src/ppu/m3_scx_low_3_bits.asm` | Ineligible pending source closure, notice/rights, DMG-CPU-B model evidence, build/protocol, and payload qualification. |
| `mealybug:m3_lcdc_tile_sel_change` | `src/ppu/m3_lcdc_tile_sel_change.asm` | Ineligible pending source closure, notice/rights, DMG-CPU-B model evidence, build/protocol, and payload qualification. |
| `mealybug:m3_window_timing_wx_0` | `src/ppu/m3_window_timing_wx_0.asm` | Ineligible pending source closure, notice/rights, DMG-CPU-B model evidence, build/protocol, and payload qualification. |
| `mealybug:m3_lcdc_obj_size_change_scx` | `src/ppu/m3_lcdc_obj_size_change_scx.asm` | Ineligible pending source closure, notice/rights, DMG-CPU-B model evidence, build/protocol, and payload qualification. |
| `mooneye:acceptance/ppu/intr_2_mode3_timing.s` | `acceptance/ppu/intr_2_mode3_timing.s` | Ineligible pending source closure, notice/rights, exact revision applicability, build/protocol, and payload qualification. |
| `mooneye:acceptance/ppu/intr_2_mode0_timing.s` | `acceptance/ppu/intr_2_mode0_timing.s` | Ineligible pending source closure, notice/rights, exact revision applicability, build/protocol, and payload qualification. |
| `mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s` | `acceptance/ppu/hblank_ly_scx_timing-GS.s` | Ineligible pending source closure, notice/rights, exact revision applicability, build/protocol, and payload qualification. |
| `mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s` | `acceptance/ppu/intr_2_mode0_timing_sprites.s` | Ineligible pending source closure, notice/rights, exact revision applicability, common/font closure, build/protocol, and payload qualification. |

## Per-case evidence headings

`manifest.json` binds each identity to the corresponding heading below. Empty closure records and unresolved fields are explicit blockers. The checker accepts source-stage evidence only when every identity, digest, notice, model, recipe, protocol, and finite budget is structurally bound to this committed record. The checker does not decide whether an author's rights grant is legally sufficient.

### Mealybug cases

#### mealybug:m3_bgp_change

No case-specific transitive source/asset closure, affirmative payload rights, or DMG-CPU-B revision mapping is recorded.

#### mealybug:m3_scx_low_3_bits

No case-specific transitive source/asset closure, affirmative payload rights, or DMG-CPU-B revision mapping is recorded.

#### mealybug:m3_lcdc_tile_sel_change

No case-specific transitive source/asset closure, affirmative payload rights, or DMG-CPU-B revision mapping is recorded.

#### mealybug:m3_window_timing_wx_0

No case-specific transitive source/asset closure, affirmative payload rights, or DMG-CPU-B revision mapping is recorded.

#### mealybug:m3_lcdc_obj_size_change_scx

No case-specific transitive source/asset closure, affirmative payload rights, or DMG-CPU-B revision mapping is recorded.

### Mooneye cases

#### mooneye:acceptance/ppu/intr_2_mode3_timing.s

No case-specific transitive source/asset closure, affirmative payload rights, or exact DMG-CPU-B revision claim is recorded.

#### mooneye:acceptance/ppu/intr_2_mode0_timing.s

No case-specific transitive source/asset closure, affirmative payload rights, or exact DMG-CPU-B revision claim is recorded.

#### mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s

No case-specific transitive source/asset closure, affirmative payload rights, or exact DMG-CPU-B revision claim is recorded.

#### mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s

No case-specific transitive source/asset closure, affirmative payload rights, or exact DMG-CPU-B revision claim is recorded; the common/font helper path remains unaudited for this PPU use.

## Rights and model limits

The Mealybug `DMG-blob` image label does not itself name the DMG-CPU-B revision. The `old_skool_outline_thick` font is reported in prior project research as lacking author/source/license information; no font or ROM containing it is included here. Mooneye's `DMG` family labels do not by themselves claim a DMG-CPU-B-only observation. Root repository licenses are not treated as proof of rights for separate images or embedded fonts.

## Build, capture, and budget

No selected PPU ROM has an admitted pinned build recipe or output digest in this file. Boot path, capture/breakpoint interpretation, and source-derived finite emulated budgets remain unqualified. Reproduction and payload admission are deferred until every source-stage prerequisite is affirmatively closed.
