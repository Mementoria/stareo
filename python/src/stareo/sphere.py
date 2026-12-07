"""The smooth and reversed spheres: a spherical cap behind a green and white texture.

The cap meets the background at a gentle slope, which keeps both eye mappings
monotonic, so the interval-propagation engine in `stareo.intervals` can encode
it without an occlusion test. Each texture region gets 0 to 4 white layers
over green, for 1.92 mm in total everywhere. The output is a plain multipart
3MF, not a Bambu Studio project.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .intervals import FAR, spacing, texture_row
from .panel import EYE_MM, FIELD_H, FIELD_W, HEIGHT, LAYER_MM, ROW_MM, WIDTH, frame_rows, picture_y
from .preview import depth_image, render_rows
from .threemf import write_3mf

APERTURE = 37.44
RADIUS = 45.
EDGE_Z = np.sqrt(RADIUS ** 2 - APERTURE ** 2)
CAP_HEIGHT = RADIUS - EDGE_Z
SEED = 2042
WHITE_LEVEL = 4
# Illustrative preview colors for 0 to 4 white layers over dark green.
PALETTE = [(0, 86, 64), (75, 125, 111), (134, 167, 156), (192, 207, 199), (245, 245, 239)]
PARTS = (('Green - foundation and tint underlayers', '#005640'),
         ('White - tint top layers', '#FFFFFF'))


def depth(x, y):
    """Cap height at field coordinates: 1 at the center, 0 at its rim and beyond."""
    r2 = (np.asarray(x) - FIELD_W / 2) ** 2 + (np.asarray(y) - FIELD_H / 2) ** 2
    return np.maximum(0., (np.sqrt(np.maximum(0., RADIUS ** 2 - r2)) - EDGE_Z) / CAP_HEIGHT)


def build(reversed_depth: bool = False):
    """The panel rows, every boundary link (y, left, right) and the two parts."""
    rng = np.random.default_rng(SEED)
    picture, links = [], []
    for index in range(120):
        y = picture_y(index)
        intervals, pairs = texture_row(y, rng, depth, reversed_depth)
        picture.append(intervals)
        links.extend((y, a, b) for a, b in pairs)
    rows = frame_rows(picture, WHITE_LEVEL)
    green, white = [], []
    for r, intervals in enumerate(rows):
        for left, right, n in intervals:
            left, right = round(left, 5), round(right, 5)
            y = round(HEIGHT - (r + 1) * ROW_MM, 5)
            interface = round((8 - n) * LAYER_MM, 5)
            green.append((left, y, 0, round(right - left, 5), ROW_MM, interface))
            if n:
                white.append((left, y, interface, round(right - left, 5), ROW_MM, round(n * LAYER_MM, 5)))
    (green_name, green_color), (white_name, white_color) = PARTS
    return rows, links, [(green_name, green_color, green), (white_name, white_color, white)]


def write(out: Path, reversed_depth: bool = False) -> dict:
    """Write the sphere's 3MF, preview, depth image, pattern and manifest into `out`."""
    name = 'sphere-reversed' if reversed_depth else 'sphere-smooth'
    out.mkdir(parents=True, exist_ok=True)
    rows, links, parts = build(reversed_depth)
    write_3mf(out / f'{name}.3mf', parts)
    render_rows(rows, PALETTE, out / 'sphere-preview.png')
    yy, xx = np.mgrid[:600, :1000]
    cap = depth((xx + .5) * FIELD_W / 1000, (yy + .5) * FIELD_H / 600)
    # White nearest: the reversed sphere is a bowl, so its background is nearest.
    depth_image(1 - cap if reversed_depth else cap, out / 'hidden-depth.png', 0., 1.)
    (out / 'pattern.json').write_text(json.dumps(rows), encoding='utf-8', newline='\n')
    error = max(abs(b - a - spacing((a + b) / 2, y, depth, reversed_depth)) for y, a, b in links)
    widths = [b - a for row in rows[4:124] for a, b, _ in row[1:-1]]
    manifest = {
        'size_mm': [WIDTH, HEIGHT, 1.92], 'first_layer_mm': .24, 'layer_height_mm': .24,
        'foundation_layers': 4, 'tint_layers': 4, 'white_layers': [0, 1, 2, 3, 4],
        'minimum_pattern_region_width_mm': min(widths), 'pattern_row_height_mm': ROW_MM,
        'stereo_boundary_equation_max_error_mm': error,
        'stereo_spacing_mm': [FAR, EYE_MM * 4 / 7] if reversed_depth else [EYE_MM * .4, FAR],
        'reversed_depth': reversed_depth,
        'shape': 'Spherical cap with continuous depth, no whole-cell rounding',
    }
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
    return manifest
