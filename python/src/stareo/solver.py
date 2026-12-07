"""The exact-separation row solver.

Each row runs the symmetric construction of Thimbleby, Inglis and Witten
(1994) on a fine grid, so a stereo pair's separation is exact to one grid step
rather than to one printed cell. Every cell joins the cells it is paired with
into a linked group, and each group gets one tone level. Runs narrower than
the printable minimum are then merged away one whole group at a time, so
every printed run is at least `min_run_mm` wide and no stereo pair breaks.
docs/research/smooth-depth.md explains how this method came about.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np


@dataclass(frozen=True)
class RowSettings:
    """Geometry in millimeters; depth in eye-depth units, +1 near and -1 far.

    A point at depth z appears (1 - z/3) viewing distances behind the panel, so
    one unit is a third of the viewing distance, and depth 0, the background,
    appears one viewing distance behind the panel. Flat depth 0 pairs at
    eye_mm / 2. Seed runs are the lengths drawn for fresh texture; min_run_mm
    is the narrowest run the printer receives.
    """
    eye_mm: float = 63.36
    field_mm: float = 192.
    grid_mm: float = .02
    depth_limit: float = 1.
    palette_size: int = 9
    seed_run_mm: tuple[float, float] = (1.6, 2.8)
    min_run_mm: float = 1.
    attempts: int = 100

    def __post_init__(self) -> None:
        if min(self.eye_mm, self.field_mm, self.grid_mm) <= 0:
            raise ValueError('Eye separation, field and grid must be positive')
        columns = self.field_mm / self.grid_mm
        if abs(columns - round(columns)) > 1e-6:
            raise ValueError('The grid must divide the field width exactly')
        if not 0 < self.depth_limit < 3:
            raise ValueError('The depth limit must lie between 0 and 3 eye-depth units')
        if self.palette_size < 2 or self.attempts < 1:
            raise ValueError('Use at least two palette levels and one attempt')
        shortest, longest = self.seed_run_mm
        if not 0 < self.min_run_mm <= shortest <= longest:
            raise ValueError('Seed runs must be ordered and no shorter than the minimum run')


class StereoRow(NamedTuple):
    """(start_mm, end_mm, level) runs tiling the field, and every visible
    pair's (left_mm, right_mm) cell centers."""
    intervals: list[tuple[float, float, int]]
    pairs: np.ndarray


def grid_centers(settings: RowSettings) -> np.ndarray:
    columns = int(round(settings.field_mm / settings.grid_mm))
    return (np.arange(columns) + .5) * settings.grid_mm


def visible_pairs(depth: np.ndarray, row: int, eye_units: float,
                  depth_limit: float) -> np.ndarray:
    """Return (center, left, right) cells for every pair both eyes can see.

    This is the customizer's whole-cell construction on any grid: the rounded
    Thimbleby-Inglis-Witten separation, odd rows rounding the other way, and
    a ray test that drops a center hidden by nearer depth to either side.
    `eye_units` is the eye separation in grid cells (eye_mm / grid_mm).
    """
    width = len(depth)
    s = np.floor((1 - depth / 3) * eye_units / (2 - depth / 3) + .5).astype(np.int64)
    left = np.arange(width) - (s + (s % 2) * (row % 2)) // 2
    right = left + s
    pending = (left >= 0) & (right < width)
    visible = np.zeros(width, dtype=bool)
    for t in range(1, width + 1):
        if not pending.any():
            break
        ray = depth + 2 * (2 - depth / 3) * t / (eye_units / 3)
        reached = pending & (ray >= depth_limit)
        visible |= reached
        pending &= ~reached
        blocked = np.zeros(width, dtype=bool)
        blocked[t:] = depth[:-t] >= ray[t:]
        blocked[:-t] |= depth[t:] >= ray[:-t]
        pending &= ~blocked
    centers = np.flatnonzero(visible)
    return np.stack([centers, left[centers], right[centers]], axis=1)


def linked_groups(pairs: np.ndarray, width: int) -> np.ndarray:
    """Label each cell with the rightmost cell of its linked group."""
    parent = list(range(width))

    def find(cell: int) -> int:
        root = cell
        while parent[root] != root:
            root = parent[root]
        while parent[cell] != root:
            parent[cell], cell = root, parent[cell]
        return root

    for _, left, right in pairs.tolist():
        a, b = find(left), find(right)
        if a != b:
            parent[min(a, b)] = max(a, b)
    return np.array([find(cell) for cell in range(width)])


def color_groups(groups: np.ndarray, rng: np.random.Generator,
                 settings: RowSettings) -> np.ndarray:
    """Color right to left; a free cell continues its run to a drawn length."""
    lo, hi = (int(round(v / settings.grid_mm)) for v in settings.seed_run_mm)
    colors = np.empty(len(groups), dtype=np.int64)
    run_color, run_length, target = -1, 0, 0
    for cell in range(len(groups) - 1, -1, -1):
        if groups[cell] != cell:
            color = int(colors[groups[cell]])
        elif run_color >= 0 and run_length < target:
            color = run_color
        else:
            color = _other_color(rng, run_color, settings.palette_size)
        if color == run_color:
            run_length += 1
        else:
            run_color, run_length = color, 1
            target = int(rng.integers(lo, hi + 1))
        colors[cell] = color
    return colors


def _other_color(rng: np.random.Generator, avoid: int, palette_size: int) -> int:
    color = int(rng.integers(palette_size - 1 if avoid >= 0 else palette_size))
    return color + 1 if 0 <= avoid <= color else color


def _runs(colors: np.ndarray) -> list[tuple[int, int]]:
    change = np.flatnonzero(np.diff(colors)) + 1
    return list(zip(np.r_[0, change].tolist(), np.r_[change, len(colors)].tolist()))


def _thin_runs(colors: np.ndarray, min_cells: int) -> list[tuple[int, int]]:
    return [(a, b) for a, b in _runs(colors) if b - a < min_cells]


def merge_thin_runs(colors: np.ndarray, groups: np.ndarray, min_cells: int) -> np.ndarray:
    """Recolor a thin run's whole linked groups to match a neighboring run.

    Every member of a group changes together, so no stereo pair breaks. A
    change is kept only when the row ends up with fewer thin runs.
    """
    colors = colors.copy()
    while True:
        thin = sorted(_thin_runs(colors, min_cells), key=lambda run: run[1] - run[0])
        for a, b in thin:
            members = np.isin(groups, np.unique(groups[a:b]))
            neighbors = {int(colors[cell]) for cell in (a - 1, b) if 0 <= cell < len(colors)}
            best: tuple[int, np.ndarray] | None = None
            for color in sorted(neighbors):
                trial = colors.copy()
                trial[members] = color
                count = len(_thin_runs(trial, min_cells))
                if count < len(thin) and (best is None or count < best[0]):
                    best = (count, trial)
            if best is not None:
                colors = best[1]
                break
        else:
            return colors


def solve_row(depth: np.ndarray, row: int, rng: np.random.Generator,
              settings: RowSettings = RowSettings()) -> StereoRow:
    """Pair, color and repair one row; every run is at least min_run_mm wide.

    Raises RuntimeError when no attempt removes every thin run.
    """
    depth = np.asarray(depth, dtype=np.float64)
    if depth.shape != grid_centers(settings).shape:
        raise ValueError('The depth row must hold one sample per grid cell across the field')
    if not np.isfinite(depth).all():
        raise ValueError('The depth row must be finite')
    if depth.max() > settings.depth_limit:
        raise ValueError('Depth nearer than the ray-test limit would skip hidden surfaces')
    pairs = visible_pairs(depth, row, settings.eye_mm / settings.grid_mm, settings.depth_limit)
    groups = linked_groups(pairs, len(depth))
    min_cells = math.ceil(settings.min_run_mm / settings.grid_mm - 1e-9)
    for _ in range(settings.attempts):
        colors = merge_thin_runs(color_groups(groups, rng, settings), groups, min_cells)
        if not _thin_runs(colors, min_cells):
            break
    else:
        raise RuntimeError(f'Row {row}: runs narrower than {settings.min_run_mm} mm remain '
                           f'after {settings.attempts} attempts. Steep smooth depth slopes '
                           'squeeze one eye\'s copy of the texture; hard edges or gentler '
                           'ramps avoid this')
    intervals = [(round(a * settings.grid_mm, 6), round(b * settings.grid_mm, 6), int(colors[a]))
                 for a, b in _runs(colors)]
    return StereoRow(intervals, (pairs[:, 1:] + .5) * settings.grid_mm)
