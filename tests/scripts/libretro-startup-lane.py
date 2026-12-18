#!/usr/bin/env python3
"""Drive one libretro core from startup to gameplay and record what happened.

Run it once per core (preview, candidate, reference) with the same ROM and script.
Steps wait on scenes, not call numbers, so cores with different boot timing stay comparable.
Carts, landmarks and captures belong outside Git.

Script: a JSON list of steps, each one of
  {"run": N}                          advance N calls
  {"settle": N, "max": M}             wait until the picture is unchanged for N calls
  {"until": "name", "max": M}         wait until the picture matches a landmark
  {"press": ["start"], "frames": N}   hold buttons
  {"capture": "name"}                 save a PNG and a landmark
  {"respond": ["right"], "frames": N} input changes the picture compared with idling from the same state
  {"restore": N}                      a save state replays N calls identically
  {"latency": {"button": "right", "frames": N}} frames from the press to the first frame that differs from idling
"""
import argparse, ctypes as C, hashlib, json, pathlib, struct, subprocess, sys, zlib

BUTTONS = {"b": 0, "select": 2, "start": 3, "up": 4, "down": 5, "left": 6, "right": 7, "a": 8}
MATCH = 12  # mean fingerprint difference (0-255) still counted as the same scene


class GameInfo(C.Structure):
    _fields_ = [("path", C.c_char_p), ("data", C.c_void_p), ("size", C.c_size_t), ("meta", C.c_char_p)]


class Fail(Exception):
    pass


def png(path, width, height, rgb):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    rows = b"".join(b"\0" + rgb[y * width * 3:(y + 1) * width * 3] for y in range(height))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def fingerprint(width, height, rgb):
    """20x18 block brightness, contrast-stretched so palettes and colour correction matter less."""
    cells = []
    for by in range(18):
        for bx in range(20):
            total = count = 0
            for y in range(by * height // 18, (by + 1) * height // 18):
                for x in range(bx * width // 20, (bx + 1) * width // 20):
                    r, g, b = rgb[(y * width + x) * 3:(y * width + x) * 3 + 3]
                    total += 2 * r + 5 * g + b
                    count += 8
            cells.append(total // max(count, 1))
    low, high = min(cells), max(cells)
    if high - low < 8:  # blank screen: keep the level so white and black stay different
        return cells
    return [(v - low) * 255 // (high - low) for v in cells]


def distance(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


class Core:
    def __init__(self, core, rom, out, idle):
        self.lib = C.CDLL(str(pathlib.Path(core).resolve()))
        self.idle, self.held, self.calls, self.start_query = idle, frozenset(), 0, None
        self.format, self.frame = 0, (160, 144, bytes(160 * 144 * 3))
        self.directory = C.c_char_p(str(out.resolve()).encode())
        env = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)(self.environment)
        video = C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)(self.video)
        audio = C.CFUNCTYPE(None, C.c_int16, C.c_int16)(lambda left, right: None)
        batch = C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)(lambda data, frames: frames)
        poll = C.CFUNCTYPE(None)(lambda: None)
        state = C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)(self.input)
        self.callbacks = (env, video, audio, batch, poll, state)
        for name, callback in zip(("environment", "video_refresh", "audio_sample", "audio_sample_batch",
                                   "input_poll", "input_state"), self.callbacks):
            getattr(self.lib, "retro_set_" + name)(callback)
        self.lib.retro_serialize_size.restype = C.c_size_t
        self.lib.retro_get_memory_size.restype = C.c_size_t
        self.lib.retro_get_memory_data.restype = C.c_void_p
        self.lib.retro_load_game.restype = self.lib.retro_serialize.restype = C.c_bool
        self.lib.retro_unserialize.restype = C.c_bool
        self.lib.retro_init()
        self.rom = pathlib.Path(rom).read_bytes()
        self.buffer = C.create_string_buffer(self.rom, len(self.rom))
        info = GameInfo(str(pathlib.Path(rom).resolve()).encode(), C.cast(self.buffer, C.c_void_p), len(self.rom), None)
        if not self.lib.retro_load_game(C.byref(info)):
            raise Fail("core refused the game")

    def environment(self, command, data):
        if command == 10:  # pixel format
            self.format = C.cast(data, C.POINTER(C.c_int))[0]
            return True
        if command in (9, 31):  # system and save directories
            C.cast(data, C.POINTER(C.c_char_p))[0] = self.directory
            return True
        if command == 3:  # can dupe
            C.cast(data, C.POINTER(C.c_bool))[0] = True
            return True
        if command == 17:  # variables updated
            C.cast(data, C.POINTER(C.c_bool))[0] = False
            return True
        return False

    def video(self, data, width, height, pitch):
        if not data:
            return
        raw = C.string_at(data, pitch * height)
        rgb = bytearray()
        for y in range(height):
            row = raw[y * pitch:]
            if self.format == 1:  # XRGB8888
                for x in range(width):
                    rgb += bytes((row[4 * x + 2], row[4 * x + 1], row[4 * x]))
            else:  # RGB565 (2) or 0RGB1555 (0)
                green_bits = 6 if self.format == 2 else 5
                for x in range(width):
                    v = row[2 * x] | row[2 * x + 1] << 8
                    r = v >> (5 + green_bits) & 31
                    g = v >> 5 & ((1 << green_bits) - 1)
                    b = v & 31
                    rgb += bytes((r * 255 // 31, g * 255 // ((1 << green_bits) - 1), b * 255 // 31))
        self.frame = (width, height, bytes(rgb))

    def input(self, port, device, index, ident):
        if port or device != 1:
            return 0
        if ident == BUTTONS["start"] and self.start_query is None:
            self.start_query = self.calls
        held = 0 if self.idle else sum(1 << BUTTONS[n] for n in self.held)
        return held if ident == 256 else held >> ident & 1

    def step(self, held=()):
        self.held = frozenset(held)
        self.calls += 1
        self.lib.retro_run()
        return hashlib.sha256(self.frame[2]).hexdigest()

    def save(self):
        size = self.lib.retro_serialize_size()
        state = C.create_string_buffer(size)
        if not size or not self.lib.retro_serialize(state, C.c_size_t(size)):
            raise Fail("save state failed")
        return state

    def load(self, state):
        if not self.lib.retro_unserialize(state, C.c_size_t(len(state))):
            raise Fail("state restore was refused")

    def sram(self):
        return self.lib.retro_get_memory_data(0), self.lib.retro_get_memory_size(0)


def play(core, steps, landmarks, out, record):
    for number, step in enumerate(steps):
        entry = {"step": number, "action": step}
        record["steps"].append(entry)
        limit = step.get("max", 1800)
        if "run" in step:
            for _ in range(step["run"]):
                core.step()
        elif "press" in step:
            for _ in range(step.get("frames", 8)):
                core.step(step["press"])
            core.step()
        elif "settle" in step:
            last, same = None, 0
            for _ in range(limit):
                digest = core.step()
                same, last = (same + 1 if digest == last else 0), digest
                if same >= step["settle"]:
                    break
            else:
                raise Fail(f"step {number}: picture never settled")
        elif "until" in step:
            wanted = landmarks.get(step["until"])
            if wanted is None:
                raise Fail(f"step {number}: no landmark named {step['until']}")
            for _ in range(limit):
                core.step()
                if distance(fingerprint(*core.frame), wanted) <= MATCH:
                    break
            else:
                raise Fail(f"step {number}: never reached {step['until']}")
        elif "capture" in step:
            png(out / (step["capture"] + ".png"), *core.frame)
            record["landmarks"][step["capture"]] = fingerprint(*core.frame)
        elif "respond" in step:
            start = core.save()
            pressed = [core.step(step["respond"]) for _ in range(step.get("frames", 30))]
            png(out / "response.png", *core.frame)
            core.load(start)
            waited = [core.step() for _ in pressed]
            if pressed == waited:
                raise Fail(f"step {number}: no visible response to {step['respond']}")
            core.load(start)
            for _ in pressed:
                core.step(step["respond"])
        elif "restore" in step:
            start = core.save()
            first = [core.step() for _ in range(step["restore"])]
            core.load(start)
            if first != [core.step() for _ in range(step["restore"])]:
                raise Fail(f"step {number}: restored state replayed differently")
        elif "latency" in step:
            # Frames from the press to the first frame that differs from idling
            # from the same state. Recorded per name so two cores can be compared.
            spec = step["latency"]
            buttons = spec["button"] if isinstance(spec["button"], list) else [spec["button"]]
            frames = spec.get("frames", 60)
            start = core.save()
            pressed = [core.step(buttons) for _ in range(frames)]
            core.load(start)
            idled = [core.step() for _ in range(frames)]
            first = next((i for i, (a, b) in enumerate(zip(pressed, idled)) if a != b), None)
            if first is None:
                raise Fail(f"step {number}: no visible response to {buttons} within {frames} frames")
            record.setdefault("latency", {})[spec.get("name", "+".join(buttons))] = first + 1
            core.load(start)
            for _ in range(frames):
                core.step(buttons)
        else:
            raise Fail(f"step {number}: unknown step")
        entry["calls"] = core.calls


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--core", required=True)
    parser.add_argument("--rom", required=True)
    parser.add_argument("--script", required=True)
    parser.add_argument("--out", required=True, type=pathlib.Path)
    parser.add_argument("--landmarks", type=pathlib.Path, help="result.json of the reference run")
    parser.add_argument("--sram-in", type=pathlib.Path, help="battery RAM to load, as a relaunch would")
    parser.add_argument("--idle", action="store_true", help="control: same script with every button released")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    inside = subprocess.run(["git", "-C", str(args.out), "rev-parse", "--is-inside-work-tree"], capture_output=True)
    if inside.returncode == 0 and subprocess.run(["git", "-C", str(args.out), "check-ignore", "-q", "."]).returncode:
        parser.error("--out is tracked by Git; captures must stay out of the repository")
    record = {"status": "fail", "idle": args.idle, "steps": [], "landmarks": {}}
    core = None
    try:
        record["core_sha256"] = hashlib.sha256(pathlib.Path(args.core).read_bytes()).hexdigest()
        core = Core(args.core, args.rom, args.out, args.idle)
        record["rom_sha256"] = hashlib.sha256(core.rom).hexdigest()
        if args.sram_in:
            data, size = core.sram()
            saved = args.sram_in.read_bytes()
            if len(saved) != size:
                raise Fail(f"battery RAM is {len(saved)} bytes, core exposes {size}")
            C.memmove(data, saved, size)
        landmarks = json.loads(args.landmarks.read_text())["landmarks"] if args.landmarks else {}
        play(core, json.loads(pathlib.Path(args.script).read_text()), landmarks, args.out, record)
        record["status"] = "pass"
    except Fail as error:
        record["error"] = str(error)
        if core:
            png(args.out / "failure.png", *core.frame)
    if core:
        record.update(calls=core.calls, first_start_query=core.start_query)
        data, size = core.sram()
        if size:
            (args.out / "battery.srm").write_bytes(C.string_at(data, size))
    (args.out / "result.json").write_text(json.dumps(record, indent=1))
    print(record["status"], record.get("error", ""))
    return 0 if record["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
