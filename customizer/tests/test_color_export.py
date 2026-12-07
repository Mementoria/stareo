"""The combined color 3MF that OpenSCAD itself exports, as MakerWorld builds its model from color() calls.

These builds write each color() as a 3MF base material by default
(export-3mf/material-type=basematerial). Their displaycolor ends in alpha 00
even for opaque colors, so the checks compare red, green and blue only.
With material-type=color they write a color group with the real alpha.
"""
from __future__ import annotations

import pytest
from scad import color_3mf, prefetch, read_3mf_colors

MODEL_COLORS = ('-O', 'export-3mf/color-mode=model')
COLOR_GROUP = (*MODEL_COLORS, '-O', 'export-3mf/material-type=color')
# Each part's color and the heights its faces span, in mm.
DEFAULT = {'#005640': (0, .96), '#FFFFFF': (.96, 1.92)}
FIVE_COLORS = {'#3F8E43': (0, .96), '#C12E1F': (.96, 1.2), '#FF9016': (1.2, 1.44),
               '#F4EE2A': (1.44, 1.68), '#F6F6F0': (.96, 1.92)}
CASES = [('Hello world: two colors with shading', MODEL_COLORS, DEFAULT),
         ('Nine tones: five colors with shading', MODEL_COLORS, FIVE_COLORS),
         ('Hello world: two colors with shading', COLOR_GROUP, DEFAULT)]


@pytest.mark.parametrize(('preset', 'options', 'palette'), CASES,
                         ids=['default', 'five-colors', 'default-color-group'])
@prefetch(*(color_3mf(preset=preset, options=options) for preset, options, _ in CASES))
def test_color_3mf_carries_the_palette(customizer, preset, options, palette):
    colors = read_3mf_colors(customizer.threemf(preset=preset, options=options))
    by_rgb = {color[:7]: entry for color, entry in colors.items()}
    assert len(by_rgb) == len(colors), 'Each color appears once.'
    assert sorted(by_rgb) == sorted(palette), 'Every face has a palette color, and every color is used.'
    for color, (low, high) in palette.items():
        bounds = by_rgb[color]['bounds_mm']
        assert (bounds[0][2], bounds[1][2]) == pytest.approx((low, high), abs=1e-6), color
    lows = [entry['bounds_mm'][0] for entry in colors.values()]
    highs = [entry['bounds_mm'][1] for entry in colors.values()]
    assert [min(v[0] for v in lows), min(v[1] for v in lows)] == pytest.approx([0, 0], abs=1e-6)
    assert [max(v[0] for v in highs), max(v[1] for v in highs)] == pytest.approx([200, 121.6], abs=1e-6)
    if options == COLOR_GROUP:
        assert all(color.endswith('FF') for color in colors), 'Every color is opaque.'
