"""The felling axe: the player's tool for cutting down the trees on their own land.

A tool in their inventory (``Player.tools``, ``TOOL``) like the building
hammer: a click on it there takes it in hand (``GameState.tool``) and the
pointer becomes the axe (``cursor.py``: "axe", "axe_strike"). With it in
hand, a click on a tree standing on land the player owns (so far their farm's
plots, ``tree_felling.on_own_land``) within ``REACH_TILES`` of its trunk
starts chopping: the player steps up beside the trunk, facing it, and swings
the axe as the woodhacking minigame's figure does (``chopping_pose.py``),
again and again while the left button is held (one swing for a click). Every
blow sounds a ``chop_*``, knocks chips off and makes the tree wiggle; the
``blows_needed``-th fells it, away from the player, and where it lands it
leaves its Wood lying on the ground (``models/ground_items.py``), to be
picked up (``ground_items_view.py``). A tree once down is off the map for
good (``Game.felled_trees``, saved). Walking off, letting go or opening a
window stops the chopping; the blows already struck are kept while the
game runs, but a tree given up on heals over a game day (``rules.healed_blows``).
While it is chopped, and a moment after, a health bar over it shows how much of
it still stands (``rules.health``), as it does over a tree pointed at with the
axe. Escape or a right-click puts the axe away.

Sounds: a ``tree_fall`` as it starts to fall and a ``tree_crash*`` as it
lands are played if there are any in ``assets/sound``; till then the landing
is a ``sack_drop_*`` with a soft chop.
"""
import datetime
import math
import random
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

import pygame

from ...models import tree_felling as rules
from ...models.player_farm import tree_tiles
from ..layout_modules.chopping_pose import AXE
from .tool_work import ToolWork

if TYPE_CHECKING:
    from ...game_state import GameState
    from ...models.tree import Tree

#: The tool's key in ``Player.tools`` and ``GameState.tool``
TOOL = "felling_axe"
TOOL_NAME = "Felling Axe"
TOOL_PICTURE = "tool_felling_axe.png"
#: Remembered in ``Statistics.minigame_tips_seen`` once the axe's how-to sheet has been shown
TIP_SEEN = "felling_axe_howto"
#: How near the player's feet must be to a trunk to chop it, in tiles
REACH_TILES = 2.5
#: How far in front of the trunk's foot the player stands, in world pixels, so they are drawn in front of it
STAND_IN_FRONT_PX = 3
#: How far into the trunk the blade bites, in world pixels from its middle towards the player
BITE_PX = 3

CHOP_VOLUME = 0.7
FALL_VOLUME = 0.8
CRASH_VOLUME = 0.9
SOFT_CHOP_VOLUME = 0.45

# The chips a blow knocks off, and the leaves and twigs thrown up where a tree lands, in world pixels
GRAVITY = 520.0
CHIPS_PER_BLOW = 7
CHIP_COLOURS = ((214, 182, 128), (170, 136, 88), (238, 210, 160), (108, 76, 48))
LEAF_COLOURS = {True: ((96, 132, 58), (124, 156, 70), (78, 104, 46)),
                False: ((52, 84, 52), (70, 104, 62), (40, 64, 40))}
LANDING_BITS = 26

BAR_BACK = (40, 30, 20, 200)
BAR_LINE = (250, 230, 170)
#: The health bar's size in screen pixels, its colour from full to nearly down, and how long it stays after the
#: last blow, in real seconds
BAR_SIZE = (72, 9)
HEALTH_FULL = (96, 186, 72)
HEALTH_HALF = (226, 190, 64)
HEALTH_LOW = (206, 70, 52)
BAR_LINGER_S = 2.5
TEXT = (250, 240, 215)
TEXT_SHADOW = (30, 20, 12)
TEXT_RED = (240, 150, 130)


MESSAGES = {
    "not_own": "This tree is not on your land: you may only fell trees on land you own.",
    "far": "Step up to the tree to fell it.",
}


def take_in_hand(game_state: 'GameState') -> None:
    """Take the axe in hand (or put it away again, if it already is)."""
    if getattr(game_state, "tool", None) == TOOL:
        put_away(game_state)
        return
    game_state.tool = TOOL
    from .how_to_sheet import FELLING_AXE, show_once
    show_once(game_state, FELLING_AXE)          # the first time, how it works


def put_away(game_state: 'GameState') -> None:
    game_state.tool = None
    axe = getattr(game_state.game, "felling_axe", None)
    if axe is not None:
        axe.stop()


class _Falling:
    __slots__ = ("tree", "side", "t", "landed")

    def __init__(self, tree: 'Tree', side: int) -> None:
        self.tree, self.side, self.t, self.landed = tree, side, 0.0, False


class FellingAxe:
    """The axe at work on the map (owned by ``Game`` as ``felling_axe``)."""

    def __init__(self) -> None:
        #: The tree being chopped, while the player is at it
        self.target: Optional['Tree'] = None
        #: The player stepping up to the trunk and swinging (tool_work.py)
        self.work = ToolWork(AXE)
        self.holding = False
        #: Blows struck so far, by tree, as they stood at its last blow (``_struck_at``); they heal over a game
        #: day (``blows_on``). Not saved: a tree left half-chopped is whole again after a reload
        self.blows: Dict[int, float] = {}
        self._struck_at: Dict[int, datetime.datetime] = {}
        #: The tree last struck and when (``_clock``), to keep its health bar up a moment after
        self._recent: Optional[Tuple['Tree', float]] = None
        self.falling: Optional[_Falling] = None
        self._last_blow: Dict[int, Tuple['Tree', float, int]] = {}
        self._clock = 0.0
        self._bits: List[list] = []                          # x, y, vx, vy, age, life, size, colour, ground
        self._bit_pictures: Dict[Tuple, pygame.Surface] = {}
        self._view: Optional[pygame.Rect] = None
        self._game_map = None
        self._font = None
        self._rng = random.Random()

    # -- in hand ----------------------------------------------------------------------------

    @staticmethod
    def in_hand(game_state: 'GameState') -> bool:
        return getattr(game_state, "tool", None) == TOOL and getattr(game_state, "farm_build", None) is None

    def pointer(self, game_state: 'GameState') -> Optional[str]:
        """The pointer to show: the axe while it is in hand over the map, swung down as a blow lands."""
        if not self.in_hand(game_state) or game_state.info_window or not getattr(game_state, "is_map_visible", True):
            return None
        if self._view is None or not self._view.collidepoint(pygame.mouse.get_pos()):
            return None
        return "axe_strike" if self.work.striking else "axe"

    def stop(self) -> None:
        """Stop chopping (the tree in the middle of falling still falls)."""
        self.target = None
        self.holding = False
        self.work.stop()

    def reset(self) -> None:
        """A save loaded: no blows struck, nothing falling."""
        self.stop()
        self.blows = {}
        self._struck_at = {}
        self._recent = None
        self._last_blow = {}
        self.falling = None
        self._bits = []

    # -- where -------------------------------------------------------------------------------

    def _world(self, pos: Tuple[int, int]) -> Optional[Tuple[float, float]]:
        if self._view is None or self._game_map is None or not self._view.collidepoint(pos):
            return None
        camera = self._game_map.camera
        tile = self._game_map.tmx_map.tile_size
        scale = round(tile * camera.zoom) / tile
        cam_px, cam_py = round(camera.x * scale), round(camera.y * scale)
        return (pos[0] - self._view.x + cam_px) / scale, (pos[1] - self._view.y + cam_py) / scale

    @staticmethod
    def tree_at(trees, world: Tuple[float, float]) -> Optional['Tree']:
        """The tree whose picture is under that world point (its painted pixels), the front-most if several."""
        wx, wy = world
        best = None
        for tree in trees:
            image = tree.image
            if image is None:
                continue
            local = (int(wx - tree.x), int(wy - (tree.y - image.get_height())))
            if not image.get_rect().collidepoint(local) or image.get_at(local).a < 40:
                continue
            if best is None or tree.y_sort > best.y_sort:
                best = tree
        return best

    @staticmethod
    def _key(tree: 'Tree') -> int:
        return tree.tmx_id if getattr(tree, "tmx_id", None) is not None else id(tree)

    @staticmethod
    def _owned_land(game):
        farm = getattr(game, "farm", None)
        return getattr(farm, "land", None)

    def is_own(self, game, tree: 'Tree') -> bool:
        tile = self._game_map.tmx_map.tile_size if self._game_map is not None else tree.tile_size
        return rules.on_own_land(self._owned_land(game), *tree.trunk, tile)

    def near_enough(self, tree: 'Tree') -> bool:
        fx, fy = self._game_map.map_player.feet
        tx, ty = tree.trunk
        return math.hypot(tx - fx, ty - fy) <= REACH_TILES * tree.tile_size

    def why_not(self, game, tree: 'Tree') -> Optional[str]:
        if not self.is_own(game, tree):
            return MESSAGES["not_own"]
        if not self.near_enough(tree):
            return MESSAGES["far"]
        return None

    def size_of(self, tree: 'Tree') -> Tuple[float, float]:
        """A tree's height and trunk thickness in tiles."""
        height = tree.image.get_height() if tree.image is not None else tree.tile_size * 4
        return rules.height_tiles(height, tree.tile_size), tree.stem_thick

    def needed(self, tree: 'Tree') -> int:
        return rules.blows_needed(*self.size_of(tree))

    def blows_on(self, tree: 'Tree', date: Optional[datetime.datetime]) -> float:
        """The blows still showing on a tree at `date`, those struck earlier healing over a game day."""
        key = self._key(tree)
        blows = self.blows.get(key, 0.0)
        struck = self._struck_at.get(key)
        if not blows or struck is None or date is None:
            return blows
        left = rules.healed_blows(blows, (date - struck).total_seconds() / 3600.0)
        if left <= 0:
            self.blows.pop(key, None)
            self._struck_at.pop(key, None)
        return left

    def health_of(self, tree: 'Tree', date: Optional[datetime.datetime]) -> float:
        return rules.health(self.blows_on(tree, date), self.needed(tree))

    def wood_of(self, tree: 'Tree') -> int:
        height, stem = self.size_of(tree)
        return rules.wood_yield(height, tree.broadleaf, stem)

    def _stand_spot(self, tree: 'Tree', right: Optional[bool] = None) -> Tuple[float, float]:
        """Where the player stands to chop: beside the trunk on their own side (or the side `right` says, left of
        it for True), the blade just reaching it."""
        tx, ty = tree.trunk
        player = self._game_map.map_player
        fx, _ = player.feet
        if right is None:
            right = fx <= tx        # the player keeps to the side they came from
        offset = max(tree.tile_size * 0.6, self.work.reach(player) - (tree.stem_thick * tree.tile_size / 2 - BITE_PX))
        return (tx - offset if right else tx + offset), ty + STAND_IN_FRONT_PX

    # -- input --------------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event, game_state: 'GameState') -> bool:
        """Take the map's clicks on trees while the axe is in hand: True when one was the axe's."""
        if not self.in_hand(game_state):
            return False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            put_away(game_state)
            return True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.holding = False
            return False
        if event.type != pygame.MOUSEBUTTONDOWN or event.button not in (1, 3):
            return False
        if not getattr(game_state, "is_map_visible", True) or self._game_map is None:
            return False
        world = self._world(event.pos)
        if world is None:
            return False
        if event.button == 3:
            put_away(game_state)
            return True
        # Something to click on in front of the tree (wood lying there, a chicken) takes the click as ever
        from .figurine_click_menu import get_hovered_map_object
        if get_hovered_map_object(event.pos, self._game_map, self._view.inflate(10, 10)) is not None:
            return False
        tree = self.tree_at(self._game_map.tmx_map.trees, world)
        if tree is None:
            return False
        if self.falling is not None and self.falling.tree is tree:
            return True
        why = self.why_not(game_state.game, tree)
        if why:
            game_state.show_hint(why)
            return True
        self.start(tree)
        return True

    def start(self, tree: 'Tree') -> None:
        """Start chopping a tree: step up beside it and swing."""
        if self.target is not tree:
            self.work.stop()
        self.target = tree
        self.holding = True
        # Their own side of the trunk, else the other; with neither free they chop from where they stand
        own = self._stand_spot(tree)
        for spot in (own, self._stand_spot(tree, own[0] >= tree.trunk[0])):
            if self._game_map.tmx_map.is_standable(*spot):
                self.work.begin(self._game_map.map_player, spot, spot[0] < tree.trunk[0])
                return
        self.work.begin(self._game_map.map_player, None, self._game_map.map_player.feet[0] < tree.trunk[0])

    # -- each frame -----------------------------------------------------------------------------

    def update(self, dt: float, game_state: 'GameState') -> None:
        self._clock += dt
        self._update_bits(dt)
        self._update_falling(dt, game_state)
        if self.target is not None:
            self._chop(dt, game_state)
        self._set_tree_poses()

    def _chop(self, dt: float, game_state: 'GameState') -> None:
        player = self._game_map.map_player if self._game_map is not None else None
        tree = self.target
        if (player is None or not self.in_hand(game_state) or game_state.info_window
                or not getattr(game_state, "is_map_visible", True) or tree not in self._game_map.tmx_map.trees
                or player.vel_x or player.vel_y):
            self.stop()
            return
        if not pygame.mouse.get_pressed()[0]:
            self.holding = False
        struck, finished = self.work.step(dt, player, tree.tile_size, self.holding)
        if struck:
            self._blow(game_state, tree)
        if finished:
            self.target = None

    def _blow(self, game_state: 'GameState', tree: 'Tree') -> None:
        game = game_state.game
        key = self._key(tree)
        date = getattr(game_state, "date", None)
        blows = self.blows_on(tree, date) + 1
        self.blows[key] = blows
        if date is not None:
            self._struck_at[key] = date
        self._recent = (tree, self._clock)
        self._last_blow[key] = (tree, self._clock, math.ceil(blows))
        self._sound(game, "chop_", CHOP_VOLUME)
        tx, ty = tree.trunk
        side = 1 if self.work.facing_right else -1
        self._throw(tx - side * tree.stem_thick * tree.tile_size / 2, ty - tree.tile_size * 0.8, ty + 2,
                    CHIPS_PER_BLOW, CHIP_COLOURS, -side)
        if blows >= self.needed(tree) - 1e-9:
            self._fell(game_state, tree, rules.fall_side(tx, game.game_map.map_player.feet[0]))

    def _fell(self, game_state: 'GameState', tree: 'Tree', side: int) -> None:
        self.blows.pop(self._key(tree), None)
        self._struck_at.pop(self._key(tree), None)
        self._last_blow.pop(self._key(tree), None)
        self._recent = None
        if self.falling is not None:
            self._finish(game_state)
        self.falling = _Falling(tree, side)
        self.stop()
        self.work.face(self._game_map.map_player)
        if "tree_fall" in (getattr(game_state.game, "sounds", None) or {}):
            game_state.game.play_sound("tree_fall", FALL_VOLUME)

    def _update_falling(self, dt: float, game_state: 'GameState') -> None:
        falling = self.falling
        if falling is None:
            return
        # Off the map the tree is simply down
        falling.t += dt if getattr(game_state, "is_map_visible", True) else rules.FALL_S * 10
        if not falling.landed and rules.landed(falling.t):
            falling.landed = True
            self._land(game_state, falling)
        if rules.fall_over(falling.t):
            self._finish(game_state)

    def _land(self, game_state: 'GameState', falling: _Falling) -> None:
        """It hits the ground: a crash, leaves and twigs thrown up, and its wood left lying where it fell."""
        game = game_state.game
        tree = falling.tree
        sounds = getattr(game, "sounds", None) or {}
        if any(name.startswith("tree_crash") for name in sounds):
            self._sound(game, "tree_crash", CRASH_VOLUME)
        else:
            self._sound(game, "sack_drop", CRASH_VOLUME)
            self._sound(game, "chop_", SOFT_CHOP_VOLUME)
        height, _ = self.size_of(tree)
        tx, ty = tree.trunk
        length = height * tree.tile_size
        for i in range(LANDING_BITS):
            x = tx + falling.side * length * (0.25 + 0.75 * i / LANDING_BITS)
            colours = LEAF_COLOURS[bool(tree.broadleaf)] if i > LANDING_BITS * 0.35 else CHIP_COLOURS
            self._throw(x, ty - 4, ty + self._rng.uniform(-4, 8), 1, colours, 0, up=110.0)
        ground = getattr(game, "ground_items", None)
        if ground is not None:
            count = self.wood_of(tree)
            spots = rules.log_spots(tree.trunk, length, falling.side, count, tree.tile_size, seed=self._key(tree))
            tmx = self._game_map.tmx_map if self._game_map is not None else None
            for x, y in spots:
                x, y = self._lying_spot(tmx, (x, y), tree.trunk)
                ground.drop(rules.WOOD_GOOD, 1, x, y)

    @staticmethod
    def _lying_spot(tmx, spot: Tuple[float, float], foot: Tuple[float, float]) -> Tuple[float, float]:
        """A log's place, moved towards the trunk's foot if it would lie where no one could reach it."""
        if tmx is None or not hasattr(tmx, "is_standable"):
            return spot
        x, y = spot
        for k in range(8):
            tx = x + (foot[0] - x) * k / 8
            for dy in (0, 8, -8):
                if tmx.is_standable(tx, y + dy):
                    return tx, y + dy
        return spot

    def _finish(self, game_state: 'GameState') -> None:
        """Gone: the tree off the map, counted as felled, the farm free to build where it stood."""
        falling, self.falling = self.falling, None
        if falling is None:
            return
        game = game_state.game
        tree = falling.tree
        tmx = self._game_map.tmx_map if self._game_map is not None else game.game_map.tmx_map
        tmx.remove_tree(tree)
        felled = getattr(game, "felled_trees", None)
        if felled is not None and getattr(tree, "tmx_id", None) is not None:
            felled.add(tree.tmx_id)
        farm = getattr(game, "farm", None)
        if farm is not None:
            farm.set_trees(tree_tiles(tmx.trees, farm.land, tmx.tile_size))
        stats = getattr(getattr(game, "depot", None), "stats", None)
        if stats is not None and hasattr(stats, "trees_felled"):
            stats.trees_felled += 1
        if hasattr(game_state, "log_event"):
            game_state.log_event("FARM", f"Felled a tree on your land ({self.wood_of(tree)} Wood)")

    def _set_tree_poses(self) -> None:
        """How the trees chopped and the one falling lean this frame, for the map view (``TMXMap.tree_poses``)."""
        if self._game_map is None:
            return
        poses = self._game_map.tmx_map.tree_poses
        poses.clear()
        for key, (tree, when, blows) in list(self._last_blow.items()):
            since = self._clock - when
            if since >= rules.WIGGLE_S:
                del self._last_blow[key]
                continue
            side = 1 if (self.work.facing_right if self.target is tree else tree.trunk[0] >= self._game_map.map_player.feet[0]) else -1
            poses[tree] = (rules.wiggle_angle(since, side, blows), 1.0)
        if self.falling is not None:
            poses[self.falling.tree] = (rules.fall_angle(self.falling.t, self.falling.side), rules.fade(self.falling.t))

    # -- the bits flying --------------------------------------------------------------------------

    def _throw(self, x: float, y: float, ground: float, count: int, colours, side: int, up: float = 150.0) -> None:
        rng = self._rng
        for _ in range(count):
            vx = (side * rng.uniform(30, 110)) if side else rng.uniform(-60, 60)
            self._bits.append([x, y, vx, -rng.uniform(up * 0.4, up), 0.0, rng.uniform(0.6, 1.1),
                               rng.choice((1, 1, 2)), rng.choice(colours), ground])

    def _update_bits(self, dt: float) -> None:
        kept = []
        for bit in self._bits:
            bit[4] += dt
            if bit[4] >= bit[5]:
                continue
            if bit[1] < bit[8]:
                bit[3] += GRAVITY * dt
                bit[0] += bit[2] * dt
                bit[1] = min(bit[8], bit[1] + bit[3] * dt)
            kept.append(bit)
        self._bits = kept

    def _bit_picture(self, size: int, colour) -> pygame.Surface:
        key = (size, colour)
        picture = self._bit_pictures.get(key)
        if picture is None:
            picture = self._bit_pictures[key] = pygame.Surface((size, size))
            picture.fill(colour)
        return picture

    # -- drawing ------------------------------------------------------------------------------------

    def queue_entries(self, render_queue: List[dict], game_map, offset_x: int, offset_y: int) -> None:
        """Put the player swinging the axe in place of their own frame, and the chips flying, in the map's
        render queue."""
        self._game_map = game_map
        camera = game_map.camera
        zoom = camera.zoom
        for bit in self._bits:
            size = max(1, round(bit[6] * zoom))
            sx, sy = camera.apply(bit[0], bit[1])
            render_queue.append({'sprite': self._bit_picture(size, bit[7]), 'pos': (sx + offset_x, sy + offset_y),
                                 'y_sort': bit[8]})
        if self.target is not None:
            self.work.queue_entry(render_queue, game_map, offset_x, offset_y)

    def _shown_tree(self, game_map, game_state: 'GameState') -> Optional['Tree']:
        """The tree to show the bar over: the one being chopped, else the one pointed at, else the one last struck
        for a moment after."""
        if self.target is not None:
            return self.target
        world = self._world(pygame.mouse.get_pos())
        tree = self.tree_at(game_map.tmx_map.trees, world) if world is not None else None
        if tree is None and self._recent is not None:
            recent, when = self._recent
            if self._clock - when < BAR_LINGER_S and recent in game_map.tmx_map.trees:
                tree = recent
        return tree

    def draw(self, screen: pygame.Surface, view: pygame.Rect, game_map, game_state: 'GameState') -> None:
        """Over the tree chopped or pointed at: its health bar and what it gives, or why it may not be felled."""
        self._view, self._game_map = view, game_map
        if not self.in_hand(game_state) or game_state.info_window:
            return
        game = game_state.game
        tree = self._shown_tree(game_map, game_state)
        if tree is None or (self.falling is not None and self.falling.tree is tree):
            return
        camera = game_map.camera
        tx, ty = tree.trunk
        top = ty - (tree.image.get_height() if tree.image is not None else tree.tile_size * 4)
        sx, sy = camera.apply(tx, top)
        lines: List[Tuple[str, Tuple[int, int, int]]] = []
        health = None
        if not self.is_own(game, tree):
            lines.append(("Not your land", TEXT_RED))
        else:
            health = self.health_of(tree, getattr(game_state, "date", None))
            lines.append((f"Fell it for {self.wood_of(tree)} Wood", TEXT))
            if self.target is None and not self.near_enough(tree):
                lines.append(("Step up to it to fell it", TEXT))
        font = self._font or getattr(game, "small_font", None) or game.font
        self._font = font
        # Over the treetop, but never above the view, so a tall tree's bar stays in sight
        needed_above = len(lines) * (font.get_linesize() + 1) + (BAR_SIZE[1] + 2 if health is not None else 0)
        y = max(view.y + sy - 4, view.y + 6 + needed_above)
        if health is not None:
            rect = pygame.Rect((0, 0), BAR_SIZE)
            rect.midbottom = (view.x + sx, y)
            draw_health_bar(screen, rect, health)
            y = rect.top - 2
        for text, colour in reversed(lines):
            shadow = font.render(text, True, TEXT_SHADOW)
            face = font.render(text, True, colour)
            rect = face.get_rect(midbottom=(view.x + sx, y))
            screen.blit(shadow, rect.move(1, 1))
            screen.blit(face, rect)
            y = rect.top - 1

    @staticmethod
    def _sound(game, prefix: str, volume: float) -> None:
        sounds = getattr(game, "sounds", None) or {}
        takes = sorted(name for name in sounds if name.startswith(prefix))
        if takes and hasattr(game, "play_sound"):
            game.play_sound(random.choice(takes), volume)


def health_colour(health: float) -> Tuple[int, int, int]:
    """Green while a tree mostly stands, through yellow to red as it nears falling."""
    def mix(a, b, t):
        return tuple(round(x + (y - x) * t) for x, y in zip(a, b))
    health = max(0.0, min(1.0, health))
    if health >= 0.5:
        return mix(HEALTH_HALF, HEALTH_FULL, (health - 0.5) * 2)
    return mix(HEALTH_LOW, HEALTH_HALF, health * 2)


def draw_health_bar(screen: pygame.Surface, rect: pygame.Rect, health: float) -> None:
    """A tree's health bar: what still stands filled from the left, the rest dark."""
    back = pygame.Surface(rect.size, pygame.SRCALPHA)
    back.fill(BAR_BACK)
    screen.blit(back, rect.topleft)
    if health > 0:
        inner = rect.inflate(-2, -2)
        pygame.draw.rect(screen, health_colour(health),
                         (inner.x, inner.y, max(1, round(inner.width * health)), inner.height))
    pygame.draw.rect(screen, BAR_LINE, rect, 1)


def lean_tree(sprite: pygame.Surface, tree: 'Tree', zoom: float, draw_x: float, draw_y: float, angle: float,
              opacity: float) -> Tuple[pygame.Surface, Tuple[float, float]]:
    """A tree's sprite turned by `angle` degrees about its trunk's foot, and where to draw it so the foot stays
    put; `opacity` below 1 fades it (a fallen tree giving way to its logs)."""
    pivot = pygame.Vector2(tree.stem_position * tree.tile_size * zoom, sprite.get_height())
    at = pygame.Vector2(draw_x, draw_y) + pivot
    centre_offset = pivot - pygame.Vector2(sprite.get_rect().center)
    if abs(angle) >= 0.05:
        sprite = pygame.transform.rotate(sprite, angle)
        centre_offset = centre_offset.rotate(-angle)
    elif opacity < 1.0:
        sprite = sprite.copy()
    if opacity < 1.0:
        sprite.set_alpha(max(0, round(255 * opacity)))
    centre = at - centre_offset
    rect = sprite.get_rect(center=(round(centre.x), round(centre.y)))
    return sprite, rect.topleft
