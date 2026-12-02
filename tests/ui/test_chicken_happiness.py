"""A farm chicken's happiness on its sheet: the tabs, the bars and their notes, and petting it from its menu."""
import datetime
import os
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.models.figurines.animals.chicken import HEART_DURATION, PET_CALM_S
from src.models.player_farm import FarmOnMap
from src.sim.farm.farm import Farm
from src.sim.farm.happiness import NAMES, NEEDS, PETTED
from src.ui.helper_modules import chicken_window, farm_menus
from src.ui.helper_modules.chicken_window import ABOUT, HAPPINESS, ChickenWindow
from tests.sim.farm.conftest import START, add_birds, fence_rect, make_config, stock_troughs
from src.sim.farm.owner import Purse


@pytest.fixture
def farm_state(monkeypatch):
    pygame.init()
    screen = pygame.display.set_mode((1920, 1080))
    config = make_config()
    owner = Purse(10_000, {"Wood": 500, "Stone": 100, "Wheat": 50})
    farm = Farm(config, 1, START)
    for plot in ((0, 0), (1, 0), (0, 1), (1, 1)):
        farm.buy_plot(plot, owner)
    fence_rect(farm, owner, 0, 0, 8, 8)
    farm.build("coop_medium", (1, 1), owner, START)
    farm.build("trough", (5, 1), owner, START)
    farm.build("trough", (5, 3), owner, START)
    farm.update(START + datetime.timedelta(days=1), owner)
    add_birds(farm, owner, hens=5)
    stock_troughs(farm, owner)
    now = farm.clock
    tmx = SimpleNamespace(tile_size=32, houses=[], farm_chickens=[])
    on_map = FarmOnMap(farm, tmx)
    on_map.sync(now)
    state = SimpleNamespace(screen=screen, date=now, info_window=None, active_house_menu=None,
                            menu_fade_window=None, menu_fade_timer=0, menu_fade_duration=0.2)
    state.game = SimpleNamespace(farm=farm, farm_map=on_map)
    monkeypatch.setattr(chicken_window, "_close_dialog", lambda gs: setattr(gs, "info_window", None))
    return state, tmx.farm_chickens[0]


def _open(state, chicken):
    window = ChickenWindow(state.screen, state, chicken)
    state.info_window = window
    return window


def _on_screen(window, rect):
    return rect.move(window.panel.topleft).center


def test_a_farm_birds_sheet_has_a_happiness_tab_and_the_about_page_names_it(farm_state):
    state, chicken = farm_state
    window = _open(state, chicken)
    assert window.farm_bird and set(window.tabs) == {ABOUT, HAPPINESS} and window.page == ABOUT
    assert "Happiness" in dict(window.lines)
    window.draw()
    assert window.handle_click(_on_screen(window, window.tabs[HAPPINESS]))
    assert window.page == HAPPINESS and state.info_window is window
    window.draw()
    window.handle_click(_on_screen(window, window.tabs[ABOUT]))
    assert window.page == ABOUT


def test_a_click_on_the_sheet_keeps_it_and_one_off_it_puts_it_away(farm_state):
    state, chicken = farm_state
    window = _open(state, chicken)
    window.handle_click(window.panel.center)
    assert state.info_window is window
    window.handle_click((5, 5))
    assert state.info_window is None


def test_every_factor_has_a_bar_and_hovering_it_tells_why(farm_state):
    state, chicken = farm_state
    window = _open(state, chicken)
    window.show_page(HAPPINESS)
    headings = [heading for _, heading, _ in window.hot]
    assert headings[0] == "Happiness"
    assert [NAMES[key] for key in NEEDS] == headings[1:6]
    assert NAMES[PETTED] in headings
    variety = next(rect for rect, heading, _ in window.hot if heading == NAMES["variety"])
    heading, words = window.hovered(_on_screen(window, variety))
    assert heading == "Food variety" and "Wheat" in words and "Counts for up to 11 %" in words
    assert window.hovered((5, 5)) is None
    window.show_page(ABOUT)
    assert window.hovered(_on_screen(window, variety)) is None           # only the happiness page has notes


def test_petting_a_farm_chicken_from_its_menu_shows_a_heart_and_lifts_its_happiness(farm_state):
    state, chicken = farm_state
    farm = state.game.farm
    assert farm_menus.PET_OPTION in farm_menus.chicken_options(state, chicken)
    before = farm.happiness_of(chicken.bird_id, state.date).factor(PETTED).effect
    farm_menus.pet(state, chicken)
    assert farm.birds[chicken.bird_id].petted == state.date
    assert farm.happiness_of(chicken.bird_id, state.date).factor(PETTED).effect > before
    assert chicken.heart_age == 0.0 and chicken.calm_s == PET_CALM_S
    chicken.update(0.1, player_feet=chicken.feet)          # standing still for it, not running off
    assert not chicken.fleeing and chicken.state == "idle"
    chicken.update(HEART_DURATION)
    assert chicken.heart_age is None


def test_the_happiness_page_is_looked_at_again_as_the_hours_pass(farm_state):
    state, chicken = farm_state
    window = _open(state, chicken)
    window.show_page(HAPPINESS)
    first = window.pages[HAPPINESS]
    window.draw()
    assert window.pages[HAPPINESS] is first
    state.game.farm.pet(chicken.bird_id, state.date)
    state.date += datetime.timedelta(hours=1)
    window.draw()
    assert window.pages[HAPPINESS] is not first
    assert window.happiness.factor(PETTED).effect > 0


# NAMING ONE'S OWN BIRDS

def _type(window, text):
    window.handle_event(pygame.event.Event(pygame.TEXTINPUT, text=text))


def _key(window, key):
    window.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=""))


def test_a_click_on_the_title_names_the_bird_and_its_bubble_and_sheet_say_so(farm_state):
    state, chicken = farm_state
    window = _open(state, chicken)
    assert window.renamable and window.heading() == window.title and chicken.display_name == "Chicken"
    window.handle_click(_on_screen(window, window.title_rect()))
    assert window.editing == "" and window.takes_text
    _type(window, " Henrietta the Brave")                 # trimmed on naming
    window.draw()
    _key(window, pygame.K_RETURN)
    assert window.editing is None and not window.takes_text
    bird = state.game.farm.birds[chicken.bird_id]
    assert bird.name == "Henrietta the Brave" and chicken.display_name == "Henrietta the Brave"
    assert window.heading() == "Henrietta the Brave"
    assert window.lines[0] == ("Stage", chicken.hen.stage(state.date))
    assert state.info_window is window                     # Enter names it, it does not close the sheet


def test_escape_leaves_the_name_and_an_empty_name_takes_it_away(farm_state):
    state, chicken = farm_state
    bird = state.game.farm.birds[chicken.bird_id]
    state.game.farm.rename(chicken.bird_id, "Pip")
    window = _open(state, chicken)
    window.start_naming()
    assert window.editing == "Pip"
    _key(window, pygame.K_BACKSPACE)
    _key(window, pygame.K_ESCAPE)
    assert bird.name == "Pip" and state.info_window is window       # Escape while typing keeps the sheet open
    window.start_naming()
    for _ in range(3):
        _key(window, pygame.K_BACKSPACE)
    window.handle_click(window.panel.center)                         # a click elsewhere keeps what was typed
    assert bird.name == "" and window.heading() == window.title


def test_a_name_is_kept_short_and_saved_with_the_bird(farm_state):
    state, chicken = farm_state
    farm = state.game.farm
    farm.rename(chicken.bird_id, "x" * 50)
    from src.sim.farm.farm import BIRD_NAME_LENGTH
    assert farm.birds[chicken.bird_id].name == "x" * BIRD_NAME_LENGTH
    loaded = Farm.from_dict(farm.to_dict(), farm.config, 1, state.date)
    assert loaded.birds[chicken.bird_id].name == "x" * BIRD_NAME_LENGTH


def test_edrics_hens_cannot_be_named(farm_state):
    from src.models.chickens import draw_flock
    state, farm_chicken = farm_state
    hen = draw_flock(1, state.date)[0]
    chicken = SimpleNamespace(hen=hen, poses=farm_chicken.poses)
    window = ChickenWindow(state.screen, state, chicken)
    assert not window.renamable
    window.start_naming()
    assert window.editing is None
