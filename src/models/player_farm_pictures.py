"""The pictures of the player's farm on the map: the sprites it borrows, and placeholders drawn by code.

What has a sprite uses it: the coops (``House_56`` small, ``House_58`` medium,
``House_57`` large, each scaled to its footprint), the troughs (``troughs/``,
grain, water, bread, herbs, fish and meat), the fence (``fences/farm_fence/``, one tile a piece, painted
by ``wood_fence_painter.py farm_fence``). What has none yet is drawn here and
listed in ``docs/chicken_farm.md`` for the artist:

- ``water_barrel`` and ``well`` (``barrel_picture``, ``well_picture``);
- the farm gate, shut and open (``gate_pictures``: the fence piece in fresher
  wood, and the same with its rails taken out);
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
FENCE_H = "fences/farm_fence/farm_fence_h1.png"
FENCE_V = "fences/farm_fence/farm_fence_v1.png"
TROUGH_EMPTY = "troughs/trough_empty.png"
#: The chicken pen's long piece down the picture, whose rail is borrowed for the farm's one-tile piece
#: (the painter's one-tile piece shows only its post): the strip of rail between two of its posts
RAIL_SOURCE = "fences/chicken_fence/chicken_fence_v6.png"
RAIL_STRIP = pygame.Rect(29, 56, 10, 24)

#: Where a fence piece's first post stands in its picture, px: (x of its middle, y of its foot). A piece
#: across has a post at each end, one tile apart; a piece down the picture shows only its top post (the
#: rails run behind the posts), its bottom one being the next piece's
FENCE_H_POST = (16, 49)
FENCE_V_POST = (32, 56)

#: How much of a picture shows while it is being built
CONSTRUCTION_ALPHA = 110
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
    "coop_small": CoopSprite("House_56.png", (90, 250), (90, 140)),
    "coop_medium": CoopSprite("House_58.png", (245, 333), (245, 251), (30, 256)),
    "coop_large": CoopSprite("House_57.png", (200, 144), (165, 108)),
}


def load(file_name: str) -> Optional[pygame.Surface]:
    path = os.path.join(HOUSES, file_name)
    if not os.path.exists(path):
        return None
    image = pygame.image.load(path)
    return image.convert_alpha() if pygame.display.get_surface() is not None else image


def vertical_piece(post: pygame.Surface, rail_source: Optional[pygame.Surface], foot_y: int,
                   tile: int) -> pygame.Surface:
    """A one-tile piece down the picture: its post, and the rail running down from it to the next corner."""
    piece = post.copy()
    if rail_source is None:
        return piece
    strip = rail_source.subsurface(RAIL_STRIP)
    rail = pygame.Surface((strip.get_width(), tile), pygame.SRCALPHA)
    for y in range(0, tile, strip.get_height()):
        rail.blit(strip, (0, y))
    x = post.get_bounding_rect().centerx - strip.get_width() // 2
    piece.blit(rail, (x, foot_y - 2))
    piece.blit(post, (0, 0))
    return piece


def barrel_picture(tile: int) -> pygame.Surface:
    """A rain barrel standing on a tile: staves, two iron hoops, water at the top."""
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
    """A stone well with a little roof and a bucket on its rope."""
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


def gate_pictures(fence: pygame.Surface, gap: pygame.Rect) -> Tuple[pygame.Surface, pygame.Surface]:
    """(shut, open) of a one-tile gate from a fence piece: shut in fresher wood, open with the rails in
    `gap` (between its posts, picture pixels) taken out."""
    shut = fence.copy()
    shut.fill((40, 30, 10, 0), special_flags=pygame.BLEND_RGBA_ADD)
    opened = fence.copy()
    opened.fill((0, 0, 0, 0), gap)
    return shut, opened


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
