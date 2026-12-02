"""Money out of thin air (Depot.book_cheat, debug mode's cheats): income or an expense of its own,
"Cheating", kept apart from what was earned or spent, in the breakdowns, the day's books and the
statistics."""

import inspect

from src.models.depot import CHEAT_CATEGORY
from src.models.statistics import Statistics


def test_money_added_is_cheating_income_not_a_sale(depot):
    depot.book_cheat(500)
    assert depot.money == 10_500
    income = depot.get_income_breakdown(1)
    assert income["total"] == 500
    assert income["cheating"] == {"total": 500, CHEAT_CATEGORY: 500}
    assert income["sold_goods"]["total"] == 0
    assert depot.stats.cheated_in == 500 and depot.stats.cheats_used == 1


def test_money_taken_away_is_a_cheating_expense_not_goods_bought(depot):
    depot.book_cheat(-300)
    assert depot.money == 9_700
    expenses = depot.get_expense_breakdown(1)
    assert expenses["total"] == 300
    assert expenses["cheating"] == {"total": 300, CHEAT_CATEGORY: 300}
    assert expenses["trading_expenses"]["Good Cost"] == 0
    assert depot.stats.cheated_out == 300 and depot.stats.cheats_used == 1


def test_more_can_be_taken_than_is_held():
    from src.models.depot import Depot
    depot = Depot(money=100, fee_rate=0.02, storage_capacity=10)
    depot.book_cheat(-250)
    assert depot.money == -150


def test_nothing_is_booked_for_nought(depot):
    depot.book_cheat(0)
    assert depot.money == 10_000 and depot.stats.cheats_used == 0


def test_the_day_closes_into_the_histories(depot):
    depot.book_cheat(200)
    depot.book_cheat(-50)
    depot.update_income_and_expenditures()
    assert depot.cheat_income_history[-1] == 200
    assert depot.cheat_expenditure_history[-1] == 50
    assert depot.cheat_income == depot.cheat_expenditures == 0
    assert depot.get_income_breakdown(None)["cheating"]["total"] == 200
    assert depot.get_expense_breakdown(None)["cheating"]["total"] == 50


def test_the_statistics_keep_it():
    stats = Statistics()
    stats.cheats_used, stats.cheated_in, stats.cheated_out = 3, 900.0, 120.0
    again = Statistics.from_dict(stats.to_dict())
    assert (again.cheats_used, again.cheated_in, again.cheated_out) == (3, 900.0, 120.0)
    older = Statistics.from_dict({})
    assert (older.cheats_used, older.cheated_in, older.cheated_out) == (0, 0.0, 0.0)


def test_the_save_keeps_the_cheats():
    from src.persistence import save_manager
    source = inspect.getsource(save_manager)
    for key in ("cheat_income", "cheat_expenditures", "cheat_income_history", "cheat_expenditure_history"):
        assert f'"{key}": ' in source and f'd.get("{key}"' in source
