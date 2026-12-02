"""The player's chicken farm: a business actor with land, buildings, a flock, troughs, eggs and books.

``Farm`` holds everything of it and runs its rules hour by hour on the game's
clock (``update``), from wherever the game or the headless runner drives it.
What the player does (buying land, building, buying, releasing and catching
birds, filling troughs, collecting eggs, hiring a herder) are its methods, each
returning an ``Outcome`` that says why not when it cannot be done. Money and
goods go through the ``Owner`` handed in (owner.py); the farm keeps its own
books by category (``books``) beside them, and the same and more season by
season in its ledger (``ledger``, ledger.py), the food it takes and the Eggs it
hands over valued at the owner's market price (``Owner.price_of``).

Each game hour (``_hour``), in this order:

1. (nothing builds itself: a structure is planned for nothing, ``plan``, and goes
   up only while the player hammers at it, ``hammer``, which pays its coin at
   the first stroke and uses its materials, out of what the owner given holds,
   a unit at a time as the work goes on; ``build`` does both at once, for the
   headless runner and the tests);
2. every bird in a pen gets hungrier and thirstier, then eats and drinks from
   its pen's troughs (troughs.py: shared out evenly, the food's effects mixed
   in by rations), and still thirsty, from water poured out in puddles in its
   pen (``puddles``, the map's, set by the game), though that fills it only to
   ``needs.puddle_fills_to`` of its belly, so it is still thirsty, but does
   not die of it; a starving bird, the troughs leaving it nothing, picks worms
   off the pen's grass (``Ground.forage``, less the more worn, none bare) up to
   ``needs.forage_fills_to`` of its belly, those that get them by chance when
   there are too few; a bird carried in the crate gets hungrier and thirstier
   with nothing to eat or drink;
3. its neglect, health and happiness follow (birds.py, happiness.py: its mood
   glides towards what its belly, its pen's room, company and foods, a
   petting, chicks about and a night out make it), and a hen lays her share of
   the day's eggs: fertile if a grown rooster shares her pen (one serves
   ``hens_per_rooster``), lost if the pen's nest is full;
4. the rain tops up water troughs and barrels;
5. at the night hour the first birds of each pen, as many as its coops hold,
   go in, the biggest coops filling first; the rest sleep out, losing a little health (more in Winter) and
   laying less the next day;
6. at the herder's hours he does his round (herder.py);
7. at midnight the day's business: old age, spoiled eggs, hatching, hens going
   broody (taking fertile eggs under them while the pen has room), the
   herder's wage, the barrels refilled.

Every draw comes from ``_rng(tags)``, seeded by the game's seed and what is
being decided, so nothing of a generator is saved and the same game plays out
the same. Saved as one block (``to_dict``, ``from_dict``). No pygame.
"""
import datetime
import math
import random
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Protocol, Set, Tuple

from ..calendar import SEASONS, game_date
from .birds import CHICK, HEN, ROOSTER, SEXES, Bird
from .config import COOPS, EDGE_KINDS, TROUGH, WATER_BARREL, WATER_SOURCES, WELL, FarmConfig
from .eggs import Basket, Egg
from .ground import Ground
from .happiness import Happiness, PenView, happiness
from .herder import Herder, work
from .ledger import BIRDS, BIRDS_SOLD, BUILDING, EGG_SALES, LAND, WAGES, FarmLedger
from .land import Land, Plot, Tile
from .layout import Edge, Layout, Region, Structure
from .owner import Owner
from .traits import Genome, inherit, random_genome
from .troughs import WATER, TroughContents, diet_of, foods_in, share_out, units_to_fill

#: 2: the barrels' water in litres (before, in buckets of 10 litres), the player's bucket theirs, not the farm's
FARM_VERSION = 2
#: Litres to a bucket, for a farm saved before litres (version 1)
OLD_BUCKET_LITRES = 10.0
HOUR = datetime.timedelta(hours=1)
EGGS_GOOD = "Eggs"
#: The longest name the player may give a bird (rename)
BIRD_NAME_LENGTH = 20
#: How far from a tile's edges an egg lies, as a share of the tile (clear of the fences on its edges)
EGG_SPOT_MARGIN = 0.22

#: The books' categories (what the owner's ledger is told too) are the ledger's: LAND, BUILDING, BIRDS,
#: BIRDS_SOLD, WAGES, EGG_SALES (ledger.py)

STAT_KEYS = ("eggs_laid", "eggs_collected", "eggs_spoiled", "eggs_lost", "eggs_rotted", "chicks_hatched",
             "units_to_owner", "units_sold", "birds_bought", "birds_sold", "feed_units_used",
             "died_old_age", "died_neglect")


def _plots(count: int) -> str:
    return "plot" if count == 1 else f"{count} plots"


def describe_materials(materials: Dict[str, int]) -> str:
    """"3 Wood + 6 Stone": what a structure is built of, for the player."""
    return " + ".join(f"{amount} {good}" for good, amount in materials.items())


class PuddleWater(Protocol):
    """Water lying on the ground that the birds drink when their troughs have too little (the map's poured
    puddles, models/puddles.py)."""

    def litres_in(self, tiles) -> float: ...

    def drink(self, tiles, litres: float) -> float: ...


@dataclass
class Outcome:
    """What came of something the player tried."""
    ok: bool
    message: str = ""
    amount: float = 0.0    # what it came to, where that is a number (the litres of water poured or drawn)

    def __bool__(self) -> bool:
        return self.ok


@dataclass
class FarmEvent:
    at: datetime.datetime
    kind: str            # "built", "hatched", "died", "herder_left", "herder_says", "spoiled"
    message: str
    sex: str = ""        # "died": the bird's sex
    cause: str = ""      # "died": "old_age" or "neglect"
    count: int = 1       # how many of the same it stands for (``summarise_events``)


def _death_words(sex: str, cause: str, count: int) -> str:
    words = "died of old age" if cause == "old_age" else "died of neglect"
    who = "One" if count == 1 else str(count)
    return f"{who} of your {sex}s {words}."


def summarise_events(events: Iterable[FarmEvent]) -> List[FarmEvent]:
    """The events of one drain told once each: the deaths of one sex and cause as one event with their count
    ("12 of your hens died of neglect."), the same message (chicks hatched, the herder's words) only once;
    in the order each was first told."""
    out: List[FarmEvent] = []
    seen: Dict[Tuple[str, str, str], FarmEvent] = {}
    for event in events:
        key = (event.kind, event.sex, event.cause) if event.kind == "died" else (event.kind, event.message, "")
        first = seen.get(key)
        if first is None:
            first = FarmEvent(event.at, event.kind, event.message, event.sex, event.cause, event.count)
            seen[key] = first
            out.append(first)
            continue
        first.count += event.count
        if event.kind == "died":
            first.message = _death_words(event.sex, event.cause, first.count)
    return out


def _floor_hour(moment: datetime.datetime) -> datetime.datetime:
    return moment.replace(minute=0, second=0, microsecond=0)


def _season(moment: datetime.datetime) -> str:
    return SEASONS[game_date(moment).season]


class Farm:
    """The player's chicken farm."""

    def __init__(self, config: FarmConfig, seed: int, now: datetime.datetime) -> None:
        self.config = config
        self.seed = seed
        self.land = Land(config.land)
        self.layout = Layout(config, self.land)
        #: Tiles under the trunks of the trees standing on the land (``set_trees``; the map's, not saved)
        self.trees: Set[Tile] = set()
        #: Water lying in puddles on the land, the map's (models/puddles.py; not saved, None headless): anything
        #: with ``litres_in(tiles)`` and ``drink(tiles, litres) -> litres taken``
        self.puddles: Optional[PuddleWater] = None
        self.birds: Dict[int, Bird] = {}
        self.next_bird_id = 1
        self.crate: List[int] = []                     # birds the player carries, by id
        self.eggs: List[Egg] = []
        self.basket = Basket()                         # loose eggs in the player's hands
        self.herder_basket = Basket()                  # loose eggs the herder gathered, to sell by the dozen
        self.troughs: Dict[int, TroughContents] = {}   # by the trough's structure id
        self.barrels: Dict[int, float] = {}            # litres in each water barrel
        self.feed_bin: Dict[str, int] = {}
        self.herder: Optional[Herder] = None
        self.ground = Ground(config.ground)            # how worn each tile's grass is (ground.py)
        self.for_sale = 0                              # units of Eggs the herder takes to market
        self.clock = _floor_hour(now)
        self.rain = 0.0
        self.events: List[FarmEvent] = []
        self.stats: Dict[str, int] = {key: 0 for key in STAT_KEYS}
        self.books: Dict[str, float] = {}
        #: The same and more, season by season (ledger.py): what tells the player whether the farm pays
        self.ledger = FarmLedger()

    # -- randomness, books and events ------------------------------------------------

    def _rng(self, *tags: Any) -> random.Random:
        return random.Random("farm/" + "/".join(str(t) for t in (self.seed, *tags)))

    def _pay(self, owner: Owner, amount: float, what: str) -> bool:
        if amount <= 0:
            return True
        if not owner.pay(amount, what):
            return False
        self.books[what] = self.books.get(what, 0.0) - amount
        self.ledger.book_money(self.clock, what, -amount)
        return True

    def _earn(self, owner: Owner, amount: float, what: str) -> None:
        if amount > 0:
            owner.earn(amount, what)
            self.books[what] = self.books.get(what, 0.0) + amount
            self.ledger.book_money(self.clock, what, amount)

    def book_sale(self, amount: float) -> None:
        """The herder's eggs sold at market for `amount` (the game or the runner sells them)."""
        if amount > 0:
            self.books[EGG_SALES] = self.books.get(EGG_SALES, 0.0) + amount
            self.ledger.book_money(self.clock, EGG_SALES, amount)

    def _count(self, key: str, n: int = 1) -> None:
        """Count something in the farm's whole life (``stats``) and in its season's book."""
        self.stats[key] += n
        self.ledger.book_count(self.clock, key, n)

    @staticmethod
    def _price(owner: Owner, good: str) -> float:
        """What a unit of `good` fetches at the market now, if the owner can tell (0 if not)."""
        price_of = getattr(owner, "price_of", None)
        return float(price_of(good)) if price_of is not None else 0.0

    def _event(self, at: datetime.datetime, kind: str, message: str) -> None:
        self.events.append(FarmEvent(at, kind, message))

    def drain_events(self) -> List[FarmEvent]:
        events, self.events = self.events, []
        return events

    def take_for_sale(self) -> int:
        """The units of Eggs the herder brought to market since last asked (the caller sells them)."""
        units, self.for_sale = self.for_sale, 0
        self._count("units_sold", units)
        return units

    # -- looking up --------------------------------------------------------------------

    def placed_birds(self) -> List[Bird]:
        return [b for b in sorted(self.birds.values(), key=lambda b: b.id) if b.tile is not None]

    def carried(self) -> List[Bird]:
        return [self.birds[i] for i in self.crate if i in self.birds]

    def birds_in(self, region: Region) -> List[Bird]:
        pens = self.layout.pens()
        return [b for b in self.placed_birds() if pens.by_tile.get(b.tile) is region]

    def trough_contents_in(self, region: Region) -> List[TroughContents]:
        return [self.troughs.setdefault(s.id, TroughContents())
                for s in sorted(self.layout.in_pen(region, TROUGH), key=lambda s: s.id)]

    def eggs_in(self, region: Region) -> List[Egg]:
        pens = self.layout.pens()
        return [e for e in self.eggs if pens.by_tile.get(e.tile) is region]

    def lying_eggs(self) -> List[Egg]:
        """The eggs lying on the ground of the pens to be picked up (none a hen sits on), each with its spot."""
        lying = [e for e in self.eggs if not e.brooded]
        for egg in lying:
            if egg.spot is None:
                self.place_egg(egg)
        return lying

    def place_egg(self, egg: Egg) -> None:
        """Give an egg its spot on the ground of its pen: a tile of the pen nothing is built on (its mother's
        tile failing that), somewhere in its middle, drawn from the egg itself so it is the same every time."""
        rng = self._rng("egg_spot", egg.mother, egg.laid.isoformat())
        region = self.layout.pens().by_tile.get(egg.tile)
        occupied = self.layout.occupied()
        tiles = sorted(t for t in region.tiles if t not in occupied) if region is not None else []
        tile = rng.choice(tiles) if tiles else egg.tile
        low, high = EGG_SPOT_MARGIN, 1.0 - EGG_SPOT_MARGIN
        egg.spot = (tile[0] + rng.uniform(low, high), tile[1] + rng.uniform(low, high))

    def pen_at(self, tile: Tile) -> Optional[Region]:
        return self.layout.pens().pen_at(tile)

    def pen_summary(self, region: Region, now: datetime.datetime) -> Dict[str, Any]:
        """What the farm's window shows of a pen."""
        birds = self.birds_in(region)
        hens = [b for b in birds if b.is_hen]
        season = _season(now)
        return {
            "birds": len(birds), "hens": len(hens), "roosters": len(birds) - len(hens),
            "places": self.layout.coop_places(region),
            "eggs": sum(1 for e in self.eggs_in(region) if not e.brooded),
            "brooded": sum(1 for e in self.eggs_in(region) if e.brooded),
            "laying_per_day": sum(b.laying_rate(now, season, self.config) for b in hens),
            "water_days": self._days_left(region, water=True),
            "food_days": self._days_left(region, water=False),
        }

    def _days_left(self, region: Region, water: bool) -> Optional[float]:
        birds = len(self.birds_in(region))
        if not birds:
            return None
        held = sum(c.rations for c in self.trough_contents_in(region) if not c.empty and (c.kind == WATER) == water)
        return held / (birds * self.config.needs.per_day)

    # -- happiness -----------------------------------------------------------------------

    def _pen_view(self, region: Optional[Region], birds: List[Bird], now: datetime.datetime,
                  troughs: Optional[List[TroughContents]] = None) -> PenView:
        """What `birds`' happiness takes from their pen (`region`), or from the crate while region is None."""
        chicks = sum(1 for b in birds if b.stage(now, self.config) == CHICK)
        if region is None:
            return PenView(len(birds), 0, (), chicks, carried=True)
        occupied = self.layout.occupied()
        free = sum(1 for tile in region.tiles if tile not in occupied)
        if troughs is None:
            troughs = self.trough_contents_in(region)
        trees = sum(1 for tile in region.tiles if tile in self.trees)
        return PenView(len(birds), free, foods_in(troughs), chicks, trees=trees)

    def _happiness(self, bird: Bird, pen: PenView, now: datetime.datetime) -> Happiness:
        return happiness(bird, pen, now, self.config.needs, self.config.happiness,
                         is_chick=bird.stage(now, self.config) == CHICK)

    def happiness_of(self, bird_id: int, now: datetime.datetime) -> Optional[Happiness]:
        """What a bird's happiness is heading for now and why (its mood is where it has got to), or None
        for no such bird. A bird on a tile no pen holds any more counts as carried."""
        bird = self.birds.get(bird_id)
        if bird is None:
            return None
        if bird.tile is None:
            return self._happiness(bird, self._pen_view(None, self.carried(), now), now)
        region = self.layout.pens().by_tile.get(bird.tile)
        if region is None or not region.is_pen:
            return self._happiness(bird, self._pen_view(None, [bird], now), now)
        return self._happiness(bird, self._pen_view(region, self.birds_in(region), now), now)

    def pet(self, bird_id: int, now: datetime.datetime) -> Outcome:
        """The player pets a bird: it is happier for a while (happiness.py, pet_bonus)."""
        bird = self.birds.get(bird_id)
        if bird is None:
            return Outcome(False, "There is no such chicken.")
        bird.petted = now
        return Outcome(True, "")

    def rename(self, bird_id: int, name: str) -> Outcome:
        """The player names one of their birds: spaces trimmed and run together, at most
        BIRD_NAME_LENGTH long; an empty name takes the name away."""
        bird = self.birds.get(bird_id)
        if bird is None:
            return Outcome(False, "There is no such chicken.")
        bird.name = " ".join(str(name).split())[:BIRD_NAME_LENGTH].strip()
        return Outcome(True, "")

    # -- land ----------------------------------------------------------------------------

    def buy_plot(self, plot: Plot, owner: Owner) -> Outcome:
        why = self.land.why_not_buy(plot)
        if why:
            return Outcome(False, why)
        price = self.land.price()
        if not self._pay(owner, price, LAND):
            return Outcome(False, f"The plot costs {price:.0f} coins; you have {owner.money:.0f}.")
        self.land.add(plot)
        self.layout.changed()
        owner.land_bought(plot, price)
        return Outcome(True, f"You bought the plot for {price:.0f} coins.")

    def buy_plots(self, plots: Iterable[Plot], owner: Owner) -> Outcome:
        """Buy several chosen plots at once (``Land.buying_order``), all or none."""
        order = self.land.buying_order(plots)
        if not order:
            return Outcome(False, "Choose a plot to buy first.")
        total = self.land.price_of(len(order))
        if owner.money < total:
            what = "The plot costs" if len(order) == 1 else f"The {len(order)} plots cost"
            return Outcome(False, f"{what} {total:.0f} coins; you have {owner.money:.0f}.")
        for plot in order:
            outcome = self.buy_plot(plot, owner)
            if not outcome:
                return outcome
        return Outcome(True, f"You bought {'a plot' if len(order) == 1 else _plots(len(order))} for {total:.0f} coins.")

    # -- building ----------------------------------------------------------------------

    def cost(self, kind: str) -> Tuple[float, Dict[str, int]]:
        """What a structure costs: coin, and the goods it is built of (Wood, and Stone for masonry)."""
        definition = self.config.structure(kind)
        return definition.coin, definition.materials()

    def set_trees(self, tiles: Iterable[Tile]) -> None:
        """The tiles trees' trunks stand on, which nothing may be built on or fenced along (the game reads
        them off its map on making or loading the farm; a headless farm has none)."""
        self.trees = set(tiles)
        self.layout.trees = self.trees

    def why_not_build(self, kind: str, tile: Tile, way: str = "") -> Optional[str]:
        if kind not in self.config.structures:
            return "Nothing of that kind can be built."
        if kind in EDGE_KINDS:
            if way not in ("h", "v"):
                return "A fence runs along a side of a tile."
            return self.layout.why_not_edge((tile[0], tile[1], way))
        return self.layout.why_not_building(kind, tile)

    def plan(self, kind: str, tile: Tile, way: str = "") -> Outcome:
        """Lay something out as a plan, for nothing: it goes up as it is hammered (``hammer``)."""
        why = self.why_not_build(kind, tile, way)
        if why:
            return Outcome(False, why)
        self.layout.add(kind, tile, way if kind in EDGE_KINDS else "")
        definition = self.config.structure(kind)
        materials = definition.materials()
        carry = "Carry its " + " and ".join(materials) + " to it in your hands and take" if materials else "Take"
        return Outcome(True, f"{definition.name} planned: {self.describe_cost(kind)}, "
                             f"{_describe_hours(definition.build_hours)} of work. {carry} your building hammer to it.")

    def describe_cost(self, kind: str) -> str:
        """"9 coin + 12 Wood + 6 Stone"."""
        coin, materials = self.cost(kind)
        return " + ".join([f"{coin:g} coin"] + ([describe_materials(materials)] if materials else []))

    def still_needed(self, structure_id: int) -> Dict[str, int]:
        """The materials a structure still takes before it stands."""
        structure = self.layout.structures.get(structure_id)
        if structure is None or structure.built:
            return {}
        materials = self.config.structure(structure.kind).materials()
        return {good: n - structure.used.get(good, 0) for good, n in materials.items()
                if n - structure.used.get(good, 0) > 0}

    def why_not_hammer(self, structure_id: int, owner: Owner) -> Optional[str]:
        """Why no work can be done on a structure now (nothing to build, no coin, no material at hand)."""
        structure = self.layout.structures.get(structure_id)
        if structure is None:
            return "There is nothing there to build."
        if structure.teardown:
            return self.why_not_demolish(structure_id)
        if structure.built:
            return "That is built already."
        definition = self.config.structure(structure.kind)
        if not structure.paid and owner.money + 1e-9 < definition.coin:
            return (f"Building the {definition.name} costs {definition.coin:g} coin in cash; "
                    f"you have {owner.money:.0f}.")
        if self._work_allowed(structure, owner) <= structure.worked + 1e-9:
            good, left = next(iter(self._short_of(structure, owner).items()))
            return (f"You need {good} in your hands to go on: the {definition.name} takes "
                    f"{left} more. Carry it from your storage.")
        return None

    def _work_allowed(self, structure: Structure, owner: Owner) -> float:
        """How far, in hours of work, the materials used and those the owner holds let the work go: each
        unit of a material is used as the work reaches its share (the first at the first stroke)."""
        definition = self.config.structure(structure.kind)
        total = definition.build_hours
        allowed = total
        for good, n in definition.materials().items():
            have = structure.used.get(good, 0) + max(0, owner.holds(good))
            if have < n:
                allowed = min(allowed, total * have / n)
        return allowed

    def _short_of(self, structure: Structure, owner: Owner) -> Dict[str, int]:
        """The materials the work waits for (none held and the next unit due): how many more it takes."""
        definition = self.config.structure(structure.kind)
        total = definition.build_hours
        short = {}
        for good, n in definition.materials().items():
            used = structure.used.get(good, 0)
            if used < n and owner.holds(good) <= 0 and total * used / n <= structure.worked + 1e-9:
                short[good] = n - used
        return short

    def hammer(self, structure_id: int, owner: Owner, hours: float, now: datetime.datetime) -> Outcome:
        """Work `hours` on a planned structure with the hammer, as far as the coin and materials allow: its coin
        is paid at the first stroke, its materials used a unit at a time as the work reaches each one's
        share. Built once its build hours are worked; an outcome with no words while it is only going on."""
        why = self.why_not_hammer(structure_id, owner)
        if why:
            return Outcome(False, why)
        structure = self.layout.structures[structure_id]
        definition = self.config.structure(structure.kind)
        if structure.teardown:
            return self._tear(structure, owner, hours)
        total = definition.build_hours
        target = min(total, structure.worked + max(0.0, hours), self._work_allowed(structure, owner))
        if not structure.paid:
            if not self._pay(owner, definition.coin, BUILDING):
                return Outcome(False, f"Building the {definition.name} costs {definition.coin:g} coin.")
            structure.paid = True
        take = {}
        for good, n in definition.materials().items():
            due = min(n, math.ceil(target / total * n - 1e-9)) if total > 0 else n
            if due > structure.used.get(good, 0):
                take[good] = due - structure.used.get(good, 0)
        if take and not owner.take_goods(take):
            return Outcome(False, f"The {definition.name} takes {describe_materials(take)} now.")
        for good, units in take.items():
            structure.used[good] = structure.used.get(good, 0) + units
        structure.worked = target
        if structure.worked >= total - 1e-9:
            structure.worked = total
            structure.built = True
            self.layout.changed()
            self._finished(structure, now)
            return Outcome(True, f"The {definition.name} is built.")
        short = self._short_of(structure, owner)
        if short:
            good, left = next(iter(short.items()))
            return Outcome(True, f"You have no more {good} in your hands: the {definition.name} "
                                 f"takes {left} more.")
        return Outcome(True)

    def build(self, kind: str, tile: Tile, owner: Owner, now: datetime.datetime, way: str = "") -> Outcome:
        """Plan something and hammer it up at once, as a crew would (the headless runner and the tests):
        nothing is planned or taken unless the coin and every material are there."""
        why = self.why_not_build(kind, tile, way)
        if why:
            return Outcome(False, why)
        coin, materials = self.cost(kind)
        name = self.config.structure(kind).name
        if owner.money + 1e-9 < coin:
            return Outcome(False, f"A {name} costs {coin:.0f} coins; you have {owner.money:.0f}.")
        for good, amount in materials.items():
            if owner.holds(good) < amount:
                return Outcome(False, f"A {name} takes {amount} {good}; you hold {owner.holds(good)}. "
                                      "Buy some at the market.")
        structure = self.layout.add(kind, tile, way if kind in EDGE_KINDS else "")
        outcome = self.hammer(structure.id, owner, self.config.structure(kind).build_hours, now)
        if not structure.built:
            self.layout.remove(structure.id)
            return Outcome(False, outcome.message or f"The {name} could not be built.")
        return Outcome(True, f"{name} built.")

    def _finished(self, structure: Structure, t: datetime.datetime) -> None:
        """A structure has just been built: a barrel starts full, a trough empty, and the news is told."""
        name = self.config.structure(structure.kind).name
        if structure.kind == WATER_BARREL:
            self.barrels[structure.id] = self.barrel_capacity()
        if structure.kind == TROUGH:
            self.troughs.setdefault(structure.id, TroughContents())
        if not structure.is_edge:
            self._event(t, "built", f"Your {name} is built.")

    def teardown_progress(self, structure: Structure) -> float:
        """How far a structure marked to come down is taken down, 0 to 1."""
        hours = self.config.structure(structure.kind).teardown_hours
        return 1.0 if hours <= 0 else min(1.0, max(0.0, structure.torn / hours))

    def _tear(self, structure: Structure, owner: Owner, hours: float) -> Outcome:
        """Hammer `hours` at taking a marked structure down: it comes down once its teardown hours are done."""
        structure.torn += max(0.0, hours)
        if self.teardown_progress(structure) >= 1.0 - 1e-9:
            return self.demolish(structure.id, owner)
        return Outcome(True)

    def mark_teardown(self, structure_id: int, owner: Owner) -> Outcome:
        """Mark something to be taken down with the hammer (it stands until then), or, marked already, keep it
        after all. A plan nothing was done on yet is only dropped, at once."""
        structure = self.layout.structures.get(structure_id)
        if structure is None:
            return Outcome(False, "There is nothing there.")
        name = self.config.structure(structure.kind).name
        if structure.teardown:
            structure.teardown, structure.torn = False, 0.0
            return Outcome(True, f"The {name} stays.")
        if not structure.started:
            return self.demolish(structure_id, owner)
        why = self.why_not_demolish(structure_id)
        if why:
            return Outcome(False, why)
        structure.teardown, structure.torn = True, 0.0
        return Outcome(True, f"The {name} is marked to come down: take it down with the building hammer.")

    def why_not_demolish(self, structure_id: int) -> Optional[str]:
        structure = self.layout.structures.get(structure_id)
        if structure is None:
            return "There is nothing there."
        if structure.is_edge and structure.built:
            after = self.layout.pens_without(structure_id)
            if any(after.pen_at(b.tile) is None for b in self.placed_birds()):
                return "The chickens would get out: take them out of the pen first."
        return None

    def demolish(self, structure_id: int, owner: Owner) -> Outcome:
        """Take something down: one still being built is called off and paid back, a built one is gone."""
        why = self.why_not_demolish(structure_id)
        if why:
            return Outcome(False, why)
        structure = self.layout.remove(structure_id)
        name = self.config.structure(structure.kind).name
        self.troughs.pop(structure_id, None)
        self.barrels.pop(structure_id, None)
        if not structure.built:
            for good, amount in structure.used.items():
                if amount:
                    owner.receive_goods(good, amount)
            coin = self.config.structure(structure.kind).coin if structure.paid else 0
            if coin:
                self._earn(owner, coin, BUILDING)
            back = (["its coin"] if coin else []) + [good.lower() for good, n in structure.used.items() if n]
            if not back:
                return Outcome(True, f"The plan for the {name} was dropped.")
            return Outcome(True, f"The {name} was called off; {' and '.join(back)} "
                                 f"{'is' if len(back) == 1 else 'are'} back.")
        return Outcome(True, f"The {name} was taken down.")

    def structure(self, structure_id: int) -> Optional[Structure]:
        return self.layout.structures.get(structure_id)

    # -- birds -----------------------------------------------------------------------------

    def bird_price(self, sex: str) -> float:
        return self.config.birds.rooster_price if sex == ROOSTER else self.config.birds.hen_price

    def sell_price(self, bird: Bird, now: datetime.datetime) -> float:
        """What the farmer gives for a bird: a share of its price, a chick's by how grown it is."""
        grown = bird.growth(now, self.config)
        return round(self.bird_price(bird.sex) * self.config.birds.sell_back_share * (0.25 + 0.75 * grown), 2)

    def _new_bird(self, sex: str, genome: Genome, hatched: datetime.datetime, tile: Optional[Tile],
                  generation: int = 0, mother: Optional[int] = None, father: Optional[int] = None) -> Bird:
        needs = self.config.needs
        bird = Bird(self.next_bird_id, sex, genome, hatched, tile, food=needs.food_belly, water=needs.water_belly,
                    mood=self.config.happiness.start, mother=mother, father=father,
                    generation=generation)
        bird.egg_progress = self._rng("phase", bird.id).random()
        self.birds[bird.id] = bird
        self.next_bird_id += 1
        return bird

    def buy_bird(self, sex: str, owner: Owner, now: datetime.datetime, limit_crate: bool = True) -> Outcome:
        """Buy a hen or a rooster from the farmer into the crate the player carries.

        The crate holds ``crate_size`` birds; the game, which keeps each bird in a slot of the
        player's hands or a storage (``Depot.carry_bird``), sees to the room itself (``limit_crate``
        False). The new bird's id is the outcome's ``amount``."""
        if sex not in SEXES:
            return Outcome(False, "The farmer sells hens and roosters.")
        if limit_crate and len(self.crate) >= self.config.birds.crate_size:
            return Outcome(False, f"Your crate holds {self.config.birds.crate_size} birds: let some out first.")
        price = self.bird_price(sex)
        if not self._pay(owner, price, BIRDS):
            return Outcome(False, f"A {sex} costs {price:.0f} coins; you have {owner.money:.0f}.")
        rng = self._rng("bought", self.next_bird_id)
        low, high = self.config.birds.bought_age_days
        age = rng.uniform(low, high)
        bird = self._new_bird(sex, random_genome(self.config, rng), now - datetime.timedelta(days=age), None)
        self.crate.append(bird.id)
        self._count("birds_bought")
        return Outcome(True, f"A {sex} is in your crate. Let it out in one of your pens before it goes thirsty.",
                       bird.id)

    def why_not_release(self, tile: Tile) -> Optional[str]:
        if not self.crate:
            return "You carry no chickens."
        region = self.layout.pens().by_tile.get(tile)
        if region is None:
            return "Chickens can only be let out in one of your own pens."
        if not region.is_pen:
            return region.problem() or "That is no pen."
        return None

    def release(self, tile: Tile, now: datetime.datetime, bird_ids: Optional[Iterable[int]] = None) -> Outcome:
        """Let the carried birds (or these of them) out in the pen at `tile`."""
        why = self.why_not_release(tile)
        if why:
            return Outcome(False, why)
        chosen = list(bird_ids) if bird_ids is not None else list(self.crate)
        for bird_id in chosen:
            if bird_id in self.crate:
                self.crate.remove(bird_id)
                self.birds[bird_id].tile = tile
        return Outcome(True, f"{len(chosen)} chicken{'s' if len(chosen) != 1 else ''} let out into the pen.")

    def catch(self, bird_id: int, limit_crate: bool = True) -> Outcome:
        """Pick a bird up out of its pen into the crate (``limit_crate`` as in ``buy_bird``)."""
        bird = self.birds.get(bird_id)
        if bird is None or bird.tile is None:
            return Outcome(False, "There is no such chicken in your pens.")
        if limit_crate and len(self.crate) >= self.config.birds.crate_size:
            return Outcome(False, "Your crate is full.")
        if bird.is_brooding(self.clock):
            return Outcome(False, "She is sitting on her eggs and will not be moved.")
        bird.tile = None
        bird.outside = False
        self.crate.append(bird_id)
        return Outcome(True, f"You caught the {bird.sex}.")

    def sell_bird(self, bird_id: int, owner: Owner, now: datetime.datetime) -> Outcome:
        """Sell a carried bird back to the farmer."""
        if bird_id not in self.crate or bird_id not in self.birds:
            return Outcome(False, "Carry the chicken to the farmer first.")
        bird = self.birds.pop(bird_id)
        self.crate.remove(bird_id)
        price = self.sell_price(bird, now)
        self._earn(owner, price, BIRDS_SOLD)
        self._count("birds_sold")
        return Outcome(True, f"The farmer gave you {price:.1f} coins for the {bird.sex}.")

    # -- water and feed ------------------------------------------------------------------

    def water_source(self, source_id: int) -> Optional[Structure]:
        """The built well or barrel of that id, or None."""
        source = self.layout.structures.get(source_id)
        if source is None or source.kind not in WATER_SOURCES or not source.built:
            return None
        return source

    def barrel_capacity(self) -> float:
        return float(self.config.structure(WATER_BARREL).litres)

    def draw_water(self, source_id: int, litres: float) -> Outcome:
        """Draw up to `litres` of water out of a well (endless) or a barrel, into the player's bucket.

        Returns:
            Its ``amount``, the litres drawn.
        """
        source = self.water_source(source_id)
        if source is None:
            return Outcome(False, "There is no water to be had here yet.")
        if litres <= 0:
            return Outcome(False, "Your bucket is full.")
        if source.kind == WATER_BARREL:
            held = self.barrels.get(source_id, 0.0)
            litres = min(litres, held)
            if litres <= 1e-6:
                return Outcome(False, "The barrel is empty; it fills again with the rain and the water cart.")
            self.barrels[source_id] = max(0.0, held - litres)
        return Outcome(True, "You fill your bucket with water.", litres)

    def barrel_room(self, barrel_id: int) -> float:
        """The litres a barrel can still take (0 if it is no built barrel)."""
        source = self.water_source(barrel_id)
        if source is None or source.kind != WATER_BARREL:
            return 0.0
        return max(0.0, self.barrel_capacity() - self.barrels.get(barrel_id, 0.0))

    def barrel_level(self, barrel_id: int) -> int:
        """How full a barrel looks, in quarters: 0 empty, 4 full, any drop showing as a quarter."""
        held = self.barrels.get(barrel_id, 0.0)
        if held <= 1e-6:
            return 0
        return max(1, min(4, math.ceil(held / max(1e-9, self.barrel_capacity()) * 4 - 1e-9)))

    def fill_barrel(self, barrel_id: int, litres: float) -> Outcome:
        """Pour up to `litres` of water into a barrel; its ``amount`` is the litres it took."""
        room = self.barrel_room(barrel_id)
        if self.water_source(barrel_id) is None:
            return Outcome(False, "That barrel is not built yet.")
        if room <= 1e-6:
            return Outcome(False, "The barrel is full to the brim.")
        taken = min(room, max(0.0, litres))
        self.barrels[barrel_id] = self.barrels.get(barrel_id, 0.0) + taken
        return Outcome(True, "You pour the water into the barrel.", taken)

    def _trough(self, trough_id: int) -> Optional[TroughContents]:
        structure = self.layout.structures.get(trough_id)
        if structure is None or structure.kind != TROUGH or not structure.built:
            return None
        return self.troughs.setdefault(trough_id, TroughContents())

    def trough_water_room(self, trough_id: int) -> float:
        """The litres of water a trough can still take (0 if it holds food, is full or is no trough)."""
        contents = self._trough(trough_id)
        if contents is None or not contents.takes(WATER, self.config):
            return 0.0
        troughs = self.config.troughs
        held = 0.0 if contents.empty else contents.rations
        return max(0.0, (troughs.water_rations - held) / troughs.water_rations * troughs.water_litres)

    def pour_water(self, trough_id: int, litres: float) -> Outcome:
        """Pour up to `litres` of water into a trough (``water_litres`` fill it); its ``amount`` is the litres
        it took."""
        contents = self._trough(trough_id)
        if contents is None:
            return Outcome(False, "That trough is not built yet.")
        if litres <= 0:
            return Outcome(False, "Fill your bucket at your well or barrel first.")
        if not contents.takes(WATER, self.config):
            return Outcome(False, "It holds food: tip it out first." if not contents.empty and contents.kind != WATER
                           else "It is full.")
        troughs = self.config.troughs
        taken = min(litres, self.trough_water_room(trough_id))
        start = 0.0 if contents.empty else contents.rations
        contents.kind = WATER
        contents.rations = min(troughs.water_rations, start + taken / troughs.water_litres * troughs.water_rations)
        return Outcome(True, "You pour the water into the trough.", taken)

    def fill_food(self, trough_id: int, good: str, owner: Owner) -> Outcome:
        contents = self._trough(trough_id)
        if contents is None:
            return Outcome(False, "That trough is not built yet.")
        if good not in self.config.foods:
            return Outcome(False, f"Chickens do not eat {good}.")
        if not contents.takes(good, self.config):
            if not contents.empty and contents.kind != good:
                return Outcome(False, "It holds something else: tip it out first.")
            return Outcome(False, "It is full.")
        units = units_to_fill(contents, good, self.config)
        units = min(units, owner.holds(good))
        if units <= 0 or not owner.take_goods({good: units}):
            return Outcome(False, f"You have no {good} in your stores.")
        start = 0.0 if contents.empty else contents.rations
        contents.kind = good
        contents.rations = min(self.config.troughs.food_rations, start + units * self.config.foods[good].rations)
        self._count("feed_units_used", units)
        self.ledger.book_feed(self.clock, good, units, units * self._price(owner, good))
        return Outcome(True, f"You put {units} {good} from your stores in the trough.")

    def tip_out(self, trough_id: int) -> Outcome:
        contents = self._trough(trough_id)
        if contents is None or contents.empty:
            return Outcome(False, "It is empty.")
        contents.kind, contents.rations = None, 0.0
        return Outcome(True, "You tipped the trough out.")

    def deposit_feed(self, good: str, units: int, owner: Owner) -> Outcome:
        """Put feed in the bin for the herder."""
        if good not in self.config.foods:
            return Outcome(False, f"Chickens do not eat {good}.")
        room = self.config.herder.feed_bin_units - sum(self.feed_bin.values())
        units = min(units, room, owner.holds(good))
        if units <= 0:
            return Outcome(False, "The bin is full." if room <= 0 else f"You have no {good} in your stores.")
        if not owner.take_goods({good: units}):
            return Outcome(False, f"You have no {good} in your stores.")
        self.feed_bin[good] = self.feed_bin.get(good, 0) + units
        self.ledger.book_feed(self.clock, good, units, units * self._price(owner, good))
        return Outcome(True, f"You put {units} {good} from your stores in the feed bin.")

    # -- eggs ----------------------------------------------------------------------------

    def take_eggs(self, region: Region) -> List[Egg]:
        """Take every egg nobody sits on out of a pen."""
        taken = [e for e in self.eggs_in(region) if not e.brooded]
        if taken:
            ids = {id(e) for e in taken}
            self.eggs = [e for e in self.eggs if id(e) not in ids]
        return taken

    def collect_eggs(self, region: Region, owner: Owner) -> Outcome:
        """Gather a pen's eggs into the basket and pack its whole dozens into the owner's stock."""
        eggs = self.take_eggs(region)
        self.basket.add(eggs)
        self._count("eggs_collected", len(eggs))
        units = self.pack_basket(owner)
        left = len(self.basket)
        if not eggs and not units:
            return Outcome(False, "There are no eggs to collect." if not left else
                           f"No new eggs; {left} loose in your basket.")
        words = f"You gathered {len(eggs)} egg{'s' if len(eggs) != 1 else ''}"
        if units:
            words += f" and packed {units} {EGGS_GOOD}"
        return Outcome(True, words + (f"; {left} loose in your basket." if left else "."))

    def pick_up_eggs(self, eggs: Iterable[Egg], owner: Owner) -> Tuple[int, int]:
        """Pick eggs up off a pen's ground into the basket (the player's hands) and pack its whole dozens
        into the owner's stock; (eggs picked up, units of Eggs packed). An egg no longer lying is skipped."""
        lying = {id(e) for e in self.eggs if not e.brooded}
        taken = [e for e in eggs if id(e) in lying]
        if taken:
            ids = {id(e) for e in taken}
            self.eggs = [e for e in self.eggs if id(e) not in ids]
            self.basket.add(taken)
            self._count("eggs_collected", len(taken))
        return len(taken), self.pack_basket(owner)

    def pack_basket(self, owner: Owner) -> int:
        """Whole dozens out of the basket into the owner's stock, as many as there is room for.

        An owner that keeps the loose eggs somewhere (the game's hands, ``set_loose_eggs``) is told how many
        are left loose before the units are handed over, so the room they took is free for them."""
        per_unit = self.config.laying.eggs_per_unit
        units = len(self.basket) // per_unit
        set_loose = getattr(owner, "set_loose_eggs", None)
        while units > 0:
            if set_loose is not None:
                set_loose(len(self.basket) - units * per_unit)
            if owner.receive_goods(EGGS_GOOD, units):
                break
            units -= 1
        if units > 0:
            self.basket.take_dozens(per_unit, units)
            self._count("units_to_owner", units)
            self.ledger.book_eggs(self.clock, units * self._price(owner, EGGS_GOOD))
        if set_loose is not None:
            set_loose(len(self.basket))
        return units

    # -- the herder -----------------------------------------------------------------------

    def hire_herder(self, owner: Owner, now: datetime.datetime) -> Outcome:
        if self.herder is not None:
            return Outcome(False, "You have a herder already.")
        wage = self.config.herder.wage_per_day
        if owner.money < wage:
            return Outcome(False, f"A herder wants {wage:.0f} coin a day; you cannot pay him.")
        self.herder = Herder(now)
        return Outcome(True, f"A herder will see to your farm for {wage:.1f} coin a day.")

    def dismiss_herder(self) -> Outcome:
        if self.herder is None:
            return Outcome(False, "You have no herder.")
        self.herder = None
        return Outcome(True, "You let the herder go.")

    # -- time ----------------------------------------------------------------------------

    def update(self, now: datetime.datetime, owner: Owner, rain: float = 0.0) -> None:
        """Run the farm's hours up to `now` (each whole hour once)."""
        self.rain = max(0.0, rain)
        while self.clock + HOUR <= now:
            self.clock += HOUR
            self._hour(self.clock, owner)

    def restart(self, now: datetime.datetime) -> None:
        """Count from `now` on, without running the time between (a fresh farm put on a running clock)."""
        self.clock = _floor_hour(now)

    def _hour(self, t: datetime.datetime, owner: Owner) -> None:
        season = _season(t)
        pens = self.layout.pens()
        by_pen: Dict[Optional[Tile], List[Bird]] = {}
        regions: Dict[Optional[Tile], Optional[Region]] = {}
        for bird in self.placed_birds():
            region = pens.by_tile.get(bird.tile)
            region = region if region is not None and region.is_pen else None
            key = region.key if region else None
            by_pen.setdefault(key, []).append(bird)
            regions[key] = region
        for key, birds in by_pen.items():
            self._feed_pen(regions[key], birds, t)
            self._lay(regions[key], birds, t, season)
        # Birds carried in the crate get hungry and thirsty too, with nothing to eat or drink: let out
        # late, they weaken, and left long enough they die (they do not lay while carried)
        carried = self.carried()
        if carried:
            self._feed_pen(None, carried, t)
        self._rain_hour()
        self.ground.hour([(region.tiles, len(by_pen.get(region.key, ()))) for region in pens.pens()])
        if t.hour == self.config.needs.night_hour:
            self._night(by_pen, regions, season)
        if self.herder is not None and t.hour in self.config.herder.work_hours:
            for message in work(self, t):
                self._event(t, "herder_says", message)
        if t.hour == 0:
            self._day(t, owner)
        for bird in self.placed_birds() + self.carried():
            if bird.health <= 0:
                self._bury(bird, t, "neglect")

    def _feed_pen(self, region: Optional[Region], birds: List[Bird], t: datetime.datetime) -> None:
        needs = self.config.needs
        drain = needs.per_day / 24.0
        for bird in birds:
            bird.food = max(0.0, bird.food - drain)
            bird.water = max(0.0, bird.water - drain)
        troughs = self.trough_contents_in(region) if region is not None else []
        pen = self._pen_view(region, birds, t, troughs)      # the foods to choose from before this hour's meal
        foods = [c for c in troughs if not c.empty and c.kind != WATER]
        waters = [c for c in troughs if not c.empty and c.kind == WATER]
        eaten, taken = share_out(foods, [needs.food_belly - b.food for b in birds])
        drunk, _ = share_out(waters, [needs.water_belly - b.water for b in birds])
        if region is not None and self.puddles is not None:
            drunk = self._drink_puddles(region, birds, drunk)
        if region is not None:
            eaten = self._forage(region, birds, eaten, t)
        diet = diet_of(taken, self.config)
        glide = self.config.happiness.glide_per_day / 24.0
        for bird, food, water in zip(birds, eaten, drunk):
            bird.food = min(needs.food_belly, bird.food + food)
            bird.water = min(needs.water_belly, bird.water + water)
            if diet is not None and food > 0:
                weight = min(1.0, food / needs.food_belly * 4.0)
                bird.diet_laying += (diet[0] - bird.diet_laying) * weight
                bird.diet_health += (diet[1] - bird.diet_health) * weight
            bird.hunger_hours = bird.hunger_hours + 1 if bird.food <= 1e-9 else 0.0
            bird.thirst_hours = bird.thirst_hours + 1 if bird.water <= 1e-9 else 0.0
            hardy = bird.genome.stat("hardiness")
            if bird.hunger_hours >= needs.health_drops_hours:
                bird.health -= needs.starving_health_per_day / 24.0 / hardy
            if bird.thirst_hours >= needs.health_drops_hours / 2:
                bird.health -= needs.thirst_health_per_day / 24.0 / hardy
            if bird.hunger_hours == 0 and bird.thirst_hours == 0:
                bird.health = min(1.0, bird.health + (needs.regen_per_day + bird.diet_health) / 24.0 * hardy)
            target = self._happiness(bird, pen, t).target
            bird.mood += max(-glide, min(glide, target - bird.mood))

    def _drink_puddles(self, region: Region, birds: List[Bird], drunk: List[float]) -> List[float]:
        """What each bird drinks this hour, the troughs' water and then the pen's puddles: a bird the troughs
        left below ``puddle_fills_to`` of its belly drinks from them up to that, shared out by what each lacks
        when there is too little. Returns the troughs' and the puddles' water together, in rations."""
        needs = self.config.needs
        troughs = self.config.troughs
        upto = needs.puddle_fills_to * needs.water_belly
        wants = [max(0.0, upto - (b.water + d)) for b, d in zip(birds, drunk)]
        wanted = sum(wants)
        if wanted <= 1e-9:
            return drunk
        per_litre = troughs.water_rations / troughs.water_litres
        held = self.puddles.litres_in(region.tiles) * per_litre
        if held <= 1e-9:
            return drunk
        ratio = min(1.0, held / wanted)
        self.puddles.drink(region.tiles, wanted * ratio / per_litre)
        return [d + w * ratio for d, w in zip(drunk, wants)]

    def _forage(self, region: Region, birds: List[Bird], eaten: List[float], t: datetime.datetime) -> List[float]:
        """What each bird eats this hour, the troughs' food and then the worms of the pen's grass
        (``Ground.forage``): only a starving bird, one the troughs left with nothing in its belly, picks them,
        up to ``forage_fills_to`` of its belly; when there are too few for all, it is chance which of the
        starving get them. With none starving the ground is left alone. Returns the troughs' food and the
        worms together, in rations (the worms do nothing for laying or health beyond filling the belly)."""
        needs = self.config.needs
        starving = [i for i, (b, e) in enumerate(zip(birds, eaten)) if b.food + e <= 1e-9]
        if not starving:
            return eaten
        supply = self.ground.forage(region.tiles)
        if supply <= 1e-9:
            return eaten
        eaten = list(eaten)
        self._rng("forage", region.key, t.isoformat()).shuffle(starving)
        portion = needs.forage_fills_to * needs.food_belly
        for i in starving:
            if supply <= 1e-9:
                break
            got = min(portion, supply)
            eaten[i] += got
            supply -= got
        return eaten

    def _lay(self, region: Optional[Region], birds: List[Bird], t: datetime.datetime, season: str) -> None:
        roosters = [b for b in birds if b.sex == ROOSTER and b.is_grown(t, self.config)]
        hens = [b for b in birds if b.is_hen and b.is_grown(t, self.config)]
        eggs_cfg = self.config.eggs
        fertile = eggs_cfg.fertility * min(1.0, len(roosters) * eggs_cfg.hens_per_rooster / max(1, len(hens)))
        nest_cap = eggs_cfg.nest_cap_per_bird * len(birds)
        lying = sum(1 for e in self.eggs_in(region) if not e.brooded) if region is not None else 0
        for hen in birds:
            rate = hen.laying_rate(t, season, self.config)
            if rate <= 0:
                continue
            hen.egg_progress += rate / 24.0
            if hen.egg_progress < 1.0:
                continue
            hen.egg_progress -= 1.0
            self._count("eggs_laid")
            if region is None or lying >= nest_cap:
                self._count("eggs_lost")
                continue
            rng = self._rng("egg", hen.id, t.isoformat())
            egg = Egg(t, hen.tile, hen.id, hen.genome)
            self.place_egg(egg)
            if roosters and rng.random() < fertile:
                father = rng.choice(roosters)
                egg.father, egg.father_genome = father.id, father.genome
                egg.generation = max(hen.generation, father.generation) + 1
            self.eggs.append(egg)
            lying += 1

    def _rain_hour(self) -> None:
        if self.rain <= 0:
            return
        for contents in self.troughs.values():
            if not contents.empty and contents.kind == WATER:
                contents.rations = min(self.config.troughs.water_rations,
                                       contents.rations + self.rain * self.config.troughs.rain_fill_per_hour)
        barrel = self.config.structure(WATER_BARREL)
        for sid in self.barrels:
            self.barrels[sid] = min(barrel.litres, self.barrels[sid] + self.rain * barrel.rain_fill_per_hour)

    def _night(self, by_pen: Dict[Optional[Tile], List[Bird]], regions: Dict[Optional[Tile], Optional[Region]],
               season: str) -> None:
        needs = self.config.needs
        cold = needs.winter_outside_factor if season == "Winter" else 1.0
        for key, birds in by_pen.items():
            # The biggest coops fill first (the birds like them best, happiness.py), each bird
            # remembering which kind it slept in
            beds: List[str] = []
            if regions[key] is not None:
                coops = sorted(self.layout.in_pen(regions[key], *COOPS),
                               key=lambda s: (-self.config.structure(s.kind).capacity, s.id))
                for coop in coops:
                    beds += [coop.kind] * self.config.structure(coop.kind).capacity
            for index, bird in enumerate(birds):
                bird.outside = index >= len(beds)
                bird.slept_in = None if bird.outside else beds[index]
                if bird.outside:
                    bird.health -= needs.outside_health_per_night * cold / bird.genome.stat("hardiness")

    def _day(self, t: datetime.datetime, owner: Owner) -> None:
        season = _season(t)
        for bird in self.placed_birds() + self.carried():
            if bird.dies_of_age(self.config) <= t:
                self._bury(bird, t, "old_age")
        self._spoil(t)
        self._hatch(t)
        self._go_broody(t, season)
        self._pay_herder(t, owner)
        barrel = self.config.structure(WATER_BARREL)
        for sid in self.barrels:
            self.barrels[sid] = min(barrel.litres, self.barrels[sid] + barrel.refill_per_day)

    def _bury(self, bird: Bird, t: datetime.datetime, cause: str) -> None:
        self.birds.pop(bird.id, None)
        if bird.id in self.crate:
            self.crate.remove(bird.id)
        for egg in self.eggs:
            if egg.brooder == bird.id:
                egg.brooder, egg.brood_start = None, None
        self._count("died_old_age" if cause == "old_age" else "died_neglect")
        cause = "old_age" if cause == "old_age" else "neglect"
        self.events.append(FarmEvent(t, "died", _death_words(bird.sex, cause, 1), bird.sex, cause))

    def _spoil(self, t: datetime.datetime) -> None:
        keep = []
        spoiled = 0
        for egg in self.eggs:
            if not egg.brooded and egg.spoils_at(self.config) <= t:
                spoiled += 1
            else:
                keep.append(egg)
        self.eggs = keep
        spoiled += self.basket.spoil(t, self.config) + self.herder_basket.spoil(t, self.config)
        self._count("eggs_spoiled", spoiled)

    def _hatch(self, t: datetime.datetime) -> None:
        keep = []
        for egg in self.eggs:
            due = egg.hatches_at(self.config)
            if due is None or due > t:
                keep.append(egg)
                continue
            rng = self._rng("hatch", egg.mother, egg.laid.isoformat())
            if egg.fertile and egg.mother_genome is not None and egg.father_genome is not None \
                    and rng.random() < self.config.eggs.hatch_chance:
                sex = ROOSTER if rng.random() < self.config.eggs.rooster_share else HEN
                genome = inherit(egg.mother_genome, egg.father_genome, self.config, rng)
                self._new_bird(sex, genome, t, egg.tile, egg.generation, egg.mother, egg.father)
                self._count("chicks_hatched")
            else:
                self._count("eggs_rotted")
        hatched = len(self.eggs) - len(keep)
        self.eggs = keep
        if hatched:
            self._event(t, "hatched", "Chicks have hatched on your farm.")
        for bird in self.birds.values():
            if bird.brooding_until is not None and bird.brooding_until <= t:
                bird.brooding_until = None

    def _go_broody(self, t: datetime.datetime, season: str) -> None:
        chance = self.config.eggs.broody_per_day[season]
        if chance <= 0:
            return
        pens = self.layout.pens()
        for region in pens.pens():
            birds = self.birds_in(region)
            places = self.layout.coop_places(region)
            for hen in birds:
                if not hen.is_hen or hen.is_brooding(t) or hen.age_laying(t, self.config) <= 0:
                    continue
                if self._rng("broody", hen.id, t.date().isoformat()).random() >= chance:
                    continue
                under = [e for e in self.eggs_in(region) if e.brooded]
                expected = len(birds) + len(under) * self.config.eggs.hatch_chance
                if expected >= places * self.config.eggs.brood_crowd_limit:
                    break
                clutch = sorted((e for e in self.eggs_in(region) if e.fertile and not e.brooded),
                                key=lambda e: e.laid)[:self.config.eggs.clutch_size]
                if not clutch:
                    break
                for egg in clutch:
                    egg.brooder, egg.brood_start = hen.id, t
                hen.brooding_until = t + datetime.timedelta(days=self.config.eggs.hatch_days)

    def _pay_herder(self, t: datetime.datetime, owner: Owner) -> None:
        herder = self.herder
        if herder is None or herder.hired >= t:
            return
        wage = self.config.herder.wage_per_day
        if self._pay(owner, wage, WAGES):
            herder.days_worked += 1
            herder.wages_paid += wage
        else:
            self.herder = None
            self._event(t, "herder_left", "Your herder left: you could not pay his wage.")

    # -- the save ----------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        return {
            "farm_version": FARM_VERSION,
            "clock": self.clock.isoformat(),
            "land": self.land.to_list(),
            "structures": self.layout.to_list(),
            "next_structure_id": self.layout.next_id,
            "birds": [b.to_dict() for b in sorted(self.birds.values(), key=lambda b: b.id)],
            "next_bird_id": self.next_bird_id,
            "crate": list(self.crate),
            "eggs": [e.to_dict() for e in self.eggs],
            "basket": self.basket.to_list(),
            "herder_basket": self.herder_basket.to_list(),
            "troughs": {str(k): v.to_list() for k, v in sorted(self.troughs.items())},
            "barrels": {str(k): v for k, v in sorted(self.barrels.items())},
            "feed_bin": dict(sorted(self.feed_bin.items())),
            "herder": self.herder.to_dict() if self.herder else None,
            "for_sale": self.for_sale,
            "ground": self.ground.to_list(),
            "stats": dict(self.stats),
            "books": {k: v for k, v in sorted(self.books.items())},
            "ledger": self.ledger.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Any, config: FarmConfig, seed: int, now: datetime.datetime) -> "Farm":
        """A saved farm; a save without one (or unreadable) has a farm with nothing on it yet."""
        farm = cls(config, seed, now)
        if not isinstance(data, dict):
            return farm
        try:
            farm._load(data, now)
        except (KeyError, TypeError, ValueError, IndexError):
            farm = cls(config, seed, now)
        return farm

    def _load(self, data: Dict[str, Any], now: datetime.datetime) -> None:
        self.clock = _floor_hour(datetime.datetime.fromisoformat(data.get("clock") or now.isoformat()))
        self.land = Land.from_list(self.config.land, data.get("land"))
        self.layout = Layout(self.config, self.land)
        self.layout.trees = self.trees
        self.layout.load(data.get("structures"))
        self.layout.next_id = max(self.layout.next_id, int(data.get("next_structure_id", 1)))
        rng = self._rng("load")
        for item in data.get("birds") or ():
            genome = Genome.from_dict(item.get("genome"), self.config, rng)
            bird = Bird.from_dict(item, genome)
            self.birds[bird.id] = bird
        self.next_bird_id = max([int(data.get("next_bird_id", 1))] + [b + 1 for b in self.birds])
        self.crate = [i for i in data.get("crate") or () if i in self.birds and self.birds[i].tile is None]
        for item in data.get("eggs") or ():
            self.eggs.append(_egg_from(item, self.config, rng))
        self.basket = Basket.from_list(data.get("basket"))
        self.herder_basket = Basket.from_list(data.get("herder_basket"))
        self.ground.load(data.get("ground"))
        for key, value in (data.get("troughs") or {}).items():
            sid = int(key)
            if sid in self.layout.structures:
                kind = value[0] if value[0] == WATER or value[0] in self.config.foods else None
                contents = TroughContents(kind, float(value[1]))
                contents.settle()
                self.troughs[sid] = contents
        # A farm saved before litres kept its barrels in buckets (its buckets carried are lost)
        per = OLD_BUCKET_LITRES if int(data.get("farm_version", 1)) < 2 else 1.0
        for key, value in (data.get("barrels") or {}).items():
            if int(key) in self.layout.structures:
                self.barrels[int(key)] = min(self.barrel_capacity(), max(0.0, float(value) * per))
        self.feed_bin = {str(k): int(v) for k, v in (data.get("feed_bin") or {}).items()
                         if k in self.config.foods and int(v) > 0}
        self.herder = Herder.from_dict(data.get("herder"))
        self.for_sale = max(0, int(data.get("for_sale", 0)))
        for key, value in (data.get("stats") or {}).items():
            if key in self.stats:
                self.stats[key] = int(value)
        self.books = {str(k): float(v) for k, v in (data.get("books") or {}).items()}
        # A farm saved before the ledger: what it had booked counts as before the seasons were kept
        self.ledger = (FarmLedger.from_dict(data["ledger"]) if "ledger" in data
                       else FarmLedger.from_older_save(self.books, self.stats))


def _egg_from(item: Dict[str, Any], config: FarmConfig, rng: random.Random) -> Egg:
    def genome(key: str) -> Optional[Genome]:
        return Genome.from_dict(item[key], config, rng) if item.get(key) else None
    start = item.get("brood_start")
    return Egg(datetime.datetime.fromisoformat(item["laid"]), (int(item["tile"][0]), int(item["tile"][1])),
               int(item["mother"]), genome("mother_genome"), item.get("father"), genome("father_genome"),
               item.get("brooder"), datetime.datetime.fromisoformat(start) if start else None,
               int(item.get("generation", 1)), _spot_from(item.get("spot")))


def _spot_from(value: Any) -> Optional[Tuple[float, float]]:
    """A saved egg's spot; None (placed again) for one saved before eggs had spots."""
    try:
        return float(value[0]), float(value[1])
    except (TypeError, ValueError, IndexError):
        return None


def _describe_hours(hours: float) -> str:
    if hours < 24:
        return f"{hours:.0f} hours"
    days = hours / 24.0
    return f"{days:.1f} days".replace(".0 days", " days").replace("1 days", "1 day")
