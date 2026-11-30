"""Live chickens of the farm in the depot's slots: one to a slot, in the hands or a storage, never mixed with goods."""
from src.config.constants import PACK_SLOTS, SLOT_SIZE, STARTING_STORAGE_SLOTS
from src.models.depot import BIRD_GOOD, START, Depot


def _depot() -> Depot:
    return Depot(money=1_000, fee_rate=0.02, storage_capacity=SLOT_SIZE * STARTING_STORAGE_SLOTS,
                 goods=["Wood", "Wheat"])


def _fill_hands(depot: Depot) -> None:
    for i in range(PACK_SLOTS):
        assert depot.carry_bird(100 + i)


def test_a_chicken_takes_a_hand_of_its_own():
    depot = _depot()
    assert depot.has_hand_free() and depot.carry_bird(7)
    assert depot.carried_birds() == [7]
    slot = next(s for s in depot.pack_slots if s.get("bird") == 7)
    assert slot["good"] == BIRD_GOOD and slot["qty"] == 1
    assert BIRD_GOOD not in depot.good_stock          # it is the farm's bird, not a good
    assert depot.room_in_pack("Wood") == PACK_SLOTS - 1


def test_with_the_hands_full_it_goes_into_the_first_storage_with_a_free_slot():
    depot = _depot()
    _fill_hands(depot)
    assert not depot.has_hand_free() and not depot.carry_bird(1)
    assert depot.storage_for_bird() == START
    assert depot.store_bird(1)
    assert depot.bird_places()[1] == START


def test_a_slot_kept_for_a_good_takes_no_chicken():
    depot = _depot()
    _fill_hands(depot)
    for index in range(len(depot.starting_slots)):
        depot.set_slot_reservation(START, index, "Wood")
    assert depot.storage_for_bird() is None and not depot.store_bird(1)


def test_goods_never_go_into_a_chickens_slot():
    depot = _depot()
    depot.carry_bird(1)
    assert depot.pick_up("Wood", PACK_SLOTS - 1, None)
    assert not depot.pick_up("Wood", 1, None)          # every other hand is full
    assert depot.carried_birds() == [1] and depot.carried("Wood") == PACK_SLOTS - 1


def test_carried_out_of_the_warehouse_and_back():
    depot = _depot()
    _fill_hands(depot)
    depot.store_bird(1)
    index = next(i for i, s in enumerate(depot.starting_slots) if s.get("bird") == 1)
    assert depot.carry_from_warehouse(START, index, 1) == 0     # no free hand
    depot.remove_bird(100)
    assert depot.carry_from_warehouse(START, index, 99) == 1    # the whole bird, one
    assert 1 in depot.carried_birds() and depot.starting_slots[index]["good"] is None
    hand = next(i for i, s in enumerate(depot.pack_slots) if s.get("bird") == 1)
    assert depot.store_in_warehouse(START, hand, 1) == 1
    assert depot.bird_places()[1] == START


def test_sync_follows_the_farms_crate():
    depot = _depot()
    depot.carry_bird(1)
    depot.carry_bird(2)
    depot.sync_birds([2, 3])                    # 1 let out or dead, 3 in the crate without a slot
    assert sorted(depot.carried_birds()) == [2, 3]     # 3 in the hand 1 left free
    depot.sync_birds([])
    assert depot.bird_places() == {} and all(s["good"] is None for s in depot.pack_slots)


def test_settling_the_storage_leaves_the_chickens_where_they_are():
    depot = _depot()
    depot.carry_bird(1)
    _fill = [depot.carry_bird(10 + i) for i in range(PACK_SLOTS - 1)]
    depot.store_bird(2)
    depot.good_stock["Wood"] = 30                # a stock the slots do not show: repacked
    depot.settle_storage({})
    assert set(depot.bird_places()) == {1, 2} | {10 + i for i in range(PACK_SLOTS - 1)}
    assert sum(s["qty"] for s in depot.starting_slots if s["good"] == "Wood") == 30
