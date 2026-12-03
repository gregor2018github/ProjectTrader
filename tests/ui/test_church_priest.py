"""The church's priest (docs/interior_church.md C4): Father Ambrose standing in the church by his hours
(models/interior/interior_map.py's `Figure.hours`), chatted to in a speech bubble over him
(ui/helper_modules/room_speech.py), which closes once the player walks off."""
import datetime
import os
from types import SimpleNamespace

import pygame
import pytest

from src.models.figurines.humans.npcs.sentences import load_sentences
from src.ui.helper_modules import interior_menus as menus
from src.ui.helper_modules.building_entry import enter_building
from src.ui.helper_modules.room_speech import HEARD_PX, RoomSpeech
from tests.ui.test_building_entry import make_game

MORNING = datetime.datetime(1500, 1, 10, 9, 0)
AFTERNOON = datetime.datetime(1500, 1, 10, 15, 0)
NIGHT = datetime.datetime(1500, 1, 10, 22, 0)


@pytest.fixture(autouse=True)
def display():
    pygame.init()
    pygame.display.set_mode((1, 1))


@pytest.fixture
def inside():
    state, game_map, _ = make_game()
    door = SimpleNamespace(is_usable=True, step=(5651.0, 4735.0), entry=(5651.0, 4715.0), direction="down",
                           facing_out="front")
    state.date = MORNING
    state.screen = pygame.Surface((1920, 1080))
    state.map_view_rect = pygame.Rect(0, 0, 1800, 950)
    state.is_map_visible = True
    from src.models.interior.room_state import RoomStates
    state.game.rooms = RoomStates()
    enter_building(state, SimpleNamespace(name="Church", interior="church", doors=[door]))
    return state, game_map


def priests_at(interior, moment):
    return [u for u in menus.usables(interior, moment) if u.kind == "chat"]


def test_he_stands_by_the_lectern_in_the_morning_by_the_altar_after_and_not_at_night(inside):
    _, game_map = inside
    church = game_map.interior
    morning, = priests_at(church, MORNING)
    afternoon, = priests_at(church, AFTERNOON)
    assert priests_at(church, NIGHT) == []
    lectern = next(p for p in church.pieces if p.name == "Eagle lectern")
    altar = church.piece_used_as("altar")
    assert abs(morning.target.feet[1] - lectern.rect.bottom) < 32
    assert afternoon.target.feet[1] < morning.target.feet[1] and abs(afternoon.target.feet[1] - altar.rect.bottom) < 64, "at the predella's foot"
    assert morning.name == "Father Ambrose" and morning.target.standing == "Parish Priest"
    assert os.path.isfile(morning.target.picture_path()), "his standing sprite"


def test_he_has_his_own_lines():
    lines = load_sentences("sentences_priest.txt")
    assert len(lines) >= 12 and len(set(lines)) == len(lines)


def test_a_chat_opens_his_bubble_and_it_closes_when_the_player_walks_off(inside):
    state, game_map = inside
    priest, = priests_at(game_map.interior, MORNING)
    (label, chat), = menus.options_for(state, priest)
    assert label == menus.CHAT
    chat()
    bubble = state.info_window
    assert isinstance(bubble, RoomSpeech)
    assert bubble.figurine.display_name == "Father Ambrose"
    fx, fy = priest.target.feet
    game_map.map_player.place_feet(fx + 30, fy + 10)
    assert bubble._still_heard(bubble._figure_rect())
    game_map.map_player.place_feet(fx, fy + HEARD_PX + 40)
    assert not bubble._still_heard(bubble._figure_rect())
