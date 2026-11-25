"""The hired herder: his wage, his rounds over the troughs and the eggs, the feed bin, leaving unpaid."""
import datetime

from src.sim.farm.owner import Purse

from .conftest import add_birds, penned_farm, troughs_of

DAY = datetime.timedelta(days=1)


def test_a_herder_keeps_the_flock_fed_and_watered_from_the_bin(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=6)
    assert farm.deposit_feed("Wheat", 20, owner).ok
    assert farm.hire_herder(owner, farm.clock).ok
    farm.update(farm.clock + 10 * DAY, owner)
    kinds = {farm.troughs[t].kind for t in troughs_of(farm)}
    assert kinds == {"water", "Wheat"}
    assert all(b.health > 0.95 for b in farm.placed_birds())
    assert farm.feed_bin["Wheat"] < 20
    assert farm.herder.days_worked >= 9


def test_he_sells_the_eggs_by_the_dozen(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=8)
    farm.deposit_feed("Wheat", 20, owner)
    farm.hire_herder(owner, farm.clock)
    farm.update(farm.clock + 6 * DAY, owner)
    units = farm.take_for_sale()
    assert units >= 2 and farm.stats["units_sold"] == units
    assert len(farm.basket) < config.laying.eggs_per_unit
    assert farm.take_for_sale() == 0


def test_he_says_when_the_bin_is_empty(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=4)
    farm.hire_herder(owner, farm.clock)
    farm.update(farm.clock + 1 * DAY, owner)
    said = [e for e in farm.drain_events() if e.kind == "herder_says"]
    assert said and all("no feed" in e.message for e in said)
    assert len({e.at.date() for e in said}) == len(said)          # once a day at most
    assert farm.troughs[troughs_of(farm)[0]].kind == "water"


def test_he_is_paid_daily_and_leaves_when_he_cannot_be(config, owner):
    farm = penned_farm(config, owner)
    purse = Purse(config.herder.wage_per_day * 2.5)
    assert farm.hire_herder(purse, farm.clock).ok
    assert not farm.hire_herder(purse, farm.clock).ok
    farm.update(farm.clock + 4 * DAY, purse)
    assert farm.herder is None
    assert any(e.kind == "herder_left" for e in farm.drain_events())
    assert farm.books["Herder's Wage"] == -2 * config.herder.wage_per_day


def test_the_bin_takes_only_food_and_only_so_much(config, owner):
    farm = penned_farm(config, owner)
    assert not farm.deposit_feed("Wood", 5, owner).ok
    owner.goods["Wheat"] = 500
    assert farm.deposit_feed("Wheat", 500, owner).ok
    assert sum(farm.feed_bin.values()) == config.herder.feed_bin_units
    assert "full" in farm.deposit_feed("Meat", 1, owner).message
