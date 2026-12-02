"""The farm's menus offer what each structure can do, and the build mode picks the edge under the pointer."""
import datetime
from types import SimpleNamespace

import pygame
import pytest

from src.models.bucket import Bucket

from src.models.player_farm import FarmOnMap
from src.sim.farm.farm import Farm
from src.sim.farm.owner import Purse
from src.ui.helper_modules import farm_menus
from src.ui.helper_modules.farm_build_mode import FarmBuildMode
from tests.fakes import START_DATE
from tests.sim.farm.conftest import fence_rect, make_config


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.display.set_mode((1, 1))


def _game():
    config = make_config()
    owner = Purse(1_000, {"Wood": 200, "Stone": 50, "Wheat": 5})
    farm = Farm(config, 1, START_DATE)
    for plot in ((0, 0), (1, 0)):
        farm.buy_plot(plot, owner)
    fence_rect(farm, owner, 0, 0, 8, 4, now=START_DATE)
    farm.build("coop_small", (1, 1), owner, START_DATE)
    farm.build("trough", (5, 1), owner, START_DATE)
    farm.build("well", (5, 2), owner, START_DATE)
    later = START_DATE + datetime.timedelta(days=3)
    farm.update(later, owner)
    tmx = SimpleNamespace(tile_size=32, houses=[], farm_chickens=[])
    on_map = FarmOnMap(farm, tmx)
    on_map.sync(later)
    game = SimpleNamespace(farm=farm, farm_owner=owner, farm_map=on_map, depot=SimpleNamespace(money=owner.money),
                           player=SimpleNamespace(bucket=Bucket()))
    state = SimpleNamespace(game=game, date=later, warnings=[])
    state.show_warning = state.warnings.append
    state.show_hint = state.warnings.append
    return state, tmx


def _house(tmx, kind, farm):
    sid = farm.layout.of_kind(kind)[0].id
    return next(h for h in tmx.houses if getattr(h, "farm_id", None) == sid)


def test_each_structure_offers_its_own_work():
    state, tmx = _game()
    farm = state.game.farm
    coop = farm_menus.farm_options(state, _house(tmx, "coop_small", farm))
    assert farm_menus.PEN_OPTION in coop and "Collect Eggs" not in coop     # eggs are picked up off the ground
    assert any(o.startswith(farm_menus.HIRE_OPTION) for o in coop)
    wheat = state.game.farm_owner.holds("Wheat")
    assert f"{farm_menus.BIN_PREFIX}Wheat ({wheat} in your stores)" in coop
    trough = farm_menus.farm_options(state, _house(tmx, "trough", farm))
    assert farm_menus.POUR_OPTION in trough and f"{farm_menus.FILL_PREFIX}Wheat ({wheat} in your stores)" in trough
    assert farm_menus.FETCH_OPTION in farm_menus.farm_options(state, _house(tmx, "well", farm))
    # Taking a building down is the build mode's work, not its own menu's
    for kind in ("coop_small", "trough", "well"):
        assert "Take Down" not in farm_menus.farm_options(state, _house(tmx, kind, farm))


def test_water_from_the_well_into_the_trough_in_the_players_bucket():
    state, tmx = _game()
    farm = state.game.farm
    bucket = state.game.player.bucket
    trough = _house(tmx, "trough", farm)
    farm_menus.do_farm_option(state, trough, farm_menus.POUR_OPTION)
    assert state.warnings[-1] == "Your bucket is empty. Fill it at a well."
    farm_menus.do_farm_option(state, _house(tmx, "well", farm), farm_menus.FETCH_OPTION)
    assert bucket.full and bucket.litres == 10
    farm_menus.do_farm_option(state, _house(tmx, "well", farm), farm_menus.FETCH_OPTION)
    assert state.warnings[-1] == "Your bucket is full."
    farm_menus.do_farm_option(state, trough, farm_menus.POUR_OPTION)
    contents = farm.troughs[farm.layout.of_kind("trough")[0].id]
    assert contents.kind == "water" and contents.fill(farm.config) == pytest.approx(0.5)   # half: 10 of 20 l
    assert bucket.empty and "10 l" in state.warnings[-1]


def test_the_build_mode_picks_the_nearest_edge():
    mode = FarmBuildMode()
    mode._game_map = SimpleNamespace(tmx_map=SimpleNamespace(tile_size=32))
    assert mode._edge_at((3 * 32 + 16, 5 * 32 + 3)) == ((3, 5, "h"), pytest.approx(3 / 32))
    assert mode._edge_at((7 * 32 - 2, 2 * 32 + 14))[0] == (7, 2, "v")


def test_food_comes_out_of_the_stores_as_its_option_says():
    state, tmx = _game()
    farm = state.game.farm
    owner = state.game.farm_owner
    before = owner.holds("Wheat")
    trough = _house(tmx, "trough", farm)
    option = next(o for o in farm_menus.farm_options(state, trough) if o.startswith(farm_menus.FILL_PREFIX + "Wheat"))
    farm_menus.do_farm_option(state, trough, option)
    assert owner.holds("Wheat") < before
    assert "from your stores" in state.warnings[-1]
