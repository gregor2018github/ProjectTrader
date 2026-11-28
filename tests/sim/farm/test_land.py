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


def test_plots_chosen_together_must_join_owned_land_or_each_other(config):
    land = Land(config.land, {(0, 3)})               # a 4 x 4 grid in the tests' config
    assert land.why_not_choose((1, 3), []) is None
    assert "border" in land.why_not_choose((2, 3), [])
    assert land.why_not_choose((2, 3), [(1, 3)]) is None            # through a chosen one
    assert "already" in land.why_not_choose((1, 3), [(1, 3)])
    assert "own" in land.why_not_choose((0, 3), [])
    assert "not for sale" in land.why_not_choose((4, 3), [(3, 3)])
    fresh = Land(config.land)
    assert fresh.why_not_choose((3, 3), []) is None                  # the first may be anywhere
    assert "border" in fresh.why_not_choose((0, 0), [(3, 3)])


def test_the_buying_order_keeps_each_plot_next_to_land_owned_by_then(config):
    land = Land(config.land, {(0, 0)})
    assert land.buying_order([(2, 0), (1, 0)]) == [(1, 0), (2, 0)]
    assert land.buying_order([(2, 0), (3, 3)]) == []                 # neither joins
    fresh = Land(config.land)
    assert fresh.buying_order([(2, 2), (2, 3), (0, 0)]) == [(2, 2), (2, 3)]


def test_chosen_plots_cost_what_buying_them_one_by_one_would(config):
    land = Land(config.land, {(0, 0)})
    assert land.price_of(3) == pytest.approx(15 + 22.5 + 33.75)
    assert land.price_of(0) == 0


def test_buying_several_plots_is_all_or_nothing(config):
    farm = Farm(config, 1, START)
    poor = Purse(20)
    refused = farm.buy_plots([(0, 0), (1, 0)], poor)                 # 10 + 15
    assert not refused.ok and "25" in refused.message and not farm.land.owned and poor.money == 20
    owner = Purse(100)
    done = farm.buy_plots([(1, 0), (0, 0)], owner)
    assert done.ok and "2 plots" in done.message
    assert farm.land.owned == {(0, 0), (1, 0)} and owner.money == 75
    assert not farm.buy_plots([], owner).ok


# -- several sites ---------------------------------------------------------------------------

#: A second site in the tests' config (plots of 4 tiles): 2 x 2 plots from tile (0, 24), so plots (0, 6) to (1, 7)
SECOND = {"key": "south", "name": "South", "origin_tile": [0, 24], "columns": 2, "rows": 2}


def _two_sites(**more):
    from .conftest import make_config
    return make_config(**{"land.more_sites": [SECOND], **more})


def test_each_site_starts_anywhere_in_it_and_grows_by_borders_within_it():
    land = Land(_two_sites().land, {(1, 1)})
    assert [s.key for s in land.sites] == ["west", "south"]
    assert land.site_of((0, 6)).key == "south" and land.site_of((0, 4)) is None
    assert land.why_not_buy((1, 7)) is None                # the first plot down south may be any of its own
    assert "not for sale" in land.why_not_buy((0, 4))      # the gap between the sites
    land.add((1, 7))
    assert land.why_not_buy((0, 7)) is None
    assert "border" in land.why_not_buy((0, 6))            # only a corner touches
    assert "border" in land.why_not_buy((3, 3))            # the west site still grows from its own land
    assert land.owned_in(land.site("south")) == {(1, 7)}


def test_tiles_plots_and_rects_of_a_second_site():
    land = Land(_two_sites().land)
    assert land.plot_of_tile((5, 29)) == (1, 7)
    assert land.plot_of_tile((5, 17)) is None              # between the sites
    assert land.grid_rect_tiles(land.site("south")) == (0, 24, 8, 8)
    assert land.grid_rect_tiles() == (0, 0, 16, 16)        # the first site's without one
    assert len(list(land.plots())) == 16 + 4
    assert list(land.plots(land.site("south"))) == [(0, 6), (1, 6), (0, 7), (1, 7)]


def test_prices_grow_with_every_plot_owned_wherever_it_lies():
    land = Land(_two_sites().land, {(0, 0)})
    assert land.price() == 15
    land.add((0, 6))
    assert land.price() == 22.5


def test_plots_chosen_in_two_sites_are_bought_in_one_order_each_chain_starting_in_its_own_site():
    land = Land(_two_sites().land, {(0, 0)})
    assert land.why_not_choose((1, 6), [(1, 0)]) is None    # a fresh site: any of its plots
    assert "border" in land.why_not_choose((0, 7), [(1, 6)])
    order = land.buying_order([(1, 0), (1, 6), (1, 7), (2, 2)])
    assert set(order) == {(1, 0), (1, 6), (1, 7)}          # (2, 2) joins nothing
    assert order.index((1, 6)) < order.index((1, 7))
    farm = Farm(_two_sites(), 1, START)
    owner = Purse(1_000)
    assert farm.buy_plots([(0, 6), (1, 6), (0, 0)], owner).ok
    assert farm.land.owned == {(0, 6), (1, 6), (0, 0)}


def test_a_save_keeps_the_plots_of_every_site_and_drops_any_off_them():
    config = _two_sites().land
    land = Land.from_list(config, [[0, 0], [1, 7], [0, 4], [9, 9], "x"])
    assert land.owned == {(0, 0), (1, 7)}
    assert Land.from_list(config, land.to_list()).owned == land.owned


@pytest.mark.parametrize("site, words", [
    ({**SECOND, "origin_tile": [2, 24]}, "lattice"),                     # not a whole plot from the first
    ({**SECOND, "origin_tile": [0, 16]}, "touches"),                     # right under the first, no gap
    ({**SECOND, "origin_tile": [4, 4]}, "overlaps"),
    ({**SECOND, "key": "west"}, "taken"),
])
def test_sites_must_lie_on_the_lattice_apart_and_be_named_once(site, words):
    from src.sim.farm.config import FarmConfigError
    from .conftest import make_config
    with pytest.raises(FarmConfigError, match=words):
        make_config(**{"land.more_sites": [site]})


def test_the_game_sells_land_west_of_town_by_the_wood_and_across_the_river():
    from src.sim.farm.config import load_config
    land = Land(load_config().land)
    assert [s.key for s in land.sites] == ["west", "wood_edge", "over_river"]
    assert land.grid_rect_tiles(land.site("wood_edge")) == (43, 126, 18, 12)
    assert land.grid_rect_tiles(land.site("over_river")) == (241, 120, 24, 21)
    assert all(s.name and s.about for s in land.sites)


# -- trees on the land -------------------------------------------------------------------------


def test_nothing_is_built_on_a_trees_trunk_nor_fenced_along_it(config):
    farm = Farm(config, 1, START)
    owner = Purse(10_000, {"Wood": 100})
    farm.buy_plot((0, 0), owner)                         # tiles (0, 0) to (3, 3) in the tests' config
    farm.set_trees({(2, 2)})
    assert farm.why_not_build("coop_small", (1, 1)) == "A tree stands there."      # covers (1..2, 1..2)
    assert farm.why_not_build("water_barrel", (0, 0)) is None                      # a tile clear of it
    assert farm.why_not_build("fence", (2, 2), "h") == "A tree stands in the way."  # its top edge
    assert farm.why_not_build("fence", (3, 2), "v") == "A tree stands in the way."  # its right edge
    assert farm.why_not_build("fence", (0, 1), "h") is None
    assert not farm.build("coop_small", (1, 1), owner, START).ok


def test_the_trees_are_kept_when_a_save_is_loaded_and_never_saved(config):
    farm = Farm(config, 1, START)
    farm.set_trees({(2, 2)})
    assert "tree" not in str(farm.to_dict()).lower()
    loaded = Farm.from_dict(farm.to_dict(), config, 1, START)
    assert loaded.trees == set()                          # the map hands them over again (FarmOnMap.reset)
    loaded.set_trees({(2, 2)})
    assert loaded.layout.trees == {(2, 2)}
