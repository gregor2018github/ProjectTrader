"""The bucket: the player's tool for carrying water, by the litre (models/bucket.py).

A tool in their inventory (``Player.tools``, ``TOOL``) like the building
hammer and the felling axe: a click on it there takes it in hand
(``GameState.tool``) and the pointer becomes the bucket, empty or full
(``cursor.py``: "bucket", "bucket_full"), as its picture in the inventory is
(``picture``). What is in it is ``Player.bucket``, saved.

With it in hand, a click within reach (``is_player_near``, as a house's menu):

- on a well (the town's, ``Well``, or one on the player's farm): fills the
  bucket, a well never running dry; with the bucket full already it is poured
  back in, splashing down;
- on a water barrel of the farm: an empty bucket is filled from it, as much as
  it holds (``BARREL_LITRES``, four buckets); a bucket with water in it is
  poured in, as much as it has room for (with the barrel full, the bucket is
  topped up instead);
- on a trough (the chicken pen's, ``Troughs``, or one on the farm): the water
  is poured in, as much as it has room for (``TROUGH_LITRES``, two buckets);
- on the ground: all of it is poured out, leaving a big puddle there
  (``Puddles.pour``) that dries away in a few game hours, or into the river
  or sea if it is water. An empty bucket's click on the ground goes on to
  whatever else it was for.

Each pour or fill splashes (a ``bucket_fill*`` / ``bucket_pour*`` sound if
there is one in ``assets/sound``, else a ``splash_*``), throws drops about and
turns the player to it. Over what the pointer is on, the bucket says what a
click would do, or why not. Escape or a right-click puts it away.
"""
import math
import random
from typing import TYPE_CHECKING, List, Optional, Tuple

import pygame

from ...models.bucket import BARREL_LITRES, BUCKET_LITRES, WATER, Bucket, litres_words

if TYPE_CHECKING:
    from ...game_state import GameState

#: The tool's key in ``Player.tools`` and ``GameState.tool``
TOOL = "bucket"
TOOL_NAME = "Bucket"
TOOL_PICTURE = "tool_bucket.png"
TOOL_PICTURE_FULL = "tool_bucket_full.png"
#: Remembered in ``Statistics.minigame_tips_seen`` once the bucket's help has been shown
TIP_SEEN = "bucket_help"
#: How far from the player's feet water may be poured onto the ground, in tiles
POUR_REACH_TILES = 2.5
POUR_VOLUME = 0.55

# The drops thrown up where water lands, in world pixels
GRAVITY = 520.0
DROPS_PER_POUR = 16
DROP_COLOURS = ((200, 226, 246), (150, 196, 232), (236, 246, 252), (110, 160, 210))

TEXT = (250, 240, 215)
TEXT_SHADOW = (30, 20, 12)
TEXT_RED = (240, 150, 130)

HELP = ("**Bucket**\n"
        "Click a well, or a water barrel on your farm, to fill it: it holds 10 litres.\n"
        "Click a trough (20 litres) or a barrel (40 litres) to pour the water in,\n"
        "or the ground beside you to pour it out.\n"
        "Escape or a right-click puts the bucket away.")

# What a click is on, for the bucket
WELL = "well"
BARREL = "barrel"
TROUGH = "trough"
GROUND = "ground"
OPEN_WATER = "open_water"


def bucket_of(game) -> Optional[Bucket]:
    return getattr(getattr(game, "player", None), "bucket", None)


def picture(game) -> str:
    """The bucket's picture as it is now: full while there is anything in it."""
    bucket = bucket_of(game)
    return TOOL_PICTURE if bucket is None or bucket.empty else TOOL_PICTURE_FULL


def take_in_hand(game_state: 'GameState') -> None:
    """Take the bucket in hand (or put it away again, if it already is)."""
    if getattr(game_state, "tool", None) == TOOL:
        put_away(game_state)
        return
    game_state.tool = TOOL
    stats = getattr(getattr(game_state.game, "depot", None), "stats", None)
    seen = getattr(stats, "minigame_tips_seen", None)
    if seen is not None and TIP_SEEN not in seen:
        seen.append(TIP_SEEN)
        from .info_window import InfoWindow
        game_state.info_window = InfoWindow(game_state.screen, HELP, ["OK"], game_state.font, game_state.game)
    else:
        bucket = bucket_of(game_state.game)
        held = bucket.describe() if bucket is not None else "empty"
        game_state.show_warning(f"Bucket in hand ({held}): click a well to fill it, a trough to pour it in.")


def put_away(game_state: 'GameState') -> None:
    game_state.tool = None


# -- what a click is on, and what it does ----------------------------------------------------------

def target_kind(game, house) -> Optional[str]:
    """What a building is for the bucket: WELL, BARREL, TROUGH, or None if it has nothing to do with water."""
    from ...models.institutions.well import Well
    from ...models.trough import Trough
    from ...sim.farm.config import TROUGH as FARM_TROUGH, WATER_BARREL, WELL as FARM_WELL
    if house is None:
        return None
    if getattr(house, "farm_id", None) is not None:
        farm_map = getattr(game, "farm_map", None)
        structure = farm_map.structure_of(house) if farm_map is not None else None
        if structure is None:
            return None
        return {FARM_WELL: WELL, WATER_BARREL: BARREL, FARM_TROUGH: TROUGH}.get(structure.kind)
    if isinstance(house, Well):
        return WELL
    if isinstance(house, Trough):
        return TROUGH
    return None


def _farm_structure(game, house):
    farm_map = getattr(game, "farm_map", None)
    return farm_map.structure_of(house) if farm_map is not None and getattr(house, "farm_id", None) is not None \
        else None


def _built(game, house) -> bool:
    structure = _farm_structure(game, house)
    return structure is None or structure.built


def what_happens(game, house, kind: str) -> Tuple[Optional[str], Optional[str]]:
    """What a click with the bucket on a well, barrel or trough would do: (the words for it, None) or
    (None, why it cannot)."""
    bucket = bucket_of(game)
    if bucket is None:
        return None, "You have no bucket."
    if not _built(game, house):
        return None, "It is not built yet."
    if kind == WELL:
        if bucket.full:
            return "Pour the water back in", None
        if not bucket.takes(WATER):
            return None, "There is something else in your bucket."
        return f"Fill your bucket ({litres_words(BUCKET_LITRES)})", None
    if kind == BARREL:
        held, room = _barrel(game, house)
        if not bucket.empty:
            if room > 1e-6:
                return f"Pour into the barrel ({litres_words(held)} of {litres_words(held + room)})", None
            if not bucket.full:
                return f"Fill your bucket from the barrel ({litres_words(held)} in it)", None
            return None, "The barrel and your bucket are both full."
        if held <= 1e-6:
            return None, "The barrel is empty. Rain fills it again."
        return f"Fill your bucket from the barrel ({litres_words(held)} in it)", None
    if kind == TROUGH:
        if bucket.empty:
            return None, "Your bucket is empty. Fill it at a well."
        room, held, capacity, why = _trough(game, house)
        if why:
            return None, why
        return f"Pour into the trough ({litres_words(held)} of {litres_words(capacity)})", None
    return None, None


def _barrel(game, house) -> Tuple[float, float]:
    """A farm barrel's water and its room, in litres."""
    structure = _farm_structure(game, house)
    if structure is None:
        return 0.0, 0.0
    held = game.farm.barrels.get(structure.id, 0.0)
    return held, game.farm.barrel_room(structure.id)


def _trough(game, house) -> Tuple[float, float, float, Optional[str]]:
    """A trough's room for water, its water and its size in litres, and why water cannot go in (or None)."""
    structure = _farm_structure(game, house)
    if structure is not None:
        farm = game.farm
        contents = farm.troughs.get(structure.id)
        litres = farm.config.troughs.water_litres
        if contents is not None and not contents.empty and contents.kind != "water":
            return 0.0, 0.0, litres, "There is food in it. Tip it out first."
        room = farm.trough_water_room(structure.id)
        if room <= 1e-6:
            return 0.0, litres, litres, "It is full to the brim."
        return room, litres - room, litres, None
    from ...models.bucket import TROUGH_LITRES
    from .trough_window import water_block
    troughs = game.troughs
    why = water_block(game, house)
    if why and not why.startswith("Your bucket"):
        return 0.0, troughs.litres(house.name), TROUGH_LITRES, why
    return troughs.water_room(house.name), troughs.litres(house.name), TROUGH_LITRES, None


def use_on(game_state: 'GameState', house, kind: str) -> Optional[str]:
    """Fill the bucket at a well or barrel or pour it into one or a trough. Returns what came of it in words
    (or why not), to be shown."""
    message = _use_on(game_state, house, kind)
    farm_map = getattr(game_state.game, "farm_map", None)
    if farm_map is not None and _farm_structure(game_state.game, house) is not None:
        farm_map.sync(game_state.date)
    return message


def _use_on(game_state: 'GameState', house, kind: str) -> Optional[str]:
    game = game_state.game
    words, why = what_happens(game, house, kind)
    if why:
        return why
    bucket = bucket_of(game)
    structure = _farm_structure(game, house)
    if kind == WELL:
        if bucket.full:
            bucket.pour()
            _sound(game, "bucket_pour")
            return "You pour the water back into the well."
        bucket.fill(WATER)
        _sound(game, "bucket_fill")
        return f"You fill your bucket at the well: {bucket.describe()}."
    if kind == BARREL:
        farm = game.farm
        held, room = _barrel(game, house)
        if not bucket.empty and room > 1e-6:
            taken = farm.fill_barrel(structure.id, bucket.litres).amount
            bucket.pour(taken)
            _sound(game, "bucket_pour")
            held += taken
            left = f"; {bucket.describe()} left in your bucket" if not bucket.empty else ""
            return f"You pour {litres_words(taken)} into the barrel: {litres_words(held)} of " \
                   f"{litres_words(BARREL_LITRES)}{left}."
        drawn = farm.draw_water(structure.id, bucket.room)
        if not drawn:
            return drawn.message
        bucket.fill(WATER, drawn.amount)
        _sound(game, "bucket_fill")
        return f"You fill your bucket from the barrel: {bucket.describe()}, " \
               f"{litres_words(held - drawn.amount)} left in it."
    if kind == TROUGH:
        if structure is not None:
            outcome = game.farm.pour_water(structure.id, bucket.litres)
            if not outcome:
                return outcome.message
            poured = bucket.pour(outcome.amount)
            _sound(game, "bucket_pour")
        else:
            # The pen's trough: its sheet's own pouring, which plays the splash and shows the picture
            from .trough_window import pour_water
            before = bucket.litres
            why = pour_water(game_state, house)
            if why:
                return why
            poured = before - (0.0 if bucket.empty else bucket.litres)
        left = f" {bucket.describe().capitalize()} left in your bucket." if not bucket.empty else ""
        return f"You pour {litres_words(poured)} of water into the trough.{left}"
    return None


def _sound(game, family: str) -> None:
    """A take of the family if there is one, else a splash."""
    sounds = getattr(game, "sounds", None) or {}
    takes = sorted(name for name in sounds if name.startswith(family)) or \
        sorted(name for name in sounds if name.startswith("splash_"))
    if takes and hasattr(game, "play_sound"):
        game.play_sound(random.choice(takes), POUR_VOLUME)


class WaterBucket:
    """The bucket at work on the map (owned by ``Game`` as ``water_bucket``)."""

    def __init__(self) -> None:
        self._view: Optional[pygame.Rect] = None
        self._game_map = None
        self._font = None
        self._drops: List[list] = []                     # x, y, vx, vy, age, life, colour, ground
        self._pictures = {}
        self._rng = random.Random()

    @staticmethod
    def in_hand(game_state: 'GameState') -> bool:
        return getattr(game_state, "tool", None) == TOOL and getattr(game_state, "farm_build", None) is None

    def pointer(self, game_state: 'GameState') -> Optional[str]:
        """The pointer to show: the bucket while it is in hand over the map, full while there is water in it."""
        if not self.in_hand(game_state) or game_state.info_window or not getattr(game_state, "is_map_visible", True):
            return None
        if self._view is None or not self._view.collidepoint(pygame.mouse.get_pos()):
            return None
        bucket = bucket_of(game_state.game)
        return "bucket" if bucket is None or bucket.empty else "bucket_full"

    def reset(self) -> None:
        self._drops = []

    # -- where -------------------------------------------------------------------------------

    def _world(self, pos: Tuple[int, int]) -> Optional[Tuple[float, float]]:
        if self._view is None or self._game_map is None or not self._view.collidepoint(pos):
            return None
        camera = self._game_map.camera
        tile = self._game_map.tmx_map.tile_size
        scale = round(tile * camera.zoom) / tile
        cam_px, cam_py = round(camera.x * scale), round(camera.y * scale)
        return (pos[0] - self._view.x + cam_px) / scale, (pos[1] - self._view.y + cam_py) / scale

    def target_at(self, game, world: Tuple[float, float]):
        """The well, barrel or trough whose picture is under a world point (the front-most), and what it is."""
        best, best_kind = None, None
        wx, wy = world
        for house in self._game_map.tmx_map.houses:
            image = getattr(house, "image", None)
            if image is None:
                continue
            rect = pygame.Rect(round(house.x), round(house.y) - image.get_height(), image.get_width(),
                               image.get_height())
            if not rect.collidepoint(wx, wy):
                continue
            local = (int(wx - rect.x), int(wy - rect.y))
            if image.get_at(local).a < 40 and not house.collision_rect.collidepoint(wx, wy):
                continue
            kind = target_kind(game, house)
            if kind is None:
                continue
            if best is None or house.y_sort > best.y_sort:
                best, best_kind = house, kind
        return best, best_kind

    def _near(self, house) -> bool:
        from .house_click_menu import is_player_near
        return is_player_near(self._game_map.map_player, house)

    def _ground_kind(self, world: Tuple[float, float]) -> str:
        tmx = self._game_map.tmx_map
        tile = tmx.tile_size
        on_bridge = any(b.rect.collidepoint(world) for b in getattr(tmx, "bridges", ()))
        if not on_bridge and (int(world[0] // tile), int(world[1] // tile)) in tmx.water_tiles:
            return OPEN_WATER
        return GROUND

    def _in_reach(self, world: Tuple[float, float]) -> bool:
        fx, fy = self._game_map.map_player.feet
        return math.hypot(world[0] - fx, world[1] - fy) <= POUR_REACH_TILES * self._game_map.tmx_map.tile_size

    # -- input --------------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event, game_state: 'GameState') -> bool:
        """Take the map's clicks while the bucket is in hand: True when one was the bucket's."""
        if not self.in_hand(game_state):
            return False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            put_away(game_state)
            game_state.show_warning("You put the bucket down.")
            return True
        if event.type != pygame.MOUSEBUTTONDOWN or event.button not in (1, 3):
            return False
        if not getattr(game_state, "is_map_visible", True) or self._game_map is None:
            return False
        world = self._world(event.pos)
        if world is None:
            return False
        if event.button == 3:
            put_away(game_state)
            game_state.show_warning("You put the bucket down.")
            return True
        game = game_state.game
        house, kind = self.target_at(game, world)
        if house is not None:
            if not self._near(house):
                game_state.show_warning(f"Step up to the {getattr(house, 'display_name', None) or kind} first.")
                return True
            message = use_on(game_state, house, kind)
            if message:
                game_state.show_warning(message)
            self._splash(house.collision_rect.centerx, house.collision_rect.top + 4,
                         house.collision_rect.centery)
            self._turn_to(house.collision_rect.center)
            return True
        # Something else to click on (a figure, a building, goods lying there) takes the click as ever
        from .figurine_click_menu import get_hovered_map_object
        from .house_click_menu import get_hovered_house
        view = self._view.inflate(10, 10)
        if get_hovered_map_object(event.pos, self._game_map, view) is not None \
                or get_hovered_house(event.pos, self._game_map, view) is not None:
            return False
        bucket = bucket_of(game)
        if bucket is None or bucket.empty:
            return False
        if not self._in_reach(world):
            game_state.show_warning("Pour it out nearer to you.")
            return True
        game_state.show_warning(self.pour_out(game_state, world))
        return True

    def pour_out(self, game_state: 'GameState', world: Tuple[float, float]) -> str:
        """Pour the whole bucket out onto the ground (a puddle) or into the water there."""
        game = game_state.game
        bucket = bucket_of(game)
        litres = bucket.pour()
        _sound(game, "bucket_pour")
        self._splash(world[0], world[1] - 6, world[1])
        self._turn_to(world)
        if self._ground_kind(world) == OPEN_WATER:
            return "You pour the water back where it came from."
        puddles = getattr(self._game_map, "puddles", None)
        made = puddles.pour(world[0], world[1], litres) if puddles is not None else None
        if made is None:
            return "The water soaks away into the ground."
        return f"You pour {litres_words(litres)} of water onto the ground."

    def _turn_to(self, world: Tuple[float, float]) -> None:
        """Leave the player turned to where the water went."""
        player = self._game_map.map_player
        animator = getattr(player, "animator", None)
        if animator is None:
            return
        fx, fy = player.feet
        dx, dy = world[0] - fx, world[1] - fy
        direction = ("right" if dx > 0 else "left") if abs(dx) >= abs(dy) else ("down" if dy > 0 else "up")
        if direction in getattr(animator, "frames", {}):
            animator.current_direction = direction
            player.sprite = animator.get_current_frame()
            player.source_sprite = animator.get_current_source_frame()

    # -- the drops -------------------------------------------------------------------------------

    def _splash(self, x: float, y: float, ground: float) -> None:
        rng = self._rng
        for _ in range(DROPS_PER_POUR):
            self._drops.append([x + rng.uniform(-6, 6), y, rng.uniform(-70, 70), -rng.uniform(40, 150), 0.0,
                                rng.uniform(0.35, 0.7), rng.choice(DROP_COLOURS), ground + rng.uniform(-3, 4)])

    def update(self, dt: float) -> None:
        kept = []
        for drop in self._drops:
            drop[4] += dt
            if drop[4] >= drop[5]:
                continue
            if drop[1] < drop[7]:
                drop[3] += GRAVITY * dt
                drop[0] += drop[2] * dt
                drop[1] = min(drop[7], drop[1] + drop[3] * dt)
            kept.append(drop)
        self._drops = kept

    def queue_entries(self, render_queue: List[dict], game_map, offset_x: int, offset_y: int) -> None:
        """Put the drops flying in the map's render queue."""
        self._game_map = game_map
        camera = game_map.camera
        size = max(1, round(camera.zoom))
        for drop in self._drops:
            key = (size, drop[6])
            sprite = self._pictures.get(key)
            if sprite is None:
                sprite = self._pictures[key] = pygame.Surface((size, size))
                sprite.fill(drop[6])
            sx, sy = camera.apply(drop[0], drop[1])
            render_queue.append({'sprite': sprite, 'pos': (sx + offset_x, sy + offset_y), 'y_sort': drop[7]})

    # -- drawing ------------------------------------------------------------------------------------

    def draw(self, screen: pygame.Surface, view: pygame.Rect, game_map, game_state: 'GameState') -> None:
        """Over the well, barrel or trough pointed at: what a click would do, or why not; over the ground,
        with water in the bucket, that it would be poured out there."""
        self._view, self._game_map = view, game_map
        if not self.in_hand(game_state) or game_state.info_window:
            return
        mouse = pygame.mouse.get_pos()
        world = self._world(mouse)
        if world is None:
            return
        game = game_state.game
        house, kind = self.target_at(game, world)
        if house is not None:
            words, why = what_happens(game, house, kind)
            if words and not self._near(house):
                words, why = None, "Step up to it first"
            text, colour = (words, TEXT) if words else (why or "", TEXT_RED)
            camera = game_map.camera
            sx, sy = camera.apply(house.collision_rect.centerx,
                                  house.y - (house.image.get_height() if house.image is not None else 32))
            self._label(screen, game, text, colour, (view.x + sx, view.y + sy - 4))
            return
        bucket = bucket_of(game)
        if bucket is None or bucket.empty:
            return
        from .figurine_click_menu import get_hovered_map_object
        from .house_click_menu import get_hovered_house
        if get_hovered_map_object(mouse, game_map, view.inflate(10, 10)) is not None \
                or get_hovered_house(mouse, game_map, view.inflate(10, 10)) is not None:
            return
        if not self._in_reach(world):
            text, colour = "Too far to pour it here", TEXT_RED
        elif self._ground_kind(world) == OPEN_WATER:
            text, colour = "Pour it into the water", TEXT
        else:
            text, colour = f"Pour it out here ({bucket.describe()})", TEXT
        self._label(screen, game, text, colour, (mouse[0], mouse[1] - 30))

    def _label(self, screen: pygame.Surface, game, text: str, colour, midbottom: Tuple[int, int]) -> None:
        if not text:
            return
        font = self._font or getattr(game, "small_font", None) or game.font
        self._font = font
        shadow = font.render(text, True, TEXT_SHADOW)
        face = font.render(text, True, colour)
        rect = face.get_rect(midbottom=(round(midbottom[0]), round(midbottom[1])))
        screen.blit(shadow, rect.move(1, 1))
        screen.blit(face, rect)
