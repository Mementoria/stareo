"""The reference writer for the stereogram SVG, format `stareo-atlas` version 2.

docs/atlas-format.md defines the format. Coordinates are millimeters. Tile k
occupies x from 300k to 300k + 290 and y from 0 to 290; the panel sits at the
bottom of its tile, so an importer that flips y puts the panel's corner at the
origin. Tile 0 is the panel, tile 1 the trim (guide marks and, in test files
only, an orientation marker) and tiles 2 onward the tone levels.
"""
from __future__ import annotations

import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

from . import __version__
from .panel import PICTURE_ROWS, ROW_MM
from .recipes import RECIPES

PITCH_MM = 300.
WINDOW_MM = 290.
# Neighboring tiles end up 0.1 mm apart. Bambu Studio fills gaps narrower than
# twice its gap closing radius (0.049 mm by default), which would merge them.
INSET_MM = .05
MAX_TONE_LEVELS = 16
MAX_BYTES = 2_000_000
MAX_RECTS = 50_000
FORMAT = 'stareo-atlas'
VERSION = 2
APP = 'Stareo Python reference'
SVG_NS = 'http://www.w3.org/2000/svg'
PANEL_MM = (199.68, 128.64)
PICTURE_MM = (3.84, 3.84, 192., 115.2)   # x, y, width and height inside the panel
LAYER_MM = .24

# x and y from the panel's top-left corner (y down, as in SVG), width, height.
Rect = tuple[float, float, float, float]
# Guide marks one background repeat (31.68 mm) apart, below the picture.
GUIDE_MARKS: list[Rect] = [(82.56, 122.88, 1.92, 1.92), (114.24, 122.88, 1.92, 1.92)]
# An asymmetric "F" at the left of the strip below the picture, as three bars.
ORIENTATION_MARKER: list[Rect] = [(6., 120.6, 1.2, 6.6), (7.2, 120.6, 3.6, 1.2), (7.2, 123.3, 2.4, 1.2)]


def _inset(rect: Rect, panel: tuple[float, float]) -> Rect:
    x, y, width, height = rect
    if not all(math.isfinite(value) for value in rect):
        raise ValueError(f'Non-finite rectangle {rect}')
    # Checked at the five decimals the file holds, so no written size is 0.
    if round(width - 2 * INSET_MM, 5) <= 0 or round(height - 2 * INSET_MM, 5) <= 0:
        raise ValueError(f'Rectangle {rect} vanishes after the {INSET_MM} mm inset')
    if x < -1e-9 or y < -1e-9 or x + width > panel[0] + 1e-9 or y + height > panel[1] + 1e-9:
        raise ValueError(f'Rectangle {rect} leaves the {panel} mm panel')
    return (x + INSET_MM, y + INSET_MM, width - 2 * INSET_MM, height - 2 * INSET_MM)


def atlas_bytes(panel: tuple[float, float], trim: list[Rect], tones: list[list[Rect]],
                metadata: dict[str, object]) -> tuple[bytes, int]:
    """The file's bytes and its rectangle count; ValueError past any limit."""
    if not all(math.isfinite(value) for value in panel):
        raise ValueError(f'Panel {panel} is not finite')
    # The panel as the file holds it, at five decimals, so it stays inside the window.
    width, height = panel = (round(panel[0], 5), round(panel[1], 5))
    if not (0 < width <= WINDOW_MM and 0 < height <= WINDOW_MM):
        raise ValueError(f'Panel {panel} does not fit the {WINDOW_MM} mm window')
    if len(tones) > MAX_TONE_LEVELS:
        raise ValueError(f'{len(tones)} tone levels exceed {MAX_TONE_LEVELS}')
    tiles = [[(0., 0., width, height)], [_inset(rect, panel) for rect in trim]]
    tiles += [[_inset(rect, panel) for rect in level] for level in tones]
    count = sum(len(tile) for tile in tiles)
    if count > MAX_RECTS:
        raise ValueError(f'{count} rectangles exceed {MAX_RECTS}')
    top = WINDOW_MM - height
    total = PITCH_MM * (len(tiles) - 1) + WINDOW_MM
    # JSON \u escapes keep XML-special characters, and so entity references, out of the file.
    try:
        text = json.dumps({**metadata, 'format': FORMAT, 'version': VERSION},
                          ensure_ascii=True, sort_keys=True, allow_nan=False)
    except ValueError as error:
        raise ValueError(f'Metadata must be finite: {error}') from None
    description = text.replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e')
    names = ['panel', 'trim'] + [f'tone-{level}' for level in range(len(tones))]
    lines = [f'<svg xmlns="{SVG_NS}" width="{total:.5f}mm" height="{WINDOW_MM:.5f}mm" '
             f'viewBox="0 0 {total:.5f} {WINDOW_MM:.5f}">',
             f'<desc>{description}</desc>']
    for k, (name, tile) in enumerate(zip(names, tiles)):
        lines.append(f'<g id="{name}" fill="black">')
        for x, y, w, h in tile:
            lines.append(f'<rect x="{PITCH_MM * k + x:.5f}" y="{top + y:.5f}" '
                         f'width="{w:.5f}" height="{h:.5f}"/>')
        lines.append('</g>')
    lines.append('</svg>')
    data = ('\n'.join(lines) + '\n').encode('ascii')
    if len(data) > MAX_BYTES:
        raise ValueError(f'{len(data)} bytes exceed {MAX_BYTES}')
    return data, count


def write_atlas(path: Path, panel: tuple[float, float], trim: list[Rect],
                tones: list[list[Rect]], metadata: dict[str, object]) -> int:
    """Write the atlas and return its rectangle count. Writes nothing on a ValueError."""
    data, count = atlas_bytes(panel, trim, tones, metadata)
    Path(path).write_bytes(data)
    return count


def tones_from_rows(rows, levels: int, row_mm: float = ROW_MM) -> list[list[Rect]]:
    """Picture runs from panel rows, one list of rectangles per tone level."""
    x0, _, width, _ = PICTURE_MM
    tones: list[list[Rect]] = [[] for _ in range(levels)]
    for r in PICTURE_ROWS:
        for a, b, level in rows[r]:
            if a >= x0 - 1e-9 and b <= x0 + width + 1e-9:
                tones[level].append((a, r * row_mm, b - a, row_mm))
    return tones


def benchy_atlas(path: Path, marker: bool = False, model: Path | None = None) -> int:
    """Write the real-model Benchy's atlas, optionally with the orientation F; return the rectangle count."""
    from . import benchy_model
    rows = benchy_model.panel_rows(benchy_model.solve(model))
    settings = benchy_model.SETTINGS
    trim = GUIDE_MARKS + (ORIENTATION_MARKER if marker else [])
    metadata: dict[str, object] = {
        'panel_mm': list(PANEL_MM), 'picture_mm': list(PICTURE_MM[2:]),
        'grid_mm': settings.grid_mm, 'eye_mm': settings.eye_mm,
        'tone_levels': settings.palette_size, 'seed': benchy_model.SEED,
        'source': benchy_model.MODEL_NAME, 'app': APP, 'app_version': __version__}
    return write_atlas(path, PANEL_MM, trim, tones_from_rows(rows, settings.palette_size), metadata)


def read_groups(path: Path) -> dict[str, list[Rect]]:
    """Each group's rectangles in document coordinates, keyed by the group's id."""
    root = ET.parse(path).getroot()
    return {g.get('id', ''): [(float(r.get('x', 'nan')), float(r.get('y', 'nan')),
                               float(r.get('width', 'nan')), float(r.get('height', 'nan')))
                              for r in g.iter(f'{{{SVG_NS}}}rect')]
            for g in root.iter(f'{{{SVG_NS}}}g')}


def read_metadata(path: Path) -> dict:
    """The JSON object in the file's <desc>; ValueError for another format or version."""
    desc = ET.parse(path).getroot().find(f'{{{SVG_NS}}}desc')
    if desc is None or desc.text is None:
        raise ValueError(f'{path} has no <desc>')
    metadata = json.loads(desc.text)
    if (not isinstance(metadata, dict) or metadata.get('format') != FORMAT
            or metadata.get('version') != VERSION):
        raise ValueError(f'{path} is not {FORMAT} version {VERSION}')
    return metadata


def part_volumes(path: Path) -> list[float]:
    """Each color part's volume in mm³, as the platform check's `spike.scad` builds it from the rectangles.

    `hidden-message.scad` in upload mode builds its parts the same way, but its
    recipes are in another order and follow its color settings.

    Color 1 is the green foundation, 4 layers under the panel. Colors 2 to 4
    are red, orange and yellow, one layer under every tone level whose base
    reaches them. Color 5 is white: each tone level's white layers, plus 4
    layers under the trim.
    """
    areas = {name: sum(w * h for _, _, w, h in rects) for name, rects in read_groups(path).items()}
    tones = [areas.get(f'tone-{level}', 0.) for level in range(len(RECIPES))]
    white = sum(area * w for area, (_, w) in zip(tones, RECIPES)) + 4 * areas.get('trim', 0.)
    return ([areas['panel'] * 4 * LAYER_MM]
            + [sum(area for area, (base, _) in zip(tones, RECIPES) if base >= m) * LAYER_MM
               for m in (1, 2, 3)]
            + [white * LAYER_MM])
