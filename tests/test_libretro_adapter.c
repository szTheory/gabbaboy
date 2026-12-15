/* A fake libretro frontend: only retro_* entry points are called, and everything the adapter delivers is
 * recorded by the callbacks below. ROMs are built at run time; nothing binary is committed.
 *
 * Every failing check prints "FAIL <case>: file:line expr" and exits 1, so a mutated adapter is told apart
 * from a crash. Unknown case names exit 2. */
#include "libretro.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { WIDTH = 160, HEIGHT = 144, ROM_BYTES = 32768, FRAME_HALF_DOTS = 140448 };

static const char *g_case = "?";
static const char *g_info_path;

#define REQUIRE(x) do { if (!(x)) { \
    printf("FAIL %s: %s:%d %s\n", g_case, __FILE__, __LINE__, #x); return 1; \
} } while (0)

static struct {
    unsigned video_calls;
    uint64_t audio_frames;
    uint32_t pixels[WIDTH * HEIGHT];
} seen;

static bool environment(unsigned command, void *data)
{
    if (command == RETRO_ENVIRONMENT_SET_PIXEL_FORMAT)
        return *(const enum retro_pixel_format *)data == RETRO_PIXEL_FORMAT_XRGB8888;
    return command == RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS;
}

static void video(const void *data, unsigned width, unsigned height, size_t pitch)
{
    ++seen.video_calls;
    if (data == NULL || width != WIDTH || height != HEIGHT)
        return;
    for (size_t y = 0; y < HEIGHT; ++y)
        memcpy(seen.pixels + y * WIDTH, (const uint8_t *)data + y * pitch, WIDTH * sizeof(seen.pixels[0]));
}

static size_t audio_batch(const int16_t *samples, size_t frames)
{
    (void)samples;
    seen.audio_frames += frames;
    return frames;
}

static void input_poll(void) {}

static int16_t input_state(unsigned port, unsigned device, unsigned index, unsigned id)
{
    (void)port;
    (void)device;
    (void)index;
    (void)id;
    return 0;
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

/* Fill in the header checksum and hand the image to the adapter as a frontend would. */
static int start(uint8_t *rom)
{
    uint8_t checksum = 0;
    for (size_t i = 0x134; i <= 0x14C; ++i)
        checksum = (uint8_t)(checksum - rom[i] - 1u);
    rom[0x14D] = checksum;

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
        /* 48000 Hz over one frame is 803.6 samples. */
        REQUIRE(seen.audio_frames - audio_before >= 802u && seen.audio_frames - audio_before <= 806u);
    }
    REQUIRE(seen.video_calls == 600u);
    const uint64_t expected = UINT64_C(600) * 48000u * FRAME_HALF_DOTS / 8388608u;
    REQUIRE(seen.audio_frames + 1u >= expected && seen.audio_frames <= expected + 1u);

    const uint8_t *save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(save != NULL && retro_get_memory_size(RETRO_MEMORY_SAVE_RAM) >= 2u);
    const unsigned counted = (unsigned)save[0] | (unsigned)save[1] << 8;
    REQUIRE(counted >= 599u && counted <= 601u);
    retro_deinit();
    return 0;
}

/* The frontend fills SAVE_RAM with bytes the core refuses (the clock block has the wrong magic). The guest
 * writes cartridge RAM and turns the screen dark once the value reads back, so the write really happened. */
static int refused_import(void)
{
    static const uint8_t program[] = {
        0xAF, 0xE0, 0x47,       /* XOR A; LDH (BGP),A        white */
        0x3E, 0x0A,             /* LD A,$0A */
        0xEA, 0x00, 0x00,       /* LD ($0000),A              enable cartridge RAM */
        0x3E, 0x42,             /* LD A,$42 */
        0xEA, 0x00, 0xA0,       /* LD ($A000),A */
        0xFA, 0x00, 0xA0,       /* LD A,($A000) */
        0xFE, 0x42,             /* CP $42 */
        0x20, 0xF4,             /* JR NZ,-12 */
        0x3E, 0xFF, 0xE0, 0x47, /* LD A,$FF; LDH (BGP),A     dark */
        0x18, 0xEE,             /* JR -18 */
    };
    static uint8_t before[9000];
    uint8_t *rom = make_rom(0x10, 0x02); /* MBC3 with timer, 8 KiB of battery RAM */
    REQUIRE(rom != NULL);
    memcpy(rom + 0x150, program, sizeof(program));
    REQUIRE(start(rom) == 0);

    uint8_t *save = retro_get_memory_data(RETRO_MEMORY_SAVE_RAM);
    const size_t size = retro_get_memory_size(RETRO_MEMORY_SAVE_RAM);
    REQUIRE(save != NULL && size > 8192u && size <= sizeof(before));
    memset(save, 0x5A, size);
    memcpy(before, save, size);
    for (unsigned frame = 0; frame < 60u; ++frame)
        retro_run();
    REQUIRE(every_pixel_is(0x000000u));
    REQUIRE(retro_get_memory_data(RETRO_MEMORY_SAVE_RAM) == save);
    REQUIRE(memcmp(save, before, size) == 0);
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
    REQUIRE(info_value("display_version", value, sizeof(value)) && strcmp(value, info.library_version) == 0);
    REQUIRE(info_value("supported_extensions", value, sizeof(value)));
    REQUIRE(strcmp(value, info.valid_extensions) == 0);
    static const char *const required[] = {"gb", "gbc", "dmg", "cgb"};
    for (size_t i = 0; i < sizeof(required) / sizeof(required[0]); ++i)
        REQUIRE(has_extension(value, required[i]));
    return 0;
}

int main(int argc, char **argv)
{
    static const struct {
        const char *name;
        int (*run)(void);
    } cases[] = {
        {"unmapped_read", unmapped_read},
        {"halt_frames", halt_frames},
        {"refused_import", refused_import},
        {"content_info", content_info},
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
