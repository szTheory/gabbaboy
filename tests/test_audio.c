#include "gabbaboy/gabbaboy.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define REQUIRE(x) do { if (!(x)) { printf("not ok 1 - %s\n", case_name); fflush(stdout); fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #x); return 1; } } while (0)
#define PASS() do { printf("ok 1 - %s\n", case_name); return 0; } while (0)

typedef struct {
    uint64_t time_half_dots;
    uint16_t address;
    uint8_t access;
    uint8_t value;
} gbb_test_bus_event;

extern void gbb_test_observer_set(gbb_instance *, gbb_test_bus_event *, size_t);
extern size_t gbb_test_observer_count(const gbb_instance *);
extern void gbb_test_audio_kernel(gbb_instance *, const int32_t *, const int32_t *,
                                  size_t, gbb_audio_frame *);
extern void gbb_test_audio_edge(gbb_instance *, int32_t, int32_t, unsigned,
                                gbb_audio_frame *);
extern int gbb_test_audio_clock(gbb_instance *, uint64_t, uint8_t, gbb_audio_frame *);

static void fix_checksum(uint8_t *rom) {
    uint8_t sum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i)
        sum = (uint8_t)(sum - rom[i] - 1u);
    rom[0x14Du] = sum;
}

static gbb_instance *load_program(const uint8_t *program, size_t length) {
    uint8_t *rom = calloc(1u, 32768u);
    if (rom == NULL) return NULL;
    memcpy(rom + 0x100u, program, length);
    fix_checksum(rom);
    gbb_instance *machine = NULL;
    if (gbb_create(GBB_PROFILE_DMG_CPU_B, &machine) != GBB_OK ||
        gbb_load_rom(machine, rom, 32768u) != GBB_OK) {
        gbb_destroy(machine);
        machine = NULL;
    }
    free(rom);
    return machine;
}

static gbb_instance *load_nops(void) {
    static const uint8_t nop = 0x00u;
    return load_program(&nop, 1u);
}

static uint64_t hash_frames(uint64_t hash, const gbb_audio_frame *frames,
                            size_t count) {
    for (size_t i = 0u; i < count; ++i) {
        const uint16_t values[2] = {(uint16_t)frames[i].left,
                                    (uint16_t)frames[i].right};
        for (unsigned channel = 0u; channel < 2u; ++channel) {
            hash ^= (uint8_t)values[channel];
            hash *= UINT64_C(1099511628211);
            hash ^= (uint8_t)(values[channel] >> 8);
            hash *= UINT64_C(1099511628211);
        }
    }
    return hash;
}

static int audio_tracer(const char *case_name) {
    static const uint8_t program[] = {
        0x3Eu, 0xF0u, 0xEAu, 0x12u, 0xFFu,
        0x3Eu, 0x80u, 0xEAu, 0x11u, 0xFFu,
        0x3Eu, 0xF0u, 0xEAu, 0x13u, 0xFFu,
        0x3Eu, 0x87u, 0xEAu, 0x14u, 0xFFu,
        0x18u, 0xFEu
    };
    gbb_instance *machine = load_program(program, sizeof(program));
    REQUIRE(machine != NULL);
    gbb_test_bus_event events[32] = {{0}};
    gbb_test_observer_set(machine, events, 32u);
    gbb_audio_frame frames[804] = {{0}};
    size_t count = 0u;
    const uint64_t elapsed = UINT64_C(140448);
    const gbb_run_result result = gbb_run_audio(machine, elapsed, frames,
                                                804u, &count);
    REQUIRE(result.reason == GBB_STOP_BUDGET);
    REQUIRE(result.consumed_half_dots == elapsed);
    REQUIRE(count == (size_t)((elapsed * UINT64_C(48000)) / UINT64_C(8388608)));
    REQUIRE(count == 803u);

    uint64_t trigger_time = UINT64_MAX;
    const size_t event_count = gbb_test_observer_count(machine);
    for (size_t i = 0u; i < event_count; ++i) {
        if (events[i].address == 0xFF14u && events[i].access == 2u &&
            events[i].value == 0x87u) {
            trigger_time = events[i].time_half_dots;
            break;
        }
    }
    REQUIRE(trigger_time != UINT64_MAX);
    unsigned high_samples = 0u;
    unsigned transitions = 0u;
    int16_t previous = frames[0].left;
    for (size_t i = 0u; i < count; ++i) {
        REQUIRE(frames[i].left == frames[i].right);
        REQUIRE(frames[i].left >= INT16_MIN && frames[i].left <= INT16_MAX);
        if (frames[i].left != 0) ++high_samples;
        if (i != 0u && frames[i].left != previous) ++transitions;
        previous = frames[i].left;
    }
    REQUIRE(high_samples > 100u && high_samples < count);
    REQUIRE(transitions > 20u);
    gbb_destroy(machine);
    PASS();
}

static int audio_capacity(const char *case_name) {
    size_t count = SIZE_MAX;
    gbb_instance *zero = load_nops();
    REQUIRE(zero != NULL);
    gbb_run_result result = gbb_run_audio(zero, 8u, NULL, 0u, &count);
    REQUIRE(result.reason == GBB_STOP_BUDGET && result.consumed_half_dots == 8u);
    REQUIRE(count == 0u);
    gbb_destroy(zero);

    gbb_instance *short_output = load_nops();
    gbb_instance *baseline = load_nops();
    REQUIRE(short_output != NULL && baseline != NULL);
    REQUIRE(gbb_run(short_output, 344u, NULL, 0u).consumed_half_dots == 344u);
    REQUIRE(gbb_run(baseline, 344u, NULL, 0u).consumed_half_dots == 344u);
    struct {
        uint32_t before;
        gbb_audio_frame frame;
        uint32_t after;
    } guarded = {0xA55AA55Au, {0, 0}, 0x5AA55AA5u};
    count = 0u;
    result = gbb_run_audio(short_output, 400u, &guarded.frame, 1u, &count);
    REQUIRE(result.reason == GBB_STOP_OUTPUT_FULL);
    REQUIRE(result.consumed_half_dots > 0u && result.consumed_half_dots < 400u);
    REQUIRE(count == 1u);
    REQUIRE(guarded.before == 0xA55AA55Au && guarded.after == 0x5AA55AA5u);
    gbb_audio_frame expected_frames[8] = {{0}}, retry_frames[8] = {{0}};
    size_t expected_count = 0u, retry_count = 0u;
    gbb_run_result expected_run = gbb_run_audio(baseline, 400u, expected_frames,
                                                8u, &expected_count);
    REQUIRE(expected_run.reason == GBB_STOP_BUDGET &&
            expected_run.consumed_half_dots == 400u);
    gbb_run_result retry_run = gbb_run_audio(short_output, 400u - result.consumed_half_dots,
                                             retry_frames, 7u, &retry_count);
    REQUIRE(retry_run.reason == GBB_STOP_BUDGET &&
            retry_run.consumed_half_dots == 400u - result.consumed_half_dots);
    REQUIRE(count + retry_count == expected_count);
    REQUIRE(memcmp(&guarded.frame, expected_frames, sizeof(guarded.frame)) == 0);
    REQUIRE(memcmp(retry_frames, expected_frames + 1u,
                   retry_count * sizeof(*retry_frames)) == 0);
    gbb_trace_record actual = {0}, expected = {0};
    REQUIRE(gbb_run(short_output, 8u, &actual, 1u).consumed_half_dots == 8u);
    REQUIRE(gbb_run(baseline, 8u, &expected, 1u).consumed_half_dots == 8u);
    REQUIRE(actual.time_half_dots == expected.time_half_dots &&
            actual.pc == expected.pc && actual.a == expected.a &&
            actual.f == expected.f && actual.sp == expected.sp);

    gbb_instance *exact = load_nops();
    REQUIRE(exact != NULL);
    REQUIRE(gbb_run(exact, 344u, NULL, 0u).consumed_half_dots == 344u);
    gbb_audio_frame one_frame = {0, 0};
    count = 0u;
    result = gbb_run_audio(exact, 8u, &one_frame, 1u, &count);
    REQUIRE(result.reason == GBB_STOP_BUDGET && result.consumed_half_dots == 8u);
    REQUIRE(count == 1u);
    gbb_destroy(exact);
    gbb_destroy(short_output);
    gbb_destroy(baseline);
    PASS();
}

static int audio_signal(const char *case_name) {
    /* Independent authored references: unit impulse, DC step, and 1/8-duty
     * periodic square wave. Inputs are signed Q15 mixer levels. */
    static const int32_t impulse[16] = {16384};
    static const int32_t step[16] = {
        0, 0, 0, 0, 16384, 16384, 16384, 16384,
        16384, 16384, 16384, 16384, 16384, 16384, 16384, 16384
    };
    static const int32_t periodic[16] = {
        16384, 0, 0, 0, 0, 0, 0, 0,
        16384, 0, 0, 0, 0, 0, 0, 0
    };
    int32_t alternating[4096] = {0};
    for (size_t i = 2048u; i < 4096u; ++i)
        alternating[i] = (i & 1u) == 0u ? 16384 : -16384;
    gbb_instance *machine = load_nops();
    REQUIRE(machine != NULL);
    gbb_audio_frame output[4096] = {{0}};
    uint64_t digest = UINT64_C(14695981039346656037);
    gbb_test_audio_kernel(machine, impulse, impulse, 16u, output);
    digest = hash_frames(digest, output, 16u);
    int32_t impulse_peak = 0;
    for (size_t i = 0; i < 16u; ++i) {
        int32_t value = output[i].left;
        if (value < 0) value = -value;
        if (value > impulse_peak) impulse_peak = value;
        REQUIRE(output[i].left == output[i].right);
    }
    REQUIRE(impulse_peak <= 16384);

    REQUIRE(gbb_reset(machine) == GBB_OK);
    gbb_test_audio_kernel(machine, step, step, 16u, output);
    digest = hash_frames(digest, output, 16u);
    REQUIRE(output[0].left == 0 && output[0].right == 0);
    REQUIRE(output[15].left == output[15].right);
    REQUIRE(output[15].left > 0 && output[15].left <= 16384);

    REQUIRE(gbb_reset(machine) == GBB_OK);
    gbb_test_audio_kernel(machine, periodic, periodic, 16u, output);
    digest = hash_frames(digest, output, 16u);
    int32_t periodic_peak = 0;
    for (size_t i = 0; i < 16u; ++i) {
        int32_t value = output[i].left;
        if (value < 0) value = -value;
        if (value > periodic_peak) periodic_peak = value;
    }
    REQUIRE(periodic_peak <= 16384);
    REQUIRE(periodic_peak > 1000);

    REQUIRE(gbb_reset(machine) == GBB_OK);
    gbb_test_audio_kernel(machine, alternating, alternating, 4096u, output);
    digest = hash_frames(digest, output, 4096u);
    /* The band limit attenuates a full-rate alternation to under a fifth instead of passing it. */
    for (size_t i = 4080u; i < 4096u; ++i) {
        REQUIRE(output[i].left >= -16384 / 5 && output[i].left <= 16384 / 5);
        REQUIRE(output[i].right >= -16384 / 5 && output[i].right <= 16384 / 5);
    }
    printf("# PCM reference digest (FNV-1a 64): %016llx\n",
           (unsigned long long)digest);
    gbb_destroy(machine);
    PASS();
}

/* Recovers the pre-filter level from the output by undoing the high-pass (Q15 32648, nearest). */
static int32_t unfiltered(int32_t level, int32_t previous_output, int32_t output) {
    const int64_t decay = (int64_t)previous_output * 32648;
    return level + output - (int32_t)(decay >= 0 ? (decay + 16384) / 32768
                                                 : -((-decay + 16384) / 32768));
}

/* A band-limited step rings, so its placement is its mean delay: each later phase must move it by
 * exactly one eighth of a sample, and every phase must settle exactly inside the 16-sample queue. */
static int audio_fractional_edges(const char *case_name) {
    const int32_t delta = 12000;
    double first_delay = 0.0;
    for (unsigned phase = 0u; phase < 8u; ++phase) {
        gbb_instance *machine = load_nops();
        REQUIRE(machine != NULL);
        int32_t output = 0, level = 0;
        double delay = 0.0;
        for (unsigned n = 0u; n < 24u; ++n) {
            gbb_audio_frame frame = {0, 0};
            gbb_test_audio_edge(machine, n == 0u ? delta : 0, n == 0u ? delta : 0, phase, &frame);
            REQUIRE(frame.left == frame.right);
            const int32_t next = unfiltered(level, output, frame.left);
            REQUIRE(next >= -delta / 10 && next <= delta + delta / 10);
            if (n >= 15u) REQUIRE(next == delta);
            delay += (double)n * (next - level) / delta;
            level = next;
            output = frame.left;
        }
        if (phase == 0u) first_delay = delay;
        const double error = delay - first_delay - phase / 8.0;
        printf("# phase %u mean delay %.4f samples\n", phase, delay);
        REQUIRE(first_delay > 6.0 && first_delay < 8.0);
        REQUIRE(error > -0.01 && error < 0.01);
        gbb_destroy(machine);
    }
    PASS();
}

/* Edges one half-dot apart must never move backwards in output time, including across the half-dot
 * that completes a sample, and each must sit a constant delay after its own time. */
static int audio_boundary_edges(const char *case_name) {
    const uint64_t clock = 8388608u, rate = 48000u;
    double previous = 0.0, offset = 0.0;
    for (unsigned i = 0u; i < 400u; ++i) {
        gbb_instance *machine = load_nops();
        REQUIRE(machine != NULL);
        const uint64_t start = clock - 100u * rate + i * rate;
        uint64_t phase = start % clock;
        int32_t output = 0, level = 0;
        double delay = 0.0;
        /* Samples are numbered by the interval they complete, with interval 0 ending at clock. */
        unsigned samples = (unsigned)(start / clock);
        for (unsigned half_dot = 0u; half_dot < 5000u; ++half_dot) {
            gbb_audio_frame frame = {0, 0};
            const int emitted = gbb_test_audio_clock(machine, phase, 15u, &frame);
            phase = (phase + rate) % clock;
            if (!emitted) continue;
            const int32_t next = unfiltered(level, output, frame.left);
            delay += (double)samples * (next - level) / 7680.0;
            level = next;
            output = frame.left;
            ++samples;
        }
        REQUIRE(level == 7680);
        const double after_edge = delay - (double)(start + rate) / (double)clock;
        if (i == 0u) offset = after_edge;
        REQUIRE(delay >= previous - 0.01);
        REQUIRE(after_edge - offset > -0.14 && after_edge - offset < 0.14);
        previous = delay;
        gbb_destroy(machine);
    }
    PASS();
}

static int audio_partition(const char *case_name) {
    static const uint8_t program[] = {
        0x3Eu, 0xF0u, 0xEAu, 0x12u, 0xFFu, 0x3Eu, 0x80u,
        0xEAu, 0x11u, 0xFFu, 0x3Eu, 0xF0u, 0xEAu, 0x13u,
        0xFFu, 0x3Eu, 0x87u, 0xEAu, 0x14u, 0xFFu, 0x18u, 0xFEu
    };
    const uint64_t total = 140448u;
    gbb_instance *whole = load_program(program, sizeof(program));
    gbb_instance *split = load_program(program, sizeof(program));
    gbb_instance *many = load_program(program, sizeof(program));
    REQUIRE(whole != NULL && split != NULL && many != NULL);
    gbb_audio_frame a[804] = {{0}}, b[804] = {{0}}, c[804] = {{0}};
    size_t na = 0u, nb = 0u, nc = 0u, whole_count = 0u;
    REQUIRE(gbb_run_audio(whole, total, a, 804u, &whole_count).consumed_half_dots == total);
    gbb_run_result r = gbb_run_audio(split, total / 2u, b, 804u, &nb);
    REQUIRE(r.consumed_half_dots == total / 2u);
    r = gbb_run_audio(split, total - total / 2u, b + nb, 804u - nb, &nc);
    REQUIRE(r.consumed_half_dots == total - total / 2u);
    nb += nc;
    uint64_t remaining = total;
    nc = 0u;
    while (remaining != 0u) {
        uint64_t part = remaining > 792u ? 792u : remaining;
        size_t emitted = 0u;
        r = gbb_run_audio(many, part, c + nc, 804u - nc, &emitted);
        REQUIRE(r.consumed_half_dots == part);
        nc += emitted;
        remaining -= part;
    }
    REQUIRE(whole_count == nb && nb == nc);
    REQUIRE(memcmp(a, b, whole_count * sizeof(*a)) == 0);
    REQUIRE(memcmp(a, c, whole_count * sizeof(*a)) == 0);
    printf("# guest PCM digest (FNV-1a 64): %016llx\n",
           (unsigned long long)hash_frames(UINT64_C(14695981039346656037), a,
                                           whole_count));
    gbb_destroy(whole); gbb_destroy(split); gbb_destroy(many);
    PASS();
}

static int audio_filter(const char *case_name) {
    gbb_instance *machine = load_nops();
    REQUIRE(machine != NULL);
    int32_t step[256];
    int32_t zero[256] = {0};
    gbb_audio_frame output[256] = {{0}};
    for (size_t i = 0; i < 256u; ++i) step[i] = 16384;
    gbb_test_audio_kernel(machine, step, step, 256u, output);
    REQUIRE(output[8].left > 0);
    REQUIRE(output[255].left >= 6000 && output[255].left <= 7000);
    REQUIRE(output[255].left == output[255].right);
    REQUIRE(gbb_reset(machine) == GBB_OK);
    memset(output, 0, sizeof(output));
    gbb_test_audio_kernel(machine, step, step, 1u, output);
    gbb_test_audio_kernel(machine, zero, zero, 32u, output + 1u);
    REQUIRE(output[7].left > 0 && output[32].left < output[7].left);
    gbb_destroy(machine);
    PASS();
}

static int audio_rounding(const char *case_name) {
    gbb_instance *positive = load_nops();
    gbb_instance *negative = load_nops();
    REQUIRE(positive != NULL && negative != NULL);
    const int32_t positive_step[8] = {4096, 4096, 4096, 4096, 4096, 4096, 4096, 4096};
    const int32_t negative_step[8] = {-4096, -4096, -4096, -4096,
                                      -4096, -4096, -4096, -4096};
    gbb_audio_frame positive_output[8] = {{0}}, negative_output[8] = {{0}};
    gbb_test_audio_kernel(positive, positive_step, positive_step, 8u,
                          positive_output);
    gbb_test_audio_kernel(negative, negative_step, negative_step, 8u,
                          negative_output);
    REQUIRE(positive_output[6].left == 482 && positive_output[7].left == 3614);
    REQUIRE(negative_output[6].left == -482 && negative_output[7].left == -3614);
    for (unsigned i = 0u; i < 8u; ++i)
        REQUIRE(positive_output[i].left == positive_output[i].right &&
                negative_output[i].left == negative_output[i].right &&
                positive_output[i].left == -negative_output[i].left);
    gbb_destroy(positive);
    gbb_destroy(negative);
    PASS();
}

static int audio_saturation(const char *case_name) {
    gbb_instance *positive = load_nops();
    gbb_instance *negative = load_nops();
    REQUIRE(positive != NULL && negative != NULL);
    const int32_t positive_peak[2] = {INT32_MAX, INT32_MAX};
    const int32_t negative_peak[2] = {INT32_MIN, INT32_MIN};
    gbb_audio_frame positive_output[2] = {{0}}, negative_output[2] = {{0}};
    gbb_test_audio_kernel(positive, positive_peak, positive_peak, 2u,
                          positive_output);
    gbb_test_audio_kernel(negative, negative_peak, negative_peak, 2u,
                          negative_output);
    REQUIRE(positive_output[1].left == INT16_MAX &&
            positive_output[1].right == INT16_MAX);
    REQUIRE(negative_output[1].left == INT16_MIN &&
            negative_output[1].right == INT16_MIN);
    gbb_destroy(positive);
    gbb_destroy(negative);

    /* D-19(i): the documented mixer sums four DAC outputs of +/-1 unit and
     * NR50 scales by (volume+1)/8, so full scale is 4 units at NR50=$77 and
     * two full-volume pulses must stay inside s16. Before the headroom divide
     * they reached 7x full scale and 3% of Libbet's samples clipped. */
    static const uint8_t two_pulses[] = {
        0x3Eu, 0x77u, 0xEAu, 0x24u, 0xFFu,
        0x3Eu, 0xF0u, 0xEAu, 0x12u, 0xFFu, 0xEAu, 0x17u, 0xFFu,
        0x3Eu, 0x80u, 0xEAu, 0x11u, 0xFFu, 0xEAu, 0x16u, 0xFFu,
        0x3Eu, 0xF0u, 0xEAu, 0x13u, 0xFFu, 0xEAu, 0x18u, 0xFFu,
        0x3Eu, 0x87u, 0xEAu, 0x14u, 0xFFu, 0xEAu, 0x19u, 0xFFu, 0x18u, 0xFEu
    };
    gbb_instance *loud = load_program(two_pulses, sizeof(two_pulses));
    REQUIRE(loud != NULL);
    static gbb_audio_frame loud_frames[1024];
    size_t loud_count = 0u;
    const gbb_run_result loud_run = gbb_run_audio(loud, 140448u, loud_frames, 1024u, &loud_count);
    /* A whole instruction must fit the budget, so the run may stop a few ticks short. */
    REQUIRE(loud_run.consumed_half_dots > 140000u && loud_count > 700u);
    int32_t loud_peak = 0;
    for (size_t i = 0u; i < loud_count; ++i) {
        const int32_t l = loud_frames[i].left < 0 ? -(int32_t)loud_frames[i].left : loud_frames[i].left;
        const int32_t r = loud_frames[i].right < 0 ? -(int32_t)loud_frames[i].right : loud_frames[i].right;
        if (l > loud_peak) loud_peak = l;
        if (r > loud_peak) loud_peak = r;
    }
    printf("# two full-volume pulses at NR50=$77, peak |sample|: %d\n", (int)loud_peak);
    REQUIRE(loud_peak >= 8192 && loud_peak < INT16_MAX);
    gbb_destroy(loud);
    PASS();
}

static int audio_api_edges(const char *case_name) {
    gbb_instance *overlap_machine = load_nops();
    gbb_instance *overflow_machine = load_nops();
    gbb_instance *overlap_baseline = load_nops();
    gbb_instance *overflow_baseline = load_nops();
    gbb_instance *empty_machine = NULL;
    REQUIRE(overlap_machine != NULL && overflow_machine != NULL &&
            overlap_baseline != NULL && overflow_baseline != NULL);
    REQUIRE(gbb_create(GBB_PROFILE_DMG_CPU_B, &empty_machine) == GBB_OK);
    gbb_audio_frame guard = {1234, -4321};
    size_t count = SIZE_MAX;
    union { size_t count; gbb_audio_frame frame; } overlap = {.count = SIZE_MAX};
    gbb_run_result result = gbb_run_audio(overlap_machine, 8u, &overlap.frame,
                                          1u, &overlap.count);
    REQUIRE(result.reason == GBB_STOP_INVALID_STATE && result.consumed_half_dots == 0u);
    REQUIRE(overlap.count == 0u);

    count = SIZE_MAX;
    result = gbb_run_audio(empty_machine, 8u, &guard, 1u, &count);
    REQUIRE(result.reason == GBB_STOP_INVALID_STATE &&
            result.consumed_half_dots == 0u && count == 0u);
    result = gbb_run_audio(overflow_machine, 0u, &guard, 1u, &count);
    REQUIRE(result.reason == GBB_STOP_BUDGET &&
            result.consumed_half_dots == 0u && count == 0u);
    REQUIRE(guard.left == 1234 && guard.right == -4321);

    result = gbb_run_audio(overflow_machine, 8u, &guard, SIZE_MAX, &count);
    REQUIRE(result.reason == GBB_STOP_INVALID_STATE && result.consumed_half_dots == 0u);
    REQUIRE(count == 0u && guard.left == 1234 && guard.right == -4321);
    result = gbb_run_audio(overflow_machine, 8u, NULL, 1u, &count);
    REQUIRE(result.reason == GBB_STOP_INVALID_STATE && result.consumed_half_dots == 0u);
    REQUIRE(count == 0u);
    result = gbb_run_audio(overflow_machine, 8u, &guard, 0u, NULL);
    REQUIRE(result.reason == GBB_STOP_INVALID_STATE && result.consumed_half_dots == 0u);
    REQUIRE(guard.left == 1234 && guard.right == -4321);

    gbb_trace_record actual = {0}, expected = {0};
    REQUIRE(gbb_run(overlap_machine, 8u, &actual, 1u).consumed_half_dots == 8u);
    REQUIRE(gbb_run(overlap_baseline, 8u, &expected, 1u).consumed_half_dots == 8u);
    REQUIRE(actual.pc == expected.pc && actual.time_half_dots == expected.time_half_dots);
    REQUIRE(gbb_run(overflow_machine, 8u, &actual, 1u).consumed_half_dots == 8u);
    REQUIRE(gbb_run(overflow_baseline, 8u, &expected, 1u).consumed_half_dots == 8u);
    REQUIRE(actual.pc == expected.pc && actual.time_half_dots == expected.time_half_dots);
    gbb_destroy(overlap_machine); gbb_destroy(overflow_machine);
    gbb_destroy(overlap_baseline); gbb_destroy(overflow_baseline);
    gbb_destroy(empty_machine);
    PASS();
}

/* Loudness follows the channel volume: each step from 1 to 15 is a wider swing, and 0 is silent. */
static int audio_volume(const char *case_name) {
    static const struct { uint8_t envelope, frequency, trigger; } channels[2] = {
        {0x12u, 0x13u, 0x14u}, /* pulse 1 */
        {0x21u, 0x22u, 0x23u}  /* noise */
    };
    static gbb_audio_frame frames[4096];
    for (unsigned channel = 0u; channel < 2u; ++channel) {
        int previous = -1;
        for (unsigned volume = 0u; volume < 16u; ++volume) {
            const uint8_t program[] = {
                0x3Eu, 0x80u, 0xEAu, 0x11u, 0xFFu,
                0x3Eu, (uint8_t)(volume << 4), 0xEAu, channels[channel].envelope, 0xFFu,
                0x3Eu, channel == 0u ? 0x00u : 0x34u, 0xEAu, channels[channel].frequency, 0xFFu,
                0x3Eu, channel == 0u ? 0x86u : 0x80u, 0xEAu, channels[channel].trigger, 0xFFu,
                0x18u, 0xFEu
            };
            gbb_instance *machine = load_program(program, sizeof(program));
            REQUIRE(machine != NULL);
            size_t count = 0u;
            (void)gbb_run_audio(machine, UINT64_C(4) * 140448u, frames, 4096u, &count);
            REQUIRE(count > 2000u);
            int low = 0, high = 0;
            for (size_t i = count / 2u; i < count; ++i) {
                if (frames[i].left < low) low = frames[i].left;
                if (frames[i].left > high) high = frames[i].left;
            }
            gbb_destroy(machine);
            const int swing = high - low;
            REQUIRE(volume == 0u ? swing == 0 : swing > previous);
            previous = swing;
        }
    }
    PASS();
}

/* Every channel at full scale reaches the mixer's extremes; each such machine must still save. */
static int audio_full_mix_state(const char *case_name) {
    /* Wave RAM is half $FF and half $00, so the wave channel visits both of its rails. */
    static const uint8_t program[] = {
        0x21u, 0x30u, 0xFFu, 0x06u, 0x08u, 0x3Eu, 0xFFu, 0x22u, 0x05u, 0x20u, 0xFCu,
        0x06u, 0x08u, 0xAFu, 0x22u, 0x05u, 0x20u, 0xFCu,
        0x3Eu, 0x77u, 0xE0u, 0x24u, 0x3Eu, 0xFFu, 0xE0u, 0x25u,
        0x3Eu, 0x80u, 0xE0u, 0x11u, 0xE0u, 0x16u, 0xE0u, 0x1Au,
        0x3Eu, 0xF0u, 0xE0u, 0x12u, 0xE0u, 0x17u, 0xE0u, 0x21u,
        0x3Eu, 0x20u, 0xE0u, 0x1Cu,
        0x3Eu, 0x34u, 0xE0u, 0x22u,
        0x3Eu, 0x00u, 0xE0u, 0x13u, 0x3Eu, 0x55u, 0xE0u, 0x18u, 0x3Eu, 0x21u, 0xE0u, 0x1Du,
        0x3Eu, 0x86u, 0xE0u, 0x14u, 0xE0u, 0x19u, 0xE0u, 0x1Eu,
        0x3Eu, 0x80u, 0xE0u, 0x23u,
        0x18u, 0xFEu
    };
    static gbb_audio_frame frames[64];
    /* The program is too long for the entry point, so jump past the cartridge header. */
    static uint8_t rom[32768];
    memcpy(rom + 0x100u, "\xC3\x50\x01", 3u);
    memcpy(rom + 0x150u, program, sizeof(program));
    fix_checksum(rom);
    gbb_instance *machine = NULL;
    size_t size = 0u;
    REQUIRE(gbb_create(GBB_PROFILE_DMG_CPU_B, &machine) == GBB_OK);
    REQUIRE(gbb_load_rom(machine, rom, sizeof(rom)) == GBB_OK);
    REQUIRE(gbb_state_size(machine, &size) == GBB_OK);
    uint8_t *state = malloc(size);
    REQUIRE(state != NULL);
    for (unsigned step = 0u; step < 200u; ++step) {
        size_t count = 0u;
        /* An odd half-dot budget moves the save point across the channel phases. */
        (void)gbb_run_audio(machine, UINT64_C(1009), frames, 64u, &count);
        REQUIRE(gbb_save_state(machine, state, size) == GBB_OK);
        REQUIRE(gbb_load_state(machine, state, size) == GBB_OK);
    }
    free(state);
    gbb_destroy(machine);
    PASS();
}

/* Pitch is measured from PCM produced by authored guest programs, against the hardware formulas. */
typedef enum { PITCH_DMG, PITCH_CGB, PITCH_CGB_DOUBLE, PITCH_MODES } pitch_mode;
typedef struct { uint8_t reg, value; } apu_write;

/* A nonzero retrigger_delay ends in a loop that retriggers channel 1 every 7 * delay + 10
 * machine cycles; otherwise the program ends in place. */
static gbb_instance *load_apu_guest(pitch_mode mode, const apu_write *writes, size_t count,
                                    unsigned retrigger_delay) {
    static uint8_t rom[32768];
    memset(rom, 0, sizeof(rom));
    memcpy(rom + 0x100u, "\xC3\x50\x01", 3u);
    rom[0x143] = mode == PITCH_DMG ? 0x00u : 0x80u;
    size_t at = 0x150u;
    if (mode == PITCH_CGB_DOUBLE) {
        /* Switch speed, then stay silent unless KEY1 confirms it. */
        static const uint8_t change[] = {0x3Eu, 0x01u, 0xE0u, 0x4Du, 0x3Eu, 0x30u, 0xE0u, 0x00u,
                                         0x10u, 0x00u, 0xF0u, 0x4Du, 0xCBu, 0x7Fu, 0x28u, 0xFEu};
        memcpy(rom + at, change, sizeof(change));
        at += sizeof(change);
    }
    for (size_t i = 0u; i < count; ++i) {
        rom[at++] = 0x3Eu; rom[at++] = writes[i].value;
        rom[at++] = 0xE0u; rom[at++] = writes[i].reg;
    }
    if (retrigger_delay != 0u) {
        const uint8_t loop[] = {0x01u, (uint8_t)retrigger_delay, (uint8_t)(retrigger_delay >> 8),
                                0x0Bu, 0x78u, 0xB1u, 0x20u, 0xFBu,
                                0x3Eu, 0x80u, 0xE0u, 0x14u, 0x18u, 0xF2u};
        memcpy(rom + at, loop, sizeof(loop));
    } else {
        rom[at++] = 0x18u; rom[at] = 0xFEu;
    }
    fix_checksum(rom);
    gbb_instance *machine = NULL;
    if (gbb_create(mode == PITCH_DMG ? GBB_PROFILE_DMG_CPU_B : GBB_PROFILE_CGB_CPU_E,
                   &machine) != GBB_OK ||
        gbb_load_rom(machine, rom, sizeof(rom)) != GBB_OK) {
        gbb_destroy(machine);
        return NULL;
    }
    return machine;
}

static gbb_instance *load_apu_writes(pitch_mode mode, const apu_write *writes, size_t count) {
    return load_apu_guest(mode, writes, count, 0u);
}

#define PITCH_FRAMES 36000u
/* Three quarters of a second from power-on, so every test tone has time for several cycles. */
static int capture_guest(pitch_mode mode, const apu_write *writes, size_t count,
                         unsigned retrigger_delay, int16_t *pcm) {
    static gbb_audio_frame frames[1024];
    gbb_instance *machine = load_apu_guest(mode, writes, count, retrigger_delay);
    if (machine == NULL) return 0;
    size_t have = 0u;
    while (have < PITCH_FRAMES) {
        size_t emitted = 0u;
        (void)gbb_run_audio(machine, UINT64_C(100000), frames, 1024u, &emitted);
        if (emitted == 0u) break;
        for (size_t i = 0u; i < emitted && have < PITCH_FRAMES; ++i) pcm[have++] = frames[i].left;
    }
    gbb_destroy(machine);
    return have == PITCH_FRAMES;
}

static int capture(pitch_mode mode, const apu_write *writes, size_t count, int16_t *pcm) {
    return capture_guest(mode, writes, count, 0u, pcm);
}

static int peak(const int16_t *pcm, size_t from, size_t to) {
    int value = 0;
    for (size_t i = from; i < to; ++i) {
        const int magnitude = pcm[i] < 0 ? -pcm[i] : pcm[i];
        if (magnitude > value) value = magnitude;
    }
    return value;
}

/* Rising crossings per second, with hysteresis so that step ringing is not counted. */
static double rising_hz(const int16_t *pcm, size_t from, size_t to) {
    const int threshold = peak(pcm, from, to) / 4;
    size_t first = 0u, last = 0u;
    unsigned crossings = 0u;
    int low = 0;
    for (size_t i = from; i < to; ++i) {
        if (pcm[i] < -threshold) low = 1;
        else if (low && pcm[i] > threshold) {
            low = 0;
            if (crossings++ == 0u) first = i;
            last = i;
        }
    }
    return crossings < 2u ? 0.0 : (double)(crossings - 1u) * 48000.0 / (double)(last - first);
}

static int near_hz(const char *what, pitch_mode mode, unsigned value, double got, double want) {
    if (got > want * 0.99 && got < want * 1.01) return 1;
    fprintf(stderr, "%s mode %d value %u: measured %.1f Hz, want %.1f Hz\n",
            what, (int)mode, value, got, want);
    return 0;
}

static int pitch_pulse(const char *case_name, unsigned channel) {
    static const unsigned values[] = {0u, 1024u, 1750u, 1923u, 2015u, 2040u};
    static int16_t pcm[PITCH_FRAMES];
    const uint8_t base = channel == 0u ? 0x10u : 0x15u;
    for (unsigned mode = 0u; mode < PITCH_MODES; ++mode) {
        for (unsigned i = 0u; i <= sizeof(values) / sizeof(values[0]); ++i) {
            /* The last row is the highest pitch, 131072 Hz: far above what 48 kHz can carry. */
            const int ultrasonic = i == sizeof(values) / sizeof(values[0]);
            const unsigned f = ultrasonic ? 2047u : values[i];
            const apu_write writes[] = {
                {0x24u, 0x77u}, {0x25u, 0xFFu}, {(uint8_t)(base + 1u), 0x80u},
                {(uint8_t)(base + 2u), 0xF0u}, {(uint8_t)(base + 3u), (uint8_t)f},
                {(uint8_t)(base + 4u), (uint8_t)(0x80u | (f >> 8))}
            };
            REQUIRE(capture((pitch_mode)mode, writes, 6u, pcm));
            /* The kernel places edges on 8 phases per sample, so the third harmonic still folds
             * to about 9 kHz; the tone must stay well under an audible one. */
            if (ultrasonic) REQUIRE(peak(pcm, PITCH_FRAMES / 2u, PITCH_FRAMES) < 7680 / 2);
            else REQUIRE(near_hz("pulse", (pitch_mode)mode, f,
                                 rising_hz(pcm, 4800u, PITCH_FRAMES), 131072.0 / (2048u - f)));
        }
    }
    PASS();
}

static int audio_pitch_wave(const char *case_name) {
    static const unsigned values[] = {0u, 1024u, 1750u, 1923u, 2015u, 2040u};
    static int16_t pcm[PITCH_FRAMES];
    for (unsigned mode = 0u; mode < PITCH_MODES; ++mode) {
        for (unsigned i = 0u; i < sizeof(values) / sizeof(values[0]); ++i) {
            const unsigned f = values[i];
            apu_write writes[32] = {{0x24u, 0x77u}, {0x25u, 0xFFu}, {0x1Au, 0x00u}};
            size_t count = 3u;
            /* One period of a square per pass through the 32 samples. */
            for (unsigned at = 0u; at < 16u; ++at)
                writes[count++] = (apu_write){(uint8_t)(0x30u + at), at < 8u ? 0xFFu : 0x00u};
            writes[count++] = (apu_write){0x1Au, 0x80u};
            writes[count++] = (apu_write){0x1Cu, 0x20u};
            writes[count++] = (apu_write){0x1Du, (uint8_t)f};
            writes[count++] = (apu_write){0x1Eu, (uint8_t)(0x80u | (f >> 8))};
            REQUIRE(capture((pitch_mode)mode, writes, count, pcm));
            REQUIRE(near_hz("wave", (pitch_mode)mode, f, rising_hz(pcm, 4800u, PITCH_FRAMES),
                            65536.0 / (2048u - f)));
        }
    }
    PASS();
}

static int audio_pitch_noise(const char *case_name) {
    static const struct { uint8_t polynomial; double lfsr_hz; } rows[] = {
        {0x69u, 4096.0}, {0x4Fu, 262144.0 / (7.0 * 16.0)}, {0x78u, 4096.0}, {0x6Cu, 1024.0}
    };
    static int16_t pcm[PITCH_FRAMES];
    for (unsigned mode = 0u; mode < PITCH_MODES; ++mode) {
        for (unsigned i = 0u; i < sizeof(rows) / sizeof(rows[0]); ++i) {
            const apu_write writes[] = {
                {0x24u, 0x77u}, {0x25u, 0xFFu}, {0x21u, 0xF0u},
                {0x22u, rows[i].polynomial}, {0x23u, 0x80u}
            };
            REQUIRE(capture((pitch_mode)mode, writes, 5u, pcm));
            /* The 127-step short sequence rises 32 times per period. */
            REQUIRE(near_hz("noise", (pitch_mode)mode, rows[i].polynomial,
                            rising_hz(pcm, 4800u, PITCH_FRAMES), rows[i].lfsr_hz * 32.0 / 127.0));
        }
    }
    PASS();
}

/* NR13/NR14 without a trigger take effect at the next period reload. */
static int audio_pitch_rewrite(const char *case_name) {
    static const apu_write writes[] = {
        {0x24u, 0x77u}, {0x25u, 0xFFu}, {0x11u, 0x80u}, {0x12u, 0xF0u},
        {0x13u, 0x00u}, {0x14u, 0x84u}, {0x13u, 0xD6u}, {0x14u, 0x06u}
    };
    static int16_t pcm[PITCH_FRAMES];
    for (unsigned mode = 0u; mode < PITCH_MODES; ++mode) {
        REQUIRE(capture((pitch_mode)mode, writes, sizeof(writes) / sizeof(writes[0]), pcm));
        REQUIRE(near_hz("rewrite", (pitch_mode)mode, 1750u, rising_hz(pcm, 4800u, PITCH_FRAMES),
                        131072.0 / (2048u - 1750u)));
    }
    PASS();
}

/* Sweep period 7 updates every 2625 samples; downward shift 3 takes 1920 to 1680 to 1470. */
static int audio_pitch_sweep(const char *case_name) {
    static const apu_write writes[] = {
        {0x24u, 0x77u}, {0x25u, 0xFFu}, {0x10u, 0x7Bu}, {0x11u, 0x80u}, {0x12u, 0xF0u},
        {0x13u, 0x80u}, {0x14u, 0x87u}
    };
    static const unsigned values[] = {1920u, 1680u, 1470u};
    static int16_t pcm[PITCH_FRAMES];
    for (unsigned mode = 0u; mode < PITCH_MODES; ++mode) {
        REQUIRE(capture((pitch_mode)mode, writes, sizeof(writes) / sizeof(writes[0]), pcm));
        size_t start = 0u;
        while (start < PITCH_FRAMES / 2u && pcm[start] < 1000 && pcm[start] > -1000) ++start;
        REQUIRE(start < PITCH_FRAMES / 2u);
        /* The first update falls 6 to 7 sweep clocks after the trigger. */
        for (unsigned step = 0u; step < 3u; ++step) {
            const size_t from = start + (step == 0u ? 50u : 2700u + (step - 1u) * 2625u);
            REQUIRE(near_hz("sweep", (pitch_mode)mode, values[step],
                            rising_hz(pcm, from, from + 2100u), 131072.0 / (2048u - values[step])));
        }
    }
    PASS();
}

/* A trigger reloads the period but leaves the duty step where it was. Retriggering every 3.5
 * steps therefore advances three steps each time, not the same first steps over and over. */
static int audio_trigger_phase(const char *case_name) {
    static const apu_write writes[] = {
        {0x24u, 0x77u}, {0x25u, 0xFFu}, {0x11u, 0x80u}, {0x12u, 0xF0u},
        {0x13u, 0x00u}, {0x14u, 0x80u}
    };
    static int16_t pcm[PITCH_FRAMES];
    for (unsigned mode = 0u; mode < PITCH_MODES; ++mode) {
        const unsigned delay = mode == PITCH_CGB_DOUBLE ? 2048u : 1024u;
        const double dots = (7.0 * delay + 10.0) * (mode == PITCH_CGB_DOUBLE ? 2.0 : 4.0);
        REQUIRE(capture_guest((pitch_mode)mode, writes, 6u, delay, pcm));
        REQUIRE(near_hz("retrigger", (pitch_mode)mode, delay, rising_hz(pcm, 4800u, PITCH_FRAMES),
                        4194304.0 * 3.0 / (8.0 * dots)));
    }
    PASS();
}

/* Frequency 100 with shift 7 sweeps by zero every 1/128 s; the rewrite must not restart the
 * running period, so the tone keeps its pitch. */
static int audio_sweep_period(const char *case_name) {
    static const apu_write writes[] = {
        {0x24u, 0x77u}, {0x25u, 0xFFu}, {0x10u, 0x17u}, {0x11u, 0x80u}, {0x12u, 0xF0u},
        {0x13u, 100u}, {0x14u, 0x80u}
    };
    static int16_t pcm[PITCH_FRAMES];
    for (unsigned mode = 0u; mode < PITCH_MODES; ++mode) {
        REQUIRE(capture((pitch_mode)mode, writes, 7u, pcm));
        REQUIRE(near_hz("sweep period", (pitch_mode)mode, 100u,
                        rising_hz(pcm, 4800u, PITCH_FRAMES), 131072.0 / 1948.0));
    }
    PASS();
}

/* With shift 0 the sweep writes nothing back, but a period still checks 2 * frequency. */
static int audio_sweep_zero_shift(const char *case_name) {
    static int16_t pcm[PITCH_FRAMES];
    for (unsigned mode = 0u; mode < PITCH_MODES; ++mode) {
        for (unsigned f = 1023u; f <= 1024u; ++f) {
            const apu_write writes[] = {
                {0x24u, 0x77u}, {0x25u, 0xFFu}, {0x10u, 0x10u}, {0x11u, 0x80u}, {0x12u, 0xF0u},
                {0x13u, (uint8_t)f}, {0x14u, (uint8_t)(0x80u | (f >> 8))}
            };
            REQUIRE(capture((pitch_mode)mode, writes, 7u, pcm));
            const int level = peak(pcm, PITCH_FRAMES / 2u, PITCH_FRAMES);
            /* The integer high-pass can rest anywhere within 136 of zero. */
            REQUIRE(f == 1023u ? level > 3000 : level <= 136);
        }
    }
    PASS();
}

/* Pan Docs: the output capacitor keeps 0.999958 of its charge per dot on DMG and 0.998943 on
 * CGB, which is 0.99634 and 0.91173 per 48 kHz sample. */
static int audio_model_highpass(const char *case_name) {
    for (unsigned mode = 0u; mode < PITCH_MODES; ++mode) {
        gbb_instance *machine = load_apu_writes((pitch_mode)mode, NULL, 0u);
        REQUIRE(machine != NULL);
        int32_t step[64];
        gbb_audio_frame output[64] = {{0}};
        for (size_t i = 0; i < 64u; ++i) step[i] = 16384;
        gbb_test_audio_kernel(machine, step, step, 64u, output);
        double want = 1.0;
        for (unsigned i = 0u; i < 20u; ++i) want *= mode == PITCH_DMG ? 0.99634 : 0.91173;
        const double got = (double)output[40].left / output[20].left;
        printf("# mode %u decay over 20 samples %.4f, want %.4f\n", mode, got, want);
        REQUIRE(got > want - 0.005 && got < want + 0.005);
        gbb_destroy(machine);
    }
    PASS();
}

/* Pan Docs power-up values: NR50 $77 and NR51 $F3. */
static int audio_post_boot_routing(const char *case_name) {
    static const uint8_t program[] = {0xF0u, 0x24u, 0xF0u, 0x25u, 0x18u, 0xFEu};
    gbb_instance *machine = load_program(program, sizeof(program));
    REQUIRE(machine != NULL);
    gbb_test_bus_event events[32] = {{0}};
    gbb_test_observer_set(machine, events, 32u);
    (void)gbb_run(machine, 200u, NULL, 0u);
    unsigned nr50 = 0u, nr51 = 0u;
    for (size_t i = 0u; i < gbb_test_observer_count(machine); ++i) {
        if (events[i].address == 0xFF24u) nr50 = events[i].value;
        if (events[i].address == 0xFF25u) nr51 = events[i].value;
    }
    REQUIRE(nr50 == 0x77u && nr51 == 0xF3u);
    gbb_destroy(machine);
    PASS();
}

/* The late-DAC guest triggers channel 1 while NR12 is 0, then writes NR12 = $F3. The serialized
 * state at the same emulated time is the byte proof of whether that late write changed the channel:
 * the pre-fix pin is recorded from the unmodified core, and the behavior version is resolved from
 * this comparison. The two NOPs align the spin loop so the run consumes exactly 140448 half-dots. */
#define LATE_DAC_STATE_PIN UINT64_C(0xe5876244bd06a73d)
static int audio_late_dac_state_same_time(const char *case_name) {
    static const uint8_t program[] = {
        0x3Eu, 0x80u, 0xE0u, 0x26u,          /* NR52 on */
        0x3Eu, 0x77u, 0xE0u, 0x24u,          /* NR50 $77 */
        0x3Eu, 0xFFu, 0xE0u, 0x25u,          /* NR51 $FF */
        0x3Eu, 0x00u, 0xE0u, 0x13u,          /* NR13 = 0 */
        0xAFu, 0xE0u, 0x12u,                 /* NR12 = 0 (DAC off) */
        0x3Eu, 0x87u, 0xE0u, 0x14u,          /* NR14 trigger */
        0x3Eu, 0xF3u, 0xE0u, 0x12u,          /* NR12 = $F3 (DAC on after the trigger) */
        0x00u, 0x00u,                        /* align the spin loop to the exact budget */
        0x18u, 0xFEu
    };
    gbb_instance *machine = load_program(program, sizeof(program));
    REQUIRE(machine != NULL);
    static gbb_audio_frame frames[804];
    size_t count = 0u;
    const uint64_t elapsed = UINT64_C(140448);
    const gbb_run_result result = gbb_run_audio(machine, elapsed, frames, 804u, &count);
    REQUIRE(result.reason == GBB_STOP_BUDGET);
    REQUIRE(result.consumed_half_dots == elapsed);
    size_t size = 0u;
    REQUIRE(gbb_state_size(machine, &size) == GBB_OK);
    uint8_t *state = malloc(size);
    REQUIRE(state != NULL);
    REQUIRE(gbb_save_state(machine, state, size) == GBB_OK);
    uint64_t hash = UINT64_C(14695981039346656037);
    for (size_t i = 0u; i < size; ++i) {
        hash ^= state[i];
        hash *= UINT64_C(1099511628211);
    }
    free(state);
    gbb_destroy(machine);
    printf("# late-DAC serialized state digest (FNV-1a 64): %016llx\n",
           (unsigned long long)hash);
    REQUIRE(hash == LATE_DAC_STATE_PIN);
    PASS();
}

/* A DAC-on write after a trigger enables the triggered channel without re-triggering it. The
 * programs write the DAC-off envelope, trigger, then the DAC-on envelope; the measured pitch is
 * the formula the trigger left in place, so the late write cannot have reset the frequency. */
static int audio_late_dac_enable(const char *case_name) {
    static int16_t pcm[PITCH_FRAMES];
    static const apu_write pulse[] = {
        {0x24u, 0x77u}, {0x25u, 0xFFu}, {0x11u, 0x80u}, {0x13u, 0x00u},
        {0x12u, 0x00u}, {0x14u, 0x87u}, {0x12u, 0xF3u}
    };
    static const apu_write noise[] = {
        {0x24u, 0x77u}, {0x25u, 0xFFu}, {0x21u, 0x00u}, {0x22u, 0x69u},
        {0x23u, 0x80u}, {0x21u, 0xF3u}
    };
    for (unsigned mode = 0u; mode < PITCH_MODES; ++mode) {
        REQUIRE(capture((pitch_mode)mode, pulse, sizeof(pulse) / sizeof(pulse[0]), pcm));        REQUIRE(peak(pcm, 4800u, PITCH_FRAMES) > 2048);
        REQUIRE(near_hz("late pulse", (pitch_mode)mode, 1792u,
                        rising_hz(pcm, 4800u, PITCH_FRAMES), 131072.0 / (2048u - 1792u)));

        apu_write wave[32] = {{0x24u, 0x77u}, {0x25u, 0xFFu}};
        size_t count = 2u;
        /* One square period per 32 samples, so the pitch is visible in the wave output. */
        for (unsigned at = 0u; at < 16u; ++at)
            wave[count++] = (apu_write){(uint8_t)(0x30u + at), at < 8u ? 0xFFu : 0x00u};
        wave[count++] = (apu_write){0x1Au, 0x00u};
        wave[count++] = (apu_write){0x1Du, 0x00u};
        wave[count++] = (apu_write){0x1Eu, 0x87u};
        wave[count++] = (apu_write){0x1Au, 0x80u};
        wave[count++] = (apu_write){0x1Cu, 0x20u};
        REQUIRE(capture((pitch_mode)mode, wave, count, pcm));
        REQUIRE(peak(pcm, 4800u, PITCH_FRAMES) > 2048);
        REQUIRE(near_hz("late wave", (pitch_mode)mode, 1792u,
                        rising_hz(pcm, 4800u, PITCH_FRAMES), 65536.0 / (2048u - 1792u)));

        REQUIRE(capture((pitch_mode)mode, noise, sizeof(noise) / sizeof(noise[0]), pcm));
        REQUIRE(peak(pcm, 4800u, PITCH_FRAMES) > 2048);
    }
    PASS();
}

/* ---------- Deferred APU defect cases (Plan 38-06) ----------
 * Each defect is measured against the Pan Docs rule (pinned at
 * gbdev/pandocs 0191af06ac49661587dcde3d57a241a626b8df75) in Hz or in emulated
 * half-dots, never against the previous build's output. */

static void emit_guest_write(uint8_t *program, size_t *length, uint8_t reg,
                             uint8_t value) {
    program[(*length)++] = 0x3Eu;
    program[(*length)++] = value;
    program[(*length)++] = 0xE0u;
    program[(*length)++] = reg;
}

/* Place a long guest program after the cartridge header so its bytes never become
 * header fields. The jump costs 32 half-dots and is part of the alignment budget. */
static gbb_instance *load_guest_program(const uint8_t *program, size_t length) {
    uint8_t *rom = calloc(1u, 32768u);
    if (rom == NULL || length > 32768u - 0x150u) { free(rom); return NULL; }
    rom[0x100u] = 0xC3u;
    rom[0x101u] = 0x50u;
    rom[0x102u] = 0x01u;
    memcpy(rom + 0x150u, program, length);
    fix_checksum(rom);
    gbb_instance *machine = NULL;
    if (gbb_create(GBB_PROFILE_DMG_CPU_B, &machine) != GBB_OK ||
        gbb_load_rom(machine, rom, 32768u) != GBB_OK) {
        gbb_destroy(machine);
        machine = NULL;
    }
    free(rom);
    return machine;
}

static gbb_instance *load_program_observed(const uint8_t *program, size_t length,
                                           gbb_test_bus_event *events,
                                           size_t capacity) {
    gbb_instance *machine = load_guest_program(program, length);
    if (machine != NULL) gbb_test_observer_set(machine, events, capacity);
    return machine;
}

static int capture_machine(gbb_instance *machine, int16_t *pcm, size_t want) {
    static gbb_audio_frame frames[1024];
    size_t have = 0u;
    while (have < want) {
        size_t emitted = 0u;
        (void)gbb_run_audio(machine, UINT64_C(100000), frames, 1024u, &emitted);
        if (emitted == 0u) break;
        for (size_t i = 0u; i < emitted && have < want; ++i) pcm[have++] = frames[i].left;
    }
    return have == want;
}

static int capture_program(const uint8_t *program, size_t length, int16_t *pcm,
                           size_t want) {
    gbb_instance *machine = load_guest_program(program, length);
    if (machine == NULL) return 0;
    const int ok = capture_machine(machine, pcm, want);
    gbb_destroy(machine);
    return ok;
}

static int window_swing(const int16_t *pcm, size_t from, size_t to) {
    int low = 0, high = 0;
    for (size_t i = from; i < to; ++i) {
        if (pcm[i] < low) low = pcm[i];
        if (pcm[i] > high) high = pcm[i];
    }
    return high - low;
}

/* Last index whose preceding 32 samples still carry audible AC content. A stopped
 * channel's high-pass tail is nearly constant across 32 samples, so this is the
 * last non-zero AC sample rather than the last non-zero DC residue. */
static size_t last_active_sample(const int16_t *pcm, size_t from, size_t to) {
    const size_t span = 32u;
    size_t last = from;
    for (size_t i = from; i + span <= to; ++i)
        if (window_swing(pcm, i, i + span) > 1024) last = i + span;
    return last;
}

static size_t sample_of_half_dot(uint64_t half_dots) {
    return (size_t)((half_dots * UINT64_C(48000)) / UINT64_C(8388608));
}

/* A sweep overflow disables channel 1 while its DAC stays on. A later NR12 DAC-on write is not a
 * 0->1 DAC edge, so it must not restart the channel: the output stays silent after the overflow.
 * The pre-fix predicate (timer != 0 and length not expired) restarted it, producing a short blip.
 * The channel does play between the trigger and the first sweep tick, so the silence is not
 * trivially true. Frequency 1024 with shift 1 overflows on the first tick: 1024 -> 1536, then
 * 1536 + 768 > 2047. The delay loop keeps the late write well past the step-2 and step-6 ticks. */
static int audio_sweep_overflow_dac_on(const char *case_name) {
    static int16_t pcm[1200];
    uint8_t program[96];
    size_t length = 0u;
    const uint8_t setup[] = {0x26u, 0x24u, 0x25u, 0x10u, 0x11u, 0x13u, 0x12u, 0x14u};
    const uint8_t values[] = {0x80u, 0x77u, 0x11u, 0x11u, 0x80u, 0x00u, 0xF3u, 0x84u};
    for (size_t i = 0u; i < sizeof(setup); ++i)
        emit_guest_write(program, &length, setup[i], values[i]);
    /* Delay about 112000 half-dots, past the step-2 (~32768) and step-6 (~98304) sweep ticks. */
    program[length++] = 0x01u; /* LD BC,$07D0 */
    program[length++] = 0xD0u;
    program[length++] = 0x07u;
    program[length++] = 0x0Bu; /* DEC BC */
    program[length++] = 0x78u; /* LD A,B */
    program[length++] = 0xB1u; /* OR C */
    program[length++] = 0x20u; /* JR NZ,-5 */
    program[length++] = 0xFBu;
    emit_guest_write(program, &length, 0x12u, 0xF3u); /* late DAC-on write: not a 0->1 edge */
    program[length++] = 0x18u;
    program[length++] = 0xFEu;
    REQUIRE(capture_program(program, length, pcm, 1200u));
    /* The triggered channel is audible before the overflow... */
    REQUIRE(window_swing(pcm, 20u, 150u) > 1024);
    /* ...and silent after the late DAC-on write restarted nothing. */
    REQUIRE(window_swing(pcm, 700u, 1100u) < 1024);
    PASS();
}

/* Pan Docs: extra length clocking decrements the counter when NRx4 is written with
 * the length-enable edge while the frame sequencer's next step does not clock length.
 * One length clock is two sequencer steps = 32768 half-dots. The extra-clock guest
 * writes the edge during step 1 (the upcoming step 1 is odd, so the next step does not
 * clock length) with length 4; the control writes during step 0 (the upcoming step 0
 * is even, so the next step clocks length) with one more loaded length (5), so the two
 * stops differ by exactly one length clock. */
static int audio_dmg_length_clock(const char *case_name) {
    static int16_t extra[1200], control[1200];
    uint8_t extra_program[4096], control_program[64];
    size_t extra_length = 0u, control_length = 0u;
    const uint8_t base[] = {0x26u, 0x24u, 0x25u, 0x11u, 0x12u, 0x13u, 0x14u};
    /* Extra-clock guest: length 4, edge written while the upcoming sequencer step
     * is 1 (odd, so the next step does not clock length) -> the extra clock applies.
     * The delay is 1800 NOPs, landing near 14712 half-dots inside step 1. */
    const uint8_t extra_values[] = {0x80u, 0x77u, 0x11u, 0xBCu, 0x70u, 0xDFu, 0x87u};
    for (size_t i = 0u; i < sizeof(base); ++i)
        emit_guest_write(extra_program, &extra_length, base[i], extra_values[i]);
    for (unsigned i = 0u; i < 1800u; ++i) extra_program[extra_length++] = 0x00u;
    emit_guest_write(extra_program, &extra_length, 0x14u, 0x47u);
    extra_program[extra_length++] = 0x18u;
    extra_program[extra_length++] = 0xFEu;

    /* Control: length 5, edge written while the upcoming step is 0 (even, so the
     * next step clocks length) -> no extra clock. One more loaded count compensates
     * the one-step earlier write phase, so the stops differ by exactly one clock. */
    const uint8_t control_values[] = {0x80u, 0x77u, 0x11u, 0xBBu, 0x70u, 0xDFu, 0x87u};
    for (size_t i = 0u; i < sizeof(base); ++i)
        emit_guest_write(control_program, &control_length, base[i], control_values[i]);
    emit_guest_write(control_program, &control_length, 0x14u, 0x47u);
    control_program[control_length++] = 0x18u;
    control_program[control_length++] = 0xFEu;

    REQUIRE(capture_program(extra_program, extra_length, extra, 1200u));
    REQUIRE(capture_program(control_program, control_length, control, 1200u));

    /* Sequencer steps are 16384 half-dots. Extra stops mid-step 6 (109056
     * half-dots, sample 624); control mid-step 8 (141824, sample 812). */
    REQUIRE(window_swing(extra, 400u, 550u) > 4096);
    REQUIRE(window_swing(extra, 700u, 780u) < 1024);
    REQUIRE(window_swing(control, 700u, 780u) > 4096);
    REQUIRE(window_swing(control, 900u, 980u) < 1024);
    const size_t extra_last = last_active_sample(extra, 20u, 1200u);
    const size_t control_last = last_active_sample(control, 20u, 1200u);
    /* One length clock is two sequencer steps = 32768 half-dots ~= 188 samples. */
    REQUIRE(control_last > extra_last);
    REQUIRE(control_last - extra_last > 150u);
    REQUIRE(control_last - extra_last < 230u);
    PASS();
}

/* Pan Docs: (re)triggering CH3 does not refresh the sample buffer, so the previous
 * sample is emitted first and the first wave-table nibble waits for the waveform to
 * loop. At power-on the buffer is a digital 0, which maps to a negative wave sample;
 * the first nibble (15) maps positive. */
static int audio_wave_first_sample(const char *case_name) {
    uint8_t program[256];
    size_t length = 0u;
    emit_guest_write(program, &length, 0x26u, 0x80u);
    emit_guest_write(program, &length, 0x24u, 0x77u);
    emit_guest_write(program, &length, 0x25u, 0x44u); /* wave on both sides */
    for (uint8_t i = 0u; i < 16u; ++i)
        emit_guest_write(program, &length, (uint8_t)(0x30u + i),
                         i < 2u ? 0xF0u : 0x00u); /* nibble 0 and 2 are 15 */
    emit_guest_write(program, &length, 0x1Au, 0x80u);
    emit_guest_write(program, &length, 0x1Bu, 0x00u);
    emit_guest_write(program, &length, 0x1Cu, 0x20u);
    emit_guest_write(program, &length, 0x1Du, 0x00u);
    emit_guest_write(program, &length, 0x1Eu, 0x80u);
    program[length++] = 0x18u;
    program[length++] = 0xFEu;

    static gbb_test_bus_event events[64];
    gbb_instance *machine = load_program_observed(program, length, events, 64u);
    REQUIRE(machine != NULL);
    static int16_t pcm[800];
    REQUIRE(capture_machine(machine, pcm, 800u));
    uint64_t trigger_time = UINT64_MAX;
    for (size_t i = 0u; i < gbb_test_observer_count(machine); ++i)
        if (events[i].address == 0xFF1Eu && events[i].access == 2u &&
            events[i].value == 0x80u)
            trigger_time = events[i].time_half_dots;
    gbb_destroy(machine);
    REQUIRE(trigger_time != UINT64_MAX);
    const size_t trigger = sample_of_half_dot(trigger_time);
    REQUIRE(trigger + 200u < 800u);

    int low = 0, high = 0;
    for (size_t i = trigger + 1u; i < trigger + 40u; ++i) {
        if (pcm[i] < low) low = pcm[i];
        if (pcm[i] > high) high = pcm[i];
    }
    /* The held digital 0 is a negative step; sample 0 (nibble 0 = 15) would be positive. */
    REQUIRE(low < -2000);
    REQUIRE(high < 1000);
    size_t first_positive = 0u;
    for (size_t i = trigger; i < trigger + 200u; ++i)
        if (pcm[i] > 1000) { first_positive = i; break; }
    /* Nibble 2 arrives after two sample periods (2 * 8192 half-dots ~= 94 samples). */
    REQUIRE(first_positive >= trigger + 80u);
    REQUIRE(first_positive <= trigger + 130u);
    PASS();
}

/* Pan Docs: a noise clock shift of 14 or 15 leaves the LFSR unclocked. With a
 * constant LFSR the output is a DC level that the high-pass removes, so there are
 * no rising crossings after settling. A shift-14/15 core that still clocks the LFSR
 * toggles at 32 Hz / 16 Hz and produces crossings within a two-second capture. */
static int audio_noise_shift_14_15(const char *case_name) {
    static int16_t pcm[96000];
    static const uint8_t shifts[] = {0xE0u, 0xF0u}; /* shift 14, 15; divisor 0 */
    for (size_t i = 0u; i < sizeof(shifts); ++i) {
        uint8_t program[64];
        size_t length = 0u;
        emit_guest_write(program, &length, 0x26u, 0x80u);
        emit_guest_write(program, &length, 0x24u, 0x77u);
        emit_guest_write(program, &length, 0x25u, 0x88u);
        emit_guest_write(program, &length, 0x21u, 0xF0u);
        emit_guest_write(program, &length, 0x22u, shifts[i]);
        emit_guest_write(program, &length, 0x23u, 0x80u);
        program[length++] = 0x18u;
        program[length++] = 0xFEu;
        REQUIRE(capture_program(program, length, pcm, 96000u));
        REQUIRE(rising_hz(pcm, 4800u, 96000u) == 0.0);
        /* The high-pass rounds to a small constant DC floor; no AC remains. */
        REQUIRE(peak(pcm, 4800u, 96000u) < 512);
    }
    PASS();
}

/* Pan Docs' consistent manual envelope rule: with the envelope in increase mode and
 * period zero, writing NRx2 with period zero increments the volume by one. A DAC-off
 * write disables the channel immediately. */
static int audio_envelope_zombie(const char *case_name) {
    uint8_t program[8192];
    size_t length = 0u;
    emit_guest_write(program, &length, 0x26u, 0x80u);
    emit_guest_write(program, &length, 0x24u, 0x77u);
    emit_guest_write(program, &length, 0x25u, 0x11u);
    emit_guest_write(program, &length, 0x11u, 0x80u);
    emit_guest_write(program, &length, 0x12u, 0x88u); /* volume 8, increase, period 0 */
    emit_guest_write(program, &length, 0x13u, 0xDFu);
    emit_guest_write(program, &length, 0x14u, 0x87u); /* trigger, 2015 */
    for (unsigned i = 0u; i < 2000u; ++i) program[length++] = 0x00u;
    emit_guest_write(program, &length, 0x12u, 0x08u); /* manual increment */
    for (unsigned i = 0u; i < 6000u; ++i) program[length++] = 0x00u;
    emit_guest_write(program, &length, 0x12u, 0x00u); /* DAC off */
    program[length++] = 0x18u;
    program[length++] = 0xFEu;

    static gbb_test_bus_event events[64];
    gbb_instance *machine = load_program_observed(program, length, events, 64u);
    REQUIRE(machine != NULL);
    static int16_t pcm[2400];
    REQUIRE(capture_machine(machine, pcm, 2400u));
    uint64_t increment_time = UINT64_MAX, disable_time = UINT64_MAX;
    for (size_t i = 0u; i < gbb_test_observer_count(machine); ++i) {
        if (events[i].address != 0xFF12u || events[i].access != 2u) continue;
        if (events[i].value == 0x08u) increment_time = events[i].time_half_dots;
        if (events[i].value == 0x00u) disable_time = events[i].time_half_dots;
    }
    gbb_destroy(machine);
    REQUIRE(increment_time != UINT64_MAX && disable_time != UINT64_MAX);
    const size_t inc = sample_of_half_dot(increment_time);
    const size_t off = sample_of_half_dot(disable_time);
    REQUIRE(inc > 40u && inc + 250u < off && off + 1600u < 2400u);
    const int before = window_swing(pcm, inc - 40u, inc - 5u);
    const int after = window_swing(pcm, inc + 20u, inc + 160u);
    printf("# zombie envelope swing before=%d after=%d\n", before, after);
    REQUIRE(before > 6000);
    REQUIRE(after > before);   /* one volume step louder */
    REQUIRE(after > 7000);
    const int silent = window_swing(pcm, off + 1200u, off + 1500u);
    REQUIRE(silent < 500);     /* a DAC-off channel adds exactly zero */
    int max_mag = 0;
    for (size_t i = 0u; i < 2400u; ++i) {
        const int mag = pcm[i] < 0 ? -pcm[i] : pcm[i];
        if (mag > max_mag) max_mag = mag;
    }
    REQUIRE(max_mag < INT16_MAX); /* no sustained clipping */
    PASS();
}

/* Same-emulated-time serialized-state proof. Each guest exercises one changed path
 * to exactly 140448 half-dots; a per-case FNV-1a hash of the native state decides
 * whether a serialized field's evolution changed and a behavior bump is required. */
#define DEFERRED_STATE_PIN_LENGTH UINT64_C(0xe06fcd3caa71a4e9)
#define DEFERRED_STATE_PIN_WAVE UINT64_C(0xe3e53c460e64fe75)
#define DEFERRED_STATE_PIN_NOISE UINT64_C(0x9425f30202e353ee)
#define DEFERRED_STATE_PIN_ENVELOPE UINT64_C(0xa8e91a9cc2ea76dd)

static int deferred_state_hash(const uint8_t *program, size_t length,
                               uint64_t *out) {
    gbb_instance *machine = load_guest_program(program, length);
    if (machine == NULL) return 0;
    static gbb_audio_frame frames[804];
    size_t count = 0u;
    const uint64_t elapsed = UINT64_C(140448);
    const gbb_run_result result = gbb_run_audio(machine, elapsed, frames, 804u, &count);
    int ok = result.reason == GBB_STOP_BUDGET && result.consumed_half_dots == elapsed;
    size_t size = 0u;
    if (ok) ok = gbb_state_size(machine, &size) == GBB_OK;
    uint8_t *state = ok ? malloc(size) : NULL;
    if (ok) ok = state != NULL && gbb_save_state(machine, state, size) == GBB_OK;
    uint64_t hash = UINT64_C(14695981039346656037);
    if (ok)
        for (size_t i = 0u; i < size; ++i) {
            hash ^= state[i];
            hash *= UINT64_C(1099511628211);
        }
    free(state);
    gbb_destroy(machine);
    if (ok) *out = hash;
    return ok;
}

static int audio_deferred_state_same_time(const char *case_name) {
    uint8_t length_program[2048], wave_program[256], noise_program[64], envelope_program[64];
    size_t length_length = 0u, wave_length = 0u, noise_length = 0u, envelope_length = 0u;
    uint64_t hash = 0u;

    /* Length: a 60-count channel still playing at the sample time; the extra clock
     * leaves it one lower after the fix. */
    const uint8_t length_regs[] = {0x26u, 0x24u, 0x25u, 0x11u, 0x12u, 0x13u, 0x14u};
    const uint8_t length_values[] = {0x80u, 0x77u, 0x11u, 0x84u, 0xF0u, 0x00u, 0x80u};
    for (size_t i = 0u; i < sizeof(length_regs); ++i)
        emit_guest_write(length_program, &length_length, length_regs[i], length_values[i]);
    for (unsigned i = 0u; i < 1800u; ++i) length_program[length_length++] = 0x00u;
    emit_guest_write(length_program, &length_length, 0x14u, 0x40u);
    length_program[length_length++] = 0x00u;
    length_program[length_length++] = 0x18u;
    length_program[length_length++] = 0xFEu;
    REQUIRE(deferred_state_hash(length_program, length_length, &hash));
    printf("# deferred state length: %016llx\n", (unsigned long long)hash);
    REQUIRE(hash == DEFERRED_STATE_PIN_LENGTH);

    /* Wave: the held sample buffer is serialized; a DMG direct-RAM core leaves it 0. */
    emit_guest_write(wave_program, &wave_length, 0x26u, 0x80u);
    emit_guest_write(wave_program, &wave_length, 0x24u, 0x77u);
    emit_guest_write(wave_program, &wave_length, 0x25u, 0x44u);
    for (uint8_t i = 0u; i < 16u; ++i)
        emit_guest_write(wave_program, &wave_length, (uint8_t)(0x30u + i), 0xFFu);
    emit_guest_write(wave_program, &wave_length, 0x1Au, 0x80u);
    emit_guest_write(wave_program, &wave_length, 0x1Bu, 0x00u);
    emit_guest_write(wave_program, &wave_length, 0x1Cu, 0x20u);
    emit_guest_write(wave_program, &wave_length, 0x1Du, 0x00u);
    emit_guest_write(wave_program, &wave_length, 0x1Eu, 0x80u);
    wave_program[wave_length++] = 0x00u;
    wave_program[wave_length++] = 0x00u;
    wave_program[wave_length++] = 0x18u;
    wave_program[wave_length++] = 0xFEu;
    REQUIRE(deferred_state_hash(wave_program, wave_length, &hash));
    printf("# deferred state wave: %016llx\n", (unsigned long long)hash);
    REQUIRE(hash == DEFERRED_STATE_PIN_WAVE);

    /* Noise: shift 15, so the LFSR receives no clocks after the fix. */
    emit_guest_write(noise_program, &noise_length, 0x26u, 0x80u);
    emit_guest_write(noise_program, &noise_length, 0x24u, 0x77u);
    emit_guest_write(noise_program, &noise_length, 0x25u, 0x88u);
    emit_guest_write(noise_program, &noise_length, 0x21u, 0xF0u);
    emit_guest_write(noise_program, &noise_length, 0x22u, 0xF0u);
    emit_guest_write(noise_program, &noise_length, 0x23u, 0x80u);
    noise_program[noise_length++] = 0x00u;
    noise_program[noise_length++] = 0x00u;
    noise_program[noise_length++] = 0x18u;
    noise_program[noise_length++] = 0xFEu;
    REQUIRE(deferred_state_hash(noise_program, noise_length, &hash));
    printf("# deferred state noise: %016llx\n", (unsigned long long)hash);
    REQUIRE(hash == DEFERRED_STATE_PIN_NOISE);

    /* Envelope: the manual increment changes the serialized volume at this time. */
    emit_guest_write(envelope_program, &envelope_length, 0x26u, 0x80u);
    emit_guest_write(envelope_program, &envelope_length, 0x24u, 0x77u);
    emit_guest_write(envelope_program, &envelope_length, 0x25u, 0x11u);
    emit_guest_write(envelope_program, &envelope_length, 0x11u, 0x80u);
    emit_guest_write(envelope_program, &envelope_length, 0x12u, 0x88u);
    emit_guest_write(envelope_program, &envelope_length, 0x13u, 0x00u);
    emit_guest_write(envelope_program, &envelope_length, 0x14u, 0x87u);
    emit_guest_write(envelope_program, &envelope_length, 0x12u, 0x08u);
    envelope_program[envelope_length++] = 0x00u;
    envelope_program[envelope_length++] = 0x18u;
    envelope_program[envelope_length++] = 0xFEu;
    REQUIRE(deferred_state_hash(envelope_program, envelope_length, &hash));
    printf("# deferred state envelope: %016llx\n", (unsigned long long)hash);
    REQUIRE(hash == DEFERRED_STATE_PIN_ENVELOPE);
    PASS();
}

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    const char *case_name = argv[1];
    puts("1..1");
    if (strcmp(case_name, "audio_tracer") == 0) return audio_tracer(case_name);
    if (strcmp(case_name, "audio_capacity") == 0) return audio_capacity(case_name);
    if (strcmp(case_name, "audio_signal") == 0) return audio_signal(case_name);
    if (strcmp(case_name, "audio_fractional_edges") == 0) return audio_fractional_edges(case_name);
    if (strcmp(case_name, "audio_boundary_edges") == 0) return audio_boundary_edges(case_name);
    if (strcmp(case_name, "audio_partition") == 0) return audio_partition(case_name);
    if (strcmp(case_name, "audio_filter") == 0) return audio_filter(case_name);
    if (strcmp(case_name, "audio_rounding") == 0) return audio_rounding(case_name);
    if (strcmp(case_name, "audio_saturation") == 0) return audio_saturation(case_name);
    if (strcmp(case_name, "audio_api_edges") == 0) return audio_api_edges(case_name);
    if (strcmp(case_name, "audio_volume") == 0) return audio_volume(case_name);
    if (strcmp(case_name, "audio_full_mix_state") == 0) return audio_full_mix_state(case_name);
    if (strcmp(case_name, "audio_trigger_phase") == 0) return audio_trigger_phase(case_name);
    if (strcmp(case_name, "audio_sweep_period") == 0) return audio_sweep_period(case_name);
    if (strcmp(case_name, "audio_sweep_zero_shift") == 0) return audio_sweep_zero_shift(case_name);
    if (strcmp(case_name, "audio_model_highpass") == 0) return audio_model_highpass(case_name);
    if (strcmp(case_name, "audio_post_boot_routing") == 0) return audio_post_boot_routing(case_name);
    if (strcmp(case_name, "audio_late_dac_state_same_time") == 0)
        return audio_late_dac_state_same_time(case_name);
    if (strcmp(case_name, "audio_late_dac_enable") == 0) return audio_late_dac_enable(case_name);
    if (strcmp(case_name, "audio_sweep_overflow_dac_on") == 0)
        return audio_sweep_overflow_dac_on(case_name);
    if (strcmp(case_name, "audio_dmg_length_clock") == 0) return audio_dmg_length_clock(case_name);
    if (strcmp(case_name, "audio_wave_first_sample") == 0) return audio_wave_first_sample(case_name);
    if (strcmp(case_name, "audio_noise_shift_14_15") == 0) return audio_noise_shift_14_15(case_name);
    if (strcmp(case_name, "audio_envelope_zombie") == 0) return audio_envelope_zombie(case_name);
    if (strcmp(case_name, "audio_deferred_state_same_time") == 0)
        return audio_deferred_state_same_time(case_name);
    if (strcmp(case_name, "audio_pitch_pulse1") == 0) return pitch_pulse(case_name, 0u);
    if (strcmp(case_name, "audio_pitch_pulse2") == 0) return pitch_pulse(case_name, 1u);
    if (strcmp(case_name, "audio_pitch_wave") == 0) return audio_pitch_wave(case_name);
    if (strcmp(case_name, "audio_pitch_noise") == 0) return audio_pitch_noise(case_name);
    if (strcmp(case_name, "audio_pitch_rewrite") == 0) return audio_pitch_rewrite(case_name);
    if (strcmp(case_name, "audio_pitch_sweep") == 0) return audio_pitch_sweep(case_name);
    return 2;
}
