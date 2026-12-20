# Latency and responsiveness measurement

This page defines how GabbaBoy measures the four responsiveness axes. It is a method, not a
resolution: this phase measures the owner's four perceptual reports (choppy Game B, the jump sound
arriving after the jump, floaty controls, a fast timer); it does not claim any of them is fixed.
The harness measures the core-side contribution only. The display, audio device and frontend path
need the Deck run or a capture, so a small core-side number is not the whole latency.

## The four axes

| Axis | Method | Control that must change it | Where it runs |
|---|---|---|---|
| Frame pacing | record a monotonic interval around each `retro_run` over N calls and the guest half-dots per call from the test-only phase export | `--pace 50` changes the wall-clock intervals but not guest time per call; `--delay-input 1` leaves pacing unchanged | CI: guest time per call and audio samples per call (deterministic). Deck: real intervals through RetroArch/ES-DE |
| Input-to-frame | save the state, press a button, and count calls to the first frame digest that differs from idling from the same state; record the phase at the saved state | `--delay-input 1` shifts the result by exactly one frame and nothing else; an idle run on a no-input cart has no response | CI: authored cart and the delay control. Deck: the owner's Adventure Island A/B |
| Input-to-audio | from the same saved state, record the first audio batch whose PCM digest differs from idling | `--delay-input 1` shifts the first changed batch by exactly one call; a muted cart produces no change | CI: authored tone cart. Deck: the same cart and the owner's jump-sound scene |
| Timer cadence | an authored cart increments a 16-bit counter once per VBlank and mirrors it to cartridge RAM; the run records the counter and the guest half-dots | the counter equals the known one-per-VBlank value for the frame count; `--delay-input 1` leaves it unchanged; `--pace 50` changes the wall-clock time only | CI: guest counter versus emulated time. Deck: counter versus wall clock |

## Controls and the CI-versus-Deck split

- CI uses authored carts generated in memory and deterministic guest-time counters. No wall-clock
  pacing is asserted as a performance result on shared runners.
- The Deck run measures the real display and audio path through the installed core. It is the only
  place the end-to-end latency is observed; the lane measures the core-side contribution.
- Each axis has a change assertion and a paired non-change assertion, so a result that moves for
  the wrong reason fails the control instead of passing as a measurement.
- The four perceptual reports are measured, not resolved, in this phase. A fix is conditional on
  the Deck measurement and is not part of the measurement work.

## Running it

`tests/scripts/libretro-startup-lane.py` drives the built test-only module. The lane accepts
`--delay-input N` and `--pace HZ`, and the `pacing`, `input_to_audio` and `timer` steps write their
records into the canonical measurement JSON. `tests/scripts/test-compat-latency-controls.py`
(core-backed) and `tests/scripts/test-libretro-startup-lane.py --smoke-latency` exercise the same
surface. The [Steam Deck guide](steam-deck.md) carries the Deck command and the
sanitize-before-return rule.

## What this does not establish

- The numbers are core-side. They do not include the frontend buffer, the display refresh, the
  audio device or the physical input path.
- A paced run on a shared machine is a control, not a performance claim.
- No latency percentage and no "fixed" statement appears here. The measurement phase records the
  four axes; the fix phase owns any change.

## The line-72 frame-alignment baseline

The authored-cart CTest `compat_line72_controls` pins the frame-boundary baseline with the authored
frame-alignment cart. The deferred cart polls `LY` at line 72 and writes the visible change from the VBlank handler
after line 144; on the current core it presents the first changed frame 2 calls after the press. The
immediate variants poll lines 112, 113 and 143 and write straight after the poll; each presents it
after 1 call. Two runs of the deferred cart agree, so the counts are deterministic, and the test-only
phase export records the call boundary.

The pre-fix core measured deferred 3 and immediates 1,1,1 on the Deck (the Phase 37 decision).
After `retro_run` ends at the PPU frame-complete event and the adapter carries signed frame debt, the
authored control reads deferred 2 and immediates 1,1,1. The signed debt repays a boundary overshoot
on the next call, so the 2 target holds without changing the immediate cases. A post-fix Deck run
would use the deferred 2 target; the committed pre-fix Deck decision and its evidence are unchanged,
and this page does not claim a new Deck measurement.

