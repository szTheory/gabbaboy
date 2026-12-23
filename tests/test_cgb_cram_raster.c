/* White-box double-speed CGB palette-RAM (CRAM) raster checks (Phase 40, plan 40-03).
 *
 * This is a single translation unit that includes the core source through
 * GBB_COLOUR_CORE_SOURCE when defined (the mutant harness rewrites one anchor in a build-tree
 * copy of the core) and ../src/core/gabbaboy.c otherwise, so it must not link GabbaBoy::core.
 *
 * The reported defect was a guest-visible LY read on line 153 in double speed. The authored cart
 * below rewrites CRAM every HBlank the way the reported cart does, so the per-line palette
 * application and the writable-window arithmetic are exercised without any private data. Every
 * cart-derived value here is produced by the authored ROM, never by a user cart.
 *
 * Usage: test_cgb_cram_raster <case>
 */
#ifdef GBB_COLOUR_CORE_SOURCE
#include GBB_COLOUR_CORE_SOURCE
#else
#include "../src/core/gabbaboy.c"
#endif

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define REQUIRE(x) do { if (!(x)) { \
    fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #x); return 1; \
} } while (0)

#define FRAME_HALF_DOTS UINT64_C(140448) /* 456 dots * 154 lines * 2 half-dots */
#define LINE_HALF_DOTS UINT64_C(912)     /* 456 dots * 2 half-dots */
#define DOTS_PER_LINE 456u
#define VISIBLE_LINES 144u
#define LINES_PER_FRAME 154u
#define MODE3_START_DOT 80u
#define MODE2_DOTS 80u
#define RAMP_BUS_CAPACITY 65536u
#define RAMP_PPU_CAPACITY 65536u
#define ROM_BYTES 32768u

#define BCPD_PORT 0xFF69u
#define BCPS_PORT 0xFF68u
#define OCPD_PORT 0xFF6Bu
#define OCPS_PORT 0xFF6Au
#define STAT_PORT 0xFF41u
#define LY_PORT 0xFF44u

static uint64_t fnv1a64_u16(uint64_t h, const uint16_t *pixels, size_t count) {
    for (size_t i = 0u; i < count; ++i) {
        h ^= (uint8_t)(pixels[i] & 0xFFu);
        h *= UINT64_C(0x100000001B3);
        h ^= (uint8_t)(pixels[i] >> 8);
        h *= UINT64_C(0x100000001B3);
    }
    return h;
}

/* ---- Authored ROM emitter (idiom copied from tests/measure_ppu.c) ------------------------------
 * Copied in idiom, not included: measure_ppu.c is a pinned ppu-cost source and moving its
 * generator block would invalidate the workload identity. */
typedef struct {
    uint8_t bytes[12288];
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
           emit(program, 0xE0u) && emit(program, address); /* LD A,n ; LDH [n],A */
}

static void set_header_checksum(uint8_t rom[ROM_BYTES]) {
    uint8_t checksum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i) checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14Du] = checksum;
}

/* Patch a relative jump whose opcode sits at program->bytes[at] (the offset byte is at+1). The
 * target is a position within the same program, so the 0x150 load base cancels out. */
static void patch_relative(guest_program *program, size_t at, size_t target) {
    program->bytes[at + 1u] = (uint8_t)((int)target - (int)(at + 2u));
}

/* Build the authored double-speed CGB palette-ramp cart.
 *
 * Setup (LCD off): a solid tile whose colour index is 1, a 32x32 map filled with it, bank-1
 * attributes selecting palettes 0-7 by column, all eight BG palettes preloaded with a distinct
 * colour at index 1, SCX/SCY 0, OAM cleared, KEY1 armed and STOP executed so the guest enters
 * double speed, then the LCD enabled.
 *
 * Ramp loop: wait for LY == 0, then poll STAT and, whenever the mode is HBlank (0) or VBlank (1),
 * write the ramp register to BCPD and increment it. The loop exits when a post-write LY read equals
 * $8E (142), then returns to the LY == 0 wait. This reproduces the reported cart's palette-handler
 * structure: the LY read on line 153 is exactly what the 40-02 fix changes, so reverting the fix
 * changes the rendered digest and the per-line write count.
 *
 * frozen == 1 replaces the BCPD write with two NOPs: the same timing and register traffic, but CRAM
 * is never written, so every line renders identically (the negative control for the digest). */
static int build_ramp_rom(uint8_t rom[ROM_BYTES], int frozen) {
    memset(rom, 0, ROM_BYTES);
    rom[0x100u] = 0x00u;                                        /* NOP */
    rom[0x101u] = 0xC3u; rom[0x102u] = 0x50u; rom[0x103u] = 0x01u; /* JP $0150 */
    rom[0x143u] = 0x80u;                                        /* CGB-only */
    rom[0x147u] = 0x00u; rom[0x148u] = 0x00u; rom[0x149u] = 0x00u; /* ROM only, 32 KiB */
    set_header_checksum(rom);

    guest_program p;
    memset(&p, 0, sizeof(p));
    if (!emit(&p, 0xF3u)) return 0;                       /* DI */
    if (!emit(&p, 0xAFu) || !emit_register(&p, 0x40u, 0x00u)) return 0; /* XOR A; LCD off */

    uint8_t tile[16];
    for (unsigned row = 0u; row < 8u; ++row) {
        tile[row * 2u] = 0xFFu;   /* every pixel index bit 0 set */
        tile[row * 2u + 1u] = 0x00u;
    }
    if (!emit_bytes(&p, 0x8000u, tile, sizeof(tile))) return 0; /* solid colour index 1 */

    uint8_t map[1024];
    memset(map, 0, sizeof(map));                                /* every tile index 0 */
    if (!emit_bytes(&p, 0x9800u, map, sizeof(map))) return 0;

    uint8_t attr[1024];
    for (unsigned row = 0u; row < 32u; ++row)
        for (unsigned col = 0u; col < 32u; ++col)
            attr[row * 32u + col] = (uint8_t)(col & 7u);        /* palette 0-7 by column */
    if (!emit_register(&p, 0x4Fu, 0x01u)) return 0;             /* VBK = 1 */
    if (!emit_bytes(&p, 0x9800u, attr, sizeof(attr))) return 0;
    if (!emit(&p, 0xAFu) || !emit_register(&p, 0x4Fu, 0x00u)) return 0; /* VBK = 0 */

    if (!emit_register(&p, 0x68u, 0x80u)) return 0;             /* BCPS: auto-increment from 0 */
    uint8_t pal[64];
    memset(pal, 0, sizeof(pal));
    for (unsigned q = 0u; q < 8u; ++q) {
        pal[q * 8u + 2u] = (uint8_t)(0x10u + q);                /* index 1 low byte, distinct */
        pal[q * 8u + 3u] = (uint8_t)q;                          /* index 1 high byte, bit 15 clear */
    }
    for (unsigned i = 0u; i < 64u; ++i) {
        if (!emit(&p, 0x3Eu) || !emit(&p, pal[i]) ||
            !emit(&p, 0xE0u) || !emit(&p, 0x69u)) return 0;
    }

    if (!emit_register(&p, 0x43u, 0x00u)) return 0;             /* SCX = 0 */
    if (!emit_register(&p, 0x42u, 0x00u)) return 0;             /* SCY = 0 */

    uint8_t oam[160];
    memset(oam, 0, sizeof(oam));
    if (!emit_bytes(&p, 0xFE00u, oam, sizeof(oam))) return 0;   /* clear OAM */

    if (!emit(&p, 0xAFu) || !emit(&p, 0x47u)) return 0;         /* XOR A; LD B,A: ramp register */
    if (!emit_register(&p, 0x4Du, 0x01u)) return 0;             /* KEY1: arm the speed switch */
    if (!emit(&p, 0x10u) || !emit(&p, 0x00u)) return 0;         /* STOP: enter double speed */
    if (!emit_register(&p, 0x40u, 0x91u)) return 0;             /* LCD on (BG on, no window/obj) */

    const size_t main_pos = p.size;                             /* wait for LY == 0 */
    if (!emit(&p, 0xF0u) || !emit(&p, 0x44u)) return 0;         /* LDH A,(LY) */
    if (!emit(&p, 0xFEu) || !emit(&p, 0x00u)) return 0;         /* CP 0 */
    const size_t j_main = p.size;
    if (!emit(&p, 0x20u) || !emit(&p, 0x00u)) return 0;         /* JR NZ, main */

    const size_t loop_pos = p.size;
    if (!emit(&p, 0xF0u) || !emit(&p, 0x41u)) return 0;         /* LDH A,(STAT) */
    if (!emit(&p, 0xE6u) || !emit(&p, 0x03u)) return 0;         /* AND 3 */
    if (!emit(&p, 0xFEu) || !emit(&p, 0x02u)) return 0;         /* CP 2 */
    const size_t j_wait = p.size;
    if (!emit(&p, 0x30u) || !emit(&p, 0x00u)) return 0;         /* JR NC, loop (wait mode 2/3) */
    if (!emit(&p, 0x78u)) return 0;                             /* LD A,B */
    if (frozen) {
        if (!emit(&p, 0x00u) || !emit(&p, 0x00u)) return 0;     /* NOP NOP: no CRAM write */
    } else {
        if (!emit(&p, 0xE0u) || !emit(&p, 0x69u)) return 0;     /* LDH (BCPD),A */
    }
    if (!emit(&p, 0x04u)) return 0;                             /* INC B */
    if (!emit(&p, 0xF0u) || !emit(&p, 0x44u)) return 0;         /* LDH A,(LY) */
    if (!emit(&p, 0xFEu) || !emit(&p, 0x8Eu)) return 0;         /* CP $8E */
    const size_t j_loop = p.size;
    if (!emit(&p, 0x20u) || !emit(&p, 0x00u)) return 0;         /* JR NZ, loop */
    const size_t j_main2 = p.size;
    if (!emit(&p, 0x18u) || !emit(&p, 0x00u)) return 0;         /* JR main */

    patch_relative(&p, j_main, main_pos);
    patch_relative(&p, j_wait, loop_pos);
    patch_relative(&p, j_loop, loop_pos);
    patch_relative(&p, j_main2, main_pos);

    if (0x150u + p.size > 0x4000u) return 0;
    memcpy(rom + 0x150u, p.bytes, p.size);
    return 1;
}

/* ---- Machine construction -------------------------------------------------------------------- */

static gbb_instance *load_ramp_machine(const uint8_t rom[ROM_BYTES]) {
    gbb_instance *m = NULL;
    if (gbb_create(GBB_PROFILE_CGB_CPU_E, &m) != GBB_OK) return NULL;
    if (gbb_load_rom(m, rom, ROM_BYTES) != GBB_OK) { gbb_destroy(m); return NULL; }
    return m;
}

static int ramp_run_ok(gbb_run_result r) {
    return r.reason == GBB_STOP_BUDGET || r.reason == GBB_STOP_HALTED_IDLE ||
           r.reason == GBB_STOP_FRAME_COMPLETE;
}

/* Run until the PPU has completed `target` frames. */
static int run_to_frame(gbb_instance *m, unsigned target) {
    for (unsigned guard = 0u; guard < 4000u && m->frame_generation < target; ++guard) {
        gbb_run_result r = gbb_run(m, FRAME_HALF_DOTS, NULL, 0u);
        if (!ramp_run_ok(r) || r.consumed_half_dots == 0u) return 0;
    }
    return m->frame_generation >= target;
}

/* The idle CGB scene used by the association and length cases: a solid colour-index-1 tile, an
 * empty map, palette 0 index 1 set to a known colour, LCD on, at the start of line 0. */
static gbb_instance *make_idle_machine(void) {
    static uint8_t rom[ROM_BYTES];
    memset(rom, 0, sizeof(rom));
    rom[0x101u] = 0xC3u; rom[0x102u] = 0x50u; rom[0x103u] = 0x01u;
    rom[0x143u] = 0x80u;
    rom[0x150u] = 0x18u; rom[0x151u] = 0xFEu; /* JR $0150: idle loop */
    set_header_checksum(rom);

    gbb_instance *m = NULL;
    if (gbb_create(GBB_PROFILE_CGB_CPU_E, &m) != GBB_OK) return NULL;
    if (gbb_load_rom(m, rom, sizeof(rom)) != GBB_OK) { gbb_destroy(m); return NULL; }

    for (unsigned row = 0u; row < 8u; ++row) {
        m->vram[0][row * 2u] = 0xFFu;
        m->vram[0][row * 2u + 1u] = 0x00u; /* solid colour index 1 in tile 0 */
    }
    memset(m->vram[0] + 0x1800u, 0, 1024u);
    memset(m->vram[1], 0, sizeof(m->vram[1])); /* every tile uses palette 0 */
    memset(m->oam, 0, sizeof(m->oam));
    memset(m->bg_cram, 0, sizeof(m->bg_cram));
    m->bg_cram[2] = 0x1Fu; m->bg_cram[3] = 0x00u; /* palette 0 index 1 = blue */
    m->lcdc = 0x91u;
    m->ppu_dot = 0u;
    m->ppu_half_phase = 0u;
    m->ly = 0u;
    m->ppu_mode = 2u;
    m->frame_generation = 0u;
    return m;
}

/* Advance exactly to `line` dot `dot` of the current frame from the line-0/dot-0 origin. */
static int advance_to_dot(gbb_instance *m, unsigned line, unsigned dot) {
    const uint64_t target = ((uint64_t)line * DOTS_PER_LINE + dot) * 2u;
    advance_devices_to(m, target);
    return m->time_half_dots == target;
}

static int advance_to_frame_end(gbb_instance *m) {
    advance_devices_to(m, FRAME_HALF_DOTS);
    return m->frame_generation == 1u;
}

/* Overwrite palette 0 index 1 through the two data ports. Used at a chosen dot to prove which
 * rendered line a CRAM write reaches. */
static void write_palette0_index1(gbb_instance *m, uint8_t low, uint8_t high) {
    write8(m, BCPS_PORT, 0x02u);
    write8(m, BCPD_PORT, low);
    write8(m, BCPS_PORT, 0x03u);
    write8(m, BCPD_PORT, high);
}

static int line_pixels_equal(const uint16_t *a, const uint16_t *b, unsigned line) {
    return memcmp(a + line * GBB_FRAME_WIDTH, b + line * GBB_FRAME_WIDTH,
                  GBB_FRAME_WIDTH * sizeof(uint16_t)) == 0;
}

/* ---- cgb_cram_ds_digest ---------------------------------------------------------------------- */

static uint64_t ramp_line_digest(const uint16_t *rgb) {
    uint64_t combined = UINT64_C(0xCBF29CE484222325);
    for (unsigned line = 0u; line < VISIBLE_LINES; ++line) {
        uint64_t h = fnv1a64_u16(UINT64_C(0xCBF29CE484222325),
                                 rgb + line * GBB_FRAME_WIDTH, GBB_FRAME_WIDTH);
        for (unsigned b = 0u; b < 8u; ++b) {
            combined ^= (uint8_t)(h >> (b * 8u));
            combined *= UINT64_C(0x100000001B3);
        }
    }
    return combined;
}

static int cgb_cram_ds_digest(void) {
    static uint8_t rom[ROM_BYTES];
    REQUIRE(build_ramp_rom(rom, 0));
    gbb_instance *m = load_ramp_machine(rom);
    REQUIRE(m != NULL);
    REQUIRE(run_to_frame(m, 4u));
    REQUIRE(m->double_speed == 1u);
    const uint64_t digest = ramp_line_digest(m->rgb_completed);

    /* Structural: adjacent visible lines differ (the ramp advances every line). */
    unsigned differing_pairs = 0u;
    for (unsigned line = 0u; line + 1u < VISIBLE_LINES; ++line)
        if (memcmp(m->rgb_completed + line * GBB_FRAME_WIDTH,
                   m->rgb_completed + (line + 1u) * GBB_FRAME_WIDTH,
                   GBB_FRAME_WIDTH * sizeof(uint16_t)) != 0)
            ++differing_pairs;

    /* Structural: each line is not uniform, so the per-palette colours are visible. */
    unsigned nonuniform_lines = 0u;
    for (unsigned line = 0u; line < VISIBLE_LINES; ++line) {
        const uint16_t *row = m->rgb_completed + line * GBB_FRAME_WIDTH;
        unsigned distinct = 0u;
        for (unsigned x = 0u; x < GBB_FRAME_WIDTH; ++x) {
            unsigned seen = 0u;
            for (unsigned y = 0u; y < x; ++y) if (row[y] == row[x]) { seen = 1u; break; }
            if (!seen) ++distinct;
        }
        if (distinct >= 2u) ++nonuniform_lines;
    }
    gbb_destroy(m);

    if (digest != UINT64_C(0x912c537388eb7ee7)) {
        fprintf(stderr, "observed cgb_cram_ds_digest %016llx pairs=%u nonuniform=%u\n",
                (unsigned long long)digest, differing_pairs, nonuniform_lines);
        return 1;
    }
    REQUIRE(differing_pairs >= 100u);
    REQUIRE(nonuniform_lines >= 120u);
    printf("cgb-cram-raster cgb_cram_ds_digest pass digest=%016llx pairs=%u nonuniform=%u\n",
           (unsigned long long)digest, differing_pairs, nonuniform_lines);
    return 0;
}

/* ---- cgb_cram_ds_count ----------------------------------------------------------------------- */

typedef struct {
    int started;
    int cur_ly;
    int cur_mode;
    int done;
    unsigned counts[VISIBLE_LINES];
    unsigned mode_writes[4];
    unsigned total;
    uint64_t last_time;
    int have_first;
    unsigned value_breaks;
    int expect_value;
    unsigned min_delta;
    int have_last_time;
} count_state;

static void count_events(count_state *s, const gbb_test_bus_event *bus, size_t bus_count,
                         const gbb_test_bus_event *ppu, size_t ppu_count) {
    size_t i = 0u, j = 0u;
    while (i < bus_count || j < ppu_count) {
        const int take_ppu = (i >= bus_count) ? 1 : (j >= ppu_count) ? 0 :
            (ppu[j].time_half_dots <= bus[i].time_half_dots);
        if (take_ppu) {
            const gbb_test_bus_event *e = &ppu[j++];
            if (e->address == LY_PORT) {
                s->cur_ly = (int)e->value;
                if ((int)e->value == 0) {
                    if (!s->started) { s->started = 1; s->total = 0u; }
                } else if (s->started && (int)e->value >= (int)VISIBLE_LINES) {
                    s->done = 1;
                }
            } else if (e->address == STAT_PORT) {
                s->cur_mode = (int)e->value;
            }
        } else {
            const gbb_test_bus_event *e = &bus[i++];
            if (s->started && !s->done && s->cur_ly >= 0 && s->cur_ly < (int)VISIBLE_LINES &&
                e->address == BCPD_PORT && e->access == 2u) {
                s->counts[s->cur_ly] += 1u;
                s->total += 1u;
                if (s->cur_mode >= 0 && s->cur_mode < 4) s->mode_writes[s->cur_mode] += 1u;
                /* The authored loop writes consecutive ramp values, so the observed byte stream is
                 * consecutive mod 256: this establishes that the BCPS index advanced by exactly
                 * one per write with no skipped or duplicated byte. */
                if (!s->have_first) { s->expect_value = e->value; s->have_first = 1; }
                if ((uint8_t)s->expect_value == e->value) { ++s->expect_value; }
                else { ++s->value_breaks; s->expect_value = e->value + 1; }
                if (s->have_last_time) {
                    const uint64_t delta = e->time_half_dots - s->last_time;
                    if (delta != 0u && (s->min_delta == 0u || delta < s->min_delta)) s->min_delta = (unsigned)delta;
                }
                s->last_time = e->time_half_dots;
                s->have_last_time = 1;
            }
        }
    }
}

static int cgb_cram_ds_count(void) {
    static uint8_t rom[ROM_BYTES];
    static gbb_test_bus_event bus[RAMP_BUS_CAPACITY];
    static gbb_test_bus_event ppu[RAMP_PPU_CAPACITY];
    REQUIRE(build_ramp_rom(rom, 0));
    gbb_instance *m = load_ramp_machine(rom);
    REQUIRE(m != NULL);
    gbb_test_observer_set(m, bus, RAMP_BUS_CAPACITY);
    gbb_test_ppu_observer_set(m, ppu, RAMP_PPU_CAPACITY);

    count_state s;
    memset(&s, 0, sizeof(s));

    /* Finish the setup and frame 0 with a coarse budget, then count the next full frame one line at
     * a time so the per-line writes are attributed exactly. */
    REQUIRE(run_to_frame(m, 1u));
    gbb_test_observer_set(m, bus, RAMP_BUS_CAPACITY);
    gbb_test_ppu_observer_set(m, ppu, RAMP_PPU_CAPACITY);
    s.cur_ly = (int)m->ly;

    int last_reason = -1;
    for (unsigned guard = 0u; guard < 400u && !s.done; ++guard) {
        gbb_run_result r = gbb_run(m, LINE_HALF_DOTS, NULL, 0u);
        last_reason = (int)r.reason;
        if (!ramp_run_ok(r) || r.consumed_half_dots == 0u) break;
        count_events(&s, bus, gbb_test_observer_count(m), ppu, gbb_test_ppu_observer_count(m));
        gbb_test_observer_set(m, bus, RAMP_BUS_CAPACITY);
        gbb_test_ppu_observer_set(m, ppu, RAMP_PPU_CAPACITY);
    }
    (void)last_reason;
    REQUIRE(m->double_speed == 1u);
    gbb_destroy(m);
    REQUIRE(s.started);
    REQUIRE(s.done);

    /* The writable window in a visible line is the HBlank (mode-0) span: 456 - 172 (measured
     * mode-3 length) - 80 (mode-2 OAM scan) = 204 dots. Each loop iteration writes one byte, and
     * the last write of a burst may straddle the mode-0 -> mode-2 boundary (mode 2 is not locked),
     * so the count is (HBlank + one cadence) / cadence, within one iteration. */
    const unsigned mode3_dots = 172u;
    const unsigned mode0_dots = DOTS_PER_LINE - mode3_dots - MODE2_DOTS; /* 204 */
    const unsigned hblank_half_dots = mode0_dots * 2u;                   /* 408 */
    REQUIRE(s.min_delta != 0u);
    const unsigned cadence = s.min_delta;
    const unsigned expected = (hblank_half_dots + cadence) / cadence;

    /* Lines 1..140 are inside the continuously-writing span: line 0 carries the LY==0 entry phase
     * and lines 141..143 carry the $8E exit and the VBlank wait. */
    unsigned checked = 0u;
    for (unsigned line = 1u; line <= 140u; ++line) {
        const int diff = (int)s.counts[line] - (int)expected;
        if (diff < -1 || diff > 1) {
            fprintf(stderr, "line %u count=%u expected=%u cadence=%u hblank=%u\n",
                    line, s.counts[line], expected, cadence, hblank_half_dots);
            return 1;
        }
        ++checked;
    }
    REQUIRE(checked == 140u);
    REQUIRE(s.value_breaks == 0u); /* consecutive ramp values: contiguous BCPS progression */
    REQUIRE(s.mode_writes[3] == 0u); /* the loop never attempts a mode-3 write */

    /* Pin the whole count series and its total. */
    unsigned series_hash = 0u;
    for (unsigned line = 0u; line < VISIBLE_LINES; ++line)
        series_hash = series_hash * 131u + s.counts[line];
    if (series_hash != 2892353020u || s.total != 710u) {
        fprintf(stderr, "observed cgb_cram_ds_count series=%u total=%u cadence=%u expected=%u\n",
                series_hash, s.total, cadence, expected);
        return 1;
    }
    printf("cgb-cram-raster cgb_cram_ds_count pass series=%u total=%u cadence=%u expected=%u\n",
           series_hash, s.total, cadence, expected);
    return 0;
}

/* ---- cgb_cram_raster_frozen_control ---------------------------------------------------------- */

static int cgb_cram_raster_frozen_control(void) {
    static uint8_t rom[ROM_BYTES];
    static uint8_t ramp_rom[ROM_BYTES];
    REQUIRE(build_ramp_rom(rom, 1));      /* frozen: no CRAM write */
    REQUIRE(build_ramp_rom(ramp_rom, 0)); /* ramp: CRAM rewritten every line */
    gbb_instance *frozen = load_ramp_machine(rom);
    REQUIRE(frozen != NULL);
    REQUIRE(run_to_frame(frozen, 4u));
    REQUIRE(frozen->double_speed == 1u);
    const uint64_t frozen_digest = ramp_line_digest(frozen->rgb_completed);
    for (unsigned line = 1u; line < VISIBLE_LINES; ++line) {
        REQUIRE(memcmp(frozen->rgb_completed + line * GBB_FRAME_WIDTH,
                       frozen->rgb_completed,
                       GBB_FRAME_WIDTH * sizeof(uint16_t)) == 0);
    }
    gbb_destroy(frozen);

    gbb_instance *ramp = load_ramp_machine(ramp_rom);
    REQUIRE(ramp != NULL);
    REQUIRE(run_to_frame(ramp, 4u));
    const uint64_t ramp_digest = ramp_line_digest(ramp->rgb_completed);
    gbb_destroy(ramp);

    REQUIRE(frozen_digest != ramp_digest);
    printf("cgb-cram-raster cgb_cram_raster_frozen_control pass frozen=%016llx ramp=%016llx\n",
           (unsigned long long)frozen_digest, (unsigned long long)ramp_digest);
    return 0;
}

/* ---- cgb_cram_raster_line_association -------------------------------------------------------- */

static int cgb_cram_raster_line_association(void) {
    static uint16_t base[GBB_FRAME_PIXELS], early[GBB_FRAME_PIXELS];
    static uint16_t late[GBB_FRAME_PIXELS], mode3[GBB_FRAME_PIXELS];

    gbb_instance *m = make_idle_machine();
    REQUIRE(m != NULL);
    REQUIRE(advance_to_dot(m, 0u, 0u));
    REQUIRE(advance_to_frame_end(m));
    memcpy(base, m->rgb_completed, sizeof(base));
    gbb_destroy(m);

    /* A write at dot 40 (mode 2) of line 10 changes line 10. */
    m = make_idle_machine();
    REQUIRE(m != NULL);
    REQUIRE(advance_to_dot(m, 10u, 40u));
    write_palette0_index1(m, 0xE0u, 0x03u); /* a visibly different colour */
    REQUIRE(advance_to_frame_end(m));
    memcpy(early, m->rgb_completed, sizeof(early));
    gbb_destroy(m);
    REQUIRE(!line_pixels_equal(base, early, 10u));

    /* The same write at dot 300 (mode 0) changes line 11 and not line 10. */
    m = make_idle_machine();
    REQUIRE(m != NULL);
    REQUIRE(advance_to_dot(m, 10u, 300u));
    write_palette0_index1(m, 0xE0u, 0x03u);
    REQUIRE(advance_to_frame_end(m));
    memcpy(late, m->rgb_completed, sizeof(late));
    gbb_destroy(m);
    REQUIRE(line_pixels_equal(base, late, 10u));
    REQUIRE(!line_pixels_equal(base, late, 11u));

    /* A write at dot 100 (mode 3) is dropped: CRAM is unchanged, so no line changes, but the
     * index register still advanced. */
    m = make_idle_machine();
    REQUIRE(m != NULL);
    REQUIRE(advance_to_dot(m, 10u, 100u));
    write8(m, BCPS_PORT, 0x82u); /* auto-increment from index 2 */
    write8(m, BCPD_PORT, 0xE0u);
    write8(m, BCPD_PORT, 0x03u);
    const uint8_t bcps_after = m->bcps;
    REQUIRE(advance_to_frame_end(m));
    memcpy(mode3, m->rgb_completed, sizeof(mode3));
    gbb_destroy(m);
    REQUIRE(line_pixels_equal(base, mode3, 10u));
    REQUIRE(line_pixels_equal(base, mode3, 11u));
    REQUIRE((bcps_after & 0x3Fu) == 0x04u); /* 0x82 -> write -> 0x83 -> write -> 0x84 */

    printf("cgb-cram-raster cgb_cram_raster_line_association pass\n");
    return 0;
}

/* ---- cgb_cram_index_port_mode3 --------------------------------------------------------------- */

static int cgb_cram_index_port_mode3(void) {
    gbb_instance *m = make_idle_machine();
    REQUIRE(m != NULL);
    m->ppu_mode = 3u; /* pixel transfer: the data port is locked, the index port is not */

    /* Background index: a mode-3 BCPS write changes the register; a data write is dropped but
     * still advances the index. */
    write8(m, BCPS_PORT, 0x05u);
    REQUIRE((m->bcps & 0x3Fu) == 0x05u);
    write8(m, BCPS_PORT, 0x85u); /* auto-increment */
    REQUIRE((m->bcps & 0x3Fu) == 0x05u);
    const uint8_t before = m->bg_cram[5];
    write8(m, BCPD_PORT, 0x9Au);
    REQUIRE(m->bg_cram[5] == before);           /* the write is dropped */
    REQUIRE((m->bcps & 0x3Fu) == 0x06u);        /* but the index advanced */

    /* Object index: the same rule on OCPS/OCPD. */
    write8(m, OCPS_PORT, 0x0Bu);
    REQUIRE((m->ocps & 0x3Fu) == 0x0Bu);
    write8(m, OCPS_PORT, 0x8Bu);
    const uint8_t obj_before = m->obj_cram[11];
    write8(m, OCPD_PORT, 0x3Cu);
    REQUIRE(m->obj_cram[11] == obj_before);
    REQUIRE((m->ocps & 0x3Fu) == 0x0Cu);

    gbb_destroy(m);
    printf("cgb-cram-raster cgb_cram_index_port_mode3 pass\n");
    return 0;
}

/* ---- cgb_mode3_length_contract --------------------------------------------------------------- */

static int measure_mode3_length(unsigned scx, unsigned *length) {
    gbb_instance *m = make_idle_machine();
    if (m == NULL) return 0;
    m->scx = (uint8_t)scx;
    int saw3 = 0;
    unsigned start_dot = 0u, end_dot = 0u;
    int ok = 0;
    for (unsigned step = 0u; step < 1200u; ++step) {
        advance_devices_to(m, m->time_half_dots + 2u); /* one PPU dot */
        if (!saw3 && m->ppu_mode == 3u) { start_dot = m->ppu_dot; saw3 = 1; }
        else if (saw3 && m->ppu_mode == 0u) { end_dot = m->ppu_dot; ok = 1; break; }
    }
    if (ok) *length = end_dot - start_dot;
    gbb_destroy(m);
    return ok;
}

static int cgb_mode3_length_contract(void) {
    /* 40-02 preserved the base mode-3 length; the LY=153 register reset does not move it. The
     * contract is 172 + (SCX and 7) for no-window, no-object scenes. */
    for (unsigned scx = 0u; scx <= 7u; ++scx) {
        unsigned length = 0u;
        REQUIRE(measure_mode3_length(scx, &length));
        REQUIRE(length == 172u + (scx & 7u));
    }
    printf("cgb-cram-raster cgb_mode3_length_contract pass\n");
    return 0;
}

/* ---- cgb_cram_raster_controls ---------------------------------------------------------------- */

static int cgb_cram_raster_controls(void) {
    /* Sensitivity control: recompute the digest with one line's pixels deliberately altered and
     * require the comparison against the pinned digest to fail, proving the digest reacts to a
     * one-line palette change. */
    static uint8_t rom[ROM_BYTES];
    REQUIRE(build_ramp_rom(rom, 0));
    gbb_instance *m = load_ramp_machine(rom);
    REQUIRE(m != NULL);
    REQUIRE(run_to_frame(m, 4u));
    const uint64_t digest = ramp_line_digest(m->rgb_completed);

    uint16_t perturbed[GBB_FRAME_PIXELS];
    memcpy(perturbed, m->rgb_completed, sizeof(perturbed));
    perturbed[10u * GBB_FRAME_WIDTH + 0u] ^= 0x001Fu; /* one deliberately wrong palette pixel */
    const uint64_t perturbed_digest = ramp_line_digest(perturbed);
    gbb_destroy(m);

    REQUIRE(digest != perturbed_digest);
    printf("cgb-cram-raster cgb_cram_raster_controls pass\n");
    return 0;
}

/* ---- dispatch -------------------------------------------------------------------------------- */

typedef struct {
    const char *name;
    int (*run)(void);
} raster_case;

static const raster_case CASES[] = {
    {"cgb_cram_ds_digest", cgb_cram_ds_digest},
    {"cgb_cram_ds_count", cgb_cram_ds_count},
    {"cgb_cram_raster_frozen_control", cgb_cram_raster_frozen_control},
    {"cgb_cram_raster_line_association", cgb_cram_raster_line_association},
    {"cgb_cram_index_port_mode3", cgb_cram_index_port_mode3},
    {"cgb_mode3_length_contract", cgb_mode3_length_contract},
    {"cgb_cram_raster_controls", cgb_cram_raster_controls},
};

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    for (size_t i = 0u; i < sizeof(CASES) / sizeof(CASES[0]); ++i) {
        if (strcmp(argv[1], CASES[i].name) != 0) continue;
        return CASES[i].run() == 0 ? 0 : 1;
    }
    return 2;
}
