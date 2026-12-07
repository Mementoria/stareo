"""A loop-based reference for the stereo pairs that stareo.solver.visible_pairs finds.

This is a deliberately simple, loop-based statement of the customizer's
whole-cell construction: one cell and one ray step at a time, in plain Python.
It is kept separate from the solver so the vectorized code is checked against
it, rather than against itself.
"""
from __future__ import annotations

import math
from collections.abc import Sequence

Pair = tuple[int, int, int]


def separation(depth: float, eye_units: float) -> int:
    """The rounded separation in cells between a pair's two cells, for a depth in eye-depth units.

    Depth +1 is near and -1 is far. Depth 0 separates a pair by half the eye
    separation.
    """
    return math.floor((1 - depth / 3) * eye_units / (2 - depth / 3) + .5)


def row_pairs(depth_row: Sequence[float], row: int, eye_units: float,
              depth_limit: float) -> list[Pair]:
    """Every (center, left, right) pair in one row that both eyes can see.

    An odd separation can't split evenly around its center, so even rows put
    the extra cell on the right and odd rows put it on the left. A pair is
    dropped when a partner falls off the row, or when nearer depth on either
    side of its center blocks the ray before the ray climbs to `depth_limit`.
    """
    width = len(depth_row)
    pairs = []
    for center, z in enumerate(depth_row):
        s = separation(z, eye_units)
        left = center - (s + (s % 2) * (row % 2)) // 2
        right = left + s
        if left < 0 or right >= width:
            continue
        for t in range(1, width + 1):
            ray = z + 2 * (2 - z / 3) * t / (eye_units / 3)
            if ray >= depth_limit:
                pairs.append((center, left, right))
                break
            if center - t >= 0 and depth_row[center - t] >= ray:
                break
            if center + t < width and depth_row[center + t] >= ray:
                break
    return pairs


def stereo_pairs(depth: Sequence[Sequence[float]], eye_units: float,
                 depth_limit: float | None = None) -> list[list[Pair]]:
    """Each row's visible pairs for a whole depth raster; row 0 is the top row.

    Without `depth_limit`, the rays climb to the raster's nearest depth, or to
    0 if every depth is behind the background.
    """
    rows = [[float(z) for z in row] for row in depth]
    if not rows or len({len(row) for row in rows}) != 1:
        raise ValueError('The depth raster must have rows of one length')
    if not all(math.isfinite(z) for row in rows for z in row):
        raise ValueError('Every depth must be finite')
    if eye_units <= 0:
        raise ValueError('The eye separation must be positive')
    if depth_limit is None:
        depth_limit = max(0., max(max(row) for row in rows))
    return [row_pairs(row, y, eye_units, depth_limit) for y, row in enumerate(rows)]
