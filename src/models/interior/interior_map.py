"""A building's inside: a small map of its own (docs/interiors.md).

An interior is a Tiled map, `assets/interiors/<name>/<name>.tmx`, apart from the town's `Map1.tmx`.
The building on the town map names it in its Tiled property `Interior`. It is not a `TMXMap`: it only
answers what the player's walking (`MapPlayer.can_move_to`) and its view (`interior_view.py`) ask.

Its layers (build_tools/Interior_Painter/ makes its pictures, docs/interiors.md 4.4):

- `Floor`: a tile layer of the floors tileset (`assets/interiors/floors.tsx`).
- `Room`: the rectangle `Floor`, where feet may stand, rectangles of type `Partition` (a hurdle
  or a low wall standing on the floor, `Height` px tall, its picture `partition_<id>.png`; an inn's
  inner walls, cut low, east-west or north-south alike), and rectangles of type `Door`: a door in a gap
  of an inner wall (or at the back wall's foot), its `Lock` saying who may pass (models/interior/locks.py:
  `none`, `booked_room`, `occupied`, `private`), `Says` its own words when it is shut and `Snores` true
  if a sleeper behind it is heard by night (models/interior/interior_sounds.py, `Snoring`). A door the
  player may not pass stands shut and blocks (`shut_doors`, set each frame by the game); the rest
  stand open. Its pictures, if any, are `door_<id>_shut.png` and `door_<id>_open.png`, standing on
  its rect's foot.
- `Furniture`: a tile object per piece from the furniture collection (`furniture.tsx`); where it stands
  on the floor and what it is comes from `assets/interiors/catalog.json` (its `foot` in the picture's
  own pixels, `flat`: lies on the floor and casts no shadow, `solid`, `use`: `bed`, `hearth`, ...,
  `glow`: a picture drawn after the lighting). A plain rectangle is a piece without a picture yet:
  its footprint, with `Height`, `Flat`, `Solid` and `Use` as properties, drawn as a box.
- `Windows`: rectangles on the back wall's face, named by their kind (`window_shuttered`, where the sky
  shows through, or `hole_straw`). A rectangle with `Wall` `left` or `right` is a window in a side wall
  instead (a church's stained glass, models/interior/stained_glass.py): it lies in the wall's top where its
  embrasure is painted, `Glass` naming its colours ("red, gold, blue"); a right-hand one throws the sun's
  coloured light across the floor (`side_windows`).
- `Wall_Deco`: what hangs on the back wall, painted into `back_wall.png`. The game reads only a
  rectangle with a `Use` (something on the wall used by a click, as the inn's slate with the day's
  dishes, `menu`: `wall_uses`), a point with `Candle` true (a candle on the wall, burning from dusk,
  the point its flame: `wall_candles`), a point with `Lamp` true (a lamp that never goes out, as a
  church's sanctuary lamp, the point its flame: `wall_lamps`) and a point with `Glow` true (the warm light
  of a fire out of sight, as the kitchen's through the inn's hatch, while the house is awake:
  `wall_glows`).
- `Figures`: points where a figure stands still in the room, the point its feet: `Sprite` the folder of
  its sprites under `assets/map_sprites/figurines/humans/npcs/`, `Facing` the way it looks (`front` if not
  given) and `Use` what a click on it does, as a piece's (the inn's innkeeper, `counter`; the church's
  priest, `chat`, saying a line of his `Sentences` file under his `Standing`); `Hours` ("7-12", by the
  clock) the hours they stand there, if not always (the priest by the lectern in the morning and by the
  altar in the afternoon, gone at night).
- `Exits`: a rectangle in the gap of the front wall, `Outside_door` the id of the town map's door
  point it leads out through. Walking down into its far part takes the player out. With `Wall` `left`
  or `right` it is a gap in that side wall instead (the church's south door), walked out of sideways.
  Coming in by that door of the town map, the player stands at the `Entry` point its `Arrive` names
  (`Entry` if not given), and walking out through it, they come out on that door's step.
- `Entry`: points where the player stands on arriving (`Facing`, the way they look, `back` if not
  given): the one named `Entry` on coming in from the town, the others by name on coming up or down
  a stair.
- `Stairs`: rectangles on the floor at a stair's foot or head: walking into one (`stair_at`) takes the
  player to the interior named `To`, onto its `Entry` point named `Arrive`, if they walk into it the
  way `Enter` says (`up`, `down`, `left`, `right` on the screen; `up` if not given), so brushing past
  its foot does not take them. `Way` is `up` or `down`, the stair's own way, for its menu.

A building of several floors is several interiors, each its own TMX, linked by their stairs; only the
ground floor has `Exits` to the town. The map's own properties: `Display_name`, `Building` (the ground
floor's interior name, which the town's building names in its `Interior`; a floor without it is its
own building), `Wall_height`, the back wall's face in px (above the floor's top edge), `Indoor_share`,
how much of the daylight comes in, if not as much as in any house (models/interior/interior_light.py),
`Crowd`, who comes in and sits down (`tavern`, `church`: models/interior/seated_folk.py), `Muffle` and
`Rain_muffle`, how loud the town and the rain on the roof are heard inside, if not as in any
house, and `Critters`, the small creatures heard now and then ("sparrows, mice", or the church's
"pigeons, mice"; models/interior/interior_sounds.py). Beside the TMX lie the room's pictures: `back_wall.png` (drawn with its bottom on
the floor's top edge), `wall_tops.png` (as big as the map, drawn over everyone), the partitions' and
each exit's `threshold_<id>.png`, and, if it has stained glass, `glass.png` (as big as the map: only the
panes, drawn after the light as bright as the day). A piece of furniture whose catalog entry has `lamp`
burns there all the time; one whose Tiled object has an `Epitaph` names the inscription it bears
(models/epitaphs.py), as a ledger stone set in the floor. A piece's `alts` are its other pictures (the
altar's frontal in each colour of the church's year, a statue veiled in Lent: models/interior/church_year.py,
and `back_wall_lent.png` the back wall's), its `votives` the places of a pricket stand's candles
(models/interior/votives.py), its `says` the words a click on it gives, its `seats` where someone may sit on it
and `table` whether it is a table the seats near it face (models/interior/seats.py).
"""

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

import pygame
import pytmx

from .stained_glass import SideWindow, glass_colours

INTERIORS_PATH = os.path.join("assets", "interiors")
CATALOG_PATH = os.path.join(INTERIORS_PATH, "catalog.json")
#: How far past the front wall's line the feet must go, in px, before the player has gone out
EXIT_DEPTH = 10
DEFAULT_WALL_HEIGHT = 80


@dataclass
class Piece:
    """A piece of furniture, or a partition: its footprint on the floor and how it stands."""
    name: str
    rect: pygame.Rect
    height: int = 0
    flat: bool = False
    solid: bool = True
    use: str = ""
    kind: str = "furniture"          # or "partition"
    #: Its picture (a path), and where its top-left lies in the room; None: drawn as a box of `height`
    image: Optional[str] = None
    image_pos: Tuple[float, float] = (0.0, 0.0)
    #: A picture drawn after the lighting (the fire), and its top-left in the room
    glow: Optional[str] = None
    glow_pos: Tuple[float, float] = (0.0, 0.0)
    #: Where a candle on it burns, in the room, if it has one
    candle: Optional[Tuple[float, float]] = None
    #: Where more candles on it burn, as the altar's two (catalog's `candles`)
    candles: List[Tuple[float, float]] = field(default_factory=list)
    #: Where a lamp on it burns all the time, in the room, if it has one
    lamp: Optional[Tuple[float, float]] = None
    #: The inscription it bears (a key of models/epitaphs.EPITAPHS), as a ledger stone's
    epitaph: str = ""
    #: Its other pictures by name (paths), as the altar's frontals and a statue veiled for Lent (church_year.py)
    alts: Dict[str, str] = field(default_factory=dict)
    #: Where the candles of a pricket stand stand, in the room (models/interior/votives.py)
    votives: List[Tuple[float, float]] = field(default_factory=list)
    #: What a click on it says, for a piece that is only looked at
    says: str = ""
    #: Where someone may sit on it, in its picture's pixels: (x, y of the hips, facing) (models/interior/seats.py)
    seats: List[Tuple[float, float, str]] = field(default_factory=list)
    #: A part of its picture drawn again over its sitters (x, y, w, h in its picture), as the choir stalls' desk
    seat_cover: Optional[Tuple[int, int, int, int]] = None
    #: A table: the seats near it face it
    table: bool = False

    @property
    def sort_y(self) -> int:
        """Where it stands, for drawing in order with the player: its footprint's front edge."""
        return self.rect.bottom


@dataclass
class Exit:
    rect: pygame.Rect
    outside_door: int
    threshold: Optional[str] = None  # the sill's picture, drawn at the rect's top-left
    wall: str = "front"              # the wall its gap is in: 'front', 'left' or 'right'
    arrive: str = "Entry"            # the Entry point the player stands at on coming in by its door


@dataclass
class Stair:
    """A stair's foot or head: walking into it takes the player to another floor."""
    rect: pygame.Rect
    to: str                          # the interior it leads to
    arrive: str = "Entry"            # the name of the Entry point there
    way: str = "up"                  # 'up' or 'down'
    enter: str = "up"                # the way on the screen the player walks to take it

    def walked_into(self, velocity: Tuple[float, float]) -> bool:
        """Whether moving by `velocity` walks into the stair (the way `enter` says)."""
        vx, vy = velocity
        return {"up": vy < 0, "down": vy > 0, "left": vx < 0, "right": vx > 0}.get(self.enter, vy < 0)


@dataclass
class InnerDoor:
    """A door inside, in a gap of an inner wall: shut and blocking while its lock keeps the player out."""
    id: int
    name: str
    rect: pygame.Rect
    lock: str = "none"
    says: str = ""                   # its own words when shut, instead of the lock's
    shut_image: Optional[str] = None
    open_image: Optional[str] = None
    snores: bool = False             # someone sleeps behind it who snores by night (interior_sounds.Snoring)


@dataclass
class WallUse:
    """Something on the back wall used by a click (`use`), as the inn's slate."""
    name: str
    rect: pygame.Rect
    use: str


@dataclass
class Figure:
    """Someone standing still in the room: their feet, the folder of their sprites and the way they look."""
    name: str
    feet: Tuple[float, float]
    sprite: str
    facing: str = "front"
    use: str = ""
    #: The line under their name in a speech bubble (the church's priest: "Parish Priest")
    standing: str = ""
    #: The file of what they say (assets/texts/NPCs/), if they can be chatted to
    sentences: str = ""
    #: The hours by the clock they stand there, from the first up to the second; None: always
    hours: Optional[Tuple[float, float]] = None

    def present(self, moment) -> bool:
        """Whether they stand there at `moment` (always, without hours)."""
        if self.hours is None or moment is None:
            return True
        first, last = self.hours
        hour = moment.hour + moment.minute / 60
        return first <= hour < last if first <= last else (hour >= first or hour < last)

    def picture_path(self) -> str:
        """Their standing sprite: `<folder>/<name>_<facing>_static.png`, the folder named `<class>_<name>`."""
        name = self.sprite.split("_", 1)[-1]
        return os.path.join("assets", "map_sprites", "figurines", "humans", "npcs", self.sprite,
                            f"{name}_{self.facing}_static.png")


@dataclass
class Window:
    rect: pygame.Rect
    kind: str = "window_shuttered"
    id: int = 0                      # its Tiled object id: which window a room's state means
    shutters: Optional[str] = None   # the picture of its shutters shut, if it has shutters

    @property
    def shows_sky(self) -> bool:
        return self.kind != "hole_straw"


@dataclass
class InteriorMap:
    """A loaded interior. `width` and `height` are in tiles, like a `TMXMap`'s."""
    name: str
    display_name: str
    tile_size: int
    width: int
    height: int
    floor: pygame.Rect
    wall_height: int = DEFAULT_WALL_HEIGHT
    pieces: List[Piece] = field(default_factory=list)
    windows: List[Window] = field(default_factory=list)
    exits: List[Exit] = field(default_factory=list)
    entry: Tuple[float, float] = (0.0, 0.0)
    entry_facing: str = "back"
    #: Every Entry point by its name: (feet, facing); the stairs arrive at them
    entries: Dict[str, Tuple[Tuple[float, float], str]] = field(default_factory=dict)
    stairs: List[Stair] = field(default_factory=list)
    doors: List[InnerDoor] = field(default_factory=list)
    #: The ids of the doors standing shut now (the game sets them each frame, building_entry.settle_doors)
    shut_doors: Set[int] = field(default_factory=set)
    #: The ids of the doors the player may pass standing open now, as they come up to one; the rest of those
    #: are drawn shut but do not block (building_entry.settle_doors)
    open_doors: Set[int] = field(default_factory=set)
    #: The building it is a floor of: the ground floor's interior name (its own name if not given)
    building: str = ""
    #: The floor's tiles: (col, row) -> (picture's path, the tile's rect in it)
    floor_tiles: Dict[Tuple[int, int], Tuple[str, Tuple[int, int, int, int]]] = field(default_factory=dict)
    back_wall: Optional[str] = None
    wall_tops: Optional[str] = None
    #: Where stone meets boards, the strips of oak laid over the floor's tiles (`edging.png`), if any
    edging: Optional[str] = None
    wall_uses: List[WallUse] = field(default_factory=list)
    wall_candles: List[Tuple[float, float]] = field(default_factory=list)
    figures: List[Figure] = field(default_factory=list)
    #: The windows in the side walls (stained glass), and lamps on the wall that never go out
    side_windows: List[SideWindow] = field(default_factory=list)
    wall_lamps: List[Tuple[float, float]] = field(default_factory=list)
    #: Where the light of a fire out of sight comes through the wall (the kitchen's, through the hatch)
    wall_glows: List[Tuple[float, float]] = field(default_factory=list)
    #: The panes of the room's glass, drawn after the light (`glass.png`), if it has any
    glass: Optional[str] = None
    #: How much of the daylight comes in (the map's `Indoor_share`); None: as any house (interior_light.py)
    indoor_share: Optional[float] = None
    #: The back wall in Lent, its statues veiled (`back_wall_lent.png`), if it has one (church_year.py)
    back_wall_lent: Optional[str] = None
    #: How loud the town and the rain on the roof are heard inside (the map's `Muffle`, `Rain_muffle`);
    #: None: as in any house (interior_sounds.py)
    muffle: Optional[float] = None
    rain_muffle: Optional[float] = None
    #: The small creatures heard in it now and then (the map's `Critters`: "sparrows, mice" if not given)
    critters: Tuple[str, ...] = ("sparrows", "mice")
    #: Who comes in and sits down, if anyone (the map's `Crowd`: `tavern`, `church`; models/interior/seated_folk.py)
    crowd: str = ""

    # --- what MapPlayer.can_move_to asks of a map ---

    def check_object_collision(self, rect: pygame.Rect) -> bool:
        """Whether feet in `rect` would be off the floor, or on a piece that blocks."""
        right, bottom = rect.right - 1, rect.bottom - 1
        for corner in ((rect.left, rect.top), (right, rect.top), (rect.left, bottom), (right, bottom)):
            if not self._on_floor(*corner):
                return True
        if any(piece.solid and piece.rect.colliderect(rect) for piece in self.pieces):
            return True
        return any(door.id in self.shut_doors and door.rect.colliderect(rect) for door in self.doors)

    def is_walkable(self, gx: int, gy: int) -> bool:
        return 0 <= gx < self.width and 0 <= gy < self.height

    def world_to_grid(self, x: float, y: float) -> Tuple[int, int]:
        return int(x) // self.tile_size, int(y) // self.tile_size

    def is_standable(self, feet_x: float, feet_y: float) -> bool:
        """Whether a figure could stand here, by the feet box the player moves under."""
        height = self.tile_size / 2 - 2
        return not self.check_object_collision(pygame.Rect(
            int(round(feet_x - self.tile_size / 2)), int(round(feet_y - height)),
            int(self.tile_size), int(height)))

    def _on_floor(self, x: float, y: float) -> bool:
        if self.floor.collidepoint(x, y):
            return True
        return any(ex.rect.collidepoint(x, y) for ex in self.exits)

    # --- going out ---

    def exit_at(self, feet: Tuple[float, float]) -> Optional[Exit]:
        """The way out the feet have walked into, once they are EXIT_DEPTH past the front wall."""
        x, y = feet
        for ex in self.exits:
            if ex.wall == "right":
                if ex.rect.top <= y < ex.rect.bottom and x >= self.floor.right + EXIT_DEPTH:
                    return ex
            elif ex.wall == "left":
                if ex.rect.top <= y < ex.rect.bottom and x <= self.floor.left - EXIT_DEPTH:
                    return ex
            elif ex.rect.left <= x < ex.rect.right and y >= self.floor.bottom + EXIT_DEPTH:
                return ex
        return None

    def exit_to(self, door_id: int) -> Optional[Exit]:
        """The way out leading through the town map's door `door_id`, if any."""
        return next((ex for ex in self.exits if ex.outside_door == door_id), None)

    def arrival_by(self, door_id: Optional[int]) -> Tuple[Tuple[float, float], str]:
        """Where the player stands on coming in by the town map's door `door_id`: feet, facing."""
        ex = self.exit_to(door_id) if door_id is not None else None
        if ex is None:
            return self.entry, self.entry_facing
        return self.arrival(ex.arrive)

    # --- other floors ---

    def stair_at(self, feet: Tuple[float, float]) -> Optional[Stair]:
        """The stair whose foot or head the feet stand in."""
        return next((stair for stair in self.stairs if stair.rect.collidepoint(feet)), None)

    def arrival(self, name: str) -> Tuple[Tuple[float, float], str]:
        """Where the player stands on arriving at the Entry point `name` (else the room's entry): feet, facing."""
        return self.entries.get(name, (self.entry, self.entry_facing))

    def door_named(self, door_id: int) -> Optional[InnerDoor]:
        return next((door for door in self.doors if door.id == door_id), None)

    @property
    def pixel_size(self) -> Tuple[int, int]:
        return self.width * self.tile_size, self.height * self.tile_size

    def piece_used_as(self, use: str) -> Optional[Piece]:
        return next((piece for piece in self.pieces if piece.use == use), None)


def interior_path(name: str) -> str:
    return os.path.join(INTERIORS_PATH, name, f"{name}.tmx")


def exists(name: str) -> bool:
    return bool(name) and os.path.isfile(interior_path(name))


def _rect(obj) -> pygame.Rect:
    return pygame.Rect(round(obj.x), round(obj.y), round(obj.width or 0), round(obj.height or 0))


def load_catalog() -> Dict:
    """assets/interiors/catalog.json: the furniture's footprints and uses (build_tools/Interior_Painter)."""
    if not os.path.isfile(CATALOG_PATH):
        return {"furniture": {}, "floors": {}}
    with open(CATALOG_PATH, encoding="utf-8") as f:
        return json.load(f)


def _picture(folder: str, name: str) -> Optional[str]:
    path = os.path.join(folder, name)
    return path if os.path.isfile(path) else None


def _furniture_piece(obj, catalog: Dict) -> Optional[Piece]:
    """A tile object of the furniture collection, placed by its catalog entry; None if it is unknown."""
    image = obj.image[0] if isinstance(obj.image, tuple) else None
    if image is None:
        return None
    key = os.path.splitext(os.path.basename(image))[0]
    entry = catalog.get("furniture", {}).get(key)
    if entry is None:
        print(f"Interior: furniture {key!r} is not in {CATALOG_PATH}; run paint_interiors.py")
        return None
    x, y = float(obj.x), float(obj.y)              # pytmx gives a tile object's top-left
    fx, fy, fw, fh = entry["foot"]
    piece = Piece(obj.name or entry.get("title", key), pygame.Rect(round(x + fx), round(y + fy), fw, fh),
                  height=round(fy), flat=bool(entry.get("flat")), solid=bool(entry.get("solid", True)),
                  use=entry.get("use", ""), image=os.path.normpath(image), image_pos=(x, y))
    glow = entry.get("glow")
    if glow:
        piece.glow = os.path.normpath(os.path.join(INTERIORS_PATH, glow["file"]))
        piece.glow_pos = (x + glow["at"][0], y + glow["at"][1])
    if entry.get("candle"):
        piece.candle = (x + entry["candle"][0], y + entry["candle"][1])
    piece.candles = [(x + cx, y + cy) for cx, cy in entry.get("candles", ())]
    piece.votives = [(x + cx, y + cy) for cx, cy in entry.get("votives", ())]
    piece.alts = {name: os.path.normpath(os.path.join(INTERIORS_PATH, file))
                  for name, file in (entry.get("alts") or {}).items()}
    piece.says = str(entry.get("says", ""))
    piece.seats = [(float(sx), float(sy), str(way)) for sx, sy, way in entry.get("seats", ())]
    if entry.get("seat_cover"):
        piece.seat_cover = tuple(int(v) for v in entry["seat_cover"])
    piece.table = bool(entry.get("table"))
    if entry.get("lamp"):
        piece.lamp = (x + entry["lamp"][0], y + entry["lamp"][1])
    piece.epitaph = str((obj.properties or {}).get("Epitaph", ""))
    return piece


def load_interior(name: str, path: Optional[str] = None) -> InteriorMap:
    """Read an interior's TMX (see the module's docstring). Raises ValueError if it has no floor."""
    path = path or interior_path(name)
    folder = os.path.dirname(path)
    data = pytmx.TiledMap(path)
    props = data.properties or {}
    catalog = load_catalog()
    floor = None
    pieces: List[Piece] = []
    windows: List[Window] = []
    exits: List[Exit] = []
    stairs: List[Stair] = []
    doors: List[InnerDoor] = []
    entries: Dict[str, Tuple[Tuple[float, float], str]] = {}
    wall_uses: List[WallUse] = []
    wall_candles: List[Tuple[float, float]] = []
    figures: List[Figure] = []
    side_windows: List[SideWindow] = []
    wall_lamps: List[Tuple[float, float]] = []
    wall_glows: List[Tuple[float, float]] = []
    tiles: Dict[Tuple[int, int], Tuple[str, Tuple[int, int, int, int]]] = {}
    entry, facing = None, "back"
    for layer in data.layers:
        if isinstance(layer, pytmx.TiledTileLayer):
            if layer.name == "Floor":
                for col, row, image in layer.tiles():
                    if isinstance(image, tuple) and image[1] is not None:
                        tiles[(col, row)] = (os.path.normpath(image[0]), tuple(image[1]))
            continue
        if not isinstance(layer, pytmx.TiledObjectGroup):
            continue
        for obj in layer:
            p = obj.properties or {}
            if layer.name == "Room":
                if obj.name == "Floor":
                    floor = _rect(obj)
                elif (obj.type or "") == "Partition":
                    piece = Piece(obj.name or "Partition", _rect(obj), int(p.get("Height", 20)), kind="partition")
                    piece.image = _picture(folder, f"partition_{obj.id}.png")
                    piece.image_pos = (piece.rect.left, piece.rect.top - piece.height - 1)
                    pieces.append(piece)
                elif (obj.type or "") == "Door":
                    doors.append(InnerDoor(int(obj.id), obj.name or "Door", _rect(obj),
                                           str(p.get("Lock", "none")).strip().lower(), str(p.get("Says", "")),
                                           _picture(folder, f"door_{obj.id}_shut.png"),
                                           _picture(folder, f"door_{obj.id}_open.png"),
                                           bool(p.get("Snores", False))))
            elif layer.name == "Furniture":
                if getattr(obj, "gid", 0):
                    piece = _furniture_piece(obj, catalog)
                    if piece is not None:
                        pieces.append(piece)
                else:
                    pieces.append(Piece(obj.name or "", _rect(obj), int(p.get("Height", 0)),
                                        flat=bool(p.get("Flat", False)), solid=bool(p.get("Solid", True)),
                                        use=str(p.get("Use", "")).strip().lower(),
                                        epitaph=str(p.get("Epitaph", ""))))
            elif layer.name == "Windows" and str(p.get("Wall", "")).strip().lower() in ("left", "right"):
                r = _rect(obj)
                side_windows.append(SideWindow(int(obj.id), str(p["Wall"]).strip().lower(), float(r.centery),
                                               float(r.height), glass_colours(str(p.get("Glass", "")))))
            elif layer.name == "Windows":
                windows.append(Window(_rect(obj), str(p.get("Kind") or obj.name or "window_shuttered"), int(obj.id),
                                      _picture(folder, f"shutters_{obj.id}.png")))
            elif layer.name == "Exits":
                exits.append(Exit(_rect(obj), int(p.get("Outside_door", 0)),
                                  _picture(folder, f"threshold_{obj.id}.png"),
                                  str(p.get("Wall", "front")).strip().lower() or "front",
                                  str(p.get("Arrive", "Entry")) or "Entry"))
            elif layer.name == "Entry":
                spot, way = (float(obj.x), float(obj.y)), str(p.get("Facing", "back"))
                entries[obj.name or "Entry"] = (spot, way)
                if entry is None or obj.name == "Entry":
                    entry, facing = spot, way
            elif layer.name == "Wall_Deco":
                if p.get("Use") and obj.width:
                    wall_uses.append(WallUse(obj.name or "", _rect(obj), str(p["Use"]).strip().lower()))
                if p.get("Candle"):
                    wall_candles.append((float(obj.x), float(obj.y)))
                if p.get("Lamp"):
                    wall_lamps.append((float(obj.x), float(obj.y)))
                if p.get("Glow"):
                    wall_glows.append((float(obj.x), float(obj.y)))
            elif layer.name == "Figures":
                figures.append(Figure(obj.name or "", (float(obj.x), float(obj.y)), str(p.get("Sprite", "")),
                                      str(p.get("Facing", "front")), str(p.get("Use", "")).strip().lower(),
                                      str(p.get("Standing", "")), str(p.get("Sentences", "")),
                                      _hours(p.get("Hours"))))
            elif layer.name == "Stairs":
                stairs.append(Stair(_rect(obj), str(p.get("To", "")), str(p.get("Arrive", "Entry")),
                                    str(p.get("Way", "up")).strip().lower(),
                                    str(p.get("Enter", "up")).strip().lower()))
    if floor is None:
        raise ValueError(f"Interior {name!r} has no Floor rectangle on its Room layer")
    if entry is None:
        entry = (float(floor.centerx), float(floor.bottom - 8))
    return InteriorMap(name=name, display_name=str(props.get("Display_name", name.title())),
                       tile_size=data.tilewidth, width=data.width, height=data.height, floor=floor,
                       wall_height=int(props.get("Wall_height", DEFAULT_WALL_HEIGHT)),
                       pieces=pieces, windows=windows, exits=exits, entry=entry, entry_facing=facing,
                       entries=entries, stairs=stairs, doors=doors,
                       building=str(props.get("Building", "") or name),
                       floor_tiles=tiles, back_wall=_picture(folder, "back_wall.png"),
                       wall_tops=_picture(folder, "wall_tops.png"), edging=_picture(folder, "edging.png"),
                       wall_uses=wall_uses, wall_candles=wall_candles, figures=figures,
                       side_windows=side_windows, wall_lamps=wall_lamps, wall_glows=wall_glows, glass=_picture(folder, "glass.png"),
                       indoor_share=_float(props, "Indoor_share"), back_wall_lent=_picture(folder, "back_wall_lent.png"),
                       muffle=_float(props, "Muffle"), rain_muffle=_float(props, "Rain_muffle"),
                       critters=tuple(c.strip().lower() for c in str(props.get("Critters", "sparrows, mice")).split(",")
                                      if c.strip()),
                       crowd=str(props.get("Crowd", "")).strip().lower())


def _hours(value) -> Optional[Tuple[float, float]]:
    """A figure's `Hours`, "7-13" (by the clock, from the first hour up to the second), or None."""
    if not value:
        return None
    first, _, last = str(value).partition("-")
    return float(first), float(last)


def _float(props: Dict, name: str) -> Optional[float]:
    return float(props[name]) if name in props else None


_cache: Dict[str, InteriorMap] = {}


def interior_named(name: str) -> InteriorMap:
    """The interior of that name, loaded once."""
    if name not in _cache:
        _cache[name] = load_interior(name)
    return _cache[name]
