"""Stained glass and the sun's light through it (docs/interior_church.md, sections 4 and 9; no pygame).

A window in a room's side wall (`Windows` with `Wall` `left` or `right`, models/interior/interior_map.py)
throws the sun's light across the floor as a patch of its glass's colours. With the altar on the back
wall the top of the view is the church's east, so its south wall is on the right: the sun shines in
through the right-hand windows and their patches lie to the left of them. In the morning the sun stands
in the south-east and its light falls down-left across the floor, long since the sun is low; at noon it
falls straight across, short; in the evening up-left, long again (`slant`). A window in the left
(north) wall never has the sun in it, only a faint grey light.

A patch is made for a few moments of the day only (`STEPS` from `SUN_FROM` to `SUN_TO` by the sun hour),
and the view cross-fades the two nearest (`steps_at`), so it slides slowly without being made anew
every frame. How strongly it shows goes by the day's light and the sun getting through the clouds
(`patch_strength`). The glass itself is drawn after the light, as bright as the day (`glass_light`):
glowing at noon, dull under a storm, dark blue at night.

Besides its patch, every side window lets a soft daylight onto the wall and floor beside it, the north
ones dimmer (`side_glow`); at night a faint blue from the moon.

Dust drifts in the light's way from the window to its patch and glints (`motes`). The sanctuary lamp
burns all the time, a small red light that hardly flickers (`LAMP`, `lamp_strength`).
"""

import datetime
import math
import random
import zlib
from dataclasses import dataclass
from typing import List, Tuple

from ..daylight import overcast, sun_hour
from .interior_light import daylight_share, flicker, window_light

Colour = Tuple[int, int, int]

#: The sun hours the patches are made for, and how many moments between them
SUN_FROM, SUN_TO = 6.0, 19.0
STEPS = 8
NOON = 12.5
#: The light's slope across the floor at its most (px down the picture per px across), morning and evening
MAX_SLOPE = 0.8
#: How far from the wall a patch's middle lies, and how long it is along the light, at noon and at its lowest sun
REACH = (64, 132)
LENGTH = (52, 124)
#: How much wider than the window's glass a patch is, across the light
SPREAD = 24
#: How much of the patch the clouds take away at full cover (the sun goes behind them)
CLOUD_DIM = 0.9
#: The glass by night: a dark blue, the moon's
GLASS_NIGHT: Colour = (30, 34, 58)
#: The sanctuary lamp's light: how far it carries (px of the room) and its colour
LAMP: Tuple[int, Colour] = (100, (84, 16, 12))
LAMP_FLICKER = 0.25
#: How many motes drift in each window's shaft of light
MOTES = 26
#: The daylight a side window lets onto the walls and floor beside it, whatever the sun: how far it carries
#: (px of the room) and its share of a back wall's window's light; the north ones are dimmer
SIDE_GLOW = {"right": (96, 0.5), "left": (72, 0.32)}


#: Glass by name, for a window's Tiled `Glass` property (a list of these, comma-separated)
GLASS_COLOURS = {
    "red": (204, 42, 36), "blue": (42, 78, 182), "green": (52, 150, 76), "gold": (240, 194, 62),
    "white": (230, 230, 208), "purple": (122, 56, 132), "pale": (176, 196, 170), "pale_green": (150, 176, 150),
}


@dataclass
class SideWindow:
    """A window in a side wall, seen from above as an embrasure in the wall's top (its pictures are painted
    into the room's wall tops and glass, build_tools/Interior_Painter/build_room.py): the wall it is in
    (`left` or `right`), its middle down the room (px), the width of its glass and the glass's colours."""
    id: int
    side: str
    y: float
    width: float
    colours: Tuple[Colour, ...]

    @property
    def seed(self) -> str:
        return f"window-{self.id}"


def glass_colours(names: str) -> Tuple[Colour, ...]:
    """The colours a `Glass` property names ("red, gold, blue"); unknown names are left out, none: pale."""
    colours = tuple(GLASS_COLOURS[n.strip().lower()] for n in names.split(",")
                    if n.strip().lower() in GLASS_COLOURS)
    return colours or (GLASS_COLOURS["pale"],)


def _t(hour: float) -> float:
    """-1 at sunrise's side of the day to 1 at sunset's, 0 at noon, by the sun hour."""
    return max(-1.0, min(1.0, (hour - NOON) / ((SUN_TO - SUN_FROM) / 2)))


def slant(hour: float) -> Tuple[float, float, float]:
    """The sun's light across the floor at that sun hour: (slope, reach, length). The slope is positive in
    the morning (the light falls down the picture), negative in the evening."""
    t = _t(hour)
    low = abs(t)
    return (-MAX_SLOPE * t, REACH[0] + (REACH[1] - REACH[0]) * low, LENGTH[0] + (LENGTH[1] - LENGTH[0]) * low)


def step_hour(k: int) -> float:
    """The sun hour the k-th patch is made for."""
    return SUN_FROM + (SUN_TO - SUN_FROM) * k / (STEPS - 1)


def steps_at(hour: float) -> List[Tuple[int, float]]:
    """The patches to show at that sun hour and their weights (adding up to 1): the two made nearest it,
    or none before SUN_FROM and after SUN_TO."""
    if hour < SUN_FROM or hour > SUN_TO:
        return []
    pos = (hour - SUN_FROM) / (SUN_TO - SUN_FROM) * (STEPS - 1)
    k = min(STEPS - 2, int(pos))
    w = pos - k
    return [(k, 1.0 - w), (k + 1, w)] if w > 0 else [(k, 1.0)]


def patch_place(wall_x: float, window_y: float, hour: float, side: str = "right"
                ) -> Tuple[Tuple[float, float], float, float]:
    """Where the patch of a window in the `side` wall (its inner face at `wall_x`, its middle at
    `window_y`) lies at that sun hour: (its middle, its angle in degrees as pygame turns, its length).
    Only the right (south) wall's windows have the sun in them; the left's are mirrored only for drawing
    a moonlight, never a sun patch (`has_sun`)."""
    slope, reach, length = slant(hour)
    way = -1 if side == "right" else 1
    centre = (wall_x + way * reach, window_y + slope * reach)
    angle = -math.degrees(math.atan(slope * -way)) if side == "right" else math.degrees(math.atan(slope))
    return centre, angle, length


def has_sun(side: str) -> bool:
    return side == "right"


def patch_strength(moment: datetime.datetime, clouds: float = 0.0, storm: float = 0.0) -> float:
    """How strongly the sun's patches show, 0 to 1: the day's light, less what clouds and storm hide."""
    if not steps_at(sun_hour(moment)):
        return 0.0
    sun = (1.0 - CLOUD_DIM * clouds) * (1.0 - storm)
    return max(0.0, min(1.0, daylight_share(moment) * sun))


def glass_light(moment: datetime.datetime, clouds: float = 0.0, storm: float = 0.0) -> Colour:
    """What the glass is multiplied by, drawn after the room's light: white at full day, as dull as the
    sky under clouds, a dark blue at night."""
    share = daylight_share(moment)
    day = overcast((255, 255, 255), clouds, storm)
    return tuple(round(n + (d - n) * share) for d, n in zip(day, GLASS_NIGHT))


def lamp_strength(seconds: float) -> float:
    """The sanctuary lamp's light about 1: a quarter of a fire's flicker, it burns in a still glass."""
    return 1.0 + (flicker(seconds, seed=7.3) - 1.0) * LAMP_FLICKER


def motes(seed: str, seconds: float, count: int = MOTES) -> List[Tuple[float, float, float]]:
    """The dust in a shaft of light at that moment: (along 0 at the window to 1 at the patch, across -0.5
    to 0.5, brightness 0 to 1) each. Each mote drifts slowly along and sways across, and twinkles as it
    turns; the same seed gives the same dust."""
    rng = random.Random(zlib.crc32(seed.encode()))
    out = []
    for _ in range(count):
        u0, v0 = rng.random(), rng.uniform(-0.45, 0.45)
        speed, sway, phase = rng.uniform(0.004, 0.012), rng.uniform(0.02, 0.06), rng.uniform(0, math.tau)
        u = (u0 + speed * seconds) % 1.0
        v = max(-0.5, min(0.5, v0 + sway * math.sin(seconds * 0.4 + phase)))
        glint = 0.5 + 0.5 * math.sin(seconds * rng.uniform(0.8, 2.0) + phase)
        fade = min(1.0, u * 6, (1 - u) * 6)          # coming out of the window, sinking into the patch
        out.append((u, v, max(0.0, glint * fade)))
    return out


def side_glow(side: str, moment: datetime.datetime, clouds: float = 0.0, storm: float = 0.0) -> Tuple[int, Colour]:
    """The soft daylight a window in the `side` wall lets in round it: its reach and colour (the moon's by night)."""
    reach, share = SIDE_GLOW.get(side, SIDE_GLOW["left"])
    return reach, tuple(round(c * share) for c in window_light(moment, clouds, storm))
