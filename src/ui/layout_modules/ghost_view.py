"""Drawing the churchyard ghost (models/ghost.py) on the map.

He goes into the render queue like any townsperson (``ghost_entry``), y-sorted on the ground under him,
so whatever stands in front of him (a gravestone, the wall, the church) hides him: his sprite the one for
the way he heads, one tile wide like the townsfolk (``assets/map_sprites/figurines/spirits/ghost/``, made
in the Sprite Manager's spirits area), see-through by his ``alpha()``, floating ``lift()`` over the ground.

The night would darken him like everything else, so he lights himself: ``ghost_lights`` gives the
lighting overlay (map_view._apply_lighting's ``glows``) his own pale light, exactly where he is still to
be seen after what was drawn in front of him, and a soft cold glow round him on the ground, as a window's
light does. Each sprite is scaled once per zoom.
"""

import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

import pygame

from ...models.ghost import Ghost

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
    return {'sprite': sprite, 'pos': (left, top), 'y_sort': ghost.y, 'ghost': alpha}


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
