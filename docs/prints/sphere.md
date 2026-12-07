# Sphere

A green and white panel hiding the front of a sphere, made in three
versions that took the project from terraced depth to smooth depth.

## Status

A sphere made with the smooth method was printed by 28 September 2026, and
it looked smooth.

- **Flat sphere:** superseded by the smooth sphere, with no print recorded.
- **Smooth sphere:** seen as a concave dent instead of the intended bulge.
- **Reversed sphere:** made for comparison, and read as a bulge. Its depth
  direction and viewing method became the reference for the next designs.

## What's hidden

The rounded front of a sphere against a flat background. It is a designed
abstract shape, so the design itself is the true depth. The top surface is
flat; the depth comes only from how the pattern repeats along each row.

**Flat sphere.** Rows of 0.96 mm cells meet edge to edge, and the two copies
of each stereo pair sit a whole number of cells apart. That rounds every
separation to one of eight values, so the sphere shows as concentric
terraces. Correct stereo matching alone doesn't make a surface look smooth.

**Smooth sphere.** Texture boundaries move continuously along each row, so
each edge's partner sits at its exact separation. The texture is random
intervals of varying width, at least 0.60 mm, in rows 0.96 mm high. The
target is a continuous spherical cap that meets the background with a
gentle slope, which keeps both eye mappings monotonic and the matching
continuous.

**Reversed sphere.** The same layers and pattern method, with the encoded
depth reversed. Its center pairs sit 36.21 mm apart, against 31.68 mm for
the background; the smooth sphere's center separation is 25.34 mm. The
image and colors are not flipped.

## How it's built

All three versions share one construction:

- 0.24 mm first layer and 0.24 mm layers after it: eight layers, 1.92 mm
  thick, on a 199.68 × 128.64 mm panel at 100% scale.
- Layers 1 to 4: solid green, up to Z = 0.96 mm. Layers 5 to 8: a green and
  white mosaic, finishing at Z = 1.92 mm everywhere.
- Two parts: green (foundation and tint underlayers) and white (tint top
  layers). White prints from the auxiliary nozzle.
- Solid infill, with no adaptive layers, supports or ironing.

Each region gets one of five tone levels: 0 to 4 of its four tint layers
are white, counted from the top. Both copies of a stereo pair always get the
same recipe. Four white layers (0.96 mm) are presumed to be full white, not
a measured opacity. On the flat sphere, the border is green and the two
guide marks are inset white squares, flush with the mosaic. No print time or
filament use was recorded.

## Viewing

Hold the panel level and straight on, with the guide marks at the bottom,
about 35 to 50 cm away in diffuse light. Look through the panel as if at
something behind it, until the two guide marks become three, then look at
the middle one. The sphere should appear as one rounded bulge in front of
the background.

On screen, show the preview about 200 mm wide, so the pattern repeats at
the printed spacing.

If the sphere looks like a dent, compare the smooth and reversed versions
with the same viewing method. Crossed-eye fusion of a parallel-view pattern
can reverse depth.

## Files

The 3MF files are plain multipart geometry, not configured printer projects.
Import each one as a single assembly, keep the material shells together, and
assign the green and white parts to their filaments.

The Python reference rebuilds the smooth sphere with
`python -m stareo build sphere` and the reversed sphere with
`python -m stareo build sphere --opposite-depth` (see
[python/README.md](../../python/README.md)). Their patterns are identical to
the September prototype's files. They aren't stored in the repository; build
them with the commands above. A GitHub Release may carry them later. Related:
[smooth-depth research notes](../research/smooth-depth.md) and
[history](../history.md).
