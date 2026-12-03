"""The ways through a room from its door to its seats (models/interior/walkways.py): every seat in the inn and the
church walked to from the door's gap, each way's points open and its straight legs clear, ending near the
seat, and a walker placed along one by the distance walked."""
import math

import pygame
import pytest

from src.models.interior.interior_map import interior_named
from src.models.interior.seats import seats_of
from src.models.interior.walkways import (
    APPROACH_REACH, Walkways, facing_of, length, point_at, walkways_of,
)


@pytest.fixture(autouse=True)
def display():
    pygame.init()
    pygame.display.set_mode((1, 1))


@pytest.mark.parametrize("room", ["grey_griffin", "church", "farmhouse"])
def test_every_seat_can_be_walked_to_from_the_door(room):
    interior = interior_named(room)
    ways = walkways_of(interior)
    assert ways.door is not None and ways.stands(ways.door)
    for seat in seats_of(interior):
        route = ways.route(seat.hip)
        assert route is not None, seat
        assert route[0] == ways.door
        assert math.dist(route[-1], seat.hip) <= APPROACH_REACH


def test_a_way_only_crosses_open_floor():
    interior = interior_named("grey_griffin")
    ways = walkways_of(interior)
    for seat in seats_of(interior):
        route = ways.route(seat.hip)
        for a, b in zip(route, route[1:]):
            assert ways._clear(a, b), (seat, a, b)


def test_ways_are_kept_and_made_once():
    interior = interior_named("church")
    ways = walkways_of(interior)
    seat = seats_of(interior)[10]
    assert ways.route(seat.hip) is ways.route(seat.hip)
    assert walkways_of(interior) is ways


def test_a_room_without_a_door_has_no_ways():
    interior = interior_named("grey_griffin_rooms")        # the upper floor: its stair, no door to the town
    ways = Walkways(interior)
    assert ways.door is None
    assert ways.route(seats_of(interior)[0].hip) is None


def test_along_a_way_by_the_distance_walked():
    route = [(0.0, 0.0), (10.0, 0.0), (10.0, 20.0)]
    assert length(route) == 30
    assert point_at(route, 0)[0] == (0.0, 0.0)
    assert point_at(route, 5) == ((5.0, 0.0), (10.0, 0.0))
    assert point_at(route, 20)[0] == (10.0, 10.0)
    assert point_at(route, 99)[0] == (10.0, 20.0)


def test_the_way_a_walker_faces():
    assert facing_of((5, 1)) == "right" and facing_of((-5, 1)) == "left"
    assert facing_of((1, 5)) == "front" and facing_of((1, -5)) == "back"
