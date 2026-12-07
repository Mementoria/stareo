"""The smooth spiral: its depth and centerline, its solved rows and the built print."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest
from print_checks import (check_layer_stacks, check_rows_tile_the_panel, level_at, load_rows,
                          project_parts, project_settings)

from stareo import bambu
from stareo.solver import StereoRow
from stareo.spiral import SEED, centerline, half_width_at, pattern_row, raster_depth, spiral_depth

EYE_MM = 63.36
FRAME_MM = 3.84
STEM = 'spiral-smooth'
# Panel rows across the spiral. Rows 23 and 24 cross the lower edge of the top
# leg, where sampling the depth at the wrong height would put strip depth on
# background pairs.
SAMPLE_ROWS = (4, 19, 23, 24, 40, 64, 100, 123)
# The materials on each of the eight layers. Layers 1 to 4 are green; layers 5
# to 7 hold red, orange and yellow beside the white of tints and guide marks;
# layer 8 is white only.
LAYER_SCHEDULE = [{0}] * 4 + [{1, 4}, {2, 4}, {3, 4}] + [{4}]


@lru_cache(maxsize=None)
def solved(index: int, opposite_depth: bool = False) -> StereoRow:
    """Picture row `index` of the print, solved the way the build solves it."""
    return pattern_row(index, SEED, opposite_depth)


def depth_at(x_mm, y_mm: float) -> np.ndarray:
    """The printed depth at field coordinates, with the print's 0.02 mm edge feather."""
    return spiral_depth(np.asarray(x_mm, dtype=np.float64) - 96, y_mm - 57.6, .02)


def separations_near(row: StereoRow, lo_mm: float, hi_mm: float) -> np.ndarray:
    """The separations of the pairs centered between `lo_mm` and `hi_mm`."""
    left, right = row.pairs[:, 0], row.pairs[:, 1]
    middle = (left + right) / 2
    return (right - left)[(middle >= lo_mm) & (middle <= hi_mm)]


class TestDepth:
    def test_rows_match_the_whole_raster(self):
        expected = raster_depth(240, 110, .8, .96, feather_mm=.8)
        dx = (np.arange(240) + .5 - 120) * .8
        for row in range(110):
            dy = (row + .5 - 55) * .96
            np.testing.assert_allclose(spiral_depth(dx, dy, .8), expected[row], rtol=0, atol=1e-12,
                                       err_msg=f'row {row}')

    def test_outer_end_is_near_and_center_is_far(self):
        # The outer end starts at the top middle, 43.2 mm above the center.
        assert spiral_depth(np.array([0.]), -43.2)[0] == pytest.approx(1)
        assert spiral_depth(np.array([0.]), 0.)[0] == pytest.approx(-1)
        corners = spiral_depth(np.array([-95.9, 95.9]), -57.5)
        np.testing.assert_array_equal(corners, [0, 0])

    def test_strip_is_flat_across_its_width(self):
        # Points on a normal to the centerline share its depth, on four different legs.
        for progress in (.1, .2, .42, .6):
            x, y = centerline(progress)
            ax, ay = centerline(progress - 1e-4)
            bx, by = centerline(progress + 1e-4)
            tangent = np.array([bx - ax, by - ay]) / np.hypot(bx - ax, by - ay)
            normal = np.array([-tangent[1], tangent[0]])
            for offset in (-2., 0., 2.):
                z = spiral_depth(np.array([x + normal[0] * offset]), float(y + normal[1] * offset))[0]
                assert z == pytest.approx(1 - 2 * progress, abs=1e-3), f'progress {progress}'


class TestCenterline:
    def test_orbit_shrinks_steadily_to_the_center(self):
        progress = np.linspace(0, 1, 1001)
        x, y = centerline(progress)
        # Distance from the center measured on the 80 x 43.2 mm rectangle.
        orbit = np.maximum(np.abs(x) / 80, np.abs(y) / 43.2)
        np.testing.assert_allclose(orbit, 1 - progress, rtol=0, atol=1e-12)
        assert np.all(np.diff(orbit) < 0)
        assert (x[0], y[0]) == pytest.approx((0, -43.2))
        assert (x[-1], y[-1]) == pytest.approx((0, 0))

    @pytest.mark.parametrize('progress', [-.01, 1.01, [0, .5, 1.5], [-1e-9, .5]])
    def test_progress_outside_0_to_1_is_refused(self, progress):
        with pytest.raises(ValueError, match='progress'):
            centerline(progress)

    def test_final_winding_keeps_clear_of_itself(self):
        # Strip positions at least 0.05 apart in progress never touch, even
        # where the winding is tightest.
        progress = np.linspace(.85, 1, 601)
        x, y = centerline(progress)
        width = half_width_at(progress)
        gap = np.hypot(x[:, None] - x[None, :], y[:, None] - y[None, :]) - width[:, None] - width[None, :]
        apart = np.abs(progress[:, None] - progress[None, :]) >= .05
        assert gap[apart].min() > .1


class TestSolvedRows:
    def test_depth_direction(self):
        # Picture row 15 crosses the outer end, which starts at x = 96 mm and
        # runs right. By default it pairs nearer than the 31.68 mm background:
        # 0.4 x 63.36 = 25.34 mm at depth +1. The opposite depth pairs it
        # farther, at 63.36 x 4/7 = 36.21 mm.
        near = separations_near(solved(15), 100, 110)
        assert float(np.median(near)) < 26
        far = separations_near(solved(15, True), 100, 110)
        assert float(np.median(far)) > 36

    @pytest.mark.parametrize('panel_row', SAMPLE_ROWS)
    def test_separations_follow_the_depth(self, panel_row):
        row = solved(panel_row - 4)
        left, right = row.pairs[:, 0], row.pairs[:, 1]
        middle = (left + right) / 2
        y = (panel_row - 4 + .5) * .96
        z = depth_at(middle, y)
        # A pair's midpoint can sit half a grid step off the cell the solver
        # used, so only pairs within one step of a depth edge are skipped.
        # Pairs on the ramp along the strip stay in.
        steady = np.abs(depth_at(middle - .02, y) - depth_at(middle + .02, y)) < 1e-3
        assert np.count_nonzero(steady) > .9 * len(steady)
        ideal = EYE_MM * (1 - z / 3) / (2 - z / 3)
        assert np.abs(right - left - ideal)[steady].max() <= .02


@pytest.fixture(scope='module')
def built(build_print) -> Path:
    return build_print('spiral')


@pytest.fixture(scope='module')
def rows(built):
    return load_rows(built / 'pattern.json')


@pytest.mark.slow
class TestPrint:
    def test_rows_tile_the_panel(self, rows):
        check_rows_tile_the_panel(rows)

    @pytest.mark.parametrize('panel_row', SAMPLE_ROWS)
    def test_saved_row_is_the_solved_row_inside_the_frame(self, rows, panel_row):
        saved = rows[panel_row]
        assert saved[0] == [0, FRAME_MM, 0]
        assert saved[-1] == [195.84, 199.68, 0]
        assert ([(round(a - FRAME_MM, 5), round(b - FRAME_MM, 5), n) for a, b, n in saved[1:-1]]
                == [(round(a, 5), round(b, 5), n) for a, b, n in solved(panel_row - 4).intervals])

    @pytest.mark.parametrize('panel_row', SAMPLE_ROWS)
    def test_stereo_pairs_keep_matching_levels(self, rows, panel_row):
        pairs = solved(panel_row - 4).pairs + FRAME_MM
        saved = rows[panel_row]
        np.testing.assert_array_equal(level_at(saved, pairs[:, 0]), level_at(saved, pairs[:, 1]))

    def test_guide_marks_sit_one_background_separation_apart(self, rows):
        for r in (128, 129):
            marks = [(a, b) for a, b, level in rows[r] if level == 8]
            assert len(marks) == 2, f'row {r}'
            (a1, b1), (a2, b2) = marks
            assert (a2 + b2) / 2 - (a1 + b1) / 2 == pytest.approx(31.68, abs=1e-9)

    def test_rows_outside_the_picture_are_background(self, rows):
        for r in (*range(4), *range(124, 128), *range(130, 134)):
            assert rows[r] == [[0, 199.68, 0]], f'row {r}'

    def test_layer_stacks_match_the_recipes(self, built, rows):
        check_layer_stacks(built / f'{STEM}-geometry.3mf', rows, schedule=LAYER_SCHEDULE)

    def test_project_parts_use_their_filament_slots(self, built):
        objects = project_parts(built / f'{STEM}-bambu.3mf')
        assert len(objects) == 1
        assert [(part['name'], part['extruder']) for part in objects[0]] == [
            ('Green', '5'), ('Red', '2'), ('Orange', '3'), ('Yellow', '4'), ('White', '1')]

    def test_project_settings_are_the_listing_settings_as_printed(self, built):
        settings = project_settings(built / f'{STEM}-bambu.3mf')
        expected = json.loads(bambu.listing_settings())
        expected.update(bambu.PRINTED_BENCHY_SETTINGS)
        assert settings == expected
        assert settings['initial_layer_print_height'] == '0.24'
        assert settings['filament_map'] == ['2', '1', '1', '1', '1']
        assert settings['filament_colour'][3] == '#F4EE2A'
