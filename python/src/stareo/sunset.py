"""The Sunset Benchy: the opposite-depth hand-drawn Benchy, recolored as a sunset over green water.

Recoloring keeps the stereo pairs matched: in each row, every occurrence of a
tone level gets the same replacement level, so two runs that matched before
still match. This composition, the "balanced" one of the three strengths
tried on screen (see docs/prints/sunset-benchy.md), is the one published as
the Sunset Benchy listing on MakerWorld
(https://makerworld.com/en/models/3348336), with two plates:

1. "4+1 Colors (multi-nozzle)": the nine tone levels, four colors plus white;
2. "4 Colors": the same picture in four solid colors, with each pale tone
   turned into its base color and white turned into yellow.

`write` rebuilds both plates as one Bambu Studio project with the listing's
settings, including its hand-picked yellow, `#FEC600`.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import benchy_drawn
from .bambu import listing_settings, plate_for, write_project
from .intervals import spacing
from .panel import FRAME_MM, HEIGHT, PICTURE_ROWS, ROW_MM, WIDTH
from .preview import render_rows
from .recipes import FILAMENTS, parts_for, preview_palette
from .threemf import write_3mf

SEED = 92324
# How strongly the sky and water colors replace the original texture's mix.
STRENGTH = .80
LISTING_YELLOW = '#FEC600'
LISTING_COLORS = [color for _, color in FILAMENTS[:3]] + [LISTING_YELLOW, FILAMENTS[4][1]]
# Four solid colors: pale tones become their base, white becomes yellow.
FOUR_COLOR_LEVELS = [0, 0, 1, 1, 2, 2, 3, 3, 3]
PLATE_NAMES = ('4+1 Colors (multi-nozzle)', '4 Colors')


def weights(height: float) -> np.ndarray:
    """How often each of the nine tone levels appears at `height`, 0 at the top and 1 at the bottom.

    The levels are green, pale green, red, pale red, orange, pale orange,
    yellow, pale yellow and white: a red and orange sky over yellow light,
    then green water below.
    """
    stops = np.array([0, .25, .49, .54, .57, .65, 1])
    colors = np.array([
        [0, 0, 5, 4, 2, 2, 0, 0, 1],
        [0, 0, 2, 2, 5, 5, 1, 2, 1],
        [0, 0, 0, 0, 2, 3, 6, 5, 2],
        [0, 0, 0, 0, 1, 2, 5, 5, 3],
        [7, 2, 0, 0, 0, 0, 1, 1, 1],
        [5, 5, 0, 0, 0, 1, 2, 2, 2],
        [7, 5, 0, 0, 0, 0, 0, 1, 2],
    ], dtype=float)
    result = np.array([np.interp(height, stops, colors[:, i]) for i in range(9)])
    return result / result.sum()


def recolor(source, strength: float = STRENGTH, seed: int = SEED):
    """Give each picture row its own level-to-level mapping, drawn from `weights`."""
    rng = np.random.default_rng(seed)
    rows = []
    for r, row in enumerate(source):
        if r in PICTURE_ROWS:
            p = strength * weights((r - 4 + .5) / 120) + (1 - strength) / 9
            # Stratified draws keep more local contrast than independent ones.
            q = (np.arange(9) + rng.random(9)) / 9
            mapping = np.searchsorted(np.cumsum(p), q)
            rng.shuffle(mapping)
            if len(set(mapping)) < 3:
                raise RuntimeError(f'Row {r} would keep fewer than three tone levels')
            rows.append([(a, b, int(mapping[n]) if 0 < i < len(row) - 1 else n)
                         for i, (a, b, n) in enumerate(row)])
        else:
            rows.append(row)
    return rows


def four_color(rows):
    """Rows with the nine levels reduced to four solid colors, 0 to 3."""
    return [[(a, b, FOUR_COLOR_LEVELS[n]) for a, b, n in row] for row in rows]


def verify(source, rows, samples: int = 400) -> int:
    """Check that `rows` keeps the source's boundaries and stereo matches; return the pairs checked.

    Raises AssertionError on a moved boundary, a level mapped two ways within
    a row, or a sampled stereo pair whose two ends differ.
    """
    depth = benchy_drawn.make_depth()
    count = 0
    for r in PICTURE_ROWS:
        old, new = source[r], rows[r]
        mapping: dict[int, int] = {}
        for (a, b, n), (c, d, m) in zip(old[1:-1], new[1:-1]):
            if (a, b) != (c, d):
                raise AssertionError(f'Row {r}: boundaries moved')
            if mapping.setdefault(n, m) != m:
                raise AssertionError(f'Row {r}: level {n} mapped two ways')
        x = np.linspace(20, 170, samples)
        s = spacing(x, (r - 4 + .5) * ROW_MM, depth, False)
        ends = np.array([b for _, b, _ in new])
        ids = np.array([n for _, _, n in new])
        np.testing.assert_array_equal(ids[np.searchsorted(ends, x - s / 2 + FRAME_MM)],
                                      ids[np.searchsorted(ends, x + s / 2 + FRAME_MM)])
        count += len(x)
    return count


def build():
    """The published rows and their four-color reduction, both verified against the drawn Benchy."""
    source = benchy_drawn.make_rows(opposite_depth=True)
    rows = recolor(source)
    verify(source, rows)
    reduced = four_color(rows)
    verify(rows, reduced)
    return rows, reduced


def write(out: Path) -> dict:
    """Write the two-plate listing project, plus geometry, previews, patterns and a manifest."""
    out.mkdir(parents=True, exist_ok=True)
    rows, reduced = build()
    full = parts_for(rows, WIDTH, HEIGHT, ROW_MM, LISTING_COLORS)
    # The four solid colors are tone levels 0, 2, 4 and 6, which have no white.
    solid = parts_for([[(a, b, n * 2) for a, b, n in row] for row in reduced],
                      WIDTH, HEIGHT, ROW_MM, LISTING_COLORS)[:4]
    write_3mf(out / 'sunset-benchy-geometry.3mf', full)
    write_3mf(out / 'sunset-benchy-four-color-geometry.3mf', solid)
    write_project(out / 'sunset-benchy-bambu.3mf',
                  [plate_for('Sunset Benchy', full, plate_name=PLATE_NAMES[0]),
                   plate_for('Sunset Benchy', solid, plate_name=PLATE_NAMES[1],
                             filament_map_mode='Auto For Flush')],
                  listing_settings())
    render_rows(rows, preview_palette(LISTING_COLORS), out / 'preview.png')
    render_rows(reduced, [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in LISTING_COLORS[:4]],
                out / 'preview-four-color.png')
    (out / 'pattern.json').write_text(json.dumps(rows), encoding='utf-8', newline='\n')
    (out / 'pattern-four-color.json').write_text(json.dumps(reduced), encoding='utf-8', newline='\n')
    settings = json.loads(listing_settings())
    manifest = {
        'size_mm': [WIDTH, HEIGHT, 1.92], 'layer_height_mm': float(settings['layer_height']),
        'first_layer_mm': float(settings['initial_layer_print_height']),
        'plates': [{'name': PLATE_NAMES[0], 'filaments': [name for name, _ in FILAMENTS],
                    'height_mm': 1.92},
                   {'name': PLATE_NAMES[1], 'filaments': [name for name, _ in FILAMENTS[:4]],
                    'height_mm': 1.68}],
        'filament_colors': {name: color for (name, _), color in zip(FILAMENTS, LISTING_COLORS)},
        'scene_strength': STRENGTH, 'seed': SEED,
        'verified_pairs_per_plate': len(PICTURE_ROWS) * 400,
        'depth': 'The hand-drawn Benchy with opposite depth, standing out from the background',
        'settings': 'The listing\'s Bambu Studio settings, unchanged',
    }
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
    return manifest
