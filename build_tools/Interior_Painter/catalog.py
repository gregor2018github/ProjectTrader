"""Every piece interiors are made of: what it is, how it is made, and where it stands on the floor.

A piece is one of these kinds:

    floor       a kind of floor tile, painted in VARIANTS variants that all tile with each other
    wall        a style of back wall (its face) with its beam tops
    wall_deco   something hung on or cut into a back wall, placed by a room's Wall_Deco or Windows object
    furniture   a sprite standing on the floor, placed by a tile object on a room's Furniture layer
    partition   a low wall or hurdle standing across the floor, painted to its length by build_room.py

Each is made either by code (`painter`, in farmhouse_pieces.py or griffin_pieces.py, the Grey Griffin's), by the image model ('model', not
wired yet: Phase 3 of docs/interiors.md), or not yet at all (`painter` None): such a piece is listed
all the same, so the Sprite Manager's Interiors area shows what is still to make.

A furniture sprite's footprint is the part of the floor it stands on (`foot`: x, y, w, h in its own
pixels, the outline included), which blocks the way unless `solid` is false. Something `flat` lies on
the floor (a hearth ring, a fleece) and casts no shadow. `glow` is a second picture drawn after the
lighting, as the fire over the hearth; `candle` a spot giving light by night (`candles`, several); `lamp` a
spot burning all the time; `votives` the places of a pricket stand's candles, which the player lights (the
church); `alts` other pictures of the piece by name, as the altar's frontal in each colour of the church's
year and a statue veiled for Lent (written as `<key>_<name>.png`); `says` the words a click on a piece only
looked at gives; `seats` where someone may sit on it, `seat_cover` the part of it drawn again over its sitters
and `table` whether the seats near it face it (src/models/interior/seats.py).

`paint_interiors.py` paints everything there is a painter for into assets/interiors/ and writes
catalog.json there for the game (src/models/interior/interior_map.py reads it).
"""

from dataclasses import dataclass, field
from typing import Callable, Optional, Tuple

import church_pieces as cp
import farmhouse_pieces as fp
import griffin_guest_pieces as gg
import griffin_pieces as gp

VARIANTS = 12            # of every floor kind
CODE, MODEL = 'code', 'model'


@dataclass(frozen=True)
class PieceDef:
    key: str
    kind: str                         # floor, wall, wall_deco, furniture, partition
    title: str
    made_by: str = CODE               # CODE or MODEL
    painter: Optional[Callable] = None  # None: not made yet
    use: str = ''
    flat: bool = False
    solid: bool = True
    depth: int = 0                    # a furniture's footprint: its bottom `depth` rows, one in at the sides
    foot: Optional[Tuple[int, int, int, int]] = None   # or given whole
    note: str = ''
    #: For a piece the image model draws: its size in the room (px, the outline included) and what it is
    size: Optional[Tuple[int, int]] = None
    description: str = ''
    #: What the player is told on clicking a piece that is only looked at (the church's font, its pulpit ...)
    says: str = ''
    #: A floor whose tiles are cut from one repeating sheet: its variant is the tile's place, `(col % w) + (row
    #: % h) * w` for this (w, h), not a free pick (the flagstones, griffin_pieces.flag_sheet)
    by_place: Optional[Tuple[int, int]] = None
    #: Where someone may sit on it: (x, y, facing) in its finished picture's pixels, the point the sitter's hips
    #: rest on; facing `front`, `back`, `left`, `right`, or `table` / `table_fb` to face the nearest table
    #: (any way / only front or back) (src/models/interior/seats.py)
    seats: Tuple[Tuple[int, int, str], ...] = ()
    #: A part of its picture drawn again over its sitters (x, y, w, h), as the choir stalls' book desk
    seat_cover: Optional[Tuple[int, int, int, int]] = None
    #: A table: the seats near it face it
    table: bool = False

    @property
    def planned(self) -> bool:
        return self.painter is None


def row_of_seats(width: int, hip_y: int, facing: str, ends: int = 6, spacing: int = 26):
    """Seats along a bench, a pew or a settle `width` px wide (its picture, outline included): as many as fit
    `spacing` apart, `ends` px kept clear at either end, evenly spread, the hips at `hip_y`."""
    room = width - 2 * ends
    count = max(1, round(room / spacing))
    step = room / count
    return tuple((round(ends + step * (i + 0.5)), hip_y, facing) for i in range(count))


#: The choir stalls' seats, each between two of its arms: the hips' height in its picture
STALL_SEAT_YS = (30, 52, 74, 95)


def _paint_hearth():
    body, flames, centre = fp.hearth()
    return body, {'glow': (flames, (1 + centre[0] - 15, 1 + centre[1] - 31 + 3))}


def _paint_table():
    surface, candle = fp.trestle_table()
    return surface, {'candle': (1 + candle[0], 1 + candle[1])}


def _only(painter):
    return lambda: (painter(), {})


def _with_candle(painter):
    """A piece whose painter returns (surface, candle) before its outline is added."""
    def paint():
        surface, candle = painter()
        return surface, ({'candle': (1 + candle[0], 1 + candle[1])} if candle else {})
    return paint


def _church_altar():
    surface, candles = cp.altar('green')
    alts = {name: cp.altar(name)[0] for name in cp.FRONTALS if name != 'green'}
    return surface, {'candles': candles, 'alts': alts}


def _church_nicholas():
    return cp.st_nicholas(), {'alts': {'veiled': cp.st_nicholas(veiled=True)}}


def _church_pricket():
    surface, _ = cp.pricket(('empty',) * cp.VOTIVE_PLACES)
    return surface, {'votives': cp.pricket_places(cp.VOTIVE_PLACES)}


def _griffin_hearth():
    body, flames, at = gp.hearth()
    return body, {'glow': (flames, at)}


FLOORS = (
    PieceDef('earth', 'floor', 'Beaten earth', painter=lambda v: fp.floor_tile('earth', v)),
    PieceDef('rushes', 'floor', 'Earth strewn with rushes', painter=lambda v: fp.floor_tile('rushes', v)),
    PieceDef('byre', 'floor', 'Byre: straw and dung', painter=lambda v: fp.floor_tile('byre', v)),
    PieceDef('flagstones', 'floor', 'Flagstones', painter=lambda v: gp.floor_tile('flags', v),
             by_place=gp.FLAG_SHEET, note='cut from one sheet by place'),
    PieceDef('boards', 'floor', 'Oak boards', painter=lambda v: gp.floor_tile('boards', v)),
    PieceDef('boards_worn', 'floor', 'Oak boards, worn pale', painter=lambda v: gp.floor_tile('worn', v)),
    PieceDef('boards_sawdust', 'floor', 'Oak boards with sawdust', painter=lambda v: gp.floor_tile('sawdust', v)),
    # --- the church (church_pieces.py, docs/interior_church.md): all cut from 4 x 3 sheets by place
    PieceDef('church_flags', 'floor', 'Limestone flags', painter=lambda v: cp.flag_tile(v % 4, v // 4),
             by_place=cp.FLAG_SHEET),
    PieceDef('church_tower', 'floor', "Tower flags, under the pigeons",
             painter=lambda v: cp.flag_tile(v % 4, v // 4, 'tower'), by_place=cp.FLAG_SHEET),
    PieceDef('church_inlaid', 'floor', 'Inlaid tiles', painter=lambda v: cp.inlaid_tile(v % 4, v // 4, 0.08),
             by_place=cp.FLAG_SHEET),
    PieceDef('church_inlaid_worn', 'floor', 'Inlaid tiles, worn', by_place=cp.FLAG_SHEET,
             painter=lambda v: cp.inlaid_tile(v % 4, v // 4, 0.75)),
    PieceDef('church_aisle', 'floor', 'Aisle slabs', painter=lambda v: cp.aisle_tile(v % 4, v // 4),
             by_place=cp.FLAG_SHEET, note='build_room.py lays the whole run over them (edging.png)'),
)


class _Face:
    """A wall painted whole, as a wall painter's Canvas would give it (the Sprite Manager's preview)."""

    def __init__(self, surface):
        self.surface = surface


def _plaster_preview(width, posts, seed=''):
    return _Face(gp.back_wall(width, posts, [('window', width // 2 - 13)], height=80)[0])

WALLS = (
    PieceDef('wattle_daub', 'wall', 'Wattle and daub, timber frame', painter=fp.wall_face),
    PieceDef('plaster_timber', 'wall', 'Limewashed plaster, half-timbered', painter=_plaster_preview,
             note='the inns: Wall_style plaster_timber'),
    PieceDef('stone', 'wall', 'Limewashed stone, ochre lines', painter=lambda width, *_, **__: _Face(cp.back_wall(width)[0]),
             note='the church: Wall_style stone'),
)

WALL_DECOS = tuple(PieceDef(key, 'wall_deco', title, painter=fp.paint_wall_deco)
                   for key, title in fp.WALL_DECO.items())

FURNITURE = (
    PieceDef('bed_straw', 'furniture', 'Bed with a straw pallet', painter=_only(fp.straw_bed), use='bed',
             depth=78),
    PieceDef('chest_plank', 'furniture', 'Plank chest', painter=_only(fp.chest), use='chest', depth=12),
    PieceDef('hearth_open', 'furniture', 'Open hearth', painter=_paint_hearth, use='hearth', flat=True,
             foot=(10, 34, 68, 28)),
    PieceDef('firewood', 'furniture', 'Firewood stack', painter=_only(fp.firewood), depth=12),
    PieceDef('sheepskin', 'furniture', 'Sheepskin', painter=_only(fp.sheepskin), flat=True, solid=False,
             depth=22),
    PieceDef('table_trestle', 'furniture', 'Trestle table, laid', painter=_paint_table, use='table', depth=22,
             table=True),
    PieceDef('bench', 'furniture', 'Bench', painter=_only(fp.bench), depth=8,
             seats=row_of_seats(76, 4, 'table_fb')),
    PieceDef('stool', 'furniture', 'Stool', painter=_only(fp.stool), depth=8, seats=((9, 9, 'table'),)),
    PieceDef('barrel_water', 'furniture', 'Water barrel', painter=_only(fp.barrel), use='water', depth=12),
    PieceDef('manger', 'furniture', 'Manger', painter=_only(lambda: fp.manger(114)), depth=18),
    PieceDef('sack', 'furniture', 'Sack of grain', painter=_only(lambda: fp.sack(0)), depth=10),
    PieceDef('sack_leaning', 'furniture', 'Sack of grain, leaning', painter=_only(lambda: fp.sack(1)), depth=10),
    PieceDef('hay_heap', 'furniture', 'Heap of hay', painter=_only(fp.hay_heap), depth=26),
    PieceDef('cupboard', 'furniture', 'Cupboard with ironwork', made_by=MODEL, use='storage', depth=14,
             size=(42, 62), note='the image model, after the chest',
             description='a tall, narrow cupboard of rough oak planks standing on short feet, with two doors '
                         'side by side held by black iron strap hinges, an iron lock plate and ring, and a '
                         'plain moulded top'),
    PieceDef('loom', 'furniture', 'Loom', made_by=MODEL, depth=20, size=(66, 64), note='for a weaver',
             description='an upright warp-weighted loom: two wooden uprights leaning slightly back, a beam '
                         'across the top with undyed woollen warp threads hanging down to clay loom weights, '
                         'a strip of woven cloth rolled at the top'),
    PieceDef('box_bed', 'furniture', 'Box bed', made_by=MODEL, use='bed', depth=80, size=(58, 98),
             note='a better home',
             description='a box bed of dark wooden planks with a high headboard, its open front showing a '
                         'straw mattress, a linen bolster and a red-brown woollen blanket'),
    PieceDef('rug_wool', 'furniture', 'Woollen rug', flat=True, solid=False, note='painted like the fleece'),
    # --- the Grey Griffin's taproom (griffin_pieces.py, docs/interior_grey_griffin.md)
    PieceDef('griffin_counter', 'furniture', 'Counter', painter=_with_candle(lambda: gp.counter(152, 0)),
             use='counter', depth=12),
    PieceDef('griffin_counter_end', 'furniture', 'Counter', painter=_only(lambda: gp.counter_return(80)),
             use='counter', foot=(1, 1 + gp.COUNTER_HEIGHT, 16, 80)),
    PieceDef('griffin_casks', 'furniture', 'Casks on a stillage', painter=_only(gp.casks), depth=10),
    PieceDef('griffin_hearth', 'furniture', 'Fireplace', painter=_griffin_hearth, use='hearth',
             foot=(1, 1 + gp.HEARTH_BACK, gp.HEARTH_W, 10)),
    PieceDef('griffin_settle', 'furniture', 'Settle', painter=_only(lambda: gp.settle(104)), depth=12,
             seats=row_of_seats(106, 15, 'back', ends=8)),
    PieceDef('griffin_table_ale', 'furniture', 'Table', painter=_with_candle(lambda: gp.long_table(150, 'ale')),
             depth=12, table=True),
    PieceDef('griffin_table_meal', 'furniture', 'Table',
             painter=_with_candle(lambda: gp.long_table(120, 'meal')), depth=12, table=True),
    PieceDef('griffin_bench_long', 'furniture', 'Bench', painter=_only(lambda: gp.bench(140)), depth=8,
             seats=row_of_seats(142, 4, 'table_fb')),
    PieceDef('griffin_bench', 'furniture', 'Bench', painter=_only(lambda: gp.bench(110)), depth=8,
             seats=row_of_seats(112, 4, 'table_fb')),
    PieceDef('griffin_round_table', 'furniture', 'Round table', painter=_with_candle(gp.round_table),
             depth=12, table=True),
    PieceDef('griffin_small_table', 'furniture', 'Table for two', painter=_with_candle(gp.small_table),
             depth=12, table=True),
    PieceDef('griffin_stool', 'furniture', 'Stool', painter=_only(gp.stool), depth=6, seats=((9, 8, 'table'),)),
    PieceDef('griffin_empties', 'furniture', 'Barrel of empties', painter=_only(gp.empties_and_broom),
             depth=12),
    PieceDef('elk_hide', 'furniture', 'Elk hide', painter=_only(gp.elk_hide), flat=True, solid=False,
             depth=50),
    PieceDef('griffin_stair', 'furniture', 'Stair', painter=_only(lambda: gp.stair_flight(128)),
             depth=gp.STAIR_DEPTH),
    # --- the Grey Griffin's guest rooms (griffin_guest_pieces.py)
    PieceDef('griffin_stair_head', 'furniture', 'Stair', painter=_only(gg.stair_head),
             foot=(1, 1 + gg.RAIL, gg.STAIR_HEAD[0], gg.STAIR_HEAD[1])),
    PieceDef('griffin_guest_bed', 'furniture', 'Your bed',
             painter=_only(lambda: gg.guest_bed(50, 92, gg.WOOL_RUSSET)), use='bed', depth=78),
    PieceDef('griffin_warm_bed', 'furniture', 'Bed',
             painter=_only(lambda: gg.guest_bed(50, 92, gg.WOOL_GREEN, seed='warm')), depth=78),
    PieceDef('griffin_cot', 'furniture', 'Cot', painter=_only(gg.cot), depth=64),
    PieceDef('griffin_shared_bed', 'furniture', 'Shared bed', painter=_only(gg.shared_bed), depth=66),
    PieceDef('griffin_curtained_bed', 'furniture', 'Curtained bed', painter=_only(gg.curtained_bed),
             foot=(1, 1 + gg.CURTAIN_HEIGHT, 60, 72)),
    PieceDef('griffin_pallet', 'furniture', 'Straw pallet', painter=_only(gg.straw_pallet), flat=True,
             solid=False, depth=24),
    PieceDef('griffin_iron_chest', 'furniture', 'Travelling chest', painter=_only(gg.iron_chest), depth=12),
    PieceDef('griffin_bale', 'furniture', "Merchant's bale", painter=_only(gg.merchants_bale), depth=12),
    PieceDef('griffin_linen_chest', 'furniture', 'Linen chest', painter=_only(gg.linen_chest), depth=12),
    PieceDef('griffin_washstand', 'furniture', 'Washstand', painter=_only(gg.washstand), depth=10),
    PieceDef('griffin_candle_stool', 'furniture', 'Stool', painter=_with_candle(gg.candle_stool), depth=6),
    PieceDef('griffin_chamber_pot', 'furniture', 'Chamber pot', painter=_only(gg.chamber_pot), solid=False,
             depth=6),
    PieceDef('griffin_chair', 'furniture', 'Chair', painter=_only(gg.chair), depth=8, seats=((10, 17, 'table'),)),
    PieceDef('griffin_rug', 'furniture', 'Woven rug', painter=_only(gg.woven_rug), flat=True, solid=False,
             depth=40),
    PieceDef('griffin_runner', 'furniture', 'Rush runner', painter=_only(lambda: gg.rush_runner(456)),
             flat=True, solid=False, depth=20),
    PieceDef('griffin_pail', 'furniture', 'Pail', painter=_only(gg.pail), depth=6),
    PieceDef('griffin_boots', 'furniture', 'Boots', painter=_only(gg.boots), flat=True, solid=False, depth=10),
    PieceDef('griffin_bench_short', 'furniture', 'Bench', painter=_only(lambda: gp.bench(64)), depth=8,
             seats=row_of_seats(66, 4, 'table_fb')),
)

CHURCH = (
    PieceDef('church_altar', 'furniture', 'High altar', painter=_church_altar, depth=30, use='altar',
             says="The high altar, its frontal in the colour of the season. Only the priest goes up to it."),
    PieceDef('church_stall_north', 'furniture', 'Choir stalls', painter=_only(lambda: cp.choir_stall(88, 'right')),
             foot=(1, 1 + cp.STALL_LIFT, cp.STALL_W, 88), says='The choir stalls, their seats worn smooth. A carved face grins up from under one of them.',
             seats=tuple((15, y, 'right') for y in STALL_SEAT_YS), seat_cover=(24, 0, 22, 126)),
    PieceDef('church_stall_south', 'furniture', 'Choir stalls', painter=_only(lambda: cp.choir_stall(88, 'left')),
             foot=(1, 1 + cp.STALL_LIFT, cp.STALL_W, 88), says='The choir stalls, their seats worn smooth. A carved face grins up from under one of them.',
             seats=tuple((31, y, 'left') for y in STALL_SEAT_YS), seat_cover=(0, 0, 22, 126)),
    PieceDef('church_lectern', 'furniture', 'Eagle lectern', painter=_only(cp.lectern), depth=8,
             says="A brass eagle bears the great Bible on its wings, open at the day's reading."),
    PieceDef('church_screen_north', 'furniture', 'Rood screen',
             painter=_only(lambda: cp.rood_screen(4 * 32, 'right')), depth=6,
             says="Saints painted on the screen's panels, their faces rubbed pale by kisses."),
    PieceDef('church_screen_south', 'furniture', 'Rood screen',
             painter=_only(lambda: cp.rood_screen(4 * 32, 'left')), depth=6,
             says="Saints painted on the screen's panels, their faces rubbed pale by kisses."),
    PieceDef('church_pulpit', 'furniture', 'Pulpit', painter=_only(cp.pulpit), depth=12,
             says='The pulpit. Sermons from it are long, and longer in Lent.'),
    PieceDef('church_pew', 'furniture', 'Pew', painter=_only(lambda: cp.pew(4 * 32 - 8)), depth=12,
             says="Oak pews with carved poppyheads. The front rows are the guilds', the back ones anyone's.",
             seats=row_of_seats(122, 23, 'back', ends=8)),
    PieceDef('church_pew_initials', 'furniture', 'Pew', painter=_only(lambda: cp.pew(4 * 32 - 8, 'initials')),
             depth=12, says="Someone has cut his initials and his merchant's mark into the back of this pew.",
             seats=row_of_seats(122, 23, 'back', ends=8)),
    PieceDef('church_pew_mended', 'furniture', 'Pew', painter=_only(lambda: cp.pew(4 * 32 - 8, 'mended')),
             depth=12, says='A pew mended with a board of newer oak. Someone kicked it in during a long sermon.',
             seats=row_of_seats(122, 23, 'back', ends=8)),
    PieceDef('church_font', 'furniture', 'Font', painter=_only(cp.font), depth=18,
             says='The font, where every child of the town is christened. Its cover is chained against thieves of holy water.'),
    PieceDef('church_st_nicholas', 'furniture', 'St Nicholas', painter=_church_nicholas, depth=10,
             says='St Nicholas, patron of sailors and merchants, with his three gold balls and a little ship.'),
    PieceDef('church_pricket', 'furniture', 'Pricket stand', painter=_church_pricket, depth=6, use='votive'),
    PieceDef('church_alms_chest', 'furniture', 'Alms chest', painter=_only(cp.alms_chest), depth=12, use='alms'),
    PieceDef('church_dole_table', 'furniture', 'Dole table', painter=_only(cp.dole_table), depth=10, use='dole'),
    PieceDef('church_pier', 'furniture', 'Pier', painter=_only(cp.pier), depth=14,
             says='The tower arch. Somewhere above, in the dark, hang the bells.'),
    PieceDef('church_tower_screen', 'furniture', 'Tower screen', painter=_only(lambda: cp.tower_screen(84)), depth=6,
             says="The ringers' corner, shut off by an oak screen. It smells of rope and pigeons."),
    PieceDef('church_bell_rope', 'furniture', 'Bell rope', painter=_only(cp.bell_rope), solid=False, depth=4,
             use='bell'),
    PieceDef('church_ladder', 'furniture', 'Ladder', painter=_only(cp.ladder), depth=6,
             says='A ladder up into the tower, its rungs white with pigeon droppings. Best not.'),
    PieceDef('church_bier', 'furniture', 'Bier', painter=_only(cp.bier), depth=8,
             says='The parish bier, waiting by the wall for whoever needs it next.'),
    PieceDef('church_ledger_brass', 'furniture', 'Ledger stone', painter=_only(lambda: cp.ledger('brass')),
             flat=True, solid=False, foot=(0, 0, 30, 58), use='read'),
    PieceDef('church_ledger_shield', 'furniture', 'Ledger stone', painter=_only(lambda: cp.ledger('shield')),
             flat=True, solid=False, foot=(0, 0, 30, 58), use='read'),
    PieceDef('church_ledger_cross', 'furniture', 'Ledger stone', painter=_only(lambda: cp.ledger('cross')),
             flat=True, solid=False, foot=(0, 0, 30, 58), use='read'),
)

PARTITIONS = (
    PieceDef('hurdle', 'partition', 'Wattle hurdle', painter=fp.hurdle),
    PieceDef('inner_wall', 'partition', 'Inner wall, cut low', painter=lambda length: gg.inner_wall(6, length),
             note='the inns: a Partition in a plaster_timber room'),
    PieceDef('low_stone_wall', 'partition', 'Low stone wall', painter=cp.low_wall,
             note='the church: a Partition in a stone room'),
)

FURNITURE = FURNITURE + CHURCH
ALL = FLOORS + WALLS + WALL_DECOS + FURNITURE + PARTITIONS
KINDS = (('floor', 'Floors'), ('wall', 'Walls'), ('wall_deco', 'On the walls'),
         ('furniture', 'Furniture'), ('partition', 'Partitions'))


def by_key(key: str) -> PieceDef:
    return next(piece for piece in ALL if piece.key == key)


def of_kind(kind: str):
    return tuple(piece for piece in ALL if piece.kind == kind)


def model_pieces():
    """The furniture the image model draws (catalog's MODEL pieces)."""
    return tuple(piece for piece in FURNITURE if piece.made_by == MODEL)


def footprint(piece: PieceDef, size: Tuple[int, int]) -> Tuple[int, int, int, int]:
    """A furniture's footprint in its own sprite of `size`."""
    if piece.foot is not None:
        return piece.foot
    w, h = size
    depth = min(piece.depth or h - 2, h - 2)
    return (1, h - 1 - depth, w - 2, depth)
