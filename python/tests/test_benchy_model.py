"""The real-model Benchy: the STL reader, the depth render, slope limiting and the built print."""
from __future__ import annotations

import json
import struct
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest
from print_checks import (check_layer_stacks, check_rows_tile_the_panel, level_at, load_rows,
                          project_parts, project_settings)

from stareo import bambu
from stareo.benchy_model import DEPTH_SCALE, SEED, SETTINGS, scene
from stareo.mesh import limit_slopes, render_rows
from stareo.solver import StereoRow
from stareo.stl import read_stl

NAN = float('nan')
EYE_MM = 63.36
FRAME_MM = 3.84
STEM = 'benchy-model'
# Panel rows through the funnel, roof, cabin windows, deck, upper hull, lower hull and keel.
SAMPLE_ROWS = (19, 35, 50, 66, 82, 97, 108)
# The materials on each of the eight layers. Layers 1 to 4 are green; layers 5
# to 7 hold red, orange and yellow beside the white of tints and guide marks;
# layer 8 is white only.
LAYER_SCHEDULE = [{0}] * 4 + [{1, 4}, {2, 4}, {3, 4}] + [{4}]
# Field points, in mm, where the render is compared with ray casting the whole mesh.
RAY_POINTS = [(x, y) for x in (50., 70., 96., 120., 140., 150.) for y in (20., 40., 60., 80., 95.)]


def box(u0, u1, v0, v1, d0, d1) -> np.ndarray:
    """A closed box as 12 triangles of view-space vertices (u, v, d)."""
    corners = np.array([[u, v, d] for u in (u0, u1) for v in (v0, v1) for d in (d0, d1)], float)
    faces = [(1, 5, 7), (1, 7, 3), (0, 4, 6), (0, 6, 2), (0, 1, 3), (0, 3, 2),
             (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6)]
    return corners[np.array(faces)]


def binary_stl(triangles) -> bytes:
    """A binary STL holding `triangles`, each three (x, y, z) corners."""
    data = bytearray(b'test'.ljust(80) + struct.pack('<I', len(triangles)))
    for triangle in triangles:
        data += struct.pack('<12fH', 0, 0, 0, *np.ravel(triangle), 0)
    return bytes(data)


@lru_cache(maxsize=None)
def solved(index: int, opposite_depth: bool = False) -> StereoRow:
    """Picture row `index` of the print, solved the way the build solves it."""
    return scene().pattern_row(index, SEED, opposite_depth)


def depth_at(x_mm, y_mm: float) -> np.ndarray:
    """The printed depth at field coordinates."""
    return scene().model_depth(np.asarray(x_mm, dtype=np.float64), y_mm)


def separations_near(row: StereoRow, lo_mm: float, hi_mm: float) -> np.ndarray:
    """The separations of the pairs centered between `lo_mm` and `hi_mm`."""
    left, right = row.pairs[:, 0], row.pairs[:, 1]
    middle = (left + right) / 2
    return (right - left)[(middle >= lo_mm) & (middle <= hi_mm)]


class TestReadStl:
    def test_shared_corners_become_one_vertex(self, tmp_path):
        # Two triangles share an edge. One shared corner is written 0.0000001 mm off.
        triangles = [[(0, 0, 0), (1, 0, 0), (0, 1, 0)],
                     [(1, 0, 0), (1, 1, 0), (0, 1.0000001, 0)]]
        path = tmp_path / 'square.stl'
        path.write_bytes(binary_stl(triangles))
        vertices, faces = read_stl(path)
        assert vertices.shape == (4, 3)
        assert faces.shape == (2, 3)
        np.testing.assert_allclose(vertices[faces], triangles, atol=1e-6)

    def test_text_stl_is_refused(self, tmp_path):
        path = tmp_path / 'ascii.stl'
        path.write_text('solid square\n'
                        + 'facet normal 0 0 1\n outer loop\n'
                          '  vertex 0 0 0\n  vertex 1 0 0\n  vertex 0 1 0\n'
                          ' endloop\nendfacet\n' * 2
                        + 'endsolid square\n')
        with pytest.raises(ValueError, match='binary STL'):
            read_stl(path)

    def test_file_shorter_than_its_header_is_refused(self, tmp_path):
        path = tmp_path / 'short.stl'
        path.write_bytes(b'solid')
        with pytest.raises(ValueError, match='binary STL'):
            read_stl(path)

    def test_triangle_count_must_match_the_file_length(self, tmp_path):
        data = binary_stl([[(0, 0, 0), (1, 0, 0), (0, 1, 0)]])
        path = tmp_path / 'truncated.stl'
        path.write_bytes(data[:-1])
        with pytest.raises(ValueError, match='binary STL'):
            read_stl(path)

    def test_the_benchy_model_is_read_as_one_joined_mesh(self, repo):
        vertices, faces = read_stl(repo / 'models' / '3DBenchy.stl')
        np.testing.assert_allclose(vertices.max(axis=0) - vertices.min(axis=0), [60, 31, 48], atol=.01)
        assert faces.min() == 0
        assert faces.max() == len(vertices) - 1
        # Without merging, every edge would belong to one triangle only.
        edges = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1)
        _, counts = np.unique(edges, axis=0, return_counts=True)
        assert counts.min() >= 2


class TestRenderRows:
    def test_box_shows_its_near_face_and_nothing_around_it(self):
        depth = render_rows(box(1, 3, 1, 2, -1, .5), np.array([.5, 1.5, 2.5, 3.5]),
                            np.array([.5, 1.5, 2.5]))
        np.testing.assert_array_equal(depth, [[NAN] * 4, [NAN, .5, .5, NAN], [NAN] * 4])

    def test_nearest_surface_wins_where_parts_overlap(self):
        triangles = np.concatenate([box(0, 2, 0, 2, 0, 1), box(1, 3, 0, 2, 0, 3)])
        depth = render_rows(triangles, np.array([.5, 1.5, 2.5]), np.array([1.]))
        np.testing.assert_array_equal(depth, [[1, 3, 3]])

    def test_sloped_face_follows_its_plane(self):
        # The triangle lies in the plane d = 2u + v.
        triangle = np.array([[[0, 0, 0], [4, 0, 8], [0, 4, 4]]], float)
        depth = render_rows(triangle, np.array([.5, 1.]), np.array([.5, 1.]))
        np.testing.assert_allclose(depth, [[1.5, 2.5], [2., 3.]])


class TestLimitSlopes:
    def test_steep_ramp_becomes_one_step_at_its_middle(self):
        # 0.02 mm samples: flat 0, a 0.2 mm ramp up to 0.5 (2.5 per mm), then flat 0.5.
        z = np.r_[np.zeros(5), np.linspace(0, .5, 11)[1:-1], np.full(5, .5)]
        np.testing.assert_array_equal(limit_slopes(z, .02, .05), np.r_[np.zeros(10), np.full(9, .5)])

    def test_gentle_ramp_is_unchanged(self):
        z = np.linspace(0, .01, 20)   # 0.026 per mm
        np.testing.assert_array_equal(limit_slopes(z, .02, .05), z)

    def test_a_peak_keeps_both_of_its_sides(self):
        z = np.array([0, 0, .25, .5, .25, 0, 0])
        np.testing.assert_array_equal(limit_slopes(z, .02, .05), [0, 0, 0, .5, .5, 0, 0])


@pytest.fixture(scope='module')
def model_triangles(repo) -> np.ndarray:
    vertices, faces = read_stl(repo / 'models' / '3DBenchy.stl')
    return vertices[faces]


def ray_cast_depth(triangles: np.ndarray, x_mm: float, y_mm: float) -> float:
    """Reference depth: test the point against every triangle, keep the nearest hit seen from -Y."""
    corners = triangles.reshape(-1, 3)
    low, high = corners.min(axis=0), corners.max(axis=0)
    # The model's box center sits at the field's center (96, 57.6), at 1.9 panel mm per model mm.
    x = (low[0] + high[0]) / 2 + (x_mm - 96) / 1.9
    z = (low[2] + high[2]) / 2 - (y_mm - 57.6) / 1.9
    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    den = (b[:, 2] - c[:, 2]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 2] - c[:, 2])
    # Triangles seen edge-on have den = 0 and drop out as NaN weights.
    with np.errstate(divide='ignore', invalid='ignore'):
        wa = ((b[:, 2] - c[:, 2]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (z - c[:, 2])) / den
        wb = ((c[:, 2] - a[:, 2]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (z - c[:, 2])) / den
        wc = 1 - wa - wb
        inside = (den != 0) & (wa >= 0) & (wb >= 0) & (wc >= 0)
        if not inside.any():
            return 0.
        y = (wa * a[:, 1] + wb * b[:, 1] + wc * c[:, 1])[inside].min()
    return DEPTH_SCALE * (high[1] - y) / (high[1] - low[1])


class TestModelDepth:
    @pytest.mark.parametrize(('x_mm', 'y_mm'), RAY_POINTS)
    def test_depth_matches_ray_casting_the_model(self, model_triangles, x_mm, y_mm):
        rendered = float(scene().raw_depth(np.array([x_mm]), y_mm)[0])
        assert rendered == pytest.approx(ray_cast_depth(model_triangles, x_mm, y_mm), abs=1e-9)

    def test_scene_is_loaded_once(self, repo):
        assert scene() is scene()
        assert scene(repo / 'models' / '3DBenchy.stl') is scene()

    def test_boat_is_scaled_and_centered_in_the_field(self):
        # The 60 x 48 mm model at 1.9 times spans 114 x 91.2 mm around (96, 57.6).
        x = np.arange(0, 192, .1)
        ys = np.arange(0, 115.2, .5)
        present = np.array([scene().raw_depth(x, y) > 0 for y in ys])
        columns, lines = np.flatnonzero(present.any(axis=0)), np.flatnonzero(present.any(axis=1))
        assert x[columns[0]] == pytest.approx(39., abs=1)
        assert x[columns[-1]] == pytest.approx(153., abs=1)
        assert ys[lines[0]] == pytest.approx(12., abs=1)
        assert ys[lines[-1]] == pytest.approx(103.2, abs=1)

    def test_hull_side_is_nearest_and_curves_under_toward_the_keel(self):
        # Midships, the hull is widest near the deck and curves under toward the keel.
        z = np.array([depth_at([96.], y)[0] for y in np.arange(78, 102, .5)])
        assert z.max() > .75 * DEPTH_SCALE
        widest = int(np.argmax(z))
        assert np.all(np.diff(z[widest:]) <= 1e-9)
        # At least 0.1 of depth, about 4 mm of the model's half-width.
        assert z[-1] < z.max() - .1

    def test_boat_stands_in_front_of_the_background_within_the_ray_limit(self):
        assert DEPTH_SCALE <= SETTINGS.depth_limit
        for panel_row in SAMPLE_ROWS:
            row = scene().limited_row((panel_row - 4 + .5) * .96)
            assert len(row) == round(SETTINGS.field_mm / SETTINGS.grid_mm)
            assert row.min() >= 0, f'row {panel_row}'
            assert row.max() <= DEPTH_SCALE + 1e-9, f'row {panel_row}'


class TestSolvedRows:
    @pytest.mark.parametrize('index', (15, 31, 46, 62, 78, 93, 104))
    def test_rows_through_the_boat_are_printable(self, index):
        row = solved(index)
        assert min(b - a for a, b, _ in row.intervals) >= 1 - 1e-9

    def test_depth_direction(self):
        # Picture row 83 (y = 80.16 mm) crosses the hull side midships, at depth
        # about 0.8. By default that pairs at 63.36 x (1 - 0.8/3) / (2 - 0.8/3),
        # about 26.8 mm, nearer than the 31.68 mm background. The opposite
        # depth pairs it at about 35.4 mm, farther.
        near = separations_near(solved(83), 90, 100)
        assert float(np.median(near)) < 28.5
        far = separations_near(solved(83, True), 90, 100)
        assert float(np.median(far)) > 34.5

    @pytest.mark.parametrize('panel_row', SAMPLE_ROWS)
    def test_separations_follow_the_depth(self, panel_row):
        row = solved(panel_row - 4)
        left, right = row.pairs[:, 0], row.pairs[:, 1]
        middle = (left + right) / 2
        y = (panel_row - 4 + .5) * .96
        z = depth_at(middle, y)
        # A pair's midpoint can sit half a grid step off the cell the solver
        # used, so only pairs within one step of a depth edge are skipped.
        steady = np.abs(depth_at(middle - .02, y) - depth_at(middle + .02, y)) < 1e-3
        assert np.count_nonzero(steady) > .9 * len(steady)
        ideal = EYE_MM * (1 - z / 3) / (2 - z / 3)
        assert np.abs(right - left - ideal)[steady].max() <= .02


@pytest.fixture(scope='module')
def built(build_print) -> Path:
    return build_print('benchy-model')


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
