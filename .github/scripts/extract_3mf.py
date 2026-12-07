"""Take the files out of every 3MF project in the repository's history.

    python .github/scripts/extract_3mf.py FOLDER

A 3MF project is a zip file, which gitleaks doesn't open, and a slicer keeps
printer connection settings, such as an API key, in it. This writes the files
of each version of each 3MF project that any branch or tag ever held to
FOLDER/<blob hash>/, so that gitleaks can scan them, a project deleted in a
later commit included. Prints the number of projects, and exits with status 1
when one of them isn't a zip file.
"""
from __future__ import annotations

import io
import subprocess
import sys
import zipfile
from pathlib import Path

NO_BLOB = '0' * 40


def git(*args: str) -> bytes:
    return subprocess.run(['git', *args], check=True, capture_output=True).stdout


def project_blobs() -> list[str]:
    """The hash of each version of a .3mf file, in any case, in the history of every branch and tag."""
    raw = git('log', '--all', '--diff-merges=separate', '--no-renames', '--format=', '--raw', '--no-abbrev',
              '--', ':(icase)*.3mf').decode('utf-8', errors='replace')
    blobs = {line.split()[3] for line in raw.splitlines() if line.startswith(':')}
    return sorted(blobs - {NO_BLOB})


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    folder = Path(argv[0])
    folder.mkdir(parents=True, exist_ok=True)
    unreadable = []
    blobs = project_blobs()
    for blob in blobs:
        try:
            with zipfile.ZipFile(io.BytesIO(git('cat-file', 'blob', blob))) as project:
                project.extractall(folder / blob)
        except zipfile.BadZipFile:
            unreadable.append(blob)
    for blob in unreadable:
        print(f"::error::The 3MF project with blob {blob[:12]} isn't a zip file.")
    print(f'{len(blobs)} version(s) of 3MF projects found, {len(blobs) - len(unreadable)} taken out to {folder}')
    return 1 if unreadable else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
