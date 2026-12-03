"""The seats of a room (models/interior/seats.py): read from the catalog, turned to the nearest table not behind a
wall, tucked under a table in front, drawn just after their piece or just before it facing away, and the
free one nearest the player."""
import pygame
import pytest

from src.models.interior.interior_map import Piece, interior_named
from src.models.interior.seats import (
    SORT_STEP, TABLE_REACH, face_table, free_seat_near, seats_of, seats_on,
)


@pytest.fixture(autouse=True)
def display():
    pygame.init()
    pygame.display.set_mode((1, 1))


def by_piece(room, name):
    return [s for s in seats_of(room) if room.pieces[s.piece].name == name]


def test_every_room_with_seating_has_its_seats():
    assert len(seats_of(interior_named("grey_griffin"))) == 25
    assert len(seats_of(interior_named("church"))) == 8 + 10 * 4         # the choir's stalls and ten pews (two give way to the south door)
    assert len(seats_of(interior_named("farmhouse"))) == 3
    assert len(seats_of(interior_named("grey_griffin_rooms"))) == 5


def test_seats_are_numbered_the_same_every_time():
    room = interior_named("grey_griffin")
    assert [s.index for s in seats_of(room)] == list(range(len(seats_of(room))))
    assert seats_of(room)[7].key == "grey_griffin:7"


def test_a_bench_behind_a_table_faces_the_room_with_its_legs_under_the_table():
    room = interior_named("grey_griffin")
    table = next(p for p in room.pieces if p.name == "Table" and p.rect.width == 150)
    behind = [s for s in by_piece(room, "Bench") if s.hip[1] < table.rect.top and abs(s.hip[0] - table.rect.centerx) < 80]
    in_front = [s for s in by_piece(room, "Bench") if s.hip[1] > table.rect.bottom and abs(s.hip[0] - table.rect.centerx) < 80]
    assert behind and in_front
    assert all(s.facing == "front" and s.tucked for s in behind)
    assert all(s.facing == "back" and not s.tucked for s in in_front)


def test_stools_turn_to_the_table_any_way():
    room = interior_named("grey_griffin")
    round_table = next(p for p in room.pieces if p.name == "Round table")
    ways = {}
    for seat in by_piece(room, "Stool"):
        if seat.hip[1] > round_table.rect.bottom + 20:
            continue                                     # the one at the table for two, further down
        if seat.hip[0] < round_table.rect.left:
            ways.setdefault("west", set()).add(seat.facing)
        elif seat.hip[0] > round_table.rect.right:
            ways.setdefault("east", set()).add(seat.facing)
        else:
            ways.setdefault("south", set()).add(seat.facing)
    assert ways["west"] == {"right"} and ways["east"] == {"left"} and ways["south"] == {"back"}


def test_a_table_behind_a_wall_is_not_faced():
    rooms = interior_named("grey_griffin_rooms")
    # the landing's bench: the table for two is across the guest room's wall
    for seat in by_piece(rooms, "Bench"):
        assert seat.facing == "front" and not seat.tucked
    chair = by_piece(rooms, "Chair")[0]
    assert chair.facing == "left"                       # its own table is beside it, in the same room


def test_face_table_only_within_reach_and_bench_seats_never_sideways():
    table = Piece("Table", pygame.Rect(100, 100, 40, 12), table=True)
    assert face_table((60, 110), [table]) == "right"
    assert face_table((60, 110), [table], sideways=False) == "back"   # the table is up the room from it
    assert face_table((100 - TABLE_REACH - 10, 106), [table]) is None
    wall = pygame.Rect(70, 0, 6, 300)
    assert face_table((60, 110), [table], walls=[wall]) is None


def test_pews_and_the_settle_face_away_and_are_drawn_before_their_piece():
    church = interior_named("church")
    for seat in by_piece(church, "Pew"):
        piece = church.pieces[seat.piece]
        assert seat.facing == "back"
        assert piece.sort_y - SORT_STEP - 0.01 < seat.sort_y < piece.sort_y     # its back hides them from the hips
    griffin = interior_named("grey_griffin")
    assert {s.facing for s in by_piece(griffin, "Settle")} == {"back"}


def test_a_seat_facing_the_viewer_is_drawn_after_its_piece_and_the_stalls_desk_over_it():
    church = interior_named("church")
    stalls = by_piece(church, "Choir stalls")
    assert {s.facing for s in stalls} == {"left", "right"}
    for seat in stalls:
        piece = church.pieces[seat.piece]
        assert seat.sort_y > piece.sort_y
        assert seat.cover is not None and seat.image == piece.image
    room = interior_named("grey_griffin")
    for seat in by_piece(room, "Stool"):
        piece = room.pieces[seat.piece]
        assert (seat.sort_y < piece.sort_y) == (seat.facing == "back")


def test_a_sitter_beside_a_table_is_drawn_after_it_and_its_lower_part_over_them():
    room = interior_named("grey_griffin")
    beside = [s for s in by_piece(room, "Stool") if s.facing in ("left", "right")]
    assert beside
    for seat in beside:
        table = next(p for p in room.pieces if p.table and p.image == seat.image)
        assert seat.sort_y > table.sort_y                 # the table's top stays behind the head
        assert seat.cover[1] == round(seat.hip[1])        # the table from the hips down hides the knees
        assert seat.cover_source[1] == round(seat.hip[1]) - round(table.image_pos[1])


def test_seats_on_and_the_free_one_nearest():
    room = interior_named("grey_griffin")
    bench = next(p for p in room.pieces if p.name == "Bench")
    seats = seats_on(room, bench)
    assert len(seats) == 5 and all(room.pieces[s.piece] is bench for s in seats)
    right_end = (seats[-1].hip[0] + 5, seats[-1].hip[1] + 20)
    assert free_seat_near(seats, right_end) == seats[-1]
    assert free_seat_near(seats, right_end, taken=[seats[-1].key]) == seats[-2]
    assert free_seat_near(seats, right_end, taken=[s.key for s in seats]) is None
