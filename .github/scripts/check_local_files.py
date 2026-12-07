"""Check that no local working files are committed.

    python .github/scripts/check_local_files.py [--untracked]

Fails on a file that `git ls-files` lists when it is:

- in a folder whose name starts with a dot, other than .github;
- in a folder named plans or specs, in any case;
- a Markdown file named after a date, such as 2026-01-31-notes.md;
- an AI assistant's per-user file, CLAUDE.local.md or
  .claude/settings.local.json, at any depth.

Editors, AI assistants and planning tools keep their settings, plans and
progress notes in such places, and those belong on the machine that wrote
them. .gitignore keeps most of them out; this check also catches one added
with git add --force. When a folder like these should be committed after all,
add its path to ALLOWED_FOLDERS. check_commits.py applies the same rules to
the files that each commit of a pull request adds.

--untracked also checks files that git doesn't track yet and doesn't ignore.
Prints each path, quoted, with the rules it breaks, and exits with status 1 if
there is any.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence

from check_personal_paths import listed_files

# Folders that the rules would reject but that belong in the repository, as paths from its root.
ALLOWED_FOLDERS = frozenset({'.github'})
PLANS_FOLDERS = frozenset({'plans', 'specs'})
DATED_NOTES = re.compile(r'\d{4}-\d{2}-\d{2}[-_].*\.md', re.IGNORECASE)
ASSISTANT_FILES = re.compile(r'(?:^|/)(?:CLAUDE\.local\.md|\.claude/settings\.local\.json)$', re.IGNORECASE)


def problems(path: str) -> list[str]:
    """The rules that a file's path, relative to the repository root, breaks."""
    *folders, name = path.split('/')
    found: list[str] = []
    for depth, folder in enumerate(folders, start=1):
        if '/'.join(folders[:depth]) in ALLOWED_FOLDERS:
            continue
        if folder.startswith('.'):
            found.append('hidden folder')
        elif folder.lower() in PLANS_FOLDERS:
            found.append('plans or specs folder')
    if DATED_NOTES.fullmatch(name):
        found.append('dated notes file')
    if ASSISTANT_FILES.search(path):
        found.append("AI assistant's per-user file")
    return list(dict.fromkeys(found))


def report(paths: Sequence[str], prefix: str = '') -> int:
    """Prints each path that breaks a rule, after a fixed prefix; returns how many do."""
    count = 0
    for path in paths:
        broken = problems(path)
        if broken:
            print(f'{prefix}Local working file? {path!r}: {", ".join(broken)}')
            count += 1
    return count


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--untracked', action='store_true',
                        help="also check files that git doesn't track yet and doesn't ignore")
    args = parser.parse_args(argv)
    paths = listed_files(args.untracked)
    found = report(paths)
    if found:
        print(f'{found} local working file(s) found; remove them, or allow their folder in '
              'ALLOWED_FOLDERS in .github/scripts/check_local_files.py', file=sys.stderr)
        return 1
    print(f'{len(paths)} paths checked, no local working files')
    return 0


if __name__ == '__main__':
    sys.exit(main())
