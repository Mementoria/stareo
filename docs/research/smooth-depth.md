# Smooth depth: research notes

These notes record why Stareo places pattern edges at exact positions instead
of whole-cell steps, and how the row solver behind the printed results came
about.

## Outcome

- **Continuous edge placement prints and reads as smooth.** Separations no
  longer snap to whole cells, so smooth surfaces show no terraces.
- **The occlusion-aware row solver was built and printed.** It is the Python
  reference's `solver` module (`stareo.solver`). It produced the
  [smooth spiral](../prints/spiral.md), printed on 28 September 2026, and the
  [real-model Benchy](../prints/benchy-model.md), printed on 29 September
  2026.
- **The practical limit is steep smooth slopes, not hard edges.** The solver
  handles hard edges as occlusion. A steep smooth ramp squeezes one eye's
  copy of the texture below the printable width, and the solver stops with
  an error rather than print slivers. On the real-model Benchy, surfaces
  turned more than about 75° from facing the viewer become steps instead.
- **Step 5 of the sequence below became the [Stareo design](../design.md).**

## The record

The rest of this page is the record as written on 28 September 2026, with the
status updated after the prints of 28 and 29 September. It draws on three
AI-generated literature reviews dated 27 September, called review A, review B
and review C here. They worked from a design brief without seeing the code,
and they aren't published. Every claim about the code below was checked
against the September prototype, the unpublished prototype that came before
this repository. Superseded experiments are summarized in
[history](../history.md).

## Status (28 September)

- **Continuous edge placement is proven.** The sphere printed with continuous
  edge placement ([print notes](../prints/sphere.md)) looked smooth. The
  terraces come from the whole-cell stereo pairing in the OpenSCAD solver
  path, not from the printer or the viewer.
- **Option 1 below is not being pursued.**
- **Option 2's question is answered.** The sphere already showed that
  fractional edges print and read as smooth. The September prototype's
  continuous texture engine, which built the sphere, has one limit: both eye
  mappings must stay monotonic. That is why the mystery prints and the
  hand-drawn Benchy use blurred depth maps, and why the hand-drawn Benchy's
  generator also scales its depth to 0.45 and asserts a depth gradient
  below 2. The limit rules out hard depth edges and full depth, which
  includes the spiral.
- **Chosen direction: option 3, built as a general solver.** See
  [Revised direction](#revised-direction).
- **The sliver spike is done** (steps 1 and 2 of the sequence). A repair was
  chosen that removes nearly all runs below 0.6 mm and keeps every stereo
  pair. See [Spike results](#spike-results-28-september).
- **The occlusion-aware solver is built and printed.** The row solver, now
  `stareo.solver`, produced the smooth spiral print, and its stereogram effect
  works well. See step 4 of the sequence.
- **Crisp Benchy generated** (see [history](../history.md)). It uses the
  original hand-drawn Benchy without the 1.4 mm blur, at full strength rather
  than 0.45.
- **The solver's practical limit is steep smooth slopes, not hard edges.**
  Restoring the blur at full depth makes a row unprintable. On the steep
  flank, one eye's copy of the texture is squeezed below 1 mm on every retry,
  so the solver stops with an error instead of printing slivers. Hard edges
  are handled as occlusion. Prefer crisp edges or gentle ramps in depth maps.
- **Flat tones read as stacked cutouts once the blur is gone.** The first
  crisp Benchy print showed its rail as a raised strip over a sunken, flat
  hull. The old blur had hidden that. The fix was to sculpt the hull by
  height above the keel, which is the same in every column. A first attempt
  that scaled the curve to each column's own keel-to-rail height ramped
  steeply sideways at the stem, and the solver refused it. Shape surfaces
  along the vertical and keep sideways slopes gentle; the Benchy tests now
  check both.
- **Use real geometry for depth maps.** The hand-drawn Benchy was a dozen
  flat shapes with guessed depths, which the old blur had disguised. The
  Python reference's real-model Benchy renderer now renders an orthographic
  side view of the CC0 [3DBenchy](https://www.3dbenchy.com/) mesh by Creative
  Tools, row by row at the solver's sample positions. A ray-casting test
  checks the render. Mapping the boat's true depth linearly onto 0–0.8 keeps
  surfaces up to about 75° from facing the viewer under the slope limit.
  Steeper ones become steps. Printed on 29 September 2026; it reads clearly
  ([print notes](../prints/benchy-model.md)).

## Bottom line

Stop encoding depth as whole-cell pair offsets. Keep the printed features big
(≥0.6–0.8 mm), but put their edges at fractional x positions. All three
reviews land there, and the smooth sphere's generator already does it: it
places each edge's stereo partner at the exact separation, with no rounding.
The 0.8 mm spiral shows terraces because the MakerWorld and OpenSCAD path
went back to whole-cell pairs.

## What all three reviews agree on

- **The terraces are expected.** One 0.8 mm step is about 412 arcseconds
  (412″) of disparity at 40 cm, roughly 15–20× a typical stereo threshold. A
  0.6 mm grid (309″) or 0.4 mm grid (206″) still terraces, so a finer
  whole-cell grid can't solve it.
- **Fix the flat-area rule first.** It wrongly treats the vertical legs as
  flat.
- **Separate feature size from edge placement.** The printer can place an
  edge far more precisely than it can print a narrow feature.
- **Apply printability rules before the pattern is copied across the image.**
  Never change only one member of a stereo pair.
- **Build the spiral from exact geometry**, with truly horizontal and
  vertical legs, and don't blur the depth edge between strip and background.
- **Don't blend colors to fake in-between positions.** With five filaments,
  the two copies of a pair get rounded to different colors.
- **Brightness differences drive the matching; hue alone doesn't.**
- **Print test coupons before the full design.**

## Where the reviews disagree

| Topic | Split | Call |
|---|---|---|
| 4-cell dither blocks | Reviews A and C predict grain; review B says it's untested | Untested, but squeezed from both sides (see below) |
| Edge precision | Review C claims 0.0125 mm ("fully analog") | That's motor step size, not printed-edge accuracy. Plan for 0.1 mm, hope for 0.05 mm |
| Fallback | Finer, single-cell dithering | The still-life audit argues against it |
| 0.4 mm grid | Review B: maybe, with a 0.2 mm nozzle | Skip: still 206″ per step |
| Validation | Review A: 10–12 screened observers and a chin rest | More than this project needs. Review B's coupon and paper print, plus review A's step ruler |

How far each is trusted here: review A is the most quantitative. Review B is
the most careful about what's actually known and has the best test design.
Review C reaches the same conclusions but overstates some figures; for
example, it equates motor step size with printed edge accuracy, so its
direction is followed but its figures aren't relied on.

## What the code shows that the reviews missed

1. **The flat-area bug is bigger than described.** Re-running the September
   prototype's fractional-disparity encoder on the spiral's depth PNG rounds
   3,744 of 8,559 strip cells (44%) to the nearest whole cell, with no
   dithering at all. The encoder's 8-cell flat-run lock fires on:
   - the vertical legs, as all three reviews said;
   - the outer horizontal legs, which none of them caught. The 8-bit depth
     PNG changes gray level only about every 8 mm of path there, so
     identical values run 10 cells long. The outer top leg stays at 32 cells
     for 60+ cells, then jumps to 33.
2. **Dithering is squeezed from both sides.** Perceptually, coarse blocks
   risk grain. Structurally, finer dithering on the whole-cell solver chains
   more cells into shared-color groups. An audit of the still-life test scene
   found 875 cells in groups of 12+ with single-cell diffusion, versus 146
   with 4-cell blocks.
3. **The continuous engine's only gap is occlusion.** The spiral's strip
   edges jump by up to 6.4 mm of separation. Softening them won't work: the
   transition would need at least 3.2 mm per side (about 6.4 mm to fuse
   comfortably), and the strip is only 8.4 mm wide.
4. **The SVG atlas can already hold fractional positions.** The September
   prototype's tone-atlas generator writes rectangles with five decimal
   places, so continuous output could flow through the OpenSCAD, 3MF and
   printer chain. This is untested, and the cell-by-cell validator would need
   replacing.
5. **Review B's "linear separation ≠ linear depth" warning doesn't apply.**
   The separation formula of Thimbleby, Inglis & Witten with a depth-of-field
   ratio of 1/3, as the September prototype's OpenSCAD solver used it,
   `s = E(1−z/3)/(2−z/3)`, gives a geometric depth of `V(1 − z/3)`, which is
   linear in z at any viewing distance V.

## Options as originally ranked

1. **Quick fixes to the whole-cell path** (declined 28 September).
   - Lock only the background, by its known gray value. A neighborhood test
     would start dithering the background near the strip, because gray 128
     decodes to 39.97 cells, not 40.
   - Make the spiral legs truly horizontal and vertical.
   - Drop the 0.8 mm depth feather at the strip edge.
2. **Validate continuous placement cheaply** (answered by the sphere):
   - a step "ruler": bands shifted by 0.05, 0.1, 0.2 and 0.4 mm (≈26, 52, 103
     and 206″ at 40 cm);
   - a vertical ramp and a gentle horizontal ramp;
   - a 4-cell-dither band for comparison;
   - a 1200 dpi scan checking that pair-spacing errors stay under ⅓ of each
     step;
   - a 1:1 paper print as an encoding-only control.
3. **Occlusion-aware continuous solver** (the recommended direction):
   - run the standard single-image stereogram algorithm (Thimbleby, Inglis &
     Witten,
     [Displaying 3D Images: Algorithms for Single-Image Random-Dot Stereograms](https://harold.thimbleby.net/sirds/ieee3d.pdf),
     IEEE Computer 27(10), 1994; the link is the authors' preprint), with
     hidden-surface removal, on a fine sub-grid of 0.05 mm or less;
   - generate the texture so features stay at least 0.8 mm long;
   - compute depth from the design's geometry instead of an 8-bit PNG;
   - remove thin slivers where patterns meet by recoloring whole linked
     groups.
4. **0.64 mm whole-cell grid plus dithering:** only if fractional edges fail
   to print.
5. **Parked:** color blending, the 0.4 mm grid and custom G-code.

## Revised direction

- **Why option 3 is general.** It is the algorithm the OpenSCAD solver
  already runs: the ray-test visibility and union-find joins of the September
  prototype's whole-cell SCAD solver, which the customizer's text mode still
  uses, mirrored in Python by the September prototype's stereo-pair audit. It
  just runs on a fine grid with real-valued separations.
  - Smooth regions behave like the printed sphere.
  - Flat regions get a constant fractional separation, so no flat-area rule
    is needed.
  - Hard edges, full depth, the spiral and still-life silhouettes all become
    possible, and blurring or scaling the depth is no longer required.
- **The main risk: slivers at depth edges.** On a whole-cell grid every
  feature is at least one cell wide for free. On a fine grid, each depth edge
  splices the texture at an arbitrary point, and that splice is copied into
  every repeat along the row. Steep slopes also compress features, which the
  continuous texture engine already handles by re-seeding. Because the seams
  replicate, each repair has knock-on effects, so measure the problem with a
  spike before choosing a repair. The worst case is untidy printing near
  edges, not terraces.
- **Integration.** The solver should return the same
  `[(start_mm, end_mm, recipe), ...]` rows as the continuous texture engine.
  The September prototype's five-filament 3MF pipeline, which built the
  Benchy and mystery projects, can then print it unchanged. Writing the same
  rows into the SVG atlas for MakerWorld is optional and can come later.
- **Scope.** Keep the solver in Python. On-platform MakerWorld text and
  symbols use two-level depth and don't terrace, so the whole-cell SCAD
  solver stays for them. Once this lands, the dither modes in the
  fractional-disparity encoder are no longer needed for depth images.
- **Sequence:**
  1. Spike: run the stereogram algorithm on a fine grid with naive coloring
     on the spiral, and count seams and slivers per row. Done; see
     [Spike results](#spike-results-28-september).
  2. Choose the sliver repair. Done: gap filling + group merge + row retry.
  3. Build a drop-in row solver with tests. Done: the row solver, now
     `stareo.solver`, and its tests, which include an exact match with a
     simple whole-cell pair finder (now `python/tests/reference_pairs.py`).
     At the print settings (1.0 mm minimum, 1.6–2.8 mm seed runs), plain
     run-length coloring + group merge + row retry did as well as gap filling,
     so gap filling was dropped, and the 14 mm blob risk with it. A stubborn
     spiral row needed 44 retries, so the solver allows 100 and raises if a
     row still has a thin run.
  4. Print the spiral through the existing pipeline. Done. Generated and
     sliced: the [smooth spiral](../prints/spiral.md) has 514 distinct
     separations instead of 15, with a 1.0 mm minimum region width. Printed
     on 28 September 2026; the stereogram effect works well.
  5. Optionally, add atlas and MakerWorld integration. This step became the
     [Stareo design](../design.md), with the version 2
     [atlas format](../atlas-format.md).

## Spike results (28 September)

The spike script isn't published. It ported the September prototype's
stereo-pair audit to a fine grid with exact separations. At the
0.8 mm grid the port reproduces the audit's pairs exactly (20,593 pairs on the
spiral). Two scenes were run at 0.05 mm with three random seeds
each:
- the rectangular spiral with hard strip edges;
- the rounded still life, which has overlapping objects and thin stems.

Every run kept every intended stereo pair; the script asserts this row by
row.

| Coloring | Spiral: runs < 0.8 mm | Still life: runs < 0.8 mm | Runs < 0.6 mm (both scenes) | Mean / longest run |
|---|---|---|---|---|
| Simple run-length coloring | 12–13% (~19 per row) | 14–15% (~23 per row) | 1,550–2,240 per image | 1.24 mm / 3.2 mm |
| Gap filling + group merge + row retry | 0.24–0.40% | 0.73–0.83% | 0 in five runs, 2 in one | ~1.37 mm / 4.5 mm |

- **The slivers come from one-eye-only gaps.** At each depth edge, the pixels
  seen by only one eye form a free gap that needs fresh texture. Simple
  coloring cuts a run wherever such a gap ends, and the cut is copied into
  every repeat along the row. The result is vertical streaks of thin runs.
- **The chosen repair has three parts:**
  - *Gap filling:* when the left neighbor of a free gap is already known,
    fill the gap so both neighboring runs reach the minimum width. Otherwise
    keep the normal run-length logic.
  - *Group merge:* recolor a remaining thin run's whole linked group to match
    a neighbor. This is pair-safe, and a change is kept only if it reduces
    the thin runs.
  - *Row retry:* re-color any row that still holds a run below 0.6 mm, up to
    eight times, and keep the best attempt.
- **Leftover runs are 0.6–0.8 mm wide.** The printed sphere already used
  0.6 mm minimum regions successfully.
- **The texture stays close to the sphere's density.** The mean run grows
  from 1.24 to about 1.37 mm (the sphere's was about 1.4 mm). The longest run
  is about 4.5 mm, and 15–40 runs per image exceed 3 mm.
- **A pitfall to avoid:** filling every free gap with both sides in view
  spread single colors across 14 mm of the still life. That happened near
  the image edge, where a few pixels copy their immediate neighbor and chop a
  free stretch into short pieces. The hybrid applies gap filling only where
  the left neighbor is truly known.
- **Grid size:** a 0.05 mm grid is enough; 0.025 mm changes nothing material.
- **Speed:** each full image takes a few seconds in plain NumPy.
- **Not yet checked:**
  - false matches and repeated "ghost" copies on the fine grid (the existing
    audit works on whole cells);
  - whether the target minimum width should be 0.6 or 0.8 mm;
  - handling of runs clipped at the image borders.

## Smaller notes

- The "print plane" (z = 0) is a virtual plane about one viewing distance
  behind the sheet. With wall-eyed viewing nothing appears in front of the
  plastic, so "reference plane" is the accurate term.
- The nominal red (#C12E1F) and green (#3F8E43) are only about 10 L* apart. A
  grayscale photo of a coupon is cheap insurance.
