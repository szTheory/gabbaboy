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
    bool lockup_reported;
    unsigned buttons;
    uint64_t frame_debt;
    uint64_t silence_carry;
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
    if (frontend_log)
        frontend_log(level, "[GabbaBoy] %s\n", message);
    else
        fprintf(stderr, "[GabbaBoy] %s\n", message);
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

    size_t size = 0;
    uint8_t *battery = NULL;
    if (gbb_battery_size(instance, &size) == GBB_OK) {
        battery = malloc(size);
        if (!battery || gbb_copy_battery(instance, battery, size) != GBB_OK) {
            free(battery);
            gbb_destroy(instance);
            show_message(RETRO_LOG_ERROR, "GabbaBoy ran out of memory while preparing the save area "
                         "[battery buffer]");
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
    case GBB_STOP_STOPPED:
    case GBB_STOP_LOCKUP:
        return false;
    case GBB_STOP_NO_PROGRESS:
        return result->consumed_half_dots == 0 && frames == 0;
    default:
        return true;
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
        if (result.reason == GBB_STOP_STOPPED)
            pad_silence(result.consumed_half_dots, count);
        idle_passes = result.consumed_half_dots == 0 && count == 0 ? idle_passes + 1u : 0u;
        game.stopped = result.reason == GBB_STOP_STOPPED;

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
                char text[MESSAGE_CAPACITY];
                snprintf(text, sizeof(text), "The saved game was not loaded; your save is left untouched and "
                         "this session starts fresh [battery import refused, code %d]", (int)result);
                show_message(RETRO_LOG_WARN, text);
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
        game.silence_carry = 0;
        game.stopped = false;
        game.fatal = false;
        game.lockup_reported = false;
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
