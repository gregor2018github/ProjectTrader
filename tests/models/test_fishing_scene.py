"""The fishing scenes' drawing: the shafts of light stay in the water, the back-swing stays in the frame,
and the coast's boat (fishing_coast.py) sits in the water with the player in it."""

import os
import random
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.models.minigames import fishing
from src.models.minigames.fishing import DEG_PER_PX, READY_THETA, THETA_RANGE, FishingMinigame
import datetime

from src.models.minigames import fishing_coast
from src.models.minigames.fishing_pond import BANK_EDGE, LOW_W, WATER_Y, COAST_BOTTOM
from src.models.minigames.fishing_scene import (
    BANK_TOP, PondScene, PondView, _PLAYER_LEFT, _PLAYER_TOP, _SHAFT_H, _SHAFT_TOP, make_scene, rod_points,
    scene_kinds,
)
from src.models.minigames.outdoors import Conditions


@pytest.fixture(params=scene_kinds())
def scene(request):
    pygame.init()
    pygame.display.set_mode((1, 1))
    return make_scene(request.param, rng=random.Random(1))


@pytest.fixture
def layer(scene):
    """Shafts every few pixels, at full daylight, so that one crosses every spot it can."""
    scene.shafts = [float(x) for x in range(-40, LOW_W + 40, 2)]
    return scene._shaft_layer(1.0), scene


def test_no_light_on_the_bank_or_in_the_bottom(layer):
    layer, scene = layer
    for x in range(LOW_W):
        for row in range(max(0, int(scene._floor_at(x)) - _SHAFT_TOP), _SHAFT_H):
            assert layer.get_at((x, row)).a == 0, (x, row)


def test_the_open_water_still_gets_its_light(layer):
    layer, _ = layer
    assert layer.get_at((150, 0)).a > 0
    assert layer.get_at((150, 40)).a > 0


@pytest.mark.parametrize("bend", (-20.0, 0.0, 20.0))
def test_the_rod_stays_in_the_picture_all_the_way_back(bend):
    for theta in range(int(THETA_RANGE[0]), int(THETA_RANGE[1]) + 1, 4):
        for x, y in rod_points(theta, bend):
            assert 0 <= x < LOW_W and y >= 0, (theta, x, y)


@pytest.fixture
def minigame():
    pygame.init()
    screen = pygame.display.set_mode((1920, 1080))
    return FishingMinigame(screen, SimpleNamespace(), random.Random(1), demo=True)


def frame_left(minigame):
    return minigame.canvas_rect.left + fishing._SCENE_RECT.left


def test_pressed_with_room_the_rod_turns_at_its_usual_rate(minigame):
    minigame.press_x = frame_left(minigame) + 800
    assert minigame._rod_target(minigame.press_x - 100) == pytest.approx(READY_THETA - 100 * DEG_PER_PX)
    assert minigame._rod_target(minigame.press_x + 50) == pytest.approx(READY_THETA + 50 * DEG_PER_PX)


def test_pressed_near_the_edge_the_whole_back_swing_fits_in_the_frame(minigame):
    minigame.press_x = frame_left(minigame) + 200
    assert minigame._rod_target(frame_left(minigame)) == pytest.approx(THETA_RANGE[0])
    assert minigame._rod_target(minigame.press_x) == pytest.approx(READY_THETA)


def test_the_forward_stroke_is_not_geared_up(minigame):
    minigame.press_x = frame_left(minigame) + 200
    assert minigame._rod_target(minigame.press_x + 50) == pytest.approx(READY_THETA + 50 * DEG_PER_PX)


# ----------------------------------------------------------------------
# The coast
# ----------------------------------------------------------------------

def test_an_unknown_place_is_the_river():
    pygame.init()
    assert type(make_scene("nowhere", rng=random.Random(1))) is PondScene


def test_the_boats_bow_ends_where_the_casts_and_the_fish_begin():
    """At the waterline the stem is no farther out than BANK_EDGE, where the float comes home."""
    cols = fishing_coast.hull_columns()
    at_water = [x for x, (top, bottom) in cols.items() if top <= WATER_Y <= bottom]
    assert max(at_water) <= BANK_EDGE


def test_the_boat_floats_clear_of_the_sand():
    cols = fishing_coast.hull_columns()
    assert all(bottom < COAST_BOTTOM.y(x) - 6 for x, (_, bottom) in cols.items())


def test_the_player_stands_in_the_boat_his_head_over_its_side():
    """His feet are behind the near side, his head and shoulders well above it."""
    for x in range(_PLAYER_LEFT, _PLAYER_LEFT + 20):
        assert _PLAYER_TOP + 20 < fishing_coast.sheer_y(x) < BANK_TOP


@pytest.mark.parametrize("hour, season, weather", (
    (10.0, 1, {}), (21.5, 0, {}), (5.5, 2, dict(fog=0.8, clouds=0.3)), (9.0, 3, dict(snow=0.7, snow_cover=0.6)),
    (15.0, 2, dict(rain=1.0, storm=0.9, clouds=1.0, wind=0.7)), (13.0, 1, dict(wind=-0.8)),
))
def test_the_coast_draws_at_every_hour_season_and_weather(hour, season, weather):
    pygame.init()
    pygame.display.set_mode((1, 1))
    when = datetime.datetime(1500, 1, 1) + datetime.timedelta(days=season * 7 + 3, hours=hour)
    scene = make_scene("coast", when, Conditions(**weather), random.Random(2))
    for _ in range(90):
        scene.update(1 / 15)
        frame = scene.draw(PondView())
    assert frame.get_size() == (scene.backdrop.get_width() * 4, 160 * 4)
    assert 196 <= scene.swimmer_x <= 268          # the eider keeps to its water, where it rocks the float
