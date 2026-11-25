"""Farm land is property: paid for as land, a record per plot, counted in the property value
and net wealth but not as a building, its own line in the expenses and in the statistics."""
from types import SimpleNamespace

import pytest

from src.models.depot import LAND
from src.models.player_farm import DepotOwner
from src.sim.farm.farm import Farm
from tests.fakes import START_DATE
from tests.sim.farm.conftest import make_config


def test_land_is_paid_for_as_property_of_its_own(depot):
    money = depot.money
    assert depot.pay_for_land(12.5)
    assert depot.money == money - 12.5
    assert depot.property_expenditures == 12.5 and depot.land_expenditures == 12.5
    assert depot.miscellaneous_expenditures == 0
    assert not depot.pay_for_land(depot.money + 1)
    assert depot.land_expenditures == 12.5


def test_a_plot_counts_in_the_property_value_and_wealth_but_not_as_a_building(depot):
    wealth = depot.net_wealth([])
    depot.pay_for_land(10)
    depot.record_land((2, 3), 10)
    assert depot.properties[LAND] == [{"plot": [2, 3], "name": "Farm Plot", "buy_price": 10.0}]
    assert depot.land_plot_count() == 1 and depot.get_land_value() == 10
    assert depot.get_property_value() == 10
    assert depot.get_property_count() == 0
    assert depot.net_wealth([]) == pytest.approx(wealth)         # coin turned into land
    assert depot.stats.land_plots_bought == 1 and depot.stats.land_spent == 10


def test_the_expenses_tell_land_from_buildings(depot):
    depot.pay_for_land(10)
    depot.property_expenditures += 300                            # a warehouse bought the same day
    depot.expenditures += 300
    breakdown = depot.get_expense_breakdown(None)["property"]
    assert breakdown == {"total": 310, "Buildings": 300, "Land": 10}
    depot.update_income_and_expenditures()
    assert depot.land_expenditure_history[-1] == 10 and depot.land_expenditures == 0
    assert depot.get_expense_breakdown(None)["property"]["Land"] == 10


def test_the_daily_books_keep_the_plots_owned(depot):
    depot.record_land((0, 0), 4)
    depot.update_total_stock()
    assert depot.land_history[-1] == 1 and depot.house_history[-1] == 0


def test_a_save_from_before_gets_its_plots_as_property():
    from src.models.depot import Depot
    depot = Depot(money=100, fee_rate=0.02, storage_capacity=100, goods=["Wood"])
    depot.record_land((9, 9), 4)                                  # no longer owned: dropped
    depot.sync_land({(1, 0), (0, 0)}, lambda n: 4 * 1.1 ** n)
    assert [e["plot"] for e in depot.land_plots()] == [[0, 0], [1, 0]]
    assert depot.get_land_value() == pytest.approx(4 + 4.4)
    assert depot.money == 100 and depot.stats.land_plots_bought == 2
    depot.sync_land({(1, 0), (0, 0)}, lambda n: 99)              # again: nothing changes
    assert depot.get_land_value() == pytest.approx(8.4)


def test_the_farm_books_a_plot_bought_through_the_depot(depot, game_state):
    events = []
    game_state.log_event = lambda category, text: events.append((category, text))
    owner = DepotOwner(SimpleNamespace(depot=depot, state=game_state))
    farm = Farm(make_config(), 1, START_DATE)
    money = depot.money
    assert farm.buy_plot((1, 1), owner).ok
    assert depot.money == money - 10                              # the tests' first price
    assert depot.land_plots() == [{"plot": [1, 1], "name": "Farm Plot", "buy_price": 10.0}]
    assert depot.land_expenditures == 10 and depot.miscellaneous_expenditures == 0
    assert events[-1][0] == "PROPERTY"
    assert farm.buy_plots([(1, 2), (2, 1)], owner).ok
    assert depot.land_plot_count() == 3 and depot.get_land_value() == pytest.approx(10 + 15 + 22.5)
