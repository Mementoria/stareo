# Nozzle with a curl of filament

A 3D printer nozzle with filament going in at the top and curling out of the
tip, hidden in a five-filament panel.

## Status

Not printed yet. Decoding the pattern by matching its left and right copies,
the way a viewer's eyes do, recovers the nozzle and the curl as clearly as it
recovers the [real-model Benchy](benchy-model.md), which printed well. The
thread's ridges blur together in that decoding, so they may not be visible in
the print.

## What's hidden

**The nozzle is real.** It is E3D's V6 nozzle for 1.75 mm filament with a 0.4 mm
orifice, built from the dimensions in E3D's drawing "E3D-v6 Nozzle Series",
edition 8 (24 June 2016): a 12.5 mm long nozzle with an M6 x 1 thread, a 5 mm
neck, a hexagon 7 mm across its flats and a 1 mm tip flat. Two things the
drawing shows but doesn't label were measured on its vector lines: the 0.2 mm
chamfers and the width of the cone. The thread has the full ISO profile and is
right-handed. The marker dots on the hexagon, 0.1 mm deep, are left out.

**The curl is designed, not measured.** A real strand from a 0.4 mm nozzle would
be about 2 mm wide at this scale, too narrow for the stereogram to show. The
curl leaves the tip 1 mm wide and swells to 1.75 mm, the thickness of the
filament going in.

The depth map is made like this:

- **Orthographic front view**, one flat of the hexagon facing the viewer, drawn
  5.1 times larger than life. The nozzle and curl span about 67 x 106 mm.
- **Depth.** The hexagon's back face is level with the background and its front
  face is at 0.8, in eye-depth units, the same range as the real-model Benchy.
- **Steep surfaces become steps**, solved like the real-model Benchy's.

The construction, panel size, filaments and viewing are the same as for the
[real-model Benchy](benchy-model.md).

## Files

`python -m stareo build nozzle` writes the print files (see
[python/README.md](../../python/README.md)). They aren't stored in the
repository.

## Credit

Dimensions from E3D's drawing, which E3D released under the GNU GPL, version 3
or later ([archived copy](https://devel.lulzbot.com/TAZ/research_projects/dolores/Rev3/Prints/V6-NOZZLE-ALL.pdf)).
The drawing itself isn't included here. Stareo isn't affiliated with E3D.
