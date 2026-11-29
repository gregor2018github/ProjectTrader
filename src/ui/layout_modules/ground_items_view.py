"""Goods lying on the map's ground (models/ground_items.py): drawn, hovered and picked up.

Each lies as its good's picture (the cut-out ``<good>_icon.png``, else the
``_30.png``), ``ITEM_TILES`` wide, turned a little its own way and over a
soft shadow, sorted in with everything else by where it lies. Like a
figurine it can be clicked when the player is near (``is_player_near``),
which opens a small menu: "Pick Up" takes it into the player's hands
(``Depot.pick_up``) if they have room, and "Pick Up All" every item lying
within reach, as many as fit. ``MapGroundItem`` is what the map's hovering
and menus see of an item.
"""

import os
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

import pygame

from ...config.constants import PICTURES_PATH

if TYPE_CHECKING:
    from ...game_state import GameState
    from ...models.ground_items import GroundItem, GroundItems

#: How wide an item lies, in tiles
ITEM_TILES = 0.7
#: How far its picture is turned at most, either way, in degrees (each item its own way, by its id)
TURN_DEG = 24
#: How far from the player's middle "Pick Up All" gathers, in tiles
GATHER_TILES = 2.5
PICK_UP_OPTION = "Pick Up"
PICK_UP_ALL_OPTION = "Pick Up All"
PICK_UP_SOUND = "ui_click_wood"
SHADOW = (0, 0, 0, 70)

_pictures: Dict[str, Optional[pygame.Surface]] = {}
_scaled: Dict[Tuple[str, int, int], pygame.Surface] = {}


def _picture(good: str) -> Optional[pygame.Surface]:
    if good not in _pictures:
        picture = None
        for name in (f"{good.lower()}_icon.png", f"{good.lower()}_30.png"):
            path = os.path.join(PICTURES_PATH, name)
            if os.path.isfile(path):
                try:
                    picture = pygame.image.load(path)
                    picture = picture.convert_alpha() if pygame.display.get_surface() else picture
                    break
                except pygame.error:
                    picture = None
        _pictures[good] = picture
    return _pictures[good]


def turn_of(item_id: int) -> int:
    """How far an item's picture is turned, the same every time."""
    return (item_id * 37) % (2 * TURN_DEG + 1) - TURN_DEG


def item_sprite(good: str, item_id: int, width: int) -> Optional[pygame.Surface]:
    """An item's picture `width` pixels wide, turned its own way, over its shadow."""
    width = max(4, width)
    turn = turn_of(item_id)
    key = (good, width, turn)
    sprite = _scaled.get(key)
    if sprite is None:
        picture = _picture(good)
        if picture is None:
            return None
        height = max(1, round(picture.get_height() * width / picture.get_width()))
        picture = pygame.transform.smoothscale(picture, (width, height))
        picture = pygame.transform.rotate(picture, turn)
        w, h = picture.get_size()
        shadow_h = max(2, width // 3)
        sprite = pygame.Surface((w, h + shadow_h // 2), pygame.SRCALPHA)
        pygame.draw.ellipse(sprite, SHADOW, (w * 0.1, sprite.get_height() - shadow_h, w * 0.8, shadow_h))
        sprite.blit(picture, (0, 0))
        _scaled[key] = sprite
    return sprite


class MapGroundItem:
    """An item on the ground as the map's hovering and menus see it."""

    is_hidden = False

    def __init__(self, item: 'GroundItem', tile: int) -> None:
        self.item = item
        self.tile = tile

    @property
    def display_name(self) -> str:
        return self.item.good if self.item.quantity == 1 else f"{self.item.quantity} {self.item.good}"

    @property
    def y_sort(self) -> float:
        return self.item.y

    @property
    def collision_rect(self) -> pygame.Rect:
        half = ITEM_TILES * self.tile / 2
        return pygame.Rect(round(self.item.x - half), round(self.item.y - half), round(half * 2), round(half))


_views: Dict[int, MapGroundItem] = {}


def map_items(ground: Optional['GroundItems'], tile: int) -> List[MapGroundItem]:
    """The items lying on the map, each the same ``MapGroundItem`` from frame to frame."""
    if ground is None:
        return []
    found = []
    for item in ground:
        view = _views.get(item.item_id)
        if view is None or view.item is not item:
            view = _views[item.item_id] = MapGroundItem(item, tile)
        found.append(view)
    if len(_views) > len(found) * 2 + 32:
        alive = {view.item.item_id for view in found}
        for key in [k for k in _views if k not in alive]:
            del _views[key]
    return found


def _sprite_and_pos(view: MapGroundItem, camera) -> Tuple[Optional[pygame.Surface], Tuple[float, float]]:
    width = round(ITEM_TILES * view.tile * camera.zoom)
    sprite = item_sprite(view.item.good, view.item.item_id, width)
    if sprite is None:
        return None, (0, 0)
    sx, sy = camera.apply(view.item.x, view.item.y)
    return sprite, (sx - sprite.get_width() / 2, sy - sprite.get_height() + sprite.get_height() * 0.18)


def ground_item_entries(game_map, offset_x: int, offset_y: int) -> List[dict]:
    """The items in view, as entries of the map's render queue."""
    camera = game_map.camera
    tile = game_map.tmx_map.tile_size
    entries = []
    for view in map_items(getattr(game_map, "ground_items", None), tile):
        sprite, (x, y) = _sprite_and_pos(view, camera)
        if sprite is None:
            continue
        x, y = x + offset_x, y + offset_y
        if (x + sprite.get_width() < offset_x or x > offset_x + camera.screen_width
                or y + sprite.get_height() < offset_y or y > offset_y + camera.screen_height):
            continue
        entries.append({'sprite': sprite, 'pos': (x, y), 'y_sort': view.y_sort, 'owner': view})
    return entries


def get_hovered_ground_item(mouse_pos: Tuple[int, int], game_map, view_rect: pygame.Rect) -> Optional[MapGroundItem]:
    """The item under the mouse within the player's reach (its painted pixels), the front-most if several."""
    from ..helper_modules.house_click_menu import is_player_near
    map_content_rect = view_rect.inflate(-10, -10)
    if not map_content_rect.collidepoint(mouse_pos):
        return None
    camera = game_map.camera
    player = game_map.map_player
    hovered = None
    for view in map_items(getattr(game_map, "ground_items", None), game_map.tmx_map.tile_size):
        if not is_player_near(player, view):
            continue
        sprite, (x, y) = _sprite_and_pos(view, camera)
        if sprite is None:
            continue
        local = (int(mouse_pos[0] - map_content_rect.x - x), int(mouse_pos[1] - map_content_rect.y - y))
        if not sprite.get_rect().collidepoint(local) or sprite.get_at(local).a < 90:
            continue
        if hovered is None or view.y_sort >= hovered.y_sort:
            hovered = view
    return hovered


def items_in_reach(game_state: 'GameState') -> List['GroundItem']:
    game_map = game_state.game.game_map
    ground = getattr(game_map, "ground_items", None)
    if ground is None:
        return []
    player = game_map.map_player
    tile = game_map.tmx_map.tile_size
    return ground.near(player.x + player.width / 2, player.y + player.height, GATHER_TILES * tile)


def pick_up(game_state: 'GameState', items: List['GroundItem']) -> int:
    """Pick items up into the player's hands, as many as there is room for; returns how many units were
    taken, and says so when the hands are full."""
    game = game_state.game
    ground = getattr(game.game_map, "ground_items", None)
    taken: Dict[str, int] = {}
    full = False
    for item in items:
        if ground is None or ground.get(item.item_id) is not item:
            continue
        if game.depot.pick_up(item.good, item.quantity, game_state.date):
            ground.take(item.item_id)
            taken[item.good] = taken.get(item.good, 0) + item.quantity
        else:
            full = True
    if taken:
        from ..transaction_feedback import on_goods_received
        on_goods_received(game_state, taken)
    if full:
        game_state.show_warning("Your hands are full: put something away at a storage first."
                                if not taken else "Your hands are full: the rest is left lying.")
    return sum(taken.values())


def show_ground_item_menu(game_state: 'GameState', view: MapGroundItem, view_rect: pygame.Rect) -> bool:
    """The menu of an item clicked on the ground: pick it up, or everything lying near."""
    from ..helper_modules.figurine_bubbles import FigurineMenu

    others = [item for item in items_in_reach(game_state) if item is not view.item]
    options = [PICK_UP_OPTION]
    if others:
        options.append(f"{PICK_UP_ALL_OPTION} ({len(others) + 1})")

    def menu_callback(option_text: str) -> None:
        if option_text == PICK_UP_OPTION:
            pick_up(game_state, [view.item])
        elif option_text.startswith(PICK_UP_ALL_OPTION):
            pick_up(game_state, [view.item] + items_in_reach(game_state))
        menu.close()

    map_content_rect = view_rect.inflate(-10, -10)
    sprite, (x, y) = _sprite_and_pos(view, game_state.game.game_map.camera)
    size = sprite.get_size() if sprite is not None else (1, 1)
    sprite_rect = pygame.Rect(round(map_content_rect.x + x), round(map_content_rect.y + y), *size)
    menu = FigurineMenu(game_state.screen, view, options, game_state, sprite_rect, menu_callback)
    game_state.info_window = menu
    game_state.active_house_menu = view
    return True
