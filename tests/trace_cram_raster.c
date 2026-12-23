/*
 * trace_cram_raster -- a bounded white-box diagnostic for CGB per-scanline palette RAM (CRAM)
 * timing. This is a measurement tool, not a gate: it is deliberately NOT registered with
 * add_test, so a pre-fix run can record a divergence without a red commit.
 *
 * The tool answers one question with measured evidence: when a cart rewrites CRAM every line,
 * does the per-line palette state diverge because of (a) the renderer sampling CRAM at the wrong
 * time, (b) the CPU-side write window (mode-3 length), or (c) the CRAM lock edges? It prints a
 * decision token and a 144-line census per scene variant, and can gate a caller on the token.
 *
 * Decision rule, applied exactly in this order (each branch's reachability is argued at its
 * check in synthetic_decision):
 *
 *   1. renderer-sampling      reachable when any CRAM byte changes during mode 3, or a line's
 *                             rendered first-pixel colour disagrees with the colour computed
 *                             from the CPU-side CRAM and the authored palette and index.
 *   2. write-timing/mode3-length  reachable from the base scene group, because the default write
 *                             schedule never writes at an edge and the base variants span SCX
 *                             0, 3 and 7, so the only way to reach it is a measured mode-3 length
 *                             that differs from 172 + (SCX & 7).
 *   3. write-timing/lock-edge reachable only from the --edge-probe variant, and only when the
 *                             core applies a write at hblank_start+0..2 that the SameBoy-sourced
 *                             model says is dropped, or drops one at mode3_start+0..2 that the
 *                             model says is applied.
 *   4. no-divergence          reachable when the renderer matches, every base length matches, and
 *                             the edge probe (if run) matches the adopted model.
 *
 * Two modes:
 *   --synthetic (default)  authored CGB scenes, no private cart, dot-accurate.
 *   --rom PATH             a local cart file, line-synchronous with the timestamped bus/PPU
 *                          observer. The cart file is read with a hard 8 MiB bound. Nothing from
 *                          it except aggregate census shape is ever printed.
 *
 * No cart identifier is printed by this tool in any mode. The salted id lives in the diagnosis
 * record, not here.
 */
#ifndef GBB_CORE_SOURCE_PATH
#define GBB_CORE_SOURCE_PATH "../src/core/gabbaboy.c"
#endif
#include GBB_CORE_SOURCE_PATH

#include <inttypes.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TRACE_FRAME_HALF_DOTS UINT64_C(140448)
#define TRACE_LINE_HALF_DOTS UINT64_C(912)
#define TRACE_VISIBLE_LINES 144u
#define TRACE_LINES_PER_FRAME 154u
#define TRACE_MAX_FRAMES 2000u /* bounds --frames; synthetic runs use 2, ROM traces use 60 */
#define TRACE_ROM_LIMIT (8u * 1024u * 1024u)
#define TRACE_SBUF_LIMIT (1u * 1024u * 1024u)

/* The SameBoy-sourced lock-edge model, in dots: CRAM is still writable for the first ~3 dots of
 * mode 3 and blocked for the first ~3 dots of HBlank. SameBoy marks the HBlank value "Todo:
 * Measure", so this is a secondary model, not a hardware oracle. */
#define TRACE_EDGE_DOTS 3u

typedef enum {
    TRACE_UNDECIDED = 0,
    TRACE_RENDERER_SAMPLING,
    TRACE_MODE3_LENGTH,
    TRACE_LOCK_EDGE,
    TRACE_NO_DIVERGENCE
} trace_decision;

static const char *decision_token(trace_decision d) {
    switch (d) {
    case TRACE_RENDERER_SAMPLING: return "renderer-sampling";
    case TRACE_MODE3_LENGTH: return "write-timing/mode3-length";
    case TRACE_LOCK_EDGE: return "write-timing/lock-edge";
    case TRACE_NO_DIVERGENCE: return "no-divergence";
    default: return "undecided";
    }
}

static double trace_sqrt(double x) {
    if (x <= 0.0) return 0.0;
    double r = x > 1.0 ? x : 1.0;
    for (int i = 0; i < 48; ++i) r = 0.5 * (r + x / r);
    return r;
}

/* ---------------------------------------------------------------------------------------------
 * Bounded growable text buffer for the rendered JSON (portable; no open_memstream).
 * ------------------------------------------------------------------------------------------- */
typedef struct {
    char *data;
    size_t len;
    size_t cap;
    int failed;
} sbuf;

static void sbuf_init(sbuf *b) { b->data = NULL; b->len = 0u; b->cap = 0u; b->failed = 0; }
static void sbuf_free(sbuf *b) { free(b->data); b->data = NULL; b->len = 0u; b->cap = 0u; }

static void sbuf_printf(sbuf *b, const char *fmt, ...) {
    if (b->failed) return;
    va_list ap, ap2;
    va_start(ap, fmt);
    va_copy(ap2, ap);
    const int need = vsnprintf(NULL, 0u, fmt, ap);
    va_end(ap);
    if (need < 0) { b->failed = 1; va_end(ap2); return; }
    const size_t want = b->len + (size_t)need + 1u;
    if (want > b->cap) {
        size_t next = b->cap != 0u ? b->cap : 4096u;
        while (next < want) {
            if (next > TRACE_SBUF_LIMIT / 2u) { next = TRACE_SBUF_LIMIT; break; }
            next *= 2u;
        }
        if (next < want || next > TRACE_SBUF_LIMIT) { b->failed = 1; va_end(ap2); return; }
        char *grown = realloc(b->data, next);
        if (grown == NULL) { b->failed = 1; va_end(ap2); return; }
        b->data = grown;
        b->cap = next;
    }
    vsnprintf(b->data + b->len, b->cap - b->len, fmt, ap2);
    va_end(ap2);
    b->len += (size_t)need;
}

/* ---------------------------------------------------------------------------------------------
 * Shared: shadow CRAM reconstruction.
 *
 * The CPU-side state is rebuilt from the write events themselves: the 0xFF68/0xFF6A index writes
 * set the index and auto-increment bit, and the 0xFF69/0xFF6B data writes apply the documented
 * mode-3 drop rule and auto-increment. This keeps the expected CRAM independent of reading the
 * live array after the fact. The documented drop rule is "blocked only in mode 3"; it matches the
 * core's predicate, so the comparison isolates renderer sampling from the edge model.
 * ------------------------------------------------------------------------------------------- */
typedef struct {
    uint8_t bcps;
    uint8_t bg_cram[64];
} shadow_cram;

static void shadow_init(shadow_cram *s) {
    /* The CGB post-boot fill is 0x7FFF per 16-bit word (white); replicate it explicitly rather
     * than reading the live array. */
    s->bcps = 0xC0u;
    for (unsigned word = 0u; word < 32u; ++word) {
        s->bg_cram[word * 2u] = 0xFFu;
        s->bg_cram[word * 2u + 1u] = 0x7Fu;
    }
}

static void shadow_index_write(shadow_cram *s, uint8_t value) {
    s->bcps = (uint8_t)(value & 0xBFu);
}

/* Applies the documented rule, then issues the real bus write so the core takes its own path.
 * Returns 1 when the write was applied (mode != 3 or LCD off), 0 when dropped. */
static int shadow_data_write(gbb_instance *m, shadow_cram *s, uint8_t value) {
    const unsigned idx = (unsigned)s->bcps & 0x3Fu;
    const int allowed = cpu_cram_access_allowed(m);
    if (allowed) s->bg_cram[idx] = value;
    if ((s->bcps & 0x80u) != 0u)
        s->bcps = (uint8_t)(0x80u | ((idx + 1u) & 0x3Fu));
    bus_write(m, 0xFF69u, value, 0u);
    return allowed;
}

/* ---------------------------------------------------------------------------------------------
 * Synthetic mode
 * ------------------------------------------------------------------------------------------- */
typedef struct {
    int seen;              /* a mode-3 interval was observed for this line */
    uint64_t mode3_start;  /* absolute half-dot of the mode-2 -> mode-3 transition */
    uint64_t mode3_end;    /* absolute half-dot of the mode-3 -> mode-0 transition */
    unsigned writes_mode2;
    unsigned writes_mode0;
    uint64_t first_write;
    uint64_t last_write;
    int cram_changed;      /* a live bg_cram byte changed between mode-3 start and end */
    uint8_t cram_start[64];
    uint8_t cpu_cram[64];  /* shadow CRAM at the mode-3 start */
    int renderer_sampled;  /* the renderer emitted the line's first pixel */
    uint16_t renderer_colour;
    int colour_mismatch;
    int edge_hblank_applied; /* core applied an early-HBlank write the model says is dropped */
    int edge_mode3_dropped;  /* core dropped an early-mode-3 write the model says is applied */
} line_acc;

typedef struct {
    const char *name;
    int base;      /* base group: the only group used for the length decision */
    uint8_t scx;
    int window;
    int objects;
} scene_variant;

static const scene_variant scene_variants[] = {
    {"base-scx0", 1, 0u, 0, 0},
    {"base-scx3", 1, 3u, 0, 0},
    {"base-scx7", 1, 7u, 0, 0},
    {"ext-window-1obj", 0, 0u, 1, 1},
    {"ext-window-10obj", 0, 0u, 1, 10},
};
#define SCENE_VARIANT_COUNT (sizeof(scene_variants) / sizeof(scene_variants[0]))

typedef struct {
    unsigned frames_finalised;
    unsigned visible_lines;      /* counted over every finalised frame */
    unsigned seen_last_frame;    /* visible lines with a mode-3 interval in the last frame */
    int any_cram_changed;
    int any_colour_mismatch;
    int any_length_delta;
    int any_edge_hblank_applied;
    int any_edge_mode3_dropped;
    int renderer_missing;
    unsigned max_abs_length_delta;
    unsigned min_writes;
    unsigned max_writes;
    unsigned min_mode3;
    unsigned max_mode3;
    line_acc last[TRACE_VISIBLE_LINES];
} variant_result;

static void make_guest(uint8_t rom[32768]) {
    memset(rom, 0, 32768u);
    rom[0x100u] = 0x3Eu; /* LD A,$91 */
    rom[0x101u] = 0x91u;
    rom[0x102u] = 0xE0u; /* LDH [$40],A */
    rom[0x103u] = 0x40u;
    rom[0x104u] = 0x18u; /* JR -2 */
    rom[0x105u] = 0xFEu;
    rom[0x143u] = 0x80u; /* CGB flag: CGB-only */
    rom[0x147u] = 0u;
    rom[0x148u] = 0u;
    rom[0x149u] = 0u;
    uint8_t checksum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i)
        checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14Du] = checksum;
}

/* Seed a CGB BG scene with a constant colour index of 1 in every pixel of tile 0, and a map
 * attribute that selects palette (row & 7) for every map row. The first pixel of any visible line
 * therefore uses palette ((ly>>3)&7) and index 1, independent of SCX. */
static void seed_scene(gbb_instance *m, const scene_variant *v) {
    /* Tile 0 at 0x8000: every pixel colour index 1 (low plane all ones, high plane zero). */
    for (unsigned row = 0u; row < 8u; ++row) {
        m->vram[0][row * 2u] = 0xFFu;
        m->vram[0][row * 2u + 1u] = 0x00u;
    }
    /* Both BG/window maps (0x1800 and 0x1C00) use tile 0 with palette (row & 7). */
    for (unsigned map = 0u; map < 2u; ++map) {
        const unsigned base = map == 0u ? 0x1800u : 0x1C00u;
        for (unsigned row = 0u; row < 32u; ++row) {
            for (unsigned col = 0u; col < 32u; ++col) {
                const unsigned at = base + row * 32u + col;
                m->vram[0][at] = 0u;                  /* tile 0 */
                m->vram[1][at] = (uint8_t)(row & 7u); /* palette = row & 7 */
            }
        }
    }
    m->scx = v->scx;
    m->scy = 0u;
    m->wx = 87u;   /* window starts at x = 80 when enabled */
    m->wy = 0u;
    uint8_t lcdc = 0x91u; /* LCD on, BG/window tile data at 0x8000, BG priority bit set */
    if (v->window) lcdc = (uint8_t)(lcdc | 0x20u);
    if (v->objects > 0) lcdc = (uint8_t)(lcdc | 0x02u); /* OBJ enable */
    /* Objects at x >= 40, so the first pixel (x = 0) is always BG. */
    for (int i = 0; i < v->objects; ++i) {
        const unsigned at = (unsigned)i * 4u;
        m->oam[at + 0u] = 16u;                    /* Y: rows 0..7 */
        m->oam[at + 1u] = (uint8_t)(40u + i * 8); /* X */
        m->oam[at + 2u] = 0u;                     /* tile 0 */
        m->oam[at + 3u] = 0u;                     /* attributes: palette 0, bank 0 */
    }
    m->lcdc = lcdc; /* staged here; the LCD is enabled through bus_write below */
}

static void clear_acc(line_acc acc[TRACE_VISIBLE_LINES]) {
    memset(acc, 0, sizeof(line_acc) * TRACE_VISIBLE_LINES);
}

static unsigned expected_mode3_dots(const scene_variant *v) {
    return 172u + (unsigned)(v->scx & 7u);
}

/* Colour check: the renderer's first-pixel colour against the CPU-side CRAM, for the authored
 * palette ((ly>>3)&7) and constant colour index 1. */
static void check_line_colour(line_acc *a, unsigned ly) {
    if (!a->seen || !a->renderer_sampled) return;
    const unsigned palette = (ly >> 3) & 7u;
    const unsigned index = 1u;
    const uint16_t expected = cram_colour(a->cpu_cram, palette, index);
    a->colour_mismatch = expected != a->renderer_colour;
}

static void finalise_frame(variant_result *r, const scene_variant *v,
                           line_acc acc[TRACE_VISIBLE_LINES]) {
    unsigned seen = 0u;
    for (unsigned ly = 0u; ly < TRACE_VISIBLE_LINES; ++ly) {
        line_acc *a = &acc[ly];
        if (!a->seen) continue;
        check_line_colour(a, ly);
        ++seen;
        const unsigned len = (unsigned)((a->mode3_end - a->mode3_start) / 2u);
        const unsigned writes = a->writes_mode2 + a->writes_mode0;
        if (len < r->min_mode3) r->min_mode3 = len;
        if (len > r->max_mode3) r->max_mode3 = len;
        if (writes < r->min_writes) r->min_writes = writes;
        if (writes > r->max_writes) r->max_writes = writes;
        if (a->cram_changed) r->any_cram_changed = 1;
        if (a->colour_mismatch) r->any_colour_mismatch = 1;
        if (a->edge_hblank_applied) r->any_edge_hblank_applied = 1;
        if (a->edge_mode3_dropped) r->any_edge_mode3_dropped = 1;
        if (!a->renderer_sampled) r->renderer_missing = 1;
        if (v->base) {
            const unsigned want = expected_mode3_dots(v);
            const unsigned delta = len > want ? len - want : want - len;
            if (delta != 0u) {
                r->any_length_delta = 1;
                if (delta > r->max_abs_length_delta) r->max_abs_length_delta = delta;
            }
        }
    }
    r->seen_last_frame = seen;
    r->visible_lines += seen;
    r->frames_finalised += 1u;
    memcpy(r->last, acc, sizeof(r->last));
}

static int run_synthetic_variant(const scene_variant *v, unsigned frames, int edge_probe,
                                 variant_result *out) {
    memset(out, 0, sizeof(*out));
    out->min_writes = UINT32_MAX;
    out->min_mode3 = UINT32_MAX;

    uint8_t guest[32768];
    make_guest(guest);
    gbb_instance *m = NULL;
    if (gbb_create(GBB_PROFILE_CGB_CPU_E, &m) != GBB_OK) return 0;
    if (gbb_load_rom(m, guest, sizeof(guest)) != GBB_OK) { gbb_destroy(m); return 0; }
    if (m->exec_mode != GBB_MODE_CGB) { gbb_destroy(m); return 0; }

    /* Clean PPU origin, as the boundary test does. */
    m->lcdc = 0u;
    m->ppu_mode = 0u;
    m->ppu_dot = 0u;
    m->ppu_half_phase = 0u;
    m->ly = 0u;
    m->lyc = 0u;
    m->ppu_stat_line = 0u;
    m->interrupt_flags = 0u;
    m->frame_generation = 0u;
    m->frame_completion_half_dots = 0u;
    memset(m->frame_working, 0, sizeof(m->frame_working));
    memset(m->rgb_working, 0, sizeof(m->rgb_working));
    seed_scene(m, v);

    shadow_cram shadow;
    shadow_init(&shadow);
    /* Auto-increment from index 0x14, matching the reported ramp's captured start. */
    shadow_index_write(&shadow, 0x94u);
    bus_write(m, 0xFF68u, 0x94u, 0u);

    /* Declared LCD-enable origin at half-dot 0. */
    m->instruction_start_half_dots = 0u;
    bus_write(m, 0xFF40u, m->lcdc, 0u);
    const uint64_t origin = m->time_half_dots;
    if (origin != 0u) { gbb_destroy(m); return 0; }

    line_acc acc[TRACE_VISIBLE_LINES];
    clear_acc(acc);

    const uint64_t total = (uint64_t)frames * TRACE_FRAME_HALF_DOTS;
    uint8_t prev_ly = 0xFFu;
    uint8_t prev_mode = m->ppu_mode;
    uint8_t prev_output_x = m->ppu_output_x;
    int countdown = 0;
    int pending_edge_mode3 = 0;
    int pending_edge_hblank = 0;
    uint64_t edge_mode3_time = 0u;
    uint64_t edge_hblank_time = 0u;
    uint64_t ramp = 0u;
    int failed = 0;

    for (uint64_t rel = 1u; rel <= total && !failed; ++rel) {
        advance_devices_to(m, origin + rel);
        if (m->time_half_dots != origin + rel) { failed = 1; break; }
        m->instruction_start_half_dots = m->time_half_dots;
        const uint64_t now = m->time_half_dots;
        const uint8_t ly = m->ly;
        const uint8_t mode = m->ppu_mode;

        /* Frame boundary: line 153 wrapped back to 0. */
        if (prev_ly == TRACE_LINES_PER_FRAME - 1u && ly == 0u) {
            finalise_frame(out, v, acc);
            clear_acc(acc);
        }
        /* New visible line: arm the write cadence at mode-2 dot 0 of the line. */
        const int new_line = ly != prev_ly && ly < TRACE_VISIBLE_LINES;
        if (new_line) {
            countdown = 16; /* 8 dots after the line start, then every 13 half-dots */
            pending_edge_mode3 = 0;
            pending_edge_hblank = 0;
        }

        if (ly < TRACE_VISIBLE_LINES) {
            line_acc *a = &acc[ly];
            /* Mode 2 -> 3: snapshot the CPU-side and live CRAM. */
            if (prev_mode != 3u && mode == 3u) {
                a->seen = 1;
                a->mode3_start = now;
                memcpy(a->cram_start, m->bg_cram, sizeof(a->cram_start));
                memcpy(a->cpu_cram, shadow.bg_cram, sizeof(a->cpu_cram));
                if (edge_probe) {
                    pending_edge_mode3 = 1;
                    edge_mode3_time = now + 2u;
                }
            }
            /* Mode 3 -> 0: compare live CRAM and schedule the HBlank edge write. */
            if (prev_mode == 3u && mode == 0u) {
                a->mode3_end = now;
                if (memcmp(a->cram_start, m->bg_cram, sizeof(a->cram_start)) != 0)
                    a->cram_changed = 1;
                if (edge_probe) {
                    pending_edge_hblank = 1;
                    edge_hblank_time = now + 1u;
                }
            }
            /* Renderer-side read at the first emitted pixel of the line. */
            if (mode == 3u && prev_output_x == 0u && m->ppu_output_x == 1u &&
                !a->renderer_sampled) {
                a->renderer_sampled = 1;
                a->renderer_colour = m->rgb_working[(unsigned)ly * GBB_FRAME_WIDTH];
            }

            /* Edge probe writes are the only source for the lock-edge decision. */
            if (edge_probe && pending_edge_mode3 && now == edge_mode3_time) {
                pending_edge_mode3 = 0;
                /* The model says CRAM is still writable in the first ~3 dots of mode 3; the
                 * core drops it. Reachable only here. */
                if (!cpu_cram_access_allowed(m)) a->edge_mode3_dropped = 1;
                shadow_data_write(m, &shadow, (uint8_t)(0x5Au + (ramp & 0xFFu)));
                ramp += 1u;
            }
            if (edge_probe && pending_edge_hblank && now == edge_hblank_time) {
                pending_edge_hblank = 0;
                /* The model says CRAM is blocked in the first ~3 dots of HBlank; the core
                 * applies it. Reachable only here. */
                if (cpu_cram_access_allowed(m)) a->edge_hblank_applied = 1;
                shadow_data_write(m, &shadow, (uint8_t)(0xA5u + (ramp & 0xFFu)));
                ramp += 1u;
            }

            /* Normal line-synchronised ramp cadence. It never writes in the first 3 dots of
             * HBlank by construction and never during mode 3. The arming step is skipped so the
             * first write lands 16 half-dots after the line start on every line. */
            if (!new_line && countdown > 0) {
                --countdown;
                if (countdown == 0) {
                    int can_write = 0;
                    if (mode == 2u) {
                        can_write = 1;
                    } else if (mode == 0u && a->mode3_end > a->mode3_start) {
                        const unsigned hblank_dot =
                            (unsigned)(((a->mode3_end % TRACE_FRAME_HALF_DOTS) %
                                        TRACE_LINE_HALF_DOTS) / 2u);
                        const unsigned dot =
                            (unsigned)(((now % TRACE_FRAME_HALF_DOTS) % TRACE_LINE_HALF_DOTS) / 2u);
                        if (dot >= hblank_dot + 3u) can_write = 1;
                    }
                    if (can_write) {
                        if (a->writes_mode2 + a->writes_mode0 == 0u) a->first_write = now;
                        a->last_write = now;
                        if (mode == 2u) a->writes_mode2 += 1u;
                        else a->writes_mode0 += 1u;
                        shadow_data_write(m, &shadow, (uint8_t)(ramp & 0xFFu));
                        ramp += 1u;
                    }
                    countdown = 13;
                }
            }
        }

        prev_ly = ly;
        prev_mode = mode;
        prev_output_x = m->ppu_output_x;
    }

    gbb_destroy(m);
    if (failed) return 0;
    if (out->frames_finalised == 0u) return 0;
    return 1;
}

static trace_decision synthetic_decision(const variant_result *r,
                                         const scene_variant *v, int edge_probe) {
    /* Branch 1: renderer sampling. Reachable when live CRAM changes during mode 3 or a line's
     * rendered first-pixel colour disagrees with the CPU-side reconstruction. */
    if (r->any_cram_changed || r->any_colour_mismatch) return TRACE_RENDERER_SAMPLING;
    /* Branch 2: mode-3 length. Reachable from the base group only. */
    if (v->base && r->any_length_delta) return TRACE_MODE3_LENGTH;
    /* Branch 3: lock edge. Reachable only from the --edge-probe variant. */
    if (edge_probe && (r->any_edge_hblank_applied || r->any_edge_mode3_dropped))
        return TRACE_LOCK_EDGE;
    /* Branch 4. */
    return TRACE_NO_DIVERGENCE;
}

static void print_variant_json(sbuf *b, const scene_variant *v, const variant_result *r,
                               int edge_probe) {
    sbuf_printf(b, "    {\"variant\":\"%s\",\"group\":\"%s\",\"scx\":%u,\"window\":%d,\"objects\":%d,\n",
                v->name, v->base ? "base" : "extended", (unsigned)v->scx, v->window, v->objects);
    sbuf_printf(b, "     \"frames\":%u,\"visible_lines\":%u,\"seen_last_frame\":%u,\n",
                r->frames_finalised, r->visible_lines, r->seen_last_frame);
    sbuf_printf(b, "     \"mode3_expected\":%u,\"mode3_min\":%u,\"mode3_max\":%u,\"max_abs_length_delta\":%u,\n",
                expected_mode3_dots(v), r->min_mode3, r->max_mode3, r->max_abs_length_delta);
    sbuf_printf(b, "     \"writes_min\":%u,\"writes_max\":%u,\n", r->min_writes, r->max_writes);
    sbuf_printf(b, "     \"cram_changed\":%s,\"colour_mismatch\":%s,\"renderer_missing\":%s,\n",
                r->any_cram_changed ? "true" : "false",
                r->any_colour_mismatch ? "true" : "false",
                r->renderer_missing ? "true" : "false");
    sbuf_printf(b, "     \"edge_probe\":%s,\"edge_hblank_applied\":%s,\"edge_mode3_dropped\":%s,\n",
                edge_probe ? "true" : "false",
                r->any_edge_hblank_applied ? "true" : "false",
                r->any_edge_mode3_dropped ? "true" : "false");
    sbuf_printf(b, "     \"census\":[");
    for (unsigned ly = 0u; ly < TRACE_VISIBLE_LINES; ++ly) {
        const line_acc *a = &r->last[ly];
        const unsigned len = a->seen ? (unsigned)((a->mode3_end - a->mode3_start) / 2u) : 0u;
        sbuf_printf(b, "%s{\"ly\":%u,\"mode3\":%u,\"w2\":%u,\"w0\":%u}",
                    ly == 0u ? "" : ",", ly, len, a->writes_mode2, a->writes_mode0);
    }
    sbuf_printf(b, "]}\n");
}

/* ---------------------------------------------------------------------------------------------
 * ROM mode
 * ------------------------------------------------------------------------------------------- */
#define ROM_BUS_CAP 32768u
#define ROM_PPU_CAP 8192u

static gbb_test_bus_event rom_bus[ROM_BUS_CAP];
static gbb_test_bus_event rom_ppu[ROM_PPU_CAP];

typedef struct {
    uint8_t current_mode;
    uint8_t current_ly;
    uint8_t current_scx;
    uint8_t line_scx;
    int have_ly;
    int line_active;
    uint64_t line_start;      /* absolute half-dot of the current line's LY event */
    uint64_t line_mode3_start;
    uint64_t line_mode3_end;
    unsigned line_writes;
    unsigned line_writes_mode2;
    unsigned line_writes_mode0;
    int line_edge_early;
    int line_edge_mode3;

    unsigned visible_lines;
    unsigned min_writes;
    unsigned max_writes;
    unsigned min_mode3;
    unsigned max_mode3;
    unsigned any_length_delta;
    unsigned max_abs_length_delta;
    uint64_t sum_window;
    uint64_t sum_writes;
    uint64_t sum_window_writes;
    uint64_t sum_window2;
    uint64_t sum_writes2;
    unsigned edge_lines;
    unsigned mode3_write_lines;
    unsigned pre_lcd_writes;
    unsigned unassociated_writes;
    unsigned total_mode0;
    unsigned total_mode1;
    unsigned total_mode2;
    unsigned total_mode3;
    unsigned total_bg_writes;
    unsigned total_obj_writes;
    unsigned shadow_mismatch_chunks;
    uint8_t shadow_bcps;
    uint8_t shadow_ocps;
    uint8_t shadow_bg[64];
    uint8_t shadow_obj[64];
    int min_hblank_offset;
    int max_hblank_offset;
    unsigned write_hist[64];
    int saw_double_speed;
    uint8_t chunk_speed;
    uint8_t line_speed;
    unsigned double_speed_lines;
    unsigned single_speed_lines;
    int scene_has_window;
    int scene_has_objects;
} rom_trace;

static void rom_start_line(rom_trace *t, uint8_t ly, uint64_t start_time) {
    t->line_active = 1;
    t->current_ly = ly;
    t->line_start = start_time;
    t->line_mode3_start = 0u;
    t->line_mode3_end = 0u;
    t->line_writes = 0u;
    t->line_writes_mode2 = 0u;
    t->line_writes_mode0 = 0u;
    t->line_edge_early = 0;
    t->line_edge_mode3 = 0;
    t->line_speed = t->chunk_speed;
    t->line_scx = t->current_scx;
}

static void rom_finalise_line(rom_trace *t) {
    if (!t->line_active) return;
    t->line_active = 0;
    if (t->current_ly >= TRACE_VISIBLE_LINES) return;
    if (t->line_mode3_start == 0u || t->line_mode3_end <= t->line_mode3_start) return;
    const unsigned len = (unsigned)((t->line_mode3_end - t->line_mode3_start) / 2u);
    const unsigned window = 456u > len ? 456u - len : 0u;
    const unsigned writes = t->line_writes;
    if (len < t->min_mode3) t->min_mode3 = len;
    if (len > t->max_mode3) t->max_mode3 = len;
    if (writes < t->min_writes) t->min_writes = writes;
    if (writes > t->max_writes) t->max_writes = writes;
    if (writes < 64u) t->write_hist[writes] += 1u;
    t->sum_window += window;
    t->sum_writes += writes;
    t->sum_window_writes += (uint64_t)window * writes;
    t->sum_window2 += (uint64_t)window * window;
    t->sum_writes2 += (uint64_t)writes * writes;
    if (t->line_edge_early || t->line_edge_mode3) t->edge_lines += 1u;
    if (t->line_edge_mode3) t->mode3_write_lines += 1u;
    if (t->line_speed) t->double_speed_lines += 1u;
    else t->single_speed_lines += 1u;
    /* The base length contract applies only to a no-window, no-object scene; the record applies
     * it after the final scene shape is known. Compute the delta here for that later decision. */
    const unsigned want = 172u + (unsigned)(t->line_scx & 7u);
    const unsigned delta = len > want ? len - want : want - len;
    if (delta != 0u) {
        t->any_length_delta += 1u;
        if (delta > t->max_abs_length_delta) t->max_abs_length_delta = delta;
    }
    t->visible_lines += 1u;
}

static void rom_ppu_event(rom_trace *t, const gbb_test_bus_event *e) {
    if (e->address == 0xFF41u && e->access == 4u) {
        const uint8_t newmode = e->value;
        if (newmode == 3u && t->current_mode != 3u && t->line_active) {
            t->line_mode3_start = e->time_half_dots;
            t->line_scx = t->current_scx;
        } else if (newmode == 0u && t->current_mode == 3u && t->line_active) {
            t->line_mode3_end = e->time_half_dots;
        }
        t->current_mode = newmode;
    } else if (e->address == 0xFF44u && e->access == 6u) {
        if (!t->have_ly) {
            t->have_ly = 1;
            rom_start_line(t, e->value, e->time_half_dots);
        } else if (e->value != t->current_ly) {
            rom_finalise_line(t);
            rom_start_line(t, e->value, e->time_half_dots);
        }
    }
}

static void rom_bus_event(rom_trace *t, const gbb_test_bus_event *e) {
    if (e->access != 2u) return;
    if (e->address == 0xFF68u) {
        t->shadow_bcps = (uint8_t)(e->value & 0xBFu);
        return;
    }
    if (e->address == 0xFF6Au) {
        t->shadow_ocps = (uint8_t)(e->value & 0xBFu);
        return;
    }
    if (e->address == 0xFF69u || e->address == 0xFF6Bu) {
        /* Reconstruct the CPU-side CRAM exactly as the documented rule says, using the mode at
         * the write time, so a later comparison isolates whether the core applied the write the
         * same way. */
        uint8_t *idx_reg = e->address == 0xFF69u ? &t->shadow_bcps : &t->shadow_ocps;
        uint8_t *arr = e->address == 0xFF69u ? t->shadow_bg : t->shadow_obj;
        const unsigned idx = (unsigned)*idx_reg & 0x3Fu;
        const int allowed = !t->have_ly || t->current_mode != 3u;
        if (allowed) arr[idx] = e->value;
        if ((*idx_reg & 0x80u) != 0u)
            *idx_reg = (uint8_t)(0x80u | ((idx + 1u) & 0x3Fu));
        if (e->address == 0xFF69u) t->total_bg_writes += 1u;
        else t->total_obj_writes += 1u;

        if (!t->have_ly) { t->pre_lcd_writes += 1u; return; }
        if (!t->line_active) { t->unassociated_writes += 1u; return; }
        t->line_writes += 1u;
        if (t->current_mode == 2u) { t->line_writes_mode2 += 1u; t->total_mode2 += 1u; }
        else if (t->current_mode == 0u) { t->line_writes_mode0 += 1u; t->total_mode0 += 1u; }
        else if (t->current_mode == 1u) t->total_mode1 += 1u;
        if (t->current_mode == 3u) { t->line_edge_mode3 = 1; t->total_mode3 += 1u; }
        if (t->current_mode == 0u && t->line_mode3_end > t->line_mode3_start) {
            /* Dots relative to this line's actual LY-event start, not absolute time: the cart
             * enables the LCD at a non-zero time, so absolute-time modulo would be misaligned. */
            const unsigned write_dot =
                (unsigned)((e->time_half_dots - t->line_start) / 2u);
            const unsigned hb_dot =
                (unsigned)((t->line_mode3_end - t->line_start) / 2u);
            const int offset = (int)write_dot - (int)hb_dot;
            if (offset < t->min_hblank_offset) t->min_hblank_offset = offset;
            if (offset > t->max_hblank_offset) t->max_hblank_offset = offset;
            if (offset >= 0 && offset <= (int)(TRACE_EDGE_DOTS - 1u))
                t->line_edge_early = 1;
        }
    } else if (e->address == 0xFF43u) {
        t->current_scx = e->value;
    }
}

static double rom_correlation(const rom_trace *t) {
    if (t->visible_lines < 2u) return 0.0;
    const double n = (double)t->visible_lines;
    const double sx = (double)t->sum_window;
    const double sy = (double)t->sum_writes;
    const double sxy = (double)t->sum_window_writes;
    const double sx2 = (double)t->sum_window2;
    const double sy2 = (double)t->sum_writes2;
    const double denom = (n * sx2 - sx * sx) * (n * sy2 - sy * sy);
    if (denom <= 0.0) return 0.0;
    return (n * sxy - sx * sy) / trace_sqrt(denom);
}

static int read_bounded(const char *path, uint8_t **out, size_t *out_size) {
    FILE *f = fopen(path, "rb");
    if (f == NULL) return 0;
    uint8_t *buf = NULL;
    size_t cap = 0u, size = 0u;
    int ok = 1;
    for (;;) {
        if (size == cap) {
            if (cap >= TRACE_ROM_LIMIT) { ok = 0; break; }
            size_t next = cap == 0u ? 65536u : cap * 2u;
            if (next > TRACE_ROM_LIMIT) next = TRACE_ROM_LIMIT;
            uint8_t *grown = realloc(buf, next);
            if (grown == NULL) { ok = 0; break; }
            buf = grown;
            cap = next;
        }
        const size_t got = fread(buf + size, 1u, cap - size, f);
        size += got;
        if (got == 0u) break;
    }
    if (ferror(f)) ok = 0;
    fclose(f);
    if (!ok || size == 0u || size > TRACE_ROM_LIMIT) { free(buf); return 0; }
    *out = buf;
    *out_size = size;
    return 1;
}

static int run_rom_mode(const char *path, unsigned frames, int require_complete,
                        trace_decision *out_decision, rom_trace *out_trace) {
    uint8_t *rom = NULL;
    size_t rom_size = 0u;
    if (!read_bounded(path, &rom, &rom_size)) return 0;
    gbb_instance *m = NULL;
    if (gbb_create(GBB_PROFILE_CGB_CPU_E, &m) != GBB_OK) { free(rom); return 0; }
    if (gbb_load_rom(m, rom, rom_size) != GBB_OK) { gbb_destroy(m); free(rom); return 0; }
    free(rom);

    rom_trace t;
    memset(&t, 0, sizeof(t));
    t.current_mode = 0xFFu;
    t.current_ly = 0xFFu;
    t.min_writes = UINT32_MAX;
    t.min_mode3 = UINT32_MAX;
    t.min_hblank_offset = INT32_MAX;
    t.max_hblank_offset = INT32_MIN;
    t.shadow_bcps = 0xC0u;
    t.shadow_ocps = 0xC0u;
    for (unsigned word = 0u; word < 32u; ++word) {
        t.shadow_bg[word * 2u] = 0xFFu;
        t.shadow_bg[word * 2u + 1u] = 0x7Fu;
        t.shadow_obj[word * 2u] = 0xFFu;
        t.shadow_obj[word * 2u + 1u] = 0x7Fu;
    }

    gbb_test_observer_set(m, rom_bus, ROM_BUS_CAP);
    gbb_test_ppu_observer_set(m, rom_ppu, ROM_PPU_CAP);

    const uint64_t end = (uint64_t)frames * TRACE_FRAME_HALF_DOTS;
    int ok = 1;
    while (m->time_half_dots < end && ok) {
        uint64_t budget = end - m->time_half_dots;
        if (budget > TRACE_LINE_HALF_DOTS) budget = TRACE_LINE_HALF_DOTS;
        t.chunk_speed = m->double_speed;
        const gbb_run_result r = gbb_run(m, budget, NULL, 0);
        if (m->double_speed) t.saw_double_speed = 1;
        if (r.reason != GBB_STOP_BUDGET && r.reason != GBB_STOP_HALTED_IDLE) {
            fprintf(stderr, "trace_cram_raster: rom run stopped with reason %d\n", (int)r.reason);
            ok = 0;
            break;
        }
        const size_t bus_count = gbb_test_observer_count(m);
        const size_t ppu_count = gbb_test_ppu_observer_count(m);
        size_t j = 0u;
        for (size_t i = 0u; i < bus_count; ++i) {
            while (j < ppu_count && rom_ppu[j].time_half_dots <= rom_bus[i].time_half_dots) {
                rom_ppu_event(&t, &rom_ppu[j]);
                ++j;
            }
            rom_bus_event(&t, &rom_bus[i]);
        }
        while (j < ppu_count) {
            rom_ppu_event(&t, &rom_ppu[j]);
            ++j;
        }
        /* Re-arm both observers with the same buffers (the setter resets the count). */
        gbb_test_observer_set(m, rom_bus, ROM_BUS_CAP);
        gbb_test_ppu_observer_set(m, rom_ppu, ROM_PPU_CAP);
        /* The core's live CRAM should equal the CPU-side reconstruction from the write log at
         * this chunk boundary. A mismatch means the core applied a write differently than the
         * documented rule (the register model). */
        if (memcmp(t.shadow_bg, m->bg_cram, sizeof(t.shadow_bg)) != 0 ||
            memcmp(t.shadow_obj, m->obj_cram, sizeof(t.shadow_obj)) != 0)
            t.shadow_mismatch_chunks += 1u;
        if (r.consumed_half_dots == 0u) break; /* within one instruction of the end */
    }
    rom_finalise_line(&t);

    /* Scene shape at the end: window and object presence decide whether the base length contract
     * may be applied to this cart. */
    t.scene_has_window = (m->lcdc & 0x20u) != 0u;
    t.scene_has_objects = 0;
    for (unsigned i = 0u; i < 40u; ++i) {
        const uint8_t y = m->oam[i * 4u];
        if (y > 0u && y < 160u) { t.scene_has_objects = 1; break; }
    }
    gbb_destroy(m);
    if (!ok) return 0;
    if (t.visible_lines == 0u) return 0;
    if (require_complete && t.unassociated_writes != 0u) return 0;

    trace_decision d;
    const int base_applies = !t.scene_has_window && !t.scene_has_objects;
    if (t.edge_lines != 0u) {
        d = TRACE_LOCK_EDGE;
    } else if (base_applies && t.any_length_delta != 0u) {
        d = TRACE_MODE3_LENGTH;
    } else {
        /* The renderer-sampling branch is not reachable from the ROM trace: the core drops every
         * CRAM data write issued during mode 3 (the plain mode-3 predicate), so live CRAM cannot
         * change during mode 3. Any mode-3 write therefore appears in mode3_write_lines but
         * changes nothing. The synthetic run is the renderer check. */
        d = TRACE_NO_DIVERGENCE;
    }
    *out_decision = d;
    *out_trace = t;
    return 1;
}

/* ---------------------------------------------------------------------------------------------
 * main
 * ------------------------------------------------------------------------------------------- */
typedef struct {
    int synthetic;
    int edge_probe;
    int fail_on_divergence;
    int require_complete;
    unsigned frames;
    const char *variant;
    const char *json_path;
    const char *rom_path;
} options;

static int parse_options(int argc, char **argv, options *o) {
    memset(o, 0, sizeof(*o));
    o->synthetic = 1;
    o->frames = 2u;
    for (int i = 1; i < argc; ++i) {
        const char *a = argv[i];
        if (strcmp(a, "--synthetic") == 0) {
            o->synthetic = 1;
        } else if (strcmp(a, "--edge-probe") == 0) {
            o->edge_probe = 1;
        } else if (strcmp(a, "--fail-on-divergence") == 0) {
            o->fail_on_divergence = 1;
        } else if (strcmp(a, "--require-complete") == 0) {
            o->require_complete = 1;
        } else if (strcmp(a, "--frames") == 0 && i + 1 < argc) {
            o->frames = (unsigned)strtoul(argv[++i], NULL, 10);
        } else if (strcmp(a, "--variant") == 0 && i + 1 < argc) {
            o->variant = argv[++i];
        } else if (strcmp(a, "--json") == 0 && i + 1 < argc) {
            o->json_path = argv[++i];
        } else if (strcmp(a, "--rom") == 0 && i + 1 < argc) {
            o->rom_path = argv[++i];
            o->synthetic = 0;
        } else {
            fprintf(stderr, "trace_cram_raster: unknown argument %s\n", a);
            return 0;
        }
    }
    if (o->frames == 0u || o->frames > TRACE_MAX_FRAMES) return 0;
    return 1;
}

/* Fail closed if the rendered output carries a 64-hex digest or a home/staging path. The tool
 * prints neither, so this is a defensive check under --require-complete. */
static int output_looks_private(const char *text) {
    size_t run = 0u;
    for (const char *p = text; *p != '\0'; ++p) {
        const char c = *p;
        const int hex = (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F');
        if (hex) {
            if (++run >= 64u) return 1;
        } else {
            run = 0u;
        }
    }
    return strstr(text, "/Users/") != NULL || strstr(text, "/home/") != NULL ||
           strstr(text, "/tmp/") != NULL;
}

int main(int argc, char **argv) {
    options o;
    if (!parse_options(argc, argv, &o)) {
        fprintf(stderr, "usage: trace_cram_raster [--synthetic|--rom PATH] [--variant NAME] "
                        "[--frames N] [--edge-probe] [--json PATH] [--fail-on-divergence] "
                        "[--require-complete]\n");
        return 2;
    }

    if (o.rom_path != NULL) {
        trace_decision d = TRACE_UNDECIDED;
        rom_trace t;
        if (!run_rom_mode(o.rom_path, o.frames, o.require_complete, &d, &t)) {
            fprintf(stderr, "trace_cram_raster: rom trace failed\n");
            return 2;
        }
        const double corr = rom_correlation(&t);
        const int tracks = corr > 0.3;
        sbuf b;
        sbuf_init(&b);
        sbuf_printf(&b, "{\"mode\":\"rom\",\"decision\":\"%s\",\n", decision_token(d));
        sbuf_printf(&b, " \"visible_lines\":%u,\"writes_min\":%u,\"writes_max\":%u,\n",
                    t.visible_lines, t.min_writes, t.max_writes);
        sbuf_printf(&b, " \"mode3_min\":%u,\"mode3_max\":%u,\n", t.min_mode3, t.max_mode3);
        sbuf_printf(&b, " \"writes_track_writable_window\":%s,\"window_write_correlation\":%.3f,\n",
                    tracks ? "true" : "false", corr);
        sbuf_printf(&b, " \"edge_lines\":%u,\"mode3_write_lines\":%u,\n",
                    t.edge_lines, t.mode3_write_lines);
        sbuf_printf(&b, " \"cram_writes_mode0\":%u,\"mode1\":%u,\"mode2\":%u,\"mode3\":%u,\n",
                    t.total_mode0, t.total_mode1, t.total_mode2, t.total_mode3);
        sbuf_printf(&b, " \"bg_writes\":%u,\"obj_writes\":%u,\"shadow_mismatch_chunks\":%u,\n",
                    t.total_bg_writes, t.total_obj_writes, t.shadow_mismatch_chunks);
        sbuf_printf(&b, " \"saw_double_speed\":%s,\"double_speed_lines\":%u,\"single_speed_lines\":%u,\"write_hist\":[",
                    t.saw_double_speed ? "true" : "false",
                    t.double_speed_lines, t.single_speed_lines);
        {
            int hfirst = 1;
            for (unsigned k = 0u; k < 64u; ++k) {
                if (t.write_hist[k] == 0u) continue;
                sbuf_printf(&b, "%s{\"writes\":%u,\"lines\":%u}", hfirst ? "" : ",", k, t.write_hist[k]);
                hfirst = 0;
            }
        }
        sbuf_printf(&b, "],\n");
        sbuf_printf(&b, " \"hblank_offset_min\":%d,\"hblank_offset_max\":%d,\n",
                    t.min_hblank_offset, t.max_hblank_offset);
        sbuf_printf(&b, " \"pre_lcd_writes\":%u,\"unassociated_writes\":%u,\n",
                    t.pre_lcd_writes, t.unassociated_writes);
        sbuf_printf(&b, " \"base_contract_applies\":%s,\"max_abs_length_delta\":%u,\n",
                    (!t.scene_has_window && !t.scene_has_objects) ? "true" : "false",
                    t.max_abs_length_delta);
        sbuf_printf(&b, " \"scene_has_window\":%s,\"scene_has_objects\":%s}\n",
                    t.scene_has_window ? "true" : "false",
                    t.scene_has_objects ? "true" : "false");
        sbuf_printf(&b, "decision=%s\n", decision_token(d));
        if (b.failed) { sbuf_free(&b); return 2; }
        if (o.require_complete && output_looks_private(b.data)) {
            fprintf(stderr, "trace_cram_raster: output looks private\n");
            sbuf_free(&b);
            return 2;
        }
        if (o.json_path != NULL) {
            FILE *f = fopen(o.json_path, "wb");
            if (f != NULL) { fwrite(b.data, 1u, b.len, f); fclose(f); }
        }
        fputs(b.data, stdout);
        sbuf_free(&b);
        if (o.fail_on_divergence && d != TRACE_NO_DIVERGENCE) return 1;
        return 0;
    }

    /* Synthetic mode. */
    int any_renderer = 0, any_length = 0, any_lock = 0, ran = 0, incomplete = 0;
    sbuf b;
    sbuf_init(&b);
    sbuf_printf(&b, "{\"mode\":\"synthetic\",\"edge_probe\":%s,\"frames\":%u,\n",
                o.edge_probe ? "true" : "false", o.frames);
    sbuf_printf(&b, " \"variants\":[\n");
    int first = 1;
    for (size_t vi = 0u; vi < SCENE_VARIANT_COUNT; ++vi) {
        const scene_variant *v = &scene_variants[vi];
        if (o.variant != NULL && strcmp(o.variant, v->name) != 0) continue;
        variant_result r;
        if (!run_synthetic_variant(v, o.frames, o.edge_probe, &r)) {
            fprintf(stderr, "trace_cram_raster: variant %s failed\n", v->name);
            sbuf_free(&b);
            return 2;
        }
        ran = 1;
        if (r.seen_last_frame < TRACE_VISIBLE_LINES || r.renderer_missing) incomplete = 1;
        const trace_decision d = synthetic_decision(&r, v, o.edge_probe);
        if (d == TRACE_RENDERER_SAMPLING) any_renderer = 1;
        else if (d == TRACE_MODE3_LENGTH) any_length = 1;
        else if (d == TRACE_LOCK_EDGE) any_lock = 1;
        if (!first) sbuf_printf(&b, ",\n");
        first = 0;
        print_variant_json(&b, v, &r, o.edge_probe);
    }
    sbuf_printf(&b, "\n ]}\n");
    if (b.failed) { sbuf_free(&b); return 2; }
    if (!ran) {
        fprintf(stderr, "trace_cram_raster: no variant matched\n");
        sbuf_free(&b);
        return 2;
    }

    const trace_decision overall = any_renderer ? TRACE_RENDERER_SAMPLING
        : any_length ? TRACE_MODE3_LENGTH
        : any_lock ? TRACE_LOCK_EDGE
        : TRACE_NO_DIVERGENCE;
    sbuf_printf(&b, "decision=%s\n", decision_token(overall));
    if (b.failed) { sbuf_free(&b); return 2; }

    if (o.require_complete) {
        if (incomplete) {
            fprintf(stderr, "trace_cram_raster: incomplete evidence\n");
            sbuf_free(&b);
            return 2;
        }
        if (output_looks_private(b.data)) {
            fprintf(stderr, "trace_cram_raster: output looks private\n");
            sbuf_free(&b);
            return 2;
        }
    }
    if (o.json_path != NULL) {
        FILE *f = fopen(o.json_path, "wb");
        if (f != NULL) { fwrite(b.data, 1u, b.len, f); fclose(f); }
    }
    fputs(b.data, stdout);
    sbuf_free(&b);
    if (o.fail_on_divergence && overall != TRACE_NO_DIVERGENCE) return 1;
    return 0;
}
