#include "gabbaboy/gabbaboy.h"
#include "gabbaboy_test.h"
#include "gbb_accept_input.h"

#include <stdlib.h>
#include <string.h>

#if defined(__GNUC__) || defined(__clang__)
#define GBB_MAYBE_UNUSED __attribute__((unused))
#else
#define GBB_MAYBE_UNUSED
#endif

typedef struct {
    uint32_t h[8];
    uint64_t bits;
    uint8_t block[64];
    size_t used;
} state_sha256_ctx;

static const uint32_t state_sha256_k[64] = {
    0x428a2f98u,0x71374491u,0xb5c0fbcfu,0xe9b5dba5u,0x3956c25bu,0x59f111f1u,0x923f82a4u,0xab1c5ed5u,
    0xd807aa98u,0x12835b01u,0x243185beu,0x550c7dc3u,0x72be5d74u,0x80deb1feu,0x9bdc06a7u,0xc19bf174u,
    0xe49b69c1u,0xefbe4786u,0x0fc19dc6u,0x240ca1ccu,0x2de92c6fu,0x4a7484aau,0x5cb0a9dcu,0x76f988dau,
    0x983e5152u,0xa831c66du,0xb00327c8u,0xbf597fc7u,0xc6e00bf3u,0xd5a79147u,0x06ca6351u,0x14292967u,
    0x27b70a85u,0x2e1b2138u,0x4d2c6dfcu,0x53380d13u,0x650a7354u,0x766a0abbu,0x81c2c92eu,0x92722c85u,
    0xa2bfe8a1u,0xa81a664bu,0xc24b8b70u,0xc76c51a3u,0xd192e819u,0xd6990624u,0xf40e3585u,0x106aa070u,
    0x19a4c116u,0x1e376c08u,0x2748774cu,0x34b0bcb5u,0x391c0cb3u,0x4ed8aa4au,0x5b9cca4fu,0x682e6ff3u,
    0x748f82eeu,0x78a5636fu,0x84c87814u,0x8cc70208u,0x90befffau,0xa4506cebu,0xbef9a3f7u,0xc67178f2u
};

#if defined(GBB_TEST_STATE_HASH_COUNTER)
static uint64_t state_sha256_test_calls;
static uint64_t state_sha256_test_bytes;
#endif

/* MODEL: BOTH GATE-00 basis="state persistence preserves profile identity without emulating hardware" */
static uint32_t state_sha256_rotr(uint32_t value, unsigned bits) {
    return (value >> bits) | (value << (32u - bits));
}

/* MODEL: BOTH GATE-00 basis="state persistence preserves profile identity without emulating hardware" */
static void state_sha256_transform(state_sha256_ctx *ctx, const uint8_t block[64]) {
    uint32_t words[64];
    for (unsigned i = 0u; i < 16u; ++i) {
        const unsigned at = i * 4u;
        words[i] = ((uint32_t)block[at] << 24) | ((uint32_t)block[at + 1u] << 16) |
                   ((uint32_t)block[at + 2u] << 8) | block[at + 3u];
    }
    for (unsigned i = 16u; i < 64u; ++i) {
        const uint32_t x = words[i - 15u];
        const uint32_t y = words[i - 2u];
        const uint32_t s0 = state_sha256_rotr(x, 7u) ^ state_sha256_rotr(x, 18u) ^ (x >> 3);
        const uint32_t s1 = state_sha256_rotr(y, 17u) ^ state_sha256_rotr(y, 19u) ^ (y >> 10);
        words[i] = words[i - 16u] + s0 + words[i - 7u] + s1;
    }
    uint32_t a = ctx->h[0], b = ctx->h[1], c = ctx->h[2], d = ctx->h[3];
    uint32_t e = ctx->h[4], f = ctx->h[5], g = ctx->h[6], h = ctx->h[7];
    for (unsigned i = 0u; i < 64u; ++i) {
        const uint32_t s1 = state_sha256_rotr(e, 6u) ^ state_sha256_rotr(e, 11u) ^ state_sha256_rotr(e, 25u);
        const uint32_t choose = (e & f) ^ (~e & g);
        const uint32_t temp1 = h + s1 + choose + state_sha256_k[i] + words[i];
        const uint32_t s0 = state_sha256_rotr(a, 2u) ^ state_sha256_rotr(a, 13u) ^ state_sha256_rotr(a, 22u);
        const uint32_t majority = (a & b) ^ (a & c) ^ (b & c);
        const uint32_t temp2 = s0 + majority;
        h = g; g = f; f = e; e = d + temp1; d = c; c = b; b = a; a = temp1 + temp2;
    }
    ctx->h[0] += a; ctx->h[1] += b; ctx->h[2] += c; ctx->h[3] += d;
    ctx->h[4] += e; ctx->h[5] += f; ctx->h[6] += g; ctx->h[7] += h;
}

/* MODEL: BOTH GATE-00 basis="state persistence preserves profile identity without emulating hardware" */
static void state_sha256(const uint8_t *bytes, size_t length, uint8_t digest[32]) {
#if defined(GBB_TEST_STATE_HASH_COUNTER)
    ++state_sha256_test_calls;
    state_sha256_test_bytes += (uint64_t)length;
#endif
    state_sha256_ctx ctx = {
        { 0x6a09e667u,0xbb67ae85u,0x3c6ef372u,0xa54ff53au,
          0x510e527fu,0x9b05688cu,0x1f83d9abu,0x5be0cd19u },
        0u, { 0u }, 0u
    };
    ctx.bits = (uint64_t)length * 8u;
    while (length != 0u) {
        size_t copy = sizeof(ctx.block) - ctx.used;
        if (copy > length) copy = length;
        memcpy(ctx.block + ctx.used, bytes, copy);
        ctx.used += copy;
        bytes += copy;
        length -= copy;
        if (ctx.used == sizeof(ctx.block)) {
            state_sha256_transform(&ctx, ctx.block);
            ctx.used = 0u;
        }
    }
    ctx.block[ctx.used++] = 0x80u;
    if (ctx.used > 56u) {
        memset(ctx.block + ctx.used, 0, sizeof(ctx.block) - ctx.used);
        state_sha256_transform(&ctx, ctx.block);
        ctx.used = 0u;
    }
    memset(ctx.block + ctx.used, 0, 56u - ctx.used);
    for (unsigned i = 0u; i < 8u; ++i)
        ctx.block[63u - i] = (uint8_t)(ctx.bits >> (i * 8u));
    state_sha256_transform(&ctx, ctx.block);
    for (unsigned i = 0u; i < 8u; ++i) {
        digest[i * 4u] = (uint8_t)(ctx.h[i] >> 24);
        digest[i * 4u + 1u] = (uint8_t)(ctx.h[i] >> 16);
        digest[i * 4u + 2u] = (uint8_t)(ctx.h[i] >> 8);
        digest[i * 4u + 3u] = (uint8_t)ctx.h[i];
    }
}

#ifndef GBB_P13_MUT
#define GBB_P13_MUT(n) 0u
#endif
#ifndef GBB_P13_DURATION_OFFSET
#define GBB_P13_DURATION_OFFSET 0
#endif
#ifndef GBB_TEST_CGB_PCM_SWAP_NIBBLES
#define GBB_TEST_CGB_PCM_SWAP_NIBBLES 0
#endif
#ifndef GBB_TEST_CGB_PCM_ROUTING_COUPLED
#define GBB_TEST_CGB_PCM_ROUTING_COUPLED 0
#endif
#ifndef GBB_TEST_CGB_PCM_WRITABLE
#define GBB_TEST_CGB_PCM_WRITABLE 0
#endif
#ifndef GBB_TEST_CGB_APU_DIRECT_RAM
#define GBB_TEST_CGB_APU_DIRECT_RAM 0
#endif


#define GBB_INPUT_EVENT_CAPACITY 64u
#define GBB_DIAGNOSTIC_OPERATION_RESERVE 16u
#define GBB_FRAME_WIDTH 160u
#define GBB_FRAME_HEIGHT 144u
#define GBB_FRAME_PIXELS (GBB_FRAME_WIDTH * GBB_FRAME_HEIGHT)
#define GBB_OAM_BYTES 160u
#define GBB_VRAM_BANKS 2u
#define GBB_VRAM_BANK_SIZE 8192u
#define GBB_WRAM_BANKS 8u
#define GBB_WRAM_BANK_SIZE 4096u
/* Half-dot timeline (D-070): one uint64_t half-dot counter is the single clock for normal and
 * double speed. A CPU T-cycle is 2 half-dots normal, 1 double; a PPU dot is always 2. */
#define GBB_MASTER_HALF_DOTS_PER_SECOND UINT64_C(8388608)
#define GBB_HALF_DOTS_PER_T_NORMAL 2u
#define GBB_HALF_DOTS_PER_T_DOUBLE 1u
#define GBB_T_PER_M 4u
/* SameBoy 0x20008 minus its 4 T IME=0 adjustment; confirmed in committed-core window
 * [0x20004,0x20007] at revision 2e78a48 and re-measured by age_stall_window. */
#define GBB_SPEED_SWITCH_STALL_T 0x20004u
/* 2 M expressed in normal-speed half-dots; instruction_cost applies >> double_speed once. */
#define GBB_STOP_SWITCH_COST_HALF_DOTS 16u
#define GBB_STALL_NONE 0u
#define GBB_STALL_SPEED_SWITCH 1u
#define GBB_STALL_SWITCH_REALIGN 2u
#define GBB_HALF_DOTS_PER_DOT 2u
#define GBB_DOTS_PER_LINE 456u
#define GBB_LINES_PER_FRAME 154u
#define GBB_DMA_BYTE_PERIOD_HALF_DOTS 8u
#define GBB_LINE_OBJECT_LIMIT 10u
#define GBB_PPU_FIFO_CAPACITY 16u
enum {
    PPU_FETCH_STAGE_MAP_ADDRESS = 0,
    PPU_FETCH_STAGE_MAP_DATA,
    PPU_FETCH_STAGE_LOW_ADDRESS,
    PPU_FETCH_STAGE_LOW_DATA,
    PPU_FETCH_STAGE_HIGH_ADDRESS,
    PPU_FETCH_STAGE_HIGH_DATA,
    PPU_FETCH_STAGE_DRAIN,
    PPU_FETCH_STAGE_PUSH
};
enum {
    PPU_OBJECT_STAGE_IDLE = 0,
    PPU_OBJECT_STAGE_LOW_ADDRESS,
    PPU_OBJECT_STAGE_LOW_DATA,
    PPU_OBJECT_STAGE_HIGH_ADDRESS,
    PPU_OBJECT_STAGE_HIGH_DATA,
    PPU_OBJECT_STAGE_MERGE,
    PPU_OBJECT_STAGE_WAIT
};
enum {
    PPU_DMG_OWNER_BACKGROUND = 0,
    PPU_DMG_OWNER_OBJECT = 1
};
#define GBB_AUDIO_CLOCK_HALF_DOTS UINT64_C(8388608)
#define GBB_AUDIO_SAMPLE_RATE UINT64_C(48000)
#define GBB_AUDIO_EVENT_PHASES 8u
#define GBB_AUDIO_EVENT_TAPS 16u
#define GBB_STATE_TIME_LIMIT (UINT64_C(1) << 62)
/* Pan Docs: the output capacitor keeps 0.999958 (DMG) or 0.998943 (CGB) of its charge per dot;
 * these are those factors over the 87.38 dots of one output sample. */
#define GBB_AUDIO_HPF_DMG_Q15 32648
#define GBB_AUDIO_HPF_CGB_Q15 29876
/* The channel timers count half-dots. A pulse duty step lasts (2048-frequency)*4 dots and a wave
 * sample (2048-frequency)*2 dots, so frequency 0 gives the longest reloads. */
#define GBB_APU_PULSE_HALF_DOTS 8u
#define GBB_APU_WAVE_HALF_DOTS 4u
#define GBB_APU_PULSE_TIMER_MAX (2048u * GBB_APU_PULSE_HALF_DOTS)
#define GBB_APU_WAVE_TIMER_MAX (2048u * GBB_APU_WAVE_HALF_DOTS)
/* NR43 permits divisor 112 and shift 15; apu_noise_period multiplies by 2. */
#define GBB_APU_NOISE_TIMER_MAX (UINT32_C(112) << 16)
/* Pan Docs maps each DAC to -1..1 (unit = 16384 here) and sums four channels,
 * so a side spans +/-4 units; NR50 then scales it by (volume+1)/8. One s16
 * full scale (32768) must therefore hold 4 units * 8/8, i.e. the product of
 * unit samples and the (volume+1) multiplier (1..8) is divided by 16.
 * Without this headroom one full-volume channel at NR50=$77 was 3.5x s16. */
#define GBB_AUDIO_MIX_HEADROOM_DIV 16
_Static_assert(GBB_AUDIO_SAMPLE_RATE < GBB_AUDIO_CLOCK_HALF_DOTS,
               "one half-dot can emit at most one audio sample");
typedef struct {
    uint8_t sweep, duty_length, envelope, frequency_low, control;
    uint16_t length, frequency, timer, sweep_shadow;
    uint8_t phase, volume, envelope_timer, sweep_timer;
    int enabled, sweep_enabled, sweep_negate_used;
} apu_pulse_channel;
typedef struct {
    uint8_t dac, length_reg, level, frequency_low, control;
    uint8_t sample_buffer;
    uint8_t ram[16], position;
    uint16_t length, timer;
    int enabled;
} apu_wave_channel;
typedef struct {
    uint8_t length_reg, envelope, polynomial, control, volume, envelope_timer;
    uint16_t length, lfsr;
    uint32_t timer;
    int enabled;
} apu_noise_channel;
/* ======================= Cartridge mapper ===================================
 * Every cartridge decision lives in this section. A static const row per
 * accepted cartridge-type byte is looked up once at load; the instance then
 * carries only the plain-integer cart_state, and read8/write8 dispatch with
 * switch (kind). No function pointers: the hot path stays a stored-byte test.
 * ===========================================================================*/
/* MBC5 carts reach 8 MiB (512 banks); every other accepted or unknown type
 * keeps the original 2 MiB early ceiling so its loader result never changes. */
#define GBB_MAX_ROM_SIZE ((size_t)8u * 1024u * 1024u)
#define GBB_LEGACY_MAX_ROM_SIZE ((size_t)2u * 1024u * 1024u)
/* MBC3 ($0F-$13) decodes seven ROM bank bits; ROM code $07 (4 MiB) is the MBC30
 * variant and is rejected after the checksum, so 4 MiB is only the early ceiling. */
#define GBB_MBC3_MAX_ROM_SIZE ((size_t)4u * 1024u * 1024u)

/* ROM_ONLY must stay 0 so a calloc-zeroed instance is a ROM-only cartridge. */
typedef enum { CART_ROM_ONLY = 0, CART_MBC1 = 1, CART_MBC2 = 2, CART_MBC5 = 3,
       CART_MBC3 = 4 } cart_kind;

typedef enum {
    CART_RAM_NONE = 0,     /* RAM code must be $00 */
    CART_RAM_8K_OR_32K = 1, /* code $02 = 8 KiB; $03 = 32 KiB on small ROMs */
    CART_RAM_MBC2 = 2,      /* built-in 512 nibbles; header RAM code must be $00 */
    CART_RAM_MBC5 = 3,      /* codes $02/$03/$05/$04 = 8/32/64/128 KiB */
    CART_RAM_MBC3 = 4       /* codes $02/$03 = 8/32 KiB; $05 is the MBC30 marker only */
} cart_ram_rule;

/* MBC2 has 512 x 4-bit cells inside the mapper chip. We store each as a byte
 * in canonical form 0xF0 | nibble, because the upper data lines float high. */
#define MBC2_RAM_BYTES 512u

typedef struct {
    uint8_t kind;
    uint8_t ram_window_mapped;
    uint8_t has_battery;
    uint8_t has_timer;
    uint8_t has_rumble;
    uint8_t rom_bank_lo;
    uint8_t rom_bank_hi;
    uint8_t ram_bank;
    uint8_t ram_enabled;
    uint8_t mbc1_mode;
    uint8_t rumble_on;
    uint64_t rumble_changes;
    /* MBC3 RTC (D-07): lazy, anchored on emulated time_half_dots. The live
     * registers hold the clock as of rtc_synced_at; rtc_l holds the bytes the
     * guest reads (S, M, H, DL, DH) until the next latch. rtc_sub counts
     * half-dots inside the current second (< 2^23). */
    uint8_t rtc_s, rtc_m, rtc_h, rtc_dl, rtc_dh;
    uint8_t rtc_l[5];
    uint8_t rtc_latch_prev;
    uint32_t rtc_sub;
    uint64_t rtc_synced_at;
} cart_state;

static int rtc_fields_equal(const cart_state *a, const cart_state *b);

typedef struct {
    uint8_t type;
    uint8_t kind;
    uint8_t ram_window_mapped;
    uint8_t has_battery;
    uint8_t has_timer;
    uint8_t has_rumble;
    uint8_t max_rom_code;
    uint8_t ram_rule;
    uint8_t ram32_max_rom_code; /* MBC1: 32 KiB RAM needs a ROM code at most this */
    size_t early_ceiling_bytes; /* ROM size ceiling checked before type support */
} cart_type_row;

static const cart_type_row cart_type_table[] = {
    /* type kind          window batt timer rumble maxrom ram rule           ram32 ceiling */
    { 0x00u, CART_ROM_ONLY, 0u, 0u, 0u, 0u, 0x00u, CART_RAM_NONE,      0u,    GBB_LEGACY_MAX_ROM_SIZE },
    { 0x01u, CART_MBC1,     1u, 0u, 0u, 0u, 0x06u, CART_RAM_NONE,      0u,    GBB_LEGACY_MAX_ROM_SIZE },
    { 0x02u, CART_MBC1,     1u, 0u, 0u, 0u, 0x06u, CART_RAM_8K_OR_32K, 0x04u, GBB_LEGACY_MAX_ROM_SIZE },
    { 0x03u, CART_MBC1,     1u, 1u, 0u, 0u, 0x06u, CART_RAM_8K_OR_32K, 0x04u, GBB_LEGACY_MAX_ROM_SIZE },
    { 0x05u, CART_MBC2,     1u, 0u, 0u, 0u, 0x03u, CART_RAM_MBC2,      0u,    GBB_LEGACY_MAX_ROM_SIZE },
    { 0x06u, CART_MBC2,     1u, 1u, 0u, 0u, 0x03u, CART_RAM_MBC2,      0u,    GBB_LEGACY_MAX_ROM_SIZE },
    { 0x0Fu, CART_MBC3,     1u, 1u, 1u, 0u, 0x07u, CART_RAM_NONE,      0u,    GBB_MBC3_MAX_ROM_SIZE },
    { 0x10u, CART_MBC3,     1u, 1u, 1u, 0u, 0x07u, CART_RAM_MBC3,      0u,    GBB_MBC3_MAX_ROM_SIZE },
    { 0x11u, CART_MBC3,     1u, 0u, 0u, 0u, 0x07u, CART_RAM_NONE,      0u,    GBB_MBC3_MAX_ROM_SIZE },
    { 0x12u, CART_MBC3,     1u, 0u, 0u, 0u, 0x07u, CART_RAM_MBC3,      0u,    GBB_MBC3_MAX_ROM_SIZE },
    { 0x13u, CART_MBC3,     1u, 1u, 0u, 0u, 0x07u, CART_RAM_MBC3,      0u,    GBB_MBC3_MAX_ROM_SIZE },
    { 0x19u, CART_MBC5,     1u, 0u, 0u, 0u, 0x08u, CART_RAM_NONE,      0u,    GBB_MAX_ROM_SIZE },
    { 0x1Au, CART_MBC5,     1u, 0u, 0u, 0u, 0x08u, CART_RAM_MBC5,      0u,    GBB_MAX_ROM_SIZE },
    { 0x1Bu, CART_MBC5,     1u, 1u, 0u, 0u, 0x08u, CART_RAM_MBC5,      0u,    GBB_MAX_ROM_SIZE },
    { 0x1Cu, CART_MBC5,     1u, 0u, 0u, 1u, 0x08u, CART_RAM_NONE,      0u,    GBB_MAX_ROM_SIZE },
    { 0x1Du, CART_MBC5,     1u, 0u, 0u, 1u, 0x08u, CART_RAM_MBC5,      0u,    GBB_MAX_ROM_SIZE },
    { 0x1Eu, CART_MBC5,     1u, 1u, 0u, 1u, 0x08u, CART_RAM_MBC5,      0u,    GBB_MAX_ROM_SIZE },
};

/* MODEL: BOTH GATE-00 basis=cartridge-side */
static const cart_type_row *cart_row_for_type(uint8_t type) {
    for (size_t i = 0; i < sizeof(cart_type_table) / sizeof(cart_type_table[0]); ++i)
        if (cart_type_table[i].type == type) return &cart_type_table[i];
    return NULL;
}

/* Mapper registers only. Never touches cartridge RAM, battery generation, kind
 * or flags, and is safe on an unloaded (calloc-zeroed) instance. */
/* MODEL: BOTH GATE-00 basis=cartridge-side */
static void cart_reset_registers(cart_state *c) {
    c->rom_bank_lo = 1u;
    c->rom_bank_hi = 0u;
    c->ram_bank = 0u;
    c->ram_enabled = 0u;
    c->mbc1_mode = 0u;
    c->rtc_latch_prev = 0xFFu; /* a single $01 after load or reset never latches */
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
static size_t mbc1_rom_bank(const cart_state *c, size_t rom_size, uint16_t address) {
    const size_t mask = rom_size / 0x4000u - 1u;
    if (address < 0x4000u)
        return c->mbc1_mode ? ((size_t)c->rom_bank_hi << 5) & mask : 0u;

    /* Translate zero before masking: a small ROM can disconnect upper lines. */
    const size_t low = c->rom_bank_lo == 0u ? 1u : c->rom_bank_lo;
    return (((size_t)c->rom_bank_hi << 5) | low) & mask;
}

/* MBC5 has two independent ROM bank registers: $2000-$2FFF holds the low eight
 * bits and $3000-$3FFF bit 8. Bank 0 is a legal selection for $4000-$7FFF (no
 * 0-to-1 remap), and a bank beyond the image wraps by masking. */
/* MODEL: BOTH GATE-00 basis=cartridge-side */
static size_t mbc5_rom_bank(const cart_state *c, size_t rom_banks) {
    return ((((size_t)(c->rom_bank_hi & 1u) << 8) | c->rom_bank_lo) & (rom_banks - 1u));
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
static size_t mbc1_ram_offset(const cart_state *c, size_t ram_size, uint16_t address) {
    const size_t bank_size = 0x2000u;
    const size_t bank_count = ram_size / bank_size;
    const size_t bank = c->mbc1_mode && bank_count > 1u
        ? ((size_t)c->rom_bank_hi & (bank_count - 1u)) : 0u;
    return bank * bank_size + (size_t)(address - 0xA000u);
}

/* ---- MBC3 RTC (D-07..D-09) --------------------------------------------------
 * The clock never reads the host: it is advanced only from the emulated
 * half-dot counter, lazily, when the guest touches a clock register. 2^23
 * half-dots are exactly one second (4194304 Hz * 2 half-dots per T-cycle). */
#define RTC_HALF_DOTS_PER_SECOND_SHIFT 23u

_Static_assert(GBB_MASTER_HALF_DOTS_PER_SECOND == (UINT64_C(1) << 23) &&
               GBB_MASTER_HALF_DOTS_PER_SECOND == GBB_AUDIO_CLOCK_HALF_DOTS,
               "half-dot timeline: master rate must be 2^23 half-dots per second");
_Static_assert(GBB_HALF_DOTS_PER_T_NORMAL == 2u,
               "half-dot timeline: a normal-speed T-cycle is 2 half-dots");
_Static_assert(GBB_HALF_DOTS_PER_T_DOUBLE == 1u,
               "half-dot timeline: a double-speed T-cycle is 1 half-dot");
_Static_assert(GBB_T_PER_M == 4u, "half-dot timeline: an M-cycle is 4 T-cycles");
_Static_assert(GBB_SPEED_SWITCH_STALL_T % GBB_T_PER_M == 0u,
               "half-dot timeline: the speed-switch stall is a whole number of M-cycles");
_Static_assert(GBB_HALF_DOTS_PER_DOT == 2u, "half-dot timeline: a PPU dot is 2 half-dots");
_Static_assert(RTC_HALF_DOTS_PER_SECOND_SHIFT == 23u,
               "half-dot timeline: the RTC counts 2^23 half-dots per second");
_Static_assert(GBB_DOTS_PER_LINE * GBB_LINES_PER_FRAME * GBB_HALF_DOTS_PER_DOT == 140448u,
               "half-dot timeline: a frame is 140448 half-dots");
_Static_assert(GBB_DMA_BYTE_PERIOD_HALF_DOTS == GBB_T_PER_M * GBB_HALF_DOTS_PER_T_NORMAL,
               "half-dot timeline: an OAM DMA byte takes one normal-speed M-cycle");
#define RTC_SUB_MASK 0x7FFFFFu

/* Add n ticks to a field that carries at `limit` and stores `mask` bits. A value
 * at or above the limit (only reachable by a guest write) is not a legal count:
 * it steps to (v + 1) & mask without carrying until it wraps to 0, and only then
 * counts normally. Returns the number of carries into the next field. */
/* MODEL: BOTH GATE-00 basis=cartridge-side */
static uint64_t rtc_step_field(uint8_t *field, uint64_t n, uint32_t limit, uint32_t mask) {
    uint64_t f = *field;
    if (f >= limit) {
        const uint64_t to_wrap = (uint64_t)mask + 1u - f;
        if (n < to_wrap) {
            *field = (uint8_t)(f + n);
            return 0u;
        }
        n -= to_wrap;
        f = 0u;
    }
    /* Split n first so f + n can never wrap even for a 64-bit second count. */
    const uint64_t low = f + n % limit;
    *field = (uint8_t)(low % limit);
    return n / limit + low / limit;
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
static void rtc_add_seconds(cart_state *c, uint64_t secs) {
    if (secs == 0u) return;
    const uint64_t minutes = rtc_step_field(&c->rtc_s, secs, 60u, 0x3Fu);
    const uint64_t hours = rtc_step_field(&c->rtc_m, minutes, 60u, 0x3Fu);
    const uint64_t days = rtc_step_field(&c->rtc_h, hours, 24u, 0x1Fu);
    const uint64_t total = (uint64_t)c->rtc_dl + ((uint64_t)(c->rtc_dh & 0x01u) * 256u) + days;
    if (total >= 512u) c->rtc_dh |= 0x80u; /* sticky until a guest DH write clears it */
    c->rtc_dl = (uint8_t)(total & 0xFFu);
    c->rtc_dh = (uint8_t)((c->rtc_dh & 0xC0u) | (uint8_t)((total >> 8) & 1u));
}

/* Credit the half-dots since the last sync. A halted clock gets no time, but
 * the anchor still advances so un-halting never credits the halted period. */
/* MODEL: BOTH GATE-00 basis=cartridge-side */
static void rtc_sync(cart_state *c, uint64_t now) {
    const uint64_t el = now >= c->rtc_synced_at ? now - c->rtc_synced_at : 0u;
    c->rtc_synced_at = now;
    if (c->rtc_dh & 0x40u) return;
    const uint64_t low = (el & RTC_SUB_MASK) + c->rtc_sub;
    const uint64_t secs = (el >> RTC_HALF_DOTS_PER_SECOND_SHIFT) + /* P12-M12 */
                          (low >> RTC_HALF_DOTS_PER_SECOND_SHIFT);
    c->rtc_sub = (uint32_t)(low & RTC_SUB_MASK);
    rtc_add_seconds(c, secs);
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
static uint8_t rtc_read_mask(unsigned reg, uint8_t value) {
    static const uint8_t masks[5] = {0x3Fu, 0x3Fu, 0x1Fu, 0xFFu, 0xC1u};
    return (uint8_t)(value & masks[reg]);
}

/* Returns 1 when the observable clock state changed (for the D-10 generation). */
/* MODEL: BOTH GATE-00 basis=cartridge-side */
static int rtc_write_register(cart_state *c, uint64_t now, unsigned reg, uint8_t value) {
    rtc_sync(c, now);
    const uint8_t b_s = c->rtc_s, b_m = c->rtc_m, b_h = c->rtc_h;
    const uint8_t b_dl = c->rtc_dl, b_dh = c->rtc_dh;
    const uint32_t sub_before = c->rtc_sub;
    switch (reg) {
    case 0u:
        c->rtc_s = (uint8_t)(value & 0x3Fu); /* rtc: out-of-range fields are stored as written */
        c->rtc_sub = 0u; /* rtc: a seconds write restarts the sub-second prescaler */
        break;
    case 1u: c->rtc_m = (uint8_t)(value & 0x3Fu); break;
    case 2u: c->rtc_h = (uint8_t)(value & 0x1Fu); break;
    case 3u: c->rtc_dl = value; break;
    default: c->rtc_dh = (uint8_t)(value & 0xC1u); break;
    }
    if (reg >= 1u && reg <= 3u) c->rtc_sub = sub_before; /* rtc: other register writes keep the prescaler */
    if (reg == 4u) c->rtc_sub = sub_before; /* rtc: a halt toggle keeps the prescaler */
    return b_s != c->rtc_s || b_m != c->rtc_m || b_h != c->rtc_h ||
           b_dl != c->rtc_dl || b_dh != c->rtc_dh || sub_before != c->rtc_sub;
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
static void rtc_latch_write(cart_state *c, uint64_t now, uint8_t value) {
    const int latch_now = c->rtc_latch_prev == 0x00u && value == 0x01u; /* rtc: latch only on 00 then 01 */
    if (latch_now) {
        rtc_sync(c, now);
        c->rtc_l[0] = c->rtc_s; c->rtc_l[1] = c->rtc_m; c->rtc_l[2] = c->rtc_h;
        c->rtc_l[3] = c->rtc_dl; c->rtc_l[4] = c->rtc_dh;
    }
    c->rtc_latch_prev = value;
}
/* ---- end MBC3 RTC ---------------------------------------------------------- */
/* ===================== end Cartridge mapper ================================ */

typedef struct {
    uint8_t type;
    uint8_t kind;
    uint8_t ram_window_mapped;
    uint8_t has_battery;
    uint8_t has_timer;
    uint8_t has_rumble;
    uint8_t cgb_flag;       /* raw $143 */
    uint8_t cgb_support;    /* a gbb_cgb_support value */
    size_t ram_size;
} cartridge_info;

typedef struct {
    uint8_t mode; /* 0 idle, 1 HBlank transfer, 2 general-purpose transfer */
    uint8_t active; /* one admitted 16-byte block is consuming master time */
    uint8_t pending_hblank;
    uint16_t blocks_remaining;
    uint8_t byte_index;
    uint8_t byte_phase;
    uint16_t source_cursor;
    uint32_t destination_cursor;
    uint8_t block_vram_bank;
    uint8_t source_high, source_low, destination_high, destination_low;
    uint8_t control_readback;
} hdma_state;

_Static_assert(sizeof(gbb_info) == GBB_INFO_SIZE_V1, "gbb_info layout");
_Static_assert(sizeof(gbb_input_clock) == GBB_INPUT_CLOCK_SIZE_V1, "gbb_input_clock layout");
_Static_assert(sizeof(gbb_compat_palette) == GBB_COMPAT_PALETTE_SIZE_V1, "gbb_compat_palette layout");

typedef struct gbb_test_dma_event gbb_test_dma_event;

struct gbb_instance {
    uint8_t *rom;
    size_t rom_size;
    uint8_t rom_sha256[32];
    uint8_t *cartridge_ram;
    size_t cartridge_ram_size;
    uint64_t battery_generation;
    cart_state cart;
    uint8_t wram[GBB_WRAM_BANKS][GBB_WRAM_BANK_SIZE];
    uint8_t hram[127];
    uint8_t vram[GBB_VRAM_BANKS][GBB_VRAM_BANK_SIZE];
    /* Effective banks. vram_bank is 0 or 1; wram_bank is 1..7 (SVBK 0 selects 1). svbk is the raw
     * 3-bit register. DMG pins 0 and 1 and never changes them. */
    uint8_t vram_bank;
    uint8_t wram_bank;
    uint8_t svbk;
    /* CGB-profile I/O register state (Plan 10-09). key1_armed is KEY1 bit 0. bcps/ocps are the
     * palette index registers, ff56 is the disconnected IR control stub, and ff72-ff75 are the
     * undocumented CGB scratch registers. DMG never reads or writes these through the CGB path. */
    uint8_t key1_armed, bcps, ocps, ff56, ff72, ff73, ff74, ff75;
    uint8_t double_speed, cpu_stall_kind, stop_switch_pending;
    uint32_t cpu_stall_half_dots;
    /* CGB palette RAM (Phase 11): 8 palettes of 4 little-endian RGB555 colours per side, addressed
     * through BCPS/OCPS bits 0-5. opri is the stored OPRI bit 0; it never changes object order after
     * boot (D-08), which exec_mode decides. */
    uint8_t bg_cram[64], obj_cram[64], opri;
    uint8_t oam[GBB_OAM_BYTES];
    uint8_t frame_working[GBB_FRAME_PIXELS];
    uint8_t frame_completed[GBB_FRAME_PIXELS];
    /* CGB-mode RGB555 frames (Phase 11, D-02). In CGB mode only rgb_working is written per dot and
     * the shade buffers stay zero; on the DMG profile only the shade buffers are written. Both
     * pairs share frame_generation and frame_completion_half_dots. */
    uint16_t rgb_working[GBB_FRAME_PIXELS];
    uint16_t rgb_completed[GBB_FRAME_PIXELS];
    /* Compat palette (D-17): sets BG, OBJ0, OBJ1 by shade. Instance configuration, set in
     * gbb_create and never in reset_state, so it survives reset and ROM load. */
    uint16_t compat_rgb555[3][4];
    uint64_t frame_generation;
    uint64_t frame_completion_half_dots;
    uint16_t ppu_dot;
    uint8_t ppu_half_phase;
    uint8_t ppu_mode;
    uint8_t ppu_stat_line;
    uint8_t ppu_fifo[GBB_PPU_FIFO_CAPACITY];
    uint8_t ppu_fifo_head, ppu_fifo_count;
    uint8_t ppu_fetch_stage, ppu_fetch_phase;
    uint16_t ppu_fetch_enqueued;
    uint8_t ppu_transfer_age, ppu_output_x, ppu_scroll_discard, ppu_fine_scroll;
    uint8_t ppu_mode3_stall, ppu_window_started, ppu_transfer_complete;
    uint16_t ppu_objects_stalled;
    uint32_t ppu_object_tiles_fetched;
    uint8_t ppu_selected_objects[GBB_LINE_OBJECT_LIMIT];
    uint8_t ppu_selected_y[GBB_LINE_OBJECT_LIMIT];
    uint8_t ppu_selected_x[GBB_LINE_OBJECT_LIMIT];
    uint8_t ppu_selected_tile[GBB_LINE_OBJECT_LIMIT];
    uint8_t ppu_selected_attributes[GBB_LINE_OBJECT_LIMIT];
    uint8_t ppu_selected_object_count;
    uint8_t ppu_scan_index;
    uint8_t ppu_window_line;
    uint8_t ppu_window_line_drawn;
    uint8_t ppu_window_y_triggered;
    uint8_t dma_register, dma_page, dma_pending_page, dma_index, dma_phase;
    int dma_active, dma_start_pending, dma_cpu_blocked;
    hdma_state hdma;
    uint8_t lcdc, scy, scx, ly, lyc, bgp, obp0, obp1, wy, wx;
    uint8_t joypad_select;
    uint8_t joypad_buttons;
    uint8_t a, f, b, c, d, e, h, l;
    uint8_t div, stat, tima, tma, tac;
    uint8_t serial_data, serial_control, serial_bits;
    uint8_t ie, interrupt_flags;
    uint8_t ime_delay;
    int ime;
    uint8_t divider_phase;
    uint16_t divider_counter;
    apu_pulse_channel apu_pulse[2];
    apu_wave_channel apu_wave;
    apu_noise_channel apu_noise;
    uint8_t apu_nr50, apu_nr51, apu_power, apu_sequencer_step;
#if GBB_TEST_CGB_PCM_WRITABLE
    uint8_t apu_pcm_test_override[2], apu_pcm_test_override_valid;
#endif
    uint64_t apu_sample_phase;
    int64_t audio_event_ring[2][GBB_AUDIO_EVENT_TAPS];
    uint8_t audio_event_head;
    int32_t audio_mix_level[2];
    int32_t audio_hpf_input[2];
    int32_t audio_hpf_output[2];
    gbb_audio_frame *audio_frames;
    size_t audio_frame_capacity;
    size_t audio_frame_count;
    int audio_run_active;
    int run_frame_complete_mode; /* host-side frame-boundary run mode; never serialized */
    int timer_signal;
    int timer_reload_pending;
    uint8_t timer_reload_remaining;
    uint64_t timer_reloaded_at;
    uint64_t instruction_start_half_dots;
    uint16_t serial_edge_remaining;
    int serial_active;
    /* Deferred-access latch (OQ5): set by an I/O cell marked IO_DEFERRED_* or by the time-horizon
     * guard in bus_read and bus_write; reported as GBB_STOP_UNSUPPORTED_BUS after
     * the instruction retires. bus_unsupported_address is the refused address (a failed read
     * pre-flight records its address here too, with no other state change). */
    int bus_unsupported;
    uint16_t bus_unsupported_address;
    int halted, stopped, halt_bug;
    uint16_t pc, sp;
    uint64_t time_half_dots;
    gbb_input_event input_events[GBB_INPUT_EVENT_CAPACITY];
    size_t input_event_count;
    const gbb_accept_input_span *accept_input_span; /* borrowed only during a private acceptance run */
    uint16_t lockup_pc;
    uint8_t lockup_opcode;
    int locked;
    struct gbb_test_bus_event *test_events;
    size_t test_event_capacity;
    size_t test_event_count;
    struct gbb_test_bus_event *test_ppu_events;
    size_t test_ppu_event_capacity;
    size_t test_ppu_event_count;
    gbb_test_dma_event *test_dma_events;
    size_t test_dma_event_capacity;
    size_t test_dma_event_count;
    int loaded;
    uint8_t profile;        /* fixed at gbb_create */
    uint8_t exec_mode;      /* a gbb_exec_mode value; committed with the ROM swap */
    uint8_t cgb_flag;       /* raw $143 of the loaded ROM */
    uint8_t cgb_support;
    uint8_t cartridge_type; /* raw $147 of the loaded ROM */
    gbb_diagnostic_record *diagnostic_output;
    size_t diagnostic_output_capacity;
    size_t diagnostic_output_count;
    gbb_diagnostic_record *diagnostic_operation;
    size_t diagnostic_operation_count;
    uint16_t diagnostic_pc;
    uint8_t diagnostic_opcode;
    /* Supported-DMG BG/window fetch latches. Appended to keep established field
     * offsets stable while the typed wire descriptor adds the version-2 ledger. */
    uint16_t ppu_fetch_map_address;
    uint8_t ppu_fetch_map_row;
    uint8_t ppu_fetch_tile;
    uint16_t ppu_fetch_low_address;
    uint8_t ppu_fetch_low_data;
    uint16_t ppu_fetch_high_address;
    uint8_t ppu_fetch_high_data;
    uint8_t ppu_fetch_source;
    uint8_t ppu_fetch_source_cursor;
    /* Private one-shot test injection state; excluded from native save states. */
    uint16_t test_ppu_inject_address;
    uint8_t test_ppu_inject_access;
    uint8_t test_ppu_inject_value;
    uint8_t test_ppu_inject_armed;
    uint8_t test_scx_write_age;
    uint8_t test_scx_write_value;
    uint8_t test_scx_write_armed;
    /* Supported-DMG object fetch and pending raw pixels; appended for stable offsets. */
    uint8_t ppu_object_fetch_stage;
    uint8_t ppu_object_fetch_slot;
    uint8_t ppu_object_fetch_row;
    uint8_t ppu_object_fetch_tile;
    uint16_t ppu_object_fetch_low_address;
    uint8_t ppu_object_fetch_low_data;
    uint16_t ppu_object_fetch_high_address;
    uint8_t ppu_object_fetch_high_data;
    uint8_t ppu_object_pending_raw[GBB_FRAME_WIDTH];
    uint8_t ppu_object_pending_attributes[GBB_FRAME_WIDTH];
    uint8_t ppu_object_pending_index[GBB_FRAME_WIDTH];
    uint8_t ppu_dmg_fetch_owner;
    uint8_t ppu_dmg_object_wait;
    uint8_t ppu_dmg_object_progress;
};

/* MODEL: BOTH GATE-00 basis="clearing shared fetch latches has no model-specific behavior" */
static void ppu_fetch_latches_clear(gbb_instance *m) {
    m->ppu_fetch_map_address = 0u;
    m->ppu_fetch_map_row = 0u;
    m->ppu_fetch_tile = 0u;
    m->ppu_fetch_low_address = 0u;
    m->ppu_fetch_low_data = 0u;
    m->ppu_fetch_high_address = 0u;
    m->ppu_fetch_high_data = 0u;
    m->ppu_fetch_source = 0u;
}

static void ppu_object_pipeline_clear(gbb_instance *m);

/* MODEL: BOTH GATE-00 basis="the persisted ordinary time horizon is model-independent" */
static int state_time_fits(uint64_t now, uint64_t delta) {
    return now <= GBB_STATE_TIME_LIMIT && delta <= GBB_STATE_TIME_LIMIT - now;
}

/* MODEL: BOTH GATE-00 basis="checked clock projection is model-independent" */
static int state_time_project(uint64_t now, uint64_t delta, uint64_t *out) {
    if (out == NULL || !state_time_fits(now, delta)) return 0;
    *out = now + delta;
    return 1;
}

/* STATE_FIELD_TREATMENT is the fail-closed inventory policy. The checker expands
 * every nested and conditional member path and requires one most-specific rule.
 * A serialized rule is also required to have a matching ordered wire descriptor.
 */
typedef enum {
    STATE_TREAT_SERIALIZE = 1,
    STATE_TREAT_DERIVE,
    STATE_TREAT_RESET,
    STATE_TREAT_EXCLUDE
} state_field_treatment;

typedef struct {
    const char *pattern;
    state_field_treatment treatment;
    const char *reason;
} state_field_treatment_rule;

static const state_field_treatment_rule STATE_FIELD_TREATMENT[] GBB_MAYBE_UNUSED = {
    { "rom", STATE_TREAT_EXCLUDE, "ROM bytes are immutable loaded identity and are hashed once at replacement." },
    { "rom_size", STATE_TREAT_DERIVE, "ROM length is fixed by the loaded identity." },
    { "rom_sha256", STATE_TREAT_DERIVE, "Complete ROM identity is hashed once after successful validation and allocation." },
    { "cartridge_ram", STATE_TREAT_SERIALIZE, "Serialize the pointed-to battery RAM bytes, never the pointer." },
    { "cartridge_ram_size", STATE_TREAT_DERIVE, "RAM length is derived from the validated cartridge header." },
    { "battery_generation", STATE_TREAT_EXCLUDE, "Host battery observer history remains local to the receiving instance." },
    { "cart.*", STATE_TREAT_SERIALIZE, "Mutable mapper, rumble and RTC machine state." },
    { "cart.kind", STATE_TREAT_DERIVE, "Mapper kind is derived from the matching loaded cartridge identity." },
    { "cart.ram_window_mapped", STATE_TREAT_DERIVE, "RAM aperture capability is derived from the matching loaded cartridge." },
    { "cart.has_battery", STATE_TREAT_DERIVE, "Battery capability is derived from the matching loaded cartridge." },
    { "cart.has_timer", STATE_TREAT_DERIVE, "RTC capability is derived from the matching loaded cartridge." },
    { "cart.has_rumble", STATE_TREAT_DERIVE, "Rumble capability is derived from the matching loaded cartridge." },
    { "cart.rumble_changes", STATE_TREAT_EXCLUDE, "Host rumble observer history remains local to the receiving instance." },
    { "wram", STATE_TREAT_SERIALIZE, "All eight WRAM banks are mutable guest memory." },
    { "hram", STATE_TREAT_SERIALIZE, "HRAM is mutable guest memory." },
    { "vram", STATE_TREAT_SERIALIZE, "Both VRAM banks are mutable guest memory." },
    { "vram_bank", STATE_TREAT_SERIALIZE, "Current CGB VRAM bank affects later accesses." },
    { "wram_bank", STATE_TREAT_SERIALIZE, "Current CGB WRAM bank affects later accesses." },
    { "svbk", STATE_TREAT_SERIALIZE, "Raw SVBK register state affects subsequent reads." },
    { "key1_armed", STATE_TREAT_SERIALIZE, "Prepared speed switch affects later CPU timing." },
    { "bcps", STATE_TREAT_SERIALIZE, "BG palette index and auto-increment state." },
    { "ocps", STATE_TREAT_SERIALIZE, "OBJ palette index and auto-increment state." },
    { "ff*", STATE_TREAT_SERIALIZE, "CGB scratch and disconnected IR register state." },
    { "double_speed", STATE_TREAT_SERIALIZE, "Current CPU speed affects later device timing." },
    { "cpu_stall_*", STATE_TREAT_SERIALIZE, "In-flight speed-switch stall state affects continuation." },
    { "stop_switch_pending", STATE_TREAT_SERIALIZE, "Pending STOP speed-switch transition." },
    { "bg_cram", STATE_TREAT_SERIALIZE, "Complete BG palette RAM, including inactive entries." },
    { "obj_cram", STATE_TREAT_SERIALIZE, "Complete OBJ palette RAM, including inactive entries." },
    { "opri", STATE_TREAT_SERIALIZE, "Stored CGB object-priority register state." },
    { "oam", STATE_TREAT_SERIALIZE, "Mutable OAM bytes." },
    { "frame_*", STATE_TREAT_SERIALIZE, "Both frame buffers and their output metadata affect observable continuation." },
    { "rgb_*", STATE_TREAT_SERIALIZE, "Both CGB frame buffers, including the inactive profile pair." },
    { "compat_rgb555", STATE_TREAT_SERIALIZE, "All twelve instance-owned compatibility palette values." },
    { "ppu_*", STATE_TREAT_SERIALIZE, "PPU pipeline, FIFO and in-flight fetch state." },
    { "dma_*", STATE_TREAT_SERIALIZE, "OAM DMA registers and in-flight transfer state." },
    { "hdma.*", STATE_TREAT_SERIALIZE, "CGB HDMA registers and in-flight transfer state." },
    { "lcdc", STATE_TREAT_SERIALIZE, "LCD control state affects later PPU behavior." },
    { "scy", STATE_TREAT_SERIALIZE, "Background vertical scroll register." },
    { "scx", STATE_TREAT_SERIALIZE, "Background horizontal scroll register." },
    { "ly", STATE_TREAT_SERIALIZE, "Current PPU line state." },
    { "lyc", STATE_TREAT_SERIALIZE, "LY comparison register." },
    { "bgp", STATE_TREAT_SERIALIZE, "DMG BG palette register." },
    { "obp0", STATE_TREAT_SERIALIZE, "DMG OBJ0 palette register." },
    { "obp1", STATE_TREAT_SERIALIZE, "DMG OBJ1 palette register." },
    { "wy", STATE_TREAT_SERIALIZE, "Window Y register." },
    { "wx", STATE_TREAT_SERIALIZE, "Window X register." },
    { "joypad_*", STATE_TREAT_SERIALIZE, "Current joypad selection and buttons affect reads and interrupts." },
    { "a", STATE_TREAT_SERIALIZE, "CPU accumulator." },
    { "f", STATE_TREAT_SERIALIZE, "CPU flags." },
    { "b", STATE_TREAT_SERIALIZE, "CPU register B." },
    { "c", STATE_TREAT_SERIALIZE, "CPU register C." },
    { "d", STATE_TREAT_SERIALIZE, "CPU register D." },
    { "e", STATE_TREAT_SERIALIZE, "CPU register E." },
    { "h", STATE_TREAT_SERIALIZE, "CPU register H." },
    { "l", STATE_TREAT_SERIALIZE, "CPU register L." },
    { "div", STATE_TREAT_SERIALIZE, "Visible divider register." },
    { "stat", STATE_TREAT_SERIALIZE, "Visible LCD status register." },
    { "tima", STATE_TREAT_SERIALIZE, "Timer counter." },
    { "tma", STATE_TREAT_SERIALIZE, "Timer modulo." },
    { "tac", STATE_TREAT_SERIALIZE, "Timer control." },
    { "ie", STATE_TREAT_SERIALIZE, "Interrupt enable register." },
    { "interrupt_flags", STATE_TREAT_SERIALIZE, "Pending interrupt flags." },
    { "ime_delay", STATE_TREAT_SERIALIZE, "Delayed interrupt enable state." },
    { "ime", STATE_TREAT_SERIALIZE, "Interrupt master enable state." },
    { "divider_*", STATE_TREAT_SERIALIZE, "Divider edge detector and phase state." },
    { "timer_*", STATE_TREAT_SERIALIZE, "Timer reload and edge state, including the validated timestamp sentinel." },
    { "instruction_start_half_dots", STATE_TREAT_SERIALIZE, "In-flight instruction timing anchor." },
    { "serial_*", STATE_TREAT_SERIALIZE, "Disconnected serial transfer registers and remaining edge state." },
    { "bus_unsupported*", STATE_TREAT_SERIALIZE, "Deferred unsupported-bus result is pending machine control state." },
    { "halted", STATE_TREAT_SERIALIZE, "CPU HALT state." },
    { "stopped", STATE_TREAT_SERIALIZE, "CPU STOP state." },
    { "halt_bug", STATE_TREAT_SERIALIZE, "Pending HALT bug affects the next opcode fetch." },
    { "pc", STATE_TREAT_SERIALIZE, "CPU program counter." },
    { "sp", STATE_TREAT_SERIALIZE, "CPU stack pointer." },
    { "time_half_dots", STATE_TREAT_SERIALIZE, "Master emulated-time anchor." },
    { "input_events*.*", STATE_TREAT_SERIALIZE, "All sixty-four timestamped event slots preserve order and unused-slot canonical form." },
    { "input_event_count", STATE_TREAT_SERIALIZE, "Number of pending input events." },
    { "accept_input_span", STATE_TREAT_EXCLUDE, "Borrowed acceptance-run input pointer is not valid at a public API boundary." },
    { "lockup_pc", STATE_TREAT_SERIALIZE, "Locked-opcode address." },
    { "lockup_opcode", STATE_TREAT_SERIALIZE, "Locked opcode byte." },
    { "locked", STATE_TREAT_SERIALIZE, "CPU lockup state." },
    { "apu_*", STATE_TREAT_SERIALIZE, "APU registers, channels, sample phase and digital synthesis state." },
    { "apu_pcm_test_override*", STATE_TREAT_EXCLUDE, "Conditional test-only PCM override is not production machine state." },
    { "audio_*", STATE_TREAT_SERIALIZE, "Audio ring, current mix and high-pass history affect later PCM." },
    { "audio_frames", STATE_TREAT_EXCLUDE, "Caller-owned audio output pointer is not serialized." },
    { "audio_frame_capacity", STATE_TREAT_EXCLUDE, "Caller output capacity is host-side run bookkeeping." },
    { "audio_frame_count", STATE_TREAT_EXCLUDE, "Caller output cursor is host-side run bookkeeping." },
    { "audio_run_active", STATE_TREAT_RESET, "A public save call cannot overlap a run; the adapter flag is inactive at return." },
    { "run_frame_complete_mode", STATE_TREAT_EXCLUDE, "Frame-boundary run mode is host-side run bookkeeping, like the audio output pointer." },
    { "test_*", STATE_TREAT_EXCLUDE, "Test observer storage and counters are not machine state." },
    { "loaded", STATE_TREAT_DERIVE, "Loaded status is derived from the validated ROM identity." },
    { "profile", STATE_TREAT_DERIVE, "Destination profile is checked as header identity and retained locally." },
    { "exec_mode", STATE_TREAT_DERIVE, "Execution mode is checked as header identity and retained locally." },
    { "cgb_flag", STATE_TREAT_DERIVE, "CGB header byte is derived from the matching loaded ROM." },
    { "cgb_support", STATE_TREAT_DERIVE, "CGB support classification is derived from the matching loaded ROM." },
    { "cartridge_type", STATE_TREAT_DERIVE, "Cartridge type is derived from the matching loaded ROM." },
    { "diagnostic_*", STATE_TREAT_EXCLUDE, "Diagnostic observers and borrowed output are host-side only." }
};

/* STATE_FIELDS is the adopted body wire order. Counts describe maxima, including
 * every queue/frame buffer; no host structure size participates in the wire size.
 */
#define GBB_STATE_MAX_BODY_BYTES 524288u
#define GBB_STATE_HEADER_BYTES 64u
#define GBB_STATE_MAX_CARTRIDGE_RAM_BYTES 131072u
#define GBB_STATE_FORMAT_VERSION 2u
#define GBB_STATE_BEHAVIOR_VERSION 11u
#if !defined(GBB_STATE_RELEASE_MAJOR) || !defined(GBB_STATE_RELEASE_MINOR) || \
    !defined(GBB_STATE_RELEASE_PATCH)
#error "CMake must define the validated GabbaBoy state release version"
#endif
_Static_assert(GBB_STATE_RELEASE_MAJOR <= UINT16_MAX &&
               GBB_STATE_RELEASE_MINOR <= UINT16_MAX &&
               GBB_STATE_RELEASE_PATCH <= UINT16_MAX,
               "state release components must fit the wire format");
#define GBB_STATE_AUDIO_MIX_MIN INT32_C(-31232)
#define GBB_STATE_AUDIO_MIX_MAX INT32_C(30208)
#define GBB_STATE_AUDIO_MAX_DELTA UINT64_C(61440)
#define GBB_STATE_AUDIO_MAX_COEFFICIENT_DELTA UINT64_C(35296)
#define GBB_STATE_AUDIO_MAX_EDGE_CONTRIBUTION UINT64_C(2168586240)
#define GBB_STATE_AUDIO_MAX_EDGE_TICKS \
    ((UINT64_C(16) * GBB_AUDIO_CLOCK_HALF_DOTS + GBB_AUDIO_SAMPLE_RATE - UINT64_C(1)) / \
     GBB_AUDIO_SAMPLE_RATE)
typedef enum {
    STATE_VALUE_U8 = 1, STATE_VALUE_U16, STATE_VALUE_U32, STATE_VALUE_U64,
    STATE_VALUE_I32, STATE_VALUE_I64, STATE_VALUE_BOOL, STATE_VALUE_COUNT,
    STATE_VALUE_EVENT_KIND
} state_value_kind;

typedef enum {
    STATE_STORAGE_INSTANCE = 0, STATE_STORAGE_CARTRIDGE_RAM
} state_storage_kind;

typedef struct {
    uint32_t order;
    const char *path;
    uint8_t wire_width;
    size_t max_count;
    size_t offset;
    size_t stride;
    state_value_kind kind;
    state_storage_kind storage;
} state_field_descriptor;

typedef struct {
    const char *qualified_id;
    size_t offset;
    size_t count;
    uint8_t width;
    state_field_treatment treatment;
} state_field_record;

static const state_field_descriptor STATE_FIELDS[] = {
    { 0u, "cartridge_ram", 1u, GBB_STATE_MAX_CARTRIDGE_RAM_BYTES, 0u, 1u, STATE_VALUE_U8, STATE_STORAGE_CARTRIDGE_RAM },
    { 1u, "cart.rom_bank_lo", 1u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, rom_bank_lo)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 2u, "cart.rom_bank_hi", 1u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, rom_bank_hi)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 3u, "cart.ram_bank", 1u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, ram_bank)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 4u, "cart.ram_enabled", 1u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, ram_enabled)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 5u, "cart.mbc1_mode", 1u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, mbc1_mode)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 6u, "cart.rumble_on", 1u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, rumble_on)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 7u, "cart.rtc_s", 1u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, rtc_s)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 8u, "cart.rtc_m", 1u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, rtc_m)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 9u, "cart.rtc_h", 1u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, rtc_h)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 10u, "cart.rtc_dl", 1u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, rtc_dl)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 11u, "cart.rtc_dh", 1u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, rtc_dh)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 12u, "cart.rtc_l", 1u, 5u, (offsetof(gbb_instance, cart) + offsetof(cart_state, rtc_l)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 13u, "cart.rtc_latch_prev", 1u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, rtc_latch_prev)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 14u, "cart.rtc_sub", 4u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, rtc_sub)), sizeof(uint32_t), STATE_VALUE_U32, STATE_STORAGE_INSTANCE },
    { 15u, "cart.rtc_synced_at", 8u, 1u, (offsetof(gbb_instance, cart) + offsetof(cart_state, rtc_synced_at)), sizeof(uint64_t), STATE_VALUE_U64, STATE_STORAGE_INSTANCE },
    { 16u, "wram", 1u, (GBB_WRAM_BANKS * GBB_WRAM_BANK_SIZE), offsetof(gbb_instance, wram), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 17u, "hram", 1u, 127u, offsetof(gbb_instance, hram), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 18u, "vram", 1u, (GBB_VRAM_BANKS * GBB_VRAM_BANK_SIZE), offsetof(gbb_instance, vram), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 19u, "oam", 1u, GBB_OAM_BYTES, offsetof(gbb_instance, oam), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 20u, "vram_bank", 1u, 1u, offsetof(gbb_instance, vram_bank), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 21u, "wram_bank", 1u, 1u, offsetof(gbb_instance, wram_bank), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 22u, "svbk", 1u, 1u, offsetof(gbb_instance, svbk), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 23u, "key1_armed", 1u, 1u, offsetof(gbb_instance, key1_armed), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 24u, "bcps", 1u, 1u, offsetof(gbb_instance, bcps), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 25u, "ocps", 1u, 1u, offsetof(gbb_instance, ocps), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 26u, "ff56", 1u, 1u, offsetof(gbb_instance, ff56), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 27u, "ff72", 1u, 1u, offsetof(gbb_instance, ff72), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 28u, "ff73", 1u, 1u, offsetof(gbb_instance, ff73), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 29u, "ff74", 1u, 1u, offsetof(gbb_instance, ff74), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 30u, "ff75", 1u, 1u, offsetof(gbb_instance, ff75), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 31u, "double_speed", 1u, 1u, offsetof(gbb_instance, double_speed), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 32u, "cpu_stall_kind", 1u, 1u, offsetof(gbb_instance, cpu_stall_kind), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 33u, "stop_switch_pending", 1u, 1u, offsetof(gbb_instance, stop_switch_pending), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 34u, "cpu_stall_half_dots", 4u, 1u, offsetof(gbb_instance, cpu_stall_half_dots), sizeof(uint32_t), STATE_VALUE_U32, STATE_STORAGE_INSTANCE },
    { 35u, "bg_cram", 1u, 64u, offsetof(gbb_instance, bg_cram), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 36u, "obj_cram", 1u, 64u, offsetof(gbb_instance, obj_cram), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 37u, "opri", 1u, 1u, offsetof(gbb_instance, opri), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 38u, "frame_working", 1u, GBB_FRAME_PIXELS, offsetof(gbb_instance, frame_working), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 39u, "frame_completed", 1u, GBB_FRAME_PIXELS, offsetof(gbb_instance, frame_completed), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 40u, "rgb_working", 2u, GBB_FRAME_PIXELS, offsetof(gbb_instance, rgb_working), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 41u, "rgb_completed", 2u, GBB_FRAME_PIXELS, offsetof(gbb_instance, rgb_completed), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 42u, "compat_rgb555", 2u, 12u, offsetof(gbb_instance, compat_rgb555), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 43u, "frame_generation", 8u, 1u, offsetof(gbb_instance, frame_generation), sizeof(uint64_t), STATE_VALUE_U64, STATE_STORAGE_INSTANCE },
    { 44u, "frame_completion_half_dots", 8u, 1u, offsetof(gbb_instance, frame_completion_half_dots), sizeof(uint64_t), STATE_VALUE_U64, STATE_STORAGE_INSTANCE },
    { 45u, "ppu_dot", 2u, 1u, offsetof(gbb_instance, ppu_dot), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 46u, "ppu_half_phase", 1u, 1u, offsetof(gbb_instance, ppu_half_phase), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 47u, "ppu_mode", 1u, 1u, offsetof(gbb_instance, ppu_mode), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 48u, "ppu_stat_line", 1u, 1u, offsetof(gbb_instance, ppu_stat_line), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 49u, "ppu_fifo", 1u, GBB_PPU_FIFO_CAPACITY, offsetof(gbb_instance, ppu_fifo), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 50u, "ppu_fifo_head", 1u, 1u, offsetof(gbb_instance, ppu_fifo_head), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 51u, "ppu_fifo_count", 1u, 1u, offsetof(gbb_instance, ppu_fifo_count), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 52u, "ppu_fetch_stage", 1u, 1u, offsetof(gbb_instance, ppu_fetch_stage), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 53u, "ppu_fetch_phase", 1u, 1u, offsetof(gbb_instance, ppu_fetch_phase), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 54u, "ppu_fetch_enqueued", 2u, 1u, offsetof(gbb_instance, ppu_fetch_enqueued), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 55u, "ppu_transfer_age", 1u, 1u, offsetof(gbb_instance, ppu_transfer_age), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 56u, "ppu_output_x", 1u, 1u, offsetof(gbb_instance, ppu_output_x), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 57u, "ppu_scroll_discard", 1u, 1u, offsetof(gbb_instance, ppu_scroll_discard), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 58u, "ppu_fine_scroll", 1u, 1u, offsetof(gbb_instance, ppu_fine_scroll), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 59u, "ppu_mode3_stall", 1u, 1u, offsetof(gbb_instance, ppu_mode3_stall), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 60u, "ppu_window_started", 1u, 1u, offsetof(gbb_instance, ppu_window_started), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 61u, "ppu_transfer_complete", 1u, 1u, offsetof(gbb_instance, ppu_transfer_complete), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 62u, "ppu_objects_stalled", 2u, 1u, offsetof(gbb_instance, ppu_objects_stalled), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 63u, "ppu_object_tiles_fetched", 4u, 1u, offsetof(gbb_instance, ppu_object_tiles_fetched), sizeof(uint32_t), STATE_VALUE_U32, STATE_STORAGE_INSTANCE },
    { 64u, "ppu_selected_objects", 1u, GBB_LINE_OBJECT_LIMIT, offsetof(gbb_instance, ppu_selected_objects), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 65u, "ppu_selected_y", 1u, GBB_LINE_OBJECT_LIMIT, offsetof(gbb_instance, ppu_selected_y), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 66u, "ppu_selected_x", 1u, GBB_LINE_OBJECT_LIMIT, offsetof(gbb_instance, ppu_selected_x), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 67u, "ppu_selected_tile", 1u, GBB_LINE_OBJECT_LIMIT, offsetof(gbb_instance, ppu_selected_tile), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 68u, "ppu_selected_attributes", 1u, GBB_LINE_OBJECT_LIMIT, offsetof(gbb_instance, ppu_selected_attributes), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 69u, "ppu_selected_object_count", 1u, 1u, offsetof(gbb_instance, ppu_selected_object_count), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 70u, "ppu_scan_index", 1u, 1u, offsetof(gbb_instance, ppu_scan_index), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 71u, "ppu_window_line", 1u, 1u, offsetof(gbb_instance, ppu_window_line), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 72u, "ppu_window_line_drawn", 1u, 1u, offsetof(gbb_instance, ppu_window_line_drawn), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 73u, "lcdc", 1u, 1u, offsetof(gbb_instance, lcdc), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 74u, "scy", 1u, 1u, offsetof(gbb_instance, scy), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 75u, "scx", 1u, 1u, offsetof(gbb_instance, scx), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 76u, "ly", 1u, 1u, offsetof(gbb_instance, ly), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 77u, "lyc", 1u, 1u, offsetof(gbb_instance, lyc), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 78u, "bgp", 1u, 1u, offsetof(gbb_instance, bgp), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 79u, "obp0", 1u, 1u, offsetof(gbb_instance, obp0), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 80u, "obp1", 1u, 1u, offsetof(gbb_instance, obp1), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 81u, "wy", 1u, 1u, offsetof(gbb_instance, wy), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 82u, "wx", 1u, 1u, offsetof(gbb_instance, wx), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 83u, "dma_register", 1u, 1u, offsetof(gbb_instance, dma_register), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 84u, "dma_page", 1u, 1u, offsetof(gbb_instance, dma_page), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 85u, "dma_pending_page", 1u, 1u, offsetof(gbb_instance, dma_pending_page), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 86u, "dma_index", 1u, 1u, offsetof(gbb_instance, dma_index), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 87u, "dma_phase", 1u, 1u, offsetof(gbb_instance, dma_phase), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 88u, "dma_active", 1u, 1u, offsetof(gbb_instance, dma_active), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 89u, "dma_start_pending", 1u, 1u, offsetof(gbb_instance, dma_start_pending), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 90u, "dma_cpu_blocked", 1u, 1u, offsetof(gbb_instance, dma_cpu_blocked), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 91u, "hdma.mode", 1u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, mode)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 92u, "hdma.active", 1u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, active)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 93u, "hdma.pending_hblank", 1u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, pending_hblank)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 94u, "hdma.blocks_remaining", 2u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, blocks_remaining)), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 95u, "hdma.byte_index", 1u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, byte_index)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 96u, "hdma.byte_phase", 1u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, byte_phase)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 97u, "hdma.source_cursor", 2u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, source_cursor)), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 98u, "hdma.destination_cursor", 4u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, destination_cursor)), sizeof(uint32_t), STATE_VALUE_U32, STATE_STORAGE_INSTANCE },
    { 99u, "hdma.block_vram_bank", 1u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, block_vram_bank)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 100u, "hdma.source_high", 1u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, source_high)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 101u, "hdma.source_low", 1u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, source_low)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 102u, "hdma.destination_high", 1u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, destination_high)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 103u, "hdma.destination_low", 1u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, destination_low)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 104u, "hdma.control_readback", 1u, 1u, (offsetof(gbb_instance, hdma) + offsetof(hdma_state, control_readback)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 105u, "joypad_select", 1u, 1u, offsetof(gbb_instance, joypad_select), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 106u, "joypad_buttons", 1u, 1u, offsetof(gbb_instance, joypad_buttons), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 107u, "a", 1u, 1u, offsetof(gbb_instance, a), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 108u, "f", 1u, 1u, offsetof(gbb_instance, f), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 109u, "b", 1u, 1u, offsetof(gbb_instance, b), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 110u, "c", 1u, 1u, offsetof(gbb_instance, c), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 111u, "d", 1u, 1u, offsetof(gbb_instance, d), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 112u, "e", 1u, 1u, offsetof(gbb_instance, e), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 113u, "h", 1u, 1u, offsetof(gbb_instance, h), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 114u, "l", 1u, 1u, offsetof(gbb_instance, l), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 115u, "div", 1u, 1u, offsetof(gbb_instance, div), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 116u, "stat", 1u, 1u, offsetof(gbb_instance, stat), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 117u, "tima", 1u, 1u, offsetof(gbb_instance, tima), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 118u, "tma", 1u, 1u, offsetof(gbb_instance, tma), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 119u, "tac", 1u, 1u, offsetof(gbb_instance, tac), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 120u, "ie", 1u, 1u, offsetof(gbb_instance, ie), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 121u, "interrupt_flags", 1u, 1u, offsetof(gbb_instance, interrupt_flags), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 122u, "ime_delay", 1u, 1u, offsetof(gbb_instance, ime_delay), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 123u, "ime", 1u, 1u, offsetof(gbb_instance, ime), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 124u, "divider_phase", 1u, 1u, offsetof(gbb_instance, divider_phase), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 125u, "divider_counter", 2u, 1u, offsetof(gbb_instance, divider_counter), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 126u, "timer_signal", 1u, 1u, offsetof(gbb_instance, timer_signal), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 127u, "timer_reload_pending", 1u, 1u, offsetof(gbb_instance, timer_reload_pending), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 128u, "timer_reload_remaining", 1u, 1u, offsetof(gbb_instance, timer_reload_remaining), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 129u, "timer_reloaded_at", 8u, 1u, offsetof(gbb_instance, timer_reloaded_at), sizeof(uint64_t), STATE_VALUE_U64, STATE_STORAGE_INSTANCE },
    { 130u, "instruction_start_half_dots", 8u, 1u, offsetof(gbb_instance, instruction_start_half_dots), sizeof(uint64_t), STATE_VALUE_U64, STATE_STORAGE_INSTANCE },
    { 131u, "serial_data", 1u, 1u, offsetof(gbb_instance, serial_data), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 132u, "serial_control", 1u, 1u, offsetof(gbb_instance, serial_control), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 133u, "serial_bits", 1u, 1u, offsetof(gbb_instance, serial_bits), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 134u, "serial_edge_remaining", 2u, 1u, offsetof(gbb_instance, serial_edge_remaining), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 135u, "serial_active", 1u, 1u, offsetof(gbb_instance, serial_active), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 136u, "bus_unsupported", 1u, 1u, offsetof(gbb_instance, bus_unsupported), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 137u, "bus_unsupported_address", 2u, 1u, offsetof(gbb_instance, bus_unsupported_address), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 138u, "halted", 1u, 1u, offsetof(gbb_instance, halted), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 139u, "stopped", 1u, 1u, offsetof(gbb_instance, stopped), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 140u, "halt_bug", 1u, 1u, offsetof(gbb_instance, halt_bug), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 141u, "pc", 2u, 1u, offsetof(gbb_instance, pc), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 142u, "sp", 2u, 1u, offsetof(gbb_instance, sp), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 143u, "time_half_dots", 8u, 1u, offsetof(gbb_instance, time_half_dots), sizeof(uint64_t), STATE_VALUE_U64, STATE_STORAGE_INSTANCE },
    { 144u, "input_event_count", 1u, 1u, offsetof(gbb_instance, input_event_count), sizeof(size_t), STATE_VALUE_COUNT, STATE_STORAGE_INSTANCE },
    { 145u, "input_events[].at_half_dots", 8u, GBB_INPUT_EVENT_CAPACITY, (offsetof(gbb_instance, input_events) + offsetof(gbb_input_event, at_half_dots)), sizeof(gbb_input_event), STATE_VALUE_U64, STATE_STORAGE_INSTANCE },
    { 146u, "input_events[].kind", 1u, GBB_INPUT_EVENT_CAPACITY, (offsetof(gbb_instance, input_events) + offsetof(gbb_input_event, kind)), sizeof(gbb_input_event), STATE_VALUE_EVENT_KIND, STATE_STORAGE_INSTANCE },
    { 147u, "input_events[].value", 1u, GBB_INPUT_EVENT_CAPACITY, (offsetof(gbb_instance, input_events) + offsetof(gbb_input_event, value)), sizeof(gbb_input_event), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 148u, "lockup_pc", 2u, 1u, offsetof(gbb_instance, lockup_pc), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 149u, "lockup_opcode", 1u, 1u, offsetof(gbb_instance, lockup_opcode), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 150u, "locked", 1u, 1u, offsetof(gbb_instance, locked), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 151u, "apu_nr50", 1u, 1u, offsetof(gbb_instance, apu_nr50), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 152u, "apu_nr51", 1u, 1u, offsetof(gbb_instance, apu_nr51), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 153u, "apu_power", 1u, 1u, offsetof(gbb_instance, apu_power), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 154u, "apu_sequencer_step", 1u, 1u, offsetof(gbb_instance, apu_sequencer_step), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 155u, "apu_pulse[].sweep", 1u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, sweep)), sizeof(apu_pulse_channel), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 156u, "apu_pulse[].duty_length", 1u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, duty_length)), sizeof(apu_pulse_channel), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 157u, "apu_pulse[].envelope", 1u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, envelope)), sizeof(apu_pulse_channel), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 158u, "apu_pulse[].frequency_low", 1u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, frequency_low)), sizeof(apu_pulse_channel), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 159u, "apu_pulse[].control", 1u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, control)), sizeof(apu_pulse_channel), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 160u, "apu_pulse[].length", 2u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, length)), sizeof(apu_pulse_channel), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 161u, "apu_pulse[].frequency", 2u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, frequency)), sizeof(apu_pulse_channel), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 162u, "apu_pulse[].timer", 2u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, timer)), sizeof(apu_pulse_channel), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 163u, "apu_pulse[].sweep_shadow", 2u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, sweep_shadow)), sizeof(apu_pulse_channel), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 164u, "apu_pulse[].phase", 1u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, phase)), sizeof(apu_pulse_channel), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 165u, "apu_pulse[].volume", 1u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, volume)), sizeof(apu_pulse_channel), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 166u, "apu_pulse[].envelope_timer", 1u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, envelope_timer)), sizeof(apu_pulse_channel), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 167u, "apu_pulse[].sweep_timer", 1u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, sweep_timer)), sizeof(apu_pulse_channel), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 168u, "apu_pulse[].enabled", 1u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, enabled)), sizeof(apu_pulse_channel), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 169u, "apu_pulse[].sweep_enabled", 1u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, sweep_enabled)), sizeof(apu_pulse_channel), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 170u, "apu_pulse[].sweep_negate_used", 1u, 2u, (offsetof(gbb_instance, apu_pulse) + offsetof(apu_pulse_channel, sweep_negate_used)), sizeof(apu_pulse_channel), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 171u, "apu_wave.dac", 1u, 1u, (offsetof(gbb_instance, apu_wave) + offsetof(apu_wave_channel, dac)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 172u, "apu_wave.length_reg", 1u, 1u, (offsetof(gbb_instance, apu_wave) + offsetof(apu_wave_channel, length_reg)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 173u, "apu_wave.level", 1u, 1u, (offsetof(gbb_instance, apu_wave) + offsetof(apu_wave_channel, level)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 174u, "apu_wave.frequency_low", 1u, 1u, (offsetof(gbb_instance, apu_wave) + offsetof(apu_wave_channel, frequency_low)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 175u, "apu_wave.control", 1u, 1u, (offsetof(gbb_instance, apu_wave) + offsetof(apu_wave_channel, control)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 176u, "apu_wave.sample_buffer", 1u, 1u, (offsetof(gbb_instance, apu_wave) + offsetof(apu_wave_channel, sample_buffer)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 177u, "apu_wave.ram", 1u, 16u, (offsetof(gbb_instance, apu_wave) + offsetof(apu_wave_channel, ram)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 178u, "apu_wave.position", 1u, 1u, (offsetof(gbb_instance, apu_wave) + offsetof(apu_wave_channel, position)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 179u, "apu_wave.length", 2u, 1u, (offsetof(gbb_instance, apu_wave) + offsetof(apu_wave_channel, length)), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 180u, "apu_wave.timer", 2u, 1u, (offsetof(gbb_instance, apu_wave) + offsetof(apu_wave_channel, timer)), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 181u, "apu_wave.enabled", 1u, 1u, (offsetof(gbb_instance, apu_wave) + offsetof(apu_wave_channel, enabled)), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 182u, "apu_noise.length_reg", 1u, 1u, (offsetof(gbb_instance, apu_noise) + offsetof(apu_noise_channel, length_reg)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 183u, "apu_noise.envelope", 1u, 1u, (offsetof(gbb_instance, apu_noise) + offsetof(apu_noise_channel, envelope)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 184u, "apu_noise.polynomial", 1u, 1u, (offsetof(gbb_instance, apu_noise) + offsetof(apu_noise_channel, polynomial)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 185u, "apu_noise.control", 1u, 1u, (offsetof(gbb_instance, apu_noise) + offsetof(apu_noise_channel, control)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 186u, "apu_noise.volume", 1u, 1u, (offsetof(gbb_instance, apu_noise) + offsetof(apu_noise_channel, volume)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 187u, "apu_noise.envelope_timer", 1u, 1u, (offsetof(gbb_instance, apu_noise) + offsetof(apu_noise_channel, envelope_timer)), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 188u, "apu_noise.length", 2u, 1u, (offsetof(gbb_instance, apu_noise) + offsetof(apu_noise_channel, length)), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 189u, "apu_noise.lfsr", 2u, 1u, (offsetof(gbb_instance, apu_noise) + offsetof(apu_noise_channel, lfsr)), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 190u, "apu_noise.timer", 4u, 1u, (offsetof(gbb_instance, apu_noise) + offsetof(apu_noise_channel, timer)), sizeof(uint32_t), STATE_VALUE_U32, STATE_STORAGE_INSTANCE },
    { 191u, "apu_noise.enabled", 1u, 1u, (offsetof(gbb_instance, apu_noise) + offsetof(apu_noise_channel, enabled)), sizeof(int), STATE_VALUE_BOOL, STATE_STORAGE_INSTANCE },
    { 192u, "apu_sample_phase", 8u, 1u, offsetof(gbb_instance, apu_sample_phase), sizeof(uint64_t), STATE_VALUE_U64, STATE_STORAGE_INSTANCE },
    { 193u, "audio_event_ring", 8u, (2u * GBB_AUDIO_EVENT_TAPS), offsetof(gbb_instance, audio_event_ring), sizeof(int64_t), STATE_VALUE_I64, STATE_STORAGE_INSTANCE },
    { 194u, "audio_event_head", 1u, 1u, offsetof(gbb_instance, audio_event_head), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 195u, "audio_mix_level", 4u, 2u, offsetof(gbb_instance, audio_mix_level), sizeof(int32_t), STATE_VALUE_I32, STATE_STORAGE_INSTANCE },
    { 196u, "audio_hpf_input", 4u, 2u, offsetof(gbb_instance, audio_hpf_input), sizeof(int32_t), STATE_VALUE_I32, STATE_STORAGE_INSTANCE },
    { 197u, "audio_hpf_output", 4u, 2u, offsetof(gbb_instance, audio_hpf_output), sizeof(int32_t), STATE_VALUE_I32, STATE_STORAGE_INSTANCE },
    { 198u, "ppu_fetch_map_address", 2u, 1u, offsetof(gbb_instance, ppu_fetch_map_address), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 199u, "ppu_fetch_map_row", 1u, 1u, offsetof(gbb_instance, ppu_fetch_map_row), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 200u, "ppu_fetch_tile", 1u, 1u, offsetof(gbb_instance, ppu_fetch_tile), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 201u, "ppu_fetch_low_address", 2u, 1u, offsetof(gbb_instance, ppu_fetch_low_address), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 202u, "ppu_fetch_low_data", 1u, 1u, offsetof(gbb_instance, ppu_fetch_low_data), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 203u, "ppu_fetch_high_address", 2u, 1u, offsetof(gbb_instance, ppu_fetch_high_address), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 204u, "ppu_fetch_high_data", 1u, 1u, offsetof(gbb_instance, ppu_fetch_high_data), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 205u, "ppu_fetch_source", 1u, 1u, offsetof(gbb_instance, ppu_fetch_source), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 206u, "ppu_fetch_source_cursor", 1u, 1u, offsetof(gbb_instance, ppu_fetch_source_cursor), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 207u, "ppu_object_fetch_stage", 1u, 1u, offsetof(gbb_instance, ppu_object_fetch_stage), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 208u, "ppu_object_fetch_slot", 1u, 1u, offsetof(gbb_instance, ppu_object_fetch_slot), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 209u, "ppu_object_fetch_row", 1u, 1u, offsetof(gbb_instance, ppu_object_fetch_row), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 210u, "ppu_object_fetch_tile", 1u, 1u, offsetof(gbb_instance, ppu_object_fetch_tile), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 211u, "ppu_object_fetch_low_address", 2u, 1u, offsetof(gbb_instance, ppu_object_fetch_low_address), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 212u, "ppu_object_fetch_low_data", 1u, 1u, offsetof(gbb_instance, ppu_object_fetch_low_data), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 213u, "ppu_object_fetch_high_address", 2u, 1u, offsetof(gbb_instance, ppu_object_fetch_high_address), sizeof(uint16_t), STATE_VALUE_U16, STATE_STORAGE_INSTANCE },
    { 214u, "ppu_object_fetch_high_data", 1u, 1u, offsetof(gbb_instance, ppu_object_fetch_high_data), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 215u, "ppu_object_pending_raw", 1u, GBB_FRAME_WIDTH, offsetof(gbb_instance, ppu_object_pending_raw), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 216u, "ppu_object_pending_attributes", 1u, GBB_FRAME_WIDTH, offsetof(gbb_instance, ppu_object_pending_attributes), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 217u, "ppu_object_pending_index", 1u, GBB_FRAME_WIDTH, offsetof(gbb_instance, ppu_object_pending_index), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 218u, "ppu_dmg_fetch_owner", 1u, 1u, offsetof(gbb_instance, ppu_dmg_fetch_owner), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 219u, "ppu_dmg_object_wait", 1u, 1u, offsetof(gbb_instance, ppu_dmg_object_wait), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 220u, "ppu_dmg_object_progress", 1u, 1u, offsetof(gbb_instance, ppu_dmg_object_progress), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
    { 221u, "ppu_window_y_triggered", 1u, 1u, offsetof(gbb_instance, ppu_window_y_triggered), sizeof(uint8_t), STATE_VALUE_U8, STATE_STORAGE_INSTANCE },
};

/* MODEL: BOTH GATE-00 basis="state descriptor bounds are profile-neutral metadata checks" */
static int state_descriptor_max_body_size(const state_field_descriptor *fields, size_t count,
                                          size_t *body_size_out) {
    const size_t descriptor_count = sizeof(STATE_FIELDS) / sizeof(STATE_FIELDS[0]);
    if (fields == NULL || body_size_out == NULL || descriptor_count == 0u ||
        count != descriptor_count)
        return 0;
    size_t total = 0u;
    for (size_t i = 0u; i < count; ++i) {
        if (fields[i].order != i ||
            (fields[i].wire_width != 1u && fields[i].wire_width != 2u &&
             fields[i].wire_width != 4u && fields[i].wire_width != 8u) ||
            fields[i].max_count == 0u ||
            fields[i].max_count > SIZE_MAX / fields[i].wire_width)
            return 0;
        const size_t field_bytes = fields[i].max_count * fields[i].wire_width;
        if (field_bytes > GBB_STATE_MAX_BODY_BYTES - total)
            return 0;
        total += field_bytes;
    }
    *body_size_out = total;
    return 1;
}

/* MODEL: BOTH GATE-00 basis="state descriptor bounds are profile-neutral metadata checks" */
static int GBB_MAYBE_UNUSED state_descriptor_max_total_size(
    const state_field_descriptor *fields, size_t count, size_t *total_size_out) {
    size_t body_size = 0u;
    if (total_size_out == NULL ||
        !state_descriptor_max_body_size(fields, count, &body_size) ||
        body_size > SIZE_MAX - GBB_STATE_HEADER_BYTES)
        return 0;
    *total_size_out = body_size + GBB_STATE_HEADER_BYTES;
    return *total_size_out <= GBB_STATE_HEADER_BYTES + GBB_STATE_MAX_BODY_BYTES;
}

/* MODEL: BOTH GATE-00 basis="audio state validity checks preserve identical stored samples" */
static uint64_t state_audio_magnitude(int64_t value) {
    return value >= 0 ? (uint64_t)value : (uint64_t)(-(value + 1)) + UINT64_C(1);
}

/* MODEL: BOTH GATE-00 basis="audio state validity checks preserve identical stored samples" */
static int state_audio_mix_level_valid(int32_t value) {
    return value >= GBB_STATE_AUDIO_MIX_MIN && value <= GBB_STATE_AUDIO_MIX_MAX;
}

/* MODEL: BOTH GATE-00 basis="audio state validity checks preserve identical stored samples" */
static int GBB_MAYBE_UNUSED state_audio_hpf_history_valid(int32_t input, int32_t output) {
    return input >= INT16_MIN && input <= INT16_MAX &&
           output >= INT16_MIN && output <= INT16_MAX;
}

/* The event ring is a 16-output-sample queue, but edges can arrive every half-dot.
 * For slot offset k from the head, at most (15-k) sample intervals have elapsed
 * since its last clear. The current phase tightens that prefix, plus one for the
 * edge added on the half-dot that completed the previous sample; with the remaining
 * k+1 intervals before its next clear the maximum lifetime is 2797 half-dots.
 */
/* MODEL: BOTH GATE-00 basis="audio state validity checks preserve identical stored samples" */
static int state_audio_ring_slot_valid(uint8_t head, size_t slot, uint64_t phase,
                                       int64_t value) {
    if (head >= GBB_AUDIO_EVENT_TAPS || slot >= GBB_AUDIO_EVENT_TAPS ||
        phase >= GBB_AUDIO_CLOCK_HALF_DOTS)
        return 0;
    const size_t offset = (slot + GBB_AUDIO_EVENT_TAPS - head) % GBB_AUDIO_EVENT_TAPS;
    const uint64_t completed = (uint64_t)(GBB_AUDIO_EVENT_TAPS - 1u - offset);
    const uint64_t past_ticks =
        (completed * GBB_AUDIO_CLOCK_HALF_DOTS + phase) / GBB_AUDIO_SAMPLE_RATE + 1u;
    if (past_ticks > UINT64_MAX / GBB_STATE_AUDIO_MAX_EDGE_CONTRIBUTION)
        return 0;
    const uint64_t limit = past_ticks * GBB_STATE_AUDIO_MAX_EDGE_CONTRIBUTION;
    return state_audio_magnitude(value) <= limit;
}

/* MODEL: BOTH GATE-00 basis=host-side-mixing */
static int16_t audio_saturate_s16(int64_t value) {
    if (value > INT16_MAX) value = INT16_MAX;
    if (value < INT16_MIN) value = INT16_MIN;
    return (int16_t)value;
}

/* MODEL: BOTH GATE-00 basis=host-side-mixing */
static int64_t audio_round_q15(int64_t value) {
    if (value >= 0) return (value + 16384) / 32768;
    return -((-value + 16384) / 32768);
}

/* Band-limited step responses in Q15 (a Blackman-windowed sinc, integrated), one row per eighth of an
 * output sample. They ring below 0 and above 32767, delay an edge by 6.5 samples plus its phase, and
 * settle at exactly 32767. Generated by tests/scripts/generate-audio-step.py; do not edit by hand. */
static const int32_t audio_step_q15[GBB_AUDIO_EVENT_PHASES][GBB_AUDIO_EVENT_TAPS] = {
    {-1, 5, 71, -330, 883, -1716, 3846, 28921, 34483, 31884, 33097, 32696, 32762, 32768, 32767, 32767},
    {0, -3, 87, -319, 730, -1135, 1596, 26226, 34969, 31813, 33064, 32727, 32751, 32769, 32767, 32767},
    {0, -7, 89, -277, 528, -543, -163, 23164, 35271, 31853, 32981, 32775, 32736, 32771, 32767, 32767},
    {0, -8, 80, -213, 308, -3, -1419, 19842, 35296, 32023, 32848, 32836, 32719, 32773, 32767, 32767},
    {0, -7, 66, -141, 98, 435, -2191, 16384, 34958, 32332, 32669, 32908, 32701, 32774, 32767, 32767},
    {0, -6, 48, -69, -81, 744, -2529, 12925, 34186, 32770, 32459, 32980, 32687, 32775, 32767, 32767},
    {0, -4, 31, -8, -214, 914, -2504, 9603, 32930, 33310, 32239, 33044, 32678, 32774, 32767, 32767},
    {0, -2, 16, 40, -297, 954, -2202, 6541, 31171, 33902, 32037, 33086, 32680, 32770, 32767, 32767}
};

/* MODEL: BOTH GATE-00 basis=host-side-mixing */
static void audio_add_edge(gbb_instance *m, unsigned channel, int32_t delta,
                           unsigned phase) {
    for (unsigned tap = 0u; tap < GBB_AUDIO_EVENT_TAPS; ++tap) {
        const unsigned slot = ((unsigned)m->audio_event_head + tap) % GBB_AUDIO_EVENT_TAPS;
        const int64_t contribution = (int64_t)delta *
            (audio_step_q15[phase][tap] - 32767);
        m->audio_event_ring[channel][slot] += contribution;
    }
}

/* MODEL: BOTH GATE-00 basis=host-side-mixing */
static int model_is_cgb(const gbb_instance *m);

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static gbb_audio_frame audio_process_sample(gbb_instance *m) {
    int16_t output[2];
    for (unsigned channel = 0u; channel < 2u; ++channel) {
        const unsigned slot = m->audio_event_head;
        const int64_t sample = audio_saturate_s16(audio_round_q15(
            (int64_t)m->audio_mix_level[channel] * 32768 +
            m->audio_event_ring[channel][slot]));
        m->audio_event_ring[channel][slot] = 0;
        /* MODEL: UNKNOWN GATE-01 research:14 -- high-pass filter constant differs by model */
        const int64_t hp = sample - m->audio_hpf_input[channel] +
            audio_round_q15((int64_t)m->audio_hpf_output[channel] *
                            (model_is_cgb(m) ? GBB_AUDIO_HPF_CGB_Q15 : GBB_AUDIO_HPF_DMG_Q15));
        m->audio_hpf_input[channel] = audio_saturate_s16(sample);
        m->audio_hpf_output[channel] = (int32_t)audio_saturate_s16(hp);
        output[channel] = (int16_t)m->audio_hpf_output[channel];
    }
    m->audio_event_head = (uint8_t)((m->audio_event_head + 1u) % GBB_AUDIO_EVENT_TAPS);
    return (gbb_audio_frame){output[0], output[1]};
}

/* MODEL: BOTH GATE-00 basis=host-side-mixing */
static uint8_t apu_wave_current_sample(const gbb_instance *m, const apu_wave_channel *wave) {
    uint8_t packed;
    if (model_is_cgb(m)) {
#if GBB_TEST_CGB_APU_DIRECT_RAM
        packed = wave->ram[wave->position >> 1];
#else
        packed = wave->sample_buffer;
#endif
    } else packed = wave->sample_buffer;
    return (wave->position & 1u) == 0u ? (uint8_t)(packed >> 4) : (uint8_t)(packed & 0x0Fu);
}

/* MODEL: BOTH GATE-00 basis=host-side-mixing */
static void audio_current_mix(const gbb_instance *m, int32_t *left, int32_t *right) {
    static const uint8_t duty_pattern[4] = {0x01u, 0x81u, 0x87u, 0x7Eu};
    *left = 0; *right = 0;
    for (unsigned i = 0u; i < 2u; ++i) {
        const apu_pulse_channel *pulse = &m->apu_pulse[i];
        const uint8_t duty = (uint8_t)(pulse->duty_length >> 6);
        int32_t sample = 0;
        /* The wave swings around zero by the channel volume. Hardware sits it on a DC offset that the
         * high-pass filter removes; centring it here also keeps an idle channel at exactly zero. */
        if (pulse->enabled)
            sample = (((duty_pattern[duty] >> pulse->phase) & 1u) != 0u ? 1 : -1) *
                     (int32_t)pulse->volume * 1024;
        if ((m->apu_nr51 & (1u << i)) != 0u)
            *right += sample * (int32_t)((m->apu_nr50 & 7u) + 1u) / GBB_AUDIO_MIX_HEADROOM_DIV;
        if ((m->apu_nr51 & (1u << (i + 4u))) != 0u)
            *left += sample * (int32_t)(((m->apu_nr50 >> 4) & 7u) + 1u) / GBB_AUDIO_MIX_HEADROOM_DIV;
    }
    int32_t wave_sample = 0;
    if (m->apu_wave.enabled && m->apu_wave.level != 0u) {
        const uint8_t digital = apu_wave_current_sample(m, &m->apu_wave);
        const unsigned shift = (m->apu_wave.level >> 5) - 1u;
        wave_sample = (int32_t)(digital >> shift) * 2048 - 16384;
    }
    if ((m->apu_nr51 & 0x04u) != 0u)
        *right += wave_sample * (int32_t)((m->apu_nr50 & 7u) + 1u) / GBB_AUDIO_MIX_HEADROOM_DIV;
    if ((m->apu_nr51 & 0x40u) != 0u)
        *left += wave_sample * (int32_t)(((m->apu_nr50 >> 4) & 7u) + 1u) / GBB_AUDIO_MIX_HEADROOM_DIV;
    int32_t noise_sample = 0;
    if (m->apu_noise.enabled)
        noise_sample = ((m->apu_noise.lfsr & 1u) == 0u ? 1 : -1) * (int32_t)m->apu_noise.volume * 1024;
    if ((m->apu_nr51 & 0x08u) != 0u)
        *right += noise_sample * (int32_t)((m->apu_nr50 & 7u) + 1u) / GBB_AUDIO_MIX_HEADROOM_DIV;
    if ((m->apu_nr51 & 0x80u) != 0u)
        *left += noise_sample * (int32_t)(((m->apu_nr50 >> 4) & 7u) + 1u) / GBB_AUDIO_MIX_HEADROOM_DIV;
}

/* CGB PCM readback is the digital DAC input, before NR50/NR51 routing and host mixing. */
/* MODEL: BOTH GATE-00 basis="model-neutral function; hardware-visible model access is declared by its caller branch gate" */
static uint8_t apu_digital_output(const gbb_instance *m, unsigned channel) {
    static const uint8_t duty_pattern[4] = {0x01u, 0x81u, 0x87u, 0x7Eu};
    if (!m->apu_power) return 0u;
#if GBB_TEST_CGB_PCM_ROUTING_COUPLED
    if ((m->apu_nr51 & (uint8_t)((1u << channel) | (1u << (channel + 4u)))) == 0u)
        return 0u;
#endif
    if (channel < 2u) {
        const apu_pulse_channel *pulse = &m->apu_pulse[channel];
        const unsigned duty = pulse->duty_length >> 6;
        return pulse->enabled && (pulse->envelope & 0xF8u) != 0u &&
               pulse->volume != 0u && ((duty_pattern[duty] >> pulse->phase) & 1u) != 0u
            ? pulse->volume : 0u;
    }
    if (channel == 2u) {
        const apu_wave_channel *wave = &m->apu_wave;
        if (!wave->enabled || (wave->dac & 0x80u) == 0u || wave->level == 0u) return 0u;
        const uint8_t sample = apu_wave_current_sample(m, wave);
        return (uint8_t)(sample >> ((wave->level >> 5) - 1u));
    }
    if (channel == 3u) {
        const apu_noise_channel *noise = &m->apu_noise;
        return noise->enabled && (noise->envelope & 0xF8u) != 0u &&
               noise->volume != 0u && (noise->lfsr & 1u) == 0u
            ? noise->volume : 0u;
    }
    return 0u;
}

/* MODEL: BOTH GATE-00 basis="model-neutral function; hardware-visible model access is declared by its caller branch gate" */
static uint8_t apu_pcm_read(const gbb_instance *m, uint16_t address) {
    const unsigned first = address == 0xFF76u ? 0u : 2u;
#if GBB_TEST_CGB_PCM_WRITABLE
    const unsigned register_index = address == 0xFF76u ? 0u : 1u;
    if ((m->apu_pcm_test_override_valid & (uint8_t)(1u << register_index)) != 0u)
        return m->apu_pcm_test_override[register_index];
#endif
    const uint8_t low = apu_digital_output(m, first);
    const uint8_t high = apu_digital_output(m, first + 1u);
    uint8_t value = (uint8_t)((high << 4) | (low & 0x0Fu));
#if GBB_TEST_CGB_PCM_SWAP_NIBBLES
    value = (uint8_t)((value << 4) | (value >> 4));
#endif
    return value;
}

/* MODEL: BOTH GATE-00 basis=host-side-mixing */
void gbb_test_audio_kernel(gbb_instance *m, const int32_t *left,
                           const int32_t *right, size_t count,
                           gbb_audio_frame *output) {
    if (m == NULL || left == NULL || right == NULL || output == NULL) return;
    for (size_t i = 0u; i < count; ++i) {
        audio_add_edge(m, 0u, left[i] - m->audio_mix_level[0], 0u);
        audio_add_edge(m, 1u, right[i] - m->audio_mix_level[1], 0u);
        m->audio_mix_level[0] = left[i]; m->audio_mix_level[1] = right[i];
        output[i] = audio_process_sample(m);
    }
}

/* MODEL: BOTH GATE-00 basis=host-side-mixing */
void gbb_test_audio_edge(gbb_instance *m, int32_t left_delta, int32_t right_delta,
                         unsigned phase, gbb_audio_frame *output) {
    if (m == NULL || output == NULL || phase >= GBB_AUDIO_EVENT_PHASES) return;
    audio_add_edge(m, 0u, left_delta, phase);
    audio_add_edge(m, 1u, right_delta, phase);
    m->audio_mix_level[0] += left_delta;
    m->audio_mix_level[1] += right_delta;
    *output = audio_process_sample(m);
}

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
static uint8_t diagnostic_timer_state(const gbb_instance *m) {
    return (uint8_t)((m->tac & 7u) | (m->timer_reload_pending ? 0x08u : 0u) |
                     (m->timer_signal ? 0x10u : 0u));
}

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
static void diagnostic_add(gbb_instance *m, gbb_diagnostic_kind kind,
                           uint64_t time, uint16_t address, uint8_t value) {
    if (m->diagnostic_operation == NULL ||
        m->diagnostic_operation_count >= GBB_DIAGNOSTIC_OPERATION_RESERVE) return;
    gbb_diagnostic_record *record = &m->diagnostic_operation[m->diagnostic_operation_count++];
    record->time_half_dots = time;
    record->kind = kind;
    record->pc = m->diagnostic_pc;
    record->opcode = m->diagnostic_opcode;
    record->address = address;
    record->value = value;
    record->timer_state = diagnostic_timer_state(m);
}

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
static void diagnostic_begin(gbb_instance *m, gbb_diagnostic_record records[GBB_DIAGNOSTIC_OPERATION_RESERVE], uint16_t pc, uint8_t opcode) {
    if (m->diagnostic_output == NULL) return;
    m->diagnostic_operation = records;
    m->diagnostic_operation_count = 0;
    m->diagnostic_pc = pc;
    m->diagnostic_opcode = opcode;
    diagnostic_add(m, GBB_DIAGNOSTIC_INSTRUCTION, m->time_half_dots, 0, opcode);
}

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
static void diagnostic_commit(gbb_instance *m) {
    if (m->diagnostic_output == NULL || m->diagnostic_operation == NULL) return;
    memcpy(m->diagnostic_output + m->diagnostic_output_count, m->diagnostic_operation,
           m->diagnostic_operation_count * sizeof(*m->diagnostic_output));
    m->diagnostic_output_count += m->diagnostic_operation_count;
    m->diagnostic_operation = NULL;
    m->diagnostic_operation_count = 0;
}

struct gbb_test_dma_event {
    uint64_t time_half_dots;
    uint16_t address;
    uint8_t access;
    uint8_t value;
};

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
void gbb_test_observer_set(gbb_instance *m, gbb_test_bus_event *events, size_t capacity) {
    if (m == NULL) return;
    m->test_events = events;
    m->test_event_capacity = capacity;
    m->test_event_count = 0;
}

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
size_t gbb_test_observer_count(const gbb_instance *m) {
    return m == NULL ? 0 : m->test_event_count;
}

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
void gbb_test_ppu_observer_set(gbb_instance *m, gbb_test_bus_event *events,
                               size_t capacity) {
    if (m == NULL) return;
    m->test_ppu_events = events;
    m->test_ppu_event_capacity = capacity;
    m->test_ppu_event_count = 0;
}

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
size_t gbb_test_ppu_observer_count(const gbb_instance *m) {
    return m == NULL ? 0 : m->test_ppu_event_count;
}

/* MODEL: BOTH GATE-00 basis="private PPU test seam; profile refusal precedes mutation" */
int gbb_test_ppu_inject_after_read(gbb_instance *m, uint8_t access,
                                   uint16_t address, uint8_t value) {
    if (m == NULL || m->profile != GBB_PROFILE_DMG_CPU_B ||
        address < 0x8000u || address > 0x9FFFu ||
        (access != GBB_TEST_PPU_FETCH_MAP_DATA &&
         access != GBB_TEST_PPU_FETCH_LOW_DATA &&
         access != GBB_TEST_PPU_FETCH_HIGH_DATA &&
         access != GBB_TEST_PPU_OBJECT_LOW_DATA &&
         access != GBB_TEST_PPU_OBJECT_HIGH_DATA)) return 0;
    m->test_ppu_inject_access = access;
    m->test_ppu_inject_address = address;
    m->test_ppu_inject_value = value;
    m->test_ppu_inject_armed = 1u;
    return 1;
}

/* Private test seam: mutate SCX between device callbacks without inventing a
 * same-callback CPU/PPU ordering. */
/* MODEL: BOTH GATE-00 basis="private SCX test seam refuses unsupported profiles before state mutation" */
int gbb_test_set_scx(gbb_instance *m, uint8_t value) {
    if (m == NULL || m->profile != GBB_PROFILE_DMG_CPU_B) return 0;
    m->scx = value;
    return 1;
}

/* Private test seam: apply an SCX write after the transfer callback that
 * advances startup age to the named value, before the next PPU callback. */
/* MODEL: BOTH GATE-00 basis="private SCX scheduler validates DMG profile and phase before arming" */
int gbb_test_schedule_scx_write_after_transfer_age(gbb_instance *m,
                                                    uint8_t age, uint8_t value) {
    if (m == NULL || m->profile != GBB_PROFILE_DMG_CPU_B || age > 15u ||
        m->test_scx_write_armed != 0u ||
        (m->ppu_mode == 3u && m->ppu_transfer_age >= age)) return 0;
    m->test_scx_write_age = age;
    m->test_scx_write_value = value;
    m->test_scx_write_armed = 1u;
    return 1;
}

/* MODEL: BOTH GATE-00 basis="private test observer reads the scheduled-write flag without advancing the machine" */
int gbb_test_scx_write_pending(const gbb_instance *m) {
    return m != NULL && m->test_scx_write_armed != 0u;
}

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
void gbb_test_dma_observer_set(gbb_instance *m, gbb_test_dma_event *events,
                               size_t capacity) {
    if (m == NULL) return;
    m->test_dma_events = events;
    m->test_dma_event_capacity = capacity;
    m->test_dma_event_count = 0;
}

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
size_t gbb_test_dma_observer_count(const gbb_instance *m) {
    return m == NULL ? 0 : m->test_dma_event_count;
}

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
static void observe_dma(gbb_instance *m, uint16_t address, uint8_t access,
                        uint8_t value) {
    if (m->test_dma_events != NULL &&
        m->test_dma_event_count < m->test_dma_event_capacity) {
        gbb_test_dma_event *event = &m->test_dma_events[m->test_dma_event_count++];
        event->time_half_dots = m->time_half_dots;
        event->address = address;
        event->access = access;
        event->value = value;
    }
}

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
static void observe_ppu(gbb_instance *m, uint16_t address, uint8_t access,
                        uint8_t value) {
    if (m->test_ppu_events != NULL &&
        m->test_ppu_event_count < m->test_ppu_event_capacity) {
        gbb_test_bus_event *event = &m->test_ppu_events[m->test_ppu_event_count++];
        memset(event, 0, sizeof(*event));
        event->time_half_dots = m->time_half_dots;
        event->address = address;
        event->access = access;
        event->value = value;
    }
}

static void ppu_update_stat_line(gbb_instance *m);
static void hdma_request(gbb_instance *m);
static void speed_switch_apply_realign(gbb_instance *m);

/* MODEL: BOTH GATE-00 basis=model-neutral */
static void ppu_set_mode(gbb_instance *m, uint8_t mode) {
    if (m->ppu_mode != mode) {
        const uint8_t previous_mode = m->ppu_mode;
        m->ppu_mode = mode;
        observe_ppu(m, 0xFF41, 4, mode);
        /* MODEL: CGB_ONLY GATE-91 GUARD=model_is_cgb -- ordinary HBlank DMA requests only on a visible mode-3-to-0 edge */
        if (model_is_cgb(m) && previous_mode == 3u && mode == 0u &&
            (m->lcdc & 0x80u) != 0u &&
            m->ly < GBB_FRAME_HEIGHT)
            hdma_request(m);
        else if (GBB_P13_MUT(49) && model_is_cgb(m) &&
                 previous_mode == 3u && mode == 0u) { /* P13-05-M10: false HBlank trigger */
            hdma_request(m);
        }
        ppu_update_stat_line(m);
    }
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void ppu_update_stat_line(gbb_instance *m) {
    int line = 0;
    if ((m->lcdc & 0x80u) != 0) {
        line = (((m->ppu_mode == 0u) && ((m->stat & 0x08u) != 0)) ||
                ((m->ppu_mode == 1u) && ((m->stat & 0x10u) != 0)) ||
                ((m->ppu_mode == 2u) && ((m->stat & 0x20u) != 0)) ||
                ((m->ly == m->lyc) && ((m->stat & 0x40u) != 0)));
    }
    /* MODEL: UNKNOWN GATE-02 research:14 -- STAT interrupt line edge timing on CGB is unresearched; deferred by D-09/D-12 */
    if (line && !m->ppu_stat_line) {
        m->interrupt_flags |= 0x02u;
        observe_ppu(m, 0xFF0F, 5, (uint8_t)(0xE0u | m->interrupt_flags));
    }
    m->ppu_stat_line = (uint8_t)line;
}

/* MODEL: BOTH GATE-00 basis=diagnostics-only */
static void observe_bus(gbb_instance *m, uint64_t offset, uint16_t address, uint8_t access, uint8_t value) {
    uint64_t timestamp = 0u;
    if (!state_time_project(m->time_half_dots, offset, &timestamp)) return;
    if (access == 1) diagnostic_add(m, GBB_DIAGNOSTIC_BUS_READ, timestamp, address, value);
    else if (access == 2) diagnostic_add(m, GBB_DIAGNOSTIC_BUS_WRITE, timestamp, address, value);
    if (m->test_events != NULL && m->test_event_count < m->test_event_capacity) {
        gbb_test_bus_event *event = &m->test_events[m->test_event_count++];
        memset(event, 0, sizeof(*event));
        event->time_half_dots = timestamp;
        event->address = address;
        event->access = access;
        event->value = value;
    }
}

/* Model predicates are profile tests. They are the only way later code asks which console is
 * running, so a model difference is always visible as a guarded branch. */
/* MODEL: BOTH GATE-00 basis=profile-test */
static int model_is_dmg(const gbb_instance *m) { return m->profile == GBB_PROFILE_DMG_CPU_B; }

/* MODEL: BOTH GATE-00 basis=profile-test */
static int model_is_cgb(const gbb_instance *m) { return m->profile == GBB_PROFILE_CGB_CPU_E; }

/* Post-boot provenance table (D-06). Every value a profile starts with lives in one row, with
 * where the number came from. There are three columns: DMG (the DMG-CPU-B profile), CGB (the
 * CGB-CPU-E profile running a CGB-mode ROM) and COMPAT (the CGB-CPU-E profile running in DMG
 * compatibility mode, including with no ROM loaded, D-04). The DMG column records the value this
 * core implements, not necessarily Pan Docs: a cell that differs from Pan Docs says so in its
 * reason (diverges-from-pandocs) instead of being quietly "corrected", because the v0.1 DMG
 * baseline is byte-pinned (tests/test_cgb_postboot.c, tests/scripts/verify-dmg-baseline.sh).
 * Only COMPAT cells may carry HW_TEST, and only where a named Mooneye hardware test pins them;
 * no CGB-mode cell has a hardware oracle. */
typedef enum {
    PROV_HW_TEST = 1,
    PROV_PANDOCS,
    PROV_ORACLE_SAMEBOY,
    PROV_POLICY,
    PROV_HEADER_DERIVED
} post_boot_prov;

/* Numbered source list. */
typedef enum {
    SRC_NONE = 0,
    SRC_PANDOCS_POWER_UP = 1,   /* Pan Docs, Power Up Sequence */
    SRC_V01_POLICY_D025 = 2,    /* v0.1 DMG-CPU-B policy, DECISIONS D-025 */
    SRC_CART_HEADER = 3,        /* cartridge header byte $14D */
    SRC_MOONEYE_BOOT_REGS = 4,  /* Mooneye boot_regs-cgb (CPU registers, compat mode) */
    SRC_MOONEYE_BOOT_HWIO = 5,  /* Mooneye boot_hwio-C (I/O registers, compat mode) */
    SRC_MOONEYE_BOOT_DIV = 6,   /* Mooneye boot_div-cgbABCDE (DIV phase, compat mode) */
    SRC_SAMEBOY_ORACLE = 7,     /* SameBoy CGB boot state (differential oracle) */
    SRC_CGB_POLICY_D007 = 8     /* CGB-profile policy, phase 10 D-06 / D-07 */
} post_boot_source;

typedef enum {
    PB_A, PB_F, PB_B, PB_C, PB_D, PB_E, PB_H, PB_L, PB_SP, PB_PC,
    PB_DIV, PB_DIVIDER_COUNTER, PB_DIVIDER_PHASE,
    PB_TIMA, PB_TMA, PB_TAC,
    PB_SERIAL_DATA, PB_SERIAL_CONTROL,
    PB_IE, PB_IF, PB_IME,
    PB_NR11, PB_NR12, PB_CH1_ENABLED,
    PB_NR50, PB_NR51, PB_APU_POWER,
    PB_DMA_REGISTER,
    PB_LCDC, PB_STAT, PB_LY, PB_LYC, PB_SCX, PB_SCY, PB_WX, PB_WY,
    PB_BGP, PB_OBP0, PB_OBP1, PB_PPU_MODE,
    PB_JOYPAD_SELECT, PB_JOYPAD_BUTTONS,
    PB_KEY1, PB_VRAM_BANK, PB_SVBK, PB_WRAM_BANK, PB_BCPS, PB_OCPS,
    PB_FF56, PB_FF72, PB_FF73, PB_FF74, PB_FF75,
    PB_BG_CRAM_FILL, PB_OBJ_CRAM_FILL, PB_OPRI,
    PB_RAM_FILL,
    PB_FIELD_COUNT
} post_boot_field;

typedef struct {
    uint16_t value;
    uint8_t prov;
    uint8_t src_id;
    const char *reason;
} post_boot_cell;

typedef struct {
    uint8_t field;
    post_boot_cell dmg;
    post_boot_cell cgb;    /* CGB-CPU-E running a CGB-mode ROM */
    post_boot_cell compat; /* CGB-CPU-E in DMG compatibility mode, or with no ROM (D-04) */
} post_boot_row;

#define PB_PD(v) { (v), PROV_PANDOCS, SRC_PANDOCS_POWER_UP, "Pan Docs Power Up Sequence, DMG" }
#define PB_DIVERGES(v, why) { (v), PROV_POLICY, SRC_V01_POLICY_D025, why }
#define PB_POLICY(v, why) { (v), PROV_POLICY, SRC_V01_POLICY_D025, why }
/* CGB-profile cells. A CGB-mode cell never claims HW_TEST (no hardware oracle covers CGB mode). */
#define PBC_PD(v) { (v), PROV_PANDOCS, SRC_PANDOCS_POWER_UP, "Pan Docs Power Up Sequence, CGB" }
#define PBC_POLICY(v, why) { (v), PROV_POLICY, SRC_CGB_POLICY_D007, why }
/* Compat-mode cells pinned by a named Mooneye hardware test. */
#define PBK_REGS(v) { (v), PROV_HW_TEST, SRC_MOONEYE_BOOT_REGS, "Mooneye boot_regs-cgb, compat mode" }
#define PBK_HWIO(v) { (v), PROV_HW_TEST, SRC_MOONEYE_BOOT_HWIO, "Mooneye boot_hwio-C, compat mode" }
#define PBK_PD(v) { (v), PROV_PANDOCS, SRC_PANDOCS_POWER_UP, "Pan Docs Power Up Sequence, CGB in compatibility mode" }

/* DMG-column cells of CGB-only registers: the profile does not decode them (D-09), so the value is
 * inert. The reason says so rather than inventing a hardware claim. */
#define PB_NA(v) { (v), PROV_POLICY, SRC_V01_POLICY_D025, "not applicable on the DMG profile: the register is not decoded there (reads $FF, writes are ignored)" }
#define PB_INIT0 "initial $00 per D-10; no hardware oracle for this CGB register"
#define PB_IDX_VERIFY "no hardware oracle for CGB-mode index"

#define PB_VARIES "no hardware oracle for CGB mode; real hardware varies with the header and held buttons"
#define PB_CRAM_COMPAT "the compat renderer never reads CRAM and the data ports read $FF in compat mode; deterministic fill only"
#define PB_SAME_AS_DMG "same value as the DMG cell; Pan Docs gives no CGB-specific value"
#define PB_CH1_SILENT "channel 1 enabled-but-silent: current volume 0, no boot chime is synthesised (A2)"

static const post_boot_row post_boot[PB_FIELD_COUNT] = {
    { PB_A,  PB_PD(0x01u), PBC_PD(0x11u), PBK_REGS(0x11u) },
    /* F is $B0 (H and C set) on the DMG profile when header byte $14D is non-zero, else $80; the
     * DMG cell holds the $80 base. On the CGB profile F is $80 regardless of the header checksum. */
    { PB_F,  { 0x80u, PROV_HEADER_DERIVED, SRC_CART_HEADER, "$B0 when header byte $14D is non-zero, else $80" },
             PBC_PD(0x80u), PBK_REGS(0x80u) },
    /* Compat B follows the licensee title-sum rule, so the compat cell holds the no-ROM value and
     * post_boot_apply derives the rest from the header. */
    { PB_B,  PB_PD(0x00u), PBC_PD(0x00u),
             { 0x00u, PROV_PANDOCS, SRC_PANDOCS_POWER_UP, "Pan Docs: B is the title-byte sum when the licensee is $01 (or $33 with new licensee \"01\"), else $00; header-derived" } },
    { PB_C,  PB_PD(0x13u), PBC_PD(0x00u), PBK_REGS(0x00u) },
    { PB_D,  PB_PD(0x00u), PBC_PD(0xFFu), PBK_REGS(0x00u) },
    { PB_E,  PB_PD(0xD8u), PBC_PD(0x56u), PBK_REGS(0x08u) },
    { PB_H,  PB_PD(0x01u), PBC_PD(0x00u), PBK_REGS(0x00u) },
    /* Compat L is $7C unless the title-sum rule selects HL = $991A; post_boot_apply derives that. */
    { PB_L,  PB_PD(0x4Du), PBC_PD(0x0Du), PBK_REGS(0x7Cu) },
    { PB_SP, PB_PD(0xFFFEu), PBC_PD(0xFFFEu), PBK_REGS(0xFFFEu) },
    { PB_PC, PB_PD(0x0100u), PBC_PD(0x0100u), PBK_PD(0x0100u) },
    { PB_DIV, PB_PD(0xABu), PBC_POLICY(0x26u, PB_VARIES),
              { 0x26u, PROV_HW_TEST, SRC_MOONEYE_BOOT_DIV, "Mooneye boot_div-cgbABCDE; applicability CGB A-E, not a CGB-E-only claim" } },
    { PB_DIVIDER_COUNTER, PB_POLICY(0xAB00u, "internal 16-bit counter whose high byte is DIV"),
              PBC_POLICY(0x2678u, PB_VARIES),
              { 0x2678u, PROV_HW_TEST, SRC_MOONEYE_BOOT_DIV, "Mooneye boot_div-cgbABCDE; applicability CGB A-E, not a CGB-E-only claim" } },
    { PB_DIVIDER_PHASE, PB_POLICY(0u, "sub-tick phase of the divider counter starts aligned"),
              PBC_POLICY(0u, PB_VARIES),
              { 0u, PROV_HW_TEST, SRC_MOONEYE_BOOT_DIV, "Mooneye boot_div-cgbABCDE; applicability CGB A-E, not a CGB-E-only claim" } },
    { PB_TIMA, PB_PD(0x00u), PBC_PD(0x00u), PBK_PD(0x00u) },
    { PB_TMA, PB_PD(0x00u), PBC_PD(0x00u), PBK_PD(0x00u) },
    { PB_TAC, PB_PD(0x00u), PBC_PD(0x00u), PBK_PD(0x00u) },
    { PB_SERIAL_DATA, PB_PD(0x00u), PBC_PD(0x00u), PBK_PD(0x00u) },
    { PB_SERIAL_CONTROL, PB_PD(0x7Eu), PBC_PD(0x7Fu), PBK_HWIO(0x7Eu) },
    { PB_IE, PB_PD(0x00u), PBC_PD(0x00u), PBK_PD(0x00u) },
    { PB_IF, PB_DIVERGES(0x00u, "diverges-from-pandocs: IF reads $E0 here; Pan Docs lists $E1"),
             PBC_PD(0x01u), PBK_HWIO(0x01u) },
    { PB_IME, PB_PD(0x00u), PBC_PD(0x00u), PBK_PD(0x00u) },
    /* Channel 1 is enabled at hand-off (NR52 $F1) but its current volume is 0, so it is silent. */
    { PB_NR11, PB_PD(0x00u), PBC_PD(0x80u), PBK_HWIO(0x80u) },
    { PB_NR12, PB_PD(0x00u), PBC_PD(0xF3u), PBK_HWIO(0xF3u) },
    { PB_CH1_ENABLED, PB_PD(0u), PBC_POLICY(1u, PB_CH1_SILENT),
                      { 1u, PROV_POLICY, SRC_CGB_POLICY_D007, PB_CH1_SILENT } },
    { PB_NR50, PB_PD(0x77u),
               PBC_PD(0x77u), PBK_HWIO(0x77u) },
    { PB_NR51, PB_PD(0xF3u),
               PBC_PD(0xF3u), PBK_HWIO(0xF3u) },
    { PB_APU_POWER, PB_DIVERGES(1u, "diverges-from-pandocs: NR52 reads $F0 here; Pan Docs lists $F1 (channel 1 on)"),
                    PBC_PD(1u), PBK_HWIO(1u) },
    { PB_DMA_REGISTER, PB_PD(0xFFu), PBC_PD(0x00u), PBK_PD(0x00u) },
    { PB_LCDC, PB_PD(0x91u), PBC_PD(0x91u), PBK_PD(0x91u) },
    { PB_STAT, PB_DIVERGES(0x00u, "diverges-from-pandocs: stored STAT bits are 0 and the mode/LY below make STAT read $86; Pan Docs lists $85"),
               PBC_POLICY(0x00u, PB_VARIES), PBC_POLICY(0x00u, PB_VARIES) },
    { PB_LY, PB_PD(0x00u), PBC_POLICY(0x00u, PB_VARIES), PBC_POLICY(0x00u, PB_VARIES) },
    { PB_LYC, PB_PD(0x00u), PBC_PD(0x00u), PBK_PD(0x00u) },
    { PB_SCX, PB_PD(0x00u), PBC_PD(0x00u), PBK_PD(0x00u) },
    { PB_SCY, PB_PD(0x00u), PBC_PD(0x00u), PBK_PD(0x00u) },
    { PB_WX, PB_PD(0x00u), PBC_PD(0x00u), PBK_PD(0x00u) },
    { PB_WY, PB_PD(0x00u), PBC_PD(0x00u), PBK_PD(0x00u) },
    { PB_BGP, PB_PD(0xFCu), PBC_PD(0xFCu), PBK_PD(0xFCu) },
    { PB_OBP0, PB_DIVERGES(0xFFu, "diverges-from-pandocs: OBP0 is $FF here; Pan Docs does not give a fixed value"),
               PBC_POLICY(0xFFu, PB_SAME_AS_DMG), PBC_POLICY(0xFFu, PB_SAME_AS_DMG) },
    { PB_OBP1, PB_DIVERGES(0xFFu, "diverges-from-pandocs: OBP1 is $FF here; Pan Docs does not give a fixed value"),
               PBC_POLICY(0xFFu, PB_SAME_AS_DMG), PBC_POLICY(0xFFu, PB_SAME_AS_DMG) },
    { PB_PPU_MODE, PB_DIVERGES(2u, "diverges-from-pandocs: starts in mode 2 at line 0; Pan Docs STAT $85 implies vblank"),
                   PBC_POLICY(2u, PB_VARIES), PBC_POLICY(2u, PB_VARIES) },
    /* P1 reads $FF (select lines $30, no buttons) where Pan Docs lists $CF. */
    { PB_JOYPAD_SELECT, PB_DIVERGES(0x30u, "diverges-from-pandocs: P1 reads $FF here; Pan Docs lists $CF"),
                        { 0x30u, PROV_ORACLE_SAMEBOY, SRC_SAMEBOY_ORACLE, "SameBoy CGB boot state: P1 reads $FF" },
                        PBK_HWIO(0x30u) },
    { PB_JOYPAD_BUTTONS, PB_POLICY(0u, "no button held at power-on"),
                         PBC_POLICY(0u, "no button held at power-on"), PBC_POLICY(0u, "no button held at power-on") },
    /* KEY1 bit 0 is the armed flag; no speed switch is built, so it stays 0 until written. */
    { PB_KEY1, PB_NA(0u), PBC_PD(0u), PBK_PD(0u) },
    { PB_VRAM_BANK, PB_POLICY(0u, "the DMG profile pins the VRAM bank at 0"), PBC_PD(0u), PBK_PD(0u) },
    { PB_SVBK, PB_NA(0u), PBC_PD(0u), PBK_PD(0u) },
    { PB_WRAM_BANK, PB_POLICY(1u, "the DMG profile pins the switchable WRAM bank at 1"), PBC_PD(1u), PBK_PD(1u) },
    /* BCPS and OCPS: unused bit 6 reads 1. Compat-mode values are pinned by Mooneye boot_hwio-C;
     * the CGB-mode index has no oracle. */
    { PB_BCPS, PB_NA(0u), PBC_POLICY(0xC0u, PB_IDX_VERIFY), PBK_HWIO(0xC8u) },
    { PB_OCPS, PB_NA(0u), PBC_POLICY(0xC0u, PB_IDX_VERIFY), PBK_HWIO(0xD0u) },
    { PB_FF56, PB_NA(0u), PBC_POLICY(0u, "FF56 latch starts clear; LED and receiver-enable off; read mask is separate D-07 policy"),
              PBC_POLICY(0u, "compat mode does not decode FF56: reads $FF, writes ignored; internal latch remains 0") },
    { PB_FF72, PB_NA(0u), PBC_POLICY(0u, PB_INIT0), PBC_POLICY(0u, PB_INIT0) },
    { PB_FF73, PB_NA(0u), PBC_POLICY(0u, PB_INIT0), PBC_POLICY(0u, PB_INIT0) },
    { PB_FF74, PB_NA(0u), PBC_POLICY(0u, PB_INIT0), PBC_POLICY(0u, "compat mode does not decode FF74: reads $FF, writes ignored; stored value stays 0") },
    { PB_FF75, PB_NA(0u), PBC_POLICY(0u, "bits 4-6 stored; reads $8F with them clear"), PBC_POLICY(0u, "bits 4-6 stored; reads $8F with them clear") },
    /* Palette RAM fill word (D-14): every colour of the side is this RGB555 value, low byte first.
     * The compat renderer never reads CRAM and its data ports read $FF, so that column is a
     * deterministic fill only. OPRI is stored but has no priority effect after boot (D-08). */
    { PB_BG_CRAM_FILL, PB_NA(0u), PBC_PD(0x7FFFu), PBC_POLICY(0x7FFFu, PB_CRAM_COMPAT) },
    { PB_OBJ_CRAM_FILL, PB_NA(0u), PBC_POLICY(0x7FFFu, "Pan Docs calls OBJ CRAM uninitialised; white by policy (D-14)"),
                        PBC_POLICY(0x7FFFu, PB_CRAM_COMPAT) },
    { PB_OPRI, PB_NA(0u), PBC_POLICY(0u, "boot ROM leaves priority by OAM index; no hardware oracle (D-08)"),
               PBC_POLICY(0u, "compat mode reads OPRI as $FF; stored value inert") },
    { PB_RAM_FILL, PB_POLICY(0u, "D-025 deterministic fill"),
                   PBC_POLICY(0u, "D-025 deterministic fill"), PBC_POLICY(0u, "D-025 deterministic fill") },
};

_Static_assert(sizeof(post_boot) / sizeof(post_boot[0]) == PB_FIELD_COUNT,
               "post_boot[] must have one row per post_boot_field");

/* The column a profile and execution mode select (D-06). The no-ROM state of a CGB instance is
 * the compatibility column (D-04). */
/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static const post_boot_cell *post_boot_column(const gbb_instance *m, const post_boot_row *row) {
    if (model_is_dmg(m)) return &row->dmg;
    if (m->exec_mode == GBB_MODE_CGB) return &row->cgb;
    return &row->compat;
}

/* Compat-mode B and HL follow the licensee title-sum rule (Pan Docs): when the old licensee byte
 * $14B is $01, or $33 with new licensee "01" at $144-$145, B is the 8-bit sum of the title bytes
 * $134-$143 and HL is $991A if that sum is $43 or $58. Otherwise B is $00 and HL is $007C. */
/* MODEL: CGB_ONLY GATE-68 GUARD=model_is_cgb -- compat-mode B and HL are derived from the licensee title sum */
static void compat_title_registers(const gbb_instance *m, uint8_t *b, uint16_t *hl) {
    *b = 0u;
    *hl = 0x007Cu;
    if (!model_is_cgb(m) || m->rom == NULL || m->rom_size <= 0x14Cu) return;
    const uint8_t old_licensee = m->rom[0x14Bu];
    const int new_licensee_01 = m->rom[0x144u] == (uint8_t)'0' && m->rom[0x145u] == (uint8_t)'1';
    if (old_licensee != 0x01u && !(old_licensee == 0x33u && new_licensee_01)) return;
    uint8_t sum = 0u;
    for (unsigned i = 0x134u; i <= 0x143u; ++i) sum = (uint8_t)(sum + m->rom[i]);
    *b = sum;
    if (sum == 0x43u || sum == 0x58u) *hl = 0x991Au;
}

/* Assign every table-backed field. Rows are indexed by field, so each field is set exactly once;
 * the switch has no default so the compiler flags a field added to the enum but not handled. */
/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void post_boot_apply(gbb_instance *m) {
    const int compat_column = model_is_cgb(m) && m->exec_mode != GBB_MODE_CGB;
    uint8_t title_b = 0u;
    uint16_t title_hl = 0x007Cu;
    if (compat_column) compat_title_registers(m, &title_b, &title_hl);
    for (unsigned i = 0; i < PB_FIELD_COUNT; ++i) {
        const post_boot_cell *c = post_boot_column(m, &post_boot[i]);
        const uint8_t v = (uint8_t)c->value;
        switch ((post_boot_field)post_boot[i].field) {
        case PB_A: m->a = v; break;
        case PB_F: {
            /* MODEL: DMG_ONLY GATE-03 GUARD=model_is_dmg -- the header-checksum F branch exists on the DMG profile only; CGB F is $80 */
            const int checksum_nonzero = model_is_dmg(m) && m->rom != NULL && m->rom_size > 0x14Du &&
                                         m->rom[0x14Du] != 0;
            m->f = checksum_nonzero ? (uint8_t)(v | 0x30u) : v;
            break;
        }
        case PB_B: m->b = compat_column ? title_b : v; break;
        case PB_C: m->c = v; break;
        case PB_D: m->d = v; break;
        case PB_E: m->e = v; break;
        case PB_H: m->h = compat_column ? (uint8_t)(title_hl >> 8) : v; break;
        case PB_L: m->l = compat_column ? (uint8_t)title_hl : v; break;
        case PB_SP: m->sp = c->value; break;
        case PB_PC: m->pc = c->value; break;
        case PB_DIV:
            /* MODEL: BOTH GATE-04 basis="post_boot[] column per profile (D-06)" -- post-boot DIV differs by model */
            m->div = v; break;
        case PB_DIVIDER_COUNTER: m->divider_counter = c->value; break;
        case PB_DIVIDER_PHASE: m->divider_phase = v; break;
        case PB_TIMA: m->tima = v; break;
        case PB_TMA: m->tma = v; break;
        case PB_TAC: m->tac = v; break;
        case PB_SERIAL_DATA: m->serial_data = v; break;
        case PB_SERIAL_CONTROL:
            /* MODEL: BOTH GATE-05 basis="post_boot[] column per profile (D-06)" -- post-boot SC differs by model */
            m->serial_control = v; break;
        case PB_IE: m->ie = v; break;
        case PB_IF:
            /* MODEL: BOTH GATE-06 basis="post_boot[] column per profile (D-06)" -- post-boot IF differs by model */
            m->interrupt_flags = v; break;
        case PB_IME: m->ime = v; break;
        case PB_NR11: m->apu_pulse[0].duty_length = v; break;
        case PB_NR12: m->apu_pulse[0].envelope = v; break;
        case PB_CH1_ENABLED:
            /* Enabled with current volume 0 (the zeroed pulse state): NR52 reports channel 1 on but
             * the mixer produces no sample, and no boot chime is synthesised. The frequency and
             * timer are a valid idle state; the length counter is the value NR11 would load. */
            if (v != 0u) {
                apu_pulse_channel *p = &m->apu_pulse[0];
                p->enabled = 1;
                p->length = (uint16_t)(64u - (p->duty_length & 0x3Fu));
                p->frequency = 0x7FFu;
                p->frequency_low = 0xFFu;
                p->control = 0x07u; /* NR14 is $BF: the high period bits are set */
                p->timer = (uint16_t)((2048u - p->frequency) * GBB_APU_PULSE_HALF_DOTS);
                p->envelope_timer = (uint8_t)((p->envelope & 7u) == 0u ? 8u : p->envelope & 7u);
            }
            break;
        case PB_NR50:
            /* MODEL: BOTH GATE-07 basis="post_boot[] column per profile (D-06)" -- post-boot APU register literals differ by model */
            m->apu_nr50 = v; break;
        case PB_NR51: m->apu_nr51 = v; break;
        case PB_APU_POWER: m->apu_power = v; break;
        case PB_DMA_REGISTER:
            /* MODEL: BOTH GATE-08 basis="post_boot[] column per profile (D-06)" -- post-boot DMA register differs by model */
            m->dma_register = v; break;
        case PB_LCDC:
            /* MODEL: BOTH GATE-11 basis=PANDOCS -- LCDC, BGP and OBP post-boot values are common to both models */
            m->lcdc = v; break;
        case PB_STAT: m->stat = v; break;
        case PB_LY: m->ly = v; break;
        case PB_LYC: m->lyc = v; break;
        case PB_SCX: m->scx = v; break;
        case PB_SCY: m->scy = v; break;
        case PB_WX: m->wx = v; break;
        case PB_WY: m->wy = v; break;
        case PB_BGP: m->bgp = v; break;
        case PB_OBP0: m->obp0 = v; break;
        case PB_OBP1: m->obp1 = v; break;
        case PB_PPU_MODE:
            /* MODEL: UNKNOWN GATE-10 research:14 -- post-boot PPU mode, LY and STAT literals differ by model; the CGB mode-3 and line-0 timing question is deferred by D-09/D-12 */
            m->ppu_mode = v; break;
        case PB_JOYPAD_SELECT: m->joypad_select = v; break;
        case PB_JOYPAD_BUTTONS: m->joypad_buttons = v; break;
        case PB_KEY1: m->key1_armed = v; break;
        case PB_VRAM_BANK: m->vram_bank = v; break;
        case PB_SVBK: m->svbk = v; break;
        case PB_WRAM_BANK: m->wram_bank = v; break;
        case PB_BCPS: m->bcps = v; break;
        case PB_OCPS: m->ocps = v; break;
        case PB_FF56: m->ff56 = v; break;
        case PB_FF72: m->ff72 = v; break;
        case PB_FF73: m->ff73 = v; break;
        case PB_FF74: m->ff74 = v; break;
        case PB_FF75: m->ff75 = v; break;
        case PB_BG_CRAM_FILL:
        case PB_OBJ_CRAM_FILL: {
            /* MODEL: BOTH GATE-00 basis="post_boot[] column per profile (D-06)" -- palette RAM fill; the DMG column is inert and never read */
            uint8_t *cram = post_boot[i].field == PB_BG_CRAM_FILL ? m->bg_cram : m->obj_cram;
            for (unsigned word = 0; word < sizeof(m->bg_cram) / 2u; ++word) {
                cram[word * 2u] = (uint8_t)c->value;
                cram[word * 2u + 1u] = (uint8_t)(c->value >> 8);
            }
            break;
        }
        case PB_OPRI: m->opri = (uint8_t)(v & 1u); break;
        case PB_RAM_FILL:
            /* MODEL: BOTH GATE-09 basis=D-025 -- RAM fill is emulator policy; hardware power-on RAM is unspecified */
            memset(m->wram, v, sizeof(m->wram));
            memset(m->hram, v, sizeof(m->hram));
            memset(m->vram, v, sizeof(m->vram));
            memset(m->oam, v, sizeof(m->oam));
            break;
        case PB_FIELD_COUNT: break;
        }
    }
}

/* Work RAM is two fixed 4 KiB halves: C000-CFFF (and its echo E000-EFFF) is always bank 0, and
 * D000-DFFF (echo F000-FDFF) is wram[wram_bank]. Masking to 13 bits folds the echo onto the main
 * range. DMG pins wram_bank to 1, so the two halves are contiguous there and no profile branch is
 * needed on the access path. Callers pass only C000-FDFF. */
/* MODEL: BOTH GATE-00 basis="DMG pins wram_bank=1 and vram_bank=0" */
static const uint8_t *wram_byte(const gbb_instance *m, uint16_t address) {
    unsigned offset = (unsigned)address & 0x1FFFu;
    unsigned bank = offset < GBB_WRAM_BANK_SIZE ? 0u : m->wram_bank;
    return &m->wram[bank][offset & (GBB_WRAM_BANK_SIZE - 1u)];
}

/* MODEL: BOTH GATE-00 basis="DMG pins wram_bank=1 and vram_bank=0" */
static uint8_t *wram_byte_mut(gbb_instance *m, uint16_t address) {
    return (uint8_t *)wram_byte(m, address);
}

/* Register visibility (D-06, D-09, D-10). One row per address FF00-FF7F with a DMG, CGB-mode and
 * CGB-compat column. Rows for addresses the pre-CGB code in read8/write8 already handles are
 * EXISTING and are not decoded here. The DMG column of FF4C-FF7F is DMG_STOP: the DMG profile never
 * enters io_read_cgb/io_write_cgb, so reads there still stop and writes stay silent no-ops (C4).
 * A DEFERRED cell belongs to a later phase: its reads stop through read_supported before anything
 * changes, and its writes latch bus_unsupported and are dropped, so a guest never sees an invented
 * value (OQ5). Sources: IOS_PANDOCS (Pan Docs), IOS_HW_TEST (Mooneye boot_hwio-C / unused_hwio-C),
 * IOS_SAMEBOY (SameBoy oracle), IOS_POLICY (project choice). */
typedef enum {
    IO_UNSET = 0,     /* zero-initialised hole: a row missing from the table */
    IO_EXISTING,      /* handled by the pre-CGB read8/write8 chain */
    IO_DMG_STOP,      /* DMG only: reads $FF, writes are ignored (name is historical) */
    IO_CONST_FF,      /* reads $FF, writes ignored */
    IO_KEY1,
    IO_VBK,
    IO_SVBK,
    IO_STORE,         /* stored byte: reads (stored | read_or), writes keep (value & write_mask) */
    IO_DEFERRED_RW,   /* read stops, write latches and is dropped */
    IO_DEFERRED_W,    /* reads $FF, write latches and is dropped */
    IO_BCPD,          /* background palette data port (appended: IO_UNSET stays 0) */
    IO_OCPD,          /* object palette data port */
    IO_OPRI,          /* object priority mode: bit 0 stored, no effect after boot */
    IO_PCM12,         /* PCM12: channel 2:channel 1 digital DAC values */
    IO_PCM34          /* PCM34: channel 4:channel 3 digital DAC values */
} io_kind;

typedef enum { IOS_NONE = 0, IOS_PANDOCS, IOS_HW_TEST, IOS_SAMEBOY, IOS_POLICY, IOS_EXISTING } io_source;

typedef struct {
    uint8_t kind;
    uint8_t phase;       /* owning phase of a DEFERRED cell */
    uint8_t read_or;     /* STORE: bits that always read 1 */
    uint8_t write_mask;  /* STORE: bits that are stored */
} io_cell;

typedef struct {
    io_cell dmg, cgb, compat;
    uint8_t src;
} io_row;

#define IOC(k) { IO_##k, 0, 0, 0 }
#define IOC_DEF(k, ph) { IO_##k, (ph), 0, 0 }
#define IOC_ST(or_bits, wmask) { IO_STORE, 0, (or_bits), (wmask) }
#define IO_EXISTING_ROW { IOC(EXISTING), IOC(EXISTING), IOC(EXISTING), IOS_EXISTING }
#define IO_UNUSED_ROW { IOC(DMG_STOP), IOC(CONST_FF), IOC(CONST_FF), IOS_HW_TEST }

#define IO_VISIBILITY_ROWS 0x80u
static const io_row io_visibility[IO_VISIBILITY_ROWS] = {
    [0x00] = IO_EXISTING_ROW,
    [0x01] = IO_EXISTING_ROW,
    [0x02] = IO_EXISTING_ROW,
    [0x03] = IO_UNUSED_ROW,
    [0x04] = IO_EXISTING_ROW,
    [0x05] = IO_EXISTING_ROW,
    [0x06] = IO_EXISTING_ROW,
    [0x07] = IO_EXISTING_ROW,
    [0x08] = IO_UNUSED_ROW,
    [0x09] = IO_UNUSED_ROW,
    [0x0A] = IO_UNUSED_ROW,
    [0x0B] = IO_UNUSED_ROW,
    [0x0C] = IO_UNUSED_ROW,
    [0x0D] = IO_UNUSED_ROW,
    [0x0E] = IO_UNUSED_ROW,
    [0x0F] = IO_EXISTING_ROW,
    [0x10] = IO_EXISTING_ROW,
    [0x11] = IO_EXISTING_ROW,
    [0x12] = IO_EXISTING_ROW,
    [0x13] = IO_EXISTING_ROW,
    [0x14] = IO_EXISTING_ROW,
    [0x15] = IO_UNUSED_ROW,
    [0x16] = IO_EXISTING_ROW,
    [0x17] = IO_EXISTING_ROW,
    [0x18] = IO_EXISTING_ROW,
    [0x19] = IO_EXISTING_ROW,
    [0x1A] = IO_EXISTING_ROW,
    [0x1B] = IO_EXISTING_ROW,
    [0x1C] = IO_EXISTING_ROW,
    [0x1D] = IO_EXISTING_ROW,
    [0x1E] = IO_EXISTING_ROW,
    [0x1F] = IO_UNUSED_ROW,
    [0x20] = IO_EXISTING_ROW,
    [0x21] = IO_EXISTING_ROW,
    [0x22] = IO_EXISTING_ROW,
    [0x23] = IO_EXISTING_ROW,
    [0x24] = IO_EXISTING_ROW,
    [0x25] = IO_EXISTING_ROW,
    [0x26] = IO_EXISTING_ROW,
    [0x27] = IO_UNUSED_ROW,
    [0x28] = IO_UNUSED_ROW,
    [0x29] = IO_UNUSED_ROW,
    [0x2A] = IO_UNUSED_ROW,
    [0x2B] = IO_UNUSED_ROW,
    [0x2C] = IO_UNUSED_ROW,
    [0x2D] = IO_UNUSED_ROW,
    [0x2E] = IO_UNUSED_ROW,
    [0x2F] = IO_UNUSED_ROW,
    [0x30] = IO_EXISTING_ROW,
    [0x31] = IO_EXISTING_ROW,
    [0x32] = IO_EXISTING_ROW,
    [0x33] = IO_EXISTING_ROW,
    [0x34] = IO_EXISTING_ROW,
    [0x35] = IO_EXISTING_ROW,
    [0x36] = IO_EXISTING_ROW,
    [0x37] = IO_EXISTING_ROW,
    [0x38] = IO_EXISTING_ROW,
    [0x39] = IO_EXISTING_ROW,
    [0x3A] = IO_EXISTING_ROW,
    [0x3B] = IO_EXISTING_ROW,
    [0x3C] = IO_EXISTING_ROW,
    [0x3D] = IO_EXISTING_ROW,
    [0x3E] = IO_EXISTING_ROW,
    [0x3F] = IO_EXISTING_ROW,
    [0x40] = IO_EXISTING_ROW,
    [0x41] = IO_EXISTING_ROW,
    [0x42] = IO_EXISTING_ROW,
    [0x43] = IO_EXISTING_ROW,
    [0x44] = IO_EXISTING_ROW,
    [0x45] = IO_EXISTING_ROW,
    [0x46] = IO_EXISTING_ROW,
    [0x47] = IO_EXISTING_ROW,
    [0x48] = IO_EXISTING_ROW,
    [0x49] = IO_EXISTING_ROW,
    [0x4A] = IO_EXISTING_ROW,
    [0x4B] = IO_EXISTING_ROW,
    [0x4C] = { IOC(DMG_STOP), IOC(CONST_FF), IOC(CONST_FF), IOS_PANDOCS }, /* KEY0: CPU mode register, locked after boot; reads $FF, writes ignored */
    [0x4D] = { IOC(DMG_STOP), IOC(KEY1), IOC(CONST_FF), IOS_PANDOCS }, /* KEY1: speed switch; bit 7 reports speed and bit 0 arms it */
    [0x4E] = IO_UNUSED_ROW,
    [0x4F] = { IOC(DMG_STOP), IOC(VBK), IOC(VBK), IOS_PANDOCS }, /* VBK: VRAM bank; bit 0 selects the bank in CGB mode only */
    [0x50] = IO_UNUSED_ROW,
    [0x51] = { IOC(DMG_STOP), IOC_ST(0xFF, 0xFF), IOC(CONST_FF), IOS_POLICY }, /* FF51: private source high latch, read mask keeps $FF */
    [0x52] = { IOC(DMG_STOP), IOC_ST(0xFF, 0xF0), IOC(CONST_FF), IOS_POLICY }, /* FF52: private source low latch, read mask keeps $FF */
    [0x53] = { IOC(DMG_STOP), IOC_ST(0xFF, 0x1F), IOC(CONST_FF), IOS_POLICY }, /* FF53: private destination high latch */
    [0x54] = { IOC(DMG_STOP), IOC_ST(0xFF, 0xF0), IOC(CONST_FF), IOS_POLICY }, /* FF54: private destination low latch */
    [0x55] = { IOC(DMG_STOP), IOC_ST(0x00, 0xFF), IOC(CONST_FF), IOS_POLICY }, /* FF55: bounded HBlank control/status */
    [0x56] = { IOC(DMG_STOP), IOC_ST(0x3E, 0xC1), IOC(CONST_FF), IOS_POLICY }, /* RP: LED/enable per Pan Docs; reserved read bits are D-07 policy */
    [0x57] = IO_UNUSED_ROW,
    [0x58] = IO_UNUSED_ROW,
    [0x59] = IO_UNUSED_ROW,
    [0x5A] = IO_UNUSED_ROW,
    [0x5B] = IO_UNUSED_ROW,
    [0x5C] = IO_UNUSED_ROW,
    [0x5D] = IO_UNUSED_ROW,
    [0x5E] = IO_UNUSED_ROW,
    [0x5F] = IO_UNUSED_ROW,
    [0x60] = IO_UNUSED_ROW,
    [0x61] = IO_UNUSED_ROW,
    [0x62] = IO_UNUSED_ROW,
    [0x63] = IO_UNUSED_ROW,
    [0x64] = IO_UNUSED_ROW,
    [0x65] = IO_UNUSED_ROW,
    [0x66] = IO_UNUSED_ROW,
    [0x67] = IO_UNUSED_ROW,
    [0x68] = { IOC(DMG_STOP), IOC_ST(0x40, 0xBF), IOC_ST(0x40, 0xBF), IOS_HW_TEST }, /* BCPS: background palette index; unused bit 6 reads 1 */
    [0x69] = { IOC(DMG_STOP), IOC(BCPD), IOC(CONST_FF), IOS_PANDOCS }, /* BCPD: background palette data; auto-increment on write even when blocked, reads never increment; compat mode ignores it without increment */
    [0x6A] = { IOC(DMG_STOP), IOC_ST(0x40, 0xBF), IOC_ST(0x40, 0xBF), IOS_HW_TEST }, /* OCPS: object palette index; unused bit 6 reads 1 */
    [0x6B] = { IOC(DMG_STOP), IOC(OCPD), IOC(CONST_FF), IOS_PANDOCS }, /* OCPD: object palette data; same port rules as BCPD; compat mode ignores it without increment */
    [0x6C] = { IOC(DMG_STOP), IOC(OPRI), IOC(CONST_FF), IOS_SAMEBOY }, /* OPRI: bit 0 stored and read back as $FE|bit0 in CGB mode; no effect on priority after boot (SameBoy memory.c; Pan Docs 'no effect ... after the boot ROM has been unmapped', TO BE VERIFIED); UNKNOWN */
    [0x6D] = IO_UNUSED_ROW,
    [0x6E] = IO_UNUSED_ROW,
    [0x6F] = IO_UNUSED_ROW,
    [0x70] = { IOC(DMG_STOP), IOC(SVBK), IOC(CONST_FF), IOS_PANDOCS }, /* SVBK: WRAM bank; raw 3 bits read back, 0 selects bank 1 */
    [0x71] = IO_UNUSED_ROW,
    [0x72] = { IOC(DMG_STOP), IOC_ST(0x00, 0xFF), IOC_ST(0x00, 0xFF), IOS_SAMEBOY }, /* FF72: undocumented CGB register, fully read/write */
    [0x73] = { IOC(DMG_STOP), IOC_ST(0x00, 0xFF), IOC_ST(0x00, 0xFF), IOS_SAMEBOY }, /* FF73: undocumented CGB register, fully read/write */
    [0x74] = { IOC(DMG_STOP), IOC_ST(0x00, 0xFF), IOC(CONST_FF), IOS_SAMEBOY }, /* FF74: undocumented CGB register; compat mode locks it */
    [0x75] = { IOC(DMG_STOP), IOC_ST(0x8F, 0x70), IOC_ST(0x8F, 0x70), IOS_PANDOCS }, /* FF75: only bits 4-6 are stored; the rest read 1 */
    [0x76] = { IOC(DMG_STOP), IOC(PCM12), IOC(CONST_FF), IOS_PANDOCS }, /* PCM12: channel 2:channel 1 digital output; compatibility mode locks it */
    [0x77] = { IOC(DMG_STOP), IOC(PCM34), IOC(CONST_FF), IOS_PANDOCS }, /* PCM34: channel 4:channel 3 digital output; compatibility mode locks it */
    [0x78] = IO_UNUSED_ROW,
    [0x79] = IO_UNUSED_ROW,
    [0x7A] = IO_UNUSED_ROW,
    [0x7B] = IO_UNUSED_ROW,
    [0x7C] = IO_UNUSED_ROW,
    [0x7D] = IO_UNUSED_ROW,
    [0x7E] = IO_UNUSED_ROW,
    [0x7F] = IO_UNUSED_ROW,
};

/* The cell the profile and execution mode select. Callers pass FF00-FF7F on the CGB profile. */
/* MODEL: CGB_ONLY GATE-69 GUARD=model_is_cgb -- the CGB register decode is never reached on the DMG profile */
static const io_cell *io_cgb_cell(const gbb_instance *m, uint16_t address) {
    const io_row *row = &io_visibility[address - 0xFF00u];
    if (!model_is_cgb(m)) return &row->dmg;
    return m->exec_mode == GBB_MODE_CGB ? &row->cgb : &row->compat;
}

/* CPU access locks for the PPU-owned memories. CRAM has its own predicate (D-12). */
/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static int cpu_vram_access_allowed(const gbb_instance *m) {
    /* MODEL: UNKNOWN GATE-13 research:14 -- VRAM CPU lock window during mode 3; CGB lock-edge offsets are unresearched and deferred by D-09/D-12 */
    return (m->lcdc & 0x80u) == 0 || m->ppu_mode != 3u;
}

/* CRAM CPU lock. SameBoy's edge offsets and the black-pixel quirk are not modelled (D-12). */
/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static int cpu_cram_access_allowed(const gbb_instance *m) {
    /* MODEL: UNKNOWN GATE-76 research:14 -- CRAM CPU lock is a plain mode-3 predicate; edge offsets unresearched (D-12) */
    return (m->lcdc & 0x80u) == 0 || m->ppu_mode != 3u;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static int cpu_oam_access_allowed(const gbb_instance *m) {
    /* MODEL: UNKNOWN GATE-14 research:14 -- OAM CPU lock window during modes 2 and 3; CGB lock-edge offsets are unresearched and deferred by D-09/D-12 */
    return (m->lcdc & 0x80u) == 0 || m->ppu_mode == 0u || m->ppu_mode == 1u;
}

/* Palette data port write (D-11). The index register keeps bit 7 (auto-increment) and bit 6 reads 1
 * through the STORE mask on BCPS/OCPS; here only bits 0-5 address the 64-byte array. The index
 * advances after every write while bit 7 is set, even a write the mode-3 lock blocked, and it wraps
 * 63 to 0 inside bits 0-5 so no index bit leaks into bit 6. */
/* MODEL: BOTH GATE-00 basis=cgb-only-callers */
static void cram_data_write(uint8_t *index_reg, uint8_t cram[64], uint8_t value, int allowed) {
    const unsigned idx = (unsigned)*index_reg & 0x3Fu;
    if (allowed) cram[idx] = value;
    if ((*index_reg & 0x80u) != 0u) *index_reg = (uint8_t)(0x80u | ((idx + 1u) & 0x3Fu));
}

/* Palette data port read (D-11): the stored byte, or $FF while the lock blocks it. Never touches
 * the index register. */
/* MODEL: BOTH GATE-00 basis=cgb-only-callers */
static uint8_t cram_data_read(uint8_t index_reg, const uint8_t cram[64], int allowed) {
    return allowed ? cram[(unsigned)index_reg & 0x3Fu] : 0xFFu;
}

/* Storage behind a STORE cell. */
/* MODEL: BOTH GATE-00 basis="CGB-only storage selected by address" */
static const uint8_t *io_store_ptr(const gbb_instance *m, uint16_t address) {
    switch (address) {
    case 0xFF51: return &m->hdma.source_high;
    case 0xFF52: return &m->hdma.source_low;
    case 0xFF53: return &m->hdma.destination_high;
    case 0xFF54: return &m->hdma.destination_low;
    case 0xFF55: return &m->hdma.control_readback;
    case 0xFF56: return &m->ff56;
    case 0xFF68: return &m->bcps;
    case 0xFF6A: return &m->ocps;
    case 0xFF72: return &m->ff72;
    case 0xFF73: return &m->ff73;
    case 0xFF74: return &m->ff74;
    case 0xFF75: return &m->ff75;
    default: return NULL;
    }
}

static void hdma_register_write(gbb_instance *m, uint16_t address, uint8_t value);

/* Read FF4C-FF7F on the CGB profile. */
/* MODEL: CGB_ONLY GATE-70 GUARD=model_is_cgb -- CGB register reads */
static uint8_t io_read_cgb(const gbb_instance *m, uint16_t address) {
    if (!model_is_cgb(m)) return 0xFFu;
    const io_cell *c = io_cgb_cell(m, address);
    switch (c->kind) {
    case IO_KEY1: return (uint8_t)(0x7Eu | ((m->double_speed & 1u) << 7) | (m->key1_armed & 1u));
    case IO_VBK: return (uint8_t)(0xFEu | (m->vram_bank & 1u));
    case IO_SVBK: return (uint8_t)(0xF8u | (m->svbk & 7u));
    case IO_STORE: {
        const uint8_t *p = io_store_ptr(m, address);
        return p == NULL ? 0xFFu : (uint8_t)(*p | c->read_or);
    }
    case IO_BCPD: return cram_data_read(m->bcps, m->bg_cram, cpu_cram_access_allowed(m));
    case IO_OCPD: return cram_data_read(m->ocps, m->obj_cram, cpu_cram_access_allowed(m));
    case IO_OPRI: return (uint8_t)(0xFEu | (m->opri & 1u));
    case IO_PCM12:
    case IO_PCM34: return apu_pcm_read(m, address);
    default: return 0xFFu; /* CONST_FF, DEFERRED_W; DEFERRED_RW is refused before the read */
    }
}

/* Write FF4C-FF7F on the CGB profile. */
/* MODEL: CGB_ONLY GATE-71 GUARD=model_is_cgb -- CGB register writes */
static void io_write_cgb(gbb_instance *m, uint16_t address, uint8_t value) {
    if (!model_is_cgb(m)) return;
    if (address == 0xFF4Cu) return; /* D-03: KEY0 never changes speed or mode. P12-M32 */
    const io_cell *c = io_cgb_cell(m, address);
    switch (c->kind) {
    case IO_KEY1: m->key1_armed = (uint8_t)(value & 1u); break;
    case IO_VBK:
        /* Compatibility mode keeps the bank at 0: a DMG ROM cannot reach VRAM bank 1. */
        if (m->exec_mode == GBB_MODE_CGB) m->vram_bank = (uint8_t)(value & 1u);
        break;
    case IO_SVBK:
        m->svbk = (uint8_t)(value & 7u);
        m->wram_bank = m->svbk != 0u ? m->svbk : 1u;
        break;
    case IO_STORE: {
        if (address >= 0xFF51u && address <= 0xFF55u) {
            hdma_register_write(m, address, value);
            break;
        }
        uint8_t *p = (uint8_t *)io_store_ptr(m, address); /* m is mutable here */
        if (p != NULL) *p = (uint8_t)(value & c->write_mask);
        break;
    }
    case IO_BCPD: cram_data_write(&m->bcps, m->bg_cram, value, cpu_cram_access_allowed(m)); break;
    case IO_OCPD: cram_data_write(&m->ocps, m->obj_cram, value, cpu_cram_access_allowed(m)); break;
    case IO_OPRI:
        /* MODEL: UNKNOWN GATE-77 research:14 -- OPRI is stored without priority effect after boot (D-08) */
        m->opri = (uint8_t)(value & 1u);
        break;
    case IO_PCM12:
    case IO_PCM34:
#if GBB_TEST_CGB_PCM_WRITABLE
        {
            const unsigned index = address == 0xFF76u ? 0u : 1u;
            m->apu_pcm_test_override[index] = value;
            m->apu_pcm_test_override_valid |= (uint8_t)(1u << index);
        }
#endif
        break;
    case IO_DEFERRED_RW:
    case IO_DEFERRED_W:
        m->bus_unsupported = 1;
        m->bus_unsupported_address = address;
        break;
    default: break;
    }
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void reset_state(gbb_instance *m) {
    cart_reset_registers(&m->cart);
    /* APU channel state is cleared first: the post-boot table then sets channel 1 on the CGB
     * columns. The DMG column leaves it zero, as before. */
    memset(m->apu_pulse, 0, sizeof(m->apu_pulse));
    memset(&m->apu_wave, 0, sizeof(m->apu_wave));
    memset(&m->apu_noise, 0, sizeof(m->apu_noise));
    m->ff56 = 0u; /* LED and receiver disabled; reserved bits are supplied by the read mask. */
#if GBB_TEST_CGB_PCM_WRITABLE
    memset(m->apu_pcm_test_override, 0, sizeof(m->apu_pcm_test_override));
    m->apu_pcm_test_override_valid = 0u;
#endif
    post_boot_apply(m);
    m->ime_delay = 0;
    m->serial_bits = 0;
    m->apu_sequencer_step = 0u;
    m->apu_sample_phase = 0u;
    memset(m->audio_event_ring, 0, sizeof(m->audio_event_ring));
    m->audio_event_head = 0u;
    m->audio_mix_level[0] = m->audio_mix_level[1] = 0;
    memset(m->audio_hpf_input, 0, sizeof(m->audio_hpf_input));
    memset(m->audio_hpf_output, 0, sizeof(m->audio_hpf_output));
    m->timer_signal = 0;
    m->timer_reload_pending = 0;
    m->timer_reload_remaining = 0;
    m->timer_reloaded_at = UINT64_MAX;
    m->instruction_start_half_dots = 0;
    m->serial_edge_remaining = 0;
    m->serial_active = 0;
    m->bus_unsupported = 0;
    m->bus_unsupported_address = 0u;
    m->dma_page = 0;
    m->dma_pending_page = 0;
    m->dma_index = 0;
    m->dma_phase = 0;
    m->dma_active = 0;
    m->dma_start_pending = 0;
    m->dma_cpu_blocked = 0;
    memset(&m->hdma, 0, sizeof(m->hdma));
    m->hdma.control_readback = 0xFFu;
    m->halted = 0;
    m->stopped = 0;
    m->halt_bug = 0;
    m->double_speed = 0u; /* P12-M24 */
    m->cpu_stall_kind = GBB_STALL_NONE; /* P12-M25 */
    m->cpu_stall_half_dots = 0u; /* P12-M25 */
    m->stop_switch_pending = 0u;
    m->key1_armed = 0u; /* P12-M26 */
    memset(m->frame_working, 0, sizeof(m->frame_working));
    memset(m->frame_completed, 0, sizeof(m->frame_completed));
    memset(m->rgb_working, 0, sizeof(m->rgb_working));
    memset(m->rgb_completed, 0, sizeof(m->rgb_completed));
    m->frame_generation = 0;
    m->frame_completion_half_dots = 0;
    m->ppu_dot = 0;
    m->ppu_half_phase = 0;
    m->ppu_stat_line = 0;
    m->ppu_scan_index = 0;
    memset(m->ppu_fifo, 0, sizeof(m->ppu_fifo));
    m->ppu_fifo_head = 0;
    m->ppu_fifo_count = 0;
    m->ppu_fetch_stage = 0;
    m->ppu_fetch_phase = 0;
    m->ppu_fetch_enqueued = 0;
    m->ppu_transfer_age = 0;
    m->ppu_output_x = 0;
    m->ppu_scroll_discard = 0;
    m->ppu_fine_scroll = 0;
    ppu_fetch_latches_clear(m);
    ppu_object_pipeline_clear(m);
    m->ppu_fetch_source_cursor = 0u;
    m->test_ppu_inject_address = 0u;
    m->test_ppu_inject_access = 0u;
    m->test_ppu_inject_value = 0u;
    m->test_ppu_inject_armed = 0u;
    m->test_scx_write_age = 0u;
    m->test_scx_write_value = 0u;
    m->test_scx_write_armed = 0u;
    m->ppu_mode3_stall = 0;
    m->ppu_window_started = 0;
    m->ppu_transfer_complete = 0;
    m->ppu_objects_stalled = 0;
    m->ppu_object_tiles_fetched = 0;
    memset(m->ppu_selected_objects, 0, sizeof(m->ppu_selected_objects));
    m->ppu_selected_object_count = 0;
    m->ppu_window_line = 0;
    m->ppu_window_line_drawn = 0;
    m->ppu_window_y_triggered = 0u;
    m->time_half_dots = 0;
    m->input_event_count = 0;
    m->lockup_pc = 0;
    m->lockup_opcode = 0;
    m->locked = 0;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static uint8_t joypad_value(const gbb_instance *m) {
    uint8_t lines = 0x0Fu;
    /* MODEL: BOTH GATE-12 basis=pandocs-joyp -- P1 button and direction select lines are the same on both models */
    if ((m->joypad_select & 0x20u) == 0)
        lines &= (uint8_t)~((m->joypad_buttons >> 4) & 0x0Fu);
    if ((m->joypad_select & 0x10u) == 0)
        lines &= (uint8_t)~(m->joypad_buttons & 0x0Fu);
    return (uint8_t)(0xC0u | m->joypad_select | lines);
}

/* Request JOYP IF at the ordered software boundary that changes the selected
 * active-low pins. Pin settling, bounce, and CPU-B sampling latency are outside
 * this event-boundary model. */
/* MODEL: BOTH GATE-00 basis=model-neutral */
static void joypad_request_falling_edge(gbb_instance *m, uint8_t previous) {
    uint8_t current = (uint8_t)(joypad_value(m) & 0x0Fu);
    if ((previous & (uint8_t)~current & 0x0Fu) != 0)
        m->interrupt_flags |= 0x10u;
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static uint16_t apu_pulse_frequency(const apu_pulse_channel *pulse) {
    return (uint16_t)(pulse->frequency_low | ((pulse->control & 7u) << 8));
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static uint32_t apu_noise_period(const apu_noise_channel *noise) {
    static const uint8_t divisor[8] = {8u,16u,32u,48u,64u,80u,96u,112u};
    return ((uint32_t)divisor[noise->polynomial & 7u] << (noise->polynomial >> 4)) * 2u;
}

/* MODEL: BOTH GATE-00 basis="shared channel length-counter helper" */
static void apu_length_enable_write(gbb_instance *m, uint8_t previous_control,
                                    uint8_t control, uint16_t *length, int *enabled) {
    /* Pan Docs: extra length clocking is not CGB-only. Writing the length-enable
     * edge while the next sequencer step does not clock length decrements once. */
    if ((m->apu_sequencer_step & 1u) == 0u ||
        (previous_control & 0x40u) != 0u || (control & 0x40u) == 0u || *length == 0u)
        return;
    --*length;
    if (*length == 0u) *enabled = 0;
}

/* MODEL: BOTH GATE-00 basis="shared channel length-counter helper" */
static void apu_length_reload_on_trigger(gbb_instance *m, uint16_t *length,
                                         uint16_t maximum, uint8_t control) {
    if (*length != 0u) return;
    *length = maximum;
    if (model_is_cgb(m) && (control & 0x40u) != 0u &&
        (m->apu_sequencer_step & 1u) != 0u)
        --*length;
}

/* A DAC-on envelope write after a trigger re-enables a triggered, unexpired channel, but only on the
 * 0->1 DAC edge this write turns on. A channel disabled by a sweep overflow or an expired length
 * keeps its DAC on, so a later envelope write is not that edge and must not restart it. It does not
 * re-trigger: the frequency, duty phase and sweep shadow keep the values the trigger set. */
/* MODEL: BOTH GATE-00 basis=model-neutral */
static void apu_pulse_dac_on(apu_pulse_channel *pulse, int dac_was_off) {
    pulse->volume = (uint8_t)(pulse->envelope >> 4);
    pulse->envelope_timer = (uint8_t)((pulse->envelope & 7u) == 0u ? 8u : pulse->envelope & 7u);
    if (dac_was_off && pulse->timer != 0u &&
        ((pulse->control & 0x40u) == 0u || pulse->length != 0u))
        pulse->enabled = 1;
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static void apu_noise_dac_on(apu_noise_channel *noise, int dac_was_off) {
    noise->volume = (uint8_t)(noise->envelope >> 4);
    noise->envelope_timer = (uint8_t)((noise->envelope & 7u) == 0u ? 8u : noise->envelope & 7u);
    if (dac_was_off && noise->timer != 0u &&
        ((noise->control & 0x40u) == 0u || noise->length != 0u))
        noise->enabled = 1;
}

/* Pan Docs' consistent manual envelope rule for a playing channel: with the old
 * envelope in increase mode and period zero, writing NRx2 with period zero
 * increments the volume by one. Returns 1 when this rule handled the write, so
 * the DAC-on reset is skipped. */
/* MODEL: BOTH GATE-00 basis=model-neutral */
static int apu_envelope_zombie_write(int enabled, uint8_t previous_envelope,
                                     uint8_t value, uint8_t *volume,
                                     uint8_t *envelope_timer) {
    if (!enabled || (previous_envelope & 7u) != 0u ||
        (previous_envelope & 8u) == 0u || (value & 7u) != 0u || (value & 8u) == 0u)
        return 0;
    if (*volume < 15u) ++*volume;
    *envelope_timer = 8u;
    return 1;
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static void apu_pulse_trigger(gbb_instance *m, unsigned index) {
    apu_pulse_channel *pulse = &m->apu_pulse[index];
    int sweep_overflow = 0;
    pulse->frequency = apu_pulse_frequency(pulse);
    /* The duty step is not reset by a trigger, only by powering the APU off. */
    pulse->timer = (uint16_t)((2048u - pulse->frequency) * GBB_APU_PULSE_HALF_DOTS);
    pulse->volume = (uint8_t)(pulse->envelope >> 4);
    pulse->envelope_timer = (uint8_t)((pulse->envelope & 7u) == 0u ? 8u : pulse->envelope & 7u);
    apu_length_reload_on_trigger(m, &pulse->length, 64u, pulse->control);
    if (index == 0u) {
        const uint8_t period = (uint8_t)((pulse->sweep >> 4) & 7u);
        const uint8_t shift = (uint8_t)(pulse->sweep & 7u);
        pulse->sweep_shadow = pulse->frequency;
        pulse->sweep_timer = period == 0u ? 8u : period;
        pulse->sweep_enabled = period != 0u || shift != 0u;
        pulse->sweep_negate_used = 0;
        if (shift != 0u) {
            int32_t delta = (int32_t)(pulse->sweep_shadow >> shift);
            if ((pulse->sweep & 8u) != 0u) {
                pulse->sweep_negate_used = 1;
                delta = -delta;
            }
            if ((int32_t)pulse->sweep_shadow + delta > 2047 ||
                (int32_t)pulse->sweep_shadow + delta < 0) sweep_overflow = 1;
        }
    }
    pulse->enabled = m->apu_power && (pulse->envelope & 0xF8u) != 0u &&
                     !sweep_overflow;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void apu_power_off(gbb_instance *m) {
    memset(m->apu_pulse, 0, sizeof(m->apu_pulse));
    memset(&m->apu_noise, 0, sizeof(m->apu_noise));
    /* Wave RAM survives NR52 power-off; channel state, including the fetched sample, resets. */
    /* MODEL: UNKNOWN GATE-15 research:14 -- CGB-E off state is qualified; DMG length retention is unexecuted and outside the frozen baseline */
    memset(&m->apu_wave, 0, offsetof(apu_wave_channel, ram));
    memset((uint8_t *)&m->apu_wave + offsetof(apu_wave_channel, position), 0,
           sizeof(m->apu_wave) - offsetof(apu_wave_channel, position));
    m->apu_nr50 = 0u;
    m->apu_nr51 = 0u;
    m->apu_sequencer_step = 0u;
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static int cpu_hram_address(uint16_t address) {
    return address >= 0xFF80u && address <= 0xFFFEu;
}

static void ppu_begin_object_scan(gbb_instance *m);

/* Cartridge-side read: ROM at 0000-7FFF and cartridge RAM or RTC at A000-BFFF, decided by the mapper and
 * not by the console. Shared by the CPU bus (read8) and the CGB OAM DMA source map (D-16), so the two
 * can never disagree about what the cartridge returns. Any other address reads $FF. */
/* MODEL: BOTH GATE-00 basis=cartridge-side */
static uint8_t cart_read(const gbb_instance *m, uint16_t address) {
    /* MODEL: BOTH GATE-22 basis=cartridge-side -- ROM reads are decided by the mapper, not the console */
    if (address < 0x8000u) {
        if (m->rom == NULL || address >= m->rom_size) return 0xFFu;
        switch (m->cart.kind) {
        case CART_MBC1: {
            const size_t bank = mbc1_rom_bank(&m->cart, m->rom_size, address);
            const size_t offset = bank * 0x4000u + (size_t)(address & 0x3FFFu);
            return offset < m->rom_size ? m->rom[offset] : 0xFFu;
        }
        case CART_MBC2: {
            /* The stored bank is already translated and masked at write time. */
            const size_t bank = address < 0x4000u ? 0u : (size_t)m->cart.rom_bank_lo;
            const size_t offset = bank * 0x4000u + (size_t)(address & 0x3FFFu);
            return offset < m->rom_size ? m->rom[offset] : 0xFFu;
        }
        case CART_MBC3: {
            /* The stored bank is already translated and masked at write time. */
            const size_t bank = address < 0x4000u ? 0u : (size_t)m->cart.rom_bank_lo;
            const size_t offset = bank * 0x4000u + (size_t)(address & 0x3FFFu);
            return offset < m->rom_size ? m->rom[offset] : 0xFFu;
        }
        case CART_MBC5: {
            const size_t bank = address < 0x4000u ? 0u
                : mbc5_rom_bank(&m->cart, m->rom_size / 0x4000u);
            const size_t offset = bank * 0x4000u + (size_t)(address & 0x3FFFu);
            return offset < m->rom_size ? m->rom[offset] : 0xFFu;
        }
        case CART_ROM_ONLY:
        default:
            return m->rom[address];
        }
    }
    if (address >= 0xA000u && address <= 0xBFFFu) {
        switch (m->cart.kind) {
        case CART_MBC1:
            if (m->cart.ram_enabled && m->cartridge_ram != NULL &&
                m->cartridge_ram_size != 0u)
                return m->cartridge_ram[mbc1_ram_offset(&m->cart, m->cartridge_ram_size, address)];
            return 0xFFu;
        case CART_MBC2:
            /* All 8192 addresses echo the 512 cells; upper nibble reads as 1s. */
            if (m->cart.ram_enabled && m->cartridge_ram != NULL &&
                m->cartridge_ram_size == MBC2_RAM_BYTES)
                return m->cartridge_ram[address & 0x1FFu];
            return 0xFFu;
        case CART_MBC3:
            /* Selections $00-$03 reach RAM, $08-$0C the latched RTC bytes on timer
             * types; every other value maps nothing. */
            if (m->cart.ram_enabled && m->cart.has_timer &&
                m->cart.ram_bank >= 0x08u && m->cart.ram_bank <= 0x0Cu)
                return rtc_read_mask(m->cart.ram_bank - 0x08u,
                                     m->cart.rtc_l[m->cart.ram_bank - 0x08u]);
            if (m->cart.ram_enabled && m->cartridge_ram != NULL &&
                m->cartridge_ram_size != 0u && m->cart.ram_bank <= 0x03u) {
                const size_t banks = m->cartridge_ram_size / 0x2000u;
                const size_t bank = (size_t)m->cart.ram_bank & (banks - 1u);
                return m->cartridge_ram[bank * 0x2000u + (size_t)(address & 0x1FFFu)];
            }
            return 0xFFu;
        case CART_MBC5:
            if (m->cart.ram_enabled && m->cartridge_ram != NULL &&
                m->cartridge_ram_size != 0u) {
                const size_t banks = m->cartridge_ram_size / 0x2000u;
                const size_t bank = (size_t)m->cart.ram_bank & (banks - 1u);
                return m->cartridge_ram[bank * 0x2000u + (size_t)(address & 0x1FFFu)];
            }
            return 0xFFu;
        case CART_ROM_ONLY:
        default:
            return 0xFFu; /* absent cartridge RAM: the undriven data bus reads $FF on both profiles */
        }
    }
    return 0xFFu;
}

/* MODEL: CGB_ONLY GATE-92 GUARD=model_is_cgb -- a visible HBlank edge latches one request for an armed block */
static void hdma_request(gbb_instance *m) {
    /* A manual HALT pauses ordinary admission. An already admitted block is
     * owned by the scheduler and continues through its active state. */
    if (!model_is_cgb(m) || m->exec_mode != GBB_MODE_CGB ||
        (m->halted && !GBB_P13_MUT(48))) return; /* P13-05-M09: HALT admission */
    if (m->hdma.mode == 1u && !m->hdma.active && !m->hdma.pending_hblank &&
        m->hdma.blocks_remaining != 0u)
        m->hdma.pending_hblank = 1u;
}

/* MODEL: CGB_ONLY GATE-93 GUARD=model_is_cgb -- HDMA sources are cartridge ROM/RAM and direct WRAM; every other window reads $FF */
static int hdma_source_valid(const gbb_instance *m, uint16_t address) {
    if (!model_is_cgb(m) || m->exec_mode != GBB_MODE_CGB) return 0;
    if (address < 0x8000u)
        return m->rom != NULL;
    return (address >= 0xA000u && address <= 0xBFFFu) ||
           (address >= 0xC000u && address <= 0xDFFFu);
}

/* MODEL: CGB_ONLY GATE-94 GUARD=model_is_cgb -- HDMA reads only the reviewed mapper or WRAM storage path; any other source yields $FF without touching host memory */
static uint8_t hdma_source_read(const gbb_instance *m, uint16_t address) {
    if (!hdma_source_valid(m, address)) return 0xFFu;
    if (address < 0x8000u || (address >= 0xA000u && address <= 0xBFFFu))
        return cart_read(m, address);
    return *wram_byte(m, address);
}

/* MODEL: CGB_ONLY GATE-95 GUARD=model_is_cgb -- admit every block; the destination is folded into $8000-$9FF0 and VBK is sampled once */
static int hdma_admit_block(gbb_instance *m) {
    if (!model_is_cgb(m) || m->exec_mode != GBB_MODE_CGB) return 0;
    if (!m->hdma.pending_hblank) return 1;
    if (m->hdma.blocks_remaining == 0u) {
        m->hdma.pending_hblank = 0u; /* nothing left to move */
        return 1;
    }
    /* The destination wraps past $9FFF back to $8000 (UNKNOWN on hardware), and a
     * cursor that was never written starts inside VRAM too. */
    m->hdma.destination_cursor = (uint16_t)(0x8000u | (m->hdma.destination_cursor & 0x1FF0u));
    m->hdma.pending_hblank = 0u;
    m->hdma.active = 1u;
    m->hdma.byte_index = 0u;
    m->hdma.byte_phase = 0u;
    m->hdma.block_vram_bank = m->vram_bank;
    return 1;
}

/* MODEL: CGB_ONLY GATE-96 GUARD=model_is_cgb -- HDMA commits one byte every four master half-dots after OAM and before PPU */
static void hdma_advance_half_dot(gbb_instance *m) {
    if (!model_is_cgb(m) || m->exec_mode != GBB_MODE_CGB || !m->hdma.active) return;
    const int byte_limit = GBB_P13_MUT(47) && m->double_speed != 0u
        ? 2 : 4 + GBB_P13_DURATION_OFFSET;
    if ((int)++m->hdma.byte_phase < byte_limit) return; /* P13-05-M08 */
    m->hdma.byte_phase = 0u;
    const uint16_t source = (uint16_t)(m->hdma.source_cursor + m->hdma.byte_index);
    const unsigned destination = ((unsigned)(m->hdma.destination_cursor - 0x8000u) +
                                  m->hdma.byte_index) & (GBB_VRAM_BANK_SIZE - 1u);
    const uint8_t value = hdma_source_read(m, source);
    const unsigned write_bank = m->hdma.block_vram_bank ^ (GBB_P13_MUT(43) ? 1u : 0u); /* P13-05-M04 */
    if (!GBB_P13_MUT(41))
        m->vram[write_bank][destination] = value; /* P13-05-M02 */
    if (GBB_P13_MUT(42) && m->hdma.byte_index == 15u &&
        destination + 1u < GBB_VRAM_BANK_SIZE)
        m->vram[write_bank][destination + 1u] = value; /* P13-05-M03 */
    if (++m->hdma.byte_index != 16u) return;

    m->hdma.active = 0u;
    m->hdma.byte_index = 0u;
    if (m->hdma.blocks_remaining != 0u) --m->hdma.blocks_remaining;
    if (GBB_P13_MUT(45) && m->hdma.blocks_remaining != 0u)
        --m->hdma.blocks_remaining; /* P13-05-M06 */
    m->hdma.source_cursor = (uint16_t)(m->hdma.source_cursor + 16u);
    m->hdma.destination_cursor += 16u;
    if (m->hdma.blocks_remaining == 0u) {
        m->hdma.mode = 0u;
        m->hdma.pending_hblank = 0u;
        m->hdma.control_readback = 0xFFu;
    } else {
        m->hdma.control_readback = (uint8_t)((m->hdma.blocks_remaining - 1u) & 0x7Fu);
        if (m->hdma.mode == 2u) m->hdma.pending_hblank = 1u;
    }
    if (GBB_P13_MUT(51)) speed_switch_apply_realign(m); /* P13-05-M12 */
}

/* MODEL: CGB_ONLY GATE-97 GUARD=model_is_cgb -- FF51-55 maintain bounded cursor and transfer state */
static void hdma_register_write(gbb_instance *m, uint16_t address, uint8_t value) {
    if (!model_is_cgb(m) || m->exec_mode != GBB_MODE_CGB) return;
    switch (address) {
    case 0xFF51u:
        if (m->hdma.mode != 0u || m->hdma.active || m->hdma.pending_hblank) return;
        m->hdma.source_high = value;
        m->hdma.source_cursor = (uint16_t)(((uint16_t)value << 8) |
                                           (m->hdma.source_cursor & 0x00FFu));
        break;
    case 0xFF52u:
        if (m->hdma.mode != 0u || m->hdma.active || m->hdma.pending_hblank) return;
        m->hdma.source_low = (uint8_t)(value & 0xF0u);
        m->hdma.source_cursor = (uint16_t)((m->hdma.source_cursor & 0xFF00u) |
                                           m->hdma.source_low);
        break;
    case 0xFF53u:
        if (m->hdma.mode != 0u || m->hdma.active || m->hdma.pending_hblank) return;
        m->hdma.destination_high = (uint8_t)(value & 0x1Fu);
        m->hdma.destination_cursor = 0x8000u |
            ((uint16_t)m->hdma.destination_high << 8) |
            (m->hdma.destination_cursor & 0x00FFu);
        break;
    case 0xFF54u:
        if (m->hdma.mode != 0u || m->hdma.active || m->hdma.pending_hblank) return;
        m->hdma.destination_low = (uint8_t)(GBB_P13_MUT(44) ? value : (value & 0xF0u)); /* P13-05-M05 */
        m->hdma.destination_cursor = (m->hdma.destination_cursor & 0xFF00u) |
                                     m->hdma.destination_low;
        break;
    case 0xFF55u:
        if (m->hdma.mode == 2u || m->hdma.active) return;
        if (m->hdma.mode == 1u) {
            if ((value & 0x80u) == 0u) {
                const uint16_t retained_blocks = m->hdma.blocks_remaining;
                m->hdma.mode = 0u;
                m->hdma.pending_hblank = 0u;
                m->hdma.blocks_remaining = 0u;
                m->hdma.byte_index = 0u;
                m->hdma.byte_phase = 0u;
                m->hdma.control_readback = GBB_P13_MUT(46)
                    ? (uint8_t)(0x80u | ((retained_blocks - 1u) & 0x7Fu))
                    : (uint8_t)(0x80u | (value & 0x7Fu)); /* P13-05-M07 */
            } else {
                m->hdma.blocks_remaining = (uint16_t)((value & 0x7Fu) + 1u);
                m->hdma.control_readback = (uint8_t)(value & 0x7Fu);
            }
            break;
        }
        m->hdma.mode = (value & 0x80u) != 0u ? 1u : 2u;
        m->hdma.active = 0u;
        m->hdma.pending_hblank = m->hdma.mode == 2u ? 1u : 0u;
        m->hdma.blocks_remaining = (uint16_t)((value & 0x7Fu) + 1u);
        m->hdma.byte_index = 0u;
        m->hdma.byte_phase = 0u;
        m->hdma.control_readback = (uint8_t)(value & 0x7Fu);
        if (m->hdma.mode == 1u &&
            ((m->lcdc & 0x80u) == 0u ||
             (m->ly < GBB_FRAME_HEIGHT && m->ppu_mode == 0u)))
            m->hdma.pending_hblank = 1u;
        break;
    default: break;
    }
}

/* What a CPU access outside HRAM meets while an OAM DMA holds the bus. */
typedef enum {
    OAM_DMA_CLEAR,  /* the access goes ahead */
    OAM_DMA_SHARED, /* the DMA's own bus: a read sees the byte in flight, a write is lost */
    OAM_DMA_LOCKED  /* a read sees $FF, a write is lost */
} oam_dma_access;

/* The DMG profile locks everything. On the CGB profile, in either execution mode, the cartridge,
 * work RAM and VRAM are separate buses and only the bus the DMA reads conflicts (Phase 41 D-01,
 * D-02; hardware captures in AntonioND gbc-hw-tests). E0-FF source pages sit on the cartridge bus.
 * May move *address: during a cartridge-sourced DMA a work RAM access goes ahead but takes address
 * bit 12 from the source page. A lost write's effect on the OAM byte is not modelled (D-03). */
/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static oam_dma_access oam_dma_conflict(const gbb_instance *m, int cgb, uint16_t *address) {
    const uint16_t at = *address;
    const unsigned page = m->dma_page;
    if (!cgb) return OAM_DMA_LOCKED;
    if (at >= 0xFF00u) return OAM_DMA_CLEAR;  /* I/O, HRAM and IE */
    if (at >= 0xFE00u) return OAM_DMA_LOCKED; /* OAM and FEA0-FEFF */
    const int source_vram = page >= 0x80u && page <= 0x9Fu;
    const int source_wram = page >= 0xC0u && page <= 0xDFu;
    const int target_vram = at >= 0x8000u && at <= 0x9FFFu;
    const int target_wram = at >= 0xC000u; /* echo included */
    if (source_vram == target_vram && source_wram == target_wram) {
        /* The PPU's mode-3 VRAM lock still comes first. dma_index is at least 1 whenever the CPU is
         * blocked; the check keeps a state that says otherwise from indexing in front of oam[]. */
        if (m->dma_index == 0u || (target_vram && !cpu_vram_access_allowed(m)))
            return OAM_DMA_LOCKED;
        return OAM_DMA_SHARED;
    }
    if (target_wram && !source_vram) /* the source is the cartridge bus */
        *address = (uint16_t)(0xC000u | ((page & 0x10u) << 8) | (at & 0x0FFFu));
    return OAM_DMA_CLEAR;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static uint8_t read8(const gbb_instance *m, uint16_t address) {
    /* MODEL: CGB_ONLY GATE-16 GUARD=model_is_cgb expected-failure:cgb-dma-e0-source-cells -- a CGB read during OAM DMA conflicts only on the DMA's source bus (D-01) */
    if (m->dma_active && m->dma_cpu_blocked &&
        !cpu_hram_address(address) && address != 0xFF46u) {
        const oam_dma_access access = oam_dma_conflict(m, model_is_cgb(m), &address);
        if (access == OAM_DMA_SHARED) return m->oam[m->dma_index - 1u];
        if (access == OAM_DMA_LOCKED) return 0xFFu;
    }
    if (address == 0xFF00) return joypad_value(m);
    if (address == 0xFF04) return m->div;
    if (address == 0xFF05) return m->tima;
    if (address == 0xFF06) return m->tma;
    if (address == 0xFF07) return (uint8_t)(0xF8u | m->tac);
    if (address == 0xFF01) return m->serial_data;
    /* MODEL: UNKNOWN GATE-17 research:14 -- SC unused bits read differently on CGB (fast clock bit) */
    if (address == 0xFF02) return (uint8_t)(0x7Eu | m->serial_control);
    /* MODEL: BOTH GATE-18 basis=PANDOCS -- APU read masks and channel-status bits */
    if (address == 0xFF10) return (uint8_t)(0x80u | m->apu_pulse[0].sweep);
    if (address == 0xFF11) return (uint8_t)(0x3Fu | (m->apu_pulse[0].duty_length & 0xC0u));
    if (address == 0xFF12) return m->apu_pulse[0].envelope;
    if (address == 0xFF13) return 0xFFu;
    if (address == 0xFF14) return (uint8_t)(0xBFu | (m->apu_pulse[0].control & 0x40u));
    if (address == 0xFF16) return (uint8_t)(0x3Fu | (m->apu_pulse[1].duty_length & 0xC0u));
    if (address == 0xFF17) return m->apu_pulse[1].envelope;
    if (address == 0xFF18) return 0xFFu;
    if (address == 0xFF19) return (uint8_t)(0xBFu | (m->apu_pulse[1].control & 0x40u));
    if (address == 0xFF1A) return (uint8_t)(0x7Fu | (m->apu_wave.dac & 0x80u));
    if (address == 0xFF1B) return 0xFFu;
    if (address == 0xFF1C) return (uint8_t)(0x9Fu | (m->apu_wave.level & 0x60u));
    if (address == 0xFF1D) return 0xFFu;
    if (address == 0xFF1E) return (uint8_t)(0xBFu | (m->apu_wave.control & 0x40u));
    if (address == 0xFF20) return 0xFFu;
    if (address == 0xFF21) return m->apu_noise.envelope;
    if (address == 0xFF22) return m->apu_noise.polynomial;
    if (address == 0xFF23) return (uint8_t)(0xBFu | (m->apu_noise.control & 0x40u));
    /* MODEL: BOTH GATE-19 basis="CGB current-byte alias; DMG alias remains scoped software policy" -- active Wave RAM reads */
    if (address >= 0xFF30u && address <= 0xFF3Fu) {
        unsigned index = address - 0xFF30u;
        /* Active access aliases the current byte in this revision-scoped software model. */
        if (m->apu_wave.enabled) index = m->apu_wave.position >> 1;
        return m->apu_wave.ram[index];
    }
    if (address == 0xFF24) return m->apu_nr50;
    if (address == 0xFF25) return m->apu_nr51;
    if (address == 0xFF26)
        return (uint8_t)(0x70u | (m->apu_power ? 0x80u : 0u) |
                         (m->apu_pulse[0].enabled ? 1u : 0u) |
                         (m->apu_pulse[1].enabled ? 2u : 0u) |
                         (m->apu_wave.enabled ? 4u : 0u) |
                         (m->apu_noise.enabled ? 8u : 0u));
    if (address == 0xFF40) return m->lcdc;
    /* MODEL: UNKNOWN GATE-20 research:14 -- STAT mode and coincidence bits at LCD transitions; CGB transition timing is unresearched and deferred by D-09/D-12 */
    if (address == 0xFF41)
        return (uint8_t)(0x80u | (m->stat & 0x78u) |
                         (m->ly == m->lyc ? 0x04u : 0u) | m->ppu_mode);
    if (address == 0xFF42) return m->scy;
    if (address == 0xFF43) return m->scx;
    /* MODEL: BOTH GATE-00 basis="Pan Docs Rendering: line 153 is hatched because LY is reset to 0 shortly after that line begins even though VBlank runs to the end of the line; the guest-visible LY reads 0 for the rest of line 153. Gambatte getLyReg models the same reset and, in double speed, admits the reset for the whole line bar the first 8 cc of the increment. The reset is scoped to double speed so the DMG path (which has no double speed) is unchanged; the internal LY counter is untouched so VBlank mode and the line-0 boundary are unchanged." */
    if (address == 0xFF44) {
        if (m->double_speed && m->ly == 153u && m->ppu_dot >= 4u) return 0u;
        return m->ly;
    }
    if (address == 0xFF45) return m->lyc;
    if (address == 0xFF46) return m->dma_register;
    if (address == 0xFF47) return m->bgp;
    if (address == 0xFF48) return m->obp0;
    if (address == 0xFF49) return m->obp1;
    if (address == 0xFF4A) return m->wy;
    if (address == 0xFF4B) return m->wx;
    /* MODEL: CGB_ONLY GATE-72 GUARD=model_is_cgb -- FF4C-FF7F decode through io_visibility[]; the DMG profile falls through unchanged (D-09) */
    if (address >= 0xFF4Cu && address <= 0xFF7Fu && model_is_cgb(m)) return io_read_cgb(m, address);
    if (address == 0xFF0F) return (uint8_t)(0xE0u | m->interrupt_flags);
    /* MODEL: CGB_ONLY GATE-21 GUARD=model_is_cgb -- IE bits 5-7 are stored on the CGB profile (unused_hwio-C/-GS); DMG reads them as 1 (OQ2) */
    if (address == 0xFFFF) return model_is_cgb(m) ? m->ie : (uint8_t)(0xE0u | m->ie);
    if (address >= 0x8000 && address <= 0x9FFF)
        return cpu_vram_access_allowed(m) ? m->vram[m->vram_bank][address - 0x8000] : 0xFF;
    if (address >= 0xFE00 && address <= 0xFE9F)
        return cpu_oam_access_allowed(m) ? m->oam[address - 0xFE00] : 0xFF;
    /* MODEL: UNKNOWN GATE-40 research:14 -- FEA0-FEFF unusable range. Blocked OAM reads $FF. When
     * OAM is accessible, DMG reads $00 (Pan Docs: the range is not usable; $00 is a software choice
     * for the DMG, not a hardware measurement) and the CGB profile reads the high nibble of the low
     * address byte in both nibbles (Pan Docs CGB-E behaviour, TCAGBD; revision-scoped software choice). */
    if (address >= 0xFEA0u && address <= 0xFEFFu) {
        if (!cpu_oam_access_allowed(m)) return 0xFFu;
        if (!model_is_cgb(m)) return 0x00u;
        return (uint8_t)((address & 0xF0u) | ((address >> 4) & 0x0Fu));
    }
    if (address < 0x8000u || (address >= 0xA000u && address <= 0xBFFFu)) return cart_read(m, address);
    /* MODEL: BOTH GATE-23 basis=wram-echo-map -- work RAM and echo mapping; CGB WRAM banking is selected in wram_byte */
    if (address >= 0xC000 && address <= 0xFDFF) return *wram_byte(m, address);
    if (address >= 0xFF80 && address <= 0xFFFE) return m->hram[address - 0xFF80];
    /* Unused I/O on the DMG profile (FF03, FF08-FF0E, FF15, FF1F, FF27-FF2F, FF4C-FF7F and the
     * unwired addresses between): reads $FF and writes are ignored (Pan Docs memory map; the Mooneye
     * unused_hwio test records the $FF default). The CGB profile decodes these through io_read_cgb. */
    return 0xFF;
}

static void advance_devices_to(gbb_instance *m, uint64_t target);

/* MODEL: BOTH GATE-00 basis=model-neutral */
static uint8_t bus_read(gbb_instance *m, uint16_t address, uint64_t offset) {
    const uint64_t delta = offset >> m->double_speed;
    if (!state_time_fits(m->instruction_start_half_dots, delta)) {
        m->bus_unsupported = 1;
        m->bus_unsupported_address = address;
        return 0xFFu;
    }
    advance_devices_to(m, m->instruction_start_half_dots + (offset >> m->double_speed)); /* P12-M18 */ /* bus-read */
    uint8_t value = read8(m, address);
    observe_bus(m, 0, address, 1, value);
    return value;
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static unsigned timer_bit(uint8_t tac) {
    static const uint8_t bits[4] = {9, 3, 5, 7};
    return bits[tac & 3u];
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static int timer_input(const gbb_instance *m) {
    return (m->tac & 4u) != 0 && ((m->divider_counter >> timer_bit(m->tac)) & 1u) != 0;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void timer_increment(gbb_instance *m, uint64_t at) {
    if (m->timer_reload_pending) return;
    /* MODEL: UNKNOWN GATE-24 research:14 -- TIMA overflow and reload timing */
    if (m->tima == 0xFFu) {
        m->tima = 0;
        m->timer_reload_pending = 1;
        m->timer_reload_remaining = 4u; /* P12-M15 */
        observe_bus(m, 0, 0xFF05, 3, m->tima);
        diagnostic_add(m, GBB_DIAGNOSTIC_TIMER, at, 0xFF05, m->tima);
    } else {
        ++m->tima;
        diagnostic_add(m, GBB_DIAGNOSTIC_TIMER, at, 0xFF05, m->tima);
    }
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static void timer_set_signal(gbb_instance *m, int next, uint64_t at) {
    if (m->timer_signal && !next) timer_increment(m, at);
    m->timer_signal = next;
}

/* MODEL: BOTH GATE-00 basis=cpu-tick-countdown-converts-to-master-half-dots */
static uint32_t timer_reload_hd(const gbb_instance *m) {
    return (uint32_t)m->timer_reload_remaining << (1u - (m->double_speed & 1u));
}

static void apu_sequencer_clock(gbb_instance *m);

/* MODEL: BOTH GATE-00 basis="DIV reset edge semantics are shared by both CPU models" */
static void divider_reset(gbb_instance *m, int clock_apu_edge) {
    const uint16_t reset_tap = m->double_speed ? 0x2000u : 0x1000u; /* P12-M4 */
    const int apu_falling_edge = (m->divider_counter & reset_tap) != 0u;
    m->divider_counter = 0u;
    m->div = 0u;
    m->divider_phase = 0u;
    timer_set_signal(m, timer_input(m), m->time_half_dots);
    if (clock_apu_edge && apu_falling_edge) apu_sequencer_clock(m);
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void write8(gbb_instance *m, uint16_t address, uint8_t value) {
    /* MODEL: CGB_ONLY GATE-25 GUARD=model_is_cgb expected-failure:cgb-dma-write-conflict-oam -- a CGB write during OAM DMA is lost only on the DMA's source bus and OAM; the OAM byte in flight is not corrupted (D-03) */
    if (m->dma_active && m->dma_cpu_blocked &&
        !cpu_hram_address(address) && address != 0xFF46u &&
        oam_dma_conflict(m, model_is_cgb(m), &address) != OAM_DMA_CLEAR) return;
    /* MODEL: BOTH GATE-26 basis=cartridge-side -- mapper register writes are decided by the cartridge */
    if (address < 0x8000u) {
        switch (m->cart.kind) {
        case CART_MBC1:
            if (address < 0x2000u)
                m->cart.ram_enabled = (value & 0x0Fu) == 0x0Au;
            else if (address < 0x4000u)
                m->cart.rom_bank_lo = value & 0x1Fu;
            else if (address < 0x6000u)
                m->cart.rom_bank_hi = value & 0x03u;
            else
                m->cart.mbc1_mode = value & 0x01u;
            break;
        case CART_MBC2:
            /* Address bit 8 chooses the register; $4000-$7FFF is unmapped. */
            if (address < 0x4000u) {
                if ((address & 0x0100u) == 0u) {
                    m->cart.ram_enabled = (value & 0x0Fu) == 0x0Au;
                } else {
                    /* Translate zero before masking, as MBC1 does. */
                    size_t bank = value & 0x0Fu;
                    if (bank == 0u) bank = 1u;
                    m->cart.rom_bank_lo = (uint8_t)(bank & (m->rom_size / 0x4000u - 1u));
                }
            }
            break;
        case CART_MBC3:
            if (address < 0x2000u) {
                m->cart.ram_enabled = (value & 0x0Fu) == 0x0Au;
            } else if (address < 0x4000u) {
                /* Seven bits, zero becomes one, then wrap to the image. */
                size_t bank = value & 0x7Fu;
                if (bank == 0u) bank = 1u;
                m->cart.rom_bank_lo = (uint8_t)(bank & (m->rom_size / 0x4000u - 1u));
            } else if (address < 0x6000u) {
                /* This is a software-model decision, not hardware-qualified: values
                 * $04-$07 and $0D-$FF map nothing (SameBoy aliases with & 3, mGBA
                 * decodes the low nibble). Stored whole so the RTC plan can map
                 * $08-$0C. */
                m->cart.ram_bank = value;
            } else if (address < 0x8000u && m->cart.has_timer) {
                /* Latching on exactly $00 then $01 is a project decision (the
                 * common emulator behaviour), not a hardware-confirmed rule. */
                rtc_latch_write(&m->cart, m->time_half_dots, value);
            }
            break;
        case CART_MBC5:
            if (address < 0x2000u)
                m->cart.ram_enabled = (value & 0x0Fu) == 0x0Au;
            else if (address < 0x3000u)
                m->cart.rom_bank_lo = value;
            else if (address < 0x4000u)
                m->cart.rom_bank_hi = value & 0x01u;
            else if (address < 0x6000u) {
                /* Rumble carts give bit 3 to the motor line, leaving 3 RAM bank
                 * bits; the line is host-observable but never reaches the RAM index. */
                if (m->cart.has_rumble) {
                    const uint8_t line = (uint8_t)((value >> 3) & 1u);
                    m->cart.ram_bank = value & 0x07u;
                    if (line != m->cart.rumble_on) {
                        m->cart.rumble_on = line;
                        if (m->cart.rumble_changes != UINT64_MAX) ++m->cart.rumble_changes;
                    }
                } else {
                    m->cart.ram_bank = value & 0x0Fu;
                }
            }
            break;
        case CART_ROM_ONLY:
        default:
            break;
        }
    }
    else if (address >= 0x8000 && address <= 0x9FFF) {
        if (cpu_vram_access_allowed(m)) m->vram[m->vram_bank][address - 0x8000] = value;
    }
    else if (address >= 0xFE00 && address <= 0xFE9F) {
        if (cpu_oam_access_allowed(m)) m->oam[address - 0xFE00] = value;
    }
    else if (address >= 0xA000u && address <= 0xBFFFu) {
        switch (m->cart.kind) {
        case CART_MBC1:
            if (m->cart.ram_enabled && m->cartridge_ram != NULL &&
                m->cartridge_ram_size != 0u) {
                const size_t offset =
                    mbc1_ram_offset(&m->cart, m->cartridge_ram_size, address);
                const uint8_t previous = m->cartridge_ram[offset];
                if (previous != value) {
                    m->cartridge_ram[offset] = value;
                    if (m->cart.has_battery &&
                        m->battery_generation != UINT64_MAX)
                        ++m->battery_generation;
                }
            }
            break;
        case CART_MBC2:
            if (m->cart.ram_enabled && m->cartridge_ram != NULL &&
                m->cartridge_ram_size == MBC2_RAM_BYTES) {
                const size_t offset = address & 0x1FFu;
                const uint8_t canonical = (uint8_t)(0xF0u | (value & 0x0Fu));
                if (m->cartridge_ram[offset] != canonical) {
                    m->cartridge_ram[offset] = canonical;
                    if (m->cart.has_battery &&
                        m->battery_generation != UINT64_MAX)
                        ++m->battery_generation;
                }
            }
            break;
        case CART_MBC3:
            if (m->cart.ram_enabled && m->cart.has_timer &&
                m->cart.ram_bank >= 0x08u && m->cart.ram_bank <= 0x0Cu) {
                /* bus_write advanced the devices first, so time_half_dots is the
                 * write timestamp. */
                if (rtc_write_register(&m->cart, m->time_half_dots,
                                       (unsigned)m->cart.ram_bank - 0x08u, value) &&
                    m->cart.has_battery && m->battery_generation != UINT64_MAX)
                    ++m->battery_generation;
            } else if (m->cart.ram_enabled && m->cartridge_ram != NULL &&
                m->cartridge_ram_size != 0u && m->cart.ram_bank <= 0x03u) {
                const size_t banks = m->cartridge_ram_size / 0x2000u;
                const size_t offset = ((size_t)m->cart.ram_bank & (banks - 1u)) * 0x2000u +
                                      (size_t)(address & 0x1FFFu);
                if (m->cartridge_ram[offset] != value) {
                    m->cartridge_ram[offset] = value;
                    if (m->cart.has_battery &&
                        m->battery_generation != UINT64_MAX)
                        ++m->battery_generation;
                }
            }
            break;
        case CART_MBC5:
            if (m->cart.ram_enabled && m->cartridge_ram != NULL &&
                m->cartridge_ram_size != 0u) {
                const size_t banks = m->cartridge_ram_size / 0x2000u;
                const size_t offset = ((size_t)m->cart.ram_bank & (banks - 1u)) * 0x2000u +
                                      (size_t)(address & 0x1FFFu);
                if (m->cartridge_ram[offset] != value) {
                    m->cartridge_ram[offset] = value;
                    if (m->cart.has_battery &&
                        m->battery_generation != UINT64_MAX)
                        ++m->battery_generation;
                }
            }
            break;
        case CART_ROM_ONLY:
        default:
            break;
        }
    }
    /* MODEL: UNKNOWN GATE-27 research:14 -- JOYP write select and IF side effects */
    else if (address == 0xFF00) {
        uint8_t previous = (uint8_t)(joypad_value(m) & 0x0Fu);
        m->joypad_select = (uint8_t)(value & 0x30u);
        joypad_request_falling_edge(m, previous);
    }
    /* MODEL: UNKNOWN GATE-28 research:14 -- LCD on and off timing */
    else if (address == 0xFF40) {
        uint8_t old = m->lcdc;
        m->lcdc = value;
        if ((value & 0x80u) == 0) {
            if (m->hdma.mode == 1u && !m->hdma.active)
                m->hdma.pending_hblank = 0u;
            m->ppu_dot = 0;
            m->ppu_half_phase = 0;
            m->ly = 0;
            ppu_set_mode(m, 0);
            m->ppu_selected_object_count = 0;
            m->ppu_objects_stalled = 0; /* cleared with the selection; see ppu_begin_object_scan */
            m->ppu_window_line = 0;
            m->ppu_window_line_drawn = 0;
            m->ppu_window_y_triggered = 0u;
            m->ppu_transfer_complete = 0;
            m->ppu_mode3_stall = 0u;
            m->ppu_window_started = 0u;
            m->ppu_fifo_count = 0;
            m->ppu_fifo_head = 0u;
            m->ppu_fetch_stage = 0u;
            m->ppu_fetch_phase = 0u;
            m->ppu_fetch_enqueued = 0u;
            m->ppu_transfer_age = 0u;
            m->ppu_output_x = 0u;
            m->ppu_scroll_discard = 0u;
            m->ppu_fine_scroll = 0u;
            ppu_fetch_latches_clear(m);
            ppu_object_pipeline_clear(m);
            m->ppu_fetch_source_cursor = 0u;
            m->test_ppu_inject_armed = 0u;
            m->test_scx_write_armed = 0u;
            memset(m->frame_working, 0, sizeof(m->frame_working));
            /* MODEL: CGB_ONLY GATE-78 GUARD=model_is_cgb -- LCD off blanks the RGB working frame to white; the completed RGB frame is kept (D-02) */
            if (model_is_cgb(m)) {
                for (unsigned i = 0; i < GBB_FRAME_PIXELS; ++i) m->rgb_working[i] = 0x7FFFu;
            }
            ppu_update_stat_line(m);
        } else if ((old & 0x80u) == 0) {
            m->ppu_dot = 0;
            m->ppu_half_phase = 0;
            m->ly = 0;
            ppu_set_mode(m, 2);
            m->ppu_fifo_head = 0u;
            m->ppu_fifo_count = 0u;
            m->ppu_fetch_stage = 0u;
            m->ppu_fetch_phase = 0u;
            m->ppu_fetch_enqueued = 0u;
            m->ppu_transfer_age = 0u;
            m->ppu_output_x = 0u;
            m->ppu_scroll_discard = 0u;
            m->ppu_fine_scroll = 0u;
            ppu_fetch_latches_clear(m);
            m->ppu_fetch_source_cursor = 0u;
            m->test_ppu_inject_armed = 0u;
            m->test_scx_write_armed = 0u;
            m->ppu_selected_object_count = 0;
            m->ppu_window_line = 0;
            m->ppu_window_line_drawn = 0;
            m->ppu_window_y_triggered = 0u;
            m->ppu_mode3_stall = 0u;
            m->ppu_window_started = 0u;
            ppu_begin_object_scan(m);
        }
    }
    /* MODEL: UNKNOWN GATE-29 research:14 -- STAT write spurious interrupt quirk is DMG-specific */
    else if (address == 0xFF41) {
        m->stat = (uint8_t)(value & 0x78u);
        ppu_update_stat_line(m);
    }
    else if (address == 0xFF42) m->scy = value;
    else if (address == 0xFF43) m->scx = value;
    else if (address == 0xFF44) { /* LY is read-only in the guest interface. */ }
    else if (address == 0xFF45) {
        m->lyc = value;
        ppu_update_stat_line(m);
    }
    /* MODEL: BOTH GATE-30 basis="OAM DMA start requests and byte period are shared; its CPU-rate conversion is declared by GATE-90" -- FF46 start request */
    else if (address == 0xFF46) {
        m->dma_register = value;
        m->dma_pending_page = value;
        m->dma_start_pending = 1;
    }
    else if (address == 0xFF47) m->bgp = value;
    else if (address == 0xFF48) m->obp0 = value;
    else if (address == 0xFF49) m->obp1 = value;
    else if (address == 0xFF4A) m->wy = value;
    else if (address == 0xFF4B) m->wx = value;
    /* MODEL: BOTH GATE-31 basis="DIV reset and frame-sequencer edge use the same selected-speed tap on both models, D-11" -- DIV write */
    else if (address == 0xFF04) {
        divider_reset(m, 1);
    }
    else if (address == 0xFF05) {
        if (m->time_half_dots == m->timer_reloaded_at) { /* reload wins this sampled write */ }
        else { m->tima = value; m->timer_reload_pending = 0; }
    }
    else if (address == 0xFF06) {
        m->tma = value;
        if (m->time_half_dots == m->timer_reloaded_at) m->tima = value;
    }
    /* MODEL: UNKNOWN GATE-32 research:14 -- TAC write glitch timing */
    else if (address == 0xFF07) {
        m->tac = (uint8_t)(value & 7u);
        timer_set_signal(m, timer_input(m), m->time_half_dots);
    }
    /* MODEL: UNKNOWN GATE-33 research:14 -- serial data and control write behaviour; rewrite during a transfer applies, restart and cancel are a software choice with no hardware measurement */
    else if (address == 0xFF01) {
        /* A guest may rewrite SB mid-transfer; the byte is stored and the transfer goes on. */
        m->serial_data = value;
    }
    else if (address == 0xFF02) {
        /* Rewrite during a transfer is a software choice with no hardware measurement: bit 7 clear
         * cancels, bit 7 set restarts (internal clock counts again, external waits for a partner). */
        m->serial_control = (uint8_t)(value & 0x81u);
        m->serial_bits = 0;
        if (value & 0x80u) {
            m->serial_active = 1;
            m->serial_edge_remaining = (value & 1u) ? 512u : 0u;
        } else {
            m->serial_active = 0;
            m->serial_edge_remaining = 0;
        }
    }
    /* MODEL: UNKNOWN GATE-34 research:14 -- CGB-E NR52 transitions are guest-tested; DMG length retention is unexecuted and remains frozen */
    else if (address == 0xFF26) {
        if ((value & 0x80u) == 0u) { m->apu_power = 0u; apu_power_off(m); }
        else if (!m->apu_power) { m->apu_power = 1u; m->apu_sequencer_step = 0u; }
    }
    /* MODEL: BOTH GATE-35 basis="CGB current-byte alias; DMG alias remains scoped software policy" -- active Wave RAM writes */
    else if (address >= 0xFF30u && address <= 0xFF3Fu) {
        unsigned index = address - 0xFF30u;
        /* CPU-B revision variation in active wave-RAM access is not hardware-qualified. */
        if (m->apu_wave.enabled) index = m->apu_wave.position >> 1;
        m->apu_wave.ram[index] = value;
    }
    /* MODEL: BOTH GATE-36 basis="APU register writes are gated by NR52 power; Wave RAM is decoded separately" -- APU register writes */
    else if (m->apu_power && address == 0xFF10) {
        if (m->apu_pulse[0].sweep_negate_used &&
            (m->apu_pulse[0].sweep & 8u) != 0u && (value & 8u) == 0u)
            m->apu_pulse[0].enabled = 0;
        m->apu_pulse[0].sweep = (uint8_t)(value & 0x7Fu);
    }
    else if (m->apu_power && address == 0xFF11) {
        m->apu_pulse[0].duty_length = value;
        m->apu_pulse[0].length = (uint16_t)(64u - (value & 0x3Fu));
    }
    else if (m->apu_power && address == 0xFF12) {
        const uint8_t previous_envelope = m->apu_pulse[0].envelope;
        const int zombie = apu_envelope_zombie_write(
            m->apu_pulse[0].enabled, m->apu_pulse[0].envelope, value,
            &m->apu_pulse[0].volume, &m->apu_pulse[0].envelope_timer);
        m->apu_pulse[0].envelope = value;
        if ((value & 0xF8u) == 0u) m->apu_pulse[0].enabled = 0;
        else if (!zombie)
            apu_pulse_dac_on(&m->apu_pulse[0], (previous_envelope & 0xF8u) == 0u);
    }
    else if (m->apu_power && address == 0xFF13) m->apu_pulse[0].frequency_low = value;
    else if (m->apu_power && address == 0xFF14) {
        const uint8_t control = (uint8_t)(value & 0x47u);
        apu_length_enable_write(m, m->apu_pulse[0].control, control,
                                &m->apu_pulse[0].length, &m->apu_pulse[0].enabled);
        m->apu_pulse[0].control = control;
        if ((value & 0x80u) != 0u) apu_pulse_trigger(m, 0u);
    }
    else if (m->apu_power && address == 0xFF16) {
        m->apu_pulse[1].duty_length = value;
        m->apu_pulse[1].length = (uint16_t)(64u - (value & 0x3Fu));
    }
    else if (m->apu_power && address == 0xFF17) {
        const uint8_t previous_envelope = m->apu_pulse[1].envelope;
        const int zombie = apu_envelope_zombie_write(
            m->apu_pulse[1].enabled, m->apu_pulse[1].envelope, value,
            &m->apu_pulse[1].volume, &m->apu_pulse[1].envelope_timer);
        m->apu_pulse[1].envelope = value;
        if ((value & 0xF8u) == 0u) m->apu_pulse[1].enabled = 0;
        else if (!zombie)
            apu_pulse_dac_on(&m->apu_pulse[1], (previous_envelope & 0xF8u) == 0u);
    }
    else if (m->apu_power && address == 0xFF18) m->apu_pulse[1].frequency_low = value;
    else if (m->apu_power && address == 0xFF19) {
        const uint8_t control = (uint8_t)(value & 0x47u);
        apu_length_enable_write(m, m->apu_pulse[1].control, control,
                                &m->apu_pulse[1].length, &m->apu_pulse[1].enabled);
        m->apu_pulse[1].control = control;
        if ((value & 0x80u) != 0u) apu_pulse_trigger(m, 1u);
    }
    else if (m->apu_power && address == 0xFF1A) {
        const uint8_t previous_dac = m->apu_wave.dac;
        m->apu_wave.dac = (uint8_t)(value & 0x80u);
        if (m->apu_wave.dac == 0u) m->apu_wave.enabled = 0;
        else if (previous_dac == 0u && m->apu_wave.timer != 0u &&
                 ((m->apu_wave.control & 0x40u) == 0u || m->apu_wave.length != 0u))
            m->apu_wave.enabled = 1;
    }
    else if (m->apu_power && address == 0xFF1B) {
        m->apu_wave.length_reg = value;
        m->apu_wave.length = (uint16_t)(256u - value);
    }
    else if (m->apu_power && address == 0xFF1C) m->apu_wave.level = (uint8_t)(value & 0x60u);
    else if (m->apu_power && address == 0xFF1D) m->apu_wave.frequency_low = value;
    else if (m->apu_power && address == 0xFF1E) {
        const uint8_t control = (uint8_t)(value & 0x47u);
        apu_length_enable_write(m, m->apu_wave.control, control,
                                &m->apu_wave.length, &m->apu_wave.enabled);
        m->apu_wave.control = control;
        if ((value & 0x80u) != 0u) {
            uint16_t frequency = (uint16_t)(m->apu_wave.frequency_low |
                                            ((m->apu_wave.control & 7u) << 8));
            m->apu_wave.timer = (uint16_t)((2048u - frequency) * GBB_APU_WAVE_HALF_DOTS);
            m->apu_wave.position = 0u;
            apu_length_reload_on_trigger(m, &m->apu_wave.length, 256u,
                                         m->apu_wave.control);
            m->apu_wave.enabled = m->apu_power && m->apu_wave.dac != 0u;
        }
    }
    else if (m->apu_power && address == 0xFF20) {
        m->apu_noise.length_reg = (uint8_t)(value & 0x3Fu);
        m->apu_noise.length = (uint16_t)(64u - m->apu_noise.length_reg);
    }
    else if (m->apu_power && address == 0xFF21) {
        const uint8_t previous_envelope = m->apu_noise.envelope;
        const int zombie = apu_envelope_zombie_write(
            m->apu_noise.enabled, m->apu_noise.envelope, value,
            &m->apu_noise.volume, &m->apu_noise.envelope_timer);
        m->apu_noise.envelope = value;
        if ((value & 0xF8u) == 0u) m->apu_noise.enabled = 0;
        else if (!zombie)
            apu_noise_dac_on(&m->apu_noise, (previous_envelope & 0xF8u) == 0u);
    }
    else if (m->apu_power && address == 0xFF22) m->apu_noise.polynomial = value;
    else if (m->apu_power && address == 0xFF23) {
        const uint8_t control = (uint8_t)(value & 0x40u);
        apu_length_enable_write(m, m->apu_noise.control, control,
                                &m->apu_noise.length, &m->apu_noise.enabled);
        m->apu_noise.control = control;
        if ((value & 0x80u) != 0u) {
            m->apu_noise.timer = apu_noise_period(&m->apu_noise);
            m->apu_noise.lfsr = 0x7FFFu;
            m->apu_noise.volume = (uint8_t)(m->apu_noise.envelope >> 4);
            m->apu_noise.envelope_timer = (uint8_t)((m->apu_noise.envelope & 7u) == 0u
                ? 8u : m->apu_noise.envelope & 7u);
            apu_length_reload_on_trigger(m, &m->apu_noise.length, 64u,
                                         m->apu_noise.control);
            m->apu_noise.enabled = m->apu_power && (m->apu_noise.envelope & 0xF8u) != 0u;
        }
    }
    else if (m->apu_power && address == 0xFF24) m->apu_nr50 = value;
    else if (m->apu_power && address == 0xFF25) m->apu_nr51 = value;
    /* MODEL: CGB_ONLY GATE-73 GUARD=model_is_cgb -- FF4C-FF7F decode through io_visibility[]; a no-op on the DMG profile (C4) */
    else if (address >= 0xFF4Cu && address <= 0xFF7Fu) { if (model_is_cgb(m)) io_write_cgb(m, address, value); }
    else if (address == 0xFF0F) m->interrupt_flags = (uint8_t)(value & 0x1Fu);
    /* MODEL: CGB_ONLY GATE-37 GUARD=model_is_cgb -- IE bits 5-7 are stored on the CGB profile; DMG keeps IE & $1F (OQ2) */
    else if (address == 0xFFFF) m->ie = (uint8_t)(value & (model_is_cgb(m) ? 0xFFu : 0x1Fu));
    /* MODEL: BOTH GATE-38 basis=wram-echo-map -- work RAM and echo mapping; CGB WRAM banking is selected in wram_byte */
    else if (address >= 0xC000 && address <= 0xFDFF) *wram_byte_mut(m, address) = value;
    else if (address >= 0xFF80 && address <= 0xFFFE) m->hram[address - 0xFF80] = value;
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static void bus_write(gbb_instance *m, uint16_t address, uint8_t value, uint64_t offset) {
    const uint64_t delta = offset >> m->double_speed;
    if (!state_time_fits(m->instruction_start_half_dots, delta)) {
        m->bus_unsupported = 1;
        m->bus_unsupported_address = address;
        return;
    }
    uint64_t timestamp = m->instruction_start_half_dots + (offset >> m->double_speed); /* P12-M18 */ /* bus-write */
    /* TMA feeds the reload when the write shares its exact reload timestamp. */
    if (address == 0xFF06 && m->timer_reload_pending && timestamp >= m->time_half_dots &&
        timestamp - m->time_half_dots == timer_reload_hd(m))
        m->tma = value;
    advance_devices_to(m, timestamp);
    observe_bus(m, 0, address, 2, value);
    write8(m, address, value);
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static int read_supported_map(const gbb_instance *m, uint16_t address) {
    /* MODEL: CGB_ONLY GATE-39 GUARD=model_is_cgb -- on the CGB profile FF00-FF7F readability comes from io_visibility[]; the DMG chain below is unchanged */
    if (m != NULL && model_is_cgb(m) && address >= 0xFF00u && address <= 0xFF7Fu)
        return io_cgb_cell(m, address)->kind != IO_DEFERRED_RW;
    /* Nothing is refused any more (Phase 31): every address reads a named value in read8. The map
     * stays so a future deferred register can still fail closed before it changes state. */
    return 1;
}

/* The pre-flight check also records the refused address for the test seam; it changes nothing the
 * guest can observe. */
/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static int read_supported(gbb_instance *m, uint16_t address) {
    const int ok = read_supported_map(m, address);
    if (!ok && m != NULL) m->bus_unsupported_address = address;
    return ok;
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static uint16_t hl(const gbb_instance *m) { return (uint16_t)(((uint16_t)m->h << 8) | m->l); }
static unsigned pending_interrupt(const gbb_instance *m);

/* MODEL: BOTH GATE-00 basis=model-neutral */
static void shift_external_serial(gbb_instance *m, uint8_t bit) {
    if (!m->serial_active || (m->serial_control & 1u) != 0) return;
    m->serial_data = (uint8_t)((m->serial_data << 1) | bit);
    if (++m->serial_bits == 8u) {
        m->serial_active = 0;
        m->serial_control &= 1u;
        m->interrupt_flags |= 0x08u;
    }
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static int input_event_valid(const gbb_input_event *event) {
    if (event == NULL) return 0;
    return !((event->kind == GBB_INPUT_STOP_WAKE && event->value != 1u) ||
             (event->kind == GBB_INPUT_SERIAL_EDGE && event->value > 1u) ||
             ((event->kind == GBB_INPUT_BUTTON_PRESS || event->kind == GBB_INPUT_BUTTON_RELEASE) &&
              event->value > GBB_BUTTON_START) ||
             (event->kind != GBB_INPUT_STOP_WAKE && event->kind != GBB_INPUT_SERIAL_EDGE &&
              event->kind != GBB_INPUT_BUTTON_PRESS && event->kind != GBB_INPUT_BUTTON_RELEASE));
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void apply_input_event(gbb_instance *m, const gbb_input_event *event) {
    /* MODEL: UNKNOWN GATE-41 research:14 -- STOP wake conditions */
    if (event->kind == GBB_INPUT_STOP_WAKE) {
        if (m->stopped && event->value == 1u) m->stopped = 0;
    } else if (event->kind == GBB_INPUT_SERIAL_EDGE) {
        shift_external_serial(m, event->value);
    } else if (event->kind == GBB_INPUT_BUTTON_PRESS) {
        uint8_t previous = (uint8_t)(joypad_value(m) & 0x0Fu);
        m->joypad_buttons |= (uint8_t)(1u << event->value);
        joypad_request_falling_edge(m, previous);
    } else if (event->kind == GBB_INPUT_BUTTON_RELEASE) {
        uint8_t previous = (uint8_t)(joypad_value(m) & 0x0Fu);
        m->joypad_buttons &= (uint8_t)~(1u << event->value);
        joypad_request_falling_edge(m, previous);
    }
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void apply_queued_input_events_now(gbb_instance *m, size_t *private_applied) {
    while (m->input_event_count != 0 &&
           m->input_events[0].at_half_dots == m->time_half_dots) {
        const gbb_input_event event = m->input_events[0];
        --m->input_event_count;
        if (m->input_event_count != 0)
            memmove(m->input_events, m->input_events + 1,
                    m->input_event_count * sizeof(m->input_events[0]));
        apply_input_event(m, &event);
        if (private_applied != NULL) ++*private_applied;
    }
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void apply_input_events_now(gbb_instance *m) {
    if (m->accept_input_span == NULL) {
        apply_queued_input_events_now(m, NULL);
        return;
    }

    size_t *cursor = m->accept_input_span->cursor;
    apply_queued_input_events_now(m, cursor);
    while (*cursor < m->accept_input_span->count &&
           m->accept_input_span->events[*cursor].at_half_dots == m->time_half_dots) {
        size_t batch_count = 0;
        while (batch_count < GBB_INPUT_EVENT_CAPACITY &&
               *cursor + batch_count < m->accept_input_span->count &&
               m->accept_input_span->events[*cursor + batch_count].at_half_dots == m->time_half_dots) {
            m->input_events[batch_count] = m->accept_input_span->events[*cursor + batch_count];
            ++batch_count;
        }
        m->input_event_count = batch_count;
        size_t applied = 0;
        apply_queued_input_events_now(m, &applied);
        *cursor += applied;
    }
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static uint16_t instruction_address(const gbb_instance *m, uint16_t pc, unsigned offset) {
    /* MODEL: BOTH GATE-42 basis="no SM83 opcode difference" -- HALT bug PC repeat is an SM83 trait */
    if (m->halt_bug && offset != 0) --offset;
    return (uint16_t)(pc + offset);
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static uint8_t instruction_byte(const gbb_instance *m, uint16_t pc, unsigned offset) {
    return read8(m, instruction_address(m, pc, offset));
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static uint8_t ppu_tile_color(const gbb_instance *m, uint8_t tile,
                              unsigned row, unsigned column, int object) {
    int tile_base;
    if (object || (m->lcdc & 0x10u) != 0) {
        tile_base = (int)tile * 16;
    } else {
        tile_base = 0x1000 + (int)(int8_t)tile * 16;
    }
    if (tile_base < 0 || tile_base + 15 >= 0x1800 || row >= 8u || column >= 8u)
        return 0;
    unsigned address = (unsigned)tile_base + row * 2u;
    uint8_t bit = (uint8_t)(7u - column);
    uint8_t low = m->vram[0][address];
    uint8_t high = m->vram[0][address + 1u];
    return (uint8_t)(((low >> bit) & 1u) | (((high >> bit) & 1u) << 1));
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static int ppu_window_visible_at(const gbb_instance *m, unsigned x) {
    if ((m->lcdc & 0x21u) != 0x21u || m->ly < m->wy || m->wx > 166u)
        return 0;
    int left = (int)m->wx - 7;
    return (int)x >= left;
}

/* MODEL: BOTH GATE-43 basis="DMG semantics: LCDC bit 0 gates BG and window; runs for the DMG profile and compat mode, CGB mode uses ppu_cgb_background" */
static uint8_t ppu_background_color(const gbb_instance *m, unsigned x) {
    int window = (m->lcdc & 0x01u) != 0 && ppu_window_visible_at(m, x);
    unsigned source_x;
    unsigned source_y;
    uint16_t map_base;
    if (window) {
        source_x = (unsigned)((int)x - ((int)m->wx - 7));
        source_y = m->ppu_window_line;
        map_base = (m->lcdc & 0x40u) != 0 ? 0x1C00u : 0x1800u;
    } else {
        source_x = (uint8_t)(x + m->scx);
        source_y = (uint8_t)(m->ly + m->scy);
        map_base = (m->lcdc & 0x08u) != 0 ? 0x1C00u : 0x1800u;
    }
    uint16_t map_index = (uint16_t)(((source_y >> 3) * 32u) + ((source_x & 0xFFu) >> 3));
    uint16_t map_address = (uint16_t)(map_base + map_index);
    if (map_address >= GBB_VRAM_BANK_SIZE) return 0;
    uint8_t tile = m->vram[0][map_address];
    return ppu_tile_color(m, tile, source_y & 7u, source_x & 7u, 0);
}

/* ppu_objects_stalled marks which selected objects have already stalled this line's
 * mode 3, indexed by selection slot, so it is only meaningful together with the
 * selection made by this scan. Clear it whenever the selection is cleared. Nothing
 * reads it before ppu_begin_transfer, which also clears it at dot 80, so clearing it
 * here changes no rendering or timing. It only stops slot bits from the previous
 * line outliving their selection through mode 2 (or through LCD off), which made a
 * live machine fail the stalled-bits-within-selected-count state invariant. */
/* MODEL: BOTH GATE-00 basis="shared cleanup resets transient object-fetch bookkeeping without rendering or timing effects" */
static void ppu_object_fetch_clear(gbb_instance *m) {
    m->ppu_object_fetch_stage = PPU_OBJECT_STAGE_IDLE;
    m->ppu_dmg_fetch_owner = PPU_DMG_OWNER_BACKGROUND;
    m->ppu_dmg_object_wait = 0u;
    m->ppu_dmg_object_progress = 0u;
    m->ppu_object_fetch_slot = 0u;
    m->ppu_object_fetch_row = 0u;
    m->ppu_object_fetch_tile = 0u;
    m->ppu_object_fetch_low_address = 0u;
    m->ppu_object_fetch_low_data = 0u;
    m->ppu_object_fetch_high_address = 0u;
    m->ppu_object_fetch_high_data = 0u;
}

/* MODEL: BOTH GATE-00 basis="shared PPU reset clears transient object storage before the caller selects its model path" */
static void ppu_object_pipeline_clear(gbb_instance *m) {
    ppu_object_fetch_clear(m);
    memset(m->ppu_object_pending_raw, 0, sizeof(m->ppu_object_pending_raw));
    memset(m->ppu_object_pending_attributes, 0,
           sizeof(m->ppu_object_pending_attributes));
    memset(m->ppu_object_pending_index, 0, sizeof(m->ppu_object_pending_index));
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static void ppu_begin_object_scan(gbb_instance *m) {
    m->ppu_selected_object_count = 0;
    m->ppu_objects_stalled = 0;
    m->ppu_scan_index = 0;
    ppu_object_pipeline_clear(m);
    /* Capture the first visible line on which LY has reached WY. Preserve this
     * condition for the rest of the frame so a later WY write cannot recreate
     * or erase an already-observed window event after state restore. */
    if (model_is_dmg(m) && m->ly < GBB_FRAME_HEIGHT && m->ly >= m->wy)
        m->ppu_window_y_triggered = 1u;
}

/* Sample one OAM entry every two modeled mode-2 dots. If DMA overlaps that
 * read, this software model treats the candidate as off-screen for the line.
 * The scan-dot placement remains policy, not measured CPU-B timing. */
/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void ppu_scan_object(gbb_instance *m, unsigned index) {
    if (index >= 40u) return;
    m->ppu_scan_index = (uint8_t)(index + 1u);
    /* Private observer access 9 marks the per-entry mode-2 sample; value 0
     * means DMA suppressed the candidate, value 1 means OAM was sampled. */
    if (m->ly == 0u)
        observe_ppu(m, (uint16_t)(0xFE00u + index), 9,
                    (uint8_t)(m->dma_active ? 0u : 1u));
    /* MODEL: UNKNOWN GATE-44 research:14 -- OAM scan against a DMA in flight; the CGB scan timing question is deferred by D-09/D-12 */
    if (m->dma_active || m->ppu_selected_object_count >= GBB_LINE_OBJECT_LIMIT)
        return;
    unsigned height = (m->lcdc & 0x04u) != 0 ? 16u : 8u;
    unsigned offset = index * 4u;
    uint8_t y = m->oam[offset];
    int top = (int)y - 16;
    if ((int)m->ly < top || (int)m->ly >= top + (int)height) return;
    uint8_t slot = m->ppu_selected_object_count++;
    m->ppu_selected_objects[slot] = (uint8_t)index;
    m->ppu_selected_y[slot] = y;
    m->ppu_selected_x[slot] = m->oam[offset + 1u];
    m->ppu_selected_tile[slot] = m->oam[offset + 2u];
    m->ppu_selected_attributes[slot] = m->oam[offset + 3u];
}

/* MODEL: BOTH GATE-45 basis="DMG semantics: object priority by X then OAM index; runs for the DMG profile and compat mode, CGB mode uses ppu_cgb_object" */
static int ppu_object_color(const gbb_instance *m, unsigned x, uint8_t *color,
                            uint8_t *attributes) {
    if ((m->lcdc & 0x02u) == 0) return 0;
    int found = 0;
    int best_left = 0;
    unsigned best_index = 0;
    uint8_t best_color = 0;
    uint8_t best_attributes = 0;
    unsigned height = (m->lcdc & 0x04u) != 0 ? 16u : 8u;
    for (unsigned selected = 0; selected < m->ppu_selected_object_count; ++selected) {
        unsigned index = m->ppu_selected_objects[selected];
        int left = (int)m->ppu_selected_x[selected] - 8;
        int local_x = (int)x - left;
        if (local_x < 0 || local_x >= 8) continue;
        int row = (int)m->ly - ((int)m->ppu_selected_y[selected] - 16);
        if (row < 0 || row >= (int)height) continue;
        uint8_t attributes = m->ppu_selected_attributes[selected];
        if ((attributes & 0x40u) != 0) row = (int)height - 1 - row;
        unsigned tile = m->ppu_selected_tile[selected];
        if (height == 16u) {
            tile &= ~1u;
            tile += (unsigned)row >> 3;
        }
        unsigned source_x = (attributes & 0x20u) != 0
            ? 7u - (unsigned)local_x : (unsigned)local_x;
        uint8_t candidate = ppu_tile_color(m, (uint8_t)tile,
                                           (unsigned)row & 7u, source_x, 1);
        if (candidate == 0) continue; /* OBJ color 0 is transparent before palette lookup. */
        if (!found || left < best_left || (left == best_left && index < best_index)) {
            found = 1;
            best_left = left;
            best_index = index;
            best_color = candidate;
            best_attributes = attributes;
        }
    }
    if (!found) return 0;
    *color = best_color;
    *attributes = best_attributes;
    return 1;
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static uint8_t ppu_palette_shade(uint8_t palette, uint8_t color) {
    return (uint8_t)((palette >> (color * 2u)) & 3u);
}

/* MODEL: BOTH GATE-46 basis="DMG semantics: DMG palette shade composition; runs for the DMG profile and compat mode, CGB mode uses ppu_pixel_cgb" */
static uint8_t ppu_pixel_shade(gbb_instance *m, unsigned x, uint8_t fetched_background) {
    uint8_t background = (m->lcdc & 0x01u) != 0 ? (uint8_t)(fetched_background & 3u) : 0u;
    if ((m->lcdc & 0x01u) != 0 && m->ppu_window_started != 0u)
        m->ppu_window_line_drawn = 1u;
    const uint8_t object = m->ppu_object_pending_raw[x];
    const uint8_t attributes = m->ppu_object_pending_attributes[x];
    if ((m->lcdc & 0x02u) != 0u && object != 0u &&
        ((attributes & 0x80u) == 0 || background == 0)) {
        uint8_t palette = (attributes & 0x10u) != 0 ? m->obp1 : m->obp0;
        return ppu_palette_shade(palette, object);
    }
    return ppu_palette_shade(m->bgp, background);
}

/* Compat palette default (D-18). One rule: a brightness ramp Y = 31, 21, 11, 1 per shade with
 * R = Y, G = Y - (Y >> 3), B = Y - (Y >> 2), packed as RGB555 (bit 15 clear). The same ramp seeds
 * BG, OBJ0 and OBJ1. These values were authored here without reference to any third-party,
 * boot-ROM or title-hash table (G4); the look is an owner veto item. */
static const uint16_t compat_default_rgb555[3][4] = {
    {0x639Fu, 0x4275u, 0x254Bu, 0x0421u},
    {0x639Fu, 0x4275u, 0x254Bu, 0x0421u},
    {0x639Fu, 0x4275u, 0x254Bu, 0x0421u},
};

/* MODEL: BOTH GATE-00 basis="compat palette lookup; indices are masked so guest bytes cannot leave the table (T-11-34)" */
static uint16_t ppu_compat_resolve(const gbb_instance *m, unsigned set, uint8_t shade) {
    return m->compat_rgb555[set % 3u][shade & 3u];
}

/* MODEL: BOTH GATE-00 basis="compat mode pixel: DMG composition resolved through the compat palette (D-39); never reads vram[1]" */
static uint16_t ppu_pixel_compat(gbb_instance *m, unsigned x) {
    uint8_t background = (m->lcdc & 0x01u) != 0 ? ppu_background_color(m, x) : 0;
    if ((m->lcdc & 0x01u) != 0 && ppu_window_visible_at(m, x))
        m->ppu_window_line_drawn = 1;
    uint8_t object = 0, attributes = 0;
    if (ppu_object_color(m, x, &object, &attributes) &&
        ((attributes & 0x80u) == 0 || background == 0)) {
        const uint8_t palette = (attributes & 0x10u) != 0 ? m->obp1 : m->obp0;
        return ppu_compat_resolve(m, 1u + ((attributes >> 4) & 1u), ppu_palette_shade(palette, object));
    }
    return ppu_compat_resolve(m, 0u, ppu_palette_shade(m->bgp, background));
}

/* ---- CGB-mode colour path (Phase 11, D-01 to D-09) -------------------------------------------------
 * Siblings of the DMG functions above, selected by the single per-dot branch in ppu_transfer_dot.
 * They read only PPU state (VRAM, OAM, CRAM, registers), never the CPU-visible VBK bank. */

/* MODEL: BOTH GATE-00 basis="bank-explicit VRAM read; the renderer never uses vram_bank (D-05, D-36)" */
static uint8_t ppu_vram_read(const gbb_instance *m, unsigned bank, uint16_t address) {
    return address < GBB_VRAM_BANK_SIZE ? m->vram[bank & 1u][address] : 0u;
}

/* One RGB555 colour from a CRAM side. Bit 15 of the stored word is not part of the colour (RESEARCH
 * Correction 10), so a guest word of $FFFF resolves to $7FFF. */
/* MODEL: BOTH GATE-00 basis="pure palette RAM lookup" */
static uint16_t cram_colour(const uint8_t cram[64], unsigned palette, unsigned index) {
    unsigned at = (palette & 7u) * 8u + (index & 3u) * 2u;
    return (uint16_t)((cram[at] | (cram[at + 1u] << 8)) & 0x7FFFu);
}

/* MODEL: BOTH GATE-00 basis="same tile addressing as ppu_tile_color, with an explicit VRAM bank" */
static uint8_t ppu_cgb_tile_color(const gbb_instance *m, uint8_t tile, unsigned bank,
                                  unsigned row, unsigned column, int object) {
    int tile_base;
    if (object || (m->lcdc & 0x10u) != 0) {
        tile_base = (int)tile * 16;
    } else {
        tile_base = 0x1000 + (int)(int8_t)tile * 16;
    }
    if (tile_base < 0 || tile_base + 15 >= 0x1800 || row >= 8u || column >= 8u)
        return 0;
    unsigned address = (unsigned)tile_base + row * 2u;
    uint8_t bit = (uint8_t)(7u - column);
    uint8_t low = ppu_vram_read(m, bank, (uint16_t)address);
    uint8_t high = ppu_vram_read(m, bank, (uint16_t)(address + 1u));
    return (uint8_t)(((low >> bit) & 1u) | (((high >> bit) & 1u) << 1));
}

/* MODEL: BOTH GATE-00 basis="CGB mode gates the window on LCDC bit 5 alone; LCDC bit 0 is priority only (D-06)" */
static int ppu_cgb_window_visible_at(const gbb_instance *m, unsigned x) {
    if ((m->lcdc & 0x20u) == 0 || m->ly < m->wy || m->wx > 166u)
        return 0;
    int left = (int)m->wx - 7;
    return (int)x >= left;
}

/* Background or window colour index and its map attribute. The tile index comes from bank 0 and the
 * attribute from bank 1 at the same map address (D-05). Attribute bit 4 is ignored. */
/* MODEL: BOTH GATE-00 basis="CGB mode BG and window fetch with attributes (D-05, D-09)" */
static uint8_t ppu_cgb_background(const gbb_instance *m, unsigned x, uint8_t *attr) {
    int window = ppu_cgb_window_visible_at(m, x);
    unsigned source_x;
    unsigned source_y;
    uint16_t map_base;
    *attr = 0;
    if (window) {
        source_x = (unsigned)((int)x - ((int)m->wx - 7));
        source_y = m->ppu_window_line;
        map_base = (m->lcdc & 0x40u) != 0 ? 0x1C00u : 0x1800u;
    } else {
        source_x = (uint8_t)(x + m->scx);
        source_y = (uint8_t)(m->ly + m->scy);
        map_base = (m->lcdc & 0x08u) != 0 ? 0x1C00u : 0x1800u;
    }
    uint16_t map_index = (uint16_t)(((source_y >> 3) * 32u) + ((source_x & 0xFFu) >> 3));
    uint16_t map_address = (uint16_t)(map_base + map_index);
    if (map_address >= GBB_VRAM_BANK_SIZE) return 0;
    uint8_t tile = ppu_vram_read(m, 0u, map_address);
    uint8_t attributes = ppu_vram_read(m, 1u, map_address);
    unsigned row = source_y & 7u;
    unsigned column = source_x & 7u;
    if ((attributes & 0x40u) != 0) row = 7u - row;
    if ((attributes & 0x20u) != 0) column = 7u - column;
    *attr = attributes;
    return ppu_cgb_tile_color(m, tile, (attributes >> 3) & 1u, row, column, 0);
}

/* First opaque object in ascending OAM index (ppu_scan_object stores them in that order); no X
 * comparison in CGB mode (D-08). OPRI is never read here. */
/* MODEL: BOTH GATE-00 basis="CGB mode object fetch: OAM bit 3 bank, OAM-index order (D-05, D-08)" */
static int ppu_cgb_object(const gbb_instance *m, unsigned x, uint8_t *color, uint8_t *attributes) {
    if ((m->lcdc & 0x02u) == 0) return 0;
    unsigned height = (m->lcdc & 0x04u) != 0 ? 16u : 8u;
    for (unsigned selected = 0; selected < m->ppu_selected_object_count; ++selected) {
        int left = (int)m->ppu_selected_x[selected] - 8;
        int local_x = (int)x - left;
        if (local_x < 0 || local_x >= 8) continue;
        int row = (int)m->ly - ((int)m->ppu_selected_y[selected] - 16);
        if (row < 0 || row >= (int)height) continue;
        uint8_t attrs = m->ppu_selected_attributes[selected];
        if ((attrs & 0x40u) != 0) row = (int)height - 1 - row;
        unsigned tile = m->ppu_selected_tile[selected];
        if (height == 16u) {
            tile &= ~1u;
            tile += (unsigned)row >> 3;
        }
        unsigned source_x = (attrs & 0x20u) != 0 ? 7u - (unsigned)local_x : (unsigned)local_x;
        uint8_t candidate = ppu_cgb_tile_color(m, (uint8_t)tile, (attrs >> 3) & 1u,
                                               (unsigned)row & 7u, source_x, 1);
        if (candidate == 0) continue; /* OBJ colour 0 is transparent before palette lookup. */
        *color = candidate;
        *attributes = attrs;
        return 1;
    }
    return 0;
}

typedef enum { CGB_LAYER_BG, CGB_LAYER_OBJ } cgb_layer;

/* D-07 priority: an opaque object wins unless LCDC.0 = 1, BG colour index is 1-3 and either the
 * OAM priority bit or the BG attribute priority bit is set. */
/* MODEL: BOTH GATE-00 basis="pure CGB mode priority composer (D-07)" */
static cgb_layer ppu_compose_cgb(uint8_t lcdc, uint8_t bg_index, uint8_t bg_attr,
                                 int obj_opaque, uint8_t obj_attr) {
    if (!obj_opaque) return CGB_LAYER_BG;
    if (bg_index == 0u) return CGB_LAYER_OBJ;
    if ((lcdc & 0x01u) == 0) return CGB_LAYER_OBJ;
    if (((obj_attr | bg_attr) & 0x80u) == 0) return CGB_LAYER_OBJ;
    return CGB_LAYER_BG;
}

/* MODEL: BOTH GATE-00 basis="CGB mode pixel: palette RAM resolved per dot (D-01)" */
static uint16_t ppu_pixel_cgb(gbb_instance *m, unsigned x) {
    uint8_t bg_attr = 0;
    uint8_t bg_index = ppu_cgb_background(m, x, &bg_attr);
    if (ppu_cgb_window_visible_at(m, x)) m->ppu_window_line_drawn = 1;
    uint8_t object = 0, object_attr = 0;
    int opaque = ppu_cgb_object(m, x, &object, &object_attr);
    if (ppu_compose_cgb(m->lcdc, bg_index, bg_attr, opaque, object_attr) == CGB_LAYER_OBJ)
        return cram_colour(m->obj_cram, object_attr & 7u, object);
    return cram_colour(m->bg_cram, bg_attr & 7u, bg_index);
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static void ppu_begin_transfer(gbb_instance *m) {
    m->ppu_fifo_head = 0;
    m->ppu_fifo_count = 0;
    m->ppu_fetch_stage = 0;
    m->ppu_fetch_phase = 0;
    m->ppu_fetch_enqueued = 0;
    m->ppu_transfer_age = 0;
    m->ppu_output_x = 0;
    m->ppu_fine_scroll = (uint8_t)(m->scx & 7u);
    m->ppu_scroll_discard = model_is_dmg(m) ? 0u : m->ppu_fine_scroll;
    ppu_fetch_latches_clear(m);
    m->ppu_fetch_source_cursor = 0u;
    m->ppu_mode3_stall = 0;
    m->ppu_window_started = 0;
    m->ppu_transfer_complete = 0;
    m->ppu_objects_stalled = 0;
    m->ppu_object_tiles_fetched = 0;
    ppu_object_pipeline_clear(m);
}

/* MODEL: BOTH GATE-00 basis="pure tile-plane address arithmetic is called only by the DMG fetch implementation" */
static uint16_t ppu_dmg_plane_address(uint8_t tile, uint8_t row, uint8_t lcdc) {
    int32_t address;
    if ((lcdc & 0x10u) != 0u) {
        address = 0x8000 + (int32_t)tile * 16;
    } else {
        address = 0x9000 + (int32_t)(int8_t)tile * 16;
    }
    address += (int32_t)(row & 7u) * 2;
    return (uint16_t)address;
}

/* MODEL: BOTH GATE-00 basis="diagnostic observer records a DMG fetch boundary without changing guest execution" */
static void ppu_fetch_observe(gbb_instance *m, uint8_t access,
                              uint16_t address, uint8_t value) {
    if (m->ly == 0u)
        observe_ppu(m, address, access, value);
}

/* MODEL: BOTH GATE-00 basis="test-only VRAM interposition consumes an armed replacement after the named DMG read" */
static void ppu_fetch_inject_after_read(gbb_instance *m, uint8_t access,
                                        uint16_t address) {
    if (m->test_ppu_inject_armed != 0u &&
        m->test_ppu_inject_access == access &&
        m->test_ppu_inject_address == address &&
        address >= 0x8000u && address <= 0x9FFFu) {
        m->vram[0][address - 0x8000u] = m->test_ppu_inject_value;
        m->test_ppu_inject_armed = 0u;
    }
}

/* MODEL: BOTH GATE-00 basis="DMG fetch helper is selected by model_is_dmg in ppu_fetcher_step; CGB timing remains GATE-47" */
static void ppu_fetcher_step_dmg(gbb_instance *m) {
    if (m->ppu_fetch_enqueued >= GBB_FRAME_WIDTH) return;
    m->ppu_fetch_phase = 0u;
    switch (m->ppu_fetch_stage) {
    case PPU_FETCH_STAGE_MAP_ADDRESS: {
        const uint8_t source = m->ppu_window_started != 0u ? 1u : 0u;
        const uint8_t map_y = source != 0u ? m->ppu_window_line
            : (uint8_t)(m->ly + m->scy);
        const unsigned coarse_x = source != 0u ? 0u : (unsigned)(m->scx >> 3);
        const unsigned map_column = (coarse_x + m->ppu_fetch_source_cursor) & 31u;
        const uint16_t map_base = source != 0u
            ? ((m->lcdc & 0x40u) != 0u ? 0x9C00u : 0x9800u)
            : ((m->lcdc & 0x08u) != 0u ? 0x9C00u : 0x9800u);
        m->ppu_fetch_source = source;
        m->ppu_fetch_map_row = map_y;
        m->ppu_fetch_map_address = (uint16_t)(map_base +
            (((unsigned)(map_y >> 3) & 31u) * 32u) + map_column);
        ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_MAP_ADDRESS,
                          m->ppu_fetch_map_address, map_y);
        m->ppu_fetch_stage = PPU_FETCH_STAGE_MAP_DATA;
        break;
    }
    case PPU_FETCH_STAGE_MAP_DATA: {
        const uint8_t tile = m->vram[0][m->ppu_fetch_map_address - 0x8000u];
        m->ppu_fetch_tile = tile;
        ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_MAP_DATA,
                          m->ppu_fetch_map_address, tile);
        ppu_fetch_inject_after_read(m, GBB_TEST_PPU_FETCH_MAP_DATA,
                                    m->ppu_fetch_map_address);
        m->ppu_fetch_stage = PPU_FETCH_STAGE_LOW_ADDRESS;
        break;
    }
    case PPU_FETCH_STAGE_LOW_ADDRESS: {
        const uint8_t source_y = m->ppu_fetch_source != 0u ? m->ppu_window_line
            : (uint8_t)(m->ly + m->scy);
        m->ppu_fetch_low_address = ppu_dmg_plane_address(
            m->ppu_fetch_tile, (uint8_t)(source_y & 7u), m->lcdc);
        ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_LOW_ADDRESS,
                          m->ppu_fetch_low_address, (uint8_t)(source_y & 7u));
        m->ppu_fetch_stage = PPU_FETCH_STAGE_LOW_DATA;
        break;
    }
    case PPU_FETCH_STAGE_LOW_DATA: {
        const uint8_t low = m->vram[0][m->ppu_fetch_low_address - 0x8000u];
        m->ppu_fetch_low_data = low;
        ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_LOW_DATA,
                          m->ppu_fetch_low_address, low);
        ppu_fetch_inject_after_read(m, GBB_TEST_PPU_FETCH_LOW_DATA,
                                    m->ppu_fetch_low_address);
        m->ppu_fetch_stage = PPU_FETCH_STAGE_HIGH_ADDRESS;
        break;
    }
    case PPU_FETCH_STAGE_HIGH_ADDRESS: {
        const uint8_t source_y = m->ppu_fetch_source != 0u ? m->ppu_window_line
            : (uint8_t)(m->ly + m->scy);
        m->ppu_fetch_high_address = (uint16_t)(ppu_dmg_plane_address(
            m->ppu_fetch_tile, (uint8_t)(source_y & 7u), m->lcdc) + 1u);
        ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_HIGH_ADDRESS,
                          m->ppu_fetch_high_address, (uint8_t)(source_y & 7u));
        m->ppu_fetch_stage = PPU_FETCH_STAGE_HIGH_DATA;
        break;
    }
    case PPU_FETCH_STAGE_HIGH_DATA: {
        const uint8_t high = m->vram[0][m->ppu_fetch_high_address - 0x8000u];
        m->ppu_fetch_high_data = high;
        ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_HIGH_DATA,
                          m->ppu_fetch_high_address, high);
        ppu_fetch_inject_after_read(m, GBB_TEST_PPU_FETCH_HIGH_DATA,
                                    m->ppu_fetch_high_address);
        m->ppu_fetch_stage = PPU_FETCH_STAGE_DRAIN;
        break;
    }
    case PPU_FETCH_STAGE_DRAIN:
        ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_DRAIN, 0u, 0u);
        m->ppu_fetch_stage = PPU_FETCH_STAGE_PUSH;
        break;
    case PPU_FETCH_STAGE_PUSH: {
        if (m->ppu_fifo_count > 8u) return;
        const unsigned first_column = m->ppu_fetch_source_cursor == 0u
            ? (m->ppu_fetch_source == 0u ? m->ppu_fine_scroll
               : (m->wx < 7u ? 7u - m->wx : 0u))
            : 0u;
        const uint16_t remaining = (uint16_t)(GBB_FRAME_WIDTH - m->ppu_fetch_enqueued);
        const unsigned available = 8u - first_column;
        const uint8_t push_count = (uint8_t)(remaining < available ? remaining : available);
        if (push_count > GBB_PPU_FIFO_CAPACITY - m->ppu_fifo_count) return;
        for (uint8_t i = 0u; i < push_count; ++i) {
            const unsigned bit = 7u - first_column - i;
            const uint8_t color = (uint8_t)(((m->ppu_fetch_low_data >> bit) & 1u) |
                (((m->ppu_fetch_high_data >> bit) & 1u) << 1u));
            const uint8_t tail = (uint8_t)((m->ppu_fifo_head + m->ppu_fifo_count) %
                                           GBB_PPU_FIFO_CAPACITY);
            m->ppu_fifo[tail] = color;
            ++m->ppu_fifo_count;
        }
        m->ppu_fetch_enqueued = (uint16_t)(m->ppu_fetch_enqueued + push_count);
        ++m->ppu_fetch_source_cursor;
        ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_PUSH,
                          m->ppu_fetch_source_cursor, push_count);
        ppu_fetch_latches_clear(m);
        m->ppu_fetch_stage = PPU_FETCH_STAGE_MAP_ADDRESS;
        break;
    }
    default:
        /* Scalar validation prevents this state from being loaded. */
        m->ppu_fetch_stage = PPU_FETCH_STAGE_MAP_ADDRESS;
        break;
    }
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void ppu_fetcher_step(gbb_instance *m) {
    if (model_is_dmg(m)) {
        ppu_fetcher_step_dmg(m);
        return;
    }
    uint16_t needed = (uint16_t)(GBB_FRAME_WIDTH + m->ppu_fine_scroll);
    if (m->ppu_fetch_enqueued >= needed) return;
    /* MODEL: UNKNOWN GATE-47 research:14 -- fetcher push timing; CGB mode-3 fetcher timing is not claimed and is deferred by D-09/D-12 */
    if (m->ppu_fetch_stage == 3u && m->ppu_fetch_phase == 1u) {
        if (m->ppu_fifo_count > 8u) return;
        uint16_t remaining = (uint16_t)(needed - m->ppu_fetch_enqueued);
        uint8_t push_count = (uint8_t)(remaining < 8u ? remaining : 8u);
        for (uint8_t i = 0; i < push_count; ++i) {
            uint8_t tail = (uint8_t)((m->ppu_fifo_head + m->ppu_fifo_count) %
                                     GBB_PPU_FIFO_CAPACITY);
            /* Queue bounded screen-pixel slots; shading stays in the common compositor. */
            m->ppu_fifo[tail] = m->ppu_fetch_enqueued < m->ppu_fine_scroll
                ? UINT8_MAX
                : (uint8_t)(m->ppu_fetch_enqueued - m->ppu_fine_scroll);
            ++m->ppu_fifo_count;
            ++m->ppu_fetch_enqueued;
        }
        m->ppu_fetch_phase = 0;
        m->ppu_fetch_stage = 0;
        return;
    }
    if (++m->ppu_fetch_phase == 2u) {
        m->ppu_fetch_phase = 0;
        m->ppu_fetch_stage = (uint8_t)((m->ppu_fetch_stage + 1u) & 3u);
    }
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static int ppu_window_should_start(const gbb_instance *m) {
    /* MODEL: CGB_ONLY GATE-81 GUARD=model_is_cgb -- CGB mode enables the window by LCDC bit 5 alone, so with LCDC bit 0 clear the window start stall now occurs; CGB mode-3 timing is not claimed (D-09) */
    const unsigned enable_mask = (model_is_cgb(m) && m->exec_mode == GBB_MODE_CGB) ? 0x20u : 0x21u;
    const int y_triggered = model_is_dmg(m)
        ? m->ppu_window_y_triggered != 0u : m->ly >= m->wy;
    if (m->ppu_window_started || (m->lcdc & enable_mask) != enable_mask ||
        !y_triggered || m->wx > 166u) return 0;
    unsigned start_x = m->wx < 7u ? 0u : (unsigned)m->wx - 7u;
    return m->ppu_output_x == start_x;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static int ppu_object_should_stall(gbb_instance *m, uint8_t *stall) {
    if ((m->lcdc & 0x02u) == 0) return 0;
    unsigned fine_scroll = m->ppu_fine_scroll;
    for (uint8_t i = 0; i < m->ppu_selected_object_count; ++i) {
        uint16_t object_bit = (uint16_t)(1u << i);
        if ((m->ppu_objects_stalled & object_bit) != 0) continue;
        unsigned offset = (unsigned)m->ppu_selected_objects[i] * 4u;
        int left = (int)m->ppu_selected_x[i] - 8;
        /* X=0 is wholly offscreen; negative starts are outside this timing claim. */
        if (left < 0 || left >= (int)GBB_FRAME_WIDTH ||
            left != (int)m->ppu_output_x) continue;
        m->ppu_objects_stalled |= object_bit;
        /* MODEL: UNKNOWN GATE-48 research:14 -- object fetch during DMA and its transfer timing; CGB mode-3 stall timing is not claimed and is deferred by D-09/D-12 */
        if (m->dma_active) {
            /* advance_devices_to advances the DMA byte before this PPU event.
             * The aligned word read is the declared deterministic model; its
             * CPU-B lane and tie timing remain unmeasured. */
            unsigned word = (unsigned)m->dma_index & ~1u;
            if (word + 1u < GBB_OAM_BYTES) {
                m->ppu_selected_tile[i] = m->oam[word];
                m->ppu_selected_attributes[i] = m->oam[word + 1u];
            }
        } else {
            m->ppu_selected_tile[i] = m->oam[offset + 2u];
            m->ppu_selected_attributes[i] = m->oam[offset + 3u];
        }
        /* Private test observer: access 8 marks the selected-object fetch
         * boundary and records its latched tile. It is not part of the public
         * emulator API or guest-visible state. */
        if (m->ly == 0u)
            observe_ppu(m, (uint16_t)(0xFE00u + m->ppu_selected_objects[i]), 8,
                        m->ppu_selected_tile[i]);
        unsigned tile = ((unsigned)left + fine_scroll) >> 3;
        uint32_t tile_bit = tile < 32u ? (UINT32_C(1) << tile) : 0;
        if (tile_bit != 0 && (m->ppu_object_tiles_fetched & tile_bit) != 0) {
            *stall = 6u;
        } else {
            unsigned fetch_offset = ((unsigned)left + fine_scroll) & 7u;
            if (fetch_offset > 5u) fetch_offset = 5u;
            *stall = (uint8_t)(11u - fetch_offset);
            m->ppu_object_tiles_fetched |= tile_bit;
        }
        return 1;
    }
    return 0;
}

/* MODEL: BOTH GATE-00 basis="diagnostic observer records a DMG object boundary without changing guest execution" */
static void ppu_object_observe(gbb_instance *m, uint8_t access,
                               uint16_t address, uint8_t value) {
    if (m->ly == 0u) observe_ppu(m, address, access, value);
}

/* MODEL: BOTH GATE-00 basis="DMG priority comparison runs only in the object-fetch path; policy is captured by GATE-45" */
static int ppu_object_rank_before(const gbb_instance *m, uint8_t candidate_index,
                                  uint8_t current_index) {
    uint8_t candidate_x = UINT8_MAX;
    uint8_t current_x = UINT8_MAX;
    for (uint8_t i = 0u; i < m->ppu_selected_object_count; ++i) {
        if (m->ppu_selected_objects[i] == candidate_index)
            candidate_x = m->ppu_selected_x[i];
        if (m->ppu_selected_objects[i] == current_index)
            current_x = m->ppu_selected_x[i];
    }
    return candidate_x < current_x ||
           (candidate_x == current_x && candidate_index < current_index);
}

/* One object-fetch substep runs on each supported-DMG dot. The named stages
 * are a bounded software-model schedule, not a claim about silicon dot timing. */
/* MODEL: BOTH GATE-00 basis="DMG object fetch helper is called by the DMG transfer path; CGB stall timing remains GATE-48" */
static int ppu_object_fetch_dot_dmg(gbb_instance *m) {
    if (m->ppu_object_fetch_stage == PPU_OBJECT_STAGE_IDLE) {
        if (m->ppu_dmg_fetch_owner != PPU_DMG_OWNER_BACKGROUND ||
            m->ppu_dmg_object_wait != 0u || m->ppu_dmg_object_progress != 0u)
            return 0;
        if ((m->lcdc & 0x02u) == 0u) return 0;
        for (uint8_t slot = 0u; slot < m->ppu_selected_object_count; ++slot) {
            const uint16_t bit = (uint16_t)(1u << slot);
            if ((m->ppu_objects_stalled & bit) != 0u) continue;
            const int left = (int)m->ppu_selected_x[slot] - 8;
            const int visible_left = left < 0 ? 0 : left;
            if (left <= -8 || left >= (int)GBB_FRAME_WIDTH ||
                visible_left != (int)m->ppu_output_x) continue;

            m->ppu_objects_stalled |= bit;
            /* Preserve the existing deterministic OAM-DMA collision sample. */
            if (m->dma_active) {
                const unsigned word = (unsigned)m->dma_index & ~1u;
                if (word + 1u < GBB_OAM_BYTES) {
                    m->ppu_selected_tile[slot] = m->oam[word];
                    m->ppu_selected_attributes[slot] = m->oam[word + 1u];
                }
            }
            const unsigned height = (m->lcdc & 0x04u) != 0u ? 16u : 8u;
            unsigned row = (unsigned)((int)m->ly -
                ((int)m->ppu_selected_y[slot] - 16));
            const uint8_t attributes = m->ppu_selected_attributes[slot];
            if ((attributes & 0x40u) != 0u) row = height - 1u - row;
            unsigned tile = m->ppu_selected_tile[slot];
            if (height == 16u) {
                tile &= ~1u;
                tile += row >> 3;
                row &= 7u;
            }
            m->ppu_object_fetch_slot = slot;
            m->ppu_object_fetch_row = (uint8_t)row;
            m->ppu_object_fetch_tile = (uint8_t)tile;
            m->ppu_object_fetch_stage = PPU_OBJECT_STAGE_WAIT;
            m->ppu_dmg_fetch_owner = PPU_DMG_OWNER_BACKGROUND;
            m->ppu_dmg_object_wait = m->ppu_fetch_enqueued >= GBB_FRAME_WIDTH
                ? 0u : (uint8_t)(
                    (PPU_FETCH_STAGE_PUSH + 8u - m->ppu_fetch_stage) & 7u);
            m->ppu_dmg_object_progress = 5u;
            const uint8_t object_index = m->ppu_selected_objects[slot];
            ppu_object_observe(m, GBB_TEST_PPU_OBJECT_WAIT,
                               (uint16_t)(0xFE00u + object_index), object_index);
            return 1;
        }
        return 0;
    }

    if (m->ppu_object_fetch_stage == PPU_OBJECT_STAGE_WAIT) {
        if (m->ppu_dmg_fetch_owner != PPU_DMG_OWNER_BACKGROUND ||
            m->ppu_dmg_object_progress != 5u) {
            ppu_object_pipeline_clear(m);
            return 1;
        }
        if (m->ppu_dmg_object_wait != 0u) {
            --m->ppu_dmg_object_wait;
            return 1;
        }
        m->ppu_dmg_fetch_owner = PPU_DMG_OWNER_OBJECT;
        m->ppu_object_fetch_stage = PPU_OBJECT_STAGE_LOW_ADDRESS;
    }

    if (m->ppu_dmg_fetch_owner != PPU_DMG_OWNER_OBJECT ||
        m->ppu_dmg_object_wait != 0u || m->ppu_dmg_object_progress == 0u) {
        ppu_object_pipeline_clear(m);
        return 1;
    }

    switch (m->ppu_object_fetch_stage) {
    case PPU_OBJECT_STAGE_LOW_ADDRESS:
        m->ppu_object_fetch_low_address = (uint16_t)(0x8000u +
            (uint16_t)m->ppu_object_fetch_tile * 16u +
            (uint16_t)m->ppu_object_fetch_row * 2u);
        ppu_object_observe(m, GBB_TEST_PPU_OBJECT_LOW_ADDRESS,
                           m->ppu_object_fetch_low_address,
                           m->ppu_object_fetch_row);
        --m->ppu_dmg_object_progress;
        m->ppu_object_fetch_stage = PPU_OBJECT_STAGE_LOW_DATA;
        return 1;
    case PPU_OBJECT_STAGE_LOW_DATA:
        m->ppu_object_fetch_low_data =
            m->vram[0][m->ppu_object_fetch_low_address - 0x8000u];
        ppu_object_observe(m, GBB_TEST_PPU_OBJECT_LOW_DATA,
                           m->ppu_object_fetch_low_address,
                           m->ppu_object_fetch_low_data);
        ppu_fetch_inject_after_read(m, GBB_TEST_PPU_OBJECT_LOW_DATA,
                                    m->ppu_object_fetch_low_address);
        --m->ppu_dmg_object_progress;
        m->ppu_object_fetch_stage = PPU_OBJECT_STAGE_HIGH_ADDRESS;
        return 1;
    case PPU_OBJECT_STAGE_HIGH_ADDRESS:
        m->ppu_object_fetch_high_address =
            (uint16_t)(m->ppu_object_fetch_low_address + 1u);
        ppu_object_observe(m, GBB_TEST_PPU_OBJECT_HIGH_ADDRESS,
                           m->ppu_object_fetch_high_address,
                           m->ppu_object_fetch_row);
        --m->ppu_dmg_object_progress;
        m->ppu_object_fetch_stage = PPU_OBJECT_STAGE_HIGH_DATA;
        return 1;
    case PPU_OBJECT_STAGE_HIGH_DATA:
        m->ppu_object_fetch_high_data =
            m->vram[0][m->ppu_object_fetch_high_address - 0x8000u];
        ppu_object_observe(m, GBB_TEST_PPU_OBJECT_HIGH_DATA,
                           m->ppu_object_fetch_high_address,
                           m->ppu_object_fetch_high_data);
        ppu_fetch_inject_after_read(m, GBB_TEST_PPU_OBJECT_HIGH_DATA,
                                    m->ppu_object_fetch_high_address);
        --m->ppu_dmg_object_progress;
        m->ppu_object_fetch_stage = PPU_OBJECT_STAGE_MERGE;
        return 1;
    case PPU_OBJECT_STAGE_MERGE: {
        const uint8_t slot = m->ppu_object_fetch_slot;
        const uint8_t object_index = m->ppu_selected_objects[slot];
        const uint8_t attributes = m->ppu_selected_attributes[slot];
        const int left = (int)m->ppu_selected_x[slot] - 8;
        uint8_t first_raw = 0u;
        for (unsigned column = 0u; column < 8u; ++column) {
            const int screen_x = left + (int)column;
            if (screen_x < 0 || screen_x >= (int)GBB_FRAME_WIDTH) continue;
            const unsigned source_x = (attributes & 0x20u) != 0u
                ? 7u - column : column;
            const unsigned bit = 7u - source_x;
            const uint8_t raw = (uint8_t)(
                ((m->ppu_object_fetch_low_data >> bit) & 1u) |
                (((m->ppu_object_fetch_high_data >> bit) & 1u) << 1u));
            if (screen_x == (left < 0 ? 0 : left)) first_raw = raw;
            if (raw == 0u) continue;
            const size_t pixel = (size_t)screen_x;
            const uint8_t current_code = m->ppu_object_pending_index[pixel];
            const uint8_t current_index = current_code == 0u
                ? UINT8_MAX : (uint8_t)(current_code - 1u);
            if (current_code == 0u ||
                ppu_object_rank_before(m, object_index, current_index)) {
                m->ppu_object_pending_raw[pixel] = raw;
                m->ppu_object_pending_attributes[pixel] = attributes;
                m->ppu_object_pending_index[pixel] = (uint8_t)(object_index + 1u);
            }
        }
        ppu_object_observe(m, GBB_TEST_PPU_OBJECT_MERGE,
                           (uint16_t)(left < 0 ? 0 : left), first_raw);
        ppu_object_fetch_clear(m);
        return 1;
    }
    default:
        /* Invalid state is refused by the codec; fail closed if reached live. */
        ppu_object_pipeline_clear(m);
        return 1;
    }
}

/* MODEL: BOTH GATE-00 basis="DMG transfer helper is selected by model_is_dmg in ppu_transfer_dot; CGB timing remains GATE-49" */
static void ppu_transfer_dot_dmg(gbb_instance *m) {
    if (m->ppu_transfer_complete) {
        ppu_object_pipeline_clear(m);
        ppu_set_mode(m, 0u);
        return;
    }
    if (m->ppu_output_x >= GBB_FRAME_WIDTH || m->ly >= GBB_FRAME_HEIGHT) return;
    /* The low SCX bits stay live until their count-N callback. After that
     * callback, age is strictly greater than the retained fine-scroll value,
     * so later writes cannot alter startup timing or the first source column. */
    if (m->ppu_transfer_age <= m->ppu_fine_scroll)
        m->ppu_fine_scroll = (uint8_t)(m->scx & 7u);
    const uint8_t object_stage = m->ppu_object_fetch_stage;
    const int bg_owns_dot = object_stage == PPU_OBJECT_STAGE_IDLE ||
        (object_stage == PPU_OBJECT_STAGE_WAIT && m->ppu_dmg_object_wait != 0u);
    if (bg_owns_dot) ppu_fetcher_step_dmg(m);
    const uint8_t startup_dots = (uint8_t)(8u + m->ppu_fine_scroll);
    if (m->ppu_transfer_age < startup_dots) ++m->ppu_transfer_age;
    if (m->ppu_transfer_age < startup_dots) return;
    if (object_stage != PPU_OBJECT_STAGE_IDLE) {
        (void)ppu_object_fetch_dot_dmg(m);
        return;
    }
    if (m->ppu_mode3_stall != 0u) {
        --m->ppu_mode3_stall;
        return;
    }
    if (m->ppu_fifo_count == 0u) return;
    if (ppu_window_should_start(m)) {
        m->ppu_window_started = 1u;
        m->ppu_mode3_stall = (uint8_t)(m->wx == 0u && (m->scx & 7u) != 0u ? 5u : 6u);
        --m->ppu_mode3_stall;
        /* This supported-DMG window transition discards the pending BG fetch
         * and queued BG pixels; neither may be relabeled as window data. Start
         * the window map cursor and output quota at this source boundary. */
        m->ppu_fifo_head = 0u;
        m->ppu_fifo_count = 0u;
        m->ppu_fetch_enqueued = 0u;
        m->ppu_fetch_stage = PPU_FETCH_STAGE_MAP_ADDRESS;
        m->ppu_fetch_phase = 0u;
        m->ppu_fetch_source_cursor = 0u;
        ppu_fetch_latches_clear(m);
        const uint8_t stale_latches = (uint8_t)(
            m->ppu_fetch_map_address != 0u || m->ppu_fetch_map_row != 0u ||
            m->ppu_fetch_tile != 0u || m->ppu_fetch_low_address != 0u ||
            m->ppu_fetch_low_data != 0u || m->ppu_fetch_high_address != 0u ||
            m->ppu_fetch_high_data != 0u || m->ppu_fetch_source != 0u);
        observe_ppu(m, m->ppu_output_x, GBB_TEST_PPU_WINDOW_RESTART, stale_latches);
        return;
    }
    if (ppu_object_fetch_dot_dmg(m)) return;

    const uint8_t raw_background = m->ppu_fifo[m->ppu_fifo_head];
    m->ppu_fifo_head = (uint8_t)((m->ppu_fifo_head + 1u) % GBB_PPU_FIFO_CAPACITY);
    --m->ppu_fifo_count;
    const unsigned pixel_at = (unsigned)m->ly * GBB_FRAME_WIDTH + m->ppu_output_x;
    ppu_fetch_observe(m, GBB_TEST_PPU_FETCH_OUTPUT, m->ppu_output_x, raw_background);
    m->frame_working[pixel_at] = ppu_pixel_shade(m, m->ppu_output_x, raw_background);
    if (++m->ppu_output_x == GBB_FRAME_WIDTH) m->ppu_transfer_complete = 1u;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void ppu_transfer_dot(gbb_instance *m) {
    if (model_is_dmg(m)) {
        ppu_transfer_dot_dmg(m);
        return;
    }
    if (m->ppu_transfer_complete) {
        ppu_set_mode(m, 0);
        return;
    }
    if (m->ppu_output_x >= GBB_FRAME_WIDTH || m->ly >= GBB_FRAME_HEIGHT) return;
    ppu_fetcher_step(m);
    /* MODEL: UNKNOWN GATE-49 research:14 -- mode 3 start-up and window stall timing; CGB mode-3 length, WX and window-range differences are not claimed and are deferred by D-09/D-12 */
    if (m->ppu_transfer_age < 12u) {
        ++m->ppu_transfer_age;
        if (m->ppu_transfer_age < 12u) return;
    }
    if (m->ppu_mode3_stall != 0) {
        --m->ppu_mode3_stall;
        return;
    }
    if (m->ppu_fifo_count == 0) return;

    uint8_t fetched_slot = m->ppu_fifo[m->ppu_fifo_head];
    if (fetched_slot == UINT8_MAX && m->ppu_scroll_discard != 0) {
        m->ppu_fifo_head = (uint8_t)((m->ppu_fifo_head + 1u) % GBB_PPU_FIFO_CAPACITY);
        --m->ppu_fifo_count;
        --m->ppu_scroll_discard;
        return;
    }
    if (fetched_slot >= GBB_FRAME_WIDTH || fetched_slot != m->ppu_output_x) {
        m->ppu_transfer_complete = 1;
        return;
    }
    if (ppu_window_should_start(m)) {
        m->ppu_window_started = 1;
        m->ppu_mode3_stall = (uint8_t)(m->wx == 0u && (m->scx & 7u) != 0 ? 5u : 6u);
        --m->ppu_mode3_stall;
        return;
    }
    uint8_t object_stall = 0;
    if (ppu_object_should_stall(m, &object_stall)) {
        m->ppu_mode3_stall = object_stall;
        --m->ppu_mode3_stall;
        return;
    }

    m->ppu_fifo_head = (uint8_t)((m->ppu_fifo_head + 1u) % GBB_PPU_FIFO_CAPACITY);
    --m->ppu_fifo_count;
    const unsigned pixel_at = (unsigned)m->ly * GBB_FRAME_WIDTH + fetched_slot;
    /* MODEL: CGB_ONLY GATE-80 GUARD=model_is_cgb -- CGB mode resolves RGB555 per dot against live CRAM into rgb_working (D-01, D-02); compat mode is routed by plan 11-04 */
    if (model_is_cgb(m) && m->exec_mode == GBB_MODE_CGB) {
        m->rgb_working[pixel_at] = ppu_pixel_cgb(m, fetched_slot);
    }
    /* MODEL: CGB_ONLY GATE-82 GUARD=model_is_cgb -- compat mode (DMG software on the CGB profile) resolves DMG shades through the instance compat palette into rgb_working (D-17, D-39) */
    else if (model_is_cgb(m)) {
        m->rgb_working[pixel_at] = ppu_pixel_compat(m, fetched_slot);
    }
    if (++m->ppu_output_x == GBB_FRAME_WIDTH) m->ppu_transfer_complete = 1;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void ppu_advance_dot(gbb_instance *m) {
    if ((m->lcdc & 0x80u) == 0) return;
    /* MODEL: UNKNOWN GATE-50 research:14 -- line length and LY timing; CGB line-edge timing is unresearched and deferred by D-09/D-12 */
    if (m->ppu_dot < GBB_DOTS_PER_LINE - 1u) {
        ++m->ppu_dot;
    } else {
        if (m->ly < GBB_FRAME_HEIGHT && m->ppu_window_line_drawn &&
            m->ppu_window_line != UINT8_MAX)
            ++m->ppu_window_line;
        m->ppu_dot = 0;
        ++m->ly;
        if (m->ly == GBB_LINES_PER_FRAME) {
            m->ly = 0;
            m->ppu_window_line = 0;
            m->ppu_window_y_triggered = 0u;
            m->ppu_window_started = 0u;
        }
        observe_ppu(m, 0xFF44, 6, m->ly);
        m->ppu_window_line_drawn = 0;
        m->ppu_transfer_complete = 0;
        if (m->ly < GBB_FRAME_HEIGHT) ppu_begin_object_scan(m);
        if (m->ly == GBB_FRAME_HEIGHT) {
            memcpy(m->frame_completed, m->frame_working, sizeof(m->frame_completed));
            /* MODEL: CGB_ONLY GATE-79 GUARD=model_is_cgb -- the RGB frame completes together with the shade frame (D-02) */
            if (model_is_cgb(m))
                memcpy(m->rgb_completed, m->rgb_working, sizeof(m->rgb_completed));
            if (m->frame_generation != UINT64_MAX) ++m->frame_generation;
            m->frame_completion_half_dots = m->time_half_dots;
            m->interrupt_flags |= 0x01u;
            observe_ppu(m, 0xFF0F, 7, (uint8_t)(0xE0u | m->interrupt_flags));
        }
        ppu_set_mode(m, m->ly >= GBB_FRAME_HEIGHT ? 1u : 2u);
        ppu_update_stat_line(m);
    }
    if (m->ly >= GBB_FRAME_HEIGHT) {
        ppu_set_mode(m, 1);
    } else if (m->ppu_dot < 80u) {
        ppu_set_mode(m, 2);
        if (m->ppu_dot != 0u && (m->ppu_dot & 1u) == 0u)
            ppu_scan_object(m, m->ppu_scan_index);
    } else if (m->ppu_dot == 80u) {
        /* The per-dot cadence above samples entries 0-38 at dots 2-78.
         * Complete the 40-entry OAM scan at the mode-2 boundary before
         * mode 3 begins. This keeps scan ordering explicit and avoids
         * deriving an unsigned index from dot zero on line wrap. */
        if (m->ppu_scan_index < 40u)
            ppu_scan_object(m, m->ppu_scan_index);
        ppu_begin_transfer(m);
        ppu_set_mode(m, 3);
    } else if (m->ppu_mode == 3u) {
        ppu_transfer_dot(m);
        if (m->test_scx_write_armed != 0u &&
            m->ppu_transfer_age == m->test_scx_write_age) {
            m->scx = m->test_scx_write_value;
            m->test_scx_write_armed = 0u;
        }
    }
}

/* OAM DMA source map (D-355). Both profiles share one map: cartridge ROM ($0000-$7FFF) and
 * cartridge RAM ($A000-$BFFF) are read through the cartridge, $8000-$9FFF from the selected VRAM
 * bank, $C000-$DFFF from the banked WRAM helper, and every other address, including $E000-$FFFF,
 * reads $FF. The cartridge and E0-FF cells are PANDOCS or ORACLE_SAMEBOY claims and are not
 * hardware-verified (see docs/cgb-profile.md). */
/* MODEL: BOTH GATE-75 basis="D-355-shared-oam-dma-source-map" -- the map is shared by both profiles, cartridge sources are read through the cartridge, and E000-FFFF stays FF */
static uint8_t dma_source_read(const gbb_instance *m, uint16_t address) {
    if (address < 0x8000u || (address >= 0xA000u && address <= 0xBFFFu)) {
        return cart_read(m, address);
    }
    if (address >= 0x8000u && address <= 0x9FFFu)
        return m->vram[m->vram_bank][address - 0x8000u];
    if (address >= 0xC000u && address <= 0xDFFFu)
        return *wram_byte(m, address);
    return 0xFFu;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void dma_start(gbb_instance *m) {
    /* MODEL: UNKNOWN GATE-52 expected-failure:cgb-dma-restart-oracle-only -- DMA restart timing has no CGB oracle */
    m->dma_page = m->dma_pending_page;
    m->dma_index = 0;
    m->dma_phase = 0;
    m->dma_active = 1;
    m->dma_cpu_blocked = 0;
    m->dma_start_pending = 0;
    observe_dma(m, 0xFF46u, 1, m->dma_page);
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void dma_advance_half_dot(gbb_instance *m) {
    if (!m->dma_active) return;
    /* An active transfer always has dma_index < 160: dma_start sets it to 0 and the
     * tick below clears dma_active as it reaches 160. State validation refuses any
     * other combination; this guard keeps the oam[] write in bounds even if a caller
     * bypasses validation. Valid machines never take it, so it changes no output. */
    if (m->dma_index >= GBB_OAM_BYTES) {
        m->dma_active = 0;
        return;
    }
    /* MODEL: BOTH GATE-53 basis="OAM DMA byte period is measured in CPU ticks and remains common across profiles, D-10" -- DMA byte period */
    if (++m->dma_phase < GBB_T_PER_M) return;
    m->dma_phase = 0;
    m->dma_cpu_blocked = 1;
    uint16_t source = (uint16_t)(((uint16_t)m->dma_page << 8) | m->dma_index);
    uint8_t value = dma_source_read(m, source);
    m->oam[m->dma_index] = value;
    observe_dma(m, (uint16_t)(0xFE00u + m->dma_index), 2, value);
    ++m->dma_index;
    if (m->dma_index == GBB_OAM_BYTES) {
        m->dma_active = 0;
        observe_dma(m, 0xFF46u, 3, m->dma_page);
    }
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static void apu_sequencer_clock(gbb_instance *m) {
    if (!m->apu_power) return;
    const uint8_t step = m->apu_sequencer_step;
    if ((step & 1u) == 0u) {
        for (unsigned i = 0u; i < 2u; ++i) {
            apu_pulse_channel *pulse = &m->apu_pulse[i];
            if ((pulse->control & 0x40u) != 0u && pulse->length != 0u &&
                --pulse->length == 0u) pulse->enabled = 0;
        }
        if ((m->apu_wave.control & 0x40u) != 0u && m->apu_wave.length != 0u &&
            --m->apu_wave.length == 0u) m->apu_wave.enabled = 0;
        if ((m->apu_noise.control & 0x40u) != 0u && m->apu_noise.length != 0u &&
            --m->apu_noise.length == 0u) m->apu_noise.enabled = 0;
    }
    if (step == 2u || step == 6u) {
        apu_pulse_channel *pulse = &m->apu_pulse[0];
        const uint8_t period = (uint8_t)((pulse->sweep >> 4) & 7u);
        if (pulse->sweep_timer != 0u && --pulse->sweep_timer == 0u) {
            pulse->sweep_timer = period == 0u ? 8u : period;
            if (pulse->sweep_enabled && period != 0u) {
                const uint8_t shift = (uint8_t)(pulse->sweep & 7u);
                {
                    const int32_t delta = (int32_t)(pulse->sweep_shadow >> shift);
                    int32_t next;
                    if ((pulse->sweep & 8u) != 0u) {
                        pulse->sweep_negate_used = 1;
                        next = (int32_t)pulse->sweep_shadow - delta;
                    } else {
                        next = (int32_t)pulse->sweep_shadow + delta;
                    }
                    /* Shift 0 still checks for overflow but writes nothing back. */
                    if (next > 2047 || next < 0) pulse->enabled = 0;
                    else if (shift != 0u) {
                        pulse->sweep_shadow = (uint16_t)next;
                        pulse->frequency = (uint16_t)next;
                        pulse->frequency_low = (uint8_t)next;
                        pulse->control = (uint8_t)((pulse->control & 0x40u) | ((uint16_t)next >> 8));
                        if (next + ((uint16_t)next >> shift) > 2047) pulse->enabled = 0;
                    }
                }
            }
        }
    }
    if (step == 7u) {
        for (unsigned i = 0u; i < 2u; ++i) {
            apu_pulse_channel *pulse = &m->apu_pulse[i];
            const uint8_t period = (uint8_t)(pulse->envelope & 7u);
            if (period != 0u && pulse->envelope_timer != 0u &&
                --pulse->envelope_timer == 0u) {
                pulse->envelope_timer = period;
                if ((pulse->envelope & 8u) != 0u) {
                    if (pulse->volume < 15u) ++pulse->volume;
                } else if (pulse->volume > 0u) --pulse->volume;
            }
        }
        const uint8_t noise_period = (uint8_t)(m->apu_noise.envelope & 7u);
        if (noise_period != 0u && m->apu_noise.envelope_timer != 0u &&
            --m->apu_noise.envelope_timer == 0u) {
            m->apu_noise.envelope_timer = noise_period;
            if ((m->apu_noise.envelope & 8u) != 0u) {
                if (m->apu_noise.volume < 15u) ++m->apu_noise.volume;
            } else if (m->apu_noise.volume > 0u) --m->apu_noise.volume;
        }
    }
    m->apu_sequencer_step = (uint8_t)((step + 1u) & 7u);
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static void advance_devices_to(gbb_instance *m, uint64_t target) {
    /* GBB_HORIZON_GUARD: peripheral-target */
    if (m->time_half_dots > GBB_STATE_TIME_LIMIT || target > GBB_STATE_TIME_LIMIT ||
        target < m->time_half_dots) return;
    while (m->time_half_dots < target) {
        ++m->time_half_dots;
        apply_input_events_now(m);
        /* MODEL: CGB_ONLY GATE-90 GUARD=double_speed -- CPU-side timers, serial and OAM DMA use cpu_ticks scaling */
        if (!m->double_speed) m->divider_phase ^= 1u;
        const int cpu_tick = m->double_speed || m->divider_phase == 0u; /* P12-M3 */
        /* MODEL: UNKNOWN GATE-54 research:14 -- timer reload and IF delay */
        if (cpu_tick && m->timer_reload_pending && m->timer_reload_remaining != 0 &&
            --m->timer_reload_remaining == 0) {
            m->tima = m->tma;
            m->timer_reload_pending = 0;
            m->timer_reloaded_at = m->time_half_dots;
            m->interrupt_flags |= 0x04u;
            observe_bus(m, 0, 0xFF05, 3, m->tima);
            observe_bus(m, 0, 0xFF0F, 3, (uint8_t)(0xE0u | m->interrupt_flags));
            diagnostic_add(m, GBB_DIAGNOSTIC_TIMER, m->time_half_dots, 0xFF05, m->tima);
        }
        /* MODEL: UNKNOWN GATE-55 research:14 -- serial internal clock rate */
        if (cpu_tick && m->serial_active && (m->serial_control & 1u) != 0 &&
            m->serial_edge_remaining != 0 && --m->serial_edge_remaining == 0) { /* P12-M2 */
            m->serial_data = (uint8_t)((m->serial_data << 1) | 1u);
            if (++m->serial_bits == 8u) {
                m->serial_active = 0;
                m->serial_control &= 1u;
                m->interrupt_flags |= 0x08u;
            } else {
                m->serial_edge_remaining = 512u;
            }
        }
        if (cpu_tick) {
            /* MODEL: CGB_ONLY GATE-56 GUARD=double_speed -- CGB APU frame sequencer follows the selected DIV tap, D-11 */
            const uint16_t tap = m->double_speed ? 0x2000u : 0x1000u; /* P12-M4 */
            const int apu_signal_before = (m->divider_counter & tap) != 0u;
            ++m->divider_counter;
            m->div = (uint8_t)(m->divider_counter >> 8);
            timer_set_signal(m, timer_input(m), m->time_half_dots);
            if (apu_signal_before && (m->divider_counter & tap) == 0u)
                apu_sequencer_clock(m);
        }
        for (unsigned i = 0u; i < 2u; ++i) {
            apu_pulse_channel *pulse = &m->apu_pulse[i];
            if (pulse->enabled) {
                if (pulse->timer > 1u) --pulse->timer; /* P12-M17 */
                else {
                    /* NR13/NR14 writes without a trigger take effect here. */
                    pulse->frequency = apu_pulse_frequency(pulse);
                    pulse->timer = (uint16_t)((2048u - pulse->frequency) * GBB_APU_PULSE_HALF_DOTS);
                    pulse->phase = (uint8_t)((pulse->phase + 1u) & 7u);
                }
            }
        }
        if (m->apu_wave.enabled) {
            if (m->apu_wave.timer > 1u) --m->apu_wave.timer;
            else {
                uint16_t frequency = (uint16_t)(m->apu_wave.frequency_low |
                                                ((m->apu_wave.control & 7u) << 8));
                m->apu_wave.timer = (uint16_t)((2048u - frequency) * GBB_APU_WAVE_HALF_DOTS);
                m->apu_wave.position = (uint8_t)((m->apu_wave.position + 1u) & 31u);
                /* Pan Docs: every model latches the fetched byte into the sample
                 * buffer and emits the last fetched sample until the next fetch. */
                m->apu_wave.sample_buffer = m->apu_wave.ram[m->apu_wave.position >> 1];
            }
        }
        if (m->apu_noise.enabled) {
            if (m->apu_noise.timer > 1u) --m->apu_noise.timer;
            else {
                m->apu_noise.timer = apu_noise_period(&m->apu_noise);
                /* Pan Docs: a clock shift of 14 or 15 leaves the LFSR unclocked. */
                if ((m->apu_noise.polynomial >> 4) < 14u) {
                    uint16_t feedback = (uint16_t)((m->apu_noise.lfsr ^
                                                    (m->apu_noise.lfsr >> 1)) & 1u);
                    m->apu_noise.lfsr = (uint16_t)((m->apu_noise.lfsr >> 1) |
                                                   (feedback << 14));
                    if ((m->apu_noise.polynomial & 8u) != 0u)
                        m->apu_noise.lfsr = (uint16_t)((m->apu_noise.lfsr & ~(uint16_t)0x40u) |
                                                       (feedback << 6));
                }
            }
        }
        /* STATE_AUDIO_EDGE_BOUND_BEGIN: one mix evaluation per half-dot; at most
         * one consume, then one possible edge per channel.
         */
        m->apu_sample_phase += GBB_AUDIO_SAMPLE_RATE;
        int32_t left, right;
        audio_current_mix(m, &left, &right);
        /* An edge on the half-dot that reaches the sample boundary belongs to the next sample. */
        if (m->apu_sample_phase >= GBB_AUDIO_CLOCK_HALF_DOTS) {
            m->apu_sample_phase -= GBB_AUDIO_CLOCK_HALF_DOTS;
            const gbb_audio_frame frame = audio_process_sample(m);
            if (m->audio_frames != NULL &&
                m->audio_frame_count < m->audio_frame_capacity)
                m->audio_frames[m->audio_frame_count++] = frame;
        }
        if (left != m->audio_mix_level[0] || right != m->audio_mix_level[1]) {
            const unsigned phase = (unsigned)((m->apu_sample_phase * GBB_AUDIO_EVENT_PHASES) /
                                               GBB_AUDIO_CLOCK_HALF_DOTS);
            audio_add_edge(m, 0u, left - m->audio_mix_level[0], phase);
            audio_add_edge(m, 1u, right - m->audio_mix_level[1], phase);
            m->audio_mix_level[0] = left; m->audio_mix_level[1] = right;
        }
        /* STATE_AUDIO_EDGE_BOUND_END */
        if (GBB_P13_MUT(52)) hdma_advance_half_dot(m); /* P13-05-M13: shifted collision order */
        if (cpu_tick) dma_advance_half_dot(m); /* P12-M14 */
        if (!GBB_P13_MUT(52))
            hdma_advance_half_dot(m); /* P13-M1: OAM retains precedence; HDMA commits before PPU advancement. */
        m->ppu_half_phase ^= 1u; /* P12-M1 */
        if (m->ppu_half_phase == 0) ppu_advance_dot(m);
    }
}

/* MODEL: BOTH GATE-00 basis=host-side-mixing */
int gbb_test_audio_clock(gbb_instance *m, uint64_t sample_phase, uint8_t noise_volume,
                         gbb_audio_frame *frame) {
    if (m == NULL || frame == NULL || sample_phase >= GBB_AUDIO_CLOCK_HALF_DOTS) return 0;
    /* A silent-to-loud noise channel is the smallest way to put a known edge on the mixer; its
     * long timer keeps the shift register still. */
    m->apu_nr50 = 0x77u;
    m->apu_nr51 = 0x88u;
    m->apu_noise.enabled = 1u;
    m->apu_noise.lfsr = 0u;
    m->apu_noise.timer = GBB_APU_NOISE_TIMER_MAX;
    m->apu_noise.volume = noise_volume;
    m->apu_sample_phase = sample_phase;
    m->audio_frames = frame;
    m->audio_frame_capacity = 1u;
    m->audio_frame_count = 0u;
    advance_devices_to(m, m->time_half_dots + 1u);
    const int emitted = m->audio_frame_count != 0u;
    m->audio_frames = NULL;
    m->audio_frame_capacity = 0u;
    m->audio_frame_count = 0u;
    return emitted;
}

/* MODEL: BOTH GATE-00 basis=host-api */
gbb_error gbb_queue_events(gbb_instance *instance, const gbb_input_event *events,
                           size_t count) {
    if (instance == NULL || (events == NULL && count != 0)) return GBB_INVALID_ARGUMENT;
    if (count == 0) return GBB_OK;
    /* GBB_HORIZON_GUARD: ordinary-event-clock */
    if (instance->time_half_dots > GBB_STATE_TIME_LIMIT) return GBB_INVALID_EVENT;
    if (instance->input_event_count > GBB_INPUT_EVENT_CAPACITY ||
        count > GBB_INPUT_EVENT_CAPACITY - instance->input_event_count)
        return GBB_EVENT_QUEUE_FULL;
    uint64_t previous = instance->time_half_dots;
    if (instance->input_event_count != 0)
        previous = instance->input_events[instance->input_event_count - 1].at_half_dots;
    for (size_t i = 0; i < count; ++i) {
        const gbb_input_event *event = &events[i];
        /* GBB_HORIZON_GUARD: ordinary-event */
        if (event->at_half_dots > GBB_STATE_TIME_LIMIT ||
            event->at_half_dots < instance->time_half_dots || event->at_half_dots < previous ||
            !input_event_valid(event))
            return GBB_INVALID_EVENT;
        previous = event->at_half_dots;
    }
    memcpy(instance->input_events + instance->input_event_count, events,
           count * sizeof(*events));
    instance->input_event_count += count;
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis="model-neutral range validation" */
static int ranges_overlap(uintptr_t a, size_t a_size, uintptr_t b, size_t b_size) {
    if (a_size > UINTPTR_MAX - a || b_size > UINTPTR_MAX - b) return 1;
    return a < b + b_size && b < a + a_size;
}

/* MODEL: BOTH GATE-00 basis="state wire encoding is profile-independent" */
static void GBB_MAYBE_UNUSED state_encode_i64(int64_t value, uint8_t out[8]) {
    const uint64_t bits = (uint64_t)value;
    for (unsigned i = 0u; i < 8u; ++i) out[i] = (uint8_t)(bits >> (i * 8u));
}

/* MODEL: BOTH GATE-00 basis="state wire encoding is profile-independent" */
static int state_decode_i64(const uint8_t bytes[8], int64_t *out_value) {
    if (bytes == NULL || out_value == NULL) return 0;
    uint64_t raw = 0u;
    for (unsigned i = 0u; i < 8u; ++i) raw |= (uint64_t)bytes[i] << (i * 8u);
    if (raw <= (uint64_t)INT64_MAX) {
        *out_value = (int64_t)raw;
        return 1;
    }
    const uint64_t distance = UINT64_MAX - raw;
    if (distance > (uint64_t)INT64_MAX) return 0;
    *out_value = -1 - (int64_t)distance;
    return 1;
}

/* MODEL: BOTH GATE-00 basis="state wire encoding is profile-independent" */
static int state_bits_to_i32(uint32_t raw, int32_t *out_value) {
    if (out_value == NULL) return 0;
    if (raw <= (uint32_t)INT32_MAX) {
        *out_value = (int32_t)raw;
        return 1;
    }
    const uint32_t distance = UINT32_MAX - raw;
    if (distance > (uint32_t)INT32_MAX) return 0;
    *out_value = -1 - (int32_t)distance;
    return 1;
}

/* MODEL: BOTH GATE-00 basis="state wire integrity is profile-independent" */
static uint32_t state_crc32_update(uint32_t crc, const uint8_t *bytes, size_t length) {
    for (size_t i = 0u; i < length; ++i) {
        crc ^= bytes[i];
        for (unsigned bit = 0u; bit < 8u; ++bit)
            crc = (crc >> 1) ^ ((crc & 1u) != 0u ? UINT32_C(0xEDB88320) : 0u);
    }
    return crc;
}

/* MODEL: BOTH GATE-00 basis="state wire integrity is profile-independent" */
static uint32_t GBB_MAYBE_UNUSED state_crc32(const uint8_t *bytes, size_t length) {
    if (bytes == NULL && length != 0u) return 0u;
    return state_crc32_update(UINT32_MAX, bytes, length) ^ UINT32_MAX;
}

/* MODEL: BOTH GATE-00 basis="state wire encoding is profile-independent" */
static uint16_t state_get_u16(const uint8_t *bytes) {
    return (uint16_t)((uint16_t)bytes[0] | ((uint16_t)bytes[1] << 8));
}

/* MODEL: BOTH GATE-00 basis="state wire encoding is profile-independent" */
static uint32_t state_get_u32(const uint8_t *bytes) {
    return (uint32_t)bytes[0] | ((uint32_t)bytes[1] << 8) |
           ((uint32_t)bytes[2] << 16) | ((uint32_t)bytes[3] << 24);
}

/* MODEL: BOTH GATE-00 basis="state wire encoding is profile-independent" */
static uint64_t state_get_u64(const uint8_t *bytes, uint8_t width) {
    uint64_t value = 0u;
    for (uint8_t i = 0u; i < width; ++i) value |= (uint64_t)bytes[i] << (i * 8u);
    return value;
}

/* MODEL: BOTH GATE-00 basis="state wire encoding is profile-independent" */
static void state_put_u16(uint8_t *bytes, uint16_t value) {
    bytes[0] = (uint8_t)value;
    bytes[1] = (uint8_t)(value >> 8);
}

/* MODEL: BOTH GATE-00 basis="state wire encoding is profile-independent" */
static void state_put_u32(uint8_t *bytes, uint32_t value) {
    for (unsigned i = 0u; i < 4u; ++i) bytes[i] = (uint8_t)(value >> (i * 8u));
}

/* MODEL: BOTH GATE-00 basis="state wire encoding is profile-independent" */
static void state_put_u64(uint8_t *bytes, uint64_t value, uint8_t width) {
    for (uint8_t i = 0u; i < width; ++i) bytes[i] = (uint8_t)(value >> (i * 8u));
}

/* MODEL: BOTH GATE-00 basis="state descriptor lookup preserves the bound profile layout" */
static const state_field_descriptor *state_field_by_path(const char *path) {
    const size_t count = sizeof(STATE_FIELDS) / sizeof(STATE_FIELDS[0]);
    for (size_t i = 0u; i < count; ++i)
        if (strcmp(STATE_FIELDS[i].path, path) == 0) return &STATE_FIELDS[i];
    return NULL;
}

/* MODEL: BOTH GATE-00 basis="state descriptor counts preserve the bound cartridge layout" */
static size_t state_field_count_for_instance(const gbb_instance *instance,
                                             const state_field_descriptor *field) {
    if (field->storage == STATE_STORAGE_CARTRIDGE_RAM)
        return instance->cartridge_ram_size;
    return field->max_count;
}

/* MODEL: BOTH GATE-00 basis="state wire traversal preserves profile-bound guest fields" */
static int state_host_value(const gbb_instance *instance,
                            const state_field_descriptor *field,
                            size_t index, uint64_t *out_value) {
    if (instance == NULL || field == NULL || out_value == NULL ||
        index >= state_field_count_for_instance(instance, field)) return 0;
    if (field->storage == STATE_STORAGE_CARTRIDGE_RAM) {
        if (instance->cartridge_ram == NULL) return 0;
        *out_value = instance->cartridge_ram[index];
        return 1;
    }
    if (field->stride != 0u && index > (SIZE_MAX - field->offset) / field->stride)
        return 0;
    const uint8_t *address = (const uint8_t *)(const void *)instance +
                             field->offset + index * field->stride;
    switch (field->kind) {
    case STATE_VALUE_U8: { uint8_t v; memcpy(&v, address, sizeof(v)); *out_value = v; return 1; }
    case STATE_VALUE_U16: { uint16_t v; memcpy(&v, address, sizeof(v)); *out_value = v; return 1; }
    case STATE_VALUE_U32: { uint32_t v; memcpy(&v, address, sizeof(v)); *out_value = v; return 1; }
    case STATE_VALUE_U64: { uint64_t v; memcpy(&v, address, sizeof(v)); *out_value = v; return 1; }
    case STATE_VALUE_I32: { int32_t v; memcpy(&v, address, sizeof(v)); *out_value = (uint32_t)v; return 1; }
    case STATE_VALUE_I64: { int64_t v; memcpy(&v, address, sizeof(v)); *out_value = (uint64_t)v; return 1; }
    case STATE_VALUE_BOOL: {
        int v; memcpy(&v, address, sizeof(v));
        if (v < 0) return 0;
        *out_value = (uint64_t)v;
        return 1;
    }
    case STATE_VALUE_COUNT: {
        size_t v; memcpy(&v, address, sizeof(v)); *out_value = (uint64_t)v; return 1;
    }
    case STATE_VALUE_EVENT_KIND: {
        gbb_input_event_kind v; memcpy(&v, address, sizeof(v));
        if ((int)v < 0) return 0;
        *out_value = (uint64_t)(unsigned)v;
        return 1;
    }
    default: return 0;
    }
}

static int state_field_kind_valid(const state_field_descriptor *field, uint64_t raw);

/* MODEL: BOTH GATE-00 basis="validated state values convert without fallible branches" */
static void state_raw_to_host(uint8_t *address, const state_field_descriptor *field,
                              uint64_t raw) {
    switch (field->kind) {
    case STATE_VALUE_U8: { const uint8_t v = (uint8_t)raw; memcpy(address, &v, sizeof(v)); break; }
    case STATE_VALUE_U16: { const uint16_t v = (uint16_t)raw; memcpy(address, &v, sizeof(v)); break; }
    case STATE_VALUE_U32: { const uint32_t v = (uint32_t)raw; memcpy(address, &v, sizeof(v)); break; }
    case STATE_VALUE_U64: { const uint64_t v = raw; memcpy(address, &v, sizeof(v)); break; }
    case STATE_VALUE_I32: {
        const uint32_t bits = (uint32_t)raw;
        int32_t value;
        if (bits <= (uint32_t)INT32_MAX) value = (int32_t)bits;
        else value = -1 - (int32_t)(UINT32_MAX - bits);
        memcpy(address, &value, sizeof(value));
        break;
    }
    case STATE_VALUE_I64: {
        int64_t value;
        if (raw <= (uint64_t)INT64_MAX) value = (int64_t)raw;
        else value = -1 - (int64_t)(UINT64_MAX - raw);
        memcpy(address, &value, sizeof(value));
        break;
    }
    case STATE_VALUE_BOOL: {
        const int value = (int)raw;
        memcpy(address, &value, sizeof(value));
        break;
    }
    case STATE_VALUE_COUNT: {
        const size_t value = (size_t)raw;
        memcpy(address, &value, sizeof(value));
        break;
    }
    case STATE_VALUE_EVENT_KIND: {
        const gbb_input_event_kind value = (gbb_input_event_kind)raw;
        memcpy(address, &value, sizeof(value));
        break;
    }
    default: break;
    }
}

/* MODEL: BOTH GATE-00 basis="state wire traversal preserves profile-bound guest fields" */
static int GBB_MAYBE_UNUSED state_store_host_value(gbb_instance *instance,
                                                   const state_field_descriptor *field,
                                                   size_t index, uint64_t raw) {
    if (instance == NULL || field == NULL ||
        index >= state_field_count_for_instance(instance, field)) return 0;
    if (!state_field_kind_valid(field, raw)) return 0;
    uint8_t *address = NULL;
    if (field->storage == STATE_STORAGE_CARTRIDGE_RAM) {
        if (instance->cartridge_ram == NULL) return 0;
        address = &instance->cartridge_ram[index];
    } else {
        if (field->stride != 0u && index > (SIZE_MAX - field->offset) / field->stride)
            return 0;
        address = (uint8_t *)(void *)instance + field->offset + index * field->stride;
    }
    state_raw_to_host(address, field, raw);
    return 1;
}

/* MODEL: BOTH GATE-00 basis="state wire traversal preserves profile-bound guest fields" */
static int state_raw_from_body(const gbb_instance *instance, const uint8_t *body,
                               size_t body_size, const char *path, size_t index,
                               uint64_t *out_raw) {
    const state_field_descriptor *wanted = state_field_by_path(path);
    if (wanted == NULL || body == NULL || out_raw == NULL ||
        index >= state_field_count_for_instance(instance, wanted)) return 0;
    size_t offset = 0u;
    const size_t fields = sizeof(STATE_FIELDS) / sizeof(STATE_FIELDS[0]);
    for (size_t i = 0u; i < fields; ++i) {
        const state_field_descriptor *field = &STATE_FIELDS[i];
        const size_t count = state_field_count_for_instance(instance, field);
        if (field == wanted) {
            if (index > (SIZE_MAX - offset) / field->wire_width) return 0;
            offset += index * field->wire_width;
            if (offset > body_size || field->wire_width > body_size - offset) return 0;
            *out_raw = state_get_u64(body + offset, field->wire_width);
            return 1;
        }
        if (count > (SIZE_MAX - offset) / field->wire_width) return 0;
        offset += count * field->wire_width;
    }
    return 0;
}

/* MODEL: BOTH GATE-00 basis="state wire traversal preserves profile-bound guest fields" */
static int state_raw_from_instance(const gbb_instance *instance, const char *path,
                                   size_t index, uint64_t *out_raw) {
    return state_host_value(instance, state_field_by_path(path), index, out_raw);
}

/* MODEL: BOTH GATE-00 basis="state wire traversal preserves profile-bound guest fields" */
static int state_source_raw(const gbb_instance *instance, const uint8_t *body,
                            size_t body_size, const char *path, size_t index,
                            uint64_t *out_raw) {
    return body == NULL ? state_raw_from_instance(instance, path, index, out_raw)
                        : state_raw_from_body(instance, body, body_size, path, index, out_raw);
}

/* MODEL: BOTH GATE-00 basis="state validation preserves profile-specific machine state" */
static int state_field_kind_valid(const state_field_descriptor *field, uint64_t raw) {
    const uint64_t maximum = field->wire_width == 8u ? UINT64_MAX
        : ((UINT64_C(1) << (field->wire_width * 8u)) - 1u);
    if (raw > maximum) return 0;
    if (field->kind == STATE_VALUE_BOOL && raw > 1u) return 0;
    if (field->kind == STATE_VALUE_COUNT && raw > GBB_INPUT_EVENT_CAPACITY) return 0;
    if (field->kind == STATE_VALUE_EVENT_KIND &&
        (raw < (uint64_t)GBB_INPUT_STOP_WAKE || raw > (uint64_t)GBB_INPUT_BUTTON_RELEASE)) return 0;
    return 1;
}

/* Every path rule in state_field_value_valid is selected only by field->path, so a field that
 * reaches its final return without matching one has no path rule for any element. A non-NULL
 * path_rule records a match, which lets state_walk check large unconstrained arrays (VRAM, WRAM)
 * with state_field_kind_valid instead of about a hundred path comparisons per byte. */
/* MODEL: BOTH GATE-00 basis="state validation preserves profile-specific machine state" */
static int state_value_path_is(const state_field_descriptor *field, const char *path,
                               int *path_rule) {
    if (strcmp(field->path, path) != 0) return 0;
    if (path_rule != NULL) *path_rule = 1;
    return 1;
}

/* MODEL: BOTH GATE-00 basis="state validation preserves profile-specific machine state" */
static int state_field_value_valid(const gbb_instance *instance,
                                   const state_field_descriptor *field,
                                   size_t index, uint64_t raw,
                                   uint8_t audio_head, uint64_t sample_phase, int *path_rule) {
#define STATE_PATH(name) state_value_path_is(field, (name), path_rule)
    if (!state_field_kind_valid(field, raw)) return 0;
    if (field->kind == STATE_VALUE_I64) {
        uint8_t encoded[8]; int64_t value;
        state_put_u64(encoded, raw, 8u);
        if (!state_decode_i64(encoded, &value)) return 0;
        if (!STATE_PATH("audio_event_ring")) return 0;
        const uint64_t phase = sample_phase;
        return state_audio_ring_slot_valid(audio_head, index % GBB_AUDIO_EVENT_TAPS, phase, value);
    }
    if (field->kind == STATE_VALUE_I32) {
        int32_t value;
        if (!state_bits_to_i32((uint32_t)raw, &value)) return 0;
        if (STATE_PATH("audio_mix_level"))
            return state_audio_mix_level_valid(value);
        if (STATE_PATH("audio_hpf_input") ||
            STATE_PATH("audio_hpf_output"))
            return value >= INT16_MIN && value <= INT16_MAX;
        return 0;
    }
    if (STATE_PATH("frame_working") ||
        STATE_PATH("frame_completed")) return raw <= 3u;
    if (STATE_PATH("rgb_working") ||
        STATE_PATH("rgb_completed") ||
        STATE_PATH("compat_rgb555")) return raw <= 0x7FFFu;
    /* bg_cram/obj_cram have no rule: cram_data_write stores the whole byte, as palette
     * RAM does, and cram_colour masks bit 15 only when a colour is rendered. */
    if (STATE_PATH("cartridge_ram") && instance->cart.kind == CART_MBC2)
        return (raw & 0xF0u) == 0xF0u;
    if (STATE_PATH("cart.ram_enabled") ||
        STATE_PATH("cart.rumble_on") ||
        STATE_PATH("cart.mbc1_mode") ||
        STATE_PATH("cart.rtc_latch_prev")) {
        if (STATE_PATH("cart.rtc_latch_prev")) return 1;
        return raw <= 1u;
    }
    if (STATE_PATH("cart.rtc_s") ||
        STATE_PATH("cart.rtc_m")) return raw <= 0x3Fu;
    if (STATE_PATH("cart.rtc_h")) return raw <= 0x1Fu;
    if (STATE_PATH("cart.rtc_dh")) return (raw & 0x3Eu) == 0u;
    if (STATE_PATH("cart.rtc_l"))
        return index < 5u && (index == 0u || index == 1u ? raw <= 0x3Fu
            : index == 2u ? raw <= 0x1Fu : index == 4u ? (raw & 0x3Eu) == 0u : 1);
    if (STATE_PATH("cart.rtc_sub")) return raw <= RTC_SUB_MASK;
    if (STATE_PATH("f")) return (raw & 0x0Fu) == 0u;
    if (STATE_PATH("vram_bank") ||
        STATE_PATH("hdma.block_vram_bank"))
        return raw <= 1u;
    if (STATE_PATH("wram_bank")) return raw >= 1u && raw <= 7u;
    if (STATE_PATH("svbk")) return raw <= 7u;
    if (STATE_PATH("key1_armed")) return raw <= 1u;
    /* BCPS/OCPS retain the post-boot $40 read-as-one bit and preserve all written
     * index/autoincrement bits. Their consumers mask the palette address to 6 bits. */
    if (STATE_PATH("bcps") || STATE_PATH("ocps")) return 1;
    if (STATE_PATH("opri")) return raw <= 1u;
    if (STATE_PATH("ppu_fifo"))
        return model_is_dmg(instance) ? raw <= 3u
            : raw == UINT8_MAX || raw < GBB_FRAME_WIDTH;
    if (STATE_PATH("ppu_fetch_map_address"))
        return raw == 0u || (raw >= 0x9800u && raw <= 0x9FFFu);
    if (STATE_PATH("ppu_fetch_low_address"))
        return raw == 0u || (raw >= 0x8000u && raw <= 0x97FEu && (raw & 1u) == 0u);
    if (STATE_PATH("ppu_fetch_high_address"))
        return raw == 0u || (raw >= 0x8001u && raw <= 0x97FFu && (raw & 1u) == 1u);
    if (STATE_PATH("ppu_fetch_source")) return raw <= 1u;
    if (STATE_PATH("ppu_fetch_source_cursor")) return raw <= 21u;
    if (STATE_PATH("ppu_dot")) return raw < GBB_DOTS_PER_LINE;
    /* ppu_advance_dot wraps LY from 153 to 0 and every LCD on/off write sets it to 0;
     * the post-boot tables set it to 0. 154..255 is unreachable. */
    if (STATE_PATH("ly")) return raw < GBB_LINES_PER_FRAME;
    if (STATE_PATH("ppu_half_phase") || STATE_PATH("ppu_stat_line") ||
        STATE_PATH("ppu_window_started") ||
        STATE_PATH("ppu_transfer_complete")) return raw <= 1u;
    if (STATE_PATH("ppu_window_y_triggered"))
        return model_is_dmg(instance) ? raw <= 1u : raw == 0u;
    if (STATE_PATH("ppu_mode")) return raw <= 3u;
    if (STATE_PATH("ppu_fifo_head")) return raw < GBB_PPU_FIFO_CAPACITY;
    if (STATE_PATH("ppu_fifo_count")) return raw <= GBB_PPU_FIFO_CAPACITY;
    if (STATE_PATH("ppu_fetch_stage"))
        return model_is_dmg(instance) ? raw <= PPU_FETCH_STAGE_PUSH : raw <= 3u;
    if (STATE_PATH("ppu_fetch_phase"))
        return model_is_dmg(instance) ? raw == 0u : raw <= 1u;
    if (STATE_PATH("ppu_fetch_enqueued"))
        return raw <= GBB_FRAME_WIDTH + 7u;
    if (STATE_PATH("ppu_transfer_age"))
        return model_is_dmg(instance) ? raw <= 15u : raw <= 12u;
    if (STATE_PATH("ppu_output_x")) return raw <= GBB_FRAME_WIDTH;
    if (STATE_PATH("ppu_scroll_discard"))
        return model_is_dmg(instance) ? raw == 0u : raw <= 7u;
    if (STATE_PATH("ppu_fine_scroll")) return raw <= 7u;
    if (STATE_PATH("ppu_selected_objects")) return raw < 40u;
    if (STATE_PATH("ppu_selected_object_count")) return raw <= GBB_LINE_OBJECT_LIMIT;
    if (STATE_PATH("ppu_scan_index")) return raw <= 40u;
    if (STATE_PATH("ppu_object_fetch_stage"))
        return model_is_dmg(instance) ? raw <= PPU_OBJECT_STAGE_WAIT : raw == 0u;
    if (STATE_PATH("ppu_dmg_fetch_owner")) return raw <= PPU_DMG_OWNER_OBJECT;
    if (STATE_PATH("ppu_dmg_object_wait")) return raw <= 7u;
    if (STATE_PATH("ppu_dmg_object_progress")) return raw <= 5u;
    if (STATE_PATH("ppu_object_fetch_slot")) return raw < GBB_LINE_OBJECT_LIMIT;
    if (STATE_PATH("ppu_object_fetch_row")) return raw <= 7u;
    if (STATE_PATH("ppu_object_fetch_low_address"))
        return raw == 0u || (raw >= 0x8000u && raw <= 0x8FFEu &&
                             (raw & 1u) == 0u);
    if (STATE_PATH("ppu_object_fetch_high_address"))
        return raw == 0u || (raw >= 0x8001u && raw <= 0x8FFFu &&
                             (raw & 1u) == 1u);
    if (STATE_PATH("ppu_object_pending_raw")) return raw <= 3u;
    if (STATE_PATH("ppu_object_pending_index")) return raw <= 40u;
    if (STATE_PATH("ppu_window_line")) return raw <= GBB_FRAME_HEIGHT;
    if (STATE_PATH("ppu_window_line_drawn")) return raw <= 1u;
    if (STATE_PATH("dma_active") || STATE_PATH("dma_start_pending") ||
        STATE_PATH("dma_cpu_blocked")) return raw <= 1u;
    if (STATE_PATH("dma_index")) return raw <= GBB_OAM_BYTES;
    if (STATE_PATH("dma_phase")) return raw < GBB_T_PER_M;
    if (STATE_PATH("hdma.mode")) return raw <= 2u;
    if (STATE_PATH("hdma.active") ||
        STATE_PATH("hdma.pending_hblank")) return raw <= 1u;
    if (STATE_PATH("hdma.source_low") ||
        STATE_PATH("hdma.destination_low")) return (raw & 0x0Fu) == 0u;
    if (STATE_PATH("hdma.destination_high")) return raw <= 0x1Fu;
    if (STATE_PATH("hdma.byte_index")) return raw < 16u;
    if (STATE_PATH("hdma.byte_phase")) return raw <= 3u;
    /* FF53 always ORs 0x8000 into the cursor. Before the first FF53 write, FF54 sets
     * only the low byte of the reset cursor 0, so 0x0000..0x00F0 (FF54 clears the low
     * nibble) is reachable while idle or pending. 0xA000 follows the final block. */
    if (STATE_PATH("hdma.destination_cursor"))
        return (raw <= 0x00F0u && (raw & 0x0Fu) == 0u) || (raw >= 0x8000u && raw <= 0xA000u);
    if (STATE_PATH("hdma.blocks_remaining")) return raw <= 128u;
    if (STATE_PATH("ime_delay")) return raw <= 2u;
    if (STATE_PATH("tac")) return raw <= 7u;
    if (STATE_PATH("divider_phase")) return raw < GBB_HALF_DOTS_PER_T_NORMAL;
    if (STATE_PATH("timer_reload_pending") ||
        STATE_PATH("timer_signal") || STATE_PATH("serial_active") ||
        STATE_PATH("bus_unsupported") || STATE_PATH("halted") ||
        STATE_PATH("stopped") || STATE_PATH("halt_bug") ||
        STATE_PATH("locked") || STATE_PATH("apu_wave.enabled") ||
        STATE_PATH("apu_noise.enabled")) return raw <= 1u;
    if (STATE_PATH("serial_bits")) return raw <= 8u;
    if (STATE_PATH("cpu_stall_kind")) return raw <= GBB_STALL_SWITCH_REALIGN;
    if (STATE_PATH("stop_switch_pending") || STATE_PATH("double_speed"))
        return raw <= 1u;
    if (STATE_PATH("timer_reloaded_at"))
        return raw == UINT64_MAX || raw <= GBB_STATE_TIME_LIMIT;
    if (STATE_PATH("timer_reload_remaining")) return raw <= 4u;
    if (STATE_PATH("serial_edge_remaining")) return raw <= 512u;
    if (STATE_PATH("serial_control"))
        return raw <= 1u || raw == 0x7Eu || raw == 0x7Fu || raw == 0x80u || raw == 0x81u;
    if (STATE_PATH("joypad_select")) return (raw & ~0x30u) == 0u;
    if (STATE_PATH("interrupt_flags")) return (raw & ~0x1Fu) == 0u;
    if (STATE_PATH("ie"))
        return instance->profile == GBB_PROFILE_CGB_CPU_E || (raw & ~0x1Fu) == 0u;
    if (STATE_PATH("stat")) return (raw & ~0x78u) == 0u;
    if (STATE_PATH("time_half_dots") ||
        STATE_PATH("frame_completion_half_dots") ||
        STATE_PATH("instruction_start_half_dots") ||
        STATE_PATH("cart.rtc_synced_at") ||
        STATE_PATH("input_events[].at_half_dots"))
        return raw <= GBB_STATE_TIME_LIMIT;
    if (STATE_PATH("apu_sample_phase")) return raw < GBB_AUDIO_CLOCK_HALF_DOTS;
    if (STATE_PATH("audio_event_head")) return raw < GBB_AUDIO_EVENT_TAPS;
    if (STATE_PATH("apu_power")) return raw <= 1u;
    if (STATE_PATH("apu_sequencer_step")) return raw <= 7u;
    if (STATE_PATH("apu_pulse[].phase")) return raw <= 7u;
    if (STATE_PATH("apu_pulse[].volume")) return raw <= 15u;
    if (STATE_PATH("apu_pulse[].envelope_timer") ||
        STATE_PATH("apu_pulse[].sweep_timer")) return raw <= 8u;
    if (STATE_PATH("apu_pulse[].frequency") ||
        STATE_PATH("apu_pulse[].sweep_shadow")) return raw <= 2047u;
    if (STATE_PATH("apu_pulse[].length")) return raw <= 64u;
    if (STATE_PATH("apu_pulse[].sweep")) return raw <= 0x7Fu;
    if (STATE_PATH("apu_pulse[].control")) return (raw & ~0x47u) == 0u;
    if (STATE_PATH("apu_wave.dac")) return raw == 0u || raw == 0x80u;
    if (STATE_PATH("apu_wave.level")) return (raw & ~0x60u) == 0u;
    if (STATE_PATH("apu_wave.control")) return (raw & ~0x47u) == 0u;
    if (STATE_PATH("apu_wave.position")) return raw <= 31u;
    if (STATE_PATH("apu_wave.length")) return raw <= 256u;
    if (STATE_PATH("apu_wave.timer")) return raw <= GBB_APU_WAVE_TIMER_MAX;
    if (STATE_PATH("apu_pulse[].timer"))
        return raw <= GBB_APU_PULSE_TIMER_MAX;
    if (STATE_PATH("apu_noise.volume")) return raw <= 15u;
    if (STATE_PATH("apu_noise.envelope_timer")) return raw <= 8u;
    if (STATE_PATH("apu_noise.length")) return raw <= 64u;
    if (STATE_PATH("apu_noise.length_reg")) return raw <= 0x3Fu;
    if (STATE_PATH("apu_noise.control")) return raw == 0u || raw == 0x40u;
    if (STATE_PATH("apu_noise.timer"))
        return raw <= GBB_APU_NOISE_TIMER_MAX;
    if (STATE_PATH("apu_noise.lfsr")) return raw <= 0x7FFFu;
    (void)index;
    return 1;
#undef STATE_PATH
}

typedef enum {
    STATE_WALK_SIZE = 0, STATE_WALK_ENCODE, STATE_WALK_VALIDATE_LIVE,
    STATE_WALK_VALIDATE_BODY
} state_walk_mode;

/* MODEL: BOTH GATE-00 basis="state traversal preserves profile-specific machine state" */
static int state_walk(const gbb_instance *instance, uint8_t *mutable_body,
                      const uint8_t *read_body, size_t body_size,
                      state_walk_mode mode, size_t *computed_size) {
    if (instance == NULL) return 0;
    const size_t field_count = sizeof(STATE_FIELDS) / sizeof(STATE_FIELDS[0]);
    size_t required = 0u;
    for (size_t f = 0u; f < field_count; ++f) {
        const state_field_descriptor *field = &STATE_FIELDS[f];
        const size_t count = state_field_count_for_instance(instance, field);
        if (count > field->max_count || count > (SIZE_MAX - required) / field->wire_width)
            return 0;
        required += count * field->wire_width;
    }
    if (required > GBB_STATE_MAX_BODY_BYTES) return 0;
    if (mode == STATE_WALK_SIZE) {
        if (computed_size == NULL) return 0;
        *computed_size = required;
        return 1;
    }
    if (mode == STATE_WALK_ENCODE && (mutable_body == NULL || body_size != required)) return 0;
    if (mode == STATE_WALK_VALIDATE_BODY && (read_body == NULL || body_size != required)) return 0;

    size_t offset = 0u;
    uint64_t head_raw = 0u, phase = 0u;
    if (mode == STATE_WALK_VALIDATE_LIVE || mode == STATE_WALK_VALIDATE_BODY) {
        if (mode == STATE_WALK_VALIDATE_BODY) {
            if (!state_raw_from_body(instance, read_body, body_size, "audio_event_head", 0u, &head_raw) ||
                !state_raw_from_body(instance, read_body, body_size, "apu_sample_phase", 0u, &phase)) return 0;
        } else if (!state_raw_from_instance(instance, "audio_event_head", 0u, &head_raw) ||
                   !state_raw_from_instance(instance, "apu_sample_phase", 0u, &phase)) return 0;
        if (head_raw >= GBB_AUDIO_EVENT_TAPS || phase >= GBB_AUDIO_CLOCK_HALF_DOTS) return 0;
    }
    for (size_t f = 0u; f < field_count; ++f) {
        const state_field_descriptor *field = &STATE_FIELDS[f];
        const size_t count = state_field_count_for_instance(instance, field);
        const int input_event_field = strncmp(field->path, "input_events[].", 15u) == 0;
        int path_rule = 0, path_rule_known = 0;
        for (size_t i = 0u; i < count; ++i) {
            uint64_t raw = 0u;
            int unused_event_slot = 0;
            if (mode == STATE_WALK_ENCODE || mode == STATE_WALK_VALIDATE_LIVE) {
                if (!state_host_value(instance, field, i, &raw)) return 0;
            } else {
                raw = state_get_u64(read_body + offset, field->wire_width);
            }
            if (input_event_field) {
                uint64_t active_count = 0u;
                const int from_body = mode == STATE_WALK_VALIDATE_BODY;
                if (!state_source_raw(instance, from_body ? read_body : NULL,
                                      from_body ? body_size : 0u,
                                      "input_event_count", 0u, &active_count)) return 0;
                if (i >= active_count) {
                    unused_event_slot = 1;
                    if (mode == STATE_WALK_VALIDATE_BODY && raw != 0u) return 0;
                    if (mode == STATE_WALK_ENCODE || mode == STATE_WALK_VALIDATE_LIVE) raw = 0u;
                }
            }
            if ((mode == STATE_WALK_VALIDATE_LIVE || mode == STATE_WALK_VALIDATE_BODY) &&
                    !unused_event_slot) {
                if (path_rule_known && !path_rule) {
                    if (!state_field_kind_valid(field, raw)) return 0;
                } else {
                    if (!state_field_value_valid(instance, field, i, raw, (uint8_t)head_raw, phase,
                                                 &path_rule)) return 0;
                    path_rule_known = 1;
                }
            }
            if (mode == STATE_WALK_ENCODE) state_put_u64(mutable_body + offset, raw, field->wire_width);
            offset += field->wire_width;
        }
    }
    return offset == required;
}

/* MODEL: BOTH GATE-00 basis="state validation checks bound mapper identity without emulating hardware" */
static int state_mapper_registers_valid(const gbb_instance *instance,
                                        const uint8_t *body, size_t body_size) {
    uint64_t rom_lo = 0u, rom_hi = 0u, ram_bank = 0u, ram_enabled = 0u;
    uint64_t mbc1_mode = 0u, rumble_on = 0u;
    if (!state_source_raw(instance, body, body_size, "cart.rom_bank_lo", 0u, &rom_lo) ||
        !state_source_raw(instance, body, body_size, "cart.rom_bank_hi", 0u, &rom_hi) ||
        !state_source_raw(instance, body, body_size, "cart.ram_bank", 0u, &ram_bank) ||
        !state_source_raw(instance, body, body_size, "cart.ram_enabled", 0u, &ram_enabled) ||
        !state_source_raw(instance, body, body_size, "cart.mbc1_mode", 0u, &mbc1_mode) ||
        !state_source_raw(instance, body, body_size, "cart.rumble_on", 0u, &rumble_on)) return 0;
    const size_t rom_banks = instance->rom_size / 0x4000u;
    if (rom_banks == 0u || rumble_on > 1u || ram_enabled > 1u || mbc1_mode > 1u) return 0;
    switch (instance->cart.kind) {
    case CART_ROM_ONLY:
        return rom_lo == 1u && rom_hi == 0u && ram_bank == 0u &&
               ram_enabled == 0u && mbc1_mode == 0u && rumble_on == 0u;
    case CART_MBC1:
        return rom_lo <= 0x1Fu && rom_hi <= 3u && ram_bank == 0u &&
               mbc1_mode <= 1u && rumble_on == 0u;
    case CART_MBC2:
        return rom_lo < rom_banks && rom_hi == 0u && ram_bank == 0u &&
               mbc1_mode == 0u && rumble_on == 0u;
    case CART_MBC3:
        return rom_lo < rom_banks && rom_hi == 0u && mbc1_mode == 0u && rumble_on == 0u;
    case CART_MBC5:
        return rom_hi <= 1u && ram_bank <= (instance->cart.has_rumble ? 7u : 15u) &&
               mbc1_mode == 0u && (instance->cart.has_rumble || rumble_on == 0u);
    default:
        return 0;
    }
}

/* MODEL: BOTH GATE-00 basis="state validation checks bound profile identity without emulating hardware" */
static int state_validate_relations(const gbb_instance *instance,
                                    const uint8_t *body, size_t body_size) {
    if (instance == NULL || !instance->loaded || instance->accept_input_span != NULL ||
        instance->audio_run_active || instance->run_frame_complete_mode ||
        instance->cartridge_ram_size > GBB_STATE_MAX_CARTRIDGE_RAM_BYTES ||
        (instance->cartridge_ram_size != 0u && instance->cartridge_ram == NULL)) return 0;
    uint64_t time = 0u, instruction_start = 0u, frame_time = 0u;
    uint64_t rtc_anchor = 0u, timer_anchor = 0u, input_count = 0u;
    uint64_t sample_phase = 0u, audio_head = 0u;
    if (!state_source_raw(instance, body, body_size, "time_half_dots", 0u, &time) ||
        !state_source_raw(instance, body, body_size, "instruction_start_half_dots", 0u, &instruction_start) ||
        !state_source_raw(instance, body, body_size, "frame_completion_half_dots", 0u, &frame_time) ||
        !state_raw_from_instance(instance, "cart.rtc_synced_at", 0u, &rtc_anchor)) return 0;
    if (body != NULL && !state_source_raw(instance, body, body_size, "cart.rtc_synced_at", 0u, &rtc_anchor)) return 0;
    if (!state_source_raw(instance, body, body_size, "timer_reloaded_at", 0u, &timer_anchor) ||
        !state_source_raw(instance, body, body_size, "input_event_count", 0u, &input_count) ||
        !state_source_raw(instance, body, body_size, "apu_sample_phase", 0u, &sample_phase) ||
        !state_source_raw(instance, body, body_size, "audio_event_head", 0u, &audio_head)) return 0;
    if (time > GBB_STATE_TIME_LIMIT || instruction_start > time || frame_time > time ||
        rtc_anchor > time || (timer_anchor != UINT64_MAX && timer_anchor > time) ||
        sample_phase >= GBB_AUDIO_CLOCK_HALF_DOTS || audio_head >= GBB_AUDIO_EVENT_TAPS ||
        input_count > GBB_INPUT_EVENT_CAPACITY) return 0;
    uint64_t dot = 0u, phase = 0u, head = 0u, fifo_count = 0u, ppu_mode = 0u;
    uint64_t selected_count = 0u, dma_index = 0u, hdma_byte = 0u;
    if (!state_source_raw(instance, body, body_size, "ppu_dot", 0u, &dot) ||
        !state_source_raw(instance, body, body_size, "ppu_half_phase", 0u, &phase) ||
        !state_source_raw(instance, body, body_size, "ppu_mode", 0u, &ppu_mode) ||
        !state_source_raw(instance, body, body_size, "ppu_fifo_head", 0u, &head) ||
        !state_source_raw(instance, body, body_size, "ppu_fifo_count", 0u, &fifo_count) ||
        !state_source_raw(instance, body, body_size, "ppu_selected_object_count", 0u, &selected_count) ||
        !state_source_raw(instance, body, body_size, "dma_index", 0u, &dma_index) ||
        !state_source_raw(instance, body, body_size, "hdma.byte_index", 0u, &hdma_byte)) return 0;
    if (dot >= GBB_DOTS_PER_LINE || phase > 1u || head >= GBB_PPU_FIFO_CAPACITY ||
        fifo_count > GBB_PPU_FIFO_CAPACITY || selected_count > GBB_LINE_OBJECT_LIMIT ||
        dma_index > GBB_OAM_BYTES || hdma_byte >= 16u) return 0;
    if (instance->profile != GBB_PROFILE_DMG_CPU_B && instance->profile != GBB_PROFILE_CGB_CPU_E)
        return 0;
    if ((instance->profile == GBB_PROFILE_DMG_CPU_B && instance->exec_mode != GBB_MODE_DMG) ||
        (instance->profile == GBB_PROFILE_CGB_CPU_E &&
         instance->exec_mode != GBB_MODE_CGB && instance->exec_mode != GBB_MODE_CGB_DMG_COMPAT))
        return 0;
    if (!state_mapper_registers_valid(instance, body, body_size)) return 0;
    uint64_t ppu_stalled = 0u, ppu_enqueued = 0u, ppu_fine_scroll = 0u;
    uint64_t ppu_fetch_map_address = 0u, ppu_fetch_map_row = 0u;
    uint64_t ppu_fetch_tile = 0u, ppu_fetch_low_address = 0u;
    uint64_t ppu_fetch_low_data = 0u, ppu_fetch_high_address = 0u;
    uint64_t ppu_fetch_high_data = 0u, ppu_fetch_source = 0u;
    uint64_t ppu_fetch_source_cursor = 0u, ppu_fetch_stage = 0u;
    uint64_t ppu_transfer = 0u, ppu_output = 0u, ppu_stall = 0u;
    uint64_t ppu_transfer_complete = 0u;
    uint64_t ppu_window_started = 0u, ppu_window_line = 0u;
    uint64_t ppu_window_line_drawn = 0u, ppu_window_y_triggered = 0u;
    uint64_t ppu_ly = 0u, lcdc = 0u;
    uint64_t div = 0u, divider_counter = 0u;
    uint64_t tac = 0u, timer_signal = 0u, timer_pending = 0u, timer_remaining = 0u;
    uint64_t serial_active = 0u, serial_control = 0u, serial_remaining = 0u, serial_bits = 0u;
    uint64_t hdma_mode = 0u, hdma_active = 0u, hdma_pending = 0u, hdma_blocks = 0u;
    uint64_t hdma_phase = 0u, hdma_source = 0u, hdma_destination = 0u;
    uint64_t svbk = 0u, wram_bank = 0u, vram_bank = 0u, key1_armed = 0u;
    uint64_t double_speed = 0u, cpu_stall = 0u, cpu_stall_time = 0u, switch_pending = 0u;
    uint64_t dma_active = 0u, dma_cpu_blocked = 0u;
#define STATE_RELATION_READ(path, target) \
    if (!state_source_raw(instance, body, body_size, (path), 0u, &(target))) return 0
    STATE_RELATION_READ("ppu_objects_stalled", ppu_stalled);
    STATE_RELATION_READ("ppu_fetch_enqueued", ppu_enqueued);
    STATE_RELATION_READ("ppu_fetch_stage", ppu_fetch_stage);
    STATE_RELATION_READ("ppu_fine_scroll", ppu_fine_scroll);
    STATE_RELATION_READ("ppu_transfer_age", ppu_transfer);
    STATE_RELATION_READ("ppu_output_x", ppu_output);
    STATE_RELATION_READ("ppu_transfer_complete", ppu_transfer_complete);
    STATE_RELATION_READ("ppu_mode3_stall", ppu_stall);
    STATE_RELATION_READ("ppu_fetch_map_address", ppu_fetch_map_address);
    STATE_RELATION_READ("ppu_fetch_map_row", ppu_fetch_map_row);
    STATE_RELATION_READ("ppu_fetch_tile", ppu_fetch_tile);
    STATE_RELATION_READ("ppu_fetch_low_address", ppu_fetch_low_address);
    STATE_RELATION_READ("ppu_fetch_low_data", ppu_fetch_low_data);
    STATE_RELATION_READ("ppu_fetch_high_address", ppu_fetch_high_address);
    STATE_RELATION_READ("ppu_fetch_high_data", ppu_fetch_high_data);
    STATE_RELATION_READ("ppu_fetch_source", ppu_fetch_source);
    STATE_RELATION_READ("ppu_fetch_source_cursor", ppu_fetch_source_cursor);
    STATE_RELATION_READ("ppu_window_started", ppu_window_started);
    STATE_RELATION_READ("ppu_window_line", ppu_window_line);
    STATE_RELATION_READ("ppu_window_line_drawn", ppu_window_line_drawn);
    STATE_RELATION_READ("ppu_window_y_triggered", ppu_window_y_triggered);
    STATE_RELATION_READ("ly", ppu_ly);
    STATE_RELATION_READ("lcdc", lcdc);
    STATE_RELATION_READ("div", div);
    STATE_RELATION_READ("divider_counter", divider_counter);
    STATE_RELATION_READ("tac", tac);
    STATE_RELATION_READ("timer_signal", timer_signal);
    STATE_RELATION_READ("timer_reload_pending", timer_pending);
    STATE_RELATION_READ("timer_reload_remaining", timer_remaining);
    STATE_RELATION_READ("serial_active", serial_active);
    STATE_RELATION_READ("serial_control", serial_control);
    STATE_RELATION_READ("serial_edge_remaining", serial_remaining);
    STATE_RELATION_READ("serial_bits", serial_bits);
    STATE_RELATION_READ("hdma.mode", hdma_mode);
    STATE_RELATION_READ("hdma.active", hdma_active);
    STATE_RELATION_READ("hdma.pending_hblank", hdma_pending);
    STATE_RELATION_READ("hdma.blocks_remaining", hdma_blocks);
    STATE_RELATION_READ("hdma.byte_phase", hdma_phase);
    STATE_RELATION_READ("hdma.source_cursor", hdma_source);
    STATE_RELATION_READ("hdma.destination_cursor", hdma_destination);
    STATE_RELATION_READ("svbk", svbk);
    STATE_RELATION_READ("wram_bank", wram_bank);
    STATE_RELATION_READ("vram_bank", vram_bank);
    STATE_RELATION_READ("key1_armed", key1_armed);
    STATE_RELATION_READ("double_speed", double_speed);
    STATE_RELATION_READ("cpu_stall_kind", cpu_stall);
    STATE_RELATION_READ("cpu_stall_half_dots", cpu_stall_time);
    STATE_RELATION_READ("stop_switch_pending", switch_pending);
    STATE_RELATION_READ("dma_active", dma_active);
    STATE_RELATION_READ("dma_cpu_blocked", dma_cpu_blocked);
    uint64_t object_stage = 0u, object_slot = 0u, object_row = 0u;
    uint64_t object_tile = 0u, object_low_address = 0u, object_low_data = 0u;
    uint64_t object_high_address = 0u, object_high_data = 0u;
    uint64_t dmg_fetch_owner = 0u, dmg_object_wait = 0u;
    uint64_t dmg_object_progress = 0u;
    STATE_RELATION_READ("ppu_object_fetch_stage", object_stage);
    STATE_RELATION_READ("ppu_object_fetch_slot", object_slot);
    STATE_RELATION_READ("ppu_object_fetch_row", object_row);
    STATE_RELATION_READ("ppu_object_fetch_tile", object_tile);
    STATE_RELATION_READ("ppu_object_fetch_low_address", object_low_address);
    STATE_RELATION_READ("ppu_object_fetch_low_data", object_low_data);
    STATE_RELATION_READ("ppu_object_fetch_high_address", object_high_address);
    STATE_RELATION_READ("ppu_object_fetch_high_data", object_high_data);
    STATE_RELATION_READ("ppu_dmg_fetch_owner", dmg_fetch_owner);
    STATE_RELATION_READ("ppu_dmg_object_wait", dmg_object_wait);
    STATE_RELATION_READ("ppu_dmg_object_progress", dmg_object_progress);
#undef STATE_RELATION_READ
    if (model_is_dmg(instance)) {
        /* DMG mode 3 remains active after its last output dot until the next
         * PPU dot observes completion. The terminal x=160 cut is saveable only
         * with the completion latch set. */
        if (ppu_mode == 3u &&
            ((ppu_output == GBB_FRAME_WIDTH) != (ppu_transfer_complete != 0u))) return 0;
        if (dmg_fetch_owner > PPU_DMG_OWNER_OBJECT || dmg_object_wait > 7u ||
            dmg_object_progress > 5u) return 0;
        if ((ppu_window_started != 0u && ppu_window_y_triggered == 0u) ||
            (ppu_window_line_drawn != 0u &&
             (ppu_window_started == 0u || ppu_window_y_triggered == 0u)) ||
            (ppu_window_line != 0u && ppu_window_y_triggered == 0u)) return 0;
        if (ppu_enqueued > GBB_FRAME_WIDTH || ppu_fetch_source_cursor > 21u ||
            (ppu_fetch_stage == PPU_FETCH_STAGE_MAP_ADDRESS &&
             (ppu_fetch_map_address != 0u || ppu_fetch_map_row != 0u ||
              ppu_fetch_tile != 0u || ppu_fetch_low_address != 0u ||
              ppu_fetch_low_data != 0u || ppu_fetch_high_address != 0u ||
              ppu_fetch_high_data != 0u || ppu_fetch_source != 0u))) return 0;
        /* Every stage is the precise boundary before its named latch is written.
         * Refuse future-stage bytes so a state cannot resume with stale data that
         * the live fetcher would not yet have sampled. */
        if ((ppu_fetch_stage < PPU_FETCH_STAGE_MAP_DATA &&
             (ppu_fetch_map_address != 0u || ppu_fetch_map_row != 0u ||
              ppu_fetch_source != 0u)) ||
            (ppu_fetch_stage < PPU_FETCH_STAGE_LOW_ADDRESS && ppu_fetch_tile != 0u) ||
            (ppu_fetch_stage < PPU_FETCH_STAGE_LOW_DATA && ppu_fetch_low_address != 0u) ||
            (ppu_fetch_stage < PPU_FETCH_STAGE_HIGH_ADDRESS && ppu_fetch_low_data != 0u) ||
            (ppu_fetch_stage < PPU_FETCH_STAGE_HIGH_DATA && ppu_fetch_high_address != 0u) ||
            (ppu_fetch_stage < PPU_FETCH_STAGE_DRAIN && ppu_fetch_high_data != 0u)) return 0;
        if (ppu_fetch_stage != PPU_FETCH_STAGE_MAP_ADDRESS) {
            if (ppu_mode != 3u || ppu_fetch_map_address < 0x9800u ||
                ppu_fetch_map_address > 0x9FFFu || ppu_fetch_source > 1u) return 0;
            if ((ppu_fetch_source != 0u) != (ppu_window_started != 0u) ||
                (ppu_fetch_source != 0u &&
                 ((ppu_fetch_source_cursor == 0u) != (ppu_enqueued == 0u)))) return 0;
            if (ppu_fetch_stage >= PPU_FETCH_STAGE_LOW_DATA &&
                (ppu_fetch_low_address < 0x8000u || ppu_fetch_low_address > 0x97FEu ||
                 (ppu_fetch_low_address & 1u) != 0u)) return 0;
            if (ppu_fetch_stage >= PPU_FETCH_STAGE_HIGH_DATA &&
                (ppu_fetch_high_address < 0x8001u || ppu_fetch_high_address > 0x97FFu ||
                 (ppu_fetch_high_address & 1u) == 0u)) return 0;
        }
        if (object_stage == PPU_OBJECT_STAGE_IDLE) {
            if (dmg_fetch_owner != PPU_DMG_OWNER_BACKGROUND ||
                dmg_object_wait != 0u || dmg_object_progress != 0u ||
                object_slot != 0u || object_row != 0u || object_tile != 0u ||
                object_low_address != 0u || object_low_data != 0u ||
                object_high_address != 0u || object_high_data != 0u) return 0;
        } else {
            uint64_t selected_index = 0u, selected_x = 0u, selected_y = 0u;
            uint64_t selected_tile = 0u, selected_attributes = 0u;
            if (ppu_mode != 3u || ppu_ly >= GBB_FRAME_HEIGHT ||
                (lcdc & 0x80u) == 0u || object_slot >= selected_count ||
                ppu_output >= GBB_FRAME_WIDTH ||
                (ppu_stalled & (UINT64_C(1) << object_slot)) == 0u ||
                !state_source_raw(instance, body, body_size, "ppu_selected_objects",
                                  (size_t)object_slot, &selected_index) ||
                !state_source_raw(instance, body, body_size, "ppu_selected_x",
                                  (size_t)object_slot, &selected_x) ||
                !state_source_raw(instance, body, body_size, "ppu_selected_y",
                                  (size_t)object_slot, &selected_y) ||
                !state_source_raw(instance, body, body_size, "ppu_selected_tile",
                                  (size_t)object_slot, &selected_tile) ||
                !state_source_raw(instance, body, body_size, "ppu_selected_attributes",
                                  (size_t)object_slot, &selected_attributes)) return 0;
            const int left = (int)selected_x - 8;
            const unsigned height = (lcdc & 0x04u) != 0u ? 16u : 8u;
            const int top = (int)selected_y - 16;
            if (left <= -8 || left >= (int)GBB_FRAME_WIDTH ||
                (left < 0 ? 0 : left) != (int)ppu_output || (int)ppu_ly < top ||
                (int)ppu_ly >= top + (int)height) return 0;
            unsigned expected_row = (unsigned)((int)ppu_ly - top);
            if ((selected_attributes & 0x40u) != 0u)
                expected_row = height - 1u - expected_row;
            unsigned expected_tile = (unsigned)selected_tile;
            if (height == 16u) {
                expected_tile &= ~1u;
                expected_tile += expected_row >> 3;
                expected_row &= 7u;
            }
            const uint16_t expected_low_address = (uint16_t)(0x8000u +
                (uint16_t)expected_tile * 16u + (uint16_t)expected_row * 2u);
            if (object_stage == PPU_OBJECT_STAGE_WAIT) {
                const uint64_t wait_to_push = ppu_enqueued >= GBB_FRAME_WIDTH
                    ? 0u : (PPU_FETCH_STAGE_PUSH + 8u - ppu_fetch_stage) & 7u;
                if (dmg_fetch_owner != PPU_DMG_OWNER_BACKGROUND ||
                    dmg_object_progress != 5u || dmg_object_wait != wait_to_push ||
                    object_low_address != 0u || object_low_data != 0u ||
                    object_high_address != 0u || object_high_data != 0u) return 0;
            } else if (dmg_fetch_owner != PPU_DMG_OWNER_OBJECT ||
                       dmg_object_wait != 0u ||
                       dmg_object_progress != 6u - object_stage) return 0;
            if (object_row != expected_row || object_tile != expected_tile ||
                (object_stage == PPU_OBJECT_STAGE_LOW_ADDRESS &&
                 (object_low_address != 0u || object_low_data != 0u ||
                  object_high_address != 0u || object_high_data != 0u)) ||
                (object_stage == PPU_OBJECT_STAGE_LOW_DATA &&
                 (object_low_address != expected_low_address || object_low_data != 0u ||
                  object_high_address != 0u || object_high_data != 0u)) ||
                (object_stage == PPU_OBJECT_STAGE_HIGH_ADDRESS &&
                 (object_low_address != expected_low_address ||
                  object_high_address != 0u || object_high_data != 0u)) ||
                (object_stage == PPU_OBJECT_STAGE_HIGH_DATA &&
                 (object_low_address != expected_low_address ||
                  object_high_address != (uint64_t)(expected_low_address + 1u) ||
                  object_high_data != 0u)) ||
                (object_stage == PPU_OBJECT_STAGE_MERGE &&
                 (object_low_address != expected_low_address ||
                  object_high_address != (uint64_t)(expected_low_address + 1u))) ||
                object_stage > PPU_OBJECT_STAGE_WAIT) return 0;
            if (object_stage == PPU_OBJECT_STAGE_WAIT &&
                (object_low_address != 0u || object_low_data != 0u ||
                 object_high_address != 0u || object_high_data != 0u)) return 0;
        }
        for (size_t pixel = 0u; pixel < GBB_FRAME_WIDTH; ++pixel) {
            uint64_t raw = 0u, attributes = 0u, index_code = 0u;
            if (!state_source_raw(instance, body, body_size, "ppu_object_pending_raw",
                                  pixel, &raw) ||
                !state_source_raw(instance, body, body_size,
                                  "ppu_object_pending_attributes", pixel, &attributes) ||
                !state_source_raw(instance, body, body_size, "ppu_object_pending_index",
                                  pixel, &index_code)) return 0;
            if (raw == 0u) {
                if (attributes != 0u || index_code != 0u) return 0;
                continue;
            }
            if (index_code == 0u || index_code > 40u) return 0;
            int found_selected = 0;
            const uint8_t object_index = (uint8_t)(index_code - 1u);
            for (size_t selected_slot = 0u; selected_slot < selected_count;
                 ++selected_slot) {
                uint64_t selected_id = 0u, selected_object_x = 0u;
                uint64_t selected_object_attributes = 0u;
                if (!state_source_raw(instance, body, body_size, "ppu_selected_objects",
                                      selected_slot, &selected_id) ||
                    !state_source_raw(instance, body, body_size, "ppu_selected_x",
                                      selected_slot, &selected_object_x) ||
                    !state_source_raw(instance, body, body_size,
                                      "ppu_selected_attributes", selected_slot,
                                      &selected_object_attributes)) return 0;
                if (selected_id != object_index) continue;
                const int object_left = (int)selected_object_x - 8;
                if ((int)pixel < object_left || (int)pixel >= object_left + 8 ||
                    attributes != selected_object_attributes) return 0;
                found_selected = 1;
                break;
            }
            if (!found_selected) return 0;
        }
    } else if (ppu_fetch_map_address != 0u || ppu_fetch_map_row != 0u ||
               ppu_fetch_tile != 0u || ppu_fetch_low_address != 0u ||
               ppu_fetch_low_data != 0u || ppu_fetch_high_address != 0u ||
               ppu_fetch_high_data != 0u || ppu_fetch_source != 0u ||
               ppu_fetch_source_cursor != 0u || object_stage != 0u ||
               object_slot != 0u || object_row != 0u || object_tile != 0u ||
               object_low_address != 0u || object_low_data != 0u ||
               object_high_address != 0u || object_high_data != 0u ||
               dmg_fetch_owner != PPU_DMG_OWNER_BACKGROUND ||
               dmg_object_wait != 0u || dmg_object_progress != 0u) {
        return 0;
    }
    if (!model_is_dmg(instance)) {
        for (size_t pixel = 0u; pixel < GBB_FRAME_WIDTH; ++pixel) {
            uint64_t raw = 0u, attributes = 0u, index_code = 0u;
            if (!state_source_raw(instance, body, body_size, "ppu_object_pending_raw",
                                  pixel, &raw) ||
                !state_source_raw(instance, body, body_size,
                                  "ppu_object_pending_attributes", pixel, &attributes) ||
                !state_source_raw(instance, body, body_size, "ppu_object_pending_index",
                                  pixel, &index_code) ||
                raw != 0u || attributes != 0u || index_code != 0u) return 0;
        }
    }
    /* OAM DMA writes oam[dma_index] on its next byte tick; 160 is the finished value. */
    if (dma_active != 0u && dma_index >= GBB_OAM_BYTES) return 0;
    /* A blocked CPU reads oam[dma_index - 1]. dma_start clears the flag with the index, and the
     * first blocked tick increments the index in the same step. */
    if (dma_active != 0u && dma_cpu_blocked != 0u && dma_index == 0u) return 0;
    static const uint8_t timer_taps[4] = {9u, 3u, 5u, 7u};
    const uint64_t expected_timer_signal = (tac & 4u) != 0u
        ? ((divider_counter >> timer_taps[tac & 3u]) & 1u) : 0u;
    if (div != (divider_counter >> 8) || timer_signal != expected_timer_signal) return 0;
    if ((timer_pending == 0u && timer_remaining != 0u) ||
        (timer_pending != 0u && (timer_remaining == 0u || timer_remaining > 4u))) return 0;
    const uint64_t max_enqueued = model_is_dmg(instance)
        ? GBB_FRAME_WIDTH : GBB_FRAME_WIDTH + ppu_fine_scroll;
    const uint64_t max_transfer_age = model_is_dmg(instance)
        ? 8u + ppu_fine_scroll : 12u;
    if (ppu_enqueued > max_enqueued || ppu_transfer > max_transfer_age ||
        (model_is_dmg(instance) && ppu_output != 0u &&
         ppu_transfer < 8u + ppu_fine_scroll) ||
        ppu_stall > 11u || (ppu_stalled >> selected_count) != 0u) return 0;
    for (size_t i = 0u; i < GBB_LINE_OBJECT_LIMIT; ++i) {
        uint64_t selected = 0u;
        if (!state_source_raw(instance, body, body_size, "ppu_selected_objects", i, &selected) ||
            selected >= 40u) return 0;
    }
    if (serial_active != 0u) {
        if ((serial_control & 0x80u) == 0u || serial_bits >= 8u ||
            ((serial_control & 1u) != 0u && (serial_remaining == 0u || serial_remaining > 512u)) ||
            ((serial_control & 1u) == 0u && serial_remaining != 0u)) return 0;
    } else if (serial_remaining != 0u || (serial_control & 0x80u) != 0u) {
        return 0;
    }
    if ((hdma_active != 0u && (hdma_mode == 0u || hdma_blocks == 0u || hdma_pending != 0u)) ||
        (hdma_pending != 0u && (hdma_mode == 0u || hdma_active != 0u || hdma_blocks == 0u)) ||
        (hdma_active == 0u && (hdma_byte != 0u || hdma_phase != 0u)) ||
        ((hdma_active != 0u || hdma_pending != 0u) &&
         (instance->profile != GBB_PROFILE_CGB_CPU_E || instance->exec_mode != GBB_MODE_CGB)) ||
        (hdma_active != 0u && (hdma_destination < 0x8000u || hdma_destination > 0x9FF0u ||
                               hdma_source > UINT16_MAX - 15u)))
        return 0; /* the active-block bounds are exactly what hdma_admit_block folds into VRAM */
    if ((hdma_active != 0u || hdma_pending != 0u) &&
        (((hdma_source & 0x0Fu) != 0u) || ((hdma_destination & 0x0Fu) != 0u))) return 0;
    if (wram_bank != (svbk == 0u ? 1u : svbk)) return 0;
    if (instance->profile == GBB_PROFILE_DMG_CPU_B &&
        (double_speed != 0u || key1_armed != 0u || vram_bank != 0u || wram_bank != 1u ||
         svbk != 0u || cpu_stall != GBB_STALL_NONE || cpu_stall_time != 0u ||
         switch_pending != 0u)) return 0;
    if (!instance->cart.has_timer) {
        uint64_t v = 0u;
        static const char *const rtc_paths[] = {
            "cart.rtc_s", "cart.rtc_m", "cart.rtc_h", "cart.rtc_dl", "cart.rtc_dh",
            "cart.rtc_sub", "cart.rtc_synced_at"
        };
        for (size_t i = 0u; i < sizeof(rtc_paths) / sizeof(rtc_paths[0]); ++i)
            if (!state_source_raw(instance, body, body_size, rtc_paths[i], 0u, &v) || v != 0u)
                return 0;
        for (size_t i = 0u; i < 5u; ++i)
            if (!state_source_raw(instance, body, body_size, "cart.rtc_l", i, &v) || v != 0u)
                return 0;
    }
    if (!instance->cart.has_rumble) {
        uint64_t rumble = 0u;
        if (!state_source_raw(instance, body, body_size, "cart.rumble_on", 0u, &rumble) || rumble != 0u)
            return 0;
    }
    uint64_t previous = time;
    for (size_t i = 0u; i < GBB_INPUT_EVENT_CAPACITY; ++i) {
        uint64_t at = 0u, kind = 0u, value = 0u;
        if (!state_source_raw(instance, body, body_size, "input_events[].at_half_dots", i, &at) ||
            !state_source_raw(instance, body, body_size, "input_events[].kind", i, &kind) ||
            !state_source_raw(instance, body, body_size, "input_events[].value", i, &value)) return 0;
        if (i >= input_count) {
            if (body != NULL && (at != 0u || kind != 0u || value != 0u)) return 0;
            continue;
        }
        if (at < time || (i != 0u && at < previous) || kind < GBB_INPUT_STOP_WAKE ||
            kind > GBB_INPUT_BUTTON_RELEASE) return 0;
        if ((kind == GBB_INPUT_STOP_WAKE && value != 1u) ||
            (kind == GBB_INPUT_SERIAL_EDGE && value > 1u) ||
            ((kind == GBB_INPUT_BUTTON_PRESS || kind == GBB_INPUT_BUTTON_RELEASE) &&
             value > GBB_BUTTON_START)) return 0;
        previous = at;
    }
    if (instance->cart.kind == CART_MBC2 && instance->cartridge_ram_size != MBC2_RAM_BYTES)
        return 0;
    return 1;
}

/* MODEL: BOTH GATE-00 basis="state field validation is read-only and preserves profile state" */
static int state_validate_fields(const gbb_instance *instance, const uint8_t *body,
                                 size_t body_size) {
    if (instance == NULL) return 0;
    size_t expected = 0u;
    if (!state_walk(instance, NULL, NULL, 0u, STATE_WALK_SIZE, &expected)) return 0;
    const state_walk_mode mode = body == NULL ? STATE_WALK_VALIDATE_LIVE : STATE_WALK_VALIDATE_BODY;
    if (body != NULL && body_size != expected) return 0;
    return state_walk(instance, NULL, body, body == NULL ? expected : body_size, mode, NULL);
}

/* MODEL: BOTH GATE-00 basis="state validation checks the same format contract for both profiles" */
static int state_validate(const gbb_instance *instance, const uint8_t *body,
                          size_t body_size) {
    if (instance == NULL) return 0;
    size_t expected = 0u;
    if (!state_walk(instance, NULL, NULL, 0u, STATE_WALK_SIZE, &expected) ||
        (body != NULL && body_size != expected)) return 0;
    const size_t validated_size = body == NULL ? expected : body_size;
    return state_validate_fields(instance, body, validated_size) &&
           state_validate_relations(instance, body, validated_size);
}

/* MODEL: BOTH GATE-00 basis="state restore copies validated profile-bound fields" */
static void state_apply(gbb_instance *instance, const uint8_t *body, size_t body_size) {
    size_t offset = 0u;
    const size_t field_count = sizeof(STATE_FIELDS) / sizeof(STATE_FIELDS[0]);
    for (size_t f = 0u; f < field_count; ++f) {
        const state_field_descriptor *field = &STATE_FIELDS[f];
        const size_t count = state_field_count_for_instance(instance, field);
        for (size_t i = 0u; i < count; ++i) {
            const uint64_t raw = state_get_u64(body + offset, field->wire_width);
            uint8_t *address = field->storage == STATE_STORAGE_CARTRIDGE_RAM
                ? &instance->cartridge_ram[i]
                : (uint8_t *)(void *)instance + field->offset + i * field->stride;
            state_raw_to_host(address, field, raw);
            offset += field->wire_width;
        }
    }
    (void)body_size;
}

/* MODEL: BOTH GATE-00 basis="state body offsets follow the instance's declared field layout" */
static size_t state_body_field_offset(const gbb_instance *instance,
                                      const state_field_descriptor *wanted) {
    size_t offset = 0u;
    const size_t count = sizeof(STATE_FIELDS) / sizeof(STATE_FIELDS[0]);
    for (size_t i = 0u; i < count; ++i) {
        const state_field_descriptor *field = &STATE_FIELDS[i];
        if (field == wanted) return offset;
        const size_t elements = state_field_count_for_instance(instance, field);
        if (elements > (SIZE_MAX - offset) / field->wire_width) return SIZE_MAX;
        offset += elements * field->wire_width;
    }
    return SIZE_MAX;
}

/* MODEL: BOTH GATE-00 basis="state field census records the explicit wire descriptor without mutation" */
static int GBB_MAYBE_UNUSED state_record_field(const gbb_instance *instance,
                                               size_t descriptor_index,
                                               state_field_record *record) {
    if (instance == NULL || record == NULL ||
        descriptor_index >= sizeof(STATE_FIELDS) / sizeof(STATE_FIELDS[0])) return 0;
    const state_field_descriptor *field = &STATE_FIELDS[descriptor_index];
    const size_t offset = state_body_field_offset(instance, field);
    if (offset == SIZE_MAX) return 0;
    record->qualified_id = field->path;
    record->offset = offset;
    record->count = state_field_count_for_instance(instance, field);
    record->width = field->wire_width;
    record->treatment = STATE_TREAT_SERIALIZE;
    return 1;
}

/* MODEL: BOTH GATE-00 basis="state projection reads serialized cartridge state without emulation" */
static void state_project_cart_from_body(const gbb_instance *instance,
                                         const uint8_t *body, size_t body_size,
                                         cart_state *cart) {
    uint64_t value = 0u;
    if (state_raw_from_body(instance, body, body_size, "cart.rtc_s", 0u, &value)) cart->rtc_s = (uint8_t)value;
    if (state_raw_from_body(instance, body, body_size, "cart.rtc_m", 0u, &value)) cart->rtc_m = (uint8_t)value;
    if (state_raw_from_body(instance, body, body_size, "cart.rtc_h", 0u, &value)) cart->rtc_h = (uint8_t)value;
    if (state_raw_from_body(instance, body, body_size, "cart.rtc_dl", 0u, &value)) cart->rtc_dl = (uint8_t)value;
    if (state_raw_from_body(instance, body, body_size, "cart.rtc_dh", 0u, &value)) cart->rtc_dh = (uint8_t)value;
    if (state_raw_from_body(instance, body, body_size, "cart.rtc_latch_prev", 0u, &value))
        cart->rtc_latch_prev = (uint8_t)value;
    if (state_raw_from_body(instance, body, body_size, "cart.rtc_sub", 0u, &value)) cart->rtc_sub = (uint32_t)value;
    if (state_raw_from_body(instance, body, body_size, "cart.rtc_synced_at", 0u, &value)) cart->rtc_synced_at = value;
    for (size_t i = 0u; i < 5u; ++i)
        if (state_raw_from_body(instance, body, body_size, "cart.rtc_l", i, &value))
            cart->rtc_l[i] = (uint8_t)value;
}

/* Compare the battery-visible image without changing either lazy RTC
 * representation. Battery bytes contain RAM and the RTC block's live/latched
 * registers, subsecond phase and latch edge; rtc_synced_at is only the emulated
 * projection anchor and is intentionally absent from that image. */
/* MODEL: BOTH GATE-00 basis="state restore compares the receiving battery image at each emulated instant" */
static int state_battery_equal_projected(const gbb_instance *instance,
                                         const uint8_t *body, size_t body_size) {
    if (instance == NULL || body == NULL || !instance->cart.has_battery) return 1;
    if (instance->cartridge_ram_size != 0u) {
        const state_field_descriptor *ram = state_field_by_path("cartridge_ram");
        if (ram == NULL || instance->cartridge_ram == NULL) return 0;
        const size_t offset = state_body_field_offset(instance, ram);
        if (offset == SIZE_MAX || instance->cartridge_ram_size > body_size ||
            offset > body_size - instance->cartridge_ram_size ||
            memcmp(instance->cartridge_ram, body + offset, instance->cartridge_ram_size) != 0)
            return 0;
    }
    if (!instance->cart.has_timer) return 1;

    cart_state old_projected = instance->cart;
    cart_state saved_projected = instance->cart;
    uint64_t saved_time = 0u;
    if (!state_source_raw(instance, body, body_size, "time_half_dots", 0u, &saved_time))
        return 0;
    state_project_cart_from_body(instance, body, body_size, &saved_projected);
    rtc_sync(&old_projected, instance->time_half_dots);
    rtc_sync(&saved_projected, saved_time);
    return rtc_fields_equal(&old_projected, &saved_projected);
}

/* Host observer histories are receiving-instance state. They follow a successful
 * machine apply exactly once and saturate instead of wrapping. */
/* MODEL: BOTH GATE-00 basis="state load updates receiver-local battery and rumble observers" */
static void state_apply_observers(gbb_instance *instance, uint8_t old_rumble,
                                  int battery_changed) {
    if (old_rumble != instance->cart.rumble_on && instance->cart.rumble_changes != UINT64_MAX)
        ++instance->cart.rumble_changes;
    if (battery_changed && instance->cart.has_battery &&
        instance->battery_generation != UINT64_MAX)
        ++instance->battery_generation;
}

/* MODEL: BOTH GATE-00 basis="state API validates the current profile-bound instance" */
gbb_error gbb_state_size(const gbb_instance *instance, size_t *out_size) {
    if (instance == NULL || out_size == NULL) return GBB_INVALID_ARGUMENT;
    if (!instance->loaded) return GBB_STATE_NO_ROM;
    size_t body_size = 0u;
    if (!state_walk(instance, NULL, NULL, 0u, STATE_WALK_SIZE, &body_size) ||
        body_size > UINT32_MAX - GBB_STATE_HEADER_BYTES ||
        !state_validate(instance, NULL, 0u)) return GBB_STATE_INVALID_CONTENT;
    *out_size = GBB_STATE_HEADER_BYTES + body_size;
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis="state API serializes profile-bound state without changing hardware behavior" */
gbb_error gbb_save_state(const gbb_instance *instance, uint8_t *out_bytes,
                         size_t capacity_bytes) {
    if (instance == NULL || out_bytes == NULL) return GBB_INVALID_ARGUMENT;
    if (!instance->loaded) return GBB_STATE_NO_ROM;
    size_t body_size = 0u;
    if (!state_walk(instance, NULL, NULL, 0u, STATE_WALK_SIZE, &body_size) ||
        body_size > UINT32_MAX - GBB_STATE_HEADER_BYTES ||
        !state_validate(instance, NULL, 0u)) return GBB_STATE_INVALID_CONTENT;
    const size_t total_size = GBB_STATE_HEADER_BYTES + body_size;
    if (capacity_bytes < total_size) return GBB_BUFFER_TOO_SMALL;
    if (ranges_overlap((uintptr_t)(void *)out_bytes, total_size,
                       (uintptr_t)(const void *)instance, sizeof(*instance)))
        return GBB_INVALID_ARGUMENT;

    uint8_t *header = out_bytes;
    memcpy(header, "GBBS", 4u);
    state_put_u16(header + 4u, GBB_STATE_FORMAT_VERSION);
    state_put_u16(header + 6u, GBB_STATE_HEADER_BYTES);
    state_put_u16(header + 8u, GBB_STATE_RELEASE_MAJOR);
    state_put_u16(header + 10u, GBB_STATE_RELEASE_MINOR);
    state_put_u16(header + 12u, GBB_STATE_RELEASE_PATCH);
    state_put_u16(header + 14u, GBB_STATE_BEHAVIOR_VERSION);
    header[16] = instance->profile;
    header[17] = instance->exec_mode;
    header[18] = 0u; header[19] = 0u;
    memcpy(header + 20u, instance->rom_sha256, sizeof(instance->rom_sha256));
    state_put_u32(header + 52u, (uint32_t)body_size);
    state_put_u32(header + 56u, (uint32_t)total_size);
    state_put_u32(header + 60u, 0u);
    if (!state_walk(instance, header + GBB_STATE_HEADER_BYTES, NULL, body_size,
                    STATE_WALK_ENCODE, NULL)) return GBB_STATE_INVALID_CONTENT;
    uint32_t crc = state_crc32_update(UINT32_MAX, header, 60u);
    crc = state_crc32_update(crc, header + GBB_STATE_HEADER_BYTES, body_size) ^ UINT32_MAX;
    state_put_u32(header + 60u, crc);
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis="state API restores only matching profile-bound state" */
gbb_error gbb_load_state(gbb_instance *instance, const uint8_t *bytes,
                         size_t size_bytes) {
    if (instance == NULL || bytes == NULL) return GBB_INVALID_ARGUMENT;
    if (size_bytes < GBB_STATE_HEADER_BYTES) return GBB_STATE_BAD_FORMAT;
    if (memcmp(bytes, "GBBS", 4u) != 0) return GBB_STATE_BAD_FORMAT;
    if (state_get_u16(bytes + 4u) != GBB_STATE_FORMAT_VERSION ||
        state_get_u16(bytes + 6u) != GBB_STATE_HEADER_BYTES ||
        state_get_u16(bytes + 8u) != GBB_STATE_RELEASE_MAJOR ||
        state_get_u16(bytes + 10u) != GBB_STATE_RELEASE_MINOR ||
        state_get_u16(bytes + 12u) != GBB_STATE_RELEASE_PATCH ||
        state_get_u16(bytes + 14u) != GBB_STATE_BEHAVIOR_VERSION)
        return GBB_STATE_UNSUPPORTED_VERSION;
    if (!instance->loaded) return GBB_STATE_NO_ROM;
    if (bytes[16] != instance->profile || bytes[17] != instance->exec_mode ||
        memcmp(bytes + 20u, instance->rom_sha256, sizeof(instance->rom_sha256)) != 0)
        return GBB_STATE_IDENTITY_MISMATCH;
    size_t body_size = 0u;
    if (!state_walk(instance, NULL, NULL, 0u, STATE_WALK_SIZE, &body_size) ||
        body_size > GBB_STATE_MAX_BODY_BYTES || body_size > UINT32_MAX - GBB_STATE_HEADER_BYTES ||
        state_get_u32(bytes + 52u) != body_size ||
        state_get_u32(bytes + 56u) != GBB_STATE_HEADER_BYTES + body_size ||
        size_bytes != GBB_STATE_HEADER_BYTES + body_size)
        return GBB_STATE_SIZE_MISMATCH;
    if (ranges_overlap((uintptr_t)(const void *)bytes, size_bytes,
                       (uintptr_t)(void *)instance, sizeof(*instance)))
        return GBB_INVALID_ARGUMENT;
    uint32_t crc = state_crc32_update(UINT32_MAX, bytes, 60u);
    crc = state_crc32_update(crc, bytes + GBB_STATE_HEADER_BYTES, body_size) ^ UINT32_MAX;
    if (crc != state_get_u32(bytes + 60u)) return GBB_STATE_CORRUPT;
    if (bytes[18] != 0u || bytes[19] != 0u) return GBB_STATE_INVALID_CONTENT;
    const uint8_t *body = bytes + GBB_STATE_HEADER_BYTES;
    if (!state_validate(instance, body, body_size)) return GBB_STATE_INVALID_CONTENT;

    const uint8_t old_rumble = instance->cart.rumble_on;
    const int battery_changed = !state_battery_equal_projected(instance, body, body_size);
    state_apply(instance, body, body_size);
    state_apply_observers(instance, old_rumble, battery_changed);
    return GBB_OK;
}

/* Validate the complete immutable span before attaching it to the instance or
 * allowing any guest state to change. Events before cursor are historical; the
 * remaining suffix must not precede the instance's current clock. */
/* MODEL: BOTH GATE-00 basis="model-neutral event-span validation" */
static int validate_accept_input_span(const gbb_instance *instance,
                                      const gbb_accept_input_span *span) {
    if (instance == NULL || span == NULL || span->cursor == NULL ||
        span->count > GBB_ACCEPT_INPUT_SPAN_MAX_EVENTS ||
        (span->events == NULL && span->count != 0u) ||
        /* GBB_HORIZON_GUARD: borrowed-span-clock */
        instance->time_half_dots > GBB_STATE_TIME_LIMIT ||
        instance->input_event_count != 0u || instance->accept_input_span != NULL)
        return 0;
    if (span->count > SIZE_MAX / sizeof(*span->events)) return 0;
    const size_t event_bytes = span->count * sizeof(*span->events);
    const uintptr_t cursor_address = (uintptr_t)(const void *)span->cursor;
    const uintptr_t span_address = (uintptr_t)(const void *)span;
    const uintptr_t instance_address = (uintptr_t)(const void *)instance;
    if (ranges_overlap(span_address, sizeof(*span), instance_address, sizeof(*instance)) ||
        ranges_overlap(cursor_address, sizeof(*span->cursor), instance_address, sizeof(*instance)) ||
        ranges_overlap(cursor_address, sizeof(*span->cursor), span_address, sizeof(*span))) return 0;
    if (event_bytes != 0u) {
        const uintptr_t events_address = (uintptr_t)(const void *)span->events;
        if (ranges_overlap(events_address, event_bytes, instance_address, sizeof(*instance)) ||
            ranges_overlap(events_address, event_bytes, span_address, sizeof(*span)) ||
            ranges_overlap(cursor_address, sizeof(*span->cursor), events_address, event_bytes)) return 0;
    }
    if (*span->cursor > span->count) return 0;
    uint64_t previous = 0u;
    for (size_t i = 0; i < span->count; ++i) {
        const gbb_input_event *event = &span->events[i];
        /* GBB_HORIZON_GUARD: borrowed-span-event */
        if (!input_event_valid(event) || event->at_half_dots > GBB_STATE_TIME_LIMIT ||
            (i != 0u && event->at_half_dots < previous) ||
            (i >= *span->cursor && event->at_half_dots < instance->time_half_dots))
            return 0;
        previous = event->at_half_dots;
    }
    return 1;
}

/* Reject writable output ranges that could corrupt a borrowed span or its
 * cursor while the run consumes events. The span itself must already have
 * passed validate_accept_input_span(). */
/* MODEL: BOTH GATE-00 basis="model-neutral borrowed-span output validation" */
static int accept_span_output_is_disjoint(const gbb_accept_input_span *span,
                                          const void *output, size_t output_size) {
    if (span == NULL) return 1;
    if (span->count > SIZE_MAX / sizeof(*span->events)) return 0;
    const uintptr_t output_address = (uintptr_t)output;
    const uintptr_t span_address = (uintptr_t)(const void *)span;
    const uintptr_t cursor_address = (uintptr_t)(const void *)span->cursor;
    if (ranges_overlap(output_address, output_size, span_address, sizeof(*span)) ||
        ranges_overlap(output_address, output_size, cursor_address, sizeof(*span->cursor)))
        return 0;
    if (span->count != 0u) {
        const uintptr_t events_address = (uintptr_t)(const void *)span->events;
        const size_t events_size = span->count * sizeof(*span->events);
        if (ranges_overlap(output_address, output_size, events_address, events_size)) return 0;
    }
    return 1;
}

/* A count whose storage is provably outside the borrowed span's memory may be zeroed on any invalid return.
 * This needs no validated span: it only compares raw address ranges (the span descriptor, the cursor pointee and
 * the event bytes) and reads the three span fields, never the cursor value or any event. Returns 0 when the
 * count overlaps that memory or when the event extent is not representable, so disjointness cannot be proven;
 * writing such a count would mutate caller input on a rejected call. */
/* MODEL: BOTH GATE-00 basis="model-neutral borrowed-span output validation" */
static int accept_span_count_is_outside(const gbb_accept_input_span *span, const size_t *count) {
    if (!span) { return 1; }
    if (span->count > SIZE_MAX / sizeof(*span->events)) return 0;
    const uintptr_t count_address = (uintptr_t)(const void *)count;
    if (ranges_overlap(count_address, sizeof(*count), (uintptr_t)(const void *)span, sizeof(*span))) return 0;
    if (span->cursor != NULL &&
        ranges_overlap(count_address, sizeof(*count), (uintptr_t)(const void *)span->cursor,
                       sizeof(*span->cursor))) return 0;
    if (span->events != NULL && span->count != 0u &&
        ranges_overlap(count_address, sizeof(*count), (uintptr_t)(const void *)span->events,
                       span->count * sizeof(*span->events))) return 0;
    return 1;
}

/* MODEL: BOTH GATE-00 basis="model-neutral event scheduling" */
static int next_input_deadline(const gbb_instance *instance, uint64_t *deadline) {
    if (instance->input_event_count != 0u) {
        *deadline = instance->input_events[0].at_half_dots;
        return 1;
    }
    if (instance->accept_input_span != NULL &&
        *instance->accept_input_span->cursor < instance->accept_input_span->count) {
        *deadline = instance->accept_input_span->events[*instance->accept_input_span->cursor].at_half_dots;
        return 1;
    }
    return 0;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
gbb_error gbb_copy_frame(const gbb_instance *instance, uint8_t *pixels,
                         size_t capacity_bytes, size_t pitch_bytes,
                         gbb_frame_info *out_info) {
    if (instance == NULL || pixels == NULL || out_info == NULL) return GBB_INVALID_ARGUMENT;
    if (pitch_bytes < GBB_FRAME_WIDTH ||
        pitch_bytes > (SIZE_MAX - GBB_FRAME_WIDTH) / (GBB_FRAME_HEIGHT - 1u))
        return GBB_INVALID_ARGUMENT;
    size_t required = (GBB_FRAME_HEIGHT - 1u) * pitch_bytes + GBB_FRAME_WIDTH;
    if (capacity_bytes < required) return GBB_INVALID_ARGUMENT;

    uintptr_t pixels_begin = (uintptr_t)(void *)pixels;
    uintptr_t info_begin = (uintptr_t)(void *)out_info;
    if (capacity_bytes > UINTPTR_MAX - pixels_begin ||
        sizeof(*out_info) > UINTPTR_MAX - info_begin)
        return GBB_INVALID_ARGUMENT;
    uintptr_t pixels_end = pixels_begin + capacity_bytes;
    uintptr_t info_end = info_begin + sizeof(*out_info);
    if (pixels_begin < info_end && info_begin < pixels_end)
        return GBB_INVALID_ARGUMENT;
    /* MODEL: DMG_ONLY GATE-57 GUARD=model_is_dmg -- frame output is DMG shades only; the CGB profile has no colour output yet (D-05) */
    if (!model_is_dmg(instance)) return GBB_UNSUPPORTED_PROFILE;
    if (instance->frame_generation == 0) return GBB_FRAME_NOT_READY;
    for (size_t y = 0; y < GBB_FRAME_HEIGHT; ++y)
        memcpy(pixels + y * pitch_bytes,
               instance->frame_completed + y * GBB_FRAME_WIDTH, GBB_FRAME_WIDTH);
    gbb_frame_info info = {GBB_FRAME_WIDTH, GBB_FRAME_HEIGHT,
                           instance->frame_generation,
                           instance->frame_completion_half_dots};
    *out_info = info;
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
gbb_error gbb_copy_frame_rgb555(const gbb_instance *instance, uint16_t *pixels,
                                size_t capacity_bytes, size_t pitch_bytes,
                                gbb_frame_info *out_info) {
    const size_t row_bytes = (size_t)GBB_FRAME_WIDTH * 2u;
    if (instance == NULL || pixels == NULL || out_info == NULL) return GBB_INVALID_ARGUMENT;
    /* uint16_t stores need 2-byte alignment and a whole-pixel stride (T-11-14). */
    if (((uintptr_t)(void *)pixels & 1u) != 0u || (pitch_bytes & 1u) != 0u)
        return GBB_INVALID_ARGUMENT;
    if (pitch_bytes < row_bytes ||
        pitch_bytes > (SIZE_MAX - row_bytes) / (GBB_FRAME_HEIGHT - 1u))
        return GBB_INVALID_ARGUMENT;
    size_t required = (GBB_FRAME_HEIGHT - 1u) * pitch_bytes + row_bytes;
    if (capacity_bytes < required) return GBB_INVALID_ARGUMENT;

    uintptr_t pixels_begin = (uintptr_t)(void *)pixels;
    uintptr_t info_begin = (uintptr_t)(void *)out_info;
    if (capacity_bytes > UINTPTR_MAX - pixels_begin ||
        sizeof(*out_info) > UINTPTR_MAX - info_begin)
        return GBB_INVALID_ARGUMENT;
    uintptr_t pixels_end = pixels_begin + capacity_bytes;
    uintptr_t info_end = info_begin + sizeof(*out_info);
    if (pixels_begin < info_end && info_begin < pixels_end)
        return GBB_INVALID_ARGUMENT;
    /* MODEL: CGB_ONLY GATE-83 GUARD=model_is_cgb -- colour frames are CGB-profile only; the DMG profile returns GBB_UNSUPPORTED_PROFILE (D-15), symmetric with GATE-57 */
    if (!model_is_cgb(instance)) return GBB_UNSUPPORTED_PROFILE;
    if (instance->frame_generation == 0) return GBB_FRAME_NOT_READY;
    for (size_t y = 0; y < GBB_FRAME_HEIGHT; ++y)
        memcpy((uint8_t *)pixels + y * pitch_bytes,
               instance->rgb_completed + y * GBB_FRAME_WIDTH, row_bytes);
    gbb_frame_info info = {GBB_FRAME_WIDTH, GBB_FRAME_HEIGHT,
                           instance->frame_generation,
                           instance->frame_completion_half_dots};
    *out_info = info;
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=host-api */
gbb_error gbb_set_compat_palette(gbb_instance *instance, const gbb_compat_palette *palette) {
    if (instance == NULL) return GBB_INVALID_ARGUMENT;
    if (palette == NULL) {
        memcpy(instance->compat_rgb555, compat_default_rgb555, sizeof(instance->compat_rgb555));
        return GBB_OK;
    }
    if (palette->struct_size < GBB_COMPAT_PALETTE_SIZE_V1) return GBB_INVALID_ARGUMENT;
    /* Validate every entry before the first store so a rejected set mutates nothing (T-11-12). */
    for (unsigned i = 0; i < 4u; ++i)
        if (((palette->bg[i] | palette->obj0[i] | palette->obj1[i]) & 0x8000u) != 0u)
            return GBB_INVALID_ARGUMENT;
    for (unsigned i = 0; i < 4u; ++i) {
        instance->compat_rgb555[0][i] = palette->bg[i];
        instance->compat_rgb555[1][i] = palette->obj0[i];
        instance->compat_rgb555[2][i] = palette->obj1[i];
    }
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=host-api */
gbb_error gbb_get_compat_palette(const gbb_instance *instance, gbb_compat_palette *out_palette) {
    if (instance == NULL || out_palette == NULL ||
        out_palette->struct_size < GBB_COMPAT_PALETTE_SIZE_V1)
        return GBB_INVALID_ARGUMENT;
    /* Field by field: the caller's struct may be larger than V1 and keeps its extra bytes. */
    for (unsigned i = 0; i < 4u; ++i) {
        out_palette->bg[i] = instance->compat_rgb555[0][i];
        out_palette->obj0[i] = instance->compat_rgb555[1][i];
        out_palette->obj1[i] = instance->compat_rgb555[2][i];
    }
    out_palette->struct_size = GBB_COMPAT_PALETTE_SIZE_V1;
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=host-side-mixing */
static int audio_preflight(const gbb_instance *m, uint64_t half_dots) {
    if (!m->audio_run_active) return 1;
    const uint64_t samples = (m->apu_sample_phase +
        half_dots * GBB_AUDIO_SAMPLE_RATE) / GBB_AUDIO_CLOCK_HALF_DOTS;
    return samples <= (uint64_t)(m->audio_frame_capacity - m->audio_frame_count);
}

/* MODEL: BOTH GATE-00 basis=model-neutral */
static void advance_devices(gbb_instance *m, uint64_t half_dots) {
    uint64_t target = 0u;
    /* GBB_HORIZON_GUARD: peripheral-addition */
    if (state_time_project(m->time_half_dots, half_dots, &target))
        advance_devices_to(m, target);
}
/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static void set_hl(gbb_instance *m, uint16_t value) { m->h = (uint8_t)(value >> 8); m->l = (uint8_t)value; }

/* MODEL: BOTH GATE-00 basis=cartridge-side */
static int recognized_mbc1m_candidate(const uint8_t *rom, size_t size) {
    static const uint8_t nintendo_logo[48] = {
        0xCEu, 0xEDu, 0x66u, 0x66u, 0xCCu, 0x0Du, 0x00u, 0x0Bu,
        0x03u, 0x73u, 0x00u, 0x83u, 0x00u, 0x0Cu, 0x00u, 0x0Du,
        0x00u, 0x08u, 0x11u, 0x1Fu, 0x88u, 0x89u, 0x00u, 0x0Eu,
        0xDCu, 0xCCu, 0x6Eu, 0xE6u, 0xDDu, 0xDDu, 0xD9u, 0x99u,
        0xBBu, 0xBBu, 0x67u, 0x63u, 0x6Eu, 0x0Eu, 0xECu, 0xCCu,
        0xDDu, 0xDCu, 0x99u, 0x9Fu, 0xBBu, 0xB9u, 0x33u, 0x3Eu
    };
    const size_t bank = 0x10u * 0x4000u;
    if (size < bank + 0x150u ||
        memcmp(rom + bank + 0x104u, nintendo_logo, sizeof(nintendo_logo)) != 0)
        return 0;
    uint8_t checksum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i)
        checksum = (uint8_t)(checksum - rom[bank + i] - 1u);
    return checksum == rom[bank + 0x14Du] &&
           rom[bank + 0x147u] >= 0x01u && rom[bank + 0x147u] <= 0x03u;
}

/* $143 classification (D-03). Hardware decodes CGB mode from bit 7 and PGB mode from bits 2-3;
 * the $C0 convention is ignored by hardware but reported so callers can see it. */
/* MODEL: BOTH GATE-00 basis=header-byte-143 */
static uint8_t cgb_support_of(uint8_t flag) {
    if ((flag & 0x80u) == 0u) return GBB_CGB_SUPPORT_NONE;
    if ((flag & 0x0Cu) != 0u) return GBB_CGB_SUPPORT_PGB;
    if (flag == 0x80u) return GBB_CGB_SUPPORT_ENHANCED;
    if (flag == 0xC0u) return GBB_CGB_SUPPORT_ONLY;
    return GBB_CGB_SUPPORT_OTHER;
}

/* MODEL: BOTH GATE-00 basis=D-24 */
static gbb_error validate_header(gbb_profile profile, const uint8_t *rom, size_t size,
                                 cartridge_info *out_info) {
    if (rom == NULL || size == 0) return GBB_INVALID_ARGUMENT;
    if (size < 0x150) return GBB_ROM_TRUNCATED;
    const uint8_t type = rom[0x147];
    const uint8_t rom_size_code = rom[0x148];
    const uint8_t ram_size_code = rom[0x149];
    const cart_type_row *row = cart_row_for_type(type);
    const size_t ceiling =
        row != NULL ? row->early_ceiling_bytes : GBB_LEGACY_MAX_ROM_SIZE;
    if (size > ceiling) return GBB_ROM_TOO_LARGE;
    if (row == NULL) return GBB_UNSUPPORTED_CARTRIDGE;
    /* Reject the code before the shift below: it must never exceed the row. */
    if (rom_size_code > row->max_rom_code) return GBB_UNSUPPORTED_ROM_SIZE;

    size_t ram_size = 0u;
    int mbc30_ram_marker = 0;
    if (row->ram_rule == CART_RAM_NONE) {
        if (ram_size_code != 0u) return GBB_UNSUPPORTED_RAM_SIZE;
    } else if (row->ram_rule == CART_RAM_MBC2) {
        /* The 512 bytes come from the type row; $149 must not claim more. */
        if (ram_size_code != 0u) return GBB_UNSUPPORTED_RAM_SIZE;
        ram_size = MBC2_RAM_BYTES;
    } else if (row->ram_rule == CART_RAM_MBC3) {
        /* $05 (64 KiB, MBC30) is never loadable: it is remembered and answered as
         * a variant only after the length and checksum checks pass (Phase 9 D-02). */
        switch (ram_size_code) {
        case 0x02u: ram_size = 8192u; break;
        case 0x03u: ram_size = 32768u; break;
        case 0x05u: mbc30_ram_marker = 1; break;
        default: return GBB_UNSUPPORTED_RAM_SIZE;
        }
    } else if (row->ram_rule == CART_RAM_MBC5) {
        switch (ram_size_code) {
        case 0x02u: ram_size = 8192u; break;
        case 0x03u: ram_size = 32768u; break;
        case 0x05u: ram_size = 65536u; break;
        case 0x04u: ram_size = 131072u; break;
        default: return GBB_UNSUPPORTED_RAM_SIZE;
        }
    } else if (ram_size_code == 0x02u) {
        ram_size = 8192u;
    } else if (ram_size_code == 0x03u && rom_size_code <= row->ram32_max_rom_code) {
        ram_size = 32768u;
    } else {
        return GBB_UNSUPPORTED_RAM_SIZE;
    }

    const size_t declared = (size_t)32768u << rom_size_code;
    if (size < declared) return GBB_ROM_TRUNCATED;
    if (size != declared) return GBB_ROM_SIZE_MISMATCH;
    uint8_t checksum = 0;
    for (size_t i = 0x134; i <= 0x14C; ++i) checksum = (uint8_t)(checksum - rom[i] - 1u);
    /* MODEL: BOTH GATE-58 basis=D-24 -- header and checksum validation is profile-independent */
    if (checksum != rom[0x14D]) return GBB_INVALID_ROM;
    if (row->kind == CART_MBC1 && declared >= 512u * 1024u &&
        recognized_mbc1m_candidate(rom, size))
        return GBB_UNSUPPORTED_CARTRIDGE_VARIANT;
    /* MBC30 (ROM code $07 or 64 KiB RAM) has an undocumented register layout here. */
    if (row->kind == CART_MBC3 && (rom_size_code == 0x07u || mbc30_ram_marker))
        return GBB_UNSUPPORTED_CARTRIDGE_VARIANT;
    const uint8_t cgb_flag = rom[0x143];
    const uint8_t cgb_support = cgb_support_of(cgb_flag);
    /* MODEL: CGB_ONLY GATE-67 GUARD=GBB_PROFILE_CGB_CPU_E -- a PGB-flagged $143 is rejected on the CGB profile instead of running in a mode the hardware would not enter (D-03) */
    if (profile == GBB_PROFILE_CGB_CPU_E && cgb_support == GBB_CGB_SUPPORT_PGB)
        return GBB_UNSUPPORTED_EXECUTION_MODE;
    if (out_info != NULL) {
        out_info->cgb_flag = cgb_flag;
        out_info->cgb_support = cgb_support;
        out_info->type = type;
        out_info->kind = row->kind;
        out_info->ram_window_mapped = row->ram_window_mapped;
        out_info->has_battery = row->has_battery;
        out_info->has_timer = row->has_timer;
        out_info->has_rumble = row->has_rumble;
        out_info->ram_size = ram_size;
    }
    return GBB_OK;
}

/* Execution mode is a property of profile plus $143 (D-03): the DMG profile ignores $143, the
 * CGB profile runs CGB mode when bit 7 is set and DMG compatibility mode otherwise. */
/* MODEL: BOTH GATE-00 basis=header-byte-143 */
static uint8_t exec_mode_for(int cgb_profile, uint8_t cgb_flag) {
    if (!cgb_profile) return GBB_MODE_DMG;
    return (cgb_flag & 0x80u) != 0u ? GBB_MODE_CGB : GBB_MODE_CGB_DMG_COMPAT;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
gbb_error gbb_create(gbb_profile profile, gbb_instance **out_instance) {
    if (out_instance == NULL) return GBB_INVALID_ARGUMENT;
    *out_instance = NULL;
    /* MODEL: BOTH GATE-59 basis=profile-argument-validated -- the switch accepts exactly the two implemented profiles (D-01) */
    switch (profile) {
    case GBB_PROFILE_DMG_CPU_B:
    case GBB_PROFILE_CGB_CPU_E:
        break;
    default:
        return GBB_UNSUPPORTED_PROFILE;
    }
    gbb_instance *m = calloc(1, sizeof(*m));
    if (m == NULL) return GBB_OUT_OF_MEMORY;
    m->profile = (uint8_t)profile;
    m->exec_mode = GBB_MODE_NONE;
    memcpy(m->compat_rgb555, compat_default_rgb555, sizeof(m->compat_rgb555));
    reset_state(m); /* RAM fill is emulator policy; hardware power-on RAM is unspecified. */
    *out_instance = m;
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=host-api */
void gbb_destroy(gbb_instance *instance) {
    if (instance != NULL) {
        free(instance->rom);
        free(instance->cartridge_ram);
        free(instance);
    }
}

/* MODEL: BOTH GATE-00 basis=host-api */
gbb_error gbb_reset(gbb_instance *instance) {
    if (instance == NULL) return GBB_INVALID_ARGUMENT;
    /* Reset drops the motor line; only a line that was on is a transition.
     * Loads and gbb_create never reach this, so they never count a change. */
    if (instance->cart.rumble_on) {
        instance->cart.rumble_on = 0u;
        if (instance->cart.rumble_changes != UINT64_MAX) ++instance->cart.rumble_changes;
    }
    /* D-09: the clock keeps running across a reset. Bank the elapsed time, let
     * reset_state zero time_half_dots, then rebase the anchor to match. */
    if (instance->cart.has_timer) rtc_sync(&instance->cart, instance->time_half_dots);
    reset_state(instance);
    if (instance->cart.has_timer) instance->cart.rtc_synced_at = 0u;
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=host-api */
gbb_error gbb_load_rom(gbb_instance *instance, const uint8_t *rom, size_t rom_size) {
    if (instance == NULL) return GBB_INVALID_ARGUMENT;
    cartridge_info info = {0};
    gbb_error validation = validate_header((gbb_profile)instance->profile, rom, rom_size, &info);
    if (validation != GBB_OK) return validation;
    uint8_t *copy = malloc(rom_size);
    if (copy == NULL) return GBB_OUT_OF_MEMORY;
    memcpy(copy, rom, rom_size);
    uint8_t *new_ram = NULL;
    if (info.ram_size != 0u) {
        new_ram = malloc(info.ram_size);
        if (new_ram == NULL) {
            free(copy);
            return GBB_OUT_OF_MEMORY;
        }
        memset(new_ram, 0xFF, info.ram_size);
    }
    uint8_t new_rom_sha256[32];
    state_sha256(copy, rom_size, new_rom_sha256);
    free(instance->rom);
    free(instance->cartridge_ram);
    instance->rom = copy;
    instance->rom_size = rom_size;
    memcpy(instance->rom_sha256, new_rom_sha256, sizeof(instance->rom_sha256));
    instance->cartridge_ram = new_ram;
    instance->cartridge_ram_size = info.ram_size;
    instance->battery_generation = 0u;
    memset(&instance->cart, 0, sizeof(instance->cart));
    instance->cart.kind = info.kind;
    instance->cart.ram_window_mapped = info.ram_window_mapped;
    instance->cart.has_battery = info.has_battery;
    instance->cart.has_timer = info.has_timer;
    instance->cart.has_rumble = info.has_rumble;
    /* The mode commits here, after both allocations, so a failed load leaves it unchanged. */
    instance->exec_mode = exec_mode_for(model_is_cgb(instance), info.cgb_flag);
    instance->cgb_flag = info.cgb_flag;
    instance->cgb_support = info.cgb_support;
    instance->cartridge_type = info.type;
    reset_state(instance);
    instance->loaded = 1;
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=host-api */
static void info_store(gbb_info *out, const gbb_info *src) {
    /* Field by field, never a struct copy: the caller's struct may be larger than V1 and its
     * extra bytes stay untouched. The V1 floor was checked, so every field below fits. */
    out->profile = src->profile;
    out->mode = src->mode;
    out->flags = src->flags;
    out->cgb_flag = src->cgb_flag;
    out->cgb_support = src->cgb_support;
    out->cartridge_type = src->cartridge_type;
    out->reserved0 = 0u;
    out->rom_size_bytes = src->rom_size_bytes;
    out->ram_size_bytes = src->ram_size_bytes;
    out->struct_size = GBB_INFO_SIZE_V1;
}

/* MODEL: BOTH GATE-00 basis=host-api */
static uint32_t info_flags(int profile_is_dmg, uint8_t cgb_support, int battery, int timer,
                           int rumble) {
    uint32_t flags = GBB_INFO_HAS_ROM;
    if (profile_is_dmg && cgb_support == GBB_CGB_SUPPORT_ONLY) flags |= GBB_INFO_CGB_ONLY_ON_DMG;
    if (battery) flags |= GBB_INFO_HAS_BATTERY;
    if (timer) flags |= GBB_INFO_HAS_RTC;
    if (rumble) flags |= GBB_INFO_HAS_RUMBLE;
    return flags;
}

/* MODEL: BOTH GATE-00 basis=host-api */
gbb_error gbb_probe_rom(gbb_profile profile, const uint8_t *rom, size_t rom_size,
                        gbb_info *out_info) {
    if (profile != GBB_PROFILE_DMG_CPU_B && profile != GBB_PROFILE_CGB_CPU_E)
        return GBB_UNSUPPORTED_PROFILE;
    if (out_info == NULL || (rom == NULL && rom_size != 0u) ||
        out_info->struct_size < GBB_INFO_SIZE_V1)
        return GBB_INVALID_ARGUMENT;
    cartridge_info cart = {0};
    gbb_error validation = validate_header(profile, rom, rom_size, &cart);
    if (validation != GBB_OK) return validation;
    gbb_info info = {0};
    info.profile = (uint32_t)profile;
    info.mode = exec_mode_for(profile == GBB_PROFILE_CGB_CPU_E, cart.cgb_flag);
    info.flags = info_flags(profile == GBB_PROFILE_DMG_CPU_B, cart.cgb_support,
                            cart.has_battery, cart.has_timer, cart.has_rumble);
    info.cgb_flag = cart.cgb_flag;
    info.cgb_support = cart.cgb_support;
    info.cartridge_type = cart.type;
    info.rom_size_bytes = (uint32_t)rom_size; /* validated <= 8 MiB */
    info.ram_size_bytes = (uint32_t)cart.ram_size;
    info_store(out_info, &info);
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=host-api */
gbb_error gbb_get_info(const gbb_instance *instance, gbb_info *out_info) {
    if (instance == NULL || out_info == NULL || out_info->struct_size < GBB_INFO_SIZE_V1)
        return GBB_INVALID_ARGUMENT;
    gbb_info info = {0};
    info.profile = instance->profile;
    if (instance->loaded) {
        info.mode = instance->exec_mode;
        info.flags = info_flags(model_is_dmg(instance), instance->cgb_support,
                                instance->cart.has_battery, instance->cart.has_timer,
                                instance->cart.has_rumble);
        info.cgb_flag = instance->cgb_flag;
        info.cgb_support = instance->cgb_support;
        info.cartridge_type = instance->cartridge_type;
        info.rom_size_bytes = (uint32_t)instance->rom_size;
        info.ram_size_bytes = (uint32_t)instance->cartridge_ram_size;
    }
    info_store(out_info, &info);
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=host-api */
gbb_error gbb_get_input_clock(const gbb_instance *instance, gbb_input_clock *out) {
    if (instance == NULL || out == NULL || out->struct_size < GBB_INPUT_CLOCK_SIZE_V1)
        return GBB_INVALID_ARGUMENT;
    /* The admission cursor gbb_queue_events computes as `previous`: the last queued event's time,
     * or the instance time when nothing is queued. */
    uint64_t last = instance->time_half_dots;
    if (instance->input_event_count != 0)
        last = instance->input_events[instance->input_event_count - 1].at_half_dots;
    /* Field by field, never a struct copy: the caller's struct may be larger than V1. */
    out->queued_count = (uint32_t)instance->input_event_count; /* at most GBB_INPUT_EVENT_CAPACITY */
    out->now_half_dots = instance->time_half_dots;
    out->last_queued_half_dots = last;
    out->struct_size = GBB_INPUT_CLOCK_SIZE_V1;
    return GBB_OK;
}

/* A timer cartridge is battery-backed even when it has no RAM ($0F): its image
 * is the RTC block alone. */
/* MODEL: BOTH GATE-00 basis=cartridge-side */
static int has_battery_image(const gbb_instance *instance) {
    return instance != NULL && instance->loaded && instance->cart.has_battery &&
           (instance->cartridge_ram_size != 0u || instance->cart.has_timer);
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
static size_t battery_image_size(const gbb_instance *instance) {
    return instance->cartridge_ram_size +
           (instance->cart.has_timer ? (size_t)GBB_RTC_BLOCK_SIZE : 0u);
}

/* RTC block v1 (D-16), written field by field so no struct layout leaks:
 *   0-3 "GBRT", 4 version, 5-8 sub (u32 LE), 9-13 live S M H DL DH,
 *   14-18 latched S M H DL DH, 19 latch_prev, 20 reserved zero. */
/* MODEL: BOTH GATE-00 basis=cartridge-side */
static void rtc_block_write(const cart_state *c, uint8_t out[GBB_RTC_BLOCK_SIZE]) {
    out[0] = 'G'; out[1] = 'B'; out[2] = 'R'; out[3] = 'T';
    out[4] = 1u;
    out[5] = (uint8_t)(c->rtc_sub & 0xFFu);
    out[6] = (uint8_t)((c->rtc_sub >> 8) & 0xFFu);
    out[7] = (uint8_t)((c->rtc_sub >> 16) & 0xFFu);
    out[8] = (uint8_t)((c->rtc_sub >> 24) & 0xFFu);
    out[9] = c->rtc_s; out[10] = c->rtc_m; out[11] = c->rtc_h;
    out[12] = c->rtc_dl; out[13] = c->rtc_dh;
    for (unsigned i = 0u; i < 5u; ++i) out[14u + i] = c->rtc_l[i];
    out[19] = c->rtc_latch_prev;
    out[20] = 0u;
}

/* Validates every field before storing any of them; out is written only on
 * success. Out-of-range-but-legal values (S = 63, H = 31) are accepted because
 * a guest can store them. */
/* MODEL: BOTH GATE-00 basis=cartridge-side */
static gbb_error rtc_block_parse(const uint8_t in[GBB_RTC_BLOCK_SIZE], cart_state *out) {
    if (in[0] != 'G' || in[1] != 'B' || in[2] != 'R' || in[3] != 'T') return GBB_INVALID_ARGUMENT;
    if (in[4] != 1u) return GBB_INVALID_ARGUMENT;
    const uint32_t sub = (uint32_t)in[5] | ((uint32_t)in[6] << 8) |
                         ((uint32_t)in[7] << 16) | ((uint32_t)in[8] << 24);
    if (sub > RTC_SUB_MASK) return GBB_INVALID_ARGUMENT;
    for (unsigned copy = 0u; copy < 2u; ++copy) {
        const uint8_t *r = in + 9u + copy * 5u;
        if (r[0] > 0x3Fu || r[1] > 0x3Fu || r[2] > 0x1Fu) return GBB_INVALID_ARGUMENT;
        if ((r[4] & 0x3Eu) != 0u) return GBB_INVALID_ARGUMENT;
    }
    if (in[20] != 0u) return GBB_INVALID_ARGUMENT;
    out->rtc_sub = sub;
    out->rtc_s = in[9]; out->rtc_m = in[10]; out->rtc_h = in[11];
    out->rtc_dl = in[12]; out->rtc_dh = in[13];
    for (unsigned i = 0u; i < 5u; ++i) out->rtc_l[i] = in[14u + i];
    out->rtc_latch_prev = in[19];
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
static int rtc_fields_equal(const cart_state *a, const cart_state *b) {
    return a->rtc_sub == b->rtc_sub && a->rtc_s == b->rtc_s && a->rtc_m == b->rtc_m &&
           a->rtc_h == b->rtc_h && a->rtc_dl == b->rtc_dl && a->rtc_dh == b->rtc_dh &&
           memcmp(a->rtc_l, b->rtc_l, 5u) == 0 && a->rtc_latch_prev == b->rtc_latch_prev;
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
gbb_error gbb_battery_size(const gbb_instance *instance, size_t *out_size) {
    if (instance == NULL || out_size == NULL) return GBB_INVALID_ARGUMENT;
    if (!has_battery_image(instance)) return GBB_NO_BATTERY;
    *out_size = battery_image_size(instance);
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
gbb_error gbb_copy_battery(const gbb_instance *instance, uint8_t *out_bytes,
                           size_t capacity_bytes) {
    if (instance == NULL || out_bytes == NULL) return GBB_INVALID_ARGUMENT;
    if (!has_battery_image(instance)) return GBB_NO_BATTERY;
    if (capacity_bytes < battery_image_size(instance)) return GBB_BUFFER_TOO_SMALL;
    if (instance->cartridge_ram_size != 0u)
        memcpy(out_bytes, instance->cartridge_ram, instance->cartridge_ram_size);
    if (instance->cart.has_timer) {
        /* Project the clock to now on a local copy; the instance stays const. */
        cart_state projected = instance->cart;
        rtc_sync(&projected, instance->time_half_dots);
        rtc_block_write(&projected, out_bytes + instance->cartridge_ram_size);
    }
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
gbb_error gbb_import_battery(gbb_instance *instance, const uint8_t *bytes,
                             size_t size_bytes) {
    if (instance == NULL || bytes == NULL) return GBB_INVALID_ARGUMENT;
    if (!has_battery_image(instance)) return GBB_NO_BATTERY;
    if (size_bytes != battery_image_size(instance)) return GBB_BATTERY_SIZE_MISMATCH;
    const size_t ram_size = instance->cartridge_ram_size;
    /* Parse the clock into a local first so a bad block changes nothing. */
    cart_state parsed = instance->cart;
    if (instance->cart.has_timer) {
        const gbb_error block = rtc_block_parse(bytes + ram_size, &parsed);
        if (block != GBB_OK) return block;
    }
    int changed = 0;
    if (ram_size != 0u) {
        if (instance->cart.kind == CART_MBC2) {
            /* Normalise to the canonical 0xF0 | nibble image and compare first, so
             * an unchanged image is a no-op and the input is never written. */
            for (size_t i = 0u; i < ram_size; ++i)
                if (instance->cartridge_ram[i] != (uint8_t)(0xF0u | (bytes[i] & 0x0Fu)))
                    changed = 1;
            if (changed)
                for (size_t i = 0u; i < ram_size; ++i)
                    instance->cartridge_ram[i] = (uint8_t)(0xF0u | (bytes[i] & 0x0Fu));
        } else if (memcmp(instance->cartridge_ram, bytes, ram_size) != 0) {
            memcpy(instance->cartridge_ram, bytes, ram_size);
            changed = 1;
        }
    }
    if (instance->cart.has_timer) {
        /* Compare against the live clock projected to now, so re-importing an
         * image just exported at this emulated time is not a change. The import
         * itself never advances the clock: the anchor becomes now. */
        cart_state live = instance->cart;
        rtc_sync(&live, instance->time_half_dots);
        if (!rtc_fields_equal(&live, &parsed)) changed = 1;
        instance->cart.rtc_sub = parsed.rtc_sub;
        instance->cart.rtc_s = parsed.rtc_s;
        instance->cart.rtc_m = parsed.rtc_m;
        instance->cart.rtc_h = parsed.rtc_h;
        instance->cart.rtc_dl = parsed.rtc_dl;
        instance->cart.rtc_dh = parsed.rtc_dh;
        memcpy(instance->cart.rtc_l, parsed.rtc_l, 5u);
        instance->cart.rtc_latch_prev = parsed.rtc_latch_prev;
        instance->cart.rtc_synced_at = instance->time_half_dots;
    }
    if (changed && instance->battery_generation != UINT64_MAX)
        ++instance->battery_generation;
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
gbb_error gbb_battery_generation(const gbb_instance *instance,
                                 uint64_t *out_generation) {
    if (instance == NULL || out_generation == NULL) return GBB_INVALID_ARGUMENT;
    if (!has_battery_image(instance)) return GBB_NO_BATTERY;
    *out_generation = instance->battery_generation;
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
gbb_error gbb_rtc_catch_up(gbb_instance *instance, int64_t elapsed_seconds) {
    if (instance == NULL) return GBB_INVALID_ARGUMENT;
    if (!instance->loaded || !instance->cart.has_timer) return GBB_NO_RTC;
    if (elapsed_seconds < 0) return GBB_INVALID_ARGUMENT;
    if (elapsed_seconds == 0) return GBB_OK;
    cart_state *c = &instance->cart;
    rtc_sync(c, instance->time_half_dots);
    if (c->rtc_dh & 0x40u) return GBB_OK; /* halted: the delta is ignored */
    const cart_state before = *c;
    rtc_add_seconds(c, (uint64_t)elapsed_seconds);
    if (!rtc_fields_equal(&before, c) && c->has_battery &&
        instance->battery_generation != UINT64_MAX)
        ++instance->battery_generation;
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis=cartridge-side */
gbb_error gbb_rumble_state(const gbb_instance *instance, uint8_t *out_on,
                           uint64_t *out_changes) {
    if (instance == NULL || out_on == NULL || out_changes == NULL)
        return GBB_INVALID_ARGUMENT;
    if (!instance->loaded || !instance->cart.has_rumble) return GBB_NO_RUMBLE;
    *out_on = instance->cart.rumble_on;
    *out_changes = instance->cart.rumble_changes;
    return GBB_OK;
}

typedef struct { uint8_t size; uint8_t ticks; int supported; } decoded;

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static int is_unused_opcode(uint8_t op) {
    return op == 0xD3 || op == 0xDB || op == 0xDD || op == 0xE3 || op == 0xE4 ||
           op == 0xEB || op == 0xEC || op == 0xED || op == 0xF4 || op == 0xFC || op == 0xFD;
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static int condition_true(const gbb_instance *m, unsigned condition) {
    switch (condition & 3u) {
        case 0: return (m->f & 0x80) == 0;
        case 1: return (m->f & 0x80) != 0;
        case 2: return (m->f & 0x10) == 0;
        default: return (m->f & 0x10) != 0;
    }
}

/* MODEL: BOTH GATE-00 basis="CGB speed selection is gated at execution" */
static int stop_case(const gbb_instance *m) {
    /* MODEL: CGB_ONLY GATE-84 GUARD=key1_armed -- armed CGB STOP selects the switch decision table */
    if (!model_is_cgb(m) || m->exec_mode != GBB_MODE_CGB || !(m->key1_armed & 1u)) /* P12-M8 */
        return 0;
    /* MODEL: UNKNOWN GATE-85 expected-failure:speed-switch-held-button-oracle-only -- armed held-button STOP follows the SameBoy decision */
    const int held = (joypad_value(m) & 0x0Fu) != 0x0Fu; /* P12-M19 */
    /* MODEL: UNKNOWN GATE-86 expected-failure:speed-switch-pending-irq-oracle-only -- pending-IRQ switch and STOP length interpretation is not independently pinned */
    const int pending = (m->ie & m->interrupt_flags & 0x1Fu) != 0; /* P12-M20 */
    return held ? (pending ? 2 : 1) : (pending ? 3 : 4);
}

/* MODEL: BOTH GATE-00 basis="STOP with a selected button held, and the stopped wake, read the same joypad lines on both models" */
static int stop_button_held(const gbb_instance *m) {
    return (joypad_value(m) & 0x0Fu) != 0x0Fu;
}

/* STOP on the DMG, compatibility and unarmed paths: a held selected button
 * means the CPU does not stop (software choice, matches the armed table). */
/* MODEL: BOTH GATE-00 basis="held-button STOP decision shared by the DMG, compat and unarmed paths" */
static void stop_plain(gbb_instance *m, uint16_t pc) {
    if (!stop_button_held(m)) { m->pc=(uint16_t)(pc+2u); m->stopped=1u; return; }
    if ((m->ie & m->interrupt_flags & 0x1Fu) != 0) { m->pc=(uint16_t)(pc+1u); return; }
    m->pc=(uint16_t)(pc+2u); m->halted=1u;
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static decoded decode(const gbb_instance *m) {
    uint8_t op = read8(m, m->pc);
    /* MODEL: BOTH GATE-60 basis="no SM83 opcode difference" -- illegal-opcode decode is identical on DMG and CGB */
    if (is_unused_opcode(op)) return (decoded){1, 0, 0};
    if (op == 0xCB) {
        uint8_t extension = instruction_byte(m, m->pc, 1);
        unsigned group = extension >> 6;
        unsigned target = extension & 7u;
        uint8_t ticks = target == 6u ? (uint8_t)(group == 1u ? 24u : 32u) : 16u;
        return (decoded){2, ticks, 1};
    }
    if ((op & 0xC7u) == 0x06u) return (decoded){2, (uint8_t)(((op >> 3) & 7u) == 6u ? 24 : 16), 1};
    if ((op & 0xCFu) == 0x01u) return (decoded){3, 24, 1};
    if ((op & 0xCFu) == 0x03u || (op & 0xCFu) == 0x0Bu || (op & 0xCFu) == 0x09u) return (decoded){1, 16, 1};
    if ((op & 0xC7u) == 0x04u || (op & 0xC7u) == 0x05u) return (decoded){1, (uint8_t)(((op >> 3) & 7u) == 6u ? 24 : 8), 1};
    if (op >= 0x40 && op <= 0x7F) return (decoded){1, (uint8_t)((op == 0x76 || ((op & 7u) != 6u && ((op >> 3) & 7u) != 6u)) ? 8 : 16), 1};
    if (op >= 0x80 && op <= 0xBF) return (decoded){1, (uint8_t)((op & 7u) == 6u ? 16 : 8), 1};
    if ((op & 0xE7u) == 0x20u) return (decoded){2, (uint8_t)(condition_true(m, (op >> 3) & 3u) ? 24 : 16), 1};
    if ((op & 0xE7u) == 0xC0u) return (decoded){1, (uint8_t)(condition_true(m, (op >> 3) & 3u) ? 40 : 16), 1};
    if ((op & 0xE7u) == 0xC2u) return (decoded){3, (uint8_t)(condition_true(m, (op >> 3) & 3u) ? 32 : 24), 1};
    if ((op & 0xE7u) == 0xC4u) return (decoded){3, (uint8_t)(condition_true(m, (op >> 3) & 3u) ? 48 : 24), 1};
    if ((op & 0xCFu) == 0xC1u) return (decoded){1, (uint8_t)(op == 0xF1 ? 24 : 24), 1};
    if ((op & 0xCFu) == 0xC5u) return (decoded){1, 32, 1};
    if ((op & 0xC7u) == 0xC6u) return (decoded){2, 16, 1};
    if ((op & 0xC7u) == 0xC7u) return (decoded){1, 32, 1};
    switch (op) {
        case 0x00: case 0x07: case 0x0F: case 0x17: case 0x1F:
        case 0x27: case 0x2F: case 0x37: case 0x3F: case 0x76: case 0xC9:
        case 0xD9: case 0xE9: case 0xF3: case 0xFB:
            return (decoded){1, (uint8_t)((op == 0xC9 || op == 0xD9) ? 32 : 8), 1};
        case 0x10: {
            const int selected = stop_case(m);
            return (decoded){(uint8_t)((selected == 2 || selected == 3) ? 1u : 2u),
                (uint8_t)((selected == 3 || selected == 4) /* P12-M29 */
                ? GBB_STOP_SWITCH_COST_HALF_DOTS : 8u), 1};
        }
        case 0x08: return (decoded){3, 40, 1};
        case 0x18: return (decoded){2, 24, 1};
        case 0x02: case 0x0A: case 0x12: case 0x1A:
        case 0x22: case 0x2A: case 0x32: case 0x3A: return (decoded){1, 16, 1};
        case 0xC3: return (decoded){3, 32, 1};
        case 0xCD: return (decoded){3, 48, 1};
        case 0xE0: case 0xF0: return (decoded){2, 24, 1};
        case 0xE2: case 0xF2: return (decoded){1, 16, 1};
        case 0xE8: return (decoded){2, 48, 1};
        case 0xEA: case 0xFA: return (decoded){3, 32, 1};
        case 0xF8: return (decoded){2, 24, 1};
        case 0xF9: return (decoded){1, 16, 1};
        default: return (decoded){1, 8, 1};
    }
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static uint8_t instruction_cost(const gbb_instance *m, decoded d) {
    return (uint8_t)(d.ticks >> m->double_speed); /* P12-M18 */ /* instruction-cost */
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static uint16_t pair_value(const gbb_instance *m, unsigned pair) {
    switch (pair & 3u) {
        case 0: return (uint16_t)(((uint16_t)m->b << 8) | m->c);
        case 1: return (uint16_t)(((uint16_t)m->d << 8) | m->e);
        case 2: return hl(m);
        default: return m->sp;
    }
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static int instruction_reads_supported(gbb_instance *m, decoded d, uint8_t op) {
    /* Address checks have no bus phases or side effects. Every byte is checked
     * before an instruction can change registers, RAM, devices or outputs. */
    for (unsigned i = 0; i < d.size; ++i)
        if (!read_supported(m, instruction_address(m, m->pc, i))) return 0;

    if (op == 0xCB)
        return (instruction_byte(m, m->pc, 1) & 7u) != 6u || read_supported(m, hl(m));
    if ((op >= 0x40 && op <= 0x7F && op != 0x76 && (op & 7u) == 6u) ||
        (op >= 0x80 && op <= 0xBF && (op & 7u) == 6u) ||
        (((op & 0xC7u) == 0x04u || (op & 0xC7u) == 0x05u) && ((op >> 3) & 7u) == 6u) ||
        op == 0x2A || op == 0x3A)
        return read_supported(m, hl(m));

    if ((op & 0xCFu) == 0xC1u || op == 0xC9 || op == 0xD9 ||
        ((op & 0xE7u) == 0xC0u && condition_true(m, (op >> 3) & 3u)))
        return read_supported(m, m->sp) && read_supported(m, (uint16_t)(m->sp + 1u));

    switch (op) {
        case 0x0A: return read_supported(m, pair_value(m, 0));
        case 0x1A: return read_supported(m, pair_value(m, 1));
        case 0xF0: return read_supported(m, (uint16_t)(0xFF00u + instruction_byte(m, m->pc, 1)));
        case 0xF2: return read_supported(m, (uint16_t)(0xFF00u + m->c));
        case 0xFA: {
            uint16_t address = (uint16_t)(instruction_byte(m, m->pc, 1) |
                               ((uint16_t)instruction_byte(m, m->pc, 2) << 8));
            return read_supported(m, address);
        }
        default: return 1; /* Writes to absent ROM-only regions remain ignored. */
    }
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static void set_pair(gbb_instance *m, unsigned pair, uint16_t value) {
    switch (pair & 3u) {
        case 0: m->b=(uint8_t)(value>>8); m->c=(uint8_t)value; break;
        case 1: m->d=(uint8_t)(value>>8); m->e=(uint8_t)value; break;
        case 2: set_hl(m,value); break;
        default: m->sp=value; break;
    }
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static uint16_t stack_pair(const gbb_instance *m, unsigned pair) {
    return pair == 3 ? (uint16_t)(((uint16_t)m->a << 8) | m->f) : pair_value(m,pair);
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static void set_stack_pair(gbb_instance *m, unsigned pair, uint16_t value) {
    if (pair == 3) { m->a=(uint8_t)(value>>8); m->f=(uint8_t)(value&0xF0u); }
    else set_pair(m,pair,value);
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static uint8_t get_reg(gbb_instance *m, unsigned reg, uint64_t offset) {
    switch (reg & 7u) {
        case 0: return m->b; case 1: return m->c; case 2: return m->d; case 3: return m->e;
        case 4: return m->h; case 5: return m->l; case 6: return bus_read(m,hl(m),offset); default: return m->a;
    }
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static void set_reg(gbb_instance *m, unsigned reg, uint8_t value, uint64_t offset) {
    switch (reg & 7u) {
        case 0: m->b=value; break; case 1: m->c=value; break; case 2: m->d=value; break; case 3: m->e=value; break;
        case 4: m->h=value; break; case 5: m->l=value; break; case 6: bus_write(m,hl(m),value,offset); break; default: m->a=value; break;
    }
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static void execute_cb(gbb_instance *m, uint16_t pc, uint8_t extension) {
    unsigned group = extension >> 6;
    unsigned operation = (extension >> 3) & 7u;
    unsigned target = extension & 7u;
    uint8_t value = get_reg(m, target, 16);
    if (group == 0u) {
        uint8_t carry_in = (uint8_t)((m->f & 0x10u) != 0);
        uint8_t carry_out = 0;
        switch (operation) {
            case 0: carry_out = (uint8_t)(value >> 7); value = (uint8_t)((value << 1) | carry_out); break;
            case 1: carry_out = (uint8_t)(value & 1u); value = (uint8_t)((value >> 1) | (carry_out << 7)); break;
            case 2: { uint8_t out = (uint8_t)(value >> 7); value = (uint8_t)((value << 1) | carry_in); carry_out = out; break; }
            case 3: { uint8_t out = (uint8_t)(value & 1u); value = (uint8_t)((value >> 1) | (carry_in << 7)); carry_out = out; break; }
            case 4: carry_out = (uint8_t)(value >> 7); value = (uint8_t)(value << 1); break;
            case 5: carry_out = (uint8_t)(value & 1u); value = (uint8_t)((value >> 1) | (value & 0x80u)); break;
            case 6: value = (uint8_t)((value << 4) | (value >> 4)); break;
            default: carry_out = (uint8_t)(value & 1u); value = (uint8_t)(value >> 1); break;
        }
        m->f = (uint8_t)((value == 0 ? 0x80u : 0u) | (carry_out ? 0x10u : 0u));
        set_reg(m, target, value, 24);
    } else if (group == 1u) {
        unsigned bit = operation;
        uint8_t carry = (uint8_t)(m->f & 0x10u);
        m->f = (uint8_t)(carry | 0x20u | ((value & (uint8_t)(1u << bit)) == 0 ? 0x80u : 0));
    } else if (group == 2u) {
        value = (uint8_t)(value & (uint8_t)~(1u << operation));
        set_reg(m, target, value, 24);
    } else {
        value = (uint8_t)(value | (uint8_t)(1u << operation));
        set_reg(m, target, value, 24);
    }
    m->pc = (uint16_t)(pc + 2u);
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static uint8_t add8(gbb_instance *m, uint8_t lhs, uint8_t rhs, unsigned carry) {
    unsigned sum=(unsigned)lhs+(unsigned)rhs+carry; uint8_t result=(uint8_t)sum;
    m->f=(uint8_t)((result==0?0x80:0)|(((lhs&15u)+(rhs&15u)+carry>15u)?0x20:0)|(sum>255u?0x10:0)); return result;
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static uint8_t sub8(gbb_instance *m, uint8_t lhs, uint8_t rhs, unsigned carry) {
    unsigned sub=(unsigned)rhs+carry; uint8_t result=(uint8_t)((unsigned)lhs-sub);
    m->f=(uint8_t)(0x40|(result==0?0x80:0)|((lhs&15u)<((rhs&15u)+carry)?0x20:0)|((unsigned)lhs<sub?0x10:0)); return result;
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static void alu(gbb_instance *m, unsigned operation, uint8_t value) {
    switch (operation & 7u) {
        case 0: m->a=add8(m,m->a,value,0); break;
        case 1: m->a=add8(m,m->a,value,(m->f&0x10u)!=0); break;
        case 2: m->a=sub8(m,m->a,value,0); break;
        case 3: m->a=sub8(m,m->a,value,(m->f&0x10u)!=0); break;
        case 4: m->a&=value; m->f=(uint8_t)((m->a==0?0x80:0)|0x20); break;
        case 5: m->a^=value; m->f=(uint8_t)(m->a==0?0x80:0); break;
        case 6: m->a|=value; m->f=(uint8_t)(m->a==0?0x80:0); break;
        default: (void)sub8(m,m->a,value,0); break;
    }
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static void push16(gbb_instance *m, uint16_t value, uint64_t high_time, uint64_t low_time) {
    --m->sp; bus_write(m,m->sp,(uint8_t)(value>>8),high_time);
    --m->sp; bus_write(m,m->sp,(uint8_t)value,low_time);
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static uint16_t pop16(gbb_instance *m, uint64_t low_time, uint64_t high_time) {
    uint8_t lo=bus_read(m,m->sp,low_time); ++m->sp;
    uint8_t hi=bus_read(m,m->sp,high_time); ++m->sp;
    return (uint16_t)(lo | ((uint16_t)hi<<8));
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static void execute(gbb_instance *m, uint8_t cost) {
    uint16_t pc=m->pc; uint8_t op=read8(m,pc); uint64_t base=0;
    if (op>=0x40 && op<=0x7F) {
        /* MODEL: BOTH GATE-61 basis="no SM83 opcode difference" -- HALT and the halt bug */
        if (op==0x76) {
            if (!m->ime && pending_interrupt(m) < 5) m->halt_bug=1;
            else m->halted=1;
            m->pc=(uint16_t)(pc+1);
        }
        else { uint8_t value=get_reg(m,op&7u,8); set_reg(m,(op>>3)&7u,value,16); m->pc=(uint16_t)(pc+1); }
    } else if (op>=0x80 && op<=0xBF) {
        uint8_t value=get_reg(m,op&7u,8); alu(m,(op>>3)&7u,value); m->pc=(uint16_t)(pc+1);
    } else if ((op&0xC7u)==0x04u || (op&0xC7u)==0x05u) {
        unsigned reg=(op>>3)&7u; uint8_t old=get_reg(m,reg,8); uint8_t carry=(uint8_t)(m->f&0x10u);
        uint8_t value=(op&1u)?(uint8_t)(old-1u):(uint8_t)(old+1u);
        if (op&1u) m->f=(uint8_t)(carry|0x40u|(value==0?0x80:0)|((old&15u)==0?0x20:0));
        else m->f=(uint8_t)(carry|(value==0?0x80:0)|((old&15u)==15u?0x20:0));
        set_reg(m,reg,value,16); m->pc=(uint16_t)(pc+1);
    } else if ((op&0xC7u)==0x06u) {
        uint8_t value=instruction_byte(m,pc,1); set_reg(m,(op>>3)&7u,value,16); m->pc=(uint16_t)(pc+2);
    } else if ((op&0xCFu)==0x01u) {
        uint16_t value=(uint16_t)(instruction_byte(m,pc,1)|((uint16_t)instruction_byte(m,pc,2)<<8)); set_pair(m,(op>>4)&3u,value); m->pc=(uint16_t)(pc+3);
    } else if ((op&0xCFu)==0x03u || (op&0xCFu)==0x0Bu) {
        unsigned pair=(op>>4)&3u; uint16_t value=pair_value(m,pair); set_pair(m,pair,(uint16_t)(value+((op&8u)?-1:1))); m->pc=(uint16_t)(pc+1);
    } else if ((op&0xCFu)==0x09u) {
        uint16_t lhs=hl(m), rhs=pair_value(m,(op>>4)&3u); uint32_t sum=(uint32_t)lhs+rhs;
        m->f=(uint8_t)((m->f&0x80u)|(((lhs&0xFFFu)+(rhs&0xFFFu)>0xFFFu)?0x20u:0)|(sum>0xFFFFu?0x10u:0)); set_hl(m,(uint16_t)sum); m->pc=(uint16_t)(pc+1);
    } else if ((op&0xE7u)==0x20u) {
        int8_t offset=(int8_t)instruction_byte(m,pc,1); m->pc=(uint16_t)(pc+2); if(condition_true(m,(op>>3)&3u)) m->pc=(uint16_t)(m->pc+offset);
    } else if (op==0x18) { m->pc=(uint16_t)(pc+2+(int8_t)instruction_byte(m,pc,1)); }
    else if ((op&0xE7u)==0xC2u) { uint16_t dst=(uint16_t)(instruction_byte(m,pc,1)|((uint16_t)instruction_byte(m,pc,2)<<8)); m->pc=condition_true(m,(op>>3)&3u)?dst:(uint16_t)(pc+3); }
    else if (op==0xC3) m->pc=(uint16_t)(instruction_byte(m,pc,1)|((uint16_t)instruction_byte(m,pc,2)<<8));
    else if ((op&0xE7u)==0xC4u || op==0xCD) {
        uint16_t dst=(uint16_t)(instruction_byte(m,pc,1)|((uint16_t)instruction_byte(m,pc,2)<<8)); int take=op==0xCD||condition_true(m,(op>>3)&3u);
        if(take){ push16(m,(uint16_t)(pc+3u-(m->halt_bug?1u:0u)),32,40); m->pc=dst; } else m->pc=(uint16_t)(pc+3);
    } else if ((op&0xE7u)==0xC0u || op==0xC9 || op==0xD9) {
        int take=op==0xC9||op==0xD9||condition_true(m,(op>>3)&3u);
        if(take){
            uint64_t low_phase = op == 0xC9 || op == 0xD9 ? 8u : 16u;
            m->pc=pop16(m,low_phase,low_phase+8u);
            if (op == 0xD9) { m->ime=1; m->ime_delay=0; }
        } else m->pc=(uint16_t)(pc+1);
    } else if ((op&0xCFu)==0xC1u) { set_stack_pair(m,(op>>4)&3u,pop16(m,8,16)); m->pc=(uint16_t)(pc+1); }
    else if ((op&0xCFu)==0xC5u) { push16(m,stack_pair(m,(op>>4)&3u),16,24); m->pc=(uint16_t)(pc+1); }
    else if ((op&0xC7u)==0xC6u) { uint8_t value=instruction_byte(m,pc,1); alu(m,(op>>3)&7u,value); m->pc=(uint16_t)(pc+2); }
    else if ((op&0xC7u)==0xC7u) { push16(m,(uint16_t)(pc+(m->halt_bug?0u:1u)),16,24); m->pc=(uint16_t)(op&0x38u); }
    else {
        switch(op) {
            case 0x00: m->pc++; break;
            case 0x02: bus_write(m,pair_value(m,0),m->a,8); m->pc++; break;
            case 0x0A: m->a=bus_read(m,pair_value(m,0),8); m->pc++; break;
            case 0x12: bus_write(m,pair_value(m,1),m->a,8); m->pc++; break;
            case 0x1A: m->a=bus_read(m,pair_value(m,1),8); m->pc++; break;
            case 0x22: bus_write(m,hl(m),m->a,8); set_hl(m,(uint16_t)(hl(m)+1)); m->pc++; break;
            case 0x2A: m->a=bus_read(m,hl(m),8); set_hl(m,(uint16_t)(hl(m)+1)); m->pc++; break;
            case 0x32: bus_write(m,hl(m),m->a,8); set_hl(m,(uint16_t)(hl(m)-1)); m->pc++; break;
            case 0x3A: m->a=bus_read(m,hl(m),8); set_hl(m,(uint16_t)(hl(m)-1)); m->pc++; break;
            case 0x08: { uint16_t addr=(uint16_t)(instruction_byte(m,pc,1)|((uint16_t)instruction_byte(m,pc,2)<<8)); bus_write(m,addr,(uint8_t)m->sp,24); bus_write(m,(uint16_t)(addr+1),(uint8_t)(m->sp>>8),32); m->pc+=3; break; }
            /* MODEL: UNKNOWN GATE-62 research:14 -- STOP on the DMG, compat and unarmed paths */
            case 0x10:
                /* MODEL: CGB_ONLY GATE-74 GUARD=model_is_cgb -- CGB mode STOP with KEY1 armed takes the implemented speed-switch path (D-01/D-23) */
                if (!model_is_cgb(m)) { stop_plain(m, pc); break; }
                switch (stop_case(m)) { /* P12-M33 */
                case 1: m->pc = (uint16_t)(pc + 2u); m->halted = 1u; break;
                case 2: m->pc = (uint16_t)(pc + 1u); break;
                case 3: m->pc = (uint16_t)(pc + 1u); m->stop_switch_pending = 3u; break;
                case 4:
                    m->pc = (uint16_t)(pc + 2u);
                    m->stop_switch_pending = 4u; /* P12-M33 */
                    break;
                default: stop_plain(m, pc); break;
                }
                break; /* P12-M34: STOP must not execute RLCA. */
            case 0x07: { uint8_t c=(uint8_t)(m->a>>7); m->a=(uint8_t)((m->a<<1)|c); m->f=c?0x10:0; m->pc++; break; }
            case 0x0F: { uint8_t c=(uint8_t)(m->a&1); m->a=(uint8_t)((m->a>>1)|(c<<7)); m->f=c?0x10:0; m->pc++; break; }
            case 0x17: { uint8_t c=(uint8_t)(m->a>>7), old=(uint8_t)((m->f>>4)&1); m->a=(uint8_t)((m->a<<1)|old); m->f=c?0x10:0; m->pc++; break; }
            case 0x1F: { uint8_t c=(uint8_t)(m->a&1), old=(uint8_t)((m->f>>4)&1); m->a=(uint8_t)((m->a>>1)|(old<<7)); m->f=c?0x10:0; m->pc++; break; }
            case 0x27: { uint8_t correction=0; int carry=(m->f&0x10u)!=0; if((m->f&0x40u)==0){if((m->f&0x20u)||(m->a&15u)>9) correction|=6; if(carry||m->a>0x99){correction|=0x60;carry=1;} m->a=(uint8_t)(m->a+correction);}else{if(m->f&0x20u)correction|=6;if(carry)correction|=0x60;m->a=(uint8_t)(m->a-correction);} m->f=(uint8_t)((m->f&0x40u)|(m->a==0?0x80u:0)|(carry?0x10u:0));m->pc++;break; }
            case 0x2F: m->a=(uint8_t)~m->a; m->f=(uint8_t)((m->f&0x90u)|0x60u); m->pc++; break;
            case 0x37: m->f=(uint8_t)((m->f&0x80u)|0x10u); m->pc++; break;
            case 0x3F: m->f=(uint8_t)((m->f&0x80u)|((m->f&0x10u)?0:0x10u)); m->pc++; break;
            case 0xE0: bus_write(m,(uint16_t)(0xFF00u+instruction_byte(m,pc,1)),m->a,16); m->pc+=2; break;
            case 0xE2: bus_write(m,(uint16_t)(0xFF00u+m->c),m->a,8); m->pc++; break;
            case 0xF0: m->a=bus_read(m,(uint16_t)(0xFF00u+instruction_byte(m,pc,1)),16); m->pc+=2; break;
            case 0xF2: m->a=bus_read(m,(uint16_t)(0xFF00u+m->c),8); m->pc++; break;
            case 0xEA: { uint16_t addr=(uint16_t)(instruction_byte(m,pc,1)|((uint16_t)instruction_byte(m,pc,2)<<8)); bus_write(m,addr,m->a,24); m->pc+=3; break; }
            case 0xFA: { uint16_t addr=(uint16_t)(instruction_byte(m,pc,1)|((uint16_t)instruction_byte(m,pc,2)<<8)); m->a=bus_read(m,addr,24); m->pc+=3; break; }
            case 0xE8: case 0xF8: { uint8_t e=instruction_byte(m,pc,1); uint16_t old=m->sp; uint16_t value=(uint16_t)(old+(int8_t)e); uint8_t flags=(uint8_t)(((old&15u)+(e&15u)>15u?0x20u:0)|((old&255u)+e>255u?0x10u:0)); if(op==0xE8)m->sp=value;else set_hl(m,value);m->f=flags;m->pc+=2;break; }
            case 0xF9: m->sp=hl(m); m->pc++; break;
            case 0xE9: m->pc=hl(m); break;
            case 0xF3: m->ime=0; m->ime_delay=0; m->pc++; break;
            case 0xFB: if (m->ime_delay == 0) m->ime_delay=2; m->pc++; break;
            case 0xCB: {
                uint8_t extension = instruction_byte(m, pc, 1);
                execute_cb(m, pc, extension);
                break;
            }
            default: m->pc=(uint16_t)(pc+1); break;
        }
    }
    m->f &= 0xF0u;
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static unsigned pending_interrupt(const gbb_instance *m) {
    uint8_t pending = (uint8_t)(m->ie & m->interrupt_flags & 0x1Fu);
    for (unsigned bit = 0; bit < 5; ++bit) if (pending & (1u << bit)) return bit;
    return 5;
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static void enter_interrupt(gbb_instance *m, unsigned bit, uint16_t pushed_pc) {
    uint8_t mask = (uint8_t)(1u << bit);
    m->ime = 0;
    m->ime_delay = 0;
    /* Device deadlines at the acknowledge phase precede the IF bus write. */
    uint64_t acknowledge_target = 0u;
    if (!state_time_project(m->instruction_start_half_dots, 8u >> m->double_speed,
                            &acknowledge_target)) return;
    advance_devices_to(m, acknowledge_target);
    m->interrupt_flags = (uint8_t)(m->interrupt_flags & (uint8_t)~mask);
    observe_bus(m, 0, 0xFF0F, 2, (uint8_t)(0xE0u | m->interrupt_flags));
    /* MODEL: BOTH GATE-63 basis="no SM83 opcode difference" -- interrupt entry timing is a CPU trait */
    push16(m, pushed_pc, 16, 24);
    m->pc = (uint16_t)(0x0040u + bit * 8u);
    m->halted = 0;
    /* The halt bug's suppressed PC increment is compensated by the dispatch: the
     * HALT address is pushed, and the handler reads its bytes without the shift. */
    m->halt_bug = 0;
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static void save_trace(const gbb_instance *m, decoded d, gbb_trace_record *r) {
    memset(r, 0, sizeof(*r));
    r->time_half_dots = m->time_half_dots; r->pc = m->pc; r->opcode_size = d.size;
    for (uint8_t i = 0; i < d.size && i < 3; ++i) r->opcode[i] = instruction_byte(m, m->pc, i);
    r->a=m->a; r->f=m->f; r->b=m->b; r->c=m->c; r->d=m->d; r->e=m->e; r->h=m->h; r->l=m->l; r->sp=m->sp;
}

/* Private regression seam, like the bus observer: no guest execution or reads. */
/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
void gbb_test_cpu_snapshot(const gbb_instance *m, gbb_trace_record *record) {
    if (m != NULL && record != NULL) save_trace(m, (decoded){0, 0, 1}, record);
}

/* Private test seam: the address of the last refused read pre-flight or deferred/serial write.
 * Not public ABI; read only by tests. */
/* MODEL: BOTH GATE-00 basis="debug seam" */
uint16_t gbb_test_last_unsupported_address(const gbb_instance *m) {
    return m == NULL ? 0u : m->bus_unsupported_address;
}

/* Private test seam: exposes the disconnected FF56 latch for lifecycle checks, never public ABI. */
/* MODEL: BOTH GATE-00 basis="debug seam" */
uint8_t gbb_test_ir_latch(const gbb_instance *m) {
    return m == NULL ? 0u : m->ff56;
}

/* Private test seam, like gbb_test_cpu_snapshot: reports the effective banks, never public ABI. */
/* MODEL: BOTH GATE-00 basis="DMG pins wram_bank=1 and vram_bank=0" */
void gbb_test_bank_state(const gbb_instance *m, uint8_t *out_vram_bank, uint8_t *out_wram_bank) {
    if (m == NULL) return;
    if (out_vram_bank != NULL) *out_vram_bank = m->vram_bank;
    if (out_wram_bank != NULL) *out_wram_bank = m->wram_bank;
}

/* Private test seam for Phase 12 speed-switch state; NULL outputs are ignored. */
/* MODEL: BOTH GATE-00 basis="test seam reports private per-instance state" */
void gbb_test_speed_state(const gbb_instance *m, uint8_t *double_speed,
                          uint8_t *stall_kind, uint32_t *stall_half_dots,
                          uint8_t *key1_armed) {
    if (m == NULL) return;
    if (double_speed != NULL) *double_speed = m->double_speed;
    if (stall_kind != NULL) *stall_kind = m->cpu_stall_kind;
    if (stall_half_dots != NULL) *stall_half_dots = m->cpu_stall_half_dots;
    if (key1_armed != NULL) *key1_armed = m->key1_armed;
}

/* Private test seam: reports the exact per-instance master clock without advancing it. */
/* MODEL: BOTH GATE-00 basis="test seam reads the instance clock" */
uint64_t gbb_test_master_time_half_dots(const gbb_instance *m) {
    return m == NULL ? 0u : m->time_half_dots;
}

/* MODEL: BOTH GATE-00 basis="private test seam copies the complete opaque instance value" */
size_t gbb_test_instance_bytes_size(void) {
    return sizeof(gbb_instance);
}

/* MODEL: BOTH GATE-00 basis="bounded caller-owned test buffer; cartridge RAM is checked separately" */
gbb_error gbb_test_copy_instance_bytes(const gbb_instance *m, uint8_t *out_bytes,
                                       size_t capacity) {
    if (m == NULL || out_bytes == NULL || capacity != sizeof(*m))
        return GBB_INVALID_ARGUMENT;
    memcpy(out_bytes, m, sizeof(*m));
    return GBB_OK;
}

/* MODEL: BOTH GATE-00 basis="no SM83 opcode difference" */
static int halt_bug_keeps_control_target(const gbb_instance *m, uint8_t op) {
    if (op == 0xC3 || op == 0xC9 || op == 0xCD || op == 0xD9 || op == 0xE9 || (op & 0xC7u) == 0xC7u) return 1;
    if ((op & 0xE7u) == 0xC0u || (op & 0xE7u) == 0xC2u || (op & 0xE7u) == 0xC4u)
        return condition_true(m, (op >> 3) & 3u);
    return 0;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static int cpu_stalled(const gbb_instance *m) {
    return m->cpu_stall_kind != GBB_STALL_NONE;
}

/* MODEL: CGB_ONLY GATE-99 GUARD=model_is_cgb -- an accepted FF55 start reserves checked master-time headroom for its finite byte work */
static int hdma_start_headroom_available(const gbb_instance *m, uint8_t value,
                                         uint64_t operation_cost) {
    if (!model_is_cgb(m) || m->exec_mode != GBB_MODE_CGB ||
        m->hdma.mode == 2u || m->hdma.active ||
        (m->hdma.mode == 1u && (value & 0x80u) == 0u)) return 1;
    const uint64_t blocks = (uint64_t)(value & 0x7Fu) + 1u;
    if (blocks > (UINT64_MAX - operation_cost) / UINT64_C(64)) return 0;
    const uint64_t required = operation_cost + blocks * UINT64_C(64);
    /* GBB_HORIZON_GUARD: hdma-block-reservation */
    return state_time_fits(m->time_half_dots, required);
}

/* MODEL: BOTH GATE-00 basis="model-neutral function; see its branch gates" */
static int hdma_stack_push_headroom_available(const gbb_instance *m,
                                              uint16_t value,
                                              uint64_t operation_cost) {
    const uint16_t high_address = (uint16_t)(m->sp - 1u);
    const uint16_t low_address = (uint16_t)(m->sp - 2u);
    if (high_address == 0xFF55u &&
        !hdma_start_headroom_available(m, (uint8_t)(value >> 8), operation_cost)) return 0;
    if (low_address == 0xFF55u &&
        !hdma_start_headroom_available(m, (uint8_t)value, operation_cost)) return 0;
    return 1;
}

/* Resolve CPU stores to FF55 before their bus phases, so a rejected start
 * cannot partially change CPU state, another register, or output buffers. */
/* MODEL: BOTH GATE-00 basis="model-neutral function; see its branch gates" */
static int hdma_instruction_headroom_available(const gbb_instance *m,
                                               uint8_t opcode,
                                               uint64_t operation_cost) {
    uint16_t address = 0u;
    uint8_t value = 0u;
    int writes = 0;
    if (opcode == 0xE0u) {
        address = (uint16_t)(0xFF00u + instruction_byte(m, m->pc, 1u));
        value = m->a;
        writes = 1;
    } else if (opcode == 0xE2u) {
        address = (uint16_t)(0xFF00u + m->c);
        value = m->a;
        writes = 1;
    } else if (opcode == 0xEAu) {
        address = (uint16_t)(instruction_byte(m, m->pc, 1u) |
            ((uint16_t)instruction_byte(m, m->pc, 2u) << 8));
        value = m->a;
        writes = 1;
    } else if (opcode == 0x02u || opcode == 0x12u ||
               opcode == 0x22u || opcode == 0x32u) {
        address = opcode == 0x02u ? pair_value(m, 0u) :
                  opcode == 0x12u ? pair_value(m, 1u) : hl(m);
        value = m->a;
        writes = 1;
    } else if (opcode >= 0x70u && opcode <= 0x77u && opcode != 0x76u) {
        address = hl(m);
        value = get_reg((gbb_instance *)m, opcode & 7u, 0u);
        writes = 1;
    } else if (opcode == 0x36u && hl(m) == 0xFF55u) {
        address = hl(m);
        value = instruction_byte(m, m->pc, 1u);
        writes = 1;
    } else if (((opcode & 0xC7u) == 0x04u || (opcode & 0xC7u) == 0x05u) &&
               ((opcode >> 3) & 7u) == 6u && hl(m) == 0xFF55u) {
        address = hl(m);
        const uint8_t old = read8(m, address);
        value = (opcode & 1u) != 0u ? (uint8_t)(old - 1u) : (uint8_t)(old + 1u);
        writes = 1;
    } else if (opcode == 0xCBu) {
        const uint8_t extension = instruction_byte(m, m->pc, 1u);
        const unsigned group = extension >> 6;
        const unsigned operation = (extension >> 3) & 7u;
        if ((extension & 7u) == 6u && group != 1u && hl(m) == 0xFF55u) {
            address = hl(m);
            value = read8(m, address);
            if (group == 0u) {
                const uint8_t carry_in = (uint8_t)((m->f & 0x10u) != 0u);
                switch (operation) {
                case 0u: value = (uint8_t)((value << 1) | (value >> 7)); break;
                case 1u: value = (uint8_t)((value >> 1) | (value << 7)); break;
                case 2u: value = (uint8_t)((value << 1) | carry_in); break;
                case 3u: value = (uint8_t)((value >> 1) | (carry_in << 7)); break;
                case 4u: value = (uint8_t)(value << 1); break;
                case 5u: value = (uint8_t)((value >> 1) | (value & 0x80u)); break;
                case 6u: value = (uint8_t)((value << 4) | (value >> 4)); break;
                default: value = (uint8_t)(value >> 1); break;
                }
            } else if (group == 2u) {
                value = (uint8_t)(value & (uint8_t)~(1u << operation));
            } else {
                value = (uint8_t)(value | (uint8_t)(1u << operation));
            }
            writes = 1;
        }
    } else if (opcode == 0x08u) {
        address = (uint16_t)(instruction_byte(m, m->pc, 1u) |
            ((uint16_t)instruction_byte(m, m->pc, 2u) << 8));
        if (address == 0xFF55u)
            return hdma_start_headroom_available(m, (uint8_t)m->sp, operation_cost);
        if ((uint16_t)(address + 1u) == 0xFF55u)
            return hdma_start_headroom_available(m, (uint8_t)(m->sp >> 8), operation_cost);
    } else if ((opcode & 0xCFu) == 0xC5u) {
        return hdma_stack_push_headroom_available(m,
            stack_pair(m, (opcode >> 4) & 3u), operation_cost);
    } else if (opcode == 0xCDu ||
               ((opcode & 0xE7u) == 0xC4u && condition_true(m, (opcode >> 3) & 3u))) {
        const uint16_t pushed = (uint16_t)(m->pc + 3u - (m->halt_bug ? 1u : 0u));
        return hdma_stack_push_headroom_available(m, pushed, operation_cost);
    } else if ((opcode & 0xC7u) == 0xC7u) {
        const uint16_t pushed = (uint16_t)(m->pc + (m->halt_bug ? 0u : 1u));
        return hdma_stack_push_headroom_available(m, pushed, operation_cost);
    }
    if (!writes || address != 0xFF55u) return 1;
    return hdma_start_headroom_available(m, value, operation_cost);
}

/* MODEL: BOTH GATE-00 basis="normal-speed phase alignment is guarded and a no-op outside CGB mode" */
static void speed_switch_apply_realign(gbb_instance *m) {
    /* MODEL: UNKNOWN GATE-89 expected-failure:speed-switch-odd-mode-alignment -- entry into normal speed may land in an unsupported odd PPU mode phase */
    if (!model_is_cgb(m) || m->exec_mode != GBB_MODE_CGB ||
        m->double_speed != 0u || (m->time_half_dots & 7u) != 4u) return; /* P12-M23 */
    m->cpu_stall_kind = GBB_STALL_SWITCH_REALIGN;
    m->cpu_stall_half_dots = 4u;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static gbb_run_result gbb_run_internal(gbb_instance *instance, uint64_t budget_half_dots,
                                       gbb_trace_record *trace, size_t trace_capacity) {
    gbb_run_result result={0, GBB_STOP_BUDGET, 0, 0, 0, 0};
    if (instance == NULL || !instance->loaded || (trace == NULL && trace_capacity != 0)) { result.reason=GBB_STOP_INVALID_STATE; return result; }
    /* GBB_HORIZON_GUARD: run-entry-over-cap */
    if (instance->time_half_dots > GBB_STATE_TIME_LIMIT) {
        result.reason = GBB_STOP_INVALID_STATE;
        return result;
    }
    if (GBB_P13_MUT(53) && instance->hdma.active)
        instance->hdma.byte_phase = 0u; /* P13-05-M14: run boundary drops byte remainder */
    if (budget_half_dots != 0) apply_input_events_now(instance);
    /* The frame-bounded wrapper captures the generation at entry and returns as
     * soon as it changes. The check sits at the top of the loop and after the
     * loop, so it observes every device advance without interrupting an
     * instruction's post-processing or the state a plain gbb_run leaves at the
     * same emulated time. */
    const int frame_complete_mode = instance->run_frame_complete_mode != 0;
    const uint64_t frame_generation_at_entry = instance->frame_generation;
    while (result.consumed_half_dots < budget_half_dots) {
        if (frame_complete_mode &&
            instance->frame_generation != frame_generation_at_entry) {
            result.reason = GBB_STOP_FRAME_COMPLETE;
            return result;
        }
        if (instance->locked) {
            /* The CPU stays locked and ignores interrupts; time, picture, sound
             * and timers keep advancing one machine cycle at a time. */
            const uint32_t locked_cycle = 8u >> instance->double_speed;
            result.reason=GBB_STOP_LOCKUP; result.lockup_pc=instance->lockup_pc; result.lockup_opcode=instance->lockup_opcode;
            if (budget_half_dots - result.consumed_half_dots < locked_cycle) return result;
            if (!audio_preflight(instance, locked_cycle)) { result.reason=GBB_STOP_OUTPUT_FULL; return result; }
            /* GBB_HORIZON_GUARD: lockup */
            if (!state_time_fits(instance->time_half_dots, locked_cycle)) { result.reason=GBB_STOP_NO_PROGRESS; return result; }
            advance_devices(instance, locked_cycle);
            result.consumed_half_dots += locked_cycle;
            continue;
        }
        if (instance->stopped) {
            /* A selected joypad line reading low wakes STOP; no host event is needed. */
            if (stop_button_held(instance)) { instance->stopped = 0u; continue; }
            uint64_t remaining = budget_half_dots - result.consumed_half_dots;
            /* GBB_HORIZON_GUARD: stop-wait */
            uint64_t available = GBB_STATE_TIME_LIMIT - instance->time_half_dots;
            uint64_t step = remaining < available ? remaining : available;
            uint64_t input_deadline = 0u;
            if (next_input_deadline(instance, &input_deadline)) {
                uint64_t until_event = input_deadline - instance->time_half_dots;
                if (until_event <= step) step = until_event;
            }
            if (step != 0) {
                /* step is bounded above by GBB_STATE_TIME_LIMIT - current. */
                instance->time_half_dots += step;
                result.consumed_half_dots += step;
                apply_input_events_now(instance);
                if (instance->stopped && stop_button_held(instance)) instance->stopped = 0u;
            }
            if (instance->stopped) {
                result.reason = step < remaining && instance->time_half_dots == GBB_STATE_TIME_LIMIT
                    ? GBB_STOP_NO_PROGRESS : GBB_STOP_STOPPED;
                return result;
            }
            if (result.consumed_half_dots == budget_half_dots) {
                result.reason = instance->accept_input_span != NULL
                    ? GBB_STOP_BUDGET : GBB_STOP_NO_PROGRESS;
                return result;
            }
            continue;
        }
        /* MODEL: CGB_ONLY GATE-87 GUARD=cpu_stalled -- CGB switch pause uses its bounded run-loop stall branch */
        if (cpu_stalled(instance)) {
            /* MODEL: UNKNOWN GATE-88 expected-failure:speed-switch-wake-oracle-only -- only the IME-on wake has an AGE hardware row */
            const int wake_pending =
                (instance->ie & instance->interrupt_flags & 0x1Fu) != 0; /* P12-M16 */
            const uint32_t quantum = 8u >> instance->double_speed;
            const uint32_t stall_phase = instance->cpu_stall_half_dots % quantum;
            const int speed_switch_wake =
                instance->cpu_stall_kind == GBB_STALL_SPEED_SWITCH && wake_pending;
            if (instance->cpu_stall_kind == GBB_STALL_SPEED_SWITCH && wake_pending) { /* P12-M13 */
                if (stall_phase == 0u) {
                    if (GBB_P13_MUT(50)) { /* P13-05-M11: IRQ wake loses admitted DMA */
                        instance->hdma.active = 0u;
                        instance->hdma.pending_hblank = 0u;
                        instance->hdma.blocks_remaining = 0u;
                    }
                    instance->cpu_stall_kind = GBB_STALL_NONE;
                    instance->cpu_stall_half_dots = 0u;
                    speed_switch_apply_realign(instance);
                    continue;
                }
            }
            const int drop_hdma_for_wake = speed_switch_wake && GBB_P13_MUT(50);
            const int hdma_active = !drop_hdma_for_wake && instance->hdma.active != 0u;
            const int hdma_pending_at_boundary =
                !drop_hdma_for_wake &&
                instance->cpu_stall_kind == GBB_STALL_SPEED_SWITCH &&
                instance->hdma.pending_hblank && stall_phase == 0u;
            const uint32_t to_boundary = stall_phase == 0u ? quantum : stall_phase;
            const uint32_t desired_step = (hdma_active ||
                (instance->cpu_stall_kind == GBB_STALL_SPEED_SWITCH &&
                 instance->hdma.pending_hblank)) ? 1u : to_boundary;
            const uint32_t step = instance->cpu_stall_half_dots < desired_step
                ? instance->cpu_stall_half_dots : desired_step;
            if (step == 0u) {
                instance->cpu_stall_kind = GBB_STALL_NONE;
                continue;
            }
            if (budget_half_dots - result.consumed_half_dots < step) return result; /* P12-M9 */
            if (!audio_preflight(instance, step)) {
                result.reason = GBB_STOP_OUTPUT_FULL;
                return result;
            }
            /* GBB_HORIZON_GUARD: cpu-stall */
            if (!state_time_fits(instance->time_half_dots, step)) {
                result.reason = GBB_STOP_NO_PROGRESS;
                return result;
            }
            if (instance->diagnostic_output != NULL &&
                instance->diagnostic_output_capacity - instance->diagnostic_output_count <
                    GBB_DIAGNOSTIC_OPERATION_RESERVE) {
                result.reason = GBB_STOP_OUTPUT_FULL;
                return result;
            }
            if (hdma_pending_at_boundary) (void)hdma_admit_block(instance);
            if (drop_hdma_for_wake) {
                instance->hdma.active = 0u;
                instance->hdma.pending_hblank = 0u;
                instance->hdma.blocks_remaining = 0u;
            }
            gbb_diagnostic_record operation[GBB_DIAGNOSTIC_OPERATION_RESERVE];
            if (instance->diagnostic_output != NULL) {
                instance->diagnostic_operation = operation;
                instance->diagnostic_operation_count = 0u;
            }
            advance_devices(instance, step); /* P12-M7 */
            if (instance->diagnostic_output != NULL) diagnostic_commit(instance);
            instance->cpu_stall_half_dots -= step;
            result.consumed_half_dots += step;
            if (instance->cpu_stall_half_dots == 0u) {
                instance->cpu_stall_kind = GBB_STALL_NONE;
                speed_switch_apply_realign(instance);
            }
            continue;
        }
        /* Service a latched HBlank request before interrupt dispatch or a new
         * opcode. The current instruction has already retired, so its final
         * bus access and event trace remain whole. Each committed master tick
         * is independently bounded by the caller's outputs and budget. */
        if (instance->hdma.pending_hblank ||
            (instance->hdma.active && !GBB_P13_MUT(40))) { /* P13-05-M01: no-steal discriminator */
            if (budget_half_dots - result.consumed_half_dots < 1u) return result;
            if (!audio_preflight(instance, 1u)) {
                result.reason = GBB_STOP_OUTPUT_FULL;
                return result;
            }
            /* GBB_HORIZON_GUARD: hdma-tick */
            if (!state_time_fits(instance->time_half_dots, 1u)) {
                result.reason = GBB_STOP_NO_PROGRESS;
                return result;
            }
            if (instance->diagnostic_output != NULL &&
                instance->diagnostic_output_capacity - instance->diagnostic_output_count <
                    GBB_DIAGNOSTIC_OPERATION_RESERVE) {
                result.reason = GBB_STOP_OUTPUT_FULL;
                return result;
            }
            if (instance->hdma.pending_hblank) (void)hdma_admit_block(instance);
            gbb_diagnostic_record operation[GBB_DIAGNOSTIC_OPERATION_RESERVE];
            if (instance->diagnostic_output != NULL) {
                instance->diagnostic_operation = operation;
                instance->diagnostic_operation_count = 0u;
            }
            advance_devices(instance, 1u);
            if (instance->diagnostic_output != NULL) diagnostic_commit(instance);
            ++result.consumed_half_dots;
            if (instance->bus_unsupported) {
                instance->bus_unsupported = 0;
                result.reason = GBB_STOP_UNSUPPORTED_BUS;
                return result;
            }
            continue;
        }
        unsigned interrupt = instance->ime ? pending_interrupt(instance) : 5;
        if (interrupt < 5) {
            const uint32_t irq_cost = 40u >> instance->double_speed;
            if (irq_cost > budget_half_dots - result.consumed_half_dots) return result;
            if (!audio_preflight(instance, irq_cost)) { result.reason=GBB_STOP_OUTPUT_FULL; return result; }
            const uint16_t irq_pushed_pc = instance->halt_bug
                ? (uint16_t)(instance->pc - 1u) : instance->pc;
            if (!hdma_stack_push_headroom_available(instance, irq_pushed_pc, irq_cost)) {
                result.reason = GBB_STOP_NO_PROGRESS;
                return result;
            }
            /* GBB_HORIZON_GUARD: irq */
            uint64_t irq_target = 0u;
            if (!state_time_project(instance->time_half_dots, irq_cost, &irq_target)) {
                result.reason = GBB_STOP_NO_PROGRESS;
                return result;
            }
            gbb_diagnostic_record operation[GBB_DIAGNOSTIC_OPERATION_RESERVE];
            if (instance->diagnostic_output != NULL &&
                instance->diagnostic_output_capacity - instance->diagnostic_output_count < GBB_DIAGNOSTIC_OPERATION_RESERVE) {
                result.reason=GBB_STOP_OUTPUT_FULL; return result;
            }
            diagnostic_begin(instance, operation, instance->pc, 0);
            instance->instruction_start_half_dots = instance->time_half_dots;
            enter_interrupt(instance, interrupt, irq_pushed_pc);
            advance_devices_to(instance, irq_target);
            diagnostic_commit(instance);
            result.consumed_half_dots += irq_cost;
            /* The entry push can itself hit a deferred register; report it at this boundary. */
            if (instance->bus_unsupported) {
                instance->bus_unsupported = 0;
                result.reason = GBB_STOP_UNSUPPORTED_BUS;
                return result;
            }
            continue;
        }
        if (instance->halted) {
            if ((instance->ie & instance->interrupt_flags & 0x1Fu) != 0) {
                instance->halted=0;
                result.reason=GBB_STOP_BUDGET;
                continue;
            }
            const uint32_t m_cycle = 8u >> instance->double_speed;
            if (budget_half_dots - result.consumed_half_dots < m_cycle) return result;
            if (!audio_preflight(instance, m_cycle)) { result.reason=GBB_STOP_OUTPUT_FULL; return result; }
            /* GBB_HORIZON_GUARD: halt */
            if (!state_time_fits(instance->time_half_dots, m_cycle)) { result.reason=GBB_STOP_NO_PROGRESS; return result; }
            /* HALT samples wake conditions at each machine-cycle boundary.
             * A timer/serial interrupt midway through a long budget must wake
             * at the same boundary as it does through shorter run calls. */
            advance_devices(instance, m_cycle);
            result.consumed_half_dots += m_cycle;
            result.reason=GBB_STOP_HALTED_IDLE;
            if ((instance->ie & instance->interrupt_flags & 0x1Fu) != 0) {
                instance->halted=0;
                result.reason=GBB_STOP_BUDGET;
            }
            continue;
        }
        if (!read_supported(instance, instance->pc)) { result.reason=GBB_STOP_UNSUPPORTED_BUS; return result; }
        uint8_t opcode = read8(instance, instance->pc);
        /* CB decoding consumes its extension byte, so check it before decode. */
        if (opcode == 0xCB && !read_supported(instance, instruction_address(instance, instance->pc, 1))) {
            result.reason=GBB_STOP_UNSUPPORTED_BUS;
            return result;
        }
        /* MODEL: BOTH GATE-64 basis="no SM83 opcode difference" -- illegal-opcode lockup is a CPU trait */
        decoded d=decode(instance);
        if (!d.supported) {
            instance->locked=1; instance->lockup_pc=instance->pc; instance->lockup_opcode=read8(instance,instance->pc);
            result.reason=GBB_STOP_LOCKUP; result.lockup_pc=instance->lockup_pc; result.lockup_opcode=instance->lockup_opcode; return result;
        }
        if (!instruction_reads_supported(instance, d, opcode)) {
            result.reason = GBB_STOP_UNSUPPORTED_BUS;
            return result;
        }
        uint8_t cost=instruction_cost(instance,d);
        if (cost > budget_half_dots-result.consumed_half_dots) return result;
        if (!audio_preflight(instance, cost)) { result.reason=GBB_STOP_OUTPUT_FULL; return result; }
        if (!hdma_instruction_headroom_available(instance, opcode, cost)) {
            result.reason = GBB_STOP_NO_PROGRESS;
            return result;
        }
        if (opcode == 0x10u) {
            const int selected_stop_case = stop_case(instance);
            if (selected_stop_case == 3 || selected_stop_case == 4) {
                const uint64_t switch_headroom = (uint64_t)cost +
                    2u * (uint64_t)GBB_SPEED_SWITCH_STALL_T + 4u;
                if (UINT64_MAX - instance->time_half_dots < switch_headroom) { /* P12-M22 */
                    result.reason = GBB_STOP_INVALID_STATE;
                    return result;
                }
                /* GBB_HORIZON_GUARD: speed-switch-reservation */
                if (!state_time_fits(instance->time_half_dots, switch_headroom)) { /* P12-M22 */
                    result.reason = GBB_STOP_NO_PROGRESS;
                    return result;
                }
            }
        }
        /* GBB_HORIZON_GUARD: instruction */
        uint64_t instruction_target = 0u;
        if (!state_time_project(instance->time_half_dots, cost, &instruction_target)) {
            result.reason = GBB_STOP_NO_PROGRESS;
            return result;
        }
        if (trace != NULL && result.trace_count == trace_capacity) { result.reason=GBB_STOP_TRACE_FULL; return result; }
        gbb_diagnostic_record operation[GBB_DIAGNOSTIC_OPERATION_RESERVE];
        if (instance->diagnostic_output != NULL &&
            instance->diagnostic_output_capacity - instance->diagnostic_output_count < GBB_DIAGNOSTIC_OPERATION_RESERVE) {
            result.reason=GBB_STOP_OUTPUT_FULL; return result;
        }
        if (trace != NULL) save_trace(instance,d,&trace[result.trace_count++]);
        int consume_halt_bug=instance->halt_bug;
        int keeps_control_target=consume_halt_bug && halt_bug_keeps_control_target(instance,opcode);
        instance->instruction_start_half_dots = instance->time_half_dots;
        diagnostic_begin(instance, operation, instance->pc, opcode);
        execute(instance,cost);
        advance_devices_to(instance, instruction_target);
        if (instance->dma_start_pending) dma_start(instance);
        if (consume_halt_bug) {
            if (!keeps_control_target) instance->pc=(uint16_t)(instance->pc-1u);
            instance->halt_bug=0;
        }
        result.consumed_half_dots += cost;
        diagnostic_commit(instance);
        if (instance->ime_delay != 0 && --instance->ime_delay == 0) instance->ime = 1; /* P12-M34 */
        if (instance->stop_switch_pending == 3u || instance->stop_switch_pending == 4u) {
            const uint8_t switch_case = instance->stop_switch_pending;
            instance->stop_switch_pending = 0u;
            divider_reset(instance, 1); /* P12-M27 */
            instance->double_speed ^= 1u; /* P12-M11 */
            instance->key1_armed = 0u; /* P12-M10 */
            if (switch_case == 4u) {
                instance->cpu_stall_kind = GBB_STALL_SPEED_SWITCH; /* P12-M5 */
                instance->cpu_stall_half_dots = GBB_SPEED_SWITCH_STALL_T *
                    (instance->double_speed ? GBB_HALF_DOTS_PER_T_DOUBLE : GBB_HALF_DOTS_PER_T_NORMAL); /* P12-M6 */
            } else {
                speed_switch_apply_realign(instance);
            }
            continue;
        }
        /* MODEL: BOTH GATE-65 basis="DIV and the divider phase reset at STOP on both models; shared divider_reset, D-02/D-39" */
        if (instance->stopped) {
            divider_reset(instance, 0); /* P12-M30 */
            result.reason = frame_complete_mode &&
                instance->frame_generation != frame_generation_at_entry
                ? GBB_STOP_FRAME_COMPLETE : GBB_STOP_STOPPED;
            return result;
        }
        if (instance->bus_unsupported) {
            instance->bus_unsupported = 0;
            result.reason = GBB_STOP_UNSUPPORTED_BUS;
            return result;
        }
        if (instance->halted) {
            result.reason = frame_complete_mode &&
                instance->frame_generation != frame_generation_at_entry
                ? GBB_STOP_FRAME_COMPLETE : GBB_STOP_HALTED_IDLE;
            return result;
        }
    }
    if (frame_complete_mode &&
        instance->frame_generation != frame_generation_at_entry)
        result.reason = GBB_STOP_FRAME_COMPLETE;
    return result;
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static gbb_run_result gbb_run_ex_common(gbb_instance *instance, uint64_t budget_half_dots,
                                        gbb_trace_record *trace, size_t trace_capacity,
                                        gbb_diagnostic_record *diagnostics,
                                        size_t diagnostic_capacity,
                                        const gbb_accept_input_span *span) {
    gbb_run_result invalid={0, GBB_STOP_INVALID_STATE, 0, 0, 0, 0};
    if ((diagnostics == NULL && diagnostic_capacity != 0) ||
        (instance != NULL && (instance->diagnostic_output != NULL ||
                              instance->accept_input_span != NULL))) return invalid;
    if (span != NULL) {
        if (!validate_accept_input_span(instance, span) ||
            trace_capacity > SIZE_MAX / sizeof(*trace) ||
            diagnostic_capacity > SIZE_MAX / sizeof(*diagnostics)) return invalid;
        const size_t trace_bytes = trace_capacity * sizeof(*trace);
        const size_t diagnostic_bytes = diagnostic_capacity * sizeof(*diagnostics);
        if (!accept_span_output_is_disjoint(span, trace, trace_bytes) ||
            !accept_span_output_is_disjoint(span, diagnostics, diagnostic_bytes)) return invalid;
    }
    if (instance != NULL) {
        instance->accept_input_span = span;
        instance->diagnostic_output = diagnostics;
        instance->diagnostic_output_capacity = diagnostic_capacity;
        instance->diagnostic_output_count = 0;
        instance->diagnostic_operation = NULL;
    }
    gbb_run_result result=gbb_run_internal(instance, budget_half_dots, trace, trace_capacity);
    if (instance != NULL) {
        result.diagnostic_count = instance->diagnostic_output_count;
        instance->diagnostic_output = NULL;
        instance->diagnostic_output_capacity = 0;
        instance->diagnostic_operation = NULL;
        instance->accept_input_span = NULL;
    }
    return result;
}

/* MODEL: BOTH GATE-00 basis=host-api */
gbb_run_result gbb_run_ex(gbb_instance *instance, uint64_t budget_half_dots,
                          gbb_trace_record *trace, size_t trace_capacity,
                          gbb_diagnostic_record *diagnostics, size_t diagnostic_capacity) {
    return gbb_run_ex_common(instance, budget_half_dots, trace, trace_capacity, diagnostics,
                             diagnostic_capacity, NULL);
}

/* MODEL: BOTH GATE-00 basis="model-neutral acceptance wrapper" */
gbb_run_result gbb_accept_run_diagnostic(gbb_instance *instance, uint64_t budget_half_dots,
                                         const gbb_accept_input_span *span,
                                         gbb_trace_record *trace, size_t trace_capacity,
                                         gbb_diagnostic_record *diagnostics,
                                         size_t diagnostic_capacity) {
    return gbb_run_ex_common(instance, budget_half_dots, trace, trace_capacity, diagnostics,
                             diagnostic_capacity, span);
}

/* MODEL: BOTH GATE-00 basis=host-api */
gbb_run_result gbb_run(gbb_instance *instance, uint64_t budget_half_dots,
                       gbb_trace_record *trace, size_t trace_capacity) {
    return gbb_run_ex(instance, budget_half_dots, trace, trace_capacity, NULL, 0);
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
static gbb_run_result gbb_run_audio_common(gbb_instance *instance, uint64_t budget_half_dots,
                                           const gbb_accept_input_span *span,
                                           gbb_audio_frame *frames, size_t frame_capacity,
                                           size_t *out_frame_count, int frame_complete) {
    gbb_run_result invalid = {0, GBB_STOP_INVALID_STATE, 0, 0, 0, 0};
    if (out_frame_count == NULL) return invalid;
    /* A rejected call must never write caller input. The count is zeroed only once its storage is proven
     * outside the borrowed span, so every later invalid return (span validation, capacity overflow, frame
     * overlap and the rest) leaves it 0; a count that may alias the span stays untouched. */
    if (span != NULL && !accept_span_count_is_outside(span, out_frame_count)) return invalid;
    *out_frame_count = 0u;
    if (span != NULL) {
        if (!validate_accept_input_span(instance, span) ||
            frame_capacity > SIZE_MAX / sizeof(*frames)) return invalid;
        const size_t frame_bytes = frame_capacity * sizeof(*frames);
        if (!accept_span_output_is_disjoint(span, frames, frame_bytes) ||
            !accept_span_output_is_disjoint(span, out_frame_count, sizeof(*out_frame_count)))
            return invalid;
    }
    if ((frames == NULL && frame_capacity != 0u) || instance == NULL ||
        instance->audio_run_active || instance->run_frame_complete_mode ||
        instance->diagnostic_output != NULL ||
        instance->accept_input_span != NULL)
        return invalid;
    if (frames != NULL && frame_capacity != 0u) {
        if (frame_capacity > SIZE_MAX / sizeof(*frames)) return invalid;
        const uintptr_t frame_begin = (uintptr_t)(void *)frames;
        const uintptr_t count_begin = (uintptr_t)(void *)out_frame_count;
        const size_t frame_bytes = frame_capacity * sizeof(*frames);
        if (frame_bytes > UINTPTR_MAX - frame_begin ||
            sizeof(*out_frame_count) > UINTPTR_MAX - count_begin)
            return invalid;
        const uintptr_t frame_end = frame_begin + frame_bytes;
        const uintptr_t count_end = count_begin + sizeof(*out_frame_count);
        if (frame_begin < count_end && count_begin < frame_end) return invalid;
    }
    instance->accept_input_span = span;
    instance->audio_frames = frames;
    instance->audio_frame_capacity = frame_capacity;
    instance->audio_frame_count = 0u;
    instance->audio_run_active = 1;
    instance->run_frame_complete_mode = frame_complete;
    gbb_run_result result = gbb_run_internal(instance, budget_half_dots, NULL, 0u);
    *out_frame_count = instance->audio_frame_count;
    instance->run_frame_complete_mode = 0;
    instance->audio_frames = NULL;
    instance->audio_frame_capacity = 0u;
    instance->audio_frame_count = 0u;
    instance->audio_run_active = 0;
    instance->accept_input_span = NULL;
    return result;
}

/* MODEL: BOTH GATE-00 basis=host-api */
gbb_run_result gbb_run_audio(gbb_instance *instance, uint64_t budget_half_dots,
                             gbb_audio_frame *frames, size_t frame_capacity,
                             size_t *out_frame_count) {
    return gbb_run_audio_common(instance, budget_half_dots, NULL, frames, frame_capacity,
                                out_frame_count, 0);
}

/* MODEL: BOTH GATE-00 basis=host-api */
gbb_run_result gbb_run_audio_frame(gbb_instance *instance, uint64_t budget_half_dots,
                                   gbb_audio_frame *frames, size_t frame_capacity,
                                   size_t *out_frame_count) {
    return gbb_run_audio_common(instance, budget_half_dots, NULL, frames, frame_capacity,
                                out_frame_count, 1);
}

/* MODEL: BOTH GATE-00 basis="model-neutral acceptance wrapper" */
gbb_run_result gbb_accept_run_audio(gbb_instance *instance, uint64_t budget_half_dots,
                                    const gbb_accept_input_span *span,
                                    gbb_audio_frame *frames, size_t frame_capacity,
                                    size_t *out_frame_count) {
    return gbb_run_audio_common(instance, budget_half_dots, span, frames, frame_capacity,
                                out_frame_count, 0);
}

/* MODEL: BOTH GATE-00 basis=see-branch-gates */
uint8_t gbb_peek_ram(const gbb_instance *instance, uint16_t address) {
    if (instance == NULL) return 0xFF;
    /* MODEL: BOTH GATE-66 basis=wram-echo-map -- debug peek of work RAM */
    if (address >= 0xC000 && address <= 0xFDFF) return *wram_byte(instance, address);
    if (address >= 0xFF80 && address <= 0xFFFE) return instance->hram[address - 0xFF80];
    return 0xFF;
}

/* MODEL: BOTH GATE-00 basis=host-api */
int gbb_is_stopped(const gbb_instance *instance) {
    return instance != NULL && instance->stopped != 0;
}
