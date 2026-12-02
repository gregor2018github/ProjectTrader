"""What a house for sale costs today.

A house the player may buy to live in (`institutions/home.py`, a building with
`Buy_type` "Home" in Tiled) has a base price, its Tiled `Buy_price`, and costs
that times two factors of the town's economy:

* **Materials**: what timber and stone (`MATERIALS`, weighted) have cost on the
  market over the last `PRICE_DAYS` days against their long-run outside price,
  taken to `MATERIAL_ELASTICITY` (a house is more than its timber), so a house is
  dearer in Winter, when firewood drives Wood up, and cheaper when stone is
  plentiful.
* **Housing**: how the town's people have grown or shrunk in number over the
  last `GROWTH_DAYS` (a year), by `HOUSING_SENSITIVITY`: a growing town asks
  more for a house, a shrinking one (unhappy people leaving) less. It goes by the
  change, not by how full the houses are, so a town of any size is judged alike.

Together they are kept between `PRICE_FLOOR` and `PRICE_CEILING` of the base and
rounded to `PRICE_ROUNDING` coins, so the price moves a little from day to day
and season to season but never runs away. What the player paid is what the house
is worth in the books afterwards (`Depot.get_property_value`), as with the
warehouses and the land. The quote keeps what it was worked out from, for the
buy dialog to explain (`buy_building_dialog.py`). No pygame here.
"""

import math
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from ..sim.calendar import DAYS_PER_YEAR

#: The building materials a house's price follows, and their weights (summing to 1)
MATERIALS: Dict[str, float] = {"Wood": 0.6, "Stone": 0.4}
#: Days of market prices the materials are averaged over (yesterday's close back)
PRICE_DAYS = 7
#: How much of the materials' move a house's price takes (as a power)
MATERIAL_ELASTICITY = 0.5
#: Days over which the town's growth is measured: a year
GROWTH_DAYS = DAYS_PER_YEAR
#: The price's change per share the town grew by in that time (2: a town 5 % bigger asks 10 % more)
HOUSING_SENSITIVITY = 2.0
#: The price stays between these shares of its base
PRICE_FLOOR = 0.75
PRICE_CEILING = 1.35
#: The price is rounded to this many coins
PRICE_ROUNDING = 5


@dataclass(frozen=True)
class MaterialPrice:
    """One material's recent price against its usual one."""
    name: str
    recent: float        # its market price over the last PRICE_DAYS days
    usual: float         # its long-run outside price

    @property
    def ratio(self) -> float:
        return self.recent / self.usual


@dataclass(frozen=True)
class HomeQuote:
    """A house's price today and what makes it up."""
    base: float          # the house's own price (Tiled Buy_price)
    materials: float     # the materials' factor on it (1: as usual)
    housing: float       # the housing's factor on it (1: as usual)
    material_prices: Tuple[MaterialPrice, ...] = ()
    people_now: Optional[int] = None       # the town's people today...
    people_then: Optional[int] = None      # ...and growth_days ago
    growth_days: int = 0                   # how far back that was (less than GROWTH_DAYS in a young game)

    @property
    def growth(self) -> float:
        """The share the town grew by (negative: shrank) over growth_days; 0 without the numbers."""
        if not self.people_now or not self.people_then:
            return 0.0
        return self.people_now / self.people_then - 1.0

    @property
    def unclamped(self) -> float:
        return self.materials * self.housing

    @property
    def factor(self) -> float:
        """Both together, kept between PRICE_FLOOR and PRICE_CEILING."""
        return min(PRICE_CEILING, max(PRICE_FLOOR, self.unclamped))

    @property
    def at_floor(self) -> bool:
        return self.unclamped < PRICE_FLOOR

    @property
    def at_ceiling(self) -> bool:
        return self.unclamped > PRICE_CEILING

    @property
    def price(self) -> int:
        """What the house costs today, in whole coins."""
        raw = self.base * self.factor
        return max(PRICE_ROUNDING, int(round(raw / PRICE_ROUNDING)) * PRICE_ROUNDING)


def _recent_price(good: Any) -> float:
    """A good's market price over the last PRICE_DAYS days (its current price if it has no days yet)."""
    days = [p for p in getattr(good, "price_history_daily", [])[-PRICE_DAYS:] if p > 0]
    if days:
        return sum(days) / len(days)
    from ..sim.systems import market
    return market.price(good)


def material_prices(sim: Any) -> Tuple[MaterialPrice, ...]:
    """Each material's recent and usual price (those the town does not trade are left out)."""
    found = []
    for name in MATERIALS:
        good = sim.state.goods.get(name)
        definition = sim.definitions.get(name)
        if good is None or definition is None or definition.outside_price <= 0:
            continue
        recent = _recent_price(good)
        if recent > 0:
            found.append(MaterialPrice(name, recent, definition.outside_price))
    return tuple(found)


def material_factor(prices: Tuple[MaterialPrice, ...]) -> float:
    """The materials' factor: their recent prices against their usual ones, weighted, taken to the elasticity."""
    weight_sum = sum(MATERIALS[p.name] for p in prices)
    if weight_sum <= 0:
        return 1.0
    log_mean = sum(MATERIALS[p.name] * math.log(p.ratio) for p in prices) / weight_sum
    return math.exp(MATERIAL_ELASTICITY * log_mean)


def town_growth(sim: Any) -> Tuple[Optional[int], Optional[int], int]:
    """The town's people today, GROWTH_DAYS ago (or as far back as the books go) and how many days that is."""
    population = sim.state.population
    history = [int(n) for n in getattr(population, "total_population_history", []) if n > 0]
    now = population.citizens
    if not history or now <= 0:
        return None, None, 0
    back = min(GROWTH_DAYS, len(history))
    return now, history[-back], back


def housing_factor(growth: float) -> float:
    """The housing's factor: the town's growth over the year, by HOUSING_SENSITIVITY."""
    return max(0.0, 1.0 + HOUSING_SENSITIVITY * growth)


def quote(base: float, sim: Any) -> HomeQuote:
    """What a house of base price `base` costs today in `sim`'s town (no simulation: its base)."""
    if sim is None:
        return HomeQuote(float(base), 1.0, 1.0)
    prices = material_prices(sim)
    now, then, days = town_growth(sim)
    growth = now / then - 1.0 if now and then else 0.0
    return HomeQuote(float(base), material_factor(prices), housing_factor(growth), prices, now, then, days)
