"""Going into a building and out again, and up and down its stairs (docs/interiors.md, 3.2;
docs/interior_grey_griffin.md, 5).

`Doorways.update` is called every frame the map runs: outside, it takes the player in when they walk
into the door of a building with an inside (models/interior/doorways.py, an inn only in its hours or
to a guest); inside, it takes them out when they walk out through the gap in the front wall
(`InteriorMap.exit_at`), and to another floor when they walk into a stair's foot or head
(`InteriorMap.stair_at`, `climb`). It also sets which doors inside stand shut (`settle_doors`, by their
locks, models/interior/locks.py) and says why when the player pushes against one; a door they may pass
stands shut until they come up to it (`OPEN_REACH_PX`), opens with a door's sound and shuts behind them
with another once they are `SHUT_REACH_PX` away. The house menu's
"Enter" goes in at once (`enter_building`). Going in or out, the screen fades in from black, as after
the loading screen, and a door sounds; on a stair it fades in quicker (`STAIR_FADE_S`), with the
sound of the stair if there is one (`stairs_*` in assets/sound).
"""

import glob
import os
import random
from typing import TYPE_CHECKING, Any, List, Optional

import pygame

from ...config.constants import DOOR_VOLUME
from ...models import inn_rooms
from ...models.interior.doorways import NIGHT_PORTER, is_open, walks_into, why_not_enter as rules_why_not
from ...models.interior.interior_map import InnerDoor, InteriorMap, Stair, exists, interior_named
from ...models.interior.locks import why_shut

if TYPE_CHECKING:
    from ...game_state import GameState

ENTER_OPTION = "Enter"
NOT_WHILE_BUILDING = "Close the build mode first."
STAIR_FADE_S = 0.35            # the fade on going up or down a stair, shorter than the door's
PUSH_PX = 3                    # how near a shut door the feet box must come to count as pushing it
OPEN_REACH_PX = 12             # how near a door they may pass the feet box comes before it opens
SHUT_REACH_PX = 24             # and how far off it before it shuts behind them again


def interior_of(house: Any) -> Optional[InteriorMap]:
    """The inside of `house`, or None if it has none (or its file is missing)."""
    name = getattr(house, "interior", "")
    return interior_named(name) if exists(name) else None


def entrance(house: Any) -> Optional[Any]:
    """The door a building is gone into by: its first usable front door."""
    return next((door for door in getattr(house, "doors", ()) if door.is_usable), None)


def has_room_at(game_state: 'GameState', house: Any) -> bool:
    """Whether the player holds a room at this inn now (models/inn_rooms.py)."""
    player, date = getattr(game_state.game, "player", None), getattr(game_state, "date", None)
    if player is None or date is None or house is None:
        return False
    return inn_rooms.room_until(player, house, date) is not None


def why_not_enter(game_state: 'GameState', house: Any) -> Optional[str]:
    if getattr(game_state, "farm_build", None) is not None:
        return NOT_WHILE_BUILDING
    lost_sheep = getattr(game_state.game, "lost_sheep", None)
    date = getattr(game_state, "date", None)
    return rules_why_not(house, leading_sheep=bool(lost_sheep is not None and lost_sheep.leading),
                         hour=date.hour if date is not None else None,
                         has_room=has_room_at(game_state, house))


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
    settle_doors(game_state)                # as they are on coming in, without a sound
    _cross_threshold(game)
    date = getattr(game_state, "date", None)
    if date is not None and not is_open(house, date.hour):
        game_state.show_hint(NIGHT_PORTER)        # an inn after hours: only a guest gets this far
    # The first time into a home of their own, how it is used (how_to_sheet.py); the game waits behind it
    if getattr(house, "buy_price", None) is not None:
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


def building_of(game_map: Any) -> Optional[Any]:
    """The building on the town map whose inside (on whichever floor) the player is in."""
    interior = getattr(game_map, "interior", None)
    if interior is None:
        return None
    houses = getattr(getattr(game_map, "tmx_map", None), "houses", ())
    return next((h for h in houses if getattr(h, "interior", "") == interior.building), None)


def settle_doors(game_state: 'GameState', sound: bool = False) -> None:
    """Shut the doors of the floor the player is on that will not let them through; open the others the
    player has come up to and shut those they have left behind, with a door's sound if `sound`."""
    game_map = game_state.game.game_map
    interior = game_map.interior
    if interior is None or not interior.doors:
        return
    booked = has_room_at(game_state, building_of(game_map))
    interior.shut_doors = {door.id for door in interior.doors
                           if why_shut(door.lock, room_booked=booked, says=door.says) is not None}
    box = _feet_box(game_map.map_player, interior.tile_size)
    opened = set()
    for door in interior.doors:
        if door.id in interior.shut_doors:
            continue
        reach = SHUT_REACH_PX if door.id in interior.open_doors else OPEN_REACH_PX
        if door.rect.inflate(reach * 2, reach * 2).colliderect(box):
            opened.add(door.id)
    if sound and opened != interior.open_doors:
        _play(getattr(game_state.game, "door_sounds", None))
    interior.open_doors = opened


def door_reason(game_state: 'GameState', door: InnerDoor) -> Optional[str]:
    """Why `door` stays shut to the player, or None."""
    booked = has_room_at(game_state, building_of(game_state.game.game_map))
    return why_shut(door.lock, room_booked=booked, says=door.says)


def climb(game_state: 'GameState', stair: Stair) -> bool:
    """Take the player up or down `stair` to the floor it leads to. Whether they went."""
    if not exists(stair.to):
        return False
    game = game_state.game
    game_state.info_window = None
    game.game_map.change_floor(interior_named(stair.to), stair.arrive)
    settle_doors(game_state)
    _fade(game, STAIR_FADE_S)
    _play(_stair_sounds())
    return True


def _feet_box(player: Any, tile: int) -> pygame.Rect:
    height = tile / 2 - 2
    x, y = player.feet
    return pygame.Rect(round(x - tile / 2), round(y - height), tile, round(height))


def pushed_door(interior: InteriorMap, player: Any) -> Optional[InnerDoor]:
    """The shut door the player is walking up against, if any."""
    if not (player.vel_x or player.vel_y):
        return None
    box = _feet_box(player, interior.tile_size).inflate(PUSH_PX * 2, PUSH_PX * 2)
    return next((door for door in interior.doors
                 if door.id in interior.shut_doors and door.rect.colliderect(box)), None)


def _cross_threshold(game: Any) -> None:
    """The screen fades in from black, and a door sounds."""
    _fade(game)
    _play(getattr(game, "door_sounds", None))


def _fade(game: Any, seconds: Optional[float] = None) -> None:
    """Fade in from black, over `seconds` or the game's usual fade."""
    screen = getattr(game, "screen", None)
    if screen is not None and hasattr(game, "fade_in_from"):
        cover = pygame.Surface(screen.get_size())
        cover.fill((0, 0, 0))
        if seconds is None:
            game.fade_in_from(cover)
        else:
            game.fade_in_from(cover, seconds)


def _play(sounds: Optional[List[Any]]) -> None:
    if sounds and pygame.mixer.get_init():
        channel = pygame.mixer.find_channel()
        if channel:
            channel.set_volume(DOOR_VOLUME)
            channel.play(random.choice(sounds))


_stairs: Optional[List[Any]] = None


def _stair_sounds() -> List[Any]:
    """The `stairs_*` sounds in assets/sound, loaded once; none yet means a silent stair."""
    global _stairs
    if _stairs is None:
        _stairs = []
        if pygame.mixer.get_init():
            for path in sorted(glob.glob(os.path.join("assets", "sound", "stairs_*"))):
                try:
                    _stairs.append(pygame.mixer.Sound(path))
                except pygame.error:
                    pass
    return _stairs


class Doorways:
    """Watches the player walk into a door with an inside, or out of the one they are in."""

    def __init__(self, houses: List[Any]) -> None:
        self.houses: List[Any] = [house for house in houses
                                  if getattr(house, "interior", "") and exists(house.interior) and entrance(house)]
        #: The building the player was last refused at; asked again only once they have stepped away
        self._refused: Optional[Any] = None
        #: The door inside the player was last told was shut; told again only once they have let go of it
        self._pushed: Optional[int] = None

    def update(self, game_state: 'GameState') -> None:
        game_map = game_state.game.game_map
        player = game_map.map_player
        if game_map.inside:
            interior = game_map.interior
            settle_doors(game_state, sound=True)
            if interior.exit_at(player.feet) is not None:
                leave_building(game_state)
                return
            stair = interior.stair_at(player.feet)
            if stair is not None and stair.walked_into((player.vel_x, player.vel_y)):
                climb(game_state, stair)
                return
            door = pushed_door(interior, player)
            if door is not None and door.id != self._pushed:
                reason = door_reason(game_state, door)
                if reason:
                    game_state.show_hint(reason)
            self._pushed = door.id if door is not None else None
            return
        velocity = (player.vel_x, player.vel_y)
        for house in self.houses:
            if walks_into(entrance(house), player.feet, velocity):
                if self._refused is not house and not enter_building(game_state, house):
                    self._refused = house
                return
        self._refused = None
