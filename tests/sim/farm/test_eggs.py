"""Eggs: spoiling in the pen and the basket, collecting into the stock, brooding and hatching."""
import datetime

import pytest

from src.sim.farm.eggs import Basket, Egg
from src.sim.farm.farm import Farm
from src.sim.farm.owner import Purse

from .conftest import START, add_birds, make_config, penned_farm, stock_troughs

DAY = datetime.timedelta(days=1)


def _pen(farm):
    return farm.layout.pens().pens()[0]


def test_eggs_left_in_the_pen_spoil(config, owner):
    farm = penned_farm(config, owner)
    farm.eggs.append(Egg(farm.clock, (3, 5), 99))
    farm.update(farm.clock + (config.eggs.spoil_days - 1) * DAY, owner)
    assert len(farm.eggs) == 1 and 0 < farm.eggs[0].freshness(farm.clock, config) < 0.5
    farm.update(farm.clock + 2 * DAY, owner)
    assert farm.eggs == [] and farm.stats["eggs_spoiled"] == 1


def test_loose_eggs_in_the_basket_spoil_too():
    config = make_config()
    basket = Basket([START, START + 3 * DAY])
    assert basket.spoil(START + config.eggs.basket_spoil_days * DAY, config) == 1
    assert len(basket) == 1


def test_collecting_packs_whole_dozens_into_the_stock(config, owner):
    farm = penned_farm(config, owner)
    for i in range(30):
        farm.eggs.append(Egg(farm.clock, (3, 5), 1))
    result = farm.collect_eggs(_pen(farm), owner)
    assert result.ok and owner.goods["Eggs"] == 2 and len(farm.basket) == 6
    assert farm.stats["units_to_owner"] == 2 and not farm.eggs
    assert "no eggs" in farm.collect_eggs(_pen(farm), owner).message.lower() or len(farm.basket) == 6


def test_collecting_without_room_keeps_the_eggs_in_the_basket(config, owner):
    farm = penned_farm(config, owner)
    for _ in range(24):
        farm.eggs.append(Egg(farm.clock, (3, 5), 1))

    class Full(type(owner)):
        def receive_goods(self, good, units):
            return False
    full = Full(100)
    farm.collect_eggs(_pen(farm), full)
    assert len(farm.basket) == 24 and full.goods.get("Eggs") is None


def test_the_nest_holds_so_many_eggs_a_bird(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=2)
    stock_troughs(farm, owner)
    farm.update(farm.clock + 6 * DAY, owner)
    lying = [e for e in farm.eggs if not e.brooded]
    assert len(lying) <= config.eggs.nest_cap_per_bird * 2
    assert farm.stats["eggs_lost"] > 0


def test_without_a_rooster_no_egg_is_fertile_and_nothing_hatches(owner):
    config = make_config(**{"eggs.broody_per_day": {"Spring": 1, "Summer": 1, "Autumn": 1, "Winter": 1}})
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=4)
    stock_troughs(farm, owner)
    for _ in range(30):
        farm.update(farm.clock + DAY, owner)
        for tid in sorted(farm.troughs):
            farm.pour_water(tid, farm.config.troughs.water_litres) if farm.troughs[tid].kind in (None, "water") else farm.fill_food(tid, "Wheat", owner)
    assert farm.stats["eggs_laid"] > 30
    assert not any(e.fertile for e in farm.eggs)
    assert farm.stats["chicks_hatched"] == 0 and len(farm.birds) == 4


def _breeding_farm(owner, **changes):
    config = make_config(**{"eggs.broody_per_day": {"Spring": 1, "Summer": 1, "Autumn": 1, "Winter": 1},
                            **changes})
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=4, roosters=1)
    return config, farm


def _keep_fed(farm, owner, days):
    for _ in range(days):
        for tid in sorted(farm.troughs):
            if farm.troughs[tid].kind in (None, "water"):
                farm.pour_water(tid, farm.config.troughs.water_litres)
            else:
                farm.fill_food(tid, "Wheat", owner)
        farm.update(farm.clock + DAY, owner)


def test_with_a_rooster_fertile_eggs_are_brooded_and_hatch_after_three_weeks(owner):
    config, farm = _breeding_farm(owner)
    stock_troughs(farm, owner)
    _keep_fed(farm, owner, 3)
    brooded = [e for e in farm.eggs if e.brooded]
    assert brooded and all(e.fertile for e in brooded)
    sitter = farm.birds[brooded[0].brooder]
    assert sitter.is_brooding(farm.clock)
    assert "sitting" in farm.catch(sitter.id).message
    assert farm.stats["chicks_hatched"] == 0
    _keep_fed(farm, owner, int(config.eggs.hatch_days))
    assert farm.stats["chicks_hatched"] > 0
    chick = max(farm.birds.values(), key=lambda b: b.id)
    assert chick.age_days(farm.clock) < 3 and chick.generation == 1
    assert chick.mother is not None and chick.father is not None
    assert any(e.kind == "hatched" for e in farm.drain_events())


def test_a_brooded_egg_does_not_spoil(owner):
    config, farm = _breeding_farm(owner)
    stock_troughs(farm, owner)
    _keep_fed(farm, owner, int(config.eggs.spoil_days) + 3)
    assert any(e.brooded and farm.clock - e.laid > config.eggs.spoil_days * DAY for e in farm.eggs)


def test_hens_do_not_brood_when_the_pen_is_full(owner):
    config, farm = _breeding_farm(owner)
    farm.layout.remove(next(s.id for s in farm.layout.structures.values() if s.kind == "coop_medium"))
    assert farm.build("coop_small", (1, 1), owner, farm.clock).ok
    add_birds(farm, owner, hens=3)                 # 8 birds, 8 places
    farm.update(farm.clock + 2 * DAY, owner)
    stock_troughs(farm, owner)
    _keep_fed(farm, owner, 6)
    assert not any(e.brooded for e in farm.eggs)


def test_chicks_hatching_into_a_full_pen_sleep_out(owner):
    config, farm = _breeding_farm(owner)
    stock_troughs(farm, owner)
    _keep_fed(farm, owner, 3)
    # Now crowd the pen: the eggs already under hens still hatch, the chicks sleep out
    add_birds(farm, owner, hens=0)
    coop = next(s for s in farm.layout.structures.values() if s.kind == "coop_medium")
    farm.layout.remove(coop.id)
    _keep_fed(farm, owner, int(config.eggs.hatch_days) + 1)
    assert farm.stats["chicks_hatched"] > 0
    assert all(b.outside for b in farm.placed_birds())


def test_the_same_seed_breeds_the_same_flock(owner):
    def run(seed):
        config, farm = _breeding_farm(owner)
        farm.seed = seed
        stock_troughs(farm, owner)
        _keep_fed(farm, owner, 30)
        return [(b.sex, b.genome.look["colour"], round(b.genome.stat("laying"), 6)) for b in farm.birds.values()]
    assert run(5) == run(5)


def test_a_laid_egg_lies_at_a_spot_of_its_pen_off_the_buildings(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=6)
    stock_troughs(farm, owner)
    farm.update(farm.clock + 3 * DAY, owner)
    lying = farm.lying_eggs()
    assert lying
    pen = _pen(farm)
    occupied = farm.layout.occupied()
    for egg in lying:
        tile = (int(egg.spot[0]), int(egg.spot[1]))
        assert tile in pen.tiles and tile not in occupied
        assert 0.2 < egg.spot[0] - tile[0] < 0.8 and 0.2 < egg.spot[1] - tile[1] < 0.8


def test_an_egg_saved_without_a_spot_gets_the_same_one_every_time(config, owner):
    farm = penned_farm(config, owner)
    egg = Egg(farm.clock, (3, 5), 7)
    farm.eggs.append(egg)
    first = farm.lying_eggs()[0].spot
    again = Farm.from_dict(farm.to_dict(), config, farm.seed, farm.clock)
    assert again.eggs[0].spot == pytest.approx(first, abs=1e-3)
    egg.spot = None
    assert farm.lying_eggs()[0].spot == first


def test_picking_eggs_up_puts_them_loose_in_the_basket_and_packs_a_dozen(config, owner):
    farm = penned_farm(config, owner)
    for _ in range(14):
        farm.eggs.append(Egg(farm.clock, (3, 5), 1))
    lying = farm.lying_eggs()
    assert farm.pick_up_eggs(lying[:5], owner) == (5, 0)
    assert len(farm.basket) == 5 and len(farm.eggs) == 9 and owner.goods.get("Eggs") is None
    assert farm.pick_up_eggs(lying[:5], owner) == (0, 0)                     # already picked up
    assert farm.pick_up_eggs(lying[5:], owner) == (9, 1)
    assert owner.goods["Eggs"] == 1 and len(farm.basket) == 2 and not farm.eggs
    assert farm.stats["eggs_collected"] == 14


def test_an_egg_a_hen_sits_on_cannot_be_picked_up(config, owner):
    farm = penned_farm(config, owner)
    egg = Egg(farm.clock, (3, 5), 1, brooder=5, brood_start=farm.clock)
    farm.eggs.append(egg)
    assert farm.lying_eggs() == [] and farm.pick_up_eggs([egg], owner) == (0, 0)


def test_packing_tells_an_owner_keeping_the_loose_eggs_how_many_are_left_first(config):
    farm = Farm(config, 1, START)
    told = []

    class Hands(Purse):
        def set_loose_eggs(self, count):
            told.append(count)

    hands = Hands(0)
    farm.basket.laid = [START] * 13
    assert farm.pack_basket(hands) == 1
    assert told == [1, 1] and hands.goods["Eggs"] == 1
