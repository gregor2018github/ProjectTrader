"""The farm's loose eggs in the hands: up to a dozen to a hand, no good, staying in the hands."""
from src.config.constants import PACK_SLOTS, SLOT_SIZE, STARTING_STORAGE_SLOTS
from src.models.depot import LOOSE_EGGS, LOOSE_EGGS_PER_SLOT, START, Depot


def _depot() -> Depot:
    return Depot(money=1_000, fee_rate=0.02, storage_capacity=SLOT_SIZE * STARTING_STORAGE_SLOTS,
                 goods=["Wood", "Eggs"])


def test_loose_eggs_take_one_hand_up_to_a_dozen():
    depot = _depot()
    assert LOOSE_EGGS_PER_SLOT == 12
    assert depot.loose_egg_room() == PACK_SLOTS * 12
    assert depot.sync_loose_eggs(5) == 5
    slots = [s for s in depot.pack_slots if depot.is_egg_slot(s)]
    assert len(slots) == 1 and slots[0]["good"] == LOOSE_EGGS and slots[0]["qty"] == 5
    assert depot.loose_eggs() == 5 and LOOSE_EGGS not in depot.good_stock
    assert depot.loose_egg_room() == 7 + (PACK_SLOTS - 1) * 12
    assert depot.room_in_pack("Wood") == PACK_SLOTS - 1 and depot.pack_total() == 1


def test_fewer_eggs_shrink_the_slot_and_none_free_the_hand():
    depot = _depot()
    depot.sync_loose_eggs(14)
    assert sorted(s["qty"] for s in depot.pack_slots if depot.is_egg_slot(s)) == [2, 12]
    depot.sync_loose_eggs(3)
    assert [s["qty"] for s in depot.pack_slots if depot.is_egg_slot(s)] == [3]
    depot.sync_loose_eggs(0)
    assert depot.loose_eggs() == 0 and all(s["good"] is None and "eggs" not in s for s in depot.pack_slots)


def test_with_full_hands_only_the_room_left_is_taken():
    depot = _depot()
    assert depot.pick_up("Wood", PACK_SLOTS - 1, None)
    assert depot.loose_egg_room() == 12
    assert depot.sync_loose_eggs(20) == 12
    assert depot.loose_egg_room() == 0


def test_they_stay_in_the_hands_and_storage_leaves_them_alone():
    depot = _depot()
    depot.sync_loose_eggs(4)
    hand = next(i for i, s in enumerate(depot.pack_slots) if depot.is_egg_slot(s))
    assert depot.store_in_warehouse(START, hand, 4) == 0
    assert depot.receive_goods("Wood", 3, None)
    depot.settle_storage({})
    assert depot.loose_eggs() == 4 and depot.good_stock["Wood"] == 3
