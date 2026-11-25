"""The farm's save block: everything comes back, constructions in progress and eggs with their timers too."""
import datetime
import json

from src.sim.farm.farm import Farm

from .conftest import START, add_birds, fence_rect, make_config, penned_farm, stock_troughs

DAY = datetime.timedelta(days=1)


def _busy_farm(owner):
    config = make_config(**{"eggs.broody_per_day": {"Spring": 1, "Summer": 1, "Autumn": 1, "Winter": 1}})
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=5, roosters=1)
    stock_troughs(farm, owner, "Meat")
    farm.deposit_feed("Wheat", 10, owner)
    farm.hire_herder(owner, farm.clock)
    farm.update(farm.clock + 4 * DAY, owner)
    farm.buy_bird("hen", owner, farm.clock)                 # one in the crate
    farm.buy_plot((2, 0), owner)
    farm.build("fence", (9, 1), owner, farm.clock, "v")     # still being built
    farm.basket.laid.append(farm.clock)
    farm.buckets = 1
    return config, farm


def test_a_saved_farm_comes_back_the_same(owner):
    config, farm = _busy_farm(owner)
    data = json.loads(json.dumps(farm.to_dict()))
    loaded = Farm.from_dict(data, config, farm.seed, farm.clock)
    assert loaded.to_dict() == farm.to_dict()
    unfinished = [s for s in loaded.layout.structures.values() if not s.built]
    assert unfinished and unfinished[0].ready > loaded.clock
    assert any(e.brooded and e.father_genome is not None for e in loaded.eggs)
    assert loaded.herder is not None and loaded.crate


def test_a_loaded_farm_plays_on_as_the_saved_one_would(owner):
    config, farm = _busy_farm(owner)
    loaded = Farm.from_dict(json.loads(json.dumps(farm.to_dict())), config, farm.seed, farm.clock)
    other_owner = type(owner)(owner.money, dict(owner.goods))
    farm.update(farm.clock + 25 * DAY, owner)
    loaded.update(loaded.clock + 25 * DAY, other_owner)
    assert loaded.to_dict() == farm.to_dict()
    assert farm.stats["chicks_hatched"] > 0


def test_a_save_without_a_farm_or_a_broken_one_starts_with_none(config):
    assert Farm.from_dict(None, config, 1, START).land.owned == set()
    assert Farm.from_dict({"land": "nonsense", "birds": [{"id": "x"}]}, config, 1, START).birds == {}
