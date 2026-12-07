"""The panel layout every print shares.

All lengths are millimeters, measured from the panel's top-left corner with y
down. The 199.68 x 128.64 mm panel is cut into 134 rows, each 0.96 mm high.
Rows 4 to 123 hold the picture, a 192 x 115.2 mm field inside a 3.84 mm frame.
Rows 128 and 129 hold the two guide marks below the picture.
"""
from __future__ import annotations

WIDTH = 199.68
HEIGHT = 128.64
FIELD_W = 192.
FIELD_H = 115.2
ROW_MM = .96
ROWS = 134
PICTURE_ROWS = range(4, 124)
GUIDE_ROWS = range(128, 130)
FRAME_MM = 3.84
EYE_MM = 63.36
LAYER_MM = .24

# Guide marks 31.68 mm apart, the background separation, each 1.92 mm wide.
GUIDE_MARKS_X = ((82.56, 84.48), (114.24, 116.16))

Interval = tuple[float, float, int]
Row = list[Interval]


def guide_row(level: int) -> Row:
    """A guide-mark row: background level 0 with two marks of `level`."""
    (a1, b1), (a2, b2) = GUIDE_MARKS_X
    return [(0., a1, 0), (a1, b1, level), (b1, a2, 0), (a2, b2, level), (b2, WIDTH, 0)]


def frame_rows(picture: list[Row], guide_level: int, decimals: int | None = None) -> list[Row]:
    """Place 120 picture rows, in field coordinates, inside the panel's frame.

    The frame and the rows outside the picture are background level 0. With
    `decimals`, shifted picture boundaries are rounded to that many places.
    """
    if len(picture) != len(PICTURE_ROWS):
        raise ValueError(f'Expected {len(PICTURE_ROWS)} picture rows, got {len(picture)}')
    right = round(FIELD_W + FRAME_MM, 5)
    rows: list[Row] = []
    for r in range(ROWS):
        if r in PICTURE_ROWS:
            runs = picture[r - PICTURE_ROWS.start]
            if decimals is None:
                shifted = [(a + FRAME_MM, b + FRAME_MM, n) for a, b, n in runs]
            else:
                shifted = [(round(a + FRAME_MM, decimals), round(b + FRAME_MM, decimals), n)
                           for a, b, n in runs]
            rows.append([(0., FRAME_MM, 0)] + shifted + [(right, WIDTH, 0)])
        elif r in GUIDE_ROWS:
            rows.append(guide_row(guide_level))
        else:
            rows.append([(0., WIDTH, 0)])
    return rows


def picture_y(index: int) -> float:
    """The field y coordinate at the middle of picture row `index` (0 at the top)."""
    return (index + .5) * ROW_MM
