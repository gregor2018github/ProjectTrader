"""The churchyard ghost: a townsperson's soul in his shroud, out on foggy nights.

He haunts the ``Ghost_Churchyard`` rectangle on the map's ``Movements`` layer, between the graves: he is
there only at night (by the daylight's sun hour, ``NIGHT_FROM`` to ``NIGHT_TO``) while the fog is at
least ``FOG_FROM``, fading in and out over ``FADE_S`` as either comes or goes. While there he goes about
like a townsperson, only slowly (``SPEED_PX_S``): to a spot drawn in the rectangle where a person could
stand (``standable``), round the graves by a route on the map's grid (``route``), lingers there
``LINGER_S`` turned to the viewer, and drifts on. He is y-sorted with everything else on the map, so a
gravestone or wall in front of him hides him. He has no walk, only a standing sprite for each way he heads (``facing``): he bobs up and
down instead, a little off the ground, more while drifting than while lingering (``BOB_MOVING``,
``BOB_STILL``), the bob's size gliding between the two so it never jumps. Like the townsfolk he does not
block the player. He is not saved; each time he comes he starts at a spot of his own.

He comes and goes in a breath of mist (``mist``, ``Puff``): a burst of it where he gathers as he starts to
fade in, wisps rising round him while he fades in or out (``MIST_PER_S``), and a burst again as he goes.
Whoever walks through him (``update``'s ``player``, within ``TOUCH_PX`` of him) lays him for the night
(``banished``): he goes at once in a burst of mist (``BANISH_FADE_S``) and does not come again until the
next night (``night``, any value that is the same all of one night and differs the next).

The player may speak to him (``ghost_view.GhostFigure`` stands in for him in the click menu and its speech
bubble): while someone talks to him (``talking_to``) he hangs still where he is, turned to the viewer.
He is heard as he comes and goes, a ghostly whoosh of wind (``cues``: ``ghost_appear`` as he starts to
fade in, ``ghost_vanish`` as he starts to fade out, made by ``build_tools/Sound_Synth/ghost_whoosh.py``),
louder the nearer the player and from his side (``take_cues``).
He speaks once a night: once he has said his piece (``say_piece``) and the talk is over, he goes as if
walked through, for the rest of the night.

No pygame here: ``src/ui/layout_modules/ghost_view.py`` draws him. Positions are world pixels; ``x, y``
is the point under the bottom of his wisp, where he would stand if he stood.
"""

import math
import random
from typing import Callable, List, Optional, Sequence, Tuple

Point = Tuple[float, float]

NIGHT_FROM = 21.0          # sun hours: dark enough for him
NIGHT_TO = 4.0
FOG_FROM = 0.35            # Weather.fog he needs
FADE_S = 3.0               # real seconds to fade fully in or out
MAX_OPACITY = 0.72         # never quite solid
SHIMMER = 0.08             # the opacity wavers by this share
SHIMMER_PERIOD_S = 3.7
SPEED_PX_S = 14.0          # drifting, in world pixels a real second (a townsperson walks about 60)
LINGER_S = (2.5, 7.0)      # how long he hangs still at a spot
HOVER_PX = 4.0             # the wisp's bottom over the ground, at the middle of the bob
BOB_STILL = (1.8, 2.6)     # (world pixels up and down, seconds a cycle) hanging still
BOB_MOVING = (3.6, 1.4)    # and drifting
BOB_GLIDE_S = 0.8          # how long the bob takes to change from one to the other
MIN_LEG_PX = 24.0          # a spot drawn nearer than this is drawn again
SPOT_TRIES = 20            # spots drawn in search of one he could stand on
MIST_BURST = 14            # puffs of mist where he gathers, and where he goes
MIST_PER_S = 6.0           # puffs a second while he fades in or out
MIST_LIFE_S = (1.6, 3.2)   # how long a puff lasts, rising and spreading
MIST_SPREAD_PX = 16.0      # how far from him a puff starts, across
MIST_SIZE_PX = (18.0, 32.0)    # a puff's width when it starts
MIST_GROW = 2.2            # and how much wider it is when gone
MIST_RISE_PX_S = 5.0       # how fast a puff rises
TOUCH_PX = 10.0            # the player's feet this near his lays him for the night
TOUCH_FROM = 0.3           # only once he is this much there
BANISH_FADE_S = 0.6        # he goes this fast when laid
BANISH_BURST = 24          # in this many puffs
SOUND_VOLUME = 0.25        # his whoosh, heard from near
SOUND_NEAR_PX = 128.0      # full volume this near the player (4 tiles)
SOUND_FAR_PX = 640.0       # and none from this far (20 tiles)
SOUND_PAN_PX = 320.0       # this far to one side, heard from it by SOUND_PAN_MAX
SOUND_PAN_MAX = 0.6
APPEAR_CUE = "ghost_appear"
VANISH_CUE = "ghost_vanish"
UPRIGHT_SHARE = 1.2        # heads front or back when its way runs this much more down or up than across


def is_haunting(sun: float, fog: float) -> bool:
    """Whether the ghost is out: at night, in fog."""
    night = sun >= NIGHT_FROM or sun < NIGHT_TO
    return night and fog >= FOG_FROM


class Puff:
    """A puff of mist round the ghost, in world pixels, drawn by ghost_view."""

    __slots__ = ("x", "y", "size", "life_s", "age_s", "drift")

    def __init__(self, x: float, y: float, size: float, life_s: float, drift: float) -> None:
        self.x, self.y = x, y
        self.size = size        # width when it starts
        self.life_s = life_s
        self.age_s = 0.0
        self.drift = drift      # world pixels a second sideways

    @property
    def share(self) -> float:
        """How far through its life, 0 to 1."""
        return min(1.0, self.age_s / self.life_s)

    def width(self) -> float:
        return self.size * (1.0 + (MIST_GROW - 1.0) * self.share)

    def strength(self) -> float:
        """How thick it is now, 0 to 1: it gathers quickly and thins away slowly."""
        share = self.share
        return share / 0.2 if share < 0.2 else (1.0 - share) / 0.8


class Ghost:
    """The ghost's place, heading, bob and how visible he is."""

    def __init__(self, zone: Tuple[float, float, float, float], rng: Optional[random.Random] = None,
                 standable: Optional[Callable[[float, float], bool]] = None,
                 route: Optional[Callable[[Point, Point], Optional[Sequence[Point]]]] = None) -> None:
        """
        Args:
            zone: (x, y, width, height) of the rectangle he haunts, world pixels.
            rng: For his spots and lingering; a fresh one if None.
            standable: Whether a person could stand at (x, y) (``TMXMap.is_standable``); anywhere if None.
            route: The way from one point to another round what is in it, its points from the start to
                the goal, or None if there is none (``NavGrid.find_route``); straight if None.
        """
        self.zone = zone
        self.rng = rng or random.Random()
        self.standable = standable or (lambda x, y: True)
        self.route = route or (lambda start, goal: [start, goal])
        self.x, self.y = self._spot()
        self.target: Optional[Point] = None     # the next point of his way, while he drifts
        self.way: List[Point] = []              # the points after it
        self.linger_s = self._linger()
        self.facing = "front"
        self.opacity = 0.0              # 0 gone to 1 fully there (before MAX_OPACITY)
        self.clock_s = 0.0
        self.bob_phase = 0.0
        self.bob_mix = 0.0              # 0 the still bob, 1 the drifting one
        self.mist: List[Puff] = []      # the puffs of mist round him as he comes and goes
        self.mist_rng = random.Random(self.rng.random())
        self.mist_due = 0.0             # puffs owed to MIST_PER_S
        self.banished = False           # laid for the night by the player walking through him
        self.banished_night: object = None
        self.talking_to: object = None  # whoever he is speaking with: he hangs still meanwhile
        self.said_piece = False         # has spoken tonight: goes once the talk is over
        self.leaving = False            # fading out, his vanishing already heard
        self.cues: List[str] = []       # sounds to play, APPEAR_CUE or VANISH_CUE (take_cues)

    # --- where ----------------------------------------------------------

    def _spot(self) -> Point:
        """A spot in his rectangle he could stand on (the last drawn if none of SPOT_TRIES is)."""
        x, y, w, h = self.zone
        for _ in range(SPOT_TRIES):
            spot = x + self.rng.random() * w, y + self.rng.random() * h
            if self.standable(*spot):
                return spot
        return spot

    def _linger(self) -> float:
        return self.rng.uniform(*LINGER_S)

    def _next_way(self) -> List[Point]:
        """The points of his way to a new spot, without where he is; empty if none could be found."""
        for _ in range(8):
            spot = self._spot()
            if math.hypot(spot[0] - self.x, spot[1] - self.y) < MIN_LEG_PX:
                continue
            way = self.route((self.x, self.y), spot)
            if way:
                return [tuple(point) for point in way[1:]] or [spot]
        return []

    @property
    def moving(self) -> bool:
        return self.target is not None

    @property
    def visible(self) -> bool:
        return self.opacity > 0.0

    # --- each frame -----------------------------------------------------

    def update(self, dt: float, sun: float, fog: float, player: Optional[Point] = None,
               night: object = None) -> None:
        """Move him on by `dt` real seconds, at the sun hour `sun` in fog `fog` (Weather.fog).

        `player` is where the player's feet are (world pixels), if they are about: walking through him
        lays him until `night` (the same all of one night) changes."""
        self._step_mist(dt)
        if self.banished and night != self.banished_night:
            self.banished = False
        wanted = is_haunting(sun, fog) and not self.banished
        if not self.visible and not wanted:
            return
        if not self.visible and wanted:
            # He comes at a spot of his own, unseen, and hangs there a moment first
            self.x, self.y = self._spot()
            self.target = None
            self.way = []
            self.linger_s = self._linger()
            self.facing = "front"
            self.said_piece = False            # what he said before he went last time is done with
            self.cues.append(APPEAR_CUE)
            self._burst(MIST_BURST)
        walked_through = (player is not None and self.opacity >= TOUCH_FROM
                          and math.hypot(player[0] - self.x, player[1] - self.y) <= TOUCH_PX)
        spoken = self.said_piece and self.talking_to is None
        if wanted and (walked_through or spoken):
            self.banished = True
            self.banished_night = night
            self.said_piece = False
            wanted = False
            self._burst(BANISH_BURST)
        if wanted:
            self.leaving = False
        elif not self.leaving:
            self.leaving = True
            self.cues.append(VANISH_CUE)
        was = self.opacity
        step = dt / (BANISH_FADE_S if self.banished else FADE_S)
        self.opacity = min(1.0, self.opacity + step) if wanted else max(0.0, self.opacity - step)
        if self.opacity != was:
            self.mist_due += MIST_PER_S * dt
            while self.mist_due >= 1.0:
                self.mist_due -= 1.0
                self._puff()
            if self.opacity == 0.0 and not self.banished:
                self._burst(MIST_BURST // 2)        # the last of him goes up as mist
        self.clock_s += dt
        self._drift(dt)
        self._bob(dt)

    def say_piece(self) -> None:
        """He has spoken: once the talk is over he goes for the night."""
        self.said_piece = True

    def take_cues(self, listener: Point) -> List[Tuple[str, float, float]]:
        """The sounds to play now, each (cue, left volume, right volume) as heard from `listener` (the
        player's feet, world pixels); none heard from beyond SOUND_FAR_PX. Clears the cues."""
        cues, self.cues = self.cues, []
        dx, dy = self.x - listener[0], self.y - listener[1]
        distance = math.hypot(dx, dy)
        near = 1.0 - (distance - SOUND_NEAR_PX) / (SOUND_FAR_PX - SOUND_NEAR_PX)
        volume = SOUND_VOLUME * max(0.0, min(1.0, near))
        if volume <= 0.0:
            return []
        pan = max(-1.0, min(1.0, dx / SOUND_PAN_PX)) * SOUND_PAN_MAX      # -1 all left, 1 all right
        return [(cue, volume * min(1.0, 1.0 - pan), volume * min(1.0, 1.0 + pan)) for cue in cues]

    # --- the mist -------------------------------------------------------

    def _puff(self) -> None:
        rng = self.mist_rng
        self.mist.append(Puff(
            self.x + rng.uniform(-MIST_SPREAD_PX, MIST_SPREAD_PX),
            self.y - rng.uniform(0.0, MIST_SPREAD_PX * 2.5),
            rng.uniform(*MIST_SIZE_PX), rng.uniform(*MIST_LIFE_S), rng.uniform(-3.0, 3.0)))

    def _burst(self, count: int) -> None:
        for _ in range(count):
            self._puff()

    def _step_mist(self, dt: float) -> None:
        for puff in self.mist:
            puff.age_s += dt
            puff.y -= MIST_RISE_PX_S * dt
            puff.x += puff.drift * dt
        self.mist = [puff for puff in self.mist if puff.age_s < puff.life_s]

    def _drift(self, dt: float) -> None:
        if self.talking_to is not None:
            self.facing = "front"              # he turns to whoever speaks to him and hangs there
            return
        if self.target is None:
            self.linger_s -= dt
            if self.linger_s <= 0:
                self.way = self._next_way()
                if not self.way:
                    self.linger_s = self._linger()     # nowhere to go: he hangs on and tries again
                    return
                self._head_for(self.way.pop(0))
            return
        reach = SPEED_PX_S * dt
        while reach > 0 and self.target is not None:
            dx, dy = self.target[0] - self.x, self.target[1] - self.y
            distance = math.hypot(dx, dy)
            if distance > reach:
                self.x += dx / distance * reach
                self.y += dy / distance * reach
                return
            self.x, self.y = self.target
            reach -= distance
            if self.way:
                self._head_for(self.way.pop(0))
            else:
                self.target = None
                self.linger_s = self._linger()
                self.facing = "front"          # he turns to look out at whoever is there

    def _head_for(self, point: Point) -> None:
        self.target = point
        if point != (self.x, self.y):
            self._face(point[0] - self.x, point[1] - self.y)

    def _face(self, dx: float, dy: float) -> None:
        if abs(dy) > UPRIGHT_SHARE * abs(dx):
            self.facing = "front" if dy > 0 else "back"
        else:
            self.facing = "right" if dx > 0 else "left"

    def _bob(self, dt: float) -> None:
        goal = 1.0 if self.moving and self.talking_to is None else 0.0
        change = dt / BOB_GLIDE_S
        self.bob_mix = min(goal, self.bob_mix + change) if goal > self.bob_mix else max(goal, self.bob_mix - change)
        period = BOB_STILL[1] + (BOB_MOVING[1] - BOB_STILL[1]) * self.bob_mix
        self.bob_phase = (self.bob_phase + 2 * math.pi * dt / period) % (2 * math.pi)

    # --- for drawing ----------------------------------------------------

    def lift(self) -> float:
        """How far the bottom of his wisp floats over (x, y) now, world pixels."""
        amplitude = BOB_STILL[0] + (BOB_MOVING[0] - BOB_STILL[0]) * self.bob_mix
        return HOVER_PX + amplitude * math.sin(self.bob_phase)

    def alpha(self) -> float:
        """How opaque to draw him, 0 to 1."""
        shimmer = 1.0 - SHIMMER * (0.5 + 0.5 * math.sin(2 * math.pi * self.clock_s / SHIMMER_PERIOD_S))
        return self.opacity * MAX_OPACITY * shimmer
