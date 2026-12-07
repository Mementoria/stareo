"""The command line: help, refused builds, the atlas command and the fixtures command."""
from __future__ import annotations

from pathlib import Path

import pytest

from stareo import cli
from stareo.atlas import FORMAT, GUIDE_MARKS, ORIENTATION_MARKER, VERSION, read_groups, read_metadata


def exit_code(argv: list[str]) -> int | str | None:
    with pytest.raises(SystemExit) as raised:
        cli.main(argv)
    return raised.value.code


def committed_fixtures(root: Path) -> list[str]:
    return sorted(path.relative_to(root).as_posix() for path in root.rglob('*')
                  if path.is_file() and path.suffix != '.md')


def test_help_exits_0_and_lists_the_commands(capsys):
    assert exit_code(['--help']) == 0
    out = capsys.readouterr().out
    for command in ('build', 'atlas', 'fixtures'):
        assert command in out


def test_build_help_names_every_design(capsys):
    assert exit_code(['build', '--help']) == 0
    out = capsys.readouterr().out
    for design in cli.DESIGNS:
        assert design in out
    assert '--opposite-depth' in out


def test_a_command_is_required(capsys):
    assert exit_code([]) not in (0, None)
    assert 'required' in capsys.readouterr().err


def test_build_with_an_unknown_design_is_refused(capsys, tmp_path):
    out = tmp_path / 'teapot'
    assert exit_code(['build', 'teapot', '--out', str(out)]) not in (0, None)
    assert 'invalid choice' in capsys.readouterr().err
    assert not out.exists()


def test_the_build_function_refuses_an_unknown_design(tmp_path):
    out = tmp_path / 'teapot'
    with pytest.raises(SystemExit, match='Unknown design'):
        cli.build('teapot', out, False, None)
    assert not out.exists()


def test_the_sunset_benchy_has_no_opposite_depth(tmp_path):
    out = tmp_path / 'sunset'
    code = exit_code(['build', 'sunset-benchy', '--opposite-depth', '--out', str(out)])
    assert code not in (0, None)
    assert 'not available for sunset-benchy' in str(code)
    assert not out.exists()


def test_model_is_refused_for_designs_that_do_not_read_it(tmp_path):
    out = tmp_path / 'sphere'
    code = exit_code(['build', 'sphere', '--model', str(tmp_path / 'boat.stl'), '--out', str(out)])
    assert 'applies only to benchy-model' in str(code)
    assert not out.exists()


def test_a_missing_model_is_reported_before_anything_is_written(capsys, monkeypatch, tmp_path):
    from stareo import benchy_model

    def missing():
        raise FileNotFoundError('no model')
    monkeypatch.setattr(benchy_model, 'default_model', missing)
    assert exit_code(['fixtures', '--root', str(tmp_path / 'fixtures')]) == 1
    assert 'pass --model STL' in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_a_model_path_that_is_not_a_file_is_refused_before_anything_is_written(capsys, tmp_path):
    root = tmp_path / 'fixtures'
    assert exit_code(['fixtures', '--root', str(root), '--model', str(tmp_path / 'missing.stl')]) == 1
    assert 'is not a file' in capsys.readouterr().err
    assert exit_code(['atlas', str(tmp_path / 'atlas.svg'), '--model', str(tmp_path)]) == 1
    assert list(tmp_path.iterdir()) == []


def test_a_text_stl_model_is_refused_before_anything_is_written(capsys, tmp_path):
    model = tmp_path / 'models' / 'ascii.stl'
    model.parent.mkdir()
    model.write_text('solid boat\nfacet normal 0 0 1\n outer loop\n'
                     '  vertex 0 0 0\n  vertex 1 0 0\n  vertex 0 1 0\n'
                     ' endloop\nendfacet\nendsolid boat\n')
    out = tmp_path / 'boat'
    assert exit_code(['build', 'benchy-model', '--model', str(model), '--out', str(out)]) == 1
    assert 'only binary STL is supported' in capsys.readouterr().err
    assert sorted(path.name for path in tmp_path.iterdir()) == ['models']


def test_atlas_refuses_a_missing_output_folder_before_solving(capsys, tmp_path):
    assert exit_code(['atlas', str(tmp_path / 'missing' / 'atlas.svg')]) == 1
    assert 'does not exist' in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_fixtures_refuses_a_folder_without_fixtures(capsys, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert exit_code(['fixtures']) == 1
    assert 'Run this from the repository root' in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


@pytest.mark.slow
def test_atlas_with_marker_writes_a_valid_file(capsys, tmp_path, repo):
    path = tmp_path / 'benchy-with-marker.svg'
    cli.main(['atlas', str(path), '--marker'])
    count = sum(len(rects) for rects in read_groups(path).values())
    assert capsys.readouterr().out == f'{count} rectangles, {path.stat().st_size} bytes\n'
    metadata = read_metadata(path)
    assert (metadata['format'], metadata['version']) == (FORMAT, VERSION)
    assert metadata['tone_levels'] == 9
    groups = read_groups(path)
    assert list(groups) == ['panel', 'trim'] + [f'tone-{level}' for level in range(9)]
    assert len(groups['panel']) == 1
    assert len(groups['trim']) == len(GUIDE_MARKS) + len(ORIENTATION_MARKER)
    committed = repo / 'customizer' / 'platform-check' / 'benchy-with-marker.svg'
    assert path.read_bytes() == committed.read_bytes(), 'the platform-check atlas no longer matches'


@pytest.mark.slow
def test_fixtures_writes_the_fixture_files(capsys, tmp_path, repo):
    cli.main(['fixtures', '--root', str(tmp_path)])
    printed = capsys.readouterr().out.splitlines()
    written = sorted(Path(line).relative_to(tmp_path).as_posix() for line in printed)
    committed = repo / 'fixtures'
    assert written == committed_fixtures(committed)
    for name in written:
        assert (tmp_path / name).read_bytes() == (committed / name).read_bytes(), name
