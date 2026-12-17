#!/usr/bin/env python3
"""Generate and check the audio_step_q15 table in src/core/gabbaboy.c.

The table is a band-limited step: the running integral of a windowed sinc,

    h(t) = sin(pi fc t) / (pi t) * blackman(t / HALF_WIDTH),   |t| < HALF_WIDTH
    S(x) = integral(h, -HALF_WIDTH, x) / integral(h, -HALF_WIDTH, HALF_WIDTH)

sampled once per output sample. Entry [phase][tap] is round(32767 * S(tap - phase/8 - DELAY)):
tap 0 is the next output sample, phase counts eighths of the sample interval already elapsed at the
edge, and DELAY is the constant latency in samples. DELAY - HALF_WIDTH >= -1 and
15 - 7/8 - DELAY >= HALF_WIDTH, so every row starts from zero and ends at exactly 32767.

  generate-audio-step.py                 print the rows
  generate-audio-step.py --check SOURCE  fail unless SOURCE holds exactly these rows
"""
import math
import re
import sys

PHASES, TAPS = 8, 16
CUTOFF = 0.85  # of the output Nyquist frequency
HALF_WIDTH = 7.0
DELAY = 6.5
GRID = 256  # integration intervals per output sample


def impulse(t):
    if abs(t) >= HALF_WIDTH:
        return 0.0
    sinc = CUTOFF if t == 0 else math.sin(math.pi * CUTOFF * t) / (math.pi * t)
    u = math.pi * t / HALF_WIDTH
    return sinc * (0.42 + 0.5 * math.cos(u) + 0.08 * math.cos(2 * u))


def table():
    cumulative = [0.0]
    for i in range(int(2 * HALF_WIDTH * GRID)):  # midpoint rule
        cumulative.append(cumulative[-1] + impulse(-HALF_WIDTH + (i + 0.5) / GRID))

    def step(x):
        if x <= -HALF_WIDTH:
            return 0.0
        if x >= HALF_WIDTH:
            return 1.0
        position = (x + HALF_WIDTH) * GRID
        i = int(position)
        low, high = cumulative[i], cumulative[i + 1]
        return (low + (high - low) * (position - i)) / cumulative[-1]

    return [[round(32767 * step(tap - phase / PHASES - DELAY)) for tap in range(TAPS)]
            for phase in range(PHASES)]


def source_rows(source):
    body = re.search(r"audio_step_q15\[[^\]]*\]\[[^\]]*\] = \{(.*?)\n\};", source, re.S)
    if body is None:
        return None
    return [[int(v) for v in row.split(",")] for row in re.findall(r"\{([^{}]*)\}", body.group(1))]


def main(argv):
    rows = table()
    if not argv:
        print(",\n".join("    {%s}" % ", ".join(map(str, row)) for row in rows))
        return 0
    if len(argv) != 2 or argv[0] != "--check":
        print(__doc__, file=sys.stderr)
        return 2
    with open(argv[1], encoding="utf-8") as handle:
        source = handle.read()
    if source_rows(source) != rows:
        print("audio-step status=fail: table differs from the generator", file=sys.stderr)
        return 1
    # Negative control: a one-count change to the source table must be seen.
    value = str(rows[3][7])
    changed = source.replace(value, str(rows[3][7] + 1), 1)
    if source_rows(changed) == rows:
        print("audio-step status=fail: a changed table was not detected", file=sys.stderr)
        return 1
    print("audio-step status=pass rows=%d taps=%d" % (PHASES, TAPS))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
