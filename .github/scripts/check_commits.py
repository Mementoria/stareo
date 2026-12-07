"""Check each commit of a pull request.

    python .github/scripts/check_commits.py [--private-words-env NAME] BASE HEAD

Checks each commit that HEAD has and BASE doesn't, except merge commits. Pull
requests are merged by rebasing, so each of these commits lands on main as it
is and has to pass on its own:

- Sign-off: the message has a `Signed-off-by:` line with the author's email
  address, compared without regard to case, as CONTRIBUTING.md asks under the
  Developer Certificate of Origin. Dependabot's commits in its own pull
  requests are exempt: those whose author is Dependabot, when the PR_AUTHOR
  environment variable is dependabot[bot].
- Email addresses: in a maintainer's pull request, the author and the
  committer use a noreply address: noreply@anthropic.com, noreply@github.com
  or a GitHub noreply address. A pull request is a maintainer's when the
  AUTHOR_ASSOCIATION environment variable is OWNER, MEMBER or COLLABORATOR, or
  when it comes from a branch of the repository itself: HEAD_REPO, the head
  branch's repository, is BASE_REPO.
- Files: the commit adds no file that check_local_files.py rejects.
- Added lines: none holds a personal path, host name, address or link that
  check_personal_paths.py reports, outside LICENSES/, nor, with
  --private-words-env, one of the private words it lists. A text file that
  .gitattributes marks binary, such as an ASCII STL, and the text files inside
  a 3MF project are checked whole when the commit adds or changes them.

The check names a commit by its hash and a file by its path, quoted, so that a
line break in a path can't start a new line in the log. It never prints a
name, an email address, a message or a matched line, so nothing that a pull
request adds reaches the log as a workflow command.
"""
from __future__ import annotations

import argparse
import ast
import os
import re
import subprocess
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from check_local_files import problems as local_file_problems
from check_personal_paths import SKIPPED_FOLDERS, contents, decode, hits, private_words_from_env

SIGN_OFF = re.compile(r'^Signed-off-by:[ \t]*[^<\n]*<([^<>\n]+)>[ \t]*$', re.MULTILINE | re.IGNORECASE)
DEPENDABOT_LOGIN = 'dependabot[bot]'
DEPENDABOT_EMAIL = '49699333+dependabot[bot]@users.noreply.github.com'
MAINTAINERS = frozenset({'OWNER', 'MEMBER', 'COLLABORATOR'})
NOREPLY_EMAILS = frozenset({'noreply@anthropic.com', 'noreply@github.com'})
NOREPLY_DOMAIN = '@users.noreply.github.com'
HUNK = re.compile(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@')

HELP = {
    'sign-off': 'Sign off each commit under the Developer Certificate of Origin, as CONTRIBUTING.md explains: '
                'run git rebase --signoff HEAD~N, where N is the number of commits in the pull request, '
                'then git push --force-with-lease.',
    'identity': "Rewrite those commits with a noreply author and committer email address. Set git's "
                'user.email to one before committing.',
    'files': 'Remove those files from the commits that add them with git rebase -i, not in a later commit, '
             'then git push --force-with-lease.',
    'projects': 'Fix those 3MF projects in the commits that add or change them with git rebase -i, not in a '
                'later commit, then git push --force-with-lease.',
    'lines': 'Remove those lines from the commits that add them with git rebase -i, not in a later commit, '
             'then git push --force-with-lease. To see what matched, run check_personal_paths.py --show-matches '
             'on a checkout of the commit.',
}


@dataclass
class Commit:
    sha: str
    author_email: str
    committer_email: str
    message: str


def git(*args: str) -> str:
    """Git's output as text, with every byte kept.

    Not text mode, which would turn a lone carriage return into a line break and
    so end a patch's hunk early. surrogateescape keeps a name that isn't UTF-8
    as it is, so it can be passed back to git.
    """
    return git_bytes(*args).decode('utf-8', 'surrogateescape')


def git_bytes(*args: str) -> bytes:
    return subprocess.run(['git', *args], check=True, capture_output=True).stdout


def signed_off(author_email: str, message: str) -> bool:
    """Whether the message has a sign-off line with the author's email address."""
    return any(m.group(1).strip().lower() == author_email.strip().lower() for m in SIGN_OFF.finditer(message))


def dependabot_commit(author_email: str, pr_author: str | None) -> bool:
    """Whether a commit is Dependabot's own, in a pull request that Dependabot opened."""
    return pr_author == DEPENDABOT_LOGIN and author_email.strip().lower() == DEPENDABOT_EMAIL


def noreply(email: str) -> bool:
    email = email.strip().lower()
    return email in NOREPLY_EMAILS or (email.endswith(NOREPLY_DOMAIN) and len(email) > len(NOREPLY_DOMAIN))


def pull_request_commits(base: str, head: str) -> list[Commit]:
    """The commits between base and head, oldest first, merges left out."""
    commits = []
    for sha in git('rev-list', '--no-merges', '--reverse', f'{base}..{head}').split():
        author_email, committer_email, message = git('show', '-s', '--format=%ae%x00%ce%x00%B', sha).split('\0', 2)
        commits.append(Commit(sha, author_email, committer_email, message))
    return commits


def added_files(sha: str) -> list[str]:
    """The paths of the files that a commit adds, a renamed file included."""
    names = git('diff-tree', '--root', '--no-commit-id', '-r', '-z', '--name-only', '--no-renames',
                '--diff-filter=AC', sha)
    return [name for name in names.split('\0') if name]


def binary_texts(sha: str) -> Iterator[tuple[str, str]]:
    """(path, text) for each file that a commit adds or changes, that git diffs as binary but that holds text.

    .gitattributes marks some text files binary, such as ASCII STL files, so the
    patch that added_lines reads leaves them out. 3MF projects are left to
    changed_projects.
    """
    stats = git('diff-tree', '--root', '--no-commit-id', '-r', '-z', '--numstat', '--no-renames',
                '--diff-filter=AMT', sha)
    for entry in stats.split('\0'):
        added, _, rest = entry.partition('\t')
        deleted, _, name = rest.partition('\t')
        if added == '-' and deleted == '-' and name and not name.lower().endswith('.3mf'):
            text = decode(git_bytes('cat-file', 'blob', f'{sha}:{name}'))
            if text is not None:
                yield name, text


def changed_projects(sha: str) -> Iterator[tuple[str, bytes]]:
    """(path, content) for each 3MF project that a commit adds or changes."""
    names = git('diff-tree', '--root', '--no-commit-id', '-r', '-z', '--name-only', '--no-renames',
                '--diff-filter=AMT', sha, '--', ':(icase)*.3mf')
    for name in names.split('\0'):
        if name:
            yield name, git_bytes('cat-file', 'blob', f'{sha}:{name}')


def added_lines(sha: str) -> Iterator[tuple[str, int, str]]:
    """(path, line number, text) for each line that a commit adds to a text file."""
    diff = git('-c', 'core.quotePath=false', 'diff-tree', '--root', '--no-commit-id', '-r', '-p', '-U0',
               '--no-renames', '--no-ext-diff', '--no-textconv', '--no-color', sha)
    path, number, in_hunk = '', 0, False
    for line in diff.split('\n'):
        if in_hunk and line[:1] in ('+', '-', ' ', '\\'):
            if line.startswith('+'):
                yield path, number, line[1:]
                number += 1
            continue
        in_hunk = False
        hunk = HUNK.match(line)
        if hunk:
            number, in_hunk = int(hunk.group(1)), True
        elif line.startswith('+++ '):
            name = patch_path(line[4:])
            path = name[2:] if name.startswith('b/') else name
        elif line.startswith('diff --git '):
            path = ''


def patch_path(name: str) -> str:
    """A path as a patch's +++ line writes it: git adds a tab after a name with a space, and quotes a name
    with a tab, a line break, a quote or a backslash, as in a C string."""
    name = name.removesuffix('\t')
    if name.startswith('"') and name.endswith('"') and len(name) > 1:
        try:
            unquoted = ast.literal_eval(name)
        except (SyntaxError, ValueError):
            return name
        if isinstance(unquoted, str):
            return unquoted
    return name


def maintainers_pull_request(association: str | None, head_repo: str | None, base_repo: str | None) -> bool:
    """Whether the pull request's author can push to the repository, or it comes from a branch there."""
    return association in MAINTAINERS or bool(head_repo and head_repo == base_repo)


def check(commit: Commit, pr_author: str | None, maintainer: bool,
          private: re.Pattern[str] | None = None) -> list[tuple[str, str]]:
    """The commit's problems, as (kind, what it does wrong)."""
    found: list[tuple[str, str]] = []
    if not dependabot_commit(commit.author_email, pr_author) and not signed_off(commit.author_email, commit.message):
        found.append(('sign-off', 'is not signed off by its author'))
    if maintainer and not (noreply(commit.author_email) and noreply(commit.committer_email)):
        found.append(('identity', 'has an author or committer email address that is not a noreply address'))
    for path in added_files(commit.sha):
        broken = local_file_problems(path)
        if broken:
            found.append(('files', f'adds a local working file, {path!r} ({", ".join(broken)})'))
    for path, number, text in added_lines(commit.sha):
        if path.startswith(SKIPPED_FOLDERS):
            continue
        for _, what, _ in hits(text, private):
            found.append(('lines', f'adds a line with {article(what)} {what}: {path!r}, line {number}'))
    for path, text in binary_texts(commit.sha):
        if path.startswith(SKIPPED_FOLDERS):
            continue
        for number, what, _ in hits(text, private):
            found.append(('lines', f'adds or changes a text file that .gitattributes marks binary, with '
                                   f'{article(what)} {what}: {path!r}, line {number}'))
    for path, data in changed_projects(commit.sha):
        for member, text in contents(path, data):
            for number, what, _ in hits(text, private):
                found.append(('projects', f'adds a 3MF project with {article(what)} {what}: {path!r}, '
                                          f'file {member!r}, line {number}'))
    return found


def article(noun: str) -> str:
    return 'an' if noun[0] in 'aeiouAEIOU' else 'a'


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--private-words-env', metavar='NAME',
                        help='also report added lines with the words listed, one per line, in this variable')
    parser.add_argument('base')
    parser.add_argument('head')
    args = parser.parse_args(argv)
    private = private_words_from_env(args.private_words_env)
    try:
        commits = pull_request_commits(args.base, args.head)
    except subprocess.CalledProcessError:
        print('::error::The base or the head commit is not in this clone.')
        return 1
    pr_author = os.environ.get('PR_AUTHOR')
    maintainer = maintainers_pull_request(os.environ.get('AUTHOR_ASSOCIATION'), os.environ.get('HEAD_REPO'),
                                          os.environ.get('BASE_REPO'))
    kinds: list[str] = []
    for commit in commits:
        for kind, what in check(commit, pr_author, maintainer, private):
            print(f'::error::Commit {commit.sha[:12]} {what}.')
            kinds.append(kind)
    for kind in dict.fromkeys(kinds):
        print(HELP[kind])
    if kinds:
        return 1
    print(f'{len(commits)} commit(s) checked: each is signed off by its author and passes the other checks.')
    print('Noreply addresses were required: this is a maintainer\'s pull request.' if maintainer else
          'Noreply addresses were not required: this pull request comes from outside the maintainers.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
