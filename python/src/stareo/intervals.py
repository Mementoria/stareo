"""The interval-propagation texture engine, used by the sphere and the hand-drawn Benchy.

This engine came before the exact-separation solver in `stareo.solver`. It
draws a row of random-width texture intervals across one background repeat,
then maps every boundary to its stereo partner with no rounding to cells, and
repeats until the row is full. It has no occlusion test, so the depth must
keep both eye mappings monotonic: smooth, gentle shapes such as a spherical
cap or a blurred, shallow drawing. The sphere and the hand-drawn Benchy (and
so the Sunset Benchy) were printed with it.

Depth functions take field coordinates (x, y) in mm and return depth in
eye-depth units (see `stareo.solver.RowSettings`), 0 at the background and
positive toward the viewer.
"""
from __future__ import annotations

from collections.abc import Callable

import numpy as np

from .panel import EYE_MM, FIELD_W

DepthFn = Callable[[np.ndarray, float], np.ndarray]
FAR = EYE_MM / 2


def spacing(x, y, depth_fn: DepthFn, reverse_depth: bool = False):
    """Stereo separation at (x, y): Thimbleby, Inglis and Witten with a depth-of-field ratio of 1/3.

    `reverse_depth` swaps near and far, so a bulge becomes a hollow.
    """
    z = depth_fn(x, y)
    if reverse_depth:
        z = -z
    return EYE_MM * (1 - z / 3) / (2 - z / 3)


def partner(left: float, y: float, depth_fn: DepthFn, reverse_depth: bool = False) -> float:
    """Solve right - left = spacing((left + right) / 2, y) by bisection, with no cell rounding."""
    lo, hi = ((left + FAR, left + EYE_MM * 4 / 7) if reverse_depth
              else (left + EYE_MM * .4, left + FAR))
    for _ in range(45):
        right = (lo + hi) / 2
        if right - left > spacing((left + right) / 2, y, depth_fn, reverse_depth):
            hi = right
        else:
            lo = right
    return (lo + hi) / 2


def texture_row(y: float, rng: np.random.Generator, depth_fn: DepthFn,
                reverse_depth: bool = False, palette_size: int = 5,
                seed_count: int = 22, min_width: float = .6):
    """Propagate a variable-width seed through the stereo mapping.

    Returns the row's (start, end, level) intervals across the field and the
    (left, right) boundary links. Seeds whose propagated copies would shrink
    below `min_width` are redrawn, up to 100 times.
    """
    for _ in range(100):
        widths = rng.uniform(1.1, 1.6, seed_count)
        widths *= FAR / widths.sum()
        boundaries = np.r_[0., np.cumsum(widths)]
        levels = rng.integers(0, palette_size, len(widths))
        for i in range(1, len(levels)):
            if levels[i] == levels[i - 1]:
                levels[i] = (levels[i] + int(rng.integers(1, palette_size))) % palette_size
        if levels[-1] == levels[0]:
            levels[-1] = next(n for n in range(palette_size) if n not in (levels[0], levels[-2]))
        intervals, links = [], []
        minimum = float('inf')
        while boundaries[0] < FIELD_W:
            minimum = min(minimum, float(np.diff(boundaries).min()))
            intervals.extend((float(a), float(min(b, FIELD_W)), int(n))
                             for a, b, n in zip(boundaries[:-1], boundaries[1:], levels)
                             if a < FIELD_W)
            mapped = np.array([partner(x, y, depth_fn, reverse_depth) for x in boundaries])
            links.extend((float(a), float(b)) for a, b in zip(boundaries, mapped) if b < FIELD_W)
            boundaries = mapped
        # A sliver clipped at the field's edge joins the interval before it.
        if len(intervals) > 1 and intervals[-1][1] - intervals[-1][0] < min_width:
            intervals[-2] = (intervals[-2][0], FIELD_W, intervals[-2][2])
            intervals.pop()
        if minimum >= min_width:
            return intervals, links
    raise RuntimeError(f'Could not produce printable features in the row at y = {y:.2f} mm after 100 tries')
