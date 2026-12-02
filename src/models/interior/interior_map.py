"""A building's inside: a small map of its own (docs/interiors.md).

An interior is a Tiled map, `assets/interiors/<name>/<name>.tmx`, apart from the town's `Map1.tmx`.
The building on the town map names it in its Tiled property `Interior`. It is not a `TMXMap`: it only
answers what the player's walking (`MapPlayer.can_move_to`) and its view (`interior_view.py`) ask.

Its layers, all object layers so far (the floor's and walls' tiles come in Phase 2):

- `Room`: the rectangle `Floor`, where feet may stand, and rectangles of type `Partition` (a hurdle
  or a low wall standing on the floor, `Height` px tall).
- `Furniture`: a rectangle per piece, its footprint on the floor, which blocks the way unless its
  `Solid` is false; `Height` (px its picture rises above the footprint), `Flat` (it lies on the floor
  and casts no shadow), `Use` (`bed`, `hearth`, `chest`, `table`, ...).
- `Windows`: rectangles on the back wall's face, where the sky shows through.
- `Exits`: a rectangle in the gap of the front wall, `Outside_door` the id of the town map's door
  point it leads out through. Walking down into its far part takes the player out.
- `Entry`: a point, where the player stands on coming in (`Facing`, the way they look, `back` if
  not given).

The map's own properties: `Display_name`, and `Wall_height`, the back wall's face in px (above the
floor's top edge).
"""

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import pygame
import pytmx

INTERIORS_PATH = os.path.join("assets", "interiors")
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

    @property
    def sort_y(self) -> int:
        """Where it stands, for drawing in order with the player: its footprint's front edge."""
        return self.rect.bottom


@dataclass
class Exit:
    rect: pygame.Rect
    outside_door: int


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
    windows: List[pygame.Rect] = field(default_factory=list)
    exits: List[Exit] = field(default_factory=list)
    entry: Tuple[float, float] = (0.0, 0.0)
    entry_facing: str = "back"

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


def load_interior(name: str, path: Optional[str] = None) -> InteriorMap:
    """Read an interior's TMX (see the module's docstring). Raises ValueError if it has no floor."""
    data = pytmx.TiledMap(path or interior_path(name))
    props = data.properties or {}
    floor = None
    pieces: List[Piece] = []
    windows: List[pygame.Rect] = []
    exits: List[Exit] = []
    entry, facing = None, "back"
    for layer in data.layers:
        if not isinstance(layer, pytmx.TiledObjectGroup):
            continue
        for obj in layer:
            p = obj.properties or {}
            if layer.name == "Room":
                if obj.name == "Floor":
                    floor = _rect(obj)
                elif (obj.type or "") == "Partition":
                    pieces.append(Piece(obj.name or "Partition", _rect(obj), int(p.get("Height", 20)),
                                        kind="partition"))
            elif layer.name == "Furniture":
                pieces.append(Piece(obj.name or "", _rect(obj), int(p.get("Height", 0)),
                                    flat=bool(p.get("Flat", False)), solid=bool(p.get("Solid", True)),
                                    use=str(p.get("Use", "")).strip().lower()))
            elif layer.name == "Windows":
                windows.append(_rect(obj))
            elif layer.name == "Exits":
                exits.append(Exit(_rect(obj), int(p.get("Outside_door", 0))))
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
                       pieces=pieces, windows=windows, exits=exits, entry=entry, entry_facing=facing)


_cache: Dict[str, InteriorMap] = {}


def interior_named(name: str) -> InteriorMap:
    """The interior of that name, loaded once."""
    if name not in _cache:
        _cache[name] = load_interior(name)
    return _cache[name]
