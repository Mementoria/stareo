"""The depth reference images show the encoded depth, white nearest, in both depth directions."""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

pytestmark = pytest.mark.slow


def gray(folder, name: str = 'depth-reference.png') -> np.ndarray:
    return np.asarray(Image.open(folder / name), dtype=int)


@pytest.mark.parametrize('design', ['spiral', 'benchy-model', 'benchy-drawn', 'nozzle'])
def test_the_opposite_depth_inverts_the_image(design, build_print):
    default, opposite = gray(build_print(design)), gray(build_print(design, True))
    assert default.shape == opposite.shape
    # The background sits at depth 0, mid-gray.
    assert default[0, 0] == opposite[0, 0] == 128
    assert np.abs(default + opposite - 255).max() <= 1


# Whether each build's boat stands out in front of the background.
BOATS = [('benchy-model', False, True), ('benchy-model', True, False),
         ('benchy-drawn', False, False), ('benchy-drawn', True, True)]


@pytest.mark.parametrize('design, opposite_depth, stands_out', BOATS)
def test_a_boat_in_front_is_brighter_than_the_background(design, opposite_depth, stands_out, build_print):
    image = gray(build_print(design, opposite_depth))
    background = image[0, 0]
    if stands_out:
        assert image.min() == background < image.max()
    else:
        assert image.max() == background > image.min()


def test_the_spiral_outer_end_is_nearest_by_default(build_print):
    image = gray(build_print('spiral'))
    assert image.max() == 255 and image.min() == 0


@pytest.mark.parametrize('reversed_depth', [False, True], ids=['smooth', 'reversed'])
def test_the_sphere_cap_is_white_and_the_bowl_dark(reversed_depth, build_print):
    image = gray(build_print('sphere', reversed_depth), 'hidden-depth.png')
    center, corner = image[image.shape[0] // 2, image.shape[1] // 2], image[0, 0]
    assert (center, corner) == ((0, 255) if reversed_depth else (255, 0))
