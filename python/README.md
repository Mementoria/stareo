# Python reference

The pipeline behind Stareo's printed stereograms. It solves the stereogram
rows, builds print files and Bambu Studio projects, writes the stereogram SVG
for the customizer's planned upload mode, and generates the shared test
fixtures. The customizer, and the web app once it is built, are meant to match
it.

## Install

You need Python 3.10 or later. From the repository root, preferably in a
virtual environment:

```bash
python -m pip install -e 'python[test]'
```

This installs NumPy, Pillow and SciPy, plus pytest for the tests. The package
isn't published to PyPI; install it from this repository, whose `LICENSE` and
`LICENSES/` cover it. This folder holds copies of the two license texts the
package needs, `LICENSE` (MIT, for the code) and `LICENSE.AGPL-3.0-only.txt`
(for the printer settings), so a wheel or sdist built from it carries them.

## Build a print

```bash
python -m stareo build DESIGN [--opposite-depth] [--out FOLDER]
```

The files go to `build/DESIGN` (or `build/DESIGN-opposite`) unless you give
`--out`. A build takes from a few seconds to about a minute.

The real-model Benchy, the stereogram SVG and the fixtures read
`models/3DBenchy.stl`. The package finds it when it is installed editable from
this repository, as above; otherwise pass the file with `--model STL`.

| Design | Builds | `--opposite-depth` |
|---|---|---|
| `sphere` | The [smooth sphere](../docs/prints/sphere.md) | builds the reversed sphere |
| `spiral` | The [smooth spiral](../docs/prints/spiral.md) | the outer end behind the background |
| `benchy-model` | The [real-model Benchy](../docs/prints/benchy-model.md), rendered from `models/3DBenchy.stl` | the boat behind the background |
| `benchy-drawn` | The hand-drawn Benchy, which looks recessed | makes the boat stand out, as in the Sunset Benchy |
| `nozzle` | The [nozzle with a curl of filament](../docs/prints/nozzle.md) | the nozzle behind the background |
| `sunset-benchy` | Both plates of the [Sunset Benchy](../docs/prints/sunset-benchy.md) listing | not available |

Each five-filament design writes:

- `NAME-geometry.3mf`: the five parts as plain geometry;
- `NAME-bambu.3mf`: the same parts as a Bambu Studio project;
- a preview image with illustrative colors, and `depth-reference.png`, the
  encoded depth with white nearest and the background mid-gray;
- `pattern.json`: every row's `[start, end, level]` runs in mm, top row first;
- `manifest.json`: the layer construction and the numbers that describe the
  print.

The sphere writes one plain geometry 3MF (`sphere-smooth.3mf`, or
`sphere-reversed.3mf`) with a green and a white part, plus `sphere-preview.png`,
`hidden-depth.png` (white nearest: the background is black for the smooth
sphere and white for the reversed one), `pattern.json` and `manifest.json`. The
Sunset Benchy writes `sunset-benchy-bambu.3mf`, one project holding both
plates, plus each plate's geometry, preview and pattern, and `manifest.json`.

Open a `-bambu.3mf` file in Bambu Studio as a project, not as geometry, to
keep its parts and filament slots: 1 white, 2 red, 3 orange, 4 yellow and
5 green, with white on the auxiliary nozzle. Map the slots to your spools
before printing.

The Python reference writes these projects, but their `Application` metadata
names Bambu Studio 02.08.02.61, the version that saved the listing's 3MF.
While this package was written, that version was seen to load a project's
printer settings only from a 3MF that named Bambu Studio as the program that
saved it.

### Printer settings

`src/stareo/data/x2d-project-settings.json` holds the printer settings saved
with the 3MF of the
[Sunset Benchy listing on MakerWorld](https://makerworld.com/en/models/3348336),
byte for byte: a Bambu Lab X2D with a 0.4 mm nozzle and five PLA filaments.
Bambu Studio 02.08.02.61 wrote it from Bambu Lab's stock presets
(`Bambu Lab X2D 0.4 nozzle`, `0.24mm Standard @BBL X2D` and
`Bambu PLA Basic @BBL X2D 0.4 nozzle`) and its built-in defaults, so the file
keeps Bambu Studio's license, the GNU AGPL 3.0, while the package's code is
MIT. For the listing, published on 23 September 2026, nine process settings
were changed from those presets and defaults: `wall_loops` 2 to 1,
`wall_generator` classic to arachne, `sparse_infill_density`,
`skin_infill_density` and `skeleton_infill_density` 15% to 100%,
`sparse_infill_pattern` grid to alignedrectilinear, `infill_direction` 45 to
0, `bridge_angle` 0 to 180 and `enable_arc_fitting` 1 to 0. The nozzle
assignment, the flush volumes, the prime tower position and the filament
colors are the project's own. The colors are all Bambu PLA Basic colors.

The Sunset Benchy project uses the settings unchanged, including the listing's
Sunflower Yellow, `#FEC600`. The other projects use the changes the real-model
Benchy was printed with, including a 0.24 mm first layer, zig-zag sparse infill
and the default yellow, `#F4EE2A` (`stareo.bambu.PRINTED_BENCHY_SETTINGS`).
Every `-bambu.3mf` the package writes carries these settings, or the
real-model Benchy's changes to them, as `Metadata/project_settings.config`,
under the same license. For another printer, choose its own profile in Bambu
Studio and review the settings before slicing.

## Write the Benchy stereogram SVG

```bash
python -m stareo atlas customizer/samples/benchy-atlas.svg
python -m stareo atlas customizer/platform-check/benchy-with-marker.svg --marker
```

The first is the sample that users will download for the customizer's upload
mode. The second adds the orientation "F" that the
[platform check](../docs/platform-check.md) looks for. Both follow the
[atlas format](../docs/atlas-format.md).

## Regenerate the fixtures

```bash
python -m stareo fixtures
```

Run it from the repository root. It rewrites `fixtures/`:

| File | Holds |
|---|---|
| `solver/rows.json` | Depth rows, with every visible pair and linked group the solver finds. These steps use no random numbers, so another implementation must match them exactly. `eye_units` is the eye separation in grid cells, and depths are in eye-depth units (see `stareo.solver.RowSettings`). |
| `atlas/*.svg`, `atlas/cases.json` | Small valid stereogram SVGs, and how each one parses. |
| `atlas/refusals.json` | Writer inputs that a writer must refuse. `"NaN"` and `"Infinity"` stand for those values, and `{"rect": ..., "count": n}` for n copies of one rectangle. |
| `benchy/parts.json` | Each color part's volume for the two Benchy SVGs, as the customizer should build it. |

## Run the tests

```bash
cd python
python -m pytest
```

The whole run takes a few minutes. Tests marked `slow` build whole prints or
solve whole pictures; `python -m pytest -m "not slow"` skips them and takes
under a minute. The tests check, among other things, that:

- every design's pattern is identical, to 0.00001 mm, to the one the September
  2026 prototype made (see [docs/history.md](../docs/history.md)): the printed
  patterns are in `tests/data/printed-patterns.json`, and the default
  hand-drawn Benchy and the opposite-depth spiral and real-model Benchy are in
  `tests/test_reproduction.py`;
- the rebuilt Sunset Benchy project has the published listing's printer
  settings byte for byte, and the same parts, face counts, volumes and
  bounds (`tests/data/published-sunset-benchy.json`), and the other projects
  have the printer settings saved with the printed real-model Benchy;
- the committed fixtures and Benchy SVGs are exactly what the package writes.

## Modules

| Module | Holds |
|---|---|
| `solver` | The exact-separation row solver, used by the spiral, the real-model Benchy and the nozzle. |
| `intervals` | The earlier interval-propagation engine, used by the sphere and the hand-drawn Benchy. |
| `panel` | The panel layout: sizes, rows, frame and guide marks. |
| `recipes` | The five-filament construction and its nine tone levels. |
| `threemf`, `bambu` | Plain 3MF files and Bambu Studio projects. |
| `prints`, `preview` | The print files every five-filament design writes. |
| `sphere`, `spiral`, `benchy_model`, `benchy_drawn`, `nozzle`, `sunset` | The designs. |
| `mesh` | Depth maps rendered from triangle meshes, used by the real-model Benchy and the nozzle. |
| `stl` | Reading binary STL files. |
| `atlas` | The stereogram SVG writer and reader. |
| `fixtures` | The shared test fixtures. |
| `cli` | The `python -m stareo` command line. |

[docs/research/smooth-depth.md](../docs/research/smooth-depth.md) explains
how the solver came about, and [docs/history.md](../docs/history.md) lists
the experiments before it.
