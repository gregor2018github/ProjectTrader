"""Using the church (ui/helper_modules/interior_menus.py, docs/interior_church.md C3): the alms chest and the
dole table open the church's donation and feast menus, the pricket stand lights a candle for a coin, the
ledger stones are read, the bell rope rings the bell once a day by day, and the rest say what they are;
the window a ledger stone opens (gravestone_window.py's `ledger` design); the church drawn with its candles."""
import datetime
from types import SimpleNamespace

import pygame
import pytest

from src.models.interior.interior_map import interior_named
from src.models.interior.room_state import RoomStates
from src.models.interior.votives import VOTIVE_COST, VOTIVE_HOURS, candles_now
from src.ui.helper_modules import interior_menus as menus
from src.ui.helper_modules.gravestone_window import GravestoneWindow
from tests.fakes import FakeGameState

SUMMER_NOON = datetime.datetime(1500, 1, 10, 12, 0)
SUMMER_NIGHT = datetime.datetime(1500, 1, 10, 23, 0)


@pytest.fixture(autouse=True)
def display():
    pygame.init()
    pygame.display.set_mode((1, 1))


class Depot:
    def __init__(self, money):
        self.money = money
        self.donations = []

    def book_donation(self, amount, category="Church Donations"):
        if amount > self.money:
            return False
        self.money -= amount
        self.donations.append((amount, category))
        return True


@pytest.fixture
def church_state():
    church = interior_named("church")
    opened = []
    building = SimpleNamespace(interior="church", open_donation_menu=lambda gs, pos: opened.append("money"),
                               open_feast_menu=lambda gs: opened.append("goods"))
    rang = []
    game_map = SimpleNamespace(interior=church, inside=True, tmx_map=SimpleNamespace(houses=[building]),
                               map_player=SimpleNamespace())
    game = SimpleNamespace(game_map=game_map, rooms=RoomStates(), depot=Depot(5),
                           merchant_rank=SimpleNamespace(record_gift=lambda amount: 0.01),
                           ring_church_bell=lambda: rang.append(True), play_sound=lambda name, volume=1.0: None)
    state = FakeGameState()
    state.game = game
    state.date = SUMMER_NOON
    state.screen = pygame.Surface((1920, 1080))
    state.info_window = None
    state.active_house_menu = None
    state.events = []
    state.coin_popups = []
    state.log_event = lambda kind, text: state.events.append((kind, text))
    return state, church, opened, rang


def usables_of(church, kind):
    return [u for u in menus.usables(church) if u.kind == kind]


def options(state, usable):
    return dict(menus.options_for(state, usable))


def test_the_church_offers_its_uses_and_names_its_dead():
    church = interior_named("church")
    kinds = {u.kind for u in menus.usables(church)}
    assert {"alms", "dole", "votive", "read", "bell", "door", "look"} <= kinds
    names = sorted(u.name for u in usables_of(church, "read"))
    assert names == ["Bartholomew the Salter", "Father Osbert", "Gilbert Penny", "Walter Gorge"]


def test_the_alms_chest_and_dole_table_open_the_churchs_menus(church_state):
    state, church, opened, _ = church_state
    options(state, usables_of(church, "alms")[0])[menus.DONATE_MONEY]()
    options(state, usables_of(church, "dole")[0])[menus.DONATE_GOODS]()
    assert opened == ["money", "goods"]


def test_a_candle_is_lit_for_a_coin_on_a_free_spike(church_state):
    state, church, _, _ = church_state
    stand = usables_of(church, "votive")[0]
    label, light = menus.options_for(state, stand)[0]
    assert label.startswith(menus.LIGHT_CANDLE) and str(VOTIVE_COST) in label
    places = len(stand.target.votives)
    before = candles_now({}, state.date, places, seed="church")
    light()
    assert state.game.depot.donations == [(VOTIVE_COST, "Church Donations")]
    mine = state.game.rooms.votives("church", state.date)
    place, out = next(iter(mine.items()))
    assert place not in before, "on a spike the townsfolk's candles leave free"
    assert out == state.date + datetime.timedelta(hours=VOTIVE_HOURS)
    assert state.warnings[-1] == menus.CANDLE_LIT


def test_no_candle_without_a_coin_or_a_free_spike(church_state):
    state, church, _, _ = church_state
    stand = usables_of(church, "votive")[0].target
    state.game.depot.money = 0
    assert not menus.light_candle(state, stand) and state.warnings[-1] == menus.NO_COIN
    state.game.depot.money = 100
    for place in range(len(stand.votives)):
        state.game.rooms.light_votive("church", place, state.date + datetime.timedelta(hours=5))
    assert not menus.light_candle(state, stand) and state.warnings[-1] == menus.NO_SPIKE
    assert state.game.depot.donations == []


def test_the_bell_rings_once_a_day_and_not_at_night(church_state):
    state, church, _, rang = church_state
    rope = usables_of(church, "bell")[0]
    ring = options(state, rope)[menus.RING_BELL]
    ring()
    assert rang == [True]
    ring()
    assert rang == [True] and state.warnings[-1] == menus.BELL_RUNG
    state.date = SUMMER_NIGHT
    assert not menus.ring_bell(state) and state.warnings[-1] == menus.BELL_AT_NIGHT
    state.date = SUMMER_NOON + datetime.timedelta(days=1)
    assert menus.ring_bell(state) and rang == [True, True], "the next day again"


def test_a_ledger_stone_is_read(church_state):
    state, church, _, _ = church_state
    penny = next(u for u in usables_of(church, "read") if u.name == "Gilbert Penny")
    options(state, penny)[menus.READ]()
    window = state.info_window
    assert isinstance(window, GravestoneWindow) and window.design == "ledger_brass"
    carved = " ".join(window.carved_text())
    assert "GILBERT" in carved and "HIC IACET" in carved
    stone = window.built
    for rect in stone.text_rects:
        assert stone.mask.get_at(rect.center), "carved on the stone"
    salter = next(u for u in usables_of(church, "read") if u.name == "Bartholomew the Salter")
    options(state, salter)[menus.READ]()
    assert state.info_window.design == "ledger"


def test_what_is_only_looked_at_says_so_from_anywhere(church_state):
    state, church, _, _ = church_state
    font = next(u for u in usables_of(church, "look") if u.name == "Font")
    assert menus.show_menu(state, font, (10, 10))
    assert state.warnings[-1] == font.target.says and "christened" in font.target.says
    assert state.info_window is None
