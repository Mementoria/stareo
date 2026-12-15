"""Depth maps rendered from triangle meshes, ready for the row solver."""
from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from .panel import picture_y
from .solver import RowSettings, StereoRow, grid_centers, solve_row


def render_rows(triangles: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Nearest surface (largest d) seen along the view axis; NaN where empty.

    `triangles` holds (n, 3, 3) view-space vertices (u, v, d) with d toward the
    viewer. Each row v = y is intersected with the triangles it crosses, and
    the resulting depth segments are rasterized onto the increasing `xs`.
    """
    xs = np.asarray(xs, dtype=np.float64)
    depth = np.full((len(ys), len(xs)), -np.inf)
    v = triangles[:, :, 1]
    low, high = v.min(axis=1), v.max(axis=1)
    for r, y in enumerate(np.asarray(ys, dtype=np.float64)):
        crossing = triangles[(low <= y) & (high >= y)]
        if not len(crossing):
            continue
        a, b = crossing, np.roll(crossing, -1, axis=1)
        va, vb = a[..., 1], b[..., 1]
        cuts = (np.minimum(va, vb) <= y) & (np.maximum(va, vb) >= y) & (va != vb)
        t = np.where(cuts, (y - va) / np.where(va != vb, vb - va, 1), 0)
        point = a + t[..., None] * (b - a)
        u = np.where(cuts, point[..., 0], np.nan)
        keep = cuts.any(axis=1)
        u, d, rows = u[keep], point[keep][..., 2], np.flatnonzero(keep)
        left, right = np.nanargmin(u, axis=1), np.nanargmax(u, axis=1)
        pick = np.arange(len(rows))
        u0, u1 = u[pick, left], u[pick, right]
        d0, d1 = d[pick, left], d[pick, right]
        first = np.searchsorted(xs, u0, side='left')
        last = np.searchsorted(xs, u1, side='right')
        length = np.maximum(last - first, 0)
        segment = np.repeat(np.arange(len(first)), length)
        column = first[segment] + np.arange(length.sum()) - np.repeat(np.cumsum(length) - length, length)
        span = u1[segment] - u0[segment]
        fraction = np.where(span > 0, (xs[column] - u0[segment]) / np.where(span > 0, span, 1), 0)
        np.maximum.at(depth[r], column, d0[segment] + fraction * (d1[segment] - d0[segment]))
    depth[np.isinf(depth)] = np.nan
    return depth


def limit_slopes(z: np.ndarray, spacing_mm: float, limit: float) -> np.ndarray:
    """Turn each run steeper than `limit` depth per mm into one step at its middle."""
    z = np.asarray(z, dtype=np.float64)
    out = z.copy()
    rise = np.diff(z)
    steep = np.abs(rise) > limit * spacing_mm
    i = 0
    while i < len(rise):
        if not steep[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(rise) and steep[j + 1] and np.sign(rise[j + 1]) == np.sign(rise[i]):
            j += 1
        a, b = i, j + 1
        inner = np.arange(a + 1, b)
        out[inner] = np.where(inner - a <= (b - a) / 2, z[a], z[b])
        i = j + 1
    return out


class MeshScene(ABC):
    """A rendered subject in the picture field, slope-limited and solved row by row."""

    def __init__(self, settings: RowSettings, slope_limit: float, seed: int) -> None:
        self.settings, self.slope_limit, self.seed = settings, slope_limit, seed
        self._rows: dict[float, np.ndarray] = {}

    @abstractmethod
    def raw_depth(self, x_mm: np.ndarray, y_mm: float) -> np.ndarray:
        """Rendered depth at field coordinates, before slope limiting; 0 is background."""

    def limited_row(self, y_mm: float) -> np.ndarray:
        """The render on the solver's grid at `y_mm`, slope-limited."""
        y_mm = float(y_mm)
        if y_mm not in self._rows:
            self._rows[y_mm] = limit_slopes(self.raw_depth(grid_centers(self.settings), y_mm),
                                            self.settings.grid_mm, self.slope_limit)
        return self._rows[y_mm]

    def model_depth(self, x_mm: np.ndarray, y_mm: float) -> np.ndarray:
        """Printable depth at field coordinates: the slope-limited render, nearest grid cell."""
        row = self.limited_row(y_mm)
        cells = np.rint(np.asarray(x_mm, dtype=np.float64) / self.settings.grid_mm - .5).astype(np.int64)
        return row[np.clip(cells, 0, len(row) - 1)]

    def pattern_row(self, index: int, seed: int | None = None, opposite_depth: bool = False) -> StereoRow:
        """Solve picture row `index` (0 at the top) in field coordinates."""
        depth = self.limited_row(picture_y(index))
        seed = self.seed if seed is None else seed
        return solve_row(-depth if opposite_depth else depth, index,
                         np.random.default_rng([seed, index]), self.settings)
