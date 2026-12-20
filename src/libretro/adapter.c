/* SPDX-License-Identifier: MIT */
#include "libretro.h"
#include "gabbaboy/gabbaboy.h"

#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "catch_up_policy.h"

/* LONGEST_STEP_TICKS: CALL, the longest SM83 instruction, takes six machine cycles of 8 half-dots. */
enum { WIDTH = 160, HEIGHT = 144, FRAME_TICKS = 140448, LONGEST_STEP_TICKS = 48, AUDIO_CAPACITY = 1024 };
enum { RTC_STAMP_SIZE = 8, RTC_REGION_SIZE = GBB_RTC_BLOCK_SIZE + RTC_STAMP_SIZE };
enum { STATE_ENVELOPE_SIZE = 20, STATE_ENVELOPE_VERSION = 2, STATE_DEBT_LIMIT = LONGEST_STEP_TICKS };
static const uint64_t STATE_SILENCE_CARRY_LIMIT = UINT64_C(8388608);
static const int64_t EARLIEST_RTC_STAMP = INT64_C(946684800);

static retro_environment_t environment;
static retro_video_refresh_t video;
static retro_audio_sample_t audio;
static retro_audio_sample_batch_t audio_batch;
static retro_input_poll_t input_poll;
static retro_input_state_t input_state;
static retro_log_printf_t frontend_log;

#if defined(GABBABOY_LIBRETRO_TEST)
extern bool gbb_libretro_test_run_result(gbb_run_result *out);
#endif

static struct {
    gbb_instance *instance;
    gbb_profile profile;
    size_t state_size;
    size_t state_payload_size;
    uint8_t *save_ram;
    size_t save_ram_size;
    uint8_t *rtc;
    size_t rtc_size;
    uint8_t *battery_snapshot;
    size_t battery_snapshot_size;
    bool import_pending;
    bool ram_import_refused;
    bool rtc_import_refused;
    bool state_writeback_ram_pending;
    bool state_writeback_rtc_pending;
    uint8_t state_rtc_stamp[RTC_STAMP_SIZE];
    bool stopped;
    bool fatal;
    bool lockup_reported;
    bool force_input_resend;
    unsigned buttons;
    uint64_t silence_carry;
    int64_t frame_debt;
    uint32_t pixels[WIDTH * HEIGHT];
} game;
static bool joypad_enabled = true;

static const struct {
    unsigned retro_id;
    gbb_button button;
} button_map[] = {
    {RETRO_DEVICE_ID_JOYPAD_RIGHT, GBB_BUTTON_RIGHT},
    {RETRO_DEVICE_ID_JOYPAD_LEFT, GBB_BUTTON_LEFT},
    {RETRO_DEVICE_ID_JOYPAD_UP, GBB_BUTTON_UP},
    {RETRO_DEVICE_ID_JOYPAD_DOWN, GBB_BUTTON_DOWN},
    {RETRO_DEVICE_ID_JOYPAD_A, GBB_BUTTON_A},
    {RETRO_DEVICE_ID_JOYPAD_B, GBB_BUTTON_B},
    {RETRO_DEVICE_ID_JOYPAD_SELECT, GBB_BUTTON_SELECT},
    {RETRO_DEVICE_ID_JOYPAD_START, GBB_BUTTON_START},
};

static const struct retro_input_descriptor descriptors[] = {
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_UP, "D-Pad Up"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_DOWN, "D-Pad Down"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_LEFT, "D-Pad Left"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_RIGHT, "D-Pad Right"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_A, "A"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_B, "B"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_SELECT, "Select"},
    {0, RETRO_DEVICE_JOYPAD, 0, RETRO_DEVICE_ID_JOYPAD_START, "Start"},
    {0, 0, 0, 0, NULL},
};

static void log_message(enum retro_log_level level, const char *format, ...)
{
    char message[384];
    va_list args;
    va_start(args, format);
    vsnprintf(message, sizeof(message), format, args);
    va_end(args);
    /* One fully formatted line with no variadic arguments: a ctypes frontend callback cannot parse
     * a variadic C call portably (arm64 passes them on the stack), and the text is identical. */
    char line[400];
    snprintf(line, sizeof(line), "[GabbaBoy] %s\n", message);
    if (frontend_log) {
#if defined(GABBABOY_LIBRETRO_TEST)
        /* The ctypes test callback declares a two-argument (int, char*) signature, so it cannot
         * parse a variadic C call portably (arm64 passes variadic arguments on the stack). Pass
         * the fully formatted line as the only argument. */
        frontend_log(level, line);
#else
        /* retro_log_printf_t is printf-style variadic: keep the runtime text out of the format
         * position so a literal '%' in a future message cannot be read as a conversion. */
        frontend_log(level, "%s", line);
#endif
    } else {
        fputs(line, stderr);
    }
}

/* Player messages stay up about ten seconds: 10000 ms on the extended interface, 600 frames on the basic one. */
enum { MESSAGE_MS = 10000, MESSAGE_FRAMES = 600, MESSAGE_PRIORITY = 3, MESSAGE_CAPACITY = 256 };

/* Show one on-screen message and write the same text to the log. A frontend without the extended interface
 * (no answer or version 0) still gets the basic message. Text is built only from fixed sentences and numbers,
 * never from a path, file name or title. */
static void show_message(enum retro_log_level level, const char *text)
{
    unsigned version = 0;
    log_message(level, "%s", text);
    if (!environment)
        return;
    if (environment(RETRO_ENVIRONMENT_GET_MESSAGE_INTERFACE_VERSION, &version) && version >= 1u) {
        const struct retro_message_ext message = {
            text, MESSAGE_MS, MESSAGE_PRIORITY, level, RETRO_MESSAGE_TARGET_OSD,
            RETRO_MESSAGE_TYPE_NOTIFICATION, -1,
        };
        if (environment(RETRO_ENVIRONMENT_SET_MESSAGE_EXT, (void *)&message))
            return;
    }
    const struct retro_message basic = {text, MESSAGE_FRAMES};
    (void)environment(RETRO_ENVIRONMENT_SET_MESSAGE, (void *)&basic);
}

/* The only wall-clock boundary in the adapter. Test harnesses replace it without adding a public symbol. */
static bool adapter_unix_time(int64_t *out)
{
    if (out == NULL)
        return false;
#ifdef GABBABOY_LIBRETRO_TEST
    extern bool gbb_libretro_test_time(int64_t *value);
    return gbb_libretro_test_time(out);
#else
    const time_t value = time(NULL);
    if (value == (time_t)-1)
        return false;
    if ((time_t)-1 > (time_t)0) {
        if (sizeof(time_t) >= sizeof(int64_t) && value > (time_t)INT64_MAX)
            return false;
    } else if (sizeof(time_t) > sizeof(int64_t) &&
               (value < (time_t)INT64_MIN || value > (time_t)INT64_MAX)) {
        return false;
    }
    *out = (int64_t)value;
    return true;
#endif
}

/* Decode a signed little-endian timestamp without unaligned reads or converting an out-of-range unsigned
 * value to a signed integer. */
static int64_t read_i64_le(const uint8_t bytes[RTC_STAMP_SIZE])
{
    uint64_t encoded = 0;
    for (unsigned i = 0; i < RTC_STAMP_SIZE; ++i)
        encoded |= (uint64_t)bytes[i] << (i * 8u);
    if ((encoded & (UINT64_C(1) << 63)) == 0)
        return (int64_t)encoded;
    const uint64_t magnitude = (~encoded) + 1u;
    if (magnitude == (UINT64_C(1) << 63))
        return INT64_MIN;
    return -(int64_t)magnitude;
}

/* Only an admitted nonnegative Unix timestamp is written to the eight-byte little-endian field. */
static void write_unix_time_le(uint8_t bytes[RTC_STAMP_SIZE], int64_t unix_seconds)
{
    if (unix_seconds < 0)
        return;
    const uint64_t encoded = (uint64_t)unix_seconds;
    for (unsigned i = 0; i < RTC_STAMP_SIZE; ++i)
        bytes[i] = (uint8_t)(encoded >> (i * 8u));
}

/* The adapter wrapper uses the native state's CRC-32/ISO-HDLC parameters but covers only its own
 * fixed header. Keep the byte encoding explicit so this envelope has no host alignment or endian rules. */
static uint32_t state_crc32_iso_hdlc_header(const uint8_t bytes[16])
{
    uint32_t crc = UINT32_MAX;
    for (size_t i = 0; i < 16u; ++i) {
        crc ^= bytes[i];
        for (unsigned bit = 0; bit < 8u; ++bit)
            crc = (crc >> 1) ^ ((crc & 1u) ? UINT32_C(0xEDB88320) : 0u);
    }
    return crc ^ UINT32_MAX;
}

static uint32_t state_read_u32_le(const uint8_t bytes[4])
{
    return (uint32_t)bytes[0] | ((uint32_t)bytes[1] << 8) |
           ((uint32_t)bytes[2] << 16) | ((uint32_t)bytes[3] << 24);
}

/* Two's-complement little-endian int32 without an implementation-defined uint32 cast. */
static int32_t state_read_i32_le(const uint8_t bytes[4])
{
    const uint32_t raw = state_read_u32_le(bytes);
    if (raw <= (uint32_t)INT32_MAX)
        return (int32_t)raw;
    return -(int32_t)(UINT32_MAX - raw) - 1;
}

static void state_write_u32_le(uint8_t bytes[4], uint32_t value)
{
    for (unsigned i = 0; i < 4u; ++i)
        bytes[i] = (uint8_t)(value >> (i * 8u));
}

static bool state_lifetime_ready(void)
{
    return game.instance != NULL && game.state_payload_size != 0u &&
           game.state_payload_size <= SIZE_MAX - STATE_ENVELOPE_SIZE &&
           game.state_size == STATE_ENVELOPE_SIZE + game.state_payload_size;
}

static bool state_header_valid(const uint8_t bytes[STATE_ENVELOPE_SIZE])
{
    static const uint8_t magic[4] = {'G', 'B', 'L', 'R'};
    if (memcmp(bytes, magic, sizeof(magic)) != 0 ||
        (bytes[4] != 1u && bytes[4] != 2u) ||
        (bytes[5] & 0xFCu) != 0u || bytes[7] != 0u)
        return false;
    /* Version 1 stored an unsigned 0..48 debt; version 2 stores a signed int32 in [-48, 48].
     * The version byte is the only thing that says which encoding the bytes use. */
    if (bytes[4] == 1u) {
        if (state_read_u32_le(bytes + 8u) > STATE_DEBT_LIMIT)
            return false;
    } else if (state_read_i32_le(bytes + 8u) < -STATE_DEBT_LIMIT ||
               state_read_i32_le(bytes + 8u) > STATE_DEBT_LIMIT) {
        return false;
    }
    if (state_read_u32_le(bytes + 12u) >= STATE_SILENCE_CARRY_LIMIT)
        return false;
    return state_read_u32_le(bytes + 16u) == state_crc32_iso_hdlc_header(bytes);
}

static void state_refusal_message(gbb_error error)
{
    if (error == GBB_STATE_UNSUPPORTED_VERSION) {
        show_message(RETRO_LOG_WARN, "This save state belongs to another GabbaBoy release and was not loaded "
                     "[use an in-game save across updates]");
    } else if (error == GBB_STATE_IDENTITY_MISMATCH) {
        show_message(RETRO_LOG_WARN, "This save state belongs to another game or mode and was not loaded "
                     "[cartridge mismatch]");
    } else {
        show_message(RETRO_LOG_WARN, "This save state is malformed and was not loaded [invalid state data]");
    }
}

static void battery_import_message(gbb_error error)
{
    char text[MESSAGE_CAPACITY];
    snprintf(text, sizeof(text), "The saved game was not loaded; your save is left untouched and "
             "this session starts fresh [battery import refused, code %d]", (int)error);
    show_message(RETRO_LOG_WARN, text);
}

static void clock_import_message(gbb_error error)
{
    char text[MESSAGE_CAPACITY];
    snprintf(text, sizeof(text), "The game clock was not loaded; your saved game is fine and the clock "
             "starts over this session [clock file refused, code %d]", (int)error);
    show_message(RETRO_LOG_WARN, text);
}

/* Keep import fault injection in the adapter harness; shipped builds call the core API directly. */
static gbb_error adapter_import_battery(const uint8_t *bytes, size_t size)
{
#ifdef GABBABOY_LIBRETRO_TEST
    extern gbb_error gbb_libretro_test_import_battery(gbb_instance *instance, const uint8_t *data,
                                                       size_t data_size);
    return gbb_libretro_test_import_battery(game.instance, bytes, size);
#else
    return gbb_import_battery(game.instance, bytes, size);
#endif
}

/* Keep copy fault injection in the adapter harness; shipped builds call the core API directly. */
static gbb_error adapter_copy_battery(gbb_instance *instance, uint8_t *bytes, size_t capacity)
{
#ifdef GABBABOY_LIBRETRO_TEST
    extern gbb_error gbb_libretro_test_copy_battery(const gbb_instance *source, uint8_t *output,
                                                     size_t output_capacity);
    return gbb_libretro_test_copy_battery(instance, bytes, capacity);
#else
    return gbb_copy_battery(instance, bytes, capacity);
#endif
}

/* The test harness counts ROM-admission queries to ensure public callbacks use the cached lifetime size. */
static gbb_error adapter_state_size(gbb_instance *instance, size_t *out_size)
{
#ifdef GABBABOY_LIBRETRO_TEST
    extern gbb_error gbb_libretro_test_state_size(const gbb_instance *source, size_t *size);
    return gbb_libretro_test_state_size(instance, out_size);
#else
    return gbb_state_size(instance, out_size);
#endif
}

static void apply_clock_catch_up(void)
{
    const int64_t saved_at_unix_seconds = read_i64_le(game.rtc + GBB_RTC_BLOCK_SIZE);
    int64_t now = 0;
    const bool now_read = adapter_unix_time(&now);
    const bool now_valid = now_read && now >= EARLIEST_RTC_STAMP;
    const bool saved_valid = saved_at_unix_seconds >= EARLIEST_RTC_STAMP;
    const struct player_catch_up_decision decision =
        player_catch_up_policy(saved_at_unix_seconds, saved_valid, now, now_valid);
    const int64_t rtc_elapsed = decision.action == PLAYER_CATCH_UP_APPLY ? decision.delta : 0;
    const bool halted = (game.battery_snapshot[game.save_ram_size + 13u] & 0x40u) != 0;
    const gbb_error result = gbb_rtc_catch_up(game.instance, rtc_elapsed);
    if (result != GBB_OK) {
        log_message(RETRO_LOG_WARN, "Game clock catch-up was refused (code %d)", (int)result);
        return;
    }
    if (rtc_elapsed > 0 && !halted) {
        log_message(RETRO_LOG_INFO, "Game clock advanced by %lld seconds", (long long)rtc_elapsed);
        return;
    }

    if (!saved_valid && saved_at_unix_seconds != 0) {
        log_message(RETRO_LOG_INFO, "Game clock not advanced: the saved time stamp is invalid.");
        return;
    }

    char status[160];
    player_catch_up_format_status(decision.status, rtc_elapsed, false, halted, status, sizeof(status));
    if (status[0] == '\0')
        snprintf(status, sizeof(status), "Game clock not advanced: no closed time elapsed.");
    log_message(RETRO_LOG_INFO, "%s", status);
}

/* Import is deferred until the first retro_run, after RetroArch has filled its two regions. */
static void import_battery_regions(void)
{
    game.import_pending = false;
    if (game.battery_snapshot_size == 0u)
        return;

    if (game.save_ram_size != 0u) {
        /* The untouched scratch suffix is the fresh core clock for the first RAM import. */
        memcpy(game.battery_snapshot, game.save_ram, game.save_ram_size);
        const gbb_error result = adapter_import_battery(game.battery_snapshot,
                                                        game.battery_snapshot_size);
        if (result != GBB_OK) {
            game.ram_import_refused = true;
            /* A startup RAM refusal keeps the coupled clock and both frontend regions untouched. */
            game.rtc_import_refused = true;
            battery_import_message(result);
            return;
        }
    }

    if (game.rtc_size != 0u) {
        memcpy(game.battery_snapshot + game.save_ram_size, game.rtc, GBB_RTC_BLOCK_SIZE);
        const gbb_error result = adapter_import_battery(game.battery_snapshot,
                                                        game.battery_snapshot_size);
        if (result != GBB_OK) {
            game.rtc_import_refused = true;
            clock_import_message(result);
            return;
        }
        apply_clock_catch_up();
    }
}

/* Publish accepted regions from one complete core snapshot. A refusal keeps its frontend bytes immutable. */
static void refresh_battery_regions(bool restored)
{
    if (game.battery_snapshot_size == 0u)
        return;
    const bool publish_ram = game.save_ram_size != 0u && !game.ram_import_refused;
    const bool publish_rtc = game.rtc_size != 0u && !game.rtc_import_refused;
    if (!publish_ram && !publish_rtc)
        return;

    const gbb_error result = adapter_copy_battery(game.instance, game.battery_snapshot,
                                                   game.battery_snapshot_size);
    if (result != GBB_OK) {
        log_message(RETRO_LOG_ERROR, "Battery snapshot failed (code %d)", (int)result);
        return;
    }
    if (publish_ram) {
        memcpy(game.save_ram, game.battery_snapshot, game.save_ram_size);
        if (restored)
            game.state_writeback_ram_pending = true;
    }
    if (!publish_rtc)
        return;

    memcpy(game.rtc, game.battery_snapshot + game.save_ram_size, GBB_RTC_BLOCK_SIZE);
    int64_t now = 0;
    const bool now_valid = adapter_unix_time(&now) && now >= EARLIEST_RTC_STAMP;
    if (restored) {
        if (now_valid)
            write_unix_time_le(game.rtc + GBB_RTC_BLOCK_SIZE, now);
        else
            memset(game.rtc + GBB_RTC_BLOCK_SIZE, 0, RTC_STAMP_SIZE);
        memcpy(game.state_rtc_stamp, game.rtc + GBB_RTC_BLOCK_SIZE, RTC_STAMP_SIZE);
        game.state_writeback_rtc_pending = true;
        return;
    }

    const int64_t saved_at_unix_seconds = read_i64_le(game.rtc + GBB_RTC_BLOCK_SIZE);
    const bool saved_valid = saved_at_unix_seconds >= EARLIEST_RTC_STAMP;
    if (now_valid && (!saved_valid || now >= saved_at_unix_seconds))
        write_unix_time_le(game.rtc + GBB_RTC_BLOCK_SIZE, now);
}

/* A successful state load publishes one complete native snapshot. The scratch remains the compare
 * baseline until the frontend's next valid run or serialize reconciles its optional writeback. */
static void disarm_state_writeback(void)
{
    game.state_writeback_ram_pending = false;
    game.state_writeback_rtc_pending = false;
    memset(game.state_rtc_stamp, 0, sizeof(game.state_rtc_stamp));
}

/* The private snapshot remains the exact post-load baseline until this one-shot check finishes. */
static void reconcile_state_writeback(void)
{
    const bool ram_pending = game.state_writeback_ram_pending;
    const bool rtc_pending = game.state_writeback_rtc_pending;
    if (!ram_pending && !rtc_pending)
        return;

    /* Compare both caller-owned candidates before reusing the private snapshot as import scratch. */
    const bool ram_changed = ram_pending &&
        memcmp(game.save_ram, game.battery_snapshot, game.save_ram_size) != 0;
    const bool rtc_changed = rtc_pending &&
        memcmp(game.rtc, game.battery_snapshot + game.save_ram_size, GBB_RTC_BLOCK_SIZE) != 0;
    bool import_rtc = rtc_changed && !game.rtc_import_refused;

    if (ram_changed) {
        memcpy(game.battery_snapshot, game.save_ram, game.save_ram_size);
        const gbb_error result = adapter_import_battery(game.battery_snapshot,
                                                        game.battery_snapshot_size);
        if (result != GBB_OK) {
            game.ram_import_refused = true;
            log_message(RETRO_LOG_WARN, "Post-state RAM writeback was refused (code %d)", (int)result);
            if (import_rtc) {
                const gbb_error recovery = adapter_copy_battery(game.instance, game.battery_snapshot,
                                                                game.battery_snapshot_size);
                if (recovery != GBB_OK) {
                    game.rtc_import_refused = true;
                    import_rtc = false;
                    log_message(RETRO_LOG_ERROR,
                                "Post-state RTC writeback was skipped because its admitted snapshot "
                                "could not be restored (code %d)", (int)recovery);
                }
            }
        }
    }

    if (import_rtc) {
        memcpy(game.battery_snapshot + game.save_ram_size, game.rtc, GBB_RTC_BLOCK_SIZE);
        const gbb_error result = adapter_import_battery(game.battery_snapshot,
                                                        game.battery_snapshot_size);
        if (result != GBB_OK) {
            game.rtc_import_refused = true;
            log_message(RETRO_LOG_WARN, "Post-state RTC writeback was refused (code %d)", (int)result);
        }
    }

    /* A refused RTC buffer stays byte-exact; accepted regions regain the stamp from publication. */
    if (rtc_pending && !game.rtc_import_refused)
        memcpy(game.rtc + GBB_RTC_BLOCK_SIZE, game.state_rtc_stamp, sizeof(game.state_rtc_stamp));
    disarm_state_writeback();
}

/* A header byte, or -1 when the content does not reach it. */
static int header_byte(const uint8_t *rom, size_t size, size_t offset)
{
    return rom && offset < size ? rom[offset] : -1;
}

/* One sentence about the emulator, then the technical detail in brackets. The wording names what GabbaBoy
 * does not support and never blames the player or the file. */
static void describe_refusal(char *out, size_t capacity, gbb_error error, const uint8_t *rom, size_t size)
{
    const int type = header_byte(rom, size, 0x147);
    const int rom_code = header_byte(rom, size, 0x148);
    const int ram_code = header_byte(rom, size, 0x149);
    const int checksum = header_byte(rom, size, 0x14D);
    const int mode = header_byte(rom, size, 0x143);
    switch (error) {
    case GBB_INVALID_ROM:
        snprintf(out, capacity, "GabbaBoy could not start this game because its cartridge header does not "
                 "check out [header checksum $%02X, %zu bytes]", (unsigned)(checksum < 0 ? 0 : checksum), size);
        break;
    case GBB_ROM_TRUNCATED:
        snprintf(out, capacity, "GabbaBoy could not start this game because it has less cartridge data than "
                 "its header declares [%zu bytes]", size);
        break;
    case GBB_ROM_TOO_LARGE:
        snprintf(out, capacity, "GabbaBoy does not support a cartridge this large yet [%zu bytes, type $%02X]",
                 size, (unsigned)(type < 0 ? 0 : type));
        break;
    case GBB_ROM_SIZE_MISMATCH:
        snprintf(out, capacity, "GabbaBoy could not start this game because its size does not match its "
                 "header [%zu bytes, size code $%02X]", size, (unsigned)(rom_code < 0 ? 0 : rom_code));
        break;
    case GBB_UNSUPPORTED_CARTRIDGE:
        snprintf(out, capacity, "GabbaBoy does not support this kind of cartridge yet [cartridge type $%02X]",
                 (unsigned)(type < 0 ? 0 : type));
        break;
    case GBB_UNSUPPORTED_CARTRIDGE_VARIANT:
        snprintf(out, capacity, "GabbaBoy does not support this cartridge wiring yet [cartridge type $%02X, "
                 "unsupported wiring]", (unsigned)(type < 0 ? 0 : type));
        break;
    case GBB_UNSUPPORTED_ROM_SIZE:
        snprintf(out, capacity, "GabbaBoy does not support this cartridge size yet [ROM size code $%02X]",
                 (unsigned)(rom_code < 0 ? 0 : rom_code));
        break;
    case GBB_UNSUPPORTED_RAM_SIZE:
        snprintf(out, capacity, "GabbaBoy does not support this cartridge memory size yet [RAM size code $%02X]",
                 (unsigned)(ram_code < 0 ? 0 : ram_code));
        break;
    case GBB_UNSUPPORTED_EXECUTION_MODE:
        snprintf(out, capacity, "GabbaBoy does not support this cartridge's console mode yet [mode flag $%02X "
                 "at $0143]", (unsigned)(mode < 0 ? 0 : mode));
        break;
    case GBB_OUT_OF_MEMORY:
        snprintf(out, capacity, "GabbaBoy ran out of memory while starting this game [allocation failed]");
        break;
    default:
        snprintf(out, capacity, "GabbaBoy could not start this game [core error %d]", (int)error);
        break;
    }
}

static const char *stop_name(gbb_stop_reason reason)
{
    switch (reason) {
    case GBB_STOP_UNSUPPORTED_OPCODE: return "unsupported opcode";
    case GBB_STOP_UNSUPPORTED_BUS: return "unsupported bus operation";
    case GBB_STOP_INVALID_STATE: return "invalid machine state";
    case GBB_STOP_LOCKUP: return "CPU lockup";
    case GBB_STOP_OUTPUT_FULL: return "audio output buffer full";
    case GBB_STOP_NO_PROGRESS: return "no progress";
    default: return "unexpected stop reason";
    }
}

void retro_set_environment(retro_environment_t cb) { environment = cb; }
void retro_set_video_refresh(retro_video_refresh_t cb) { video = cb; }
void retro_set_audio_sample(retro_audio_sample_t cb) { audio = cb; }
void retro_set_audio_sample_batch(retro_audio_sample_batch_t cb) { audio_batch = cb; }
void retro_set_input_poll(retro_input_poll_t cb) { input_poll = cb; }
void retro_set_input_state(retro_input_state_t cb) { input_state = cb; }
unsigned retro_api_version(void) { return RETRO_API_VERSION; }
unsigned retro_get_region(void) { return RETRO_REGION_NTSC; }

void retro_init(void)
{
    struct retro_log_callback logger = {0};
    if (environment && environment(RETRO_ENVIRONMENT_GET_LOG_INTERFACE, &logger))
        frontend_log = logger.log;
    joypad_enabled = true;
}

void retro_unload_game(void)
{
    gbb_destroy(game.instance);
    free(game.save_ram);
    free(game.rtc);
    free(game.battery_snapshot);
    memset(&game, 0, sizeof(game));
}

void retro_deinit(void)
{
    retro_unload_game();
    frontend_log = NULL;
}

void retro_get_system_info(struct retro_system_info *info)
{
    *info = (struct retro_system_info){
        .library_name = "GabbaBoy",
        .library_version = GABBABOY_LIBRETRO_VERSION,
        .valid_extensions = "gb|gbc|dmg|cgb",
        .need_fullpath = false,
        .block_extract = false,
    };
}

void retro_get_system_av_info(struct retro_system_av_info *info)
{
    *info = (struct retro_system_av_info){
        .geometry = {WIDTH, HEIGHT, WIDTH, HEIGHT, (float)WIDTH / HEIGHT},
        .timing = {8388608.0 / FRAME_TICKS, 48000.0},
    };
}

void retro_set_controller_port_device(unsigned port, unsigned device)
{
    if (port == 0)
        joypad_enabled = (device & RETRO_DEVICE_MASK) == RETRO_DEVICE_JOYPAD;
}

bool retro_load_game(const struct retro_game_info *content)
{
    enum retro_pixel_format pixel_format = RETRO_PIXEL_FORMAT_XRGB8888;
    if (!content || !content->data || content->size == 0) {
        show_message(RETRO_LOG_ERROR, "GabbaBoy was given no game to run [no cartridge data]");
        return false;
    }
    if (!environment || !environment(RETRO_ENVIRONMENT_SET_PIXEL_FORMAT, &pixel_format)) {
        show_message(RETRO_LOG_ERROR, "Your frontend cannot show the picture format GabbaBoy needs "
                     "[XRGB8888 was refused]");
        return false;
    }

    const uint8_t *rom = content->data;
    gbb_profile profile = content->size > 0x143 && (rom[0x143] & 0x80)
        ? GBB_PROFILE_CGB_CPU_E : GBB_PROFILE_DMG_CPU_B;
    gbb_info info = {.struct_size = sizeof(info)};
    gbb_error result = gbb_probe_rom(profile, rom, content->size, &info);
    gbb_instance *instance = NULL;
    if (result == GBB_OK)
        result = gbb_create(profile, &instance);
    if (result == GBB_OK)
        result = gbb_load_rom(instance, rom, content->size);
    if (result != GBB_OK) {
        char text[MESSAGE_CAPACITY];
        describe_refusal(text, sizeof(text), result, rom, content->size);
        show_message(RETRO_LOG_ERROR, text);
        gbb_destroy(instance);
        return false;
    }

    size_t state_payload_size = 0u;
    const gbb_error state_size_result = adapter_state_size(instance, &state_payload_size);
    if (state_size_result != GBB_OK || state_payload_size == 0u ||
        state_payload_size > SIZE_MAX - STATE_ENVELOPE_SIZE) {
        gbb_destroy(instance);
        show_message(RETRO_LOG_ERROR, "GabbaBoy could not prepare save states for this game "
                     "[state size unavailable]");
        return false;
    }
    const size_t state_size = STATE_ENVELOPE_SIZE + state_payload_size;

    const bool has_battery = (info.flags & GBB_INFO_HAS_BATTERY) != 0u;
    const bool has_rtc = (info.flags & GBB_INFO_HAS_RTC) != 0u;
    const size_t save_ram_size = has_battery ? (size_t)info.ram_size_bytes : 0u;
    const size_t core_rtc_size = has_rtc ? (size_t)GBB_RTC_BLOCK_SIZE : 0u;
    if (save_ram_size > SIZE_MAX - core_rtc_size || (has_rtc && !has_battery)) {
        gbb_destroy(instance);
        show_message(RETRO_LOG_ERROR, "GabbaBoy could not prepare the save area "
                     "[inconsistent cartridge metadata]");
        return false;
    }
    const size_t expected_battery_size = save_ram_size + core_rtc_size;
    size_t battery_snapshot_size = 0u;
    const gbb_error battery_size_result = gbb_battery_size(instance, &battery_snapshot_size);
    if ((battery_size_result != GBB_OK && battery_size_result != GBB_NO_BATTERY) ||
        (battery_size_result == GBB_NO_BATTERY && (has_battery || expected_battery_size != 0u)) ||
        (battery_size_result == GBB_OK && battery_snapshot_size != expected_battery_size)) {
        gbb_destroy(instance);
        show_message(RETRO_LOG_ERROR, "GabbaBoy could not prepare the save area "
                     "[inconsistent cartridge metadata]");
        return false;
    }
    if (battery_size_result == GBB_NO_BATTERY)
        battery_snapshot_size = 0u;

    uint8_t *candidate_save_ram = save_ram_size ? malloc(save_ram_size) : NULL;
    uint8_t *candidate_rtc = has_rtc ? malloc(RTC_REGION_SIZE) : NULL;
    uint8_t *candidate_snapshot = battery_snapshot_size ? malloc(battery_snapshot_size) : NULL;
    if ((save_ram_size && !candidate_save_ram) || (has_rtc && !candidate_rtc) ||
        (battery_snapshot_size && !candidate_snapshot)) {
        free(candidate_save_ram);
        free(candidate_rtc);
        free(candidate_snapshot);
        gbb_destroy(instance);
        show_message(RETRO_LOG_ERROR, "GabbaBoy ran out of memory while preparing the save area "
                     "[battery buffers]");
        return false;
    }
    if (battery_snapshot_size != 0u &&
        adapter_copy_battery(instance, candidate_snapshot, battery_snapshot_size) != GBB_OK) {
        free(candidate_save_ram);
        free(candidate_rtc);
        free(candidate_snapshot);
        gbb_destroy(instance);
        show_message(RETRO_LOG_ERROR, "GabbaBoy could not prepare the save area "
                     "[initial battery snapshot failed]");
        return false;
    }
    if (save_ram_size != 0u)
        memcpy(candidate_save_ram, candidate_snapshot, save_ram_size);
    if (has_rtc) {
        memcpy(candidate_rtc, candidate_snapshot + save_ram_size, GBB_RTC_BLOCK_SIZE);
        memset(candidate_rtc + GBB_RTC_BLOCK_SIZE, 0, RTC_STAMP_SIZE);
    }

    retro_unload_game();
    game.instance = instance;
    game.profile = profile;
    game.state_size = state_size;
    game.state_payload_size = state_payload_size;
    game.save_ram = candidate_save_ram;
    game.save_ram_size = save_ram_size;
    game.rtc = candidate_rtc;
    game.rtc_size = has_rtc ? RTC_REGION_SIZE : 0u;
    game.battery_snapshot = candidate_snapshot;
    game.battery_snapshot_size = battery_snapshot_size;
    game.import_pending = battery_snapshot_size != 0u;
    environment(RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS, (void *)descriptors);
    log_message(RETRO_LOG_INFO, "loaded %s; mapper header $%02X, %zu ROM bytes, %zu save bytes, %zu clock bytes",
                profile == GBB_PROFILE_DMG_CPU_B ? "DMG-CPU-B" : "CGB-CPU-E",
                (unsigned)info.cartridge_type, content->size, save_ram_size, game.rtc_size);
    return true;
}

static void read_joypad(void)
{
    const size_t button_count = sizeof(button_map) / sizeof(button_map[0]);
    unsigned pressed = 0;
    if (joypad_enabled && input_state) {
        for (size_t i = 0; i < button_count; ++i) {
            if (input_state(0, RETRO_DEVICE_JOYPAD, 0, button_map[i].retro_id))
                pressed |= 1u << button_map[i].button;
        }
    }
    /* The restored native queue can disagree even when the admitted mask matches the frontend. */
    const bool force_resend = game.force_input_resend;
    if (pressed == game.buttons && !force_resend)
        return;

    gbb_input_clock clock = {.struct_size = sizeof(clock)};
    if (gbb_get_input_clock(game.instance, &clock) != GBB_OK)
        return;
    gbb_input_event events[sizeof(button_map) / sizeof(button_map[0]) + 1];
    size_t count = 0;
    if (game.stopped && (pressed & ~game.buttons))
        events[count++] = (gbb_input_event){clock.last_queued_half_dots, GBB_INPUT_STOP_WAKE, 1};

    for (size_t i = 0; i < button_count; ++i) {
        gbb_button button = button_map[i].button;
        const unsigned mask = 1u << button;
        if (force_resend || ((pressed ^ game.buttons) & mask)) {
            gbb_input_event_kind kind = pressed & mask ? GBB_INPUT_BUTTON_PRESS : GBB_INPUT_BUTTON_RELEASE;
            events[count++] = (gbb_input_event){clock.last_queued_half_dots, kind, (uint8_t)button};
        }
    }
    gbb_error result = gbb_queue_events(game.instance, events, count);
    if (result == GBB_OK) {
        game.buttons = pressed;
        game.force_input_resend = false;
    } else {
        log_message(RETRO_LOG_WARN, "controller input was not admitted (%d)", (int)result);
    }
}

static void render(void)
{
    gbb_frame_info info;
    if (game.profile == GBB_PROFILE_DMG_CPU_B) {
        uint8_t shades[WIDTH * HEIGHT];
        if (gbb_copy_frame(game.instance, shades, sizeof(shades), WIDTH, &info) != GBB_OK)
            return;
        for (size_t i = 0; i < WIDTH * HEIGHT; ++i)
            game.pixels[i] = (uint32_t)(255u - shades[i] * 85u) * 0x010101u;
    } else {
        uint16_t rgb[WIDTH * HEIGHT];
        if (gbb_copy_frame_rgb555(game.instance, rgb, sizeof(rgb), WIDTH * sizeof(rgb[0]), &info) != GBB_OK)
            return;
        for (size_t i = 0; i < WIDTH * HEIGHT; ++i) {
            uint32_t r = rgb[i] & 31u;
            uint32_t g = (rgb[i] >> 5) & 31u;
            uint32_t b = (rgb[i] >> 10) & 31u;
            game.pixels[i] = ((r << 3 | r >> 2) << 16) | ((g << 3 | g >> 2) << 8) | (b << 3 | b >> 2);
        }
    }
}

static void send_audio(const gbb_audio_frame *frames, size_t count)
{
    if (count == 0)
        return;
    if (audio_batch) {
        int16_t samples[2 * AUDIO_CAPACITY];
        for (size_t i = 0; i < count; ++i) {
            samples[2 * i] = frames[i].left;
            samples[2 * i + 1] = frames[i].right;
        }
        (void)audio_batch(samples, count);
    } else if (audio) {
        for (size_t i = 0; i < count; ++i)
            audio(frames[i].left, frames[i].right);
    }
}

/* While STOP holds the oscillator the core produces no sound for the time it passes. Deliver that time as
 * silence at 48000 frames per 8388608 master half-dots, carrying the fraction so no call runs short or long. */
static void pad_silence(uint64_t half_dots, size_t delivered)
{
    static const gbb_audio_frame silence[AUDIO_CAPACITY];
    game.silence_carry += half_dots * 48000u;
    const uint64_t owed = game.silence_carry / 8388608u;
    game.silence_carry %= 8388608u;
    if (owed > delivered)
        send_audio(silence, owed - delivered > AUDIO_CAPACITY ? AUDIO_CAPACITY : (size_t)(owed - delivered));
}

/* A pass that returns only part of a frame is normal: the core stops after each HALT, when a STOP begins,
 * when the audio buffer fills, and a locked CPU still consumes its budget. Only a machine that is in an
 * invalid state, or cannot advance and says nothing about it, ends the session. */
static bool fatal_reason(const gbb_run_result *result, size_t frames)
{
    switch (result->reason) {
    case GBB_STOP_BUDGET:
    case GBB_STOP_HALTED_IDLE:
    case GBB_STOP_OUTPUT_FULL:
    case GBB_STOP_FRAME_COMPLETE:
    case GBB_STOP_STOPPED:
    case GBB_STOP_LOCKUP:
        return false;
    case GBB_STOP_NO_PROGRESS:
        return result->consumed_half_dots == 0 && frames == 0;
    default:
        return true;
    }
}

/* Run one video frame of guest time. The frame-bounded core call ends at the PPU completion; the
 * extra longest-instruction slack lets the instruction that crosses the boundary run, so a frame
 * that completes is always the frame this call renders. */
static void run_frame(void)
{
    gbb_audio_frame frames[AUDIO_CAPACITY];
    const uint64_t budget = (uint64_t)((int64_t)FRAME_TICKS + game.frame_debt + LONGEST_STEP_TICKS);
    uint64_t used = 0;
    unsigned idle_passes = 0;

    /* Two passes in a row that neither advance time nor return audio end the frame. */
    while (used < budget && idle_passes < 2u) {
        size_t count = 0;
        gbb_run_result result;
#if defined(GABBABOY_LIBRETRO_TEST)
        if (!gbb_libretro_test_run_result(&result))
#endif
            result = gbb_run_audio_frame(game.instance, budget - used, frames, AUDIO_CAPACITY, &count);
        used += result.consumed_half_dots;
        send_audio(frames, count);
        if (result.reason == GBB_STOP_STOPPED)
            pad_silence(result.consumed_half_dots, count);
        idle_passes = result.consumed_half_dots == 0 && count == 0 ? idle_passes + 1u : 0u;
        /* The machine's own STOP state, not the reason: a STOP that also completed the frame returns
         * GBB_STOP_FRAME_COMPLETE while the machine stays stopped, so the next input must still wake it. */
        game.stopped = gbb_is_stopped(game.instance) != 0;

        /* A completed frame ends the video frame; it is never a fatal condition. */
        if (result.reason == GBB_STOP_FRAME_COMPLETE)
            break;
        if (result.reason == GBB_STOP_LOCKUP && !game.lockup_reported) {
            char text[MESSAGE_CAPACITY];
            game.lockup_reported = true;
            snprintf(text, sizeof(text), "The game's processor locked up [illegal opcode $%02X at PC $%04X]",
                     (unsigned)result.lockup_opcode, (unsigned)result.lockup_pc);
            show_message(RETRO_LOG_ERROR, text);
        }
        if (fatal_reason(&result, count)) {
            char text[MESSAGE_CAPACITY];
            game.fatal = true;
            snprintf(text, sizeof(text), "GabbaBoy stopped this game because it reached a state it cannot "
                     "continue from [%s, code %d]", stop_name(result.reason), (int)result.reason);
            show_message(RETRO_LOG_ERROR, text);
            break;
        }
    }

    /* The debt is measured against the frame target without the instruction slack: a completed frame
     * that overshot carries a short repayment into the next call. A shortfall larger than one
     * instruction is dropped; an overshoot larger than one instruction is clamped to the bound. */
    const int64_t left = (int64_t)FRAME_TICKS + game.frame_debt - (int64_t)used;
    if (left < -LONGEST_STEP_TICKS)
        game.frame_debt = -LONGEST_STEP_TICKS;
    else if (left > LONGEST_STEP_TICKS)
        game.frame_debt = 0;
    else
        game.frame_debt = left;
}

void retro_run(void)
{
    if (!game.instance)
        return;
    if (input_poll)
        input_poll();
    if (!game.fatal) {
        reconcile_state_writeback();
        if (game.import_pending)
            import_battery_regions();
        read_joypad();
        run_frame();
        refresh_battery_regions(false);
        render();
    }
    if (video)
        video(game.pixels, WIDTH, HEIGHT, WIDTH * sizeof(game.pixels[0]));
}

#if defined(GABBABOY_LIBRETRO_TEST)
/* Test-only: report the instance clock and the last completed frame's phase so the harness can
 * prove the frame-complete boundary. The release module never compiles or exports this symbol;
 * the portable test module builds the same source with GABBABOY_LIBRETRO_TEST and default
 * visibility, so the measurement host can read it without a second adapter definition. */
void gbb_libretro_test_frame_phase(uint64_t *now, uint64_t *completion, uint64_t *generation)
{
    if (now)
        *now = 0;
    if (completion)
        *completion = 0;
    if (generation)
        *generation = 0;
    if (!game.instance)
        return;
    if (now) {
        gbb_input_clock clock = {0};
        clock.struct_size = sizeof(clock);
        if (gbb_get_input_clock(game.instance, &clock) == GBB_OK)
            *now = clock.now_half_dots;
    }
    /* One static scratch frame: the core allocates nothing and the caller owns no buffer. */
    static uint16_t scratch[WIDTH * HEIGHT];
    gbb_frame_info info;
    memset(&info, 0, sizeof(info));
    const gbb_error result = game.profile == GBB_PROFILE_DMG_CPU_B
        ? gbb_copy_frame(game.instance, (uint8_t *)scratch, sizeof(scratch), WIDTH, &info)
        : gbb_copy_frame_rgb555(game.instance, scratch, sizeof(scratch), WIDTH * sizeof(scratch[0]), &info);
    if (result == GBB_OK) {
        if (completion)
            *completion = info.completion_half_dots;
        if (generation)
            *generation = info.generation;
    }
}
#endif

void retro_reset(void)
{
    if (!game.instance)
        return;
    reconcile_state_writeback();
    if (gbb_reset(game.instance) == GBB_OK) {
        game.buttons = 0;
        game.force_input_resend = false;
        game.frame_debt = 0;
        game.silence_carry = 0;
        game.stopped = false;
        game.fatal = false;
        game.lockup_reported = false;
        memset(game.pixels, 0, sizeof(game.pixels));
    }
}

void *retro_get_memory_data(unsigned id)
{
    if (id == RETRO_MEMORY_SAVE_RAM)
        return game.save_ram;
    if (id == RETRO_MEMORY_RTC)
        return game.rtc;
    return NULL;
}

size_t retro_get_memory_size(unsigned id)
{
    if (id == RETRO_MEMORY_SAVE_RAM)
        return game.save_ram_size;
    if (id == RETRO_MEMORY_RTC)
        return game.rtc_size;
    return 0;
}

size_t retro_serialize_size(void)
{
    return state_lifetime_ready() ? game.state_size : 0u;
}

bool retro_serialize(void *data, size_t len)
{
    if (!state_lifetime_ready() || data == NULL || len < game.state_size ||
        game.frame_debt < -STATE_DEBT_LIMIT || game.frame_debt > STATE_DEBT_LIMIT ||
        game.silence_carry >= STATE_SILENCE_CARRY_LIMIT || game.buttons > UINT8_MAX)
        return false;

    reconcile_state_writeback();
    if (game.import_pending)
        import_battery_regions();

    uint8_t *output = data;
    if (gbb_save_state(game.instance, output + STATE_ENVELOPE_SIZE, game.state_payload_size) != GBB_OK)
        return false;

    uint8_t header[STATE_ENVELOPE_SIZE] = {0};
    header[0] = 'G';
    header[1] = 'B';
    header[2] = 'L';
    header[3] = 'R';
    header[4] = STATE_ENVELOPE_VERSION;
    header[5] = (uint8_t)((game.stopped ? 1u : 0u) | (game.lockup_reported ? 2u : 0u));
    header[6] = (uint8_t)game.buttons;
    state_write_u32_le(header + 8u, (uint32_t)(int32_t)game.frame_debt);
    state_write_u32_le(header + 12u, (uint32_t)game.silence_carry);
    state_write_u32_le(header + 16u, state_crc32_iso_hdlc_header(header));
    memcpy(output, header, sizeof(header));
    return true;
}

bool retro_unserialize(const void *data, size_t len)
{
    if (!state_lifetime_ready() || data == NULL)
        return false;
    if (len != game.state_size) {
        state_refusal_message(GBB_STATE_SIZE_MISMATCH);
        return false;
    }

    const uint8_t *bytes = data;
    if (!state_header_valid(bytes)) {
        state_refusal_message(GBB_STATE_BAD_FORMAT);
        return false;
    }

    const gbb_error load_result =
        gbb_load_state(game.instance, bytes + STATE_ENVELOPE_SIZE, game.state_payload_size);
    if (load_result != GBB_OK) {
        state_refusal_message(load_result);
        return false;
    }

    game.stopped = (bytes[5] & 1u) != 0u;
    game.lockup_reported = (bytes[5] & 2u) != 0u;
    game.buttons = bytes[6];
    game.frame_debt = bytes[4] == 1u
        ? (int64_t)state_read_u32_le(bytes + 8u)
        : (int64_t)state_read_i32_le(bytes + 8u);
    game.silence_carry = state_read_u32_le(bytes + 12u);
    game.force_input_resend = true;
    game.fatal = false;
    disarm_state_writeback();
    game.import_pending = false;
    memset(game.pixels, 0, sizeof(game.pixels));
    render();
    refresh_battery_regions(true);
    return true;
}
void retro_cheat_reset(void) {}
void retro_cheat_set(unsigned index, bool enabled, const char *code)
{
    (void)index;
    (void)enabled;
    (void)code;
}
bool retro_load_game_special(unsigned type, const struct retro_game_info *info, size_t count)
{
    (void)type;
    (void)info;
    (void)count;
    return false;
}
