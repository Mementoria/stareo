"""The nozzle: a depth map of a real 3D printer nozzle and a curl of filament.

The nozzle is E3D's V6 nozzle for 1.75 mm filament with a 0.4 mm orifice, built
from the dimensions in E3D's drawing "E3D-v6 Nozzle Series", edition 8 (24 June
2016). Dimensions the drawing shows but doesn't label, such as the cone's width
where it meets the hexagon, are measured on its vector lines. The thread is a
full M6 x 1 thread with the ISO profile. The filament is 1.75 mm round.

The curl is designed, not measured: a real 0.4 mm strand would be narrower than
the stereogram can show, so it swells to the filament's full thickness just below
the tip.

The scene is meshed in nozzle millimeters, seen from the front: u to the right,
v up and d toward the viewer, with the origin on the nozzle's axis at the top of
the thread. It is then rendered, slope-limited and solved exactly like the
real-model Benchy.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

import numpy as np

from .mesh import MeshScene, render_rows
from .panel import ROW_MM, frame_rows
from .prints import separations_of, solver_stats, write_print
from .recipes import WHITE_RECIPE
from .solver import RowSettings, StereoRow

SEED = 92303
SETTINGS = RowSettings()
# Panel mm per nozzle mm, and the field position of the nozzle's axis and of the
# top of its thread: left of the middle, which leaves room for the curl.
SCALE = 5.1
AXIS_X, THREAD_Y = 79., 12.5
# Depth of the hexagon's front face, in eye-depth units, as for the real-model Benchy.
DEPTH_SCALE = .8
# Steeper sideways slopes (depth per mm) become single steps, as for the Benchy.
SLOPE_LIMIT = .05

# The drawing's dimensions, in mm, from the top of the thread down.
THREAD_RADIUS, THREAD_PITCH, THREAD_END = 3., 1., 6.
NECK_RADIUS = 2.5
HEX_TOP, HEX_BOTTOM, HEX_FLATS = 7.5, 10.5, 7.
LENGTH, TIP_FLAT = 12.5, 1.
FILAMENT_RADIUS = .875
# Measured on the drawing: the chamfers at the thread's and the hexagon's
# corners, and the cone, 35 degrees from the axis.
CHAMFER = .2
CONE_TOP_RADIUS = 1.909
# ISO 68-1: an external thread is 5/8 of the sharp triangle's height deep, with
# a crest P/8 wide and a root P/4 wide.
THREAD_DEPTH = 5 / 8 * math.sqrt(3) / 2 * THREAD_PITCH


# The curl, in panel mm: a straight drop from the tip, then a flat spiral whose
# radius shrinks by CURL_PITCH each turn while it comes CURL_LIFT toward the viewer.
# It leaves the tip at the tip flat's width and reaches full width over CURL_SWELL.
CURL_RADIUS, CURL_PITCH, CURL_TURNS = 25.5, 18.5, 1.36
CURL_DROP, CURL_SWELL, CURL_LIFT = 7., 11.2, 6.12
# The filament that feeds the nozzle sticks out this far above the thread, in
# nozzle mm, before its round end.
FEED = 1.

ANGLES = 360


def grid_triangles(points: np.ndarray) -> np.ndarray:
    """Triangles (n, 3, 3) of a surface sampled on a (rows, columns, 3) grid."""
    a, b = points[:-1, :-1], points[:-1, 1:]
    c, d = points[1:, 1:], points[1:, :-1]
    return np.concatenate([np.stack([a, b, c], axis=2).reshape(-1, 3, 3),
                           np.stack([a, c, d], axis=2).reshape(-1, 3, 3)])


def polar_surface(radius: np.ndarray, down: np.ndarray) -> np.ndarray:
    """Triangles of a surface around the axis; both arrays are (rows, ANGLES + 1)."""
    turn = np.linspace(0, 2 * math.pi, ANGLES + 1)
    return grid_triangles(np.stack([radius * np.sin(turn), -down, radius * np.cos(turn)], axis=-1))


def revolve(profile: list[tuple[float, float]]) -> np.ndarray:
    """Triangles of (radius, down) points turned around the axis."""
    radius, down = np.array(profile, dtype=np.float64).T
    return polar_surface(*(np.repeat(v[:, None], ANGLES + 1, axis=1) for v in (radius, down)))


def thread() -> np.ndarray:
    """The M6 x 1 thread, a right-handed helix, chamfered at both ends."""
    down = np.linspace(0, THREAD_END, 481)[:, None]
    turn = np.linspace(0, 1, ANGLES + 1)[None, :]
    # Seen from above, a right-handed thread runs clockwise on its way down.
    phase = np.abs((down / THREAD_PITCH + turn) % 1 - .5) * 2   # 1 at a crest, 0 at a root
    cut = np.clip((1 - 1 / 8 - phase) / (1 - 1 / 8 - 1 / 4), 0, 1) * THREAD_DEPTH
    ends = np.minimum(down, THREAD_END - down)
    limit = np.minimum(THREAD_RADIUS, THREAD_RADIUS - CHAMFER + ends)
    radius = np.maximum(np.minimum(THREAD_RADIUS - cut, limit), THREAD_RADIUS - THREAD_DEPTH)
    return polar_surface(radius, np.repeat(down, ANGLES + 1, axis=1))


def hexagon() -> np.ndarray:
    """The hexagon, one flat facing the viewer, with its corners chamfered."""
    turn = np.linspace(0, 2 * math.pi, ANGLES + 1)
    edge = HEX_FLATS / 2 / np.cos((turn + math.pi / 6) % (math.pi / 3) - math.pi / 6)
    corner = HEX_FLATS / 2 / math.cos(math.pi / 6)
    drop = CHAMFER * (edge - HEX_FLATS / 2) / (corner - HEX_FLATS / 2)
    zero = np.zeros_like(edge)
    flat = np.full_like(edge, HEX_FLATS / 2)
    return polar_surface(np.stack([zero, flat, edge, edge, flat, zero]),
                         np.stack([zero + HEX_TOP, zero + HEX_TOP, HEX_TOP + drop,
                                   HEX_BOTTOM - drop, zero + HEX_BOTTOM, zero + HEX_BOTTOM]))


def tube(path: np.ndarray, radius: np.ndarray, sides: int = 72) -> np.ndarray:
    """Triangles of a round tube along (n, 3) points, closed by a round end."""
    tangent = np.gradient(path, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    cap = np.linspace(0, math.pi / 2, 13)[1:]
    path = np.concatenate([path, path[-1] + tangent[-1] * radius[-1] * np.sin(cap)[:, None]])
    tangent = np.concatenate([tangent, np.repeat(tangent[-1:], len(cap), axis=0)])
    radius = np.concatenate([radius, radius[-1] * np.cos(cap)])
    side = np.cross(tangent, [0., 0., 1.])
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    front = np.cross(side, tangent)
    turn = np.linspace(0, 2 * math.pi, sides + 1)[None, :, None]
    return grid_triangles(path[:, None] + radius[:, None, None]
                          * (np.cos(turn) * side[:, None] + np.sin(turn) * front[:, None]))


def nozzle() -> np.ndarray:
    """The nozzle's outside, as (n, 3, 3) view-space triangles."""
    return np.concatenate([
        thread(),
        revolve([(THREAD_RADIUS - THREAD_DEPTH, THREAD_END), (NECK_RADIUS, THREAD_END), (NECK_RADIUS, HEX_TOP)]),
        hexagon(),
        revolve([(CONE_TOP_RADIUS, HEX_BOTTOM), (TIP_FLAT / 2, LENGTH), (0., LENGTH)]),
    ])


def feed() -> np.ndarray:
    """The filament going into the top of the nozzle."""
    return tube(np.array([[0., 0., 0.], [0., FEED / 2, 0.], [0., FEED, 0.]]), np.full(3, FILAMENT_RADIUS))


def curl() -> np.ndarray:
    """The designed curl of filament leaving the tip."""
    drop = np.linspace(0, CURL_DROP, 40)[:-1]
    turn = np.linspace(0, CURL_TURNS * 2 * math.pi, 600)
    radius = CURL_RADIUS - CURL_PITCH * turn / (2 * math.pi)
    still = np.zeros_like(drop)
    path = np.stack([np.r_[still, CURL_RADIUS - radius * np.cos(turn)],
                     np.r_[-drop, -CURL_DROP - radius * np.sin(turn)],
                     np.r_[still, CURL_LIFT * turn / turn[-1]]], axis=-1)
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    thickness = np.interp(along, [0, CURL_SWELL], [TIP_FLAT / 2, FILAMENT_RADIUS])
    return tube(path / SCALE - [0., LENGTH, 0.], thickness)


class NozzleScene(MeshScene):
    """The nozzle from the front, fed from above, with the curl at its lower right."""

    def __init__(self) -> None:
        super().__init__(SETTINGS, SLOPE_LIMIT, SEED)
        self.view = np.concatenate([nozzle(), feed(), curl()])

    def raw_depth(self, x_mm: np.ndarray, y_mm: float) -> np.ndarray:
        """Rendered depth at field coordinates, before slope limiting; 0 is background.

        The hexagon's back face lies level with the background.
        """
        u = (np.asarray(x_mm, dtype=np.float64) - AXIS_X) / SCALE
        d = render_rows(self.view, u, np.array([(THREAD_Y - y_mm) / SCALE]))[0]
        z = DEPTH_SCALE * (d + HEX_FLATS / 2) / HEX_FLATS
        return np.where(np.isnan(z), 0., z)


@lru_cache(maxsize=1)
def scene() -> NozzleScene:
    """The scene, built once."""
    return NozzleScene()


def solve(seed: int = SEED, opposite_depth: bool = False) -> list[StereoRow]:
    """All 120 picture rows."""
    return [scene().pattern_row(index, seed, opposite_depth) for index in range(120)]


def panel_rows(solved: list[StereoRow]):
    """Panel rows from solved picture rows, boundaries rounded to 0.00001 mm."""
    return frame_rows([row.intervals for row in solved], WHITE_RECIPE, decimals=5)


def write(out: Path, opposite_depth: bool = False, seed: int = SEED) -> dict:
    """Write the nozzle's print files into `out`."""
    solved = solve(seed, opposite_depth)
    x = (np.arange(800) + .5) * .24
    depth = np.array([scene().model_depth(x, (y + .5) * .24) for y in range(480)])
    return write_print(
        out, 'nozzle-opposite' if opposite_depth else 'nozzle', panel_rows(solved),
        depth_reference=-depth if opposite_depth else depth, preview_name='nozzle-preview.png',
        opposite_depth=opposite_depth,
        subject='3D printer nozzle built from the dimensions in E3D\'s V6 nozzle drawing, '
                'with a designed curl of filament',
        stereo={**solver_stats(SETTINGS, separations_of(solved), seed), 'edge_feather_mm': 0.,
                'row_mm': ROW_MM})
