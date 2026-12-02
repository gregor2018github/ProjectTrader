"""The Grey Griffin Inn's floors as Tiled maps (docs/interior_grey_griffin.md, G1).

    python build_tools/Interior_Painter/griffin_rooms.py            # say what it would write
    python build_tools/Interior_Painter/griffin_rooms.py --write

writes assets/interiors/grey_griffin/grey_griffin.tmx (the taproom, the ground floor, its door leading out
through the town map's door point 425) and grey_griffin_rooms/grey_griffin_rooms.tmx (the guest rooms,
the first floor), laid out by the design, and the stair between the two floors on each one's `Stairs`
layer. The taproom is furnished with the painted pieces (griffin_pieces.py, in the furniture collection:
run paint_interiors.py --write first), each placed where the look test (griffin_look_test.py) has it, its
floor's kinds laid as the look test lays them, the back wall's features on `Wall_Deco` and the innkeeper on
`Figures`; then run build_room.py grey_griffin --write for its pictures. The guest rooms are still plain
rectangles with their heights (drawn as boxes until G3 paints them), the inner walls cut low as
`Partition`s with `Door`s in their gaps. The top floor is not built: the first floor has only
its locked door (decision 2 of the doc: the private rooms above are not built).

Running it again writes the same files. It replaces them whole, so lay a room out here, not in Tiled,
until G2 turns the rectangles into painted pieces.
"""

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import json  # noqa: E402

from paint_interiors import ASSETS, TILED_VERSION, _properties, _xml, existing_furniture_ids  # noqa: E402
from paint_kit import T  # noqa: E402

FURNITURE_FIRSTGID = 1001
INNKEEPER = 'commons_rupert'  # a townsman stands in for the innkeeper until he has a figure of his own

CAP = 10
GROUND, ROOMS = 'grey_griffin', 'grey_griffin_rooms'
OUTSIDE_DOOR = 425            # the inn's door point on Map1.tmx's Doors layer
FLOOR_W, FLOOR_D = 16, 9


class Room:
    """A floor's TMX, built object by object; x and y in floor tiles go through fx and fy."""

    def __init__(self, name, display, wall_height, style=None, floor_kind=None):
        self.name = name
        self.wall_tiles = -(-(wall_height + CAP) // T)
        self.top = self.wall_tiles * T
        self.map_w, self.map_h = FLOOR_W + 2, FLOOR_D + self.wall_tiles + 2
        self.root = ET.Element('map', {'version': TILED_VERSION[0], 'tiledversion': TILED_VERSION[1],
                                       'orientation': 'orthogonal', 'renderorder': 'right-down',
                                       'width': str(self.map_w), 'height': str(self.map_h),
                                       'tilewidth': str(T), 'tileheight': str(T), 'infinite': '0',
                                       'nextlayerid': '10', 'nextobjectid': '1'})
        props = {'Display_name': display, 'Building': GROUND, 'Wall_height': wall_height}
        if style:
            props['Wall_style'] = style
        if floor_kind:
            props['Floor_kind'] = floor_kind
        _properties(self.root, props)
        self.wall_height = wall_height
        ET.SubElement(self.root, 'tileset', {'firstgid': '1', 'source': '../floors.tsx'})
        ET.SubElement(self.root, 'tileset', {'firstgid': '1001', 'source': '../furniture.tsx'})
        layer = ET.SubElement(self.root, 'layer', {'id': '1', 'name': 'Floor', 'width': str(self.map_w),
                                                   'height': str(self.map_h)})
        self.floor_data = ET.SubElement(layer, 'data', {'encoding': 'csv'})
        self.floor_data.text = (
            '\n' + ',\n'.join(','.join('0' for _ in range(self.map_w)) for _ in range(self.map_h)) + '\n')
        self.groups = {}
        for i, group in enumerate(('Room', 'Furniture', 'Windows', 'Wall_Deco', 'Exits', 'Entry', 'Stairs',
                                   'Figures'), 2):
            self.groups[group] = ET.SubElement(self.root, 'objectgroup', {'id': str(i), 'name': group})
        self.next_id = 1
        self.add('Room', 'Floor', T, self.top, FLOOR_W * T, FLOOR_D * T)

    def fx(self, col):
        return T + col * T

    def fy(self, row):
        return self.top + row * T

    def add(self, group, name, x, y, w=None, h=None, type_=None, **props):
        attrs = {'id': str(self.next_id), 'name': name, 'x': str(x), 'y': str(y)}
        if type_:
            attrs['type'] = type_
        if w is not None:
            attrs['width'], attrs['height'] = str(w), str(h)
        obj = ET.SubElement(self.groups[group], 'object', attrs)
        if props:
            _properties(obj, props)
        if w is None:
            ET.SubElement(obj, 'point')
        self.next_id += 1
        self.root.set('nextobjectid', str(self.next_id))
        return obj

    def piece(self, name, x, y, w, h, height, use='', flat=False, solid=True):
        props = {'Height': height}
        if use:
            props['Use'] = use
        if flat:
            props['Flat'] = True
        if not solid:
            props['Solid'] = False
        self.add('Furniture', name, x, y, w, h, **props)

    def tile(self, key, left, top, name=None):
        """A painted piece of the furniture collection, its picture's top-left at (left, top)."""
        catalog = _catalog()
        w, h = catalog['furniture'][key]['size']
        gid = FURNITURE_FIRSTGID + _furniture_ids()[key]
        obj = self.add('Furniture', name or catalog['furniture'][key]['title'], round(left), round(top) + h, w, h)
        obj.set('gid', str(gid))
        obj[:] = [child for child in obj if child.tag != 'point']

    def lay_floor(self, kind_at):
        """The floor's kinds, `kind_at(col, row)` for each of its tiles (build_room.py picks the variants)."""
        rows = {kind: entry['row'] for kind, entry in _catalog()['floors'].items()}
        variants = _catalog()['variants']
        cells = [[0] * self.map_w for _ in range(self.map_h)]
        for row in range(FLOOR_D):
            for col in range(FLOOR_W):
                cells[self.top // T + row][1 + col] = 1 + rows[kind_at(col, row)] * variants
        self.floor_data.text = '\n' + ',\n'.join(','.join(str(v) for v in line) for line in cells) + '\n'

    def wall(self, x, y, w, h):
        """An inner wall cut low: a sill beam and the plaster's cut edge, 12 px high."""
        self.add('Room', 'Wall', x, y, w, h, 'Partition', Height=12)

    def door(self, name, x, y, w, h, lock, says=''):
        props = {'Lock': lock}
        if says:
            props['Says'] = says
        self.add('Room', name, x, y, w, h, 'Door', **props)

    def xml(self):
        return _xml(self.root)


def taproom() -> Room:
    from griffin_look_test import floor_kind
    from paint_kit import Noise
    import griffin_pieces as gp
    r = Room(GROUND, 'The Grey Griffin Inn', gp.WALL_H, style='plaster_timber', floor_kind='boards')
    fx, fy = r.fx, r.fy
    left, wall_top = T, r.top - gp.WALL_H
    size = {key: entry['size'] for key, entry in _catalog()['furniture'].items()}
    wear, dust = Noise('griffin-wear', 16, 4), Noise('griffin-dust', 16, 4)
    kinds = {'flags': 'flagstones', 'worn': 'boards_worn', 'sawdust': 'boards_sawdust', 'boards': 'boards'}
    r.lay_floor(lambda col, row: kinds[floor_kind(col, row, wear, dust)])
    # the back wall: its posts, the chimney breast, the windows, the hatch, shelves, slate and the stairwell
    for x in (4, 58, 246, 384):
        r.add('Wall_Deco', 'post', left + x, wall_top + 40)
    r.add('Wall_Deco', 'chimney', left + 64, wall_top + 40)
    for x in (248, 388):                              # each sconce's point is its candle's flame
        r.add('Wall_Deco', 'sconce', left + x + 5, wall_top + 27, Candle=True)
    r.add('Wall_Deco', 'hatch', left + 258, wall_top + 26)
    r.add('Wall_Deco', 'shelves', left + 318, wall_top + 12)
    r.add('Wall_Deco', 'slate', left + 328, wall_top + 31, 38, 29, Use='menu')
    r.add('Wall_Deco', 'stair', left + 384, wall_top)
    for x in (19, 199):
        r.add('Windows', 'window_leaded', left + x, wall_top + 10, 26, 32)
    # by the fire: the hearth before the chimney breast's opening, the elk hide, the firewood, the settle
    r.tile('griffin_hearth', left + 64 + 18 - 1, fy(0) - gp.HEARTH_BACK - 1)
    fire_x = left + 64 + 18 + gp.HEARTH_W // 2 + 4
    r.tile('elk_hide', fire_x - size['elk_hide'][0] // 2, fy(0) + 10)
    r.tile('firewood', fx(0) + 2, fy(0) + 8)
    r.tile('griffin_settle', fx(1) + 22, fy(2) + 28 - size['griffin_settle'][1])
    # the counter, turning up to the wall at both ends, the casks behind it
    foot = fy(2) + 28
    r.tile('griffin_casks', fx(8) + 22, fy(0) + 14 - size['griffin_casks'][1])
    r.tile('griffin_counter', fx(7) + 2, foot - size['griffin_counter'][1])
    for x in (fx(7) + 2, fx(11) + 10):
        r.tile('griffin_counter_end', x, fy(0) - 1 - gp.COUNTER_HEIGHT)
    r.add('Figures', 'Innkeeper', fx(9) + 20, fy(0) + 52, Sprite=INNKEEPER, Facing='front', Use='counter')
    # the stair, rising east along the back wall; walking up into its foot climbs it
    r.tile('griffin_stair', fx(12) - 1, fy(0) + gp.STAIR_DEPTH - size['griffin_stair'][1] + 1)
    r.add('Stairs', 'Up', fx(12), fy(0) + 28, 48, 20, To=ROOMS, Arrive='From_below', Way='up')
    # the long tables and their benches
    for col, table, bench in ((1, 'griffin_table_ale', 'griffin_bench_long'),
                              (7, 'griffin_table_meal', 'griffin_bench')):
        tfoot = fy(5) + 30
        tx, ty = fx(col) + 4, tfoot - size[table][1]
        r.tile(bench, tx + 5, ty + 2)
        r.tile(table, tx, ty)
        r.tile(bench, tx + 5, tfoot + 4)
    # the round table with its merels board, and the table for two
    rfoot = fy(5) + 26
    rx, ry = fx(12) + 20, rfoot - size['griffin_round_table'][1]
    r.tile('griffin_stool', rx - 14, ry + 10)
    r.tile('griffin_stool', rx + size['griffin_round_table'][0] - 4, ry + 8)
    r.tile('griffin_round_table', rx, ry)
    r.tile('griffin_stool', rx + 20, rfoot + 2)
    sfoot = fy(8) + 24
    sx, sy = fx(14) + 14, sfoot - size['griffin_small_table'][1]
    r.tile('griffin_stool', sx - 16, sy + 22)
    r.tile('griffin_small_table', sx, sy)
    r.tile('griffin_empties', fx(0) + 4, fy(8) + 28 - size['griffin_empties'][1])
    # the way out, and where the player stands on coming in or down the stair
    r.add('Exits', 'Door', fx(7) + 10, fy(FLOOR_D), 44, T, Outside_door=OUTSIDE_DOOR)
    r.add('Entry', 'Entry', fx(7) + 32, fy(8) + 18, Facing='back')
    r.add('Entry', 'From_above', fx(12) + 24, fy(1) + 30, Facing='front')
    return r


_catalog_cache = None


def _catalog():
    global _catalog_cache
    if _catalog_cache is None:
        _catalog_cache = json.loads((ASSETS / 'catalog.json').read_text(encoding='utf-8'))
    return _catalog_cache


def _furniture_ids():
    return existing_furniture_ids()


def guest_rooms() -> Room:
    r = Room(ROOMS, 'The Grey Griffin: Guest Rooms', 80)
    fx, fy = r.fx, r.fy
    wall_top = r.top - 80
    gap = 40
    # the stair's head: the hole with its railing, the top step at its east end
    r.piece('Stairwell', fx(12), fy(0), 80, 28, 18)
    r.add('Stairs', 'Down', fx(14) + 16, fy(0), 48, 30, To=GROUND, Arrive='From_above', Way='down')
    r.add('Entry', 'From_below', fx(15), fy(1) + 24, Facing='front')
    # the way up to the top floor: a locked door in the back wall
    r.door('Door to the stair up', fx(11) - 4, fy(0), gap, 8, 'private')
    # the three rooms at the back (cols 0-3, 4-7, 8-10), their doors onto the corridor (rows 4-5)
    y = fy(4) - 6
    x = fx(0)
    for door_col, name, lock in ((1, 'Room I', 'occupied'), (5, 'Your Room', 'booked_room'),
                                 (9, 'Room III', 'occupied')):
        r.wall(x, y, fx(door_col) - x, 6)
        r.door(name, fx(door_col), y, gap, 6, lock)
        x = fx(door_col) + gap
    r.wall(x, y, fx(11) - x, 6)
    for col in (4, 8, 11):
        r.wall(fx(col) - 3, fy(0), 6, fy(4) - 6 - fy(0))
    # the two rooms at the front (cols 0-5 and 10-15) and the landing between them
    y = fy(6)
    r.wall(fx(0), y, fx(2) - fx(0), 6)
    r.door('Room IV', fx(2), y, gap, 6, 'occupied', says='The common room. Snoring comes through the door.')
    r.wall(fx(2) + gap, y, fx(6) - fx(2) - gap, 6)
    r.wall(fx(10), y, fx(12) - fx(10), 6)
    r.door('Room V', fx(12), y, gap, 6, 'occupied')
    r.wall(fx(12) + gap, y, fx(16) - fx(12) - gap, 6)
    for col in (6, 10):
        r.wall(fx(col) - 3, y + 6, 6, fy(FLOOR_D) - y - 6)
    # Room I, the warm one with the chimney breast: a bed, a chest and a merchant's bale
    r.piece('Bed', fx(0) + 6, fy(0) + 8, 44, 64, 16)
    r.piece('Chest', fx(2) + 8, fy(0) + 2, 40, 12, 20)
    r.piece("Merchant's bale", fx(2) + 20, fy(2) + 8, 28, 14, 18)
    # the player's room
    r.piece('Your bed', fx(4) + 8, fy(0) + 8, 44, 64, 16, use='bed')
    r.piece('Chest', fx(4) + 10, fy(2) + 16, 40, 12, 18)
    r.piece('Washstand', fx(6) + 20, fy(0) + 2, 28, 12, 26)
    r.piece('Stool', fx(6) + 24, fy(1) + 24, 12, 6, 12)
    # Room III, narrow: a cot
    r.piece('Cot', fx(8) + 8, fy(0) + 8, 36, 60, 12)
    # Room IV, the common room: a shared bed and straw pallets
    r.piece('Shared bed', fx(0) + 8, fy(6) + 14, 84, 60, 16)
    r.piece('Straw pallet', fx(3) + 16, fy(7) + 6, 40, 30, 0, flat=True, solid=False)
    r.piece('Straw pallet', fx(4) + 24, fy(6) + 14, 30, 40, 0, flat=True, solid=False)
    # Room V, the best: a curtained bed, a table and a chair, a rug
    r.piece('Rug', fx(11), fy(7), 60, 40, 0, flat=True, solid=False)
    r.piece('Curtained bed', fx(13) + 10, fy(6) + 14, 56, 64, 40)
    r.piece('Table', fx(10) + 20, fy(7) + 4, 40, 12, 20)
    r.piece('Chair', fx(11) + 28, fy(7) + 20, 14, 8, 18)
    # the landing, under the balcony door
    r.piece('Linen chest', fx(8) + 20, fy(6) + 12, 40, 12, 20)
    r.piece('Bench', fx(6) + 20, fy(8) + 12, 70, 8, 8)
    # a window in each room at the back
    for col in (1, 5, 9):
        r.add('Windows', 'window_leaded', fx(col) + 3, wall_top + 10, 26, 30)
    return r


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(argv)
    for room in (taproom(), guest_rooms()):
        path = ASSETS / room.name / f'{room.name}.tmx'
        text = room.xml()
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            old = path.read_text(encoding='utf-8') if path.exists() else None
            if old != text:
                path.write_text(text, encoding='utf-8', newline='\n')
                print(f'wrote {path}')
            else:
                print(f'unchanged {path}')
        else:
            print(f'would write {path} ({len(text)} bytes)')


if __name__ == '__main__':
    main()
