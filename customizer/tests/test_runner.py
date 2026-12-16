"""The test helpers themselves: finding OpenSCAD, selecting the Manifold backend and comparing pairs."""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest
from scad import (OpenSCADError, OpenSCADNotFound, define, find_openscad, manifold_flag, matched_pairs,
                  row_pairs, run_openscad)


def fake_openscad(folder: Path, name: str, help_text: str, status: int = 0) -> str:
    executable = folder / name
    executable.write_text(f"#!/bin/sh\necho '{help_text}' >&2\nexit {status}\n")
    executable.chmod(0o755)
    return str(executable)


def test_builds_with_a_backend_option_select_manifold_as_the_backend(tmp_path):
    executable = fake_openscad(tmp_path, 'openscad-new', "  --backend arg   'CGAL' (old/slow) or 'Manifold'")
    assert manifold_flag(executable) == '--backend=Manifold'


def test_older_builds_without_a_backend_option_are_refused(tmp_path):
    # Older builds only had Manifold as an experimental feature (--enable=manifold).
    # The hard flags select it with --backend, so these builds can't run the tests.
    executable = fake_openscad(tmp_path, 'openscad-old', '  --enable arg   enable experimental features')
    with pytest.raises(OpenSCADError, match='has no --backend option'):
        manifold_flag(executable)


def test_an_executable_that_cannot_run_is_reported_with_its_own_output(tmp_path):
    executable = fake_openscad(tmp_path, 'openscad-broken', 'Set OPENSCAD_IMAGE to an image', status=1)
    with pytest.raises(OpenSCADError, match='failed with exit status 1') as error:
        manifold_flag(executable)
    assert 'Set OPENSCAD_IMAGE to an image' in str(error.value)
    assert 'set the OPENSCAD environment variable' in str(error.value)
    assert 'no --backend option' not in str(error.value)


def test_openscad_comes_from_the_environment_or_the_path(tmp_path):
    executable = fake_openscad(tmp_path, 'openscad', '')
    assert find_openscad({'OPENSCAD': executable, 'PATH': ''}) == executable
    assert find_openscad({'PATH': str(tmp_path)}) == executable
    with pytest.raises(OpenSCADNotFound, match='set the OPENSCAD environment variable'):
        find_openscad({'PATH': str(tmp_path / 'empty')})
    with pytest.raises(OpenSCADNotFound, match='OPENSCAD is set to'):
        find_openscad({'OPENSCAD': str(tmp_path / 'missing'), 'PATH': os.defpath})


def test_an_unknown_preset_is_refused_before_openscad_runs(tmp_path):
    # OpenSCAD would quietly build the defaults instead.
    with pytest.raises(OpenSCADError, match="has no preset named 'Heart - two colors'"):
        run_openscad(str(tmp_path / 'missing'), tmp_path / 'out.echo', preset='Heart - two colors')


@pytest.mark.parametrize(('log', 'missing_upload', 'problem'), [
    ("ERROR: Can't open file '/customizer/default.svg', import() at line 9", True, None),
    ("WARNING: Can't open file '/customizer/default.svg', import() at line 9", True, None),
    ("ERROR: Can't open file '/o'brien/default.svg', import() at line 9", True, None),
    ("ERROR: Can't open file '/customizer/default.svg', import() at line 9", False, 'default.svg'),
    ("ERROR: Can't open file 'default.svg', import() at line 9", True, None),
    ("ERROR: Can't open file '/customizer/other.svg', import() at line 9", True, 'did not report'),
    ("ERROR: Can't open file '/customizer/not-default.svg', import() at line 9", True, 'did not report'),
    ('Top level object is a 3D object', True, 'did not report a missing upload'),
    ("ERROR: Can't open file '/customizer/default.svg', import() at line 9\nWARNING: Other", True, 'Other'),
], ids=['error', 'warning', 'quote-in-path', 'not-expected', 'no-folder', 'another-file', 'longer-name', 'not-missing', 'another-warning'])
def test_only_an_expected_missing_upload_is_accepted(tmp_path, log, missing_upload, problem):
    executable = tmp_path / 'openscad'
    executable.write_text('#!/bin/sh\n[ "$1" = --help ] && { echo " --backend arg"; exit; }\n'
                          f'cat <<\'END\'\n{log}\nEND\ntouch out.stl\n')
    executable.chmod(0o755)
    output = tmp_path / 'out.stl'
    if problem is None:
        assert log in run_openscad(str(executable), output, missing_upload=missing_upload)
    else:
        with pytest.raises(OpenSCADError, match=problem):
            run_openscad(str(executable), output, missing_upload=missing_upload)


def test_openscad_gets_the_environment_the_tests_started_with(tmp_path, monkeypatch):
    # pytest changes os.environ during every test, and a launch from another
    # thread at that moment can fail, so no launch may read it.
    monkeypatch.setenv('SET_DURING_A_TEST', 'yes')
    executable = tmp_path / 'openscad'
    executable.write_text('#!/bin/sh\n[ "$SET_DURING_A_TEST" ] && { echo "read the live environment"; exit 1; }\n'
                          'echo "--backend arg"\ntouch out.stl\n')
    executable.chmod(0o755)
    assert manifold_flag(str(executable)) == '--backend=Manifold'
    assert run_openscad(str(executable), tmp_path / 'out.stl') == '--backend arg\n'


def test_parameters_are_passed_as_openscad_values():
    assert define({'Message': 'I ♥ YOU', 'Use_Shading': True, 'Depth_Strength': .3,
                   '_preview_tone_colors': ('#3F8E43', '#F6F6F0')}) == [
        '-D', 'Message="I ♥ YOU"', '-D', 'Use_Shading=true', '-D', 'Depth_Strength=0.3',
        '-D', '_preview_tone_colors=["#3F8E43", "#F6F6F0"]']


def test_matched_pairs_needs_exactly_the_solvers_pairs():
    # Two flat rows: every pair is 10 cells wide, and the texture repeats every 10 cells.
    data = {'mask': np.zeros((2, 40)), 'pattern': np.tile(np.arange(10, dtype=np.uint8), (2, 4)),
            'repeat_mm': 10., 'pixel_mm': 1., 'depth': 0.}
    solver = np.array([(y, left, right) for y in range(2) for left, right in row_pairs(data, y)])
    assert matched_pairs({**data, 'pairs': solver}) == len(solver) == 60
    extra = np.insert(solver, 0, (0, 0, 9), axis=0)
    with pytest.raises(AssertionError, match=r'Row 0: .* Only the customizer: \[\(0, 9\)\]'):
        matched_pairs({**data, 'pairs': extra})
    with pytest.raises(AssertionError, match=r'Row 1: .* only the solver: \[\(25, 35\)\]'):
        matched_pairs({**data, 'pairs': solver[(solver[:, 0] != 1) | (solver[:, 1] != 25)]})
