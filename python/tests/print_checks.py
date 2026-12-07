"""Checks shared by the tests of built prints: rows, exported layer stacks and Bambu projects."""
from __future__ import annotations

import json
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from stareo.panel import HEIGHT, ROW_MM, WIDTH
from stareo.recipes import stack
from stareo.threemf import NS

M = {'m': NS}


def load_rows(path: Path):
    return json.loads(Path(path).read_text())


def level_at(row, x_mm):
    """The level of the run holding each x, for runs (start, end, level) that tile a row."""
    starts = np.array([a for a, _, _ in row])
    levels = np.array([n for _, _, n in row])
    return levels[np.searchsorted(starts, x_mm, side='right') - 1]


def check_rows_tile_the_panel(rows, min_width: float = 1 - 1e-6, levels=range(9)) -> None:
    """134 rows, each covering 0 to 199.68 mm with no gaps, every run printable."""
    assert len(rows) == 134
    for r, row in enumerate(rows):
        assert abs(row[0][0]) < 1e-9, f'row {r}'
        assert abs(row[-1][1] - WIDTH) < 1e-9, f'row {r}'
        for i, (a, b, level) in enumerate(row):
            assert b - a >= min_width, f'row {r}: run {a}-{b} is narrower than {min_width} mm'
            assert level in levels, f'row {r}: level {level}'
            if i:
                assert abs(a - row[i - 1][1]) < 1e-9, f'row {r}: gap or overlap at {a}'


def read_meshes(path: Path, model: str = '3D/3dmodel.model'):
    """(vertices, triangles) for every mesh in a 3MF model file, in file order."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read(model))
    meshes = []
    for mesh in root.findall('.//m:mesh', M):
        v = np.array([[float(e.attrib[k]) for k in ('x', 'y', 'z')]
                      for e in mesh.find('m:vertices', M)])
        t = np.array([[int(e.attrib[k]) for k in ('v1', 'v2', 'v3')]
                      for e in mesh.find('m:triangles', M)])
        meshes.append((v, t))
    return meshes


def volume(vertices: np.ndarray, triangles: np.ndarray) -> float:
    a, b, c = vertices[triangles[:, 0]], vertices[triangles[:, 1]], vertices[triangles[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6)


def check_layer_stacks(geometry: Path, rows, stack_of=stack, layers: int = 8,
                       schedule: list[set[int]] | None = None) -> None:
    """Every run's exported layers match its recipe, with no gaps, overlaps or extra material.

    Reads each part's boxes back from the 3MF, then walks every run of every
    row: layer k of the run must be exactly the material `stack_of(level)[k]`
    names, and nothing may sit above the stack. `schedule` is the set of
    materials expected on each layer across the whole panel. The total volume
    must equal the runs' stacks.
    """
    bounds, total = [], 0.
    for v, t in read_meshes(geometry):
        np.testing.assert_allclose(v[:, 2] / .24, np.round(v[:, 2] / .24), atol=1e-8)
        boxes = v.reshape(-1, 8, 3)
        bounds.append((boxes.min(axis=1), boxes.max(axis=1)))
        total += volume(v, t)
    found = [set() for _ in range(layers)]
    for r, row in enumerate(rows):
        x = np.array([(a + b) / 2 for a, b, _ in row])
        y = HEIGHT - (r + .5) * ROW_MM
        actual = np.full((layers, len(row)), -1)
        for material, (lo, hi) in enumerate(bounds):
            crossing = (lo[:, 1] < y) & (hi[:, 1] > y)
            for a, b in zip(lo[crossing], hi[crossing]):
                selected = (x > a[0]) & (x < b[0])
                start, end = round(a[2] / .24), round(b[2] / .24)
                assert np.all(actual[start:end, selected] == -1), f'row {r}: overlapping material'
                actual[start:end, selected] = material
                for k in range(start, end):
                    found[k].add(material)
        for i, (_, _, level) in enumerate(row):
            expected = stack_of(level)
            np.testing.assert_array_equal(actual[:len(expected), i], expected, err_msg=f'row {r}')
            assert np.all(actual[len(expected):, i] == -1), f'row {r}: material above the stack'
    if schedule is not None:
        assert found == schedule
    expected_volume = sum((b - a) * ROW_MM * len(stack_of(n)) * .24 for row in rows for a, b, n in row)
    assert abs(total - expected_volume) < 1e-3


def project_parts(project: Path) -> list[list[dict]]:
    """Each object's parts in a Bambu project, as their metadata dictionaries."""
    with zipfile.ZipFile(project) as z:
        root = ET.fromstring(z.read('Metadata/model_settings.config'))
    return [[{e.attrib['key']: e.attrib['value'] for e in part.findall('metadata')}
             for part in obj.findall('part')]
            for obj in root.findall('object')]


def project_settings(project: Path) -> dict:
    with zipfile.ZipFile(project) as z:
        return json.loads(z.read('Metadata/project_settings.config'))
