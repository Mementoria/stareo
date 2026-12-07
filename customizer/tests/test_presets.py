"""The parameter sets in customizer/hidden-message.json, as OpenSCAD loads them."""
from __future__ import annotations

import json
import re
from typing import Any

import numpy as np
import pytest
from scad import (CUSTOMIZER, FIVE_COLOR_SHADED, PRESET_FILE, echo, mesh_metrics, parameter_export,
                  prefetch, presets, render)
from update_parameters import read_snapshot

PRESETS = presets()
NAMES = list(PRESETS)
# Parameter types from the snapshot, which test_parameters.py keeps in step
# with the customizer, so the comparison echoes can start early.
SNAPSHOT = read_snapshot()
REPOSITORY = CUSTOMIZER.parent
NUMBERS = ('zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten',
           'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen')


def typed(value: str, parameter: dict[str, Any]) -> Any:
    """A preset's string value as the type the parameter declares."""
    if parameter['type'] == 'number':
        number = float(value)
        return int(number) if number.is_integer() else number
    if parameter['type'] == 'boolean':
        return {'true': True, 'false': False}.get(value, value)
    return value


def preset_values(name: str, parameters: list[dict[str, Any]]) -> dict[str, Any]:
    """A preset's values, typed as `parameters` declare them."""
    declared = {parameter['name']: parameter for parameter in parameters}
    return {key: typed(value, declared.get(key, {'type': 'string'}))
            for key, value in PRESETS[name].items()}


def named_counts(name: str) -> dict[str, Any]:
    """What a preset's name promises: its colors, its tones, and whether it shades.

    "Nine tones: five colors with shading" promises 5 physical filaments, 9
    tones and shading; "Nine solid colors" promises 9 filaments and no shading.
    """
    words = name.lower()
    number = '|'.join(NUMBERS)
    promised: dict[str, Any] = {}
    if colors := re.search(rf'\b({number}) (?:solid )?colors\b', words):
        promised['physical_filaments'] = NUMBERS.index(colors[1])
    if tones := re.search(rf'\b({number}) tones\b', words):
        promised['tone_count'] = NUMBERS.index(tones[1])
    if 'solid' in words or 'with shading' in words:
        promised['shading_enabled'] = 'with shading' in words
    return promised


def documented_presets() -> dict[str, list[str]]:
    """Each Markdown file's preset names, from its `-P '...'` command-line examples."""
    found = {}
    for path in [REPOSITORY / 'README.md', *sorted(REPOSITORY.glob('customizer/**/*.md')),
                 *sorted(REPOSITORY.glob('docs/**/*.md'))]:
        names = re.findall(r"-P '([^']+)'", path.read_text(encoding='utf-8'))
        if names:
            found[path.relative_to(REPOSITORY).as_posix()] = names
    return found


def defaults(parameters: list[dict[str, Any]]) -> dict[str, Any]:
    return {parameter['name']: parameter['initial'] for parameter in parameters}


def test_presets_file_is_an_openscad_parameter_set_file():
    data = json.loads(PRESET_FILE.read_text(encoding='utf-8'))
    assert data['fileFormatVersion'] == '1'
    assert set(data) == {'fileFormatVersion', 'parameterSets'}
    assert data['parameterSets']
    for name, values in data['parameterSets'].items():
        # OpenSCAD's customizer writes every value of a set as a string.
        assert all(isinstance(value, str) for value in values.values()), name


@prefetch(parameter_export())
def test_every_preset_sets_every_real_parameter_to_a_valid_value(customizer):
    # Each set names every parameter, so switching sets never keeps a stale value.
    parameters = customizer.parameters()
    names = [parameter['name'] for parameter in parameters]
    for name, values in PRESETS.items():
        unknown = sorted(set(values) - set(names))
        assert not unknown, f'{name!r} sets parameters the customizer does not have: {unknown}'
        missing = [key for key in names if key not in values]
        assert not missing, f'{name!r} leaves out {missing}'
        for parameter in parameters:
            value = typed(values[parameter['name']], parameter)
            where = f'{name!r}: {parameter["name"]} = {value!r}'
            if parameter['type'] == 'boolean':
                assert value in (True, False), where
            if 'options' in parameter:
                assert value in [option['value'] for option in parameter['options']], where
            if 'min' in parameter:
                assert parameter['min'] <= value <= parameter['max'], where


@prefetch(parameter_export())
def test_presets_match_the_parameters_the_tests_use(customizer):
    parameters = customizer.parameters()
    assert preset_values('Hello world: two colors with shading', parameters) == defaults(parameters)
    assert (preset_values('Nine tones: five colors with shading', parameters)
            == {**defaults(parameters), **FIVE_COLOR_SHADED})


@pytest.mark.parametrize('name', NAMES)
@prefetch(*(render(preset=name) for name in NAMES))
def test_every_preset_renders_within_the_size_limit(customizer, name):
    metrics = mesh_metrics(customizer.stl(preset=name))
    assert metrics['bad_edges'] == 0
    assert metrics['volume_mm3'] > 0
    (x0, y0, z0), (x1, y1, _) = metrics['bounds_mm']
    assert min(x0, y0, z0) >= -1e-5
    assert x1 - x0 <= 240 and y1 - y0 <= 235


def test_documented_preset_names_exist():
    documented = documented_presets()
    assert 'customizer/README.md' in documented
    for path, names in documented.items():
        unknown = [name for name in names if name not in PRESETS]
        assert not unknown, f'{path} names presets that {PRESET_FILE.name} does not have: {unknown}'


@pytest.mark.parametrize('name', NAMES)
@prefetch(*(echo(preset=name) for name in NAMES))
def test_every_preset_has_what_its_name_says(customizer, name):
    promised = named_counts(name)
    assert promised, f'{name!r} names neither its colors nor its tones'
    data = customizer.data(preset=name)
    assert {key: data[key] for key in promised} == promised


@pytest.mark.parametrize('name', NAMES)
@prefetch(*(job for name in NAMES for job in (echo(preset=name), echo(preset_values(name, SNAPSHOT)))))
def test_openscad_applies_every_preset(customizer, name):
    # OpenSCAD silently falls back to the defaults for a set name it can't
    # find, so compare against the same values passed one by one.
    by_name = customizer.data(preset=name)
    by_value = customizer.data(preset_values(name, SNAPSHOT))
    for key, value in by_value.items():
        if isinstance(value, np.ndarray):
            np.testing.assert_array_equal(by_name[key], value, err_msg=key)
        else:
            assert by_name[key] == value, key
