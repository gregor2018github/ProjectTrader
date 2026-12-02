"""Drawing the inside of a building the player is in (docs/interiors.md, 3.4).

Phase 1 draws it in plain placeholder shapes over the interior's Tiled objects (models/interior/):
the floor, the back wall seen from the front with its windows, the walls' tops as dark beams round the
room, black all round, and each piece of furniture as a box of its `Height`, sorted with the player on
their feet. The painted pieces of the look test (build_tools/Interior_Painter/) take their place in
Phase 2 and 3.

The room is centred in the view when it is smaller than the view; a bigger one follows the player.
The light inside follows the daylight, darker than outside, with a warm glow round the hearth.
"""

import math
from typing import TYPE_CHECKING, Any, Dict, Tuple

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

    floor = interior.floor
    _draw_floor(screen, interior, rect, scale)
    _draw_back_wall(screen, interior, rect, game_state.date)

    # Furniture and the player, in order of where they stand
    queue = [(piece.sort_y, piece) for piece in interior.pieces]
    queue.append((player.feet[1], None))
    for _, piece in sorted(queue, key=lambda entry: entry[0]):
        if piece is None:
            sprite = player._get_scaled_sprite(camera.zoom)
            dx, dy = player.sprite_draw_offset
            sx, sy = to_screen(player.x + dx, player.y + dy)
            screen.blit(sprite, (sx, sy))
        else:
            _draw_piece(screen, piece, rect)

    _draw_wall_tops(screen, interior, rect)
    _apply_light(screen, content, interior, to_screen, scale, game_state.date)

    # Worn out, the view narrows round the player here too (models/drowsiness.py)
    game = game_state.game
    player_model = getattr(game, "player", None)
    if player_model is not None:
        centre = to_screen(player.x + player.width / 2, player.y + player.height / 2)
        draw_drowsy_view(screen, content, centre, getattr(game, "drowsiness", None), player_model.tiredness)
    draw_effect_circles(screen, content, game_state)
    screen.set_clip(old_clip)


def _draw_floor(screen, interior, rect, scale) -> None:
    floor = rect(interior.floor)
    screen.fill(EARTH, floor)
    # The tiles faintly marked: a placeholder for the floor's own tiles (Phase 2)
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


def _draw_back_wall(screen, interior, rect, moment) -> None:
    floor = interior.floor
    wall = pygame.Rect(floor.left, floor.top - interior.wall_height, floor.width, interior.wall_height)
    screen.fill(DAUB, rect(wall))
    screen.fill(TIMBER, rect(pygame.Rect(wall.left, wall.top, wall.width, 6)))                 # the wall plate
    screen.fill(TIMBER, rect(pygame.Rect(wall.left, wall.bottom - 16, wall.width, 6)))         # the sill beam
    screen.fill(STONE, rect(pygame.Rect(wall.left, wall.bottom - 10, wall.width, 10)))         # the footing
    posts = [wall.left, wall.right - 8] + [p.rect.centerx - 4 for p in interior.pieces if p.kind == "partition"]
    for x in posts:
        screen.fill(TIMBER, rect(pygame.Rect(x, wall.top, 8, wall.height - 10)))
    light = min(1.0, sum(ambient_light(moment)) / (3 * 230))
    sky = tuple(round(n + (d - n) * light) for d, n in zip(SKY_DAY, SKY_NIGHT))
    for window in interior.windows:
        frame = rect(window.inflate(6, 6))
        screen.fill(TIMBER, frame)
        screen.fill(sky, rect(window))


def _draw_piece(screen, piece: 'Piece', rect) -> None:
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
