"""A small farm with every number pinned, for the farm's tests (no pygame, no map)."""
import copy
import datetime

import pytest

from src.sim.farm.config import parse_config, raw_config
from src.sim.farm.farm import Farm
from src.sim.farm.owner import Purse

#: The 1st of Spring 1500, 8 in the morning
START = datetime.datetime(1500, 1, 1, 8)
#: The land's top-left tile in the tests' own config
ORIGIN = (0, 0)


def make_config(**changes):
    """The data file's numbers with the land moved to (0, 0) and `changes` ("section.key": value) applied."""
    data = copy.deepcopy(raw_config())
    data["land"].update({"origin_tile": list(ORIGIN), "plot_tiles": 4, "columns": 4, "rows": 4,
                         "first_price": 10, "price_growth": 1.5, "more_sites": []})
    for path, value in changes.items():
        section, key = path.split(".", 1)
        node = data[section]
        while "." in key:
            head, key = key.split(".", 1)
            node = node[head]
        node[key] = value
    return parse_config(data)


@pytest.fixture
def config():
    return make_config()


@pytest.fixture
def owner():
    return Purse(10_000, {"Wood": 1_000, "Stone": 200, "Wheat": 500, "Herbs": 50, "Meat": 50, "Bread": 50})


def fence_rect(farm, owner, x0, y0, width, height, gate=(1, 0), now=START):
    """Fence the block of tiles (x0, y0, width, height) all round, a gate in its top side at `gate`'s x offset."""
    for x in range(x0, x0 + width):
        top = "gate" if gate is not None and (x - x0, 0) == gate else "fence"
        assert farm.build(top, (x, y0), owner, now, "h").ok
        assert farm.build("fence", (x, y0 + height), owner, now, "h").ok
    for y in range(y0, y0 + height):
        assert farm.build("fence", (x0, y), owner, now, "v").ok
        assert farm.build("fence", (x0 + width, y), owner, now, "v").ok


def penned_farm(config, owner, coop="coop_medium", troughs=2, seed=1):
    """A farm owning the top-left 2x2 plots (8x8 tiles), all fenced as one pen with a gate, a coop,
    troughs and a barrel, built and standing."""
    farm = Farm(config, seed, START)
    for plot in ((0, 0), (1, 0), (0, 1), (1, 1)):
        assert farm.buy_plot(plot, owner).ok
    fence_rect(farm, owner, 0, 0, 8, 8)
    if coop:
        assert farm.build(coop, (1, 1), owner, START).ok
    for i in range(troughs):
        assert farm.build("trough", (5, 1 + 2 * i), owner, START).ok
    assert farm.build("water_barrel", (6, 6), owner, START).ok
    farm.update(START + datetime.timedelta(days=3), owner)
    return farm


def troughs_of(farm):
    return sorted(s.id for s in farm.layout.of_kind("trough"))


def add_birds(farm, owner, hens=0, roosters=0, tile=(3, 5)):
    for _ in range(hens):
        assert farm.buy_bird("hen", owner, farm.clock).ok
        farm.release(tile, farm.clock)
    for _ in range(roosters):
        assert farm.buy_bird("rooster", owner, farm.clock).ok
        farm.release(tile, farm.clock)


def stock_troughs(farm, owner, food="Wheat"):
    """Fill the first trough with water and the second with `food`."""
    first, second = troughs_of(farm)[:2]
    farm.buckets = farm.config.troughs.buckets_carried
    farm.pour_water(first)
    farm.fill_food(second, food, owner)
