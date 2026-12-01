"""Felling the trees on the player's own land with the felling axe: the rules and numbers, no pygame.

A tree on land the player owns (so far the plots of their farm, ``Land.owns_tile``
of the tile under its trunk, ``on_own_land``) can be cut down with the axe
(``ui/helper_modules/felling_axe.py``). Each swing that lands is a blow; the
tree takes ``blows_needed`` of them, more for a taller and thicker one, and
wiggles at each (``wiggle_angle``). At the last it falls away from the player
(``fall_angle``, accelerating like a falling thing over ``FALL_S``, with a small
bounce on landing), and where it lies it leaves ``wood_yield`` units of Wood
(``WOOD_GOOD``) as items on the ground (``ground_items.py``), from 1 for a
small pine to ``MAX_WOOD`` for a big oak, spread along its length
(``log_spots``).

A tree left half-chopped heals: its health (``health``, 1 untouched, 0 down)
grows back evenly over ``HEAL_HOURS`` of game time (``healed_blows``), so a
tree given up on is whole again a day later.

Which trees are down is ``FelledTrees``, their Tiled object ids, saved under
``"felled_trees"``; a felled tree is taken off the map (``TMXMap.set_felled``)
when the game starts or loads, so it neither draws, blocks nor keeps the farm's
builder off its tile.

The swing on the map (``Swing``) follows the woodhacking scene's: lifted
(``LIFT_S``), a heartbeat at the top, brought down (``STRIKE_S``), held on
the trunk a moment and drawn back; the axe's angle at each moment is what
the chopping figure is drawn at (``ui/layout_modules/chopping_pose.py``).
The building hammer swings the same way, lower and quicker
(``ui/helper_modules/tool_work.py``).
"""

import math
import random
from typing import Iterable, List, Optional, Set, Tuple

#: The good a felled tree leaves on the ground, and how many units at most
WOOD_GOOD = "Wood"
MAX_WOOD = 5
#: A tree's height (in tiles) per unit of wood: a slender pine gives less for its height than a leaf tree
TILES_PER_WOOD_BROADLEAF = 2.0
TILES_PER_WOOD_PINE = 2.5
#: A trunk at least this thick (Stem_Thick, in tiles) gives one more
THICK_STEM_TILES = 1.5

#: Blows to fell the smallest tree, and one more per so many tiles of height and of trunk thickness
BASE_BLOWS = 3
TILES_PER_BLOW = 2.5
STEM_TILES_PER_BLOW = 1.0
MAX_BLOWS = 12
#: Game hours a tree takes to heal from any number of blows short of falling
HEAL_HOURS = 24.0

# The swing, in seconds and the axe's degrees (0 pointing forward, 90 straight up), as the woodhacking scene's
REST_ANGLE = 32.0
TOP_ANGLE = 158.0
LIFT_S = 0.34
TOP_S = 0.06
STRIKE_S = 0.11
HOLD_S = 0.12
RECOVER_S = 0.22

# A tree's wiggle at a blow: its top swings away from the blow and back, dying away
WIGGLE_DEG = 2.6
#: Each blow shakes it a little more, up to so many times the first's
WIGGLE_GROWTH = 0.9
WIGGLE_S = 0.7
WIGGLE_HZ = 3.2

# Its fall: slow at first, then faster, a bounce where it lands, then gone into the logs it leaves
FALL_S = 1.45
FALL_POWER = 2.4
BOUNCE_S = 0.28
BOUNCE_DEG = 5.0
FADE_S = 0.35

#: Where the logs start along the fallen trunk, in tiles from its foot, and how far along its height they reach
LOGS_FROM_TILES = 1.0
LOGS_REACH = 0.8
#: How far a log lies off the trunk's line, in world pixels, either way
LOG_JITTER_PX = 7.0


def height_tiles(height_px: float, tile: int) -> float:
    return height_px / float(tile)


def wood_yield(height_tiles: float, broadleaf: bool, stem_thick_tiles: float = 0.0) -> int:
    """How many units of Wood a felled tree leaves: by its height and kind, one more for a thick trunk;
    from 1 to ``MAX_WOOD``."""
    per = TILES_PER_WOOD_BROADLEAF if broadleaf else TILES_PER_WOOD_PINE
    wood = height_tiles / per + (1 if stem_thick_tiles >= THICK_STEM_TILES else 0)
    return max(1, min(MAX_WOOD, int(wood + 0.5)))


def blows_needed(height_tiles: float, stem_thick_tiles: float = 0.0) -> int:
    """How many blows of the axe fell a tree: more for a taller and a thicker one."""
    blows = BASE_BLOWS + height_tiles / TILES_PER_BLOW + stem_thick_tiles / STEM_TILES_PER_BLOW
    return max(BASE_BLOWS, min(MAX_BLOWS, int(blows + 0.5)))


def healed_blows(blows: float, hours_since: float) -> float:
    """The blows still showing on a tree `hours_since` game hours after it was last struck: they grow over
    evenly, a tree struck to within one blow of falling whole again after ``HEAL_HOURS``."""
    if blows <= 0:
        return 0.0
    return max(0.0, blows * (1.0 - max(0.0, hours_since) / HEAL_HOURS))


def health(blows: float, needed: int) -> float:
    """How much of a tree is left standing: 1 untouched, 0 when the last blow fells it."""
    return max(0.0, min(1.0, 1.0 - blows / max(1, needed)))


def on_own_land(land, trunk_x: float, trunk_y: float, tile: int) -> bool:
    """Whether the tile under a tree's trunk (its foot, a pixel above its base line) is land the player owns."""
    if land is None:
        return False
    return land.owns_tile((int(trunk_x // tile), int((trunk_y - 1) // tile)))


def fall_side(trunk_x: float, player_x: float) -> int:
    """Which way a tree falls: away from the player, +1 to the right, -1 to the left."""
    return 1 if player_x <= trunk_x else -1


# ---------------------------------------------------------------------------------------------------------
# The motion: angles in degrees, the way pygame turns (counter-clockwise); a tree's top going right is negative
# ---------------------------------------------------------------------------------------------------------

def wiggle_angle(since_blow: float, side: int, blows: int = 1) -> float:
    """A tree's lean a while after a blow, its top swinging away from the axe and back, dying away."""
    if since_blow < 0 or since_blow >= WIGGLE_S:
        return 0.0
    size = WIGGLE_DEG * (1.0 + WIGGLE_GROWTH * min(1.0, max(0, blows - 1) / 6.0))
    fade = (1.0 - since_blow / WIGGLE_S) ** 2
    return -side * size * fade * math.sin(2 * math.pi * WIGGLE_HZ * since_blow)


def fall_angle(since_fall: float, side: int) -> float:
    """A falling tree's lean: from upright to lying flat over ``FALL_S``, faster and faster, then a small
    bounce up off the ground and back."""
    if since_fall <= 0:
        return 0.0
    if since_fall < FALL_S:
        lean = 90.0 * (since_fall / FALL_S) ** FALL_POWER
    else:
        t = min(1.0, (since_fall - FALL_S) / BOUNCE_S)
        lean = 90.0 - BOUNCE_DEG * math.sin(math.pi * t)
    return -side * lean


def landed(since_fall: float) -> bool:
    return since_fall >= FALL_S


def fall_over(since_fall: float) -> bool:
    """Whether the fall, its bounce and the fade into logs are all done."""
    return since_fall >= FALL_S + max(BOUNCE_S, FADE_S)


def fade(since_fall: float) -> float:
    """How much of the fallen tree still shows (1 to 0) as it gives way to its logs after landing."""
    if since_fall < FALL_S:
        return 1.0
    return max(0.0, 1.0 - (since_fall - FALL_S) / FADE_S)


class Swing:
    """One swing of a tool: its angle by the time since it began, and when it strikes. The felling axe swings
    with the defaults; the building hammer lifts less high and swings quicker (``top_angle``, ``pace``, a share
    of every one of the swing's times)."""

    #: The axe's: how long a whole swing takes, and when the blade meets the trunk
    LENGTH = LIFT_S + TOP_S + STRIKE_S + HOLD_S + RECOVER_S
    STRIKE_AT = LIFT_S + TOP_S + STRIKE_S

    def __init__(self, strike_angle: float, top_angle: float = TOP_ANGLE, pace: float = 1.0) -> None:
        self.strike_angle = strike_angle
        self.top_angle = top_angle
        self.pace = pace
        self.length = self.LENGTH * pace
        self.strike_at = self.STRIKE_AT * pace
        self.t = 0.0
        self.struck = False

    @property
    def done(self) -> bool:
        return self.t >= self.length

    @property
    def striking(self) -> bool:
        """Whether the tool is coming down or resting on what it struck (the pointer swung down)."""
        return self.strike_at - STRIKE_S * self.pace <= self.t < self.strike_at + HOLD_S * self.pace

    def advance(self, dt: float) -> bool:
        """Move on by dt seconds; True on the frame the tool strikes."""
        before = self.t
        self.t += dt
        if not self.struck and before < self.strike_at <= self.t:
            self.struck = True
            return True
        return False

    def angle(self) -> float:
        t = self.t / self.pace
        top = self.top_angle
        if t < LIFT_S:
            k = t / LIFT_S
            return REST_ANGLE + (top - REST_ANGLE) * (1 - (1 - k) ** 2)
        t -= LIFT_S
        if t < TOP_S:
            return top
        t -= TOP_S
        if t < STRIKE_S:
            k = t / STRIKE_S
            return top + (self.strike_angle - top) * k * k
        t -= STRIKE_S
        if t < HOLD_S:
            return self.strike_angle
        t -= HOLD_S
        k = min(1.0, t / RECOVER_S)
        return self.strike_angle + (REST_ANGLE - self.strike_angle) * (1 - (1 - k) ** 2)


def log_spots(foot: Tuple[float, float], height_px: float, side: int, count: int, tile: int,
              seed: int) -> List[Tuple[float, float]]:
    """Where a fallen tree's logs lie: spread along its trunk from near its foot out along most of its
    height, on the side it fell, each a little off the line (the same for the same tree)."""
    if count <= 0:
        return []
    rng = random.Random(seed)
    fx, fy = foot
    start = LOGS_FROM_TILES * tile
    end = max(start + tile * 0.5, height_px * LOGS_REACH)
    spots = []
    for i in range(count):
        share = 0.5 if count == 1 else i / (count - 1)
        along = start + (end - start) * share + rng.uniform(-0.2, 0.2) * tile
        spots.append((fx + side * along, fy + rng.uniform(-LOG_JITTER_PX, LOG_JITTER_PX)))
    return spots


class FelledTrees:
    """Which of the map's trees the player has cut down: their Tiled object ids. Saved under
    ``"felled_trees"``; a save without it has felled none."""

    def __init__(self, ids: Iterable[int] = ()) -> None:
        self.ids: Set[int] = {int(i) for i in ids}

    def __contains__(self, tree_id: object) -> bool:
        return tree_id in self.ids

    def __len__(self) -> int:
        return len(self.ids)

    def add(self, tree_id: int) -> None:
        self.ids.add(int(tree_id))

    def to_save(self) -> List[int]:
        return sorted(self.ids)

    def load(self, data: Optional[Iterable]) -> None:
        self.ids = set()
        for value in data or ():
            try:
                self.ids.add(int(value))
            except (TypeError, ValueError):
                continue
