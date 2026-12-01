"""What stands on the farm's land, and which parts of it are pens.

Everything is laid on the map's tiles:

- A **fence** or **gate** runs along one tile edge (``Edge``): ``(x, y, "h")``
  is the top side of tile (x, y), between it and the tile above; ``(x, y, "v")``
  its left side, between it and the tile to its left. One may go wherever at
  least one of the two tiles is the player's.
- A **coop**, **trough**, **water barrel** or **well** covers a block of tiles,
  ``footprint`` wide and high from its top-left ``tile``, all of them owned, none
  under anything else, and no fence running through it. Coops and troughs must
  stand inside a pen; the water anywhere on owned land.

A **pen** is a region of owned tiles closed all round by fences and gates (no
way out to land that is not the player's) with at least one gate in its
boundary. ``find_pens`` floods the owned tiles from each one, never crossing
an edge; a region that reaches a tile not owned has a gap, one without a gate
in its boundary has no gate. Placing uses every edge laid (built or only
planned); the chickens only count edges standing.

Nothing builds itself: a structure is laid out as a plan for nothing
(``Layout.add``) and goes up only as the player works on it with the building
hammer (``Farm.hammer``), which pays its coin at the first stroke and uses its
materials a unit at a time as the work goes on (``Structure.worked``,
``Structure.used``).

No pygame.
"""
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, FrozenSet, Iterable, List, Optional, Set, Tuple

from .config import COOPS, EDGE_KINDS, GATE, TROUGH, WATER_SOURCES, FarmConfig, StructureDef
from .land import NEIGHBOURS, Land, Tile

Edge = Tuple[int, int, str]          # (x, y, "h" | "v")


def edge_between(a: Tile, b: Tile) -> Optional[Edge]:
    """The edge between two tiles side by side, or None if they are not."""
    (ax, ay), (bx, by) = a, b
    if ax == bx and abs(ay - by) == 1:
        return ax, max(ay, by), "h"
    if ay == by and abs(ax - bx) == 1:
        return max(ax, bx), ay, "v"
    return None


def tiles_of_edge(edge: Edge) -> Tuple[Tile, Tile]:
    """The two tiles either side of an edge: above and below it, or left and right of it."""
    x, y, way = edge
    return ((x, y - 1), (x, y)) if way == "h" else ((x - 1, y), (x, y))


@dataclass
class Structure:
    """One thing built (or planned and being built) on the farm."""
    id: int
    kind: str
    tile: Tile                         # a building's top-left tile; an edge's (x, y)
    way: str = ""                      # "h" or "v" for a fence or gate
    built: bool = False
    worked: float = 0.0                # hours of hammering done on it
    paid: bool = False                 # its coin paid (at the first stroke)
    used: Dict[str, int] = field(default_factory=dict)   # the materials used up on it so far
    teardown: bool = False             # marked to be taken down with the hammer (it stands till then)
    torn: float = 0.0                  # hours of tearing down done on it

    @property
    def edge(self) -> Optional[Edge]:
        return (self.tile[0], self.tile[1], self.way) if self.kind in EDGE_KINDS else None

    @property
    def is_edge(self) -> bool:
        return self.kind in EDGE_KINDS

    def tiles(self, definition: StructureDef) -> List[Tile]:
        """The tiles a building covers (none for an edge)."""
        if self.is_edge:
            return []
        width, height = definition.footprint
        x0, y0 = self.tile
        return [(x, y) for y in range(y0, y0 + height) for x in range(x0, x0 + width)]

    @property
    def started(self) -> bool:
        """Whether any work has been done on it (a plan not started is only a preview)."""
        return self.built or self.paid or self.worked > 0

    def progress(self, definition: StructureDef) -> float:
        """How far it is built, 0 to 1."""
        if self.built or definition.build_hours <= 0:
            return 1.0
        return min(1.0, max(0.0, self.worked / definition.build_hours))

    def to_dict(self) -> Dict:
        return {"id": self.id, "kind": self.kind, "tile": list(self.tile), "way": self.way, "built": self.built,
                "worked": self.worked, "paid": self.paid, "used": dict(self.used), "teardown": self.teardown,
                "torn": self.torn}

    @classmethod
    def from_dict(cls, data: Dict) -> "Structure":
        built = bool(data.get("built", False))
        # A save from before the hammer had things go up by themselves, paid for in full: they stand now
        if "worked" not in data and data.get("started"):
            built = True
        return cls(int(data["id"]), str(data["kind"]), (int(data["tile"][0]), int(data["tile"][1])),
                   str(data.get("way", "")), built, float(data.get("worked", 0.0)), bool(data.get("paid", False)),
                   {str(k): int(v) for k, v in (data.get("used") or {}).items()},
                   bool(data.get("teardown", False)), float(data.get("torn", 0.0)))


@dataclass(frozen=True)
class Region:
    """A region of owned tiles no fence divides, and what keeps it from being a pen."""
    tiles: FrozenSet[Tile]
    closed: bool                          # no way out to land not owned
    gates: Tuple[int, ...]                # the gates (structure ids) in its boundary
    gap: Optional[Edge] = None            # where it gets out, if not closed
    fenced: bool = False                  # any fence or gate in its boundary at all

    @property
    def key(self) -> Tile:
        """A name for it: its first tile, top row first."""
        return min(self.tiles, key=lambda t: (t[1], t[0]))

    @property
    def is_pen(self) -> bool:
        return self.closed and bool(self.gates)

    def problem(self) -> Optional[str]:
        if not self.closed:
            return "This is no closed pen: there is a gap in the fence around it."
        if not self.gates:
            return "This pen has no gate: put one in its fence."
        return None


@dataclass
class Pens:
    """The regions of a layout and which tile is in which."""
    regions: List[Region] = field(default_factory=list)
    by_tile: Dict[Tile, Region] = field(default_factory=dict)

    def pen_at(self, tile: Tile) -> Optional[Region]:
        """The pen a tile lies in, or None if it lies in none."""
        region = self.by_tile.get(tile)
        return region if region is not None and region.is_pen else None

    def pens(self) -> List[Region]:
        return [region for region in self.regions if region.is_pen]


def find_pens(land: Land, edges: Dict[Edge, Structure]) -> Pens:
    """Flood the owned tiles into regions, never crossing an edge in `edges`."""
    pens = Pens()
    seen: Set[Tile] = set()
    owned_tiles = sorted((tile for plot in land.owned for tile in land.tiles_of(plot)),
                         key=lambda t: (t[1], t[0]))
    for start in owned_tiles:
        if start in seen:
            continue
        tiles: Set[Tile] = {start}
        queue = deque([start])
        seen.add(start)
        closed, gap = True, None
        gates: Set[int] = set()
        fenced = False
        while queue:
            tile = queue.popleft()
            for dx, dy in NEIGHBOURS:
                other = (tile[0] + dx, tile[1] + dy)
                edge = edge_between(tile, other)
                standing = edges.get(edge)
                if standing is not None:
                    fenced = True
                    if standing.kind == GATE:
                        gates.add(standing.id)
                    continue
                if not land.owns_tile(other):
                    if closed:
                        closed, gap = False, edge
                    continue
                if other not in seen:
                    seen.add(other)
                    tiles.add(other)
                    queue.append(other)
        region = Region(frozenset(tiles), closed, tuple(sorted(gates)), gap, fenced)
        pens.regions.append(region)
        for tile in tiles:
            pens.by_tile[tile] = region
    return pens


Corner = Tuple[int, int]             # a tile corner, where fence posts stand


def edge_corners(edge: Edge) -> Tuple[Corner, Corner]:
    """The two tile corners an edge runs between."""
    x, y, way = edge
    return ((x, y), (x + 1, y)) if way == "h" else ((x, y), (x, y + 1))


def loose_ends(edges: Iterable[Edge]) -> List[Corner]:
    """The corners where a run of fences and gates stops without meeting another: the ends of a
    fence that does not close round. A fence closed all round has none; land left open beside a
    pen is no gap, only a fence that stops is."""
    count: Dict[Corner, int] = {}
    for edge in edges:
        for corner in edge_corners(edge):
            count[corner] = count.get(corner, 0) + 1
    return sorted(corner for corner, n in count.items() if n == 1)


class Layout:
    """The structures on the farm, by id, and the rules for where new ones may go."""

    def __init__(self, config: FarmConfig, land: Land) -> None:
        self.config = config
        self.land = land
        self.structures: Dict[int, Structure] = {}
        self.next_id = 1
        self._pens: Dict[bool, Optional[Pens]] = {True: None, False: None}
        #: Tiles a tree's trunk stands on (the map's, set by the farm, never saved): nothing is built there
        self.trees: Set[Tile] = set()

    # -- what is where ------------------------------------------------------------

    def changed(self) -> None:
        """Forget the pens worked out (a structure was added, finished or removed, or land bought)."""
        self._pens = {True: None, False: None}

    def edges(self, built_only: bool) -> Dict[Edge, Structure]:
        return {s.edge: s for s in self.structures.values() if s.is_edge and (s.built or not built_only)}

    def pens(self, built_only: bool = True) -> Pens:
        """The pens of the edges standing (or, with built_only False, of all laid)."""
        if self._pens[built_only] is None:
            self._pens[built_only] = find_pens(self.land, self.edges(built_only))
        return self._pens[built_only]

    def buildings(self) -> List[Structure]:
        return [s for s in self.structures.values() if not s.is_edge]

    def of_kind(self, *kinds: str, built_only: bool = True) -> List[Structure]:
        return [s for s in self.structures.values() if s.kind in kinds and (s.built or not built_only)]

    def tiles_of(self, structure: Structure) -> List[Tile]:
        return structure.tiles(self.config.structure(structure.kind))

    def occupied(self) -> Dict[Tile, Structure]:
        """Every tile under a building, built or being built."""
        return {tile: s for s in self.buildings() for tile in self.tiles_of(s)}

    def structure_at(self, tile: Tile) -> Optional[Structure]:
        return self.occupied().get(tile)

    def pen_of(self, structure: Structure, built_only: bool = True) -> Optional[Region]:
        """The pen a building stands in (all its tiles in the same one), or None."""
        tiles = self.tiles_of(structure)
        if not tiles:
            return None
        pens = self.pens(built_only)
        region = pens.pen_at(tiles[0])
        if region is None or any(pens.pen_at(t) is not region for t in tiles):
            return None
        return region

    def in_pen(self, region: Region, *kinds: str) -> List[Structure]:
        """The built structures of these kinds standing in a pen."""
        return [s for s in self.of_kind(*kinds) if self.pen_of(s) is region]

    def coop_places(self, region: Region) -> int:
        return sum(self.config.structure(s.kind).capacity for s in self.in_pen(region, *COOPS))

    # -- where new ones may go ------------------------------------------------------

    def why_not_edge(self, edge: Edge) -> Optional[str]:
        """Why a fence or gate cannot go along this edge, or None if it can."""
        a, b = tiles_of_edge(edge)
        if not (self.land.owns_tile(a) or self.land.owns_tile(b)):
            return "You can only build on your own land."
        if a in self.trees or b in self.trees:
            return "A tree stands in the way."
        if edge in self.edges(built_only=False):
            return "There is a fence there already."
        occupied = self.occupied()
        if a in occupied and occupied[a] is occupied.get(b):
            return "A fence cannot run through a building."
        return None

    def why_not_building(self, kind: str, tile: Tile) -> Optional[str]:
        """Why a building of `kind` cannot stand with its top-left at `tile`, or None if it can."""
        definition = self.config.structure(kind)
        probe = Structure(0, kind, tile)
        tiles = probe.tiles(definition)
        if not all(self.land.owns_tile(t) for t in tiles):
            return "You can only build on your own land."
        if any(t in self.trees for t in tiles):
            return "A tree stands there."
        occupied = self.occupied()
        if any(t in occupied for t in tiles):
            return "Something stands there already."
        edges = self.edges(built_only=False)
        for t in tiles:
            for dx, dy in ((1, 0), (0, 1)):
                other = (t[0] + dx, t[1] + dy)
                if other in tiles and edge_between(t, other) in edges:
                    return "A fence runs through that spot."
        if kind in COOPS or kind == TROUGH:
            pens = self.pens(built_only=False)
            region = pens.pen_at(tiles[0])
            if region is None or any(pens.pen_at(t) is not region for t in tiles):
                around = pens.by_tile.get(tiles[0])
                if around is not None and around.fenced and around.closed and around.problem():
                    return around.problem()
                return "Coops and troughs must stand inside a pen."
        return None

    def add(self, kind: str, tile: Tile, way: str) -> Structure:
        """Lay out a new structure as a plan, to be hammered up (no checks: see the why_not_*)."""
        structure = Structure(self.next_id, kind, tile, way)
        self.structures[structure.id] = structure
        self.next_id += 1
        self.changed()
        return structure

    def remove(self, structure_id: int) -> Optional[Structure]:
        structure = self.structures.pop(structure_id, None)
        if structure is not None:
            self.changed()
        return structure

    def pens_without(self, structure_id: int) -> Pens:
        """The pens of the edges standing if this structure were gone."""
        edges = {e: s for e, s in self.edges(built_only=True).items() if s.id != structure_id}
        return find_pens(self.land, edges)

    def water_sources(self) -> List[Structure]:
        return self.of_kind(*WATER_SOURCES)

    # -- the save ------------------------------------------------------------------

    def to_list(self) -> List[Dict]:
        return [s.to_dict() for s in sorted(self.structures.values(), key=lambda s: s.id)]

    def load(self, data: Iterable[Dict]) -> None:
        self.structures = {}
        for item in data or ():
            try:
                structure = Structure.from_dict(item)
            except (KeyError, TypeError, ValueError, IndexError):
                continue
            if structure.kind in self.config.structures:
                self.structures[structure.id] = structure
        self.next_id = max(self.structures, default=0) + 1
        self.changed()
