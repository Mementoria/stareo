"""Text, symbols, palettes, color counts and layouts, read from the customizer's echo data."""
from __future__ import annotations

import re

import numpy as np
import pytest
from scad import (SMALL, OpenSCADError, echo, matched_pairs, mesh_metrics, prefetch, render)
from scipy.ndimage import binary_fill_holes, label

SYMBOLS = ('Heart', 'Star', 'Smile', 'Lightning', 'Sun', 'Moon', 'Music', 'Arrow')
SYMBOL_PARAMS = [{'Message': '', 'Second_Line': '', 'Symbol': symbol, 'Match_Filter': 'Off'}
                 for symbol in SYMBOLS]
# Each bad input and the start of the error message the customizer must give for it.
BAD_INPUTS = [
    ({'Message': 'unsupported 漢'}, 'Unsupported character'),
    ({'Message': 'A' * 50}, 'Message is too long'),
    ({'Message': ' ', 'Second_Line': ''}, 'Enter a message'),
    ({'Tint_Steps': 3, 'Reference_Patch_Layers': 3}, 'Reference patch must be thicker'),
    ({'Color_Count': 1}, 'Choose 2-9'),
    ({'Color_Count': 10}, 'Choose 2-9'),
    ({'Color_Count': 2.5}, 'Choose 2-9'),
    ({'Use_Shading': 'yes'}, 'Use Shading must be true or false'),
    ({'Overlay_Finish': 'Translucent', 'Tint_Steps': 0}, 'Translucent shading needs at least one tint'),
    ({'Export_Part': 'Color 9'}, 'Export Part must be All or Color 1 to Color 2.'),
    ({'Color_Count': 2, 'Export_Part': 'Extra'}, 'Export Part must be All or Color 1 to Color 2.'),
    ({'Field_Width': 119}, 'Pattern size is outside the supported range'),
    ({'Field_Width': 225}, 'Pattern size is outside the supported range'),
    ({'Field_Height': 63}, 'Pattern size is outside the supported range'),
    ({'Field_Height': 161}, 'Pattern size is outside the supported range'),
]
CUSTOM_SHADED = {'Color_Count': 5, 'Palette': 'Custom', 'Color_5': '#123456', 'Shading_Color': '#ABCDEF'}
CUSTOM_SOLID = {'Color_Count': 5, 'Use_Shading': False, 'Palette': 'Custom', 'Color_5': '#123456'}
SOLID_COUNTS = [{'Color_Count': count, 'Use_Shading': False} for count in (2, 3, 4, 9)]
# The largest panel the size settings allow: the widest and tallest field
# (1.6 mm divides both exactly), the widest frame, the largest guides set
# farthest apart.
LARGEST = {'Field_Width': 224, 'Field_Height': 160, 'Pixel_Size': 1.6, 'Frame': 'Double line',
           'Convergence_Key': 'Crosses', 'Key_Size': 5, 'Repeat_Spacing': 38}
# The smallest field at a pixel size that divides neither side: the pattern is
# cut to whole pixels, 115 x 61 of them, so it is a little smaller than asked.
SMALLEST_ROUNDED = {'Field_Width': 120, 'Field_Height': 64, 'Pixel_Size': 1.04,
                    'Message': 'HI', 'Second_Line': ''}
EVERY_COUNT = [{**SMALL, 'Color_Count': count, 'Use_Shading': shading}
               for count in range(2, 10) for shading in (False, True)]
TRANSLUCENT = {'Overlay_Finish': 'Translucent', 'Shading_Color': '#ACDDEF'}
FULL = {'Color_Count': 9, 'Tint_Steps': 3}


@prefetch(echo({'Stroke_Width': 100}), echo(), echo({'Stroke_Width': 180}),
          echo({'Message': 'hello'}), echo({'Message': 'I ❤ YOU'}), echo({'Message': 'I ♥️ YOU'}),
          *map(echo, SYMBOL_PARAMS))
def test_text_and_symbols(customizer):
    thin, bold = customizer.data({'Stroke_Width': 100}), customizer.data()
    assert bold['stroke_width_percent'] == 160
    assert np.count_nonzero(bold['mask']) > 1.3 * np.count_nonzero(thin['mask'])
    # HELLO/WORLD must keep ten separate letters and its four enclosed
    # openings (O, O, R, D), even at the maximum stroke width.
    for data in (thin, bold, customizer.data({'Stroke_Width': 180})):
        ink = data['mask'] != 0
        assert label(ink, np.ones((3, 3)))[1] == 10
        assert label(binary_fill_holes(ink) & ~ink)[1] == 4
    np.testing.assert_array_equal(customizer.data({'Message': 'hello'})['mask'], bold['mask'])
    np.testing.assert_array_equal(customizer.data({'Message': 'I ❤ YOU'})['mask'],
                                  customizer.data({'Message': 'I ♥️ YOU'})['mask'])
    for params in SYMBOL_PARAMS:
        assert np.count_nonzero(customizer.data(params)['mask']) > 100, params['Symbol']


@pytest.mark.parametrize(('params', 'message'), BAD_INPUTS,
                         ids=[re.sub(r'\W+', '-', repr(params)).strip('-') for params, _ in BAD_INPUTS])
@prefetch(*(echo(params) for params, _ in BAD_INPUTS))
def test_bad_inputs_fail_with_their_own_message(customizer, params, message):
    with pytest.raises(OpenSCADError, match=rf'ERROR: Assertion .* failed: "{re.escape(message)}'):
        customizer.data(params)


@prefetch(echo(), echo({'Tint_Steps': 0}), echo({'Tint_Steps': 3}), *map(echo, SOLID_COUNTS),
          echo(CUSTOM_SHADED), echo(CUSTOM_SOLID), echo({'Palette': 'Generated'}), echo(SMALL),
          echo(LARGEST), render(LARGEST))
def test_palette_recipes_and_extreme_supported_layout(customizer):
    assert customizer.data()['overlay_steps'] == [0, 4, 1]
    assert customizer.data({'Tint_Steps': 0})['overlay_steps'] == [0, 4]
    assert customizer.data({'Tint_Steps': 3})['overlay_steps'] == [0, 4, 1, 2, 3]
    for params in SOLID_COUNTS:
        data = customizer.data(params)
        assert not data['layered']
        assert set(np.unique(data['pattern'])) == set(range(params['Color_Count']))
    assert customizer.data(SOLID_COUNTS[-1])['palette'][-1] == '#FFFFFF'
    assert customizer.data(CUSTOM_SHADED)['palette'][-1] == '#ABCDEF'
    assert customizer.data(CUSTOM_SOLID)['palette'][-1] == '#123456'
    generated = customizer.data({'Palette': 'Generated'})
    assert generated['palette'][1] == '#FFFFFF'
    # The color-aware filter may recolor groups for a new palette; depth is fixed.
    np.testing.assert_array_equal(generated['mask'], customizer.data()['mask'])
    assert customizer.data(SMALL)['glyph_cell_mm'] >= 3.2
    # The largest settings keep the model within 240 x 235 mm, the size limit in docs/design.md.
    largest = customizer.data(LARGEST)
    assert (largest['width_mm'], largest['height_mm']) == pytest.approx((232, 176))
    metrics = mesh_metrics(customizer.stl(LARGEST))
    assert metrics['bad_edges'] == 0
    (x0, y0, z0), (x1, y1, z1) = metrics['bounds_mm']
    assert (x0, y0, z0) == pytest.approx((0, 0, 0), abs=1e-5)
    assert (x1, y1, z1) == pytest.approx((232, 176, 1.92), abs=1e-4)
    assert x1 - x0 <= 240 and y1 - y0 <= 235


@prefetch(echo(SMALLEST_ROUNDED), render(SMALLEST_ROUNDED))
def test_smallest_field_works_at_a_pixel_size_that_does_not_divide_it(customizer):
    data = customizer.data(SMALLEST_ROUNDED)
    assert (data['columns'], data['rows']) == (115, 61)
    assert matched_pairs(data) > 0
    assert mesh_metrics(customizer.stl(SMALLEST_ROUNDED))['bad_edges'] == 0


@prefetch(*map(echo, EVERY_COUNT), echo(FULL), echo({**FULL, **TRANSLUCENT}),
          echo({**TRANSLUCENT, 'Overlay_Preview_Opacity': 10}),
          echo({**TRANSLUCENT, 'Overlay_Preview_Opacity': 60}))
def test_every_color_count_and_shading_mode_preserves_stereo(customizer):
    for params in EVERY_COUNT:
        count, shading = params['Color_Count'], params['Use_Shading']
        data = customizer.data(params)
        expected = (count - 1) * 2 + 1 if shading else count
        assert data['physical_filaments'] == count
        assert data['tone_count'] == expected
        assert data['solid_colors'] == count - int(shading)
        assert data['shade_index'] == (count - 1 if shading else -1)
        assert len(data['palette']) == count
        assert len(data['material_names']) == count
        assert set(np.unique(data['pattern'])) == set(range(expected))
        matched_pairs(data)
    assert customizer.data(FULL)['tone_count'] == 33
    translucent = customizer.data({**FULL, **TRANSLUCENT})
    assert translucent['tone_count'] == 32
    assert all(not recipe[2] for recipe in translucent['recipes'])
    pale = customizer.data({**TRANSLUCENT, 'Overlay_Preview_Opacity': 10})
    stronger = customizer.data({**TRANSLUCENT, 'Overlay_Preview_Opacity': 60})
    assert pale['tone_colors'] != stronger['tone_colors']
    np.testing.assert_array_equal(pale['pattern'], stronger['pattern'])
    assert pale['recipes'] == stronger['recipes']
