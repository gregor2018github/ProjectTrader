"""Building: fences and gates on tile edges, what makes a pen, where buildings may go, plans hammered up
blow by blow, their coin and materials."""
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
    assert "inside a pen" in farm.build("trough", (5, 1), owner, START).message    # outside the fence
    assert farm.build("water_barrel", (6, 1), owner, START).ok        # the water may stand anywhere owned
    assert "own land" in farm.build("water_barrel", (9, 1), owner, START).message


def test_no_fence_runs_through_a_building(config, owner):
    farm = _farm_with_land(config, owner)
    fence_rect(farm, owner, 0, 0, 6, 4)
    assert farm.build("coop_medium", (1, 1), owner, START).ok        # tiles x 1..3, y 1..2
    assert "through a building" in farm.build("fence", (2, 1), owner, START, "v").message
    assert "through a building" in farm.build("fence", (1, 2), owner, START, "h").message


def _plan(farm, kind, tile, way=""):
    assert farm.plan(kind, tile, way).ok
    return max(farm.layout.structures.values(), key=lambda s: s.id)


def test_a_plan_costs_nothing_and_never_builds_itself(config):
    farm = Farm(config, 1, START)
    owner = Purse(1_000, {"Wood": 100})
    farm.buy_plot((0, 0), owner)
    fence_rect(farm, owner, 0, 0, 4, 4)
    money, wood = owner.money, owner.goods["Wood"]
    coop = _plan(farm, "coop_small", (1, 1))
    assert (owner.money, owner.goods["Wood"]) == (money, wood)
    assert not coop.started and not coop.paid and coop.progress(config.structure("coop_small")) == 0
    farm.update(START + datetime.timedelta(days=10), owner)
    assert not coop.built and coop.worked == 0
    assert farm.why_not_build("coop_small", (1, 1)) is not None      # a plan takes its place like a building


def test_hammering_pays_the_coin_at_the_first_blow_and_builds_by_the_hours_worked(config):
    farm = Farm(config, 1, START)
    owner = Purse(1_000, {"Wood": 100})
    farm.buy_plot((0, 0), owner)
    fence_rect(farm, owner, 0, 0, 4, 4)
    definition = config.structure("coop_small")
    coop = _plan(farm, "coop_small", (1, 1))
    money, wood = owner.money, owner.goods["Wood"]
    outcome = farm.hammer(coop.id, owner, 0.5, START)
    assert outcome.ok and outcome.message == "" and coop.paid and coop.worked == 0.5
    assert owner.money == money - definition.coin and owner.goods["Wood"] == wood - 1   # the first unit at once
    farm.hammer(coop.id, owner, definition.build_hours - 1.5, START)
    assert not coop.built and 0.9 < coop.progress(definition) < 1.0
    assert owner.money == money - definition.coin                   # the coin only once
    done = farm.hammer(coop.id, owner, 5, START)
    assert done.ok and coop.built and "built" in done.message
    assert owner.goods["Wood"] == wood - definition.wood and coop.used == {"Wood": definition.wood}
    assert "built already" in farm.hammer(coop.id, owner, 1, START).message


def test_materials_are_used_a_unit_at_a_time_and_the_work_waits_for_more(config):
    farm = Farm(config, 1, START)
    owner = Purse(1_000, {"Wood": 100, "Stone": 100})
    for plot in ((0, 0), (1, 0), (0, 1), (1, 1)):
        farm.buy_plot(plot, owner)
    fence_rect(farm, owner, 0, 0, 8, 8)
    definition = config.structure("coop_large")                       # 12 Wood, 6 Stone
    hands = Purse(1_000, {"Wood": 3, "Stone": 6})
    coop = _plan(farm, "coop_large", (1, 1))
    outcome = farm.hammer(coop.id, hands, definition.build_hours, START)
    # Three Wood carry the work a quarter of the way, and it waits there
    assert outcome.ok and "no more Wood" in outcome.message and "9 more" in outcome.message
    assert coop.worked == definition.build_hours * 3 / 12 and coop.used == {"Wood": 3, "Stone": 2}
    assert hands.goods == {"Wood": 0, "Stone": 4}
    refused = farm.why_not_hammer(coop.id, hands)
    assert "Wood in your hands" in refused and "9 more" in refused
    hands.goods["Wood"] = 9
    assert farm.hammer(coop.id, hands, definition.build_hours, START).ok and coop.built
    assert hands.goods == {"Wood": 0, "Stone": 0} and coop.used == {"Wood": 12, "Stone": 6}


def test_without_the_coin_in_cash_no_blow_is_struck_and_nothing_taken(config):
    farm = Farm(config, 1, START)
    farm.land.add((0, 0))
    gate = _plan(farm, "gate", (1, 0), "h")
    poor = Purse(0.5, {"Wood": 5})
    refused = farm.hammer(gate.id, poor, 10, START)
    assert not refused.ok and "coin in cash" in refused.message
    assert poor.money == 0.5 and poor.goods == {"Wood": 5} and gate.worked == 0 and not gate.paid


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


def test_taking_down_marks_it_and_the_hammer_takes_it_down(config, owner):
    farm = _farm_with_land(config, owner)
    fence_rect(farm, owner, 0, 0, 5, 4)
    plan = _plan(farm, "coop_small", (1, 1))
    assert "plan" in farm.mark_teardown(plan.id, owner).message      # nothing done on it yet: dropped at once
    assert plan.id not in farm.layout.structures
    farm.build("coop_small", (1, 1), owner, START)
    coop = next(s for s in farm.layout.structures.values() if s.kind == "coop_small")
    hours = config.structure("coop_small").teardown_hours
    assert hours == 12
    assert farm.mark_teardown(coop.id, owner).ok and coop.teardown and coop.built
    assert farm.why_not_hammer(coop.id, owner) is None
    assert farm.hammer(coop.id, owner, hours / 2, START).ok
    assert coop.id in farm.layout.structures and farm.teardown_progress(coop) == pytest.approx(0.5)
    # Clicked again it stays, the work on it forgotten
    assert "stays" in farm.mark_teardown(coop.id, owner).message
    assert not coop.teardown and coop.torn == 0 and farm.why_not_hammer(coop.id, owner)
    farm.mark_teardown(coop.id, owner)
    assert "taken down" in farm.hammer(coop.id, owner, hours, START).message
    assert coop.id not in farm.layout.structures


def test_a_mark_to_take_down_is_saved(config, owner):
    from src.sim.farm.layout import Structure
    farm = _farm_with_land(config, owner)
    fence_rect(farm, owner, 0, 0, 5, 4)
    farm.build("coop_small", (1, 1), owner, START)
    coop = next(s for s in farm.layout.structures.values() if s.kind == "coop_small")
    farm.mark_teardown(coop.id, owner)
    farm.hammer(coop.id, owner, 2, START)
    back = Structure.from_dict(coop.to_dict())
    assert back.teardown and back.torn == 2
    assert not Structure.from_dict({k: v for k, v in coop.to_dict().items() if k not in ("teardown", "torn")}).teardown


def test_calling_off_a_building_pays_back_what_went_into_it_but_a_built_one_is_just_gone(config, owner):
    farm = _farm_with_land(config, owner)
    fence_rect(farm, owner, 0, 0, 5, 4)
    plan = _plan(farm, "coop_small", (1, 1))
    dropped = farm.demolish(plan.id, owner)
    assert dropped.ok and "plan" in dropped.message                 # nothing went into it: nothing back
    coop = _plan(farm, "coop_small", (1, 1))
    money, wood = owner.money, owner.goods["Wood"]
    farm.hammer(coop.id, owner, 1, START)
    assert owner.money < money and owner.goods["Wood"] < wood
    called_off = farm.demolish(coop.id, owner)
    assert called_off.ok and "coin and wood are back" in called_off.message
    assert (owner.money, owner.goods["Wood"]) == (money, wood)
    farm.build("coop_small", (1, 1), owner, START)
    money, wood = owner.money, owner.goods["Wood"]
    built = next(s for s in farm.layout.structures.values() if s.kind == "coop_small")
    assert "taken down" in farm.demolish(built.id, owner).message
    assert (owner.money, owner.goods["Wood"]) == (money, wood)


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
    well = _plan(farm, "well", (1, 1))
    farm.hammer(well.id, owner, config.structure("well").build_hours / 2, START)
    assert owner.goods == {"Wood": 98, "Stone": 4}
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


def test_only_a_fence_that_stops_has_loose_ends():
    """A fence closed round has no loose end, however much land lies open beside it; one with a
    fence taken out has one either side of the gap."""
    from src.sim.farm.layout import loose_ends
    ring = [(x, 0, "h") for x in range(1, 4)] + [(x, 3, "h") for x in range(1, 4)] \
        + [(1, y, "v") for y in range(3)] + [(4, y, "v") for y in range(3)]
    assert loose_ends(ring) == []
    gapped = [edge for edge in ring if edge != (2, 3, "h")]
    assert loose_ends(gapped) == [(2, 3), (3, 3)]
    # A fence across open land beside a closed pen (as along a pen's outer side) stops at both ends
    assert loose_ends([(5, 1, "h"), (6, 1, "h")]) == [(5, 1), (7, 1)]
