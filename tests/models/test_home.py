"""A house to live in: its price by the economy (models/home_price.py), its purchase as
property (Depot.buy_home), and resting in it once owned (rest.can_rest_at)."""
from types import SimpleNamespace

import pytest

from src.models import home_price
from src.config.constants import HOME_CHEST_SLOT_SIZE, HOME_CHEST_SLOTS
from src.models.depot import HOMES
from src.models.home_price import HomeQuote, quote
from src.models.institutions.home import Home
from src.models.rest import can_rest_at

# The rule's numbers these tests are written against, pinned so rebalancing does not break them
PINNED = {
    "MATERIALS": {"Wood": 0.6, "Stone": 0.4},
    "PRICE_DAYS": 7,
    "MATERIAL_ELASTICITY": 0.5,
    "GROWTH_DAYS": 28,
    "HOUSING_SENSITIVITY": 2.0,
    "PRICE_FLOOR": 0.75,
    "PRICE_CEILING": 1.35,
    "PRICE_ROUNDING": 5,
}


@pytest.fixture(autouse=True)
def pinned(monkeypatch):
    for name, value in PINNED.items():
        monkeypatch.setattr(home_price, name, value)


def fake_sim(wood: float = 1.0, stone: float = 3.0, people: int = 100, year_ago: int = 100,
             days: int = 40) -> SimpleNamespace:
    """A town whose Wood and Stone have cost these prices every day (outside prices 1 and 3), with
    `people` now and `year_ago` 28 days ago, its books going `days` back."""
    goods = {name: SimpleNamespace(price_history_daily=[price] * 10)
             for name, price in (("Wood", wood), ("Stone", stone))}
    definitions = {"Wood": SimpleNamespace(outside_price=1.0), "Stone": SimpleNamespace(outside_price=3.0)}
    history = [year_ago] * max(0, days - 27) + [people] * min(days, 27)
    population = SimpleNamespace(citizens=people, max_citizens=1000, total_population_history=history)
    return SimpleNamespace(state=SimpleNamespace(goods=goods, population=population), definitions=definitions)


def make_home(tmx_id: int = 760, base: int = 900) -> Home:
    """A Home without a map or picture behind it."""
    home = Home.__new__(Home)
    home.tmx_id, home.buy_price, home.buy_unlock, home.is_owned = tmx_id, base, "buy_buildings", False
    home.name, home.display_name = "House_22", "Farmhouse"
    return home


# -- the price --------------------------------------------------------------

def test_a_usual_economy_leaves_the_base_price():
    assert quote(900, fake_sim()).price == 900


def test_no_simulation_is_the_base_price():
    assert quote(900, None) == HomeQuote(900.0, 1.0, 1.0)


def test_dear_materials_raise_it_by_half_their_move():
    q = quote(900, fake_sim(wood=1.21, stone=3 * 1.21))
    assert q.materials == pytest.approx(1.1)
    assert q.price == 990


def test_only_the_recent_days_count():
    sim = fake_sim()
    sim.state.goods["Wood"].price_history_daily = [100.0] * 5 + [1.0] * 7
    sim.state.goods["Stone"].price_history_daily = [100.0] * 5 + [3.0] * 7
    assert quote(900, sim).materials == pytest.approx(1.0)


def test_a_growing_town_asks_more_and_a_shrinking_one_less():
    q = quote(900, fake_sim(people=105, year_ago=100))
    assert q.growth == pytest.approx(0.05) and q.housing == pytest.approx(1.1)
    assert (q.people_now, q.people_then, q.growth_days) == (105, 100, 28)
    assert quote(900, fake_sim(people=95, year_ago=100)).housing == pytest.approx(0.9)


def test_a_town_of_any_size_is_judged_by_its_growth_not_how_full_it_is():
    q = quote(900, fake_sim(people=300, year_ago=300))
    assert q.housing == pytest.approx(1.0) and q.price == 900   # a town a third full that holds steady


def test_a_young_game_measures_as_far_back_as_its_books_go():
    q = quote(900, fake_sim(people=102, year_ago=100, days=10))
    assert q.growth_days == 10 and q.people_then == 102 and q.housing == pytest.approx(1.0)
    sim = fake_sim()
    sim.state.population.total_population_history = []
    assert quote(900, sim).housing == 1.0 and quote(900, sim).people_then is None


def test_it_stays_within_its_floor_and_ceiling():
    q = quote(1000, fake_sim(wood=100, stone=300))
    assert q.price == 1350 and q.at_ceiling and not q.at_floor
    q = quote(1000, fake_sim(wood=0.01, stone=0.03, people=70, year_ago=100))
    assert q.price == 750 and q.at_floor and q.base * q.unclamped < 750


def test_it_is_rounded_to_whole_steps():
    assert quote(903, fake_sim()).price % 5 == 0


# -- buying it ----------------------------------------------------------------

def test_a_home_bought_is_property_and_a_building(depot, game_state):
    home = make_home()
    depot.money = money = 2000
    wealth = depot.net_wealth([])
    assert depot.buy_home(home, 935, game_state)
    assert home.is_owned and depot.owns_home(760)
    assert depot.money == money - 935
    entry, = depot.properties[HOMES]
    assert {k: entry[k] for k in ("tmx_id", "name", "buy_price")} == {"tmx_id": 760, "name": "Farmhouse",
                                                                    "buy_price": 935.0}
    assert depot.get_property_value() == 935 and depot.get_property_count() == 1
    assert depot.property_expenditures == 935 and depot.land_expenditures == 0
    assert depot.net_wealth([]) == pytest.approx(wealth)             # coin turned into a house
    assert depot.stats.properties_bought == 1
    assert game_state.events[-1][0] == "PROPERTY"
    assert ("spent", 935) in game_state.money_feedback


def test_a_home_is_not_bought_without_the_money_or_twice(depot, game_state):
    home = make_home()
    depot.money = 100
    assert not depot.buy_home(home, 935, game_state)
    assert not home.is_owned and depot.money == 100 and not depot.properties[HOMES]
    depot.money = 5000
    assert depot.buy_home(home, 935, game_state)
    assert not depot.buy_home(home, 935, game_state)
    assert len(depot.home_entries()) == 1 and depot.money == 5000 - 935


def test_a_home_holds_goods_only_in_its_chest(depot, game_state):
    """Its chest is a storage of single slots (tests/models/test_depot_home_chest.py has the rest)."""
    depot.money = 5000
    room = depot.total_capacity()
    depot.buy_home(make_home(), 935, game_state)
    assert depot.total_capacity() == room + HOME_CHEST_SLOTS * HOME_CHEST_SLOT_SIZE


# -- resting in it ------------------------------------------------------------

def test_one_rests_in_a_home_only_once_it_is_owned():
    home = make_home()
    assert not can_rest_at(home, None)
    home.is_owned = True
    assert can_rest_at(home, None)
