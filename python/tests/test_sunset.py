"""The Sunset Benchy: recoloring, the four-color reduction, and the rebuilt two-plate listing project."""
from __future__ import annotations

import hashlib
import json
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import pytest
from print_checks import M, check_layer_stacks, load_rows, project_settings, read_meshes, volume

from stareo import benchy_drawn, sunset
from stareo.panel import FRAME_MM, PICTURE_ROWS
from stareo.recipes import RECIPES, WHITE_RECIPE
from stareo.threemf import NS

DATA = Path(__file__).resolve().parent / 'data'
PUBLISHED = json.loads((DATA / 'published-sunset-benchy.json').read_text())
PRODUCTION = '{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}'
NINE_RECIPE_SCHEDULE = [{0}] * 4 + [{1, 4}, {2, 4}, {3, 4}] + [{4}]
FOUR_COLOR_SCHEDULE = [{0}] * 4 + [{1}, {2}, {3}]
MIDDLE_ROW = 64


def four_color_stack(level: int) -> list[int]:
    """Green foundation, then red, orange and yellow up to the level's solid color."""
    return [0] * 4 + list(range(1, level + 1))


def as_json(rows):
    """Rows as they read back from a pattern file: lists, not tuples."""
    return json.loads(json.dumps(rows))


@pytest.fixture(scope='module')
def source():
    """The opposite-depth hand-drawn Benchy that the sunset recolors."""
    return benchy_drawn.make_rows(opposite_depth=True)


@pytest.fixture(scope='module')
def recolored(source):
    return sunset.recolor(source)


@pytest.fixture(scope='module')
def folder(build_print) -> Path:
    return build_print('sunset-benchy')


class TestRecolor:
    def test_every_boundary_stays_and_each_level_maps_one_way_per_row(self, source, recolored):
        assert len(recolored) == len(source)
        for r, (old, new) in enumerate(zip(source, recolored)):
            assert [(a, b) for a, b, _ in old] == [(a, b) for a, b, _ in new], f'row {r}'
            if r not in PICTURE_ROWS:
                assert new == old, f'row {r}'
                continue
            assert new[0] == old[0] and new[-1] == old[-1], f'row {r}: the frame changed'
            mapping: dict[int, set[int]] = {}
            for (_, _, n), (_, _, m) in zip(old[1:-1], new[1:-1]):
                mapping.setdefault(n, set()).add(m)
            assert all(len(levels) == 1 for levels in mapping.values()), f'row {r}'

    def test_each_picture_row_keeps_at_least_three_levels(self, recolored):
        for r in PICTURE_ROWS:
            assert len({n for _, _, n in recolored[r][1:-1]}) >= 3, f'row {r}'

    def test_the_same_seed_gives_the_same_rows(self, source, recolored):
        assert sunset.recolor(source) == recolored

    def test_verify_accepts_the_recolored_rows(self, source, recolored):
        assert sunset.verify(source, recolored) == len(PICTURE_ROWS) * 400

    def test_verify_rejects_a_moved_boundary(self, source, recolored):
        moved = [list(row) for row in recolored]
        (a, b, n), (c, d, m) = moved[MIDDLE_ROW][5:7]
        moved[MIDDLE_ROW][5:7] = [(a, b + .1, n), (c + .1, d, m)]
        with pytest.raises(AssertionError, match='boundaries moved'):
            sunset.verify(source, moved)

    def test_verify_rejects_a_broken_stereo_pair(self, source, recolored):
        broken = [list(row) for row in recolored]
        row = broken[MIDDLE_ROW]
        # The run under the middle of the field, well inside the sampled pairs.
        k = next(i for i, (a, b, _) in enumerate(row) if a <= FRAME_MM + 96 < b)
        a, b, n = row[k]
        row[k] = (a, b, (n + 1) % len(RECIPES))
        with pytest.raises(AssertionError):
            sunset.verify(source, broken)
        # As their own source, the broken rows keep every boundary and map each
        # level to itself, so only the stereo-pair check is left to fail.
        with pytest.raises(AssertionError):
            sunset.verify(broken, broken)


class TestFourColor:
    def test_pale_tones_become_their_base_and_white_becomes_yellow(self):
        assert sunset.FOUR_COLOR_LEVELS[:8] == [base for base, _ in RECIPES[:8]]
        assert sunset.FOUR_COLOR_LEVELS[WHITE_RECIPE] == 3

    def test_levels_run_from_0_to_3_and_boundaries_stay(self, recolored):
        reduced = sunset.four_color(recolored)
        assert {n for row in reduced for _, _, n in row} <= set(range(4))
        for old, new in zip(recolored, reduced):
            assert [(a, b, sunset.FOUR_COLOR_LEVELS[n]) for a, b, n in old] == new

    def test_the_reduction_keeps_every_stereo_pair(self, recolored):
        assert sunset.verify(recolored, sunset.four_color(recolored)) == len(PICTURE_ROWS) * 400


class TestWeights:
    def test_weights_are_a_distribution_over_nine_levels(self):
        for height in np.linspace(0, 1, 121):
            w = sunset.weights(height)
            assert w.shape == (9,)
            assert np.all(w >= 0), height
            assert w.sum() == pytest.approx(1), height

    def test_sky_at_the_top_and_water_at_the_bottom(self):
        top, bottom = sunset.weights(0), sunset.weights(1)
        assert top[:2].sum() == 0
        assert bottom[2:6].sum() == 0
        assert int(np.argmax(bottom)) == 0


def transform(text: str) -> tuple[np.ndarray, np.ndarray]:
    """A 3MF transform's 3 x 3 matrix and translation, for points as row vectors."""
    values = np.array([float(v) for v in text.split()])
    return values[:9].reshape(3, 3), values[9:]


def object_mesh(model: ET.Element, object_id: str) -> tuple[np.ndarray, np.ndarray]:
    for obj in model.iter(f'{{{NS}}}object'):
        if obj.get('id') == object_id:
            mesh = obj.find('m:mesh', M)
            v = np.array([[float(e.get(k)) for k in ('x', 'y', 'z')] for e in mesh.find('m:vertices', M)])
            t = np.array([[int(e.get(k)) for k in ('v1', 'v2', 'v3')] for e in mesh.find('m:triangles', M)])
            return v, t
    raise KeyError(f'No mesh object {object_id}')


def read_plates(project: Path) -> list[dict]:
    """Each plate of a Bambu project: its name, map mode, placed parts and their facts.

    Part vertices go through the component and build item transforms. Bounds
    are relative to the lowest corner of the object's parts together.
    """
    with zipfile.ZipFile(project) as z:
        main = ET.fromstring(z.read('3D/3dmodel.model'))
        config = ET.fromstring(z.read('Metadata/model_settings.config'))
        models: dict[str, ET.Element] = {}
        for component in main.iter(f'{{{NS}}}component'):
            path = component.get(f'{PRODUCTION}path')
            if path not in models:
                models[path] = ET.fromstring(z.read(path.lstrip('/')))
    objects = {obj.get('id'): obj for obj in main.find('m:resources', M).findall('m:object', M)}
    items = {item.get('objectid'): transform(item.get('transform'))
             for item in main.find('m:build', M).findall('m:item', M)}
    settings = {obj.get('id'): obj for obj in config.findall('object')}
    plates = []
    for plate in config.findall('plate'):
        meta = {e.get('key'): e.get('value') for e in plate.findall('metadata')}
        (object_id,) = [e.get('value') for e in plate.findall('model_instance/metadata')
                        if e.get('key') == 'object_id']
        obj = settings[object_id]
        object_slot = {e.get('key'): e.get('value') for e in obj.findall('metadata')}['extruder']
        names = {}
        for part in obj.findall('part'):
            data = {e.get('key'): e.get('value') for e in part.findall('metadata')}
            names[part.get('id')] = (data['name'], int(data.get('extruder', object_slot)))
        item_matrix, item_offset = items[object_id]
        placed = []
        for component in objects[object_id].find('m:components', M).findall('m:component', M):
            v, t = object_mesh(models[component.get(f'{PRODUCTION}path')], component.get('objectid'))
            matrix, offset = transform(component.get('transform'))
            v = (v @ matrix + offset) @ item_matrix + item_offset
            name, slot = names[component.get('objectid')]
            placed.append((name, slot, v, t))
        low = np.min([v.min(axis=0) for _, _, v, _ in placed], axis=0)
        high = np.max([v.max(axis=0) for _, _, v, _ in placed], axis=0)
        parts = [{'name': name, 'slot': slot, 'faces': len(t), 'volume_mm3': volume(v, t),
                  'bounds_mm': np.r_[v.min(axis=0) - low, v.max(axis=0) - low]}
                 for name, slot, v, t in placed]
        plates.append({'plate': meta['plater_name'], 'filament_map_mode': meta['filament_map_mode'],
                       'parts': parts, 'low': low, 'high': high})
    return plates


@pytest.fixture(scope='module')
def project(folder) -> Path:
    return folder / 'sunset-benchy-bambu.3mf'


@pytest.fixture(scope='module')
def plates(project) -> list[dict]:
    return read_plates(project)


@pytest.mark.slow
class TestListingProject:
    def test_two_plates_with_the_listing_names_and_map_modes(self, plates):
        assert [plate['plate'] for plate in plates] == list(sunset.PLATE_NAMES)
        assert [plate['plate'] for plate in plates] == [plate['plate'] for plate in PUBLISHED['plates']]
        assert [plate['filament_map_mode'] for plate in plates] == ['Manual', 'Auto For Flush']
        assert [p['filament_map_mode'] for p in plates] == [p['filament_map_mode'] for p in PUBLISHED['plates']]

    def test_each_plate_holds_one_object(self, project, plates):
        with zipfile.ZipFile(project) as z:
            config = ET.fromstring(z.read('Metadata/model_settings.config'))
        assert len(config.findall('object')) == 2
        # The second plate's object sits wholly to the right of the first.
        first, second = plates
        assert second['low'][0] > first['high'][0]

    def test_parts_and_slots_match_the_listing(self, plates):
        for plate, published in zip(plates, PUBLISHED['plates']):
            assert ([(part['name'], part['slot']) for part in plate['parts']]
                    == [(part['name'], part['slot']) for part in published['parts']]), plate['plate']

    def test_part_geometry_matches_the_listing(self, plates):
        for plate, published in zip(plates, PUBLISHED['plates']):
            for part, expected in zip(plate['parts'], published['parts']):
                where = f"{plate['plate']}: {part['name']}"
                assert part['faces'] == expected['faces'], where
                assert part['volume_mm3'] == pytest.approx(expected['volume_mm3'], abs=.01), where
                np.testing.assert_allclose(part['bounds_mm'], expected['bounds_mm'], atol=1e-3, err_msg=where)

    def test_settings_are_the_listing_settings_byte_for_byte(self, project):
        with zipfile.ZipFile(project) as z:
            raw = z.read('Metadata/project_settings.config')
        assert hashlib.sha256(raw).hexdigest() == PUBLISHED['project_settings_sha256']

    def test_settings_carry_the_listing_yellow(self, project):
        settings = project_settings(project)
        assert sunset.LISTING_YELLOW == '#FEC600'
        assert '#FEC600' in settings['filament_colour']
        assert settings['filament_colour'] == PUBLISHED['filament_colour']
        assert settings['filament_map'] == PUBLISHED['filament_map']


@pytest.mark.slow
class TestGeometryAndPatterns:
    def test_five_color_layers_match_each_run(self, folder):
        geometry = folder / 'sunset-benchy-geometry.3mf'
        assert len(read_meshes(geometry)) == 5
        check_layer_stacks(geometry, load_rows(folder / 'pattern.json'), schedule=NINE_RECIPE_SCHEDULE)

    def test_four_color_layers_match_each_run(self, folder):
        geometry = folder / 'sunset-benchy-four-color-geometry.3mf'
        assert len(read_meshes(geometry)) == 4
        check_layer_stacks(geometry, load_rows(folder / 'pattern-four-color.json'),
                           stack_of=four_color_stack, layers=7, schedule=FOUR_COLOR_SCHEDULE)

    def test_four_color_pattern_maps_each_level_of_the_full_pattern(self, folder):
        rows = load_rows(folder / 'pattern.json')
        reduced = load_rows(folder / 'pattern-four-color.json')
        assert reduced == [[[a, b, sunset.FOUR_COLOR_LEVELS[n]] for a, b, n in row] for row in rows]

    def test_the_pattern_is_the_recolored_drawn_benchy(self, folder, recolored):
        assert load_rows(folder / 'pattern.json') == as_json(recolored)
