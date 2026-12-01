"""The farm's ledger window (farm_ledger_window.py): opened from a coop, its columns and figures, closing."""
import datetime

import pygame
import pytest

from src.sim.farm.ledger import EGG_SALES, LAND, SeasonBook, season_name, season_of
from src.ui.helper_modules import farm_menus
from src.ui.helper_modules.farm_ledger_window import (
    BLOCKS, FarmLedgerWindow, columns, figure, open_farm_ledger,
)
from tests.ui.test_farm_menus import _game, _house


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))


def _state():
    state, tmx = _game()
    state.screen = pygame.Surface((1920, 1080))
    state.info_window = None
    state.active_house_menu = None
    state.menu_fade_window, state.menu_fade_timer, state.menu_fade_duration = None, 0.0, 0.3
    return state, tmx


def test_a_coop_offers_the_ledger_and_opens_it():
    state, tmx = _state()
    coop = _house(tmx, "coop_small", state.game.farm)
    assert farm_menus.LEDGER_OPTION in farm_menus.farm_options(state, coop)
    farm_menus.do_farm_option(state, coop, farm_menus.LEDGER_OPTION)
    assert isinstance(state.info_window, FarmLedgerWindow) and state.info_window.house is coop
    trough = _house(tmx, "trough", state.game.farm)
    assert farm_menus.LEDGER_OPTION not in farm_menus.farm_options(state, trough)


def test_the_columns_are_this_season_the_last_the_year_and_all():
    state, _ = _state()
    farm = state.game.farm
    now = season_of(state.date)
    heads = [head for head, _ in columns(state)]
    assert heads[0] == season_name(now) and heads[2] == f"Year {now[0]}"
    assert heads[3] == f"Since {season_name(farm.ledger.first_season())}"
    whole = columns(state)[3][1]
    assert whole.money_in(LAND) == pytest.approx(farm.books[LAND])
    farm.ledger.earlier = SeasonBook(money={EGG_SALES: 2.0})
    assert columns(state)[3][0] == "All Time"
    assert columns(state)[3][1].money_in(EGG_SALES) == pytest.approx(2.0 + farm.books.get(EGG_SALES, 0.0))


def test_figures_as_a_ledger_writes_them():
    assert figure(0.0, True, True) == "-" and figure(0.01, False, False) == "-"
    assert figure(12, False, False) == "12" and figure(1234.56, True, False) == "1,234.6"
    assert figure(2.0, True, True) == "+2.0" and figure(-3.25, True, True) == "-3.2"
    labels = [label for _, rows in BLOCKS for label, *_ in rows]
    assert labels.index("Running profit") < labels.index("Land") < labels.index("Profit")


def test_it_draws_and_done_or_escape_or_a_click_off_close_it():
    state, _ = _state()
    for close in ("done", "escape", "off"):
        open_farm_ledger(state)
        window = state.info_window
        window.draw()
        if close == "done":
            assert window.handle_click(window.button_rect().center)
        elif close == "escape":
            window.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        else:
            assert window.handle_click((window.panel.left - 5, window.panel.top))
        assert state.info_window is None, close


def test_a_click_on_the_sheet_keeps_it_open():
    state, _ = _state()
    open_farm_ledger(state)
    window = state.info_window
    window.draw()
    assert window.handle_click(window.panel.center) and state.info_window is window
    state.date += datetime.timedelta(days=30)                      # seasons later, nothing booked: still draws
    window.draw()
