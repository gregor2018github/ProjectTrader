"""Going into a building and out again (docs/interiors.md, 3.2).

`Doorways.update` is called every frame the map runs: outside, it takes the player in when they walk
into the door of a building with an inside (models/interior/doorways.py); inside, it takes them out
when they walk out through the gap in the front wall (`InteriorMap.exit_at`). The house menu's
"Enter" goes in at once (`enter_building`). Either way the screen fades in from black, as after the
loading screen, and a door sounds.
"""

import random
from typing import TYPE_CHECKING, Any, List, Optional

import pygame

from ...config.constants import DOOR_VOLUME
from ...models.interior.doorways import walks_into, why_not_enter as rules_why_not
from ...models.interior.interior_map import InteriorMap, exists, interior_named

if TYPE_CHECKING:
    from ...game_state import GameState

ENTER_OPTION = "Enter"
NOT_WHILE_BUILDING = "Close the build mode first."


def interior_of(house: Any) -> Optional[InteriorMap]:
    """The inside of `house`, or None if it has none (or its file is missing)."""
    name = getattr(house, "interior", "")
    return interior_named(name) if exists(name) else None


def entrance(house: Any) -> Optional[Any]:
    """The door a building is gone into by: its first usable front door."""
    return next((door for door in getattr(house, "doors", ()) if door.is_usable), None)


def why_not_enter(game_state: 'GameState', house: Any) -> Optional[str]:
    if getattr(game_state, "farm_build", None) is not None:
        return NOT_WHILE_BUILDING
    lost_sheep = getattr(game_state.game, "lost_sheep", None)
    return rules_why_not(house, leading_sheep=bool(lost_sheep is not None and lost_sheep.leading))


def can_offer_enter(game_state: 'GameState', house: Any) -> bool:
    """Whether the house menu offers "Enter": a building with an inside the player may go into."""
    return (interior_of(house) is not None and entrance(house) is not None
            and why_not_enter(game_state, house) is None)


def enter_building(game_state: 'GameState', house: Any) -> bool:
    """Take the player into `house`; if they may not go in, say why. Whether they went in."""
    interior, door = interior_of(house), entrance(house)
    if interior is None or door is None:
        return False
    reason = why_not_enter(game_state, house)
    if reason is not None:
        game_state.show_hint(reason)
        return False
    game_state.info_window = None
    game_state.active_house_menu = None
    game_state.tool = None                  # tools are for the town; they are put away at the door
    game = game_state.game
    game.game_map.enter_interior(interior, door.step, door.facing_out)
    _cross_threshold(game)
    # The first time in, how a home is used (how_to_sheet.py); the game waits behind it
    from .how_to_sheet import HOME, show_once
    show_once(game_state, HOME)
    return True


def leave_building(game_state: 'GameState') -> None:
    """Take the player back out onto the step of the door they went in by."""
    game = game_state.game
    if not game.game_map.inside:
        return
    game_state.info_window = None
    game.game_map.leave_interior()
    _cross_threshold(game)


def _cross_threshold(game: Any) -> None:
    """The screen fades in from black, and a door sounds."""
    screen = getattr(game, "screen", None)
    if screen is not None and hasattr(game, "fade_in_from"):
        cover = pygame.Surface(screen.get_size())
        cover.fill((0, 0, 0))
        game.fade_in_from(cover)
    sounds = getattr(game, "door_sounds", None)
    if sounds and pygame.mixer.get_init():
        channel = pygame.mixer.find_channel()
        if channel:
            channel.set_volume(DOOR_VOLUME)
            channel.play(random.choice(sounds))


class Doorways:
    """Watches the player walk into a door with an inside, or out of the one they are in."""

    def __init__(self, houses: List[Any]) -> None:
        self.houses: List[Any] = [house for house in houses
                                  if getattr(house, "interior", "") and exists(house.interior) and entrance(house)]
        #: The building the player was last refused at; asked again only once they have stepped away
        self._refused: Optional[Any] = None

    def update(self, game_state: 'GameState') -> None:
        game_map = game_state.game.game_map
        player = game_map.map_player
        if game_map.inside:
            if game_map.interior.exit_at(player.feet) is not None:
                leave_building(game_state)
            return
        velocity = (player.vel_x, player.vel_y)
        for house in self.houses:
            if walks_into(entrance(house), player.feet, velocity):
                if self._refused is not house and not enter_building(game_state, house):
                    self._refused = house
                return
        self._refused = None
