"""Buying farm land in the build mode: plots chosen and bought together, the deed before the first, panning."""
from types import SimpleNamespace

import pygame
import pytest

from src.sim.farm.farm import Farm
from src.sim.farm.owner import Purse
from src.ui.helper_modules import farm_build_mode
from src.ui.helper_modules.farm_build_mode import FarmBuildMode
from src.ui.helper_modules.land_deed import LandDeedView, deed_text, describe_plots, draw_plat
from tests.fakes import START_DATE
from tests.sim.farm.conftest import make_config


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))


def _state(money=1_000, plots=()):
    farm = Farm(make_config(), 1, START_DATE)
    owner = Purse(money)
    for plot in plots:
        farm.buy_plot(plot, owner)
    game = SimpleNamespace(farm=farm, farm_owner=owner, farm_map=SimpleNamespace(sync=lambda now: None),
                           depot=SimpleNamespace(money=owner.money, carried=lambda good: 0), sounds={},
                           font=pygame.font.SysFont("arial", 12), coin_popups=[])
    state = SimpleNamespace(game=game, date=START_DATE, warnings=[], time_level=3, previous_time_level=3,
                            contract_acquisition=None, screen=pygame.Surface((1920, 1080)),
                            left_side_mode="map", right_side_mode="map", events=[])
    state.show_warning = state.warnings.append
    state.show_hint = state.warnings.append
    state.log_event = lambda category, text: state.events.append((category, text))
    game.state = state
    return state


@pytest.fixture(autouse=True)
def no_coin_feedback(monkeypatch):
    import src.ui.transaction_feedback as feedback
    monkeypatch.setattr(feedback, "on_money_spent", lambda state, amount: None)


def test_plots_are_chosen_next_to_each_other_and_dropped_again():
    state = _state(plots=[(0, 0)])
    mode = FarmBuildMode(choose_land=True)
    game = state.game
    assert mode.choose(game, (1, 0)) is None
    assert mode.choose(game, (2, 0)) is None
    assert "border" in mode.choose(game, (3, 3))
    assert mode.chosen == [(1, 0), (2, 0)]
    assert mode.chosen_price(game) == pytest.approx(15 + 22.5)
    mode.choose(game, (1, 0))                       # dropping it cuts (2, 0) off too
    assert mode.chosen == []


def test_the_first_land_waits_for_the_deed_and_tearing_it_up_buys_nothing():
    state = _state()
    mode = FarmBuildMode(choose_land=True)
    mode.choose(state.game, (1, 1))
    mode.choose(state.game, (1, 2))
    mode.buy_chosen(state)
    deed = state.contract_acquisition
    assert isinstance(deed, LandDeedView) and state.time_level == 1
    assert deed.plots == [(1, 1), (1, 2)] and deed.price == pytest.approx(25)
    assert not state.game.farm.land.owned               # nothing yet: torn up, nothing is bought
    deed._finalize_contract()                            # stamped
    assert state.game.farm.land.owned == {(1, 1), (1, 2)}
    assert state.game.farm_owner.money == pytest.approx(975)
    assert mode.chosen == [] and state.events[-1][0] == "LICENSE"
    deed._finalize_contract()                            # never twice
    assert state.game.farm_owner.money == pytest.approx(975)


def test_later_land_is_bought_without_a_deed():
    state = _state(plots=[(0, 0)])
    mode = FarmBuildMode(choose_land=True)
    mode.choose(state.game, (0, 1))
    mode.buy_chosen(state)
    assert state.contract_acquisition is None
    assert (0, 1) in state.game.farm.land.owned and "You bought" in state.warnings[-1]


def test_too_dear_a_choice_is_refused_before_the_deed():
    state = _state(money=12)
    mode = FarmBuildMode(choose_land=True)
    mode.choose(state.game, (0, 0))
    mode.choose(state.game, (1, 0))
    mode.buy_chosen(state)
    assert state.contract_acquisition is None and "25" in state.warnings[-1]
    assert mode.chosen == [(0, 0), (1, 0)]


def test_the_town_halls_mode_buys_at_once_but_the_first_plot_still_wants_the_deed():
    state = _state()
    mode = FarmBuildMode()
    mode._buy(state, [(2, 2)])
    assert isinstance(state.contract_acquisition, LandDeedView)
    state.contract_acquisition._finalize_contract()
    state.contract_acquisition = None
    mode._buy(state, [(2, 3)])
    assert state.contract_acquisition is None
    assert state.game.farm.land.owned == {(2, 2), (2, 3)}


def test_the_deed_names_the_plots_and_their_price():
    lines, signature = deed_text(3, 45.6)
    text = "".join(lines)
    assert "three plots" in text and "46 Gold Coins" in text and "[$$" not in text
    assert lines[0].startswith("Deed") and signature
    assert describe_plots(1) == "one plot" and describe_plots(14) == "14 plots"


def test_the_plat_marks_the_new_plots_red():
    state = _state(plots=[(0, 0)])
    land = state.game.farm.land
    plat = draw_plat(land, [(1, 0)], width=40)
    cell = 40 // land.config.columns
    assert plat.get_at((cell + cell // 2, cell // 2))[:3] == (150, 45, 30)
    assert plat.get_at((3 * cell + cell // 2, 3 * cell + cell // 2))[:3] != (150, 45, 30)


def test_dragging_the_map_pans_its_camera_and_does_not_click():
    state = _state()
    mode = FarmBuildMode(choose_land=True)
    followed = []
    camera = SimpleNamespace(x=0.0, y=0.0, zoom=1.0, screen_width=800, screen_height=600)
    game_map = SimpleNamespace(camera=camera, tmx_map=SimpleNamespace(tile_size=32), camera_focus=(1000.0, 1000.0),
                               follow_camera=lambda: followed.append(game_map.camera_focus))
    mode._game_map, mode._view = game_map, pygame.Rect(0, 0, 800, 600)
    down = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(400, 300))
    assert mode.handle_event(down, state)
    move = pygame.event.Event(pygame.MOUSEMOTION, pos=(440, 320), rel=(40, 20), buttons=(1, 0, 0))
    assert mode.handle_event(move, state)
    assert game_map.camera_focus == (960.0, 980.0) and followed
    up = pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(440, 320))
    assert mode.handle_event(up, state)
    assert mode.chosen == []                             # a drag chooses nothing


def test_the_mode_leaves_the_keys_alone_while_the_map_is_not_shown():
    state = _state()
    state.left_side_mode = state.right_side_mode = "market"
    mode = FarmBuildMode(choose_land=True)
    assert not mode.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2), state)


def test_closing_puts_the_camera_back_over_the_player(monkeypatch):
    state = _state()
    game_map = SimpleNamespace(camera_focus=(5.0, 5.0), follow_camera=lambda: None)
    state.game.game_map = game_map
    state.farm_build = FarmBuildMode(choose_land=True)
    farm_build_mode.close_build_mode(state)
    assert state.farm_build is None and game_map.camera_focus is None


def test_keep_in_view_leaves_some_of_the_land_on_screen_whichever_way_it_is_pushed():
    land, half, margin = (0, 0, 512, 512), (400, 300), 128
    assert farm_build_mode.keep_in_view((300, 200), half, land, margin) == (300, 200)      # in view: left alone
    assert farm_build_mode.keep_in_view((5000, 5000), half, land, margin) == (784, 684)    # 128 px still showing
    assert farm_build_mode.keep_in_view((-2000, -2000), half, land, margin) == (-272, -172)
    # Land smaller than the margin: all of it stays in view
    assert farm_build_mode.keep_in_view((5000, 0), half, (0, 0, 64, 64), margin) == (400, 0)
    assert farm_build_mode.LAND_IN_VIEW_TILES == 4


def test_dragging_cannot_fly_the_camera_away_from_the_land():
    state = _state()                                    # the test land: 16 x 16 tiles from (0, 0)
    mode = FarmBuildMode(choose_land=True)
    camera = SimpleNamespace(x=0.0, y=0.0, zoom=1.0, screen_width=800, screen_height=600)
    game_map = SimpleNamespace(camera=camera, tmx_map=SimpleNamespace(tile_size=32), camera_focus=(256.0, 256.0),
                               follow_camera=lambda: None)
    mode._game_map, mode._view, mode._game = game_map, pygame.Rect(0, 0, 800, 600), state.game
    mode.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(400, 300)), state)
    for _ in range(50):
        mode.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(100, 100), rel=(-300, -300),
                                             buttons=(1, 0, 0)), state)
    assert game_map.camera_focus == (512 - 128 + 400, 512 - 128 + 300)


def test_the_red_close_button_at_the_bars_end_closes_the_mode():
    state = _state()
    state.game.small_font = state.game.font
    state.game.game_map = SimpleNamespace(camera_focus=None, follow_camera=lambda: None)
    mode = FarmBuildMode(choose_land=True)
    state.farm_build = mode
    view = pygame.Rect(0, 0, 1810, 900)
    mode._view = view
    mode._draw_bar(state.screen, view, state.game)
    close = next(rect for rect, action in mode._actions if action == farm_build_mode.CLOSE)
    assert close.right == view.right - 6 and close.top < farm_build_mode.BAR_HEIGHT
    assert all(rect.right < close.left for rect, _ in mode._buttons)       # the tools keep clear of it
    assert state.screen.get_at(close.move(3, 3).topleft)[:3] in (farm_build_mode.CLOSE_FILL,
                                                                 farm_build_mode.CLOSE_HOVER)
    mode.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=close.center), state)
    assert state.farm_build is None


@pytest.mark.parametrize("choose_land, key", [(True, "land"), (False, "build_mode")])
def test_the_mode_opens_with_its_how_to_sheet_only_the_first_time(choose_land, key):
    from src.ui.helper_modules.how_to_sheet import HOW_TOS, HowToSheet
    state = _state()
    state.game.depot.stats = SimpleNamespace(minigame_tips_seen=[])
    state.info_window = None
    farm_build_mode.open_build_mode(state, choose_land=choose_land)
    sheet = state.info_window
    assert isinstance(sheet, HowToSheet) and sheet.key == key and HOW_TOS[key].tip in state.game.depot.stats.minigame_tips_seen
    assert state.time_level == 1                         # the game waits behind it
    assert state.warnings == []
    # While it is up, the mode takes nothing (event_handler only routes to the mode without an info window)
    assert isinstance(state.farm_build, FarmBuildMode)
    sheet.close()
    assert state.info_window is None and state.time_level == 3
    farm_build_mode.close_build_mode(state)
    assert state.warnings == []                          # closed without a word
    farm_build_mode.open_build_mode(state, choose_land=choose_land)
    assert state.info_window is None                     # seen: not again


def test_a_click_off_the_land_does_nothing_and_says_nothing():
    state = _state(plots=[(0, 0)])
    mode = FarmBuildMode(choose_land=True)
    mode._game_map = SimpleNamespace(tmx_map=SimpleNamespace(tile_size=32))
    mode.apply(state, (5000.0, 5000.0))                  # far off the 16 x 16 tiles of land
    assert state.warnings == [] and mode.chosen == []
    mode.tool = farm_build_mode.DEMOLISH
    mode.apply(state, (5000.0, 5000.0))                  # nothing to take down there either
    assert state.warnings == []
    mode.tool = farm_build_mode.PLOT
    mode.apply(state, (10 * 32.0, 10 * 32.0))            # on the land but not next to it: still told why
    assert state.warnings and "border" in state.warnings[-1]


def _with_second_site(state):
    from src.sim.farm.farm import Farm
    config = make_config(**{"land.more_sites": [
        {"key": "south", "name": "South", "origin_tile": [0, 24], "columns": 2, "rows": 2}]})
    state.game.farm = Farm(config, 1, START_DATE)
    return state


def test_the_camera_keeps_to_the_site_the_mode_was_opened_for():
    state = _with_second_site(_state())
    mode = FarmBuildMode(choose_land=True)
    mode.site = "south"                                  # plots of 4 tiles: tiles (0, 24) to (7, 31)
    camera = SimpleNamespace(x=0.0, y=0.0, zoom=1.0, screen_width=800, screen_height=600)
    game_map = SimpleNamespace(camera=camera, tmx_map=SimpleNamespace(tile_size=32), camera_focus=(0.0, 0.0),
                               follow_camera=lambda: None)
    mode.keep_land_in_view(state.game, game_map)
    # The view's bottom edge may not rise above the site's top plus 4 tiles: 24 * 32 + 128 - 300
    assert game_map.camera_focus == (0.0, 24 * 32 + 128 - 300)


def test_without_a_site_the_mode_keeps_to_the_nearest_one_the_player_owns_land_in():
    state = _with_second_site(_state())
    game = state.game
    player = SimpleNamespace(feet=(0.0, 0.0))            # standing on the west site
    game.game_map = SimpleNamespace(map_player=player, tmx_map=SimpleNamespace(tile_size=32))
    assert farm_build_mode.site_near_player(game) == "west"
    game.farm.buy_plot((1, 7), game.farm_owner)
    assert farm_build_mode.site_near_player(game) == "south"     # the only one with land of theirs
    game.farm.buy_plot((0, 0), game.farm_owner)
    assert farm_build_mode.site_near_player(game) == "west"      # both: the nearer


def test_the_plat_shows_the_site_the_new_plots_lie_in():
    state = _with_second_site(_state())
    land = state.game.farm.land
    plat = draw_plat(land, [(1, 7)], width=40)
    assert plat.get_size() == (2 * 20 + 1, 2 * 20 + 1)   # the 2 x 2 site, not the 4 x 4 one
