"""The flock: buying and releasing, feeding and nutrition, laying by season and age, neglect, overcrowding, ageing."""
import datetime

import pytest

from src.sim.farm.birds import NOT_LAYING, WEAKENING, HUNGRY, THIRSTY, FINE, Bird
from src.sim.farm.farm import Farm
from src.sim.farm.owner import Purse
from src.sim.farm.traits import Genome

from .conftest import START, add_birds, make_config, penned_farm, stock_troughs, troughs_of

DAY = datetime.timedelta(days=1)


def _run(farm, owner, days):
    farm.update(farm.clock + days * DAY, owner)


def _neutral(config):
    return Genome({"head": "A", "tail": "fan", "colour": "buff"}, {name: 1.0 for name in config.traits})


# -- buying, carrying, releasing --------------------------------------------------------

def test_birds_go_into_the_crate_and_out_only_into_a_pen(config, owner):
    farm = penned_farm(config, owner)
    money = owner.money
    assert farm.buy_bird("hen", owner, farm.clock).ok and farm.buy_bird("rooster", owner, farm.clock).ok
    assert owner.money == money - config.birds.hen_price - config.birds.rooster_price
    assert len(farm.carried()) == 2 and not farm.placed_birds()
    assert "own pens" in farm.release((20, 20), farm.clock).message      # not the player's land
    assert farm.release((3, 5), farm.clock).ok
    assert len(farm.placed_birds()) == 2 and not farm.crate


def test_the_crate_holds_so_many_and_money_runs_out(config):
    farm = Farm(config, 1, START)
    owner = Purse(config.birds.hen_price * (config.birds.crate_size + 1))
    for _ in range(config.birds.crate_size):
        assert farm.buy_bird("hen", owner, START).ok
    assert "crate" in farm.buy_bird("hen", owner, START).message
    poor = Purse(0)
    assert not Farm(config, 1, START).buy_bird("rooster", poor, START).ok


def test_catching_and_selling_back(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, roosters=1)
    rooster = farm.placed_birds()[0]
    assert farm.catch(rooster.id).ok
    money = owner.money
    assert farm.sell_bird(rooster.id, owner, farm.clock).ok
    assert owner.money > money and not farm.birds
    assert farm.stats["birds_sold"] == 1


# -- feeding and nutrition ------------------------------------------------------------

def test_the_flock_eats_a_ration_a_day_each(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=4)
    stock_troughs(farm, owner)
    water, food = (farm.troughs[t] for t in troughs_of(farm))
    before = food.rations
    _run(farm, owner, 2)
    assert before - food.rations == pytest.approx(4 * 2 * config.needs.per_day, rel=0.05)
    assert all(b.neglect(config) == FINE for b in farm.placed_birds())


def test_filling_a_trough_takes_whole_units_from_stock(config, owner):
    farm = penned_farm(config, owner)
    trough = troughs_of(farm)[1]
    wheat = owner.goods["Wheat"]
    assert farm.fill_food(trough, "Wheat", owner).ok
    assert wheat - owner.goods["Wheat"] == 2                  # 160 rations: two units of 80
    assert farm.troughs[trough].rations == config.troughs.food_rations
    assert "full" in farm.fill_food(trough, "Wheat", owner).message
    assert "something else" in farm.fill_food(trough, "Meat", owner).message
    assert "do not eat" in farm.fill_food(trough, "Wine", owner).message
    assert farm.tip_out(trough).ok and farm.fill_food(trough, "Meat", owner).ok


def test_water_is_drawn_from_the_barrel_and_poured_by_the_litre(config, owner):
    farm = penned_farm(config, owner)
    barrel = farm.layout.of_kind("water_barrel")[0].id
    trough = troughs_of(farm)[0]
    full = config.structure("water_barrel").litres
    assert farm.barrels[barrel] == full                                  # a new barrel stands full
    assert "Fill your bucket" in farm.pour_water(trough, 0).message
    drawn = farm.draw_water(barrel, 10)
    assert drawn.ok and drawn.amount == 10 and farm.barrels[barrel] == full - 10
    litres = config.troughs.water_litres
    poured = farm.pour_water(trough, 10)                                 # a bucket fills half of it
    assert poured.ok and poured.amount == 10
    assert farm.troughs[trough].rations == pytest.approx(config.troughs.water_rations * 10 / litres)
    assert farm.trough_water_room(trough) == pytest.approx(litres - 10)
    assert farm.pour_water(trough, 25).amount == pytest.approx(litres - 10)   # only what fits goes in
    assert "full" in farm.pour_water(trough, 10).message
    assert farm.fill_barrel(barrel, 10).amount == 10 and farm.barrels[barrel] == full
    assert "full" in farm.fill_barrel(barrel, 10).message
    farm.barrels[barrel] = 4
    assert farm.draw_water(barrel, 10).amount == 4                       # what is left of it
    assert "empty" in farm.draw_water(barrel, 10).message
    well = farm.layout.add("well", (0, 0), "")
    well.built = True
    assert farm.draw_water(well.id, 10).amount == 10                     # a well never runs dry


def test_good_food_lays_more_and_herbs_heal(config, owner):
    rates = {}
    for food in ("Wheat", "Meat", "Bread"):
        farm = penned_farm(config, owner)
        add_birds(farm, owner, hens=4)
        stock_troughs(farm, owner, food)
        _run(farm, owner, 3)
        rates[food] = farm.pen_summary(farm.layout.pens().pens()[0], farm.clock)["laying_per_day"]
    assert rates["Meat"] > rates["Wheat"] > rates["Bread"]
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=2)
    stock_troughs(farm, owner, "Herbs")
    for bird in farm.placed_birds():
        bird.health = 0.5
    _run(farm, owner, 2)
    healed_herbs = farm.placed_birds()[0].health
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=2)
    stock_troughs(farm, owner, "Wheat")
    for bird in farm.placed_birds():
        bird.health = 0.5
    _run(farm, owner, 2)
    assert healed_herbs > farm.placed_birds()[0].health > 0.5


# -- laying ----------------------------------------------------------------------------

def _hen(config, age_days, now=START):
    return Bird(1, "hen", _neutral(config), now - datetime.timedelta(days=age_days), tile=(1, 1), mood=1.0)


@pytest.mark.parametrize("season, day", [("Spring", 0), ("Summer", 7), ("Autumn", 14), ("Winter", 21)])
def test_a_grown_hen_lays_by_the_season(config, season, day):
    now = START + datetime.timedelta(days=day)
    hen = _hen(config, 30, now)
    assert hen.laying_rate(now, season, config) == pytest.approx(config.laying.per_day[season]
                                                                 * config.laying.mood_factor(1.0))


@pytest.mark.parametrize("mood, factor", [(0.0, 0.0), (0.29, 0.0), (0.5, 0.8), (0.7, 1.0), (0.85, 1.4), (1.0, 2.5)])
def test_a_miserable_hen_lays_nothing_and_a_delighted_one_far_more(config, mood, factor):
    hen = _hen(config, 30)
    hen.mood = mood
    assert config.laying.mood_factor(mood) == pytest.approx(factor)
    assert hen.laying_rate(START, "Spring", config) == pytest.approx(config.laying.per_day["Spring"] * factor)


def test_about_an_egg_every_one_or_two_days_and_fewer_in_winter(config):
    per_day = config.laying.per_day
    assert 0.5 <= sum(per_day.values()) / 4 <= 1.0
    assert per_day["Winter"] == min(per_day.values())


def test_laying_by_age(config):
    birds = config.birds
    assert _hen(config, birds.laying_from_days - 1).age_laying(START, config) == 0.0
    assert _hen(config, birds.laying_from_days + 1).age_laying(START, config) == birds.young_laying
    assert _hen(config, birds.adult_days + 1).age_laying(START, config) == 1.0
    old = _hen(config, birds.lifespan_days * 0.95)
    assert birds.old_laying_floor < old.age_laying(START, config) < 1.0
    assert _hen(config, birds.lifespan_days * 0.95).stage(START, config) == "Old"


def test_roosters_and_brooding_hens_lay_nothing(config):
    rooster = _hen(config, 30)
    rooster.sex = "rooster"
    assert rooster.laying_rate(START, "Spring", config) == 0
    hen = _hen(config, 30)
    hen.brooding_until = START + DAY
    assert hen.laying_rate(START, "Spring", config) == 0


def test_a_fed_flock_lays_its_eggs_into_the_pen(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=5)
    stock_troughs(farm, owner)
    _run(farm, owner, 4)
    assert 10 <= farm.stats["eggs_laid"] <= 22          # ~0.9 a day each in Spring
    assert farm.stats["eggs_laid"] == len(farm.eggs) + farm.stats["eggs_lost"]


# -- neglect -----------------------------------------------------------------------------

def test_neglect_goes_by_stages_to_death(config, owner):
    """No food and no water: thirsty, then too thirsty to lay, then weakening, and dead within a few days."""
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=1)
    hen = farm.placed_birds()[0]
    seen = []
    for _ in range(24 * 6):
        farm.update(farm.clock + datetime.timedelta(hours=1), owner)
        if hen.id not in farm.birds:
            break
        stage = hen.neglect(config)
        if not seen or seen[-1] != stage:
            seen.append(stage)
    assert seen[0] == FINE and THIRSTY in seen and seen[-1] == WEAKENING
    assert seen.index(NOT_LAYING) < seen.index(WEAKENING)
    assert hen.id not in farm.birds and farm.stats["died_neglect"] == 1
    died = farm.clock - START - datetime.timedelta(days=3)
    assert datetime.timedelta(days=1.5) < died < datetime.timedelta(days=5)


def test_hungry_with_water_lasts_longer_than_thirsty(owner):
    config = make_config(**{"ground.forage_per_day": 0})        # no worms in the grass to live on
    def days_to_die(water: bool):
        farm = penned_farm(config, owner)
        add_birds(farm, owner, hens=1)
        if water:
            farm.pour_water(troughs_of(farm)[0], farm.config.troughs.water_litres)
        start = farm.clock
        while farm.birds and farm.clock - start < datetime.timedelta(days=20):
            farm.update(farm.clock + datetime.timedelta(hours=1), owner)
        return (farm.clock - start).total_seconds() / 86400
    assert days_to_die(water=True) > days_to_die(water=False) + 1
    assert days_to_die(water=True) < 7


def test_a_starving_hen_stops_laying_before_she_weakens(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=1)
    hen = farm.placed_birds()[0]
    hen.hunger_hours = config.needs.laying_stops_hours
    hen.food = 0
    assert hen.neglect(config) == NOT_LAYING and hen.laying_rate(farm.clock, "Spring", config) == 0
    assert hen.health == 1.0


def test_hardy_birds_weaken_slower(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=2)
    weak, hardy = farm.placed_birds()
    weak.genome.stats["hardiness"], hardy.genome.stats["hardiness"] = 0.7, 1.4
    _run(farm, owner, 2)
    assert hardy.health > weak.health


# -- overcrowding ------------------------------------------------------------------------

def test_birds_beyond_the_coops_places_sleep_out_and_lay_less(config, owner):
    farm = penned_farm(config, owner, coop="coop_small")       # 8 places
    add_birds(farm, owner, hens=10)
    stock_troughs(farm, owner)
    _run(farm, owner, 1)
    out = [b for b in farm.placed_birds() if b.outside]
    assert len(out) == 2
    inside = next(b for b in farm.placed_birds() if not b.outside)
    season = "Spring"
    assert out[0].laying_rate(farm.clock, season, config) < inside.laying_rate(farm.clock, season, config) * 0.9


def test_no_coop_means_every_bird_sleeps_out(config, owner):
    farm = penned_farm(config, owner, coop=None)
    add_birds(farm, owner, hens=2)
    _run(farm, owner, 1)
    assert all(b.outside for b in farm.placed_birds())


# -- ageing ------------------------------------------------------------------------------

def test_birds_die_of_old_age(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=1)
    hen = farm.placed_birds()[0]
    hen.hatched = farm.clock - datetime.timedelta(days=hen.lifespan_days(config) - 0.5)
    stock_troughs(farm, owner)
    _run(farm, owner, 2)
    assert hen.id not in farm.birds and farm.stats["died_old_age"] == 1
    assert any(e.kind == "died" and "old age" in e.message for e in farm.drain_events())


def test_longevity_sets_the_lifespan(config):
    long_lived, short_lived = _hen(config, 0), _hen(config, 0)
    long_lived.genome.stats["longevity"], short_lived.genome.stats["longevity"] = 1.3, 0.7
    assert long_lived.lifespan_days(config) == pytest.approx(config.birds.lifespan_days * 1.3)
    assert short_lived.dies_of_age(config) < long_lived.dies_of_age(config)


def test_a_bird_carried_too_long_goes_thirsty_and_dies(config, owner):
    """The crate has no troughs: a bird left in it weakens like a neglected one, then dies."""
    farm = penned_farm(config, owner)
    farm.buy_bird("hen", owner, farm.clock)
    hen = farm.carried()[0]
    farm.update(farm.clock + datetime.timedelta(hours=14), owner)
    assert hen.neglect(config) != FINE and hen.health == 1.0      # thirsty, not yet weakening
    _run(farm, owner, 5)
    assert hen.id not in farm.birds and not farm.crate and farm.stats["died_neglect"] == 1


def test_a_bird_let_out_soon_after_buying_is_none_the_worse(config, owner):
    farm = penned_farm(config, owner)
    stock_troughs(farm, owner)
    farm.buy_bird("hen", owner, farm.clock)
    farm.update(farm.clock + datetime.timedelta(hours=3), owner)
    farm.release((3, 5), farm.clock)
    _run(farm, owner, 1)
    assert farm.placed_birds()[0].neglect(config) == FINE and farm.placed_birds()[0].health == 1.0
