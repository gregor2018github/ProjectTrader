"""The light inside a building by the hour and the weather (models/interior/interior_light.py)."""
import datetime

import pytest

from src.models.daylight import ambient_light
from src.models.interior import interior_light as light

NOON = datetime.datetime(1450, 3, 1, 12, 0)        # full day by the sun hour, whatever the season
MIDNIGHT = datetime.datetime(1450, 3, 1, 0, 0)
DUSK = datetime.datetime(1450, 3, 1, 19, 30)


def test_a_room_is_darker_than_outside_but_never_black():
    outside = ambient_light(NOON)
    assert light.indoor_light(NOON) == tuple(max(n, round(v * light.INDOOR_SHARE))
                                             for v, n in zip(outside, light.NIGHT_LIGHT))
    assert sum(light.indoor_light(NOON)) < sum(outside)
    assert light.indoor_light(MIDNIGHT) == light.NIGHT_LIGHT


def test_the_day_is_full_at_noon_and_gone_at_midnight():
    assert light.daylight_share(NOON) == 1.0
    assert light.daylight_share(MIDNIGHT) == 0.0
    assert 0.0 < light.daylight_share(DUSK) < 1.0


def test_daylight_comes_in_through_the_window_and_the_door_by_day_only():
    assert light.window_light(NOON) == light.WINDOW_LIGHT
    assert light.door_light(NOON) == light.DOOR_LIGHT
    assert light.door_light(MIDNIGHT) == (0, 0, 0)
    assert light.window_light(MIDNIGHT) == light.MOON_LIGHT, "the moon, faintly"


def test_clouds_dull_it_and_a_straw_hole_lets_little_through():
    clear, grey = light.window_light(NOON), light.window_light(NOON, clouds=1.0, storm=1.0)
    assert sum(grey) < sum(clear) * 0.7
    straw = light.window_light(NOON, shows_sky=False)
    assert straw == tuple(round(c * light.STRAW_SHARE) for c in clear)


def test_candles_burn_from_dusk_to_dawn():
    assert not light.candles_lit(NOON)
    assert light.candles_lit(MIDNIGHT)
    assert light.candles_lit(datetime.datetime(1450, 3, 1, 21, 0))
    assert not light.candles_lit(datetime.datetime(1450, 3, 1, 8, 0))


def test_the_fire_carries_further_by_night():
    day_radius, day_colour = light.hearth_light(NOON)
    night_radius, night_colour = light.hearth_light(MIDNIGHT)
    assert (day_radius, night_radius) == (light.HEARTH_DAY[0], light.HEARTH_NIGHT[0])
    assert sum(night_colour) > sum(day_colour)


def test_the_fire_flickers_within_its_bounds_and_never_stands_still():
    values = [light.flicker(t / 10) for t in range(200)]
    assert all(1 - light.FLICKER <= v <= 1 + light.FLICKER for v in values)
    assert max(values) - min(values) > light.FLICKER
    assert light.flicker(3.0) == pytest.approx(light.flicker(3.0)), "the same moment, the same flicker"
