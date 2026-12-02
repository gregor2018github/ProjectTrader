"""Water poured out of the bucket onto the ground: a big puddle there, kept off water and clear of buildings,
shrinking to fit or soaking away, filled up by more water, drying by itself and not in rain, found where it
lies and drawn whatever the weather (models/puddles.py, Puddles.pour)."""
import datetime
import os
import random
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.config.constants import TILE_SIZE
from src.models import puddles as puddles_module
from src.models.puddles import Puddles

NOW = datetime.datetime(1500, 3, 1, 10, 0)


@pytest.fixture(autouse=True)
def _numbers(monkeypatch):
    """The numbers these tests count with."""
    pygame.display.init()
    pygame.display.set_mode((1, 1))
    monkeypatch.setattr(puddles_module, "POURED_FULL_LITRES", 10.0)
    monkeypatch.setattr(puddles_module, "POURED_WIDTH_TILES", (2.5, 2.5))
    monkeypatch.setattr(puddles_module, "POURED_DRY_HOURS", 3.0)
    monkeypatch.setattr(puddles_module, "POURED_FULL_SHARE", 0.4)
    monkeypatch.setattr(puddles_module, "POURED_CLOUD_SLOWDOWN", 0.5)


class _House:
    """A building as the puddles see it: where it stands, its picture and its collision box."""

    def __init__(self, x, y, w, h):
        self.image = pygame.Surface((w, h), pygame.SRCALPHA)
        self.image.fill((120, 90, 60, 255))
        self.x, self.y = x, y + h
        self.collision_rect = pygame.Rect(x, y, w, h)


def _house(x, y, w, h):
    return _House(x, y, w, h)


def _puddles(houses=(), water=()):
    tmx = SimpleNamespace(width=40, height=40, houses=list(houses), trees=[], water_tiles=set(water),
                          fields=[], bridges=[])
    return Puddles(tmx, random.Random(3))


def _middle(tx, ty):
    return (tx + 0.5) * TILE_SIZE, (ty + 0.5) * TILE_SIZE


def test_a_bucket_poured_out_leaves_a_big_puddle_whatever_the_weather():
    puddles = _puddles()
    x, y = _middle(20, 20)
    puddle = puddles.pour(x, y, 10)
    assert puddle is not None and puddle.width == pytest.approx(2.5) and puddle.own == 1
    assert puddles.wetness == 0 and puddle.growth(0.0) == 1          # the ground dry, the puddle full
    assert puddles.puddle_under(x, y) is puddle and puddles.puddle_at(x + TILE_SIZE, y)
    assert not puddles.puddle_at(x + 3 * TILE_SIZE, y)


def test_less_water_makes_a_smaller_puddle():
    puddles = _puddles()
    small = puddles.pour(*_middle(10, 10), 3)
    assert small.width < 2.5 and small.own == pytest.approx(0.3)


def test_more_water_poured_onto_it_fills_it_up_again():
    puddles = _puddles()
    x, y = _middle(20, 20)
    puddle = puddles.pour(x, y, 10)
    puddle.own = 0.3
    assert puddles.pour(x + 10, y, 5) is puddle and puddle.own == pytest.approx(0.8)
    assert len(puddles.poured) == 1


def test_it_keeps_off_water_and_shrinks_to_fit_beside_a_house_or_runs_off_to_open_ground():
    x, y = _middle(20, 20)
    assert _puddles(water={(20, 20)}).pour(x, y, 10) is None          # onto water: no puddle
    # A house a tile and a half to the right: the puddle shrinks till it is clear of it
    near = _puddles([_house(x + 1.4 * TILE_SIZE, y - 2 * TILE_SIZE, 64, 128)])
    puddle = near.pour(x, y, 10)
    assert puddle is not None and puddle.width < 2.5 and (puddle.x, puddle.y) == (x, y)
    # Hard against its wall even the smallest does not fit there: it runs off a little to open ground
    house = _house(x - 3, y - 2 * TILE_SIZE, 64, 128)
    walled = _puddles([house])
    moved = walled.pour(x - 10, y, 10)
    assert moved is not None and walled.poured == [moved]
    assert (moved.x - (x - 10)) ** 2 + (moved.y - y) ** 2 <= (puddles_module.POURED_SEARCH_TILES * TILE_SIZE) ** 2
    half_w, half_h = moved.width * TILE_SIZE / 2, moved.height * TILE_SIZE / 2
    assert not house.collision_rect.colliderect(pygame.Rect(moved.x - half_w, moved.y - half_h,
                                                            2 * half_w, 2 * half_h))


def test_chickens_drink_the_water_in_the_poured_puddles_on_their_tiles_till_they_are_gone():
    puddles = _puddles()
    puddle = puddles.pour(*_middle(20, 20), 10)
    pen = {(19, 20), (20, 20)}
    assert puddles.litres_in(pen) == pytest.approx(10) and puddles.litres_in({(5, 5)}) == 0
    assert puddles.drink({(5, 5)}, 3) == 0
    assert puddles.drink(pen, 4) == pytest.approx(4) and puddle.own == pytest.approx(0.6)
    assert puddles.drink(pen, 20) == pytest.approx(6)
    assert not puddles.poured and puddles.litres_in(pen) == 0 and not puddles.puddle_at(*_middle(20, 20))


def test_poured_in_a_place_with_no_open_ground_near_it_soaks_away():
    x, y = _middle(20, 20)
    # Two long buildings with only a lane of a quarter tile between them
    boxed = _puddles([_house(x - 5 * TILE_SIZE, y - 5 * TILE_SIZE, 10 * TILE_SIZE, 5 * TILE_SIZE - 4),
                      _house(x - 5 * TILE_SIZE, y + 4, 10 * TILE_SIZE, 5 * TILE_SIZE)])
    assert boxed.pour(x, y, 10) is None and not boxed.poured


def test_it_stays_full_a_while_then_dries_away_not_in_rain_and_slower_under_cloud():
    puddles = _puddles()
    x, y = _middle(20, 20)
    puddle = puddles.pour(x, y, 10)
    puddles.dry(NOW)
    puddles.dry(NOW + datetime.timedelta(hours=1))                     # a third of its 3 hours
    assert puddle.growth(0.0) == 1                                    # still full for the first 40 %
    puddles.dry(NOW + datetime.timedelta(hours=2), rain=0.6)          # an hour of rain: none dries
    assert puddle.own == pytest.approx(2 / 3)
    puddles.dry(NOW + datetime.timedelta(hours=3), clouds=1.0)       # an overcast hour: half as fast
    assert puddle.own == pytest.approx(2 / 3 - 1 / 6)
    assert 0 < puddle.growth(0.0) < 1                                 # shrinking
    puddles.dry(NOW + datetime.timedelta(hours=6))
    assert not puddles.poured and not puddles.puddle_at(x, y)


def test_it_is_drawn_on_dry_ground_and_lies_on_when_the_rain_scatters_its_own():
    puddles = _puddles()
    x, y = _middle(5, 5)
    puddles.pour(x, y, 10)
    screen = pygame.Surface((800, 600))
    screen.fill((100, 140, 80))
    camera = SimpleNamespace(zoom=1.0, x=0, y=0, screen_width=800, screen_height=600,
                             apply=lambda wx, wy: (wx, wy))
    puddles.draw(screen, camera, 0, 0)
    assert screen.get_at((round(x), round(y)))[:3] != (100, 140, 80)
    puddles.place()                                                   # a wet spell's puddles placed anew
    assert puddles.puddle_at(x, y) and len(puddles.poured) == 1


def test_a_save_loaded_clears_them():
    puddles = _puddles()
    puddles.pour(*_middle(20, 20), 10)
    puddles.clear_poured()
    assert not puddles.poured and not puddles.puddle_at(*_middle(20, 20))
