# Atlas format

This page defines the stereogram SVG, format `stareo-atlas` version 2: the file
that carries a solved stereogram to the MakerWorld customizer. It is the
contract for the Python reference writer, the customizer, and the web app's
writer and validator.

## Overview

The Python reference, and later the web app, solves the stereogram before
writing the file, so every row of the picture is already a list of runs, each
a stretch of one tone level. The file is an atlas: a row of tiles side by
side, each holding one kind of region as plain black rectangles. Tile 0
holds the panel, tile 1 the trim, and each later tile one tone level.

The customizer cuts the tiles apart and stacks colored layers on them. It never
reads numbers from the file: OpenSCAD can turn an upload into geometry, but it
can't read the file's contents as numbers. [design.md](design.md) explains why
the work is split this way.

## Units and numbers

- All lengths are millimeters. The `<svg>` element's `width` and `height` carry
  an `mm` suffix, and its `viewBox` matches them, so one user unit is 1 mm.
- Every `<rect>` attribute is a number with exactly five decimals, such as
  `0.90000`. The document's width and height are written the same way.
- x grows to the right and y grows downward, as in SVG.
- On this page, panel coordinates are measured from the panel's top-left
  corner, y down. Document coordinates are the numbers written in the file.

## Fixed constants

| Constant | Value |
|---|---|
| Tile pitch | 300 mm |
| Window | 290 × 290 mm |
| Tile *k* | x from 300*k* to 300*k* + 290 mm, y from 0 to 290 mm |
| Tone levels | at most 16 |
| Inset | 0.05 mm on every side of each trim and tone rectangle |
| File size | at most 2,000,000 bytes (2 MB) |
| Rectangles | at most 50,000 per file, the panel rectangle included |

These constants don't depend on the panel size and are chosen not to change.
The inset has changed once, before upload mode was published (see
[The inset rule](#the-inset-rule)). A panel fits when its width and height are
each more than 0 and at most 290 mm.

## Tiles

| Tile | Group id | Holds |
|---|---|---|
| 0 | `panel` | One rectangle covering the whole panel, not inset. It becomes the Color 1 foundation. |
| 1 | `trim` | The two guide marks and, in test files only, an orientation marker "F". |
| 2 + *i* | `tone-`*i* | Tone level *i*, counting from 0: one rectangle per run per row. |

The frame band is not a shape. It is the foundation color showing around the
picture, as on the printed Benchy.

A file with *T* tone levels has 2 + *T* tiles and the same number of groups.
A tile with nothing in it still has its group, written empty. A picture always
fills at least one tone tile, and the customizer takes a file with no tone
rectangle at all for [no stereogram](#how-the-customizer-reads-the-file).

## Panel placement

Every tile holds the panel at the bottom of its 290 mm window. A point at panel
coordinates (*px*, *py*) in tile *k* is written at:

- x = 300*k* + *px*
- y = 290 − *H* + *py*

where *H* is the panel height. For the 128.64 mm Benchy panel, the y offset is
290 − 128.64 = 161.36 mm.

An importer that flips y, as OpenSCAD's SVG import does, maps the bottom of
the window to y = 0. Once the tile is moved back by 300*k* mm (see
[How the customizer reads the file](#how-the-customizer-reads-the-file)), the
panel's corner sits at the tile origin, the panel covers 0 to *W* by 0 to *H*,
and the picture reads normally from above.

> **Provisional.** This convention, and the millimeter scaling it relies on,
> hold for OpenSCAD's own SVG import. They stay provisional until the
> [platform check](platform-check.md) confirms MakerWorld's orientation and
> millimeter scaling. Any correction found there is recorded in
> [Platform corrections](#platform-corrections) below.

## The inset rule

The writer shrinks every trim and tone rectangle by 0.05 mm on every side: x
and y grow by 0.05 mm, and width and height shrink by 0.1 mm. Neighboring runs
are then separated by 0.1 mm seams. Both copies of a stereo pair shrink
equally, so their separation doesn't change.

The panel rectangle is not inset.

The seams keep neighboring tiles apart in the slicer. Bambu Studio fills gaps
narrower than twice its "Slice gap closing radius", which is 0.049 mm by
default, so seams have to be wider than 0.098 mm (see
[Wider gaps](platform-check.md#wider-gaps)). Files written before 15 December
2026 have an inset of 0.03 mm. They are still valid version 2 files, because
readers don't depend on the inset, but their seams close unless that setting is
changed to 0.

A rectangle 0.1 mm wide or tall, or smaller, would vanish after the inset,
and so would one whose inset width or height rounds to 0 at five decimals.
Writing one is an error, not a silent drop.

## Document structure

The file holds these elements, in this order, and nothing else:

1. `<svg>`, the root, with only these attributes:
   - `xmlns="http://www.w3.org/2000/svg"`;
   - `width`: 300(*n* − 1) + 290 mm for *n* tiles, with the `mm` suffix;
   - `height`: `290.00000mm`;
   - `viewBox`: `0 0`, then the width and the height without units.
2. `<desc>`, holding the JSON metadata described in [Metadata](#metadata).
3. `<g id="panel" fill="black">`, holding the panel rectangle.
4. `<g id="trim" fill="black">`, holding the trim rectangles.
5. `<g id="tone-0" fill="black">`, `<g id="tone-1" fill="black">` and so on,
   one group per tone level in order, at most 16.

Each `<g>` has only an `id` and `fill="black"`, and holds only `<rect>`
elements. Each `<rect>` has only `x`, `y`, `width` and `height`, all numeric
with five decimals, and no children. Widths and heights are always positive.

The Python reference writer puts each element on its own line, writes no XML
declaration, and ends the file with a newline. That layout is not part of the
contract. The web app's TypeScript writer, once built, must agree with the
Python writer on the parsed rectangles and the parsed JSON, not on bytes.

### Example

The start of the Benchy file with the orientation F, abbreviated. `...` marks
omitted text; a real file never contains it.

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="3290.00000mm" height="290.00000mm" viewBox="0 0 3290.00000 290.00000">
<desc>{"app": "...", "app_version": "...", "eye_mm": 63.36, "format": "stareo-atlas", "grid_mm": 0.02, "panel_mm": [199.68, 128.64], "picture_mm": [192.0, 115.2], "seed": ..., "source": "...", "tone_levels": 9, "version": 2}</desc>
<g id="panel" fill="black">
<rect x="0.00000" y="161.36000" width="199.68000" height="128.64000"/>
</g>
<g id="trim" fill="black">
<rect x="382.61000" y="284.29000" width="1.82000" height="1.82000"/>
<rect x="414.29000" y="284.29000" width="1.82000" height="1.82000"/>
<rect x="306.05000" y="282.01000" width="1.10000" height="6.50000"/>
<rect x="307.25000" y="282.01000" width="3.50000" height="1.10000"/>
<rect x="307.25000" y="284.71000" width="2.30000" height="1.10000"/>
</g>
<g id="tone-0" fill="black">
...
</g>
...
<g id="tone-8" fill="black">
...
</g>
</svg>
```

## Metadata

The `<desc>` element holds one JSON object. OpenSCAD ignores it; the validator
and the tests read it. The object has exactly these keys, and only `source`
may be left out:

| Key | Holds |
|---|---|
| `app` | The name of the program that wrote the file, as a string. |
| `app_version` | That program's version, as a string. |
| `eye_mm` | The eye separation in mm. |
| `format` | Always `"stareo-atlas"`. |
| `grid_mm` | The solver's grid step in mm. |
| `panel_mm` | The panel's width and height in mm, as a two-number array. |
| `picture_mm` | The picture area's width and height in mm, as a two-number array. Its position in the panel isn't recorded. |
| `seed` | The texture seed. |
| `source` | The input file name. Optional. |
| `tone_levels` | The number of tone levels. |
| `version` | Always `2`. |

Rules for the JSON:

- `source` is optional. The web app will let the user leave the input file
  name out, since the SVG travels to MakerWorld when it is uploaded.
- The JSON is ASCII only, with sorted keys. Any other character is written
  as a `\uXXXX` escape.
- `&`, `<` and `>` are written as `\u0026`, `\u003c` and `\u003e`, so the
  file never holds an XML entity reference. A JSON parser reads these
  escapes back as the original characters.
- NaN and infinities are not allowed.

## Writer errors

A writer checks everything before it writes. It refuses, and writes nothing,
when:

- the panel's width or height, rounded to five decimals, is 0 or less, or more
  than 290 mm;
- there are more than 16 tone levels;
- a trim or tone rectangle has a value that isn't finite;
- a trim or tone rectangle would vanish after the inset;
- a trim or tone rectangle leaves the panel at its five-decimal size, allowing
  10⁻⁹ mm for rounding;
- the file would hold more than 50,000 rectangles;
- the file would be larger than 2,000,000 bytes;
- the metadata holds NaN or an infinity.

The 50,000-rectangle cap can't bind before the 2,000,000-byte cap. A rectangle
line is at least 66 bytes, so the byte cap trips near 30,000 rectangles. Both
caps are still checked.

## Validator checks

The web app's validator will check every file again before it offers the
download. The Python reference's tests check that its output uses only this
subset.
A file passes only if:

- it is ASCII only;
- it is at most 2,000,000 bytes and holds at most 50,000 rectangles;
- it has no DOCTYPE, entity declarations or entity references: no `<!` and no
  `&` anywhere;
- its only elements are `<svg>`, `<desc>`, `<g>` and `<rect>`, in the
  [document structure](#document-structure) above;
- every attribute is one the structure allows, and every `<rect>` attribute
  is a number with five decimals;
- it has no external references, `<image>`, `<use>`, styles, scripts or
  transforms;
- its group ids are `panel`, `trim`, `tone-0`, `tone-1` and so on, in that
  order, with at most 16 tone groups;
- the `<desc>` JSON follows the [metadata](#metadata) rules, with `format`
  `"stareo-atlas"` and `version` 2;
- every coordinate is finite and inside its tile: for a rectangle in tile *k*,
  x ≥ 300*k*, x + width ≤ 300*k* + 290, y ≥ 0 and y + height ≤ 290.

## How the customizer reads the file

The customizer, `customizer/hidden-message.scad`, reads the file only in upload
mode. The [platform check](platform-check.md)'s `spike.scad` reads the tiles the
same way.

- **Upload parameter.** `Stereogram_File = "default.svg";`, the name MakerWorld
  requires for an upload. As far as is known, creators can't ship their own
  `default.svg`: MakerWorld uses a built-in placeholder until a user uploads a
  file, its logo at the time of the platform check. So the customizer opens in
  text mode, and upload mode is opt-in. The Benchy sample,
  `customizer/samples/benchy-atlas.svg`, ships as a download.
- **No stereogram.** A stereogram has something in a tone tile, and everything
  in every tile lies on the panel, give or take 0.01 mm. When either fails, the
  customizer ignores the file and builds a small sign that says "UPLOAD A STAREO
  SVG". That covers no file, and almost any ordinary picture or resized
  stereogram. It doesn't go by the file's name, since MakerWorld may keep the
  name `default.svg` for an uploaded file.
- **Tile extraction.** Each tile is cut out of the import with the 290 mm
  window:

  ```openscad
  module tile(k) {
    intersection() {
      translate([-300 * k, 0]) import(file = Stereogram_File);
      square([290, 290]);
    }
  }
  ```

  The file is read only through this import and the one that checks for shapes
  off the panel. OpenSCAD can't read `<desc>`, so the customizer relies only on
  the fixed constants above.
- **Geometry.** Tile 0 becomes the Color 1 foundation. Tile 1 uses the trim
  recipe. Tone level *i*, in tile 2 + *i*, uses recipe *i* mod *T*, where *T*
  is the number of recipes the color settings produce. The recipes' order is
  the customizer's own, and differs from `spike.scad`'s: Color 1, the opaque
  shade, the other plain colors, then each tint in turn. So a file with fewer
  levels than recipes still uses as many of the chosen colors as it can. Both
  copies of a pair share a tone level, so pairs keep matching colors; merging
  levels only lengthens runs. Each color becomes a filament, and `color()`
  stays outside boolean operations.

## Worked example: the Benchy

These are the values of the real-model Benchy
([print notes](prints/benchy-model.md)), made from
[3DBenchy](https://www.3dbenchy.com/) by Creative Tools, CC0.

| Value | Benchy |
|---|---|
| Panel | 199.68 × 128.64 mm |
| Picture area | 192 × 115.2 mm, 3.84 mm from the panel's left and top edges |
| Rows | 120 rows of 0.96 mm |
| Grid | 0.02 mm |
| Eye separation | 63.36 mm |
| Tone levels | 9, in tiles 2 to 10 |
| Document | 11 tiles, 3,290 × 290 mm |
| Panel's y offset in each tile | 161.36 mm |

The picture area covers panel x from 3.84 to 195.84 mm and y from 3.84 to
119.04 mm. The foundation shows around it as a 3.84 mm band on the left, top
and right, and as a 9.6 mm strip below the picture, which holds the trim.

The trim in panel coordinates before the inset, and as written in tile 1:

| Shape | Panel (x, y, width, height) | Written (x, y, width, height) |
|---|---|---|
| Guide mark | 82.56, 122.88, 1.92, 1.92 | 382.61, 284.29, 1.82, 1.82 |
| Guide mark | 114.24, 122.88, 1.92, 1.92 | 414.29, 284.29, 1.82, 1.82 |
| F, upright bar | 6, 120.6, 1.2, 6.6 | 306.05, 282.01, 1.1, 6.5 |
| F, top bar | 7.2, 120.6, 3.6, 1.2 | 307.25, 282.01, 3.5, 1.1 |
| F, middle bar | 7.2, 123.3, 2.4, 1.2 | 307.25, 284.71, 2.3, 1.1 |

The guide marks are one background repeat (31.68 mm) apart. Only the platform
check's test file has the F.

After OpenSCAD's import, which flips y, and tile 1's move back by 300 mm, the F
covers x from 6.05 to 10.75 mm and y from 1.49 to 7.99 mm. Its top bar reaches
farthest right, so it reads upright and unmirrored from above. The panel covers
x from 0 to 199.68 mm and y from 0 to 128.64 mm.

Tone rectangles follow the same rules. A run at panel (10, 4.8), 1.5 mm long
in the 0.96 mm row that starts there, at tone level 2, is written in tile 4 at
x = 1210.05, y = 166.21, with width 1.4 and height 0.86.

The platform check's Benchy file with the F holds 10,640 rectangles and is
about 744 KB. The sample `customizer/samples/benchy-atlas.svg` is the same
stereogram without the F.

## Versioning

This page describes version 2. A change that breaks old readers bumps the
version. Readers check `format` and `version`, and reject a file with an
unknown version. The customizer can't read `<desc>`, so the web app's
validator will make this check before the download.

## Accepted risk

The customizer can't inspect an upload before importing it. A foreign or
hostile SVG yields the "UPLOAD A STAREO SVG" sign, or wrong or missing shapes.
Containing OpenSCAD's parser and bounding its run time are the job of
MakerWorld's sandbox, as for every model that accepts uploads.

## Platform corrections

Corrections to the orientation or scaling found by the
[platform check](platform-check.md) are recorded here. The check on
7 December 2026 found none: MakerWorld imported the SVG at the expected scale,
at the origin and in the expected orientation.
