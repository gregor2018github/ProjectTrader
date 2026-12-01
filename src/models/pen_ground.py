"""The look of the player's pens' ground: trodden ways from the gates, grass scratched bare, mud when crowded.

The wear of each tile is the farm's (``src/sim/farm/ground.py``); this draws
it, flat on the ground under the wet darkening, the puddles and everyone.

Each region of the farm with any wear gets a ``PenLook``, made once while its
shape stays the same (the layout's pens are worked out afresh whenever
something is built, finished, taken down or land bought): a *threshold* per
world pixel, the wear at which that pixel goes bare. It is low where the birds
walk most and high where they hardly go:

- smooth blotches of two sizes and a pixel grain, seeded by the map's tile
  coordinates, so a pen keeps its look when it grows;
- the ways: from every gateway (gates side by side are one) along the tiles
  to the pen's hub (the front of its coop, else of its first trough, else its
  middle), and from the hub to every trough, coop and water inside, found on
  the tiles (round what stands on them), cut smooth (Chaikin) and given a
  slight wander, a little way out of each gate too;
- a worn patch in front of each trough, coop and water;
- a strip along the fence the birds hardly scratch (greener under it).

Drawing a wear is then only comparisons, done by pygame in C: ``D = 128 +
threshold - wear`` (both halved into 0 to 127, the wear smoothed up from its
tiles), and masks of ``D`` under a level give the layers, each copied from a
small tiling texture: the grass paled and trodden from ``TRAMPLED_AHEAD``
before it goes bare, the bare scratched earth with a darker rim, droppings and
feathers on it as it wears on, and mud where it is worn far past bare, sooner
the wetter the ground (``MUD_BEHIND_DRY`` to ``MUD_BEHIND_WET``). That is made
once per step of the wear (``WEAR_STEPS``) and the wet (``WET_STEPS``), and
scaled to the zoom once; drawing is one blit per pen in view.
"""
import math
import os
import random
import zlib
from collections import deque
from typing import Dict, FrozenSet, Iterable, List, Optional, Sequence, Set, Tuple

import pygame

from ..sim.farm.config import COOPS, TROUGH, WATER_SOURCES

Tile = Tuple[int, int]
Point = Tuple[float, float]

WEAR_STEPS = 32           # the wear is drawn in these steps
WET_STEPS = 4             # and the mud by these steps of wetness
HALF = 127                # a threshold or wear of 1 in the grey surfaces
TRAMPLED_AHEAD = 0.34     # the grass pales and is trodden this much wear before it goes bare
#: Each layer in bands, (offset from where it begins, alpha), so its edge fades in rather than cuts
TRAMPLED_BANDS = ((TRAMPLED_AHEAD, 55), (TRAMPLED_AHEAD * 0.5, 95))
BARE_BANDS = ((0.06, 90), (0.0, 130), (-0.15, 170), (-0.35, 205))
LUSH_FROM = 0.42          # untouched this far from bare, the grass stands darker and lusher
LUSH_ALPHA = 70
MOSS_ALPHA = 95           # the strip along the fence, greener
#: Mud follows blotches of its own (of half and a third of a tile), and the ways only a little
#: (MUD_WAYS of the threshold), so it lies in scattered patches; it lies where those are this far
#: below the wear, dry, and sooner when wet
MUD_BLOTCH = (0.34, 0.2)
MUD_WAYS = 0.35
MUD_BEHIND_DRY = 0.7
MUD_BEHIND_WET = 0.6
MUD_BANDS = ((0.06, 150), (0.0, 225))
SPECKS_FROM = (0.0, 0.3, 0.6)   # the mean wear from which each lot of droppings and feathers lies
PLANT_CHANCE = 0.4        # a tuft, clover or dandelion on a tile
PLANT_CLEAR = 0.08        # gone once its foot is this near going bare

# The threshold: base, blotches large and small, grain
BASE = 0.14
BLOTCH = (0.44, 0.24)     # their share, of a tile and of half a tile
GRAIN = 0.10
FENCE_STRIP_PX = 3        # the strip along the fence the birds hardly scratch
FENCE_STRIP = 0.14
# The ways and patches: how far they lower the threshold, and their half widths in tiles
WAY_DEPTH = 0.56
WAY_HALF_TILES = 0.42
WAY_WANDER_PX = 2.5
SPOT_DEPTH = 0.42
SPOT_HALF_TILES = 0.95
STUB_TILES = 0.8          # how far a way runs out of its gate

# Colours (after the demo pen's painted ground, build_tools/Forest_Builder/paint_ground.py)
DRY = (168, 164, 86)
DIRT = (142, 116, 78)
SCRATCHED = (128, 102, 68)
FURROW = (96, 74, 48)
MUD_DRY = (104, 80, 54)
MUD_WET = (70, 52, 37)
MUD_SHINE = (150, 140, 128)
DROPPINGS = ((226, 222, 206), (120, 106, 80))
FEATHERS = ((246, 240, 226), (196, 150, 96), (150, 96, 56))
LUSH = (64, 104, 38)
WALL_MOSS = (70, 92, 46)
TEXTURE = 64

#: The plants that grow in a pen, cut from the deco atlas (the demo pen's motifs, 36 px or less), and how often each
DECO_ATLAS = os.path.join("assets", "map_sprites", "non_collision_deco", "non_collision_deco.png")
PLANTS = {
    "grass": (22, ((1378, 896, 29, 31), (1409, 896, 28, 29), (1505, 903, 27, 23), (1380, 930, 27, 32),
                   (1409, 928, 28, 32), (1442, 936, 31, 24), (1474, 936, 27, 20), (1918, 1184, 31, 29),
                   (1953, 1194, 32, 25), (1169, 1314, 30, 23), (1206, 1314, 30, 24), (1242, 1308, 29, 30),
                   (1450, 1308, 30, 30), (1206, 1343, 31, 27), (1242, 1344, 26, 25), (1322, 1341, 29, 29),
                   (1396, 1341, 27, 28), (1206, 1381, 30, 23))),
    "clover": (5, ((1427, 1347, 19, 22), (1292, 1373, 25, 31), (1399, 1380, 20, 24), (1426, 1376, 19, 28))),
    "dandelions": (2, ((1766, 868, 21, 24), (1832, 867, 20, 25), (1604, 993, 21, 25), (1294, 1265, 25, 27))),
}


def _hash(*parts) -> float:
    return (zlib.crc32(",".join(str(p) for p in parts).encode()) % 10007) / 10007.0


# ---------------------------------------------------------------------------------------------
# Textures, tiling, made once

_textures: Dict[str, pygame.Surface] = {}


def _texture(name: str) -> pygame.Surface:
    if name not in _textures:
        rng = random.Random(zlib.crc32(name.encode()))
        surface = pygame.Surface((TEXTURE, TEXTURE), pygame.SRCALPHA)
        if name in ("trampled", "lush", "moss"):
            colour = {"trampled": DRY, "lush": LUSH, "moss": WALL_MOSS}[name]
            for y in range(TEXTURE):
                for x in range(TEXTURE):
                    if name == "trampled" and rng.random() < 0.08:
                        surface.set_at((x, y), (*DIRT, 255))
                    else:
                        surface.set_at((x, y), (*shade(colour, rng.uniform(0.9, 1.08)), 255))
        elif name == "dirt":
            for y in range(TEXTURE):
                for x in range(TEXTURE):
                    base = SCRATCHED if rng.random() < 0.7 else DIRT
                    surface.set_at((x, y), (*shade(base, rng.uniform(0.93, 1.06)), 255))
            for _ in range(70):                    # blades of grass standing up through it, in little clumps
                x, y = rng.randrange(TEXTURE), rng.randrange(TEXTURE)
                for dx, dy in ((0, 0), (0, -1), (1, 0), (-1, 1)):
                    if rng.random() < 0.7:
                        surface.set_at(((x + dx) % TEXTURE, (y + dy) % TEXTURE), (*SCRATCHED, 70))
            for _ in range(14):                    # scratches: a few short strokes fanning back
                x, y = rng.randrange(TEXTURE), rng.randrange(TEXTURE)
                back = rng.choice((-1, 1))
                for i in range(rng.randint(2, 3)):
                    for s in range(rng.randint(3, 5)):
                        surface.set_at(((x + back * s) % TEXTURE, (y + i * 2 + (s * (i - 1)) // 3) % TEXTURE),
                                       (*FURROW, 255))
            for _ in range(40):                    # grit
                surface.set_at((rng.randrange(TEXTURE), rng.randrange(TEXTURE)), (170, 150, 116, 255))
        elif name.startswith("mud"):
            wet = int(name[3:]) / (WET_STEPS - 1)
            colour = tuple(round(a + (b - a) * wet) for a, b in zip(MUD_DRY, MUD_WET))
            for y in range(TEXTURE):
                for x in range(TEXTURE):
                    surface.set_at((x, y), (*shade(colour, rng.uniform(0.9, 1.07)), 255))
            for _ in range(int(30 * wet)):         # wet shine
                x, y = rng.randrange(TEXTURE), rng.randrange(TEXTURE)
                surface.set_at((x, y), (*MUD_SHINE, 230))
                surface.set_at(((x + 1) % TEXTURE, y), (*MUD_SHINE, 160))
            for _ in range(10):                    # footprints: a three-toed fork
                x, y = rng.randrange(TEXTURE), rng.randrange(TEXTURE)
                for dx, dy in ((0, 0), (0, 1), (-1, -1), (1, -1), (0, -1)):
                    surface.set_at(((x + dx) % TEXTURE, (y + dy) % TEXTURE), (*shade(colour, 0.7), 255))
        elif name.startswith("specks"):
            lot = int(name[6:])
            for _ in range((4, 5, 7)[lot - 1]):    # droppings: a white cap over a dark curl
                x, y = rng.randrange(1, TEXTURE - 2), rng.randrange(1, TEXTURE - 2)
                for dx, dy in rng.choice(([(0, 1), (1, 1), (1, 2)], [(0, 1), (1, 1)], [(0, 1)])):
                    surface.set_at((x + dx, y + dy), (*DROPPINGS[1], 240))
                surface.set_at((x + rng.randint(0, 1), y), (*DROPPINGS[0], 250))
            for _ in range((1, 1, 2)[lot - 1]):    # a dropped feather: quill and vane
                x, y = rng.randrange(2, TEXTURE - 6), rng.randrange(2, TEXTURE - 3)
                vane = rng.choice(FEATHERS)
                slope = rng.choice((-1, 0, 1))
                for i in range(rng.randint(3, 5)):
                    surface.set_at((x + i, y + (i * slope) // 3), (*vane, 230 if i else 160))
                surface.set_at((x, y + 1), (*vane, 120))
        _textures[name] = surface
    return _textures[name]


def shade(colour, k):
    return tuple(max(0, min(255, round(c * k))) for c in colour)


def _tiled(name: str, size: Tuple[int, int], origin: Tuple[int, int]) -> pygame.Surface:
    """A texture laid over `size` px whose top-left lies at world px `origin`, so neighbours join."""
    texture = _texture(name)
    surface = pygame.Surface(size, pygame.SRCALPHA)
    ox, oy = -(origin[0] % TEXTURE), -(origin[1] % TEXTURE)
    for y in range(oy, size[1], TEXTURE):
        for x in range(ox, size[0], TEXTURE):
            surface.blit(texture, (x, y))
    return surface


_blobs: Dict[Tuple[int, float], pygame.Surface] = {}


def _blob(radius: int, depth: float) -> pygame.Surface:
    """A round grey hump, `depth` (of HALF) in the middle falling to nothing at `radius`."""
    key = (radius, depth)
    if key not in _blobs:
        size = radius * 2 + 1
        blob = pygame.Surface((size, size))
        blob.fill((0, 0, 0))
        for y in range(size):
            for x in range(size):
                r = math.hypot(x - radius, y - radius) / radius
                if r < 1:
                    v = round(HALF * depth * (1 - r * r))
                    blob.set_at((x, y), (v, v, v))
        _blobs[key] = blob
    return _blobs[key]


# ---------------------------------------------------------------------------------------------
# Ways

def chaikin(points: Sequence[Point], rounds: int = 3) -> List[Point]:
    """The polyline's corners cut round, its ends kept."""
    pts = list(points)
    for _ in range(rounds):
        if len(pts) < 3:
            return pts
        out = [pts[0]]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            out.append((ax * 0.75 + bx * 0.25, ay * 0.75 + by * 0.25))
            out.append((ax * 0.25 + bx * 0.75, ay * 0.25 + by * 0.75))
        out.append(pts[-1])
        pts = out
    return pts


def wander(points: Sequence[Point], amount: float, seed: int, step: float = 3.0) -> List[Point]:
    """Points every `step` px along the polyline, pushed sideways by a slow wave, none at its ends."""
    lengths = [math.hypot(bx - ax, by - ay) for (ax, ay), (bx, by) in zip(points, points[1:])]
    total = sum(lengths)
    if total <= 0:
        return list(points)
    rng = random.Random(seed)
    phase, wave = rng.uniform(0, math.tau), rng.uniform(40, 70)
    out: List[Point] = []
    walked = 0.0
    for (ax, ay), (bx, by), length in zip(points, points[1:], lengths):
        if length <= 0:
            continue
        nx, ny = -(by - ay) / length, (bx - ax) / length
        s = 0.0
        while s < length:
            at = walked + s
            push = amount * math.sin(at / wave * math.tau + phase) * math.sin(math.pi * at / total)
            t = s / length
            out.append((ax + (bx - ax) * t + nx * push, ay + (by - ay) * t + ny * push))
            s += step
        walked += length
    out.append(points[-1])
    return out


def tile_route(start: Tile, goal: Tile, tiles: FrozenSet[Tile], blocked: Set[Tile]) -> List[Tile]:
    """The tiles from start to goal within `tiles`, round the blocked ones (the ends may be blocked)."""
    if start == goal:
        return [start]
    came = {start: None}
    queue = deque([start])
    while queue:
        tile = queue.popleft()
        if tile == goal:
            break
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (tile[0] + dx, tile[1] + dy)
            if nxt in tiles and nxt not in came and (nxt not in blocked or nxt == goal):
                came[nxt] = tile
                queue.append(nxt)
    if goal not in came:
        return [start, goal]
    route = [goal]
    while came[route[-1]] is not None:
        route.append(came[route[-1]])
    return route[::-1]


def gateways(edges: Iterable[Tuple[int, int, str]]) -> List[List[Tuple[int, int, str]]]:
    """Gate edges side by side (same way, touching) put together into gateways."""
    left = sorted(set(edges))
    groups: List[List[Tuple[int, int, str]]] = []
    for edge in left:
        x, y, way = edge
        for group in groups:
            if any(e[2] == way and ((way == "h" and e[1] == y and abs(e[0] - x) == 1)
                                    or (way == "v" and e[0] == x and abs(e[1] - y) == 1)) for e in group):
                group.append(edge)
                break
        else:
            groups.append([edge])
    return groups


# ---------------------------------------------------------------------------------------------

class PenLook:
    """One region's threshold map, and its pictures by wear and wet."""

    def __init__(self, tiles: FrozenSet[Tile], tile_px: int, gate_edges: Sequence[Tuple[int, int, str]] = (),
                 spots: Sequence[Tuple[Point, Tile]] = (), blocked: Set[Tile] = frozenset()) -> None:
        self.tiles = tiles
        self.t = tile_px
        xs = [x for x, _ in tiles]
        ys = [y for _, y in tiles]
        self.tile0 = (min(xs) - 1, min(ys) - 1)
        self.size_tiles = (max(xs) - min(xs) + 3, max(ys) - min(ys) + 3)
        self.origin = (self.tile0[0] * tile_px, self.tile0[1] * tile_px)
        self.size = (self.size_tiles[0] * tile_px, self.size_tiles[1] * tile_px)
        self._key = None
        self._picture: Optional[pygame.Surface] = None
        self._scaled: Dict[int, pygame.Surface] = {}
        self.ways: List[List[Point]] = []
        self._strip_rects: List[Tuple[int, int, int, int]] = []
        self.threshold = self._make_threshold(gate_edges, spots, blocked)
        strip = pygame.Surface(self.size, pygame.SRCALPHA)
        for rect in self._strip_rects:
            strip.fill((255, 255, 255, 255), pygame.Rect(rect).inflate(2, 2))
        self.fence_strip = pygame.mask.from_surface(strip)
        self.mud_base = self._noise(2, MUD_BLOTCH[0], "mud")
        self.mud_base.blit(self._noise(3, MUD_BLOTCH[1], "mud fleck"), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        ways = self.threshold.copy()
        share = round(255 * MUD_WAYS)
        ways.fill((share, share, share), special_flags=pygame.BLEND_RGB_MULT)
        self.mud_base.blit(ways, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        self.plants = self._sow(blocked)
        self._layers = {name: _tiled(name, self.size, self.origin)
                        for name in ("trampled", "lush", "moss", "dirt", "specks1", "specks2", "specks3")}
        self._mud: Dict[int, pygame.Surface] = {}

    # -- making the threshold ----------------------------------------------------------------

    def _local(self, point: Point) -> Point:
        return point[0] - self.origin[0], point[1] - self.origin[1]

    def _centre(self, tile: Tile) -> Point:
        return (tile[0] + 0.5) * self.t, (tile[1] + 0.5) * self.t

    def _noise(self, per_tile: int, share: float, salt: str) -> pygame.Surface:
        w, h = self.size_tiles[0] * per_tile, self.size_tiles[1] * per_tile
        small = pygame.Surface((w, h))
        x0, y0 = self.tile0[0] * per_tile, self.tile0[1] * per_tile
        for y in range(h):
            for x in range(w):
                v = round(HALF * share * _hash(salt, x0 + x, y0 + y))
                small.set_at((x, y), (v, v, v))
        return pygame.transform.smoothscale(small, self.size)

    def _make_threshold(self, gate_edges, spots, blocked) -> pygame.Surface:
        t = self.t
        threshold = pygame.Surface(self.size)
        base = round(HALF * BASE)
        threshold.fill((base, base, base))
        threshold.blit(self._noise(1, BLOTCH[0], "blotch"), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        threshold.blit(self._noise(2, BLOTCH[1], "fleck"), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        grain = _grain()
        ox, oy = -(self.origin[0] % grain.get_width()), -(self.origin[1] % grain.get_height())
        for y in range(oy, self.size[1], grain.get_height()):
            for x in range(ox, self.size[0], grain.get_width()):
                threshold.blit(grain, (x, y), special_flags=pygame.BLEND_RGB_ADD)
        # Allowed: the region's tiles, and a stub out of every gateway
        allowed = pygame.Surface(self.size, pygame.SRCALPHA)
        for tx, ty in self.tiles:
            allowed.fill((255, 255, 255, 255), (tx * t - self.origin[0], ty * t - self.origin[1], t, t))
        # The strip along the fence, where the region ends
        strip = round(HALF * FENCE_STRIP)
        gate_set = set(gate_edges)
        for tx, ty in self.tiles:
            lx, ly = tx * t - self.origin[0], ty * t - self.origin[1]
            for (nx, ny), edge, rect in (((tx, ty - 1), (tx, ty, "h"), (lx, ly, t, FENCE_STRIP_PX)),
                                         ((tx, ty + 1), (tx, ty + 1, "h"), (lx, ly + t - FENCE_STRIP_PX, t, FENCE_STRIP_PX)),
                                         ((tx - 1, ty), (tx, ty, "v"), (lx, ly, FENCE_STRIP_PX, t)),
                                         ((tx + 1, ty), (tx + 1, ty, "v"), (lx + t - FENCE_STRIP_PX, ly, FENCE_STRIP_PX, t))):
                if (nx, ny) not in self.tiles and edge not in gate_set:
                    self._strip_rects.append(rect)
                    threshold.fill((strip, strip, strip), rect, special_flags=pygame.BLEND_RGB_ADD)
        # The ways and the worn patches, drawn as the most any of them lowers each pixel
        worn = pygame.Surface(self.size)
        worn.fill((0, 0, 0))
        spot_blob = _blob(round(SPOT_HALF_TILES * t), SPOT_DEPTH)
        way_blob = _blob(round(WAY_HALF_TILES * t), WAY_DEPTH)
        for point, _ in spots:
            lx, ly = self._local(point)
            worn.blit(spot_blob, (round(lx) - spot_blob.get_width() // 2, round(ly) - spot_blob.get_height() // 2),
                      special_flags=pygame.BLEND_RGB_MAX)
        hub = spots[0] if spots else (self._centre(self._middle_tile()), self._middle_tile())
        routes: List[Tuple[List[Point], int, Tile, Tile, Point]] = []
        for group in gateways(gate_edges):
            start = self._gate_way_start(group)
            if start is None:
                continue
            outside, mid, inner = start
            routes.append(([outside, mid], 0, inner, hub[1], hub[0]))
            self._allow_stub(allowed, mid, outside)
        for point, tile in spots[1:]:
            routes.append(([hub[0]], 1, hub[1], tile, point))
        for index, (head, skip, start_tile, goal_tile, goal_point) in enumerate(routes):
            tiles = tile_route(start_tile, goal_tile, self.tiles, blocked)
            points = list(head) + [self._centre(tile) for tile in tiles[skip:-1]] + [goal_point]
            smooth = wander(chaikin(points), WAY_WANDER_PX,
                            zlib.crc32(f"way{self.tile0}{index}{goal_tile}".encode()))
            self.ways.append(smooth)
            for x, y in smooth:
                lx, ly = self._local((x, y))
                worn.blit(way_blob, (round(lx) - way_blob.get_width() // 2, round(ly) - way_blob.get_height() // 2),
                          special_flags=pygame.BLEND_RGB_MAX)
        threshold.blit(worn, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        self.allowed = pygame.mask.from_surface(allowed)
        return threshold

    def _allow_stub(self, allowed: pygame.Surface, mid: Point, outside: Point) -> None:
        """Let the way show a little out of its gate: an oval from the gate outwards."""
        t = self.t
        cx, cy = self._local(((mid[0] + outside[0]) / 2, (mid[1] + outside[1]) / 2))
        across = abs(outside[0] - mid[0]) < 1
        w, h = (round(t * 1.1), round(t * STUB_TILES * 1.2)) if across else (round(t * STUB_TILES * 1.2), round(t * 1.1))
        pygame.draw.ellipse(allowed, (255, 255, 255, 255), (round(cx - w / 2), round(cy - h / 2), w, h))

    def _middle_tile(self) -> Tile:
        mx = sum(x for x, _ in self.tiles) / len(self.tiles)
        my = sum(y for _, y in self.tiles) / len(self.tiles)
        return min(self.tiles, key=lambda tile: ((tile[0] - mx) ** 2 + (tile[1] - my) ** 2, tile))

    def _gate_way_start(self, group) -> Optional[Tuple[Point, Point, Tile]]:
        """A gateway's point outside, its middle on the fence line, and the tile inside its middle."""
        t = self.t
        way = group[0][2]
        if way == "h":
            y = group[0][1]
            x0, x1 = min(e[0] for e in group), max(e[0] for e in group) + 1
            mid = ((x0 + x1) / 2 * t, y * t)
            middle_x = (x0 + x1 - 1) // 2
            inside = (middle_x, y) if (middle_x, y) in self.tiles else (middle_x, y - 1)
            if inside not in self.tiles:
                return None
            out = -1 if inside[1] == y else 1
            return (mid[0], mid[1] + out * STUB_TILES * t), mid, inside
        x = group[0][0]
        y0, y1 = min(e[1] for e in group), max(e[1] for e in group) + 1
        mid = (x * t, (y0 + y1) / 2 * t)
        middle_y = (y0 + y1 - 1) // 2
        inside = (x, middle_y) if (x, middle_y) in self.tiles else (x - 1, middle_y)
        if inside not in self.tiles:
            return None
        out = -1 if inside[0] == x else 1
        return (mid[0] + out * STUB_TILES * t, mid[1]), mid, inside

    # -- drawing a wear ----------------------------------------------------------------------

    def picture(self, wear: Dict[Tile, float], wet: float) -> pygame.Surface:
        """The ground's picture at this wear (by tile) and wetness (0 to 1), at the world's size."""
        steps = tuple(round(wear.get((x, y), 0.0) * WEAR_STEPS)
                      for y in range(self.tile0[1], self.tile0[1] + self.size_tiles[1])
                      for x in range(self.tile0[0], self.tile0[0] + self.size_tiles[0]))
        wet_step = max(0, min(WET_STEPS - 1, round(wet * (WET_STEPS - 1))))
        key = (steps, wet_step)
        if key != self._key:
            self._key = key
            self._scaled = {}
            self._picture = self._draw(steps, wet_step)
        return self._picture

    def scaled(self, tile_px: int) -> Optional[pygame.Surface]:
        """The picture last made, at `tile_px` a tile."""
        if self._picture is None:
            return None
        if tile_px not in self._scaled:
            self._scaled[tile_px] = (self._picture if tile_px == self.t else pygame.transform.scale(
                self._picture, (self.size_tiles[0] * tile_px, self.size_tiles[1] * tile_px)))
        return self._scaled[tile_px]

    def _sow(self, blocked) -> List[Tuple[pygame.Surface, Tuple[int, int], Tuple[int, int]]]:
        """Tufts, clover and dandelions at spots of their own (seeded by the tile), off the ways and the fence:
        each (picture, its top-left, its foot), local px."""
        pictures = _plant_pictures()
        if not pictures:
            return []
        kinds = [(kind, weight) for kind, (weight, _) in PLANTS.items() if pictures.get(kind)]
        total = sum(weight for _, weight in kinds)
        plants = []
        for tx, ty in sorted(self.tiles):
            if (tx, ty) in blocked or _hash("plant", tx, ty) >= PLANT_CHANCE:
                continue
            pick = _hash("plant kind", tx, ty) * total
            for kind, weight in kinds:
                pick -= weight
                if pick < 0:
                    break
            options = pictures[kind]
            picture = options[int(_hash("plant look", tx, ty) * len(options))]
            fx = round((tx + 0.2 + 0.6 * _hash("plant x", tx, ty)) * self.t) - self.origin[0]
            fy = round((ty + 0.35 + 0.6 * _hash("plant y", tx, ty)) * self.t) - self.origin[1]
            if not (0 <= fx < self.size[0] and 0 <= fy < self.size[1]):
                continue
            if self.threshold.get_at((fx, fy))[0] < HALF * 0.3 or self.fence_strip.get_at((fx, fy)):
                continue
            w, h = picture.get_size()
            plants.append((picture, (fx - w // 2, fy - h + 2), (fx, fy)))
        return plants

    def _draw(self, steps: Tuple[int, ...], wet_step: int) -> pygame.Surface:
        w_tiles, h_tiles = self.size_tiles
        out = pygame.Surface(self.size, pygame.SRCALPHA)
        if not any(steps):
            return out
        small = pygame.Surface((w_tiles, h_tiles))
        for i, step in enumerate(steps):
            v = round(HALF * step / WEAR_STEPS)
            small.set_at((i % w_tiles, i // w_tiles), (v, v, v))
        worn = pygame.transform.smoothscale(small, self.size)
        level = pygame.Surface(self.size)
        level.fill((128, 128, 128))
        level.blit(self.threshold, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        level.blit(worn, (0, 0), special_flags=pygame.BLEND_RGB_SUB)

        def under(surface: pygame.Surface, offset: float) -> pygame.Mask:
            cut = max(1, min(255, round(128 + offset * HALF)))
            mask = pygame.mask.from_threshold(surface, (0, 0, 0, 255), (cut, cut, cut, 255))
            return mask.overlap_mask(self.allowed, (0, 0))

        def lay(mask: pygame.Mask, source: pygame.Surface, alpha: int) -> None:
            layer = mask.to_surface(setsurface=source, unsetcolor=(0, 0, 0, 0))
            layer.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
            out.blit(layer, (0, 0))

        grass = under(level, 0.0)
        grass.invert()
        grass = grass.overlap_mask(self.allowed, (0, 0))
        lush = under(level, LUSH_FROM)
        lush.invert()
        lay(lush.overlap_mask(self.allowed, (0, 0)), self._layers["lush"], LUSH_ALPHA)
        lay(self.fence_strip.overlap_mask(grass, (0, 0)), self._layers["moss"], MOSS_ALPHA)
        for offset, alpha in TRAMPLED_BANDS:
            lay(under(level, offset), self._layers["trampled"], alpha)
        for offset, alpha in BARE_BANDS:
            lay(under(level, offset), self._layers["dirt"], alpha)
        wet = wet_step / (WET_STEPS - 1)
        muddy = pygame.Surface(self.size)
        muddy.fill((128, 128, 128))
        muddy.blit(self.mud_base, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        muddy.blit(worn, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        behind = MUD_BEHIND_DRY + (MUD_BEHIND_WET - MUD_BEHIND_DRY) * wet
        mud = None
        for offset, alpha in MUD_BANDS:
            mud = under(muddy, offset - behind)
            if mud.count():
                if wet_step not in self._mud:
                    self._mud[wet_step] = _tiled(f"mud{wet_step}", self.size, self.origin)
                lay(mud, self._mud[wet_step], alpha)
        mean = sum(steps) / WEAR_STEPS / max(1, sum(1 for s in steps if s))
        for lot, start in enumerate(SPECKS_FROM, 1):
            if mean > start:
                specks = pygame.mask.from_surface(self._layers[f"specks{lot}"]).overlap_mask(self.allowed, (0, 0))
                if mud is not None:
                    specks.erase(mud, (0, 0))
                specks.to_surface(out, setsurface=self._layers[f"specks{lot}"], unsetcolor=None)
        clear = 128 + PLANT_CLEAR * HALF
        for picture, at, foot in self.plants:
            if level.get_at(foot)[0] >= clear:
                out.blit(picture, at)
        return out


_plants_cache: Optional[Dict[str, List[pygame.Surface]]] = None


def _plant_pictures() -> Dict[str, List[pygame.Surface]]:
    """The plants' pictures, cut once out of the deco atlas (none if it is missing)."""
    global _plants_cache
    if _plants_cache is None:
        _plants_cache = {}
        if os.path.exists(DECO_ATLAS):
            atlas = pygame.image.load(DECO_ATLAS)
            if pygame.display.get_surface() is not None:
                atlas = atlas.convert_alpha()
            for kind, (_, rects) in PLANTS.items():
                _plants_cache[kind] = [atlas.subsurface(pygame.Rect(r)).copy() for r in rects]
    return _plants_cache


_grain_surface: Optional[pygame.Surface] = None


def _grain() -> pygame.Surface:
    """A pixel grain of the threshold, tiling: ragged edges to the bare earth."""
    global _grain_surface
    if _grain_surface is None:
        rng = random.Random(zlib.crc32(b"pen grain"))
        _grain_surface = pygame.Surface((32, 32))
        for y in range(32):
            for x in range(32):
                v = round(HALF * GRAIN * rng.random())
                _grain_surface.set_at((x, y), (v, v, v))
    return _grain_surface


class PenGround:
    """Every region of the farm that has any wear, drawn."""

    def __init__(self, tile_px: int) -> None:
        self.t = tile_px
        self.looks: List[PenLook] = []
        self._layout_seen = None
        self._wear: Dict[Tile, float] = {}
        _plant_pictures()           # cut while the game loads, not when the first pen is drawn

    def update(self, farm) -> None:
        """Keep up with the farm: make the looks again when the pens changed, take the wear."""
        layout = farm.layout
        pens = layout.pens()
        wear = farm.ground.wear
        worn_regions = tuple(sorted(r.key for r in pens.regions if any(t in wear for t in r.tiles)))
        seen = (id(pens), worn_regions)
        if seen != self._layout_seen:
            self._layout_seen = seen
            self.looks = []
            built = [s for s in layout.buildings() if s.built]
            blocked = {tile for s in built for tile in layout.tiles_of(s)}
            for region in pens.regions:
                if not region.is_pen and region.key not in worn_regions:
                    continue
                spots: List[Tuple[Point, Tile]] = []
                for kinds in (COOPS, (TROUGH,), WATER_SOURCES):
                    for s in sorted((s for s in built if s.kind in kinds), key=lambda s: s.id):
                        tiles = layout.tiles_of(s)
                        if not tiles or tiles[0] not in region.tiles:
                            continue
                        x0, y0 = s.tile
                        width, height = layout.config.structure(s.kind).footprint
                        front = (x0 + width // 2 - (1 if width % 2 == 0 else 0), y0 + height)
                        if front not in region.tiles:
                            front = tiles[-1]
                        spots.append((((x0 + width / 2) * self.t, (y0 + height + 0.35) * self.t), front))
                gates = [farm.structure(gid).edge for gid in region.gates if farm.structure(gid) is not None]
                self.looks.append(PenLook(region.tiles, self.t, gates, spots, blocked))
        self._wear = wear

    def draw(self, screen: pygame.Surface, camera, offset_x: int, offset_y: int, wet: float) -> None:
        if not self.looks or not self._wear:
            return
        tile_px = round(self.t * camera.zoom)
        scale = tile_px / float(self.t)
        cam_x, cam_y = round(camera.x * scale), round(camera.y * scale)
        view = pygame.Rect(cam_x, cam_y, camera.screen_width, camera.screen_height)
        for look in self.looks:
            rect = pygame.Rect(look.tile0[0] * tile_px, look.tile0[1] * tile_px,
                               look.size_tiles[0] * tile_px, look.size_tiles[1] * tile_px)
            if not rect.colliderect(view):
                continue
            look.picture(self._wear, wet)
            picture = look.scaled(tile_px)
            if picture is not None:
                screen.blit(picture, (rect.x - cam_x + offset_x, rect.y - cam_y + offset_y))
