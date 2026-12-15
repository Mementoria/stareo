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

from .mesh import MeshScene, render_rows
from .panel import FIELD_H, ROW_MM, frame_rows
from .prints import separations_of, solver_stats, write_print
from .recipes import WHITE_RECIPE
from .solver import RowSettings, StereoRow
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


class BenchyScene(MeshScene):
    """The boat seen from -Y with Z up (bow to the right), centered in the field."""

    def __init__(self, model: Path | None = None) -> None:
        super().__init__(SETTINGS, SLOPE_LIMIT, SEED)
        vertices, faces = read_stl(model or default_model())
        triangles = vertices[faces]
        self.view = np.stack([triangles[..., 0], triangles[..., 2], -triangles[..., 1]], axis=-1)
        self.low, self.high = vertices.min(axis=0), vertices.max(axis=0)

    def raw_depth(self, x_mm: np.ndarray, y_mm: float) -> np.ndarray:
        """Rendered depth at field coordinates, before slope limiting; 0 is background."""
        low, high = self.low, self.high
        u = (low[0] + high[0]) / 2 + (np.asarray(x_mm, dtype=np.float64) - SETTINGS.field_mm / 2) / SCALE
        v = (low[2] + high[2]) / 2 - (y_mm - FIELD_H / 2) / SCALE
        d = render_rows(self.view, u, np.array([v]))[0]
        z = DEPTH_SCALE * (d + high[1]) / (high[1] - low[1])
        return np.where(np.isnan(z), 0., z)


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
