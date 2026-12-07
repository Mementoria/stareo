"""The real-model Benchy: a depth map rendered from the 3DBenchy mesh.

Renders an orthographic side view of #3DBenchy by Creative Tools
(https://www.3dbenchy.com/, CC0 1.0), from `models/3DBenchy.stl`, row by row at
exactly the solver's sample positions, then encodes it with
`stareo.solver.solve_row` in the five-filament construction. The boat's true
depth maps linearly onto 0 (its far side, level with the background) to
DEPTH_SCALE (its nearest point), so surfaces keep their real proportions.
Surfaces turned nearly edge-on become single steps, which the solver treats as
occlusion; steep smooth ramps would squeeze the texture below the printable
width.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from .panel import FIELD_H, ROW_MM, frame_rows, picture_y
from .prints import separations_of, solver_stats, write_print
from .recipes import WHITE_RECIPE
from .solver import RowSettings, StereoRow, grid_centers, solve_row
from .stl import read_stl

SEED = 92303
SETTINGS = RowSettings()
# Panel mm per model mm: the 60 x 48 mm boat spans 114 x 91.2 mm of the field.
SCALE = 1.9
# Depth of the nearest surface, in eye-depth units (a third of the viewing
# distance, about 133 mm at 40 cm). True to scale, the boat's 31 mm width
# (59 mm at panel scale) would be about 0.44 units, so 0.8 stretches depth
# about 1.8 times.
DEPTH_SCALE = .8
# Steeper sideways slopes (depth per mm) become single steps: at this depth
# scale, surfaces more than about 75 degrees from facing the viewer.
SLOPE_LIMIT = .05
MODEL_NAME = '3DBenchy.stl'


def default_model() -> Path:
    """`models/3DBenchy.stl` in the repository that holds this package."""
    for parent in Path(__file__).resolve().parents:
        candidate = parent / 'models' / MODEL_NAME
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f'models/{MODEL_NAME} not found above {Path(__file__).parent}; '
                            'pass the model path explicitly')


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


class BenchyScene:
    """The boat seen from -Y with Z up (bow to the right), centered in the field."""

    def __init__(self, model: Path | None = None) -> None:
        vertices, faces = read_stl(model or default_model())
        triangles = vertices[faces]
        self.view = np.stack([triangles[..., 0], triangles[..., 2], -triangles[..., 1]], axis=-1)
        self.low, self.high = vertices.min(axis=0), vertices.max(axis=0)
        self._rows: dict[float, np.ndarray] = {}

    def raw_depth(self, x_mm: np.ndarray, y_mm: float) -> np.ndarray:
        """Rendered depth at field coordinates, before slope limiting; 0 is background."""
        low, high = self.low, self.high
        u = (low[0] + high[0]) / 2 + (np.asarray(x_mm, dtype=np.float64) - SETTINGS.field_mm / 2) / SCALE
        v = (low[2] + high[2]) / 2 - (y_mm - FIELD_H / 2) / SCALE
        d = render_rows(self.view, u, np.array([v]))[0]
        z = DEPTH_SCALE * (d + high[1]) / (high[1] - low[1])
        return np.where(np.isnan(z), 0., z)

    def limited_row(self, y_mm: float) -> np.ndarray:
        """The render on the solver's grid at `y_mm`, slope-limited."""
        y_mm = float(y_mm)
        if y_mm not in self._rows:
            self._rows[y_mm] = limit_slopes(self.raw_depth(grid_centers(SETTINGS), y_mm),
                                            SETTINGS.grid_mm, SLOPE_LIMIT)
        return self._rows[y_mm]

    def model_depth(self, x_mm: np.ndarray, y_mm: float) -> np.ndarray:
        """Printable depth at field coordinates: the slope-limited render, nearest grid cell."""
        row = self.limited_row(y_mm)
        cells = np.rint(np.asarray(x_mm, dtype=np.float64) / SETTINGS.grid_mm - .5).astype(np.int64)
        return row[np.clip(cells, 0, len(row) - 1)]

    def pattern_row(self, index: int, seed: int = SEED, opposite_depth: bool = False) -> StereoRow:
        """Solve picture row `index` (0 at the top) in field coordinates."""
        depth = self.limited_row(picture_y(index))
        return solve_row(-depth if opposite_depth else depth, index,
                         np.random.default_rng([seed, index]), SETTINGS)


@lru_cache(maxsize=2)
def _scene(model: Path) -> BenchyScene:
    return BenchyScene(model)


def scene(model: Path | None = None) -> BenchyScene:
    """The scene for `model`, or for `models/3DBenchy.stl`, loaded once."""
    return _scene(Path(model).resolve() if model else default_model())


def solve(model: Path | None = None, seed: int = SEED, opposite_depth: bool = False) -> list[StereoRow]:
    """All 120 picture rows."""
    benchy = scene(model)
    return [benchy.pattern_row(index, seed, opposite_depth) for index in range(120)]


def panel_rows(solved: list[StereoRow]):
    """Panel rows from solved picture rows, boundaries rounded to 0.00001 mm."""
    return frame_rows([row.intervals for row in solved], WHITE_RECIPE, decimals=5)


def write(out: Path, opposite_depth: bool = False, seed: int = SEED, model: Path | None = None) -> dict:
    """Write the real-model Benchy's print files into `out`."""
    solved = solve(model, seed, opposite_depth)
    benchy = scene(model)
    x = (np.arange(800) + .5) * .24
    depth = np.array([benchy.model_depth(x, (y + .5) * .24) for y in range(480)])
    name = 'benchy-model-opposite' if opposite_depth else 'benchy-model'
    return write_print(
        out, name, panel_rows(solved), depth_reference=-depth if opposite_depth else depth,
        preview_name='benchy-preview.png',
        opposite_depth=opposite_depth,
        subject='#3DBenchy by Creative Tools (3dbenchy.com, CC0), orthographic side-view depth',
        stereo={**solver_stats(SETTINGS, separations_of(solved), seed), 'edge_feather_mm': 0.,
                'row_mm': ROW_MM})
