"""The player sitting down inside (ui/helper_modules/interior_menus.py, models/map.py's GameMap.sit): a seat's menu,
the free seat nearest them taken, any step or leaving the room getting them up, a full bench refused, and the
room drawn with them and the townsfolk sitting (ui/layout_modules/interior_view.py)."""
import datetime
from types import SimpleNamespace

import pygame
import pytest

from src.models.interior.interior_map import interior_named
from src.models.interior.seated_folk import PlayerSitting
from src.models.interior.seats import seats_on
from src.models.map import GameMap
from src.ui.helper_modules import interior_menus as menus
from src.ui.layout_modules import interior_view as view
from tests.fakes import FakeGameState

EVENING = datetime.datetime(1500, 1, 3, 20, 0)
NIGHT = datetime.datetime(1500, 1, 3, 3, 0)          # the inn's taproom empty


@pytest.fixture(autouse=True)
def display():
    pygame.init()
    pygame.display.set_mode((1, 1))


class Player:
    """What sitting asks of the player: where they stand, their movement and their facing."""

    def __init__(self, feet):
        self.feet = feet
        self.x, self.y, self.width, self.height = feet[0] - 16, feet[1] - 52, 32, 52
        self.vel_x = self.vel_y = 0.0
        self.animator = SimpleNamespace(frames={"front": 1, "back": 1, "left": 1, "right": 1},
                                        current_direction="front", get_current_frame=lambda: None,
                                        get_current_source_frame=lambda: None)
        self.updated = 0

    def set_movement(self, dx, dy):
        self.vel_x, self.vel_y = dx, dy

    def stop_footstep_sound(self):
        pass

    def update(self, dt, room):
        self.updated += 1


def game_map_in(room_name, feet):
    """A GameMap with only what sitting uses: the room, the player, their seat and the day's log."""
    game_map = GameMap.__new__(GameMap)
    game_map.interior = interior_named(room_name)
    game_map.map_player = Player(feet)
    game_map.seated = None
    game_map.sitting_log = PlayerSitting()
    game_map._clock = None
    game_map.outside_spot = None
    return game_map


def state_for(game_map, moment=NIGHT):
    state = FakeGameState()
    state.game = SimpleNamespace(game_map=game_map, rooms=None)
    state.date = moment
    state.hints = []
    state.show_hint = lambda text: state.hints.append(text)
    return state


def bench_of(room):
    return next(p for p in room.pieces if p.name == "Bench")


def test_a_bench_offers_sit_down_and_a_pew_keeps_its_words():
    griffin = interior_named("grey_griffin")
    assert any(u.kind == "seat" and u.target.name == "Bench" for u in menus.usables(griffin))
    game_map = game_map_in("church", (240, 460))
    church = game_map.interior
    pew = next(u for u in menus.usables(church) if u.kind == "seat" and u.name == "Pew")
    labels = [label for label, _ in menus.options_for(state_for(game_map), pew)]
    assert labels == [menus.SIT, menus.LOOK]


def test_sitting_takes_the_free_seat_nearest_and_turns_the_player_its_way():
    room = interior_named("grey_griffin")
    bench = bench_of(room)
    seats = seats_on(room, bench)
    game_map = game_map_in("grey_griffin", (seats[-1].hip[0] + 3, bench.rect.top - 6))
    state = state_for(game_map)
    assert menus.sit_down(state, bench)
    assert game_map.seated.seat == seats[-1]
    assert game_map.map_player.animator.current_direction == seats[-1].facing == "front"
    assert game_map.sitting_log.blocked("grey_griffin", NIGHT.date()) == [(seats[-1].index, 3.0, 24.0)]
    # now its menu gets them up
    usable = next(u for u in menus.usables(room) if u.target is bench)
    labels = dict(menus.options_for(state, usable))
    assert list(labels) == [menus.STAND]
    labels[menus.STAND]()
    assert game_map.seated is None


def test_a_step_gets_the_player_up_and_leaving_too():
    room = interior_named("grey_griffin")
    bench = bench_of(room)
    game_map = game_map_in("grey_griffin", (bench.rect.centerx, bench.rect.top - 6))
    state = state_for(game_map)
    menus.sit_down(state, bench)
    GameMap.update(game_map, 0.016, NIGHT + datetime.timedelta(minutes=5))
    assert game_map.seated is not None                    # sitting still stays sitting
    game_map.map_player.set_movement(1.0, 0.0)
    GameMap.update(game_map, 0.016, NIGHT + datetime.timedelta(minutes=10))
    assert game_map.seated is None
    assert (game_map.map_player.vel_x, game_map.map_player.vel_y) == (0.0, 0.0)   # the step only gets them up
    seat, start, end = game_map.sitting_log.blocked("grey_griffin", NIGHT.date())[0]
    assert (start, round(end, 3)) == (3.0, round(3 + 10 / 60, 3))
    menus.sit_down(state, bench)
    GameMap.leave_interior(game_map)
    assert game_map.seated is None


def test_a_full_bench_is_refused():
    room = interior_named("grey_griffin")
    bench = bench_of(room)
    game_map = game_map_in("grey_griffin", (bench.rect.centerx, bench.rect.top - 6))
    state = state_for(game_map, EVENING)
    taken = [s.index for s in seats_on(room, bench)]
    original = menus.taken_seats
    menus.taken_seats = lambda gs: taken
    try:
        assert not menus.sit_down(state, bench)
    finally:
        menus.taken_seats = original
    assert game_map.seated is None and state.hints == [menus.ALL_TAKEN]


def test_the_room_draws_the_crowd_and_the_player_sitting():
    room = interior_named("grey_griffin")
    sitters = view.room_sitters(room, EVENING)
    assert sitters and not any(is_player for _, _, is_player in sitters)
    assert view.room_sitters(room, NIGHT) == []
    picture = view.room_picture(room, EVENING, 1, sitters=sitters)
    empty = view.room_picture(room, EVENING, 1)
    seat, pose, _ = sitters[0]
    x, y = round(seat.hip[0]), round(seat.hip[1] - pose.hip[1] / 2)        # the sitter's chest
    assert picture.get_at((x, y)) != empty.get_at((x, y))


def test_the_player_is_drawn_on_his_seat_and_nobody_else_is_put_there():
    from src.models.figurines.humans.player import MapPlayer
    room = interior_named("grey_griffin")
    bench = bench_of(room)
    game_map = game_map_in("grey_griffin", (bench.rect.centerx, bench.rect.top - 6))
    player = MapPlayer(0, 0)
    player.place_feet(*game_map.map_player.feet)
    game_map.map_player = player
    menus.sit_down(state_for(game_map, EVENING), bench)
    sitters = view.room_sitters(room, EVENING, game_map)
    mine = [s for s, _, is_player in sitters if is_player]
    assert mine == [game_map.seated.seat]
    assert sum(1 for s, _, _ in sitters if s.key == mine[0].key) == 1
