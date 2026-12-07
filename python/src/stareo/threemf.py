"""Plain multipart 3MF files: one closed box mesh per filament part.

These files hold geometry and a suggested display color per part, but no
printer settings. `stareo.bambu` wraps the same parts in a Bambu Studio
project.
"""
from __future__ import annotations

import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

NS = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
ET.register_namespace('', NS)

# A box is (x, y, z, width, depth, height) in mm.
Box = tuple[float, float, float, float, float, float]
# A part is (name, display color '#RRGGBB', boxes).
Part = tuple[str, str, list[Box]]

FACES = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
         (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5),
         (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]

CONTENT_TYPES = ('<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/'
                 'content-types"><Default Extension="rels" ContentType="application/'
                 'vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" '
                 'ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
ROOT_RELS = ('<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/'
             '2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" '
             'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')


def write_zip(path: Path, entries: dict[str, bytes | str]) -> None:
    """Write a 3MF package with fixed timestamps, so equal content gives equal bytes."""
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)


def box_mesh(boxes: list[Box]) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    """Closed, outward-facing box shells for one part. Boxes must not overlap."""
    vertices, triangles = [], []
    for x, y, z, w, d, h in boxes:
        if min(w, d, h) <= 0:
            raise ValueError('Every box must have positive dimensions')
        offset = len(vertices)
        vertices.extend([(x, y, z), (x + w, y, z), (x + w, y + d, z), (x, y + d, z),
                         (x, y, z + h), (x + w, y, z + h), (x + w, y + d, z + h), (x, y + d, z + h)])
        triangles.extend(tuple(offset + i for i in face) for face in FACES)
    return vertices, triangles


def add_mesh(parent: ET.Element, boxes: list[Box]) -> None:
    """Append a <mesh> for `boxes` to an <object>, with coordinates to five decimals."""
    mesh = ET.SubElement(parent, f'{{{NS}}}mesh')
    verts_el = ET.SubElement(mesh, f'{{{NS}}}vertices')
    tris_el = ET.SubElement(mesh, f'{{{NS}}}triangles')
    vertices, triangles = box_mesh(boxes)
    for v in vertices:
        ET.SubElement(verts_el, f'{{{NS}}}vertex',
                      dict(zip(('x', 'y', 'z'), (f'{c:.5f}' for c in v))))
    for tri in triangles:
        ET.SubElement(tris_el, f'{{{NS}}}triangle',
                      dict(zip(('v1', 'v2', 'v3'), (str(i) for i in tri))))


def write_3mf(path: Path, parts: list[Part]) -> None:
    """Write one assembly of separate parts that keep their shared coordinates."""
    def el(parent, tag, **attrs):
        return ET.SubElement(parent, f'{{{NS}}}{tag}', {k: str(v) for k, v in attrs.items()})

    model = ET.Element(f'{{{NS}}}model', {'unit': 'millimeter', 'xml:lang': 'en-US'})
    resources = el(model, 'resources')
    materials = el(resources, 'basematerials', id=1)
    ids = []
    for i, (name, color, boxes) in enumerate(parts):
        el(materials, 'base', name=name, displaycolor=color + 'FF')
        obj = el(resources, 'object', id=i + 2, type='model', name=name, pid=1, pindex=i)
        add_mesh(obj, boxes)
        ids.append(i + 2)
    assembly_id = len(parts) + 2
    assembly = el(resources, 'object', id=assembly_id, type='model', name=Path(path).stem)
    components = el(assembly, 'components')
    for object_id in ids:
        el(components, 'component', objectid=object_id)
    el(el(model, 'build'), 'item', objectid=assembly_id)
    write_zip(path, {'[Content_Types].xml': CONTENT_TYPES, '_rels/.rels': ROOT_RELS,
                     '3D/3dmodel.model': ET.tostring(model, encoding='utf-8', xml_declaration=True)})
