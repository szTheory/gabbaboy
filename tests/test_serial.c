#include "gabbaboy/gabbaboy.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define REQUIRE(x) do { if (!(x)) { printf("not ok 1 - %s\n", #x); fflush(stdout); fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #x); return 1; } } while (0)
#define PASS(name) do { printf("ok 1 - %s\n", name); return 0; } while (0)

static void fix_checksum(uint8_t *rom) {
    uint8_t sum = 0;
    for (size_t i = 0x134; i <= 0x14C; ++i) sum = (uint8_t)(sum - rom[i] - 1u);
    rom[0x14D] = sum;
}

static gbb_instance *load_program(const uint8_t *program, size_t length) {
    uint8_t *rom = calloc(1, 32768);
    if (rom == NULL) return NULL;
    memcpy(rom + 0x100, program, length);
    fix_checksum(rom);
    gbb_instance *machine = NULL;
    if (gbb_create(GBB_PROFILE_DMG_CPU_B, &machine) != GBB_OK ||
        gbb_load_rom(machine, rom, 32768) != GBB_OK) {
        gbb_destroy(machine); machine = NULL;
    }
    free(rom);
    return machine;
}

static gbb_instance *load_long_program(const uint8_t *program, size_t length, size_t prefix) {
    uint8_t *rom = calloc(1, 32768);
    if (rom == NULL || prefix > length) { free(rom); return NULL; }
    memcpy(rom + 0x100, program, prefix);
    rom[0x100 + prefix] = 0xC3; rom[0x101 + prefix] = 0x50; rom[0x102 + prefix] = 0x01;
    memcpy(rom + 0x150, program + prefix, length - prefix);
    fix_checksum(rom);
    gbb_instance *machine = NULL;
    if (gbb_create(GBB_PROFILE_DMG_CPU_B, &machine) != GBB_OK ||
        gbb_load_rom(machine, rom, 32768) != GBB_OK) { gbb_destroy(machine); machine = NULL; }
    free(rom);
    return machine;
}

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    printf("1..1\n");
    if (strcmp(argv[1], "internal_disconnected") == 0 || strcmp(argv[1], "external_pending") == 0) {
        int internal = strcmp(argv[1], "internal_disconnected") == 0;
        uint8_t program[1600] = {0x3E,0x00,0xE0,0x01, 0x3E,0x80};
        size_t used = 6;
        if (internal) program[5] = 0x81;
        program[used++] = 0xE0; program[used++] = 0x02;
        size_t prefix = used;
        for (unsigned i = 0; i < 1300; ++i) program[used++] = 0x00;
        const uint8_t tail[] = {0xF0,0x01,0xEA,0x00,0xC0, 0xF0,0x02,0xEA,0x01,0xC0,
                                0xF0,0x0F,0xEA,0x02,0xC0};
        memcpy(program + used, tail, sizeof(tail)); used += sizeof(tail);
        gbb_instance *m = load_long_program(program, used, prefix); REQUIRE(m != NULL);
        gbb_run_result r = gbb_run(m, 12000, NULL, 0);
        REQUIRE(r.reason == GBB_STOP_BUDGET && r.consumed_half_dots == 12000);
        if (internal) {
            REQUIRE(gbb_peek_ram(m,0xC000) == 0xFF);
            REQUIRE((gbb_peek_ram(m,0xC001) & 0x80u) == 0);
            REQUIRE((gbb_peek_ram(m,0xC002) & 0x08u) != 0);
        } else {
            REQUIRE((gbb_peek_ram(m,0xC001) & 0x80u) != 0);
            REQUIRE((gbb_peek_ram(m,0xC002) & 0x08u) == 0);
        }
        gbb_destroy(m);
        PASS(internal ? "serial_internal_disconnected" : "serial_external_pending");
    }
    if (strcmp(argv[1], "unqualified_overlap") == 0) {
        /* Rewriting SB or SC while a transfer is pending never ends the run. Each program lives at
         * $0150 behind a jump; results land in WRAM $C000.. and are checked after the run. */
        uint8_t rom[32768] = {0};
        rom[0x100] = 0xC3; rom[0x101] = 0x50; rom[0x102] = 0x01;
        for (int scenario = 0; scenario < 5; ++scenario) {
            uint8_t *p = rom + 0x150;
            memset(p, 0, 2400);
#define OP2(a, b) do { *p++ = (a); *p++ = (b); } while (0)
#define NOPS(n) do { for (unsigned k_ = 0; k_ < (n); ++k_) *p++ = 0x00; } while (0)
            OP2(0x3E, 0x00); OP2(0xE0, 0x0F);          /* clear IF */
            OP2(0x3E, 0x00); OP2(0xE0, 0x01);          /* SB = 0 */
            if (scenario == 0) {                       /* internal: rewrite SB */
                OP2(0x3E, 0x81); OP2(0xE0, 0x02);
                OP2(0x3E, 0x55); OP2(0xE0, 0x01);
                OP2(0xF0, 0x01); *p++ = 0xEA; *p++ = 0x00; *p++ = 0xC0;
                NOPS(1300);
            } else if (scenario == 1) {                /* internal: bit 7 clear cancels */
                OP2(0x3E, 0x81); OP2(0xE0, 0x02);
                OP2(0x3E, 0x00); OP2(0xE0, 0x02);
                NOPS(1300);
            } else if (scenario == 2) {                /* internal: rewrite restarts the count */
                OP2(0x3E, 0x81); OP2(0xE0, 0x02);
                NOPS(700);
                OP2(0x3E, 0x81); OP2(0xE0, 0x02);
                NOPS(700);
                OP2(0xF0, 0x0F); *p++ = 0xEA; *p++ = 0x04; *p++ = 0xC0; /* IF before the restarted count ends */
                NOPS(400);
            } else if (scenario == 3) {                /* external: rewrite SB and SC, stays pending */
                OP2(0x3E, 0x80); OP2(0xE0, 0x02);
                OP2(0x3E, 0xA5); OP2(0xE0, 0x01);
                OP2(0x3E, 0x80); OP2(0xE0, 0x02);
                NOPS(1300);
            } else {                                   /* external restarted as internal */
                OP2(0x3E, 0x80); OP2(0xE0, 0x02);
                OP2(0x3E, 0x81); OP2(0xE0, 0x02);
                NOPS(1300);
            }
            OP2(0xF0, 0x01); *p++ = 0xEA; *p++ = 0x01; *p++ = 0xC0;
            OP2(0xF0, 0x02); *p++ = 0xEA; *p++ = 0x02; *p++ = 0xC0;
            OP2(0xF0, 0x0F); *p++ = 0xEA; *p++ = 0x03; *p++ = 0xC0;
            *p++ = 0x76; /* halt */
            fix_checksum(rom);
            gbb_instance *m = NULL;
            REQUIRE(gbb_create(GBB_PROFILE_DMG_CPU_B, &m) == GBB_OK);
            REQUIRE(gbb_load_rom(m, rom, 32768) == GBB_OK);
            gbb_run_result r = gbb_run(m, 20000, NULL, 0);
            REQUIRE(r.reason != GBB_STOP_UNSUPPORTED_BUS);
            REQUIRE(r.reason == GBB_STOP_BUDGET || r.reason == GBB_STOP_HALTED_IDLE);
            if (scenario == 0) {
                REQUIRE(gbb_peek_ram(m, 0xC000) == 0x55);   /* SB holds the rewritten byte */
                REQUIRE(gbb_peek_ram(m, 0xC001) == 0xFF);   /* then shifts in ones */
                REQUIRE((gbb_peek_ram(m, 0xC002) & 0x80u) == 0);
                REQUIRE((gbb_peek_ram(m, 0xC003) & 0x08u) != 0);
            } else if (scenario == 1) {
                REQUIRE((gbb_peek_ram(m, 0xC002) & 0x80u) == 0);
                REQUIRE((gbb_peek_ram(m, 0xC003) & 0x08u) == 0);
            } else if (scenario == 2) {
                REQUIRE((gbb_peek_ram(m, 0xC004) & 0x08u) == 0);
                REQUIRE((gbb_peek_ram(m, 0xC003) & 0x08u) != 0);
            } else if (scenario == 3) {
                REQUIRE(gbb_peek_ram(m, 0xC001) == 0xA5);
                REQUIRE((gbb_peek_ram(m, 0xC002) & 0x80u) != 0);
                REQUIRE((gbb_peek_ram(m, 0xC003) & 0x08u) == 0);
            } else {
                REQUIRE((gbb_peek_ram(m, 0xC002) & 0x80u) == 0);
                REQUIRE((gbb_peek_ram(m, 0xC003) & 0x08u) != 0);
            }
            gbb_destroy(m);
        }
        /* Save right after a rewrite while the transfer is pending, load into a fresh instance, and
         * the next 12000 half-dots must match. */
        for (int external = 0; external <= 1; ++external) {
            const uint8_t prog[] = {0x3E,external ? 0x80 : 0x81, 0xE0,0x02, 0x3E,0x3C, 0xE0,0x01,
                                    0x3E,external ? 0x80 : 0x81, 0xE0,0x02};
            gbb_instance *a = load_program(prog, sizeof(prog)); REQUIRE(a != NULL);
            gbb_run_result r = gbb_run(a, 200, NULL, 0);
            REQUIRE(r.reason == GBB_STOP_BUDGET);
            size_t size = 0;
            REQUIRE(gbb_state_size(a, &size) == GBB_OK);
            uint8_t *state = malloc(size); REQUIRE(state != NULL);
            REQUIRE(gbb_save_state(a, state, size) == GBB_OK);
            gbb_instance *b = load_program(prog, sizeof(prog)); REQUIRE(b != NULL);
            REQUIRE(gbb_load_state(b, state, size) == GBB_OK);
            gbb_run_result ra = gbb_run(a, 12000, NULL, 0);
            gbb_run_result rb = gbb_run(b, 12000, NULL, 0);
            REQUIRE(ra.reason == rb.reason && ra.consumed_half_dots == rb.consumed_half_dots);
            REQUIRE(ra.reason != GBB_STOP_UNSUPPORTED_BUS);
            size_t size2 = 0;
            REQUIRE(gbb_state_size(b, &size2) == GBB_OK && size2 == size);
            uint8_t *sa = malloc(size), *sb = malloc(size);
            REQUIRE(sa != NULL && sb != NULL);
            REQUIRE(gbb_save_state(a, sa, size) == GBB_OK && gbb_save_state(b, sb, size) == GBB_OK);
            REQUIRE(memcmp(sa, sb, size) == 0);
            free(sa); free(sb); free(state);
            gbb_destroy(a); gbb_destroy(b);
        }
        PASS("serial_unqualified_overlap");
    }
    return 2;
}
