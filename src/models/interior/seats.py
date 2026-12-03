"""Where someone may sit in a room: the seats of its benches, pews, stools and chairs (no pygame).

A piece of furniture names its seats in the catalog (`seats`, build_tools/Interior_Painter/catalog.py): each
the point of its picture where a sitter's hips rest and the way they face. A facing of `table` turns the
sitter to the nearest table within TABLE_REACH (a piece the catalog marks `table`), any way; `table_fb` only
to the front or back, as on a bench, whose sitters never sit across it. With no table near, both face the
front. A seat by a table at its back (a bench behind a table, facing the room) is `tucked`: the sitter's legs
are under the table, so only the body down to the hips is drawn (ui/layout_modules/sitting_pose.py).

A seat is drawn in order with the rest of the room just after its piece, or just before it for one facing
away (`back`): so a pew's or a settle's back hides its sitter from the hips down, and a table in front of
a sitter (drawn after, standing further down the room) hides their legs by itself. A piece's `seat_cover`
is a part of its picture drawn again over its sitters, as the book desk in front of the choir stalls. A sitter
facing a table sideways is drawn after that table, so its top does not cover their head, and the table's
picture from their hips down is drawn again over them as their cover, so their knees go under it.

The player sits down on the free seat of a piece nearest them (`free_seat_near`); they keep standing where
they were for everything but the drawing, and stand up again on moving (`SeatedPlayer`).
"""

import datetime
from dataclasses import dataclass
from typing import TYPE_CHECKING, Dict, Iterable, List, Optional, Sequence, Tuple

if TYPE_CHECKING:
    from .interior_map import InteriorMap, Piece

FACINGS = ("front", "back", "left", "right")
#: px of the room between a seat's hips and a table's footprint for the seat to face it
TABLE_REACH = 48
#: How far after (or before, facing away) its piece a seat is drawn, and between the seats of one piece
SORT_STEP = 0.5
SORT_TIE = 0.001
#: How far a table's picture is cut out at most to be drawn over a sitter beside it (clipped to the picture)
BESIDE_TABLE_COVER = 1000


@dataclass(frozen=True)
class Seat:
    """One place to sit: the piece it is on, where the hips rest in the room and the way the sitter faces."""
    room: str
    index: int                       # its number in the room, the same every time the room is read
    piece: int                       # the index of its piece in the room's `pieces`
    hip: Tuple[float, float]
    facing: str
    sort_y: float
    #: The sitter's legs are under a table in front of them: drawn only down to the hips
    tucked: bool = False
    #: The piece's footprint (x, y, w, h): where the player stands to sit down
    foot: Tuple[int, int, int, int] = (0, 0, 0, 0)
    #: A part of the piece's picture drawn again over the sitter, in the room (x, y, w, h), if any
    cover: Optional[Tuple[int, int, int, int]] = None
    #: That part's place in the piece's own picture (x, y, w, h), for cutting it out
    cover_source: Optional[Tuple[int, int, int, int]] = None
    #: The picture the cover is cut from: the piece's, or the table's beside it
    image: Optional[str] = None
    #: What the piece is called, in lower case ("bench", "pew")
    piece_label: str = "seat"

    @property
    def key(self) -> str:
        """What it is called in a save and in the crowd's tables: the room and its number."""
        return f"{self.room}:{self.index}"


def _rect_distance(x: float, y: float, rect) -> float:
    dx = max(rect.left - x, 0, x - rect.right)
    dy = max(rect.top - y, 0, y - rect.bottom)
    return (dx * dx + dy * dy) ** 0.5


def _blocked(a: Tuple[float, float], b: Tuple[float, float], walls: Sequence) -> bool:
    """Whether a wall (a partition's footprint) stands on the line from a to b."""
    steps = max(1, int(max(abs(b[0] - a[0]), abs(b[1] - a[1])) // 2))
    for i in range(steps + 1):
        x = a[0] + (b[0] - a[0]) * i / steps
        y = a[1] + (b[1] - a[1]) * i / steps
        if any(wall.left <= x < wall.right and wall.top <= y < wall.bottom for wall in walls):
            return True
    return False


def nearest_table(hip: Tuple[float, float], tables: Sequence['Piece'],
                  walls: Sequence = ()) -> Optional['Piece']:
    """The nearest table within TABLE_REACH of `hip`, not behind a wall (`walls`, rects), or None."""
    near = [(t, _rect_distance(hip[0], hip[1], t.rect)) for t in tables]
    near = [(t, d) for t, d in near if d <= TABLE_REACH and not _blocked(hip, t.rect.center, walls)]
    if not near:
        return None
    return min(near, key=lambda pair: pair[1])[0]


def face_table(hip: Tuple[float, float], tables: Sequence['Piece'], sideways: bool = True,
               walls: Sequence = ()) -> Optional[str]:
    """The way from `hip` to the nearest table within TABLE_REACH, not behind a wall (`walls`, rects), or None.
    Without `sideways` only front or back (a bench's sitters face along the room, never across the bench)."""
    table = nearest_table(hip, tables, walls)
    if table is None:
        return None
    dx = table.rect.centerx - hip[0]
    dy = table.rect.centery - hip[1]
    if sideways and abs(dx) > abs(dy):
        return "right" if dx > 0 else "left"
    return "front" if dy > 0 else "back"


def seats_of(interior: 'InteriorMap') -> List[Seat]:
    """Every seat in the room, in the order of its pieces and each piece's seats (read once per room)."""
    cached = _seats_cache.get(id(interior))
    if cached is not None and cached[0] is interior:
        return cached[1]
    tables = [p for p in interior.pieces if p.table]
    walls = [p.rect for p in interior.pieces if p.kind == "partition"]
    found: List[Seat] = []
    for number, piece in enumerate(interior.pieces):
        if not piece.seats or piece.image is None:
            continue
        ix, iy = piece.image_pos
        for sx, sy, way in piece.seats:
            hip = (ix + sx, iy + sy)
            facing, tucked = way, False
            if way in ("table", "table_fb"):
                facing = face_table(hip, tables, way == "table", walls) or "front"
                tucked = facing == "front" and face_table(hip, tables, False, walls) == "front"
            if facing not in FACINGS:
                facing = "front"
            behind = facing == "back"
            sort_y = piece.sort_y + (-SORT_STEP if behind else SORT_STEP) + SORT_TIE * (sy / 100.0)
            cover = cover_source = None
            cover_image = piece.image
            if piece.seat_cover is not None:
                cx, cy, cw, ch = piece.seat_cover
                cover_source = (cx, cy, cw, ch)
                cover = (round(ix + cx), round(iy + cy), cw, ch)
            elif facing in ("left", "right"):
                # Beside a table: drawn after it, so its top stays behind the head, and the table from the
                # hips down drawn again over the sitter, so the knees still go under it
                table = nearest_table(hip, tables, walls)
                if table is not None and table.image is not None:
                    tx, ty = table.image_pos
                    top = round(hip[1])
                    cover_source = (0, top - round(ty), BESIDE_TABLE_COVER, BESIDE_TABLE_COVER)
                    cover = (round(tx), top, BESIDE_TABLE_COVER, BESIDE_TABLE_COVER)
                    cover_image = table.image
                    sort_y = max(sort_y, table.sort_y + SORT_STEP + SORT_TIE * (sy / 100.0))
            found.append(Seat(interior.name, len(found), number, hip, facing, sort_y, tucked,
                              (piece.rect.x, piece.rect.y, piece.rect.w, piece.rect.h), cover, cover_source,
                              cover_image, (piece.name or "seat").lower()))
    _seats_cache[id(interior)] = (interior, found)
    return found


_seats_cache: Dict[int, Tuple['InteriorMap', List[Seat]]] = {}


def seats_on(interior: 'InteriorMap', piece: 'Piece') -> List[Seat]:
    """The seats of one piece."""
    number = next((i for i, p in enumerate(interior.pieces) if p is piece), -1)
    return [seat for seat in seats_of(interior) if seat.piece == number]


def free_seat_near(seats: Iterable[Seat], point: Tuple[float, float], taken: Iterable[str] = ()) -> Optional[Seat]:
    """The free seat nearest `point` (the player's feet), or None if all are taken."""
    busy = set(taken)
    free = [seat for seat in seats if seat.key not in busy]
    if not free:
        return None
    return min(free, key=lambda s: (s.hip[0] - point[0]) ** 2 + (s.hip[1] - point[1]) ** 2)


@dataclass
class SeatedPlayer:
    """The player sitting: on which seat, and since when (the crowd leaves that seat to them from then)."""
    seat: Seat
    since: datetime.datetime         # when they sat down
