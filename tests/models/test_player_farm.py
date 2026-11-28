"""The player's farm in the game: its owner the depot, its structures as map houses, its chickens drawn."""
import datetime
from types import SimpleNamespace

import pygame
import pytest

from src.models.figurines.animals.chicken_look import COLOUR_ODDS, HEADS, TAILS
from src.models.gate import Gate
from src.models.player_farm import DepotOwner, FarmHenView, FarmOnMap
from src.models.trough import Trough
from src.sim.farm.config import load_config
from src.sim.farm.farm import Farm
from src.sim.farm.owner import Purse
from tests.fakes import START_DATE
from tests.sim.farm.conftest import fence_rect, make_config


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.display.set_mode((1, 1))


def test_the_farms_looks_are_the_drawings_own():
    """The sim cannot import the drawing code, so the data file copies its parts: they must agree."""
    looks = load_config().looks
    assert set(looks.heads) == set(HEADS) and set(looks.tails) == set(TAILS)
    assert looks.colour_odds == COLOUR_ODDS


def test_the_depot_pays_for_the_farm_and_stocks_its_eggs(depot):
    game = SimpleNamespace(depot=depot, state=SimpleNamespace(date=START_DATE))
    owner = DepotOwner(game)
    money = depot.money
    assert owner.pay(5, "Farm Land") and depot.money == money - 5
    assert not owner.pay(depot.money + 1, "Farm Land")
    assert owner.receive_goods("Wood", 3) and owner.holds("Wood") == 3
    assert owner.take_goods({"Wood": 2}) and owner.holds("Wood") == 1
    assert not owner.take_goods({"Wood": 5}) and owner.holds("Wood") == 1
    owner.earn(2.5, "Chickens Sold")
    assert depot.labor_income["Chicken Farm"] == 2.5


def _map_farm():
    config = make_config()
    owner = Purse(10_000, {"Wood": 500, "Wheat": 50})
    farm = Farm(config, 1, START_DATE)
    for plot in ((0, 0), (1, 0), (0, 1), (1, 1)):
        farm.buy_plot(plot, owner)
    fence_rect(farm, owner, 0, 0, 8, 8, now=START_DATE)
    farm.build("coop_medium", (1, 1), owner, START_DATE)
    farm.build("trough", (5, 4), owner, START_DATE)
    farm.build("water_barrel", (6, 6), owner, START_DATE)
    tmx = SimpleNamespace(tile_size=32, houses=[], farm_chickens=[])
    return farm, owner, tmx, FarmOnMap(farm, tmx)


def test_every_structure_is_a_house_on_the_map_and_blocks():
    farm, owner, tmx, on_map = _map_farm()
    on_map.sync(START_DATE)
    farm_houses = [h for h in tmx.houses if getattr(h, "farm_id", None) is not None]
    assert len(farm_houses) == len(farm.layout.structures)
    assert all(h.collision_rects for h in farm_houses)
    assert any("being built" in h.display_name for h in farm_houses)
    later = START_DATE + datetime.timedelta(days=3)
    farm.update(later, owner)
    on_map.sync(later)
    assert len([h for h in tmx.houses if isinstance(h, Gate)]) == 1
    assert len([h for h in tmx.houses if isinstance(h, Trough)]) == 1
    assert not any("being built" in h.display_name for h in tmx.houses)
    # Taken down, it leaves the map
    barrel = farm.layout.of_kind("water_barrel")[0]
    farm.demolish(barrel.id, owner)
    on_map.sync(later)
    assert barrel.id not in {getattr(h, "farm_id", None) for h in tmx.houses}


def test_a_gate_stays_open_when_the_map_is_rebuilt():
    farm, owner, tmx, on_map = _map_farm()
    later = START_DATE + datetime.timedelta(days=3)
    farm.update(later, owner)
    on_map.sync(later)
    gate = next(h for h in tmx.houses if isinstance(h, Gate))
    gate.toggle()
    assert gate.is_open and gate.collision_rects == []
    farm.build("trough", (5, 6), owner, later)
    on_map.sync(later)
    assert next(h for h in tmx.houses if isinstance(h, Gate)).is_open


def test_the_troughs_show_what_is_in_them():
    farm, owner, tmx, on_map = _map_farm()
    later = START_DATE + datetime.timedelta(days=3)
    farm.update(later, owner)
    trough_id = farm.layout.of_kind("trough")[0].id
    farm.fill_food(trough_id, "Wheat", owner)
    on_map.sync(later)
    trough = next(h for h in tmx.houses if isinstance(h, Trough))
    assert trough.shown.startswith("trough_feed_") and trough.display_name == "Trough of Wheat"
    farm.tip_out(trough_id)
    owner.goods["Meat"] = 5
    farm.fill_food(trough_id, "Meat", owner)
    on_map.sync(later)
    assert trough.shown.startswith("trough_meat_")        # its own picture, trough_painter.py
    farm.tip_out(trough_id)
    farm.buckets = 1
    farm.pour_water(trough_id)
    on_map.sync(later)
    assert trough.shown.startswith("trough_water_")


def test_the_birds_in_a_pen_are_chickens_on_the_map_that_keep_to_it():
    farm, owner, tmx, on_map = _map_farm()
    later = START_DATE + datetime.timedelta(days=3)
    farm.update(later, owner)
    for _ in range(3):
        farm.buy_bird("hen", owner, later)
    farm.buy_bird("rooster", owner, later)
    farm.release((3, 5), later)
    on_map.sync(later)
    chickens = tmx.farm_chickens
    assert len(chickens) == 4
    pen = farm.layout.pens().pens()[0]
    for chicken in chickens:
        tile = (int(chicken.feet[0] // 32), int(chicken.feet[1] // 32))
        assert tile in pen.tiles
        assert chicken.coop is not None and chicken.has_place
    rooster = next(c for c in chickens if c.hen.bird.sex == "rooster")
    assert rooster.hen.stage(later).endswith("ooster")
    farm.catch(rooster.bird_id)
    on_map.sync(later)
    assert len(tmx.farm_chickens) == 3


def test_a_farm_bird_observed_tells_its_health_and_traits():
    farm, owner, tmx, on_map = _map_farm()
    farm.buy_bird("hen", owner, START_DATE)
    view = FarmHenView(farm.birds[farm.crate[0]], farm)
    labels = [label for label, _ in view.observation(START_DATE)]
    assert {"Age", "Weight", "Health", "Laying", "Traits"} <= set(labels)


def test_the_townsfolk_route_round_the_farm_land():
    """Fences go up while playing and the NavGrid is made once, so no route may cross any site of the land."""
    from src.models.navigation import NavGrid
    farm = Farm(load_config(), 1, START_DATE)
    rects = [farm.land.grid_rect_tiles(site) for site in farm.land.sites]
    assert len(rects) == 3

    class Grid(NavGrid):
        def __init__(self):
            self.width = max(x + w for x, _, w, _ in rects) + 10
            self.height = max(y + h for _, y, _, h in rects) + 10
            self.tile_size = 32
            self.blocked = bytearray(self.width * self.height)

        def _clamped_cell(self, wx, wy):
            return int(wx // 32), int(wy // 32)

    grid = Grid()
    tmx = SimpleNamespace(tile_size=32, houses=[], farm_chickens=[], nav=grid)
    FarmOnMap(farm, tmx)
    for x, y, width, height in rects:
        inside = [grid.blocked[(y + dy) * grid.width + x + dx] for dy in range(height) for dx in range(width)]
        assert all(inside)
        assert not grid.blocked[(y - 1) * grid.width + x - 1]          # the site's edge, not beyond


def test_the_maps_trees_on_the_land_are_handed_to_the_farm_and_again_after_loading():
    from src.models.player_farm import tree_tiles
    farm = Farm(make_config(), 1, START_DATE)            # land of 4 x 4 plots of 4 tiles from (0, 0)
    on_land = SimpleNamespace(collision_rect=pygame.Rect(2 * 32 + 10, 5 * 32 + 16, 40, 16))   # tiles x 2..3, y 5
    off_land = SimpleNamespace(collision_rect=pygame.Rect(40 * 32, 40 * 32, 20, 16))
    assert tree_tiles([on_land, off_land], farm.land, 32) == {(2, 5), (3, 5)}
    tmx = SimpleNamespace(tile_size=32, houses=[], farm_chickens=[], trees=[on_land, off_land])
    on_map = FarmOnMap(farm, tmx)
    assert farm.trees == {(2, 5), (3, 5)}
    loaded = Farm.from_dict(farm.to_dict(), farm.config, 1, START_DATE)
    on_map.reset(loaded, START_DATE)
    assert loaded.trees == {(2, 5), (3, 5)} and loaded.layout.trees == loaded.trees


@pytest.mark.slow
def test_every_site_of_the_real_map_has_a_few_trees_on_it():
    import os
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    from src.models.map import TMXMap
    from src.models.player_farm import tree_tiles
    pygame.display.set_mode((1, 1))
    tmx = TMXMap("assets/tiles/Map1.tmx")
    land = Farm(load_config(), 1, START_DATE).land
    counts = {s.key: 0 for s in land.sites}
    for tree in tmx.trees:
        tiles = tree_tiles([tree], land, tmx.tile_size)
        if tiles:
            counts[land.site_of(land.plot_of_tile(min(tiles))).key] += 1
    # Some, not many: a tree for every 18 or so plots
    assert counts == {"west": 4, "wood_edge": 2, "over_river": 3}
