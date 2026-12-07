# Smooth spiral

A rectangular spiral ramp made with the exact-separation solver, compared
here with the earlier terraced spiral.

## Status

Printed on 28 September 2026. The stereogram effect works well. It replaces
the terraced spiral, an earlier print of the same hidden shape on a 0.8 mm
grid that showed visible terraces.

## What's hidden

A strip that winds in a rectangular spiral, descending steadily from its
outer end to the center, where it is narrow and deep. It is a designed
abstract shape, so the design itself is the true depth. Its path, taper and
depth direction match the terraced spiral; only the stereo encoding changed.

The terraced spiral came from the OpenSCAD path, which pairs whole 0.8 mm
cells. One 0.8 mm step is about 412 arcseconds of disparity at 40 cm,
roughly 15 to 20 times a typical stereo threshold, so each step shows. On
the vertical legs, whole rows snapped to one depth.

The smooth spiral comes from the Python reference's occlusion-aware row
solver. It places every region boundary at its exact position, to 0.02 mm.
At the strip's hard edges, points that only one eye can see get fresh
texture. Thin runs are repaired by recoloring whole linked groups of pairs.
A row that still has one is colored again, up to 100 times, and then the
solver stops with an error rather than print it.

| | Terraced spiral | Smooth spiral |
|---|---|---|
| Pairing | whole 0.8 mm offsets | exact, to 0.02 mm |
| Depth levels | 15 | 514 distinct separations |
| Strip edges | 0.8 mm depth feather | hard |
| Panel | 200 × 121.6 mm | 199.68 × 128.64 mm |

## How it's built

- Nine recipes, as on the [real-model Benchy](benchy-model.md): four base
  colors (green, red, orange and yellow), each plain or with exactly one
  white layer, plus white.
- 0.24 mm first and regular layers, up to eight layers. Each region stops at
  its recipe's height, from 0.96 mm (plain green) to 1.92 mm (yellow tints
  and white), which gives the surface a slight mosaic relief.
- Panel 199.68 × 128.64 mm at 100% scale. Every printed region is at least
  1.0 mm wide.
- Parts Green, Red, Orange, Yellow and White. White prints from the
  auxiliary nozzle. Project filament order: 1 white, 2 red, 3 orange,
  4 yellow, 5 green; map these to the actual spools before printing.

Bambu Studio's command line sliced the project with no warnings:

| Item | Result |
|---|---|
| Estimated time | About 2 h 50 min |
| Filament | About 46 g (31 g of it green) |
| Filament changes | 3 |
| Layers 1–4 | Green |
| Layers 5, 6, 7 | Red, orange, yellow, each with white |
| Layer 8 | White |

## Viewing

Hold the panel level, with the two white guide marks at the bottom, in even
light. The marks are one background repeat (31.68 mm) apart. Look through
the panel as if at something behind it, until the two marks become three,
then look at the middle one.

The strip should descend steadily from its outer end to the center, with no
shelves, even on the vertical legs. Near the center, the background hides
parts of the strip's floor from one eye. That is ordinary occlusion, so the
innermost turn may read less crisply. If the depth looks inside out, the
Python reference can also build the opposite depth direction.

## Files

The 3MF is a Bambu Studio project: open it as a project to keep its parts
and filament assignments. Each build also has a print-scale preview with
illustrative colors, and a depth reference image (white near, black far).
The Python reference rebuilds these files with
`python -m stareo build spiral`, adding `--opposite-depth` for the opposite
direction (see [python/README.md](../../python/README.md)). Its pattern is
identical to the printed one, but its project carries the real-model Benchy's
printer settings rather than the spiral's (one wall loop instead of two, for
example), so its slicing results can differ from the table above. The files
aren't stored in the repository; build them with the command above. A GitHub
Release may carry them later. The
[smooth-depth research notes](../research/smooth-depth.md) record how the
solver came about, and
[history](../history.md#tone-atlas-stencil-trials-and-the-terraced-spiral)
summarizes the terraced spiral.
