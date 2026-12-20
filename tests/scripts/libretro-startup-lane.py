#!/usr/bin/env python3
"""Drive one libretro core from startup to gameplay and record what happened.

Run it once per core (preview, candidate, reference) with the same ROM and script.
Steps wait on scenes, not call numbers, so cores with different boot timing stay comparable.
Carts, landmarks and captures belong outside Git.

The child writes one canonical measurement record (`gabbaboy-lane-measurement-v1`) to
`result.json`: schema, status, load_ok, refusal_cause, refusal_log, log, mode, frames_run,
distinct_values, distinct_digests, samples, audio, input_response, latency_frames, wall_ratio,
stop_reason, lockup, core_sha256 and error. A refused load is a measurement (`load_ok: false`),
not a tool crash: `result.json` is written and the exit code is 0. The process exits 2 only when
no record could be written.

`--frames` bounds a `measure` window (default 600) and `--sample-every` sets its digest spacing
(default 15). `--counts-only` suppresses per-step detail and prints counts. `--no-log-interface`
skips answering command 27, the negative control that proves the log callback is the source.
`--delay-input N` samples the button state N calls after the press, and `--pace HZ` sleeps to a
fixed wall-clock rate (0 is unpaced); neither changes guest time per call.

Script: a JSON list of steps, each one of
  {"run": N}                          advance N calls
  {"settle": N, "max": M}             wait until the picture is unchanged for N calls
  {"until": "name", "max": M}         wait until the picture matches a landmark
  {"press": ["start"], "frames": N}   hold buttons
  {"capture": "name"}                 save a PNG and a landmark
  {"respond": ["right"], "frames": N} input changes the picture compared with idling from the same state
  {"restore": N}                      a save state replays N calls identically
  {"latency": {"button": "right", "frames": N}} frames from the press to the first frame that differs from idling
  {"measure": {"frames": N, "sample_every": S}} record the ladder window signals
  {"input_ab": {"buttons": [...], "frames": N}} first differing frame per button from the same saved state
  {"input_probe": {"buttons": [...], "frames": N}} first three SRAM bytes per button from the same saved state
  {"sustained": {"frames": N}}        unpaced run, records wall_ratio and any fatal stop
  {"pacing": {"frames": N}}           wall-clock interval around each call and the guest half-dots per call
  {"input_to_audio": {"button": [...], "frames": N}} first audio batch that differs from idling
  {"timer": {"frames": N, "pace": HZ}} guest frames, emulated half-dots and the cart's SRAM counter
"""
import argparse, ctypes as C, hashlib, json, pathlib, struct, subprocess, sys, tempfile, time, zlib

# The lane runs under `-I`, which does not put the script directory on sys.path. The pure log
# parser lives beside this file so the child and the controls share one definition.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import compat_ladder

BUTTONS = {"b": 0, "select": 2, "start": 3, "up": 4, "down": 5, "left": 6, "right": 7, "a": 8}
MATCH = 12  # mean fingerprint difference (0-255) still counted as the same scene
LOG = C.CFUNCTYPE(None, C.c_int, C.c_char_p)
FRAME_HZ = 59.7275

# Header facts used only to name a refusal cause. The core owns the authoritative order and
# bounds; this mirrors it so a refused cart still yields a reason when the log is unavailable.
SUPPORTED_TYPES = frozenset((0x00, 0x01, 0x02, 0x03, 0x05, 0x06, 0x0F, 0x10, 0x11, 0x12, 0x13,
                             0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E))
ROM_SIZE_BYTES = {0: 0x8000, 1: 0x10000, 2: 0x20000, 3: 0x40000, 4: 0x80000,
                  5: 0x100000, 6: 0x200000, 7: 0x400000, 8: 0x800000}


class GameInfo(C.Structure):
    _fields_ = [("path", C.c_char_p), ("data", C.c_void_p), ("size", C.c_size_t), ("meta", C.c_char_p)]


class Fail(Exception):
    pass


class LoadRefused(Fail):
    """The core refused the cart. The reason and the captured refusal lines are the measurement."""

    def __init__(self, cause, lines):
        super().__init__("core refused the game")
        self.cause = cause
        self.lines = list(lines)


def header_mode(rom):
    if len(rom) <= 0x143:
        return None
    return "cgb" if rom[0x143] & 0x80 else "dmg"


def header_refusal_cause(rom):
    """Best-effort cause from the header, mirroring the core's validation order."""
    if len(rom) < 0x150:
        return "rom-size-mismatch"
    if rom[0x147] not in SUPPORTED_TYPES:
        return "unsupported-cartridge"
    expected = ROM_SIZE_BYTES.get(rom[0x148])
    if expected is None or len(rom) != expected:
        return "rom-size-mismatch"
    checksum = (-sum(rom[0x134:0x14D]) - 25) & 0xFF
    if rom[0x14D] != checksum:
        return "invalid-rom"
    if rom[0x143] not in (0x00, 0x80, 0xC0):
        return "unsupported-mode"
    return "unknown"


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


def interval_stats(values):
    """Mean, median, p95 and max of integer nanosecond intervals."""
    ordered = sorted(values)
    count = len(ordered)
    if count == 0:
        return {"mean_ns": 0, "median_ns": 0, "p95_ns": 0, "max_ns": 0}
    median = ordered[count // 2] if count % 2 else (ordered[count // 2 - 1] + ordered[count // 2]) // 2
    return {"mean_ns": sum(ordered) // count, "median_ns": median,
            "p95_ns": ordered[min(count - 1, int(round(0.95 * (count - 1))))],
            "max_ns": ordered[-1]}


class Core:
    def __init__(self, core, rom, out, idle, sample_every=15, no_log_interface=False,
                 delay_input=0, pace_hz=0):
        self.lib = C.CDLL(str(pathlib.Path(core).resolve()))
        self.idle, self.held, self.calls, self.start_query = idle, frozenset(), 0, None
        self.delay_input = max(0, int(delay_input))
        self.pace_hz = max(0, int(pace_hz))
        self.next_deadline = None
        self.held_history = []
        self.record_audio_digest = False
        self.audio_digest = None
        self._audio_hash = None
        self._audio_hash_frames = 0
        self.capture_frames = True
        self.format, self.frame = 0, (160, 144, bytes(160 * 144 * 3))
        self.directory = C.c_char_p(str(out.resolve()).encode())
        self.log_lines = []
        self.log_cb = LOG(self.log)
        self.no_log_interface = no_log_interface
        self.sample_every = max(1, int(sample_every))
        self.samples = []
        self.measuring = False
        self.distinct_values = 0
        self.reset_audio()
        env = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)(self.environment)
        video = C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)(self.video)
        audio = C.CFUNCTYPE(None, C.c_int16, C.c_int16)(self.audio_sample)
        batch = C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)(self.audio_batch)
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
        self.phase_function = getattr(self.lib, "gbb_libretro_test_frame_phase", None)
        if self.phase_function is not None:
            self.phase_function.argtypes = [C.POINTER(C.c_uint64)] * 3
            self.phase_function.restype = None
        self.lib.retro_init()
        self.rom = pathlib.Path(rom).read_bytes()
        self.buffer = C.create_string_buffer(self.rom, len(self.rom))
        info = GameInfo(str(pathlib.Path(rom).resolve()).encode(), C.cast(self.buffer, C.c_void_p), len(self.rom), None)
        if not self.lib.retro_load_game(C.byref(info)):
            raise LoadRefused(header_refusal_cause(self.rom), self.log_lines)

    def log(self, level, message):
        if not message:
            return
        text = message.decode("utf-8", "replace")
        if text.endswith("\n"):
            text = text[:-1]
        self.log_lines.append(text)

    def environment(self, command, data):
        if command == 27:  # RETRO_ENVIRONMENT_GET_LOG_INTERFACE
            if self.no_log_interface:
                return False
            C.cast(data, C.POINTER(C.c_void_p))[0] = C.cast(self.log_cb, C.c_void_p)
            return True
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

    def reset_audio(self):
        self.peak_l = self.peak_r = self.changes = self.audio_frames = self.non_silent_frames = 0
        self.prev_l = self.prev_r = None

    def sample_pair(self, left, right):
        left, right = int(left), int(right)
        self.peak_l = max(self.peak_l, abs(left))
        self.peak_r = max(self.peak_r, abs(right))
        if self.prev_l is not None and abs(left - self.prev_l) >= 8:
            self.changes += 1
        if self.prev_r is not None and abs(right - self.prev_r) >= 8:
            self.changes += 1
        self.prev_l, self.prev_r = left, right
        self.audio_frames += 1
        if left or right:
            self.non_silent_frames += 1
        if self.record_audio_digest:
            self._audio_hash.update(struct.pack("<hh", left, right))
            self._audio_hash_frames += 1

    def audio_sample(self, left, right):
        self.sample_pair(left, right)

    def audio_batch(self, data, frames):
        if data and frames:
            samples = C.cast(data, C.POINTER(C.c_int16))
            for index in range(frames):
                self.sample_pair(samples[2 * index], samples[2 * index + 1])
        return frames

    def audio_summary(self):
        coverage = self.non_silent_frames / self.audio_frames if self.audio_frames else 0.0
        return {"peak_l": self.peak_l, "peak_r": self.peak_r, "changes": self.changes,
                "coverage": round(coverage, 6)}

    def video(self, data, width, height, pitch):
        if not data or not self.capture_frames:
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
        if self.measuring and (not self.samples or self.calls - self.samples[-1]["frame"] >= self.sample_every):
            pixels = self.frame[2]
            self.samples.append({"frame": self.calls, "digest": hashlib.sha256(pixels).hexdigest()})
            distinct = len({pixels[i:i + 3] for i in range(0, len(pixels), 3)})
            self.distinct_values = max(self.distinct_values, distinct)

    def input(self, port, device, index, ident):
        if port or device != 1:
            return 0
        if ident == BUTTONS["start"] and self.start_query is None:
            self.start_query = self.calls
        if self.idle:
            delayed = frozenset()
        else:
            position = len(self.held_history) - 1 - self.delay_input
            delayed = self.held_history[position] if position >= 0 else frozenset()
        held = sum(1 << BUTTONS[n] for n in delayed)
        return held if ident == 256 else held >> ident & 1

    def step(self, held=()):
        self.held = frozenset(held)
        self.held_history.append(self.held)
        if self.pace_hz > 0 and self.next_deadline is None:
            self.next_deadline = time.perf_counter_ns()
        if self.record_audio_digest:
            self._audio_hash = hashlib.sha256()
            self._audio_hash_frames = 0
        self.calls += 1
        self.lib.retro_run()
        if self.record_audio_digest:
            self.audio_digest = self._audio_hash.hexdigest() if self._audio_hash_frames else None
        if self.pace_hz > 0:
            self.next_deadline += int(1_000_000_000 / self.pace_hz)
            remaining = self.next_deadline - time.perf_counter_ns()
            if remaining > 0:
                time.sleep(remaining / 1_000_000_000)
        return hashlib.sha256(self.frame[2]).hexdigest() if self.capture_frames else None

    def save(self):
        size = self.lib.retro_serialize_size()
        state = C.create_string_buffer(size)
        if not size or not self.lib.retro_serialize(state, C.c_size_t(size)):
            raise Fail("save state failed")
        self.held_history = []
        self.next_deadline = None
        return state

    def load(self, state):
        if not self.lib.retro_unserialize(state, C.c_size_t(len(state))):
            raise Fail("state restore was refused")
        self.held_history = []
        self.next_deadline = None

    def sram(self):
        return self.lib.retro_get_memory_data(0), self.lib.retro_get_memory_size(0)

    def phase(self):
        """The test module's clock and last completed frame, or None when it does not export them."""
        if self.phase_function is None:
            return None
        now, completion, generation = C.c_uint64(0), C.c_uint64(0), C.c_uint64(0)
        self.phase_function(C.byref(now), C.byref(completion), C.byref(generation))
        return {"now": now.value, "completion": completion.value, "generation": generation.value}


def play(core, steps, landmarks, out, record, config):
    for number, step in enumerate(steps):
        started = time.perf_counter_ns()
        entry = None if config["counts_only"] else {"step": number, "action": step}
        if entry is not None:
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
            name = spec.get("name", "+".join(buttons))
            start = core.save()
            phase_at_save = core.phase()
            pressed = [core.step(buttons) for _ in range(frames)]
            core.load(start)
            idled = [core.step() for _ in range(frames)]
            first = next((i for i, (a, b) in enumerate(zip(pressed, idled)) if a != b), None)
            if first is None:
                raise Fail(f"step {number}: no visible response to {buttons} within {frames} frames")
            record.setdefault("latency", {})[name] = first + 1
            record.setdefault("latency_phase", {})[name] = phase_at_save
            core.load(start)
            for _ in range(frames):
                core.step(buttons)
        elif "measure" in step:
            spec = step["measure"]
            window = min(int(spec.get("frames", config["frames"])), config["frames"])
            core.sample_every = max(1, int(spec.get("sample_every", config["sample_every"])))
            core.samples = []
            core.distinct_values = 0
            core.reset_audio()
            core.measuring = True
            before = core.calls
            try:
                for _ in range(window):
                    core.step()
            finally:
                core.measuring = False
            record["frames_run"] = core.calls - before
            record["distinct_values"] = core.distinct_values
            record["distinct_digests"] = len({sample["digest"] for sample in core.samples})
            record["samples"] = list(core.samples)
            record["audio"] = core.audio_summary()
            # The final-frame brightness landmark is the reference rung-6 compares against.
            record["fingerprint"] = fingerprint(*core.frame)
            parsed = compat_ladder.parse_log(core.log_lines)
            record["stop_reason"], record["lockup"] = parsed["stop_reason"], parsed["lockup"]
        elif "input_ab" in step:
            spec = step["input_ab"]
            buttons = spec.get("buttons", ["start", "a", "right"])
            frames = int(spec.get("frames", 60))
            start = core.save()
            response = {}
            for button in buttons:
                pressed = [core.step([button]) for _ in range(frames)]
                core.load(start)
                idled = [core.step() for _ in range(frames)]
                first = next((i for i, (a, b) in enumerate(zip(pressed, idled)) if a != b), None)
                response[button] = None if first is None else first + 1
                core.load(start)
            record["input_response"] = response
            values = [value for value in response.values() if value is not None]
            record["latency_frames"] = min(values) if values else None
        elif "input_probe" in step:
            # Each button from the same saved state; the probe cart records both P1 nibbles and IF
            # in its first three SRAM bytes, so the record is the evidence that the press arrived.
            spec = step["input_probe"]
            buttons = spec.get("buttons", list(BUTTONS))
            frames = max(1, int(spec.get("frames", 20)))
            start = core.save()
            probes = {}
            for button in buttons:
                for _ in range(frames):
                    core.step([button])
                data, size = core.sram()
                raw = C.string_at(data, 3) if data and size >= 3 else b""
                probes[button] = {
                    "action": raw[0] if len(raw) > 0 else None,
                    "direction": raw[1] if len(raw) > 1 else None,
                    "interrupt_flags": raw[2] if len(raw) > 2 else None,
                }
                core.load(start)
            record["input_probe"] = probes
        elif "sustained" in step:
            frames = int(step["sustained"].get("frames", 10751))
            if frames > 0:
                started = time.perf_counter_ns()
                for _ in range(frames):
                    core.step()
                elapsed = time.perf_counter_ns() - started
                record["wall_ratio"] = round(elapsed / (frames * 1_000_000_000 / FRAME_HZ), 4)
            parsed = compat_ladder.parse_log(core.log_lines)
            record["stop_reason"], record["lockup"] = parsed["stop_reason"], parsed["lockup"]
        elif "pacing" in step:
            # Wall-clock interval around each call and the guest half-dots the phase export reports.
            # The interval includes any --pace sleep; guest time per call is independent of pacing.
            spec = step["pacing"]
            frames = max(1, int(spec.get("frames", config["frames"])))
            before = core.phase()
            intervals = []
            previous_capture, core.capture_frames = core.capture_frames, False
            try:
                for _ in range(frames):
                    start_ns = time.perf_counter_ns()
                    core.step()
                    intervals.append(time.perf_counter_ns() - start_ns)
            finally:
                core.capture_frames = previous_capture
            after = core.phase()
            guest_total = guest_per_call = None
            if before is not None and after is not None:
                guest_total = after["now"] - before["now"]
                guest_per_call = round(guest_total / frames, 6)
            record["pacing"] = {
                "frames": frames,
                "wall_ns": interval_stats(intervals),
                "guest_half_dots_total": guest_total,
                "guest_half_dots_per_call": guest_per_call,
                "phase_available": before is not None and after is not None,
            }
        elif "input_to_audio" in step:
            # The first call whose PCM differs from idling from the same saved state. A delayed
            # input shifts the first changed batch by the same number of calls.
            spec = step["input_to_audio"]
            buttons = spec["button"] if isinstance(spec["button"], list) else [spec["button"]]
            frames = max(1, int(spec.get("frames", 60)))
            core.record_audio_digest = True
            core.reset_audio()
            start = core.save()
            pressed = []
            for _ in range(frames):
                core.step(buttons)
                pressed.append(core.audio_digest)
            coverage = core.audio_summary()["coverage"]
            core.load(start)
            idled = []
            for _ in range(frames):
                core.step()
                idled.append(core.audio_digest)
            first = next((i for i, (a, b) in enumerate(zip(pressed, idled)) if a != b), None)
            record["input_to_audio"] = {
                "button": buttons,
                "frames": frames,
                "first_changed": None if first is None else first + 1,
                "audio_coverage": coverage,
                "samples": [{"frame": index + 1, "digest": digest}
                            for index, digest in enumerate(pressed)],
            }
            core.load(start)
            for _ in range(frames):
                core.step(buttons)
            core.record_audio_digest = False
        elif "timer" in step:
            # Guest frames, emulated half-dots and the cart's SRAM counter over a bounded run.
            # --pace changes the wall-clock time only; the guest counter is unchanged.
            spec = step["timer"]
            frames = max(1, int(spec.get("frames", config["frames"])))
            pace = max(0, int(spec.get("pace", config["pace"])))
            previous_pace, previous_deadline = core.pace_hz, core.next_deadline
            previous_capture, core.capture_frames = core.capture_frames, False
            core.pace_hz, core.next_deadline = pace, None
            before = core.phase()
            started_ns = time.perf_counter_ns()
            try:
                for _ in range(frames):
                    core.step()
            finally:
                core.capture_frames = previous_capture
            elapsed_ns = time.perf_counter_ns() - started_ns
            after = core.phase()
            core.pace_hz, core.next_deadline = previous_pace, previous_deadline
            data, size = core.sram()
            counter = int.from_bytes(C.string_at(data, 2), "little") if data and size >= 2 else None
            guest_total = guest_per_call = guest_frames = None
            if before is not None and after is not None:
                guest_total = after["now"] - before["now"]
                guest_per_call = round(guest_total / frames, 6)
                guest_frames = after["generation"] - before["generation"]
            record["timer"] = {
                "frames": frames,
                "pace": pace,
                "wall_seconds": round(elapsed_ns / 1_000_000_000, 6),
                "guest_half_dots_total": guest_total,
                "guest_half_dots_per_call": guest_per_call,
                "guest_frames": guest_frames,
                "counter": counter,
                "phase_available": before is not None and after is not None,
            }
        else:
            raise Fail(f"step {number}: unknown step")
        if entry is not None:
            entry["calls"] = core.calls
            entry["elapsed_ns"] = time.perf_counter_ns() - started


def bounded_run(command, timeout):
    """Run a child with a hard timeout. Returns {"done": process} or {"status": "timeout"}."""
    try:
        return {"done": subprocess.run(command, capture_output=True, text=True, timeout=timeout)}
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}


def run_child(core, rom, work, frames, timeout, sustained_frames=10751, no_log_interface=False,
              probe_input=True):
    """Measure one cart in its own process, with a temp save directory and a hard timeout.

    The child output stays in `work` (a caller-supplied directory or a TemporaryDirectory created
    here). A record with `load_ok: false` and a `refusal_cause` is the cart's rung-0 measurement,
    not a crash; a child that exceeds the timeout is `{"status": "timeout"}`, never a lost run.
    """
    temporary = None
    if work is None:
        temporary = tempfile.TemporaryDirectory()
        work = pathlib.Path(temporary.name)
    else:
        work = pathlib.Path(work)
        work.mkdir(parents=True, exist_ok=True)
    try:
        steps = [{"measure": {"frames": frames, "sample_every": 15}}]
        if probe_input:
            # The eight-button probe is the expensive step (480 press/release events). Controls that
            # judge only the log or the picture pass probe_input=False rather than paying for it.
            steps.append({"input_ab": {"buttons": ["b", "select", "start", "up", "down", "left", "right", "a"],
                                       "frames": 60}})
        if sustained_frames > 0:
            steps.append({"sustained": {"frames": sustained_frames}})
        script = work / "script.json"
        script.write_text(json.dumps(steps))
        command = [sys.executable, "-I", str(pathlib.Path(__file__).resolve()),
                   "--core", str(core), "--rom", str(rom), "--script", str(script),
                   "--out", str(work / "out"), "--frames", str(frames),
                   "--sample-every", "15", "--counts-only"]
        if no_log_interface:
            command.append("--no-log-interface")
        outcome = bounded_run(command, timeout)
        if outcome.get("status") == "timeout":
            return {"status": "timeout"}
        done = outcome["done"]
        result_path = work / "out" / "result.json"
        if done.returncode != 0 or not result_path.exists():
            return {"status": "crash", "error": (done.stderr or done.stdout).strip()[:400]}
        return json.loads(result_path.read_text())
    finally:
        if temporary is not None:
            temporary.cleanup()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--core", required=True)
    parser.add_argument("--rom", required=True)
    parser.add_argument("--script", required=True)
    parser.add_argument("--out", required=True, type=pathlib.Path)
    parser.add_argument("--landmarks", type=pathlib.Path, help="result.json of the reference run")
    parser.add_argument("--sram-in", type=pathlib.Path, help="battery RAM to load, as a relaunch would")
    parser.add_argument("--idle", action="store_true", help="control: same script with every button released")
    parser.add_argument("--frames", type=int, default=600, help="bound on a measure window")
    parser.add_argument("--sample-every", type=int, default=15, help="frames between sampled digests")
    parser.add_argument("--counts-only", action="store_true", help="suppress per-step detail")
    parser.add_argument("--no-log-interface", action="store_true",
                        help="negative control: do not answer RETRO_ENVIRONMENT_GET_LOG_INTERFACE")
    parser.add_argument("--delay-input", type=int, default=0,
                        help="sample the button state N calls after the press (default 0)")
    parser.add_argument("--pace", type=int, default=0,
                        help="sleep to a fixed wall-clock rate in Hz (0 is unpaced)")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    inside = subprocess.run(["git", "-C", str(args.out), "rev-parse", "--is-inside-work-tree"], capture_output=True)
    if inside.returncode == 0 and subprocess.run(["git", "-C", str(args.out), "check-ignore", "-q", "."]).returncode:
        parser.error("--out is tracked by Git; captures must stay out of the repository")
    record = {
        "schema": "gabbaboy-lane-measurement-v1",
        "status": "fail",
        "load_ok": False,
        "refusal_cause": None,
        "refusal_log": [],
        "log": [],
        "mode": None,
        "frames_run": 0,
        "distinct_values": 0,
        "distinct_digests": 0,
        "samples": [],
        "audio": {"peak_l": 0, "peak_r": 0, "changes": 0, "coverage": 0.0},
        "input_response": None,
        "input_probe": None,
        "latency_frames": None,
        "wall_ratio": None,
        "stop_reason": None,
        "lockup": None,
        "no_log": True,
        "phase": None,
        "pacing": None,
        "input_to_audio": None,
        "timer": None,
        "latency_phase": {},
        "core_sha256": None,
        "error": None,
        "idle": args.idle,
        "steps": [],
        "landmarks": {},
        "fingerprint": None,
    }
    config = {"frames": max(1, args.frames), "sample_every": max(1, args.sample_every),
              "counts_only": args.counts_only, "delay_input": max(0, args.delay_input),
              "pace": max(0, args.pace)}
    core = None
    try:
        record["core_sha256"] = hashlib.sha256(pathlib.Path(args.core).read_bytes()).hexdigest()
        rom = pathlib.Path(args.rom).read_bytes()
        record["mode"] = header_mode(rom)
        core = Core(args.core, args.rom, args.out, args.idle, args.sample_every,
                    args.no_log_interface, args.delay_input, args.pace)
        record["load_ok"] = True
        record["rom_sha256"] = hashlib.sha256(core.rom).hexdigest()
        if args.sram_in:
            data, size = core.sram()
            saved = args.sram_in.read_bytes()
            if len(saved) != size:
                raise Fail(f"battery RAM is {len(saved)} bytes, core exposes {size}")
            C.memmove(data, saved, size)
        landmarks = json.loads(args.landmarks.read_text())["landmarks"] if args.landmarks else {}
        play(core, json.loads(pathlib.Path(args.script).read_text()), landmarks, args.out, record, config)
        record["status"] = "pass"
    except LoadRefused as error:
        record["load_ok"] = False
        record["refusal_cause"] = error.cause
        parsed = compat_ladder.parse_log(error.lines)
        record["refusal_log"] = parsed["refusal"] or list(error.lines)
        record["log"] = list(error.lines)
        record["stop_reason"], record["lockup"] = parsed["stop_reason"], parsed["lockup"]
        record["no_log"] = parsed["no_log"]
        record["error"] = str(error)
    except Fail as error:
        record["error"] = str(error)
        if core:
            png(args.out / "failure.png", *core.frame)
    except OSError as error:
        record["error"] = "tool-error: %s" % error
    if core:
        record.update(calls=core.calls, first_start_query=core.start_query)
        record["log"] = list(core.log_lines)
        parsed = compat_ladder.parse_log(core.log_lines)
        record["stop_reason"], record["lockup"] = parsed["stop_reason"], parsed["lockup"]
        record["no_log"] = parsed["no_log"]
        record["phase"] = core.phase()
        data, size = core.sram()
        if size:
            (args.out / "battery.srm").write_bytes(C.string_at(data, size))
    try:
        (args.out / "result.json").write_text(json.dumps(record, indent=1))
    except OSError as error:
        print("startup lane tool-error: %s" % error, file=sys.stderr)
        return 2
    if args.counts_only:
        print("%s frames=%d samples=%d log=%d" % (record["status"], record["frames_run"],
                                                  len(record["samples"]), len(record["log"])))
    else:
        print(record["status"], record.get("error") or "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
