# Sunset Benchy

The design published as the Sunset Benchy listing on MakerWorld: a sunset
over green water, with a hand-drawn Benchy hidden in it.

## Status

Published on 23 September 2026 as the
[Sunset Benchy listing on MakerWorld](https://makerworld.com/en/models/3348336),
under a CC BY-NC-SA license. The listing keeps its hand-drawn Benchy, an
approximation made before the project's rule that depth comes only from real
geometry, so new work uses the [real-model Benchy](benchy-model.md) instead.

## What's hidden

A simplified side-view relief inspired by
[3DBenchy](https://www.3dbenchy.com/) by Creative Tools: a curved hull,
raised bow, arched cabin opening, small window, roof, chimney and aft box.
It was drawn from the official 3DBenchy brochure as about a dozen flat
shapes with guessed depths. It is not a copy of the 3DBenchy model. The
texture engine of the time needed soft depth, so the drawing's edges were
blurred and its depth kept shallow.

The boat appears to float toward the viewer. It reverses the depth direction
of the earlier nine-tone Benchy, so a boat that looked recessed there
projects forward here. Only the stereo mapping changed, not the drawing.

The texture's colors make a second picture: a pixelated sunset over green
water. Three strengths were tried on screen (subtle, balanced and scenic),
and the balanced one, with stronger separation between sunset and water,
became the published design. Both copies of every stereo pair keep the same
color, and 48,000 sampled pairs per version passed verification. That proves
the matching, not how easily people see the boat (see
[history](../history.md)).

## How it's built

The published project has two plates:

| Plate | Filaments | Height | Project filament order |
|---|---|---|---|
| 4+1 Colors (multi-nozzle) | green, red, orange, yellow, white | 8 layers, 1.92 mm | 1 white, 2 red, 3 orange, 4 yellow, 5 green |
| 4 Colors | green, red, orange, yellow | 7 layers, 1.68 mm | the same list; slot 1 (white) is unused |

Both plates use the balanced composition and share:

- a 199.68 × 128.64 mm panel for a 0.4 mm nozzle, designed in 0.24 mm layers
  (the saved settings print the first layer at 0.2 mm and later layers at
  0.24 mm);
- four green foundation layers, then red, orange and yellow regions in that
  order. Finished colors stay exposed as later ones are added, which gives
  the surface a slight mosaic relief;
- the project's yellow, #FEC600.

**4+1 Colors (multi-nozzle)** has nine intended shades. Each base color can
be lightened with exactly one white layer above its final color, and white
pixels get four white layers directly on the green foundation. White prints
from the auxiliary nozzle. The guide marks are white.

**4 Colors** turns pale tones into their base color and white into yellow,
so it needs no white spool or second nozzle, and its colors fit a single
four-slot AMS. It has three intended material changes. Stereo matches are
preserved, but with fewer colors the Benchy may be harder to see. The guide
marks are yellow.

Open the 3MF as a project to keep its part assignments and settings, and
map the project colors to the actual spools before printing. The supplied
machine settings are for the Bambu Lab X2D; for another printer, select its
own printer profile and review the settings before slicing. Thin layers can
show some of the color beneath them, so finished shades depend on the spools.

## Viewing

Use comfortable, even light. Look through the panel as if at something
behind it, rather than crossing the eyes. Let the two guide marks near the
bottom become three, with the merged one in the middle, then give the hidden
shape a moment to appear. The Benchy projects forward from the background.
To try a preview on screen, start at about 200 mm wide and adjust for
comfort.

## Files

The published 3MF is on the listing. Starting with `v1.0.0`, release bundles
will carry a copy of the published project prepared for the public, with its
object names and saved account metadata cleaned. Its exact form will be
settled when releases are set up (see the [roadmap](../design.md#roadmap)).

The Python reference rebuilds both plates as one Bambu Studio project (see
[python/README.md](../../python/README.md)):

```bash
python -m stareo build sunset-benchy
```

The rebuilt project's printer settings are the published project's, byte
for byte, including the #FEC600 yellow. Every part's mesh matches the
published one to within 0.0001 mm. The two files' bytes differ: Bambu Studio
stores coordinates in single precision and places each part with its own
offset, and the rebuilt project has no plate thumbnails or slicing metadata.
Print files like these are under CC BY-NC-SA 4.0, in this repository and in
its releases, except the printer settings inside them
(`Metadata/project_settings.config`), which keep Bambu Studio's license, the
GNU AGPL 3.0.
