"""The nozzle: the drawing's dimensions, the mesh, the depth map and the built print."""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest
from print_checks import check_layer_stacks, check_rows_tile_the_panel, level_at, load_rows

from stareo import nozzle
from stareo.mesh import render_rows
from stareo.solver import StereoRow

FRAME_MM = 3.84
# Picture rows through the feed, thread, neck, hexagon, cone, and the curl's top, middle and bottom.
SAMPLE_ROWS = (5, 20, 48, 60, 70, 76, 90, 110)
LAYER_SCHEDULE = [{0}] * 4 + [{1, 4}, {2, 4}, {3, 4}] + [{4}]


@lru_cache(maxsize=None)
def solved(index: int, opposite_depth: bool = False) -> StereoRow:
    """Picture row `index` of the print, solved the way the build solves it."""
    return nozzle.scene().pattern_row(index, opposite_depth=opposite_depth)


def outline(triangles: np.ndarray, down_mm: float) -> tuple[float, float]:
    """The leftmost and rightmost visible points, `down_mm` below the top of the thread."""
    u = np.arange(-6, 6, .002)
    seen = u[~np.isnan(render_rows(triangles, u, np.array([-down_mm]))[0])]
    return float(seen[0]), float(seen[-1])


class TestNozzleDimensions:
    """Dimensions labeled in E3D's drawing, measured on the mesh."""

    @pytest.fixture(scope='class')
    def mesh(self) -> np.ndarray:
        return nozzle.nozzle()

    def test_overall_length(self, mesh):
        assert mesh[..., 1].max() == pytest.approx(0, abs=1e-9)
        assert mesh[..., 1].min() == pytest.approx(-12.5, abs=1e-9)

    @pytest.mark.parametrize(('down_mm', 'width_mm'), [(6.75, 5.), (9., 7 / math.cos(math.pi / 6))],
                             ids=['neck', 'hexagon corners'])
    def test_widths(self, mesh, down_mm, width_mm):
        left, right = outline(mesh, down_mm)
        assert right - left == pytest.approx(width_mm, abs=.01)

    def test_hexagon_is_7_mm_across_flats_and_faces_the_viewer(self, mesh):
        hexagon = mesh[(mesh[..., 1] <= -7.5).all(axis=1) & (mesh[..., 1] >= -10.5).all(axis=1)]
        assert hexagon[..., 2].max() == pytest.approx(3.5, abs=1e-9)
        assert hexagon[..., 2].min() == pytest.approx(-3.5, abs=1e-9)
        flat = render_rows(mesh, np.array([-1.9, 0., 1.9]), np.array([-9.]))[0]
        np.testing.assert_allclose(flat, 3.5, atol=1e-9)

    def test_tip_flat_is_1_mm_wide(self, mesh):
        left, right = outline(mesh, 12.4999)
        assert right - left == pytest.approx(1., abs=.01)

    def test_thread_is_m6_with_a_1_mm_pitch(self, mesh):
        rights = np.array([outline(mesh, down)[1] for down in np.arange(1, 5, .05)])
        assert rights.max() == pytest.approx(3., abs=.01)
        # ISO 68-1: the minor diameter of an M6 x 1 thread is 4.917 mm.
        assert rights.min() == pytest.approx(4.917 / 2, abs=.01)
        np.testing.assert_allclose(rights[20:], rights[:-20], atol=.01)

    def test_thread_is_right_handed(self, mesh):
        # Seen from the front, a right-handed thread's crests rise to the right.
        down = np.arange(2.5, 3.5, .005)
        profiles = [render_rows(mesh, np.array([u]), -down)[:, 0] for u in (-.6, .6)]
        left, right = (down[np.flatnonzero(profile > profile.max() - .001)].mean() for profile in profiles)
        assert left - right == pytest.approx(2 * math.asin(.6 / 3) / (2 * math.pi), abs=.01)


class TestScene:
    def test_scene_is_built_once(self):
        assert nozzle.scene() is nozzle.scene()

    def test_the_whole_subject_fits_in_the_field(self):
        u, v = nozzle.scene().view[..., 0], nozzle.scene().view[..., 1]
        assert 0 < nozzle.AXIS_X + u.min() * nozzle.SCALE
        assert nozzle.AXIS_X + u.max() * nozzle.SCALE < 192
        assert 0 < nozzle.THREAD_Y - v.max() * nozzle.SCALE
        assert nozzle.THREAD_Y - v.min() * nozzle.SCALE < 115.2

    @pytest.mark.parametrize('index', range(0, 120, 4))
    def test_depth_stays_between_the_background_and_the_hexagon(self, index):
        row = nozzle.scene().limited_row((index + .5) * .96)
        assert row.min() >= 0
        assert row.max() <= nozzle.DEPTH_SCALE + 1e-9

    def test_the_curl_is_as_thick_as_the_filament_and_comes_forward(self):
        scene = nozzle.scene()
        x = np.arange(0, 192, .02)
        # At the curl's lowest point, the tube runs sideways below its center.
        bottom = nozzle.curl()[..., 1].min()
        center = nozzle.THREAD_Y - (bottom + nozzle.FILAMENT_RADIUS) * nozzle.SCALE
        low = scene.raw_depth(x, center).max()
        axis = nozzle.DEPTH_SCALE * .5
        assert low > axis + nozzle.DEPTH_SCALE * nozzle.FILAMENT_RADIUS / nozzle.HEX_FLATS
        end = nozzle.curl()[..., 2].max()
        assert end == pytest.approx(nozzle.CURL_LIFT / nozzle.SCALE + nozzle.FILAMENT_RADIUS, abs=.02)


class TestSolvedRows:
    @pytest.mark.parametrize('index', SAMPLE_ROWS)
    def test_every_region_is_printable(self, index):
        assert min(b - a for a, b, _ in solved(index).intervals) >= 1 - 1e-9

    def test_depth_direction(self):
        # Picture row 54 crosses the hexagon's front face, at depth 0.8, which pairs at
        # about 26.8 mm by default. The background pairs at 31.68 mm.
        def face(row: StereoRow) -> float:
            left, right = row.pairs[:, 0], row.pairs[:, 1]
            middle = (left + right) / 2
            return float(np.median((right - left)[np.abs(middle - nozzle.AXIS_X) < 8]))
        assert face(solved(54)) == pytest.approx(26.81, abs=.05)
        assert face(solved(54, True)) == pytest.approx(35.42, abs=.05)


@pytest.fixture(scope='module')
def built(build_print) -> Path:
    return build_print('nozzle')


@pytest.mark.slow
class TestPrint:
    def test_rows_tile_the_panel(self, built):
        check_rows_tile_the_panel(load_rows(built / 'pattern.json'))

    @pytest.mark.parametrize('index', SAMPLE_ROWS)
    def test_stereo_pairs_keep_matching_levels(self, built, index):
        pairs = solved(index).pairs + FRAME_MM
        saved = load_rows(built / 'pattern.json')[index + 4]
        np.testing.assert_array_equal(level_at(saved, pairs[:, 0]), level_at(saved, pairs[:, 1]))

    def test_layer_stacks_match_the_recipes(self, built):
        check_layer_stacks(built / 'nozzle-geometry.3mf', load_rows(built / 'pattern.json'),
                           schedule=LAYER_SCHEDULE)
