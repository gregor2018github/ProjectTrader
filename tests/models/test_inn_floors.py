"""A building of several floors (docs/interior_grey_griffin.md, G1): the Grey Griffin's taproom and guest
rooms, read from their own files (assets/interiors/grey_griffin*, written by
build_tools/Interior_Painter/griffin_rooms.py), linked by their stairs; the doors inside and their locks
(models/interior/locks.py); an inn's hours (models/interior/doorways.py).

The floors' tests walk them: from where the player arrives, every spot their feet can reach in steps of
`STEP` px, so a wall or a piece of furniture left out of place shows as a room reached or not.
"""
import os
from collections import deque

import pygame
import pytest

from src.models.interior.doorways import (
    LOCKED, NIGHT_PORTER, SHUT_FOR_THE_NIGHT, TAVERN_CLOSES, TAVERN_OPENS, is_open, why_not_enter,
)
from src.models.interior.interior_map import Stair, exists, load_interior
from src.models.interior.locks import BOOKED_ROOM, NONE, OCCUPIED, PRIVATE, SAYS, why_shut

TAPROOM, ROOMS = "grey_griffin", "grey_griffin_rooms"
INN_DOOR = 425                   # the Grey Griffin's door point on Map1.tmx's Doors layer
STEP = 4
#: The guest floor's rooms let to others, in the floor's own pixels (griffin_rooms.guest_rooms)
OTHER_ROOMS = {"Room I": pygame.Rect(0, 0, 125, 122), "Room III": pygame.Rect(259, 0, 58, 122),
               "Room IV": pygame.Rect(0, 198, 189, 90), "Room V": pygame.Rect(323, 198, 189, 90)}


@pytest.fixture(scope="module")
def taproom():
    return load_interior(TAPROOM)


@pytest.fixture(scope="module")
def rooms():
    return load_interior(ROOMS)


def reachable(interior, start, shut=()):
    """Every feet spot (on a STEP grid) reachable from `start` with the doors in `shut` shut."""
    interior.shut_doors = set(shut)
    sx, sy = round(start[0]), round(start[1])
    bounds = interior.floor.unionall([ex.rect for ex in interior.exits]).inflate(4, 4)
    seen = {(sx, sy)}
    todo = deque([(sx, sy)])
    while todo:
        x, y = todo.popleft()
        for nx, ny in ((x + STEP, y), (x - STEP, y), (x, y + STEP), (x, y - STEP)):
            if (nx, ny) not in seen and bounds.collidepoint(nx, ny) \
                    and interior.is_standable(nx, ny):
                seen.add((nx, ny))
                todo.append((nx, ny))
    interior.shut_doors = set()
    return seen


def fx(interior, col):
    return interior.floor.left + col * interior.tile_size


def fy(interior, row):
    return interior.floor.top + row * interior.tile_size


def test_the_inns_floors_are_one_building(taproom, rooms):
    assert exists(TAPROOM) and exists(ROOMS)
    assert taproom.building == rooms.building == TAPROOM, "both name the ground floor, which the map names"
    assert taproom.display_name == "The Grey Griffin Inn"
    assert (taproom.floor.width, taproom.floor.height) == (16 * 32, 9 * 32)
    assert (rooms.floor.width, rooms.floor.height) == (16 * 32, 9 * 32)
    assert taproom.wall_height == 88 and rooms.wall_height == 80
    assert [ex.outside_door for ex in taproom.exits] == [INN_DOOR]
    assert rooms.exits == [], "only the ground floor leads out"


def test_a_floor_without_a_building_is_its_own():
    farmhouse = load_interior("farmhouse")
    assert farmhouse.building == "farmhouse" and farmhouse.stairs == [] and farmhouse.doors == []


def test_the_stairs_lead_to_each_other(taproom, rooms):
    up, down = taproom.stairs, rooms.stairs
    assert [(s.to, s.way) for s in up] == [(ROOMS, "up")]
    assert [(s.to, s.way) for s in down] == [(TAPROOM, "down")]
    for floor, stair in ((taproom, up[0]), (rooms, down[0])):
        target = load_interior(stair.to)
        assert stair.arrive in target.entries, "it arrives at a named point of the other floor"
        feet, facing = target.arrival(stair.arrive)
        assert target.is_standable(*feet)
        assert target.stair_at(feet) is None, "arriving does not take the player straight back"
        assert facing == "front"


def test_every_arrival_is_free_and_on_the_floor(taproom, rooms):
    for floor in (taproom, rooms):
        for name, (feet, _) in floor.entries.items():
            assert floor.is_standable(*feet), (floor.name, name)
            assert floor.stair_at(feet) is None, (floor.name, name)
    assert taproom.entry == taproom.entries["Entry"][0], "the door's entry is the one named Entry"


def test_everything_stands_on_the_floor(taproom, rooms):
    for floor in (taproom, rooms):
        for piece in floor.pieces:
            assert floor.floor.contains(piece.rect), (floor.name, piece.name)
        for door in floor.doors:
            assert floor.floor.contains(door.rect), (floor.name, door.name)
        for stair in floor.stairs:
            assert floor.floor.contains(stair.rect), (floor.name, stair.rect)


def test_the_taproom_is_walked_from_the_door_to_the_stair_but_not_behind_the_counter(taproom):
    spots = reachable(taproom, taproom.entry)
    assert any(taproom.stair_at(spot) for spot in spots), "the stair's foot is reached"
    assert tuple(map(round, taproom.entries["From_above"][0])) in spots or any(
        abs(x - taproom.entries["From_above"][0][0]) <= STEP and abs(y - taproom.entries["From_above"][0][1]) <= STEP
        for x, y in spots), "and from the stair back to the door"
    behind = pygame.Rect(fx(taproom, 8), fy(taproom, 0), 3 * 32, 2 * 32)
    assert not any(behind.collidepoint(spot) for spot in spots), "behind the counter is the innkeeper's"
    exit_gap = taproom.exits[0].rect
    assert any(exit_gap.collidepoint(spot) for spot in spots), "and out of the door again"


def test_the_guest_rooms_open_only_to_the_room_booked(rooms):
    start = rooms.entries["From_below"][0]
    doors = {door.name: door for door in rooms.doors}
    assert {door.lock for door in rooms.doors} == {PRIVATE, OCCUPIED, BOOKED_ROOM}
    yours = doors["Your Room"]
    bed = next(piece for piece in rooms.pieces if piece.use == "bed")
    inside = pygame.Rect(fx(rooms, 4), fy(rooms, 0), 4 * 32, 4 * 32 - 6)
    assert inside.contains(bed.rect), "the bed is in the player's room"
    all_shut = {door.id for door in rooms.doors}
    spots = reachable(rooms, start, shut=all_shut)
    assert not any(inside.collidepoint(spot) for spot in spots), "not booked: the room stays shut"
    assert any(rooms.stair_at(spot) for spot in spots), "the stair down is reached"
    spots = reachable(rooms, start, shut=all_shut - {yours.id})
    assert any(inside.collidepoint(spot) for spot in spots), "booked: the player walks in"
    for name, room in OTHER_ROOMS.items():
        assert doors[name].lock == OCCUPIED
        inside = room.move(rooms.floor.left, rooms.floor.top)
        assert not any(inside.collidepoint(spot) for spot in spots), f"{name} is someone else's"


def test_a_stair_is_taken_only_when_walked_into_its_way():
    stair = Stair(pygame.Rect(0, 0, 10, 10), "x")
    assert stair.walked_into((0, -1)) and not stair.walked_into((1, 0)) and not stair.walked_into((0, 1))
    assert Stair(pygame.Rect(0, 0, 10, 10), "x", enter="right").walked_into((1, 0))


def test_what_the_locks_say():
    assert why_shut(NONE) is None
    assert why_shut(BOOKED_ROOM) == SAYS[BOOKED_ROOM]
    assert why_shut(BOOKED_ROOM, room_booked=True) is None
    assert why_shut(OCCUPIED, room_booked=True) == SAYS[OCCUPIED], "another's room stays shut to a guest"
    assert why_shut(PRIVATE) == SAYS[PRIVATE]
    assert why_shut(OCCUPIED, says="Snoring.") == "Snoring."
    assert why_shut("a lock nobody knows") == LOCKED


class Inn:
    tavern_class = "middle"


class Shop:
    tavern_class = None


def test_an_inn_keeps_its_hours():
    assert (TAVERN_OPENS, TAVERN_CLOSES) == (6, 24)
    assert not is_open(Inn(), 5) and is_open(Inn(), 6) and is_open(Inn(), 23) and not is_open(Inn(), 0)
    assert is_open(Shop(), 3), "only inns keep hours"
    assert why_not_enter(Inn(), hour=12) is None
    assert why_not_enter(Inn(), hour=2) == SHUT_FOR_THE_NIGHT
    assert why_not_enter(Inn(), hour=2, has_room=True) is None, "the night porter lets a guest in"
    assert why_not_enter(Inn()) is None, "no hour given: no hours kept"
    assert NIGHT_PORTER


# --- G2: the taproom painted (griffin_pieces.py, written by paint_interiors.py, griffin_rooms.py and build_room.py)

def test_every_piece_in_the_taproom_has_its_picture(taproom):
    assert all(piece.image for piece in taproom.pieces), [p.name for p in taproom.pieces if not p.image]
    assert taproom.back_wall and taproom.wall_tops and taproom.edging
    hearth = taproom.piece_used_as("hearth")
    assert hearth is not None and hearth.glow, "the fireplace's fire burns after the light"


def test_the_flagstones_are_cut_from_their_sheet_by_place(taproom):
    import json
    catalog = json.load(open("assets/interiors/catalog.json", encoding="utf-8"))
    row = catalog["floors"]["flagstones"]["row"]
    w, h = catalog["floors"]["flagstones"]["by_place"]
    flags = {cell: rect for cell, (_, rect) in taproom.floor_tiles.items() if rect[1] // 32 == row}
    assert len(flags) >= 8, "by the fire and inside the door"
    for (col, row_), rect in flags.items():
        assert rect[0] // 32 == (row_ % h) * w + col % w, (col, row_)


def test_the_edging_lies_where_stone_meets_boards(taproom):
    pygame.init()
    edging = pygame.image.load(taproom.edging)
    flag_cells = {cell for cell, (_, rect) in taproom.floor_tiles.items() if rect[1] // 32 == 3}
    col, row = min(flag_cells, key=lambda c: (c[1], c[0]))          # the hearth's patch, its top-left tile
    above = (col * 32 + 16, row * 32 - 2)                             # just above it, on the boards beside
    if (col, row - 1) in taproom.floor_tiles:
        assert edging.get_at(above).a == 255
    inside = (col * 32 + 16, row * 32 + 16)
    assert edging.get_at(inside).a == 0, "nothing over the stone itself"


def test_the_slate_the_sconces_and_the_innkeeper(taproom):
    wall_top = taproom.floor.top - taproom.wall_height
    assert [u.use for u in taproom.wall_uses] == ["menu"]
    slate = taproom.wall_uses[0].rect
    assert wall_top <= slate.top and slate.bottom <= taproom.floor.top, "on the back wall's face"
    assert len(taproom.wall_candles) == 2
    assert all(wall_top <= y <= taproom.floor.top for _, y in taproom.wall_candles)
    keeper = taproom.figures[0]
    assert keeper.use == "counter" and os.path.isfile(keeper.picture_path())
    assert keeper.sprite == "commons_innkeeper", "an innkeeper of his own (build_tools/Figure_Restyler/innkeeper.py)"
    assert not os.path.isfile(os.path.join(os.path.dirname(keeper.picture_path()), "npc.json")),         "no profile: the town never sends him strolling"
    spots = reachable(taproom, taproom.entry)
    assert not any(abs(x - keeper.feet[0]) < 16 and abs(y - keeper.feet[1]) < 16 for x, y in spots), \
        "the player does not get to where the innkeeper stands"


# --- G3: the guest floor painted (griffin_guest_pieces.py, written by paint_interiors.py, griffin_rooms.py and
# build_room.py)

def test_every_piece_wall_and_door_on_the_guest_floor_has_its_pictures(rooms):
    assert all(piece.image for piece in rooms.pieces), [p.name for p in rooms.pieces if not p.image]
    assert sum(piece.kind == "partition" for piece in rooms.pieces) >= 12, "the inner walls cut low"
    assert all(door.shut_image and door.open_image for door in rooms.doors)
    assert rooms.back_wall and rooms.wall_tops


def test_the_player_has_one_bed_and_the_others_none(rooms):
    beds = [piece for piece in rooms.pieces if piece.use == "bed"]
    assert len(beds) == 1 and beds[0].name == "Your bed"
    assert not any(piece.use == "chest" for piece in rooms.pieces), "no chest of the player's at an inn"


def test_the_private_door_and_the_balcony_are_always_shut(rooms):
    walls = {door.name: door for door in rooms.doors if door.lock == PRIVATE}
    assert set(walls) == {"Door to the stair up", "Balcony door"}
    assert walls["Door to the stair up"].rect.top == rooms.floor.top, "in the back wall"
    assert walls["Balcony door"].rect.bottom == rooms.floor.bottom, "in the front wall"
    assert walls["Balcony door"].says
    assert why_shut(PRIVATE, room_booked=True, says=walls["Balcony door"].says) == walls["Balcony door"].says


def test_the_corridor_reaches_the_stair_the_private_door_and_every_door(rooms):
    spots = reachable(rooms, rooms.entries["From_below"][0], shut={door.id for door in rooms.doors})
    for door in rooms.doors:                     # a spot within 20 px in front of each door, on the corridor's side
        r = door.rect
        corridor_below = r.bottom < rooms.floor.top + 160          # the corridor runs at y 128 to 192
        front = pygame.Rect(r.left, r.bottom, r.width, 20) if corridor_below             else pygame.Rect(r.left, r.top - 20, r.width, 20)
        assert any(front.collidepoint(spot) for spot in spots), door.name


def test_the_kitchens_fire_shines_through_the_hatch_while_the_inn_is_awake(taproom):
    import datetime
    from src.models.interior.interior_light import KITCHEN_HOURS, kitchen_lit
    assert len(taproom.wall_glows) == 1
    x, y = taproom.wall_glows[0]
    assert taproom.floor.top - taproom.wall_height < y < taproom.floor.top, "on the back wall"
    assert KITCHEN_HOURS == (5, 24)
    day = datetime.datetime(1500, 3, 2)
    assert not kitchen_lit(day.replace(hour=4)) and kitchen_lit(day.replace(hour=5))
    assert kitchen_lit(day.replace(hour=23)) and not kitchen_lit(day.replace(hour=0))
