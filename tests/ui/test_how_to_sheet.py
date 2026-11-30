"""The how-to sheets of the tools and the build mode (src/ui/helper_modules/how_to_sheet.py, how_to_pictures.py),
and the quiet hint line at the bottom of the map that takes the place of the warning box there (src/ui/map_hint.py)."""
import os
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.ui import map_hint
from src.ui.helper_modules import building_hammer, felling_axe, how_to_sheet, water_bucket
from src.ui.helper_modules.how_to_sheet import HOW_TOS, HowToSheet, open_how_to, show_once


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))


def _state(seen=None):
    stats = SimpleNamespace(minigame_tips_seen=list(seen or []))
    game = SimpleNamespace(depot=SimpleNamespace(stats=stats), player=SimpleNamespace(hair=None))
    return SimpleNamespace(game=game, screen=pygame.Surface((1920, 1080)), time_level=3, info_window=None)


def test_the_tools_remember_their_sheet_under_its_tip():
    assert HOW_TOS[how_to_sheet.BUILDING_HAMMER].tip == building_hammer.TIP_SEEN
    assert HOW_TOS[how_to_sheet.FELLING_AXE].tip == felling_axe.TIP_SEEN
    assert HOW_TOS[how_to_sheet.BUCKET].tip == water_bucket.TIP_SEEN


@pytest.mark.parametrize("key", sorted(HOW_TOS))
def test_every_sheet_has_three_cards_and_draws_through_its_pictures_loops(key):
    state = _state()
    sheet = HowToSheet(state, key)
    assert len(sheet.pictures) == 3
    longest = max(picture.length for picture in sheet.pictures)
    for step in range(0, int(longest * 10) + 1):
        sheet.t = step / 10
        sheet.draw()
    for heading, words, _ in HOW_TOS[key].cards:
        assert words.count("*") % 2 == 0, heading        # every red word ends again


def test_a_sheet_opens_once_stops_the_clock_and_sets_it_going_again_as_it_was():
    state = _state()
    assert show_once(state, how_to_sheet.BUCKET)
    sheet = state.info_window
    assert isinstance(sheet, HowToSheet) and state.time_level == 1
    sheet.handle_click(sheet.button.center)
    assert state.info_window is None and state.time_level == 3
    assert not show_once(state, how_to_sheet.BUCKET)     # seen
    assert state.info_window is None


def test_a_key_closes_it_only_at_the_next_frame_so_what_is_under_it_does_not_take_the_key_too():
    state = _state()
    open_how_to(state, how_to_sheet.BUILD_MODE)
    sheet = state.info_window
    sheet.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
    assert state.info_window is sheet                    # the build mode under it sees no Escape this frame
    sheet.animate(0.016)
    assert state.info_window is None


def test_a_sheet_can_hand_back_to_what_opened_it():
    state = _state()
    back = []
    open_how_to(state, how_to_sheet.FELLING_AXE, then=lambda: back.append(True))
    state.info_window.close()
    assert back == [True]


def test_taking_a_tool_in_hand_opens_its_sheet_the_first_time_and_says_nothing():
    state = _state()
    state.tool = None
    state.warnings = []
    state.show_hint = state.show_warning = state.warnings.append
    felling_axe.take_in_hand(state)
    assert state.tool == felling_axe.TOOL and state.info_window.key == how_to_sheet.FELLING_AXE
    state.info_window = None
    felling_axe.take_in_hand(state)                      # put away
    felling_axe.take_in_hand(state)                      # in hand again
    assert state.info_window is None and state.warnings == []


def test_a_right_click_on_a_tool_in_the_inventory_opens_its_sheet_and_comes_back_after():
    from src.ui.helper_modules.player_inventory import TOOLS, PlayerInventory
    state = _state()
    state.tool = None
    state.game.player.tools = [building_hammer.TOOL, felling_axe.TOOL, water_bucket.TOOL]
    state.game.depot.pack_slots = [{"good": None, "qty": 0}]
    state.game.goods = []
    state.game.images = {"goods_icon": {}, "goods_30": {}}
    state.active_house_menu = None
    state.menu_fade_duration, state.menu_fade_window, state.menu_fade_timer = 10, None, 0
    window = PlayerInventory(pygame.Surface((1920, 1080)), state)
    state.info_window = window
    window.draw()
    boxes = [box for box, _ in window.sections[TOOLS].slot_rects]
    window.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=boxes[0].center))
    assert state.info_window is window                   # the bare hand has no sheet
    window.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=boxes[2].center))
    sheet = state.info_window
    assert isinstance(sheet, HowToSheet) and sheet.key == how_to_sheet.FELLING_AXE
    sheet.close()
    assert isinstance(state.info_window, PlayerInventory)


# -- the hint line --------------------------------------------------------------------------------------------

def test_a_hint_fades_in_stays_by_its_length_and_fades_out():
    hint = map_hint.MapHint("Step up to the tree to fell it.")
    assert hint.alpha() == 0
    hint.update(map_hint.FADE_IN_S)
    assert hint.alpha() == 1
    hint.update(hint.hold)
    assert hint.alpha() == 1 and not hint.done
    hint.update(map_hint.FADE_OUT_S / 2)
    assert 0 < hint.alpha() < 1
    hint.update(map_hint.FADE_OUT_S)
    assert hint.done
    assert map_hint.hold_seconds("x" * 400) == map_hint.HOLD_MAX_S
    assert map_hint.hold_seconds("") == map_hint.HOLD_MIN_S


def test_the_same_hint_again_is_kept_up_and_another_replaces_it():
    from src.game_state import GameState
    state = SimpleNamespace(hint=None)
    show = GameState.show_hint.__get__(state)
    show("A")
    first = state.hint
    first.update(1.5)                                    # still up
    show("A")
    assert state.hint is first and first.alpha() == 1 and first.age <= map_hint.FADE_IN_S
    show("B")
    assert state.hint is not first and state.hint.text == "B"
    show("")
    assert state.hint.text == "B"                        # nothing to say: nothing changes


def test_a_hint_is_drawn_over_the_bottom_of_the_map_and_cut_to_its_width():
    screen = pygame.Surface((800, 600), pygame.SRCALPHA)
    area = pygame.Rect(100, 100, 300, 400)
    hint = map_hint.MapHint("a long line " * 20)
    hint.update(1.0)
    hint.draw(screen, area, pygame.font.SysFont("arial", 16))
    drawn = screen.get_bounding_rect()
    assert area.left <= drawn.left and drawn.right <= area.right
    assert area.bottom - map_hint.BOTTOM_GAP - 40 <= drawn.top and drawn.bottom <= area.bottom - map_hint.BOTTOM_GAP


def test_a_hint_given_while_a_window_is_open_remembers_it_to_be_drawn_over_it():
    from src.game_state import GameState
    window = object()
    state = SimpleNamespace(hint=None, info_window=window)
    show = GameState.show_hint.__get__(state)
    show("You cannot pay the 10 coins for the room.")
    assert state.hint.window is window
    state.info_window = None
    show("Step up to the tree to fell it.")
    assert state.hint.window is None                     # hidden under a window opened after it
