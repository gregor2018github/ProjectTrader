"""The sun's light through stained glass (models/interior/stained_glass.py)."""
import datetime

import pytest

from src.models.interior import stained_glass as sg

NOON = datetime.datetime(1450, 3, 1, 12, 30)       # full day by the sun hour, as in test_interior_light.py
MIDNIGHT = datetime.datetime(1450, 3, 1, 0, 0)


def test_the_light_falls_down_in_the_morning_across_at_noon_and_up_in_the_evening():
    morning, noon, evening = sg.slant(8.0), sg.slant(sg.NOON), sg.slant(17.0)
    assert morning[0] > 0.4 and evening[0] < -0.4
    assert noon[0] == 0.0
    assert noon[1] == sg.REACH[0] and noon[2] == sg.LENGTH[0], "short at noon, the sun high"
    assert morning[1] > noon[1] and morning[2] > noon[2], "long when the sun is low"
    assert sg.slant(sg.SUN_FROM)[0] == pytest.approx(sg.MAX_SLOPE)
    assert sg.slant(sg.SUN_TO)[0] == pytest.approx(-sg.MAX_SLOPE)


def test_a_south_windows_patch_lies_to_its_left_and_slides_with_the_hour():
    (mx, my), _, _ = sg.patch_place(400, 200, 8.0)
    (nx, ny), _, _ = sg.patch_place(400, 200, sg.NOON)
    (ex, ey), _, _ = sg.patch_place(400, 200, 17.0)
    assert mx < 400 and nx < 400 and ex < 400
    assert my > 200 > ey, "down the picture in the morning, up in the evening"
    assert ny == 200
    assert nx > mx, "nearer the wall at noon"
    assert sg.has_sun("right") and not sg.has_sun("left")


def test_the_two_nearest_patches_are_cross_faded_and_none_by_night():
    assert sg.steps_at(sg.SUN_FROM) == [(0, 1.0)]
    assert sg.steps_at(sg.SUN_TO) == [(sg.STEPS - 2, 0.0), (sg.STEPS - 1, 1.0)]
    between = (sg.step_hour(2) + sg.step_hour(3)) / 2
    (k0, w0), (k1, w1) = sg.steps_at(between)
    assert (k0, k1) == (2, 3) and w0 == pytest.approx(0.5) and w0 + w1 == pytest.approx(1.0)
    assert sg.steps_at(3.0) == [] and sg.steps_at(22.0) == []


def test_clouds_and_storm_take_the_patches_away_and_the_night_has_none():
    clear = sg.patch_strength(NOON)
    assert clear == pytest.approx(1.0)
    assert sg.patch_strength(NOON, clouds=1.0) == pytest.approx(1.0 - sg.CLOUD_DIM)
    assert sg.patch_strength(NOON, storm=1.0) == 0.0
    assert sg.patch_strength(MIDNIGHT) == 0.0


def test_the_glass_glows_by_day_dulls_under_cloud_and_is_dark_blue_at_night():
    assert sg.glass_light(NOON) == (255, 255, 255)
    assert sum(sg.glass_light(NOON, clouds=1.0, storm=1.0)) < 3 * 255 * 0.85
    night = sg.glass_light(MIDNIGHT)
    assert night == sg.GLASS_NIGHT and night[2] > night[0]


def test_the_lamp_burns_all_the_time_and_hardly_flickers():
    strengths = [sg.lamp_strength(s / 10) for s in range(400)]
    assert min(strengths) > 0.95 and max(strengths) < 1.05
    assert len(set(round(v, 4) for v in strengths)) > 10, "it does flicker a little"


def test_the_dust_drifts_the_same_for_the_same_seed_and_stays_in_its_shaft():
    a, b = sg.motes("window-3", 12.0), sg.motes("window-3", 12.0)
    assert a == b and len(a) == sg.MOTES
    assert sg.motes("window-3", 30.0) != a, "it drifts"
    assert sg.motes("window-4", 12.0) != a
    for u, v, glint in a + sg.motes("window-3", 1000.0):
        assert 0.0 <= u < 1.0 and -0.5 <= v <= 0.5 and 0.0 <= glint <= 1.0
