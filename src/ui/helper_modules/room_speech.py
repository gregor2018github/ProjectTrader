"""Someone standing in a room speaking: the map's speech bubble over a figure of an interior's `Figures` layer
(models/interior/interior_map.py's `Figure`, as the church's priest), drawn by the interior's own camera.

A `StandingSpeaker` gives the bubble what it asks of a figurine (a name, the line under it); `RoomSpeech`
places it over where the figure is drawn (interior_view.FIGURE_HEIGHT tall on its feet) and closes it once
the player has walked away (HEARD_PX) or left the room.
"""

import math
import random
from typing import TYPE_CHECKING, Optional

import pygame

from ...config.constants import TILE_SIZE
from ...models.figurines.humans.npcs.sentences import load_sentences
from .figurine_bubbles import FigurineSpeech

if TYPE_CHECKING:
    from ...game_state import GameState
    from ...models.interior.interior_map import Figure

#: How far the player may walk from someone standing in a room before they stop listening, px of the room
HEARD_PX = 150
FIGURE_HEIGHT = 56          # as interior_view draws them
FIGURE_HALF_W = 14


class StandingSpeaker:
    """What the speech bubble asks of whoever speaks: their name and the line under it."""

    is_hidden = False

    def __init__(self, figure: 'Figure', interior) -> None:
        self.figure = figure
        self.interior = interior
        self.display_name = figure.name
        self.subtitle = figure.standing or None


class RoomSpeech(FigurineSpeech):
    """A line said by someone standing in the room the player is in."""

    def _figure_rect(self) -> pygame.Rect:
        game_map = self.game_state.game.game_map
        camera = game_map.interior_camera
        scale = round(TILE_SIZE * camera.zoom) / TILE_SIZE
        fx, fy = self.figurine.figure.feet
        x, y = camera.apply(fx - FIGURE_HALF_W, fy - FIGURE_HEIGHT)
        return pygame.Rect(round(x + self.map_content_rect.x), round(y + self.map_content_rect.y),
                           round(2 * FIGURE_HALF_W * scale), round(FIGURE_HEIGHT * scale))

    def _still_heard(self, sprite_rect: pygame.Rect) -> bool:
        game_map = self.game_state.game.game_map
        if getattr(game_map, "interior", None) is not self.figurine.interior:
            return False
        fx, fy = self.figurine.figure.feet
        px, py = game_map.map_player.feet
        return math.hypot(px - fx, py - fy) <= HEARD_PX


def say(game_state: 'GameState', figure: 'Figure', rng: Optional[random.Random] = None) -> bool:
    """Open a bubble with one of the figure's lines (its `Sentences` file). False if it has none to say."""
    lines = load_sentences(figure.sentences) if figure.sentences else ()
    if not lines:
        return False
    line = (rng or random).choice(lines)
    interior = game_state.game.game_map.interior
    view = getattr(game_state, "map_view_rect", None) or game_state.screen.get_rect()
    game_state.info_window = RoomSpeech(game_state.screen, StandingSpeaker(figure, interior), line, game_state, view)
    return True
