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
from typing import Dict, List, Optional, Set, Tuple

import pygame

from ..sim.farm.birds import CHICK, OLD, ROOSTER, YOUNG, Bird
from ..sim.farm.config import COOPS, FENCE, GATE, TROUGH, WATER_BARREL, WELL
from ..sim.farm.farm import LAND, Farm
from ..sim.farm.layout import Region, Structure
from ..sim.farm.traits import describe_stat
from ..sim.farm.troughs import WATER
from .chicken_coop import KEEP_CLEAR_PX, Coop
from .chickens import ADULT_KG, CHICK_SIZE, HATCHLING_SHARE, ChickenLook, observation
from .figurines.animals.chicken import Chicken
from .gate import Gate
from .house import House
from .player_farm_pictures import (
    COOP_SPRITES, FENCE_H, FENCE_H_POST, FENCE_V, FENCE_V_POST, RAIL_SOURCE, TROUGH_EMPTY, barrel_picture,
    gate_pictures, load, tinted_feed, under_construction, vertical_piece, well_picture,
)
from .trough import Trough

#: The category the farm's income is booked under in the depot
FARM_INCOME = "Chicken Farm"
#: How a structure being built shows its progress: in so many steps
CONSTRUCTION_STEPS = 5
#: Grain foods, shown with the grain trough's own pictures
GRAIN = ("Wheat", "Flour")
#: Labels of the stats the player is shown
STAT_LABELS = {"laying": "Laying", "hardiness": "Hardiness", "longevity": "Longevity"}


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

    def observation(self, now: datetime.datetime) -> List[Tuple[str, str]]:
        """Edric's pen's lines, and what only the player's own birds show: health, how it is doing, traits."""
        bird = self.bird
        lines = observation(self, now)
        lines.append(("Health", f"{bird.health * 100:.0f} %, {bird.neglect(self.config).lower()}"))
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


class FarmChicken(Chicken):
    """A chicken of the player's farm: it keeps to its pen's tiles and out of its buildings."""

    def __init__(self, *args, pen_tiles=frozenset(), blockers=(), tile_size: int = 32, **kwargs) -> None:
        self.pen_tiles = pen_tiles
        self.blockers: List[pygame.Rect] = list(blockers)
        self._tile = tile_size
        super().__init__(*args, tile_size=tile_size, **kwargs)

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

    def __init__(self, farm: Farm, tmx_map) -> None:
        self.farm = farm
        self.tmx = tmx_map
        self.tile = tmx_map.tile_size
        self.houses: Dict[int, House] = {}
        self._signature = None
        self._chicken_signature = None
        self._gates_open: Dict[int, bool] = {}
        self._pictures: Dict[str, Optional[pygame.Surface]] = {}
        self._grown_hour: Optional[datetime.datetime] = None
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
        signature = tuple((s.id, s.built, int(s.progress(now) * CONSTRUCTION_STEPS) if not s.built else -1)
                          for s in sorted(layout.structures.values(), key=lambda s: s.id))
        if signature != self._signature:
            self._signature = signature
            self._rebuild(now)
        self.show_troughs()
        self._sync_chickens(now)

    def _rebuild(self, now: datetime.datetime) -> None:
        for sid, house in self.houses.items():
            if isinstance(house, Gate):
                self._gates_open[sid] = house.is_open
        self.tmx.houses = [h for h in self.tmx.houses if getattr(h, "farm_id", None) is None]
        self.houses = {}
        for structure in sorted(self.farm.layout.structures.values(), key=lambda s: s.id):
            house = self._make(structure, now)
            if house is None:
                continue
            house.farm_id = structure.id
            house.display_name = self.farm.config.structure(structure.kind).name + (
                "" if structure.built else " (being built)")
            self.houses[structure.id] = house
            self.tmx.houses.append(house)
        self._gates_open = {sid: v for sid, v in self._gates_open.items() if sid in self.houses}
        self._chicken_signature = None

    def _picture(self, key: str, make) -> Optional[pygame.Surface]:
        if key not in self._pictures:
            self._pictures[key] = make()
        return self._pictures[key]

    def _make(self, structure: Structure, now: datetime.datetime) -> Optional[House]:
        if structure.is_edge:
            return self._edge(structure, now)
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
            picture = self._picture(kind, lambda: barrel_picture(self.tile) if kind == WATER_BARREL
                                    else well_picture(self.tile))
            house = FarmPiece(footprint.left, footprint.bottom, "", width, height, width, height, self.tile,
                              name=name, sort_y=footprint.bottom - 2)
            house.image = picture
            house.x = footprint.centerx - picture.get_width() / 2
            collision = footprint.inflate(-6, -footprint.height // 2).move(0, footprint.height // 4)
        house.collision_rect = collision
        house.collision_rects = [collision]
        if not structure.built and house.image is not None:
            step = int(structure.progress(now) * CONSTRUCTION_STEPS) / CONSTRUCTION_STEPS
            house.image = under_construction(house.image, step)
            house.source_image = None
            house.scaled_image_cache = {}
        return house

    def _edge(self, structure: Structure, now: datetime.datetime) -> Optional[House]:
        x, y, way = structure.edge
        horizontal = way == "h"
        file_name = FENCE_H if horizontal else FENCE_V
        piece = self._picture(file_name, lambda: load(file_name) if horizontal else vertical_piece(
            load(file_name), load(RAIL_SOURCE), FENCE_V_POST[1], self.tile))
        if piece is None:
            return None
        post_x, foot_y = FENCE_H_POST if horizontal else FENCE_V_POST
        corner_x, corner_y = x * self.tile, y * self.tile          # the edge's top or left end
        left, top = corner_x - post_x, corner_y + 2 - foot_y
        sort_y = corner_y + 2 if horizontal else corner_y + self.tile
        bottom = top + piece.get_height()
        name = f"fence_farm_{structure.id}"
        if horizontal:
            collision = pygame.Rect(corner_x, corner_y - 3, self.tile, 6)
        else:
            collision = pygame.Rect(corner_x - 3, y * self.tile, 6, self.tile)
        if structure.kind == GATE and structure.built:
            house = Gate(left, bottom, file_name, 1, 1, 1, 1, self.tile, name=f"Farm_gate_{structure.id}",
                         house_class="Gate", sort_up_pixel=bottom - sort_y)
            gap = (pygame.Rect(post_x + 4, 0, self.tile - 8, piece.get_height()) if horizontal
                   else pygame.Rect(0, foot_y + 4, piece.get_width(), self.tile - 8))
            shut, opened = self._picture(f"gate_{way}", lambda: gate_pictures(piece, gap))
            house.closed_image, house.image = shut, shut
            house.open_image = opened
            house._closed_cache, house._open_cache = {}, {}
            house.scaled_image_cache = house._closed_cache
            house.collision_rect = collision
            house.collision_rects = [collision]
            house._blocking = [collision]
            house.set_open(self._gates_open.get(structure.id, False))
            return house
        house = FarmPiece(left, bottom, file_name, 1, 1, 1, 1, self.tile, name=name, sort_y=sort_y)
        house.collision_rect = collision
        house.collision_rects = [collision]
        if not structure.built and house.image is not None:
            house.image = under_construction(house.image, structure.progress(now))
            house.scaled_image_cache = {}
        return house

    def show_troughs(self) -> None:
        """Each trough's picture by what is in it, each food its own (a food without one: grain tinted)."""
        for sid, house in self.houses.items():
            if not isinstance(house, Trough):
                continue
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
                              troughs=troughs, pen_tiles=region.tiles, blockers=blockers, tile_size=self.tile)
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
