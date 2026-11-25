"""The fishing minigame's bend in the wood: a shaded pool under the trees.

A ``PondScene`` (``fishing_scene.py``) of its own look, drawn the same way, as pixel art
at ``LOW_W`` x ``LOW_H`` scaled up, lit by the hour and in the game's weather.

The river bends through the broadleaf wood, and the trees close over it: leaves along the
top of the picture, with one gap of sky in the middle, through which shafts of sunlight
slant down onto the water by day, dust glinting in them. The player stands on the mossy
inside of the bend under a birch, bracken beside him (toadstools in Autumn). Across the
pool the outside of the bend is a steep bank, undercut by the water, its roots hanging
bare into it; a huge old hollow oak leans out over it with one great branch, where a red
squirrel runs by day and an owl sits at night; an elder flowers by the water, and at its
foot a beaver has built its lodge of sticks. Behind, the wood goes back in paler and
paler trunks.

The beaver swims with its wake spreading behind it, rocks the float when it comes near
(``swimmer_x``) and now and then dives with a slap of its tail. At dawn and dusk a roe deer
comes down to the low shore to drink. Leaves come down in Autumn and float slowly off on
the water, brimstones flutter in the light in Summer, and in Winter ice rims the banks.

Under the water (``WOOD_BOTTOM``), brown as tea from the leaves: the inside of the bend a
sandy point bar, sloping down to the deep pool scoured out under the far bank, its bottom
strewn with fallen leaves and a sunken branch, a crayfish about the stones; under the
overhang the roots hang down, and a cast thrown too far catches in them.
"""

import math
import random
from typing import List, Optional, Tuple

import pygame

from .fishing_pond import LOW_W, LOW_H, WATER_Y, BANK_EDGE, WOOD_BOTTOM, Bottom
from .fishing_scene import (
    PondScene, Colour, BANK_TOP, _SNOW, _mix, _shade, _px, _pixmap, _clamp, _hash,
)

GAP = (112, 236)                # the opening in the canopy, where the sky shows
FAR_BANK = 55                   # the top of the steep far bank, the outside of the bend
LOW_SHORE = 61                  # the low shore on the far side, left of it, where the deer drinks
OAK_FOOT = (300, 55)
BRANCH_Y = 24                   # the oak's great branch over the water
_LODGE = (236, 262)             # the beaver's lodge, at the far bank's foot

# By season (0 Spring .. 3 Winter): the canopy's leaves, light to dark; None is bare
_LEAVES = {0: ((150, 192, 92), (110, 154, 70), (74, 114, 54)),
           1: ((96, 142, 64), (66, 108, 50), (42, 78, 40)),
           2: ((222, 160, 62), (186, 104, 44), (124, 80, 42)),
           3: None}
_BRACKEN = {0: ((120, 168, 76), (84, 128, 58)), 1: ((92, 140, 62), (62, 102, 48)),
            2: ((196, 112, 50), (150, 80, 40)), 3: ((132, 96, 66), (100, 74, 52))}
_MOSS = {0: (104, 140, 62), 1: (88, 128, 56), 2: (112, 120, 56), 3: (96, 106, 74)}
_LITTER = ((176, 110, 52), (140, 92, 50), (196, 150, 66), (110, 80, 52))
_BIRCH, _BIRCH_SHADE, _BIRCH_MARK = (230, 226, 214), (176, 174, 166), (40, 38, 36)
_BARK, _BARK_LIT, _BARK_DARK = (92, 82, 70), (126, 114, 98), (56, 50, 44)
_EARTH, _EARTH_DARK = (104, 78, 56), (70, 52, 40)
_ROOT, _ROOT_LIT = (100, 76, 54), (136, 106, 74)
_WATER_TOP, _WATER_LOW = (92, 100, 64), (16, 20, 16)

_BEAVER = (
    "......bb.",
    "..bbbbbbk",
    "bbBBBBBb.",
)
_BEAVER_PAL = {"b": (112, 76, 48), "B": (82, 56, 38), "k": (30, 26, 24)}

_DEER = (
    "..k.......",
    ".kk.......",
    "bbbb......",
    "kbb.......",
    "..bb......",
    "..bbbbbbb.",
    "..bbbbbbbw",
    "...bbbbbb.",
    "...l...l..",
    "...l...l..",
    "..l....l..",
)
_DEER_DRINKING = (
    "..........",
    "..........",
    "..........",
    "..........",
    "..........",
    "...bbbbbb.",
    "..bbbbbbbw",
    ".bb.bbbbb.",
    "kbb.l...l.",
    "....l...l.",
    "...l....l.",
)
_DEER_PAL = {"b": (168, 98, 56), "k": (44, 34, 28), "w": (234, 226, 210), "l": (120, 76, 46)}
_DEER_WINTER = {"b": (124, 104, 84), "k": (44, 34, 28), "w": (234, 226, 210), "l": (96, 78, 60)}

_SQUIRREL = (("..rr.", "r.rrr", ".rrrk", "..r.r"), ("rr...", "r.rrr", ".rrrk", ".r..r"))
_SQUIRREL_PAL = {"r": (178, 82, 40), "k": (30, 24, 20)}

_OWL = (
    ".b.b.",
    "bbbbb",
    "beBeb",
    "bbcbb",
    "bBbBb",
    ".bbb.",
    "..y..",
)
_OWL_PAL = {"b": (110, 88, 64), "B": (80, 62, 46), "e": (26, 22, 18), "c": (196, 170, 120), "y": (170, 140, 70)}

_CRAYFISH = ("k......", ".kbbbbt", "kbbbbt.", "..l.l..")
_CRAYFISH_PAL = {"k": (96, 70, 52), "b": (118, 86, 62), "t": (140, 104, 74), "l": (86, 64, 48)}


def _smooth(t: float) -> float:
    t = _clamp(t)
    return t * t * (3 - 2 * t)


def canopy_edge(x: float) -> float:
    """The lowest row of the canopy's leaves at x: low at the sides, lifted away over the gap."""
    base = 19 + 3 * math.sin(x * 0.13) + 2 * math.sin(x * 0.41 + 1)
    if x < 30:
        base += (30 - x) * 0.35                   # the birch's leaves hang lower over the player's bank
    if x > 252:
        base += 6 + 2 * math.sin(x * 0.27)        # the oak's crown
    opening = _smooth((x - GAP[0]) / 26) * _smooth((GAP[1] - x) / 26)
    return base + (-4 - base) * opening


class WoodScene(PondScene):
    """The bend in the wood (see the module)."""

    bottom: Bottom = WOOD_BOTTOM
    current = 1.2

    # ------------------------------------------------------------------
    # Built once
    # ------------------------------------------------------------------

    def _build_plants(self, rng: random.Random) -> None:
        """Starwort on the point bar, moss on the roots under the overhang; a few rushes by the near bank."""
        self.weeds = [(rng.uniform(92, 140), rng.uniform(3, 8), rng.uniform(0, 6.28)) for _ in range(12)]
        self.reeds = [(rng.uniform(70, 80), rng.uniform(3, 7), rng.uniform(0, 6.28), False) for _ in range(4)]

    @property
    def swimmer_x(self) -> float:
        return self.beaver_x

    def _start_animals(self) -> None:
        rng = self.rng
        self.beaver_x, self.beaver_dir = rng.uniform(180, 262), rng.choice((-1, 1))
        self.beaver_under = 0.0                 # seconds still under, after a dive
        self._dive_in = rng.uniform(20, 45)
        self.beaver_img = _pixmap(_BEAVER, _BEAVER_PAL)
        winter = self.season == 3
        pal = _DEER_WINTER if winter else _DEER_PAL
        self.deer_imgs = (_pixmap(_DEER, pal), _pixmap(_DEER_DRINKING, pal))
        # The deer comes at dawn and dusk: x, what it is doing, seconds left at it
        dusk_or_dawn = 4.8 < self.hour < 8.6 or 17.0 < self.hour < 21.2
        self.deer: Optional[List] = [86.0, "wait", rng.uniform(3, 15)] if dusk_or_dawn and rng.random() < 0.8 else None
        self.squirrel_imgs = [_pixmap(rows, _SQUIRREL_PAL) for rows in _SQUIRREL]
        self.squirrel: Optional[List[float]] = None
        self._squirrel_in = rng.uniform(6, 20)
        self.owl_img = _pixmap(_OWL, _OWL_PAL)
        self.owl_face = 1
        self._owl_t = rng.uniform(3, 8)
        self.crayfish_img = _pixmap(_CRAYFISH, _CRAYFISH_PAL)
        self.crayfish_x, self._crayfish_t, self._crayfish_v = rng.uniform(150, 230), rng.uniform(2, 6), 0.0
        self.falling: List[List[float]] = []     # leaves coming down: x, y, phase, colour index
        self.floating: List[List[float]] = []    # and lying on the water: x, age, colour index
        self.motes = [(rng.uniform(0, 1), rng.uniform(0, 1), rng.uniform(0, 6.28)) for _ in range(18)]
        self.butterflies = [rng.uniform(0, 6.28) for _ in range(2)] \
            if self.season == 1 and self.night < 0.3 and self.c.rain < 0.1 else []
        self.rays = [(rng.uniform(126, 214), rng.uniform(5, 9), rng.uniform(0, 6.28)) for _ in range(4)]

    def _haze(self) -> Colour:
        return _mix((96, 124, 100), self.sky_low, 0.4)

    # -- above the water ------------------------------------------------

    def _build_backdrop(self, rng: random.Random) -> pygame.Surface:
        s = pygame.Surface((LOW_W, WATER_Y + 1), pygame.SRCALPHA)
        self._build_deep_wood(s, rng)
        self._build_far_bank(s, rng)
        self._build_canopy(s, rng)
        self._build_oak(s, rng)
        self._build_near_bank(s, rng)
        return s

    def _build_deep_wood(self, s: pygame.Surface, rng: random.Random) -> None:
        """The wood going back behind the far bank: paler trunks the farther, undergrowth, the far crowns in the gap."""
        haze = self._haze()
        winter = self.season == 3
        far_leaf = _mix((84, 112, 84) if not winter else (110, 108, 104), haze, 0.5)
        for x in range(LOW_W):
            top = 27 + 3 * math.sin(x * 0.11) + 2 * math.sin(x * 0.37) - 2 * (_hash(x // 3, 0, 30) < 0.3)
            for y in range(int(top), WATER_Y + 1):
                depth = _clamp((y - top) / (WATER_Y - top))
                c = _mix(far_leaf, _mix((44, 62, 48), haze, 0.3), depth ** 0.8)
                if winter and y < top + 2:
                    c = _mix(_SNOW, c, 0.5) if self.snowy else _mix((130, 124, 118), c, 0.4)
                _px(s, x, y, c)
        # The trees behind: the farthest only pale trunks going up into the far foliage; the nearer ones
        # darker, each under a crown of its own, which shows against the sky in the canopy's gap
        for x, width, k, birch in ((24, 1, 0.65, False), (66, 1, 0.65, True), (98, 2, 0.5, False), (138, 1, 0.65, False),
                                   (152, 2, 0.45, True), (184, 1, 0.65, False), (196, 3, 0.4, False), (226, 2, 0.45, True),
                                   (246, 1, 0.65, False), (268, 2, 0.5, False), (316, 2, 0.5, True)):
            near = _clamp((0.62 - k) / 0.22)                 # 0 far off .. 1 the nearest
            if near <= 0:
                start = int(self._far_top(x)) + 3            # lost in the far foliage
            else:
                rx = (8 + 6 * near) * (0.75 if birch else 1.0)
                ry = 9 + 6 * near
                cy = self._far_top(x) - 2 - 4 * near
                start = int(cy)
            for y in range(start, WATER_Y - 4):
                for dx in range(width):
                    if birch:
                        c = _BIRCH_SHADE if dx == width - 1 and width > 1 else _BIRCH
                        if _hash(x, y // 2, 31) < 0.18:
                            c = _BIRCH_MARK
                    else:
                        c = _BARK_LIT if dx == 0 and width > 1 else _BARK
                    _px(s, x + dx, y, _mix(c, haze, k))
            if near > 0:
                self._far_crown(s, rng, x + width / 2, cy, rx, ry, k, birch)
        # Undergrowth along the far side: low dark bushes and ferns
        green = _BRACKEN[self.season][1]
        for x in range(LOW_W):
            h = 3 + 3 * _hash(x // 3, 1, 32) + 2 * math.sin(x * 0.2)
            for y in range(int(WATER_Y - 8 - h), WATER_Y - 6):
                _px(s, x, y, _mix(green, haze, 0.45) if _hash(x, y, 33) > 0.25 else _mix(green, (20, 30, 20), 0.4))

    @staticmethod
    def _far_top(x: float) -> float:
        """The top of the far wood's foliage, the line the trees beyond the bank make."""
        return 27 + 3 * math.sin(x * 0.11) + 2 * math.sin(x * 0.37)

    def _far_crown(self, s: pygame.Surface, rng: random.Random, cx: float, cy: float, rx: float, ry: float,
                   k: float, birch: bool) -> None:
        """A tree's crown behind the bank, hazed by its distance: limbs from the trunk up into it, and over
        them clumps of leaves lit from above and the left, gaps between them showing the limbs; a birch's
        narrower, looser and lighter. In Winter only its limbs, forking into twigs."""
        haze = self._haze()
        bark = _mix(_BIRCH if birch else _BARK, haze, k)
        twig = _mix((84, 76, 68), haze, k)
        base = (cx, cy + ry * 0.55)

        leaves = _LEAVES[self.season]
        deepest = 3 if leaves is None else 1             # in leaf, only the main limbs, hidden in the crown

        def limb(x, y, angle, length, depth):
            for r in range(int(length)):
                x += math.sin(math.radians(angle))
                y -= math.cos(math.radians(angle))
                _px(s, x, y, bark if depth == 0 else twig)
                if self.snowy and depth > 0 and r % 3 == 1:
                    _px(s, x, y - 1, _mix(_SNOW, haze, k * 0.6))
            if depth < deepest:
                for turn in (-1, 1):
                    limb(x, y, angle + turn * rng.uniform(18, 34), length * rng.uniform(0.6, 0.75), depth + 1)

        for angle in (-28, -6, 22) if not birch else (-14, 12):
            limb(base[0], base[1], angle + rng.uniform(-6, 6), ry * (0.5 if leaves else 0.6), 0 if leaves else 1)
        if leaves is None:
            return
        light, mid, dark = (_mix(c, haze, k) for c in leaves)
        if birch:
            light, mid = _mix(light, (200, 214, 150), 0.25), _mix(mid, light, 0.3)
        lobes = [(cx + rx * 0.55 * rng.uniform(-1, 1), cy + ry * 0.55 * rng.uniform(-1, 0.7),
                  rx * rng.uniform(0.4, 0.56), ry * rng.uniform(0.32, 0.45)) for _ in range(14)]
        lobes.sort(key=lambda lobe: -lobe[1])                  # the lower clumps first, the upper over them
        for lx, ly, lrx, lry in lobes:
            for y in range(int(ly - lry) - 1, int(ly + lry) + 2):
                for x in range(int(lx - lrx) - 1, int(lx + lrx) + 2):
                    d = ((x - lx) / lrx) ** 2 + ((y - ly) / lry) ** 2
                    if d > 1 - 0.35 * _hash(x, y, 65) or _hash(x, y, 66) < (0.12 if birch else 0.03):
                        continue
                    shade = (x - lx) * 0.5 + (y - ly)
                    c = light if shade < -lry * 0.3 else mid if shade < lry * 0.4 else dark
                    if self.season == 2 and _hash(x // 2, y // 2, 67) < 0.3:
                        c = _mix(c, _mix((96, 128, 60), haze, k), 0.5)
                    _px(s, x, y, c)

    def _build_far_bank(self, s: pygame.Surface, rng: random.Random) -> None:
        """The low shore on the left where the deer drinks, the steep undercut bank of the bend, the elder,
        the beaver's lodge."""
        moss = _MOSS[self.season]
        snow = self.snowy
        for x in range(BANK_EDGE, LOW_W):
            rise = _smooth((x - 150) / 40)
            top = LOW_SHORE + (FAR_BANK - LOW_SHORE) * rise + 0.6 * math.sin(x * 0.7)
            for y in range(int(top), WATER_Y + 1):
                d = y - int(top)
                if d < 1:
                    c = _SNOW if snow else moss
                elif rise < 0.3:
                    c = (172, 154, 114) if _hash(x, y, 34) > 0.3 else (140, 128, 104)   # gravel shore
                else:
                    c = _EARTH if _hash(x, y, 35) > 0.2 else _EARTH_DARK
                    if y >= WATER_Y - 2:
                        c = _shade(c, 0.7)                                           # wet
                _px(s, x, y, c)
            if not snow and _hash(x, 2, 36) < 0.25:
                _px(s, x, top - 1, _shade(moss, 0.85))
        # Roots out of the bank's face, the higher the bank the more
        for x0 in range(178, 296, 7):
            if _hash(x0, 3, 37) < 0.7:
                x, y = x0 + 0.0, FAR_BANK + 1 + 2 * _hash(x0, 4, 37)
                for k in range(int(4 + 6 * _hash(x0, 5, 37))):
                    x += (_hash(x0, k, 38) - 0.6) * 1.4
                    y += 1
                    if y > WATER_Y:
                        break
                    _px(s, x, y, _ROOT if k % 3 else _ROOT_LIT)
        # The overhang: the bank's lip jutting out over the pool, dark under it, roots down into the water
        for x in range(280, 300):
            lip = FAR_BANK + 1 + (300 - x) * 0.12
            for y in range(int(lip), int(lip) + 4):
                _px(s, x, y, _EARTH if y < lip + 2 else _EARTH_DARK)
            for y in range(int(lip) + 4, WATER_Y + 1):
                _px(s, x, y, _mix((26, 22, 18), _EARTH_DARK, 0.3))
        for x in range(281, 299, 3):
            for y in range(int(FAR_BANK + 5 + (300 - x) * 0.12), WATER_Y + 1):
                _px(s, x + math.sin(y * 0.6 + x) * 0.6, y, _ROOT)
        self._build_elder(s, rng)
        # The beaver's lodge: a dome of gnawed sticks and mud at the water
        x0, x1 = _LODGE
        mid = (x0 + x1) / 2
        for x in range(x0, x1 + 1):
            top = WATER_Y - 15 * math.sqrt(max(0.0, 1 - ((x - mid) / ((x1 - x0) / 2)) ** 2)) ** 0.8
            for y in range(int(top), WATER_Y + 1):
                c = (70, 56, 42) if _hash(x, y, 39) < 0.5 else (104, 84, 62)
                if y - top < 1.2:
                    c = (132, 108, 80)                      # the light catching its top
                if _hash(x, y, 40) < 0.12:
                    c = (172, 150, 118)                      # a peeled stick
                if snow and y - top < 1.5:
                    c = _SNOW
                _px(s, x, y, c)
        for k in range(18):
            x = rng.uniform(x0 + 2, x1 - 2)
            y = rng.uniform(WATER_Y - 12, WATER_Y - 1)
            if y < WATER_Y - 15 * math.sqrt(max(0.0, 1 - ((x - mid) / ((x1 - x0) / 2)) ** 2)) ** 0.8 + 1:
                continue
            a = rng.uniform(-0.8, 0.8)
            for j in range(-3, 4):
                _px(s, x + j * math.cos(a), y + j * math.sin(a) * 0.5, (150, 124, 90) if j % 2 else (110, 88, 66))

    def _build_elder(self, s: pygame.Surface, rng: random.Random) -> None:
        """An elder on the far bank: white umbels in Spring and Summer, black berries in Autumn, bare in Winter."""
        cx, cy = 172, 46
        for lean in (-0.5, -0.1, 0.35):
            for y in range(cy - 4, FAR_BANK + 3):
                _px(s, cx + (FAR_BANK + 3 - y) * lean * 0.6, y, _BARK)
        leaves = _LEAVES[self.season]
        for y in range(cy - 10, cy + 8):
            for x in range(cx - 15, cx + 16):
                d = ((x - cx) / 15) ** 2 + ((y - cy + 1) / 9) ** 2 - 0.25 * math.sin(x * 0.7) * (y < cy)
                if d > 1 - 0.3 * _hash(x, y, 41):
                    continue
                if leaves is None:
                    if _hash(x, y, 42) < 0.18:
                        _px(s, x, y, (110, 96, 80))
                    continue
                c = leaves[1] if (x - cx) * 0.6 + (y - cy) > 0 else leaves[0]
                if _hash(x, y, 43) < 0.2:
                    c = leaves[2]
                _px(s, x, y, c)
        for _ in range(14):
            x, y = cx + rng.uniform(-12, 12), cy + rng.uniform(-8, 4)
            if self.season in (0, 1):
                for dx in (-1, 0, 1):
                    _px(s, x + dx, y, (240, 236, 210))      # a flat umbel of flowers
                _px(s, x, y - 1, (248, 246, 228))
            elif self.season == 2:
                for dx, dy in ((0, 0), (1, 0), (0, 1)):
                    _px(s, x + dx, y + dy, (52, 30, 46))   # berries

    def _build_oak(self, s: pygame.Surface, rng: random.Random) -> None:
        """The old oak at the bend: a huge hollow trunk leaning out, its great branch over the water."""
        fx, fy = OAK_FOOT
        for y in range(-2, fy + 1):
            t = (fy - y) / (fy + 2)
            mid = fx - 9 * t * t
            half = 8.5 - 3.5 * t + (3 if y > fy - 3 else 0)
            for x in range(int(mid - half), int(mid + half) + 1):
                side = (x - mid) / half
                c = _BARK_LIT if side < -0.45 else _BARK if side < 0.4 else _BARK_DARK
                if _hash(x // 2, y, 44) < 0.25:
                    c = _BARK_DARK                               # deep fissures, running up
                _px(s, x, y, c)
        # Its hollow, low on the trunk, and a knot hole higher up
        for (hx, hy, rx, ry) in ((fx - 2, fy - 12, 2, 4), (fx - 6, 26, 1, 2)):
            for y in range(hy - ry, hy + ry + 1):
                for x in range(hx - rx, hx + rx + 1):
                    if ((x - hx) / (rx + 0.5)) ** 2 + ((y - hy) / (ry + 0.5)) ** 2 <= 1:
                        _px(s, x, y, (24, 20, 16))
            _px(s, hx - rx - 1, hy - ry, _BARK_LIT)
        # Its roots, gripping the bank's lip
        for dx in (-10, -6, 7, 11):
            for k in range(5):
                _px(s, fx + dx + (k if dx > 0 else -k) * 0.6, fy - 1 + k * 0.7, _BARK if k % 2 else _BARK_DARK)
        # The great branch, thinning as it reaches out over the pool
        for x in range(206, fx - 4):
            t = (x - 206) / (fx - 210)
            y = BRANCH_Y + 3 * (1 - t) ** 2 - 1.5 * math.sin(t * 3)
            thick = 1 + 3 * t
            for k in range(int(thick) + 1):
                _px(s, x, y + k, _BARK_LIT if k == 0 else _BARK if k < thick - 0.5 else _BARK_DARK)
        for x0, length, way in ((214, 6, -1), (230, 7, 1), (248, 5, -1), (262, 6, 1)):
            y0 = BRANCH_Y + 3 * (1 - (x0 - 206) / (fx - 210)) ** 2
            for k in range(length):
                _px(s, x0 + k * 0.5, y0 + way * k * 0.7 - 1, _BARK)
        # Its leaves: clumps along the branch and round the top of the trunk, under the canopy's
        leaves = _LEAVES[self.season]
        if leaves is not None:
            for _ in range(26):
                bx = rng.uniform(210, 314)
                by = (BRANCH_Y - rng.uniform(1, 6)) if bx < 288 else rng.uniform(-2, 22)
                r = rng.uniform(2.5, 4.5)
                for y in range(int(by - r), int(by + r) + 1):
                    for x in range(int(bx - r - 1), int(bx + r) + 2):
                        if ((x - bx) / (r + 1)) ** 2 + ((y - by) / r) ** 2 <= 1 - 0.3 * _hash(x, y, 61):
                            up = (y - by) < -r * 0.2
                            c = leaves[0] if up else leaves[1] if _hash(x, y, 62) > 0.3 else leaves[2]
                            if self.season == 2 and _hash(x // 3, y // 3, 63) < 0.3:
                                c = _mix(c, (96, 128, 60), 0.5)
                            _px(s, x, y, _SNOW if self.snowy and up and _hash(x, y, 64) < 0.5 else c)
        self.branch = lambda x: BRANCH_Y + 3 * (1 - (x - 206) / (fx - 210)) ** 2 - 1.5 * math.sin((x - 206) / (fx - 210) * 3)

    def _build_canopy(self, s: pygame.Surface, rng: random.Random) -> None:
        """The leaves closing over the river along the top, with the gap in the middle; bare boughs in Winter."""
        leaves = _LEAVES[self.season]
        if leaves is None:
            twig = (70, 62, 56)
            for _ in range(70):
                x, y = rng.uniform(0, LOW_W), rng.uniform(-4, 6)
                if GAP[0] + 20 < x < GAP[1] - 20 and rng.random() < 0.7:
                    continue
                a = rng.uniform(0.6, 2.5)
                for k in range(int(rng.uniform(8, 22))):
                    a += rng.uniform(-0.3, 0.3)
                    x += math.cos(a)
                    y += abs(math.sin(a)) * 0.8
                    if y > canopy_edge(x) + 4:
                        break
                    _px(s, x, y, twig)
                    if self.snowy and rng.random() < 0.3:
                        _px(s, x, y - 1, _SNOW)
            return
        light, mid, dark = leaves
        for x in range(LOW_W):
            edge = canopy_edge(x)
            if _hash(x // 2, 5, 45) < 0.3:
                edge += 1 + 3 * _hash(x, 6, 45)                 # sprays of leaves hanging lower
            for y in range(0, int(edge) + 1):
                # Clumps of leaves, lit on top and shaded under, the underside of the whole darker
                cx, cy = x // 7, (y + 3 * (x // 7 % 2)) // 6
                inside = ((x % 7) - 3) ** 2 / 12 + (((y + 3 * (x // 7 % 2)) % 6) - 2.5) ** 2 / 8
                n = _hash(x, y, 47) * 0.35 + (0.65 if inside < 0.55 + 0.4 * _hash(cx, cy, 46) else 0.0)
                top_lit = (((y + 3 * (x // 7 % 2)) % 6) < 3)
                lit = (edge - y) / max(1.0, edge)
                c = light if n > 0.7 and top_lit else mid if n > 0.45 or lit > 0.6 else dark
                if self.season == 2 and _hash(x // 3, y // 3, 48) < 0.25:
                    c = _mix(c, (96, 128, 60), 0.6)             # some still green
                elif self.season == 2 and _hash(x // 3, y // 3, 49) < 0.15:
                    c = (176, 62, 40)                           # some red
                if y >= edge - 1 and _hash(x, y, 50) < 0.5:
                    continue                                    # a ragged edge
                _px(s, x, y, c)

    def _build_near_bank(self, s: pygame.Surface, rng: random.Random) -> None:
        """The player's mossy bank: the birch, bracken, a mossy stone by the water, toadstools in Autumn."""
        moss = _SNOW if self.snowy else _MOSS[self.season]
        # The birch, its leaves hanging over
        for y in range(-2, BANK_TOP + 1):
            for x in range(8, 14):
                c = _BIRCH_SHADE if x >= 12 else _BIRCH
                if _hash(x // 2, y, 51) < 0.16 or (y > BANK_TOP - 8 and _hash(x, y, 52) < 0.45):
                    c = _BIRCH_MARK                             # its marks, and the dark bark at its foot
                _px(s, x, y, c)
        leaves = _LEAVES[self.season]
        for k in range(16):
            x, y = 12 + rng.uniform(-2, 2), rng.uniform(2, 20)
            way = 1 if k % 3 else -1
            for j in range(int(rng.uniform(6, 14))):
                x += way * 0.8
                y += 0.35 * j * 0.2 + 0.2
                _px(s, x, y, (84, 70, 58))
                if leaves is not None and rng.random() < 0.7:
                    _px(s, x, y + 1, leaves[j % 2])
        bracken = _BRACKEN[self.season]
        for x in range(0, BANK_EDGE + 1):
            top = BANK_TOP if x <= 70 else BANK_TOP + (x - 70) / (BANK_EDGE - 70) * (WATER_Y - BANK_TOP)
            top += 0.5 * math.sin(x * 1.3)
            for y in range(int(top), WATER_Y + 1):
                d = y - int(top)
                c = moss if d < 2 else _EARTH if d < 6 else _EARTH_DARK
                if d < 2 and not self.snowy and self.season == 2 and _hash(x, y, 53) < 0.3:
                    c = _LITTER[int(_hash(x, y, 54) * 4)]
                elif d >= 2 and _hash(x, y, 55) < 0.12:
                    c = _ROOT
                _px(s, x, y, c)
        # Bracken fronds round the birch and by the player's feet
        for x0, h in ((20, 9), (26, 12), (33, 8), (64, 7)):
            for k in range(h):
                for side in (-1, 1):
                    w = int((h - k) * 0.45)
                    for j in range(w):
                        _px(s, x0 + side * j, BANK_TOP - 1 - k + j * 0.4, bracken[0] if j % 2 else bracken[1])
                _px(s, x0, BANK_TOP - 1 - k, bracken[1])
        # A mossy stone at the water's edge
        for y in range(WATER_Y - 4, WATER_Y + 1):
            for x in range(68, 77):
                if ((x - 72) / 4.5) ** 2 + ((y - WATER_Y) / 4.5) ** 2 <= 1:
                    c = (126, 124, 116) if (x - 72) + (y - WATER_Y + 2) < 0 else (96, 94, 88)
                    if y <= WATER_Y - 3:
                        c = _SNOW if self.snowy else _MOSS[self.season]
                    _px(s, x, y, c)
        if self.season == 2:
            for x in (30, 58, 61):
                for y in range(BANK_TOP - 2, BANK_TOP):
                    _px(s, x, y, (226, 220, 200))
                for dx in (-1, 0, 1):
                    _px(s, x + dx, BANK_TOP - 3, (200, 40, 32))
                _px(s, x, BANK_TOP - 4, (214, 48, 36))
                _px(s, x - 1, BANK_TOP - 3, (240, 230, 220))

    # -- under the water ---------------------------------------------------

    def _build_under(self, rng: random.Random) -> pygame.Surface:
        s = pygame.Surface((LOW_W, LOW_H), pygame.SRCALPHA)
        for y in range(WATER_Y, LOW_H):
            s.fill(_mix(_WATER_TOP, _WATER_LOW, ((y - WATER_Y) / (LOW_H - WATER_Y)) ** 0.8), (0, y, LOW_W, 1))
        for x in range(LOW_W):
            back = max(self.bottom.y(x) - 14 - 4 * math.sin(x * 0.06), WATER_Y + 10)
            for y in range(int(back), LOW_H):
                s.set_at((x, y), _mix(s.get_at((x, y))[:3], (40, 46, 32), 0.45))
        # The bank, the point bar's sand, the pool's silt and leaves, the far bank's earth
        for x in range(LOW_W):
            b = self.bottom.y(x)
            silt = _clamp((x - 170) / 60)
            for y in range(int(b), LOW_H):
                d = y - int(b)
                if x <= BANK_EDGE:
                    c = _EARTH if d < 6 else _EARTH_DARK
                elif x >= 290:
                    c = _EARTH_DARK if _hash(x, y, 56) < 0.6 else _EARTH
                else:
                    sand = (178, 158, 112) if d < 2 else (136, 120, 88) if d < 7 else (100, 88, 68)
                    mud = (82, 70, 50) if d < 3 else (60, 52, 40)
                    c = _mix(sand, mud, silt)
                if 0 < d < 7 and x > BANK_EDGE and silt < 0.5 and (y + x // 3) % 4 == 0:
                    c = _shade(c, 0.92)                                     # layers in the sand
                if d < 1 and x > BANK_EDGE and _hash(x, y, 57) < 0.18 + 0.3 * silt:
                    c = _LITTER[int(_hash(x, y, 58) * 4)]                   # fallen leaves
                elif _hash(x, y, 59) < 0.06:
                    c = _shade(c, 0.85)
                s.set_at((x, y), c)
        # Stones on the point bar, where the crayfish lives
        for _ in range(10):
            x = rng.uniform(96, 200)
            y = self.bottom.y(x)
            r = rng.choice((1, 2, 2))
            pygame.draw.ellipse(s, (104, 104, 96), (x - r, y - r, 2 * r + 2, r + 1))
            _px(s, x - r + 1, y - r, (140, 140, 128))
        # A sunken branch in the pool
        pts = [(232, self.bottom.y(232) - 2), (250, self.bottom.y(250) - 3), (270, self.bottom.y(270) - 2)]
        pygame.draw.lines(s, (58, 48, 38), False, pts, 2)
        pygame.draw.line(s, (58, 48, 38), (246, self.bottom.y(246) - 3), (240, self.bottom.y(246) - 11), 1)
        pygame.draw.line(s, (58, 48, 38), (262, self.bottom.y(262) - 3), (266, self.bottom.y(262) - 9), 1)
        # The roots hanging from the overhang into the pool, moss on them, down to the bank's foot
        for x0 in range(270, 304, 2):
            x, y = float(x0), WATER_Y + 1.0
            end = self.bottom.y(min(LOW_W - 1, x0 + 8)) - rng.uniform(0, 4) if x0 > 292 else WATER_Y + rng.uniform(8, 30)
            while y < end:
                x += rng.uniform(-0.7, 0.9)
                _px(s, x, y, _ROOT if rng.random() < 0.7 else _ROOT_LIT)
                if rng.random() < 0.1:
                    _px(s, x + 1, y, (70, 104, 58))           # water moss
                y += 1
        return s

    # ------------------------------------------------------------------
    # What moves
    # ------------------------------------------------------------------

    def _update_animals(self, dt: float) -> None:
        rng = self.rng
        # The beaver: about the pool, now and then a slap of its tail and down for a while
        if self.beaver_under > 0:
            self.beaver_under -= dt
            if self.beaver_under <= 0:
                self.beaver_x = rng.uniform(186, 258)
                self.add_ring(self.beaver_x, 3)
        else:
            self.beaver_x += self.beaver_dir * 3.2 * dt
            if self.beaver_x < 180 or self.beaver_x > 264:
                self.beaver_dir *= -1
                self.beaver_x = min(max(self.beaver_x, 180), 264)
            self._dive_in -= dt
            if self._dive_in <= 0:
                self.add_splash(self.beaver_x - self.beaver_dir * 4, 0.4)
                self.beaver_under = rng.uniform(5, 10)
                self._dive_in = rng.uniform(25, 55)
        # The deer: out of the wood, down to the water, drinking with a look up now and then, away again
        if self.deer is not None:
            d = self.deer
            d[2] -= dt
            if d[1] == "wait" and d[2] <= 0:
                d[1], d[2] = "come", 0.0
            elif d[1] == "come":
                d[0] += 4.0 * dt
                if d[0] >= 122:
                    d[1], d[2] = "drink", rng.uniform(18, 36)
            elif d[1] in ("drink", "look"):
                if d[2] <= 0:
                    d[1], d[2] = "go", 0.0
                elif rng.random() < dt * 0.25:
                    d[1] = "look" if d[1] == "drink" else "drink"
            elif d[1] == "go":
                d[0] -= 5.0 * dt
                if d[0] < 80:
                    d[1], d[2] = "wait", rng.uniform(40, 90)
        # The squirrel along the oak's branch, by day
        if self.squirrel is None:
            self._squirrel_in -= dt
            if self._squirrel_in <= 0 and self.night < 0.5:
                self.squirrel = [288.0, -1.0, rng.uniform(212, 240)]     # x, way, where it turns
        else:
            sq = self.squirrel
            sq[0] += sq[1] * 16 * dt
            if sq[1] < 0 and sq[0] <= sq[2]:
                sq[1] = 1.0
            elif sq[1] > 0 and sq[0] >= 290:
                self.squirrel = None
                self._squirrel_in = rng.uniform(15, 40)
        self._owl_t -= dt
        if self._owl_t <= 0:
            self.owl_face *= -1
            self._owl_t = rng.uniform(3, 9)
        # The crayfish: still, then a dart backwards
        self._crayfish_t -= dt
        if self._crayfish_t <= 0:
            self._crayfish_v = rng.choice((-1, 1)) * rng.uniform(14, 22)
            self._crayfish_t = rng.uniform(3, 9)
        self.crayfish_x = min(max(self.crayfish_x + self._crayfish_v * dt, 150), 232)
        self._crayfish_v *= max(0.0, 1 - 4 * dt)
        # Leaves coming down (most in Autumn), and lying on the water as it carries them off
        rate = {2: 1.2, 1: 0.08}.get(self.season, 0.0)       # a leaf a second in Autumn, the odd one in Summer
        rate *= 1 + 1.5 * abs(self.c.wind)
        if rng.random() < rate * dt:
            self.falling.append([rng.uniform(60, LOW_W), rng.uniform(8, 22), rng.uniform(0, 6.28), rng.randrange(4)])
        for leaf in self.falling:
            leaf[2] += dt
            leaf[1] += 5.5 * dt
            leaf[0] += (math.sin(leaf[2] * 2.2) * 9 + self.c.wind * 8) * dt
            if leaf[1] >= WATER_Y - 1:
                if BANK_EDGE < leaf[0] < LOW_W:
                    self.floating.append([leaf[0], 0.0, leaf[3]])
                    self.add_ring(leaf[0], 1.2)
                leaf[1] = 999.0
        self.falling = [f for f in self.falling if f[1] < 999.0]
        for f in self.floating:
            f[0] += self.current * 0.7 * dt
            f[1] += dt
        self.floating = [f for f in self.floating if f[1] < 60 and f[0] < LOW_W]

    def wave(self, x: float) -> float:
        """A still pool's surface: a slow, low ripple."""
        return math.sin(x * 0.22 - self.t * 0.9) * 0.45 + math.sin(x * 0.07 + self.t * 0.5) * 0.35

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def _draw_animals(self, world: pygame.Surface) -> None:
        # The deer at the low shore
        if self.deer is not None and self.deer[1] != "wait":
            x, state = self.deer[0], self.deer[1]
            img = self.deer_imgs[1 if state == "drink" else 0]
            if state != "go":
                img = pygame.transform.flip(img, True, False)     # facing the water and the way it walks
            world.blit(img, (round(x) - 5, LOW_SHORE - img.get_height() + 1))
        # The squirrel on the branch, the owl by night
        if self.squirrel is not None:
            x, way, _ = self.squirrel
            img = self.squirrel_imgs[int(self.t * 10) % 2]
            if way > 0:
                img = pygame.transform.flip(img, True, False)
            world.blit(img, (round(x) - 2, round(self.branch(x)) - 4))
        if self.night > 0.6:
            img = self.owl_img if self.owl_face > 0 else pygame.transform.flip(self.owl_img, True, False)
            world.blit(img, (229, round(self.branch(231)) - 7))
        # The beaver and its wake
        if self.beaver_under <= 0:
            x = self.beaver_x
            img = self.beaver_img if self.beaver_dir > 0 else pygame.transform.flip(self.beaver_img, True, False)
            world.blit(img, (round(x) - 4, WATER_Y - 2 + round(self.wave(x) * 0.5)))
            for k in range(1, 10):
                if (k + int(self.t * 6)) % 3:
                    back = x - self.beaver_dir * (4 + k)
                    _px(world, back, WATER_Y - 1 + (k > 5), (176, 186, 156))
                    _px(world, back, WATER_Y + 1 - (k < 3), (130, 146, 118))
        # Brimstones in the light
        for ph in self.butterflies:
            u = self.t * 0.4 + ph
            x = 170 + 50 * math.sin(u) + 6 * math.sin(u * 5.3)
            y = 44 + 10 * math.sin(u * 1.7) + 2 * math.sin(u * 9)
            _px(world, x, y, (236, 220, 96))
            if int(self.t * 14 + ph) % 2:
                _px(world, x + 1, y, (214, 196, 80))

    def _draw_weeds(self, s: pygame.Surface) -> None:
        col = (84, 120, 64) if self.season != 3 else (70, 96, 66)
        for x, h, ph in self.weeds:
            base = self.bottom.y(x)
            for k in range(int(h)):
                f = k / h
                _px(s, x + math.sin(self.t * 0.9 + ph + k * 0.4) * f + f * 0.6, base - k, col if k % 3 else _shade(col, 1.25))
        img = self.crayfish_img
        s.blit(img if self._crayfish_v <= 0 else pygame.transform.flip(img, True, False),
               (round(self.crayfish_x) - 3, round(self.bottom.y(self.crayfish_x)) - 4))
        # Leaves still coming down over the water
        for x, y, ph, k in self.falling:
            _px(s, x, y, _LITTER[k])
            if math.sin(ph * 3) > 0:
                _px(s, x + 1, y, _shade(_LITTER[k], 0.85))

    def _draw_surface(self, world: pygame.Surface) -> None:
        for x in range(BANK_EDGE - 1, LOW_W):
            world.set_at((x, WATER_Y + round(self.wave(x))), (176, 192, 158))
            world.set_at((x, WATER_Y + 1), (104, 122, 90))
        for x, age, k in self.floating:
            y = WATER_Y - 1 + round(self.wave(x))
            _px(world, x, y, _LITTER[k])
            _px(world, x + 1, y, _shade(_LITTER[k], 0.85))
        if self.season == 3 and (self.snowy or self.c.snow > 0.2):
            for x0, x1 in ((BANK_EDGE - 1, BANK_EDGE + 14), (276, LOW_W)):
                for x in range(x0, x1):
                    if _hash(x, 7, 60) < 0.85 - 0.5 * ((x - x0) / (x1 - x0) if x0 < 100 else (x1 - x) / (x1 - x0)):
                        _px(world, x, WATER_Y, (214, 228, 234))
                        _px(world, x, WATER_Y - 1, (232, 240, 244))

    def _draw_unlit(self, frame: pygame.Surface) -> None:
        """The sun's shafts through the gap in the leaves, dust glinting in them; fireflies at night."""
        super()._draw_unlit(frame)
        day = (1 - self.night) * (1 - self.c.clouds) * (1 - 0.6 * self.c.fog)
        if day < 0.08 or self.season == 3 and self.c.clouds > 0.4:
            return
        rays = pygame.Surface((LOW_W, WATER_Y + 1))
        rays.fill((0, 0, 0))
        warm = _mix((255, 236, 180), (255, 190, 120), _clamp(abs(self.hour - 12.5) / 6))
        slant = 0.55
        for x0, width, ph in self.rays:
            k = day * (0.75 + 0.25 * math.sin(self.t * 0.4 + ph))
            pts = [(x0, 0), (x0 + width, 0), (x0 + width + slant * WATER_Y, WATER_Y), (x0 + slant * WATER_Y, WATER_Y)]
            pygame.draw.polygon(rays, tuple(round(c * 0.11 * k) for c in warm), pts)
        frame.blit(rays, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        for i, (u, v, ph) in enumerate(self.motes):
            x0, width, _ = self.rays[i % len(self.rays)]
            y = (v * WATER_Y + self.t * 1.5 * (0.5 + u)) % WATER_Y
            x = x0 + width * u + slant * y + math.sin(self.t * 0.6 + ph) * 1.5
            if math.sin(self.t * 2.4 + ph * 3) > 0.2:
                _px(frame, x, y, _mix(frame.get_at((int(x) % LOW_W, int(y)))[:3], (255, 248, 214), 0.55 * day))
