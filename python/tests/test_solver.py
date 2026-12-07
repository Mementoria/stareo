"""The exact-separation row solver: pairs, printable runs, texture, validation and occlusion."""
from __future__ import annotations

import numpy as np
import pytest
from print_checks import level_at
from reference_pairs import separation, stereo_pairs

from stareo.solver import RowSettings, grid_centers, linked_groups, solve_row, visible_pairs
from stareo.spiral import raster_depth

# A 0.04 mm grid divides the 192 mm field, the 63.36 mm eye separation and
# half of it, so flat-depth separations come out as exact numbers. The prints
# use 0.02 mm; the coarser grid keeps these tests quick.
FAST = RowSettings(grid_mm=.04)
CELLS = 4800

# Background with three flat slabs as (start_mm, end_mm, depth): one near,
# one far and one halfway. Each row then holds six hard depth edges.
SLABS = [(40, 52, 1.), (100, 125, -1.), (150, 158, .5)]


def slab_depth(settings: RowSettings = FAST) -> np.ndarray:
    x = grid_centers(settings)
    depth = np.zeros_like(x)
    for start, end, z in SLABS:
        depth[(x >= start) & (x < end)] = z
    return depth


def run_widths(intervals) -> list[float]:
    return [end - start for start, end, _ in intervals]


def test_grid_centers_sit_in_the_middle_of_each_cell():
    centers = grid_centers(FAST)
    assert len(centers) == CELLS
    assert centers[0] == pytest.approx(.02)
    assert centers[-1] == pytest.approx(191.98)
    np.testing.assert_allclose(np.diff(centers), .04)


class TestFlatDepth:
    def test_pairs_are_half_the_eye_separation_apart(self):
        row = solve_row(np.zeros(CELLS), 0, np.random.default_rng(1), FAST)
        separations = row.pairs[:, 1] - row.pairs[:, 0]
        # A pair spans 792 cells, so every center but the outer 792 has both partners.
        assert len(separations) == CELLS - 792
        np.testing.assert_allclose(separations, 31.68, atol=1e-9)
        np.testing.assert_array_equal(level_at(row.intervals, row.pairs[:, 0]),
                                      level_at(row.intervals, row.pairs[:, 1]))

    def test_runs_tile_the_field_with_palette_levels(self):
        row = solve_row(np.zeros(CELLS), 0, np.random.default_rng(2), FAST)
        assert row.intervals[0][0] == pytest.approx(0)
        assert row.intervals[-1][1] == pytest.approx(192)
        for (_, end, _), (start, _, _) in zip(row.intervals, row.intervals[1:]):
            assert end == pytest.approx(start)
        for start, end, level in row.intervals:
            assert end > start
            assert level in range(9)


def test_ramp_separations_follow_the_depth_to_one_grid_step():
    x = grid_centers(FAST)
    row = solve_row(-1 + 2 * x / 192, 0, np.random.default_rng(3), FAST)
    left, right = row.pairs[:, 0], row.pairs[:, 1]
    z = -1 + 2 * (left + right) / 2 / 192
    # The Thimbleby, Inglis and Witten separation, with a depth-of-field ratio of 1/3.
    ideal = 63.36 * (1 - z / 3) / (2 - z / 3)
    assert np.abs(right - left - ideal).max() <= .04
    # Separations run from about 36.21 mm down to 25.34 mm. On the 0.04 mm grid
    # that is about 272 distinct values; whole 0.8 mm cells would give 14.
    assert len(np.unique(np.round(right - left, 6))) > 200


class TestPrintableRuns:
    def test_runs_stay_printable_across_depth_edges(self):
        depth = slab_depth()
        for seed in range(10):
            row = solve_row(depth, seed, np.random.default_rng(seed), FAST)
            assert min(run_widths(row.intervals)) >= 1 - 1e-9, f'seed {seed}'
            np.testing.assert_array_equal(level_at(row.intervals, row.pairs[:, 0]),
                                          level_at(row.intervals, row.pairs[:, 1]),
                                          err_msg=f'seed {seed}')

    def test_minimum_holds_when_it_is_not_a_whole_number_of_cells(self):
        # 1 mm is 33.3 cells of 0.03 mm. Rounding down to 33 cells would let 0.99 mm runs through.
        coarse = RowSettings(grid_mm=.03)
        depth = slab_depth(coarse)
        for seed in range(20):
            row = solve_row(depth, seed, np.random.default_rng(seed), coarse)
            assert min(run_widths(row.intervals)) >= 1 - 1e-9, f'seed {seed}'

    def test_a_row_it_cannot_repair_raises_instead_of_keeping_thin_runs(self):
        depth = slab_depth()
        one_attempt = RowSettings(grid_mm=.04, attempts=1)
        raised = 0
        for seed in range(20):
            try:
                row = solve_row(depth, seed, np.random.default_rng(seed), one_attempt)
            except RuntimeError:
                raised += 1
                continue
            assert min(run_widths(row.intervals)) >= 1 - 1e-9, f'seed {seed}'
        # A single attempt sometimes leaves a thin run behind, so some rows must raise.
        assert raised > 0


class TestTexture:
    def test_flat_runs_follow_the_seed_run_lengths(self):
        widths = []
        for seed in range(5):
            row = solve_row(np.zeros(CELLS), seed, np.random.default_rng(seed), FAST)
            widths += run_widths(row.intervals)
        # Seed runs are drawn evenly from 1.6 to 2.8 mm. A merged thin run adds less than 1 mm.
        assert float(np.mean(widths)) == pytest.approx(2.2, abs=.1)
        assert max(widths) < 3.8

    def test_every_palette_level_is_used_about_equally(self):
        # Left of the last 31.68 mm repeat, runs are copies, so count only the fresh runs.
        levels = []
        for seed in range(40):
            row = solve_row(np.zeros(CELLS), seed, np.random.default_rng(seed), FAST)
            levels += [level for start, _, level in row.intervals if start >= 192 - 31.68]
        counts = np.bincount(levels, minlength=9)
        # About 14 fresh runs in each of 40 rows, over nine levels, is about 62 per level.
        assert len(counts) == 9
        assert counts.min() > 35
        assert counts.max() < 90

    def test_repairs_do_not_grow_wide_patches_at_depth_edges(self):
        depth = slab_depth()
        for seed in range(10):
            row = solve_row(depth, seed, np.random.default_rng(seed), FAST)
            assert max(run_widths(row.intervals)) <= 3 * 2.8, f'seed {seed}'

    def test_the_random_generator_alone_decides_the_texture(self):
        depth = slab_depth()
        first = solve_row(depth, 3, np.random.default_rng(11), FAST).intervals
        again = solve_row(depth, 3, np.random.default_rng(11), FAST).intervals
        other = solve_row(depth, 3, np.random.default_rng(12), FAST).intervals
        assert first == again
        assert first != other


class TestValidation:
    def test_refuses_a_row_that_does_not_span_the_field(self):
        with pytest.raises(ValueError):
            solve_row(np.zeros(CELLS - 1), 0, np.random.default_rng(0), FAST)

    def test_refuses_depth_nearer_than_the_ray_test_limit(self):
        depth = np.zeros(CELLS)
        depth[100] = 1.2
        with pytest.raises(ValueError):
            solve_row(depth, 0, np.random.default_rng(0), FAST)

    def test_refuses_missing_depth(self):
        depth = np.zeros(CELLS)
        depth[100] = np.nan
        with pytest.raises(ValueError):
            solve_row(depth, 0, np.random.default_rng(0), FAST)

    @pytest.mark.parametrize('bad', [
        {'grid_mm': .07},
        {'min_run_mm': 2.},
        {'seed_run_mm': (2.8, 1.6)},
        {'attempts': 0},
        {'palette_size': 1},
        {'depth_limit': 3.},
    ], ids=lambda bad: next(iter(bad)))
    def test_refuses_settings_that_cannot_describe_a_printable_field(self, bad):
        with pytest.raises(ValueError):
            RowSettings(**bad)


class TestLinkedGroups:
    def test_both_cells_of_every_pair_share_a_group(self):
        depth = slab_depth()
        pairs = visible_pairs(depth, 0, FAST.eye_mm / FAST.grid_mm, FAST.depth_limit)
        groups = linked_groups(pairs, CELLS)
        np.testing.assert_array_equal(groups[pairs[:, 1]], groups[pairs[:, 2]])

    def test_each_group_is_labeled_by_its_rightmost_cell(self):
        depth = slab_depth()
        pairs = visible_pairs(depth, 1, FAST.eye_mm / FAST.grid_mm, FAST.depth_limit)
        groups = linked_groups(pairs, CELLS)
        cells = np.arange(CELLS)
        assert (groups >= cells).all()
        np.testing.assert_array_equal(groups[groups], groups)
        for label in np.unique(groups):
            assert cells[groups == label].max() == label

    def test_cells_in_no_pair_stay_alone(self):
        pairs = np.array([[5, 3, 7]])
        np.testing.assert_array_equal(linked_groups(pairs, 10), [0, 1, 2, 7, 4, 5, 6, 7, 8, 9])


def spiral_depth_as_8_bit_gray() -> np.ndarray:
    """The spiral's depth raster after a round trip through 8-bit gray.

    Gray 128 stands for depth 0, 255 for +1 and 0 for -1. Decoding then maps
    gray g to 2g/255 - 1, so the background comes back as 1/255.
    """
    depth = raster_depth(240, 110, .8, .96)
    gray = np.where(depth >= 0, 128 + 127 * depth, 128 + 128 * depth)
    gray = np.rint(np.clip(gray, 0, 255)).astype(np.uint8).astype(np.float64)
    return np.round(2 * gray / 255 - 1, 6)


def test_hidden_pairs_match_the_loop_based_reference_on_whole_cells():
    depth = spiral_depth_as_8_bit_gray()
    assert depth.shape == (110, 240)
    expected = stereo_pairs(depth.tolist(), 80, 1.)
    in_bounds = hidden = 0
    for y, row in enumerate(depth):
        actual = [tuple(pair) for pair in visible_pairs(row, y, 80, 1.).tolist()]
        assert actual == expected[y], f'row {y}'
        fits = 0
        for x, z in enumerate(row.tolist()):
            s = separation(z, 80)
            left = x - (s + (s % 2) * (y % 2)) // 2
            fits += left >= 0 and left + s < 240
        in_bounds += fits
        hidden += fits - len(actual)
    # The comparison only tests the ray test if the spiral's edges hide some pairs.
    assert hidden > 0
    assert hidden < in_bounds
