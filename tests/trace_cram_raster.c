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
 * Double-speed writable-window differential (plan 40-02).
 *
 * The reported cart runs in double speed on essentially every visible line and rewrites CRAM every
 * line in mode 2 and mode 0. This record measures, per visible line: the applied CRAM data write
 * count, the BCPS index at line start and end, the mode-2 and mode-0 split, the first and last
 * write dot, the mode-3 length, the writable dots (456 minus the length), the observed dots per
 * write and window_delta. It also records the count series and its alternation period.
 *
 * Two honest limits, stated in the output as well as here:
 *   - The literal dots-per-write ratio is derived from the same count it would test, so
 *     count - floor(writable / (writable / count)) is an identity. window_delta therefore uses the
 *     line's median inter-write spacing, which is guest-code cadence (speed-fixed in CPU ticks)
 *     and not derived from the count. A line-varying window_delta means the count is not explained
 *     by the writable window.
 *   - The libretro lane exposes no reference write count. The count comparison is against the
 *     hardware-derived writable-window arithmetic; the lane is the frame-level oracle. The
 *     decision is ds-internal-timing only when the counts match the arithmetic and the lane's
 *     frame landmarks diverge.
 * ------------------------------------------------------------------------------------------- */
#define DS_LANE_MATCH 12.0 /* the lane's own scene-match threshold, in fingerprint units */
#define DS_MAX_SAMPLES 256u
#define DS_MAX_LANDMARK 400u

typedef struct {
    unsigned ly;
    unsigned count;
    unsigned w2;
    unsigned w0;
    unsigned bcps_start;
    unsigned bcps_end;
    int first_dot;      /* dots after the line start, -1 when no write */
    int last_dot;
    unsigned mode3;     /* mode-3 length in dots */
    unsigned writable;  /* 456 - mode3 */
    double observed_dpw;/* writable / count, the literal (circular) ratio */
    double cadence;     /* median inter-write spacing in dots */
    double min_spacing; /* smallest inter-write spacing in dots */
    int window_delta;   /* count - floor(writable / observed_dpw): an identity, see below */
    unsigned capacity;  /* floor(writable / min_spacing) + 1: most writes the window can hold */
    int within_capacity;
    unsigned speed;     /* observed double_speed bit for the line */
} ds_line;

typedef struct {
    ds_line lines[TRACE_VISIBLE_LINES];
    uint8_t present[TRACE_VISIBLE_LINES];
    unsigned lines_seen;
    unsigned period;      /* alternation period of the count series, 0 when none <= 8 */
    unsigned count_min;
    unsigned count_max;
    int delta_min;
    int delta_max;
    int inconsistent;     /* a count is not explained by the writable window */
    int dropped_writes;   /* an applied mode-3 write or a write with lost association */
    int lane_compared;
    int lane_diverged;
    int lane_first_diff;  /* first differing sample frame, -1 when none */
    char lane_note[192];
} ds_report;

static void ds_report_init(ds_report *r) {
    memset(r, 0, sizeof(*r));
    r->count_min = UINT32_MAX;
    r->count_max = 0u;
    r->delta_min = INT32_MAX;
    r->delta_max = INT32_MIN;
    r->lane_first_diff = -1;
}

static double ds_median_dots(const uint64_t *spacings, unsigned n) {
    if (n == 0u) return 0.0;
    uint64_t tmp[64];
    unsigned m = n < 64u ? n : 64u;
    memcpy(tmp, spacings, (size_t)m * sizeof(uint64_t));
    for (unsigned i = 1u; i < m; ++i) {
        const uint64_t v = tmp[i];
        unsigned j = i;
        while (j > 0u && tmp[j - 1u] > v) { tmp[j] = tmp[j - 1u]; --j; }
        tmp[j] = v;
    }
    const uint64_t med = (m & 1u) != 0u ? tmp[m / 2u] : (tmp[m / 2u - 1u] + tmp[m / 2u]) / 2u;
    return (double)med / 2.0;
}

static double ds_min_dots(const uint64_t *spacings, unsigned n) {
    if (n == 0u) return 0.0;
    const unsigned m = n < 64u ? n : 64u;
    uint64_t min = spacings[0];
    for (unsigned i = 1u; i < m; ++i)
        if (spacings[i] < min) min = spacings[i];
    return (double)min / 2.0;
}

static void ds_fill_line(ds_line *l) {
    l->writable = l->mode3 < 456u ? 456u - l->mode3 : 0u;
    l->observed_dpw = l->count != 0u ? (double)l->writable / (double)l->count : 0.0;
    /* The plan's window_delta divides the writable window by the observed dots-per-write, which
     * is itself writable/count, so the result is the identity count - count = 0. It is recorded
     * as named rather than pretended to test something. The one-sided capacity bound is the real
     * test: no line may hold more writes than the window can fit at its fastest measured spacing,
     * and a write the core drops or loses is caught by the caller. */
    l->window_delta = 0;
    if (l->min_spacing > 0.0) {
        l->capacity = (unsigned)((double)l->writable / l->min_spacing) + 1u;
    } else {
        l->capacity = l->count;
    }
    l->within_capacity = l->count <= l->capacity;
}

static unsigned ds_alternation_period(const unsigned *series, unsigned n) {
    if (n < 4u) return 1u;
    for (unsigned p = 1u; p <= 8u && p * 2u <= n; ++p) {
        unsigned same = 0u, total = 0u;
        for (unsigned i = 0u; i + p < n; ++i) {
            ++total;
            if (series[i] == series[i + p]) ++same;
        }
        if (total != 0u && same * 10u >= total * 9u) return p;
    }
    return 0u;
}

static void ds_report_add(ds_report *r, const ds_line *l) {
    if (l->ly >= TRACE_VISIBLE_LINES) return;
    r->lines[l->ly] = *l;
    if (!r->present[l->ly]) { r->present[l->ly] = 1u; r->lines_seen += 1u; }
    if (l->count < r->count_min) r->count_min = l->count;
    if (l->count > r->count_max) r->count_max = l->count;
    if (l->window_delta < r->delta_min) r->delta_min = l->window_delta;
    if (l->window_delta > r->delta_max) r->delta_max = l->window_delta;
    if (l->window_delta < -2 || l->window_delta > 2) r->inconsistent = 1;
    if (!l->within_capacity) r->inconsistent = 1;
}

static void ds_report_finish(ds_report *r) {
    unsigned series[TRACE_VISIBLE_LINES];
    unsigned n = 0u;
    for (unsigned ly = 0u; ly < TRACE_VISIBLE_LINES; ++ly) {
        if (!r->present[ly]) continue;
        series[n++] = r->lines[ly].count;
    }
    r->period = ds_alternation_period(series, n);
    if (r->lines_seen == 0u) { r->count_min = 0u; r->delta_min = 0; r->delta_max = 0; }
}

/* ---------------------------------------------------------------------------------------------
 * Raster register / VRAM / OAM differential (plan 40-02 revised, one bounded pass).
 *
 * For every visible line this records:
 *   - the CPU-written SCX, SCY, LCDC, WX and WY at the mode-3 start (the value hardware latches
 *     for the line);
 *   - the renderer-side values sampled at the first pixel and at the last pixel of the line;
 *   - scroll/LCDC/WX/WY, VRAM, OAM and DMA writes with the PPU mode of each write;
 *   - OAM DMA and CGB HDMA activity per line.
 * A divergence is named only when the renderer sampled a value the CPU had not latched for the
 * line (scroll-sampled-wrong) or when the sampled value changed inside the line (scroll-write-
 * timing). Mode-3 VRAM/OAM writes are dropped by the same predicate as CRAM on both the core and
 * the hardware model, so an attempt is recorded but is not by itself a divergence.
 * ------------------------------------------------------------------------------------------- */
typedef struct {
    unsigned ly;
    unsigned cpu_scx, cpu_scy, cpu_lcdc, cpu_wx, cpu_wy;
    unsigned smp_scx, smp_scy, smp_lcdc, smp_wx, smp_wy;
    unsigned last_scx, last_scy, last_lcdc, last_wx, last_wy;
    unsigned scroll_writes, scroll_writes_mode3;
    unsigned vram_writes, vram_writes_mode3;
    unsigned oam_writes, oam_writes_mode3;
    unsigned dma_starts;
    int dma_active, hdma_active;
    int cpu_set, sampled_set, last_set;
} raster_line;

typedef struct {
    raster_line lines[TRACE_VISIBLE_LINES];
    uint8_t present[TRACE_VISIBLE_LINES];
    unsigned lines_seen;
    unsigned sampled_wrong_lines;
    unsigned mid_line_lines;
    unsigned scroll_mode3_lines;
    unsigned vram_mode3_lines;
    unsigned oam_mode3_lines;
    unsigned dma_lines;
    unsigned hdma_lines;
    unsigned scroll_writes_mode3_total;
    unsigned vram_writes_mode3_total;
    unsigned oam_writes_mode3_total;
    unsigned dma_starts_total;
    int lane_compared, lane_diverged, lane_first_diff;
    char lane_note[192];
} raster_report;

static void raster_report_init(raster_report *r) {
    memset(r, 0, sizeof(*r));
    r->lane_first_diff = -1;
}

static void raster_line_init(raster_line *l, unsigned ly) {
    memset(l, 0, sizeof(*l));
    l->ly = ly;
}

static void raster_commit(raster_report *r, const raster_line *l) {
    if (l->ly >= TRACE_VISIBLE_LINES) return;
    /* Accumulate over every frame; the stored line record keeps the last frame for the table. */
    if (l->sampled_set) {
        if (l->smp_scx != l->cpu_scx || l->smp_scy != l->cpu_scy ||
            l->smp_lcdc != l->cpu_lcdc || l->smp_wx != l->cpu_wx ||
            l->smp_wy != l->cpu_wy)
            r->sampled_wrong_lines += 1u;
        if (l->last_set &&
            (l->last_scx != l->smp_scx || l->last_scy != l->smp_scy ||
             l->last_lcdc != l->smp_lcdc || l->last_wx != l->smp_wx ||
             l->last_wy != l->smp_wy))
            r->mid_line_lines += 1u;
    }
    if (l->scroll_writes_mode3) r->scroll_mode3_lines += 1u;
    if (l->vram_writes_mode3) r->vram_mode3_lines += 1u;
    if (l->oam_writes_mode3) r->oam_mode3_lines += 1u;
    if (l->dma_active) r->dma_lines += 1u;
    if (l->hdma_active) r->hdma_lines += 1u;
    r->scroll_writes_mode3_total += l->scroll_writes_mode3;
    r->vram_writes_mode3_total += l->vram_writes_mode3;
    r->oam_writes_mode3_total += l->oam_writes_mode3;
    r->dma_starts_total += l->dma_starts;
    r->lines[l->ly] = *l;
    if (!r->present[l->ly]) { r->present[l->ly] = 1u; r->lines_seen += 1u; }
}

static void raster_count_write(raster_line *l, const gbb_test_bus_event *e, uint8_t mode) {
    if (e->access != 2u) return;
    if (e->address >= 0x8000u && e->address <= 0x9FFFu) {
        l->vram_writes += 1u;
        if (mode == 3u) l->vram_writes_mode3 += 1u;
    } else if (e->address >= 0xFE00u && e->address <= 0xFE9Fu) {
        l->oam_writes += 1u;
        if (mode == 3u) l->oam_writes_mode3 += 1u;
    } else if (e->address == 0xFF46u) {
        l->dma_starts += 1u;
    } else if (e->address == 0xFF40u || e->address == 0xFF42u || e->address == 0xFF43u ||
               e->address == 0xFF4Au || e->address == 0xFF4Bu) {
        l->scroll_writes += 1u;
        if (mode == 3u) l->scroll_writes_mode3 += 1u;
    }
}

static void raster_report_finish(raster_report *r) {
    /* Totals were accumulated per commit; nothing left to sum here. The per-line table keeps the
     * last frame so a reader can inspect the final scene. */
    (void)r;
}

static const char *raster_decision_token(const raster_report *r) {
    if (r->sampled_wrong_lines) return "scroll-sampled-wrong";
    if (r->mid_line_lines || r->scroll_mode3_lines) return "scroll-write-timing";
    /* Mode-3 VRAM/OAM writes are attempts the core drops exactly as the hardware model does; they
     * are reported, not named as a divergence. */
    return "no-difference";
}

static void raster_print_json(sbuf *b, const raster_report *r, const char *key,
                              const char *scene) {
    sbuf_printf(b, " \"%s\":{\"scene\":\"%s\",\"lines\":%u,\"sampled_wrong_lines\":%u,"
                   "\"mid_line_lines\":%u,\"scroll_mode3_lines\":%u,\"vram_mode3_lines\":%u,"
                   "\"oam_mode3_lines\":%u,\"dma_lines\":%u,\"hdma_lines\":%u,\n",
                key, scene, r->lines_seen, r->sampled_wrong_lines, r->mid_line_lines,
                r->scroll_mode3_lines, r->vram_mode3_lines, r->oam_mode3_lines,
                r->dma_lines, r->hdma_lines);
    sbuf_printf(b, "  \"scroll_writes_mode3\":%u,\"vram_writes_mode3\":%u,"
                   "\"oam_writes_mode3\":%u,\"dma_starts\":%u,\n",
                r->scroll_writes_mode3_total, r->vram_writes_mode3_total,
                r->oam_writes_mode3_total, r->dma_starts_total);
    sbuf_printf(b, "  \"lane_compared\":%s,\"lane_diverged\":%s,\"first_diff_frame\":%d,"
                   "\"lane_note\":\"%s\",\n",
                r->lane_compared ? "true" : "false", r->lane_diverged ? "true" : "false",
                r->lane_first_diff, r->lane_note);
    sbuf_printf(b, "  \"lines_detail\":[");
    for (unsigned ly = 0u; ly < TRACE_VISIBLE_LINES; ++ly) {
        const raster_line *l = &r->lines[ly];
        sbuf_printf(b,
            "%s{\"ly\":%u,\"cpu_scx\":%u,\"smp_scx\":%u,\"last_scx\":%u,"
            "\"cpu_scy\":%u,\"smp_scy\":%u,\"last_scy\":%u,"
            "\"cpu_lcdc\":%u,\"smp_lcdc\":%u,\"last_lcdc\":%u,"
            "\"cpu_wx\":%u,\"smp_wx\":%u,\"cpu_wy\":%u,\"smp_wy\":%u,"
            "\"scroll_w3\":%u,\"vram_w3\":%u,\"oam_w3\":%u,\"dma\":%s,\"hdma\":%s,"
            "\"cpu_set\":%d,\"sampled_set\":%d,\"last_set\":%d}",
            ly == 0u ? "" : ",", l->ly,
            l->cpu_scx, l->smp_scx, l->last_scx,
            l->cpu_scy, l->smp_scy, l->last_scy,
            l->cpu_lcdc, l->smp_lcdc, l->last_lcdc,
            l->cpu_wx, l->smp_wx, l->cpu_wy, l->smp_wy,
            l->scroll_writes_mode3, l->vram_writes_mode3, l->oam_writes_mode3,
            l->dma_active ? "true" : "false", l->hdma_active ? "true" : "false",
            l->cpu_set, l->sampled_set, l->last_set);
    }
    sbuf_printf(b, "]}");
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
    uint64_t line_start;     /* absolute half-dot of this line's LY event */
    uint64_t spacings[64];   /* consecutive write spacings within the line, half-dots */
    unsigned spacing_count;
    uint64_t last_write_time;
    uint8_t bcps_start;
    uint8_t bcps_end;
    int bcps_end_set;
    uint8_t line_speed;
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
    ds_line ds[TRACE_VISIBLE_LINES];
    unsigned ds_seen;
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

/* The authored double-speed scene for the lane only: no private data. The guest turns the LCD
 * off, arms KEY1 and executes STOP so both cores enter double speed through the real guest path
 * (unlike the in-process scene, which sets the model bit directly), writes one fixed palette ramp
 * and a striped tile, then turns the LCD on and idles. The picture is static, so a lane settle is
 * meaningful and a difference is timing, not animation. */
static void make_ds_guest(uint8_t rom[32768]) {
    memset(rom, 0, 32768u);
    rom[0x100u] = 0x00u; /* NOP */
    rom[0x101u] = 0xC3u; /* JP $0150 */
    rom[0x102u] = 0x50u;
    rom[0x103u] = 0x01u;
    rom[0x143u] = 0x80u; /* CGB flag: CGB-only */
    rom[0x147u] = 0u;
    rom[0x148u] = 0u;
    rom[0x149u] = 0u;
    uint8_t checksum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i)
        checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14Du] = checksum;

    static const uint8_t code[] = {
        0xAFu,             /* XOR A */
        0xE0u, 0x40u,      /* LDH (LCDC),A: LCD off so CRAM and VRAM writes cannot be dropped */
        0xF3u,             /* DI */
        0x3Eu, 0x01u,      /* LD A,1 */
        0xE0u, 0x4Du,      /* LDH (KEY1),A: arm the speed switch */
        0x10u, 0x00u,      /* STOP: enter double speed */
        0x3Eu, 0x80u,      /* LD A,$80 */
        0xE0u, 0x68u,      /* LDH (BCPS),A: auto-increment from index 0 */
        0x21u, 0x00u, 0x03u, /* LD HL,$0300 */
        0x06u, 0x08u,      /* LD B,8 */
        0x2Au,             /* loop_pal: LD A,(HL+) */
        0xE0u, 0x69u,      /* LDH (BCPD),A */
        0x05u,             /* DEC B */
        0x20u, 0xFAu,      /* JR NZ,loop_pal */
        0x21u, 0x00u, 0x80u, /* LD HL,$8000 */
        0x06u, 0x08u,      /* LD B,8 */
        0x3Eu, 0xAAu,      /* loop_tile: LD A,$AA */
        0x22u,             /* LD (HL+),A */
        0x3Eu, 0x00u,      /* LD A,0 */
        0x22u,             /* LD (HL+),A */
        0x05u,             /* DEC B */
        0x20u, 0xF7u,      /* JR NZ,loop_tile */
        0x21u, 0x00u, 0x98u, /* LD HL,$9800 */
        0x01u, 0x00u, 0x04u, /* LD BC,$0400 */
        0xAFu,             /* XOR A */
        0x22u,             /* loop_map0: LD (HL+),A */
        0x0Bu,             /* DEC BC */
        0x78u,             /* LD A,B */
        0xB1u,             /* OR C */
        0x20u, 0xFAu,      /* JR NZ,loop_map0 */
        0x3Eu, 0x01u,      /* LD A,1 */
        0xE0u, 0x4Fu,      /* LDH (VBK),A */
        0x21u, 0x00u, 0x98u, /* LD HL,$9800 */
        0x01u, 0x00u, 0x04u, /* LD BC,$0400 */
        0xAFu,             /* XOR A */
        0x22u,             /* loop_map1: LD (HL+),A */
        0x0Bu,             /* DEC BC */
        0x78u,             /* LD A,B */
        0xB1u,             /* OR C */
        0x20u, 0xFAu,      /* JR NZ,loop_map1 */
        0xAFu,             /* XOR A */
        0xE0u, 0x4Fu,      /* LDH (VBK),A */
        0x3Eu, 0x91u,      /* LD A,$91 */
        0xE0u, 0x40u,      /* LDH (LCDC),A */
        0x18u, 0xFEu       /* JR -2 */
    };
    memcpy(rom + 0x150u, code, sizeof(code));
    /* BG palette 0: index 0 black, 1 red, 2 green, 3 blue (RGB555, little-endian). */
    static const uint8_t palette[8] = {
        0x00u, 0x00u, 0x1Fu, 0x00u, 0xE0u, 0x03u, 0x00u, 0x7Cu
    };
    memcpy(rom + 0x300u, palette, sizeof(palette));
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
                           line_acc acc[TRACE_VISIBLE_LINES], uint8_t end_bcps) {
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
        /* Double-speed writable-window record for this line. */
        ds_line *d = &r->ds[ly];
        memset(d, 0, sizeof(*d));
        d->ly = ly;
        d->count = writes;
        d->w2 = a->writes_mode2;
        d->w0 = a->writes_mode0;
        d->bcps_start = a->bcps_start;
        d->bcps_end = a->bcps_end_set ? a->bcps_end : end_bcps;
        d->first_dot = a->first_write >= a->line_start && writes != 0u
            ? (int)((a->first_write - a->line_start) / 2u) : -1;
        d->last_dot = a->last_write >= a->line_start && writes != 0u
            ? (int)((a->last_write - a->line_start) / 2u) : -1;
        d->mode3 = len;
        d->cadence = ds_median_dots(a->spacings, a->spacing_count);
        d->min_spacing = ds_min_dots(a->spacings, a->spacing_count);
        d->speed = a->line_speed;
        ds_fill_line(d);
    }
    r->seen_last_frame = seen;
    r->ds_seen = seen;
    r->visible_lines += seen;
    r->frames_finalised += 1u;
    memcpy(r->last, acc, sizeof(r->last));
}

static int run_synthetic_variant(const scene_variant *v, unsigned frames, int edge_probe,
                                 int double_speed, variant_result *out) {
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
    /* White-box double-speed model of the cart's observed speed: the reported cart is in double
     * speed on essentially every visible line. This sets the model bit directly; it is not a guest
     * bus write. The authored ROM (--write-rom) arms KEY1 and executes STOP so the lane's cores
     * enter double speed through the guest path instead. */
    if (double_speed) {
        m->double_speed = 1u;
        m->key1_armed = 0u;
    }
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
            finalise_frame(out, v, acc, shadow.bcps);
            clear_acc(acc);
        }
        /* New visible line: arm the write cadence at mode-2 dot 0 of the line. */
        const int new_line = ly != prev_ly && ly < TRACE_VISIBLE_LINES;
        if (new_line) {
            if (prev_ly < TRACE_VISIBLE_LINES && acc[prev_ly].seen) {
                acc[prev_ly].bcps_end = shadow.bcps;
                acc[prev_ly].bcps_end_set = 1;
            }
            countdown = 16; /* 8 dots after the line start, then every 13 half-dots */
            pending_edge_mode3 = 0;
            pending_edge_hblank = 0;
            acc[ly].line_start = now;
            acc[ly].bcps_start = shadow.bcps;
            acc[ly].line_speed = m->double_speed;
            acc[ly].spacing_count = 0u;
            acc[ly].last_write_time = 0u;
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
                if (a->last_write_time != 0u && a->spacing_count < 64u)
                    a->spacings[a->spacing_count++] = now - a->last_write_time;
                a->last_write_time = now;
                shadow_data_write(m, &shadow, (uint8_t)(0x5Au + (ramp & 0xFFu)));
                ramp += 1u;
            }
            if (edge_probe && pending_edge_hblank && now == edge_hblank_time) {
                pending_edge_hblank = 0;
                /* The model says CRAM is blocked in the first ~3 dots of HBlank; the core
                 * applies it. Reachable only here. */
                if (cpu_cram_access_allowed(m)) a->edge_hblank_applied = 1;
                if (a->last_write_time != 0u && a->spacing_count < 64u)
                    a->spacings[a->spacing_count++] = now - a->last_write_time;
                a->last_write_time = now;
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
                        if (a->last_write_time != 0u && a->spacing_count < 64u)
                            a->spacings[a->spacing_count++] = now - a->last_write_time;
                        a->last_write_time = now;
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
    uint64_t line_first_write;
    uint64_t line_last_write;
    uint64_t line_spacings[64];
    unsigned line_spacing_count;
    uint8_t line_bcps_start;
    ds_line ds_last[TRACE_VISIBLE_LINES];
    uint8_t ds_have[TRACE_VISIBLE_LINES];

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
    /* Raster write census (plan 40-02 revised): which register surfaces the cart writes, by mode. */
    unsigned scroll_writes;
    unsigned scroll_writes_mode3;
    unsigned vram_writes;
    unsigned vram_writes_mode3;
    unsigned oam_writes;
    unsigned oam_writes_mode3;
    unsigned dma_starts;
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
    t->line_first_write = 0u;
    t->line_last_write = 0u;
    t->line_spacing_count = 0u;
    t->line_bcps_start = t->shadow_bcps;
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
    /* Double-speed writable-window record for this line. */
    if (t->current_ly < TRACE_VISIBLE_LINES) {
        ds_line *d = &t->ds_last[t->current_ly];
        memset(d, 0, sizeof(*d));
        d->ly = t->current_ly;
        d->count = writes;
        d->w2 = t->line_writes_mode2;
        d->w0 = t->line_writes_mode0;
        d->bcps_start = t->line_bcps_start;
        d->bcps_end = t->shadow_bcps;
        d->first_dot = writes != 0u ? (int)((t->line_first_write - t->line_start) / 2u) : -1;
        d->last_dot = writes != 0u ? (int)((t->line_last_write - t->line_start) / 2u) : -1;
        d->mode3 = len;
        d->cadence = ds_median_dots(t->line_spacings, t->line_spacing_count);
        d->min_spacing = ds_min_dots(t->line_spacings, t->line_spacing_count);
        d->speed = t->line_speed;
        ds_fill_line(d);
        t->ds_have[t->current_ly] = 1u;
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
    /* Raster write census. A mode-3 VRAM write is dropped by the same predicate as CRAM; it is
     * still counted so the decision can separate an attempt from an applied write. */
    if (e->address >= 0x8000u && e->address <= 0x9FFFu) {
        t->vram_writes += 1u;
        if (t->current_mode == 3u) t->vram_writes_mode3 += 1u;
    } else if (e->address >= 0xFE00u && e->address <= 0xFE9Fu) {
        t->oam_writes += 1u;
        if (t->current_mode == 3u) t->oam_writes_mode3 += 1u;
    } else if (e->address == 0xFF46u) {
        t->dma_starts += 1u;
    } else if (e->address == 0xFF40u || e->address == 0xFF42u || e->address == 0xFF43u ||
               e->address == 0xFF4Au || e->address == 0xFF4Bu) {
        t->scroll_writes += 1u;
        if (t->current_mode == 3u) t->scroll_writes_mode3 += 1u;
    }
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
        if (t->line_first_write == 0u) t->line_first_write = e->time_half_dots;
        if (t->line_last_write != 0u && t->line_spacing_count < 64u)
            t->line_spacings[t->line_spacing_count++] = e->time_half_dots - t->line_last_write;
        t->line_last_write = e->time_half_dots;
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

/* ---------------------------------------------------------------------------------------------
 * Lane record reader (the frame-level oracle).
 *
 * The libretro lane writes gabbaboy-lane-measurement-v1 to <out>/result.json. This reads only the
 * two fields the differential needs: the measure-step samples (frame index and digest) and the
 * named landmarks (20x18 fingerprints). It is a bounded scan, not a general JSON parser: a record
 * that does not carry those fields is reported as unavailable rather than guessed at.
 * ------------------------------------------------------------------------------------------- */
typedef struct {
    int frame;
    char digest[65];
} lane_sample;

typedef struct {
    lane_sample samples[DS_MAX_SAMPLES];
    unsigned sample_count;
    int lm_title[DS_MAX_LANDMARK];
    unsigned lm_title_n;
    int lm_choose[DS_MAX_LANDMARK];
    unsigned lm_choose_n;
    int ok;
} lane_record;

static const char *json_skip_ws(const char *p) {
    while (*p == ' ' || *p == '\n' || *p == '\r' || *p == '\t') ++p;
    return p;
}

static void lane_parse_samples(const char *text, lane_record *r) {
    const char *p = strstr(text, "\"samples\"");
    if (p == NULL) return;
    p = strchr(p, '[');
    if (p == NULL) return;
    ++p;
    while (*p != '\0' && *p != ']') {
        p = json_skip_ws(p);
        if (*p == ']') break;
        if (*p != '{') { ++p; continue; }
        const char *obj_end = strchr(p, '}');
        if (obj_end == NULL) break;
        const char *f = strstr(p, "\"frame\"");
        const char *d = strstr(p, "\"digest\"");
        if (f != NULL && f < obj_end && d != NULL && d < obj_end && r->sample_count < DS_MAX_SAMPLES) {
            f = strchr(f, ':');
            d = strchr(d, ':');
            if (f != NULL && d != NULL) {
                d = strchr(d, '"');
                if (d != NULL) {
                    const char *q = strchr(d + 1, '"');
                    if (q != NULL && q > d + 1) {
                        size_t len = (size_t)(q - (d + 1));
                        if (len >= sizeof(r->samples[0].digest))
                            len = sizeof(r->samples[0].digest) - 1u;
                        lane_sample *s = &r->samples[r->sample_count++];
                        s->frame = (int)strtol(f + 1, NULL, 10);
                        memcpy(s->digest, d + 1, len);
                        s->digest[len] = '\0';
                    }
                }
            }
        }
        p = obj_end + 1;
    }
}

static unsigned lane_parse_landmark(const char *text, const char *name, int *out, unsigned cap) {
    const char *p = strstr(text, "\"landmarks\"");
    char key[64];
    if (p == NULL) return 0u;
    if (snprintf(key, sizeof(key), "\"%s\"", name) <= 0) return 0u;
    p = strstr(p, key);
    if (p == NULL) return 0u;
    p = strchr(p, '[');
    if (p == NULL) return 0u;
    ++p;
    unsigned n = 0u;
    while (*p != '\0' && *p != ']' && n < cap) {
        p = json_skip_ws(p);
        if (*p == ']') break;
        if (*p == ',') { ++p; continue; }
        char *end = NULL;
        const long v = strtol(p, &end, 10);
        if (end == p) break;
        out[n++] = (int)v;
        p = end;
    }
    return n;
}

static int lane_read(const char *dir, lane_record *r) {
    char path[1024];
    memset(r, 0, sizeof(*r));
    const int n = snprintf(path, sizeof(path), "%s/result.json", dir);
    if (n <= 0 || (size_t)n >= sizeof(path)) return 0;
    uint8_t *buf = NULL;
    size_t size = 0u;
    if (!read_bounded(path, &buf, &size)) return 0;
    char *text = malloc(size + 1u);
    if (text == NULL) { free(buf); return 0; }
    memcpy(text, buf, size);
    text[size] = '\0';
    free(buf);
    lane_parse_samples(text, r);
    r->lm_title_n = lane_parse_landmark(text, "title", r->lm_title, DS_MAX_LANDMARK);
    r->lm_choose_n = lane_parse_landmark(text, "choose_player", r->lm_choose, DS_MAX_LANDMARK);
    free(text);
    r->ok = r->sample_count != 0u;
    return r->ok;
}

static double lane_landmark_distance(const int *a, const int *b, unsigned n) {
    if (n == 0u) return 0.0;
    double sum = 0.0;
    for (unsigned i = 0u; i < n; ++i) {
        const int d = a[i] - b[i];
        sum += d < 0 ? -(double)d : (double)d;
    }
    return sum / (double)n;
}

typedef struct {
    int compared;
    int diverged;
    int first_diff;
    char note[192];
} lane_result;

static void lane_compare(const char *gambatte_dir, const char *gabbaboy_dir, lane_result *out) {
    memset(out, 0, sizeof(*out));
    out->first_diff = -1;
    if (gambatte_dir == NULL || gabbaboy_dir == NULL) {
        snprintf(out->note, sizeof(out->note),
                 "lane not supplied; the frame oracle was not compared");
        return;
    }
    lane_record a, b;
    if (!lane_read(gambatte_dir, &a) || !lane_read(gabbaboy_dir, &b)) {
        snprintf(out->note, sizeof(out->note),
                 "lane records unavailable; the frame oracle was not compared");
        return;
    }
    out->compared = 1;
    unsigned common = 0u, diff = 0u;
    int first = -1;
    for (unsigned i = 0u; i < a.sample_count; ++i) {
        for (unsigned j = 0u; j < b.sample_count; ++j) {
            if (a.samples[i].frame != b.samples[j].frame) continue;
            ++common;
            if (strcmp(a.samples[i].digest, b.samples[j].digest) != 0) {
                ++diff;
                if (first < 0 || a.samples[i].frame < first) first = a.samples[i].frame;
            }
            break;
        }
    }
    out->first_diff = first;
    const unsigned nt = a.lm_title_n < b.lm_title_n ? a.lm_title_n : b.lm_title_n;
    const unsigned nc = a.lm_choose_n < b.lm_choose_n ? a.lm_choose_n : b.lm_choose_n;
    const double dtitle = lane_landmark_distance(a.lm_title, b.lm_title, nt);
    const double dchoose = lane_landmark_distance(a.lm_choose, b.lm_choose, nc);
    const int landmark_diverged =
        (nt != 0u && dtitle > DS_LANE_MATCH) || (nc != 0u && dchoose > DS_LANE_MATCH);
    /* Without landmarks the digest stream is the only oracle; more than half the common samples
     * differing is a divergence, a handful of differing samples is palette or audio jitter. */
    const int digest_diverged = common != 0u && (uint64_t)diff * 2u > (uint64_t)common;
    out->diverged = (nt != 0u || nc != 0u) ? landmark_diverged
        : (common != 0u && digest_diverged);
    snprintf(out->note, sizeof(out->note),
             "lane: %u common samples, %u digest differences, first %d, title %.2f, choose %.2f",
             common, diff, first, dtitle, dchoose);
}

static void ds_compare_lane(ds_report *rep, const char *gambatte_dir, const char *gabbaboy_dir) {
    lane_result lr;
    lane_compare(gambatte_dir, gabbaboy_dir, &lr);
    rep->lane_compared = lr.compared;
    rep->lane_diverged = lr.diverged;
    rep->lane_first_diff = lr.first_diff;
    memcpy(rep->lane_note, lr.note, sizeof(rep->lane_note));
}

static void raster_compare_lane(raster_report *rep, const char *gambatte_dir,
                                const char *gabbaboy_dir) {
    lane_result lr;
    lane_compare(gambatte_dir, gabbaboy_dir, &lr);
    rep->lane_compared = lr.compared;
    rep->lane_diverged = lr.diverged;
    rep->lane_first_diff = lr.first_diff;
    memcpy(rep->lane_note, lr.note, sizeof(rep->lane_note));
}

typedef enum {
    DS_UNDECIDED = 0,
    DS_WINDOW_DRIFT,
    DS_INTERNAL_TIMING,
    DS_NO_DIFFERENCE
} ds_decision;

static const char *ds_decision_token(ds_decision d) {
    switch (d) {
    case DS_WINDOW_DRIFT: return "ds-window-drift";
    case DS_INTERNAL_TIMING: return "ds-internal-timing";
    case DS_NO_DIFFERENCE: return "no-difference";
    default: return "undecided";
    }
}

static ds_decision ds_decide(const ds_report *r) {
    /* A count outside the writable window, or a write the core dropped/lost, is a window drift. */
    if (r->inconsistent || r->dropped_writes) return DS_WINDOW_DRIFT;
    /* Counts explained by the window but frames still apart: the difference is inside the
     * envelope, which the lane cannot localise further. */
    if (r->lane_compared && r->lane_diverged) return DS_INTERNAL_TIMING;
    return DS_NO_DIFFERENCE;
}

static void ds_print_json(sbuf *b, const ds_report *r, const char *scene, int lane_requested) {
    sbuf_printf(b, " \"ds\":{\"scene\":\"%s\",\"lines\":%u,\"count_min\":%u,\"count_max\":%u,\n",
                scene, r->lines_seen, r->count_min, r->count_max);
    sbuf_printf(b, "  \"alternation_period\":%u,\"window_delta_min\":%d,\"window_delta_max\":%d,\n",
                r->period, r->delta_min, r->delta_max);
    sbuf_printf(b, "  \"count_matches_arithmetic\":%s,\"lane_compared\":%s,\"lane_diverged\":%s,\n",
                (r->inconsistent || r->dropped_writes) ? "false" : "true",
                r->lane_compared ? "true" : "false", r->lane_diverged ? "true" : "false");
    sbuf_printf(b, "  \"window_delta_note\":\"count minus floor(writable divided by writable-over-count) is an identity; the capacity bound is the count test\",\n");
    if (r->lane_first_diff >= 0)
        sbuf_printf(b, "  \"first_diff_frame\":%d,\n", r->lane_first_diff);
    else
        sbuf_printf(b, "  \"first_diff_frame\":null,\n");
    sbuf_printf(b, "  \"lane_requested\":%s,\"lane_note\":\"%s\",\n",
                lane_requested ? "true" : "false", r->lane_note);
    sbuf_printf(b, "  \"count_series\":[");
    for (unsigned ly = 0u; ly < TRACE_VISIBLE_LINES; ++ly)
        sbuf_printf(b, "%s%u", ly == 0u ? "" : ",", r->lines[ly].count);
    sbuf_printf(b, "],\n");
    sbuf_printf(b, "  \"lines_detail\":[");
    for (unsigned ly = 0u; ly < TRACE_VISIBLE_LINES; ++ly) {
        const ds_line *l = &r->lines[ly];
        sbuf_printf(b,
            "%s{\"ly\":%u,\"count\":%u,\"w2\":%u,\"w0\":%u,\"bcps_start\":%u,\"bcps_end\":%u,"
            "\"first_dot\":%d,\"last_dot\":%d,\"mode3\":%u,\"writable\":%u,"
            "\"observed_dpw\":%.2f,\"cadence\":%.2f,\"min_spacing\":%.2f,\"capacity\":%u,"
            "\"window_delta\":%d,\"speed\":%u}",
            ly == 0u ? "" : ",", l->ly, l->count, l->w2, l->w0, l->bcps_start, l->bcps_end,
            l->first_dot, l->last_dot, l->mode3, l->writable, l->observed_dpw, l->cadence,
            l->min_spacing, l->capacity, l->window_delta, l->speed);
    }
    sbuf_printf(b, "]}\n");
}

static int write_ds_rom(const char *path) {
    uint8_t rom[32768];
    make_ds_guest(rom);
    FILE *f = fopen(path, "wb");
    if (f == NULL) return 0;
    const size_t wrote = fwrite(rom, 1u, sizeof(rom), f);
    const int close_ok = fclose(f) == 0;
    return wrote == sizeof(rom) && close_ok;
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

static int run_rom_raster_mode(const char *path, unsigned frames, int require_complete,
                               raster_report *out) {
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

    raster_line cur;
    raster_line_init(&cur, m->ly);
    uint8_t prev_ly = m->ly;
    uint8_t prev_mode = m->ppu_mode;
    uint8_t prev_output_x = m->ppu_output_x;
    const uint64_t origin = m->time_half_dots;
    const uint64_t total = (uint64_t)frames * TRACE_FRAME_HALF_DOTS;
    int ok = 1;

    for (uint64_t rel = 1u; rel <= total && ok; ++rel) {
        advance_devices_to(m, origin + rel);
        if (m->time_half_dots != origin + rel) { ok = 0; break; }
        const size_t bus_count = gbb_test_observer_count(m);
        const size_t ppu_count = gbb_test_ppu_observer_count(m);
        size_t j = 0u;
        for (size_t i = 0u; i < bus_count; ++i) {
            while (j < ppu_count && rom_ppu[j].time_half_dots <= rom_bus[i].time_half_dots) {
                rom_ppu_event(&t, &rom_ppu[j]);
                ++j;
            }
            raster_count_write(&cur, &rom_bus[i], t.current_mode);
            rom_bus_event(&t, &rom_bus[i]);
        }
        while (j < ppu_count) {
            rom_ppu_event(&t, &rom_ppu[j]);
            ++j;
        }
        gbb_test_observer_set(m, rom_bus, ROM_BUS_CAP);
        gbb_test_ppu_observer_set(m, rom_ppu, ROM_PPU_CAP);

        if (m->ly != prev_ly) {
            raster_commit(out, &cur);
            raster_line_init(&cur, m->ly);
        }
        /* The value hardware latches for the line: the CPU register state at the mode-3 start. */
        if (prev_mode != 3u && m->ppu_mode == 3u) {
            cur.cpu_scx = m->scx;
            cur.cpu_scy = m->scy;
            cur.cpu_lcdc = m->lcdc;
            cur.cpu_wx = m->wx;
            cur.cpu_wy = m->wy;
            cur.cpu_set = 1;
        }
        /* Renderer-side values at the first and last emitted pixel of the line. */
        if (m->ppu_mode == 3u && prev_output_x == 0u && m->ppu_output_x == 1u &&
            !cur.sampled_set) {
            cur.smp_scx = m->scx;
            cur.smp_scy = m->scy;
            cur.smp_lcdc = m->lcdc;
            cur.smp_wx = m->wx;
            cur.smp_wy = m->wy;
            cur.sampled_set = 1;
        }
        if (m->ppu_mode == 3u && m->ppu_output_x >= GBB_FRAME_WIDTH && !cur.last_set) {
            cur.last_scx = m->scx;
            cur.last_scy = m->scy;
            cur.last_lcdc = m->lcdc;
            cur.last_wx = m->wx;
            cur.last_wy = m->wy;
            cur.last_set = 1;
        }
        if (m->dma_active) cur.dma_active = 1;
        if (m->hdma.active) cur.hdma_active = 1;

        prev_ly = m->ly;
        prev_mode = m->ppu_mode;
        prev_output_x = m->ppu_output_x;
    }
    raster_commit(out, &cur);
    gbb_destroy(m);
    if (!ok) return 0;
    if (out->lines_seen == 0u) return 0;
    if (require_complete && t.unassociated_writes != 0u) return 0;
    raster_report_finish(out);
    return 1;
}

/* Authored positive control: a host write to SCX at mid-mode-3 must be seen by the instrument as a
 * mid-line sampled-value change. It proves the detector fires on the exact pattern it looks for. */
static int run_synthetic_raster_scroll(raster_report *out) {
    uint8_t guest[32768];
    make_guest(guest);
    gbb_instance *m = NULL;
    if (gbb_create(GBB_PROFILE_CGB_CPU_E, &m) != GBB_OK) return 0;
    if (gbb_load_rom(m, guest, sizeof(guest)) != GBB_OK) { gbb_destroy(m); return 0; }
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
    seed_scene(m, &scene_variants[0]);
    m->instruction_start_half_dots = 0u;
    bus_write(m, 0xFF40u, m->lcdc, 0u);
    const uint64_t origin = m->time_half_dots;

    raster_line cur;
    raster_line_init(&cur, m->ly);
    uint8_t prev_ly = m->ly;
    uint8_t prev_mode = m->ppu_mode;
    uint8_t prev_output_x = m->ppu_output_x;
    int wrote_this_line = 0;
    const uint64_t total = 2u * TRACE_FRAME_HALF_DOTS;

    for (uint64_t rel = 1u; rel <= total; ++rel) {
        advance_devices_to(m, origin + rel);
        if (m->time_half_dots != origin + rel) { gbb_destroy(m); return 0; }
        if (m->ly != prev_ly) {
            raster_commit(out, &cur);
            raster_line_init(&cur, m->ly);
            wrote_this_line = 0;
            /* Reset the scroll for the new line so every line starts from the same latched value. */
            if (m->ly < TRACE_VISIBLE_LINES) bus_write(m, 0xFF43u, 0u, 0u);
        }
        if (prev_mode != 3u && m->ppu_mode == 3u) {
            cur.cpu_scx = m->scx;
            cur.cpu_scy = m->scy;
            cur.cpu_lcdc = m->lcdc;
            cur.cpu_wx = m->wx;
            cur.cpu_wy = m->wy;
            cur.cpu_set = 1;
        }
        if (m->ppu_mode == 3u && prev_output_x == 0u && m->ppu_output_x == 1u &&
            !cur.sampled_set) {
            cur.smp_scx = m->scx;
            cur.smp_scy = m->scy;
            cur.smp_lcdc = m->lcdc;
            cur.smp_wx = m->wx;
            cur.smp_wy = m->wy;
            cur.sampled_set = 1;
        }
        /* The authored mid-line scroll write: dot 100 is inside mode 3, after the first pixel. */
        if (m->ppu_mode == 3u && m->ppu_dot == 100u && !wrote_this_line && m->ly < TRACE_VISIBLE_LINES) {
            wrote_this_line = 1;
            cur.scroll_writes += 1u;
            cur.scroll_writes_mode3 += 1u;
            bus_write(m, 0xFF43u, 4u, 0u);
        }
        if (m->ppu_mode == 3u && m->ppu_output_x >= GBB_FRAME_WIDTH && !cur.last_set) {
            cur.last_scx = m->scx;
            cur.last_scy = m->scy;
            cur.last_lcdc = m->lcdc;
            cur.last_wx = m->wx;
            cur.last_wy = m->wy;
            cur.last_set = 1;
        }
        prev_ly = m->ly;
        prev_mode = m->ppu_mode;
        prev_output_x = m->ppu_output_x;
    }
    raster_commit(out, &cur);
    gbb_destroy(m);
    if (out->lines_seen == 0u) return 0;
    raster_report_finish(out);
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
    int double_speed;
    int ds_diff;
    int fail_on_ds_divergence;
    int raster;
    int fail_on_raster_divergence;
    int handler_replica;
    int fail_on_handler_divergence;
    unsigned frames;
    const char *variant;
    const char *json_path;
    const char *rom_path;
    const char *write_rom_path;
    const char *ds_lane_gambatte;
    const char *ds_lane_gabbaboy;
    const char *dump_cram_path;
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
        } else if (strcmp(a, "--double-speed") == 0) {
            /* The authored double-speed scene is the differential's in-process half. */
            o->double_speed = 1;
            o->ds_diff = 1;
        } else if (strcmp(a, "--ds-diff") == 0) {
            o->ds_diff = 1;
        } else if (strcmp(a, "--fail-on-ds-divergence") == 0) {
            o->fail_on_ds_divergence = 1;
        } else if (strcmp(a, "--raster") == 0) {
            o->raster = 1;
        } else if (strcmp(a, "--fail-on-raster-divergence") == 0) {
            o->fail_on_raster_divergence = 1;
        } else if (strcmp(a, "--handler-replica") == 0) {
            o->handler_replica = 1;
        } else if (strcmp(a, "--fail-on-handler-divergence") == 0) {
            o->fail_on_handler_divergence = 1;
        } else if (strcmp(a, "--frames") == 0 && i + 1 < argc) {
            o->frames = (unsigned)strtoul(argv[++i], NULL, 10);
        } else if (strcmp(a, "--variant") == 0 && i + 1 < argc) {
            o->variant = argv[++i];
        } else if (strcmp(a, "--json") == 0 && i + 1 < argc) {
            o->json_path = argv[++i];
        } else if (strcmp(a, "--write-rom") == 0 && i + 1 < argc) {
            o->write_rom_path = argv[++i];
        } else if (strcmp(a, "--ds-lane-gambatte") == 0 && i + 1 < argc) {
            o->ds_lane_gambatte = argv[++i];
        } else if (strcmp(a, "--ds-lane-gabbaboy") == 0 && i + 1 < argc) {
            o->ds_lane_gabbaboy = argv[++i];
        } else if (strcmp(a, "--dump-cram") == 0 && i + 1 < argc) {
            o->dump_cram_path = argv[++i];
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

static void ds_report_from_variant(ds_report *rep, const variant_result *v) {
    ds_report_init(rep);
    for (unsigned ly = 0u; ly < TRACE_VISIBLE_LINES; ++ly) {
        const ds_line *l = &v->ds[ly];
        if (l->mode3 == 0u && l->count == 0u && l->bcps_start == 0u && l->bcps_end == 0u)
            continue;
        ds_report_add(rep, l);
    }
    ds_report_finish(rep);
}

static void ds_report_from_rom(ds_report *rep, const rom_trace *t) {
    ds_report_init(rep);
    for (unsigned ly = 0u; ly < TRACE_VISIBLE_LINES; ++ly)
        if (t->ds_have[ly]) ds_report_add(rep, &t->ds_last[ly]);
    /* A mode-3 write the core dropped, or a write it could not associate with a line, is a
     * window inconsistency for the differential. */
    if (t->total_mode3 != 0u || t->unassociated_writes != 0u) rep->dropped_writes = 1;
    ds_report_finish(rep);
}

/* ---------------------------------------------------------------------------------------------
 * Authored double-speed handler replica
 *
 * Builds an independent double-speed CGB cart that reproduces the reported cart's palette-handler
 * structure: SP=$4000 as a ROM table cursor, one 16x(POP DE + two BCPD writes) burst per HBlank,
 * and exit when the LY read equals $8E. It carries no cart data. The per-frame block count and the
 * LY at which each block starts are measured, so the post-fix core can be shown to reach the
 * reference's 144 blocks per frame (142 in steady state before the LY=153 reset fix, and the two
 * extra blocks are the VBlank batches the reset admits).
 *
 * Not an add_test gate: it is a proof tool the caller runs after the fix, and it exits non-zero
 * under --fail-on-handler-divergence when a steady-state frame falls below the reference minimum
 * or no block starts in VBlank.
 * ------------------------------------------------------------------------------------------- */
static void make_handler_replica_rom(uint8_t rom[32768]) {
    memset(rom, 0, 32768u);
    rom[0x100] = 0x00;                                        /* NOP */
    rom[0x101] = 0xC3; rom[0x102] = 0x50; rom[0x103] = 0x01;  /* JP $0150 */
    rom[0x143] = 0x80;                                        /* CGB-only */
    rom[0x147] = 0x00; rom[0x148] = 0x00; rom[0x149] = 0x00;  /* ROM only, 32 KiB */
    uint8_t checksum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i) checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14D] = checksum;

    uint8_t *c = rom + 0x150u;
    size_t n = 0u;
#define HR_B(x) c[n++] = (uint8_t)(x)
    HR_B(0xF3);                                  /* DI */
    HR_B(0xAF); HR_B(0xE0); HR_B(0x40);          /* XOR A; LCD off */
    HR_B(0x3E); HR_B(0x01); HR_B(0xE0); HR_B(0x4D); /* LD A,1; KEY1 */
    HR_B(0x10); HR_B(0x00);                      /* STOP -> double speed */
    HR_B(0x31); HR_B(0xFE); HR_B(0xDF);          /* LD SP,$DFFE */
    HR_B(0x3E); HR_B(0x91); HR_B(0xE0); HR_B(0x40); /* LCD on */
    const size_t call_site = n;
    HR_B(0xCD); HR_B(0x00); HR_B(0x00);          /* CALL handler (patched) */
    HR_B(0x18); HR_B(0xFB);                      /* JR back to the CALL */
    const size_t handler = n;
    HR_B(0xF5); HR_B(0xE5); HR_B(0xD5);          /* PUSH AF,HL,DE */
    HR_B(0x08); HR_B(0x0D); HR_B(0xC3);          /* LD ($C30D),SP */
    HR_B(0x21); HR_B(0x00); HR_B(0x40);          /* LD HL,$4000 */
    HR_B(0xF9);                                  /* LD SP,HL */
    HR_B(0x3E); HR_B(0x80); HR_B(0xE0); HR_B(0x68); /* LD A,$80; BCPS */
    HR_B(0x21); HR_B(0x44); HR_B(0xFF);          /* LD HL,$FF44 */
    HR_B(0xAF);                                  /* XOR A */
    const size_t wait0 = n;
    HR_B(0xBE); HR_B(0x20); HR_B(0xFD);          /* CP (HL); JR NZ,wait0 */
    const size_t loop = n;
    HR_B(0xD1);                                  /* POP DE */
    HR_B(0x2E); HR_B(0x41);                      /* LD L,$41 */
    const size_t waitm = n;
    HR_B(0xCB); HR_B(0x4E); HR_B(0x20); HR_B(0xFC); /* BIT 1,(HL); JR NZ,waitm */
    HR_B(0x2E); HR_B(0x69);                      /* LD L,$69 */
    for (int i = 0; i < 16; ++i) { HR_B(0xD1); HR_B(0x73); HR_B(0x72); }
    HR_B(0xF0); HR_B(0x44);                      /* LDH A,(LY) */
    HR_B(0xFE); HR_B(0x8E);                      /* CP $8E */
    const size_t jr_site = n;
    HR_B(0x20); HR_B(0x00);                      /* JR NZ,loop (patched) */
    HR_B(0xFA); HR_B(0x0D); HR_B(0xC3);          /* LD A,($C30D) */
    HR_B(0x6F);                                  /* LD L,A */
    HR_B(0xFA); HR_B(0x0E); HR_B(0xC3);          /* LD A,($C30E) */
    HR_B(0x67);                                  /* LD H,A */
    HR_B(0xF9);                                  /* LD SP,HL */
    HR_B(0xD1); HR_B(0xE1); HR_B(0xF1); HR_B(0xD9); /* POP DE,HL,AF; RETI */
    c[jr_site + 1] = (uint8_t)((int)loop - (int)(jr_site + 2));
    c[call_site + 1] = (uint8_t)((0x150u + handler) & 0xFFu);
    c[call_site + 2] = (uint8_t)(((0x150u + handler) >> 8) & 0xFFu);
#undef HR_B

    /* Table at $4000: batch k -> 32 bytes all equal to k (mod 256), so the final CRAM reveals k. */
    for (unsigned k = 0; k < 160u; ++k)
        for (unsigned j = 0; j < 32u; ++j)
            rom[0x4000u + k * 32u + j] = (uint8_t)k;
}

typedef struct {
    unsigned frames;
    unsigned min_batches;
    unsigned max_batches;
    unsigned vblank_batches;
    unsigned steady_frames;
} handler_replica_report;

static int run_handler_replica(unsigned frames, int fail_on_divergence,
                               handler_replica_report *out) {
    uint8_t rom[32768];
    make_handler_replica_rom(rom);
    gbb_instance *m = NULL;
    if (gbb_create(GBB_PROFILE_CGB_CPU_E, &m) != GBB_OK) return 0;
    if (gbb_load_rom(m, rom, sizeof(rom)) != GBB_OK) { gbb_destroy(m); return 0; }
    gbb_test_observer_set(m, rom_bus, ROM_BUS_CAP);
    gbb_test_ppu_observer_set(m, rom_ppu, ROM_PPU_CAP);

    handler_replica_report rep;
    memset(&rep, 0, sizeof(rep));
    rep.min_batches = UINT32_MAX;

    const uint64_t end = (uint64_t)frames * TRACE_FRAME_HALF_DOTS;
    int cur_ly = -1, prev_ly = -1;
    unsigned frame = 0u, writes_in_batch = 0u, batches = 0u, vblank = 0u;
    uint8_t batch_start_ly[256];
    unsigned batch_start_n = 0u;
    int saw_double_speed = 0;
    while (m->time_half_dots < end) {
        uint64_t budget = end - m->time_half_dots;
        if (budget > TRACE_LINE_HALF_DOTS) budget = TRACE_LINE_HALF_DOTS;
        const gbb_run_result r = gbb_run(m, budget, NULL, 0);
        if (r.reason != GBB_STOP_BUDGET && r.reason != GBB_STOP_HALTED_IDLE) {
            fprintf(stderr, "trace_cram_raster: handler-replica run stopped with reason %d\n",
                    (int)r.reason);
            gbb_destroy(m);
            return 0;
        }
        if (m->double_speed) saw_double_speed = 1;
        const size_t bus_count = gbb_test_observer_count(m);
        const size_t ppu_count = gbb_test_ppu_observer_count(m);
        size_t i = 0u, j = 0u;
        while (i < bus_count || j < ppu_count) {
            const int take_ppu = (i >= bus_count) ? 1 : (j >= ppu_count) ? 0 :
                (rom_ppu[j].time_half_dots <= rom_bus[i].time_half_dots);
            if (take_ppu) {
                const gbb_test_bus_event *e = &rom_ppu[j++];
                if (e->address == 0xFF44u && e->access == 6u) {
                    prev_ly = cur_ly;
                    cur_ly = e->value;
                    if (e->value == 0u && prev_ly == 153 && m->time_half_dots > TRACE_FRAME_HALF_DOTS) {
                        printf("handler_replica frame=%u batches=%u vblank_batches=%u\n",
                               frame, batches, vblank);
                        if (frame == 3u) {
                            printf("handler_replica block_start_ly frame=3:");
                            for (unsigned k = 0; k < batch_start_n; ++k)
                                printf(" %u", (unsigned)batch_start_ly[k]);
                            printf("\n");
                        }
                        /* Frames 0-1 carry the LCD-enable phase; steady state starts at frame 2. */
                        if (frame >= 2u) {
                            if (batches < rep.min_batches) rep.min_batches = batches;
                            if (batches > rep.max_batches) rep.max_batches = batches;
                            rep.vblank_batches += vblank;
                            rep.steady_frames += 1u;
                        }
                        frame += 1u;
                        writes_in_batch = 0u;
                        batches = 0u;
                        vblank = 0u;
                        batch_start_n = 0u;
                    }
                }
            } else {
                const gbb_test_bus_event *e = &rom_bus[i++];
                if (e->address == 0xFF69u && e->access == 2u) {
                    if (writes_in_batch == 0u) {
                        ++batches;
                        if (cur_ly >= (int)TRACE_VISIBLE_LINES) ++vblank;
                        if (batch_start_n < 256u)
                            batch_start_ly[batch_start_n++] = (uint8_t)(cur_ly < 0 ? 0 : cur_ly);
                    }
                    if (++writes_in_batch == 32u) writes_in_batch = 0u;
                }
            }
        }
        gbb_test_observer_set(m, rom_bus, ROM_BUS_CAP);
        gbb_test_ppu_observer_set(m, rom_ppu, ROM_PPU_CAP);
        if (r.consumed_half_dots == 0u) break;
    }
    rep.frames = frame;
    gbb_destroy(m);

    if (!saw_double_speed) {
        fprintf(stderr, "trace_cram_raster: handler replica did not enter double speed\n");
        return 0;
    }
    if (rep.steady_frames == 0u) {
        fprintf(stderr, "trace_cram_raster: handler replica produced no steady-state frames\n");
        return 0;
    }
    /* The reference completes 144 blocks per frame: the 142 HBlank blocks plus the VBlank batches
     * the LY=153 reset admits. Phase makes the count vary by one, so the gate requires every
     * steady frame to reach 143 and at least one VBlank block per frame on average. */
    const int pass = rep.min_batches >= 143u && rep.vblank_batches >= rep.steady_frames;
    printf("handler_replica_batches=%u..%u steady_frames=%u vblank_batches=%u decision=%s\n",
           rep.min_batches, rep.max_batches, rep.steady_frames, rep.vblank_batches,
           pass ? "reference-match" : "divergence");
    if (out != NULL) *out = rep;
    if (!pass && fail_on_divergence) return 0;
    return 1;
}

int main(int argc, char **argv) {
    options o;
    if (!parse_options(argc, argv, &o)) {
        fprintf(stderr, "usage: trace_cram_raster [--synthetic|--rom PATH] [--variant NAME] "
                        "[--frames N] [--edge-probe] [--json PATH] [--fail-on-divergence] "
                        "[--require-complete] [--double-speed] [--ds-diff] "
                        "[--write-rom PATH] [--ds-lane-gambatte DIR] [--ds-lane-gabbaboy DIR] "
                        "[--fail-on-ds-divergence] [--raster] [--fail-on-raster-divergence] "
                        "[--handler-replica] [--fail-on-handler-divergence] "
                        "[--dump-cram PATH]\n");
        return 2;
    }

    if (o.handler_replica) {
        handler_replica_report hr;
        if (!run_handler_replica(o.frames < 4u ? 4u : o.frames, o.fail_on_handler_divergence, &hr))
            return o.fail_on_handler_divergence ? 1 : 2;
        return 0;
    }

    if (o.write_rom_path != NULL && (o.double_speed || o.ds_diff)) {
        if (!write_ds_rom(o.write_rom_path)) {
            fprintf(stderr, "trace_cram_raster: could not write the authored ROM\n");
            return 2;
        }
    }

    if (o.raster) {
        raster_report ctrl;
        raster_report_init(&ctrl);
        if (!run_synthetic_raster_scroll(&ctrl)) {
            fprintf(stderr, "trace_cram_raster: authored raster-scroll control failed\n");
            return 2;
        }
        const char *ctrl_decision = raster_decision_token(&ctrl);
        raster_report cart;
        int have_cart = 0;
        const char *cart_decision = "no-difference";
        if (o.rom_path != NULL) {
            raster_report_init(&cart);
            if (!run_rom_raster_mode(o.rom_path, o.frames, o.require_complete, &cart)) {
                fprintf(stderr, "trace_cram_raster: raster trace failed\n");
                return 2;
            }
            raster_compare_lane(&cart, o.ds_lane_gambatte, o.ds_lane_gabbaboy);
            cart_decision = raster_decision_token(&cart);
            have_cart = 1;
        }
        sbuf b;
        sbuf_init(&b);
        sbuf_printf(&b, "{\"mode\":\"raster\",\"frames\":%u,\n", o.frames);
        if (have_cart) { raster_print_json(&b, &cart, "raster", "reported-cart"); sbuf_printf(&b, ",\n"); }
        else sbuf_printf(&b, " \"raster\":null,\n");
        sbuf_printf(&b, " \"raster_control\":{\"decision\":\"%s\",\"sampled_wrong_lines\":%u,"
                        "\"mid_line_lines\":%u,\"scroll_mode3_lines\":%u},\n",
                    ctrl_decision, ctrl.sampled_wrong_lines, ctrl.mid_line_lines,
                    ctrl.scroll_mode3_lines);
        raster_print_json(&b, &ctrl, "raster_control_detail", "authored-raster-scroll");
        sbuf_printf(&b, "\n}\n");
        sbuf_printf(&b, "raster_control=%s\n", ctrl_decision);
        if (have_cart) sbuf_printf(&b, "raster_decision=%s\n", cart_decision);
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
        if (o.fail_on_raster_divergence && have_cart && strcmp(cart_decision, "no-difference") != 0)
            return 1;
        return 0;
    }

    if (o.rom_path != NULL) {
        trace_decision d = TRACE_UNDECIDED;
        rom_trace t;
        if (!run_rom_mode(o.rom_path, o.frames, o.require_complete, &d, &t)) {
            fprintf(stderr, "trace_cram_raster: rom trace failed\n");
            return 2;
        }
        if (o.dump_cram_path != NULL) {
            FILE *f = fopen(o.dump_cram_path, "wb");
            if (f == NULL || fwrite(t.shadow_bg, 1u, sizeof(t.shadow_bg), f) != sizeof(t.shadow_bg)) {
                if (f != NULL) fclose(f);
                fprintf(stderr, "trace_cram_raster: could not write the CRAM dump\n");
                return 2;
            }
            fclose(f);
        }
        ds_report dsr;
        ds_report_from_rom(&dsr, &t);
        ds_compare_lane(&dsr, o.ds_lane_gambatte, o.ds_lane_gabbaboy);
        const ds_decision ds = ds_decide(&dsr);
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
        sbuf_printf(&b, " \"scene_has_window\":%s,\"scene_has_objects\":%s,\n",
                    t.scene_has_window ? "true" : "false",
                    t.scene_has_objects ? "true" : "false");
        sbuf_printf(&b, " \"raster_writes\":{\"scroll\":%u,\"scroll_mode3\":%u,"
                        "\"vram\":%u,\"vram_mode3\":%u,\"oam\":%u,\"oam_mode3\":%u,\"dma_starts\":%u},\n",
                    t.scroll_writes, t.scroll_writes_mode3, t.vram_writes, t.vram_writes_mode3,
                    t.oam_writes, t.oam_writes_mode3, t.dma_starts);
        ds_print_json(&b, &dsr, "reported-cart", o.ds_lane_gambatte != NULL || o.ds_lane_gabbaboy != NULL);
        sbuf_printf(&b, "}\n");
        sbuf_printf(&b, "decision=%s\n", decision_token(d));
        sbuf_printf(&b, "ds_decision=%s\n", ds_decision_token(ds));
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
        if (o.fail_on_ds_divergence && ds != DS_NO_DIFFERENCE) return 1;
        return 0;
    }

    /* Synthetic mode. */
    int any_renderer = 0, any_length = 0, any_lock = 0, ran = 0, incomplete = 0;
    variant_result ds_result;
    int ds_have = 0;
    sbuf b;
    sbuf_init(&b);
    sbuf_printf(&b, "{\"mode\":\"synthetic\",\"edge_probe\":%s,\"frames\":%u,\n",
                o.edge_probe ? "true" : "false", o.frames);
    sbuf_printf(&b, " \"variants\":[\n");
    int first = 1;
    for (size_t vi = 0u; vi < SCENE_VARIANT_COUNT; ++vi) {
        const scene_variant *v = &scene_variants[vi];
        if (o.variant != NULL && strcmp(o.variant, v->name) != 0) continue;
        /* The double-speed differential is the authored base ramp scene only. */
        if (o.double_speed && o.variant == NULL && strcmp(v->name, "base-scx0") != 0) continue;
        variant_result r;
        if (!run_synthetic_variant(v, o.frames, o.edge_probe, o.double_speed, &r)) {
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
        if (o.double_speed && !ds_have) { ds_result = r; ds_have = 1; }
        if (!first) sbuf_printf(&b, ",\n");
        first = 0;
        print_variant_json(&b, v, &r, o.edge_probe);
    }
    ds_report dsr;
    ds_decision ds = DS_UNDECIDED;
    if (o.ds_diff) {
        if (!ds_have) {
            fprintf(stderr, "trace_cram_raster: no double-speed variant ran\n");
            sbuf_free(&b);
            return 2;
        }
        ds_report_from_variant(&dsr, &ds_result);
        ds_compare_lane(&dsr, o.ds_lane_gambatte, o.ds_lane_gabbaboy);
        ds = ds_decide(&dsr);
        sbuf_printf(&b, "\n ],\n");
        ds_print_json(&b, &dsr, o.double_speed ? "base-scx0-double-speed" : "authored",
                      o.ds_lane_gambatte != NULL || o.ds_lane_gabbaboy != NULL);
        sbuf_printf(&b, "}\n");
    } else {
        sbuf_printf(&b, "\n ]}\n");
    }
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
    if (o.ds_diff) sbuf_printf(&b, "ds_decision=%s\n", ds_decision_token(ds));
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
    if (o.fail_on_ds_divergence && ds != DS_NO_DIFFERENCE) return 1;
    return 0;
}
