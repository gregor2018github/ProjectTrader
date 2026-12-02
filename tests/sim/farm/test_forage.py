"""Starving birds pick worms off their pen's grass (Ground.forage, Farm._forage): only the starving, only up to
``needs.forage_fills_to`` of the belly, less the more worn the grass and none from bare earth, and by chance
which of the starving get them when there are too few."""
import datetime

import pytest

from src.sim.farm.ground import Ground, GroundConfig

from .conftest import add_birds, make_config, penned_farm, troughs_of

HOUR = datetime.timedelta(hours=1)
DAY = datetime.timedelta(days=1)


@pytest.fixture
def config():
    return make_config(**{"needs.forage_fills_to": 0.5, "ground.forage_per_day": 0.05})


def _hungry_farm(config, owner, hens):
    """A pen of `hens` with water but no food, every bird's belly just emptied."""
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=hens)
    farm.pour_water(troughs_of(farm)[0], config.troughs.water_litres)
    for bird in farm.placed_birds():
        bird.food = 0.0
    return farm


def test_the_grass_gives_worms_by_how_much_of_it_is_left():
    ground = Ground(GroundConfig(1.25, 0.18, 0.3, 0.06, 0.24))
    tiles = [(0, 0), (1, 0)]
    assert ground.forage(tiles) == pytest.approx(2 * 0.24 / 24)
    ground.wear[(0, 0)] = 0.5
    ground.wear[(1, 0)] = 1.0                                   # bare: nothing
    assert ground.forage(tiles) == pytest.approx(0.5 * 0.24 / 24)


def test_a_starving_hen_lives_on_worms_but_never_past_half_full(config, owner):
    farm = _hungry_farm(config, owner, hens=1)
    hen = farm.placed_birds()[0]
    for _ in range(24 * 10):
        farm.update(farm.clock + HOUR, owner)
        assert hen.food <= 0.5 * config.needs.food_belly + 1e-9
    assert hen.id in farm.birds and hen.hunger_hours == 0 and hen.health == 1.0


def test_a_fed_flock_leaves_the_worms_alone(config, owner):
    farm = _hungry_farm(config, owner, hens=1)
    farm.fill_food(troughs_of(farm)[1], "Wheat", owner)
    hen = farm.placed_birds()[0]
    fed = []
    for _ in range(12):
        farm.update(farm.clock + HOUR, owner)
        fed.append(hen.food)
    # Fed from the trough to the brim, never held at half by worms
    assert fed[-1] == pytest.approx(config.needs.food_belly)


def test_too_many_starving_birds_share_the_worms_by_chance_and_some_go_without(config, owner):
    farm = _hungry_farm(config, owner, hens=12)
    birds = farm.placed_birds()
    farm.update(farm.clock + HOUR, owner)
    fed = [b for b in birds if b.food > 1e-9]
    supply = farm.ground.forage(farm.layout.pens().pens()[0].tiles)
    assert 0 < len(fed) < len(birds)                            # some got worms, the rest are still starving
    lucky = set()
    for _ in range(24):
        farm.update(farm.clock + HOUR, owner)
        lucky |= {b.id for b in birds if b.food > 1e-9}
    assert len(lucky) > len(fed)                                # a different few each hour
    assert supply > 0


def test_bare_ground_feeds_nobody(config, owner):
    farm = _hungry_farm(config, owner, hens=1)
    for tile in farm.layout.pens().pens()[0].tiles:
        farm.ground.wear[tile] = 1.0
    hen = farm.placed_birds()[0]
    farm.update(farm.clock + HOUR, owner)
    assert hen.food == 0 and hen.hunger_hours > 0


def test_without_worms_she_starves(owner):
    config = make_config(**{"ground.forage_per_day": 0})
    farm = _hungry_farm(config, owner, hens=1)
    farm.update(farm.clock + 10 * DAY, owner)
    assert not farm.birds
