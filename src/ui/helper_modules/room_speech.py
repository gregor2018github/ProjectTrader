"""Someone standing in a room speaking: the map's speech bubble over a figure of an interior's `Figures` layer
(models/interior/interior_map.py's `Figure`, as the church's priest), drawn by the interior's own camera.

A `StandingSpeaker` gives the bubble what it asks of a figurine (a name, the line under it); `RoomSpeech`
places it over where the figure is drawn (interior_view.FIGURE_HEIGHT tall on its feet) and closes it once
the player has walked away (HEARD_PX) or left the room.

A townsperson sitting in the room (models/interior/seated_folk.py) speaks the same way (`say_folk`): a
`FolkSpeaker` with their name and standing (`folk_profile`: a trader's from his class, anyone else's from their
`npc.json` and their folder's class), saying a line of their class's sentences or now and then a rumour, as on
the map, the bubble closing too once they get up to leave.
"""

import json
import math
import os
import random
from typing import TYPE_CHECKING, Callable, NamedTuple, Optional, Tuple

import pygame

from ...config.constants import TILE_SIZE
from ...models.figurines.humans.npcs.sentences import (
    RUMOUR_CHANCE, for_speaker, load_sentences, rumours_for, sentences_for,
)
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
        still_there = getattr(self.figurine, "still_there", None)
        if still_there is not None and not still_there():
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


class FolkProfile(NamedTuple):
    """Who a townsperson is, by their sprite folder."""
    name: str
    standing: str
    social_class: str
    gender: str
    is_trader: bool


def folk_profile(folder: str) -> FolkProfile:
    """A townsperson's name, standing, class and gender: a trader's from his class (`SPRITE_FOLDER`), anyone
    else's from their `npc.json` and the first word of their folder."""
    from ...models.figurines.humans import npcs
    from ...models.figurines.humans.npcs.npc import NPC_SPRITE_ROOT, STANDING_BY_CLASS
    from ...models.figurines.humans.npcs.townsperson import CLASS_BY_FOLDER_PREFIX, PROFILE_FILE
    for trader in vars(npcs).values():
        if isinstance(trader, type) and issubclass(trader, npcs.Trader) and trader.SPRITE_FOLDER == folder:
            return FolkProfile(trader.NAME, trader.TRADE, trader.SOCIAL_CLASS, trader.GENDER, True)
    social_class = CLASS_BY_FOLDER_PREFIX.get(folder.split("_", 1)[0], "Commons")
    name, gender = folder.split("_", 1)[-1].title(), "male"
    try:
        with open(os.path.join(NPC_SPRITE_ROOT, folder, PROFILE_FILE), encoding="utf-8") as f:
            data = json.load(f)
        name, gender = data.get("name", name), data.get("gender", gender)
    except (OSError, ValueError):
        pass
    return FolkProfile(name, STANDING_BY_CLASS.get(social_class, social_class), social_class, gender, False)


class FolkSpeaker:
    """A townsperson sitting in the room, to the speech bubble: their name, standing and where they are drawn
    (`figure.feet`: under their head as if they stood FIGURE_HEIGHT tall), and whether they are still there."""

    is_hidden = False

    def __init__(self, profile: FolkProfile, interior, top: Tuple[float, float],
                 still_there: Callable[[], bool]):
        self.profile = profile
        self.interior = interior
        self.display_name = profile.name
        self.subtitle = profile.standing or None
        self.figure = type("Placed", (), {"feet": (top[0], top[1] + FIGURE_HEIGHT)})()
        self.still_there = still_there


def folk_line(profile: FolkProfile, rng: Optional[random.Random] = None) -> str:
    """Something a townsperson says: a line of their class's (and trade's) sentences, now and then a rumour."""
    rng = rng or random
    lines = rumours_for(profile.social_class, profile.is_trader) if rng.random() < RUMOUR_CHANCE else []
    if not lines:
        lines = sentences_for(profile.social_class, profile.is_trader)
    return for_speaker(rng.choice(lines), profile.gender) if lines else "Good day to you."


def say_folk(game_state: 'GameState', speaker: FolkSpeaker, rng: Optional[random.Random] = None) -> None:
    """Open a bubble over the townsperson sitting in the room, with something they say."""
    view = getattr(game_state, "map_view_rect", None) or game_state.screen.get_rect()
    game_state.info_window = RoomSpeech(game_state.screen, speaker, folk_line(speaker.profile, rng), game_state, view)
