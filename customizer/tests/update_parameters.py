"""Regenerate the snapshot of the customizer's published parameters.

With OpenSCAD set up as for the tests, from the repository root (the script
itself works from any folder):

    python customizer/tests/update_parameters.py

It exports the parameters of customizer/hidden-message.scad with
`openscad --export-format param` and writes their names, types, groups,
option values, ranges, steps, text length limits and vector lengths to
customizer/tests/data/parameters.json. Captions and default values are left
out, so rewording a caption or changing a default needs no new snapshot.

Published parameters are permanent: no MakerWorld documentation was found on
what happens to users' saved settings when parameters change. So the script
refuses to write a snapshot that takes away a value a parameter accepted, and
lists the problems instead: a parameter removed or renamed, a new type or
vector length, a lost option value, a narrower range, a slider step whose
grid no longer holds every value of the old one, a shorter text limit, or a
free parameter limited to options, a range or a text length. Adding
parameters, options or wider ranges is fine. test_parameters.py checks the
same rules on every test run.
"""
from __future__ import annotations

import json
import sys
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SNAPSHOT = HERE / 'data' / 'parameters.json'
REGENERATE = 'python customizer/tests/update_parameters.py'


def _number(value: float) -> float | int:
    return int(value) if float(value).is_integer() else value


def snapshot_of(parameters: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Each parameter's name, type, group, options, range, step, text limit and vector length."""
    snapshot = []
    for parameter in parameters:
        entry = {'name': parameter['name'], 'type': parameter['type'],
                 'group': parameter.get('group', '')}
        if isinstance(parameter.get('initial'), list):
            # A vector parameter: the export gives the type of its numbers.
            entry['length'] = len(parameter['initial'])
        if 'options' in parameter:
            entry['options'] = [_number(option['value']) if parameter['type'] == 'number'
                                else option['value'] for option in parameter['options']]
        for key in ('min', 'max', 'step'):
            if key in parameter:
                entry[key] = _number(parameter[key])
        if 'maxLength' in parameter:
            entry['maxLength'] = int(parameter['maxLength'])
        snapshot.append(entry)
    return snapshot


def _shape(parameter: Mapping[str, Any]) -> str:
    length = parameter.get('length')
    return 'a single value' if length is None else f'a vector of {length} values'


def _whole(value: float) -> bool:
    """Whether `value` is a whole number, allowing for rounding in decimal steps."""
    return abs(value - round(value)) <= 1e-6


def permanence_problems(published: Iterable[Mapping[str, Any]],
                        current: Iterable[Mapping[str, Any]]) -> list[str]:
    """Every way `current` takes away a value that a published parameter accepted."""
    now = {parameter['name']: parameter for parameter in current}
    problems = []
    for old in published:
        name = old['name']
        new = now.get(name)
        if new is None:
            problems.append(f'{name} was removed or renamed.')
            continue
        if new['type'] != old['type']:
            problems.append(f'{name} changed type from {old["type"]} to {new["type"]}.')
        if new.get('length') != old.get('length'):
            problems.append(f'{name} changed from {_shape(old)} to {_shape(new)}.')
        if 'options' in old:
            lost = [value for value in old['options'] if value not in new.get('options', [])]
            if lost:
                problems.append(f'{name} lost the option values {lost}.')
        elif 'options' in new:
            problems.append(f'{name} now takes only the option values {new["options"]}, '
                            'but took any value before.')
        if 'min' in old and not ('min' in new and new['min'] <= old['min']):
            problems.append(f'{name} no longer accepts its published minimum {old["min"]}.')
        if 'max' in old and not ('max' in new and new['max'] >= old['max']):
            problems.append(f'{name} no longer accepts its published maximum {old["max"]}.')
        if 'options' not in old:
            for key, word in (('min', 'minimum'), ('max', 'maximum')):
                if key in new and key not in old:
                    problems.append(f'{name} now has a {word} of {new[key]}, but had none before.')
        if 'step' in old and 'step' in new:
            # Every value on the old grid, old min + k * old step, must stay on the new one.
            step = new['step']
            if not _whole(old['step'] / step):
                problems.append(f'{name} changed its step from {old["step"]} to {step}, so some values '
                                'it accepted are no longer on its grid.')
            elif not _whole((old.get('min', 0) - new.get('min', 0)) / step):
                problems.append(f'{name} moved its minimum from {old.get("min")} to {new.get("min")}, '
                                f'off its grid of step {step}, so the values it accepted are no '
                                'longer on it.')
        if 'maxLength' in new and new['maxLength'] < old.get('maxLength', float('inf')):
            before = f'{old["maxLength"]} before' if 'maxLength' in old else 'no limit before'
            problems.append(f'{name} now accepts at most {new["maxLength"]} characters, '
                            f'but had {before}.')
    return problems


def read_snapshot(path: Path = SNAPSHOT) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding='utf-8'))['parameters']


def write_snapshot(parameters: list[dict[str, Any]], path: Path = SNAPSHOT) -> None:
    lines = ',\n'.join('    ' + json.dumps(parameter, ensure_ascii=False) for parameter in parameters)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'{{\n  "parameters": [\n{lines}\n  ]\n}}\n', encoding='utf-8')


def main() -> int:
    from scad import Customizer, find_openscad

    with tempfile.TemporaryDirectory() as folder:
        # Resolved, like pytest's temporary folders: the Docker wrapper mounts
        # the resolved path, which on macOS differs from the one TMPDIR gives.
        runner = Customizer(Path(folder).resolve(), locate=find_openscad)
        try:
            current = snapshot_of(runner.parameters())
        finally:
            runner.close()
    if SNAPSHOT.exists():
        problems = permanence_problems(read_snapshot(), current)
        if problems:
            print('Published parameters are permanent. Not writing the snapshot, because:',
                  *problems, sep='\n  ', file=sys.stderr)
            return 1
    write_snapshot(current)
    print(f'Wrote {len(current)} parameters to {SNAPSHOT}')
    return 0


if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
    sys.exit(main())
