"""Thirsty birds drink the water poured out in puddles in their pen (Farm.puddles, Farm._drink_puddles): only
what the troughs leave wanting, never past ``needs.puddle_fills_to`` of the belly, so they stay thirsty but do
not die of it, and a puddle drunk dry is gone."""
import datetime

import pytest

from .conftest import add_birds, make_config, penned_farm, troughs_of

HOUR = datetime.timedelta(hours=1)
#: Where the stand-in puddle lies: inside the conftest's pen (tiles 0..7)
PEN_TILE = (3, 5)


class _Puddles:
    """The map's puddles as the farm sees them: litres lying on tiles."""

    def __init__(self, litres, tile=PEN_TILE):
        self.litres = litres
        self.tile = tile
        self.taken = 0.0

    def litres_in(self, tiles):
        return self.litres if self.tile in tiles else 0.0

    def drink(self, tiles, litres):
        if self.tile not in tiles:
            return 0.0
        taken = min(litres, self.litres)
        self.litres -= taken
        self.taken += taken
        return taken


@pytest.fixture
def config():
    return make_config(**{"needs.puddle_fills_to": 0.5})


def _thirsty_hen(config, owner, puddles):
    """A hen just out of water, in a pen with grain (so hunger does not kill her) and no water in its troughs."""
    farm = penned_farm(config, owner)
    farm.puddles = puddles
    add_birds(farm, owner, hens=1)
    farm.fill_food(troughs_of(farm)[1], "Wheat", owner)
    hen = farm.placed_birds()[0]
    hen.water = 0.0
    return farm, hen


def test_a_thirsty_hen_drinks_a_puddle_only_up_to_half_her_belly(config, owner):
    puddles = _Puddles(10.0)
    farm, hen = _thirsty_hen(config, owner, puddles)
    for _ in range(48):
        farm.update(farm.clock + HOUR, owner)
        assert hen.water <= 0.5 * config.needs.water_belly + 1e-9
    assert hen.water == pytest.approx(0.5 * config.needs.water_belly)     # topped up to half each hour
    assert hen.thirst_hours == 0 and hen.health == 1.0                    # thirsty, but not dying of it
    assert puddles.taken > 0


def test_without_a_puddle_she_dies_of_thirst_and_with_one_she_lives(config, owner):
    def alive_after(days, puddles):
        farm, hen = _thirsty_hen(config, owner, puddles)
        farm.update(farm.clock + datetime.timedelta(days=days), owner)
        return hen.id in farm.birds
    assert not alive_after(5, None)
    assert alive_after(5, _Puddles(1000.0))


def test_a_puddle_runs_dry_and_is_shared_out_when_too_little(config, owner):
    puddles = _Puddles(0.02)                                              # a few sips
    farm, hen = _thirsty_hen(config, owner, puddles)
    for _ in range(30):
        farm.update(farm.clock + HOUR, owner)
    assert puddles.litres == pytest.approx(0.0)
    assert hen.thirst_hours > 0                                           # drunk dry: thirsty again


def test_the_troughs_come_first_and_a_puddle_outside_the_pen_is_not_drunk(config, owner):
    puddles = _Puddles(10.0)
    farm, hen = _thirsty_hen(config, owner, puddles)
    farm.pour_water(troughs_of(farm)[0], config.troughs.water_litres)
    farm.update(farm.clock + 12 * HOUR, owner)
    assert puddles.taken == 0 and hen.water == pytest.approx(config.needs.water_belly)
    away = _Puddles(10.0, tile=(40, 40))
    farm, hen = _thirsty_hen(config, owner, away)
    farm.update(farm.clock + 12 * HOUR, owner)
    assert away.taken == 0 and hen.water == 0
