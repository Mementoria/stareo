"""The hand-drawn Benchy: tone recipes, depth direction, stereo pairs, layer stacks and the Bambu project."""
from __future__ import annotations

import json

import numpy as np
import pytest
from print_checks import (check_layer_stacks, check_rows_tile_the_panel, level_at, load_rows, project_parts,
                          project_settings, read_meshes)

from stareo import benchy_drawn
from stareo.intervals import FAR, spacing
from stareo.panel import FIELD_W, FRAME_MM, PICTURE_ROWS, picture_y
from stareo.recipes import RECIPES, WHITE, WHITE_RECIPE, stack

# Sample centers across the field, in field coordinates, for the stereo-pair checks.
SAMPLES = np.linspace(20, 170, 400)
# Materials on each layer across the panel: green foundation, one color layer
# or a white tint, then white only.
SCHEDULE = [{0}] * 4 + [{1, 4}, {2, 4}, {3, 4}] + [{4}]
NAMES_AND_SLOTS = [('Green', 5), ('Red', 2), ('Orange', 3), ('Yellow', 4), ('White', 1)]


def mismatches(rows, reverse_depth: bool) -> list[int]:
    """For each picture row, how many sampled stereo pairs land on two different levels."""
    depth = benchy_drawn.make_depth()
    counts = []
    for r in PICTURE_ROWS:
        s = spacing(SAMPLES, picture_y(r - PICTURE_ROWS.start), depth, reverse_depth)
        left = level_at(rows[r], SAMPLES - s / 2 + FRAME_MM)
        right = level_at(rows[r], SAMPLES + s / 2 + FRAME_MM)
        counts.append(int(np.sum(left != right)))
    return counts


@pytest.fixture(scope='module')
def opposite(build_print):
    return build_print('benchy-drawn', opposite_depth=True)


@pytest.fixture(scope='module')
def opposite_rows(opposite):
    return load_rows(opposite / 'pattern.json')


class TestRecipes:
    def test_tints_get_at_most_one_white_layer(self):
        assert RECIPES == [(base, white) for base in range(4) for white in (0, 1)] + [(0, 4)]
        for recipe in range(8):
            assert stack(recipe).count(WHITE) <= 1

    def test_white_regions_have_four_white_layers_over_the_green(self):
        assert stack(WHITE_RECIPE) == [0, 0, 0, 0, 4, 4, 4, 4]


class TestDepth:
    def test_the_boat_is_nearer_than_the_background(self):
        depth = benchy_drawn.make_depth()
        x = np.linspace(0, FIELD_W, 801)
        z = depth(x, 60)
        i = int(np.argmax(z))
        assert z[i] > 0
        # Nearer points pair closer together; the reversed spacing pushes them farther apart.
        assert spacing(x[i], 60, depth, False) < FAR
        assert spacing(x[i], 60, depth, True) > FAR

    def test_both_depth_directions_keep_the_eye_mappings_monotonic(self):
        assert benchy_drawn.spacing_gradient(False) < 2
        assert benchy_drawn.spacing_gradient(True) < 2

    def test_the_default_rows_pair_with_the_reversed_spacing(self):
        rows = benchy_drawn.make_rows()
        check_rows_tile_the_panel(rows)
        assert mismatches(rows, True) == [0] * len(PICTURE_ROWS)
        assert sum(mismatches(rows, False)) > 0


@pytest.mark.slow
class TestOppositeDepthPrint:
    def test_rows_tile_the_panel_with_printable_runs(self, opposite_rows):
        check_rows_tile_the_panel(opposite_rows)

    def test_every_sampled_stereo_pair_lands_on_one_level(self, opposite_rows):
        assert mismatches(opposite_rows, False) == [0] * len(PICTURE_ROWS)

    def test_the_recessed_spacing_breaks_pairs(self, opposite_rows):
        assert sum(mismatches(opposite_rows, True)) > 0

    def test_exported_layers_match_each_run(self, opposite, opposite_rows):
        geometry = opposite / 'benchy-drawn-opposite-geometry.3mf'
        assert len(read_meshes(geometry)) == 5
        check_layer_stacks(geometry, opposite_rows, schedule=SCHEDULE)

    def test_bambu_project_parts_use_the_listing_slots(self, opposite):
        project = opposite / 'benchy-drawn-opposite-bambu.3mf'
        (parts,) = project_parts(project)
        assert [(part['name'], int(part['extruder'])) for part in parts] == NAMES_AND_SLOTS
        settings = project_settings(project)
        assert settings['filament_map'] == ['2', '1', '1', '1', '1']
        assert settings['initial_layer_print_height'] == '0.24'

    def test_manifest(self, opposite):
        manifest = json.loads((opposite / 'manifest.json').read_text())
        assert manifest['opposite_depth'] is True
        assert manifest['stereo']['engine'] == 'intervals'
        assert manifest['stereo']['spacing_gradient_max'] == pytest.approx(benchy_drawn.spacing_gradient(True))
        assert manifest['region_width_mm']['minimum'] >= 1
