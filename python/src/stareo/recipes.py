"""The five-filament construction: nine tone levels built from 0.24 mm layers.

Every region starts with four green foundation layers (0.96 mm). Red, orange
and yellow then advance one layer each, so a region's base color is the last
of them it reaches. A tint adds exactly one white layer on top. White regions,
such as the guide marks, have four white layers straight over the green.

| Level | Base   | White layers |
|-------|--------|--------------|
| 0, 1  | green  | 0, 1         |
| 2, 3  | red    | 0, 1         |
| 4, 5  | orange | 0, 1         |
| 6, 7  | yellow | 0, 1         |
| 8     | green  | 4            |
"""
from __future__ import annotations

import numpy as np

from .panel import LAYER_MM
from .threemf import Box, Part

# Filament name and display color. Indices 0 to 4 are the materials of `stack()`.
FILAMENTS = [('Green', '#3F8E43'), ('Red', '#C12E1F'), ('Orange', '#FF9016'),
             ('Yellow', '#F4EE2A'), ('White', '#FFFFFF')]
WHITE = 4
# (base color index 0-3, white layers) for each tone level.
RECIPES = [(base, white) for base in range(4) for white in (0, 1)] + [(0, 4)]
WHITE_RECIPE = 8
FOUNDATION_LAYERS = 4
# The paper-white that preview tints mix toward, and how far each tint goes.
PREVIEW_WHITE = np.array([246, 246, 240])
PREVIEW_MIX = {0: 0, 1: .38, 4: 1}


def stack(recipe: int) -> list[int]:
    """Material index for each 0.24 mm layer of a tone level, bottom first."""
    base, white = RECIPES[recipe]
    return [0] * FOUNDATION_LAYERS + list(range(1, base + 1)) + [WHITE] * white


def parts_for(rows, width: float, height: float, row_height: float,
              colors: list[str] | None = None) -> list[Part]:
    """Box parts for every material, from rows of (start, end, level) runs.

    Row 0 is the top of the panel. The green foundation is one slab under the
    whole panel; touching runs in a row that share a layer's material merge
    into one box. `colors` replaces the filaments' display colors.
    """
    boxes: list[list[Box]] = [[(0, 0, 0, width, height, .96)], [], [], [], []]
    for layer in range(4, 8):
        for material in range(1, 5):
            for r, row in enumerate(rows):
                runs: list[tuple[float, float]] = []
                for a, b, recipe in row:
                    s = stack(recipe)
                    if layer >= len(s) or s[layer] != material:
                        continue
                    a, b = round(a, 5), round(b, 5)
                    if runs and abs(runs[-1][1] - a) < 1e-6:
                        runs[-1] = (runs[-1][0], b)
                    else:
                        runs.append((a, b))
                for a, b in runs:
                    boxes[material].append((a, round(height - (r + 1) * row_height, 5),
                                            round(layer * LAYER_MM, 5), round(b - a, 5),
                                            row_height, .24))
    colors = colors or [color for _, color in FILAMENTS]
    return [(name, color, part) for (name, _), color, part in zip(FILAMENTS, colors, boxes)]


def preview_palette(colors: list[str] | None = None) -> list[tuple[int, int, int]]:
    """Illustrative RGB for each tone level: the base color mixed toward white."""
    colors = colors or [color for _, color in FILAMENTS]
    palette = []
    for base, white in RECIPES:
        rgb = np.array([int(colors[base][i:i + 2], 16) for i in (1, 3, 5)])
        mix = PREVIEW_MIX[white]
        palette.append(tuple(int(v) for v in rgb * (1 - mix) + PREVIEW_WHITE * mix))
    return palette
