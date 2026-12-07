"""Tone-level recipes: the nine layer stacks, the material boxes built from rows, and preview colors."""
from __future__ import annotations

import re

import pytest
from print_checks import check_layer_stacks

from stareo.panel import HEIGHT, LAYER_MM, ROW_MM, ROWS, WIDTH
from stareo.recipes import (FILAMENTS, FOUNDATION_LAYERS, PREVIEW_MIX, PREVIEW_WHITE, RECIPES, WHITE,
                            WHITE_RECIPE, parts_for, preview_palette, stack)
from stareo.threemf import write_3mf

GREEN, RED, ORANGE, YELLOW = 0, 1, 2, 3
NAMES = ['Green', 'Red', 'Orange', 'Yellow', 'White']

# Material index for each 0.24 mm layer, bottom first, written out by hand.
STACKS = {
    0: [GREEN] * 4,
    1: [GREEN] * 4 + [WHITE],
    2: [GREEN] * 4 + [RED],
    3: [GREEN] * 4 + [RED, WHITE],
    4: [GREEN] * 4 + [RED, ORANGE],
    5: [GREEN] * 4 + [RED, ORANGE, WHITE],
    6: [GREEN] * 4 + [RED, ORANGE, YELLOW],
    7: [GREEN] * 4 + [RED, ORANGE, YELLOW, WHITE],
    8: [GREEN] * 4 + [WHITE] * 4,
}
# The materials each layer holds across all nine levels: three color changes,
# with white on every layer above the foundation.
LAYER_SCHEDULE = [{GREEN}] * 4 + [{RED, WHITE}, {ORANGE, WHITE}, {YELLOW, WHITE}, {WHITE}]


def by_name(parts) -> dict[str, list]:
    return {name: boxes for name, _, boxes in parts}


def one_row(runs, width: float = 4.):
    """Parts for a panel of a single 0.96 mm row."""
    return by_name(parts_for([runs], width, ROW_MM, ROW_MM))


class TestRecipes:
    def test_four_bases_plain_or_with_one_white_layer_then_white(self):
        assert RECIPES == [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1), (3, 0), (3, 1), (0, 4)]

    def test_the_white_recipe_is_the_last_level(self):
        assert WHITE_RECIPE == len(RECIPES) - 1 == 8
        assert RECIPES[WHITE_RECIPE] == (GREEN, 4)

    def test_the_five_filaments_in_material_order(self):
        assert [name for name, _ in FILAMENTS] == NAMES
        assert FILAMENTS[WHITE][0] == 'White'
        for name, color in FILAMENTS:
            assert re.fullmatch('#[0-9A-F]{6}', color), name

    @pytest.mark.parametrize('level', range(9))
    def test_stack(self, level):
        assert stack(level) == STACKS[level]

    def test_every_stack_starts_with_the_green_foundation(self):
        assert FOUNDATION_LAYERS == 4
        for level in range(9):
            assert stack(level)[:FOUNDATION_LAYERS] == [GREEN] * FOUNDATION_LAYERS

    def test_tints_have_exactly_one_white_layer_on_top(self):
        for level in (1, 3, 5, 7):
            s = stack(level)
            assert s.count(WHITE) == 1, level
            assert s[-1] == WHITE, level
            assert s[:-1] == stack(level - 1), level

    def test_plain_levels_have_no_white(self):
        for level in (0, 2, 4, 6):
            assert WHITE not in stack(level), level

    def test_the_base_colors_advance_one_layer_each(self):
        for level, (base, _) in enumerate(RECIPES[:8]):
            plain = [m for m in stack(level) if m != WHITE]
            assert plain == [GREEN] * 4 + list(range(1, base + 1)), level

    def test_each_layer_holds_one_color_besides_white(self):
        schedule = [{stack(level)[k] for level in range(9) if len(stack(level)) > k} for k in range(8)]
        assert schedule == LAYER_SCHEDULE

    def test_no_stack_is_taller_than_eight_layers(self):
        assert max(len(stack(level)) for level in range(9)) == 8
        assert len(stack(WHITE_RECIPE)) * LAYER_MM == pytest.approx(1.92)


class TestPartsFor:
    def test_five_parts_named_after_the_filaments_with_their_colors(self):
        parts = parts_for([[(0., 4., 0)]], 4., ROW_MM, ROW_MM)
        assert [(name, color) for name, color, _ in parts] == [(name, color) for name, color in FILAMENTS]

    def test_the_foundation_is_one_slab_under_the_whole_panel(self):
        rows = [[(0., 1., 2), (1., 3., 7), (3., 4., 8)], [(0., 4., 5)]]
        parts = by_name(parts_for(rows, 4., 2 * ROW_MM, ROW_MM))
        assert parts['Green'] == [(0, 0, 0, 4., 2 * ROW_MM, .96)]

    def test_touching_runs_of_the_same_material_merge_into_one_box(self):
        # Red under levels 2 and 3 forms one box; level 3 adds its white layer on top.
        parts = one_row([(0., 1., 2), (1., 2.5, 3), (2.5, 4., 0)])
        assert parts['Red'] == [(0., 0., .96, 2.5, ROW_MM, .24)]
        assert parts['White'] == [(1., 0., 1.2, 1.5, ROW_MM, .24)]
        assert parts['Orange'] == [] and parts['Yellow'] == []

    def test_runs_of_different_levels_merge_where_a_layer_shares_its_material(self):
        parts = one_row([(0., 1., 4), (1., 2., 6), (2., 3., 7), (3., 4., 0)])
        assert parts['Red'] == [(0., 0., .96, 3., ROW_MM, .24)]
        assert parts['Orange'] == [(0., 0., 1.2, 3., ROW_MM, .24)]
        assert parts['Yellow'] == [(1., 0., 1.44, 2., ROW_MM, .24)]
        assert parts['White'] == [(2., 0., 1.68, 1., ROW_MM, .24)]

    def test_a_white_pixel_merges_with_a_touching_tint_on_the_first_white_layer(self):
        parts = one_row([(0., 1., 8), (1., 2., 1), (2., 4., 0)])
        assert parts['White'] == [(0., 0., .96, 2., ROW_MM, .24), (0., 0., 1.2, 1., ROW_MM, .24),
                                  (0., 0., 1.44, 1., ROW_MM, .24), (0., 0., 1.68, 1., ROW_MM, .24)]

    def test_runs_split_by_another_material_stay_separate(self):
        parts = one_row([(0., 1., 2), (1., 2., 0), (2., 3., 2), (3., 4., 0)])
        assert parts['Red'] == [(0., 0., .96, 1., ROW_MM, .24), (2., 0., .96, 1., ROW_MM, .24)]

    def test_runs_that_touch_up_to_float_noise_still_merge(self):
        parts = one_row([(0., .1 + .2, 2), (.3, 1., 3), (1., 4., 0)])
        assert parts['Red'] == [(0., 0., .96, 1., ROW_MM, .24)]

    def test_rows_never_merge_and_row_0_is_the_top(self):
        rows = [[(0., 2., 2)], [(0., 2., 2)], [(0., 2., 0)]]
        parts = by_name(parts_for(rows, 2., 3 * ROW_MM, ROW_MM))
        assert parts['Red'] == [(0., 1.92, .96, 2., ROW_MM, .24), (0., .96, .96, 2., ROW_MM, .24)]

    def test_boxes_sit_on_the_layer_grid(self):
        rows = [[(round(WIDTH * i / 9, 5), round(WIDTH * (i + 1) / 9, 5), (r + i) % 9) for i in range(9)]
                for r in range(12)]
        parts = parts_for(rows, WIDTH, 12 * ROW_MM, ROW_MM)
        for name, _, boxes in parts:
            for x, y, z, w, h, d in boxes:
                assert round(z / LAYER_MM) * LAYER_MM == pytest.approx(z, abs=1e-9), name
                assert d == (.96 if name == 'Green' else .24), name
                assert z in ((0,) if name == 'Green' else (.96, 1.2, 1.44, 1.68)), name
                for value in (x, y, w):
                    assert round(value, 5) == value, name

    def test_colors_override_the_display_colors_only(self):
        rows = [[(0., 1., 7), (1., 2., 8), (2., 4., 3)]]
        colors = ['#000001', '#000002', '#000003', '#000004', '#000005']
        custom = parts_for(rows, 4., ROW_MM, ROW_MM, colors)
        default = parts_for(rows, 4., ROW_MM, ROW_MM)
        assert [(name, color) for name, color, _ in custom] == list(zip(NAMES, colors))
        assert [boxes for _, _, boxes in custom] == [boxes for _, _, boxes in default]

    def test_a_whole_panel_rebuilds_every_run_stack(self, tmp_path):
        """All nine levels across every row: the exported boxes hold each run's stack and nothing else."""
        rows = [[(round(WIDTH * i / 9, 5), round(WIDTH * (i + 1) / 9, 5), (r + i) % 9) for i in range(9)]
                for r in range(ROWS)]
        geometry = tmp_path / 'levels.3mf'
        write_3mf(geometry, parts_for(rows, WIDTH, HEIGHT, ROW_MM))
        check_layer_stacks(geometry, rows, schedule=LAYER_SCHEDULE)


class TestPreviewPalette:
    def test_mix_amounts(self):
        assert PREVIEW_MIX == {0: 0, 1: .38, 4: 1}
        assert tuple(PREVIEW_WHITE) == (246, 246, 240)

    def test_default_palette(self):
        assert preview_palette() == [
            (63, 142, 67), (132, 181, 132),
            (193, 46, 31), (213, 122, 110),
            (255, 144, 22), (251, 182, 104),
            (244, 238, 42), (244, 241, 117),
            (246, 246, 240),
        ]

    def test_plain_levels_keep_their_base_color(self):
        palette = preview_palette()
        for level, (base, white) in enumerate(RECIPES[:8]):
            if white == 0:
                color = FILAMENTS[base][1]
                assert palette[level] == tuple(int(color[i:i + 2], 16) for i in (1, 3, 5)), level

    def test_tints_go_38_percent_toward_white_and_white_goes_all_the_way(self):
        black = ['#000000'] * 5
        tint = (93, 93, 91)   # 0.38 of (246, 246, 240), rounded down
        assert preview_palette(black) == [(0, 0, 0), tint] * 4 + [(246, 246, 240)]

    def test_colors_replace_the_filament_colors(self):
        palette = preview_palette(['#000000', '#FF0000', '#00FF00', '#0000FF', '#123456'])
        assert palette == [(0, 0, 0), (93, 93, 91), (255, 0, 0), (251, 93, 91), (0, 255, 0),
                           (93, 251, 91), (0, 0, 255), (93, 93, 249), (246, 246, 240)]

    def test_entries_are_plain_integer_triples(self):
        for color in preview_palette():
            assert len(color) == 3
            assert all(type(v) is int and 0 <= v <= 255 for v in color)
