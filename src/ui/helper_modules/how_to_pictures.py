"""The moving pictures on the tools' and the build mode's how-to sheets (``how_to_sheet.py``).

Each picture plays a short scene over and over by itself, drawn from the time
into its loop alone (``Picture.draw(surf, t)``), so it needs no state and the
same moment always looks the same. They are made of the game's own pieces: the
player swinging the axe or the mallet is the woodhacking minigame's figure
(``chopping_pose.chopper``) swung by the map's own ``Swing``, the trees, the
well, the coop, the fence and the troughs are their map sprites, the pointer
is the tool's own (``cursor.py``'s pictures), and the mouse and the brass
plaques are the minigames' how-to sheets' (``tutorial_sheet.py``). Only the
grass under them is painted here.
"""
import math
import os
import random
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import pygame

from ...config.constants import PICTURES_PATH
from ...models.minigames.tutorial_sheet import (
    BAD, BRASS, BRASS_DARK, BRASS_LIGHT, GOOD, INK, inked, mouse_icon, plaque,
)
from ...models.tree_felling import REST_ANGLE, Swing
from ..layout_modules.chopping_pose import AXE, HAMMER, chopper
from .tool_work import SWINGS

SPRITES = os.path.join("assets", "map_sprites")
TREE = os.path.join(SPRITES, "trees", "Tree_05.png")
TREE_BIG = os.path.join(SPRITES, "trees", "Tree_01.png")
WELL = os.path.join(SPRITES, "houses", "House_16.png")
COOP = os.path.join(SPRITES, "houses", "House_58.png")
FENCE = os.path.join(SPRITES, "houses", "fences", "farm_fence", "farm_fence_h2.png")
TROUGHS = os.path.join(SPRITES, "houses", "troughs")
PLAYER = os.path.join(SPRITES, "figurines", "humans", "player", "player_right_static.png")
WOOD = os.path.join(PICTURES_PATH, "wood_icon.png")
STONE = os.path.join(PICTURES_PATH, "stone_icon.png")

#: The player's height in the pictures, in px
FIGURE_H = 66
GRASS = (98, 134, 60)
GRASS_SPECKS = ((86, 120, 52), (112, 150, 70), (92, 128, 56), (122, 158, 76))
OWNED_WASH = (150, 220, 120, 60)
OWNED_LINE = (240, 220, 150)
CHOSEN_FILL = (235, 180, 60, 120)
PLAN_LINE = (250, 240, 210)
FIT_FILL = (90, 200, 90, 80)
NO_FILL = (220, 70, 60, 90)
WATER = (90, 150, 205)
BAR_BG = (40, 30, 20, 215)
BAR_TEXT = (240, 225, 190)
BUTTON_ON = (150, 110, 60)
BUTTON_OFF = (80, 60, 40)
SLOT_BG = (226, 206, 160)
SLOT_EDGE = (110, 80, 44)
CHIPS = ((214, 178, 126), (176, 132, 82), (232, 204, 150))
DROPS = ((200, 226, 246), (150, 196, 232), (236, 246, 252))

_images: Dict[Tuple[str, Tuple[int, int]], Optional[pygame.Surface]] = {}


def sprite(path: str, height: int = 0, width: int = 0) -> Optional[pygame.Surface]:
    """A picture made `height` (or `width`) px, keeping its shape; loaded and scaled once."""
    key = (path, (width, height))
    if key not in _images:
        try:
            picture = pygame.image.load(path)
            w, h = picture.get_size()
            k = height / h if height else (width / w if width else 1.0)
            _images[key] = pygame.transform.smoothscale(picture, (max(1, round(w * k)), max(1, round(h * k))))
        except (pygame.error, FileNotFoundError):
            _images[key] = None
    return _images[key]


def put(surf: pygame.Surface, picture: Optional[pygame.Surface], midbottom: Tuple[float, float],
        alpha: float = 1.0) -> None:
    """A sprite stood on a point (its foot), see-through by `alpha`."""
    if picture is None or alpha <= 0:
        return
    if alpha < 1:
        picture = picture.copy()
        picture.set_alpha(round(255 * alpha))
    surf.blit(picture, picture.get_rect(midbottom=(round(midbottom[0]), round(midbottom[1]))))


def shadow(surf: pygame.Surface, centre: Tuple[float, float], width: int, height: int = 0) -> None:
    height = height or max(4, width // 4)
    blot = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.ellipse(blot, (20, 30, 10, 70), blot.get_rect())
    surf.blit(blot, blot.get_rect(center=(round(centre[0]), round(centre[1]))))


_grass: Dict[Tuple[int, int], pygame.Surface] = {}


def grass(size: Tuple[int, int]) -> pygame.Surface:
    """A patch of grass, speckled and with a few tufts, the same each time."""
    if size not in _grass:
        ground = pygame.Surface(size)
        ground.fill(GRASS)
        rng = random.Random(7)
        w, h = size
        for _ in range(w * h // 60):
            x, y = rng.randrange(w), rng.randrange(h)
            ground.fill(rng.choice(GRASS_SPECKS), (x, y, 2, 2))
        for _ in range(w * h // 900):
            x, y = rng.randrange(w), rng.randrange(h)
            for dx in (-2, 0, 2):
                pygame.draw.line(ground, (70, 104, 42), (x + dx, y), (x + dx * 2, y - 5))
        _grass[size] = ground
    return _grass[size]


def ease(k: float) -> float:
    k = max(0.0, min(1.0, k))
    return k * k * (3 - 2 * k)


def lerp(a: Tuple[float, float], b: Tuple[float, float], k: float) -> Tuple[float, float]:
    k = ease(k)
    return a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k


def glide(path: Sequence[Tuple[float, Tuple[float, float]]], t: float) -> Tuple[float, float]:
    """Where something moving along (time, point) stops is at `t`: still at each point, eased between."""
    if t <= path[0][0]:
        return path[0][1]
    for (t0, p0), (t1, p1) in zip(path, path[1:]):
        if t < t1:
            return lerp(p0, p1, (t - t0) / (t1 - t0)) if t1 > t0 else p1
    return path[-1][1]


# -- the pointer ----------------------------------------------------------------------------------------------

#: Each pointer: its picture, its height in the pictures, where its tip is (fractions of it), turned by
POINTERS = {
    "hand": ("cursor_1.png", 26, (0.0, 0.0), 0),
    "axe": ("tool_felling_axe.png", 32, (0.06, 0.5), 0),
    "axe_strike": ("tool_felling_axe.png", 32, (0.06, 0.5), -30),
    "hammer": ("tool_building_hammer.png", 30, (0.84, 0.57), 0),
    "bucket": ("tool_bucket.png", 30, (0.19, 0.36), 0),
    "bucket_full": ("tool_bucket_full.png", 30, (0.19, 0.36), 0),
}
_pointers: Dict[str, Tuple[Optional[pygame.Surface], Tuple[float, float]]] = {}


def _pointer(kind: str) -> Tuple[Optional[pygame.Surface], Tuple[float, float]]:
    if kind not in _pointers:
        name, height, (fx, fy), turn = POINTERS[kind]
        picture = sprite(os.path.join(PICTURES_PATH, name), height)
        tip = (0.0, 0.0)
        if picture is not None:
            w, h = picture.get_size()
            dx, dy = (fx - 0.5) * w, (fy - 0.5) * h
            if turn:
                picture = pygame.transform.rotozoom(picture, turn, 1.0)
                a = math.radians(turn)
                dx, dy = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
            tip = (picture.get_width() / 2 + dx, picture.get_height() / 2 + dy)
        _pointers[kind] = (picture, tip)
    return _pointers[kind]


def pointer(surf: pygame.Surface, kind: str, at: Tuple[float, float], pressed: bool = False) -> None:
    """The pointer with its tip at `at`; a ring round the tip while its button is pressed."""
    picture, (tx, ty) = _pointer(kind)
    if pressed:
        pygame.draw.circle(surf, BRASS_LIGHT, (round(at[0]), round(at[1])), 9, 2)
    if picture is not None:
        surf.blit(picture, (round(at[0] - tx), round(at[1] - ty)))


_mice: Dict[bool, pygame.Surface] = {}


def mouse(surf: pygame.Surface, font: pygame.font.Font, pressed: bool, text: str,
          centre: Tuple[int, int]) -> None:
    """The mouse, small, its left button gilded while held, and what it is doing on a plaque under it."""
    if pressed not in _mice:
        icon = mouse_icon(pressed)
        _mice[pressed] = pygame.transform.smoothscale(icon, (icon.get_width() * 2 // 3, icon.get_height() * 2 // 3))
    icon = _mice[pressed]
    rect = icon.get_rect(center=centre)
    surf.blit(icon, rect)
    plaque(surf, font, text, (rect.centerx, rect.bottom + 12))


def verdict(surf: pygame.Surface, font: pygame.font.Font, text: str, good: bool, centre: Tuple[float, float],
            alpha: float = 1.0) -> None:
    label = inked(text, font, GOOD if good else BAD)
    if alpha < 1:
        label.set_alpha(round(255 * max(0.0, alpha)))
    surf.blit(label, label.get_rect(center=(round(centre[0]), round(centre[1]))))


def note(surf: pygame.Surface, font: pygame.font.Font, text: str, centre: Tuple[float, float]) -> None:
    plaque(surf, font, text, centre)


# -- the player ------------------------------------------------------------------------------------------------

def standing(surf: pygame.Surface, feet: Tuple[float, float], hair: Optional[str], facing_right: bool = True) -> None:
    """The player standing, as on the map."""
    picture = _standing(hair, facing_right)
    shadow(surf, feet, 30, 8)
    put(surf, picture, feet)


_standings: Dict[Tuple[Optional[str], bool], Optional[pygame.Surface]] = {}


def _standing(hair: Optional[str], facing_right: bool) -> Optional[pygame.Surface]:
    key = (hair, facing_right)
    if key not in _standings:
        picture = sprite(PLAYER, FIGURE_H)
        if picture is not None and hair:
            try:
                from ...models.figurines.humans.hair import recolour_hair
                picture = recolour_hair(picture, hair)
            except Exception:                                  # the picture as painted, then
                pass
        if picture is not None and not facing_right:
            picture = pygame.transform.flip(picture, True, False)
        _standings[key] = picture
    return _standings[key]


class Swinger:
    """The player swinging a tool as on the map: its swing's length, when it strikes, and the figure at a time."""

    def __init__(self, tool: str, hair: Optional[str]) -> None:
        self.figure = chopper(hair, tool)
        top, pace = SWINGS[tool]
        self.swing = Swing(self.figure.strike_angle, top_angle=top, pace=pace)

    @property
    def length(self) -> float:
        return self.swing.length

    @property
    def strike_at(self) -> float:
        return self.swing.strike_at

    def reach(self) -> float:
        """How far in front of the feet the tool's head lands, in the pictures' px."""
        reach_x, _ = self.figure.blade_from_feet(self.figure.strike_angle)
        return reach_x * FIGURE_H / float(self.figure.standing_scene_height)

    def draw(self, surf: pygame.Surface, feet: Tuple[float, float], swing_t: Optional[float],
             facing_right: bool = True) -> None:
        """The figure, `swing_t` into a swing (None: standing with the tool at rest)."""
        if swing_t is None:
            angle = REST_ANGLE
        else:
            self.swing.t = max(0.0, min(swing_t, self.swing.length))
            angle = self.swing.angle()
        picture, (fx, fy) = self.figure.frame(angle, FIGURE_H, facing_right)
        shadow(surf, feet, 30, 8)
        surf.blit(picture, (round(feet[0] - fx), round(feet[1] - fy)))


def swinging(t: float, start: float, blows: int, length: float, strike_at: float) -> Tuple[Optional[float], int]:
    """Where a run of `blows` swings begun at `start` has got to at `t`: the time into the swing in hand (None
    before or after) and how many blows have landed."""
    if t < start:
        return None, 0
    into = t - start
    index = int(into // length)
    if index >= blows:
        return None, blows
    swing_t = into - index * length
    return swing_t, index + (1 if swing_t >= strike_at else 0)


def since_last_blow(t: float, start: float, blows: int, length: float, strike_at: float) -> float:
    """How long ago the last blow before `t` landed (a large number before the first)."""
    if t < start + strike_at:
        return 99.0
    index = min(blows - 1, int((t - start - strike_at) // length))
    return t - (start + index * length + strike_at)


def bits(surf: pygame.Surface, origin: Tuple[float, float], age: float, colours, seed: int, count: int = 7,
         spread: float = 1.0, up: float = 90.0, life: float = 0.5) -> None:
    """Chips or drops thrown up from a point `age` seconds ago, falling and fading."""
    if age < 0 or age > life:
        return
    rng = random.Random(seed)
    fade = 1 - age / life
    for _ in range(count):
        vx = rng.uniform(-60, 60) * spread
        vy = -rng.uniform(up * 0.5, up)
        x = origin[0] + vx * age
        y = origin[1] + vy * age + 320 * age * age
        size = rng.choice((2, 3))
        colour = rng.choice(colours)
        dot = pygame.Surface((size, size), pygame.SRCALPHA)
        dot.fill((*colour, round(255 * fade)))
        surf.blit(dot, (round(x), round(y)))


def rotate_about(picture: pygame.Surface, pivot: Tuple[float, float], angle: float
                 ) -> Tuple[pygame.Surface, Tuple[float, float]]:
    """The picture turned by `angle` degrees (counter-clockwise) about `pivot` (in its own px), and where its
    top left then is from the pivot."""
    centre = pygame.Vector2(picture.get_rect().center)
    offset = pygame.Vector2(pivot) - centre
    turned = pygame.transform.rotozoom(picture, angle, 1.0)
    new_centre = -offset.rotate(-angle)
    rect = turned.get_rect(center=(new_centre.x, new_centre.y))
    return turned, (rect.x, rect.y)


def tree(surf: pygame.Surface, foot: Tuple[float, float], height: int, lean: float = 0.0, alpha: float = 1.0,
         path: str = TREE) -> None:
    """A tree stood on its trunk's foot, leaning by `lean` degrees (negative: to the right)."""
    picture = sprite(path, height)
    if picture is None:
        return
    if not lean:
        shadow(surf, foot, picture.get_width() // 2, 10)
        put(surf, picture, foot, alpha)
        return
    turned, (dx, dy) = rotate_about(picture, (picture.get_width() / 2, picture.get_height() - 2), lean)
    if alpha < 1:
        turned.set_alpha(round(255 * max(0.0, alpha)))
    surf.blit(turned, (round(foot[0] + dx), round(foot[1] + dy)))


def logs(surf: pygame.Surface, spots: Sequence[Tuple[float, float, float]], alpha: float = 1.0) -> None:
    """Logs of Wood lying on the ground, each (x, y, angle)."""
    picture = sprite(WOOD, 0, 34)
    if picture is None:
        return
    for x, y, angle in spots:
        shadow(surf, (x, y + 4), 30, 7)
        turned = pygame.transform.rotozoom(picture, angle, 1.0)
        if alpha < 1:
            turned.set_alpha(round(255 * alpha))
        surf.blit(turned, turned.get_rect(center=(round(x), round(y))))


def progress_bar(surf: pygame.Surface, centre: Tuple[float, float], width: int, share: float) -> None:
    """The bar over a plan being built, as on the map."""
    rect = pygame.Rect(0, 0, width, 9)
    rect.center = (round(centre[0]), round(centre[1]))
    back = pygame.Surface(rect.size, pygame.SRCALPHA)
    back.fill((40, 30, 20, 200))
    surf.blit(back, rect)
    fill = rect.inflate(-2, -2)
    fill.width = round(fill.width * max(0.0, min(1.0, share)))
    pygame.draw.rect(surf, (225, 180, 70), fill)
    pygame.draw.rect(surf, (250, 230, 170), rect, 1)


def dashed_rect(surf: pygame.Surface, rect: pygame.Rect, colour, dash: int = 6) -> None:
    for x in range(rect.left, rect.right, dash * 2):
        end = min(x + dash, rect.right)
        pygame.draw.line(surf, colour, (x, rect.top), (end, rect.top))
        pygame.draw.line(surf, colour, (x, rect.bottom - 1), (end, rect.bottom - 1))
    for y in range(rect.top, rect.bottom, dash * 2):
        end = min(y + dash, rect.bottom)
        pygame.draw.line(surf, colour, (rect.left, y), (rect.left, end))
        pygame.draw.line(surf, colour, (rect.right - 1, y), (rect.right - 1, end))


def wash(surf: pygame.Surface, rect: pygame.Rect, colour) -> None:
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    layer.fill(colour)
    surf.blit(layer, rect)


def owned_land(surf: pygame.Surface, rect: pygame.Rect) -> None:
    """Land the player owns, as the build mode shows it: washed green and ringed in gold."""
    wash(surf, rect, OWNED_WASH)
    pygame.draw.rect(surf, OWNED_LINE, rect, 2)


def slot(surf: pygame.Surface, rect: pygame.Rect, icon: Optional[pygame.Surface], count: int,
         font: pygame.font.Font, lit: bool = False) -> None:
    """An inventory slot with a good in it and how many."""
    pygame.draw.rect(surf, SLOT_BG, rect, border_radius=3)
    pygame.draw.rect(surf, BRASS_LIGHT if lit else SLOT_EDGE, rect, 3 if lit else 2, border_radius=3)
    if icon is not None and count > 0:
        surf.blit(icon, icon.get_rect(center=(rect.centerx, rect.centery - 4)))
        label = font.render(str(count), True, INK)
        surf.blit(label, label.get_rect(bottomright=(rect.right - 4, rect.bottom - 1)))


def bar_buttons(surf: pygame.Surface, font: pygame.font.Font, labels: Sequence[str], chosen: int,
                top: int = 6) -> List[pygame.Rect]:
    """The build mode's tool row over the top of the picture."""
    w = surf.get_width()
    back = pygame.Surface((w, 30), pygame.SRCALPHA)
    back.fill(BAR_BG)
    surf.blit(back, (0, top - 4))
    gap = 3
    width = (w - 8 - gap * (len(labels) - 1)) // len(labels)
    rects = []
    x = 4
    for index, label in enumerate(labels):
        rect = pygame.Rect(x, top, width, 22)
        pygame.draw.rect(surf, BUTTON_ON if index == chosen else BUTTON_OFF, rect, border_radius=3)
        if index == chosen:
            pygame.draw.rect(surf, BRASS_LIGHT, rect, 1, border_radius=3)
        text = font.render(label, True, BAR_TEXT)
        surf.blit(text, text.get_rect(center=rect.center))
        rects.append(rect)
        x += width + gap
    return rects


# -- the pictures ----------------------------------------------------------------------------------------------

class Picture:
    """A moving picture of a sheet: `length` seconds long, drawn from the time into it."""
    length = 6.0

    def __init__(self, fonts, hair: Optional[str] = None) -> None:
        self.fonts = fonts
        self.hair = hair

    @property
    def small(self) -> pygame.font.Font:
        return self.fonts.font_small

    @property
    def big(self) -> pygame.font.Font:
        return self.fonts.font_grade

    def draw(self, surf: pygame.Surface, t: float) -> None:
        raise NotImplementedError


# The felling axe

class OwnLandPicture(Picture):
    """The axe pointing at a tree on the player's land (yes) and at one beyond it (no)."""
    length = 6.4

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.blit(grass((w, h)), (0, 0))
        land = pygame.Rect(10, 18, w // 2 - 10, h - 36)
        owned_land(surf, land)
        note(surf, self.small, "Your land", (land.centerx, land.bottom - 14))
        mine, other = (land.centerx, h - 46), (w * 3 // 4 + 8, h - 46)
        tree(surf, mine, 120)
        tree(surf, other, 120)
        path = ((0.4, (w // 2, h - 8)), (1.2, (mine[0] - 6, mine[1] - 30)), (3.0, (mine[0] - 6, mine[1] - 30)),
                (3.8, (other[0] - 6, other[1] - 30)), (5.8, (other[0] - 6, other[1] - 30)), (6.4, (w // 2, h - 8)))
        at = glide(path, t)
        if 1.2 <= t < 3.0:
            verdict(surf, self.big, "Yours to fell", True, (mine[0], 52))
        elif 3.8 <= t < 5.8:
            verdict(surf, self.big, "Not your land", False, (other[0] - 4, 52))
        pointer(surf, "axe", at)


class ChopPicture(Picture):
    """The player steps up to a tree and chops it, blow by blow, till it falls and leaves its wood."""
    BLOWS = 4
    START = 0.8
    FALL_S = 1.1

    def __init__(self, fonts, hair=None):
        super().__init__(fonts, hair)
        self.swinger = Swinger(AXE, hair)
        self.chopped = self.START + self.BLOWS * self.swinger.length
        self.length = self.chopped + self.FALL_S + 2.2

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.blit(grass((w, h)), (0, 0))
        foot = (w // 2 + 26, h - 28)
        reach = self.swinger.reach()
        feet = (foot[0] - reach + 4, foot[1] + 2)
        length, strike = self.swinger.length, self.swinger.strike_at
        swing_t, landed = swinging(t, self.START, self.BLOWS, length, strike)
        since = since_last_blow(t, self.START, self.BLOWS, length, strike)
        falling = t - self.chopped
        if falling < 0:
            wiggle = 5 * math.sin(since * 30) * math.exp(-since * 6) if since < 1 else 0.0
            tree(surf, foot, 150, lean=-wiggle)
        elif falling < self.FALL_S:
            k = falling / self.FALL_S
            tree(surf, foot, 150, lean=-88 * k * k, alpha=1.0 - max(0.0, k - 0.75) * 4)
        lying = falling >= self.FALL_S * 0.9
        if lying:
            logs(surf, ((foot[0] + 22, foot[1] - 4, 8), (foot[0] + 58, foot[1] + 2, -14),
                        (foot[0] + 92, foot[1] - 6, 20)))
        self.swinger.draw(surf, feet, swing_t)
        bits(surf, (foot[0] - 6, foot[1] - 22), since, CHIPS, seed=landed)
        if falling < 0:
            mouse(surf, self.small, t >= self.START, "Hold" if t >= self.START else "Click the tree", (52, 40))
            if landed:
                note(surf, self.small, f"Blow {landed} of {self.BLOWS}", (w - 52, 20))
        elif lying:
            verdict(surf, self.big, "Timber!", True, (w // 2, 30))


class GatherPicture(Picture):
    """Logs on the ground: a click, Pick Up All, and they go into the hands."""
    length = 6.0

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.blit(grass((w, h)), (0, 0))
        standing(surf, (48, h - 40), self.hair)
        spots = ((150, h - 70, 8), (186, h - 58, -14), (220, h - 74, 20))
        menu = pygame.Rect(150, 42, 120, 50)
        pick_all = pygame.Rect(menu.x + 4, menu.y + 26, menu.width - 8, 20)
        hands = pygame.Rect(w - 58, h - 52, 46, 42)
        flown = ease((t - 3.0) / 0.6)
        if t < 3.0:
            logs(surf, spots)
        elif t < 3.6:
            for x, y, angle in spots:
                logs(surf, ((x + (hands.centerx - x) * flown, y + (hands.centery - y) * flown, angle),),
                     alpha=1 - flown * 0.6)
        slot(surf, hands, sprite(WOOD, 0, 34), 3 if t >= 3.6 else 0, self.small, lit=3.6 <= t < 4.6)
        note(surf, self.small, "Hands", (hands.centerx, hands.top - 12))
        if 1.3 <= t < 3.0:
            pygame.draw.rect(surf, SLOT_BG, menu, border_radius=4)
            pygame.draw.rect(surf, SLOT_EDGE, menu, 2, border_radius=4)
            first = self.small.render("Pick Up", True, INK)
            surf.blit(first, (menu.x + 10, menu.y + 6))
            if t >= 2.2:
                pygame.draw.rect(surf, BRASS_LIGHT, pick_all, border_radius=3)
            label = self.small.render("Pick Up All (3)", True, INK)
            surf.blit(label, (pick_all.x + 6, pick_all.y + 2))
        if t >= 3.6:
            rise = min(1.0, (t - 3.6) / 1.2)
            verdict(surf, self.big, "+3 Wood", True, (hands.centerx - 40, hands.top - 30 - 18 * rise),
                    alpha=1 - max(0.0, rise - 0.6) * 2.5)
        path = ((0.2, (110, h - 20)), (1.0, (186, h - 64)), (1.6, (186, h - 64)), (2.2, (pick_all.centerx,
                pick_all.centery)), (3.0, (pick_all.centerx, pick_all.centery)), (3.8, (110, h - 20)))
        at = glide(path, t)
        pointer(surf, "hand", at, pressed=0.95 <= t < 1.3 or 2.4 <= t < 2.8)


# The building hammer and the build mode

class PlanPicture(Picture):
    """The build mode's bar, a coop's footprint following the pointer (red over a tree, green where it fits),
    and a click laying the plan, faint, for nothing."""
    length = 6.6

    def __init__(self, fonts, hair=None, choose: bool = False):
        super().__init__(fonts, hair)
        self.choose = choose

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.blit(grass((w, h)), (0, 0))
        land = pygame.Rect(8, 40, w - 16, h - 48)
        owned_land(surf, land)
        tree_foot = (w - 56, h - 26)
        tree(surf, tree_foot, 110)
        bar_buttons(surf, self.small, ("Land", "Fences", "Coops", "Water"), 2 if t >= 0.6 or not self.choose else 0)
        size = (78, 58)
        path = ((0.6, (w - 60, h - 50)), (1.8, (w - 60, h - 50)), (3.0, (110, h - 62)), (4.6, (110, h - 62)))
        cx, cy = glide(path, t)
        over_tree = t < 2.4
        placed = t >= 3.4
        foot = pygame.Rect(0, 0, *size)
        foot.center = (round(cx), round(cy))
        coop = sprite(COOP, 96)
        if placed:
            put(surf, coop, (foot.centerx, foot.bottom + 4), alpha=0.42)
            dashed_rect(surf, foot, PLAN_LINE)
            verdict(surf, self.big, "Planned, for nothing", True, (w // 2, 58))
        else:
            wash(surf, foot, NO_FILL if over_tree else FIT_FILL)
            pygame.draw.rect(surf, (230, 90, 70) if over_tree else (120, 220, 120), foot, 2)
            if over_tree and t >= 0.9:
                verdict(surf, self.big, "A tree stands there", False, (w // 2 - 20, 58))
        pointer(surf, "hand", (foot.centerx + 4, foot.centery + 2), pressed=3.0 <= t < 3.4)


class ChooseToolPicture(Picture):
    """The build mode's categories: one chosen by a click on its tile opens its drawer of cards; its number
    key pressed again goes on to the next card."""
    length = 6.0
    LABELS = ("1 Land", "2 Fences", "3 Coops", "4 Water")
    DRAWERS = {2: ("coop_small", "coop_medium", "coop_large"), 1: ("fence", "gate")}
    NAMES = {"coop_small": "Small", "coop_medium": "Medium", "coop_large": "Large", "fence": "Fence",
             "gate": "Gate"}
    # Each step: the category chosen, the card chosen in it, and how it was chosen
    STEPS = ((2, 0, "click"), (2, 1, "key"), (2, 2, "key"), (1, 0, "click"))

    def draw(self, surf, t):
        from .farm_build_menu import picture_of
        w, h = surf.get_size()
        surf.blit(grass((w, h)), (0, 0))
        owned_land(surf, pygame.Rect(8, 44, w - 16, h - 52))
        step = int(t // 1.5) % len(self.STEPS)
        local = t % 1.5
        category, card, how = self.STEPS[step]
        tiles = bar_buttons(surf, self.small, self.LABELS, category)
        tools = self.DRAWERS[category]
        drawer = pygame.Rect(tiles[category].left - 4, tiles[category].bottom + 6, 0, 62)
        card_w = 76
        drawer.width = len(tools) * (card_w + 4) + 4
        drawer.right = min(drawer.right, w - 6)
        pygame.draw.rect(surf, (234, 218, 178), drawer, border_radius=5)
        pygame.draw.rect(surf, BRASS, drawer, 2, border_radius=5)
        cards = []
        for index, tool in enumerate(tools):
            rect = pygame.Rect(drawer.left + 4 + index * (card_w + 4), drawer.top + 4, card_w, drawer.height - 8)
            chosen = index == card
            pygame.draw.rect(surf, (255, 236, 176) if chosen else (244, 232, 200), rect, border_radius=4)
            pygame.draw.rect(surf, BRASS if chosen else (196, 176, 136), rect, 2 if chosen else 1, border_radius=4)
            picture = picture_of(tool, (40, 28))
            if picture is not None:
                surf.blit(picture, picture.get_rect(center=(rect.centerx, rect.top + 19)))
            label = self.small.render(self.NAMES[tool], True, INK)
            surf.blit(label, label.get_rect(midbottom=(rect.centerx, rect.bottom - 2)))
            cards.append(rect)
        if how == "key":
            key = pygame.Rect(0, 0, 40, 36)
            key.center = (w // 2, h - 38)
            pressed = local < 0.35
            face = key.move(0, 2 if pressed else 0)
            pygame.draw.rect(surf, INK, key.move(0, 3), border_radius=6)
            pygame.draw.rect(surf, BRASS_LIGHT if pressed else (236, 222, 186), face, border_radius=6)
            pygame.draw.rect(surf, INK, face, 2, border_radius=6)
            digit = self.big.render(str(category + 1), True, INK)
            surf.blit(digit, digit.get_rect(center=face.center))
            note(surf, self.small, "again: the next", (w // 2, key.bottom + 14))
        else:
            at = lerp((w // 2, h - 20), tiles[category].center, local / 0.5)
            pointer(surf, "hand", at, pressed=0.5 <= local < 0.8)


class MaterialsPicture(Picture):
    """Wood and Stone taken out of a storage into the hands."""
    length = 6.0

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.fill((70, 52, 34))
        wood, stone = sprite(WOOD, 0, 36), sprite(STONE, 30)
        size = 50
        store = [pygame.Rect(18 + i * (size + 8), 40, size, size) for i in range(4)]
        hands = [pygame.Rect(18 + i * (size + 8), 130, size, size) for i in range(3)]
        note(surf, self.small, "Your storage", (store[0].left + 54, store[0].top - 16))
        note(surf, self.small, "Your hands", (hands[0].left + 50, hands[0].top - 16))
        moved_wood = t >= 1.6
        moved_stone = t >= 3.4
        slot(surf, store[0], wood, 0 if moved_wood else 10, self.small, lit=0.6 <= t < 1.6)
        slot(surf, store[1], stone, 0 if moved_stone else 5, self.small, lit=2.4 <= t < 3.4)
        slot(surf, store[2], None, 0, self.small)
        slot(surf, store[3], None, 0, self.small)
        slot(surf, hands[0], wood, 10 if moved_wood else 0, self.small)
        slot(surf, hands[1], stone, 5 if moved_stone else 0, self.small)
        slot(surf, hands[2], None, 0, self.small)
        for start, picture, src, dst in ((1.0, wood, store[0], hands[0]), (2.8, stone, store[1], hands[1])):
            if start <= t < start + 0.6 and picture is not None:
                x, y = lerp(src.center, dst.center, (t - start) / 0.6)
                surf.blit(picture, picture.get_rect(center=(round(x), round(y))))
        path = ((0.2, (w - 30, h - 20)), (0.6, store[0].center), (1.0, store[0].center), (1.6, hands[0].center),
                (2.4, store[1].center), (2.8, store[1].center), (3.4, hands[1].center), (4.2, (w - 30, h - 20)))
        pointer(surf, "hand", glide(path, t), pressed=0.6 <= t < 1.0 or 2.4 <= t < 2.8)
        if t >= 4.0:
            verdict(surf, self.big, "Ready to build", True, (w - 64, 106))


class BuildPicture(Picture):
    """The player swinging the mallet at a fence's plan: the bar fills blow by blow and the fence stands."""
    BLOWS = 6
    START = 0.8

    def __init__(self, fonts, hair=None):
        super().__init__(fonts, hair)
        self.swinger = Swinger(HAMMER, hair)
        self.built = self.START + self.BLOWS * self.swinger.length
        self.length = self.built + 2.0

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.blit(grass((w, h)), (0, 0))
        fence = sprite(FENCE, 76)
        left = w // 2 - 20
        base = h - 40
        reach = self.swinger.reach()
        feet = (left - reach + 18, base + 6)
        length, strike = self.swinger.length, self.swinger.strike_at
        swing_t, landed = swinging(t, self.START, self.BLOWS, length, strike)
        since = since_last_blow(t, self.START, self.BLOWS, length, strike)
        share = landed / self.BLOWS
        if fence is not None:
            rect = fence.get_rect(bottomleft=(left, base))
            put(surf, fence, rect.midbottom, alpha=0.3 + 0.7 * share)
            if share < 1:
                dashed_rect(surf, rect.inflate(4, 4), PLAN_LINE)
                progress_bar(surf, (rect.centerx, rect.top - 10), 80, share)
        self.swinger.draw(surf, feet, swing_t)
        bits(surf, (left + 6, base - 18), since, CHIPS, seed=landed, count=5, up=70, life=0.35)
        if t < self.built:
            mouse(surf, self.small, t >= self.START, "Hold" if t >= self.START else "Click the plan", (52, 40))
            note(surf, self.small, f"Wood in hand: {4 - landed * 4 // self.BLOWS}", (w - 70, 18))
        else:
            verdict(surf, self.big, "Built!", True, (w // 2 + 30, 34))


# The bucket

class FillPicture(Picture):
    """The bucket clicking the well: water thrown up, and it is full."""
    length = 5.0

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.blit(grass((w, h)), (0, 0))
        well = (w // 2 + 40, h - 34)
        shadow(surf, well, 70, 14)
        put(surf, sprite(WELL, 120), well)
        standing(surf, (well[0] - 96, h - 30), self.hair)
        full = t >= 2.0
        path = ((0.3, (40, 40)), (1.4, (well[0] - 8, well[1] - 70)), (3.2, (well[0] - 8, well[1] - 70)),
                (4.4, (40, 40)))
        pointer(surf, "bucket_full" if full else "bucket", glide(path, t), pressed=1.6 <= t < 2.0)
        bits(surf, (well[0] - 4, well[1] - 66), t - 2.0, DROPS, seed=3, count=10, up=110, life=0.6)
        gauge = pygame.Rect(16, 36, 96, 12)
        litres = 10 if full else 0
        progress_bar(surf, gauge.center, gauge.width, litres / 10)
        note(surf, self.small, f"Bucket: {litres} l of 10", (gauge.centerx, gauge.top - 14))


class PourPicture(Picture):
    """A full bucket poured into a trough, fetched again and poured again: a trough takes two."""
    length = 7.0

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.blit(grass((w, h)), (0, 0))
        trough = (w // 2, h - 50)
        litres = 0 if t < 1.6 else (10 if t < 4.6 else 20)
        level = litres // 5
        name = "trough_empty.png" if level == 0 else f"trough_water_{level}.png"
        shadow(surf, (trough[0], trough[1] - 2), 140, 16)
        put(surf, sprite(os.path.join(TROUGHS, name), 0, 150), trough)
        bucket_full = t < 1.6 or 3.4 <= t < 4.6
        path = ((0.2, (w - 40, 40)), (1.1, (trough[0] - 10, trough[1] - 40)), (2.2, (trough[0] - 10, trough[1] - 40)),
                (3.0, (w - 30, 30)), (3.4, (w - 30, 30)), (4.2, (trough[0] + 10, trough[1] - 40)),
                (5.6, (trough[0] + 10, trough[1] - 40)), (6.6, (w - 40, 40)))
        pointer(surf, "bucket_full" if bucket_full else "bucket", glide(path, t),
                pressed=1.2 <= t < 1.6 or 4.2 <= t < 4.6)
        for when, x in ((1.6, trough[0] - 10), (4.6, trough[0] + 10)):
            bits(surf, (x, trough[1] - 24), t - when, DROPS, seed=int(when * 10), count=8, up=70, life=0.45)
        note(surf, self.small, f"Trough: {litres} l of 20", (trough[0], trough[1] + 16))
        if 3.0 <= t < 3.4:
            note(surf, self.small, "to the well and back", (w - 90, 60))
        if t >= 4.6:
            verdict(surf, self.big, "Full!", True, (w // 2, 32))


class PourOutPicture(Picture):
    """A click on the ground beside the player: the bucket poured out into a puddle, which soaks away."""
    length = 6.0

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.blit(grass((w, h)), (0, 0))
        standing(surf, (70, h - 40), self.hair)
        spot = (176, h - 52)
        grow = ease((t - 1.6) / 0.8) if t >= 1.6 else 0.0
        shrink = ease((t - 4.2) / 1.4) if t >= 4.2 else 0.0
        size = grow * (1 - shrink)
        if size > 0:
            rect = pygame.Rect(0, 0, round(110 * size), round(40 * size))
            rect.center = spot
            puddle = pygame.Surface(rect.size, pygame.SRCALPHA)
            pygame.draw.ellipse(puddle, (*WATER, 150), puddle.get_rect())
            pygame.draw.ellipse(puddle, (220, 236, 250, 170), puddle.get_rect(), 2)
            surf.blit(puddle, rect)
        full = t < 1.6
        path = ((0.2, (w - 30, 40)), (1.2, (spot[0] - 6, spot[1] - 10)), (2.6, (spot[0] - 6, spot[1] - 10)),
                (3.4, (w - 40, 40)))
        pointer(surf, "bucket_full" if full else "bucket", glide(path, t), pressed=1.2 <= t < 1.6)
        bits(surf, spot, t - 1.6, DROPS, seed=9, count=12, up=60, life=0.5)
        if 2.6 <= t:
            note(surf, self.small, "Esc or right-click: put it away", (w // 2, 22))


# Choosing land

PLOT_PX = 36


def plot_grid(surf: pygame.Surface, origin: Tuple[int, int], cols: int, rows: int, owned, chosen, bad=None,
              font: Optional[pygame.font.Font] = None, prices: bool = False) -> Dict[Tuple[int, int], pygame.Rect]:
    """The plots of a site: for sale tinted green, the player's gilded, the chosen amber, a refused one red."""
    rects = {}
    for col in range(cols):
        for row in range(rows):
            rect = pygame.Rect(origin[0] + col * PLOT_PX, origin[1] + row * PLOT_PX, PLOT_PX, PLOT_PX)
            rects[(col, row)] = rect
            if (col, row) in owned:
                wash(surf, rect, OWNED_WASH)
            elif (col, row) in chosen:
                wash(surf, rect, CHOSEN_FILL)
            elif (col, row) == bad:
                wash(surf, rect, NO_FILL)
            else:
                wash(surf, rect, (120, 210, 120, 45))
            pygame.draw.rect(surf, (60, 90, 40), rect, 1)
    for col, row in owned:
        pygame.draw.rect(surf, OWNED_LINE, rects[(col, row)], 2)
    for col, row in chosen:
        pygame.draw.rect(surf, (250, 205, 90), rects[(col, row)], 2)
    return rects


class ChoosePlotsPicture(Picture):
    """Plots chosen one by one beside the player's land, a far one refused, a chosen one clicked away."""
    length = 7.0
    OWNED = {(1, 1)}
    STEPS = ((1.0, (2, 1)), (2.0, (2, 2)), (3.2, (5, 0)), (4.6, (1, 2)), (5.6, (1, 2)))

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.blit(grass((w, h)), (0, 0))
        chosen: List[Tuple[int, int]] = []
        bad = None
        for when, plot in self.STEPS:
            if t < when:
                break
            if plot == (5, 0):
                bad = plot if t < when + 1.2 else None
            elif plot in chosen:
                chosen.remove(plot)
            else:
                chosen.append(plot)
        origin = ((w - 7 * PLOT_PX) // 2, 26)
        rects = plot_grid(surf, origin, 7, 4, self.OWNED, chosen, bad)
        note(surf, self.small, "Yours", (rects[(1, 1)].centerx, rects[(1, 1)].top - 10))
        path = [(0.2, (w - 20, h - 10))]
        for when, plot in self.STEPS:
            path += [(when - 0.4, rects[plot].center), (when, rects[plot].center)]
        path.append((self.length - 0.3, (w - 20, h - 10)))
        presses = [when - 0.3 <= t < when for when, _ in self.STEPS]
        pointer(surf, "hand", glide(path, t), pressed=any(presses))
        if bad is not None:
            verdict(surf, self.big, "Must border your land", False, (w // 2, h - 18))
        elif 5.6 <= t:
            verdict(surf, self.big, "Click again to drop it", True, (w // 2, h - 18))


class BuyPlotsPicture(Picture):
    """Two plots chosen and bought together with the Buy button: they turn the player's."""
    length = 5.4

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.blit(grass((w, h)), (0, 0))
        bought = t >= 2.2
        owned = {(1, 1)} | ({(2, 1), (2, 2)} if bought else set())
        chosen = set() if bought else {(2, 1), (2, 2)}
        origin = ((w - 7 * PLOT_PX) // 2, 6)
        plot_grid(surf, origin, 7, 4, owned, chosen)
        button = pygame.Rect(0, 0, 170, 26)
        button.midbottom = (w // 2, h - 10)
        lit = 1.8 <= t < 2.2
        pygame.draw.rect(surf, (90, 150, 60) if lit else (70, 120, 50), button, border_radius=4)
        pygame.draw.rect(surf, BRASS_LIGHT if lit else BRASS_DARK, button, 2, border_radius=4)
        label = self.small.render("Buy 2 plots: 60 coins" if not bought else "Choose plots to buy", True, BAR_TEXT)
        surf.blit(label, label.get_rect(center=button.center))
        path = ((0.2, (w - 30, 40)), (1.6, button.center), (2.6, button.center), (3.4, (w - 30, 40)))
        pointer(surf, "hand", glide(path, t), pressed=lit)
        if bought:
            rise = min(1.0, (t - 2.2) / 1.2)
            verdict(surf, self.big, "-60", False, (button.right - 10, button.top - 10 - 16 * rise),
                    alpha=1 - max(0.0, rise - 0.6) * 2.5)
            verdict(surf, self.big, "Yours!", True, (origin[0] + 4 * PLOT_PX + 20, origin[1] + 2 * PLOT_PX))


class LookAroundPicture(Picture):
    """The map dragged to look round the land; the Close button or Escape ends it."""
    length = 6.0

    def draw(self, surf, t):
        w, h = surf.get_size()
        drag = math.sin(min(1.0, max(0.0, (t - 0.6) / 2.4)) * math.pi) * 70
        shift = round(drag)
        surf.blit(grass((w, h)), (0, 0))
        land = pygame.Rect(40 - shift, 50, 180, 110)
        owned_land(surf, land)
        for x, height in ((250, 100), (310, 120), (370, 96)):
            tree(surf, (x - shift, h - 30), height)
        held = 0.6 <= t < 3.0
        pointer(surf, "hand", (w // 2 + 20 - shift, h // 2 + 10), pressed=held)
        mouse(surf, self.small, held, "Drag" if held else "Let go", (34, 40))
        close = pygame.Rect(0, 0, 72, 22)
        close.topright = (w - 8, 8)
        pygame.draw.rect(surf, (170, 40, 32), close, border_radius=4)
        label = self.small.render("Close", True, (255, 240, 225))
        surf.blit(label, label.get_rect(center=close.center))
        if t >= 3.4:
            note(surf, self.small, "Close, Esc or right-click: done", (w // 2, h - 16))


PictureFactory = Callable[..., Picture]


# -- going into a home (models/interior/) -----------------------------------------------------------------------

FARMHOUSE = os.path.join(SPRITES, "houses", "House_25.png")
FARMHOUSE_DOOR = 0.37            # where its door is across the sprite, a share of its width
INTERIOR = "farmhouse"           # the room the pictures show
MENU_BG = (40, 30, 20, 225)

_rooms: Dict[Tuple[float, frozenset, bool, bool], Optional[pygame.Surface]] = {}


def room(scale: float, shut: frozenset = frozenset(), fire_lit: bool = True, night: bool = False
         ) -> Optional[pygame.Surface]:
    """The Farmhouse's room as the game draws it, nobody in it, `scale` times its size; made once."""
    key = (scale, shut, fire_lit, night)
    if key not in _rooms:
        try:
            import datetime
            from ...models.interior.interior_map import interior_named
            from ..layout_modules.interior_view import room_picture
            moment = datetime.datetime(1450, 3, 1, 22 if night else 12, 0)
            _rooms[key] = room_picture(interior_named(INTERIOR), moment, scale, shut, fire_lit)
        except Exception:                     # no room, no picture: the card still says what to do
            _rooms[key] = None
    return _rooms[key]


def shuttered_window() -> int:
    """The id of the room's first window with shutters (0 if it has none)."""
    try:
        from ...models.interior.interior_map import interior_named
        return next((w.id for w in interior_named(INTERIOR).windows if w.shutters), 0)
    except Exception:
        return 0


def menu_box(surf: pygame.Surface, font: pygame.font.Font, label: str, at: Tuple[float, float]) -> None:
    """A thing's menu, small: one choice under the pointer."""
    text = font.render(label, True, BAR_TEXT)
    box = pygame.Surface((text.get_width() + 16, text.get_height() + 10), pygame.SRCALPHA)
    box.fill(MENU_BG)
    pygame.draw.rect(box, BRASS, box.get_rect(), 1)
    box.blit(text, (8, 5))
    surf.blit(box, (round(at[0] + 6), round(at[1] + 6)))


class GoInPicture(Picture):
    """The player walks up into the Farmhouse's door, the picture goes dark, and he stands inside."""
    length = 6.4

    def draw(self, surf, t):
        w, h = surf.get_size()
        if t < 2.6:
            surf.blit(grass((w, h)), (0, 0))
            house = sprite(FARMHOUSE, h - 24)
            if house is not None:
                foot = (w // 2, h - 10)
                put(surf, house, foot)
                door = (foot[0] - house.get_width() / 2 + house.get_width() * FARMHOUSE_DOOR, foot[1] - 2)
                feet = glide(((0.2, (door[0] + 34, h + 30)), (2.2, (door[0], door[1] + 6))), t)
                standing(surf, feet, self.hair)
            mouse(surf, self.small, False, "Walk into the door", (52, 40))
            if t > 2.2:
                dark = pygame.Surface((w, h), pygame.SRCALPHA)
                dark.fill((0, 0, 0, round(255 * min(1.0, (t - 2.2) / 0.4))))
                surf.blit(dark, (0, 0))
            return
        surf.fill((0, 0, 0))
        inside = room(min(w / 480, h / 384) * 0.98)
        if inside is not None:
            at = inside.get_rect(center=(w // 2, h // 2))
            surf.blit(inside, at)
            k = inside.get_width() / 480
            standing(surf, (at.x + 130 * k, at.y + 304 * k), self.hair)
        if t < 3.0:
            dark = pygame.Surface((w, h), pygame.SRCALPHA)
            dark.fill((0, 0, 0, round(255 * (1 - (t - 2.6) / 0.4))))
            surf.blit(dark, (0, 0))
        else:
            verdict(surf, self.big, "Home", True, (w // 2, 26))


class UsePicture(Picture):
    """A click on the bed, and its menu offers Rest; on the chest, and it opens."""
    length = 7.0
    CROP = pygame.Rect(26, 92, 230, 170)      # the room's corner with the bed and the chest

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.fill((0, 0, 0))
        k = min(w / self.CROP.w, h / self.CROP.h)
        whole = room(k)
        if whole is not None:
            surf.blit(whole, (0, 0), pygame.Rect(round(self.CROP.x * k), round(self.CROP.y * k), w, h))

        def spot(x, y):
            return ((x - self.CROP.x) * k, (y - self.CROP.y) * k)
        bed, chest = spot(58, 150), spot(58, 222)
        path = ((0.3, (w - 30, h - 20)), (1.3, bed), (3.2, bed), (4.2, chest), (6.4, chest))
        at = glide(path, t)
        pressed = 1.3 <= t < 1.6 or 4.2 <= t < 4.5
        pointer(surf, "hand", at, pressed)
        if 1.6 <= t < 3.2:
            menu_box(surf, self.small, "Rest", at)
        elif 4.5 <= t < 6.4:
            menu_box(surf, self.small, "Open the Chest", at)
        note(surf, self.small, "Step up and click", (w // 2, h - 16))


class LightPicture(Picture):
    """The shutters closed and opened again, the fire put out and lit again."""
    length = 8.0
    CROP = pygame.Rect(120, 20, 150, 230)     # the window over the hearth

    def draw(self, surf, t):
        w, h = surf.get_size()
        surf.fill((0, 0, 0))
        k = min(w / self.CROP.w, h / self.CROP.h)
        shut = frozenset({shuttered_window()}) if 1.4 <= t < 4.4 else frozenset()
        fire = not (5.2 <= t < 7.4)
        whole = room(k, shut, fire)
        if whole is not None:
            surf.blit(whole, (0, 0), pygame.Rect(round(self.CROP.x * k), round(self.CROP.y * k), w, h))

        def spot(x, y):
            return ((x - self.CROP.x) * k, (y - self.CROP.y) * k)
        window, hearth = spot(188, 44), spot(182, 212)
        path = ((0.3, (w - 20, h - 20)), (1.0, window), (4.0, window), (4.8, hearth), (7.8, hearth))
        at = glide(path, t)
        pointer(surf, "hand", at, 1.0 <= t < 1.4 or 4.0 <= t < 4.4 or 4.8 <= t < 5.2 or 7.0 <= t < 7.4)
        if 1.0 <= t < 1.4:
            menu_box(surf, self.small, "Close the Shutters", at)
        elif 4.0 <= t < 4.4:
            menu_box(surf, self.small, "Open the Shutters", at)
        elif 4.8 <= t < 5.2:
            menu_box(surf, self.small, "Put Out the Fire", at)
        elif 7.0 <= t < 7.4:
            menu_box(surf, self.small, "Light the Fire", at)
