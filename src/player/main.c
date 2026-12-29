#include "colour.h"
#include "gbb_accept.h"
#include "input.h"
#include "limitations.h"
#include "presentation.h"
#include "session.h"
#include "slots.h"
#include "gbb_host.h"
#include "audio.h"
#include "script_smoke.h"

#include <stdatomic.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <spawn.h>
#include <signal.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define PLAYER_FRAME_WIDTH 160u
#define PLAYER_FRAME_HEIGHT 144u
#define PLAYER_FRAME_HALF_DOTS UINT64_C(140448)
#define PLAYER_MAX_OPERATION_HALF_DOTS UINT64_C(40)
#define PLAYER_BATTERY_SMOKE_HALF_DOTS UINT64_C(200000)
#define PLAYER_AUDIO_MEASURE_VIDEO_FRAMES UINT64_C(300)
#define PLAYER_AUDIO_MEASURE_SAMPLE_RATE_HZ UINT64_C(48000)
#define PLAYER_AUDIO_SMALL_PARTITION_HALF_DOTS UINT64_C(792)
#define PLAYER_TITLE_SIZE 512u
#define PLAYER_SMOKE_TARGET_PIXEL_X 8u
#define PLAYER_SMOKE_TARGET_PIXEL_Y 8u
#define PLAYER_SMOKE_FRAME_LIMIT 3u

static const uint8_t player_palette_rgba[4][4] = {
    {224, 248, 208, 255}, {136, 192, 112, 255},
    {52, 104, 86, 255}, {8, 24, 32, 255}
};

typedef enum {
    PLAYER_DIALOG_SELECTED = 1,
    PLAYER_DIALOG_CANCELLED,
    PLAYER_DIALOG_FAILED,
    PLAYER_DIALOG_TOO_MANY,
    PLAYER_DIALOG_PATH_TOO_LONG,
    PLAYER_DIALOG_OUT_OF_MEMORY
} player_dialog_result_code;

typedef struct {
    player_dialog_result_code code;
    char path[];
} player_dialog_result;

typedef enum {
    PLAYER_TRANSITION_NONE = 0,
    PLAYER_TRANSITION_QUIT,
    PLAYER_TRANSITION_RESET,
    PLAYER_TRANSITION_REPLACE
} player_transition;

typedef struct {
    SDL_JoystickID id;
    SDL_Gamepad *handle;
} player_gamepad;

typedef struct {
    gbb_instance *machine;
    player_audio *audio;
    player_input_state input;
    player_gamepad gamepads[PLAYER_INPUT_GAMEPAD_CAPACITY];
    SDL_Window *window;
    SDL_Surface *surface;
    SDL_Renderer *renderer;
    SDL_Texture *texture;
    SDL_FRect frame_destination;
    char *current_rom_path;
    char *pending_rom_path;
    player_save_identity save_identity;
    player_save_cadence save_cadence;
    int save_lock_fd;
    char status[192];
    char save_status[192];
    char save_error[128];
    /* D-25: the slot message of the last slot key. While save_status_active is set, the title shows
     * `<save_status> · <slot_message>`; any later set_status clears it. */
    char slot_message[128];
    player_slot_store slots;   /* D-21: the numbered save-state slots of the loaded ROM */
    bool slots_ready;          /* false when the pref directory or ROM could not back a store */
    unsigned selected_slot;    /* 1..9; starts at 1 on every ROM load and is not persisted */
    Uint32 dialog_event_type;
    uint64_t displayed_generation;
    atomic_bool dialog_callback_done;
    atomic_bool dialog_delivery_failed;
    bool running;
    bool needs_redraw;
    bool suppress_frame;
    bool window_focused;
    bool user_paused;
    bool dialog_pending;
    bool dialog_was_paused;
    bool quit_after_dialog;
    bool save_flush_failed;
    bool save_status_active;
    bool save_retry_required;
    bool skip_final_save;
    bool transition_was_paused;
    bool lockup_reported;      /* the CPU is locked: one stderr line and a title notice until reset or replaced */
    /* D-21: only the battery smoke modes can pin the clock, through argv. */
    bool clock_override;
    int64_t clock_override_unix;
    player_transition pending_transition;
    player_model player_model;  /* D-26: --model; default dmg */
    uint8_t last_rgba[160u * 144u * 4u];  /* last uploaded CGB frame, for --smoke-colour */
} player;

extern char **environ;

static void set_status(player *app, const char *status);
static void update_window_title(player *app);
static void slots_attach(player *app, gbb_profile profile);
static void catch_up_on_open(const player *app, gbb_instance *machine,
                             player_save_identity *identity, bool battery_loaded,
                             char *in_out_status, size_t status_capacity);
static bool attempt_battery_save(player *app, bool show_saved_status);
static void request_quit(player *app);
static void begin_transition(player *app, player_transition transition,
                             const char *replacement_path);
static void destroy_player(player *app);

static bool read_measurement_rom(const char *rom_path, uint8_t rom[32768]) {
    FILE *file = fopen(rom_path, "rb");
    if (file == NULL) return false;
    const bool sized = fseek(file, 0L, SEEK_END) == 0 && ftell(file) == 32768L &&
        fseek(file, 0L, SEEK_SET) == 0;
    const bool read = sized && fread(rom, 1u, 32768u, file) == 32768u;
    const bool closed = fclose(file) == 0;
    return read && closed;
}

static gbb_instance *create_authored_audio_guest(const char *rom_path) {
    uint8_t rom[32768];
    if (rom_path == NULL || !read_measurement_rom(rom_path, rom)) {
        fputs("Could not read the 32 KiB project-owned audio workload fixture\n",
              stderr);
        return NULL;
    }
    static const uint8_t program[] = {
        0x3Eu, 0x80u, 0xEAu, 0x26u, 0xFFu, /* NR52: power on */
        0x3Eu, 0x77u, 0xEAu, 0x24u, 0xFFu, /* NR50: full left/right level */
        0x3Eu, 0x11u, 0xEAu, 0x25u, 0xFFu, /* NR51: route pulse one to both */
        0x3Eu, 0xF0u, 0xEAu, 0x12u, 0xFFu, /* NR12: pulse DAC/envelope */
        0x3Eu, 0x80u, 0xEAu, 0x11u, 0xFFu, /* NR11: duty and length */
        0x3Eu, 0xF0u, 0xEAu, 0x13u, 0xFFu, /* NR13: frequency low */
        0x3Eu, 0x87u, 0xEAu, 0x14u, 0xFFu, /* NR14: trigger and frequency */
        0x18u, 0xFEu
    };
    memcpy(rom + 0x100u, program, sizeof(program));
    uint8_t checksum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i)
        checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14Du] = checksum;
    gbb_instance *machine = NULL;
    /* Authored DMG audio guest: explicit DMG by design (D-26 as amended; not a session site). */
    if (gbb_create(GBB_PROFILE_DMG_CPU_B, &machine) != GBB_OK ||
        machine == NULL || gbb_load_rom(machine, rom, sizeof(rom)) != GBB_OK) {
        gbb_destroy(machine);
        fputs("Could not load the authored pulse audio workload\n", stderr);
        return NULL;
    }
    return machine;
}

static bool run_pulse_audio_smoke(player *app, const char *rom_path) {
    gbb_instance *machine = create_authored_audio_guest(rom_path);
    if (machine == NULL) return false;
    gbb_audio_frame frames[512];
    uint64_t elapsed = 0u;
    uint64_t produced = 0u;
    uint64_t nonzero = 0u;
    uint64_t submitted = 0u;
    const uint64_t target = PLAYER_FRAME_HALF_DOTS;
    while (elapsed < target) {
        size_t count = 0u;
        const uint64_t remain = target - elapsed;
        const gbb_run_result result = gbb_run_audio(machine,
            remain + PLAYER_MAX_OPERATION_HALF_DOTS, frames, 512u, &count);
        elapsed += result.consumed_half_dots;
        produced += count;
        for (size_t i = 0u; i < count; ++i)
            if (frames[i].left != 0 || frames[i].right != 0) ++nonzero;
        if (count != 0u && app->audio != NULL) {
            if (!player_audio_submit(app->audio, frames, (unsigned)count)) {
                fputs("Authored pulse PCM could not enter the player ring\n", stderr);
                gbb_destroy(machine);
                return false;
            }
            submitted += count;
        }
        if (result.reason != GBB_STOP_BUDGET && result.reason != GBB_STOP_OUTPUT_FULL) {
            fprintf(stderr, "Pulse smoke guest stopped with reason %d\n", (int)result.reason);
            gbb_destroy(machine);
            return false;
        }
        if (result.consumed_half_dots == 0u && count == 0u) {
            fputs("Pulse smoke guest made no progress\n", stderr);
            gbb_destroy(machine);
            return false;
        }
    }
    gbb_destroy(machine);
    if (produced == 0u || nonzero == 0u ||
        (app->audio != NULL && submitted == 0u)) {
        fputs("Authored pulse guest did not produce nonzero PCM for the SDL adapter\n", stderr);
        return false;
    }
    printf("audio smoke: guest_frames=%llu nonzero_frames=%llu submitted_frames=%llu sink=%s unavailable_discard_frames=%llu underflow_frames=%llu backpressure_events=%llu high_water_frames=%u queued_input_bytes=%llu\n",
        (unsigned long long)produced, (unsigned long long)nonzero,
        (unsigned long long)submitted,
        player_audio_available(app->audio) ? "sdl" : "unavailable",
        (unsigned long long)player_audio_unavailable_frames(app->audio),
        (unsigned long long)(app->audio != NULL ? player_audio_underflow(app->audio) : 0u),
        (unsigned long long)(app->audio != NULL ? player_audio_backpressure_events(app->audio) : 0u),
        app->audio != NULL ? player_audio_high_water(app->audio) : 0u,
        (unsigned long long)player_audio_queued_input_bytes(app->audio));
    return true;
}

static bool write_pcm_s16le(const gbb_audio_frame *frames, size_t count) {
    uint8_t bytes[512u * sizeof(gbb_audio_frame)];
    if (count > 512u) return false;
    for (size_t i = 0u; i < count; ++i) {
        const uint16_t left = (uint16_t)frames[i].left;
        const uint16_t right = (uint16_t)frames[i].right;
        bytes[i * 4u] = (uint8_t)(left & 0xFFu);
        bytes[i * 4u + 1u] = (uint8_t)(left >> 8u);
        bytes[i * 4u + 2u] = (uint8_t)(right & 0xFFu);
        bytes[i * 4u + 3u] = (uint8_t)(right >> 8u);
    }
    return fwrite(bytes, sizeof(bytes[0]), count * sizeof(gbb_audio_frame), stdout) ==
        count * sizeof(gbb_audio_frame);
}

static bool run_audio_measure(const char *partition, const char *rom_path) {
    const char *driver = SDL_GetCurrentAudioDriver();
    if (driver == NULL || strcmp(driver, "dummy") != 0) {
        fprintf(stderr, "Audio measurement requires SDL_AUDIO_DRIVER=dummy; got %s\n",
                driver == NULL ? "<none>" : driver);
        return false;
    }
    const uint64_t partition_half_dots = strcmp(partition, "frame") == 0
        ? PLAYER_FRAME_HALF_DOTS
        : strcmp(partition, "792") == 0
            ? PLAYER_AUDIO_SMALL_PARTITION_HALF_DOTS : 0u;
    if (partition_half_dots == 0u) {
        fputs("Audio measurement partition must be 'frame' or '792'\n", stderr);
        return false;
    }
    player_audio *audio = player_audio_create();
    gbb_instance *machine = create_authored_audio_guest(rom_path);
    if (audio == NULL || !player_audio_available(audio) || machine == NULL) {
        fputs("Audio measurement could not open the SDL dummy stream or load its guest\n",
              stderr);
        player_audio_destroy(audio);
        gbb_destroy(machine);
        return false;
    }

    const uint64_t target_half_dots =
        PLAYER_FRAME_HALF_DOTS * PLAYER_AUDIO_MEASURE_VIDEO_FRAMES;
    const uint64_t target_sample_count =
        target_half_dots * PLAYER_AUDIO_MEASURE_SAMPLE_RATE_HZ /
        UINT64_C(8388608);
    uint64_t elapsed_half_dots = 0u;
    uint64_t sample_count = 0u;
    bool passed = true;
    while (elapsed_half_dots < target_half_dots) {
        unsigned capacity = player_audio_capacity(audio);
        if (capacity == 0u) {
            player_audio_note_backpressure(audio);
            SDL_Delay(1u);
            continue;
        }
        if (capacity > 512u) capacity = 512u;
        const uint64_t remaining = target_half_dots - elapsed_half_dots;
        uint64_t budget = partition_half_dots;
        if (budget > remaining) budget = remaining + PLAYER_MAX_OPERATION_HALF_DOTS;
        gbb_audio_frame frames[512];
        size_t count = 0u;
        const gbb_run_result result = gbb_run_audio(machine, budget, frames,
                                                     capacity, &count);
        size_t output_count = count;
        if (sample_count >= target_sample_count) {
            output_count = 0u;
        } else if (output_count > target_sample_count - sample_count) {
            output_count = (size_t)(target_sample_count - sample_count);
        }
        if (output_count != 0u) {
            if (!write_pcm_s16le(frames, output_count) ||
                !player_audio_submit(audio, frames, (unsigned)output_count)) {
                fputs("Audio measurement could not preserve and submit every PCM frame\n",
                      stderr);
                passed = false;
                break;
            }
            sample_count += output_count;
        }
        if ((result.reason != GBB_STOP_BUDGET &&
             result.reason != GBB_STOP_OUTPUT_FULL) ||
            result.consumed_half_dots > budget ||
            (result.consumed_half_dots == 0u && count == 0u)) {
            fprintf(stderr, "Audio measurement guest stopped without bounded progress (reason=%d)\n",
                    (int)result.reason);
            passed = false;
            break;
        }
        if (result.consumed_half_dots > UINT64_MAX - elapsed_half_dots) {
            fputs("Audio measurement guest timeline overflowed\n", stderr);
            passed = false;
            break;
        }
        elapsed_half_dots += result.consumed_half_dots;
    }

    if (passed && (elapsed_half_dots < target_half_dots ||
        elapsed_half_dots - target_half_dots > PLAYER_MAX_OPERATION_HALF_DOTS ||
        sample_count != target_sample_count || fflush(stdout) != 0)) {
        fputs("Audio measurement did not finish within its declared timeline or exact PCM count\n",
              stderr);
        passed = false;
    }
    if (passed) {
        const uint64_t queued_input_bytes = player_audio_queued_input_bytes(audio);
        if (!player_audio_clear(audio)) {
            fputs("Audio measurement could not quiesce and count its final host backlog\n",
                  stderr);
            passed = false;
        } else {
            const uint64_t flushed_bytes = (uint64_t)player_audio_flushed_bytes(audio);
            const uint64_t unavailable_frames =
                (uint64_t)player_audio_unavailable_frames(audio);
            const uint64_t stream_write_failures =
                (uint64_t)player_audio_sink_failures(audio);
            const uint64_t stream_write_failure_pcm_bytes =
                (uint64_t)player_audio_sink_failure_pcm_bytes(audio);
            const uint64_t unavailable_bytes = unavailable_frames >
                UINT64_MAX / sizeof(gbb_audio_frame)
                ? UINT64_MAX
                : unavailable_frames * sizeof(gbb_audio_frame);
            const uint64_t discard_bytes = UINT64_MAX - flushed_bytes <
                unavailable_bytes ? UINT64_MAX : flushed_bytes + unavailable_bytes;
            fprintf(stderr,
                "audio_measure model=DMG-CPU-B workload=authored-pulse-control-loop-v1 driver=dummy duration_video_frames=%llu duration_half_dots=%llu elapsed_half_dots=%llu sample_rate_hz=48000 pcm_format=s16le_stereo sample_count=%llu ring_target_frames=%u ring_ceiling_frames=%u ring_high_water_frames=%u app_pcm_underflow_frames=%llu app_pcm_underflow_events=%llu producer_backpressure_events=%llu intentionally_discarded_host_frames=%llu intentionally_discarded_host_partial_bytes=%llu audio_stream_write_failures=%llu audio_stream_write_failure_pcm_bytes=%llu sdl_queued_input_bytes=%llu\n",
                (unsigned long long)PLAYER_AUDIO_MEASURE_VIDEO_FRAMES,
                (unsigned long long)target_half_dots,
                (unsigned long long)elapsed_half_dots,
                (unsigned long long)sample_count,
                player_audio_target_frames(), player_audio_ring_ceiling_frames(),
                player_audio_high_water(audio),
                (unsigned long long)player_audio_underflow(audio),
                (unsigned long long)player_audio_underflow_events(audio),
                (unsigned long long)player_audio_backpressure_events(audio),
                (unsigned long long)(discard_bytes / sizeof(gbb_audio_frame)),
                (unsigned long long)(discard_bytes % sizeof(gbb_audio_frame)),
                (unsigned long long)stream_write_failures,
                (unsigned long long)stream_write_failure_pcm_bytes,
                (unsigned long long)queued_input_bytes);
            if (stream_write_failures != 0u ||
                stream_write_failure_pcm_bytes != 0u) {
                fputs("Audio measurement observed rejected SDL stream writes\n",
                      stderr);
                passed = false;
            }
        }
    }
    gbb_destroy(machine);
    player_audio_destroy(audio);
    return passed;
}

static void report_default_audio_device(void) {
    const char *driver = SDL_GetCurrentAudioDriver();
    player_audio *audio = player_audio_create();
    printf("default_audio_device=%s driver=%s\n",
           player_audio_available(audio) ? "available" : "unavailable",
           driver == NULL ? "<none>" : driver);
    player_audio_destroy(audio);
}

static void print_player_help(void) {
    fputs(
        "GabbaBoy is a bootless DMG-CPU-B software preview.\n\n"
        "Controls: Command-O opens a ROM; Command-Q quits; arrows move; Z/X are A/B; "
        "Return/Right Shift are Start/Select; Space pauses; R resets; "
        "S saves or retries a failed background save; F1 opens help.\n"
        "Gamepad: D-pad moves; bottom/South maps to A, right/East maps to B; "
        "Start/Back map to Start/Select.\n"
        "Volume: [ and ] change host gain in 10% steps; default 100%, range 0%-200%.\n\n"
        "The window title keeps the current gain visible alongside run/pause and audio status.\n\n"
        "Audio output is 48 kHz signed 16-bit interleaved stereo. The optional SDL3 player "
        "uses a bounded queue. If no device opens, PCM is discarded and counted while the "
        "guest keeps its host-paced timeline. Pause/focus cleanup and device recovery clear "
        "host backlog; reset and successful ROM replacement clear it after save transitions.\n\n"
        "If reset, ROM replacement, or quit is blocked by a failed save, R retries; "
        "C continues without saving; Escape cancels.\n\n"
        "Evidence: the APU is a deterministic DMG-CPU-B digital software model (the DMG APU model also serves the CGB profile). CGB/VIN, "
        "physical or revision-specific hardware behavior, and listening quality are not "
        "qualified. SDL queued-input bytes are not latency; application PCM underflow is "
        "not hardware starvation.\n\n"
        "Model: an optional leading --model auto|dmg|cgb picks the machine (default dmg). auto runs a ROM whose header declares CGB support on the CGB profile and any other ROM on the DMG profile; cgb runs every ROM on the CGB profile, where a DMG-only ROM uses the core's default compatibility palette (the player has no palette option); a PGB header is rejected. Colour frames are shown as the guest wrote them, with no colour correction.\n\n"
        "Models: the player runs DMG and CGB software with --model auto|dmg|cgb (default dmg).\n"
        "Video: DMG software on the CGB profile uses the core's fixed compatibility palette; there is no palette flag or colour correction.\n"
        "Audio: CGB-profile audio uses the DMG APU model.\n"
        "Speed: CGB double speed is implemented.\n"
        "Transfers: GDMA and HBlank DMA run on the selected bootless CGB-CPU-E software model.\n"
        "Limits:\n"
        "  Timing: CGB mode-3 timing is not claimed.\n"
        "  Hardware: physical CGB-E remains UNKNOWN/POLICY.\n"
        "  Compatibility: General game compatibility is not claimed.\n\n"
        "Developer diagnostics: --audio-dummy-smoke checks SDL dummy open/stream/close/recovery; "
        "--audio-measure frame|792 demo-rom emits bounded PCM for the scripted receipt; "
        "--audio-device-status reports default-device availability without playing a workload; "
        "--smoke-colour rom renders a CGB ROM headless and prints one smoke_colour line; "
        "--smoke-package invalid-rom --input-script script rom replays a gbinput 1 script through "
        "the keyboard input path and prints one smoke_report line (exit 0 only on a pass).\n",
        stdout);
}

static bool run_audio_dummy_smoke(void) {
    const char *driver = SDL_GetCurrentAudioDriver();
    if (driver == NULL || strcmp(driver, "dummy") != 0) {
        fprintf(stderr, "Expected SDL dummy audio backend, got: %s\n",
                driver == NULL ? "<none>" : driver);
        return false;
    }
    player_audio *audio = player_audio_create();
    if (audio == NULL || !player_audio_available(audio)) {
        fputs("Could not open SDL dummy audio stream\n", stderr);
        player_audio_destroy(audio);
        return false;
    }
    gbb_audio_frame frames[8];
    for (unsigned i = 0; i < 8u; ++i)
        frames[i] = (gbb_audio_frame){(int16_t)(i + 1u), (int16_t)-(int)(i + 1u)};
    if (!player_audio_submit(audio, frames, 8u)) {
        fputs("Could not stream PCM to SDL dummy audio\n", stderr);
        player_audio_destroy(audio);
        return false;
    }
    SDL_Delay(10);
    if (!player_audio_handle_device_event(audio,
            SDL_EVENT_AUDIO_DEVICE_REMOVED, 1u, false) ||
        !player_audio_handle_device_event(audio,
            SDL_EVENT_AUDIO_DEVICE_ADDED, 1u, false) ||
        !player_audio_available(audio) ||
        !player_audio_submit(audio, frames, 8u)) {
        fputs("SDL dummy audio device event recovery failed\n", stderr);
        player_audio_destroy(audio);
        return false;
    }
    SDL_Delay(10);
    player_audio_destroy(audio);

    audio = player_audio_create();
    if (audio == NULL || !player_audio_available(audio)) {
        fputs("Could not reopen SDL dummy audio stream after close\n", stderr);
        player_audio_destroy(audio);
        return false;
    }
    player_audio_destroy(audio);
    printf("audio dummy smoke passed: driver=%s open/stream/close/recovery\n", driver);
    return true;
}

static char *duplicate_path(const char *path) {
    const size_t length = strlen(path);
    if (length == SIZE_MAX) return NULL;
    char *copy = malloc(length + 1u);
    if (copy != NULL) memcpy(copy, path, length + 1u);
    return copy;
}

static char *packaged_fixture_path(const char *relative_path) {
    const char *base_path = SDL_GetBasePath();
    if (base_path == NULL) return NULL;
    const size_t base_length = strlen(base_path);
    const bool has_separator = base_length > 0u &&
        (base_path[base_length - 1u] == '/' || base_path[base_length - 1u] == '\\');
    const size_t relative_length = strlen(relative_path);
    const size_t separator_length = has_separator ? 0u : 1u;
    if (base_length > SIZE_MAX - separator_length - relative_length - 1u) return NULL;
    char *candidate = malloc(base_length + separator_length + relative_length + 1u);
    if (candidate == NULL) return NULL;
    memcpy(candidate, base_path, base_length);
    size_t offset = base_length;
    if (!has_separator) candidate[offset++] = '/';
    memcpy(candidate + offset, relative_path, relative_length + 1u);
    FILE *rom = fopen(candidate, "rb");
    if (rom == NULL) {
        free(candidate);
        return NULL;
    }
    fclose(rom);
    return candidate;
}

static char *packaged_demo_rom_path(void) {
    return packaged_fixture_path(
        "../share/gabbaboy/fixtures/visible-demo/demo.gb");
}

static char *packaged_battery_rom_path(void) {
    return packaged_fixture_path(
        "../share/gabbaboy/fixtures/mbc1-continuation/continuation.gb");
}

static char *resolve_demo_rom_path(const char *requested_path,
                                   bool require_packaged_path) {
    if (requested_path != NULL) return duplicate_path(requested_path);
    char *packaged_path = packaged_demo_rom_path();
    if (packaged_path != NULL || require_packaged_path) return packaged_path;
    return duplicate_path(GABBABOY_PLAYER_DEMO_ROM);
}

static const char cgb_only_note[] =
    "CGB-only ROM on the DMG model (--model cgb to run it in colour)";

static bool create_machine(player *app, const char *demo_rom_path) {
    char error[192];
    gbb_profile profile;
    uint32_t info_flags = 0u;
    if (!player_session_probe_profile(demo_rom_path, app->player_model, &profile,
                                      &info_flags, error, sizeof(error))) {
        fprintf(stderr, "Could not load the owned demo ROM: %s\n", error);
        return false;
    }
    if (gbb_create(profile, &app->machine) != GBB_OK) {
        fputs("Could not create the machine\n", stderr);
        return false;
    }
    if (!player_session_replace_rom(app->machine, &app->current_rom_path,
                                    demo_rom_path, &app->save_identity,
                                    error, sizeof(error))) {
        fprintf(stderr, "Could not load the owned demo ROM: %s\n", error);
        return false;
    }
    const player_session_lock_result lock_result = player_session_lock_battery(
        &app->save_identity, &app->save_lock_fd, error, sizeof(error));
    if (lock_result != PLAYER_SESSION_LOCK_ACQUIRED) {
        fprintf(stderr, "Could not open the selected battery session: %s\n", error);
        return false;
    }
    const bool battery_loaded = player_session_load_battery(
        app->machine, &app->save_identity, error, sizeof(error));
    if (!battery_loaded) {
        set_status(app, error);
        fprintf(stderr, "Battery save warning: %s\n", error);
    } else if (app->save_identity.battery_backed) {
        set_status(app, "Battery RAM loaded; changes are in memory until saved");
    } else if ((info_flags & GBB_INFO_CGB_ONLY_ON_DMG) != 0u) {
        /* Same precedence as replace_session_rom: the note never hides a battery or error line. */
        set_status(app, cgb_only_note);
    } else {
        set_status(app, "Ready");
    }
    /* D-22: before the first guest instruction; a rejected-save warning keeps
     * precedence over the clock line. */
    char catch_up[192];
    catch_up_on_open(app, app->machine, &app->save_identity, battery_loaded,
                     catch_up, sizeof(catch_up));
    if (catch_up[0] != '\0') {
        set_status(app, catch_up);
        fprintf(stderr, "%s\n", catch_up);
    }
    uint64_t generation = 0u;
    if (app->save_identity.battery_backed &&
        gbb_battery_generation(app->machine, &generation) != GBB_OK)
        generation = app->save_identity.saved_generation;
    player_save_cadence_reset(&app->save_cadence, generation);
    slots_attach(app, profile);
    return true;
}

static bool create_video(player *app, bool hidden) {
    if (hidden) {
        app->surface = SDL_CreateSurface((int)(PLAYER_FRAME_WIDTH * 2u),
                                         (int)(PLAYER_FRAME_HEIGHT * 2u),
                                         SDL_PIXELFORMAT_RGBA32);
        if (app->surface == NULL) {
            fprintf(stderr, "SDL_CreateSurface: %s\n", SDL_GetError());
            return false;
        }
        app->renderer = SDL_CreateSoftwareRenderer(app->surface);
        if (app->renderer == NULL) {
            fprintf(stderr, "SDL_CreateSoftwareRenderer: %s\n", SDL_GetError());
            return false;
        }
    } else {
        app->window = SDL_CreateWindow("GabbaBoy — DMG preview",
                                       (int)(PLAYER_FRAME_WIDTH * 3u),
                                       (int)(PLAYER_FRAME_HEIGHT * 3u),
                                       SDL_WINDOW_HIGH_PIXEL_DENSITY);
        if (app->window == NULL) {
            fprintf(stderr, "SDL_CreateWindow: %s\n", SDL_GetError());
            return false;
        }
        if (!SDL_SetWindowMinimumSize(app->window, (int)PLAYER_FRAME_WIDTH,
                                      (int)PLAYER_FRAME_HEIGHT)) {
            fprintf(stderr, "SDL_SetWindowMinimumSize: %s\n", SDL_GetError());
            return false;
        }
        app->renderer = SDL_CreateRenderer(app->window, NULL);
        if (app->renderer == NULL) {
            fprintf(stderr, "SDL_CreateRenderer: %s\n", SDL_GetError());
            return false;
        }
    }
    if (!SDL_SetRenderLogicalPresentation(app->renderer,
            (int)PLAYER_FRAME_WIDTH, (int)PLAYER_FRAME_HEIGHT,
            SDL_LOGICAL_PRESENTATION_INTEGER_SCALE)) {
        fprintf(stderr, "SDL_SetRenderLogicalPresentation: %s\n", SDL_GetError());
        return false;
    }
    app->texture = SDL_CreateTexture(app->renderer, SDL_PIXELFORMAT_RGBA32,
                                     SDL_TEXTUREACCESS_STREAMING,
                                     (int)PLAYER_FRAME_WIDTH,
                                     (int)PLAYER_FRAME_HEIGHT);
    if (app->texture == NULL) {
        fprintf(stderr, "SDL_CreateTexture: %s\n", SDL_GetError());
        return false;
    }
    if (!SDL_SetTextureScaleMode(app->texture, SDL_SCALEMODE_NEAREST)) {
        fprintf(stderr, "SDL_SetTextureScaleMode: %s\n", SDL_GetError());
        return false;
    }
    return true;
}

/* The libretro adapter's fatal_reason rule, copied: a pass that returns only part of a frame is normal. The core
 * returns after each HALT and when a STOP begins, and a locked CPU still consumes its budget. Only a machine that
 * is in an invalid state, or cannot advance and produced nothing, ends the session. */
static bool advance_reason_is_fatal(const gbb_run_result *result, size_t frames) {
    switch (result->reason) {
    case GBB_STOP_BUDGET:
    case GBB_STOP_HALTED_IDLE:
    case GBB_STOP_OUTPUT_FULL:
    case GBB_STOP_FRAME_COMPLETE:
    case GBB_STOP_STOPPED:
    case GBB_STOP_LOCKUP:
        return false;
    case GBB_STOP_NO_PROGRESS:
        return result->consumed_half_dots == 0u && frames == 0u;
    default:
        return true;
    }
}

static bool advance_to(player *app, uint64_t target_half_dots, bool finish_target) {
    while (app->input.guest_cursor_half_dots < target_half_dots) {
        const uint64_t remaining =
            target_half_dots - app->input.guest_cursor_half_dots;
        const uint64_t budget = finish_target &&
            remaining <= UINT64_MAX - PLAYER_MAX_OPERATION_HALF_DOTS
            ? remaining + PLAYER_MAX_OPERATION_HALF_DOTS : remaining;
        gbb_run_result result;
        size_t count = 0u;
        if (app->audio != NULL) {
            gbb_audio_frame frames[512];
            unsigned capacity = player_audio_capacity(app->audio);
            if (capacity > 512u) capacity = 512u;
            if (capacity == 0u) {
                player_audio_note_backpressure(app->audio);
                return !finish_target;
            }
            result = gbb_run_audio(app->machine, budget, frames, capacity, &count);
            if (count != 0u && !player_audio_submit(app->audio, frames, (unsigned)count)) {
                fputs("Audio producer capacity changed before publication\n", stderr);
                return false;
            }
        } else {
            result = gbb_run(app->machine, budget, NULL, 0);
        }
        if (result.consumed_half_dots >
            UINT64_MAX - app->input.guest_cursor_half_dots) {
            fputs("Guest timeline overflow\n", stderr);
            return false;
        }
        player_input_reconcile(&app->input,
            app->input.guest_cursor_half_dots + result.consumed_half_dots);
        if (advance_reason_is_fatal(&result, count)) {
            fprintf(stderr, "Guest stopped at half-dot %llu (reason %d)\n",
                    (unsigned long long)app->input.guest_cursor_half_dots,
                    (int)result.reason);
            return false;
        }
        if (result.reason == GBB_STOP_LOCKUP && !app->lockup_reported) {
            app->lockup_reported = true;
            fprintf(stderr, "The game's processor locked up [illegal opcode $%02X at PC $%04X]\n",
                    (unsigned)result.lockup_opcode, (unsigned)result.lockup_pc);
            update_window_title(app);
        }
        if (result.consumed_half_dots == 0) return !finish_target || result.reason == GBB_STOP_OUTPUT_FULL;
    }
    return true;
}

static bool update_frame_cgb(player *app, bool required) {
    uint16_t pixels[PLAYER_FRAME_WIDTH * PLAYER_FRAME_HEIGHT];
    gbb_frame_info info;
    const gbb_error result = gbb_copy_frame_rgb555(app->machine, pixels, sizeof(pixels),
                                                   PLAYER_FRAME_WIDTH * 2u, &info);
    if (result == GBB_FRAME_NOT_READY && !required) return true;
    if (result != GBB_OK) {
        fprintf(stderr, "Could not copy completed colour frame (error %d)\n", (int)result);
        return false;
    }
    if (info.generation == app->displayed_generation) return true;

    /* D-27: expand each 5-bit channel; no colour correction. */
    uint8_t rgba[PLAYER_FRAME_WIDTH * PLAYER_FRAME_HEIGHT * 4u];
    player_rgb555_frame_to_rgba(pixels, PLAYER_FRAME_WIDTH * 2u, rgba);
    if (!SDL_UpdateTexture(app->texture, NULL, rgba,
                           (int)(PLAYER_FRAME_WIDTH * 4u))) {
        fprintf(stderr, "SDL_UpdateTexture: %s\n", SDL_GetError());
        return false;
    }
    memcpy(app->last_rgba, rgba, sizeof(rgba));
    app->displayed_generation = info.generation;
    app->needs_redraw = true;
    return true;
}

static bool update_frame(player *app, bool required) {
    gbb_info machine_info;
    memset(&machine_info, 0, sizeof(machine_info));
    machine_info.struct_size = GBB_INFO_SIZE_V1;
    if (gbb_get_info(app->machine, &machine_info) != GBB_OK) {
        fputs("Could not read the machine profile\n", stderr);
        return false;
    }
    /* The profile comes from the machine, never from the flag (D-27). */
    if (machine_info.profile == GBB_PROFILE_CGB_CPU_E)
        return update_frame_cgb(app, required);
    uint8_t shades[PLAYER_FRAME_WIDTH * PLAYER_FRAME_HEIGHT];
    gbb_frame_info info;
    const gbb_error result = gbb_copy_frame(app->machine, shades, sizeof(shades),
                                            PLAYER_FRAME_WIDTH, &info);
    if (result == GBB_FRAME_NOT_READY && !required) return true;
    if (result != GBB_OK) {
        fprintf(stderr, "Could not copy completed frame (error %d)\n", (int)result);
        return false;
    }
    if (info.generation == app->displayed_generation) return true;

    uint8_t rgba[PLAYER_FRAME_WIDTH * PLAYER_FRAME_HEIGHT * 4u];
    for (size_t i = 0; i < sizeof(shades); ++i) {
        const unsigned shade = shades[i];
        if (shade > 3u) {
            fputs("Core returned a shade index outside [0,3]\n", stderr);
            return false;
        }
        memcpy(rgba + i * 4u, player_palette_rgba[shade], 4u);
    }
    if (!SDL_UpdateTexture(app->texture, NULL, rgba,
                           (int)(PLAYER_FRAME_WIDTH * 4u))) {
        fprintf(stderr, "SDL_UpdateTexture: %s\n", SDL_GetError());
        return false;
    }
    app->displayed_generation = info.generation;
    app->needs_redraw = true;
    return true;
}

static void recover_input_after_dialog(player *app);

static const char *rom_basename(const char *path) {
    if (path == NULL) return "(none)";
    const char *base = path;
    for (const char *cursor = path; *cursor != '\0'; ++cursor)
        if (*cursor == '/' || *cursor == '\\') base = cursor + 1;
    return base;
}

static size_t utf8_prefix(const char *text, size_t maximum) {
    size_t length = 0;
    while (length < maximum && text[length] != '\0') ++length;
    if (text[length] != '\0')
        while (length > 0 && ((unsigned char)text[length] & 0xc0u) == 0x80u)
            --length;
    return length;
}

static const char *machine_model_token(const player *app) {
    gbb_info info;
    memset(&info, 0, sizeof(info));
    info.struct_size = GBB_INFO_SIZE_V1;
    if (app->machine == NULL || gbb_get_info(app->machine, &info) != GBB_OK)
        return player_model_token(GBB_MODE_NONE);
    return player_model_token(info.mode);
}

/* The status shown in the title and the help dialog. While a battery-save failure is active it wins, and a
 * slot message is appended to it (D-25) instead of being hidden behind it. U+00B7 is a UTF-8 byte escape. */
static void format_status_text(const player *app, char *out, size_t capacity) {
    if (app->save_status_active) {
        if (app->slot_message[0] != '\0')
            (void)snprintf(out, capacity, "%s \xc2\xb7 %s", app->save_status, app->slot_message);
        else
            (void)snprintf(out, capacity, "%s", app->save_status);
    } else {
        (void)snprintf(out, capacity, "%s", app->status[0] == '\0' ? "Ready" : app->status);
    }
}

static void format_window_title(const player *app, char *title, size_t title_size) {
    const char *base = rom_basename(app->current_rom_path);
    char short_name[160];
    const size_t base_length = utf8_prefix(base, sizeof(short_name) - 1u);
    memcpy(short_name, base, base_length);
    short_name[base_length] = '\0';
    char status_text[sizeof(app->save_status) + sizeof(app->slot_message) + 8u];
    format_status_text(app, status_text, sizeof(status_text));
    /* A locked CPU freezes the picture and a player started from the Finder shows no stderr. The title leads with
     * the notice, so a narrow window cannot cut it off and a later status line cannot replace it. */
    (void)snprintf(title, title_size,
        "GabbaBoy | %s%s | %s | %s | Gain %u%% | %s | \xe2\x8c\x98O Open, \xe2\x8c\x98Q Quit, F1 Help | %s",
        app->lockup_reported ? "Game locked up, press R to reset | " : "",
        short_name, machine_model_token(app),
        app->lockup_reported ? "Locked up" : app->user_paused || app->input.paused ? "Paused" : "Running",
        (unsigned)(player_audio_gain(app->audio) * 100.0f),
        status_text,
        player_audio_available(app->audio) ? "Audio ready" : "Audio unavailable");
}

static void update_window_title(player *app) {
    if (app->window == NULL) return;
    char title[PLAYER_TITLE_SIZE];
    format_window_title(app, title, sizeof(title));
    (void)SDL_SetWindowTitle(app->window, title);
}

static void set_status(player *app, const char *status) {
    (void)snprintf(app->status, sizeof(app->status), "%s", status);
    app->slot_message[0] = '\0';
    update_window_title(app);
}

/* The help dialog text (D-29). Returns the snprintf result, so a caller can tell a truncated message from one
 * that fits in `capacity`. */
static int format_help_message(const player *app, char *out, size_t capacity) {
    char status_text[sizeof(app->save_status) + sizeof(app->slot_message) + 8u];
    format_status_text(app, status_text, sizeof(status_text));
    return snprintf(out, capacity,
        "Current ROM: %s\n\n"
        "Open ROM: Command-O\nQuit: Command-Q\n"
        "D-pad: arrow keys\nA / B: Z / X\nStart / Select: Return / Right Shift\n"
        "Gamepad: D-pad moves; bottom/South maps to A, right/East maps to B; "
        "Start/Back map to Start/Select.\n"
        "Pause / resume: Space\nVolume down / up: [ / ]\n"
        "Reset current ROM: R\nSave battery RAM now / retry a failed background save: S\n"
        "Select state slot: 1-9\nSave state to slot: Command-S\nLoad state from slot: Command-L\n"
        "Undo last load: Command-Z\n"
        "Saving replaces the slot. Loading also replaces the game's battery save; ⌘Z undoes the last load.\n"
        "If reset, ROM replacement, or quit is blocked by a failed save: "
        "R retries; C continues without saving; Escape cancels.\n\n"
        "Audio: 48 kHz signed 16-bit interleaved stereo; current host gain is %u%% "
        "(default 100%%, range 0-200%%). The window title keeps the current gain visible. "
        "If no device opens, PCM is discarded and counted.\n"
        "Pause/focus cleanup and device recovery clear host backlog; reset and successful "
        "replacement clear it after save transitions.\n"
        "The APU is a DMG-CPU-B digital model (on the CGB profile, the DMG APU model). CGB/VIN, physical/revision-specific behavior, "
        "and listening quality are not qualified. SDL queued-input bytes are not latency; "
        "application PCM underflow is not hardware starvation.\n\n"
        "Status: %.160s\n"
        "%s",
        rom_basename(app->current_rom_path),
        (unsigned)(player_audio_gain(app->audio) * 100.0f), status_text,
        GBB_PLAYER_LIMITATIONS_TEXT);
}

static void show_help(player *app) {
    const bool resume_after = !app->user_paused && app->window_focused &&
                              !app->dialog_pending;
    (void)player_input_focus_lost(&app->input, app->machine, SDL_GetTicksNS());
    if (!player_audio_clear(app->audio))
        set_status(app, "Audio flush failed before the help dialog");
    char message[4096];
    (void)format_help_message(app, message, sizeof(message));
    if (!SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_INFORMATION,
                                  "GabbaBoy Controls and Limitations",
                                  message, app->window))
        fprintf(stderr, "Could not show player help: %s\n", SDL_GetError());
    if (resume_after) {
        recover_input_after_dialog(app);
        if (!app->user_paused) set_status(app, "Running");
    }
}

static bool layout_matches_sdl(player *app) {
    int output_width = 0;
    int output_height = 0;
    if (!SDL_GetRenderOutputSize(app->renderer, &output_width, &output_height)) {
        fprintf(stderr, "SDL_GetRenderOutputSize: %s\n", SDL_GetError());
        return false;
    }
    if (output_width <= 0 || output_height <= 0) {
        app->suppress_frame = true;
        app->needs_redraw = true;
        return true;
    }

    player_presentation_rect expected;
    if (!player_presentation_layout(output_width, output_height, &expected)) {
        if (app->window != NULL) {
            app->suppress_frame = true;
            return true;
        }
        fputs("Offscreen render target is smaller than the native frame\n", stderr);
        return false;
    }
    app->suppress_frame = false;
    SDL_FRect actual;
    if (!SDL_GetRenderLogicalPresentationRect(app->renderer, &actual)) {
        fprintf(stderr, "SDL_GetRenderLogicalPresentationRect: %s\n", SDL_GetError());
        return false;
    }
    const float output_center_x = (float)output_width / 2.0f;
    const float output_center_y = (float)output_height / 2.0f;
    if (actual.w != (float)expected.width || actual.h != (float)expected.height ||
        actual.x + actual.w / 2.0f != output_center_x ||
        actual.y + actual.h / 2.0f != output_center_y) {
        fputs("SDL integer presentation does not match the tested drawable layout\n",
              stderr);
        return false;
    }
    const float logical_scale = (float)expected.scale;
    app->frame_destination = (SDL_FRect){
        ((float)expected.x - actual.x) / logical_scale,
        ((float)expected.y - actual.y) / logical_scale,
        (float)PLAYER_FRAME_WIDTH,
        (float)PLAYER_FRAME_HEIGHT
    };
    return true;
}

static bool draw_frame(player *app) {
    if (!layout_matches_sdl(app)) return false;
    if (app->suppress_frame) return true;
    if (!SDL_SetRenderDrawColor(app->renderer, 8, 24, 32, 255) ||
        !SDL_RenderClear(app->renderer)) {
        fprintf(stderr, "SDL render clear: %s\n", SDL_GetError());
        return false;
    }
    if (app->displayed_generation != 0 &&
        !SDL_RenderTexture(app->renderer, app->texture, NULL,
                           &app->frame_destination)) {
        fprintf(stderr, "SDL_RenderTexture: %s\n", SDL_GetError());
        return false;
    }
    if (!SDL_RenderPresent(app->renderer)) {
        fprintf(stderr, "SDL_RenderPresent: %s\n", SDL_GetError());
        return false;
    }
    app->needs_redraw = false;
    return true;
}

static bool smoke_render_next_frame(player *app) {
    if (app->input.guest_cursor_half_dots >
        UINT64_MAX - PLAYER_FRAME_HALF_DOTS) {
        fputs("Player smoke guest timeline overflowed while sampling a frame\n",
              stderr);
        return false;
    }
    const uint64_t target = app->input.guest_cursor_half_dots +
                            PLAYER_FRAME_HALF_DOTS;
    return advance_to(app, target, true) && update_frame(app, true) &&
           draw_frame(app);
}

static bool smoke_read_demo_target_pixel(player *app, uint8_t rgba[4]) {
    if (app->surface == NULL || rgba == NULL ||
        app->surface->w <= (int)PLAYER_SMOKE_TARGET_PIXEL_X ||
        app->surface->h <= (int)PLAYER_SMOKE_TARGET_PIXEL_Y ||
        !SDL_LockSurface(app->surface)) {
        fprintf(stderr, "Player smoke could not lock its rendered surface: %s\n",
                SDL_GetError());
        return false;
    }
    const uint8_t *pixel = (const uint8_t *)app->surface->pixels +
        (size_t)PLAYER_SMOKE_TARGET_PIXEL_Y * (size_t)app->surface->pitch +
        (size_t)PLAYER_SMOKE_TARGET_PIXEL_X * 4u;
    memcpy(rgba, pixel, 4u);
    SDL_UnlockSurface(app->surface);
    return true;
}

static void recover_input_after_dialog(player *app) {
    if (app->user_paused || !app->window_focused || app->dialog_pending) {
        player_input_pause(&app->input);
        return;
    }
    const gbb_error releases = player_input_retry_focus_releases(
        &app->input, app->machine, SDL_GetTicksNS());
    if (releases != GBB_OK ||
        !player_input_resume(&app->input, SDL_GetTicksNS())) {
        app->user_paused = true;
        set_status(app, "Input remains paused until held-button releases are admitted");
        return;
    }
}

/* Lifecycle transition table:
 * transition              guest/APU history     host PCM
 * pause/focus/dialog      frozen and retained   quiesce, clear, count
 * reset                   reset after save      clear only after reset succeeds
 * ROM replacement         commit after save     clear only after replacement succeeds
 * device removal/addition guest clock unchanged default migration, then clear/reopen
 */
static void reset_session(player *app) {
    if (gbb_reset(app->machine) != GBB_OK) {
        set_status(app, "Reset failed; the current ROM remains loaded");
        return;
    }
    const bool audio_cleared = player_audio_clear(app->audio);
    app->lockup_reported = false;
    app->user_paused = false;
    player_input_reset(&app->input, SDL_GetTicksNS());
    if (!app->window_focused || app->dialog_pending)
        player_input_pause(&app->input);
    app->displayed_generation = 0;
    app->needs_redraw = true;
    uint64_t generation = 0u;
    if (app->save_identity.battery_backed)
        (void)gbb_battery_generation(app->machine, &generation);
    player_save_cadence_reset(&app->save_cadence, generation);
    set_status(app, !audio_cleared
        ? "Current ROM reset; audio backlog cleanup failed"
        : (app->save_identity.battery_backed
            ? "Current ROM reset; battery RAM remains in memory"
            : "Current ROM reset"));
}

static bool same_save_identity(const player_save_identity *left,
                               const player_save_identity *right) {
    return left->battery_backed && right->battery_backed &&
        left->cartridge_type == right->cartridge_type &&
        left->ram_size == right->ram_size &&
        memcmp(left->rom_sha256, right->rom_sha256,
               sizeof(left->rom_sha256)) == 0;
}

static bool replace_session_rom(player *app, const char *path) {
    char error[192];
    gbb_instance *candidate_machine = NULL;
    char *candidate_path = NULL;
    player_save_identity candidate_identity;
    int candidate_lock_fd = -1;
    /* D-26: re-probe on every open; a failure here leaves the running session untouched. */
    gbb_profile candidate_profile;
    uint32_t candidate_info_flags = 0u;
    if (!player_session_probe_profile(path, app->player_model, &candidate_profile,
                                      &candidate_info_flags, error, sizeof(error))) {
        set_status(app, error);
        return false;
    }
    if (gbb_create(candidate_profile, &candidate_machine) != GBB_OK) {
        set_status(app, "Could not stage the selected ROM; current ROM unchanged");
        return false;
    }
    if (!player_session_replace_rom(candidate_machine, &candidate_path, path,
                                    &candidate_identity, error, sizeof(error))) {
        gbb_destroy(candidate_machine);
        set_status(app, error);
        return false;
    }
    const bool reuses_lock = same_save_identity(&app->save_identity,
                                                &candidate_identity);
    if (!reuses_lock) {
        const player_session_lock_result lock_result =
            player_session_lock_battery(&candidate_identity, &candidate_lock_fd,
                                        error, sizeof(error));
        if (lock_result != PLAYER_SESSION_LOCK_ACQUIRED) {
            gbb_destroy(candidate_machine);
            free(candidate_path);
            set_status(app, error);
            return false;
        }
    }
    const bool battery_loaded = player_session_load_battery(
        candidate_machine, &candidate_identity, error, sizeof(error));
    char catch_up[192];
    catch_up_on_open(app, candidate_machine, &candidate_identity, battery_loaded,
                     catch_up, sizeof(catch_up));
    gbb_instance *old_machine = app->machine;
    char *old_path = app->current_rom_path;
    const int old_lock_fd = app->save_lock_fd;
    app->machine = candidate_machine;
    app->current_rom_path = candidate_path;
    app->save_identity = candidate_identity;
    app->save_lock_fd = reuses_lock ? old_lock_fd : candidate_lock_fd;
    if (!reuses_lock) candidate_lock_fd = -1;
    if (old_machine != NULL) gbb_destroy(old_machine);
    free(old_path);
    const bool audio_cleared = player_audio_clear(app->audio);
    if (!reuses_lock) {
        int release_fd = old_lock_fd;
        player_session_unlock_battery(&release_fd);
    }
    app->lockup_reported = false;
    app->user_paused = app->transition_was_paused;
    player_input_reset(&app->input, SDL_GetTicksNS());
    if (app->user_paused || !app->window_focused)
        player_input_pause(&app->input);
    app->displayed_generation = 0;
    app->needs_redraw = true;
    uint64_t generation = 0u;
    if (app->save_identity.battery_backed)
        (void)gbb_battery_generation(app->machine, &generation);
    player_save_cadence_reset(&app->save_cadence, generation);
    app->save_retry_required = false;
    app->save_status_active = false;
    slots_attach(app, candidate_profile);
    if (!audio_cleared)
        set_status(app, "ROM loaded; audio backlog cleanup failed");
    else if (!battery_loaded)
        set_status(app, error);
    else if (catch_up[0] != '\0')
        set_status(app, catch_up);
    else if (app->save_identity.battery_backed)
        set_status(app, "Battery RAM loaded; changes are in memory until saved");
    else if ((candidate_info_flags & GBB_INFO_CGB_ONLY_ON_DMG) != 0u)
        set_status(app, cgb_only_note);
    else
        set_status(app, "ROM loaded; input and display state reset");
    return true;
}

static void finish_transition(player *app, bool continue_without_saving);

static void refresh_save_failure_status(player *app) {
    if (!app->save_status_active) return;
    (void)snprintf(app->save_status, sizeof(app->save_status),
        "Battery save failed: %.88s%s", app->save_error,
        app->pending_transition != PLAYER_TRANSITION_NONE
            ? ". R retry, C continue without saving, Esc cancel"
            : ". Press S to retry");
    update_window_title(app);
}

/* The only reader of the host wall clock: the value is stamped into timer
 * saves and used to catch the clock up on open (D-21, D-22). The core and the
 * session never read the clock themselves. The battery smoke modes may pin it
 * with --clock-unix so tests are exact; nothing else can. */
static bool player_clock_now(const player *app, int64_t *out_now) {
    if (app->clock_override) {
        *out_now = app->clock_override_unix;
        return true;
    }
    const time_t now = time(NULL);
    if (now == (time_t)-1) return false;
    *out_now = (int64_t)now;
    return true;
}

static void stamp_save_clock(player *app) {
    int64_t now = 0;
    const bool valid = player_clock_now(app, &now);
    player_session_set_clock(&app->save_identity, now, valid);
}

/* Runs the once-per-open catch-up on a freshly loaded identity. The status is
 * empty when there is nothing to report or when the save was rejected (the
 * rejection warning is more important and the clock is the core's fresh one). */
static void catch_up_on_open(const player *app, gbb_instance *machine,
                             player_save_identity *identity, bool battery_loaded,
                             char *in_out_status, size_t status_capacity) {
    in_out_status[0] = '\0';
    if (!battery_loaded || !identity->battery_backed) return;
    int64_t now = 0;
    const bool valid = player_clock_now(app, &now);
    player_session_set_clock(identity, now, valid);
    if (!player_session_apply_catch_up(machine, identity, in_out_status,
                                       status_capacity))
        (void)snprintf(in_out_status, status_capacity,
                       "Game clock could not be advanced from the save time");
}

static bool attempt_battery_save(player *app, bool show_saved_status) {
    if (!app->save_identity.battery_backed) return true;
    char error[192];
    stamp_save_clock(app);
    if (!player_session_save_battery(app->machine, &app->save_identity,
                                     error, sizeof(error))) {
        (void)snprintf(app->save_error, sizeof(app->save_error), "%s", error);
        app->save_status_active = true;
        app->save_retry_required = true;
        refresh_save_failure_status(app);
        return false;
    }
    app->save_retry_required = false;
    uint64_t generation = 0u;
    if (gbb_battery_generation(app->machine, &generation) != GBB_OK)
        generation = app->save_identity.saved_generation;
    player_save_cadence_reset(&app->save_cadence, generation);
    app->save_status_active = false;
    app->save_status[0] = '\0';
    if (show_saved_status) set_status(app, "Battery RAM saved to disk");
    else update_window_title(app);
    return true;
}

static void cancel_transition(player *app) {
    (void)player_save_transition_resolve(true, false,
                                        PLAYER_SAVE_TRANSITION_CANCEL);
    app->pending_transition = PLAYER_TRANSITION_NONE;
    free(app->pending_rom_path);
    app->pending_rom_path = NULL;
    app->user_paused = app->transition_was_paused;
    if (app->user_paused || !app->window_focused) player_input_pause(&app->input);
    else recover_input_after_dialog(app);
    set_status(app, "Transition cancelled; current ROM remains active");
    refresh_save_failure_status(app);
}

static void finish_transition(player *app, bool continue_without_saving) {
    const player_transition transition = app->pending_transition;
    if (transition == PLAYER_TRANSITION_NONE) return;
    if (transition == PLAYER_TRANSITION_QUIT) {
        if (continue_without_saving) app->skip_final_save = true;
        app->pending_transition = PLAYER_TRANSITION_NONE;
        app->running = false;
        return;
    }
    if (transition == PLAYER_TRANSITION_RESET) {
        app->pending_transition = PLAYER_TRANSITION_NONE;
        reset_session(app);
        if (continue_without_saving && app->save_identity.battery_backed) {
            app->save_status_active = true;
            (void)snprintf(app->save_status, sizeof(app->save_status),
                           "Battery RAM remains only in memory; press S to save");
            update_window_title(app);
        }
        return;
    }
    if (transition == PLAYER_TRANSITION_REPLACE) {
        char *replacement_path = app->pending_rom_path;
        app->pending_rom_path = NULL;
        app->pending_transition = PLAYER_TRANSITION_NONE;
        const bool replaced = replace_session_rom(app, replacement_path);
        free(replacement_path);
        if (!replaced) {
            app->pending_transition = PLAYER_TRANSITION_NONE;
            app->user_paused = app->transition_was_paused;
            if (!app->user_paused && app->window_focused)
                recover_input_after_dialog(app);
            else
                player_input_pause(&app->input);
            refresh_save_failure_status(app);
        }
    }
}

static void begin_transition(player *app, player_transition transition,
                             const char *replacement_path) {
    if (app->pending_transition != PLAYER_TRANSITION_NONE) return;
    char *path_copy = NULL;
    if (transition == PLAYER_TRANSITION_REPLACE) {
        path_copy = duplicate_path(replacement_path);
        if (path_copy == NULL) {
            set_status(app, "Could not stage the selected ROM; current ROM unchanged");
            return;
        }
    }
    app->pending_rom_path = path_copy;
    app->pending_transition = transition;
    app->transition_was_paused = transition == PLAYER_TRANSITION_REPLACE
        ? app->dialog_was_paused : app->user_paused;
    app->user_paused = true;
    player_input_pause(&app->input);
    const bool saved = attempt_battery_save(app, false);
    if (player_save_transition_resolve(app->save_identity.battery_backed,
            saved, PLAYER_SAVE_TRANSITION_RETRY) ==
        PLAYER_SAVE_TRANSITION_SAVED) {
        finish_transition(app, false);
        return;
    }
    set_status(app, "Battery save failed; choose retry, continue, or cancel");
    app->save_status_active = true;
    update_window_title(app);
}

static void finish_dialog(player *app, player_dialog_result *result) {
    app->dialog_pending = false;
    const bool quit_after_dialog = app->quit_after_dialog;
    app->quit_after_dialog = false;
    if (quit_after_dialog) {
        free(result);
        request_quit(app);
        return;
    }
    switch (result->code) {
    case PLAYER_DIALOG_SELECTED:
        begin_transition(app, PLAYER_TRANSITION_REPLACE, result->path);
        free(result);
        return;
    case PLAYER_DIALOG_CANCELLED:
        app->user_paused = app->dialog_was_paused;
        set_status(app, "Open cancelled; current ROM unchanged");
        break;
    case PLAYER_DIALOG_TOO_MANY:
        app->user_paused = app->dialog_was_paused;
        set_status(app, "Select one ROM file; current ROM unchanged");
        break;
    case PLAYER_DIALOG_PATH_TOO_LONG:
        app->user_paused = app->dialog_was_paused;
        set_status(app, "ROM path is too long; current ROM unchanged");
        break;
    case PLAYER_DIALOG_OUT_OF_MEMORY:
        app->user_paused = app->dialog_was_paused;
        set_status(app, "Not enough memory to open ROM; current ROM unchanged");
        break;
    default:
        app->user_paused = app->dialog_was_paused;
        set_status(app, "File dialog failed; current ROM unchanged");
        break;
    }
    free(result);
    recover_input_after_dialog(app);
}

static void SDLCALL open_dialog_callback(void *userdata,
                                        const char *const *filelist,
                                        int filter) {
    (void)filter;
    player *app = userdata;
    player_dialog_result_code code = PLAYER_DIALOG_FAILED;
    const char *path = NULL;
    size_t path_length = 0;
    if (filelist != NULL && filelist[0] == NULL) {
        code = PLAYER_DIALOG_CANCELLED;
    } else if (filelist != NULL && filelist[0] != NULL) {
        if (filelist[1] != NULL) {
            code = PLAYER_DIALOG_TOO_MANY;
        } else {
            while (path_length <= PLAYER_SESSION_PATH_LIMIT &&
                   filelist[0][path_length] != '\0') ++path_length;
            if (path_length > PLAYER_SESSION_PATH_LIMIT)
                code = PLAYER_DIALOG_PATH_TOO_LONG;
            else {
                code = PLAYER_DIALOG_SELECTED;
                path = filelist[0];
            }
        }
    }

    const size_t allocation = sizeof(player_dialog_result) +
        (code == PLAYER_DIALOG_SELECTED ? path_length + 1u : 0u);
    player_dialog_result *result = malloc(allocation);
    if (result == NULL) {
        atomic_store_explicit(&app->dialog_delivery_failed, true, memory_order_release);
        atomic_store_explicit(&app->dialog_callback_done, true, memory_order_release);
        return;
    }
    result->code = code;
    if (path != NULL) memcpy(result->path, path, path_length + 1u);

    SDL_Event event;
    SDL_zero(event);
    event.type = app->dialog_event_type;
    event.user.code = (Sint32)code;
    event.user.data1 = result;
    atomic_store_explicit(&app->dialog_callback_done, true, memory_order_release);
    if (!SDL_PushEvent(&event)) {
        free(result);
        atomic_store_explicit(&app->dialog_delivery_failed, true, memory_order_release);
    }
}

static void request_open_rom(player *app) {
    if (app->dialog_pending) return;
    static const SDL_DialogFileFilter filters[] = {
        {"Game Boy ROM images", "gb;gbc"}
    };
    app->dialog_was_paused = app->user_paused || !app->window_focused;
    app->dialog_pending = true;
    const gbb_error release_result = player_input_focus_lost(
        &app->input, app->machine, SDL_GetTicksNS());
    const bool audio_cleared = player_audio_clear(app->audio);
    atomic_store_explicit(&app->dialog_callback_done, false, memory_order_relaxed);
    atomic_store_explicit(&app->dialog_delivery_failed, false, memory_order_relaxed);
    set_status(app, !audio_cleared
        ? "Choose a ROM; audio backlog cleanup failed"
        : (release_result == GBB_OK
            ? "Choose one supported Game Boy ROM"
            : "Choose a ROM; held-button release remains pending"));
    SDL_ShowOpenFileDialog(open_dialog_callback, app, app->window, filters,
                           (int)(sizeof(filters) / sizeof(filters[0])), NULL, false);
}

static void toggle_pause(player *app) {
    if (!app->user_paused) {
        app->user_paused = true;
        const gbb_error releases = player_input_focus_lost(
            &app->input, app->machine, SDL_GetTicksNS());
        const bool audio_cleared = player_audio_clear(app->audio);
        set_status(app, !audio_cleared
            ? "Paused; audio backlog cleanup failed"
            : (releases == GBB_OK
                ? "Paused; held buttons released"
                : "Paused; held-button release remains pending"));
        return;
    }
    app->user_paused = false;
    recover_input_after_dialog(app);
    if (app->user_paused) return;
    set_status(app, "Running");
}

static void request_quit(player *app) {
    if (app->dialog_pending) app->quit_after_dialog = true;
    else begin_transition(app, PLAYER_TRANSITION_QUIT, NULL);
}

/* ---- State slots (Phase 18, D-21..D-25) ------------------------------------------------------------ */

#define PLAYER_ROM_READ_LIMIT (8u * 1024u * 1024u)

static void slots_detach(player *app) {
    if (app->slots_ready) {
        const int dirfd = app->slots.dirfd;
        player_slot_store_free(&app->slots);
        if (dirfd >= 0) (void)close(dirfd);
    }
    memset(&app->slots, 0, sizeof(app->slots));
    app->slots.dirfd = -1;
    app->slots_ready = false;
}

/* Prepares the slot store for the ROM that was just loaded: the pref directory descriptor, the ROM digest the
 * session already computed, the profile actually created and a bounded no-follow re-read of the ROM bytes (the
 * store keeps its own copy for scratch validation). A ROM that changed on disk since it was loaded no longer
 * matches the digest, and then slots stay off rather than binding states to the wrong game. */
static void slots_attach(player *app, gbb_profile profile) {
    slots_detach(app);
    app->selected_slot = 1u;
    const char *why = NULL;
    char *pref = SDL_GetPrefPath("GabbaBoy", "GabbaBoy");
    uint8_t *rom = malloc((size_t)PLAYER_ROM_READ_LIMIT + 1u);
    size_t rom_size = 0u;
    int dirfd = -1;
    player_save_identity identity;
    if (pref == NULL || rom == NULL || app->current_rom_path == NULL) {
        why = "no preference directory or no memory";
    } else if (host_save_io_read_bounded(AT_FDCWD, app->current_rom_path, rom,
                                         (size_t)PLAYER_ROM_READ_LIMIT + 1u, &rom_size) != HOST_IO_OK ||
               rom_size > PLAYER_ROM_READ_LIMIT) {
        why = "the ROM could not be read again";
    } else if (!player_session_identify_rom(rom, rom_size, &identity) ||
               memcmp(identity.rom_sha256, app->save_identity.rom_sha256, sizeof(identity.rom_sha256)) != 0) {
        why = "the ROM changed since it was loaded";
    } else if (host_save_io_open_dir(pref, &dirfd) != HOST_IO_OK) {
        why = "the preference directory could not be opened";
    } else if (!player_slot_store_init(&app->slots, dirfd, app->save_identity.rom_sha256, profile, rom,
                                       rom_size)) {
        (void)close(dirfd);
        dirfd = -1;
        why = "the slot store could not be prepared";
    } else {
        app->slots_ready = true;
    }
    if (!app->slots_ready) {
        memset(&app->slots, 0, sizeof(app->slots));
        app->slots.dirfd = -1;
        fprintf(stderr, "gabbaboy-player: slots unavailable: %s\n", why);
    }
    free(rom);
    SDL_free(pref);
}

/* D-25: the message goes through set_status; the title additionally keeps it beside an active battery-save
 * failure (`<save_status> \xc2\xb7 <message>`), which set_status's replacement of the status line would hide. */
static void set_slot_status(player *app, const char *message) {
    set_status(app, message);
    (void)snprintf(app->slot_message, sizeof(app->slot_message), "%s", message);
    update_window_title(app);
}

/* D-23/D-24 after a successful load or undo: input is re-anchored at the restored clock and every button is
 * released, the host audio backlog is dropped, the next frame is redrawn and the .gbb save cadence restarts. No
 * RTC catch-up runs, and pause is kept: nothing here changes user_paused. */
static void apply_slot_load(player *app, const player_slot_result *result) {
    const uint64_t host_now = SDL_GetTicksNS();
    /* The slot engine refuses a restored queue too full for the releases (D-24), so a false return is not
     * expected; if it happens, input is already paused and the game stays paused rather than run on. */
    if (!player_input_rebase(&app->input, host_now, &result->clock)) app->user_paused = true;
    app->lockup_reported = false;
    /* A release the queue cannot take yet stays pending; the main loop retries it every frame. */
    (void)player_input_retry_focus_releases(&app->input, app->machine, host_now);
    (void)player_audio_clear(app->audio);
    app->needs_redraw = true;
    app->displayed_generation = 0;
    uint64_t generation = 0u;
    if (app->save_identity.battery_backed)
        (void)gbb_battery_generation(app->machine, &generation);
    player_save_cadence_reset(&app->save_cadence, generation);
}

/* Performs the slot action the decoder chose. Slot keys work while paused, and nothing here changes
 * user_paused: pause is kept across a load. */
static void handle_slot_key(player *app, player_slot_key_action action, unsigned digit) {
    char message[160];
    if (!app->slots_ready) {
        set_slot_status(app, "State slots are unavailable for this ROM");
        return;
    }
    if (app->selected_slot < 1u || app->selected_slot > PLAYER_SLOT_COUNT) app->selected_slot = 1u;
    if (action == PLAYER_SLOT_KEY_SELECT) {
        app->selected_slot = digit;
        player_slot_format_selection(&app->slots, digit, message, sizeof(message));
        set_slot_status(app, message);
        return;
    }
    player_slot_result result;
    if (action == PLAYER_SLOT_KEY_SAVE)
        result = player_slot_save(&app->slots, app->machine, app->selected_slot);
    else if (action == PLAYER_SLOT_KEY_LOAD)
        result = player_slot_load(&app->slots, app->machine, PLAYER_SLOT_SOURCE_SLOT, app->selected_slot);
    else
        result = player_slot_load(&app->slots, app->machine, PLAYER_SLOT_SOURCE_UNDO, 0u);
    if (result.outcome == PLAYER_SLOT_LOADED || result.outcome == PLAYER_SLOT_UNDONE) {
        apply_slot_load(app, &result);
    } else if (result.outcome == PLAYER_SLOT_RESTORE_FAILED) {
        /* The machine holds a state the player's input mirror knows nothing about; stop feeding it input. */
        app->user_paused = true;
        player_input_pause(&app->input);
    }
    player_slot_format_message(&result, message, sizeof(message));
    set_slot_status(app, message);
    char log_line[160];
    player_slot_format_log(&result, log_line, sizeof(log_line));
    fprintf(stderr, "%s\n", log_line);
}

static void handle_key(player *app, const SDL_KeyboardEvent *key, bool pressed) {
    if (app->pending_transition != PLAYER_TRANSITION_NONE) {
        if (pressed && !key->repeat) {
            if (key->scancode == SDL_SCANCODE_ESCAPE) {
                cancel_transition(app);
                return;
            }
            if (key->scancode == SDL_SCANCODE_R) {
                const bool saved = attempt_battery_save(app, false);
                if (player_save_transition_resolve(
                        app->save_identity.battery_backed, saved,
                        PLAYER_SAVE_TRANSITION_RETRY) ==
                    PLAYER_SAVE_TRANSITION_SAVED)
                    finish_transition(app, false);
                return;
            }
            if (key->scancode == SDL_SCANCODE_C) {
                if (player_save_transition_resolve(
                        app->save_identity.battery_backed, false,
                        PLAYER_SAVE_TRANSITION_CONTINUE) ==
                    PLAYER_SAVE_TRANSITION_CONTINUE_UNSAVED)
                    finish_transition(app, true);
                return;
            }
        }
        return;
    }
    if (pressed && !key->repeat) {
        const bool command = (key->mod & SDL_KMOD_GUI) != 0;
        /* D-21: slot keys are decoded before the bare R and S branches. The decoder ignores repeats, and
         * the transition and save-failure prompts already returned above; a pending dialog blocks them. */
        player_slot_key_input slot_input;
        memset(&slot_input, 0, sizeof(slot_input));
        if (key->scancode >= SDL_SCANCODE_1 && key->scancode <= SDL_SCANCODE_9)
            slot_input.digit = (unsigned)(key->scancode - SDL_SCANCODE_1) + 1u;
        if (key->key == SDLK_S || key->key == SDLK_L || key->key == SDLK_Z || key->key == SDLK_R)
            slot_input.letter = (char)SDL_toupper((int)key->key);
        slot_input.gui = command;
        slot_input.ctrl = (key->mod & SDL_KMOD_CTRL) != 0;
        slot_input.alt = (key->mod & SDL_KMOD_ALT) != 0;
        slot_input.repeat = key->repeat;
        slot_input.blocked = app->dialog_pending;
        unsigned slot_digit = 0u;
        const player_slot_key_action slot_action = player_slot_key_decode(&slot_input, &slot_digit);
        if (slot_action != PLAYER_SLOT_KEY_NONE) {
            handle_slot_key(app, slot_action, slot_digit);
            return;
        }
        if (command && key->key == SDLK_Q) {
            request_quit(app);
            return;
        }
        if (!app->dialog_pending && command && key->key == SDLK_O) {
            request_open_rom(app);
            return;
        }
        if (!app->dialog_pending && key->scancode == SDL_SCANCODE_F1) {
            show_help(app);
            return;
        }
        if (!app->dialog_pending && key->scancode == SDL_SCANCODE_SPACE) {
            toggle_pause(app);
            return;
        }
        if (!app->dialog_pending && (key->scancode == SDL_SCANCODE_LEFTBRACKET ||
                                     key->scancode == SDL_SCANCODE_RIGHTBRACKET)) {
            const int direction = key->scancode == SDL_SCANCODE_RIGHTBRACKET
                ? 1 : -1;
            if (player_audio_adjust_gain(app->audio, direction)) {
                char volume_status[64];
                (void)snprintf(volume_status, sizeof(volume_status),
                    "Volume %u%%", (unsigned)(player_audio_gain(app->audio) * 100.0f));
                set_status(app, volume_status);
            }
            return;
        }
        if (!app->dialog_pending && !command && key->scancode == SDL_SCANCODE_R) {
            begin_transition(app, PLAYER_TRANSITION_RESET, NULL);
            return;
        }
        if (!app->dialog_pending && !command && key->scancode == SDL_SCANCODE_S) {
            if (!app->save_identity.battery_backed)
                set_status(app, "This ROM has no battery-backed RAM");
            else
                (void)attempt_battery_save(app, true);
            return;
        }
    }
    const gbb_error result = player_input_key(&app->input, app->machine,
        key->timestamp, key->scancode, pressed, pressed && key->repeat);
    if (result != GBB_OK) {
        const gbb_error release_result = player_input_focus_lost(
            &app->input, app->machine, key->timestamp);
        app->user_paused = true;
        char status[192];
        (void)snprintf(status, sizeof(status),
            "Input paused after queue error %d; release recovery %s",
            (int)result, release_result == GBB_OK ? "queued" : "pending");
        set_status(app, status);
    }
}

static player_gamepad *find_player_gamepad(player *app, SDL_JoystickID id) {
    for (unsigned i = 0; i < PLAYER_INPUT_GAMEPAD_CAPACITY; ++i)
        if (app->gamepads[i].handle != NULL && app->gamepads[i].id == id)
            return &app->gamepads[i];
    return NULL;
}

static void handle_gamepad_added(player *app, SDL_JoystickID id) {
    if (id == 0 || find_player_gamepad(app, id) != NULL) return;
    player_gamepad *slot = NULL;
    for (unsigned i = 0; i < PLAYER_INPUT_GAMEPAD_CAPACITY; ++i) {
        if (app->gamepads[i].handle == NULL) {
            slot = &app->gamepads[i];
            break;
        }
    }
    if (slot == NULL) return;
    SDL_Gamepad *handle = SDL_OpenGamepad(id);
    if (handle == NULL) return;
    if (!player_input_gamepad_added(&app->input, id)) {
        SDL_CloseGamepad(handle);
        return;
    }
    *slot = (player_gamepad){id, handle};
}

static void handle_gamepad_removed(player *app, SDL_JoystickID id,
                                   uint64_t timestamp_ns) {
    const gbb_error result = player_input_gamepad_removed(
        &app->input, app->machine, timestamp_ns, id);
    player_gamepad *gamepad = find_player_gamepad(app, id);
    if (gamepad != NULL) {
        SDL_CloseGamepad(gamepad->handle);
        *gamepad = (player_gamepad){0};
    }
    if (result != GBB_OK)
        set_status(app, "Controller removed; its button release is pending");
}

static bool handle_event(player *app, const SDL_Event *event) {
    if (event->type == app->dialog_event_type) {
        player_dialog_result *result = event->user.data1;
        if (result != NULL) finish_dialog(app, result);
        return true;
    }
    if (event->type == SDL_EVENT_QUIT || event->type == SDL_EVENT_WINDOW_CLOSE_REQUESTED) {
        request_quit(app);
        return true;
    }
    if (event->type == SDL_EVENT_WINDOW_EXPOSED ||
        event->type == SDL_EVENT_WINDOW_RESIZED ||
        event->type == SDL_EVENT_WINDOW_PIXEL_SIZE_CHANGED ||
        event->type == SDL_EVENT_WINDOW_DISPLAY_SCALE_CHANGED ||
        event->type == SDL_EVENT_WINDOW_DISPLAY_CHANGED) {
        app->needs_redraw = true;
        app->suppress_frame = false;
    }
    if (event->type == SDL_EVENT_KEY_DOWN || event->type == SDL_EVENT_KEY_UP)
        handle_key(app, &event->key, event->type == SDL_EVENT_KEY_DOWN);
    if (event->type == SDL_EVENT_GAMEPAD_ADDED)
        handle_gamepad_added(app, event->gdevice.which);
    if (event->type == SDL_EVENT_GAMEPAD_REMOVED)
        handle_gamepad_removed(app, event->gdevice.which,
                               event->gdevice.timestamp);
    if (event->type == SDL_EVENT_GAMEPAD_BUTTON_DOWN ||
        event->type == SDL_EVENT_GAMEPAD_BUTTON_UP) {
        const gbb_error result = player_input_gamepad_button(
            &app->input, app->machine, event->gbutton.timestamp,
            event->gbutton.which, (SDL_GamepadButton)event->gbutton.button,
            event->type == SDL_EVENT_GAMEPAD_BUTTON_DOWN);
        if (result != GBB_OK) {
            const gbb_error released = player_input_focus_lost(
                &app->input, app->machine, event->gbutton.timestamp);
            app->user_paused = true;
            set_status(app, released == GBB_OK
                ? "Controller input paused after a guest queue error"
                : "Controller input paused; held-button release remains pending");
        }
    }
    if (event->type == SDL_EVENT_AUDIO_DEVICE_REMOVED ||
        event->type == SDL_EVENT_AUDIO_DEVICE_ADDED) {
        const bool handled = player_audio_handle_device_event(
            app->audio, event->adevice.type, event->adevice.which,
            event->adevice.recording);
        if (!handled || !player_audio_available(app->audio))
            set_status(app, "Audio unavailable; guest playback continues through the counted sink");
        else
            set_status(app, "Audio ready; guest clock unchanged");
    }
    if (event->type == SDL_EVENT_WINDOW_FOCUS_LOST) {
        app->window_focused = false;
        const gbb_error result = player_input_focus_lost(&app->input, app->machine,
                                                         event->window.timestamp);
        const bool audio_cleared = player_audio_clear(app->audio);
        if (!audio_cleared)
            set_status(app, "Focus lost; audio backlog cleanup failed");
        else if (result != GBB_OK)
            set_status(app, "Focus lost; held-button releases remain pending");
        else
            set_status(app, "Focus lost; input paused and held buttons released");
    }
    if (event->type == SDL_EVENT_WINDOW_FOCUS_GAINED) {
        app->window_focused = true;
        const gbb_error result = player_input_focus_gained(
            &app->input, app->machine, event->window.timestamp,
            SDL_GetTicksNS(), app->user_paused || app->dialog_pending);
        if (result != GBB_OK) {
            app->user_paused = true;
            set_status(app, "Input remains paused until held-button releases are admitted");
        } else if (!app->dialog_pending) {
            set_status(app, app->user_paused
                ? "Focus returned; paused by user" : "Running");
        }
    }
    return true;
}

static bool pump_events(player *app) {
    SDL_Event event;
    while (SDL_PollEvent(&event)) {
        if (!handle_event(app, &event)) return false;
    }
    if (app->dialog_pending &&
        atomic_load_explicit(&app->dialog_callback_done, memory_order_acquire) &&
        atomic_load_explicit(&app->dialog_delivery_failed, memory_order_acquire)) {
        app->dialog_pending = false;
        app->user_paused = app->dialog_was_paused;
        set_status(app, "Dialog result could not be queued; current ROM unchanged");
        recover_input_after_dialog(app);
        if (app->quit_after_dialog) {
            app->quit_after_dialog = false;
            request_quit(app);
        }
    }
    return true;
}

static void update_battery_save(player *app) {
    if (!app->save_identity.battery_backed) return;
    uint64_t generation = 0u;
    if (gbb_battery_generation(app->machine, &generation) != GBB_OK) {
        if (!app->save_status_active) {
            (void)snprintf(app->save_status, sizeof(app->save_status),
                           "Could not read battery RAM status");
            app->save_status_active = true;
            app->save_retry_required = true;
            update_window_title(app);
        }
        return;
    }
    const bool was_dirty = app->save_cadence.dirty;
    const bool due = player_save_cadence_observe(&app->save_cadence,
        generation, app->save_identity.saved_generation, SDL_GetTicksNS());
    /* A slot message (a load replaces the battery, so it always differs from the last .gbb save) stays visible
     * until the autosave or another event replaces it. */
    if (generation != app->save_identity.saved_generation && !was_dirty &&
        !app->save_status_active && app->slot_message[0] == '\0')
        set_status(app, "Battery RAM changed; progress is in memory until saved");
    if (due && !app->save_retry_required &&
        app->pending_transition == PLAYER_TRANSITION_NONE)
        (void)attempt_battery_save(app, true);
}

/* Pushes a key event with a keycode, modifier state and repeat flag, so the slot keys (D-21) can be
 * driven through the real event pump. push_key is the unmodified, non-repeating form. */
static bool push_key_mod(player *app, Uint32 type, SDL_Scancode scancode, SDL_Keycode keycode,
                         SDL_Keymod mod, bool repeat, Uint64 timestamp) {
    SDL_Event event;
    SDL_zero(event);
    event.type = type;
    event.key.timestamp = timestamp;
    event.key.windowID = app->window != NULL ? SDL_GetWindowID(app->window) : 0;
    event.key.scancode = scancode;
    event.key.key = keycode;
    event.key.mod = mod;
    event.key.down = type == SDL_EVENT_KEY_DOWN;
    event.key.repeat = repeat;
    return SDL_PushEvent(&event);
}

static bool push_key(player *app, Uint32 type, SDL_Scancode scancode, Uint64 timestamp) {
    return push_key_mod(app, type, scancode, SDLK_UNKNOWN, SDL_KMOD_NONE, false, timestamp);
}

static bool smoke_send_z(player *app, bool down) {
    if (app->input.guest_cursor_half_dots <
        app->input.guest_anchor_half_dots) {
        fputs("Player smoke guest cursor preceded its input anchor\n", stderr);
        return false;
    }
    const uint64_t elapsed_half_dots = app->input.guest_cursor_half_dots -
                                       app->input.guest_anchor_half_dots;
    if (elapsed_half_dots > UINT64_MAX - 8u) {
        fputs("Player smoke input timestamp overflowed\n", stderr);
        return false;
    }
    uint64_t elapsed_ns = 0u;
    if (!player_input_half_dots_to_nanoseconds(elapsed_half_dots + 8u,
                                               &elapsed_ns) ||
        app->input.host_anchor_ns > UINT64_MAX - elapsed_ns) {
        fputs("Player smoke could not construct a bounded SDL key timestamp\n",
              stderr);
        return false;
    }
    const Uint32 event_type = down ? SDL_EVENT_KEY_DOWN : SDL_EVENT_KEY_UP;
    if (!push_key(app, event_type, SDL_SCANCODE_Z,
                  app->input.host_anchor_ns + elapsed_ns) ||
        !pump_events(app)) {
        fprintf(stderr, "Player smoke could not deliver SDL Z %s: %s\n",
                down ? "down" : "up", SDL_GetError());
        return false;
    }
    return true;
}

static bool smoke_wait_for_demo_shade(player *app, unsigned shade,
                                      const char *state) {
    if (shade >= sizeof(player_palette_rgba) / sizeof(player_palette_rgba[0]))
        return false;
    uint8_t actual[4] = {0u, 0u, 0u, 0u};
    for (unsigned frame = 0u; frame < PLAYER_SMOKE_FRAME_LIMIT; ++frame) {
        if (!smoke_render_next_frame(app) ||
            !smoke_read_demo_target_pixel(app, actual)) return false;
        if (memcmp(actual, player_palette_rgba[shade], sizeof(actual)) == 0)
            return true;
    }
    fprintf(stderr,
            "Player smoke %s target pixel was RGBA %u,%u,%u,%u; expected shade %u RGBA %u,%u,%u,%u\n",
            state, (unsigned)actual[0], (unsigned)actual[1],
            (unsigned)actual[2], (unsigned)actual[3], shade,
            (unsigned)player_palette_rgba[shade][0],
            (unsigned)player_palette_rgba[shade][1],
            (unsigned)player_palette_rgba[shade][2],
            (unsigned)player_palette_rgba[shade][3]);
    return false;
}

static bool push_dialog_result(player *app, player_dialog_result_code code,
                               const char *path) {
    size_t path_length = 0;
    if (path != NULL) {
        while (path_length <= PLAYER_SESSION_PATH_LIMIT && path[path_length] != '\0')
            ++path_length;
        if (path_length > PLAYER_SESSION_PATH_LIMIT) return false;
    }
    const size_t allocation = sizeof(player_dialog_result) +
        (path != NULL ? path_length + 1u : 0u);
    player_dialog_result *result = malloc(allocation);
    if (result == NULL) return false;
    result->code = code;
    if (path != NULL) memcpy(result->path, path, path_length + 1u);
    SDL_Event event;
    SDL_zero(event);
    event.type = app->dialog_event_type;
    event.user.code = (Sint32)code;
    event.user.data1 = result;
    if (!SDL_PushEvent(&event)) {
        free(result);
        return false;
    }
    return true;
}

static bool verify_software_layout(int width, int height) {
    SDL_Surface *surface = SDL_CreateSurface(width, height, SDL_PIXELFORMAT_RGBA32);
    if (surface == NULL) {
        fprintf(stderr, "SDL_CreateSurface for layout check: %s\n", SDL_GetError());
        return false;
    }
    SDL_Renderer *renderer = SDL_CreateSoftwareRenderer(surface);
    if (renderer == NULL) {
        fprintf(stderr, "SDL_CreateSoftwareRenderer for layout check: %s\n", SDL_GetError());
        SDL_DestroySurface(surface);
        return false;
    }
    bool ok = SDL_SetRenderLogicalPresentation(renderer,
        (int)PLAYER_FRAME_WIDTH, (int)PLAYER_FRAME_HEIGHT,
        SDL_LOGICAL_PRESENTATION_INTEGER_SCALE);
    int output_width = 0;
    int output_height = 0;
    player_presentation_rect expected = {0, 0, 0, 0, 0};
    SDL_FRect actual = {-1.0f, -1.0f, -1.0f, -1.0f};
    if (ok) ok = SDL_GetRenderOutputSize(renderer, &output_width, &output_height);
    if (ok) ok = player_presentation_layout(output_width, output_height, &expected);
    if (ok) ok = SDL_GetRenderLogicalPresentationRect(renderer, &actual);
    if (ok) {
        const float scale = (float)expected.scale;
        const float logical_x = ((float)expected.x - actual.x) / scale;
        const float logical_y = ((float)expected.y - actual.y) / scale;
        ok = actual.w == (float)expected.width && actual.h == (float)expected.height &&
             actual.x + actual.w / 2.0f == (float)output_width / 2.0f &&
             actual.y + actual.h / 2.0f == (float)output_height / 2.0f &&
             actual.x + logical_x * scale == (float)expected.x &&
             actual.y + logical_y * scale == (float)expected.y;
        if (ok) {
            uint8_t rgba[160u * 144u * 4u];
            for (size_t pixel = 0; pixel < sizeof(rgba); pixel += 4u) {
                rgba[pixel] = 255;
                rgba[pixel + 1u] = 0;
                rgba[pixel + 2u] = 0;
                rgba[pixel + 3u] = 255;
            }
            SDL_Texture *texture = SDL_CreateTexture(renderer,
                SDL_PIXELFORMAT_RGBA32, SDL_TEXTUREACCESS_STATIC, 160, 144);
            SDL_FRect destination = {logical_x, logical_y, 160.0f, 144.0f};
            ok = texture != NULL &&
                 SDL_SetTextureScaleMode(texture, SDL_SCALEMODE_NEAREST) &&
                 SDL_UpdateTexture(texture, NULL, rgba, 160 * 4) &&
                 SDL_SetRenderDrawColor(renderer, 0, 0, 0, 255) &&
                 SDL_RenderClear(renderer) &&
                 SDL_RenderTexture(renderer, texture, NULL, &destination) &&
                 SDL_RenderPresent(renderer) && SDL_LockSurface(surface);
            if (ok) {
                const int sample_y = expected.y + expected.height / 2;
                const uint8_t *row = (const uint8_t *)surface->pixels +
                    (size_t)sample_y * (size_t)surface->pitch;
                const size_t inside = (size_t)expected.x * 4u;
                ok = row[inside] == 255 && row[inside + 1u] == 0 &&
                     row[inside + 2u] == 0 && row[inside + 3u] == 255;
                if (ok && expected.x > 0)
                    ok = row[inside - 4u] == 0 && row[inside - 1u] == 255;
                const int right = expected.x + expected.width;
                if (ok && right < width) {
                    const size_t outside = (size_t)right * 4u;
                    ok = row[outside] == 0 && row[outside + 3u] == 255;
                }
                if (ok) {
                    const int sample_x = expected.x + expected.width / 2;
                    const size_t column = (size_t)sample_x * 4u;
                    const uint8_t *top = (const uint8_t *)surface->pixels +
                        (size_t)expected.y * (size_t)surface->pitch + column;
                    ok = top[0] == 255 && top[1] == 0 && top[2] == 0 && top[3] == 255;
                    if (ok && expected.y > 0) {
                        const uint8_t *above = top - surface->pitch;
                        ok = above[0] == 0 && above[3] == 255;
                    }
                    const int bottom_y = expected.y + expected.height;
                    if (ok && bottom_y < height) {
                        const uint8_t *below = (const uint8_t *)surface->pixels +
                            (size_t)bottom_y * (size_t)surface->pitch + column;
                        ok = below[0] == 0 && below[3] == 255;
                    }
                }
                SDL_UnlockSurface(surface);
            }
            if (texture != NULL) SDL_DestroyTexture(texture);
        }
    }
    if (!ok)
        fprintf(stderr,
            "SDL integer layout mismatch for %dx%d (output %dx%d, expected %d,%d %dx%d, actual %.2f,%.2f %.2fx%.2f): %s\n",
            width, height, output_width, output_height,
            expected.x, expected.y, expected.width, expected.height,
            actual.x, actual.y, actual.w, actual.h, SDL_GetError());
    SDL_DestroyRenderer(renderer);
    SDL_DestroySurface(surface);
    return ok;
}

static bool verify_software_layouts(void) {
    static const int sizes[][2] = {
        {160, 144}, {327, 299}, {400, 300}, {640, 576}
    };
    for (size_t i = 0; i < sizeof(sizes) / sizeof(sizes[0]); ++i)
        if (!verify_software_layout(sizes[i][0], sizes[i][1])) return false;
    return true;
}

/* The identity needs the core's battery classification, so the synthetic ROM is
 * loaded into a scratch instance first. */
static bool identify_rom_with_core(const uint8_t *rom, size_t size,
                                   player_save_identity *out_identity) {
    gbb_instance *scratch = NULL;
    /* Battery identity scratch instance: profile independent by design, explicit DMG (D-26 as
     * amended: only the three session sites route through player_session_probe_profile). */
    if (gbb_create(GBB_PROFILE_DMG_CPU_B, &scratch) != GBB_OK) return false;
    const bool ok = gbb_load_rom(scratch, rom, size) == GBB_OK &&
                    player_session_identify_rom(rom, size, out_identity) &&
                    player_session_classify_cartridge(scratch, out_identity);
    gbb_destroy(scratch);
    return ok;
}

static bool write_smoke_rom(char *out_path, size_t path_capacity,
                            player_save_identity *out_identity) {
    static const uint8_t program[] = {
        0x3E, 0x0A,             /* LD A,$0A: enable cartridge RAM */
        0xEA, 0x00, 0x00,       /* LD ($0000),A */
        0xFA, 0x00, 0xA0,       /* LD A,($A000) */
        0xFE, 0x5A,             /* CP $5A */
        0x28, 0x06,             /* JR Z,success */
        0x3E, 0x5A,             /* first process stores the marker */
        0xEA, 0x00, 0xA0,
        0x76,
        0x3E, 0x01,             /* resumed process reaches success */
        0xEA, 0x00, 0xC0,
        0x76
    };
    uint8_t rom[32768];
    memset(rom, 0, sizeof(rom));
    memcpy(rom + 0x100u, program, sizeof(program));
    rom[0x147u] = 0x03u;
    rom[0x148u] = 0x00u;
    rom[0x149u] = 0x02u;
    uint8_t checksum = 0u;
    for (size_t i = 0x134u; i <= 0x14Cu; ++i)
        checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14Du] = checksum;
    if (!identify_rom_with_core(rom, sizeof(rom), out_identity)) return false;

    char template_path[] = "/tmp/gabbaboy-battery-smoke-XXXXXX";
    const int fd = mkstemp(template_path);
    if (fd < 0) return false;
    size_t written = 0u;
    while (written < sizeof(rom)) {
        const ssize_t count = write(fd, rom + written, sizeof(rom) - written);
        if (count > 0) written += (size_t)count;
        else if (count < 0 && errno == EINTR) continue;
        else break;
    }
    const int close_result = close(fd);
    if (written != sizeof(rom) || close_result != 0 ||
        strlen(template_path) + 1u > path_capacity) {
        (void)unlink(template_path);
        return false;
    }
    memcpy(out_path, template_path, strlen(template_path) + 1u);
    return true;
}

static bool start_smoke_battery_session(player *app, const char *rom_path) {
    memset(app, 0, sizeof(*app));
    app->save_lock_fd = -1;
    app->running = true;
    app->window_focused = true;
    atomic_init(&app->dialog_callback_done, false);
    atomic_init(&app->dialog_delivery_failed, false);
    return create_machine(app, rom_path);
}

static bool run_smoke_battery_guest(player *app, bool expect_resume) {
    const gbb_run_result result = gbb_run(app->machine, 512u, NULL, 0u);
    if (result.reason != GBB_STOP_HALTED_IDLE) return false;
    return (gbb_peek_ram(app->machine, 0xC000u) == 1u) == expect_resume;
}

static void send_smoke_transition_key(player *app, SDL_Scancode scancode) {
    SDL_KeyboardEvent key;
    SDL_zero(key);
    key.timestamp = SDL_GetTicksNS();
    key.scancode = scancode;
    handle_key(app, &key, true);
}

static bool run_save_transition_smoke(void) {
    char rom_path[256];
    player_save_identity identity;
    if (!write_smoke_rom(rom_path, sizeof(rom_path), &identity)) return false;
    player_session_remove_battery_file(&identity);

    player session;
    bool ok = start_smoke_battery_session(&session, rom_path);
    if (ok) {
        const gbb_run_result result = gbb_run(session.machine, 512u, NULL, 0u);
        ok = result.reason == GBB_STOP_HALTED_IDLE &&
             session.save_identity.saved_generation == 0u;
    }
    if (ok) {
        session.save_identity.persistence_enabled = false;
        begin_transition(&session, PLAYER_TRANSITION_QUIT, NULL);
        ok = session.pending_transition == PLAYER_TRANSITION_QUIT &&
             session.save_status_active &&
             strstr(session.save_status, "R retry") != NULL &&
             strstr(session.save_status, "C continue without saving") != NULL &&
             strstr(session.save_status, "Esc cancel") != NULL;
    }
    if (ok) {
        send_smoke_transition_key(&session, SDL_SCANCODE_ESCAPE);
        ok = session.running &&
             session.pending_transition == PLAYER_TRANSITION_NONE &&
             session.save_status_active &&
             strstr(session.save_status, "Press S to retry") != NULL;
    }
    if (ok) {
        session.save_identity.persistence_enabled = false;
        begin_transition(&session, PLAYER_TRANSITION_QUIT, NULL);
        session.save_identity.persistence_enabled = true;
        send_smoke_transition_key(&session, SDL_SCANCODE_R);
        ok = !session.running &&
             session.pending_transition == PLAYER_TRANSITION_NONE &&
             !session.save_status_active;
    }
    session.skip_final_save = true;
    destroy_player(&session);

    if (ok) ok = start_smoke_battery_session(&session, rom_path) &&
                 run_smoke_battery_guest(&session, true);
    session.skip_final_save = true;
    destroy_player(&session);
    player_session_remove_battery_file(&identity);

    if (ok) ok = start_smoke_battery_session(&session, rom_path);
    if (ok) {
        const gbb_run_result result = gbb_run(session.machine, 512u, NULL, 0u);
        ok = result.reason == GBB_STOP_HALTED_IDLE;
    }
    if (ok) {
        session.save_identity.persistence_enabled = false;
        begin_transition(&session, PLAYER_TRANSITION_QUIT, NULL);
        ok = session.pending_transition == PLAYER_TRANSITION_QUIT &&
             session.save_status_active;
    }
    if (ok) {
        send_smoke_transition_key(&session, SDL_SCANCODE_C);
        ok = !session.running && session.skip_final_save &&
             session.pending_transition == PLAYER_TRANSITION_NONE;
    }
    session.skip_final_save = true;
    destroy_player(&session);

    if (ok) ok = start_smoke_battery_session(&session, rom_path) &&
                 run_smoke_battery_guest(&session, false);
    session.skip_final_save = true;
    destroy_player(&session);
    player_session_remove_battery_file(&identity);
    (void)unlink(rom_path);
    if (!ok) fputs("Battery transition retry/cancel/continue smoke failed\n", stderr);
    return ok;
}

static bool run_battery_smoke_guest(player *app, bool resume) {
    if (!app->save_identity.battery_backed ||
        !app->save_identity.persistence_enabled) return false;
    const gbb_run_result result = gbb_run(app->machine,
        PLAYER_BATTERY_SMOKE_HALF_DOTS, NULL, 0u);
    if (result.reason != GBB_STOP_HALTED_IDLE &&
        result.reason != GBB_STOP_BUDGET) {
        fprintf(stderr, "Battery smoke guest stopped with reason %d after %llu half-dots\n",
                (int)result.reason, (unsigned long long)result.consumed_half_dots);
        return false;
    }
    if (!resume) {
        if (app->save_identity.ram_size == 8192u &&
            gbb_peek_ram(app->machine, 0xC002u) == 0xE1u &&
            gbb_peek_ram(app->machine, 0xC000u) != 1u) {
            fputs("Battery fixture did not take its fresh-RAM branch\n", stderr);
            return false;
        }
        uint64_t generation = 0u;
        if (gbb_battery_generation(app->machine, &generation) != GBB_OK ||
            generation == 0u) {
            fputs("Battery smoke guest did not change cartridge RAM\n", stderr);
            return false;
        }
        char error[192];
        stamp_save_clock(app);
        if (!player_session_save_battery(app->machine, &app->save_identity,
                                         error, sizeof(error))) {
            fprintf(stderr, "Battery smoke save failed: %s\n", error);
            return false;
        }
        return true;
    }
    const bool continuation_marker =
        gbb_peek_ram(app->machine, 0xC001u) == 0xA5u &&
        gbb_peek_ram(app->machine, 0xC004u) == 1u;
    const bool smoke_rom_marker = gbb_peek_ram(app->machine, 0xC000u) == 1u;
    if (!continuation_marker && !smoke_rom_marker) {
        fputs("Fresh-process guest did not take the persisted-byte success path\n", stderr);
        return false;
    }
    return true;
}

static bool run_battery_child(const char *executable, const char *mode,
                              const char *rom_path) {
    char *const arguments[] = {(char *)executable, (char *)mode,
                               (char *)rom_path, NULL};
    pid_t child = 0;
    const int spawn_result = posix_spawnp(&child, executable, NULL, NULL,
                                          arguments, environ);
    if (spawn_result != 0) {
        fputs("Could not launch the bounded battery smoke child\n", stderr);
        return false;
    }
    struct timespec started;
    if (clock_gettime(CLOCK_MONOTONIC, &started) != 0) {
        (void)kill(child, SIGKILL);
        (void)waitpid(child, NULL, 0);
        return false;
    }
    for (;;) {
        int status = 0;
        const pid_t waited = waitpid(child, &status, WNOHANG);
        if (waited == child) return WIFEXITED(status) && WEXITSTATUS(status) == 0;
        if (waited < 0 && errno != EINTR) return false;
        struct timespec now;
        if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
            (void)kill(child, SIGKILL);
            (void)waitpid(child, NULL, 0);
            return false;
        }
        const int64_t elapsed_ns =
            (int64_t)(now.tv_sec - started.tv_sec) * INT64_C(1000000000) +
            (int64_t)now.tv_nsec - (int64_t)started.tv_nsec;
        if (elapsed_ns >= INT64_C(5000000000)) {
            (void)kill(child, SIGKILL);
            (void)waitpid(child, NULL, 0);
            fputs("Battery smoke child exceeded its 5-second process bound\n", stderr);
            return false;
        }
        const struct timespec pause = {0, 10000000};
        while (nanosleep(&pause, NULL) != 0 && errno == EINTR) { }
    }
}

static bool identify_smoke_rom(const char *rom_path,
                               player_save_identity *out_identity) {
    gbb_instance *machine = NULL;
    char *owned_path = NULL;
    char error[192];
    /* Authored-DMG battery smoke identity scratch instance: explicit DMG (D-26 as amended). */
    const bool created = gbb_create(GBB_PROFILE_DMG_CPU_B, &machine) == GBB_OK;
    const bool loaded = created && player_session_replace_rom(
        machine, &owned_path, rom_path, out_identity, error, sizeof(error));
    if (machine != NULL) gbb_destroy(machine);
    free(owned_path);
    return loaded && out_identity->battery_backed &&
           out_identity->ram_size == 8192u;
}

static bool run_battery_process_smoke(const char *executable,
                                      const char *fixture_rom_path) {
    char generated_rom_path[128];
    player_save_identity identity;
    const char *rom_path = fixture_rom_path;
    const bool generated_rom = fixture_rom_path == NULL;
    if (generated_rom) {
        if (!write_smoke_rom(generated_rom_path, sizeof(generated_rom_path),
                             &identity)) {
            fputs("Could not create the bounded battery smoke ROM\n", stderr);
            return false;
        }
        rom_path = generated_rom_path;
    } else if (!identify_smoke_rom(rom_path, &identity)) {
        fputs("Packaged battery fixture did not pass bounded cartridge validation\n",
              stderr);
        return false;
    }
    player_session_remove_battery_file(&identity);
    const bool stored = run_battery_child(executable, "--battery-smoke-store",
                                          rom_path);
    const bool resumed = stored && run_battery_child(
        executable, "--battery-smoke-resume", rom_path);
    player_session_remove_battery_file(&identity);
    if (generated_rom) (void)unlink(rom_path);
    if (!stored || !resumed) {
        fputs("Two-process battery continuation smoke failed\n", stderr);
        return false;
    }
    if (!generated_rom)
        puts("packaged MBC1 continuation fixture resumed in a fresh process");
    return true;
}

static bool run_smoke(player *app, const char *demo_rom_path,
                      const char *invalid_rom_path,
                      const char *executable,
                      const char *battery_fixture_path) {
    if (!verify_software_layouts()) return false;
    char title[PLAYER_TITLE_SIZE];
    format_window_title(app, title, sizeof(title));
    if ((strstr(title, "Running") == NULL && strstr(title, "Paused") == NULL) ||
        strstr(title, "Gain 100%") == NULL ||
        (strstr(title, "Audio ready") == NULL &&
         strstr(title, "Audio unavailable") == NULL)) {
        fprintf(stderr, "Player title is missing run, gain, or audio status: %s\n", title);
        return false;
    }
    if (!player_audio_adjust_gain(app->audio, 1)) {
        fputs("Player smoke could not raise the host gain\n", stderr);
        return false;
    }
    format_window_title(app, title, sizeof(title));
    const bool gain_visible = strstr(title, "Gain 110%") != NULL;
    if (!player_audio_adjust_gain(app->audio, -1)) {
        fputs("Player smoke could not restore the host gain\n", stderr);
        return false;
    }
    update_window_title(app);
    if (!gain_visible) {
        fputs("Player title did not update with the current host gain\n", stderr);
        return false;
    }
    if (!smoke_wait_for_demo_shade(app, 1u, "initial")) return false;
    if (!smoke_send_z(app, true) ||
        !smoke_wait_for_demo_shade(app, 2u, "while Z is held")) return false;
    if (gbb_peek_ram(app->machine, 0xC000u) != 1u) {
        fputs("Injected SDL Z-down did not reach the visible demo guest\n", stderr);
        return false;
    }
    if (!smoke_send_z(app, false) ||
        !smoke_wait_for_demo_shade(app, 1u, "after Z is released")) return false;
    if (gbb_peek_ram(app->machine, 0xC001u) != 1u) {
        fputs("Injected SDL Z-up did not reach the visible demo guest\n", stderr);
        return false;
    }
    if (!player_audio_clear(app->audio)) {
        fputs("Player smoke could not isolate the authored audio workload\n",
              stderr);
        return false;
    }
    if (!run_pulse_audio_smoke(app, demo_rom_path)) return false;
    if (gbb_peek_ram(app->machine, 0xC000) != 1 ||
        gbb_peek_ram(app->machine, 0xC001) != 1) {
        fputs("Injected A transitions did not reach the visible demo guest results\n", stderr);
        return false;
    }
    char *const original_path = app->current_rom_path;
    app->dialog_pending = true;
    app->dialog_was_paused = false;
    player_input_pause(&app->input);
    if (!push_dialog_result(app, PLAYER_DIALOG_SELECTED, invalid_rom_path) ||
        !pump_events(app) || app->dialog_pending ||
        app->current_rom_path != original_path ||
        gbb_peek_ram(app->machine, 0xC000) != 1 ||
        gbb_peek_ram(app->machine, 0xC001) != 1) {
        fputs("Injected invalid ROM replacement did not preserve the active session\n", stderr);
        return false;
    }

    char busy_rom_path[256];
    player_save_identity busy_identity;
    if (!write_smoke_rom(busy_rom_path, sizeof(busy_rom_path),
                         &busy_identity)) {
        fputs("Could not create the synthetic lock-conflict ROM\n", stderr);
        return false;
    }
    int busy_lock_fd = -1;
    char lock_error[192];
    const player_session_lock_result lock_result = player_session_lock_battery(
        &busy_identity, &busy_lock_fd, lock_error, sizeof(lock_error));
    if (lock_result != PLAYER_SESSION_LOCK_ACQUIRED) {
        (void)unlink(busy_rom_path);
        fprintf(stderr, "Could not stage the synthetic lock conflict: %s\n",
                lock_error);
        return false;
    }
    gbb_instance *const machine_before_busy_replace = app->machine;
    char *const path_before_busy_replace = app->current_rom_path;
    app->dialog_pending = true;
    app->dialog_was_paused = false;
    player_input_pause(&app->input);
    const bool busy_replace_preserved =
        push_dialog_result(app, PLAYER_DIALOG_SELECTED, busy_rom_path) &&
        pump_events(app) && !app->dialog_pending &&
        app->machine == machine_before_busy_replace &&
        app->current_rom_path == path_before_busy_replace &&
        gbb_peek_ram(app->machine, 0xC000) == 1 &&
        strstr(app->status, "Another GabbaBoy process") != NULL;
    player_session_unlock_battery(&busy_lock_fd);
    player_session_remove_battery_file(&busy_identity);
    (void)unlink(busy_rom_path);
    if (!busy_replace_preserved) {
        fputs("Busy battery replacement did not preserve the active session\n",
              stderr);
        return false;
    }

    char *const path_before_success = app->current_rom_path;
    app->dialog_pending = true;
    app->dialog_was_paused = false;
    player_input_pause(&app->input);
    if (!push_dialog_result(app, PLAYER_DIALOG_SELECTED, demo_rom_path) ||
        !pump_events(app) || app->dialog_pending ||
        app->current_rom_path == path_before_success ||
        strcmp(app->current_rom_path, demo_rom_path) != 0 ||
        gbb_peek_ram(app->machine, 0xC000) != 0 ||
        gbb_peek_ram(app->machine, 0xC001) != 0 ||
        app->input.guest_cursor_half_dots != 0 || app->input.pending_count != 0) {
        fputs("Injected valid ROM replacement did not reset the guest session\n", stderr);
        return false;
    }
    if (!advance_to(app, PLAYER_FRAME_HALF_DOTS, true) ||
        !update_frame(app, true) || !draw_frame(app)) return false;

    if (!run_battery_process_smoke(executable, battery_fixture_path)) return false;
    if (!run_save_transition_smoke()) return false;

    printf("player smoke passed: SDL Z-down rendered the darker demo tile and Z-up restored the lighter tile; replacement lock conflict preserved the session; save retry, cancel, and continue choices passed (frame=%llu)\n",
           (unsigned long long)app->displayed_generation);
    return true;
}

static bool script_scancode(uint8_t button, SDL_Scancode *scancode) {
    switch ((gbb_button)button) {
    case GBB_BUTTON_RIGHT: *scancode = SDL_SCANCODE_RIGHT; return true;
    case GBB_BUTTON_LEFT: *scancode = SDL_SCANCODE_LEFT; return true;
    case GBB_BUTTON_UP: *scancode = SDL_SCANCODE_UP; return true;
    case GBB_BUTTON_DOWN: *scancode = SDL_SCANCODE_DOWN; return true;
    case GBB_BUTTON_A: *scancode = SDL_SCANCODE_Z; return true;
    case GBB_BUTTON_B: *scancode = SDL_SCANCODE_X; return true;
    case GBB_BUTTON_START: *scancode = SDL_SCANCODE_RETURN; return true;
    case GBB_BUTTON_SELECT: *scancode = SDL_SCANCODE_RSHIFT; return true;
    default: return false;
    }
}

/* Scripted events enter as SDL key events whose timestamps map back to the exact script half-dot
 * (no skew), so player_input_key schedules them where the headless runner queues them. */
static bool script_deliver(void *context, const gbb_input_event *events, size_t count) {
    player *app = context;
    for (size_t i = 0u; i < count; ++i) {
        SDL_Scancode scancode;
        if ((events[i].kind != GBB_INPUT_BUTTON_PRESS &&
             events[i].kind != GBB_INPUT_BUTTON_RELEASE) ||
            !script_scancode(events[i].value, &scancode) ||
            events[i].at_half_dots < app->input.guest_anchor_half_dots) {
            fputs("Script event cannot be expressed as a keyboard event\n", stderr);
            return false;
        }
        uint64_t elapsed_ns = 0u;
        if (!player_input_half_dots_to_nanoseconds(
                events[i].at_half_dots - app->input.guest_anchor_half_dots, &elapsed_ns) ||
            app->input.host_anchor_ns > UINT64_MAX - elapsed_ns) {
            fputs("Script event time cannot be converted to a bounded SDL timestamp\n", stderr);
            return false;
        }
        const Uint32 type = events[i].kind == GBB_INPUT_BUTTON_PRESS
            ? SDL_EVENT_KEY_DOWN : SDL_EVENT_KEY_UP;
        if (!push_key(app, type, scancode, app->input.host_anchor_ns + elapsed_ns)) {
            fprintf(stderr, "Could not push a scripted SDL key event: %s\n", SDL_GetError());
            return false;
        }
    }
    if (!pump_events(app) || app->user_paused) {
        fputs("Scripted key events were not accepted by the keyboard input path\n", stderr);
        return false;
    }
    return true;
}

static void script_progress(void *context, uint64_t actual_half_dots) {
    player *app = context;
    player_input_reconcile(&app->input, actual_half_dots);
}

/* Exit code: 0 pass, 1 predicate or audio miss, 2 bad input or setup. */
static int run_script_smoke(player *app, const char *rom_path, const char *script_path) {
    player_script_smoke smoke;
    char error[192];
    if (player_script_smoke_prepare(&smoke, rom_path, script_path, error, sizeof(error)) != 0) {
        fprintf(stderr, "%s\n", error);
        return 2;
    }
    int code = 2;
    /* No save files, no persistence: the diagnostic never writes player state. Set before any
     * fallible step so every early exit, including an identity mismatch after the ROM load has
     * filled save_identity, skips the final battery save. */
    app->skip_final_save = true;
    gbb_profile script_profile;
    uint32_t script_info_flags = 0u;
    if (!player_session_probe_profile(rom_path, app->player_model, &script_profile,
                                      &script_info_flags, error, sizeof(error))) {
        fprintf(stderr, "Could not load the ROM: %s\n", error);
        goto done;
    }
    if (gbb_create(script_profile, &app->machine) != GBB_OK) {
        fputs("Could not create the machine\n", stderr);
        goto done;
    }
    if (!player_session_replace_rom(app->machine, &app->current_rom_path, rom_path,
                                    &app->save_identity, error, sizeof(error))) {
        fprintf(stderr, "Could not load the ROM: %s\n", error);
        goto done;
    }
    uint8_t expected_identity[32];
    for (size_t i = 0u; i < sizeof(expected_identity); ++i) {
        unsigned byte;
        if (sscanf(smoke.rom_sha256 + i * 2u, "%2x", &byte) != 1) goto done;
        expected_identity[i] = (uint8_t)byte;
    }
    if (memcmp(expected_identity, app->save_identity.rom_sha256, sizeof(expected_identity)) != 0) {
        fputs("The ROM changed between validation and load\n", stderr);
        goto done;
    }
    app->dialog_event_type = SDL_RegisterEvents(1);
    player_input_reset(&app->input, SDL_GetTicksNS());

    player_script_smoke_result result;
    if (!player_script_smoke_run(&smoke, app->machine, app->audio, script_deliver,
                                 script_progress, app, &result)) {
        fputs("Could not allocate the smoke stepper\n", stderr);
        goto done;
    }
    const bool hit = result.status == GBB_ACCEPT_DRIVE_HIT;
    printf("smoke_report rom_sha256=%s half_dots=%llu predicate=%s pcm_nonsilent=%d pcm_sha256=%s\n",
           smoke.rom_sha256, (unsigned long long)(hit ? result.t_hit_half_dots : 0u),
           hit ? "pass" : "fail", result.pcm_nonsilent ? 1 : 0, result.pcm_sha256);
    code = hit && result.pcm_nonsilent ? 0 : 1;
done:
    player_script_smoke_release(&smoke);
    return code;
}

/* D-30: headless colour smoke. Renders a CGB ROM through the same profile selection, RGB555
 * expansion, RGBA32 texture and software renderer as the windowed player, then prints digests and
 * spot pixels read back from the rendered surface. Exit code: 0 completed, 1 frame or surface
 * failure, 2 bad input or setup. It never touches saves. */
#define PLAYER_COLOUR_SMOKE_FRAMES 30u

static int run_colour_smoke(player *app, const char *rom_path) {
    char error[192];
    gbb_profile profile;
    uint32_t info_flags = 0u;
    app->skip_final_save = true;
    if (!player_session_probe_profile(rom_path, app->player_model, &profile, &info_flags,
                                      error, sizeof(error))) {
        fprintf(stderr, "Could not load the ROM: %s\n", error);
        return 2;
    }
    if (profile != GBB_PROFILE_CGB_CPU_E) {
        fputs("smoke-colour needs the CGB profile (use --model cgb or --model auto with a CGB ROM)\n",
              stderr);
        return 2;
    }
    if (gbb_create(profile, &app->machine) != GBB_OK) {
        fputs("Could not create the machine\n", stderr);
        return 2;
    }
    if (!player_session_replace_rom(app->machine, &app->current_rom_path, rom_path,
                                    &app->save_identity, error, sizeof(error))) {
        fprintf(stderr, "Could not load the ROM: %s\n", error);
        return 2;
    }
    if (!create_video(app, true)) return 2;
    player_input_reset(&app->input, SDL_GetTicksNS());
    for (unsigned frame = 0u; frame < PLAYER_COLOUR_SMOKE_FRAMES; ++frame) {
        /* Nothing plays the PCM here; clearing keeps the bounded queue from stalling the guest. */
        (void)player_audio_clear(app->audio);
        if (!smoke_render_next_frame(app)) return 1;
    }
    if (app->displayed_generation == 0u) {
        fputs("smoke-colour: no frame was uploaded\n", stderr);
        return 1;
    }
    char title[PLAYER_TITLE_SIZE];
    format_window_title(app, title, sizeof(title));
    const char *token = machine_model_token(app);
    char padded[32];
    (void)snprintf(padded, sizeof(padded), " | %s | ", token);
    if (strstr(title, padded) == NULL) {
        fprintf(stderr, "smoke-colour: window title lacks the model token: %s\n", title);
        return 1;
    }
    char digest[65];
    gbb_accept_sha256_hex(app->last_rgba, sizeof(app->last_rgba), digest);
    static uint8_t seen[(1u << 15) / 8u];
    memset(seen, 0, sizeof(seen));
    unsigned distinct = 0u;
    for (size_t i = 0u; i < PLAYER_FRAME_WIDTH * PLAYER_FRAME_HEIGHT; ++i) {
        const uint8_t *px = app->last_rgba + i * 4u;
        const unsigned key = (unsigned)(px[0] >> 3) | ((unsigned)(px[1] >> 3) << 5) |
                             ((unsigned)(px[2] >> 3) << 10);
        if ((seen[key >> 3] & (1u << (key & 7u))) == 0u) {
            seen[key >> 3] |= (uint8_t)(1u << (key & 7u));
            ++distinct;
        }
    }
    /* frame_destination is in logical units; the surface is in output pixels. */
    SDL_FRect presentation;
    if (!SDL_GetRenderLogicalPresentationRect(app->renderer, &presentation)) {
        fprintf(stderr, "smoke-colour: SDL_GetRenderLogicalPresentationRect: %s\n", SDL_GetError());
        return 1;
    }
    if (!SDL_LockSurface(app->surface)) {
        fprintf(stderr, "smoke-colour: could not lock the rendered surface: %s\n", SDL_GetError());
        return 1;
    }
    printf("smoke_colour rgba_sha256=%s distinct=%u title_token=%s spot=", digest, distinct, token);
    /* Quadrant centres of the ten 16x16 cells of colour-attr.gb, read from the rendered surface
     * at the integer-scaled position of each frame pixel. */
    for (unsigned cell = 0u; cell < 10u; ++cell) {
        for (unsigned quadrant = 0u; quadrant < 4u; ++quadrant) {
            const unsigned x = cell * 16u + 1u + (quadrant & 1u) * 4u;
            const unsigned y = 1u + (quadrant >> 1) * 4u;
            const float scale = presentation.w / (float)PLAYER_FRAME_WIDTH;
            const int sx = (int)(presentation.x + ((float)x + 0.5f) * scale);
            const int sy = (int)(presentation.y + ((float)y + 0.5f) * scale);
            if (sx < 0 || sy < 0 || sx >= app->surface->w || sy >= app->surface->h) {
                SDL_UnlockSurface(app->surface);
                fputs("smoke-colour: spot outside the rendered surface\n", stderr);
                return 1;
            }
            const uint8_t *pixel = (const uint8_t *)app->surface->pixels +
                (size_t)sy * (size_t)app->surface->pitch + (size_t)sx * 4u;
            printf("%u,%u:%02x%02x%02x;", x, y, pixel[0], pixel[1], pixel[2]);
        }
    }
    SDL_UnlockSurface(app->surface);
    putchar('\n');
    return 0;
}

static void destroy_player(player *app) {
    for (unsigned i = 0; i < PLAYER_INPUT_GAMEPAD_CAPACITY; ++i) {
        if (app->gamepads[i].handle != NULL)
            SDL_CloseGamepad(app->gamepads[i].handle);
        app->gamepads[i] = (player_gamepad){0};
    }
    if (app->machine != NULL && app->save_identity.battery_backed &&
        !app->skip_final_save) {
        if (!attempt_battery_save(app, false)) {
            fprintf(stderr, "Battery save failed at exit: %s\n",
                    app->save_status);
            app->save_flush_failed = true;
        }
    }
    if (app->texture != NULL) SDL_DestroyTexture(app->texture);
    if (app->renderer != NULL) SDL_DestroyRenderer(app->renderer);
    if (app->window != NULL) SDL_DestroyWindow(app->window);
    if (app->surface != NULL) SDL_DestroySurface(app->surface);
    if (app->machine != NULL) gbb_destroy(app->machine);
    slots_detach(app);
    player_session_unlock_battery(&app->save_lock_fd);
    player_audio_destroy(app->audio);
    free(app->current_rom_path);
    free(app->pending_rom_path);
    app->texture = NULL;
    app->renderer = NULL;
    app->window = NULL;
    app->surface = NULL;
    app->machine = NULL;
    app->current_rom_path = NULL;
    app->pending_rom_path = NULL;
}

static const char player_usage[] =
    "usage: %s [--model auto|dmg|cgb] [--help | --smoke [demo-rom invalid-rom] | --smoke-package invalid-rom [--input-script script rom] | --smoke-colour rom | --audio-dummy-smoke | --audio-measure frame|792 demo-rom | --audio-device-status | --battery-smoke-store|--battery-smoke-resume rom [--clock-unix seconds]]\n";

int main(int argc, char **argv) {
    /* D-26: an optional leading --model V, exactly auto, dmg or cgb (default dmg). It is consumed
     * here so the rest of the argument grammar is unchanged; argv[0] moves up beside it. */
    player_model selected_model = PLAYER_MODEL_DMG;
    if (argc >= 2 && strcmp(argv[1], "--model") == 0) {
        if (argc < 3) {
            fprintf(stderr, player_usage, argv[0]);
            return 2;
        }
        if (strcmp(argv[2], "auto") == 0) selected_model = PLAYER_MODEL_AUTO;
        else if (strcmp(argv[2], "dmg") == 0) selected_model = PLAYER_MODEL_DMG;
        else if (strcmp(argv[2], "cgb") == 0) selected_model = PLAYER_MODEL_CGB;
        else {
            fprintf(stderr, player_usage, argv[0]);
            return 2;
        }
        argv[2] = argv[0];
        argv += 2;
        argc -= 2;
    }
    const bool colour_smoke = argc == 3 && strcmp(argv[1], "--smoke-colour") == 0;
    const bool help_requested = argc == 2 && strcmp(argv[1], "--help") == 0;
    const bool smoke = argc >= 2 && strcmp(argv[1], "--smoke") == 0;
    const bool audio_dummy_smoke = argc == 2 &&
        strcmp(argv[1], "--audio-dummy-smoke") == 0;
    const bool audio_measure = argc == 4 &&
        strcmp(argv[1], "--audio-measure") == 0;
    const bool audio_device_status = argc == 2 &&
        strcmp(argv[1], "--audio-device-status") == 0;
    const bool package_smoke = argc == 3 &&
                               strcmp(argv[1], "--smoke-package") == 0;
    const bool script_smoke = argc == 6 &&
                              strcmp(argv[1], "--smoke-package") == 0 &&
                              strcmp(argv[3], "--input-script") == 0;
    const bool battery_store = (argc == 3 || argc == 5) &&
                               strcmp(argv[1], "--battery-smoke-store") == 0;
    const bool battery_resume = (argc == 3 || argc == 5) &&
                                strcmp(argv[1], "--battery-smoke-resume") == 0;
    const bool battery_smoke = battery_store || battery_resume;
    /* D-21: --clock-unix <i64> is accepted only after the ROM of a battery
     * smoke mode; any other appearance, or a value that is not a complete
     * base-10 int64, is a usage error. */
    bool clock_flag_seen = false;
    for (int i = 1; i < argc; ++i)
        if (strcmp(argv[i], "--clock-unix") == 0) clock_flag_seen = true;
    bool clock_override = false;
    int64_t clock_override_unix = 0;
    bool clock_flag_ok = !clock_flag_seen;
    if (battery_smoke && argc == 5 && strcmp(argv[3], "--clock-unix") == 0) {
        /* strtoll also skips leading whitespace and takes '+'; the flag accepts only an optional
           '-' followed by decimal digits, so check the first digit before parsing. */
        const char *digits = argv[4][0] == '-' ? argv[4] + 1 : argv[4];
        char *end = NULL;
        errno = 0;
        const long long parsed = strtoll(argv[4], &end, 10);
        if (digits[0] >= '0' && digits[0] <= '9' && end != NULL && *end == '\0' && errno == 0) {
            clock_override = true;
            clock_override_unix = (int64_t)parsed;
            clock_flag_ok = true;
        }
    }
    if ((smoke && argc != 2 && argc != 4) ||
        (audio_measure && argc != 4) ||
        (package_smoke && argc != 3) ||
        (battery_smoke && argc != 3 && !clock_override) ||
        !clock_flag_ok ||
        (!help_requested && !smoke && !audio_dummy_smoke && !audio_measure && !audio_device_status &&
         !package_smoke && !battery_smoke && !script_smoke && !colour_smoke && argc > 1)) {
        fprintf(stderr, player_usage, argv[0]);
        return 2;
    }
    if (help_requested) {
        print_player_help();
        return 0;
    }
    const char *requested_demo_rom = battery_smoke ? argv[2] :
        (smoke && argc == 4 ? argv[2] : NULL);
    const char *invalid_rom = smoke && argc == 4 ? argv[3] :
        (package_smoke ? argv[2] : GABBABOY_PLAYER_INVALID_ROM);

    player app;
    memset(&app, 0, sizeof(app));
    app.save_lock_fd = -1;
    app.player_model = selected_model;
    app.clock_override = clock_override;
    app.clock_override_unix = clock_override_unix;
    app.running = true;
    app.needs_redraw = true;
    app.window_focused = true;
    atomic_init(&app.dialog_callback_done, false);
    atomic_init(&app.dialog_delivery_failed, false);
    Uint32 init_flags = SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMEPAD;
    if (smoke || audio_dummy_smoke || package_smoke || battery_smoke ||
        audio_measure || script_smoke || colour_smoke)
        init_flags = SDL_INIT_EVENTS | SDL_INIT_AUDIO;
    else if (audio_device_status)
        init_flags = SDL_INIT_AUDIO;
    if (!SDL_Init(init_flags)) {
        fprintf(stderr, "SDL_Init: %s\n", SDL_GetError());
        return 1;
    }
    if (audio_dummy_smoke) {
        const bool passed = run_audio_dummy_smoke();
        SDL_Quit();
        return passed ? 0 : 1;
    }
    if (audio_measure) {
        const bool passed = run_audio_measure(argv[2], argv[3]);
        SDL_Quit();
        return passed ? 0 : 1;
    }
    if (audio_device_status) {
        report_default_audio_device();
        SDL_Quit();
        return 0;
    }
    app.audio = player_audio_create();
    if (app.audio == NULL || !player_audio_available(app.audio)) {
        set_status(&app,
            "Audio unavailable; PCM is discarded and counted without a queue");
        fputs("Audio unavailable; PCM is discarded and counted without a queue\n",
              stderr);
    }
    if (colour_smoke) {
        const int code = run_colour_smoke(&app, argv[2]);
        destroy_player(&app);
        SDL_Quit();
        return code;
    }
    if (script_smoke) {
        const int code = run_script_smoke(&app, argv[5], argv[4]);
        destroy_player(&app);
        SDL_Quit();
        return code;
    }
    char *demo_rom_path = resolve_demo_rom_path(requested_demo_rom,
                                                 package_smoke);
    if (demo_rom_path == NULL) {
        fputs("Could not resolve the packaged demo ROM\n", stderr);
        SDL_Quit();
        return 1;
    }
    char *battery_fixture_path = package_smoke
        ? packaged_battery_rom_path() : NULL;
    if (package_smoke && battery_fixture_path == NULL) {
        fputs("Could not resolve the packaged MBC1 continuation fixture\n", stderr);
        free(demo_rom_path);
        SDL_Quit();
        return 1;
    }
    if (!create_machine(&app, demo_rom_path)) {
        destroy_player(&app);
        free(battery_fixture_path);
        free(demo_rom_path);
        SDL_Quit();
        return 1;
    }
    app.dialog_event_type = SDL_RegisterEvents(1);
    if (app.dialog_event_type == (Uint32)-1) {
        fprintf(stderr, "SDL_RegisterEvents: %s\n", SDL_GetError());
        destroy_player(&app);
        free(battery_fixture_path);
        free(demo_rom_path);
        SDL_Quit();
        return 1;
    }
    if (battery_smoke) {
        const bool battery_passed = !app.save_flush_failed &&
            run_battery_smoke_guest(&app, battery_resume);
        if (!battery_passed && app.save_identity.battery_backed &&
            !app.save_identity.persistence_enabled)
            fputs("Battery smoke could not load a clean save state\n", stderr);
        destroy_player(&app);
        free(battery_fixture_path);
        free(demo_rom_path);
        SDL_Quit();
        return battery_passed && !app.save_flush_failed ? 0 : 1;
    }
    if (!create_video(&app, smoke || package_smoke)) {
        destroy_player(&app);
        free(battery_fixture_path);
        free(demo_rom_path);
        SDL_Quit();
        return 1;
    }
    player_input_reset(&app.input, SDL_GetTicksNS());
    if (app.status[0] == '\0') set_status(&app, "Ready");
    else update_window_title(&app);

    bool passed = true;
    if (smoke || package_smoke) {
        passed = run_smoke(&app, demo_rom_path, invalid_rom, argv[0],
                           battery_fixture_path);
    } else {
        while (app.running) {
            if (!pump_events(&app)) { passed = false; break; }
            if (!app.running) break;
            uint64_t target_half_dots;
            if (!app.input.paused &&
                !player_input_guest_target(&app.input, SDL_GetTicksNS(),
                                           &target_half_dots)) {
                player_input_pause(&app.input);
                fputs("Input paused because the host clock exceeds the guest timeline.\n",
                      stderr);
            }
            if (!app.input.paused) {
                const uint64_t cursor = app.input.guest_cursor_half_dots;
                const uint64_t bounded_target = cursor >
                    UINT64_MAX - PLAYER_FRAME_HALF_DOTS
                    ? UINT64_MAX : cursor + PLAYER_FRAME_HALF_DOTS;
                if (target_half_dots > bounded_target)
                    target_half_dots = bounded_target;
                if (!advance_to(&app, target_half_dots, false)) {
                    passed = false;
                    break;
                }
                if (app.input.release_pending_buttons != 0u) {
                    const gbb_error retried = player_input_retry_focus_releases(
                        &app.input, app.machine, SDL_GetTicksNS());
                    if (retried != GBB_OK && retried != GBB_EVENT_QUEUE_FULL) {
                        player_input_pause(&app.input);
                        app.user_paused = true;
                        set_status(&app, "Input paused while a release could not be queued");
                    }
                }
            }
            update_battery_save(&app);
            if (!update_frame(&app, false) ||
                (app.needs_redraw && !draw_frame(&app))) {
                passed = false;
                break;
            }
            SDL_Delay(1);
        }
    }
    destroy_player(&app);
    free(battery_fixture_path);
    free(demo_rom_path);
    SDL_Quit();
    return passed && !app.save_flush_failed ? 0 : 1;
}
