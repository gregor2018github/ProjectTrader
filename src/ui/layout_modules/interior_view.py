"""Drawing the inside of a building the player is in (docs/interiors.md, 3.4).

The room's pictures are painted by code in build_tools/Interior_Painter/ (models/interior/interior_map.py
says which): the floor's tiles, made once into one picture of the floor with the room's slow light and
dark over it, the walls darkening it along their feet and the furniture's shadows; what lies flat on the
floor (the hearth's ring, a fleece), under everyone; the back wall seen from the front, the sky behind
its windows; the furniture and partitions sorted with the player on their feet
(a partition in strips, each sorted on the floor under it); the walls' tops over everyone; then the
light, and last what gives light: the fire's flames, flickering through `FLAME_FRAMES` made from its
one picture, over the player only while he stands behind them. What has no picture yet is drawn as a plain box, as in
Phase 1. Every picture is scaled once per zoom, without smoothing.

The room is centred in the view when it is smaller than the view; a bigger one follows the player. The
light inside (models/interior/interior_light.py) follows the daylight, darker than outside: daylight falls
in through the windows and the door as soft cones on the floor, dulled by the clouds, the fire's glow
flickers and carries further by night, and a candle burns from dusk. A room with stained glass
(models/interior/stained_glass.py, drawn by stained_glass_view.py) has the sun's coloured patches in its
light, its glass drawn after the light as bright as the day, the shafts and dust in the air after that,
and lamps that never go out (a church's sanctuary lamp). A church's pieces show the church's year (the
altar's frontal in the season's colour, the statues and the back wall veiled in Lent,
models/interior/church_year.py), and its pricket stand the votive candles burning on it, the player's and
the townsfolk's, each burning down and giving a little flickering light (models/interior/votives.py).
"""

import math
import os
import random
import zlib
from typing import TYPE_CHECKING, Dict, List, Optional, Sequence, Tuple

import pygame

from ...config.colors import BLACK, DARK_BROWN, SANDY_BROWN
from ...config.constants import TILE_SIZE
from ...models.daylight import ambient_light, overcast
from ...models.interior.interior_light import (
    CANDLE, INDOOR_SHARE, KITCHEN, candles_lit, door_light, flicker, hearth_light, indoor_light, kitchen_lit,
    window_light,
)
from ...models.interior.church_year import alt_for, veiled
from ...models.interior.stained_glass import LAMP, lamp_strength, side_glow
from ...models.interior.votives import candles_now
from ...models.interior.seated_folk import CHURCH, CHURCH_PIECES, Crowd, crowd_pool
from ...models.interior.seats import Seat, seats_of
from .sitting_pose import Pose, seated
from .stained_glass_view import add_patches, draw_glass, draw_shafts
from .drowsy_view import draw_drowsy_view
from .effect_circles import draw_effect_circles

if TYPE_CHECKING:
    from ...game_state import GameState
    from ...models.interior.interior_map import Figure, InnerDoor, InteriorMap, Piece
    from ...models.map import Camera, GameMap

CAP = 10                                 # the walls' tops, px thick
EARTH = (112, 88, 62)
DAUB = (178, 154, 118)
TIMBER = (96, 70, 46)
STONE = (122, 110, 88)
BEAM_TOP = (58, 42, 30)
WOOD = (138, 102, 64)
SKY_DAY, SKY_NIGHT = (186, 206, 220), (24, 32, 60)
FIELD = (128, 150, 92)                   # the far field's edge at the foot of a window, by day
PIECE_COLOURS: Dict[str, Tuple[int, int, int]] = {
    "bed": (86, 98, 124),
    "chest": (124, 92, 58),
    "table": WOOD,
    "partition": (126, 96, 62),
}
#: The daylight's cones on the floor: how far each reaches (px of the room) and how much it spreads either way
WINDOW_CONE = (120, 30)
HOLE_CONE = (60, 12)
DOOR_CONE = (130, 40)
CONE_QUARTER = 4                         # cones are worked out at a quarter of the room's pixels
#: The warm glow laid over the fire itself, and over a candle's flame, and a lamp's red one
FIRE_GLOW = (26, (90, 46, 12))
CANDLE_GLOW = (10, (80, 50, 16))
LAMP_GLOW = (12, (110, 26, 18))
LAMP_FLAME = (255, 196, 120)
CANDLE_FLAME = ((1, 0, (255, 220, 140)), (1, 1, (255, 200, 90)), (0, 2, (240, 150, 50)),
                (1, 2, (255, 240, 180)), (2, 2, (240, 150, 50)), (1, 3, (250, 180, 70)))
#: The floor's slow light and dark (so the tiles' repeats do not show): one value every ROOM_SHADE_CELL px
ROOM_SHADE_CELL = 64
ROOM_SHADE = (0.86, 1.06)
SHADOW_ALPHA = 60                        # of what stands on the floor
STRIP_PX = 8                             # a partition is drawn in strips this high, each sorted on its own
#: The flames' flicker: frames made from the one painted picture, each shown this long
FLAME_FRAMES = 8
FLAME_FRAME_S = 0.09
FLAME_SWAY_PX = 1.6                      # how far the flames' tops sway either way, px of the room
FLAME_STRETCH = 0.14                     # how much taller or shorter they lick up
FIGURE_HEIGHT = 56                       # px of the room a figure stands, as tall as the player's sprite
DOOR = (112, 76, 46)                     # a door inside without its pictures yet, drawn as a leaf
DOOR_HEIGHT = 34                         # px of the room a shut door's leaf stands up
#: A votive candle on a pricket stand: how tall when new (px of the room), its wax, and the light it gives
VOTIVE_TALL = 9
VOTIVE_WAX = ((236, 230, 208), (204, 196, 176))
VOTIVE_LIGHT = (44, (118, 82, 42))

def place_camera(camera: 'Camera', interior: 'InteriorMap', feet: Tuple[float, float]) -> None:
    """Centre the room in the view where it fits; otherwise follow the feet, kept to the room."""
    scale = round(TILE_SIZE * camera.zoom) / TILE_SIZE
    room_w, room_h = interior.pixel_size
    for axis, (size, view, at) in enumerate(((room_w, camera.screen_width, feet[0]),
                                             (room_h, camera.screen_height, feet[1]))):
        if size * scale <= view:
            origin = (size * scale - view) / 2 / scale
        else:
            origin = min(max(at - view / 2 / scale, 0), size - view / scale)
        if axis == 0:
            camera.x = origin
        else:
            camera.y = origin


# ---------------------------------------------------------------- the room's pictures

class Sprite:
    """A picture in the room at its own pixels, and its top-left there; scaled once per zoom."""

    def __init__(self, surface: pygame.Surface, pos: Tuple[float, float]):
        self.surface = surface
        self.pos = pos
        self._scaled: Dict[float, pygame.Surface] = {}

    def at(self, scale: float) -> pygame.Surface:
        if scale not in self._scaled:
            w, h = self.surface.get_size()
            self._scaled[scale] = pygame.transform.scale(self.surface, (max(1, round(w * scale)),
                                                                        max(1, round(h * scale))))
        return self._scaled[scale]


class RoomArt:
    """An interior's pictures, loaded and put together once (`art_for`)."""

    def __init__(self, interior: 'InteriorMap'):
        self.interior = interior
        self.floor: Optional[Sprite] = None
        self.back_wall: Optional[Sprite] = None
        self.wall_tops: Optional[Sprite] = None
        #: (sort y, sprite) of everything that stands in the room, but the player
        self.standing: List[Tuple[float, Sprite]] = []
        self.glows: List[Sprite] = []
        #: what lies flat on the floor, drawn under everyone
        self.flat: List[Sprite] = []
        #: each glow's flickering frames, and the y on the floor its fire burns at (sorted with the player)
        self.flames: List[Tuple[float, List[Sprite]]] = []
        #: the pieces without a picture yet, drawn as boxes
        self.boxes: List['Piece'] = []
        #: (kind, sprite, window id) of the daylight's cones: 'window', 'hole' or 'door', white where they are full
        self.cones: List[Tuple[str, Sprite, Optional[int]]] = []
        #: each shuttered window's shutters shut, by its id, drawn over the wall while they are
        self.shutters: Dict[int, Sprite] = {}
        #: the doors inside: (door, its picture shut, open), each placed on the door's foot; None: a plain leaf
        self.doors: List[Tuple['InnerDoor', Optional[Sprite], Optional[Sprite]]] = []
        #: where the fire burns and where candles stand, in the room's pixels
        self.fires: List[Tuple[float, float]] = []
        self.candles: List[Tuple[float, float]] = []
        #: where lamps burn all the time, and the room's glass (drawn after the light), if it has any
        self.lamps: List[Tuple[float, float]] = []
        self.glass: Optional[Sprite] = None
        #: a piece's other pictures by name, by the id of its own sprite (models/interior/church_year.py)
        self.alts: Dict[int, Dict[str, Sprite]] = {}
        #: the back wall in Lent, if the room has one
        self.back_wall_lent: Optional[Sprite] = None
        #: who stands still in the room, with their sort y and picture: drawn while they are there (`Figure.hours`)
        self.figures: List[Tuple['Figure', float, Sprite]] = []
        #: each pricket stand's sort y and the places of its candles, in the room
        self.votive_stands: List[Tuple[float, List[Tuple[float, float]]]] = []
        #: a sitting figure's picture placed on its seat, by the seat and the pose; a seat's cover, by the seat
        self._sitters: Dict[Tuple[str, int], Sprite] = {}
        self._covers: Dict[str, Optional[Sprite]] = {}
        self._load()
        self._make_cones()

    def _load(self) -> None:
        interior = self.interior
        pictures: Dict[str, pygame.Surface] = {}

        def picture(path: Optional[str]) -> Optional[pygame.Surface]:
            if not path:
                return None
            if path not in pictures:
                try:
                    pictures[path] = pygame.image.load(path).convert_alpha()
                except (pygame.error, FileNotFoundError):
                    pictures[path] = None
            return pictures[path]

        if interior.floor_tiles:
            self.floor = Sprite(self._make_floor(picture), (0, 0))
        self.candles.extend(interior.wall_candles)
        self.lamps.extend(interior.wall_lamps)
        glass = picture(interior.glass)
        if glass is not None:
            self.glass = Sprite(glass, (0, 0))
        for figure in interior.figures:             # someone standing still, as tall as the player
            image = picture(figure.picture_path())
            if image is None:
                continue
            w = max(1, round(image.get_width() * FIGURE_HEIGHT / image.get_height()))
            scaled = pygame.transform.smoothscale(image, (w, FIGURE_HEIGHT))
            fx, fy = figure.feet
            self.figures.append((figure, fy, Sprite(scaled, (fx - w / 2, fy - FIGURE_HEIGHT))))
        for window in interior.windows:
            shutters = picture(window.shutters)
            if shutters is not None:
                self.shutters[window.id] = Sprite(shutters, window.rect.topleft)
        wall = picture(interior.back_wall)
        if wall is not None:
            self.back_wall = Sprite(wall, (interior.floor.left, interior.floor.top - interior.wall_height))
        lent = picture(interior.back_wall_lent)
        if lent is not None:
            self.back_wall_lent = Sprite(lent, (interior.floor.left, interior.floor.top - interior.wall_height))
        tops = picture(interior.wall_tops)
        if tops is not None:
            self.wall_tops = Sprite(tops, (0, 0))
        for door in interior.doors:
            shut, opened = picture(door.shut_image), picture(door.open_image)
            self.doors.append((door,
                               Sprite(shut, (door.rect.left, door.rect.bottom - shut.get_height())) if shut else None,
                               Sprite(opened, (door.rect.left, door.rect.bottom - opened.get_height())) if opened else None))
        for piece in interior.pieces:
            image = picture(piece.image)
            if image is None:
                self.boxes.append(piece)
                continue
            x, y = piece.image_pos
            if piece.kind == "partition":
                # In strips, each sorted on the floor under it, so the player passes behind or before it
                for top in range(0, image.get_height(), STRIP_PX):
                    strip = image.subsurface(pygame.Rect(0, top, image.get_width(),
                                                         min(STRIP_PX, image.get_height() - top))).copy()
                    self.standing.append((y + top + piece.height + STRIP_PX, Sprite(strip, (x, y + top))))
            elif piece.flat:
                self.flat.append(Sprite(image, (x, y)))
            else:
                sprite = Sprite(image, (x, y))
                self.standing.append((piece.sort_y, sprite))
                alts = {name: Sprite(alt, (x, y)) for name, path in piece.alts.items()
                        for alt in (picture(path),) if alt is not None}
                if alts:
                    self.alts[id(sprite)] = alts
            if piece.votives:
                self.votive_stands.append((piece.sort_y, list(piece.votives)))
            glow = picture(piece.glow)
            if glow is not None:
                self.glows.append(Sprite(glow, piece.glow_pos))
                self.flames.append((piece.glow_pos[1] + glow.get_height() * 0.9,
                                    [Sprite(frame, piece.glow_pos) for frame in flame_frames(glow, piece.name)]))
                self.fires.append((piece.glow_pos[0] + glow.get_width() / 2, piece.glow_pos[1] + glow.get_height() * 0.7))
            if piece.candle is not None:
                self.candles.append(piece.candle)
            self.candles.extend(piece.candles)
            if piece.lamp is not None:
                self.lamps.append(piece.lamp)

    def sitter(self, seat: Seat, pose: Pose) -> Sprite:
        """The sitting figure `pose` on `seat`: its hips on the seat's."""
        key = (seat.key, id(pose))
        if key not in self._sitters:
            hx, hy = pose.hip
            self._sitters[key] = Sprite(pose.surface, (seat.hip[0] - hx, seat.hip[1] - hy))
        return self._sitters[key]

    def cover(self, seat: Seat) -> Optional[Sprite]:
        """The part of the seat's piece drawn again over its sitter (the choir stalls' desk), if it has one."""
        if seat.key not in self._covers:
            sprite = None
            if seat.cover is not None and seat.image:
                try:
                    image = pygame.image.load(seat.image).convert_alpha()
                    area = pygame.Rect(seat.cover_source).clip(image.get_rect())
                    sprite = Sprite(image.subsurface(area).copy(), seat.cover[:2])
                except (pygame.error, FileNotFoundError):
                    sprite = None
            self._covers[seat.key] = sprite
        return self._covers[seat.key]

    def _make_cones(self) -> None:
        floor = self.interior.floor
        for window in self.interior.windows:
            reach, spread = WINDOW_CONE if window.shows_sky else HOLE_CONE
            self.cones.append(('window' if window.shows_sky else 'hole',
                               _cone(window.rect.left, window.rect.right, floor.top - 6, 1, reach, spread), window.id))
        for ex in self.interior.exits:
            reach, spread = DOOR_CONE
            if ex.wall in ("left", "right"):
                cone = _side_cone(ex, floor, reach, spread)
            else:
                cone = _cone(ex.rect.left, ex.rect.right, floor.bottom + 12, -1, reach, spread)
            self.cones.append(('door', cone, None))

    def _make_floor(self, picture) -> pygame.Surface:
        """The floor's tiles in one picture as big as the room, the exits' sills, shaded and shadowed."""
        interior = self.interior
        tile = interior.tile_size
        floor = pygame.Surface(interior.pixel_size, pygame.SRCALPHA)
        for (col, row), (path, rect) in interior.floor_tiles.items():
            sheet = picture(path)
            if sheet is not None:
                floor.blit(sheet, (col * tile, row * tile), pygame.Rect(rect))
        edging = picture(interior.edging)        # oak strips where stone meets boards
        if edging is not None:
            floor.blit(edging, (0, 0))
        _room_shading(floor, interior)
        _ambient_occlusion(floor, interior.floor)
        for ex in interior.exits:
            sill = picture(ex.threshold)
            if sill is not None:
                floor.blit(sill, ex.rect.topleft)
            _fade_out(floor, ex.rect, ex.wall)
        for piece in interior.pieces:
            if piece.image is None or piece.flat or not piece.solid or piece.kind == "partition":
                continue
            image = picture(piece.image)
            width = image.get_width() if image is not None else piece.rect.width
            shadow = pygame.Surface((width + 6, 12), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, SHADOW_ALPHA), shadow.get_rect())
            floor.blit(shadow, (round(piece.image_pos[0]) - 1, piece.sort_y - 7))
        return floor


def flame_frames(flames: pygame.Surface, seed: str = "") -> List[pygame.Surface]:
    """`FLAME_FRAMES` frames of the painted flames licking and swaying, looping: each row shifted sideways,
    more the higher it is, the whole stretched taller or shorter about its foot, pixel for pixel, and a few
    of the tips' pixels dropped now and then. The same every time for the same `seed`."""
    rng = random.Random(zlib.crc32(seed.encode()))
    w, h = flames.get_size()
    frames = []
    for k in range(FLAME_FRAMES):
        phase = k / FLAME_FRAMES * math.tau
        stretch = 1 + FLAME_STRETCH * math.sin(phase + rng.uniform(-0.4, 0.4))
        frame = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            src = h - 1 - round((h - 1 - y) / stretch)          # the row it shows, stretched about the foot
            if not 0 <= src < h:
                continue
            up = (h - 1 - y) / (h - 1)
            shift = round(FLAME_SWAY_PX * up ** 1.2 * math.sin(phase * 2 + y * 0.45 + rng.uniform(-0.3, 0.3)))
            frame.blit(flames, (shift, y), pygame.Rect(0, src, w, 1))
        for x in range(w):                                      # the tips breaking off
            for y in range(round(h * 0.45)):
                if frame.get_at((x, y)).a:
                    if rng.random() < 0.35:
                        frame.set_at((x, y), (0, 0, 0, 0))
                    break
        frames.append(frame)
    return frames


def _cone(left: float, right: float, y0: float, way: int, reach: int, spread: int) -> Sprite:
    """Daylight through an opening from `left` to `right` at `y0`, falling `way` (1 down, -1 up) for `reach`
    px and spreading `spread` px either way, fading with its length and soft at its sides: white where it
    is full, black where there is none, for adding to the light."""
    q = CONE_QUARTER
    x_min, x_max = left - spread - 4, right + spread + 4
    y_top = y0 if way > 0 else y0 - reach
    w, h = int(x_max - x_min), int(reach)
    small = pygame.Surface((w // q + 1, h // q + 1))
    mid, half0 = (left + right) / 2, (right - left) / 2
    for yy in range(small.get_height()):
        y = y_top + yy * q
        t = (y - y0) * way / reach
        if not 0 <= t < 1:
            continue
        half = half0 + spread * t
        for xx in range(small.get_width()):
            across = abs(x_min + xx * q - mid) / half
            edge = max(0.0, min(1.0, (1.15 - across) / 0.45))
            v = round(255 * (1 - t) ** 1.4 * edge * min(1.0, t * 6 + 0.4))
            small.set_at((xx, yy), (v, v, v))
    return Sprite(pygame.transform.smoothscale(small, (w, h)), (x_min, y_top))


def _room_shading(floor: pygame.Surface, interior: 'InteriorMap') -> None:
    """Slow light and dark over the whole floor, the same for the room every time (seeded by its name)."""
    rng = random.Random(zlib.crc32(interior.name.encode()))
    w, h = floor.get_size()
    cols, rows = w // ROOM_SHADE_CELL + 2, h // ROOM_SHADE_CELL + 2
    small = pygame.Surface((cols, rows))
    low, high = ROOM_SHADE
    for y in range(rows):
        for x in range(cols):
            v = round(255 * min(1.0, rng.uniform(low, high)))
            small.set_at((x, y), (v, v, v))
    shade = pygame.transform.smoothscale(small, ((cols - 1) * ROOM_SHADE_CELL, (rows - 1) * ROOM_SHADE_CELL))
    floor.blit(shade, (-ROOM_SHADE_CELL // 2, -ROOM_SHADE_CELL // 2), special_flags=pygame.BLEND_RGB_MULT)


def _ambient_occlusion(floor: pygame.Surface, rect: pygame.Rect) -> None:
    """The floor darker along the walls' feet."""
    shade = pygame.Surface(floor.get_size(), pygame.SRCALPHA)
    for d in range(14):
        a = round(120 * (1 - d / 14) ** 2)
        pygame.draw.line(shade, (0, 0, 0, a), (rect.left, rect.top + d), (rect.right - 1, rect.top + d))
        pygame.draw.line(shade, (0, 0, 0, a // 2), (rect.left, rect.bottom - 1 - d), (rect.right - 1, rect.bottom - 1 - d))
    for d in range(10):
        a = round(90 * (1 - d / 10) ** 2)
        pygame.draw.line(shade, (0, 0, 0, a), (rect.left + d, rect.top), (rect.left + d, rect.bottom - 1))
        pygame.draw.line(shade, (0, 0, 0, a), (rect.right - 1 - d, rect.top), (rect.right - 1 - d, rect.bottom - 1))
    floor.blit(shade, (0, 0))


def _fade_out(floor: pygame.Surface, rect: pygame.Rect, wall: str = "front") -> None:
    """The way out darkening into the night beyond the door: downwards through the front wall, sideways
    through a side wall."""
    fade = pygame.Surface(rect.size, pygame.SRCALPHA)
    across = wall in ("left", "right")
    length = rect.width if across else rect.height
    for i in range(length):
        a = max(0, min(255, round(255 * (i / length) ** 0.8)))
        if not across:
            pygame.draw.line(fade, (0, 0, 0, a), (0, i), (rect.width, i))
        else:
            x = i if wall == "right" else rect.width - 1 - i
            pygame.draw.line(fade, (0, 0, 0, a), (x, 0), (x, rect.height))
    floor.blit(fade, rect.topleft)


def _side_cone(ex, floor: pygame.Rect, reach: int, spread: int) -> Sprite:
    """Daylight through a door in a side wall, falling across the floor away from it: a front door's cone
    worked out along the wall and turned."""
    cone = _cone(ex.rect.top, ex.rect.bottom, 0, 1, reach, spread)
    x_min = cone.pos[0]
    if ex.wall == "right":                  # turned clockwise: falling to the left from the wall
        surface = pygame.transform.rotate(cone.surface, -90)
        return Sprite(surface, (floor.right + 12 - surface.get_width(), x_min))
    surface = pygame.transform.rotate(cone.surface, 90)
    return Sprite(surface, (floor.left - 12, x_min))


_art: Dict[str, RoomArt] = {}


def art_for(interior: 'InteriorMap') -> RoomArt:
    """The interior's pictures, made the first time it is drawn."""
    art = _art.get(interior.name)
    if art is None or art.interior is not interior:
        art = _art[interior.name] = RoomArt(interior)
    return art


# ---------------------------------------------------------------- drawing

def draw_interior_view(screen: pygame.Surface, game_map: 'GameMap', view_rect: pygame.Rect,
                       game_state: 'GameState') -> None:
    pygame.draw.rect(screen, SANDY_BROWN, view_rect)
    pygame.draw.rect(screen, DARK_BROWN, view_rect, 2)
    content = view_rect.inflate(-10, -10)
    game_state.map_view_rect = content
    pygame.draw.rect(screen, BLACK, content)
    old_clip = screen.get_clip()
    screen.set_clip(content)

    interior = game_map.interior
    art = art_for(interior)
    player = game_map.map_player
    camera = game_map.interior_camera
    camera.screen_width, camera.screen_height = content.size
    place_camera(camera, interior, player.feet)
    scale = round(TILE_SIZE * camera.zoom) / TILE_SIZE
    ox, oy = content.topleft

    def to_screen(x: float, y: float) -> Tuple[int, int]:
        sx, sy = camera.apply(x, y)
        return round(sx + ox), round(sy + oy)

    def rect(r: pygame.Rect) -> pygame.Rect:
        x0, y0 = to_screen(r.left, r.top)
        x1, y1 = to_screen(r.right, r.bottom)
        return pygame.Rect(x0, y0, x1 - x0, y1 - y0)

    def draw_player() -> Tuple[pygame.Surface, Tuple[int, int]]:
        sprite = player._get_scaled_sprite(camera.zoom)
        dx, dy = player.sprite_draw_offset
        at = to_screen(player.x + dx, player.y + dy)
        screen.blit(sprite, at)
        return sprite, at

    weather = getattr(game_state.game, "weather", None)
    rooms = getattr(game_state.game, "rooms", None)
    shut = frozenset(rooms.shut_windows(interior.name)) if rooms is not None else frozenset()
    fire_lit = rooms.fire_lit(interior.name) if rooms is not None else True
    own = rooms.votives(interior.name, game_state.date) if rooms is not None else {}
    votives = candles_now(own, game_state.date, votive_places(art), seed=interior.name)
    folk, walkers = room_people(interior, game_state.date, game_map)
    sitters = [(f.seat, f.pose, False) for f in folk]
    mine = player_sitter(interior, game_map)
    if mine is not None:
        sitters.append(mine)
    player_y = player.feet[1]
    if game_map.seated is not None:
        player_y = game_map.seated.seat.sort_y
    _draw_room(screen, content, interior, art, to_screen, scale, game_state.date, player_y, draw_player,
               clouds=getattr(weather, "clouds", 0.0), storm=getattr(weather, "storm", 0.0),
               seconds=pygame.time.get_ticks() / 1000.0, shut=shut, fire_lit=fire_lit, votives=votives,
               sitters=sitters, walkers=walkers)
    # The name of what the pointer is over, if it can be used (helper_modules/interior_menus.py)
    if game_state.info_window is None and getattr(game_state, "time_level", 3) > 1:
        _draw_hovered(screen, game_map, view_rect, game_state, rect)

    # Worn out, the view narrows round the player here too (models/drowsiness.py)
    game = game_state.game
    player_model = getattr(game, "player", None)
    if player_model is not None:
        centre = to_screen(player.x + player.width / 2, player.y + player.height / 2)
        draw_drowsy_view(screen, content, centre, getattr(game, "drowsiness", None), player_model.tiredness)
    draw_effect_circles(screen, content, game_state)
    screen.set_clip(old_clip)


class _Sitter:
    """Someone sitting on a seat, in the room's drawing order: their picture placed, and whether it is the player."""

    def __init__(self, sprite: 'Sprite', is_player: bool):
        self.sprite = sprite
        self.is_player = is_player


class _Placed:
    """A picture drawn at a place of its own this frame (a walker's frame), as see-through as `alpha`."""

    def __init__(self, sprite: 'Sprite', pos: Tuple[float, float], alpha: float = 1.0):
        self.sprite, self.pos, self.alpha = sprite, pos, alpha


class _Votive:
    """A votive candle standing on a pricket stand's place, `height` px of the room tall."""

    def __init__(self, place: Tuple[float, float], height: int):
        self.place = place
        self.height = height

    def draw(self, screen: pygame.Surface, to_screen, scale: float) -> None:
        x, y = self.place
        pixel = max(1, round(scale))
        for column, colour in enumerate(VOTIVE_WAX):
            sx, sy = to_screen(x + column, y - self.height)
            screen.fill(colour, pygame.Rect(sx, sy, pixel, max(1, round(self.height * scale))))
        sx, sy = to_screen(x, y)
        screen.fill(VOTIVE_WAX[0], pygame.Rect(sx - pixel, sy - pixel, pixel * 3, pixel))   # the drip on the tray

    @property
    def flame(self) -> Tuple[float, float]:
        """Where its flame's foot is, in the room."""
        return self.place[0] + 1, self.place[1] - self.height


def votive_candles(interior: 'InteriorMap', art: RoomArt, lit: Dict[int, float]) -> List[Tuple[float, '_Votive']]:
    """The candles burning on the room's pricket stands, each with the sort y it stands at: `lit` gives how much
    of the candle on each place is left, the places numbered through all the room's stands in order."""
    found = []
    index = 0
    for sort_y, places in art.votive_stands:
        for place in places:
            if index in lit:
                found.append((sort_y + 0.5, _Votive(place, max(2, round(VOTIVE_TALL * lit[index])))))
            index += 1
    return found


def votive_places(art: RoomArt) -> int:
    return sum(len(places) for _, places in art.votive_stands)


def _draw_room(screen: pygame.Surface, content: pygame.Rect, interior: 'InteriorMap', art: RoomArt,
               to_screen, scale: float, moment, player_y: Optional[float] = None, draw_player=None,
               clouds: float = 0.0, storm: float = 0.0, seconds: float = 0.0,
               shut: frozenset = frozenset(), fire_lit: bool = True,
               votives: Optional[Dict[int, float]] = None,
               sitters: Sequence[Tuple[Seat, Pose, bool]] = (),
               walkers: Sequence['Walker'] = ()) -> None:
    """The room as it is at `moment` under `clouds` and `storm`, onto `content`: everything but the drowsy
    view and the circles. The player, if `draw_player` is given (it draws him and returns his picture and
    where it went), stands at `player_y` among the furniture;
    `seconds` moves the fire's flicker. The windows whose ids are in `shut` have their shutters shut; the
    fire burns if `fire_lit` (models/interior/room_state.py). `votives` are the candles burning on its
    pricket stands (`votive_candles`; the townsfolk's alone if not given). A piece with other pictures
    shows the one the church's year calls for (models/interior/church_year.py), and in Lent the back wall
    is the one with its statues veiled. `sitters` sit on their seats (seat, pose, whether it is the player: then
    he is drawn there and not standing at `player_y`); `walkers` walk to and from their seats."""
    if votives is None:
        votives = candles_now({}, moment, votive_places(art), seed=interior.name)
    candles = votive_candles(interior, art, votives)

    def rect(r: pygame.Rect) -> pygame.Rect:
        x0, y0 = to_screen(r.left, r.top)
        x1, y1 = to_screen(r.right, r.bottom)
        return pygame.Rect(x0, y0, x1 - x0, y1 - y0)

    def put(sprite: Sprite) -> None:
        screen.blit(sprite.at(scale), to_screen(*sprite.pos))

    if art.floor is not None:
        put(art.floor)
    else:
        _draw_floor(screen, interior, rect, scale)
    for sprite in art.flat:                      # lying on the floor, under everyone
        put(sprite)
    _draw_sky(screen, interior, rect, moment, clouds, storm, shut)
    if art.back_wall is not None:
        put(art.back_wall_lent if art.back_wall_lent is not None and veiled(moment) else art.back_wall)
    else:
        _draw_back_wall(screen, interior, rect)
    for window_id in shut:
        if window_id in art.shutters:
            put(art.shutters[window_id])

    # Furniture, partitions and the player, in order of where they stand
    queue = [(sort_y, sprite) for sort_y, sprite in art.standing]
    queue += [(sort_y, sprite) for figure, sort_y, sprite in art.figures if figure.present(moment)]
    queue += [(piece.sort_y, piece) for piece in art.boxes]
    for door, shut_sprite, open_sprite in art.doors:
        door_shut = door.id in interior.shut_doors or door.id not in interior.open_doors
        sprite = shut_sprite if door_shut else open_sprite
        queue.append((door.rect.bottom, sprite if sprite is not None else (door, door_shut)))
    queue += candles
    for seat, pose, is_player in sitters:
        queue.append((seat.sort_y, _Sitter(art.sitter(seat, pose), is_player)))
        cover = art.cover(seat)
        if cover is not None:
            queue.append((seat.sort_y + 1e-4, cover))
    for walker in walkers:
        frames = walk_frames(walker.folder, walker.facing)
        if frames:
            sprite = frames[int(walker.walked / WALK_FRAME_PX) % len(frames)]
            w, h = sprite.surface.get_size()
            queue.append((walker.feet[1], _Placed(sprite, (walker.feet[0] - w / 2, walker.feet[1] - h), walker.alpha)))
    if draw_player is not None and not any(is_player for _, _, is_player in sitters):
        queue.append((player_y, None))
    drawn_player = None
    for _, thing in sorted(queue, key=lambda entry: entry[0]):
        if thing is None:
            drawn_player = draw_player()
        elif isinstance(thing, _Placed):
            picture = thing.sprite.at(scale)
            if thing.alpha < 1.0:
                picture = picture.copy()
                picture.fill((255, 255, 255, round(255 * thing.alpha)), special_flags=pygame.BLEND_RGBA_MULT)
            screen.blit(picture, to_screen(*thing.pos))
        elif isinstance(thing, _Sitter):
            picture, at = thing.sprite.at(scale), to_screen(*thing.sprite.pos)
            screen.blit(picture, at)
            if thing.is_player:
                drawn_player = (picture, at)
        elif isinstance(thing, Sprite):
            alts = art.alts.get(id(thing))
            name = alt_for(alts, moment) if alts else None
            put(alts[name] if name else thing)
        elif isinstance(thing, _Votive):
            thing.draw(screen, to_screen, scale)
        elif isinstance(thing, tuple):
            _draw_door(screen, *thing, rect)
        else:
            _draw_box(screen, thing, rect)

    if art.wall_tops is not None:
        put(art.wall_tops)
    else:
        _draw_wall_tops(screen, interior, rect)
    _apply_light(screen, content, interior, art, to_screen, scale, moment, clouds, storm, seconds, shut, fire_lit,
                 [candle.flame for _, candle in candles])
    # The glass, the light's shafts and the lamps give light: after it, the player's lit pixels put back over them
    if art.glass is not None or interior.side_windows or art.lamps:
        over = _lit_copy(screen, *drawn_player) if drawn_player is not None else None
        if art.glass is not None:
            draw_glass(screen, art.glass.at(scale), to_screen(*art.glass.pos), moment, clouds, storm)
        draw_shafts(screen, to_screen, scale, interior.floor.right, interior.side_windows, moment, clouds, storm,
                    seconds)
        for x, y in art.lamps:
            _draw_lamp_flame(screen, to_screen(x, y), scale)
            radius, colour = LAMP_GLOW
            _add_glow(screen, to_screen(x, y), round(radius * scale),
                      tuple(round(c * lamp_strength(seconds)) for c in colour))
        if over is not None:
            screen.blit(*over)
    strength = flicker(seconds)
    # What gives light is not darkened by it, so the flames come after the light: over the player only while
    # he stands behind them, else his lit pixels are put back over them
    flames = art.flames if fire_lit else ()
    in_front = None
    if drawn_player is not None and any(player_y >= y for y, _ in flames):
        in_front = _lit_copy(screen, *drawn_player)
    frame = int(seconds / FLAME_FRAME_S)
    for i, (_, frames) in enumerate(flames):
        put(frames[(frame + i * 3) % len(frames)])
    if in_front is not None:
        screen.blit(*in_front)
    for x, y in (art.fires if fire_lit else ()):
        radius, colour = FIRE_GLOW
        _add_glow(screen, to_screen(x, y), round(radius * scale), tuple(round(c * strength) for c in colour))
    if candles_lit(moment):
        for x, y in art.candles:
            _draw_candle_flame(screen, to_screen(x - 1, y - 4), scale)
            radius, colour = CANDLE_GLOW
            _add_glow(screen, to_screen(x, y), round(radius * scale), colour)
    for _, candle in candles:                       # the votives burn by day and night alike
        x, y = candle.flame
        _draw_candle_flame(screen, to_screen(x - 1, y - 4), scale)
        radius, colour = CANDLE_GLOW
        _add_glow(screen, to_screen(x, y - 2), round(radius * scale * 0.8),
                  tuple(round(c * flicker(seconds * 1.3, x)) for c in colour))


def _lit_copy(screen: pygame.Surface, sprite: pygame.Surface, at: Tuple[int, int]):
    """The screen's pixels where `sprite` was drawn at `at`, cut to its shape: (surface, where), to put back."""
    area = pygame.Rect(at, sprite.get_size()).clip(screen.get_clip())
    if area.width <= 0 or area.height <= 0:
        return None
    lit = screen.subsurface(area).convert_alpha()
    shape = sprite.subsurface(pygame.Rect(area.x - at[0], area.y - at[1], area.width, area.height)).copy()
    shape.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)   # white, keeping its own alpha
    lit.blit(shape, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return lit, area.topleft


def room_picture(interior: 'InteriorMap', moment, scale: float = 1.0, shut=frozenset(),
                 fire_lit: bool = True, votives: Optional[Dict[int, float]] = None,
                 sitters: Sequence[Tuple[Seat, Pose, bool]] = (), walkers: Sequence['Walker'] = ()) -> pygame.Surface:
    """The whole room at `moment`, `scale` times its own size, without the player (the Sprite Manager's
    room preview, build_tools/Sprite_Manager/view_interiors.py; the how-to sheet's pictures); `sitters` sit
    on their seats (`room_sitters` for the room's crowd)."""
    w, h = interior.pixel_size
    picture = pygame.Surface((round(w * scale), round(h * scale)))
    picture.fill(BLACK)

    def to_screen(x: float, y: float) -> Tuple[int, int]:
        return round(x * scale), round(y * scale)

    _draw_room(picture, picture.get_rect(), interior, art_for(interior), to_screen, scale, moment,
               shut=frozenset(shut), fire_lit=fire_lit, votives=votives, sitters=sitters, walkers=walkers)
    return picture


_crowds: Dict[str, Crowd] = {}


def crowd_of(interior: 'InteriorMap') -> Optional[Crowd]:
    """The room's crowd (its `Crowd`: models/interior/seated_folk.py), made once; None if nobody comes in."""
    if not interior.crowd:
        return None
    if interior.name not in _crowds:
        seats = [seat for seat in seats_of(interior)
                 if interior.crowd != CHURCH or interior.pieces[seat.piece].name in CHURCH_PIECES]
        _crowds[interior.name] = Crowd(interior.crowd, interior.name, [(s.index, s.hip[1]) for s in seats],
                                       crowd_pool(interior.crowd))
    return _crowds[interior.name]


def npc_sprite(folder: str, facing: str) -> str:
    """The standing sprite of the townsperson in `folder` facing `facing`."""
    name = folder.split("_", 1)[-1]
    return os.path.join("assets", "map_sprites", "figurines", "humans", "npcs", folder, f"{name}_{facing}_static.png")


#: How fast the townsfolk walk in and out, px of the room a game minute (at the normal speed, about as fast as
#: the player walks), and how far from the door's gap they fade in and out
WALK_PX_PER_MINUTE = 30.0
DOOR_FADE_PX = 18.0
WALK_FRAME_PX = 9.0                       # px walked a walk frame
#: The longest anyone is seen walking out after getting up, hours (no room's way is longer)
WALK_OUT_LINGER = 0.5


class Walker:
    """Someone walking in or out: their sprite folder, feet, the way they face, how far they have walked and how
    much of them is seen (faded in the door's gap)."""

    def __init__(self, folder: str, feet: Tuple[float, float], facing: str, walked: float, alpha: float):
        self.folder, self.feet, self.facing, self.walked, self.alpha = folder, feet, facing, walked, alpha


class SittingFolk:
    """A townsperson sitting: their seat, picture and sprite folder (to be chatted to)."""

    def __init__(self, seat: Seat, pose: Pose, folder: str, presence):
        self.seat, self.pose, self.folder, self.presence = seat, pose, folder, presence


_people_memo: Dict[str, object] = {"key": None, "people": None}


def room_people(interior: 'InteriorMap', moment, game_map=None) -> Tuple[List[SittingFolk], List[Walker]]:
    """The townsfolk in the room at `moment` (`crowd_of`): those sitting, and those walking between the door and
    their seat (models/interior/walkways.py), all placed by the clock alone. The last answer is kept, as the
    drawing and the pointer's hover ask the same within a frame."""
    seated_now = getattr(game_map, "seated", None)
    log = getattr(game_map, "sitting_log", None)
    key = (id(interior), moment, id(game_map), seated_now.seat.key if seated_now else None,
           repr(log.stretches) if log is not None else None)
    if _people_memo["key"] != key:
        _people_memo["people"] = _room_people(interior, moment, game_map)
        _people_memo["key"] = key
    return _people_memo["people"]


def _room_people(interior: 'InteriorMap', moment, game_map=None) -> Tuple[List[SittingFolk], List[Walker]]:
    from ...models.interior.seated_folk import hours_of
    from ...models.interior.walkways import facing_of, length, point_at, walkways_of
    sitting: List[SittingFolk] = []
    walking: List[Walker] = []
    crowd = crowd_of(interior)
    if crowd is None or moment is None:
        return sitting, walking
    seats = seats_of(interior)
    player_seat = getattr(game_map, "seated", None)
    hour = hours_of(moment)
    ways = walkways_of(interior)
    for presence in crowd.at(moment, getattr(game_map, "sitting_log", None), WALK_OUT_LINGER):
        if presence.seat >= len(seats):
            continue
        seat = seats[presence.seat]
        route = ways.route(seat.hip)
        if route is not None:
            minutes = length(route) / WALK_PX_PER_MINUTE
            since_in = (hour - presence.arrive) * 60
            since_out = (hour - presence.leave) * 60
            walked, heading_sign = None, 1.0
            if since_in < minutes:
                walked = since_in * WALK_PX_PER_MINUTE
            elif since_out >= 0:
                if since_out >= minutes:
                    continue                                  # gone out
                walked, heading_sign = length(route) - since_out * WALK_PX_PER_MINUTE, -1.0
            if walked is not None:
                feet, heading = point_at(route, walked)
                alpha = min(1.0, walked / DOOR_FADE_PX)
                walking.append(Walker(presence.who, feet,
                                      facing_of((heading[0] * heading_sign, heading[1] * heading_sign)),
                                      walked, alpha))
                continue
        elif not presence.sitting(hour):
            continue
        if player_seat is not None and player_seat.seat.index == presence.seat:
            continue
        pose = seated(npc_sprite(presence.who, seat.facing), seat.facing, seat.tucked, FIGURE_HEIGHT)
        if pose is not None:
            sitting.append(SittingFolk(seat, pose, presence.who, presence))
    return sitting, walking


def player_sitter(interior: 'InteriorMap', game_map) -> Optional[Tuple[Seat, Pose, bool]]:
    """The player sitting in this room, if he sits."""
    player_seat = getattr(game_map, "seated", None)
    if player_seat is None or player_seat.seat.room != interior.name:
        return None
    player = game_map.map_player
    seat = player_seat.seat
    from ...models.figurines.humans.hair import recolour_hair
    from ...models.figurines.humans.human import HUMAN_SPRITE_ROOT
    path = os.path.join(HUMAN_SPRITE_ROOT, "player", f"player_{seat.facing}_static.png")
    pose = seated(path, seat.facing, seat.tucked, round(player.sprite_height),
                  lambda image: recolour_hair(image, player.hair), player.hair)
    return (seat, pose, True) if pose is not None else None


def room_sitters(interior: 'InteriorMap', moment, game_map=None) -> List[Tuple[Seat, Pose, bool]]:
    """Who sits in the room at `moment`: the townsfolk come in (`room_people`) and the player, if he sits."""
    found = [(folk.seat, folk.pose, False) for folk in room_people(interior, moment, game_map)[0]]
    mine = player_sitter(interior, game_map)
    if mine is not None:
        found.append(mine)
    return found


_walk_frames: Dict[Tuple[str, str], List[Sprite]] = {}


def walk_frames(folder: str, facing: str) -> List['Sprite']:
    """A townsperson's walk facing `facing`, each frame as tall as the room's figures (their standing sprite
    FIGURE_HEIGHT tall); the standing sprite alone if they have no walk."""
    key = (folder, facing)
    if key not in _walk_frames:
        name = folder.split("_", 1)[-1]
        root = os.path.join("assets", "map_sprites", "figurines", "humans", "npcs", folder)
        frames: List[Sprite] = []
        try:
            static = pygame.image.load(os.path.join(root, f"{name}_{facing}_static.png")).convert_alpha()
            factor = FIGURE_HEIGHT / static.get_height()
            n = 1
            while os.path.isfile(os.path.join(root, f"{name}_{facing}_move{n}.png")):
                image = pygame.image.load(os.path.join(root, f"{name}_{facing}_move{n}.png")).convert_alpha()
                size = (max(1, round(image.get_width() * factor)), max(1, round(image.get_height() * factor)))
                frames.append(Sprite(pygame.transform.smoothscale(image, size), (0, 0)))
                n += 1
            if not frames:
                size = (max(1, round(static.get_width() * factor)), FIGURE_HEIGHT)
                frames.append(Sprite(pygame.transform.smoothscale(static, size), (0, 0)))
        except (pygame.error, FileNotFoundError):
            frames = []
        _walk_frames[key] = frames
    return _walk_frames[key]


def _draw_hovered(screen, game_map, view_rect, game_state, rect) -> None:
    """A thin gold frame round what the pointer is over and its name over it: dimmer when out of reach."""
    from ..helper_modules.interior_menus import hovered, within_reach
    usable = hovered(game_state, view_rect)
    if usable is None:
        return
    near = within_reach(game_map.map_player, usable)
    box = rect(usable.hit)
    colour = (230, 196, 110) if near else (150, 136, 110)
    pygame.draw.rect(screen, colour, box.inflate(4, 4), 1, border_radius=3)
    font = getattr(game_state, "font", None)
    if font is None:
        return
    label = font.render(usable.name, True, colour)
    back = pygame.Surface((label.get_width() + 12, label.get_height() + 4), pygame.SRCALPHA)
    back.fill((20, 14, 10, 170))
    spot = back.get_rect(midbottom=(box.centerx, box.top - 6))
    screen.blit(back, spot)
    screen.blit(label, label.get_rect(center=spot.center))


def _draw_sky(screen, interior, rect, moment, clouds: float = 0.0, storm: float = 0.0, shut=frozenset()) -> None:
    """The sky behind the windows the sky shows through: by the daylight and the clouds, a field's edge at
    its foot by day."""
    light = min(1.0, sum(ambient_light(moment)) / (3 * 230))
    sky = tuple(round(n + (d - n) * light) for d, n in zip(SKY_DAY, SKY_NIGHT))
    sky = overcast(sky, clouds, storm)
    for window in interior.windows:
        if not window.shows_sky or window.id in shut:
            continue
        r = rect(window.rect)
        screen.fill(sky, r)
        if light > 0.5:
            field_h = max(1, r.height // 5)
            screen.fill(FIELD, pygame.Rect(r.left, r.bottom - field_h, r.width, field_h))


# ---- placeholders, for a room or a piece without its pictures yet

def _draw_floor(screen, interior, rect, scale) -> None:
    floor = rect(interior.floor)
    screen.fill(EARTH, floor)
    step = round(interior.tile_size * scale)
    line = tuple(round(v * 0.93) for v in EARTH)
    for x in range(floor.left + step, floor.right, step):
        pygame.draw.line(screen, line, (x, floor.top), (x, floor.bottom - 1))
    for y in range(floor.top + step, floor.bottom, step):
        pygame.draw.line(screen, line, (floor.left, y), (floor.right - 1, y))
    for ex in interior.exits:                 # the way out, fading into the dark
        stub = rect(ex.rect)
        if ex.wall != "front":
            screen.fill(tuple(round(v * 0.5) for v in EARTH), stub)
            continue
        bands = 6
        for i in range(bands):
            k = 1 - (i + 1) / (bands + 1)
            band = pygame.Rect(stub.left, stub.top + stub.height * i // bands, stub.width,
                               stub.height // bands + 1)
            screen.fill(tuple(round(v * k) for v in EARTH), band)


def _draw_back_wall(screen, interior, rect) -> None:
    floor = interior.floor
    wall = pygame.Rect(floor.left, floor.top - interior.wall_height, floor.width, interior.wall_height)
    screen.fill(DAUB, rect(wall))
    screen.fill(TIMBER, rect(pygame.Rect(wall.left, wall.top, wall.width, 6)))                 # the wall plate
    screen.fill(TIMBER, rect(pygame.Rect(wall.left, wall.bottom - 16, wall.width, 6)))         # the sill beam
    screen.fill(STONE, rect(pygame.Rect(wall.left, wall.bottom - 10, wall.width, 10)))         # the footing
    posts = [wall.left, wall.right - 8] + [p.rect.centerx - 4 for p in interior.pieces if p.kind == "partition"]
    for x in posts:
        screen.fill(TIMBER, rect(pygame.Rect(x, wall.top, 8, wall.height - 10)))
    for window in interior.windows:            # a frame round each opening; the sky is drawn behind
        frame = rect(window.rect.inflate(6, 6))
        inner = rect(window.rect)
        pygame.draw.rect(screen, TIMBER, frame, max(1, (frame.width - inner.width) // 2))


def _draw_box(screen, piece: 'Piece', rect) -> None:
    r = piece.rect
    if piece.use == "hearth":
        ring = rect(r)
        pygame.draw.ellipse(screen, STONE, ring)
        pygame.draw.ellipse(screen, DARK_BROWN, ring, 2)
        pygame.draw.ellipse(screen, (90, 84, 78), ring.inflate(-ring.width // 3, -ring.height // 3))
        pygame.draw.ellipse(screen, (236, 140, 50), ring.inflate(-ring.width * 2 // 3, -ring.height * 2 // 3))
        return
    colour = PIECE_COLOURS.get(piece.use) or PIECE_COLOURS.get(piece.kind) or WOOD
    if not piece.solid and piece.flat:
        colour = (222, 210, 184)
    top = rect(pygame.Rect(r.left, r.top - piece.height, r.width, r.height))
    front = rect(pygame.Rect(r.left, r.bottom - piece.height, r.width, piece.height))
    screen.fill(colour, top)
    if piece.height:
        screen.fill(tuple(round(v * 0.68) for v in colour), front)
    whole = top.union(front) if piece.height else top
    pygame.draw.rect(screen, (34, 24, 18), whole, 2)


def _draw_door(screen, door: 'InnerDoor', shut: bool, rect) -> None:
    """A door inside without its pictures: a leaf standing in its gap while shut, a sill while open."""
    r = door.rect
    if not shut:
        screen.fill(tuple(round(v * 0.7) for v in DOOR), rect(pygame.Rect(r.left, r.bottom - 2, r.width, 2)))
        return
    leaf = rect(pygame.Rect(r.left, r.bottom - DOOR_HEIGHT, r.width, DOOR_HEIGHT))
    screen.fill(DOOR, leaf)
    for i in range(1, 4):                       # its boards
        x = leaf.left + leaf.width * i // 4
        pygame.draw.line(screen, tuple(round(v * 0.75) for v in DOOR), (x, leaf.top), (x, leaf.bottom - 1))
    pygame.draw.rect(screen, (34, 24, 18), leaf, 2)


def _draw_wall_tops(screen, interior, rect) -> None:
    floor = interior.floor
    top = floor.top - interior.wall_height - CAP
    left, right = floor.left - CAP, floor.right + CAP
    beams = [pygame.Rect(left, top, right - left, CAP),                       # over the back wall
             pygame.Rect(left, top, CAP, floor.bottom + CAP - top),            # the side walls
             pygame.Rect(floor.right, top, CAP, floor.bottom + CAP - top)]
    x = left
    for gap in sorted(ex.rect for ex in interior.exits if ex.wall == "front"):  # the front wall, its door gaps left open
        beams.append(pygame.Rect(x, floor.bottom, gap.left - x, CAP))
        x = gap.right
    beams.append(pygame.Rect(x, floor.bottom, right - x, CAP))
    lit = tuple(round(v * 1.3) for v in BEAM_TOP)
    for beam in beams:
        if beam.width <= 0:
            continue
        r = rect(beam)
        screen.fill(BEAM_TOP, r)
        pygame.draw.line(screen, lit, r.topleft, (r.right - 1, r.top), 2)


# ---- the light

_glow_cache: Dict[Tuple[int, Tuple[int, int, int]], pygame.Surface] = {}


def _glow(radius_px: int, colour: Tuple[int, int, int]) -> pygame.Surface:
    """A round glow of `colour` at its middle fading to nothing at `radius_px`, for adding; kept per size and
    colour (the callers round the colour, so there are few)."""
    key = (radius_px, colour)
    if key not in _glow_cache:
        if len(_glow_cache) > 256:
            _glow_cache.clear()
        size = max(2, radius_px * 2)
        glow = pygame.Surface((size, size))
        steps = 24
        for i in range(steps, 0, -1):
            f = (1 - i / steps) ** 1.7
            pygame.draw.circle(glow, tuple(round(c * f) for c in colour), (radius_px, radius_px),
                               max(1, round(radius_px * i / steps)))
        _glow_cache[key] = glow
    return _glow_cache[key]


def _quantised(colour, step: int = 6) -> Tuple[int, int, int]:
    return tuple(min(255, max(0, round(c / step) * step)) for c in colour)


def _add_glow(screen: pygame.Surface, centre: Tuple[int, int], radius_px: int, colour) -> None:
    if radius_px > 0:
        glow = _glow(radius_px, _quantised(colour))
        screen.blit(glow, (centre[0] - radius_px, centre[1] - radius_px), special_flags=pygame.BLEND_RGB_ADD)


def _draw_lamp_flame(screen: pygame.Surface, at: Tuple[int, int], scale: float) -> None:
    """A lamp's small flame in its glass: two pixels, the point the lamp's."""
    pixel = max(1, round(scale))
    screen.fill(LAMP_FLAME, pygame.Rect(at[0], at[1] - pixel, pixel, pixel * 2))


def _draw_candle_flame(screen: pygame.Surface, at: Tuple[int, int], scale: float) -> None:
    pixel = max(1, round(scale))
    for x, y, colour in CANDLE_FLAME:
        screen.fill(colour, pygame.Rect(at[0] + x * pixel, at[1] + y * pixel, pixel, pixel))


def _apply_light(screen, content, interior, art, to_screen, scale, moment, clouds=0.0, storm=0.0,
                 seconds=0.0, shut=frozenset(), fire_lit=True, votive_flames=()) -> None:
    """Multiply the room by its light: the indoor light, the daylight's cones, the fire's and candles' glow."""
    light = pygame.Surface(content.size)
    share = interior.indoor_share if interior.indoor_share is not None else INDOOR_SHARE
    light.fill(indoor_light(moment, share))
    origin = content.topleft
    colours = {'window': window_light(moment, clouds, storm), 'hole': window_light(moment, clouds, storm, False),
               'door': door_light(moment, clouds, storm)}
    for kind, cone, window_id in art.cones:
        colour = colours[kind]
        if not any(colour) or window_id in shut:
            continue
        lit = cone.at(scale).copy()
        lit.fill(colour, special_flags=pygame.BLEND_RGB_MULT)
        x, y = to_screen(*cone.pos)
        light.blit(lit, (x - origin[0], y - origin[1]), special_flags=pygame.BLEND_RGB_ADD)
    hearth = interior.piece_used_as("hearth")
    if hearth is not None and fire_lit:
        radius, colour = hearth_light(moment)
        strength = flicker(seconds)
        radius_px = round(radius * scale * (1 + (strength - 1) * 0.3))
        cx, cy = to_screen(hearth.rect.centerx, hearth.rect.centery - 6)
        glow = _glow(radius_px, _quantised(tuple(c * strength for c in colour)))
        light.blit(glow, (cx - origin[0] - radius_px, cy - origin[1] - radius_px), special_flags=pygame.BLEND_RGB_ADD)
    for window in interior.side_windows:           # the daylight beside each side window
        radius, colour = side_glow(window.side, moment, clouds, storm)
        x = interior.floor.right - 10 if window.side == "right" else interior.floor.left + 10
        cx, cy = to_screen(x, window.y)
        radius_px = round(radius * scale)
        light.blit(_glow(radius_px, _quantised(colour)), (cx - origin[0] - radius_px, cy - origin[1] - radius_px),
                   special_flags=pygame.BLEND_RGB_ADD)
    add_patches(light, origin, to_screen, scale, interior.floor.right, interior.side_windows, moment, clouds, storm)
    radius, colour = LAMP
    for x, y in art.lamps:
        cx, cy = to_screen(x, y)
        radius_px = round(radius * scale)
        lit = _quantised(tuple(c * lamp_strength(seconds) for c in colour))
        light.blit(_glow(radius_px, lit), (cx - origin[0] - radius_px, cy - origin[1] - radius_px),
                   special_flags=pygame.BLEND_RGB_ADD)
    if interior.wall_glows and kitchen_lit(moment):     # the kitchen's fire through the hatch
        radius, colour = KITCHEN
        strength = flicker(seconds * 0.6 + 17.0)
        radius_px = round(radius * scale)
        for x, y in interior.wall_glows:
            cx, cy = to_screen(x, y)
            glow = _glow(radius_px, _quantised(tuple(c * strength for c in colour)))
            light.blit(glow, (cx - origin[0] - radius_px, cy - origin[1] - radius_px),
                       special_flags=pygame.BLEND_RGB_ADD)
    if candles_lit(moment):
        radius, colour = CANDLE
        for x, y in art.candles:
            cx, cy = to_screen(x, y)
            radius_px = round(radius * scale)
            light.blit(_glow(radius_px, colour), (cx - origin[0] - radius_px, cy - origin[1] - radius_px),
                       special_flags=pygame.BLEND_RGB_ADD)
    if votive_flames:                               # the votive candles together, flickering a little
        radius, colour = VOTIVE_LIGHT
        radius_px = round(radius * scale)
        for x, y in votive_flames:
            lit = _quantised(tuple(c * flicker(seconds * 1.3, x) for c in colour))
            cx, cy = to_screen(x, y)
            light.blit(_glow(radius_px, lit), (cx - origin[0] - radius_px, cy - origin[1] - radius_px),
                       special_flags=pygame.BLEND_RGB_ADD)
    screen.blit(light, origin, special_flags=pygame.BLEND_RGB_MULT)
