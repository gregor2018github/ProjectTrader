"""Drawing the inside of a building the player is in (docs/interiors.md, 3.4).

The room's pictures are painted by code in build_tools/Interior_Painter/ (models/interior/interior_map.py
says which): the floor's tiles, made once into one picture of the floor with the room's slow light and
dark over it, the walls darkening it along their feet and the furniture's shadows; the back wall seen from
the front, the sky behind its windows; the furniture and partitions sorted with the player on their feet
(a partition in strips, each sorted on the floor under it); the walls' tops over everyone; then the
light, and last what gives light (the fire). What has no picture yet is drawn as a plain box, as in
Phase 1. Every picture is scaled once per zoom, without smoothing.

The room is centred in the view when it is smaller than the view; a bigger one follows the player. The
light inside follows the daylight, darker than outside, with a warm glow round the hearth.
"""

import random
import zlib
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

import pygame

from ...config.colors import BLACK, DARK_BROWN, SANDY_BROWN
from ...config.constants import TILE_SIZE
from ...models.daylight import ambient_light
from .drowsy_view import draw_drowsy_view
from .effect_circles import draw_effect_circles

if TYPE_CHECKING:
    from ...game_state import GameState
    from ...models.interior.interior_map import InteriorMap, Piece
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
#: The light indoors: the daylight outside times this, never darker than NIGHT_LIGHT
INDOOR_SHARE = 0.62
NIGHT_LIGHT = (34, 34, 52)
HEARTH_GLOW = (150, 90, 40)
HEARTH_GLOW_RADIUS = 150                 # px of the room's own
#: The floor's slow light and dark (so the tiles' repeats do not show): one value every ROOM_SHADE_CELL px
ROOM_SHADE_CELL = 64
ROOM_SHADE = (0.86, 1.06)
SHADOW_ALPHA = 60                        # of what stands on the floor
STRIP_PX = 8                             # a partition is drawn in strips this high, each sorted on its own

_glow_cache: Dict[int, pygame.Surface] = {}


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


def indoor_light(moment) -> Tuple[int, int, int]:
    """The light in a room by the hour: the daylight dimmed, a dark blue at night."""
    outside = ambient_light(moment)
    return tuple(max(night, round(v * INDOOR_SHARE)) for v, night in zip(outside, NIGHT_LIGHT))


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
        #: the pieces without a picture yet, drawn as boxes
        self.boxes: List['Piece'] = []
        self._load()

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
        wall = picture(interior.back_wall)
        if wall is not None:
            self.back_wall = Sprite(wall, (interior.floor.left, interior.floor.top - interior.wall_height))
        tops = picture(interior.wall_tops)
        if tops is not None:
            self.wall_tops = Sprite(tops, (0, 0))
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
            else:
                self.standing.append((piece.sort_y, Sprite(image, (x, y))))
            glow = picture(piece.glow)
            if glow is not None:
                self.glows.append(Sprite(glow, piece.glow_pos))

    def _make_floor(self, picture) -> pygame.Surface:
        """The floor's tiles in one picture as big as the room, the exits' sills, shaded and shadowed."""
        interior = self.interior
        tile = interior.tile_size
        floor = pygame.Surface(interior.pixel_size, pygame.SRCALPHA)
        for (col, row), (path, rect) in interior.floor_tiles.items():
            sheet = picture(path)
            if sheet is not None:
                floor.blit(sheet, (col * tile, row * tile), pygame.Rect(rect))
        _room_shading(floor, interior)
        _ambient_occlusion(floor, interior.floor)
        for ex in interior.exits:
            sill = picture(ex.threshold)
            if sill is not None:
                floor.blit(sill, ex.rect.topleft)
            _fade_out(floor, ex.rect)
        for piece in interior.pieces:
            if piece.image is None or piece.flat or not piece.solid or piece.kind == "partition":
                continue
            image = picture(piece.image)
            width = image.get_width() if image is not None else piece.rect.width
            shadow = pygame.Surface((width + 6, 12), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, SHADOW_ALPHA), shadow.get_rect())
            floor.blit(shadow, (round(piece.image_pos[0]) - 1, piece.sort_y - 7))
        return floor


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


def _fade_out(floor: pygame.Surface, rect: pygame.Rect) -> None:
    """The way out darkening into the night beyond the door."""
    fade = pygame.Surface(rect.size, pygame.SRCALPHA)
    for y in range(rect.height):
        a = max(0, min(255, round(255 * (y / rect.height) ** 0.8)))
        pygame.draw.line(fade, (0, 0, 0, a), (0, y), (rect.width, y))
    floor.blit(fade, rect.topleft)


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

    def draw_player() -> None:
        sprite = player._get_scaled_sprite(camera.zoom)
        dx, dy = player.sprite_draw_offset
        screen.blit(sprite, to_screen(player.x + dx, player.y + dy))

    _draw_room(screen, content, interior, art, to_screen, scale, game_state.date, player.feet[1], draw_player)

    # Worn out, the view narrows round the player here too (models/drowsiness.py)
    game = game_state.game
    player_model = getattr(game, "player", None)
    if player_model is not None:
        centre = to_screen(player.x + player.width / 2, player.y + player.height / 2)
        draw_drowsy_view(screen, content, centre, getattr(game, "drowsiness", None), player_model.tiredness)
    draw_effect_circles(screen, content, game_state)
    screen.set_clip(old_clip)


def _draw_room(screen: pygame.Surface, content: pygame.Rect, interior: 'InteriorMap', art: RoomArt,
               to_screen, scale: float, moment, player_y: Optional[float] = None, draw_player=None) -> None:
    """The room as it is at `moment`, onto `content`: everything but the drowsy view and the circles.
    The player, if `draw_player` is given, stands at `player_y` among the furniture."""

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
    _draw_sky(screen, interior, rect, moment)
    if art.back_wall is not None:
        put(art.back_wall)
    else:
        _draw_back_wall(screen, interior, rect)

    # Furniture, partitions and the player, in order of where they stand
    queue = [(sort_y, sprite) for sort_y, sprite in art.standing]
    queue += [(piece.sort_y, piece) for piece in art.boxes]
    if draw_player is not None:
        queue.append((player_y, None))
    for _, thing in sorted(queue, key=lambda entry: entry[0]):
        if thing is None:
            draw_player()
        elif isinstance(thing, Sprite):
            put(thing)
        else:
            _draw_box(screen, thing, rect)

    if art.wall_tops is not None:
        put(art.wall_tops)
    else:
        _draw_wall_tops(screen, interior, rect)
    _apply_light(screen, content, interior, to_screen, scale, moment)
    for glow in art.glows:                     # what gives light is not darkened by it
        put(glow)


def room_picture(interior: 'InteriorMap', moment, scale: float = 1.0) -> pygame.Surface:
    """The whole room at `moment`, `scale` times its own size, with nobody in it (the Sprite Manager's
    room preview, build_tools/Sprite_Manager/view_interiors.py)."""
    w, h = interior.pixel_size
    picture = pygame.Surface((round(w * scale), round(h * scale)))
    picture.fill(BLACK)

    def to_screen(x: float, y: float) -> Tuple[int, int]:
        return round(x * scale), round(y * scale)

    _draw_room(picture, picture.get_rect(), interior, art_for(interior), to_screen, scale, moment)
    return picture


def _draw_sky(screen, interior, rect, moment) -> None:
    """The sky behind the windows the sky shows through: by the daylight, a field's edge at its foot by day."""
    light = min(1.0, sum(ambient_light(moment)) / (3 * 230))
    sky = tuple(round(n + (d - n) * light) for d, n in zip(SKY_DAY, SKY_NIGHT))
    for window in interior.windows:
        if not window.shows_sky:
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


def _draw_wall_tops(screen, interior, rect) -> None:
    floor = interior.floor
    top = floor.top - interior.wall_height - CAP
    left, right = floor.left - CAP, floor.right + CAP
    beams = [pygame.Rect(left, top, right - left, CAP),                       # over the back wall
             pygame.Rect(left, top, CAP, floor.bottom + CAP - top),            # the side walls
             pygame.Rect(floor.right, top, CAP, floor.bottom + CAP - top)]
    x = left
    for gap in sorted(ex.rect for ex in interior.exits):                      # the front wall, its door gaps left open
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

def _glow(radius_px: int) -> pygame.Surface:
    if radius_px not in _glow_cache:
        size = radius_px * 2
        glow = pygame.Surface((size, size))
        steps = 24
        for i in range(steps, 0, -1):
            f = (1 - i / steps) ** 1.7
            colour = tuple(round(c * f) for c in HEARTH_GLOW)
            pygame.draw.circle(glow, colour, (radius_px, radius_px), round(radius_px * i / steps))
        _glow_cache[radius_px] = glow
    return _glow_cache[radius_px]


def _apply_light(screen, content, interior, to_screen, scale, moment) -> None:
    light = pygame.Surface(content.size)
    light.fill(indoor_light(moment))
    hearth = interior.piece_used_as("hearth")
    if hearth is not None:
        radius = round(HEARTH_GLOW_RADIUS * scale)
        cx, cy = to_screen(*hearth.rect.center)
        light.blit(_glow(radius), (cx - content.left - radius, cy - content.top - radius),
                   special_flags=pygame.BLEND_RGB_ADD)
    screen.blit(light, content.topleft, special_flags=pygame.BLEND_RGB_MULT)
