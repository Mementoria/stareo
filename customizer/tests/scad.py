"""Run the customizer in OpenSCAD and read back what it writes.

The tests check the customizer's own echo data and meshes. Its echo data
includes the stereo pairs it links, which the tests compare with the Python
reference's solver. Every render and echo export uses the hard flags in
HARD_FLAGS, the same ones CI uses. OpenSCAD runs in a temporary folder, never
in the caller's.

OpenSCAD is found through the OPENSCAD environment variable, or as `openscad`
on the PATH. It is looked up only when a test first needs it, so tests that
don't need it still run without it.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
from PIL import ImageColor
from scipy.ndimage import binary_fill_holes, find_objects, label

from stareo.solver import visible_pairs
from stareo.stl import read_stl

CUSTOMIZER = Path(__file__).resolve().parents[1]
SCAD = CUSTOMIZER / 'hidden-message.scad'
PRESET_FILE = CUSTOMIZER / 'hidden-message.json'

HARD_FLAGS = ('--backend=Manifold', '--hardwarnings',
              '--check-parameters=true', '--check-parameter-ranges=true')
TIMEOUT_S = 600
# What OpenSCAD logs for an upload that isn't there. customizer/ has no
# default.svg, so upload mode logs it until a test passes a file in.
MISSING_UPLOAD = re.compile(r"^(?:ERROR|WARNING): Can't open file '(?:[^\n]*/)?default\.svg'.*\n?", re.MULTILINE)
HOW_TO_SET = ('Install OpenSCAD, or set the OPENSCAD environment variable to an openscad '
              'executable. To use a Docker image, set OPENSCAD to customizer/tools/openscad-docker '
              'and OPENSCAD_IMAGE to an image pinned by digest.')
# Every OpenSCAD launch gets this copy. pytest changes PYTEST_CURRENT_TEST in
# os.environ during every test, while other threads launch jobs. On Linux a
# launch reads the environment while those threads still run, so with the live
# one it can fail with "OSError: [Errno 14] Bad address".
ENVIRONMENT = dict(os.environ)

# The fields of the customizer's META echo, in order.
META_FIELDS = ('columns', 'rows', 'pixel_mm', 'width_mm', 'height_mm', 'margin_mm',
               'footer_mm', 'foundation_mm', 'max_height_mm', 'repeat_mm', 'layered',
               'overlay_steps', 'palette', 'tone_count', 'depth', 'glyph_cell_mm',
               'stroke_width_percent', 'solid_colors', 'physical_filaments', 'shading_enabled',
               'shade_index', 'recipes', 'tone_colors', 'overlay_start_mm', 'trim_material',
               'material_names', 'trim_color')

# The "Nine tones: five colors with shading" preset, as changes from the defaults.
FIVE_COLOR_SHADED = {'Color_Count': 5, 'Use_Shading': True, 'Palette': 'Custom',
                     'Color_1': '#3F8E43', 'Color_2': '#C12E1F', 'Color_3': '#FF9016',
                     'Color_4': '#F4EE2A', 'Shading_Color': '#F6F6F0'}
# Preview colors for its nine tones, in recipe order. They only feed the
# preview and the color-distance audit, never the geometry.
NINE_TONE_PALETTE = ('#3F8E43', '#F6F6F0', '#84B584', '#C12E1F', '#D57A6E',
                     '#FF9016', '#FBB668', '#F4EE2A', '#F4F175')
# Nine tones with stronger depth and the stepped R leg, then the gentler depth,
# then the smooth R leg: the steps that led to the current defaults.
NINE_TONE_PARAMS = {**FIVE_COLOR_SHADED, 'Message': 'HELLO', 'Second_Line': 'WORLD',
                    'Stroke_Width': 160, 'Depth_Polarity': 'Raised', 'Depth_Strength': .7,
                    'R_Leg_Style': 'Pixel steps', '_preview_tone_colors': NINE_TONE_PALETTE}
GENTLE_PARAMS = {**NINE_TONE_PARAMS, 'Match_Filter': 'Off', 'Depth_Strength': .3}
SMOOTH_R_PARAMS = {**GENTLE_PARAMS, 'R_Leg_Style': 'Smooth'}
# The smallest panel at the coarsest pixel: quick to render.
SMALL = {'Field_Width': 120, 'Field_Height': 64, 'Pixel_Size': 1.6,
         'Message': 'HI', 'Second_Line': ''}


class OpenSCADError(RuntimeError):
    """OpenSCAD failed, or printed an error or a warning."""


class OpenSCADNotFound(RuntimeError):
    """No OpenSCAD executable is configured or on the PATH."""


def find_openscad(environ: Mapping[str, str] | None = None) -> str:
    """The absolute path of the OpenSCAD to run: $OPENSCAD, else openscad on the PATH."""
    environ = os.environ if environ is None else environ
    configured = environ.get('OPENSCAD', '')
    if configured:
        found = shutil.which(configured, path=environ.get('PATH'))
        if found is None:
            raise OpenSCADNotFound(f'OPENSCAD is set to {configured!r}, which is not an '
                                   f'executable file. {HOW_TO_SET}')
        return os.path.abspath(found)
    found = shutil.which('openscad', path=environ.get('PATH'))
    if found is None:
        raise OpenSCADNotFound(f'OpenSCAD is not on the PATH and OPENSCAD is not set. {HOW_TO_SET}')
    return os.path.abspath(found)


@cache
def manifold_flag(executable: str) -> str:
    """The flag that selects the Manifold backend, once the build is known to accept it.

    Builds with a --backend option select Manifold with it. Older builds only
    had Manifold as an experimental feature, which the hard flags don't use,
    so they are refused with a clear message instead of a parser error. An
    executable that can't run at all is reported with its own output.
    """
    # In a folder of its own: the Docker wrapper mounts the current folder
    # read-write, so it refuses the temporary folder itself.
    with tempfile.TemporaryDirectory() as folder:
        result = subprocess.run([executable, '--help'], capture_output=True, text=True, timeout=120,
                                check=False, cwd=folder, env=ENVIRONMENT)
    output = (result.stdout + result.stderr).strip()
    if result.returncode:
        raise OpenSCADError(f'{executable} --help failed with exit status {result.returncode}. '
                            f'{HOW_TO_SET}\n{output}')
    if '--backend' in output:
        return '--backend=Manifold'
    raise OpenSCADError(f'{executable} has no --backend option, so it cannot run the tests '
                        f'with {" ".join(HARD_FLAGS)}. Use a newer development build, such '
                        'as the images CI pins.')


def define(params: Mapping[str, Any] | None) -> list[str]:
    """-D arguments that set each parameter to a value written as OpenSCAD syntax."""
    args = []
    for key, value in (params or {}).items():
        args += ['-D', f'{key}={json.dumps(value, ensure_ascii=False)}']
    return args


def run_openscad(executable: str, output: Path, params: Mapping[str, Any] | None = None, *,
                 preset: str | None = None, options: Iterable[str] = (),
                 missing_upload: bool = False) -> str:
    """Export `output` with the hard flags and return OpenSCAD's log.

    Raises OpenSCADError on a non-zero exit, on any ERROR or WARNING line, or
    when the output is missing: some builds exit successfully after a failed
    assertion during an echo export. Also raises it for a preset name that
    isn't in the presets file, which OpenSCAD would quietly ignore.

    With `missing_upload`, the upload must be missing: the line that says so is
    expected, and any other error or warning still fails.
    """
    if preset is not None and preset not in presets():
        raise OpenSCADError(f'{PRESET_FILE.name} has no preset named {preset!r}. '
                            f'OpenSCAD would build the defaults instead.')
    manifold_flag(executable)
    command = [executable, *HARD_FLAGS, *options, '-o', str(output)]
    if preset is not None:
        command += ['-p', str(PRESET_FILE), '-P', preset]
    command += define(params)
    command.append(str(SCAD))
    try:
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8',
                                errors='replace', timeout=TIMEOUT_S, check=False, cwd=output.parent,
                                env=ENVIRONMENT)
    except subprocess.TimeoutExpired as error:
        raise OpenSCADError(f'OpenSCAD took more than {TIMEOUT_S} s: {command[1:]}') from error
    log = result.stdout + result.stderr
    if output.suffix == '.echo' and output.exists():
        log += output.read_text(encoding='utf-8', errors='replace')
    problems = log
    if missing_upload:
        problems, missing = MISSING_UPLOAD.subn('', log)
        if not missing:
            raise OpenSCADError(f'{log}\nOpenSCAD did not report a missing upload.')
    if result.returncode or 'ERROR:' in problems or 'WARNING:' in problems or not output.exists():
        raise OpenSCADError(f'{log}\nOpenSCAD exited with {result.returncode}: '
                            f'{" ".join(command[1:])}')
    return log


def parse_echo(log: str) -> dict[str, Any]:
    """The META fields and the ROW, DEPTH and PAIRS data from an `_emit_data` echo.

    'pairs' holds one (y, left, right) row for each pair the customizer links,
    in row order.
    """
    rows, depths, pairs, data = [], [], [], {}
    for line in log.splitlines():
        if line.startswith('ECHO: META = '):
            data.update(zip(META_FIELDS, json.loads(line.split(' = ', 1)[1]), strict=True))
        elif line.startswith('ECHO: ROW = '):
            rows.append(json.loads(line.split(' = ', 1)[1])[1])
        elif line.startswith('ECHO: DEPTH = '):
            depths.append(json.loads(line.split(' = ', 1)[1])[1])
        elif line.startswith('ECHO: PAIRS = '):
            y, linked = json.loads(line.split(' = ', 1)[1])
            pairs += [(y, left, right) for left, right in linked]
    if not data or len(rows) != data['rows'] or len(depths) != data['rows']:
        raise OpenSCADError('The customizer did not echo the expected data.\n' + log)
    pattern = np.asarray(rows, dtype=np.uint8)
    mask = np.asarray(depths, dtype=float)
    linked = np.asarray(pairs, dtype=np.int64).reshape(-1, 3)
    pattern.flags.writeable = mask.flags.writeable = linked.flags.writeable = False
    return {**data, 'pattern': pattern, 'mask': mask, 'pairs': linked}


def job_key(kind: str, params: Mapping[str, Any] | None = None, **extra: Any) -> str:
    """A stable key for one OpenSCAD job."""
    return json.dumps([kind, sorted((params or {}).items()), sorted(extra.items())],
                      ensure_ascii=False, default=list)


class Customizer:
    """Runs the customizer in OpenSCAD once per distinct job, several jobs at a time.

    Each method returns a cached result. Jobs listed with `start` run in a
    thread pool ahead of the tests that need them.
    """

    def __init__(self, workdir: Path, workers: int | None = None,
                 locate: Callable[[], str] = find_openscad) -> None:
        self._workdir = workdir
        self._workers = workers or os.cpu_count() or 1
        self._locate = locate
        self._executable: str | None = None
        self._pool: ThreadPoolExecutor | None = None
        self._futures: dict[str, Future] = {}
        self._lock = threading.Lock()
        self._count = 0
        self.started = {'ahead': 0, 'on_demand': 0}

    @property
    def executable(self) -> str:
        if self._executable is None:
            executable = self._locate()
            manifold_flag(executable)
            self._executable = executable
        return self._executable

    def close(self) -> None:
        if self._pool is not None:
            self._pool.shutdown(wait=True, cancel_futures=True)

    def _output(self, suffix: str) -> Path:
        with self._lock:
            self._count += 1
            return self._workdir / f'{self._count:04d}{suffix}'

    def _submit(self, key: str, work: Callable[[str], Any], background: bool) -> Future:
        """The future for a job, starting it if it is new.

        A background job queues in the pool. Any other new job runs at once in
        the calling thread, so it never waits behind the queue.
        """
        executable = self.executable
        with self._lock:
            future = self._futures.get(key)
            run_now = future is None and not background
            if future is None and background:
                if self._pool is None:
                    self._pool = ThreadPoolExecutor(self._workers, thread_name_prefix='openscad')
                future = self._futures[key] = self._pool.submit(work, executable)
                self.started['ahead'] += 1
            elif run_now:
                future = self._futures[key] = Future()
                future.set_running_or_notify_cancel()
                self.started['on_demand'] += 1
        if run_now:
            try:
                future.set_result(work(executable))
            except Exception as error:
                future.set_exception(error)
        return future

    # Jobs. Each returns the future of its work, started once.

    def _echo_job(self, params: Mapping[str, Any] | None, preset: str | None, run: int,
                  background: bool = False) -> Future:
        params = dict(params or {})

        def work(executable: str) -> dict[str, Any]:
            output = self._output('.echo')
            log = run_openscad(executable, output, {**params, '_emit_data': True, '_data_only': True},
                               preset=preset)
            return parse_echo(log)
        return self._submit(job_key('echo', params, preset=preset, run=run), work, background)

    def _export_job(self, suffix: str, params: Mapping[str, Any] | None, preset: str | None,
                    options: tuple[str, ...], background: bool = False,
                    missing_upload: bool = False) -> Future:
        params = dict(params or {})

        def work(executable: str) -> Path:
            output = self._output(suffix)
            run_openscad(executable, output, params, preset=preset, options=options,
                         missing_upload=missing_upload)
            return output
        key = job_key(suffix, params, preset=preset, options=options, missing_upload=missing_upload)
        return self._submit(key, work, background)

    def _stl_job(self, params: Mapping[str, Any] | None, preset: str | None,
                 background: bool = False, missing_upload: bool = False) -> Future:
        return self._export_job('.stl', params, preset, ('--export-format', 'binstl'), background,
                                missing_upload)

    def _3mf_job(self, params: Mapping[str, Any] | None, preset: str | None,
                 options: tuple[str, ...], background: bool = False) -> Future:
        return self._export_job('.3mf', params, preset, options, background)

    def _parameters_job(self, background: bool = False) -> Future:
        return self._export_job('.json', None, None, ('--export-format', 'param'), background)

    # Results.

    def data(self, params: Mapping[str, Any] | None = None, *, preset: str | None = None,
             run: int = 0) -> dict[str, Any]:
        """The echo data for these parameters, or a named preset with them on top.

        A different `run` repeats the export instead of reusing a cached one.
        """
        return self._echo_job(params, preset, run).result()

    def stl(self, params: Mapping[str, Any] | None = None, *, preset: str | None = None,
            missing_upload: bool = False) -> Path:
        """A binary STL of the model, from parameters or a named preset.

        With `missing_upload`, the parameters must leave upload mode without a file.
        """
        return self._stl_job(params, preset, missing_upload=missing_upload).result()

    def threemf(self, params: Mapping[str, Any] | None = None, *, preset: str | None = None,
                options: tuple[str, ...] = ()) -> Path:
        """The color 3MF that OpenSCAD itself exports, with these -O export options."""
        return self._3mf_job(params, preset, tuple(options)).result()

    def parameters(self) -> list[dict[str, Any]]:
        """The customizer's parameters, as `--export-format param` lists them."""
        return json.loads(self._parameters_job().result().read_text(encoding='utf-8'))['parameters']

    def start(self, jobs: Iterable[tuple[str, dict[str, Any]]]) -> None:
        """Start jobs in the background, as declared with `prefetch`."""
        for kind, spec in jobs:
            if kind == 'data':
                self._echo_job(spec.get('params'), spec.get('preset'), spec.get('run', 0), True)
            elif kind == 'stl':
                self._stl_job(spec.get('params'), spec.get('preset'), True,
                              spec.get('missing_upload', False))
            elif kind == '3mf':
                self._3mf_job(spec.get('params'), spec.get('preset'), tuple(spec.get('options', ())), True)
            elif kind == 'parameters':
                self._parameters_job(True)
            else:
                raise ValueError(f'Unknown job kind {kind!r}')


def prefetch(*jobs: tuple[str, dict[str, Any]]) -> Callable:
    """Declare the OpenSCAD jobs a test will need, so the session starts them early."""
    def mark(test: Callable) -> Callable:
        test.openscad_jobs = getattr(test, 'openscad_jobs', ()) + jobs
        return test
    return mark


def echo(params: Mapping[str, Any] | None = None, preset: str | None = None,
         run: int = 0) -> tuple[str, dict[str, Any]]:
    return 'data', {'params': dict(params or {}), 'preset': preset, 'run': run}


def render(params: Mapping[str, Any] | None = None, preset: str | None = None,
           missing_upload: bool = False) -> tuple[str, dict[str, Any]]:
    return 'stl', {'params': dict(params or {}), 'preset': preset, 'missing_upload': missing_upload}


def parameter_export() -> tuple[str, dict[str, Any]]:
    return 'parameters', {}


def color_3mf(params: Mapping[str, Any] | None = None, preset: str | None = None,
              options: tuple[str, ...] = ()) -> tuple[str, dict[str, Any]]:
    return '3mf', {'params': dict(params or {}), 'preset': preset, 'options': options}


# Stereo pairs.

def separation(z: float, eye: int) -> int:
    """The customizer's rounded pair separation, in cells, for depth z."""
    return int(np.floor((1 - z / 3) * eye / (2 - z / 3) + .5))


def eye_cells(data: Mapping[str, Any]) -> int:
    """The customizer's eye separation in cells: twice the background repeat."""
    return 2 * round(data['repeat_mm'] / data['pixel_mm'])


def row_pairs(data: Mapping[str, Any], y: int) -> np.ndarray:
    """(left, right) cells of every pair both eyes see in row y, as the Python reference pairs them.

    stareo.solver.visible_pairs runs the same whole-cell construction as the
    customizer. The customizer's cell is one grid step, its eye separation is
    eye_cells(data), and its rays climb to max(0, depth): the nearest depth
    the panel can hold.
    """
    row = np.asarray(data['mask'][y], dtype=float)
    return visible_pairs(row, y, eye_cells(data), max(0., data['depth']))[:, 1:]


def linked_pairs(data: Mapping[str, Any], y: int) -> np.ndarray:
    """(left, right) cells of every pair the customizer itself links in row y, from its echo."""
    pairs = data['pairs']
    start, stop = np.searchsorted(pairs[:, 0], [y, y + 1])
    return pairs[start:stop, 1:]


def matched_pairs(data: Mapping[str, Any]) -> int:
    """Assert the customizer links exactly the solver's pairs, and both cells of each share a tone.

    Returns how many pairs there are.
    """
    count = 0
    for y in range(len(data['mask'])):
        pairs, linked = row_pairs(data, y), linked_pairs(data, y)
        if not np.array_equal(pairs, linked):
            solver, customizer = set(map(tuple, pairs.tolist())), set(map(tuple, linked.tolist()))
            raise AssertionError(f'Row {y}: the customizer links {len(linked)} pairs and the solver '
                                 f'{len(pairs)}. Only the customizer: {sorted(customizer - solver)[:5]}; '
                                 f'only the solver: {sorted(solver - customizer)[:5]}')
        tones = data['pattern'][y]
        bad = pairs[tones[pairs[:, 0]] != tones[pairs[:, 1]]]
        assert not len(bad), f'Row {y}: pairs {bad[:5].tolist()} have different tones'
        count += len(pairs)
    return count


def binocular_visibility(data: Mapping[str, Any]) -> np.ndarray:
    """Cells whose pair both eyes can see. A line-of-sight check, not a fusion prediction."""
    visible = np.zeros(data['mask'].shape, dtype=bool)
    eye, limit = eye_cells(data), max(0., data['depth'])
    for y, row in enumerate(data['mask']):
        visible[y, visible_pairs(np.asarray(row, dtype=float), y, eye, limit)[:, 0]] = True
    return visible


def rgb(color: str | Iterable[float]) -> tuple[int, int, int]:
    """An (r, g, b) tuple from '#RRGGBB' or from 0-1 floats."""
    if isinstance(color, str):
        return ImageColor.getrgb(color)[:3]
    return tuple(round(255 * v) for v in color)


def color_distances(palette: Iterable[str]) -> np.ndarray:
    """CIE Lab distances with a D65 white: preview colors, not measured filaments."""
    srgb = np.asarray([rgb(c) for c in palette]) / 255
    linear = np.where(srgb <= .04045, srgb / 12.92, ((srgb + .055) / 1.055) ** 2.4)
    xyz = linear @ np.array([[.4124564, .3575761, .1804375],
                             [.2126729, .7151522, .072175],
                             [.0193339, .119192, .9503041]]).T / [.95047, 1, 1.08883]
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    lab = np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], axis=1)
    return np.linalg.norm(lab[:, None] - lab[None, :], axis=-1)


def hole_audit(data: Mapping[str, Any], palette: Iterable[str] = NINE_TONE_PALETTE) -> list[dict[str, Any]]:
    """For each enclosed opening in the letters, its point matches and its visibility.

    Point-match counts alone can't rank how well people fuse the image.
    """
    ink = data['mask'] != 0
    holes, _ = label(binary_fill_holes(ink) & ~ink)
    eye = eye_cells(data)
    near = separation(data['depth'], eye)
    distances = color_distances(palette)
    visible = binocular_visibility(data)
    report = []
    for index, bounds in enumerate(find_objects(holes), 1):
        differences = []
        for y, x in np.argwhere(holes == index):
            left = x - (near + (near % 2) * (y % 2)) // 2
            right = left + near
            if left >= 0 and right < ink.shape[1]:
                differences.append(distances[data['pattern'][y, left], data['pattern'][y, right]])
        differences = np.asarray(differences)
        report.append({
            'hole': index,
            'bounds_yx': [[s.start, s.stop] for s in bounds],
            'sampled_positions': len(differences),
            'binocularly_visible_background_positions': int(np.sum(visible & (holes == index))),
            'false_raised_exact_matches': int(np.sum(differences < 1e-6)),
            'false_raised_similar_matches_delta_e_below_45': int(np.sum(differences < 45)),
            'mean_similarity_penalty': float(np.mean(np.maximum(0, 1 - differences / 45) ** 2)),
        })
    return report


# Meshes.

def mesh_metrics(path: Path) -> dict[str, Any]:
    """Triangle count, edges not shared by exactly one opposite edge, volume and bounds."""
    vertices, faces = read_stl(path)
    n = len(vertices)
    edges = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    keys, counts = np.unique(edges[:, 0] * n + edges[:, 1], return_counts=True)
    reverse = (keys % n) * n + keys // n
    at = np.minimum(np.searchsorted(keys, reverse), len(keys) - 1)
    reverse_counts = np.where(keys[at] == reverse, counts[at], 0)
    bad = int(np.sum((counts != 1) | (reverse_counts != 1)))
    volume = np.einsum('ij,ij->i', vertices[faces[:, 0]],
                       np.cross(vertices[faces[:, 1]], vertices[faces[:, 2]])).sum() / 6
    return {'triangles': len(faces), 'bad_edges': bad, 'volume_mm3': float(volume),
            'bounds_mm': [vertices.min(axis=0).tolist(), vertices.max(axis=0).tolist()]}


def occupied_mesh_layers(path: Path, *, swatch: tuple[float, float, float, float] | None = None,
                         layer_height: float = .24) -> set[int]:
    """Layers, counted from 1, that faces of the mesh cross, optionally within one swatch."""
    vertices, faces = read_stl(path)
    triangles = vertices[faces]
    if swatch is not None:
        x0, y0, x1, y1 = swatch
        inside = ((triangles[:, :, 0].min(axis=1) >= x0 - 1e-4) &
                  (triangles[:, :, 0].max(axis=1) <= x1 + 1e-4) &
                  (triangles[:, :, 1].min(axis=1) >= y0 - 1e-4) &
                  (triangles[:, :, 1].max(axis=1) <= y1 + 1e-4))
        triangles = triangles[inside]
    if not len(triangles):
        return set()
    low, high = triangles[:, :, 2].min(axis=1), triangles[:, :, 2].max(axis=1)
    max_layer = round(float(high.max()) / layer_height)
    return {layer + 1 for layer in range(max_layer)
            if np.any((low < (layer + 1) * layer_height - 1e-4) &
                      (high > layer * layer_height + 1e-4))}


def read_3mf_colors(path: Path) -> dict[str, dict[str, Any]]:
    """Group a 3MF's triangles by color: '#RRGGBBAA' -> triangle count and bounds.

    Reads the core mesh of every object, with colors from base materials or
    color groups, per triangle or per object.
    """
    core = '{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}'
    material = '{http://schemas.microsoft.com/3dmanufacturing/material/2015/02}'
    groups: dict[str, list[str]] = {}
    found: dict[str, dict[str, Any]] = {}
    with zipfile.ZipFile(path) as package, package.open('3D/3dmodel.model') as model:
        group, vertices, faces, colors, object_color = None, [], [], [], None
        for event, element in ET.iterparse(model, events=('start', 'end')):
            tag = element.tag
            if event == 'start':
                if tag in (core + 'basematerials', material + 'colorgroup'):
                    group = groups.setdefault(element.get('id'), [])
                elif tag == core + 'object':
                    vertices, faces, colors = [], [], []
                    pid, index = element.get('pid'), element.get('pindex')
                    object_color = (pid, index) if pid is not None else None
                continue
            if tag == core + 'base':
                group.append(element.get('displaycolor').upper())
            elif tag == material + 'color':
                group.append(element.get('color').upper())
            elif tag == core + 'vertex':
                vertices.append((float(element.get('x')), float(element.get('y')), float(element.get('z'))))
            elif tag == core + 'triangle':
                faces.append((int(element.get('v1')), int(element.get('v2')), int(element.get('v3'))))
                pid = element.get('pid', object_color[0] if object_color else None)
                index = element.get('p1', object_color[1] if object_color else None)
                colors.append(groups[pid][int(index)] if pid is not None else None)
            elif tag == core + 'object' and faces:
                points = np.asarray(vertices)[np.asarray(faces)]
                names = np.asarray(colors, dtype=object)
                for color in set(colors):
                    chosen = points[names == color].reshape(-1, 3)
                    entry = found.setdefault(color, {'triangles': 0, 'low': chosen.min(axis=0),
                                                     'high': chosen.max(axis=0)})
                    entry['triangles'] += len(chosen) // 3
                    entry['low'] = np.minimum(entry['low'], chosen.min(axis=0))
                    entry['high'] = np.maximum(entry['high'], chosen.max(axis=0))
            if tag in (core + 'vertex', core + 'triangle'):
                element.clear()
    return {color: {'triangles': entry['triangles'],
                    'bounds_mm': [entry['low'].tolist(), entry['high'].tolist()]}
            for color, entry in found.items()}


def presets() -> dict[str, dict[str, str]]:
    """The parameter sets in customizer/hidden-message.json."""
    return json.loads(PRESET_FILE.read_text(encoding='utf-8'))['parameterSets']
