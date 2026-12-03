"""Paint every interior piece there is a painter for into assets/interiors/ (catalog.py has the list).

    python build_tools/Interior_Painter/paint_interiors.py            # say what would change
    python build_tools/Interior_Painter/paint_interiors.py --write    # and write it

It writes:

    floors.png, floors.tsx      every floor kind in a row of VARIANTS tiles, for Tiled and the game (a tile's
                                properties say its kind and variant)
    furniture/<key>.png         each painted piece of furniture (and <key>_glow.png, drawn after the lighting)
    furniture.tsx               the furniture as an image collection, for placing it in Tiled
    catalog.json                the furniture's footprints and uses, and the floors' rows, for the game

A floor kind keeps its row and a piece its tile id once given (read back from the tilesets), so the rooms'
tiles and objects keep meaning the same when pieces are added. A file is only written when its pixels
changed; what it replaces is kept in build_tools/output/interiors/replaced/<time>/. Painting is
deterministic, so a second run changes nothing.
"""

import argparse
import json
import os
import shutil
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import pygame

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import catalog  # noqa: E402
from paint_kit import T  # noqa: E402

ASSETS = ROOT / 'assets' / 'interiors'
FURNITURE_DIR = ASSETS / 'furniture'
BACKUPS = ROOT / 'build_tools' / 'output' / 'interiors' / 'replaced'
TILED_VERSION = ('1.10', '1.10.2')


def _same_pixels(path: Path, surface: pygame.Surface) -> bool:
    if not path.is_file():
        return False
    try:
        old = pygame.image.load(str(path))
    except pygame.error:
        return False
    if old.get_size() != surface.get_size():
        return False
    return (pygame.image.tobytes(old.convert_alpha(), 'RGBA')
            == pygame.image.tobytes(surface.convert_alpha(), 'RGBA'))


class Writer:
    """Writes files, or only says what it would write; keeps what it replaces."""

    def __init__(self, write: bool):
        self.write = write
        self.stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        self.changed = []

    def _backup(self, path: Path):
        if path.is_file():
            target = BACKUPS / self.stamp / path.relative_to(ASSETS)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)

    def picture(self, path: Path, surface: pygame.Surface):
        if _same_pixels(path, surface):
            return
        self.changed.append(path)
        if self.write:
            self._backup(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            pygame.image.save(surface, str(path))

    def text(self, path: Path, text: str):
        if path.is_file() and path.read_text(encoding='utf-8') == text:
            return
        self.changed.append(path)
        if self.write:
            self._backup(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8', newline='\n')


def _xml(root: ET.Element) -> str:
    ET.indent(root, space=' ')
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode') + '\n'


def _properties(parent: ET.Element, values: dict):
    props = ET.SubElement(parent, 'properties')
    for name, value in values.items():
        attrs = {'name': name, 'value': str(value).lower() if isinstance(value, bool) else str(value)}
        if isinstance(value, bool):
            attrs['type'] = 'bool'
        elif isinstance(value, int):
            attrs['type'] = 'int'
        ET.SubElement(props, 'property', attrs)


def existing_floor_rows() -> dict:
    """{kind: row} of the floors tileset as it is."""
    path = ASSETS / 'floors.tsx'
    rows = {}
    if path.is_file():
        for tile in ET.parse(path).getroot().iter('tile'):
            props = {p.get('name'): p.get('value') for p in tile.iter('property')}
            if 'kind' in props:
                rows[props['kind']] = int(tile.get('id')) // catalog.VARIANTS
    return rows


def existing_furniture_ids() -> dict:
    """{key: tile id} of the furniture collection as it is."""
    path = ASSETS / 'furniture.tsx'
    ids = {}
    if path.is_file():
        for tile in ET.parse(path).getroot().iter('tile'):
            image = tile.find('image')
            if image is not None:
                ids[Path(image.get('source')).stem] = int(tile.get('id'))
    return ids


def paint_floors(writer: Writer) -> dict:
    rows = existing_floor_rows()
    for piece in catalog.FLOORS:
        if not piece.planned and piece.key not in rows:
            rows[piece.key] = max(rows.values(), default=-1) + 1
    count = max(rows.values(), default=-1) + 1
    sheet = pygame.Surface((catalog.VARIANTS * T, count * T), pygame.SRCALPHA)
    for piece in catalog.FLOORS:
        if piece.planned:
            continue
        for variant in range(catalog.VARIANTS):
            sheet.blit(piece.painter(variant), (variant * T, rows[piece.key] * T))
    writer.picture(ASSETS / 'floors.png', sheet)

    root = ET.Element('tileset', {'version': TILED_VERSION[0], 'tiledversion': TILED_VERSION[1],
                                  'name': 'interior_floors', 'tilewidth': str(T), 'tileheight': str(T),
                                  'tilecount': str(count * catalog.VARIANTS), 'columns': str(catalog.VARIANTS)})
    ET.SubElement(root, 'image', {'source': 'floors.png', 'width': str(sheet.get_width()),
                                  'height': str(sheet.get_height())})
    for kind, row in sorted(rows.items(), key=lambda item: item[1]):
        for variant in range(catalog.VARIANTS):
            tile = ET.SubElement(root, 'tile', {'id': str(row * catalog.VARIANTS + variant)})
            _properties(tile, {'kind': kind, 'variant': variant})
    writer.text(ASSETS / 'floors.tsx', _xml(root))
    floors = {kind: {'row': row, 'title': catalog.by_key(kind).title} for kind, row in rows.items()}
    for kind, entry in floors.items():
        if catalog.by_key(kind).by_place:
            entry['by_place'] = list(catalog.by_key(kind).by_place)
    return floors


def paint_furniture(writer: Writer) -> dict:
    ids = existing_furniture_ids()
    entries = {}
    pictures = {}
    for piece in catalog.FURNITURE:
        if piece.made_by == catalog.MODEL:
            # Drawn by the image model and accepted in the Sprite Manager: taken as it is, never painted over
            path = FURNITURE_DIR / f'{piece.key}.png'
            if not path.is_file():
                continue
            surface, extra = pygame.image.load(str(path)).convert_alpha(), {}
        elif piece.planned:
            continue
        else:
            surface, extra = piece.painter()
        if piece.key not in ids:
            ids[piece.key] = max(ids.values(), default=-1) + 1
        pictures[piece.key] = surface
        if piece.made_by != catalog.MODEL:
            writer.picture(FURNITURE_DIR / f'{piece.key}.png', surface)
        entry = {'title': piece.title, 'file': f'furniture/{piece.key}.png', 'size': list(surface.get_size()),
                 'foot': list(catalog.footprint(piece, surface.get_size())), 'flat': piece.flat,
                 'solid': piece.solid, 'use': piece.use}
        if 'glow' in extra:
            glow, at = extra['glow']
            writer.picture(FURNITURE_DIR / f'{piece.key}_glow.png', glow)
            entry['glow'] = {'file': f'furniture/{piece.key}_glow.png', 'at': list(at)}
        if piece.says:
            entry['says'] = piece.says
        if piece.seats:
            entry['seats'] = [list(seat) for seat in piece.seats]
        if piece.seat_cover:
            entry['seat_cover'] = list(piece.seat_cover)
        if piece.table:
            entry['table'] = True
        if 'candle' in extra:
            entry['candle'] = list(extra['candle'])
        if 'candles' in extra:
            entry['candles'] = [list(spot) for spot in extra['candles']]
        if 'votives' in extra:
            entry['votives'] = [list(spot) for spot in extra['votives']]
        if 'alts' in extra:
            entry['alts'] = {}
            for name, alt in sorted(extra['alts'].items()):
                writer.picture(FURNITURE_DIR / f'{piece.key}_{name}.png', alt)
                entry['alts'][name] = f'furniture/{piece.key}_{name}.png'
        entries[piece.key] = entry

    widest = max((s.get_width() for s in pictures.values()), default=T)
    tallest = max((s.get_height() for s in pictures.values()), default=T)
    root = ET.Element('tileset', {'version': TILED_VERSION[0], 'tiledversion': TILED_VERSION[1],
                                  'name': 'interior_furniture', 'tilewidth': str(widest),
                                  'tileheight': str(tallest), 'tilecount': str(len(pictures)), 'columns': '0'})
    ET.SubElement(root, 'grid', {'orientation': 'orthogonal', 'width': '1', 'height': '1'})
    for key, tile_id in sorted(ids.items(), key=lambda item: item[1]):
        if key not in pictures:
            continue
        tile = ET.SubElement(root, 'tile', {'id': str(tile_id)})
        w, h = pictures[key].get_size()
        ET.SubElement(tile, 'image', {'width': str(w), 'height': str(h), 'source': f'furniture/{key}.png'})
    writer.text(ASSETS / 'furniture.tsx', _xml(root))
    return entries


def paint_all(write: bool) -> Writer:
    pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((1, 1))
    writer = Writer(write)
    floors = paint_floors(writer)
    furniture = paint_furniture(writer)
    data = {'variants': catalog.VARIANTS, 'tile': T, 'floors': floors, 'furniture': furniture}
    writer.text(ASSETS / 'catalog.json', json.dumps(data, indent=1, sort_keys=True) + '\n')
    return writer


def main(argv=None):
    os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')     # only when run as a script: the Sprite Manager has a window
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--write', action='store_true', help='write the files (else only say what would change)')
    args = parser.parse_args(argv)
    writer = paint_all(args.write)
    verb = 'Wrote' if args.write else 'Would write'
    for path in writer.changed:
        print(f'{verb} {path.relative_to(ROOT)}')
    if not writer.changed:
        print('Nothing changed.')


if __name__ == '__main__':
    main()
