"""A floating building drawn as it moves on the water (models/afloat.py): lifted and turned about its waterline."""

import math
from typing import Dict, Tuple

import pygame

#: The turned pictures, by the scaled sprite they were turned from and the angle; a few per zoom level
_turned: Dict[Tuple[int, float], Tuple[pygame.Surface, pygame.Surface]] = {}
_MAX_TURNED = 64
#: The turned pictures cut at the still foot line, by the turned picture and the rows kept: the same
#: object each frame, so the glows cached by the picture drawn (house_click_menu.py) are not made anew
_cut: Dict[Tuple[int, int], Tuple[pygame.Surface, pygame.Surface]] = {}


def turned(sprite: pygame.Surface, angle: float) -> pygame.Surface:
    """The sprite turned anticlockwise by angle degrees, kept for the next time."""
    if angle == 0:
        return sprite
    key = (id(sprite), angle)
    kept = _turned.get(key)
    if kept is not None and kept[0] is sprite:
        return kept[1]
    if len(_turned) >= _MAX_TURNED:
        _turned.clear()
    result = pygame.transform.rotozoom(sprite, angle, 1.0)
    _turned[key] = (sprite, result)
    return result


def cut(picture: pygame.Surface, rows: int) -> pygame.Surface:
    """The top `rows` rows of the picture, sharing its pixels, kept for the next time."""
    key = (id(picture), rows)
    kept = _cut.get(key)
    if kept is not None and kept[0] is picture:
        return kept[1]
    if len(_cut) >= _MAX_TURNED:
        _cut.clear()
    result = picture.subsurface((0, 0, picture.get_width(), rows))
    _cut[key] = (picture, result)
    return result


def afloat_pose(sprite: pygame.Surface, draw_x: float, draw_y: float, bob_px: float,
                angle: float) -> Tuple[pygame.Surface, Tuple[int, int]]:
    """The picture to draw and where, for a sprite drawn at (draw_x, draw_y) when still, lifted by
    bob_px screen px and turned by angle degrees about the middle of its foot.

    Nothing is drawn below the still foot line: a boat moored against a quay would otherwise dip its
    low corner, and its bob, over the quay's edge. The picture is cut there as a subsurface, which
    shares the turned picture's pixels, so it costs nothing per frame; on open water the cut-off
    pixel or two sink under the waterline."""
    w, h = sprite.get_size()
    picture = turned(sprite, angle)
    # The foot's middle, from the sprite's centre, turned with it (y down: anticlockwise on the screen)
    a = math.radians(angle)
    pivot_x, pivot_y = (h / 2) * math.sin(a), (h / 2) * math.cos(a)
    centre_x = draw_x + w / 2 - pivot_x
    centre_y = draw_y + h + bob_px - pivot_y
    x, y = round(centre_x - picture.get_width() / 2), round(centre_y - picture.get_height() / 2)
    visible = round(draw_y + h) - y
    if visible < picture.get_height():
        picture = cut(picture, max(1, visible))
    return picture, (x, y)
