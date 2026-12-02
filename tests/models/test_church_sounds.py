"""How the church sounds (models/interior/interior_sounds.py, docs/interior_church.md C3): the town fainter
through stone, the rain fainter on its high roof, pigeons in the tower instead of the thatch's sparrows,
and the bell loudest inside it."""
import datetime
import os
import random

from src.models.interior.interior_map import interior_named
from src.models.interior.interior_sounds import (
    BELL_IN_CHURCH, BELL_INDOORS, INDOOR_MUFFLE, RAIN_ON_ROOF, bell_volume, critter_kind,
)

NOON = datetime.datetime(1500, 1, 10, 12, 0)
MIDNIGHT = datetime.datetime(1500, 1, 10, 0, 30)


def test_the_church_is_heard_through_stone_under_a_high_roof():
    church = interior_named("church")
    assert church.muffle is not None and church.muffle < INDOOR_MUFFLE
    assert church.rain_muffle is not None and church.rain_muffle < RAIN_ON_ROOF
    assert church.critters == ("pigeons", "mice")
    farmhouse = interior_named("farmhouse")
    assert farmhouse.muffle is None and farmhouse.critters == ("sparrows", "mice")


def kinds(moment, critters, n=300):
    rng = random.Random(4)
    return {critter_kind(moment, rng, critters) for _ in range(n)}


def test_pigeons_coo_by_day_and_mice_scurry_by_night():
    assert kinds(NOON, ("pigeons", "mice")) == {"pigeon", "mouse"}
    assert kinds(MIDNIGHT, ("pigeons", "mice")) == {"mouse"}
    assert kinds(NOON, ("sparrows", "mice")) == {"sparrow", "mouse"}
    assert kinds(MIDNIGHT, ("pigeons",)) == {None}, "nothing to be heard"


def test_the_pigeons_sounds_are_there():
    sounds = os.listdir(os.path.join("assets", "sound"))
    assert any(name.startswith("pigeon_coo") for name in sounds)
    assert any(name.startswith("pigeon_flap") for name in sounds)


def test_the_bell_is_loudest_under_the_tower():
    outside_near = bell_volume(0.25, 0.0, 1500.0)
    assert outside_near == 0.25
    assert bell_volume(0.25, 750.0, 1500.0) == 0.125
    assert bell_volume(0.25, 2000.0, 1500.0) == 0.0
    assert bell_volume(0.25, 0.0, 1500.0, inside=True) == 0.25 * BELL_INDOORS
    assert bell_volume(0.25, 0.0, 1500.0, inside=True, in_church=True) == BELL_IN_CHURCH > outside_near
