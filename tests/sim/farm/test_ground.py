"""The pens' ground wearing under the birds and growing back (src/sim/farm/ground.py)."""
import datetime

import pytest

from src.sim.farm.config import FarmConfigError
from src.sim.farm.farm import Farm
from src.sim.farm.ground import Ground, GroundConfig, target_wear

from .conftest import add_birds, make_config, penned_farm

DAY = datetime.timedelta(days=1)
#: Pinned for these tests: bare at 1 bird a tile, trodden 0.2, wearing 0.5 a day, growing back 0.1
CONFIG = GroundConfig(bare_birds_per_tile=1.0, trodden_floor=0.2, wear_per_day=0.5, regrow_per_day=0.1)


def test_the_target_follows_the_crowding_with_a_floor_while_any_bird_is_in():
    assert target_wear(0, 64, CONFIG) == 0.0
    assert target_wear(1, 64, CONFIG) == 0.2
    assert target_wear(32, 64, CONFIG) == pytest.approx(0.5)
    assert target_wear(64, 64, CONFIG) == 1.0
    assert target_wear(200, 64, CONFIG) == 1.0


def test_it_wears_fast_and_grows_back_slowly():
    ground = Ground(CONFIG)
    pen = [(0, 0), (1, 0)]
    for _ in range(24):
        ground.hour([(pen, 2)])
    assert ground.at((0, 0)) == pytest.approx(0.5)
    for _ in range(24):
        ground.hour([(pen, 2)])
    assert ground.at((0, 0)) == pytest.approx(1.0)
    for _ in range(24):
        ground.hour([(pen, 0)])
    assert ground.at((0, 0)) == pytest.approx(0.9)


def test_a_tile_out_of_any_pen_grows_back_and_is_forgotten():
    ground = Ground(CONFIG)
    ground.wear[(5, 5)] = 0.05
    for _ in range(24):
        ground.hour([])
    assert (5, 5) not in ground.wear


def test_the_save_keeps_the_wear():
    ground = Ground(CONFIG)
    ground.wear = {(1, 2): 0.333333, (3, 4): 1.0}
    again = Ground(CONFIG)
    again.load(ground.to_list())
    assert again.wear == {(1, 2): pytest.approx(0.3333, abs=1e-4), (3, 4): 1.0}
    again.load(None)
    assert again.wear == {}


def test_a_crowded_pen_wears_bare_a_roomy_one_only_trodden(owner):
    config = make_config(**{"ground.wear_per_day": 2.0})   # bare within a day, before the unfed birds weaken
    roomy = penned_farm(config, owner)
    add_birds(roomy, owner, hens=4)
    crowded = penned_farm(config, owner)
    add_birds(crowded, owner, hens=90)
    for farm in (roomy, crowded):
        farm.update(farm.clock + DAY, owner)
    tiles = roomy.layout.pens().pens()[0].tiles
    assert roomy.ground.mean(tiles) == pytest.approx(config.ground.trodden_floor, abs=0.01)
    assert crowded.ground.mean(tiles) == pytest.approx(1.0)
    again = Farm.from_dict(crowded.to_dict(), config, 1, crowded.clock)
    assert again.ground.mean(tiles) == pytest.approx(1.0, abs=1e-3)


def test_a_save_without_ground_has_none_worn(owner):
    farm = penned_farm(make_config(), owner)
    data = farm.to_dict()
    data.pop("ground")
    assert Farm.from_dict(data, farm.config, 1, farm.clock).ground.wear == {}


def test_the_data_files_ground_is_checked():
    with pytest.raises(FarmConfigError):
        make_config(**{"ground.trodden_floor": 1.5})
