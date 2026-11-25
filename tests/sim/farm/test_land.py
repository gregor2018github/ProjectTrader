"""The land: plots, buying next to owned land only, each dearer than the last."""
import pytest

from src.sim.farm.farm import Farm
from src.sim.farm.land import Land
from src.sim.farm.owner import Purse

from .conftest import START


def test_the_first_plot_may_be_any_and_later_ones_must_border_owned_land(config):
    land = Land(config.land)
    assert land.why_not_buy((2, 3)) is None
    land.add((2, 3))
    assert land.why_not_buy((2, 2)) is None            # above
    assert land.why_not_buy((3, 3)) is None            # beside
    assert "border" in land.why_not_buy((3, 2))        # only a corner touches
    assert "border" in land.why_not_buy((0, 0))
    assert "already" in land.why_not_buy((2, 3))
    assert "not for sale" in land.why_not_buy((9, 9))


def test_each_plot_costs_more_than_the_last(config):
    land = Land(config.land)
    prices = []
    for col in range(4):
        prices.append(land.price())
        land.add((col, 0))
    assert prices == [10, 15, 22.5, 33.75]       # first_price 10, growth 1.5 (the tests' config)


def test_buying_charges_the_owner_and_refuses_without_the_money(config):
    farm = Farm(config, 1, START)
    owner = Purse(24)
    assert farm.buy_plot((0, 0), owner).ok and owner.money == 14
    refused = farm.buy_plot((1, 0), owner)          # costs 15 now
    assert not refused.ok and "15" in refused.message
    assert farm.land.owned == {(0, 0)} and owner.money == 14
    assert farm.books["Farm Land"] == -10


def test_tiles_and_plots(config):
    land = Land(config.land, {(1, 0)})
    assert land.plot_of_tile((4, 3)) == (1, 0)
    assert land.plot_of_tile((-1, 0)) is None
    assert land.owns_tile((7, 3)) and not land.owns_tile((8, 3)) and not land.owns_tile((3, 3))
    assert len(land.tiles_of((1, 0))) == 16


def test_the_game_config_puts_the_land_west_of_town():
    from src.sim.farm.config import load_config
    land = load_config().land
    assert land.origin_tile == (40, 96) and land.plot_tiles == 3
