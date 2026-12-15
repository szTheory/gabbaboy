/* SPDX-License-Identifier: MIT */
#include "libretro.h"
#include "gabbaboy/gabbaboy.h"

#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* LONGEST_STEP_TICKS: CALL, the longest SM83 instruction, takes six machine cycles of 8 half-dots. */
enum { WIDTH = 160, HEIGHT = 144, FRAME_TICKS = 140448, LONGEST_STEP_TICKS = 48, AUDIO_CAPACITY = 1024 };

static retro_environment_t environment;
static retro_video_refresh_t video;
static retro_audio_sample_t audio;
static retro_audio_sample_batch_t audio_batch;
static retro_input_poll_t input_poll;
static retro_input_state_t input_state;
static retro_log_printf_t frontend_log;

static struct {
    gbb_instance *instance;
    gbb_profile profile;
    uint8_t *battery;
    size_t battery_size;
    bool import_pending;
    bool import_refused;
    bool stopped;
    bool fatal;
    unsigned buttons;
    uint64_t frame_debt;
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
    char message[256];
    va_list args;
    va_start(args, format);
    vsnprintf(message, sizeof(message), format, args);
    va_end(args);
    if (frontend_log)
        frontend_log(level, "[GabbaBoy] %s\n", message);
    else
        fprintf(stderr, "[GabbaBoy] %s\n", message);
}

static const char *load_error(gbb_error error)
{
    switch (error) {
    case GBB_INVALID_ROM: return "malformed header or header checksum";
    case GBB_ROM_TRUNCATED: return "truncated ROM";
    case GBB_ROM_TOO_LARGE: return "ROM exceeds cartridge limit";
    case GBB_ROM_SIZE_MISMATCH: return "ROM size does not match header";
    case GBB_UNSUPPORTED_CARTRIDGE: return "unsupported cartridge type";
    case GBB_UNSUPPORTED_CARTRIDGE_VARIANT: return "unsupported cartridge wiring";
    case GBB_UNSUPPORTED_ROM_SIZE: return "unsupported ROM size";
    case GBB_UNSUPPORTED_RAM_SIZE: return "unsupported cartridge RAM size";
    case GBB_UNSUPPORTED_EXECUTION_MODE: return "unsupported CGB execution mode";
    case GBB_OUT_OF_MEMORY: return "out of memory";
    default: return "core error";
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
    free(game.battery);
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
        log_message(RETRO_LOG_ERROR, "load refused: no cartridge bytes");
        return false;
    }
    if (!environment || !environment(RETRO_ENVIRONMENT_SET_PIXEL_FORMAT, &pixel_format)) {
        log_message(RETRO_LOG_ERROR, "load refused: frontend did not accept XRGB8888");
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
        log_message(RETRO_LOG_ERROR, "load refused: %s (%d)", load_error(result), (int)result);
        gbb_destroy(instance);
        return false;
    }

    size_t size = 0;
    uint8_t *battery = NULL;
    if (gbb_battery_size(instance, &size) == GBB_OK) {
        battery = malloc(size);
        if (!battery || gbb_copy_battery(instance, battery, size) != GBB_OK) {
            free(battery);
            gbb_destroy(instance);
            log_message(RETRO_LOG_ERROR, "load refused: cannot initialize battery save");
            return false;
        }
    }

    retro_unload_game();
    game.instance = instance;
    game.profile = profile;
    game.battery = battery;
    game.battery_size = size;
    game.import_pending = battery != NULL;
    environment(RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS, (void *)descriptors);
    log_message(RETRO_LOG_INFO, "loaded %s; mapper header $%02X, %zu ROM bytes, %zu save bytes",
                profile == GBB_PROFILE_DMG_CPU_B ? "DMG-CPU-B" : "CGB-CPU-E",
                (unsigned)info.cartridge_type, content->size, size);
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
    if (pressed == game.buttons)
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
        if ((pressed ^ game.buttons) & mask) {
            gbb_input_event_kind kind = pressed & mask ? GBB_INPUT_BUTTON_PRESS : GBB_INPUT_BUTTON_RELEASE;
            events[count++] = (gbb_input_event){clock.last_queued_half_dots, kind, (uint8_t)button};
        }
    }
    gbb_error result = gbb_queue_events(game.instance, events, count);
    if (result == GBB_OK)
        game.buttons = pressed;
    else
        log_message(RETRO_LOG_WARN, "controller input was not admitted (%d)", (int)result);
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

/* Run one video frame of guest time. The core returns early after each HALT, so a single call is only
 * part of a frame; keep calling until the frame's time is used. */
static void run_frame(void)
{
    gbb_audio_frame frames[AUDIO_CAPACITY];
    const uint64_t budget = FRAME_TICKS + game.frame_debt;
    uint64_t used = 0;
    unsigned idle_passes = 0;

    /* Two passes in a row that neither advance time nor return audio end the frame. */
    while (used < budget && idle_passes < 2u) {
        size_t count = 0;
        gbb_run_result result = gbb_run_audio(game.instance, budget - used, frames, AUDIO_CAPACITY, &count);
        used += result.consumed_half_dots;
        send_audio(frames, count);
        idle_passes = result.consumed_half_dots == 0 && count == 0 ? idle_passes + 1u : 0u;
        game.stopped = result.reason == GBB_STOP_STOPPED;
        if (result.reason != GBB_STOP_BUDGET && result.reason != GBB_STOP_HALTED_IDLE &&
            result.reason != GBB_STOP_OUTPUT_FULL && result.reason != GBB_STOP_NO_PROGRESS &&
            !game.stopped) {
            game.fatal = true;
            if (result.reason == GBB_STOP_LOCKUP)
                log_message(RETRO_LOG_ERROR, "CPU lockup at PC=$%04X opcode=$%02X",
                            (unsigned)result.lockup_pc, (unsigned)result.lockup_opcode);
            else
                log_message(RETRO_LOG_ERROR, "emulation stopped: %s (%d)", stop_name(result.reason),
                            (int)result.reason);
            break;
        }
    }

    /* Only the tail of one instruction carries over; a larger shortfall is dropped, not accumulated. */
    const uint64_t left = budget - used;
    game.frame_debt = left <= LONGEST_STEP_TICKS ? left : 0;
}

void retro_run(void)
{
    if (!game.instance)
        return;
    if (input_poll)
        input_poll();
    if (!game.fatal) {
        if (game.import_pending) {
            gbb_error result = gbb_import_battery(game.instance, game.battery, game.battery_size);
            if (result != GBB_OK) {
                game.import_refused = true;
                log_message(RETRO_LOG_WARN, "battery save refused (%d); the save is left untouched and "
                            "this session starts with fresh cartridge RAM", (int)result);
            }
            game.import_pending = false;
        }
        read_joypad();
        run_frame();
        /* A refused save still belongs to the player, so nothing is written over it. */
        if (game.battery && !game.import_refused)
            (void)gbb_copy_battery(game.instance, game.battery, game.battery_size);
        render();
    }
    if (video)
        video(game.pixels, WIDTH, HEIGHT, WIDTH * sizeof(game.pixels[0]));
}

void retro_reset(void)
{
    if (game.instance && gbb_reset(game.instance) == GBB_OK) {
        game.buttons = 0;
        game.frame_debt = 0;
        game.stopped = false;
        game.fatal = false;
        memset(game.pixels, 0, sizeof(game.pixels));
    }
}

void *retro_get_memory_data(unsigned id)
{
    return id == RETRO_MEMORY_SAVE_RAM ? game.battery : NULL;
}

size_t retro_get_memory_size(unsigned id)
{
    return id == RETRO_MEMORY_SAVE_RAM ? game.battery_size : 0;
}

/* State rewind, cheats and special content are outside this preview. */
size_t retro_serialize_size(void) { return 0; }
bool retro_serialize(void *data, size_t len) { (void)data; (void)len; return false; }
bool retro_unserialize(const void *data, size_t len) { (void)data; (void)len; return false; }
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
