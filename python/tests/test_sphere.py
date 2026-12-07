"""The smooth and reversed spheres: the cap's depth, stereo pairs, rows, layer stacks and manifests."""
from __future__ import annotations

import json
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pytest
from print_checks import check_layer_stacks, check_rows_tile_the_panel, level_at, load_rows, read_meshes, volume

from stareo import sphere
from stareo.intervals import FAR, spacing
from stareo.panel import EYE_MM, FIELD_H, FIELD_W, FRAME_MM, HEIGHT, PICTURE_ROWS, WIDTH, picture_y

CENTER = (FIELD_W / 2, FIELD_H / 2)
# Sample centers across the field, in field coordinates, for the stereo-pair checks.
SAMPLES = np.linspace(20, 170, 400)
# The panel row through the middle of the picture, and its picture row.
MIDDLE_ROW = 64
# Separation at the cap's center: nearest for the smooth sphere, farthest for the reversed one.
CENTER_SEPARATION = {False: EYE_MM * .4, True: EYE_MM * 4 / 7}


def white_layers_stack(level: int) -> list[int]:
    """Green (0) up to the interface, then `level` white (1) layers, for 1.92 mm in all."""
    return [0] * (8 - level) + [1] * level


class Sphere(NamedTuple):
    folder: Path
    reverse_depth: bool
    geometry: Path
    rows: list
    manifest: dict


@pytest.fixture(scope='module', params=[False, True], ids=['smooth', 'reversed'])
def built(request, build_print) -> Sphere:
    reverse_depth = request.param
    folder = build_print('sphere', opposite_depth=reverse_depth)
    name = 'sphere-reversed' if reverse_depth else 'sphere-smooth'
    return Sphere(folder, reverse_depth, folder / f'{name}.3mf', load_rows(folder / 'pattern.json'),
                  json.loads((folder / 'manifest.json').read_text()))


def mismatches(rows, reverse_depth: bool) -> list[int]:
    """For each picture row, how many sampled stereo pairs land on two different levels."""
    counts = []
    for r in PICTURE_ROWS:
        s = spacing(SAMPLES, picture_y(r - PICTURE_ROWS.start), sphere.depth, reverse_depth)
        left = level_at(rows[r], SAMPLES - s / 2 + FRAME_MM)
        right = level_at(rows[r], SAMPLES + s / 2 + FRAME_MM)
        counts.append(int(np.sum(left != right)))
    return counts


class TestCap:
    def test_depth_is_one_at_the_center_and_zero_at_the_rim_and_beyond(self):
        assert sphere.depth(*CENTER) == pytest.approx(1)
        assert sphere.depth(CENTER[0] + sphere.APERTURE, CENTER[1]) == pytest.approx(0, abs=1e-12)
        assert sphere.depth(CENTER[0], CENTER[1] - sphere.APERTURE - 1) == 0
        assert sphere.depth(0., 0.) == 0
        assert sphere.depth(FIELD_W, FIELD_H) == 0

    def test_depth_falls_steadily_from_the_center_to_the_rim(self):
        x = np.linspace(CENTER[0], CENTER[0] + sphere.APERTURE, 200)
        z = sphere.depth(x, CENTER[1])
        assert np.all(np.diff(z) < 0)
        assert np.all((z >= 0) & (z <= 1))

    @pytest.mark.parametrize('reverse_depth', [False, True], ids=['smooth', 'reversed'])
    def test_separation_runs_from_the_background_to_the_center(self, reverse_depth):
        assert spacing(*CENTER, sphere.depth, reverse_depth) == pytest.approx(CENTER_SEPARATION[reverse_depth])
        assert spacing(0., 0., sphere.depth, reverse_depth) == pytest.approx(FAR)
        rim = spacing(CENTER[0] + sphere.APERTURE, CENTER[1], sphere.depth, reverse_depth)
        assert rim == pytest.approx(FAR)

    def test_the_reversed_center_is_farther_apart_than_the_background(self):
        assert round(CENTER_SEPARATION[False], 2) == 25.34
        assert round(CENTER_SEPARATION[True], 2) == 36.21
        assert CENTER_SEPARATION[False] < FAR < CENTER_SEPARATION[True]


@pytest.mark.slow
class TestBuiltSphere:
    def test_rows_tile_the_panel_with_printable_runs(self, built):
        check_rows_tile_the_panel(built.rows, min_width=.6, levels=range(sphere.WHITE_LEVEL + 1))
        assert built.manifest['minimum_pattern_region_width_mm'] >= .6

    def test_every_sampled_stereo_pair_lands_on_one_level(self, built):
        assert mismatches(built.rows, built.reverse_depth) == [0] * len(PICTURE_ROWS)

    def test_the_other_depth_direction_breaks_pairs_through_the_cap(self, built):
        counts = mismatches(built.rows, not built.reverse_depth)
        assert counts[MIDDLE_ROW - PICTURE_ROWS.start] > 0

    def test_separations_read_back_from_repeated_edges(self, built):
        # Two boundaries a and b repeat one stereo pair when the levels on both
        # sides match and b - a solves the boundary equation at their midpoint.
        low, high = built.manifest['stereo_spacing_mm']
        row = built.rows[MIDDLE_ROW]
        y = picture_y(MIDDLE_ROW - PICTURE_ROWS.start)
        found = []
        for i in range(1, len(row)):
            a = row[i][0]
            for j in range(i + 1, len(row)):
                b = row[j][0]
                if not low - 1e-6 <= b - a <= high + 1e-6:
                    continue
                if row[i - 1][2] != row[j - 1][2] or row[i][2] != row[j][2]:
                    continue
                expected = spacing((a + b) / 2 - FRAME_MM, y, sphere.depth, built.reverse_depth)
                if abs(b - a - expected) < 1e-6:
                    found.append(b - a)
        assert len({round(s, 2) for s in found}) > 30
        nearest_center = max(found) if built.reverse_depth else min(found)
        assert nearest_center == pytest.approx(CENTER_SEPARATION[built.reverse_depth], abs=.01)

    def test_exported_layers_match_each_run(self, built):
        check_layer_stacks(built.geometry, built.rows, stack_of=white_layers_stack, layers=8,
                           schedule=[{0}] * 4 + [{0, 1}] * 4)

    def test_two_parts_fill_the_whole_panel(self, built):
        meshes = read_meshes(built.geometry)
        assert len(meshes) == 2
        total = sum(volume(v, t) for v, t in meshes)
        assert total == pytest.approx(WIDTH * HEIGHT * 1.92, abs=1e-5)

    def test_manifest(self, built):
        manifest = built.manifest
        assert manifest['size_mm'] == [WIDTH, HEIGHT, 1.92]
        assert manifest['reversed_depth'] is built.reverse_depth
        assert manifest['stereo_boundary_equation_max_error_mm'] < 1e-9
        expected = [FAR, EYE_MM * 4 / 7] if built.reverse_depth else [EYE_MM * .4, FAR]
        np.testing.assert_allclose(manifest['stereo_spacing_mm'], expected)
        center = manifest['stereo_spacing_mm'][1 if built.reverse_depth else 0]
        assert round(center, 2) == (36.21 if built.reverse_depth else 25.34)
