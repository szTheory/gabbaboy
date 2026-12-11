#!/usr/bin/env python3
"""Drive the packaged core through the libretro frontend callbacks."""
import ctypes as c
from pathlib import Path
import sys


class GameInfo(c.Structure):
    _fields_ = [("path", c.c_char_p), ("data", c.c_void_p),
                ("size", c.c_size_t), ("meta", c.c_char_p)]


def main():
    core_path, demo_path, cgb_path = map(Path, sys.argv[1:])
    core = c.CDLL(str(core_path.resolve()))
    core.retro_load_game.argtypes = (c.POINTER(GameInfo),)
    core.retro_load_game.restype = c.c_bool
    core.retro_get_memory_data.argtypes = (c.c_uint,)
    core.retro_get_memory_data.restype = c.POINTER(c.c_uint8)
    core.retro_get_memory_size.argtypes = (c.c_uint,)
    core.retro_get_memory_size.restype = c.c_size_t

    pixel_formats = []
    input_queries = set()
    picture = None
    audible = [False, False]
    audio_samples = 0
    button = None

    @c.CFUNCTYPE(c.c_bool, c.c_uint, c.c_void_p)
    def environment(command, data):
        if command == 10:  # RETRO_ENVIRONMENT_SET_PIXEL_FORMAT
            pixel_formats.append(c.cast(data, c.POINTER(c.c_int))[0])
            return pixel_formats[-1] == 1  # RETRO_PIXEL_FORMAT_XRGB8888
        return command == 11  # RETRO_ENVIRONMENT_SET_INPUT_DESCRIPTORS

    @c.CFUNCTYPE(None, c.c_void_p, c.c_uint, c.c_uint, c.c_size_t)
    def video(data, width, height, pitch):
        nonlocal picture
        picture = (width, height, pitch, c.string_at(data, pitch * height))

    @c.CFUNCTYPE(c.c_size_t, c.POINTER(c.c_int16), c.c_size_t)
    def batch(data, frames):
        nonlocal audio_samples
        audio_samples += frames
        for channel in range(2):
            audible[channel] |= any(data[i] for i in range(channel, 2 * frames, 2))
        return frames

    @c.CFUNCTYPE(None)
    def poll():
        pass

    @c.CFUNCTYPE(c.c_int16, c.c_uint, c.c_uint, c.c_uint, c.c_uint)
    def input_state(port, device, index, control):
        input_queries.add((port, device, index, control))
        return int(control == button)

    def load(path, data):
        buffer = c.create_string_buffer(data)
        return core.retro_load_game(c.byref(GameInfo(str(path).encode(),
                                                    c.addressof(buffer), len(data), None)))

    def run(frames):
        for _ in range(frames):
            core.retro_run()

    core.retro_set_environment(environment)
    core.retro_set_video_refresh(video)
    core.retro_set_audio_sample_batch(batch)
    core.retro_set_input_poll(poll)
    core.retro_set_input_state(input_state)
    core.retro_init()
    assert not load(demo_path, b"not a ROM")
    demo = demo_path.read_bytes()
    assert load(demo_path, demo)
    assert core.retro_get_memory_size(0) == 8192  # RETRO_MEMORY_SAVE_RAM
    save = core.retro_get_memory_data(0)
    save[0] = 0x29  # Same write path used by RetroArch to restore a save.
    run(24)
    assert pixel_formats[-1] == 1
    assert picture[:3] == (160, 144, 640)
    assert len(set(picture[3])) > 1 and b"\xAA\xAA\xAA\x00" in picture[3]
    assert all(audible) and 19000 < audio_samples < 19700
    assert save[0] == 0x29
    normal = picture[3]

    # B, Select, Start, directions, A. Every standard RetroPad control
    # must reach the guest, and every release must restore the picture.
    for index, control in enumerate((0, 2, 3, 4, 5, 6, 7, 8), 1):
        audible[:] = (False, False)
        button = control
        run(4)
        assert picture[3] != normal and all(audible) and save[0] == 0x29 + index, control
        button = None
        run(4)
        assert picture[3] == normal, control
        assert (0, 1, 0, control) in input_queries

    saved = c.string_at(save, 8192)
    core.retro_unload_game()
    assert core.retro_get_memory_size(0) == 0
    assert load(demo_path, demo)
    c.memmove(core.retro_get_memory_data(0), saved, len(saved))
    run(2)
    assert c.string_at(core.retro_get_memory_data(0), len(saved)) == saved

    assert load(cgb_path, cgb_path.read_bytes())
    run(4)
    assert picture[:3] == (160, 144, 640)
    assert picture[3] != normal
    core.retro_unload_game()

    locked = bytearray(demo)
    locked[0x100] = 0xD3  # DMG's undefined instruction enters CPU lockup.
    assert load(demo_path, bytes(locked))
    run(2)
    core.retro_deinit()
    print("PASS DMG and CGB loads, picture, stereo audio, eight RetroPad controls, "
          "battery restore and round-trip, invalid ROM and CPU lockup controls")


if __name__ == "__main__":
    main()
