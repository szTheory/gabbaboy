/* A fake libretro frontend: only retro_* entry points are called, and everything the adapter delivers is
 * recorded by the callbacks below. ROMs are built at run time; nothing binary is committed.
 *
 * Every failing check prints "FAIL <case>: file:line expr" and exits 1, so a mutated adapter is told apart
 * from a crash. Unknown case names exit 2. */
#include "libretro.h"
#include "gabbaboy/gabbaboy.h"

#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { WIDTH = 160, HEIGHT = 144, ROM_BYTES = 32768, FRAME_HALF_DOTS = 140448,
       FIRST_FRAME_HALF_DOTS = 131328, LONGEST_STEP_TICKS = 48 };
enum { STATE_REPLAY_FRAMES = 6, STATE_REPLAY_AUDIO_LIMIT = 1024 };

static const char *g_case = "?";
static const char *g_info_path;

#define REQUIRE(x) do { if (!(x)) { \
    printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, #x); return 1; \
} } while (0)

static struct {
    unsigned video_calls;
    uint64_t audio_frames;
    uint64_t audio_loud;    /* audio samples that are not zero */
    uint32_t pixels[WIDTH * HEIGHT];
    unsigned messages;      /* on-screen messages, either interface */
    int message_extended;   /* the last one used the extended interface */
    unsigned message_time;  /* its duration: milliseconds (extended) or frames (basic) */
    char message[512];
    unsigned log_lines;
    char log[4096];         /* every log line, concatenated */
} seen;

/* State replay opts into a small, bounded copy of the actual callback output. Ordinary adapter cases
 * retain the inexpensive counters above. */
struct state_output_capture {
    unsigned frame_count;
    unsigned video_calls[STATE_REPLAY_FRAMES];
    size_t audio_frames[STATE_REPLAY_FRAMES];
    uint32_t pixels[STATE_REPLAY_FRAMES][WIDTH * HEIGHT];
    int16_t pcm[STATE_REPLAY_FRAMES][STATE_REPLAY_AUDIO_LIMIT * 2u];
    bool overflow;
};

static struct state_output_capture state_output_captures[2];
static struct state_output_capture *active_state_capture;

/* What the fake frontend offers: a message interface version (-1: no answer at all) and whether it accepts
 * the pixel format. */
static int g_message_version = 1;
static int g_refuse_xrgb;
static int64_t g_fake_unix_time;
static bool g_fake_unix_time_available;
static unsigned g_fake_unix_time_calls;
static unsigned g_battery_import_calls;
static unsigned g_battery_import_fail_call;
static unsigned g_battery_import_failures;
static unsigned g_battery_copy_calls;
static unsigned g_battery_copy_fail_call;
static unsigned g_battery_copy_failures;
static bool g_battery_copy_fail_no_write;
static unsigned g_state_size_calls;
static unsigned g_input_poll_calls;
static bool g_inject_invalid_state_once;

enum { TEST_RTC_REGION_SIZE = 29 };
static struct {
    uint8_t ram[65536];
    size_t ram_size;
    uint8_t rtc[64];
    size_t rtc_size;
    bool rtc_present;
} g_frontend_store;

/* The adapter's private test seam. Production builds do not export this function. */
bool gbb_libretro_test_time(int64_t *out)
{
    ++g_fake_unix_time_calls;
    if (!out || !g_fake_unix_time_available)
        return false;
    *out = g_fake_unix_time;
    return true;
}

/* The adapter's test-only seam can fail one exact import without changing core battery semantics. */
gbb_error gbb_libretro_test_import_battery(gbb_instance *instance, const uint8_t *bytes, size_t size)
{
    ++g_battery_import_calls;
    if (g_battery_import_fail_call != 0u && g_battery_import_calls == g_battery_import_fail_call) {
        ++g_battery_import_failures;
        return GBB_INVALID_ARGUMENT;
    }
    return gbb_import_battery(instance, bytes, size);
}

/* Inject one failed snapshot and poison only the adapter's private output buffer. */
gbb_error gbb_libretro_test_copy_battery(const gbb_instance *instance, uint8_t *bytes, size_t capacity)
{
    ++g_battery_copy_calls;
    if (g_battery_copy_fail_call != 0u && g_battery_copy_calls == g_battery_copy_fail_call) {
        ++g_battery_copy_failures;
        if (!g_battery_copy_fail_no_write && bytes != NULL && capacity <= 65536u)
            memset(bytes, 0xC7, capacity);
        return GBB_INVALID_ARGUMENT;
    }
    return gbb_copy_battery(instance, bytes, capacity);
}

/* Count only candidate-admission queries so lifecycle checks can prove the callback reads the cached size. */
gbb_error gbb_libretro_test_state_size(const gbb_instance *instance, size_t *out_size)
{
    ++g_state_size_calls;
    return gbb_state_size(instance, out_size);
}

/* The test adapter can inject one terminal run result at the exact core-call boundary. */
bool gbb_libretro_test_run_result(gbb_run_result *out)
{
    if (out == NULL || !g_inject_invalid_state_once)
        return false;
    g_inject_invalid_state_once = false;
    *out = (gbb_run_result){.reason = GBB_STOP_INVALID_STATE};
    return true;
}

static void frontend_log(enum retro_log_level level, const char *format, ...)
{
    char line[512];
    va_list args;
    (void)level;
    va_start(args, format);
    vsnprintf(line, sizeof(line), format, args);
    va_end(args);
    ++seen.log_lines;
    if (strlen(seen.log) + strlen(line) < sizeof(seen.log))
        strcat(seen.log, line);
}

static bool environment(unsigned command, void *data)
{
    switch (command) {
    case RETRO_ENVIRONMENT_SET_PIXEL_FORMAT:
        return !g_refuse_xrgb && *(const enum retro_pixel_format *)data == RETRO_PIXEL_FORMAT_XRGB8888;
    case RETRO_ENVIRONMENT_GET_LOG_INTERFACE:
        ((struct retro_log_callback *)data)->log = frontend_log;
        return true;
    case RETRO_ENVIRONMENT_GET_MESSAGE_INTERFACE_VERSION:
        if (g_message_version < 0)
            return false;
        *(unsigned *)data = (unsigned)g_message_version;
        return true;
    case RETRO_ENVIRONMENT_SET_MESSAGE_EXT: {
        const struct retro_message_ext *message = data;
        ++seen.messages;
        seen.message_extended = 1;
        seen.message_time = message->duration;
        snprintf(seen.message, sizeof(seen.message), "%s", message->msg);
        return true;
    }
    case RETRO_ENVIRONMENT_SET_MESSAGE: {
        const struct retro_message *message = data;
        ++seen.messages;
        seen.message_extended = 0;
        seen.message_time = message->frames;
        snprintf(seen.message, sizeof(seen.message), "%s", message->msg);
        return true;
    }
    default:
        return command == RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS;
    }
}

static void video(const void *data, unsigned width, unsigned height, size_t pitch)
{
    ++seen.video_calls;
    if (data == NULL || width != WIDTH || height != HEIGHT)
        return;
    if (active_state_capture != NULL && active_state_capture->frame_count < STATE_REPLAY_FRAMES) {
        const unsigned frame = active_state_capture->frame_count;
        ++active_state_capture->video_calls[frame];
        for (size_t y = 0; y < HEIGHT; ++y)
            memcpy(active_state_capture->pixels[frame] + y * WIDTH,
                   (const uint8_t *)data + y * pitch, WIDTH * sizeof(uint32_t));
    }
    for (size_t y = 0; y < HEIGHT; ++y)
        memcpy(seen.pixels + y * WIDTH, (const uint8_t *)data + y * pitch, WIDTH * sizeof(seen.pixels[0]));
}

static size_t audio_batch(const int16_t *samples, size_t frames)
{
    if (active_state_capture != NULL && active_state_capture->frame_count < STATE_REPLAY_FRAMES) {
        const unsigned frame = active_state_capture->frame_count;
        const size_t stored = active_state_capture->audio_frames[frame];
        if (frames > STATE_REPLAY_AUDIO_LIMIT - stored) {
            active_state_capture->overflow = true;
        } else {
            memcpy(active_state_capture->pcm[frame] + stored * 2u, samples,
                   frames * 2u * sizeof(samples[0]));
            active_state_capture->audio_frames[frame] += frames;
        }
    }
    for (size_t i = 0; i < 2u * frames; ++i)
        seen.audio_loud += samples[i] != 0;
    seen.audio_frames += frames;
    return frames;
}

static void input_poll(void) { ++g_input_poll_calls; }

static int g_pressed = -1; /* the retro joypad id held down, or -1 */
static bool g_pressed_mask_enabled;
static unsigned g_pressed_mask;

static int16_t input_state(unsigned port, unsigned device, unsigned index, unsigned id)
{
    (void)port;
    (void)device;
    (void)index;
    if (g_pressed_mask_enabled)
        return id < sizeof(g_pressed_mask) * 8u && (g_pressed_mask & (1u << id)) != 0u;
    return g_pressed >= 0 && (unsigned)g_pressed == id;
}

static uint8_t *make_rom(uint8_t cartridge_type, uint8_t ram_code)
{
    uint8_t *rom = calloc(ROM_BYTES, 1u);
    if (rom == NULL)
        return NULL;
    static const uint8_t entry[] = {0x00, 0xC3, 0x50, 0x01}; /* NOP; JP $0150 */
    memcpy(rom + 0x100, entry, sizeof(entry));
    rom[0x147] = cartridge_type;
    rom[0x149] = ram_code;
    return rom;
}

static void fix_checksum(uint8_t *rom)
{
    uint8_t checksum = 0;
    for (size_t i = 0x134; i <= 0x14C; ++i)
        checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14D] = checksum;
}

/* Fill in the header checksum and hand the image to the adapter as a frontend would. */
static int start(uint8_t *rom)
{
    fix_checksum(rom);
    memset(&seen, 0, sizeof(seen));
    retro_set_environment(environment);
    retro_set_video_refresh(video);
    retro_set_audio_sample_batch(audio_batch);
    retro_set_input_poll(input_poll);
    retro_set_input_state(input_state);
    retro_init();
    const struct retro_game_info content = {NULL, rom, ROM_BYTES, NULL};
    const bool loaded = retro_load_game(&content);
    free(rom);
    return loaded ? 0 : 1;
}

/* Model RetroArch's save loading: it copies only a positive file prefix after load and before the first
 * frame, truncating longer files at the adapter's advertised memory size. */
static void frontend_load_store(void)
{
    uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    const size_t ram_size = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
    if (ram && ram_size && g_frontend_store.ram_size) {
        const size_t count = g_frontend_store.ram_size < ram_size ? g_frontend_store.ram_size : ram_size;
        memcpy(ram, g_frontend_store.ram, count);
    }

    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    const size_t rtc_size = retro_get_memory_size(RETRO_MEMORY_RTC);
    if (rtc && rtc_size && g_frontend_store.rtc_present && g_frontend_store.rtc_size) {
        const size_t count = g_frontend_store.rtc_size < rtc_size ? g_frontend_store.rtc_size : rtc_size;
        memcpy(rtc, g_frontend_store.rtc, count);
    }
}

/* Model the frontend writing whole, currently advertised regions before it unloads the game. */
static void frontend_save_and_unload(void)
{
    const uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    const size_t ram_size = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
    if (ram && ram_size <= sizeof(g_frontend_store.ram)) {
        memcpy(g_frontend_store.ram, ram, ram_size);
        g_frontend_store.ram_size = ram_size;
    }

    const uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    const size_t rtc_size = retro_get_memory_size(RETRO_MEMORY_RTC);
    if (rtc && rtc_size <= sizeof(g_frontend_store.rtc)) {
        memcpy(g_frontend_store.rtc, rtc, rtc_size);
        g_frontend_store.rtc_size = rtc_size;
        g_frontend_store.rtc_present = true;
    }
    retro_unload_game();
}

static void write_i64_le(uint8_t bytes[8], int64_t value)
{
    const uint64_t encoded = (uint64_t)value;
    for (unsigned i = 0; i < 8u; ++i)
        bytes[i] = (uint8_t)(encoded >> (i * 8u));
}

static unsigned count_text(const char *text, const char *needle)
{
    unsigned count = 0;
    size_t length = strlen(needle);
    while ((text = strstr(text, needle)) != NULL) {
        ++count;
        text += length;
    }
    return count;
}

static void set_saved_at(int64_t value)
{
    write_i64_le(g_frontend_store.rtc + GBB_RTC_BLOCK_SIZE, value);
}

static bool saved_at_is(int64_t value)
{
    uint8_t expected[8];
    write_i64_le(expected, value);
    const uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    const uint8_t *stamp = rtc ? rtc + GBB_RTC_BLOCK_SIZE
                               : g_frontend_store.rtc + GBB_RTC_BLOCK_SIZE;
    return memcmp(stamp, expected, sizeof(expected)) == 0;
}

static int start_rtc_observer(void)
{
    static const uint8_t observer[] = {
        0x3E, 0x0A,                   /* enable cartridge RAM and clock */
        0xEA, 0x00, 0x00,
        0xAF,
        0xEA, 0x00, 0x40,             /* RAM bank 0 */
        0xFA, 0x00, 0xA0,
        0xEA, 0x02, 0xA0,             /* retain guest RAM marker */
        0xAF,                         /* latch clock */
        0xEA, 0x00, 0x60,
        0x3E, 0x01,
        0xEA, 0x00, 0x60,
        0x3E, 0x08,
        0xEA, 0x00, 0x40,
        0xFA, 0x00, 0xA0,
        0x57,                         /* D = seconds */
        0x3E, 0x0B,
        0xEA, 0x00, 0x40,
        0xFA, 0x00, 0xA0,
        0x47,                         /* B = day low */
        0x3E, 0x0C,
        0xEA, 0x00, 0x40,
        0xFA, 0x00, 0xA0,
        0x4F,                         /* C = day high and carry */
        0xAF,
        0xEA, 0x00, 0x40,             /* RAM bank 0 */
        0x78,
        0xEA, 0x01, 0xA0,             /* guest-observed day low */
        0x79,
        0xEA, 0x03, 0xA0,             /* guest-observed day high/carry */
        0x7A,
        0xEA, 0x04, 0xA0,             /* guest-observed seconds */
        0x18, 0xFE
    };
    uint8_t *rom = make_rom(0x10, 0x02);
    if (rom == NULL)
        return 1;
    memcpy(rom + 0x150, observer, sizeof(observer));
    if (start(rom) != 0)
        return 1;
    frontend_load_store();
    return 0;
}

static void run_rtc_observer(unsigned frames)
{
    for (unsigned i = 0; i < frames; ++i)
        retro_run();
}

static int battery_relaunch(void)
{
    static const uint8_t first_program[] = {
        0x3E, 0x0A,                   /* LD A,$0A */
        0xEA, 0x00, 0x00,             /* LD ($0000),A: enable cartridge RAM/RTC */
        0xAF,                         /* XOR A */
        0xEA, 0x00, 0x40,             /* LD ($4000),A: select RAM bank 0 */
        0x3E, 0x5A,                   /* LD A,$5A */
        0xEA, 0x00, 0xA0,             /* LD ($A000),A: game progress marker */
        0x3E, 0x08,                   /* LD A,$08: RTC seconds */
        0xEA, 0x00, 0x40,             /* LD ($4000),A */
        0xAF,                         /* XOR A */
        0xEA, 0x00, 0xA0,             /* LD ($A000),A */
        0x3E, 0x09, 0xEA, 0x00, 0x40, /* Select RTC minutes */
        0xAF, 0xEA, 0x00, 0xA0,       /* Clear minutes */
        0x3E, 0x0A, 0xEA, 0x00, 0x40, /* Select RTC hours */
        0xAF, 0xEA, 0x00, 0xA0,       /* Clear hours */
        0x3E, 0x0B, 0xEA, 0x00, 0x40, /* Select RTC day low */
        0xAF, 0xEA, 0x00, 0xA0,       /* Clear day low */
        0x3E, 0x0C, 0xEA, 0x00, 0x40, /* Select RTC day high */
        0xAF, 0xEA, 0x00, 0xA0,       /* Clear day high */
        0xAF, 0xEA, 0x00, 0x60,       /* Latch RTC: write 0 */
        0x3E, 0x01, 0xEA, 0x00, 0x60, /* then write 1 */
        0x18, 0xFE                    /* JR -2 */
    };
    static const uint8_t second_program[] = {
        0x3E, 0x0A,                   /* LD A,$0A */
        0xEA, 0x00, 0x00,             /* LD ($0000),A: enable cartridge RAM/RTC */
        0xAF,                         /* XOR A */
        0xEA, 0x00, 0x40,             /* LD ($4000),A: select RAM bank 0 */
        0xFA, 0x00, 0xA0,             /* LD A,($A000): read marker before writing anything */
        0xEA, 0x02, 0xA0,             /* LD ($A002),A: record what the fresh guest observed */
        0xAF, 0xEA, 0x00, 0x60,       /* Latch RTC: write 0 */
        0x3E, 0x01, 0xEA, 0x00, 0x60, /* then write 1 */
        0x3E, 0x0B, 0xEA, 0x00, 0x40, /* Select latched RTC day low */
        0xFA, 0x00, 0xA0, 0x47,      /* LD A,($A000); LD B,A */
        0xAF, 0xEA, 0x00, 0x40,       /* Select RAM bank 0 for the guest result */
        0x78,                         /* LD A,B */
        0xEA, 0x01, 0xA0,             /* LD ($A001),A: expose day to the test */
        0x18, 0xFE                    /* JR -2 */
    };
    const int64_t initial_time = INT64_C(2000000000);
    g_fake_unix_time = initial_time;
    g_fake_unix_time_available = true;
    memset(&g_frontend_store, 0, sizeof(g_frontend_store));

    uint8_t *rom = make_rom(0x10, 0x02); /* timer + 8 KiB battery RAM */
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, first_program, sizeof(first_program));
    REQUIRE(start(rom) == 0);
    uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    const size_t ram_size = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    const size_t rtc_size = retro_get_memory_size(RETRO_MEMORY_RTC);
    REQUIRE(ram != NULL && ram_size == 8192u);
    REQUIRE(rtc != NULL && rtc_size == TEST_RTC_REGION_SIZE && rtc != ram);
    frontend_load_store();
    for (unsigned frame = 0; frame < 3u; ++frame)
        retro_run();
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == ram);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == rtc);
    REQUIRE(ram[0] == 0x5Au);
    REQUIRE(rtc[0] == 'G' && rtc[1] == 'B' && rtc[2] == 'R' && rtc[3] == 'T');

    frontend_save_and_unload();
    REQUIRE(g_frontend_store.ram_size == 8192u);
    REQUIRE(g_frontend_store.ram[0] == 0x5Au);
    REQUIRE(g_frontend_store.rtc_size == TEST_RTC_REGION_SIZE);
    g_fake_unix_time += INT64_C(259200); /* three closed days */

    rom = make_rom(0x10, 0x02);
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, second_program, sizeof(second_program));
    REQUIRE(start(rom) == 0); /* new adapter instance and independently generated guest */
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    REQUIRE(ram != NULL && retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == 8192u);
    REQUIRE(rtc != NULL && retro_get_memory_size(RETRO_MEMORY_RTC) == TEST_RTC_REGION_SIZE);
    frontend_load_store();
    for (unsigned frame = 0; frame < 3u; ++frame)
        retro_run();
    REQUIRE(ram[2] == 0x5Au); /* the second guest read the original progress marker */
    REQUIRE(ram[1] == 3u);     /* the guest-latched RTC day includes the closed interval */
    frontend_save_and_unload();

    rom = make_rom(0x10, 0x02);
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, second_program, sizeof(second_program));
    REQUIRE(start(rom) == 0); /* no additional host time has elapsed */
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    REQUIRE(ram != NULL && rtc != NULL);
    frontend_load_store();
    for (unsigned frame = 0; frame < 3u; ++frame)
        retro_run();
    REQUIRE(ram[2] == 0x5Au);
    REQUIRE(ram[1] == 3u); /* the previously applied three days are not counted again */
    REQUIRE(strstr(seen.log, "Game clock advanced by") == NULL);
    frontend_save_and_unload();
    retro_deinit();
    g_fake_unix_time_available = false;
    return 0;
}

static int rtc_elapsed(void)
{
    static const int64_t floor = INT64_C(946684800); /* 2000-01-01T00:00:00Z */
    static const uint8_t seed_program[] = {
        0x3E, 0x0A, 0xEA, 0x00, 0x00, /* enable cartridge RAM */
        0xAF, 0xEA, 0x00, 0x40,       /* RAM bank 0 */
        0x3E, 0x5A, 0xEA, 0x00, 0xA0, /* persistent guest marker */
        0x18, 0xFE
    };
    memset(&g_frontend_store, 0, sizeof(g_frontend_store));
    g_fake_unix_time = floor;
    g_fake_unix_time_available = true;

    uint8_t *rom = make_rom(0x10, 0x02);
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, seed_program, sizeof(seed_program));
    REQUIRE(start(rom) == 0);
    frontend_load_store();
    retro_run();
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) != NULL);
    REQUIRE(((uint8_t *)retro_get_memory_data(RETRO_MEMORY_SAVE_RAM))[0] == 0x5Au);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) != NULL);
    frontend_save_and_unload();
    REQUIRE(g_frontend_store.ram[0] == 0x5Au);
    REQUIRE(g_frontend_store.rtc_size == TEST_RTC_REGION_SIZE);
    REQUIRE(saved_at_is(floor));

    /* The supported Unix floor is inclusive, and equal time is logged without an OSD. */
    g_fake_unix_time = floor;
    REQUIRE(start_rtc_observer() == 0);
    run_rtc_observer(2u);
    uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(ram != NULL && ram[1] == 0u && ram[2] == 0x5Au);
    REQUIRE(saved_at_is(floor));
    REQUIRE(count_text(seen.log, "no closed time elapsed") == 1u);
    REQUIRE(seen.messages == 0u);
    frontend_save_and_unload();

    /* A late sample wraps day 510 to day 1 and exposes the sticky carry through the guest. */
    g_frontend_store.rtc[12] = 254u;
    g_frontend_store.rtc[13] = 1u;
    g_frontend_store.rtc[17] = 254u;
    g_frontend_store.rtc[18] = 1u;
    set_saved_at(floor);
    g_fake_unix_time = floor + INT64_C(259200);
    REQUIRE(start_rtc_observer() == 0);
    run_rtc_observer(3u);
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    REQUIRE(ram != NULL && ram[1] == 1u && ram[2] == 0x5Au && ram[3] == 0x80u);
    REQUIRE(rtc != NULL && rtc[12] == 1u && rtc[13] == 0x80u);
    REQUIRE(saved_at_is(floor + INT64_C(259200)));
    REQUIRE(count_text(seen.log, "Game clock advanced by 259200 seconds") == 1u);
    REQUIRE(seen.messages == 0u);
    frontend_save_and_unload();

    /* An absent stamp is distinct from a corrupt nonzero stamp and a usable sample writes one. */
    set_saved_at(0);
    g_fake_unix_time = floor + INT64_C(86400);
    REQUIRE(start_rtc_observer() == 0);
    run_rtc_observer(2u);
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(ram != NULL && ram[1] == 1u);
    REQUIRE(count_text(seen.log, "the save has no time stamp") == 1u);
    REQUIRE(saved_at_is(floor + INT64_C(86400)));
    REQUIRE(seen.messages == 0u);
    frontend_save_and_unload();

    /* A nonzero timestamp below the supported floor is invalid and replaced by valid host time. */
    set_saved_at(floor - 1);
    g_fake_unix_time = floor + INT64_C(86400);
    REQUIRE(start_rtc_observer() == 0);
    run_rtc_observer(2u);
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(ram != NULL && ram[1] == 1u);
    REQUIRE(count_text(seen.log, "the saved time stamp is invalid") == 1u);
    REQUIRE(saved_at_is(floor + INT64_C(86400)));
    REQUIRE(seen.messages == 0u);
    frontend_save_and_unload();

    /* Signed decoding must reject a high-bit timestamp without treating it as a huge interval. */
    set_saved_at(-1);
    g_fake_unix_time = floor + INT64_C(172800);
    REQUIRE(start_rtc_observer() == 0);
    run_rtc_observer(2u);
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(ram != NULL && ram[1] == 1u);
    REQUIRE(count_text(seen.log, "the saved time stamp is invalid") == 1u);
    REQUIRE(saved_at_is(floor + INT64_C(172800)));
    REQUIRE(seen.messages == 0u);
    frontend_save_and_unload();

    /* Recovery to a previously saved future stamp must not replay time after rollback. */
    memset(g_frontend_store.rtc + 5u, 0, 15u);
    const int64_t base = floor + INT64_C(100000);
    set_saved_at(base);
    g_fake_unix_time = base + INT64_C(259200);
    REQUIRE(start_rtc_observer() == 0);
    run_rtc_observer(3u);
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(ram != NULL && ram[1] == 3u);
    REQUIRE(count_text(seen.log, "Game clock advanced by 259200 seconds") == 1u);
    REQUIRE(saved_at_is(base + INT64_C(259200)));
    frontend_save_and_unload();

    g_fake_unix_time = base + INT64_C(86400);
    REQUIRE(start_rtc_observer() == 0);
    run_rtc_observer(3u);
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(ram != NULL && ram[1] == 3u);
    REQUIRE(count_text(seen.log, "the system clock is earlier than the save") == 1u);
    REQUIRE(seen.messages == 0u);
    frontend_save_and_unload();

    g_fake_unix_time = base + INT64_C(259200);
    REQUIRE(start_rtc_observer() == 0);
    run_rtc_observer(3u);
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(ram != NULL && ram[1] == 3u);
    REQUIRE(count_text(seen.log, "Game clock advanced by") == 0u);
    REQUIRE(saved_at_is(base + INT64_C(259200)));
    REQUIRE(seen.messages == 0u);
    frontend_save_and_unload();

    /* The same valid file stays byte-stamped while host time is unavailable on import and refresh. */
    const int64_t preserved_stamp = base + INT64_C(259200);
    g_fake_unix_time_available = false;
    unsigned calls_before = g_fake_unix_time_calls;
    REQUIRE(start_rtc_observer() == 0);
    run_rtc_observer(3u);
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(ram != NULL && ram[1] == 3u);
    REQUIRE(count_text(seen.log, "the system clock is unavailable") == 1u);
    REQUIRE(g_fake_unix_time_calls - calls_before == 4u);
    REQUIRE(saved_at_is(preserved_stamp));
    REQUIRE(seen.messages == 0u);
    frontend_save_and_unload();

    calls_before = g_fake_unix_time_calls;
    REQUIRE(start_rtc_observer() == 0);
    run_rtc_observer(2u);
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(ram != NULL && ram[1] == 3u);
    REQUIRE(count_text(seen.log, "the system clock is unavailable") == 1u);
    REQUIRE(g_fake_unix_time_calls - calls_before == 3u);
    REQUIRE(saved_at_is(preserved_stamp));
    REQUIRE(seen.messages == 0u);
    frontend_save_and_unload();

    /* A halted guest clock ignores positive wall-time catch-up and reports the actual result. */
    g_frontend_store.rtc[12] = 20u;
    g_frontend_store.rtc[13] = 0x40u;
    g_frontend_store.rtc[9] = 17u;
    g_frontend_store.rtc[17] = 20u;
    g_frontend_store.rtc[18] = 0x40u;
    g_frontend_store.rtc[14] = 17u;
    set_saved_at(base);
    g_fake_unix_time_available = true;
    g_fake_unix_time = base + INT64_C(172800);
    REQUIRE(start_rtc_observer() == 0);
    run_rtc_observer(3u);
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    REQUIRE(ram != NULL && ram[1] == 20u && ram[3] == 0x40u && ram[4] == 17u);
    REQUIRE(rtc != NULL && rtc[9] == 17u && rtc[12] == 20u && rtc[13] == 0x40u);
    REQUIRE(count_text(seen.log, "Game clock is halted; not advanced.") == 1u);
    REQUIRE(count_text(seen.log, "Game clock advanced by") == 0u);
    REQUIRE(seen.messages == 0u);
    frontend_save_and_unload();
    retro_deinit();
    g_fake_unix_time_available = false;
    return 0;
}

static int battery_reset(void)
{
    static const int64_t base = INT64_C(2000000000);
    static const uint8_t seed_program[] = {
        0x3E, 0x0A, 0xEA, 0x00, 0x00,
        0xAF, 0xEA, 0x00, 0x40,
        0x3E, 0x5A, 0xEA, 0x00, 0xA0,
        0x18, 0xFE
    };
    static const uint8_t reset_guest[] = {
        0x3E, 0x0A, 0xEA, 0x00, 0x00, /* enable RAM and RTC */
        0xAF, 0xEA, 0x00, 0x40,       /* RAM bank 0 */
        0xFA, 0x00, 0xA0,
        0xEA, 0x02, 0xA0,             /* guest reads retained RAM */
        0xAF, 0xEA, 0x00, 0x60,
        0x3E, 0x01, 0xEA, 0x00, 0x60, /* latch RTC */
        0x3E, 0x0B, 0xEA, 0x00, 0x40,
        0xFA, 0x00, 0xA0,
        0x47,                         /* B = day low */
        0x3E, 0x08, 0xEA, 0x00, 0x40,
        0xFA, 0x00, 0xA0,
        0x57,                         /* D = seconds */
        0xAF, 0xEA, 0x00, 0x40,
        0x78, 0xEA, 0x03, 0xA0,       /* publish observed day */
        0x7A, 0xEA, 0x04, 0xA0,       /* publish observed seconds */
        0x3E, 0xA5, 0xEA, 0x00, 0xA0, /* live guest RAM change */
        0x3E, 0x08, 0xEA, 0x00, 0x40,
        0x3E, 0x2A, 0xEA, 0x00, 0xA0, /* live guest RTC change */
        0x18, 0xFE
    };

    memset(&g_frontend_store, 0, sizeof(g_frontend_store));
    g_fake_unix_time = base;
    g_fake_unix_time_available = true;
    g_battery_copy_calls = 0u;
    g_battery_copy_fail_call = 0u;
    g_battery_copy_failures = 0u;

    uint8_t *rom = make_rom(0x10, 0x02);
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, seed_program, sizeof(seed_program));
    REQUIRE(start(rom) == 0);
    frontend_load_store();
    retro_run();
    frontend_save_and_unload();
    REQUIRE(g_frontend_store.ram[0] == 0x5Au);
    REQUIRE(saved_at_is(base));

    /* The saved image is day two at base time; the first reset precedes its deferred import. */
    g_frontend_store.rtc[12] = 2u;
    g_frontend_store.rtc[13] = 0u;
    g_frontend_store.rtc[17] = 2u;
    g_frontend_store.rtc[18] = 0u;
    set_saved_at(base);
    g_fake_unix_time = base + INT64_C(86400);

    rom = make_rom(0x10, 0x02);
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, reset_guest, sizeof(reset_guest));
    REQUIRE(start(rom) == 0);
    frontend_load_store();
    uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    REQUIRE(ram != NULL && retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == 8192u);
    REQUIRE(rtc != NULL && retro_get_memory_size(RETRO_MEMORY_RTC) == TEST_RTC_REGION_SIZE);
    const unsigned copies_before_first_reset = g_battery_copy_calls;
    uint8_t ram_before_reset[8192u];
    uint8_t rtc_before_reset[TEST_RTC_REGION_SIZE];
    memcpy(ram_before_reset, ram, sizeof(ram_before_reset));
    memcpy(rtc_before_reset, rtc, sizeof(rtc_before_reset));
    retro_reset();
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == ram);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == rtc);
    REQUIRE(g_battery_copy_calls == copies_before_first_reset);
    REQUIRE(memcmp(ram, ram_before_reset, sizeof(ram_before_reset)) == 0);
    REQUIRE(memcmp(rtc, rtc_before_reset, sizeof(rtc_before_reset)) == 0);

    retro_run();
    REQUIRE(g_battery_copy_calls == copies_before_first_reset + 1u);
    REQUIRE(ram[2] == 0x5Au && ram[3] == 3u && ram[4] == 0u);
    REQUIRE(ram[0] == 0xA5u && rtc[9] == 0x2Au);
    REQUIRE(count_text(seen.log, "Game clock advanced by 86400 seconds") == 1u);
    REQUIRE(seen.messages == 0u);

    /* Model a different valid frontend image arriving before a second reset. */
    g_fake_unix_time += INT64_C(172800);
    ram[0] = 0x33u;
    rtc[9] = 7u;
    rtc[12] = 7u;
    rtc[13] = 0u;
    rtc[14] = 7u;
    rtc[17] = 7u;
    rtc[18] = 0u;
    write_i64_le(rtc + GBB_RTC_BLOCK_SIZE, base + INT64_C(86400));
    memcpy(ram_before_reset, ram, sizeof(ram_before_reset));
    memcpy(rtc_before_reset, rtc, sizeof(rtc_before_reset));
    const unsigned copies_before_second_reset = g_battery_copy_calls;
    retro_reset();
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == ram);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == rtc);
    REQUIRE(g_battery_copy_calls == copies_before_second_reset);
    REQUIRE(memcmp(ram, ram_before_reset, sizeof(ram_before_reset)) == 0);
    REQUIRE(memcmp(rtc, rtc_before_reset, sizeof(rtc_before_reset)) == 0);

    retro_run();
    REQUIRE(ram[2] == 0xA5u && ram[3] == 3u && ram[4] == 0x2Au);
    REQUIRE(ram[0] == 0xA5u && rtc[9] == 0x2Au && rtc[12] == 3u);
    REQUIRE(g_battery_copy_calls == copies_before_second_reset + 1u);
    REQUIRE(count_text(seen.log, "Game clock advanced by 172800 seconds") == 0u);
    REQUIRE(seen.messages == 0u);
    frontend_save_and_unload();
    REQUIRE(g_frontend_store.ram[0] == 0xA5u);
    REQUIRE(g_frontend_store.rtc[9] == 0x2Au && g_frontend_store.rtc[12] == 3u);
    REQUIRE(saved_at_is(base + INT64_C(259200)));
    retro_deinit();
    g_fake_unix_time_available = false;
    return 0;
}

static int check_battery_layout(uint8_t cartridge_type, uint8_t ram_code,
                                size_t expected_save_size, size_t expected_rtc_size)
{
    memset(&g_frontend_store, 0, sizeof(g_frontend_store));
    uint8_t *rom = make_rom(cartridge_type, ram_code);
    REQUIRE(rom != NULL);
    REQUIRE(start(rom) == 0);

    void *save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    const size_t save_size = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
    void *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    const size_t rtc_size = retro_get_memory_size(RETRO_MEMORY_RTC);
    REQUIRE(save_size == expected_save_size);
    REQUIRE((save != NULL) == (expected_save_size != 0u));
    REQUIRE(rtc_size == expected_rtc_size);
    REQUIRE((rtc != NULL) == (expected_rtc_size != 0u));
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM) == NULL);
    REQUIRE(retro_get_memory_size(RETRO_MEMORY_SYSTEM_RAM) == 0u);
    if (cartridge_type == 0x06u) {
        REQUIRE(save_size == 512u);
        const uint8_t *bytes = save;
        for (size_t i = 0; i < save_size; ++i)
            REQUIRE(bytes[i] == 0xFFu); /* unpacked canonical MBC2 nibbles */
    }

    retro_run();
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == save);
    REQUIRE(retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == expected_save_size);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == rtc);
    REQUIRE(retro_get_memory_size(RETRO_MEMORY_RTC) == expected_rtc_size);
    retro_reset();
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == save);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == rtc);
    retro_run();
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == save);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == rtc);

    retro_deinit();
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == NULL);
    REQUIRE(retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == 0u);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == NULL);
    REQUIRE(retro_get_memory_size(RETRO_MEMORY_RTC) == 0u);
    return 0;
}

/* RetroArch truncates a Preview 1 timer .srm at the raw RAM boundary, so its old 21-byte clock tail is not
 * imported; a fresh clock and the original RAM prefix survive the next full-size write-back. */
static int battery_layout(void)
{
    static const struct {
        uint8_t type;
        uint8_t ram_code;
        size_t save_size;
        size_t rtc_size;
    } cases[] = {
        {0x00u, 0x00u, 0u, 0u},       /* ROM only */
        {0x05u, 0x00u, 0u, 0u},       /* MBC2 volatile RAM */
        {0x03u, 0x02u, 8192u, 0u},    /* MBC1 battery RAM */
        {0x06u, 0x00u, 512u, 0u},     /* MBC2 battery RAM, unpacked */
        {0x0Fu, 0x00u, 0u, 29u},      /* MBC3 timer only */
        {0x10u, 0x02u, 8192u, 29u},   /* MBC3 timer + battery RAM */
        {0x13u, 0x02u, 8192u, 0u},    /* MBC3 battery RAM only */
        {0x1Bu, 0x03u, 32768u, 0u},   /* MBC5 battery RAM */
        {0x1Eu, 0x03u, 32768u, 0u},   /* MBC5 rumble + battery RAM */
    };
    for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i)
        REQUIRE(check_battery_layout(cases[i].type, cases[i].ram_code,
                                     cases[i].save_size, cases[i].rtc_size) == 0);

    static const uint8_t preview1_guest[] = {
        0x3E, 0x0A,                   /* LD A,$0A */
        0xEA, 0x00, 0x00,             /* LD ($0000),A: enable cartridge RAM/RTC */
        0xAF, 0xEA, 0x00, 0x40,       /* Select RAM bank 0 */
        0xFA, 0x00, 0xA0,             /* Read the original save marker */
        0xEA, 0x02, 0xA0,             /* Record it in a separate RAM byte */
        0xAF, 0xEA, 0x00, 0x60,       /* Latch RTC: write 0 */
        0x3E, 0x01, 0xEA, 0x00, 0x60, /* then write 1 */
        0x3E, 0x0B, 0xEA, 0x00, 0x40, /* Select RTC day low */
        0xFA, 0x00, 0xA0, 0x47,       /* LD A,($A000); LD B,A */
        0xAF, 0xEA, 0x00, 0x40,       /* Select RAM bank 0 */
        0x78, 0xEA, 0x01, 0xA0,       /* LD A,B; LD ($A001),A */
        0x18, 0xFE                    /* JR -2 */
    };
    static uint8_t expected_ram[8192];
    memset(&g_frontend_store, 0, sizeof(g_frontend_store));
    for (size_t i = 0; i < 8192u + GBB_RTC_BLOCK_SIZE; ++i)
        g_frontend_store.ram[i] = (uint8_t)(i * 17u + 3u);
    g_frontend_store.ram[0] = 0x42u;
    g_frontend_store.ram_size = 8192u + GBB_RTC_BLOCK_SIZE;
    uint8_t *preview1_clock = g_frontend_store.ram + 8192u;
    memset(preview1_clock, 0, GBB_RTC_BLOCK_SIZE);
    preview1_clock[0] = 'G';
    preview1_clock[1] = 'B';
    preview1_clock[2] = 'R';
    preview1_clock[3] = 'T';
    preview1_clock[4] = 1u;
    preview1_clock[9] = 12u; /* nonfresh but valid clock tail, lost at the .srm boundary */
    preview1_clock[10] = 34u;
    preview1_clock[11] = 5u;
    preview1_clock[12] = 17u;
    memcpy(preview1_clock + 14u, preview1_clock + 9u, 5u);
    memcpy(expected_ram, g_frontend_store.ram, sizeof(expected_ram));
    g_fake_unix_time = INT64_C(2000000000);
    g_fake_unix_time_available = true;

    uint8_t *rom = make_rom(0x10u, 0x02u);
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, preview1_guest, sizeof(preview1_guest));
    REQUIRE(start(rom) == 0);
    uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    const size_t ram_size = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    const size_t rtc_size = retro_get_memory_size(RETRO_MEMORY_RTC);
    REQUIRE(ram != NULL && ram_size == 8192u);
    REQUIRE(rtc != NULL && rtc_size == TEST_RTC_REGION_SIZE);
    REQUIRE(g_frontend_store.rtc_size == 0u); /* Preview 1 supplied no separate .rtc */
    frontend_load_store();
    REQUIRE(ram[0] == 0x42u);
    for (unsigned frame = 0; frame < 3u; ++frame)
        retro_run();
    REQUIRE(ram[2] == 0x42u); /* the guest read the prefix before recording it */
    REQUIRE(ram[1] == 0u);    /* the discarded tail did not advance the fresh clock */
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == ram);
    REQUIRE(retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == 8192u);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == rtc);
    REQUIRE(retro_get_memory_size(RETRO_MEMORY_RTC) == TEST_RTC_REGION_SIZE);
    expected_ram[1] = 0u;
    expected_ram[2] = 0x42u;
    frontend_save_and_unload();
    REQUIRE(g_frontend_store.ram_size == 8192u);
    REQUIRE(memcmp(g_frontend_store.ram, expected_ram, sizeof(expected_ram)) == 0);
    REQUIRE(g_frontend_store.rtc_size == TEST_RTC_REGION_SIZE);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == NULL);
    REQUIRE(retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == 0u);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == NULL);
    REQUIRE(retro_get_memory_size(RETRO_MEMORY_RTC) == 0u);
    retro_deinit();
    g_fake_unix_time_available = false;
    return 0;
}

static int every_pixel_is(uint32_t colour)
{
    for (size_t i = 0; i < WIDTH * HEIGHT; ++i)
        if ((seen.pixels[i] & 0xFFFFFFu) != colour)
            return 0;
    return 1;
}

/* A cartridge without RAM: the guest shows a white screen for a few frames, then reads $A000 and uses the
 * value as its palette. $FF selects the darkest shade. */
static int unmapped_read(void)
{
    static const uint8_t program[] = {
        0xAF, 0xE0, 0x47,       /* XOR A; LDH (BGP),A        white */
        0x01, 0x00, 0x20,       /* LD BC,$2000               about three frames */
        0x0B, 0x78, 0xB1,       /* DEC BC; LD A,B; OR C */
        0x20, 0xFB,             /* JR NZ,-5 */
        0x21, 0x00, 0xA0,       /* LD HL,$A000 */
        0x7E, 0xE0, 0x47,       /* LD A,(HL); LDH (BGP),A */
        0x18, 0xFE,             /* JR -2 */
    };
    uint8_t *rom = make_rom(0x00, 0x00);
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, program, sizeof(program));
    REQUIRE(start(rom) == 0);
    retro_run();
    retro_run();
    REQUIRE(every_pixel_is(0xFFFFFFu));
    for (unsigned i = 0; i < 8u; ++i)
        retro_run();
    REQUIRE(every_pixel_is(0x000000u));
    retro_deinit();
    return 0;
}

static uint64_t audio_expected_calls(unsigned frames);

/* The adapter's own clock is the authority for how much audio a sequence should have delivered. */
extern void gbb_libretro_test_frame_phase(uint64_t *now, uint64_t *completion, uint64_t *generation);

static uint64_t guest_audio_expected(void)
{
    uint64_t now = 0, completion = 0, generation = 0;
    gbb_libretro_test_frame_phase(&now, &completion, &generation);
    return now * 48000u / 8388608u;
}

/* About eighteen HALTs per frame. The guest counts VBlanks in cartridge RAM, so its own clock shows whether
 * each retro_run advanced one whole frame. */
static int halt_frames(void)
{
    static const uint8_t program[] = {
        0xF3,                   /* DI */
        0x31, 0xFF, 0xDF,       /* LD SP,$DFFF */
        0x3E, 0x0A,             /* LD A,$0A */
        0xEA, 0x00, 0x00,       /* LD ($0000),A              enable cartridge RAM */
        0xAF,                   /* XOR A */
        0xEA, 0x00, 0xA0,       /* LD ($A000),A */
        0xEA, 0x01, 0xA0,       /* LD ($A001),A */
        0xE0, 0x06,             /* LDH (TMA),A */
        0xE0, 0x0F,             /* LDH (IF),A */
        0x3E, 0x05,             /* LD A,$05 */
        0xE0, 0x07,             /* LDH (TAC),A               overflow every 4096 clocks */
        0xE0, 0xFF,             /* LDH (IE),A                VBlank and timer */
        0xFB,                   /* EI */
        0x76,                   /* HALT */
        0x18, 0xFD,             /* JR -3 */
    };
    static const uint8_t vblank[] = {
        0xF5, 0xE5,             /* PUSH AF; PUSH HL */
        0x21, 0x00, 0xA0,       /* LD HL,$A000 */
        0x34,                   /* INC (HL) */
        0x20, 0x02,             /* JR NZ,+2 */
        0x23, 0x34,             /* INC HL; INC (HL) */
        0xE1, 0xF1, 0xD9,       /* POP HL; POP AF; RETI */
    };
    static const uint8_t vblank_vector[] = {0xC3, 0x00, 0x02}; /* JP $0200 */
    uint8_t *rom = make_rom(0x03, 0x02); /* MBC1, 8 KiB of battery RAM */
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, program, sizeof(program));
    memcpy(rom + 0x40, vblank_vector, sizeof(vblank_vector));
    rom[0x50] = 0xD9; /* RETI: the timer only wakes the CPU */
    memcpy(rom + 0x200, vblank, sizeof(vblank));
    REQUIRE(start(rom) == 0);

    for (unsigned frame = 0; frame < 600u; ++frame) {
        const unsigned video_before = seen.video_calls;
        const uint64_t audio_before = seen.audio_frames;
        retro_run();
        REQUIRE(seen.video_calls == video_before + 1u);
        /* The first call completes the 144-line frame (751.4 samples); later calls 803.6. */
        const uint64_t lower = frame == 0u ? 750u : 802u;
        REQUIRE(seen.audio_frames - audio_before >= lower && seen.audio_frames - audio_before <= 806u);
    }
    REQUIRE(seen.video_calls == 600u);
    const uint64_t expected = audio_expected_calls(600u);
    REQUIRE(seen.audio_frames + 1u >= expected && seen.audio_frames <= expected + 1u);

    const uint8_t *save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(save != NULL && retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) >= 2u);
    const unsigned counted = (unsigned)save[0] | (unsigned)save[1] << 8;
    REQUIRE(counted >= 599u && counted <= 601u);
    retro_deinit();
    return 0;
}

/* A synthetic first RAM-import failure keeps both frontend regions frozen while the fresh guest runs. */
static int refused_import(void)
{
    static const uint8_t program[] = {
        0xAF, 0xE0, 0x47,       /* XOR A; LDH (BGP),A        white unless the fresh guest writes successfully */
        0x3E, 0x0A,             /* LD A,$0A */
        0xEA, 0x00, 0x00,       /* LD ($0000),A              enable cartridge RAM/RTC */
        0xAF,                   /* XOR A */
        0xEA, 0x00, 0x40,       /* LD ($4000),A              select RAM bank 0 */
        0xFA, 0x00, 0xA0,       /* LD A,($A000) */
        0xFE, 0xFF,             /* CP $FF: a refused save leaves the guest on fresh RAM */
        0x20, 0x12,             /* JR NZ,+18: admitted saved RAM is the wrong path */
        0x3E, 0xA5,             /* LD A,$A5 */
        0xEA, 0x01, 0xA0,       /* LD ($A001),A: guest write after refusal */
        0xFA, 0x01, 0xA0,       /* LD A,($A001) */
        0xFE, 0xA5,             /* CP $A5: observe the guest's own write */
        0x20, 0x06,             /* JR NZ,+6 */
        0x3E, 0xFF, 0xE0, 0x47, /* LD A,$FF; LDH (BGP),A     dark: fresh RAM was writable */
        0x18, 0xFE,             /* JR -2 */
        0xAF, 0xE0, 0x47,       /* XOR A; LDH (BGP),A        white: stale save was admitted or write failed */
        0x18, 0xFE,             /* JR -2 */
    };
    static const uint8_t reload_program[] = {
        0x3E, 0x0A, 0xEA, 0x00, 0x00, /* enable MBC3 RAM/RTC */
        0xAF, 0xEA, 0x00, 0x40,       /* select RAM bank 0 */
        0xFA, 0x00, 0xA0,             /* read the saved RAM marker */
        0xEA, 0x02, 0xA0,             /* expose it to the test */
        0xAF, 0xEA, 0x00, 0x60,       /* latch RTC: write 0 */
        0x3E, 0x01, 0xEA, 0x00, 0x60, /* then write 1 */
        0x3E, 0x0B, 0xEA, 0x00, 0x40, /* select latched RTC day low */
        0xFA, 0x00, 0xA0, 0x47,       /* read day; keep it in B */
        0xAF, 0xEA, 0x00, 0x40,       /* select RAM bank 0 */
        0x78, 0xEA, 0x01, 0xA0,       /* store guest-observed day */
        0x18, 0xFE,                   /* JR -2 */
    };
    uint8_t *rom = make_rom(0x10, 0x02); /* MBC3 with timer, 8 KiB of battery RAM */
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, program, sizeof(program));

    /* Ask the core for a valid RTC image, then seed the fake file with an old timestamp. */
    uint8_t *seed_rom = make_rom(0x10, 0x02);
    REQUIRE(seed_rom != NULL);
    REQUIRE(start(seed_rom) == 0);
    uint8_t valid_rtc[TEST_RTC_REGION_SIZE];
    uint8_t *seed_rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    REQUIRE(seed_rtc != NULL && retro_get_memory_size(RETRO_MEMORY_RTC) == sizeof(valid_rtc));
    memcpy(valid_rtc, seed_rtc, sizeof(valid_rtc));
    retro_deinit();

    memset(&g_frontend_store, 0, sizeof(g_frontend_store));
    for (size_t i = 0; i < 8192u; ++i)
        g_frontend_store.ram[i] = (uint8_t)(0x31u + (unsigned)(i % 71u));
    g_frontend_store.ram[0] = 0x42;
    g_frontend_store.ram[1] = 0x73;
    g_frontend_store.ram_size = 8192u;
    memcpy(g_frontend_store.rtc, valid_rtc, sizeof(valid_rtc));
    write_i64_le(g_frontend_store.rtc + GBB_RTC_BLOCK_SIZE, INT64_C(2000000000));
    g_frontend_store.rtc_size = TEST_RTC_REGION_SIZE;
    g_frontend_store.rtc_present = true;
    g_fake_unix_time = INT64_C(2000259200); /* 3 days after the saved timestamp */
    g_fake_unix_time_available = true;
    g_fake_unix_time_calls = 0u;
    g_battery_import_calls = 0u;
    g_battery_import_fail_call = 1u;
    g_battery_import_failures = 0u;

    REQUIRE(start(rom) == 0);
    frontend_load_store();

    uint8_t *save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    const size_t size = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    REQUIRE(save != NULL && size == 8192u);
    REQUIRE(rtc != NULL && retro_get_memory_size(RETRO_MEMORY_RTC) == TEST_RTC_REGION_SIZE);
    uint8_t before_ram[8192u];
    uint8_t before_rtc[TEST_RTC_REGION_SIZE];
    memcpy(before_ram, save, sizeof(before_ram));
    memcpy(before_rtc, rtc, sizeof(before_rtc));
    for (unsigned frame = 0; frame < 3u; ++frame) {
        retro_run();
        REQUIRE(g_battery_import_calls == 1u && g_battery_import_failures == 1u);
        REQUIRE(memcmp(save, before_ram, sizeof(before_ram)) == 0);
        REQUIRE(memcmp(rtc, before_rtc, sizeof(before_rtc)) == 0);
        REQUIRE(strstr(seen.log, "Game clock advanced by") == NULL);
    }
    REQUIRE(every_pixel_is(0x000000u)); /* fresh RAM accepted a guest write and read it back */
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == save);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == rtc);
    REQUIRE(seen.messages == 1u);
    static const char ram_refusal[] = "The saved game was not loaded; your save is left untouched and this "
                                      "session starts fresh [battery import refused, code ";
    REQUIRE(strncmp(seen.message, ram_refusal, sizeof(ram_refusal) - 1u) == 0);
    REQUIRE(strstr(seen.message, "]") != NULL);
    REQUIRE(strstr(seen.message, "clock file refused") == NULL);

    retro_reset();
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == save);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == rtc);
    for (unsigned frame = 0; frame < 3u; ++frame) {
        retro_run();
        REQUIRE(g_battery_import_calls == 1u && g_battery_import_failures == 1u);
        REQUIRE(memcmp(save, before_ram, sizeof(before_ram)) == 0);
        REQUIRE(memcmp(rtc, before_rtc, sizeof(before_rtc)) == 0);
        REQUIRE(strstr(seen.log, "Game clock advanced by") == NULL);
    }
    REQUIRE(every_pixel_is(0x000000u));
    frontend_save_and_unload();
    REQUIRE(g_frontend_store.ram_size == sizeof(before_ram));
    REQUIRE(g_frontend_store.rtc_size == sizeof(before_rtc));
    REQUIRE(memcmp(g_frontend_store.ram, before_ram, sizeof(before_ram)) == 0);
    REQUIRE(memcmp(g_frontend_store.rtc, before_rtc, sizeof(before_rtc)) == 0);
    retro_deinit();

    /* With the fault disabled, both regions import and publish on a fresh adapter instance. */
    g_battery_import_calls = 0u;
    g_battery_import_fail_call = 0u;
    g_battery_import_failures = 0u;
    g_fake_unix_time_calls = 0u;
    rom = make_rom(0x10, 0x02);
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, reload_program, sizeof(reload_program));
    REQUIRE(start(rom) == 0);
    save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    REQUIRE(save != NULL && rtc != NULL);
    frontend_load_store();
    uint8_t before_success_rtc[TEST_RTC_REGION_SIZE];
    memcpy(before_success_rtc, rtc, sizeof(before_success_rtc));
    for (unsigned frame = 0; frame < 3u; ++frame)
        retro_run();
    REQUIRE(g_battery_import_calls == 2u && g_battery_import_failures == 0u);
    REQUIRE(g_fake_unix_time_calls != 0u);
    REQUIRE(save[2] == 0x42u && save[1] == 3u);
    REQUIRE(memcmp(rtc, before_success_rtc, sizeof(before_success_rtc)) != 0);
    REQUIRE(strstr(seen.log, "Game clock advanced by 259200 seconds") != NULL);
    frontend_save_and_unload();
    REQUIRE(g_frontend_store.ram[2] == 0x42u && g_frontend_store.ram[1] == 3u);
    retro_deinit();
    g_fake_unix_time_available = false;
    return 0;
}

/* A RAM guest proves it sees saved progress, can keep writing it, and sees a fresh clock on RTC refusal. */
static const uint8_t rtc_ram_guest[] = {
    0xAF, 0xE0, 0x47,             /* BGP = white until the saved marker is admitted */
    0x3E, 0x0A, 0xEA, 0x00, 0x00, /* enable MBC3 RAM/RTC */
    0xAF, 0xEA, 0x00, 0x40,       /* select RAM bank 0 */
    0xFA, 0x00, 0xA0,             /* read saved marker */
    0xFE, 0x42,                   /* must see $42 */
    0x20, 0x25,                   /* JR NZ,+37: do not publish the guest-success markers */
    0x3E, 0x5A, 0xEA, 0x01, 0xA0, /* write new progress at $A001 */
    0xAF, 0xEA, 0x00, 0x60,       /* latch RTC: write 0 */
    0x3E, 0x01, 0xEA, 0x00, 0x60, /* then write 1 */
    0x3E, 0x0B, 0xEA, 0x00, 0x40, /* select latched RTC day low */
    0xFA, 0x00, 0xA0, 0x47,       /* read day and retain it in B */
    0xAF, 0xEA, 0x00, 0x40,       /* select RAM bank 0 */
    0x78, 0xEA, 0x02, 0xA0,       /* store the guest-observed day at $A002 */
    0x3E, 0xFF, 0xE0, 0x47,       /* BGP = dark: the saved marker was admitted */
    0x18, 0xFE,                   /* loop */
    0xAF, 0xE0, 0x47,             /* bad marker: BGP = white */
    0x18, 0xFE,                   /* loop */
};

/* A timer-only guest exposes the fresh day-zero clock through its display palette. */
static const uint8_t rtc_timer_guest[] = {
    0xAF, 0xE0, 0x47,             /* BGP = white */
    0x3E, 0x0A, 0xEA, 0x00, 0x00, /* enable MBC3 RTC */
    0xAF, 0xEA, 0x00, 0x60,       /* latch RTC: write 0 */
    0x3E, 0x01, 0xEA, 0x00, 0x60, /* then write 1 */
    0x3E, 0x0B, 0xEA, 0x00, 0x40, /* select day low */
    0xFA, 0x00, 0xA0,             /* read day */
    0xFE, 0x00,                   /* fresh clock is day zero */
    0x20, 0x06,                   /* JR NZ,+6: unexpected nonzero day */
    0x3E, 0xFF, 0xE0, 0x47,       /* expected: dark */
    0x18, 0xFE,                   /* loop */
    0xAF, 0xE0, 0x47,             /* unexpected: white */
    0x18, 0xFE,                   /* loop */
};

static int run_rtc_case(const char *case_name, uint8_t cartridge_type,
                        const uint8_t *file_bytes, size_t file_size, bool file_present,
                        bool expect_refusal, unsigned expected_day)
{
    const bool has_ram = cartridge_type == 0x10u;
    uint8_t *rom = make_rom(cartridge_type, has_ram ? 0x02u : 0x00u);
    REQUIRE(rom != NULL);
    if (has_ram)
        memcpy(rom + 0x150, rtc_ram_guest, sizeof(rtc_ram_guest));
    else
        memcpy(rom + 0x150, rtc_timer_guest, sizeof(rtc_timer_guest));

    memset(&g_frontend_store, 0, sizeof(g_frontend_store));
    if (has_ram) {
        memset(g_frontend_store.ram, 0xFF, 8192u);
        g_frontend_store.ram[0] = 0x42u;
        g_frontend_store.ram[1] = 0x73u;
        g_frontend_store.ram[2] = 0x74u;
        g_frontend_store.ram_size = 8192u;
    }
    REQUIRE(file_size <= sizeof(g_frontend_store.rtc));
    if (file_bytes && file_size)
        memcpy(g_frontend_store.rtc, file_bytes, file_size);
    g_frontend_store.rtc_size = file_size;
    g_frontend_store.rtc_present = file_present;
    g_fake_unix_time = INT64_C(2000259200);
    g_fake_unix_time_available = true;
    g_battery_import_calls = 0u;
    g_battery_import_fail_call = 0u;
    g_battery_import_failures = 0u;

    REQUIRE(start(rom) == 0);
    frontend_load_store();
    uint8_t *save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    REQUIRE(retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == (has_ram ? 8192u : 0u));
    REQUIRE((save != NULL) == has_ram);
    REQUIRE(rtc != NULL && retro_get_memory_size(RETRO_MEMORY_RTC) == TEST_RTC_REGION_SIZE);

    uint8_t admitted_rtc[TEST_RTC_REGION_SIZE];
    memcpy(admitted_rtc, rtc, sizeof(admitted_rtc));
    for (unsigned frame = 0; frame < 3u; ++frame) {
        retro_run();
        if (expect_refusal) {
            REQUIRE(memcmp(rtc, admitted_rtc, sizeof(admitted_rtc)) == 0);
            REQUIRE(strstr(seen.log, "Game clock advanced by") == NULL);
        }
    }
    if (has_ram) {
        REQUIRE(save[0] == 0x42u);
        REQUIRE(save[1] == 0x5Au); /* guest RAM write reached the frontend */
        REQUIRE(save[2] == expected_day); /* guest read the clock registers */
        REQUIRE(every_pixel_is(0x000000u)); /* guest saw the original RAM marker */
    } else {
        REQUIRE(every_pixel_is(expected_day == 0u ? 0x000000u : 0xFFFFFFu));
    }

    if (expect_refusal) {
        REQUIRE(seen.messages == 1u);
        static const char clock_refusal[] = "The game clock was not loaded; your saved game is fine and the clock "
                                            "starts over this session [clock file refused, code ";
        REQUIRE(strncmp(seen.message, clock_refusal, sizeof(clock_refusal) - 1u) == 0);
        REQUIRE(strstr(seen.message, "]") != NULL);
        REQUIRE(strstr(seen.message, "saved game was not loaded") == NULL);

        retro_reset();
        for (unsigned frame = 0; frame < 3u; ++frame) {
            retro_run();
            REQUIRE(memcmp(rtc, admitted_rtc, sizeof(admitted_rtc)) == 0);
            REQUIRE(strstr(seen.log, "Game clock advanced by") == NULL);
        }
        if (has_ram) {
            REQUIRE(save[1] == 0x5Au && save[2] == expected_day);
            REQUIRE(every_pixel_is(0x000000u));
        } else {
            REQUIRE(every_pixel_is(0x000000u));
        }
        REQUIRE(seen.messages == 1u);
    } else {
        REQUIRE(seen.messages == 0u);
        REQUIRE(strstr(seen.log, "clock file refused") == NULL);
        if (expected_day == 3u)
            REQUIRE(strstr(seen.log, "Game clock advanced by 259200 seconds") != NULL);
        else
            REQUIRE(strstr(seen.log, "Game clock advanced by") == NULL);
    }

    frontend_save_and_unload();
    REQUIRE(g_frontend_store.rtc_present);
    if (expect_refusal) {
        REQUIRE(g_frontend_store.rtc_size == TEST_RTC_REGION_SIZE);
        REQUIRE(memcmp(g_frontend_store.rtc, admitted_rtc, sizeof(admitted_rtc)) == 0);
    }
    if (file_size > TEST_RTC_REGION_SIZE)
        REQUIRE(g_frontend_store.rtc_size == TEST_RTC_REGION_SIZE); /* suffix was beyond the admitted prefix */
    if (has_ram)
        REQUIRE(g_frontend_store.ram[1] == 0x5Au && g_frontend_store.ram[2] == expected_day);
    printf("CASE %s: %s, admitted RTC bytes=%u, original RTC file bytes=%zu\n", case_name,
           expect_refusal ? "refused and frozen" : "accepted", TEST_RTC_REGION_SIZE, file_size);
    retro_deinit();
    return 0;
}

/* Exercise real malformed clock blocks and admitted prefixes through fake frontend files and guest reads. */
static int rtc_refused(void)
{
    uint8_t *seed_rom = make_rom(0x10, 0x02);
    REQUIRE(seed_rom != NULL);
    REQUIRE(start(seed_rom) == 0);
    uint8_t valid_rtc[TEST_RTC_REGION_SIZE];
    uint8_t *seed_rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    REQUIRE(seed_rtc != NULL && retro_get_memory_size(RETRO_MEMORY_RTC) == sizeof(valid_rtc));
    memcpy(valid_rtc, seed_rtc, sizeof(valid_rtc));
    retro_deinit();

    uint8_t file[64];
    memcpy(file, valid_rtc, sizeof(valid_rtc));
    file[0] = 'X';
    REQUIRE(run_rtc_case("bad magic", 0x10, file, TEST_RTC_REGION_SIZE, true, true, 0u) == 0);

    memcpy(file, valid_rtc, sizeof(valid_rtc));
    file[4] = 2u;
    REQUIRE(run_rtc_case("bad version", 0x10, file, TEST_RTC_REGION_SIZE, true, true, 0u) == 0);

    memset(file, 0x5A, sizeof(file));
    REQUIRE(run_rtc_case("garbage", 0x10, file, TEST_RTC_REGION_SIZE, true, true, 0u) == 0);

    memcpy(file, valid_rtc, sizeof(valid_rtc));
    file[9] = 0x40u;
    REQUIRE(run_rtc_case("corrupt live seconds", 0x10, file, TEST_RTC_REGION_SIZE, true, true, 0u) == 0);

    memcpy(file, valid_rtc, sizeof(valid_rtc));
    file[14] = 0x40u;
    REQUIRE(run_rtc_case("corrupt latched seconds", 0x10, file, TEST_RTC_REGION_SIZE, true, true, 0u) == 0);

    memcpy(file, valid_rtc, sizeof(valid_rtc));
    file[20] = 1u;
    REQUIRE(run_rtc_case("nonzero reserved byte", 0x10, file, TEST_RTC_REGION_SIZE, true, true, 0u) == 0);

    memcpy(file, valid_rtc, sizeof(valid_rtc));
    file[0] = 'X';
    REQUIRE(run_rtc_case("short invalid prefix", 0x10, file, 4u, true, true, 0u) == 0);

    memcpy(file, valid_rtc, sizeof(valid_rtc));
    memset(file + TEST_RTC_REGION_SIZE, 0xD3, 8u);
    file[20] = 1u;
    REQUIRE(run_rtc_case("overlong invalid prefix", 0x10, file, 37u, true, true, 0u) == 0);

    memcpy(file, valid_rtc, sizeof(valid_rtc));
    file[0] = 'X';
    REQUIRE(run_rtc_case("timer-only malformed clock", 0x0F, file, TEST_RTC_REGION_SIZE, true, true, 0u) == 0);

    /* A valid 21-byte block has no timestamp; the fresh zero stamp prevents catch-up. */
    memcpy(file, valid_rtc, sizeof(valid_rtc));
    REQUIRE(run_rtc_case("valid short prefix", 0x10, file, GBB_RTC_BLOCK_SIZE, true, false, 0u) == 0);

    /* The frontend admits only the valid 29-byte prefix of this longer file. */
    memcpy(file, valid_rtc, sizeof(valid_rtc));
    write_i64_le(file + GBB_RTC_BLOCK_SIZE, INT64_C(2000000000));
    memset(file + TEST_RTC_REGION_SIZE, 0xE7, 8u);
    REQUIRE(run_rtc_case("valid overlong prefix", 0x10, file, 37u, true, false, 3u) == 0);

    REQUIRE(run_rtc_case("empty clock file", 0x10, NULL, 0u, true, false, 0u) == 0);
    REQUIRE(run_rtc_case("missing clock file", 0x10, NULL, 0u, false, false, 0u) == 0);

    g_fake_unix_time_available = false;
    return 0;
}

/* Failed exports keep the published snapshot stable, then recover and preserve the current game on load failure. */
static int battery_copy_failure(void)
{
    static const uint8_t program[] = {
        0x3E, 0x0A, 0xEA, 0x00, 0x00, /* enable MBC3 RAM/RTC */
        0xAF, 0xEA, 0x00, 0x40,       /* select RAM bank 0 */
        0x3E, 0x5A, 0xEA, 0x00, 0xA0, /* write new guest progress */
        0x18, 0xFE,                   /* loop */
    };

    uint8_t *seed_rom = make_rom(0x10, 0x02);
    REQUIRE(seed_rom != NULL);
    REQUIRE(start(seed_rom) == 0);
    uint8_t valid_rtc[TEST_RTC_REGION_SIZE];
    uint8_t *seed_rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    REQUIRE(seed_rtc != NULL && retro_get_memory_size(RETRO_MEMORY_RTC) == sizeof(valid_rtc));
    memcpy(valid_rtc, seed_rtc, sizeof(valid_rtc));
    retro_deinit();

    memset(&g_frontend_store, 0, sizeof(g_frontend_store));
    memset(g_frontend_store.ram, 0xFF, 8192u);
    g_frontend_store.ram[0] = 0x42u;
    g_frontend_store.ram_size = 8192u;
    memcpy(g_frontend_store.rtc, valid_rtc, sizeof(valid_rtc));
    write_i64_le(g_frontend_store.rtc + GBB_RTC_BLOCK_SIZE, INT64_C(2000000000));
    g_frontend_store.rtc_size = TEST_RTC_REGION_SIZE;
    g_frontend_store.rtc_present = true;
    g_fake_unix_time = INT64_C(2000000010);
    g_fake_unix_time_available = true;
    g_battery_copy_calls = 0u;
    g_battery_copy_fail_call = 0u;
    g_battery_copy_failures = 0u;

    uint8_t *rom = make_rom(0x10, 0x02);
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, program, sizeof(program));
    REQUIRE(start(rom) == 0);
    frontend_load_store();

    uint8_t *save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    REQUIRE(save != NULL && retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == 8192u);
    REQUIRE(rtc != NULL && retro_get_memory_size(RETRO_MEMORY_RTC) == TEST_RTC_REGION_SIZE);
    uint8_t before_ram[8192u];
    uint8_t before_rtc[TEST_RTC_REGION_SIZE];
    memcpy(before_ram, save, sizeof(before_ram));
    memcpy(before_rtc, rtc, sizeof(before_rtc));

    g_battery_copy_fail_call = g_battery_copy_calls + 1u; /* the next copy is this frame's snapshot */
    retro_run();
    REQUIRE(g_battery_copy_calls == 2u && g_battery_copy_failures == 1u);
    REQUIRE(memcmp(save, before_ram, sizeof(before_ram)) == 0);
    REQUIRE(memcmp(rtc, before_rtc, sizeof(before_rtc)) == 0);
    REQUIRE(strstr(seen.log, "Game clock advanced by 10 seconds") != NULL);
    REQUIRE(strstr(seen.log, "Battery snapshot failed (code 1)") != NULL);

    g_battery_copy_fail_call = 0u;
    for (unsigned frame = 0; frame < 2u; ++frame) {
        retro_run();
        REQUIRE(g_battery_copy_calls == 3u + frame);
        REQUIRE(g_battery_copy_failures == 1u);
    }
    REQUIRE(save[0] == 0x5Au); /* the completed guest write appeared after copy recovery */
    REQUIRE(memcmp(rtc, before_rtc, sizeof(before_rtc)) != 0); /* clock and stamp were published together */

    uint8_t recovered_ram[8192u];
    uint8_t recovered_rtc[TEST_RTC_REGION_SIZE];
    memcpy(recovered_ram, save, sizeof(recovered_ram));
    memcpy(recovered_rtc, rtc, sizeof(recovered_rtc));

    uint8_t *candidate_rom = make_rom(0x10, 0x02);
    REQUIRE(candidate_rom != NULL);
    fix_checksum(candidate_rom);
    static const char candidate_path[] = "/home/SentinelUser/candidate.gb";
    const struct retro_game_info candidate = {candidate_path, candidate_rom, ROM_BYTES, NULL};
    g_battery_copy_fail_call = g_battery_copy_calls + 1u;
    const bool candidate_loaded = retro_load_game(&candidate);
    free(candidate_rom);
    REQUIRE(!candidate_loaded);
    REQUIRE(g_battery_copy_calls == 5u && g_battery_copy_failures == 2u);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == save);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == rtc);
    REQUIRE(memcmp(save, recovered_ram, sizeof(recovered_ram)) == 0);
    REQUIRE(memcmp(rtc, recovered_rtc, sizeof(recovered_rtc)) == 0);
    REQUIRE(seen.messages == 1u);
    REQUIRE(strstr(seen.message, "[initial battery snapshot failed]") != NULL);
    REQUIRE(strstr(seen.message, "Sentinel") == NULL && strstr(seen.log, "Sentinel") == NULL);

    g_battery_copy_fail_call = 0u;
    frontend_save_and_unload(); /* explicitly unload the retained prior game */
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == NULL);
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_RTC) == NULL);
    REQUIRE(g_frontend_store.ram[0] == 0x5Au);
    REQUIRE(memcmp(g_frontend_store.rtc, recovered_rtc, sizeof(recovered_rtc)) == 0);
    retro_deinit();
    g_fake_unix_time_available = false;
    return 0;
}

/* Load content the adapter must refuse, with a sentinel path the messages must never repeat. Exactly one
 * message arrives, it is the expected text, and the log holds the same text once. */
static int refusal(const char *expect, const uint8_t *data, size_t size)
{
    static const char path[] = "/home/SentinelUser/Sentinel Title.gb";
    memset(&seen, 0, sizeof(seen));
    retro_set_environment(environment);
    retro_set_video_refresh(video);
    retro_set_audio_sample_batch(audio_batch);
    retro_set_input_poll(input_poll);
    retro_set_input_state(input_state);
    retro_init();
    const struct retro_game_info content = {path, data, size, NULL};
    const bool loaded = retro_load_game(&content);
    if (seen.messages != 1u || strcmp(seen.message, expect) != 0)
        printf("expected [%s]\ngot %u [%s]\n", expect, seen.messages, seen.message);
    REQUIRE(!loaded);
    REQUIRE(seen.messages == 1u);
    REQUIRE(strcmp(seen.message, expect) == 0);
    REQUIRE(seen.log_lines == 1u && strstr(seen.log, expect) != NULL);
    REQUIRE(strstr(seen.message, "Sentinel") == NULL && strstr(seen.log, "Sentinel") == NULL);
    REQUIRE(strstr(seen.message, "/home") == NULL && strstr(seen.log, "/home") == NULL);
    retro_deinit();
    return 0;
}

static int load_refusal(void)
{
    uint8_t *rom;

    REQUIRE(refusal("GabbaBoy was given no game to run [no cartridge data]", NULL, 0) == 0);

    g_refuse_xrgb = 1;
    rom = make_rom(0x00, 0x00);
    REQUIRE(rom != NULL);
    fix_checksum(rom);
    REQUIRE(refusal("Your frontend cannot show the picture format GabbaBoy needs [XRGB8888 was refused]",
                    rom, ROM_BYTES) == 0);
    g_refuse_xrgb = 0;
    free(rom);

    rom = make_rom(0x00, 0x00);
    REQUIRE(rom != NULL);
    fix_checksum(rom);
    REQUIRE(refusal("GabbaBoy could not start this game because it has less cartridge data than its header "
                    "declares [256 bytes]", rom, 0x100) == 0);
    free(rom);

    rom = make_rom(0x00, 0x00);
    REQUIRE(rom != NULL);
    fix_checksum(rom);
    rom[0x14D] ^= 0x55u;
    REQUIRE(refusal("GabbaBoy could not start this game because its cartridge header does not check out "
                    "[header checksum $B2, 32768 bytes]", rom, ROM_BYTES) == 0);
    free(rom);

    rom = make_rom(0xFC, 0x00); /* pocket camera */
    REQUIRE(rom != NULL);
    fix_checksum(rom);
    REQUIRE(refusal("GabbaBoy does not support this kind of cartridge yet [cartridge type $FC]",
                    rom, ROM_BYTES) == 0);
    free(rom);

    rom = make_rom(0x03, 0x01);
    REQUIRE(rom != NULL);
    fix_checksum(rom);
    REQUIRE(refusal("GabbaBoy does not support this cartridge memory size yet [RAM size code $01]",
                    rom, ROM_BYTES) == 0);
    free(rom);

    rom = make_rom(0x00, 0x00);
    REQUIRE(rom != NULL);
    rom[0x148] = 0x0A;
    fix_checksum(rom);
    REQUIRE(refusal("GabbaBoy does not support this cartridge size yet [ROM size code $0A]",
                    rom, ROM_BYTES) == 0);
    free(rom);

    rom = make_rom(0x00, 0x00);
    REQUIRE(rom != NULL);
    rom[0x143] = 0x84; /* colour flag with a PGB bit */
    fix_checksum(rom);
    REQUIRE(refusal("GabbaBoy does not support this cartridge's console mode yet [mode flag $84 at $0143]",
                    rom, ROM_BYTES) == 0);
    free(rom);
    return 0;
}

/* The same refusal through a frontend with the basic message only, and with none of the optional interfaces. */
static int message_fallback(void)
{
    static const char expect[] = "GabbaBoy was given no game to run [no cartridge data]";
    for (int version = -1; version <= 1; ++version) {
        g_message_version = version;
        memset(&seen, 0, sizeof(seen));
        retro_set_environment(environment);
        retro_init();
        const struct retro_game_info content = {NULL, NULL, 0, NULL};
        REQUIRE(!retro_load_game(&content));
        REQUIRE(seen.messages == 1u);
        REQUIRE(strcmp(seen.message, expect) == 0);
        REQUIRE(seen.message_extended == (version >= 1));
        REQUIRE(seen.message_time == (version >= 1 ? 10000u : 600u));
        REQUIRE(strstr(seen.log, expect) != NULL);
        retro_deinit();
    }
    g_message_version = 1;
    return 0;
}

/* The first completion after boot or reset is the 144-line visible frame (131328 half-dots); later
 * calls complete the full 154-line frame (140448). Count the audio those calls should deliver. */
static uint64_t audio_expected_calls(unsigned frames)
{
    if (frames == 0)
        return 0;
    const uint64_t half_dots = (uint64_t)FIRST_FRAME_HALF_DOTS +
        (uint64_t)(frames - 1u) * FRAME_HALF_DOTS;
    return half_dots * 48000u / 8388608u;
}

/* Every call shows one video frame and delivers its audio: the first call after boot or reset
 * completes the 144-line frame (751.4 samples), later calls the 154-line frame (803.6 samples). */
static int run_checked(unsigned frames)
{
    for (unsigned frame = 0; frame < frames; ++frame) {
        const unsigned video_before = seen.video_calls;
        const uint64_t audio_before = seen.audio_frames;
        retro_run();
        REQUIRE(seen.video_calls == video_before + 1u);
        /* Only the first call may deliver the shorter 144-line frame. */
        const uint64_t lower = frame == 0u ? 750u : 802u;
        REQUIRE(seen.audio_frames - audio_before >= lower && seen.audio_frames - audio_before <= 806u);
    }
    return 0;
}

/* The guest hits an illegal opcode. The session goes on: every call still shows a frame and delivers its
 * audio, the player is told once, and a reset lets the message appear again for a new lockup. */
static int lockup_continue(void)
{
    static const char expect[] = "The game's processor locked up [illegal opcode $D3 at PC $0150]";
    uint8_t *rom = make_rom(0x00, 0x00);
    REQUIRE(rom != NULL);
    rom[0x150] = 0xD3;
    REQUIRE(start(rom) == 0);

    REQUIRE(run_checked(600u) == 0);
    REQUIRE(seen.video_calls == 600u);
    REQUIRE(seen.audio_frames + 1u >= audio_expected_calls(600u) && seen.audio_frames <= audio_expected_calls(600u) + 1u);
    if (seen.messages != 1u || strcmp(seen.message, expect) != 0)
        printf("got %u [%s]\n", seen.messages, seen.message);
    REQUIRE(seen.messages == 1u);
    REQUIRE(strcmp(seen.message, expect) == 0);
    REQUIRE(seen.message_extended && seen.message_time == 10000u);
    REQUIRE(seen.log_lines == 2u); /* the load line and the lockup line */

    retro_reset();
    REQUIRE(run_checked(60u) == 0);
    REQUIRE(seen.messages == 2u);
    REQUIRE(strcmp(seen.message, expect) == 0); /* the second lockup names its address and opcode too */
    REQUIRE(seen.video_calls == 660u);
    retro_deinit();
    return 0;
}

/* The guest enables cartridge RAM, selects a joypad line (P1 = `select`) and runs STOP; once it wakes it
 * writes $42 to cartridge RAM, which the frontend can see. While stopped every call still shows a frame and
 * delivers a frame of silence. Pressing `button` wakes it. */
static int stop_wake_with(uint8_t select, int button)
{
    const uint8_t program[] = {
        0x3E, 0x0A, 0xEA, 0x00, 0x00, /* LD A,$0A; LD ($0000),A   enable cartridge RAM */
        0x3E, select, 0xE0, 0x00,     /* LD A,select; LDH (P1),A  select a joypad line */
        0x10, 0x00,                   /* STOP */
        0x3E, 0x42, 0xEA, 0x00, 0xA0, /* LD A,$42; LD ($A000),A   proof that it woke */
        0x18, 0xFE,                   /* JR -2 */
    };
    uint8_t *rom = make_rom(0x03, 0x02);
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, program, sizeof(program));
    g_pressed = -1;
    REQUIRE(start(rom) == 0);
    const uint8_t *save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(save != NULL && retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) >= 1u);

    REQUIRE(run_checked(300u) == 0);
    REQUIRE(save[0] == 0xFFu); /* fresh cartridge RAM: the guest has not woken */
    REQUIRE(seen.audio_loud == 0u);
    REQUIRE(seen.messages == 0u);
    REQUIRE(seen.audio_frames + 1u >= guest_audio_expected() && seen.audio_frames <= guest_audio_expected() + 1u);

    g_pressed = button;
    REQUIRE(run_checked(10u) == 0);
    REQUIRE(save[0] == 0x42u);
    REQUIRE(seen.messages == 0u);
    REQUIRE(seen.audio_frames + 1u >= guest_audio_expected() && seen.audio_frames <= guest_audio_expected() + 1u);
    g_pressed = -1;
    retro_deinit();
    return 0;
}

/* The direction keys are selected and RIGHT is pressed: the core's own held-button wake and the adapter's
 * wake event agree here, so this case cannot tell the two apart (stop_wake_unselected does). */
static int stop_wake(void)
{
    return stop_wake_with(0x20, RETRO_DEVICE_ID_JOYPAD_RIGHT);
}

/* No joypad line is selected (P1 = $30), so the core sees no held selected button. Only the adapter's STOP
 * wake event can end the stop on a press of any button; without it the picture freezes for good. */
static int stop_wake_unselected(void)
{
    return stop_wake_with(0x30, RETRO_DEVICE_ID_JOYPAD_A);
}

/* STOP that crosses the PPU frame boundary returns GBB_STOP_FRAME_COMPLETE while the machine is stopped.
 * The adapter must record the machine's own STOP state, not the reason, so a press on the next call still
 * queues a STOP wake. The guest delays so STOP starts four half-dots before the first frame boundary
 * (131328) and ends on it, and leaves both joypad lines unselected, so only the adapter's wake event can
 * end the stop. With the pre-fix reason-derived flag the press is delivered as a normal press and the
 * guest never wakes. */
static int stop_wake_at_frame_boundary(void)
{
    static const uint8_t head[] = {
        0x3E, 0x0A, 0xEA, 0x00, 0x00,  /* LD A,$0A; LD ($0000),A   enable cartridge RAM */
        0x3E, 0x30, 0xE0, 0x00,        /* LD A,$30; LDH (P1),A     select no joypad line */
    };
    static const uint8_t tail[] = {
        0x01, 0xD1, 0x07,              /* LD BC,$07D1              2001 delay iterations */
        0x0B, 0x78, 0xB1, 0x20, 0xFB,  /* DEC BC; LD A,B; OR C; JR NZ,-5 */
        0x10, 0x00,                    /* STOP starts at 131320 and ends on the 131328 boundary */
        0x3E, 0x42, 0xEA, 0x00, 0xA0,  /* LD A,$42; LD ($A000),A   wake proof */
        0x18, 0xFE,                    /* JR -2 */
    };
    uint8_t *rom = make_rom(0x03, 0x02); /* MBC1, 8 KiB of battery RAM */
    REQUIRE(rom != NULL);
    size_t at = 0x150u;
    memcpy(rom + at, head, sizeof(head));
    at += sizeof(head);
    memset(rom + at, 0x00, 2390u); /* NOP sled: 2390 * 8 half-dots */
    at += 2390u;
    memcpy(rom + at, tail, sizeof(tail));
    g_pressed = -1;
    REQUIRE(start(rom) == 0);
    const uint8_t *save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(save != NULL && retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) >= 1u);

    /* The first call completes the 144-line frame during STOP, so its reason is FRAME_COMPLETE while the
     * machine is stopped. */
    const unsigned video_before = seen.video_calls;
    retro_run();
    REQUIRE(seen.video_calls == video_before + 1u);
    REQUIRE(save[0] == 0xFFu); /* the guest has not woken */

    /* A press on an unselected line must still wake it through the adapter's STOP wake event. */
    g_pressed = RETRO_DEVICE_ID_JOYPAD_A;
    REQUIRE(run_checked(10u) == 0);
    REQUIRE(save[0] == 0x42u);
    g_pressed = -1;
    retro_deinit();
    return 0;
}

/* The quoted value of `key = "value"` in the core information file. */
static int info_value(const char *key, char *out, size_t capacity)
{
    FILE *file = fopen(g_info_path, "rb");
    if (file == NULL)
        return 0;
    char line[256];
    const size_t key_length = strlen(key);
    int found = 0;
    while (!found && fgets(line, sizeof(line), file) != NULL) {
        if (strncmp(line, key, key_length) != 0 || strncmp(line + key_length, " = \"", 4) != 0)
            continue;
        const char *value = line + key_length + 4;
        const char *end = strchr(value, '"');
        if (end != NULL && (size_t)(end - value) < capacity) {
            memcpy(out, value, (size_t)(end - value));
            out[end - value] = '\0';
            found = 1;
        }
    }
    fclose(file);
    return found;
}

static int has_extension(const char *list, const char *extension)
{
    const size_t length = strlen(extension);
    for (const char *at = list; *at != '\0';) {
        const size_t span = strcspn(at, "|");
        if (span == length && memcmp(at, extension, length) == 0)
            return 1;
        at += span;
        if (*at == '|')
            ++at;
    }
    return 0;
}

static int content_info(void)
{
    struct retro_system_info info;
    char value[128];
    memset(&info, 0, sizeof(info));
    retro_get_system_info(&info);
    REQUIRE(g_info_path != NULL);
    REQUIRE(info_value("corename", value, sizeof(value)) && strcmp(value, info.library_name) == 0);
    REQUIRE(info_value("supported_extensions", value, sizeof(value)));
    REQUIRE(strcmp(value, info.valid_extensions) == 0);
    /* The information file is not bumped by the release tooling, so a release that forgets it fails here. */
    char version[64];
    REQUIRE(info_value("display_version", version, sizeof(version)) && strcmp(version, info.library_version) == 0);
    static const char *const required[] = {"gb", "gbc", "dmg", "cgb"};
    for (size_t i = 0; i < sizeof(required) / sizeof(required[0]); ++i)
        REQUIRE(has_extension(value, required[i]));
    return 0;
}

static void capture_state_sequence(struct state_output_capture *capture, const int *buttons, size_t count)
{
    memset(capture, 0, sizeof(*capture));
    active_state_capture = capture;
    for (size_t i = 0; i < count && capture->frame_count < STATE_REPLAY_FRAMES; ++i) {
        g_pressed = buttons[i];
        retro_run();
        ++capture->frame_count;
    }
    active_state_capture = NULL;
}

static int state_capture_has_active_output(const struct state_output_capture *capture)
{
    if (capture->overflow || capture->frame_count != STATE_REPLAY_FRAMES)
        return 0;
    int varied_pixels = 0;
    int changed_frame = 0;
    int nonzero_audio = 0;
    const uint32_t first_pixel = capture->pixels[0][0];
    for (unsigned frame = 0; frame < STATE_REPLAY_FRAMES; ++frame) {
        if (capture->video_calls[frame] != 1u || capture->audio_frames[frame] == 0u)
            return 0;
        for (size_t pixel = 0; pixel < WIDTH * HEIGHT; ++pixel)
            varied_pixels |= capture->pixels[frame][pixel] != first_pixel;
        for (size_t sample = 0; sample < capture->audio_frames[frame] * 2u; ++sample)
            nonzero_audio |= capture->pcm[frame][sample] != 0;
        if (frame != 0u && memcmp(capture->pixels[0], capture->pixels[frame],
                                  sizeof(capture->pixels[0])) != 0)
            changed_frame = 1;
    }
    return varied_pixels && changed_frame && nonzero_audio;
}

static int state_replay_output_matches(void)
{
    const struct state_output_capture *ahead = &state_output_captures[0];
    const struct state_output_capture *replay = &state_output_captures[1];
    if (ahead->overflow || replay->overflow || ahead->frame_count != replay->frame_count)
        return 0;
    for (unsigned frame = 0; frame < ahead->frame_count; ++frame) {
        if (ahead->video_calls[frame] != replay->video_calls[frame] ||
            ahead->audio_frames[frame] != replay->audio_frames[frame] ||
            memcmp(ahead->pixels[frame], replay->pixels[frame], sizeof(ahead->pixels[frame])) != 0 ||
            memcmp(ahead->pcm[frame], replay->pcm[frame], ahead->audio_frames[frame] * 2u * sizeof(int16_t)) != 0)
            return 0;
    }
    return 1;
}

static int state_image_available(void)
{
    return retro_serialize_size() > 20u;
}

#define STATE_REPLAY_REQUIRE(condition) do { if (!(condition)) { \
    printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, #condition); goto state_replay_fail; \
} } while (0)

static int state_replay(void)
{
    static const uint8_t guest[] = {
        0x3E, 0x80, 0xEA, 0x26, 0xFF,       /* NR52: power on */
        0x3E, 0x77, 0xEA, 0x24, 0xFF,       /* NR50: full left/right level */
        0x3E, 0x11, 0xEA, 0x25, 0xFF,       /* NR51: route pulse one to both */
        0x3E, 0xF0, 0xEA, 0x12, 0xFF,       /* NR12: pulse DAC/envelope */
        0x3E, 0x80, 0xEA, 0x11, 0xFF,       /* NR11: duty and length */
        0x3E, 0xF0, 0xEA, 0x13, 0xFF,
        0x3E, 0x87, 0xEA, 0x14, 0xFF,       /* NR14: trigger and frequency */
        0xAF, 0xE0, 0x47,                   /* white BGP */
        0x01, 0x00, 0x20,                   /* countdown crosses a visible frame boundary */
        0x0B, 0x78, 0xB1, 0x20, 0xFB,       /* DEC BC; LD A,B; OR C; JR NZ,-5 */
        0x21, 0x00, 0xA0, 0x7E, 0xE0, 0x47, /* unmapped read changes BGP to black */
        0x18, 0xFE,
    };
    static const int inputs[STATE_REPLAY_FRAMES] = {
        RETRO_DEVICE_ID_JOYPAD_RIGHT, -1, RETRO_DEVICE_ID_JOYPAD_A,
        -1, RETRO_DEVICE_ID_JOYPAD_START, -1,
    };
    uint8_t *state = NULL;
    uint8_t *rom = make_rom(0x00, 0x00);
    if (rom == NULL)
        return 1;
    memcpy(rom + 0x150, guest, sizeof(guest));
    if (start(rom) != 0)
        return 1;
    if (run_checked(2u) != 0)
        goto state_replay_fail;
    /* The per-call bound cannot catch a one-frame shortfall that another frame over-delivers, so
     * pin the two-frame total as well. */
    STATE_REPLAY_REQUIRE(seen.audio_frames + 1u >= audio_expected_calls(2u) &&
                         seen.audio_frames <= audio_expected_calls(2u) + 1u);

    STATE_REPLAY_REQUIRE(state_image_available());
    const size_t state_size = retro_serialize_size();
    state = malloc(state_size);
    STATE_REPLAY_REQUIRE(state != NULL);
    STATE_REPLAY_REQUIRE(retro_serialize(state, state_size));

    capture_state_sequence(&state_output_captures[0], inputs, STATE_REPLAY_FRAMES);
    STATE_REPLAY_REQUIRE(state_capture_has_active_output(&state_output_captures[0]));
    STATE_REPLAY_REQUIRE(retro_unserialize(state, state_size));
    capture_state_sequence(&state_output_captures[1], inputs, STATE_REPLAY_FRAMES);
    g_pressed = -1;
    STATE_REPLAY_REQUIRE(state_replay_output_matches());

    free(state);
    state = NULL;
    retro_deinit();
    return 0;

state_replay_fail:
    active_state_capture = NULL;
    g_pressed = -1;
    free(state);
    retro_deinit();
    return 1;
}

#undef STATE_REPLAY_REQUIRE

static uint32_t state_test_read_u32_le(const uint8_t bytes[4])
{
    return (uint32_t)bytes[0] | ((uint32_t)bytes[1] << 8) |
           ((uint32_t)bytes[2] << 16) | ((uint32_t)bytes[3] << 24);
}

static int32_t state_test_read_i32_le(const uint8_t bytes[4])
{
    const uint32_t raw = state_test_read_u32_le(bytes);
    if (raw <= (uint32_t)INT32_MAX)
        return (int32_t)raw;
    return -(int32_t)(UINT32_MAX - raw) - 1;
}

static uint32_t state_test_crc32_update(uint32_t crc, const uint8_t *bytes, size_t size)
{
    for (size_t i = 0; i < size; ++i) {
        crc ^= bytes[i];
        for (unsigned bit = 0; bit < 8u; ++bit)
            crc = (crc >> 1) ^ ((crc & 1u) ? UINT32_C(0xEDB88320) : 0u);
    }
    return crc;
}

/* Independent test-side CRC reference, including the documented CRC-32/ISO-HDLC check vector. */
static uint32_t state_test_crc32(const uint8_t *bytes, size_t size)
{
    return state_test_crc32_update(UINT32_C(0xFFFFFFFF), bytes, size) ^ UINT32_C(0xFFFFFFFF);
}

static void state_test_store_u32_le(uint8_t bytes[4], uint32_t value);
static void state_test_repair_wrapper_crc(uint8_t *state);

static int state_test_all_bytes(const uint8_t *bytes, size_t size, uint8_t value)
{
    for (size_t i = 0; i < size; ++i)
        if (bytes[i] != value)
            return 0;
    return 1;
}

static int state_overlong_input_rejected(const void *bytes, size_t size)
{
    return !retro_unserialize(bytes, size);
}

#define STATE_ENVELOPE_REQUIRE(condition) do { if (!(condition)) { \
    printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, #condition); goto state_envelope_fail; \
} } while (0)

static int state_envelope(void)
{
    uint8_t *state = NULL;
    uint8_t *long_output = NULL;
    uint8_t *overlong_input = NULL;
    uint8_t *v1_state = NULL;
    uint8_t *cgb_state = NULL;
    uint8_t *rom = make_rom(0x03, 0x02); /* MBC1 RAM + battery gives a distinct native size and pending import. */
    if (rom == NULL)
        return 1;
    g_state_size_calls = 0u;
    g_battery_import_calls = 0u;
    const int started = start(rom);
    rom = NULL; /* start owns and frees the synthetic ROM on both outcomes. */
    STATE_ENVELOPE_REQUIRE(started == 0);

    const size_t dmg_size = retro_serialize_size();
    STATE_ENVELOPE_REQUIRE(dmg_size > 20u);
    STATE_ENVELOPE_REQUIRE(g_state_size_calls == 1u);
    for (unsigned i = 0; i < 8u; ++i)
        STATE_ENVELOPE_REQUIRE(retro_serialize_size() == dmg_size);
    STATE_ENVELOPE_REQUIRE(g_state_size_calls == 1u);
    STATE_ENVELOPE_REQUIRE(g_battery_import_calls == 0u);
    STATE_ENVELOPE_REQUIRE(dmg_size <= SIZE_MAX - 32u);

    state = malloc(dmg_size);
    long_output = malloc(dmg_size + 11u);
    v1_state = malloc(dmg_size);
    STATE_ENVELOPE_REQUIRE(state != NULL && long_output != NULL && v1_state != NULL);
    memset(state, 0x5Au, dmg_size);
    STATE_ENVELOPE_REQUIRE(!retro_serialize(NULL, dmg_size));
    STATE_ENVELOPE_REQUIRE(!retro_serialize(state, dmg_size - 1u));
    STATE_ENVELOPE_REQUIRE(state_test_all_bytes(state, dmg_size, 0x5Au));
    STATE_ENVELOPE_REQUIRE(!retro_unserialize(NULL, dmg_size));
    STATE_ENVELOPE_REQUIRE(!retro_unserialize(state, dmg_size - 1u));
    STATE_ENVELOPE_REQUIRE(g_battery_import_calls == 0u);

    memset(long_output, 0xA5u, dmg_size + 11u);
    STATE_ENVELOPE_REQUIRE(retro_serialize(long_output, dmg_size + 11u));
    STATE_ENVELOPE_REQUIRE(state_test_all_bytes(long_output + dmg_size, 11u, 0xA5u));
    STATE_ENVELOPE_REQUIRE(g_battery_import_calls == 1u);
    memcpy(state, long_output, dmg_size);
    STATE_ENVELOPE_REQUIRE(state_test_crc32((const uint8_t *)"123456789", 9u) == UINT32_C(0xCBF43926));
    STATE_ENVELOPE_REQUIRE(memcmp(state, "GBLR", 4u) == 0);
    STATE_ENVELOPE_REQUIRE(state[4] == 2u);
    STATE_ENVELOPE_REQUIRE(state[5] == 0u);
    STATE_ENVELOPE_REQUIRE(state[6] == 0u);
    STATE_ENVELOPE_REQUIRE(state[7] == 0u);
    STATE_ENVELOPE_REQUIRE(state_test_read_i32_le(state + 8u) >= -48 &&
                           state_test_read_i32_le(state + 8u) <= 48);
    STATE_ENVELOPE_REQUIRE(state_test_read_u32_le(state + 12u) < 8388608u);
    STATE_ENVELOPE_REQUIRE(state_test_read_u32_le(state + 16u) == state_test_crc32(state, 16u));
    STATE_ENVELOPE_REQUIRE(memcmp(state + 20u, "GBBS", 4u) == 0);
    STATE_ENVELOPE_REQUIRE(state_test_read_u32_le(state + 20u + 56u) == dmg_size - 20u);

    /* Reload the same identity to re-arm the ordinary first-run import, then reject bad shapes before it. */
    rom = make_rom(0x03, 0x02);
    STATE_ENVELOPE_REQUIRE(rom != NULL);
    fix_checksum(rom);
    const struct retro_game_info same_game = {NULL, rom, ROM_BYTES, NULL};
    const bool same_loaded = retro_load_game(&same_game);
    free(rom);
    rom = NULL;
    STATE_ENVELOPE_REQUIRE(same_loaded);
    STATE_ENVELOPE_REQUIRE(retro_serialize_size() == dmg_size);
    STATE_ENVELOPE_REQUIRE(g_state_size_calls == 2u);

    const size_t overlong_size = dmg_size + 13u;
    overlong_input = malloc(overlong_size);
    STATE_ENVELOPE_REQUIRE(overlong_input != NULL);
    memcpy(overlong_input, state, dmg_size);
    memset(overlong_input + dmg_size, 0xC3u, 13u);
    memset(long_output, 0x6Bu, dmg_size + 11u);
    STATE_ENVELOPE_REQUIRE(!retro_serialize(NULL, dmg_size));
    STATE_ENVELOPE_REQUIRE(!retro_serialize(long_output, dmg_size - 1u));
    STATE_ENVELOPE_REQUIRE(state_test_all_bytes(long_output, dmg_size + 11u, 0x6Bu));
    STATE_ENVELOPE_REQUIRE(!retro_unserialize(NULL, dmg_size));
    STATE_ENVELOPE_REQUIRE(!retro_unserialize(state, dmg_size - 1u));
    STATE_ENVELOPE_REQUIRE(state_overlong_input_rejected(overlong_input, overlong_size));
    STATE_ENVELOPE_REQUIRE(g_battery_import_calls == 1u);

    STATE_ENVELOPE_REQUIRE(retro_serialize(state, dmg_size));
    STATE_ENVELOPE_REQUIRE(g_battery_import_calls == 2u);
    STATE_ENVELOPE_REQUIRE(retro_unserialize(state, dmg_size));
    STATE_ENVELOPE_REQUIRE(g_battery_import_calls == 2u);

    /* A version-1 envelope keeps its unsigned 0..48 debt meaning; a version-2 save follows it. */
    memcpy(v1_state, state, dmg_size);
    v1_state[4] = 1u;
    state_test_store_u32_le(v1_state + 8u, 48u);
    state_test_repair_wrapper_crc(v1_state);
    STATE_ENVELOPE_REQUIRE(retro_unserialize(v1_state, dmg_size));
    STATE_ENVELOPE_REQUIRE(retro_serialize(v1_state, dmg_size));
    STATE_ENVELOPE_REQUIRE(v1_state[4] == 2u);
    STATE_ENVELOPE_REQUIRE(state_test_read_i32_le(v1_state + 8u) == 48);
    STATE_ENVELOPE_REQUIRE(g_battery_import_calls == 2u);

    STATE_ENVELOPE_REQUIRE(retro_serialize_size() == dmg_size);
    retro_reset();
    STATE_ENVELOPE_REQUIRE(retro_serialize_size() == dmg_size);
    STATE_ENVELOPE_REQUIRE(g_state_size_calls == 2u);
    retro_run();
    STATE_ENVELOPE_REQUIRE(retro_serialize_size() == dmg_size);

    rom = make_rom(0xFC, 0x00); /* Unsupported Pocket Camera candidate leaves the admitted game untouched. */
    STATE_ENVELOPE_REQUIRE(rom != NULL);
    fix_checksum(rom);
    const struct retro_game_info refused_game = {NULL, rom, ROM_BYTES, NULL};
    const bool refused_loaded = retro_load_game(&refused_game);
    free(rom);
    rom = NULL;
    STATE_ENVELOPE_REQUIRE(!refused_loaded);
    STATE_ENVELOPE_REQUIRE(retro_serialize_size() == dmg_size);
    STATE_ENVELOPE_REQUIRE(g_state_size_calls == 2u);

    rom = make_rom(0x00, 0x00);
    STATE_ENVELOPE_REQUIRE(rom != NULL);
    rom[0x143] = 0x80u;
    fix_checksum(rom);
    const struct retro_game_info cgb_game = {NULL, rom, ROM_BYTES, NULL};
    const bool cgb_loaded = retro_load_game(&cgb_game);
    free(rom);
    rom = NULL;
    STATE_ENVELOPE_REQUIRE(cgb_loaded);
    const size_t cgb_size = retro_serialize_size();
    STATE_ENVELOPE_REQUIRE(cgb_size > 20u && cgb_size != dmg_size);
    STATE_ENVELOPE_REQUIRE(g_state_size_calls == 3u);
    cgb_state = malloc(cgb_size);
    STATE_ENVELOPE_REQUIRE(cgb_state != NULL);
    STATE_ENVELOPE_REQUIRE(retro_serialize(cgb_state, cgb_size));
    STATE_ENVELOPE_REQUIRE(memcmp(cgb_state, "GBLR", 4u) == 0);
    STATE_ENVELOPE_REQUIRE(memcmp(cgb_state + 20u, "GBBS", 4u) == 0);
    STATE_ENVELOPE_REQUIRE(state_test_read_u32_le(cgb_state + 20u + 56u) == cgb_size - 20u);
    retro_reset();
    STATE_ENVELOPE_REQUIRE(retro_serialize_size() == cgb_size);
    retro_run();
    STATE_ENVELOPE_REQUIRE(retro_serialize_size() == cgb_size);
    STATE_ENVELOPE_REQUIRE(g_state_size_calls == 3u);

    retro_unload_game();
    STATE_ENVELOPE_REQUIRE(retro_serialize_size() == 0u);
    STATE_ENVELOPE_REQUIRE(!retro_serialize(cgb_state, cgb_size));
    STATE_ENVELOPE_REQUIRE(!retro_unserialize(cgb_state, cgb_size));
    retro_deinit();
    free(state);
    free(long_output);
    free(overlong_input);
    free(v1_state);
    free(cgb_state);
    return 0;

state_envelope_fail:
    free(rom);
    free(state);
    free(long_output);
    free(overlong_input);
    free(v1_state);
    free(cgb_state);
    retro_deinit();
    return 1;
}

#undef STATE_ENVELOPE_REQUIRE

enum {
    TEST_STATE_ENVELOPE_BYTES = 20u,
    TEST_NATIVE_HEADER_BYTES = 64u,
    TEST_LIVE_RAM_BYTES = 8192u,
    TEST_LIVE_RTC_BYTES = TEST_RTC_REGION_SIZE,
    TEST_NATIVE_MBC3_RAM_ENABLED_OFFSET = TEST_NATIVE_HEADER_BYTES + TEST_LIVE_RAM_BYTES + 3u,
};

static void state_test_store_u32_le(uint8_t bytes[4], uint32_t value)
{
    for (unsigned i = 0; i < 4u; ++i)
        bytes[i] = (uint8_t)(value >> (i * 8u));
}

static uint32_t state_test_native_crc32(const uint8_t *native, size_t size)
{
    if (native == NULL || size < TEST_NATIVE_HEADER_BYTES)
        return 0u;
    uint32_t crc = state_test_crc32_update(UINT32_C(0xFFFFFFFF), native, 60u);
    crc = state_test_crc32_update(crc, native + TEST_NATIVE_HEADER_BYTES,
                                  size - TEST_NATIVE_HEADER_BYTES);
    return crc ^ UINT32_C(0xFFFFFFFF);
}

static int state_test_native_shape_and_crc(const uint8_t *native, size_t size)
{
    return native != NULL && size >= TEST_NATIVE_HEADER_BYTES &&
           memcmp(native, "GBBS", 4u) == 0 &&
           state_test_read_u32_le(native + 56u) == size &&
           state_test_read_u32_le(native + 60u) == state_test_native_crc32(native, size);
}

static void state_test_repair_native_crc(uint8_t *native, size_t size)
{
    state_test_store_u32_le(native + 60u, state_test_native_crc32(native, size));
}

static void state_test_repair_wrapper_crc(uint8_t *state)
{
    state_test_store_u32_le(state + 16u, state_test_crc32(state, 16u));
}

static int state_test_make_foreign_native(const uint8_t *rom, uint8_t *native, size_t size)
{
    gbb_instance *source = NULL;
    gbb_instance *matching_target = NULL;
    size_t measured = 0u;
    int ok = gbb_create(GBB_PROFILE_DMG_CPU_B, &source) == GBB_OK &&
             gbb_create(GBB_PROFILE_DMG_CPU_B, &matching_target) == GBB_OK;
    if (ok)
        ok = gbb_load_rom(source, rom, ROM_BYTES) == GBB_OK &&
             gbb_load_rom(matching_target, rom, ROM_BYTES) == GBB_OK;
    if (ok)
        ok = gbb_state_size(source, &measured) == GBB_OK && measured == size &&
             gbb_save_state(source, native, size) == GBB_OK;
    if (ok)
        ok = state_test_native_shape_and_crc(native, size) &&
             gbb_load_state(matching_target, native, size) == GBB_OK;
    gbb_destroy(matching_target);
    gbb_destroy(source);
    return ok;
}

static int state_input_edit_native_queue(const uint8_t *rom, uint8_t *state, size_t state_size,
                                        const gbb_input_event *events, size_t event_count,
                                        gbb_input_clock *before, gbb_input_clock *after)
{
    if (rom == NULL || state == NULL || state_size <= TEST_STATE_ENVELOPE_BYTES ||
        (event_count != 0u && events == NULL))
        return 0;
    gbb_instance *clone = NULL;
    const size_t native_size = state_size - TEST_STATE_ENVELOPE_BYTES;
    int ok = gbb_create(GBB_PROFILE_DMG_CPU_B, &clone) == GBB_OK && clone != NULL;
    if (ok)
        ok = gbb_load_rom(clone, rom, ROM_BYTES) == GBB_OK &&
             gbb_load_state(clone, state + TEST_STATE_ENVELOPE_BYTES, native_size) == GBB_OK;
    if (ok) {
        gbb_input_clock clock = {.struct_size = sizeof(clock)};
        ok = gbb_get_input_clock(clone, &clock) == GBB_OK;
        if (ok && before != NULL)
            *before = clock;
    }
    if (ok)
        ok = gbb_queue_events(clone, events, event_count) == GBB_OK;
    if (ok) {
        gbb_input_clock clock = {.struct_size = sizeof(clock)};
        ok = gbb_get_input_clock(clone, &clock) == GBB_OK;
        if (ok && after != NULL)
            *after = clock;
    }
    if (ok)
        ok = gbb_save_state(clone, state + TEST_STATE_ENVELOPE_BYTES, native_size) == GBB_OK;
    gbb_destroy(clone);
    return ok;
}

static int state_input_native_clock(const uint8_t *rom, const uint8_t *state, size_t state_size,
                                    gbb_input_clock *out)
{
    if (rom == NULL || state == NULL || out == NULL || state_size <= TEST_STATE_ENVELOPE_BYTES)
        return 0;
    gbb_instance *clone = NULL;
    const size_t native_size = state_size - TEST_STATE_ENVELOPE_BYTES;
    int ok = gbb_create(GBB_PROFILE_DMG_CPU_B, &clone) == GBB_OK && clone != NULL;
    if (ok)
        ok = gbb_load_rom(clone, rom, ROM_BYTES) == GBB_OK &&
             gbb_load_state(clone, state + TEST_STATE_ENVELOPE_BYTES, native_size) == GBB_OK;
    if (ok) {
        out->struct_size = sizeof(*out);
        ok = gbb_get_input_clock(clone, out) == GBB_OK;
    }
    gbb_destroy(clone);
    return ok;
}

#define STATE_INPUT_CHECK(condition, marker) do { if (!(condition)) { \
    printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, marker); goto state_input_fail; \
} } while (0)

static int state_input(void)
{
    static const uint8_t guest[] = {
        0x3E, 0x0A, 0xEA, 0x00, 0x00,             /* Enable MBC1 RAM. */
        0x3E, 0x20, 0xE0, 0x00, 0xF0, 0x00,       /* Select directions and read P1. */
        0xEA, 0x00, 0xA0,                         /* Current direction row -> RAM[0]. */
        0xE6, 0x03, 0xFE, 0x03, 0x28, 0x05,       /* No direction pressed? */
        0x3E, 0xA5, 0xEA, 0x02, 0xA0,             /* Sticky direction observation. */
        0x3E, 0x10, 0xE0, 0x00, 0xF0, 0x00,       /* Select buttons and read P1. */
        0xEA, 0x01, 0xA0,                         /* Current button row -> RAM[1]. */
        0xE6, 0x0F, 0xFE, 0x0F, 0x28, 0x05,       /* No button pressed? */
        0x3E, 0xA5, 0xEA, 0x03, 0xA0,             /* Sticky button observation. */
        0x18, 0xD6                                /* Poll again from the first row. */
    };
    const unsigned right_b = (1u << RETRO_DEVICE_ID_JOYPAD_RIGHT) |
                             (1u << RETRO_DEVICE_ID_JOYPAD_B);
    const unsigned left_a = (1u << RETRO_DEVICE_ID_JOYPAD_LEFT) |
                            (1u << RETRO_DEVICE_ID_JOYPAD_A);
    uint8_t *rom = make_rom(0x03, 0x02);
    uint8_t *clone_rom = NULL;
    uint8_t *state = NULL;
    uint8_t *candidate = NULL;
    uint8_t *after = NULL;
    size_t state_size = 0u;
    int started = 0;
    if (rom == NULL)
        return 1;
    memcpy(rom + 0x150u, guest, sizeof(guest));
    fix_checksum(rom);
    clone_rom = malloc(ROM_BYTES);
    if (clone_rom == NULL)
        goto state_input_fail;
    memcpy(clone_rom, rom, ROM_BYTES);
    g_pressed = -1;
    g_pressed_mask_enabled = true;
    g_pressed_mask = right_b;
    if (start(rom) != 0) {
        rom = NULL; /* start always transfers and frees its ROM argument. */
        retro_deinit();
        goto state_input_fail;
    }
    rom = NULL;
    started = 1;
    retro_set_controller_port_device(0u, RETRO_DEVICE_JOYPAD);
    retro_run();
    retro_run();
    const uint8_t *save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_INPUT_CHECK(save != NULL && retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) >= 4u,
                      "state_input_guest_battery_ram_available");
    STATE_INPUT_CHECK(save[0] == 0xEEu && save[1] == 0xDDu,
                      "state_input_simultaneous_direction_and_button_rows_observed");

    state_size = retro_serialize_size();
    state = malloc(state_size);
    candidate = malloc(state_size);
    after = malloc(state_size);
    STATE_INPUT_CHECK(state_size > TEST_STATE_ENVELOPE_BYTES + TEST_NATIVE_HEADER_BYTES &&
                      state != NULL && candidate != NULL && after != NULL,
                      "state_input_state_buffers_available");
    STATE_INPUT_CHECK(retro_serialize(state, state_size), "state_input_baseline_serializes");

    /* The saved adapter mask is already RIGHT+B. Native queued LEFT+A disagree until the later
     * adapter admission time, even though the live and saved adapter masks are equal. */
    gbb_input_clock before = {.struct_size = sizeof(before)};
    gbb_input_clock queued = {.struct_size = sizeof(queued)};
    memcpy(candidate, state, state_size);
    STATE_INPUT_CHECK(state_input_native_clock(clone_rom, candidate, state_size, &before),
                      "state_input_native_clock_available");
    const uint64_t press_at = before.now_half_dots + 64u;
    const uint64_t reconcile_at = before.now_half_dots + 50000u;
    const gbb_input_event saved_events[] = {
        {press_at, GBB_INPUT_BUTTON_PRESS, GBB_BUTTON_LEFT},
        {press_at, GBB_INPUT_BUTTON_PRESS, GBB_BUTTON_A},
        {reconcile_at, GBB_INPUT_STOP_WAKE, 1u}
    };
    STATE_INPUT_CHECK(state_input_edit_native_queue(clone_rom, candidate, state_size, saved_events,
                                                     sizeof(saved_events) / sizeof(saved_events[0]),
                                                     &before, &queued),
                      "state_input_saved_events_queue");
    STATE_INPUT_CHECK(before.queued_count == 0u && before.now_half_dots < press_at &&
                      press_at < reconcile_at && queued.queued_count == 3u &&
                      queued.last_queued_half_dots == reconcile_at,
                      "state_input_saved_event_window_is_bounded");
    STATE_INPUT_CHECK(retro_unserialize(candidate, state_size), "state_input_equal_mask_restore");
    retro_run();
    save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_INPUT_CHECK(save != NULL && save[0] == 0xEEu && save[1] == 0xDDu &&
                      save[2] == 0xA5u && save[3] == 0xA5u,
                      "state_input_equal_mask_all_levels");
    STATE_INPUT_CHECK(retro_serialize(after, state_size), "state_input_equal_mask_reserializes");
    gbb_input_clock crossed = {.struct_size = sizeof(crossed)};
    STATE_INPUT_CHECK(state_input_native_clock(clone_rom, after, state_size, &crossed) &&
                      crossed.now_half_dots > reconcile_at && crossed.queued_count == 0u,
                      "state_input_saved_events_crossed_before_physical_snapshot");

    /* Fill all 64 saved slots with the press plus late, harmless STOP_WAKE events. The first
     * restored run drains them; the next poll must retry the same complete physical snapshot. */
    memcpy(candidate, after, state_size);
    STATE_INPUT_CHECK(state_input_native_clock(clone_rom, candidate, state_size, &before),
                      "state_input_retry_native_clock_available");
    const uint64_t retry_press_at = before.now_half_dots + 64u;
    const uint64_t retry_at = before.now_half_dots + 50000u;
    gbb_input_event full_queue[64];
    full_queue[0] = (gbb_input_event){retry_press_at, GBB_INPUT_BUTTON_PRESS, GBB_BUTTON_A};
    for (size_t i = 1u; i < sizeof(full_queue) / sizeof(full_queue[0]); ++i)
        full_queue[i] = (gbb_input_event){retry_at, GBB_INPUT_STOP_WAKE, 1u};
    STATE_INPUT_CHECK(state_input_edit_native_queue(clone_rom, candidate, state_size, full_queue,
                                                     sizeof(full_queue) / sizeof(full_queue[0]),
                                                     &before, &queued),
                      "state_input_full_queue_seeded");
    STATE_INPUT_CHECK(before.now_half_dots < retry_press_at && retry_press_at < retry_at &&
                      queued.queued_count == 64u && queued.last_queued_half_dots == retry_at,
                      "state_input_full_queue_window_is_bounded");
    STATE_INPUT_CHECK(retro_unserialize(candidate, state_size), "state_input_full_queue_restore");
    retro_run();
    save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_INPUT_CHECK(save != NULL && save[1] == 0xDCu,
                      "state_input_full_queue_waits_until_saved_work_drains");
    STATE_INPUT_CHECK(retro_serialize(after, state_size), "state_input_full_queue_drained_serializes");
    crossed.struct_size = sizeof(crossed);
    STATE_INPUT_CHECK(state_input_native_clock(clone_rom, after, state_size, &crossed) &&
                      crossed.now_half_dots > retry_at && crossed.queued_count == 0u,
                      "state_input_full_queue_drained_before_retry_poll");
    retro_run();
    save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_INPUT_CHECK(save != NULL && save[1] == 0xDDu,
                      "state_input_full_queue_retried");

    /* An enabled opposite mask replaces both selected groups after earlier saved levels. */
    STATE_INPUT_CHECK(retro_serialize(after, state_size), "state_input_opposite_mask_baseline");
    memcpy(candidate, after, state_size);
    STATE_INPUT_CHECK(state_input_native_clock(clone_rom, candidate, state_size, &before),
                      "state_input_opposite_native_clock_available");
    const uint64_t opposite_at = before.now_half_dots + 64u;
    const uint64_t opposite_reconcile_at = before.now_half_dots + 50000u;
    const gbb_input_event opposite_events[] = {
        {opposite_at, GBB_INPUT_BUTTON_RELEASE, GBB_BUTTON_RIGHT},
        {opposite_at, GBB_INPUT_BUTTON_RELEASE, GBB_BUTTON_B},
        {opposite_reconcile_at, GBB_INPUT_STOP_WAKE, 1u}
    };
    STATE_INPUT_CHECK(state_input_edit_native_queue(clone_rom, candidate, state_size, opposite_events,
                                                     sizeof(opposite_events) / sizeof(opposite_events[0]),
                                                     &before, &queued),
                      "state_input_opposite_events_queue");
    STATE_INPUT_CHECK(retro_unserialize(candidate, state_size), "state_input_opposite_mask_restore");
    g_pressed_mask = left_a;
    retro_run();
    save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_INPUT_CHECK(save != NULL && save[0] == 0xEDu && save[1] == 0xDEu,
                      "state_input_opposite_mask_levels_observed");

    /* A disabled frontend joypad is the all-released physical snapshot. The saved queue presses
     * RIGHT+B first; the forced levels at the later admission time must release those too. */
    STATE_INPUT_CHECK(retro_serialize(after, state_size), "state_input_disabled_baseline");
    memcpy(candidate, after, state_size);
    STATE_INPUT_CHECK(state_input_native_clock(clone_rom, candidate, state_size, &before),
                      "state_input_disabled_native_clock_available");
    const uint64_t disabled_press_at = before.now_half_dots + 64u;
    const uint64_t disabled_reconcile_at = before.now_half_dots + 50000u;
    const gbb_input_event disabled_events[] = {
        {disabled_press_at, GBB_INPUT_BUTTON_PRESS, GBB_BUTTON_RIGHT},
        {disabled_press_at, GBB_INPUT_BUTTON_PRESS, GBB_BUTTON_B},
        {disabled_reconcile_at, GBB_INPUT_STOP_WAKE, 1u}
    };
    STATE_INPUT_CHECK(state_input_edit_native_queue(clone_rom, candidate, state_size, disabled_events,
                                                     sizeof(disabled_events) / sizeof(disabled_events[0]),
                                                     &before, &queued),
                      "state_input_disabled_events_queue");
    STATE_INPUT_CHECK(retro_unserialize(candidate, state_size), "state_input_disabled_restore");
    retro_set_controller_port_device(0u, RETRO_DEVICE_NONE);
    retro_run();
    save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_INPUT_CHECK(save != NULL && save[0] == 0xEFu && save[1] == 0xDFu,
                      "state_input_disabled_joypad_means_all_released");

    retro_set_controller_port_device(0u, RETRO_DEVICE_JOYPAD);
    free(after);
    free(candidate);
    free(state);
    free(clone_rom);
    retro_deinit();
    g_pressed_mask_enabled = false;
    g_pressed_mask = 0u;
    return 0;

state_input_fail:
    if (rom != NULL)
        free(rom);
    free(after);
    free(candidate);
    free(state);
    free(clone_rom);
    if (started)
        retro_deinit();
    g_pressed_mask_enabled = false;
    g_pressed_mask = 0u;
    g_pressed = -1;
    return 1;
}

#undef STATE_INPUT_CHECK

static int state_stop_capture_has_silence_schedule(const struct state_output_capture *capture,
                                                   size_t expected_frames, uint32_t carry,
                                                   int64_t debt)
{
    if (capture == NULL || capture->overflow || capture->frame_count != expected_frames)
        return 0;
    /* The restored stopped frame spends the whole budget, including the instruction slack. */
    uint64_t frame_ticks = (uint64_t)((int64_t)FRAME_HALF_DOTS + debt + LONGEST_STEP_TICKS);
    for (size_t frame = 0; frame < expected_frames; ++frame) {
        const uint64_t total = (uint64_t)carry + frame_ticks * 48000u;
        const uint64_t expected_samples = total / UINT64_C(8388608);
        carry = (uint32_t)(total % UINT64_C(8388608));
        frame_ticks = FRAME_HALF_DOTS;
        if (capture->video_calls[frame] != 1u || expected_samples == 0u ||
            capture->audio_frames[frame] != expected_samples ||
            expected_samples > STATE_REPLAY_AUDIO_LIMIT)
            return 0;
        for (size_t sample = 0; sample < expected_samples * 2u; ++sample)
            if (capture->pcm[frame][sample] != 0)
                return 0;
    }
    return 1;
}

static int state_stop_capture_is_quiet(const struct state_output_capture *capture,
                                       size_t expected_frames)
{
    if (capture == NULL || capture->overflow || capture->frame_count != expected_frames)
        return 0;
    for (size_t frame = 0; frame < expected_frames; ++frame) {
        if (capture->video_calls[frame] != 1u || capture->audio_frames[frame] == 0u ||
            capture->audio_frames[frame] > STATE_REPLAY_AUDIO_LIMIT)
            return 0;
        for (size_t sample = 0; sample < capture->audio_frames[frame] * 2u; ++sample)
            if (capture->pcm[frame][sample] != 0)
                return 0;
    }
    return 1;
}

static int state_stop_capture_has_active_audio(const struct state_output_capture *capture)
{
    if (capture == NULL || capture->overflow || capture->frame_count != 1u ||
        capture->video_calls[0] != 1u || capture->audio_frames[0] == 0u ||
        capture->audio_frames[0] > STATE_REPLAY_AUDIO_LIMIT)
        return 0;
    for (size_t sample = 0; sample < capture->audio_frames[0] * 2u; ++sample)
        if (capture->pcm[0][sample] != 0)
            return 1;
    return 0;
}

static int state_stop_pixels_are_blank(const uint32_t *pixels)
{
    if (pixels == NULL)
        return 0;
    for (size_t i = 0; i < WIDTH * HEIGHT; ++i)
        if (pixels[i] != 0u)
            return 0;
    return 1;
}

static int state_stop_pixels_have_content(const uint32_t *pixels)
{
    if (pixels == NULL)
        return 0;
    for (size_t i = 0; i < WIDTH * HEIGHT; ++i)
        if (pixels[i] != 0u)
            return 1;
    return 0;
}

static int state_stop_make_early_native_state(const uint8_t *rom, uint8_t *state, size_t state_size,
                                              int *frame_not_ready)
{
    if (rom == NULL || state == NULL || frame_not_ready == NULL ||
        state_size <= TEST_STATE_ENVELOPE_BYTES)
        return 0;
    gbb_instance *clone = NULL;
    const size_t native_size = state_size - TEST_STATE_ENVELOPE_BYTES;
    int ok = gbb_create(GBB_PROFILE_DMG_CPU_B, &clone) == GBB_OK && clone != NULL;
    if (ok)
        ok = gbb_load_rom(clone, rom, ROM_BYTES) == GBB_OK;
    if (ok) {
        uint8_t pixels[WIDTH * HEIGHT];
        memset(pixels, 0xA5, sizeof(pixels));
        gbb_frame_info info = {0};
        const gbb_error result = gbb_copy_frame(clone, pixels, sizeof(pixels), WIDTH, &info);
        *frame_not_ready = result == GBB_FRAME_NOT_READY && pixels[0] == 0xA5u;
        ok = *frame_not_ready;
    }
    if (ok)
        ok = gbb_save_state(clone, state + TEST_STATE_ENVELOPE_BYTES, native_size) == GBB_OK;
    gbb_destroy(clone);
    return ok;
}

#define STATE_STOP_CHECK(condition, marker) do { if (!(condition)) { \
    printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, marker); goto state_stop_timing_fail; \
} } while (0)

static int state_stop_timing(void)
{
    static const uint8_t stop_guest[] = {
        0x3E, 0x0A, 0xEA, 0x00, 0x00,             /* Enable MBC1 RAM. */
        0x3E, 0x80, 0xEA, 0x26, 0xFF,             /* Power on the APU. */
        0x3E, 0x77, 0xEA, 0x24, 0xFF,             /* Full stereo volume. */
        0x3E, 0x11, 0xEA, 0x25, 0xFF,             /* Route pulse one to both sides. */
        0x3E, 0xF0, 0xEA, 0x12, 0xFF,             /* Enable the pulse DAC. */
        0x3E, 0x80, 0xEA, 0x11, 0xFF,             /* Pulse duty and length. */
        0x3E, 0xF0, 0xEA, 0x13, 0xFF,
        0x3E, 0x87, 0xEA, 0x14, 0xFF,             /* Trigger pulse one. */
        0x3E, 0xE4, 0xE0, 0x47,                   /* Distinct background palette. */
        0x3E, 0x30, 0xE0, 0x00,                   /* Leave both P1 groups unselected. */
        0x10, 0x00,                               /* STOP must wait for the adapter edge. */
        0x3E, 0x42, 0xEA, 0x00, 0xA0,             /* Wake proof in battery RAM. */
        0x18, 0xFE                                /* Keep the pulse running. */
    };
    static const int quiet_buttons[] = {-1, -1, -1};
    static const int one_button[] = {-1};
    const unsigned held_a = 1u << RETRO_DEVICE_ID_JOYPAD_A;
    const unsigned held_b = 1u << RETRO_DEVICE_ID_JOYPAD_B;
    uint8_t *rom = make_rom(0x03, 0x02);
    uint8_t *clone_rom = NULL;
    uint8_t *state = NULL;
    uint8_t *stopped_state = NULL;
    uint8_t *candidate = NULL;
    uint8_t *after = NULL;
    uint8_t *lockup_rom = NULL;
    uint8_t *lockup_clone = NULL;
    uint8_t *lockup_state = NULL;
    size_t state_size = 0u;
    int started = 0;
    if (rom == NULL)
        return 1;
    memcpy(rom + 0x150u, stop_guest, sizeof(stop_guest));
    fix_checksum(rom);
    clone_rom = malloc(ROM_BYTES);
    if (clone_rom == NULL)
        goto state_stop_timing_fail;
    memcpy(clone_rom, rom, ROM_BYTES);
    g_pressed = -1;
    g_pressed_mask_enabled = true;
    g_pressed_mask = held_a;
    g_inject_invalid_state_once = false;
    if (start(rom) != 0) {
        rom = NULL;
        retro_deinit();
        goto state_stop_timing_fail;
    }
    rom = NULL;
    started = 1;
    retro_set_controller_port_device(0u, RETRO_DEVICE_JOYPAD);
    retro_run();
    const uint8_t *save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_STOP_CHECK(save != NULL && save[0] == 0xFFu,
                     "state_stop_timing_guest_stops_before_wake_marker");
    state_size = retro_serialize_size();
    state = malloc(state_size);
    stopped_state = malloc(state_size);
    candidate = malloc(state_size);
    after = malloc(state_size);
    STATE_STOP_CHECK(state_size > TEST_STATE_ENVELOPE_BYTES + TEST_NATIVE_HEADER_BYTES &&
                     state != NULL && stopped_state != NULL && candidate != NULL && after != NULL,
                     "state_stop_timing_state_buffers_available");
    STATE_STOP_CHECK(retro_serialize(state, state_size), "state_stop_timing_stop_state_serializes");
    memcpy(stopped_state, state, state_size);
    /* Start the stopped baseline at zero debt so the replay schedule does not depend on the
     * signed read; the debt cases below plant their own values. */
    state_test_store_u32_le(stopped_state + 8u, 0u);
    state_test_repair_wrapper_crc(stopped_state);
    memcpy(state, stopped_state, state_size);
    const uint32_t natural_carry = state_test_read_u32_le(state + 12u);
    const int64_t natural_debt = state_test_read_i32_le(state + 8u);
    STATE_STOP_CHECK((state[5] & 1u) != 0u && natural_carry != 0u &&
                     natural_carry < UINT32_C(8388608) &&
                     natural_debt >= -48 && natural_debt <= 48,
                     "state_stop_timing_stored_stop_carry_is_nonzero_and_bounded");

    STATE_STOP_CHECK(retro_unserialize(state, state_size),
                     "state_stop_timing_natural_stop_baseline_restore");
    capture_state_sequence(&state_output_captures[0], quiet_buttons,
                           sizeof(quiet_buttons) / sizeof(quiet_buttons[0]));
    STATE_STOP_CHECK(state_stop_capture_has_silence_schedule(&state_output_captures[0],
                      sizeof(quiet_buttons) / sizeof(quiet_buttons[0]), natural_carry, natural_debt),
                     "state_stop_timing_natural_stop_schedule_is_exact_silence");
    STATE_STOP_CHECK(retro_unserialize(state, state_size), "state_stop_timing_natural_stop_restore");
    capture_state_sequence(&state_output_captures[1], quiet_buttons,
                           sizeof(quiet_buttons) / sizeof(quiet_buttons[0]));
    save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_STOP_CHECK(state_stop_capture_has_silence_schedule(&state_output_captures[1],
                     sizeof(quiet_buttons) / sizeof(quiet_buttons[0]), natural_carry, natural_debt),
                     "state_stop_timing_natural_stop_replay_schedule_matches");
    STATE_STOP_CHECK(save != NULL && save[0] == 0xFFu &&
                     state_stop_capture_is_quiet(&state_output_captures[1],
                     sizeof(quiet_buttons) / sizeof(quiet_buttons[0])),
                     "state_stop_timing_unchanged_held_button_stays_stopped");
    STATE_STOP_CHECK(state_replay_output_matches(), "state_stop_timing_natural_stop_replay_matches");

    /* The new edge is present on the first poll after this load; STOP history must still be armed. */
    STATE_STOP_CHECK(retro_unserialize(state, state_size), "state_stop_timing_first_edge_restore");
    g_pressed_mask = held_b;
    const uint64_t first_edge_audio_before = seen.audio_frames;
    const uint64_t first_edge_loud_before = seen.audio_loud;
    retro_run();
    save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_STOP_CHECK(save != NULL && save[0] == 0x42u &&
                     seen.audio_frames > first_edge_audio_before && seen.audio_loud > first_edge_loud_before,
                     "state_stop_timing_first_restored_edge_wakes");

    /* A valid near-limit remainder forces a one-sample distinction from zero carry in one frame. */
    g_pressed_mask = held_a;
    memcpy(candidate, state, state_size);
    state_test_store_u32_le(candidate + 12u, UINT32_C(8388607));
    state_test_repair_wrapper_crc(candidate);
    STATE_STOP_CHECK(retro_unserialize(candidate, state_size), "state_stop_timing_bounded_carry_restore");
    capture_state_sequence(&state_output_captures[0], one_button, 1u);
    const uint64_t expected_high_carry_samples =
        (UINT64_C(8388607) + (uint64_t)FRAME_HALF_DOTS * 48000u) / UINT64_C(8388608);
    STATE_STOP_CHECK(state_stop_capture_has_silence_schedule(&state_output_captures[0], 1u,
                      UINT32_C(8388607), 0u) &&
                      state_output_captures[0].audio_frames[0] == expected_high_carry_samples,
                     "state_stop_timing_controlled_carry_sample_schedule");
    STATE_STOP_CHECK(retro_unserialize(candidate, state_size), "state_stop_timing_bounded_carry_replay_restore");
    capture_state_sequence(&state_output_captures[1], one_button, 1u);
    STATE_STOP_CHECK(state_replay_output_matches(), "state_stop_timing_bounded_carry_replay_matches");

    /* Release is not a wake edge; a later, distinct B press is. */
    STATE_STOP_CHECK(retro_unserialize(state, state_size), "state_stop_timing_wake_baseline_restore");
    g_pressed_mask = 0u;
    const uint64_t quiet_loud_before = seen.audio_loud;
    const uint64_t quiet_frames_before = seen.audio_frames;
    retro_run();
    save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_STOP_CHECK(save != NULL && save[0] == 0xFFu && seen.audio_loud == quiet_loud_before &&
                     seen.audio_frames > quiet_frames_before,
                     "state_stop_timing_release_does_not_wake");
    g_pressed_mask = held_b;
    const uint64_t wake_audio_before = seen.audio_frames;
    const uint64_t wake_loud_before = seen.audio_loud;
    retro_run();
    save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_STOP_CHECK(save != NULL && save[0] == 0x42u && seen.audio_frames > wake_audio_before &&
                     seen.audio_loud > wake_loud_before,
                     "state_stop_timing_distinct_edge_wakes_and_resumes_output");

    /* Compare restored debts of +48, 0 and -48 on the same stopped native state. With no wake
     * button the guest spends the whole budget, so a signed debt shifts the consumed time by
     * exactly its value. */
    g_pressed_mask = 0u;
    STATE_STOP_CHECK(retro_serialize(state, state_size), "state_stop_timing_running_state_serializes");
    memcpy(candidate, stopped_state, state_size);
    state_test_store_u32_le(candidate + 8u, 48u);
    state_test_repair_wrapper_crc(candidate);
    gbb_input_clock before_clock = {.struct_size = sizeof(before_clock)};
    gbb_input_clock after_clock = {.struct_size = sizeof(after_clock)};
    STATE_STOP_CHECK(state_input_native_clock(clone_rom, candidate, state_size, &before_clock),
                     "state_stop_timing_debt_clock_before_available");
    STATE_STOP_CHECK(retro_unserialize(candidate, state_size), "state_stop_timing_debt_restore");
    retro_run();
    STATE_STOP_CHECK(retro_serialize(after, state_size) &&
                     state_input_native_clock(clone_rom, after, state_size, &after_clock),
                     "state_stop_timing_debt_clock_after_available");
    const uint64_t plus48_delta = after_clock.now_half_dots - before_clock.now_half_dots;

    memcpy(candidate, stopped_state, state_size);
    state_test_store_u32_le(candidate + 8u, 0u);
    state_test_repair_wrapper_crc(candidate);
    STATE_STOP_CHECK(state_input_native_clock(clone_rom, candidate, state_size, &before_clock),
                     "state_stop_timing_zero_debt_clock_before_available");
    STATE_STOP_CHECK(retro_unserialize(candidate, state_size), "state_stop_timing_zero_debt_restore");
    retro_run();
    STATE_STOP_CHECK(retro_serialize(after, state_size) &&
                     state_input_native_clock(clone_rom, after, state_size, &after_clock),
                     "state_stop_timing_zero_debt_clock_after_available");
    const uint64_t zero_debt_delta = after_clock.now_half_dots - before_clock.now_half_dots;

    memcpy(candidate, stopped_state, state_size);
    state_test_store_u32_le(candidate + 8u, (uint32_t)INT32_C(-48));
    state_test_repair_wrapper_crc(candidate);
    STATE_STOP_CHECK(state_input_native_clock(clone_rom, candidate, state_size, &before_clock),
                     "state_stop_timing_minus48_debt_clock_before_available");
    STATE_STOP_CHECK(retro_unserialize(candidate, state_size), "state_stop_timing_minus48_debt_restore");
    retro_run();
    STATE_STOP_CHECK(retro_serialize(after, state_size) &&
                     state_input_native_clock(clone_rom, after, state_size, &after_clock),
                     "state_stop_timing_minus48_debt_clock_after_available");
    const uint64_t minus48_delta = after_clock.now_half_dots - before_clock.now_half_dots;
    STATE_STOP_CHECK(plus48_delta > zero_debt_delta && zero_debt_delta > minus48_delta,
                     "state_stop_timing_frame_debt_applied");
    g_pressed_mask = held_b;

    /* Capture a real active frame, inject one fatal core result, refuse a malformed restore, then
     * prove a valid restore resumes the exact callback output. */
    STATE_STOP_CHECK(retro_serialize(state, state_size), "state_stop_timing_active_fatal_state_serializes");
    capture_state_sequence(&state_output_captures[0], one_button, 1u);
    STATE_STOP_CHECK(state_stop_capture_has_active_audio(&state_output_captures[0]),
                     "state_stop_timing_fatal_reference_has_active_output");
    STATE_STOP_CHECK(retro_unserialize(state, state_size), "state_stop_timing_fatal_baseline_restore");
    uint64_t fatal_audio_before = seen.audio_frames;
    unsigned fatal_video_before = seen.video_calls;
    g_inject_invalid_state_once = true;
    retro_run();
    STATE_STOP_CHECK(!g_inject_invalid_state_once && seen.audio_frames == fatal_audio_before &&
                     seen.video_calls == fatal_video_before + 1u &&
                     strstr(seen.message, "invalid machine state") != NULL,
                     "state_stop_timing_invalid_run_latches_fatal");
    memcpy(candidate, state, state_size);
    candidate[7] = 1u;
    STATE_STOP_CHECK(!retro_unserialize(candidate, state_size),
                     "state_stop_timing_malformed_restore_refused_after_fatal");
    fatal_audio_before = seen.audio_frames;
    const unsigned refusal_messages = seen.messages;
    retro_run();
    STATE_STOP_CHECK(seen.audio_frames == fatal_audio_before && seen.messages == refusal_messages,
                     "state_stop_timing_failed_restore_preserves_fatal_latch");
    STATE_STOP_CHECK(retro_unserialize(state, state_size), "state_stop_timing_valid_restore_clears_fatal");
    capture_state_sequence(&state_output_captures[1], one_button, 1u);
    STATE_STOP_CHECK(state_stop_capture_has_active_audio(&state_output_captures[1]) &&
                     state_replay_output_matches(),
                     "state_stop_timing_valid_fatal_restore_resumes_output");

    /* Loading a valid pre-frame native image must clear stale adapter pixels before video is sent. */
    STATE_STOP_CHECK(state_stop_pixels_have_content(seen.pixels),
                     "state_stop_timing_active_video_precedes_early_restore");
    memcpy(candidate, state, state_size);
    int frame_not_ready = 0;
    STATE_STOP_CHECK(state_stop_make_early_native_state(clone_rom, candidate, state_size,
                     &frame_not_ready) && frame_not_ready,
                     "state_stop_timing_early_native_state_has_no_completed_frame");
    STATE_STOP_CHECK(retro_unserialize(candidate, state_size), "state_stop_timing_early_restore_succeeds");
    g_inject_invalid_state_once = true;
    const unsigned early_video_before = seen.video_calls;
    retro_run();
    STATE_STOP_CHECK(!g_inject_invalid_state_once && seen.video_calls == early_video_before + 1u &&
                     state_stop_pixels_are_blank(seen.pixels),
                     "state_stop_timing_early_restore_does_not_reuse_stale_video");

    free(state);
    free(stopped_state);
    free(candidate);
    free(after);
    state = NULL;
    stopped_state = NULL;
    candidate = NULL;
    after = NULL;
    retro_deinit();
    started = 0;
    g_pressed_mask_enabled = false;
    g_pressed_mask = 0u;
    g_pressed = -1;
    free(clone_rom);
    clone_rom = NULL;

    /* A lockup message already displayed before serialization must remain marked after fresh reload. */
    lockup_rom = make_rom(0x00, 0x00);
    STATE_STOP_CHECK(lockup_rom != NULL, "state_stop_timing_lockup_rom_allocated");
    lockup_rom[0x150u] = 0xD3u;
    fix_checksum(lockup_rom);
    lockup_clone = malloc(ROM_BYTES);
    STATE_STOP_CHECK(lockup_clone != NULL, "state_stop_timing_lockup_rom_copy_allocated");
    memcpy(lockup_clone, lockup_rom, ROM_BYTES);
    if (start(lockup_rom) != 0) {
        lockup_rom = NULL;
        free(lockup_clone);
        retro_deinit();
        goto state_stop_timing_fail;
    }
    lockup_rom = NULL;
    started = 1;
    retro_run();
    STATE_STOP_CHECK(seen.messages == 1u &&
                     strstr(seen.message, "illegal opcode $D3 at PC $0150") != NULL,
                     "state_stop_timing_lockup_notice_shown_once");
    state_size = retro_serialize_size();
    lockup_state = malloc(state_size);
    STATE_STOP_CHECK(lockup_state != NULL && retro_serialize(lockup_state, state_size) &&
                     (lockup_state[5] & 2u) != 0u,
                     "state_stop_timing_lockup_history_serialized");
    retro_deinit();
    started = 0;
    if (start(lockup_clone) != 0) {
        lockup_clone = NULL;
        retro_deinit();
        goto state_stop_timing_fail;
    }
    lockup_clone = NULL;
    started = 1;
    STATE_STOP_CHECK(retro_unserialize(lockup_state, state_size),
                     "state_stop_timing_lockup_history_restores");
    /* The frame-complete boundary no longer returns LOCKUP for an already-locked CPU, so the
     * restored history bit is observed directly: re-serializing must still carry it. */
    STATE_STOP_CHECK(retro_serialize(lockup_state, state_size) &&
                     (lockup_state[5] & 2u) != 0u,
                     "state_stop_timing_lockup_history_survives_restore");
    retro_run();
    STATE_STOP_CHECK(seen.messages == 0u && seen.video_calls == 1u && seen.audio_frames != 0u,
                     "state_stop_timing_lockup_restored_once");

    free(lockup_state);
    retro_deinit();
    g_inject_invalid_state_once = false;
    return 0;

state_stop_timing_fail:
    if (rom != NULL)
        free(rom);
    if (lockup_rom != NULL)
        free(lockup_rom);
    free(lockup_clone);
    free(lockup_state);
    free(state);
    free(stopped_state);
    free(candidate);
    free(after);
    free(clone_rom);
    if (started)
        retro_deinit();
    g_pressed_mask_enabled = false;
    g_pressed_mask = 0u;
    g_pressed = -1;
    g_inject_invalid_state_once = false;
    return 1;
}

#undef STATE_STOP_CHECK

#define STATE_LIVE_REFUSAL_CHECK(condition, marker) do { if (!(condition)) { \
    printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, marker); goto state_live_refusal_fail; \
} } while (0)

static int state_live_refusal_one(const uint8_t *baseline, size_t state_size,
                                  const uint8_t *candidate, const char *expected_message,
                                  unsigned message_version, const char *failure_marker)
{
    uint8_t *after = malloc(state_size);
    if (after == NULL)
        return 0;
    if (!retro_unserialize(baseline, state_size)) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, "state_live_refusal_baseline_restores");
        free(after);
        return 0;
    }

    const uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    const uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    const size_t ram_size = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
    const size_t rtc_size = retro_get_memory_size(RETRO_MEMORY_RTC);
    uint8_t exposed_before[TEST_LIVE_RAM_BYTES + TEST_LIVE_RTC_BYTES];
    if (ram == NULL || rtc == NULL || ram_size != TEST_LIVE_RAM_BYTES ||
        rtc_size != TEST_LIVE_RTC_BYTES) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, "state_live_refusal_exposed_regions_present");
        free(after);
        return 0;
    }
    memcpy(exposed_before, ram, ram_size);
    memcpy(exposed_before + ram_size, rtc, rtc_size);

    g_message_version = (int)message_version;
    const unsigned messages_before = seen.messages;
    const unsigned log_lines_before = seen.log_lines;
    const size_t log_offset = strlen(seen.log);
    const unsigned video_before = seen.video_calls;
    const uint64_t audio_before = seen.audio_frames;
    const unsigned input_poll_before = g_input_poll_calls;
    const unsigned imports_before = g_battery_import_calls;
    const unsigned copies_before = g_battery_copy_calls;
    const unsigned clock_before = g_fake_unix_time_calls;

    if (retro_unserialize(candidate, state_size)) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, failure_marker);
        free(after);
        return 0;
    }
    if (seen.messages != messages_before + 1u || seen.log_lines != log_lines_before + 1u ||
        seen.video_calls != video_before || seen.audio_frames != audio_before ||
        g_input_poll_calls != input_poll_before || g_battery_import_calls != imports_before ||
        g_battery_copy_calls != copies_before || g_fake_unix_time_calls != clock_before) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__,
               "state_live_refusal_no_import_publish_clock_or_core_callback");
        free(after);
        return 0;
    }
    if (strcmp(seen.message, expected_message) != 0 ||
        seen.message_extended != (message_version >= 1u) ||
        seen.message_time != (message_version >= 1u ? 10000u : 600u) ||
        strchr(seen.message, '/') != NULL || strchr(seen.message, '\\') != NULL ||
        strstr(seen.log + log_offset, expected_message) == NULL) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__,
               "state_live_refusal_fixed_reason_on_both_message_interfaces");
        free(after);
        return 0;
    }

    if (memcmp(ram, exposed_before, ram_size) != 0 ||
        memcmp(rtc, exposed_before + ram_size, rtc_size) != 0 ||
        !retro_serialize(after, state_size) || memcmp(after, baseline, state_size) != 0) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__,
               "state_live_refusal_canonical_and_exposed_bytes_unchanged");
        free(after);
        return 0;
    }

    static const int inputs[STATE_REPLAY_FRAMES] = {
        RETRO_DEVICE_ID_JOYPAD_RIGHT, -1, RETRO_DEVICE_ID_JOYPAD_A,
        -1, RETRO_DEVICE_ID_JOYPAD_START, -1,
    };
    capture_state_sequence(&state_output_captures[1], inputs, STATE_REPLAY_FRAMES);
    if (!state_capture_has_active_output(&state_output_captures[1]) || !state_replay_output_matches()) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__,
               "state_live_refusal_continued_guest_output_matches_untreated_trajectory");
        free(after);
        return 0;
    }

    free(after);
    return 1;
}

static int state_live_refusal(void)
{
    static const uint8_t guest[] = {
        0x3E, 0x0A, 0xEA, 0x00, 0x00,       /* enable MBC3 RAM and clock */
        0xAF, 0xEA, 0x00, 0x40,             /* select cartridge RAM bank 0 */
        0x3E, 0xA6, 0xEA, 0x00, 0xA0,       /* persist a distinctive guest marker */
        0x3E, 0x08, 0xEA, 0x00, 0x40,       /* select RTC seconds */
        0x3E, 0x11, 0xEA, 0x00, 0xA0,       /* persist a valid timer value */
        0xAF, 0xEA, 0x00, 0x40,             /* return to RAM bank 0 */
        0x3E, 0x80, 0xEA, 0x26, 0xFF,       /* NR52: power on */
        0x3E, 0x77, 0xEA, 0x24, 0xFF,       /* NR50: full left/right level */
        0x3E, 0x11, 0xEA, 0x25, 0xFF,       /* NR51: route pulse one to both */
        0x3E, 0xF0, 0xEA, 0x12, 0xFF,       /* NR12: pulse DAC/envelope */
        0x3E, 0x80, 0xEA, 0x11, 0xFF,       /* NR11: duty and length */
        0x3E, 0xF0, 0xEA, 0x13, 0xFF,
        0x3E, 0x87, 0xEA, 0x14, 0xFF,       /* NR14: trigger and frequency */
        0xAF, 0xE0, 0x47,                   /* initial BGP */
        0x01, 0x00, 0x20,                   /* countdown crosses a visible frame boundary */
        0x0B, 0x78, 0xB1, 0x20, 0xFB,       /* DEC BC; LD A,B; OR C; JR NZ,-5 */
        0x21, 0x00, 0xA0, 0x7E, 0xE0, 0x47, /* battery RAM changes the display palette */
        0x18, 0xFE,
    };
    static const char release_message[] =
        "This save state belongs to another GabbaBoy release and was not loaded "
        "[use an in-game save across updates]";
    static const char game_message[] =
        "This save state belongs to another game or mode and was not loaded [cartridge mismatch]";
    static const char malformed_message[] =
        "This save state is malformed and was not loaded [invalid state data]";
    static const int baseline_inputs[STATE_REPLAY_FRAMES] = {
        RETRO_DEVICE_ID_JOYPAD_RIGHT, -1, RETRO_DEVICE_ID_JOYPAD_A,
        -1, RETRO_DEVICE_ID_JOYPAD_START, -1,
    };
    uint8_t *rom = NULL;
    uint8_t *foreign_rom = NULL;
    uint8_t *baseline = NULL;
    uint8_t *candidate = NULL;
    uint8_t *foreign_native = NULL;

    memset(&g_frontend_store, 0, sizeof(g_frontend_store));
    g_fake_unix_time = INT64_C(2000000000);
    g_fake_unix_time_available = true;
    g_fake_unix_time_calls = 0u;
    g_battery_import_calls = 0u;
    g_battery_copy_calls = 0u;
    g_input_poll_calls = 0u;

    rom = make_rom(0x10, 0x02); /* timer + battery RAM guest */
    STATE_LIVE_REFUSAL_CHECK(rom != NULL, "state_live_refusal_timer_guest_allocates");
    memcpy(rom + 0x150u, guest, sizeof(guest));
    const int started = start(rom);
    rom = NULL;
    STATE_LIVE_REFUSAL_CHECK(started == 0, "state_live_refusal_timer_guest_starts");
    for (unsigned frame = 0; frame < 2u; ++frame)
        retro_run();

    const size_t state_size = retro_serialize_size();
    STATE_LIVE_REFUSAL_CHECK(state_size > TEST_STATE_ENVELOPE_BYTES + TEST_NATIVE_HEADER_BYTES,
                             "state_live_refusal_snapshot_size_available");
    const size_t native_size = state_size - TEST_STATE_ENVELOPE_BYTES;
    baseline = malloc(state_size);
    candidate = malloc(state_size);
    foreign_native = malloc(native_size);
    STATE_LIVE_REFUSAL_CHECK(baseline != NULL && candidate != NULL && foreign_native != NULL,
                             "state_live_refusal_snapshot_buffers_allocate");
    STATE_LIVE_REFUSAL_CHECK(retro_serialize(baseline, state_size),
                             "state_live_refusal_canonical_snapshot_saves");
    STATE_LIVE_REFUSAL_CHECK(state_test_native_shape_and_crc(baseline + TEST_STATE_ENVELOPE_BYTES,
                                                              native_size),
                             "state_live_refusal_source_native_image_is_valid");

    const uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    const uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_LIVE_REFUSAL_CHECK(ram != NULL && retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == TEST_LIVE_RAM_BYTES &&
                             rtc != NULL && retro_get_memory_size(RETRO_MEMORY_RTC) == TEST_LIVE_RTC_BYTES,
                             "state_live_refusal_timer_regions_are_exposed");
    STATE_LIVE_REFUSAL_CHECK(ram[0] == 0xA6u && memcmp(rtc, "GBRT", 4u) == 0,
                             "state_live_refusal_guest_changed_ram_and_clock");
    capture_state_sequence(&state_output_captures[0], baseline_inputs, STATE_REPLAY_FRAMES);
    STATE_LIVE_REFUSAL_CHECK(state_capture_has_active_output(&state_output_captures[0]),
                             "state_live_refusal_untreated_trajectory_is_observable");

    foreign_rom = make_rom(0x10, 0x02);
    STATE_LIVE_REFUSAL_CHECK(foreign_rom != NULL, "state_live_refusal_foreign_rom_allocates");
    foreign_rom[0x200u] = 0xA5u; /* same mapper and size, different complete-ROM digest */
    fix_checksum(foreign_rom);
    STATE_LIVE_REFUSAL_CHECK(state_test_make_foreign_native(foreign_rom, foreign_native, native_size),
                             "state_live_refusal_foreign_native_image_is_valid_for_its_rom");
    STATE_LIVE_REFUSAL_CHECK(memcmp((baseline + TEST_STATE_ENVELOPE_BYTES) + 20u,
                                   foreign_native + 20u, 32u) != 0,
                             "state_live_refusal_foreign_complete_rom_identity_differs");

    /* Native release triplet changes stay checksum-correct and structurally well formed. */
    memcpy(candidate, baseline, state_size);
    uint8_t *native = candidate + TEST_STATE_ENVELOPE_BYTES;
    native[10u] ^= 1u; /* change the native release minor component */
    state_test_repair_native_crc(native, native_size);
    STATE_LIVE_REFUSAL_CHECK(state_test_native_shape_and_crc(native, native_size),
                             "state_live_refusal_release_mismatch_checksum_repaired");
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, release_message, 1u,
                                                    "state_live_refusal_release_reason"),
                             "state_live_refusal_release_refused_transactionally");
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, release_message, 0u,
                                                    "state_live_refusal_release_reason"),
                             "state_live_refusal_release_fallback_message");

    /* A native save with a different complete ROM hash is accepted by that image and refused here. */
    memcpy(candidate, baseline, TEST_STATE_ENVELOPE_BYTES);
    memcpy(candidate + TEST_STATE_ENVELOPE_BYTES, foreign_native, native_size);
    STATE_LIVE_REFUSAL_CHECK(state_test_native_shape_and_crc(candidate + TEST_STATE_ENVELOPE_BYTES, native_size),
                             "state_live_refusal_foreign_payload_remains_valid");
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, game_message, 1u,
                                                    "state_live_refusal_game_reason"),
                             "state_live_refusal_foreign_game_refused_transactionally");
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, game_message, 0u,
                                                    "state_live_refusal_game_reason"),
                             "state_live_refusal_game_fallback_message");

    /* Native body corruption keeps the wrapper valid but leaves the independent native checksum stale. */
    memcpy(candidate, baseline, state_size);
    candidate[TEST_STATE_ENVELOPE_BYTES + TEST_NATIVE_HEADER_BYTES] ^= 1u;
    STATE_LIVE_REFUSAL_CHECK(!state_test_native_shape_and_crc(candidate + TEST_STATE_ENVELOPE_BYTES, native_size),
                             "state_live_refusal_native_corruption_has_bad_native_crc");
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, malformed_message, 1u,
                                                    "state_live_refusal_native_corruption_reason"),
                             "state_live_refusal_native_corruption_refused");

    /* cart.ram_enabled is the fourth one-byte MBC3 register after its 8 KiB RAM body. */
    memcpy(candidate, baseline, state_size);
    native = candidate + TEST_STATE_ENVELOPE_BYTES;
    native[TEST_NATIVE_MBC3_RAM_ENABLED_OFFSET] = 2u;
    state_test_repair_native_crc(native, native_size);
    STATE_LIVE_REFUSAL_CHECK(state_test_native_shape_and_crc(native, native_size),
                             "state_live_refusal_semantic_native_crc_repaired");
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, malformed_message, 0u,
                                                    "state_live_refusal_semantic_native_reason"),
                             "state_live_refusal_semantic_native_refused");

    /* Every wrapper semantic negative repairs its independent CRC; the checksum case alone corrupts it. */
    memcpy(candidate, baseline, state_size);
    candidate[0] ^= 1u;
    state_test_repair_wrapper_crc(candidate);
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, malformed_message, 1u,
                                                    "state_live_refusal_wrapper_magic_reason"),
                             "state_live_refusal_wrapper_magic_refused");

    memcpy(candidate, baseline, state_size);
    candidate[4] = 3u;
    state_test_repair_wrapper_crc(candidate);
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, malformed_message, 0u,
                                                    "state_live_refusal_wrapper_version_reason"),
                             "state_live_refusal_wrapper_version_refused");

    memcpy(candidate, baseline, state_size);
    candidate[5] |= 0x80u;
    state_test_repair_wrapper_crc(candidate);
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, malformed_message, 1u,
                                                    "state_live_refusal_wrapper_flags_reason"),
                             "state_live_refusal_wrapper_flags_refused");

    memcpy(candidate, baseline, state_size);
    candidate[7] = 1u;
    state_test_repair_wrapper_crc(candidate);
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, malformed_message, 0u,
                                                    "state_live_refusal_wrapper_reserved_reason"),
                             "state_live_refusal_wrapper_reserved_refused");

    memcpy(candidate, baseline, state_size);
    state_test_store_u32_le(candidate + 8u, 49u);
    state_test_repair_wrapper_crc(candidate);
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, malformed_message, 1u,
                                                    "state_live_refusal_wrapper_debt_rejected"),
                             "state_live_refusal_wrapper_debt_refused");

    memcpy(candidate, baseline, state_size);
    state_test_store_u32_le(candidate + 8u, (uint32_t)INT32_C(-49));
    state_test_repair_wrapper_crc(candidate);
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, malformed_message, 0u,
                                                    "state_live_refusal_wrapper_negative_debt_reason"),
                             "state_live_refusal_wrapper_negative_debt_refused");

    memcpy(candidate, baseline, state_size);
    state_test_store_u32_le(candidate + 12u, 8388608u);
    state_test_repair_wrapper_crc(candidate);
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, malformed_message, 0u,
                                                    "state_live_refusal_wrapper_carry_reason"),
                             "state_live_refusal_wrapper_carry_refused");

    memcpy(candidate, baseline, state_size);
    candidate[16] ^= 0x80u;
    STATE_LIVE_REFUSAL_CHECK(state_live_refusal_one(baseline, state_size, candidate, malformed_message, 1u,
                                                    "state_live_refusal_wrapper_checksum_reason"),
                             "state_live_refusal_wrapper_checksum_refused");

    free(foreign_rom);
    free(foreign_native);
    free(candidate);
    free(baseline);
    retro_deinit();
    g_fake_unix_time_available = false;
    return 0;

state_live_refusal_fail:
    free(rom);
    free(foreign_rom);
    free(foreign_native);
    free(candidate);
    free(baseline);
    retro_deinit();
    g_fake_unix_time_available = false;
    return 1;
}

#undef STATE_LIVE_REFUSAL_CHECK

static const uint8_t state_startup_guest[] = {
    0x3E, 0x0A, 0xEA, 0x00, 0x00,       /* enable MBC3 RAM and clock */
    0xAF, 0xEA, 0x00, 0x40,             /* select cartridge RAM bank 0 */
    0xFA, 0x00, 0xA0, 0x4F,             /* read initial save byte into C */
    0x79, 0xEA, 0x02, 0xA0,             /* record observed RAM in byte 2 */
    0xAF, 0xEA, 0x00, 0x60,             /* begin RTC latch */
    0x3E, 0x01, 0xEA, 0x00, 0x60,       /* complete RTC latch */
    0x3E, 0x08, 0xEA, 0x00, 0x40,       /* select RTC seconds */
    0xFA, 0x00, 0xA0, 0x57,             /* read seconds into D */
    0xAF, 0xEA, 0x00, 0x40,             /* return to RAM bank 0 */
    0x7A, 0xEA, 0x03, 0xA0,             /* record observed seconds in byte 3 */
    0x18, 0xFE,                          /* loop */
};

static int state_startup_start(uint8_t ram_marker, uint8_t rtc_seconds)
{
    static const int64_t saved_at = INT64_C(2000000000);
    uint8_t *rom = NULL;
    memset(&g_frontend_store, 0, sizeof(g_frontend_store));
    for (size_t i = 0; i < TEST_LIVE_RAM_BYTES; ++i)
        g_frontend_store.ram[i] = (uint8_t)(i * 17u + ram_marker);
    g_frontend_store.ram[0] = ram_marker;
    g_frontend_store.ram[2] = (uint8_t)(ram_marker ^ 0xFFu);
    g_frontend_store.ram[3] = (uint8_t)(rtc_seconds ^ 0xFFu);
    g_frontend_store.ram_size = TEST_LIVE_RAM_BYTES;

    memcpy(g_frontend_store.rtc, "GBRT", 4u);
    g_frontend_store.rtc[4] = 1u;
    g_frontend_store.rtc[9] = rtc_seconds;
    g_frontend_store.rtc[14] = rtc_seconds;
    g_frontend_store.rtc[19] = 0u;
    write_i64_le(g_frontend_store.rtc + GBB_RTC_BLOCK_SIZE, saved_at);
    g_frontend_store.rtc_size = TEST_LIVE_RTC_BYTES;
    g_frontend_store.rtc_present = true;

    g_fake_unix_time = saved_at;
    g_fake_unix_time_available = true;
    g_fake_unix_time_calls = 0u;
    g_battery_import_calls = 0u;
    g_battery_import_fail_call = 0u;
    g_battery_import_failures = 0u;
    g_battery_copy_calls = 0u;
    g_battery_copy_fail_call = 0u;
    g_battery_copy_failures = 0u;
    g_battery_copy_fail_no_write = false;
    g_input_poll_calls = 0u;
    g_pressed = -1;

    rom = make_rom(0x10, 0x02);
    if (rom == NULL)
        return 0;
    memcpy(rom + 0x150u, state_startup_guest, sizeof(state_startup_guest));
    if (start(rom) != 0)
        return 0; /* start owns the ROM on both outcomes */
    frontend_load_store();
    return 1;
}

#define STATE_STARTUP_CHECK(condition, marker) do { if (!(condition)) { \
    printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, marker); goto state_startup_fail; \
} } while (0)

static int state_startup_refusal(const uint8_t *candidate, size_t state_size,
                                 const uint8_t *no_state, uint8_t ram_marker, uint8_t rtc_seconds,
                                 const char *expected_message, unsigned message_version,
                                 const char *failure_marker)
{
    uint8_t *after = malloc(state_size);
    if (after == NULL)
        return 0;
    if (!state_startup_start(ram_marker, rtc_seconds)) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, "state_startup_fresh_refusal_game_starts");
        free(after);
        retro_deinit();
        return 0;
    }

    uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    uint8_t ram_before[TEST_LIVE_RAM_BYTES];
    uint8_t rtc_before[TEST_LIVE_RTC_BYTES];
    if (ram == NULL || rtc == NULL || retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) != sizeof(ram_before) ||
        retro_get_memory_size(RETRO_MEMORY_RTC) != sizeof(rtc_before)) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, "state_startup_frontend_regions_present");
        free(after);
        retro_deinit();
        return 0;
    }
    memcpy(ram_before, ram, sizeof(ram_before));
    memcpy(rtc_before, rtc, sizeof(rtc_before));
    if (ram[0] != ram_marker || rtc[9] != rtc_seconds) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, "state_startup_frontend_bytes_loaded_before_request");
        free(after);
        retro_deinit();
        return 0;
    }

    g_message_version = (int)message_version;
    const unsigned messages_before = seen.messages;
    const unsigned log_lines_before = seen.log_lines;
    const size_t log_offset = strlen(seen.log);
    const unsigned video_before = seen.video_calls;
    const uint64_t audio_before = seen.audio_frames;
    const unsigned input_before = g_input_poll_calls;
    const unsigned imports_before = g_battery_import_calls;
    const unsigned copies_before = g_battery_copy_calls;
    const unsigned clock_before = g_fake_unix_time_calls;

    if (retro_unserialize(candidate, state_size)) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, "state_startup_bad_image_refused");
        free(after);
        retro_deinit();
        return 0;
    }
    if (g_battery_import_calls != imports_before) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__,
               "state_startup_pending_import_untouched");
        free(after);
        retro_deinit();
        return 0;
    }
    if (g_battery_copy_calls != copies_before || g_fake_unix_time_calls != clock_before ||
        seen.video_calls != video_before || seen.audio_frames != audio_before ||
        g_input_poll_calls != input_before) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__,
               "state_startup_refusal_has_no_publish_time_or_core_callback");
        free(after);
        retro_deinit();
        return 0;
    }
    if (seen.messages != messages_before + 1u || seen.log_lines != log_lines_before + 1u ||
        strcmp(seen.message, expected_message) != 0 ||
        seen.message_extended != (message_version >= 1u) ||
        seen.message_time != (message_version >= 1u ? 10000u : 600u) ||
        strchr(seen.message, '/') != NULL || strchr(seen.message, '\\') != NULL ||
        strstr(seen.log + log_offset, expected_message) == NULL) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__,
               "state_startup_refusal_message_is_fixed_and_focused");
        free(after);
        retro_deinit();
        return 0;
    }
    if (memcmp(ram, ram_before, sizeof(ram_before)) != 0 ||
        memcmp(rtc, rtc_before, sizeof(rtc_before)) != 0) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__,
               "state_startup_refusal_preserves_srm_and_rtc_bytes");
        free(after);
        retro_deinit();
        return 0;
    }

    retro_run();
    if (ram[0] != ram_marker || ram[2] != ram_marker || ram[3] != rtc_seconds || rtc[9] != rtc_seconds) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__,
               "state_startup_deferred_import_is_guest_observed");
        free(after);
        retro_deinit();
        return 0;
    }
    if (g_battery_import_calls != imports_before + 2u || g_battery_copy_calls != copies_before + 1u ||
        g_fake_unix_time_calls != clock_before + 2u) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__,
               "state_startup_first_run_import_clock_and_publish_counts");
        free(after);
        retro_deinit();
        return 0;
    }
    if (!retro_serialize(after, state_size) || memcmp(after, no_state, state_size) != 0) {
        printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__,
               "state_startup_refusal_matches_deterministic_no_state_startup");
        free(after);
        retro_deinit();
        return 0;
    }

    free(after);
    retro_deinit();
    return 1;
}

static int state_startup(void)
{
    static const char release_message[] =
        "This save state belongs to another GabbaBoy release and was not loaded "
        "[use an in-game save across updates]";
    static const char game_message[] =
        "This save state belongs to another game or mode and was not loaded [cartridge mismatch]";
    static const char malformed_message[] =
        "This save state is malformed and was not loaded [invalid state data]";
    uint8_t *state = NULL;
    uint8_t *no_state = NULL;
    uint8_t *candidate = NULL;
    uint8_t *foreign_rom = NULL;
    uint8_t *foreign_native = NULL;
    uint8_t *backup = NULL;
    size_t state_size = 0u;
    size_t native_size = 0u;

    /* This early backup has imported ordinary .srm/.rtc input, but guest execution has not begun. */
    STATE_STARTUP_CHECK(state_startup_start(0x5Au, 17u), "state_startup_reference_game_starts");
    state_size = retro_serialize_size();
    STATE_STARTUP_CHECK(state_size > TEST_STATE_ENVELOPE_BYTES + TEST_NATIVE_HEADER_BYTES,
                        "state_startup_reference_state_size_available");
    native_size = state_size - TEST_STATE_ENVELOPE_BYTES;
    state = malloc(state_size);
    candidate = malloc(state_size);
    foreign_native = malloc(native_size);
    STATE_STARTUP_CHECK(state != NULL && candidate != NULL && foreign_native != NULL,
                        "state_startup_reference_buffers_allocate");
    STATE_STARTUP_CHECK(retro_serialize(state, state_size), "state_startup_early_state_serializes");
    STATE_STARTUP_CHECK(state_test_native_shape_and_crc(state + TEST_STATE_ENVELOPE_BYTES, native_size),
                        "state_startup_early_native_state_is_valid");
    STATE_STARTUP_CHECK(g_battery_import_calls == 2u && g_fake_unix_time_calls == 1u &&
                        g_input_poll_calls == 0u && seen.video_calls == 0u && seen.audio_frames == 0u,
                        "state_startup_early_serialize_settles_only_deferred_import");
    retro_deinit();

    /* A no-state run is the oracle for a rejected pre-frame request under the same host time. */
    STATE_STARTUP_CHECK(state_startup_start(0x74u, 29u), "state_startup_no_state_game_starts");
    retro_run();
    uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_STARTUP_CHECK(ram != NULL && ram[0] == 0x74u && ram[2] == 0x74u && ram[3] == 29u,
                        "state_startup_no_state_guest_reads_frontend_input");
    no_state = malloc(state_size);
    STATE_STARTUP_CHECK(no_state != NULL && retro_serialize(no_state, state_size),
                        "state_startup_no_state_oracle_serializes");
    STATE_STARTUP_CHECK(g_battery_import_calls == 2u && g_battery_copy_calls == 2u &&
                        g_fake_unix_time_calls == 2u,
                        "state_startup_no_state_import_clock_and_publish_counts");
    retro_deinit();

    foreign_rom = make_rom(0x10u, 0x02u);
    STATE_STARTUP_CHECK(foreign_rom != NULL, "state_startup_foreign_rom_allocates");
    memcpy(foreign_rom + 0x150u, state_startup_guest, sizeof(state_startup_guest));
    foreign_rom[0x200u] = 0xA5u;
    fix_checksum(foreign_rom);
    STATE_STARTUP_CHECK(state_test_make_foreign_native(foreign_rom, foreign_native, native_size),
                        "state_startup_foreign_native_state_is_valid_for_its_rom");

    /* A valid foreign release has the correct native size and independently repaired native CRC. */
    memcpy(candidate, state, state_size);
    candidate[TEST_STATE_ENVELOPE_BYTES + 10u] ^= 1u;
    state_test_repair_native_crc(candidate + TEST_STATE_ENVELOPE_BYTES, native_size);
    STATE_STARTUP_CHECK(state_test_native_shape_and_crc(candidate + TEST_STATE_ENVELOPE_BYTES, native_size),
                        "state_startup_release_negative_is_checksum_correct");
    STATE_STARTUP_CHECK(state_startup_refusal(candidate, state_size, no_state, 0x74u, 29u,
                                                release_message, 1u,
                                                "state_startup_release_refusal"),
                        "state_startup_release_refusal_preserves_startup_import");

    /* Same-size native corruption and a checksum-correct wrapper field negative are independent. */
    memcpy(candidate, state, state_size);
    candidate[TEST_STATE_ENVELOPE_BYTES + TEST_NATIVE_HEADER_BYTES] ^= 1u;
    STATE_STARTUP_CHECK(state_startup_refusal(candidate, state_size, no_state, 0x74u, 29u,
                                                malformed_message, 0u,
                                                "state_startup_native_corruption_refusal"),
                        "state_startup_native_corruption_preserves_startup_import");

    memcpy(candidate, state, state_size);
    candidate[7] = 1u;
    state_test_repair_wrapper_crc(candidate);
    STATE_STARTUP_CHECK(state_startup_refusal(candidate, state_size, no_state, 0x74u, 29u,
                                                malformed_message, 1u,
                                                "state_startup_wrapper_refusal"),
                        "state_startup_wrapper_refusal_preserves_startup_import");

    memcpy(candidate, state, TEST_STATE_ENVELOPE_BYTES);
    memcpy(candidate + TEST_STATE_ENVELOPE_BYTES, foreign_native, native_size);
    STATE_STARTUP_CHECK(state_startup_refusal(candidate, state_size, no_state, 0x74u, 29u,
                                                game_message, 0u,
                                                "state_startup_game_refusal"),
                        "state_startup_game_refusal_preserves_startup_import");

    /* Successful state before frame one cancels import and its guest RAM wins over frontend bytes. */
    STATE_STARTUP_CHECK(state_startup_start(0xC3u, 42u), "state_startup_valid_preframe_game_starts");
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_STARTUP_CHECK(ram != NULL && rtc != NULL && ram[0] == 0xC3u && rtc[9] == 42u,
                        "state_startup_valid_preframe_frontend_bytes_loaded");
    const unsigned preframe_imports = g_battery_import_calls;
    const unsigned preframe_copies = g_battery_copy_calls;
    const unsigned preframe_clock = g_fake_unix_time_calls;
    const unsigned preframe_video = seen.video_calls;
    const uint64_t preframe_audio = seen.audio_frames;
    const unsigned preframe_input = g_input_poll_calls;
    uint8_t preframe_ram[TEST_LIVE_RAM_BYTES];
    uint8_t preframe_rtc[TEST_LIVE_RTC_BYTES];
    memcpy(preframe_ram, ram, sizeof(preframe_ram));
    memcpy(preframe_rtc, rtc, sizeof(preframe_rtc));
    g_battery_copy_fail_call = preframe_copies + 1u;
    g_battery_copy_fail_no_write = true;
    STATE_STARTUP_CHECK(retro_unserialize(state, state_size), "state_startup_valid_preframe_state_loads");
    g_battery_copy_fail_no_write = false;
    STATE_STARTUP_CHECK(g_battery_import_calls == preframe_imports &&
                        g_battery_copy_calls == preframe_copies + 1u &&
                        g_battery_copy_failures == 1u &&
                        g_fake_unix_time_calls == preframe_clock &&
                        seen.video_calls == preframe_video &&
                        seen.audio_frames == preframe_audio && g_input_poll_calls == preframe_input &&
                        memcmp(ram, preframe_ram, sizeof(preframe_ram)) == 0 &&
                        memcmp(rtc, preframe_rtc, sizeof(preframe_rtc)) == 0,
                        "state_startup_valid_preframe_failed_publish_keeps_buffers_and_cancels_import");
    const unsigned preframe_run_video = seen.video_calls;
    const unsigned preframe_run_input = g_input_poll_calls;
    retro_run();
    STATE_STARTUP_CHECK(ram[0] == 0x5Au && ram[2] == 0x5Au && ram[3] == 17u && rtc[9] == 17u,
                        "state_startup_state_ram_wins");
    STATE_STARTUP_CHECK(seen.video_calls == preframe_run_video + 1u &&
                        g_input_poll_calls == preframe_run_input + 1u,
                        "state_startup_first_video_callback_remains_in_retro_run");
    STATE_STARTUP_CHECK(g_battery_import_calls == preframe_imports &&
                        g_battery_copy_calls == preframe_copies + 2u &&
                        g_fake_unix_time_calls == preframe_clock + 1u,
                        "state_startup_valid_preframe_side_effect_counts");
    retro_deinit();

    /* A load after one ordinary iteration restores the saved startup RAM without another import. */
    STATE_STARTUP_CHECK(state_startup_start(0xD7u, 23u), "state_startup_postiteration_game_starts");
    retro_run();
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    STATE_STARTUP_CHECK(ram != NULL && ram[2] == 0xD7u && ram[3] == 23u &&
                        g_battery_import_calls == 2u,
                        "state_startup_postiteration_initial_import_is_observed");
    const unsigned postiteration_imports = g_battery_import_calls;
    const unsigned postiteration_copies = g_battery_copy_calls;
    const unsigned postiteration_clock = g_fake_unix_time_calls;
    const unsigned postiteration_video = seen.video_calls;
    const uint64_t postiteration_audio = seen.audio_frames;
    const unsigned postiteration_input = g_input_poll_calls;
    STATE_STARTUP_CHECK(retro_unserialize(state, state_size), "state_startup_postiteration_state_loads");
    STATE_STARTUP_CHECK(g_battery_import_calls == postiteration_imports &&
                        g_battery_copy_calls == postiteration_copies + 1u &&
                        g_fake_unix_time_calls == postiteration_clock + 1u &&
                        seen.video_calls == postiteration_video &&
                        seen.audio_frames == postiteration_audio &&
                        g_input_poll_calls == postiteration_input,
                        "state_startup_postiteration_load_preserves_callback_timing");
    retro_run();
    STATE_STARTUP_CHECK(ram[0] == 0x5Au && ram[2] == 0x5Au && ram[3] == 17u &&
                        g_battery_import_calls == postiteration_imports,
                        "state_startup_postiteration_state_ram_wins_without_reimport");
    STATE_STARTUP_CHECK(seen.video_calls == postiteration_video + 1u &&
                        g_input_poll_calls == postiteration_input + 1u,
                        "state_startup_postiteration_video_callback_remains_in_retro_run");
    retro_deinit();

    /* The explicit early backup must capture admitted .srm/.rtc bytes, not the fresh core defaults. */
    STATE_STARTUP_CHECK(state_startup_start(0xB1u, 31u), "state_startup_early_backup_source_starts");
    backup = malloc(state_size);
    STATE_STARTUP_CHECK(backup != NULL && retro_serialize(backup, state_size),
                        "state_startup_early_backup_serializes");
    STATE_STARTUP_CHECK(g_battery_import_calls == 2u && g_input_poll_calls == 0u &&
                        seen.video_calls == 0u && seen.audio_frames == 0u,
                        "state_startup_early_backup_imports_before_first_frame");
    retro_deinit();

    STATE_STARTUP_CHECK(state_startup_start(0xC8u, 44u), "state_startup_early_backup_target_starts");
    const unsigned backup_target_imports = g_battery_import_calls;
    const unsigned backup_target_copies = g_battery_copy_calls;
    const unsigned backup_target_clock = g_fake_unix_time_calls;
    const unsigned backup_target_video = seen.video_calls;
    const uint64_t backup_target_audio = seen.audio_frames;
    const unsigned backup_target_input = g_input_poll_calls;
    STATE_STARTUP_CHECK(retro_unserialize(backup, state_size), "state_startup_early_backup_restores");
    STATE_STARTUP_CHECK(g_battery_import_calls == backup_target_imports &&
                        g_battery_copy_calls == backup_target_copies + 1u &&
                        g_fake_unix_time_calls == backup_target_clock + 1u &&
                        seen.video_calls == backup_target_video &&
                        seen.audio_frames == backup_target_audio &&
                        g_input_poll_calls == backup_target_input,
                        "state_startup_early_backup_load_preserves_callback_timing");
    retro_run();
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_STARTUP_CHECK(ram != NULL && rtc != NULL && ram[0] == 0xB1u &&
                        ram[2] == 0xB1u && ram[3] == 31u && rtc[9] == 31u,
                        "state_startup_early_backup_contains_admitted_guest_data");
    STATE_STARTUP_CHECK(g_battery_import_calls == backup_target_imports,
                        "state_startup_early_backup_cancels_target_import");
    STATE_STARTUP_CHECK(seen.video_calls == backup_target_video + 1u &&
                        g_input_poll_calls == backup_target_input + 1u,
                        "state_startup_early_backup_video_callback_remains_in_retro_run");
    retro_deinit();

    free(state);
    free(no_state);
    free(candidate);
    free(foreign_rom);
    free(foreign_native);
    free(backup);
    g_fake_unix_time_available = false;
    return 0;

state_startup_fail:
    free(state);
    free(no_state);
    free(candidate);
    free(foreign_rom);
    free(foreign_native);
    free(backup);
    retro_deinit();
    g_fake_unix_time_available = false;
    return 1;
}

#undef STATE_STARTUP_CHECK

#define STATE_PUBLISH_CHECK(condition, marker) do { if (!(condition)) { \
    printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, marker); goto state_publish_fail; \
} } while (0)

static int state_publish_shape(uint8_t cartridge_type, uint8_t ram_code,
                               bool expect_ram, bool expect_rtc)
{
    uint8_t *rom = NULL;
    uint8_t *state = NULL;
    size_t state_size = 0u;
    uint8_t expected_ram[TEST_LIVE_RAM_BYTES];
    uint8_t expected_rtc[GBB_RTC_BLOCK_SIZE];
    uint8_t expected_stamp[8];
    const uint8_t marker = 0x69u;
    const uint8_t seconds = 23u;
    const int64_t now = INT64_C(2000000042);
    int ok = 0;

    memset(&g_frontend_store, 0, sizeof(g_frontend_store));
    if (expect_ram) {
        memset(g_frontend_store.ram, marker, sizeof(g_frontend_store.ram));
        g_frontend_store.ram_size = sizeof(g_frontend_store.ram);
    }
    if (expect_rtc) {
        memcpy(g_frontend_store.rtc, "GBRT", 4u);
        g_frontend_store.rtc[4] = 1u;
        g_frontend_store.rtc[9] = seconds;
        g_frontend_store.rtc[14] = seconds;
        write_i64_le(g_frontend_store.rtc + GBB_RTC_BLOCK_SIZE, now);
        g_frontend_store.rtc_size = TEST_LIVE_RTC_BYTES;
        g_frontend_store.rtc_present = true;
    }
    g_fake_unix_time = now;
    g_fake_unix_time_available = true;
    g_fake_unix_time_calls = 0u;
    g_battery_import_calls = 0u;
    g_battery_import_fail_call = 0u;
    g_battery_import_failures = 0u;
    g_battery_copy_calls = 0u;
    g_battery_copy_fail_call = 0u;
    g_battery_copy_failures = 0u;
    g_battery_copy_fail_no_write = false;

    rom = make_rom(cartridge_type, ram_code);
    STATE_PUBLISH_CHECK(rom != NULL, "state_publish_shape_rom_allocates");
    STATE_PUBLISH_CHECK(start(rom) == 0, "state_publish_shape_game_starts");
    rom = NULL;
    frontend_load_store();

    uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    const size_t ram_size = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
    const size_t rtc_size = retro_get_memory_size(RETRO_MEMORY_RTC);
    STATE_PUBLISH_CHECK((expect_ram && ram != NULL && ram_size == sizeof(expected_ram)) ||
                        (!expect_ram && ram == NULL && ram_size == 0u),
                        "state_publish_shape_ram_region_matches_mapper");
    STATE_PUBLISH_CHECK((expect_rtc && rtc != NULL && rtc_size == TEST_LIVE_RTC_BYTES) ||
                        (!expect_rtc && rtc == NULL && rtc_size == 0u),
                        "state_publish_shape_rtc_region_matches_mapper");
    state_size = retro_serialize_size();
    state = malloc(state_size);
    STATE_PUBLISH_CHECK(state_size > 0u && state != NULL && retro_serialize(state, state_size),
                        "state_publish_shape_state_serializes");
    if (expect_ram)
        memcpy(expected_ram, ram, sizeof(expected_ram));
    if (expect_rtc)
        memcpy(expected_rtc, rtc, sizeof(expected_rtc));

    if (expect_ram)
        memset(ram, 0xB4, ram_size);
    if (expect_rtc)
        memset(rtc, 0xB4, rtc_size);
    write_i64_le(expected_stamp, now);
    const unsigned copies_before = g_battery_copy_calls;
    const unsigned imports_before = g_battery_import_calls;
    const unsigned clock_before = g_fake_unix_time_calls;
    STATE_PUBLISH_CHECK(retro_unserialize(state, state_size), "state_publish_shape_state_restores");
    STATE_PUBLISH_CHECK(g_battery_copy_calls == copies_before + 1u &&
                        g_battery_import_calls == imports_before,
                        "state_publish_shape_uses_one_snapshot_without_import");
    STATE_PUBLISH_CHECK(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == ram &&
                        retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == ram_size &&
                        retro_get_memory_data(RETRO_MEMORY_RTC) == rtc &&
                        retro_get_memory_size(RETRO_MEMORY_RTC) == rtc_size,
                        "state_publish_shape_memory_addresses_and_sizes_stay_stable");
    if (expect_ram)
        STATE_PUBLISH_CHECK(memcmp(ram, expected_ram, sizeof(expected_ram)) == 0,
                            "state_publish_shape_ram_is_published");
    if (expect_rtc) {
        STATE_PUBLISH_CHECK(memcmp(rtc, expected_rtc, sizeof(expected_rtc)) == 0 &&
                            memcmp(rtc + GBB_RTC_BLOCK_SIZE, expected_stamp, sizeof(expected_stamp)) == 0,
                            "state_publish_shape_rtc_and_stamp_are_published");
        STATE_PUBLISH_CHECK(g_fake_unix_time_calls == clock_before + 1u,
                            "state_publish_shape_reads_time_only_for_rtc");
    } else {
        STATE_PUBLISH_CHECK(g_fake_unix_time_calls == clock_before,
                            "state_publish_shape_reads_time_only_for_rtc");
    }
    ok = 1;

state_publish_fail:
    if (rom != NULL)
        free(rom);
    free(state);
    retro_deinit();
    return ok ? 0 : 1;
}

static int state_publish(void)
{
    uint8_t *state = NULL;
    size_t state_size = 0u;
    uint8_t expected_ram[TEST_LIVE_RAM_BYTES];
    uint8_t expected_rtc[GBB_RTC_BLOCK_SIZE];
    uint8_t ram_before[TEST_LIVE_RAM_BYTES];
    uint8_t rtc_before[TEST_LIVE_RTC_BYTES];
    uint8_t stamp[8];
    const int64_t now = INT64_C(2000000010);
    uint8_t *rom = NULL;

    /* Save a timer game's admitted state before any guest frame advances its clock. */
    STATE_PUBLISH_CHECK(state_startup_start(0x4Bu, 13u), "state_publish_source_game_starts");
    state_size = retro_serialize_size();
    state = malloc(state_size);
    STATE_PUBLISH_CHECK(state != NULL && retro_serialize(state, state_size),
                        "state_publish_source_state_serializes");
    memcpy(expected_ram, retro_get_memory_data(RETRO_MEMORY_SAVE_RAM), sizeof(expected_ram));
    memcpy(expected_rtc, retro_get_memory_data(RETRO_MEMORY_RTC), sizeof(expected_rtc));
    retro_deinit();

    /* The target's future frontend stamp is deliberately later than the current valid host sample. */
    STATE_PUBLISH_CHECK(state_startup_start(0xA6u, 52u), "state_publish_target_game_starts");
    uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_PUBLISH_CHECK(ram != NULL && rtc != NULL &&
                        retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == sizeof(ram_before) &&
                        retro_get_memory_size(RETRO_MEMORY_RTC) == sizeof(rtc_before),
                        "state_publish_timer_regions_are_exposed");
    const uint8_t *ram_address = ram;
    const uint8_t *rtc_address = rtc;
    memcpy(ram_before, ram, sizeof(ram_before));
    memcpy(rtc_before, rtc, sizeof(rtc_before));
    write_i64_le(rtc + GBB_RTC_BLOCK_SIZE, INT64_C(2100000000));
    g_fake_unix_time = now;
    const unsigned copies_before = g_battery_copy_calls;
    const unsigned imports_before = g_battery_import_calls;
    const unsigned clock_before = g_fake_unix_time_calls;
    const unsigned video_before = seen.video_calls;
    const uint64_t audio_before = seen.audio_frames;
    const unsigned input_before = g_input_poll_calls;
    STATE_PUBLISH_CHECK(retro_unserialize(state, state_size), "state_publish_timer_state_restores");
    STATE_PUBLISH_CHECK(g_battery_copy_calls == copies_before + 1u &&
                        g_battery_import_calls == imports_before &&
                        g_fake_unix_time_calls == clock_before + 1u,
                        "state_publish_uses_one_snapshot_and_no_import");
    STATE_PUBLISH_CHECK(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == ram_address &&
                        retro_get_memory_data(RETRO_MEMORY_RTC) == rtc_address &&
                        retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == sizeof(ram_before) &&
                        retro_get_memory_size(RETRO_MEMORY_RTC) == sizeof(rtc_before),
                        "state_publish_preserves_memory_addresses_and_sizes");
    STATE_PUBLISH_CHECK(memcmp(ram, expected_ram, sizeof(expected_ram)) == 0 &&
                        memcmp(rtc, expected_rtc, sizeof(expected_rtc)) == 0,
                        "state_publish_restores_exact_native_ram_and_clock_without_catch_up");
    write_i64_le(stamp, now);
    STATE_PUBLISH_CHECK(memcmp(rtc + GBB_RTC_BLOCK_SIZE, stamp, sizeof(stamp)) == 0,
                        "state_publish_stamp_replaced_after_clock_rollback");
    STATE_PUBLISH_CHECK(seen.video_calls == video_before && seen.audio_frames == audio_before &&
                        g_input_poll_calls == input_before,
                        "state_publish_keeps_callback_timing");

    /* A failed complete snapshot leaves both exposed regions untouched and the restore accepted. */
    memcpy(ram_before, ram, sizeof(ram_before));
    memcpy(rtc_before, rtc, sizeof(rtc_before));
    const unsigned failure_copies = g_battery_copy_calls;
    const unsigned failure_count = g_battery_copy_failures;
    const unsigned failure_clock = g_fake_unix_time_calls;
    g_battery_copy_fail_call = failure_copies + 1u;
    STATE_PUBLISH_CHECK(retro_unserialize(state, state_size), "state_publish_failed_snapshot_keeps_state_loaded");
    g_battery_copy_fail_call = 0u;
    STATE_PUBLISH_CHECK(g_battery_copy_calls == failure_copies + 1u &&
                        g_battery_copy_failures == failure_count + 1u &&
                        g_fake_unix_time_calls == failure_clock &&
                        memcmp(ram, ram_before, sizeof(ram_before)) == 0 &&
                        memcmp(rtc, rtc_before, sizeof(rtc_before)) == 0,
                        "state_publish_failed_snapshot_preserves_exposed_bytes");

    /* An unavailable or pre-2000 clock must erase every byte of the old stamp. */
    memset(rtc + GBB_RTC_BLOCK_SIZE, 0xA7, sizeof(stamp));
    g_fake_unix_time_available = false;
    const unsigned unavailable_copies = g_battery_copy_calls;
    STATE_PUBLISH_CHECK(retro_unserialize(state, state_size), "state_publish_unavailable_time_state_restores");
    memset(stamp, 0, sizeof(stamp));
    STATE_PUBLISH_CHECK(g_battery_copy_calls == unavailable_copies + 1u &&
                        memcmp(rtc + GBB_RTC_BLOCK_SIZE, stamp, sizeof(stamp)) == 0,
                        "state_publish_unavailable_time_clears_full_stamp");

    memset(rtc + GBB_RTC_BLOCK_SIZE, 0x5C, sizeof(stamp));
    g_fake_unix_time_available = true;
    g_fake_unix_time = INT64_C(946684799);
    const unsigned invalid_copies = g_battery_copy_calls;
    STATE_PUBLISH_CHECK(retro_unserialize(state, state_size), "state_publish_invalid_time_state_restores");
    STATE_PUBLISH_CHECK(g_battery_copy_calls == invalid_copies + 1u &&
                        memcmp(rtc + GBB_RTC_BLOCK_SIZE, stamp, sizeof(stamp)) == 0,
                        "state_publish_invalid_time_clears_full_stamp");

    /* Persist that unstamped buffer and reload later: the game clock must not catch up from zero. */
    memcpy(g_frontend_store.ram, ram, sizeof(expected_ram));
    g_frontend_store.ram_size = sizeof(expected_ram);
    memcpy(g_frontend_store.rtc, rtc, sizeof(rtc_before));
    g_frontend_store.rtc_size = sizeof(rtc_before);
    g_frontend_store.rtc_present = true;
    retro_deinit();
    g_fake_unix_time = now + INT64_C(86400);
    g_fake_unix_time_available = true;
    g_battery_import_calls = 0u;
    g_battery_import_fail_call = 0u;
    g_battery_import_failures = 0u;
    g_battery_copy_calls = 0u;
    g_battery_copy_fail_call = 0u;
    g_battery_copy_failures = 0u;
    g_battery_copy_fail_no_write = false;
    rom = make_rom(0x10u, 0x02u);
    STATE_PUBLISH_CHECK(rom != NULL, "state_publish_cold_start_rom_allocates");
    memcpy(rom + 0x150u, state_startup_guest, sizeof(state_startup_guest));
    STATE_PUBLISH_CHECK(start(rom) == 0, "state_publish_cold_start_game_starts");
    rom = NULL;
    frontend_load_store();
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_PUBLISH_CHECK(ram != NULL && rtc != NULL &&
                        memcmp(rtc + GBB_RTC_BLOCK_SIZE, stamp, sizeof(stamp)) == 0,
                        "state_publish_cold_start_loads_unstamped_rtc");
    retro_run();
    STATE_PUBLISH_CHECK(ram[0] == 0x4Bu && ram[2] == 0x4Bu && ram[3] == 13u && rtc[9] == 13u,
                        "state_publish_cold_start_does_not_catch_up_unstamped_clock");

    retro_deinit();
    free(state);
    g_fake_unix_time_available = false;
    STATE_PUBLISH_CHECK(state_publish_shape(0x0Fu, 0x00u, false, true) == 0,
                        "state_publish_rtc_only_mapper_shape");
    STATE_PUBLISH_CHECK(state_publish_shape(0x03u, 0x02u, true, false) == 0,
                        "state_publish_ram_only_mapper_shape");
    return 0;

state_publish_fail:
    if (rom != NULL)
        free(rom);
    free(state);
    retro_deinit();
    g_fake_unix_time_available = false;
    return 1;
}

#undef STATE_PUBLISH_CHECK

#define STATE_WRITEBACK_CHECK(condition, marker) do { if (!(condition)) { \
    printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, marker); goto state_writeback_fail; \
} } while (0)

static int state_writeback(void)
{
    uint8_t *state = NULL;
    uint8_t *backup = NULL;
    uint8_t *candidate_state = NULL;
    size_t state_size = 0u;
    uint8_t candidate_ram[TEST_LIVE_RAM_BYTES];
    uint8_t candidate_rtc[GBB_RTC_BLOCK_SIZE];
    uint8_t anchor[8];
    const int64_t now = INT64_C(2000000000);

    /* Both images come from the same authentic timer ROM and differ only in frontend battery data. */
    STATE_WRITEBACK_CHECK(state_startup_start(0x5Au, 17u), "state_writeback_source_game_starts");
    state_size = retro_serialize_size();
    state = malloc(state_size);
    STATE_WRITEBACK_CHECK(state != NULL && retro_serialize(state, state_size),
                          "state_writeback_source_state_serializes");
    retro_deinit();

    candidate_state = malloc(state_size);
    STATE_WRITEBACK_CHECK(candidate_state != NULL &&
                          state_startup_start(0x71u, 31u) &&
                          retro_serialize(candidate_state, state_size),
                          "state_writeback_candidate_state_serializes");
    memcpy(candidate_ram, retro_get_memory_data(RETRO_MEMORY_SAVE_RAM), sizeof(candidate_ram));
    memcpy(candidate_rtc, retro_get_memory_data(RETRO_MEMORY_RTC), sizeof(candidate_rtc));
    STATE_WRITEBACK_CHECK(candidate_ram[0] == 0x71u && candidate_rtc[9] == 31u,
                          "state_writeback_candidate_bytes_are_admitted");
    retro_deinit();
    free(candidate_state);
    candidate_state = NULL;
    backup = malloc(state_size);
    STATE_WRITEBACK_CHECK(backup != NULL, "state_writeback_backup_allocates");
    write_i64_le(anchor, now);

    /* Before the first frame, a changed pair is imported once; its older frontend wall stamp is ignored. */
    STATE_WRITEBACK_CHECK(state_startup_start(0xC2u, 43u), "state_writeback_preframe_target_starts");
    uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_WRITEBACK_CHECK(ram != NULL && rtc != NULL && retro_unserialize(state, state_size),
                          "state_writeback_preframe_state_restores");
    STATE_WRITEBACK_CHECK(ram[0] == 0x5Au && rtc[9] == 17u,
                          "state_writeback_preframe_publication_is_state_data");
    memcpy(ram, candidate_ram, sizeof(candidate_ram));
    memcpy(rtc, candidate_rtc, sizeof(candidate_rtc));
    write_i64_le(rtc + GBB_RTC_BLOCK_SIZE, now - INT64_C(37));
    const unsigned pair_imports = g_battery_import_calls;
    retro_run();
    STATE_WRITEBACK_CHECK(ram[0] == 0x71u && ram[2] == 0x71u && ram[3] == 31u && rtc[9] == 31u,
                          "state_writeback_both_buffers_guest_observed");
    STATE_WRITEBACK_CHECK(g_battery_import_calls == pair_imports + 2u,
                          "state_writeback_changed_pair_imports_ram_then_rtc_once");
    STATE_WRITEBACK_CHECK(memcmp(rtc + GBB_RTC_BLOCK_SIZE, anchor, sizeof(anchor)) == 0,
                          "state_writeback_older_frontend_stamp_does_not_catch_up_clock");

    /* A later pointer change is outside the consumed one-shot window and cannot reach the guest. */
    ram[0] = 0xD7u;
    rtc[9] = 52u;
    rtc[14] = 52u;
    const unsigned consumed_imports = g_battery_import_calls;
    retro_run();
    STATE_WRITEBACK_CHECK(g_battery_import_calls == consumed_imports &&
                          ram[0] == 0x71u && ram[2] == 0x71u && ram[3] == 31u && rtc[9] == 31u,
                          "state_writeback_pair_is_consumed_once");
    retro_deinit();

    /* After ordinary startup, an RTC-only writeback is reconciled before a valid serialize. */
    STATE_WRITEBACK_CHECK(state_startup_start(0xC8u, 44u), "state_writeback_serialize_target_starts");
    retro_run();
    STATE_WRITEBACK_CHECK(g_battery_import_calls == 2u, "state_writeback_serialize_target_imports_startup");
    STATE_WRITEBACK_CHECK(retro_unserialize(state, state_size),
                          "state_writeback_poststartup_state_restores");
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_WRITEBACK_CHECK(ram != NULL && rtc != NULL && ram[0] == 0x5Au && rtc[9] == 17u,
                          "state_writeback_poststartup_publication_restores_snapshot");
    memcpy(rtc, candidate_rtc, sizeof(candidate_rtc));
    write_i64_le(rtc + GBB_RTC_BLOCK_SIZE, now + INT64_C(86400));
    const unsigned rtc_only_imports = g_battery_import_calls;
    STATE_WRITEBACK_CHECK(retro_serialize(backup, state_size),
                          "state_writeback_rtc_only_serialize_succeeds");
    STATE_WRITEBACK_CHECK(g_battery_import_calls == rtc_only_imports + 1u && ram[0] == 0x5Au &&
                          rtc[9] == 31u && memcmp(rtc + GBB_RTC_BLOCK_SIZE, anchor, sizeof(anchor)) == 0,
                          "state_writeback_rtc_only_changes_before_serialize");

    /* Loading that backup restores the admitted clock; untouched regions do not import again. */
    const unsigned after_serialize_imports = g_battery_import_calls;
    STATE_WRITEBACK_CHECK(retro_unserialize(backup, state_size),
                          "state_writeback_serialized_backup_reloads");
    retro_run();
    STATE_WRITEBACK_CHECK(g_battery_import_calls == after_serialize_imports &&
                          ram[0] == 0x5Au && ram[2] == 0x5Au && ram[3] == 31u && rtc[9] == 31u,
                          "state_writeback_serialized_backup_guest_observed");

    /* Timestamp-only replacement is ignored and reset to the publication anchor. */
    STATE_WRITEBACK_CHECK(retro_unserialize(backup, state_size),
                          "state_writeback_timestamp_only_state_restores");
    write_i64_le(rtc + GBB_RTC_BLOCK_SIZE, now + INT64_C(86400));
    const unsigned timestamp_imports = g_battery_import_calls;
    STATE_WRITEBACK_CHECK(retro_serialize(backup, state_size),
                          "state_writeback_timestamp_only_serialize_succeeds");
    STATE_WRITEBACK_CHECK(g_battery_import_calls == timestamp_imports &&
                          memcmp(rtc + GBB_RTC_BLOCK_SIZE, anchor, sizeof(anchor)) == 0,
                          "state_writeback_timestamp_only_does_not_import_or_set_floor");
    retro_deinit();

    /* RAM-only replacement is admitted independently on the first run. */
    STATE_WRITEBACK_CHECK(state_startup_start(0xD4u, 42u), "state_writeback_ram_only_target_starts");
    STATE_WRITEBACK_CHECK(retro_unserialize(state, state_size),
                          "state_writeback_ram_only_state_restores");
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_WRITEBACK_CHECK(ram != NULL && rtc != NULL, "state_writeback_ram_only_regions_present");
    memcpy(ram, candidate_ram, sizeof(candidate_ram));
    const unsigned ram_only_imports = g_battery_import_calls;
    retro_run();
    STATE_WRITEBACK_CHECK(g_battery_import_calls == ram_only_imports + 1u &&
                          ram[0] == 0x71u && ram[2] == 0x71u && ram[3] == 17u && rtc[9] == 17u,
                          "state_writeback_ram_only_change_is_guest_observed");

    retro_deinit();
    free(state);
    free(backup);
    return 0;

state_writeback_fail:
    free(state);
    free(backup);
    free(candidate_state);
    retro_deinit();
    return 1;
}

#undef STATE_WRITEBACK_CHECK

#define STATE_WRITEBACK_LIFECYCLE_CHECK(condition, marker) do { if (!(condition)) { \
    printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, marker); \
    goto state_writeback_lifecycle_fail; \
} } while (0)

static int state_writeback_make_image(uint8_t ram_marker, uint8_t rtc_seconds,
                                      uint8_t **out_state, size_t *out_size,
                                      uint8_t out_ram[TEST_LIVE_RAM_BYTES],
                                      uint8_t out_rtc[TEST_LIVE_RTC_BYTES])
{
    *out_state = NULL;
    *out_size = 0u;
    if (!state_startup_start(ram_marker, rtc_seconds))
        return 0;

    const size_t size = retro_serialize_size();
    uint8_t *state = malloc(size);
    uint8_t *ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    uint8_t *rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    const int ok = state != NULL && ram != NULL && rtc != NULL &&
        retro_serialize(state, size);
    if (ok) {
        memcpy(out_ram, ram, TEST_LIVE_RAM_BYTES);
        memcpy(out_rtc, rtc, TEST_LIVE_RTC_BYTES);
    }
    retro_deinit();
    if (!ok) {
        free(state);
        return 0;
    }
    *out_state = state;
    *out_size = size;
    return 1;
}

static int state_writeback_native_battery(const uint8_t *state, size_t state_size,
                                          uint8_t *battery, size_t battery_size)
{
    if (state == NULL || battery == NULL || state_size <= TEST_STATE_ENVELOPE_BYTES ||
        battery_size != TEST_LIVE_RAM_BYTES + GBB_RTC_BLOCK_SIZE)
        return 0;

    uint8_t *rom = make_rom(0x10u, 0x02u);
    gbb_instance *clone = NULL;
    int ok = rom != NULL;
    if (ok) {
        memcpy(rom + 0x150u, state_startup_guest, sizeof(state_startup_guest));
        fix_checksum(rom);
    }
    if (ok)
        ok = gbb_create(GBB_PROFILE_DMG_CPU_B, &clone) == GBB_OK && clone != NULL;
    if (ok)
        ok = gbb_load_rom(clone, rom, ROM_BYTES) == GBB_OK &&
            gbb_load_state(clone, state + TEST_STATE_ENVELOPE_BYTES,
                           state_size - TEST_STATE_ENVELOPE_BYTES) == GBB_OK;
    if (ok)
        ok = gbb_copy_battery(clone, battery, battery_size) == GBB_OK;
    gbb_destroy(clone);
    free(rom);
    return ok;
}

static int state_writeback_capture_live_battery(uint8_t *state, size_t state_size,
                                                uint8_t *battery, size_t battery_size)
{
    return retro_serialize(state, state_size) &&
        state_writeback_native_battery(state, state_size, battery, battery_size);
}

static int state_writeback_lifecycle(void)
{
    uint8_t *state_a = NULL;
    uint8_t *state_b = NULL;
    uint8_t *state_c = NULL;
    uint8_t *live_state = NULL;
    size_t state_size = 0u;
    size_t size_b = 0u;
    size_t size_c = 0u;
    uint8_t ram_a[TEST_LIVE_RAM_BYTES];
    uint8_t ram_b[TEST_LIVE_RAM_BYTES];
    uint8_t ram_c[TEST_LIVE_RAM_BYTES];
    uint8_t rtc_a[TEST_LIVE_RTC_BYTES];
    uint8_t rtc_b[TEST_LIVE_RTC_BYTES];
    uint8_t rtc_c[TEST_LIVE_RTC_BYTES];
    uint8_t frozen_ram[TEST_LIVE_RAM_BYTES];
    uint8_t frozen_rtc[TEST_LIVE_RTC_BYTES];
    uint8_t native_battery[TEST_LIVE_RAM_BYTES + GBB_RTC_BLOCK_SIZE];
    uint8_t *ram = NULL;
    uint8_t *rtc = NULL;
    unsigned imports = 0u;
    unsigned copies = 0u;

    STATE_WRITEBACK_LIFECYCLE_CHECK(
        state_writeback_make_image(0x5Au, 17u, &state_a, &state_size, ram_a, rtc_a),
        "state_writeback_lifecycle_state_a_is_authentic");
    STATE_WRITEBACK_LIFECYCLE_CHECK(
        state_writeback_make_image(0x71u, 31u, &state_b, &size_b, ram_b, rtc_b) &&
        size_b == state_size,
        "state_writeback_lifecycle_state_b_is_authentic");
    STATE_WRITEBACK_LIFECYCLE_CHECK(
        state_writeback_make_image(0xD6u, 52u, &state_c, &size_c, ram_c, rtc_c) &&
        size_c == state_size,
        "state_writeback_lifecycle_state_c_is_authentic");
    live_state = malloc(state_size);
    STATE_WRITEBACK_LIFECYCLE_CHECK(live_state != NULL,
                                    "state_writeback_lifecycle_live_state_allocates");

    /* A later successful load with a failed publication copy must not arm stale frontend bytes. */
    STATE_WRITEBACK_LIFECYCLE_CHECK(state_startup_start(0xC6u, 47u) &&
                                    retro_unserialize(state_a, state_size),
                                    "state_writeback_lifecycle_failed_publish_target_starts");
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_WRITEBACK_LIFECYCLE_CHECK(ram != NULL && rtc != NULL,
                                    "state_writeback_lifecycle_failed_publish_regions_exist");
    memcpy(frozen_ram, ram_a, sizeof(frozen_ram));
    memcpy(frozen_rtc, rtc_a, sizeof(frozen_rtc));
    copies = g_battery_copy_calls;
    g_battery_copy_fail_call = copies + 1u;
    STATE_WRITEBACK_LIFECYCLE_CHECK(retro_unserialize(state_b, state_size) &&
                                    g_battery_copy_failures == 1u &&
                                    memcmp(ram, frozen_ram, sizeof(frozen_ram)) == 0 &&
                                    memcmp(rtc, frozen_rtc, sizeof(frozen_rtc)) == 0,
                                    "state_writeback_lifecycle_failed_publish_keeps_exposed_bytes");
    memcpy(ram, ram_c, sizeof(ram_c));
    memcpy(rtc, rtc_c, sizeof(rtc_c));
    imports = g_battery_import_calls;
    retro_run();
    STATE_WRITEBACK_LIFECYCLE_CHECK(g_battery_import_calls == imports,
                                    "state_writeback_lifecycle_failed_copy_disarms_window");
    STATE_WRITEBACK_LIFECYCLE_CHECK(ram[2] == 0x71u && ram[3] == 31u && rtc[9] == 31u,
                                    "state_writeback_lifecycle_failed_publish_state_guest_progresses");
    STATE_WRITEBACK_LIFECYCLE_CHECK(state_writeback_capture_live_battery(
                                        live_state, state_size, native_battery,
                                        sizeof(native_battery)) &&
                                    native_battery[0] == 0x71u &&
                                    native_battery[TEST_LIVE_RAM_BYTES + 9u] == 31u,
                                    "state_writeback_lifecycle_failed_publish_keeps_new_core_state");
    retro_deinit();

    /* A refused load and invalid serialize calls must leave a valid replacement waiting. */
    STATE_WRITEBACK_LIFECYCLE_CHECK(state_startup_start(0xC2u, 43u) &&
                                    retro_unserialize(state_a, state_size),
                                    "state_writeback_lifecycle_window_starts");
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_WRITEBACK_LIFECYCLE_CHECK(ram != NULL && rtc != NULL,
                                    "state_writeback_lifecycle_live_regions_exist");
    memcpy(ram, ram_b, sizeof(ram_b));
    memcpy(rtc, rtc_b, sizeof(rtc_b));
    imports = g_battery_import_calls;
    STATE_WRITEBACK_LIFECYCLE_CHECK(!retro_unserialize(state_b, state_size - 1u) &&
                                    g_battery_import_calls == imports &&
                                    memcmp(ram, ram_b, sizeof(ram_b)) == 0 &&
                                    memcmp(rtc, rtc_b, sizeof(rtc_b)) == 0,
                                    "state_writeback_lifecycle_refused_state_preserves_window");
    STATE_WRITEBACK_LIFECYCLE_CHECK(!retro_serialize(NULL, state_size) &&
                                    !retro_serialize(live_state, state_size - 1u) &&
                                    g_battery_import_calls == imports &&
                                    memcmp(ram, ram_b, sizeof(ram_b)) == 0 &&
                                    memcmp(rtc, rtc_b, sizeof(rtc_b)) == 0,
                                    "state_writeback_lifecycle_invalid_serializes_preserve_window");
    retro_run();
    STATE_WRITEBACK_LIFECYCLE_CHECK(g_battery_import_calls == imports + 2u &&
                                    ram[0] == 0x71u && ram[2] == 0x71u && ram[3] == 31u &&
                                    rtc[9] == 31u,
                                    "state_writeback_lifecycle_later_valid_call_consumes_replacement");
    retro_deinit();

    /* RTC refusal is persistent while accepted RAM remains live across later loads and reset. */
    STATE_WRITEBACK_LIFECYCLE_CHECK(state_startup_start(0xC3u, 44u) &&
                                    retro_unserialize(state_a, state_size),
                                    "state_writeback_lifecycle_rtc_refusal_target_starts");
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_WRITEBACK_LIFECYCLE_CHECK(ram != NULL && rtc != NULL,
                                    "state_writeback_lifecycle_rtc_refusal_regions_exist");
    uint8_t *const stable_ram = ram;
    uint8_t *const stable_rtc = rtc;
    memcpy(ram, ram_b, sizeof(ram_b));
    memcpy(rtc, rtc_b, sizeof(rtc_b));
    memcpy(frozen_rtc, rtc_b, sizeof(frozen_rtc));
    imports = g_battery_import_calls;
    g_battery_import_fail_call = imports + 2u;
    retro_run();
    STATE_WRITEBACK_LIFECYCLE_CHECK(g_battery_import_calls == imports + 2u &&
                                    g_battery_import_failures == 1u &&
                                    retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == stable_ram &&
                                    retro_get_memory_data(RETRO_MEMORY_RTC) == stable_rtc &&
                                    memcmp(rtc, frozen_rtc, sizeof(frozen_rtc)) == 0 &&
                                    ram[0] == 0x71u && ram[2] == 0x71u && ram[3] == 17u,
                                    "state_writeback_lifecycle_rtc_refusal_preserves_ram_progress");
    STATE_WRITEBACK_LIFECYCLE_CHECK(retro_unserialize(state_b, state_size) &&
                                    retro_get_memory_data(RETRO_MEMORY_RTC) == stable_rtc &&
                                    memcmp(rtc, frozen_rtc, sizeof(frozen_rtc)) == 0,
                                    "state_writeback_lifecycle_rtc_refusal_survives_state_load");
    retro_reset();
    imports = g_battery_import_calls;
    retro_run();
    STATE_WRITEBACK_LIFECYCLE_CHECK(g_battery_import_calls == imports &&
                                    retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == stable_ram &&
                                    retro_get_memory_data(RETRO_MEMORY_RTC) == stable_rtc &&
                                    memcmp(rtc, frozen_rtc, sizeof(frozen_rtc)) == 0,
                                    "state_writeback_lifecycle_rtc_refusal_survives_reset");
    retro_deinit();

    /* A RAM refusal freezes that exposed region while an admitted RTC replacement reaches the core. */
    STATE_WRITEBACK_LIFECYCLE_CHECK(state_startup_start(0xC4u, 45u) &&
                                    retro_unserialize(state_a, state_size),
                                    "state_writeback_lifecycle_ram_refusal_target_starts");
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_WRITEBACK_LIFECYCLE_CHECK(ram != NULL && rtc != NULL,
                                    "state_writeback_lifecycle_ram_refusal_regions_exist");
    uint8_t *const refused_ram = ram;
    uint8_t *const admitted_rtc = rtc;
    memcpy(ram, ram_b, sizeof(ram_b));
    memcpy(rtc, rtc_b, sizeof(rtc_b));
    memcpy(frozen_ram, ram_b, sizeof(frozen_ram));
    imports = g_battery_import_calls;
    g_battery_import_fail_call = imports + 1u;
    retro_run();
    STATE_WRITEBACK_LIFECYCLE_CHECK(g_battery_import_calls == imports + 2u &&
                                    g_battery_import_failures == 1u &&
                                    retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == refused_ram &&
                                    retro_get_memory_data(RETRO_MEMORY_RTC) == admitted_rtc &&
                                    memcmp(ram, frozen_ram, sizeof(frozen_ram)) == 0,
                                    "state_writeback_lifecycle_ram_refusal_freezes_only_ram");
    STATE_WRITEBACK_LIFECYCLE_CHECK(retro_serialize(live_state, state_size),
                                    "state_writeback_lifecycle_rtc_success_state_serializes");
    STATE_WRITEBACK_LIFECYCLE_CHECK(state_writeback_native_battery(
                                        live_state, state_size, native_battery,
                                        sizeof(native_battery)),
                                    "state_writeback_lifecycle_rtc_success_snapshot_is_readable");
    STATE_WRITEBACK_LIFECYCLE_CHECK(native_battery[0] == 0x5Au &&
                                    native_battery[2] == 0x5Au && native_battery[3] == 31u,
                                    "state_writeback_lifecycle_guest_ram_keeps_old_ram_and_new_rtc");
    STATE_WRITEBACK_LIFECYCLE_CHECK(native_battery[TEST_LIVE_RAM_BYTES + 9u] == 31u,
                                    "state_writeback_lifecycle_rtc_success_is_guest_native_data");
    STATE_WRITEBACK_LIFECYCLE_CHECK(retro_unserialize(state_b, state_size) &&
                                    retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == refused_ram &&
                                    retro_get_memory_data(RETRO_MEMORY_RTC) == admitted_rtc && rtc[9] == 31u,
                                    "state_writeback_lifecycle_ram_refusal_survives_state_load");
    memcpy(ram, ram_c, sizeof(ram_c));
    memcpy(frozen_ram, ram_c, sizeof(frozen_ram));
    memcpy(rtc, rtc_c, sizeof(rtc_c));
    STATE_WRITEBACK_LIFECYCLE_CHECK(rtc[9] == 52u,
                                    "state_writeback_lifecycle_accepted_rtc_candidate_is_changed");
    imports = g_battery_import_calls;
    retro_reset();
    STATE_WRITEBACK_LIFECYCLE_CHECK(g_battery_import_calls == imports + 1u,
                                    "state_writeback_lifecycle_accepted_rtc_reconciles_before_reset");
    retro_run();
    STATE_WRITEBACK_LIFECYCLE_CHECK(
                                    retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == refused_ram &&
                                    retro_get_memory_data(RETRO_MEMORY_RTC) == admitted_rtc &&
                                    memcmp(ram, frozen_ram, sizeof(frozen_ram)) == 0 && rtc[9] == 52u,
                                    "state_writeback_lifecycle_refused_ram_and_admitted_rtc_survive_reset");
    STATE_WRITEBACK_LIFECYCLE_CHECK(state_writeback_capture_live_battery(
                                        live_state, state_size, native_battery,
                                        sizeof(native_battery)) &&
                                    native_battery[0] == 0x71u &&
                                    native_battery[2] == 0x71u && native_battery[3] == 52u &&
                                    native_battery[TEST_LIVE_RAM_BYTES + 9u] == 52u,
                                    "state_writeback_lifecycle_reset_guest_data_is_native");
    retro_deinit();

    /* If RAM import and its recovery snapshot both fail, poisoned scratch cannot reach RTC import. */
    STATE_WRITEBACK_LIFECYCLE_CHECK(state_startup_start(0xC5u, 46u) &&
                                    retro_unserialize(state_a, state_size),
                                    "state_writeback_lifecycle_double_fault_target_starts");
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_WRITEBACK_LIFECYCLE_CHECK(ram != NULL && rtc != NULL,
                                    "state_writeback_lifecycle_double_fault_regions_exist");
    memcpy(ram, ram_b, sizeof(ram_b));
    memcpy(rtc, rtc_b, sizeof(rtc_b));
    memcpy(frozen_ram, ram_b, sizeof(frozen_ram));
    memcpy(frozen_rtc, rtc_b, sizeof(frozen_rtc));
    imports = g_battery_import_calls;
    copies = g_battery_copy_calls;
    g_battery_import_fail_call = imports + 1u;
    g_battery_copy_fail_call = copies + 1u;
    retro_run();
    STATE_WRITEBACK_LIFECYCLE_CHECK(g_battery_import_calls == imports + 1u &&
                                    g_battery_import_failures == 1u &&
                                    g_battery_copy_failures == 1u &&
                                    memcmp(ram, frozen_ram, sizeof(frozen_ram)) == 0 &&
                                    memcmp(rtc, frozen_rtc, sizeof(frozen_rtc)) == 0,
                                    "state_writeback_lifecycle_recovery_copy_double_fault_is_closed");
    imports = g_battery_import_calls;
    retro_run();
    STATE_WRITEBACK_LIFECYCLE_CHECK(g_battery_import_calls == imports &&
                                    memcmp(ram, frozen_ram, sizeof(frozen_ram)) == 0 &&
                                    memcmp(rtc, frozen_rtc, sizeof(frozen_rtc)) == 0,
                                    "state_writeback_lifecycle_double_fault_window_is_consumed");
    STATE_WRITEBACK_LIFECYCLE_CHECK(state_writeback_capture_live_battery(
                                        live_state, state_size, native_battery,
                                        sizeof(native_battery)) &&
                                    native_battery[0] == 0x5Au &&
                                    native_battery[TEST_LIVE_RAM_BYTES + 9u] == 17u,
                                    "state_writeback_lifecycle_poisoned_recovery_never_imported");
    retro_deinit();

    /* Reset consumes a live pair before resetting execution, and unload saves then clears its lifetime. */
    STATE_WRITEBACK_LIFECYCLE_CHECK(state_startup_start(0xC7u, 48u) &&
                                    retro_unserialize(state_a, state_size),
                                    "state_writeback_lifecycle_reset_target_starts");
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_WRITEBACK_LIFECYCLE_CHECK(ram != NULL && rtc != NULL,
                                    "state_writeback_lifecycle_reset_regions_exist");
    memcpy(ram, ram_b, sizeof(ram_b));
    memcpy(rtc, rtc_b, sizeof(rtc_b));
    imports = g_battery_import_calls;
    retro_reset();
    STATE_WRITEBACK_LIFECYCLE_CHECK(g_battery_import_calls == imports + 2u,
                                    "state_writeback_lifecycle_reset_reconciles_pair_first");
    retro_run();
    STATE_WRITEBACK_LIFECYCLE_CHECK(g_battery_import_calls == imports + 2u &&
                                    ram[0] == 0x71u && ram[2] == 0x71u && ram[3] == 31u &&
                                    rtc[9] == 31u,
                                    "state_writeback_lifecycle_reset_guest_observes_pair_once");
    memcpy(ram, ram_c, sizeof(ram_c));
    memcpy(rtc, rtc_c, sizeof(rtc_c));
    frontend_save_and_unload();
    STATE_WRITEBACK_LIFECYCLE_CHECK(g_frontend_store.ram_size == sizeof(ram_c) &&
                                    g_frontend_store.rtc_size == sizeof(rtc_c) &&
                                    memcmp(g_frontend_store.ram, ram_c, sizeof(ram_c)) == 0 &&
                                    memcmp(g_frontend_store.rtc, rtc_c, sizeof(rtc_c)) == 0,
                                    "state_writeback_lifecycle_unload_saves_current_frontend_bytes");
    STATE_WRITEBACK_LIFECYCLE_CHECK(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == NULL &&
                                    retro_get_memory_data(RETRO_MEMORY_RTC) == NULL &&
                                    retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) == 0u &&
                                    retro_get_memory_size(RETRO_MEMORY_RTC) == 0u &&
                                    retro_serialize_size() == 0u,
                                    "state_writeback_lifecycle_unload_clears_game_lifetime");
    uint8_t *rom = make_rom(0x10u, 0x02u);
    STATE_WRITEBACK_LIFECYCLE_CHECK(rom != NULL,
                                    "state_writeback_lifecycle_next_game_rom_allocates");
    memcpy(rom + 0x150u, state_startup_guest, sizeof(state_startup_guest));
    imports = g_battery_import_calls;
    STATE_WRITEBACK_LIFECYCLE_CHECK(start(rom) == 0,
                                    "state_writeback_lifecycle_next_game_starts");
    frontend_load_store();
    retro_run();
    ram = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    rtc = retro_get_memory_data(RETRO_MEMORY_RTC);
    STATE_WRITEBACK_LIFECYCLE_CHECK(g_battery_import_calls == imports + 2u &&
                                    ram != NULL && rtc != NULL &&
                                    ram[0] == 0xD6u && ram[2] == 0xD6u && ram[3] == 52u &&
                                    rtc[9] == 52u,
                                    "state_writeback_lifecycle_next_game_imports_saved_regions");
    frontend_save_and_unload();
    g_fake_unix_time_available = false;
    free(state_a);
    free(state_b);
    free(state_c);
    free(live_state);
    return 0;

state_writeback_lifecycle_fail:
    retro_deinit();
    g_fake_unix_time_available = false;
    free(state_a);
    free(state_b);
    free(state_c);
    free(live_state);
    return 1;
}

#undef STATE_WRITEBACK_LIFECYCLE_CHECK

int main(int argc, char **argv)
{
    static const struct {
        const char *name;
        int (*run)(void);
    } cases[] = {
        {"unmapped_read", unmapped_read},
        {"halt_frames", halt_frames},
        {"refused_import", refused_import},
        {"rtc_refused", rtc_refused},
        {"content_info", content_info},
        {"load_refusal", load_refusal},
        {"message_fallback", message_fallback},
        {"lockup_continue", lockup_continue},
        {"stop_wake", stop_wake},
        {"stop_wake_unselected", stop_wake_unselected},
        {"stop_wake_at_frame_boundary", stop_wake_at_frame_boundary},
        {"battery_relaunch", battery_relaunch},
        {"rtc_elapsed", rtc_elapsed},
        {"battery_reset", battery_reset},
        {"battery_layout", battery_layout},
        {"battery_copy_failure", battery_copy_failure},
        {"state_replay", state_replay},
        {"state_input", state_input},
        {"state_stop_timing", state_stop_timing},
        {"state_envelope", state_envelope},
        {"state_live_refusal", state_live_refusal},
        {"state_startup", state_startup},
        {"state_publish", state_publish},
        {"state_writeback", state_writeback},
        {"state_writeback_lifecycle", state_writeback_lifecycle},
    };
    if (argc < 2)
        return 2;
    g_info_path = argc > 2 ? argv[2] : NULL;
    for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i) {
        if (strcmp(argv[1], cases[i].name) != 0)
            continue;
        g_case = cases[i].name;
        if (cases[i].run() != 0)
            return 1;
        printf("PASS %s\n", g_case);
        return 0;
    }
    return 2;
}
