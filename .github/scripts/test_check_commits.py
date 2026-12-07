"""Tests for check_commits.py, on small repositories made for each test.

    python -m pytest -q .github/scripts/test_check_commits.py

Samples that must be reported are written with one character in square
brackets, such as someone[@]gmail.com, so that the checks don't report this
file. `refang` takes the brackets out.
"""
from __future__ import annotations

import io
import os
import re
import subprocess
import zipfile
from pathlib import Path

import pytest
from check_commits import (
    DEPENDABOT_EMAIL,
    Commit,
    added_files,
    added_lines,
    binary_texts,
    check,
    main,
    maintainers_pull_request,
    noreply,
    patch_path,
    pull_request_commits,
    signed_off,
)
from check_personal_paths import private_words


def refang(sample: str) -> str:
    """The sample with its bracketed characters unwrapped, so that x[@]y.com is checked as an address."""
    return re.sub(r'\[(.)\]', r'\1', sample)


AUTHOR = ('A. Contributor', 'contributor@example.com')
CLAUDE = ('Claude', 'noreply@anthropic.com')
DEPENDABOT = ('dependabot[bot]', DEPENDABOT_EMAIL)
DEPENDABOT_SIGN_OFF = refang('Signed-off-by: dependabot[bot] <support[@]github.com>')


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    for key in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'PR_AUTHOR', 'AUTHOR_ASSOCIATION',
                'HEAD_REPO', 'BASE_REPO'):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    git('init', '-q', '-b', 'main')
    commit('base', AUTHOR, signoff=True)
    return tmp_path


def git(*args: str, env: dict[str, str] | None = None) -> str:
    return subprocess.run(['git', *args], check=True, capture_output=True, text=True,
                          env={**os.environ, **(env or {})}).stdout.strip()


def commit(message: str, author: tuple[str, str], signoff: bool = False, extra: str = '',
           committer: tuple[str, str] | None = None, files: dict[str, str] | None = None) -> str:
    name, email = author
    committer_name, committer_email = committer or author
    env = {'GIT_AUTHOR_NAME': name, 'GIT_AUTHOR_EMAIL': email,
           'GIT_COMMITTER_NAME': committer_name, 'GIT_COMMITTER_EMAIL': committer_email}
    for path, text in (files or {}).items():
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        if text is None:
            git('rm', '-q', path)
        else:
            Path(path).write_text(text)
            git('add', '-f', path)
    trailers = '\n'.join(([extra] if extra else []) + ([f'Signed-off-by: {name} <{email}>'] if signoff else []))
    body = message + (f'\n\n{trailers}' if trailers else '')
    git('commit', '-q', '--allow-empty', '-m', body, env=env)
    return git('rev-parse', 'HEAD')


def problems(sha: str, pr_author: str | None = None, association: str | None = None,
             private: str | None = None) -> list[str]:
    author_email, committer_email, message = git('show', '-s', '--format=%ae%x00%ce%x00%B', sha).split('\0', 2)
    found = check(Commit(sha, author_email, committer_email, message), pr_author,
                  maintainers_pull_request(association, None, None), private_words(private))
    return [kind for kind, _ in found]


# Sign-off

@pytest.mark.parametrize('message', [
    'Fix\n\nSigned-off-by: A. Contributor <contributor@example.com>',
    'Fix\n\nSigned-off-by: A. Contributor <Contributor@Example.com>',
    'Fix\n\nsigned-off-by: A. Contributor <contributor@example.com>  ',
    'Fix\n\nCo-Authored-By: B <b@example.com>\nSigned-off-by: A. Contributor <contributor@example.com>',
])
def test_a_sign_off_with_the_authors_email_passes(message: str) -> None:
    assert signed_off('contributor@example.com', message)


@pytest.mark.parametrize('message', [
    'Fix',
    'Fix\n\nSigned-off-by: Someone Else <else@example.com>',
    'Fix\n\nSigned-off-by: A. Contributor',
    'Fix\n\nSigned-off-by: A. Contributor <contributor@example.com> and more',
    'Fix the Signed-off-by: A. Contributor <contributor@example.com> parser',
    'Fix\n\nReviewed-by: A. Contributor <contributor@example.com>',
])
def test_a_missing_or_foreign_sign_off_fails(message: str) -> None:
    assert not signed_off('contributor@example.com', message)


def test_reports_only_the_commits_without_a_sign_off(repo: Path) -> None:
    base = git('rev-parse', 'HEAD')
    signed = commit('signed', AUTHOR, signoff=True)
    unsigned = commit('not signed', AUTHOR)
    foreign = commit('signed by someone else', AUTHOR, extra='Signed-off-by: Someone Else <else@example.com>')
    assert [c.sha for c in pull_request_commits(base, 'HEAD')] == [signed, unsigned, foreign]
    assert problems(signed) == []
    assert problems(unsigned) == ['sign-off']
    assert problems(foreign) == ['sign-off']


def test_merge_commits_and_commits_already_on_the_base_are_left_out(repo: Path) -> None:
    commit('old and not signed', AUTHOR)
    base = git('rev-parse', 'HEAD')
    git('checkout', '-q', '-b', 'topic')
    topic = commit('topic', AUTHOR, signoff=True)
    git('checkout', '-q', 'main')
    main_moves_on = commit('main moves on', AUTHOR, signoff=True)
    git('merge', '-q', '--no-ff', '--no-edit', 'topic',
        env={'GIT_AUTHOR_NAME': 'M', 'GIT_AUTHOR_EMAIL': 'm@example.com',
             'GIT_COMMITTER_NAME': 'M', 'GIT_COMMITTER_EMAIL': 'm@example.com'})
    assert sorted(c.sha for c in pull_request_commits(base, 'HEAD')) == sorted([topic, main_moves_on])


@pytest.mark.parametrize('sign_off', [DEPENDABOT_SIGN_OFF, ''])
def test_dependabots_own_commits_in_its_own_pull_requests_are_exempt(repo: Path, sign_off: str) -> None:
    sha = commit('Bump actions/checkout', DEPENDABOT, extra=sign_off, committer=('GitHub', 'noreply@github.com'))
    assert problems(sha, pr_author='dependabot[bot]') == []


@pytest.mark.parametrize('pr_author', ['someone', 'dependabot', 'Dependabot[bot]', None])
def test_a_dependabot_commit_in_anyone_elses_pull_request_needs_a_sign_off(repo: Path, pr_author: str) -> None:
    sha = commit('Bump actions/checkout', DEPENDABOT, extra=DEPENDABOT_SIGN_OFF)
    assert problems(sha, pr_author=pr_author) == ['sign-off']


def test_other_commits_in_a_dependabot_pull_request_need_a_sign_off(repo: Path) -> None:
    sha = commit('Pushed onto the Dependabot branch', AUTHOR)
    assert problems(sha, pr_author='dependabot[bot]') == ['sign-off']


# Email addresses

@pytest.mark.parametrize('email', ['noreply@anthropic.com', 'NoReply@GitHub.com',
                                   refang('123+someone[@]users.noreply.github.com'),
                                   refang('someone[@]users.noreply.github.com')])
def test_noreply_addresses(email: str) -> None:
    assert noreply(email)


@pytest.mark.parametrize('email', ['someone@example.com', '@users.noreply.github.com',
                                   'someone@users.noreply.github.com.example.com', 'noreply@example.com'])
def test_other_addresses(email: str) -> None:
    assert not noreply(email)


@pytest.mark.parametrize('association', ['OWNER', 'MEMBER', 'COLLABORATOR'])
def test_a_maintainers_pull_request_needs_noreply_addresses(repo: Path, association: str) -> None:
    good = commit('Fix', CLAUDE, signoff=True, committer=('GitHub', 'noreply@github.com'))
    personal_author = commit('Fix', AUTHOR, signoff=True, committer=CLAUDE)
    personal_committer = commit('Fix', CLAUDE, signoff=True, committer=AUTHOR)
    assert problems(good, association=association) == []
    assert problems(personal_author, association=association) == ['identity']
    assert problems(personal_committer, association=association) == ['identity']


@pytest.mark.parametrize('association', ['CONTRIBUTOR', 'FIRST_TIME_CONTRIBUTOR', 'NONE', None])
def test_an_outside_pull_request_may_use_any_address(repo: Path, association: str) -> None:
    sha = commit('Fix', AUTHOR, signoff=True)
    assert problems(sha, association=association) == []


@pytest.mark.parametrize(('association', 'head_repo', 'base_repo', 'expected'), [
    ('OWNER', 'someone/fork', 'owner/repo', True),
    ('CONTRIBUTOR', 'owner/repo', 'owner/repo', True),
    ('NONE', 'owner/repo', 'owner/repo', True),
    ('CONTRIBUTOR', 'someone/fork', 'owner/repo', False),
    ('CONTRIBUTOR', '', '', False),
    (None, None, None, False),
])
def test_a_pull_request_from_a_branch_of_the_repository_is_a_maintainers(
        association: str | None, head_repo: str | None, base_repo: str | None, expected: bool) -> None:
    assert maintainers_pull_request(association, head_repo, base_repo) is expected


# Files

def test_reports_a_local_working_file_even_when_a_later_commit_removes_it(repo: Path) -> None:
    base = git('rev-parse', 'HEAD')
    adds = commit('Add notes', AUTHOR, signoff=True, files={'docs/tools/plans/notes.md': 'notes\n'})
    commit('Remove notes', AUTHOR, signoff=True, files={'docs/tools/plans/notes.md': None})
    commit('Add settings', AUTHOR, signoff=True, files={'web/.tool/settings.json': '{}\n'})
    assert added_files(adds) == ['docs/tools/plans/notes.md']
    assert [problems(c.sha) for c in pull_request_commits(base, 'HEAD')] == [['files'], [], ['files']]


def test_reports_a_file_renamed_into_a_hidden_folder(repo: Path) -> None:
    commit('Add', AUTHOR, signoff=True, files={'notes.txt': 'notes\n'})
    Path('.tool').mkdir()
    git('mv', 'notes.txt', '.tool/notes.txt')
    sha = commit('Move', AUTHOR, signoff=True)
    assert added_files(sha) == ['.tool/notes.txt']
    assert problems(sha) == ['files']


# Added lines

def test_reports_an_added_line_by_file_and_line_number(repo: Path) -> None:
    commit('Add', AUTHOR, signoff=True, files={'docs/a.md': 'one\ntwo\nthree\n'})
    sha = commit('Change', AUTHOR, signoff=True,
                 files={'docs/a.md': refang('one\nsee [/]Users/someone/prints\nthree\nmail someone[@]gmail.com\n')})
    assert list(added_lines(sha)) == [('docs/a.md', 2, refang('see [/]Users/someone/prints')),
                                      ('docs/a.md', 4, refang('mail someone[@]gmail.com'))]
    assert problems(sha) == ['lines', 'lines']


def test_a_line_that_a_later_commit_removes_is_still_reported(repo: Path) -> None:
    adds = commit('Add', AUTHOR, signoff=True, files={'a.md': refang('printer at 192[.]168.0.99\n')})
    removes = commit('Remove', AUTHOR, signoff=True, files={'a.md': 'printer\n'})
    assert problems(adds) == ['lines']
    assert problems(removes) == []


def test_added_lines_in_license_texts_and_lines_starting_with_plus_signs(repo: Path) -> None:
    sha = commit('Add', AUTHOR, signoff=True,
                 files={'LICENSES/X.txt': refang('someone[@]gmail.com\n'), 'b.md': '+++ b/c.md\n++x\n'})
    assert sorted(added_lines(sha)) == [('LICENSES/X.txt', 1, refang('someone[@]gmail.com')),
                                        ('b.md', 1, '+++ b/c.md'), ('b.md', 2, '++x')]
    assert problems(sha) == []


def test_paths_as_a_patch_writes_them(repo: Path) -> None:
    assert patch_path('b/a b.md\t') == 'b/a b.md'
    assert patch_path('"b/x\\n::warning::y.md"') == 'b/x\n::warning::y.md'
    assert patch_path('"b/a\\tb.md"') == 'b/a\tb.md'
    assert patch_path('"b/unbalanced\\"') == '"b/unbalanced\\"'
    sha = commit('Add', AUTHOR, signoff=True,
                 files={'a b.md': refang('someone[@]gmail.com\n'), 'x\ty.md': refang('someone[@]gmail.com\n'),
                        'LICENSES/a b.txt': refang('someone[@]gmail.com\n')})
    assert sorted(path for path, _, _ in added_lines(sha)) == ['LICENSES/a b.txt', 'a b.md', 'x\ty.md']
    assert problems(sha) == ['lines', 'lines']


def test_a_carriage_return_doesnt_end_the_hunk(repo: Path) -> None:
    adds = commit('Add', AUTHOR, signoff=True,
                  files={'export.csv': refang('Name,Path\rprinter,[/]Users/someone/prints\r'),
                         'notes.md': refang('intro\nsee\r[/]Users/someone/models\nmail someone[@]gmail.com\n')})
    commit('Remove', AUTHOR, signoff=True, files={'export.csv': 'Name\n', 'notes.md': 'intro\n'})
    assert sorted(path for path, _, _ in added_lines(adds)) == ['export.csv', 'notes.md', 'notes.md', 'notes.md']
    assert problems(adds) == ['lines', 'lines', 'lines']


def test_a_binary_marked_file_with_an_unusual_name(repo: Path) -> None:
    commit('Mark STL files binary', AUTHOR, signoff=True, files={'.gitattributes': '*.stl binary\n'})
    name = b'models/a\rb\xff.stl'
    Path('models').mkdir()
    Path(os.fsdecode(name)).write_text(refang('solid someone[@]gmail.com\n'))
    git('add', os.fsdecode(name))
    sha = commit('Add a model', AUTHOR, signoff=True)
    assert [path for path, _ in binary_texts(sha)] == [os.fsdecode(name)]
    assert problems(sha) == ['lines']


def test_a_text_file_that_gitattributes_marks_binary_is_checked_whole(repo: Path) -> None:
    solid = 'solid x\nfacet normal 0 0 1\nendsolid x\n'
    base = git('rev-parse', 'HEAD')
    commit('Mark STL files binary', AUTHOR, signoff=True, files={'.gitattributes': '*.stl binary\n'})
    clean = commit('Add a model', AUTHOR, signoff=True, files={'models/a.stl': solid})
    changed = commit('Change the model', AUTHOR, signoff=True,
                     files={'models/a.stl': refang('solid made by someone[@]gmail.com\n') + solid})
    licensed = commit('Add a license', AUTHOR, signoff=True,
                      files={'LICENSES/a.stl': refang('solid someone[@]gmail.com\n')})
    Path('models/b.stl').write_bytes(b'\0' * 80 + refang('someone[@]gmail.com').encode())
    git('add', 'models/b.stl')
    binary = commit('Add a binary model', AUTHOR, signoff=True)
    assert list(added_lines(changed)) == []
    assert list(binary_texts(changed)) == [('models/a.stl', refang('solid made by someone[@]gmail.com\n') + solid)]
    assert list(binary_texts(binary)) == []
    assert [problems(sha) for sha in (clean, changed, licensed, binary)] == [[], ['lines'], [], []]
    assert [problems(c.sha) for c in pull_request_commits(base, 'HEAD')] == [[], [], ['lines'], [], []]


def test_reports_a_3mf_project_by_file_and_line(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    def project(text: str) -> None:
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            archive.writestr('Metadata/project_settings.config', text)
        Path('prints/a.3MF').write_bytes(data.getvalue())
        git('add', 'prints/a.3MF')

    base = git('rev-parse', 'HEAD')
    Path('prints').mkdir()
    project('{\n  "print_host": ""\n}\n')
    clean = commit('Add a project', AUTHOR, signoff=True)
    project(refang('{\n  "print_host"[:] "printer-host"\n}\n'))
    changed = commit('Change the project', AUTHOR, signoff=True)
    later = commit('Change something else', AUTHOR, signoff=True, files={'a.md': 'a\n'})
    assert [problems(sha) for sha in (clean, changed, later)] == [[], ['projects'], []]
    assert main([base, 'HEAD']) == 1
    assert (f"::error::Commit {changed[:12]} adds a 3MF project with a printer connection setting: "
            "'prints/a.3MF', file 'Metadata/project_settings.config', line 2.") in capsys.readouterr().out


def test_reports_a_private_word_in_an_added_line(repo: Path) -> None:
    sha = commit('Add', AUTHOR, signoff=True, files={'a.md': 'Runs on Zyxwing tonight\n'})
    assert problems(sha) == []
    assert problems(sha, private='zyxwing\n') == ['lines']


# The whole check

def test_exit_status_and_log(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    base = git('rev-parse', 'HEAD')
    assert main([base, 'HEAD']) == 0
    assert '0 commit(s) checked' in capsys.readouterr().out
    sha = commit('::warning::not signed', ('::error::Name', 'contributor@example.com'),
                 files={'.tool/x.md': refang('::warning::someone[@]gmail.com\n')})
    assert main([base, 'HEAD']) == 1
    out = capsys.readouterr().out
    assert f'::error::Commit {sha[:12]} is not signed off by its author.' in out
    assert f"::error::Commit {sha[:12]} adds a local working file, '.tool/x.md' (hidden folder)." in out
    assert f"::error::Commit {sha[:12]} adds a line with an email address: '.tool/x.md', line 1." in out
    assert 'git rebase --signoff' in out and 'git rebase -i' in out
    # Nothing from the commit itself reaches the log.
    assert 'Name' not in out and 'not signed\n' not in out and '::warning::' not in out
    assert 'gmail' not in out


def test_the_environment_variables(repo: Path, capsys: pytest.CaptureFixture[str],
                                   monkeypatch: pytest.MonkeyPatch) -> None:
    base = git('rev-parse', 'HEAD')
    commit('Bump', DEPENDABOT)
    commit('Fix', AUTHOR, signoff=True)
    monkeypatch.setenv('PR_AUTHOR', 'dependabot[bot]')
    assert main([base, 'HEAD']) == 0
    assert 'Noreply addresses were not required' in capsys.readouterr().out
    monkeypatch.setenv('AUTHOR_ASSOCIATION', 'MEMBER')
    assert main([base, 'HEAD']) == 1
    assert 'not a noreply address' in capsys.readouterr().out
    monkeypatch.setenv('AUTHOR_ASSOCIATION', 'CONTRIBUTOR')
    monkeypatch.setenv('HEAD_REPO', 'someone/fork')
    monkeypatch.setenv('BASE_REPO', 'owner/repo')
    assert main([base, 'HEAD']) == 0
    assert 'Noreply addresses were not required' in capsys.readouterr().out
    monkeypatch.setenv('HEAD_REPO', 'owner/repo')
    assert main([base, 'HEAD']) == 1
    assert 'not a noreply address' in capsys.readouterr().out


def test_private_words_from_the_environment(repo: Path, capsys: pytest.CaptureFixture[str],
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    base = git('rev-parse', 'HEAD')
    commit('Add', AUTHOR, signoff=True, files={'a.md': 'Runs on Zyxwing tonight\n'})
    monkeypatch.setenv('PRIVATE_WORDS', '')
    assert main(['--private-words-env', 'PRIVATE_WORDS', base, 'HEAD']) == 0
    assert '::notice::PRIVATE_WORDS lists no private words' in capsys.readouterr().out
    monkeypatch.setenv('PRIVATE_WORDS', 'Zyxwing')
    assert main(['--private-words-env', 'PRIVATE_WORDS', base, 'HEAD']) == 1
    out = capsys.readouterr().out
    assert "adds a line with a private word: 'a.md', line 1." in out and 'Zyxwing' not in out


def test_a_base_that_is_not_in_the_clone_fails(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(['0' * 40, 'HEAD']) == 1
    assert 'not in this clone' in capsys.readouterr().out


def test_needs_two_arguments(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_:
        main(['only-one'])
    assert exit_.value.code == 2
    assert 'the following arguments are required: head' in capsys.readouterr().err
