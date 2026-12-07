# Real-model Benchy

A side view of the Benchy, rendered from the real CC0 3DBenchy model and
hidden in a five-filament panel.

## Status

Printed on 29 September 2026. The hidden Benchy reads clearly and looks good.
This print is the project's quality bar: smooth depth, crisp edges and every
region printable. Its settings are the web app's fixed version-1 settings,
listed in the [design](../design.md).

## What's hidden

A side view of #3DBenchy, the 3D printing benchmark boat, seen from the port
side with the bow to the right. The hull's curves, the raised bow and its
hawsepipe, the cabin with its arched side doorway (open through to the
background, as on the real boat), the roof, the chimney and the stern rail
all come from the model's geometry.

Earlier Benchies, including the [Sunset Benchy](sunset-benchy.md), used a
hand-drawn approximation of flat shapes with guessed depths. Without the
blur that disguised it, the drawing looked wrong, which led to the rule that
depth comes only from real geometry ([history](../history.md)).

The depth map is made like this:

- **Orthographic side view.** Each point records the nearest surface of the
  mesh. A ray-casting test checks the render.
- **Scale.** The 60 × 48 mm boat is drawn 1.9 times larger, spanning
  114 × 91 mm of the picture area.
- **Depth.** The boat's true depth maps linearly from its far side, level
  with the background, to its nearest point at 0.8, in eye-depth units: one
  unit is a third of the viewing distance, about 133 mm at 40 cm. The boat is
  31 mm wide, 59 mm at panel scale, which true to scale would be about 0.44
  units at 40 cm, so 0.8 stretches the depth about 1.8 times. Pair
  separations run from 26.8 mm on the nearest hull to 31.68 mm on the
  background.
- **Steep surfaces become steps.** Surfaces turned more than about 75° from
  facing the viewer become single steps, which the solver handles as
  occlusion. A steep smooth ramp would squeeze the texture below the 1.0 mm
  printable width.

Each row comes from the same exact-separation solver as the
[smooth spiral](spiral.md).

## How it's built

- Nine recipes: four base colors (green, red, orange and yellow), each plain
  or with exactly one white layer, plus white.
- 0.24 mm first and regular layers, up to eight layers. Each region stops at
  its recipe's height, from 0.96 mm (plain green) to 1.92 mm (yellow tints
  and white), which gives the surface a slight mosaic relief.
- Panel 199.68 × 128.64 mm at 100% scale. Every printed region is at least
  1.0 mm wide.
- Parts Green, Red, Orange, Yellow and White. White prints from the
  auxiliary nozzle. Project filament order: 1 white, 2 red, 3 orange,
  4 yellow, 5 green; map these to the actual spools before printing.

Bambu Studio's command line sliced the project with no warnings: about
2 h 52 min and about 47 g of filament, with the same layer schedule as the
smooth spiral.

## Viewing

Hold the panel level, with the two white guide marks at the bottom, in even
light. Look through the panel as if at something behind it, until the two
marks become three, then look at the middle one. The boat stands out in
front of the background.

## Files

The 3MF is a Bambu Studio project: open it as a project to keep its parts
and filament assignments. The Python reference rebuilds it, along with a
print-scale preview and a depth reference image, with
`python -m stareo build benchy-model` (see
[python/README.md](../../python/README.md)). Its pattern is identical to the
printed one. The files aren't stored in the repository; build them with the
command above. A GitHub Release may carry them later.

## Credit

The hidden boat is rendered from [#3DBenchy](https://www.3dbenchy.com/) by
Creative Tools, released under
[CC0 1.0 Universal](https://www.3dbenchy.com/license/). The model is
`Single-part/3DBenchy.stl` from
[CreativeTools/3DBenchy](https://github.com/CreativeTools/3DBenchy),
downloaded on 28 September 2026: 11,285,384 bytes, SHA-256
`6ab57f1c3f8e86bc3cbd302c6fa6270acf06277c6335454e922419c25d42e97e`,
225,706 triangles, 60.0 × 31.0 × 48.0 mm with the bow toward +X. It comes
into this repository as `models/3DBenchy.stl`.
