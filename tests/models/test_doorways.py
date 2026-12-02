"""Going into a building by its door: who walks into a door, and when it stays shut
(models/interior/doorways.py)."""
from types import SimpleNamespace

import pytest

from src.models.interior.doorways import LEADING, LOCKED, REACH_PX, walks_into, why_not_enter

ENTRY = (100.0, 200.0)


def door(direction="down", entry=ENTRY):
    return SimpleNamespace(direction=direction, entry=entry)


@pytest.mark.parametrize("direction, towards", [("down", (0, -1)), ("up", (0, 1)),
                                                ("left", (1, 0)), ("right", (-1, 0))])
def test_walking_towards_the_house_at_its_entry_goes_in(direction, towards):
    assert walks_into(door(direction), ENTRY, towards)
    assert not walks_into(door(direction), ENTRY, (-towards[0], -towards[1])), "walking away"
    assert not walks_into(door(direction), ENTRY, (0, 0)), "standing"


def test_only_near_the_entry():
    up = (0, -1)
    assert walks_into(door(), (ENTRY[0] + REACH_PX, ENTRY[1] + REACH_PX), up)
    assert not walks_into(door(), (ENTRY[0] + REACH_PX + 1, ENTRY[1]), up), "beside the door"
    assert not walks_into(door(), (ENTRY[0], ENTRY[1] + REACH_PX + 1), up), "still on the way"
    assert walks_into(door(), (ENTRY[0], ENTRY[1] + 3), (-1, -1)), "slanting in"


def test_a_door_with_no_entry_is_never_walked_into():
    assert not walks_into(door(entry=None), ENTRY, (0, -1))
    assert not walks_into(None, ENTRY, (0, -1))


def test_a_home_opens_only_to_its_owner():
    home = SimpleNamespace(buy_price=900, is_owned=False)
    assert why_not_enter(home) == LOCKED
    home.is_owned = True
    assert why_not_enter(home) is None
    assert why_not_enter(SimpleNamespace()) is None, "a building with an inside that is not for sale"


def test_flip_does_not_come_in():
    home = SimpleNamespace(buy_price=900, is_owned=True)
    assert why_not_enter(home, leading_sheep=True) == LEADING
