"""Live chickens as things the player carries: in the hands, or put away in a storage.

A chicken of the player's farm that is not in a pen is in the farm's crate
(src/sim/farm/farm.py) and lies in a slot of its own in the depot
(``Depot.carry_bird``, ``store_bird``): in a hand, or in a storage's free slot,
from which it is carried out at the warehouse like any good
(warehouse_inventory). Bought from the farmer or picked up out of a pen, it
goes into a free hand; with both hands full the player is asked whether to put
it in a storage instead (the first in the priority list with a free slot,
named) or to call it off (``ChoiceWindow``), and with no room anywhere it is
not bought or picked up. Only the chickens in the hands can be let out in a
pen or sold back to the farmer.

In the inventory windows such a slot shows that very chicken (``bird_icon``:
its standing frame, in its head, tail and colours, a chick paler), and its
tooltip says what it is (``bird_words``).
"""
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Optional, Tuple

import pygame

from ...models.depot import START
from .info_window import InfoWindow

if TYPE_CHECKING:
    from ...game_state import GameState

STORE_OPTION = "Store It"
CANCEL_OPTION = "Cancel"
#: How finely a chick's paleness is drawn in the icons (each step made once)
YOUTH_STEPS = 8

_icons: Dict[Tuple[str, str, str, int, int], pygame.Surface] = {}


class ChoiceWindow(InfoWindow):
    """An ``InfoWindow`` whose buttons call back: ``on_choice`` gets the option clicked, after the
    window has closed; Escape closes it as the last option (the cancel) would."""

    def __init__(self, screen: pygame.Surface, message: str, options: List[str], font: pygame.font.Font,
                 game, on_choice: Callable[[str], None]) -> None:
        super().__init__(screen, message, options, font, game)
        self.on_choice = on_choice

    def _choose(self, option: str) -> None:
        game_state = self.game.state if self.game is not None else None
        if game_state is not None and game_state.info_window is self:
            game_state.info_window = None
        self.on_choice(option)

    def handle_click(self, pos: Tuple[int, int]) -> Optional[str]:
        option = super().handle_click(pos)
        if option is not None:
            self._choose(option)
        return None

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._choose(self.options[-1])
        elif event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._choose(self.options[0])


# -- what a carried chicken looks like and is -----------------------------------------------

def _hen_view(game, bird_id: int):
    from ...models.player_farm import FarmHenView
    farm = getattr(game, "farm", None)
    bird = farm.birds.get(bird_id) if farm is not None else None
    return FarmHenView(bird, farm) if bird is not None else None


def bird_icon(game, bird_id: int, size: int) -> Optional[pygame.Surface]:
    """The chicken standing, as it looks now (a chick paler), in whole pixels fitting `size`."""
    view = _hen_view(game, bird_id)
    if view is None:
        return None
    look = view.look
    youth = round(max(0.0, min(1.0, view.youth(game.state.date))) * YOUTH_STEPS)
    key = (look.head, look.tail, look.colour, youth, size)
    if key not in _icons:
        from ...models.figurines.animals import chicken_look
        frame = chicken_look.standing(look.head, look.tail, look.colour, youth / YOUTH_STEPS)
        frame = frame.subsurface(frame.get_bounding_rect()).copy()
        zoom = max(1, size // max(frame.get_width(), frame.get_height()))
        _icons[key] = pygame.transform.scale(frame, (frame.get_width() * zoom, frame.get_height() * zoom))
    return _icons[key]


def bird_name(game, bird_id: int) -> str:
    """"Hen", "Young rooster", "Chick"...: the chicken's stage of life."""
    view = _hen_view(game, bird_id)
    return view.stage(game.state.date) if view is not None else "Chicken"


def bird_words(game, bird_id: int) -> str:
    """A line on a carried chicken: what it is, its colour, how it is doing."""
    from ...models.chickens import COLOUR_NAMES
    view = _hen_view(game, bird_id)
    if view is None:
        return "Chicken"
    colour = COLOUR_NAMES.get(view.look.colour, view.look.colour)
    state = view.bird.neglect(view.config).lower()
    return f"{view.stage(game.state.date)}, {colour.lower()}  ·  {state}"


def storage_name(game, key: Any) -> str:
    """What the player calls a storage: the uncle's shop for the starting storage, else the warehouse's name."""
    if key == START:
        from ...models.intro import SHOP_NAME
        return SHOP_NAME
    from ...models.institutions.warehouse import Warehouse
    for house in game.game_map.tmx_map.houses:
        if isinstance(house, Warehouse) and house.tmx_id == key:
            return house.display_name or (house.name or "Warehouse").split('_')[0]
    return "your warehouse"


# -- taking one ------------------------------------------------------------------------------

def take_bird(game_state: 'GameState', what: str, act: Callable[[], Any],
              on_done: Optional[Callable[[Any], None]] = None) -> None:
    """Take a chicken somewhere to keep it: `act` buys or catches it (a farm ``Outcome`` whose ``amount``
    or, failing that, whose bird is the one taken), and the bird goes into a free hand; with the hands
    full the player is first asked whether it may go into a storage instead, and with no room anywhere
    `act` is never called. `what` names the bird in the words ("hen", "rooster", "chicken"); `on_done`
    gets the outcome of an act that went through."""
    game = game_state.game
    depot = game.depot

    def carry_out(key: Any) -> None:
        outcome = act()
        if not outcome:
            game_state.show_warning(outcome.message)
            return
        bird_id = int(outcome.amount)
        if key is None:
            depot.carry_bird(bird_id)
            game_state.show_warning(f"You carry the {what} in your hands. Let it out in one of your pens "
                                    f"before it goes thirsty.")
        else:
            depot.store_bird(bird_id, key)
            game_state.show_warning(f"The {what} is put away in {storage_name(game, key)}. Carry it out "
                                    f"from there and let it out in a pen before it goes thirsty.")
        game.farm_map.sync(game_state.date)
        if on_done is not None:
            on_done(outcome)

    if depot.has_hand_free():
        carry_out(None)
        return
    key = depot.storage_for_bird()
    if key is None:
        game_state.show_warning(f"Your hands are full, and there is no free slot in your storages for a {what}.")
        return
    name = storage_name(game, key)

    def chosen(option: str) -> None:
        if option == STORE_OPTION:
            carry_out(key)

    game_state.info_window = ChoiceWindow(
        game_state.screen,
        f"**Your hands are full**\nThere is no room to carry the {what}.\n"
        f"Put it in {name} instead, or call it off?",
        [STORE_OPTION, CANCEL_OPTION], game_state.font, game, chosen)
    game_state.active_house_menu = None
