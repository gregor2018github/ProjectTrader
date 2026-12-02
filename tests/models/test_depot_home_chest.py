"""A home's chest (models/depot.py, HOMES): a storage of HOME_CHEST_SLOTS single slots, kept in the home's
record and found by its Tiled id like a warehouse, so purchases, the priority list, carrying to and from it
and the filters use it; a home bought before it had a chest gets one on loading."""

from tests.models.conftest import SLOT_SIZE, STARTING_STORAGE_SLOTS
from tests.models.test_home import make_home

HOME_ID = 760
CHEST_SLOTS, CHEST_SLOT_SIZE = 20, 1       # pinned: what the tests are written against


def own_home(depot, game_state):
    depot.money = max(depot.money, 5000)
    assert depot.buy_home(make_home(HOME_ID), 935, game_state)


def contents(slots):
    return [(s["good"], s["qty"]) for s in slots]


def test_a_home_comes_with_a_chest_of_single_slots(depot, game_state, monkeypatch):
    import src.models.depot as depot_module
    monkeypatch.setattr(depot_module, "HOME_CHEST_SLOTS", CHEST_SLOTS)
    monkeypatch.setattr(depot_module, "HOME_CHEST_SLOT_SIZE", CHEST_SLOT_SIZE)
    room = depot.total_capacity()
    own_home(depot, game_state)
    slots = depot.warehouse_slots(HOME_ID)
    assert contents(slots) == [(None, 0)] * CHEST_SLOTS
    assert depot.warehouse_entry(HOME_ID)["slot_size"] == CHEST_SLOT_SIZE
    assert depot.total_capacity() == room + CHEST_SLOTS * CHEST_SLOT_SIZE
    assert depot.storage_priority() == ["start", HOME_ID], "its chest goes last"


def test_purchases_fill_the_chest_once_the_storage_before_it_is_full(depot, wood, game_state):
    own_home(depot, game_state)
    depot.buy(wood, SLOT_SIZE * STARTING_STORAGE_SLOTS + 3, game_state)
    assert contents(depot.warehouse_slots(HOME_ID))[:4] == [("Wood", 1)] * 3 + [(None, 0)]


def test_things_are_carried_to_the_chest_and_back_one_to_a_slot(depot, wood, game_state):
    own_home(depot, game_state)
    depot.buy(wood, 2, game_state)
    depot.carry_from_warehouse("start", 0, 2)
    assert depot.store_in_warehouse(HOME_ID, 0, 2) == 1, "a chest slot holds a single thing"
    assert contents(depot.warehouse_slots(HOME_ID))[0] == ("Wood", 1)
    assert depot.carry_from_warehouse(HOME_ID, 0, 1) == 1
    assert contents(depot.warehouse_slots(HOME_ID))[0] == (None, 0)


def test_the_chest_takes_filters_like_a_warehouse(depot, wood, stone, game_state):
    own_home(depot, game_state)
    depot.set_accepted_goods(HOME_ID, ["Stone"])
    assert depot.storage_accepts(HOME_ID) == ["Stone"]
    depot.set_slot_reservation(HOME_ID, 3, "Wood")
    assert depot.warehouse_slots(HOME_ID)[3]["reserved"] == "Wood"


def test_a_home_bought_before_the_chest_gets_one_on_loading(depot, game_state):
    own_home(depot, game_state)
    entry = depot.home_entries()[0]
    for key in ("slots", "slot_size", "accepts", "buy_storage"):
        entry.pop(key)
    depot.storage_capacity -= 20
    room = depot.total_capacity()
    depot.settle_storage({})
    assert len(depot.warehouse_slots(HOME_ID)) == 20
    assert depot.total_capacity() == room + 20
    assert HOME_ID in depot.storage_priority()
