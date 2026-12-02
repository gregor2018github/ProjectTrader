"""The interiors: the pieces rooms are made of, and the rooms (docs/interiors.md).

The pieces are listed in build_tools/Interior_Painter/catalog.py, painted by code there and written into
assets/interiors/ by its paint_interiors.py; a room is a Tiled map, assets/interiors/<room>/<room>.tmx,
whose pictures its build_room.py makes. This module only reads them for the Interiors area
(view_interiors.py), and runs those two tools from it.

A piece is made when it is there to use: a floor kind with its row in floors.png, a piece of furniture
with its picture, a wall style, wall decoration or partition with its painter (they are painted per room,
to its size). A piece listed but not made yet (no painter) is the work still to do.
"""

import contextlib
import json
import os
import sys
from pathlib import Path

import pygame

from theme import ROOT

PAINTER_DIR = ROOT / 'build_tools' / 'Interior_Painter'
if str(PAINTER_DIR) not in sys.path:
    sys.path.insert(0, str(PAINTER_DIR))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import catalog  # noqa: E402
import farmhouse_pieces as fp  # noqa: E402
from paint_kit import T  # noqa: E402

ASSETS = ROOT / 'assets' / 'interiors'
KINDS = catalog.KINDS
ROOMS = 'rooms'
#: Where on a short sample of wall each wall decoration is shown: its x is the wall's middle
DECO_Y = {'window_shuttered': 15, 'hole_straw': 20, 'shelf_pots': 30, 'herbs': 6, 'sickle': 26}


def game_catalog():
    path = ASSETS / 'catalog.json'
    if not path.is_file():
        return {'floors': {}, 'furniture': {}, 'variants': catalog.VARIANTS}
    return json.loads(path.read_text(encoding='utf-8'))


def is_made(piece, data=None):
    data = data or game_catalog()
    if piece.kind == 'floor':
        return piece.key in data.get('floors', {})
    if piece.kind == 'furniture':
        return (ASSETS / 'furniture' / f'{piece.key}.png').is_file()
    return not piece.planned


def tally():
    """[(kind title, made, listed)] over every kind of piece."""
    data = game_catalog()
    return [(title, sum(is_made(p, data) for p in catalog.of_kind(kind)), len(catalog.of_kind(kind)))
            for kind, title in KINDS]


def files():
    """Every picture painted into assets/interiors/, for the start page's "today"."""
    return [path for path in ASSETS.rglob('*.png')]


def rooms():
    """The rooms' names: the folders of assets/interiors/ holding a TMX of their own name."""
    return sorted(folder.name for folder in ASSETS.iterdir()
                  if folder.is_dir() and (folder / f'{folder.name}.tmx').is_file()) if ASSETS.is_dir() else []


_previews = {}


def preview(piece):
    """A picture of a made piece at its own pixels: a 4 x 4 patch of a floor kind's variants, a short wall,
    a wall decoration on a bit of wall, a piece of furniture, two tiles of a partition. None if not made."""
    if piece.key in _previews:
        return _previews[piece.key]
    picture = None
    if piece.kind == 'floor':
        data = game_catalog()
        sheet_path = ASSETS / 'floors.png'
        if piece.key in data.get('floors', {}) and sheet_path.is_file():
            sheet = pygame.image.load(str(sheet_path)).convert_alpha()
            row = data['floors'][piece.key]['row']
            tile = T
            picture = pygame.Surface((4 * tile, 4 * tile), pygame.SRCALPHA)
            by_place = data['floors'][piece.key].get('by_place')
            for i in range(16):
                variant = (i * 5 + i // 4) % data['variants']
                if by_place:                        # cut from one sheet: each tile by its place
                    variant = ((i // 4) % by_place[1]) * by_place[0] + (i % 4) % by_place[0]
                picture.blit(sheet, ((i % 4) * tile, (i // 4) * tile),
                             pygame.Rect(variant * tile, row * tile, tile, tile))
    elif piece.kind == 'furniture':
        path = ASSETS / 'furniture' / f'{piece.key}.png'
        if path.is_file():
            picture = pygame.image.load(str(path)).convert_alpha()
            glow = ASSETS / 'furniture' / f'{piece.key}_glow.png'
            entry = game_catalog()['furniture'].get(piece.key, {})
            if glow.is_file() and 'glow' in entry:
                picture = picture.copy()
                picture.blit(pygame.image.load(str(glow)).convert_alpha(), entry['glow']['at'])
    elif piece.planned:
        picture = None
    elif piece.kind == 'wall':
        picture = piece.painter(224, [4, 112, 220], seed='preview').surface
    elif piece.kind == 'wall_deco':
        wall = fp.wall_face(80, [4, 76], seed='preview')
        piece.painter(wall, piece.key, 40, DECO_Y.get(piece.key, 20), seed='preview')
        picture = wall.surface
    elif piece.kind == 'partition':
        picture = piece.painter(64)
    _previews[piece.key] = picture
    return picture


def footprint(piece):
    """A furniture's footprint in its picture (x, y, w, h), or None."""
    entry = game_catalog()['furniture'].get(piece.key)
    return tuple(entry['foot']) if entry else None


def forget_previews():
    _previews.clear()


@contextlib.contextmanager
def at_root():
    """The game's code reads its files relative to the game's folder."""
    old = os.getcwd()
    os.chdir(ROOT)
    try:
        yield
    finally:
        os.chdir(old)


def room_picture(name, night=False, scale=1.0):
    """The room as the game draws it, by day (noon) or by night, nobody in it."""
    import datetime
    from src.models.interior.interior_map import load_interior
    from src.ui.layout_modules.interior_view import room_picture as draw
    with at_root():
        interior = load_interior(name)
        moment = datetime.datetime(1450, 3, 1, 23 if night else 12, 0)
        return draw(interior, moment, scale)


def paint_pieces():
    """Paint every piece again into assets/interiors/ (paint_interiors.py --write); the files changed."""
    import paint_interiors
    forget_previews()
    return paint_interiors.paint_all(write=True).changed


def build(name):
    """Build a room's pictures again (build_room.py --write); the files changed."""
    import build_room
    return build_room.build(name, write=True).changed
