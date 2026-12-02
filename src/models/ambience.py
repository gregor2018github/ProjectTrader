"""Ambient loops on the map: sounds that run on and on, only louder or softer.

Each runs on a mixer channel of its own, reserved in Game.init_pygame() so
that one-off sounds never take it. How loud each is comes from where the
player stands (and when):

- the mill's gears, by the distance from the mill's walls
  (MILL_VOLUME_BY_DISTANCE);
- birdsong in the woods by day: there is no "forest" object, the trees
  themselves say where the woods are, so a wood grown with the Forest
  Builder sings without more ado. Every tree's stem within
  FOREST_RADIUS_TILES counts, the nearer the more, and FOREST_FULL_COVER of
  them make a wood (FOREST_BIRDS_VOLUME); a lone tree in a field is hardly
  heard. That is worked out once per tile (Cover), not every frame.
  Birds sing from dawn to dusk (BIRDS_BY_HOUR);
- crickets in nature by night: nature is wherever the town is not, the
  buildings (not fences or decorations) within TOWN_RADIUS_TILES counting,
  the nearer the more, also worked out once per tile; TOWN_FULL_COVER of
  them silence the crickets. They sing from dusk to dawn (CRICKETS_BY_HOUR),
  up to CRICKETS_VOLUME out in the fields and woods;
- the river and the sea, by the distance to the nearest water of each
  (RIVER_VOLUME_BY_DISTANCE, SEA_VOLUME_BY_DISTANCE). The map's water is one
  body, so which is which is read off its shape (split_water): open water
  is the sea, with the bay; narrow water the rivers and streams. The
  distances are worked out once per tile too (Distance);
- the market's crowd, by the distance to the nearest open booth
  (MARKET_VOLUME_BY_DISTANCE): a booth is open while one of its traders
  minds it, so the crowd is there by day, thins as the booths pack up, and
  is gone once the last one is shut. Each booth's crowd swells over
  MARKET_SWELL_HOURS of game time after it opens and dies away as long
  after it shuts (Ambience.bustle). Booths standing together make one
  market (group_markets), and each market has a recording of its own
  (MARKET_LOOPS, the biggest market first);
- the quiet streets, where houses stand close together (STREETS_BY_HOUSES,
  by a Cover of the houses, booths not counted): a lone house out in the
  country is not enough for it. It gives way to a market's crowd;
- the rain, by how hard it rains (Weather.rain, up to RAIN_VOLUME): four
  recordings from drizzle to downpour (RAIN_LAYERS), each on a channel of
  its own, fading into one another as the rain grows heavier or eases off.
  Rain also hushes the birds and the crickets (RAIN_HUSHES_BIRDS,
  RAIN_HUSHES_CRICKETS).

Every loop glides towards the volume it is given (LOOP_GLIDE_PER_S) rather
than jumping, as when the nearest booth shuts, and it starts from silence.
"""

import datetime
import heapq
from typing import Iterable, Optional, Sequence, Set, Tuple

import pygame

from ..config.constants import (
    BIRDS_BY_HOUR, CRICKETS_BY_HOUR, CRICKETS_VOLUME, FOREST_BIRDS_VOLUME, FOREST_FULL_COVER,
    FOREST_RADIUS_TILES, MARKET_GROUP_TILES, MARKET_LOOPS, MARKET_SWELL_HOURS, MARKET_VOLUME_BY_DISTANCE, MILL_VOLUME_BY_DISTANCE, RAIN_HUSHES_BIRDS,
    RAIN_HUSHES_CRICKETS, RAIN_LAYERS, RAIN_VOLUME, RIVER_VOLUME_BY_DISTANCE, SEA_VOLUME_BY_DISTANCE, STREETS_BY_HOUSES, TOWN_FULL_COVER,
    TOWN_RADIUS_TILES,
)
from .institutions.market import Market
from .daylight import sun_hour

LOOP_GLIDE_PER_S = 0.5         # how fast a loop's volume may change, per second (1.0 is all of it)
AMBIENCE_FIRST_CHANNEL = 1      # channel 0 is the player's footsteps'
#: Objects on the houses' layer that do not make a place a town: fences, decorations, bare collision boxes, stumps
NOT_TOWN_BUILDINGS = ('Fence', 'Gate', 'Deco', 'Collision Box', 'Stomp')
#: Water is open - sea - where at least SEA_OPENNESS of the square SEA_REACH tiles around a tile is water;
#: narrower water is river. Water within SEA_REACH of open water is sea too: its shores and the harbour.
SEA_REACH = 6
SEA_OPENNESS = 0.75
RIVER_MIN_TILES = 100           # narrow water in pieces smaller than this is the sea's too
OPEN_SEA_TILES = 24             # the sea with waves: this far from the map's edge through the water, not the bay


def by_steps(steps: Sequence[Tuple[float, float]], x: float) -> float:
    """The value at *x* in a table of (x, value) steps, blended linearly between them, held beyond the ends."""
    if x <= steps[0][0]:
        return steps[0][1]
    for (x0, v0), (x1, v1) in zip(steps, steps[1:]):
        if x < x1:
            return v0 + (v1 - v0) * (x - x0) / (x1 - x0)
    return steps[-1][1]


def smoothstep(t: float) -> float:
    """0 to 1 along an S-curve: slow at both ends."""
    t = min(max(t, 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def distance_to_rect(x: float, y: float, rect: pygame.Rect) -> float:
    """How far the point is from the rect's edge; 0 inside it."""
    dx = max(rect.left - x, 0, x - rect.right)
    dy = max(rect.top - y, 0, y - rect.bottom)
    return (dx * dx + dy * dy) ** 0.5


class TileField:
    """A number per tile of the map, read at any world point blended from the tile centres around it."""

    def __init__(self, tile_size: int, tiles_wide: int, tiles_high: int, fill: float) -> None:
        self.tile_size = tile_size
        self.wide = tiles_wide
        self.high = tiles_high
        self.cells = [fill] * (tiles_wide * tiles_high)

    def at(self, x: float, y: float) -> float:
        """The value at a world point, blended from the tile centres around it."""
        fx = min(max(x / self.tile_size - 0.5, 0.0), self.wide - 1.0)
        fy = min(max(y / self.tile_size - 0.5, 0.0), self.high - 1.0)
        x0, y0 = int(fx), int(fy)
        x1, y1 = min(x0 + 1, self.wide - 1), min(y0 + 1, self.high - 1)
        tx, ty = fx - x0, fy - y0
        c = self.cells
        top = c[y0 * self.wide + x0] * (1 - tx) + c[y0 * self.wide + x1] * tx
        bottom = c[y1 * self.wide + x0] * (1 - tx) + c[y1 * self.wide + x1] * tx
        return top * (1 - ty) + bottom * ty


class Cover(TileField):
    """How much of something (trees, buildings) is around every spot of the map, worked out once.

    Each tile's centre gets the sum over the points within *radius_tiles*,
    each counting 1 - distance / radius (so 1 on the spot, nothing at the
    edge). A point only touches the tiles within its radius, so building it
    takes a fraction of a second; asking is a lookup of the four tiles around
    the point, blended, so a loop swells smoothly rather than tile by tile.
    """

    def __init__(self, points: Iterable[Tuple[float, float]], radius_tiles: float,
                 tile_size: int, tiles_wide: int, tiles_high: int) -> None:
        super().__init__(tile_size, tiles_wide, tiles_high, 0.0)
        reach = int(radius_tiles) + 1
        for x, y in points:
            sx, sy = x / tile_size, y / tile_size   # in tiles
            for ty in range(max(0, int(sy) - reach), min(tiles_high, int(sy) + reach + 1)):
                for tx in range(max(0, int(sx) - reach), min(tiles_wide, int(sx) + reach + 1)):
                    dist = ((tx + 0.5 - sx) ** 2 + (ty + 0.5 - sy) ** 2) ** 0.5
                    if dist < radius_tiles:
                        self.cells[ty * tiles_wide + tx] += 1.0 - dist / radius_tiles


class Distance(TileField):
    """How far, in tiles, every tile is from the nearest of some tiles, worked out once; *beyond* where farther.

    A search outwards from those tiles (8 neighbours, diagonals costing their
    length) that stops at *beyond*, so only the land near them is visited.
    """

    def __init__(self, tiles: Set[Tuple[int, int]], beyond: float,
                 tile_size: int, tiles_wide: int, tiles_high: int) -> None:
        super().__init__(tile_size, tiles_wide, tiles_high, beyond)
        cells = self.cells
        queue = []
        for tx, ty in tiles:
            if 0 <= tx < tiles_wide and 0 <= ty < tiles_high:
                cells[ty * tiles_wide + tx] = 0.0
                queue.append((0.0, tx, ty))
        heapq.heapify(queue)
        steps = [(dx, dy, (dx * dx + dy * dy) ** 0.5) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
        while queue:
            dist, tx, ty = heapq.heappop(queue)
            if dist > cells[ty * tiles_wide + tx]:
                continue
            for dx, dy, cost in steps:
                nx, ny = tx + dx, ty + dy
                if 0 <= nx < tiles_wide and 0 <= ny < tiles_high:
                    near = dist + cost
                    if near < cells[ny * tiles_wide + nx] and near < beyond:
                        cells[ny * tiles_wide + nx] = near
                        heapq.heappush(queue, (near, nx, ny))


def split_water(water: Set[Tuple[int, int]], tiles_wide: int,
                tiles_high: int) -> Tuple[Set[Tuple[int, int]], Set[Tuple[int, int]]]:
    """(sea, river) water tiles: see SEA_REACH, SEA_OPENNESS and RIVER_MIN_TILES."""
    def window_counts(marked: Set[Tuple[int, int]]):
        """How many marked tiles are in the square of SEA_REACH around a tile, by a summed-area table."""
        table = [[0] * (tiles_wide + 1) for _ in range(tiles_high + 1)]
        for y in range(tiles_high):
            row = 0
            above, here = table[y], table[y + 1]
            for x in range(tiles_wide):
                row += (x, y) in marked
                here[x + 1] = above[x + 1] + row

        def count(x: int, y: int) -> int:
            x0, y0 = max(0, x - SEA_REACH), max(0, y - SEA_REACH)
            x1, y1 = min(tiles_wide, x + SEA_REACH + 1), min(tiles_high, y + SEA_REACH + 1)
            return table[y1][x1] - table[y0][x1] - table[y1][x0] + table[y0][x0]
        return count

    water_near = window_counts(water)
    full = (2 * SEA_REACH + 1) ** 2
    open_water = {tile for tile in water if water_near(*tile) >= SEA_OPENNESS * full}
    open_near = window_counts(open_water)
    sea = {tile for tile in water if open_near(*tile) > 0}
    # A river is long: what is left over in small pieces (the water between the piers) is the sea's
    left = water - sea
    while left:
        stack, piece = [left.pop()], []
        while stack:
            x, y = stack.pop()
            piece.append((x, y))
            for near in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if near in left:
                    left.remove(near)
                    stack.append(near)
        if len(piece) < RIVER_MIN_TILES:
            sea.update(piece)
    return sea, water - sea


def open_sea(sea: Set[Tuple[int, int]], tiles_wide: int, tiles_high: int) -> Set[Tuple[int, int]]:
    """The sea's tiles out at sea: within OPEN_SEA_TILES of the map's edge, going through the sea.

    The bay is open water too, but reaches far inland from the edge; it and
    the harbour in it are calm, without the waves.
    """
    edge = [(x, y) for x, y in sea if x in (0, tiles_wide - 1) or y in (0, tiles_high - 1)]
    reached = set(edge)
    ring = edge
    for _ in range(OPEN_SEA_TILES):
        ring = [near for x, y in ring for near in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
                if near in sea and near not in reached]
        reached.update(ring)
    return reached


def group_markets(booths: Sequence[Market], tile_size: int) -> list:
    """The booths in markets: a booth whose centre is within MARKET_GROUP_TILES of another's walls is in its market.

    Biggest market first, so each keeps its recording (MARKET_LOOPS) however the booths are listed.
    """
    reach = MARKET_GROUP_TILES * tile_size
    markets: list = []
    for booth in booths:
        near = [m for m in markets
                if any(distance_to_rect(*booth.collision_rect.center, other.collision_rect) < reach for other in m)]
        merged = [booth] + [b for m in near for b in m]
        markets = [m for m in markets if m not in near] + [merged]
    return sorted(markets, key=lambda m: (-len(m), min(b.collision_rect.y for b in m)))


class AmbientLoop:
    """One looping sound on a channel of its own, gliding towards the volume it is given.

    The volume is the sound's own, not the channel's: play() resets a
    channel to full volume, and a mixer fade-in (fade_ms) fades towards that
    full volume whatever is set meanwhile, so either would blare for a moment
    at the start. The sound's volume is set before it plays; from there it
    glides, by LOOP_GLIDE_PER_S, from silence to the volume asked for.
    """

    def __init__(self, sound: Optional[pygame.mixer.Sound], channel_id: int) -> None:
        self.sound = sound
        self.channel = pygame.mixer.Channel(channel_id)
        self.level = 0.0          # the volume it plays at now
        self.last_tick = 0        # pygame ticks of the last update

    def update(self, volume: float, audible: bool) -> None:
        """Play on, gliding to *volume*; paused while not *audible*. Starts again if something stopped every sound."""
        if not self.sound:
            return
        now = pygame.time.get_ticks()
        elapsed = (now - self.last_tick) / 1000
        self.last_tick = now
        if not audible:
            self.channel.pause()
            return
        if self.channel.get_sound() is not self.sound:
            self.level = 0.0
            self.sound.set_volume(0.0)
            self.channel.play(self.sound, loops=-1)
            self.channel.set_volume(1.0)
        step = LOOP_GLIDE_PER_S * min(elapsed, 0.25)   # a long gap (loading, paused) is no excuse to jump
        self.level = min(volume, self.level + step) if volume > self.level else max(volume, self.level - step)
        self.sound.set_volume(self.level)
        self.channel.unpause()

    def stop(self) -> None:
        self.channel.stop()


class Muffled:
    """A loop heard through walls: every volume it is given taken down to `muffle` of it."""

    def __init__(self, loop: AmbientLoop, muffle: float) -> None:
        self.loop = loop
        self.muffle = muffle

    def update(self, volume: float, audible: bool) -> None:
        self.loop.update(volume * self.muffle, audible)


class Ambience:
    """The map's ambient loops; channels from *first_channel* on, which Game.init_pygame() reserves.

    Made while the game loads, which is when the trees' and the buildings'
    cover and the distances to the water are worked out.
    """

    CHANNELS = 5 + len(MARKET_LOOPS) + 1 + len(RAIN_LAYERS) + 1      # the last: the hearth, indoors

    def __init__(self, sounds: dict, first_channel: int, tmx_map) -> None:
        self.mill = AmbientLoop(sounds.get('amb_mill_interior_loop'), first_channel)
        self.forest_birds = AmbientLoop(sounds.get('amb_birds_day_loop'), first_channel + 1)
        self.crickets = AmbientLoop(sounds.get('amb_crickets_night_loop'), first_channel + 2)
        self.river = AmbientLoop(sounds.get('amb_river_loop'), first_channel + 3)
        self.sea = AmbientLoop(sounds.get('amb_sea_waves_loop'), first_channel + 4)
        channel = first_channel + 5
        self.markets = [AmbientLoop(sounds.get(name), channel + i) for i, name in enumerate(MARKET_LOOPS)]
        channel += len(MARKET_LOOPS)
        self.streets = AmbientLoop(sounds.get('amb_town_streets_quiet_loop'), channel)
        channel += 1
        self.rain = [(AmbientLoop(sounds.get(name), channel + i), steps)
                     for i, (name, steps) in enumerate(RAIN_LAYERS)]
        channel += len(RAIN_LAYERS)
        #: The fire in the hearth of the room the player is in (models/interior/)
        self.hearth = AmbientLoop(sounds.get('amb_fire_hearth_loop'), channel)
        ts = tmx_map.tile_size
        booths = [house for house in tmx_map.houses if isinstance(house, Market)]
        #: (booths, loop) for every market, the loops taken in turn from the biggest market on
        self.market_booths = [(market, self.markets[i % len(self.markets)])
                              for i, market in enumerate(group_markets(booths, ts))]
        #: how busy each booth is, 0 to 1 (by id), and the game time it was worked out for
        self.bustle: dict = {}
        self.bustle_date: Optional[datetime.datetime] = None
        size = (ts, tmx_map.tmx_data.width, tmx_map.tmx_data.height)
        stems = [(tree.x + tree.stem_position * ts, tree.y) for tree in tmx_map.trees]
        self.trees = Cover(stems, FOREST_RADIUS_TILES, *size)
        buildings = [house.collision_rect.center for house in tmx_map.houses
                     if not (house.name or '').startswith(NOT_TOWN_BUILDINGS)]
        self.town = Cover(buildings, TOWN_RADIUS_TILES, *size)
        houses = [house.collision_rect.center for house in tmx_map.houses
                  if not isinstance(house, Market) and not (house.name or '').startswith(NOT_TOWN_BUILDINGS)]
        self.houses = Cover(houses, TOWN_RADIUS_TILES, *size)
        sea, river = split_water(tmx_map.water_tiles, tmx_map.tmx_data.width, tmx_map.tmx_data.height)
        self.to_river = Distance(river, RIVER_VOLUME_BY_DISTANCE[-1][0], *size)
        waves = open_sea(sea, tmx_map.tmx_data.width, tmx_map.tmx_data.height)
        self.to_sea = Distance(waves, SEA_VOLUME_BY_DISTANCE[-1][0], *size)

    def update(self, tmx_map, player, date: datetime.datetime, audible: bool, rain: float = 0.0,
               at: Optional[Tuple[float, float]] = None, muffle: float = 1.0, rain_muffle: Optional[float] = None,
               hearth: float = 0.0) -> None:
        """Set every loop's volume for where the player stands, the time of day and how hard it rains.

        Inside a building (models/interior/) `at` is where they are in the town (their door's step),
        every loop is heard `muffle` as loud and the rain on the roof `rain_muffle` as loud, and the
        fire in the hearth at `hearth`."""
        if at is not None:
            px, py = at
        else:
            px = player.x + player.width / 2
            py = player.y + player.height / 2
        rain_muffle = muffle if rain_muffle is None else rain_muffle
        self.hearth.update(hearth, audible)
        self._outdoors(tmx_map, date, audible, rain, px, py, muffle)
        for layer, steps in self.rain:
            layer.update(RAIN_VOLUME * by_steps(steps, rain) * rain_muffle, audible)

    def _outdoors(self, tmx_map, date, audible, rain, px, py, muffle):
        """Every loop of the town, the countryside and the water, `muffle` as loud as out of doors."""
        mill_loop, birds_loop, crickets_loop = (Muffled(self.mill, muffle), Muffled(self.forest_birds, muffle),
                                                Muffled(self.crickets, muffle))
        river_loop, sea_loop, streets_loop = (Muffled(self.river, muffle), Muffled(self.sea, muffle),
                                              Muffled(self.streets, muffle))

        mill = 0.0
        if tmx_map.mills:
            tiles = min(distance_to_rect(px, py, m.collision_rect) for m in tmx_map.mills) / tmx_map.tile_size
            mill = by_steps(MILL_VOLUME_BY_DISTANCE, tiles)
        mill_loop.update(mill, audible)

        hour = sun_hour(date)   # the birds and crickets go by daylight, longer in Summer
        birds = 0.0
        daylight = by_steps(BIRDS_BY_HOUR, hour)
        if daylight > 0:
            wooded = min(1.0, self.trees.at(px, py) / FOREST_FULL_COVER)
            birds = FOREST_BIRDS_VOLUME * wooded * daylight * (1.0 - RAIN_HUSHES_BIRDS * rain)
        birds_loop.update(birds, audible)

        crickets = 0.0
        night = by_steps(CRICKETS_BY_HOUR, hour)
        if night > 0:
            nature = 1.0 - min(1.0, self.town.at(px, py) / TOWN_FULL_COVER)
            crickets = CRICKETS_VOLUME * nature * night * (1.0 - RAIN_HUSHES_CRICKETS * rain)
        crickets_loop.update(crickets, audible)

        river_loop.update(by_steps(RIVER_VOLUME_BY_DISTANCE, self.to_river.at(px, py)), audible)
        sea_loop.update(by_steps(SEA_VOLUME_BY_DISTANCE, self.to_sea.at(px, py)), audible)

        # Each market by its loudest booth: its distance's volume times how busy it is (swelling after it
        # opens, dying away after it shuts). Markets sharing a recording are heard by the nearer
        self._update_bustle(date)
        crowds = {id(loop): 0.0 for loop in self.markets}
        for booths, loop in self.market_booths:
            for booth in booths:
                busy = smoothstep(self.bustle[id(booth)])
                if busy > 0:
                    tiles = distance_to_rect(px, py, booth.collision_rect) / tmx_map.tile_size
                    crowds[id(loop)] = max(crowds[id(loop)], busy * by_steps(MARKET_VOLUME_BY_DISTANCE, tiles))
        for loop in self.markets:
            loop.update(crowds[id(loop)] * muffle, audible)

        crowd = max(crowds.values(), default=0.0) / MARKET_VOLUME_BY_DISTANCE[0][1]
        streets = by_steps(STREETS_BY_HOUSES, self.houses.at(px, py)) * (1.0 - min(1.0, crowd))
        streets_loop.update(streets, audible)


    def _update_bustle(self, date: datetime.datetime) -> None:
        """Move every booth's bustle towards 1 while it is open and 0 while shut, by game time (MARKET_SWELL_HOURS).

        On the first call (a new or loaded game) each booth starts where it is, so an open market is
        busy at once; time running backwards (a load) does the same.
        """
        hours = None if self.bustle_date is None else (date - self.bustle_date).total_seconds() / 3600
        self.bustle_date = date
        step = None if hours is None or hours < 0 else hours / MARKET_SWELL_HOURS
        for booths, _loop in self.market_booths:
            for booth in booths:
                target = 0.0 if booth.is_closed_at(date) else 1.0
                level = self.bustle.get(id(booth))
                if level is None or step is None:
                    self.bustle[id(booth)] = target
                elif target > level:
                    self.bustle[id(booth)] = min(target, level + step)
                else:
                    self.bustle[id(booth)] = max(target, level - step)

    def stop(self) -> None:
        for loop in (self.mill, self.forest_birds, self.crickets, self.river, self.sea, *self.markets, self.streets,
                     *(layer for layer, _steps in self.rain), self.hearth):
            loop.stop()
