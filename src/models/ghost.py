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
UPRIGHT_SHARE = 1.2        # heads front or back when its way runs this much more down or up than across


def is_haunting(sun: float, fog: float) -> bool:
    """Whether the ghost is out: at night, in fog."""
    night = sun >= NIGHT_FROM or sun < NIGHT_TO
    return night and fog >= FOG_FROM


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

    def update(self, dt: float, sun: float, fog: float) -> None:
        """Move him on by `dt` real seconds, at the sun hour `sun` in fog `fog` (Weather.fog)."""
        wanted = is_haunting(sun, fog)
        if not self.visible and not wanted:
            return
        if not self.visible and wanted:
            # He comes at a spot of his own, unseen, and hangs there a moment first
            self.x, self.y = self._spot()
            self.target = None
            self.way = []
            self.linger_s = self._linger()
            self.facing = "front"
        step = dt / FADE_S
        self.opacity = min(1.0, self.opacity + step) if wanted else max(0.0, self.opacity - step)
        self.clock_s += dt
        self._drift(dt)
        self._bob(dt)

    def _drift(self, dt: float) -> None:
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
        goal = 1.0 if self.moving else 0.0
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
