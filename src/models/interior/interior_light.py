"""The light inside a building, by the hour and the weather (docs/interiors.md, 3.4; no pygame).

A room is darker than outside (`indoor_light`): the daylight dimmed by INDOOR_SHARE (or the room's own
`Indoor_share`), never darker than NIGHT_LIGHT. Daylight falls in through the windows the sky shows through and the open door as soft cones
on the floor, as strong as the day is light (`daylight_share`, 0 at night to 1 at full day) under the
clouds (`daylight.overcast`): `window_light` and `door_light` are the colour each adds. A hole stuffed with
straw lets in a little (STRAW_SHARE). At night the windows let in a faint blue (MOON_LIGHT).

The fire burns all the time and flickers (`flicker`: a sum of slow and quick waves, never two moments
alike); a candle is lit only between dusk and dawn by the sun hour (`candles_lit`). A fire out of sight,
as the inn's kitchen's seen through its hatch, gives a warm glow while the house is awake, by the clock
(`kitchen_lit`, KITCHEN_HOURS), flickering slower than the hearth.
"""

import datetime
import math
from typing import Tuple

from ..daylight import AMBIENT_KEYFRAMES, ambient_light, overcast, sun_hour

Colour = Tuple[int, int, int]

INDOOR_SHARE = 0.62
NIGHT_LIGHT: Colour = (34, 34, 52)
#: What a window the sky shows through adds at full day, and the open door (it is bigger and lower)
WINDOW_LIGHT: Colour = (96, 98, 100)
DOOR_LIGHT: Colour = (110, 104, 90)
STRAW_SHARE = 0.4
MOON_LIGHT: Colour = (16, 22, 42)
#: The light keyframes' full day: the sum of its channels
FULL_DAY = 3 * 255
#: Candles burn from this sun hour in the evening to that in the morning (dusk and dawn, daylight.py)
CANDLES_FROM, CANDLES_TO = 19.0, 6.5
#: The fire's light: how far it reaches (px of the room) and its colour, by day and by night
HEARTH_DAY: Tuple[int, Colour] = (130, (132, 78, 34))
HEARTH_NIGHT: Tuple[int, Colour] = (175, (232, 144, 72))
CANDLE: Tuple[int, Colour] = (60, (150, 104, 54))
#: The kitchen's fire through the hatch: how far its light reaches and its colour, and the hours it burns
KITCHEN: Tuple[int, Colour] = (80, (128, 78, 34))
KITCHEN_HOURS = (5, 24)
#: How much the fire's light swells and sinks either way (a share of its strength)
FLICKER = 0.12


def indoor_light(moment: datetime.datetime, share: float = INDOOR_SHARE) -> Colour:
    """The light in a room by the hour: the daylight dimmed (by `share`, a room's own if it has one: the
    church's stone and small windows keep it darker), a dark blue at night."""
    outside = ambient_light(moment)
    dark = min(1.0, share / INDOOR_SHARE)          # a darker room is darker by night too
    return tuple(max(round(night * dark), round(v * share)) for v, night in zip(outside, NIGHT_LIGHT))


def daylight_share(moment: datetime.datetime) -> float:
    """How light the day is, 0 deep in the night to 1 at full day: the daylight's keyframes at the sun hour,
    without the season's tint (an Autumn noon is as much day as a Spring one, only warmer)."""
    hour = sun_hour(moment)
    night = sum(AMBIENT_KEYFRAMES[0][1])
    for (h0, c0), (h1, c1) in zip(AMBIENT_KEYFRAMES, AMBIENT_KEYFRAMES[1:]):
        if h0 <= hour <= h1:
            t = (hour - h0) / (h1 - h0) if h1 > h0 else 0.0
            light = sum(a + (b - a) * t for a, b in zip(c0, c1))
            return max(0.0, min(1.0, (light - night) / (FULL_DAY - night)))
    return 0.0


def _scaled(colour: Colour, k: float) -> Colour:
    return tuple(max(0, min(255, round(c * k))) for c in colour)


def window_light(moment: datetime.datetime, clouds: float = 0.0, storm: float = 0.0,
                 shows_sky: bool = True) -> Colour:
    """What a window adds to the light on the floor below it: daylight, as dull as the sky, or the moon."""
    share = daylight_share(moment)
    sky = overcast((255, 255, 255), clouds, storm)
    day = tuple(round(w * share * s / 255) for w, s in zip(WINDOW_LIGHT, sky))
    moon = _scaled(MOON_LIGHT, 1 - share)
    light = tuple(d + m for d, m in zip(day, moon))
    return light if shows_sky else _scaled(light, STRAW_SHARE)


def door_light(moment: datetime.datetime, clouds: float = 0.0, storm: float = 0.0) -> Colour:
    """What the open door adds, by day only."""
    share = daylight_share(moment)
    sky = overcast((255, 255, 255), clouds, storm)
    return tuple(round(d * share * s / 255) for d, s in zip(DOOR_LIGHT, sky))


def candles_lit(moment: datetime.datetime) -> bool:
    hour = sun_hour(moment)
    return hour >= CANDLES_FROM or hour < CANDLES_TO


def hearth_light(moment: datetime.datetime) -> Tuple[int, Colour]:
    """The fire's reach and colour: by day it hardly shows against the daylight, by night it carries."""
    share = daylight_share(moment)
    (day_r, day_c), (night_r, night_c) = HEARTH_DAY, HEARTH_NIGHT
    radius = round(night_r + (day_r - night_r) * share)
    return radius, tuple(round(n + (d - n) * share) for d, n in zip(day_c, night_c))


def flicker(seconds: float, seed: float = 0.0) -> float:
    """The fire's strength at that moment, about 1: slow swells and quick flutters that never repeat."""
    t = seconds + seed
    wave = (0.5 * math.sin(t * 1.7) + 0.3 * math.sin(t * 4.3 + 1.1) + 0.2 * math.sin(t * 9.7 + 2.3))
    return 1.0 + FLICKER * wave


def kitchen_lit(moment: datetime.datetime) -> bool:
    """Whether the kitchen's fire is up: from KITCHEN_HOURS' first hour by the clock to midnight."""
    first, last = KITCHEN_HOURS
    return first <= moment.hour < last
