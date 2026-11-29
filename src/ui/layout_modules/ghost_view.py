"""Drawing the churchyard ghost (models/ghost.py) on the map.

He goes into the render queue like any townsperson (``ghost_entry``), y-sorted on the ground under him,
so whatever stands in front of him (a gravestone, the wall, the church) hides him: his sprite the one for
the way he heads, one tile wide like the townsfolk (``assets/map_sprites/figurines/spirits/ghost/``, made
in the Sprite Manager's spirits area), see-through by his ``alpha()``, floating ``lift()`` over the ground.

The night would darken him like everything else, so he lights himself: ``ghost_lights`` gives the
lighting overlay (map_view._apply_lighting's ``glows``) his own pale light, exactly where he is still to
be seen after what was drawn in front of him, and a soft cold glow round him on the ground, as a window's
light does. Each sprite is scaled once per zoom.

The mist he comes and goes in (``Ghost.mist``) is drawn over the lit map like the fog (``draw_ghost_mist``,
after ``Fog.draw``), each puff a soft pale blob lit by the scene's light, never darker than ``MIST_NIGHT_MIN``
of it, as he lights it himself.

He is no ``Figurine``, so ``GhostFigure`` (one per ghost, ``ghost_figure``) stands in for him wherever the
click menu and its speech bubbles want one: his drawn sprite's box, his name, whether he is there, and a
line to say from ``sentences_ghost.txt``.
"""

import os
import random
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pygame

from ...models.figurines.humans.npcs.sentences import load_sentences
from ...models.ghost import Ghost, TOUCH_FROM

GHOST_NAME = "Churchyard Ghost"
GHOST_SENTENCE_FILE = "sentences_ghost.txt"

SPRITE_DIR = os.path.join("assets", "map_sprites", "figurines", "spirits", "ghost")
DIRECTIONS = ("front", "left", "right", "back")
WIDTH_TILES = 1.0                 # as wide as a townsperson
SELF_LIGHT = (170, 180, 175)      # added to the night's overlay over him, at full alpha
GLOW_COLOUR = (60, 84, 98)        # added round him to the overlay, at full alpha: the ground he lights
GLOW_SCALE = 3.0                  # the glow's width over his
LEVELS = 16                       # an added blit ignores a surface's alpha: lights are made at so many strengths

_sources: Optional[Dict[str, pygame.Surface]] = None
_scaled: Dict[Tuple[str, int], pygame.Surface] = {}
_glows: Dict[Tuple[int, int], pygame.Surface] = {}
_puffs: Dict[Tuple[int, int, int], pygame.Surface] = {}

MIST_COLOUR = (226, 232, 236)     # a puff of mist in full light
MIST_ALPHA = 200                  # a puff's middle at its thickest
MIST_NIGHT_MIN = 0.5              # the light on it never below this share
PUFF_STEP_PX = 3                  # puff widths are made in steps of this
MAX_PUFF_SURFACES = 600

Glow = Tuple[pygame.Surface, Tuple[int, int]]


def _load() -> Dict[str, pygame.Surface]:
    global _sources
    if _sources is None:
        _sources = {}
        for direction in DIRECTIONS:
            path = os.path.join(SPRITE_DIR, f"ghost_{direction}_static.png")
            try:
                image = pygame.image.load(path).convert_alpha()
            except (pygame.error, FileNotFoundError):
                continue
            _sources[direction] = image.subsurface(image.get_bounding_rect()).copy()
    return _sources


def _sprite(direction: str, width: int) -> Optional[pygame.Surface]:
    sources = _load()
    source = sources.get(direction) or sources.get("front")
    if source is None:
        return None
    key = (direction, width)
    if key not in _scaled:
        height = max(1, round(source.get_height() * width / source.get_width()))
        _scaled[key] = pygame.transform.smoothscale(source, (width, height))
    return _scaled[key]


def _glow(width: int, level: int) -> pygame.Surface:
    """A soft round glow `width` across at `level` of LEVELS, to add to the overlay."""
    key = (width, level)
    if key not in _glows:
        glow = pygame.Surface((width, width))
        glow.fill((0, 0, 0))
        steps = 12
        for i in range(steps):
            share = (i + 1) / steps
            colour = tuple(round(c * share * share * level / LEVELS) for c in GLOW_COLOUR)
            radius = max(1, round(width / 2 * (1 - i / steps)))
            pygame.draw.circle(glow, colour, (width // 2, width // 2), radius)
        _glows[key] = glow
    return _glows[key]


def ghost_entry(ghost: Optional[Ghost], camera, offset_x: int, offset_y: int,
                tile_size: int) -> Optional[Dict[str, Any]]:
    """His render-queue entry, sorted on the ground under him; None while he is not there or off screen."""
    if ghost is None or not ghost.visible:
        return None
    alpha = ghost.alpha()
    if alpha <= 0.0:
        return None
    sprite = _sprite(ghost.facing, max(4, round(WIDTH_TILES * tile_size * camera.zoom)))
    if sprite is None:
        return None
    foot_x, foot_y = camera.apply(ghost.x, ghost.y - ghost.lift())
    left = round(foot_x - sprite.get_width() / 2 + offset_x)
    top = round(foot_y - sprite.get_height() + offset_y)
    if (left + sprite.get_width() < offset_x or left > camera.screen_width + offset_x
            or top + sprite.get_height() < offset_y or top > camera.screen_height + offset_y):
        return None
    sprite.set_alpha(round(255 * alpha))
    return {'sprite': sprite, 'pos': (left, top), 'y_sort': ghost.y, 'ghost': alpha,
            'owner': ghost_figure(ghost, tile_size)}


def _seen_mask(entry: Dict[str, Any], render_queue: Sequence[Dict[str, Any]]) -> pygame.mask.Mask:
    """His painted pixels less those covered by what the (sorted) queue draws after him."""
    sprite = entry['sprite']
    left, top = (round(v) for v in entry['pos'])
    mask = pygame.mask.from_surface(sprite, 40)
    area = pygame.Rect(left, top, *sprite.get_size())
    after = False
    for obj in render_queue:
        if obj is entry:
            after = True
            continue
        if not after or obj.get('flags'):            # lights cover nothing
            continue
        other = obj['sprite']
        ox, oy = (round(v) for v in obj['pos'])
        overlap = area.clip(pygame.Rect(ox, oy, *other.get_size()))
        if not overlap.w or not overlap.h:
            continue
        part = other.subsurface(overlap.move(-ox, -oy))
        mask.erase(pygame.mask.from_surface(part, 127), (overlap.x - left, overlap.y - top))
    return mask


def ghost_lights(entry: Optional[Dict[str, Any]], render_queue: Sequence[Dict[str, Any]]) -> List[Glow]:
    """What he adds to the night's overlay, (surface, screen position): his own light where he is seen,
    and a glow round him."""
    if entry is None:
        return []
    alpha = entry['ghost']
    level = max(0, min(LEVELS, round(LEVELS * alpha)))
    if not level:
        return []
    sprite = entry['sprite']
    left, top = (round(v) for v in entry['pos'])
    colour = tuple(round(c * level / LEVELS) for c in SELF_LIGHT)
    light = _seen_mask(entry, render_queue).to_surface(setcolor=colour + (255,), unsetcolor=(0, 0, 0, 255))
    glow = _glow(max(8, round(sprite.get_width() * GLOW_SCALE)), level)
    centre = (left + sprite.get_width() // 2, top + sprite.get_height() * 3 // 5)
    return [(glow, glow.get_rect(center=centre).topleft), (light, (left, top))]


def _puff_surface(width: int, level: int, bright: int) -> pygame.Surface:
    """A soft round puff `width` across, at `level` of LEVELS thick and `bright` of LEVELS light."""
    key = (width, level, bright)
    surface = _puffs.get(key)
    if surface is None:
        if len(_puffs) > MAX_PUFF_SURFACES:
            _puffs.clear()
        colour = tuple(round(c * bright / LEVELS) for c in MIST_COLOUR)
        surface = pygame.Surface((width, width), pygame.SRCALPHA)
        surface.fill(colour + (0,))
        steps = 10
        centre = width // 2
        for i in range(steps):                            # the rim first, each disc over the last
            share = (i + 1) / steps                       # to 1 in the middle
            alpha = round(MIST_ALPHA * share * share * level / LEVELS)
            radius = max(1, round(width / 2 * (1 - i / steps)))
            pygame.draw.circle(surface, colour + (alpha,), (centre, centre), radius)
        _puffs[key] = surface
    return surface


def draw_ghost_mist(screen: pygame.Surface, ghost: Optional[Ghost], camera, offset_x: int, offset_y: int,
                    ambient: Tuple[int, int, int]) -> None:
    """Draw the puffs of mist he comes and goes in, over the lit map, lit by `ambient`."""
    if ghost is None or not ghost.mist:
        return
    light = max(MIST_NIGHT_MIN, sum(ambient) / (3 * 255))
    bright = max(1, min(LEVELS, round(LEVELS * light)))
    for puff in ghost.mist:
        level = round(LEVELS * puff.strength())
        if level <= 0:
            continue
        width = max(PUFF_STEP_PX, round(puff.width() * camera.zoom / PUFF_STEP_PX) * PUFF_STEP_PX)
        centre_x, centre_y = camera.apply(puff.x, puff.y)
        left = round(centre_x - width / 2 + offset_x)
        top = round(centre_y - width / 2 + offset_y)
        if (left + width < offset_x or left > camera.screen_width + offset_x
                or top + width < offset_y or top > camera.screen_height + offset_y):
            continue
        screen.blit(_puff_surface(width, level, bright), (left, top))


class GhostFigure:
    """The ghost as the click menu and its speech bubbles see a figurine (figurine_bubbles.py).

    His box is his drawn sprite at zoom 1, standing on his bobbing wisp; he is hidden while not there
    enough to touch (``TOUCH_FROM``) or once laid for the night.
    """

    display_name = GHOST_NAME
    sprite_draw_offset = (0, 0)

    def __init__(self, ghost: Ghost, tile_size: int) -> None:
        self.ghost = ghost
        self.tile_size = tile_size
        self.last_line: Optional[str] = None

    def _get_scaled_sprite(self, zoom: float) -> pygame.Surface:
        sprite = _sprite(self.ghost.facing, max(4, round(WIDTH_TILES * self.tile_size * zoom)))
        return sprite if sprite is not None else pygame.Surface((self.tile_size, self.tile_size), pygame.SRCALPHA)

    @property
    def width(self) -> float:
        return self._get_scaled_sprite(1.0).get_width()

    @property
    def height(self) -> float:
        return self._get_scaled_sprite(1.0).get_height()

    @property
    def x(self) -> float:
        return self.ghost.x - self.width / 2

    @property
    def y(self) -> float:
        return self.ghost.y - self.ghost.lift() - self.height

    @property
    def y_sort(self) -> float:
        return self.ghost.y

    @property
    def collision_rect(self) -> pygame.Rect:
        """Where he would stand, for the distance to the player."""
        half = self.tile_size / 4
        return pygame.Rect(round(self.ghost.x - half), round(self.ghost.y - half), round(half * 2), round(half))

    @property
    def is_hidden(self) -> bool:
        return self.ghost.banished or self.ghost.opacity < TOUCH_FROM

    @property
    def talking_to(self) -> object:
        return self.ghost.talking_to

    @talking_to.setter
    def talking_to(self, who: object) -> None:
        self.ghost.talking_to = who

    def chat_line(self) -> str:
        """Something he says, never the same line twice in a row; he says only one a night."""
        self.ghost.say_piece()
        lines = [line for line in load_sentences(GHOST_SENTENCE_FILE) if line != self.last_line]
        self.last_line = random.choice(lines) if lines else "Ooooh..."
        return self.last_line


_figure: Optional[GhostFigure] = None


def ghost_figure(ghost: Optional[Ghost], tile_size: int) -> Optional[GhostFigure]:
    """The one GhostFigure for `ghost` (the same object each time, as hovering compares by identity)."""
    global _figure
    if ghost is None:
        return None
    if _figure is None or _figure.ghost is not ghost or _figure.tile_size != tile_size:
        _figure = GhostFigure(ghost, tile_size)
    return _figure
