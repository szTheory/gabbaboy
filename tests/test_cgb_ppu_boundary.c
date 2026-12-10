#ifndef GBB_CORE_SOURCE_PATH
#define GBB_CORE_SOURCE_PATH "../src/core/gabbaboy.c"
#endif
#include GBB_CORE_SOURCE_PATH

#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define FRAME_HALF_DOTS UINT64_C(140448)
#define FRAME_LINE_HALF_DOTS UINT64_C(912)
#define MAX_ROWS 4096u
#define MAX_EDGES 320u
#define MAX_BUS_EVENTS 8192u
#define MAX_PPU_EVENTS 8192u

typedef struct {
    const char *mode_name;
    uint8_t cgb_flag;
    uint8_t double_speed;
    uint8_t expected_mode;
} capture_case;

typedef struct {
    uint8_t line;
    uint64_t time;
    uint8_t mode;
    uint8_t hblank;
} edge_sample;

typedef struct {
    const char *origin;
    char sample[32];
    uint8_t line;
    uint64_t time;
    uint8_t mode;
    uint8_t stat;
    uint8_t interrupt_flags;
    uint8_t ly;
    uint8_t lyc;
    uint8_t hblank_edge;
    uint16_t bus_address;
    uint8_t bus_access;
    uint8_t bus_value;
} observation;

typedef struct {
    uint64_t time;
    uint16_t address;
    uint8_t access;
    uint8_t value;
} probe_job;

typedef struct {
    gbb_instance *machine;
    uint8_t guest[32768];
    gbb_test_bus_event bus[MAX_BUS_EVENTS];
    gbb_test_bus_event ppu[MAX_PPU_EVENTS];
    observation rows[MAX_ROWS];
    size_t row_count;
    edge_sample edges[MAX_EDGES];
    size_t edge_count;
    uint64_t origin;
} capture;

static void digest_hex(const uint8_t digest[32], char out[65]) {
    static const char digits[] = "0123456789abcdef";
    for (size_t i = 0u; i < 32u; ++i) {
        out[i * 2u] = digits[digest[i] >> 4];
        out[i * 2u + 1u] = digits[digest[i] & 0x0Fu];
    }
    out[64] = '\0';
}

static void make_guest(uint8_t rom[32768], uint8_t cgb_flag) {
    memset(rom, 0, 32768u);
    rom[0x100u] = 0x3Eu; /* LD A,$91 */
    rom[0x101u] = 0x91u;
    rom[0x102u] = 0xE0u; /* LDH [$40],A: the declared LCD-enable origin */
    rom[0x103u] = 0x40u;
    rom[0x104u] = 0x18u; /* JR -2 */
    rom[0x105u] = 0xFEu;
    rom[0x143u] = cgb_flag;
    rom[0x147u] = 0u;
    rom[0x148u] = 0u;
    rom[0x149u] = 0u;
    uint8_t checksum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i)
        checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14Du] = checksum;
}

static void seed_scene(gbb_instance *m) {
    for (unsigned row = 0u; row < 8u; ++row) {
        m->vram[0][row * 2u] = (uint8_t)((row & 1u) != 0u ? 0xAAu : 0x55u);
        m->vram[0][row * 2u + 1u] = (uint8_t)((row & 1u) != 0u ? 0x33u : 0xCCu);
    }
    for (size_t i = 0u; i < 32u * 32u; ++i) m->vram[0][0x1800u + i] = 0u;
    memset(m->vram[1], 0, sizeof(m->vram[1]));
    m->vram[0][0] = 0xA5u;
    m->oam[0] = 0x5Au;
    m->bgp = 0xE4u;
    m->stat = 0x68u; /* mode-0, mode-2 and LY=LYC sources */
    m->lyc = 72u;
    m->bg_cram[0] = 0x1Fu; m->bg_cram[1] = 0x00u;
    m->bg_cram[2] = 0xE0u; m->bg_cram[3] = 0x03u;
    m->bg_cram[4] = 0x00u; m->bg_cram[5] = 0x7Cu;
    m->bg_cram[6] = 0xFFu; m->bg_cram[7] = 0x7Fu;
}

static uint8_t stat_value(const gbb_instance *m) {
    return (uint8_t)(0x80u | (m->stat & 0x78u) |
                     (m->ly == m->lyc ? 0x04u : 0u) | m->ppu_mode);
}

static int append_row(capture *c, const char *origin, const char *sample,
                      uint8_t hblank_edge, uint16_t bus_address,
                      uint8_t bus_access, uint8_t bus_value) {
    if (c->row_count >= MAX_ROWS) return 0;
    observation *row = &c->rows[c->row_count++];
    row->origin = origin;
    (void)snprintf(row->sample, sizeof(row->sample), "%s", sample);
    row->line = c->machine->ly;
    row->time = c->machine->time_half_dots - c->origin;
    row->mode = c->machine->ppu_mode;
    row->stat = stat_value(c->machine);
    row->interrupt_flags = (uint8_t)(0xE0u | c->machine->interrupt_flags);
    row->ly = c->machine->ly;
    row->lyc = c->machine->lyc;
    row->hblank_edge = hblank_edge;
    row->bus_address = bus_address;
    row->bus_access = bus_access;
    row->bus_value = bus_value;
    return 1;
}

static int create_capture(const capture_case *which, capture *c) {
    memset(c, 0, sizeof(*c));
    make_guest(c->guest, which->cgb_flag);
    if (gbb_create(GBB_PROFILE_CGB_CPU_E, &c->machine) != GBB_OK) return 0;
    if (gbb_load_rom(c->machine, c->guest, sizeof(c->guest)) != GBB_OK) return 0;
    if (c->machine->profile != GBB_PROFILE_CGB_CPU_E ||
        c->machine->exec_mode != which->expected_mode) return 0;
    c->machine->double_speed = which->double_speed;
    c->machine->lcdc = 0u;
    c->machine->ppu_mode = 0u;
    c->machine->ppu_dot = 0u;
    c->machine->ppu_half_phase = 0u;
    c->machine->ly = 0u;
    c->machine->lyc = 0u;
    c->machine->ppu_stat_line = 0u;
    c->machine->interrupt_flags = 0u;
    c->machine->frame_generation = 0u;
    c->machine->frame_completion_half_dots = 0u;
    memset(c->machine->frame_working, 0, sizeof(c->machine->frame_working));
    memset(c->machine->rgb_working, 0, sizeof(c->machine->rgb_working));
    seed_scene(c->machine);
    gbb_test_observer_set(c->machine, c->bus,
                          sizeof(c->bus) / sizeof(c->bus[0]));
    gbb_test_ppu_observer_set(c->machine, c->ppu,
                              sizeof(c->ppu) / sizeof(c->ppu[0]));
    c->machine->instruction_start_half_dots = 0u;
    bus_write(c->machine, 0xFF40u, 0x91u, 0u);
    if (gbb_test_observer_count(c->machine) == 0u ||
        c->bus[0].time_half_dots != 0u || c->bus[0].address != 0xFF40u ||
        c->bus[0].access != 2u || c->machine->lcdc != 0x91u) return 0;
    c->origin = c->bus[0].time_half_dots;
    return 1;
}

static void destroy_capture(capture *c) {
    gbb_destroy(c->machine);
    c->machine = NULL;
}

static int capture_transitions(capture *c) {
    uint8_t previous_mode = c->machine->ppu_mode;
    uint8_t previous_ly = c->machine->ly;
    for (uint64_t relative = 1u; relative <= FRAME_HALF_DOTS; ++relative) {
        advance_devices_to(c->machine, c->origin + relative);
        if (c->machine->time_half_dots != c->origin + relative) return 0;
        if (c->machine->ppu_mode != previous_mode || c->machine->ly != previous_ly) {
            const uint8_t hblank = (uint8_t)(previous_mode == 3u &&
                c->machine->ppu_mode == 0u && c->machine->ly < GBB_FRAME_HEIGHT);
            if (!append_row(c, "lcd-enable", "mode-transition", hblank,
                            0u, 0u, 0u)) return 0;
            if ((previous_mode == 2u && c->machine->ppu_mode == 3u) || hblank) {
                if (c->edge_count >= MAX_EDGES) return 0;
                c->edges[c->edge_count++] = (edge_sample){
                    c->machine->ly, relative, c->machine->ppu_mode, hblank
                };
            }
            previous_mode = c->machine->ppu_mode;
            previous_ly = c->machine->ly;
        }
    }
    return c->machine->frame_generation == 1u &&
           c->machine->frame_completion_half_dots == 144u * FRAME_LINE_HALF_DOTS &&
           c->machine->ly == 0u && c->machine->ppu_mode == 2u;
}

static int probe_job_compare(const void *lhs, const void *rhs) {
    const probe_job *a = lhs;
    const probe_job *b = rhs;
    if (a->time < b->time) return -1;
    if (a->time > b->time) return 1;
    if (a->address < b->address) return -1;
    if (a->address > b->address) return 1;
    return 0;
}

static int capture_bus_probes(const capture_case *which, const capture *edges,
                              capture *out) {
    if (!create_capture(which, out)) return 0;
    const size_t max_jobs = edges->edge_count * 3u * 2u;
    probe_job *jobs = calloc(max_jobs == 0u ? 1u : max_jobs, sizeof(*jobs));
    if (jobs == NULL) return 0;
    size_t count = 0u;
    static const int offsets[] = {-2, 0, 2};
    for (size_t i = 0u; i < edges->edge_count; ++i) {
        const edge_sample *edge = &edges->edges[i];
        for (size_t phase = 0u; phase < 3u; ++phase) {
            const uint64_t at = (uint64_t)((int64_t)edge->time + offsets[phase]);
            jobs[count++] = (probe_job){at, 0x8000u, 0u, 0u};
            jobs[count++] = (probe_job){at, 0xFE00u, 0u, 0u};
        }
    }
    qsort(jobs, count, sizeof(*jobs), probe_job_compare);
    for (size_t i = 0u; i < count; ++i) {
        const probe_job *job = &jobs[i];
        advance_devices_to(out->machine, out->origin + job->time);
        out->machine->instruction_start_half_dots = out->machine->time_half_dots;
        const uint8_t value = bus_read(out->machine, job->address, 0u);
        const edge_sample *edge = NULL;
        for (size_t e = 0u; e < edges->edge_count; ++e) {
            if (edges->edges[e].time >= job->time - 2u &&
                edges->edges[e].time <= job->time + 2u) {
                edge = &edges->edges[e];
                break;
            }
        }
        if (edge == NULL) { free(jobs); return 0; }
        const char *phase = job->time + 2u == edge->time ? "before" :
                            job->time == edge->time ? "at" : "after";
        char sample[32];
        (void)snprintf(sample, sizeof(sample), "%s-%s",
                       edge->hblank ? "hblank" : "mode3", phase);
        if (!append_row(out, "lcd-enable", sample, (uint8_t)(edge->hblank &&
                            phase[0] == 'a' && phase[1] == 't'),
                        job->address, 1u, value)) {
            free(jobs);
            return 0;
        }
    }
    free(jobs);
    return 1;
}

static int frame_digest(const gbb_instance *m, char out[65]) {
    uint16_t pixels[GBB_FRAME_PIXELS];
    uint8_t bytes[GBB_FRAME_PIXELS * 2u];
    gbb_frame_info info;
    if (gbb_copy_frame_rgb555(m, pixels, sizeof(pixels),
                              GBB_FRAME_WIDTH * sizeof(uint16_t), &info) != GBB_OK)
        return 0;
    if (info.generation != 1u || info.completion_half_dots != 144u * FRAME_LINE_HALF_DOTS)
        return 0;
    for (size_t i = 0u; i < GBB_FRAME_PIXELS; ++i) {
        bytes[i * 2u] = (uint8_t)pixels[i];
        bytes[i * 2u + 1u] = (uint8_t)(pixels[i] >> 8);
    }
    uint8_t digest[32];
    state_sha256(bytes, sizeof(bytes), digest);
    digest_hex(digest, out);
    return 1;
}

static void print_rows(const capture *a, const capture *b) {
    int first = 1;
    printf("[\n");
    for (size_t set = 0u; set < 2u; ++set) {
        const capture *c = set == 0u ? a : b;
        for (size_t i = 0u; i < c->row_count; ++i) {
            const observation *r = &c->rows[i];
            if (!first) printf(",\n");
            first = 0;
            printf("{\"origin\":\"%s\",\"line\":%u,\"time_half_dots\":%" PRIu64
                   ",\"mode\":%u,\"stat\":%u,\"interrupt_flags\":%u,\"ly\":%u,\"lyc\":%u"
                   ",\"hblank_edge\":%s,\"bus_address\":%u,\"bus_access\":%u,\"bus_value\":%u,\"sample\":\"%s\"}",
                   r->origin, r->line, r->time, r->mode, r->stat,
                   r->interrupt_flags, r->ly, r->lyc,
                   r->hblank_edge ? "true" : "false", r->bus_address,
                   r->bus_access, r->bus_value, r->sample);
        }
    }
    printf("\n]");
}

static int collect_case(const capture_case *which, int emit_json) {
    capture transitions = {0}, probes = {0};
    if (!create_capture(which, &transitions)) {
        fputs("cgb_ppu_boundary: cannot create pinned CGB guest\n", stderr);
        destroy_capture(&transitions);
        return 1;
    }
    uint8_t guest_digest[32];
    char guest_hex[65];
    state_sha256(transitions.guest, sizeof(transitions.guest), guest_digest);
    digest_hex(guest_digest, guest_hex);
    if (!capture_transitions(&transitions) ||
        !capture_bus_probes(which, &transitions, &probes)) {
        fputs("cgb_ppu_boundary: bounded transition or bus capture failed\n", stderr);
        destroy_capture(&transitions);
        if (probes.machine != NULL) destroy_capture(&probes);
        return 1;
    }
    char frame_hex[65];
    if (!frame_digest(transitions.machine, frame_hex)) {
        fputs("cgb_ppu_boundary: no complete RGB555 frame at the expected boundary\n", stderr);
        destroy_capture(&transitions);
        destroy_capture(&probes);
        return 1;
    }
    if (emit_json) {
        printf("{\"case\":\"%s\",\"profile\":\"cgb_cpu_e\",\"execution_mode\":\"%s\","
               "\"speed\":\"%s\",\"origin\":\"lcd-enable\",\"origin_time_half_dots\":%" PRIu64
               ",\"guest_sha256\":\"%s\",\"frame_digest\":\"%s\",\"rows\":",
               which->mode_name, which->expected_mode == GBB_MODE_CGB ? "cgb_native" : "dmg_compatibility",
               which->double_speed ? "double" : "normal", transitions.origin,
               guest_hex, frame_hex);
        print_rows(&transitions, &probes);
        puts("}");
    }
    destroy_capture(&transitions);
    destroy_capture(&probes);
    return 0;
}

static int partition_control(const capture_case *which) {
    capture whole = {0}, split = {0};
    if (!create_capture(which, &whole) || !create_capture(which, &split)) {
        destroy_capture(&whole); destroy_capture(&split); return 0;
    }
    const uint64_t end = FRAME_HALF_DOTS;
    advance_devices_to(whole.machine, whole.origin + end);
    for (uint64_t at = 173u; at < end; at += 173u)
        advance_devices_to(split.machine, split.origin + at);
    advance_devices_to(split.machine, split.origin + end);
    char whole_frame[65], split_frame[65];
    const size_t whole_events = gbb_test_ppu_observer_count(whole.machine);
    const size_t split_events = gbb_test_ppu_observer_count(split.machine);
    int same = whole.machine->time_half_dots == split.machine->time_half_dots &&
        whole.machine->ppu_mode == split.machine->ppu_mode &&
        whole.machine->ppu_dot == split.machine->ppu_dot &&
        whole.machine->ly == split.machine->ly &&
        whole.machine->interrupt_flags == split.machine->interrupt_flags &&
        whole_events == split_events &&
        whole_events < MAX_PPU_EVENTS &&
        memcmp(whole.ppu, split.ppu, whole_events * sizeof(whole.ppu[0])) == 0 &&
        frame_digest(whole.machine, whole_frame) && frame_digest(split.machine, split_frame) &&
        strcmp(whole_frame, split_frame) == 0;
    destroy_capture(&whole);
    destroy_capture(&split);
    return same;
}

static const capture_case CASES[] = {
    {"cgb_native_normal", 0x80u, 0u, GBB_MODE_CGB},
    {"cgb_native_double", 0x80u, 1u, GBB_MODE_CGB},
    {"cgb_dmg_compat_normal", 0x00u, 0u, GBB_MODE_CGB_DMG_COMPAT}
};

static int controls(void) {
    for (size_t i = 0u; i < sizeof(CASES) / sizeof(CASES[0]); ++i) {
        if (!partition_control(&CASES[i]) || collect_case(&CASES[i], 0) != 0) {
            fprintf(stderr, "cgb_ppu_boundary controls failed: %s\n", CASES[i].mode_name);
            return 1;
        }
    }
    puts("cgb_ppu_boundary controls pass cases=3 partitioned=3 boundary_bus=3");
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "--controls") == 0) return controls();
    if (argc == 3 && strcmp(argv[1], "--observe") == 0) {
        for (size_t i = 0u; i < sizeof(CASES) / sizeof(CASES[0]); ++i)
            if (strcmp(argv[2], CASES[i].mode_name) == 0)
                return collect_case(&CASES[i], 1);
        fprintf(stderr, "unknown CGB boundary case: %s\n", argv[2]);
        return 2;
    }
    fputs("usage: test_cgb_ppu_boundary --observe <case> | --controls\n", stderr);
    return 2;
}
