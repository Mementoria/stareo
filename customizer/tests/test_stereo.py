"""The customizer's stereo construction, checked on its own echo data.

Pairs follow the symmetric construction of Thimbleby, Inglis and Witten
(1994): both copies of every pair that both eyes can see must share a tone.
The customizer echoes the pairs it links, and matched_pairs checks that they
are exactly the pairs the Python reference's solver finds.
"""
from __future__ import annotations

import numpy as np
from scad import (GENTLE_PARAMS, NINE_TONE_PARAMS, SMALL, SMOOTH_R_PARAMS, echo, eye_cells,
                  hole_audit, matched_pairs, mesh_metrics, prefetch, render, separation)
from scipy.ndimage import binary_fill_holes, label

NINE_OFF = {**NINE_TONE_PARAMS, 'Match_Filter': 'Off'}
NINE_ON = {**NINE_TONE_PARAMS, 'Match_Filter': 'On'}
STROKES = [{'Stroke_Width': width, 'R_Leg_Style': 'Smooth'} for width in (100, 160, 180)]


@prefetch(echo(NINE_OFF), echo(NINE_ON))
def test_experimental_filter_preserves_pairs_and_reduces_point_collisions(customizer):
    # These point statistics passed even when a viewer found the result
    # blurrier. They document the experiment, not a perceptual improvement.
    before, after = customizer.data(NINE_OFF), customizer.data(NINE_ON)
    np.testing.assert_array_equal(before['mask'], after['mask'])
    old, new = hole_audit(before), hole_audit(after)
    assert len(old) == 4
    assert old[2]['false_raised_exact_matches'] > 0, 'Reproduce the R-hole artifact.'
    assert sum(h['false_raised_exact_matches'] for h in new) == 0
    old_cost = sum(h['mean_similarity_penalty'] * h['sampled_positions'] for h in old)
    new_cost = sum(h['mean_similarity_penalty'] * h['sampled_positions'] for h in new)
    assert new_cost < old_cost * .1
    assert set(np.unique(after['pattern'])) == set(range(9))
    assert eye_cells(after) == 66
    matched_pairs(after)


@prefetch(echo(), echo({'Match_Filter': 'Off'}), echo(NINE_OFF), echo(GENTLE_PARAMS))
def test_filter_defaults_off_and_gentle_depth_exposes_more_of_the_R(customizer):
    assert customizer.data()['depth'] == .3, 'The default depth strength is 0.3.'
    np.testing.assert_array_equal(customizer.data()['pattern'],
                                  customizer.data({'Match_Filter': 'Off'})['pattern'])
    before, gentle = customizer.data(NINE_OFF), customizer.data(GENTLE_PARAMS)
    np.testing.assert_array_equal(before['mask'] != 0, gentle['mask'] != 0)
    assert gentle['depth'] > 0, 'The comparison must keep raised lettering.'
    old_r, new_r = hole_audit(before)[2], hole_audit(gentle)[2]
    assert old_r['sampled_positions'] == 84
    assert old_r['binocularly_visible_background_positions'] == 42
    assert new_r['binocularly_visible_background_positions'] == 70
    assert set(np.unique(gentle['pattern'])) == set(range(9))
    matched_pairs(gentle)


@prefetch(echo(GENTLE_PARAMS), echo(SMOOTH_R_PARAMS), *map(echo, STROKES),
          render({'R_Leg_Style': 'Smooth'}))
def test_smooth_r_leg_preserves_counter_and_has_gradual_side_edges(customizer):
    before, after = customizer.data(GENTLE_PARAMS), customizer.data(SMOOTH_R_PARAMS)
    changed = before['mask'] != after['mask']
    assert changed.sum() > 0
    allowed = np.zeros(changed.shape, dtype=bool)
    allowed[85:100, 94:114] = True  # Only the descending leg, below the bowl.
    assert not np.any(changed & ~allowed)
    np.testing.assert_array_equal(before['pattern'][:85], after['pattern'][:85])
    np.testing.assert_array_equal(before['pattern'][100:], after['pattern'][100:])
    old_holes, new_holes = hole_audit(before), hole_audit(after)
    assert old_holes[2] == new_holes[2], "Keep the R's opening and its texture."
    # Regenerating the leg's rows can recolor groups passing through other
    # letters; their hole geometry and visibility, not their noise, must stay fixed.
    for old, new in zip(old_holes, new_holes, strict=True):
        for key in ('bounds_yx', 'sampled_positions', 'binocularly_visible_background_positions'):
            assert old[key] == new[key]
    for data, max_step in ((before, 5), (after, 1)):
        edges = []
        for row in data['mask'][85:100, 94:114]:
            xs = np.flatnonzero(row)
            assert len(xs) >= 7, 'Keep a substantial solid leg.'
            assert len(xs) == xs[-1] - xs[0] + 1
            edges.append([xs[0], xs[-1]])
        assert np.max(np.abs(np.diff(edges, axis=0))) == max_step
    matched_pairs(after)
    for params in STROKES:
        ink = customizer.data(params)['mask'] != 0
        assert label(ink, np.ones((3, 3)))[1] == 10
        assert label(binary_fill_holes(ink) & ~ink)[1] == 4
    assert mesh_metrics(customizer.stl({'R_Leg_Style': 'Smooth'}))['bad_edges'] == 0


@prefetch(echo({'Depth_Polarity': 'Inset'}), echo({'Depth_Polarity': 'Raised'}),
          echo(NINE_OFF), echo(SMALL))
def test_all_visible_pairs_share_a_recipe_in_both_depth_directions(customizer):
    # matched_pairs also checks that the customizer's _pairs, as it echoes
    # them, links exactly the pairs of stareo.solver.visible_pairs.
    for params in (NINE_OFF, SMALL):
        assert matched_pairs(customizer.data(params)) > 0, params
    for polarity in ('Inset', 'Raised'):
        data = customizer.data({'Depth_Polarity': polarity})
        assert data['depth'] == (-.3 if polarity == 'Inset' else .3)
        assert eye_cells(data) == 66
        assert matched_pairs(data) > 10000
    assert eye_cells(customizer.data(SMALL)) == 40


@prefetch(echo(), echo({'Depth_Polarity': 'Inset'}), echo({'Depth_Polarity': 'Raised'}))
def test_an_independent_matcher_recovers_foreground_and_background_spacing(customizer):
    assert customizer.data()['depth'] > 0, 'The default message must project forward.'
    for polarity in ('Inset', 'Raised'):
        data = customizer.data({'Depth_Polarity': polarity})
        image, mask = data['pattern'], data['mask']
        far = round(data['repeat_mm'] / data['pixel_mm'])
        z = data['depth']
        near = separation(z, 2 * far)
        for target, expected in ((0, far), (z, near)):
            scores = {}
            # Stay away from horizontal occlusion edges. Stereo visibility
            # depends on horizontal distance, not the vertical stroke width.
            centers = [(y, x) for y in range(2, len(mask) - 2)
                       for x in range(far, mask.shape[1] - far)
                       if np.all(mask[y - 1:y + 2, x - 5:x + 6] == target)]
            assert len(centers) > 100
            for spacing in range(far - 7, far + 7):
                matches = []
                for y, x in centers:
                    left = x - (spacing + (spacing % 2) * (y % 2)) // 2
                    matches.append(image[y, left] == image[y, left + spacing])
                scores[spacing] = np.mean(matches)
            assert max(scores, key=scores.get) == expected, (polarity, target)
            assert scores[expected] > .96


@prefetch(echo(), echo({'Pattern_Seed': 1317}), echo(run=1),
          echo({'Pattern': 'Horizontal flecks'}), echo({'Pattern': 'Vertical weave'}))
def test_pattern_modes_preserve_stereo_and_seed_changes_only_texture(customizer):
    base, other = customizer.data(), customizer.data({'Pattern_Seed': 1317})
    np.testing.assert_array_equal(base['mask'], other['mask'])
    assert np.mean(base['pattern'] != other['pattern']) > .4
    np.testing.assert_array_equal(base['pattern'], customizer.data(run=1)['pattern'])
    for pattern in ('Horizontal flecks', 'Vertical weave'):
        matched_pairs(customizer.data({'Pattern': pattern}))
