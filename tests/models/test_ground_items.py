"""Goods lying on the ground: dropped, found near a point, taken, saved; and picked up into the hands."""
import datetime

from src.config.constants import PACK_SLOT_SIZE, PACK_SLOTS
from src.models.depot import Depot
from src.models.ground_items import GroundItems

DATE = datetime.datetime(1450, 3, 1, 10, 0)


def test_items_are_dropped_found_and_taken():
    ground = GroundItems()
    near = ground.drop("Wood", 1, 100, 100)
    far = ground.drop("Wood", 1, 400, 100)
    assert ground.drop("Wood", 0, 0, 0) is None and len(ground) == 2
    version = ground.version
    assert ground.near(110, 100, 50) == [near]
    assert ground.near(250, 100, 200) == [near, far] or ground.near(250, 100, 200) == [far, near]
    assert ground.take(near.item_id) is near and ground.take(near.item_id) is None
    assert ground.version > version and list(ground) == [far]


def test_items_keep_their_ids_through_a_save():
    ground = GroundItems()
    for x in range(3):
        ground.drop("Wood", 1, x * 10.0, 5.0)
    ground.take(1)
    copy = GroundItems()
    copy.load(ground.to_save())
    assert sorted(item.item_id for item in copy) == [2, 3]
    assert copy.drop("Stone", 2, 0, 0).item_id == 4          # never one taken already
    copy.load(None)                                           # a save from before them
    assert len(copy) == 0 and copy.drop("Wood", 1, 0, 0).item_id == 1


def _depot():
    return Depot(money=100, fee_rate=0.02, storage_capacity=100, goods=("Wood", "Stone"))


def test_picking_up_goes_into_the_hands_only_booked_as_free():
    depot = _depot()
    assert PACK_SLOT_SIZE == 1 and depot.room_in_pack("Wood") == PACK_SLOTS
    assert depot.pick_up("Wood", 2, DATE)
    assert depot.carried("Wood") == 2 and depot.good_stock["Wood"] == 2
    assert depot.purchase_history["Wood"][-1]["total_cost"] == 0.0
    assert all(slot["good"] is None for slot in depot.starting_slots)


def test_full_hands_pick_up_nothing():
    depot = _depot()
    assert depot.pick_up("Stone", PACK_SLOTS, DATE)
    assert depot.room_in_pack("Wood") == 0
    assert not depot.pick_up("Wood", 1, DATE)
    assert depot.good_stock.get("Wood", 0) == 0
