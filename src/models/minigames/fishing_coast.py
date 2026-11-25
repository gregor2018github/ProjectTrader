"""The fishing minigame's coast: fished from a boat lying off the harbour town.

A ``PondScene`` (``fishing_scene.py``) of its own look, drawn the same way, as pixel
art at ``LOW_W`` x ``LOW_H`` scaled up, lit by the hour and in the game's weather.

The player stands in a clinker-built boat (tarred strakes under a red-ochre sheer
strake, its mast with the sail furled on the yard and a pennant in the wind, the oars
over the stern, a creel in the bow), the near side hiding his shins and the waves
lapping at its waterline. Behind him lies the coast: the town on its low hill (stepped
gables, the brick church with its spire, the great crane on the quay, ships at the
quay, windows lit at night and mirrored in the water) and the beacon tower on the
headland, its fire burning by night; to the right the open sea to the horizon with a
cog sailing along it, gulls, and on the far right a pile of granite boulders, a
cormorant on top drying its wings now and then, an eider paddling below.

Under the water: sand rippled and strewn with shells, eelgrass swaying, mussel beds,
an old anchor sunk in the hollow, a stone anchor under the boat with its rope up to the
stern, a crab about the bottom, and the boulders' reef rising to just under the surface
on the right (``COAST_BOTTOM``): a cast too far or too deep sticks there.
"""

import math
import random
from typing import List, Optional, Sequence, Tuple

import pygame

from .fishing_pond import LOW_W, LOW_H, WATER_Y, BANK_EDGE, COAST_BOTTOM, Bottom
from .fishing_scene import (
    PondScene, Colour, BANK_TOP, _GRASS, _SNOW, _mix, _shade, _px, _pixmap, _clamp,
)

HORIZON = 47                    # the open sea's horizon
SHORE_Y = 52                    # where the far coast meets the water
CAPE_END = 184                  # the headland's end: open sea beyond it
_ROCKS_FROM = 274               # the boulders above the water start here

# The boat, bow to the right: its sheer (the gunwale's top) from the stern post's head to the stem's
_STERN_HEAD, _STEM_HEAD, _SHEER_SAG = (2.0, 50.0), (85.0, 47.0), 66.0
_STEM_CTRL, _KEEL_FORE, _KEEL_AFT = (81.0, 68.0), (70.0, 73.0), (13.0, 72.0)
_STRAKES = 6
_MAST_X, _MAST_TOP = 22, 7

_TAR, _TAR_LIT, _TAR_DARK = (66, 50, 38), (94, 72, 52), (40, 31, 25)
_OCHRE, _OCHRE_LIT, _OCHRE_DARK = (150, 76, 50), (178, 100, 64), (108, 54, 40)
_CAP, _CAP_DARK = (180, 142, 94), (126, 94, 62)
_INNER, _RIB = (138, 104, 68), (100, 74, 50)
_POST = (108, 80, 56)
_NAIL = (146, 104, 74)
_SPAR, _SPAR_LIT = (120, 90, 58), (156, 120, 78)
_SAIL, _SAIL_DARK = (214, 198, 160), (170, 152, 118)
_ROPE = (112, 94, 70)

_SEA_FAR, _SEA_NEAR = (96, 140, 156), (58, 110, 126)
_WATER_TOP, _WATER_LOW = (62, 122, 138), (14, 36, 54)
_SAND, _SAND_MID, _SAND_LOW = (176, 160, 116), (132, 118, 86), (94, 84, 64)
_GRANITE = ((70, 66, 66), (106, 100, 98), (142, 134, 128), (176, 168, 158))   # dark to highlight
_WRACK, _WRACK_DARK = (112, 98, 46), (78, 70, 34)
_EELGRASS = {0: (70, 128, 64), 1: (62, 132, 60), 2: (92, 118, 56), 3: (66, 98, 66)}
_BRICK, _BRICK_DARK, _PLASTER = (152, 76, 54), (114, 56, 42), (204, 190, 164)
_ROOF, _SLATE, _SLATE_LIT = (126, 58, 44), (76, 92, 94), (106, 126, 122)
_WINDOW_DARK = (52, 40, 38)
_WINDOW_LIT = (255, 206, 120)

_CORMORANT = (
    "..kk...",
    ".kkkyg.",
    "..kk..g",
    "..kk...",
    "..kkk..",
    ".kkbk..",
    ".kbbbk.",
    ".kbbbk.",
    ".kkbkk.",
    "..kkk..",
    ".kk....",
    "kk.l...",
)
_CORMORANT_WINGS = (
    ".....kk......",
    "....kkkyg....",
    ".....kk.g....",
    "kk...kk...kk.",
    "bkk.kkkk.kkb.",
    "bbkkkbbkkkbb.",
    ".bbkkbbbkbb..",
    "..bk.bbb.kb..",
    "..b..kbk..b..",
    ".....kkk.....",
    "....kk.......",
    "...kk.l......",
)
_CORMORANT_PAL = {"k": (30, 32, 34), "b": (70, 62, 46), "y": (222, 178, 72), "g": (104, 100, 92), "l": (44, 44, 42)}

_EIDER = (
    "......kk...",
    "......wwwg.",
    ".....nww...",
    "kk..wwww...",
    ".kkkwwwwkk.",
    "..kkkkkkk..",
)
_EIDER_PAL = {"k": (34, 34, 36), "w": (232, 230, 220), "n": (132, 178, 120), "g": (150, 158, 120)}

_GULL = (
    ("k.....k", ".g...g.", "..www.."),
    (".......", "kggwggk", "..w.w.."),
    ("..www..", ".g...g.", "k.....k"),
)
_GULL_PAL = {"k": (52, 54, 58), "g": (168, 176, 182), "w": (240, 240, 236)}

_COG = (
    ".....m.....",
    "..ssssss...",
    "..ssrrss...",
    "..ssssss...",
    "..ssssss...",
    "...sssss...",
    ".....m.....",
    "hhh..m..hhh",
    "hhhhhhhhhhh",
    ".hhhhhhhhh.",
)
_COG_PAL = {"m": (70, 56, 44), "s": (222, 210, 182), "r": (170, 60, 48), "h": (64, 48, 38)}

_CRAB = ("k.....k", ".kk.kk.", "..ccc..", ".c.c.c.")
_CRAB_PAL = {"k": (150, 64, 44), "c": (176, 82, 52)}


def _hash(x: int, y: int, salt: int = 0) -> float:
    """A fixed noise in [0, 1) per pixel, without the stripes a plain modulo leaves."""
    h = (x * 374761393 + y * 668265263 + salt * 2147483647) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65536


def _bezier(p0, p1, p2, t: float) -> Tuple[float, float]:
    u = 1 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0], u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


def sheer_y(x: float) -> float:
    """The near gunwale's top at x."""
    t = (x - _STERN_HEAD[0]) / (_STEM_HEAD[0] - _STERN_HEAD[0])
    return _bezier((0, _STERN_HEAD[1]), (0, _SHEER_SAG), (0, _STEM_HEAD[1]), t)[1]


def hull_outline() -> List[Tuple[float, float]]:
    """The boat's side as a polygon: the sheer from stern to stem, the stem down, the keel back, the stern post up."""
    pts = [(x, sheer_y(x)) for x in range(int(_STERN_HEAD[0]), int(_STEM_HEAD[0]) + 1)]
    pts += [_bezier(_STEM_HEAD, _STEM_CTRL, _KEEL_FORE, k / 12) for k in range(1, 13)]
    pts += [(_KEEL_FORE[0] + (_KEEL_AFT[0] - _KEEL_FORE[0]) * k / 8,
             _KEEL_FORE[1] + (_KEEL_AFT[1] - _KEEL_FORE[1]) * k / 8 + 0.6 * math.sin(math.pi * k / 8)) for k in range(1, 9)]
    return pts


def hull_columns() -> dict:
    """x: (top, bottom) of the boat's side in that column."""
    mask = pygame.Surface((LOW_W, LOW_H), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), hull_outline())
    cols = {}
    for x in range(0, 100):
        ys = [y for y in range(LOW_H) if mask.get_at((x, y)).a]
        if ys:
            cols[x] = (ys[0], ys[-1])
    return cols


class CoastScene(PondScene):
    """The coast off the harbour town, fished from a boat (see the module)."""

    bottom: Bottom = COAST_BOTTOM

    # ------------------------------------------------------------------
    # Built once
    # ------------------------------------------------------------------

    def _build_plants(self, rng: random.Random) -> None:
        """Eelgrass on the sand, wrack and kelp on the reef: (x, height, phase, colour, light colour)."""
        self.weeds = []
        grass = _EELGRASS[self.season]
        for x0, x1, n in ((98, 150, 22), (200, 246, 16), (166, 182, 4)):
            for _ in range(n):
                self.weeds.append((rng.uniform(x0, x1), rng.uniform(7, 20), rng.uniform(0, 6.28), grass,
                                   _shade(grass, 1.25)))
        for _ in range(26):
            x = rng.uniform(258, 322)
            self.weeds.append((x, rng.uniform(3, 11), rng.uniform(0, 6.28), _WRACK, _shade(_WRACK, 1.25)))
        self.reeds = []
        self.fireflies = []

    @property
    def swimmer_x(self) -> float:
        return self.eider_x

    def _start_animals(self) -> None:
        rng = self.rng
        self.eider_x, self.eider_dir = rng.uniform(200, 260), rng.choice((-1, 1))
        self.wings_open, self._cormorant_t = False, rng.uniform(5, 12)
        self.cormorant_face = rng.choice((-1, 1))
        self.cog_x, self.cog_dir = rng.uniform(196, 262), rng.choice((-1, 1))
        self.gulls = [self._new_gull(anywhere=True) for _ in range(3)]
        self.crab_x, self.crab_dir, self._crab_t = rng.uniform(150, 236), 1, rng.uniform(2, 6)
        self._crab_walking = False
        self.eider_img = _pixmap(_EIDER, _EIDER_PAL)
        self.cormorant_img = _pixmap(_CORMORANT, _CORMORANT_PAL)
        self.cormorant_wings = _pixmap(_CORMORANT_WINGS, _CORMORANT_PAL)
        self.gull_imgs = [_pixmap(rows, _GULL_PAL) for rows in _GULL]
        self.cog_img = self._hazed(_pixmap(_COG, _COG_PAL), 0.45)
        self.crab_img = _pixmap(_CRAB, _CRAB_PAL)

    def _new_gull(self, anywhere: bool = False) -> List[float]:
        rng = self.rng
        v = rng.uniform(7, 12) * rng.choice((-1, 1))
        x = rng.uniform(0, LOW_W) if anywhere else (-8 if v > 0 else LOW_W + 8)
        return [x, rng.uniform(8, 34), v, rng.uniform(0, 6.28), rng.uniform(0, 3)]   # x, y, speed, phase, flap clock

    def _hazed(self, img: pygame.Surface, k: float) -> pygame.Surface:
        """A far thing, faded towards the haze over the sea."""
        out = img.copy()
        haze = self._haze()
        for y in range(out.get_height()):
            for x in range(out.get_width()):
                c = out.get_at((x, y))
                if c.a:
                    out.set_at((x, y), (*_mix(c[:3], haze, k), c.a))
        return out

    def _haze(self) -> Colour:
        return _mix((120, 140, 150), self.sky_low, 0.45)

    # -- above the water ------------------------------------------------

    def _build_backdrop(self, rng: random.Random) -> pygame.Surface:
        """The coast, the town, the headland and the sea to the horizon; the boulders on a layer of their own."""
        s = pygame.Surface((LOW_W, WATER_Y + 1), pygame.SRCALPHA)
        haze = self._haze()
        snow = self.snowy
        self.windows: List[Tuple[int, int, float]] = []     # lit at night: x, y, phase
        # Far hills behind the town, sinking into the sea past the headland
        far = self._ridge(rng, 39, 2.5, 0.04)
        for x in range(LOW_W):
            top = far[x] + max(0.0, x - 150) * 0.2
            if top < HORIZON:
                s.fill(_mix(haze, self.sky_low, 0.35), (x, int(top), 1, HORIZON + 1 - int(top)))
                if snow and rng.random() < 0.6:
                    _px(s, x, top, _mix(_SNOW, haze, 0.45))
        # The land the town stands on, ending in the headland's low cliff
        grass = _mix(_SNOW if snow else _GRASS[self.season], haze, 0.5)
        cliff = _mix((190, 170, 126), haze, 0.4)
        self.land = []
        for x in range(LOW_W):
            if x < 152:
                top = 44.6 + 1.3 * math.sin(x * 0.07) + 0.8 * math.sin(x * 0.19 + 1)
            elif x < 176:
                top = 45.5 + (x - 152) * 0.04
            elif x < CAPE_END:
                top = 46.5 + (x - 176) / (CAPE_END - 176) * (SHORE_Y - 46.5)
            else:
                top = None
            self.land.append(top)
            if top is None:
                continue
            for y in range(int(top), SHORE_Y + 1):
                c = grass if y - int(top) < 2 or x < 168 else cliff
                if x >= 168 and y - int(top) >= 1:
                    c = _shade(cliff, 0.78 if _hash(x, y, 7) < 0.3 else 0.92 if x > 178 else 1.0)
                _px(s, x, y, c)
        self._build_town(s, rng, haze)
        self._build_sea_plane(s, rng, haze)
        self.rocks = self._build_rocks(rng)
        return s

    def _house(self, s: pygame.Surface, rng: random.Random, x0: int, base: int, w: int, h: int,
               haze: Colour, k: float, windows: bool) -> None:
        """A town house, its stepped gable to the water, or a low one with its eaves and a tiled roof."""
        snow = self.snowy
        kind = rng.random()
        wall = _BRICK if kind < 0.55 else _PLASTER if kind < 0.85 else (168, 150, 120)
        wall = _mix(_shade(wall, rng.uniform(0.9, 1.06)), haze, k)
        side = _shade(wall, 0.8)
        top = base - h
        for y in range(top, base + 1):
            for x in range(x0, x0 + w):
                _px(s, x, y, side if x == x0 + w - 1 else wall)
        if kind < 0.85:
            # The stepped gable over it
            row, half = top - 1, (w - 1) / 2
            span = w
            while span > 1:
                for step in range(2):
                    for x in range(x0 + (w - span) // 2, x0 + (w - span) // 2 + span):
                        c = side if x == x0 + (w - span) // 2 + span - 1 else wall
                        if snow and step == 0:
                            c = _mix(_SNOW, haze, k * 0.6)
                        _px(s, x, row, c)
                    row -= 1
                span -= 2
        else:
            roof = _mix(_ROOF, haze, k)
            for r in range(3):
                for x in range(x0 - 1 + r, x0 + w + 1 - r):
                    _px(s, x, top - 1 - r, _mix(_SNOW, haze, k * 0.6) if snow and r >= 1 else _shade(roof, 1.0 - 0.08 * r))
        if windows:
            for y in range(top + 1, base - 1, 2):
                for x in range(x0 + 1, x0 + w - 1, 2):
                    if rng.random() < 0.75:
                        _px(s, x, y, _mix(_WINDOW_DARK, haze, k * 0.8))
                        if rng.random() < 0.3:
                            self.windows.append((x, y, rng.uniform(0, 6.28)))

    def _build_town(self, s: pygame.Surface, rng: random.Random, haze: Colour) -> None:
        # The back row, up the hill
        x = 0
        while x < 150:
            w = rng.choice((4, 5, 5, 6))
            if not 84 <= x <= 124:
                self._house(s, rng, x, int(self.land[x]) + 1, w, rng.randint(3, 5), haze, 0.55, True)
            x += w + rng.choice((0, 0, 1))
        self._build_church(s, haze)
        # The front row, along the quay
        x = 1
        while x < 136:
            w = rng.choice((5, 5, 6, 7))
            self._house(s, rng, x, SHORE_Y - 3, w, rng.randint(3, 6), haze, 0.42, True)
            x += w + rng.choice((0, 1, 1, 2))
        self._build_crane(s, haze)
        # The quay wall
        stone = _mix((136, 128, 116), haze, 0.4)
        for x in range(0, 156):
            for y in range(SHORE_Y - 2, SHORE_Y + 1):
                _px(s, x, y, _shade(stone, 1.12) if y == SHORE_Y - 2 else _shade(stone, 0.86 if (x + 2 * y) % 5 == 0 else 1.0))
        # Ships at the quay: dark hulls and their masts
        hull = _mix((58, 44, 34), haze, 0.4)
        spar = _mix((70, 54, 40), haze, 0.4)
        sail = _mix(_SAIL, haze, 0.45)
        for x0, w, mast in ((108, 14, 26), (126, 11, 31)):
            for y in range(SHORE_Y - 1, SHORE_Y + 2):
                inset = 0 if y < SHORE_Y + 1 else 1
                for x in range(x0 + inset, x0 + w - inset):
                    _px(s, x, y, hull)
            for x in (x0, x0 + 1, x0 + w - 2, x0 + w - 1):
                _px(s, x, SHORE_Y - 2, hull)
            mx = x0 + w // 2
            for y in range(mast, SHORE_Y - 1):
                _px(s, mx, y, spar)
            for x in range(mx - 4, mx + 5):
                _px(s, x, mast + 3, spar)
                _px(s, x, mast + 4, sail)
        # The beacon tower on the headland
        stone = _mix((156, 150, 140), haze, 0.35)
        base = int(self.land[172])
        for y in range(base - 10, base + 1):
            for x in range(170, 175):
                c = _shade(stone, 1.1) if x == 170 else _shade(stone, 0.82) if x == 174 else stone
                if (x + y) % 4 == 0 and x not in (170, 174):
                    c = _shade(c, 0.9)
                _px(s, x, y, c)
        for x in (169, 171, 173, 175):
            _px(s, x, base - 11, stone)
        for x in range(170, 175):
            _px(s, x, base - 11 if x in (170, 172, 174) else base - 12, (54, 50, 48))
        self.beacon = (172, base - 13)

    def _build_church(self, s: pygame.Surface, haze: Colour) -> None:
        """The brick church: its nave with buttresses and tall windows, the west tower and its spire."""
        k = 0.4
        brick, dark = _mix(_BRICK, haze, k), _mix(_BRICK_DARK, haze, k)
        roof = _mix((92, 48, 40), haze, k)
        base = 47
        # Nave
        for x in range(95, 123):
            for y in range(36, base + 1):
                c = dark if (x - 95) % 5 == 0 else brick
                if (x - 97) % 5 == 0 and 39 <= y <= 43:
                    c = _mix(_WINDOW_DARK, haze, k)
                _px(s, x, y, c)
        for r in range(9):
            for x in range(95 + r // 2, 124 - r // 2):
                c = _shade(roof, 1.0 + (0.1 if r % 3 == 0 else 0))
                if self.snowy and r >= 2:
                    c = _mix(_SNOW, haze, 0.3)
                _px(s, x, 35 - r, c)
        # Tower
        for x in range(86, 95):
            for y in range(21, base + 1):
                c = _shade(brick, 1.1) if x == 86 else dark if x == 94 else brick
                if y in (25, 26, 27) and x in (88, 89, 91, 92):
                    c = _mix((40, 32, 32), haze, k)
                if (y - 21) % 7 == 6 and x not in (86, 94):
                    c = dark
                _px(s, x, y, c)
        _px(s, 90, 31, _mix((214, 196, 120), haze, 0.3))       # the clock
        # Spire, lit from the left, a gilt cock on it
        slate, lit = _mix(_SLATE, haze, 0.3), _mix(_SLATE_LIT, haze, 0.3)
        for r in range(14):
            half = 4.5 * (1 - r / 14)
            for x in range(int(90.5 - half), int(90.5 + half) + 1):
                c = lit if x < 90 else slate
                if self.snowy and r % 4 == 1:
                    c = _mix(_SNOW, haze, 0.3)
                _px(s, x, 20 - r, c)
        _px(s, 90, 6, (206, 168, 74))
        _px(s, 90, 5, (226, 190, 92))

    def _build_crane(self, s: pygame.Surface, haze: Colour) -> None:
        """The great crane on the quay: its timber house, the roof, the jib over the water and a bale on the rope."""
        k = 0.4
        wood, dark = _mix((104, 78, 54), haze, k), _mix((70, 52, 38), haze, k)
        for x in range(140, 149):
            for y in range(36, SHORE_Y - 1):
                _px(s, x, y, dark if (x - 140) % 3 == 2 or x == 148 else wood)
        roof = _mix((76, 46, 36), haze, k)
        for r in range(5):
            for x in range(139 + r, 150 - r):
                _px(s, x, 35 - r, _mix(_SNOW, haze, 0.3) if self.snowy and r >= 2 else roof)
        for x in range(146, 157):
            _px(s, x, 37, dark)
        for y in range(38, 45):
            _px(s, 156, y, _mix(_ROPE, haze, k))
        for x in range(155, 158):
            for y in range(45, 47):
                _px(s, x, y, _mix((150, 128, 90), haze, k))

    def _build_sea_plane(self, s: pygame.Surface, rng: random.Random, haze: Colour) -> None:
        """The sea from the shore and the horizon to the near water: bands, wavelets, the town mirrored."""
        far = _mix(_SEA_FAR, self.sky_low, 0.5)
        near = _SEA_NEAR if self.season != 1 else (56, 116, 120)
        light = _mix(self.sky_low, (255, 255, 255), 0.3)
        wind = _clamp(self.c.wind)
        for x in range(LOW_W):
            start = SHORE_Y + 1 if self.land[x] is not None else HORIZON
            for y in range(start, WATER_Y + 1):
                t = ((y - HORIZON) / (WATER_Y - HORIZON)) ** 0.8
                c = _mix(far, near, t)
                if y == HORIZON:
                    c = _mix(c, light, 0.35)
                _px(s, x, y, c)
        # The town in the water, wavering and fading
        for x in range(CAPE_END):
            for d in range(1, 7):
                y = SHORE_Y + d
                src_y = SHORE_Y - d - 1
                sx = x + (1 if d % 2 else -1) * (d > 2)
                if 0 <= sx < LOW_W and src_y >= 0:
                    above = s.get_at((sx, src_y))
                    if above.a:
                        _px(s, x, y, _mix(s.get_at((x, y))[:3], above[:3], 0.32 * (1 - d / 7)))
        # Wavelets: light and dark dashes, longer and more of them towards the near water
        for y in range(HORIZON + 1, WATER_Y):
            t = (y - HORIZON) / (WATER_Y - HORIZON)
            n = int(6 + 22 * t + 18 * wind)
            for _ in range(n):
                x = rng.uniform(0, LOW_W)
                if self.land[int(x) % LOW_W] is not None and y <= SHORE_Y:
                    continue
                length = 1 + int(t * 3 * rng.random() + 0.5)
                base = s.get_at((int(x), y))[:3]
                dark = rng.random() < 0.5
                c = _shade(base, 0.86) if dark else _mix(base, light, 0.3)
                if not dark and wind > 0.35 and rng.random() < (wind - 0.3) * 0.5:
                    c = (232, 238, 236)      # a white horse
                for k in range(length):
                    _px(s, x + k, y, c)

    def _build_rocks(self, rng: random.Random) -> pygame.Surface:
        """The boulders on the far right, rising from the sea: granite lit from the left, lichen on top,
        streaked white below the cormorant's perch, wet and hung with wrack at the water."""
        s = pygame.Surface((LOW_W, WATER_Y + 1), pygame.SRCALPHA)
        stones = ((279, 64, 5, 4), (290, 61, 10, 8), (309, 59, 17, 15), (325, 58, 9, 11))
        for cx, cy, rx, ry in stones:
            for y in range(int(cy - ry) - 1, WATER_Y + 1):
                for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                    nx, ny = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
                    d = nx * nx + ny * ny
                    lump = 0.08 * math.sin(x * 1.7 + y * 0.9) + 0.06 * math.sin(x * 0.6 - y * 1.3)
                    if d > 1.0 + lump:
                        continue
                    lit = -0.62 * nx - 0.78 * ny + 0.15 * math.sin(x * 0.9 + y * 1.4)
                    tone = 0 if lit < -0.25 else 1 if lit < 0.2 else 2 if lit < 0.62 else 3
                    if d > 0.86 + lump and tone > 0:
                        tone -= 1                                   # its rounded edge
                    c = _GRANITE[tone]
                    r = rng.random()
                    if r < 0.12:
                        c = _shade(c, 0.88)
                    elif r < 0.18:
                        c = _mix(c, (176, 136, 124), 0.4)           # pink feldspar
                    if y >= WATER_Y - 3 - (x % 3 == 0):
                        c = _shade(c, 0.72)                         # wet
                    if self.snowy and ny < -0.55 + 0.1 * math.sin(x):
                        c = _SNOW
                    elif ny < -0.6 and rng.random() < 0.07:
                        c = (206, 150, 64)                          # lichen
                    _px(s, x, y, c)
            # Cracks
            for k in range(2):
                x0 = cx + rng.uniform(-rx * 0.5, rx * 0.4)
                y0 = cy + rng.uniform(-ry * 0.5, 0)
                for j in range(int(ry * 0.6)):
                    x0 += rng.choice((-1, 0, 0, 1)) * 0.6
                    if s.get_at((int(x0) % LOW_W, int(min(y0 + j, WATER_Y)))).a:
                        _px(s, x0, y0 + j, _GRANITE[0])
        # Droppings down from the cormorant's perch
        for x in range(301, 313):
            if rng.random() < 0.55:
                top = next((y for y in range(30, WATER_Y) if s.get_at((x, y)).a), None)
                if top is not None:
                    for y in range(top, top + rng.randint(1, 5)):
                        _px(s, x, y, (226, 226, 214))
        # Wrack hanging at the waterline
        for x in range(272, LOW_W):
            if s.get_at((x, WATER_Y - 2)).a and rng.random() < 0.7:
                for y in range(WATER_Y - 1 - rng.randint(0, 2), WATER_Y + 1):
                    _px(s, x, y, _mix(_WRACK_DARK, _GRANITE[0], 0.3) if rng.random() < 0.6 else _WRACK_DARK)
        self.perch = (306, next(y for y in range(30, WATER_Y) if s.get_at((306, y)).a))
        return s

    # -- the boat ----------------------------------------------------------

    def _build_boat(self) -> None:
        """The boat's side above the waterline (in front of the player) and what shows behind it."""
        self.hull = hull_columns()
        near = pygame.Surface((LOW_W, WATER_Y + 1), pygame.SRCALPHA)
        for x, (top, bottom) in self.hull.items():
            for y in range(top, min(bottom, WATER_Y) + 1):
                near.set_at((x, y), self._plank(x, y, top, bottom))
        # The stem and stern posts, and the stem's head over the sheer
        for k in range(13):
            px, py = _bezier(_STEM_HEAD, _STEM_CTRL, _KEEL_FORE, k / 12)
            if py <= WATER_Y:
                _px(near, px - 1, py, _POST)
                _px(near, px, py, _shade(_POST, 0.8))
        for k in range(12):
            t = k / 11
            px, py = _STERN_HEAD[0] + (_KEEL_AFT[0] - _STERN_HEAD[0]) * t, _STERN_HEAD[1] + (_KEEL_AFT[1] - _STERN_HEAD[1]) * t
            if py <= WATER_Y:
                _px(near, px, py, _shade(_POST, 1.1))
        _px(near, _STEM_HEAD[0], _STEM_HEAD[1] - 1, _POST)
        _px(near, _STEM_HEAD[0] + 1, _STEM_HEAD[1] - 2, _shade(_POST, 1.15))
        _px(near, _STERN_HEAD[0], _STERN_HEAD[1] - 1, _POST)
        # The gunwale's cap along the sheer
        for x in range(int(_STERN_HEAD[0]) + 1, int(_STEM_HEAD[0])):
            y = round(sheer_y(x))
            _px(near, x, y, _CAP)
            if x % 7 == 3:
                _px(near, x, y + 1, _CAP_DARK)          # a thole pin's block
        self.boat_near = near

        back = pygame.Surface((LOW_W, WATER_Y + 1), pygame.SRCALPHA)
        # The far side's inside, seen over the near gunwale, its ribs, its cap
        for x in range(int(_STERN_HEAD[0]) + 2, int(_STEM_HEAD[0]) - 1):
            sy = sheer_y(x)
            rise = 2.4 * math.sin(math.pi * (x - _STERN_HEAD[0]) / (_STEM_HEAD[0] - _STERN_HEAD[0])) ** 0.7
            far_top = round(sy - rise)
            for y in range(far_top, round(sy)):
                c = _RIB if x % 6 == 0 else _INNER
                _px(back, x, y, c if y > far_top else _CAP)
        # The mast, the yard with the sail furled on it, the shrouds
        deck = BANK_TOP
        for y in range(_MAST_TOP, deck):
            _px(back, _MAST_X, y, _SPAR)
            _px(back, _MAST_X - 1, y, _SPAR_LIT if y > _MAST_TOP + 1 else _SPAR)
        _px(back, _MAST_X, _MAST_TOP - 1, _SPAR)
        for x in range(_MAST_X - 13, _MAST_X + 13):
            _px(back, x, _MAST_TOP + 5, _SPAR)
            sag = 1 + (abs(x - _MAST_X) < 9) + (abs(x - _MAST_X) < 4)
            for k in range(1, sag + 1):
                _px(back, x, _MAST_TOP + 5 + k, _SAIL if k == 1 or (x + k) % 3 else _SAIL_DARK)
        for x in (_MAST_X - 12, _MAST_X + 12):
            _px(back, x, _MAST_TOP + 4, _SPAR)
        for end in ((_MAST_X - 9, round(sheer_y(_MAST_X - 9))), (_MAST_X + 8, round(sheer_y(_MAST_X + 8)))):
            pygame.draw.line(back, _ROPE, (_MAST_X, _MAST_TOP + 2), end, 1)
        # An oar laid in the boat, its blade out over the stern
        pygame.draw.line(back, _SPAR, (34, 55), (2, 48), 1)
        for x, y in ((-1, 47), (0, 47), (1, 47), (0, 48), (-1, 48), (1, 48), (2, 47)):
            _px(back, x, y, _SPAR_LIT)
        # A wicker creel in the bow
        for y in range(48, 55):
            for x in range(64, 72):
                c = (164, 130, 80) if (x + (y // 2) * 2) % 4 < 2 else (128, 98, 60)
                if y == 48:
                    c = (184, 150, 96)
                _px(back, x, y, c)
        self.boat_back = back

    def _plank(self, x: int, y: int, top: int, bottom: int) -> Colour:
        """The boat's side at a point: the strake it is on, lit at its top, shadowed under the next one's lap."""
        span = max(1.0, bottom - top)
        v = (y - top) / span * _STRAKES
        k = int(v)
        f = v - k
        if k == 0:
            base, lit, dark = _OCHRE, _OCHRE_LIT, _OCHRE_DARK
        else:
            tint = 1 + 0.05 * ((k * 37) % 5 - 2) / 2
            base, lit, dark = _shade(_TAR, tint), _shade(_TAR_LIT, tint), _TAR_DARK
        h = span / _STRAKES
        if h >= 2.5 and f < 1 / h:
            c = lit
        elif f > 1 - 1 / h:
            c = dark
        else:
            c = base
        if _hash(x, y, 1) < 0.08:
            c = _shade(c, 0.88)                         # the grain
        if k >= 1 and f < 1 / h and (x + 3 * k) % 9 == 0:
            c = _NAIL                                   # the clench nails along the lap
        return c

    # -- under the water ---------------------------------------------------

    def _build_under(self, rng: random.Random) -> pygame.Surface:
        self._build_boat()
        s = pygame.Surface((LOW_W, LOW_H), pygame.SRCALPHA)
        top = _WATER_TOP if self.season != 1 else (62, 128, 128)
        for y in range(WATER_Y, LOW_H):
            s.fill(_mix(top, _WATER_LOW, ((y - WATER_Y) / (LOW_H - WATER_Y)) ** 0.8), (0, y, LOW_W, 1))
        # A far slope behind, for depth
        for x in range(LOW_W):
            back = max(self.bottom.y(x) - 14 - 5 * math.sin(x * 0.05) - 3 * math.sin(x * 0.17), WATER_Y + 12)
            for y in range(int(back), LOW_H):
                s.set_at((x, y), _mix(s.get_at((x, y))[:3], (30, 66, 82), 0.45))
        # The boat's shadow, soft, fading with the depth
        for x in range(LOW_W):
            inside = min(x - 8, 78 - x)
            if inside < -10:
                continue
            for y in range(WATER_Y + 1, int(self.bottom.y(x)) + 3):
                k = _clamp((inside + 10) / 20) * (0.75 - 0.4 * (y - WATER_Y) / 30)
                if k > 0:
                    s.set_at((x, y), _shade(s.get_at((x, y))[:3], 1 - 0.3 * k))
        # The bottom: sand over the deep, rippled, strewn with bits of shell
        for x in range(LOW_W):
            b = self.bottom.y(x)
            for y in range(int(b), LOW_H):
                d = y - int(b)
                c = _SAND if d < 2 else _mix(_SAND_MID, _SAND_LOW, _clamp((d - 3) / 10))
                r = _hash(x, y)
                if d >= 1 and r < 0.014:
                    c = (206, 196, 172)
                elif r > 0.9:
                    c = _shade(c, 0.86)
                s.set_at((x, y), c)
            if x % 6 in (0, 1, 2) and x < 262:
                _px(s, x, b - (x % 6 == 1), _shade(_SAND, 1.04 if x % 6 == 1 else 0.96))   # the ripples
        self._build_reef(s, rng)
        # A starfish on the reef
        sx, sy = 284, int(self.bottom.y(284)) - 1
        for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (-2, 1), (2, 1), (0, 1), (-1, -1), (1, -1)):
            _px(s, sx + dx, sy + dy, (214, 112, 60) if (dx, dy) != (0, 0) else (236, 146, 80))
        # Mussel beds
        for x0, x1 in ((150, 162), (238, 252)):
            for x in range(x0, x1):
                b = int(self.bottom.y(x))
                for y in range(b - 2 + (x % 3 == 0), b + 1):
                    if rng.random() < 0.8:
                        _px(s, x, y, (38, 42, 58) if rng.random() < 0.75 else (96, 108, 140))
        # Shells
        for _ in range(26):
            x = rng.uniform(BANK_EDGE - 70, 250)
            _px(s, x, self.bottom.y(x), rng.choice(((226, 220, 204), (220, 186, 176), (204, 200, 190))))
        # An old anchor, half sunk in the hollow, rusted
        rust, rust_lit = (110, 66, 42), (142, 88, 56)
        b = self.bottom.y(194)
        pygame.draw.line(s, rust, (186, b - 9), (196, b), 1)
        pygame.draw.line(s, rust_lit, (186, b - 10), (195, b - 1), 1)
        pygame.draw.circle(s, rust, (185, b - 11), 2, 1)
        pygame.draw.line(s, (96, 74, 52), (182, b - 6), (190, b - 12), 1)       # the stock
        for dx, dy in ((-4, -1), (-3, 0), (-2, 1), (-1, 1), (1, 1), (2, 0)):
            _px(s, 196 + dx, b + dy - 1, rust)
        _px(s, 191, b - 3, rust_lit)
        # The stone anchor under the boat and its rope up to the stern
        kx, ky = 28, int(self.bottom.y(28))
        pygame.draw.ellipse(s, (118, 112, 104), (kx - 3, ky - 4, 7, 5))
        pygame.draw.ellipse(s, (150, 144, 134), (kx - 2, ky - 4, 4, 2))
        pygame.draw.line(s, (86, 66, 46), (kx - 3, ky - 5), (kx + 3, ky - 5), 1)
        pygame.draw.line(s, (86, 66, 46), (kx, ky - 7), (kx, ky - 4), 1)
        pygame.draw.line(s, _ROPE, (kx, ky - 7), (10, 66), 1)
        # The boat's bottom under the waterline, tarred and grown with weed
        for x, (top_, bottom) in self.hull.items():
            for y in range(max(top_, WATER_Y + 1), bottom + 1):
                c = _mix(self._plank(x, y, top_, bottom), (18, 40, 48), 0.35)
                if y >= bottom - 1 and _hash(x, 0, 5) < 0.45:
                    c = (48, 70, 42)                          # weed along the keel
                elif _hash(x, y, 6) < 0.04:
                    c = (150, 156, 148)                       # a barnacle
                s.set_at((x, y), c)
        return s

    def _build_reef(self, s: pygame.Surface, rng: random.Random) -> None:
        """The boulders piled on the right, under water: each lit at its top left, cracks between them,
        red weed crusting them; the sand runs in between them where they start."""
        seeds = []
        x = 250.0
        while x < LOW_W + 8:
            b = self.bottom.y(min(x, LOW_W - 1))
            seeds.append((x, b + rng.uniform(3, 6), rng.uniform(6, 9)))
            seeds.append((x + rng.uniform(2, 5), b + rng.uniform(13, 20), rng.uniform(8, 11)))
            x += rng.uniform(7, 11)
        for x in range(244, LOW_W):
            b = self.bottom.y(x)
            for y in range(int(b) - 1, LOW_H):
                if y < b - 0.5 and _hash(x, y, 3) > 0.5:
                    continue
                near = sorted(((x - sx) ** 2 + (y - sy) ** 2, sx, sy, r) for sx, sy, r in seeds)
                d1, sx, sy, r = near[0]
                if math.sqrt(d1) > r:
                    continue                    # sand between the stones
                d2 = near[1][0]
                if math.sqrt(d2) - math.sqrt(d1) < 1.1:
                    c = _GRANITE[0]              # the crack between two stones
                else:
                    nx, ny = (x - sx) / r, (y - sy) / r
                    lit = -0.62 * nx - 0.78 * ny
                    c = _GRANITE[3 if lit > 0.55 else 2 if lit > 0.05 else 1]
                    n = _hash(x, y, 4)
                    if n < 0.1:
                        c = _shade(c, 0.88)
                    elif n < 0.16:
                        c = _mix(c, (176, 136, 124), 0.4)
                    elif n > 0.93 and ny < 0:
                        c = _mix(c, (170, 72, 72), 0.55)       # red weed crusting it
                s.set_at((x, min(LOW_H - 1, y)), c)

    # ------------------------------------------------------------------
    # What moves
    # ------------------------------------------------------------------

    def _update_animals(self, dt: float) -> None:
        rng = self.rng
        self.eider_x += self.eider_dir * 2.2 * dt
        if self.eider_x < 196 or self.eider_x > 268:
            self.eider_dir *= -1
            self.eider_x = min(max(self.eider_x, 196), 268)
        if rng.random() < dt * 0.5:
            self.add_ring(self.eider_x - self.eider_dir * 5, 2)
        self._cormorant_t -= dt
        if self._cormorant_t <= 0:
            if self.wings_open or rng.random() < 0.45:
                self.wings_open = not self.wings_open
            else:
                self.cormorant_face *= -1
            self._cormorant_t = rng.uniform(4, 9) if self.wings_open else rng.uniform(5, 13)
        self.cog_x += self.cog_dir * 0.5 * dt
        for g in self.gulls:
            g[0] += g[2] * dt
            g[3] += dt
            g[4] = (g[4] + dt) % 5.0
        self.gulls = [g for g in self.gulls if -12 < g[0] < LOW_W + 12]
        while len(self.gulls) < 3:
            self.gulls.append(self._new_gull())
        # The crab: a scuttle along the sand, a pause
        self._crab_t -= dt
        if self._crab_t <= 0:
            self._crab_walking = not self._crab_walking
            self._crab_t = rng.uniform(0.8, 2.2) if self._crab_walking else rng.uniform(2, 7)
            if self._crab_walking and rng.random() < 0.4:
                self.crab_dir *= -1
        if self._crab_walking:
            self.crab_x += self.crab_dir * 7 * dt
            if not 138 < self.crab_x < 246:
                self.crab_dir *= -1
                self.crab_x = min(max(self.crab_x, 138), 246)

    def wave(self, x: float) -> float:
        """The surface's height over its rest at x: a swell and a chop, higher in the wind."""
        w = 0.5 + _clamp(self.c.wind)
        return math.sin(x * 0.11 + self.t * 1.3) * 0.75 + math.sin(x * 0.29 - self.t * 2.1) * 0.35 * w

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def _sun_x(self) -> Optional[float]:
        h = self.hour
        if 5.6 < h < 20.4:
            return 54 + 240 * (h - 5.6) / 14.8
        return None

    def _draw_animals(self, world: pygame.Surface) -> None:
        # The sun's (or the moon's) glitter on the far water
        clear = 1 - self.c.clouds
        sx = self._sun_x()
        warm = (255, 240, 200)
        if sx is None:
            sx = 64 + 220 * min(1.0, ((self.hour - 20.4) % 24) / 9.2)
            warm = (214, 218, 206)
        if clear > 0.25:
            for k in range(60):
                y = HORIZON + 1 + (k * 7) % (WATER_Y - HORIZON - 1)
                x = sx + math.sin(k * 12.9898) * (2 + (y - HORIZON) * 0.9)
                if not 0 <= x < LOW_W or (self.land[int(x)] is not None and y <= SHORE_Y + 1):
                    continue                    # not on the open water
                if math.sin(self.t * 3.1 + k * 1.7) > 0.55:
                    _px(world, x, y, _mix(world.get_at((int(x), y))[:3], warm, 0.75 * clear))
        # The cog along the horizon, out past the headland
        if self.night < 0.8:
            world.set_clip(pygame.Rect(CAPE_END, 0, LOW_W - CAPE_END, LOW_H))
            img = self.cog_img if self.cog_dir > 0 else pygame.transform.flip(self.cog_img, True, False)
            world.blit(img, (round(self.cog_x), HORIZON - img.get_height() + 2))
            world.set_clip(None)
        world.blit(self.rocks, (0, 0))
        # The cormorant on its rock, the eider below it
        img = self.cormorant_wings if self.wings_open else self.cormorant_img
        if self.cormorant_face < 0:
            img = pygame.transform.flip(img, True, False)
        world.blit(img, (self.perch[0] - img.get_width() // 2, self.perch[1] - img.get_height() + 1))
        eider = self.eider_img if self.eider_dir > 0 else pygame.transform.flip(self.eider_img, True, False)
        world.blit(eider, (round(self.eider_x) - 5, WATER_Y - 4 + round(self.wave(self.eider_x))))
        # The gulls by day, flapping a while, then gliding
        for x, y, v, ph, clock in (self.gulls if self.night < 0.6 else ()):
            frame = 1 if clock > 1.6 else int(clock * 7) % 3
            img = self.gull_imgs[(0, 1, 2, 1)[frame] if clock <= 1.6 else 1]
            world.blit(img, (round(x) - 3, round(y + math.sin(ph * 0.9) * 2)))

    def _draw_weeds(self, s: pygame.Surface) -> None:
        swell = 1.0 + 0.8 * _clamp(self.c.wind)
        for x, h, ph, col, light in self.weeds:
            base = self.bottom.y(x)
            for k in range(int(h)):
                f = k / h
                sway = (math.sin(self.t * 1.1 + ph + k * 0.25) * 1.4 + math.sin(self.t * 0.5 + x * 0.05) * 1.2) * f * swell
                _px(s, x + sway, base - k, col if k % 4 else light)
        # The crab, about the sand
        img = self.crab_img
        step = int(self.t * 10) % 2 if self._crab_walking else 0
        s.blit(img, (round(self.crab_x) - 3, round(self.bottom.y(self.crab_x)) - 4 + step * 0))
        if step:
            _px(s, self.crab_x - 2, self.bottom.y(self.crab_x) - 1, (150, 64, 44))

    def _draw_surface(self, world: pygame.Surface) -> None:
        crest, under = (204, 232, 228), (104, 162, 170)
        wind = _clamp(self.c.wind)
        for x in range(0, LOW_W):
            off = self.wave(x)
            y = WATER_Y + round(off)
            world.set_at((x, y), crest)
            world.set_at((x, WATER_Y + 1), under)
            if wind > 0.3 and off < -0.6 and (x * 7 + int(self.t * 2.5) * 13) % 29 < int(wind * 6):
                world.set_at((x, y - 1), (244, 248, 246))       # foam on a crest

    def _draw_behind_player(self, world: pygame.Surface) -> None:
        world.blit(self.boat_back, (0, 0))
        # The pennant at the masthead, streaming with the wind
        wind = self.c.wind
        way = 1 if wind >= 0 else -1
        length = 4 + round(3 * min(1.0, abs(wind) + 0.2))
        for k in range(1, length + 1):
            flap = math.sin(self.t * (4 + 6 * abs(wind)) - k * 0.9) * (0.3 + 0.12 * k) * (1 - 0.5 * abs(wind))
            droop = (1 - min(1.0, abs(wind) + 0.25)) * k * 0.6
            colour = (176, 52, 42) if k < length else (150, 40, 34)
            _px(world, _MAST_X + way * k, _MAST_TOP - 1 + flap + droop, colour)
            if k < length - 1:
                _px(world, _MAST_X + way * k, _MAST_TOP + flap + droop, (150, 40, 34))

    def _draw_before_player(self, world: pygame.Surface) -> None:
        world.blit(self.boat_near, (0, 0))
        # The water lapping at the waterline, and a little foam at the stem
        crest = (204, 232, 228)
        body = (88, 146, 156)
        for x, (top, bottom) in self.hull.items():
            y = WATER_Y + round(self.wave(x))
            if y <= WATER_Y:
                world.set_at((x, y), crest)
                for yy in range(y + 1, WATER_Y + 1):
                    world.set_at((x, yy), body)
        if math.sin(self.t * 2.3) > 0.2:
            _px(world, 79, WATER_Y + round(self.wave(79)) - 1, (236, 244, 240))

    def _draw_unlit(self, frame: pygame.Surface) -> None:
        """The town's lit windows and the beacon's fire by night, mirrored in the water."""
        if self.night < 0.25:
            return
        k = _clamp((self.night - 0.25) / 0.45)
        for x, y, ph in self.windows:
            glow = 0.7 + 0.3 * math.sin(self.t * 0.8 + ph)
            c = _mix(frame.get_at((x, y))[:3], _WINDOW_LIT, k * glow)
            frame.set_at((x, y), c)
            ry = 2 * SHORE_Y - y + 2
            if SHORE_Y < ry < SHORE_Y + 8 and math.sin(self.t * 2 + ph * 3 + ry) > -0.2:
                frame.set_at((x, ry), _mix(frame.get_at((x, ry))[:3], _WINDOW_LIT, 0.35 * k))
        bx, by = self.beacon
        flick = 0.5 + 0.5 * math.sin(self.t * 9.0) * math.sin(self.t * 5.3 + 1)
        glow = pygame.Surface((13, 13), pygame.SRCALPHA)
        pygame.draw.circle(glow, (255, 170, 80, round(60 * k)), (6, 6), 6)
        pygame.draw.circle(glow, (255, 196, 110, round(90 * k)), (6, 6), 3)
        frame.blit(glow, (bx - 6, by - 6))
        _px(frame, bx, by, _mix((255, 150, 60), (255, 236, 160), flick))
        _px(frame, bx - 1, by + 1, (255, 140, 50))
        _px(frame, bx + 1, by + 1, (255, 170, 70))
        _px(frame, bx, by - 1 - (flick > 0.6), (255, 214, 120))
        for d in range(2, 12, 2):
            if math.sin(self.t * 3 + d) > -0.3:
                _px(frame, bx + math.sin(self.t * 2 + d) * 0.8, SHORE_Y + d, _mix(frame.get_at((bx, SHORE_Y + d))[:3],
                                                                                    (255, 176, 90), 0.4 * k))
