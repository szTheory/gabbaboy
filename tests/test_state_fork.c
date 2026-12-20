/* White-box fork tests over the public save/load calls. The included core is
 * used only to poison a receiving instance and record the actual serialized
 * field values at a public save boundary. */
#ifndef GBB_CORE_SOURCE_PATH
#define GBB_CORE_SOURCE_PATH "../src/core/gabbaboy.c"
#endif
#ifdef GBB_STATE_FORK_MUTANT
const char *state_fork_mutant_field;
#endif
#include GBB_CORE_SOURCE_PATH

#ifdef GBB_STATE_FORK_MUTANT
int state_fork_mutant_armed;
size_t state_fork_mutant_assignment_skips;
#endif

#include <stdio.h>
#include <stdlib.h>

#define FRAME_PIXELS (GBB_FRAME_WIDTH * GBB_FRAME_HEIGHT)
#define FORK_AUDIO_CAPACITY 2048u
#define GENERATED_APU_ROM_SIZE 0x8000u
#define GENERATED_APU_ROM_PATH "@generated/apu_fields"
#define GENERATED_BUS_ROM_SIZE 0x8000u
#define GENERATED_MBC1_ROM_SIZE 0x200000u
#define GENERATED_MBC3_ROM_SIZE 0x8000u
#define FORK_STATE_HEADER_BYTES 64u

static void set_palette(gbb_compat_palette *palette, uint16_t seed) {
    memset(palette, 0, sizeof(*palette));
    palette->struct_size = GBB_COMPAT_PALETTE_SIZE_V1;
    for (size_t i = 0u; i < 4u; ++i) {
        palette->bg[i] = (uint16_t)((seed + i * 0x31u) & 0x7FFFu);
        palette->obj0[i] = (uint16_t)((seed + 0x100u + i * 0x53u) & 0x7FFFu);
        palette->obj1[i] = (uint16_t)((seed + 0x200u + i * 0x71u) & 0x7FFFu);
    }
}

/* Original bounded field-census program. It powers the APU, triggers a
 * negative pulse sweep, and enables noise and wave channels before looping. */
static void finish_generated_rom(uint8_t *rom, size_t size, uint8_t cgb_flag,
                                 uint8_t cartridge_type, uint8_t rom_size,
                                 uint8_t ram_size, const uint8_t *program,
                                 size_t program_size) {
    memset(rom, 0, size);
    rom[0x100u] = 0xC3u;
    rom[0x101u] = 0x00u;
    rom[0x102u] = 0x02u;
    rom[0x143u] = cgb_flag;
    rom[0x147u] = cartridge_type;
    rom[0x148u] = rom_size;
    rom[0x149u] = ram_size;
    memcpy(rom + 0x200u, program, program_size);
    uint8_t checksum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i)
        checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14Du] = checksum;
}

static void build_generated_apu_rom(uint8_t rom[GENERATED_APU_ROM_SIZE]) {
    static const uint8_t program[] = {
        0x00u,                    /* Put the first synthesis edge off the sample boundary. */
        0x3Eu, 0x80u, 0xE0u, 0x26u, /* NR52: sound on */
        0x3Eu, 0x66u, 0xE0u, 0x24u, /* NR50: non-default output level */
        0x3Eu, 0xFFu, 0xE0u, 0x25u, /* NR51: route all channels */
        0x3Eu, 0x19u, 0xE0u, 0x10u, /* NR10: period 1, negate, shift 1 */
        0x3Eu, 0x80u, 0xE0u, 0x11u, /* NR11: pulse duty */
        0x3Eu, 0xF0u, 0xE0u, 0x12u, /* NR12: nonzero pulse envelope */
        0x3Eu, 0x00u, 0xE0u, 0x13u, /* NR13: pulse frequency low */
        0x3Eu, 0x84u, 0xE0u, 0x14u, /* NR14: trigger at frequency 1024 */
        0x3Eu, 0x01u, 0xE0u, 0x20u, /* NR41: non-default noise length */
        0x3Eu, 0xF0u, 0xE0u, 0x21u, /* NR42: nonzero noise envelope */
        0x3Eu, 0xF7u, 0xE0u, 0x22u, /* NR43: divisor 112, shift 15 */
        0x3Eu, 0xC0u, 0xE0u, 0x23u, /* NR44: length enabled and trigger */
        0x3Eu, 0x43u, 0xE0u, 0x1Bu, /* NR31: non-default wave length register */
        0x3Eu, 0x12u, 0xE0u, 0x30u, /* Wave RAM: packed samples before channel enable */
        0x3Eu, 0x34u, 0xE0u, 0x31u,
        0x3Eu, 0x56u, 0xE0u, 0x32u,
        0x3Eu, 0x78u, 0xE0u, 0x33u,
        0x3Eu, 0x9Au, 0xE0u, 0x34u,
        0x3Eu, 0xBCu, 0xE0u, 0x35u,
        0x3Eu, 0xDEu, 0xE0u, 0x36u,
        0x3Eu, 0xF0u, 0xE0u, 0x37u,
        0x3Eu, 0x0Fu, 0xE0u, 0x38u,
        0x3Eu, 0x1Eu, 0xE0u, 0x39u,
        0x3Eu, 0x2Du, 0xE0u, 0x3Au,
        0x3Eu, 0x3Cu, 0xE0u, 0x3Bu,
        0x3Eu, 0x4Bu, 0xE0u, 0x3Cu,
        0x3Eu, 0x5Au, 0xE0u, 0x3Du,
        0x3Eu, 0x69u, 0xE0u, 0x3Eu,
        0x3Eu, 0x78u, 0xE0u, 0x3Fu,
        0x3Eu, 0x80u, 0xE0u, 0x1Au, /* NR30: wave DAC on */
        0x3Eu, 0x20u, 0xE0u, 0x1Cu, /* NR32: wave output level */
        0x3Eu, 0x34u, 0xE0u, 0x1Du, /* NR33: non-default wave frequency low */
        0x3Eu, 0x87u, 0xE0u, 0x1Eu, /* NR34: trigger wave at frequency 1844 */
        0x18u, 0xFEu               /* JR -2 */
    };
    finish_generated_rom(rom, GENERATED_APU_ROM_SIZE, 0x80u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

static void build_generated_bus_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    static const uint8_t program[] = {
        0x3Eu, 0x81u, 0xE0u, 0x02u, /* (loop) start or restart an internal-clock serial transfer. */
        0x3Eu, 0x55u, 0xE0u, 0x01u, /* Rewrite SB while the transfer is pending. */
        0x18u, 0xF6u                /* Rewrite again before the first edge, so it never completes. */
    };
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x80u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

static void build_generated_mbc1_rom(uint8_t rom[GENERATED_MBC1_ROM_SIZE]) {
    static const uint8_t program[] = {
        0x3Eu, 0x02u, 0xEAu, 0x00u, 0x40u, /* MBC1 upper ROM bank bits. */
        0x3Eu, 0x01u, 0xEAu, 0x00u, 0x60u, /* MBC1 RAM/ROM banking mode. */
        0x18u, 0xFEu
    };
    finish_generated_rom(rom, GENERATED_MBC1_ROM_SIZE, 0x80u, 0x01u,
                         0x06u, 0x00u, program, sizeof(program));
}

static void build_generated_mbc3_rtc_rom(uint8_t rom[GENERATED_MBC3_ROM_SIZE]) {
    static const uint8_t program[] = {
        0x3Eu, 0x0Au, 0xEAu, 0x00u, 0x00u, /* Enable RTC register writes. */
        0x3Eu, 0x08u, 0xEAu, 0x00u, 0x40u, 0x3Eu, 0x3Bu, 0xEAu, 0x00u, 0xA0u,
        0x3Eu, 0x09u, 0xEAu, 0x00u, 0x40u, 0x3Eu, 0x2Du, 0xEAu, 0x00u, 0xA0u,
        0x3Eu, 0x0Au, 0xEAu, 0x00u, 0x40u, 0x3Eu, 0x13u, 0xEAu, 0x00u, 0xA0u,
        0x3Eu, 0x0Bu, 0xEAu, 0x00u, 0x40u, 0x3Eu, 0xAAu, 0xEAu, 0x00u, 0xA0u,
        0x3Eu, 0x0Cu, 0xEAu, 0x00u, 0x40u, 0x3Eu, 0xC1u, 0xEAu, 0x00u, 0xA0u,
        0x3Eu, 0x00u, 0xEAu, 0x00u, 0x60u, /* RTC latch edge: 0. */
        0x3Eu, 0x01u, 0xEAu, 0x00u, 0x60u, /* RTC latch edge: 1. */
        0x18u, 0xFEu
    };
    finish_generated_rom(rom, GENERATED_MBC3_ROM_SIZE, 0x80u, 0x10u,
                         0x00u, 0x02u, program, sizeof(program));
}

static void build_generated_stop_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    static const uint8_t program[] = {0x10u, 0x00u, 0x18u, 0xFEu};
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x80u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

/* LCD off for the whole run, so no PPU frame can ever complete. */
static void build_generated_lcd_off_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    static const uint8_t program[] = {
        0xAFu,                     /* XOR A */
        0xE0u, 0x40u,              /* LDH (LCDC), A: LCD off */
        0x18u, 0xFEu               /* JR -2 */
    };
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x80u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

/* HALT with IE and IF clear, so the CPU stays halted and no frame-complete
 * reason can be returned. */
static void build_generated_halt_idle_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    static const uint8_t program[] = {
        0xAFu,                     /* XOR A */
        0xE0u, 0x0Fu,              /* LDH (IF), A: clear pending flags */
        0x76u,                     /* HALT */
        0x18u, 0xFEu               /* JR -2 (unreachable while halted) */
    };
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x80u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

static void build_generated_key1_switch_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    static const uint8_t program[] = {
        0x3Eu, 0x01u, 0xE0u, 0x4Du, /* Arm CGB speed switch. */
        0x10u, 0x00u,               /* STOP consumes the armed switch. */
        0x18u, 0xFEu
    };
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0xC0u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

static void build_generated_lockup_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    static const uint8_t program[] = {0xD3u}; /* Invalid opcode: stable lockup state. */
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x80u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

static void build_generated_ei_delay_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    static const uint8_t program[] = {0xFBu, 0x00u, 0x18u, 0xFDu};
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x80u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

static void build_generated_halt_bug_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    static const uint8_t program[] = {
        0x3Eu, 0x01u, 0xE0u, 0x0Fu, /* Set VBlank IF. */
        0xE0u, 0xFFu,              /* Enable VBlank IE while IME remains clear. */
        0x76u, 0x00u, 0x18u, 0xFDu /* HALT with pending enabled interrupt. */
    };
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x80u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

static void build_generated_oam_dma_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    static const uint8_t program[] = {
        0x3Eu, 0xC0u, 0xE0u, 0x46u, /* DMA from initialized work RAM. */
        0x18u, 0xFEu
    };
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x80u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

static void build_generated_irq_dma_pending_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    static const uint8_t program[] = {
        0x31u, 0x47u, 0xFFu,        /* IRQ stack first writes to FF46. */
        0x3Eu, 0x01u, 0xE0u, 0xFFu, /* Enable VBlank. */
        0xE0u, 0x0Fu,                /* Request VBlank. */
        0xFBu, 0x00u,                /* Enable IME after the following NOP. */
        0x18u, 0xFEu
    };
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x80u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

static void build_generated_timer_reload_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    static const uint8_t program[] = {
        0x3Eu, 0x00u, 0xE0u, 0x04u, /* Reset DIV. */
        0x3Eu, 0xFFu, 0xE0u, 0x05u, /* Set TIMA one increment before overflow. */
        0x3Eu, 0x05u, 0xE0u, 0x07u, /* Enable fastest timer tap. */
        0x18u, 0xFEu
    };
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x80u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

static void build_generated_loop_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE], uint8_t cgb_flag) {
    static const uint8_t program[] = {0x00u, 0x18u, 0xFDu};
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, cgb_flag, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

static size_t emit_ldh_write(uint8_t *program, size_t offset,
                             uint8_t address, uint8_t value) {
    program[offset++] = 0x3Eu;
    program[offset++] = value;
    program[offset++] = 0xE0u;
    program[offset++] = address;
    return offset;
}

static size_t emit_absolute_write(uint8_t *program, size_t offset,
                                  uint16_t address, uint8_t value) {
    program[offset++] = 0x3Eu;
    program[offset++] = value;
    program[offset++] = 0xEAu;
    program[offset++] = (uint8_t)address;
    program[offset++] = (uint8_t)(address >> 8);
    return offset;
}

static void build_generated_native_pipeline_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    uint8_t program[256];
    size_t length = 0u;
    length = emit_ldh_write(program, length, 0x40u, 0x00u); /* LCD off for OAM initialization. */
    length = emit_absolute_write(program, length, 0xFE00u, 0u); /* Keep entry zero off-screen. */
    length = emit_absolute_write(program, length, 0xFE01u, 0u);
    length = emit_absolute_write(program, length, 0xFE02u, 0u);
    length = emit_absolute_write(program, length, 0xFE03u, 0u);
    length = emit_absolute_write(program, length, 0xFE04u, 16u); /* Visible entry one. */
    length = emit_absolute_write(program, length, 0xFE05u, 16u);
    length = emit_absolute_write(program, length, 0xFE06u, 1u);
    length = emit_absolute_write(program, length, 0xFE07u, 0x20u);
    length = emit_ldh_write(program, length, 0x43u, 3u); /* Fine-scroll discard. */
    length = emit_ldh_write(program, length, 0x4Au, 0u); /* Window starts on line zero. */
    length = emit_ldh_write(program, length, 0x4Bu, 7u); /* Window begins at x zero. */
    length = emit_ldh_write(program, length, 0x56u, 0xC1u); /* RP receiver enabled. */
    length = emit_ldh_write(program, length, 0x74u, 0x55u); /* Native-only CGB register. */
    length = emit_ldh_write(program, length, 0x4Du, 1u); /* Keep KEY1 armed at the save boundary. */
    length = emit_ldh_write(program, length, 0x70u, 3u); /* WRAM bank three. */
    length = emit_ldh_write(program, length, 0x6Cu, 1u); /* OPRI bit zero. */
    length = emit_ldh_write(program, length, 0x4Fu, 1u); /* Native VRAM bank one. */
    length = emit_ldh_write(program, length, 0x51u, 0xC0u); /* HDMA source: WRAM. */
    length = emit_ldh_write(program, length, 0x52u, 0x20u);
    length = emit_ldh_write(program, length, 0x53u, 0x01u); /* HDMA destination high bits. */
    length = emit_ldh_write(program, length, 0x54u, 0x40u);
    length = emit_ldh_write(program, length, 0x40u, 0xB3u); /* LCD/window/OBJ enabled. */
    length = emit_ldh_write(program, length, 0x55u, 0x81u); /* Two HBlank blocks. */
    program[length++] = 0x18u;
    program[length++] = 0xFEu;
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0xC0u, 0x00u,
                         0x00u, 0x00u, program, length);
}

static void build_generated_dmg_pipeline_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    uint8_t program[96];
    size_t length = 0u;
    length = emit_ldh_write(program, length, 0x40u, 0x00u); /* Initialize OAM with LCD off. */
    length = emit_absolute_write(program, length, 0xFE00u, 16u);
    length = emit_absolute_write(program, length, 0xFE01u, 16u);
    length = emit_absolute_write(program, length, 0xFE02u, 1u);
    length = emit_absolute_write(program, length, 0xFE03u, 0u);
    length = emit_ldh_write(program, length, 0x43u, 3u); /* Fine-scroll discard. */
    length = emit_ldh_write(program, length, 0x4Au, 0u); /* Window starts on line zero. */
    length = emit_ldh_write(program, length, 0x4Bu, 7u); /* Window begins at x zero. */
    length = emit_ldh_write(program, length, 0x40u, 0xB3u); /* LCD/window/OBJ enabled. */
    program[length++] = 0x18u;
    program[length++] = 0xFEu;
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x00u, 0x00u,
                         0x00u, 0x00u, program, length);
}

static void build_generated_dmg_fetch_cut_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE],
                                             unsigned object_variant) {
    uint8_t program[256];
    size_t length = 0u;
    length = emit_ldh_write(program, length, 0x40u, 0x00u); /* Initialize PPU memory while LCD is off. */
    length = emit_absolute_write(program, length, 0xFE00u, 16u);
    length = emit_absolute_write(program, length, 0xFE01u,
                                 object_variant == 3u ? 8u : 16u);
    length = emit_absolute_write(program, length, 0xFE02u, 1u);
    length = emit_absolute_write(program, length, 0xFE03u,
                                 object_variant == 0u ? 0u : 0x10u);
    if (object_variant == 2u) {
        length = emit_absolute_write(program, length, 0xFE04u, 16u);
        length = emit_absolute_write(program, length, 0xFE05u, 16u);
        length = emit_absolute_write(program, length, 0xFE06u, 2u);
        length = emit_absolute_write(program, length, 0xFE07u, 0x20u);
    }
    for (uint8_t column = 0u; column < 21u; ++column) {
        const uint8_t tile = (column & 1u) == 0u ? 1u : 2u;
        length = emit_absolute_write(program, length,
            (uint16_t)(0x9800u + column), tile);
    }
    length = emit_absolute_write(program, length, 0x8012u, 0xAAu); /* Tile 1, row 1 planes. */
    length = emit_absolute_write(program, length, 0x8013u, 0x55u);
    length = emit_absolute_write(program, length, 0x8022u, 0xF0u); /* Tile 2, row 1 planes. */
    length = emit_absolute_write(program, length, 0x8023u, 0x0Fu);
    length = emit_absolute_write(program, length, 0x8014u, 0x33u); /* Background row 2. */
    length = emit_absolute_write(program, length, 0x8015u, 0xCCu);
    length = emit_absolute_write(program, length, 0x8024u, 0x69u);
    length = emit_absolute_write(program, length, 0x8025u, 0x96u);
    if (object_variant == 3u) {
        length = emit_absolute_write(program, length, 0x8010u, 0xFFu);
        length = emit_absolute_write(program, length, 0x8011u, 0x00u);
    }
    length = emit_ldh_write(program, length, 0x42u, 1u); /* SCY selects background row 2. */
    length = emit_ldh_write(program, length, 0x43u, 3u); /* Preserve partial fine-scroll startup. */
    length = emit_ldh_write(program, length, 0x4Au, 0u); /* Window first line advances the source row. */
    length = emit_ldh_write(program, length, 0x4Bu,
                            object_variant == 3u ? 9u : 7u);
    length = emit_ldh_write(program, length, 0x40u, 0xB3u); /* LCD, window, and OBJ enabled. */
    program[length++] = 0x00u;
    program[length++] = 0x00u;
    program[length++] = 0x00u;
    program[length++] = 0x18u;
    program[length++] = 0xFBu; /* JR back over three NOPs to expose distinct public cut phases. */
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x00u, 0x00u,
                         0x00u, 0x00u, program, length);
}

static void build_generated_div_read_rom(uint8_t rom[GENERATED_BUS_ROM_SIZE]) {
    static const uint8_t program[] = {
        0x21u, 0x00u, 0xC0u, /* HL = work RAM destination. */
        0x00u,               /* Save immediately before the DIV read. */
        0xF0u, 0x04u,        /* LDH A,(DIV). */
        0x22u,               /* Store the observed value and advance HL. */
        0x18u, 0xF7u          /* Repeat, preserving the first observation at C000. */
    };
    finish_generated_rom(rom, GENERATED_BUS_ROM_SIZE, 0x80u, 0x00u,
                         0x00u, 0x00u, program, sizeof(program));
}

static int generated_rom(const char *id, uint8_t **out, size_t *size) {
    *out = NULL;
    *size = 0u;
    if (strcmp(id, "apu_fields") == 0) *size = GENERATED_APU_ROM_SIZE;
    else if (strcmp(id, "bus_unsupported") == 0) *size = GENERATED_BUS_ROM_SIZE;
    else if (strcmp(id, "mbc1_fields") == 0) *size = GENERATED_MBC1_ROM_SIZE;
    else if (strcmp(id, "mbc3_rtc_fields") == 0) *size = GENERATED_MBC3_ROM_SIZE;
    else if (strcmp(id, "stop_wake") == 0 || strcmp(id, "lockup") == 0 ||
             strcmp(id, "key1_switch") == 0 ||
             strcmp(id, "ei_delay") == 0 || strcmp(id, "halt_bug") == 0 ||
             strcmp(id, "oam_dma") == 0 || strcmp(id, "timer_reload") == 0 ||
             strcmp(id, "accepted_flags") == 0 || strcmp(id, "accepted_dma_phase") == 0 ||
             strcmp(id, "joypad_applied") == 0)
        *size = GENERATED_BUS_ROM_SIZE;
    else if (strcmp(id, "irq_dma_pending") == 0) *size = GENERATED_BUS_ROM_SIZE;
    else if (strcmp(id, "native_pipeline") == 0 ||
             strcmp(id, "native_pipeline_hdma") == 0 ||
             strcmp(id, "native_pipeline_pending") == 0 ||
             strcmp(id, "native_pipeline_scroll") == 0 ||
             strcmp(id, "native_pipeline_stall") == 0 ||
             strcmp(id, "native_pipeline_fetch") == 0 ||
             strcmp(id, "dmg_ppu_pipeline") == 0 ||
             strncmp(id, "dmg_fetch_", sizeof("dmg_fetch_") - 1u) == 0 ||
             strncmp(id, "dmg_object_", sizeof("dmg_object_") - 1u) == 0 ||
             strcmp(id, "dmg_window_history") == 0 ||
             strcmp(id, "dmg_window_restart") == 0)
        *size = GENERATED_BUS_ROM_SIZE;
    else if (strcmp(id, "div_read") == 0) *size = GENERATED_BUS_ROM_SIZE;
    else return 0;
    uint8_t *rom = (uint8_t *)malloc(*size);
    if (rom == NULL) return 0;
    if (strcmp(id, "apu_fields") == 0) build_generated_apu_rom(rom);
    else if (strcmp(id, "bus_unsupported") == 0) build_generated_bus_rom(rom);
    else if (strcmp(id, "mbc1_fields") == 0) build_generated_mbc1_rom(rom);
    else if (strcmp(id, "mbc3_rtc_fields") == 0) build_generated_mbc3_rtc_rom(rom);
    else if (strcmp(id, "stop_wake") == 0) build_generated_stop_rom(rom);
    else if (strcmp(id, "key1_switch") == 0) build_generated_key1_switch_rom(rom);
    else if (strcmp(id, "lockup") == 0) build_generated_lockup_rom(rom);
    else if (strcmp(id, "ei_delay") == 0) build_generated_ei_delay_rom(rom);
    else if (strcmp(id, "halt_bug") == 0) build_generated_halt_bug_rom(rom);
    else if (strcmp(id, "oam_dma") == 0) build_generated_oam_dma_rom(rom);
    else if (strcmp(id, "timer_reload") == 0) build_generated_timer_reload_rom(rom);
    else if (strcmp(id, "accepted_dma_phase") == 0) build_generated_oam_dma_rom(rom);
    else if (strcmp(id, "accepted_flags") == 0) build_generated_loop_rom(rom, 0xC0u);
    else if (strcmp(id, "joypad_applied") == 0) build_generated_loop_rom(rom, 0x80u);
    else if (strcmp(id, "dmg_ppu_pipeline") == 0 ||
             strcmp(id, "dmg_window_history") == 0)
        build_generated_dmg_pipeline_rom(rom);
    else if (strcmp(id, "dmg_window_restart") == 0)
        build_generated_dmg_fetch_cut_rom(rom, 3u);
    else if (strncmp(id, "dmg_fetch_", sizeof("dmg_fetch_") - 1u) == 0)
        build_generated_dmg_fetch_cut_rom(rom, 0u);
    else if (strncmp(id, "dmg_object_", sizeof("dmg_object_") - 1u) == 0)
        build_generated_dmg_fetch_cut_rom(rom,
            strcmp(id, "dmg_object_overlap") == 0 ? 2u : 1u);
    else if (strcmp(id, "div_read") == 0) build_generated_div_read_rom(rom);
    else if (strcmp(id, "irq_dma_pending") == 0) build_generated_irq_dma_pending_rom(rom);
    else build_generated_native_pipeline_rom(rom);
    *out = rom;
    return 1;
}

typedef struct {
    const char *path;
    uint64_t value;
} fork_state_seed;

typedef struct {
    uint8_t selected_count;
    uint8_t stalled;
    uint8_t fetch_stage;
    uint8_t fetch_slot;
    uint8_t fetch_row;
    uint8_t fetch_tile;
    uint16_t low_address;
    uint8_t low_data;
    uint16_t high_address;
    uint8_t high_data;
    uint8_t owner;
    uint8_t wait;
    uint8_t progress;
    uint8_t pending_raw[GBB_FRAME_WIDTH];
    uint8_t pending_attributes[GBB_FRAME_WIDTH];
    uint8_t pending_index[GBB_FRAME_WIDTH];
} window_restart_object_work;

static void capture_window_restart_object_work(const gbb_instance *m,
                                               window_restart_object_work *work) {
    memset(work, 0, sizeof(*work));
    work->selected_count = m->ppu_selected_object_count;
    work->stalled = m->ppu_objects_stalled;
    work->fetch_stage = m->ppu_object_fetch_stage;
    work->fetch_slot = m->ppu_object_fetch_slot;
    work->fetch_row = m->ppu_object_fetch_row;
    work->fetch_tile = m->ppu_object_fetch_tile;
    work->low_address = m->ppu_object_fetch_low_address;
    work->low_data = m->ppu_object_fetch_low_data;
    work->high_address = m->ppu_object_fetch_high_address;
    work->high_data = m->ppu_object_fetch_high_data;
    work->owner = m->ppu_dmg_fetch_owner;
    work->wait = m->ppu_dmg_object_wait;
    work->progress = m->ppu_dmg_object_progress;
    memcpy(work->pending_raw, m->ppu_object_pending_raw, sizeof(work->pending_raw));
    memcpy(work->pending_attributes, m->ppu_object_pending_attributes,
           sizeof(work->pending_attributes));
    memcpy(work->pending_index, m->ppu_object_pending_index, sizeof(work->pending_index));
}

static int load_seeded_public_state(gbb_instance *instance,
                                    const fork_state_seed *seeds,
                                    size_t seed_count) {
    size_t state_size = 0u;
    if (gbb_state_size(instance, &state_size) != GBB_OK) return 0;
    uint8_t *bytes = (uint8_t *)malloc(state_size);
    if (bytes == NULL) return 0;
    if (gbb_save_state(instance, bytes, state_size) != GBB_OK) {
        free(bytes);
        return 0;
    }
    for (size_t i = 0u; i < seed_count; ++i) {
        const state_field_descriptor *field = state_field_by_path(seeds[i].path);
        if (field == NULL || field->wire_width > 8u ||
            state_field_count_for_instance(instance, field) != 1u) {
            free(bytes);
            return 0;
        }
        const size_t offset = state_body_field_offset(instance, field);
        if (offset == SIZE_MAX || offset > state_size - FORK_STATE_HEADER_BYTES ||
            field->wire_width > state_size - FORK_STATE_HEADER_BYTES - offset) {
            free(bytes);
            return 0;
        }
        state_put_u64(bytes + FORK_STATE_HEADER_BYTES + offset,
                      seeds[i].value, field->wire_width);
    }
    uint32_t crc = state_crc32_update(UINT32_MAX, bytes, 60u);
    crc = state_crc32_update(crc, bytes + FORK_STATE_HEADER_BYTES,
        state_size - FORK_STATE_HEADER_BYTES) ^ UINT32_MAX;
    state_put_u32(bytes + 60u, crc);
#ifdef GBB_STATE_FORK_MUTANT
    const char *selected_mutant = state_fork_mutant_field;
    state_fork_mutant_field = NULL;
#endif
    const gbb_error loaded = gbb_load_state(instance, bytes, state_size);
#ifdef GBB_STATE_FORK_MUTANT
    state_fork_mutant_field = selected_mutant;
#endif
    free(bytes);
    return loaded == GBB_OK;
}

static int seed_generated_boundary(const char *case_id, gbb_instance *source,
                                   int *object_work_preserved) {
    const char *generated_id = strncmp(case_id, "generated:", 10u) == 0
        ? case_id + 10u : "";
    const char *profile_separator = strchr(generated_id, ':');
    const size_t generated_id_size = profile_separator == NULL
        ? strlen(generated_id) : (size_t)(profile_separator - generated_id);
#define GENERATED_IS(ID) (generated_id_size == sizeof(ID) - 1u && \
    memcmp(generated_id, ID, sizeof(ID) - 1u) == 0)
    static const fork_state_seed accepted_flags[] = {
        {"bus_unsupported", 1u}, {"bus_unsupported_address", 0xFF02u},
        {"stop_switch_pending", 1u}, {"divider_phase", 1u},
        {"ppu_half_phase", 1u}
    };
    static const fork_state_seed accepted_timer[] = {
        {"tima", 0u}, {"tma", 0xA5u},
        {"timer_reload_pending", 1u}, {"timer_reload_remaining", 4u}
    };
    static const fork_state_seed accepted_dma[] = {{"dma_phase", 1u}};
    static const fork_state_seed accepted_hdma_pending[] = {{"hdma.pending_hblank", 1u}};
    static const fork_state_seed div_read[] = {{"div", 0xACu}, {"divider_counter", 0xAC00u}};
    static const fork_state_seed dmg_fetch_low_address[] = {
        {"ppu_fetch_stage", 2u}, {"ppu_fetch_tile", 2u}
    };
    static const fork_state_seed dmg_fetch_low_data[] = {
        {"ppu_fetch_stage", 3u}, {"ppu_fetch_tile", 2u},
        {"ppu_fetch_low_address", 0x8022u}
    };
    static const fork_state_seed dmg_fetch_drain[] = {
        {"ppu_fetch_stage", 6u}, {"ppu_fetch_high_data", 0x0Fu}
    };
    static const fork_state_seed dmg_window_restart[] = {
        {"ppu_fetch_stage", PPU_FETCH_STAGE_MAP_ADDRESS},
        {"ppu_fetch_phase", 0u}, {"ppu_fetch_enqueued", 0u},
        {"ppu_fetch_source_cursor", 0u}, {"ppu_fetch_map_address", 0u},
        {"ppu_fetch_map_row", 0u}, {"ppu_fetch_tile", 0u},
        {"ppu_fetch_low_address", 0u}, {"ppu_fetch_low_data", 0u},
        {"ppu_fetch_high_address", 0u}, {"ppu_fetch_high_data", 0u},
        {"ppu_fetch_source", 0u}, {"ppu_fifo_head", 0u}, {"ppu_fifo_count", 0u}
    };
    static const fork_state_seed dmg_fetch_seeded_push[] = {
        {"ppu_fetch_stage", 7u}, {"ppu_fetch_high_data", 0x0Fu}
    };
    static const fork_state_seed dmg_fetch_seeded_push_current[] = {
        {"ppu_fetch_stage", 7u}, {"ppu_fetch_high_address", 0x8023u},
        {"ppu_fetch_high_data", 0x0Fu}
    };
    static const fork_state_seed dmg_object_wait[] = {
        {"ppu_object_fetch_stage", PPU_OBJECT_STAGE_WAIT},
        {"ppu_object_fetch_slot", 0u}, {"ppu_object_fetch_row", 1u},
        {"ppu_object_fetch_tile", 1u}, {"ppu_objects_stalled", 1u},
        {"ppu_dmg_fetch_owner", PPU_DMG_OWNER_BACKGROUND},
        {"ppu_dmg_object_wait", 6u}, {"ppu_dmg_object_progress", 5u}
    };
    static const fork_state_seed dmg_object_low_address[] = {
        {"ppu_object_fetch_stage", PPU_OBJECT_STAGE_LOW_ADDRESS},
        {"ppu_object_fetch_slot", 0u}, {"ppu_object_fetch_row", 1u},
        {"ppu_object_fetch_tile", 1u}, {"ppu_objects_stalled", 1u},
        {"ppu_dmg_fetch_owner", PPU_DMG_OWNER_OBJECT},
        {"ppu_dmg_object_wait", 0u},
        {"ppu_dmg_object_progress", 5u}
    };
    static const fork_state_seed dmg_object_low_data[] = {
        {"ppu_object_fetch_stage", PPU_OBJECT_STAGE_LOW_DATA},
        {"ppu_object_fetch_slot", 0u}, {"ppu_object_fetch_row", 1u},
        {"ppu_object_fetch_tile", 1u}, {"ppu_object_fetch_low_address", 0x8012u},
        {"ppu_objects_stalled", 1u},
        {"ppu_dmg_fetch_owner", PPU_DMG_OWNER_OBJECT},
        {"ppu_dmg_object_wait", 0u},
        {"ppu_dmg_object_progress", 4u}
    };
    static const fork_state_seed dmg_object_high_address[] = {
        {"ppu_object_fetch_stage", PPU_OBJECT_STAGE_HIGH_ADDRESS},
        {"ppu_object_fetch_slot", 0u}, {"ppu_object_fetch_row", 1u},
        {"ppu_object_fetch_tile", 1u}, {"ppu_object_fetch_low_address", 0x8012u},
        {"ppu_object_fetch_low_data", 0xAAu}, {"ppu_objects_stalled", 1u},
        {"ppu_dmg_fetch_owner", PPU_DMG_OWNER_OBJECT},
        {"ppu_dmg_object_wait", 0u},
        {"ppu_dmg_object_progress", 3u}
    };
    static const fork_state_seed dmg_object_high_data[] = {
        {"ppu_object_fetch_stage", PPU_OBJECT_STAGE_HIGH_DATA},
        {"ppu_object_fetch_slot", 0u}, {"ppu_object_fetch_row", 1u},
        {"ppu_object_fetch_tile", 1u}, {"ppu_object_fetch_low_address", 0x8012u},
        {"ppu_object_fetch_low_data", 0xAAu},
        {"ppu_object_fetch_high_address", 0x8013u}, {"ppu_objects_stalled", 1u},
        {"ppu_dmg_fetch_owner", PPU_DMG_OWNER_OBJECT},
        {"ppu_dmg_object_wait", 0u},
        {"ppu_dmg_object_progress", 2u}
    };
    static const fork_state_seed dmg_object_merge[] = {
        {"ppu_object_fetch_stage", PPU_OBJECT_STAGE_MERGE},
        {"ppu_object_fetch_slot", 0u}, {"ppu_object_fetch_row", 1u},
        {"ppu_object_fetch_tile", 1u}, {"ppu_object_fetch_low_address", 0x8012u},
        {"ppu_object_fetch_low_data", 0xAAu},
        {"ppu_object_fetch_high_address", 0x8013u},
        {"ppu_object_fetch_high_data", 0x55u}, {"ppu_objects_stalled", 1u},
        {"ppu_dmg_fetch_owner", PPU_DMG_OWNER_OBJECT},
        {"ppu_dmg_object_wait", 0u},
        {"ppu_dmg_object_progress", 1u}
    };
    const fork_state_seed *seeds = NULL;
    size_t seed_count = 0u;
    const char *seed_origin = "crc-valid-public-load";
    if (object_work_preserved != NULL) *object_work_preserved = 0;
    if (GENERATED_IS("accepted_flags")) {
        seeds = accepted_flags;
        seed_count = sizeof(accepted_flags) / sizeof(accepted_flags[0]);
    } else if (GENERATED_IS("timer_reload")) {
        seeds = accepted_timer;
        seed_count = sizeof(accepted_timer) / sizeof(accepted_timer[0]);
    } else if (GENERATED_IS("accepted_dma_phase")) {
        seeds = accepted_dma;
        seed_count = sizeof(accepted_dma) / sizeof(accepted_dma[0]);
    } else if (GENERATED_IS("native_pipeline_pending")) {
        seeds = accepted_hdma_pending;
        seed_count = sizeof(accepted_hdma_pending) / sizeof(accepted_hdma_pending[0]);
    } else if (GENERATED_IS("div_read")) {
        seeds = div_read;
        seed_count = sizeof(div_read) / sizeof(div_read[0]);
    } else if (GENERATED_IS("dmg_window_restart")) {
        seeds = dmg_window_restart;
        seed_count = sizeof(dmg_window_restart) / sizeof(dmg_window_restart[0]);
        seed_origin = "crc-valid-public-load-seeded";
    } else if (GENERATED_IS("dmg_fetch_seeded_push_current")) {
        seeds = dmg_fetch_seeded_push_current;
        seed_count = sizeof(dmg_fetch_seeded_push_current) /
            sizeof(dmg_fetch_seeded_push_current[0]);
    } else if (GENERATED_IS("dmg_fetch_seeded_push")) {
        seeds = dmg_fetch_seeded_push;
        seed_count = sizeof(dmg_fetch_seeded_push) / sizeof(dmg_fetch_seeded_push[0]);
    } else if (GENERATED_IS("dmg_fetch_low_address")) {
        seeds = dmg_fetch_low_address;
        seed_count = sizeof(dmg_fetch_low_address) / sizeof(dmg_fetch_low_address[0]);
    } else if (GENERATED_IS("dmg_fetch_low_data")) {
        seeds = dmg_fetch_low_data;
        seed_count = sizeof(dmg_fetch_low_data) / sizeof(dmg_fetch_low_data[0]);
    } else if (GENERATED_IS("dmg_fetch_drain")) {
        seeds = dmg_fetch_drain;
        seed_count = sizeof(dmg_fetch_drain) / sizeof(dmg_fetch_drain[0]);
    } else if (GENERATED_IS("dmg_object_wait")) {
        seeds = dmg_object_wait;
        seed_count = sizeof(dmg_object_wait) / sizeof(dmg_object_wait[0]);
    } else if (GENERATED_IS("dmg_object_low_address")) {
        seeds = dmg_object_low_address;
        seed_count = sizeof(dmg_object_low_address) / sizeof(dmg_object_low_address[0]);
    } else if (GENERATED_IS("dmg_object_low_data")) {
        seeds = dmg_object_low_data;
        seed_count = sizeof(dmg_object_low_data) / sizeof(dmg_object_low_data[0]);
    } else if (GENERATED_IS("dmg_object_high_address")) {
        seeds = dmg_object_high_address;
        seed_count = sizeof(dmg_object_high_address) / sizeof(dmg_object_high_address[0]);
    } else if (GENERATED_IS("dmg_object_high_data")) {
        seeds = dmg_object_high_data;
        seed_count = sizeof(dmg_object_high_data) / sizeof(dmg_object_high_data[0]);
    } else if (GENERATED_IS("dmg_object_merge")) {
        seeds = dmg_object_merge;
        seed_count = sizeof(dmg_object_merge) / sizeof(dmg_object_merge[0]);
    }
    if (seed_count == 0u) return 1;
    window_restart_object_work object_before;
    if (GENERATED_IS("dmg_window_restart"))
        capture_window_restart_object_work(source, &object_before);
    if (!load_seeded_public_state(source, seeds, seed_count)) {
        fprintf(stderr, "state-fork setup failure: accepted public-state seed refused: %s mode=%u ly=%u dot=%u lcdc=%02x output=%u selected=%u stalled=%u bg_stage=%u window=%u/%u/%u object=%u/%u/%u/%u owner=%u wait=%u progress=%u\n",
            case_id, (unsigned)source->ppu_mode, (unsigned)source->ly,
            (unsigned)source->ppu_dot, (unsigned)source->lcdc,
            (unsigned)source->ppu_output_x, (unsigned)source->ppu_selected_object_count,
            (unsigned)source->ppu_objects_stalled, (unsigned)source->ppu_fetch_stage,
            (unsigned)source->ppu_window_started, (unsigned)source->ppu_window_line,
            (unsigned)source->ppu_window_y_triggered,
            (unsigned)source->ppu_object_fetch_stage, (unsigned)source->ppu_object_fetch_slot,
            (unsigned)source->ppu_object_fetch_row, (unsigned)source->ppu_object_fetch_tile,
            (unsigned)source->ppu_dmg_fetch_owner, (unsigned)source->ppu_dmg_object_wait,
            (unsigned)source->ppu_dmg_object_progress);
        return 0;
    }
    if (GENERATED_IS("dmg_window_restart") && object_work_preserved != NULL) {
        window_restart_object_work object_after;
        capture_window_restart_object_work(source, &object_after);
        *object_work_preserved =
            memcmp(&object_before, &object_after, sizeof(object_before)) == 0;
    }
    printf("public-state-seed case=%s origin=%s fields=", case_id, seed_origin);
    for (size_t i = 0u; i < seed_count; ++i)
        printf("%s%s", i == 0u ? "" : ",", seeds[i].path);
    putchar('\n');
#undef GENERATED_IS
    return 1;
}

static int verify_generated_boundary_predicates(const char *case_id,
                                                const gbb_instance *source,
                                                gbb_run_result prefix,
                                                const gbb_test_bus_event *restart_event,
                                                int object_work_preserved) {
    if (strcmp(case_id, "generated:dmg_window_restart:dmg") == 0) {
        const unsigned object_x = restart_event != NULL &&
            restart_event->address < GBB_FRAME_WIDTH ? restart_event->address : 0u;
        const int pending_object = restart_event != NULL && object_x > 0u &&
            source->ppu_object_pending_raw[object_x] == 1u &&
            source->ppu_object_pending_attributes[object_x] == 0x10u &&
            source->ppu_object_pending_index[object_x] == 1u;
        const int passed = restart_event != NULL &&
            restart_event->access == GBB_TEST_PPU_WINDOW_RESTART &&
            restart_event->value == 0u && source->ly == 1u && source->ppu_mode == 3u &&
            source->ppu_output_x == object_x && source->ppu_output_x > 0u &&
            source->ppu_window_started == 1u && source->ppu_window_line == 1u &&
            source->ppu_window_y_triggered == 1u &&
            source->ppu_fetch_stage == PPU_FETCH_STAGE_MAP_ADDRESS &&
            source->ppu_fetch_phase == 0u && source->ppu_fetch_enqueued == 0u &&
            source->ppu_fetch_source_cursor == 0u && source->ppu_fetch_map_address == 0u &&
            source->ppu_fetch_map_row == 0u && source->ppu_fetch_tile == 0u &&
            source->ppu_fetch_low_address == 0u && source->ppu_fetch_low_data == 0u &&
            source->ppu_fetch_high_address == 0u && source->ppu_fetch_high_data == 0u &&
            source->ppu_fetch_source == 0u && source->ppu_fifo_head == 0u &&
            source->ppu_fifo_count == 0u &&
            source->ppu_selected_object_count == 1u && source->ppu_objects_stalled == 1u &&
            source->ppu_object_fetch_stage == PPU_OBJECT_STAGE_IDLE &&
            source->ppu_dmg_fetch_owner == PPU_DMG_OWNER_BACKGROUND &&
            source->ppu_dmg_object_wait == 0u && source->ppu_dmg_object_progress == 0u &&
            pending_object && object_work_preserved;
        if (!passed) {
            fprintf(stderr,
                "state-fork boundary predicate failed: %s event=%p/%u/%u/%llu ly=%u mode=%u out=%u window=%u line=%u history=%u fetch=%u/%u/%u fifo=%u+%u object=%u owner=%u wait=%u progress=%u pending=%u/%02x/%u preserved=%d reason=%d consumed=%llu\n",
                case_id, (const void *)restart_event,
                restart_event != NULL ? (unsigned)restart_event->address : 0u,
                restart_event != NULL ? (unsigned)restart_event->value : 0u,
                (unsigned long long)(restart_event != NULL ? restart_event->time_half_dots : 0u),
                (unsigned)source->ly, (unsigned)source->ppu_mode,
                (unsigned)source->ppu_output_x, (unsigned)source->ppu_window_started,
                (unsigned)source->ppu_window_line,
                (unsigned)source->ppu_window_y_triggered,
                (unsigned)source->ppu_fetch_stage,
                (unsigned)source->ppu_fetch_source_cursor,
                (unsigned)source->ppu_fetch_enqueued,
                (unsigned)source->ppu_fifo_head, (unsigned)source->ppu_fifo_count,
                (unsigned)source->ppu_object_fetch_stage,
                (unsigned)source->ppu_dmg_fetch_owner,
                (unsigned)source->ppu_dmg_object_wait,
                (unsigned)source->ppu_dmg_object_progress,
                pending_object ? (unsigned)source->ppu_object_pending_raw[object_x] : 0u,
                pending_object ? (unsigned)source->ppu_object_pending_attributes[object_x] : 0u,
                pending_object ? (unsigned)source->ppu_object_pending_index[object_x] : 0u,
                object_work_preserved, (int)prefix.reason,
                (unsigned long long)prefix.consumed_half_dots);
            return 0;
        }
#define WINDOW_RESTART_PREDICATE(ID, VALUE, CONTEXT) \
        printf("boundary-predicate case=%s id=%s value=%llu context=%s\n", \
            case_id, ID, (unsigned long long)(VALUE), CONTEXT)
        WINDOW_RESTART_PREDICATE("window_restart_event_time",
            restart_event->time_half_dots, "observed-ppu-window-restart-event");
        WINDOW_RESTART_PREDICATE("window_restart_event_output_x",
            restart_event->address, "transition-preserves-output-position");
        WINDOW_RESTART_PREDICATE("window_restart_event_stale_latches",
            restart_event->value, "old-bg-fetch-latches-retired");
        WINDOW_RESTART_PREDICATE("ppu_mode", source->ppu_mode, "visible-mode3-restart-cut");
        WINDOW_RESTART_PREDICATE("ppu_output_x", source->ppu_output_x,
            "window-transition-preserves-output-position");
        WINDOW_RESTART_PREDICATE("ppu_window_started", source->ppu_window_started,
            "window-source-active-after-restart");
        WINDOW_RESTART_PREDICATE("ppu_window_line", source->ppu_window_line,
            "window-history-advanced-on-prior-visible-line");
        WINDOW_RESTART_PREDICATE("ppu_window_y_triggered", source->ppu_window_y_triggered,
            "window-y-trigger-retained");
        WINDOW_RESTART_PREDICATE("ly", source->ly, "second-visible-line-window-restart");
        WINDOW_RESTART_PREDICATE("ppu_fetch_stage", source->ppu_fetch_stage,
            "bg-fetcher-reset-before-window-map-address");
        WINDOW_RESTART_PREDICATE("ppu_fetch_phase", source->ppu_fetch_phase,
            "fetcher-phase-reset");
        WINDOW_RESTART_PREDICATE("ppu_fetch_map_address", source->ppu_fetch_map_address,
            "old-bg-map-latch-cleared");
        WINDOW_RESTART_PREDICATE("ppu_fetch_map_row", source->ppu_fetch_map_row,
            "old-bg-row-latch-cleared");
        WINDOW_RESTART_PREDICATE("ppu_fetch_tile", source->ppu_fetch_tile,
            "old-bg-tile-latch-cleared");
        WINDOW_RESTART_PREDICATE("ppu_fetch_low_address", source->ppu_fetch_low_address,
            "old-bg-low-address-cleared");
        WINDOW_RESTART_PREDICATE("ppu_fetch_low_data", source->ppu_fetch_low_data,
            "old-bg-low-data-cleared");
        WINDOW_RESTART_PREDICATE("ppu_fetch_high_address", source->ppu_fetch_high_address,
            "old-bg-high-address-cleared");
        WINDOW_RESTART_PREDICATE("ppu_fetch_high_data", source->ppu_fetch_high_data,
            "old-bg-high-data-cleared");
        WINDOW_RESTART_PREDICATE("ppu_fetch_source", source->ppu_fetch_source,
            "old-bg-source-cleared");
        WINDOW_RESTART_PREDICATE("ppu_fetch_source_cursor", source->ppu_fetch_source_cursor,
            "window-source-cursor-reset");
        WINDOW_RESTART_PREDICATE("ppu_fetch_enqueued", source->ppu_fetch_enqueued,
            "window-output-quota-reset");
        WINDOW_RESTART_PREDICATE("ppu_fifo_head", source->ppu_fifo_head,
            "old-bg-fifo-retired");
        WINDOW_RESTART_PREDICATE("ppu_fifo_count", source->ppu_fifo_count,
            "old-bg-fifo-retired");
        WINDOW_RESTART_PREDICATE("ppu_selected_object_count", source->ppu_selected_object_count,
            "one-visible-object-selected");
        WINDOW_RESTART_PREDICATE("ppu_objects_stalled", source->ppu_objects_stalled,
            "object-fetch-completed-before-restart");
        WINDOW_RESTART_PREDICATE("ppu_object_fetch_stage", source->ppu_object_fetch_stage,
            "object-fetch-complete-before-window-transition");
        WINDOW_RESTART_PREDICATE("ppu_object_pending_raw", source->ppu_object_pending_raw[object_x],
            "pending-object-pixel-survives-restart");
        WINDOW_RESTART_PREDICATE("ppu_object_pending_attributes",
            source->ppu_object_pending_attributes[object_x], "pending-object-attributes-survive-restart");
        WINDOW_RESTART_PREDICATE("ppu_object_pending_index",
            source->ppu_object_pending_index[object_x], "pending-object-owner-survives-restart");
        WINDOW_RESTART_PREDICATE("ppu_dmg_fetch_owner", source->ppu_dmg_fetch_owner,
            "background-fetch-owner-retained");
        WINDOW_RESTART_PREDICATE("ppu_dmg_object_wait", source->ppu_dmg_object_wait,
            "object-wait-state-retained");
        WINDOW_RESTART_PREDICATE("ppu_dmg_object_progress", source->ppu_dmg_object_progress,
            "object-progress-retained");
        WINDOW_RESTART_PREDICATE("object_work_preserved", object_work_preserved,
            "owner-fetch-and-pending-arrays-unchanged-across-restart");
#undef WINDOW_RESTART_PREDICATE
    } else if (strncmp(case_id, "generated:dmg_fetch_",
                sizeof("generated:dmg_fetch_") - 1u) == 0) {
        const int startup = strcmp(case_id, "generated:dmg_fetch_startup:dmg") == 0;
        const int map_address = strcmp(case_id, "generated:dmg_fetch_map_address:dmg") == 0;
        const int low_address = strcmp(case_id, "generated:dmg_fetch_low_address:dmg") == 0;
        const int low_data = strcmp(case_id, "generated:dmg_fetch_low_data:dmg") == 0;
        const int high_address = strcmp(case_id, "generated:dmg_fetch_high_address:dmg") == 0;
        const int latched_window = strcmp(case_id, "generated:dmg_fetch_latched_window:dmg") == 0;
        const int wrapped_ring = strcmp(case_id, "generated:dmg_fetch_wrapped_ring:dmg") == 0;
        const int wrapped_ring_current = strcmp(case_id,
            "generated:dmg_fetch_wrapped_ring_current:dmg") == 0;
        const int seeded_push_current = strcmp(case_id,
            "generated:dmg_fetch_seeded_push_current:dmg") == 0;
        const int drain = strcmp(case_id, "generated:dmg_fetch_drain:dmg") == 0;
        const int seeded_push = strcmp(case_id, "generated:dmg_fetch_seeded_push:dmg") == 0 ||
            seeded_push_current;
        int passed = source->ppu_mode == 3u;
        if (startup) {
            passed = passed && source->ppu_fetch_stage == 0u &&
                source->ppu_output_x == 0u && source->ppu_fine_scroll == 3u &&
                source->ppu_window_started == 0u;
        } else if (map_address) {
            passed = passed && source->ppu_fetch_stage == 1u &&
                source->ppu_fetch_map_address == 0x9801u &&
                source->ppu_fetch_map_row == 1u && source->ppu_fetch_source == 1u &&
                source->ppu_fetch_source_cursor == 1u && source->ppu_fifo_count == 6u &&
                source->ppu_output_x == 2u && source->ppu_window_started == 1u;
        } else if (low_address) {
            passed = passed && source->ppu_fetch_stage == 2u &&
                source->ppu_fetch_map_address == 0x9801u &&
                source->ppu_fetch_map_row == 1u && source->ppu_fetch_tile == 2u &&
                source->ppu_fetch_low_address == 0u && source->ppu_fetch_low_data == 0u &&
                source->ppu_fetch_source == 1u && source->ppu_fetch_source_cursor == 1u &&
                source->ppu_fifo_head == 2u && source->ppu_fifo_count == 6u &&
                source->ppu_output_x == 2u && source->ppu_window_started == 1u;
        } else if (low_data) {
            passed = passed && source->ppu_fetch_stage == 3u &&
                source->ppu_fetch_map_address == 0x9801u &&
                source->ppu_fetch_map_row == 1u && source->ppu_fetch_tile == 2u &&
                source->ppu_fetch_low_address == 0x8022u &&
                source->ppu_fetch_low_data == 0u && source->ppu_fetch_high_address == 0u &&
                source->ppu_fetch_source == 1u && source->ppu_fetch_source_cursor == 1u &&
                source->ppu_fifo_head == 2u && source->ppu_fifo_count == 6u &&
                source->ppu_output_x == 2u && source->ppu_window_started == 1u;
        } else if (high_address) {
            passed = passed && source->ppu_fetch_stage == 4u &&
                source->ppu_fetch_map_address == 0x9800u &&
                source->ppu_fetch_map_row == 2u && source->ppu_fetch_tile == 1u &&
                source->ppu_fetch_low_address == 0x8014u &&
                source->ppu_fetch_low_data == 0x33u && source->ppu_output_x == 0u &&
                source->ppu_window_started == 0u;
        } else if (latched_window) {
            passed = passed && source->ppu_fetch_stage == 5u &&
                source->ppu_fetch_map_address == 0x9801u &&
                source->ppu_fetch_map_row == 1u && source->ppu_fetch_tile == 2u &&
                source->ppu_fetch_low_address == 0x8022u &&
                source->ppu_fetch_low_data == 0xF0u &&
                source->ppu_fetch_high_address == 0x8023u &&
                source->ppu_fetch_high_data == 0u && source->ppu_fetch_source == 1u &&
                source->ppu_fetch_source_cursor == 1u && source->ppu_fifo_head == 6u &&
                source->ppu_fifo_count == 2u && source->ppu_output_x == 6u &&
                source->ppu_window_started == 1u;
        } else if (wrapped_ring_current) {
            passed = passed && source->ppu_fetch_stage == 4u &&
                source->ppu_fetch_map_address == 0x9807u &&
                source->ppu_fetch_map_row == 1u && source->ppu_fetch_tile == 2u &&
                source->ppu_fetch_low_address == 0x8022u &&
                source->ppu_fetch_low_data == 0xF0u &&
                source->ppu_fetch_high_address == 0u &&
                source->ppu_fetch_high_data == 0u && source->ppu_fetch_source == 1u &&
                source->ppu_fetch_source_cursor == 7u && source->ppu_fifo_head == 13u &&
                source->ppu_fifo_count == 11u && source->ppu_output_x == 45u &&
                source->ppu_window_started == 1u;
        } else if (seeded_push_current) {
            passed = passed && source->ppu_fetch_stage == 7u &&
                source->ppu_fetch_map_address == 0x9807u &&
                source->ppu_fetch_map_row == 1u && source->ppu_fetch_tile == 2u &&
                source->ppu_fetch_low_address == 0x8022u &&
                source->ppu_fetch_low_data == 0xF0u &&
                source->ppu_fetch_high_address == 0x8023u &&
                source->ppu_fetch_high_data == 0x0Fu && source->ppu_fetch_source == 1u &&
                source->ppu_fetch_source_cursor == 7u && source->ppu_fifo_head == 13u &&
                source->ppu_fifo_count == 11u && source->ppu_output_x == 45u &&
                source->ppu_window_started == 1u;
        } else if (drain) {
            passed = passed && source->ppu_fetch_stage == 6u &&
                source->ppu_fetch_map_address == 0x9801u &&
                source->ppu_fetch_map_row == 1u && source->ppu_fetch_tile == 2u &&
                source->ppu_fetch_low_address == 0x8022u &&
                source->ppu_fetch_low_data == 0xF0u &&
                source->ppu_fetch_high_address == 0x8023u &&
                source->ppu_fetch_high_data == 0x0Fu && source->ppu_fetch_source == 1u &&
                source->ppu_fetch_source_cursor == 1u && source->ppu_fifo_head == 6u &&
                source->ppu_fifo_count == 2u && source->ppu_output_x == 6u &&
                source->ppu_window_started == 1u;
        } else if (wrapped_ring || seeded_push) {
            passed = passed && source->ppu_fetch_stage == (seeded_push ? 7u : 5u) &&
                source->ppu_fetch_map_address == 0x9805u &&
                source->ppu_fetch_map_row == 1u && source->ppu_fetch_tile == 2u &&
                source->ppu_fetch_low_address == 0x8022u &&
                source->ppu_fetch_low_data == 0xF0u &&
                source->ppu_fetch_high_address == 0x8023u &&
                source->ppu_fetch_high_data == (seeded_push ? 0x0Fu : 0u) &&
                source->ppu_fetch_source == 1u && source->ppu_fetch_source_cursor == 5u &&
                source->ppu_fifo_head == 14u && source->ppu_fifo_count == 10u &&
                source->ppu_output_x == 30u && source->ppu_window_started == 1u;
        } else {
            passed = 0;
        }
        if (!passed) {
            fprintf(stderr, "state-fork boundary predicate failed: %s mode=%u dot=%u stage=%u fine=%u map=%04x row=%u tile=%u low=%04x/%02x high=%04x/%02x source=%u cursor=%u fifo=%u+%u out=%u window=%u reason=%d consumed=%llu\n",
                case_id, (unsigned)source->ppu_mode, (unsigned)source->ppu_dot,
                (unsigned)source->ppu_fetch_stage, (unsigned)source->ppu_fine_scroll,
                (unsigned)source->ppu_fetch_map_address,
                (unsigned)source->ppu_fetch_map_row, (unsigned)source->ppu_fetch_tile,
                (unsigned)source->ppu_fetch_low_address,
                (unsigned)source->ppu_fetch_low_data,
                (unsigned)source->ppu_fetch_high_address,
                (unsigned)source->ppu_fetch_high_data,
                (unsigned)source->ppu_fetch_source,
                (unsigned)source->ppu_fetch_source_cursor,
                (unsigned)source->ppu_fifo_head, (unsigned)source->ppu_fifo_count,
                (unsigned)source->ppu_output_x, (unsigned)source->ppu_window_started,
                (int)prefix.reason, (unsigned long long)prefix.consumed_half_dots);
            return 0;
        }
#define FETCH_PREDICATE(ID, VALUE, CONTEXT) \
        printf("boundary-predicate case=%s id=%s value=%u context=%s\n", \
               case_id, ID, (unsigned)(VALUE), CONTEXT)
        FETCH_PREDICATE("ppu_mode", source->ppu_mode, "visible-mode3-guest-fetch-cut");
        FETCH_PREDICATE("ppu_fetch_stage", source->ppu_fetch_stage,
            (low_address || low_data || drain || seeded_push)
                ? "crc-valid-public-load-seeded-fetcher-stage"
                : "guest-driven-fetcher-stage");
        if (startup) {
            FETCH_PREDICATE("ppu_output_x", source->ppu_output_x, "startup-before-first-pixel");
            FETCH_PREDICATE("ppu_fine_scroll", source->ppu_fine_scroll, "partial-scroll-startup");
            FETCH_PREDICATE("ppu_window_started", source->ppu_window_started, "window-not-started");
        } else if (map_address) {
            FETCH_PREDICATE("ppu_fetch_map_address", source->ppu_fetch_map_address, "window-tile-map-address-latched");
            FETCH_PREDICATE("ppu_fetch_map_row", source->ppu_fetch_map_row, "window-source-row-latched");
            FETCH_PREDICATE("ppu_fetch_source", source->ppu_fetch_source, "window-source-latched");
            FETCH_PREDICATE("ppu_fetch_source_cursor", source->ppu_fetch_source_cursor, "window-source-column-latched");
            FETCH_PREDICATE("ppu_fifo_count", source->ppu_fifo_count, "partial-window-fifo");
            FETCH_PREDICATE("ppu_output_x", source->ppu_output_x, "window-output-progress");
            FETCH_PREDICATE("ppu_window_started", source->ppu_window_started, "window-source-active");
        } else if (low_address) {
            FETCH_PREDICATE("ppu_fetch_map_address", source->ppu_fetch_map_address, "window-tile-map-address-latched");
            FETCH_PREDICATE("ppu_fetch_map_row", source->ppu_fetch_map_row, "window-source-row-latched");
            FETCH_PREDICATE("ppu_fetch_tile", source->ppu_fetch_tile, "window-tile-byte-latched");
            FETCH_PREDICATE("ppu_fetch_source", source->ppu_fetch_source, "window-source-latched");
            FETCH_PREDICATE("ppu_fetch_source_cursor", source->ppu_fetch_source_cursor, "window-source-column-latched");
            FETCH_PREDICATE("ppu_fifo_count", source->ppu_fifo_count, "partial-window-fifo");
            FETCH_PREDICATE("ppu_output_x", source->ppu_output_x, "window-output-progress");
            FETCH_PREDICATE("ppu_window_started", source->ppu_window_started, "window-source-active");
        } else if (low_data) {
            FETCH_PREDICATE("ppu_fetch_map_address", source->ppu_fetch_map_address, "window-tile-map-address-latched");
            FETCH_PREDICATE("ppu_fetch_map_row", source->ppu_fetch_map_row, "window-source-row-latched");
            FETCH_PREDICATE("ppu_fetch_tile", source->ppu_fetch_tile, "window-tile-byte-latched");
            FETCH_PREDICATE("ppu_fetch_low_address", source->ppu_fetch_low_address, "window-low-plane-address-latched");
            FETCH_PREDICATE("ppu_fetch_low_data", source->ppu_fetch_low_data, "low-plane-not-yet-read");
            FETCH_PREDICATE("ppu_fetch_source", source->ppu_fetch_source, "window-source-latched");
            FETCH_PREDICATE("ppu_fetch_source_cursor", source->ppu_fetch_source_cursor, "window-source-column-latched");
            FETCH_PREDICATE("ppu_fifo_count", source->ppu_fifo_count, "partial-window-fifo");
            FETCH_PREDICATE("ppu_output_x", source->ppu_output_x, "window-output-progress");
            FETCH_PREDICATE("ppu_window_started", source->ppu_window_started, "window-source-active");
        } else if (high_address) {
            FETCH_PREDICATE("ppu_fetch_map_address", source->ppu_fetch_map_address, "background-tile-map-address-latched");
            FETCH_PREDICATE("ppu_fetch_map_row", source->ppu_fetch_map_row, "scy-selected-background-row");
            FETCH_PREDICATE("ppu_fetch_tile", source->ppu_fetch_tile, "background-tile-byte-latched");
            FETCH_PREDICATE("ppu_fetch_low_address", source->ppu_fetch_low_address, "background-low-plane-address-latched");
            FETCH_PREDICATE("ppu_fetch_low_data", source->ppu_fetch_low_data, "background-low-plane-byte-latched");
            FETCH_PREDICATE("ppu_output_x", source->ppu_output_x, "pre-output-fetch-stage");
            FETCH_PREDICATE("ppu_window_started", source->ppu_window_started, "background-source-active");
        } else {
            FETCH_PREDICATE("ppu_fetch_map_address", source->ppu_fetch_map_address, "window-tile-map-address-latched");
            FETCH_PREDICATE("ppu_fetch_map_row", source->ppu_fetch_map_row, "window-source-row-latched");
            FETCH_PREDICATE("ppu_fetch_tile", source->ppu_fetch_tile, "window-tile-byte-latched");
            FETCH_PREDICATE("ppu_fetch_low_address", source->ppu_fetch_low_address, "window-low-plane-address-latched");
            FETCH_PREDICATE("ppu_fetch_low_data", source->ppu_fetch_low_data, "window-low-plane-byte-latched");
            FETCH_PREDICATE("ppu_fetch_high_address", source->ppu_fetch_high_address, "window-high-plane-address-latched");
            FETCH_PREDICATE("ppu_fetch_high_data", source->ppu_fetch_high_data, "window-high-plane-byte-latched-or-publicly-seeded");
            FETCH_PREDICATE("ppu_fetch_source", source->ppu_fetch_source, "window-source-latched");
            FETCH_PREDICATE("ppu_fetch_source_cursor", source->ppu_fetch_source_cursor, "window-source-column-latched");
            FETCH_PREDICATE("ppu_fifo_head", source->ppu_fifo_head, "ring-buffer-head-after-wrap");
            FETCH_PREDICATE("ppu_fifo_count", source->ppu_fifo_count, "ring-buffer-populated-across-wrap");
            FETCH_PREDICATE("ppu_output_x", source->ppu_output_x, "window-output-progress");
            FETCH_PREDICATE("ppu_window_started", source->ppu_window_started, "window-source-active");
        }
#undef FETCH_PREDICATE
    } else if (strncmp(case_id, "generated:dmg_object_",
                       sizeof("generated:dmg_object_") - 1u) == 0) {
        const int overlap = strcmp(case_id, "generated:dmg_object_overlap:dmg") == 0;
        uint8_t stage = PPU_OBJECT_STAGE_IDLE;
        uint8_t slot = 0u;
        uint8_t tile = 1u;
        if (strcmp(case_id, "generated:dmg_object_wait:dmg") == 0) {
            stage = PPU_OBJECT_STAGE_WAIT;
            slot = 0u;
            tile = 1u;
        } else if (strcmp(case_id, "generated:dmg_object_low_address:dmg") == 0) {
            stage = PPU_OBJECT_STAGE_LOW_ADDRESS;
        } else if (strcmp(case_id, "generated:dmg_object_low_data:dmg") == 0) {
            stage = PPU_OBJECT_STAGE_LOW_DATA;
        } else if (strcmp(case_id, "generated:dmg_object_high_address:dmg") == 0) {
            stage = PPU_OBJECT_STAGE_HIGH_ADDRESS;
        } else if (strcmp(case_id, "generated:dmg_object_high_data:dmg") == 0) {
            stage = PPU_OBJECT_STAGE_HIGH_DATA;
        } else if (strcmp(case_id, "generated:dmg_object_merge:dmg") == 0) {
            stage = PPU_OBJECT_STAGE_MERGE;
        } else if (!overlap) {
            fprintf(stderr, "state-fork boundary predicate unknown object case: %s\n", case_id);
            return 0;
        }
        const uint8_t expected_row = 1u;
        const int object_active = stage != PPU_OBJECT_STAGE_WAIT;
        const uint16_t expected_low_address = object_active &&
            stage >= PPU_OBJECT_STAGE_LOW_DATA
            ? 0x8012u : 0u;
        const uint8_t expected_low_data = object_active &&
            stage >= PPU_OBJECT_STAGE_HIGH_ADDRESS
            ? 0xAAu : 0u;
        const uint16_t expected_high_address = object_active &&
            stage >= PPU_OBJECT_STAGE_HIGH_DATA
            ? 0x8013u : 0u;
        const uint8_t expected_high_data = object_active &&
            stage >= PPU_OBJECT_STAGE_MERGE
            ? 0x55u : 0u;
        const int expected_overlap = overlap && source->ppu_mode == 3u &&
            source->ppu_output_x == 8u &&
            source->ppu_selected_object_count == 2u && source->ppu_objects_stalled == 3u &&
            source->ppu_object_fetch_stage == PPU_OBJECT_STAGE_WAIT &&
            source->ppu_object_fetch_slot == 1u && source->ppu_object_fetch_row == 1u &&
            source->ppu_object_fetch_tile == 2u && source->ppu_dmg_fetch_owner == 0u &&
            source->ppu_dmg_object_wait == 3u && source->ppu_dmg_object_progress == 5u &&
            source->ppu_object_pending_raw[8] == 1u &&
            source->ppu_object_pending_attributes[8] == 0x10u &&
            source->ppu_object_pending_index[8] == 1u;
        const int expected_cut = !overlap && source->ppu_mode == 3u &&
            source->ppu_output_x == 8u && source->ppu_window_started == 1u &&
            source->ppu_selected_object_count == 1u &&
            source->ppu_objects_stalled == 1u &&
            source->ppu_object_fetch_stage == stage &&
            source->ppu_object_fetch_slot == slot && source->ppu_object_fetch_row == expected_row &&
            source->ppu_object_fetch_tile == tile &&
            source->ppu_object_fetch_low_address == expected_low_address &&
            source->ppu_object_fetch_low_data == expected_low_data &&
            source->ppu_object_fetch_high_address == expected_high_address &&
            source->ppu_object_fetch_high_data == expected_high_data &&
            source->ppu_dmg_fetch_owner == (stage == PPU_OBJECT_STAGE_WAIT
                ? PPU_DMG_OWNER_BACKGROUND : PPU_DMG_OWNER_OBJECT) &&
            source->ppu_dmg_object_wait == (stage == PPU_OBJECT_STAGE_WAIT ? 6u : 0u) &&
            source->ppu_dmg_object_progress == (stage == PPU_OBJECT_STAGE_WAIT
                ? 5u : (uint8_t)(6u - stage));
        if (!expected_cut && !expected_overlap) {
            fprintf(stderr, "state-fork boundary predicate failed: %s mode=%u out=%u selected=%u stalled=%u object=%u/%u/%u/%04x/%02x/%04x/%02x owner=%u wait=%u progress=%u pending=%u/%02x/%u reason=%d consumed=%llu\n",
                case_id, (unsigned)source->ppu_mode, (unsigned)source->ppu_output_x,
                (unsigned)source->ppu_selected_object_count,
                (unsigned)source->ppu_objects_stalled,
                (unsigned)source->ppu_object_fetch_stage,
                (unsigned)source->ppu_object_fetch_slot,
                (unsigned)source->ppu_object_fetch_row,
                (unsigned)source->ppu_object_fetch_low_address,
                (unsigned)source->ppu_object_fetch_low_data,
                (unsigned)source->ppu_object_fetch_high_address,
                (unsigned)source->ppu_object_fetch_high_data,
                (unsigned)source->ppu_dmg_fetch_owner,
                (unsigned)source->ppu_dmg_object_wait,
                (unsigned)source->ppu_dmg_object_progress,
                (unsigned)source->ppu_object_pending_raw[8],
                (unsigned)source->ppu_object_pending_attributes[8],
                (unsigned)source->ppu_object_pending_index[8],
                (int)prefix.reason, (unsigned long long)prefix.consumed_half_dots);
            return 0;
        }
#define OBJECT_PREDICATE(ID, VALUE, CONTEXT) \
        printf("boundary-predicate case=%s id=%s value=%u context=%s\n", \
               case_id, ID, (unsigned)(VALUE), CONTEXT)
        if (overlap) {
            OBJECT_PREDICATE("ppu_mode", source->ppu_mode, "processed-overlapping-object-cut");
            OBJECT_PREDICATE("ppu_output_x", source->ppu_output_x, "after-overlapping-object-merges");
            OBJECT_PREDICATE("ppu_selected_object_count", source->ppu_selected_object_count, "both-oam-slots-selected");
            OBJECT_PREDICATE("ppu_objects_stalled", source->ppu_objects_stalled, "both-object-slots-processed");
            OBJECT_PREDICATE("ppu_object_fetch_stage", source->ppu_object_fetch_stage, "second-object-handoff-wait");
            OBJECT_PREDICATE("ppu_object_fetch_slot", source->ppu_object_fetch_slot, "second-selected-object-slot");
            OBJECT_PREDICATE("ppu_object_fetch_row", source->ppu_object_fetch_row, "second-object-row");
            OBJECT_PREDICATE("ppu_object_fetch_tile", source->ppu_object_fetch_tile, "second-object-tile");
            OBJECT_PREDICATE("ppu_dmg_fetch_owner", source->ppu_dmg_fetch_owner, "background-owner-during-handoff-wait");
            OBJECT_PREDICATE("ppu_dmg_object_wait", source->ppu_dmg_object_wait, "second-object-wait-remains");
            OBJECT_PREDICATE("ppu_dmg_object_progress", source->ppu_dmg_object_progress, "second-object-progress-remains");
            OBJECT_PREDICATE("ppu_object_pending_raw[8]", source->ppu_object_pending_raw[8], "lower-oam-index-wins-equal-x-rank");
            OBJECT_PREDICATE("ppu_object_pending_attributes[8]", source->ppu_object_pending_attributes[8], "winning-object-palette-latch");
            OBJECT_PREDICATE("ppu_object_pending_index[8]", source->ppu_object_pending_index[8], "one-based-winning-oam-index");
            OBJECT_PREDICATE("ppu_window_y_triggered", source->ppu_window_y_triggered, "window-y-trigger-retained");
        } else {
            OBJECT_PREDICATE("ppu_mode", source->ppu_mode, "visible-mode3-object-cut");
            OBJECT_PREDICATE("ppu_output_x", source->ppu_output_x, "object-handoff-at-left-edge");
            OBJECT_PREDICATE("ppu_window_started", source->ppu_window_started, "ordinary-window-fetch-active");
            OBJECT_PREDICATE("ppu_selected_object_count", source->ppu_selected_object_count, "guest-oam-selection");
            OBJECT_PREDICATE("ppu_objects_stalled", source->ppu_objects_stalled, "object-slot-marked-processed");
            OBJECT_PREDICATE("ppu_object_fetch_stage", source->ppu_object_fetch_stage, "crc-valid-public-load-object-stage");
            OBJECT_PREDICATE("ppu_object_fetch_slot", source->ppu_object_fetch_slot, "selected-object-slot");
            OBJECT_PREDICATE("ppu_object_fetch_row", source->ppu_object_fetch_row, "selected-object-row");
            OBJECT_PREDICATE("ppu_object_fetch_tile", source->ppu_object_fetch_tile, "selected-object-tile");
            OBJECT_PREDICATE("ppu_object_fetch_low_address", source->ppu_object_fetch_low_address, "latched-object-low-plane-address");
            OBJECT_PREDICATE("ppu_object_fetch_low_data", source->ppu_object_fetch_low_data, "captured-object-low-plane-byte");
            OBJECT_PREDICATE("ppu_object_fetch_high_address", source->ppu_object_fetch_high_address, "latched-object-high-plane-address");
            OBJECT_PREDICATE("ppu_object_fetch_high_data", source->ppu_object_fetch_high_data, "captured-object-high-plane-byte");
            OBJECT_PREDICATE("ppu_dmg_fetch_owner", source->ppu_dmg_fetch_owner, "fetcher-owner");
            OBJECT_PREDICATE("ppu_dmg_object_wait", source->ppu_dmg_object_wait, "background-to-object-handoff-wait");
            OBJECT_PREDICATE("ppu_dmg_object_progress", source->ppu_dmg_object_progress, "remaining-object-fetch-progress");
        }
#undef OBJECT_PREDICATE
    } else if (strcmp(case_id, "generated:dmg_window_history:dmg") == 0) {
        const int passed = source->ppu_mode == 0u && source->ppu_output_x == GBB_FRAME_WIDTH &&
            source->ppu_window_started == 1u && source->ppu_window_line == 2u &&
            source->ppu_window_line_drawn == 1u && source->ppu_window_y_triggered == 1u;
        if (!passed) {
            fprintf(stderr, "state-fork boundary predicate failed: %s mode=%u out=%u window=%u line=%u drawn=%u y_triggered=%u reason=%d consumed=%llu\n",
                case_id, (unsigned)source->ppu_mode, (unsigned)source->ppu_output_x,
                (unsigned)source->ppu_window_started, (unsigned)source->ppu_window_line,
                (unsigned)source->ppu_window_line_drawn,
                (unsigned)source->ppu_window_y_triggered, (int)prefix.reason,
                (unsigned long long)prefix.consumed_half_dots);
            return 0;
        }
        printf("boundary-predicate case=%s id=ppu_mode value=%u context=window-history-after-visible-line\n",
            case_id, (unsigned)source->ppu_mode);
        printf("boundary-predicate case=%s id=ppu_window_started value=%u context=window-reset-for-next-line\n",
            case_id, (unsigned)source->ppu_window_started);
        printf("boundary-predicate case=%s id=ppu_window_line value=%u context=retained-window-row-history\n",
            case_id, (unsigned)source->ppu_window_line);
        printf("boundary-predicate case=%s id=ppu_window_line_drawn value=%u context=next-line-before-window-draw\n",
            case_id, (unsigned)source->ppu_window_line_drawn);
        printf("boundary-predicate case=%s id=ppu_window_y_triggered value=%u context=window-y-trigger-retained\n",
            case_id, (unsigned)source->ppu_window_y_triggered);
    } else if (strncmp(case_id, "generated:div_read:",
                sizeof("generated:div_read:") - 1u) == 0) {
        const uint16_t hl_value = (uint16_t)(((uint16_t)source->h << 8) | source->l);
        const int passed = source->pc == 0x0204u && hl_value == 0xC000u &&
            prefix.reason == GBB_STOP_BUDGET && prefix.consumed_half_dots == 64u;
        if (!passed) {
            fprintf(stderr, "state-fork boundary predicate failed: %s pc=%04x hl=%04x reason=%d consumed=%llu\n",
                case_id, (unsigned)source->pc, (unsigned)hl_value, (int)prefix.reason,
                (unsigned long long)prefix.consumed_half_dots);
            return 0;
        }
        printf("boundary-predicate case=%s id=pc value=%u context=next-instruction-reads-DIV-and-stores-to-work-RAM\n",
            case_id, (unsigned)source->pc);
        printf("boundary-predicate case=%s id=hl value=%u context=work-RAM-observation-destination\n",
            case_id, (unsigned)hl_value);
    } else if (strncmp(case_id, "generated:key1_switch:",
                sizeof("generated:key1_switch:") - 1u) == 0) {
        const int passed = source->double_speed == 1u &&
            source->cpu_stall_kind == GBB_STALL_SPEED_SWITCH &&
            source->cpu_stall_half_dots > 0u && source->stop_switch_pending == 0u;
        if (!passed) {
            fprintf(stderr, "state-fork boundary predicate failed: %s double_speed=%u stall=%u remaining=%u stop_switch_pending=%u\n",
                case_id, (unsigned)source->double_speed, (unsigned)source->cpu_stall_kind,
                (unsigned)source->cpu_stall_half_dots, (unsigned)source->stop_switch_pending);
            return 0;
        }
        printf("boundary-predicate case=%s id=stop_switch_pending value=0 context=speed-switch-stall\n",
               case_id);
    } else if (strncmp(case_id, "generated:bus_unsupported:",
                       sizeof("generated:bus_unsupported:") - 1u) == 0) {
        const int passed = prefix.reason == GBB_STOP_BUDGET &&
            source->bus_unsupported == 0 && source->serial_active == 1 &&
            source->serial_control == 0x81u && source->serial_edge_remaining != 0u &&
            source->serial_data == 0x55u;
        if (!passed) {
            fprintf(stderr, "state-fork boundary predicate failed: %s reason=%d bus_unsupported=%d serial_active=%d control=%02x data=%02x\n",
                case_id, (int)prefix.reason, source->bus_unsupported, source->serial_active,
                (unsigned)source->serial_control, (unsigned)source->serial_data);
            return 0;
        }
        printf("boundary-predicate case=%s id=bus_unsupported value=0 context=serial-rewrite-pending\n",
               case_id);
    }
    return 1;
}

static void generated_rom_sha256(const uint8_t *rom, size_t size, char out[65]) {
    static const char hex[] = "0123456789abcdef";
    uint8_t digest[32];
    state_sha256(rom, size, digest);
    for (size_t i = 0u; i < sizeof(digest); ++i) {
        out[i * 2u] = hex[digest[i] >> 4];
        out[i * 2u + 1u] = hex[digest[i] & 0x0Fu];
    }
    out[64] = '\0';
}

static int read_file(const char *path, uint8_t **out_bytes, size_t *out_size) {
    *out_bytes = NULL;
    *out_size = 0u;
    if (strncmp(path, "@generated/", 11u) == 0) {
        return generated_rom(path + 11u, out_bytes, out_size);
    }
    FILE *file = fopen(path, "rb");
    if (file == NULL || fseek(file, 0, SEEK_END) != 0) {
        if (file != NULL) fclose(file);
        return 0;
    }
    const long end = ftell(file);
    if (end <= 0 || (uintmax_t)end > SIZE_MAX || fseek(file, 0, SEEK_SET) != 0) {
        fclose(file);
        return 0;
    }
    uint8_t *bytes = (uint8_t *)malloc((size_t)end);
    if (bytes == NULL) {
        fclose(file);
        return 0;
    }
    const size_t got = fread(bytes, 1u, (size_t)end, file);
    const int close_ok = fclose(file) == 0;
    if (got != (size_t)end || !close_ok) {
        free(bytes);
        return 0;
    }
    *out_bytes = bytes;
    *out_size = (size_t)end;
    return 1;
}

static int load_instance(const char *rom_path, gbb_profile profile,
                         gbb_instance **out_instance) {
    uint8_t *rom = NULL;
    size_t rom_size = 0u;
    *out_instance = NULL;
    if (!read_file(rom_path, &rom, &rom_size)) return 0;
    const gbb_error created = gbb_create(profile, out_instance);
    const gbb_error loaded = created == GBB_OK
        ? gbb_load_rom(*out_instance, rom, rom_size) : created;
    free(rom);
    if (loaded != GBB_OK) {
        gbb_destroy(*out_instance);
        *out_instance = NULL;
        return 0;
    }
    return 1;
}

static int same_run(gbb_run_result a, gbb_run_result b) {
    return a.consumed_half_dots == b.consumed_half_dots && a.reason == b.reason &&
           a.trace_count == b.trace_count && a.diagnostic_count == b.diagnostic_count &&
           a.lockup_pc == b.lockup_pc && a.lockup_opcode == b.lockup_opcode;
}

static int copy_frame_equal(const gbb_instance *a, const gbb_instance *b,
                            gbb_profile profile) {
    if (profile == GBB_PROFILE_DMG_CPU_B) {
        uint8_t left[FRAME_PIXELS], right[FRAME_PIXELS];
        gbb_frame_info left_info = {0}, right_info = {0};
        const gbb_error left_status = gbb_copy_frame(a, left, sizeof(left),
            GBB_FRAME_WIDTH, &left_info);
        const gbb_error right_status = gbb_copy_frame(b, right, sizeof(right),
            GBB_FRAME_WIDTH, &right_info);
        return left_status == right_status && left_status == GBB_FRAME_NOT_READY
            ? 1 : left_status == GBB_OK && right_status == GBB_OK &&
                memcmp(left, right, sizeof(left)) == 0 &&
                memcmp(&left_info, &right_info, sizeof(left_info)) == 0;
    }
    uint16_t left[FRAME_PIXELS], right[FRAME_PIXELS];
    gbb_frame_info left_info = {0}, right_info = {0};
    const size_t bytes = sizeof(left);
    const gbb_error left_status = gbb_copy_frame_rgb555(a, left, bytes,
        GBB_FRAME_WIDTH * sizeof(uint16_t), &left_info);
    const gbb_error right_status = gbb_copy_frame_rgb555(b, right, bytes,
        GBB_FRAME_WIDTH * sizeof(uint16_t), &right_info);
    return left_status == right_status && left_status == GBB_FRAME_NOT_READY
        ? 1 : left_status == GBB_OK && right_status == GBB_OK &&
            memcmp(left, right, bytes) == 0 &&
            memcmp(&left_info, &right_info, sizeof(left_info)) == 0;
}

static int copy_battery(const gbb_instance *instance, uint8_t **out_bytes,
                        size_t *out_size, gbb_error *out_status) {
    *out_bytes = NULL;
    *out_size = 0u;
    *out_status = gbb_battery_size(instance, out_size);
    if (*out_status != GBB_OK) return 1;
    *out_bytes = (uint8_t *)malloc(*out_size == 0u ? 1u : *out_size);
    if (*out_bytes == NULL) return 0;
    *out_status = gbb_copy_battery(instance, *out_bytes, *out_size);
    return *out_status == GBB_OK;
}

static int copy_rumble(const gbb_instance *instance, gbb_error *out_status,
                       uint8_t *out_level, uint64_t *out_changes) {
    *out_level = 0u;
    *out_changes = 0u;
    *out_status = gbb_rumble_state(instance, out_level, out_changes);
    return *out_status == GBB_OK || *out_status == GBB_NO_RUMBLE;
}

static uint64_t observer_delta(uint64_t before, uint64_t after) {
    return after >= before ? after - before : UINT64_MAX - before + after + 1u;
}

static uint32_t state_bytes_crc(const uint8_t *bytes, size_t size) {
    uint32_t crc = state_crc32_update(UINT32_MAX, bytes, 60u);
    return state_crc32_update(crc, bytes + FORK_STATE_HEADER_BYTES,
        size - FORK_STATE_HEADER_BYTES) ^ UINT32_MAX;
}

static int source_state_accepts_override(gbb_instance *probe,
                                         const uint8_t *source_state,
                                         size_t state_size,
                                         const gbb_instance *source,
                                         const state_field_descriptor *field,
                                         size_t index, uint64_t value) {
    uint8_t *trial = (uint8_t *)malloc(state_size);
    if (trial == NULL) return 0;
    memcpy(trial, source_state, state_size);
    const size_t count = state_field_count_for_instance(source, field);
    const size_t field_offset = state_body_field_offset(source, field);
    const size_t item_offset = field_offset == SIZE_MAX || index >= count ||
        index > (SIZE_MAX - field_offset) / field->wire_width
        ? SIZE_MAX : field_offset + index * field->wire_width;
    if (item_offset == SIZE_MAX || item_offset > state_size - FORK_STATE_HEADER_BYTES ||
        field->wire_width > state_size - FORK_STATE_HEADER_BYTES - item_offset) {
        free(trial);
        return 0;
    }
    state_put_u64(trial + FORK_STATE_HEADER_BYTES + item_offset, value,
                  field->wire_width);
    state_put_u32(trial + 60u, state_bytes_crc(trial, state_size));
#ifdef GBB_STATE_FORK_MUTANT
    const int was_armed = state_fork_mutant_armed;
    state_fork_mutant_armed = 0;
#endif
    const int accepted = gbb_load_state(probe, trial, state_size) == GBB_OK;
#ifdef GBB_STATE_FORK_MUTANT
    state_fork_mutant_armed = was_armed;
#endif
    free(trial);
    return accepted;
}

static int poison_needs_full_state_probe(const state_field_descriptor *field) {
#ifdef GBB_STATE_FORK_MUTANT
    if (state_fork_mutant_field == NULL ||
        strcmp(state_fork_mutant_field, field->path) != 0) return 0;
#else
    (void)field;
    return 0;
#endif
    static const char *const paths[] = {
        "cart.rom_bank_lo", "cart.rom_bank_hi", "cart.ram_bank",
        "cart.ram_enabled", "cart.mbc1_mode", "cart.rumble_on",
        "div", "divider_counter", "tac", "timer_signal",
        "serial_active", "serial_control", "serial_bits", "serial_edge_remaining",
        "hdma.mode", "hdma.active", "hdma.pending_hblank",
        "hdma.blocks_remaining", "hdma.byte_index", "hdma.byte_phase",
        "hdma.source_cursor", "hdma.destination_cursor", "hdma.source_low",
        "hdma.destination_low", "hdma.destination_high",
        "wram_bank", "svbk", "key1_armed", "double_speed",
        "cpu_stall_kind", "cpu_stall_half_dots", "stop_switch_pending",
        "ppu_mode3_stall", "ppu_transfer_age", "ppu_objects_stalled",
        "ppu_fetch_enqueued", "ppu_fine_scroll", "timer_reload_pending",
        "timer_reload_remaining", "input_event_count", "time_half_dots"
    };
    for (size_t i = 0u; i < sizeof(paths) / sizeof(paths[0]); ++i)
        if (strcmp(field->path, paths[i]) == 0) return 1;
    return 0;
}

static uint64_t poison_value(const gbb_instance *source,
                             gbb_instance *probe,
                             const uint8_t *source_state,
                             size_t state_size,
                             const state_field_descriptor *field,
                             size_t index, uint64_t value) {
    /* Keep setup poison inside the public count range. The later mutated load
     * restores the event slots, so omitting the count is then responsible for
     * any queue-relation rejection rather than an out-of-range poison value. */
    if (strcmp(field->path, "input_event_count") == 0)
        return value == 0u ? 1u : 0u;
    uint64_t proposed;
    if (field->kind == STATE_VALUE_BOOL) proposed = value == 0u ? 1u : 0u;
    else if (field->kind == STATE_VALUE_EVENT_KIND)
        proposed = value == 0u ? 1u : value - 1u;
    else if (strcmp(field->path, "time_half_dots") == 0)
        proposed = value < GBB_STATE_TIME_LIMIT ? value + 1u : value - 1u;
    else if (strcmp(field->path, "instruction_start_half_dots") == 0 ||
        strcmp(field->path, "cart.rtc_synced_at") == 0) proposed = 0u;
    else if (strcmp(field->path, "cart.rtc_sub") == 0)
        proposed = value == 1u ? 2u : 1u;
    else if (strcmp(field->path, "divider_counter") == 0)
        proposed = value ^ UINT64_C(1);
    else if (strcmp(field->path, "compat_rgb555") == 0)
        proposed = (value ^ UINT64_C(0x1111)) & 0x7FFFu;
    else switch (field->wire_width) {
        case 1u: proposed = (value ^ UINT64_C(0x5A)) & UINT64_C(0xFF); break;
        case 2u: proposed = (value ^ UINT64_C(0x1555)) & UINT64_C(0x7FFF); break;
        case 4u: proposed = value ^ UINT64_C(0x55555555); break;
        case 8u: proposed = value ^ UINT64_C(0x5555555555555555); break;
        default: proposed = value == 0u ? 1u : 0u; break;
    }
    const uint8_t audio_head = (uint8_t)source->audio_event_head;
    const uint64_t sample_phase = source->apu_sample_phase;
    size_t complete_state_trials = 0u;
    const size_t count = state_field_count_for_instance(source, field);
    if (proposed != value && state_field_value_valid(source, field, index,
            proposed, audio_head, sample_phase, NULL)) {
        /* Check at most four scalar alternatives for fields with cross-field
         * relations, using the public loader against the complete source state.
         * Other fields use their exact per-field validator. Arrays avoid one full
         * state load per element, which would make the census unbounded. */
        if (count != 1u || !poison_needs_full_state_probe(field)) return proposed;
        ++complete_state_trials;
        if (source_state_accepts_override(probe, source_state, state_size,
                source, field, index, proposed)) return proposed;
    }

    /* Prefer an alternate legal representation when a width-based poison falls
     * outside a hardware field's accepted domain (VBK, KEY1 and mapper lines). */
    const uint64_t candidates[] = {
        0u, 1u, 2u, 3u, 7u, 15u, 31u, 63u, 127u, 255u,
        0x7FFFu, 0x8000u, 0xFFFFu,
        value == UINT64_MAX ? value : value + 1u,
        value == 0u ? value : value - 1u
    };
    for (size_t i = 0u; i < sizeof(candidates) / sizeof(candidates[0]); ++i) {
        if (candidates[i] != value && state_field_value_valid(source, field, index,
                candidates[i], audio_head, sample_phase, NULL)) {
            if (count != 1u || !poison_needs_full_state_probe(field))
                return candidates[i];
            if (complete_state_trials >= 4u) break;
            ++complete_state_trials;
            if (source_state_accepts_override(probe, source_state, state_size,
                    source, field, index, candidates[i])) return candidates[i];
        }
    }
    if (field->wire_width == 1u) {
        for (uint64_t candidate = 0u; candidate <= UINT8_MAX; ++candidate) {
            if (candidate != value && state_field_value_valid(source, field, index,
                    candidate, audio_head, sample_phase, NULL)) {
                if (count != 1u || !poison_needs_full_state_probe(field))
                    return candidate;
                if (complete_state_trials >= 4u) break;
                ++complete_state_trials;
                if (source_state_accepts_override(probe, source_state, state_size,
                        source, field, index, candidate)) return candidate;
            }
        }
    }
    return proposed;
}

static int poison_serialized_storage(gbb_instance *target, gbb_instance *probe,
                                     const gbb_instance *source,
                                     const uint8_t *source_state, size_t state_size) {
    const size_t fields = sizeof(STATE_FIELDS) / sizeof(STATE_FIELDS[0]);
    for (size_t f = 0u; f < fields; ++f) {
        state_field_record record = {0};
        if (!state_record_field(source, f, &record) ||
            record.width != STATE_FIELDS[f].wire_width) {
            fprintf(stderr, "state-fork poison descriptor failure: index=%zu\n", f);
            return 0;
        }
        if (record.count == 0u) continue;
        for (size_t i = 0u; i < record.count; ++i) {
            uint64_t actual = 0u;
            const int read_ok = state_host_value(source, &STATE_FIELDS[f], i, &actual);
            const int store_ok = read_ok && state_store_host_value(target,
                &STATE_FIELDS[f], i, poison_value(source, probe, source_state,
                    state_size, &STATE_FIELDS[f], i, actual));
            if (!read_ok || !store_ok) {
                fprintf(stderr, "state-fork poison failure: id=%s index=%zu raw=%016llx\n",
                    record.qualified_id, i, (unsigned long long)actual);
                return 0;
            }
        }
    }
    return 1;
}

#ifdef GBB_STATE_FORK_MUTANT
static int set_legal_fetch_mutant_poison(gbb_instance *target,
                                         const gbb_instance *source,
                                         const state_field_descriptor *field) {
    if (field == NULL || state_field_count_for_instance(source, field) != 1u) return 1;
    uint64_t value = 0u;
    if (!state_host_value(source, field, 0u, &value)) return 0;
    uint64_t candidate = value;
    if (strcmp(field->path, "ppu_fetch_map_address") == 0) {
        candidate = value < 0x9FFFu ? value + 1u : value - 1u;
    } else if (strcmp(field->path, "ppu_fetch_low_address") == 0) {
        candidate = value <= 0x97FCu ? value + 2u : value - 2u;
    } else if (strcmp(field->path, "ppu_fetch_high_address") == 0) {
        candidate = value <= 0x97FDu ? value + 2u : value - 2u;
    } else if (strcmp(field->path, "ppu_fetch_source_cursor") == 0) {
        candidate = value < 21u ? value + 1u : value - 1u;
    } else {
        return 1;
    }
    if (candidate == value || !state_field_value_valid(source, field, 0u,
            candidate, source->audio_event_head, source->apu_sample_phase, NULL))
        return 0;
    return state_store_host_value(target, field, 0u, candidate);
}
#endif

static int emit_field_witnesses(const char *case_id, const gbb_instance *source,
                                const gbb_instance *baseline) {
    const size_t fields = sizeof(STATE_FIELDS) / sizeof(STATE_FIELDS[0]);
    for (size_t f = 0u; f < fields; ++f) {
        state_field_record record = {0};
        if (!state_record_field(source, f, &record)) return 0;
        for (size_t i = 0u; i < record.count; ++i) {
            uint64_t raw = 0u, default_raw = 0u;
            if (!state_host_value(source, &STATE_FIELDS[f], i, &raw) ||
                !state_host_value(baseline, &STATE_FIELDS[f], i, &default_raw)) return 0;
            if (raw != default_raw) {
                printf("field-witness case=%s id=%s offset=%zu count=%zu width=%u index=%zu value=%016llx default=%016llx discriminator=nondefault treatment=serialize\n",
                    case_id, record.qualified_id, record.offset, record.count,
                    (unsigned)record.width, i, (unsigned long long)raw,
                    (unsigned long long)default_raw);
                break;
            }
        }
    }
    return 1;
}

static int ppu_object_pending_any(const gbb_instance *m) {
    for (size_t pixel = 0u; pixel < GBB_FRAME_WIDTH; ++pixel)
        if (m->ppu_object_pending_index[pixel] != 0u) return 1;
    return 0;
}

static int run_to_window_restart(gbb_instance *source, uint64_t budget,
                                 gbb_run_result *prefix,
                                 gbb_test_bus_event *restart_event,
                                 int *object_work_preserved) {
    gbb_test_bus_event events[8192];
    const size_t capacity = sizeof(events) / sizeof(events[0]);
    size_t examined = 0u;
    prefix->consumed_half_dots = 0u;
    prefix->reason = GBB_STOP_BUDGET;
    *object_work_preserved = 0;
    gbb_test_ppu_observer_set(source, events, capacity);
    while (prefix->consumed_half_dots < budget) {
        const uint64_t remaining = budget - prefix->consumed_half_dots;
        const uint64_t step_budget = remaining < 64u ? remaining : 64u;
        gbb_trace_record instruction;
        const gbb_run_result step = gbb_run(source, step_budget, &instruction, 1u);
        if (step.consumed_half_dots == 0u ||
            step.consumed_half_dots > budget - prefix->consumed_half_dots ||
            step.reason == GBB_STOP_INVALID_STATE || step.reason == GBB_STOP_NO_PROGRESS) {
            fprintf(stderr,
                "state-fork setup failure: window restart polling made no bounded progress reason=%d consumed=%llu\n",
                (int)step.reason, (unsigned long long)prefix->consumed_half_dots);
            return 0;
        }
        prefix->consumed_half_dots += step.consumed_half_dots;
        prefix->reason = step.reason;
        const size_t count = gbb_test_ppu_observer_count(source);
        if (count > capacity) {
            fputs("state-fork setup failure: window restart observer capacity exhausted\n", stderr);
            return 0;
        }
        for (size_t i = examined; i < count; ++i) {
            if (events[i].access != GBB_TEST_PPU_WINDOW_RESTART ||
                source->ly == 0u || source->ppu_window_line == 0u)
                continue;
            *restart_event = events[i];
            return 1;
        }
        examined = count;
    }
    fprintf(stderr,
        "state-fork setup failure: window restart transition not observed by %llu half-dots\n",
        (unsigned long long)budget);
    return 0;
}

static void emit_inflight_categories(const char *case_id, const gbb_instance *m) {
#define CATEGORY_IF(ID, CONDITION) do { if (CONDITION) \
    printf("category-witness case=%s id=%s model=%s mode=%u\n", case_id, ID, \
        m->profile == GBB_PROFILE_CGB_CPU_E ? "CGB" : "DMG", (unsigned)m->exec_mode); \
} while (0)
    CATEGORY_IF("oam_dma", m->dma_active && m->dma_index > 0u && m->dma_index < 160u);
    CATEGORY_IF("hdma_byte_phase", m->hdma.active && m->hdma.byte_phase > 0u);
    CATEGORY_IF("speed_switch_stall", m->cpu_stall_kind == GBB_STALL_SPEED_SWITCH &&
                m->cpu_stall_half_dots > 0u);
    CATEGORY_IF("halt", m->halted);
    CATEGORY_IF("ei_delay", m->ime_delay == 1u);
    CATEGORY_IF("apu_sequencer", m->apu_sequencer_step != 0u);
    CATEGORY_IF("rtc_subsecond", m->cart.has_timer && m->cart.rtc_sub != 0u);
    CATEGORY_IF("partial_frame", m->ppu_dot != 0u || m->ppu_fifo_count != 0u);
    CATEGORY_IF("timer_reload", m->timer_reload_pending && m->timer_reload_remaining > 0u);
    CATEGORY_IF("serial", m->serial_active && m->serial_bits < 8u);
    CATEGORY_IF("queued_input", m->input_event_count > 0u);
    CATEGORY_IF("queued_wake", m->stopped && m->input_event_count > 0u);
    CATEGORY_IF("ppu_fifo_window", m->ppu_fifo_count > 0u && m->ppu_window_started);
    CATEGORY_IF("ppu_object_fetch", m->ppu_object_fetch_stage != PPU_OBJECT_STAGE_IDLE);
    CATEGORY_IF("ppu_object_pending", ppu_object_pending_any(m));
    CATEGORY_IF("ppu_window_history", m->ppu_window_y_triggered != 0u &&
                m->ppu_window_line > 0u);
    CATEGORY_IF("ppu_window_restart", m->ppu_mode == 3u &&
                m->ppu_output_x == 2u && m->ppu_window_started != 0u &&
                m->ppu_window_line == 1u && m->ppu_window_y_triggered != 0u &&
                m->ppu_fetch_stage == PPU_FETCH_STAGE_MAP_ADDRESS &&
                m->ppu_fetch_phase == 0u && m->ppu_fifo_count == 0u);
    CATEGORY_IF("lockup", m->locked && m->lockup_pc == m->pc);
#undef CATEGORY_IF
}

static int state_fork_case(const char *case_id, const char *rom_path,
                           gbb_profile profile, uint64_t prefix_budget) {
    gbb_instance *source = NULL, *target = NULL, *baseline = NULL;
    if (!load_instance(rom_path, profile, &source) ||
        !load_instance(rom_path, profile, &target) ||
        !load_instance(rom_path, profile, &baseline)) {
        gbb_destroy(baseline);
        gbb_destroy(target);
        gbb_destroy(source);
        fprintf(stderr, "state-fork setup failure: %s\n", case_id);
        return 2;
    }
    gbb_audio_frame prefix_audio[FORK_AUDIO_CAPACITY];
    size_t prefix_count = 0u;
    const int window_restart_case =
        strcmp(case_id, "generated:dmg_window_restart:dmg") == 0;
    gbb_test_bus_event restart_event = {0};
    int object_work_preserved = 0;
    gbb_run_result prefix = {0};
    if (window_restart_case) {
        if (!run_to_window_restart(source, prefix_budget, &prefix, &restart_event,
                                   &object_work_preserved)) {
            gbb_destroy(target);
            gbb_destroy(baseline);
            gbb_destroy(source);
            return 2;
        }
    } else {
        prefix = gbb_run_audio(source, prefix_budget, prefix_audio,
            FORK_AUDIO_CAPACITY, &prefix_count);
    }
    if (strncmp(case_id, "generated:", 10u) == 0)
        printf("seed-boundary case=%s requested=%llu consumed=%llu reason=%d time=%llu\n",
            case_id, (unsigned long long)prefix_budget,
            (unsigned long long)prefix.consumed_half_dots, (int)prefix.reason,
            (unsigned long long)source->time_half_dots);
    if (prefix.reason == GBB_STOP_INVALID_STATE || prefix.reason == GBB_STOP_NO_PROGRESS) {
        fprintf(stderr, "state-fork setup failure: public prefix did not advance: %s\n", case_id);
        gbb_destroy(target);
        gbb_destroy(baseline);
        gbb_destroy(source);
        return 2;
    }
    const uint64_t source_battery_before = source->battery_generation;
    const uint64_t source_rumble_before = source->cart.rumble_changes;

    /* Create receiving-side observer and guest history, then restore the exact
     * source palette and serialized state through the public loader. */
    const gbb_run_result ahead = gbb_run(target, UINT64_C(71321), NULL, 0u);
    if (ahead.reason == GBB_STOP_INVALID_STATE) {
        fprintf(stderr, "state-fork setup failure: target prefix invalid: %s\n", case_id);
        gbb_destroy(target);
        gbb_destroy(source);
        return 2;
    }
    if (profile == GBB_PROFILE_CGB_CPU_E) {
        gbb_compat_palette source_palette, target_palette;
        set_palette(&source_palette, 0x013u);
        set_palette(&target_palette, 0x713u);
        if (gbb_set_compat_palette(source, &source_palette) != GBB_OK ||
            gbb_set_compat_palette(target, &target_palette) != GBB_OK) {
            fprintf(stderr, "state-fork setup failure: palette setup: %s\n", case_id);
            gbb_destroy(target);
            gbb_destroy(source);
            return 2;
        }
    }
    gbb_input_event queued = {0};
    const int immediate_button = strncmp(case_id, "generated:joypad_applied:",
        sizeof("generated:joypad_applied:") - 1u) == 0;
    const int stop_wake = strncmp(case_id, "generated:stop_wake:",
        sizeof("generated:stop_wake:") - 1u) == 0;
    queued.at_half_dots = source->time_half_dots +
        (immediate_button ? 1u : UINT64_C(70000));
    queued.kind = stop_wake ? GBB_INPUT_STOP_WAKE : GBB_INPUT_BUTTON_PRESS;
    queued.value = stop_wake ? 1u : GBB_BUTTON_A;
    if (gbb_queue_events(source, &queued, 1u) != GBB_OK) {
        fprintf(stderr, "state-fork setup failure: queued input: %s\n", case_id);
        gbb_destroy(target);
        gbb_destroy(baseline);
        gbb_destroy(source);
        return 2;
    }
    if (immediate_button) {
        const gbb_run_result input_run = gbb_run(source, 8u, NULL, 0u);
        if (input_run.consumed_half_dots == 0u ||
            (source->joypad_buttons & (1u << GBB_BUTTON_A)) == 0u) {
            fprintf(stderr, "state-fork setup failure: applied joypad event not observed: %s\n", case_id);
            gbb_destroy(target);
            gbb_destroy(baseline);
            gbb_destroy(source);
            return 2;
        }
    }
    if (!seed_generated_boundary(case_id, source, &object_work_preserved)) {
        gbb_destroy(target);
        gbb_destroy(baseline);
        gbb_destroy(source);
        return 2;
    }
    if (!verify_generated_boundary_predicates(case_id, source, prefix,
            window_restart_case ? &restart_event : NULL, object_work_preserved)) {
        gbb_destroy(target);
        gbb_destroy(baseline);
        gbb_destroy(source);
        return 2;
    }

    size_t state_size = 0u;
    const gbb_error sized = gbb_state_size(source, &state_size);
    if (sized != GBB_OK) {
        fprintf(stderr, "state-fork setup failure: state size: %s error=%d time=%llu prefix_reason=%d fields_valid=%d relations_valid=%d profile=%u mode=%u double_speed=%u stall=%u stall_ticks=%u key1=%u stop_pending=%u events=%u pulse0_frequency=%u pulse0_timer=%u\n",
                case_id, (int)sized, (unsigned long long)source->time_half_dots,
                (int)prefix.reason, state_validate_fields(source, NULL, 0u),
                state_validate_relations(source, NULL, 0u), (unsigned)source->profile,
                (unsigned)source->exec_mode, (unsigned)source->double_speed,
                (unsigned)source->cpu_stall_kind, (unsigned)source->cpu_stall_half_dots,
                (unsigned)source->key1_armed, (unsigned)source->stop_switch_pending,
                (unsigned)source->input_event_count,
                (unsigned)source->apu_pulse[0].frequency,
                (unsigned)source->apu_pulse[0].timer);
        uint64_t phase = source->apu_sample_phase;
        for (size_t f = 0u; f < sizeof(STATE_FIELDS) / sizeof(STATE_FIELDS[0]); ++f) {
            const state_field_descriptor *field = &STATE_FIELDS[f];
            const size_t count = state_field_count_for_instance(source, field);
            for (size_t i = 0u; i < count; ++i) {
                uint64_t raw = 0u;
                if (!state_host_value(source, field, i, &raw) ||
                    !state_field_value_valid(source, field, i, raw,
                        source->audio_event_head, phase, NULL))
                    fprintf(stderr, "state-fork invalid-live-field id=%s index=%zu raw=%016llx\n",
                        field->path, i, (unsigned long long)raw);
            }
        }
        gbb_destroy(target);
        gbb_destroy(baseline);
        gbb_destroy(source);
        return 2;
    }
    uint8_t *saved = (uint8_t *)malloc(state_size);
    uint8_t *source_final = (uint8_t *)malloc(state_size);
    uint8_t *target_final = (uint8_t *)malloc(state_size);
    const gbb_error save_status = saved == NULL ? GBB_OUT_OF_MEMORY
        : gbb_save_state(source, saved, state_size);
    const int witness_status = save_status == GBB_OK
        ? emit_field_witnesses(case_id, source, baseline) : 0;
    emit_inflight_categories(case_id, source);
    if (saved == NULL || source_final == NULL || target_final == NULL ||
        save_status != GBB_OK || !witness_status) {
        fprintf(stderr, "state-fork setup failure: save/witness: %s save=%d witness=%d\n",
                case_id, (int)save_status, witness_status);
        free(target_final); free(source_final); free(saved);
        gbb_destroy(target); gbb_destroy(source);
        gbb_destroy(baseline);
        return 2;
    }

    uint8_t *old_battery = NULL;
    size_t old_battery_size = 0u;
    gbb_error old_battery_status = GBB_OK;
    gbb_error old_rumble_status = GBB_OK;
    uint8_t old_rumble_level = 0u;
    uint64_t old_rumble_changes = 0u;
    target->battery_generation = 11u;
    target->cart.rumble_changes = 17u;
    if (!poison_serialized_storage(target, baseline, source, saved, state_size)) {
        fprintf(stderr, "state-fork setup failure: poison: %s\n", case_id);
        free(target_final); free(source_final); free(saved);
        gbb_destroy(target); gbb_destroy(source);
        gbb_destroy(baseline);
        return 2;
    }
#ifdef GBB_STATE_FORK_MUTANT
    const state_field_descriptor *mutated_field = state_fork_mutant_field == NULL
        ? NULL : state_field_by_path(state_fork_mutant_field);
    if (state_fork_mutant_field != NULL &&
        !set_legal_fetch_mutant_poison(target, source, mutated_field)) {
        fprintf(stderr, "state-fork setup failure: legal fetch poison unavailable: %s\n",
            state_fork_mutant_field);
        free(target_final); free(source_final); free(saved);
        gbb_destroy(target); gbb_destroy(source); gbb_destroy(baseline);
        return 2;
    }
    const size_t mutant_field_count = mutated_field == NULL ? 0u
        : state_field_count_for_instance(source, mutated_field);
    uint64_t *mutant_poison_values = NULL;
    if (state_fork_mutant_field != NULL) {
        if (mutated_field == NULL || mutant_field_count == 0u ||
            mutant_field_count > SIZE_MAX / sizeof(*mutant_poison_values) ||
            (mutant_poison_values = (uint64_t *)malloc(
                mutant_field_count * sizeof(*mutant_poison_values))) == NULL) {
            fprintf(stderr, "state-fork setup failure: selected mutation field unavailable: %s\n",
                state_fork_mutant_field);
            free(target_final); free(source_final); free(saved);
            gbb_destroy(target); gbb_destroy(source); gbb_destroy(baseline);
            return 2;
        }
        for (size_t i = 0u; i < mutant_field_count; ++i) {
            if (!state_host_value(target, mutated_field, i, &mutant_poison_values[i])) {
                fprintf(stderr, "state-fork setup failure: poison readback failed: %s index=%zu\n",
                    state_fork_mutant_field, i);
                free(mutant_poison_values);
                free(target_final); free(source_final); free(saved);
                gbb_destroy(target); gbb_destroy(source); gbb_destroy(baseline);
                return 2;
            }
        }
    }
#endif
    const uint8_t old_rumble_raw = target->cart.rumble_on;
    if (!copy_battery(target, &old_battery, &old_battery_size, &old_battery_status) ||
        !copy_rumble(target, &old_rumble_status, &old_rumble_level,
                     &old_rumble_changes)) {
        fprintf(stderr, "state-fork setup failure: pre-load observer projection: %s\n", case_id);
#ifdef GBB_STATE_FORK_MUTANT
        free(mutant_poison_values);
#endif
        free(old_battery); free(target_final); free(source_final); free(saved);
        gbb_destroy(target); gbb_destroy(source);
        gbb_destroy(baseline);
        return 2;
    }
#ifdef GBB_STATE_FORK_MUTANT
    if (state_fork_mutant_field != NULL) {
        state_fork_mutant_assignment_skips = 0u;
        state_fork_mutant_armed = 1;
    }
#endif
    const gbb_error loaded = gbb_load_state(target, saved, state_size);
#ifdef GBB_STATE_FORK_MUTANT
    state_fork_mutant_armed = 0;
#endif
    if (loaded != GBB_OK) {
        fprintf(stderr, "state-fork load failure: %s error=%d\n", case_id, (int)loaded);
#ifdef GBB_STATE_FORK_MUTANT
        free(mutant_poison_values);
#endif
        free(old_battery); free(target_final); free(source_final); free(saved);
        gbb_destroy(target); gbb_destroy(source);
        gbb_destroy(baseline);
        return 1;
    }
#ifdef GBB_STATE_FORK_MUTANT
    if (state_fork_mutant_field != NULL) {
        size_t distinct_values = 0u;
        int retained_poison = 1;
        for (size_t i = 0u; i < mutant_field_count; ++i) {
            uint64_t expected = 0u, actual = 0u;
            if (!state_host_value(source, mutated_field, i, &expected) ||
                !state_host_value(target, mutated_field, i, &actual)) {
                retained_poison = 0;
                break;
            }
            if (actual != mutant_poison_values[i]) retained_poison = 0;
            if (expected != actual) ++distinct_values;
        }
        if (state_fork_mutant_assignment_skips != mutant_field_count ||
            !retained_poison || distinct_values == 0u) {
            fprintf(stderr, "state-fork setup failure: field omission proof failed: %s skipped=%zu count=%zu retained=%d distinct=%zu\n",
                state_fork_mutant_field, state_fork_mutant_assignment_skips,
                mutant_field_count, retained_poison, distinct_values);
            free(mutant_poison_values);
            free(old_battery); free(target_final); free(source_final); free(saved);
            gbb_destroy(target); gbb_destroy(source); gbb_destroy(baseline);
            return 2;
        }
        printf("state-fork mutation-applied field=%s case=%s skipped_assignments=%zu field_count=%zu retained_values=%d distinct_values=%zu\n",
            state_fork_mutant_field, case_id, state_fork_mutant_assignment_skips,
            mutant_field_count, retained_poison, distinct_values);
        free(mutant_poison_values);
    }
#endif
    const gbb_error post_load_save_status =
        gbb_save_state(target, target_final, state_size);
    if (post_load_save_status != GBB_OK) {
#ifdef GBB_STATE_FORK_MUTANT
        if (state_fork_mutant_field != NULL) {
            fprintf(stderr, "state-fork discrepancy case=%s observation=post-load-canonical-save-rejected field=%s error=%d\n",
                case_id, state_fork_mutant_field, (int)post_load_save_status);
            printf("state-fork semantic-stop kind=post-load-canonical-save-rejected case=%s no-continuation=1\n",
                case_id);
            fprintf(stderr, "state-fork mismatch: named public canonical-save rejection case=%s field=%s\n",
                case_id, state_fork_mutant_field);
            free(old_battery); free(target_final); free(source_final); free(saved);
            gbb_destroy(target); gbb_destroy(source); gbb_destroy(baseline);
            return 1;
        }
#endif
        fprintf(stderr, "state-fork setup failure: public canonical save rejected restored target: %s error=%d\n",
            case_id, (int)post_load_save_status);
        free(old_battery); free(target_final); free(source_final); free(saved);
        gbb_destroy(target); gbb_destroy(source); gbb_destroy(baseline);
        return 2;
    }
    const int post_load_canonical_equal = post_load_save_status == GBB_OK &&
        memcmp(saved, target_final, state_size) == 0;
    if (!post_load_canonical_equal)
        fprintf(stderr, "state-fork discrepancy case=%s observation=post-load-canonical-state-bytes\n",
            case_id);

    uint8_t *new_battery = NULL;
    size_t new_battery_size = 0u;
    gbb_error new_battery_status = GBB_OK;
    gbb_error new_rumble_status = GBB_OK;
    uint8_t new_rumble_level = 0u;
    uint64_t new_rumble_changes = 0u;
    if (!copy_battery(target, &new_battery, &new_battery_size, &new_battery_status) ||
        !copy_rumble(target, &new_rumble_status, &new_rumble_level,
                     &new_rumble_changes)) {
        fprintf(stderr, "state-fork observer failure: %s\n", case_id);
        free(new_battery); free(old_battery); free(target_final); free(source_final); free(saved);
        gbb_destroy(target); gbb_destroy(source);
        gbb_destroy(baseline);
        return 1;
    }
    const int battery_changed = old_battery_status != new_battery_status ||
        old_battery_size != new_battery_size ||
        (old_battery_size != 0u && memcmp(old_battery, new_battery, old_battery_size) != 0);
    const uint64_t expected_battery_generation = 11u + (battery_changed ? 1u : 0u);
    const uint64_t expected_rumble_changes = 17u +
        (old_rumble_raw != source->cart.rumble_on ? 1u : 0u);
    if (target->battery_generation != expected_battery_generation)
        fprintf(stderr, "state-fork discrepancy case=%s observation=battery-observer-counter\n", case_id);
    if (target->cart.rumble_changes != expected_rumble_changes)
        fprintf(stderr, "state-fork discrepancy case=%s observation=rumble-observer-counter\n", case_id);
    const int immediate_observers_equal =
        target->battery_generation == expected_battery_generation &&
        target->cart.rumble_changes == expected_rumble_changes;
    if (!immediate_observers_equal) {
        fprintf(stderr, "state-fork mismatch: observer-delta case=%s battery=%llu expected=%llu rumble=%llu expected=%llu\n",
            case_id, (unsigned long long)target->battery_generation,
            (unsigned long long)expected_battery_generation,
            (unsigned long long)target->cart.rumble_changes,
            (unsigned long long)expected_rumble_changes);
    }
    const uint64_t source_battery_base = source->battery_generation;
    const uint64_t target_battery_base = target->battery_generation;
    const uint64_t source_rumble_base = source->cart.rumble_changes;
    const uint64_t target_rumble_base = target->cart.rumble_changes;
    (void)source_battery_before;
    (void)source_rumble_before;

    printf("state-fork continuation-start case=%s\n", case_id);
    int equal = immediate_observers_equal;
    const uint64_t future_budgets[] = {UINT64_C(70117), UINT64_C(70331)};
    for (size_t slice = 0u; slice < sizeof(future_budgets) / sizeof(future_budgets[0]); ++slice) {
        gbb_audio_frame source_audio[FORK_AUDIO_CAPACITY], target_audio[FORK_AUDIO_CAPACITY];
        size_t source_count = 0u, target_count = 0u;
        const gbb_run_result source_run = gbb_run_audio(source, future_budgets[slice],
            source_audio, FORK_AUDIO_CAPACITY, &source_count);
        const gbb_run_result target_run = gbb_run_audio(target, future_budgets[slice],
            target_audio, FORK_AUDIO_CAPACITY, &target_count);
        const int run_equal = same_run(source_run, target_run);
        const int pcm_equal = source_count == target_count &&
            memcmp(source_audio, target_audio, source_count * sizeof(source_audio[0])) == 0;
        const int frame_equal = copy_frame_equal(source, target, profile);
        const int output_equal = run_equal && pcm_equal && frame_equal;
        equal = equal && output_equal;
        if (!run_equal) fprintf(stderr, "state-fork discrepancy case=%s observation=run-result\n", case_id);
        if (!pcm_equal) fprintf(stderr, "state-fork discrepancy case=%s observation=pcm\n", case_id);
        if (!frame_equal) fprintf(stderr, "state-fork discrepancy case=%s observation=frame-and-metadata\n", case_id);
        if (!output_equal) fprintf(stderr,
            "state-fork mismatch: immediate case=%s slice=%zu run=%d pcm=%d frame=%d counts=%zu/%zu consumed=%llu/%llu reason=%d/%d\n",
            case_id, slice, run_equal, pcm_equal, frame_equal, source_count,
            target_count, (unsigned long long)source_run.consumed_half_dots,
            (unsigned long long)target_run.consumed_half_dots,
            (int)source_run.reason, (int)target_run.reason);
        uint8_t *source_battery = NULL, *target_battery = NULL;
        size_t source_battery_size = 0u, target_battery_size = 0u;
        gbb_error source_battery_status = GBB_OK, target_battery_status = GBB_OK;
        gbb_error source_rumble_status = GBB_OK, target_rumble_status = GBB_OK;
        uint8_t source_rumble = 0u, target_rumble = 0u;
        uint64_t source_rumble_changes = 0u, target_rumble_changes = 0u;
        uint64_t source_battery_generation = 0u, target_battery_generation = 0u;
        int projection_equal = copy_battery(source, &source_battery, &source_battery_size,
                                      &source_battery_status) &&
            copy_battery(target, &target_battery, &target_battery_size,
                         &target_battery_status) &&
            source_battery_status == target_battery_status &&
            source_battery_size == target_battery_size &&
            (source_battery_size == 0u ||
             memcmp(source_battery, target_battery, source_battery_size) == 0) &&
            copy_rumble(source, &source_rumble_status, &source_rumble,
                        &source_rumble_changes) &&
            copy_rumble(target, &target_rumble_status, &target_rumble,
                        &target_rumble_changes) &&
            source_rumble_status == target_rumble_status &&
            (source_rumble_status != GBB_OK || source_rumble == target_rumble);
        if (projection_equal && source_battery_status == GBB_OK) {
            projection_equal = gbb_battery_generation(source, &source_battery_generation) == GBB_OK &&
                gbb_battery_generation(target, &target_battery_generation) == GBB_OK &&
                observer_delta(source_battery_base, source_battery_generation) ==
                    observer_delta(target_battery_base, target_battery_generation);
        }
        if (projection_equal && source_rumble_status == GBB_OK) {
            projection_equal = observer_delta(source_rumble_base, source_rumble_changes) ==
                observer_delta(target_rumble_base, target_rumble_changes);
        }
        if (!projection_equal) fprintf(stderr,
            "state-fork mismatch: projections case=%s slice=%zu battery=%d rumble=%d local=%llu/%llu,%llu/%llu\n",
            case_id, slice, source_battery_status == target_battery_status &&
                source_battery_size == target_battery_size,
            source_rumble_status == target_rumble_status && source_rumble == target_rumble,
            (unsigned long long)(source_battery_status == GBB_OK ? observer_delta(source_battery_base, source_battery_generation) : 0u),
            (unsigned long long)(target_battery_status == GBB_OK ? observer_delta(target_battery_base, target_battery_generation) : 0u),
            (unsigned long long)(source_rumble_status == GBB_OK ? observer_delta(source_rumble_base, source_rumble_changes) : 0u),
            (unsigned long long)(target_rumble_status == GBB_OK ? observer_delta(target_rumble_base, target_rumble_changes) : 0u));
        if (!projection_equal) {
            const int battery_projection_equal = source_battery_status == target_battery_status &&
                source_battery_size == target_battery_size &&
                (source_battery_size == 0u ||
                 memcmp(source_battery, target_battery, source_battery_size) == 0);
            const int rumble_projection_equal = source_rumble_status == target_rumble_status &&
                (source_rumble_status != GBB_OK || source_rumble == target_rumble);
            const int battery_delta_equal = source_battery_status != GBB_OK ||
                observer_delta(source_battery_base, source_battery_generation) ==
                observer_delta(target_battery_base, target_battery_generation);
            const int rumble_delta_equal = source_rumble_status != GBB_OK ||
                observer_delta(source_rumble_base, source_rumble_changes) ==
                observer_delta(target_rumble_base, target_rumble_changes);
            if (!battery_projection_equal || !battery_delta_equal)
                fprintf(stderr, "state-fork discrepancy case=%s observation=battery-projection-or-generation-delta\n", case_id);
            if (!rumble_projection_equal || !rumble_delta_equal)
                fprintf(stderr, "state-fork discrepancy case=%s observation=rumble-line-or-counter-delta\n", case_id);
        }
        equal = equal && projection_equal;
        free(target_battery); free(source_battery);
    }

    const gbb_error final_source_save = gbb_save_state(source, source_final, state_size);
    const gbb_error final_target_save = gbb_save_state(target, target_final, state_size);
    const int final_bytes_equal = final_source_save == GBB_OK && final_target_save == GBB_OK &&
        memcmp(source_final, target_final, state_size) == 0;
    if (!final_bytes_equal && final_source_save == GBB_OK && final_target_save == GBB_OK) {
        const size_t fields = sizeof(STATE_FIELDS) / sizeof(STATE_FIELDS[0]);
        for (size_t f = 0u; f < fields; ++f) {
            const size_t count = state_field_count_for_instance(source, &STATE_FIELDS[f]);
            size_t differing_values = 0u, first_index = 0u;
            uint64_t first_source = 0u, first_target = 0u;
            for (size_t i = 0u; i < count; ++i) {
                uint64_t left = 0u, right = 0u;
                if (state_host_value(source, &STATE_FIELDS[f], i, &left) &&
                    state_host_value(target, &STATE_FIELDS[f], i, &right) && left != right) {
                    if (differing_values == 0u) {
                        first_index = i;
                        first_source = left;
                        first_target = right;
                    }
                    ++differing_values;
                }
            }
            if (differing_values != 0u)
                fprintf(stderr, "state-fork canonical-field-difference id=%s index=%zu source=%016llx target=%016llx differing_values=%zu\n",
                    STATE_FIELDS[f].path, first_index, (unsigned long long)first_source,
                    (unsigned long long)first_target, differing_values);
        }
    }
    const int final_saved = final_bytes_equal;
    if (!final_bytes_equal)
        fprintf(stderr, "state-fork discrepancy case=%s observation=final-canonical-state-bytes\n", case_id);
    if (!final_saved) fprintf(stderr, "state-fork mismatch: final canonical bytes case=%s source_status=%d target_status=%d\n",
        case_id, (int)final_source_save, (int)final_target_save);
    equal = equal && post_load_canonical_equal && final_saved;
    if (!equal) fprintf(stderr, "state-fork mismatch: canonical-state-bytes/output case=%s\n", case_id);
    else printf("state-fork pass case=%s profile=%u mode=%u state_bytes=%zu\n",
        case_id, (unsigned)profile, (unsigned)source->exec_mode, state_size);

    free(new_battery); free(old_battery); free(target_final); free(source_final); free(saved);
    gbb_destroy(target);
    gbb_destroy(baseline);
    gbb_destroy(source);
    return equal ? 0 : 1;
}

static int create_rom_instance(const uint8_t *rom, size_t rom_size,
                               gbb_instance **out_instance) {
    *out_instance = NULL;
    if (gbb_create(GBB_PROFILE_DMG_CPU_B, out_instance) != GBB_OK ||
        gbb_load_rom(*out_instance, rom, rom_size) != GBB_OK) {
        gbb_destroy(*out_instance);
        *out_instance = NULL;
        return 0;
    }
    return 1;
}

static int accumulate_slice(gbb_instance *instance, uint64_t budget,
                            gbb_audio_frame actual[FORK_AUDIO_CAPACITY],
                            size_t *actual_count, uint64_t *consumed) {
    gbb_audio_frame part[FORK_AUDIO_CAPACITY];
    size_t part_count = 0u;
    const gbb_run_result result = gbb_run_audio(instance, budget, part,
        FORK_AUDIO_CAPACITY, &part_count);
    if (result.reason == GBB_STOP_INVALID_STATE ||
        part_count > FORK_AUDIO_CAPACITY - *actual_count) return 0;
    memcpy(actual + *actual_count, part, part_count * sizeof(part[0]));
    *actual_count += part_count;
    *consumed = result.consumed_half_dots;
    return 1;
}

static int state_object_window_slice_invariance(void) {
    uint8_t *object_rom = NULL, *window_rom = NULL;
    size_t object_rom_size = 0u, window_rom_size = 0u;
    if (!generated_rom("dmg_object_overlap", &object_rom, &object_rom_size) ||
        !generated_rom("dmg_window_history", &window_rom, &window_rom_size)) {
        free(window_rom); free(object_rom);
        return 2;
    }
    gbb_instance *object_whole = NULL, *object_sliced = NULL;
    gbb_instance *window_whole = NULL, *window_sliced = NULL;
    const int created = create_rom_instance(object_rom, object_rom_size, &object_whole) &&
        create_rom_instance(object_rom, object_rom_size, &object_sliced) &&
        create_rom_instance(window_rom, window_rom_size, &window_whole) &&
        create_rom_instance(window_rom, window_rom_size, &window_sliced);
    free(window_rom); free(object_rom);
    if (!created) {
        gbb_destroy(window_sliced); gbb_destroy(window_whole);
        gbb_destroy(object_sliced); gbb_destroy(object_whole);
        return 2;
    }
    gbb_audio_frame object_expected[FORK_AUDIO_CAPACITY], object_actual[FORK_AUDIO_CAPACITY];
    gbb_audio_frame window_expected[FORK_AUDIO_CAPACITY], window_actual[FORK_AUDIO_CAPACITY];
    size_t object_expected_count = 0u, object_actual_count = 0u;
    size_t window_expected_count = 0u, window_actual_count = 0u;
    const uint64_t total = UINT64_C(140440);
    const gbb_run_result object_run = gbb_run_audio(object_whole, total,
        object_expected, FORK_AUDIO_CAPACITY, &object_expected_count);
    const gbb_run_result window_run = gbb_run_audio(window_whole, total,
        window_expected, FORK_AUDIO_CAPACITY, &window_expected_count);
    const uint64_t object_cuts[] = {1u, 7u, 16381u};
    const uint64_t window_cuts[] = {1u, 7u, 16381u};
    uint64_t object_left = total, window_left = total;
    int sliced_ok = 1;
    for (size_t i = 0u; i < sizeof(object_cuts) / sizeof(object_cuts[0]); ++i) {
        const uint64_t object_budget = object_cuts[i] < object_left
            ? object_cuts[i] : object_left;
        const uint64_t window_budget = window_cuts[i] < window_left
            ? window_cuts[i] : window_left;
        uint64_t object_consumed = 0u, window_consumed = 0u;
        if (!accumulate_slice(object_sliced, object_budget, object_actual,
                              &object_actual_count, &object_consumed) ||
            !accumulate_slice(window_sliced, window_budget, window_actual,
                              &window_actual_count, &window_consumed) ||
            object_consumed > object_left || window_consumed > window_left) {
            sliced_ok = 0;
            break;
        }
        object_left -= object_consumed;
        window_left -= window_consumed;
    }
    while (sliced_ok && object_left != 0u) {
        uint64_t consumed = 0u;
        sliced_ok = accumulate_slice(object_sliced, object_left, object_actual,
                                     &object_actual_count, &consumed) &&
            consumed != 0u && consumed <= object_left;
        object_left -= sliced_ok ? consumed : 0u;
    }
    while (sliced_ok && window_left != 0u) {
        uint64_t consumed = 0u;
        sliced_ok = accumulate_slice(window_sliced, window_left, window_actual,
                                     &window_actual_count, &consumed) &&
            consumed != 0u && consumed <= window_left;
        window_left -= sliced_ok ? consumed : 0u;
    }
    size_t object_state_size = 0u, window_state_size = 0u;
    uint8_t *object_a = NULL, *object_b = NULL, *window_a = NULL, *window_b = NULL;
    const int object_audio_equal = object_expected_count == object_actual_count &&
        memcmp(object_expected, object_actual,
               object_expected_count * sizeof(object_expected[0])) == 0;
    const int window_audio_equal = window_expected_count == window_actual_count &&
        memcmp(window_expected, window_actual,
               window_expected_count * sizeof(window_expected[0])) == 0;
    const int object_frame_equal = copy_frame_equal(object_whole, object_sliced,
        GBB_PROFILE_DMG_CPU_B);
    const int window_frame_equal = copy_frame_equal(window_whole, window_sliced,
        GBB_PROFILE_DMG_CPU_B);
    int object_state_equal = 0, window_state_equal = 0;
    if (gbb_state_size(object_whole, &object_state_size) == GBB_OK &&
        gbb_state_size(window_whole, &window_state_size) == GBB_OK &&
        (object_a = (uint8_t *)malloc(object_state_size)) != NULL &&
        (object_b = (uint8_t *)malloc(object_state_size)) != NULL &&
        (window_a = (uint8_t *)malloc(window_state_size)) != NULL &&
        (window_b = (uint8_t *)malloc(window_state_size)) != NULL &&
        gbb_save_state(object_whole, object_a, object_state_size) == GBB_OK &&
        gbb_save_state(object_sliced, object_b, object_state_size) == GBB_OK &&
        gbb_save_state(window_whole, window_a, window_state_size) == GBB_OK &&
        gbb_save_state(window_sliced, window_b, window_state_size) == GBB_OK) {
        object_state_equal = memcmp(object_a, object_b, object_state_size) == 0;
        window_state_equal = memcmp(window_a, window_b, window_state_size) == 0;
    }
    const int equal = sliced_ok && object_run.consumed_half_dots == total &&
        window_run.consumed_half_dots == total && object_audio_equal &&
        window_audio_equal && object_frame_equal && window_frame_equal &&
        object_state_equal && window_state_equal &&
        object_whole->time_half_dots == object_sliced->time_half_dots &&
        window_whole->time_half_dots == window_sliced->time_half_dots;
    free(window_b); free(window_a); free(object_b); free(object_a);
    gbb_destroy(window_sliced); gbb_destroy(window_whole);
    gbb_destroy(object_sliced); gbb_destroy(object_whole);
    if (!equal) fprintf(stderr,
        "state-slice-invariance object/window mismatch sliced=%d runs=%llu/%llu audio=%zu/%zu:%d,%zu/%zu:%d frames=%d/%d states=%d/%d\n",
        sliced_ok, (unsigned long long)object_run.consumed_half_dots,
        (unsigned long long)window_run.consumed_half_dots,
        object_expected_count, object_actual_count, object_audio_equal,
        window_expected_count, window_actual_count, window_audio_equal,
        object_frame_equal, window_frame_equal, object_state_equal, window_state_equal);
    return equal ? 0 : 1;
}

static int state_slice_invariance(void) {
    static const uint8_t loop_rom[0x8000] = {
        [0x100] = 0xC3u, [0x101] = 0x00u, [0x102] = 0x02u,
        [0x200] = 0x00u, [0x201] = 0x18u, [0x202] = 0xFDu
    };
    uint8_t rom[sizeof(loop_rom)];
    memcpy(rom, loop_rom, sizeof(rom));
    uint8_t checksum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i) checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14Du] = checksum;
    gbb_instance *whole = NULL, *sliced = NULL;
    if (gbb_create(GBB_PROFILE_DMG_CPU_B, &whole) != GBB_OK ||
        gbb_load_rom(whole, rom, sizeof(rom)) != GBB_OK ||
        gbb_create(GBB_PROFILE_DMG_CPU_B, &sliced) != GBB_OK ||
        gbb_load_rom(sliced, rom, sizeof(rom)) != GBB_OK) {
        gbb_destroy(sliced); gbb_destroy(whole);
        return 2;
    }
    gbb_audio_frame expected[FORK_AUDIO_CAPACITY], actual[FORK_AUDIO_CAPACITY];
    size_t expected_count = 0u, actual_count = 0u;
    const uint64_t total = UINT64_C(140448);
    const gbb_run_result expected_run = gbb_run_audio(whole, total, expected,
        FORK_AUDIO_CAPACITY, &expected_count);
    const uint64_t cuts[] = {1u, 7u, 16381u, 32769u, 81919u};
    uint64_t left = total;
    for (size_t i = 0u; i < sizeof(cuts) / sizeof(cuts[0]) && left != 0u; ++i) {
        const uint64_t budget = cuts[i] < left ? cuts[i] : left;
        gbb_audio_frame part[FORK_AUDIO_CAPACITY];
        size_t part_count = 0u;
        const gbb_run_result part_result = gbb_run_audio(sliced, budget, part,
            FORK_AUDIO_CAPACITY, &part_count);
        if (part_result.reason == GBB_STOP_INVALID_STATE ||
            part_count > FORK_AUDIO_CAPACITY - actual_count) {
            gbb_destroy(sliced); gbb_destroy(whole);
            return 1;
        }
        memcpy(actual + actual_count, part, part_count * sizeof(part[0]));
        actual_count += part_count;
        left -= part_result.consumed_half_dots;
        if (part_result.consumed_half_dots == 0u) break;
    }
    if (left != 0u) {
        gbb_audio_frame tail[FORK_AUDIO_CAPACITY];
        size_t tail_count = 0u;
        const gbb_run_result tail_result = gbb_run_audio(sliced, left, tail,
            FORK_AUDIO_CAPACITY, &tail_count);
        if (tail_result.consumed_half_dots != left ||
            tail_count > FORK_AUDIO_CAPACITY - actual_count) {
            gbb_destroy(sliced); gbb_destroy(whole);
            return 1;
        }
        memcpy(actual + actual_count, tail, tail_count * sizeof(tail[0]));
        actual_count += tail_count;
    }
    size_t state_size = 0u;
    uint8_t *a = NULL, *b = NULL;
    const int loop_ok = expected_run.consumed_half_dots == total &&
        gbb_state_size(whole, &state_size) == GBB_OK &&
        gbb_state_size(sliced, &state_size) == GBB_OK &&
        (a = (uint8_t *)malloc(state_size)) != NULL &&
        (b = (uint8_t *)malloc(state_size)) != NULL &&
        gbb_save_state(whole, a, state_size) == GBB_OK &&
        gbb_save_state(sliced, b, state_size) == GBB_OK &&
        expected_count == actual_count &&
        memcmp(expected, actual, expected_count * sizeof(expected[0])) == 0 &&
        memcmp(a, b, state_size) == 0;
    free(b); free(a);
    gbb_destroy(sliced); gbb_destroy(whole);
    const int object_window_ok = state_object_window_slice_invariance() == 0;
    const int ok = loop_ok && object_window_ok;
    if (!ok) fputs("state-slice-invariance mismatch\n", stderr);
    else puts("state-slice-invariance pass property=loop-object-window slice=small-odd interleaved=distinct-instances");
    return ok ? 0 : 1;
}

/* A frame-bounded run must reach the same serialized native state at the same
 * emulated time as one plain gbb_run. The planted control advances past the
 * boundary and must change the bytes; the smallest advance the public run API
 * can express is one instruction, because runs stop only at instruction
 * boundaries (a half-dot is below that granularity). */

static int create_loaded_instance(gbb_profile profile, const uint8_t *rom, size_t rom_size,
                                  gbb_instance **out_instance) {
    *out_instance = NULL;
    if (gbb_create(profile, out_instance) != GBB_OK) return 0;
    if (gbb_load_rom(*out_instance, rom, rom_size) != GBB_OK) {
        gbb_destroy(*out_instance);
        *out_instance = NULL;
        return 0;
    }
    return 1;
}

static int run_frames_to_time(gbb_instance *instance, uint64_t target,
                              int *out_saw_frame_complete) {
    gbb_audio_frame frames[FORK_AUDIO_CAPACITY];
    uint64_t now = 0u;
    *out_saw_frame_complete = 0;
    while (now < target) {
        size_t count = 0u;
        const gbb_run_result result = gbb_run_audio_frame(instance, target - now,
            frames, FORK_AUDIO_CAPACITY, &count);
        if (result.reason == GBB_STOP_FRAME_COMPLETE) *out_saw_frame_complete = 1;
        if (result.reason != GBB_STOP_FRAME_COMPLETE &&
            result.reason != GBB_STOP_BUDGET) return 0;
        if (result.consumed_half_dots == 0u) return 0;
        now += result.consumed_half_dots;
    }
    return now == target;
}

static int save_instance_state(gbb_instance *instance, uint8_t **out_bytes,
                               size_t *out_size) {
    *out_bytes = NULL;
    *out_size = 0u;
    if (gbb_state_size(instance, out_size) != GBB_OK || *out_size == 0u) return 0;
    *out_bytes = (uint8_t *)malloc(*out_size);
    if (*out_bytes == NULL) return 0;
    if (gbb_save_state(instance, *out_bytes, *out_size) != GBB_OK) {
        free(*out_bytes);
        *out_bytes = NULL;
        return 0;
    }
    return 1;
}

static int state_frame_complete_same_time(void) {
    uint8_t rom[GENERATED_APU_ROM_SIZE];
    build_generated_apu_rom(rom);
    gbb_instance *probe = NULL, *reference = NULL, *framed = NULL, *ahead = NULL;
    gbb_audio_frame frames[FORK_AUDIO_CAPACITY];
    uint8_t *reference_bytes = NULL, *framed_bytes = NULL, *ahead_bytes = NULL;
    size_t reference_size = 0u, framed_size = 0u, ahead_size = 0u;
    uint64_t boundary = 0u;
    int saw_frame_complete = 0;
    int ok = 0;
    if (!create_loaded_instance(GBB_PROFILE_DMG_CPU_B, rom, sizeof(rom), &probe))
        goto done;
    size_t probe_count = 0u;
    const gbb_run_result probe_result = gbb_run_audio_frame(probe,
        UINT64_C(2) * UINT64_C(140448), frames, FORK_AUDIO_CAPACITY, &probe_count);
    if (probe_result.reason != GBB_STOP_FRAME_COMPLETE ||
        probe_result.consumed_half_dots == 0u) {
        fprintf(stderr, "frame-complete probe failed: reason=%d consumed=%llu\n",
            (int)probe_result.reason, (unsigned long long)probe_result.consumed_half_dots);
        goto done;
    }
    boundary = probe_result.consumed_half_dots;
    if (!create_loaded_instance(GBB_PROFILE_DMG_CPU_B, rom, sizeof(rom), &reference))
        goto done;
    const gbb_run_result whole = gbb_run(reference, boundary, NULL, 0u);
    if (whole.reason != GBB_STOP_BUDGET || whole.consumed_half_dots != boundary) {
        fprintf(stderr, "frame-complete reference run failed: reason=%d consumed=%llu\n",
            (int)whole.reason, (unsigned long long)whole.consumed_half_dots);
        goto done;
    }
    if (!create_loaded_instance(GBB_PROFILE_DMG_CPU_B, rom, sizeof(rom), &framed) ||
        !run_frames_to_time(framed, boundary, &saw_frame_complete) ||
        !saw_frame_complete) {
        fputs("frame-complete framed run failed\n", stderr);
        goto done;
    }
    if (!save_instance_state(reference, &reference_bytes, &reference_size) ||
        !save_instance_state(framed, &framed_bytes, &framed_size)) {
        fputs("frame-complete save failed\n", stderr);
        goto done;
    }
    if (reference_size != framed_size ||
        memcmp(reference_bytes, framed_bytes, reference_size) != 0) {
        fputs("frame-complete same-time state differs\n", stderr);
        goto done;
    }
    if (!create_loaded_instance(GBB_PROFILE_DMG_CPU_B, rom, sizeof(rom), &ahead) ||
        !run_frames_to_time(ahead, boundary, &saw_frame_complete)) {
        fputs("frame-complete control setup failed\n", stderr);
        goto done;
    }
    const gbb_run_result advance = gbb_run(ahead, UINT64_C(48), NULL, 0u);
    if (advance.consumed_half_dots == 0u ||
        !save_instance_state(ahead, &ahead_bytes, &ahead_size) ||
        (ahead_size == framed_size &&
         memcmp(ahead_bytes, framed_bytes, framed_size) == 0)) {
        fputs("frame-complete post-boundary control did not change the bytes\n", stderr);
        goto done;
    }
    printf("PASS state-frame-complete-same-time boundary=%llu control_advance=%llu\n",
        (unsigned long long)boundary, (unsigned long long)advance.consumed_half_dots);
    ok = 1;
done:
    free(ahead_bytes); free(framed_bytes); free(reference_bytes);
    gbb_destroy(ahead); gbb_destroy(framed); gbb_destroy(reference); gbb_destroy(probe);
    return ok ? 0 : 1;
}

/* A machine that never completes a frame must still return inside the caller's
 * budget. One frame plus 48 half-dots covers the whole-instruction overshoot
 * the frame-bounded run allows, so a hang or an unbounded loop fails here. */
static int state_frame_complete_bounded_case(const char *name, const uint8_t *rom,
                                             size_t rom_size) {
    const uint64_t budget = UINT64_C(140448) + UINT64_C(48);
    gbb_instance *instance = NULL;
    gbb_audio_frame frames[FORK_AUDIO_CAPACITY];
    size_t count = 0u;
    if (!create_loaded_instance(GBB_PROFILE_DMG_CPU_B, rom, rom_size, &instance)) {
        fprintf(stderr, "frame-complete bounded setup failed: %s\n", name);
        return 0;
    }
    const gbb_run_result result = gbb_run_audio_frame(instance, budget,
        frames, FORK_AUDIO_CAPACITY, &count);
    const int allowed = result.reason == GBB_STOP_BUDGET ||
        result.reason == GBB_STOP_STOPPED ||
        result.reason == GBB_STOP_HALTED_IDLE ||
        result.reason == GBB_STOP_NO_PROGRESS;
    const int ok = result.reason != GBB_STOP_FRAME_COMPLETE &&
        result.consumed_half_dots > 0u && result.consumed_half_dots <= budget && allowed;
    if (!ok)
        fprintf(stderr, "frame-complete bounded case failed: %s reason=%d consumed=%llu\n",
            name, (int)result.reason, (unsigned long long)result.consumed_half_dots);
    else
        printf("PASS state-frame-complete-%s consumed=%llu reason=%d\n",
            name, (unsigned long long)result.consumed_half_dots, (int)result.reason);
    gbb_destroy(instance);
    return ok;
}

static int state_frame_complete_bounded_cases(void) {
    uint8_t lcd_off[GENERATED_BUS_ROM_SIZE], halt_idle[GENERATED_BUS_ROM_SIZE],
            stop[GENERATED_BUS_ROM_SIZE];
    build_generated_lcd_off_rom(lcd_off);
    build_generated_halt_idle_rom(halt_idle);
    build_generated_stop_rom(stop);
    int ok = state_frame_complete_bounded_case("lcd-off", lcd_off, sizeof(lcd_off));
    ok = state_frame_complete_bounded_case("stop", stop, sizeof(stop)) && ok;
    ok = state_frame_complete_bounded_case("halt", halt_idle, sizeof(halt_idle)) && ok;
    return ok;
}

int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "state_slice_invariance") == 0)
        return state_slice_invariance();
    if (argc == 2 && strcmp(argv[1], "state_frame_complete_same_time") == 0) {
        const int same_time_ok = state_frame_complete_same_time() == 0;
        const int bounded_ok = state_frame_complete_bounded_cases() != 0;
        return same_time_ok && bounded_ok ? 0 : 1;
    }
    if (argc >= 5 && strcmp(argv[1], "case") == 0) {
        uint64_t prefix_budget = UINT64_C(140448);
        for (int arg = 5; arg < argc; ++arg) {
            if (strcmp(argv[arg], "--budget") == 0 && arg + 1 < argc) {
                uint64_t value = 0u;
                const char *digits = argv[++arg];
                if (*digits == '\0') return 2;
                for (; *digits != '\0'; ++digits) {
                    if (*digits < '0' || *digits > '9') return 2;
                    const uint64_t digit = (uint64_t)(*digits - '0');
                    if (value > (UINT64_MAX - digit) / 10u) return 2;
                    value = value * 10u + digit;
                }
                if (value == 0u) return 2;
                prefix_budget = value;
            }
#ifdef GBB_STATE_FORK_MUTANT
            else if (strcmp(argv[arg], "--mutant") == 0 && arg + 1 < argc &&
                     state_fork_mutant_field == NULL) {
                state_fork_mutant_field = argv[++arg];
            }
#endif
            else return 2;
        }
        const gbb_profile profile = strcmp(argv[4], "cgb") == 0
            ? GBB_PROFILE_CGB_CPU_E : GBB_PROFILE_DMG_CPU_B;
        if (strcmp(argv[4], "cgb") != 0 && strcmp(argv[4], "dmg") != 0) return 2;
        return state_fork_case(argv[2], argv[3], profile, prefix_budget);
    }
    if (argc >= 4 && strcmp(argv[1], "generated_fields") == 0) {
        const int cgb = strcmp(argv[3], "cgb") == 0;
        if (!cgb && strcmp(argv[3], "dmg") != 0) return 2;
        uint64_t prefix_budget = UINT64_C(140448);
        for (int arg = 4; arg < argc; ++arg) {
            if (strcmp(argv[arg], "--budget") == 0 && arg + 1 < argc) {
                uint64_t value = 0u;
                const char *digits = argv[++arg];
                if (*digits == '\0') return 2;
                for (; *digits != '\0'; ++digits) {
                    if (*digits < '0' || *digits > '9') return 2;
                    const uint64_t digit = (uint64_t)(*digits - '0');
                    if (value > (UINT64_MAX - digit) / 10u) return 2;
                    value = value * 10u + digit;
                }
                if (value == 0u) return 2;
                prefix_budget = value;
            }
#ifdef GBB_STATE_FORK_MUTANT
            else if (strcmp(argv[arg], "--mutant") == 0 && arg + 1 < argc &&
                     state_fork_mutant_field == NULL) {
                state_fork_mutant_field = argv[++arg];
            }
#endif
            else return 2;
        }
        uint8_t *rom = NULL;
        size_t rom_size = 0u;
        if (!generated_rom(argv[2], &rom, &rom_size)) return 2;
        char sha256[65];
        generated_rom_sha256(rom, rom_size, sha256);
        printf("generated-rom id=%s profile=%s size=%zu sha256=%s\n",
            argv[2], cgb ? "cgb" : "dmg", rom_size, sha256);
        free(rom);
        char generated_path[64];
        const int path_size = snprintf(generated_path, sizeof(generated_path),
                                       "@generated/%s", argv[2]);
        if (path_size < 0 || (size_t)path_size >= sizeof(generated_path)) return 2;
        char generated_case_id[96];
        const int id_size = snprintf(generated_case_id, sizeof(generated_case_id),
            "generated:%s:%s", argv[2], cgb ? "cgb" : "dmg");
        if (id_size < 0 || (size_t)id_size >= sizeof(generated_case_id)) return 2;
        return state_fork_case(generated_case_id, generated_path,
            cgb ? GBB_PROFILE_CGB_CPU_E : GBB_PROFILE_DMG_CPU_B, prefix_budget);
    }
    fprintf(stderr, "usage: test_state_fork state_slice_invariance | case ID ROM dmg|cgb [--budget HALF_DOTS] [--mutant FIELD] | generated_fields ID dmg|cgb [--budget HALF_DOTS] [--mutant FIELD]\n");
    return 2;
}
