# Platform check

This page is a manual check of the customizer on the real MakerWorld. It
finds out whether MakerWorld can import a stereogram SVG that a user uploads
and build the print in time, and it records the numbers CI needs.

## Purpose

The check runs MakerWorld's Parametric Model Maker on a version-2 stereogram
SVG (see [atlas-format.md](atlas-format.md)), uploaded the way a user would
upload it. It:

- finds out whether MakerWorld can import the SVG and build the five-filament
  print within its time limit;
- records MakerWorld's OpenSCAD version and render times;
- settles the open questions: the orientation of the import, millimeter
  scaling, the placeholder MakerWorld shows before any upload, and the upload
  size limit.

Its timings set the CI render-time gate (see
[Build and deploy](design.md#build-and-deploy) in the design). CI times the
customizer's render on every pull request, and the time becomes a gate only
once this check gives real MakerWorld numbers. The OpenSCAD version it reads
shows whether CI's pinned images, `openscad/openscad:dev.2026-01-19` and
`openscad/openscad:dev.2026-09-23`, are still the closest known match. The
version probe runs again at every customizer release.

The result decides whether the customizer's first publish includes upload
mode (see [Decision](#decision)).

## Background

- MakerWorld's Parametric Model Maker is reported to run a recent OpenSCAD
  development build with the Manifold backend. Public reports differ on which
  build it is, so the Version probe below reads it directly.
- Generation has a time limit, and no published figure for it was found.
  Community reports suggest about 3 to 10 seconds, and long models are
  reported to fail with "Request timeout". The same error is reported while
  the service itself has problems, so a single timeout is never treated as a
  no-go, and the Cube probe tells the two apart.
- As far as is known, creators can't ship their own `default.svg`: MakerWorld
  uses a built-in placeholder until a user uploads a file. So this check
  uploads the Benchy SVG as a user would, and step 2 records what the
  placeholder does.

## Files

The two SVGs come from the Python reference (see
[python/README.md](../python/README.md)).

| File | Holds |
|---|---|
| `customizer/platform-check/spike.scad` | A minimal customizer. It imports the SVG through the upload parameter `Stereogram_File` and builds the five-filament print. |
| `customizer/platform-check/check_parts.py` | The [local check](#the-local-check). |
| `customizer/platform-check/benchy-with-marker.svg` | The real-model Benchy stereogram with a white orientation "F" in the strip below the picture: 10,640 rectangles, about 744 KB. |
| `customizer/samples/benchy-atlas.svg` | The same stereogram without the F: the sample that users will download for upload mode, which the project site offers now. |

`spike.scad` cuts out the tiles as [atlas-format.md](atlas-format.md)
describes and builds the print from 0.24 mm layers: a 0.96 mm green
foundation, red, orange and yellow color layers, and white tints and trim. Its
`Export_Part` setting picks what to build:

| `Export_Part` | Builds |
|---|---|
| All | All five parts, as a user would print them. |
| Color 1 to Color 5 | One part. |
| Version | A probe that draws the numbers from OpenSCAD's `version()` as seven-segment digits made of cubes, with a dot between numbers, so it needs no font. The numbers have no leading zeros, so version 2025.09.22 reads 2025.9.22. |
| Cube | A plain 10 mm cube, for telling a timeout from an outage. |

The Version and Cube probes are added for this check. Neither reads the
upload, so both work even if MakerWorld's placeholder file fails to import.
The Version probe is at most 200 mm wide.

## Where to run it

In MakerWorld's Creator Portal, choose Open SCAD File. Keep the model private
or as a draft. Never publish it.

Have Bambu Studio ready to open the 3MF, and a stopwatch for the timings.

## Steps

1. In Creator Portal > Open SCAD File, open `spike.scad`.
2. Without uploading anything, generate with `Export_Part` set to All. Record
   what MakerWorld's placeholder produces, or the error.
3. Set `Export_Part` to Version and generate. Read the digits and record the
   OpenSCAD version.
4. Set `Export_Part` back to All. Upload `benchy-with-marker.svg` through the
   `Stereogram_File` control, as a user would. Note any size limit the upload
   shows. If there's no upload control, stop and record that.
5. Generate All and time it from click to preview.
6. If it fails with "Request timeout", generate Cube. If the cube fails too,
   the failure is an outage, not the model: record it and try again later.
   Then retry All twice, at different times, before trusting the result.
7. If All never finishes, generate Color 1 to Color 5 one at a time, and time
   each one.
8. Read the model size (X × Y × Z) from the preview, or from Bambu Studio
   after step 10.
9. Look at the preview from above and zoom into the strip below the picture.
   Note where the F is and how it reads (normally, mirrored or upside down),
   and where the guide marks are.
10. Download the 3MF (time it if MakerWorld builds it separately), open it in
    Bambu Studio, and compare the parts by color and, if shown, by volume.
11. Upload `benchy-atlas.svg` through the `Stereogram_File` control and
    generate again (Color 5 alone if All was too slow). Confirm that the F is
    gone and, for All, that the size is unchanged. If the F is gone,
    MakerWorld used the uploaded file.
12. Throughout, copy every warning or error text verbatim into the
    [Observations](#observations) table.
13. Ask MakerWorld support the
    [questions below](#questions-for-makerworld-support).

## What a correct result looks like

With `benchy-with-marker.svg`:

- **Size:** 199.68 × 128.64 × 1.92 mm for All. Color 1 alone is
  199.68 × 128.64 × 0.96 mm, and Color 5 alone, with the F, is
  191.94 × 123.30 × 0.96 mm.
- **Parts:** five, as in the table below. Names inside the 3MF may differ, so
  compare colors, not names.
- **Volumes**, where Bambu Studio shows them: 35,607.6 mm³ in total, split as
  in the table below.
- **The F:** seen from above, a white F about 5 × 6.5 mm sits in the strip
  below the picture, near the left edge, and reads normally.
- **Guide marks:** two white marks, each about 2 mm square, sit in the same
  strip near the middle. Zoom in to see them.

| Part | Color | Volume |
|---|---|---|
| Color 1 | green (`#3F8E43`), the base | 24,659.4 mm³ |
| Color 2 | red (`#C12E1F`) | 3,190.7 mm³ |
| Color 3 | orange (`#FF9016`) | 2,119.8 mm³ |
| Color 4 | yellow (`#F4EE2A`) | 1,113.5 mm³ |
| Color 5 | white (`#FFFFFF`) | 4,524.2 mm³ |
| Total | | 35,607.6 mm³ |

With `benchy-atlas.svg`, the F is gone and the size of All is unchanged.

Local renders with a current OpenSCAD and Manifold take about 1.5 to 2.6
seconds for All.

## The local check

Before the check on MakerWorld, run the same model locally. It needs Python
and OpenSCAD, and no Python packages. From the repository root (the check
itself works from any folder):

```bash
python customizer/platform-check/check_parts.py -v
```

It runs the OpenSCAD executable that the `OPENSCAD` environment variable
names, or else the `openscad` on the `PATH`. If it finds neither, the checks
that need OpenSCAD fail with a message saying how to set `OPENSCAD`. Every
render uses the same flags as the customizer tests: `--backend=Manifold`,
`--hardwarnings`, `--check-parameters=true` and
`--check-parameter-ranges=true`. A build without a `--backend` option, such as
an older development snapshot that offers Manifold only as an experimental
feature, fails the check.

To run it against one of CI's pinned OpenSCAD images, point `OPENSCAD` at
`customizer/tools/openscad-docker`, which runs OpenSCAD from a Docker image as
if it were installed. It needs Docker. From the repository root:

```bash
export OPENSCAD="$PWD/customizer/tools/openscad-docker"
export OPENSCAD_IMAGE=openscad/openscad:dev.2026-01-19@sha256:0af06bc2aa7a45d18b01a23cfb9dae6dddcd9542611e7be50edea6beb3b52fa7
python customizer/platform-check/check_parts.py -v
```

For the other image, set `OPENSCAD_IMAGE` to
`openscad/openscad:dev.2026-09-23@sha256:c86040049af18beb3168916441287b88cda2579932ed793a3a44ce8ed80d9352`.

The check passes each SVG in as the upload with `-D Stereogram_File=...`, so
it needs no `default.svg`. It prints each part's volume, its difference from
`fixtures/benchy/parts.json` and its render time, and checks that:

- with `benchy-with-marker.svg`, each part's volume matches the one expected
  from the file's tile areas and the recipes, and the one in `parts.json` to
  within 0.001 mm³;
- the panel lands at the origin and covers 199.68 × 128.64 mm, and Color 1 and
  Color 5 alone have the sizes given in
  [What a correct result looks like](#what-a-correct-result-looks-like);
- the F sits at the bottom left, upright and unmirrored;
- the layers stack in recipe order: green from 0 to 0.96 mm, then red, orange
  and yellow one 0.24 mm layer each, with white reaching 1.92 mm;
- All is the union of the five parts, with nothing overlapping or missing, and
  measures 199.68 × 128.64 × 1.92 mm;
- with `benchy-atlas.svg`, All has the same size, Color 5 has the volume given
  in `parts.json`, and the F is gone;
- Cube is a 10 mm cube of 1,000 mm³;
- Version reads back, digit by digit, as the build's `version()`, with every
  segment and dot in place and the expected volume. The same holds for other
  numbers, such as 7, 2021.1.0 and 2026.1.19.1234567890123, the last one
  scaled down to fit within 200 mm;
- Version and Cube render from a folder with no `default.svg`, and with no file
  passed in;
- the edge-case fixtures in `fixtures/atlas/` (`small.svg`,
  `sixteen-levels.svg` and `largest-panel.svg`) each render as All with no
  `ERROR` or `WARNING`, start at the origin, cover the panel size in their
  metadata, and have the volume their tile areas and the recipes give. They
  test the import, not MakerWorld's limits or all sixteen levels: `spike.scad`
  knows nine tone levels, so it leaves out levels 9 to 15 of
  `sixteen-levels.svg`, and `largest-panel.svg` is 290 mm square, larger than
  the 240 × 235 mm the customizer keeps to.

The pinned images report an SVG file they can't open as an error, then finish
the render without it, even with `--hardwarnings`. So the check fails any
render whose output has an `ERROR` or `WARNING` line. A control render in the
probes' folder shows that importing the missing upload fails there, which
proves that neither probe reads the upload.

The check also compares `parts.json` with the two SVGs' tile areas, which
needs no OpenSCAD.

## Questions for MakerWorld support

Ask these during the same check, and record the answers under
[Support answers](#support-answers).

- May a listing, the customizer's or the
  [Sunset Benchy's](https://makerworld.com/en/models/3348336), or the comment
  at the top of the customizer file, link to the web app
  (<https://mementoria.github.io/stareo/>) and to this repository? Without
  a link, users can't find the app. If links aren't allowed, the web app links
  to MakerWorld instead, and the customizer's listing tells users what to
  search for.
- How does a creator replace a published `.scad`? Replace File is documented
  for print profiles; it isn't clear whether it works for a `.scad`.
- Is there an upload size limit?

## Results

Fill these in during the check.

### Checks

| Check | Expected | Result |
|---|---|---|
| Upload control for `Stereogram_File` appears | Yes | |
| `benchy-with-marker.svg` accepted as a user upload | Yes, no size limit hit | |
| All generates without errors, or each single part tried does | Yes | |
| Model size (X × Y × Z) | 199.68 × 128.64 × 1.92 mm for All; Color 1 alone 199.68 × 128.64 × 0.96 mm; Color 5 alone 191.94 × 123.30 × 0.96 mm | |
| F position and reading | Strip below the picture, near the left edge; reads normally | |
| Guide marks | Two, about 2 mm square, near the middle of the same strip | |
| 3MF parts | Five: green, red, orange, yellow, white | |
| 3MF volumes, if shown | As in the table above | |
| `benchy-atlas.svg` accepted as a user upload | Yes, no size limit hit | |
| Uploaded file used | No F; size of All unchanged | |

### Observations

| Observation | Result |
|---|---|
| OpenSCAD version (Version probe) | |
| Placeholder behavior with no upload | |
| Time for All | |
| Time for each single part tried | |
| Retries and outages, with Cube results, dates and times | |
| Upload size limit | |
| Time to build the 3MF download | |
| Warnings and errors, verbatim | |

### Support answers

| Question | Answer |
|---|---|
| May a listing, or the customizer file's top comment, link to the web app and to this repository? | |
| How does a creator replace a published `.scad`? | |
| Is there an upload size limit? | |

### Decision

After the check, record the decision here, using this rule:

- **Go** if every check passed, or if the only failures can be corrected in the
  customizer with a fixed scale, mirror or translate. Record any such
  correction in [atlas-format.md](atlas-format.md#platform-corrections). The
  customizer's first publish then includes upload mode.
- **No-go** if the upload control is missing, the import fails, or even single
  parts don't finish after retries. The customizer is then published without
  upload mode, and the handoff in the [design](design.md) goes back for
  review.
- **Anything else**, such as All timing out while single parts render, is the
  maintainer's call, made from the per-part results. The options include
  merging adjacent runs to cut the rectangle count, importing each SVG group
  by id if MakerWorld's OpenSCAD supports it, and using fewer tone levels.

A single timeout is never a no-go.

| Decision | Reason |
|---|---|
| | |
