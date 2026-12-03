"""Build a room's pictures from its Tiled map (docs/interiors.md, 4.4).

    python build_tools/Interior_Painter/build_room.py farmhouse            # say what would change
    python build_tools/Interior_Painter/build_room.py farmhouse --write    # and write it

You draw the room in Tiled: the `Floor` rectangle on the `Room` layer, its floor kinds painted on the
`Floor` tile layer from the floors tileset (any variant), `Partition`s on `Room`, the furniture as tile
objects from the furniture collection, windows on `Windows` and what hangs on the back wall as points on
`Wall_Deco` (named after farmhouse_pieces.WALL_DECO's keys), the door's gap on `Exits`. This then:

- keeps each floor tile's kind and picks its variant afresh (seeded by the room and the tile), so the
  repeats do not show; floor tiles off the floor are cleared, and floor cells left empty get the map's
  `Floor_kind` (beaten earth if it has none);
- paints the back wall's face (`<room>/back_wall.png`, the floor's width by `Wall_height`): posts at its
  ends, at every partition and evenly between (kept clear of windows and what hangs there), the soot
  heaviest over the hearth and lightest over byre floor, then the windows and wall decorations;
- paints the walls' tops round the room with a gap at each exit (`<room>/wall_tops.png`, as big as the
  map), each partition to its length (`<room>/partition_<id>.png`), each exit's sill
  (`<room>/threshold_<id>.png`) and each shuttered window's shutters shut (`<room>/shutters_<id>.png`, drawn
  over the wall while the player has them shut).

A room whose map property `Wall_style` is `plaster_timber` (the inns, griffin_pieces.py) gets that wall
instead: limewashed plaster between oak posts over a wainscot, its features the `Wall_Deco` objects named
`chimney`, `sconce` (a point at its candle's flame, `Candle` true), `hatch`, `shelves`, `slate` (a
rectangle round its frame, `Use` `menu`), `stair` and `post` (where the posts stand, else placed as for
the Farmhouse), and the windows on `Windows` (`window_leaded`); upstairs also `flue` (the chimney stack
passing through) and `pegs` (a peg rail, at its point). Its sills are flagstones, its `Partition`s inner
walls cut low (`<room>/partition_<id>.png`, griffin_guest_pieces.inner_wall) and its `Door`s get pictures
shut and open (`<room>/door_<id>_shut.png`, `_open.png`): a plank door in an inner wall, an iron-studded
door with a step before it in the back wall, and in the front wall a sill on the floor and the leaf seen
from above in the wall's top. A floor kind cut
from one sheet by place (catalog.json's `by_place`, the flagstones) takes its variant from the tile's
place, not by chance, and wherever stone meets boards a strip of darker oak is painted into
`<room>/edging.png` (griffin_pieces.edging), which the game lays over the floor's tiles.

A room whose `Wall_style` is `stone` (the church, church_pieces.py, docs/interior_church.md) gets a
limewashed stone wall with red ochre lines and a painted hanging, its features the `Wall_Deco` objects
named as church_pieces.FEATURES (`east_window` and `reredos` rectangles, the others points, `lamp` at the
sanctuary lamp's flame with `Lamp` true); its walls' tops are thick stone cut from above (`Wall_thickness`
px, church_pieces.SIDE if not given), the side walls with an embrasure for each window on `Windows` that
has a `Wall` (`left` or `right`) and its `Glass` colours; the panes of every window go into
`<room>/glass.png`, as big as the map, which the game draws after the light, and with Our Lady or the
reredos on the wall a second face with them veiled for Lent (`<room>/back_wall_lent.png`). A `Partition` running
across is a low stone wall. Over the floor's tiles it lays (`<room>/edging.png`, `stone_floor_overlay`)
the aisle's whole run of slabs over the `church_aisle` tiles, an oak kerb round each patch of boards (the
pews' platforms) and the steps: `Step` rectangles on `Room`, a riser as tall as the rectangle, or with
`Platform` true a platform of smooth slabs (the altar's predella) with its riser along its foot.

Painting is deterministic; files are only written when they change (what they replace is kept, as by
paint_interiors.py). Run it again after changing the room in Tiled, with Tiled closed or the map reloaded
after.
"""

import argparse
import json
import math
import os
import sys
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

import pygame

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import catalog  # noqa: E402
import church_pieces as cp  # noqa: E402
import griffin_guest_pieces as gg  # noqa: E402
import farmhouse_pieces as fp  # noqa: E402
import griffin_pieces as gp  # noqa: E402
from paint_kit import T, Canvas  # noqa: E402
from paint_interiors import ASSETS, ROOT, Writer  # noqa: E402

PANEL_MAX = 130          # a panel of wall between posts is at most this wide, px
POST_CLEAR = 6           # px a post keeps from a window or what hangs on the wall


class Room:
    """A room's TMX, read with ElementTree so it can be written back as it was."""

    def __init__(self, name: str):
        self.name = name
        self.path = ASSETS / name / f'{name}.tmx'
        self.tree = ET.parse(self.path)
        self.root = self.tree.getroot()
        self.width = int(self.root.get('width'))
        self.height = int(self.root.get('height'))
        self.props = {p.get('name'): p.get('value') for p in self.root.findall('./properties/property')}
        self.wall_height = int(self.props.get('Wall_height', fp.WALL_H))
        self.catalog = json.loads((ASSETS / 'catalog.json').read_text(encoding='utf-8'))
        self.firstgid = {}
        for tileset in self.root.findall('tileset'):
            self.firstgid[Path(tileset.get('source', '')).stem] = int(tileset.get('firstgid'))
        self.floor = None
        for obj in self.objects('Room'):
            if obj.get('name') == 'Floor':
                self.floor = _rect(obj)
        if self.floor is None:
            raise SystemExit(f'{self.path}: no Floor rectangle on the Room layer')

    def objects(self, layer: str):
        for group in self.root.findall('objectgroup'):
            if group.get('name') == layer:
                yield from group.findall('object')

    def furniture(self):
        """(catalog key, sprite's top-left, its size) of each tile object on the Furniture layer."""
        first = self.firstgid.get('furniture')
        ids = {}
        if first is not None:
            for tile in ET.parse(ASSETS / 'furniture.tsx').getroot().iter('tile'):
                ids[int(tile.get('id'))] = Path(tile.find('image').get('source')).stem
        for obj in self.objects('Furniture'):
            gid = int(obj.get('gid', 0)) & 0x1FFFFFFF
            key = ids.get(gid - first) if first is not None and gid else None
            if key is None or key not in self.catalog['furniture']:
                continue
            w, h = self.catalog['furniture'][key]['size']
            yield key, (round(float(obj.get('x'))), round(float(obj.get('y'))) - h), (w, h)

    # --- the floor's tiles ---

    def floor_layer(self):
        for layer in self.root.findall('layer'):
            if layer.get('name') == 'Floor':
                return layer
        return None

    def relay_floor(self) -> list:
        """Every floor tile's kind kept and its variant picked afresh. Returns the kinds, by (col, row)."""
        layer = self.floor_layer()
        if layer is None:
            raise SystemExit(f'{self.path}: no Floor tile layer')
        data = layer.find('data')
        cells = [int(v) for v in data.text.replace('\n', '').split(',') if v.strip()]
        first = self.firstgid.get('floors', 1)
        rows = {kind: entry['row'] for kind, entry in self.catalog['floors'].items()}
        kind_of_row = {row: kind for kind, row in rows.items()}
        default = self.props.get('Floor_kind', 'earth')
        variants = self.catalog['variants']
        by_place = {kind: entry['by_place'] for kind, entry in self.catalog['floors'].items() if 'by_place' in entry}
        kinds = {}
        for row in range(self.height):
            for col in range(self.width):
                index = row * self.width + col
                cx, cy = col * T + T // 2, row * T + T // 2
                if not self.floor.collidepoint(cx, cy):
                    cells[index] = 0
                    continue
                local = (cells[index] & 0x1FFFFFFF) - first
                kind = kind_of_row.get(local // variants if local >= 0 else -1, default)
                if kind in by_place:                  # cut from one repeating sheet: the tile's place
                    w, h = by_place[kind]
                    variant = (row % h) * w + col % w
                else:
                    variant = zlib.crc32(f'{self.name}/{col}/{row}'.encode()) % variants
                cells[index] = first + rows[kind] * variants + variant
                kinds[(col, row)] = kind
        lines = [','.join(str(v) for v in cells[r * self.width:(r + 1) * self.width]) for r in range(self.height)]
        data.text = '\n' + ',\n'.join(lines) + '\n'
        return kinds

    def text(self) -> str:
        ET.indent(self.root, space=' ')
        return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(self.root, encoding='unicode') + '\n'


def _rect(obj) -> pygame.Rect:
    return pygame.Rect(round(float(obj.get('x'))), round(float(obj.get('y'))),
                       round(float(obj.get('width', 0))), round(float(obj.get('height', 0))))


def _props(obj) -> dict:
    return {p.get('name'): p.get('value') for p in obj.findall('./properties/property')}


def place_posts(width: int, fixed, keep_clear) -> list:
    """Post centres along a wall `width` wide: the `fixed` ones, and more evenly between them so no panel
    is wider than PANEL_MAX, each moved off the spans in `keep_clear` (x0, x1)."""
    fixed = sorted(set([4, width - 4] + [round(x) for x in fixed]))
    posts = list(fixed)
    for a, b in zip(fixed, fixed[1:]):
        panels = math.ceil((b - a) / PANEL_MAX)
        for i in range(1, panels):
            x = a + (b - a) * i / panels
            for x0, x1 in keep_clear:
                if x0 - POST_CLEAR - 4 < x < x1 + POST_CLEAR + 4:
                    left, right = x0 - POST_CLEAR - 4, x1 + POST_CLEAR + 4
                    x = left if abs(x - left) <= abs(x - right) and left > a + 20 else right
            if a + 20 < x < b - 20:
                posts.append(round(x))
    return sorted(posts)


def build(name: str, write: bool) -> Writer:
    pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((1, 1))
    room = Room(name)
    writer = Writer(write)
    floor, wall_h = room.floor, room.wall_height
    wall_top = floor.top - wall_h
    out = ASSETS / name

    kinds = room.relay_floor()
    writer.text(room.path, room.text())
    style = room.props.get('Wall_style', 'wattle_daub')
    if style == 'plaster_timber':
        return _build_plaster_timber(room, kinds, writer)
    if style == 'stone':
        return _build_stone(room, kinds, writer)

    # The back wall: posts, soot, then what is cut into it and hung on it
    partitions = [obj for obj in room.objects('Room') if (obj.get('type') or obj.get('class')) == 'Partition']
    decos = []
    for obj in room.objects('Windows'):
        r = _rect(obj)
        key = _props(obj).get('Kind') or obj.get('name') or 'window_shuttered'
        decos.append((key, r.centerx - floor.left, r.top - wall_top, (r.left - floor.left, r.right - floor.left)))
    for obj in room.objects('Wall_Deco'):
        x, y = round(float(obj.get('x'))) - floor.left, round(float(obj.get('y'))) - wall_top
        span = {'shelf_pots': (x - 34, x + 34), 'herbs': (x - 4, x + 29), 'sickle': (x - 2, x + 14)}
        decos.append((obj.get('name'), x, y, span.get(obj.get('name'), (x - 8, x + 8))))
    hearth_x = None
    for key, (sx, sy), (w, h) in room.furniture():
        entry = room.catalog['furniture'][key]
        if entry['use'] == 'hearth':
            fx, fy, fw, fh = entry['foot']
            hearth_x = sx + fx + fw // 2 - floor.left
    byre = [col * T - floor.left for (col, _), kind in kinds.items() if kind == 'byre']
    posts = place_posts(floor.w, [_rect(p).centerx - floor.left for p in partitions],
                        [d[3] for d in decos])
    face = fp.wall_face(floor.w, posts, min(byre) if byre else None, hearth_x, seed=name)
    for key, x, y, _ in decos:
        fp.paint_wall_deco(face, key, x, y, seed=name)
    writer.picture(out / 'back_wall.png', face.surface)

    # The walls' tops round the room, a gap at each exit
    exits = sorted(_rect(obj) for obj in room.objects('Exits'))
    tops = pygame.Surface((room.width * T, room.height * T), pygame.SRCALPHA)
    cap = fp.CAP
    left, right, top = floor.left - cap, floor.right + cap, wall_top - cap
    tops.blit(fp.beam_top(right - left, 'h'), (left, top))
    for x in (left, floor.right):
        tops.blit(fp.beam_top(floor.bottom + cap - top, 'v'), (x, top))
    x = left
    post = fp.door_post_top()
    for gap in exits:
        if gap.left - x > 0:
            tops.blit(fp.beam_top(gap.left - x, 'h'), (x, floor.bottom))
        x = gap.right
    if right - x > 0:
        tops.blit(fp.beam_top(right - x, 'h'), (x, floor.bottom))
    for gap in exits:
        tops.blit(post, (gap.left - post.get_width() + 3, floor.bottom - 2))
        tops.blit(post, (gap.right - 3, floor.bottom - 2))
    writer.picture(out / 'wall_tops.png', tops)

    for obj in partitions:
        writer.picture(out / f"partition_{obj.get('id')}.png", fp.hurdle(_rect(obj).h))
    for obj in room.objects('Windows'):                  # the shutters shut, drawn over the wall when they are
        key = _props(obj).get('Kind') or obj.get('name') or 'window_shuttered'
        if key == 'window_shuttered':
            r = _rect(obj)
            writer.picture(out / f"shutters_{obj.get('id')}.png", fp.closed_shutters(r.w, r.h))
    for obj in room.objects('Exits'):
        writer.picture(out / f"threshold_{obj.get('id')}.png", fp.threshold(_rect(obj).w))
    return writer


def _build_plaster_timber(room: Room, kinds: dict, writer: Writer) -> Writer:
    """An inn's room (griffin_pieces.py): the plaster and timber wall with its features, the floor's
    edging where stone meets boards, the walls' tops and flagstone sills."""
    floor, wall_h = room.floor, room.wall_height
    wall_top = floor.top - wall_h
    out = ASSETS / room.name
    features, posts = [], []
    for obj in room.objects('Windows'):
        features.append(('window', _rect(obj).left - floor.left))
    for obj in room.objects('Wall_Deco'):
        name, r = obj.get('name'), _rect(obj)
        x, y = r.left - floor.left, r.top - wall_top
        if name == 'post':
            posts.append(x)
        elif name == 'glow':                         # only light (the kitchen's through the hatch): nothing painted
            continue
        elif name == 'sconce':                       # the point is the flame: the bracket sits under it
            features.append(('sconce', x - 5, y + 3))
        elif name == 'slate':                        # the rectangle is the slate's frame
            features.append(('slate', x + 2))
        elif name == 'pegs':
            features.append(('pegs', x, y))
        elif name:
            features.append((name, x))
    if not posts:
        posts = place_posts(floor.w, [], [(x - 4, x + 40) for _, x, *rest in features])
    face, _ = gp.back_wall(floor.w, sorted(posts), features, height=wall_h)
    writer.picture(out / 'back_wall.png', face)
    writer.picture(out / 'edging.png', gp.edging((room.width * T, room.height * T), kinds))
    doors = [obj for obj in room.objects('Room') if (obj.get('type') or obj.get('class')) == 'Door']
    front_doors = [_rect(obj) for obj in doors if _rect(obj).bottom == floor.bottom]
    _write_wall_tops(room, writer, front_doors)
    for obj in room.objects('Exits'):
        writer.picture(out / f"threshold_{obj.get('id')}.png", gp.threshold(_rect(obj).w))
    for obj in room.objects('Room'):                 # the inner walls cut low, and the doors in them
        kind, r, oid = obj.get('type') or obj.get('class'), _rect(obj), obj.get('id')
        if kind == 'Partition':
            height = int(float(_props(obj).get('Height', gg.WALL_CUT)))
            writer.picture(out / f"partition_{oid}.png", gg.inner_wall(r.w, r.h, height))
        elif kind == 'Door':
            if r.top == floor.top:                   # in the back wall: a door on its face, a step before it
                shut = opened = gg.studded_door(r.w, step=r.h)
            elif r.bottom == floor.bottom:           # in the front wall: its top is in the wall's top
                shut = opened = gg.balcony_sill(r.w, r.h)
            else:
                shut, opened = gg.door_leaf(r.w, r.h, False), gg.door_leaf(r.w, r.h, True)
            writer.picture(out / f"door_{oid}_shut.png", shut)
            writer.picture(out / f"door_{oid}_open.png", opened)
    return writer


def _build_stone(room: Room, kinds: dict, writer: Writer) -> Writer:
    """A church (church_pieces.py): the limewashed stone wall with its features, thick stone walls cut from
    above with the side windows' embrasures, the glass of every window, low stone partitions and sills."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from src.models.interior.stained_glass import glass_colours
    floor, wall_h = room.floor, room.wall_height
    wall_top = floor.top - wall_h
    out = ASSETS / room.name
    features = []
    for obj in room.objects('Wall_Deco'):
        name, r = obj.get('name'), _rect(obj)
        if name in cp.FEATURES:
            features.append((name, r.left - floor.left, r.top - wall_top, r.w, r.h))
        elif name:
            print(f'{room.name}: Wall_Deco {name!r} is not one of the stone wall features, {cp.FEATURES}')
    face, glass, _ = cp.back_wall(floor.w, wall_h, features)
    writer.picture(out / 'back_wall.png', face)
    if any(name in ('lady', 'reredos') for name, *_ in features):        # in Lent, with its statue and reredos veiled
        writer.picture(out / 'back_wall_lent.png', cp.back_wall(floor.w, wall_h, features, veiled=True)[0])
    room_glass = pygame.Surface((room.width * T, room.height * T), pygame.SRCALPHA)
    room_glass.blit(glass, (floor.left, wall_top))

    thick = int(room.props.get('Wall_thickness', cp.SIDE))
    top = wall_top - cp.TOP_CAP
    length = floor.bottom + cp.FRONT - top
    tops = pygame.Surface((room.width * T, room.height * T), pygame.SRCALPHA)
    cut, _ = cp.wall_cut(floor.w + 2 * thick, cp.TOP_CAP, 'h', 'bottom', seed=f'{room.name}-east')
    tops.blit(cut, (floor.left - thick, top))
    for side, x in (('left', floor.left - thick), ('right', floor.right)):
        windows = []
        for obj in room.objects('Windows'):
            p = _props(obj)
            if (p.get('Wall') or '').strip().lower() == side:
                r = _rect(obj)
                windows.append((r.centery - top, r.h, glass_colours(p.get('Glass', ''))))
        cut, panes = cp.wall_cut(length, thick, 'v', 'right' if side == 'left' else 'left', windows,
                                 seed=f'{room.name}-{side}')
        for gap in _side_exits(room, side):            # a door through it: the wall cut open there
            cut.fill((0, 0, 0, 0), pygame.Rect(0, gap.top - top, thick, gap.h))
        tops.blit(cut, (x, top))
        room_glass.blit(panes, (x, top))
    x = floor.left - thick
    for gap in sorted(_rect(obj) for obj in room.objects('Exits') if _exit_wall(obj) == 'front') + [None]:
        end = gap.left if gap is not None else floor.right + thick
        if end - x > 0:
            cut, _ = cp.wall_cut(end - x, cp.FRONT, 'h', 'top', seed=f'{room.name}-west-{x}')
            tops.blit(cut, (x, floor.bottom))
        if gap is not None:
            x = gap.right
    writer.picture(out / 'wall_tops.png', tops)
    writer.picture(out / 'glass.png', room_glass)
    writer.picture(out / 'edging.png', stone_floor_overlay(room, kinds))

    for obj in room.objects('Room'):
        if (obj.get('type') or obj.get('class')) == 'Partition':
            r = _rect(obj)
            if r.w >= r.h:
                writer.picture(out / f"partition_{obj.get('id')}.png", cp.low_wall(r.w))
            else:
                print(f'{room.name}: partition {obj.get("id")} runs down the room; a stone one only runs across')
    for obj in room.objects('Exits'):
        wall, r = _exit_wall(obj), _rect(obj)
        if wall == 'front':
            sill = gp.threshold(r.w)
        else:                                          # the sill along the wall, the flags beyond it outwards
            sill = pygame.transform.rotate(gp.threshold(r.h), 90 if wall == 'right' else -90)
            sill = sill.subsurface(pygame.Rect(0 if wall == 'right' else sill.get_width() - r.w, 0,
                                               min(r.w, sill.get_width()), r.h)).copy()
        writer.picture(out / f"threshold_{obj.get('id')}.png", sill)
    return writer


def _exit_wall(obj) -> str:
    """The wall an `Exits` rectangle's gap is in: 'front', or 'left' / 'right' (its `Wall`)."""
    return (str(_props(obj).get('Wall', '')).strip().lower() or 'front')


def _side_exits(room: Room, side: str) -> list:
    """The rectangles of the exits through the side wall `side`."""
    return [_rect(obj) for obj in room.objects('Exits') if _exit_wall(obj) == side]


def _components(kinds: dict, kind: str) -> list:
    """The bounding rectangles, in tiles, of each patch of the floor laid in `kind` (its tiles touching side by side)."""
    left = {cell for cell, k in kinds.items() if k == kind}
    found = []
    while left:
        stack = [left.pop()]
        cells = []
        while stack:
            col, row = stack.pop()
            cells.append((col, row))
            for nb in ((col + 1, row), (col - 1, row), (col, row + 1), (col, row - 1)):
                if nb in left:
                    left.remove(nb)
                    stack.append(nb)
        cols = [c for c, _ in cells]
        rows = [r for _, r in cells]
        found.append(pygame.Rect(min(cols), min(rows), max(cols) - min(cols) + 1, max(rows) - min(rows) + 1))
    return sorted(found, key=lambda r: (r.y, r.x))


def stone_floor_overlay(room: Room, kinds: dict) -> pygame.Surface:
    """What a church lays over its floor's tiles, as big as the map (the game draws it as the `edging`): the
    aisle's whole run of slabs over each patch of `church_aisle`, the oak kerb round each patch of boards (the
    pews' platforms), and each `Step` rectangle on the `Room` layer: a riser as tall as the rectangle (the
    step's front face at its bottom edge, the higher floor above it), or with `Platform` true a platform of
    smooth slabs (the altar's predella) filling it, its riser along its foot."""
    overlay = pygame.Surface((room.width * T, room.height * T), pygame.SRCALPHA)
    for r in _components(kinds, 'church_aisle'):
        overlay.blit(cp.aisle(r.w * T, r.h * T), (r.x * T, r.y * T))
    for kind in ('boards', 'boards_worn'):
        for r in _components(kinds, kind):
            overlay.blit(cp.platform_edge(r.w * T, r.h * T), (r.x * T, r.y * T))
    for obj in room.objects('Room'):
        if (obj.get('type') or obj.get('class')) != 'Step':
            continue
        r = _rect(obj)
        if str(_props(obj).get('Platform', '')).lower() == 'true':
            overlay.blit(cp.predella(r.w, r.h - cp.RISER), r.topleft)
            overlay.blit(cp.riser(r.w, cp.PREDELLA_STONE), (r.x, r.bottom - cp.RISER))
        else:
            overlay.blit(cp.riser(r.w, height=r.h), r.topleft)
    return overlay


def _write_wall_tops(room: Room, writer: Writer, front_doors=()) -> None:
    """The walls' tops round the room, a gap at each exit; a door in the front wall (`front_doors`, its
    rectangles on the floor) seen from above in it (griffin_guest_pieces.balcony_door_top)."""
    floor = room.floor
    wall_top = floor.top - room.wall_height
    exits = sorted(_rect(obj) for obj in room.objects('Exits'))
    tops = pygame.Surface((room.width * T, room.height * T), pygame.SRCALPHA)
    cap = fp.CAP
    left, right, top = floor.left - cap, floor.right + cap, wall_top - cap
    tops.blit(fp.beam_top(right - left, 'h'), (left, top))
    for x in (left, floor.right):
        tops.blit(fp.beam_top(floor.bottom + cap - top, 'v'), (x, top))
    x = left
    post = fp.door_post_top()
    for gap in exits:
        if gap.left - x > 0:
            tops.blit(fp.beam_top(gap.left - x, 'h'), (x, floor.bottom))
        x = gap.right
    if right - x > 0:
        tops.blit(fp.beam_top(right - x, 'h'), (x, floor.bottom))
    for gap in exits:
        tops.blit(post, (gap.left - post.get_width() + 3, floor.bottom - 2))
        tops.blit(post, (gap.right - 3, floor.bottom - 2))
    for door in front_doors:
        tops.blit(gg.balcony_door_top(door.w, cap), (door.left, floor.bottom))
    writer.picture(ASSETS / room.name / 'wall_tops.png', tops)


def main(argv=None):
    os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')     # only when run as a script: the Sprite Manager has a window
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('room', help='the room, a folder of assets/interiors/')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(argv)
    writer = build(args.room, args.write)
    verb = 'Wrote' if args.write else 'Would write'
    for path in writer.changed:
        print(f'{verb} {path.relative_to(ROOT)}')
    if not writer.changed:
        print('Nothing changed.')


if __name__ == '__main__':
    main()
