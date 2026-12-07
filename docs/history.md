# Experiment history

This page lists the experiments that came before the current
[design](design.md), in order, and what each one taught. They were made with
an earlier, unpublished prototype, which these docs call the September
prototype. Its files for the superseded experiments aren't published.

## Calibration coupons

The first coupon tested white over color in 0.08 mm layers: four
112 × 14 mm strips on 1.00 mm bases, each with 0 to 8 white layers (up to
0.64 mm). It was printed over green, yellow, red and orange and photographed.
A follow-up set moved to 0.12 mm layers: four 160 × 14 mm strips on 1.04 mm
bases, each with 0 to 12 white layers (up to 1.44 mm), plus a separate
14 × 14 × 2.48 mm white-only reference tile. **Taught:** white layers lighten
and desaturate a base color but don't add new hues, so usable shades have to
be measured, not assumed to follow white thickness in a straight line.

## First sphere panels

Two panels, 200 × 129.2 × 1.64 mm, followed the first coupon. Each hid a
rounded dome in front of a farther background. The binary panel had uniform
eight-layer white dots, 0.80 × 0.80 mm on a 0.96 mm grid, over a dark base.
The shaded panel gave each dot 0, 1, 2, 4 or 8 white layers, shared by both
dots of a stereo pair. Pairs sat on a whole-cell grid, so the dome had only
eight stereo separations (26 to 33 cells). **Taught:** shading adds tones,
not depth levels. A whole-cell grid quantizes depth however many colors the
panel has. Uneven white stacks add up to 0.64 mm of relief that may cast
shadows.

## Flat 0.24 mm sphere

The sphere moved to 0.24 mm layers and a flat top: four solid green
foundation layers, then four green and white tint layers, 1.92 mm thick
everywhere. Cells of 0.96 mm met edge to edge, with no gutters or tall
isolated dots. Its 199.68 × 128.64 mm panel is still Stareo's panel size.
**Taught:** the whole-cell grid still rounded every separation to one of
eight values, turning the hidden sphere into concentric terraces. Correct
stereo matching alone doesn't make a surface look smooth.

## Smooth and reversed spheres

The smooth sphere kept the same layers but moved texture boundaries
continuously along each row, with regions at least 0.60 mm wide in rows
0.96 mm high. Its spherical cap met the background at a shallow slope, so
both eye mappings stayed monotonic. It read as a concave hollow, so a
reversed version swapped the depth direction. The reversed version read as a
bulge, and the next prints (the mystery series and the hand-drawn Benchy)
kept its depth direction. A sphere printed this way looked smooth; see
[the sphere's print notes](prints/sphere.md).
**Taught:** exact edge placement removes terraces, and the depth direction
has to be checked on a preview with the intended viewing method.

## Mystery series

Four builds hid the same secret picture, using green, red, orange, yellow
and white. The first put four foundation layers of each region's own
color under four tint layers, for 17 nominal tones, so every foundation
layer needed all four colors. The five-band layered build gave each height
band a single filament (green foundation, then red, orange and yellow, then
white), with nested cutouts exposing each region's final color. It follows the
swap-by-layer idea as
[HueForge describes it](https://shop.thehueforge.com/blogs/news/what-is-hueforge).
The interleaved build kept the advancing colors and added 0 to 4 white
layers above each region's final color, for 20 recipes. The single-tint
build settled the construction: nine recipes, made of four base colors, each
plain or with exactly one white layer, plus white pixels of four green and
four white layers. **Taught:** advancing the base colors one band at a time
needs only three color changes, with white on its own nozzle. A tint takes
exactly one white layer, not a stack of them. The later five-filament prints
use these nine recipes, and so does the customizer's five-color shading
setup.

## Hand-drawn Benchy

The nine-tone Benchy hid a simplified side view of
[3DBenchy](https://www.3dbenchy.com/) by Creative Tools, drawn from the
official brochure as about a dozen flat shapes with guessed depths. It used
the nine-recipe construction. The texture engine of the time needed both eye
mappings to stay monotonic, so the drawing's edges were blurred by 1.4 mm and
its depth scaled to 0.45. An opposite-depth version reversed only the stereo
mapping, to make the boat stand out from the background rather than look
recessed. **Taught:** the old engine could show only soft, shallow depth. The
opposite-depth version became the base of the Sunset Benchy.

## Sunset screen experiments and the Sunset Benchy

Three screen previews recolored the opposite-depth Benchy's texture as a
sunset sky over green water, at three strengths: subtle, balanced and scenic.
Both copies of every pair kept the same color, and 48,000 sampled pairs per
version passed verification. Each became a print project, and a four-color
version without white followed, with pale tones turned into their base color.
The balanced composition is the
[Sunset Benchy listing on MakerWorld](https://makerworld.com/en/models/3348336),
published on 23 September 2026 with two plates: four colors plus white, and
four colors. See [its print notes](prints/sunset-benchy.md). **Taught:** the
texture's colors can carry a picture of their own while pairs stay matched.
Pair checks prove matching, not how easily people see the depth.

## Text-and-symbols customizer

`hidden-message.scad` is a single-file OpenSCAD customizer for MakerWorld's
Parametric Model Maker. It hides one or two lines of text and simple symbols,
with 2 to 9 colors, an optional shading color, palettes, patterns, frames and
guide marks. It draws its own glyphs and needs no fonts. An experimental
match filter reduced individual false matches, but a viewer saw blurry
horizontal bands, so it stays off. It was checked locally, not yet on
MakerWorld. It comes into this repository as `customizer/hidden-message.scad`,
where text mode keeps this behavior. **Taught:** two-level depth, as in text
and symbols, works with a whole-cell solver in OpenSCAD and doesn't terrace.
A point-match count doesn't measure how well people fuse the image.

## Tone atlas, stencil trials and the terraced spiral

Next came a way to hide any depth image, not just text. MakerWorld's
OpenSCAD can't read pixel values, so the solve ran locally and passed its
result to OpenSCAD as an SVG. A binary depth stencil carried the hidden shape
in three tiles and let OpenSCAD fill near and far planes. Tested on the
customizer's text, its best version kept 98.9% of intended foreground pairs
but only 89.4% of background pairs, and on screen it looked substantially
worse than the customizer's whole-cell solver. The exact-tone atlas instead carried the
solver's final tone for every cell, one tile per tone. For rounded depth, a
fractional-disparity encoder mixed the two nearest whole-cell offsets across
curved regions. A rectangular spiral ramp on a 0.8 mm grid was the test, and
its print still showed 15 depth levels as visible terraces. **Taught:** depth
encoded as whole-cell pair offsets terraces, and a finer grid can't fix it.
The atlas has to carry the solver's own result. The continuous solver
replaced this path; see the
[smooth-depth research](research/smooth-depth.md) and the
[smooth spiral](prints/spiral.md).

## Depth from photographs

Alongside the atlas trials, a still-life test scene, a generated image of an
apple, a pear and a vase, got its depth from a monocular depth model,
[MiDaS](https://github.com/isl-org/MiDaS). The model predicts relative
inverse depth, not millimeters, and it placed the bottom edge of the table
near the viewer. This work was dropped: estimated depth is not real geometry,
and the source images' rights were unclear. **Taught:** depth comes only from
real geometry, depth images made from real geometry, or designed abstract
shapes.

## Crisp Benchy

The crisp Benchy re-encoded the hand-drawn Benchy with the continuous solver,
with sharp outlines instead of the 1.4 mm blur and full-strength depth
instead of 0.45. Its first print showed the rail as a raised strip over a
sunken, flat hull, which the blur had hidden. Sculpting the hull by height
above the keel fixed the shape. A first attempt that scaled the curve to each
column ramped too steeply sideways at the stem, and the solver refused it.
**Taught:** accurate encoding only reproduces its input, so drawn shapes with
guessed depths look wrong once the blur is gone. This led to the
[real-model Benchy](prints/benchy-model.md), rendered from the CC0 3DBenchy
mesh and printed on 29 September 2026.
