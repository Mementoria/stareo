"""Plain multipart 3MF files: closed box meshes and the package that holds them."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter

import numpy as np
import pytest
from print_checks import M, read_meshes, volume

from stareo.threemf import NS, box_mesh, write_3mf

BOXES = [(0., 0., 0., 10., 5., .96), (12.5, 1., .96, 2., 3., .24), (1 / 3, 7., 1.2, 1.234567, .96, .24)]
PARTS = [
    ('Green', '#3F8E43', [(0., 0., 0., 20., 10., .96)]),
    ('Red', '#C12E1F', [(1 / 3, 0., .96, 2., 5., .24), (4., 0., .96, 1.234567, 5., .24)]),
    ('White', '#FFFFFF', [(8., 2., .96, 3., .96, .24), (8., 2., 1.2, 3., .96, .24)]),
]
CONTENT_TYPES_NS = '{http://schemas.openxmlformats.org/package/2006/content-types}'
RELS_NS = '{http://schemas.openxmlformats.org/package/2006/relationships}'
FIVE_DECIMALS = re.compile(r'-?\d+\.\d{5}')


def box_volume(boxes) -> float:
    return sum(w * h * d for _, _, _, w, h, d in boxes)


def written_volume(boxes) -> float:
    """The volume of `boxes` once their corners are written to five decimals."""
    def side(start, size):
        return round(start + size, 5) - round(start, 5)
    return sum(side(x, w) * side(y, h) * side(z, d) for x, y, z, w, h, d in boxes)


@pytest.fixture(scope='module')
def package(tmp_path_factory):
    path = tmp_path_factory.mktemp('first') / 'panel.3mf'
    write_3mf(path, PARTS)
    return path


@pytest.fixture(scope='module')
def model(package) -> ET.Element:
    with zipfile.ZipFile(package) as z:
        return ET.fromstring(z.read('3D/3dmodel.model'))


class TestBoxMesh:
    def test_eight_vertices_and_twelve_triangles_per_box(self):
        vertices, triangles = box_mesh(BOXES)
        assert len(vertices) == 8 * len(BOXES)
        assert len(triangles) == 12 * len(BOXES)
        assert all(0 <= i < len(vertices) for t in triangles for i in t)

    def test_each_box_spans_its_corners(self):
        vertices, _ = box_mesh(BOXES)
        corners = np.array(vertices).reshape(-1, 8, 3)
        for (x, y, z, w, h, d), box in zip(BOXES, corners):
            np.testing.assert_allclose(box.min(axis=0), (x, y, z))
            np.testing.assert_allclose(box.max(axis=0), (x + w, y + h, z + d))

    def test_every_edge_is_shared_by_two_triangles_in_opposite_directions(self):
        _, triangles = box_mesh(BOXES)
        directed = Counter()
        for a, b, c in triangles:
            for edge in ((a, b), (b, c), (c, a)):
                directed[edge] += 1
        assert set(directed.values()) == {1}
        assert all(directed[b, a] == 1 for a, b in directed)

    def test_every_face_points_away_from_its_box(self):
        vertices, triangles = box_mesh(BOXES)
        v = np.array(vertices)
        for i, (a, b, c) in enumerate(triangles):
            center = v[8 * (i // 12):8 * (i // 12) + 8].mean(axis=0)
            normal = np.cross(v[b] - v[a], v[c] - v[a])
            assert np.dot((v[a] + v[b] + v[c]) / 3 - center, normal) > 0, f'triangle {i}'

    def test_signed_volume_equals_the_box_volumes(self):
        vertices, triangles = box_mesh(BOXES)
        assert volume(np.array(vertices), np.array(triangles)) == pytest.approx(box_volume(BOXES))
        for box in BOXES:
            v, t = box_mesh([box])
            assert volume(np.array(v), np.array(t)) == pytest.approx(box_volume([box]))

    def test_no_boxes_give_an_empty_mesh(self):
        assert box_mesh([]) == ([], [])

    @pytest.mark.parametrize('box', [(0, 0, 0, 0, 1, 1), (0, 0, 0, 1, -1, 1), (0, 0, 0, 1, 1, 0),
                                     (0, 0, 0, -2, -2, -2)])
    def test_rejects_non_positive_sizes(self, box):
        with pytest.raises(ValueError):
            box_mesh([box])
        with pytest.raises(ValueError):
            box_mesh([BOXES[0], box])


class TestWrite3mf:
    def test_the_same_parts_give_the_same_bytes(self, package, tmp_path):
        again = tmp_path / 'panel.3mf'
        write_3mf(again, PARTS)
        assert again.read_bytes() == package.read_bytes()

    def test_entries_have_fixed_timestamps(self, package):
        with zipfile.ZipFile(package) as z:
            infos = z.infolist()
        assert [info.filename for info in infos] == ['[Content_Types].xml', '_rels/.rels', '3D/3dmodel.model']
        assert {info.date_time for info in infos} == {(1980, 1, 1, 0, 0, 0)}

    def test_every_entry_parses_as_xml(self, package):
        with zipfile.ZipFile(package) as z:
            types = ET.fromstring(z.read('[Content_Types].xml'))
            rels = ET.fromstring(z.read('_rels/.rels'))
            ET.fromstring(z.read('3D/3dmodel.model'))
        defaults = {e.get('Extension'): e.get('ContentType') for e in types.iter(f'{CONTENT_TYPES_NS}Default')}
        assert defaults == {'rels': 'application/vnd.openxmlformats-package.relationships+xml',
                            'model': 'application/vnd.ms-package.3dmanufacturing-3dmodel+xml'}
        assert [r.get('Target') for r in rels.iter(f'{RELS_NS}Relationship')] == ['/3D/3dmodel.model']

    def test_model_is_in_millimeters(self, model):
        assert model.tag == f'{{{NS}}}model'
        assert model.get('unit') == 'millimeter'

    def test_one_material_per_part_with_its_display_color(self, model):
        materials = model.find('m:resources/m:basematerials', M)
        assert materials.get('id') == '1'
        assert [(b.get('name'), b.get('displaycolor')) for b in materials.findall('m:base', M)] == [
            ('Green', '#3F8E43FF'), ('Red', '#C12E1FFF'), ('White', '#FFFFFFFF')]

    def test_one_object_per_part_plus_an_assembly(self, model):
        objects = model.findall('m:resources/m:object', M)
        assert [o.get('id') for o in objects] == ['2', '3', '4', '5']
        assert [o.get('name') for o in objects] == ['Green', 'Red', 'White', 'panel']
        for index, part in enumerate(objects[:3]):
            assert part.get('type') == 'model'
            assert (part.get('pid'), part.get('pindex')) == ('1', str(index))
            assert part.find('m:mesh', M) is not None
            assert part.find('m:components', M) is None
        assembly = objects[3]
        assert assembly.find('m:mesh', M) is None
        assert [c.get('objectid') for c in assembly.findall('m:components/m:component', M)] == ['2', '3', '4']
        assert [i.get('objectid') for i in model.findall('m:build/m:item', M)] == ['5']

    def test_meshes_hold_each_part_with_its_volume(self, package):
        meshes = read_meshes(package)
        assert len(meshes) == len(PARTS)
        for (name, _, boxes), (v, t) in zip(PARTS, meshes):
            assert len(v) == 8 * len(boxes), name
            assert len(t) == 12 * len(boxes), name
            assert volume(v, t) == pytest.approx(written_volume(boxes), abs=1e-9), name

    def test_coordinates_keep_five_decimals(self, model):
        vertices = model.findall('.//m:vertex', M)
        values = [vertex.get(axis) for vertex in vertices for axis in 'xyz']
        assert all(FIVE_DECIMALS.fullmatch(value) for value in values)
        xs = {vertex.get('x') for vertex in vertices}
        assert {'0.33333', '2.33333', '5.23457', '20.00000'} <= xs
