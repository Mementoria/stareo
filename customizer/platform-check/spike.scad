// SPDX-FileCopyrightText: 2026 Marc Chametzky
// SPDX-License-Identifier: MIT
//
// Stareo's minimal upload-mode customizer for the MakerWorld platform check
// (see docs/platform-check.md). It imports a version-2 stereogram SVG through
// the upload parameter Stereogram_File and builds the five-filament print: a
// green foundation, red, orange and yellow color layers, and white tints and
// trim. Atlas tile k sits at x = 300k and is cut out with a 290 mm window
// (see docs/atlas-format.md).
//
// Export_Part also offers two probes that never read the upload, so they work
// even if MakerWorld's placeholder file fails to import. Version draws the
// numbers of OpenSCAD's version() as seven-segment digits made of cubes, so it
// needs no font. Cube is a plain 10 mm cube, for telling a timeout from an
// outage.

/* [Upload] */
// Stereogram SVG from the Stareo web app or the Python reference.
Stereogram_File = "default.svg";

/* [Output] */
// All builds the print and Color 1 to Color 5 one part each. Version and Cube are probes for the platform check.
Export_Part = "All"; // [All,Color 1,Color 2,Color 3,Color 4,Color 5,Version,Cube]

/* [Hidden] */
PITCH = 300;
WINDOW = 290;
LAYER = 0.24;
// Tone levels 0-8: [colored layers after the foundation, white layers].
RECIPES = [[0,0], [0,1], [1,0], [1,1], [2,0], [2,1], [3,0], [3,1], [0,4]];
// Green foundation, red, orange, yellow, white.
COLORS = ["#3F8E43", "#C12E1F", "#FF9016", "#F4EE2A", "#FFFFFF"];

// The probes' colors.
VERSION_COLOR = "#2F5FA7";
CUBE_COLOR = "#808080";
// The Version probe is drawn in units: a digit is 6 units wide and 10 tall, a
// dot 1 unit square, and glyphs are 1.5 units apart. A unit is 2 mm, or less
// when that keeps the probe within 200 mm. The probe is 2 mm thick.
VERSION_UNIT = 2;
VERSION_WIDTH = 200;
VERSION_THICKNESS = 2;
DIGIT_WIDTH = 6;
DOT_SIZE = 1;
GLYPH_SPACE = 1.5;
// Segments a to g (top, top right, bottom right, bottom, bottom left, top left,
// middle) as [x, y, width, height] in units. They don't touch, so each one is
// a separate cube.
SEGMENTS = [[1.25, 9, 3.5, 1], [5, 5.25, 1, 4.75], [5, 0, 1, 4.75], [1.25, 0, 3.5, 1],
            [0, 0, 1, 4.75], [0, 5.25, 1, 4.75], [1.25, 4.5, 3.5, 1]];
// The segments lit for each digit, 0 to 9.
DIGIT_SEGMENTS = [[0, 1, 2, 3, 4, 5], [1, 2], [0, 1, 3, 4, 6], [0, 1, 2, 3, 6], [1, 2, 5, 6],
                  [0, 2, 3, 5, 6], [0, 2, 3, 4, 5, 6], [0, 1, 2], [0, 1, 2, 3, 4, 5, 6],
                  [0, 1, 2, 3, 5, 6]];

module tile(k) {
  intersection() {
    translate([-PITCH * k, 0]) import(file = Stereogram_File);
    square([WINDOW, WINDOW]);
  }
}

// Extrude the 2D children upward from layer `layer`, `layers` layers thick.
module slab(layer, layers) {
  translate([0, 0, layer * LAYER]) linear_extrude(layers * LAYER) children();
}

module material(m) {
  if (m == 0) slab(0, 4) tile(0);
  // Levels sharing a color layer are joined in 2D and extruded once.
  if (m >= 1 && m <= 3)
    slab(3 + m, 1) for (level = [0 : len(RECIPES) - 1]) if (RECIPES[level][0] >= m) tile(2 + level);
  if (m == 4) {
    for (level = [0 : len(RECIPES) - 1])
      if (RECIPES[level][1] > 0) slab(4 + RECIPES[level][0], RECIPES[level][1]) tile(2 + level);
    slab(4, 4) tile(1);
  }
}

// The decimal digits of a whole number n >= 0, most significant first.
function digits(n) = n < 10 ? [n] : concat(digits(floor(n / 10)), [n % 10]);
// The glyphs for a version vector: 0 to 9 for a digit, -1 for the dot
// between two numbers.
function glyphs(v) =
  [for (i = [0 : len(v) - 1]) for (g = concat(i > 0 ? [-1] : [], digits(floor(abs(v[i]))))) g];
// The x position of glyph i, in units.
function advance(g, i) =
  i == 0 ? 0 : advance(g, i - 1) + (g[i - 1] < 0 ? DOT_SIZE : DIGIT_WIDTH) + GLYPH_SPACE;

// Draw the numbers of a version vector, readable from above. A number's sign
// and fraction are left out.
module version_probe(v = version()) {
  g = glyphs(v);
  unit = min(VERSION_UNIT, VERSION_WIDTH / (advance(g, len(g)) - GLYPH_SPACE));
  for (i = [0 : len(g) - 1])
    translate([advance(g, i) * unit, 0]) {
      if (g[i] < 0) cube([DOT_SIZE * unit, DOT_SIZE * unit, VERSION_THICKNESS]);
      else for (s = DIGIT_SEGMENTS[g[i]])
        translate([SEGMENTS[s][0] * unit, SEGMENTS[s][1] * unit])
          cube([SEGMENTS[s][2] * unit, SEGMENTS[s][3] * unit, VERSION_THICKNESS]);
    }
}

for (m = [0 : 4])
  if (Export_Part == "All" || Export_Part == str("Color ", m + 1))
    color(COLORS[m]) material(m);
if (Export_Part == "Version") color(VERSION_COLOR) version_probe();
if (Export_Part == "Cube") color(CUBE_COLOR) cube(10);
