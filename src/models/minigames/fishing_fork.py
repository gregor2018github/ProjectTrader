"""The fishing minigame's River Fork: open lowland where the river parts round an island.

A ``PondScene`` (``fishing_scene.py``) of its own look, drawn the same way, as pixel art
at ``LOW_W`` x ``LOW_H`` scaled up, lit by the hour and in the game's weather.

The player stands on a sandy bank under an old pollarded willow (its shoots green in
Spring, silvery in Summer, yellow in Autumn, bare and golden in Winter). Across the water
lies the island's tip, a meadow with a lone oak and sheep grazing, and on either side of it
the river's two arms winding off between willows into the flat country: a plank footbridge
over the left one, a post mill on the horizon turning with the wind, a farmstead with its
chimney smoking. The water flows: the ripples run downstream, and what drifts on it goes by
(petals in Spring, crowfoot flowers in Summer, leaves in Autumn, bits of ice in Winter). A
mute swan paddles against the stream, a kingfisher dives from a dead branch, swallows skim
the water on summer days and dragonflies hover by the rushes.

Under the water (``FORK_BOTTOM``): gravel and pebbles, two deep channels with the gravel bar
between them, water-crowfoot streaming in the current, a wicker eel trap on the bottom tied
to a stake on the bank, and a sunken willow log on the far slope, where a cast thrown too far
catches.
"""

import math
import random
from typing import List, Optional, Tuple

import pygame

from .fishing_pond import LOW_W, LOW_H, WATER_Y, BANK_EDGE, FORK_BOTTOM, Bottom
from .fishing_scene import (
    PondScene, Colour, BANK_TOP, _GRASS, _SNOW, _REEDS, _mix, _shade, _px, _pixmap, _clamp, _hash,
)

HORIZON = 43                    # the flat country's horizon
FAR_SHORE = 60                  # where the land across the water comes down to it
CURRENT = 6.0                   # low pixels a second the stream carries things along

# The river's two arms going off round the island: where each leaves the confluence, where it
# reaches the horizon, how far it bends and how wide it is at its near end
_LEFT_ARM = ((172.0, 61.0), (94.0, HORIZON + 1.0), -10.0, 17.0)
_RIGHT_ARM = ((278.0, 61.0), (322.0, HORIZON + 2.0), 6.0, 15.0)
_ISLAND_TIP = (224, FAR_SHORE)
_SNAG = (314, 49)               # the dead branch the kingfisher sits on: its top
_PERCH = (310, 52)
_STAKE_X = 72                   # the eel trap's stake on the bank

_SAND, _SAND_DARK = (200, 176, 124), (166, 142, 98)
_BARK, _BARK_LIT, _BARK_DARK = (104, 92, 76), (138, 124, 102), (66, 58, 50)
_SHOOTS = {0: (112, 120, 64), 1: (104, 112, 62), 2: (148, 126, 60), 3: (204, 124, 52)}
_LEAVES = {0: ((150, 186, 96), (118, 156, 80)), 1: ((150, 174, 132), (108, 138, 100)),
           2: ((222, 196, 84), (184, 150, 60)), 3: None}
_OAK = {0: ((112, 150, 70), (80, 116, 56)), 1: ((82, 124, 58), (56, 94, 46)),
        2: ((190, 130, 56), (146, 92, 44)), 3: None}
_GRAVEL = ((150, 140, 120), (120, 110, 96), (172, 152, 112), (134, 98, 72), (198, 192, 178), (98, 98, 94))
_WATER_TOP, _WATER_LOW = (72, 132, 120), (16, 40, 44)
_CROWFOOT = {0: (92, 152, 72), 1: (84, 150, 66), 2: (100, 132, 64), 3: (70, 108, 70)}
_DRIFT = {0: ((246, 236, 240), (236, 196, 214)), 1: ((246, 246, 236), (240, 214, 92)),
          2: ((214, 168, 60), (176, 96, 44)), 3: ((214, 230, 236), (186, 206, 216))}

_SWAN = (
    ".......ww...",
    "......wwkoo.",
    ".......w....",
    ".......w....",
    "......ww....",
    "..wwwwww....",
    "wwwWWWwww...",
    ".wwwwwwww...",
)
_SWAN_PAL = {"w": (242, 242, 236), "W": (212, 214, 210), "k": (30, 30, 30), "o": (226, 120, 48)}

_KINGFISHER = (
    "..bb..",
    "kkbbw.",
    "..oob.",
    "..oobb",
    "..r...",
)
_KINGFISHER_PAL = {"b": (40, 128, 204), "k": (34, 34, 36), "w": (236, 236, 228), "o": (230, 128, 48),
                   "r": (196, 64, 50)}

_SWALLOW = (("k...k", ".kwk.", "..k.."), ("....", "kkwkk", "..k.."))
_SWALLOW_PAL = {"k": (34, 40, 66), "w": (220, 214, 200)}


def _arm_at(arm, y: float) -> Optional[Tuple[float, float]]:
    """The arm's middle and half its width on a row of the picture, if it reaches that row."""
    (x0, y0), (x1, y1), bend, width = arm
    if not y1 <= y <= y0:
        return None
    s = ((y0 - y) / (y0 - y1)) ** 1.25
    x = x0 + (x1 - x0) * s + bend * math.sin(math.pi * s)
    return x, width * (1 - s) ** 1.3 + 1.0


class ForkScene(PondScene):
    """The River Fork (see the module)."""

    bottom: Bottom = FORK_BOTTOM
    current = CURRENT

    # ------------------------------------------------------------------
    # Built once
    # ------------------------------------------------------------------

    def _build_plants(self, rng: random.Random) -> None:
        """Crowfoot streaming in the current, pondweed standing; rushes on the near bank and the far shallows."""
        self.weeds = []
        for x0, x1, n in ((100, 112, 4), (170, 202, 12), (264, 284, 7)):
            for _ in range(n):
                self.weeds.append((rng.uniform(x0, x1), rng.uniform(14, 30), rng.uniform(0, 6.28), True))
        for x0, x1, n in ((128, 150, 5), (226, 252, 6)):
            for _ in range(n):
                self.weeds.append((rng.uniform(x0, x1), rng.uniform(4, 9), rng.uniform(0, 6.28), False))
        self.reeds = [(rng.uniform(64, 80), rng.uniform(4, 10), rng.uniform(0, 6.28), rng.random() < 0.3) for _ in range(9)]
        self.reeds += [(rng.uniform(296, 323), rng.uniform(5, 13), rng.uniform(0, 6.28), rng.random() < 0.3) for _ in range(12)]
        # Flowers on the surface over the crowfoot, in late Spring and Summer
        self.flowers = [rng.uniform(172, 204) for _ in range(6)] + [rng.uniform(262, 284) for _ in range(4)] \
            if self.season in (0, 1) else []

    @property
    def swimmer_x(self) -> float:
        return self.swan_x

    def _start_animals(self) -> None:
        rng = self.rng
        self.swan_x, self.swan_dir = rng.uniform(206, 280), rng.choice((-1, 1))
        self.swan_img = _pixmap(_SWAN, _SWAN_PAL)
        self.kingfisher_img = _pixmap(_KINGFISHER, _KINGFISHER_PAL)
        self.swallow_imgs = [_pixmap(rows, _SWALLOW_PAL) for rows in _SWALLOW]
        self._dive_in = rng.uniform(6, 14)
        self.dive_t: Optional[float] = None      # seconds into a dive
        self.sails = rng.uniform(0, math.tau)
        self.drift = [[rng.uniform(BANK_EDGE, LOW_W), rng.uniform(0, 6.28), rng.random()] for _ in range(7)]
        self._drift_in = 1.0
        self.swallows = [rng.uniform(0, 6.28) for _ in range(2)] if self._swallow_weather() else []
        self.dragonflies = [(70.0, rng.uniform(0, 6.28)), (226.0, rng.uniform(0, 6.28))] \
            if self.season == 1 and self.night < 0.3 and self.c.rain < 0.1 else []

    def _swallow_weather(self) -> bool:
        return self.season in (0, 1) and self.night < 0.3 and self.c.rain < 0.3 and self.c.storm < 0.1

    def _haze(self) -> Colour:
        return _mix((132, 150, 150), self.sky_low, 0.5)

    def _meadow(self, y: float) -> Colour:
        """The flat country's grass on a row: hazier the farther off."""
        haze = self._haze()
        grass = _SNOW if self.snowy else _GRASS[self.season]
        k = _clamp((FAR_SHORE - y) / (FAR_SHORE - HORIZON))
        return _mix(grass, haze, 0.12 + 0.5 * k)

    # -- above the water ------------------------------------------------

    def _build_backdrop(self, rng: random.Random) -> pygame.Surface:
        s = pygame.Surface((LOW_W, WATER_Y + 1), pygame.SRCALPHA)
        haze = self._haze()
        snow = self.snowy
        # Far woods along the horizon, in rounded crowns
        for x in range(LOW_W):
            top = HORIZON - 2.5 - 1.6 * math.sin(x * 0.21) - 1.2 * math.sin(x * 0.53 + 1) - (1.5 if 30 < x % 97 < 52 else 0)
            for y in range(int(top), HORIZON + 1):
                c = _mix(haze, (70, 96, 88), 0.25 if y - top > 1 else 0.12)
                if snow and y - int(top) < 1:
                    c = _mix(_SNOW, haze, 0.4)
                _px(s, x, y, c)
        # The meadows, and the river's arms and the confluence cut out of them
        for y in range(HORIZON, WATER_Y + 1):
            band = int(((y - HORIZON) ** 1.35) / 3)        # strips of meadow and pasture, wider nearer
            for x in range(LOW_W):
                c = self._meadow(y)
                strip = (band + (1 if x > 120 + 30 * math.sin(band * 1.7) else 0)) % 3
                c = _shade(c, (1.0, 0.93, 1.05)[strip]) if not snow else c
                near = (y - HORIZON) / (FAR_SHORE - HORIZON)
                if not snow and self.season in (0, 1) and strip == 2 and _hash(x, y, 11) < 0.03 * near * near:
                    c = ((236, 214, 90), (236, 236, 226), (186, 150, 206))[int(_hash(x, y, 12) * 3)]
                elif snow and _hash(x, y, 13) < 0.05 + 0.07 * near:
                    c = _mix(_GRASS[3], haze, 0.5 * (1 - near))   # grass through the snow
                elif _hash(x, y, 13) < 0.1:
                    c = _shade(c, 0.93)
                _px(s, x, y, c)
        # Hedgerows between the fields, in rows of round bushes
        for y, x0, x1 in ((47, 0, 70), (47, 196, 262), (51, 0, 52), (53, 236, 270), (50, 290, 324)):
            hedge = _mix((70, 98, 64) if self.season != 3 else (96, 84, 70), haze, 0.55 - 0.03 * (y - HORIZON))
            for x in range(x0, x1):
                h = 1 + (_hash(x // 2, y, 23) < 0.5)
                for k in range(h):
                    _px(s, x, y - k, _mix(_SNOW, hedge, 0.3) if snow and k == h - 1 else hedge)
        sky_water = _mix(self.sky_low, (68, 110, 120), 0.55)
        for y in range(HORIZON, WATER_Y + 1):
            if y > FAR_SHORE:
                for x in range(BANK_EDGE - 4, LOW_W):
                    _px(s, x, y, _mix(sky_water, (66, 108, 112), (y - FAR_SHORE) / 6))
                continue
            for arm in (_LEFT_ARM, _RIGHT_ARM):
                got = _arm_at(arm, y)
                if got is None:
                    continue
                mid, half = got
                far = (FAR_SHORE - y) / (FAR_SHORE - HORIZON)
                for x in range(int(mid - half - 1), int(mid + half) + 2):
                    edge = abs(x + 0.5 - mid) > half
                    c = _mix(_SAND, haze, 0.2 + 0.4 * far) if edge else _mix(sky_water, self.sky_low, 0.3 * far)
                    if not edge and abs(x + 0.5 - mid) > half - 1.2:
                        c = _shade(c, 0.86)                  # the bank's shadow on the water
                    elif not edge and _hash(x, y, 14) < 0.12:
                        c = _mix(c, (255, 255, 255), 0.22)
                    _px(s, x, y, c)
        # The island's sandy tip
        tx, ty = _ISLAND_TIP
        for x in range(tx - 18, tx + 22):
            _px(s, x, ty, _SAND_DARK if abs(x - tx) > 8 else _SAND)
        self._build_far_things(s, rng, haze)
        self._build_bank(s, rng)
        return s

    def _crown(self, s: pygame.Surface, rng: random.Random, cx: float, cy: float, rx: float, ry: float,
               colours: Optional[Tuple[Colour, Colour]], haze: Colour, k: float, bare_colour: Colour) -> None:
        """A tree's round crown, lit from the left; bare twigs in Winter."""
        if colours is None:
            for a in range(-60, 61, 20):
                for r in range(int(ry) + 1):
                    _px(s, cx + math.sin(math.radians(a)) * r * rx / ry, cy + ry * 0.6 - r, _mix(bare_colour, haze, k))
            if self.snowy:
                _px(s, cx, cy - ry * 0.4, _mix(_SNOW, haze, k))
            return
        light, dark = (_mix(c, haze, k) for c in colours)
        for y in range(int(cy - ry) - 1, int(cy + ry) + 1):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                if d < 1.0 - 0.25 * _hash(x, y, 15):
                    c = light if (x - cx) * 0.7 + (y - cy) < -0.5 else dark
                    if _hash(x, y, 16) < 0.2:
                        c = _mix(light, dark, 0.5)
                    if self.snowy and y < cy - ry * 0.3:
                        c = _mix(_SNOW, haze, k)
                    _px(s, x, y, c)

    def _pollard(self, s: pygame.Surface, rng: random.Random, x: float, base: float, size: float,
                 haze: Colour, k: float) -> None:
        """A pollarded willow far off: a stout short trunk under a round, silvery head."""
        trunk = _mix(_BARK_DARK, haze, k)
        h = max(2, round(2.2 * size))
        for y in range(round(base) - h, round(base) + 1):
            for dx in range(max(1, math.ceil(size * 1.3))):
                _px(s, x + dx, y, trunk if dx else _mix(_BARK, haze, k))
        leaves = _LEAVES[self.season]
        self._crown(s, rng, x + size / 2, base - h - 2 * size, 2.6 * size, 2.0 * size, leaves, haze, k,
                    _SHOOTS[self.season])

    def _build_far_things(self, s: pygame.Surface, rng: random.Random, haze: Colour) -> None:
        # Willows along the arms and the island, smaller the farther off
        for x, base, size in ((80, 55, 1.8), (118, 49, 1.2), (62, 51, 1.3), (194, 57, 2.0), (256, 56, 1.9),
                              (266, 50, 1.2), (300, 48, 1.0), (140, 46, 0.8), (312, 54, 1.7), (40, 47, 0.9)):
            self._pollard(s, rng, x, base, size, haze, 0.25 + 0.45 * (FAR_SHORE - base) / (FAR_SHORE - HORIZON))
        # The farmstead on the island's far end: a long thatched house, its chimney
        wall, thatch = _mix((196, 182, 150), haze, 0.5), _mix((150, 128, 84), haze, 0.5)
        for x in range(272, 289):
            for y in range(41, 45):
                _px(s, x, y, _shade(wall, 0.85) if x in (272, 288) else wall)
            if x % 3 == 0:
                _px(s, x, 43, _mix((70, 56, 44), haze, 0.5))
        for r in range(4):
            for x in range(271 + r, 290 - r):
                _px(s, x, 40 - r, _mix(_SNOW, haze, 0.4) if self.snowy else _shade(thatch, 1 - 0.05 * r))
        for y in range(35, 38):
            _px(s, 284, y, _mix((110, 80, 60), haze, 0.5))
        self.chimney = (284, 34)
        # The post mill's mound and body (its sails turn, drawn each frame)
        body, dark = _mix((122, 96, 70), haze, 0.5), _mix((84, 66, 50), haze, 0.5)
        for x in range(140, 158):
            top = HORIZON - 2 + ((x - 149) / 9) ** 2 * 2
            for y in range(int(top), HORIZON + 1):
                _px(s, x, y, self._meadow(HORIZON))
        for y in range(36, 42):
            _px(s, 149, y, dark)
        for x in range(146, 152):
            for y in range(29, 36):
                _px(s, x, y, dark if x == 151 else body)
        for x in range(146, 152):
            _px(s, x, 28, _mix(_SNOW, haze, 0.4) if self.snowy else dark)
        self.mill = (148, 31)
        # The footbridge over the left arm
        got = _arm_at(_LEFT_ARM, 50)
        if got:
            mid, half = got
            wood = _mix((112, 86, 60), haze, 0.35)
            for x in range(int(mid - half - 3), int(mid + half) + 4):
                _px(s, x, 49, wood)
                if (x - int(mid)) % 3 == 0:
                    _px(s, x, 48, wood)
                _px(s, x, 47, _shade(wood, 0.85))
            for x in (int(mid - half - 3), int(mid + half) + 3, int(mid)):
                _px(s, x, 50, _shade(wood, 0.75))
                _px(s, x, 51, _shade(wood, 0.75))
        # The island: its lone oak, the sheep grazing, rushes at its tip
        oak_x = _ISLAND_TIP[0] + 6
        for y in range(48, 57):
            _px(s, oak_x, y, _mix(_BARK_DARK, haze, 0.25))
            _px(s, oak_x + 1, y, _mix(_BARK, haze, 0.25))
        self._crown(s, rng, oak_x + 1, 45, 8, 6, _OAK[self.season], haze, 0.22, _BARK)
        self.sheep = [(212, 57), (219, 55), (241, 56)]
        wool = _mix((232, 228, 214), haze, 0.25)
        for x, y in self.sheep:
            for dx in range(3):
                _px(s, x + dx, y, wool)
                _px(s, x + dx, y - 1, wool)
            _px(s, x, y + 1, _mix((50, 46, 42), haze, 0.25))
            _px(s, x + 2, y + 1, _mix((50, 46, 42), haze, 0.25))
        light, dark = _REEDS[self.season]
        for x in range(_ISLAND_TIP[0] - 4, _ISLAND_TIP[0] + 6):
            if _hash(x, 0, 17) < 0.6:
                for k in range(1 + int(3 * _hash(x, 1, 17))):
                    _px(s, x, FAR_SHORE - 1 - k, light if k % 2 else dark)
        # The dead branch out of the water, the kingfisher's perch
        sx, sy = _SNAG
        snag = (72, 62, 54)
        for y in range(sy, WATER_Y + 1):
            _px(s, sx + (y - sy) * 0.15, y, snag)
        for k in range(5):
            _px(s, sx - k, sy + 3 - k * 0.3, snag)

    def _build_bank(self, s: pygame.Surface, rng: random.Random) -> None:
        """The player's bank: grass over sand, the old pollarded willow, the eel trap's stake."""
        grass = _SNOW if self.snowy else _GRASS[self.season]
        self._willow(s, rng)
        for x in range(0, BANK_EDGE + 1):
            top = BANK_TOP if x <= 66 else BANK_TOP + (x - 66) / (BANK_EDGE - 66) * (WATER_Y - BANK_TOP)
            top += 0.5 * math.sin(x * 1.1)
            for y in range(int(top), WATER_Y + 1):
                d = y - int(top)
                beach = x > 64
                c = grass if d < 2 and not beach else _SAND if d < 4 else _SAND_DARK
                if d >= 1 and _hash(x, y, 18) < 0.12:
                    c = _shade(c, 0.88)
                elif d >= 3 and _hash(x, y, 19) < 0.05:
                    c = (150, 144, 132)                  # a pebble
                _px(s, x, y, c)
            if not self.snowy and not x > 64 and _hash(x, 0, 20) < 0.45:
                _px(s, x, int(top) - 1, _shade(grass, 0.82))
                if _hash(x, 1, 20) < 0.3:
                    _px(s, x, int(top) - 2, _shade(grass, 0.9))
        # The stake and the rope down to the eel trap
        for y in range(55, 62):
            _px(s, _STAKE_X, y, _BARK_DARK)
            _px(s, _STAKE_X + 1, y, _BARK)
        for x in range(_STAKE_X + 1, 81):
            _px(s, x, 57 + (x - _STAKE_X) * 1.1, (124, 104, 74))

    def _willow(self, s: pygame.Surface, rng: random.Random) -> None:
        """The old pollarded willow behind the player: its gnarled trunk, its knobbed head, its shoots."""
        for y in range(30, BANK_TOP + 1):
            spread = 5.5 - 1.2 * (y - 30) / 30 + (1.5 if y > BANK_TOP - 3 else 0)
            for x in range(int(13 - spread), int(13 + spread) + 1):
                c = _BARK_LIT if x < 12 - spread * 0.3 else _BARK if x < 13 + spread * 0.5 else _BARK_DARK
                if _hash(x, y // 2, 21) < 0.22:
                    c = _BARK_DARK                       # the fissures, running up the bark
                _px(s, x, y, c)
        for x, y, r in ((7, 30, 3), (13, 27, 4), (19, 30, 3)):      # the head's knobs
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if dx * dx + dy * dy <= r * r:
                        c = _BARK_LIT if dx + dy < -1 else _BARK if dx + dy < 2 else _BARK_DARK
                        _px(s, x + dx, y + dy, _SNOW if self.snowy and dy < -r + 2 else c)
        shoot = _SHOOTS[self.season]
        leaves = _LEAVES[self.season]
        for k in range(30):
            x0 = rng.uniform(5, 21)
            angle = rng.uniform(-48, 48)
            length = rng.uniform(12, 26)
            x, y = x0, 27 + abs(x0 - 13) * 0.4
            for i in range(int(length)):
                a = math.radians(angle * (1 + 0.6 * i / length))
                x += math.sin(a)
                y -= math.cos(a)
                _px(s, x, y, shoot)
                if leaves is not None and i > 2:
                    density = {0: 0.35, 1: 0.8, 2: 0.45}[self.season]
                    for side in (-1, 1):
                        if rng.random() < density:
                            _px(s, x + side, y + rng.choice((0, 1)), leaves[0] if side < 0 else leaves[1])
                    if self.season == 0 and rng.random() < 0.08:
                        _px(s, x, y, (232, 214, 86))      # a catkin

    # -- under the water ---------------------------------------------------

    def _build_under(self, rng: random.Random) -> pygame.Surface:
        s = pygame.Surface((LOW_W, LOW_H), pygame.SRCALPHA)
        top = _WATER_TOP if self.season != 1 else (70, 136, 112)
        for y in range(WATER_Y, LOW_H):
            s.fill(_mix(top, _WATER_LOW, ((y - WATER_Y) / (LOW_H - WATER_Y)) ** 0.8), (0, y, LOW_W, 1))
        for x in range(LOW_W):
            back = max(self.bottom.y(x) - 15 - 5 * math.sin(x * 0.05) - 3 * math.sin(x * 0.17), WATER_Y + 12)
            for y in range(int(back), LOW_H):
                s.set_at((x, y), _mix(s.get_at((x, y))[:3], (36, 70, 64), 0.45))
        # The bank's sand and the river's gravel; silt in the channels' deeps
        for x in range(LOW_W):
            b = self.bottom.y(x)
            deep = _clamp((b - 122) / 12)
            for y in range(int(b), LOW_H):
                d = y - int(b)
                if x <= BANK_EDGE:
                    c = _SAND if d < 2 else (98, 78, 56) if d < 7 else (80, 62, 46)
                else:
                    c = _mix((118, 106, 84), (98, 90, 72), deep) if d < 3 else (84, 76, 62) if d < 9 else (64, 58, 50)
                if _hash(x, y, 22) < 0.08:
                    c = _shade(c, 0.86)
                s.set_at((x, y), c)
        # Pebbles on the gravel, fewer in the deeps
        x = BANK_EDGE + 1.0
        while x < LOW_W:
            b = self.bottom.y(x)
            deep = _clamp((b - 122) / 12)
            if rng.random() > 0.7 * deep:
                w, colour = rng.choice((1, 2, 2, 3)), rng.choice(_GRAVEL)
                for dx in range(w):
                    _px(s, x + dx, self.bottom.y(x + dx), colour)
                    if w > 1:
                        _px(s, x + dx, self.bottom.y(x + dx) + 1, _shade(colour, 0.78))
                _px(s, x, self.bottom.y(x), _mix(colour, (255, 255, 255), 0.3))
            x += rng.uniform(1.5, 4.0)
        # Mussels
        for _ in range(7):
            x = rng.uniform(120, 260)
            y = self.bottom.y(x)
            _px(s, x, y - 1, (52, 50, 44))
            _px(s, x + 1, y - 1, (72, 70, 58))
        self._build_eel_trap(s)
        self._build_log(s)
        return s

    def _build_eel_trap(self, s: pygame.Surface) -> None:
        """A wicker eel trap on the first channel's bottom, its mouth upstream, roped to the stake on the bank."""
        x0, x1 = 126, 142
        base = self.bottom.y(134)
        wicker, dark, hoop = (166, 132, 80), (120, 92, 56), (98, 74, 46)
        for x in range(x0, x1 + 1):
            t = (x - x0) / (x1 - x0)
            half = 3.6 * (1 - t) + 1.2
            cy = base - half - 0.5
            for y in range(int(cy - half), int(cy + half) + 1):
                c = wicker if (x + 2 * y) % 4 < 2 else dark
                if x in (x0, x0 + 6, x0 + 11) or x == x1:
                    c = hoop
                _px(s, x, y, c)
        for y in range(int(base - 8), int(base)):
            _px(s, x0 - 1, y, (70, 56, 40))                  # the open mouth, dark
        pygame.draw.line(s, (124, 104, 74), (x0, base - 7), (81, WATER_Y + 1), 1)

    def _build_log(self, s: pygame.Surface) -> None:
        """A sunken willow log lying on the far slope, dead branches sticking up off it."""
        pts = [(x, self.bottom.y(x) - 2.5) for x in range(282, LOW_W + 1, 2)]
        for (x, y) in pts:
            for k in range(-2, 3):
                c = (92, 76, 58) if k < 0 else (62, 52, 42) if k < 2 else (46, 40, 34)
                _px(s, x, y + k, c)
                _px(s, x + 1, y + k, c)
        for x, length, lean in ((288, 9, -0.4), (299, 6, 0.3), (309, 11, -0.2), (318, 5, 0.5)):
            y = self.bottom.y(x) - 4
            for k in range(length):
                _px(s, x + lean * k, y - k, (70, 60, 48))
            _px(s, x + lean * length - 1, y - length + 2, (70, 60, 48))

    # ------------------------------------------------------------------
    # What moves
    # ------------------------------------------------------------------

    def _update_animals(self, dt: float) -> None:
        rng = self.rng
        # The swan holds against the stream, paddling up and drifting back
        self.swan_x += (self.swan_dir * 3.0 + 1.0) * dt
        if self.swan_x < 204 or self.swan_x > 282:
            self.swan_dir *= -1
            self.swan_x = min(max(self.swan_x, 204), 282)
        if rng.random() < dt * 0.5:
            self.add_ring(self.swan_x - self.swan_dir * 6, 2)
        # The kingfisher dives now and then
        if self.night < 0.5:
            if self.dive_t is None:
                self._dive_in -= dt
                if self._dive_in <= 0:
                    self.dive_t = 0.0
            else:
                before = self.dive_t
                self.dive_t += dt
                if before < 0.45 <= self.dive_t:
                    self.add_splash(_PERCH[0] - 16, 0.15)
                if self.dive_t >= 1.3:
                    self.dive_t = None
                    self._dive_in = rng.uniform(9, 24)
        self.sails += dt * (0.25 + 1.6 * abs(self.c.wind))
        # What drifts on the water goes by with the stream
        for d in self.drift:
            d[0] += CURRENT * dt * (0.85 + 0.3 * d[2])
            d[1] += dt
        self.drift = [d for d in self.drift if d[0] < LOW_W + 2]
        self._drift_in -= dt
        if self._drift_in <= 0:
            self.drift.append([BANK_EDGE + 1.0, rng.uniform(0, 6.28), rng.random()])
            self._drift_in = rng.uniform(1.2, 3.5)

    def wave(self, x: float) -> float:
        """The surface at x, its ripples running downstream."""
        return math.sin(x * 0.35 - self.t * 2.6) * 0.5 + math.sin(x * 0.13 - self.t * 1.4) * 0.5

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def _kingfisher_at(self) -> Tuple[float, float, int]:
        """Where the kingfisher is (its middle) and which way it faces, on its perch or diving."""
        px, py = _PERCH
        if self.dive_t is None:
            return px, py - 2 + (0.5 if math.sin(self.t * 1.3) > 0.9 else 0), -1
        t = self.dive_t
        tx, ty = px - 16, WATER_Y - 1
        if t < 0.45:
            k = t / 0.45
            return px + (tx - px) * k, py + (ty - py) * k * k, -1
        if t < 0.6:
            return tx, ty + 3, -1                          # under for a moment
        k = (t - 0.6) / 0.7
        return tx + (px - tx) * k, ty + (py - 2 - ty) * (1 - (1 - k) ** 2), 1

    def _draw_animals(self, world: pygame.Surface) -> None:
        haze = self._haze()
        # The mill's sails
        mx, my = self.mill
        sail = _mix((214, 202, 172), haze, 0.5)
        spar = _mix((90, 72, 56), haze, 0.5)
        for k in range(4):
            a = self.sails + k * math.pi / 2
            for r in range(1, 9):
                x, y = mx + math.cos(a) * r, my + math.sin(a) * r
                _px(world, x, y, spar)
                if r > 2:
                    _px(world, x - math.sin(a), y + math.cos(a), sail)
        # Smoke from the farm's chimney, carried by the wind
        cx, cy = self.chimney
        smoke = _mix((200, 200, 196), self.sky_low, 0.3)
        for k in range(9):
            age = (self.t * 0.25 + k / 9) % 1.0
            x = cx + self.c.wind * age * 14 + math.sin(self.t * 0.7 + k) * age * 1.5
            y = cy - age * 12
            _px(world, x, y, (*smoke, round(200 * (1 - age))))       # the sky is under this layer
        # The sheep grazing: a head down now and then
        for i, (x, y) in enumerate(self.sheep):
            down = math.sin(self.t * 0.6 + i * 2.1) > 0
            _px(world, x - 1, y + (0 if down else -1), _mix((48, 44, 40), haze, 0.25))
        # The swan, low against the stream
        img = self.swan_img if self.swan_dir > 0 else pygame.transform.flip(self.swan_img, True, False)
        world.blit(img, (round(self.swan_x) - 6, WATER_Y - img.get_height() + 2 + round(self.wave(self.swan_x) * 0.6)))
        # The kingfisher
        if self.night < 0.5:
            x, y, face = self._kingfisher_at()
            img = self.kingfisher_img if face < 0 else pygame.transform.flip(self.kingfisher_img, True, False)
            if self.dive_t is None or not 0.45 <= self.dive_t < 0.6:
                world.blit(img, (round(x) - 3, round(y) - 2))
        # Swallows skimming the water, dragonflies over the rushes
        for i, ph in enumerate(self.swallows):
            u = self.t * 0.55 + ph
            x = 196 + 104 * math.sin(u)
            y = 50 + 6 * math.sin(u * 2.3 + i) + 6 * max(0.0, math.sin(u * 1.1)) ** 4
            img = self.swallow_imgs[int(self.t * 8 + i) % 2]
            if math.cos(u) < 0:
                img = pygame.transform.flip(img, True, False)
            world.blit(img, (round(x) - 2, round(y)))
        for x0, ph in self.dragonflies:
            jump = math.floor(self.t * 0.5 + ph)
            x = x0 + 8 * math.sin(jump * 2.4) + 0.6 * math.sin(self.t * 9)
            y = 56 + 3 * math.sin(jump * 1.7)
            _px(world, x, y, (60, 120, 200))
            _px(world, x + 1, y, (60, 120, 200))
            if int(self.t * 30) % 2:
                _px(world, x, y - 1, (210, 226, 236))

    def _draw_weeds(self, s: pygame.Surface) -> None:
        """Crowfoot streaming downstream, its fronds waving along; pondweed standing."""
        col = _CROWFOOT[self.season]
        light = _shade(col, 1.25)
        for x, h, ph, streaming in self.weeds:
            base = self.bottom.y(x)
            px = x
            for k in range(int(h)):
                f = k / h
                if streaming:
                    px += 0.35 + 0.5 * f + 0.3 * math.sin(self.t * 2.2 + ph - k * 0.35)
                    y = base - k * (1 - 0.5 * f)
                else:
                    px = x + math.sin(self.t * 1.2 + ph + k * 0.3) * f * 1.2 + f * 1.5
                    y = base - k
                if y <= WATER_Y + 2:
                    break
                _px(s, px, y, col if k % 4 else light)

    def _draw_surface(self, world: pygame.Surface) -> None:
        for x in range(BANK_EDGE - 1, LOW_W):
            world.set_at((x, WATER_Y + round(self.wave(x) * 0.8)), (204, 228, 216))
            world.set_at((x, WATER_Y + 1), (118, 168, 156))
        # Streaks of the current, running downstream
        for k in range(5):
            x = (self.t * CURRENT * 1.4 + k * 61.3) % (LOW_W - BANK_EDGE) + BANK_EDGE
            for j in range(3):
                _px(world, x - j, WATER_Y + 1, (168, 206, 194))
        # What drifts on it, and the crowfoot's flowers
        a, b = _DRIFT[self.season]
        if self.season == 3 and not self.snowy:
            a, b = (176, 120, 60), (130, 96, 56)        # a mild winter: a few last leaves
        for x, ph, kind in self.drift:
            y = WATER_Y - 1 + round(self.wave(x) * 0.8)
            _px(world, x, y, a if kind < 0.6 else b)
            if kind > 0.35:
                _px(world, x + (1 if math.sin(ph * 1.3) > 0 else -1), y, b if kind < 0.6 else a)
        for i, x in enumerate(self.flowers):
            y = WATER_Y - 1 + round(self.wave(x) * 0.8)
            _px(world, x, y, (246, 246, 236))
            _px(world, x + 1, y, (240, 214, 92))
