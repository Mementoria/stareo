"""The shared fixtures under fixtures/: they regenerate exactly, and the solver and atlas code reproduce them."""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest
from reference_pairs import row_pairs

from stareo import __version__
from stareo.atlas import APP, FORMAT, SVG_NS, VERSION, read_groups, read_metadata, write_atlas
from stareo.fixtures import decode, write_fixtures
from stareo.solver import linked_groups, visible_pairs

FIXTURES = Path(__file__).resolve().parents[2] / 'fixtures'
SOLVER_CASES = json.loads((FIXTURES / 'solver' / 'rows.json').read_text())['cases']
ATLAS_CASES = json.loads((FIXTURES / 'atlas' / 'cases.json').read_text())['cases']
REFUSALS = json.loads((FIXTURES / 'atlas' / 'refusals.json').read_text())['cases']

# A fragment of the error each refusal should raise, so a case can't pass by tripping another check.
REFUSAL_ERRORS = {
    'panel width is 0': 'Panel',
    'panel is wider than 290 mm': 'Panel',
    'panel width rounds to 0': 'Panel',
    'more than 16 tone levels': 'tone levels exceed',
    'a rectangle is not finite': 'Non-finite rectangle',
    'a rectangle vanishes after the inset': 'vanishes after',
    'a rectangle rounds to 0 after the inset': 'vanishes after',
    'a rectangle leaves the panel': 'leaves the',
    'a rectangle leaves the panel at its five-decimal size': 'leaves the',
    'a trim rectangle leaves the panel': 'leaves the',
    'more than 50,000 rectangles': 'rectangles exceed',
    'the file would be larger than 2,000,000 bytes': 'bytes exceed',
    'the metadata holds NaN': 'Metadata must be finite',
}

# Every key the atlas format requires except `source`, which may be left out.
# The writer adds `format` and `version` itself.
MINIMAL_METADATA = {'app': APP, 'app_version': __version__, 'eye_mm': 63.36, 'grid_mm': .02,
                    'panel_mm': [40., 30.], 'picture_mm': [36., 20.], 'seed': 0, 'tone_levels': 1}


def committed_files(root: Path) -> list[str]:
    """Paths of the committed fixture files, relative to `root`, leaving out any notes."""
    return sorted(path.relative_to(root).as_posix() for path in root.rglob('*')
                  if path.is_file() and path.suffix != '.md')


@pytest.mark.slow
def test_regenerated_fixtures_match_the_committed_files_byte_for_byte(tmp_path, repo):
    committed = repo / 'fixtures'
    written = write_fixtures(tmp_path)
    names = sorted(path.relative_to(tmp_path).as_posix() for path in written)
    assert names == committed_files(committed)
    for name in names:
        same = (tmp_path / name).read_bytes() == (committed / name).read_bytes()
        assert same, f'{name} differs from the committed copy; run python -m stareo fixtures'


class TestSolverRows:
    def test_the_cases_cover_both_row_parities_and_hidden_pairs(self):
        assert {case['row'] % 2 for case in SOLVER_CASES} == {0, 1}
        for case in SOLVER_CASES:
            assert case['eye_units'] == pytest.approx(case['eye_mm'] / case['grid_mm'])
            assert len(case['groups']) == len(case['depth'])
        flat = next(case for case in SOLVER_CASES if case['name'] == 'flat-even-row')
        slabs = next(case for case in SOLVER_CASES if case['name'] == 'slabs')
        assert len(slabs['pairs']) < len(flat['pairs'])

    @pytest.mark.parametrize('case', SOLVER_CASES, ids=lambda case: case['name'])
    def test_solver_reproduces_the_pairs_and_groups(self, case):
        depth = np.array(case['depth'])
        pairs = visible_pairs(depth, case['row'], case['eye_units'], case['depth_limit'])
        assert pairs.tolist() == case['pairs']
        groups = linked_groups(pairs, len(depth))
        assert groups.tolist() == case['groups']

    @pytest.mark.parametrize('case', SOLVER_CASES, ids=lambda case: case['name'])
    def test_loop_based_reference_agrees_on_the_pairs(self, case):
        pairs = row_pairs(case['depth'], case['row'], case['eye_units'], case['depth_limit'])
        assert [list(pair) for pair in pairs] == case['pairs']


class TestAtlasRefusals:
    def test_the_shared_starting_point_is_accepted(self, tmp_path):
        # Most refusal cases change one thing in this input, so it must be valid on its own.
        path = tmp_path / 'accepted.svg'
        assert write_atlas(path, (40., 30.), [], [[]], MINIMAL_METADATA) == 1
        assert read_metadata(path) == {**MINIMAL_METADATA, 'format': FORMAT, 'version': VERSION}

    @pytest.mark.parametrize('case', REFUSALS,
                             ids=[f'{i}-{case["reason"]}' for i, case in enumerate(REFUSALS)])
    def test_writer_refuses_and_writes_nothing(self, case, tmp_path):
        assert case['reason'] in REFUSAL_ERRORS, 'add the new reason to REFUSAL_ERRORS'
        case = decode(case)
        metadata = {**MINIMAL_METADATA, **case.get('metadata', {})}
        path = tmp_path / 'refused.svg'
        with pytest.raises(ValueError, match=REFUSAL_ERRORS[case['reason']]):
            write_atlas(path, tuple(case['panel']), case['trim'], case['tones'], metadata)
        assert not path.exists()
        assert list(tmp_path.iterdir()) == []


class TestAtlasCases:
    def test_every_committed_atlas_has_a_case(self):
        assert sorted(case['file'] for case in ATLAS_CASES) == sorted(
            path.name for path in (FIXTURES / 'atlas').glob('*.svg'))

    @pytest.mark.parametrize('case', ATLAS_CASES, ids=lambda case: case['file'])
    def test_reader_reproduces_the_case(self, case):
        svg = FIXTURES / 'atlas' / case['file']
        groups = read_groups(svg)
        assert {name: [list(rect) for rect in rects] for name, rects in groups.items()} == case['groups']
        assert read_metadata(svg) == case['metadata']
        assert sum(len(rects) for rects in groups.values()) == case['rectangles']
        every_rect = list(ET.parse(svg).getroot().iter(f'{{{SVG_NS}}}rect'))
        assert len(every_rect) == case['rectangles']
