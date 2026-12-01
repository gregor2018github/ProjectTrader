"""The pen's sheet (pen_window.py): opened from a coop, its bars, lines and note, and its buttons."""
import datetime

import pygame
import pytest

from src.ui.helper_modules import farm_menus
from src.ui.helper_modules.farm_ledger_window import FarmLedgerWindow
from src.ui.helper_modules.pen_window import (
    LOW_DAYS, SCALE_DAYS, PenWindow, bar_share, days_words, open_pen_window, pen_lines, pen_note,
)
from tests.sim.farm.conftest import add_birds
from tests.ui.test_farm_ledger_window import _state
from tests.ui.test_farm_menus import _house


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))


def _with_birds(hens=4, days=0.0, water=True, food=True):
    """The menus' little farm with `hens` in its pen, its trough given water or food, run on `days`."""
    state, tmx = _state()
    farm = state.game.farm
    owner = state.game.farm_owner
    owner.goods["Wheat"] = 50
    add_birds(farm, owner, hens=hens, tile=(3, 2))
    trough = farm.layout.of_kind("trough")[0].id
    if water:
        farm.pour_water(trough, 20)
    elif food:
        farm.fill_food(trough, "Wheat", owner)
    if days:
        state.date += datetime.timedelta(days=days)
        farm.update(state.date, owner)
    coop = _house(tmx, "coop_small", farm)
    return state, coop, farm.layout.pens().pens()[0]


def test_a_coops_look_at_the_pen_opens_the_sheet():
    state, coop, _ = _with_birds()
    farm_menus.do_farm_option(state, coop, farm_menus.PEN_OPTION)
    assert isinstance(state.info_window, PenWindow) and state.info_window.house is coop


def test_the_bars_by_the_days_left():
    assert bar_share(None) == 0.0 and bar_share(0.0) == 0.0
    assert bar_share(SCALE_DAYS / 2) == pytest.approx(0.5) and bar_share(SCALE_DAYS * 3) == 1.0
    assert days_words(None) == "no birds to feed" and days_words(0.0) == "none left"
    assert days_words(LOW_DAYS / 2) == "12 hours left" and days_words(2.54) == "2.5 days left"


def test_the_lines_tell_the_coops_eggs_and_birds():
    state, coop, region = _with_birds(hens=4)
    lines = dict(pen_lines(state.game, region, state.date))
    assert lines["Coops"] == "8 places, room for 4 more"
    assert lines["Eggs"] == "0 eggs lying"
    assert lines["How they are"] == "4 fine"
    assert lines["Your bucket"] == "Empty"
    crowded, _, region = _with_birds(hens=10)
    assert dict(pen_lines(crowded.game, region, crowded.date))["Coops"] == "8 places, 2 sleep outside"


def test_the_note_names_the_worst_first():
    state, _, region = _with_birds(hens=10, water=True)
    farm, owner = state.game.farm, state.game.farm_owner
    assert pen_note(state.game, region, state.date).startswith("No food left")
    assert farm.build("trough", (1, 3), owner, state.date).ok                 # a second trough, for the food
    assert farm.fill_food(farm.layout.of_kind("trough")[1].id, "Wheat", owner).ok
    region = farm.layout.pens().pens()[0]                                    # the pens are made anew on a build
    assert pen_note(state.game, region, state.date).startswith("2 birds sleep outside")
    calm, _, region = _with_birds(hens=0)
    assert pen_note(calm.game, region, calm.date) == ""


def test_it_draws_and_collect_ledger_and_done_do_their_work():
    state, coop, _ = _with_birds(hens=6, days=3)
    open_pen_window(state, coop)
    window = state.info_window
    window.draw()
    farm = state.game.farm
    lying = sum(1 for e in farm.eggs if not e.brooded)
    assert lying > 0 and window.handle_click(window.button_rect("collect").center)
    assert sum(1 for e in farm.eggs if not e.brooded) == 0 and "gathered" in window.answer
    window.draw()
    assert window.handle_click(window.button_rect("collect").center)
    assert window.answer == "There are no eggs lying in the pen." and state.info_window is window
    assert window.handle_click(window.button_rect("ledger").center)
    assert isinstance(state.info_window, FarmLedgerWindow)
    open_pen_window(state, coop)
    window = state.info_window
    window.draw()
    assert window.handle_click(window.button_rect("done").center) and state.info_window is None


def test_escape_or_a_click_off_puts_it_away():
    state, coop, _ = _with_birds()
    for close in ("escape", "off"):
        open_pen_window(state, coop)
        window = state.info_window
        window.draw()
        if close == "escape":
            window.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
        else:
            window.handle_click((window.panel.left - 5, window.panel.top))
        assert state.info_window is None


def test_a_coop_in_no_pen_says_so_and_offers_nothing(monkeypatch):
    state, coop, _ = _with_birds()
    open_pen_window(state, coop)
    window = state.info_window
    monkeypatch.setattr(state.game.farm_map, "pen_of_house", lambda house: None)
    window.draw()
    assert window.button_rect("collect") is None
    assert window.handle_click(window.button_rect("done").center) and state.info_window is None
