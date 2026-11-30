"""Goods lying on the map: picked up into the hands while there is room, the rest left lying."""
from types import SimpleNamespace

import pygame
import pytest

from src.config.constants import PACK_SLOTS
from src.models.depot import Depot
from src.models.ground_items import GroundItems
from src.ui.layout_modules import ground_items_view as view
from tests.fakes import START_DATE


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.display.set_mode((1, 1))


@pytest.fixture
def state(monkeypatch):
    import src.ui.transaction_feedback as feedback
    received = []
    monkeypatch.setattr(feedback, "on_goods_received", lambda st, goods: received.append(dict(goods)))
    ground = GroundItems()
    depot = Depot(money=100, fee_rate=0.02, storage_capacity=100, goods=("Wood", "Stone"))
    player = SimpleNamespace(x=0, y=0, width=32, height=52)
    game_map = SimpleNamespace(ground_items=ground, map_player=player, tmx_map=SimpleNamespace(tile_size=32))
    st = SimpleNamespace(game=SimpleNamespace(game_map=game_map, depot=depot), date=START_DATE, warnings=[],
                         received=received)
    st.show_warning = st.warnings.append
    st.show_hint = st.warnings.append
    return st


def test_picking_up_one_item(state):
    item = state.game.game_map.ground_items.drop("Wood", 1, 16, 52)
    assert view.pick_up(state, [item]) == 1
    assert state.game.depot.carried("Wood") == 1 and len(state.game.game_map.ground_items) == 0
    assert state.received == [{"Wood": 1}] and not state.warnings


def test_all_in_reach_as_many_as_fit(state):
    ground = state.game.game_map.ground_items
    state.game.depot.pick_up("Stone", PACK_SLOTS - 2, START_DATE)
    for x in (10, 30, 50):
        ground.drop("Wood", 1, x, 52)
    ground.drop("Wood", 1, 900, 52)                           # far off: not gathered
    items = view.items_in_reach(state)
    assert len(items) == 3
    assert view.pick_up(state, items) == 2
    assert len(ground) == 2 and state.warnings == ["Your hands are full: the rest is left lying."]


def test_full_hands_take_nothing(state):
    state.game.depot.pick_up("Stone", PACK_SLOTS, START_DATE)
    item = state.game.game_map.ground_items.drop("Wood", 1, 16, 52)
    assert view.pick_up(state, [item]) == 0
    assert len(state.game.game_map.ground_items) == 1
    assert state.warnings == ["Your hands are full: put something away at a storage first."]


def test_an_item_lies_turned_its_own_way_over_a_shadow():
    assert view.turn_of(5) == view.turn_of(5) and abs(view.turn_of(5)) <= view.TURN_DEG
    sprite = view.item_sprite("Wood", 5, 22)
    assert sprite is not None and sprite.get_width() >= 22
