/* CGB OAM DMA bus conflicts through the public API (Phase 41 D-01, D-03, D-04, D-06).
 *
 * Most cases build their own guest and run it on the CGB profile in CGB mode ($143 = $80) and,
 * where the guest can be expressed there, in compatibility mode ($143 = $00). Expected values come
 * from the conflict matrix decoded from the hardware captures (AntonioND gbc-hw-tests) and from
 * what the guest itself stored, never from the core. The DMG profile's rule is in test_banking.c.
 * The xfail_ cases pin behaviour that is declared as not modelled, so a change to it is deliberate.
 *
 * The fixture_ and capture_ cases run the committed ROMs of fixtures/cgb-dma-bus. The fixture_ cases
 * read the authored cart's result bytes; the capture_ cases compare cartridge RAM with captures from
 * real CGB hardware. CTest checks the files' digests against the manifest before these cases run.
 *
 * Usage: test_cgb_dma <case>
 *        test_cgb_dma <fixture_ or capture_ case> <fixtures/cgb-dma-bus directory> */
#include "gabbaboy/gabbaboy.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define REQUIRE(x) do { if (!(x)) { printf("not ok 1 - %s\n", #x); fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #x); return 1; } } while (0)
#define PASS(name) do { printf("ok 1 - %s\n", name); } while (0)

typedef enum { V_CGB = 0, V_COMPAT, V_COUNT } view;
static const char *const view_names[V_COUNT] = { "CGB", "COMPAT" };

/* ---- ROM image ----------------------------------------------------------------------------------
 * MBC5 with 8 KiB of RAM and four 16 KiB ROM banks. Bank n starts with BANK_MARK(n). Bank 0 also
 * carries the ROM source pages and the ROM read target, all above the program. */
#define ROM_SIZE 65536u
#define CODE_AT 0x150u
#define CODE_END 0x2000u
#define BANK_MARK(n) ((uint8_t)(0xB0u + (n)))
#define ROM_LOW_BYTE 0x5Eu    /* page $20: a ROM source with page bit 4 clear */
#define ROM_HIGH_BYTE 0x6Du   /* page $30: bit 4 set */
#define ROM_RAMP_BASE 0x40u   /* page $21: 160 distinct bytes */
#define ROM_TARGET 0x2800u
#define ROM_TARGET_BYTE 0x77u

/* RAM source pages, filled by the guest. */
#define SRAM_LOW_BYTE 0xA1u   /* page $A0 */
#define SRAM_HIGH_BYTE 0xB2u  /* page $B0 */
#define VRAM_BYTE 0x8Eu       /* page $80 */
#define WRAM_C_BYTE 0x5Cu     /* page $C0 */
#define WRAM_D_BYTE 0x5Du     /* page $D0 */

/* Where guests leave what they saw. */
#define RESULT 0xE0u          /* LDH offset: FFE0 up, one byte per read made during a transfer */
#define IN_TRANSFER 0xFFF0u   /* 1 while a transfer is known to be running */
#define DONE 0xFFF1u
#define KEY1_SEEN 0xFFF2u
#define AFTER 0xCF00u         /* bytes read back once the transfer is over */
#define OAM_COPY 0xC900u
#define VRAM_COPY 0xCA00u

/* ---- tiny assembler --------------------------------------------------------------------------- */
typedef struct { uint8_t b[4096]; size_t n; int overflow; } prog;

static void emit(prog *p, uint8_t x) {
    if (p->n < sizeof(p->b)) p->b[p->n++] = x;
    else p->overflow = 1;
}
static void emit2(prog *p, uint8_t a, uint8_t b) { emit(p, a); emit(p, b); }
static void emit3(prog *p, uint8_t op, uint16_t v) { emit(p, op); emit(p, (uint8_t)v); emit(p, (uint8_t)(v >> 8)); }
static void ld_a(prog *p, uint8_t v) { emit2(p, 0x3E, v); }
static void ldh_st(prog *p, uint8_t lo) { emit2(p, 0xE0, lo); }
static void ldh_ld(prog *p, uint8_t lo) { emit2(p, 0xF0, lo); }
static void st_abs(prog *p, uint16_t a) { emit3(p, 0xEA, a); }
static void ld_abs(prog *p, uint16_t a) { emit3(p, 0xFA, a); }
static void write_io(prog *p, uint8_t lo, uint8_t v) { ld_a(p, v); ldh_st(p, lo); }
static void poke(prog *p, uint16_t a, uint8_t v) { ld_a(p, v); st_abs(p, a); }
static void nops(prog *p, unsigned n) { for (unsigned i = 0; i < n; ++i) emit(p, 0x00); }
static void halt(prog *p) { emit(p, 0x76); }

/* 160 copies of `value` from `addr`. */
static void fill(prog *p, uint16_t addr, uint8_t value) {
    emit3(p, 0x21, addr);                                     /* LD HL,addr */
    emit2(p, 0x06, 0xA0);                                     /* LD B,160 */
    ld_a(p, value);
    emit(p, 0x22); emit(p, 0x05); emit2(p, 0x20, 0xFC);       /* LD (HL+),A; DEC B; JR NZ */
}
/* base, base+1, ... in 160 bytes from `addr`. */
static void ramp(prog *p, uint16_t addr, uint8_t base) {
    emit3(p, 0x21, addr);
    emit2(p, 0x06, 0xA0);
    ld_a(p, base);
    emit(p, 0x22); emit(p, 0x3C); emit(p, 0x05); emit2(p, 0x20, 0xFB); /* ...; INC A; ... */
}
static void copy(prog *p, uint16_t from, uint16_t to, uint8_t count) {
    emit3(p, 0x21, from);                                     /* LD HL,from */
    emit3(p, 0x11, to);                                       /* LD DE,to */
    emit2(p, 0x06, count);
    emit(p, 0x2A); emit(p, 0x12); emit(p, 0x13); emit(p, 0x05); emit2(p, 0x20, 0xFA);
}
static void keep_after(prog *p, uint16_t from, unsigned slot) { ld_abs(p, from); st_abs(p, (uint16_t)(AFTER + slot)); }
/* 192 M-cycles; a transfer takes 160. */
static void wait_out(prog *p) { ld_a(p, 0x30); emit(p, 0x3D); emit2(p, 0x20, 0xFD); }

/* ---- the HRAM routine ----------------------------------------------------------------------------
 * HRAM is the one place every source leaves alone, so the code that runs during a transfer goes
 * there. Its reads land at FFE0 up in the order they are made. */
#define ROUTINE_MAX 0x60u /* FF80-FFDF */

typedef struct { prog code; uint8_t reads; } routine;

static void r_dma(routine *r, uint8_t page) { write_io(&r->code, 0x46, page); }
static void r_read(routine *r, uint16_t addr) {
    ld_abs(&r->code, addr);
    ldh_st(&r->code, (uint8_t)(RESULT + r->reads++));
}
static void r_write(routine *r, uint16_t addr, uint8_t v) { poke(&r->code, addr, v); }
static void r_wait_mode(routine *r, uint8_t mode) {
    ldh_ld(&r->code, 0x41);                                   /* STAT */
    emit2(&r->code, 0xE6, 0x03); emit2(&r->code, 0xFE, mode); emit2(&r->code, 0x20, 0xF8);
}
/* Close the routine, copy it to FF80 and call it. */
static void r_call(prog *p, routine *r) {
    wait_out(&r->code);
    emit(&r->code, 0xC9);
    if (r->code.n > ROUTINE_MAX) p->overflow = 1;
    for (size_t i = 0; i < r->code.n && i < ROUTINE_MAX; ++i) write_io(p, (uint8_t)(0x80u + i), r->code.b[i]);
    emit3(p, 0xCD, 0xFF80);
}

/* ---- machines --------------------------------------------------------------------------------- */
static void fix_checksum(uint8_t *rom) {
    uint8_t sum = 0;
    for (size_t i = 0x134; i <= 0x14C; ++i) sum = (uint8_t)(sum - rom[i] - 1u);
    rom[0x14D] = sum;
}

static int build_rom(view v, const prog *p, uint8_t *rom) {
    if (p->overflow || CODE_AT + p->n > CODE_END) return 0;
    memset(rom, 0, ROM_SIZE);
    for (unsigned bank = 0; bank < ROM_SIZE / 0x4000u; ++bank) rom[bank * 0x4000u] = BANK_MARK(bank);
    for (unsigned i = 0; i < 160u; ++i) {
        rom[0x2000u + i] = ROM_LOW_BYTE;
        rom[0x2100u + i] = (uint8_t)(ROM_RAMP_BASE + i);
        rom[0x3000u + i] = ROM_HIGH_BYTE;
    }
    rom[ROM_TARGET] = ROM_TARGET_BYTE;
    rom[0x100] = 0xC3; rom[0x101] = (uint8_t)CODE_AT; rom[0x102] = (uint8_t)(CODE_AT >> 8);
    memcpy(rom + CODE_AT, p->b, p->n);
    rom[0x143] = v == V_CGB ? 0x80 : 0x00;
    rom[0x147] = 0x1A; /* MBC5 + RAM */
    rom[0x148] = 0x01; /* 64 KiB */
    rom[0x149] = 0x02; /* 8 KiB */
    fix_checksum(rom);
    return 1;
}

static gbb_instance *create(const uint8_t *rom) {
    gbb_instance *m = NULL;
    if (gbb_create(GBB_PROFILE_CGB_CPU_E, &m) != GBB_OK || gbb_load_rom(m, rom, ROM_SIZE) != GBB_OK) {
        gbb_destroy(m);
        return NULL;
    }
    return m;
}

/* Build, load and run until the guest halts. NULL on any harness failure. */
static gbb_instance *run(view v, const prog *p) {
    uint8_t *rom = malloc(ROM_SIZE);
    gbb_instance *m = NULL;
    if (rom != NULL && build_rom(v, p, rom)) m = create(rom);
    free(rom);
    if (m == NULL) return NULL;
    for (int slice = 0; slice < 8; ++slice) {
        const gbb_run_result r = gbb_run(m, 400000u, NULL, 0);
        if (r.reason == GBB_STOP_HALTED_IDLE) return m;
        if (r.reason != GBB_STOP_BUDGET) break;
    }
    gbb_destroy(m);
    return NULL;
}

/* Compare one byte and say where it differs. */
static int same(const gbb_instance *m, view v, unsigned page, const char *what, uint16_t at, uint8_t want) {
    const uint8_t got = gbb_peek_ram(m, at);
    if (got == want) return 1;
    fprintf(stderr, "%s source %02X, %s (at %04X): got %02X, want %02X\n",
            view_names[v], page, what, at, got, want);
    return 0;
}
static int oam_constant(const gbb_instance *m, view v, unsigned page, uint8_t value) {
    for (unsigned i = 0; i < 160u; ++i)
        if (!same(m, v, page, "OAM after the transfer", (uint16_t)(OAM_COPY + i), value)) return 0;
    return 1;
}
static int oam_ramp(const gbb_instance *m, view v, unsigned page, uint8_t base) {
    for (unsigned i = 0; i < 160u; ++i)
        if (!same(m, v, page, "OAM after the transfer", (uint16_t)(OAM_COPY + i), (uint8_t)(base + i))) return 0;
    return 1;
}

/* ---- the matrix -------------------------------------------------------------------------------
 * One column per source bus. The guest makes the same accesses for every source and the column
 * says what each of them must give. */
static const uint16_t read_at[] = { ROM_TARGET, 0x4000, 0xA800, 0x9000, 0xC123, 0xD123, 0xE123, 0xF123 };
static const char *const read_name[] = { "ROM read", "banked ROM read", "SRAM read", "VRAM read",
                                         "WRAM C read", "WRAM D read", "echo C read", "echo D read" };
#define READS (sizeof(read_at) / sizeof(read_at[0]))

typedef struct {
    uint8_t read[READS];        /* during the transfer, in read_at order */
    uint8_t bank, sram, vram;   /* 4000, A801 and 9001 after a mapper, SRAM and VRAM write */
    uint8_t c[4], d[4];         /* C124-C127 and D124-D127 after writes to C124, D125, E126, F127 */
} column;

/* A cartridge source ($00-7F, $A0-BF, $E0-FF): ROM and SRAM give the DMA byte and lose writes, work
 * RAM is reachable but takes address bit 12 from the source page. */
static column cart_column(uint8_t page, uint8_t byte) {
    const int to_d = (page & 0x10u) != 0;
    const uint8_t wram = to_d ? 0xD5 : 0xC5;
    column k = { { byte, byte, byte, 0x42, wram, wram, wram, wram }, BANK_MARK(1), 0x3B, 0x98,
                 { 0x14, 0x15, 0x16, 0x17 }, { 0x24, 0x25, 0x26, 0x27 } };
    for (unsigned i = 0; i < 4u; ++i) (to_d ? k.d : k.c)[i] = (uint8_t)(0x81u + i);
    return k;
}
/* A work RAM source: both work RAM banks and the echo give the DMA byte and lose writes. */
static column wram_column(uint8_t byte) {
    const column k = { { ROM_TARGET_BYTE, BANK_MARK(1), 0x3A, 0x42, byte, byte, byte, byte },
                       BANK_MARK(2), 0x99, 0x98,
                       { 0x14, 0x15, 0x16, 0x17 }, { 0x24, 0x25, 0x26, 0x27 } };
    return k;
}
/* A VRAM source: only VRAM conflicts. */
static column vram_column(uint8_t byte) {
    const column k = { { ROM_TARGET_BYTE, BANK_MARK(1), 0x3A, byte, 0xC5, 0xD5, 0xC5, 0xD5 },
                       BANK_MARK(2), 0x99, 0x43,
                       { 0x81, 0x15, 0x83, 0x17 }, { 0x24, 0x82, 0x26, 0x84 } };
    return k;
}

static void matrix_memory(prog *p) {
    write_io(p, 0x40, 0x00);            /* LCD off: only the DMA can lock anything */
    poke(p, 0x0000, 0x0A);              /* cartridge RAM on */
    write_io(p, 0x70, 0x03);            /* CGB mode: D000 is bank 3; compatibility mode ignores this */
    fill(p, 0xA000, SRAM_LOW_BYTE);
    fill(p, 0xB000, SRAM_HIGH_BYTE);
    fill(p, 0x8000, VRAM_BYTE);
    fill(p, 0xC000, WRAM_C_BYTE);
    fill(p, 0xD000, WRAM_D_BYTE);
    poke(p, 0xA800, 0x3A); poke(p, 0xA801, 0x3B);
    poke(p, 0x9000, 0x42); poke(p, 0x9001, 0x43);
    poke(p, 0xC123, 0xC5); poke(p, 0xD123, 0xD5);
    for (unsigned i = 0; i < 4u; ++i) {
        poke(p, (uint16_t)(0xC124u + i), (uint8_t)(0x14u + i));
        poke(p, (uint16_t)(0xD124u + i), (uint8_t)(0x24u + i));
    }
}

/* Switch to double speed and record KEY1. */
static void go_double(prog *p) {
    write_io(p, 0x4D, 0x01);
    emit2(p, 0x10, 0x00);
    ldh_ld(p, 0x4D);
    ldh_st(p, (uint8_t)KEY1_SEEN);
}

static int matrix_column(view v, uint8_t page, uint8_t byte, const column *want, int double_speed) {
    prog p = {0};
    routine r = {0};
    matrix_memory(&p);
    if (double_speed) go_double(&p);
    r_dma(&r, page);
    for (size_t i = 0; i < READS; ++i) r_read(&r, read_at[i]);
    r_write(&r, 0x2000, 0x02);          /* mapper: select ROM bank 2 */
    r_write(&r, 0xA801, 0x99);
    r_write(&r, 0x9001, 0x98);
    r_write(&r, 0xC124, 0x81);
    r_write(&r, 0xD125, 0x82);
    r_write(&r, 0xE126, 0x83);
    r_write(&r, 0xF127, 0x84);
    r_read(&r, 0xFE00);                 /* last: the transfer was still running */
    r_call(&p, &r);
    keep_after(&p, 0x4000, 0);
    keep_after(&p, 0xA801, 1);
    keep_after(&p, 0x9001, 2);
    copy(&p, 0xFE00, OAM_COPY, 0xA0);
    halt(&p);
    gbb_instance *m = run(v, &p);
    if (m == NULL) { fprintf(stderr, "harness failure %s source %02X\n", view_names[v], page); return 0; }
    int ok = 1;
    for (size_t i = 0; i < READS; ++i)
        ok &= same(m, v, page, read_name[i], (uint16_t)(0xFF00u + RESULT + i), want->read[i]);
    ok &= same(m, v, page, "OAM read", (uint16_t)(0xFF00u + RESULT + READS), 0xFF);
    ok &= same(m, v, page, "ROM bank after a mapper write", AFTER, want->bank);
    ok &= same(m, v, page, "SRAM after a write", AFTER + 1, want->sram);
    ok &= same(m, v, page, "VRAM after a write", AFTER + 2, want->vram);
    for (unsigned i = 0; i < 4u; ++i) {
        ok &= same(m, v, page, "WRAM C after a write", (uint16_t)(0xC124u + i), want->c[i]);
        ok &= same(m, v, page, "WRAM D after a write", (uint16_t)(0xD124u + i), want->d[i]);
    }
    ok &= oam_constant(m, v, page, byte);
    if (double_speed) ok &= same(m, v, page, "KEY1 in double speed", KEY1_SEEN, 0xFE);
    gbb_destroy(m);
    return ok;
}

static int case_cart_source(void) {
    static const struct { uint8_t page, byte; } source[] = {
        { 0x20, ROM_LOW_BYTE }, { 0x30, ROM_HIGH_BYTE }, { 0xA0, SRAM_LOW_BYTE }, { 0xB0, SRAM_HIGH_BYTE } };
    int cart_matrix_ok = 1;
    for (view v = V_CGB; v < V_COUNT; ++v)
        for (size_t i = 0; i < sizeof(source) / sizeof(source[0]); ++i) {
            const column want = cart_column(source[i].page, source[i].byte);
            cart_matrix_ok &= matrix_column(v, source[i].page, source[i].byte, &want, 0);
        }
    REQUIRE(cart_matrix_ok);
    PASS("cgb_dma_cart_source");
    return 0;
}

static int case_wram_source(void) {
    int wram_matrix_ok = 1;
    for (view v = V_CGB; v < V_COUNT; ++v) {
        const column c = wram_column(WRAM_C_BYTE), d = wram_column(WRAM_D_BYTE);
        wram_matrix_ok &= matrix_column(v, 0xC0, WRAM_C_BYTE, &c, 0);
        wram_matrix_ok &= matrix_column(v, 0xD0, WRAM_D_BYTE, &d, 0);
    }
    REQUIRE(wram_matrix_ok);
    PASS("cgb_dma_wram_source");
    return 0;
}

/* The PPU's mode-3 VRAM lock comes before the DMA byte (not captured; the existing lock is kept). */
static int vram_mode3(view v) {
    prog p = {0};
    routine r = {0};
    write_io(&p, 0x40, 0x00);
    fill(&p, 0x8000, VRAM_BYTE);
    poke(&p, 0x9000, 0x42);
    write_io(&p, 0x40, 0x91);
    r_wait_mode(&r, 1);                 /* then the next mode 2 is the start of a line */
    r_wait_mode(&r, 2);
    r_dma(&r, 0x80);
    r_wait_mode(&r, 3);
    r_read(&r, 0x9000);
    r_wait_mode(&r, 0);
    r_read(&r, 0x9000);
    r_read(&r, 0xFE00);                 /* mode 0 leaves OAM open, so only the DMA locks it */
    r_call(&p, &r);
    write_io(&p, 0x40, 0x00);
    keep_after(&p, 0x9000, 0);
    copy(&p, 0xFE00, OAM_COPY, 0xA0);
    halt(&p);
    gbb_instance *m = run(v, &p);
    if (m == NULL) { fprintf(stderr, "harness failure %s mode 3\n", view_names[v]); return 0; }
    int ok = same(m, v, 0x80, "VRAM read in mode 3", 0xFF00u + RESULT, 0xFF);
    ok &= same(m, v, 0x80, "VRAM read in mode 0", 0xFF00u + RESULT + 1u, VRAM_BYTE);
    ok &= same(m, v, 0x80, "OAM read in mode 0", 0xFF00u + RESULT + 2u, 0xFF);
    ok &= same(m, v, 0x80, "VRAM after the transfer", AFTER, 0x42);
    ok &= oam_constant(m, v, 0x80, VRAM_BYTE);
    gbb_destroy(m);
    return ok;
}

static int case_vram_source(void) {
    int vram_matrix_ok = 1, mode3_ok = 1;
    for (view v = V_CGB; v < V_COUNT; ++v) {
        const column want = vram_column(VRAM_BYTE);
        vram_matrix_ok &= matrix_column(v, 0x80, VRAM_BYTE, &want, 0);
        mode3_ok &= vram_mode3(v);
    }
    REQUIRE(vram_matrix_ok);
    REQUIRE(mode3_ok);
    PASS("cgb_dma_vram_source");
    return 0;
}

/* ---- OAM and the unusable range -------------------------------------------------------------- */
static int oam_range(view v, uint8_t page, uint8_t byte) {
    static const uint16_t at[] = { 0xFE00, 0xFE9F, 0xFEA0, 0xFEFF };
    prog p = {0};
    routine r = {0};
    matrix_memory(&p);
    r_dma(&r, page);
    for (size_t i = 0; i < 4u; ++i) r_read(&r, at[i]);
    r_write(&r, 0xFE00, 0x99);          /* bytes 0 and 1 are copied by now: a write would stay */
    r_write(&r, 0xFE01, 0x99);
    r_write(&r, 0xFEA0, 0x99);
    r_write(&r, 0xFEFF, 0x99);
    r_read(&r, 0xFE00);
    r_call(&p, &r);
    keep_after(&p, 0xFEA0, 0);
    copy(&p, 0xFE00, OAM_COPY, 0xA0);
    halt(&p);
    gbb_instance *m = run(v, &p);
    if (m == NULL) { fprintf(stderr, "harness failure %s source %02X\n", view_names[v], page); return 0; }
    int ok = 1;
    for (size_t i = 0; i < 5u; ++i)
        ok &= same(m, v, page, "OAM or FEA0 read", (uint16_t)(0xFF00u + RESULT + i), 0xFF);
    ok &= oam_constant(m, v, page, byte);
    /* With no transfer and the LCD off, FEA0 does not read $FF: the $FF above was the DMA's. */
    if (gbb_peek_ram(m, AFTER) == 0xFF) { fprintf(stderr, "FEA0 reads FF without a transfer\n"); ok = 0; }
    gbb_destroy(m);
    return ok;
}

static int case_oam_range(void) {
    int range_ok = 1;
    for (view v = V_CGB; v < V_COUNT; ++v) {
        range_ok &= oam_range(v, 0x20, ROM_LOW_BYTE);
        range_ok &= oam_range(v, 0xA0, SRAM_LOW_BYTE);
        range_ok &= oam_range(v, 0xC0, WRAM_C_BYTE);
        range_ok &= oam_range(v, 0x80, VRAM_BYTE);
    }
    REQUIRE(range_ok);
    PASS("cgb_dma_oam_range");
    return 0;
}

/* ---- HRAM, IE and I/O ------------------------------------------------------------------------- */
static int high_io(view v, uint8_t page) {
    static const struct { uint16_t at; uint8_t value; } reg[] = {
        { 0xFFF8, 0x5B },   /* HRAM */
        { 0xFFFF, 0x15 },   /* IE */
        { 0xFF42, 0x37 },   /* SCY */
        { 0xFF47, 0x2D },   /* BGP */
        { 0xFF45, 0x66 } }; /* LYC */
    prog p = {0};
    routine r = {0};
    matrix_memory(&p);
    r_dma(&r, page);
    for (size_t i = 0; i < 5u; ++i) { r_write(&r, reg[i].at, reg[i].value); r_read(&r, reg[i].at); }
    r_read(&r, 0xFF40);
    r_read(&r, 0xFE00);
    r_call(&p, &r);
    poke(&p, 0xFFFF, 0x00);             /* nothing may wake the final HALT */
    halt(&p);
    gbb_instance *m = run(v, &p);
    if (m == NULL) { fprintf(stderr, "harness failure %s source %02X\n", view_names[v], page); return 0; }
    int ok = 1;
    for (size_t i = 0; i < 5u; ++i)
        ok &= same(m, v, page, "written register or HRAM read back", (uint16_t)(0xFF00u + RESULT + i), reg[i].value);
    ok &= same(m, v, page, "LCDC read", 0xFF00u + RESULT + 5u, 0x00);
    ok &= same(m, v, page, "OAM read", 0xFF00u + RESULT + 6u, 0xFF);
    gbb_destroy(m);
    return ok;
}

static int case_high_io(void) {
    static const uint8_t page[] = { 0x20, 0x80, 0xC0, 0xE0 };
    int high_ok = 1;
    for (view v = V_CGB; v < V_COUNT; ++v)
        for (size_t i = 0; i < sizeof(page); ++i) high_ok &= high_io(v, page[i]);
    REQUIRE(high_ok);
    PASS("cgb_dma_high_io");
    return 0;
}

/* ---- overlaps: one budget, many budgets, and save and load ------------------------------------
 * Each guest sets IN_TRANSFER while its transfer is known to run and DONE before its last HALT. */
#define SLICE 96u /* half dots: above the longest instruction, far below a transfer (1280) */

/* Run to `total` half dots in budgets of `slice`. With `spare`, after each budget that ends with
 * IN_TRANSFER set, carry the machine through a saved state into the spare and count it, for as long
 * as `window` half dots from the first such budget. */
static int drive(gbb_instance **m, gbb_instance **spare, uint64_t total, uint64_t slice,
                 uint64_t window, unsigned *mid_transfer) {
    uint8_t *state = NULL;
    size_t size = 0;
    uint64_t done = 0, first = UINT64_MAX;
    int ok = 1;
    if (spare != NULL) {
        ok = gbb_state_size(*m, &size) == GBB_OK && (state = malloc(size)) != NULL;
    }
    while (ok && done < total) {
        const uint64_t left = total - done;
        const gbb_run_result r = gbb_run(*m, left < slice ? left : slice, NULL, 0);
        ok = r.reason == GBB_STOP_BUDGET || r.reason == GBB_STOP_HALTED_IDLE;
        if (!ok || r.consumed_half_dots == 0) break;
        done += r.consumed_half_dots;
        if (spare == NULL || gbb_peek_ram(*m, IN_TRANSFER) != 1) continue;
        if (first == UINT64_MAX) first = done;
        if (done - first >= window) continue;
        ok = gbb_save_state(*m, state, size) == GBB_OK && gbb_reset(*spare) == GBB_OK &&
             gbb_load_state(*spare, state, size) == GBB_OK;
        if (!ok) break;
        gbb_instance *const t = *m; *m = *spare; *spare = t;
        ++*mid_transfer;
    }
    free(state);
    return ok;
}

static int same_state(const gbb_instance *a, const gbb_instance *b) {
    size_t na = 0, nb = 0;
    if (gbb_state_size(a, &na) != GBB_OK || gbb_state_size(b, &nb) != GBB_OK || na != nb) return 0;
    uint8_t *sa = malloc(na), *sb = malloc(nb);
    const int ok = sa != NULL && sb != NULL && gbb_save_state(a, sa, na) == GBB_OK &&
                   gbb_save_state(b, sb, nb) == GBB_OK && memcmp(sa, sb, na) == 0;
    free(sa);
    free(sb);
    return ok;
}

/* The final machine of the one-budget run, or NULL if the guest or any comparison failed. */
static gbb_instance *three_ways(view v, const prog *p, uint64_t total, uint64_t window) {
    static const uint64_t slices[] = { 48u, SLICE, 4000u };
    uint8_t *rom = malloc(ROM_SIZE);
    gbb_instance *once = NULL, *other = NULL, *carried = NULL, *spare = NULL;
    unsigned mid_transfer = 0;
    int ok = 0;
    if (rom == NULL || !build_rom(v, p, rom)) goto end;
    once = create(rom);
    carried = create(rom);
    spare = create(rom);
    if (once == NULL || carried == NULL || spare == NULL) goto end;
    if (!drive(&once, NULL, total, total, 0, NULL) || gbb_peek_ram(once, DONE) != 1) {
        fprintf(stderr, "%s: the guest did not finish\n", view_names[v]);
        goto end;
    }
    for (size_t i = 0; i < sizeof(slices) / sizeof(slices[0]); ++i) {
        gbb_destroy(other);
        other = create(rom);
        if (other == NULL || !drive(&other, NULL, total, slices[i], 0, NULL) || !same_state(once, other)) {
            fprintf(stderr, "%s: budgets of %u change the state\n", view_names[v], (unsigned)slices[i]);
            goto end;
        }
    }
    if (!drive(&carried, &spare, total, SLICE, window, &mid_transfer) || !same_state(once, carried)) {
        fprintf(stderr, "%s: save and load change the state\n", view_names[v]);
        goto end;
    }
    if (mid_transfer < 3u) {
        fprintf(stderr, "%s: only %u hand-overs during the transfer\n", view_names[v], mid_transfer);
        goto end;
    }
    ok = 1;
end:
    free(rom);
    gbb_destroy(other);
    gbb_destroy(carried);
    gbb_destroy(spare);
    if (!ok) { gbb_destroy(once); once = NULL; }
    return once;
}

static void finish(prog *p) {
    write_io(p, (uint8_t)DONE, 0x01);
    halt(p);
}

/* GDMA during an OAM DMA, both reading work RAM. Hardware treats the overlap specially; this core
 * runs the two independently, which is declared as cgb-dma-hdma-overlap. CGB mode only. */
static int case_overlap_gdma(void) {
    prog p = {0};
    write_io(&p, 0x40, 0x00);
    write_io(&p, 0x70, 0x02);
    ramp(&p, 0xD000, 0x20);
    ramp(&p, 0xC200, 0x80);
    write_io(&p, 0x46, 0xD0);
    write_io(&p, (uint8_t)IN_TRANSFER, 0x01);
    write_io(&p, 0x51, 0xC2); write_io(&p, 0x52, 0x00);
    write_io(&p, 0x53, 0x10); write_io(&p, 0x54, 0x00);
    write_io(&p, 0x55, 0x03);                       /* four blocks from C200 to 9000, all at once */
    ld_abs(&p, 0xFE00); ldh_st(&p, (uint8_t)RESULT);        /* OAM DMA still running */
    ldh_ld(&p, 0x55); ldh_st(&p, (uint8_t)(RESULT + 1u));   /* GDMA over */
    write_io(&p, (uint8_t)IN_TRANSFER, 0x00);
    wait_out(&p);
    copy(&p, 0xFE00, OAM_COPY, 0xA0);
    copy(&p, 0x9000, VRAM_COPY, 0x40);
    finish(&p);
    gbb_instance *m = three_ways(V_CGB, &p, 120000u, UINT64_MAX);
    REQUIRE(m != NULL);
    REQUIRE(gbb_peek_ram(m, 0xFF00u + RESULT) == 0xFF);
    REQUIRE(gbb_peek_ram(m, 0xFF00u + RESULT + 1u) == 0xFF);
    REQUIRE(oam_ramp(m, V_CGB, 0xD0, 0x20));
    for (unsigned i = 0; i < 64u; ++i)
        REQUIRE(gbb_peek_ram(m, (uint16_t)(VRAM_COPY + i)) == (uint8_t)(0x80u + i));
    gbb_destroy(m);
    PASS("cgb_dma_overlap_gdma");
    return 0;
}

/* A bank register written mid-transfer moves the source: a first run of bytes from the old bank,
 * the rest from the new one, and a conflicting read sees the new bank's byte. CGB mode only. */
static int bank_switch(const prog *p, uint8_t before, uint8_t after) {
    gbb_instance *m = three_ways(V_CGB, p, 120000u, UINT64_MAX);
    if (m == NULL) return 0;
    unsigned kept = 0;
    while (kept < 160u && gbb_peek_ram(m, (uint16_t)(OAM_COPY + kept)) == before) ++kept;
    int ok = kept > 0u && kept < 32u;
    for (unsigned i = kept; ok && i < 160u; ++i) ok = gbb_peek_ram(m, (uint16_t)(OAM_COPY + i)) == after;
    if (!ok) fprintf(stderr, "bank switch: %u bytes of %02X before %02X\n", kept, before, after);
    if (gbb_peek_ram(m, 0xFF00u + RESULT) != after) {
        fprintf(stderr, "bank switch: conflicting read got %02X, want %02X\n",
                gbb_peek_ram(m, 0xFF00u + RESULT), after);
        ok = 0;
    }
    gbb_destroy(m);
    return ok;
}

static void switch_mid_transfer(prog *p, uint8_t page, uint8_t reg, uint8_t bank, uint16_t read) {
    write_io(p, 0x46, page);
    write_io(p, (uint8_t)IN_TRANSFER, 0x01);
    nops(p, 4);
    write_io(p, reg, bank);
    nops(p, 4);
    ld_abs(p, read); ldh_st(p, (uint8_t)RESULT);
    nops(p, 40);                                    /* still transferring: room to save and load */
    write_io(p, (uint8_t)IN_TRANSFER, 0x00);
    wait_out(p);
    copy(p, 0xFE00, OAM_COPY, 0xA0);
    finish(p);
}

static int case_overlap_banks(void) {
    prog w = {0};                                   /* SVBK under a D0 transfer */
    write_io(&w, 0x40, 0x00);
    write_io(&w, 0x70, 0x02); fill(&w, 0xD000, 0x22);
    write_io(&w, 0x70, 0x03); fill(&w, 0xD000, 0x33);
    write_io(&w, 0x70, 0x02);
    poke(&w, 0xC000, 0x0F);
    switch_mid_transfer(&w, 0xD0, 0x70, 0x03, 0xC000);
    REQUIRE(bank_switch(&w, 0x22, 0x33));

    prog v = {0};                                   /* VBK under an 80 transfer */
    write_io(&v, 0x40, 0x00);
    write_io(&v, 0x4F, 0x01); fill(&v, 0x8000, 0x55); poke(&v, 0x9000, 0x0E);
    write_io(&v, 0x4F, 0x00); fill(&v, 0x8000, 0x44); poke(&v, 0x9000, 0x0F);
    switch_mid_transfer(&v, 0x80, 0x4F, 0x01, 0x9000);
    REQUIRE(bank_switch(&v, 0x44, 0x55));
    PASS("cgb_dma_overlap_banks");
    return 0;
}

/* STOP with KEY1 armed during a transfer: the transfer carries on through the pause. */
static int case_overlap_speed(void) {
    prog p = {0};
    write_io(&p, 0x40, 0x00);
    ramp(&p, 0xC000, 0x60);
    write_io(&p, 0x4D, 0x01);
    write_io(&p, 0x46, 0xC0);
    write_io(&p, (uint8_t)IN_TRANSFER, 0x01);
    emit2(&p, 0x10, 0x00);
    ldh_ld(&p, 0x4D); ldh_st(&p, (uint8_t)RESULT);
    write_io(&p, (uint8_t)IN_TRANSFER, 0x00);
    copy(&p, 0xFE00, OAM_COPY, 0xA0);
    finish(&p);
    /* The pause outlasts the transfer, which takes 640 half dots in double speed. */
    gbb_instance *m = three_ways(V_CGB, &p, 200000u, 400u);
    REQUIRE(m != NULL);
    REQUIRE(gbb_peek_ram(m, 0xFF00u + RESULT) == 0xFE);
    REQUIRE(oam_ramp(m, V_CGB, 0xC0, 0x60));
    gbb_destroy(m);
    PASS("cgb_dma_overlap_speed");
    return 0;
}

/* LCD on, object size and LCD off, all while the transfer runs. */
static int case_overlap_lcdc(void) {
    for (view v = V_CGB; v < V_COUNT; ++v) {
        prog p = {0};
        write_io(&p, 0x40, 0x00);
        ramp(&p, 0xC000, 0x30);
        write_io(&p, 0x46, 0xC0);
        write_io(&p, (uint8_t)IN_TRANSFER, 0x01);
        write_io(&p, 0x40, 0x93); nops(&p, 8);
        write_io(&p, 0x40, 0x97); nops(&p, 8);
        write_io(&p, 0x40, 0x00);
        write_io(&p, 0x40, 0x91);
        nops(&p, 20);
        write_io(&p, (uint8_t)IN_TRANSFER, 0x00);
        wait_out(&p);
        write_io(&p, 0x40, 0x00);
        copy(&p, 0xFE00, OAM_COPY, 0xA0);
        finish(&p);
        gbb_instance *m = three_ways(v, &p, 120000u, UINT64_MAX);
        REQUIRE(m != NULL);
        REQUIRE(oam_ramp(m, v, 0xC0, 0x30));
        gbb_destroy(m);
    }
    PASS("cgb_dma_overlap_lcdc");
    return 0;
}

/* ---- declared limits -------------------------------------------------------------------------- */

/* A write lost to a conflict leaves the byte in flight alone (cgb-dma-write-conflict-oam). Sources
 * disagree about hardware: some cells zero the OAM byte or give it the written value. */
static int write_conflict(view v, uint8_t page, uint8_t base, uint16_t target, int target_byte) {
    prog p = {0};
    routine r = {0};
    write_io(&p, 0x40, 0x00);
    poke(&p, 0x0000, 0x0A);
    ramp(&p, 0x8100, 0x80);
    ramp(&p, 0xA100, 0x20);
    ramp(&p, 0xC200, 0x60);
    poke(&p, 0x9000, 0x42); poke(&p, 0xA800, 0x3A); poke(&p, 0xCE00, 0xCE);
    r_dma(&r, page);
    for (unsigned i = 0; i < 10u; ++i) r_write(&r, target, 0x99);
    r_read(&r, 0xFE00);
    r_call(&p, &r);
    keep_after(&p, target, 0);
    copy(&p, 0xFE00, OAM_COPY, 0xA0);
    halt(&p);
    gbb_instance *m = run(v, &p);
    if (m == NULL) { fprintf(stderr, "harness failure %s source %02X\n", view_names[v], page); return 0; }
    int ok = same(m, v, page, "OAM read", 0xFF00u + RESULT, 0xFF);
    ok &= oam_ramp(m, v, page, base);
    if (target_byte >= 0) ok &= same(m, v, page, "conflicting write target", AFTER, (uint8_t)target_byte);
    gbb_destroy(m);
    return ok;
}

static int case_xfail_write_conflict_oam(void) {
    int no_corruption = 1;
    for (view v = V_CGB; v < V_COUNT; ++v) {
        no_corruption &= write_conflict(v, 0x21, ROM_RAMP_BASE, 0x6000, -1);
        no_corruption &= write_conflict(v, 0xA1, 0x20, 0xA800, 0x3A);
        no_corruption &= write_conflict(v, 0xC2, 0x60, 0xCE00, 0xCE);
        no_corruption &= write_conflict(v, 0x81, 0x80, 0x9000, 0x42);
    }
    REQUIRE(no_corruption);
    PASS("cgb_dma_xfail_write_conflict_oam");
    return 0;
}

/* E0-FF pages copy $FF (D-355) and conflict as a cartridge source. A cartridge that decodes those
 * addresses gives other bytes on hardware (cgb-dma-e0-source-cells). */
static int case_xfail_e0_source(void) {
    static const uint8_t page[] = { 0xE0, 0xF0, 0xFE, 0xFF };
    int e0_matrix_ok = 1;
    for (view v = V_CGB; v < V_COUNT; ++v)
        for (size_t i = 0; i < sizeof(page); ++i) {
            const column want = cart_column(page[i], 0xFF);
            e0_matrix_ok &= matrix_column(v, page[i], 0xFF, &want, 0);
        }
    REQUIRE(e0_matrix_ok);
    PASS("cgb_dma_xfail_e0_source");
    return 0;
}

/* Operand bytes are read as of the start of the instruction (cgb-dma-operand-sample-time). The guest
 * runs from work RAM during a work RAM transfer whose bytes alternate LD B,d8 ($06) and LD C,d8
 * ($0E). Every two-cycle load then meets the same one of the two, so the operand is the opcode byte
 * again. Hardware reads the operand a cycle later and would get the other byte. */
static int case_xfail_operand_sample_time(void) {
    for (view v = V_CGB; v < V_COUNT; ++v) {
        prog p = {0};
        write_io(&p, 0x40, 0x00);
        emit3(&p, 0x21, 0xC000); emit2(&p, 0x06, 0x50);     /* 80 pairs of 06 0E */
        ld_a(&p, 0x06); emit(&p, 0x22); ld_a(&p, 0x0E); emit(&p, 0x22);
        emit(&p, 0x05); emit2(&p, 0x20, 0xF7);
        emit3(&p, 0x21, 0xD800); emit2(&p, 0x06, 0x00);     /* 256 NOPs at D800 */
        emit(&p, 0xAF); emit(&p, 0x22); emit(&p, 0x05); emit2(&p, 0x20, 0xFC);
        const size_t low_at = p.n + 1u; poke(&p, 0xD901, 0x00);
        const size_t high_at = p.n + 1u; poke(&p, 0xD902, 0x00);
        poke(&p, 0xD900, 0xC3);                             /* and a jump back after them */
        emit3(&p, 0x01, 0x0000);                            /* LD BC,0 */
        write_io(&p, 0x46, 0xC0);
        emit3(&p, 0xC3, 0xD800);
        const uint16_t back = (uint16_t)(CODE_AT + p.n);
        p.b[low_at] = (uint8_t)back;
        p.b[high_at] = (uint8_t)(back >> 8);
        emit(&p, 0x78); ldh_st(&p, (uint8_t)RESULT);        /* LD A,B */
        emit(&p, 0x79); ldh_st(&p, (uint8_t)(RESULT + 1u)); /* LD A,C */
        copy(&p, 0xFE00, OAM_COPY, 0xA0);
        halt(&p);
        gbb_instance *m = run(v, &p);
        REQUIRE(m != NULL);
        const uint8_t b = gbb_peek_ram(m, 0xFF00u + RESULT), c = gbb_peek_ram(m, 0xFF00u + RESULT + 1u);
        REQUIRE(b == 0x00 || b == 0x06);
        REQUIRE(c == 0x00 || c == 0x0E);
        REQUIRE(b != 0x00 || c != 0x00);                    /* it did execute the DMA's bytes */
        for (unsigned i = 0; i < 160u; ++i)
            REQUIRE(gbb_peek_ram(m, (uint16_t)(OAM_COPY + i)) == ((i & 1u) != 0 ? 0x0E : 0x06));
        gbb_destroy(m);
    }
    PASS("cgb_dma_xfail_operand_sample_time");
    return 0;
}

/* The captures are single speed; the same rule is applied in double speed
 * (cgb-dma-double-speed-uncaptured). CGB mode only. */
static int case_xfail_double_speed(void) {
    const column low = cart_column(0x20, ROM_LOW_BYTE), high = cart_column(0x30, ROM_HIGH_BYTE);
    const column wram = wram_column(WRAM_C_BYTE), vram = vram_column(VRAM_BYTE);
    int double_matrix_ok = matrix_column(V_CGB, 0x20, ROM_LOW_BYTE, &low, 1);
    double_matrix_ok &= matrix_column(V_CGB, 0x30, ROM_HIGH_BYTE, &high, 1);
    double_matrix_ok &= matrix_column(V_CGB, 0xC0, WRAM_C_BYTE, &wram, 1);
    double_matrix_ok &= matrix_column(V_CGB, 0x80, VRAM_BYTE, &vram, 1);
    REQUIRE(double_matrix_ok);
    PASS("cgb_dma_xfail_double_speed");
    return 0;
}

/* A guest that never writes P1 reads $FF on the CGB profile, during a transfer and after it: the
 * bootless post-boot value. The hardware capture reads $CF (cgb-dma-capture-joyp-post-boot). */
static int case_xfail_joyp_post_boot(void) {
    static const uint8_t page[] = { 0xC0, 0x20 };
    for (size_t i = 0; i < sizeof(page); ++i) {
        prog p = {0};
        routine r = {0};
        matrix_memory(&p);
        r_dma(&r, page[i]);
        r_read(&r, 0xFF00);
        r_read(&r, 0xFE00);
        r_call(&p, &r);
        keep_after(&p, 0xFF00, 0);
        halt(&p);
        gbb_instance *m = run(V_CGB, &p);
        REQUIRE(m != NULL);
        REQUIRE(gbb_peek_ram(m, 0xFF00u + RESULT) == 0xFF);
        REQUIRE(gbb_peek_ram(m, 0xFF00u + RESULT + 1u) == 0xFF);
        REQUIRE(gbb_peek_ram(m, AFTER) == 0xFF);
        gbb_destroy(m);
    }
    PASS("cgb_dma_xfail_joyp_post_boot");
    return 0;
}

/* ---- committed guests ------------------------------------------------------------------------- */
#define GUEST_ROM_SIZE 32768u

/* Exactly `size` bytes of dir/name, no more and no fewer. */
static int read_exact(const char *dir, const char *name, uint8_t *out, size_t size) {
    char path[1024];
    if (snprintf(path, sizeof(path), "%s/%s", dir, name) >= (int)sizeof(path)) return 0;
    FILE *f = fopen(path, "rb");
    if (f == NULL) { fprintf(stderr, "cannot open %s\n", path); return 0; }
    const int ok = fread(out, 1u, size, f) == size && fgetc(f) == EOF;
    fclose(f);
    if (!ok) fprintf(stderr, "%s is not %u bytes\n", name, (unsigned)size);
    return ok;
}

/* Run dir/name until it halts or `timeout` half dots pass. NULL if it could not be loaded. A guest
 * that does not halt is returned too, with *halted zero, so a failing run can still say what it saw. */
static gbb_instance *run_file(const char *dir, const char *name, gbb_profile profile, uint64_t timeout,
                              int *halted) {
    uint8_t *rom = malloc(GUEST_ROM_SIZE);
    gbb_instance *m = NULL;
    *halted = 0;
    if (rom != NULL && read_exact(dir, name, rom, GUEST_ROM_SIZE) &&
        (gbb_create(profile, &m) != GBB_OK || gbb_load_rom(m, rom, GUEST_ROM_SIZE) != GBB_OK)) {
        fprintf(stderr, "%s does not load\n", name);
        gbb_destroy(m);
        m = NULL;
    }
    free(rom);
    for (uint64_t done = 0; m != NULL && !*halted && done < timeout;) {
        const gbb_run_result r = gbb_run(m, 400000u, NULL, 0);
        if (r.reason == GBB_STOP_HALTED_IDLE) *halted = 1;
        else if (r.reason != GBB_STOP_BUDGET || r.consumed_half_dots == 0) break;
        done += r.consumed_half_dots;
    }
    return m;
}

/* ---- the authored cart ------------------------------------------------------------------------
 * C000 is the verdict, C001 the run kind, C002..C00A one byte for each of cells 1..9
 * (fixtures/cgb-dma-bus/manifest.json "protocol"): $01 pass, $FF fail, $00 not run. */
#define BUS_CELLS 9u
#define BUS_TIMEOUT 2000000u

static void list_cells(const uint8_t *got, int not_run) {
    unsigned listed = 0;
    for (unsigned i = 0; i < BUS_CELLS; ++i)
        if (not_run ? got[i] == 0x00 : got[i] != 0x00 && got[i] != 0x01) {
            printf(" %u", i + 1u);
            ++listed;
        }
    if (listed == 0) printf(" -");
}

static int bus_guest(const char *dir, const char *name, gbb_profile profile, uint8_t verdict,
                     uint8_t kind, const uint8_t *cells) {
    int halted = 0;
    gbb_instance *m = run_file(dir, name, profile, BUS_TIMEOUT, &halted);
    if (m == NULL) return 0;
    uint8_t got[BUS_CELLS];
    for (unsigned i = 0; i < BUS_CELLS; ++i) got[i] = gbb_peek_ram(m, (uint16_t)(0xC002u + i));
    const uint8_t got_verdict = gbb_peek_ram(m, 0xC000u), got_kind = gbb_peek_ram(m, 0xC001u);
    gbb_destroy(m);
    printf("%s: halted %d verdict %02X kind %u; cells failed:", name, halted, got_verdict, got_kind);
    list_cells(got, 0);
    printf(" not run:");
    list_cells(got, 1);
    printf("\n");
    return halted && got_verdict == verdict && got_kind == kind && memcmp(got, cells, BUS_CELLS) == 0;
}

static const uint8_t ALL_CELLS_PASS[BUS_CELLS] = { 1, 1, 1, 1, 1, 1, 1, 1, 1 };

static int case_fixture_cgb(const char *dir) {
    REQUIRE(bus_guest(dir, "bus-cgb.gb", GBB_PROFILE_CGB_CPU_E, 0xA5, 1, ALL_CELLS_PASS));
    PASS("cgb_dma_fixture_cgb");
    return 0;
}

static int case_fixture_compat(const char *dir) {
    REQUIRE(bus_guest(dir, "bus-dmg-header.gb", GBB_PROFILE_CGB_CPU_E, 0xA5, 2, ALL_CELLS_PASS));
    PASS("cgb_dma_fixture_compat");
    return 0;
}

/* On the DMG profile the sprite copy blocks every bus, so cell 1's wait loop never returns: the
 * guest lands in its trap, which fails cells 1 and 4 and runs nothing else. */
static int case_fixture_dmg_baseline(const char *dir) {
    static const uint8_t trapped[BUS_CELLS] = { 0xFF, 0, 0, 0xFF, 0, 0, 0, 0, 0 };
    REQUIRE(bus_guest(dir, "bus-dmg-header.gb", GBB_PROFILE_DMG_CPU_B, 0xEE, 3, trapped));
    PASS("cgb_dma_fixture_dmg_baseline");
    return 0;
}

/* ---- the hardware captures --------------------------------------------------------------------
 * The ported test reads 16 CPU addresses while a transfer runs from each of 16 source pages, and
 * stores the 256 bytes at A000-A0FF (row = source, column = address), then 12 34 56 78. */
#define CAPTURE_SIZE 260u
#define CAPTURE_TIMEOUT 16000000u
#define CART_RAM_SIZE 32768u

static const uint16_t capture_at[16] = { 0x0000, 0x4000, 0x8000, 0x9000, 0xA000, 0xB000, 0xC000, 0xD000,
                                         0xE000, 0xE800, 0xF000, 0xF800, 0xFC00, 0xFD00, 0xFE00, 0xFF00 };

typedef enum { BUS_CART, BUS_VRAM, BUS_WRAM } bus_name;

/* The bus an address below FE00 is on. A transfer source in E0-FF is on the cartridge bus. */
static bus_name target_bus(uint16_t at) {
    if (at >= 0xC000u) return BUS_WRAM;
    return at >= 0x8000u && at < 0xA000u ? BUS_VRAM : BUS_CART;
}
static bus_name source_bus(uint16_t at) { return at >= 0xE000u ? BUS_CART : target_bus(at); }

/* How a cell relates to the rule, so that a failure says which part of it broke. */
typedef enum { CELL_SAME_BUS, CELL_FREE_BUS, CELL_REMAPPED, CELL_OAM, CELL_KINDS } cell_kind;

static cell_kind kind_of(uint16_t source, uint16_t at) {
    if (at >= 0xFE00u) return CELL_OAM;
    if (target_bus(at) == source_bus(source)) return CELL_SAME_BUS;
    if (target_bus(at) == BUS_WRAM && source_bus(source) == BUS_CART) return CELL_REMAPPED;
    return CELL_FREE_BUS;
}

/* Every cell must match the capture, with two declared differences. E0-FF sources give $FF here
 * (D-355) where the capture's cartridge answered, which shows in the cartridge-bus columns of those
 * eight rows. In CGB mode the joypad column is the bootless P1 value ($FF) where the capture, taken
 * after a boot ROM, reads $CF. */
static int capture_case(const char *dir, const char *rom_name, const char *capture_name, int compat) {
    uint8_t want[CAPTURE_SIZE];
    uint8_t *ram = malloc(CART_RAM_SIZE);
    gbb_instance *m = NULL;
    size_t ram_size = 0;
    int halted = 0;
    int ok = ram != NULL && read_exact(dir, capture_name, want, CAPTURE_SIZE);
    if (ok) m = run_file(dir, rom_name, GBB_PROFILE_CGB_CPU_E, CAPTURE_TIMEOUT, &halted);
    ok = ok && m != NULL && halted && gbb_battery_size(m, &ram_size) == GBB_OK && ram_size == CART_RAM_SIZE &&
         gbb_copy_battery(m, ram, CART_RAM_SIZE) == GBB_OK;
    gbb_destroy(m);
    if (!ok) {
        fprintf(stderr, "harness failure %s (halted %d)\n", rom_name, halted);
        free(ram);
        return 0;
    }

    unsigned equal = 0, explained = 0, joypad = 0, joypad_wrong = 0, unexplained[CELL_KINDS] = { 0 };
    for (unsigned row = 0; row < 16u; ++row)
        for (unsigned col = 0; col < 16u; ++col) {
            const uint16_t source = capture_at[row], at = capture_at[col];
            const uint8_t hardware = want[row * 16u + col], got = ram[row * 16u + col];
            if (at == 0xFF00u) { /* the joypad register, not a DMA cell */
                if (compat ? hardware == 0xFF && got == 0xFF : hardware == 0xCF && got == 0xFF) ++joypad;
                else ++joypad_wrong;
                continue;
            }
            if (got == hardware) { ++equal; continue; }
            if (source >= 0xE000u && at < 0xFE00u && target_bus(at) == BUS_CART && got == 0xFF) {
                ++explained;
                continue;
            }
            ++unexplained[kind_of(source, at)];
            fprintf(stderr, "source %02X read %04X: got %02X, hardware %02X\n",
                    (unsigned)(source >> 8), at, got, hardware);
        }
    const int trailer = memcmp(ram + 256, want + 256, 4) == 0;
    free(ram);
    printf("%s: equal=%u explained=%u joypad=%u joypad-wrong=%u trailer=%d\n",
           rom_name, equal, explained, joypad, joypad_wrong, trailer);
    printf("unexplained: same-bus=%u free-bus=%u remapped=%u oam=%u\n", unexplained[CELL_SAME_BUS],
           unexplained[CELL_FREE_BUS], unexplained[CELL_REMAPPED], unexplained[CELL_OAM]);
    return trailer && equal == 208u && explained == 32u && joypad == 16u && joypad_wrong == 0u;
}

static int case_capture_gbc(const char *dir) {
    REQUIRE(capture_case(dir, "dma-valid-sources-cgb.gb", "real-gbc-gbc-mode.sav", 0));
    PASS("cgb_dma_capture_gbc");
    return 0;
}

static int case_capture_dmg_mode(const char *dir) {
    REQUIRE(capture_case(dir, "dma-valid-sources-compat.gb", "real-gbc-dmg-mode.sav", 1));
    PASS("cgb_dma_capture_dmg_mode");
    return 0;
}

int main(int argc, char **argv) {
    static const struct { const char *name; int (*fn)(const char *); } file_cases[] = {
        { "fixture_cgb", case_fixture_cgb },
        { "fixture_compat", case_fixture_compat },
        { "fixture_dmg_baseline", case_fixture_dmg_baseline },
        { "capture_gbc", case_capture_gbc },
        { "capture_dmg_mode", case_capture_dmg_mode },
    };
    static const struct { const char *name; int (*fn)(void); } cases[] = {
        { "oam_range", case_oam_range },
        { "cart_source", case_cart_source },
        { "wram_source", case_wram_source },
        { "vram_source", case_vram_source },
        { "high_io", case_high_io },
        { "overlap_gdma", case_overlap_gdma },
        { "overlap_banks", case_overlap_banks },
        { "overlap_speed", case_overlap_speed },
        { "overlap_lcdc", case_overlap_lcdc },
        { "xfail_write_conflict_oam", case_xfail_write_conflict_oam },
        { "xfail_e0_source", case_xfail_e0_source },
        { "xfail_operand_sample_time", case_xfail_operand_sample_time },
        { "xfail_double_speed", case_xfail_double_speed },
        { "xfail_joyp_post_boot", case_xfail_joyp_post_boot },
    };
    if (argc == 2)
        for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i)
            if (strcmp(argv[1], cases[i].name) == 0) return cases[i].fn();
    if (argc == 3)
        for (size_t i = 0; i < sizeof(file_cases) / sizeof(file_cases[0]); ++i)
            if (strcmp(argv[1], file_cases[i].name) == 0) return file_cases[i].fn(argv[2]);
    fprintf(stderr, "usage: test_cgb_dma <case> [fixture directory]\n");
    return 2;
}
