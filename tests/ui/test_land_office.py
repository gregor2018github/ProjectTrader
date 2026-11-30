"""The land office: the sketch of where the town sells land, its sites, and choosing one opening the land mode."""
from types import SimpleNamespace

import pygame
import pytest

from src.sim.farm.farm import Farm
from src.sim.farm.owner import Purse
from src.ui.helper_modules import land_office
from src.ui.helper_modules.farm_build_mode import FarmBuildMode
from src.ui.helper_modules.land_office import (
    LandOfficeWindow, build_sketch, generalise, land_sites, open_land_office, town_tiles,
)
from tests.fakes import START_DATE
from tests.sim.farm.conftest import make_config


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))


def _state(plots=()):
    farm = Farm(make_config(), 1, START_DATE)
    owner = Purse(1_000)
    for plot in plots:
        farm.buy_plot(plot, owner)
    game = SimpleNamespace(farm=farm, farm_owner=owner)
    state = SimpleNamespace(game=game, date=START_DATE, warnings=[], screen=pygame.Surface((1920, 1080)),
                            left_side_mode="market", right_side_mode="depot", info_window=None,
                            active_house_menu="town hall", farm_build=None, menu_fade_window=None,
                            menu_fade_timer=0, menu_fade_duration=0.2)
    state.show_warning = state.warnings.append
    state.show_hint = state.warnings.append
    game.state = state
    return state


def test_the_farms_land_is_the_one_site_and_says_what_is_for_sale():
    state = _state(plots=[(0, 0), (0, 1)])
    sites = land_sites(state.game)
    assert [s.key for s in sites] == ["west"]
    site = sites[0]
    assert site.plots_total() == sum(1 for _ in state.game.farm.land.plots())
    assert site.plots_owned() == 2
    assert site.rect_tiles() == state.game.farm.land.grid_rect_tiles()
    assert land_sites(SimpleNamespace()) == []


def test_the_town_halls_option_opens_the_sheet_and_its_button_opens_the_land_mode_over_the_map():
    state = _state()
    open_land_office(state)
    window = state.info_window
    assert isinstance(window, LandOfficeWindow) and state.active_house_menu is None
    assert window.sketch is None                      # no map in the test: the sheet still works
    window.handle_click(window.button_rect("west").center)
    assert state.info_window is None
    assert isinstance(state.farm_build, FarmBuildMode) and state.farm_build.choose_land
    assert state.left_side_mode == state.right_side_mode == "map"


def test_a_click_on_the_site_on_the_sketch_chooses_it_too():
    state = _state()
    open_land_office(state)
    window = state.info_window
    site = window.sites[0]
    window.handle_click(window.site_rect(site).move(window.panel.topleft).center)
    assert state.farm_build is not None and state.info_window is None


@pytest.mark.parametrize("how", ["close", "off", "escape"])
def test_close_a_click_off_the_sheet_or_escape_put_it_away_choosing_nothing(how):
    state = _state()
    open_land_office(state)
    window = state.info_window
    if how == "close":
        window.handle_click(window.button_rect("close").center)
    elif how == "off":
        window.handle_click((window.panel.left - 20, window.panel.top - 20))
    else:
        window.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    assert state.info_window is None and state.farm_build is None


def test_the_sheet_draws_with_land_owned():
    state = _state(plots=[(0, 0)])
    open_land_office(state)
    state.info_window.draw()


# -- the sketch ------------------------------------------------------------------------


def test_buildings_close_together_make_a_town_and_a_lone_one_is_left_off():
    size = (100, 100)
    cluster = [(30 + 4 * i, 30 + 4 * j, 3, 2) for i in range(5) for j in range(5)]
    lone = [(85, 85, 3, 2)]
    town = town_tiles(cluster + lone, size)
    assert town.get_at((40, 40)) and town.get_at((32, 31))
    assert not town.get_at((86, 86))
    assert land_office.TOWN_MIN_TILES == 250


def test_a_narrow_river_is_kept_and_specks_are_lost():
    river = pygame.Mask((100, 100))
    for x in range(100):
        for y in range(48, 51):                       # three tiles wide
            river.set_at((x, y))
    river.set_at((10, 10))                            # a lone pond tile
    sketch = generalise(river, 200, land_office.WATER_FROM_SHARE)
    assert sketch.get_size() == (200, 200)
    assert sketch.get_at((100, 99))
    assert not sketch.get_at((20, 20))
    assert land_office.GENERAL_TILES == 4


def test_the_sketch_names_only_the_town_the_river_and_the_bay():
    water = {(x, y) for x in range(100) for y in range(0, 20)} | {(x, y) for x in range(100) for y in range(70, 73)}
    river = {(x, y) for x in range(100) for y in range(70, 73)}
    buildings = [(30 + 4 * i, 35 + 4 * j, 3, 2) for i in range(5) for j in range(5)]
    sketch = build_sketch(200, (100, 100), water, river, buildings, trees=(), bay_at=(50, 8))
    words = {text: spot for text, spot, _ in sketch.labels}
    assert set(words) == {"The Town", "The River", "The Bay"}
    assert sketch.town.get_at(words["The Town"])
    assert words["The Bay"] == (100, 16)
    assert not sketch.town.overlap(sketch.water, (0, 0))


def _state_with_sites():
    state = _state()
    config = make_config(**{"land.more_sites": [
        {"key": "south", "name": "South", "about": "Down south.", "origin_tile": [0, 24], "columns": 2, "rows": 2}]})
    state.game.farm = Farm(config, 1, START_DATE)
    return state


def test_every_site_gets_a_card_and_choosing_one_opens_the_land_mode_kept_to_it():
    state = _state_with_sites()
    state.game.farm.buy_plot((0, 6), state.game.farm_owner)
    open_land_office(state)
    window = state.info_window
    assert [s.key for s in window.sites] == ["west", "south"]
    south = window.sites[1]
    assert south.plots_total() == 4 and south.plots_owned() == 1 and window.sites[0].plots_owned() == 0
    assert south.rect_tiles() == (0, 24, 8, 8)
    window.handle_click(window.button_rect("south").center)
    assert state.farm_build is not None and state.farm_build.site == "south"
    assert state.farm_build.site_rect_tiles(state.game) == (0, 24, 8, 8)
