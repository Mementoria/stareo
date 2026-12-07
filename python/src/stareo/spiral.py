"""The smooth spiral: a flat strip that winds into the center while its depth falls steadily.

The strip is flat across its width. Its depth changes continuously along its
winding centerline, from +1 at the outer end to -1 at the center; everything
outside the strip is the background, depth 0. Every row comes from
`stareo.solver.solve_row`, so pair separations are exact to 0.02 mm and every
printed region is at least 1 mm wide. The same spiral, encoded on a 0.8 mm
grid of whole cells, was the terraced spiral (see docs/history.md).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from .panel import FIELD_H, ROW_MM, frame_rows, picture_y
from .prints import separations_of, solver_stats, write_print
from .recipes import WHITE_RECIPE
from .solver import RowSettings, StereoRow, grid_centers, solve_row

SEED = 92323
SETTINGS = RowSettings()
# The fine grid resolves the strip edge, so it needs no real antialiasing:
# the feather is a single grid cell (0.02 mm), in effect a hard edge.
FEATHER_MM = SETTINGS.grid_mm

TURNS = 3.25
OUTER_HALF_WIDTH_MM = 80.
OUTER_HALF_HEIGHT_MM = 43.2
STRIP_HALF_WIDTH_MM = 4.2
TIP_TAPER_START = .85
TIP_HALF_WIDTH_MM = .9
PATH_SAMPLES = 1201


def square_boundary(phase: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Position around a unit rectangle; phase 0 starts at the top left."""
    side = np.mod(phase, 1.0) * 4.0
    x = np.select([side < 1, side < 2, side < 3], [-1 + 2 * side, 1, 1 - 2 * (side - 2)], default=-1)
    y = np.select([side < 1, side < 2, side < 3], [-1, -1 + 2 * (side - 1), 1], default=1 - 2 * (side - 3))
    return x, y


def centerline(progress, *, turns: float = TURNS) -> tuple[np.ndarray, np.ndarray]:
    """The strip's centerline, offset from the spiral's center in mm, at `progress` 0 to 1.

    The orbit shrinks steadily along every leg, so depth changes along the
    straight runs as well as around the corners.
    """
    t = np.asarray(progress, dtype=np.float64)
    if np.any((t < 0) | (t > 1)):
        raise ValueError('progress must be in [0, 1]')
    # At t = 0, phase 1/8 puts the outer end at the top middle.
    bx, by = square_boundary(0.125 + turns * t)
    radius = 1 - t
    return OUTER_HALF_WIDTH_MM * radius * bx, OUTER_HALF_HEIGHT_MM * radius * by


def half_width_at(progress, base_half_width_mm: float = STRIP_HALF_WIDTH_MM) -> np.ndarray:
    """The strip's half-width, tapered only near the central end."""
    t = np.asarray(progress, dtype=np.float64)
    taper = np.clip((1 - t) / (1 - TIP_TAPER_START), 0, 1)
    taper = taper * taper * (3 - 2 * taper)
    return TIP_HALF_WIDTH_MM + (base_half_width_mm - TIP_HALF_WIDTH_MM) * taper ** 2


_TIME = np.linspace(0, 1, PATH_SAMPLES)
_PATH_X, _PATH_Y = centerline(_TIME)


def raster_depth(cols: int = 240, rows: int = 110, pixel_x_mm: float = .8, pixel_y_mm: float = .96,
                 feather_mm: float = .8) -> np.ndarray:
    """The spiral's depth on a whole raster, as the terraced spiral's depth image used it.

    `spiral_depth` evaluates the same construction one row at a time.
    """
    xx = (np.arange(cols, dtype=np.float64) + .5 - cols / 2) * pixel_x_mm
    yy = (np.arange(rows, dtype=np.float64) + .5 - rows / 2) * pixel_y_mm
    x, y = np.meshgrid(xx, yy)
    nearest_d2 = np.full((rows, cols), np.inf)
    nearest_t = np.zeros((rows, cols), dtype=np.float64)
    # Projecting onto each segment gives a continuous position along the path.
    for i in range(len(_TIME) - 1):
        ax, ay = _PATH_X[i], _PATH_Y[i]
        dx, dy = _PATH_X[i + 1] - ax, _PATH_Y[i + 1] - ay
        fraction = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
        d2 = (x - (ax + fraction * dx)) ** 2 + (y - (ay + fraction * dy)) ** 2
        closer = d2 < nearest_d2
        nearest_d2[closer] = d2[closer]
        nearest_t[closer] = _TIME[i] + fraction[closer] * (_TIME[i + 1] - _TIME[i])
    half_width = half_width_at(nearest_t)
    feather = np.minimum(feather_mm, np.maximum(.15, .2 * half_width))
    coverage = np.clip((half_width - np.sqrt(nearest_d2)) / feather, 0, 1)
    coverage = coverage * coverage * (3 - 2 * coverage)
    return (1 - 2 * nearest_t) * coverage


def spiral_depth(dx_mm: np.ndarray, dy_mm: float, feather_mm: float = FEATHER_MM) -> np.ndarray:
    """Depth at offsets from the spiral's center: +1 at the outer end, -1 at the center, 0 outside."""
    dx_mm = np.asarray(dx_mm, dtype=np.float64)
    ax, ay = _PATH_X[:-1], _PATH_Y[:-1]
    sx, sy = _PATH_X[1:] - ax, _PATH_Y[1:] - ay
    nearest_d2 = np.empty(len(dx_mm))
    nearest_t = np.empty(len(dx_mm))
    for start in range(0, len(dx_mm), 1024):
        x = dx_mm[start:start + 1024, None]
        fraction = np.clip(((x - ax) * sx + (dy_mm - ay) * sy) / (sx * sx + sy * sy), 0, 1)
        d2 = (x - (ax + fraction * sx)) ** 2 + (dy_mm - (ay + fraction * sy)) ** 2
        best = np.argmin(d2, axis=1)
        rows = np.arange(len(best))
        nearest_d2[start:start + 1024] = d2[rows, best]
        nearest_t[start:start + 1024] = (_TIME[best] + fraction[rows, best]
                                         * (_TIME[best + 1] - _TIME[best]))
    half_width = half_width_at(nearest_t, STRIP_HALF_WIDTH_MM)
    feather = np.minimum(feather_mm, np.maximum(.15, .2 * half_width))
    coverage = np.clip((half_width - np.sqrt(nearest_d2)) / feather, 0, 1)
    return (1 - 2 * nearest_t) * coverage * coverage * (3 - 2 * coverage)


def pattern_row(index: int, seed: int = SEED, opposite_depth: bool = False) -> StereoRow:
    """Solve picture row `index` (0 at the top) in field coordinates."""
    dx = grid_centers(SETTINGS) - SETTINGS.field_mm / 2
    depth = spiral_depth(dx, picture_y(index) - FIELD_H / 2, FEATHER_MM)
    return solve_row(-depth if opposite_depth else depth, index,
                     np.random.default_rng([seed, index]), SETTINGS)


def solve(seed: int = SEED, opposite_depth: bool = False) -> list[StereoRow]:
    """All 120 picture rows."""
    return [pattern_row(index, seed, opposite_depth) for index in range(120)]


def write(out: Path, opposite_depth: bool = False, seed: int = SEED) -> dict:
    """Write the smooth spiral's print files into `out`."""
    solved = solve(seed, opposite_depth)
    rows = frame_rows([row.intervals for row in solved], WHITE_RECIPE, decimals=5)
    dx = (np.arange(800) + .5) * .24 - SETTINGS.field_mm / 2
    depth = np.array([spiral_depth(dx, (y + .5) * .24 - FIELD_H / 2, FEATHER_MM) for y in range(480)])
    name = 'spiral-smooth-opposite' if opposite_depth else 'spiral-smooth'
    return write_print(
        out, name, rows, depth_reference=-depth if opposite_depth else depth,
        preview_name='spiral-preview.png',
        opposite_depth=opposite_depth, subject='Rectangular spiral ramp with hard strip edges',
        stereo={**solver_stats(SETTINGS, separations_of(solved), seed), 'edge_feather_mm': FEATHER_MM,
                'row_mm': ROW_MM})
