"""The player's bucket: filled and poured by the litre, one fluid at a time, the words for it and the save
(models/bucket.py); and the pen's troughs taking its water by the litre (models/chicken_troughs.py)."""
import pytest

from src.models import bucket as bucket_module
from src.models.bucket import BARREL_LITRES, BUCKET_LITRES, TROUGH_LITRES, WATER, Bucket, litres_words
from src.models.chicken_troughs import FEED, Troughs


def test_the_vessels_hold_so_many_buckets():
    assert BUCKET_LITRES == 10
    assert TROUGH_LITRES == 2 * BUCKET_LITRES
    assert BARREL_LITRES == 4 * BUCKET_LITRES


def test_a_well_fills_it_to_the_brim_and_a_barrel_with_what_it_has():
    bucket = Bucket()
    assert bucket.empty and not bucket.full and bucket.room == 10
    assert bucket.fill(WATER) == 10 and bucket.full and bucket.fluid == WATER
    assert bucket.fill(WATER) == 0                              # full already
    bucket.pour(6)
    assert bucket.fill(WATER, available=3) == 3 and bucket.litres == pytest.approx(7)
    assert bucket.fill(WATER, available=0) == 0


def test_it_holds_one_fluid_at_a_time(monkeypatch):
    monkeypatch.setitem(bucket_module.FLUIDS, "milk", "Milk")
    bucket = Bucket()
    bucket.fill("milk", 4)
    assert not bucket.takes(WATER) and bucket.fill(WATER) == 0
    assert bucket.tip_out() == 4 and bucket.empty and bucket.fill(WATER) == 10


def test_pouring_gives_what_has_room_and_keeps_the_rest():
    bucket = Bucket()
    bucket.fill(WATER)
    assert bucket.pour(4) == 4 and bucket.litres == pytest.approx(6) and bucket.fluid == WATER
    assert bucket.pour() == pytest.approx(6) and bucket.empty and bucket.fluid is None
    assert bucket.pour() == 0


def test_the_words_for_it():
    bucket = Bucket()
    assert bucket.describe() == "empty"
    bucket.fill(WATER, 7.5)
    assert bucket.describe() == "7.5 l of water"
    assert litres_words(10.0) == "10 l" and litres_words(20.04) == "20 l"


def test_it_is_saved_and_a_save_without_it_has_it_empty():
    bucket = Bucket()
    bucket.fill(WATER, 6)
    loaded = Bucket.from_save(bucket.to_save())
    assert loaded.fluid == WATER and loaded.litres == pytest.approx(6)
    assert Bucket.from_save(None).empty
    assert Bucket.from_save(["tar", 5]).empty                   # nothing it knows
    assert Bucket.from_save([WATER, 99]).litres == 10           # never more than it holds
    assert Bucket.from_save(Bucket().to_save()).empty


def test_a_trough_of_the_pen_takes_two_buckets():
    troughs = Troughs(["a"])
    assert troughs.water_room("a") == 20
    assert troughs.pour_water("a", 10) == 10 and troughs["a"].amount == pytest.approx(0.5)
    assert troughs.litres("a") == pytest.approx(10)
    assert troughs.pour_water("a", 15) == pytest.approx(10) and troughs["a"].full   # only what fits
    assert troughs.pour_water("a", 10) == 0 and troughs.water_room("a") == 0
    troughs.tip_out("a")
    troughs.add_grain("a", 1)
    assert troughs["a"].kind == FEED and troughs.water_room("a") == 0 and troughs.pour_water("a", 10) == 0
    assert troughs.litres("a") == 0
