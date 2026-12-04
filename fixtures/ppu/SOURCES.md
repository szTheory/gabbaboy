# PPU fixture source qualification

## Decision

The original nine-case source gate refused all candidates at 0/9; that remains historical evidence, not an admission result. Under D-297, the active v0.5 external set is exactly the four pinned Mooneye timing ROMs. Their source, rights, model-family, builder, and repeated-output records support bounded software execution; exact output digests are recorded below. The manifest admits all four for the bounded software run. The one-shot baseline exercised all four and recorded two timeouts and two source-signature failures; none passed. This is an honest non-pass software observation, not a renderer qualification or hardware result. The five Mealybug cases remain explicitly excluded because selected image/font rights and the DMG-CPU-B image mapping are unresolved. No Mealybug ROM or image is included in the active denominator.

## Pinned repositories

- Mealybug Tearoom Tests commit `70e88fb90b59d19dfbb9c3ac36c64105202bb1f4`, tree `a512db5fa7e09abb34046e754e989dfb928aec0e`.
- Its declared `mgblib` gitlink is commit `1d9045a4b4cbd1ec5223e672a1cef965e9fcd194`, tree `5fb9e987459249a57b578c2a47d7439cbca82b07`; its pinned LICENSE is MIT. The five selected roots call only `inc/utils.asm` helpers. No selected source includes a file from `mgblib`; the Makefile nevertheless adds it as an include search directory.
- Mooneye Test Suite commit `31510e12eea6286d36eea060a6adde755e1067aa`, tree `2b8c52424a49a2a7466cf631fd8992c53d0de2fa`.

These pins identify the reviewed source bytes. They do not imply that every source, artwork asset, output, or execution profile is qualified.

## Original nine-case source mapping (historical audit)

| ID | Pinned source | Mealybug expected image, when applicable |
|---|---|---|
| `mealybug:m3_bgp_change` | `src/ppu/m3_bgp_change.asm` | `expected/DMG-blob/m3_bgp_change.png` |
| `mealybug:m3_scx_low_3_bits` | `src/ppu/m3_scx_low_3_bits.asm` | `expected/DMG-blob/m3_scx_low_3_bits.png` |
| `mealybug:m3_lcdc_tile_sel_change` | `src/ppu/m3_lcdc_tile_sel_change.asm` | `expected/DMG-blob/m3_lcdc_tile_sel_change.png` |
| `mealybug:m3_window_timing_wx_0` | `src/ppu/m3_window_timing_wx_0.asm` | `expected/DMG-blob/m3_window_timing_wx_0.png` |
| `mealybug:m3_lcdc_obj_size_change_scx` | `src/ppu/m3_lcdc_obj_size_change_scx.asm` | `expected/DMG-blob/m3_lcdc_obj_size_change_scx.png` |
| `mooneye:acceptance/ppu/intr_2_mode3_timing.s` | `acceptance/ppu/intr_2_mode3_timing.s` | — |
| `mooneye:acceptance/ppu/intr_2_mode0_timing.s` | `acceptance/ppu/intr_2_mode0_timing.s` | — |
| `mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s` | `acceptance/ppu/hblank_ly_scx_timing-GS.s` | — |
| `mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s` | `acceptance/ppu/intr_2_mode0_timing_sprites.s` | — |

## D-297 active source set

Only the four Mooneye rows in the historical mapping above are required for v0.5. Their exact helper closure, rights/model evidence, candidate execution limits, and reproduced ROM digests are recorded below. The manifest marks these exact payloads eligible for bounded software execution; eligibility means the inputs and protocol qualify for a run, not that the renderer passes.

| Active ID | Source revision | Model evidence | Current status |
|---|---|---|---|
| `mooneye:acceptance/ppu/intr_2_mode3_timing.s` | `31510e12eea6286d36eea060a6adde755e1067aa` | Author-attested suite DMG-CPU-B applicability | Payload qualified; bounded run timed out |
| `mooneye:acceptance/ppu/intr_2_mode0_timing.s` | `31510e12eea6286d36eea060a6adde755e1067aa` | Author-attested suite DMG-CPU-B applicability | Payload qualified; bounded run timed out |
| `mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s` | `31510e12eea6286d36eea060a6adde755e1067aa` | Author-attested DMG-family result; suite includes DMG-CPU-B | Payload qualified; bounded run failed assertions |
| `mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s` | `31510e12eea6286d36eea060a6adde755e1067aa` | Author-attested suite DMG-CPU-B applicability | Payload qualified; bounded run failed assertions |

The five Mealybug rows above are historical candidates and out of the active denominator. Their exact IDs and current rights/model refusal reasons remain in `fixtures/ppu/history/phase25-original-nine-case-manifest.json`.

## Mealybug source, rights, and model review

### `SOURCES.md#mealybug-source-license`

Each selected assembly root and `inc/utils.asm` carries the project's MIT notice. The pinned repository LICENSE is MIT. The roots include `inc/hardware.inc` and `inc/utils.asm`; `inc/utils.asm` includes `inc/old_skool_outline_thick.asm`. No other source file is included by these selected roots. The file `inc/old_skool_outline_thick.asm` identifies the artwork filename and 256-by-32 pixel dimensions, but has no author, source location, or license notice. The project research record also has no source-specific grant. The font bytes are embedded in this assembly file and are not redistributed separately. The repository-level MIT file does not establish an affirmative grant for this separately sourced artwork. This leaves source closure rights unresolved for all five Mealybug cases.

The exact Mealybug source closure is listed below. `SOURCES.md#mealybug-source-license` is the notice reference for source files; the font entry binds to `SOURCES.md#mealybug-font-rights`.

### `SOURCES.md#mealybug-font-rights`

The `old_skool_outline_thick` asset's author, original source, and redistribution license remain unknown. The plan expressly does not permit a font substitution for Mealybug. No font or ROM bytes were copied into this repository.

### `SOURCES.md#mealybug-image-provenance`

The pinned README calls these screenshots expected results for a DMG, names their directory `expected/DMG-blob`, and says the screenshots came from the author's emulator, which the author believes correct. It instructs capture at the `LD B,B` software breakpoint and compares images by pixel difference. Neither `DMG-blob` nor the README maps these outputs to DMG-CPU-B. The exact five selected image paths and immutable sizes/digests are recorded in the asset table below. The pinned README and root LICENSE provide no separate image-specific grant or image provenance statement. These references therefore remain unqualified payload inputs.

### `SOURCES.md#mealybug-builder`

The pinned README requires RGBDS but gives no version or source revision. The pinned Makefile invokes `rgbasm -i mgblib/ -M <depfile> -o <object> <source>`, then `rgblink -n <sym> -m <map> -o <rom> <object>`, then `rgbfix -v -p 255 <rom>`. The include search path refers to the pinned `mgblib` gitlink above, although no selected source includes its files. No exact RGBDS source, version, archive, flags-by-version, or selected output digest has been established.

### `SOURCES.md#mealybug-protocol`

Each selected ROM starts at `$0100`, jumps to `$0150`, and initializes registers, OAM, and PPU state in its main routine. The shared setup waits for LY `$90` before disabling LCDC. The expected image capture point is the source `LD B,B` breakpoint after the vblank handler has counted ten frames. The README describes DMG palette values `00`, `55`, `AA`, `FF` and a pixel-difference comparison, but it does not define a bounded emulator capture process or a CPU-B-specific result. The source waits and interrupt loops have no watchdog. A bootless initial PPU state and finite maximum half-dot and wall-clock budgets are not established.

## Mooneye source, rights, and model review

### `SOURCES.md#mooneye-source-license`

The pinned suite LICENSE and selected test/helper source headers grant MIT terms. Each selected root includes `common.s`; `common.s` includes `hardware.s`, `macros.s`, and the listed common library helpers. The sprite-timing root additionally calls `print_load_font` before enabling the PPU. The original `common/font.bin` is 2,032 bytes with SHA-256 `29f4022ac990575e2300ac5035ec66f57f40d3b54ca043905d0f113f91e87549`. Its source comment attributes an 8x8 ASCII bitmap font to Darkrose and links OpenGameArt, but the pinned tree has no font source or font-specific redistribution license. Those original bytes are not used by the reviewed replacement recipe and are not copied into this repository.

### `SOURCES.md#mooneye-font-replacement`

The project-owned generator is `fixtures/mooneye/font-source.c` (873 bytes, SHA-256 `5e5b21a1ff66f226e0e3d3ea1630ad4e2d16edbc9fcbb76b70a26b44c2271f52`). Compile it as C17 with `cc -std=c17 -O2`, then run it to emit `common/font.bin`. It writes exactly 2,032 zero bytes (SHA-256 `23ba65cb93433b65e7ddcae5f8a7dd2ca232491793848644e625875c6dd6ae43`), preserving the include length and ROM layout without glyph data. The adjacent PPU notice is `fixtures/ppu/NOTICES.txt`, whose exact bytes are pinned by the manifest. The sprite case loads the include, but its assertions inspect LY, STAT, SCX, sprite configuration, interrupt timing, and the common register signature; none compares font pixels. The generated bytes satisfy the include/layout requirement without supplying an image oracle.

### `SOURCES.md#mooneye-notices`

`fixtures/ppu/NOTICES.txt` contains the pinned Mooneye MIT notice and the project-generated zero-font notice above; its 1,862 bytes have SHA-256 `6e8bd303287a95d6dc992533fe3263345fdd07939cfd36e33c991cfc2e55dd0b`. WLA-DX is used only for explicit reproduction; it is not linked into or distributed with fixture ROMs.

`fixtures/ppu/LICENSE.txt` is an exact copy of the pinned Mooneye suite `LICENSE` at revision `31510e12eea6286d36eea060a6adde755e1067aa`. It is 1,096 bytes with SHA-256 `8a9a9fe1603b7566d56978c89a6442ae1db2dd96042fb94c20b9647c47afae88`. This per-directory copy satisfies the repository fixture-notice inventory; `NOTICES.txt` continues to record the specific derivative and generated-font notices.

The exact per-case source closure is listed below. Code entries use `SOURCES.md#mooneye-source-license`; the project generator and zero-filled include use `SOURCES.md#mooneye-font-replacement`.

### `SOURCES.md#mooneye-model`

The pinned README states: all test ROMs are manually run with these devices. Its primary hardware table names a Game Boy with SoC `DMG-CPU B` and identifies unit `G10888299`. Each of the four selected source headers declares a passing `DMG` result. Together these statements support the four Mooneye cases on DMG-CPU-B. They do not identify the result of each test on that unit independently, so the source remains an author-attested suite claim rather than a per-case machine log. The exact manifest claim is: `Mooneye source headers report DMG pass; the README names a DMG-CPU-B test unit, not an individual per-case hardware log.`

### `SOURCES.md#mooneye-builder`

The reproduction tool is WLA-DX commit `91c52b1f4ef3cc8ba3c0638f7536539579af6a9f`, tree `8495d61b96847950e65b1809bf9c7daaccdbd20b`, and source archive SHA-256 `24a95d77a79feeb70d1de87d66749c006e37337308ce9c00e44efac4c46ab976`. The recorded executables are `wla-gb 10.7` and `wlalink 5.22`. Assemble each root with `wla-gb -I <suite>/common -o <object> <source>`, then link with `wlalink -nS -d -S <link-file> <rom>`; `-nS` preserves source section order. No source patch is applied. The CPU/timer `headless-report.patch` is not applicable because it removes PPU helpers needed by these roots. WLA-DX is licensed GPL-2.0-or-later as a build tool; it is not linked into or distributed with fixture ROMs.

The exact manifest tool record uses version `wla-gb 10.7; wlalink 5.22` and command `wla-gb -I <suite>/common -o <object> <source>; wlalink -nS -d -S <link-file> <rom>` with flags `-I <suite>/common`, `-o <object>`, `-nS`, `-d`, and `-S`; its source archive digest is the SHA-256 above.

### `SOURCES.md#mooneye-protocol-and-budget`

The four roots enter through the cartridge header at `$0100` and jump to `$0150`; they do not install an explicit bootless PPU reset profile. The software protocol starts at `$0100` under GabbaBoy's existing DMG-CPU-B profile, then lets each ROM synchronize to the PPU. Three roots wait for LY 143 and then 144. The sprite root uses `disable_ppu_safe`, which returns if the LCD is off or waits for LY 144 with a 16-bit bounded counter, then initializes screen/font data and enables the LCD. This software profile is not measured hardware power-on behavior. The runner stops at the first `LD B,B` marker, before the report loop, and inspects B,C,D,E,H,L.

The selected source convention reports pass as registers B,C,D,E,H,L = `3,5,8,13,21,34`, and assertion failure as six `0x42` bytes, at `LD B,B`. Any other terminal signature is a failure; a missing marker within a cap is a timeout. The first marker is authoritative; the runner does not infer success from a later frame or serial output. [Pinned sources: [`common/macros.s`](https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/common/macros.s), [`disable_ppu_safe.s`](https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/common/lib/disable_ppu_safe.s), [`quit.s`](https://raw.githubusercontent.com/Gekkio/mooneye-test-suite/31510e12eea6286d36eea060a6adde755e1067aa/common/lib/quit.s).]

The local core defines 140,448 half-dots per DMG frame (`456 * 154 * 2`). Adopt these conservative source-based simulated-time caps: 8 frames / 1,123,584 half-dots for each interrupt case; 80 frames / 11,235,840 half-dots for the SCX/HBlank case; and 400 frames / 56,179,200 half-dots for the sprite case (105 test cases, each with safe LCD disable and two timing rounds). Also cap each parent case run at 60 seconds. These are fixed software-work policies, not measured completion times. A timeout stays a timeout; it does not permit an automatic increase.

The fixed integer manifest limits are 1123584, 1123584, 11235840, and 56179200 half-dots in active inventory order, with a 60-second parent wall limit per case.

Source review itself did not execute assembled ROMs. The replacement recipe built each ROM twice with identical output, recorded below. The bounded software protocol was then exercised once against all four committed payloads: both interrupt cases reached their fixed half-dot caps without a result marker, and the HBlank/SCX and sprite cases reached the source assertion-failure signature. No case passed. This records the current software behavior; it does not establish physical hardware output or renderer correctness. [Local frame constants: `src/core/gabbaboy.c:144-160,355-359`.]

The exact fixed manifest strings are: boot path `GabbaBoy DMG-CPU-B software profile; start at cartridge entry 0x0100; not measured hardware power-on.`; capture protocol `Start at 0x0100, follow the guest's PPU synchronization, and inspect registers at the first LD B,B marker before its report loop.`; result signature `Pass: B,C,D,E,H,L = 3,5,8,13,21,34; fail: B,C,D,E,H,L = six 0x42 bytes.`

## Exact file and asset closure

The per-file tables bind every selected root and transitive input to a byte count, SHA-256, and notice reference. The Mealybug expected images are reference assets, not source includes. The original Mooneye font digest above is source provenance only; the closure uses the separately generated zero-filled asset.

### Pinned provenance and notice documents

| Pinned path | Bytes | SHA-256 | Use |
|---|---:|---|---|
| Mealybug `README.md` | 5582 | `f3623a9aee03b54ed5f1922494e8ba9f093a88a3f9e2b25265b81ceec6dcf75a` | DMG screenshot claims, breakpoint, palette and comparison guidance. |
| Mealybug `LICENSE` | 1068 | `8f9ea251eb9eaa3560be46ce5adb7e190bbc890cff6e5eb532df0ccacefa0fa4` | Repository MIT notice; it does not resolve the embedded font or screenshot provenance. |
| Mealybug `Makefile` | 807 | `1204f472f7db2f4d354d612ed54b85cb43f935ebb85b24f35d751e378c3b42ae` | RGBDS build commands and unpinned tool version. |
| Mealybug `.gitmodules` | 80 | `1c11d4b5f72f36500c0e22778d629623717c40fd27ecb5757cdc7d9b6447a52d` | Declared `mgblib` submodule. |
| Pinned `mgblib/LICENSE` | 1068 | `2b5ed6f8abbded3913a08ebe8f4eedb340735efc3b024570244d6efa73418044` | MIT notice for the pinned include-search submodule; selected roots do not include its files. |
| Mooneye `README.markdown` | 11641 | `8873a0a68c843fc4397307d33855b532b69ed6d0f96762bd9e34128fbb81bebd` | Hardware revision context, test device fleet, and pass/fail protocol. |
| Mooneye `LICENSE` | 1068 | `8a9a9fe1603b7566d56978c89a6442ae1db2dd96042fb94c20b9647c47afae88` | Suite MIT notice. |
| Mooneye `Makefile` | 2053 | `58460fece8f818241566428e271e03853bdca61dd5c7b895cfec2672f3ee5bb8` | WLA-DX build conventions. |

### Mealybug selected source closure

| Pinned path | Bytes | SHA-256 | Notice reference |
|---|---:|---|---|
| `inc/hardware.inc` | 16189 | `2c3ad046eaa546331c0f5e3a82e3ea592b247ac562c7a4ad855d0d2816e22bd6` | `SOURCES.md#mealybug-source-license` |
| `inc/old_skool_outline_thick.asm` | 8922 | `3c3a05fd938ab16979af3aad246bc9885ed6d4c076028993ae9e1a290845d357` | `SOURCES.md#mealybug-font-rights` |
| `inc/utils.asm` | 6551 | `66dcc3e05bc14a0f575f2b55b35a91a327e8bc43df33d5c1024eb204c3a368a3` | `SOURCES.md#mealybug-source-license` |
| `src/ppu/m3_bgp_change.asm` | 3414 | `bb2a204824bc89f55d42997593d8bac53e24804ac9ef88d7b20e978ce06cb35e` | `SOURCES.md#mealybug-source-license` |
| `src/ppu/m3_lcdc_obj_size_change_scx.asm` | 3802 | `bbe9f266a6c6a139e63e00a4b6ad84b95fc69470d27bd7af9531006a661f4389` | `SOURCES.md#mealybug-source-license` |
| `src/ppu/m3_lcdc_tile_sel_change.asm` | 3914 | `df3083aca796b6e7e8a7521994992aba6d600c253c1066b267c0d1d23aaa4d49` | `SOURCES.md#mealybug-source-license` |
| `src/ppu/m3_scx_low_3_bits.asm` | 3235 | `a026569ba3c7db126a42a89e8818ee8207d92b5b2ca238b33027a5f685c7d711` | `SOURCES.md#mealybug-source-license` |
| `src/ppu/m3_window_timing_wx_0.asm` | 3538 | `802d3778dc594d21fdf815c4f3374f851f3da99f258072d045b9f03f2c08ae2d` | `SOURCES.md#mealybug-source-license` |

### Mooneye selected source closure

| Pinned or generated path | Bytes | SHA-256 | Notice reference |
|---|---:|---|---|
| `acceptance/ppu/hblank_ly_scx_timing-GS.s` | 3249 | `8cb56a85050955930cb38b7ffb29df370559c425f84390b7cf4eb8b3f2e1664f` | `SOURCES.md#mooneye-source-license` |
| `acceptance/ppu/intr_2_mode0_timing.s` | 2047 | `1de078883f24be4136bc7b572caee36815eea9443d1466370763e16e8ab35750` | `SOURCES.md#mooneye-source-license` |
| `acceptance/ppu/intr_2_mode0_timing_sprites.s` | 8380 | `454d9b3d12a29ab8380388d4b0c67cffd6788d80a1dd47956cc996e0302b7955` | `SOURCES.md#mooneye-source-license` |
| `acceptance/ppu/intr_2_mode3_timing.s` | 2054 | `7a07f9dd6d0d3259f95a9c85ee2997f68139652b22b6c9f075287cf0950b2ab0` | `SOURCES.md#mooneye-source-license` |
| `common/common.s` | 3052 | `fea1406cc70f130c98d71823586679fe377cadbf5e9ed9a9932e60dff9d09936` | `SOURCES.md#mooneye-source-license` |
| `common/font.bin` | 2032 | `23ba65cb93433b65e7ddcae5f8a7dd2ca232491793848644e625875c6dd6ae43` | `SOURCES.md#mooneye-font-replacement` |
| `common/hardware.s` | 3639 | `2a44117cc35869c349b065a305d509f54c0cdec56c7a97fb5bfd92f6744b4060` | `SOURCES.md#mooneye-source-license` |
| `common/lib/check_asserts_cb.s` | 4537 | `f0549bfce170689efa78949023a4d0c46e67ce4ef762405ad376cd70113ddbf3` | `SOURCES.md#mooneye-source-license` |
| `common/lib/clear_oam.s` | 1322 | `269587a7f124d970ba810dce7307f6bfca6d63e724a5ca53d3e84c515ec6e3da` | `SOURCES.md#mooneye-source-license` |
| `common/lib/clear_vram.s` | 1327 | `07f2a1661e0f32b188b5e6d43523394ba626c7b3bf320976481dd8e46ac00686` | `SOURCES.md#mooneye-source-license` |
| `common/lib/clear_wram.s` | 1327 | `51f839b501d5cab834f1b8205759b19ac0832f62b72c45a2dfe364a6d8bf7b58` | `SOURCES.md#mooneye-source-license` |
| `common/lib/disable_ppu_safe.s` | 1412 | `c90920e4732a44f6567f5ab6c848a81f50d21e6cf55bcb310c182d08136633bd` | `SOURCES.md#mooneye-source-license` |
| `common/lib/is_ppu_broken.s` | 1426 | `8007587cf6afa7601dff9d2ee8086308cf340a8bd369cafc7a814f847176e1c2` | `SOURCES.md#mooneye-source-license` |
| `common/lib/is_serial_broken.s` | 1454 | `d97a8d537834c84aa386792487d8c6d4ef12c0a4b7b4ab6d8e5225b5808cef6c` | `SOURCES.md#mooneye-source-license` |
| `common/lib/memcmp.s` | 1454 | `65266c5cfa251507ed674200b13008f06df0720e361644aa2f205adfff168b00` | `SOURCES.md#mooneye-source-license` |
| `common/lib/memcpy.s` | 1401 | `21da8a0abefbc65c596ef0a6ae93a7bcefeb1dde7b6a2af0da1b4ed18986aa6f` | `SOURCES.md#mooneye-source-license` |
| `common/lib/memset.s` | 1406 | `10cfe43bf020e0f8a49f38a277e275c80de42a7306f6f4d671c0e2e60b97b7fb` | `SOURCES.md#mooneye-source-license` |
| `common/lib/print_bin1.s` | 1393 | `450bd47325b42c72fbade5d9b51a063bd34eb8222bd3dd76930138966e39a8ad` | `SOURCES.md#mooneye-source-license` |
| `common/lib/print_bin4.s` | 1438 | `05560d975006b3dde544f1f7ed8d3485445494d16b371cdb434b121725ca3c13` | `SOURCES.md#mooneye-source-license` |
| `common/lib/print_bin8.s` | 1380 | `1dad63a67b05a7d2f5eaa30fb39c8d38e52e2f2ff4534cbac184480bc938343a` | `SOURCES.md#mooneye-source-license` |
| `common/lib/print_hex4.s` | 1387 | `14280b89af30a22a8fd13ba22ce7c4a01bbdab93bcbcc983599a2ea119f0eacd` | `SOURCES.md#mooneye-source-license` |
| `common/lib/print_hex8.s` | 1380 | `f194959baca2e5f80fa7217889d3a25aafa042d3606cf164b1d2a75363e45eb6` | `SOURCES.md#mooneye-source-license` |
| `common/lib/print_inline_string.s` | 1374 | `cf5a964f379ee49921e8e507e6565c8f741e6636a37f3278ef3979d9a71ad758` | `SOURCES.md#mooneye-source-license` |
| `common/lib/print_load_font.s` | 1355 | `46dbb94510d4a5519b535ecf8fde66fa6a467f18079ecdd74984130ea1937c89` | `SOURCES.md#mooneye-source-license` |
| `common/lib/print_newline.s` | 1394 | `47681bb57746e39571f053f9e99c02e230169accce4410a569688c6db39e816a` | `SOURCES.md#mooneye-source-license` |
| `common/lib/print_reg_dump.s` | 1712 | `208e0aeca5c99e2067aa1ba2c8e39c30c949cfd7ff832251dd57e3cd6171310f` | `SOURCES.md#mooneye-source-license` |
| `common/lib/print_string.s` | 1531 | `44f894e330594b92cb95750bcedba51d58fb06de66fcfa84a59c44c9486948e2` | `SOURCES.md#mooneye-source-license` |
| `common/lib/quit.s` | 2880 | `efc278fd0f3a42a83aba1a3d41d84272228ae2a2bf41ec42cbf9c9f75c8ddbc4` | `SOURCES.md#mooneye-source-license` |
| `common/lib/quit_dump_mem.s` | 1910 | `ba1175d5cc73e6b80ba4756522947bea78b8509dc0c7df4b2ba73acf82558fb5` | `SOURCES.md#mooneye-source-license` |
| `common/lib/reset_screen.s` | 1510 | `ed07f9b1d16b0c262092fbcf749d9db4a14280ba64df75226c434a554b6edfe0` | `SOURCES.md#mooneye-source-license` |
| `common/lib/serial_send_byte.s` | 1564 | `172ddaca547ca8d394f56f13e0611aa9788ba73bb69c72233e2dc925f1f52884` | `SOURCES.md#mooneye-source-license` |
| `common/lib/wait_ly_with_timeout.s` | 1543 | `774057eb2bbe271fd76b475584602297601828bbef2a559f2357c4a898b0e59f` | `SOURCES.md#mooneye-source-license` |
| `common/macros.s` | 3320 | `169c89937f2c71130bf1bb50e1f5f6fb5edac873c801f9494556bbc3878a1991` | `SOURCES.md#mooneye-source-license` |
| `fixtures/mooneye/font-source.c` | 873 | `5e5b21a1ff66f226e0e3d3ea1630ad4e2d16edbc9fcbb76b70a26b44c2271f52` | `SOURCES.md#mooneye-font-replacement` |

### Mealybug expected image reference assets

| Pinned image path | Bytes | SHA-256 | Status |
|---|---:|---|---|
| `expected/DMG-blob/m3_bgp_change.png` | 404 | `c46133683a51f6eed3c79deb99cb0aa516f147918276c73f335c2b7d5d821f98` | Ineligible; image-specific rights and CPU-B mapping unresolved. |
| `expected/DMG-blob/m3_scx_low_3_bits.png` | 328 | `a05cd516b63ee547f6a8fa373bdecf46308baa5806be7f55f3eba207c3c03d21` | Ineligible; image-specific rights and CPU-B mapping unresolved. |
| `expected/DMG-blob/m3_lcdc_tile_sel_change.png` | 506 | `89a93cff7409b0b884a4549c4eceb2b246a68e10e0f70a3429842001b9577dd9` | Ineligible; image-specific rights and CPU-B mapping unresolved. |
| `expected/DMG-blob/m3_window_timing_wx_0.png` | 307 | `12d9d8d6124ec45524b8d0e5b5745c5f5481feea9080d557c9a182132538c869` | Ineligible; image-specific rights and CPU-B mapping unresolved. |
| `expected/DMG-blob/m3_lcdc_obj_size_change_scx.png` | 421 | `a32dcd889e89623fc6225f1044043bddec22be533626517ad0d2cb2f3447f11a` | Ineligible; image-specific rights and CPU-B mapping unresolved. |

### Source-only artwork identity, excluded from build closure

| Pinned path | Bytes | SHA-256 | Notice status |
|---|---:|---|---|
| `common/font.bin` (upstream original; excluded) | 2032 | `29f4022ac990575e2300ac5035ec66f57f40d3b54ca043905d0f113f91e87549` | No font-specific grant; replaced by the project-authored zero asset. |

## Qualification blockers

All five Mealybug cases remain ineligible because the screenshot label does not identify DMG-CPU-B, embedded font and screenshot redistribution evidence is unresolved, RGBDS is not version-pinned, bootless PPU initialization is not established, and no finite runtime budgets or output digests exist.

All four Mooneye payloads have repeat-build evidence and recorded output digests. The bounded runner executed each once at its fixed half-dot and wall-clock limits. Its exact report is preserved in the Phase 25 evidence: the two interrupt cases timed out before a result marker and the HBlank/SCX and sprite cases returned the source failure signature. These outcomes remain failures/timeouts; they are not renderer passes. The manifest's eligible status means the inputs and software protocol were qualified for this bounded run. The Mooneye model, source-license, and zero-font replacement facts above are affirmative source-stage evidence.

Keep all nine identities represented, with the five Mealybug cases excluded. The four-case baseline is a complete software observation but does not claim physical-hardware behavior or make the implementation pass the PPU timing cases.

## Per-case source evidence

### `SOURCES.md#mealybug-m3-bgp-change`

The pinned root is `src/ppu/m3_bgp_change.asm`; its expected reference is `expected/DMG-blob/m3_bgp_change.png`. It tests BGP changes during mode 3. The root and transitive files are hash-bound in the Mealybug closure table. CPU-B image mapping and font/image rights remain unresolved.

### `SOURCES.md#mealybug-m3-scx-low-3-bits`

The pinned root is `src/ppu/m3_scx_low_3_bits.asm`; its expected reference is `expected/DMG-blob/m3_scx_low_3_bits.png`. It tests the mode-3 effect of SCX low bits. The root and transitive files are hash-bound in the Mealybug closure table. CPU-B image mapping and font/image rights remain unresolved.

### `SOURCES.md#mealybug-m3-lcdc-tile-sel-change`

The pinned root is `src/ppu/m3_lcdc_tile_sel_change.asm`; its expected reference is `expected/DMG-blob/m3_lcdc_tile_sel_change.png`. It changes LCDC tile selection during mode 3 with sprites. The root and transitive files are hash-bound in the Mealybug closure table. CPU-B image mapping and font/image rights remain unresolved.

### `SOURCES.md#mealybug-m3-window-timing-wx-0`

The pinned root is `src/ppu/m3_window_timing_wx_0.asm`; its expected reference is `expected/DMG-blob/m3_window_timing_wx_0.png`. It measures window timing with WX set to zero. The root and transitive files are hash-bound in the Mealybug closure table. CPU-B image mapping and font/image rights remain unresolved.

### `SOURCES.md#mealybug-m3-lcdc-obj-size-change-scx`

The pinned root is `src/ppu/m3_lcdc_obj_size_change_scx.asm`; its expected reference is `expected/DMG-blob/m3_lcdc_obj_size_change_scx.png`. It changes object size during mode 3 while varying SCX. The root and transitive files are hash-bound in the Mealybug closure table. CPU-B image mapping and font/image rights remain unresolved.

### `SOURCES.md#mooneye-intr-2-mode3-timing`

The pinned root is `acceptance/ppu/intr_2_mode3_timing.s`. It measures the interval from a mode-2 STAT interrupt to mode 3 without sprites, scroll, or window and checks D/E against `1`/`2`. Its header reports DMG pass and its closure is hash-bound in the Mooneye table.

### `SOURCES.md#mooneye-intr-2-mode0-timing`

The pinned root is `acceptance/ppu/intr_2_mode0_timing.s`. It measures the interval from a mode-2 STAT interrupt to mode 0 without sprites, scroll, or window and checks D/E against `1`/`2`. Its header reports DMG pass and its closure is hash-bound in the Mooneye table.

### `SOURCES.md#mooneye-hblank-ly-scx-timing-gs`

The pinned root is `acceptance/ppu/hblank_ly_scx_timing-GS.s`. It checks how SCX changes the interval from the mode-0 interrupt to the LY increment; its header reports pass on DMG, MGB, SGB, and SGB2. Its closure is hash-bound in the Mooneye table.

### `SOURCES.md#mooneye-intr-2-mode0-timing-sprites`

The pinned root is `acceptance/ppu/intr_2_mode0_timing_sprites.s`. It tests mode-2-to-mode-0 interrupt timing across sprite counts and positions, reports DMG pass, and loads the font before enabling the PPU. Its closure is hash-bound in the Mooneye table.

## Phase 25 repeat-build record

The dedicated reproduction script has SHA-256 `25622eefc9f4396dfd7cd18834549f3c3c9e96d684f88285301270180a3ed0b6`. The suite source is Mooneye commit `31510e12eea6286d36eea060a6adde755e1067aa` (tree `2b8c52424a49a2a7466cf631fd8992c53d0de2fa`); the builder is WLA-DX commit `91c52b1f4ef3cc8ba3c0638f7536539579af6a9f` (tree `8495d61b96847950e65b1809bf9c7daaccdbd20b`, Git archive SHA-256 `24a95d77a79feeb70d1de87d66749c006e37337308ce9c00e44efac4c46ab976`). WLA-DX is built from that source with CMake Release and `-j4`; no source patch is applied. The recorded versions are `wla-gb 10.7; wlalink 5.22`.

The script checks every selected root/helper closure byte against the manifest before assembly. It extracts only the four selected roots and their listed helpers from the pinned Mooneye Git objects; it does not extract the upstream font. It compiles `fixtures/mooneye/font-source.c` with `cc -std=c17 -O2` and generates exactly 2,032 zero bytes for `common/font.bin`, preserving the include length and ROM layout without glyph data.

Each ROM is assembled with `wla-gb -I <suite>/common -o <object> <source>` and linked with `wlalink -nS -d -S <link-file> <rom>`. Two fresh output directories produced byte-identical ROMs for all four cases. The recipe checks the SHA-256 and size again during `--compare`; it performs no ordinary-input edits in that mode.

| Active ID | Checked-in ROM | Bytes | SHA-256 |
|---|---|---:|---|
| `mooneye:acceptance/ppu/intr_2_mode3_timing.s` | `fixtures/ppu/payloads/mooneye/intr_2_mode3_timing.gb` | 32768 | `96316917ff2748d846ff24df9b55e48d6573ea73affb958be1a02718e7203b2f` |
| `mooneye:acceptance/ppu/intr_2_mode0_timing.s` | `fixtures/ppu/payloads/mooneye/intr_2_mode0_timing.gb` | 32768 | `27862dc44bb0c5f1d2b9eef1a767bc809d48ebaf78d14ef36c3ec933ff04436c` |
| `mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s` | `fixtures/ppu/payloads/mooneye/hblank_ly_scx_timing-GS.gb` | 32768 | `b92ad3524a35cf1e139f8e2b08e1a667c26f3185fccb7f441e3005c8cf3a61c7` |
| `mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s` | `fixtures/ppu/payloads/mooneye/intr_2_mode0_timing_sprites.gb` | 32768 | `9699a5bf4d54708ce36a97bf07954421ad35ca50f8f3d7b0da52bdfeedc03a26` |
