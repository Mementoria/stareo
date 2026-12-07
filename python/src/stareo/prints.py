"""Print files for a five-filament panel.

`write_print` writes, into one folder:

- `<name>-geometry.3mf`: the five parts as plain geometry;
- `<name>-bambu.3mf`: the same parts as a Bambu Studio project (see `stareo.bambu`);
- a preview image with illustrative colors;
- `depth-reference.png`: the encoded depth, white nearest and the background
  mid-gray;
- `pattern.json`: every row's (start, end, level) runs, top row first;
- `manifest.json`: the construction and the numbers that describe the print.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .bambu import PRINTED_BENCHY_SETTINGS, plate_for, project_settings, write_project
from .panel import HEIGHT, ROW_MM, WIDTH
from .preview import depth_image, render_rows
from .recipes import FILAMENTS, RECIPES, parts_for, preview_palette, stack
from .solver import RowSettings, StereoRow
from .threemf import write_3mf


def construction() -> dict:
    """The layer construction every five-filament print shares, for manifests."""
    stacks = [stack(i) for i in range(len(RECIPES))]
    return {
        'size_mm': [WIDTH, HEIGHT, 1.92], 'layer_height_mm': .24, 'first_layer_mm': .24,
        'foundation_layers': 4, 'max_tint_white_layers': 1,
        'white_pixel_stack': ['Green'] * 4 + ['White'] * 4,
        'recipes': [{'base': FILAMENTS[b][0], 'white_layers': w} for b, w in RECIPES],
        'layer_materials': [[FILAMENTS[m][0] for m in sorted({s[k] for s in stacks if len(s) > k})]
                            for k in range(8)],
    }


def solver_stats(settings: RowSettings, separations: np.ndarray, seed: int) -> dict:
    """Manifest numbers for rows from `stareo.solver.solve_row`."""
    return {
        'eye_mm': settings.eye_mm, 'background_separation_mm': settings.eye_mm / 2,
        'grid_mm': settings.grid_mm, 'seed': seed,
        'min_run_mm': settings.min_run_mm, 'seed_run_mm': list(settings.seed_run_mm),
        'visible_pairs': int(len(separations)),
        'separation_range_mm': [round(float(separations.min()), 4), round(float(separations.max()), 4)],
        'distinct_separations': int(len(np.unique(np.round(separations, 6)))),
    }


def separations_of(solved: list[StereoRow]) -> np.ndarray:
    """Every visible pair's separation, in mm, across solved rows."""
    return np.concatenate([row.pairs[:, 1] - row.pairs[:, 0] for row in solved])


def write_print(out: Path, name: str, rows, *, depth_reference: np.ndarray,
                depth_range: tuple[float, float] = (-1., 1.), preview_name: str,
                opposite_depth: bool, subject: str, stereo: dict,
                colors: list[str] | None = None) -> dict:
    """Write every print file for `rows` into `out` and return the manifest."""
    out.mkdir(parents=True, exist_ok=True)
    parts = parts_for(rows, WIDTH, HEIGHT, ROW_MM, colors)
    write_3mf(out / f'{name}-geometry.3mf', parts)
    write_project(out / f'{name}-bambu.3mf', [plate_for(name, parts)],
                  project_settings(PRINTED_BENCHY_SETTINGS))
    render_rows(rows, preview_palette(colors), out / preview_name)
    depth_image(depth_reference, out / 'depth-reference.png', *depth_range)
    (out / 'pattern.json').write_text(json.dumps(rows), encoding='utf-8', newline='\n')
    widths = [b - a for row in rows[4:124] for a, b, _ in row]
    manifest = {
        **construction(),
        'opposite_depth': opposite_depth,
        'stereo': stereo,
        'region_width_mm': {'minimum': round(min(widths), 4), 'mean': round(float(np.mean(widths)), 4),
                            'longest': round(max(widths), 4)},
        'subject': subject,
        'status': 'Unsliced. Preview colors are illustrative.',
    }
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
    return manifest
