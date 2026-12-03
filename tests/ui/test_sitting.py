"""The player sitting down inside (ui/helper_modules/interior_menus.py, models/map.py's GameMap.sit): a seat's menu,
the free seat nearest them taken, any step or leaving the room getting them up, a full bench refused, and the
room drawn with them and the townsfolk sitting (ui/layout_modules/interior_view.py)."""
import datetime
import math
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
    from src.models.map import Camera
    game_map.interior_camera = Camera(1800, 1000)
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


# --- walking in and out, chatting, the circle -------------------------------------------------------------

def a_visit(room):
    """Someone who comes to the inn this evening, their seat's way and how long it takes to walk."""
    from src.models.interior.walkways import length, walkways_of
    crowd = view.crowd_of(room)
    presence = next(p for p in crowd.at(EVENING, linger=1.0) if 17 < p.arrive and p.leave < 23.5)
    seat = seats_of_room(room)[presence.seat]
    minutes = length(walkways_of(room).route(seat.hip)) / view.WALK_PX_PER_MINUTE
    return presence, seat, minutes


def seats_of_room(room):
    from src.models.interior.seats import seats_of
    return seats_of(room)


def at_hour(hour):
    return datetime.datetime.combine(EVENING.date(), datetime.time()) + datetime.timedelta(hours=hour)


def where(room, presence, hour):
    folk, walkers = view.room_people(room, at_hour(hour))
    sitting = [f for f in folk if f.folder == presence.who and f.presence == presence]
    walking = [w for w in walkers if w.folder == presence.who]
    return sitting, walking


def test_townsfolk_walk_in_from_the_door_sit_and_walk_out_again():
    room = interior_named("grey_griffin")
    presence, seat, minutes = a_visit(room)
    from src.models.interior.walkways import walkways_of
    door = walkways_of(room).door
    # just come in: in the door's gap, still fading in
    sitting, walking = where(room, presence, presence.arrive + 0.2 / 60)
    assert not sitting and len(walking) == 1
    assert walking[0].alpha < 1 and walking[0].feet[1] > room.floor.bottom - 30
    # halfway: walking, seen whole
    sitting, walking = where(room, presence, presence.arrive + minutes / 120)
    assert not sitting and walking[0].alpha == 1.0
    # there: sitting on the seat
    sitting, walking = where(room, presence, presence.arrive + (minutes + 1) / 60)
    assert sitting and not walking and sitting[0].seat == seat
    # got up: walking back out, towards the door
    sitting, walking = where(room, presence, presence.leave + minutes / 120)
    assert not sitting and len(walking) == 1
    assert walking[0].facing in ("front", "left", "right")
    near_door = where(room, presence, presence.leave + (minutes - 0.1) / 60)[1][0]
    assert math.dist(near_door.feet, door) < math.dist(walking[0].feet, door)
    # gone
    assert where(room, presence, presence.leave + (minutes + 1) / 60) == ([], [])


def test_walkers_are_drawn_with_their_walk():
    room = interior_named("grey_griffin")
    presence, seat, minutes = a_visit(room)
    moment = at_hour(presence.arrive + minutes / 120)
    folk, walkers = view.room_people(room, moment)
    assert walkers and view.walk_frames(walkers[0].folder, walkers[0].facing)
    with_them = view.room_picture(room, moment, 1, walkers=walkers)
    without = view.room_picture(room, moment, 1)
    x, y = round(walkers[0].feet[0]), round(walkers[0].feet[1] - 20)
    assert with_them.get_at((x, y)) != without.get_at((x, y))


def test_a_seat_someone_walks_to_is_taken():
    room = interior_named("grey_griffin")
    presence, seat, minutes = a_visit(room)
    game_map = game_map_in("grey_griffin", (0, 0))
    state = state_for(game_map, at_hour(presence.arrive + minutes / 120))
    assert presence.seat in menus.taken_seats(state)


def test_a_townsperson_sitting_can_be_chatted_to_until_they_leave():
    room = interior_named("grey_griffin")
    presence, seat, minutes = a_visit(room)
    game_map = game_map_in("grey_griffin", (seat.hip[0], seat.hip[1] + 24))
    state = state_for(game_map, at_hour(presence.arrive + (minutes + 1) / 60))
    state.screen = pygame.Surface((1920, 1080))
    state.map_view_rect = pygame.Rect(0, 0, 1800, 1000)
    state.info_window = None
    usable = menus.folk_at(state, (seat.hip[0], seat.hip[1] - 20))
    assert usable is not None and usable.kind == "folk"
    from src.ui.helper_modules.room_speech import RoomSpeech, folk_profile
    assert usable.name == folk_profile(presence.who).name
    assert [label for label, _ in menus.options_for(state, usable)] == [menus.CHAT]
    dict(menus.options_for(state, usable))[menus.CHAT]()
    assert isinstance(state.info_window, RoomSpeech)
    assert usable.target.still_there()
    state.date = at_hour(presence.leave + 0.01)
    assert not usable.target.still_there()


def test_a_profile_by_the_sprite_folder():
    from src.ui.helper_modules.room_speech import folk_line, folk_profile
    butcher = folk_profile("trader_butcher")
    assert (butcher.name, butcher.standing, butcher.is_trader) == ("Hugo", "Butcher", True)
    mechthild = folk_profile("commons_mechthild")
    assert (mechthild.name, mechthild.standing, mechthild.gender) == ("Mechthild", "Commoner", "female")
    import random
    line = folk_line(mechthild, random.Random(3))
    assert line and "{spouse}" not in line


def test_sitting_shows_its_circle():
    from src.ui.layout_modules.effect_circles import player_effects
    room = interior_named("grey_griffin")
    bench = bench_of(room)
    game_map = game_map_in("grey_griffin", (bench.rect.centerx, bench.rect.top - 6))
    game = SimpleNamespace(game_map=game_map, player=SimpleNamespace(tiredness=0.6, meal=None))
    assert "seated" not in [e.key for e in player_effects(game, NIGHT)]
    menus.sit_down(state_for(game_map), bench)
    effect = next(e for e in player_effects(game, NIGHT) if e.key == "seated")
    assert not effect.harmful and "bench" in " ".join(effect.lines)
