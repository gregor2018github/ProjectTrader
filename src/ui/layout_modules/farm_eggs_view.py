"""The eggs lying in the pens of the player's farm: drawn on the ground, hovered and picked up.

A hen of the player's farm lays on the ground of her pen (``Farm.place_egg``
gives each egg its spot, in tiles); the egg lies there until it is picked up,
spoils, or a broody hen sits on it (then it is under her and not shown). Each
is drawn as a small egg, painted by code (``egg_sprite``: a shaded oval over a
soft shadow, ``EGG_TILES`` wide, its shell one of ``SHELLS`` by its mother),
sorted in with everything else by where it lies. Like goods on the ground
(ground_items_view.py) it is clicked when the player is near, which opens a
small menu: "Pick Up" takes it, "Pick Up All" every egg lying within
``GATHER_TILES``. Picked up, an egg is a loose egg in the hands (a slot of up to
a dozen, ``Depot.sync_loose_eggs``); each whole dozen is packed into a unit of
Eggs at once (``Farm.pick_up_eggs``). ``MapFarmEgg`` is what the map's hovering
and menus see of an egg.

The map finds the farm by ``GameMap.farm_source`` (set by ``Game``).
"""

from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

import pygame

if TYPE_CHECKING:
    from ...game_state import GameState
    from ...sim.farm.eggs import Egg

#: How wide an egg is drawn, in tiles
EGG_TILES = 0.24
#: How much taller than wide
EGG_ASPECT = 1.28
#: The shells, by the mother (her id): white, cream, light brown, brown
SHELLS = ((244, 238, 224), (236, 218, 184), (214, 174, 128), (178, 128, 84))
#: How many times larger an egg is drawn before it is smoothed down
SUPERSAMPLE = 4
#: An egg is hovered within this many screen pixels of its picture, it being so small
HOVER_PAD = 6
#: How far from the player's middle "Pick Up All" gathers, in tiles
GATHER_TILES = 2.5
PICK_UP_OPTION = "Pick Up"
PICK_UP_ALL_OPTION = "Pick Up All"
SHADOW = (0, 0, 0, 80)

_sprites: Dict[Tuple[int, int], pygame.Surface] = {}


def shell_of(egg: 'Egg') -> int:
    """Which of ``SHELLS`` an egg's shell is: its mother's, the same for all her eggs."""
    return (egg.mother * 7919) % len(SHELLS)


def egg_sprite(shell: int, width: int) -> pygame.Surface:
    """An egg `width` pixels wide over its shadow, kept once made."""
    width = max(3, int(width))
    key = (shell, width)
    sprite = _sprites.get(key)
    if sprite is None:
        sprite = _paint_egg(SHELLS[shell % len(SHELLS)], width)
        _sprites[key] = sprite
    return sprite


def _shade(colour: Tuple[int, int, int], factor: float) -> Tuple[int, int, int]:
    if factor >= 1.0:
        return tuple(min(255, round(c + (255 - c) * (factor - 1.0))) for c in colour)
    return tuple(max(0, round(c * factor)) for c in colour)


def _paint_egg(shell: Tuple[int, int, int], width: int) -> pygame.Surface:
    """An egg standing a little tilted, lit from the upper left, painted large and smoothed down."""
    k = SUPERSAMPLE
    w = width * k
    h = round(width * EGG_ASPECT) * k
    shadow_h = max(2 * k, w // 3)
    big = pygame.Surface((w + 2 * k, h + shadow_h // 2 + 2 * k), pygame.SRCALPHA)
    body = pygame.Rect(k, k, w, h)
    pygame.draw.ellipse(big, SHADOW, (k + w * 0.05, big.get_height() - shadow_h - k, w * 1.0, shadow_h))
    pygame.draw.ellipse(big, _shade(shell, 0.62), body)                         # the outline
    inner = body.inflate(-2 * k, -2 * k)
    pygame.draw.ellipse(big, _shade(shell, 0.86), inner)                        # the shaded side
    lit = pygame.Rect(inner.x, inner.y, round(inner.width * 0.82), round(inner.height * 0.86))
    pygame.draw.ellipse(big, shell, lit)                                        # the lit body
    shine = pygame.Rect(inner.x + inner.width * 0.22, inner.y + inner.height * 0.16,
                        max(k, inner.width * 0.26), max(k, inner.height * 0.24))
    pygame.draw.ellipse(big, _shade(shell, 1.55), shine)                        # the shine
    size = (width + 2, round(big.get_height() / k))
    return pygame.transform.smoothscale(big, size)


class MapFarmEgg:
    """An egg lying in a pen as the map's hovering and menus see it."""

    is_hidden = False
    display_name = "Egg"
    subtitle = None

    def __init__(self, egg: 'Egg', tile: int) -> None:
        self.egg = egg
        self.tile = tile

    @property
    def world_pos(self) -> Tuple[float, float]:
        """Where its foot touches the ground, in world pixels."""
        return self.egg.spot[0] * self.tile, self.egg.spot[1] * self.tile

    @property
    def y_sort(self) -> float:
        return self.world_pos[1]

    @property
    def collision_rect(self) -> pygame.Rect:
        x, y = self.world_pos
        half = EGG_TILES * self.tile / 2
        return pygame.Rect(round(x - half), round(y - half), round(half * 2), round(half))


_views: Dict[int, MapFarmEgg] = {}


def lying_eggs(game_map) -> List['Egg']:
    source = getattr(game_map, "farm_source", None)
    farm = source() if source is not None else None
    return farm.lying_eggs() if farm is not None else []


def map_eggs(game_map) -> List[MapFarmEgg]:
    """The eggs lying in the pens, each the same ``MapFarmEgg`` from frame to frame."""
    tile = game_map.tmx_map.tile_size
    found = []
    for egg in lying_eggs(game_map):
        view = _views.get(id(egg))
        if view is None or view.egg is not egg:
            view = _views[id(egg)] = MapFarmEgg(egg, tile)
        found.append(view)
    if len(_views) > len(found) * 2 + 32:
        alive = {id(view.egg) for view in found}
        for key in [k for k in _views if k not in alive]:
            del _views[key]
    return found


def _sprite_and_pos(view: MapFarmEgg, camera) -> Tuple[pygame.Surface, Tuple[float, float]]:
    sprite = egg_sprite(shell_of(view.egg), round(EGG_TILES * view.tile * camera.zoom))
    sx, sy = camera.apply(*view.world_pos)
    return sprite, (sx - sprite.get_width() / 2, sy - sprite.get_height() + sprite.get_height() * 0.2)


def farm_egg_entries(game_map, offset_x: int, offset_y: int) -> List[dict]:
    """The eggs in view, as entries of the map's render queue."""
    camera = game_map.camera
    entries = []
    for view in map_eggs(game_map):
        sprite, (x, y) = _sprite_and_pos(view, camera)
        x, y = x + offset_x, y + offset_y
        if (x + sprite.get_width() < offset_x or x > offset_x + camera.screen_width
                or y + sprite.get_height() < offset_y or y > offset_y + camera.screen_height):
            continue
        entries.append({'sprite': sprite, 'pos': (x, y), 'y_sort': view.y_sort, 'owner': view})
    return entries


def get_hovered_farm_egg(mouse_pos: Tuple[int, int], game_map, view_rect: pygame.Rect) -> Optional[MapFarmEgg]:
    """The egg under the mouse (give or take ``HOVER_PAD``) within the player's reach, the front-most."""
    from ..helper_modules.house_click_menu import is_player_near
    map_content_rect = view_rect.inflate(-10, -10)
    if not map_content_rect.collidepoint(mouse_pos):
        return None
    camera = game_map.camera
    player = game_map.map_player
    hovered = None
    for view in map_eggs(game_map):
        if not is_player_near(player, view):
            continue
        sprite, (x, y) = _sprite_and_pos(view, camera)
        rect = sprite.get_rect(topleft=(map_content_rect.x + x, map_content_rect.y + y)).inflate(
            2 * HOVER_PAD, 2 * HOVER_PAD)
        if not rect.collidepoint(mouse_pos):
            continue
        if hovered is None or view.y_sort >= hovered.y_sort:
            hovered = view
    return hovered


def eggs_in_reach(game_state: 'GameState') -> List['Egg']:
    """The eggs lying within ``GATHER_TILES`` of the player's middle, the nearest first."""
    game_map = game_state.game.game_map
    player = game_map.map_player
    tile = game_map.tmx_map.tile_size
    px, py = (player.x + player.width / 2) / tile, (player.y + player.height) / tile
    found = [((e.spot[0] - px) ** 2 + (e.spot[1] - py) ** 2, i, e) for i, e in enumerate(lying_eggs(game_map))]
    return [egg for distance, _, egg in sorted(found) if distance <= GATHER_TILES ** 2]


def egg_icon(size: int) -> pygame.Surface:
    """An egg's picture for the popups and the hands' slot, `size` pixels high."""
    return egg_sprite(1, max(3, round(size / EGG_ASPECT)))


def pick_up(game_state: 'GameState', eggs: List['Egg']) -> int:
    """Pick eggs up into the player's hands, as many as there is room for; returns how many were taken,
    shows them rising over the cursor and says when the hands are full."""
    from ..transaction_feedback import GOODS_RECEIVED_SOUND, FloatingPopup, on_goods_received
    from ...config.colors import DARK_GREEN
    game = game_state.game
    room = game.depot.loose_egg_room()
    unique = list({id(egg): egg for egg in eggs}.values())
    wanted = unique[:room] if room > 0 else []
    taken, units = game.farm.pick_up_eggs(wanted, game.farm_owner) if wanted else (0, 0)
    if taken:
        game.play_sound(GOODS_RECEIVED_SOUND)
        pos = pygame.mouse.get_pos()
        game_state.coin_popups.append(FloatingPopup(game_state.screen, pos, egg_icon(26), f"+{taken}",
                                                    DARK_GREEN, icon_first=False))
        if units:
            on_goods_received(game_state, {"Eggs": units})
    loose = game.depot.loose_eggs()
    per = game.farm.config.laying.eggs_per_unit
    if taken < len(unique):
        game_state.show_hint("Your hands are full: put something away at a storage first." if not taken
                             else "Your hands are full: the rest of the eggs are left lying.")
    elif units:
        game_state.show_hint(f"A dozen eggs make {units} Eggs" + (f"; {loose} loose in your hands." if loose
                                                                    else "."))
    elif taken:
        game_state.show_hint(f"{loose} loose egg{'s' if loose != 1 else ''} in your hands; "
                             f"a dozen make a unit of Eggs ({per - loose % per} to go).")
    return taken


def show_farm_egg_menu(game_state: 'GameState', view: MapFarmEgg, view_rect: pygame.Rect) -> bool:
    """The menu of an egg clicked in a pen: pick it up, or every egg lying near."""
    from ..helper_modules.figurine_bubbles import FigurineMenu

    others = [egg for egg in eggs_in_reach(game_state) if egg is not view.egg]
    options = [PICK_UP_OPTION]
    if others:
        options.append(f"{PICK_UP_ALL_OPTION} ({len(others) + 1})")

    def menu_callback(option_text: str) -> None:
        if option_text == PICK_UP_OPTION:
            pick_up(game_state, [view.egg])
        elif option_text.startswith(PICK_UP_ALL_OPTION):
            pick_up(game_state, [view.egg] + eggs_in_reach(game_state))
        menu.close()

    map_content_rect = view_rect.inflate(-10, -10)
    sprite, (x, y) = _sprite_and_pos(view, game_state.game.game_map.camera)
    sprite_rect = pygame.Rect(round(map_content_rect.x + x), round(map_content_rect.y + y), *sprite.get_size())
    menu = FigurineMenu(game_state.screen, view, options, game_state, sprite_rect, menu_callback)
    game_state.info_window = menu
    game_state.active_house_menu = view
    return True
