"""Buying a house to live in from its menu: "Buy This House" while it is for sale, the dialog
at today's price, and "Rest" (no "Knock") once it is the player's."""
import os
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.models.institutions.home import Home
from src.ui.helper_modules import house_click_menu
from src.ui.helper_modules.buy_building_dialog import BuyBuildingDialog
from src.ui.helper_modules.house_click_menu import BUY_HOME_OPTION


@pytest.fixture(autouse=True)
def _pygame(monkeypatch):
    pygame.init()
    pygame.display.set_mode((1, 1))
    monkeypatch.setattr(house_click_menu.settings_store, "get", lambda *a, **k: False)
    yield


def _home(owned: bool = False) -> Home:
    home = Home.__new__(Home)
    home.tmx_id, home.buy_price, home.buy_unlock, home.is_owned = 760, 900, "buy_buildings", owned
    home.name, home.display_name = "House_22", "Farmhouse"
    home.epitaph = home.tavern_class = home.fishing_spot = ""
    home.doors = []
    return home


def _state(money: float = 2000.0, rank_allows: bool = True):
    hints = []
    bought = []

    def buy_home(home, price, game_state):
        bought.append(price)
        home.is_owned = True
        return True

    depot = SimpleNamespace(money=money, buy_home=buy_home)
    game = SimpleNamespace(depot=depot, sim=None,
                           merchant_rank=SimpleNamespace(has_unlocked=lambda unlock: rank_allows))
    state = SimpleNamespace(screen=pygame.Surface((1920, 1080)), info_window=None, active_house_menu=None,
                            menu_fade_window=None, menu_fade_timer=0, menu_fade_duration=0.2, game=game,
                            font=pygame.font.SysFont("arial", 20), date=None, hints=hints, bought=bought)
    state.show_warning = state.show_hint = hints.append
    return state


def test_a_house_for_sale_offers_to_buy_it_and_no_knock():
    state = _state()
    house_click_menu.show_house_menu(state, _home(), (100, 100))
    assert BUY_HOME_OPTION in state.info_window.options
    assert "Knock" not in state.info_window.options and "Rest" not in state.info_window.options


def test_once_owned_it_offers_rest_and_is_not_for_sale():
    state = _state()
    house_click_menu.show_house_menu(state, _home(owned=True), (100, 100))
    assert "Rest" in state.info_window.options
    assert BUY_HOME_OPTION not in state.info_window.options and "Knock" not in state.info_window.options


def test_the_dialog_buys_it_at_todays_price():
    state = _state()
    home = _home()
    house_click_menu.show_house_menu(state, home, (100, 100))
    state.info_window.callback(BUY_HOME_OPTION)
    dialog = state.info_window
    assert isinstance(dialog, BuyBuildingDialog) and dialog.is_home
    assert dialog.price() == 900                         # no simulation: its base price
    assert any("900" in text for text, _ in dialog.lines())
    dialog.draw()
    dialog.draw(0.5)
    dialog.handle_click(dialog.buy_btn.center)
    assert state.bought == [900] and home.is_owned


def test_without_the_money_or_the_rank_nothing_is_bought():
    for state in (_state(money=10), _state(rank_allows=False)):
        dialog = BuyBuildingDialog(state.screen, state, _home())
        dialog.draw()
        dialog.handle_click(dialog.buy_btn.center)
        assert not state.bought and state.hints
