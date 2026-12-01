"""Play a player's chicken farm headless for years, under several ways of running it.

    python -m src.sim.farm.run --years 6 --seeds 1 2 3

Each strategy (``STRATEGIES``) builds a farm on the real land, buys its birds
and Wood and feed at the real market of a new game (``trader.new_game``), and
then plays every hour: the farm's rules (farm.py) and the economy
(``Simulation``) side by side, the eggs sold to the merchants with the market's
fee, like the player's own trades. Once a day at its hour the strategy does its
chores: water, feed, eggs, replacing dead hens, selling spare roosters.

It prints, per strategy, year by year: the flock (hens, roosters, chicks), the
eggs laid a day, the birds dead, the units sold and their price, and the money
(what was put in, and the running profit after it). ``docs/chicken_farm.md``
has what came out of it and the numbers chosen. No pygame.
"""
import argparse
import datetime
import statistics
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from ...config.constants import MARKET_FEE_RATE
from ..calendar import DAYS_PER_YEAR
from ..systems import market
from ..trader import new_game
from .birds import HEN, ROOSTER
from .config import FarmConfig, load_config
from .farm import Farm
from .owner import Purse
from .troughs import TroughContents

HOUR = datetime.timedelta(hours=1)
START_MONEY = 2_000.0
CHORE_HOUR = 9
#: Litres to the player's bucket (models/bucket.py; the sim does not import the game)
BUCKET_LITRES = 10.0


@dataclass(frozen=True)
class Strategy:
    """How a farm is run."""
    name: str
    coop: str = "coop_medium"
    hens: int = 12
    roosters: int = 0
    food: str = "Wheat"
    chores_every_days: int = 1         # how often the player comes round
    collect: bool = True               # gathers the eggs (else they are left to brood or spoil)
    keep_flock: bool = True            # buys a hen for each one that died
    breed_until: int = 0               # leaves the eggs till the flock is this big (needs a rooster)
    keep_roosters: int = 1             # sells roosters beyond so many grown ones
    herder: bool = False
    troughs: int = 2


STRATEGIES = (
    Strategy("well fed", hens=20, food="Wheat"),
    Strategy("fed meat", hens=20, food="Meat"),
    Strategy("cheap feed", hens=20, food="Bread"),
    Strategy("neglected", hens=20, chores_every_days=7),
    Strategy("overcrowded", coop="coop_small", hens=20),
    Strategy("breeding", coop="coop_medium", hens=18, roosters=2, keep_flock=False, keep_roosters=2),
    Strategy("breed to fill", coop="coop_large", hens=8, roosters=1, keep_flock=False, breed_until=40,
             troughs=3),
    Strategy("herder", coop="coop_large", hens=45, roosters=0, herder=True, troughs=3),
    Strategy("left alone", hens=10, roosters=1, collect=False, keep_flock=False, chores_every_days=1),
)


class MarketOwner(Purse):
    """The player's money and stock, buying and selling at the simulation's market with its fee."""

    def __init__(self, sim, money: float) -> None:
        super().__init__(money)
        self.sim = sim

    def buy(self, good: str, units: int) -> bool:
        if units <= 0:
            return True
        cost = self.sim.trade_with_player(good, units, buying=True)
        cost *= 1 + MARKET_FEE_RATE
        self._money -= cost
        self.ledger["Market buys"] = self.ledger.get("Market buys", 0.0) - cost
        self.goods[good] = self.goods.get(good, 0) + units
        return True

    def sell(self, good: str, units: int) -> float:
        units = min(units, self.goods.get(good, 0))
        if units <= 0:
            return 0.0
        paid = self.sim.trade_with_player(good, units, buying=False) * (1 - MARKET_FEE_RATE)
        self.goods[good] -= units
        self._money += paid
        self.ledger["Eggs sold"] = self.ledger.get("Eggs sold", 0.0) + paid
        return paid

    def price_of(self, good: str) -> float:
        return market.price(self.sim.state.goods[good])


@dataclass
class YearRow:
    year: int
    hens: int
    roosters: int
    chicks: int
    eggs_a_day: float
    died: int
    units_sold: int
    egg_price: float
    health: float
    money: float


@dataclass
class Result:
    strategy: Strategy
    invested: float
    rows: List[YearRow] = field(default_factory=list)


def build_farm(farm: Farm, owner: MarketOwner, strategy: Strategy, now: datetime.datetime) -> None:
    """The strategy's farm on the real land: a 2x2-plot pen (6x6 tiles), its coop, troughs and barrel."""
    config = farm.config
    for plot in ((0, 0), (1, 0), (0, 1), (1, 1)):
        farm.buy_plot(plot, owner)
    x0, y0 = config.land.origin_tile
    size = config.land.plot_tiles * 2
    wood = 4 * size + 2 + sum(config.structure(k).wood for k in (strategy.coop, "water_barrel")) \
        + strategy.troughs * config.structure("trough").wood
    owner.buy("Wood", wood)
    stone = config.structure(strategy.coop).stone + config.structure("water_barrel").stone
    if stone:
        owner.buy("Stone", stone)
    for i in range(size):
        assert farm.build("gate" if i == 1 else "fence", (x0 + i, y0), owner, now, "h").ok
        assert farm.build("fence", (x0 + i, y0 + size), owner, now, "h").ok
        assert farm.build("fence", (x0, y0 + i), owner, now, "v").ok
        assert farm.build("fence", (x0 + size, y0 + i), owner, now, "v").ok
    assert farm.build(strategy.coop, (x0 + 1, y0), owner, now).ok
    for i in range(strategy.troughs):
        assert farm.build("trough", (x0 + 2 * i, y0 + 4), owner, now).ok
    assert farm.build("water_barrel", (x0 + 5, y0 + 5), owner, now).ok


def _release(farm: Farm, owner: MarketOwner, sex: str, count: int, now: datetime.datetime, tile) -> None:
    while count > 0:
        batch = min(count, farm.config.birds.crate_size)
        for _ in range(batch):
            farm.buy_bird(sex, owner, now)
        farm.release(tile, now)
        count -= batch


def chores(farm: Farm, owner: MarketOwner, strategy: Strategy, now: datetime.datetime) -> None:
    """The player's round: water, food, eggs, the flock topped up or thinned."""
    config = farm.config
    x0, y0 = config.land.origin_tile
    tile = (x0, y0 + 3)
    region = farm.pen_at(tile)
    if region is None:
        return
    barrel = farm.layout.of_kind("water_barrel")[0].id
    troughs = sorted(s.id for s in farm.layout.of_kind("trough"))
    for index, trough in enumerate(troughs):
        contents = farm.troughs.setdefault(trough, TroughContents())
        wants_water = index % 2 == 0
        if wants_water:
            # Bucket after bucket from the barrel, or from the river when it is dry, till the trough is full
            while farm.trough_water_room(trough) > 1e-6:
                drawn = farm.draw_water(barrel, BUCKET_LITRES).amount or BUCKET_LITRES
                farm.pour_water(trough, drawn)
        else:
            if not contents.empty and contents.kind != strategy.food:
                farm.tip_out(trough)
            # refilled only once a whole unit goes in, or it would mostly be spilt
            room = config.troughs.food_rations - (0.0 if contents.empty else contents.rations)
            need = int(room // config.foods[strategy.food].rations)
            if need:
                owner.buy(strategy.food, need)
                farm.fill_food(trough, strategy.food, owner)
    birds = farm.birds_in(region)
    if strategy.collect and (not strategy.breed_until or len(birds) >= strategy.breed_until):
        farm.collect_eggs(region, owner)
        owner.sell("Eggs", owner.holds("Eggs"))
    if strategy.keep_flock:
        hens = sum(1 for b in birds if b.sex == HEN)
        _release(farm, owner, HEN, max(0, strategy.hens - hens), now, tile)
    grown_roosters = [b for b in birds if b.sex == ROOSTER and b.is_grown(now, config)]
    for rooster in grown_roosters[strategy.keep_roosters:]:
        if farm.catch(rooster.id).ok:
            farm.sell_bird(rooster.id, owner, now)
    if strategy.herder:
        if sum(farm.feed_bin.values()) < config.herder.feed_bin_units // 2:
            room = config.herder.feed_bin_units - sum(farm.feed_bin.values())
            owner.buy(strategy.food, room)
            farm.deposit_feed(strategy.food, room, owner)


def play(strategy: Strategy, seed: int, years: int, config: Optional[FarmConfig] = None) -> Result:
    """One farm run the strategy's way for so many years."""
    config = config or load_config()
    sim = new_game(seed)
    now = sim.now.replace(hour=8)
    sim.advance_to(now)
    owner = MarketOwner(sim, START_MONEY)
    farm = Farm(config, seed, now)
    build_farm(farm, owner, strategy, now)
    end_build = now + datetime.timedelta(days=3)
    while now < end_build:
        now += HOUR
        sim.advance_to(now)
        farm.update(now, owner)
    tile = (config.land.origin_tile[0], config.land.origin_tile[1] + 3)
    _release(farm, owner, HEN, strategy.hens, now, tile)
    _release(farm, owner, ROOSTER, strategy.roosters, now, tile)
    if strategy.herder:
        farm.hire_herder(owner, now)
    invested = START_MONEY - owner.money
    result = Result(strategy, invested)
    day = 0
    laid_before, died_before, sold_before = 0, 0, 0
    healths: List[float] = []
    for year in range(1, years + 1):
        for _ in range(DAYS_PER_YEAR):
            for _ in range(24):
                now += HOUR
                sim.advance_to(now)
                farm.update(now, owner)
                if now.hour == CHORE_HOUR and day % strategy.chores_every_days == 0:
                    chores(farm, owner, strategy, now)
                units = farm.take_for_sale()
                if units:
                    owner.goods["Eggs"] = owner.goods.get("Eggs", 0) + units
                    farm.book_sale(owner.sell("Eggs", units))
            day += 1
            placed = farm.placed_birds()
            if placed:
                healths.append(statistics.mean(b.health for b in placed))
        placed = farm.placed_birds()
        stats = farm.stats
        sold = stats["units_to_owner"] + stats["units_sold"]
        result.rows.append(YearRow(
            year, sum(1 for b in placed if b.sex == HEN and b.is_grown(now, config)),
            sum(1 for b in placed if b.sex == ROOSTER and b.is_grown(now, config)),
            sum(1 for b in placed if not b.is_grown(now, config)),
            (stats["eggs_laid"] - laid_before) / DAYS_PER_YEAR,
            stats["died_old_age"] + stats["died_neglect"] - died_before, sold - sold_before,
            sim.state.goods["Eggs"].price_history_ticks[-1], statistics.mean(healths) if healths else 0.0, owner.money))
        laid_before = stats["eggs_laid"]
        died_before = stats["died_old_age"] + stats["died_neglect"]
        sold_before = sold
        healths = []
    return result


def report(results: Sequence[Result]) -> str:
    lines = []
    for result in results:
        lines.append(f"\n{result.strategy.name}  (invested {result.invested:.0f})")
        lines.append("  year  hens  roost  chicks  eggs/day  died  units  price  health   profit")
        for row in result.rows:
            lines.append(f"  {row.year:>4}  {row.hens:>4}  {row.roosters:>5}  {row.chicks:>6}  {row.eggs_a_day:>8.1f}"
                         f"  {row.died:>4}  {row.units_sold:>5}  {row.egg_price:>5.2f}  {row.health:>6.2f}"
                         f"  {row.money - START_MONEY:>7.0f}")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--years", type=int, default=6)
    parser.add_argument("--seeds", type=int, nargs="+", default=[1])
    parser.add_argument("--only", nargs="*", help="strategy names to play")
    args = parser.parse_args(argv)
    chosen = [s for s in STRATEGIES if not args.only or s.name in args.only]
    for seed in args.seeds:
        print(f"=== seed {seed} ===")
        print(report([play(strategy, seed, args.years) for strategy in chosen]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
