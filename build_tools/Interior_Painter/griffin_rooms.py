"""The Grey Griffin Inn's floors as Tiled maps (docs/interior_grey_griffin.md, G1).

    python build_tools/Interior_Painter/griffin_rooms.py            # say what it would write
    python build_tools/Interior_Painter/griffin_rooms.py --write

writes assets/interiors/grey_griffin/grey_griffin.tmx (the taproom, the ground floor, its door leading out
through the town map's door point 425) and grey_griffin_rooms/grey_griffin_rooms.tmx (the guest rooms,
the first floor), laid out by the design, and the stair between the two floors on each one's `Stairs`
layer. The taproom is furnished with the painted pieces (griffin_pieces.py, in the furniture collection:
run paint_interiors.py --write first), each placed where the look test (griffin_look_test.py) has it, its
floor's kinds laid as the look test lays them, the back wall's features on `Wall_Deco` and the innkeeper on
`Figures`; then run build_room.py grey_griffin --write for its pictures. The guest rooms are furnished
likewise (griffin_guest_pieces.py), the inner walls cut low as `Partition`s with `Door`s in their gaps;
then run build_room.py grey_griffin_rooms --write. The top floor is not built: the first floor has only
its locked door (decision 2 of the doc: the private rooms above are not built).

Running it again writes the same files. It replaces them whole, so lay the floors out here, not in Tiled.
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
INNKEEPER = 'commons_innkeeper'  # Rupert's standing figure restyled (build_tools/Figure_Restyler/innkeeper.py)

CAP = 10
GROUND, ROOMS = 'grey_griffin', 'grey_griffin_rooms'
OUTSIDE_DOOR = 425            # the inn's door point on Map1.tmx's Doors layer
FLOOR_W, FLOOR_D = 16, 9


class Room:
    """A floor's TMX, built object by object; x and y in floor tiles go through fx and fy."""

    def __init__(self, name, display, wall_height, style=None, floor_kind=None, floor_w=FLOOR_W,
                 floor_d=FLOOR_D, building=GROUND):
        self.name = name
        self.floor_w, self.floor_d = floor_w, floor_d
        self.wall_tiles = -(-(wall_height + CAP) // T)
        self.top = self.wall_tiles * T
        self.map_w, self.map_h = floor_w + 2, floor_d + self.wall_tiles + 2
        self.root = ET.Element('map', {'version': TILED_VERSION[0], 'tiledversion': TILED_VERSION[1],
                                       'orientation': 'orthogonal', 'renderorder': 'right-down',
                                       'width': str(self.map_w), 'height': str(self.map_h),
                                       'tilewidth': str(T), 'tileheight': str(T), 'infinite': '0',
                                       'nextlayerid': '10', 'nextobjectid': '1'})
        props = {'Display_name': display, 'Building': building, 'Wall_height': wall_height}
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
        self.add('Room', 'Floor', T, self.top, floor_w * T, floor_d * T)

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
        for row in range(self.floor_d):
            for col in range(self.floor_w):
                cells[self.top // T + row][1 + col] = 1 + rows[kind_at(col, row)] * variants
        self.floor_data.text = '\n' + ',\n'.join(','.join(str(v) for v in line) for line in cells) + '\n'

    def wall(self, x, y, w, h):
        """An inner wall cut low: a sill beam and the plaster's cut edge, 12 px high."""
        self.add('Room', 'Wall', x, y, w, h, 'Partition', Height=12)

    def door(self, name, x, y, w, h, lock, says='', snores=False):
        props = {'Lock': lock}
        if says:
            props['Says'] = says
        if snores:
            props['Snores'] = True
        self.add('Room', name, x, y, w, h, 'Door', **props)

    def xml(self):
        return _xml(self.root)


def taproom() -> Room:
    from griffin_look_test import floor_kind
    from paint_kit import Noise
    import griffin_pieces as gp
    r = Room(GROUND, 'The Grey Griffin Inn', gp.WALL_H, style='plaster_timber', floor_kind='boards')
    # townsfolk come in and sit down (src/models/interior/seated_folk.py)
    ET.SubElement(r.root.find('properties'), 'property', {'name': 'Crowd', 'value': 'tavern'})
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
    r.add('Wall_Deco', 'glow', left + 278, wall_top + 52, Glow=True)     # the kitchen's fire through the hatch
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
    """The first floor (docs/interior_grey_griffin.md, 3): three rooms at the back and two at the front
    off a corridor, the stair's head and the landing; the inner walls cut low with their doors. Every x
    and y here is in the floor's own pixels (its top-left 0, 0): 512 x 288, the corridor y 128 to 192."""
    import griffin_pieces as gp
    wall_h = 80
    r = Room(ROOMS, 'The Grey Griffin: Guest Rooms', wall_h, style='plaster_timber', floor_kind='boards')
    left, top = T, r.top
    wall_top = top - wall_h
    catalog = _catalog()['furniture']

    def at(key, x, y):
        """The piece `key` with its footprint's top-left at (x, y) of the floor."""
        fx_, fy_, _, _ = catalog[key]['foot']
        r.tile(key, left + x - fx_, top + y - fy_)

    def wall(x0, y0, x1, y1):
        r.wall(left + x0, top + y0, x1 - x0, y1 - y0)

    def door(name, x0, y0, w, h, lock, says='', snores=False):
        r.door(name, left + x0, top + y0, w, h, lock, says, snores)

    r.lay_floor(lambda col, row: 'boards_worn' if row in (4, 5) else 'boards')
    # the back wall: posts at the inner walls, the chimney stack rising between the first two rooms, a
    # window in each back room, a peg rail over the player's bed, a sconce by the private door
    for x in (4, 256, 320, 384, 508):
        r.add('Wall_Deco', 'post', left + x, wall_top + 40)
    r.add('Wall_Deco', 'flue', left + 104, wall_top)
    r.add('Wall_Deco', 'pegs', left + 158, wall_top + 18)
    r.add('Wall_Deco', 'sconce', left + 329, wall_top + 30, Candle=True)
    for x in (66, 214, 275):
        r.add('Windows', 'window_leaded', left + x, wall_top + 10, 26, 30)
    # the rooms at the back, their doors onto the corridor: Room I (x 0-125), yours (131-253), Room III
    # (259-317); then the lobby before the private door (323-384) and the stair's head, open to the corridor
    y0, y1 = 122, 128
    wall(0, y0, 32, y1)
    door('Room I', 32, y0, 40, 6, 'occupied')
    wall(72, y0, 160, y1)
    door('Your Room', 160, y0, 40, 6, 'booked_room')
    wall(200, y0, 268, y1)
    door('Room III', 268, y0, 40, 6, 'occupied')
    wall(308, y0, 323, y1)
    for x in (125, 253, 317):
        wall(x, 0, x + 6, y0)
    door('Door to the stair up', 336, 0, 36, 8, 'private')
    at('griffin_stair_head', 384, 0)
    r.add('Stairs', 'Down', left + 464, top, 48, 30, To=GROUND, Arrive='From_above', Way='down')
    r.add('Entry', 'From_below', left + 480, top + 56, Facing='front')
    # the rooms at the front: Room IV, the common room (x 0-189), the landing (195-317) and Room V (323-512)
    y0, y1 = 192, 198
    wall(0, y0, 64, y1)
    door('Room IV', 64, y0, 40, 6, 'occupied', says='The common room. Snoring comes through the door.',
         snores=True)
    wall(104, y0, 195, y1)
    wall(317, y0, 384, y1)
    door('Room V', 384, y0, 40, 6, 'occupied')
    wall(424, y0, 512, y1)
    for x in (189, 317):
        wall(x, y1, x + 6, 288)
    door('Balcony door', 224, 282, 64, 6, 'private', says='The balcony door is bolted. Another day.')
    # the corridor: a rush runner, a bench by the stair's head and a pail
    at('griffin_runner', 28, 150)
    at('griffin_bench_short', 398, 100)
    at('griffin_pail', 474, 108)
    # Room I, the warm one by the chimney: a bed, a travelling chest, a merchant's bale
    at('griffin_warm_bed', 4, 2)
    at('griffin_iron_chest', 62, 2)
    at('griffin_bale', 72, 66)
    # the player's room: the bed, a stool with a candle, the washstand, a chest at the bed's foot, a pot
    at('griffin_guest_bed', 138, 2)
    at('griffin_candle_stool', 196, 36)
    at('griffin_washstand', 216, 2)
    at('griffin_iron_chest', 142, 92)
    at('griffin_chamber_pot', 194, 70)
    # Room III, narrow: a cot and boots
    at('griffin_cot', 271, 2)
    at('griffin_boots', 284, 92)
    # Room IV, the common room: the shared bed and two straw pallets
    at('griffin_shared_bed', 98, 200)
    at('griffin_pallet', 8, 206)
    at('griffin_pallet', 12, 252)
    # Room V, the best: the curtained bed, a table and a chair, a woven rug
    at('griffin_rug', 368, 236)
    at('griffin_curtained_bed', 444, 202)
    at('griffin_small_table', 332, 214)
    at('griffin_chair', 380, 214)
    # the landing, before the balcony door: a linen chest and a bench
    at('griffin_bench_short', 252, 202)
    at('griffin_linen_chest', 198, 252)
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
