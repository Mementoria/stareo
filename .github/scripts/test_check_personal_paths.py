"""Tests for check_personal_paths.py: what each pattern reports, and what it leaves alone.

    python -m pytest -q .github/scripts/test_check_personal_paths.py

The samples that must be reported are written with one character in square
brackets, such as files[.]lan, so that the check doesn't report this file.
`refang` takes the brackets out before a sample is checked.
"""
from __future__ import annotations

import os
import re
import subprocess
import zipfile
from pathlib import Path

import check_personal_paths
import pytest
from check_personal_paths import PATTERNS, hits, main, private_words, shown, texts

# (what the check reports, a line that holds one).
REPORTED = [
    ('macOS home folder', 'open [/]Users/someone/prints'),
    ('Linux home folder', 'cd [/]home/someone'),
    ('Linux home folder', 'file://[/]home/someone/prints'),
    ('Linux home folder', 'see [/]home/someone, not https://example.com/page'),
    ('Windows home folder', r'C[:]\Users\someone'),
    ('Windows home folder', r'"C[:]\\Users\\someone" in JSON'),
    ('personal folder', 'in [~]/Documents/prints'),
    ('macOS volume', '[/]Volumes/Backup/prints'),
    ('iCloud Drive folder', 'Library/Mobile[ ]Documents/prints'),
    ('iCloud Drive folder', 'com~apple[~]CloudDocs'),
    ('sandbox folder', '[/]mnt/user-data/uploads'),
    ('sandbox folder', '[/]tmp/claude-0'),
    ('local host name', 'Open http://printer[.]local.'),
    ('local host name', 'the share at files[.]lan, then'),
    ('local host name', 'host[.]home[.]arpa'),
    ('local host name', 'A tailnet name: host.tail0000[.]ts[.]net.'),
    ('local host name', 'db.example[.]internal:5432'),
    ('local host name', 'http://printer[.]local[/]home/user'),
    ('private IPv4 address', 'The printer is at 192[.]168.0.99.'),
    ('private IPv4 address', '10[.]0.0.1:8080'),
    ('private IPv4 address', '172[.]16.0.2 and'),
    ('private IPv4 address', 'https://172[.]31.255.255[/]home/user'),
    ('network share or SSH URL', 'smb[:]//server/share'),
    ('network share or SSH URL', 'ssh[:]//host/prints'),
    ('printer connection setting', '    "printhost_apikey"[:] "0123abcd",'),
    ('printer connection setting', '"print_host"[:] ["printer-host"],'),
    ('printer connection setting', 'printhost_password [=] secret'),
    ('printer connection setting', "printhost_user[:] 'someone'"),
    ('email address', 'Write to someone[@]gmail.com.'),
    ('email address', 'someone[@]users.noreply.github.com'),
]

# Lines that look a little like a personal path, a host name or an address, but aren't.
LEFT_ALONE = [
    'localhost:8000, 127.0.0.1 and 0.0.0.0',
    'Pillow 10.4.0, numpy==2.1.3 and Windows SDK 10.0.22621.0',
    'v10.0.1.2 and 10.0.1.2.3',
    'printer.local.example.com and printer.localhost',
    'local = threading.local()',
    'host.docker.internal and gateway.docker.internal:8080',
    'git clone git@github.com:Mementoria/stareo.git',
    'ssh -T git@github.com',
    'someone@example.com and someone@mail.example.org',
    'Co-Authored-By: Claude <noreply@anthropic.com>, Committer: GitHub <noreply@github.com>',
    'image@2x.png, react@18.3.1 and actions/checkout@abc123 # v4.2.2',
    'https://github.com/owner/repository/blob/main/src/home/page.md',
    'https://example.com/Users/guide',
    '/home/runner/work/stareo/stareo',
    'www.3dbenchy.com and https://creativecommons.org/licenses/by-nc-sa/4.0/',
    '"printhost_apikey": "", "print_host": [""], "printhost_authorization_type": "key",',
    'printhost_user = ',
    "printhost_apikey: ''",
    '"printhost_password": null',
]


def refang(sample: str) -> str:
    """The sample with its bracketed characters unwrapped, so that files[.]lan is checked as a host name."""
    return re.sub(r'\[(.)\]', r'\1', sample)


def test_samples_are_written_so_this_file_passes():
    for _, sample in REPORTED:
        assert not list(hits(sample)), sample
        assert refang(sample) != sample, sample


@pytest.mark.parametrize(('what', 'sample'), REPORTED, ids=[sample for _, sample in REPORTED])
def test_reported(what, sample):
    assert [found for _, found, _ in hits(refang(sample))] == [what]


@pytest.mark.parametrize('line', LEFT_ALONE)
def test_left_alone(line):
    assert not list(hits(line))


def test_every_pattern_has_a_sample():
    names = {what for what, _ in PATTERNS} | {'email address'}
    assert names == {what for what, _ in REPORTED}


def test_hits_give_the_line_number_and_the_match():
    text = 'first line\nprinter at 192[.]168.0.99.\nmail someone[@]gmail.com\n'
    assert list(hits(refang(text))) == [(2, 'private IPv4 address', refang('192[.]168.0.99')),
                                        (3, 'email address', refang('someone[@]gmail.com'))]


def test_private_words_are_whole_words_in_any_case():
    private = private_words('Zyxwing\n  two words \n\n')
    text = 'zyxwing, Two Words\nZyxwings and zyxwing_x and two wordsmith\n'
    assert list(hits(text, private)) == [(1, 'private word', 'zyxwing'), (1, 'private word', 'Two Words')]
    assert private_words('\n \n') is None and private_words(None) is None


def test_reads_the_text_files_in_a_3mf_project(tmp_path: Path):
    project = tmp_path / 'print.3MF'
    with zipfile.ZipFile(project, 'w') as archive:
        archive.writestr('Metadata/project_settings.config', refang('{\n  "printhost_apikey"[:] "0123abcd"\n}\n'))
        archive.writestr('Metadata/plate_1.png', b'\x89PNG\0\0binary')
        archive.writestr('3D/', b'')
    assert [(member, [what for _, what, _ in hits(text)]) for member, text in texts(project)] == [
        ('Metadata/project_settings.config', ['printer connection setting'])]


def test_reads_a_text_file_and_skips_a_binary_one(tmp_path: Path):
    (tmp_path / 'broken.3mf').write_text('not a zip file\n')
    (tmp_path / 'image.png').write_bytes(b'\x89PNG\0\0binary')
    assert list(texts(tmp_path / 'broken.3mf')) == [('', 'not a zip file\n')]
    assert list(texts(tmp_path / 'image.png')) == []
    assert list(texts(tmp_path / 'missing.txt')) == []


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE'):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    monkeypatch.setattr(check_personal_paths, 'REPO', tmp_path)
    subprocess.run(['git', 'init', '-q'], cwd=tmp_path, check=True)
    (tmp_path / 'LICENSES').mkdir()
    (tmp_path / 'LICENSES' / 'X.txt').write_text(refang('someone[@]gmail.com\n'))
    (tmp_path / 'notes.md').write_text(refang('fine\nmail someone[@]gmail.com\n'))
    (tmp_path / 'line\nbreak.md').write_text(refang('[/]Users/someone\n'))
    with zipfile.ZipFile(tmp_path / 'print.3mf', 'w') as archive:
        archive.writestr('Metadata/project_settings.config', refang('"print_host"[:] "printer-host"\n'))
    subprocess.run(['git', 'add', '.'], cwd=tmp_path, check=True)
    return tmp_path


def test_prints_where_and_what_but_not_the_match(repo: Path, capsys: pytest.CaptureFixture[str]):
    assert main([]) == 1
    out = capsys.readouterr().out.splitlines()
    assert out == ["'line\\nbreak.md':1: macOS home folder", 'notes.md:2: email address',
                   'print.3mf:Metadata/project_settings.config:1: printer connection setting']
    assert main(['--show-matches']) == 1
    assert capsys.readouterr().out.splitlines()[1] == refang('notes.md:2: email address: someone[@]gmail.com')


def test_private_words_and_untracked_files(repo: Path, capsys: pytest.CaptureFixture[str],
                                           monkeypatch: pytest.MonkeyPatch):
    subprocess.run(['git', 'rm', '-q', '--cached', 'notes.md', 'line\nbreak.md', 'print.3mf'], cwd=repo, check=True)
    (repo / 'other.md').write_text('Runs on Zyxwing\n')
    subprocess.run(['git', 'add', 'other.md'], cwd=repo, check=True)
    assert main([]) == 0
    assert capsys.readouterr().out == '1 text files checked, no personal paths or addresses\n'
    monkeypatch.setenv('PRIVATE_WORDS', 'zyxwing')
    assert main(['--private-words-env', 'PRIVATE_WORDS']) == 1
    out = capsys.readouterr().out
    assert out == 'other.md:1: private word\n' and 'Zyxwing' not in out
    assert main(['--untracked']) == 1
    assert 'notes.md:2: email address\n' in capsys.readouterr().out


@pytest.mark.parametrize(('name', 'expected'), [
    ('docs/a.md', 'docs/a.md'),
    ('line\nbreak.md', "'line\\nbreak.md'"),
    ('::warning::x.md', "'::warning::x.md'"),
    ('  ::add-mask::x', "'  ::add-mask::x'"),
    ('##[group]x.md', "'##[group]x.md'"),
    ('docs/::x.md', 'docs/::x.md'),
])
def test_how_a_path_is_printed(name: str, expected: str) -> None:
    assert shown(name) == expected
