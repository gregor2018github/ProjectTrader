"""The cheats: offered in the in-game Menu only in debug mode, an amount typed in and added or
taken away, booked as cheating and written in the ledger."""

import os
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.models.depot import Depot
from src.ui.helper_modules import cheat_window, menu
from src.ui.helper_modules.cheat_window import ADD, CLOSE, REMOVE, CheatWindow
from tests.fakes import FakeGameState


@pytest.fixture
def state(monkeypatch):
    pygame.init()
    screen = pygame.display.set_mode((1920, 1080))
    feedback = []
    monkeypatch.setattr(cheat_window, "on_money_received", lambda gs, a: feedback.append(("received", a)))
    monkeypatch.setattr(cheat_window, "on_money_spent", lambda gs, a: feedback.append(("spent", a)))
    gs = FakeGameState()
    gs.screen = screen
    gs.game = SimpleNamespace(depot=Depot(money=1_000, fee_rate=0.02, storage_capacity=10))
    gs.feedback = feedback
    return gs


def key(k, text=""):
    return pygame.event.Event(pygame.KEYDOWN, key=k, unicode=text, mod=0)


def type_amount(window, digits):
    for d in digits:
        window.handle_key(key(getattr(pygame, f"K_{d}"), d))


@pytest.mark.parametrize("debug", [True, False])
def test_the_menu_offers_cheats_only_in_debug_mode(monkeypatch, debug):
    pygame.init()
    monkeypatch.setattr(menu.settings_store, "get", lambda *a, **k: debug)
    m = menu.Menu(1920, pygame.font.Font(None, 20))
    m.handle_click(m.button_rect.center)              # opens it
    assert (menu.CHEATS_ITEM in m.items) == debug
    assert m.dropdown_rect.height == m.item_height * len(m.items)
    if debug:
        index = m.items.index(menu.CHEATS_ITEM)
        y = m.dropdown_rect.y + index * m.item_height + 5
        assert m.handle_click((m.dropdown_rect.x + 5, y)) == menu.CHEATS_ITEM


def test_a_typed_amount_is_added(state):
    window = CheatWindow(state)
    type_amount(window, "250")
    window.handle_click(window.buttons[ADD].center)
    assert state.game.depot.money == 1_250
    assert state.game.depot.cheat_income == 250
    assert state.events == [("CHEAT", "Cheated 250 coins in")]
    assert state.feedback == [("received", 250)]
    assert window.amount_text == ""


def test_a_typed_amount_is_taken_away(state):
    window = CheatWindow(state)
    type_amount(window, "1500")
    window.handle_click(window.buttons[REMOVE].center)
    assert state.game.depot.money == -500
    assert state.game.depot.cheat_expenditures == 1_500
    assert state.events == [("CHEAT", "Cheated 1,500 coins away")]


def test_enter_adds_and_backspace_deletes(state):
    window = CheatWindow(state)
    type_amount(window, "123")
    window.handle_key(key(pygame.K_BACKSPACE))
    window.handle_key(key(pygame.K_RETURN))
    assert state.game.depot.money == 1_012


def test_only_digits_without_leading_noughts(state):
    window = CheatWindow(state)
    window.handle_key(key(pygame.K_0, "0"))
    window.handle_key(key(pygame.K_a, "a"))
    window.handle_key(key(pygame.K_MINUS, "-"))
    type_amount(window, "7")
    assert window.amount_text == "7"


def test_nothing_happens_without_an_amount(state):
    window = CheatWindow(state)
    window.handle_click(window.buttons[ADD].center)
    assert state.game.depot.money == 1_000 and state.events == []
    assert state.warnings == ["Type an amount first."]


def test_close_escape_and_a_click_outside_close_it(state):
    window = CheatWindow(state)
    assert window.handle_click(window.buttons[CLOSE].center) == "Back"
    assert window.handle_key(key(pygame.K_ESCAPE)) == "Back"
    assert window.handle_click((5, 5)) == "Back"


def test_it_draws(state):
    window = CheatWindow(state)
    type_amount(window, "42")
    window.draw()
