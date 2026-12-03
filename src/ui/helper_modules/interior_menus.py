"""Using what is in a room (docs/interiors.md, 3.5): a click on it within reach opens its menu.

    the bed            Rest: the clock to rest by (rest_window.py), as the home's own "Rest" outside
    the chest          Open the Chest: the home's storage (Depot's home chest, HOME_CHEST_SLOTS single slots),
                       in the warehouses' inventory window
    the hearth         Put Out the Fire / Light the Fire (models/interior/room_state.py: its light, flames and
                       crackle go with it)
    a shuttered window Close the Shutters / Open the Shutters (the daylight through it with them)
    the door           Leave
    a stair            Go Upstairs / Go Downstairs (building_entry.climb)
    an inn's counter   Daily Menu (tavern_menu_window.py) and Book a Room (room_booking_window.py), and its
    or innkeeper       innkeeper the same
    an inn's slate     Daily Menu
    a church's         alms chest: Donate Money (church.py's donation menu), dole table: Donate Goods (its feast
                       menu), pricket stand: Light a Candle (VOTIVE_COST, a church donation; models/interior/
                       votives.py), ledger stone: Read (gravestone_window.py's `ledger` design), bell rope: Ring
                       the Bell (once a day, by day: `Game.ring_church_bell`)
    a bench, pew,      Sit Down on its free seat nearest the player (models/interior/seats.py), Stand Up while they
    stool or chair     sit on it; any step gets them up too. A pew keeps its words: Look
    a townsperson      Chat: a line of their class's sentences, or a rumour (room_speech.say_folk)
    sitting
    someone standing   Chat, if their `Use` is `chat`: a line of their `Sentences` in a speech bubble (room_speech.py),
                       only while they are there (`Figure.hours`; the church's priest)
    anything else      with words of its own (a piece's `says`, the font, the pulpit ...): a click says them

`usable_at` finds the thing under a point of the room, `within_reach` whether the player is near enough
(USE_REACH px from where it is reached: the floor in front of it, or under a window), and `show_menu` opens
its menu, a house menu (house_click_menu.HouseMenu) with its name over it. The view marks the thing the
pointer is over (`hovered`).
"""

import datetime
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, List, Optional, Tuple

import pygame

from ...config.constants import TILE_SIZE
from ...models.interior.votives import VOTIVE_COST

if TYPE_CHECKING:
    from ...game_state import GameState

FIGURE_HALF_W, FIGURE_H = 14, 54     # what a click on a figure standing in the room hits, round its feet
USE_REACH = 56                 # px of the room between the player's middle and where a thing is reached from
WINDOW_REACH_DEPTH = 40        # px of floor in front of the back wall a window is reached from

REST, CHEST = "Rest", "Open the Chest"
FIRE_OUT, FIRE_LIGHT = "Put Out the Fire", "Light the Fire"
SHUT, OPEN = "Close the Shutters", "Open the Shutters"
LEAVE = "Leave"
UPSTAIRS, DOWNSTAIRS = "Go Upstairs", "Go Downstairs"
DAILY_MENU, BOOK_ROOM = "Daily Menu", "Book a Room"
DONATE_MONEY, DONATE_GOODS = "Donate Money", "Donate Goods"
LIGHT_CANDLE = "Light a Candle"
READ = "Read"
RING_BELL = "Ring the Bell"
CHAT = "Chat"
SIT, STAND, LOOK = "Sit Down", "Stand Up", "Look"
ALL_TAKEN = "Every seat there is taken."
FAR = "Step closer."
#: The pieces used by a click, by their `use`, and what they are called where the piece has no name
MENU_USES = ("bed", "chest", "hearth", "counter", "alms", "dole", "votive", "read", "bell")
CANDLE_LIT = "You light a candle before St Nicholas and set it on a spike."
NO_SPIKE = "Every spike already holds a candle. Come back when one has burnt down."
NO_COIN = "You have no coin for a candle."
BELL_AT_NIGHT = "The rope is tied up for the night."
BELL_RUNG = "Your arms still ache from the last time. Once a day is enough."
BELL_HOURS = (6.0, 20.0)       # by the sun hour, the rope may be pulled


@dataclass
class Usable:
    """Something in the room that does something: its name, what a click on it hits, where it is reached from."""
    kind: str                  # bed, chest, hearth, window, door, stairs, counter, menu, alms, dole, votive, read,
                               # bell, seat, folk, look
    name: str
    hit: pygame.Rect
    reach: pygame.Rect
    target: Any

    @property
    def display_name(self) -> str:    # for the house menu's title
        return self.name


def usables(interior, moment=None) -> List[Usable]:
    """What in the room does something; at `moment`, without the figures not standing there then."""
    found = []
    for piece in interior.pieces:
        if piece.use in MENU_USES:
            kind = piece.use
        elif piece.seats and piece.image:
            kind = "seat"
        elif piece.says:
            kind = "look"
        else:
            continue
        # Its footprint and what of it stands up above that (`height`: for a picture, the part over its foot)
        hit = pygame.Rect(piece.rect.x, piece.rect.y - piece.height, piece.rect.w, piece.rect.h + piece.height)
        name = piece.name or piece.use.title()
        if kind == "read":                         # a ledger stone: whose it is
            from ...models.epitaphs import epitaph
            buried = epitaph(piece.epitaph)
            name = buried.name if buried is not None else name
        found.append(Usable(kind, name, hit, piece.rect, piece))
    for window in interior.windows:
        if window.shutters:
            reach = pygame.Rect(window.rect.x, interior.floor.top, window.rect.w, WINDOW_REACH_DEPTH)
            found.append(Usable("window", "Shuttered Window", window.rect.inflate(16, 8), reach, window))
    for ex in interior.exits:
        found.append(Usable("door", "Door", ex.rect, ex.rect, ex))
    for stair in interior.stairs:
        found.append(Usable("stairs", "Stairs", stair.rect.inflate(8, 8), stair.rect, stair))
    for thing in interior.wall_uses:                # on the back wall: reached from the floor under it
        reach = pygame.Rect(thing.rect.x, interior.floor.top, thing.rect.w, WINDOW_REACH_DEPTH)
        found.append(Usable(thing.use, "Menu Slate" if thing.use == "menu" else thing.name.title(),
                            thing.rect, reach, thing))
    for figure in interior.figures:
        if not figure.use or not figure.present(moment):
            continue
        x, y = figure.feet
        hit = pygame.Rect(round(x - FIGURE_HALF_W), round(y - FIGURE_H), FIGURE_HALF_W * 2, FIGURE_H)
        found.append(Usable(figure.use, figure.name, hit, hit, figure))
    return found


def usable_at(interior, point: Tuple[float, float], moment=None) -> Optional[Usable]:
    """The thing under a point of the room; the one standing nearest the viewer where they overlap."""
    hits = [u for u in usables(interior, moment) if u.hit.collidepoint(point)]
    return max(hits, key=lambda u: u.reach.bottom) if hits else None


def within_reach(player, usable: Usable) -> bool:
    cx, cy = player.x + player.width / 2, player.y + player.height
    reach = usable.reach
    dx = max(reach.left - cx, 0, cx - reach.right)
    dy = max(reach.top - cy, 0, cy - reach.bottom)
    return (dx * dx + dy * dy) ** 0.5 <= USE_REACH


def screen_to_room(game_map, view_rect: pygame.Rect, pos: Tuple[int, int]) -> Tuple[float, float]:
    """A point on the screen as a point of the room the player is in (the inverse of Camera.apply)."""
    content = view_rect.inflate(-10, -10)
    camera = game_map.interior_camera
    scale = round(TILE_SIZE * camera.zoom) / TILE_SIZE
    return ((pos[0] - content.x + round(camera.x * scale)) / scale,
            (pos[1] - content.y + round(camera.y * scale)) / scale)


def house_of(game_state: 'GameState') -> Optional[Any]:
    """The building on the town map whose inside the player is in, on whichever of its floors."""
    from .building_entry import building_of
    return building_of(game_state.game.game_map)


def options_for(game_state: 'GameState', usable: Usable) -> List[Tuple[str, Callable[[], None]]]:
    rooms = game_state.game.rooms
    room = game_state.game.game_map.interior.name
    if usable.kind == "bed":
        house = house_of(game_state)
        until = None
        if getattr(house, "tavern_class", None):      # a room at an inn: rested in only till it is up
            from ...models.inn_rooms import room_until
            until = room_until(game_state.game.player, house, game_state.date)
            if until is None:
                return []

        def rest():
            from .rest_window import open_rest_window
            open_rest_window(game_state, until)
        return [(REST, rest)]
    if usable.kind == "chest":
        house = house_of(game_state)
        if house is None or game_state.game.depot.warehouse_entry(house.tmx_id) is None:
            return []

        def open_chest():
            from .warehouse_inventory import open_warehouse_inventory
            open_warehouse_inventory(game_state, house, house.tmx_id)
        return [(CHEST, open_chest)]
    if usable.kind == "hearth":
        lit = rooms.fire_lit(room)

        def fire():
            rooms.set_fire(room, not lit)
            game_state.show_hint("You let the fire die down." if lit else "You stir the embers back into a fire.")
        return [(FIRE_OUT if lit else FIRE_LIGHT, fire)]
    if usable.kind == "window":
        shut = rooms.shutters_shut(room, usable.target.id)

        def shutters():
            rooms.toggle_shutters(room, usable.target.id)
        return [(OPEN if shut else SHUT, shutters)]
    if usable.kind == "door":
        def leave():
            from .building_entry import leave_building
            leave_building(game_state, usable.target)
        return [(LEAVE, leave)]
    if usable.kind in ("counter", "menu"):
        house = house_of(game_state)
        if house is None or not getattr(house, "tavern_class", None):
            return []

        def menu():
            from .tavern_menu_window import open_tavern_menu
            open_tavern_menu(game_state, house)

        def book():
            from .room_booking_window import open_room_booking
            open_room_booking(game_state, house)
        return [(DAILY_MENU, menu)] + ([(BOOK_ROOM, book)] if usable.kind == "counter" else [])
    if usable.kind in ("alms", "dole"):
        church = house_of(game_state)
        if church is None or not hasattr(church, "open_donation_menu"):
            return []
        if usable.kind == "alms":
            return [(DONATE_MONEY, lambda: church.open_donation_menu(game_state, None))]
        return [(DONATE_GOODS, lambda: church.open_feast_menu(game_state))]
    if usable.kind == "votive":
        return [(f"{LIGHT_CANDLE} ({VOTIVE_COST} coin)", lambda: light_candle(game_state, usable.target))]
    if usable.kind == "read":
        def read():
            from .gravestone_window import open_ledger
            open_ledger(game_state, usable.target)
        return [(READ, read)]
    if usable.kind == "bell":
        return [(RING_BELL, lambda: ring_bell(game_state))]
    if usable.kind == "chat":
        def chat():
            from .room_speech import say
            say(game_state, usable.target)
        return [(CHAT, chat)]
    if usable.kind == "seat":
        return seat_options(game_state, usable.target)
    if usable.kind == "folk":
        def chat_folk():
            from .room_speech import say_folk
            say_folk(game_state, usable.target)
        return [(CHAT, chat_folk)]
    if usable.kind == "stairs":
        def go():
            from .building_entry import climb
            climb(game_state, usable.target)
        return [(UPSTAIRS if usable.target.way == "up" else DOWNSTAIRS, go)]
    return []


def seat_options(game_state: 'GameState', piece) -> List[Tuple[str, Callable[[], None]]]:
    """A seat piece's menu: Stand Up if the player sits on it, else Sit Down; and Look if it has words."""
    game_map = game_state.game.game_map
    seated = game_map.seated
    interior = game_map.interior
    from ...models.interior.seats import seats_on
    mine = seated is not None and any(seat.key == seated.seat.key for seat in seats_on(interior, piece))
    options: List[Tuple[str, Callable[[], None]]] = []
    if mine:
        options.append((STAND, lambda: game_map.stand_up(game_state.date)))
    else:
        options.append((SIT, lambda: sit_down(game_state, piece)))
    if piece.says:
        options.append((LOOK, lambda: game_state.show_hint(piece.says)))
    return options


def taken_seats(game_state: 'GameState') -> List[int]:
    """The seats of the room that are the townsfolk's now, those they are walking to included
    (models/interior/seated_folk.py)."""
    game_map = game_state.game.game_map
    from ..layout_modules.interior_view import crowd_of
    crowd = crowd_of(game_map.interior)
    if crowd is None or getattr(game_state, "date", None) is None:
        return []
    return crowd.taken(game_state.date, getattr(game_map, "sitting_log", None))


def sit_down(game_state: 'GameState', piece) -> bool:
    """Sit the player on `piece`'s free seat nearest them. Whether they sat; if not, they are told why."""
    from ...models.interior.seats import free_seat_near, seats_on
    game_map = game_state.game.game_map
    seats = seats_on(game_map.interior, piece)
    taken = {f"{game_map.interior.name}:{index}" for index in taken_seats(game_state)}
    seat = free_seat_near(seats, game_map.map_player.feet, taken)
    if seat is None:
        game_state.show_hint(ALL_TAKEN)
        return False
    game_map.sit(seat, game_state.date)
    return True


def light_candle(game_state: 'GameState', stand) -> bool:
    """Light a votive candle on the room's pricket stand `stand` for VOTIVE_COST, booked as a church donation
    (its reputation too); it burns VOTIVE_HOURS. Whether one was lit; if not, the player is told why."""
    from ...models.interior.votives import VOTIVE_HOURS, candles_now, free_places
    game = game_state.game
    room = game.game_map.interior.name
    places = len(stand.votives)
    now = game_state.date
    free = free_places(candles_now(game.rooms.votives(room, now), now, places, seed=room), places)
    if not free:
        game_state.show_hint(NO_SPIKE)
        return False
    if not game.depot.book_donation(VOTIVE_COST, category="Church Donations"):
        game_state.show_hint(NO_COIN)
        return False
    from ..transaction_feedback import on_money_donated
    on_money_donated(game_state, VOTIVE_COST)
    gain = game.merchant_rank.record_gift(VOTIVE_COST)
    game.rooms.light_votive(room, free[0], now + datetime.timedelta(hours=VOTIVE_HOURS))
    game_state.log_event("DONATION", f"Lit a candle in the church for {VOTIVE_COST}g (reputation +{gain:.2f})")
    game_state.show_hint(CANDLE_LIT)
    return True


def ring_bell(game_state: 'GameState') -> bool:
    """Pull the bell rope: the church's bell over the town, once a game day, by day only. Whether it rang."""
    from ...models.daylight import sun_hour
    game = game_state.game
    room = game.game_map.interior.name
    now = game_state.date
    if not BELL_HOURS[0] <= sun_hour(now) < BELL_HOURS[1]:
        game_state.show_hint(BELL_AT_NIGHT)
        return False
    if game.rooms.bell_rung_on(room) == now.date():
        game_state.show_hint(BELL_RUNG)
        return False
    game.rooms.ring_bell(room, now.date())
    game.ring_church_bell()
    game_state.log_event("CHURCH", "Rang the church bell")
    return True


def show_menu(game_state: 'GameState', usable: Usable, click_pos: Tuple[int, int]) -> bool:
    """Open the thing's menu if the player can reach it, else say to step closer. Whether it took the click.
    A thing only looked at says its words wherever the player stands."""
    from .house_click_menu import HouseMenu
    if usable.kind == "look":
        game_state.show_hint(usable.target.says)
        return True
    player = game_state.game.game_map.map_player
    if not within_reach(player, usable):
        game_state.show_hint(FAR)
        return True
    options = options_for(game_state, usable)
    if not options:
        return False
    actions = dict(options)

    def callback(option: str) -> None:
        game_state.info_window = None
        game_state.active_house_menu = None
        action = actions.get(option)
        if action is not None:
            action()

    game_state.info_window = HouseMenu(game_state.screen, usable, [label for label, _ in options], game_state.font,
                                       game_state, click_pos=click_pos, callback=callback)
    return True


def folk_at(game_state: 'GameState', point: Tuple[float, float]) -> Optional[Usable]:
    """The townsperson sitting under a point of the room, the one nearest the viewer where they overlap."""
    game_map = game_state.game.game_map
    moment = getattr(game_state, "date", None)
    from ..layout_modules.interior_view import room_people
    from .room_speech import FolkSpeaker, folk_profile
    hits = []
    for folk in room_people(game_map.interior, moment, game_map)[0]:
        hx, hy = folk.pose.hip
        left, top = folk.seat.hip[0] - hx, folk.seat.hip[1] - hy
        painted = folk.pose.surface.get_bounding_rect().move(round(left), round(top))
        if painted.collidepoint(point):
            hits.append((folk, painted))
    if not hits:
        return None
    folk, painted = max(hits, key=lambda hit: hit[0].seat.sort_y)
    interior, room, seat_key = game_map.interior, game_map.interior.name, folk.seat.key
    profile = folk_profile(folk.folder)

    def still_there() -> bool:
        from ..layout_modules.interior_view import room_people as people
        now = getattr(game_state, "date", None)
        return any(f.seat.key == seat_key and f.folder == folk.folder
                   for f in people(game_map.interior, now, game_map)[0]) and game_map.interior.name == room

    speaker = FolkSpeaker(profile, interior, (painted.centerx, painted.top), still_there)
    return Usable("folk", profile.name, painted, painted, speaker)


def _thing_at(game_state: 'GameState', point: Tuple[float, float]) -> Optional[Usable]:
    """Whoever sits under the point, else the thing there."""
    game_map = game_state.game.game_map
    return folk_at(game_state, point) or usable_at(game_map.interior, point, getattr(game_state, "date", None))


def handle_click(game_state: 'GameState', pos: Tuple[int, int], view_rect: pygame.Rect) -> bool:
    """A click on the room in `view_rect`: the menu of what it hit. Whether it took the click."""
    game_map = game_state.game.game_map
    usable = _thing_at(game_state, screen_to_room(game_map, view_rect, pos))
    return usable is not None and show_menu(game_state, usable, pos)


def hovered(game_state: 'GameState', view_rect: pygame.Rect) -> Optional[Usable]:
    """What the pointer is over in the room, if anything."""
    game_map = game_state.game.game_map
    pos = pygame.mouse.get_pos()
    if not view_rect.inflate(-10, -10).collidepoint(pos):
        return None
    return _thing_at(game_state, screen_to_room(game_map, view_rect, pos))
