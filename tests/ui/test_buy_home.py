"""Buying a house to live in from its menu: "Buy This House" while it is for sale, the dialog
at today's price, the deed to sign (home_deed.py), and "Rest" (no "Knock") once it is the player's."""
import os
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.models.institutions.home import Home
from src.ui.helper_modules import house_click_menu
from src.ui.helper_modules.buy_building_dialog import BuyBuildingDialog
from src.ui.helper_modules.home_deed import HomeDeedView, open_home_deed
from src.ui.helper_modules.house_click_menu import BUY_HOME_OPTION
from tests.fakes import START_DATE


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
    game = SimpleNamespace(depot=depot, sim=None, sounds={}, player=SimpleNamespace(name="Tideman Rike"),
                           merchant_rank=SimpleNamespace(has_unlocked=lambda unlock: rank_allows))
    state = SimpleNamespace(screen=pygame.Surface((1920, 1080)), info_window=None, active_house_menu=None,
                            menu_fade_window=None, menu_fade_timer=0, menu_fade_duration=0.2, game=game,
                            font=pygame.font.SysFont("arial", 20), date=START_DATE, hints=hints, bought=bought,
                            time_level=3, previous_time_level=3, contract_acquisition=None)
    state.show_warning = state.show_hint = hints.append
    game.state = state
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


def test_the_dialog_lays_out_the_deed_and_stamping_it_buys_the_house():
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
    deed = state.contract_acquisition
    assert isinstance(deed, HomeDeedView) and state.time_level == 1      # the game waits
    assert deed.price == 900 and not state.bought and not home.is_owned  # nothing bought until stamped
    assert any("Tideman Rike" in line for line in deed.raw_text)
    deed._finalize_contract()                                           # stamped
    deed._finalize_contract()                                           # never twice
    assert state.bought == [900] and home.is_owned


def test_tearing_up_the_deed_buys_nothing():
    state = _state()
    home = _home()
    open_home_deed(state, home, 905)
    state.contract_acquisition.is_denied = True                        # torn up: never finalized
    assert not state.bought and not home.is_owned


def test_without_the_money_or_the_rank_nothing_is_bought():
    for state in (_state(money=10), _state(rank_allows=False)):
        dialog = BuyBuildingDialog(state.screen, state, _home())
        dialog.draw()
        dialog.handle_click(dialog.buy_btn.center)
        assert not state.bought and state.hints


# -- the note on the price ----------------------------------------------------

def _quote(**changes):
    from src.models.home_price import HomeQuote, MaterialPrice
    values = dict(base=900.0, materials=1.12, housing=1.16,
                  material_prices=(MaterialPrice("Wood", 1.61, 1.0), MaterialPrice("Stone", 1.89, 2.0)),
                  people_now=336, people_then=311, growth_days=28)
    values.update(changes)
    return HomeQuote(**values)


def test_the_question_mark_opens_the_note_and_any_click_closes_it():
    state = _state()
    dialog = BuyBuildingDialog(state.screen, state, _home())
    dialog.draw()
    assert dialog.panel.contains(dialog.info_rect()) and not dialog.explaining
    dialog.handle_click(dialog.info_rect().center)
    assert dialog.explaining and state.info_window is None   # nothing else happened
    dialog.draw()
    dialog.handle_click(dialog.buy_btn.center)                # this click only closes the note
    assert not dialog.explaining and state.contract_acquisition is None and not state.bought
    dialog.handle_click(dialog.info_rect().center)
    dialog.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    assert not dialog.explaining


def test_the_note_sits_beside_the_dialog_on_the_screen():
    state = _state()
    dialog = BuyBuildingDialog(state.screen, state, _home())
    note = dialog.note_rect(400)
    assert not note.colliderect(dialog.panel) and state.screen.get_rect().contains(note)


def test_the_note_tells_each_part_of_the_price():
    from src.ui.helper_modules.buy_building_dialog import explanation_lines
    text = " ".join(line for line, _ in explanation_lines(_quote()))
    assert "900 gold" in text and "+12%" in text and "+16%" in text
    assert "Wood 1.61" in text and "usually 1.00" in text
    assert "336 people" in text and "311 a year ago" in text and "growing" in text
    assert "Held at" not in text
    assert text.rstrip().endswith(f"{_quote().price:,} gold")


def test_the_note_says_when_the_price_is_held_at_its_floor_or_the_town_shrinks():
    from src.ui.helper_modules.buy_building_dialog import explanation_lines
    text = " ".join(line for line, _ in explanation_lines(_quote(materials=0.8, housing=0.8, people_now=290)))
    assert "shrinking" in text and "Held at its lowest price" in text and "576 gold" in text
    text = " ".join(line for line, _ in explanation_lines(_quote(material_prices=(), people_now=None,
                                                                 people_then=None, growth_days=0)))
    assert "No market prices yet" in text and "Too early" in text
