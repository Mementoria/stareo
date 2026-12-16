# Customizer

`hidden-message.scad` is Stareo's customizer for MakerWorld's Parametric Model
Maker: one self-contained OpenSCAD file that builds a printable multicolor
autostereogram panel. Its first setting, `Hidden_Picture`, picks one of two
modes:

- **Text and symbols** (text mode, the default): users type one or two lines of
  text and can add a symbol, which the panel hides. The file draws its own
  letters and symbols, so it needs no fonts or libraries.
- **Uploaded stereogram** (upload mode): the panel comes from a stereogram SVG
  in the [atlas format](../docs/atlas-format.md), which the web app will make.
  Settings marked "text mode only" do nothing here.

In both, users choose 2 to 9 filament colors, a palette and optional shading,
which layers the last color over the others for extra tones. The `Output`
setting also builds a calibration coupon and, in text mode, a depth proof that
shows the hidden shapes. [Customizer](../docs/design.md#customizer) in the
design describes both modes.

## Files

| File | What it's for |
|---|---|
| `hidden-message.scad` | The customizer, the one file uploaded to MakerWorld. |
| `hidden-message.json` | Its nine presets. OpenSCAD's Customizer lists them because the file sits next to the `.scad` with the same name. |
| `samples/benchy-atlas.svg` | The real-model Benchy stereogram SVG, the sample to try upload mode with. The Python reference writes it. |
| `platform-check/` | `spike.scad`, a minimal upload-mode customizer for the platform check; `check_parts.py`, its local check; and `benchy-with-marker.svg`, the Benchy SVG with an orientation marker. |
| `tests/` | The customizer's tests. `scad.py` runs OpenSCAD for them, and `data/parameters.json` is the [parameter snapshot](#published-parameters-are-permanent), which `update_parameters.py` regenerates. |
| `tools/lint.py` | The [lint](#lint) for MakerWorld's limits. |
| `tools/render_times.py` | Times full renders (see [Render times](#render-times)). |
| `tools/openscad-docker` | Runs OpenSCAD from a Docker image as if it were installed. |

## Try it in OpenSCAD

Open `hidden-message.scad` in OpenSCAD and show the Customizer panel
(Window > Customizer). The presets appear in its list. MakerWorld is reported
to run a recent OpenSCAD development build with the Manifold backend, so a
development snapshot is likely to come closest to what users get.

To render from the command line, from the repository root:

```bash
openscad --backend=Manifold -o hello.3mf customizer/hidden-message.scad
openscad --backend=Manifold -o heart.3mf -p customizer/hidden-message.json \
  -P 'Heart: two colors with shading' customizer/hidden-message.scad
```

The first builds the defaults, the second a preset. The 3MF keeps each
`color()` as its own color, one per filament. Set single parameters with
`-D`, for example `-D 'Message="HI"'`.

To build an uploaded stereogram, switch the mode and give the file's full path,
since OpenSCAD looks for it next to the `.scad`. The Benchy sample has nine tone
levels, which five colors with shading and the default tints show as nine tones:

```bash
openscad --backend=Manifold -o benchy.3mf -D 'Hidden_Picture="Uploaded stereogram"' \
  -D "Stereogram_File=\"$PWD/customizer/samples/benchy-atlas.svg\"" \
  -D Color_Count=5 -D 'Palette="Sunset"' customizer/hidden-message.scad
```

With no file, or with a picture that isn't a stereogram or one that was resized,
upload mode builds a small sign that says "UPLOAD A STAREO SVG". `customizer/` has no `default.svg`,
so with no file OpenSCAD also logs an error that it can't open it.

To use one of CI's OpenSCAD images
instead, set it up as below and run `"$OPENSCAD"` in place of `openscad`, from
a folder outside the repository and with the paths changed to match: the
wrapper can't write into the repository.

## Run the tests

From the repository root, install the Python reference with its test extras
(see [python/README.md](../python/README.md#install)), then run the tests:

```bash
python -m pip install -e 'python[test]'
python -m pytest -q customizer/tests
```

The tests also need an OpenSCAD development build whose command line has a
`--backend` option. They run the executable that the `OPENSCAD` environment
variable names, or else `openscad` on the `PATH`. If there is neither, each
test that needs OpenSCAD fails with a message saying how to set `OPENSCAD`,
and the other tests still run.

To run OpenSCAD from one of the Docker images CI pins, point `OPENSCAD` at the
wrapper and `OPENSCAD_IMAGE` at the image. It needs Docker. From the
repository root:

```bash
export OPENSCAD="$PWD/customizer/tools/openscad-docker"
export OPENSCAD_IMAGE=openscad/openscad:dev.2026-01-19@sha256:0af06bc2aa7a45d18b01a23cfb9dae6dddcd9542611e7be50edea6beb3b52fa7
docker pull "$OPENSCAD_IMAGE"
python -m pytest -q customizer/tests
```

The other pinned image is
`openscad/openscad:dev.2026-09-23@sha256:c86040049af18beb3168916441287b88cda2579932ed793a3a44ce8ed80d9352`.
The wrapper gives the container no network, no added privileges, a read-only
root file system and a private `/tmp`. It shows the container the repository
read-only and the current folder read-write, both at their own paths, so
OpenSCAD can write only to the current folder. Since that folder is writable,
the wrapper refuses to run from the repository or a folder inside it, from a
folder that holds the repository, and from `/`, the home folder, `/tmp` or the
folder that `TMPDIR` names. The tests and tools run it from temporary folders
of their own, so `TMPDIR` must point outside the repository.

Every render and echo export in the tests uses the same hard flags as CI,
`--backend=Manifold --hardwarnings --check-parameters=true
--check-parameter-ranges=true`, and never the lazy-union feature. Any `ERROR`
or `WARNING` line in OpenSCAD's output also fails it, except the line about the
missing `default.svg` when a test renders upload mode with no file. A full run
starts about 290 OpenSCAD jobs in parallel and takes about three minutes on four
cores.

The tests check:

- the stereo construction: both copies of every pair that both eyes can see
  share a tone, following Thimbleby, Inglis & Witten (1994), and the pairs
  the customizer links, which it echoes row by row, are exactly the pairs the
  Python reference's solver finds;
- text, symbols, palettes, color counts and layouts, and the error message for
  each bad input;
- closed meshes, the layer schedule, every material part, the depth proof and
  the largest layout;
- every preset: it renders, stays closed and within 240 × 235 mm, sets only
  real parameters, to values in range, and has the colors and tones its name
  gives; and every preset name the docs use exists;
- the color 3MF that OpenSCAD writes: exactly the palette's colors, each on its
  own layers;
- upload mode, with the two Benchy SVGs and the edge cases in
  `fixtures/atlas/` passed in as the upload: which recipe each tone level gets,
  that nine levels use every filament, every part's volume, closed meshes, the
  footprint, the orientation marker and the color 3MF; that it ignores the text
  mode settings; and the sign it builds with no upload or with a wrong file.
  Text mode must never read the upload;
- the [parameter snapshot](#published-parameters-are-permanent), and that
  the customizer still accepts every published option value and both ends of
  every published range;
- the lint and the test helpers, which need no OpenSCAD.

## Platform check

`spike.scad` and its local check belong to the
[platform check](../docs/platform-check.md). Run the local check with the same
`OPENSCAD` setup. From the repository root (the check itself works from any
folder):

```bash
python customizer/platform-check/check_parts.py -v
```

It needs no Python packages. It passes the two Benchy SVGs in as the upload
with `-D Stereogram_File=...`, and checks each part's volume, the footprint,
the layer order, the orientation marker and the two probes. It also renders
the edge-case SVGs in `fixtures/atlas/` the same way, and checks that each
one imports cleanly with the expected footprint and volume.
[The local check](../docs/platform-check.md#the-local-check) lists every check.

## Lint

```bash
python customizer/tools/lint.py [FILE.scad ...]
```

With no files, it checks `customizer/*.scad` and
`customizer/platform-check/*.scad`. It needs only Python, and it reads
OpenSCAD's tokens, so comments and strings never trigger it. It prints each
finding as `file:line: message` and exits with status 1 if there is any. The
rules come from MakerWorld's limits as the design records them (see
[Customizer](../docs/design.md#customizer) in the design):

- `include` and `use` name only libraries on the lint's list of allowed
  libraries. The list is empty, so any `include` or `use` fails and the
  customizer stays in one file.
- An upload's file name, in `import()`, `surface()` or a top-level default that
  looks like a file name, is exactly `default.svg`, `default.png` or
  `default.stl`.
- A parameter outside `[Hidden]` whose default is a color is tagged
  `// color`, and only those are.
- `text()` uses only fonts on the lint's font list. The list is empty, since
  the customizer draws its own glyphs, so any `text()` fails.

## Render times

```bash
python customizer/tools/render_times.py [--runs N]
```

It renders `hidden-message.scad` with its defaults, the same file in upload
mode with `benchy-atlas.svg` and five colors, and `spike.scad` with Export Part
set to All and `benchy-with-marker.svg` as the upload, N times each (3 by
default), with the hard flags. It prints a Markdown table of the
median, fastest and slowest wall times, and of the "Total rendering time" that
OpenSCAD reports, which covers building the geometry only. In CI, the table
goes to the job summary. The times are informational for now: the script
exits with status 0 unless a render fails. Once the platform check gives real
MakerWorld numbers, render time becomes a gate (see
[Build and deploy](../docs/design.md#build-and-deploy)).

## CI

The customizer job in [ci.yml](../.github/workflows/ci.yml) runs on every push
to `main` and every pull request, once in each pinned image: "Customizer,
OpenSCAD 2026.01.19" and "Customizer, OpenSCAD 2026.09.23". These are the two
official OpenSCAD development images closest to MakerWorld's build, 2026.7.16
when the platform check last read it, one older and one newer, pinned by
digest. They are the closest known match, not a copy. Each run installs the
Python reference, then runs the lint, the tests, the platform check's local
check and the render times, as above.

Dependabot doesn't update the image digests. Change them by hand when the
platform check's version probe shows that MakerWorld's OpenSCAD has moved: in
`ci.yml`, and in the examples in this README and in
[docs/platform-check.md](../docs/platform-check.md#the-local-check).

### Weekly early warning

[early-warning.yml](../.github/workflows/early-warning.yml) runs every Monday,
and on manual dispatch. It runs the lint, the tests and the platform check's
local check on the newest, unpinned `openscad/openscad:dev` image, and records
that image's digest and version in the job summary. When they fail, it opens
an issue, or comments on the one already open, so an OpenSCAD change that
would break the customizer on MakerWorld shows up before users notice.

GitHub turns off scheduled workflows in a public repository after 60 days
without activity. After a quiet period, turn it back on under
Actions > Early warning.

## Published parameters are permanent

No MakerWorld documentation was found on what happens to users' saved
settings when parameters change. So a parameter never takes away a value it
accepted: never rename or remove one, change its type or vector length, drop
one of its option values, narrow its range or its text limit, or change a
slider's step so that its old values fall off the grid. A free text or number
parameter never gains options, a range or a text limit. Adding parameters,
options or wider ranges is fine. The rule applies already, although the
customizer isn't on MakerWorld yet.

`tests/data/parameters.json` records every parameter's name, type, group,
option values, range and step, and any text limit or vector length, but not
its caption or default. The tests fail when a change to these breaks the rule,
and when an allowed change isn't in the snapshot yet. They also evaluate the
customizer, without its geometry, at every published option value and both
ends of every published range, so a top-level `assert` that refuses one of
those fails too. An `assert` inside a module, or one that refuses a value
inside a range or a combination of values, gets past them, so check new
asserts against the rule.
To record an allowed change, regenerate the snapshot with the same `OPENSCAD`
setup as the tests, and commit it with the change:

```bash
python customizer/tests/update_parameters.py
```

It refuses to write a snapshot that breaks the rule.
