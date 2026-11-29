"""Speaking to the churchyard ghost: GhostFigure stands in for him in the click menu and its bubble
(src/ui/layout_modules/ghost_view.py, src/ui/helper_modules/figurine_click_menu.py)."""

import datetime
import os
import random
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.models.figurines.humans.npcs.sentences import load_sentences
from src.models.ghost import FADE_S, Ghost
from src.ui.helper_modules.figurine_bubbles import FigurineSpeech
from src.ui.helper_modules.figurine_click_menu import (
    SPEAK_TO_GHOST_OPTION, FigurineMenu, release_ended_conversations, show_figurine_menu,
)
from src.ui.layout_modules import ghost_view
from src.ui.layout_modules.ghost_view import GHOST_SENTENCE_FILE, GhostFigure, ghost_figure

VIEW = pygame.Rect(0, 0, 900, 900)


@pytest.fixture(autouse=True)
def sprites(monkeypatch):
    pygame.init()
    sprite = pygame.Surface((32, 52), pygame.SRCALPHA)
    sprite.fill((200, 210, 220, 255))
    monkeypatch.setattr(ghost_view, "_sources", {d: sprite for d in ghost_view.DIRECTIONS})
    monkeypatch.setattr(ghost_view, "_scaled", {})


def out_ghost():
    ghost = Ghost((300.0, 300.0, 100.0, 100.0), random.Random(1))
    for _ in range(round((FADE_S + 1) / 0.05)):
        ghost.update(0.05, 23.0, 0.9)
    return ghost


class Player:
    x, y, width, height = 320, 320, 32, 32
    sprite_draw_offset = (0, -16)

    def _get_scaled_sprite(self, zoom):
        return pygame.Surface((32, 48), pygame.SRCALPHA)


@pytest.fixture
def state():
    camera = SimpleNamespace(zoom=1.0, apply=lambda x, y: (x, y))
    state = SimpleNamespace(
        screen=pygame.display.set_mode((1920, 1080)), font=pygame.font.Font(None, 24),
        date=datetime.datetime(1500, 3, 1, 23, 0), info_window=None, active_house_menu=None,
        menu_fade_window=None, menu_fade_timer=0, menu_fade_duration=0.2, is_map_visible=True,
    )
    state.game = SimpleNamespace(game_map=SimpleNamespace(map_player=Player(), camera=camera))
    return state


def test_his_lines_are_there_and_never_twice_running():
    lines = load_sentences(GHOST_SENTENCE_FILE)
    assert len(lines) >= 20
    figure = GhostFigure(out_ghost(), 32)
    said = [figure.chat_line() for _ in range(40)]
    assert all(line in lines for line in said)
    assert all(a != b for a, b in zip(said, said[1:]))


def test_one_figure_per_ghost_standing_on_his_wisp():
    ghost = out_ghost()
    figure = ghost_figure(ghost, 32)
    assert ghost_figure(ghost, 32) is figure
    assert figure.y + figure.height == pytest.approx(ghost.y - ghost.lift())
    assert figure.x + figure.width / 2 == pytest.approx(ghost.x)
    entry = ghost_view.ghost_entry(ghost, SimpleNamespace(zoom=1.0, apply=lambda x, y: (x, y),
                                                          screen_width=900, screen_height=900), 0, 0, 32)
    assert entry['owner'] is figure          # so the hover glow finds him


def test_hidden_while_away_or_laid():
    ghost = Ghost((300.0, 300.0, 100.0, 100.0), random.Random(1))
    assert GhostFigure(ghost, 32).is_hidden
    ghost = out_ghost()
    figure = GhostFigure(ghost, 32)
    assert not figure.is_hidden
    ghost.banished = True
    assert figure.is_hidden


def test_his_menu_offers_speech_and_he_answers(state):
    ghost = out_ghost()
    figure = ghost_figure(ghost, 32)
    assert show_figurine_menu(state, figure, VIEW)
    menu = state.info_window
    assert isinstance(menu, FigurineMenu)
    assert SPEAK_TO_GHOST_OPTION in menu.options
    assert ghost.talking_to is state.game.game_map.map_player
    menu.callback(SPEAK_TO_GHOST_OPTION)
    speech = state.info_window
    assert isinstance(speech, FigurineSpeech)
    assert ghost.talking_to is not None
    assert ghost.said_piece                  # he goes once the bubble is closed


def test_let_go_once_his_bubble_is_gone(state):
    ghost = out_ghost()
    figure = ghost_figure(ghost, 32)
    show_figurine_menu(state, figure, VIEW)
    tmx = SimpleNamespace(npcs=[], ghost=ghost)
    release_ended_conversations(state, SimpleNamespace(tmx_map=tmx))
    assert ghost.talking_to is not None      # still in his menu
    state.info_window = None
    release_ended_conversations(state, SimpleNamespace(tmx_map=tmx))
    assert ghost.talking_to is None
