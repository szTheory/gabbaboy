# Audio and playback contract

## Scoped DMG model

The core models the four DMG APU channels on the bootless DMG-CPU-B software
timeline. Pulse one and two include their duty, frequency, length, DAC, and
envelope behavior; pulse one also models sweep. The wave channel models its
32-sample wave RAM, level, frequency, length, and DAC. The noise channel models
its polynomial timer and 15-bit or narrow-width LFSR. NR50 and NR51 control
digital left/right routing and level, NR52 exposes channel status and power,
and the frame sequencer follows the emulated divider edge, including DIV writes.

Active wave-RAM reads and writes alias the currently fetched byte in this
deterministic model. That behavior is revision-scoped and has no direct
DMG-CPU-B hardware observation. Other CGB APU differences and VIN are not
modeled. The channel generators and sequencer remain scoped to the DMG-CPU-B
software timeline; CGB-specific oscillator timing and physical output remain
outside this model. Phase 14 qualifies CGB-native guest reads of the digital
channel outputs described below. These tests establish authored software-model
results, not universal silicon or board equivalence.

## APU late DAC enable

A channel's DAC bit is independent of its trigger. When a guest triggers a channel while its
DAC/envelope register is zero and writes the DAC-on value afterwards, the channel starts from that
later write: the DAC-on NR12, NR17, NR21 or NR30 write re-enables a triggered channel whose timer
has not expired and whose length counter (when length is enabled) is non-zero. The write restores
the envelope volume and reloads the envelope timer, but it does not re-trigger: the frequency, duty
step, sweep shadow and wave position keep the values the trigger left. A DAC-off write disables the
channel immediately.

The authored `late_dac_pulse`, `late_dac_wave` and `late_dac_noise` carts trigger before the DAC-on
write and measure the resulting tone. `compat_audio_controls` records the rung-4 failure on the
unmodified core and the rung-4 pass after the fix, while `stereo_pan` and `wave_only` keep one side
silent so a routing artifact is never counted as a fix. `audio_late_dac_enable` checks the pulse
formula `131072 / (2048 - f)` Hz and the wave formula `65536 / (2048 - f)` Hz, and `audio_pitch_noise`
checks the noise relationship `lfsr_hz * 32 / 127`, where `lfsr_hz` is the LFSR clock. `audio_late_dac_state_same_time`
records the serialized channel bytes at one emulated time: the fix changes them, so the native state
behavior version advances with this model. The whole-range property is that an idle channel and a
DAC-off channel add exactly zero to the mix.

## Deferred APU rules

These rules follow the pinned [Pan Docs Audio details
reference](https://github.com/gbdev/pandocs/blob/0191af06ac49661587dcde3d57a241a626b8df75/src/Audio_details.md).
Each measurement is a hardware formula or an emulated cycle count, never a
comparison with an earlier build.

| Rule | Pan Docs statement | Measurement | Evidence class |
|---|---|---|---|
| DMG extra length clock | Writing NRx4 with the length-enable edge while the upcoming frame-sequencer step does not clock length decrements the counter once. | `audio_dmg_length_clock`: the extra clock removes exactly one length clock (two sequencer steps, 32768 half-dots) from the channel's stop time. | Authored register/timing test |
| Wave first sample | (Re)triggering CH3 does not refresh the sample buffer; the last fetched sample is emitted first, and wave nibble 0 waits for the waveform to loop. | `audio_wave_first_sample`: the held power-on buffer is digital 0 (negative output), and the first positive nibble arrives two sample periods (16384 half-dots) after the trigger. | Authored register/channel test |
| Noise shifts 14/15 | A clock shift of 14 or 15 leaves the LFSR unclocked. | `audio_noise_shift_14_15`: zero rising crossings after the high-pass settles across a two-second capture. | Authored channel test |
| Envelope write while playing | The consistent manual rule: with the old envelope in increase mode and period zero, writing NRx2 with period zero increments the volume by one. | `audio_envelope_zombie`: the swing increases by one volume step, and a DAC-off write disables the channel. | Authored register/channel test |

Whole-range properties bound the fixes: an idle channel and a DAC-off channel add
exactly zero to the mix; loudness is monotonic in the channel volume
(`audio_volume`); and no sustained clipping occurs (`audio_saturation` and the
`max_mag < INT16_MAX` check in `audio_envelope_zombie`). The noise case's settled
peak is the high-pass quantization floor, a constant DC offset with no AC, so it
is checked for zero crossings rather than exactly zero samples.

<!-- cgb-apu-audio-claims-begin -->
## CGB digital PCM registers

In native CGB mode, guest reads of FF76 and FF77 return the digital DAC inputs
for channel pairs 2:1 and 4:3. Each channel contributes its current 4-bit
waveform value before NR50 level scaling, NR51 routing, host mute, or PCM sample
generation. The registers are read-only. CGB compatibility mode reads `$FF`
and ignores writes; the DMG profile reads `$FF` and ignores writes.
This register mapping follows the pinned [Pan Docs Audio details reference](https://github.com/gbdev/pandocs/blob/0191af06ac49661587dcde3d57a241a626b8df75/src/Audio_details.md).

The authored guest tests cover all four channel nibbles, APU power and DAC
gates, ignored writes, and identical PCM observations with absent, full, and
drained host output buffers and changed routing/volume. `cgb_pcm_tracer` also
checks a named timed guest bus read. `cgb_apu_transition_controls` pairs DIV-edge
guests so a missing transition cannot satisfy the positive case. On the CGB CPU profile, CH3 output uses a
sample byte latched at a wave fetch: retriggering resets the wave position but
retains the previous sample until the next timer fetch. Host mixing and FF77
readback share that sample source. A compile-time direct-wave-RAM mutant is
rejected by the retained-sample guest predicate. These tests establish the
authored model transition only; they make no physical CGB-E timing or waveform
measurement claim. The DMG output path now shares the held-sample-buffer rule:
it latches the fetched byte into the sample buffer and emits the last fetched
sample until the next timer fetch, so a trigger does not refresh the buffer.
The SameSuite source expectations and model results are distinct; SameBoy
comparisons are differential evidence, not the author oracle. Current completion
and changing result totals are read from a fresh complete
`cgb-corpus-receipt.json` produced by `verify-cgb-corpus-report.py`.
<!-- cgb-apu-audio-claims-end -->

## PCM format and signal processing

Audio-aware stepping produces 48,000 signed 16-bit interleaved stereo frames
per second in left, right order. The frontend owns the output array and passes
its capacity in complete frames. A `gbb_run_audio` call allocates no memory;
legacy `gbb_run` and `gbb_run_ex` advance the APU muted.

Before starting an indivisible guest instruction, the core reserves enough
caller capacity for its possible PCM output. If the next operation cannot fit,
it returns `GBB_STOP_OUTPUT_FULL` and the exact count already written. The
caller must consume or preserve those frames before reusing the storage. The
core has no hidden output queue and does not drop required frames. Invalid
frame extents and overlap with the returned-count storage are rejected before
guest work.

The core uses an original per-instance fixed-point edge resampler. It detects
mixed-level changes at emulated half-dot resolution, selects one of eight
fractional phases, and accumulates a bounded 16-frame Q15 step response. The
responses are a band-limited step: a sinc with cutoff 0.85 of the output Nyquist
frequency under a 14-sample Blackman window, integrated by
`tests/scripts/generate-audio-step.py` and checked by `audio_step_table`. They ring
below the old level and above the new one, delay an edge by about 7 samples plus
one eighth per phase, and settle exactly. An edge on the half-dot that completes a
sample goes to the next one. Ringing can clip before the high-pass filter when the
mix is near full scale. Earlier tables were uneven linear ramps. Each
completed output frame consumes one event-ring slot. The static response table
uses signed 64-bit accumulation, saturating s16 conversion, and no runtime
table generation, allocation, or external DSP package.

Mixer scale: one unit of analog range is 16384 counts. A pulse or noise channel
swings around zero by its volume (`+/- volume * 1024`), so an idle or silent
channel contributes exactly zero. The wave channel keeps its own mapping. The
enabled channels of a side are summed, and NR50 multiplies that side by
`(volume + 1)`. Pan Docs gives each DAC an analog range
of -1 to 1 and a four-channel side a range of -4 to 4 before the NR50 scaling,
so full scale (four unit channels at NR50 volume 7) must fit one s16 range. The
mixer therefore divides every channel term by 16 (an exact division, because
terms are multiples of 1024). A single full-volume pulse or noise channel at NR50
`$77` mixes to 7680 and two to 15360 before the high-pass filter. An earlier revision omitted that
divide: Libbet's two full-volume channels reached 229376 counts before the
saturating conversion and about 3% of its pre-filter samples clipped. This
changed the authored guest partition digest; the signal-vector digest drives
the resampler directly and did not change. Only the mix path changed; the host
gain range and default are unchanged. See decision D-027 in the project
decision register.

Channel timers follow Pan Docs: a pulse channel plays at `131072/(2048-f)` Hz,
the wave channel at `65536/(2048-f)` Hz, and the noise shift register steps at
`262144/(divisor * 2^shift)` Hz (a divisor code of 0 counts as 0.5). A period
written without a trigger applies at the next reload, and a trigger keeps the
duty step. The `audio_pitch_*` tests measure these from guest programs. Very
high pitches are not silent: edges are placed on 8 phases per sample, so a
131 kHz pulse still leaves an audible residue near 9 kHz.

After the mix, a high-pass approximation uses Q15 coefficient 32648 on DMG and
29876 on CGB, nearest rounding with ties away from zero, and s16 saturation.
The coefficients are scaled from Pan Docs' documented approximations to 48 kHz
as `0.999958^(4194304/48000)` (about `0.99634` per sample) and
`0.998943^(4194304/48000)` (about `0.91173`). Filter and
resampler history remain per instance across output calls and reset with the
APU. This does not model board variation, passive components, the DAC's analog
path, host conversion, or the listener's playback chain.

The project-authored impulse, step, 1/8-duty periodic, alternating-Nyquist, and
fractional-edge vectors have explicit peak, settling, and phase expectations.
They cover those listed inputs only; they do not claim general passband ripple,
alias rejection at every frequency, or perceived quality. The signal-vector
digest is FNV-1a 64 `4774cf68bba6447d`; the authored guest partition digest is
`2f62e8d5a6e54a99` (it was `35d72117f0cb6f4d` before the band-limited step,
`c89a0db6f083c345` before pulse and noise were centred on zero, and
`b5bb127cdda6a035` before the mixer headroom divide).

## SDL player behavior

The optional macOS SDL3 player requests 48 kHz signed-16 stereo input and lets
SDL adapt that stream to the selected playback device. Its main thread runs the
guest and is the only PCM producer. A callback consumes from a fixed SPSC ring;
it does not execute guest code. The ring stores 4096 frames and has a logical
ceiling of 3214 frames. The initial queue target reported by the measurement
route is 1606 frames, about two video frames; it is a tuning reference, not a
latency measurement or a promise that the queue remains at that level.

The host gain defaults to 100%. `[` and `]` change it by 10 percentage points
within 0% to 200%. Gain is applied in the SDL adapter and does not modify guest
APU registers. The title and F1 help report whether an SDL sink is available.
When no sink can be opened, the player discards and counts produced PCM while
guest execution remains host-paced.

Keyboard and gamepad button holds are tracked by source. Losing focus or
disconnecting one controller releases that source without releasing another
source's overlapping hold. The transition rules are:

| Transition | Guest/APU behavior | Host PCM and input behavior |
|---|---|---|
| Pause / resume | Pause freezes guest and APU time; resume continues their existing state. | Pause clears queued host PCM after callback quiescence; resume publishes fresh PCM. |
| Focus loss / gain | Focus loss pauses host-driven guest work; focus gain re-anchors host pacing and resumes only if the user had not paused. | Focus loss releases held input sources and clears queued PCM; a full guest input queue leaves releases pending for retry. |
| Reset | The battery-save transition succeeds before the core reset clears APU, resampler, and filter state. | Old host backlog is cleared after the save transition. A failed save leaves the active state in the existing retry/continue/cancel flow. |
| Successful ROM replacement | The old battery transaction completes before the new ROM is committed. | Old input, video, and host audio state are cleared only after commit. A failed replacement preserves the current session. |
| Audio device loss / recovery | Guest time semantics do not change. | The callback is quiesced before stale ring and SDL stream input are cleared and counted; the adapter follows SDL's default-device migration or reopen path. |

These are deterministic host/software transition rules. Injected device events
and the SDL dummy driver do not establish physical hotplug behavior. The
digital PCM, the player's host mixing and the dummy-backend smoke are software
evidence: no physical or perceptual audio qualification is claimed.

## Sustained measurement

After building the pinned SDL3 player, run:

```sh
bash tests/scripts/verify-phase3-player.sh
bash tests/scripts/measure-audio-playback.sh
```

The measurement script sets `SDL_AUDIO_DRIVER=dummy` before SDL initialization,
requires a successful dummy open/stream/close/recovery smoke, and runs an
authored pulse-register workload for 300 video frames in two call partitions:
one video-frame budget and repeated 792-half-dot budgets. It replaces the entry
program of an in-memory copy of the original project-owned visible demo; the
fixture remains unchanged. The fixture is MIT-licensed and its ROM digest is
`38afb54b40f4b6612906c7a68e367199d8bff135508a39d7acdc996bf3d86530`, recorded
with its source and rights notice in `fixtures/visible-demo/manifest.json`.
Each route writes and submits the exact 48 kHz sample count for the declared
300-frame emulated interval. A whole-instruction boundary may make the recorded
elapsed half-dot totals differ by at most the bounded operation tail; PCM
generated beyond the target interval is excluded from the output and SDL ring.
The in-window sample count and PCM SHA-256 must match exactly across partitions.
A timeout is 30 seconds per route by default and can be changed with
`GBB_AUDIO_MEASURE_TIMEOUT_SECONDS` (1–300 seconds).

The JSON receipt records the full Git revision, relevant source-tree status,
Release build, model, workload and fixture identities, PCM format/digest/count,
configured queue target and ceiling, ring high-water, application PCM
underflow frames and callback events, producer backpressure observations,
intentionally discarded host frames, SDL queued-input bytes, dummy lifecycle
result, and default-device availability. It is written under
`build/phase3-player/audio-measurement/` alongside each partition's PCM and
counter record. A dirty source-tree receipt is marked `dirty`; use a receipt
from the committed revision when reporting final evidence.

Counter names retain their scope:

- `app_pcm_underflow_frames` counts complete PCM frames the application callback
  could not supply from its ring. `app_pcm_underflow_events` counts callback
  service requests that had at least one missing byte. Neither proves a
  hardware device underrun or audible dropout.
- `producer_backpressure_events` counts checks where the producer found no ring
  capacity, plus rejected ring submissions. It is an application counter, not
  guest PCM loss. The measurement route fails if any produced frame cannot be
  submitted and the script checks emitted byte count against the exact frame
  count.
- `intentionally_discarded_host_frames` counts PCM deliberately removed when a
  sink is unavailable or a host queue is cleared. It does not claim that the
  physical device played or dropped those frames.
- `audio_stream_write_failures` counts SDL callback writes that the audio stream
  rejected. `audio_stream_write_failure_pcm_bytes` counts ring-backed PCM bytes
  consumed by rejected writes, including the unsubmitted tail of a partial
  frame that cannot be resumed safely. Zero-filled underflow bytes are excluded.
  This is adapter-side loss accounting; it does not establish hardware playback.
- `sdl_queued_input_bytes` is SDL's queued input-byte count. It is not ring
  occupancy, played-frame count, output backlog, latency, or proof of device
  starvation.

The default-device probe only opens the default route and reports available or
unavailable. It does not play the measurement workload. Dummy-device and
injected-event results remain separate from physical hotplug, identified
hardware, and listening evidence.

## Evidence classes and limits

| Evidence class | What it establishes | What it does not establish |
|---|---|---|
| Authored register/channel/sequencer tests | The declared deterministic DMG-CPU-B model behavior on tested guest programs. | Silicon identity, undocumented revision quirks, CGB APU behavior, or analog output. |
| Authored signal vectors and run partitions | Listed numerical response bounds, checked API bounds, and byte/count equality across exercised partitions. | All-frequency fidelity, a general throughput benchmark, or perceived quality. |
| Ring stress and sustained receipt | Bounded SPSC behavior, application-side queue counters, and same-output workload identity. | Hardware starvation, end-to-end latency, physical output, or listening quality. |
| SDL dummy open/stream/close and injected events | The built software backend opens, accepts stream input, closes, and follows tested recovery paths. | Physical device hotplug, every host driver, or that queued bytes reached a speaker. |
| Physical or perceptual observation | Not collected for this phase. | No physical DMG-CPU-B, board/revision equivalence, analog, or subjective sound-quality claim is made. |

No Nintendo boot ROM, commercial game image, unlicensed homebrew, or unresolved
third-party audio fixture is used by the measurement route.
