"""Building: fences and gates on tile edges, what makes a pen, where buildings may go, costs and time."""
import datetime

import pytest

from src.sim.farm.config import FarmConfigError
from src.sim.farm.farm import Farm
from src.sim.farm.layout import edge_between, tiles_of_edge
from src.sim.farm.owner import Purse

from .conftest import START, fence_rect, make_config


def _farm_with_land(config, owner, plots=((0, 0), (1, 0))):
    farm = Farm(config, 1, START)
    for plot in plots:
        assert farm.buy_plot(plot, owner).ok
    return farm


def _built(farm, owner, days=3):
    farm.update(START + datetime.timedelta(days=days), owner)


def test_edges_lie_between_two_tiles():
    assert edge_between((3, 4), (3, 5)) == (3, 5, "h")
    assert edge_between((3, 4), (2, 4)) == (3, 4, "v")
    assert edge_between((3, 4), (4, 5)) is None
    assert tiles_of_edge((3, 5, "h")) == ((3, 4), (3, 5))


def test_a_closed_fence_with_a_gate_is_a_pen(config, owner):
    farm = _farm_with_land(config, owner)
    fence_rect(farm, owner, 1, 0, 4, 3)
    assert farm.layout.pens(built_only=True).pens() == []          # not standing yet
    _built(farm, owner)
    pens = farm.layout.pens().pens()
    assert len(pens) == 1 and len(pens[0].tiles) == 12
    assert farm.pen_at((2, 1)) is pens[0] and farm.pen_at((6, 1)) is None


def test_a_pen_without_a_gate_is_not_one_and_says_why(config, owner):
    farm = _farm_with_land(config, owner)
    fence_rect(farm, owner, 1, 0, 4, 3, gate=None)
    _built(farm, owner)
    region = farm.layout.pens().by_tile[(2, 1)]
    assert region.closed and not region.is_pen
    assert "no gate" in region.problem()
    assert "no gate" in farm.why_not_release((2, 1)) if farm.crate else True


def test_a_fence_with_a_gap_is_not_closed(config, owner):
    farm = _farm_with_land(config, owner)
    fence_rect(farm, owner, 1, 0, 4, 3)
    bottom = next(s for s in farm.layout.structures.values() if s.edge == (2, 3, "h"))
    farm.demolish(bottom.id, owner)
    _built(farm, owner)
    region = farm.layout.pens().by_tile[(2, 1)]
    assert not region.closed and "gap" in region.problem()
    assert region.gap is not None


def test_the_land_border_does_not_close_a_pen(config, owner):
    """Fencing only three sides of the owned land leaves the fourth open to land not owned."""
    farm = _farm_with_land(config, owner, plots=((0, 0),))
    for x in range(4):
        farm.build("gate" if x == 0 else "fence", (x, 0), owner, START, "h")
        farm.build("fence", (x, 4), owner, START, "h")
    for y in range(4):
        farm.build("fence", (0, y), owner, START, "v")
    _built(farm, owner)
    assert farm.layout.pens().pens() == []
    farm.build("fence", (4, 0), owner, START, "v")
    for y in range(1, 4):
        farm.build("fence", (4, y), owner, START, "v")
    _built(farm, owner, days=6)
    assert len(farm.layout.pens().pens()) == 1


def test_fences_go_only_on_or_beside_owned_land(config, owner):
    farm = _farm_with_land(config, owner, plots=((0, 0),))
    assert farm.build("fence", (4, 1), owner, START, "v").ok          # its left tile is owned
    refused = farm.build("fence", (9, 1), owner, START, "v")
    assert not refused.ok and "own land" in refused.message
    assert "already" in farm.build("fence", (4, 1), owner, START, "v").message


def test_coops_and_troughs_stand_only_inside_a_pen(config, owner):
    farm = _farm_with_land(config, owner)
    assert "inside a pen" in farm.build("coop_small", (1, 1), owner, START).message
    fence_rect(farm, owner, 0, 0, 5, 4)
    assert farm.build("coop_small", (1, 1), owner, START).ok          # a pen laid out counts for placing
    assert "stands there" in farm.build("trough", (2, 2), owner, START).message
    assert "no closed pen" in farm.build("trough", (5, 1), owner, START).message   # outside the fence
    assert farm.build("water_barrel", (6, 1), owner, START).ok        # the water may stand anywhere owned
    assert "own land" in farm.build("water_barrel", (9, 1), owner, START).message


def test_no_fence_runs_through_a_building(config, owner):
    farm = _farm_with_land(config, owner)
    fence_rect(farm, owner, 0, 0, 6, 4)
    assert farm.build("coop_medium", (1, 1), owner, START).ok        # tiles x 1..3, y 1..2
    assert "through a building" in farm.build("fence", (2, 1), owner, START, "v").message
    assert "through a building" in farm.build("fence", (1, 2), owner, START, "h").message


def test_building_costs_coin_and_wood_and_takes_time(config):
    farm = Farm(config, 1, START)
    owner = Purse(1_000, {"Wood": 100})
    farm.buy_plot((0, 0), owner)
    fence_rect(farm, owner, 0, 0, 4, 4)
    money, wood = owner.money, owner.goods["Wood"]
    assert farm.build("coop_small", (1, 1), owner, START).ok
    coop = config.structure("coop_small")
    assert owner.money == money - coop.coin and owner.goods["Wood"] == wood - coop.wood
    built = next(s for s in farm.layout.structures.values() if s.kind == "coop_small")
    farm.update(START + datetime.timedelta(hours=coop.build_hours - 1), owner)
    assert not built.built and 0.9 < built.progress(farm.clock) < 1.0
    farm.update(START + datetime.timedelta(hours=coop.build_hours), owner)
    assert built.built


def test_coop_capacities_and_build_times_by_size(config):
    small, medium, large = (config.structure(k) for k in ("coop_small", "coop_medium", "coop_large"))
    assert (small.capacity, medium.capacity, large.capacity) == (8, 25, 50)
    assert small.build_hours < medium.build_hours < large.build_hours <= 48
    assert small.coin < medium.coin < large.coin and small.wood < medium.wood < large.wood


def test_without_wood_or_coin_nothing_is_built_or_taken(config):
    farm = Farm(config, 1, START)
    owner = Purse(1_000, {"Wood": 0})
    farm.buy_plot((0, 0), owner)
    refused = farm.build("fence", (1, 0), owner, START, "h")
    assert not refused.ok and "Wood" in refused.message and owner.money == 990
    poor = Purse(0, {"Wood": 50})
    farm2 = Farm(config, 1, START)
    farm2.land.add((0, 0))
    assert not farm2.build("gate", (1, 0), poor, START, "h").ok      # a gate costs coin
    assert poor.goods["Wood"] == 50 and not farm2.layout.structures


def test_calling_off_a_building_pays_it_back_but_a_built_one_is_just_gone(config, owner):
    farm = _farm_with_land(config, owner)
    fence_rect(farm, owner, 0, 0, 5, 4)
    farm.build("coop_small", (1, 1), owner, START)
    coop = next(s for s in farm.layout.structures.values() if s.kind == "coop_small")
    money, wood = owner.money, owner.goods["Wood"]
    assert farm.demolish(coop.id, owner).ok
    assert owner.money == money + config.structure("coop_small").coin
    assert owner.goods["Wood"] == wood + config.structure("coop_small").wood


def test_everything_costs_at_least_a_coin_and_the_config_refuses_less(config):
    assert all(definition.coin >= 1 for definition in config.structures.values())
    assert config.structure("fence").coin == 1
    with pytest.raises(FarmConfigError, match="less than 1 coin"):
        make_config(**{"structures.fence.coin": 0})


def test_the_large_coop_and_the_well_take_stone_and_nothing_else_does(config):
    assert config.structure("coop_large").stone == 6 and config.structure("well").stone == 8
    assert config.structure("coop_large").materials() == {"Wood": 12, "Stone": 6}
    others = set(config.structures) - {"coop_large", "well"}
    assert all(config.structure(kind).stone == 0 for kind in others)
    assert Farm(config, 1, START).cost("well") == (8, {"Wood": 4, "Stone": 8})


def test_without_stone_the_well_is_refused_and_nothing_is_taken(config):
    farm = Farm(config, 1, START)
    owner = Purse(1_000, {"Wood": 100, "Stone": 7})
    farm.buy_plot((0, 0), owner)
    money = owner.money
    refused = farm.build("well", (1, 1), owner, START)
    assert not refused.ok and "8 Stone" in refused.message and "hold 7" in refused.message
    assert owner.money == money and owner.goods == {"Wood": 100, "Stone": 7} and not farm.layout.structures
    owner.goods["Stone"] = 8
    assert farm.build("well", (1, 1), owner, START).ok
    assert owner.goods == {"Wood": 96, "Stone": 0} and owner.money == money - 8


def test_calling_off_the_well_gives_its_stone_back(config):
    farm = Farm(config, 1, START)
    owner = Purse(1_000, {"Wood": 100, "Stone": 8})
    farm.buy_plot((0, 0), owner)
    farm.build("well", (1, 1), owner, START)
    well = next(s for s in farm.layout.structures.values() if s.kind == "well")
    called_off = farm.demolish(well.id, owner)
    assert called_off.ok and "stone" in called_off.message
    assert owner.goods == {"Wood": 100, "Stone": 8}


def test_a_fence_cannot_come_down_while_chickens_would_get_out(config, owner):
    farm = _farm_with_land(config, owner)
    fence_rect(farm, owner, 0, 0, 5, 4)
    _built(farm, owner)
    farm.buy_bird("hen", owner, farm.clock)
    assert farm.release((2, 2), farm.clock).ok
    side = next(s for s in farm.layout.structures.values() if s.edge == (0, 1, "v"))
    assert "get out" in farm.demolish(side.id, owner).message
    farm.catch(next(iter(farm.birds)))
    assert farm.demolish(side.id, owner).ok
