"""Chickens bought or picked up go into the hands; with the hands full the player is asked whether to put them
in a storage or call it off. Each carried chicken shows its own picture in the inventory."""
import datetime
from types import SimpleNamespace

import pygame
import pytest

from src.config.constants import PACK_SLOTS, SLOT_SIZE, STARTING_STORAGE_SLOTS
from src.models.depot import START, Depot
from src.models.player_farm import FarmOnMap
from src.sim.farm.farm import Farm
from src.sim.farm.owner import Purse
from src.ui.helper_modules import chicken_carrying, farm_menus
from src.ui.helper_modules.chicken_carrying import CANCEL_OPTION, STORE_OPTION, ChoiceWindow, bird_icon
from tests.fakes import START_DATE
from tests.sim.farm.conftest import fence_rect, make_config


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    monkeypatch.setattr(farm_menus, "on_money_spent", lambda *args: None)


def _state():
    config = make_config()
    owner = Purse(1_000, {"Wood": 200, "Stone": 50})
    farm = Farm(config, 1, START_DATE)
    for plot in ((0, 0), (1, 0)):
        farm.buy_plot(plot, owner)
    fence_rect(farm, owner, 0, 0, 8, 4, now=START_DATE)
    later = START_DATE + datetime.timedelta(days=3)
    farm.update(later, owner)
    tmx = SimpleNamespace(tile_size=32, houses=[], farm_chickens=[])
    on_map = FarmOnMap(farm, tmx)
    depot = Depot(money=0, fee_rate=0.02, storage_capacity=SLOT_SIZE * STARTING_STORAGE_SLOTS, goods=["Wood"])
    game = SimpleNamespace(farm=farm, farm_owner=owner, farm_map=on_map, depot=depot,
                           game_map=SimpleNamespace(tmx_map=tmx))
    state = SimpleNamespace(game=game, date=later, warnings=[], info_window=None, active_house_menu=None,
                            screen=pygame.Surface((1920, 1080)), font=pygame.font.SysFont("arial", 16))
    state.show_warning = state.warnings.append
    state.show_hint = state.warnings.append
    game.state = state
    return state


def _buy_hen(state):
    return farm_menus.do_farmer_option(state, farm_menus.BUY_HEN_OPTION)


def test_a_bought_hen_is_carried_in_the_hands():
    state = _state()
    _buy_hen(state)
    farm, depot = state.game.farm, state.game.depot
    assert len(farm.crate) == 1 and depot.carried_birds() == farm.crate
    assert state.info_window is None
    assert farm_menus.SELL_BIRDS_OPTION in farm_menus.farmer_options(state)
    assert farm_menus.player_options(state) == [farm_menus.RELEASE_OPTION]


def test_more_than_the_old_crate_fit_while_hands_are_free():
    state = _state()
    for _ in range(PACK_SLOTS):
        _buy_hen(state)
    assert len(state.game.depot.carried_birds()) == PACK_SLOTS


def _with_hands_full(state):
    depot = state.game.depot
    for i in range(PACK_SLOTS):
        depot.carry_bird(900 + i)


def test_with_the_hands_full_the_player_is_asked_first():
    state = _state()
    _with_hands_full(state)
    money = state.game.farm_owner.money
    _buy_hen(state)
    window = state.info_window
    assert isinstance(window, ChoiceWindow) and window.options == [STORE_OPTION, CANCEL_OPTION]
    assert state.game.farm.crate == [] and state.game.farm_owner.money == money     # nothing bought yet
    window._choose(STORE_OPTION)
    farm = state.game.farm
    assert state.info_window is None and len(farm.crate) == 1
    assert state.game.depot.bird_places()[farm.crate[0]] == START
    assert state.game.farm_owner.money < money
    # Only what is in the hands can be let out or sold back
    assert farm.crate[0] not in state.game.depot.carried_birds()


def test_calling_it_off_buys_nothing():
    state = _state()
    _with_hands_full(state)
    money = state.game.farm_owner.money
    _buy_hen(state)
    state.info_window.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    assert state.info_window is None
    assert state.game.farm.crate == [] and state.game.farm_owner.money == money


def test_with_no_room_anywhere_nothing_is_bought():
    state = _state()
    _with_hands_full(state)
    depot = state.game.depot
    for index in range(len(depot.starting_slots)):
        depot.set_slot_reservation(START, index, "Wood")
    _buy_hen(state)
    assert state.info_window is None and state.game.farm.crate == []
    assert "no free slot" in state.warnings[-1]


def test_let_out_and_picked_up_again():
    state = _state()
    _buy_hen(state)
    game = state.game
    bird_id = game.farm.crate[0]
    game.farm.release((2, 2), state.date, [bird_id])
    game.depot.remove_bird(bird_id)
    assert game.depot.carried_birds() == []
    farm_menus.pick_up(state, SimpleNamespace(bird_id=bird_id))
    assert game.farm.crate == [bird_id] and game.depot.carried_birds() == [bird_id]


def test_each_carried_chicken_shows_its_own_picture():
    state = _state()
    _buy_hen(state)
    _buy_hen(state)
    first, second = state.game.farm.crate
    icon = bird_icon(state.game, first, 44)
    assert icon is not None and max(icon.get_size()) <= 44 and icon.get_bounding_rect().width > 10
    looks = [state.game.farm.birds[b].genome.look for b in (first, second)]
    if looks[0] != looks[1]:
        a, b = icon, bird_icon(state.game, second, 44)
        assert pygame.image.tobytes(a, "RGBA") != pygame.image.tobytes(b, "RGBA") or a.get_size() != b.get_size()
    assert chicken_carrying.bird_name(state.game, first) in ("Hen", "Young hen", "Old hen", "Chick")
    assert bird_icon(state.game, 12345, 44) is None
