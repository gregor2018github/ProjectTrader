"""The player's chicken farm in the game: its owner, and what of it stands and walks on the map.

The farm's rules are ``src/sim/farm/`` (no pygame). Here:

- ``DepotOwner`` lets the farm pay and take goods through the player's ``Depot``
  (miscellaneous expenses; income booked as "Chicken Farm"; feed and Wood out
  of the stock like bread held out to a sheep; Eggs into it as goods received).
- ``FarmHenView`` lets a farm bird be drawn and observed like a bird of Edric's
  pen (``Chicken``, ``ChickenWindow``).
- ``FarmOnMap`` keeps the map in step with the farm: every structure is a
  ``House`` in ``TMXMap.houses`` (so it is drawn in order, blocks the walk and
  opens a menu when clicked; a gate is a ``Gate``, a trough a ``Trough``),
  rebuilt when something is built, finished or taken down; and every bird in a
  pen is a ``FarmChicken`` in ``TMXMap.farm_chickens``. ``sync`` is called each
  game update. The land is kept out of the townsfolk's routes (``NavGrid.block_area``).

Edric's pen, its flock and troughs (models/chickens.py and the rest) are not
touched by any of it.
"""
import datetime
import math
import random
from typing import Dict, Iterable, List, Optional, Set, Tuple

import pygame

from ..sim.farm.birds import CHICK, OLD, ROOSTER, YOUNG, Bird
from ..sim.farm.config import COOPS, FENCE, GATE, TROUGH, WATER_BARREL, WELL
from ..sim.farm.farm import LAND, Farm, FarmEvent, summarise_events
from ..sim.farm.happiness import Happiness, describe as describe_happiness
from ..sim.farm.layout import Region, Structure
from ..sim.farm.traits import describe_stat
from ..sim.farm.troughs import WATER
from .chicken_coop import KEEP_CLEAR_PX, Coop
from .chickens import ADULT_KG, CHICK_SIZE, HATCHLING_SHARE, ChickenLook, observation
from .figurines.animals.chicken import Chicken
from .gate import OPEN_DOWN_SORT, Gate
from .pen_ground import PenGround
from .house import House
from .player_farm_pictures import (
    COOP_SPRITES, FENCE_H_POST, FENCE_V_POST, GATE_H_POST, GATE_V_POST, PIECE_TILES, TROUGH_EMPTY,
    barrel_picture, fence_picture, gate_picture, load, planned, tinted_feed, under_construction, well_picture,
)
from .trough import Trough

#: The category the farm's income is booked under in the depot
FARM_INCOME = "Chicken Farm"
#: The farm's news that must not be missed, in the warning box with a death of neglect (farm_news)
FARM_WARNINGS = ("herder_left",)
#: How a structure being built shows its progress: in so many steps
CONSTRUCTION_STEPS = 5
#: Grain foods, shown with the grain trough's own pictures
GRAIN = ("Wheat", "Flour")
#: Labels of the stats the player is shown
STAT_LABELS = {"laying": "Laying", "hardiness": "Hardiness", "longevity": "Longevity"}


def farm_news(events: Iterable[FarmEvent]) -> Tuple[List[str], List[str]]:
    """The farm's news of one update as (warnings, hints), each told once (summarise_events): a loss, a
    death of neglect or the herder leaving (FARM_WARNINGS), for the warning box, which a second box would
    replace, so the game joins them; something built, chicks hatched or the herder's words for a quiet hint
    on the map. A death of old age is neither: it only goes in the ledger, where the game writes every event."""
    warnings: List[str] = []
    hints: List[str] = []
    for event in summarise_events(events):
        if event.kind == "died":
            if event.cause == "neglect":
                warnings.append(event.message)
        elif event.kind in FARM_WARNINGS:
            warnings.append(event.message)
        else:
            hints.append(event.message)
    return warnings, hints


class DepotOwner:
    """The farm's owner: the player, through their depot."""

    def __init__(self, game) -> None:
        self.game = game

    @property
    def money(self) -> float:
        return self.game.depot.money

    def pay(self, amount: float, what: str) -> bool:
        if what == LAND:
            return self.game.depot.pay_for_land(amount)        # land is property, not a running cost
        return self.game.depot.book_miscellaneous(amount)

    def land_bought(self, plot, price: float) -> None:
        self.game.depot.record_land(plot, price)
        self.game.state.log_event("PROPERTY", f"Bought a plot of farm land for {price:,.0f}g")

    def earn(self, amount: float, what: str) -> None:
        self.game.depot.book_labor_income(amount, FARM_INCOME)

    def holds(self, good: str) -> int:
        return int(self.game.depot.good_stock.get(good, 0))

    def take_goods(self, goods: Dict[str, int]) -> bool:
        return self.game.depot.use_goods(goods)

    def receive_goods(self, good: str, units: int) -> bool:
        return self.game.depot.receive_goods(good, units, self.game.state.date)

    def price_of(self, good: str) -> float:
        return next((g.price for g in self.game.goods if g.name == good), 0.0)

    def set_loose_eggs(self, count: int) -> None:
        """The farm's loose eggs (its basket) are in the player's hands: let the hands hold `count`."""
        self.game.depot.sync_loose_eggs(count)


class HandsOwner(DepotOwner):
    """The farm's owner as the building hammer sees them: cash, and only the goods in their hands (a
    building's Wood and Stone must be carried to it); what comes back goes into the stock as ever."""

    def holds(self, good: str) -> int:
        return self.game.depot.carried(good)

    def take_goods(self, goods: Dict[str, int]) -> bool:
        return self.game.depot.use_carried(goods)


class FarmHenView:
    """A farm bird as the chicken drawing and the observation sheet read a hen of Edric's pen."""

    def __init__(self, bird: Bird, farm: Farm) -> None:
        self.bird = bird
        self.farm = farm
        look = bird.genome.look
        self.look = ChickenLook(look.get("head", "A"), look.get("tail", "fan"), look.get("colour", "buff"))

    @property
    def config(self):
        return self.farm.config

    @property
    def hatched(self) -> datetime.datetime:
        return self.bird.hatched

    @property
    def lifespan_days(self) -> float:
        return self.bird.lifespan_days(self.config)

    @property
    def adult_size(self) -> float:
        # A rooster is drawn a little bigger (he has no picture of his own yet)
        return self.bird.adult_size() * (1.1 if self.bird.sex == ROOSTER else 1.0)

    def age_days(self, now: datetime.datetime) -> float:
        return self.bird.age_days(now)

    def growth(self, now: datetime.datetime) -> float:
        return self.bird.growth(now, self.config)

    def youth(self, now: datetime.datetime) -> float:
        return 1.0 - self.growth(now)

    def size(self, now: datetime.datetime) -> float:
        return CHICK_SIZE + (self.adult_size - CHICK_SIZE) * math.sqrt(self.growth(now))

    def weight_kg(self, now: datetime.datetime) -> float:
        grown = ADULT_KG * self.adult_size ** 3
        return grown * (HATCHLING_SHARE + (1 - HATCHLING_SHARE) * self.growth(now) ** 1.5)

    def stage(self, now: datetime.datetime) -> str:
        stage = self.bird.stage(now, self.config)
        word = "rooster" if self.bird.sex == ROOSTER else "hen"
        if stage == CHICK:
            return "Chick"
        if stage == YOUNG:
            return f"Young {word}"
        return f"Old {word}" if stage == OLD else word.capitalize()

    @property
    def name(self) -> str:
        """What the player has named it, "" for none."""
        return self.bird.name

    def rename(self, name: str) -> None:
        self.farm.rename(self.bird.id, name)

    @property
    def is_hen(self) -> bool:
        return self.bird.sex != ROOSTER

    @property
    def mood(self) -> float:
        """How happy it is now, 0 to 1 (gliding towards ``happiness``'s target)."""
        return self.bird.mood

    def happiness(self, now: datetime.datetime) -> Optional[Happiness]:
        """What its happiness is heading for and why (src/sim/farm/happiness.py)."""
        return self.farm.happiness_of(self.bird.id, now)

    def laying_boost(self) -> float:
        """The share more eggs its happiness lets it lay than if it were miserable."""
        floor = self.config.laying.mood_floor
        return (floor + (1 - floor) * self.bird.mood) / floor - 1 if floor > 0 else 0.0

    def observation(self, now: datetime.datetime) -> List[Tuple[str, str]]:
        """Edric's pen's lines, and what only the player's own birds show: health, how it is doing, traits."""
        bird = self.bird
        lines = observation(self, now)
        lines.append(("Health", f"{bird.health * 100:.0f} %, {bird.neglect(self.config).lower()}"))
        lines.append(("Happiness", f"{bird.mood * 100:.0f} %, {describe_happiness(bird.mood).lower()}"))
        if bird.sex != ROOSTER:
            rate = bird.laying_rate(now, _season(now), self.config)
            lines.append(("Laying", f"{rate:.2f} eggs a day" + (", sitting on eggs" if bird.is_brooding(now) else "")))
        lines.append(("Traits", ", ".join(f"{label} {describe_stat(bird.genome.stat(name)).lower()}"
                                         for name, label in STAT_LABELS.items())))
        if bird.generation:
            lines.append(("Bred", f"Generation {bird.generation} on your farm"))
        return lines


def _season(now: datetime.datetime) -> str:
    from ..sim.calendar import SEASONS, game_date
    return SEASONS[game_date(now).season]


#: How often a farm chicken goes to drink at a puddle poured out in its pen, of what it does next: more while
#: it is thirsty (under three quarters of its water belly)
PUDDLE_CHANCE = 0.12
PUDDLE_CHANCE_DRY = 0.35


class FarmChicken(Chicken):
    """A chicken of the player's farm: it keeps to its pen's tiles and out of its buildings, and drinks at the
    puddles poured out in its pen (the farm counts the water it takes, sim/farm/farm.py)."""

    def __init__(self, *args, pen_tiles=frozenset(), blockers=(), tile_size: int = 32, puddles=None,
                 **kwargs) -> None:
        self.pen_tiles = pen_tiles
        self.blockers: List[pygame.Rect] = list(blockers)
        self._tile = tile_size
        self.puddles = puddles
        super().__init__(*args, tile_size=tile_size, **kwargs)

    def _next(self) -> None:
        if self.puddles is not None:
            bird, needs = getattr(self.hen, "bird", None), getattr(self.hen, "config", None)
            thirsty = bird is not None and needs is not None and bird.water < needs.needs.water_belly * 0.75
            if self.rng.random() < (PUDDLE_CHANCE_DRY if thirsty else PUDDLE_CHANCE) and self._go_to_puddle():
                return
        super()._next()

    def _go_to_puddle(self) -> bool:
        """Off to the near rim of a puddle in its pen, to drink there facing it; False with none to go to."""
        puddles = self.puddles.poured_on(self.pen_tiles)
        if not puddles:
            return False
        puddle = self.rng.choice(puddles)
        x = puddle.x + self.rng.uniform(-0.3, 0.3) * puddle.width * self._tile / 2
        y = puddle.y + puddle.height * self._tile / 2 * 0.8
        if not self._clear(x, y):
            return False
        self._start("walk")
        self.target = (x, y)
        self._to_trough = True               # pecks there with its back to the viewer, its head over the water
        return True

    @property
    def bird_id(self) -> int:
        return self.hen.bird.id

    def _clear(self, x: float, y: float) -> bool:
        if (int(x // self._tile), int(y // self._tile)) not in self.pen_tiles:
            return False
        if any(rect.collidepoint(x, y) for rect in self.blockers):
            return False
        return super()._clear(x, y)


class FarmPiece(House):
    """A fence piece, barrel or well of the farm: drawn in order by its foot, not its picture's bottom."""

    def __init__(self, *args, sort_y: float = 0.0, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.sort_y = sort_y

    @property
    def y_sort(self) -> float:
        return self.sort_y


class FarmGate(Gate):
    """A gate of the farm, one or two edges wide: drawn in order by its foot line while shut, and open by
    ``open_sort`` (a gate down the picture by its hinge post's foot, so whoever walks through the gap is
    drawn over the leaf swung open beside it)."""

    def __init__(self, *args, sort_y: float = 0.0, open_sort: Optional[float] = None, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.sort_y = sort_y
        self.open_sort = sort_y if open_sort is None else open_sort

    @property
    def y_sort(self) -> float:
        if not self.is_open:
            return self.sort_y
        return self.open_sort + (OPEN_DOWN_SORT if self.opens == "down" else 0)


def edge_chunks(structures) -> List[List[Structure]]:
    """The fences and gates as they are drawn: every straight run of edges of one kind, all built or all
    being built, in pieces of the longest painted length (PIECE_TILES) from its top or left end, the last
    one shorter where the run does not divide. Each chunk is a list of structures in order along the run."""
    lines: Dict[Tuple[str, int], List[Structure]] = {}
    for s in structures:
        if s.is_edge:
            x, y, way = s.edge
            lines.setdefault((way, y if way == "h" else x), []).append(s)
    chunks: List[List[Structure]] = []
    for (way, _), edges in sorted(lines.items()):
        along = (lambda s: s.tile[0]) if way == "h" else (lambda s: s.tile[1])
        edges.sort(key=along)
        run: List[Structure] = []
        for s in edges + [None]:
            if run and s is not None and along(s) == along(run[-1]) + 1 and s.kind == run[0].kind \
                    and s.built == run[0].built:
                run.append(s)
                continue
            while run:
                size = next(n for n in PIECE_TILES if n <= len(run))
                chunks.append(run[:size])
                run = run[size:]
            if s is not None:
                run = [s]
    return chunks


def _mirrored(picture: Optional[pygame.Surface], flip: bool) -> Optional[pygame.Surface]:
    return pygame.transform.flip(picture, True, False) if picture is not None and flip else picture


def tree_tiles(trees, land, tile: int) -> Set[Tuple[int, int]]:
    """The tiles of the land for sale that trees' trunks (their collision boxes) stand on: nothing may be
    built on them or fenced along them (``Farm.set_trees``)."""
    tiles: Set[Tuple[int, int]] = set()
    for tree in trees:
        box = getattr(tree, "collision_rect", None)
        if box is None or box.width <= 0 or box.height <= 0:
            continue
        for ty in range(box.top // tile, (box.bottom - 1) // tile + 1):
            for tx in range(box.left // tile, (box.right - 1) // tile + 1):
                if land.plot_of_tile((tx, ty)) is not None:
                    tiles.add((tx, ty))
    return tiles


class FarmOnMap:
    """Keeps the map's houses and chickens in step with the farm."""

    def __init__(self, farm: Farm, tmx_map, puddles=None) -> None:
        self.farm = farm
        self.tmx = tmx_map
        #: The map's puddles (models/puddles.py): the birds drink the water poured out in their pen
        self.puddles = puddles
        farm.puddles = puddles
        self.tile = tmx_map.tile_size
        self.houses: Dict[int, House] = {}
        self._signature = None
        self._chicken_signature = None
        self._gates_open: Dict[int, bool] = {}
        self._pictures: Dict[str, Optional[pygame.Surface]] = {}
        self._grown_hour: Optional[datetime.datetime] = None
        self.ground = PenGround(self.tile)       # the pens' ground worn by the birds (pen_ground.py)
        tmx_map.farm_chickens = []
        farm.set_trees(tree_tiles(getattr(tmx_map, "trees", ()), farm.land, self.tile))
        # The townsfolk's routes keep off every site of the land, whose fences go up while playing and which the grid,
        # made once at load, would not see: it is open grass with no door on it, so nobody needs to cross
        nav = getattr(tmx_map, "nav", None)
        if nav is not None:
            for site in farm.land.sites:
                x, y, width, height = farm.land.grid_rect_tiles(site)
                nav.block_area(pygame.Rect(x * self.tile, y * self.tile, width * self.tile, height * self.tile))

    # -- whose and where -----------------------------------------------------------------

    def reset(self, farm: Farm, now: datetime.datetime) -> None:
        """A new farm (a save loaded): everything made afresh."""
        self.farm = farm
        farm.puddles = self.puddles
        farm.set_trees(tree_tiles(getattr(self.tmx, "trees", ()), farm.land, self.tile))
        self._signature = self._chicken_signature = None
        self._gates_open = {}
        self.tmx.farm_chickens = []
        self.sync(now)

    def tile_of(self, x: float, y: float) -> Tuple[int, int]:
        return int(x // self.tile), int(y // self.tile)

    def structure_of(self, house) -> Optional[Structure]:
        sid = getattr(house, "farm_id", None)
        return self.farm.structure(sid) if sid is not None else None

    def pen_of_house(self, house) -> Optional[Region]:
        structure = self.structure_of(house)
        return self.farm.layout.pen_of(structure) if structure is not None else None

    # -- keeping up ------------------------------------------------------------------------

    def sync(self, now: datetime.datetime) -> None:
        """Rebuild what changed: the structures (and their construction pictures), troughs, chickens."""
        layout = self.farm.layout
        signature = tuple((s.id, s.built, self._step(s)) for s in sorted(layout.structures.values(), key=lambda s: s.id))
        if signature != self._signature:
            self._signature = signature
            self._rebuild(now)
        self.show_troughs()
        self.show_barrels()
        self._sync_chickens(now)
        self.ground.update(self.farm)

    def _step(self, structure: Structure) -> int:
        """How far a structure shows as built: -1 standing, -2 only planned, else its step of CONSTRUCTION_STEPS."""
        if structure.built:
            return -1
        if not structure.started:
            return -2
        return int(structure.progress(self.farm.config.structure(structure.kind)) * CONSTRUCTION_STEPS)

    def _building(self, picture: pygame.Surface, group: List[Structure]) -> pygame.Surface:
        """The picture of what is not standing yet: a preview while only planned, else going up."""
        if not any(s.started for s in group):
            return planned(picture)
        step = min(max(self._step(s), 0) for s in group) / CONSTRUCTION_STEPS
        return under_construction(picture, step)

    def _rebuild(self, now: datetime.datetime) -> None:
        for sid, house in self.houses.items():
            if isinstance(house, Gate):
                self._gates_open[sid] = house.is_open
        self.tmx.houses = [h for h in self.tmx.houses if getattr(h, "farm_id", None) is None]
        self.houses = {}
        structures = sorted(self.farm.layout.structures.values(), key=lambda s: s.id)
        # A fence or gate is drawn in pieces of up to two edges, one house standing for each edge it covers
        groups = [[s] for s in structures if not s.is_edge] + edge_chunks(structures)
        for group in groups:
            first = group[0]
            house = self._edge_chunk(group, now) if first.is_edge else self._make(first, now)
            if house is None:
                continue
            house.farm_id = first.id
            house.farm_ids = [s.id for s in group]
            house.display_name = self.farm.config.structure(first.kind).name + (
                "" if first.built else " (being built)" if first.started else " (planned)")
            if not first.built:
                # Only what stands blocks the way: the player walks up to a plan, and is never shut in by one
                house.collision_rects = []
                if hasattr(house, "_blocking"):
                    house._blocking = []
            for s in group:
                self.houses[s.id] = house
            self.tmx.houses.append(house)
        self._gates_open = {sid: v for sid, v in self._gates_open.items() if sid in self.houses}
        self._chicken_signature = None

    def _picture(self, key: str, make) -> Optional[pygame.Surface]:
        if key not in self._pictures:
            self._pictures[key] = make()
        return self._pictures[key]

    def _make(self, structure: Structure, now: datetime.datetime) -> Optional[House]:
        kind = structure.kind
        definition = self.farm.config.structure(kind)
        width, height = definition.footprint
        x0, y0 = structure.tile[0] * self.tile, structure.tile[1] * self.tile
        footprint = pygame.Rect(x0, y0, width * self.tile, height * self.tile)
        name = f"Farm_{kind}_{structure.id}"
        if kind in COOPS:
            sprite = COOP_SPRITES[kind]
            raw = self._picture(sprite.file_name, lambda: load(sprite.file_name))
            scale = footprint.width / raw.get_width() if raw is not None else 1.0
            left = footprint.left
            house = House(left, footprint.bottom, sprite.file_name, width, height, width, height, self.tile,
                          name=name, scale=scale)
            collision = footprint.inflate(-4, -footprint.height // 3).move(0, footprint.height // 6)
        elif kind == TROUGH:
            house = Trough(footprint.left, footprint.bottom, TROUGH_EMPTY, 2, 1, 2, 1, self.tile, name=name,
                           house_class="Trough")
            collision = pygame.Rect(footprint.left + 3, footprint.top + 12, footprint.width - 5, 17)
        else:
            # A barrel shows how full it is (show_barrels); a plan is shown full
            level = self.farm.barrel_level(structure.id) if kind == WATER_BARREL and structure.built else 4
            picture = self._barrel(level) if kind == WATER_BARREL else self._picture(kind, lambda: well_picture(self.tile))
            house = FarmPiece(footprint.left, footprint.bottom, "", width, height, width, height, self.tile,
                              name=name, sort_y=footprint.bottom - 2)
            house.image = picture
            house.water_level = level
            house.x = footprint.centerx - picture.get_width() / 2
            collision = footprint.inflate(-6, -footprint.height // 2).move(0, footprint.height // 4)
        house.collision_rect = collision
        house.collision_rects = [collision]
        if not structure.built and house.image is not None:
            house.image = self._building(house.image, [structure])
            house.source_image = None
            house.scaled_image_cache = {}
        return house

    def _gate_opens(self, edge) -> str:
        """Which way a gate's leaves swing, into the pen: "down" or "up" across, "east" or "west" down the
        picture (a gate with no pen either side swings down or east)."""
        x, y, way = edge
        pens = self.farm.layout.pens(built_only=False)
        if way == "h":
            return "up" if pens.pen_at((x, y)) is None and pens.pen_at((x, y - 1)) is not None else "down"
        return "west" if pens.pen_at((x, y)) is None and pens.pen_at((x - 1, y)) is not None else "east"

    def _edge_chunk(self, group: List[Structure], now: datetime.datetime) -> Optional[House]:
        """A piece of fence or a gate, one or two edges long, from its painted picture."""
        first = group[0]
        x, y, way = first.edge
        n = len(group)
        horizontal = way == "h"
        tile = self.tile
        corner_x, corner_y = x * tile, y * tile              # the top or left end of the piece
        foot_y = corner_y + 2                                # posts stand just below their edge line
        end_y = corner_y + (0 if horizontal else n * tile) + 2
        collisions = [pygame.Rect(s.edge[0] * tile, s.edge[1] * tile - 3, tile, 6) if horizontal
                      else pygame.Rect(s.edge[0] * tile - 3, s.edge[1] * tile, 6, tile) for s in group]
        if first.kind == GATE and first.built:
            opens = self._gate_opens(first.edge)
            west = opens == "west"
            if horizontal:
                shut_name = gate_picture(way, n, "closed")
                open_name = gate_picture(way, n, "open_down" if opens == "down" else "open_up")
            else:
                shut_name, open_name = gate_picture(way, n, "closed"), gate_picture(way, n, "open")
            shut = self._picture(f"{shut_name}|{west}", lambda: _mirrored(load(shut_name), west))
            opened = self._picture(f"{open_name}|{west}", lambda: _mirrored(load(open_name), west))
            if shut is None or opened is None:
                return None
            post_x, post_y = GATE_H_POST if horizontal else GATE_V_POST
            if west:
                post_x = shut.get_width() - 1 - post_x
            left, top = corner_x - post_x, foot_y - post_y
            bottom = top + shut.get_height()
            house = FarmGate(left, bottom, shut_name, 1, 1, 1, 1, tile, name=f"Farm_gate_{first.id}",
                             house_class="Gate", opens="down" if opens == "down" else "up",
                             sort_y=end_y, open_sort=foot_y)
            house.x, house.y = left, bottom
            house.closed_image, house.image, house.open_image = shut, shut, opened
            house.source_image = house._closed_source = house._open_source = None
            house._closed_cache, house._open_cache = {}, {}
            house.scaled_image_cache = house._closed_cache
            house.collision_rect = collisions[0].unionall(collisions[1:])
            house.collision_rects = list(collisions)
            house._blocking = list(collisions)
            house.set_open(any(self._gates_open.get(s.id, False) for s in group))
            return house
        # A fence (or a gate still being built, shown as its fence going up)
        file_name = fence_picture(way, n)
        piece = self._picture(file_name, lambda: load(file_name))
        if piece is None:
            return None
        post_x, post_y = FENCE_H_POST if horizontal else FENCE_V_POST
        left, top = corner_x - post_x, foot_y - post_y
        bottom = top + piece.get_height()
        house = FarmPiece(left, bottom, file_name, 1, 1, 1, 1, tile, name=f"fence_farm_{first.id}",
                          sort_y=end_y)
        house.collision_rect = collisions[0].unionall(collisions[1:])
        house.collision_rects = list(collisions)
        if not first.built:
            house.image = self._building(piece, group)
            house.source_image = None
            house.scaled_image_cache = {}
        return house

    def _barrel(self, level: int) -> pygame.Surface:
        return self._picture(f"{WATER_BARREL}_{level}", lambda: barrel_picture(self.tile, level))

    def show_barrels(self) -> None:
        """Each built water barrel's picture by how full it is, in quarters (empty shows its dark inside)."""
        for sid, house in self.houses.items():
            structure = self.farm.structure(sid)
            if structure is None or structure.kind != WATER_BARREL or not structure.built:
                continue
            level = self.farm.barrel_level(sid)
            if getattr(house, "water_level", None) == level:
                continue
            house.water_level = level
            house.image = self._barrel(level)
            house.source_image = None
            house.scaled_image_cache = {}

    def show_troughs(self) -> None:
        """Each trough's picture by what is in it, each food its own (a food without one: grain tinted)."""
        for sid, house in self.houses.items():
            if not isinstance(house, Trough):
                continue
            structure = self.farm.structure(sid)
            if structure is None or not structure.built:
                continue                     # a plan keeps its preview picture and name
            contents = self.farm.troughs.get(sid)
            if contents is None or contents.empty:
                house.show("trough_empty", False)
                house.display_name = "Empty Trough"
                continue
            level = contents.level(self.farm.config)
            if contents.kind == WATER:
                house.show(f"trough_water_{level}", True)
                house.display_name = "Water Trough"
                continue
            house.display_name = f"Trough of {contents.kind}"
            if contents.kind in GRAIN:
                house.show(f"trough_feed_{level}", True)
                continue
            name = f"trough_{contents.kind.lower()}_{level}"
            if name not in house.pictures and f"trough_feed_{level}" in house.pictures:
                grain, _ = house.pictures[f"trough_feed_{level}"]
                house.pictures[name] = (tinted_feed(grain, contents.kind), None)
            house.show(name, True)

    # -- the chickens -----------------------------------------------------------------------

    def _sync_chickens(self, now: datetime.datetime) -> None:
        farm = self.farm
        pens = farm.layout.pens()
        placed = farm.placed_birds()
        signature = (id(farm), tuple((b.id, b.tile, pens.by_tile.get(b.tile).key if pens.by_tile.get(b.tile) else None)
                                     for b in placed), self._signature)
        if signature != self._chicken_signature:
            self._chicken_signature = signature
            old = {c.bird_id: c for c in self.tmx.farm_chickens}
            chickens: List[FarmChicken] = []
            index_in_pen: Dict[Optional[Tuple[int, int]], int] = {}
            for bird in placed:
                region = pens.pen_at(bird.tile)
                key = region.key if region else None
                index = index_in_pen.get(key, 0)
                index_in_pen[key] = index + 1
                chicken = self._chicken(bird, region, index, now, old.get(bird.id))
                if chicken is not None:
                    chickens.append(chicken)
            self.tmx.farm_chickens = chickens
            return
        hour = now.replace(minute=0, second=0, microsecond=0)
        if hour != self._grown_hour:
            self._grown_hour = hour
            for chicken in self.tmx.farm_chickens:
                chicken.grow(now)

    def _chicken(self, bird: Bird, region: Optional[Region], index: int, now: datetime.datetime,
                 old: Optional[FarmChicken]) -> Optional[FarmChicken]:
        if region is None:
            return None
        xs = [t[0] for t in region.tiles]
        ys = [t[1] for t in region.tiles]
        zone = pygame.Rect(min(xs) * self.tile + 6, min(ys) * self.tile + 8,
                           (max(xs) - min(xs) + 1) * self.tile - 12, (max(ys) - min(ys) + 1) * self.tile - 12)
        coops = [s for s in self.farm.layout.in_pen(region, *COOPS)]
        coop = self._coop(coops[0]) if coops else None
        troughs = [self.houses[s.id] for s in self.farm.layout.in_pen(region, TROUGH) if s.id in self.houses]
        blockers = [self.houses[s.id].collision_rect for s in self.farm.layout.in_pen(region, WATER_BARREL, WELL)
                    if s.id in self.houses]
        blockers += [self.houses[s.id].collision_rect.inflate(KEEP_CLEAR_PX * 2, KEEP_CLEAR_PX * 2)
                     for s in coops[1:] if s.id in self.houses]
        places = self.farm.layout.coop_places(region)
        chicken = FarmChicken(zone, hen=FarmHenView(bird, self.farm), now=now,
                              rng=random.Random(f"farm-chicken/{bird.id}"), coop=coop, has_place=index < places,
                              troughs=troughs, pen_tiles=region.tiles, blockers=blockers, tile_size=self.tile,
                              puddles=self.puddles)
        if old is not None and chicken._clear(*old.feet):
            chicken.place_feet(*old.feet)
        return chicken

    def _coop(self, structure: Structure) -> Optional[Coop]:
        house = self.houses.get(structure.id)
        sprite = COOP_SPRITES.get(structure.kind)
        if house is None or sprite is None or not structure.built:
            return None
        height = house.image.get_height()

        def world(point):
            return house.x + point[0] * house.scale, house.y - height + point[1] * house.scale
        box = house.collision_rect
        capacity = self.farm.config.structure(structure.kind).capacity
        return Coop(house.name, capacity, world(sprite.ladder_foot), world(sprite.ladder_top), float(house.y),
                    (box.left - KEEP_CLEAR_PX, box.top - KEEP_CLEAR_PX, box.right + KEEP_CLEAR_PX,
                     box.bottom + KEEP_CLEAR_PX),
                    world(sprite.nest) if sprite.nest else None)

    def chicken_of(self, bird_id: int) -> Optional[FarmChicken]:
        return next((c for c in self.tmx.farm_chickens if c.bird_id == bird_id), None)
