"""Tests for check_local_files.py, on small repositories made for each test.

    python -m pytest -q .github/scripts/test_check_local_files.py
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import check_local_files
import check_personal_paths
import pytest
from check_local_files import main, problems

REJECTED = [
    ('.tool/notes.md', ['hidden folder']),
    ('python/.cache/x.json', ['hidden folder']),
    ('.github/.tool/x', ['hidden folder']),
    ('docs/tool/plans/notes.md', ['plans or specs folder']),
    ('docs/tool/specs/design.md', ['plans or specs folder']),
    ('web/Specs/x.ts', ['plans or specs folder']),
    ('.github/plans/x.yml', ['plans or specs folder']),
    ('docs/2026-01-31-notes.md', ['dated notes file']),
    ('2026-01-31_Notes.MD', ['dated notes file']),
    ('CLAUDE.local.md', ["AI assistant's per-user file"]),
    ('python/claude.local.md', ["AI assistant's per-user file"]),
    ('.claude/settings.local.json', ['hidden folder', "AI assistant's per-user file"]),
    ('.tool/docs/plans/2026-01-31-x.md', ['hidden folder', 'plans or specs folder', 'dated notes file']),
]

ACCEPTED = [
    '.gitignore',
    '.gitattributes',
    '.github/workflows/ci.yml',
    '.github/scripts/check_local_files.py',
    'docs/design.md',
    'docs/plans.md',
    'docs/specs.md',
    'python/tests/data/plan-and-spec.json',
    'docs/notes-2026-01-31.md',
    'docs/2026-01-31.md',
    'docs/release-2026-01-31-notes.md',
    'docs/2026-01-31-notes.md.txt',
    'docs/2026-01-31-notes.mdx',
    'fixtures/2026-01-31-sample.json',
    'CLAUDE.md',
    'settings.local.json',
]


@pytest.mark.parametrize(('path', 'expected'), REJECTED)
def test_rejected(path: str, expected: list[str]) -> None:
    assert problems(path) == expected


@pytest.mark.parametrize('path', ACCEPTED)
def test_accepted(path: str) -> None:
    assert problems(path) == []


def test_an_allowed_folder_is_accepted_but_not_what_it_holds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(check_local_files, 'ALLOWED_FOLDERS', frozenset({'.github', 'web/e2e/specs'}))
    assert problems('web/e2e/specs/home.spec.ts') == []
    assert problems('web/specs/home.spec.ts') == ['plans or specs folder']
    assert problems('web/e2e/specs/.cache/x') == ['hidden folder']


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE'):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    monkeypatch.setattr(check_personal_paths, 'REPO', tmp_path)
    subprocess.run(['git', 'init', '-q'], cwd=tmp_path, check=True)
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'docs' / 'design.md').write_text('design\n')
    subprocess.run(['git', 'add', '.'], cwd=tmp_path, check=True)
    return tmp_path


def test_checks_the_tracked_files_and_with_untracked_the_others(repo: Path,
                                                                capsys: pytest.CaptureFixture[str]) -> None:
    (repo / 'docs' / 'plans').mkdir()
    (repo / 'docs' / 'plans' / 'x\n::warning::y.md').write_text('plan\n')
    assert main([]) == 0
    assert capsys.readouterr().out == '1 paths checked, no local working files\n'
    assert main(['--untracked']) == 1
    out = capsys.readouterr().out
    assert out == "Local working file? 'docs/plans/x\\n::warning::y.md': plans or specs folder\n"
    subprocess.run(['git', 'add', '.'], cwd=repo, check=True)
    assert main([]) == 1
