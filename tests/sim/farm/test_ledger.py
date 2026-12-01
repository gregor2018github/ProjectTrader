"""The farm's ledger (ledger.py): every booking in its season, the sums the player reads, the save."""
import datetime

import pytest

from src.sim.calendar import DAYS_PER_SEASON
from src.sim.farm.farm import Farm
from src.sim.farm.ledger import (
    BIRDS, BIRDS_SOLD, BUILDING, EGG_SALES, LAND, WAGES, FarmLedger, SeasonBook, previous_season, season_name,
    season_of, verdict,
)
from src.sim.farm.owner import Purse

from .conftest import START, add_birds, penned_farm, troughs_of

PRICES = {"Wheat": 1.5, "Eggs": 0.8}


@pytest.fixture
def priced():
    return Purse(10_000, {"Wood": 1_000, "Stone": 200, "Wheat": 500}, prices=PRICES)


def test_a_seasons_sums():
    book = SeasonBook(money={EGG_SALES: 6.0, BIRDS_SOLD: 1.0, WAGES: -2.1, BIRDS: -3.0, BUILDING: -10.0, LAND: -4.0},
                      feed_value=1.5, eggs_value=2.4)
    assert book.eggs_income == pytest.approx(8.4)
    assert book.income == pytest.approx(9.4)
    assert book.running_costs == pytest.approx(6.6)                 # feed 1.5 + wages 2.1 + birds 3
    assert book.running_profit == pytest.approx(2.8)
    assert book.outlay == pytest.approx(14.0)
    assert book.profit == pytest.approx(-11.2)


def test_books_add_up_without_changing():
    a = SeasonBook(money={WAGES: -1.0}, counts={"eggs_laid": 3}, feed={"Wheat": 2}, feed_value=3.0)
    b = SeasonBook(money={WAGES: -2.0, EGG_SALES: 1.0}, counts={"eggs_laid": 4}, feed={"Wheat": 1}, eggs_value=1.0)
    both = a.plus(b)
    assert both.money == {WAGES: -3.0, EGG_SALES: 1.0} and both.counts == {"eggs_laid": 7}
    assert both.feed == {"Wheat": 3} and both.feed_value == 3.0 and both.eggs_value == 1.0
    assert a.money == {WAGES: -1.0} and a.feed == {"Wheat": 2}


def test_seasons_follow_the_calendar():
    first = season_of(START)
    assert season_of(START + datetime.timedelta(days=DAYS_PER_SEASON)) == (first[0], first[1] + 1)
    assert previous_season((1501, 0)) == (1500, 3) and previous_season((1500, 2)) == (1500, 1)
    assert season_name((1500, 0)) == "Spring 1500"


def test_the_farm_books_its_money_and_counts_in_their_season(config, priced):
    farm = penned_farm(config, priced)
    built = farm.ledger.season(season_of(farm.clock))
    assert built.money_in(LAND) == pytest.approx(farm.books[LAND])
    assert built.money_in(BUILDING) == pytest.approx(farm.books[BUILDING])
    add_birds(farm, priced, hens=6)
    farm.pour_water(troughs_of(farm)[0], config.troughs.water_litres)
    farm.fill_food(troughs_of(farm)[1], "Wheat", priced)
    here = farm.ledger.season(season_of(farm.clock))
    assert here.money_in(BIRDS) == pytest.approx(-6 * config.birds.hen_price)
    assert here.feed["Wheat"] > 0
    assert here.feed_value == pytest.approx(here.feed["Wheat"] * PRICES["Wheat"])
    # On into the next season: what is laid there is booked there
    nxt = (season_of(farm.clock)[0], season_of(farm.clock)[1] + 1)
    start_of_next = START + datetime.timedelta(days=DAYS_PER_SEASON)
    farm.update(start_of_next + datetime.timedelta(days=2), priced)
    assert farm.ledger.season(nxt).count("eggs_laid") > 0
    whole = farm.ledger.whole()
    assert whole.counts == {k: v for k, v in farm.stats.items() if v}
    assert all(whole.money_in(k) == pytest.approx(v) for k, v in farm.books.items())
    assert farm.ledger.year(nxt[0]).count("eggs_laid") == farm.stats["eggs_laid"]


def test_eggs_handed_over_are_valued_at_the_market(config, priced):
    farm = penned_farm(config, priced)
    add_birds(farm, priced, hens=8)
    farm.pour_water(troughs_of(farm)[0], config.troughs.water_litres)
    farm.fill_food(troughs_of(farm)[1], "Wheat", priced)
    farm.update(farm.clock + datetime.timedelta(days=4), priced)
    region = farm.pen_at((3, 5))
    assert farm.collect_eggs(region, priced).ok
    whole = farm.ledger.whole()
    assert whole.count("units_to_owner") >= 1
    assert whole.eggs_value == pytest.approx(whole.count("units_to_owner") * PRICES["Eggs"])


def test_an_owner_without_prices_values_nothing(config, owner):
    farm = penned_farm(config, owner)
    farm.fill_food(troughs_of(farm)[1], "Wheat", owner)
    assert farm.ledger.whole().feed_value == 0.0 and farm.ledger.whole().feed["Wheat"] > 0


def test_the_ledger_is_saved(config, priced):
    farm = penned_farm(config, priced)
    add_birds(farm, priced, hens=3)
    farm.fill_food(troughs_of(farm)[1], "Wheat", priced)
    loaded = Farm.from_dict(farm.to_dict(), config, 1, farm.clock)
    assert loaded.ledger.to_dict() == farm.ledger.to_dict()
    assert loaded.ledger.earlier is None


def test_an_older_save_keeps_its_books_as_earlier(config, priced):
    farm = penned_farm(config, priced)
    data = farm.to_dict()
    del data["ledger"]
    loaded = Farm.from_dict(data, config, 1, farm.clock)
    assert not loaded.ledger.seasons
    assert loaded.ledger.earlier.money == farm.books
    assert loaded.ledger.whole().money_in(LAND) == pytest.approx(farm.books[LAND])


def test_a_new_farm_has_an_empty_ledger(config):
    farm = Farm(config, 1, START)
    assert farm.ledger.whole().empty and FarmLedger.from_older_save({}, {}).earlier is None


# -- the verdict ----------------------------------------------------------------------------

NOW = (1501, 2)


def _ledger(last_running: float, outlay: float, earlier_running: float = 0.0) -> FarmLedger:
    ledger = FarmLedger()
    ledger.seasons[(1500, 0)] = SeasonBook(money={LAND: -outlay / 2, BUILDING: -outlay / 2,
                                                  EGG_SALES: earlier_running})
    ledger.seasons[previous_season(NOW)] = SeasonBook(money={EGG_SALES: last_running})
    return ledger


def test_verdict_counts_the_seasons_to_pay_back():
    words = verdict(_ledger(5.0, 40.0, earlier_running=10.0), NOW)
    assert words.startswith("Last season the flock brought in 5.0 coins more than it cost to keep.")
    assert "(25.0 coins still to earn back) are paid for in about 5 more seasons." in words


def test_verdict_in_years_when_far_off_and_never_when_losing():
    assert "about 10 more years" in verdict(_ledger(1.0, 40.0), NOW)
    losing = verdict(_ledger(-2.0, 40.0), NOW)
    assert losing.startswith("Last season the flock cost 2.0 coins more to keep than it brought in.")
    assert "never pay for themselves" in losing


def test_verdict_paid_back_and_first_season():
    assert verdict(_ledger(5.0, 10.0, earlier_running=20.0), NOW).endswith(
        "The farm has paid for its land and buildings.")
    young = FarmLedger()
    young.seasons[NOW] = SeasonBook(money={LAND: -4.0})
    assert "first season is not over" in verdict(young, NOW)
    assert verdict(FarmLedger(), NOW) == "Nothing has been booked on your farm yet."
