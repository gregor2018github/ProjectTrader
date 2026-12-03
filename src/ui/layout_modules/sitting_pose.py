"""A figure sitting, made from its standing sprite: the four ways it faces, folded at the hips (models/interior/seats.py).

Every figure is drawn from the same chibi, so its hips and knees are at the same share of its height, whoever
it is (`HIP`, `KNEE`, measured on the player and the townsfolk, men and women in skirts alike). Below the hips
the sprite is cut into three: the thighs (hips to knees), the shins and feet (knees down), and what hangs over
the thighs beside the legs (the hands, a scroll, a purse), which stays with the body. Then by the way it faces:

    front    the thighs come towards the viewer: their band squashed to `FRONT_THIGH` of its height, a short
             lap, the shins standing under it as they were
    left,    the thighs lie level: their band squashed to `SIDE_THIGH` of its height and stretched `SIDE_REACH`
    right    forward into a lap, the shins moved forward under the knees (the art a little turned, as the
             player's own side sprites are, does no harm: only the legs' columns are moved)
    back     seen from behind the legs are hidden by the body: only down to the hips, and `TAIL` more
    tucked   facing front with the legs under a table: as from behind, the table hides the rest

The legs' columns are those the shins and feet fill. The hands and props beside them are drawn last, over the
lap. `seated` first smooths the whole standing sprite down to the room's size exactly as the walkers' frames
are, and folds that: so the body is as sharp as theirs (folding the big sprite and smoothing the cut-out after
shifted its pixels against the smoothing's grid and blurred it), and the lap is squashed pixel for pixel.
Each pose's hips (`hip`) are where the seat's hips go: the same row of the body in every pose, so a figure
turning on a seat keeps its head at one height.
"""

from dataclasses import dataclass
from typing import Callable, Dict, Optional, Tuple

import pygame

#: Where the hips (the seat of the trousers) and the knees are, as a share of the figure's painted height
HIP, KNEE = 0.78, 0.89
#: Seen from the front, the thighs' band squashed to this share of its height
FRONT_THIGH = 0.25
#: Seen from the side, the thighs' band squashed to this share of its height, and stretched forward this share
SIDE_THIGH = 0.55
SIDE_REACH = 0.9
#: How far the shins' top goes up into the lap seen from the side, as a share of the lap's height
SIDE_KNEE_OVERLAP = 0.4
#: Seen from behind, or tucked under a table, how much below the hips is still drawn (share of the height)
TAIL = 0.04


@dataclass
class Pose:
    """A sitting picture and where its hips are in it, in its own pixels."""
    surface: pygame.Surface
    hip: Tuple[float, float]


def _band(image: pygame.Surface, top: int, bottom: int) -> pygame.Surface:
    """Rows top to bottom of `image`, as a picture of their own (a copy)."""
    band = pygame.Surface((image.get_width(), max(1, bottom - top)), pygame.SRCALPHA)
    band.blit(image, (0, -top))
    return band


def _split_columns(band: pygame.Surface, x0: int, x1: int) -> Tuple[pygame.Surface, pygame.Surface]:
    """The band's legs (columns x0 to x1, the rest clear) and what is beside them (those columns clear)."""
    legs = pygame.Surface(band.get_size(), pygame.SRCALPHA)
    legs.blit(band, (x0, 0), pygame.Rect(x0, 0, x1 - x0, band.get_height()))
    beside = band.copy()
    beside.fill((0, 0, 0, 0), pygame.Rect(x0, 0, x1 - x0, band.get_height()))
    return legs, beside


def _leg_columns(shins: pygame.Surface) -> Tuple[int, int]:
    """The columns the shins and feet fill."""
    box = shins.get_bounding_rect()
    if box.width == 0:
        return 0, shins.get_width()
    return box.left, box.right


def sitting_pose(image: pygame.Surface, facing: str, tucked: bool = False) -> Pose:
    """The standing sprite `image` (any size, its figure standing on its painted bottom) folded to sit,
    facing `facing` (front, back, left, right); `tucked`: facing front with the legs under a table."""
    box = image.get_bounding_rect()
    if box.height < 4:
        return Pose(image.copy(), (image.get_width() / 2, image.get_height()))
    figure = pygame.Surface(box.size, pygame.SRCALPHA)
    figure.blit(image, (-box.x, -box.y))
    w, h = box.size
    hip, knee = round(HIP * h), round(KNEE * h)
    knee = max(knee, hip + 1)
    upper = _band(figure, 0, hip)
    thighs = _band(figure, hip, knee)
    shins = _band(figure, knee, h)
    x0, x1 = _leg_columns(shins)
    middle = (x0 + x1) / 2

    if facing == "back" or tucked:
        tail = min(h, hip + max(1, round(TAIL * h)))
        canvas = pygame.Surface((w, tail), pygame.SRCALPHA)
        canvas.blit(figure, (0, 0))
        return Pose(canvas, (middle, hip))

    legs, beside = _split_columns(thighs, x0, x1)
    band_h = knee - hip
    if facing in ("left", "right"):
        lap_h = max(1, round(band_h * SIDE_THIGH))
        reach = max(1, round(band_h * SIDE_REACH))
        lap = pygame.transform.scale(legs.subsurface(pygame.Rect(x0, 0, x1 - x0, band_h)),
                                     (x1 - x0 + reach, lap_h))
        shin_top = hip + round(lap_h * (1 - SIDE_KNEE_OVERLAP))
        height = shin_top + (h - knee)
        canvas = pygame.Surface((w + reach, height), pygame.SRCALPHA)
        body_x = reach if facing == "left" else 0               # the body moves over to leave the lap room
        shins_x = body_x + (-reach if facing == "left" else reach)
        canvas.blit(shins, (shins_x, shin_top))
        canvas.blit(lap, (body_x + x0 - (reach if facing == "left" else 0), hip))
        canvas.blit(upper, (body_x, 0))
        canvas.blit(beside, (body_x, hip))
        return Pose(canvas, (body_x + middle, hip))

    # front
    lap_h = max(1, round(band_h * FRONT_THIGH))
    lap = pygame.transform.scale(legs, (w, lap_h))
    height = hip + lap_h + (h - knee)
    canvas = pygame.Surface((w, height), pygame.SRCALPHA)
    canvas.blit(shins, (0, hip + lap_h))
    canvas.blit(lap, (0, hip))
    canvas.blit(upper, (0, 0))
    canvas.blit(beside, (0, hip))
    return Pose(canvas, (middle, hip))


def scaled_pose(pose: Pose, factor: float) -> Pose:
    """The pose smoothed down (or up) by `factor`, its hips with it."""
    w, h = pose.surface.get_size()
    size = (max(1, round(w * factor)), max(1, round(h * factor)))
    surface = pygame.transform.smoothscale(pose.surface, size)
    return Pose(surface, (pose.hip[0] * size[0] / w, pose.hip[1] * size[1] / h))


_cache: Dict[Tuple, Optional[Pose]] = {}


def seated(path: str, facing: str, tucked: bool, figure_height: int,
           image_filter: Optional[Callable[[pygame.Surface], pygame.Surface]] = None,
           filter_key: str = "") -> Optional[Pose]:
    """The standing sprite at `path` sitting, in the room's pixels: the whole sprite as tall as `figure_height`
    standing (as the room's figures and the player are drawn), its hips marked. Made once per sprite, facing and
    filter (`image_filter`, `filter_key`: the player's hair). None if the sprite is missing."""
    key = (path, facing, tucked, figure_height, filter_key)
    if key not in _cache:
        try:
            image = pygame.image.load(path).convert_alpha()
        except (pygame.error, FileNotFoundError):
            _cache[key] = None
            return None
        if image_filter is not None:
            image = image_filter(image)
        width = max(1, round(image.get_width() * figure_height / image.get_height()))
        small = pygame.transform.smoothscale(image, (width, figure_height))   # as the walkers' frames
        _cache[key] = sitting_pose(small, facing, tucked)
    return _cache[key]
