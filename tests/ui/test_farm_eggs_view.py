"""The eggs lying in the farm's pens: drawn, found under the mouse, picked up into the hands by the dozen."""
from types import SimpleNamespace

import pygame
import pytest

from src.config.constants import PACK_SLOTS
from src.models.depot import Depot
from src.models.player_farm import DepotOwner
from src.sim.farm.eggs import Egg
from src.sim.farm.owner import Purse
from src.ui.layout_modules import farm_eggs_view as view
from tests.fakes import START_DATE
from tests.sim.farm.conftest import make_config, penned_farm


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))


@pytest.fixture
def state(monkeypatch):
    import src.ui.transaction_feedback as feedback
    received = []
    monkeypatch.setattr(feedback, "on_goods_received", lambda st, goods: received.append(dict(goods)))
    config = make_config()
    farm = penned_farm(config, Purse(10_000, {"Wood": 1_000, "Stone": 200}))
    depot = Depot(money=100, fee_rate=0.02, storage_capacity=100, goods=("Wood", "Eggs"))
    player = SimpleNamespace(x=3 * 32, y=4 * 32, width=32, height=52)
    game_map = SimpleNamespace(map_player=player, tmx_map=SimpleNamespace(tile_size=32))
    game = SimpleNamespace(game_map=game_map, depot=depot, farm=farm, goods=[], play_sound=lambda name: None,
                           state=SimpleNamespace(date=START_DATE))
    game.farm_owner = DepotOwner(game)
    game_map.farm_source = lambda: game.farm
    st = SimpleNamespace(game=game, date=START_DATE, hints=[], received=received, coin_popups=[],
                         screen=pygame.display.get_surface())
    st.show_hint = st.hints.append
    return st


def _lay(state, count, mother=1):
    farm = state.game.farm
    for _ in range(count):
        farm.eggs.append(Egg(farm.clock, (3, 5), mother))
    return farm.lying_eggs()


def test_an_egg_sprite_is_small_and_painted(state):
    sprite = view.egg_sprite(0, 8)
    w, h = sprite.get_size()
    assert w <= 12 and h > w
    assert sprite.get_at((w // 2, h // 2)).a > 240
    assert view.egg_sprite(0, 8) is sprite                                       # kept once made


def test_each_egg_is_seen_on_the_map_at_its_spot(state):
    eggs = _lay(state, 3)
    views = view.map_eggs(state.game.game_map)
    assert [v.egg for v in views] == eggs
    assert views[0].world_pos == (eggs[0].spot[0] * 32, eggs[0].spot[1] * 32)
    assert view.map_eggs(state.game.game_map)[0] is views[0]                    # the same from frame to frame


def test_picking_one_up_puts_it_loose_in_the_hands(state):
    egg = _lay(state, 1)[0]
    assert view.pick_up(state, [egg]) == 1
    assert state.game.depot.loose_eggs() == 1 and state.game.farm.lying_eggs() == []
    assert len(state.coin_popups) == 1 and "1 loose egg" in state.hints[-1] and not state.received


def test_a_dozen_picked_up_becomes_a_unit_of_eggs_in_that_hand(state):
    eggs = _lay(state, 14)
    assert view.pick_up(state, eggs) == 14
    depot = state.game.depot
    assert depot.carried("Eggs") == 1 and depot.loose_eggs() == 2 and len(state.game.farm.basket) == 2
    assert state.received == [{"Eggs": 1}]
    assert sum(1 for s in depot.pack_slots if s["good"] is not None) == 2


def test_with_full_hands_the_rest_is_left_lying(state):
    depot = state.game.depot
    assert depot.pick_up("Wood", PACK_SLOTS, None)
    eggs = _lay(state, 2)
    assert view.pick_up(state, eggs) == 0
    assert len(state.game.farm.lying_eggs()) == 2 and "hands are full" in state.hints[-1]


def test_pick_up_all_gathers_only_the_eggs_in_reach(state):
    farm = state.game.farm
    near = Egg(farm.clock, (3, 5), 1, spot=(3.5, 5.6))
    far = Egg(farm.clock, (3, 5), 1, spot=(7.5, 0.5))
    farm.eggs += [near, far]
    assert view.eggs_in_reach(state) == [near]
