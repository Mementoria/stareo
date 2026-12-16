"""Published parameters are permanent: never renamed or removed, and never narrowed.

No MakerWorld documentation was found on what happens to users' saved
settings when parameters change, so data/parameters.json records every
parameter, and these tests compare the customizer against it. They also
evaluate the customizer, without its geometry, at every published option value
and both ends of every published range, which a top-level assert could refuse
while the declaration still offers them.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

import pytest
from scad import OpenSCADError, echo, parameter_export, prefetch
from update_parameters import REGENERATE, SNAPSHOT, permanence_problems, read_snapshot, snapshot_of

SNAPSHOT_NAME = 'customizer/tests/data/parameters.json'
assert SNAPSHOT.as_posix().endswith(SNAPSHOT_NAME)

# The base of the option sets below: nine colors, so that every Export_Part
# names an enabled color, and a short message on a small panel, which leaves
# room for any symbol and renders quickly.
OPTION_BASE = {'Color_Count': 9, 'Field_Width': 120, 'Field_Height': 64,
               'Message': 'HI', 'Second_Line': ''}


def published_values(parameters: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Parameter sets that between them hold every option value and both ends of every range.

    One set has every range at its minimum and one at its maximum. Option set
    i gives each parameter with options its option i, or its first option once
    it has no more, on top of OPTION_BASE. Those sets stay in text mode, which
    uses every parameter, and one more set is in upload mode.
    """
    parameters = list(parameters)
    ranged = [parameter for parameter in parameters if 'min' in parameter]
    listed = [parameter for parameter in parameters if 'options' in parameter]
    sets = {'every minimum': {parameter['name']: parameter['min'] for parameter in ranged},
            'every maximum': {parameter['name']: parameter['max'] for parameter in ranged}}
    for i in range(max(len(parameter['options']) for parameter in listed)):
        sets[f'option {i + 1}'] = {**OPTION_BASE, **{
            parameter['name']: parameter['options'][i if i < len(parameter['options']) else 0]
            for parameter in listed}, 'Hidden_Picture': 'Text and symbols'}
    sets['upload mode'] = {**OPTION_BASE, 'Hidden_Picture': 'Uploaded stereogram'}
    return sets


PUBLISHED_VALUES = published_values(read_snapshot())


@prefetch(parameter_export())
def test_published_parameters_are_permanent(customizer):
    problems = permanence_problems(read_snapshot(), snapshot_of(customizer.parameters()))
    assert not problems, ('Published parameters are permanent: never rename or remove one, change '
                          'its type, or take away a value it accepted (see docs/design.md).\n'
                          + '\n'.join(problems))


@prefetch(parameter_export())
def test_every_parameter_is_in_the_snapshot(customizer):
    known = {parameter['name'] for parameter in read_snapshot()}
    new = [parameter['name'] for parameter in customizer.parameters() if parameter['name'] not in known]
    assert not new, (f'{", ".join(new)} not in {SNAPSHOT_NAME}. Once published, a parameter is '
                     f'permanent, so add it to the snapshot: run `{REGENERATE}` and commit the result.')


@pytest.mark.parametrize('name', list(PUBLISHED_VALUES))
@prefetch(*map(echo, PUBLISHED_VALUES.values()))
def test_every_published_value_is_still_accepted(customizer, name):
    try:
        customizer.data(PUBLISHED_VALUES[name])
    except OpenSCADError as error:
        pytest.fail(f'Published parameters are permanent, but the customizer refuses a published '
                    f'option value or range end ({name}: {PUBLISHED_VALUES[name]}).\n{error}',
                    pytrace=False)


def test_published_values_cover_every_option_and_range_end():
    parameters = read_snapshot()
    covered = {(key, value) for values in PUBLISHED_VALUES.values() for key, value in values.items()}
    for parameter in parameters:
        for value in parameter.get('options', []) + [parameter[key] for key in ('min', 'max')
                                                         if key in parameter]:
            assert (parameter['name'], value) in covered, (parameter['name'], value)


@prefetch(parameter_export())
def test_snapshot_is_up_to_date(customizer):
    assert snapshot_of(customizer.parameters()) == read_snapshot(), (
        f'The parameters changed in a way the rules allow, such as a new option, a wider range or '
        f'a new group. Record it: run `{REGENERATE}` and commit {SNAPSHOT_NAME}.')


def test_permanence_rules():
    published = [{'name': 'Size', 'type': 'number', 'group': 'A', 'min': 2, 'max': 9, 'step': 1},
                 {'name': 'Mode', 'type': 'string', 'group': 'A', 'options': ['On', 'Off']},
                 {'name': 'Text', 'type': 'string', 'group': 'A'}]
    allowed = [{'name': 'Text', 'type': 'string', 'group': 'B'},
               {'name': 'Mode', 'type': 'string', 'group': 'A', 'options': ['On', 'Off', 'Auto']},
               {'name': 'Size', 'type': 'number', 'group': 'A', 'min': 1, 'max': 10, 'step': .5},
               {'name': 'New', 'type': 'boolean', 'group': 'A'}]
    assert permanence_problems(published, allowed) == []
    broken = [{'name': 'Size', 'type': 'number', 'group': 'A', 'min': 3, 'max': 8},
              {'name': 'Mode', 'type': 'number', 'group': 'A', 'options': ['On']}]
    assert permanence_problems(published, broken) == [
        'Size no longer accepts its published minimum 2.',
        'Size no longer accepts its published maximum 9.',
        'Mode changed type from string to number.',
        "Mode lost the option values ['Off'].",
        'Text was removed or renamed.',
    ]


def test_permanence_rules_limiting_a_free_parameter_or_its_grid():
    published = [{'name': 'Text', 'type': 'string', 'group': 'A'},
                 {'name': 'Count', 'type': 'number', 'group': 'A'},
                 {'name': 'Pixel', 'type': 'number', 'group': 'A', 'min': .8, 'max': 1.6, 'step': .04},
                 {'name': 'Seed', 'type': 'number', 'group': 'A', 'min': 1, 'max': 999999, 'step': 1},
                 {'name': 'Depth', 'type': 'number', 'group': 'A', 'min': .3, 'max': 1, 'step': .1},
                 {'name': 'Label', 'type': 'string', 'group': 'A', 'maxLength': 12},
                 {'name': 'Offset', 'type': 'number', 'group': 'A', 'length': 2}]
    finer = [{'name': 'Text', 'type': 'string', 'group': 'A'},
             {'name': 'Count', 'type': 'number', 'group': 'A'},
             {'name': 'Pixel', 'type': 'number', 'group': 'A', 'min': .4, 'max': 2, 'step': .02},
             {'name': 'Seed', 'type': 'number', 'group': 'A', 'min': 0, 'max': 10 ** 6, 'step': 1},
             {'name': 'Depth', 'type': 'number', 'group': 'A', 'min': .1, 'max': 1.5, 'step': .05},
             {'name': 'Label', 'type': 'string', 'group': 'A', 'maxLength': 20},
             {'name': 'Offset', 'type': 'number', 'group': 'A', 'length': 2}]
    assert permanence_problems(published, finer) == []
    limited = [{'name': 'Text', 'type': 'string', 'group': 'A', 'options': ['HELLO'], 'maxLength': 5},
               {'name': 'Count', 'type': 'number', 'group': 'A', 'min': 1, 'max': 2, 'step': 1},
               {'name': 'Pixel', 'type': 'number', 'group': 'A', 'min': .8, 'max': 1.6, 'step': .4},
               {'name': 'Seed', 'type': 'number', 'group': 'A', 'min': 1, 'max': 999999, 'step': 10},
               {'name': 'Depth', 'type': 'number', 'group': 'A', 'min': .25, 'max': 1, 'step': .1},
               {'name': 'Label', 'type': 'string', 'group': 'A', 'maxLength': 8},
               {'name': 'Offset', 'type': 'number', 'group': 'A', 'length': 3}]
    assert permanence_problems(published, limited) == [
        "Text now takes only the option values ['HELLO'], but took any value before.",
        'Text now accepts at most 5 characters, but had no limit before.',
        'Count now has a minimum of 1, but had none before.',
        'Count now has a maximum of 2, but had none before.',
        'Pixel changed its step from 0.04 to 0.4, so some values it accepted are no longer on its grid.',
        'Seed changed its step from 1 to 10, so some values it accepted are no longer on its grid.',
        'Depth moved its minimum from 0.3 to 0.25, off its grid of step 0.1, so the values it accepted '
        'are no longer on it.',
        'Label now accepts at most 8 characters, but had 12 before.',
        'Offset changed from a vector of 2 values to a vector of 3 values.',
    ]
    scalar = [{'name': 'Offset', 'type': 'number', 'group': 'A'}]
    assert permanence_problems(published[6:], scalar) == [
        'Offset changed from a vector of 2 values to a single value.']
