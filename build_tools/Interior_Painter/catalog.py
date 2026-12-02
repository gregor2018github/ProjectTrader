"""Every piece interiors are made of: what it is, how it is made, and where it stands on the floor.

A piece is one of these kinds:

    floor       a kind of floor tile, painted in VARIANTS variants that all tile with each other
    wall        a style of back wall (its face) with its beam tops
    wall_deco   something hung on or cut into a back wall, placed by a room's Wall_Deco or Windows object
    furniture   a sprite standing on the floor, placed by a tile object on a room's Furniture layer
    partition   a low wall or hurdle standing across the floor, painted to its length by build_room.py

Each is made either by code (`painter`, in farmhouse_pieces.py), by the image model ('model', not
wired yet: Phase 3 of docs/interiors.md), or not yet at all (`painter` None): such a piece is listed
all the same, so the Sprite Manager's Interiors area shows what is still to make.

A furniture sprite's footprint is the part of the floor it stands on (`foot`: x, y, w, h in its own
pixels, the outline included), which blocks the way unless `solid` is false. Something `flat` lies on
the floor (a hearth ring, a fleece) and casts no shadow. `glow` is a second picture drawn after the
lighting, as the fire over the hearth; `candle` a spot giving light by night.

`paint_interiors.py` paints everything there is a painter for into assets/interiors/ and writes
catalog.json there for the game (src/models/interior/interior_map.py reads it).
"""

from dataclasses import dataclass, field
from typing import Callable, Optional, Tuple

import farmhouse_pieces as fp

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

    @property
    def planned(self) -> bool:
        return self.painter is None


def _paint_hearth():
    body, flames, centre = fp.hearth()
    return body, {'glow': (flames, (1 + centre[0] - 15, 1 + centre[1] - 31 + 3))}


def _paint_table():
    surface, candle = fp.trestle_table()
    return surface, {'candle': (1 + candle[0], 1 + candle[1])}


def _only(painter):
    return lambda: (painter(), {})


FLOORS = (
    PieceDef('earth', 'floor', 'Beaten earth', painter=lambda v: fp.floor_tile('earth', v)),
    PieceDef('rushes', 'floor', 'Earth strewn with rushes', painter=lambda v: fp.floor_tile('rushes', v)),
    PieceDef('byre', 'floor', 'Byre: straw and dung', painter=lambda v: fp.floor_tile('byre', v)),
    PieceDef('flagstones', 'floor', 'Flagstones', note='for the shop and the taverns'),
    PieceDef('boards', 'floor', 'Wooden boards', note='for an upper room'),
)

WALLS = (
    PieceDef('wattle_daub', 'wall', 'Wattle and daub, timber frame', painter=fp.wall_face),
    PieceDef('plaster_timber', 'wall', 'Limewashed plaster, half-timbered', note='a burgher house'),
    PieceDef('stone', 'wall', 'Rubble stone', note='a cellar, a church'),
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
    PieceDef('table_trestle', 'furniture', 'Trestle table, laid', painter=_paint_table, use='table', depth=22),
    PieceDef('bench', 'furniture', 'Bench', painter=_only(fp.bench), depth=8),
    PieceDef('stool', 'furniture', 'Stool', painter=_only(fp.stool), depth=8),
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
)

PARTITIONS = (
    PieceDef('hurdle', 'partition', 'Wattle hurdle', painter=fp.hurdle),
)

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
