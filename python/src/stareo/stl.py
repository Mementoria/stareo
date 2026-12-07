"""Reading binary STL files."""
from __future__ import annotations

import struct
from pathlib import Path

import numpy as np


def check_binary_stl(path: Path) -> None:
    """Raise ValueError unless the file's size matches a binary STL's triangle count.

    Reads only the 84-byte header, so it is cheap to call before a long job.
    """
    path = Path(path)
    with path.open('rb') as file:
        header = file.read(84)
    if len(header) < 84:
        raise ValueError(f'{path} is too short to be a binary STL file')
    count = struct.unpack_from('<I', header, 80)[0]
    if path.stat().st_size != 84 + count * 50:
        if header.lstrip().startswith(b'solid'):
            raise ValueError(f'{path} looks like an ASCII STL file; only binary STL is supported')
        raise ValueError(f'{path} is not a binary STL file: its size does not match its triangle count')


def read_stl(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Vertices (n, 3) and triangle indices (m, 3) of a binary STL.

    Vertices closer than 0.00001 apart are merged.
    """
    check_binary_stl(path)
    raw = Path(path).read_bytes()
    dtype = np.dtype([('normal', '<f4', (3,)), ('vertices', '<f4', (3, 3)), ('attr', '<u2')])
    faces = np.frombuffer(raw, dtype=dtype, offset=84)['vertices'].astype(float)
    vertices, inverse = np.unique(np.round(faces.reshape(-1, 3), 5), axis=0, return_inverse=True)
    return vertices, inverse.reshape(-1, 3)
