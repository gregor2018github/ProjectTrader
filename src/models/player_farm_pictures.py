"""The pictures of the player's farm on the map: the sprites it borrows, and placeholders drawn by code.

What has a sprite uses it: the coops (``House_56`` small, ``House_58`` medium,
``House_57`` large, each scaled to its footprint), the troughs (``troughs/``,
grain, water, bread, herbs, fish and meat), the fence and its gates
(``fences/farm_fence/farm_fence_<h|v><1|2>.png``, ``gates/farm_gate_<h|v><1|2>_<state>.png``: pieces of
1 and 2 tiles with a post at each end, gates of 1 and 2 tiles between gateposts, painted by
``build_tools/Sprite_Manager/farm_fence_painter.py``; ``fence_picture``, ``gate_picture``). What has none
yet is drawn here and listed in ``docs/chicken_farm.md`` for the artist. The water barrel and the well
(``farm_water/water_barrel.png``, ``farm_water/farm_well.png``, painted by
``build_tools/Sprite_Manager/farm_water_painter.py`` after the town's well; ``barrel_picture``,
``well_picture``) are drawn by code here only if their pictures are missing; the barrel has a picture
per level of water, in quarters (``water_barrel_<0..3>.png``, 0 empty, the full one ``water_barrel.png``).

- a trough of a food with no picture of its own (``tinted_feed``: the grain
  picture tinted by ``FOOD_TINTS``; Bread, Herbs, Fish and Meat have theirs,
  painted by ``trough_painter.py``, so this is only a fallback);
- anything being built (``under_construction``: the picture faded, in a
  scaffold of poles).
"""
import os
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import pygame

HOUSES = os.path.join("assets", "map_sprites", "houses")
TROUGH_EMPTY = "troughs/trough_empty.png"
#: The longest fence piece and gate painted, in tiles: a run is drawn in pieces of this, a shorter one at its end
PIECE_TILES = (2, 1)
#: Where the first post's foot stands in each kind of picture, px (x of its middle, y of its foot): a piece
#: across (its left post) or down the picture (its top post), a gate across or down the picture
FENCE_H_POST = (16, 48)
FENCE_V_POST = (32, 48)
GATE_H_POST = (16, 64)
GATE_V_POST = (32, 64)


def fence_picture(way: str, tiles: int) -> str:
    """A fence piece's file in houses/: across ("h") or down the picture ("v"), 1 or 2 tiles long."""
    return f"fences/farm_fence/farm_fence_{way}{tiles}.png"


def gate_picture(way: str, tiles: int, state: str) -> str:
    """A gate's file in houses/: across, state "closed", "open_down" or "open_up"; down the picture,
    "closed" or "open" (swung east; mirrored for west)."""
    return f"gates/farm_gate_{way}{tiles}_{state}.png"

#: How much of a picture shows while it is being built
CONSTRUCTION_ALPHA = 110
#: A plan not started yet: how much of its picture shows, and the cool tint it is shown in
PLAN_ALPHA = 120
PLAN_TINT = (200, 225, 255)
SCAFFOLD = (122, 88, 52)
SCAFFOLD_DARK = (78, 54, 30)

#: The colour a trough of each food is tinted (grain pictures, multiplied); Wheat and Flour are grain
FOOD_TINTS: Dict[str, Tuple[int, int, int]] = {
    "Bread": (235, 190, 130), "Herbs": (120, 190, 90), "Fish": (170, 190, 215), "Meat": (215, 110, 100),
}


@dataclass(frozen=True)
class CoopSprite:
    """A coop's picture and its hen ladder, in the picture's own pixels."""
    file_name: str
    ladder_foot: Tuple[float, float]
    ladder_top: Tuple[float, float]
    nest: Optional[Tuple[float, float]] = None


COOP_SPRITES: Dict[str, CoopSprite] = {
    "coop_small": CoopSprite("House_56.png", (90, 250), (90, 171)),     # the top on the pop hole's sill
    "coop_medium": CoopSprite("House_58.png", (245, 333), (245, 251), (30, 256)),
    "coop_large": CoopSprite("House_57.png", (200, 144), (165, 108)),
}


def load(file_name: str) -> Optional[pygame.Surface]:
    path = os.path.join(HOUSES, file_name)
    if not os.path.exists(path):
        return None
    image = pygame.image.load(path)
    return image.convert_alpha() if pygame.display.get_surface() is not None else image


#: The painted pictures of the barrel and the well, at the map's own TILE_PX a tile
BARREL_FILE = "farm_water/water_barrel.png"
WELL_FILE = "farm_water/farm_well.png"
TILE_PX = 32


def _painted(file_name: str, tile: int) -> Optional[pygame.Surface]:
    """A painted picture, scaled without smoothing from TILE_PX to `tile` a tile."""
    image = load(file_name)
    if image is None or tile == TILE_PX:
        return image
    return pygame.transform.scale_by(image, tile / TILE_PX)


def barrel_level_file(level: int) -> str:
    """The barrel's picture `level` quarters full: water_barrel.png full, water_barrel_<0..3>.png lower."""
    return BARREL_FILE if level >= 4 else f"farm_water/water_barrel_{max(0, level)}.png"


def barrel_picture(tile: int, level: int = 4) -> pygame.Surface:
    """A rain barrel standing on a tile, `level` quarters full: its painted picture, else a stand-in drawn here."""
    painted = _painted(barrel_level_file(level), tile) or _painted(BARREL_FILE, tile)
    if painted is not None:
        return painted
    w, h = tile, int(tile * 1.4)
    surface = pygame.Surface((w, h), pygame.SRCALPHA)
    body = pygame.Rect(5, 8, w - 10, h - 10)
    pygame.draw.ellipse(surface, (60, 42, 24, 90), (3, h - 7, w - 6, 6))
    pygame.draw.rect(surface, (128, 86, 48), body, border_radius=5)
    for x in range(body.left + 4, body.right - 2, 5):
        pygame.draw.line(surface, (100, 66, 36), (x, body.top + 2), (x, body.bottom - 2))
    for y in (body.top + 5, body.bottom - 7):
        pygame.draw.line(surface, (70, 70, 76), (body.left, y), (body.right - 1, y), 2)
    pygame.draw.ellipse(surface, (96, 64, 36), (body.left, body.top - 4, body.width, 8))
    pygame.draw.ellipse(surface, (70, 120, 160), (body.left + 2, body.top - 2, body.width - 4, 5))
    return surface


def well_picture(tile: int) -> pygame.Surface:
    """A stone well with a roof over its windlass: its painted picture, else a stand-in drawn here."""
    painted = _painted(WELL_FILE, tile)
    if painted is not None:
        return painted
    w, h = tile * 2, int(tile * 2.6)
    surface = pygame.Surface((w, h), pygame.SRCALPHA)
    ring = pygame.Rect(6, h - 30, w - 12, 26)
    pygame.draw.ellipse(surface, (50, 50, 50, 90), (4, h - 10, w - 8, 9))
    pygame.draw.rect(surface, (128, 124, 116), ring, border_radius=6)
    for row, y in enumerate(range(ring.top + 4, ring.bottom - 2, 7)):
        for x in range(ring.left + (row % 2) * 5, ring.right, 10):
            pygame.draw.rect(surface, (100, 96, 90), (x, y, 9, 6), 1)
    pygame.draw.ellipse(surface, (40, 60, 80), (ring.left + 4, ring.top - 4, ring.width - 8, 9))
    for x in (ring.left + 4, ring.right - 7):
        pygame.draw.rect(surface, (92, 62, 34), (x, 10, 4, ring.top - 6))
    pygame.draw.polygon(surface, (120, 70, 40), [(2, 16), (w // 2, 0), (w - 2, 16)])
    pygame.draw.line(surface, (70, 50, 30), (w // 2, 12), (w // 2, ring.top - 10))
    pygame.draw.rect(surface, (110, 80, 50), (w // 2 - 4, ring.top - 12, 8, 7))
    return surface


def tinted_feed(picture: pygame.Surface, good: str) -> pygame.Surface:
    """A grain trough's picture coloured for another food (a placeholder)."""
    tint = FOOD_TINTS.get(good)
    if tint is None:
        return picture
    copy = picture.copy()
    # Only the feed, which lies above the trough's wood: its upper band
    band = pygame.Surface((copy.get_width(), copy.get_height() // 2 + 2), pygame.SRCALPHA)
    band.fill((*tint, 255))
    copy.blit(band, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    copy.blit(picture.subsurface((0, copy.get_height() // 2 + 2, copy.get_width(),
                                  copy.get_height() - copy.get_height() // 2 - 2)),
              (0, copy.get_height() // 2 + 2))
    return copy


def planned(picture: pygame.Surface) -> pygame.Surface:
    """A structure only planned: its picture as a faint, cool see-through preview, no scaffold yet."""
    surface = picture.copy()
    surface.fill((*PLAN_TINT, PLAN_ALPHA), special_flags=pygame.BLEND_RGBA_MULT)
    return surface


def under_construction(picture: pygame.Surface, progress: float) -> pygame.Surface:
    """The picture faded, risen as far as it is built, in a scaffold of poles."""
    w, h = picture.get_size()
    surface = pygame.Surface((w, h), pygame.SRCALPHA)
    faded = picture.copy()
    faded.fill((255, 255, 255, CONSTRUCTION_ALPHA), special_flags=pygame.BLEND_RGBA_MULT)
    surface.blit(faded, (0, 0))
    built = max(0.15, min(1.0, progress))
    solid = int(h * built)
    surface.blit(picture, (0, h - solid), pygame.Rect(0, h - solid, w, solid))
    box = picture.get_bounding_rect()
    if box.width < 6 or box.height < 6:
        return surface
    for x in (box.left + 1, box.right - 3, box.centerx):
        pygame.draw.line(surface, SCAFFOLD, (x, box.top), (x, box.bottom - 1), 2)
    for y in range(box.bottom - 8, box.top, -max(8, box.height // 4)):
        pygame.draw.line(surface, SCAFFOLD_DARK, (box.left, y), (box.right - 1, y), 2)
    pygame.draw.line(surface, SCAFFOLD_DARK, (box.left, box.bottom - 2), (box.centerx, box.top + 2), 1)
    return surface
