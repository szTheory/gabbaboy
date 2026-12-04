/* Bounded DMG runner for the four admitted Phase 25 PPU timing fixtures. */
#include "gabbaboy/gabbaboy.h"

#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define ROM_BYTES 32768u
#define MARKER_START 0x0150u

typedef struct {
    const char *id;
    uint64_t max_half_dots;
} ppu_case;

typedef struct {
    int executed;
    const char *outcome;
    const char *reason;
    uint64_t consumed_half_dots;
    int has_registers;
    uint8_t registers[6];
} ppu_result;

static const ppu_case cases[] = {
    {"mooneye:acceptance/ppu/intr_2_mode3_timing.s", UINT64_C(1123584)},
    {"mooneye:acceptance/ppu/intr_2_mode0_timing.s", UINT64_C(1123584)},
    {"mooneye:acceptance/ppu/hblank_ly_scx_timing-GS.s", UINT64_C(11235840)},
    {"mooneye:acceptance/ppu/intr_2_mode0_timing_sprites.s", UINT64_C(56179200)},
};

extern void gbb_test_cpu_snapshot(const gbb_instance *, gbb_trace_record *);

static const ppu_case *find_case(const char *id) {
    for (size_t i = 0u; i < sizeof(cases) / sizeof(cases[0]); ++i) {
        if (strcmp(id, cases[i].id) == 0) return &cases[i];
    }
    return NULL;
}

static void emit_result(const ppu_result *result) {
    printf("{\"schema_version\":1,\"executed\":%s,\"outcome\":\"%s\","
           "\"reason\":\"%s\",\"consumed_half_dots\":%" PRIu64 ",\"registers\":",
           result->executed ? "true" : "false", result->outcome, result->reason,
           result->consumed_half_dots);
    if (result->has_registers) {
        printf("[%u,%u,%u,%u,%u,%u]",
               (unsigned)result->registers[0], (unsigned)result->registers[1],
               (unsigned)result->registers[2], (unsigned)result->registers[3],
               (unsigned)result->registers[4], (unsigned)result->registers[5]);
    } else {
        fputs("null", stdout);
    }
    fputs("}\n", stdout);
    (void)fflush(stdout);
}

static int finish(ppu_result *result, const char *outcome, const char *reason,
                  int exit_code) {
    result->outcome = outcome;
    result->reason = reason;
    emit_result(result);
    return exit_code;
}

static int read_rom(const char *path, uint8_t rom[ROM_BYTES]) {
    FILE *file = fopen(path, "rb");
    if (file == NULL) return 0;
    const size_t count = fread(rom, 1u, ROM_BYTES, file);
    const int failed = ferror(file);
    const int extra = fgetc(file);
    const int close_error = fclose(file);
    return !failed && !close_error && count == ROM_BYTES && extra == EOF;
}

static int run_guest(const char *rom_path, const ppu_case *test_case) {
    static const uint8_t pass_signature[6] = {3u, 5u, 8u, 13u, 21u, 34u};
    static const uint8_t fail_signature[6] = {0x42u, 0x42u, 0x42u, 0x42u, 0x42u, 0x42u};
    uint8_t rom[ROM_BYTES];
    ppu_result result = {0, "invalid", "ROM file is missing or has invalid size", 0u, 0, {0}};
    gbb_instance *machine = NULL;

    if (!read_rom(rom_path, rom)) return finish(&result, "missing", "ROM file is missing or has invalid size", 2);
    if (gbb_create(GBB_PROFILE_DMG_CPU_B, &machine) != GBB_OK || machine == NULL) {
        gbb_destroy(machine);
        return finish(&result, "invalid", "DMG-CPU-B instance could not be created", 2);
    }
    if (gbb_load_rom(machine, rom, sizeof(rom)) != GBB_OK) {
        gbb_destroy(machine);
        return finish(&result, "invalid", "ROM was rejected by the DMG-CPU-B loader", 2);
    }
    gbb_info info = {0};
    info.struct_size = GBB_INFO_SIZE_V1;
    if (gbb_get_info(machine, &info) != GBB_OK || info.profile != GBB_PROFILE_DMG_CPU_B) {
        gbb_destroy(machine);
        return finish(&result, "wrong_model", "loaded instance is not DMG-CPU-B", 2);
    }

    /* This event is flushed before guest stepping so the parent can distinguish an
     * execution timeout from a launch failure without trusting the exit code alone. */
    fputs("{\"event\":\"entered\"}\n", stdout);
    (void)fflush(stdout);
    result.executed = 1;

    while (result.consumed_half_dots < test_case->max_half_dots) {
        gbb_trace_record trace = {0};
        const uint64_t remaining = test_case->max_half_dots - result.consumed_half_dots;
        const gbb_run_result run = gbb_run(machine, remaining, &trace, 1u);
        if (run.consumed_half_dots > remaining || run.trace_count > 1u) {
            gbb_destroy(machine);
            return finish(&result, "invalid", "core exceeded the fixed runner bound", 2);
        }
        result.consumed_half_dots += run.consumed_half_dots;

        if (run.trace_count == 1u && trace.pc >= MARKER_START &&
            trace.opcode_size == 1u && trace.opcode[0] == 0x40u) {
            gbb_trace_record snapshot = {0};
            gbb_test_cpu_snapshot(machine, &snapshot);
            result.has_registers = 1;
            result.registers[0] = snapshot.b;
            result.registers[1] = snapshot.c;
            result.registers[2] = snapshot.d;
            result.registers[3] = snapshot.e;
            result.registers[4] = snapshot.h;
            result.registers[5] = snapshot.l;
            const int passed = memcmp(result.registers, pass_signature, sizeof(pass_signature)) == 0;
            const int failed = memcmp(result.registers, fail_signature, sizeof(fail_signature)) == 0;
            gbb_destroy(machine);
            if (passed) return finish(&result, "pass", "first LD B,B marker matched the source pass signature", 0);
            if (failed) return finish(&result, "fail", "first LD B,B marker reported the source failure signature", 1);
            return finish(&result, "fail", "first LD B,B marker had an unexpected register signature", 1);
        }

        if (run.reason == GBB_STOP_TRACE_FULL || run.reason == GBB_STOP_BUDGET ||
            run.reason == GBB_STOP_HALTED_IDLE || run.reason == GBB_STOP_STOPPED) {
            if (run.reason == GBB_STOP_TRACE_FULL &&
                (run.trace_count != 1u || run.consumed_half_dots == 0u)) {
                gbb_destroy(machine);
                return finish(&result, "invalid", "trace stopped without one executed instruction", 2);
            }
            if (run.consumed_half_dots == 0u) break;
            continue;
        }

        gbb_destroy(machine);
        return finish(&result, "fail", "guest stopped before its first result marker", 1);
    }

    gbb_destroy(machine);
    return finish(&result, "timeout", "first result marker was absent within the half-dot cap", 1);
}

int main(int argc, char **argv) {
    if (argc != 5 || strcmp(argv[1], "--case") != 0 || strcmp(argv[3], "--rom") != 0 ||
        argv[4][0] == '\0' || strlen(argv[4]) > 1024u) {
        fputs("usage: test_ppu_corpus --case <fixed-mooneye-id> --rom <bounded-rom-path>\n", stderr);
        return 2;
    }
    const ppu_case *test_case = find_case(argv[2]);
    if (test_case == NULL) {
        ppu_result result = {0, "invalid", "case ID is not in the fixed four-case set", 0u, 0, {0}};
        return finish(&result, "invalid", result.reason, 2);
    }
    return run_guest(argv[4], test_case);
}
