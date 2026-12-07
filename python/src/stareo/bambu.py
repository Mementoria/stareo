"""Bambu Studio project files: the parts, their filament slots and the printer settings.

The settings come from `data/x2d-project-settings.json`, the
`Metadata/project_settings.config` saved with the Sunset Benchy listing on
MakerWorld (https://makerworld.com/en/models/3348336), kept byte for byte. It
targets a Bambu Lab X2D with a 0.4 mm nozzle and five PLA filaments:

| Slot | Filament | Nozzle |
|------|----------|--------|
| 1 | White | auxiliary (2) |
| 2 | Red | primary (1) |
| 3 | Orange | primary (1) |
| 4 | Yellow, `#FEC600` | primary (1) |
| 5 | Green | primary (1) |

The listing is rebuilt with these settings unchanged. Other prints use
`PRINTED_BENCHY_SETTINGS`, the changes the real-model Benchy was printed with.
Open a project in Bambu Studio as a project, not as geometry, to keep its
settings, and choose your own printer's profile if it isn't an X2D.
"""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

from .threemf import NS, Box, add_mesh, write_zip

PRODUCTION_NS = 'http://schemas.microsoft.com/3dmanufacturing/production/2015/06'
BAMBU_NS = 'http://schemas.bambulab.com/package/2021'
# While this was written, Bambu Studio was seen to read a 3MF's printer
# settings only when the file named Bambu Studio as its writer, so the project
# names the version that saved the listing. The Python reference, not Bambu
# Studio, writes it.
APPLICATION = 'BambuStudio-02.08.02.61'
# Each object's plate position, as the listing places it: centered on the
# first 256 mm plate, with later plates 307.2 mm to the right.
PLATE_ORIGIN_MM = (28.1600037, 63.6800003)
PLATE_STRIDE_MM = 307.2

# Filament slot (1-5) for each material index of `stareo.recipes.stack()`.
SLOTS = [5, 2, 3, 4, 1]

# The settings that the real-model Benchy's project changed from the listing's:
# a 0.24 mm first layer, zig-zag sparse infill at 180 degrees, the default yellow
# and the flush volumes saved with it, on a single plate.
PRINTED_BENCHY_SETTINGS: dict[str, object] = {
    'different_settings_to_system': [
        'bridge_angle;enable_arc_fitting;infill_direction;initial_layer_print_height;'
        'skeleton_infill_density;skin_infill_density;sparse_infill_density;'
        'sparse_infill_pattern;wall_generator;wall_loops', '', '', '', '', '', ''],
    'filament_colour': ['#FFFFFF', '#C12E1F', '#FF9016', '#F4EE2A', '#3F8E43'],
    'filament_multi_colour': ['#FFFFFF', '#C12E1F', '#FF9016', '#F4EE2A', '#3F8E43'],
    'flush_volumes_matrix': [
        '0', '90', '120', '90', '193', '900', '0', '270', '450', '346', '900', '150', '0',
        '330', '262', '900', '180', '150', '0', '269', '509', '254', '449', '507', '0'] * 2,
    'infill_direction': '180',
    'initial_layer_print_height': '0.24',
    'sparse_infill_pattern': 'zig-zag',
    'wipe_tower_x': ['165'],
    'wipe_tower_y': ['212.423'],
}


def listing_settings() -> bytes:
    """The listing's project settings, exactly as saved."""
    return resources.files('stareo').joinpath('data/x2d-project-settings.json').read_bytes()


def project_settings(changes: dict[str, object] | None = None) -> bytes:
    """The listing's settings with `changes` applied; unchanged bytes without changes."""
    raw = listing_settings()
    if not changes:
        return raw
    settings = json.loads(raw)
    unknown = set(changes) - set(settings)
    if unknown:
        raise KeyError(f'Not Bambu Studio project settings: {sorted(unknown)}')
    settings.update(changes)
    return (json.dumps(settings, indent=4) + '\n').encode()


@dataclass
class ProjectPart:
    name: str
    boxes: list[Box]
    slot: int


@dataclass
class Plate:
    """One object on its own plate."""
    object_name: str
    parts: list[ProjectPart]
    plate_name: str = ''
    filament_map_mode: str = 'Manual'
    filament_maps: list[str] = field(default_factory=lambda: ['2', '1', '1', '1', '1'])


def plate_for(object_name: str, recipe_parts, **plate) -> Plate:
    """A plate from `stareo.recipes.parts_for()` output, in material order."""
    return Plate(object_name, [ProjectPart(name, boxes, SLOTS[m])
                               for m, (name, _, boxes) in enumerate(recipe_parts)], **plate)


def write_project(path: Path, plates: list[Plate], settings: bytes) -> None:
    """Write a Bambu Studio project with one object per plate."""
    ET.register_namespace('', NS)
    ET.register_namespace('p', PRODUCTION_NS)
    ET.register_namespace('BambuStudio', BAMBU_NS)
    p = f'{{{PRODUCTION_NS}}}'
    main = ET.Element(f'{{{NS}}}model', {'unit': 'millimeter', 'xml:lang': 'en-US',
                                          'requiredextensions': 'p'})
    for name, value in (('Application', APPLICATION), ('BambuStudio:3mfVersion', '1')):
        ET.SubElement(main, f'{{{NS}}}metadata', {'name': name}).text = value
    resources_el = ET.SubElement(main, f'{{{NS}}}resources')
    build = ET.SubElement(main, f'{{{NS}}}build', {f'{p}UUID': '2c7c17d8-22b5-4d84-8835-1976022ea369'})
    config = ET.Element('config')
    entries: dict[str, bytes | str] = {}
    rels = []
    part_id = 0
    plate_elements = []
    for index, plate in enumerate(plates, 1):
        object_file = f'3D/Objects/object_{index}.model'
        rels.append(f' <Relationship Target="/{object_file}" Id="rel-{index}" '
                    'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
        first_part = part_id + 1
        object_id = first_part + len(plate.parts)
        geometry = ET.Element(f'{{{NS}}}model', {'unit': 'millimeter', 'xml:lang': 'en-US'})
        geometry_resources = ET.SubElement(geometry, f'{{{NS}}}resources')
        obj = ET.SubElement(resources_el, f'{{{NS}}}object',
                            {'id': str(object_id), f'{p}UUID': f'{index:08x}-61cb-4c03-9d28-80fed5dfa1dc',
                             'type': 'model'})
        components = ET.SubElement(obj, f'{{{NS}}}components')
        settings_obj = ET.SubElement(config, 'object', id=str(object_id))
        ET.SubElement(settings_obj, 'metadata', key='name', value=plate.object_name)
        ET.SubElement(settings_obj, 'metadata', key='extruder', value=str(SLOTS[0]))
        for k, part in enumerate(plate.parts):
            part_id += 1
            mesh_obj = ET.SubElement(geometry_resources, f'{{{NS}}}object',
                                     {'id': str(part_id), 'type': 'model', 'name': part.name})
            add_mesh(mesh_obj, part.boxes)
            ET.SubElement(components, f'{{{NS}}}component',
                          {f'{p}path': f'/{object_file}', 'objectid': str(part_id),
                           f'{p}UUID': f'{index:04x}{k:04x}-b206-40ff-9872-83e8017abed1',
                           'transform': '1 0 0 0 1 0 0 0 1 0 0 0'})
            settings_part = ET.SubElement(settings_obj, 'part', id=str(part_id), subtype='normal_part')
            ET.SubElement(settings_part, 'metadata', key='name', value=part.name)
            ET.SubElement(settings_part, 'metadata', key='extruder', value=str(part.slot))
        x = PLATE_ORIGIN_MM[0] + (index - 1) * PLATE_STRIDE_MM
        ET.SubElement(build, f'{{{NS}}}item',
                      {'objectid': str(object_id), f'{p}UUID': f'{object_id:08x}-b1ec-4553-aec9-835e5b724bb4',
                       'transform': f'1 0 0 0 1 0 0 0 1 {round(x, 7)} {PLATE_ORIGIN_MM[1]} 0',
                       'printable': '1'})
        plate_el = ET.Element('plate')
        for key, value in (('plater_id', str(index)), ('plater_name', plate.plate_name),
                           ('locked', 'false'), ('filament_map_mode', plate.filament_map_mode),
                           ('filament_maps', ' '.join(plate.filament_maps))):
            ET.SubElement(plate_el, 'metadata', key=key, value=value)
        instance = ET.SubElement(plate_el, 'model_instance')
        ET.SubElement(instance, 'metadata', key='object_id', value=str(object_id))
        ET.SubElement(instance, 'metadata', key='instance_id', value='0')
        plate_elements.append(plate_el)
        entries[object_file] = ET.tostring(geometry, encoding='utf-8', xml_declaration=True)
        part_id = object_id
    config.extend(plate_elements)
    package = {
        '[Content_Types].xml': (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
            ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
            ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
            ' <Default Extension="png" ContentType="image/png"/>\n'
            ' <Default Extension="gcode" ContentType="text/x.gcode"/>\n'
            '</Types>\n'),
        '_rels/.rels': (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
            '</Relationships>\n'),
        '3D/3dmodel.model': ET.tostring(main, encoding='utf-8', xml_declaration=True),
        **entries,
        '3D/_rels/3dmodel.model.rels': (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            + '\n'.join(rels) + '\n</Relationships>\n'),
        'Metadata/model_settings.config': ET.tostring(config, encoding='utf-8', xml_declaration=True),
        'Metadata/project_settings.config': settings,
    }
    write_zip(path, package)
