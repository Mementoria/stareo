"""The hand-drawn Benchy: a simplified side view drawn as flat shapes with guessed depths.

The drawing is a simplified side view of #3DBenchy by Creative Tools
(https://www.3dbenchy.com/, CC0), drawn as about a dozen flat shapes. The
interval-propagation engine in `stareo.intervals` needs both eye mappings to
stay monotonic, so the drawing is blurred by 1.4 mm and its depth scaled to
0.45. By default the boat looks recessed; the opposite-depth version makes it
stand out from the background and is the base of the Sunset Benchy.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

from .intervals import spacing, texture_row
from .panel import ROW_MM, frame_rows, picture_y
from .prints import write_print
from .recipes import RECIPES, WHITE_RECIPE

SEED = 92303
STEP_MM = .24
BLUR_MM = 1.4
DEPTH_SCALE = .45
# Hull outline in a 60 x 48 reference box: along the sheer from the stern
# (0, 16) to the bow (60, 24), then back along the keel.
HULL = [(0, 16), (15, 15), (35, 16), (49, 19), (60, 24), (59, 18), (57, 13),
        (53, 7), (48, 3), (42, 0), (12, 0), (7, 2), (3, 7), (1, 12)]


def relief(step: float = STEP_MM) -> np.ndarray:
    """The unsoftened drawing as depth 0-1 on a `step` mm grid over the field."""
    canvas = Image.new('L', (round(192 / step) + 1, round(115.2 / step) + 1))
    draw = ImageDraw.Draw(canvas)
    scale = 1.6

    def xy(p):
        x, z = p
        return ((48 + x * scale) / step, (96 - z * scale) / step)

    def polygon(points, tone):
        draw.polygon([xy(p) for p in points], fill=tone)

    def rect(x0, z0, x1, z1, tone):
        draw.rectangle((*xy((x0, z1)), *xy((x1, z0))), fill=tone)

    def ellipse(x0, z0, x1, z1, tone):
        draw.ellipse((*xy((x0, z1)), *xy((x1, z0))), fill=tone)

    # Curved hull, high bow, aft cargo box and cabin.
    polygon(HULL, 185)
    polygon([(2, 16), (16, 15), (36, 16), (49, 19), (60, 24), (59, 21), (49, 17),
             (35, 14), (16, 13), (2, 14)], 225)
    rect(4, 16, 14, 22, 155)
    rect(17, 16, 40, 38, 165)
    polygon([(14, 38), (42, 36), (44, 39), (15, 42)], 225)
    rect(31, 41, 37, 47, 180)
    rect(30, 46, 38, 48, 225)
    # Arched cabin doorway, front window and bow hawsepipe.
    ellipse(22, 24, 31, 35, 0)
    rect(22, 15, 31, 29.5, 0)
    rect(34, 25, 38, 33, 30)
    ellipse(48, 13, 53, 18, 45)
    field = np.asarray(canvas, dtype=float) / 255
    # A gentle sideways curve across the hull.
    xx = np.arange(canvas.width)
    hull = np.asarray(canvas) == 185
    return field + np.where(hull, .10 * np.sin(np.clip((xx * step - 52) / 88, 0, 1) * np.pi), 0)


def depth_field() -> np.ndarray:
    """The drawing blurred and made shallow, so both eye mappings stay monotonic."""
    return np.clip(DEPTH_SCALE * gaussian_filter(relief(STEP_MM), sigma=BLUR_MM / STEP_MM), 0, 1)


def make_depth():
    """Depth at field coordinates (x array, y), from the blurred drawing."""
    field = depth_field()
    xs = np.arange(801) * STEP_MM

    def query(x, y):
        return np.interp(x, xs, field[min(480, max(0, int(round(y / STEP_MM))))], left=0, right=0)
    return query


def make_rows(opposite_depth: bool = False, seed: int = SEED):
    """Panel rows for the drawn Benchy; the opposite depth makes the boat stand out."""
    depth = make_depth()
    reverse_depth = not opposite_depth
    rng = np.random.default_rng(seed)
    picture = [texture_row(picture_y(index), rng, depth, reverse_depth, palette_size=len(RECIPES),
                           seed_count=14, min_width=1.)[0]
               for index in range(120)]
    return frame_rows(picture, WHITE_RECIPE)


def spacing_gradient(opposite_depth: bool) -> float:
    """The steepest change of stereo separation per mm along any row; under 2 stays monotonic."""
    depth = make_depth()
    x = np.linspace(0, 192, 1921)
    return max(float(np.max(np.abs(np.diff(spacing(x, picture_y(index), depth, not opposite_depth)) / .1)))
               for index in range(120))


def write(out: Path, opposite_depth: bool = False) -> dict:
    """Write the drawn Benchy's print files into `out`."""
    gradient = spacing_gradient(opposite_depth)
    if gradient >= 2:
        raise RuntimeError('The depth must keep both eye mappings monotonic '
                           f'(steepest spacing change {gradient:.3f}, must be under 2)')
    rows = make_rows(opposite_depth)
    name = 'benchy-drawn-opposite' if opposite_depth else 'benchy-drawn'
    # The default build sets the boat behind the background, so its depth is negated.
    field = depth_field()
    return write_print(
        out, name, rows, depth_reference=field if opposite_depth else -field,
        preview_name='benchy-preview.png', opposite_depth=opposite_depth,
        subject='Hand-drawn side view of #3DBenchy by Creative Tools (3dbenchy.com, CC0)',
        stereo={'engine': 'intervals', 'seed': SEED, 'row_mm': ROW_MM,
                'spacing_gradient_max': gradient})
