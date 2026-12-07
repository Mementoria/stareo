"""Bambu Studio projects: the listing's settings, filament slots and the project package."""
from __future__ import annotations

import hashlib
import json
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import pytest
from print_checks import M, project_parts, read_meshes, volume

from stareo.bambu import (APPLICATION, PLATE_ORIGIN_MM, PLATE_STRIDE_MM, PRINTED_BENCHY_SETTINGS, SLOTS,
                          Plate, ProjectPart, listing_settings, plate_for, project_settings, write_project)
from stareo.panel import ROW_MM
from stareo.recipes import FILAMENTS, parts_for
from stareo.threemf import NS

DATA = Path(__file__).resolve().parent / 'data'
PUBLISHED = json.loads((DATA / 'published-sunset-benchy.json').read_text())
# SHA-256 of the project settings saved with the printed real-model Benchy's project.
PRINTED_BENCHY_SETTINGS_SHA256 = '0011c74eab734e99c4baedf60af569cbdf655e4a06e70f22b55fac2fcf78002c'
P = '{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}'
CONTENT_TYPES_NS = '{http://schemas.openxmlformats.org/package/2006/content-types}'
RELS_NS = '{http://schemas.openxmlformats.org/package/2006/relationships}'
MODEL_REL = 'http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel'
IDENTITY = '1 0 0 0 1 0 0 0 1 0 0 0'

FIRST = [
    ProjectPart('Green', [(0., 0., 0., 20., 10., .96)], 5),
    ProjectPart('Red', [(1., 1., .96, 2., .96, .24)], 2),
    ProjectPart('Orange', [(4., 1., .96, 2., .96, .24), (4., 1., 1.2, 2., .96, .24)], 3),
    ProjectPart('Yellow', [(7., 2., 1.44, 1.5, .96, .24)], 4),
    ProjectPart('White', [(10., 3., .96, 2., .96, .24), (13., 3., .96, 1., .96, .24)], 1),
]
SECOND = [
    ProjectPart('Green', [(0., 0., 0., 20., 10., .96)], 5),
    ProjectPart('Red', [(1., 1., .96, 3., .96, .24)], 2),
    ProjectPart('Orange', [(5., 1., 1.2, 3., .96, .24)], 3),
    ProjectPart('Yellow', [(9., 1., 1.44, 3., .96, .24)], 4),
]
PLATES = [
    Plate('Test panel', FIRST, plate_name='Five colors'),
    Plate('Test panel', SECOND, plate_name='Four colors', filament_map_mode='Auto For Flush',
          filament_maps=['1', '2', '1', '2', '1']),
]
ENTRIES = ['[Content_Types].xml', '_rels/.rels', '3D/3dmodel.model', '3D/Objects/object_1.model',
           '3D/Objects/object_2.model', '3D/_rels/3dmodel.model.rels', 'Metadata/model_settings.config',
           'Metadata/project_settings.config']


def box_volume(boxes) -> float:
    return sum(w * h * d for _, _, _, w, h, d in boxes)


@pytest.fixture(scope='module')
def settings() -> bytes:
    return project_settings(PRINTED_BENCHY_SETTINGS)


@pytest.fixture(scope='module')
def project(tmp_path_factory, settings) -> Path:
    path = tmp_path_factory.mktemp('first') / 'test-bambu.3mf'
    write_project(path, PLATES, settings)
    return path


def read(project: Path, name: str) -> bytes:
    with zipfile.ZipFile(project) as z:
        return z.read(name)


def metadata(element) -> dict[str, str]:
    return {e.get('key'): e.get('value') for e in element.findall('metadata')}


class TestSettings:
    def test_no_changes_return_the_data_file_unchanged(self, repo):
        raw = (repo / 'python' / 'src' / 'stareo' / 'data' / 'x2d-project-settings.json').read_bytes()
        assert listing_settings() == raw
        assert project_settings() == raw
        assert project_settings({}) == raw

    def test_the_data_file_is_the_listing_file_byte_for_byte(self):
        assert hashlib.sha256(listing_settings()).hexdigest() == PUBLISHED['project_settings_sha256']

    def test_the_printed_benchy_changes_give_its_saved_settings_byte_for_byte(self):
        printed = project_settings(PRINTED_BENCHY_SETTINGS)
        assert hashlib.sha256(printed).hexdigest() == PRINTED_BENCHY_SETTINGS_SHA256

    def test_the_listing_yellow(self):
        settings = json.loads(listing_settings())
        assert settings['filament_colour'][3] == '#FEC600'

    def test_slots_hold_the_filament_colors_with_white_on_the_auxiliary_nozzle(self):
        settings = json.loads(listing_settings())
        assert SLOTS == [5, 2, 3, 4, 1]
        for (name, color), slot in zip(FILAMENTS, SLOTS):
            expected = '#FEC600' if name == 'Yellow' else color
            assert settings['filament_colour'][slot - 1] == expected, name
            assert settings['filament_map'][slot - 1] == ('2' if name == 'White' else '1'), name
        assert Plate('x', []).filament_maps == settings['filament_map']

    def test_changes_are_applied_and_nothing_else_moves(self):
        listing = json.loads(listing_settings())
        changed = json.loads(project_settings({'infill_direction': '90', 'wall_loops': '3'}))
        assert changed['infill_direction'] == '90'
        assert changed['wall_loops'] == '3'
        assert list(changed) == list(listing)
        assert {k: v for k, v in changed.items() if k not in ('infill_direction', 'wall_loops')} == \
               {k: v for k, v in listing.items() if k not in ('infill_direction', 'wall_loops')}

    def test_changes_keep_the_listing_layout(self):
        listing = json.loads(listing_settings())
        assert project_settings({'infill_direction': listing['infill_direction']}) == listing_settings()

    def test_the_printed_benchy_changes_apply_with_matching_types(self):
        listing = json.loads(listing_settings())
        printed = json.loads(project_settings(PRINTED_BENCHY_SETTINGS))
        for key, value in PRINTED_BENCHY_SETTINGS.items():
            assert printed[key] == value, key
            assert type(value) is type(listing[key]), key
        assert printed['filament_colour'] == [FILAMENTS[SLOTS.index(slot)][1] for slot in range(1, 6)]
        assert printed['initial_layer_print_height'] == '0.24'

    def test_an_unknown_key_raises_key_error(self):
        with pytest.raises(KeyError, match='no_such_setting'):
            project_settings({'no_such_setting': '1'})
        with pytest.raises(KeyError, match='no_such_setting'):
            project_settings({'infill_direction': '90', 'no_such_setting': '1'})


class TestPlateFor:
    def test_parts_take_their_slots_in_material_order(self):
        recipe_parts = parts_for([[(0., 1., 7), (1., 2., 8), (2., 4., 3)]], 4., ROW_MM, ROW_MM)
        plate = plate_for('Panel', recipe_parts)
        assert plate.object_name == 'Panel'
        assert [(p.name, p.slot) for p in plate.parts] == [
            ('Green', 5), ('Red', 2), ('Orange', 3), ('Yellow', 4), ('White', 1)]
        assert [p.boxes for p in plate.parts] == [boxes for _, _, boxes in recipe_parts]
        assert (plate.plate_name, plate.filament_map_mode, plate.filament_maps) == (
            '', 'Manual', ['2', '1', '1', '1', '1'])

    def test_four_parts_and_plate_options(self):
        recipe_parts = parts_for([[(0., 4., 6)]], 4., ROW_MM, ROW_MM)[:4]
        plate = plate_for('Panel', recipe_parts, plate_name='4 Colors', filament_map_mode='Auto For Flush')
        assert [p.slot for p in plate.parts] == [5, 2, 3, 4]
        assert (plate.plate_name, plate.filament_map_mode) == ('4 Colors', 'Auto For Flush')


class TestWriteProject:
    def test_entries(self, project):
        with zipfile.ZipFile(project) as z:
            assert sorted(z.namelist()) == sorted(ENTRIES)
            assert {info.date_time for info in z.infolist()} == {(1980, 1, 1, 0, 0, 0)}

    def test_content_types(self, project):
        types = ET.fromstring(read(project, '[Content_Types].xml'))
        defaults = {e.get('Extension'): e.get('ContentType') for e in types.iter(f'{CONTENT_TYPES_NS}Default')}
        assert defaults == {'rels': 'application/vnd.openxmlformats-package.relationships+xml',
                            'model': 'application/vnd.ms-package.3dmanufacturing-3dmodel+xml',
                            'png': 'image/png', 'gcode': 'text/x.gcode'}

    def test_root_relationship_points_at_the_main_model(self, project):
        rels = ET.fromstring(read(project, '_rels/.rels')).findall(f'{RELS_NS}Relationship')
        assert [(r.get('Target'), r.get('Type')) for r in rels] == [('/3D/3dmodel.model', MODEL_REL)]

    def test_model_relationships_point_at_each_object_file(self, project):
        rels = ET.fromstring(read(project, '3D/_rels/3dmodel.model.rels')).findall(f'{RELS_NS}Relationship')
        assert [(r.get('Target'), r.get('Type')) for r in rels] == [
            ('/3D/Objects/object_1.model', MODEL_REL), ('/3D/Objects/object_2.model', MODEL_REL)]
        assert len({r.get('Id') for r in rels}) == 2

    def test_main_model_names_bambu_studio_as_its_writer(self, project):
        model = ET.fromstring(read(project, '3D/3dmodel.model'))
        assert model.get('unit') == 'millimeter'
        assert model.get('requiredextensions') == 'p'
        assert {m.get('name'): m.text for m in model.findall('m:metadata', M)} == {
            'Application': APPLICATION, 'BambuStudio:3mfVersion': '1'}
        assert APPLICATION.startswith('BambuStudio-')

    def test_one_object_per_plate_after_its_parts(self, project):
        model = ET.fromstring(read(project, '3D/3dmodel.model'))
        objects = model.findall('m:resources/m:object', M)
        assert [o.get('id') for o in objects] == ['6', '11']
        expected = {'6': (['1', '2', '3', '4', '5'], '/3D/Objects/object_1.model'),
                    '11': (['7', '8', '9', '10'], '/3D/Objects/object_2.model')}
        for obj in objects:
            assert obj.get('type') == 'model'
            assert obj.find('m:mesh', M) is None
            components = obj.findall('m:components/m:component', M)
            ids, path = expected[obj.get('id')]
            assert [c.get('objectid') for c in components] == ids
            assert {c.get(f'{P}path') for c in components} == {path}
            assert {c.get('transform') for c in components} == {IDENTITY}

    def test_build_items_place_each_plate_one_stride_to_the_right(self, project):
        model = ET.fromstring(read(project, '3D/3dmodel.model'))
        items = model.findall('m:build/m:item', M)
        assert [i.get('objectid') for i in items] == ['6', '11']
        assert {i.get('printable') for i in items} == {'1'}
        transforms = np.array([[float(v) for v in i.get('transform').split()] for i in items])
        np.testing.assert_array_equal(transforms[:, :9], [[1, 0, 0, 0, 1, 0, 0, 0, 1]] * 2)
        np.testing.assert_allclose(transforms[0, 9:], [PLATE_ORIGIN_MM[0], PLATE_ORIGIN_MM[1], 0])
        np.testing.assert_allclose(transforms[1, 9:] - transforms[0, 9:], [307.2, 0, 0], atol=1e-6)
        assert PLATE_STRIDE_MM == 307.2

    def test_every_uuid_is_valid_and_distinct(self, project):
        model = ET.fromstring(read(project, '3D/3dmodel.model'))
        ids = [e.get(f'{P}UUID') for e in model.iter() if e.get(f'{P}UUID') is not None]
        # The build, two objects, nine components and two items.
        assert len(ids) == 14
        assert len(set(ids)) == len(ids)
        for value in ids:
            assert str(uuid.UUID(value)) == value

    @pytest.mark.parametrize('index, plate, first_id',
                             [(1, PLATES[0], 1), (2, PLATES[1], 7)])
    def test_object_files_hold_the_named_part_meshes(self, project, index, plate, first_id):
        name = f'3D/Objects/object_{index}.model'
        model = ET.fromstring(read(project, name))
        objects = model.findall('m:resources/m:object', M)
        assert [(o.get('id'), o.get('name')) for o in objects] == [
            (str(first_id + k), part.name) for k, part in enumerate(plate.parts)]
        assert model.find('m:build', M) is None
        meshes = read_meshes(project, name)
        assert len(meshes) == len(plate.parts)
        for part, (v, t) in zip(plate.parts, meshes):
            assert len(v) == 8 * len(part.boxes), part.name
            assert volume(v, t) == pytest.approx(box_volume(part.boxes)), part.name

    def test_model_settings_objects_and_parts(self, project):
        config = ET.fromstring(read(project, 'Metadata/model_settings.config'))
        assert config.tag == 'config'
        assert [child.tag for child in config] == ['object', 'object', 'plate', 'plate']
        objects = config.findall('object')
        assert [o.get('id') for o in objects] == ['6', '11']
        for obj in objects:
            assert metadata(obj) == {'name': 'Test panel', 'extruder': '5'}
        assert [[(p.get('id'), p.get('subtype')) for p in o.findall('part')] for o in objects] == [
            [(str(i), 'normal_part') for i in range(1, 6)], [(str(i), 'normal_part') for i in range(7, 11)]]
        assert project_parts(project) == [
            [{'name': p.name, 'extruder': str(p.slot)} for p in plate.parts] for plate in PLATES]

    def test_model_settings_plates(self, project):
        config = ET.fromstring(read(project, 'Metadata/model_settings.config'))
        plates = config.findall('plate')
        assert [metadata(p) for p in plates] == [
            {'plater_id': '1', 'plater_name': 'Five colors', 'locked': 'false',
             'filament_map_mode': 'Manual', 'filament_maps': '2 1 1 1 1'},
            {'plater_id': '2', 'plater_name': 'Four colors', 'locked': 'false',
             'filament_map_mode': 'Auto For Flush', 'filament_maps': '1 2 1 2 1'}]
        assert [metadata(p.find('model_instance')) for p in plates] == [
            {'object_id': '6', 'instance_id': '0'}, {'object_id': '11', 'instance_id': '0'}]

    def test_project_settings_pass_through_unchanged(self, project, settings):
        assert read(project, 'Metadata/project_settings.config') == settings

    def test_any_settings_bytes_pass_through(self, tmp_path):
        path = tmp_path / 'listing.3mf'
        write_project(path, PLATES[:1], listing_settings())
        assert read(path, 'Metadata/project_settings.config') == listing_settings()

    def test_every_xml_entry_parses(self, project):
        for name in ENTRIES[:-1]:
            ET.fromstring(read(project, name))

    def test_the_same_input_gives_the_same_bytes(self, project, settings, tmp_path):
        again = tmp_path / project.name
        write_project(again, PLATES, settings)
        assert again.read_bytes() == project.read_bytes()

    def test_main_model_uses_the_core_namespace(self, project):
        assert ET.fromstring(read(project, '3D/3dmodel.model')).tag == f'{{{NS}}}model'
