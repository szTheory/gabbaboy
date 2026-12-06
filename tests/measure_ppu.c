#include "gabbaboy/gabbaboy.h"
#include "../src/core/gabbaboy_test.h"
#include "../src/accept/sha256.c"

#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifndef GBB_PPU_GENERATOR_SHA256
#error "CMake must bind the PPU generator source digest"
#endif
#ifndef GBB_PPU_SOURCE_SHA256
#error "CMake must bind the complete PPU harness source digest"
#endif

#define WORKLOAD_ID "dmg-bg-window-object-v1"
#define ROM_BYTES 32768u
#define PROGRAM_BYTES 8192u
#define WIDTH 160u
#define HEIGHT 144u
#define PIXEL_COUNT (WIDTH * HEIGHT)
#define HALF_DOTS_PER_LINE UINT64_C(912)
#define FRAME_HALF_DOTS (UINT64_C(154) * HALF_DOTS_PER_LINE)
#define VISIBLE_LINES_HALF_DOTS (UINT64_C(144) * HALF_DOTS_PER_LINE)
#define REQUESTED_HALF_DOTS UINT64_C(1000000)
#define RUN_CHUNK_HALF_DOTS UINT64_C(4096)
#define PPU_TRACE_CAPACITY 600000u
#define BUS_TRACE_CAPACITY 80000u
#define FRAME_COUNT 2u
#define EXPECTED_CONSUMED_HALF_DOTS UINT64_C(999992)
#define EXPECTED_LCD_ENABLE_HALF_DOTS UINT64_C(25272)
#define MODE_EVENT 4u
#define LY_EVENT 6u
#define WINDOW_RESTART_EVENT GBB_TEST_PPU_WINDOW_RESTART
#define OBJECT_WAIT_EVENT GBB_TEST_PPU_OBJECT_WAIT
#define OUTPUT_EVENT GBB_TEST_PPU_FETCH_OUTPUT
#define OBJECT_LEFT 24u
#define WINDOW_LEFT 80u
#define OBJECT_HEIGHT 8u
#define OBJECT_WIDTH 8u

/* PPU_WORKLOAD_GENERATOR_BEGIN */
typedef struct guest_program {
    uint8_t bytes[PROGRAM_BYTES];
    size_t size;
} guest_program;

static int emit(guest_program *program, uint8_t byte) {
    if (program->size >= sizeof(program->bytes)) return 0;
    program->bytes[program->size++] = byte;
    return 1;
}

static int emit_bytes(guest_program *program, uint16_t address,
                      const uint8_t *bytes, size_t count) {
    if (!emit(program, 0x21u) || !emit(program, (uint8_t)address) ||
        !emit(program, (uint8_t)(address >> 8))) return 0; /* LD HL,nn */
    for (size_t i = 0u; i < count; ++i)
        if (!emit(program, 0x3Eu) || !emit(program, bytes[i]) ||
            !emit(program, 0x22u)) return 0; /* LD A,n ; LD [HL+],A */
    return 1;
}

static int emit_register(guest_program *program, uint8_t address, uint8_t value) {
    return emit(program, 0x3Eu) && emit(program, value) &&
           emit(program, 0xE0u) && emit(program, address); /* LDH [n],A */
}

static int emit_solid_tile(guest_program *program, uint16_t address, uint8_t color) {
    uint8_t tile[16];
    for (unsigned row = 0u; row < 8u; ++row) {
        tile[row * 2u] = (color & 1u) != 0u ? 0xFFu : 0u;
        tile[row * 2u + 1u] = (color & 2u) != 0u ? 0xFFu : 0u;
    }
    return emit_bytes(program, address, tile, sizeof(tile));
}

static void set_header_checksum(uint8_t rom[ROM_BYTES]) {
    uint8_t checksum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i)
        checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14Du] = checksum;
}

static int build_ppu_cost_rom(uint8_t rom[ROM_BYTES], size_t *program_size,
                              const char *control) {
    guest_program program = {{0}, 0u};
    memset(rom, 0, ROM_BYTES);
    /* Execute authored setup at $0150 after the ordinary cartridge header. */
    rom[0x100u] = 0xC3u;
    rom[0x101u] = 0x50u;
    rom[0x102u] = 0x01u;
    rom[0x134u] = 0xE7u;
    rom[0x147u] = 0x00u; /* ROM only */
    rom[0x148u] = 0x00u; /* 32 KiB */
    rom[0x149u] = 0x00u; /* no external RAM */
    set_header_checksum(rom);

    /* The bootless profile starts deterministically; the guest disables LCD
     * before writing VRAM/OAM and turns it on only after all scene data exists. */
    if (!emit(&program, 0xAFu) || !emit(&program, 0xE0u) || !emit(&program, 0x40u))
        return 0; /* XOR A ; LDH [LCDC],A */

    const uint8_t bg_color = strcmp(control, "blank-bg") == 0 ? 0u : 1u;
    const uint8_t window_color = strcmp(control, "blank-window") == 0 ? 0u : 3u;
    const uint8_t object_color = strcmp(control, "blank-object") == 0 ? 0u : 2u;
    if (!emit_solid_tile(&program, 0x8000u, bg_color) ||
        !emit_solid_tile(&program, 0x8010u, window_color) ||
        !emit_solid_tile(&program, 0x8020u, object_color)) return 0;

    const uint8_t background_row[20] = {0};
    const uint8_t window_row[10] = {
        1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u
    };
    for (unsigned row = 0u; row < 18u; ++row) {
        if (!emit_bytes(&program, (uint16_t)(0x9800u + row * 32u),
                        background_row, sizeof(background_row)) ||
            !emit_bytes(&program, (uint16_t)(0x9C00u + row * 32u),
                        window_row, sizeof(window_row))) return 0;
    }

    uint8_t oam[160] = {0};
    oam[0] = 16u;                       /* screen y=0 */
    oam[1] = (uint8_t)(OBJECT_LEFT + 8u); /* OAM x includes the hardware offset */
    oam[2] = 2u;                        /* solid raw color 2 */
    oam[3] = 0u;                        /* OBJ palette 0, in front of BG */
    if (!emit_bytes(&program, 0xFE00u, oam, sizeof(oam))) return 0;

    if (!emit_register(&program, 0x47u, 0xE4u) || /* identity BGP */
        !emit_register(&program, 0x48u, 0xE4u) || /* identity OBP0 */
        !emit_register(&program, 0x43u, 0u) ||
        !emit_register(&program, 0x42u, 0u) ||
        !emit_register(&program, 0x4Au, 0u) || /* WY=0 */
        !emit_register(&program, 0x4Bu, 87u) || /* WX=87 => left edge x=80 */
        !emit_register(&program, 0x41u, 0u)) return 0;

    uint8_t lcdc = strcmp(control, "lcd-disabled") == 0 ? 0u : 0xF3u;
    if (strcmp(control, "bg-disabled") == 0) lcdc &= (uint8_t)~0x01u;
    if (strcmp(control, "window-disabled") == 0) lcdc &= (uint8_t)~0x20u;
    if (strcmp(control, "object-disabled") == 0) lcdc &= (uint8_t)~0x02u;
    if (!emit_register(&program, 0x40u, lcdc)) return 0;
    /* The steady loop samples the guest-visible STAT and LY registers every
     * 72 half-dots. It writes nothing and stays in ROM for the entire budget. */
    if (!emit(&program, 0xF0u) || !emit(&program, 0x41u) || /* LDH A,[STAT] */
        !emit(&program, 0xF0u) || !emit(&program, 0x44u) || /* LDH A,[LY] */
        !emit(&program, 0x18u) || !emit(&program, 0xFAu)) return 0; /* JR -6 */

    if (program.size > ROM_BYTES - 0x150u) return 0;
    memcpy(rom + 0x150u, program.bytes, program.size);
    *program_size = program.size;
    return 1;
}
/* PPU_WORKLOAD_GENERATOR_END */

typedef struct timing_row {
    uint8_t ly;
    uint8_t next_mode;
    uint64_t mode2_half_dots;
    uint64_t mode3_half_dots;
    uint64_t mode0_half_dots;
    uint64_t next_line_half_dots;
    uint64_t first_output_half_dots;
    uint64_t last_output_half_dots;
    uint32_t stat_mode2_samples;
    uint32_t stat_mode3_samples;
    uint32_t stat_mode0_samples;
    uint32_t ly_samples;
} timing_row;

static uint64_t fnv_byte(uint64_t hash, uint8_t value) {
    return (hash ^ value) * UINT64_C(1099511628211);
}

static uint64_t fnv_u64le(uint64_t hash, uint64_t value) {
    for (unsigned i = 0u; i < 8u; ++i) {
        hash = fnv_byte(hash, (uint8_t)value);
        value >>= 8;
    }
    return hash;
}

static uint64_t digest_pixels(const uint8_t pixels[PIXEL_COUNT]) {
    uint64_t hash = UINT64_C(14695981039346656037);
    for (size_t i = 0u; i < PIXEL_COUNT; ++i) hash = fnv_byte(hash, pixels[i]);
    return hash;
}

static uint64_t digest_timing(const timing_row rows[HEIGHT]) {
    uint64_t hash = UINT64_C(14695981039346656037);
    for (unsigned i = 0u; i < HEIGHT; ++i) {
        const timing_row *row = &rows[i];
        hash = fnv_byte(hash, row->ly);
        hash = fnv_u64le(hash, row->mode2_half_dots);
        hash = fnv_u64le(hash, row->mode3_half_dots);
        hash = fnv_u64le(hash, row->mode0_half_dots);
        hash = fnv_u64le(hash, row->next_line_half_dots);
        hash = fnv_u64le(hash, row->first_output_half_dots);
        hash = fnv_u64le(hash, row->last_output_half_dots);
    }
    return hash;
}

static uint8_t expected_pixel(unsigned x, unsigned y) {
    if (y < OBJECT_HEIGHT && x >= OBJECT_LEFT && x < OBJECT_LEFT + OBJECT_WIDTH)
        return 2u;
    return x >= WINDOW_LEFT ? 3u : 1u;
}

static uint8_t expected_background_fetch(unsigned x) {
    return x >= WINDOW_LEFT ? 3u : 1u;
}

static uint64_t mode3_length(unsigned ly) {
    /* Phase 27's software boundary cases: 336 half-dots baseline, +26 for
     * an x=0-aligned object fetch and +16 for a window restart. The object
     * and window are disjoint here, so their measured software costs add. */
    return (ly < OBJECT_HEIGHT ? UINT64_C(378) : UINT64_C(352));
}

static const gbb_test_bus_event *find_lcd_enable(const gbb_test_bus_event *events,
                                                  size_t count) {
    for (size_t i = 0u; i < count; ++i)
        if (events[i].address == 0xFF40u && events[i].access == 2u &&
            (events[i].value & 0x80u) != 0u) return &events[i];
    return NULL;
}

static unsigned count_ppu_event(const gbb_test_bus_event *events, size_t count,
                                uint16_t address, uint8_t access, uint8_t value,
                                uint64_t time) {
    unsigned found = 0u;
    for (size_t i = 0u; i < count; ++i)
        if (events[i].address == address && events[i].access == access &&
            events[i].value == value && events[i].time_half_dots == time) ++found;
    return found;
}

static int expected_mode(unsigned ly, uint64_t dot, uint64_t transfer_length) {
    if (ly >= HEIGHT) return 1;
    if (dot < 160u) return 2;
    if (dot < 160u + transfer_length) return 3;
    return 0;
}

static int collect_bus_samples(const gbb_test_bus_event *bus, size_t bus_count,
                               uint64_t enable_time, timing_row rows[HEIGHT]) {
    for (size_t i = 0u; i < bus_count; ++i) {
        const gbb_test_bus_event *event = &bus[i];
        if (event->time_half_dots < enable_time) continue;
        const uint64_t relative = event->time_half_dots - enable_time;
        const uint64_t frame = relative / FRAME_HALF_DOTS;
        if (frame > 1u) continue;
        const uint64_t frame_offset = relative % FRAME_HALF_DOTS;
        const unsigned ly = (unsigned)(frame_offset / HALF_DOTS_PER_LINE);
        const uint64_t dot = frame_offset % HALF_DOTS_PER_LINE;
        const uint64_t transfer = mode3_length(ly);
        const int mode = expected_mode(ly, dot, transfer);
        const uint64_t mode3_edge = ly < HEIGHT ? 160u : 0u;
        const uint64_t mode0_edge = ly < HEIGHT ? 160u + transfer : 0u;
        const int near_edge = ly < HEIGHT &&
            ((dot <= 24u) || (dot >= mode3_edge - 24u && dot <= mode3_edge + 24u) ||
             (dot >= mode0_edge - 24u && dot <= mode0_edge + 24u));

        if (event->address == 0xFF41u && event->access == 1u) {
            const unsigned actual_mode = event->value & 3u;
            if (actual_mode != (unsigned)mode && !near_edge) {
                fprintf(stderr,
                        "FAIL ppu-cost: stat-sample ly=%u dot=%llu got=%u expected=%d\n",
                        ly, (unsigned long long)dot, actual_mode, mode);
                return 0;
            }
            if (frame == 0u && ly < HEIGHT && !near_edge &&
                actual_mode == 2u) ++rows[ly].stat_mode2_samples;
            if (frame == 0u && ly < HEIGHT && !near_edge &&
                actual_mode == 3u) ++rows[ly].stat_mode3_samples;
            if (frame == 0u && ly < HEIGHT && !near_edge &&
                actual_mode == 0u) ++rows[ly].stat_mode0_samples;
        } else if (event->address == 0xFF44u && event->access == 1u) {
            if ((unsigned)event->value != ly && dot > 24u &&
                dot + 24u < HALF_DOTS_PER_LINE) {
                fprintf(stderr,
                        "FAIL ppu-cost: ly-sample dot=%llu got=%u expected=%u\n",
                        (unsigned long long)dot, (unsigned)event->value, ly);
                return 0;
            }
            if (frame == 0u && ly < HEIGHT && (unsigned)event->value == ly &&
                dot > 24u && dot + 24u < HALF_DOTS_PER_LINE) ++rows[ly].ly_samples;
        }
    }
    for (unsigned ly = 0u; ly < HEIGHT; ++ly) {
        if (rows[ly].stat_mode2_samples == 0u || rows[ly].stat_mode3_samples == 0u ||
            rows[ly].stat_mode0_samples == 0u || rows[ly].ly_samples == 0u) {
            fprintf(stderr,
                    "FAIL ppu-cost: missing bus sample ly=%u stat=%u/%u/%u ly=%u\n",
                    ly, rows[ly].stat_mode2_samples, rows[ly].stat_mode3_samples,
                    rows[ly].stat_mode0_samples, rows[ly].ly_samples);
            return 0;
        }
    }
    return 1;
}

static int validate_observations(const gbb_test_bus_event *ppu, size_t ppu_count,
                                 const gbb_test_bus_event *bus, size_t bus_count,
                                 uint64_t enable_time, timing_row rows[HEIGHT]) {
    unsigned mode_counts[FRAME_COUNT][HEIGHT][3] = {{{0}}};
    unsigned ly_counts[FRAME_COUNT][154] = {{0}};
    unsigned output_counts[FRAME_COUNT][HEIGHT] = {{0}};
    unsigned window_counts[FRAME_COUNT][HEIGHT] = {{0}};
    unsigned object_counts[FRAME_COUNT][HEIGHT] = {{0}};
    uint64_t mode_times[FRAME_COUNT][HEIGHT][3] = {{{0}}};

    for (size_t i = 0u; i < ppu_count; ++i) {
        const gbb_test_bus_event *event = &ppu[i];
        if (event->time_half_dots < enable_time) continue;
        const uint64_t relative = event->time_half_dots - enable_time;
        const uint64_t frame = relative / FRAME_HALF_DOTS;
        if (frame >= FRAME_COUNT) continue;
        const uint64_t frame_offset = relative % FRAME_HALF_DOTS;
        const unsigned ly = (unsigned)(frame_offset / HALF_DOTS_PER_LINE);
        const uint64_t dot = frame_offset % HALF_DOTS_PER_LINE;

        if (event->access == MODE_EVENT && event->address == 0xFF41u) {
            const unsigned mode = event->value;
            if (ly < HEIGHT && (mode == 0u || mode == 2u || mode == 3u)) {
                const unsigned index = mode == 2u ? 0u : mode == 3u ? 1u : 2u;
                ++mode_counts[frame][ly][index];
                mode_times[frame][ly][index] = relative;
            }
        } else if (event->access == LY_EVENT && event->address == 0xFF44u) {
            if (ly >= 154u || event->value != ly) {
                fprintf(stderr, "FAIL ppu-cost: ly-boundary line=%u value=%u\n",
                        ly, (unsigned)event->value);
                return 0;
            }
            ++ly_counts[frame][ly];
        } else if (event->access == OUTPUT_EVENT) {
            if (ly >= HEIGHT || dot >= HALF_DOTS_PER_LINE) {
                fprintf(stderr, "FAIL ppu-cost: output outside visible line\n");
                return 0;
            }
            const unsigned ordinal = output_counts[frame][ly];
            const uint64_t expected_time = (uint64_t)ly * HALF_DOTS_PER_LINE +
                160u + 16u + (uint64_t)ordinal * 2u +
                ((ly < OBJECT_HEIGHT && ordinal >= OBJECT_LEFT) ? 26u : 0u) +
                (ordinal >= WINDOW_LEFT ? 16u : 0u) + frame * FRAME_HALF_DOTS;
            if (ordinal >= WIDTH || event->address != ordinal ||
                event->time_half_dots - enable_time != expected_time ||
                event->value != expected_background_fetch(ordinal)) {
                fprintf(stderr,
                        "FAIL ppu-cost: output frame=%llu ly=%u x=%u time=%llu raw=%u\n",
                        (unsigned long long)frame, ly, (unsigned)event->address,
                        (unsigned long long)(event->time_half_dots - enable_time),
                        (unsigned)event->value);
                return 0;
            }
            ++output_counts[frame][ly];
        } else if (event->access == WINDOW_RESTART_EVENT) {
            if (ly >= HEIGHT || event->address != WINDOW_LEFT) {
                fprintf(stderr, "FAIL ppu-cost: window restart ly=%u x=%u\n",
                        ly, (unsigned)event->address);
                return 0;
            }
            ++window_counts[frame][ly];
        } else if (event->access == OBJECT_WAIT_EVENT) {
            if (ly >= HEIGHT || event->address != 0xFE00u || event->value != 0u) {
                fprintf(stderr, "FAIL ppu-cost: object fetch identity ly=%u\n", ly);
                return 0;
            }
            ++object_counts[frame][ly];
        }
    }

    for (unsigned frame = 0u; frame < FRAME_COUNT; ++frame) {
        const uint64_t frame_origin = (uint64_t)frame * FRAME_HALF_DOTS;
        const uint64_t vblank_time = enable_time + frame_origin + VISIBLE_LINES_HALF_DOTS;
        const unsigned vblank_count = count_ppu_event(ppu, ppu_count, 0xFF44u,
                                                       LY_EVENT, 144u, vblank_time);
        if (vblank_count != 1u) {
            fprintf(stderr, "FAIL ppu-cost: frame %u has no unique VBlank LY boundary expected=%" PRIu64 " matches=%u\n",
                    frame, vblank_time, vblank_count);
            return 0;
        }
        for (unsigned ly = 0u; ly < HEIGHT; ++ly) {
            const uint64_t line_origin = frame_origin + (uint64_t)ly * HALF_DOTS_PER_LINE;
            const uint64_t mode3_time = line_origin + 160u;
            const uint64_t mode0_time = mode3_time + mode3_length(ly);
            const uint64_t next_time = line_origin + HALF_DOTS_PER_LINE;
            const unsigned next_mode = ly == HEIGHT - 1u ? 1u : 2u;
            if (mode_counts[frame][ly][0] != 1u ||
                mode_counts[frame][ly][1] != 1u ||
                mode_counts[frame][ly][2] != 1u ||
                mode_times[frame][ly][0] != line_origin ||
                mode_times[frame][ly][1] != mode3_time ||
                mode_times[frame][ly][2] != mode0_time ||
                output_counts[frame][ly] != (ly == 0u ? WIDTH : 0u) ||
                window_counts[frame][ly] != 1u ||
                object_counts[frame][ly] != (ly == 0u ? 1u : 0u)) {
                fprintf(stderr,
                        "FAIL ppu-cost: timing row frame=%u ly=%u modes=%u/%u/%u outputs=%u window=%u object=%u\n",
                        frame, ly, mode_counts[frame][ly][0], mode_counts[frame][ly][1],
                        mode_counts[frame][ly][2], output_counts[frame][ly],
                        window_counts[frame][ly], object_counts[frame][ly]);
                return 0;
            }
            if (ly != 0u && ly_counts[frame][ly] != 1u) {
                fprintf(stderr, "FAIL ppu-cost: missing LY boundary frame=%u ly=%u\n",
                        frame, ly);
                return 0;
            }
            if (frame == 0u) {
                timing_row *row = &rows[ly];
                row->ly = (uint8_t)ly;
                row->next_mode = (uint8_t)next_mode;
                row->mode2_half_dots = line_origin;
                row->mode3_half_dots = mode3_time;
                row->mode0_half_dots = mode0_time;
                row->next_line_half_dots = next_time;
                row->first_output_half_dots = mode3_time + 16u;
                row->last_output_half_dots = mode3_time + 16u + 318u +
                    (ly < OBJECT_HEIGHT ? 26u : 0u) + 16u;
            }
        }
    }
    return collect_bus_samples(bus, bus_count, enable_time, rows);
}

static int copy_and_check_frame(const gbb_instance *machine, uint8_t pixels[PIXEL_COUNT],
                                gbb_frame_info *info, uint64_t expected_generation,
                                uint64_t expected_completion) {
    if (gbb_copy_frame(machine, pixels, PIXEL_COUNT, WIDTH, info) != GBB_OK) {
        fprintf(stderr, "FAIL ppu-cost: public frame copy failed\n");
        return 0;
    }
    if (info->width != WIDTH || info->height != HEIGHT ||
        info->generation != expected_generation ||
        info->completion_half_dots != expected_completion) {
        fprintf(stderr,
                "FAIL ppu-cost: frame generation=%" PRIu64 " completion=%" PRIu64 "\n",
                info->generation, info->completion_half_dots);
        return 0;
    }
    for (unsigned y = 0u; y < HEIGHT; ++y)
        for (unsigned x = 0u; x < WIDTH; ++x) {
            const size_t index = (size_t)y * WIDTH + x;
            if (pixels[index] != expected_pixel(x, y)) {
                fprintf(stderr,
                        "FAIL ppu-cost: pixel frame=%" PRIu64 " x=%u y=%u got=%u expected=%u\n",
                        info->generation, x, y, (unsigned)pixels[index],
                        (unsigned)expected_pixel(x, y));
                return 0;
            }
        }
    return 1;
}

static int write_rom(const char *path, const uint8_t rom[ROM_BYTES]) {
    FILE *file = fopen(path, "wb");
    if (file == NULL) return 0;
    int ok = fwrite(rom, 1u, ROM_BYTES, file) == ROM_BYTES;
    if (fclose(file) != 0) ok = 0;
    return ok;
}

static void json_timing_rows(const timing_row rows[HEIGHT]) {
    putchar('[');
    for (unsigned i = 0u; i < HEIGHT; ++i) {
        const timing_row *row = &rows[i];
        if (i != 0u) putchar(',');
        printf("{\"ly\":%u,\"mode2_half_dots\":%" PRIu64
               ",\"mode3_half_dots\":%" PRIu64
               ",\"mode0_half_dots\":%" PRIu64
               ",\"next_line_half_dots\":%" PRIu64
               ",\"next_mode\":%u,\"first_output_half_dots\":%" PRIu64
               ",\"last_output_half_dots\":%" PRIu64
               ",\"stat_samples\":{\"mode2\":%u,\"mode3\":%u,\"mode0\":%u}"
               ",\"ly_samples\":%u}",
               (unsigned)row->ly, row->mode2_half_dots, row->mode3_half_dots,
               row->mode0_half_dots, row->next_line_half_dots, (unsigned)row->next_mode,
               row->first_output_half_dots, row->last_output_half_dots,
               row->stat_mode2_samples, row->stat_mode3_samples,
               row->stat_mode0_samples, row->ly_samples);
    }
    putchar(']');
}

static int execute_workload(const char *control) {
    uint8_t rom[ROM_BYTES];
    size_t program_size = 0u;
    if (!build_ppu_cost_rom(rom, &program_size, control)) {
        fprintf(stderr, "FAIL ppu-cost: generated guest exceeds its bounded ROM region\n");
        return 1;
    }
    char rom_sha256[65];
    gbb_accept_sha256_hex(rom, sizeof(rom), rom_sha256);

    gbb_instance *machine = NULL;
    if (gbb_create(GBB_PROFILE_DMG_CPU_B, &machine) != GBB_OK ||
        gbb_load_rom(machine, rom, sizeof(rom)) != GBB_OK) {
        gbb_destroy(machine);
        fprintf(stderr, "FAIL ppu-cost: generated ROM rejected by DMG-CPU-B\n");
        return 1;
    }

    gbb_test_bus_event *bus = calloc(BUS_TRACE_CAPACITY, sizeof(*bus));
    gbb_test_bus_event *ppu = calloc(PPU_TRACE_CAPACITY, sizeof(*ppu));
    if (bus == NULL || ppu == NULL) {
        free(bus); free(ppu); gbb_destroy(machine);
        fprintf(stderr, "FAIL ppu-cost: bounded observer allocation failed\n");
        return 1;
    }
    gbb_test_observer_set(machine, bus, BUS_TRACE_CAPACITY);
    gbb_test_ppu_observer_set(machine, ppu, PPU_TRACE_CAPACITY);

    const uint64_t work_budget = strcmp(control, "early-stop") == 0
        ? UINT64_C(100000) : REQUESTED_HALF_DOTS;
    uint64_t consumed = 0u, carry = 0u;
    size_t ppu_scanned = 0u;
    unsigned captured_frames = 0u;
    uint64_t enable_time = UINT64_MAX;
    uint64_t frame_digests[FRAME_COUNT] = {0u, 0u};
    uint8_t frame_pixels[PIXEL_COUNT];
    timing_row rows[HEIGHT];
    memset(rows, 0, sizeof(rows));

    while (consumed < work_budget) {
        const uint64_t remaining = work_budget - consumed;
        if (carry > remaining) {
            fprintf(stderr, "FAIL ppu-cost: leftover budget exceeds remaining work\n");
            free(bus); free(ppu); gbb_destroy(machine);
            return 1;
        }
        uint64_t slice = remaining - carry;
        if (captured_frames < FRAME_COUNT && slice > RUN_CHUNK_HALF_DOTS)
            slice = RUN_CHUNK_HALF_DOTS;
        const uint64_t run_budget = carry + slice;
        const gbb_run_result run = gbb_run(machine, run_budget, NULL, 0u);
        consumed += run.consumed_half_dots;
        if ((run.reason != GBB_STOP_BUDGET && run.reason != GBB_STOP_NO_PROGRESS) ||
            run.consumed_half_dots > run_budget || run.consumed_half_dots > remaining ||
            (run.consumed_half_dots == 0u && run_budget != remaining)) {
            fprintf(stderr,
                    "FAIL ppu-cost: run stopped reason=%u requested=%" PRIu64
                    " consumed=%" PRIu64 "\n",
                    (unsigned)run.reason, run_budget, run.consumed_half_dots);
            free(bus); free(ppu); gbb_destroy(machine);
            return 1;
        }
        if (run.consumed_half_dots == 0u && run_budget == remaining) {
            /* The final eight half-dots cannot begin the next guest instruction. */
            carry = remaining;
            break;
        }
        carry = run_budget - run.consumed_half_dots;
        size_t bus_count = gbb_test_observer_count(machine);
        size_t ppu_count = gbb_test_ppu_observer_count(machine);
        if (bus_count >= BUS_TRACE_CAPACITY || ppu_count >= PPU_TRACE_CAPACITY) {
            fprintf(stderr, "FAIL ppu-cost: observer capacity exhausted\n");
            free(bus); free(ppu); gbb_destroy(machine);
            return 1;
        }
        const gbb_test_bus_event *enable = find_lcd_enable(bus, bus_count);
        if (enable != NULL) {
            enable_time = enable->time_half_dots;
            if (strcmp(control, "lcd-disabled") != 0 &&
                enable_time != EXPECTED_LCD_ENABLE_HALF_DOTS) {
                fprintf(stderr,
                        "FAIL ppu-cost: guest LCDC enable origin=%" PRIu64 " expected=%" PRIu64 "\n",
                        enable_time, EXPECTED_LCD_ENABLE_HALF_DOTS);
                free(bus); free(ppu); gbb_destroy(machine);
                return 1;
            }
        }

        for (size_t i = ppu_scanned; i < ppu_count; ++i) {
            if (ppu[i].address != 0xFF44u || ppu[i].access != LY_EVENT ||
                ppu[i].value != 144u) continue;
            ++captured_frames;
            gbb_frame_info frame_info;
            if (captured_frames > FRAME_COUNT) {
                fprintf(stderr, "FAIL ppu-cost: unexpected extra complete frame event\n");
                free(bus); free(ppu); gbb_destroy(machine);
                return 1;
            }
            if (enable_time == UINT64_MAX ||
                !copy_and_check_frame(machine, frame_pixels, &frame_info,
                                      captured_frames,
                                      enable_time + VISIBLE_LINES_HALF_DOTS +
                                      (uint64_t)(captured_frames - 1u) * FRAME_HALF_DOTS)) {
                free(bus); free(ppu); gbb_destroy(machine);
                return 1;
            }
            frame_digests[captured_frames - 1u] = digest_pixels(frame_pixels);
        }
        ppu_scanned = ppu_count;
        if (ppu != NULL && captured_frames == FRAME_COUNT) {
            if (!validate_observations(ppu, ppu_count, bus, bus_count, enable_time, rows)) {
                free(bus); free(ppu); gbb_destroy(machine);
                return 1;
            }
            gbb_test_observer_set(machine, NULL, 0u);
            gbb_test_ppu_observer_set(machine, NULL, 0u);
            free(bus); bus = NULL;
            free(ppu); ppu = NULL;
        }
    }

    if (enable_time == UINT64_MAX || strcmp(control, "lcd-disabled") == 0) {
        fprintf(stderr, "FAIL ppu-cost: lcd-disabled or LCDC enable write missing\n");
        free(bus); free(ppu); gbb_destroy(machine);
        return 1;
    }
    if (captured_frames < FRAME_COUNT) {
        fprintf(stderr, "FAIL ppu-cost: early-stop completed only %u frame(s)\n",
                captured_frames);
        free(bus); free(ppu); gbb_destroy(machine);
        return 1;
    }
    if (strcmp(control, "") == 0 && consumed != EXPECTED_CONSUMED_HALF_DOTS) {
        fprintf(stderr, "FAIL ppu-cost: consumed work=%" PRIu64 " expected=%" PRIu64 "\n",
                consumed, EXPECTED_CONSUMED_HALF_DOTS);
        free(bus); free(ppu); gbb_destroy(machine);
        return 1;
    }
    if (ppu != NULL && !validate_observations(ppu, gbb_test_ppu_observer_count(machine),
                                               bus, gbb_test_observer_count(machine),
                                               enable_time, rows)) {
        free(bus); free(ppu); gbb_destroy(machine);
        return 1;
    }

    const uint64_t total_time = gbb_test_master_time_half_dots(machine);
    uint64_t expected_frames = 0u;
    if (total_time >= enable_time + VISIBLE_LINES_HALF_DOTS)
        expected_frames = 1u + (total_time - enable_time - VISIBLE_LINES_HALF_DOTS) /
            FRAME_HALF_DOTS;
    if (expected_frames < FRAME_COUNT) {
        fprintf(stderr,
                "FAIL ppu-cost: completed frames=%u schedule=%" PRIu64 "\n",
                captured_frames, expected_frames);
        free(bus); free(ppu); gbb_destroy(machine);
        return 1;
    }
    gbb_frame_info final_info;
    const uint64_t final_completion = enable_time + VISIBLE_LINES_HALF_DOTS +
        (expected_frames - 1u) * FRAME_HALF_DOTS;
    if (!copy_and_check_frame(machine, frame_pixels, &final_info,
                              expected_frames, final_completion)) {
        free(bus); free(ppu); gbb_destroy(machine);
        return 1;
    }
    if (final_info.generation != expected_frames) {
        fprintf(stderr,
                "FAIL ppu-cost: completed frames=%" PRIu64 " schedule=%" PRIu64 "\n",
                final_info.generation, expected_frames);
        free(bus); free(ppu); gbb_destroy(machine);
        return 1;
    }

    uint32_t colors[4] = {0u, 0u, 0u, 0u};
    for (size_t i = 0u; i < PIXEL_COUNT; ++i) {
        if (frame_pixels[i] > 3u) {
            fprintf(stderr, "FAIL ppu-cost: invalid DMG shade %u\n", (unsigned)frame_pixels[i]);
            free(bus); free(ppu); gbb_destroy(machine);
            return 1;
        }
        ++colors[frame_pixels[i]];
    }
    const uint64_t pixels_digest = digest_pixels(frame_pixels);
    const uint64_t timing_digest = digest_timing(rows);

    printf("{\"schema\":\"ppu-cost-probe-v1\",\"workload_id\":\"%s\","
           "\"source_sha256\":\"%s\",\"generator_sha256\":\"%s\","
           "\"rom_sha256\":\"%s\","
           "\"boot_profile\":\"bootless-dmg-cpu-b\","
           "\"physical_profile\":\"DMG-CPU-B software profile\","
           "\"execution_mode\":\"DMG\",\"requested_half_dots\":%" PRIu64
           ",\"consumed_half_dots\":%" PRIu64 ",\"completed_frames\":%" PRIu64
           ",\"lcd_enabled\":true,\"lcd_enable_origin_half_dots\":%" PRIu64
           ",\"bg_visible_pixels\":%u,\"window_visible_pixels\":%u,"
           "\"object_visible_pixels\":%u,\"pixel_digest\":\"%016" PRIx64 "\","
           "\"timing_digest\":\"%016" PRIx64 "\",\"frame_digests\":[\"%016" PRIx64
           "\",\"%016" PRIx64 "\"],\"program_bytes\":%zu,"
           "\"measurement_boundary\":\"Cachegrind Ir covers the full measure_ppu process: ROM generation, instance creation and load, bounded guest execution, public frame copies, output/timing checks, hashing, JSON formatting and teardown; build is outside.\","
           "\"timing_rows\":",
           WORKLOAD_ID, GBB_PPU_SOURCE_SHA256, GBB_PPU_GENERATOR_SHA256, rom_sha256,
           REQUESTED_HALF_DOTS, consumed, final_info.generation, enable_time,
           colors[1], colors[3], colors[2], pixels_digest, timing_digest,
           frame_digests[0], frame_digests[1], program_size);
    json_timing_rows(rows);
    puts("}");

    free(bus); free(ppu); gbb_destroy(machine);
    return 0;
}

static int usage(const char *program) {
    fprintf(stderr, "usage: %s --validate | --measure | --emit-rom <path> | --control <name>\n", program);
    return 2;
}

int main(int argc, char **argv) {
    if (argc == 3 && strcmp(argv[1], "--emit-rom") == 0) {
        uint8_t rom[ROM_BYTES];
        size_t program_size = 0u;
        if (!build_ppu_cost_rom(rom, &program_size, "")) return 1;
        if (!write_rom(argv[2], rom)) {
            fprintf(stderr, "FAIL ppu-cost: could not write generated ROM\n");
            return 1;
        }
        char digest[65];
        gbb_accept_sha256_hex(rom, sizeof(rom), digest);
        printf("workload_id=%s rom_sha256=%s rom_bytes=%u program_bytes=%zu\n",
               WORKLOAD_ID, digest, ROM_BYTES, program_size);
        return 0;
    }
    if (argc == 2 && (strcmp(argv[1], "--validate") == 0 ||
                      strcmp(argv[1], "--measure") == 0))
        return execute_workload("");
    if (argc == 3 && strcmp(argv[1], "--control") == 0) {
        static const char *const controls[] = {
            "blank-bg", "blank-window", "blank-object", "bg-disabled",
            "window-disabled", "object-disabled", "lcd-disabled", "early-stop"
        };
        for (size_t i = 0u; i < sizeof(controls) / sizeof(controls[0]); ++i)
            if (strcmp(argv[2], controls[i]) == 0)
                return execute_workload(argv[2]);
        return usage(argv[0]);
    }
    return usage(argv[0]);
}
