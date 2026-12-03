"""The ways through a room from its door to its seats, for the townsfolk walking in to sit and out again
(models/interior/seated_folk.py; drawn by ui/layout_modules/interior_view.py).

The room's floor is cut into cells of `CELL` px. A cell is open when a small pair of feet (`FEET_W` by `FEET_H`,
smaller than the player's, as townsfolk squeeze between a bench and its table) could stand at its middle
(`InteriorMap.check_object_collision`, which counts the door's gap as floor and shut inner doors as walls). The
way in starts in the door's gap, below the front wall (`door`), and is found by A* over the open cells, then
cut short wherever a straight line is clear (`_smooth`).

A seat is reached from its `approach`: the open cell reached from the door nearest the seat's hips, at most
`APPROACH_REACH` px away (between two pews, behind a bench, beside a stool). From there the sitter sits down
at once. A seat with none is sat on by someone who comes in without being seen to walk.

Routes are worked out the first time they are asked for and kept (`walkways_of`). Positions along one are
found by the distance walked (`point_at`), so whoever walks it is placed by the clock alone.
"""

import heapq
import math
from typing import Dict, List, Optional, Tuple

from .interior_map import InteriorMap

CELL = 8                       # px of the room a cell is
FEET_W, FEET_H = 12, 6         # the feet that must fit, px
APPROACH_REACH = 48            # px from a seat's hips to where it is reached from, at the most
SIGHT_STEP = 3                 # px between the points tested along a straight line

Point = Tuple[float, float]


class Walkways:
    """A room's open cells, the cells reached from its door and the ways to its seats."""

    def __init__(self, interior: InteriorMap):
        self.interior = interior
        self.cols = interior.pixel_size[0] // CELL
        self.rows = interior.pixel_size[1] // CELL
        self._open: Dict[Tuple[int, int], bool] = {}
        self.door: Optional[Point] = None
        self.reached: Dict[Tuple[int, int], int] = {}
        self._routes: Dict[Tuple[float, float], Optional[List[Point]]] = {}
        if interior.exits:
            ex = interior.exits[0]
            self.door = (float(ex.rect.centerx), float(ex.rect.bottom - FEET_H))
            start = self._cell_of(self.door)
            if self.is_open(start):
                self.reached = self._flood(start)

    # --- the cells ---

    def _cell_of(self, point: Point) -> Tuple[int, int]:
        return int(point[0] // CELL), int(point[1] // CELL)

    def _middle(self, cell: Tuple[int, int]) -> Point:
        return cell[0] * CELL + CELL / 2, cell[1] * CELL + CELL / 2

    def stands(self, point: Point) -> bool:
        """Whether small feet could stand at `point`."""
        import pygame
        x, y = point
        return not self.interior.check_object_collision(
            pygame.Rect(round(x - FEET_W / 2), round(y - FEET_H), FEET_W, FEET_H))

    def is_open(self, cell: Tuple[int, int]) -> bool:
        if cell not in self._open:
            cx, cy = cell
            inside = 0 <= cx < self.cols and 0 <= cy < self.rows
            self._open[cell] = inside and self.stands(self._middle(cell))
        return self._open[cell]

    def _neighbours(self, cell: Tuple[int, int]):
        cx, cy = cell
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == dy == 0:
                    continue
                other = (cx + dx, cy + dy)
                if not self.is_open(other):
                    continue
                if dx and dy and not (self.is_open((cx + dx, cy)) and self.is_open((cx, cy + dy))):
                    continue                     # no cutting a corner
                yield other, (1.4142 if dx and dy else 1.0)

    def _flood(self, start: Tuple[int, int]) -> Dict[Tuple[int, int], int]:
        """Every open cell reached from `start`, by its number of steps."""
        reached = {start: 0}
        frontier = [start]
        while frontier:
            nxt = []
            for cell in frontier:
                for other, _ in self._neighbours(cell):
                    if other not in reached:
                        reached[other] = reached[cell] + 1
                        nxt.append(other)
            frontier = nxt
        return reached

    # --- the ways ---

    def approach(self, hip: Point) -> Optional[Point]:
        """Where a seat whose hips are at `hip` is reached from: the reached cell nearest it, or None."""
        best, best_d = None, APPROACH_REACH
        hx, hy = hip
        r = APPROACH_REACH // CELL + 1
        cx, cy = self._cell_of(hip)
        for x in range(cx - r, cx + r + 1):
            for y in range(cy - r, cy + r + 1):
                if (x, y) not in self.reached:
                    continue
                mx, my = self._middle((x, y))
                d = math.hypot(mx - hx, my - hy)
                if d <= best_d:
                    best, best_d = (mx, my), d
        return best

    def route(self, hip: Point) -> Optional[List[Point]]:
        """The way from the door to where the seat at `hip` is reached from: points from the door's gap on,
        or None if it cannot be walked to."""
        if hip not in self._routes:
            self._routes[hip] = self._find(hip)
        return self._routes[hip]

    def _find(self, hip: Point) -> Optional[List[Point]]:
        goal_point = self.approach(hip)
        if self.door is None or goal_point is None:
            return None
        start, goal = self._cell_of(self.door), self._cell_of(goal_point)
        came: Dict[Tuple[int, int], Optional[Tuple[int, int]]] = {start: None}
        cost = {start: 0.0}
        queue = [(0.0, start)]
        while queue:
            _, cell = heapq.heappop(queue)
            if cell == goal:
                break
            for other, step in self._neighbours(cell):
                new = cost[cell] + step
                if other not in cost or new < cost[other]:
                    cost[other] = new
                    came[other] = cell
                    heapq.heappush(queue, (new + math.dist(other, goal), other))
        if goal not in came:
            return None
        cells = []
        cell: Optional[Tuple[int, int]] = goal
        while cell is not None:
            cells.append(cell)
            cell = came[cell]
        points = [self.door] + [self._middle(c) for c in reversed(cells)][1:]
        return self._smooth(points)

    def _clear(self, a: Point, b: Point) -> bool:
        steps = max(1, int(math.dist(a, b) / SIGHT_STEP))
        return all(self.stands((a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps))
                   for i in range(steps + 1))

    def _smooth(self, points: List[Point]) -> List[Point]:
        """The way cut short wherever a straight line is clear."""
        out = [points[0]]
        i = 0
        while i < len(points) - 1:
            j = len(points) - 1
            while j > i + 1 and not self._clear(points[i], points[j]):
                j -= 1
            out.append(points[j])
            i = j
        return out


def length(route: List[Point]) -> float:
    return sum(math.dist(a, b) for a, b in zip(route, route[1:]))


def point_at(route: List[Point], walked: float) -> Tuple[Point, Point]:
    """Where someone is `walked` px along `route`, and the way they head there (a unit-ish step)."""
    for a, b in zip(route, route[1:]):
        leg = math.dist(a, b)
        if walked <= leg or b is route[-1]:
            share = min(1.0, walked / leg) if leg else 1.0
            return (a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share), (b[0] - a[0], b[1] - a[1])
        walked -= leg
    return route[-1], (0.0, 1.0)


def facing_of(heading: Point) -> str:
    """The sprite's way for a heading on the screen: across or up and down, whichever is more."""
    dx, dy = heading
    if abs(dx) > abs(dy):
        return "right" if dx > 0 else "left"
    return "front" if dy > 0 else "back"


_cache: Dict[str, Walkways] = {}


def walkways_of(interior: InteriorMap) -> Walkways:
    """The room's walkways, made once (with its doors as they stand the first time)."""
    if interior.name not in _cache or _cache[interior.name].interior is not interior:
        _cache[interior.name] = Walkways(interior)
    return _cache[interior.name]
