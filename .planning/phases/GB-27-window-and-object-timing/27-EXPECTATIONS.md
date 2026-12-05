# Phase 27 independent object expectations

These values were authored from the guest bytes below and the accepted Phase 26
startup contract before changing the object renderer. They are software-model
expectations, not a hardware trace. The PPU events use the first mode-3 callback
as their origin; the source suite supplies CPU/M-cycle observations only.

## Guest fixture

- DMG-CPU-B, LCDC `$93`, SCX/SCY/WY `0`, WX `167`; the window is disabled.
- Background map `$9800` selects tile 0, whose bytes are zero, and BGP `$E4`
  maps raw background color 0 to shade 0.
- OAM entry 0 is `{Y=$10, X=$10, tile=$01, attributes=$00}`. Thus its ordinary
  unflipped 8x8 row begins at visible X=8 on LY=0.
- Object tile 1 row 0 is low `$B2`, high `$6C`; OBP0 `$E4` is identity mapping.
- In left-to-right bit order the independently decoded raw object colors are
  `[1,2,3,1,2,2,1,0]`. Raw zero is transparent, so the expected visible shades
  at X=8..15 are `[1,2,3,1,2,2,1,0]`; every other pixel on LY=0 is shade 0.

## Pixel and event rows

The no-object Phase 26 row begins output X=0 sixteen half-dots after mode 3
starts. At output X=8 the object owns six consecutive modeled dot callbacks:

| Event | Address | Value | Half-dots from mode-3 callback |
|---|---:|---:|---:|
| object wait/selection | `$FE00` | OAM index 0 | 32 |
| low-plane address | `$8010` | row 0 | 34 |
| low-plane capture | `$8010` | `$B2` | 36 |
| high-plane address | `$8011` | row 0 | 38 |
| high-plane capture | `$8011` | `$6C` | 40 |
| merge into pending raw row | X=8 | raw color 1 | 42 |
| output X=8 | X=8 | raw color 1 | 44 |
| output X=15 | X=15 | raw color 0 | 58 |
| output X=159 | X=159 | raw background color 0 | 346 |
| mode 0 | — | mode 0 | 348 |

Each event timestamp is a declared whole-dot software step on the existing
machine timeline. This table intentionally does not claim that internal
substeps have those physical DMG dot positions.

## Latch and palette controls

The backing-memory control changes `$8010` immediately after low-plane capture
and `$8011` immediately after high-plane capture. The captured first object's
row must remain `[1,2,3,1,2,2,1,0]`. A later fetch of the same tile must read the
changed bytes. A guest OBP0 write to `$1B` between merge and emission must map
the retained nonzero raw colors to `[2,1,0,2,1,1,2]`; raw color zero remains
transparent and shows the BGP shade. These values distinguish retained raw
plane data from pre-palettized pixels.

## Evidence origin

- Startup origin and no-object cadence: Phase 26 Plan 26-03's accepted
  `mode3-entry-callback`/`8+N` whole-dot contract and D-305's derived mode-0
  boundary.
- Object rank and raw-zero transparency: Phase 27 D27-07/D27-08 and the pinned
  Pan Docs OAM guidance referenced from `27-RESEARCH.md`.
- Internal object-step spacing: an explicit supported software-model choice
  for this tracer only. The pinned Mooneye sprite test is compared only at its
  CPU/M-cycle observation windows; it is not a dot-level oracle.
