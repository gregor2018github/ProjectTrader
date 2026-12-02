"""The farm's numbers, read from ``assets/data/chicken_farm.json`` and checked.

Every balance value of the player's chicken farm lives in that file; this
module turns it into frozen dataclasses (``FarmConfig``) the rules read, and
refuses a file that is missing something or makes no sense. No pygame.
"""
import json
import os
from dataclasses import dataclass, field, replace
from typing import Any, Dict, List, Mapping, Optional, Tuple

from ..calendar import SEASONS
from .ground import DEFAULT_GROUND, GroundConfig, ground_config
from .happiness import DEFAULT_HAPPINESS, HappinessConfig, happiness_config

#: The data file, from the repository's root
CONFIG_PATH = os.path.join("assets", "data", "chicken_farm.json")

#: Structure kinds the rules know by name
FENCE = "fence"
GATE = "gate"
TROUGH = "trough"
WATER_BARREL = "water_barrel"
WELL = "well"
COOPS = ("coop_small", "coop_medium", "coop_large")
EDGE_KINDS = (FENCE, GATE)
WATER_SOURCES = (WATER_BARREL, WELL)


class FarmConfigError(ValueError):
    """The farm's data file is missing something or makes no sense."""


@dataclass(frozen=True)
class SiteConfig:
    """One stretch of land for sale: ``columns`` x ``rows`` plots whose top-left plot is (``column``, ``row``)
    on the land's lattice of plots (the first site's top-left plot being (0, 0))."""
    key: str
    name: str
    about: str
    column: int
    row: int
    columns: int
    rows: int

    def holds(self, plot: Tuple[int, int]) -> bool:
        return (self.column <= plot[0] < self.column + self.columns
                and self.row <= plot[1] < self.row + self.rows)


@dataclass(frozen=True)
class LandConfig:
    """The land for sale. ``origin_tile``, ``columns`` and ``rows`` are the first site's; every site's plots
    lie on the one lattice of ``plot_tiles`` squares from ``origin_tile``, so a plot is a (column, row) on it."""
    origin_tile: Tuple[int, int]
    plot_tiles: int
    columns: int
    rows: int
    first_price: float
    price_growth: float
    sites: Tuple[SiteConfig, ...] = ()


@dataclass(frozen=True)
class StructureDef:
    """One kind of thing the player can build."""
    kind: str
    name: str
    coin: float
    wood: int
    build_hours: float
    footprint: Tuple[int, int] = (0, 0)     # tiles wide, high; (0, 0) for a fence or gate (an edge)
    capacity: int = 0                       # a coop's places for the night
    litres: float = 0.0                     # a barrel's water, in litres (a well's is endless)
    refill_per_day: float = 0.0             # litres a barrel gets back a day
    rain_fill_per_hour: float = 0.0         # ...and litres an hour at full rain
    stone: int = 0                          # Stone it takes besides its wood (the big coop's and the well's masonry)
    teardown_hours: float = 0.0             # hours of hammering to take it down once marked for it

    def materials(self) -> Dict[str, int]:
        """The goods it is built of, by name, leaving out any it needs none of."""
        return {good: amount for good, amount in (("Wood", self.wood), ("Stone", self.stone)) if amount}

    @property
    def is_coop(self) -> bool:
        return self.capacity > 0

    @property
    def is_edge(self) -> bool:
        return self.kind in EDGE_KINDS


@dataclass(frozen=True)
class TroughConfig:
    water_rations: float          # hen-days of water a full trough holds
    food_rations: float           # hen-days of food
    rain_fill_per_hour: float     # rations of water an hour at full rain (only into water)
    water_litres: float           # litres of water a full trough holds (the player's bucket holds 10, models/bucket.py)


@dataclass(frozen=True)
class FoodDef:
    """What a good does as chicken feed."""
    good: str
    rations: float        # hen-days a unit feeds
    laying: float         # laying multiplier while eaten
    health: float         # health regained a day on top of the usual


@dataclass(frozen=True)
class BirdConfig:
    hen_price: float
    rooster_price: float
    sell_back_share: float
    crate_size: int
    adult_days: float
    laying_from_days: float
    young_laying: float
    chick_size: float
    lifespan_days: float
    old_from_share: float
    old_laying_floor: float
    bought_age_days: Tuple[float, float]


@dataclass(frozen=True)
class LayingConfig:
    per_day: Dict[str, float]
    mood_laying: Tuple[Tuple[float, float], ...]   # (mood, times the base rate), mood rising
    outside_share: float
    eggs_per_unit: int

    def mood_factor(self, mood: float) -> float:
        """How many times the base rate a hen of this happiness lays: straight between the points of
        ``mood_laying``, its first point's below it and its last's above."""
        points = self.mood_laying
        if mood <= points[0][0]:
            return points[0][1]
        for (m0, f0), (m1, f1) in zip(points, points[1:]):
            if mood <= m1:
                return f0 + (f1 - f0) * (mood - m0) / (m1 - m0)
        return points[-1][1]


@dataclass(frozen=True)
class NeedsConfig:
    food_belly: float
    water_belly: float
    per_day: float
    hungry_below: float
    laying_stops_hours: float
    health_drops_hours: float
    starving_health_per_day: float
    thirst_health_per_day: float
    puddle_fills_to: float        # share of the water belly a bird can fill from puddles at most
    forage_fills_to: float        # share of the food belly a starving bird can fill from the pen's ground at most
    regen_per_day: float
    outside_health_per_night: float
    winter_outside_factor: float
    night_hour: int                   # when the birds are counted into the coops for the night


@dataclass(frozen=True)
class EggConfig:
    spoil_days: float
    basket_spoil_days: float
    nest_cap_per_bird: float
    hatch_days: float
    hatch_chance: float
    fertility: float
    hens_per_rooster: float
    broody_per_day: Dict[str, float]
    clutch_size: int
    brood_crowd_limit: float
    rooster_share: float


@dataclass(frozen=True)
class HerderConfig:
    wage_per_day: float
    work_hours: Tuple[int, ...]
    feed_bin_units: int


@dataclass(frozen=True)
class TraitDef:
    """One inherited number: drawn about `mean` by `sd` for a bought bird, the parents' mean plus
    `mutation_sd` for a chick, always within [min, max]."""
    name: str
    mean: float
    sd: float
    low: float
    high: float
    mutation_sd: float

    def clamp(self, value: float) -> float:
        return min(self.high, max(self.low, value))


@dataclass(frozen=True)
class LookConfig:
    mutation_chance: float
    heads: Tuple[str, ...]
    tails: Tuple[str, ...]
    colour_odds: Dict[str, int]


@dataclass(frozen=True)
class FarmConfig:
    land: LandConfig
    structures: Dict[str, StructureDef]
    troughs: TroughConfig
    foods: Dict[str, FoodDef]
    birds: BirdConfig
    laying: LayingConfig
    needs: NeedsConfig
    eggs: EggConfig
    herder: HerderConfig
    traits: Dict[str, TraitDef]
    looks: LookConfig = field(default_factory=lambda: LookConfig(0.0, (), (), {}))
    ground: GroundConfig = DEFAULT_GROUND
    happiness: HappinessConfig = DEFAULT_HAPPINESS

    def structure(self, kind: str) -> StructureDef:
        try:
            return self.structures[kind]
        except KeyError:
            raise KeyError(f"no such farm structure: {kind!r}") from None


def _need(data: Mapping[str, Any], key: str, where: str) -> Any:
    if key not in data:
        raise FarmConfigError(f"{where}: missing {key!r}")
    return data[key]


def _positive(value: Any, where: str, zero: bool = False) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise FarmConfigError(f"{where}: {value!r} is not a number") from None
    if number < 0 or (number == 0 and not zero):
        raise FarmConfigError(f"{where}: {number} must be {'0 or more' if zero else 'above 0'}")
    return number


def _dataclass(cls: type, data: Mapping[str, Any], where: str, zero: Tuple[str, ...] = ()) -> Any:
    """Build a dataclass of numbers from `data`, every field required and positive."""
    values = {}
    for name, kind in cls.__annotations__.items():
        raw = _need(data, name, where)
        if kind in ("float", float):
            values[name] = _positive(raw, f"{where}.{name}", zero=name in zero)
        elif kind in ("int", int):
            values[name] = int(_positive(raw, f"{where}.{name}", zero=name in zero))
        else:
            values[name] = raw
    return cls(**values)


def _mood_laying(data: Any) -> Tuple[Tuple[float, float], ...]:
    where = "laying.mood_laying"
    if not isinstance(data, list) or not data or not all(isinstance(p, list) and len(p) == 2 for p in data):
        raise FarmConfigError(f"{where}: needs a list of [mood, factor] points")
    points = tuple((_positive(m, where, True), _positive(f, where, True)) for m, f in data)
    if any(b[0] <= a[0] for a, b in zip(points, points[1:])) or points[-1][0] > 1:
        raise FarmConfigError(f"{where}: the moods must rise, up to 1 at the most")
    return points


def _seasonal(data: Any, where: str) -> Dict[str, float]:
    if not isinstance(data, dict) or set(data) != set(SEASONS):
        raise FarmConfigError(f"{where}: needs a value for each of {', '.join(SEASONS)}")
    return {season: _positive(data[season], f"{where}.{season}", zero=True) for season in SEASONS}


def _land_sites(land: Mapping[str, Any], cfg: LandConfig) -> Tuple[SiteConfig, ...]:
    """The first site (the land's own fields) and ``more_sites``, each on the first one's lattice."""
    sites = [SiteConfig(str(land.get("key", "west")), str(land.get("name", "Land West of Town")),
                        str(land.get("about", "")), 0, 0, cfg.columns, cfg.rows)]
    for i, raw in enumerate(land.get("more_sites", ()) or ()):
        where = f"land.more_sites[{i}]"
        ox, oy = (int(v) for v in _need(raw, "origin_tile", where))
        dx, dy = ox - cfg.origin_tile[0], oy - cfg.origin_tile[1]
        if dx % cfg.plot_tiles or dy % cfg.plot_tiles:
            raise FarmConfigError(f"{where}.origin_tile: must lie on the plots' lattice, a whole number of "
                                  f"{cfg.plot_tiles} tiles from land.origin_tile")
        site = SiteConfig(str(_need(raw, "key", where)), str(_need(raw, "name", where)), str(raw.get("about", "")),
                          dx // cfg.plot_tiles, dy // cfg.plot_tiles,
                          int(_positive(_need(raw, "columns", where), where + ".columns")),
                          int(_positive(_need(raw, "rows", where), where + ".rows")))
        for other in sites:
            if other.key == site.key:
                raise FarmConfigError(f"{where}.key: {site.key!r} is taken")
            # Not even touching: a plot's neighbours must be its own site's (land.py's border rule)
            if (site.column <= other.column + other.columns and other.column <= site.column + site.columns
                    and site.row <= other.row + other.rows and other.row <= site.row + site.rows):
                raise FarmConfigError(f"{where}: overlaps or touches the site {other.key!r}; leave a plot between")
        sites.append(site)
    return tuple(sites)


def parse_config(data: Mapping[str, Any]) -> FarmConfig:
    """The farm's numbers from the data file's contents.

    Raises:
        FarmConfigError: If anything is missing or makes no sense.
    """
    land = _need(data, "land", "farm")
    origin = tuple(int(v) for v in _need(land, "origin_tile", "land"))
    land_cfg = LandConfig(origin, int(_positive(_need(land, "plot_tiles", "land"), "land.plot_tiles")),
                          int(_positive(_need(land, "columns", "land"), "land.columns")),
                          int(_positive(_need(land, "rows", "land"), "land.rows")),
                          _positive(_need(land, "first_price", "land"), "land.first_price"),
                          _positive(_need(land, "price_growth", "land"), "land.price_growth"))
    if land_cfg.price_growth < 1:
        raise FarmConfigError("land.price_growth: each plot must cost at least as much as the last")
    land_cfg = replace(land_cfg, sites=_land_sites(land, land_cfg))

    structures: Dict[str, StructureDef] = {}
    for kind, raw in _need(data, "structures", "farm").items():
        where = f"structures.{kind}"
        footprint = tuple(int(v) for v in raw.get("footprint", (0, 0)))
        structures[kind] = StructureDef(
            kind, str(_need(raw, "name", where)), _positive(_need(raw, "coin", where), where + ".coin", True),
            int(_positive(_need(raw, "wood", where), where + ".wood", True)),
            _positive(_need(raw, "build_hours", where), where + ".build_hours"),
            footprint, int(raw.get("capacity", 0)), float(raw.get("litres", 0.0)),
            float(raw.get("refill_per_day", 0.0)), float(raw.get("rain_fill_per_hour", 0.0)),
            int(_positive(raw.get("stone", 0), where + ".stone", True)),
            _positive(_need(raw, "teardown_hours", where), where + ".teardown_hours"))
        if structures[kind].coin < 1:
            raise FarmConfigError(f"{where}.coin: nothing is built for less than 1 coin")
    for kind in (FENCE, GATE, TROUGH, WATER_BARREL, WELL, *COOPS):
        if kind not in structures:
            raise FarmConfigError(f"structures: missing {kind!r}")
        if kind not in EDGE_KINDS and min(structures[kind].footprint) <= 0:
            raise FarmConfigError(f"structures.{kind}: needs a footprint")
    for kind in COOPS:
        if structures[kind].capacity <= 0:
            raise FarmConfigError(f"structures.{kind}: a coop needs a capacity")

    foods = {good: FoodDef(good, _positive(_need(raw, "rations", f"foods.{good}"), f"foods.{good}.rations"),
                           _positive(_need(raw, "laying", f"foods.{good}"), f"foods.{good}.laying", True),
                           float(_need(raw, "health", f"foods.{good}")))
             for good, raw in _need(data, "foods", "farm").items()}
    if not foods:
        raise FarmConfigError("foods: the chickens must be able to eat something")

    birds_raw = dict(_need(data, "birds", "farm"))
    ages = tuple(float(v) for v in _need(birds_raw, "bought_age_days", "birds"))
    birds_raw["bought_age_days"] = ages
    birds = _dataclass(BirdConfig, birds_raw, "birds")
    if birds.laying_from_days > birds.adult_days:
        raise FarmConfigError("birds: a hen must start laying by the time she is grown")

    laying_raw = _need(data, "laying", "farm")
    laying = LayingConfig(_seasonal(_need(laying_raw, "per_day", "laying"), "laying.per_day"),
                          _mood_laying(_need(laying_raw, "mood_laying", "laying")),
                          _positive(_need(laying_raw, "outside_share", "laying"), "laying.outside_share", True),
                          int(_positive(_need(laying_raw, "eggs_per_unit", "laying"), "laying.eggs_per_unit")))
    needs = _dataclass(NeedsConfig, _need(data, "needs", "farm"), "needs",
                       zero=("outside_health_per_night",))
    eggs_raw = dict(_need(data, "eggs", "farm"))
    eggs_raw["broody_per_day"] = _seasonal(_need(eggs_raw, "broody_per_day", "eggs"), "eggs.broody_per_day")
    eggs = _dataclass(EggConfig, eggs_raw, "eggs")
    herder_raw = dict(_need(data, "herder", "farm"))
    herder_raw["work_hours"] = tuple(int(h) % 24 for h in _need(herder_raw, "work_hours", "herder"))
    herder = _dataclass(HerderConfig, herder_raw, "herder")
    troughs = _dataclass(TroughConfig, _need(data, "troughs", "farm"), "troughs", zero=("rain_fill_per_hour",))

    traits = {}
    for name, raw in _need(data, "traits", "farm").items():
        where = f"traits.{name}"
        trait = TraitDef(name, _positive(_need(raw, "mean", where), where + ".mean"),
                         _positive(_need(raw, "sd", where), where + ".sd", True),
                         _positive(_need(raw, "min", where), where + ".min"),
                         _positive(_need(raw, "max", where), where + ".max"),
                         _positive(_need(raw, "mutation_sd", where), where + ".mutation_sd", True))
        if not trait.low <= trait.mean <= trait.high:
            raise FarmConfigError(f"{where}: the mean must lie within min and max")
        traits[name] = trait
    for name in ("laying", "hardiness", "size", "longevity"):
        if name not in traits:
            raise FarmConfigError(f"traits: missing {name!r}")

    looks_raw = _need(data, "looks", "farm")
    looks = LookConfig(_positive(_need(looks_raw, "mutation_chance", "looks"), "looks.mutation_chance", True),
                       tuple(_need(looks_raw, "heads", "looks")), tuple(_need(looks_raw, "tails", "looks")),
                       {str(k): int(v) for k, v in _need(looks_raw, "colour_odds", "looks").items()})
    if not looks.heads or not looks.tails or not looks.colour_odds:
        raise FarmConfigError("looks: needs heads, tails and colours")
    try:
        ground = ground_config(data.get("ground"))
        happiness = happiness_config(data.get("happiness"))
    except ValueError as error:
        raise FarmConfigError(str(error)) from None
    return FarmConfig(land_cfg, structures, troughs, foods, birds, laying, needs, eggs, herder, traits, looks, ground,
                      happiness)


_cache: Dict[str, FarmConfig] = {}


def load_config(path: Optional[str] = None) -> FarmConfig:
    """The farm's numbers from the data file (read once per path)."""
    path = path or CONFIG_PATH
    if path not in _cache:
        with open(path, encoding="utf-8") as handle:
            _cache[path] = parse_config(json.load(handle))
    return _cache[path]


def raw_config(path: Optional[str] = None) -> Dict[str, Any]:
    """The data file's contents, for tests that change a number."""
    with open(path or CONFIG_PATH, encoding="utf-8") as handle:
        return json.load(handle)


def season_names() -> List[str]:
    return list(SEASONS)
