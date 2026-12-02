"""What a house for sale costs today.

A house the player may buy to live in (`institutions/home.py`, a building with
`Buy_type` "Home" in Tiled) has a base price, its Tiled `Buy_price`, and costs
that times two factors of the town's economy:

* **Materials**: what timber and stone (`MATERIALS`, weighted) have cost on the
  market over the last `PRICE_DAYS` days against their long-run outside price,
  taken to `MATERIAL_ELASTICITY` (a house is more than its timber), so a house is
  dearer in Winter, when firewood drives Wood up, and cheaper when stone is
  plentiful.
* **Housing**: how full the town's houses are (citizens over the houses' room)
  against `USUAL_OCCUPANCY`, how full a thriving town settles at, by
  `HOUSING_SENSITIVITY`: a crowded town asks more for a house, an emptying one
  (unhappy people leaving) less.

Together they are kept between `PRICE_FLOOR` and `PRICE_CEILING` of the base and
rounded to `PRICE_ROUNDING` coins, so the price moves a little from day to day
and season to season but never runs away. What the player paid is what the house
is worth in the books afterwards (`Depot.get_property_value`), as with the
warehouses and the land. No pygame here.
"""

import math
from dataclasses import dataclass
from typing import Any, Dict

#: The building materials a house's price follows, and their weights (summing to 1)
MATERIALS: Dict[str, float] = {"Wood": 0.6, "Stone": 0.4}
#: Days of market prices the materials are averaged over (yesterday's close back)
PRICE_DAYS = 7
#: How much of the materials' move a house's price takes (as a power)
MATERIAL_ELASTICITY = 0.5
#: How full the town's houses usually are once it has settled (the sweep's towns run at about 0.96,
#: migration's ceiling being 1.05), where the housing leaves the price as it is
USUAL_OCCUPANCY = 0.95
#: The price's change per share of the housing taken above (or below) USUAL_OCCUPANCY
HOUSING_SENSITIVITY = 1.0
#: The price stays between these shares of its base
PRICE_FLOOR = 0.75
PRICE_CEILING = 1.35
#: The price is rounded to this many coins
PRICE_ROUNDING = 5


@dataclass(frozen=True)
class HomeQuote:
    """A house's price today and what makes it up."""
    base: float          # the house's own price (Tiled Buy_price)
    materials: float     # the materials' factor on it (1: as usual)
    housing: float       # the housing's factor on it (1: as usual)

    @property
    def factor(self) -> float:
        """Both together, kept between PRICE_FLOOR and PRICE_CEILING."""
        return min(PRICE_CEILING, max(PRICE_FLOOR, self.materials * self.housing))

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


def material_factor(sim: Any) -> float:
    """The materials' factor: their recent prices against their long-run outside price, weighted."""
    log_sum = 0.0
    weight_sum = 0.0
    for name, weight in MATERIALS.items():
        good = sim.state.goods.get(name)
        definition = sim.definitions.get(name)
        if good is None or definition is None or definition.outside_price <= 0:
            continue
        price = _recent_price(good)
        if price <= 0:
            continue
        log_sum += weight * math.log(price / definition.outside_price)
        weight_sum += weight
    if weight_sum <= 0:
        return 1.0
    return math.exp(MATERIAL_ELASTICITY * log_sum / weight_sum)


def housing_factor(sim: Any) -> float:
    """The housing's factor: how full the town's houses are, against how full they usually are."""
    population = sim.state.population
    if population.max_citizens <= 0:
        return 1.0
    occupancy = population.citizens / population.max_citizens
    return max(0.0, 1.0 + HOUSING_SENSITIVITY * (occupancy - USUAL_OCCUPANCY))


def quote(base: float, sim: Any) -> HomeQuote:
    """What a house of base price `base` costs today in `sim`'s town (no simulation: its base)."""
    if sim is None:
        return HomeQuote(float(base), 1.0, 1.0)
    return HomeQuote(float(base), material_factor(sim), housing_factor(sim))
