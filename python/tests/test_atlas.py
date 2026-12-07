"""Tests for the stereogram atlas writer: layout, the safe SVG subset, refusals and the Benchy files."""
from __future__ import annotations

import json
import math
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import numpy as np
import pytest

import stareo
from stareo import benchy_model
from stareo.atlas import (APP, GUIDE_MARKS, INSET_MM, ORIENTATION_MARKER, PITCH_MM, WINDOW_MM,
                          Rect, atlas_bytes, benchy_atlas, part_volumes, read_groups,
                          read_metadata, tones_from_rows, write_atlas)

SVG = '{http://www.w3.org/2000/svg}'
PANEL = (199.68, 128.64)
TOP = WINDOW_MM - PANEL[1]   # 161.36 mm, the panel's y offset in every tile
ROW_MM = .96
FRAME_MM = 3.84
META: dict[str, object] = {'source': 'test'}
# The run in the format's worked example: panel (10, 4.8), 1.5 mm long, one row high.
RUN: Rect = (10., 4.8, 1.5, .96)
FIVE_DECIMALS = re.compile(r'\d+\.\d{5}')

MARKER_FILE = 'customizer/platform-check/benchy-with-marker.svg'
SAMPLE_FILE = 'customizer/samples/benchy-atlas.svg'
BENCHY_FILES = [MARKER_FILE, SAMPLE_FILE]

# The keys docs/atlas-format.md lists for the <desc> JSON. Only `source` is optional.
SPEC_KEYS = {'app', 'app_version', 'eye_mm', 'format', 'grid_mm', 'panel_mm', 'picture_mm',
             'seed', 'source', 'tone_levels', 'version'}
# The trim as written in tile 1, from the worked example in docs/atlas-format.md.
WRITTEN_GUIDE_MARKS = [(382.59, 284.27, 1.86, 1.86), (414.27, 284.27, 1.86, 1.86)]
WRITTEN_F = [(306.03, 281.99, 1.14, 6.54), (307.23, 281.99, 3.54, 1.14),
             (307.23, 284.69, 2.34, 1.14)]
# Each color part's volume in mm3 for the file with the F, from docs/platform-check.md.
PART_VOLUMES = [24_659.4, 3_190.7, 2_119.8, 1_113.5, 4_524.2]
TOTAL_VOLUME = 35_607.6


def write(tmp_path: Path, trim: list[Rect], tones: list[list[Rect]],
          metadata: dict[str, object] = META, panel: tuple[float, float] = PANEL) -> tuple[int, Path]:
    """The rectangle count and path of an atlas written into tmp_path."""
    path = tmp_path / 'atlas.svg'
    count = write_atlas(path, panel, trim, tones, metadata)
    return count, path


def refused(tmp_path: Path, trim: list[Rect], tones: list[list[Rect]], match: str,
            metadata: dict[str, object] = META, panel: tuple[float, float] = PANEL) -> None:
    """Check the writer refuses these inputs with a ValueError and writes no file."""
    path = tmp_path / 'atlas.svg'
    with pytest.raises(ValueError, match=match):
        write_atlas(path, panel, trim, tones, metadata)
    assert not path.exists()


def desc_text(path: Path) -> str:
    desc = ET.parse(path).getroot().find(f'{SVG}desc')
    assert desc is not None and desc.text is not None
    return desc.text


def desc_keys(path: Path) -> list[str]:
    """The <desc> JSON's top-level keys in the order the file writes them."""
    return [key for key, _ in json.loads(desc_text(path), object_pairs_hook=list)]


def rectangle_count(path: Path) -> int:
    return sum(len(rects) for rects in read_groups(path).values())


def runs_by_row(groups: dict[str, list[Rect]], levels: int) -> dict[int, tuple[np.ndarray, ...]]:
    """Each panel row's runs read back from the tone tiles, as sorted (starts, ends, levels)."""
    found: dict[int, list[tuple[float, float, int]]] = defaultdict(list)
    for level in range(levels):
        for x, y, w, _ in groups[f'tone-{level}']:
            start = x - PITCH_MM * (2 + level) - INSET_MM
            found[round((y - INSET_MM - TOP) / ROW_MM)].append((start, start + w + 2 * INSET_MM, level))
    runs = {}
    for r, row in found.items():
        row.sort()
        runs[r] = (np.array([a for a, _, _ in row]), np.array([b for _, b, _ in row]),
                   np.array([n for _, _, n in row]))
    return runs


class TestLayout:
    def test_a_run_is_written_in_its_level_tile(self, tmp_path):
        count, path = write(tmp_path, [], [[], [], [RUN]])
        assert count == 2   # the panel rectangle and the one run
        # Tone level 2 goes in tile 4, which starts at x = 1200. The panel's top
        # is 161.36 mm down the window. The inset trims 0.03 mm from each side.
        assert read_groups(path)['tone-2'] == [(1210.03, 166.19, 1.44, .9)]

    def test_panel_rectangle_fills_tile_0_at_the_window_bottom(self, tmp_path):
        _, path = write(tmp_path, [], [[]])
        assert read_groups(path)['panel'] == [(0., 161.36, 199.68, 128.64)]

    def test_a_smaller_panel_also_sits_at_the_bottom_of_its_window(self, tmp_path):
        _, path = write(tmp_path, [], [[(2., 2., 4., .96)]], panel=(40., 30.))
        groups = read_groups(path)
        assert groups['panel'] == [(0., 260., 40., 30.)]
        assert groups['tone-0'] == [(602.03, 262.03, 3.94, .9)]

    def test_trim_tile_matches_the_documented_shapes(self, tmp_path):
        count, path = write(tmp_path, GUIDE_MARKS + ORIENTATION_MARKER, [[]])
        assert count == 6
        assert read_groups(path)['trim'] == WRITTEN_GUIDE_MARKS + WRITTEN_F

    def test_document_size_covers_all_tiles(self, tmp_path):
        _, path = write(tmp_path, [], [[] for _ in range(9)])
        root = ET.parse(path).getroot()
        # Nine levels make eleven tiles, so the width is 300 x 10 + 290 mm.
        assert root.get('width') == '3290.00000mm'
        assert root.get('height') == '290.00000mm'
        assert root.get('viewBox') == '0 0 3290.00000 290.00000'

    def test_write_atlas_writes_the_bytes_atlas_bytes_returns(self, tmp_path):
        data, count = atlas_bytes(PANEL, GUIDE_MARKS, [[RUN], [RUN]], META)
        assert write(tmp_path, GUIDE_MARKS, [[RUN], [RUN]]) == (count, tmp_path / 'atlas.svg')
        assert (tmp_path / 'atlas.svg').read_bytes() == data
        assert count == 5


class TestSafety:
    ALLOWED = {'svg': {'width', 'height', 'viewBox'}, 'desc': set(),
               'g': {'id', 'fill'}, 'rect': {'x', 'y', 'width', 'height'}}

    def test_only_allowed_elements_and_attributes_appear(self, tmp_path):
        _, path = write(tmp_path, GUIDE_MARKS, [[RUN], []])
        data = path.read_bytes()
        data.decode('ascii')
        assert b'<!' not in data
        assert b'&' not in data
        root = ET.fromstring(data)
        for element in root.iter():
            tag = element.tag.replace(SVG, '')
            assert tag in self.ALLOWED
            assert set(element.attrib) <= self.ALLOWED[tag]
            if tag in ('desc', 'rect'):
                assert len(element) == 0
        assert [child.tag.replace(SVG, '') for child in root] == ['desc', 'g', 'g', 'g', 'g']
        groups = list(root.iter(f'{SVG}g'))
        assert [g.get('id') for g in groups] == ['panel', 'trim', 'tone-0', 'tone-1']
        assert {g.get('fill') for g in groups} == {'black'}

    def test_metadata_is_escaped_to_ascii_without_entities(self, tmp_path):
        name = 'Caf\u00e9 boat & <hull>.stl'
        _, path = write(tmp_path, [], [[]], {'source': name})
        data = path.read_bytes()
        data.decode('ascii')
        assert b'&' not in data
        for escape in (rb'\u00e9', rb'\u0026', rb'\u003c', rb'\u003e'):
            assert escape in data
        metadata = read_metadata(path)
        assert metadata['source'] == name
        assert (metadata['format'], metadata['version']) == ('stareo-atlas', 2)

    @pytest.mark.parametrize('change', [('"version": 2', '"version": 3'),
                                        ('"stareo-atlas"', '"other-atlas"')])
    def test_reading_refuses_another_format_or_version(self, tmp_path, change):
        _, path = write(tmp_path, [], [[]])
        path.write_bytes(path.read_bytes().replace(*(text.encode() for text in change)))
        with pytest.raises(ValueError, match='is not stareo-atlas version 2'):
            read_metadata(path)

    def test_reading_refuses_a_description_that_is_not_an_object(self, tmp_path):
        _, path = write(tmp_path, [], [[]])
        path.write_bytes(re.sub(rb'<desc>.*</desc>', b'<desc>[1, 2]</desc>', path.read_bytes()))
        with pytest.raises(ValueError, match='is not stareo-atlas version 2'):
            read_metadata(path)

    def test_format_and_version_cannot_be_overridden(self, tmp_path):
        _, path = write(tmp_path, [], [[]], {'format': 'other', 'version': 1})
        metadata = read_metadata(path)
        assert (metadata['format'], metadata['version']) == ('stareo-atlas', 2)

    def test_source_may_be_left_out(self, tmp_path):
        metadata: dict[str, object] = {
            'app': APP, 'app_version': stareo.__version__, 'eye_mm': 63.36, 'grid_mm': .02,
            'panel_mm': list(PANEL), 'picture_mm': [192., 115.2], 'seed': 1, 'tone_levels': 9}
        _, path = write(tmp_path, [], [[] for _ in range(9)], metadata)
        assert desc_keys(path) == sorted(SPEC_KEYS - {'source'})
        assert desc_text(path).isascii()

    def test_an_empty_level_keeps_its_group(self, tmp_path):
        _, path = write(tmp_path, [], [[RUN], []])
        assert read_groups(path)['tone-1'] == []


class TestRefusals:
    @pytest.mark.parametrize('rect', [(-.1, 5., 1., .96), (199., 5., 1., .96),
                                      (10., 128., 1., .96), (10., -.1, 1., .96)])
    def test_refuses_a_tone_rectangle_past_the_panel_edge(self, tmp_path, rect):
        refused(tmp_path, [], [[rect]], 'leaves')

    def test_refuses_a_trim_rectangle_past_the_panel_edge(self, tmp_path):
        refused(tmp_path, [(-.1, 2., 1., 1.)], [[]], 'leaves')

    def test_accepts_rectangles_touching_the_panel_edges(self, tmp_path):
        # Within the 1e-9 mm rounding allowance of the right and bottom edges.
        edges = [(0., 0., 1., .96), (198.68, 0., 1. + 5e-10, .96), (0., 127.68, 1., .96 + 5e-10)]
        count, _ = write(tmp_path, [], [edges])
        assert count == 4

    @pytest.mark.parametrize('rect', [(math.nan, 5., 1., .96), (10., 5., math.inf, .96),
                                      (10., -math.inf, 1., .96)])
    def test_refuses_non_finite_rectangles(self, tmp_path, rect):
        refused(tmp_path, [], [[rect]], 'Non-finite')

    # The last two are wider or taller than 0.06 mm, but by less than the
    # five decimals the file holds.
    @pytest.mark.parametrize('rect', [(10., 5., .05, .96), (10., 5., .06, .96), (10., 5., 1., .06),
                                      (10., 5., .060004, .96), (10., 5., 1., .060004)])
    def test_refuses_rectangles_that_vanish_after_the_inset(self, tmp_path, rect):
        refused(tmp_path, [], [[rect]], 'vanishes')

    def test_sixteen_levels_are_the_most_allowed(self, tmp_path):
        refused(tmp_path, [], [[] for _ in range(17)], 'tone levels')
        count, _ = write(tmp_path, [], [[] for _ in range(16)])
        assert count == 1

    @pytest.mark.parametrize('panel', [(math.nan, 128.64), (199.68, math.inf), (-math.inf, 128.64)])
    def test_refuses_a_non_finite_panel(self, tmp_path, panel):
        refused(tmp_path, [], [[]], 'not finite', panel=panel)

    @pytest.mark.parametrize('panel', [(0., 128.64), (199.68, -1.), (290.01, 128.64),
                                       (199.68, 290.01), (1e-6, 128.64), (290.00001, 128.64)])
    def test_refuses_a_panel_outside_the_window(self, tmp_path, panel):
        refused(tmp_path, [], [[]], 'window', panel=panel)

    def test_accepts_the_largest_panel(self, tmp_path):
        _, path = write(tmp_path, [], [[]], panel=(290., 290.))
        assert read_groups(path)['panel'] == [(0., 0., 290., 290.)]

    def test_a_panel_is_written_at_five_decimals_inside_the_window(self, tmp_path):
        _, path = write(tmp_path, [], [[]], panel=(40., 100.000005))
        [(_, y, _, height)] = read_groups(path)['panel']
        assert round(y + height, 5) <= WINDOW_MM

    @pytest.mark.parametrize('metadata', [{'eye_mm': math.nan}, {'seed': math.inf},
                                          {'grid_mm': -math.inf},
                                          {'panel_mm': [math.nan, 128.64]}])
    def test_refuses_metadata_that_is_not_finite(self, tmp_path, metadata):
        refused(tmp_path, [], [[]], 'finite', metadata=metadata)

    def test_refuses_a_file_over_2_000_000_bytes(self, tmp_path):
        # A tone rectangle takes a 69-byte line. 40,000 of them come to about
        # 2.76 MB, yet stay below the 50,000-rectangle cap.
        refused(tmp_path, [], [[RUN] * 40_000], 'bytes')

    def test_refuses_over_50_000_rectangles(self, tmp_path):
        refused(tmp_path, [], [[RUN] * 50_001], 'rectangles')

    def test_rectangle_cap_counts_the_panel_rectangle(self):
        with pytest.raises(ValueError, match='50001 rectangles'):
            atlas_bytes(PANEL, [], [[RUN] * 50_000], META)
        # One fewer passes the rectangle cap, and the byte cap refuses it instead.
        with pytest.raises(ValueError, match='bytes'):
            atlas_bytes(PANEL, [], [[RUN] * 49_999], META)


@pytest.fixture(scope='module')
def marker_file(repo) -> Path:
    return repo / MARKER_FILE


@pytest.fixture(scope='module')
def sample_file(repo) -> Path:
    return repo / SAMPLE_FILE


class TestCommittedBenchyFiles:
    @pytest.mark.parametrize('name', BENCHY_FILES)
    def test_desc_has_exactly_the_format_keys_sorted_and_ascii(self, repo, name):
        path = repo / name
        assert desc_text(path).isascii()
        keys = desc_keys(path)
        assert keys == sorted(SPEC_KEYS)
        assert read_metadata(path) == {
            'app': APP, 'app_version': stareo.__version__, 'eye_mm': 63.36,
            'format': 'stareo-atlas', 'grid_mm': .02, 'panel_mm': [199.68, 128.64],
            'picture_mm': [192., 115.2], 'seed': benchy_model.SEED, 'source': '3DBenchy.stl',
            'tone_levels': 9, 'version': 2}

    @pytest.mark.parametrize('name', BENCHY_FILES)
    def test_every_rectangle_lies_inside_its_tile_with_five_decimals(self, repo, name):
        root = ET.parse(repo / name).getroot()
        assert (root.get('width'), root.get('height')) == ('3290.00000mm', '290.00000mm')
        groups = list(root.iter(f'{SVG}g'))
        assert [g.get('id') for g in groups] == ['panel', 'trim'] + [f'tone-{i}' for i in range(9)]
        for k, group in enumerate(groups):
            for rect in group.iter(f'{SVG}rect'):
                values = [rect.get(key, '') for key in ('x', 'y', 'width', 'height')]
                assert all(FIVE_DECIMALS.fullmatch(value) for value in values), values
                x, y, w, h = map(float, values)
                assert w > 0 and h > 0, values
                assert PITCH_MM * k <= x and x + w <= PITCH_MM * k + WINDOW_MM, values
                assert 0 <= y and y + h <= WINDOW_MM, values

    @pytest.mark.parametrize('name', BENCHY_FILES)
    def test_panel_group_holds_one_rectangle_without_inset(self, repo, name):
        assert read_groups(repo / name)['panel'] == [(0., 161.36, 199.68, 128.64)]

    def test_marker_file_holds_the_guide_marks_and_the_f(self, marker_file):
        assert read_groups(marker_file)['trim'] == WRITTEN_GUIDE_MARKS + WRITTEN_F
        assert rectangle_count(marker_file) == 10_640

    def test_marker_file_is_about_744_kb(self, marker_file):
        size = marker_file.stat().st_size
        assert size < 2_000_000
        assert abs(size - 743_869) <= .01 * 743_869

    def test_marker_file_part_volumes_match_the_platform_check(self, marker_file):
        volumes = part_volumes(marker_file)
        np.testing.assert_allclose(volumes, PART_VOLUMES, rtol=0, atol=.05)
        assert sum(volumes) == pytest.approx(TOTAL_VOLUME, abs=.05)

    def test_sample_file_is_the_marker_file_without_the_f(self, marker_file, sample_file):
        with_f, without_f = read_groups(marker_file), read_groups(sample_file)
        assert list(without_f) == list(with_f)
        assert without_f['trim'] == WRITTEN_GUIDE_MARKS
        for name in with_f:
            if name != 'trim':
                assert without_f[name] == with_f[name], name
        assert rectangle_count(sample_file) == 10_637
        assert read_metadata(sample_file) == read_metadata(marker_file)

    def test_sample_file_has_less_white_by_the_f_alone(self, marker_file, sample_file):
        with_f, without_f = part_volumes(marker_file), part_volumes(sample_file)
        assert without_f[:4] == with_f[:4]
        # The trim's white is four 0.24 mm layers over the F's inset area.
        f_area = sum(w * h for _, _, w, h in WRITTEN_F)
        assert with_f[4] - without_f[4] == pytest.approx(4 * .24 * f_area, abs=1e-9)


@pytest.mark.slow
@pytest.mark.parametrize(('marker', 'name', 'count'),
                         [(True, MARKER_FILE, 10_640), (False, SAMPLE_FILE, 10_637)])
def test_committed_file_matches_benchy_atlas(tmp_path, repo, marker, name, count):
    path = tmp_path / 'default.svg'
    assert benchy_atlas(path, marker=marker) == count
    assert set(read_metadata(path)) == SPEC_KEYS
    assert path.read_bytes() == (repo / name).read_bytes()


@pytest.fixture(scope='module')
def solved():
    """All 120 picture rows of the real-model Benchy, solved once for this module."""
    return benchy_model.solve()


@pytest.fixture(scope='module')
def rows(solved):
    return benchy_model.panel_rows(solved)


@pytest.mark.slow
class TestBenchyRoundTrip:
    def test_tone_runs_tile_the_picture_area(self, rows):
        by_row: dict[int, list[tuple[float, float]]] = defaultdict(list)
        tones = tones_from_rows(rows, 9)
        for rects in tones:
            for x, y, w, h in rects:
                assert h == ROW_MM
                by_row[round(y / ROW_MM)].append((x, x + w))
        assert sorted(by_row) == list(range(4, 124))
        for r, spans in by_row.items():
            spans.sort()
            assert abs(spans[0][0] - FRAME_MM) < 1e-6, f'row {r}'
            assert abs(spans[-1][1] - (FRAME_MM + 192.)) < 1e-6, f'row {r}'
            for (_, end), (start, _) in zip(spans, spans[1:]):
                assert abs(start - end) < 1e-6, f'row {r}: gap or overlap at {start}'
        # The committed files hold the same runs: 10,640 less the panel and five trim shapes.
        assert sum(len(rects) for rects in tones) == 10_634

    def test_file_gives_back_every_picture_run(self, tmp_path, rows):
        _, path = write(tmp_path, GUIDE_MARKS, tones_from_rows(rows, 9))
        runs = runs_by_row(read_groups(path), 9)
        assert sorted(runs) == list(range(4, 124))
        for r, (starts, ends, levels) in runs.items():
            picture = rows[r][1:-1]   # without the frame on either side
            np.testing.assert_allclose(starts, [a for a, _, _ in picture], rtol=0, atol=1e-9)
            np.testing.assert_allclose(ends, [b for _, b, _ in picture], rtol=0, atol=1e-9)
            assert levels.tolist() == [n for _, _, n in picture], f'row {r}'

    def test_both_cells_of_every_pair_read_back_at_one_level(self, tmp_path, solved, rows):
        _, path = write(tmp_path, GUIDE_MARKS, tones_from_rows(rows, 9))
        runs = runs_by_row(read_groups(path), 9)
        for index, row in enumerate(solved):
            starts, ends, levels = runs[index + 4]   # the picture starts at panel row 4
            np.testing.assert_allclose(starts[1:], ends[:-1], rtol=0, atol=1e-9)
            x = row.pairs + FRAME_MM
            assert len(x), f'picture row {index} has no pairs'
            run = np.searchsorted(starts, x, side='right') - 1
            assert (run >= 0).all() and (x < ends[run]).all(), f'picture row {index}'
            left, right = levels[run[:, 0]], levels[run[:, 1]]
            assert np.array_equal(left, right), f'picture row {index}'
