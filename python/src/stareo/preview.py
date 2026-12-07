"""Print-scale preview images with illustrative colors."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .panel import ROW_MM, ROWS, WIDTH

PIXELS_PER_ROW = 16


def render_rows(rows, palette, path: Path) -> None:
    """Draw each (start, end, level) run as a rectangle, 16 pixels per 0.96 mm row."""
    scale = PIXELS_PER_ROW / ROW_MM
    image = Image.new('RGB', (round(WIDTH * scale), ROWS * PIXELS_PER_ROW))
    draw = ImageDraw.Draw(image)
    for r, row in enumerate(rows):
        for a, b, n in row:
            draw.rectangle((round(a * scale), r * PIXELS_PER_ROW, round(b * scale) - 1,
                            r * PIXELS_PER_ROW + PIXELS_PER_ROW - 1), fill=tuple(palette[n]))
    image.save(path)


def depth_image(depth: np.ndarray, path: Path, low: float = -1., high: float = 1.) -> None:
    """Save depth as 8-bit gray, white nearest: `low` maps to 0 and `high` to 255."""
    gray = np.rint((np.asarray(depth, dtype=np.float64) - low) / (high - low) * 255)
    Image.fromarray(np.clip(gray, 0, 255).astype(np.uint8)).save(path)
