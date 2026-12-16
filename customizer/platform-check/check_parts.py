"""Local platform check: render spike.scad with uploaded SVGs and check its parts.

From the repository root (the check itself works from any folder):

    python customizer/platform-check/check_parts.py -v

OpenSCAD comes from the OPENSCAD environment variable, or else from the PATH.
To use a pinned Docker image, set OPENSCAD to customizer/tools/openscad-docker
and OPENSCAD_IMAGE to the image.
"""
from __future__ import annotations

import atexit
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from array import array
from dataclasses import dataclass
from functools import cache, cached_property
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SPIKE = HERE / 'spike.scad'
MARKER = HERE / 'benchy-with-marker.svg'
SAMPLE = REPO / 'customizer' / 'samples' / 'benchy-atlas.svg'
PARTS = REPO / 'fixtures' / 'benchy' / 'parts.json'
# The Python reference's atlas fixtures with edge cases.
EDGE_CASES = [REPO / 'fixtures' / 'atlas' / name
              for name in ('small.svg', 'sixteen-levels.svg', 'largest-panel.svg')]
SVG_NS = '{http://www.w3.org/2000/svg}'
# Every render runs with these, the same flags as the customizer tests.
HARD_FLAGS = ['--backend=Manifold', '--hardwarnings', '--check-parameters=true',
              '--check-parameter-ranges=true']
SETUP_HINT = ('Install OpenSCAD and put openscad on the PATH, or set the OPENSCAD environment variable '
              'to an OpenSCAD executable. To use a pinned Docker image, set OPENSCAD to '
              'customizer/tools/openscad-docker and OPENSCAD_IMAGE to the image.')

LAYER = .24
# Tone levels 0-8: (colored layers after the foundation, white layers).
RECIPES = [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1), (3, 0), (3, 1), (0, 4)]
PANEL = (199.68, 128.64)
# How far a rendered volume may stray from fixtures/benchy/parts.json, in mm3.
FIXTURE_DELTA = 1e-3

# The Version probe, in units: segments a to g as (x0, y0, x1, y1) in a digit
# 6 units wide and 10 tall, a dot 1 unit square, and 1.5 units between glyphs.
# A unit is 2 mm, or less when that keeps the probe within 200 mm.
SEGMENTS = {'a': (1.25, 9, 4.75, 10), 'b': (5, 5.25, 6, 10), 'c': (5, 0, 6, 4.75),
            'd': (1.25, 0, 4.75, 1), 'e': (0, 0, 1, 4.75), 'f': (0, 5.25, 1, 10),
            'g': (1.25, 4.5, 4.75, 5.5)}
# The digit that each set of lit segments shows.
DIGITS = {'abcdef': '0', 'bc': '1', 'abdeg': '2', 'abcdg': '3', 'bcfg': '4',
          'acdfg': '5', 'acdefg': '6', 'abc': '7', 'abcdefg': '8', 'abcdfg': '9'}
DIGIT_WIDTH, DOT_SIZE, GLYPH_SPACE = 6, 1, 1.5
PROBE_UNIT, PROBE_WIDTH = 2., 200.

Vertex = tuple[float, float, float]
VERTEX = re.compile(rb'vertex\s+(\S+)\s+(\S+)\s+(\S+)')
RENDER_TIME = re.compile(r'Total rendering time: (\S+)')


@cache
def workdir() -> Path:
    """A temporary folder for this run, removed at exit."""
    path = Path(tempfile.mkdtemp(prefix='stareo-platform-check-')).resolve()
    atexit.register(shutil.rmtree, path, ignore_errors=True)
    return path


@cache
def openscad() -> tuple[str, ...]:
    """The OpenSCAD command with the hard flags, or a failure saying how to set it up."""
    name = os.environ.get('OPENSCAD') or 'openscad'
    found = shutil.which(name)
    if not found:
        where = f'OPENSCAD is set to {name!r}, which is not an executable.' if os.environ.get('OPENSCAD') \
            else 'OpenSCAD is not on the PATH.'
        raise AssertionError(f'{where} {SETUP_HINT}')
    # OpenSCAD runs in the temporary folder, so a relative OPENSCAD must be made absolute.
    executable = os.path.abspath(found)
    usage = subprocess.run([executable, '--help'], capture_output=True, text=True, timeout=300, cwd=workdir())
    text = usage.stdout + usage.stderr
    if usage.returncode:
        raise AssertionError(f'{executable} --help failed. {SETUP_HINT}\n{text}')
    # Older snapshots offer Manifold only as an experimental feature, which the
    # hard flags don't use, so they are refused, as in the customizer tests.
    if '--backend' not in text:
        raise AssertionError(f'{executable} has no --backend option, so it cannot run the check with '
                             f'{" ".join(HARD_FLAGS)}. Use a newer development build, such as the '
                             f'images CI pins. {SETUP_HINT}\n{text}')
    return (executable, *HARD_FLAGS)


def run_openscad(*args: str) -> subprocess.CompletedProcess[str]:
    """Run OpenSCAD with the hard flags, in the temporary folder."""
    return subprocess.run([*openscad(), *args], capture_output=True, text=True, timeout=900, cwd=workdir())


def problems(log: str) -> list[str]:
    """The ERROR and WARNING lines in OpenSCAD's output."""
    return [line for line in log.splitlines() if line.startswith(('ERROR:', 'WARNING:'))]


def scad_string(text: str) -> str:
    """An OpenSCAD string literal."""
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"'


@dataclass
class Mesh:
    """A rendered part: its triangles' corners as x, y, z in turn, and its timings."""

    coords: array
    seconds: float
    reported: str

    @cached_property
    def volume(self) -> float:
        c, total = self.coords, 0.
        for i in range(0, len(c), 9):
            ax, ay, az, bx, by, bz, cx, cy, cz = c[i:i + 9]
            total += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
        return total / 6

    @cached_property
    def low(self) -> Vertex:
        return min(self.coords[0::3]), min(self.coords[1::3]), min(self.coords[2::3])

    @cached_property
    def high(self) -> Vertex:
        return max(self.coords[0::3]), max(self.coords[1::3]), max(self.coords[2::3])

    @property
    def size(self) -> Vertex:
        low, high = self.low, self.high
        return high[0] - low[0], high[1] - low[1], high[2] - low[2]

    def heights(self) -> list[float]:
        """The distinct z values, rounded to a micrometer."""
        return sorted({round(z, 6) for z in self.coords[2::3]})

    def points(self) -> list[tuple[float, float]]:
        """Every corner's x and y."""
        return list(zip(self.coords[0::3], self.coords[1::3]))

    def timing(self) -> str:
        reported = f', OpenSCAD reports {self.reported}' if self.reported else ''
        return f'{self.seconds:.1f} s wall time{reported}'


@cache
def render(part: str, svg: Path | None = MARKER, scad: Path = SPIKE) -> Mesh:
    """Export one Export_Part setting as ASCII STL, with the SVG passed in as the upload."""
    out = workdir() / 'render.stl'
    out.unlink(missing_ok=True)
    upload = ['-D', f'Stereogram_File={scad_string(str(svg))}'] if svg else []
    started = time.monotonic()
    result = run_openscad('--export-format', 'asciistl', '-o', str(out),
                          '-D', f'Export_Part={scad_string(part)}', *upload, str(scad))
    seconds = time.monotonic() - started
    log = result.stdout + result.stderr
    # --hardwarnings stops at a warning, but an SVG import that can't open its
    # file prints an ERROR and the render goes on without it.
    if result.returncode or problems(log) or not out.exists():
        raise AssertionError(f'{part} failed to render:\n{log}')
    coords = array('d')
    for match in VERTEX.finditer(out.read_bytes()):
        coords.extend(float(value) for value in match.groups())
    out.unlink()
    reported = RENDER_TIME.search(log)
    return Mesh(coords, seconds, reported.group(1) if reported else '')


@cache
def version() -> tuple[float, ...]:
    """This build's version(), from an echo export."""
    scad, out = workdir() / 'version.scad', workdir() / 'version.echo'
    scad.write_text('echo(version = version());\n')
    result = run_openscad('-o', str(out), str(scad))
    found = re.search(r'version = \[([^]]*)\]', out.read_text() if out.exists() else '')
    if result.returncode or problems(result.stdout + result.stderr) or not found:
        raise AssertionError(f'echo of version() failed:\n{result.stdout}{result.stderr}')
    return tuple(float(n) for n in found.group(1).split(','))


def tile_areas(svg: Path) -> dict[str, float]:
    """Total rectangle area in each group, keyed by the group's id."""
    root = ET.parse(svg).getroot()
    return {g.get('id', ''): sum(float(r.get('width', '0')) * float(r.get('height', '0'))
                                 for r in g.iter(f'{SVG_NS}rect'))
            for g in root.iter(f'{SVG_NS}g')}


def recipe_volumes(svg: Path) -> list[float]:
    """Each part's volume from the SVG's tile areas and the recipes."""
    areas = tile_areas(svg)
    tones = [areas.get(f'tone-{level}', 0.) for level in range(len(RECIPES))]
    colored = [sum(area for area, (base, _) in zip(tones, RECIPES) if base >= m) * LAYER for m in (1, 2, 3)]
    white = (sum(area * layers for area, (_, layers) in zip(tones, RECIPES)) + 4 * areas['trim']) * LAYER
    return [areas['panel'] * 4 * LAYER, *colored, white]


def panel_size(svg: Path) -> tuple[float, float]:
    """The panel's width and height in mm, from the SVG's metadata."""
    desc = ET.parse(svg).getroot().find(f'{SVG_NS}desc')
    width, height = json.loads(desc.text)['panel_mm']
    return width, height


def fixture(svg: Path) -> dict:
    """The parts.json entry for one of the Benchy SVGs."""
    entries = json.loads(PARTS.read_text())['files']
    return next(entry for entry in entries if entry['file'] == svg.name)


def pieces(mesh: Mesh) -> list[tuple[Vertex, Vertex, float]]:
    """Split a mesh into its separate solids: each one's low and high corners and volume."""
    c = mesh.coords
    corners = [(c[i], c[i + 1], c[i + 2]) for i in range(0, len(c), 3)]
    parent = {corner: corner for corner in corners}

    def root(v: Vertex) -> Vertex:
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v

    for i in range(0, len(corners), 3):
        for other in corners[i + 1:i + 3]:
            parent[root(other)] = root(corners[i])
    solids: dict[Vertex, list[int]] = {}
    for i in range(0, len(corners), 3):
        solids.setdefault(root(corners[i]), []).append(i)
    found = []
    for triangles in solids.values():
        points = [corners[i + j] for i in triangles for j in range(3)]
        mesh = Mesh(array('d', [x for point in points for x in point]), 0., '')
        found.append((mesh.low, mesh.high, mesh.volume))
    return found


def probe_width(text: str) -> float:
    """The width of a Version probe reading `text`, in units."""
    return sum(DOT_SIZE if char == '.' else DIGIT_WIDTH for char in text) + GLYPH_SPACE * (len(text) - 1)


def probe_area(text: str) -> float:
    """The area the Version probe covers for `text`, in square units."""
    lit = {digit: segments for segments, digit in DIGITS.items()}
    area = {name: (x1 - x0) * (y1 - y0) for name, (x0, y0, x1, y1) in SEGMENTS.items()}
    return sum(DOT_SIZE ** 2 if char == '.' else sum(area[s] for s in lit[char]) for char in text)


def read_probe(mesh: Mesh) -> tuple[str, float]:
    """Read the Version probe's digits and dots back from its cubes; return them and the unit."""
    solids = pieces(mesh)
    for low, high, volume in solids:
        box = (high[0] - low[0]) * (high[1] - low[1]) * (high[2] - low[2])
        if abs(volume - box) > 1e-6 * box:
            raise AssertionError(f'the piece from {low} to {high} is not a cube')
    bottom, top = min(low[1] for low, _, _ in solids), max(high[1] for _, high, _ in solids)
    unit = (top - bottom) / 10
    tolerance = 1e-4 * unit
    # Glyphs are 1.5 units apart; segments within a digit, a quarter unit.
    glyphs: list[list[tuple[Vertex, Vertex, float]]] = []
    for solid in sorted(solids):
        if glyphs and solid[0][0] < max(high[0] for _, high, _ in glyphs[-1]) + unit / 2:
            glyphs[-1].append(solid)
        else:
            glyphs.append([solid])
    text, next_left = '', None
    for glyph in glyphs:
        (x0, y0, _), (x1, y1, _), _ = glyph[0]
        dot = DOT_SIZE * unit
        if len(glyph) == 1 and abs(x1 - x0 - dot) < tolerance and abs(y1 - y0 - dot) < tolerance \
                and abs(y0 - bottom) < tolerance:
            char, left, width = '.', x0, DOT_SIZE
        else:
            # A digit's left edge: a quarter unit past a horizontal segment's
            # start, or, for a 1, the right column's end less the digit's width.
            horizontal = [low[0] for low, high, _ in glyph if high[0] - low[0] > 2 * unit]
            left = horizontal[0] - 1.25 * unit if horizontal \
                else max(high[0] for _, high, _ in glyph) - DIGIT_WIDTH * unit
            lit = []
            for low, high, _ in glyph:
                box = tuple((value - origin) / unit for value, origin in
                            zip((low[0], low[1], high[0], high[1]), (left, bottom, left, bottom)))
                name = next((name for name, segment in SEGMENTS.items()
                             if all(abs(a - b) < 1e-4 for a, b in zip(box, segment))), None)
                if name is None:
                    raise AssertionError(f'the cube from {low} to {high} is not a segment of a digit')
                lit.append(name)
            char, width = DIGITS.get(''.join(sorted(lit)), '?'), DIGIT_WIDTH
        if next_left is not None and abs(left - next_left) > tolerance:
            raise AssertionError(f'glyph {len(text) + 1} starts at x = {left:.4f} mm, not {next_left:.4f} mm')
        text, next_left = text + char, left + (width + GLYPH_SPACE) * unit
    return text, unit


class Fixtures(unittest.TestCase):
    """fixtures/benchy/parts.json against the Benchy SVGs. Needs no OpenSCAD."""

    def test_recipe_volumes_match_the_fixture(self) -> None:
        for svg in (MARKER, SAMPLE):
            entry = fixture(svg)
            volumes = recipe_volumes(svg)
            with self.subTest(file=svg.name):
                for found, expected in zip(volumes, entry['part_volumes_mm3']):
                    self.assertAlmostEqual(found, expected, delta=1e-3)
                self.assertAlmostEqual(sum(volumes), entry['total_volume_mm3'], delta=1e-3)
                self.assertEqual(len(ET.parse(svg).getroot().findall(f'.//{SVG_NS}rect')), entry['rectangles'])


class MarkerFile(unittest.TestCase):
    """spike.scad's five parts and All, built from benchy-with-marker.svg."""

    parts: list[Mesh]

    @classmethod
    def setUpClass(cls) -> None:
        cls.parts = [render(f'Color {m + 1}') for m in range(5)]
        expected = fixture(MARKER)['part_volumes_mm3']
        for m, (part, volume) in enumerate(zip(cls.parts, expected)):
            print(f'Color {m + 1}: {part.volume:.4f} mm3, parts.json {volume:.4f}, '
                  f'difference {part.volume - volume:+.1e}, in {part.timing()}', flush=True)

    def test_each_part_has_its_recipe_volume(self) -> None:
        for m, expected in enumerate(recipe_volumes(MARKER)):
            with self.subTest(part=f'Color {m + 1}'):
                self.assertAlmostEqual(self.parts[m].volume, expected, delta=max(.05, expected * 1e-5))

    def test_each_part_matches_the_fixture(self) -> None:
        for m, expected in enumerate(fixture(MARKER)['part_volumes_mm3']):
            with self.subTest(part=f'Color {m + 1}'):
                self.assertAlmostEqual(self.parts[m].volume, expected, delta=FIXTURE_DELTA)

    def test_panel_lands_at_the_origin(self) -> None:
        low, high = self.parts[0].low, self.parts[0].high
        for found, expected in zip((*low[:2], *high[:2]), (0., 0., *PANEL)):
            self.assertAlmostEqual(found, expected, places=3)

    def test_part_sizes(self) -> None:
        # The sizes docs/platform-check.md gives for Color 1 and Color 5 alone.
        for m, expected in ((0, (199.68, 128.64, .96)), (4, (191.9, 123.26, .96))):
            with self.subTest(part=f'Color {m + 1}'):
                for found, size in zip(self.parts[m].size, expected):
                    self.assertAlmostEqual(found, size, places=3)

    def test_orientation_marker_is_bottom_left(self) -> None:
        # Below the picture (y < 9.6 mm), the only white left of x = 20 mm is the F.
        marker = [(x, y) for x, y in self.parts[4].points() if x < 20 and y < 9.6]
        self.assertTrue(marker, 'no white F below the picture')
        self.assertAlmostEqual(min(x for x, _ in marker), 6.05, places=3)
        self.assertAlmostEqual(min(y for _, y in marker), 1.49, places=3)
        # The top bar reaches farthest right, so the F is upright and unmirrored.
        top = max(y for _, y in marker)
        self.assertAlmostEqual(top, 7.99, places=3)
        self.assertAlmostEqual(max(x for x, y in marker if y > top - .1), 10.75, places=3)

    def test_layers_stack_in_recipe_order(self) -> None:
        # Green 0-0.96 mm, then red, orange and yellow one layer each; white
        # tops every tint and fills layers 5-8 for level 8 and the trim.
        expected = [[0., .96], [.96, 1.2], [1.2, 1.44], [1.44, 1.68], [.96, 1.2, 1.44, 1.68, 1.92]]
        for m, heights in enumerate(expected):
            with self.subTest(part=f'Color {m + 1}'):
                self.assertEqual(self.parts[m].heights(), heights)

    def test_all_is_the_union_of_the_parts(self) -> None:
        # MakerWorld renders All; its parts must not overlap or go missing.
        whole = render('All')
        total = fixture(MARKER)['total_volume_mm3']
        print(f'All: {whole.volume:.4f} mm3, parts.json {total:.4f}, difference {whole.volume - total:+.1e}, '
              f'in {whole.timing()}', flush=True)
        self.assertAlmostEqual(whole.volume, sum(part.volume for part in self.parts), delta=.05)
        self.assertAlmostEqual(whole.volume, total, delta=FIXTURE_DELTA)
        for found, expected in zip((*whole.low, *whole.high), (0., 0., 0., *PANEL, 1.92)):
            self.assertAlmostEqual(found, expected, places=3)


class SampleFile(unittest.TestCase):
    """The sample benchy-atlas.svg, which is the marker file without the F."""

    def test_all_has_the_same_size(self) -> None:
        whole, marked = render('All', SAMPLE), render('All')
        total = fixture(SAMPLE)['total_volume_mm3']
        print(f'All from the sample: {whole.volume:.4f} mm3, parts.json {total:.4f}, '
              f'difference {whole.volume - total:+.1e}, in {whole.timing()}', flush=True)
        for found, expected in zip((*whole.low, *whole.high), (*marked.low, *marked.high)):
            self.assertAlmostEqual(found, expected, places=6)
        self.assertAlmostEqual(whole.volume, total, delta=FIXTURE_DELTA)

    def test_white_matches_the_fixture_without_the_f(self) -> None:
        white = render('Color 5', SAMPLE)
        expected = fixture(SAMPLE)['part_volumes_mm3'][4]
        print(f'Color 5 from the sample: {white.volume:.4f} mm3, parts.json {expected:.4f}, '
              f'difference {white.volume - expected:+.1e}, in {white.timing()}', flush=True)
        self.assertAlmostEqual(white.volume, expected, delta=FIXTURE_DELTA)
        self.assertFalse([(x, y) for x, y in white.points() if x < 20 and y < 9.6], 'the F is still there')


class EdgeCaseFiles(unittest.TestCase):
    """The edge-case fixtures in fixtures/atlas/, each rendered as All.

    They test the import, not MakerWorld's limits or all sixteen levels:
    spike.scad knows nine tone levels, so it leaves out levels 9 to 15 of
    sixteen-levels.svg, and so does recipe_volumes. largest-panel.svg is
    290 mm square, larger than the 240 x 235 mm the customizer's text mode keeps to.
    """

    def test_each_file_renders_at_the_origin_with_its_recipe_volume(self) -> None:
        for svg in EDGE_CASES:
            with self.subTest(file=svg.name):
                whole = render('All', svg)
                expected = sum(recipe_volumes(svg))
                print(f'All from {svg.name}: {whole.volume:.4f} mm3, from the recipes {expected:.4f}, '
                      f'in {whole.timing()}', flush=True)
                width, height = panel_size(svg)
                for found, end in zip((*whole.low[:2], *whole.high[:2]), (0., 0., width, height)):
                    self.assertAlmostEqual(found, end, places=3)
                self.assertAlmostEqual(whole.volume, expected, delta=max(.05, expected * 1e-5))


class Probes(unittest.TestCase):
    """The Version and Cube probes, rendered with no upload and no default.svg."""

    scad: Path

    @classmethod
    def setUpClass(cls) -> None:
        folder = workdir() / 'no-upload'
        folder.mkdir(exist_ok=True)
        cls.scad = folder / SPIKE.name
        shutil.copyfile(SPIKE, cls.scad)
        openscad()

    def test_an_import_here_fails(self) -> None:
        # The control: in this folder, a cube with one tile of the missing
        # upload beside it fails to render. So the probes, which render here,
        # never import.
        scad = self.scad.with_name('control.scad')
        scad.write_text(f'use <{self.scad}>\ncube(10);\nlinear_extrude(1) tile(0);\n')
        with self.assertRaisesRegex(AssertionError, r"Can't open (import )?file '[^']*default\.svg'"):
            render('Cube', None, scad)

    def test_cube(self) -> None:
        cube = render('Cube', None, self.scad)
        self.assertAlmostEqual(cube.volume, 1000., delta=1e-6)
        for found, expected in zip((*cube.low, *cube.high), (0., 0., 0., 10., 10., 10.)):
            self.assertAlmostEqual(found, expected, places=6)

    def test_version_shows_this_build(self) -> None:
        expected = '.'.join(str(int(n)) for n in version())
        probe = render('Version', None, self.scad)
        text, unit = read_probe(probe)
        print(f'Version probe reads {text}', flush=True)
        self.check_probe(probe, text, unit, expected)

    def test_version_draws_any_numbers(self) -> None:
        for i, numbers in enumerate(([7], [2021, 1, 0], [2026, 1, 19, 1234567890123])):
            with self.subTest(numbers=numbers):
                scad = self.scad.with_name(f'numbers-{i}.scad')
                scad.write_text(f'use <{self.scad}>\nversion_probe({numbers});\n')
                probe = render('Version', None, scad)
                text, unit = read_probe(probe)
                self.check_probe(probe, text, unit, '.'.join(map(str, numbers)))

    def check_probe(self, probe: Mesh, text: str, unit: float, expected: str) -> None:
        """The probe reads `expected`, starts at the origin and fits in 200 mm."""
        self.assertEqual(text, expected)
        self.assertAlmostEqual(unit, min(PROBE_UNIT, PROBE_WIDTH / probe_width(expected)), places=6)
        # Every digit has a segment in its right column, so the last glyph ends
        # the probe exactly, and read_probe has checked the spacing up to it.
        low, high = probe.low, probe.high
        ends = (0., 0., probe_width(expected) * unit, 10 * unit)
        for found, end in zip((low[1], low[2], high[0], high[1]), ends):
            self.assertAlmostEqual(found, end, places=4)
        self.assertLessEqual(high[0], PROBE_WIDTH + 1e-6)
        expected_volume = probe_area(expected) * unit ** 2 * high[2]
        self.assertAlmostEqual(probe.volume, expected_volume, delta=1e-6 * expected_volume)


if __name__ == '__main__':
    unittest.main()
