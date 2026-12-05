#include "gabbaboy/gabbaboy.h"
#include "../src/core/gabbaboy_test.h"

#include <inttypes.h>
#include <stdio.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>

#define WIDTH 160u
#define HEIGHT 144u
#define PIXELS (WIDTH * HEIGHT)
#define REQUIRE(x) do { if (!(x)) { \
    fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #x); return 1; \
} } while (0)

typedef struct {
    uint8_t bytes[4096];
    size_t size;
} guest_program;

typedef struct {
    const char *stage;
    uint8_t access;
    uint16_t address;
    uint8_t value;
} ppu_fetch_expectation;

/* Hand-derived DMG-CPU-B software trace inputs for tile 0, row 0. The stage
 * labels and byte values are independent of the renderer's fetch implementation. */
static const ppu_fetch_expectation expected_fetch_stages[] = {
    {"map-address", GBB_TEST_PPU_FETCH_MAP_ADDRESS, 0x9800u, 0u},
    {"map-data", GBB_TEST_PPU_FETCH_MAP_DATA, 0x9800u, 0u},
    {"low-address", GBB_TEST_PPU_FETCH_LOW_ADDRESS, 0x8000u, 0u},
    {"low-data", GBB_TEST_PPU_FETCH_LOW_DATA, 0x8000u, 0xA5u},
    {"high-address", GBB_TEST_PPU_FETCH_HIGH_ADDRESS, 0x8001u, 0u},
    {"high-data", GBB_TEST_PPU_FETCH_HIGH_DATA, 0x8001u, 0x3Cu},
    {"drain", GBB_TEST_PPU_FETCH_DRAIN, 0u, 0u},
    {"push", GBB_TEST_PPU_FETCH_PUSH, 1u, 8u},
};

static int owned_observation_mode;
static int owned_pixel_observation_mode;
static int owned_boundary_observation_mode;
static int fetch_observation_mode;
static int startup_observation_mode;
static const gbb_test_bus_event *fetch_event_nth(const gbb_test_bus_event *events,
                                                  size_t count, uint8_t access,
                                                  size_t occurrence);
static int ppu_object_tracer(void);
static int ppu_object_latch_controls(void);
static int ppu_object_composition(void);
static int ppu_object_composition_controls(void);
static int ppu_object_palette(void);
static int ppu_object_palette_controls(void);
static void emit_owned_boundary_record(const char *name, uint64_t origin,
                                      const char *const *labels,
                                      const gbb_test_bus_event *const *events,
                                      size_t count);

static void emit_fetch_observation(const char *name,
                                   const uint8_t actual[PIXELS],
                                   const gbb_test_bus_event *events,
                                   size_t count, unsigned pixel_count) {
    if (!fetch_observation_mode) return;
    static const uint8_t stages[] = {
        GBB_TEST_PPU_FETCH_MAP_ADDRESS, GBB_TEST_PPU_FETCH_MAP_DATA,
        GBB_TEST_PPU_FETCH_LOW_ADDRESS, GBB_TEST_PPU_FETCH_LOW_DATA,
        GBB_TEST_PPU_FETCH_HIGH_ADDRESS, GBB_TEST_PPU_FETCH_HIGH_DATA,
        GBB_TEST_PPU_FETCH_DRAIN, GBB_TEST_PPU_FETCH_PUSH
    };
    const gbb_test_bus_event *origin_event = fetch_event_nth(
        events, count, GBB_TEST_PPU_FETCH_MAP_ADDRESS, 0u);
    if (origin_event == NULL) return;
    const uint64_t origin = origin_event->time_half_dots;
    printf("{\"schema_version\":1,\"family\":\"fetch\",\"id\":\"%s\",\"pixels\":[",
           name);
    for (unsigned x = 0u; x < pixel_count; ++x) {
        if (x != 0u) putchar(',');
        printf("%u", (unsigned)actual[x]);
    }
    printf("],\"stages\":[");
    for (size_t i = 0u; i < sizeof(stages) / sizeof(stages[0]); ++i) {
        const gbb_test_bus_event *event = fetch_event_nth(events, count, stages[i], 0u);
        if (event == NULL) return;
        if (i != 0u) putchar(',');
        printf("[%u,%u,%u,%llu]", (unsigned)event->access,
               (unsigned)event->address, (unsigned)event->value,
               (unsigned long long)(event->time_half_dots - origin));
    }
    puts("]}");
}

static void emit(guest_program *p, uint8_t byte) {
    if (p->size < sizeof(p->bytes)) p->bytes[p->size++] = byte;
}

static void emit_reg(guest_program *p, uint8_t address, uint8_t value) {
    emit(p, 0x3E); emit(p, value);       /* LD A,n */
    emit(p, 0xE0); emit(p, address);     /* LDH [n],A */
}

static void emit_bytes(guest_program *p, uint16_t address,
                       const uint8_t *bytes, size_t count) {
    emit(p, 0x21); emit(p, (uint8_t)address); emit(p, (uint8_t)(address >> 8));
    for (size_t i = 0; i < count; ++i) {
        emit(p, 0x3E); emit(p, bytes[i]);
        emit(p, 0x22);                 /* LD [HL+],A */
    }
}

static void emit_solid_tile(guest_program *p, uint16_t address, uint8_t color) {
    uint8_t data[16];
    for (unsigned row = 0; row < 8; ++row) {
        data[row * 2u] = (color & 1u) != 0 ? 0xFFu : 0u;
        data[row * 2u + 1u] = (color & 2u) != 0 ? 0xFFu : 0u;
    }
    emit_bytes(p, address, data, sizeof(data));
}

static void emit_row_tile(guest_program *p, uint16_t address,
                          unsigned row, uint8_t color, uint8_t mask) {
    uint8_t data[16] = {0};
    data[row * 2u] = (color & 1u) != 0 ? mask : 0u;
    data[row * 2u + 1u] = (color & 2u) != 0 ? mask : 0u;
    emit_bytes(p, address, data, sizeof(data));
}

static void start_guest(guest_program *p) {
    p->size = 0;
    emit(p, 0xAF);                     /* XOR A */
    emit(p, 0xE0); emit(p, 0x40);      /* LCD off while VRAM/OAM are authored */
}

static gbb_instance *load_guest_with_tail(const guest_program *p, uint8_t lcdc,
                                          const uint8_t *tail, size_t tail_size) {
    if (p->size > sizeof(p->bytes) - 4u || tail_size > sizeof(p->bytes) - p->size - 4u)
        return NULL;
    uint8_t rom[32768] = {0};
    /* Keep the guest body beyond the cartridge header and checksum bytes. */
    rom[0x100] = 0xC3; rom[0x101] = 0x50; rom[0x102] = 0x01;
    guest_program complete = *p;
    emit_reg(&complete, 0x40, lcdc);
    for (size_t i = 0; i < tail_size; ++i) emit(&complete, tail[i]);
    /* The LCDC write above must occur before the steady-state loop. */
    memcpy(rom + 0x150, complete.bytes, complete.size);
    size_t pc = 0x150u + complete.size;
    rom[pc++] = 0x18; rom[pc++] = 0xFE;
    rom[0x134] = 0xE7;
    uint8_t checksum = 0;
    for (size_t i = 0x134; i <= 0x14C; ++i)
        checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14D] = checksum;

    gbb_instance *machine = NULL;
    if (gbb_create(GBB_PROFILE_DMG_CPU_B, &machine) != GBB_OK ||
        gbb_load_rom(machine, rom, sizeof(rom)) != GBB_OK) {
        gbb_destroy(machine);
        return NULL;
    }
    return machine;
}

static gbb_instance *load_guest(const guest_program *p, uint8_t lcdc) {
    return load_guest_with_tail(p, lcdc, NULL, 0);
}

static void emit_read_to_wram(guest_program *p, uint8_t register_address,
                              uint16_t ram_address) {
    emit(p, 0xF0); emit(p, register_address); /* LDH A,[n] */
    emit(p, 0xEA); emit(p, (uint8_t)ram_address); /* LD [nn],A */
    emit(p, (uint8_t)(ram_address >> 8));
}

static const gbb_test_bus_event *find_bus_event(const gbb_test_bus_event *events,
                                                 size_t count, uint16_t address,
                                                 uint8_t access, int value) {
    for (size_t i = 0; i < count; ++i)
        if (events[i].address == address && events[i].access == access &&
            (value < 0 || events[i].value == (uint8_t)value)) return &events[i];
    return NULL;
}

static int run_until_lcdc_write(gbb_instance *machine,
                                const gbb_test_bus_event *events,
                                uint8_t value) {
    for (unsigned step = 0u; step < 5000u; ++step) {
        if (find_bus_event(events, gbb_test_observer_count(machine), 0xFF40u,
                           2u, value) != NULL) return 1;
        const gbb_run_result run = gbb_run(machine, 48u, NULL, 0u);
        if (run.reason != GBB_STOP_BUDGET && run.reason != GBB_STOP_NO_PROGRESS)
            return 0;
    }
    return 0;
}

static const gbb_test_bus_event *find_ppu_event(const gbb_test_bus_event *events,
                                                 size_t count, uint8_t access,
                                                 int value,
                                                 uint64_t at_or_after) {
    for (size_t i = 0; i < count; ++i)
        if (events[i].access == access &&
            (value < 0 || events[i].value == (uint8_t)value) &&
            events[i].time_half_dots >= at_or_after) return &events[i];
    return NULL;
}

static int stat_sample(uint8_t scx, uint8_t lcdc, unsigned nop_count,
                       uint8_t stat, uint8_t lyc, uint64_t expected_delta,
                       uint8_t expected_mode) {
    guest_program p = {0};
    start_guest(&p);
    emit_reg(&p, 0x41, stat);
    emit_reg(&p, 0x45, lyc);
    emit_reg(&p, 0x43, scx);
    uint8_t tail[256];
    if (nop_count + 5u > sizeof(tail)) return 1;
    memset(tail, 0, nop_count);
    tail[nop_count] = 0xF0; tail[nop_count + 1u] = 0x41;
    tail[nop_count + 2u] = 0xEA; tail[nop_count + 3u] = 0x00;
    tail[nop_count + 4u] = 0xC0;
    gbb_instance *machine = load_guest_with_tail(&p, lcdc, tail, nop_count + 5u);
    REQUIRE(machine != NULL);
    gbb_test_bus_event events[512];
    gbb_test_observer_set(machine, events, 512);
    gbb_run_result run = gbb_run(machine, (uint64_t)nop_count * 8u + 1024u, NULL, 0);
    REQUIRE(run.reason == GBB_STOP_BUDGET);
    size_t count = gbb_test_observer_count(machine);
    const gbb_test_bus_event *enable = find_bus_event(events, count, 0xFF40, 2, lcdc);
    const gbb_test_bus_event *read = find_bus_event(events, count, 0xFF41, 1, -1);
    REQUIRE(enable != NULL && read != NULL);
    REQUIRE(read->time_half_dots - enable->time_half_dots == expected_delta);
    REQUIRE((read->value & 3u) == expected_mode);
    REQUIRE(gbb_peek_ram(machine, 0xC000) == read->value);
    gbb_destroy(machine);
    return 0;
}

static void emit_ppu_boundary_fixture(guest_program *p, uint8_t stat,
                                      int window_x, int object_left) {
    start_guest(p);
    emit_solid_tile(p, 0x8000u, 1u);
    emit_solid_tile(p, 0x8010u, 2u);
    emit_solid_tile(p, 0x8020u, 3u);
    const uint8_t background_map[20] = {0u};
    const uint8_t window_map[2] = {2u, 0u};
    emit_bytes(p, 0x9800u, background_map, sizeof(background_map));
    emit_bytes(p, 0x9C00u, window_map, sizeof(window_map));
    emit_reg(p, 0x47u, 0xE4u);
    emit_reg(p, 0x48u, 0xE4u);
    emit_reg(p, 0x4Au, 0u);
    emit_reg(p, 0x4Bu, window_x < 0 ? 167u : (uint8_t)window_x);
    emit_reg(p, 0x41u, stat);
    if (object_left >= 0) {
        const uint8_t object[] = {16u, (uint8_t)(object_left + 8), 1u, 0u};
        emit_bytes(p, 0xFE00u, object, sizeof(object));
    }
}

static int ppu_shared_boundary_case(const char *name, uint8_t lcdc,
                                    int window_x, int object_left,
                                    uint64_t expected_delta) {
    guest_program p = {0};
    emit_ppu_boundary_fixture(&p, 0x28u, window_x, object_left);
    gbb_instance *machine = load_guest(&p, lcdc);
    if (machine == NULL) {
        fprintf(stderr, "FAIL ppu_shared_boundary: %s guest setup\n", name);
        return 1;
    }
    gbb_test_bus_event bus[4096], events[8192];
    gbb_test_observer_set(machine, bus, sizeof(bus) / sizeof(bus[0]));
    gbb_test_ppu_observer_set(machine, events, sizeof(events) / sizeof(events[0]));
    if (!run_until_lcdc_write(machine, bus, lcdc)) {
        fprintf(stderr, "FAIL ppu_shared_boundary: %s LCDC enable\n", name);
        gbb_destroy(machine);
        return 1;
    }
    const gbb_run_result run = gbb_run(machine, 1000u, NULL, 0u);
    const size_t bus_count = gbb_test_observer_count(machine);
    const size_t event_count = gbb_test_ppu_observer_count(machine);
    if (run.reason != GBB_STOP_BUDGET ||
        bus_count >= sizeof(bus) / sizeof(bus[0]) ||
        event_count >= sizeof(events) / sizeof(events[0])) {
        fprintf(stderr, "FAIL ppu_shared_boundary: %s bounded run/observer\n", name);
        gbb_destroy(machine);
        return 1;
    }
    const gbb_test_bus_event *enable = find_bus_event(bus, bus_count, 0xFF40u, 2u, lcdc);
    const gbb_test_bus_event *mode3 = find_ppu_event(events, event_count, 4u, 3, 0u);
    const gbb_test_bus_event *mode0 = mode3 == NULL ? NULL : find_ppu_event(
        events, event_count, 4u, 0, mode3->time_half_dots);
    const gbb_test_bus_event *next_mode2 = mode0 == NULL ? NULL : find_ppu_event(
        events, event_count, 4u, 2, mode0->time_half_dots + 1u);
    if (enable == NULL || mode3 == NULL || mode0 == NULL || next_mode2 == NULL) {
        fprintf(stderr, "FAIL ppu_shared_boundary: %s missing shared mode event\n", name);
        gbb_destroy(machine);
        return 1;
    }
    if (mode0->time_half_dots - mode3->time_half_dots != expected_delta) {
        fprintf(stderr,
                "FAIL ppu_shared_boundary: %s mode0 callback delta=%llu expected=%llu\n",
                name,
                (unsigned long long)(mode0->time_half_dots - mode3->time_half_dots),
                (unsigned long long)expected_delta);
        gbb_destroy(machine);
        return 1;
    }
    if (next_mode2->time_half_dots - enable->time_half_dots != 912u) {
        fprintf(stderr, "FAIL ppu_shared_boundary: %s fixed next mode2 cadence\n", name);
        gbb_destroy(machine);
        return 1;
    }
    size_t outputs = 0u, mode0_count = 0u, irq_count = 0u;
    const gbb_test_bus_event *x158 = NULL, *x159 = NULL;
    for (size_t i = 0u; i < event_count; ++i) {
        const gbb_test_bus_event *event = &events[i];
        if (event->time_half_dots < mode3->time_half_dots ||
            event->time_half_dots >= next_mode2->time_half_dots) continue;
        if (event->access == GBB_TEST_PPU_FETCH_OUTPUT) {
            if (outputs >= WIDTH || event->address != outputs) {
                fprintf(stderr, "FAIL ppu_shared_boundary: %s output x=%u ordinal=%zu\n",
                        name, (unsigned)event->address, outputs);
                gbb_destroy(machine);
                return 1;
            }
            if (event->address == 158u) x158 = event;
            if (event->address == 159u) x159 = event;
            ++outputs;
        } else if (event->access == 4u && event->value == 0u) {
            ++mode0_count;
        } else if (event->access == 5u) {
            ++irq_count;
        }
    }
    if (outputs != WIDTH || x158 == NULL || x159 == NULL || mode0_count != 1u ||
        x158->time_half_dots + 4u != mode0->time_half_dots ||
        x159->time_half_dots + 2u != mode0->time_half_dots) {
        fprintf(stderr,
                "FAIL ppu_shared_boundary: %s final output/one-callback transition\n",
                name);
        gbb_destroy(machine);
        return 1;
    }
    size_t full_irq_count = 0u;
    const gbb_test_bus_event *first_irq = NULL, *second_irq = NULL;
    for (size_t i = 0u; i < event_count; ++i) {
        if (events[i].access != 5u) continue;
        if (full_irq_count == 0u) first_irq = &events[i];
        else if (full_irq_count == 1u) second_irq = &events[i];
        ++full_irq_count;
    }
    if (irq_count != 1u || full_irq_count != 2u || first_irq == NULL ||
        second_irq == NULL || first_irq->time_half_dots != enable->time_half_dots ||
        second_irq->time_half_dots != mode0->time_half_dots) {
        fprintf(stderr, "FAIL ppu_shared_boundary: %s aggregate STAT edge sequence count=%zu\n",
                name, full_irq_count);
        gbb_destroy(machine);
        return 1;
    }
    char observation_id[96];
    const int id_length = snprintf(observation_id, sizeof(observation_id),
                                   "shifted-boundary-%s", name);
    if (id_length < 0 || (size_t)id_length >= sizeof(observation_id)) {
        gbb_destroy(machine);
        return 1;
    }
    static const char *const labels[] = {"x158", "x159", "mode0", "next-mode2"};
    const gbb_test_bus_event *const row_events[] = {x158, x159, mode0, next_mode2};
    emit_owned_boundary_record(observation_id, mode3->time_half_dots,
                               labels, row_events,
                               sizeof(row_events) / sizeof(row_events[0]));
    char stat_observation_id[96];
    const int stat_id_length = snprintf(stat_observation_id, sizeof(stat_observation_id),
                                        "shifted-stat-%s", name);
    if (stat_id_length < 0 || (size_t)stat_id_length >= sizeof(stat_observation_id)) {
        gbb_destroy(machine);
        return 1;
    }
    static const char *const stat_labels[] = {"mode2-enable", "mode0-irq"};
    const gbb_test_bus_event *const stat_events[] = {first_irq, second_irq};
    emit_owned_boundary_record(stat_observation_id, enable->time_half_dots,
                               stat_labels, stat_events,
                               sizeof(stat_events) / sizeof(stat_events[0]));
    gbb_destroy(machine);
    return 0;
}

static int stat_sample_shifted(uint8_t lcdc, int window_x, int object_left,
                               unsigned nop_count, uint64_t expected_delta,
                               uint8_t expected_mode) {
    guest_program p = {0};
    emit_ppu_boundary_fixture(&p, 0x08u, window_x, object_left);
    uint8_t tail[256] = {0};
    if (nop_count + 5u > sizeof(tail)) return 1;
    tail[nop_count] = 0xF0u; tail[nop_count + 1u] = 0x41u;
    tail[nop_count + 2u] = 0xEAu; tail[nop_count + 3u] = 0x00u;
    tail[nop_count + 4u] = 0xC0u;
    gbb_instance *machine = load_guest_with_tail(&p, lcdc, tail, nop_count + 5u);
    if (machine == NULL) {
        fprintf(stderr, "FAIL ppu_shared_boundary: shifted STAT guest setup\n");
        return 1;
    }
    gbb_test_bus_event events[4096];
    gbb_test_observer_set(machine, events, sizeof(events) / sizeof(events[0]));
    if (!run_until_lcdc_write(machine, events, lcdc)) {
        fprintf(stderr, "FAIL ppu_shared_boundary: shifted STAT LCDC enable\n");
        gbb_destroy(machine);
        return 1;
    }
    const gbb_run_result run = gbb_run(machine, 1200u, NULL, 0u);
    const size_t count = gbb_test_observer_count(machine);
    const gbb_test_bus_event *enable = find_bus_event(events, count, 0xFF40u, 2u, lcdc);
    const gbb_test_bus_event *read = find_bus_event(events, count, 0xFF41u, 1u, -1);
    if (run.reason != GBB_STOP_BUDGET || count >= sizeof(events) / sizeof(events[0]) ||
        enable == NULL || read == NULL ||
        read->time_half_dots - enable->time_half_dots != expected_delta ||
        (read->value & 3u) != expected_mode ||
        gbb_peek_ram(machine, 0xC000u) != read->value) {
        fprintf(stderr,
                "FAIL ppu_shared_boundary: shifted STAT sample nops=%u got_time=%llu mode=%u expected_time=%llu mode=%u run=%d\n",
                nop_count,
                enable == NULL || read == NULL ? UINT64_MAX :
                    (unsigned long long)(read->time_half_dots - enable->time_half_dots),
                read == NULL ? 0u : (unsigned)(read->value & 3u),
                (unsigned long long)expected_delta, (unsigned)expected_mode, run.reason);
        gbb_destroy(machine);
        return 1;
    }
    gbb_destroy(machine);
    return 0;
}

static int fetch_mode0_dot(uint8_t scx, uint8_t lcdc, uint8_t wy, uint8_t wx,
                           const uint8_t *oam, size_t oam_size,
                           uint16_t expected_dot) {
    guest_program p = {0};
    start_guest(&p);
    emit_reg(&p, 0x43, scx);
    emit_reg(&p, 0x4A, wy);
    emit_reg(&p, 0x4B, wx);
    if (oam != NULL) emit_bytes(&p, 0xFE00, oam, oam_size);
    gbb_instance *machine = load_guest(&p, lcdc);
    REQUIRE(machine != NULL);
    gbb_test_bus_event bus_events[256];
    gbb_test_bus_event ppu_events[1024];
    gbb_test_observer_set(machine, bus_events, 256);
    gbb_test_ppu_observer_set(machine, ppu_events,
                              sizeof(ppu_events) / sizeof(ppu_events[0]));
    gbb_run_result run = gbb_run(machine, 1800, NULL, 0);
    REQUIRE(run.reason == GBB_STOP_BUDGET);
    size_t bus_count = gbb_test_observer_count(machine);
    size_t ppu_count = gbb_test_ppu_observer_count(machine);
    REQUIRE(ppu_count < sizeof(ppu_events) / sizeof(ppu_events[0]));
    const gbb_test_bus_event *enable = find_bus_event(bus_events, bus_count, 0xFF40, 2, lcdc);
    REQUIRE(enable != NULL);
    const gbb_test_bus_event *mode0 = find_ppu_event(ppu_events, ppu_count, 4, 0,
                                                      enable->time_half_dots);
    if (mode0 == NULL) {
        fprintf(stderr, "missing mode0 scx=%u lcdc=%02x wx=%u objects=%zu count=%zu enable=%llu\n",
                scx, lcdc, wx, oam_size / 4u, ppu_count,
                (unsigned long long)enable->time_half_dots);
        for (size_t i = 0; i < ppu_count; ++i)
            fprintf(stderr, "ppu[%zu] t=%llu access=%u value=%u\n", i,
                    (unsigned long long)ppu_events[i].time_half_dots,
                    ppu_events[i].access, ppu_events[i].value);
    }
    REQUIRE(mode0 != NULL);
    const uint64_t observed_dot = (mode0->time_half_dots - enable->time_half_dots) / 2u;
    if (observed_dot != expected_dot)
        fprintf(stderr, "mode0 boundary scx=%u lcdc=%02x wx=%u objects=%zu observed=%llu expected=%u\n",
                scx, lcdc, wx, oam_size / 4u,
                (unsigned long long)observed_dot, (unsigned)expected_dot);
    REQUIRE(observed_dot == expected_dot);
    gbb_destroy(machine);
    return 0;
}

static int copy_completed_frame(gbb_instance *machine, uint8_t pixels[PIXELS]) {
    gbb_run_result run = gbb_run(machine, UINT64_C(180000), NULL, 0);
    if (run.reason != GBB_STOP_BUDGET) {
        fprintf(stderr, "guest stopped: reason=%d consumed=%llu\n", run.reason,
                (unsigned long long)run.consumed_half_dots);
        return 1;
    }
    gbb_frame_info info = {0};
    gbb_error error = gbb_copy_frame(machine, pixels, PIXELS, WIDTH, &info);
    if (error != GBB_OK || info.width != WIDTH || info.height != HEIGHT || info.generation == 0) {
        fprintf(stderr, "completed frame unavailable: error=%d generation=%llu\n", error,
                (unsigned long long)info.generation);
        return 1;
    }
    return 0;
}

static int compare_image(const char *name, const uint8_t actual[PIXELS],
                         const uint8_t expected[PIXELS]) {
    for (unsigned y = 0; y < HEIGHT; ++y) {
        for (unsigned x = 0; x < WIDTH; ++x) {
            size_t i = (size_t)y * WIDTH + x;
            if (actual[i] != expected[i]) {
                fprintf(stderr, "%s pixel (%u,%u): got %u expected %u\n",
                        name, x, y, actual[i], expected[i]);
                return 1;
            }
        }
    }
    return 0;
}

static void emit_owned_pixel_record(const char *name, const uint8_t actual[PIXELS]) {
    if (!owned_pixel_observation_mode) return;
    typedef struct { uint8_t x, y; } sample_point;
    static const sample_point bg_signed[] = {{0, 0}, {1, 0}, {8, 0}, {9, 0}};
    static const sample_point bg_unsigned[] = {{0, 0}, {7, 0}, {8, 0}};
    static const sample_point bg_scroll[] = {{0, 0}, {1, 0}, {2, 0}, {8, 0}, {9, 0}, {10, 0}};
    static const sample_point window[] = {{0, 0}, {0, 1}, {1, 1}, {0, 2}};
    static const sample_point sprite_8x8[] = {{0, 0}, {8, 0}, {15, 0}, {16, 0}, {24, 0}};
    static const sample_point sprite_8x16[] = {{0, 0}, {0, 7}, {0, 8}, {0, 15}};
    static const sample_point sprite_8x16_flip[] = {{0, 0}, {7, 0}, {0, 15}, {7, 15}};
    static const sample_point priority[] = {{0, 0}, {4, 0}, {8, 0}, {12, 0}};
    static const sample_point ten_objects[] = {{0, 0}, {79, 0}, {80, 0}};
    static const sample_point object_row[] = {
        {8, 0}, {9, 0}, {10, 0}, {11, 0}, {12, 0}, {13, 0}, {14, 0}, {15, 0}
    };
    static const sample_point raw_zero[] = {{8, 0}, {15, 0}};
    static const sample_point raw_bg_priority[] = {{8, 0}, {15, 0}};
    static const sample_point rank_before_behind[] = {
        {8, 0}, {12, 0}, {15, 0}, {16, 0}, {19, 0}, {20, 0}
    };
    static const sample_point equal_x_oam_tie[] = {{8, 0}, {15, 0}};
    static const sample_point behind_transparent_bg[] = {{8, 0}, {15, 0}};
    const sample_point *points = NULL;
    size_t count = 0;
    if (strcmp(name, "bg_signed_wrap_map_palette") == 0) {
        points = bg_signed; count = sizeof(bg_signed) / sizeof(bg_signed[0]);
    } else if (strcmp(name, "bg_unsigned_map_select") == 0) {
        points = bg_unsigned; count = sizeof(bg_unsigned) / sizeof(bg_unsigned[0]);
    } else if (strcmp(name, "bg_scx_fine_wrap_tile_planes") == 0) {
        points = bg_scroll; count = sizeof(bg_scroll) / sizeof(bg_scroll[0]);
    } else if (strcmp(name, "window_wx0_wy1_internal_line") == 0) {
        points = window; count = sizeof(window) / sizeof(window[0]);
    } else if (strcmp(name, "sprites_8x8_flip_palettes") == 0) {
        points = sprite_8x8; count = sizeof(sprite_8x8) / sizeof(sprite_8x8[0]);
    } else if (strcmp(name, "sprites_8x16_even_tile") == 0) {
        points = sprite_8x16; count = sizeof(sprite_8x16) / sizeof(sprite_8x16[0]);
    } else if (strcmp(name, "sprites_8x16_flip_pair") == 0) {
        points = sprite_8x16_flip; count = sizeof(sprite_8x16_flip) / sizeof(sprite_8x16_flip[0]);
    } else if (strcmp(name, "priority_transparency_x_and_oam") == 0) {
        points = priority; count = sizeof(priority) / sizeof(priority[0]);
    } else if (strcmp(name, "priority_ten_objects_per_line") == 0) {
        points = ten_objects; count = sizeof(ten_objects) / sizeof(ten_objects[0]);
    } else if (strcmp(name, "objects_one_fetched_raw_row") == 0) {
        points = object_row; count = sizeof(object_row) / sizeof(object_row[0]);
    } else if (strcmp(name, "objects_raw_zero_transparent") == 0) {
        points = raw_zero; count = sizeof(raw_zero) / sizeof(raw_zero[0]);
    } else if (strcmp(name, "objects_raw_bg_priority") == 0) {
        points = raw_bg_priority; count = sizeof(raw_bg_priority) / sizeof(raw_bg_priority[0]);
    } else if (strcmp(name, "objects_rank_before_behind") == 0) {
        points = rank_before_behind; count = sizeof(rank_before_behind) / sizeof(rank_before_behind[0]);
    } else if (strcmp(name, "objects_equal_x_oam_tie") == 0) {
        points = equal_x_oam_tie; count = sizeof(equal_x_oam_tie) / sizeof(equal_x_oam_tie[0]);
    } else if (strcmp(name, "objects_behind_transparent_bg") == 0) {
        points = behind_transparent_bg; count = sizeof(behind_transparent_bg) / sizeof(behind_transparent_bg[0]);
    } else {
        return;
    }
    printf("{\"schema_version\":1,\"family\":\"pixel\",\"id\":\"%s\",\"samples\":[", name);
    for (size_t i = 0; i < count; ++i) {
        if (i != 0u) putchar(',');
        const size_t index = (size_t)points[i].y * WIDTH + points[i].x;
        printf("[%u,%u,%u]", (unsigned)points[i].x, (unsigned)points[i].y,
               (unsigned)actual[index]);
    }
    puts("]}");
}

static void emit_owned_palette_record(const char *name, const uint8_t actual[PIXELS]) {
    if (!owned_pixel_observation_mode) return;
    typedef struct { uint8_t x, raw; } sample_point;
    static const sample_point bg_before[] = {{8u, 1u}, {14u, 1u}, {15u, 0u}};
    static const sample_point obj_live[] = {
        {8u, 1u}, {9u, 2u}, {10u, 3u}, {11u, 1u}, {12u, 2u},
        {13u, 2u}, {14u, 1u}, {15u, 0u}
    };
    const sample_point *points = NULL;
    size_t count = 0u;
    if (strcmp(name, "objects_palette_bg_before") == 0) {
        points = bg_before;
        count = sizeof(bg_before) / sizeof(bg_before[0]);
    } else if (strcmp(name, "objects_palette_obp0_live") == 0 ||
               strcmp(name, "objects_palette_obp1_live") == 0) {
        points = obj_live;
        count = sizeof(obj_live) / sizeof(obj_live[0]);
    } else {
        return;
    }
    printf("{\"schema_version\":1,\"family\":\"pixel\",\"id\":\"%s\",\"samples\":[", name);
    for (size_t i = 0u; i < count; ++i) {
        if (i != 0u) putchar(',');
        printf("[%u,0,%u,%u]", (unsigned)points[i].x, (unsigned)points[i].raw,
               (unsigned)actual[points[i].x]);
    }
    puts("]}");
}

static void emit_owned_boundary_record(const char *name, uint64_t origin,
                                       const char *const *labels,
                                       const gbb_test_bus_event *const *events,
                                       size_t count) {
    if (!owned_boundary_observation_mode) return;
    printf("{\"schema_version\":1,\"family\":\"boundary\",\"id\":\"%s\",\"samples\":[", name);
    for (size_t i = 0; i < count; ++i) {
        if (i != 0u) putchar(',');
        printf("[\"%s\",%" PRIu64 ",%u,%u]", labels[i],
               events[i]->time_half_dots - origin, (unsigned)events[i]->access,
               (unsigned)events[i]->value);
    }
    puts("]}");
}

static int run_image(const char *name, guest_program *p, uint8_t lcdc,
                     const uint8_t expected[PIXELS], int test_reset) {
    gbb_instance *machine = load_guest(p, lcdc);
    REQUIRE(machine != NULL);
    uint8_t actual[PIXELS], repeated[PIXELS];
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    REQUIRE(compare_image(name, actual, expected) == 0);
    if (owned_observation_mode) emit_owned_pixel_record(name, actual);
    gbb_frame_info info = {0};
    REQUIRE(gbb_copy_frame(machine, repeated, PIXELS, WIDTH, &info) == GBB_OK);
    REQUIRE(memcmp(actual, repeated, sizeof(actual)) == 0);
    if (test_reset) {
        REQUIRE(gbb_reset(machine) == GBB_OK);
        REQUIRE(copy_completed_frame(machine, repeated) == 0);
        REQUIRE(compare_image("reset", repeated, expected) == 0);
    }
    gbb_destroy(machine);
    return 0;
}

static int frame_composition_bg(void) {
    guest_program p = {0};
    uint8_t expected[PIXELS];

    /* Signed mode: tile 0 is fetched at $9000; SCX/SCY wrap to map row/column 31. */
    start_guest(&p);
    emit_solid_tile(&p, 0x9000, 3);
    emit_solid_tile(&p, 0x9010, 1);
    emit_solid_tile(&p, 0x8020, 2);    /* wrong BG map has a visibly different tile */
    const uint8_t map31_0 = 1, map31_31 = 0, other_map31_31 = 2;
    emit_bytes(&p, 0x9FE0, &map31_0, 1);
    emit_bytes(&p, 0x9FFF, &map31_31, 1);
    emit_bytes(&p, 0x9BFF, &other_map31_31, 1);
    emit_reg(&p, 0x47, 0x93);          /* color IDs 0,1,2,3 -> shades 3,0,1,2 */
    emit_reg(&p, 0x42, 255);
    emit_reg(&p, 0x43, 255);
    memset(expected, 2, sizeof(expected));
    memset(expected, 0, 9);            /* row 0, wrapped into map cell (31,0) */
    expected[0] = 2;                   /* signed tile 0 at $9000, palette color 3 */
    expected[9] = 2;                   /* wraps into map cell (0,1), tile 0 */
    REQUIRE(run_image("bg_signed_wrap_map_palette", &p, 0x89, expected, 1) == 0);

    /* Unsigned mode: tile 0 is fetched at $8000 and map $9C00 is selected. */
    memset(&p, 0, sizeof(p));
    start_guest(&p);
    emit_solid_tile(&p, 0x8000, 2);
    emit_solid_tile(&p, 0x8010, 1);
    const uint8_t selected = 0, alternate = 1;
    emit_bytes(&p, 0x9C00, &selected, 1);
    emit_bytes(&p, 0x9800, &alternate, 1);
    emit_reg(&p, 0x47, 0xE4);
    memset(expected, 2, sizeof(expected));
    REQUIRE(run_image("bg_unsigned_map_select", &p, 0x99, expected, 0) == 0);

    memset(&p, 0, sizeof(p));
    start_guest(&p);
    uint8_t tile_zero[16] = {0};
    uint8_t edge_tile[16] = {0};
    tile_zero[0] = 0x80;              /* low plane: local x=0 is color 1 */
    tile_zero[1] = 0x40;              /* high plane: local x=1 is color 2 */
    edge_tile[0] = 0x01;              /* both planes: local x=7 is color 3 */
    edge_tile[1] = 0x01;
    emit_bytes(&p, 0x8000, tile_zero, sizeof(tile_zero));
    emit_bytes(&p, 0x8010, edge_tile, sizeof(edge_tile));
    const uint8_t last_map_tile = 1;
    emit_bytes(&p, 0x981F, &last_map_tile, 1); /* map row 0, column 31 */
    emit_reg(&p, 0x47, 0xE4);
    emit_reg(&p, 0x42, 0);
    emit_reg(&p, 0x43, 255);           /* fine scroll 7 wraps from map column 31 */
    for (unsigned y = 0; y < HEIGHT; ++y) {
        const unsigned source_y = y;  /* SCY=0; visible rows do not wrap */
        const unsigned map_row = (source_y >> 3) & 31u;
        const unsigned tile_y = source_y & 7u;
        for (unsigned x = 0; x < WIDTH; ++x) {
            const unsigned source_x = (x + 255u) & 255u;
            const unsigned map_column = (source_x >> 3) & 31u;
            const unsigned tile_x = source_x & 7u;
            const unsigned tile_id = map_row == 0u && map_column == 31u ? 1u : 0u;
            const uint8_t *tile_data = tile_id == 1u ? edge_tile : tile_zero;
            const unsigned plane_offset = tile_y * 2u;
            const unsigned bit = 7u - tile_x;
            const unsigned color =
                ((tile_data[plane_offset] >> bit) & 1u) |
                (((tile_data[plane_offset + 1u] >> bit) & 1u) << 1u);
            expected[(size_t)y * WIDTH + x] = (uint8_t)((0xE4u >> (color * 2u)) & 3u);
        }
    }
    REQUIRE(run_image("bg_scx_fine_wrap_tile_planes", &p, 0x91, expected, 0) == 0);
    return 0;
}

static int ppu_fetch_tracer(void) {
    guest_program p = {0};
    uint8_t tile[16] = {0};
    tile[0] = expected_fetch_stages[3].value;
    tile[1] = expected_fetch_stages[5].value;
    start_guest(&p);
    emit_bytes(&p, expected_fetch_stages[2].address, tile, sizeof(tile));
    emit_bytes(&p, expected_fetch_stages[0].address,
               &expected_fetch_stages[1].value, 1u);
    emit_reg(&p, 0x47u, 0xE4u); /* BG raw colors 0..3 map to shades 0..3. */
    uint8_t expected[8];
    for (unsigned x = 0u; x < 8u; ++x) {
        const unsigned bit = 7u - x;
        const unsigned color = ((tile[0] >> bit) & 1u) |
                               (((tile[1] >> bit) & 1u) << 1u);
        expected[x] = (uint8_t)((0xE4u >> (color * 2u)) & 3u);
    }
    gbb_instance *machine = load_guest(&p, 0x91u);
    REQUIRE(machine != NULL);
    gbb_test_bus_event events[1024];
    gbb_test_ppu_observer_set(machine, events, 1024u);
    gbb_test_bus_event bus_events[4096];
    gbb_test_observer_set(machine, bus_events, 4096u);
    REQUIRE(run_until_lcdc_write(machine, bus_events, 0x91u));
    REQUIRE(gbb_test_ppu_inject_after_read(machine, GBB_TEST_PPU_FETCH_LOW_DATA,
                                            expected_fetch_stages[3].address, 0u));
    uint8_t actual[PIXELS];
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    for (unsigned x = 0u; x < 8u; ++x) {
        if (actual[x] != expected[x]) {
            fprintf(stderr, "ppu_fetch_tracer pixel %u: got %u expected sampled %u\n",
                    x, actual[x], expected[x]);
            gbb_destroy(machine);
            return 1;
        }
    }
    size_t stage_index = 0u;
    size_t output_index = 0u;
    for (size_t i = 0u; i < gbb_test_ppu_observer_count(machine); ++i) {
        const gbb_test_bus_event *event = &events[i];
        if (event->access >= GBB_TEST_PPU_FETCH_MAP_ADDRESS &&
            event->access <= GBB_TEST_PPU_FETCH_PUSH &&
            stage_index < sizeof(expected_fetch_stages) / sizeof(expected_fetch_stages[0])) {
            const ppu_fetch_expectation *want = &expected_fetch_stages[stage_index];
            if (event->access != want->access || event->address != want->address ||
                event->value != want->value) {
                fprintf(stderr, "ppu_fetch_tracer stage %s: got access=%u address=%04x value=%u\n",
                        want->stage, event->access, event->address, event->value);
                gbb_destroy(machine);
                return 1;
            }
            ++stage_index;
        } else if (event->access == GBB_TEST_PPU_FETCH_OUTPUT && output_index < 8u) {
            if (event->address != output_index || event->value != expected[output_index]) {
                fprintf(stderr, "ppu_fetch_tracer output %zu: got x=%u raw=%u expected=%u\n",
                        output_index, event->address, event->value, expected[output_index]);
                gbb_destroy(machine);
                return 1;
            }
            ++output_index;
        }
    }
    REQUIRE(stage_index == sizeof(expected_fetch_stages) / sizeof(expected_fetch_stages[0]));
    REQUIRE(output_index == 8u);
    gbb_destroy(machine);
    return 0;
}

static const uint8_t fetch_tile_a[8] = {1u, 0u, 3u, 2u, 2u, 3u, 0u, 1u};
static const uint8_t fetch_tile_b[8] = {2u, 3u, 0u, 1u, 1u, 0u, 3u, 2u};
static const uint8_t fetch_low_changed[8] = {0u, 0u, 2u, 2u, 2u, 2u, 0u, 0u};
static const uint8_t fetch_high_changed[8] = {1u, 0u, 1u, 0u, 0u, 1u, 0u, 1u};

static void emit_fetch_tiles(guest_program *p) {
    uint8_t tile_a[16], tile_b[16];
    for (unsigned row = 0u; row < 8u; ++row) {
        tile_a[row * 2u] = 0xA5u;
        tile_a[row * 2u + 1u] = 0x3Cu;
        tile_b[row * 2u] = 0x5Au;
        tile_b[row * 2u + 1u] = 0xC3u;
    }
    emit_bytes(p, 0x8000u, tile_a, sizeof(tile_a));
    emit_bytes(p, 0x8010u, tile_b, sizeof(tile_b));
}

static void emit_fetch_fixture(guest_program *p, uint8_t map0, uint8_t map1,
                               uint8_t scx, uint8_t scy) {
    start_guest(p);
    emit_fetch_tiles(p);
    const uint8_t map[2] = {map0, map1};
    emit_bytes(p, 0x9800u, map, sizeof(map));
    emit_reg(p, 0x47u, 0xE4u);
    emit_reg(p, 0x43u, scx);
    emit_reg(p, 0x42u, scy);
}

static const gbb_test_bus_event *fetch_event_nth(const gbb_test_bus_event *events,
                                                  size_t count, uint8_t access,
                                                  size_t occurrence) {
    for (size_t i = 0u; i < count; ++i) {
        if (events[i].access == access) {
            if (occurrence == 0u) return &events[i];
            --occurrence;
        }
    }
    return NULL;
}

static int expect_fetch_pixels(const uint8_t actual[PIXELS], unsigned first_x,
                               const uint8_t expected[8]) {
    for (unsigned i = 0u; i < 8u; ++i) {
        if (actual[first_x + i] != expected[i]) {
            fprintf(stderr, "fetch pixel x=%u: got shade %u expected %u\n",
                    first_x + i, (unsigned)actual[first_x + i],
                    (unsigned)expected[i]);
            return 0;
        }
    }
    return 1;
}

static int expect_first_fetch_times(const gbb_test_bus_event *events, size_t count) {
    static const uint8_t stages[] = {
        GBB_TEST_PPU_FETCH_MAP_ADDRESS,
        GBB_TEST_PPU_FETCH_MAP_DATA,
        GBB_TEST_PPU_FETCH_LOW_ADDRESS,
        GBB_TEST_PPU_FETCH_LOW_DATA,
        GBB_TEST_PPU_FETCH_HIGH_ADDRESS,
        GBB_TEST_PPU_FETCH_HIGH_DATA,
        GBB_TEST_PPU_FETCH_DRAIN,
        GBB_TEST_PPU_FETCH_PUSH
    };
    const gbb_test_bus_event *previous = NULL;
    for (size_t i = 0u; i < sizeof(stages) / sizeof(stages[0]); ++i) {
        const gbb_test_bus_event *current = fetch_event_nth(events, count, stages[i], 0u);
        if (current == NULL || (previous != NULL &&
            current->time_half_dots - previous->time_half_dots != 2u)) {
            fprintf(stderr, "fetch stage %u has an unexpected sample time\n",
                    (unsigned)stages[i]);
            return 0;
        }
        previous = current;
    }
    return 1;
}

static int ppu_fetch_map(void) {
    guest_program p = {0};
    uint8_t actual[PIXELS];
    gbb_test_bus_event events[1024];
    emit_fetch_fixture(&p, 0u, 1u, 0u, 0u);
    gbb_instance *machine = load_guest(&p, 0x91u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, 1024u);
    gbb_test_bus_event bus_events[4096];
    gbb_test_observer_set(machine, bus_events, 4096u);
    REQUIRE(run_until_lcdc_write(machine, bus_events, 0x91u));
    REQUIRE(gbb_test_ppu_inject_after_read(machine, GBB_TEST_PPU_FETCH_MAP_DATA,
                                            0x9800u, 1u));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    emit_fetch_observation("map", actual, events,
                           gbb_test_ppu_observer_count(machine), 16u);
    REQUIRE(expect_fetch_pixels(actual, 0u, fetch_tile_a));
    REQUIRE(expect_fetch_pixels(actual, 8u, fetch_tile_b));
    size_t count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *map_address = fetch_event_nth(
        events, count, GBB_TEST_PPU_FETCH_MAP_ADDRESS, 0u);
    const gbb_test_bus_event *map_data = fetch_event_nth(
        events, count, GBB_TEST_PPU_FETCH_MAP_DATA, 0u);
    const gbb_test_bus_event *next_address = fetch_event_nth(
        events, count, GBB_TEST_PPU_FETCH_MAP_ADDRESS, 1u);
    const gbb_test_bus_event *next_data = fetch_event_nth(
        events, count, GBB_TEST_PPU_FETCH_MAP_DATA, 1u);
    REQUIRE(map_address != NULL && map_address->address == 0x9800u);
    REQUIRE(map_data != NULL && map_data->address == 0x9800u && map_data->value == 0u);
    REQUIRE(next_address != NULL && next_address->address == 0x9801u);
    REQUIRE(next_data != NULL && next_data->address == 0x9801u && next_data->value == 1u);
    REQUIRE(map_address->time_half_dots < map_data->time_half_dots);
    REQUIRE(map_data->time_half_dots < next_address->time_half_dots);
    REQUIRE(expect_first_fetch_times(events, count));
    gbb_destroy(machine);

    /* A distinct pre-read map value selects B for the first fetched group. */
    memset(&p, 0, sizeof(p));
    emit_fetch_fixture(&p, 1u, 0u, 0u, 0u);
    machine = load_guest(&p, 0x91u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, 1024u);
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    REQUIRE(expect_fetch_pixels(actual, 0u, fetch_tile_b));
    count = gbb_test_ppu_observer_count(machine);
    map_data = fetch_event_nth(events, count, GBB_TEST_PPU_FETCH_MAP_DATA, 0u);
    REQUIRE(map_data != NULL && map_data->address == 0x9800u && map_data->value == 1u);
    gbb_destroy(machine);

    /* The map base is selected per map-address stage; signed and unsigned tile
     * addressing remain distinct and use the fetched tile number. */
    memset(&p, 0, sizeof(p));
    start_guest(&p);
    emit_fetch_tiles(&p);
    uint8_t signed_zero[16], map_zero = 0u, map_one = 1u;
    for (unsigned row = 0u; row < 8u; ++row) {
        signed_zero[row * 2u] = 0x5Au;
        signed_zero[row * 2u + 1u] = 0xC3u;
    }
    emit_bytes(&p, 0x9000u, signed_zero, sizeof(signed_zero));
    emit_bytes(&p, 0x9800u, &map_zero, 1u);
    emit_bytes(&p, 0x9C00u, &map_one, 1u);
    emit_reg(&p, 0x47u, 0xE4u);
    machine = load_guest(&p, 0x91u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, 1024u);
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    REQUIRE(expect_fetch_pixels(actual, 0u, fetch_tile_a));
    count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *low_address = fetch_event_nth(
        events, count, GBB_TEST_PPU_FETCH_LOW_ADDRESS, 0u);
    REQUIRE(low_address != NULL && low_address->address == 0x8000u);
    gbb_destroy(machine);

    machine = load_guest(&p, 0x99u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, 1024u);
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    REQUIRE(expect_fetch_pixels(actual, 0u, fetch_tile_b));
    count = gbb_test_ppu_observer_count(machine);
    map_address = fetch_event_nth(events, count, GBB_TEST_PPU_FETCH_MAP_ADDRESS, 0u);
    low_address = fetch_event_nth(events, count, GBB_TEST_PPU_FETCH_LOW_ADDRESS, 0u);
    REQUIRE(map_address != NULL && map_address->address == 0x9C00u);
    REQUIRE(low_address != NULL && low_address->address == 0x8010u);
    gbb_destroy(machine);

    /* SCX/SCY 255 wraps the coarse map position to row/column 31; the first
     * emitted bit is tile column seven, not a second fine-scroll discard. */
    memset(&p, 0, sizeof(p));
    emit_fetch_fixture(&p, 0u, 0u, 0xFFu, 0xFFu);
    emit_bytes(&p, 0x9BFFu, &map_one, 1u);
    machine = load_guest(&p, 0x91u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, 1024u);
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    REQUIRE(actual[0] == 2u);
    count = gbb_test_ppu_observer_count(machine);
    map_address = fetch_event_nth(events, count, GBB_TEST_PPU_FETCH_MAP_ADDRESS, 0u);
    map_data = fetch_event_nth(events, count, GBB_TEST_PPU_FETCH_MAP_DATA, 0u);
    low_address = fetch_event_nth(events, count, GBB_TEST_PPU_FETCH_LOW_ADDRESS, 0u);
    REQUIRE(map_address != NULL && map_address->address == 0x9BFFu &&
            map_address->value == 255u);
    REQUIRE(map_data != NULL && map_data->value == 1u);
    REQUIRE(low_address != NULL && low_address->address == 0x801Eu &&
            low_address->value == 7u);
    gbb_destroy(machine);
    return 0;
}

static gbb_instance *load_startup_machine(uint8_t initial_scx) {
    guest_program p = {0};
    uint8_t tile[16] = {0};
    const uint8_t map_tile = 0u;
    /* Hand-authored columns decode to raw colors 0,1,2,3,0,1,2,3. */
    tile[0] = 0x55u;
    tile[1] = 0x33u;
    start_guest(&p);
    emit_bytes(&p, 0x8000u, tile, sizeof(tile));
    emit_bytes(&p, 0x9800u, &map_tile, 1u);
    emit_reg(&p, 0x47u, 0xE4u);
    emit_reg(&p, 0x43u, initial_scx);
    static const uint8_t idle_nops[256] = {0};
    return load_guest_with_tail(&p, 0x91u, idle_nops, sizeof(idle_nops));
}

static const gbb_test_bus_event *fetch_output_x0(const gbb_test_bus_event *events,
                                                 size_t count) {
    for (size_t i = 0u; i < count; ++i)
        if (events[i].access == GBB_TEST_PPU_FETCH_OUTPUT && events[i].address == 0u)
            return &events[i];
    return NULL;
}

static void emit_startup_observation(const char *case_id,
                                     const gbb_test_bus_event *events,
                                     size_t count,
                                     const uint8_t pixels[PIXELS]) {
    if (!startup_observation_mode) return;
    const gbb_test_bus_event *mode3 = find_ppu_event(events, count, 4u, 3, 0u);
    const gbb_test_bus_event *output = fetch_output_x0(events, count);
    const gbb_test_bus_event *push = fetch_event_nth(
        events, count, GBB_TEST_PPU_FETCH_PUSH, 0u);
    if (mode3 == NULL || output == NULL || push == NULL || push->value > 8u) return;
    printf("{\"schema_version\":1,\"family\":\"startup\",\"id\":\"%s\","
           "\"model\":\"dmg-cpu-b-software-whole-dot\","
           "\"origin\":\"mode3-entry-callback\",\"first_output_half_dots\":%llu,"
           "\"source_column\":%u,\"push_count\":%u,\"first_raw\":%u,\"first_pixel\":%u}\n",
           case_id,
           (unsigned long long)(output->time_half_dots - mode3->time_half_dots),
           8u - (unsigned)push->value, (unsigned)push->value,
           (unsigned)output->value, (unsigned)pixels[0]);
}

static int check_startup_output(gbb_instance *machine, uint8_t expected_fine,
                                uint8_t expected_raw,
                                const char *case_id,
                                gbb_test_bus_event *events, uint8_t pixels[PIXELS]) {
    REQUIRE(copy_completed_frame(machine, pixels) == 0);
    const size_t count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *mode3 = find_ppu_event(events, count, 4u, 3, 0u);
    const gbb_test_bus_event *output = fetch_output_x0(events, count);
    emit_startup_observation(case_id, events, count, pixels);
    const uint64_t expected_time = mode3 == NULL ? 0u : mode3->time_half_dots +
        (uint64_t)(8u + expected_fine) * 2u;
    if (mode3 == NULL || output == NULL || output->time_half_dots != expected_time ||
        output->value != expected_raw || pixels[0] != expected_raw) {
        fprintf(stderr,
                "startup fine=%u: output=%llu raw=%u pixel=%u expected_time=%llu expected_raw=%u\n",
                expected_fine,
                (unsigned long long)(output == NULL ? 0u : output->time_half_dots),
                (unsigned)(output == NULL ? 0u : output->value), (unsigned)pixels[0],
                (unsigned long long)expected_time, (unsigned)expected_raw);
        return 1;
    }
    return 0;
}

static int prepare_startup_boundary_driver(gbb_instance *machine,
                                           gbb_test_bus_event *bus_events,
                                           size_t bus_capacity) {
    gbb_test_observer_set(machine, bus_events, bus_capacity);
    if (!run_until_lcdc_write(machine, bus_events, 0x91u)) return 0;
    const gbb_run_result run = gbb_run(machine, 16u, NULL, 0u);
    return run.reason == GBB_STOP_BUDGET && run.consumed_half_dots == 16u;
}

static int wait_for_first_map_address(gbb_instance *machine,
                                      const gbb_test_bus_event *events) {
    for (unsigned step = 0u; step < 1024u; ++step) {
        if (fetch_event_nth(events, gbb_test_ppu_observer_count(machine),
                            GBB_TEST_PPU_FETCH_MAP_ADDRESS, 0u) != NULL)
            return 1;
        const gbb_run_result run = gbb_run(machine, 8u, NULL, 0u);
        if (run.reason != GBB_STOP_BUDGET || run.consumed_half_dots != 8u) return 0;
    }
    return 0;
}

static int ppu_fetch_startup(void) {
    static const uint8_t first_raw[8] = {0u, 1u, 2u, 3u, 0u, 1u, 2u, 3u};
    for (uint8_t fine = 0u; fine < 8u; ++fine) {
        gbb_instance *machine = load_startup_machine(fine);
        REQUIRE(machine != NULL);
        gbb_test_bus_event events[1024];
        uint8_t pixels[PIXELS];
        gbb_test_ppu_observer_set(machine, events, 1024u);
        char case_id[16];
        (void)snprintf(case_id, sizeof(case_id), "fine-%u", (unsigned)fine);
        REQUIRE(check_startup_output(machine, fine, first_raw[fine], case_id,
                                     events, pixels) == 0);
        const size_t count = gbb_test_ppu_observer_count(machine);
        const gbb_test_bus_event *mode3 = find_ppu_event(events, count, 4u, 3, 0u);
        const gbb_test_bus_event *output = fetch_output_x0(events, count);
        const gbb_test_bus_event *push = fetch_event_nth(
            events, count, GBB_TEST_PPU_FETCH_PUSH, 0u);
        if (mode3 == NULL || output == NULL || push == NULL ||
            output->time_half_dots != mode3->time_half_dots +
                (uint64_t)(8u + fine) * 2u ||
            push->value != (uint8_t)(8u - fine)) {
            fprintf(stderr, "startup fine=%u: mode3/output/push timing or count mismatch\n",
                    (unsigned)fine);
            gbb_destroy(machine);
            return 1;
        }
        gbb_destroy(machine);
    }

    /* A write after age 5 but before the count-6 callback changes the live
     * sample from six to seven; equal-callback ordering is not exercised. */
    gbb_instance *machine = load_startup_machine(6u);
    REQUIRE(machine != NULL);
    gbb_test_bus_event events[1024];
    uint8_t pixels[PIXELS];
    gbb_test_ppu_observer_set(machine, events, 1024u);
    gbb_test_bus_event bus_events[256];
    REQUIRE(prepare_startup_boundary_driver(machine, bus_events, 256u));
    REQUIRE(gbb_test_schedule_scx_write_after_transfer_age(machine, 6u, 7u));
    REQUIRE(wait_for_first_map_address(machine, events));
    REQUIRE(check_startup_output(machine, 7u, first_raw[7], "before", events, pixels) == 0);
    REQUIRE(!gbb_test_scx_write_pending(machine));
    gbb_destroy(machine);

    /* A write after the count-2 callback cannot replace the captured value. */
    machine = load_startup_machine(2u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, 1024u);
    REQUIRE(prepare_startup_boundary_driver(machine, bus_events, 256u));
    REQUIRE(gbb_test_schedule_scx_write_after_transfer_age(machine, 3u, 7u));
    REQUIRE(wait_for_first_map_address(machine, events));
    REQUIRE(check_startup_output(machine, 2u, first_raw[2], "after", events, pixels) == 0);
    REQUIRE(!gbb_test_scx_write_pending(machine));
    gbb_destroy(machine);
    return 0;
}

static int ppu_fetch_fifo(void) {
    const uint8_t fine = 3u;
    gbb_instance *machine = load_startup_machine(fine);
    REQUIRE(machine != NULL);
    gbb_test_bus_event events[4096];
    gbb_test_ppu_observer_set(machine, events,
                              sizeof(events) / sizeof(events[0]));
    uint8_t pixels[PIXELS];
    REQUIRE(copy_completed_frame(machine, pixels) == 0);

    const size_t count = gbb_test_ppu_observer_count(machine);
    REQUIRE(count < sizeof(events) / sizeof(events[0]));
    const gbb_test_bus_event *mode3 = find_ppu_event(events, count, 4u, 3, 0u);
    const gbb_test_bus_event *first_push = fetch_event_nth(
        events, count, GBB_TEST_PPU_FETCH_PUSH, 0u);
    REQUIRE(mode3 != NULL && first_push != NULL && first_push->value == 5u);
    size_t output_count = 0u;
    uint64_t first_output_time = 0u;
    for (size_t i = 0u; i < count; ++i) {
        const gbb_test_bus_event *event = &events[i];
        if (event->access != GBB_TEST_PPU_FETCH_OUTPUT) continue;
        const unsigned x = (unsigned)(output_count % WIDTH);
        const unsigned expected = (x + fine) & 3u;
        if (event->address != x || event->value != expected) {
            fprintf(stderr,
                    "FIFO output %zu: got x=%u raw=%u expected x=%u raw=%u\n",
                    output_count, event->address, event->value, x, expected);
            gbb_destroy(machine);
            return 1;
        }
        if (output_count == 0u) first_output_time = event->time_half_dots;
        ++output_count;
    }
    REQUIRE(output_count >= WIDTH);
    REQUIRE(first_output_time == mode3->time_half_dots + (8u + fine) * 2u);
    for (unsigned x = 0u; x < WIDTH; ++x)
        REQUIRE(pixels[x] == ((x + fine) & 3u));
    gbb_destroy(machine);
    return 0;
}

static gbb_instance *load_isolation_machine(unsigned variant) {
    guest_program p = {0};
    start_guest(&p);
    if (variant == 0u) {
        emit_solid_tile(&p, 0x8000u, 1u);
        emit_solid_tile(&p, 0x8010u, 2u);
        emit_solid_tile(&p, 0x8020u, 3u);
    } else {
        emit_solid_tile(&p, 0x8000u, 3u);
        emit_solid_tile(&p, 0x8010u, 1u);
        emit_solid_tile(&p, 0x8020u, 2u);
    }
    uint8_t map[32];
    for (unsigned column = 0u; column < 32u; ++column)
        map[column] = (uint8_t)((column + (variant == 0u ? 0u : 2u)) % 3u);
    emit_bytes(&p, 0x9800u, map, sizeof(map));
    emit_reg(&p, 0x47u, 0xE4u);
    emit_reg(&p, 0x43u, variant == 0u ? 3u : 6u);
    emit_reg(&p, 0x42u, variant == 0u ? 2u : 5u);
    return load_guest(&p, 0x91u);
}

static int run_partition_calls(gbb_instance *machine, unsigned variant) {
    static const uint16_t slices[2][7] = {
        {1u, 3u, 13u, 37u, 101u, 257u, 89u},
        {2u, 5u, 17u, 53u, 127u, 191u, 71u}
    };
    for (unsigned i = 0u; i < 112u; ++i) {
        const uint64_t budget = slices[variant][i % 7u];
        const gbb_run_result run = gbb_run(machine, budget, NULL, 0u);
        if ((run.reason != GBB_STOP_BUDGET && run.reason != GBB_STOP_NO_PROGRESS) ||
            run.consumed_half_dots > budget) return 0;
    }
    return 1;
}

static int compare_isolated_machine(const char *name, gbb_instance *interleaved,
                                    gbb_instance *isolated) {
    uint8_t actual[PIXELS], expected[PIXELS];
    gbb_frame_info actual_info = {0}, expected_info = {0};
    if (gbb_test_master_time_half_dots(interleaved) !=
            gbb_test_master_time_half_dots(isolated) ||
        copy_completed_frame(interleaved, actual) != 0 ||
        copy_completed_frame(isolated, expected) != 0 ||
        gbb_copy_frame(interleaved, actual, sizeof(actual), WIDTH, &actual_info) != GBB_OK ||
        gbb_copy_frame(isolated, expected, sizeof(expected), WIDTH, &expected_info) != GBB_OK ||
        memcmp(actual, expected, sizeof(actual)) != 0 ||
        memcmp(&actual_info, &expected_info, sizeof(actual_info)) != 0) {
        fprintf(stderr, "%s output/frame differs from isolated execution\n", name);
        return 0;
    }
    size_t actual_size = 0u, expected_size = 0u;
    if (gbb_state_size(interleaved, &actual_size) != GBB_OK ||
        gbb_state_size(isolated, &expected_size) != GBB_OK ||
        actual_size != expected_size) return 0;
    uint8_t *actual_state = malloc(actual_size);
    uint8_t *expected_state = malloc(expected_size);
    if (actual_state == NULL || expected_state == NULL) {
        free(actual_state); free(expected_state);
        return 0;
    }
    const int same_state = gbb_save_state(interleaved, actual_state, actual_size) == GBB_OK &&
        gbb_save_state(isolated, expected_state, expected_size) == GBB_OK &&
        memcmp(actual_state, expected_state, actual_size) == 0;
    free(actual_state); free(expected_state);
    if (!same_state) fprintf(stderr, "%s canonical state differs from isolated execution\n", name);
    return same_state;
}

static int ppu_fetch_isolation(void) {
    gbb_instance *interleaved_a = load_isolation_machine(0u);
    gbb_instance *interleaved_b = load_isolation_machine(1u);
    gbb_instance *isolated_a = load_isolation_machine(0u);
    gbb_instance *isolated_b = load_isolation_machine(1u);
    REQUIRE(interleaved_a != NULL && interleaved_b != NULL &&
            isolated_a != NULL && isolated_b != NULL);
    for (unsigned i = 0u; i < 112u; ++i) {
        const uint16_t a_slices[] = {1u, 3u, 13u, 37u, 101u, 257u, 89u};
        const uint16_t b_slices[] = {2u, 5u, 17u, 53u, 127u, 191u, 71u};
        const gbb_run_result run_a = gbb_run(interleaved_a, a_slices[i % 7u], NULL, 0u);
        const gbb_run_result run_b = gbb_run(interleaved_b, b_slices[i % 7u], NULL, 0u);
        REQUIRE((run_a.reason == GBB_STOP_BUDGET || run_a.reason == GBB_STOP_NO_PROGRESS) &&
                run_a.consumed_half_dots <= a_slices[i % 7u]);
        REQUIRE((run_b.reason == GBB_STOP_BUDGET || run_b.reason == GBB_STOP_NO_PROGRESS) &&
                run_b.consumed_half_dots <= b_slices[i % 7u]);
    }
    REQUIRE(run_partition_calls(isolated_a, 0u));
    REQUIRE(run_partition_calls(isolated_b, 1u));
    REQUIRE(compare_isolated_machine("machine A", interleaved_a, isolated_a));
    REQUIRE(compare_isolated_machine("machine B", interleaved_b, isolated_b));
    uint8_t pixels_a[PIXELS], pixels_b[PIXELS];
    gbb_frame_info info_a = {0}, info_b = {0};
    REQUIRE(gbb_copy_frame(interleaved_a, pixels_a, sizeof(pixels_a), WIDTH, &info_a) == GBB_OK);
    REQUIRE(gbb_copy_frame(interleaved_b, pixels_b, sizeof(pixels_b), WIDTH, &info_b) == GBB_OK);
    REQUIRE(memcmp(pixels_a, pixels_b, sizeof(pixels_a)) != 0);
    gbb_destroy(interleaved_a); gbb_destroy(interleaved_b);
    gbb_destroy(isolated_a); gbb_destroy(isolated_b);
    return 0;
}

static int ppu_fetch_lifecycle(void) {
    guest_program p = {0}, tail = {0};
    start_guest(&p);
    emit_solid_tile(&p, 0x8000u, 1u);
    emit_reg(&p, 0x47u, 0xE4u);
    for (unsigned i = 0u; i < 30u; ++i) emit(&tail, 0x00u);
    emit_reg(&tail, 0x40u, 0x00u);
    uint8_t replacement[16];
    for (unsigned row = 0u; row < 8u; ++row) {
        replacement[row * 2u] = 0u;
        replacement[row * 2u + 1u] = 0xFFu;
    }
    emit_bytes(&tail, 0x8000u, replacement, sizeof(replacement));
    emit_reg(&tail, 0x40u, 0x91u);
    gbb_instance *machine = load_guest_with_tail(&p, 0x91u, tail.bytes, tail.size);
    REQUIRE(machine != NULL);
    gbb_test_bus_event ppu_events[4096], bus_events[4096];
    gbb_test_ppu_observer_set(machine, ppu_events,
                              sizeof(ppu_events) / sizeof(ppu_events[0]));
    gbb_test_observer_set(machine, bus_events,
                          sizeof(bus_events) / sizeof(bus_events[0]));
    uint8_t actual[PIXELS], expected[PIXELS];
    memset(expected, 2, sizeof(expected));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    REQUIRE(compare_image("LCD restart fetch source", actual, expected) == 0);
    size_t bus_count = gbb_test_observer_count(machine);
    const gbb_test_bus_event *last_enable = NULL;
    for (size_t i = 0u; i < bus_count; ++i)
        if (bus_events[i].address == 0xFF40u && bus_events[i].access == 2u &&
            bus_events[i].value == 0x91u) last_enable = &bus_events[i];
    REQUIRE(last_enable != NULL);
    const size_t ppu_count = gbb_test_ppu_observer_count(machine);
    int refetched_after_enable = 0;
    for (size_t i = 0u; i < ppu_count; ++i)
        if (ppu_events[i].access == GBB_TEST_PPU_FETCH_MAP_ADDRESS &&
            ppu_events[i].time_half_dots > last_enable->time_half_dots)
            refetched_after_enable = 1;
    REQUIRE(refetched_after_enable);
    REQUIRE(gbb_reset(machine) == GBB_OK);
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    REQUIRE(compare_image("repeated reset fetch source", actual, expected) == 0);
    gbb_destroy(machine);
    return 0;
}

static int run_startup_partitions(gbb_instance *machine, uint64_t total) {
    static const uint8_t parts[] = {1u, 2u, 3u, 5u, 8u, 13u, 21u, 34u};
    size_t index = 0u;
    uint64_t consumed_total = 0u;
    uint64_t carry = 0u;
    while (consumed_total < total) {
        const size_t part_index = index % (sizeof(parts) / sizeof(parts[0]));
        const uint64_t remaining = total - consumed_total;
        if (carry > remaining) return 0;
        const uint64_t room = remaining - carry;
        const uint64_t slice = room < parts[part_index] ? room : parts[part_index];
        const uint64_t budget = carry + slice;
        const gbb_run_result run = gbb_run(machine, budget, NULL, 0u);
        if ((run.reason != GBB_STOP_BUDGET && run.reason != GBB_STOP_NO_PROGRESS) ||
            run.consumed_half_dots > budget || run.consumed_half_dots > remaining)
            return 0;
        if (run.consumed_half_dots == 0u && budget == remaining) return 0;
        consumed_total += run.consumed_half_dots;
        carry = budget - run.consumed_half_dots;
        ++index;
    }
    return 1;
}

static int ppu_fetch_partition(void) {
    for (uint8_t fine = 0u; fine < 8u; ++fine) {
        gbb_instance *whole = load_startup_machine(fine);
        gbb_instance *split = load_startup_machine(fine);
        REQUIRE(whole != NULL && split != NULL);
        gbb_test_bus_event whole_events[1024], split_events[1024];
        gbb_test_ppu_observer_set(whole, whole_events, 1024u);
        gbb_test_ppu_observer_set(split, split_events, 1024u);
        const gbb_run_result full = gbb_run(whole, 180000u, NULL, 0u);
        REQUIRE(full.reason == GBB_STOP_BUDGET && full.consumed_half_dots != 0u);
        REQUIRE(run_startup_partitions(split, full.consumed_half_dots));
        uint8_t whole_pixels[PIXELS], split_pixels[PIXELS];
        gbb_frame_info whole_info = {0}, split_info = {0};
        REQUIRE(gbb_copy_frame(whole, whole_pixels, sizeof(whole_pixels), WIDTH,
                               &whole_info) == GBB_OK);
        REQUIRE(gbb_copy_frame(split, split_pixels, sizeof(split_pixels), WIDTH,
                               &split_info) == GBB_OK);
        const size_t whole_count = gbb_test_ppu_observer_count(whole);
        const size_t split_count = gbb_test_ppu_observer_count(split);
        if (memcmp(whole_pixels, split_pixels, sizeof(whole_pixels)) != 0 ||
            memcmp(&whole_info, &split_info, sizeof(whole_info)) != 0 ||
            whole_count != split_count ||
            memcmp(whole_events, split_events, whole_count * sizeof(whole_events[0])) != 0) {
            fprintf(stderr, "startup partition fine=%u changed pixels, stages, or timestamps\n",
                    (unsigned)fine);
            gbb_destroy(whole);
            gbb_destroy(split);
            return 1;
        }
        gbb_destroy(whole);
        gbb_destroy(split);
    }
    return 0;
}

static int ppu_fetch_planes(void) {
    guest_program p = {0};
    uint8_t actual[PIXELS];
    gbb_test_bus_event events[1024];
    emit_fetch_fixture(&p, 0u, 0u, 0u, 0u);
    gbb_instance *machine = load_guest(&p, 0x91u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, 1024u);
    gbb_test_bus_event bus_events[4096];
    gbb_test_observer_set(machine, bus_events, 4096u);
    REQUIRE(run_until_lcdc_write(machine, bus_events, 0x91u));
    REQUIRE(gbb_test_ppu_inject_after_read(machine, GBB_TEST_PPU_FETCH_LOW_DATA,
                                            0x8000u, 0u));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    emit_fetch_observation("planes", actual, events,
                           gbb_test_ppu_observer_count(machine), 16u);
    REQUIRE(expect_fetch_pixels(actual, 0u, fetch_tile_a));
    REQUIRE(expect_fetch_pixels(actual, 8u, fetch_low_changed));
    size_t count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *low_data = fetch_event_nth(
        events, count, GBB_TEST_PPU_FETCH_LOW_DATA, 0u);
    const gbb_test_bus_event *next_low = fetch_event_nth(
        events, count, GBB_TEST_PPU_FETCH_LOW_DATA, 1u);
    REQUIRE(low_data != NULL && low_data->address == 0x8000u && low_data->value == 0xA5u);
    REQUIRE(next_low != NULL && next_low->address == 0x8000u && next_low->value == 0u);
    REQUIRE(low_data->time_half_dots < next_low->time_half_dots);
    gbb_destroy(machine);

    memset(&p, 0, sizeof(p));
    emit_fetch_fixture(&p, 0u, 0u, 0u, 0u);
    machine = load_guest(&p, 0x91u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, 1024u);
    gbb_test_observer_set(machine, bus_events, 4096u);
    REQUIRE(run_until_lcdc_write(machine, bus_events, 0x91u));
    REQUIRE(gbb_test_ppu_inject_after_read(machine, GBB_TEST_PPU_FETCH_HIGH_DATA,
                                            0x8001u, 0u));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    REQUIRE(expect_fetch_pixels(actual, 0u, fetch_tile_a));
    REQUIRE(expect_fetch_pixels(actual, 8u, fetch_high_changed));
    count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *high_data = fetch_event_nth(
        events, count, GBB_TEST_PPU_FETCH_HIGH_DATA, 0u);
    const gbb_test_bus_event *next_high = fetch_event_nth(
        events, count, GBB_TEST_PPU_FETCH_HIGH_DATA, 1u);
    REQUIRE(high_data != NULL && high_data->address == 0x8001u && high_data->value == 0x3Cu);
    REQUIRE(next_high != NULL && next_high->address == 0x8001u && next_high->value == 0u);
    REQUIRE(high_data->time_half_dots < next_high->time_half_dots);
    gbb_destroy(machine);
    return 0;
}

static int ppu_fetch_registers(void) {
    guest_program p = {0};
    uint8_t actual[PIXELS];
    gbb_test_bus_event ppu_events[1024], bus_events[4096];
    emit_fetch_fixture(&p, 0u, 1u, 0u, 0u);
    guest_program tail = {0};
    for (unsigned i = 0u; i < 20u; ++i) emit(&tail, 0x00u);
    emit_reg(&tail, 0x40u, 0x99u); /* real guest write selects map $9C00 */
    emit_reg(&tail, 0x43u, 0xFFu); /* coarse SCX changes at later map-address stages */
    emit_reg(&tail, 0x42u, 8u);    /* coarse SCY changes at later map-address stages */
    gbb_instance *machine = load_guest_with_tail(&p, 0x91u, tail.bytes, tail.size);
    REQUIRE(machine != NULL);
    gbb_test_observer_set(machine, bus_events, 4096u);
    gbb_test_ppu_observer_set(machine, ppu_events, 1024u);
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    emit_fetch_observation("registers", actual, ppu_events,
                           gbb_test_ppu_observer_count(machine), 8u);
    size_t bus_count = gbb_test_observer_count(machine);
    size_t ppu_count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *map_write = find_bus_event(
        bus_events, bus_count, 0xFF40u, 2u, 0x99);
    const gbb_test_bus_event *scx_write = find_bus_event(
        bus_events, bus_count, 0xFF43u, 2u, 0xFF);
    const gbb_test_bus_event *scy_write = find_bus_event(
        bus_events, bus_count, 0xFF42u, 2u, 8);
    REQUIRE(map_write != NULL && scx_write != NULL && scy_write != NULL);
    REQUIRE(map_write->time_half_dots < scx_write->time_half_dots &&
            scx_write->time_half_dots < scy_write->time_half_dots);
    size_t before = 0u, after = 0u, map_index = 0u;
    for (size_t i = 0u; i < ppu_count; ++i) {
        const gbb_test_bus_event *event = &ppu_events[i];
        if (event->access != GBB_TEST_PPU_FETCH_MAP_ADDRESS) continue;
        REQUIRE(event->time_half_dots != map_write->time_half_dots &&
                event->time_half_dots != scx_write->time_half_dots &&
                event->time_half_dots != scy_write->time_half_dots);
        const uint16_t base = event->time_half_dots < map_write->time_half_dots
            ? 0x9800u : 0x9C00u;
        const unsigned column = event->time_half_dots < scx_write->time_half_dots
            ? (unsigned)(map_index & 31u)
            : (unsigned)((31u + map_index) & 31u);
        const uint8_t expected_y = event->time_half_dots < scy_write->time_half_dots
            ? 0u : 8u;
        const uint16_t expected_address = (uint16_t)(base +
            ((unsigned)(expected_y >> 3) * 32u) + column);
        if (event->address != expected_address || event->value != expected_y) {
            fprintf(stderr, "register sample %zu: got address=%04x y=%u expected %04x y=%u\n",
                    map_index, event->address, event->value, expected_address,
                    expected_y);
            gbb_destroy(machine);
            return 1;
        }
        if (event->time_half_dots < map_write->time_half_dots) ++before;
        else ++after;
        ++map_index;
        if (map_index == 20u) break; /* the next map record is the next frame's line zero */
    }
    REQUIRE(before > 0u && after > 0u);
    REQUIRE(expect_fetch_pixels(actual, 0u, fetch_tile_a));
    gbb_destroy(machine);

    /* A guest SCY write falls strictly between the first low/high address
     * samples. The map tile and low byte stay from row zero; only the high
     * plane address uses fine row one. */
    memset(&p, 0, sizeof(p));
    emit_fetch_fixture(&p, 0u, 0u, 0u, 0u);
    const uint8_t row_one[2] = {0x0Fu, 0xF0u};
    emit_bytes(&p, 0x8002u, row_one, sizeof(row_one));
    emit(&p, 0x06u); emit(&p, 0x01u); /* LD B,$01 */
    memset(&tail, 0, sizeof(tail));
    for (unsigned i = 0u; i < 17u; ++i) emit(&tail, 0x00u);
    emit(&tail, 0x78u);                         /* LD A,B */
    emit(&tail, 0xE0u); emit(&tail, 0x42u);    /* LDH [$FF42],A */
    machine = load_guest_with_tail(&p, 0x91u, tail.bytes, tail.size);
    REQUIRE(machine != NULL);
    gbb_test_observer_set(machine, bus_events, 4096u);
    gbb_test_ppu_observer_set(machine, ppu_events, 1024u);
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    bus_count = gbb_test_observer_count(machine);
    ppu_count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *scy_write_between = find_bus_event(
        bus_events, bus_count, 0xFF42u, 2u, 1);
    const gbb_test_bus_event *low_address_between = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_LOW_ADDRESS, 0u);
    const gbb_test_bus_event *low_data_between = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_LOW_DATA, 0u);
    const gbb_test_bus_event *high_address_between = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_HIGH_ADDRESS, 0u);
    const gbb_test_bus_event *high_data_between = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_HIGH_DATA, 0u);
    static const uint8_t mixed_row_pixels[8] = {3u, 2u, 3u, 2u, 0u, 1u, 0u, 1u};
    REQUIRE(scy_write_between != NULL && low_address_between != NULL &&
            low_data_between != NULL && high_address_between != NULL &&
            high_data_between != NULL);
    REQUIRE(low_address_between->time_half_dots < scy_write_between->time_half_dots &&
            scy_write_between->time_half_dots < high_address_between->time_half_dots);
    REQUIRE(low_address_between->address == 0x8000u && low_address_between->value == 0u);
    REQUIRE(low_data_between->address == 0x8000u && low_data_between->value == 0xA5u);
    REQUIRE(high_address_between->address == 0x8003u && high_address_between->value == 1u);
    REQUIRE(high_data_between->address == 0x8003u && high_data_between->value == 0xF0u);
    REQUIRE(expect_fetch_pixels(actual, 0u, mixed_row_pixels));
    gbb_destroy(machine);

    /* The real guest LCDC write likewise changes signed/unsigned tile-data
     * selection strictly between the two plane-address stages. */
    memset(&p, 0, sizeof(p));
    emit_fetch_fixture(&p, 0u, 0u, 0u, 0u);
    const uint8_t signed_tile_zero[2] = {0x00u, 0xF0u};
    emit_bytes(&p, 0x9000u, signed_tile_zero, sizeof(signed_tile_zero));
    emit(&p, 0x06u); emit(&p, 0x81u); /* LD B,$81: LCD on, BG on, signed tiles */
    memset(&tail, 0, sizeof(tail));
    for (unsigned i = 0u; i < 17u; ++i) emit(&tail, 0x00u);
    emit(&tail, 0x78u);                         /* LD A,B */
    emit(&tail, 0xE0u); emit(&tail, 0x40u);    /* LDH [$FF40],A */
    machine = load_guest_with_tail(&p, 0x91u, tail.bytes, tail.size);
    REQUIRE(machine != NULL);
    gbb_test_observer_set(machine, bus_events, 4096u);
    gbb_test_ppu_observer_set(machine, ppu_events, 1024u);
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    bus_count = gbb_test_observer_count(machine);
    ppu_count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *lcdc_write_between = find_bus_event(
        bus_events, bus_count, 0xFF40u, 2u, 0x81);
    low_address_between = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_LOW_ADDRESS, 0u);
    low_data_between = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_LOW_DATA, 0u);
    high_address_between = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_HIGH_ADDRESS, 0u);
    high_data_between = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_HIGH_DATA, 0u);
    REQUIRE(lcdc_write_between != NULL && low_address_between != NULL &&
            low_data_between != NULL && high_address_between != NULL &&
            high_data_between != NULL);
    REQUIRE(low_address_between->time_half_dots < lcdc_write_between->time_half_dots &&
            lcdc_write_between->time_half_dots < high_address_between->time_half_dots);
    REQUIRE(low_address_between->address == 0x8000u && low_address_between->value == 0u);
    REQUIRE(low_data_between->address == 0x8000u && low_data_between->value == 0xA5u);
    REQUIRE(high_address_between->address == 0x9001u && high_address_between->value == 0u);
    REQUIRE(high_data_between->address == 0x9001u && high_data_between->value == 0xF0u);
    REQUIRE(expect_fetch_pixels(actual, 0u, mixed_row_pixels));
    gbb_destroy(machine);

    /* A mode-3 guest write to VRAM is refused by the real CPU bus. The private
     * injection cases above intentionally bypass that bus only for causality. */
    memset(&p, 0, sizeof(p));
    emit_fetch_fixture(&p, 0u, 0u, 0u, 0u);
    emit(&p, 0x21u); emit(&p, 0x00u); emit(&p, 0x80u); /* LD HL,$8000 */
    emit(&p, 0x3Eu); emit(&p, 0x00u);                 /* LD A,$00 */
    memset(&tail, 0, sizeof(tail));
    for (unsigned i = 0u; i < 22u; ++i) emit(&tail, 0x00u);
    emit(&tail, 0x77u); /* LD [HL],A while mode 3 is active */
    emit(&tail, 0x3Eu); emit(&tail, 0x5Au); /* LD A,$5A: proves execution continued */
    emit(&tail, 0xEAu); emit(&tail, 0x00u); emit(&tail, 0xC0u); /* LD [$C000],A */
    machine = load_guest_with_tail(&p, 0x91u, tail.bytes, tail.size);
    REQUIRE(machine != NULL);
    gbb_test_observer_set(machine, bus_events, 4096u);
    gbb_test_ppu_observer_set(machine, ppu_events, 1024u);
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    bus_count = gbb_test_observer_count(machine);
    const gbb_test_bus_event *marker = find_bus_event(
        bus_events, bus_count, 0xC000u, 2u, 0x5A);
    REQUIRE(marker != NULL && gbb_peek_ram(machine, 0xC000u) == 0x5Au);
    ppu_count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *first_map = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_MAP_ADDRESS, 0u);
    const gbb_test_bus_event *mode3 = find_ppu_event(ppu_events, ppu_count, 4u, 3, 0u);
    const gbb_test_bus_event *mode0 = mode3 == NULL ? NULL : find_ppu_event(
        ppu_events, ppu_count, 4u, 0, mode3->time_half_dots);
    REQUIRE(first_map != NULL && mode3 != NULL && mode0 != NULL);
    REQUIRE(marker->time_half_dots > mode3->time_half_dots &&
            marker->time_half_dots < mode0->time_half_dots);
    REQUIRE(expect_fetch_pixels(actual, 0u, fetch_tile_a));
    gbb_destroy(machine);
    return 0;
}

static int ppu_fetch_palette(void) {
    guest_program p = {0}, tail = {0};
    uint8_t actual[PIXELS];
    gbb_test_bus_event ppu_events[1024], bus_events[4096];
    emit_fetch_fixture(&p, 0u, 0u, 0u, 0u);
    for (unsigned i = 0u; i < 24u; ++i) emit(&tail, 0x00u);
    emit_reg(&tail, 0x47u, 0x1Bu); /* reverse shades after the first pixels queue */
    gbb_instance *machine = load_guest_with_tail(&p, 0x91u, tail.bytes, tail.size);
    REQUIRE(machine != NULL);
    gbb_test_observer_set(machine, bus_events, 4096u);
    gbb_test_ppu_observer_set(machine, ppu_events, 1024u);
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    emit_fetch_observation("palette", actual, ppu_events,
                           gbb_test_ppu_observer_count(machine), 160u);
    size_t bus_count = gbb_test_observer_count(machine);
    size_t ppu_count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *palette_write = find_bus_event(
        bus_events, bus_count, 0xFF47u, 2u, 0x1B);
    REQUIRE(palette_write != NULL);
    const gbb_test_bus_event *before_output = NULL, *after_output = NULL;
    for (size_t i = 0u; i < ppu_count; ++i) {
        if (ppu_events[i].access != GBB_TEST_PPU_FETCH_OUTPUT) continue;
        if (ppu_events[i].time_half_dots < palette_write->time_half_dots)
            before_output = &ppu_events[i];
        if (after_output == NULL && ppu_events[i].time_half_dots > palette_write->time_half_dots)
            after_output = &ppu_events[i];
    }
    REQUIRE(before_output != NULL && after_output != NULL);
    REQUIRE(actual[before_output->address] == fetch_tile_a[before_output->address & 7u]);
    const uint8_t raw_after = fetch_tile_a[after_output->address & 7u];
    const uint8_t reversed[4] = {3u, 2u, 1u, 0u};
    REQUIRE(actual[after_output->address] == reversed[raw_after]);
    gbb_destroy(machine);
    return 0;
}

static void fill_window_expected(uint8_t expected[PIXELS], uint8_t third_tile) {
    memset(expected, 1, PIXELS);
    for (unsigned y = 0u; y < HEIGHT; ++y) {
        for (unsigned x = 3u; x < 11u; ++x) expected[y * WIDTH + x] = 2u;
        for (unsigned x = 11u; x < 19u; ++x) expected[y * WIDTH + x] = 3u;
        for (unsigned x = 19u; x < 27u; ++x) expected[y * WIDTH + x] = third_tile;
    }
}

static const gbb_test_bus_event *window_fetch_stage(
        const gbb_test_bus_event *events, size_t count, uint8_t access,
        uint64_t at_or_after) {
    for (size_t i = 0u; i < count; ++i) {
        if (events[i].access == access && events[i].time_half_dots >= at_or_after)
            return &events[i];
    }
    return NULL;
}

/* These first-row observations cover source/map/plane retention under the
 * current window transition policy; they do not claim restart/stall timing. */
static int ppu_fetch_window_observation(const char *case_id, uint8_t inject_access) {
    guest_program p = {0};
    uint8_t actual[PIXELS];
    gbb_test_bus_event events[2048], bus_events[4096];
    start_guest(&p);
    emit_solid_tile(&p, 0x8000u, 1u);
    emit_solid_tile(&p, 0x8010u, 2u);
    emit_solid_tile(&p, 0x8020u, 3u);
    uint8_t window_map[32u * 32u] = {0};
    for (unsigned row = 0u; row < 32u; ++row) {
        window_map[row * 32u] = 1u;
        window_map[row * 32u + 1u] = 2u;
        window_map[row * 32u + 2u] = 1u;
    }
    emit_bytes(&p, 0x9C00u, window_map, sizeof(window_map));
    emit_reg(&p, 0x47u, 0xE4u);
    emit_reg(&p, 0x4Au, 0u);
    emit_reg(&p, 0x4Bu, 10u);
    gbb_instance *machine = load_guest(&p, 0xF1u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, sizeof(events) / sizeof(events[0]));
    gbb_test_observer_set(machine, bus_events, sizeof(bus_events) / sizeof(bus_events[0]));
    REQUIRE(run_until_lcdc_write(machine, bus_events, 0xF1u));
    if (inject_access == GBB_TEST_PPU_FETCH_MAP_DATA) {
        REQUIRE(gbb_test_ppu_inject_after_read(machine, inject_access, 0x9C00u, 2u));
    } else {
        REQUIRE(inject_access == GBB_TEST_PPU_FETCH_HIGH_DATA);
        REQUIRE(gbb_test_ppu_inject_after_read(machine, inject_access, 0x8011u, 0u));
    }
    REQUIRE(copy_completed_frame(machine, actual) == 0);

    const size_t count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *window_map_event = NULL;
    for (size_t i = 0u; i < count; ++i) {
        if (events[i].access == GBB_TEST_PPU_FETCH_MAP_ADDRESS &&
            events[i].address >= 0x9C00u) {
            window_map_event = &events[i];
            break;
        }
    }
    REQUIRE(window_map_event != NULL);
    const uint8_t stage_accesses[] = {
        GBB_TEST_PPU_FETCH_MAP_ADDRESS, GBB_TEST_PPU_FETCH_MAP_DATA,
        GBB_TEST_PPU_FETCH_LOW_ADDRESS, GBB_TEST_PPU_FETCH_LOW_DATA,
        GBB_TEST_PPU_FETCH_HIGH_ADDRESS, GBB_TEST_PPU_FETCH_HIGH_DATA,
        GBB_TEST_PPU_FETCH_DRAIN, GBB_TEST_PPU_FETCH_PUSH
    };
    gbb_test_bus_event window_stages[sizeof(stage_accesses) / sizeof(stage_accesses[0])];
    for (size_t i = 0u; i < sizeof(stage_accesses) / sizeof(stage_accesses[0]); ++i) {
        const gbb_test_bus_event *event = i == 0u ? window_map_event : window_fetch_stage(
            events, count, stage_accesses[i], window_map_event->time_half_dots);
        REQUIRE(event != NULL);
        window_stages[i] = *event;
    }
    emit_fetch_observation(case_id, actual, window_stages,
                           sizeof(window_stages) / sizeof(window_stages[0]), 16u);
    static const uint8_t expected[16] = {
        1u, 1u, 1u, 2u, 2u, 2u, 2u, 2u,
        2u, 2u, 2u, 3u, 3u, 3u, 3u, 3u
    };
    for (unsigned x = 0u; x < sizeof(expected) / sizeof(expected[0]); ++x) {
        if (actual[x] != expected[x]) {
            fprintf(stderr, "fetch pixel x=%u: got shade %u expected %u\n",
                    x, (unsigned)actual[x], (unsigned)expected[x]);
            gbb_destroy(machine);
            return 1;
        }
    }
    gbb_destroy(machine);
    return 0;
}

static int ppu_fetch_window_registers(void) {
    guest_program p = {0}, tail = {0};
    uint8_t actual[PIXELS], expected[PIXELS];
    gbb_test_bus_event ppu_events[1024], bus_events[4096];
    start_guest(&p);
    emit_solid_tile(&p, 0x8000u, 1u);
    emit_solid_tile(&p, 0x8010u, 2u);
    emit_solid_tile(&p, 0x8020u, 3u);
    const uint8_t low_map_tiles[2] = {1u, 1u};
    const uint8_t high_map_tiles[2] = {2u, 2u};
    emit_bytes(&p, 0x9800u, low_map_tiles, sizeof(low_map_tiles));
    emit_bytes(&p, 0x9C00u, high_map_tiles, sizeof(high_map_tiles));
    emit_reg(&p, 0x47u, 0xE4u);
    emit_reg(&p, 0x4Au, 0u);
    emit_reg(&p, 0x4Bu, 7u);

    /* A real LCDC.6 write before the first window map-address callback selects
     * the high window map, whose tile identity has a different visible color. */
    emit_reg(&tail, 0x40u, 0xF9u);
    gbb_instance *machine = load_guest_with_tail(&p, 0xB9u, tail.bytes, tail.size);
    REQUIRE(machine != NULL);
    gbb_test_observer_set(machine, bus_events, sizeof(bus_events) / sizeof(bus_events[0]));
    gbb_test_ppu_observer_set(machine, ppu_events,
                              sizeof(ppu_events) / sizeof(ppu_events[0]));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    memset(expected, 1, sizeof(expected));
    for (unsigned y = 0u; y < 8u; ++y)
        for (unsigned x = 0u; x < 16u; ++x) expected[y * WIDTH + x] = 3u;
    REQUIRE(compare_image("window_map_select_before_capture", actual, expected) == 0);
    size_t ppu_count = gbb_test_ppu_observer_count(machine);
    size_t bus_count = gbb_test_observer_count(machine);
    const gbb_test_bus_event *before_write = find_bus_event(
        bus_events, bus_count, 0xFF40u, 2u, 0xF9u);
    const gbb_test_bus_event *before_window_map = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_MAP_ADDRESS, 1u);
    const gbb_test_bus_event *before_window_data = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_MAP_DATA, 1u);
    REQUIRE(before_write != NULL && before_window_map != NULL &&
            before_window_data != NULL);
    REQUIRE(before_write->time_half_dots < before_window_map->time_half_dots &&
            before_window_map->address == 0x9C00u &&
            before_window_data->address == 0x9C00u && before_window_data->value == 2u);
    gbb_destroy(machine);

    /* A later real LCDC.6 write occurs after tile 1 was captured but before
     * the next map address. The current group stays tile 1; later fetches use
     * tile 2 from the newly selected map. */
    memset(&tail, 0, sizeof(tail));
    for (unsigned i = 0u; i < 19u; ++i) emit(&tail, 0x00u);
    emit_reg(&tail, 0x40u, 0xF9u);
    machine = load_guest_with_tail(&p, 0xB9u, tail.bytes, tail.size);
    REQUIRE(machine != NULL);
    gbb_test_observer_set(machine, bus_events, sizeof(bus_events) / sizeof(bus_events[0]));
    gbb_test_ppu_observer_set(machine, ppu_events,
                              sizeof(ppu_events) / sizeof(ppu_events[0]));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    memset(expected, 1, sizeof(expected));
    for (unsigned y = 0u; y < 8u; ++y) {
        if (y == 0u)
            for (unsigned x = 0u; x < 8u; ++x) expected[y * WIDTH + x] = 2u;
        else
            for (unsigned x = 0u; x < 8u; ++x) expected[y * WIDTH + x] = 3u;
        for (unsigned x = 8u; x < 16u; ++x) expected[y * WIDTH + x] = 3u;
    }
    REQUIRE(compare_image("window_map_select_after_capture", actual, expected) == 0);
    ppu_count = gbb_test_ppu_observer_count(machine);
    bus_count = gbb_test_observer_count(machine);
    const gbb_test_bus_event *after_write = find_bus_event(
        bus_events, bus_count, 0xFF40u, 2u, 0xF9u);
    const gbb_test_bus_event *captured_window_map = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_MAP_ADDRESS, 1u);
    const gbb_test_bus_event *captured_window_data = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_MAP_DATA, 1u);
    const gbb_test_bus_event *next_window_map = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_MAP_ADDRESS, 2u);
    const gbb_test_bus_event *next_window_data = fetch_event_nth(
        ppu_events, ppu_count, GBB_TEST_PPU_FETCH_MAP_DATA, 2u);
    REQUIRE(after_write != NULL && captured_window_map != NULL &&
            captured_window_data != NULL && next_window_map != NULL &&
            next_window_data != NULL);
    REQUIRE(captured_window_data->time_half_dots < after_write->time_half_dots &&
            after_write->time_half_dots < next_window_map->time_half_dots);
    REQUIRE(captured_window_map->address == 0x9800u &&
            captured_window_data->address == 0x9800u && captured_window_data->value == 1u);
    REQUIRE(next_window_map->address == 0x9C01u &&
            next_window_data->address == 0x9C01u && next_window_data->value == 2u);
    gbb_destroy(machine);
    return 0;
}

static int ppu_fetch_window(void) {
    if (ppu_fetch_window_observation("window-map", GBB_TEST_PPU_FETCH_MAP_DATA) != 0 ||
        ppu_fetch_window_observation("window-planes", GBB_TEST_PPU_FETCH_HIGH_DATA) != 0)
        return 1;
    guest_program p = {0};
    uint8_t actual[PIXELS], expected[PIXELS];
    gbb_test_bus_event events[2048];
    gbb_test_bus_event bus_events[4096];
    start_guest(&p);
    emit_solid_tile(&p, 0x8000u, 1u); /* BG tile 0 */
    emit_solid_tile(&p, 0x8010u, 2u); /* window tile 1 */
    emit_solid_tile(&p, 0x8020u, 3u); /* window tile 2 */
    uint8_t window_map[32u * 32u] = {0};
    for (unsigned row = 0u; row < 32u; ++row) {
        window_map[row * 32u] = 1u;
        window_map[row * 32u + 1u] = 2u;
        window_map[row * 32u + 2u] = 1u;
    }
    emit_bytes(&p, 0x9C00u, window_map, sizeof(window_map));
    emit_reg(&p, 0x47u, 0xE4u);
    emit_reg(&p, 0x4Au, 0u);
    emit_reg(&p, 0x4Bu, 10u); /* window begins at screen x=3 */

    fill_window_expected(expected, 2u);

    gbb_instance *machine = load_guest(&p, 0xF1u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, sizeof(events) / sizeof(events[0]));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    REQUIRE(compare_image("window_wx10_two_tiles", actual, expected) == 0);
    const size_t count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *window_map_address = NULL;
    const gbb_test_bus_event *window_map_data = NULL;
    for (size_t i = 0u; i < count; ++i) {
        if (events[i].address == 0x9C00u &&
            events[i].access == GBB_TEST_PPU_FETCH_MAP_ADDRESS &&
            window_map_address == NULL) {
            window_map_address = &events[i];
        }
        if (events[i].address == 0x9C00u &&
            events[i].access == GBB_TEST_PPU_FETCH_MAP_DATA &&
            window_map_data == NULL) {
            window_map_data = &events[i];
        }
    }
    REQUIRE(window_map_address != NULL && window_map_data != NULL);
    REQUIRE(window_map_address->time_half_dots < window_map_data->time_half_dots);
    REQUIRE(window_map_data->value == 1u);
    const gbb_test_bus_event *window_low_address = NULL;
    for (size_t i = 0u; i < count; ++i) {
        if (events[i].access == GBB_TEST_PPU_FETCH_LOW_ADDRESS &&
            events[i].time_half_dots > window_map_data->time_half_dots) {
            window_low_address = &events[i];
            break;
        }
    }
    REQUIRE(window_low_address != NULL && window_low_address->address == 0x8010u);
    gbb_destroy(machine);

    /* A map byte changed after the named data read cannot replace the tile
     * already retained by the current window fetch. */
    machine = load_guest(&p, 0xF1u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, sizeof(events) / sizeof(events[0]));
    gbb_test_observer_set(machine, bus_events, sizeof(bus_events) / sizeof(bus_events[0]));
    REQUIRE(run_until_lcdc_write(machine, bus_events, 0xF1u));
    REQUIRE(gbb_test_ppu_inject_after_read(machine, GBB_TEST_PPU_FETCH_MAP_DATA,
                                            0x9C00u, 2u));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    fill_window_expected(expected, 2u);
    for (unsigned y = 1u; y < 8u; ++y)
        for (unsigned x = 3u; x < 11u; ++x) expected[y * WIDTH + x] = 3u;
    REQUIRE(compare_image("window_map_after_capture", actual, expected) == 0);
    gbb_destroy(machine);

    /* A low-plane byte injected after its read changes a later fetch of that
     * tile, while the current group retains the original low byte. */
    machine = load_guest(&p, 0xF1u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, sizeof(events) / sizeof(events[0]));
    gbb_test_observer_set(machine, bus_events, sizeof(bus_events) / sizeof(bus_events[0]));
    REQUIRE(run_until_lcdc_write(machine, bus_events, 0xF1u));
    REQUIRE(gbb_test_ppu_inject_after_read(machine, GBB_TEST_PPU_FETCH_LOW_DATA,
                                            0x8010u, 0xFFu));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    fill_window_expected(expected, 2u);
    for (unsigned y = 0u; y < HEIGHT; y += 8u) {
        if (y != 0u)
            for (unsigned x = 3u; x < 11u; ++x) expected[y * WIDTH + x] = 3u;
        for (unsigned x = 19u; x < 27u; ++x) expected[y * WIDTH + x] = 3u;
    }
    REQUIRE(compare_image("window_low_plane_after_capture", actual, expected) == 0);
    gbb_destroy(machine);

    /* A separate high-plane mutation proves the two retained plane bytes are
     * independent: later tile-1 reads lose their high bit, but the first group
     * still uses the sampled high byte. */
    machine = load_guest(&p, 0xF1u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, sizeof(events) / sizeof(events[0]));
    gbb_test_observer_set(machine, bus_events, sizeof(bus_events) / sizeof(bus_events[0]));
    REQUIRE(run_until_lcdc_write(machine, bus_events, 0xF1u));
    REQUIRE(gbb_test_ppu_inject_after_read(machine, GBB_TEST_PPU_FETCH_HIGH_DATA,
                                            0x8011u, 0u));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    fill_window_expected(expected, 2u);
    for (unsigned y = 0u; y < HEIGHT; y += 8u) {
        if (y != 0u)
            for (unsigned x = 3u; x < 11u; ++x) expected[y * WIDTH + x] = 0u;
        for (unsigned x = 19u; x < 27u; ++x) expected[y * WIDTH + x] = 0u;
    }
    REQUIRE(compare_image("window_high_plane_after_capture", actual, expected) == 0);
    gbb_destroy(machine);

    /* LCDC.6 selects the other window map while LCDC.3 keeps the BG on the
     * high map. The first window group must come from $9800. */
    guest_program low_map = {0};
    start_guest(&low_map);
    emit_solid_tile(&low_map, 0x8000u, 1u);
    emit_solid_tile(&low_map, 0x8010u, 2u);
    const uint8_t low_window_tile = 1u;
    emit_bytes(&low_map, 0x9800u, &low_window_tile, 1u);
    emit_reg(&low_map, 0x47u, 0xE4u);
    emit_reg(&low_map, 0x4Au, 0u);
    emit_reg(&low_map, 0x4Bu, 7u);
    machine = load_guest(&low_map, 0xB9u); /* BG map $9C00, window map $9800 */
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, sizeof(events) / sizeof(events[0]));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    memset(expected, 1, sizeof(expected));
    for (unsigned y = 0u; y < 8u; ++y)
        for (unsigned x = 0u; x < 8u; ++x) expected[y * WIDTH + x] = 2u;
    REQUIRE(compare_image("window_low_map_select", actual, expected) == 0);
    const size_t low_map_count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *low_window_map = NULL;
    const gbb_test_bus_event *low_window_data = NULL;
    const gbb_test_bus_event *low_window_plane = NULL;
    for (size_t i = 0u; i < low_map_count; ++i) {
        if (events[i].address == 0x9800u &&
            events[i].access == GBB_TEST_PPU_FETCH_MAP_ADDRESS &&
            low_window_map == NULL) low_window_map = &events[i];
        if (events[i].address == 0x9800u &&
            events[i].access == GBB_TEST_PPU_FETCH_MAP_DATA &&
            low_window_data == NULL) low_window_data = &events[i];
        if (events[i].address == 0x8010u &&
            events[i].access == GBB_TEST_PPU_FETCH_LOW_ADDRESS &&
            low_window_plane == NULL) low_window_plane = &events[i];
    }
    REQUIRE(low_window_map != NULL && low_window_data != NULL &&
            low_window_plane != NULL && low_window_data->value == 1u);
    REQUIRE(low_window_map->time_half_dots < low_window_data->time_half_dots &&
            low_window_data->time_half_dots < low_window_plane->time_half_dots);
    gbb_destroy(machine);

    /* In signed mode, window tile $FF selects $8FF0 rather than unsigned
     * address $8FF0 being confused with another map/source value. */
    guest_program signed_window = {0};
    start_guest(&signed_window);
    emit_solid_tile(&signed_window, 0x8FF0u, 2u);
    const uint8_t signed_window_tile = 0xFFu;
    emit_bytes(&signed_window, 0x9C00u, &signed_window_tile, 1u);
    emit_reg(&signed_window, 0x47u, 0xE4u);
    emit_reg(&signed_window, 0x4Au, 0u);
    emit_reg(&signed_window, 0x4Bu, 7u);
    machine = load_guest(&signed_window, 0xE1u); /* signed tile data, map $9C00 */
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, sizeof(events) / sizeof(events[0]));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    memset(expected, 0, sizeof(expected));
    for (unsigned y = 0u; y < 8u; ++y)
        for (unsigned x = 0u; x < 8u; ++x) expected[y * WIDTH + x] = 2u;
    REQUIRE(compare_image("window_signed_tile", actual, expected) == 0);
    const size_t signed_count = gbb_test_ppu_observer_count(machine);
    const gbb_test_bus_event *signed_map_data = NULL;
    const gbb_test_bus_event *signed_low_address = NULL;
    for (size_t i = 0u; i < signed_count; ++i) {
        if (events[i].access == GBB_TEST_PPU_FETCH_MAP_DATA &&
            events[i].address == 0x9C00u && signed_map_data == NULL)
            signed_map_data = &events[i];
        if (events[i].access == GBB_TEST_PPU_FETCH_LOW_ADDRESS &&
            events[i].address == 0x8FF0u && signed_low_address == NULL)
            signed_low_address = &events[i];
    }
    REQUIRE(signed_map_data != NULL && signed_map_data->value == 0xFFu &&
            signed_low_address != NULL &&
            signed_map_data->time_half_dots < signed_low_address->time_half_dots);
    gbb_destroy(machine);
    return ppu_fetch_window_registers();
}

static int frame_composition_window(void) {
    if (ppu_fetch_window() != 0) return 1;
    guest_program p = {0};
    uint8_t expected[PIXELS];
    start_guest(&p);
    emit_solid_tile(&p, 0x8000, 1);    /* BG tile 0 */
    uint8_t window_tile_data[16] = {0};
    window_tile_data[1] = 0xFF;        /* row 0: color 2 */
    window_tile_data[2] = 0xFF;        /* row 1: color 3 */
    window_tile_data[3] = 0xFF;
    for (unsigned row = 2; row < 8; ++row)
        window_tile_data[row * 2u] = 0xFF; /* remaining rows: color 1 */
    emit_bytes(&p, 0x8010, window_tile_data, sizeof(window_tile_data));
    const uint8_t window_tile = 1;
    emit_bytes(&p, 0x9C00, &window_tile, 1);
    emit_reg(&p, 0x47, 0xE4);
    emit_reg(&p, 0x4A, 1);             /* WY: line 0 remains background */
    emit_reg(&p, 0x4B, 0);             /* WX=0: the first 7 window pixels are clipped */
    memset(expected, 1, sizeof(expected));
    expected[0] = 1;                   /* (0,0), before WY */
    expected[WIDTH] = 2;               /* (0,1): window's clipped local pixel 7, row 0 */
    expected[WIDTH * 2u] = 3;          /* (0,2): window internal line 1 */
    REQUIRE(run_image("window_wx0_wy1_internal_line", &p, 0xF1, expected, 0) == 0);
    return 0;
}

static int ppu_window_restart_case(uint8_t wx, int object_offset) {
    guest_program p = {0};
    uint8_t actual[PIXELS];
    gbb_test_bus_event events[2048];
    const unsigned start_x = (unsigned)wx - 7u;
    const int object_enabled = object_offset != 99;
    const int object_left = (int)start_x + object_offset;
    const char *case_name = object_enabled ? "object" : "restart";
    start_guest(&p);
    emit_solid_tile(&p, 0x8000u, 1u); /* BG raw color 1 */
    emit_solid_tile(&p, 0x8010u, 2u); /* OBJ raw color 2 */
    emit_solid_tile(&p, 0x8020u, 3u); /* first window tile, raw color 3 */
    uint8_t bg_map[20] = {0};
    uint8_t window_map[20] = {2u, 0u};
    emit_bytes(&p, 0x9800u, bg_map, sizeof(bg_map));
    emit_bytes(&p, 0x9C00u, window_map, sizeof(window_map));
    emit_reg(&p, 0x47u, 0xE4u);
    emit_reg(&p, 0x48u, 0xE4u);
    emit_reg(&p, 0x4Au, 0u);
    emit_reg(&p, 0x4Bu, wx);
    if (object_enabled) {
        const uint8_t object[] = {
            16u, (uint8_t)(object_left + 8), 1u, 0u
        };
        emit_bytes(&p, 0xFE00u, object, sizeof(object));
    }

    const uint8_t lcdc = object_enabled ? 0xF3u : 0xF1u;
    gbb_instance *machine = load_guest(&p, lcdc);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events,
                              sizeof(events) / sizeof(events[0]));
    REQUIRE(copy_completed_frame(machine, actual) == 0);

    for (unsigned x = 0u; x < WIDTH; ++x) {
        uint8_t expected = x < start_x ? 1u :
            (x < start_x + 8u ? 3u : 1u);
        if (object_enabled && (int)x >= object_left &&
            (int)x < object_left + 8)
            expected = 2u;
        if (actual[x] != expected) {
            fprintf(stderr,
                    "FAIL ppu_window_%s WX=%u x=%u got=%u expected=%u\n",
                    case_name, wx, x,
                    (unsigned)actual[x], (unsigned)expected);
            gbb_destroy(machine);
            return 1;
        }
    }

    const size_t event_count = gbb_test_ppu_observer_count(machine);
    REQUIRE(event_count < sizeof(events) / sizeof(events[0]));
    size_t output_count = 0u;
    const gbb_test_bus_event *first_window_map = NULL;
    const gbb_test_bus_event *first_window_output = NULL;
    const gbb_test_bus_event *next_window_map = NULL;
    const gbb_test_bus_event *mode3 = NULL;
    const gbb_test_bus_event *mode0 = NULL;
    const gbb_test_bus_event *restart = NULL;
    for (size_t i = 0u; i < event_count; ++i) {
        const gbb_test_bus_event *event = &events[i];
        if (event->access == GBB_TEST_PPU_WINDOW_RESTART) {
            if (restart == NULL) restart = event;
        } else if (event->access == GBB_TEST_PPU_FETCH_OUTPUT) {
            if (output_count < WIDTH && event->address != output_count) {
                fprintf(stderr,
                        "FAIL ppu_window_%s WX=%u output[%zu]=%u\n",
                        case_name, wx,
                        output_count, (unsigned)event->address);
                gbb_destroy(machine);
                return 1;
            }
            if (output_count < WIDTH) {
                if (event->address == start_x) first_window_output = event;
                ++output_count;
            }
        } else if (event->access == GBB_TEST_PPU_FETCH_MAP_ADDRESS &&
                   event->address >= 0x9C00u) {
            if (first_window_map == NULL) first_window_map = event;
            else if (next_window_map == NULL) next_window_map = event;
        } else if (event->access == 4u && event->value == 3u && mode3 == NULL) {
            mode3 = event;
        }
    }
    if (mode3 != NULL)
        mode0 = find_ppu_event(events, event_count, 4u, 0,
                               mode3->time_half_dots);
    const uint64_t expected_map_to_output = object_offset == 0 ? 40u : 14u;
    if (output_count != WIDTH || first_window_map == NULL ||
        first_window_output == NULL || mode3 == NULL || mode0 == NULL ||
        restart == NULL || restart->address != start_x || restart->value != 0u ||
        first_window_map->address != 0x9C00u ||
        first_window_output->value != 3u ||
        first_window_output->time_half_dots - first_window_map->time_half_dots !=
            expected_map_to_output) {
        fprintf(stderr,
                "FAIL ppu_window_%s WX=%u restart events outputs=%zu map=%p output=%p modes=%p/%p restart=%p/%u/%u\n",
                case_name, wx, output_count,
                (const void *)first_window_map, (const void *)first_window_output,
                (const void *)mode3, (const void *)mode0, (const void *)restart,
                restart != NULL ? (unsigned)restart->address : 0u,
                restart != NULL ? (unsigned)restart->value : 0u);
        gbb_destroy(machine);
        return 1;
    }
    if (wx == 10u &&
        (next_window_map == NULL || next_window_map->address != 0x9C01u)) {
        fprintf(stderr, "FAIL ppu_window_restart: cursor did not advance to column 1\n");
        gbb_destroy(machine);
        return 1;
    }
    const uint64_t expected_boundary = !object_enabled ? 352u :
        object_offset < 0 ? 374u : object_offset == 0 ? 378u : 376u;
    if (mode0->time_half_dots - mode3->time_half_dots != expected_boundary) {
        fprintf(stderr,
                "FAIL ppu_window_%s WX=%u mode0 delta=%llu expected=%llu\n",
                case_name, wx,
                (unsigned long long)(mode0->time_half_dots - mode3->time_half_dots),
                (unsigned long long)expected_boundary);
        gbb_destroy(machine);
        return 1;
    }
    gbb_destroy(machine);
    return 0;
}

static int ppu_window_restart(void) {
    if (ppu_window_restart_case(7u, 99) != 0 ||
        ppu_window_restart_case(10u, 99) != 0 ||
        ppu_window_restart_case(166u, 99) != 0) return 1;
    return 0;
}

static int ppu_window_object(void) {
    if (ppu_window_restart_case(10u, -1) != 0 ||
        ppu_window_restart_case(10u, 0) != 0 ||
        ppu_window_restart_case(10u, 1) != 0) return 1;
    return 0;
}

static int frame_composition_sprites(void) {
    guest_program p = {0};
    uint8_t expected[PIXELS];
    uint8_t oam[16] = {
        16, 8, 1, 0,                 /* 8x8 solid color 2 */
        16, 16, 2, 0x30,             /* X flip and OBP1 */
        16, 24, 3, 0x40,             /* Y flip exposes source row 7 */
        16, 32, 5, 0                  /* fourth 8x8 object */
    };
    start_guest(&p);
    emit_solid_tile(&p, 0x8010, 2);
    emit_row_tile(&p, 0x8020, 0, 1, 0x80);
    emit_row_tile(&p, 0x8030, 7, 3, 0xFF);
    emit_solid_tile(&p, 0x8050, 3);
    emit_bytes(&p, 0xFE00, oam, sizeof(oam));
    emit_reg(&p, 0x47, 0xE4);
    emit_reg(&p, 0x48, 0xE4);
    emit_reg(&p, 0x49, 0xE8);        /* OBP1 maps color 1 to shade 2 */
    memset(expected, 0, sizeof(expected));
    for (unsigned y = 0; y < 8; ++y) {
        for (unsigned x = 0; x < 8; ++x) expected[y * WIDTH + x] = 2;
        if (y == 0) expected[y * WIDTH + 15] = 2; /* X flip + OBP1 moves source x=0 to shade 2 */
        if (y == 0)
            for (unsigned x = 16; x < 24; ++x) expected[y * WIDTH + x] = 3;
        for (unsigned x = 24; x < 32; ++x) expected[y * WIDTH + x] = 3;
    }
    REQUIRE(run_image("sprites_8x8_flip_palettes", &p, 0x93, expected, 0) == 0);

    memset(&p, 0, sizeof(p));
    start_guest(&p);
    emit_solid_tile(&p, 0x8040, 1);    /* 8x16 mode ignores tile ID bit 0 */
    emit_solid_tile(&p, 0x8050, 3);
    const uint8_t tall_object[] = {16, 8, 5, 0};
    emit_bytes(&p, 0xFE00, tall_object, sizeof(tall_object));
    emit_reg(&p, 0x47, 0xE4);
    emit_reg(&p, 0x48, 0xE4);
    memset(expected, 0, sizeof(expected));
    for (unsigned y = 0; y < 8; ++y)
        for (unsigned x = 0; x < 8; ++x) expected[y * WIDTH + x] = 1;
    for (unsigned y = 8; y < 16; ++y)
        for (unsigned x = 0; x < 8; ++x) expected[y * WIDTH + x] = 3;
    REQUIRE(run_image("sprites_8x16_even_tile", &p, 0x97, expected, 0) == 0);

    memset(&p, 0, sizeof(p));
    start_guest(&p);
    uint8_t top_tile[16] = {0}, bottom_tile[16] = {0};
    top_tile[0] = 0x80;               /* top tile: row 0, local x=0 -> color 1 */
    bottom_tile[15] = 0x01;            /* bottom tile: row 7, local x=7 -> color 2 */
    emit_bytes(&p, 0x8040, top_tile, sizeof(top_tile));
    emit_bytes(&p, 0x8050, bottom_tile, sizeof(bottom_tile));
    const uint8_t flipped_tall_object[] = {16, 8, 5, 0x60};
    emit_bytes(&p, 0xFE00, flipped_tall_object, sizeof(flipped_tall_object));
    emit_reg(&p, 0x47, 0xE4);
    emit_reg(&p, 0x48, 0xE4);
    memset(expected, 0, sizeof(expected));
    expected[0] = 2;                  /* flipped (7,15) comes from tile 5 row 7 */
    expected[15u * WIDTH + 7u] = 1;   /* flipped (0,0) comes from even tile 4 row 0 */
    REQUIRE(run_image("sprites_8x16_flip_pair", &p, 0x97, expected, 0) == 0);
    return 0;
}

static int frame_composition_priority(void) {
    guest_program p = {0};
    uint8_t expected[PIXELS];
    const uint8_t overlap_oam[] = {
        16, 8, 4, 0,                 /* transparent, but first in OAM */
        16, 16, 1, 0x80,             /* behind nonzero BG */
        16, 12, 2, 0,                 /* smaller X wins in overlap */
        16, 12, 1, 0                  /* equal X loses to lower OAM index */
    };
    start_guest(&p);
    emit_solid_tile(&p, 0x8000, 1);  /* nonzero BG color */
    emit_solid_tile(&p, 0x8010, 2);
    emit_solid_tile(&p, 0x8020, 3);
    emit_bytes(&p, 0xFE00, overlap_oam, sizeof(overlap_oam));
    emit_reg(&p, 0x47, 0xE4);
    emit_reg(&p, 0x48, 0xE7);        /* OBJ color 0 would be shade 3 if not transparent */
    memset(expected, 1, sizeof(expected));
    for (unsigned y = 0; y < 8; ++y)
        for (unsigned x = 4; x < 12; ++x) expected[y * WIDTH + x] = 3;
    REQUIRE(run_image("priority_transparency_x_and_oam", &p, 0x93, expected, 0) == 0);

    memset(&p, 0, sizeof(p));
    start_guest(&p);
    emit_solid_tile(&p, 0x8010, 1);
    emit_solid_tile(&p, 0x8020, 2);
    uint8_t ten[40] = {0};
    for (unsigned i = 0; i < 10; ++i) {
        ten[i * 4u] = 16;
        ten[i * 4u + 1u] = (uint8_t)(8u + i * 8u);
        ten[i * 4u + 2u] = 1;
    }
    uint8_t eleventh[] = {16, 120, 2, 0};
    emit_bytes(&p, 0xFE00, ten, sizeof(ten));
    emit_bytes(&p, 0xFE28, eleventh, sizeof(eleventh));
    emit_reg(&p, 0x47, 0xE4);
    emit_reg(&p, 0x48, 0xE4);
    memset(expected, 0, sizeof(expected));
    for (unsigned y = 0; y < 8; ++y)
        for (unsigned x = 0; x < 80; ++x) expected[y * WIDTH + x] = 1;
    REQUIRE(run_image("priority_ten_objects_per_line", &p, 0x93, expected, 0) == 0);
    return 0;
}

static int ppu_object_composition(void) {
    guest_program p = {0};
    uint8_t expected[PIXELS];

    /* Raw OBJ zero stays transparent even when its palette would make zero
     * dark; the visible BG raw one maps to shade two through nonidentity BGP. */
    start_guest(&p);
    emit_solid_tile(&p, 0x8000u, 1u);
    const uint8_t transparent_object[] = {16u, 16u, 1u, 0u};
    emit_bytes(&p, 0xFE00u, transparent_object, sizeof(transparent_object));
    emit_reg(&p, 0x47u, 0xF8u);
    emit_reg(&p, 0x48u, 0x03u);
    memset(expected, 2, sizeof(expected));
    REQUIRE(run_image("objects_raw_zero_transparent", &p, 0x93u, expected, 0) == 0);

    /* BG raw one remains priority-bearing even though BGP maps it to shade
     * zero. OBP0 would map the behind object raw one to shade three. */
    memset(&p, 0, sizeof(p));
    start_guest(&p);
    emit_solid_tile(&p, 0x8000u, 1u);
    emit_solid_tile(&p, 0x8010u, 1u);
    const uint8_t behind_object[] = {16u, 16u, 1u, 0x80u};
    emit_bytes(&p, 0xFE00u, behind_object, sizeof(behind_object));
    emit_reg(&p, 0x47u, 0xE0u);
    emit_reg(&p, 0x48u, 0x0Cu);
    memset(expected, 0, sizeof(expected));
    REQUIRE(run_image("objects_raw_bg_priority", &p, 0x93u, expected, 0) == 0);

    /* A smaller-X behind winner hides the BG and does not reveal the
     * larger-X foreground runner-up. The foreground object is visible after
     * the winner's span ends. */
    memset(&p, 0, sizeof(p));
    start_guest(&p);
    emit_solid_tile(&p, 0x8000u, 1u);
    emit_solid_tile(&p, 0x8020u, 2u);
    emit_solid_tile(&p, 0x8030u, 3u);
    const uint8_t smaller_x_objects[] = {
        16u, 20u, 2u, 0u,
        16u, 16u, 3u, 0x80u
    };
    emit_bytes(&p, 0xFE00u, smaller_x_objects, sizeof(smaller_x_objects));
    emit_reg(&p, 0x47u, 0xE0u);
    emit_reg(&p, 0x48u, 0xE4u);
    memset(expected, 0, sizeof(expected));
    for (unsigned y = 0u; y < 8u; ++y)
        for (unsigned x = 16u; x < 20u; ++x)
            expected[y * WIDTH + x] = 2u;
    REQUIRE(run_image("objects_rank_before_behind", &p, 0x93u, expected, 0) == 0);

    /* Equal X is resolved by OAM order before the winner's behind flag. The
     * lower-ranked foreground object must not leak through. */
    memset(&p, 0, sizeof(p));
    start_guest(&p);
    emit_solid_tile(&p, 0x8000u, 1u);
    emit_solid_tile(&p, 0x8020u, 2u);
    emit_solid_tile(&p, 0x8030u, 3u);
    const uint8_t equal_x_objects[] = {
        16u, 16u, 3u, 0x80u,
        16u, 16u, 2u, 0u
    };
    emit_bytes(&p, 0xFE00u, equal_x_objects, sizeof(equal_x_objects));
    emit_reg(&p, 0x47u, 0xE0u);
    emit_reg(&p, 0x48u, 0xE4u);
    memset(expected, 0, sizeof(expected));
    REQUIRE(run_image("objects_equal_x_oam_tie", &p, 0x93u, expected, 0) == 0);

    /* A behind object is still visible over raw BG zero; the nonidentity BGP
     * independently makes that background shade one. */
    memset(&p, 0, sizeof(p));
    start_guest(&p);
    emit_solid_tile(&p, 0x8010u, 2u);
    emit_bytes(&p, 0xFE00u, behind_object, sizeof(behind_object));
    emit_reg(&p, 0x47u, 0x01u);
    emit_reg(&p, 0x48u, 0x20u);
    memset(expected, 1, sizeof(expected));
    for (unsigned y = 0u; y < 8u; ++y)
        for (unsigned x = 8u; x < 16u; ++x)
            expected[y * WIDTH + x] = 2u;
    REQUIRE(run_image("objects_behind_transparent_bg", &p, 0x93u, expected, 0) == 0);
    return 0;
}

static int ppu_object_composition_controls(void) {
    static const struct {
        const char *name;
        unsigned x;
        uint8_t expected;
        uint8_t mutant;
    } controls[] = {
        {"objects_raw_zero_opaque", 8u, 2u, 3u},
        {"objects_shade_based_priority", 8u, 0u, 3u},
        {"objects_wrong_x_rank", 12u, 0u, 2u},
        {"objects_lower_rank_leak", 8u, 0u, 2u}
    };
    uint8_t expected[PIXELS] = {0};
    uint8_t mutant[PIXELS] = {0};
    for (size_t i = 0u; i < sizeof(controls) / sizeof(controls[0]); ++i) {
        memset(expected, 0, sizeof(expected));
        memset(mutant, 0, sizeof(mutant));
        expected[controls[i].x] = controls[i].expected;
        mutant[controls[i].x] = controls[i].mutant;
        if (controls[i].expected == controls[i].mutant ||
            compare_image(controls[i].name, mutant, expected) == 0) {
            fprintf(stderr, "FAIL %s: causal composition mutation was accepted\n",
                    controls[i].name);
            return 1;
        }
    }
    return 0;
}

static int ppu_timing_fetch(void) {
    REQUIRE(stat_sample(3, 0x91, 60, 0, 0, 504, 0) == 0);
    REQUIRE(fetch_mode0_dot(0, 0xF1, 0, 7, NULL, 0, 256) == 0);
    REQUIRE(fetch_mode0_dot(3, 0xF1, 0, 0, NULL, 0, 266) == 0);

    const uint8_t object_x8[] = {16, 8, 0, 0};
    const uint8_t object_x14[] = {16, 14, 0, 0};
    const uint8_t objects_same_tile[] = {16, 8, 0, 0, 16, 12, 0, 0};
    /* These boundaries follow the preauthored progress rows: visible X0 has
     * seven BG wait dots; visible X6 has one. Mode 3 starts 80 dots after LCDC. */
    REQUIRE(fetch_mode0_dot(0, 0x93, 0, 0, object_x8, sizeof(object_x8), 261) == 0);
    REQUIRE(fetch_mode0_dot(0, 0x93, 0, 0, object_x14, sizeof(object_x14), 255) == 0);
    REQUIRE(fetch_mode0_dot(0, 0x93, 0, 0, objects_same_tile,
                            sizeof(objects_same_tile), 270) == 0);
    return 0;
}

static int ppu_timing_modes(void) {
    guest_program p = {0};
    start_guest(&p);
    gbb_instance *machine = load_guest(&p, 0x91);
    REQUIRE(machine != NULL);
    gbb_test_bus_event bus_events[256], ppu_events[1024];
    gbb_test_observer_set(machine, bus_events, 256);
    gbb_test_ppu_observer_set(machine, ppu_events,
                              sizeof(ppu_events) / sizeof(ppu_events[0]));
    gbb_run_result run = gbb_run(machine, 1100, NULL, 0);
    REQUIRE(run.reason == GBB_STOP_BUDGET);
    size_t bus_count = gbb_test_observer_count(machine);
    size_t ppu_count = gbb_test_ppu_observer_count(machine);
    REQUIRE(ppu_count < sizeof(ppu_events) / sizeof(ppu_events[0]));
    const gbb_test_bus_event *enable = find_bus_event(bus_events, bus_count, 0xFF40, 2, 0x91);
    REQUIRE(enable != NULL);
    const gbb_test_bus_event *mode3 = find_ppu_event(ppu_events, ppu_count, 4, 3,
                                                      enable->time_half_dots);
    const gbb_test_bus_event *mode0 = find_ppu_event(ppu_events, ppu_count, 4, 0,
                                                      enable->time_half_dots);
    const gbb_test_bus_event *next_mode2 = find_ppu_event(ppu_events, ppu_count, 4, 2,
                                                           enable->time_half_dots + 1u);
    REQUIRE(mode3 != NULL && mode0 != NULL && next_mode2 != NULL);
    REQUIRE(mode3->time_half_dots - enable->time_half_dots == 160u);
    REQUIRE(mode0->time_half_dots - enable->time_half_dots == 496u);
    REQUIRE(next_mode2->time_half_dots - enable->time_half_dots == 912u);
    const char *const mode_labels[] = {"mode3", "mode0", "next-mode2"};
    const gbb_test_bus_event *const mode_events[] = {mode3, mode0, next_mode2};
    emit_owned_boundary_record("mode-transitions", enable->time_half_dots,
                               mode_labels, mode_events, 3);
    gbb_destroy(machine);

    REQUIRE(stat_sample(0, 0x91, 59, 0, 0, 496, 0) == 0);
    REQUIRE(stat_sample(0, 0x91, 60, 0, 0, 504, 0) == 0);
    REQUIRE(stat_sample(0, 0x91, 61, 0, 0, 512, 0) == 0);
    REQUIRE(stat_sample(0, 0x91, 111, 0, 0, 912, 2) == 0);
    return 0;
}

static int ppu_shared_boundary(void) {
    static const struct {
        const char *name;
        uint8_t lcdc;
        int window_x;
        int object_left;
        uint64_t mode0_delta;
    } rows[] = {
        {"none", 0x91u, -1, -1, 336u},
        {"object-x0", 0x93u, -1, 0, 362u},
        {"object-x6", 0x93u, -1, 6, 350u},
        {"window-wx7", 0xF1u, 7, -1, 352u},
        {"window-object-before", 0xF3u, 10, 2, 374u},
        {"window-object-at", 0xF3u, 10, 3, 378u},
        {"window-object-after", 0xF3u, 10, 4, 376u},
    };
    for (size_t i = 0u; i < sizeof(rows) / sizeof(rows[0]); ++i)
        if (ppu_shared_boundary_case(rows[i].name, rows[i].lcdc,
                                     rows[i].window_x, rows[i].object_left,
                                     rows[i].mode0_delta) != 0) return 1;

    /* Guest STAT reads before and after shifted callbacks, including the
     * accepted same-timestamp mode-0 sample for the window boundary. */
    if (stat_sample_shifted(0x93u, -1, 0, 62u, 520u, 3u) != 0 ||
        stat_sample_shifted(0x93u, -1, 0, 63u, 528u, 0u) != 0 ||
        stat_sample_shifted(0xF1u, 7, -1, 61u, 512u, 0u) != 0 ||
        stat_sample_shifted(0xF1u, 7, -1, 62u, 520u, 0u) != 0 ||
        stat_sample_shifted(0xF3u, 10, 3, 64u, 536u, 3u) != 0 ||
        stat_sample_shifted(0xF3u, 10, 3, 65u, 544u, 0u) != 0) return 1;
    return 0;
}

static int ppu_timing_stat(void) {
    guest_program p = {0};
    start_guest(&p);
    emit_reg(&p, 0x41, 0x28);          /* Mode 0 and Mode 2 share one STAT line. */
    gbb_instance *machine = load_guest(&p, 0x91);
    REQUIRE(machine != NULL);
    gbb_test_bus_event bus_events[256], ppu_events[1024];
    gbb_test_observer_set(machine, bus_events, 256);
    gbb_test_ppu_observer_set(machine, ppu_events,
                              sizeof(ppu_events) / sizeof(ppu_events[0]));
    gbb_run_result run = gbb_run(machine, 1600, NULL, 0);
    REQUIRE(run.reason == GBB_STOP_BUDGET);
    size_t bus_count = gbb_test_observer_count(machine);
    size_t ppu_count = gbb_test_ppu_observer_count(machine);
    REQUIRE(ppu_count < sizeof(ppu_events) / sizeof(ppu_events[0]));
    const gbb_test_bus_event *enable = find_bus_event(bus_events, bus_count, 0xFF40, 2, 0x91);
    REQUIRE(enable != NULL);
    uint64_t irq_times[4] = {0};
    const gbb_test_bus_event *irq_events[4] = {NULL};
    size_t irq_count = 0;
    for (size_t i = 0; i < ppu_count; ++i) {
        if (ppu_events[i].access == 5 && irq_count < 4) {
            irq_times[irq_count++] = ppu_events[i].time_half_dots;
            irq_events[irq_count - 1u] = &ppu_events[i];
        }
    }
    REQUIRE(irq_count == 3);
    REQUIRE(irq_times[0] == enable->time_half_dots);
    REQUIRE(irq_times[1] - enable->time_half_dots == 496u);
    REQUIRE(irq_times[2] - enable->time_half_dots == 1408u);
    const char *const stat_mode_labels[] = {"mode2-enable", "mode0", "next-mode0"};
    emit_owned_boundary_record("stat-mode-interrupts", enable->time_half_dots,
                               stat_mode_labels, irq_events, 3);
    gbb_destroy(machine);

    memset(&p, 0, sizeof(p));
    start_guest(&p);
    emit_reg(&p, 0x41, 0x40);          /* LYC=1 is the sole enabled source. */
    emit_reg(&p, 0x45, 1);
    machine = load_guest(&p, 0x91);
    REQUIRE(machine != NULL);
    gbb_test_bus_event line_bus[256], line_ppu[1024];
    gbb_test_observer_set(machine, line_bus, 256);
    gbb_test_ppu_observer_set(machine, line_ppu,
                              sizeof(line_ppu) / sizeof(line_ppu[0]));
    run = gbb_run(machine, 1100, NULL, 0);
    REQUIRE(run.reason == GBB_STOP_BUDGET);
    bus_count = gbb_test_observer_count(machine);
    ppu_count = gbb_test_ppu_observer_count(machine);
    REQUIRE(ppu_count < sizeof(line_ppu) / sizeof(line_ppu[0]));
    enable = find_bus_event(line_bus, bus_count, 0xFF40, 2, 0x91);
    REQUIRE(enable != NULL);
    irq_count = 0;
    const gbb_test_bus_event *lyc_irq_event = NULL;
    for (size_t i = 0; i < ppu_count; ++i)
        if (line_ppu[i].access == 5) {
            REQUIRE(line_ppu[i].time_half_dots - enable->time_half_dots == 912u);
            lyc_irq_event = &line_ppu[i];
            ++irq_count;
        }
    REQUIRE(irq_count == 1);
    const char *const lyc_labels[] = {"lyc-equals-one"};
    const gbb_test_bus_event *const lyc_events[] = {lyc_irq_event};
    emit_owned_boundary_record("stat-lyc-interrupt", enable->time_half_dots,
                               lyc_labels, lyc_events, 1);
    gbb_destroy(machine);
    return 0;
}

static int ppu_timing_lcd(void) {
    guest_program p = {0}, tail = {0};
    start_guest(&p);
    emit_reg(&p, 0x41, 0xFF);          /* only STAT interrupt-enable bits are writable */
    emit_reg(&p, 0x42, 0x12);
    emit_reg(&p, 0x43, 0x34);
    emit_reg(&p, 0x44, 0x55);          /* LY writes are ignored. */
    emit_reg(&p, 0x45, 0);
    emit_reg(&p, 0x47, 0xAB);
    emit_reg(&p, 0x48, 0xCD);
    emit_reg(&p, 0x49, 0xEF);
    emit_reg(&p, 0x4A, 1);
    emit_reg(&p, 0x4B, 7);
    emit_read_to_wram(&tail, 0x41, 0xC000);
    emit_read_to_wram(&tail, 0x40, 0xC001);
    emit_read_to_wram(&tail, 0x42, 0xC002);
    emit_read_to_wram(&tail, 0x43, 0xC003);
    emit_read_to_wram(&tail, 0x44, 0xC004);
    emit_read_to_wram(&tail, 0x45, 0xC005);
    emit_read_to_wram(&tail, 0x47, 0xC006);
    emit_read_to_wram(&tail, 0x48, 0xC007);
    emit_read_to_wram(&tail, 0x49, 0xC008);
    emit_read_to_wram(&tail, 0x4A, 0xC009);
    emit_read_to_wram(&tail, 0x4B, 0xC00A);
    emit_reg(&tail, 0x40, 0);
    emit_read_to_wram(&tail, 0x44, 0xC00B);
    emit_read_to_wram(&tail, 0x41, 0xC00C);
    emit_read_to_wram(&tail, 0x40, 0xC00D);
    emit_reg(&tail, 0x40, 0x91);
    emit_read_to_wram(&tail, 0x44, 0xC00E);
    emit_read_to_wram(&tail, 0x41, 0xC00F);
    gbb_instance *machine = load_guest_with_tail(&p, 0x91, tail.bytes, tail.size);
    REQUIRE(machine != NULL);
    gbb_run_result run = gbb_run(machine, 5000, NULL, 0);
    REQUIRE(run.reason == GBB_STOP_BUDGET);
    REQUIRE(gbb_peek_ram(machine, 0xC000) == 0xFE);
    REQUIRE(gbb_peek_ram(machine, 0xC001) == 0x91);
    REQUIRE(gbb_peek_ram(machine, 0xC002) == 0x12);
    REQUIRE(gbb_peek_ram(machine, 0xC003) == 0x34);
    REQUIRE(gbb_peek_ram(machine, 0xC004) == 0);
    REQUIRE(gbb_peek_ram(machine, 0xC005) == 0);
    REQUIRE(gbb_peek_ram(machine, 0xC006) == 0xAB);
    REQUIRE(gbb_peek_ram(machine, 0xC007) == 0xCD);
    REQUIRE(gbb_peek_ram(machine, 0xC008) == 0xEF);
    REQUIRE(gbb_peek_ram(machine, 0xC009) == 1);
    REQUIRE(gbb_peek_ram(machine, 0xC00A) == 7);
    REQUIRE(gbb_peek_ram(machine, 0xC00B) == 0);
    REQUIRE(gbb_peek_ram(machine, 0xC00C) == 0xFC);
    REQUIRE(gbb_peek_ram(machine, 0xC00D) == 0);
    REQUIRE(gbb_peek_ram(machine, 0xC00E) == 0);
    REQUIRE(gbb_peek_ram(machine, 0xC00F) == 0xFE);
    gbb_destroy(machine);
    return 0;
}

static int ppu_timing_partition(void) {
    guest_program p = {0};
    start_guest(&p);
    emit_reg(&p, 0x41, 0x20);
    const uint8_t halt[] = {0x76};
    gbb_instance *whole = load_guest_with_tail(&p, 0x91, halt, sizeof(halt));
    gbb_instance *parts = load_guest_with_tail(&p, 0x91, halt, sizeof(halt));
    REQUIRE(whole != NULL && parts != NULL);
    gbb_test_bus_event whole_bus[128], parts_bus[128];
    gbb_test_bus_event whole_ppu[2048], parts_ppu[2048];
    gbb_test_observer_set(whole, whole_bus, 128);
    gbb_test_observer_set(parts, parts_bus, 128);
    gbb_test_ppu_observer_set(whole, whole_ppu,
                              sizeof(whole_ppu) / sizeof(whole_ppu[0]));
    gbb_test_ppu_observer_set(parts, parts_ppu,
                              sizeof(parts_ppu) / sizeof(parts_ppu[0]));
    gbb_run_result run = gbb_run(whole, 2000, NULL, 0);
    REQUIRE(run.reason == GBB_STOP_HALTED_IDLE);
    gbb_run_result setup_parts = gbb_run(parts, 2000, NULL, 0);
    REQUIRE(setup_parts.reason == GBB_STOP_HALTED_IDLE &&
            setup_parts.consumed_half_dots == run.consumed_half_dots);
    run = gbb_run(whole, 145000, NULL, 0);
    REQUIRE(run.reason == GBB_STOP_HALTED_IDLE && run.consumed_half_dots == 145000u);
    static const uint64_t partitions[] = {8, 16, 80, 912, 456, 1312, 10000, 12000,
                                          30000, 50000, 40216};
    uint64_t total = 0;
    for (size_t i = 0; i < sizeof(partitions) / sizeof(partitions[0]); ++i) {
        run = gbb_run(parts, partitions[i], NULL, 0);
        REQUIRE(run.reason == GBB_STOP_HALTED_IDLE &&
                run.consumed_half_dots == partitions[i]);
        total += run.consumed_half_dots;
    }
    REQUIRE(total == 145000u);
    size_t whole_bus_count = gbb_test_observer_count(whole);
    size_t parts_bus_count = gbb_test_observer_count(parts);
    size_t whole_ppu_count = gbb_test_ppu_observer_count(whole);
    size_t parts_ppu_count = gbb_test_ppu_observer_count(parts);
    REQUIRE(whole_ppu_count < sizeof(whole_ppu) / sizeof(whole_ppu[0]));
    REQUIRE(parts_ppu_count < sizeof(parts_ppu) / sizeof(parts_ppu[0]));
    REQUIRE(whole_bus_count == parts_bus_count);
    REQUIRE(memcmp(whole_bus, parts_bus, whole_bus_count * sizeof(*whole_bus)) == 0);
    REQUIRE(whole_ppu_count == parts_ppu_count);
    REQUIRE(memcmp(whole_ppu, parts_ppu, whole_ppu_count * sizeof(*whole_ppu)) == 0);
    const gbb_test_bus_event *enable = find_bus_event(whole_bus, whole_bus_count,
                                                       0xFF40, 2, 0x91);
    REQUIRE(enable != NULL);
    const gbb_test_bus_event *vblank = find_ppu_event(whole_ppu, whole_ppu_count,
                                                       7, -1,
                                                       enable->time_half_dots);
    const gbb_test_bus_event *ly_wrap = find_ppu_event(whole_ppu, whole_ppu_count,
                                                        6, 0,
                                                        enable->time_half_dots + 1u);
    REQUIRE(vblank != NULL && ly_wrap != NULL);
    REQUIRE((vblank->value & 1u) != 0);
    REQUIRE(vblank->time_half_dots - enable->time_half_dots == 144u * 912u);
    REQUIRE(ly_wrap->time_half_dots - enable->time_half_dots == 154u * 912u);
    const char *const line_labels[] = {"vblank", "ly-wrap"};
    const gbb_test_bus_event *const line_events[] = {vblank, ly_wrap};
    emit_owned_boundary_record("ly-vblank-wrap", enable->time_half_dots,
                               line_labels, line_events, 2);
    uint8_t whole_frame[PIXELS], parts_frame[PIXELS];
    gbb_frame_info whole_info = {0}, parts_info = {0};
    REQUIRE(gbb_copy_frame(whole, whole_frame, PIXELS, WIDTH, &whole_info) == GBB_OK);
    REQUIRE(gbb_copy_frame(parts, parts_frame, PIXELS, WIDTH, &parts_info) == GBB_OK);
    REQUIRE(whole_info.generation == parts_info.generation);
    REQUIRE(whole_info.completion_half_dots == parts_info.completion_half_dots);
    REQUIRE(whole_info.completion_half_dots == vblank->time_half_dots);
    REQUIRE(memcmp(whole_frame, parts_frame, sizeof(whole_frame)) == 0);
    /* A budget too small for the next instruction must leave device time untouched. */
    guest_program live = {0};
    start_guest(&live);
    gbb_instance *short_budget = load_guest(&live, 0x91);
    REQUIRE(short_budget != NULL);
    gbb_test_bus_event short_ppu[64];
    gbb_test_ppu_observer_set(short_budget, short_ppu, 64);
    run = gbb_run(short_budget, 1, NULL, 0);
    REQUIRE(run.reason == GBB_STOP_BUDGET && run.consumed_half_dots == 0);
    REQUIRE(gbb_test_ppu_observer_count(short_budget) == 0);
    gbb_destroy(short_budget);

    /* VBlank is visible through IF, and the guest-visible LY register wraps after line 153. */
    memset(&p, 0, sizeof(p));
    start_guest(&p);
    const uint8_t poll_if[] = {0xF0, 0x0F, 0xEA, 0x10, 0xC0, 0x18, 0xF9};
    gbb_instance *interrupt_guest = load_guest_with_tail(&p, 0x91, poll_if,
                                                          sizeof(poll_if));
    REQUIRE(interrupt_guest != NULL);
    run = gbb_run(interrupt_guest, 132000, NULL, 0);
    REQUIRE(run.reason == GBB_STOP_BUDGET);
    REQUIRE((gbb_peek_ram(interrupt_guest, 0xC010) & 1u) != 0);
    gbb_destroy(interrupt_guest);

    memset(&p, 0, sizeof(p));
    start_guest(&p);
    const uint8_t poll_ly[] = {0xF0, 0x44, 0xEA, 0x11, 0xC0, 0x18, 0xF9};
    gbb_instance *ly_guest = load_guest_with_tail(&p, 0x91, poll_ly,
                                                   sizeof(poll_ly));
    REQUIRE(ly_guest != NULL);
    run = gbb_run(ly_guest, 141000, NULL, 0);
    REQUIRE(run.reason == GBB_STOP_BUDGET);
    REQUIRE(gbb_peek_ram(ly_guest, 0xC011) == 0);
    gbb_destroy(ly_guest);
    gbb_destroy(whole);
    gbb_destroy(parts);
    return 0;
}

static int ppu_stall_cadence(void) {
    guest_program p = {0};
    emit_ppu_boundary_fixture(&p, 0x40u, 7, -1);
    emit_reg(&p, 0x45u, 1u);
    gbb_instance *machine = load_guest(&p, 0xF1u);
    if (machine == NULL) {
        fprintf(stderr, "FAIL ppu_stall_cadence: guest setup\n");
        return 1;
    }
    static gbb_test_bus_event ppu_events[131072];
    static gbb_test_bus_event bus_events[32768];
    gbb_test_ppu_observer_set(machine, ppu_events,
                              sizeof(ppu_events) / sizeof(ppu_events[0]));
    gbb_test_observer_set(machine, bus_events,
                          sizeof(bus_events) / sizeof(bus_events[0]));
    if (!run_until_lcdc_write(machine, bus_events, 0xF1u)) {
        fprintf(stderr, "FAIL ppu_stall_cadence: LCDC enable\n");
        gbb_destroy(machine);
        return 1;
    }
    const gbb_run_result run = gbb_run(machine, 140500u, NULL, 0u);
    const size_t ppu_count = gbb_test_ppu_observer_count(machine);
    const size_t bus_count = gbb_test_observer_count(machine);
    if (run.reason != GBB_STOP_BUDGET ||
        ppu_count >= sizeof(ppu_events) / sizeof(ppu_events[0]) ||
        bus_count >= sizeof(bus_events) / sizeof(bus_events[0])) {
        fprintf(stderr, "FAIL ppu_stall_cadence: bounded run/observer\n");
        gbb_destroy(machine);
        return 1;
    }
    const gbb_test_bus_event *enable = find_bus_event(
        bus_events, bus_count, 0xFF40u, 2u, 0xF1u);
    if (enable == NULL) {
        fprintf(stderr, "FAIL ppu_stall_cadence: missing LCDC enable\n");
        gbb_destroy(machine);
        return 1;
    }
    const gbb_test_bus_event *line1 = find_ppu_event(
        ppu_events, ppu_count, 6u, 1, enable->time_half_dots + 1u);
    const gbb_test_bus_event *lyc_irq = NULL;
    size_t irq_count = 0u;
    for (size_t i = 0u; i < ppu_count; ++i) {
        if (ppu_events[i].access == 5u) {
            lyc_irq = &ppu_events[i];
            ++irq_count;
        }
    }
    const uint64_t line143_mode0_time = enable->time_half_dots +
        UINT64_C(143) * 912u + 160u + 352u;
    const gbb_test_bus_event *line143_mode0 = find_ppu_event(
        ppu_events, ppu_count, 4u, 0, line143_mode0_time);
    const gbb_test_bus_event *vblank = find_ppu_event(
        ppu_events, ppu_count, 7u, -1, enable->time_half_dots + 1u);
    const gbb_test_bus_event *ly_wrap = find_ppu_event(
        ppu_events, ppu_count, 6u, 0, enable->time_half_dots + 1u);
    if (line1 == NULL || line1->time_half_dots - enable->time_half_dots != 912u ||
        irq_count != 1u || lyc_irq == NULL ||
        lyc_irq->time_half_dots - enable->time_half_dots != 912u ||
        line143_mode0 == NULL || line143_mode0->time_half_dots != line143_mode0_time ||
        vblank == NULL || vblank->time_half_dots - enable->time_half_dots != 144u * 912u ||
        ly_wrap == NULL || ly_wrap->time_half_dots - enable->time_half_dots != 154u * 912u) {
        fprintf(stderr, "FAIL ppu_stall_cadence: LY/LYC or fixed line cadence\n");
        gbb_destroy(machine);
        return 1;
    }
    static const char *const cadence_labels[] = {
        "line1", "lyc-irq", "line143-mode0", "vblank", "ly-wrap"
    };
    const gbb_test_bus_event *const cadence_events[] = {
        line1, lyc_irq, line143_mode0, vblank, ly_wrap
    };
    emit_owned_boundary_record("shifted-stall-cadence", enable->time_half_dots,
                               cadence_labels, cadence_events,
                               sizeof(cadence_events) / sizeof(cadence_events[0]));
    gbb_destroy(machine);
    return 0;
}

static int frame_copy_failures(void) {
    guest_program p = {0};
    start_guest(&p);
    gbb_instance *machine = load_guest(&p, 0x91);
    gbb_instance *control = load_guest(&p, 0x91);
    REQUIRE(machine != NULL && control != NULL);

    uint8_t pixels[PIXELS];
    uint8_t pixels_before[sizeof(pixels)];
    memset(pixels, 0xA5, sizeof(pixels));
    memcpy(pixels_before, pixels, sizeof(pixels));
    gbb_frame_info info;
    gbb_frame_info info_before;
    memset(&info, 0x5A, sizeof(info));
    memcpy(&info_before, &info, sizeof(info));

    REQUIRE(gbb_copy_frame(NULL, pixels, sizeof(pixels), WIDTH, &info) == GBB_INVALID_ARGUMENT);
    REQUIRE(gbb_copy_frame(machine, NULL, sizeof(pixels), WIDTH, &info) == GBB_INVALID_ARGUMENT);
    REQUIRE(gbb_copy_frame(machine, pixels, sizeof(pixels), WIDTH, NULL) == GBB_INVALID_ARGUMENT);
    REQUIRE(gbb_copy_frame(machine, pixels, sizeof(pixels), WIDTH - 1u, &info) == GBB_INVALID_ARGUMENT);
    REQUIRE(gbb_copy_frame(machine, pixels, sizeof(pixels) - 1u, WIDTH, &info) == GBB_INVALID_ARGUMENT);
    REQUIRE(gbb_copy_frame(machine, pixels, SIZE_MAX, SIZE_MAX, &info) == GBB_INVALID_ARGUMENT);
    REQUIRE(gbb_copy_frame(machine, pixels, sizeof(pixels), WIDTH, &info) == GBB_FRAME_NOT_READY);
    REQUIRE(memcmp(pixels, pixels_before, sizeof(pixels)) == 0);
    REQUIRE(memcmp(&info, &info_before, sizeof(info)) == 0);

    gbb_run_result subject_run = gbb_run(machine, UINT64_C(145000), NULL, 0);
    gbb_run_result control_run = gbb_run(control, UINT64_C(145000), NULL, 0);
    REQUIRE(subject_run.reason == GBB_STOP_BUDGET && control_run.reason == GBB_STOP_BUDGET);
    REQUIRE(subject_run.consumed_half_dots == control_run.consumed_half_dots);

    union {
        max_align_t alignment;
        gbb_frame_info info;
        uint8_t pixels[PIXELS];
    } overlap;
    memset(&overlap, 0x3C, sizeof(overlap));
    gbb_frame_info *overlap_info = &overlap.info;
    uint8_t overlap_before[sizeof(overlap)];
    memcpy(overlap_before, &overlap, sizeof(overlap));
    REQUIRE(gbb_copy_frame(machine, overlap.pixels, sizeof(overlap.pixels), WIDTH,
                           overlap_info) == GBB_INVALID_ARGUMENT);
    REQUIRE(memcmp(&overlap, overlap_before, sizeof(overlap)) == 0);

    uint8_t actual[PIXELS], expected[PIXELS];
    gbb_frame_info actual_info = {0}, expected_info = {0};
    REQUIRE(gbb_copy_frame(machine, actual, sizeof(actual), WIDTH, &actual_info) == GBB_OK);
    REQUIRE(gbb_copy_frame(control, expected, sizeof(expected), WIDTH, &expected_info) == GBB_OK);
    REQUIRE(memcmp(actual, expected, sizeof(actual)) == 0);
    REQUIRE(actual_info.width == expected_info.width && actual_info.height == expected_info.height);
    REQUIRE(actual_info.generation == expected_info.generation);
    REQUIRE(actual_info.completion_half_dots == expected_info.completion_half_dots);
    gbb_destroy(machine);
    gbb_destroy(control);
    return 0;
}

static int frame_generation_lifecycle(void) {
    guest_program p = {0};
    start_guest(&p);
    gbb_instance *machine = load_guest(&p, 0x91);
    REQUIRE(machine != NULL);

    enum { PAD = 3u, PITCH = WIDTH + PAD,
           REQUIRED = (HEIGHT - 1u) * PITCH + WIDTH };
    uint8_t guarded[REQUIRED + PAD + 2u];
    memset(guarded, 0xA5, sizeof(guarded));
    uint8_t guarded_before[sizeof(guarded)];
    memcpy(guarded_before, guarded, sizeof(guarded));
    gbb_frame_info info;
    gbb_frame_info info_before;
    memset(&info, 0x5A, sizeof(info));
    memcpy(&info_before, &info, sizeof(info));
    REQUIRE(gbb_copy_frame(machine, guarded + 1u, REQUIRED, PITCH, &info) == GBB_FRAME_NOT_READY);
    REQUIRE(memcmp(guarded, guarded_before, sizeof(guarded)) == 0);
    REQUIRE(memcmp(&info, &info_before, sizeof(info)) == 0);

    gbb_run_result run = gbb_run(machine, UINT64_C(145000), NULL, 0);
    REQUIRE(run.reason == GBB_STOP_BUDGET);
    REQUIRE(gbb_copy_frame(machine, guarded + 1u, REQUIRED, PITCH, &info) == GBB_OK);
    REQUIRE(info.width == WIDTH && info.height == HEIGHT && info.generation > 0);
    REQUIRE(guarded[0] == 0xA5 && guarded[sizeof(guarded) - 1u] == 0xA5);
    for (size_t y = 0; y < HEIGHT; ++y) {
        for (size_t x = 0; x < WIDTH; ++x)
            REQUIRE(guarded[1u + y * PITCH + x] <= 3u);
        for (size_t x = WIDTH; x < PITCH; ++x)
            REQUIRE(guarded[1u + y * PITCH + x] == 0xA5);
    }

    uint8_t repeated[PIXELS];
    gbb_frame_info repeated_info = {0};
    REQUIRE(gbb_copy_frame(machine, repeated, sizeof(repeated), WIDTH, &repeated_info) == GBB_OK);
    REQUIRE(repeated_info.generation == info.generation);
    REQUIRE(repeated_info.completion_half_dots == info.completion_half_dots);
    for (size_t y = 0; y < HEIGHT; ++y)
        REQUIRE(memcmp(guarded + 1u + y * PITCH, repeated + y * WIDTH, WIDTH) == 0);

    run = gbb_run(machine, 912, NULL, 0);
    REQUIRE(run.reason == GBB_STOP_BUDGET && run.consumed_half_dots == 912);
    gbb_frame_info partial_info = {0};
    REQUIRE(gbb_copy_frame(machine, repeated, sizeof(repeated), WIDTH, &partial_info) == GBB_OK);
    REQUIRE(partial_info.generation == info.generation);
    REQUIRE(partial_info.completion_half_dots == info.completion_half_dots);
    for (size_t y = 0; y < HEIGHT; ++y)
        REQUIRE(memcmp(guarded + 1u + y * PITCH, repeated + y * WIDTH, WIDTH) == 0);

    REQUIRE(gbb_reset(machine) == GBB_OK);
    memset(repeated, 0xB6, sizeof(repeated));
    uint8_t repeated_before[sizeof(repeated)];
    memcpy(repeated_before, repeated, sizeof(repeated));
    memset(&partial_info, 0xC7, sizeof(partial_info));
    gbb_frame_info reset_info_before;
    memcpy(&reset_info_before, &partial_info, sizeof(partial_info));
    REQUIRE(gbb_copy_frame(machine, repeated, sizeof(repeated), WIDTH, &partial_info) == GBB_FRAME_NOT_READY);
    REQUIRE(memcmp(repeated, repeated_before, sizeof(repeated)) == 0);
    REQUIRE(memcmp(&partial_info, &reset_info_before, sizeof(partial_info)) == 0);
    gbb_destroy(machine);
    return 0;
}

static int owned_pixel_controls(void) {
    if (frame_composition_bg() != 0) return 1;
    if (frame_composition_window() != 0) return 1;
    if (frame_composition_sprites() != 0) return 1;
    if (frame_composition_priority() != 0) return 1;
    if (ppu_object_composition() != 0) return 1;
    if (ppu_object_composition_controls() != 0) return 1;
    if (ppu_object_palette() != 0) return 1;
    if (ppu_object_palette_controls() != 0) return 1;
    if (ppu_object_tracer() != 0) return 1;
    return ppu_object_latch_controls();
}

static int owned_boundary_controls(void) {
    if (ppu_timing_modes() != 0) return 1;
    if (ppu_shared_boundary() != 0) return 1;
    if (ppu_stall_cadence() != 0) return 1;
    if (ppu_timing_stat() != 0) return 1;
    if (ppu_timing_lcd() != 0) return 1;
    if (ppu_timing_fetch() != 0) return 1;
    if (ppu_timing_partition() != 0) return 1;
    return ppu_object_tracer();
}

static int ppu_object_tracer(void) {
    static const uint8_t expected_row[8] = {1u, 2u, 3u, 1u, 2u, 2u, 1u, 0u};
    static const struct {
        uint8_t access;
        uint16_t address;
        uint8_t value;
        uint64_t delta_half_dots;
    } expected_events[] = {
        {GBB_TEST_PPU_OBJECT_WAIT, 0xFE00u, 0u, 32u},
        {GBB_TEST_PPU_OBJECT_LOW_ADDRESS, 0x8010u, 0u, 48u},
        {GBB_TEST_PPU_OBJECT_LOW_DATA, 0x8010u, 0xB2u, 50u},
        {GBB_TEST_PPU_OBJECT_HIGH_ADDRESS, 0x8011u, 0u, 52u},
        {GBB_TEST_PPU_OBJECT_HIGH_DATA, 0x8011u, 0x6Cu, 54u},
        {GBB_TEST_PPU_OBJECT_MERGE, 8u, 1u, 56u}
    };
    guest_program p = {0};
    uint8_t background_tile[16] = {0};
    uint8_t object_tile[16] = {0};
    const uint8_t map_tile = 0u;
    const uint8_t object_oam[4] = {0x10u, 0x10u, 0x01u, 0x00u};
    object_tile[0] = 0xB2u;
    object_tile[1] = 0x6Cu;
    start_guest(&p);
    emit_bytes(&p, 0x8000u, background_tile, sizeof(background_tile));
    emit_bytes(&p, 0x8010u, object_tile, sizeof(object_tile));
    emit_bytes(&p, 0x9800u, &map_tile, 1u);
    emit_bytes(&p, 0xFE00u, object_oam, sizeof(object_oam));
    emit_reg(&p, 0x47u, 0xE4u);
    emit_reg(&p, 0x48u, 0xE4u);
    emit_reg(&p, 0x43u, 0u);
    emit_reg(&p, 0x42u, 0u);

    gbb_instance *machine = load_guest(&p, 0x93u);
    REQUIRE(machine != NULL);
    gbb_test_bus_event events[2048], bus_events[4096];
    gbb_test_ppu_observer_set(machine, events, 2048u);
    gbb_test_observer_set(machine, bus_events, 4096u);
    REQUIRE(run_until_lcdc_write(machine, bus_events, 0x93u));
    uint8_t actual[PIXELS];
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    const size_t event_count = gbb_test_ppu_observer_count(machine);
    REQUIRE(event_count < sizeof(events) / sizeof(events[0]));
    const gbb_test_bus_event *mode3 = find_ppu_event(events, event_count, 4u, 3, 0u);
    REQUIRE(mode3 != NULL);
    for (unsigned x = 0u; x < WIDTH; ++x) {
        const uint8_t expected = x >= 8u && x < 16u ? expected_row[x - 8u] : 0u;
        if (actual[x] != expected) {
            fprintf(stderr, "ppu_object_tracer pixel x=%u got=%u expected=%u\n",
                    x, (unsigned)actual[x], (unsigned)expected);
            gbb_destroy(machine);
            return 1;
        }
    }
    for (size_t i = 0u; i < sizeof(expected_events) / sizeof(expected_events[0]); ++i) {
        const gbb_test_bus_event *event = fetch_event_nth(
            events, event_count, expected_events[i].access, 0u);
        if (event == NULL) {
            fprintf(stderr, "ppu_object_tracer missing named object event access=%u\n",
                    (unsigned)expected_events[i].access);
            gbb_destroy(machine);
            return 1;
        }
        if (event->address != expected_events[i].address ||
            event->value != expected_events[i].value ||
            event->time_half_dots != mode3->time_half_dots +
                expected_events[i].delta_half_dots) {
            fprintf(stderr,
                    "ppu_object_tracer event=%u address=%04x value=%u delta=%llu\n",
                    (unsigned)event->access, event->address, (unsigned)event->value,
                    (unsigned long long)(event->time_half_dots - mode3->time_half_dots));
            gbb_destroy(machine);
            return 1;
        }
    }
    const gbb_test_bus_event *output_first = fetch_event_nth(
        events, event_count, GBB_TEST_PPU_FETCH_OUTPUT, 0u);
    const gbb_test_bus_event *output_eight = fetch_event_nth(
        events, event_count, GBB_TEST_PPU_FETCH_OUTPUT, 8u);
    const gbb_test_bus_event *output_last = fetch_event_nth(
        events, event_count, GBB_TEST_PPU_FETCH_OUTPUT, 159u);
    const gbb_test_bus_event *mode0 = find_ppu_event(
        events, event_count, 4u, 0, mode3->time_half_dots);
    REQUIRE(output_first != NULL && output_first->address == 0u &&
            output_first->time_half_dots == mode3->time_half_dots + 16u);
    REQUIRE(output_eight != NULL && output_eight->address == 8u &&
            output_eight->time_half_dots == mode3->time_half_dots + 58u);
    REQUIRE(output_last != NULL && output_last->address == 159u &&
            output_last->time_half_dots == mode3->time_half_dots + 360u);
    REQUIRE(mode0 != NULL && mode0->time_half_dots == mode3->time_half_dots + 362u);
    if (owned_pixel_observation_mode)
        emit_owned_pixel_record("objects_one_fetched_raw_row", actual);
    if (owned_boundary_observation_mode) {
        static const char *const labels[] = {
            "mode3-origin", "object-wait", "low-address", "low-data",
            "high-address", "high-data", "merge", "output-first",
            "output-object-first", "output-last", "mode0-boundary"
        };
        const gbb_test_bus_event *owned_events[] = {
            mode3,
            fetch_event_nth(events, event_count, GBB_TEST_PPU_OBJECT_WAIT, 0u),
            fetch_event_nth(events, event_count, GBB_TEST_PPU_OBJECT_LOW_ADDRESS, 0u),
            fetch_event_nth(events, event_count, GBB_TEST_PPU_OBJECT_LOW_DATA, 0u),
            fetch_event_nth(events, event_count, GBB_TEST_PPU_OBJECT_HIGH_ADDRESS, 0u),
            fetch_event_nth(events, event_count, GBB_TEST_PPU_OBJECT_HIGH_DATA, 0u),
            fetch_event_nth(events, event_count, GBB_TEST_PPU_OBJECT_MERGE, 0u),
            output_first, output_eight, output_last, mode0
        };
        for (size_t i = 0u; i < sizeof(owned_events) / sizeof(owned_events[0]); ++i)
            REQUIRE(owned_events[i] != NULL);
        emit_owned_boundary_record("object-fetch-events", mode3->time_half_dots,
                                   labels, owned_events,
                                   sizeof(owned_events) / sizeof(owned_events[0]));
    }
    gbb_destroy(machine);
    return 0;
}

static size_t ppu_event_access_count(const gbb_test_bus_event *events,
                                    size_t count, uint8_t access) {
    size_t matches = 0u;
    for (size_t i = 0u; i < count; ++i)
        if (events[i].access == access) ++matches;
    return matches;
}

static size_t ppu_fetch_stage_event_count(const gbb_test_bus_event *events,
                                          size_t count, uint64_t after,
                                          uint64_t before) {
    size_t matches = 0u;
    for (size_t i = 0u; i < count; ++i)
        if (events[i].time_half_dots > after &&
            events[i].time_half_dots < before &&
            events[i].access >= GBB_TEST_PPU_FETCH_MAP_ADDRESS &&
            events[i].access <= GBB_TEST_PPU_FETCH_PUSH) ++matches;
    return matches;
}

static int run_object_progress_sequence(const char *label, uint8_t scx,
                                        uint8_t lcdc,
                                        const uint8_t *stored_x,
                                        const uint8_t *object_indices,
                                        const uint8_t *visible_x,
                                        const uint8_t *stages,
                                        const uint8_t *waits,
                                        size_t object_count,
                                        size_t expected_fetch_count,
                                        uint64_t expected_mode0_delta) {
    guest_program p = {0};
    uint8_t background_tile[16] = {0};
    uint8_t object_tile[16] = {0};
    uint8_t object_oam[10u * 4u] = {0};
    const uint8_t map_tile = 0u;
    object_tile[0] = 0xFFu;
    if (object_count > 10u) return 1;
    for (size_t i = 0u; i < object_count; ++i) {
        object_oam[i * 4u] = 0x10u;
        object_oam[i * 4u + 1u] = stored_x[i];
        object_oam[i * 4u + 2u] = 0x01u;
    }
    start_guest(&p);
    emit_bytes(&p, 0x8000u, background_tile, sizeof(background_tile));
    emit_bytes(&p, 0x8010u, object_tile, sizeof(object_tile));
    emit_bytes(&p, 0x9800u, &map_tile, 1u);
    if (object_count != 0u)
        emit_bytes(&p, 0xFE00u, object_oam, object_count * 4u);
    emit_reg(&p, 0x47u, 0xE4u);
    emit_reg(&p, 0x48u, 0xE4u);
    emit_reg(&p, 0x43u, scx);

    gbb_instance *machine = load_guest(&p, lcdc);
    if (machine == NULL) {
        fprintf(stderr, "FAIL ppu_object_progress %s: guest load\n", label);
        return 1;
    }
    gbb_test_bus_event events[16384], bus_events[4096];
    gbb_test_ppu_observer_set(machine, events, 16384u);
    gbb_test_observer_set(machine, bus_events, 4096u);
    if (!run_until_lcdc_write(machine, bus_events, lcdc)) {
        fprintf(stderr, "FAIL ppu_object_progress %s: LCDC write\n", label);
        gbb_destroy(machine);
        return 1;
    }
    const gbb_run_result run = gbb_run(machine, 4000u, NULL, 0u);
    if (run.reason != GBB_STOP_BUDGET) {
        fprintf(stderr, "FAIL ppu_object_progress %s: guest stopped reason=%d\n",
                label, (int)run.reason);
        gbb_destroy(machine);
        return 1;
    }
    const size_t event_count = gbb_test_ppu_observer_count(machine);
    if (event_count >= sizeof(events) / sizeof(events[0])) {
        fprintf(stderr, "FAIL ppu_object_progress %s: observer capacity\n", label);
        gbb_destroy(machine);
        return 1;
    }
    const gbb_test_bus_event *mode3 = find_ppu_event(events, event_count, 4u, 3u, 0u);
    const gbb_test_bus_event *mode0 = mode3 == NULL ? NULL : find_ppu_event(
        events, event_count, 4u, 0u, mode3->time_half_dots);
    if (mode3 == NULL || mode0 == NULL || mode0->time_half_dots !=
        mode3->time_half_dots + expected_mode0_delta) {
        fprintf(stderr,
                "FAIL ppu_object_progress %s: mode0 delta=%llu expected=%llu objects=%zu output=%zu\n",
                label,
                mode3 == NULL || mode0 == NULL ? UINT64_MAX :
                    (unsigned long long)(mode0->time_half_dots - mode3->time_half_dots),
                (unsigned long long)expected_mode0_delta,
                ppu_event_access_count(events, event_count, GBB_TEST_PPU_OBJECT_WAIT),
                ppu_event_access_count(events, event_count, GBB_TEST_PPU_FETCH_OUTPUT));
        for (size_t object = 0u; object < expected_fetch_count; ++object) {
            const gbb_test_bus_event *wait_event = fetch_event_nth(
                events, event_count, GBB_TEST_PPU_OBJECT_WAIT, object);
            const gbb_test_bus_event *low_event = fetch_event_nth(
                events, event_count, GBB_TEST_PPU_OBJECT_LOW_ADDRESS, object);
            if (wait_event != NULL && low_event != NULL)
                fprintf(stderr, "  object %zu selection=%llu low=%llu wait=%llu dots\n",
                        object,
                        (unsigned long long)wait_event->time_half_dots,
                        (unsigned long long)low_event->time_half_dots,
                        (unsigned long long)((low_event->time_half_dots -
                                              wait_event->time_half_dots) / 2u - 1u));
        }
        gbb_destroy(machine);
        return 1;
    }

    size_t output_count = 0u;
    for (size_t i = 0u; i < event_count; ++i) {
        if (events[i].access != GBB_TEST_PPU_FETCH_OUTPUT) continue;
        if (events[i].address != output_count || output_count >= WIDTH) {
            fprintf(stderr,
                    "FAIL ppu_object_progress %s: output x=%u at ordinal=%zu\n",
                    label, (unsigned)events[i].address, output_count);
            gbb_destroy(machine);
            return 1;
        }
        ++output_count;
    }
    if (output_count != WIDTH) {
        fprintf(stderr,
                "FAIL ppu_object_progress %s: output count=%zu expected=%u\n",
                label, output_count, WIDTH);
        gbb_destroy(machine);
        return 1;
    }

    size_t cumulative_stall_dots = 0u;
    uint64_t last_merge_time = 0u;
    if (ppu_event_access_count(events, event_count, GBB_TEST_PPU_OBJECT_WAIT) !=
            expected_fetch_count ||
        ppu_event_access_count(events, event_count, GBB_TEST_PPU_OBJECT_MERGE) !=
            expected_fetch_count) {
        fprintf(stderr, "FAIL ppu_object_progress %s: object fetch count\n", label);
        gbb_destroy(machine);
        return 1;
    }
    for (size_t i = 0u; i < expected_fetch_count; ++i) {
        const gbb_test_bus_event *selected = fetch_event_nth(
            events, event_count, GBB_TEST_PPU_OBJECT_WAIT, i);
        const gbb_test_bus_event *low_address = fetch_event_nth(
            events, event_count, GBB_TEST_PPU_OBJECT_LOW_ADDRESS, i);
        const gbb_test_bus_event *low_data = fetch_event_nth(
            events, event_count, GBB_TEST_PPU_OBJECT_LOW_DATA, i);
        const gbb_test_bus_event *high_address = fetch_event_nth(
            events, event_count, GBB_TEST_PPU_OBJECT_HIGH_ADDRESS, i);
        const gbb_test_bus_event *high_data = fetch_event_nth(
            events, event_count, GBB_TEST_PPU_OBJECT_HIGH_DATA, i);
        const gbb_test_bus_event *merge = fetch_event_nth(
            events, event_count, GBB_TEST_PPU_OBJECT_MERGE, i);
        const uint64_t expected_start = mode3->time_half_dots + 16u +
            2u * scx +
            2u * visible_x[i] + 2u * cumulative_stall_dots;
        const uint64_t expected_low = expected_start + 2u * ((size_t)waits[i] + 1u);
        if (selected == NULL || low_address == NULL || low_data == NULL ||
            high_address == NULL || high_data == NULL || merge == NULL ||
            selected->time_half_dots != expected_start ||
            selected->address != (uint16_t)(0xFE00u + object_indices[i]) ||
            selected->value != object_indices[i] ||
            low_address->time_half_dots != expected_low ||
            low_address->address != 0x8010u ||
            low_data->time_half_dots != expected_low + 2u ||
            low_data->value != 0xFFu ||
            high_address->time_half_dots != expected_low + 4u ||
            high_address->address != 0x8011u ||
            high_data->time_half_dots != expected_low + 6u ||
            high_data->value != 0u ||
            merge->time_half_dots != expected_low + 8u ||
            merge->address != visible_x[i] || merge->value != 1u ||
            ppu_fetch_stage_event_count(events, event_count,
                                        low_address->time_half_dots,
                                        merge->time_half_dots) != 0u) {
            fprintf(stderr,
                    "FAIL ppu_object_progress %s: object work slot=%u start=%llu wait=%u\n",
                    label, (unsigned)object_indices[i],
                    selected == NULL ? UINT64_MAX :
                        (unsigned long long)selected->time_half_dots,
                    (unsigned)waits[i]);
            fprintf(stderr,
                    "  low=%04x/%u at %llu data=%u high=%04x/%u at %llu data=%u merge=%u/%u at %llu expected-start=%llu\n",
                    low_address == NULL ? 0u : low_address->address,
                    low_address == NULL ? 0u : low_address->value,
                    (unsigned long long)(low_address == NULL ? 0u : low_address->time_half_dots),
                    low_data == NULL ? 0u : low_data->value,
                    high_address == NULL ? 0u : high_address->address,
                    high_address == NULL ? 0u : high_address->value,
                    (unsigned long long)(high_address == NULL ? 0u : high_address->time_half_dots),
                    high_data == NULL ? 0u : high_data->value,
                    merge == NULL ? 0u : merge->address,
                    merge == NULL ? 0u : merge->value,
                    (unsigned long long)(merge == NULL ? 0u : merge->time_half_dots),
                    (unsigned long long)expected_start);
            gbb_destroy(machine);
            return 1;
        }
        size_t observed_wait_steps = 0u;
        uint8_t stage = stages[i];
        const int exhausted_bg = visible_x[i] == WIDTH - 1u && stage == 0u &&
            waits[i] == 0u;
        if (waits[i] != ((7u + 8u - stage) & 7u) && !exhausted_bg) {
            fprintf(stderr, "FAIL ppu_object_progress %s: authored stage/wait row\n", label);
            gbb_destroy(machine);
            return 1;
        }
        for (size_t event = 0u; event < event_count; ++event) {
            if (events[event].time_half_dots <= selected->time_half_dots ||
                events[event].time_half_dots >= low_address->time_half_dots ||
                events[event].access < GBB_TEST_PPU_FETCH_MAP_ADDRESS ||
                events[event].access > GBB_TEST_PPU_FETCH_PUSH) continue;
            const uint8_t expected_access = (uint8_t)(GBB_TEST_PPU_FETCH_MAP_ADDRESS + stage);
            if (events[event].access != expected_access) {
                fprintf(stderr,
                        "FAIL ppu_object_progress %s: BG ownership stage=%u expected=%u\n",
                        label, (unsigned)events[event].access,
                        (unsigned)expected_access);
                gbb_destroy(machine);
                return 1;
            }
            ++observed_wait_steps;
            stage = (uint8_t)((stage + 1u) & 7u);
        }
        if (observed_wait_steps != waits[i] ||
            (waits[i] != 0u && stage != 7u)) {
            fprintf(stderr,
                    "FAIL ppu_object_progress %s: BG wait steps=%zu expected=%u\n",
                    label, observed_wait_steps, (unsigned)waits[i]);
            gbb_destroy(machine);
            return 1;
        }
        last_merge_time = merge->time_half_dots;
        cumulative_stall_dots += (size_t)waits[i] + 6u;
    }
    if (expected_fetch_count != 0u &&
        visible_x[expected_fetch_count - 1u] != WIDTH - 1u) {
        const gbb_test_bus_event *resume = NULL;
        for (size_t event = 0u; event < event_count; ++event) {
            if (events[event].time_half_dots <= last_merge_time ||
                events[event].access < GBB_TEST_PPU_FETCH_MAP_ADDRESS ||
                events[event].access > GBB_TEST_PPU_FETCH_PUSH) continue;
            resume = &events[event];
            break;
        }
        if (resume == NULL || resume->access != GBB_TEST_PPU_FETCH_PUSH) {
            fprintf(stderr, "FAIL ppu_object_progress %s: BG resume stage\n", label);
            gbb_destroy(machine);
            return 1;
        }
    }
    gbb_destroy(machine);
    return 0;
}

static int run_object_clipping_pixels(uint8_t stored_x) {
    guest_program p = {0};
    uint8_t background_tile[16] = {0};
    uint8_t object_tile[16] = {0};
    const uint8_t map_tile = 0u;
    const uint8_t object_oam[4] = {0x10u, stored_x, 0x01u, 0x00u};
    object_tile[0] = 0xFFu;
    start_guest(&p);
    emit_bytes(&p, 0x8000u, background_tile, sizeof(background_tile));
    emit_bytes(&p, 0x8010u, object_tile, sizeof(object_tile));
    emit_bytes(&p, 0x9800u, &map_tile, 1u);
    emit_bytes(&p, 0xFE00u, object_oam, sizeof(object_oam));
    emit_reg(&p, 0x47u, 0xE4u);
    emit_reg(&p, 0x48u, 0xE4u);
    gbb_instance *machine = load_guest(&p, 0x93u);
    if (machine == NULL) return 1;
    uint8_t actual[PIXELS];
    if (copy_completed_frame(machine, actual) != 0) {
        gbb_destroy(machine);
        return 1;
    }
    const int left = (int)stored_x - 8;
    for (unsigned x = 0u; x < WIDTH; ++x) {
        const uint8_t expected = left > -8 && (int)x >= (left < 0 ? 0 : left) &&
            (int)x < left + 8 ? 1u : 0u;
        if (actual[x] != expected) {
            fprintf(stderr,
                    "FAIL ppu_object_progress clipping storedX=%u pixel=%u got=%u expected=%u\n",
                    (unsigned)stored_x, x, (unsigned)actual[x], (unsigned)expected);
            gbb_destroy(machine);
            return 1;
        }
    }
    gbb_destroy(machine);
    return 0;
}

static int ppu_object_progress(void) {
    static const uint8_t waits[8][8] = {
        {7u, 6u, 5u, 4u, 3u, 2u, 1u, 0u},
        {6u, 5u, 4u, 3u, 2u, 1u, 0u, 7u},
        {5u, 4u, 3u, 2u, 1u, 0u, 7u, 6u},
        {4u, 3u, 2u, 1u, 0u, 7u, 6u, 5u},
        {3u, 2u, 1u, 0u, 7u, 6u, 5u, 4u},
        {2u, 1u, 0u, 7u, 6u, 5u, 4u, 3u},
        {1u, 0u, 7u, 6u, 5u, 4u, 3u, 2u},
        {0u, 7u, 6u, 5u, 4u, 3u, 2u, 1u}
    };
    for (uint8_t scx = 0u; scx < 8u; ++scx) {
        for (uint8_t x = 0u; x < 8u; ++x) {
            const uint8_t stored_x[] = {(uint8_t)(8u + x)};
            const uint8_t index[] = {0u};
            const uint8_t starts[] = {x};
            const uint8_t stage[] = {(uint8_t)((scx + x) & 7u)};
            const uint8_t wait[] = {waits[scx][x]};
            char label[40];
            (void)snprintf(label, sizeof(label), "SCX%u-X%u", (unsigned)scx,
                           (unsigned)x);
            const uint64_t mode0_delta = 348u + 2u * (scx + wait[0]);
            if (run_object_progress_sequence(label, scx, 0x93u,
                                              stored_x, index, starts,
                                              stage, wait, 1u, 1u,
                                              mode0_delta) != 0) return 1;
        }
    }

    static const uint8_t same_x[] = {16u, 16u};
    static const uint8_t same_indices[] = {0u, 1u};
    static const uint8_t same_starts[] = {8u, 8u};
    static const uint8_t same_stages[] = {0u, 0u};
    static const uint8_t same_waits[] = {7u, 7u};
    if (run_object_progress_sequence("same-X", 0u, 0x93u, same_x, same_indices,
                                     same_starts, same_stages, same_waits,
                                     2u, 2u, 388u) != 0) return 1;

    static const uint8_t overlap_x[] = {16u, 20u};
    static const uint8_t overlap_indices[] = {0u, 1u};
    static const uint8_t overlap_starts[] = {8u, 12u};
    static const uint8_t overlap_stages[] = {0u, 4u};
    static const uint8_t overlap_waits[] = {7u, 3u};
    if (run_object_progress_sequence("overlap", 0u, 0x93u,
                                     overlap_x, overlap_indices,
                                     overlap_starts, overlap_stages, overlap_waits,
                                     2u, 2u, 380u) != 0) return 1;

    static const uint8_t adjacent_x[] = {16u, 24u};
    static const uint8_t adjacent_indices[] = {0u, 1u};
    static const uint8_t adjacent_starts[] = {8u, 16u};
    static const uint8_t adjacent_stages[] = {0u, 0u};
    static const uint8_t adjacent_waits[] = {7u, 7u};
    if (run_object_progress_sequence("adjacent", 0u, 0x93u,
                                     adjacent_x, adjacent_indices,
                                     adjacent_starts, adjacent_stages, adjacent_waits,
                                     2u, 2u, 388u) != 0) return 1;

    static const uint8_t reversed_x[] = {24u, 16u};
    static const uint8_t reversed_indices[] = {1u, 0u};
    static const uint8_t reversed_starts[] = {8u, 16u};
    static const uint8_t reversed_stages[] = {0u, 0u};
    static const uint8_t reversed_waits[] = {7u, 7u};
    if (run_object_progress_sequence("reversed-OAM", 0u, 0x93u, reversed_x,
                                     reversed_indices, reversed_starts,
                                     reversed_stages, reversed_waits,
                                     2u, 2u, 388u) != 0) return 1;

    uint8_t ten_x[10u], ten_indices[10u];
    uint8_t ten_starts[10u], ten_stages[10u], ten_waits[10u];
    for (uint8_t i = 0u; i < 10u; ++i) {
        ten_x[i] = 16u; ten_indices[i] = i; ten_starts[i] = 8u;
        ten_stages[i] = i < 2u ? 0u : 7u;
        ten_waits[i] = i < 2u ? 7u : 0u;
    }
    if (run_object_progress_sequence("ten-selected", 0u, 0x93u,
                                     ten_x, ten_indices,
                                     ten_starts, ten_stages, ten_waits,
                                     10u, 10u, 484u) != 0) return 1;

    static const uint8_t disabled_x[] = {16u};
    static const uint8_t disabled_index[] = {0u};
    static const uint8_t disabled_start[] = {8u};
    static const uint8_t disabled_stage[] = {0u};
    static const uint8_t disabled_wait[] = {7u};
    if (run_object_progress_sequence("objects-disabled", 0u, 0x91u,
                                     disabled_x, disabled_index, disabled_start,
                                     disabled_stage, disabled_wait,
                                     1u, 0u, 336u) != 0) return 1;

    static const uint8_t clipped_x[] = {0u, 1u, 2u, 3u, 4u, 5u, 6u, 7u, 8u, 167u, 168u};
    for (size_t i = 0u; i < sizeof(clipped_x) / sizeof(clipped_x[0]); ++i) {
        const uint8_t stored_x = clipped_x[i];
        const int left = (int)stored_x - 8;
        const int visible = left > -8 && left < (int)WIDTH;
        const uint8_t starts[] = {(uint8_t)(left < 0 ? 0 : left)};
        const uint8_t stage[] = {(uint8_t)(starts[0] == WIDTH - 1u
            ? 0u : starts[0] & 7u)};
        const uint8_t wait[] = {(uint8_t)(starts[0] == WIDTH - 1u
            ? 0u : waits[0][starts[0] & 7u])};
        if (visible) {
            const uint8_t index[] = {0u};
            const uint64_t delta = 348u + 2u * wait[0];
            if (run_object_progress_sequence("clipped-edge", 0u, 0x93u,
                                             &stored_x,
                                             index, starts, stage, wait,
                                             1u, 1u, delta) != 0) return 1;
        } else {
            const uint8_t index[] = {0u};
            if (run_object_progress_sequence("offscreen-edge", 0u, 0x93u,
                                             &stored_x,
                                             index, starts, stage, wait,
                                             1u, 0u, 336u) != 0) return 1;
        }
        if (run_object_clipping_pixels(stored_x) != 0) return 1;
    }
    return 0;
}

static int ppu_output_160(void) {
    for (uint8_t scx = 0u; scx < 8u; ++scx) {
        guest_program p = {0};
        const uint8_t map_tile = 0u;
        start_guest(&p);
        emit_bytes(&p, 0x9800u, &map_tile, 1u);
        emit_reg(&p, 0x43u, scx);
        gbb_instance *machine = load_guest(&p, 0x91u);
        if (machine == NULL) {
            fprintf(stderr, "FAIL ppu_output_160 SCX%u: guest load\n", (unsigned)scx);
            return 1;
        }
        gbb_test_bus_event events[2048], bus_events[4096];
        gbb_test_ppu_observer_set(machine, events,
                                  sizeof(events) / sizeof(events[0]));
        gbb_test_observer_set(machine, bus_events,
                              sizeof(bus_events) / sizeof(bus_events[0]));
        if (!run_until_lcdc_write(machine, bus_events, 0x91u)) {
            fprintf(stderr, "FAIL ppu_output_160 SCX%u: LCDC write\n", (unsigned)scx);
            gbb_destroy(machine);
            return 1;
        }
        const gbb_run_result run = gbb_run(machine, 4000u, NULL, 0u);
        const size_t event_count = gbb_test_ppu_observer_count(machine);
        if (run.reason != GBB_STOP_BUDGET ||
            event_count >= sizeof(events) / sizeof(events[0])) {
            fprintf(stderr, "FAIL ppu_output_160 SCX%u: run/buffer\n", (unsigned)scx);
            gbb_destroy(machine);
            return 1;
        }
        const gbb_test_bus_event *mode3 = find_ppu_event(events, event_count,
                                                         4u, 3, 0u);
        const gbb_test_bus_event *mode0 = mode3 == NULL ? NULL : find_ppu_event(
            events, event_count, 4u, 0, mode3->time_half_dots);
        const uint64_t first_delta = 16u + 2u * scx;
        const uint64_t last_delta = 334u + 2u * scx;
        const uint64_t mode0_delta = 336u + 2u * scx;
        if (mode3 == NULL || mode0 == NULL ||
            mode0->time_half_dots != mode3->time_half_dots + mode0_delta) {
            fprintf(stderr,
                    "FAIL ppu_output_160 SCX%u: mode0 delta=%llu expected=%llu\n",
                    (unsigned)scx,
                    mode3 == NULL || mode0 == NULL ? UINT64_MAX :
                        (unsigned long long)(mode0->time_half_dots - mode3->time_half_dots),
                    (unsigned long long)mode0_delta);
            gbb_destroy(machine);
            return 1;
        }
        size_t output_count = 0u;
        const gbb_test_bus_event *first = NULL, *last = NULL;
        for (size_t i = 0u; i < event_count; ++i) {
            if (events[i].access != GBB_TEST_PPU_FETCH_OUTPUT) continue;
            if (events[i].address != output_count || output_count >= WIDTH) {
                fprintf(stderr,
                        "FAIL ppu_output_160 SCX%u: x=%u at ordinal=%zu\n",
                        (unsigned)scx, (unsigned)events[i].address, output_count);
                gbb_destroy(machine);
                return 1;
            }
            if (output_count == 0u) first = &events[i];
            last = &events[i];
            ++output_count;
        }
        if (output_count != WIDTH) {
            fprintf(stderr,
                    "FAIL ppu_output_160 SCX%u: output count=%zu expected=%u\n",
                    (unsigned)scx, output_count, WIDTH);
            gbb_destroy(machine);
            return 1;
        }
        if (first == NULL || last == NULL ||
            first->time_half_dots != mode3->time_half_dots + first_delta ||
            last->time_half_dots != mode3->time_half_dots + last_delta) {
            fprintf(stderr, "FAIL ppu_output_160 SCX%u: output boundary timestamp\n",
                    (unsigned)scx);
            gbb_destroy(machine);
            return 1;
        }
        gbb_destroy(machine);
    }
    return 0;
}

static void emit_object_guest(guest_program *p, uint8_t object_count) {
    uint8_t background_tile[16] = {0};
    uint8_t object_tile[16] = {0};
    const uint8_t map_tile = 0u;
    uint8_t object_oam[8] = {0x10u, 0x10u, 0x01u, 0x00u,
                             0x10u, 0x18u, 0x01u, 0x00u};
    object_tile[0] = 0xB2u;
    object_tile[1] = 0x6Cu;
    start_guest(p);
    emit_bytes(p, 0x8000u, background_tile, sizeof(background_tile));
    emit_bytes(p, 0x8010u, object_tile, sizeof(object_tile));
    emit_bytes(p, 0x9800u, &map_tile, 1u);
    emit_bytes(p, 0xFE00u, object_oam, (size_t)object_count * 4u);
    emit_reg(p, 0x47u, 0xE4u);
    emit_reg(p, 0x48u, 0xE4u);
    emit_reg(p, 0x43u, 0u);
    emit_reg(p, 0x42u, 0u);
}

static int ppu_object_mutation_case(uint8_t access, uint8_t replacement,
                                    const uint8_t expected_second[8]) {
    static const uint8_t original[8] = {1u, 2u, 3u, 1u, 2u, 2u, 1u, 0u};
    guest_program p = {0};
    uint8_t actual[PIXELS];
    gbb_test_bus_event events[2048], bus_events[4096];
    emit_object_guest(&p, 2u);
    gbb_instance *machine = load_guest(&p, 0x93u);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, 2048u);
    gbb_test_observer_set(machine, bus_events, 4096u);
    REQUIRE(run_until_lcdc_write(machine, bus_events, 0x93u));
    const uint16_t address = access == GBB_TEST_PPU_OBJECT_LOW_DATA
        ? 0x8010u : 0x8011u;
    REQUIRE(gbb_test_ppu_inject_after_read(machine, access, address, replacement));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    const size_t event_count = gbb_test_ppu_observer_count(machine);
    REQUIRE(event_count < sizeof(events) / sizeof(events[0]));
    for (unsigned x = 0u; x < 8u; ++x) {
        if (actual[8u + x] != original[x] || actual[16u + x] != expected_second[x]) {
            fprintf(stderr,
                    "ppu_object_latch_controls access=%u x=%u got=%u/%u expected=%u/%u\n",
                    (unsigned)access, x, actual[8u + x], actual[16u + x],
                    original[x], expected_second[x]);
            gbb_destroy(machine);
            return 1;
        }
    }
    const uint8_t plane_access = access;
    const gbb_test_bus_event *first = fetch_event_nth(events, event_count,
                                                      plane_access, 0u);
    const gbb_test_bus_event *future = fetch_event_nth(events, event_count,
                                                       plane_access, 1u);
    const uint8_t first_value = access == GBB_TEST_PPU_OBJECT_LOW_DATA ? 0xB2u : 0x6Cu;
    const uint8_t future_value = access == GBB_TEST_PPU_OBJECT_LOW_DATA
        ? 0u : replacement;
    REQUIRE(first != NULL && first->address == address && first->value == first_value);
    REQUIRE(future != NULL && future->address == address && future->value == future_value);
    REQUIRE(first->time_half_dots < future->time_half_dots);
    gbb_destroy(machine);
    return 0;
}

static void emit_object_palette_guest(guest_program *p, uint8_t attributes) {
    uint8_t object_tile[16] = {0};
    const uint8_t object_oam[4] = {16u, 16u, 1u, attributes};
    object_tile[0] = 0xB2u;
    object_tile[1] = 0x6Cu;
    start_guest(p);
    emit_solid_tile(p, 0x8000u, 1u);
    emit_bytes(p, 0x8010u, object_tile, sizeof(object_tile));
    emit_bytes(p, 0x9800u, (const uint8_t[]){0u}, 1u);
    emit_bytes(p, 0xFE00u, object_oam, sizeof(object_oam));
    emit_reg(p, 0x47u, 0xE4u);
    emit_reg(p, 0x48u, 0xE4u);
    emit_reg(p, 0x49u, 0xE4u);
    emit_reg(p, 0x43u, 0u);
    emit_reg(p, 0x42u, 0u);
}

static int ppu_object_palette_case(const char *name, uint8_t object_attributes,
                                   uint8_t palette_register, uint8_t palette_value,
                                   unsigned nop_count) {
    guest_program p = {0}, tail = {0};
    uint8_t actual[PIXELS], expected[PIXELS];
    gbb_test_bus_event events[2048], bus_events[4096];
    emit_object_palette_guest(&p, object_attributes);
    for (unsigned i = 0u; i < nop_count; ++i) emit(&tail, 0x00u);
    emit_reg(&tail, palette_register, palette_value);
    gbb_instance *machine = load_guest_with_tail(&p, 0x93u, tail.bytes, tail.size);
    REQUIRE(machine != NULL);
    gbb_test_ppu_observer_set(machine, events, sizeof(events) / sizeof(events[0]));
    gbb_test_observer_set(machine, bus_events, sizeof(bus_events) / sizeof(bus_events[0]));
    REQUIRE(copy_completed_frame(machine, actual) == 0);
    const size_t event_count = gbb_test_ppu_observer_count(machine);
    const size_t bus_count = gbb_test_observer_count(machine);
    REQUIRE(event_count < sizeof(events) / sizeof(events[0]));
    REQUIRE(bus_count < sizeof(bus_events) / sizeof(bus_events[0]));
    const gbb_test_bus_event *mode3 = find_ppu_event(events, event_count, 4u, 3, 0u);
    const gbb_test_bus_event *merge = fetch_event_nth(
        events, event_count, GBB_TEST_PPU_OBJECT_MERGE, 0u);
    const gbb_test_bus_event *palette_write = find_bus_event(
        bus_events, bus_count, (uint16_t)(0xFF00u + palette_register), 2u, palette_value);
    REQUIRE(mode3 != NULL && merge != NULL && palette_write != NULL);
    if (palette_register == 0x47u) {
        /* This LD A,n / LDH write is in mode 2, before the independently
         * observed mode-3 origin, object merge and first pixel emission. */
        const gbb_test_bus_event *output_first = fetch_event_nth(
            events, event_count, GBB_TEST_PPU_FETCH_OUTPUT, 0u);
        if (!(palette_write->time_half_dots < mode3->time_half_dots &&
              mode3->time_half_dots < merge->time_half_dots &&
              output_first != NULL &&
              palette_write->time_half_dots < output_first->time_half_dots)) {
            fprintf(stderr, "%s: BGP write was not before object work/output\n", name);
            gbb_destroy(machine);
            return 1;
        }
        memset(expected, 2u, sizeof(expected));
        for (unsigned x = 8u; x < 15u; ++x)
            expected[x] = (uint8_t[]){1u, 2u, 3u, 1u, 2u, 2u, 1u}[x - 8u];
    } else {
        /* Plan 27-03's authored one-object X=8 row merges at mode3+56 and
         * first emits object data at +58. The 23 NOPs put the LDH write at
         * output X=11 (+64); bus_write advances devices through that time
         * before storing OBP, so X=11 stays old and X=12 is the first new. */
        const gbb_test_bus_event *first_object_output = fetch_event_nth(
            events, event_count, GBB_TEST_PPU_FETCH_OUTPUT, 8u);
        const gbb_test_bus_event *same_time_output = fetch_event_nth(
            events, event_count, GBB_TEST_PPU_FETCH_OUTPUT, 11u);
        const gbb_test_bus_event *after = fetch_event_nth(
            events, event_count, GBB_TEST_PPU_FETCH_OUTPUT, 12u);
        if (first_object_output == NULL || same_time_output == NULL || after == NULL) {
            fprintf(stderr, "%s: missing first-row output cutoff events\n", name);
            gbb_destroy(machine);
            return 1;
        }
        if (!(merge->time_half_dots == mode3->time_half_dots + 56u &&
              first_object_output->address == 8u &&
              first_object_output->time_half_dots == mode3->time_half_dots + 58u &&
              merge->time_half_dots < palette_write->time_half_dots &&
              palette_write->time_half_dots == same_time_output->time_half_dots &&
              same_time_output->address == 11u &&
              same_time_output->time_half_dots == mode3->time_half_dots + 64u &&
              after->address == 12u &&
              after->time_half_dots == mode3->time_half_dots + 66u &&
              palette_write->time_half_dots < after->time_half_dots)) {
            fprintf(stderr, "%s: expected merge +56, first object +58, write = X11 +64, X12 +66\n",
                    name);
            fprintf(stderr, "%s times mode3=%llu merge=%llu first_object=%llu write=%llu x11=%llu x12=%llu\n",
                    name, (unsigned long long)mode3->time_half_dots,
                    (unsigned long long)merge->time_half_dots,
                    (unsigned long long)first_object_output->time_half_dots,
                    (unsigned long long)palette_write->time_half_dots,
                    (unsigned long long)same_time_output->time_half_dots,
                    (unsigned long long)after->time_half_dots);
            gbb_destroy(machine);
            return 1;
        }
        memset(expected, 1u, sizeof(expected));
        expected[8] = 1u;
        expected[9] = 2u;
        expected[10] = 3u;
        expected[11] = 1u;
        expected[12] = 0u;
        expected[13] = 0u;
        expected[14] = 3u;
        expected[15] = 1u;
    }
    REQUIRE(compare_image(name, actual, expected) == 0);
    if (owned_pixel_observation_mode) emit_owned_palette_record(name, actual);
    gbb_destroy(machine);
    return 0;
}

static int ppu_object_palette(void) {
    if (ppu_object_palette_case("objects_palette_bg_before", 0u,
                                0x47u, 0xF8u, 0u) != 0) return 1;
    if (ppu_object_palette_case("objects_palette_obp0_live", 0u,
                                0x48u, 0xCCu, 23u) != 0) return 1;
    if (ppu_object_palette_case("objects_palette_obp1_live", 0x10u,
                                0x49u, 0xCCu, 23u) != 0) return 1;
    return 0;
}

static int ppu_object_palette_controls(void) {
    static const struct {
        const char *name;
        unsigned x;
        uint8_t expected;
        uint8_t mutant;
    } controls[] = {
        {"palette_at_fetch_capture", 12u, 0u, 2u},
        {"palette_stale_retroactive", 8u, 1u, 3u},
        {"palette_early_cutoff", 11u, 1u, 3u},
        {"palette_late_cutoff", 14u, 3u, 1u}
    };
    uint8_t expected[PIXELS] = {0};
    uint8_t mutant[PIXELS] = {0};
    for (size_t i = 0u; i < sizeof(controls) / sizeof(controls[0]); ++i) {
        memset(expected, 0u, sizeof(expected));
        memset(mutant, 0u, sizeof(mutant));
        expected[controls[i].x] = controls[i].expected;
        mutant[controls[i].x] = controls[i].mutant;
        if (controls[i].expected == controls[i].mutant ||
            compare_image(controls[i].name, mutant, expected) == 0) {
            fprintf(stderr, "FAIL %s: causal palette mutation was accepted\n",
                    controls[i].name);
            return 1;
        }
    }
    return 0;
}

static int ppu_object_latch_controls(void) {
    static const uint8_t low_changed[8] = {0u, 2u, 2u, 0u, 2u, 2u, 0u, 0u};
    static const uint8_t high_changed[8] = {3u, 2u, 3u, 3u, 2u, 2u, 3u, 2u};
    if (ppu_object_mutation_case(GBB_TEST_PPU_OBJECT_LOW_DATA, 0u,
                                 low_changed) != 0) return 1;
    if (ppu_object_mutation_case(GBB_TEST_PPU_OBJECT_HIGH_DATA, 0xFFu,
                                 high_changed) != 0) return 1;
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "--startup-observations") == 0) {
        startup_observation_mode = 1;
        return ppu_fetch_startup();
    }
    if (argc == 3 && strcmp(argv[1], "--fetch-observations") == 0) {
        fetch_observation_mode = 1;
        if (strcmp(argv[2], "map") == 0) return ppu_fetch_map();
        if (strcmp(argv[2], "planes") == 0) return ppu_fetch_planes();
        if (strcmp(argv[2], "registers") == 0) return ppu_fetch_registers();
        if (strcmp(argv[2], "palette") == 0) return ppu_fetch_palette();
        if (strcmp(argv[2], "window-map") == 0)
            return ppu_fetch_window_observation("window-map", GBB_TEST_PPU_FETCH_MAP_DATA);
        if (strcmp(argv[2], "window-planes") == 0)
            return ppu_fetch_window_observation("window-planes", GBB_TEST_PPU_FETCH_HIGH_DATA);
        return 2;
    }
    if (argc == 3 && strcmp(argv[1], "--owned-observations") == 0) {
        owned_observation_mode = 1;
        if (strcmp(argv[2], "pixel") == 0) {
            owned_pixel_observation_mode = 1;
            return owned_pixel_controls();
        }
        if (strcmp(argv[2], "boundary") == 0) {
            owned_boundary_observation_mode = 1;
            return owned_boundary_controls();
        }
        return 2;
    }
    if (argc != 2) return 2;
    if (strcmp(argv[1], "frame_composition_bg") == 0) return frame_composition_bg();
    if (strcmp(argv[1], "ppu_fetch_tracer") == 0) return ppu_fetch_tracer();
    if (strcmp(argv[1], "ppu_fetch_window") == 0) return ppu_fetch_window();
    if (strcmp(argv[1], "ppu_fetch_map") == 0) return ppu_fetch_map();
    if (strcmp(argv[1], "ppu_fetch_planes") == 0) return ppu_fetch_planes();
    if (strcmp(argv[1], "ppu_fetch_registers") == 0) return ppu_fetch_registers();
    if (strcmp(argv[1], "ppu_fetch_palette") == 0) return ppu_fetch_palette();
    if (strcmp(argv[1], "ppu_fetch_startup") == 0) return ppu_fetch_startup();
    if (strcmp(argv[1], "ppu_fetch_fifo") == 0) return ppu_fetch_fifo();
    if (strcmp(argv[1], "ppu_fetch_isolation") == 0) return ppu_fetch_isolation();
    if (strcmp(argv[1], "ppu_fetch_lifecycle") == 0) return ppu_fetch_lifecycle();
    if (strcmp(argv[1], "ppu_fetch_partition") == 0) return ppu_fetch_partition();
    if (strcmp(argv[1], "ppu_object_tracer") == 0) return ppu_object_tracer();
    if (strcmp(argv[1], "ppu_object_progress") == 0) return ppu_object_progress();
    if (strcmp(argv[1], "ppu_output_160") == 0) return ppu_output_160();
    if (strcmp(argv[1], "ppu_object_latch_controls") == 0)
        return ppu_object_latch_controls();
    if (strcmp(argv[1], "ppu_object_composition") == 0)
        return ppu_object_composition();
    if (strcmp(argv[1], "ppu_object_composition_controls") == 0)
        return ppu_object_composition_controls();
    if (strcmp(argv[1], "ppu_object_palette") == 0)
        return ppu_object_palette();
    if (strcmp(argv[1], "ppu_object_palette_controls") == 0)
        return ppu_object_palette_controls();
    if (strcmp(argv[1], "ppu_window_restart") == 0) return ppu_window_restart();
    if (strcmp(argv[1], "ppu_window_object") == 0) return ppu_window_object();
    if (strcmp(argv[1], "frame_composition_window") == 0) return frame_composition_window();
    if (strcmp(argv[1], "frame_composition_sprites") == 0) return frame_composition_sprites();
    if (strcmp(argv[1], "frame_composition_priority") == 0) return frame_composition_priority();
    if (strcmp(argv[1], "ppu_timing_modes") == 0) return ppu_timing_modes();
    if (strcmp(argv[1], "ppu_shared_boundary") == 0) return ppu_shared_boundary();
    if (strcmp(argv[1], "ppu_stall_cadence") == 0) return ppu_stall_cadence();
    if (strcmp(argv[1], "ppu_timing_stat") == 0) return ppu_timing_stat();
    if (strcmp(argv[1], "ppu_timing_lcd") == 0) return ppu_timing_lcd();
    if (strcmp(argv[1], "ppu_timing_fetch") == 0) return ppu_timing_fetch();
    if (strcmp(argv[1], "ppu_timing_partition") == 0) return ppu_timing_partition();
    if (strcmp(argv[1], "frame_copy_failures") == 0) return frame_copy_failures();
    if (strcmp(argv[1], "frame_generation_lifecycle") == 0) return frame_generation_lifecycle();
    return 2;
}
