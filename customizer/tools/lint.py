"""Check the customizer's .scad files against MakerWorld's limits.

    python customizer/tools/lint.py [FILE.scad ...]

With no arguments it checks customizer/*.scad and customizer/platform-check/*.scad.
It prints each finding as file:line: message and exits with status 1 if there
is any. The rules come from "Customizer" in docs/design.md:

- include and use name only libraries on the lint's list of allowed
  libraries, which is empty, so the customizer stays in one file;
- a file read by import() or surface(), and any top-level default that looks
  like a file name, is exactly default.svg, default.png or default.stl;
- a customizer parameter whose default is a color string is tagged // color;
- text() names a font on the lint's font list, which is empty, since the
  customizer draws its own glyphs.

The checks read OpenSCAD's tokens, so comments and strings never trigger them.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

CUSTOMIZER = Path(__file__).resolve().parents[1]
DEFAULT_GLOBS = ('*.scad', 'platform-check/*.scad')

# Libraries the customizer may include or use, as paths or folder prefixes
# ending in '/'. The customizer is one self-contained file and uses none, so
# the list is empty and every include or use fails. Add a library only after
# checking that MakerWorld bundles it.
ALLOWED_LIBRARIES: frozenset[str] = frozenset()
# Fonts that text() may use. The customizer draws its own glyphs and uses no
# fonts, so the list is empty and every text() fails. Add a font only after
# checking that MakerWorld has it.
ALLOWED_FONTS: frozenset[str] = frozenset()
# The only file names MakerWorld accepts for an upload parameter.
UPLOAD_NAMES = frozenset({'default.svg', 'default.png', 'default.stl'})

FILE_NAME = re.compile(r'[^\s"]+\.(?:3mf|amf|csg|dat|dxf|gif|jpe?g|json|nef3|obj|off|png|scad|stl|svg|txt)',
                       re.IGNORECASE)
# '#RGB' and '#RRGGBB', and the same with an alpha digit or pair.
COLOR = re.compile(r'#(?:[0-9A-Fa-f]{3,4}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})')
GROUP = re.compile(r'\s*\[([^\]]*)\]\s*')
HIDDEN_GROUP = 'Hidden'
COLOR_TAG = 'color'
# Where each call takes its file or font when the argument isn't named.
FILE_CALLS = {'import': 0, 'surface': 0}
TEXT_FONT_POSITION = 2

_TOKEN = re.compile(r'''
    (?P<space>\s+)
  | (?P<line_comment>//[^\n]*)
  | (?P<block_comment>/\*)
  | (?P<string>")
  | (?P<library>\b(?:include|use)[\s>]*<[^>\n]*>)
  | (?P<number>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)
  | (?P<name>\$?[A-Za-z_][A-Za-z0-9_]*)
  | (?P<operator>==|!=|<=|>=|&&|\|\||.)
''', re.VERBOSE | re.DOTALL)
_ESCAPES = {'n': '\n', 't': '\t', 'r': '\r', '"': '"', '\\': '\\'}


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    message: str

    def __str__(self) -> str:
        return f'{self.path}:{self.line}: {self.message}'


@dataclass(frozen=True)
class Token:
    kind: str    # name, number, string, operator, line_comment, block_comment or library
    text: str    # a string's value, a comment's text, or a library's path
    line: int
    end_line: int


class LintError(ValueError):
    """The source can't be read as OpenSCAD tokens."""

    def __init__(self, line: int, message: str) -> None:
        super().__init__(message)
        self.line = line


def tokens(source: str) -> Iterator[Token]:
    """OpenSCAD's tokens, with comments, and with include and use as library tokens."""
    pos, line = 0, 1
    while pos < len(source):
        match = _TOKEN.match(source, pos)
        assert match is not None  # The operator alternative matches any character.
        kind = match.lastgroup
        if kind == 'block_comment':
            end = source.find('*/', match.end())
            if end < 0:
                raise LintError(line, 'unterminated /* comment')
            text, after = source[match.end():end], end + 2
        elif kind == 'string':
            text, after = _string(source, match.end(), line)
        elif kind == 'library':
            text, after = match.group()[match.group().index('<') + 1:-1].strip(), match.end()
            kind = 'library_' + match.group().split('<')[0].strip(' \t\r\n>')
        elif kind == 'line_comment':
            text, after = match.group()[2:], match.end()
        else:
            text, after = match.group(), match.end()
        end_line = line + source.count('\n', pos, after)
        if kind != 'space':
            yield Token(kind, text, line, end_line)
        pos, line = after, end_line


def _string(source: str, start: int, line: int) -> tuple[str, int]:
    """A string's value and the position after its closing quote."""
    out, pos = [], start
    while pos < len(source):
        char = source[pos]
        if char == '"':
            return ''.join(out), pos + 1
        if char == '\\' and pos + 1 < len(source):
            out.append(_ESCAPES.get(source[pos + 1], '\\' + source[pos + 1]))
            pos += 2
        else:
            out.append(char)
            pos += 1
    raise LintError(line, 'unterminated string')


@dataclass
class Assignment:
    name: str
    line: int
    value: list[Token]
    group: str | None
    tag: str | None    # the // comment after the semicolon, on the same line


@dataclass
class Call:
    name: str
    line: int
    positional: list[list[Token]]
    named: dict[str, list[Token]]


def parse(source: str) -> tuple[list[Assignment], list[Call], list[Token]]:
    """Top-level assignments, every call of a module or function, and the library tokens."""
    all_tokens = list(tokens(source))
    code = [token for token in all_tokens if not token.kind.endswith('comment')]
    assignments, calls = [], []
    libraries = [token for token in code if token.kind.startswith('library_')]
    depth, group, previous = 0, None, None
    index_in_code = {id(token): i for i, token in enumerate(code)}
    for i, token in enumerate(all_tokens):
        if token.kind == 'block_comment' and depth == 0:
            found = GROUP.fullmatch(token.text)
            if found:
                group = found.group(1).strip()
            continue
        if token.kind.endswith('comment'):
            continue
        j = index_in_code[id(token)]
        if token.kind == 'operator' and token.text in '([{':
            depth += 1
        elif token.kind == 'operator' and token.text in ')]}':
            depth = max(0, depth - 1)
        elif token.kind == 'name' and _next(code, j, '('):
            if previous is None or previous.text not in ('module', 'function'):
                calls.append(_call(code, j))
        elif token.kind == 'name' and depth == 0 and _next(code, j, '=') and _starts_statement(previous):
            value, end = _until_semicolon(code, j + 2)
            tag = _tag(all_tokens, i, end)
            assignments.append(Assignment(token.text, token.line, value, group, tag))
        previous = token
    return assignments, calls, libraries


def _starts_statement(previous: Token | None) -> bool:
    """Whether a token after `previous` starts a statement."""
    return (previous is None or previous.kind.startswith('library_')
            or (previous.kind == 'operator' and previous.text in (';', '}')))


def _next(code: list[Token], i: int, text: str) -> bool:
    return i + 1 < len(code) and code[i + 1].kind == 'operator' and code[i + 1].text == text


def _until_semicolon(code: list[Token], start: int) -> tuple[list[Token], Token | None]:
    """The tokens of an expression up to its ';' at the same depth, and the ';'."""
    depth = 0
    for i in range(start, len(code)):
        token = code[i]
        if token.kind == 'operator' and token.text in '([{':
            depth += 1
        elif token.kind == 'operator' and token.text in ')]}':
            depth -= 1
        elif token.kind == 'operator' and token.text == ';' and depth == 0:
            return code[start:i], token
    return code[start:], None


def _tag(all_tokens: list[Token], i: int, semicolon: Token | None) -> str | None:
    """The text of a // comment on the same line right after the assignment's ';'."""
    if semicolon is None:
        return None
    for k in range(i, len(all_tokens) - 1):
        if all_tokens[k] is semicolon:
            after = all_tokens[k + 1]
            if after.kind == 'line_comment' and after.line == semicolon.end_line:
                return after.text.strip()
            return None
    return None


def _call(code: list[Token], i: int) -> Call:
    """The arguments of the call whose name is code[i], split at top-level commas."""
    arguments: list[list[Token]] = [[]]
    depth = 0
    for token in code[i + 2:]:
        if token.kind == 'operator' and token.text in '([{':
            depth += 1
        elif token.kind == 'operator' and token.text in ')]}':
            if depth == 0:
                break
            depth -= 1
        elif token.kind == 'operator' and token.text == ',' and depth == 0:
            arguments.append([])
            continue
        arguments[-1].append(token)
    positional, named = [], {}
    for argument in arguments:
        if len(argument) >= 2 and argument[0].kind == 'name' and argument[1].text == '=':
            named[argument[0].text] = argument[2:]
        elif argument:
            positional.append(argument)
    return Call(code[i].text, code[i].line, positional, named)


def _argument(call: Call, name: str, position: int) -> list[Token] | None:
    if name in call.named:
        return call.named[name]
    return call.positional[position] if position < len(call.positional) else None


def _string_value(value: list[Token]) -> str | None:
    return value[0].text if len(value) == 1 and value[0].kind == 'string' else None


def lint_source(source: str, path: str = '<string>') -> list[Finding]:
    """Every finding in one file's source, in line order."""
    try:
        assignments, calls, libraries = parse(source)
    except LintError as error:
        return [Finding(path, error.line, str(error))]
    findings = []
    top_level = {assignment.name: assignment for assignment in assignments}

    for library in libraries:
        statement = library.kind.removeprefix('library_')
        if not _library_allowed(library.text):
            findings.append(Finding(path, library.line, f'{statement} <{library.text}> is not on the '
                                    'lint\'s list of allowed libraries; keep the customizer in one file'))

    for assignment in assignments:
        for token in assignment.value:
            if token.kind == 'string' and FILE_NAME.fullmatch(token.text) and token.text not in UPLOAD_NAMES:
                findings.append(Finding(path, token.line, f'{assignment.name} defaults to the file name '
                                        f'"{token.text}"; an upload must be named {_upload_names()}'))
        default = _string_value(assignment.value)
        if assignment.group == HIDDEN_GROUP:
            continue
        is_color = default is not None and COLOR.fullmatch(default) is not None
        if is_color and assignment.tag != COLOR_TAG:
            findings.append(Finding(path, assignment.line, f'{assignment.name} defaults to the color '
                                    f'"{default}" but is not tagged // {COLOR_TAG}'))
        elif not is_color and assignment.tag == COLOR_TAG:
            findings.append(Finding(path, assignment.line, f'{assignment.name} is tagged // {COLOR_TAG} '
                                    'but its default is not a color string such as "#RRGGBB"'))

    for call in calls:
        if call.name in FILE_CALLS:
            findings += _check_file(path, call, top_level)
        elif call.name == 'text':
            findings += _check_font(path, call, top_level)
    return sorted(findings, key=lambda finding: finding.line)


def _library_allowed(library: str) -> bool:
    return any(library == allowed or (allowed.endswith('/') and library.startswith(allowed))
               for allowed in ALLOWED_LIBRARIES)


def _upload_names() -> str:
    names = sorted(UPLOAD_NAMES)
    return ', '.join(names[:-1]) + ' or ' + names[-1]


def _check_file(path: str, call: Call, top_level: dict[str, Assignment]) -> list[Finding]:
    value = _argument(call, 'file', FILE_CALLS[call.name])
    if not value:
        return [Finding(path, call.line, f'{call.name}() names no file')]
    name = _resolve(value, top_level)
    if name is None:
        return [Finding(path, call.line, f'{call.name}() reads a file name the lint cannot check; '
                        'pass a string or a top-level parameter')]
    if name not in UPLOAD_NAMES:
        return [Finding(path, call.line, f'{call.name}() reads "{name}"; an upload must be named '
                        f'{_upload_names()}')]
    return []


def _check_font(path: str, call: Call, top_level: dict[str, Assignment]) -> list[Finding]:
    if not ALLOWED_FONTS:
        return [Finding(path, call.line, 'text() is not allowed: the lint\'s font list is empty, so '
                        'draw glyphs as geometry instead')]
    value = _argument(call, 'font', TEXT_FONT_POSITION)
    if not value:
        return [Finding(path, call.line, 'text() has no font, so it uses OpenSCAD\'s default font; '
                        'name a font on the lint\'s font list')]
    font = _resolve(value, top_level)
    if font is None:
        return [Finding(path, call.line, 'text() takes its font from an expression the lint cannot check')]
    if font.split(':')[0].strip() not in ALLOWED_FONTS:
        return [Finding(path, call.line, f'text() uses the font "{font}", which is not on the lint\'s '
                        'font list')]
    return []


def _resolve(value: list[Token], top_level: dict[str, Assignment]) -> str | None:
    """A string argument's value, or the string default of the top-level variable it names."""
    text = _string_value(value)
    if text is not None:
        return text
    if len(value) == 1 and value[0].kind == 'name' and value[0].text in top_level:
        return _string_value(top_level[value[0].text].value)
    return None


def lint_file(path: Path, shown: str | None = None) -> list[Finding]:
    shown = shown or str(path)
    try:
        source = path.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as error:
        return [Finding(shown, 0, f'cannot read the file: {error}')]
    return lint_source(source, shown)


def default_files() -> list[Path]:
    return sorted({file for pattern in DEFAULT_GLOBS for file in CUSTOMIZER.glob(pattern)})


def _shown(path: Path) -> str:
    relative = os.path.relpath(path)
    return str(path) if relative.startswith('..') else relative


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('files', nargs='*', type=Path,
                        help='.scad files (default: customizer/*.scad and customizer/platform-check/*.scad)')
    args = parser.parse_args(None if argv is None else list(argv))
    files = args.files or default_files()
    if not files:
        print(f'No .scad files found in {CUSTOMIZER}', file=sys.stderr)
        return 1
    findings = [finding for file in files for finding in lint_file(file, _shown(file))]
    for finding in findings:
        print(finding)
    if findings:
        print(f'{len(findings)} finding(s) in {len(files)} file(s)', file=sys.stderr)
        return 1
    print(f'{len(files)} file(s) checked, no findings')
    return 0


if __name__ == '__main__':
    sys.exit(main())
