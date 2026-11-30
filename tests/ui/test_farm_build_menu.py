"""The build mode's menu: the tools in five categories, the chosen one's drawer of cards, the keys, the purse,
and what a click on the menu does (src/ui/helper_modules/farm_build_menu.py, farm_build_mode.py)."""
import os
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.sim.farm.farm import Farm
from src.ui.helper_modules import farm_build_menu as menu
from src.ui.helper_modules.farm_build_mode import FarmBuildMode
from tests.fakes import START_DATE
from src.sim.farm.owner import Purse
from tests.sim.farm.conftest import make_config


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))


def _state(choose_land=True, money=1_000):
    farm = Farm(make_config(), 1, START_DATE)
    owner = Purse(money)
    game = SimpleNamespace(farm=farm, farm_owner=owner, depot=SimpleNamespace(money=money, carried=lambda good: 2),
                           font=pygame.font.SysFont("arial", 12))
    state = SimpleNamespace(game=game, date=START_DATE, warnings=[], screen=pygame.Surface((1920, 1080)),
                            left_side_mode="map", right_side_mode="map")
    state.show_hint = state.show_warning = state.warnings.append
    mode = FarmBuildMode(choose_land=choose_land)
    state.farm_build = mode
    return state, mode


def _draw(state, mode, view=pygame.Rect(0, 60, 1800, 900)):
    mode._view = view
    mode._draw_bar(state.screen, view, state.game)
    return view


def _key(mode, state, key):
    return mode.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key), state)


def test_every_structure_of_the_farm_is_in_one_category_and_only_one():
    state, _ = _state()
    tools = [tool for category in menu.CATEGORIES for tool in category.tools]
    assert len(tools) == len(set(tools))
    assert set(tools) == set(state.game.farm.config.structures) | {menu.PLOT, menu.DEMOLISH}


def test_a_category_key_chooses_it_and_pressed_again_goes_on_through_it():
    state, mode = _state()
    assert mode.tool == menu.PLOT
    assert _key(mode, state, pygame.K_3) and mode.tool == "coop_small"
    assert _key(mode, state, pygame.K_3) and mode.tool == "coop_medium"
    assert _key(mode, state, pygame.K_TAB) and mode.tool == "coop_large"
    assert _key(mode, state, pygame.K_TAB) and mode.tool == "coop_small"         # round again
    _key(mode, state, pygame.K_3)
    assert _key(mode, state, pygame.K_2) and mode.tool == "fence"
    assert _key(mode, state, pygame.K_3) and mode.tool == "coop_medium"         # the category remembers
    assert _key(mode, state, pygame.K_5) and mode.tool == menu.DEMOLISH
    assert _key(mode, state, pygame.K_5) and mode.tool == menu.DEMOLISH         # one tool: stays
    assert not _key(mode, state, pygame.K_6)                                    # no sixth category


def test_the_chosen_categorys_drawer_has_a_card_for_each_and_a_click_on_one_chooses_it():
    state, mode = _state()
    mode.pick_tool("trough")
    _draw(state, mode)
    cards = {tool: rect for rect, tool in mode._buttons if rect.height == menu.CARD_SIZE[1]}
    assert set(cards) == {"trough", "water_barrel", "well"}
    click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=cards["well"].center)
    assert mode.handle_event(click, state) and mode.tool == "well"


def test_a_click_on_a_categorys_tile_brings_back_what_it_had_chosen():
    state, mode = _state()
    mode.pick_tool("coop_large")
    mode.pick_tool("fence")
    _draw(state, mode)
    tile = next(rect for rect, tool in mode._buttons if tool == "coop_large" and rect.height == menu.TILE_SIZE[1])
    mode.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=tile.center), state)
    assert mode.tool == "coop_large"


def test_a_click_on_the_menu_between_its_buttons_is_not_the_maps():
    state, mode = _state()
    view = _draw(state, mode)
    between = (view.centerx, view.top + 3)                    # on the bar, over no button
    assert mode.menu.covers(between)
    assert mode.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=between), state)
    assert mode._press is None                                # no click started on the map under it


def test_land_has_a_buying_panel_with_buy_and_clear_and_the_others_none():
    state, mode = _state()
    _draw(state, mode)
    assert {action for _, action in mode._actions} == {menu.CLOSE, menu.HOW_TO, menu.BUY, menu.CLEAR}
    mode.pick_tool("fence")
    _draw(state, mode)
    assert {action for _, action in mode._actions} == {menu.CLOSE, menu.HOW_TO}


@pytest.mark.parametrize("width", [1800, 895])
def test_the_tiles_keep_clear_of_the_purse_and_the_buttons_on_a_half_wide_map_too(width):
    state, mode = _state()
    for tool in ("plot", "fence", "coop_small", "trough", "demolish"):
        mode.pick_tool(tool)
        view = _draw(state, mode, pygame.Rect(915, 60, width, 900))
        tiles = [rect for rect, _ in mode._buttons if rect.height == menu.TILE_SIZE[1]]
        assert len(tiles) == len(menu.CATEGORIES)
        how_to = next(rect for rect, action in mode._actions if action == menu.HOW_TO)
        assert max(rect.right for rect in tiles) < how_to.left - 200    # the purse sits between
        assert all(view.contains(rect) for rect, _ in mode._buttons + mode._actions)
        assert all(a.right <= b.left for a, b in zip(tiles, tiles[1:]))


def test_the_pointers_tag_is_shown_only_where_the_tool_has_something_to_act_on():
    state, mode = _state(choose_land=False)
    mode._game_map = SimpleNamespace(tmx_map=SimpleNamespace(tile_size=32))
    overlay = pygame.Surface((10, 10), pygame.SRCALPHA)
    mode._rect = lambda *a: pygame.Rect(0, 0, 1, 1)
    mode._draw_target(overlay, state.game, (5000.0, 5000.0), 32, 32)          # far off the land
    assert not mode._tag_shown
    mode.pick_tool("coop_small")
    mode._draw_target(overlay, state.game, (5000.0, 5000.0), 32, 32)          # a footprint, not on the land
    assert mode._tag_shown and not mode._message_ok and mode.message


def test_the_tag_stays_in_the_view():
    screen = pygame.Surface((800, 600), pygame.SRCALPHA)
    view = pygame.Rect(0, 0, 800, 600)
    menu.draw_tag(screen, view, (790, 590), "You can only build on your own land.", False)
    drawn = screen.get_bounding_rect()
    assert view.contains(drawn) and drawn.width > 100


def test_every_tool_has_a_picture():
    for tool in menu.ALL_TOOLS:
        assert menu.picture_of(tool, (40, 40)) is not None, tool
    for name in ("coin", "Wood", "Stone"):
        assert menu.icon(name, 18) is not None
