"""Upload mode: the panel built from a stereogram SVG (docs/atlas-format.md), checked part by part.

The fixture SVGs in fixtures/atlas/ and the two Benchy files are passed in as
the upload. In the sixteen-level file every level is one run at a place of its
own, so the layers that each part fills there show which recipe the level got.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scad import (CUSTOMIZER, FIVE_COLOR_SHADED, SMALL, Customizer, OpenSCADError, color_3mf, echo,
                  mesh_metrics, occupied_mesh_layers, prefetch, read_3mf_colors, read_stl, render, rgb)

REPOSITORY = CUSTOMIZER.parent
SAMPLE = CUSTOMIZER / 'samples' / 'benchy-atlas.svg'
MARKER = CUSTOMIZER / 'platform-check' / 'benchy-with-marker.svg'
EDGE_CASES = {name: REPOSITORY / 'fixtures' / 'atlas' / f'{name}.svg'
              for name in ('small', 'sixteen-levels', 'largest-panel')}
SIXTEEN = EDGE_CASES['sixteen-levels']
DATA = CUSTOMIZER / 'tests' / 'data'
SVG = '{http://www.w3.org/2000/svg}'
PITCH_MM, WINDOW_MM = 300, 290
LAYER = .24
FOUNDATION_LAYERS = 4
TRIM_LAYERS = 4      # Reference_Patch_Layers, used for the trim with shading on.
MOSAIC_LAYERS = 3    # Mosaic_Layers, used for every chip and the trim with shading off.

Rect = tuple[float, float, float, float]  # x0, y0, x1, y1 on the panel, y up


def upload(svg: Path, **params: Any) -> dict[str, Any]:
    """Parameters that build the panel from `svg`."""
    return {'Hidden_Picture': 'Uploaded stereogram', 'Stereogram_File': str(svg), **params}


# Color settings, and the recipe each gives an upload's tones: [base color,
# shading layers], in tone order. Every color comes before any tint, so a file
# with fewer levels than tones still uses as many of the colors as it can.
TWO_SHADED = ({}, [(0, 0), (0, 4), (0, 1)])
FIVE_SHADED = (FIVE_COLOR_SHADED, [(0, 0), (0, 4), (1, 0), (2, 0), (3, 0), (0, 1), (1, 1), (2, 1), (3, 1)])
FOUR_SOLID = ({'Color_Count': 4, 'Use_Shading': False}, [(0, 0), (1, 0), (2, 0), (3, 0)])
THREE_TRANSLUCENT = ({'Color_Count': 3, 'Overlay_Finish': 'Translucent'}, [(0, 0), (1, 0), (0, 1), (1, 1)])
# 33 tones, more than a file can have levels, so only the first 16 are used.
MOST_TONES = ({'Color_Count': 9, 'Tint_Steps': 3},
              [(0, 0), (0, 4)] + [(b, s) for s in range(4) for b in range(8) if (b, s) != (0, 0)])
COLORS = {'two-shaded': TWO_SHADED, 'five-shaded': FIVE_SHADED, 'four-solid': FOUR_SOLID,
          'three-translucent': THREE_TRANSLUCENT, 'most-tones': MOST_TONES}


def read_atlas(svg: Path) -> tuple[Rect, list[Rect], list[list[Rect]]]:
    """The panel, the trim and each tone level's runs, as the customizer should place them."""
    tiles: list[list[Rect]] = []
    for k, group in enumerate(ET.parse(svg).getroot().iter(f'{SVG}g')):
        tiles.append([])
        for rect in group.iter(f'{SVG}rect'):
            x, y, width, height = (float(rect.get(key)) for key in ('x', 'y', 'width', 'height'))
            x, y = x - PITCH_MM * k, WINDOW_MM - y - height
            tiles[-1].append((x, y, x + width, y + height))
    return tiles[0][0], tiles[1], tiles[2:]


def area(rects: list[Rect]) -> float:
    return sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in rects)


def expected_layers(recipe: tuple[int, int], materials: int, shaded: bool) -> list[set[int]]:
    """The layers that each color after the first fills on a chip with this recipe."""
    base, shade = recipe
    above = FOUNDATION_LAYERS + 1
    if not shaded:
        return [set(range(above, above + MOSAIC_LAYERS)) if m == base else set() for m in range(1, materials)]
    chips = [{FOUNDATION_LAYERS + m} if m <= base else set() for m in range(1, materials - 1)]
    return [*chips, set(range(above + base, above + base + shade))]


def expected_volumes(svg: Path, colors: tuple[Mapping[str, Any], list[tuple[int, int]]]) -> list[float]:
    """Each color's volume: tone level i takes recipe i mod T, where T is the number of recipes."""
    params, recipes = colors
    count, shaded = params.get('Color_Count', 2), params.get('Use_Shading', True)
    panel, trim, levels = read_atlas(svg)
    layers_mm2 = [area([panel]) * FOUNDATION_LAYERS, *[0.] * (count - 1)]
    layers_mm2[count - 1 if shaded else 1] += area(trim) * (TRIM_LAYERS if shaded else MOSAIC_LAYERS)
    for i, runs in enumerate(levels):
        recipe = recipes[i % len(recipes)]
        for m, filled in enumerate(expected_layers(recipe, count, shaded), 1):
            layers_mm2[m] += area(runs) * len(filled)
        if not shaded and recipe[0] == 0:
            layers_mm2[0] += area(runs) * MOSAIC_LAYERS
    return [layers * LAYER for layers in layers_mm2]


def parts(svg: Path, params: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The parameters of each color's own part."""
    return [upload(svg, **params, Export_Part=f'Color {m}') for m in range(1, params.get('Color_Count', 2) + 1)]


def filled_parts(svg: Path, colors: tuple[Mapping[str, Any], list[tuple[int, int]]]) -> list[dict[str, Any]]:
    """The parts that hold anything: OpenSCAD can't export an empty one."""
    return [part for part, volume in zip(parts(svg, colors[0]), expected_volumes(svg, colors), strict=True)
            if volume]


def on_layers(path: Path) -> bool:
    heights = read_stl(path)[0][:, 2] / LAYER
    return np.allclose(heights, np.round(heights), atol=1e-4)


@pytest.mark.parametrize('name', list(COLORS))
@prefetch(*(echo(upload(SIXTEEN, **params)) for params, _ in COLORS.values()),
          *(render(part) for colors in COLORS.values() for part in filled_parts(SIXTEEN, colors)))
def test_each_level_gets_its_recipe(customizer: Customizer, name: str) -> None:
    params, recipes = COLORS[name]
    count, shaded = params.get('Color_Count', 2), params.get('Use_Shading', True)
    data = customizer.data(upload(SIXTEEN, **params))
    assert [tuple(recipe[:2]) for recipe in data['recipes']] == recipes
    filled = filled_parts(SIXTEEN, COLORS[name])
    paths = {part['Export_Part']: customizer.stl(part) for part in filled}
    _, _, levels = read_atlas(SIXTEEN)
    assert len(levels) == 16
    for i, (run,) in enumerate(levels):
        expected = expected_layers(recipes[i % len(recipes)], count, shaded)
        found = [occupied_mesh_layers(paths[f'Color {m}'], swatch=run) if f'Color {m}' in paths else set()
                 for m in range(2, count + 1)]
        assert found == expected, f'tone level {i}'
    # The fixture has no trim, but the height allows for one, since every real file has it.
    top = max(read_stl(path)[0][:, 2].max() for path in paths.values())
    trim = (FOUNDATION_LAYERS + (TRIM_LAYERS if shaded else MOSAIC_LAYERS)) * LAYER
    assert data['max_height_mm'] == pytest.approx(max(top, trim), abs=1e-4)


EVERY_COLOR = [upload(SAMPLE, Color_Count=count, Palette='Sunset', Tint_Steps=tints)
               for count, tints in ((5, 2), (5, 3), (7, 1), (9, 1), (9, 3))]


@prefetch(*map(color_3mf, EVERY_COLOR))
def test_nine_levels_use_every_filament(customizer: Customizer) -> None:
    for params in EVERY_COLOR:
        colors = read_3mf_colors(customizer.threemf(params))
        assert len(colors) == params['Color_Count'], (params['Color_Count'], params['Tint_Steps'])


BUILDS = {'sample': (SAMPLE, FIVE_SHADED), 'sample-two-colors': (SAMPLE, TWO_SHADED),
          'sample-solid': (SAMPLE, FOUR_SOLID), 'marker': (MARKER, FIVE_SHADED),
          # The format allows a tone level with nothing in it, the first one included.
          'empty-first-level': (DATA / 'empty-first-level.svg', FIVE_SHADED),
          **{name: (svg, FIVE_SHADED) for name, svg in EDGE_CASES.items()}}


@pytest.mark.parametrize('name', list(BUILDS))
@prefetch(*(render(upload(svg, **colors[0])) for svg, colors in BUILDS.values()),
          *(render(part) for svg, colors in BUILDS.values() for part in filled_parts(svg, colors)))
def test_parts_are_closed_and_have_their_volumes(customizer: Customizer, name: str) -> None:
    svg, colors = BUILDS[name]
    volumes = [volume for volume in expected_volumes(svg, colors) if volume]
    whole = customizer.stl(upload(svg, **colors[0]))
    total = mesh_metrics(whole)
    assert total['bad_edges'] == 0
    assert on_layers(whole)
    assert total['volume_mm3'] == pytest.approx(sum(volumes), rel=1e-5, abs=.05)
    (x0, y0, x1, y1), _, _ = read_atlas(svg)
    low, high = total['bounds_mm']
    assert [*low[:2], *high[:2]] == pytest.approx([x0, y0, x1, y1], abs=1e-4)
    assert low[2] == 0
    for part, volume in zip(filled_parts(svg, colors), volumes, strict=True):
        path = customizer.stl(part)
        metrics = mesh_metrics(path)
        assert metrics['bad_edges'] == 0, part['Export_Part']
        assert metrics['volume_mm3'] == pytest.approx(volume, rel=1e-5, abs=.05), part['Export_Part']


@prefetch(render(upload(MARKER, **FIVE_COLOR_SHADED, Export_Part='Color 5')))
def test_the_picture_is_upright_and_not_mirrored(customizer: Customizer) -> None:
    vertices, _ = read_stl(customizer.stl(upload(MARKER, **FIVE_COLOR_SHADED, Export_Part='Color 5')))
    # Below the picture, the only white left of x = 20 mm is the orientation F.
    marker = vertices[(vertices[:, 0] < 20) & (vertices[:, 1] < 9.6)]
    low, high = marker.min(axis=0), marker.max(axis=0)
    assert [*low[:2], *high[:2]] == pytest.approx([6.05, 1.49, 10.75, 7.99], abs=1e-4)
    # Its top bar reaches farthest right.
    assert marker[marker[:, 0] > 10.7][:, 1].min() > 6


@prefetch(color_3mf(upload(SAMPLE, **FIVE_COLOR_SHADED)))
def test_color_3mf_carries_the_palette(customizer: Customizer) -> None:
    colors = read_3mf_colors(customizer.threemf(upload(SAMPLE, **FIVE_COLOR_SHADED)))
    heights = {color[:7]: (entry['bounds_mm'][0][2], entry['bounds_mm'][1][2])
               for color, entry in colors.items()}
    expected = {FIVE_COLOR_SHADED[f'Color_{m}']: span
                for m, span in enumerate([(0, .96), (.96, 1.2), (1.2, 1.44), (1.44, 1.68)], 1)}
    expected[FIVE_COLOR_SHADED['Shading_Color']] = (.96, 1.92)
    assert sorted(heights) == sorted('#{:02X}{:02X}{:02X}'.format(*rgb(color)) for color in expected)
    for color, span in expected.items():
        assert heights[color] == pytest.approx(span, abs=1e-4), color


# Every setting that upload mode ignores, at a value that changes a text panel
# or that text mode refuses.
IGNORED = {'Message': 'unsupported 漢', 'Second_Line': 'A' * 50, 'Symbol': 'Star', 'Frame': 'Plain',
           'Field_Width': 120, 'Field_Height': 64, 'Pattern': 'Vertical weave', 'Convergence_Key': 'None',
           'Stroke_Width': 100, 'Depth_Polarity': 'Inset', 'Depth_Strength': 1, 'R_Leg_Style': 'Pixel steps',
           'Key_Size': 5, 'Pixel_Size': 1.6, 'Repeat_Spacing': 25, 'Pattern_Seed': 1, 'Match_Filter': 'On',
           'Overlay_Preview_Opacity': 90}


# With the translucent finish the trim is the tallest part, so a height that
# left it out, as text mode does with no frame or guides, would be too low.
TRANSLUCENT = upload(EDGE_CASES['small'], Overlay_Finish='Translucent')
TRANSLUCENT_IGNORED = {**TRANSLUCENT, **IGNORED}


@prefetch(render(TRANSLUCENT), render(TRANSLUCENT_IGNORED), echo(TRANSLUCENT_IGNORED))
def test_text_settings_are_ignored(customizer: Customizer) -> None:
    plain = customizer.stl(TRANSLUCENT)
    assert customizer.stl(TRANSLUCENT_IGNORED).read_bytes() == plain.read_bytes()
    top = mesh_metrics(plain)['bounds_mm'][1][2]
    assert customizer.data(TRANSLUCENT_IGNORED)['max_height_mm'] == pytest.approx(top, abs=1e-4)


PRINT_SETTINGS = {'Layer_Height': .2, 'Foundation_Layers': 6, 'Reference_Patch_Layers': 5}


@prefetch(render(upload(EDGE_CASES['small'], **PRINT_SETTINGS)))
def test_print_settings_still_apply(customizer: Customizer) -> None:
    bounds = mesh_metrics(customizer.stl(upload(EDGE_CASES['small'], **PRINT_SETTINGS)))['bounds_mm']
    assert bounds[1] == pytest.approx([40, 30, (6 + 5) * .2], abs=1e-4)


THIN_LAYERS = [upload(SAMPLE, **FIVE_COLOR_SHADED, Layer_Height=height) for height in (.16, .2)]


@prefetch(*map(render, THIN_LAYERS))
def test_parts_meet_exactly_at_thinner_layers(customizer: Customizer) -> None:
    for params in THIN_LAYERS:
        assert mesh_metrics(customizer.stl(params))['bad_edges'] == 0, params['Layer_Height']


# The trim isn't on the coupon, so its 16 layers must not count as height.
CALIBRATION = {'Color_Count': 3, 'Overlay_Finish': 'Translucent', 'Reference_Patch_Layers': 16,
               'Output': 'Calibration'}
CALIBRATION_PARTS = parts(SAMPLE, CALIBRATION)


@prefetch(echo(upload(SAMPLE, **CALIBRATION)), *map(render, CALIBRATION_PARTS))
def test_calibration_shows_the_recipes_in_tone_order(customizer: Customizer) -> None:
    data = customizer.data(upload(SAMPLE, **CALIBRATION))
    paths = [customizer.stl(part) for part in CALIBRATION_PARTS]
    recipes = THREE_TRANSLUCENT[1]
    for tone, recipe in enumerate(recipes):
        swatch = (4 + tone * 14, 3, 14 + tone * 14, 15)
        found = [occupied_mesh_layers(path, swatch=swatch) for path in paths[1:]]
        assert found == expected_layers(recipe, 3, True), tone
    top = max(read_stl(path)[0][:, 2].max() for path in paths)
    assert data['max_height_mm'] == pytest.approx(top, abs=1e-4)


@prefetch(echo(upload(SAMPLE, Output='Depth proof')))
def test_depth_proof_is_refused_with_a_reason(customizer: Customizer) -> None:
    with pytest.raises(OpenSCADError, match='ERROR: Assertion .* failed: "Depth proof works only with text'):
        customizer.data(upload(SAMPLE, Output='Depth proof'))


@prefetch(render(SMALL), render({**SMALL, 'Stereogram_File': 'no-such-file.svg'}))
def test_text_mode_never_reads_the_upload(customizer: Customizer) -> None:
    # Reading a missing file logs an error or a warning, which fails the render.
    untouched = customizer.stl(SMALL)
    assert customizer.stl({**SMALL, 'Stereogram_File': 'no-such-file.svg'}).read_bytes() == untouched.read_bytes()


NO_UPLOAD = {'Hidden_Picture': 'Uploaded stereogram'}
# Wrong files, as a user may upload by mistake, and as MakerWorld's own logo is
# until something is uploaded. A stereogram has something in a tone tile, and
# everything in it lies on the panel, which every tile repeats. small has
# nothing in a tone tile. The others have something off the panel: in gaps
# between tiles (wide, later-gap), above the tiles (tall), in a tone tile when
# there is no panel (no-panel), and in the first tiles of a stereogram that was
# scaled to half its size (half-size).
PICTURES = {path.stem: path for path in sorted((DATA / 'pictures').glob('*.svg'))}
SIGN_MM = (99.2, 35.2)


def assert_is_sign(path: Path, top_mm: float) -> None:
    metrics = mesh_metrics(path)
    assert metrics['bad_edges'] == 0
    assert metrics['bounds_mm'][0] == [0, 0, 0]
    assert metrics['bounds_mm'][1] == pytest.approx([*SIGN_MM, top_mm], abs=1e-4)


@prefetch(*(render({**NO_UPLOAD, **params}, missing_upload=True) for params in ({}, FOUR_SOLID[0])))
def test_without_an_upload_it_builds_a_sign(customizer: Customizer) -> None:
    # As far as is known, a creator can't ship a default.svg, so the folder has none.
    assert not (CUSTOMIZER / 'default.svg').exists()
    assert_is_sign(customizer.stl(NO_UPLOAD, missing_upload=True), (FOUNDATION_LAYERS + TRIM_LAYERS) * LAYER)
    assert_is_sign(customizer.stl({**NO_UPLOAD, **FOUR_SOLID[0]}, missing_upload=True),
                   (FOUNDATION_LAYERS + MOSAIC_LAYERS) * LAYER)


@pytest.mark.parametrize('name', list(PICTURES))
@prefetch(render(NO_UPLOAD, missing_upload=True), *(render(upload(picture)) for picture in PICTURES.values()))
def test_another_picture_builds_the_same_sign(customizer: Customizer, name: str) -> None:
    sign = customizer.stl(NO_UPLOAD, missing_upload=True)
    assert customizer.stl(upload(PICTURES[name])).read_bytes() == sign.read_bytes()


# The sign's letters as they must look from above, one character per 1.6 mm cell.
SIGN_TEXT = """
#...#.####..#......###...###..####.......###.............
#...#.#...#.#.....#...#.#...#.#...#.....#...#............
#...#.#...#.#.....#...#.#...#.#...#.....#...#............
#...#.####..#.....#...#.#####.#...#.....#####............
#...#.#.....#.....#...#.#...#.#...#.....#...#............
#...#.#.....#.....#...#.#...#.#...#.....#...#............
.###..#.....#####..###..#...#.####......#...#............
.........................................................
.........................................................
.........................................................
.####.#####..###..####..#####..###.......####.#...#..####
#.......#...#...#.#...#.#.....#...#.....#.....#...#.#....
#.......#...#...#.#...#.#.....#...#.....#.....#...#.#....
.###....#...#####.####..####..#...#......###..#...#.#.###
....#...#...#...#.#.#...#.....#...#.........#.#...#.#...#
....#...#...#...#.#..#..#.....#...#.........#..#.#..#...#
####....#...#...#.#...#.#####..###......####....#....###.
""".strip('\n').splitlines()
SIGN_LETTERS = {**NO_UPLOAD, 'Export_Part': 'Color 2'}


def filled_from_above(path: Path, x: float, y: float) -> bool:
    """Whether the mesh's top face covers the point (x, y)."""
    vertices, faces = read_stl(path)
    triangles = vertices[faces]
    top = triangles[np.all(triangles[:, :, 2] > vertices[:, 2].max() - 1e-4, axis=1)][:, :, :2]
    edges = np.roll(top, -1, axis=1) - top
    to_point = np.array([x, y]) - top
    sides = edges[:, :, 0] * to_point[:, :, 1] - edges[:, :, 1] * to_point[:, :, 0]
    return bool(np.any(np.all(sides >= 0, axis=1) | np.all(sides <= 0, axis=1)))


@prefetch(render(SIGN_LETTERS, missing_upload=True))
def test_the_sign_can_be_read(customizer: Customizer) -> None:
    path = customizer.stl(SIGN_LETTERS, missing_upload=True)
    rows = len(SIGN_TEXT)
    found = [''.join('#' if filled_from_above(path, 4 + (column + .5) * 1.6, 4 + (rows - row - .5) * 1.6) else '.'
                     for column in range(len(SIGN_TEXT[0]))) for row in range(rows)]
    assert found == SIGN_TEXT
