"""Rendered meshes: closed solids, the layer schedule, every material part and the color 3MF."""
from __future__ import annotations

import numpy as np
import pytest
from scad import (FIVE_COLOR_SHADED, SMALL, color_3mf, echo, mesh_metrics, occupied_mesh_layers,
                  prefetch, read_3mf_colors, read_stl, render, rgb)

LAYER = .24
SELECTIONS = [{'Export_Part': selection} for selection in ('All', 'Color 1', 'Color 2')]
STACKED = {'Field_Width': 120, 'Field_Height': 64, 'Message': 'HI', 'Second_Line': '',
           'Color_Count': 3, 'Use_Shading': True}
FIVE_CALIBRATION = {'Output': 'Calibration', 'Color_Count': 5, 'Use_Shading': True}
FIVE_PARTS = [{**FIVE_CALIBRATION, 'Export_Part': f'Color {m}'} for m in range(1, 6)]
FRAMES = [{'Field_Width': 120, 'Field_Height': 64, 'Message': 'HI', 'Second_Line': '',
           'Color_Count': 4, 'Use_Shading': False, 'Frame': frame, 'Convergence_Key': key}
          for frame, key in zip(('Plain', 'Square', 'Rounded', 'Double line'),
                                ('None', 'Diamonds', 'Crosses', 'Rings'), strict=True)]
NINE_MATERIALS = {**SMALL, 'Color_Count': 9}
MAXIMUM_CASES = [({**NINE_MATERIALS, 'Use_Shading': False}, False),
                 ({**NINE_MATERIALS, 'Use_Shading': True}, False),
                 ({**NINE_MATERIALS, 'Use_Shading': True, 'Tint_Steps': 3, 'Output': 'Calibration'}, True)]
DEPTH_PROOF = {'Output': 'Depth proof'}


def on_layers(path) -> bool:
    vertices, _ = read_stl(path)
    return np.allclose(vertices[:, 2] / LAYER, np.round(vertices[:, 2] / LAYER), atol=1e-4)


@prefetch(*map(render, SELECTIONS))
def test_rendered_solids_and_material_layer_schedule(customizer):
    parts = []
    for params in SELECTIONS:
        path = customizer.stl(params)
        metrics = mesh_metrics(path)
        assert metrics['bad_edges'] == 0, params
        assert metrics['volume_mm3'] > 0
        assert on_layers(path)
        parts.append(metrics)
    # Binary STL stores float32 coordinates; independently triangulated
    # union and parts differ by about 0.0005 mm^3 on a 31,000 mm^3 panel.
    assert parts[0]['volume_mm3'] == pytest.approx(parts[1]['volume_mm3'] + parts[2]['volume_mm3'], abs=.002)
    assert parts[1]['bounds_mm'][1][2] == pytest.approx(.96)
    assert parts[2]['bounds_mm'][0][2] == pytest.approx(.96)
    assert parts[2]['bounds_mm'][1][2] == pytest.approx(1.92)
    assert parts[0]['bounds_mm'] == [[0., 0., 0.], [200., 121.6, 1.92]]


@prefetch(render(STACKED))
def test_stacked_chips_share_exact_outlines_at_default_pixel_size(customizer):
    # Three shaded colors are the first to stack a chip on a same-footprint
    # chip. OpenSCAD 2025 and later rounds 2D boolean output to a 2^-27 mm
    # grid, so uniting already-scaled outlines shifted lower chips by
    # nanometres; the resulting slivers collapsed into zero-area triangles in
    # float32 STL. The default 0.96 mm pixel, unlike 1.0 or 1.5, is not a
    # binary fraction.
    assert mesh_metrics(customizer.stl(STACKED))['bad_edges'] == 0


# Heights that are multiples of 0.16 or 0.2 mm don't add up exactly in floating point.
LAYER_HEIGHTS = [{**SMALL, 'Color_Count': count, 'Layer_Height': height, 'Foundation_Layers': foundation,
                  'Output': output}
                 for height, foundation in ((.12, 3), (.16, 4), (.16, 6), (.2, 3), (.2, 4), (.2, 6), (.28, 5))
                 for count in (5, 9) for output in ('Panel', 'Calibration')]


@prefetch(*map(render, LAYER_HEIGHTS))
def test_parts_meet_exactly_at_every_layer_height(customizer):
    for params in LAYER_HEIGHTS:
        path = customizer.stl(params)
        assert mesh_metrics(path)['bad_edges'] == 0, params
        layers = read_stl(path)[0][:, 2] / params['Layer_Height']
        assert np.allclose(layers, np.round(layers), atol=1e-4), params


# The frame and guides aren't on the coupon, so their 16 layers must not count as height.
TALL_TRIM_COUPON = {'Color_Count': 3, 'Overlay_Finish': 'Translucent', 'Reference_Patch_Layers': 16,
                    'Output': 'Calibration'}


@prefetch(echo(TALL_TRIM_COUPON), render(TALL_TRIM_COUPON))
def test_the_coupons_height_is_reported_without_the_trim(customizer):
    top = mesh_metrics(customizer.stl(TALL_TRIM_COUPON))['bounds_mm'][1][2]
    assert customizer.data(TALL_TRIM_COUPON)['max_height_mm'] == pytest.approx(top, abs=1e-4)


# Text mode lists each color with its tints, as [base color, shading layers].
# Its patterns depend on this order, so it must never change.
TEXT_RECIPES = [
    (FIVE_COLOR_SHADED, [(0, 0), (0, 4), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1), (3, 0), (3, 1)]),
    ({'Color_Count': 3, 'Overlay_Finish': 'Translucent'}, [(0, 0), (0, 1), (1, 0), (1, 1)]),
    ({'Color_Count': 3, 'Tint_Steps': 3},
     [(0, 0), (0, 4), (0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (1, 2), (1, 3)]),
    ({'Color_Count': 4, 'Use_Shading': False}, [(0, 0), (1, 0), (2, 0), (3, 0)]),
]


@prefetch(*(echo(params) for params, _ in TEXT_RECIPES))
def test_text_mode_keeps_its_recipe_order(customizer):
    for params, recipes in TEXT_RECIPES:
        assert [tuple(recipe[:2]) for recipe in customizer.data(params)['recipes']] == recipes, params


@prefetch(echo(FIVE_CALIBRATION), *map(render, FIVE_PARTS))
def test_five_color_shaded_chips_follow_sequential_print_schedule(customizer):
    data = customizer.data(FIVE_CALIBRATION)
    assert data['max_height_mm'] == pytest.approx(1.92)
    parts = []
    for params in FIVE_PARTS:
        path = customizer.stl(params)
        assert mesh_metrics(path)['bad_edges'] == 0, params['Export_Part']
        parts.append(path)
    assert [occupied_mesh_layers(part) for part in parts] == [{1, 2, 3, 4}, {5}, {6}, {7}, {5, 6, 7, 8}]
    for tone, (base, shade_layers, _) in enumerate(data['recipes']):
        x0, y0 = 4 + (tone % 8) * 14, 3 + (tone // 8) * 18
        swatch = (x0, y0, x0 + 10, y0 + 12)
        expected = [{4 + material} if material <= base else set() for material in range(1, 4)]
        expected.append(set(range(5 + base, 5 + base + shade_layers)))
        assert [occupied_mesh_layers(part, swatch=swatch) for part in parts[1:]] == expected, tone


@prefetch(*map(render, FRAMES))
def test_mosaic_frame_and_guide_geometry(customizer):
    for params in FRAMES:
        metrics = mesh_metrics(customizer.stl(params))
        assert metrics['bad_edges'] == 0, (params['Frame'], params['Convergence_Key'])
        assert metrics['volume_mm3'] > 0


@pytest.mark.parametrize(('params', 'calibration'), MAXIMUM_CASES,
                         ids=['nine-solid', 'nine-shaded', 'nine-shaded-calibration'])
@prefetch(*(job for params, _ in MAXIMUM_CASES for job in (
    echo(params), render(params), color_3mf(params),
    *(render({**params, 'Export_Part': f'Color {m}'}) for m in range(1, 10)))))
def test_maximum_material_export_stacks_and_calibration(customizer, params, calibration):
    data = customizer.data(params)
    total = mesh_metrics(customizer.stl(params))
    assert total['bad_edges'] == 0
    volumes, z_ranges = [], {}
    for index, name in enumerate(data['material_names']):
        path = customizer.stl({**params, 'Export_Part': name})
        metric = mesh_metrics(path)
        assert metric['bad_edges'] == 0, name
        assert metric['volume_mm3'] > 0
        assert on_layers(path), name
        low, high = metric['bounds_mm'][0][2], metric['bounds_mm'][1][2]
        if data['layered']:
            if name == 'Color 9':
                assert low == pytest.approx(.96)
            elif index > 0:
                assert low == pytest.approx(.96 + (index - 1) * LAYER)
                assert high == pytest.approx(.96 + index * LAYER)
        if calibration:
            # The common foundation is Color 1. Each later base continues
            # beneath every chip of that color or later.
            expected = 116 * 90 * .96 if index == 0 else 0
            if 0 < index < 8:
                expected += sum(r[0] >= index for r in data['recipes']) * 120 * LAYER
            elif index == 8:
                expected += sum(r[1] for r in data['recipes']) * 120 * LAYER
            assert metric['volume_mm3'] == pytest.approx(expected, abs=.002), name
        volumes.append(metric['volume_mm3'])
        z_ranges['#{:02X}{:02X}{:02X}'.format(*rgb(data['palette'][index]))] = (low, high)
    assert total['volume_mm3'] == pytest.approx(sum(volumes), abs=.01)
    # OpenSCAD's own color 3MF holds one color per material, on that material's layers.
    colors = {color[:7]: entry for color, entry in read_3mf_colors(customizer.threemf(params)).items()}
    assert sorted(colors) == sorted(z_ranges)
    for color, (low, high) in z_ranges.items():
        bounds = colors[color]['bounds_mm']
        assert (bounds[0][2], bounds[1][2]) == pytest.approx((low, high), abs=1e-4), color


@prefetch(echo(), render(DEPTH_PROOF))
def test_depth_proof_shows_the_hidden_mask(customizer):
    data = customizer.data()
    metrics = mesh_metrics(customizer.stl(DEPTH_PROOF))
    assert metrics['bad_edges'] == 0
    cell = data['pixel_mm']
    assert metrics['volume_mm3'] == pytest.approx(np.count_nonzero(data['mask']) * cell * cell * LAYER,
                                                  rel=1e-6)
    (x0, y0, z0), (x1, y1, z1) = metrics['bounds_mm']
    assert (z0, z1) == pytest.approx((0, LAYER))
    assert 0 <= x0 < x1 <= data['columns'] * cell + 1e-4
    assert 0 <= y0 < y1 <= data['rows'] * cell + 1e-4
