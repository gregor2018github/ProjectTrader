"""The church inside as a Tiled map (docs/interior_church.md, C2).

    python build_tools/Interior_Painter/church_room.py            # say what it would write
    python build_tools/Interior_Painter/church_room.py --write

writes assets/interiors/church/church.tmx: the nave running up from the door at the bottom to the altar
on the back wall (the east wall, liturgical east the top of the view), 13 x 17 tiles under a back wall
four tiles high, laid out as the plan in the doc's section 3 has it:

    rows 0-2    the sanctuary: the altar on its predella under the east window, inlaid tiles
    rows 3-6    the choir, up the sanctuary step: the stalls facing each other, the eagle lectern
    row 6       the rood screen on the chancel step, its gates open; the pulpit by the north wall
    rows 7-13   the nave: six pews on the north side and four on the south, on oak platforms, the south
                door's passage between them (rows 10-11); the aisle of big slabs with the ledger stones
    rows 14-16  the west end: the tower's base behind its oak screen and pier (the bell rope, a ladder, the
                bier), the alms chest, the dole table, the font, St Nicholas and his pricket stand

and its priest, Father Ambrose, on the `Figures` layer: by the lectern in the morning, by the altar in the
afternoon (his `Hours`), chatted to (`Use` `chat`),

and its two doors: the west door (cols 5-7 of the front wall, under the tower) leading out through the
town map's door point 419 on the tower's west face, and the south door (rows 10-11 of the right wall,
between its two western windows, as the church is seen from the town) through door point 418, each
bringing the player in where it is. The south wall (right) has three windows of stained glass, the
north wall (left) two of pale glass. Run
paint_interiors.py --write first (the church's pieces are in the catalog), then
build_room.py church --write for its pictures.

Running it again writes the same file. It replaces it whole, so lay the church out here, not in Tiled.
"""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import church_pieces as cp  # noqa: E402
from griffin_rooms import Room, _catalog  # noqa: E402
from paint_interiors import ASSETS  # noqa: E402
from paint_kit import T  # noqa: E402

NAME = 'church'
PRIEST, PRIEST_NAME = 'commons_priest', 'Father Ambrose'   # build_tools/Figure_Restyler/priest.py
WEST_DOOR = 419               # the church's door points on Map1.tmx's Doors layer: under the tower, facing left
SOUTH_DOOR = 418              # and in the nave's south wall, facing down
FLOOR_W, FLOOR_D = 13, 17
INDOOR_SHARE = 0.5            # stone and small windows: darker than a house by day (interior_light.py)
MUFFLE, RAIN_MUFFLE = 0.12, 0.3  # the town through stone, the rain on the roof high above (interior_sounds.py)
DOOR = (5, 3)                 # the west door's gap in the front wall: its first column and its width, in tiles
SIDE_DOOR = (10, 2)           # the south door's gap in the right wall: its first row and its height, in tiles

#: The side windows: (wall, row, px down that row to its middle, glass width, its glass)
WINDOWS = (
    ('right', 3, 16, 20, 'red, gold, blue, white'),
    ('right', 8, 32, 22, 'blue, red, gold, green'),
    ('right', 12, 32, 22, 'green, gold, red, white'),
    ('left', 8, 32, 14, 'pale, pale_green'),
    ('left', 12, 32, 14, 'pale, pale_green'),
)
#: The ledger stones in the aisle and the choir: (picture, column's x offset, row, y offset, epitaph)
LEDGERS = (
    ('church_ledger_cross', 1, 5, 2, 'founder'),        # the priest who built the nave, before the lectern
    ('church_ledger_brass', 1, 7, 8, 'moneylender'),    # right before the screen's gate: the best place
    ('church_ledger_shield', 1, 10, 4, 'salter'),
    ('church_ledger_cross', 1, 13, 4, 'glutton'),       # by the door
)


def floor_kind(col: int, row: int) -> str:
    """The church's floor: inlaid tiles in the sanctuary and choir (worn where the priest walks), the aisle's
    slabs from the screen to the door, oak boards under the pews, the tower's base, limestone flags."""
    if row <= 6:
        return 'church_inlaid_worn' if 5 <= col <= 7 and row >= 2 else 'church_inlaid'
    if 5 <= col <= 7:
        return 'church_aisle'
    if col <= 2 and row >= 14:
        return 'church_tower'
    if 8 <= row <= 13 and (1 <= col <= 4 or (8 <= col <= 11 and not _by_south_door(row))):
        return 'boards'
    return 'church_flags'


def church() -> Room:
    r = Room(NAME, 'St Nicholas Church', cp.WALL_H, style='stone', floor_kind='church_flags',
             floor_w=FLOOR_W, floor_d=FLOOR_D, building=NAME)
    r.root.find('properties').append(_property('Wall_thickness', cp.SIDE))
    fx, fy = r.fx, r.fy
    left, wall_top = T, r.top - cp.WALL_H
    size = {key: entry['size'] for key, entry in _catalog()['furniture'].items()}
    r.lay_floor(floor_kind)

    # The east wall: what is painted on it and hung on it, as church_pieces.back_wall places them
    for name, x, y, w, h in cp.LOOK_TEST_FEATURES:
        props = {'Lamp': True} if name == 'lamp' else {}
        if w:
            r.add('Wall_Deco', name, left + x, wall_top + y, w, h, **props)
        else:
            r.add('Wall_Deco', name, left + x, wall_top + y, **props)
    # The side walls' windows, in their tops
    for wall, row, dy, width, glass in WINDOWS:
        x = fx(FLOOR_W) if wall == 'right' else fx(0) - cp.SIDE
        r.add('Windows', f'window_{wall}_{row}', x, fy(row) + dy - width // 2, cp.SIDE, width, Wall=wall,
              Glass=glass)

    # The steps: the predella under the altar, the sanctuary step, the chancel step under the screen
    r.add('Room', 'Predella', fx(4), fy(0), 5 * T, 2 * T + cp.RISER, 'Step', Platform=True)
    r.add('Room', 'Sanctuary step', fx(0), fy(3), FLOOR_W * T, cp.RISER, 'Step')
    r.add('Room', 'Chancel step', fx(0), fy(7), FLOOR_W * T, cp.RISER + 1, 'Step')
    for name, value in (('Indoor_share', INDOOR_SHARE), ('Muffle', MUFFLE), ('Rain_muffle', RAIN_MUFFLE),
                        ('Critters', 'pigeons, mice'), ('Crowd', 'church')):
        r.root.find('properties').append(_property(name, value))

    def stand(key, x, foot):
        """The piece `key` with its picture's middle at x and its bottom at `foot`."""
        w, h = size[key]
        r.tile(key, round(x - w / 2), foot - h)

    # The sanctuary: the altar on its predella
    stand('church_altar', fx(6) + 16, fy(0) + 30)
    # The choir: the stalls facing each other across it, the lectern in the middle
    w, h = size['church_stall_north']
    r.tile('church_stall_north', fx(1) + 2, fy(5) + 30 - h)
    r.tile('church_stall_south', fx(12) - 2 - w, fy(5) + 30 - h)
    stand('church_lectern', fx(6) + 16, fy(4) + 26)
    # The rood screen on the chancel step, its gates open in the middle; the pulpit by the north wall
    for key, col in (('church_screen_north', 1), ('church_screen_south', 8)):
        r.tile(key, fx(col), fy(7) - 1 - size[key][1])
    r.tile('church_pulpit', fx(0), fy(7) + 28 - size['church_pulpit'][1])
    # The nave: six pews each side, facing the altar, but for the south door's passage
    for row in range(8, 14):
        for col in (1, 8):
            if col == 8 and _by_south_door(row):
                continue
            key = {(1, 10): 'church_pew_initials', (8, 12): 'church_pew_mended'}.get((col, row), 'church_pew')
            r.tile(key, fx(col) + 4, fy(row) + 30 - size[key][1])
    # The ledger stones, flat in the floor
    for key, dx, row, dy, epitaph in LEDGERS:
        r.tile(key, fx(6) + dx, fy(row) + dy, name=_epitaph_title(epitaph))
        r.groups['Furniture'][-1].append(_props_of(Epitaph=epitaph))

    # The west end: the tower's base behind its oak screen, the piers of its arch rising into the dark
    r.tile('church_tower_screen', fx(0), fy(14) + 6 - size['church_tower_screen'][1])
    stand('church_pier', fx(3) - 2, fy(14) + 10)      # the arch's respond at the screen's end; the west wall its other
    r.tile('church_bell_rope', fx(1) + 10, fy(15) + 22 - size['church_bell_rope'][1])
    r.tile('church_ladder', fx(0) + 4, fy(14) + 26 - size['church_ladder'][1])
    r.tile('church_bier', fx(0) + 4, fy(16) + 24 - size['church_bier'][1])
    # by the door: the alms chest, the dole table; the font, St Nicholas and his candles
    r.tile('church_alms_chest', fx(3) + 22, fy(15) + 28 - size['church_alms_chest'][1])
    r.tile('church_dole_table', fx(8) + 4, fy(16) + 22 - size['church_dole_table'][1])
    stand('church_font', fx(9) + 20, fy(15) + 26)
    stand('church_st_nicholas', fx(12) + 15, fy(15) + 18)
    stand('church_pricket', fx(11) + 10, fy(15) + 30)

    # Father Ambrose: by the lectern in the morning, by the altar in the afternoon, gone home at night
    for (x, y), hours in (((fx(5) + 8, fy(4) + 30), '7-12'), ((fx(4) + 12, fy(2) + 16), '12-19')):
        r.add('Figures', PRIEST_NAME, x, y, Sprite=PRIEST, Facing='front', Use='chat', Standing='Parish Priest',
              Sentences='sentences_priest.txt', Hours=hours)

    # The ways out, and where the player stands on coming in by each (the west door's first: the
    # townsfolk come in by it, models/interior/walkways.py)
    r.add('Exits', 'West door', fx(DOOR[0]), fy(FLOOR_D), DOOR[1] * T, T, Outside_door=WEST_DOOR)
    r.add('Exits', 'South door', fx(FLOOR_W), fy(SIDE_DOOR[0]), T, SIDE_DOOR[1] * T, Outside_door=SOUTH_DOOR,
          Wall='right', Arrive='South door')
    r.add('Entry', 'Entry', fx(DOOR[0]) + DOOR[1] * T // 2, fy(FLOOR_D - 1) + 18, Facing='back')
    r.add('Entry', 'South door', fx(FLOOR_W) - 18, fy(SIDE_DOOR[0]) + SIDE_DOOR[1] * T // 2 + 7, Facing='left')
    return r


def _by_south_door(row: int) -> bool:
    """Whether `row` is in the south door's passage, where the south side has no pew."""
    return SIDE_DOOR[0] <= row < SIDE_DOOR[0] + SIDE_DOOR[1]


def _epitaph_title(key: str) -> str:
    return 'Ledger stone'


def _property(name, value):
    import xml.etree.ElementTree as ET
    attrs = {'name': name, 'value': str(value)}
    if isinstance(value, float):
        attrs['type'] = 'float'
    elif isinstance(value, int) and not isinstance(value, bool):
        attrs['type'] = 'int'
    return ET.Element('property', attrs)


def _props_of(**values):
    import xml.etree.ElementTree as ET
    props = ET.Element('properties')
    for name, value in values.items():
        props.append(_property(name, value))
    return props


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(argv)
    room = church()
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
