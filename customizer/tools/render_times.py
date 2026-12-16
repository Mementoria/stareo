"""Time full renders of the customizer, in both modes, and of the platform check's model.

    python customizer/tools/render_times.py [--runs N]

Renders hidden-message.scad with its defaults, the same file in upload mode with
customizer/samples/benchy-atlas.svg as the upload and five colors, and
spike.scad with Export Part set to All and
customizer/platform-check/benchy-with-marker.svg as the upload, N times each
(3 by default), to STL files in a temporary folder.
Every render uses the hard flags that the customizer tests use. Prints a
Markdown table of the median, fastest and slowest wall times, and of the
"Total rendering time" that OpenSCAD prints. That time covers building the
geometry only; the wall time also includes starting OpenSCAD (and its
container, when OPENSCAD is the Docker wrapper) and evaluating the script.
Appends the table to $GITHUB_STEP_SUMMARY when it is set.

OpenSCAD comes from the OPENSCAD environment variable, or else from the PATH.
It runs in the temporary folder, so the script works from any folder. The
times are informational: the script exits with status 0 unless a render
fails.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

CUSTOMIZER = Path(__file__).resolve().parents[1]
HARD_FLAGS = ('--backend=Manifold', '--hardwarnings',
              '--check-parameters=true', '--check-parameter-ranges=true')
TIMEOUT_S = 600
HOW_TO_SET = ('Install OpenSCAD, or set the OPENSCAD environment variable to an openscad '
              'executable. To use a Docker image, set OPENSCAD to customizer/tools/openscad-docker '
              'and OPENSCAD_IMAGE to an image pinned by digest.')
RENDERING_TIME = re.compile(r'^Total rendering time: (\d+):(\d+):(\d+(?:\.\d+)?)\s*$', re.MULTILINE)
PROBLEM = re.compile(r'^(?:ERROR|WARNING)\b', re.MULTILINE)
VERSION = re.compile(r'OpenSCAD version (\S+)')


@dataclass(frozen=True)
class Model:
    label: str
    scad: Path
    defines: tuple[str, ...] = ()


@dataclass
class Timing:
    model: Model
    wall_s: list[float] = field(default_factory=list)
    openscad_s: list[float] = field(default_factory=list)
    error: str | None = None


def models() -> list[Model]:
    sample = json.dumps(str(CUSTOMIZER / 'samples' / 'benchy-atlas.svg'), ensure_ascii=False)
    marker = json.dumps(str(CUSTOMIZER / 'platform-check' / 'benchy-with-marker.svg'), ensure_ascii=False)
    return [
        Model('hidden-message.scad, defaults', CUSTOMIZER / 'hidden-message.scad'),
        Model('hidden-message.scad, upload mode with benchy-atlas.svg and five colors',
              CUSTOMIZER / 'hidden-message.scad',
              ('-D', 'Hidden_Picture="Uploaded stereogram"', '-D', f'Stereogram_File={sample}',
               '-D', 'Color_Count=5')),
        Model('spike.scad (Export Part All) with benchy-with-marker.svg',
              CUSTOMIZER / 'platform-check' / 'spike.scad',
              ('-D', 'Export_Part="All"', '-D', f'Stereogram_File={marker}')),
    ]


def find_openscad() -> str:
    """The OpenSCAD to run: $OPENSCAD, else openscad on the PATH."""
    configured = os.environ.get('OPENSCAD', '')
    found = shutil.which(configured or 'openscad')
    if found is None:
        problem = (f'OPENSCAD is set to {configured!r}, which is not an executable file.' if configured
                   else 'OpenSCAD is not on the PATH and OPENSCAD is not set.')
        raise SystemExit(f'{problem} {HOW_TO_SET}')
    return os.path.abspath(found)


def openscad_version(executable: str, folder: Path) -> tuple[str, float]:
    """The version OpenSCAD reports, and the wall time it took to report it."""
    start = time.perf_counter()
    result = subprocess.run([executable, '--version'], capture_output=True, text=True,
                            timeout=TIMEOUT_S, check=False, cwd=folder)
    wall = time.perf_counter() - start
    found = VERSION.search(result.stdout + result.stderr)
    return (found.group(1) if found else 'unknown'), wall


def rendering_time(output: str) -> float | None:
    """The last "Total rendering time" OpenSCAD printed, in seconds."""
    times = RENDERING_TIME.findall(output)
    if not times:
        return None
    hours, minutes, seconds = times[-1]
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def render(executable: str, model: Model, out: Path) -> tuple[float, float | None]:
    """Wall time and OpenSCAD's reported rendering time; RuntimeError when the render fails."""
    command = [executable, *HARD_FLAGS, '--export-format=binstl', *model.defines, '-o', str(out),
               str(model.scad)]
    out.unlink(missing_ok=True)
    start = time.perf_counter()
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=TIMEOUT_S, check=False,
                                cwd=out.parent)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f'timed out after {TIMEOUT_S} s') from error
    wall = time.perf_counter() - start
    output = result.stdout + result.stderr
    if result.returncode != 0:
        problem = f'exit status {result.returncode}'
    elif PROBLEM.search(output):
        problem = 'OpenSCAD printed an error or a warning'
    elif not out.is_file() or out.stat().st_size == 0:
        problem = 'OpenSCAD wrote no STL'
    else:
        return wall, rendering_time(output)
    tail = '\n'.join(output.strip().splitlines()[-20:])
    raise RuntimeError(f'{problem}\n{tail}')


def time_models(executable: str, runs: int, folder: Path) -> list[Timing]:
    timings = []
    for index, model in enumerate(models()):
        timing = Timing(model)
        for run in range(runs):
            try:
                wall, reported = render(executable, model, folder / f'model-{index}.stl')
            except RuntimeError as error:
                timing.error = str(error)
                print(f'{model.label}: render {run + 1} failed: {error}', file=sys.stderr)
                break
            timing.wall_s.append(wall)
            if reported is not None:
                timing.openscad_s.append(reported)
            print(f'{model.label}: render {run + 1} of {runs}, {wall:.2f} s', file=sys.stderr)
        timings.append(timing)
    return timings


def _seconds(value: float) -> str:
    return f'{value:.2f} s'


def table(timings: Sequence[Timing], version: str, image: str | None, start_s: float) -> str:
    lines = [f'### Render times, OpenSCAD {version}', '']
    if image:
        lines += [f'Image: `{image}`', '']
    lines += ['| Model | Runs | Median wall time | Fastest | Slowest | OpenSCAD rendering time, median |',
              '|---|---:|---:|---:|---:|---:|']
    for timing in timings:
        runs = len(timing.wall_s)
        if timing.error is not None:
            lines.append(f'| {timing.model.label} | {runs} | failed | | | |')
            continue
        reported = _seconds(statistics.median(timing.openscad_s)) if timing.openscad_s else 'not reported'
        lines.append(f'| {timing.model.label} | {runs} | {_seconds(statistics.median(timing.wall_s))} | '
                     f'{_seconds(min(timing.wall_s))} | {_seconds(max(timing.wall_s))} | {reported} |')
    lines += ['', 'Wall times include starting OpenSCAD (and its container, when it runs from a Docker '
              f'image) and evaluating the script. Starting it for `openscad --version` took {_seconds(start_s)}. '
              'The rendering time is the "Total rendering time" that OpenSCAD prints, which covers '
              'building the geometry only.', '']
    return '\n'.join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--runs', type=int, default=3, help='renders of each model (default 3)')
    args = parser.parse_args(argv)
    if args.runs < 1:
        parser.error('--runs must be at least 1')
    executable = find_openscad()
    with tempfile.TemporaryDirectory(prefix='stareo-render-times-') as name:
        folder = Path(name).resolve()
        version, start_s = openscad_version(executable, folder)
        timings = time_models(executable, args.runs, folder)
    report = table(timings, version, os.environ.get('OPENSCAD_IMAGE') or None, start_s)
    print(report)
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a', encoding='utf-8') as file:
            file.write(report + '\n')
    return 1 if any(timing.error is not None for timing in timings) else 0


if __name__ == '__main__':
    sys.exit(main())
