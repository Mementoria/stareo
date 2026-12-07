"""Tests for customizer/tools/lint.py, the check for MakerWorld's limits. No OpenSCAD needed."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

LINT_PATH = Path(__file__).resolve().parents[1] / 'tools' / 'lint.py'
_spec = importlib.util.spec_from_file_location('customizer_lint', LINT_PATH)
lint = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = lint
_spec.loader.exec_module(lint)


def findings(source: str) -> list[tuple[int, str]]:
    return [(finding.line, finding.message) for finding in lint.lint_source(source, 'test.scad')]


def lines(source: str) -> list[int]:
    return [line for line, _ in findings(source)]


# include and use

@pytest.mark.parametrize('statement', ['include <shapes.scad>', 'use <shapes.scad>',
                                       'include<shapes.scad>', 'use\n  <lib/shapes.scad>'])
def test_include_and_use_fail_with_an_empty_allowlist(statement: str) -> None:
    result = findings(f'cube(1);\n{statement}\ncube(2);\n')
    assert len(result) == 1
    assert result[0][0] == 2
    assert "not on the lint's list of allowed libraries" in result[0][1]


def test_include_in_a_comment_or_string_is_ignored() -> None:
    assert findings('// include <shapes.scad>\n/* use <shapes.scad> */\nx = "include <shapes.scad>";\n') == []


def test_use_as_a_variable_name_is_not_a_library() -> None:
    assert findings('use = 3;\ncube(use);\n') == []


def test_an_allowed_library_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lint, 'ALLOWED_LIBRARIES', frozenset({'shapes/', 'single.scad'}))
    assert findings('include <shapes/round.scad>\nuse <single.scad>\n') == []
    assert lines('include <shapes.scad>\nuse <other/single.scad>\n') == [1, 2]


# Upload names

@pytest.mark.parametrize('call', ['import("default.svg")', 'import(file = "default.stl")',
                                  'surface("default.png")', 'surface(file="default.png", center=true)'])
def test_upload_names_pass(call: str) -> None:
    assert findings(f'{call};\n') == []


@pytest.mark.parametrize('call', ['import("benchy.svg")', 'import(file = "default.dxf")',
                                  'import("./default.svg")', 'import("Default.svg")',
                                  'surface("heights.dat")', 'surface(file = "default.svg.png")'])
def test_other_file_names_fail(call: str) -> None:
    result = findings(f'cube(1);\n{call};\n')
    assert [line for line, _ in result] == [2]
    assert 'an upload must be named default.png, default.stl or default.svg' in result[0][1]


def test_a_parameter_passed_to_import_is_checked() -> None:
    good = '/* [Upload] */\nPicture = "default.svg";\nmodule m() { import(file = Picture); }\nm();\n'
    assert findings(good) == []
    bad = good.replace('default.svg', 'picture.svg')
    assert lines(bad) == [2, 3]


@pytest.mark.parametrize('argument', ['str("default", ".svg")', 'name', 'Numbers'])
def test_an_unchecked_file_expression_fails(argument: str) -> None:
    source = f'Numbers = [1, 2];\nmodule m(name) import({argument});\n'
    result = findings(source)
    assert [line for line, _ in result] == [2]
    assert 'cannot check' in result[0][1]


def test_import_without_a_file_fails() -> None:
    assert 'names no file' in findings('import();\n')[0][1]


@pytest.mark.parametrize('default', ['"heights.dat"', '"photo.PNG"', '["default.svg", "b.stl"]'])
def test_a_default_that_looks_like_a_file_must_be_an_upload_name(default: str) -> None:
    result = findings(f'/* [Files] */\nPicture = {default};\n')
    assert len(result) == 1
    assert result[0][0] == 2
    assert 'defaults to the file name' in result[0][1]


def test_a_hidden_default_that_looks_like_a_file_fails_too() -> None:
    assert lines('/* [Hidden] */\nNAME = "art.svg";\n') == [2]


@pytest.mark.parametrize('default', ['"HELLO"', '"Version 2.svg"', '"v1.2"', '"1.5"', '".svg"'])
def test_strings_that_are_not_file_names_pass(default: str) -> None:
    assert findings(f'Message = {default};\n') == []


def test_file_names_in_comments_and_unrelated_calls_are_ignored() -> None:
    source = '// import("art.svg");\n/* surface("heights.dat"); */\necho(import_note = "art.svg");\n'
    assert findings(source) == []


# Color parameters

@pytest.mark.parametrize('default', ['"#3F8E43"', '"#fff"', '"#FFFFFF80"'])
def test_a_color_parameter_must_be_tagged(default: str) -> None:
    result = findings(f'/* [Colors] */\n// The base.\nBase = {default};\n')
    assert result == [(3, f'Base defaults to the color {default} but is not tagged // color')]


@pytest.mark.parametrize('tag', ['// color', '//color', '//   color  '])
def test_a_tagged_color_parameter_passes(tag: str) -> None:
    assert findings(f'Base = "#3F8E43"; {tag}\n') == []


def test_the_tag_must_follow_the_assignment_on_its_line() -> None:
    assert lines('// color\nBase = "#3F8E43";\n') == [2]
    assert lines('Base = "#3F8E43";\n// color\n') == [1]
    assert lines('Base = "#3F8E43"; /* color */\n') == [1]
    assert lines('Base = "#3F8E43"; // [color]\n') == [1]


def test_hidden_colors_and_color_lists_need_no_tag() -> None:
    source = ('/* [Style] */\nPalette = ["#3F8E43", "#FFFFFF"];\n'
              '/* [Hidden] */\nTRIM = "#FFFFFF";\nmodule m() color("#808080") cube(1);\nm();\n')
    assert findings(source) == []


def test_a_color_tag_on_something_else_fails() -> None:
    result = findings('Base = "green"; // color\nSize = 3; // color\n')
    assert [line for line, _ in result] == [1, 2]
    assert all('not a color string' in message for _, message in result)


def test_a_parameter_right_after_an_include_is_still_checked() -> None:
    assert lines('include <shapes.scad>\nBase = "#3F8E43";\n') == [1, 2]


def test_only_top_level_assignments_are_parameters() -> None:
    source = 'module m(c = "#FFFFFF") { inner = "#000000"; color(c) cube(1); }\nm();\n'
    assert findings(source) == []


# Fonts

@pytest.mark.parametrize('call', ['text("HI")', 'text("HI", 10, "Some Sans")', 'text(text = "HI", font = "X")'])
def test_text_fails_with_an_empty_font_list(call: str) -> None:
    result = findings(f'cube(1);\nlinear_extrude(1) {call};\n')
    assert [line for line, _ in result] == [2]
    assert "font list is empty" in result[0][1]


def test_text_in_comments_strings_and_names_is_ignored() -> None:
    source = ('// text("HI");\nNote = "text(\\"HI\\")";\nmodule label(text = "x") cube(1);\n'
              'function text_width(s) = len(s);\nlabel(text = "HI");\n')
    assert findings(source) == []


def test_a_text_module_definition_is_not_a_call() -> None:
    assert findings('module text(s) cube(1);\n') == []


def test_fonts_on_the_list_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lint, 'ALLOWED_FONTS', frozenset({'Some Sans'}))
    source = ('/* [Text] */\nFace = "Some Sans:style=Bold";\n'
              'text("A", font = "Some Sans");\ntext("B", 10, Face);\n')
    assert findings(source) == []
    result = findings('text("A");\ntext("B", font = "Other");\ntext("C", font = str("Some", " Sans"));\n')
    assert [line for line, _ in result] == [1, 2, 3]
    assert "default font" in result[0][1]
    assert 'Other' in result[1][1]
    assert 'cannot check' in result[2][1]


# Parsing

def test_unterminated_strings_and_comments_are_findings() -> None:
    assert findings('x = 1;\ny = "open;\n') == [(2, 'unterminated string')]
    assert findings('x = 1;\n/* open\n') == [(2, 'unterminated /* comment')]


def test_escaped_quotes_stay_inside_the_string() -> None:
    # The OpenSCAD source is: Note = "a \"text(1)\" and \\"; import("x.svg");
    source = 'Note = "a \\"text(1)\\" and \\\\"; import("x.svg");\n'
    assert [token.text for token in lint.tokens(source)][:3] == ['Note', '=', 'a "text(1)" and \\']
    assert len(findings(source)) == 1


def test_line_numbers_count_multiline_strings_and_comments() -> None:
    source = 'a = "one\ntwo";\n/* three\nfour */\nimport("x.svg");\n'
    assert lines(source) == [5]


def test_findings_print_as_file_line_message() -> None:
    finding = lint.Finding('customizer/x.scad', 7, 'text() is not allowed')
    assert str(finding) == 'customizer/x.scad:7: text() is not allowed'


# The command line and the real files

def test_the_real_files_pass() -> None:
    files = lint.default_files()
    assert {'hidden-message.scad', 'spike.scad'} <= {file.name for file in files}
    for file in files:
        assert lint.lint_file(file) == [], file


def test_main_exits_1_on_a_finding(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    good, bad = tmp_path / 'good.scad', tmp_path / 'bad.scad'
    good.write_text('cube(1);\n', encoding='utf-8')
    bad.write_text('cube(1);\ninclude <x.scad>\n', encoding='utf-8')
    assert lint.main([str(good)]) == 0
    assert lint.main([str(good), str(bad)]) == 1
    out = capsys.readouterr().out
    assert f"{bad}:2: include <x.scad> is not on the lint's list of allowed libraries" in out


def test_main_exits_1_on_a_missing_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert lint.main([str(tmp_path / 'missing.scad')]) == 1
    assert 'cannot read the file' in capsys.readouterr().out


def test_main_with_no_arguments_checks_the_customizer(capsys: pytest.CaptureFixture[str]) -> None:
    assert lint.main([]) == 0
    assert f'{len(lint.default_files())} file(s) checked, no findings' in capsys.readouterr().out
