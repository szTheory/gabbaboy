/* Address census: a guest can read and write every address on the DMG profile, the CGB profile in
 * CGB mode and the CGB profile in compatibility mode, and the run only ever ends for budget, a HALT
 * with nothing to wake it, or full output. No address stops the game.
 *
 * Every address gets its own ROM image, loaded into one instance per mode (gbb_load_rom resets all
 * state), so a bank switch, an OAM DMA start or an interrupt enable written at one address cannot
 * mask the next. ROMs are built at run time; nothing binary is committed. A failure prints
 * "FAIL census", the mode, the address and the stop reason, and exits 1. Hostile VRAM DMA setups and serial
 * rewrites follow shard 0 of the sweep. Unknown mode names and shards exit 2. */
#include "gabbaboy/gabbaboy.h"
#include "gabbaboy_test.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define RUN_BUDGET UINT64_C(20000)
/* 65536 addresses plus a second LCD-off run for VRAM (8192) and OAM with its unusable tail (256). */
#define CENSUS_RUNS 73984u
#define CENSUS_SHARDS 10u

/* Every guest ends by storing a marker in high RAM just before its HALT, so a run that never executed
 * (or stopped short) cannot pass on the stop reason alone. The guests also copy what they observe into
 * the neighbouring bytes, where the host reads it with gbb_peek_ram. */
#define MARK_ADDRESS 0xFF92u
#define MARK_VALUE 0x5Cu
#define SERIAL_DATA_COPY 0xFF90u
#define SERIAL_CONTROL_COPY 0xFF91u
#define HDMA_CONTROL_COPY 0xFF93u
#define SERIAL_DATA_LAST 0x3Cu

/* ld a,$5C; ldh ($92),a */
static size_t put_marker(uint8_t *rom, size_t n) {
    rom[n++] = 0x3E; rom[n++] = MARK_VALUE;
    rom[n++] = 0xE0; rom[n++] = (uint8_t)MARK_ADDRESS;
    return n;
}

/* ldh a,(source); ldh (copy),a */
static size_t put_copy(uint8_t *rom, size_t n, uint8_t source, uint16_t copy) {
    rom[n++] = 0xF0; rom[n++] = source;
    rom[n++] = 0xE0; rom[n++] = (uint8_t)copy;
    return n;
}

static int reached_end(const gbb_instance *m) {
    return gbb_peek_ram(m, MARK_ADDRESS) == MARK_VALUE;
}

static void fix_checksum(uint8_t *rom) {
    uint8_t sum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i) sum = (uint8_t)(sum - rom[i] - 1u);
    rom[0x14Du] = sum;
}

/* Guest: [LCD off] read A, write the value back, write $A5, read A, mark, HALT. */
static size_t build_guest(uint8_t *rom, uint16_t address, int lcd_off) {
    const uint8_t lo = (uint8_t)address, hi = (uint8_t)(address >> 8);
    size_t n = 0x150u;
    if (lcd_off) { rom[n++] = 0xAF; rom[n++] = 0xE0; rom[n++] = 0x40; }
    rom[n++] = 0xFA; rom[n++] = lo; rom[n++] = hi;   /* ld a,(address) */
    rom[n++] = 0xEA; rom[n++] = lo; rom[n++] = hi;   /* ld (address),a: write back what was read */
    rom[n++] = 0x3E; rom[n++] = 0xA5;                /* ld a,$A5 */
    rom[n++] = 0xEA; rom[n++] = lo; rom[n++] = hi;   /* ld (address),a: a second value */
    rom[n++] = 0xFA; rom[n++] = lo; rom[n++] = hi;   /* ld a,(address) */
    n = put_marker(rom, n);
    rom[n++] = 0x76;                                 /* halt */
    return n;
}

static int run_address(gbb_instance *m, uint8_t *rom, const char *mode, uint16_t address, int lcd_off) {
    memset(rom + 0x150, 0, 64);
    build_guest(rom, address, lcd_off);
    fix_checksum(rom);
    if (gbb_load_rom(m, rom, 32768u) != GBB_OK) {
        printf("FAIL census: load %s $%04X\n", mode, address);
        return 1;
    }
    const gbb_run_result r = gbb_run(m, RUN_BUDGET, NULL, 0);
    if (r.reason != GBB_STOP_BUDGET && r.reason != GBB_STOP_HALTED_IDLE &&
        r.reason != GBB_STOP_OUTPUT_FULL) {
        printf("FAIL census: %s $%04X lcd_off=%d reason=%d last_unsupported=$%04X\n", mode, address,
               lcd_off, (int)r.reason, (unsigned)gbb_test_last_unsupported_address(m));
        return 1;
    }
    /* A write to $FF46 starts an OAM DMA, which holds the CPU off the ROM for 160 machine cycles; the
     * guest then fetches $FF and wanders, so the only claim for that one address is the stop reason. */
    if (address != 0xFF46u && !reached_end(m)) {
        printf("FAIL census: %s $%04X lcd_off=%d guest did not finish\n", mode, address, lcd_off);
        return 1;
    }
    return 0;
}

/* Guest: start a transfer on the given clock, then rewrite SB and SC while it is pending (cancel,
 * restart on each clock), copy SB and SC out, mark, HALT. Serial writes never end a session. The last
 * writes leave SB = $3C and an external-clock transfer pending, which no partner ever completes. */
static void build_serial_guest(uint8_t *rom, int external) {
    size_t n = 0x150u;
    const uint8_t start = external ? 0x80 : 0x81;
    const uint8_t writes[][2] = {{0x02, start}, {0x01, 0x5A}, {0x02, start}, {0x02, 0x00},
                                 {0x01, 0xA5}, {0x02, 0x81}, {0x02, 0x80}, {0x01, SERIAL_DATA_LAST}};
    for (size_t i = 0; i < sizeof(writes) / sizeof(writes[0]); ++i) {
        rom[n++] = 0x3E; rom[n++] = writes[i][1];
        rom[n++] = 0xE0; rom[n++] = writes[i][0];
    }
    n = put_copy(rom, n, 0x01, SERIAL_DATA_COPY);
    n = put_copy(rom, n, 0x02, SERIAL_CONTROL_COPY);
    n = put_marker(rom, n);
    rom[n++] = 0x76;
}

static int run_serial_rewrites(gbb_instance *m, uint8_t *rom, const char *mode) {
    for (int external = 0; external <= 1; ++external) {
        memset(rom + 0x150, 0, 64);
        build_serial_guest(rom, external);
        fix_checksum(rom);
        if (gbb_load_rom(m, rom, 32768u) != GBB_OK) { printf("FAIL census: load serial %s\n", mode); return 1; }
        const gbb_run_result r = gbb_run(m, RUN_BUDGET, NULL, 0);
        if (r.reason != GBB_STOP_BUDGET && r.reason != GBB_STOP_HALTED_IDLE &&
            r.reason != GBB_STOP_OUTPUT_FULL) {
            printf("FAIL census: %s serial rewrite external=%d reason=%d\n", mode, external, (int)r.reason);
            return 1;
        }
        /* The rewrites were admitted: the guest finished, SB holds the last byte written and the last
         * SC write left a transfer pending (bit 7). */
        if (!reached_end(m) || gbb_peek_ram(m, SERIAL_DATA_COPY) != SERIAL_DATA_LAST ||
            (gbb_peek_ram(m, SERIAL_CONTROL_COPY) & 0x80u) == 0u) {
            printf("FAIL census: %s serial rewrite external=%d not admitted end=%d sb=%02X sc=%02X\n", mode,
                   external, reached_end(m), (unsigned)gbb_peek_ram(m, SERIAL_DATA_COPY),
                   (unsigned)gbb_peek_ram(m, SERIAL_CONTROL_COPY));
            return 1;
        }
    }
    return 0;
}

/* Guest: program FF51-FF55 with a hostile setup (invalid source, high or never-written
 * destination), start one transfer, copy FF55 out, mark, HALT. A VRAM DMA setup never ends a session. The
 * variants cover both transfer modes and the LCD on and off. */
static void build_hdma_guest(uint8_t *rom, uint16_t source, int write_destination,
                             uint16_t destination, uint8_t start, int lcd_off) {
    size_t n = 0x150u;
    if (lcd_off) { rom[n++] = 0xAF; rom[n++] = 0xE0; rom[n++] = 0x40; }
    const uint8_t writes[5][2] = {
        {0x51, (uint8_t)(source >> 8)}, {0x52, (uint8_t)source},
        {0x53, (uint8_t)(destination >> 8)}, {0x54, (uint8_t)destination},
        {0x55, start}
    };
    for (size_t i = 0; i < 5u; ++i) {
        if ((i == 2u || i == 3u) && !write_destination) continue;
        rom[n++] = 0x3E; rom[n++] = writes[i][1];
        rom[n++] = 0xE0; rom[n++] = writes[i][0];
    }
    n = put_copy(rom, n, 0x55, HDMA_CONTROL_COPY);
    n = put_marker(rom, n);
    rom[n++] = 0x76;
}

static int run_hdma_sequences(gbb_instance *m, uint8_t *rom, const char *mode) {
    static const uint16_t sources[] = {0x8000u, 0x9FF0u, 0xE000u, 0xFE00u, 0xFF00u, 0xFFF0u};
    static const uint16_t destinations[] = {0x8000u, 0x9FF0u, 0xA000u, 0xFFF0u};
    static const uint8_t starts[] = {0x00u, 0x7Fu, 0x80u, 0x83u};
    for (size_t s = 0; s < sizeof(sources) / sizeof(sources[0]); ++s)
    for (size_t d = 0; d <= sizeof(destinations) / sizeof(destinations[0]); ++d)
    for (size_t t = 0; t < sizeof(starts) / sizeof(starts[0]); ++t)
    for (int lcd_off = 0; lcd_off <= 1; ++lcd_off) {
        const int written = d < sizeof(destinations) / sizeof(destinations[0]);
        memset(rom + 0x150, 0, 64);
        build_hdma_guest(rom, sources[s], written, written ? destinations[d] : 0u, starts[t], lcd_off);
        fix_checksum(rom);
        if (gbb_load_rom(m, rom, 32768u) != GBB_OK) { printf("FAIL census: load hdma %s\n", mode); return 1; }
        const gbb_run_result r = gbb_run(m, RUN_BUDGET * 4u, NULL, 0);
        if (r.reason != GBB_STOP_BUDGET && r.reason != GBB_STOP_HALTED_IDLE &&
            r.reason != GBB_STOP_OUTPUT_FULL) {
            printf("FAIL census: %s hdma source=$%04X destination=%s%04X start=%02X lcd_off=%d reason=%d\n",
                   mode, sources[s], written ? "$" : "unwritten ", written ? destinations[d] : 0u,
                   starts[t], lcd_off, (int)r.reason);
            return 1;
        }
        /* The guest finished. In CGB mode the transfer was also admitted: a finished general-purpose
         * transfer reads $FF, and a started HBlank transfer with the LCD on is still running (bit 7
         * clear). The DMG profile and compatibility mode have no such register to read back. */
        const unsigned control = gbb_peek_ram(m, HDMA_CONTROL_COPY);
        int admitted = 1;
        if (strcmp(mode, "cgb") == 0) {
            if ((starts[t] & 0x80u) == 0u) admitted = control == 0xFFu;
            else if (!lcd_off) admitted = (control & 0x80u) == 0u;
        }
        if (!reached_end(m) || !admitted) {
            printf("FAIL census: %s hdma not admitted source=$%04X start=%02X lcd_off=%d end=%d control=%02X\n",
                   mode, sources[s], starts[t], lcd_off, reached_end(m), control);
            return 1;
        }
    }
    return 0;
}

int main(int argc, char **argv) {
    /* "<mode> [shard]": the sweep is cut into CENSUS_SHARDS slices of equal run count, so each test
     * stays inside the 60 s budget even under the sanitizers (about 6 ms per run there). Shard 0, the
     * default, starts with the I/O page and also runs the serial and VRAM DMA sequences. */
    if (argc != 2 && argc != 3) return 2;
    unsigned shard = 0u;
    if (argc == 3) {
        char *end = NULL;
        const unsigned long value = strtoul(argv[2], &end, 10);
        if (end == argv[2] || *end != '\0' || value >= CENSUS_SHARDS) return 2;
        shard = (unsigned)value;
    }
    const unsigned first_run = shard * CENSUS_RUNS / CENSUS_SHARDS;
    const unsigned end_run = (shard + 1u) * CENSUS_RUNS / CENSUS_SHARDS;
    unsigned index = 0u;
    gbb_profile profile = GBB_PROFILE_DMG_CPU_B;
    uint8_t cgb_flag = 0x00;
    if (strcmp(argv[1], "dmg") == 0) {
    } else if (strcmp(argv[1], "cgb") == 0) {
        profile = GBB_PROFILE_CGB_CPU_E; cgb_flag = 0x80;
    } else if (strcmp(argv[1], "cgb_compat") == 0) {
        profile = GBB_PROFILE_CGB_CPU_E;
    } else {
        return 2;
    }
    uint8_t *rom = calloc(1u, 32768u);
    gbb_instance *m = NULL;
    if (rom == NULL || gbb_create(profile, &m) != GBB_OK) { free(rom); return 1; }
    rom[0x100] = 0xC3; rom[0x101] = 0x50; rom[0x102] = 0x01; /* jp $0150 */
    rom[0x143] = cgb_flag;

    unsigned runs = 0;
    /* The I/O page comes first: that is where a restored refusal is most likely, so a failure
     * shows up quickly. Every address from $0000 to $FFFF is still visited exactly once. */
    for (uint32_t step = 0; step <= 0xFFFFu; ++step) {
        const uint32_t address = (step + 0xFF00u) & 0xFFFFu;
        /* OAM and VRAM are also exercised with the LCD off, where they are always reachable. */
        const int two = (address >= 0x8000u && address <= 0x9FFFu) ||
                        (address >= 0xFE00u && address <= 0xFEFFu);
        for (int lcd_off = 0; lcd_off <= two; ++lcd_off, ++index) {
            if (index < first_run || index >= end_run) continue;
            if (run_address(m, rom, argv[1], (uint16_t)address, lcd_off) != 0) {
                gbb_destroy(m); free(rom);
                return 1;
            }
            ++runs;
        }
    }
    if (index != CENSUS_RUNS) { printf("FAIL census: run count %u\n", index); gbb_destroy(m); free(rom); return 1; }
    if (shard == 0u) {
        if (run_serial_rewrites(m, rom, argv[1]) != 0) { gbb_destroy(m); free(rom); return 1; }
        if (run_hdma_sequences(m, rom, argv[1]) != 0) { gbb_destroy(m); free(rom); return 1; }
    }
    gbb_destroy(m);
    free(rom);
    if (shard == 0u) printf("PASS census %s runs=%u\n", argv[1], runs);
    else printf("PASS census %s shard %u runs=%u\n", argv[1], shard, runs);
    return 0;
}
