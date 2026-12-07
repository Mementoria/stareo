"""Check the repository's files for personal paths, host names and contact details.

    python .github/scripts/check_personal_paths.py [--untracked] [--show-matches]
        [--private-words-env NAME]

Scans the text files that `git ls-files` lists, except the license texts in
LICENSES/, and the text files inside 3MF projects, for:

- home folders on macOS, Linux (except the CI runner's) and Windows;
- typical personal folders under a home folder, written with a tilde;
- mounted volumes on macOS and iCloud Drive folders;
- the working folders of hosted coding sandboxes;
- local network host names, under .local, .lan, .internal, .home.arpa or
  .ts.net, except Docker's own names under .docker.internal, private IPv4
  addresses (RFC 1918), and network-share or SSH URLs;
- a slicer's printer connection settings that hold a value: the printer's
  host, API key, user name or password;
- email addresses, except addresses at the example domains, GitHub's SSH
  user, git@github.com, and the service addresses that commits carry,
  noreply@anthropic.com and noreply@github.com.

A home folder inside a web address, such as https://example.com/home/page,
isn't reported, and neither is a host name followed by a parenthesis, such as
the call threading.local().

A private name that looks like any other word, such as a machine's name
without a local domain, can't be listed here without publishing it. Pass
--private-words-env NAME to also report the words or names listed in the
environment variable NAME, one per line, as whole words in any case: CI reads
that list from a secret, so it stays out of the repository. A review still
has to catch the rest. The check also reports some things that aren't
personal: a version number with four parts that starts like a private address
(write it with a leading v), and code that reads an attribute named after a
local domain, such as a `.local` attribute (rename it).

--untracked also scans files that git doesn't track yet and doesn't ignore.
Prints file:line and the kind of each hit, and exits with status 1 if there is
any. It doesn't print the matched text, because CI logs are public:
--show-matches adds it, for local use only. The patterns are written so that
this file doesn't match them.
"""
from __future__ import annotations

import argparse
import io
import os
import re
import subprocess
import sys
import zipfile
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKIPPED_FOLDERS = ('LICENSES/',)

_SEP = r'(?:\\\\|\\|/)+'
PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ('macOS home folder', re.compile(r'/(?:Users)/[A-Za-z0-9._-]')),
    ('Linux home folder', re.compile(r'/(?:home)/(?!runner\b)[A-Za-z0-9._-]')),
    ('Windows home folder', re.compile(rf'\b[A-Za-z]:{_SEP}(?i:users){_SEP}[A-Za-z0-9._-]')),
    ('personal folder', re.compile(r'~/(?:Developer|Documents|Desktop|Downloads|Library|Dropbox)\b',
                                   re.IGNORECASE)),
    ('macOS volume', re.compile(r'/(?:Volumes)/')),
    ('iCloud Drive folder', re.compile(r'Mobile(?: |%20|\\ )Documents|com~apple~(?:CloudDocs)')),
    ('sandbox folder', re.compile(r'/mnt/(?:user-data|project-files)\b|/tmp/(?:claude)')),
    # A name may end a sentence, but a longer name, a word or a call doesn't count.
    ('local host name', re.compile(r'(?<![\w.-])(?:[A-Za-z0-9-]+\.)+(?:local|lan|internal|home\.arpa|ts\.net)'
                                   r'(?![\w(-]|\.[\w-])', re.IGNORECASE)),
    ('private IPv4 address', re.compile(r'(?<![\w.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}'
                                        r'|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?!\w|\.\d)')),
    ('network share or SSH URL', re.compile(r'\b(?:smb|afp|nfs|ssh|sftp)://', re.IGNORECASE)),
    # As a slicer writes them: "key": "value" or ["value"] in JSON, key = value in INI files.
    ('printer connection setting', re.compile(r'(?<![\w-])(?:print_host(?:_webui)?|printhost_(?:apikey|user|password))'
                                              r'["\']?[ \t]*[:=][ \t]*\[?[ \t]*'
                                              r'["\']?(?!null\b)[^"\'\s,\[\]]')),
)
HOME_FOLDERS = frozenset({'macOS home folder', 'Linux home folder'})
WEB_ADDRESS = re.compile(r'https?://[^\s"\'<>()\[\]{}`]+', re.IGNORECASE)
# Names that Docker defines, the same on every machine.
ALLOWED_HOST_DOMAINS = ('docker.internal',)
EMAIL = re.compile(r'(?<![\w.%+-])[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}\b')
ALLOWED_EMAIL_DOMAINS = ('example.com', 'example.org', 'example.net')
# GitHub's SSH user, as in git@github.com:owner/repository.git, and the addresses of Claude's
# commits and of GitHub's web commits.
ALLOWED_EMAILS = frozenset({'git@github.com', 'noreply@anthropic.com', 'noreply@github.com'})
# Endings that make a file name such as name@2x.png look like an address.
FILE_ENDINGS = frozenset({'png', 'jpg', 'jpeg', 'gif', 'svg', 'webp', 'avif', 'ico'})
PRIVATE_WORD = 'private word'


def listed_files(untracked: bool) -> list[str]:
    """Paths relative to the repository root, as git lists them."""
    commands = [['git', 'ls-files', '-z']]
    if untracked:
        commands.append(['git', 'ls-files', '-z', '--others', '--exclude-standard'])
    paths: set[str] = set()
    for command in commands:
        result = subprocess.run(command, cwd=REPO, capture_output=True, check=True)
        paths.update(name for name in result.stdout.decode('utf-8').split('\0') if name)
    return sorted(paths)


def private_words(text: str | None) -> re.Pattern[str] | None:
    """A pattern for the words listed one per line in text, as whole words in any case; None for no words."""
    words = sorted({word.strip() for word in (text or '').splitlines() if word.strip()}, key=len, reverse=True)
    if not words:
        return None
    return re.compile(r'(?<!\w)(?:' + '|'.join(map(re.escape, words)) + r')(?!\w)', re.IGNORECASE)


def private_words_from_env(name: str | None) -> re.Pattern[str] | None:
    """The private-word pattern for the list in environment variable name; prints a notice when it's empty."""
    if name is None:
        return None
    pattern = private_words(os.environ.get(name))
    if pattern is None:
        print(f'::notice::{name} lists no private words, so they were not checked.')
    return pattern


def _in_domains(name: str, domains: Sequence[str]) -> bool:
    name = name.lower()
    return any(name == domain or name.endswith('.' + domain) for domain in domains)


def allowed_email(address: str) -> bool:
    address = address.lower()
    domain = address.rsplit('@', 1)[1]
    return (address in ALLOWED_EMAILS or domain.rsplit('.', 1)[1] in FILE_ENDINGS
            or _in_domains(domain, ALLOWED_EMAIL_DOMAINS))


def allowed(what: str, match: re.Match[str], web_addresses: Sequence[tuple[int, int]]) -> bool:
    """Whether a pattern's match is a known exception."""
    if what == 'local host name':
        return _in_domains(match.group(), ALLOWED_HOST_DOMAINS)
    if what in HOME_FOLDERS:
        return any(start < match.start() < end for start, end in web_addresses)
    return False


def hits(text: str, private: re.Pattern[str] | None = None) -> Iterator[tuple[int, str, str]]:
    """(line, what, match) for each personal path, host name, address or private word in a file's text."""
    for number, line in enumerate(text.splitlines(), start=1):
        web_addresses = [found.span() for found in WEB_ADDRESS.finditer(line)]
        for what, pattern in PATTERNS:
            for match in pattern.finditer(line):
                if not allowed(what, match, web_addresses):
                    yield number, what, match.group()
        for match in EMAIL.finditer(line):
            if not allowed_email(match.group()):
                yield number, 'email address', match.group()
        if private is not None:
            for match in private.finditer(line):
                yield number, PRIVATE_WORD, match.group()


def decode(data: bytes) -> str | None:
    """The text of a file's bytes, or None for a binary file."""
    if b'\0' in data[:8192]:
        return None
    return data.decode('utf-8', errors='replace')


def texts(path: Path) -> Iterator[tuple[str, str]]:
    """(member, text) for a text file (member ''), or for each text file inside a 3MF project.

    A binary file, or one that no longer exists, gives nothing.
    """
    try:
        data = path.read_bytes()
    except (FileNotFoundError, IsADirectoryError):
        return
    yield from contents(path.name, data)


def contents(name: str, data: bytes) -> Iterator[tuple[str, str]]:
    """(member, text) for the bytes of the file called name, as texts() gives them."""
    if name.lower().endswith('.3mf'):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as project:
                members = [(info.filename, project.read(info)) for info in project.infolist() if not info.is_dir()]
        except zipfile.BadZipFile:
            pass
        else:
            for name, content in members:
                text = decode(content)
                if text is not None:
                    yield name, text
            return
    text = decode(data)
    if text is not None:
        yield '', text


def shown(name: str) -> str:
    """A path as printed: quoted when it holds a character that could end the line or hide something, or
    when it could be read as a workflow command."""
    plain = name.isprintable() and not name.lstrip().startswith(('::', '##['))
    return name if plain else repr(name)


def scan(paths: Iterable[str], private: re.Pattern[str] | None = None,
         show_matches: bool = False) -> tuple[int, int]:
    """Prints each hit in the files at paths, relative to REPO; returns (files checked, hits)."""
    found = checked = 0
    for path in paths:
        if path.startswith(SKIPPED_FOLDERS):
            continue
        scanned = False
        for member, text in texts(REPO / path):
            scanned = True
            where = shown(path) + (f':{shown(member)}' if member else '')
            for line, what, match in hits(text, private):
                print(f'{where}:{line}: {what}' + (f': {match}' if show_matches else ''))
                found += 1
        checked += scanned
    return checked, found


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--untracked', action='store_true',
                        help="also scan files that git doesn't track yet and doesn't ignore")
    parser.add_argument('--show-matches', action='store_true',
                        help='also print the matched text (not in CI: its logs are public)')
    parser.add_argument('--private-words-env', metavar='NAME',
                        help='also report the words listed, one per line, in this environment variable')
    args = parser.parse_args(argv)
    private = private_words_from_env(args.private_words_env)
    checked, found = scan(listed_files(args.untracked), private, args.show_matches)
    if found:
        print(f'{found} personal path(s), address(es) or private word(s) found', file=sys.stderr)
        return 1
    print(f'{checked} text files checked, no personal paths or addresses')
    return 0


if __name__ == '__main__':
    sys.exit(main())
