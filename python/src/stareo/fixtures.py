"""Shared test data in the repository's `fixtures/` folder.

The Python tests, the customizer's tests and its platform check read it, and
the web app's tests will once the app is built.

- `solver/rows.json`: depth rows with every visible pair and linked group the
  solver finds. These steps use no random numbers, so another implementation
  must match them exactly.
- `atlas/*.svg` and `atlas/cases.json`: small valid atlases and how each one
  parses.
- `atlas/refusals.json`: writer inputs that a writer must refuse.
- `benchy/parts.json`: each color part's volume for the two Benchy atlases, as
  the platform check's `spike.scad` builds it.

Run `python -m stareo fixtures` from the repository root to regenerate them.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np

from . import __version__
from .atlas import APP, benchy_atlas, part_volumes, read_groups, read_metadata, write_atlas
from .solver import linked_groups, visible_pairs

GRID_MM = .04
EYE_MM = 63.36
CELLS = 1600
DEPTH_LIMIT = 1.


def _centers() -> np.ndarray:
    return (np.arange(CELLS) + .5) * GRID_MM


def _slabs(slabs) -> np.ndarray:
    x = _centers()
    depth = np.zeros(CELLS)
    for start, end, z in slabs:
        depth[(x >= start) & (x < end)] = z
    return depth


def solver_cases() -> list[dict]:
    """Depth rows on a 0.04 mm grid, 64 mm wide, and what the solver finds in each."""
    x = _centers()
    rows = [
        ('flat-even-row', 0, np.zeros(CELLS)),
        ('flat-odd-row', 1, np.zeros(CELLS)),
        ('ramp', 0, -1 + 2 * x / 64),
        # A near, a far and a mid-depth slab: hard edges that hide some pairs.
        ('slabs', 0, _slabs([(20, 26, 1.), (36, 46, -1.), (52, 56, .5)])),
        ('slabs-odd-row', 3, _slabs([(20, 26, 1.), (36, 46, -1.), (52, 56, .5)])),
    ]
    eye_units = EYE_MM / GRID_MM
    cases = []
    for name, row, depth in rows:
        pairs = visible_pairs(depth, row, eye_units, DEPTH_LIMIT)
        groups = linked_groups(pairs, len(depth))
        cases.append({
            'name': name, 'row': row, 'grid_mm': GRID_MM, 'eye_mm': EYE_MM,
            'eye_units': eye_units, 'depth_limit': DEPTH_LIMIT,
            'depth': [float(z) for z in depth],
            'pairs': pairs.tolist(),
            'groups': groups.tolist(),
        })
    return cases


ATLAS_CASES = {
    'small.svg': dict(panel=(40., 30.), trim=[(5., 26., 1.92, 1.92)],
                      tones=[[(2., 2., 3.5, .96), (5.5, 2., 4.25, .96)], [], [(2., 2.96, 7.75, .96)]],
                      metadata={'eye_mm': 63.36, 'grid_mm': .02, 'panel_mm': [40., 30.],
                                'picture_mm': [36., 20.], 'seed': 1, 'tone_levels': 3}),
    'sixteen-levels.svg': dict(
        panel=(100., 60.), trim=[],
        tones=[[(5. + 5. * level, 10., 4.5, .96)] for level in range(16)],
        metadata={'eye_mm': 63.36, 'grid_mm': .02, 'panel_mm': [100., 60.],
                  'picture_mm': [90., 40.], 'seed': 16, 'source': 'sixteen <levels> & more.stl',
                  'tone_levels': 16}),
    'largest-panel.svg': dict(
        panel=(290., 290.), trim=[(0., 288., 290., 2.)], tones=[[(0., 0., 290., 290.)]],
        metadata={'eye_mm': 63.36, 'grid_mm': .02, 'panel_mm': [290., 290.],
                  'picture_mm': [290., 288.], 'seed': 0, 'tone_levels': 1}),
}

# Inputs a writer must refuse. "NaN" and "Infinity" stand for those values,
# since JSON can't hold them, and {"rect": ..., "count": n} for n copies of
# one rectangle.
REFUSALS = [
    {'reason': 'panel width is 0', 'panel': [0, 30], 'trim': [], 'tones': [[]]},
    {'reason': 'panel is wider than 290 mm', 'panel': [290.01, 30], 'trim': [], 'tones': [[]]},
    {'reason': 'panel width rounds to 0', 'panel': [1e-6, 30], 'trim': [], 'tones': [[]]},
    {'reason': 'more than 16 tone levels', 'panel': [40, 30], 'trim': [], 'tones': [[]] * 17},
    {'reason': 'a rectangle is not finite', 'panel': [40, 30], 'trim': [],
     'tones': [[['NaN', 2, 1, .96]]]},
    {'reason': 'a rectangle is not finite', 'panel': [40, 30], 'trim': [],
     'tones': [[[2, 2, 'Infinity', .96]]]},
    {'reason': 'a rectangle vanishes after the inset', 'panel': [40, 30], 'trim': [],
     'tones': [[[2, 2, .1, .96]]]},
    {'reason': 'a rectangle rounds to 0 after the inset', 'panel': [40, 30], 'trim': [],
     'tones': [[[2, 2, .100004, .96]]]},
    {'reason': 'a rectangle leaves the panel', 'panel': [40, 30], 'trim': [],
     'tones': [[[39.5, 2, 1, .96]]]},
    {'reason': 'a rectangle leaves the panel at its five-decimal size', 'panel': [40.000004, 30],
     'trim': [], 'tones': [[[39, 2, 1.000004, .96]]]},
    {'reason': 'a trim rectangle leaves the panel', 'panel': [40, 30],
     'trim': [[-.1, 2, 1, 1]], 'tones': [[]]},
    {'reason': 'more than 50,000 rectangles', 'panel': [40, 30], 'trim': [],
     'tones': [{'rect': [2, 2, 1, .96], 'count': 50_000}]},
    {'reason': 'the file would be larger than 2,000,000 bytes', 'panel': [40, 30], 'trim': [],
     'tones': [{'rect': [2, 2, 1, .96], 'count': 40_000}]},
    {'reason': 'the metadata holds NaN', 'panel': [40, 30], 'trim': [], 'tones': [[]],
     'metadata': {'seed': 'NaN'}},
]


def decode(value):
    """Expand the placeholders in REFUSALS: NaN, Infinity and repeated rectangles."""
    if isinstance(value, list):
        return [decode(v) for v in value]
    if isinstance(value, dict):
        if set(value) == {'rect', 'count'}:
            return [decode(value['rect'])] * value['count']
        return {k: decode(v) for k, v in value.items()}
    return float(value) if value in ('NaN', 'Infinity') else value


def _metadata(extra: dict) -> dict:
    return {'app': APP, 'app_version': __version__, **extra}


def _json(data) -> str:
    return json.dumps(data, indent=1, sort_keys=True) + '\n'


def _json_cases(cases: list[dict]) -> str:
    """One compact line per case, so the long arrays stay readable in a diff."""
    lines = ',\n'.join(json.dumps(case, sort_keys=True, separators=(',', ':')) for case in cases)
    return '{"cases": [\n' + lines + '\n]}\n'


def _save(path: Path, text: str) -> None:
    """Write text with LF line endings on every platform, as the committed files have."""
    path.write_text(text, encoding='utf-8', newline='\n')


def write_fixtures(root: Path, model: Path | None = None) -> list[Path]:
    """Write every fixture under `root` (the repository's `fixtures/` folder); return the paths."""
    written = []
    solver = root / 'solver'
    solver.mkdir(parents=True, exist_ok=True)
    path = solver / 'rows.json'
    _save(path, _json_cases(solver_cases()))
    written.append(path)

    atlas = root / 'atlas'
    atlas.mkdir(parents=True, exist_ok=True)
    cases = []
    for name, case in ATLAS_CASES.items():
        path = atlas / name
        count = write_atlas(path, case['panel'], case['trim'], case['tones'], _metadata(case['metadata']))
        cases.append({'file': name, 'rectangles': count, 'metadata': read_metadata(path),
                      'groups': {k: [list(r) for r in v] for k, v in read_groups(path).items()}})
        written.append(path)
    path = atlas / 'cases.json'
    _save(path, _json({'cases': cases}))
    written.append(path)
    path = atlas / 'refusals.json'
    _save(path, _json({'cases': REFUSALS}))
    written.append(path)

    benchy = root / 'benchy'
    benchy.mkdir(parents=True, exist_ok=True)
    parts = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, marker in (('benchy-atlas.svg', False), ('benchy-with-marker.svg', True)):
            svg = Path(tmp) / name
            count = benchy_atlas(svg, marker, model)
            volumes = part_volumes(svg)
            parts.append({'file': name, 'orientation_marker': marker, 'rectangles': count,
                          'part_volumes_mm3': [round(v, 4) for v in volumes],
                          'total_volume_mm3': round(sum(volumes), 4)})
    path = benchy / 'parts.json'
    _save(path, _json({'parts': ['Color 1 (green)', 'Color 2 (red)', 'Color 3 (orange)',
                                 'Color 4 (yellow)', 'Color 5 (white)'],
                       'files': parts}))
    written.append(path)
    return written
