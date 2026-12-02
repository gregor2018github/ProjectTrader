"""A building's inside: a small map of its own (docs/interiors.md).

An interior is a Tiled map, `assets/interiors/<name>/<name>.tmx`, apart from the town's `Map1.tmx`.
The building on the town map names it in its Tiled property `Interior`. It is not a `TMXMap`: it only
answers what the player's walking (`MapPlayer.can_move_to`) and its view (`interior_view.py`) ask.

Its layers (build_tools/Interior_Painter/ makes its pictures, docs/interiors.md 4.4):

- `Floor`: a tile layer of the floors tileset (`assets/interiors/floors.tsx`).
- `Room`: the rectangle `Floor`, where feet may stand, and rectangles of type `Partition` (a hurdle
  or a low wall standing on the floor, `Height` px tall, its picture `partition_<id>.png`).
- `Furniture`: a tile object per piece from the furniture collection (`furniture.tsx`); where it stands
  on the floor and what it is comes from `assets/interiors/catalog.json` (its `foot` in the picture's
  own pixels, `flat`: lies on the floor and casts no shadow, `solid`, `use`: `bed`, `hearth`, ...,
  `glow`: a picture drawn after the lighting). A plain rectangle is a piece without a picture yet:
  its footprint, with `Height`, `Flat`, `Solid` and `Use` as properties, drawn as a box.
- `Windows`: rectangles on the back wall's face, named by their kind (`window_shuttered`, where the sky
  shows through, or `hole_straw`).
- `Wall_Deco`: what hangs on the back wall, painted into `back_wall.png` (the game does not read it).
- `Exits`: a rectangle in the gap of the front wall, `Outside_door` the id of the town map's door
  point it leads out through. Walking down into its far part takes the player out.
- `Entry`: a point, where the player stands on coming in (`Facing`, the way they look, `back` if
  not given).

The map's own properties: `Display_name`, and `Wall_height`, the back wall's face in px (above the
floor's top edge). Beside the TMX lie the room's pictures: `back_wall.png` (drawn with its bottom on
the floor's top edge), `wall_tops.png` (as big as the map, drawn over everyone), the partitions' and
each exit's `threshold_<id>.png`.
"""

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import pygame
import pytmx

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

    @property
    def sort_y(self) -> int:
        """Where it stands, for drawing in order with the player: its footprint's front edge."""
        return self.rect.bottom


@dataclass
class Exit:
    rect: pygame.Rect
    outside_door: int
    threshold: Optional[str] = None  # the sill's picture, drawn at the rect's top-left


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
    #: The floor's tiles: (col, row) -> (picture's path, the tile's rect in it)
    floor_tiles: Dict[Tuple[int, int], Tuple[str, Tuple[int, int, int, int]]] = field(default_factory=dict)
    back_wall: Optional[str] = None
    wall_tops: Optional[str] = None

    # --- what MapPlayer.can_move_to asks of a map ---

    def check_object_collision(self, rect: pygame.Rect) -> bool:
        """Whether feet in `rect` would be off the floor, or on a piece that blocks."""
        right, bottom = rect.right - 1, rect.bottom - 1
        for corner in ((rect.left, rect.top), (right, rect.top), (rect.left, bottom), (right, bottom)):
            if not self._on_floor(*corner):
                return True
        return any(piece.solid and piece.rect.colliderect(rect) for piece in self.pieces)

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
            if ex.rect.left <= x < ex.rect.right and y >= self.floor.bottom + EXIT_DEPTH:
                return ex
        return None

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
            elif layer.name == "Furniture":
                if getattr(obj, "gid", 0):
                    piece = _furniture_piece(obj, catalog)
                    if piece is not None:
                        pieces.append(piece)
                else:
                    pieces.append(Piece(obj.name or "", _rect(obj), int(p.get("Height", 0)),
                                        flat=bool(p.get("Flat", False)), solid=bool(p.get("Solid", True)),
                                        use=str(p.get("Use", "")).strip().lower()))
            elif layer.name == "Windows":
                windows.append(Window(_rect(obj), str(p.get("Kind") or obj.name or "window_shuttered"), int(obj.id),
                                      _picture(folder, f"shutters_{obj.id}.png")))
            elif layer.name == "Exits":
                exits.append(Exit(_rect(obj), int(p.get("Outside_door", 0)),
                                  _picture(folder, f"threshold_{obj.id}.png")))
            elif layer.name == "Entry":
                entry = (float(obj.x), float(obj.y))
                facing = str(p.get("Facing", "back"))
    if floor is None:
        raise ValueError(f"Interior {name!r} has no Floor rectangle on its Room layer")
    if entry is None:
        entry = (float(floor.centerx), float(floor.bottom - 8))
    return InteriorMap(name=name, display_name=str(props.get("Display_name", name.title())),
                       tile_size=data.tilewidth, width=data.width, height=data.height, floor=floor,
                       wall_height=int(props.get("Wall_height", DEFAULT_WALL_HEIGHT)),
                       pieces=pieces, windows=windows, exits=exits, entry=entry, entry_facing=facing,
                       floor_tiles=tiles, back_wall=_picture(folder, "back_wall.png"),
                       wall_tops=_picture(folder, "wall_tops.png"))


_cache: Dict[str, InteriorMap] = {}


def interior_named(name: str) -> InteriorMap:
    """The interior of that name, loaded once."""
    if name not in _cache:
        _cache[name] = load_interior(name)
    return _cache[name]
