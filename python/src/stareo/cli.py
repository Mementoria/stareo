"""Command line: build a print, write a Benchy atlas, or regenerate the fixtures.

    python -m stareo build DESIGN [--opposite-depth] [--out FOLDER] [--model STL]
    python -m stareo atlas OUTPUT.svg [--marker] [--model STL]
    python -m stareo fixtures [--root FOLDER] [--model STL]

--model names the 3DBenchy STL. Without it, the package looks for
models/3DBenchy.stl in the folders above its own source files, so it finds the
model only when it runs from a checkout of this repository, for example when
it is installed editable from one.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

DESIGNS = {
    'sphere': 'the smooth sphere (--opposite-depth: the reversed sphere)',
    'spiral': 'the smooth spiral',
    'benchy-model': 'the real-model Benchy, from models/3DBenchy.stl',
    'benchy-drawn': 'the hand-drawn Benchy, recessed (--opposite-depth: standing out)',
    'nozzle': 'a 3D printer nozzle with a curl of filament',
    'sunset-benchy': 'both plates of the Sunset Benchy listing',
}


def build(design: str, out: Path, opposite_depth: bool, model: Path | None) -> dict:
    if model is not None and design != 'benchy-model':
        raise SystemExit('stareo build: --model applies only to benchy-model.')
    if design == 'sphere':
        from . import sphere
        return sphere.write(out, reversed_depth=opposite_depth)
    if design == 'spiral':
        from . import spiral
        return spiral.write(out, opposite_depth)
    if design == 'benchy-model':
        from . import benchy_model
        return benchy_model.write(out, opposite_depth, model=model)
    if design == 'benchy-drawn':
        from . import benchy_drawn
        return benchy_drawn.write(out, opposite_depth)
    if design == 'nozzle':
        from . import nozzle
        return nozzle.write(out, opposite_depth)
    if design == 'sunset-benchy':
        if opposite_depth:
            raise SystemExit('stareo build: --opposite-depth is not available for sunset-benchy.')
        from . import sunset
        return sunset.write(out)
    raise SystemExit(f'Unknown design {design!r}')


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog='stareo', description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)

    build_parser = commands.add_parser(
        'build', help='write a print\'s files',
        description='Write a print\'s files.\n\ndesigns:\n'
                    + '\n'.join(f'  {name:15}{text}' for name, text in DESIGNS.items()),
        formatter_class=argparse.RawDescriptionHelpFormatter)
    build_parser.add_argument('design', choices=sorted(DESIGNS), metavar='DESIGN',
                              help='one of: ' + ', '.join(sorted(DESIGNS)))
    build_parser.add_argument('--opposite-depth', action='store_true',
                              help='reverse the depth direction')
    build_parser.add_argument('--out', type=Path, metavar='FOLDER',
                              help='output folder (default: build/DESIGN, or build/DESIGN-opposite)')
    build_parser.add_argument('--model', type=Path, metavar='STL',
                              help='for benchy-model, the 3DBenchy STL if not models/3DBenchy.stl')

    atlas_parser = commands.add_parser(
        'atlas', help='write the real-model Benchy as a stereogram SVG',
        description='Write the real-model Benchy as a stereogram SVG (see docs/atlas-format.md).')
    atlas_parser.add_argument('output', type=Path, metavar='OUTPUT.svg', help='the SVG file to write')
    atlas_parser.add_argument('--marker', action='store_true',
                              help='add the orientation F used by the platform check')
    atlas_parser.add_argument('--model', type=Path, metavar='STL',
                              help='the 3DBenchy STL, if not models/3DBenchy.stl')

    fixtures_parser = commands.add_parser(
        'fixtures', help='regenerate the shared test fixtures',
        description='Regenerate the shared test fixtures, in fixtures/ unless --root names '
                    'another folder.')
    fixtures_parser.add_argument('--root', type=Path, metavar='FOLDER',
                                 help='the fixtures folder (default: fixtures, which must exist)')
    fixtures_parser.add_argument('--model', type=Path, metavar='STL',
                                 help='the 3DBenchy STL, if not models/3DBenchy.stl')

    args = parser.parse_args(argv)
    # Find the model before anything is written, so a missing one leaves no partial output.
    if args.command != 'build' or args.design == 'benchy-model':
        from .benchy_model import MODEL_NAME, default_model
        if args.model is None:
            try:
                args.model = default_model()
            except FileNotFoundError:
                parser.exit(1, f'stareo: models/{MODEL_NAME} not found. Install the package editable '
                               'from the repository, or pass --model STL.\n')
        elif not args.model.is_file():
            parser.exit(1, f'stareo: --model {args.model} is not a file.\n')
        from .stl import check_binary_stl
        try:
            check_binary_stl(args.model)
        except ValueError as error:
            parser.exit(1, f'stareo: {error}.\n')
    if args.command == 'atlas' and not args.output.parent.is_dir():
        parser.exit(1, f'stareo: folder {args.output.parent} does not exist.\n')
    if args.command == 'build':
        out = args.out or Path('build') / (args.design + ('-opposite' if args.opposite_depth else ''))
        manifest = build(args.design, out, args.opposite_depth, args.model)
        print(json.dumps(manifest, indent=2))
        print(f'Wrote {out}')
    elif args.command == 'atlas':
        from .atlas import benchy_atlas
        count = benchy_atlas(args.output, args.marker, args.model)
        print(f'{count} rectangles, {args.output.stat().st_size} bytes')
    else:
        from .fixtures import write_fixtures
        root = args.root
        if root is None:
            root = Path('fixtures')
            if not root.is_dir():
                parser.exit(1, 'stareo: no fixtures folder here. Run this from the repository root, '
                               'or pass --root FOLDER.\n')
        for path in write_fixtures(root, args.model):
            print(path)
