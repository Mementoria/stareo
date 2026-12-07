"""Tests for extract_3mf.py, on small repositories made for each test.

    python -m pytest -q .github/scripts/test_extract_3mf.py
"""
from __future__ import annotations

import io
import os
import subprocess
import zipfile
from pathlib import Path

import pytest
from extract_3mf import main


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    work = tmp_path / 'repo'
    work.mkdir()
    monkeypatch.chdir(work)
    for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE'):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    for key, value in {'GIT_AUTHOR_NAME': 'A', 'GIT_AUTHOR_EMAIL': 'a@example.com',
                       'GIT_COMMITTER_NAME': 'A', 'GIT_COMMITTER_EMAIL': 'a@example.com'}.items():
        monkeypatch.setenv(key, value)
    git('init', '-q', '-b', 'main')
    git('commit', '-q', '--allow-empty', '-m', 'base')
    return work


def git(*args: str) -> str:
    return subprocess.run(['git', *args], check=True, capture_output=True, text=True).stdout.strip()


def project(text: str) -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        archive.writestr('Metadata/project_settings.config', text)
    return data.getvalue()


def commit(path: str, data: bytes | None) -> str:
    if data is None:
        git('rm', '-q', path)
    else:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(data)
        git('add', path)
    git('commit', '-q', '-m', f'change {path}')
    blob = git('rev-parse', f'HEAD:{path}') if data is not None else ''
    return blob


def extracted(folder: Path) -> dict[str, str]:
    return {str(path.relative_to(folder)): path.read_text() for path in sorted(folder.rglob('*')) if path.is_file()}


def test_takes_out_every_version_of_every_project(repo: Path, tmp_path: Path,
                                                  capsys: pytest.CaptureFixture[str]) -> None:
    first = commit('prints/a.3mf', project('one'))
    second = commit('prints/a.3mf', project('two'))
    commit('prints/a.3mf', None)
    git('checkout', '-q', '-b', 'topic')
    other = commit('B.3MF', project('three'))
    git('checkout', '-q', 'main')
    commit('notes.zip', project('not a 3MF project'))
    out = tmp_path / 'out'
    assert main([str(out)]) == 0
    name = 'Metadata/project_settings.config'
    assert extracted(out) == {f'{first}/{name}': 'one', f'{second}/{name}': 'two', f'{other}/{name}': 'three'}
    assert capsys.readouterr().out == f'3 version(s) of 3MF projects found, 3 taken out to {out}\n'


def test_takes_out_a_project_that_only_a_merge_commit_adds(repo: Path, tmp_path: Path) -> None:
    git('checkout', '-q', '-b', 'topic')
    commit('topic.txt', b'topic')
    git('checkout', '-q', 'main')
    commit('main.txt', b'main')
    git('merge', '-q', '--no-ff', '--no-commit', 'topic')
    blob = commit('merged.3mf', project('merged'))
    assert len(git('show', '-s', '--format=%P', 'HEAD').split()) == 2
    out = tmp_path / 'out'
    assert main([str(out)]) == 0
    assert extracted(out) == {f'{blob}/Metadata/project_settings.config': 'merged'}


def test_no_projects(repo: Path, tmp_path: Path) -> None:
    out = tmp_path / 'out'
    assert main([str(out)]) == 0
    assert out.is_dir() and not any(out.iterdir())


def test_a_project_that_is_not_a_zip_file_fails(repo: Path, tmp_path: Path,
                                                 capsys: pytest.CaptureFixture[str]) -> None:
    blob = commit('a.3mf', b'not a zip file')
    assert main([str(tmp_path / 'out')]) == 1
    assert f"::error::The 3MF project with blob {blob[:12]} isn't a zip file." in capsys.readouterr().out


def test_needs_one_argument(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 2
    assert 'extract_3mf.py FOLDER' in capsys.readouterr().err
