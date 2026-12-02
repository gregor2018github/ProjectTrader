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
    owner = Purse(10_000, {"Wood": 500, "Stone": 100, "Wheat": 50})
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
    # A fence or gate is drawn in pieces of up to two edges: every structure has its house, each edge its box
    covered = [sid for h in farm_houses for sid in h.farm_ids]
    assert sorted(covered) == sorted(farm.layout.structures)
    assert all(on_map.houses[sid] is h for h in farm_houses for sid in h.farm_ids)
    assert all(len(h.collision_rects) == len(h.farm_ids) for h in farm_houses)
    assert len(farm_houses) < len(farm.layout.structures)
    later = START_DATE + datetime.timedelta(days=3)
    farm.update(later, owner)
    on_map.sync(later)
    assert len([h for h in tmx.houses if isinstance(h, Gate)]) == 1
    assert len([h for h in tmx.houses if isinstance(h, Trough)]) == 1
    assert not any("being built" in h.display_name or "planned" in h.display_name for h in tmx.houses)
    # Taken down, it leaves the map
    barrel = farm.layout.of_kind("water_barrel")[0]
    farm.demolish(barrel.id, owner)
    on_map.sync(later)
    assert barrel.id not in {getattr(h, "farm_id", None) for h in tmx.houses}


def test_a_plan_shows_as_a_preview_then_going_up_and_blocks_only_once_built():
    farm, owner, tmx, on_map = _map_farm()
    assert farm.plan("trough", (2, 5)).ok
    trough = max(farm.layout.structures.values(), key=lambda s: s.id)
    on_map.sync(START_DATE)
    house = on_map.houses[trough.id]
    assert "(planned)" in house.display_name and house.collision_rects == []
    farm.hammer(trough.id, owner, 1, START_DATE)
    on_map.sync(START_DATE)
    house = on_map.houses[trough.id]
    assert "(being built)" in house.display_name and house.collision_rects == []
    farm.hammer(trough.id, owner, 10, START_DATE)
    on_map.sync(START_DATE)
    house = on_map.houses[trough.id]
    assert "(" not in house.display_name and house.collision_rects


def test_the_hammer_takes_materials_only_out_of_the_hands(depot):
    from src.models.player_farm import HandsOwner
    game = SimpleNamespace(depot=depot, state=SimpleNamespace(date=START_DATE))
    hands = HandsOwner(game)
    depot.receive_goods("Wood", 3, START_DATE)        # into the pack first: 3 carried
    for slot in depot.starting_slots:                 # and 4 more in the storage, not carried
        if slot["good"] is None:
            slot["good"], slot["qty"] = "Wood", 4
            depot.good_stock["Wood"] += 4
            break
    assert hands.holds("Wood") == 3 and DepotOwner(game).holds("Wood") == 7
    assert not hands.take_goods({"Wood": 4})
    assert hands.take_goods({"Wood": 2}) and depot.carried("Wood") == 1 and depot.good_stock["Wood"] == 5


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


def test_a_barrel_shows_how_full_it_is():
    import os
    from src.models.player_farm_pictures import barrel_level_file
    farm, owner, tmx, on_map = _map_farm()
    later = START_DATE + datetime.timedelta(days=3)
    farm.update(later, owner)
    barrel_id = farm.layout.of_kind("water_barrel")[0].id
    capacity = farm.barrel_capacity()
    for litres, level in ((capacity, 4), (capacity * 0.5, 2), (capacity * 0.6, 3), (0.1, 1), (0.0, 0)):
        farm.barrels[barrel_id] = litres
        assert farm.barrel_level(barrel_id) == level, litres
        on_map.sync(later)
        house = on_map.houses[barrel_id]
        assert house.water_level == level and house.image is on_map._barrel(level)
    assert on_map._barrel(0).get_size() == on_map._barrel(4).get_size()
    for level in range(5):                                  # every level is painted (farm_water_painter.py)
        assert os.path.exists(os.path.join("assets", "map_sprites", "houses", barrel_level_file(level)))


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
    farm.pour_water(trough_id, 10)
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
    assert counts == {"west": 4, "south": 4, "over_river": 3}


# -- fences and gates drawn in pieces -------------------------------------------------------


def _edge(sid, kind, x, y, way, built=True):
    from src.sim.farm.layout import Structure
    return Structure(sid, kind, (x, y), way, built=built)


def test_a_run_is_drawn_in_two_tile_pieces_with_a_shorter_one_at_its_end():
    from src.models.player_farm import edge_chunks
    run = [_edge(i, "fence", i, 0, "h") for i in range(5)]                 # x 0..4 along y 0
    down = [_edge(10 + i, "fence", 7, i, "v") for i in range(3)]           # x 7, y 0..2
    chunks = edge_chunks(run + down)
    assert [[s.id for s in c] for c in chunks] == [[0, 1], [2, 3], [4], [10, 11], [12]]


def test_a_run_breaks_at_a_gate_a_gap_and_at_what_is_still_being_built():
    from src.models.player_farm import edge_chunks
    edges = [_edge(0, "fence", 0, 0, "h"), _edge(1, "gate", 1, 0, "h"), _edge(2, "gate", 2, 0, "h"),
             _edge(3, "gate", 3, 0, "h"), _edge(4, "fence", 4, 0, "h"),
             _edge(5, "fence", 6, 0, "h"),                                   # after a gap
             _edge(6, "fence", 7, 0, "h", built=False), _edge(7, "fence", 8, 0, "h", built=False)]
    assert [[s.id for s in c] for c in edge_chunks(edges)] == [[0], [1, 2], [3], [4], [5], [6, 7]]


def _pen_on_map(gates):
    """A fenced block of tiles (0, 0) to (8, 8) on the tests' land with the gate edges `gates`, all built."""
    from src.sim.farm.config import GATE
    config = make_config()
    owner = Purse(10_000, {"Wood": 1_000})
    farm = Farm(config, 1, START_DATE)
    for plot in ((0, 0), (1, 0), (0, 1), (1, 1)):
        farm.buy_plot(plot, owner)
    for x in range(8):
        for y in (0, 8):
            assert farm.build(GATE if (x, y, "h") in gates else "fence", (x, y), owner, START_DATE, "h").ok
    for y in range(8):
        for x in (0, 8):
            assert farm.build(GATE if (x, y, "v") in gates else "fence", (x, y), owner, START_DATE, "v").ok
    for s in farm.layout.structures.values():
        s.built = True
    farm.layout.changed()
    tmx = SimpleNamespace(tile_size=32, houses=[], farm_chickens=[])
    on_map = FarmOnMap(farm, tmx)
    on_map.sync(START_DATE)
    return farm, tmx, on_map


def test_gates_side_by_side_are_one_double_gate_that_opens_into_the_pen():
    from src.models.player_farm import FarmGate
    gates = {(3, 0, "h"), (4, 0, "h"), (2, 8, "h"), (0, 3, "v"), (8, 5, "v"), (8, 6, "v")}
    farm, tmx, on_map = _pen_on_map(gates)
    shown = {tuple(sorted(farm.structure(i).edge for i in h.farm_ids)): h
             for h in tmx.houses if isinstance(h, FarmGate)}
    assert set(shown) == {((3, 0, "h"), (4, 0, "h")), ((2, 8, "h"),), ((0, 3, "v"),), ((8, 5, "v"), (8, 6, "v"))}
    top, bottom = shown[((3, 0, "h"), (4, 0, "h"))], shown[((2, 8, "h"),)]
    assert top.opens == "down" and bottom.opens == "up"          # each into the pen
    assert len(top.collision_rects) == 2
    top.toggle()
    assert top.is_open and top.collision_rects == []
    assert top.image is top.open_image and top.image.get_width() == 3 * 32
    # Down the picture: the right side's leaf swings west into the pen, its picture the east one mirrored
    left, right = shown[((0, 3, "v"),)], shown[((8, 5, "v"), (8, 6, "v"))]
    assert left.x == 0 - 32 and right.x == 8 * 32 - (right.image.get_width() - 1 - 32)
    # Open it sorts by its hinge post, shut by the foot of its last post
    assert right.y_sort == 7 * 32 + 2
    right.toggle()
    assert right.y_sort == 5 * 32 + 2


def test_every_painted_piece_and_gate_is_there():
    import os
    from src.models.player_farm_pictures import HOUSES, fence_picture, gate_picture
    names = [fence_picture(w, n) for w in "hv" for n in (1, 2)]
    names += [gate_picture("h", n, s) for n in (1, 2) for s in ("closed", "open_down", "open_up")]
    names += [gate_picture("v", n, s) for n in (1, 2) for s in ("closed", "open")]
    assert all(os.path.exists(os.path.join(HOUSES, name)) for name in names)


# -- the farm's news (farm_news) ------------------------------------------------------------

def test_only_losses_are_warnings_the_rest_quiet_hints():
    import datetime as _dt
    from src.models.player_farm import farm_news
    from src.sim.farm.farm import FarmEvent
    at = _dt.datetime(1500, 1, 1, 8)
    events = [FarmEvent(at, "built", "Your Trough is built."),
              FarmEvent(at, "hatched", "Chicks have hatched on your farm."),
              FarmEvent(at, "herder_says", "Your herder has no feed left in the bin for the chickens."),
              FarmEvent(at, "died", "One of your hens died of old age.", "hen", "old_age"),
              FarmEvent(at, "died", "One of your hens died of neglect.", "hen", "neglect"),
              FarmEvent(at, "died", "One of your hens died of neglect.", "hen", "neglect"),
              FarmEvent(at, "herder_left", "Your herder left: you could not pay his wage.")]
    warnings, hints = farm_news(events)
    assert warnings == ["2 of your hens died of neglect.", "Your herder left: you could not pay his wage."]
    assert hints == ["Your Trough is built.", "Chicks have hatched on your farm.",
                     "Your herder has no feed left in the bin for the chickens."]


def test_the_depot_owner_tells_the_market_price():
    from types import SimpleNamespace
    from src.models.player_farm import DepotOwner
    game = SimpleNamespace(goods=[SimpleNamespace(name="Wheat", price=1.4), SimpleNamespace(name="Eggs", price=0.9)])
    owner = DepotOwner(game)
    assert owner.price_of("Eggs") == 0.9 and owner.price_of("Wheat") == 1.4 and owner.price_of("Gold") == 0.0
