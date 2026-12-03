"""Going round the Grey Griffin (docs/interior_grey_griffin.md, G1; ui/helper_modules/building_entry.py):
in by its door in its hours, or at night only with a room booked; up the stair to the guest rooms and
down again; the doors there shut by their locks, the player's own let through while it is booked, opening with a door's sound as they come up to it
and shutting behind them; out of the
door from the taproom only; saved and loaded on the first floor; the stair's and the bed's menus; both
floors drawn."""
import datetime
from types import SimpleNamespace

import pygame
import pytest

from src.models.figurines.humans.player import MapPlayer
from src.models.interior.doorways import NIGHT_PORTER, SHUT_FOR_THE_NIGHT
from src.models.interior.interior_map import interior_named
from src.models.interior.locks import SAYS, BOOKED_ROOM, OCCUPIED
from src.models.map import INTERIOR_ZOOMS, Camera, GameMap
from src.ui.helper_modules import building_entry, interior_menus
from src.ui.helper_modules.building_entry import (
    Doorways, building_of, climb, enter_building, settle_doors,
)
from src.ui.layout_modules import interior_view
from src.ui.layout_modules.interior_view import draw_interior_view
from tests.fakes import FakeGameState

STEP = (4624.0, 4380.0)          # the inn's door step, out in the town
ENTRY = (4624.0, 4358.0)
NOON = datetime.datetime(1500, 3, 2, 12, 0)
NIGHT = datetime.datetime(1500, 3, 2, 2, 0)
DT = 1 / 60


@pytest.fixture(autouse=True)
def display():
    pygame.init()
    pygame.display.set_mode((1, 1))


def make_game(date=NOON, booked=False):
    game_map = GameMap.__new__(GameMap)          # only its interior part: no town map loaded
    game_map.map_player = MapPlayer(0, 0)
    game_map.interior = None
    game_map.outside_spot = None
    game_map.interior_camera = Camera(800, 600)
    game_map.interior_zoom_index = len(INTERIOR_ZOOMS) - 1
    game_map.interior_camera.set_zoom(INTERIOR_ZOOMS[-1])
    game_map.follow_camera = lambda: None
    game_map.reveal_around_player = lambda: None
    door = SimpleNamespace(is_usable=True, step=STEP, entry=ENTRY, direction="down", facing_out="front")
    house = SimpleNamespace(name="House_3", interior="grey_griffin", doors=[door], tavern_class="middle")
    game_map.tmx_map = SimpleNamespace(houses=[house])
    player = SimpleNamespace(rooms={"House_3": date + datetime.timedelta(hours=10)} if booked else {},
                             tiredness=0.0)
    game = SimpleNamespace(game_map=game_map, lost_sheep=SimpleNamespace(leading=False), door_sounds=[],
                           player=player)
    state = FakeGameState(date)
    state.game = game
    state.info_window = None
    state.active_house_menu = None
    state.farm_build = None
    state.tool = None
    return state, game_map, house


def walk_into_door(state, game_map, doorways):
    game_map.map_player.place_feet(ENTRY[0], ENTRY[1] + 4)
    game_map.map_player.set_movement(0, -1)
    doorways.update(state)


def walk_up_into_stair(state, game_map, doorways):
    stair = game_map.interior.stairs[0]
    game_map.map_player.place_feet(stair.rect.centerx, stair.rect.bottom - 2)
    game_map.map_player.set_movement(0, -1)
    doorways.update(state)


def test_the_inn_is_gone_into_by_day():
    state, game_map, house = make_game()
    walk_into_door(state, game_map, Doorways([house]))
    assert game_map.interior is interior_named("grey_griffin")
    assert state.warnings == []


def test_at_night_the_inn_lets_in_only_a_guest():
    state, game_map, house = make_game(NIGHT)
    walk_into_door(state, game_map, Doorways([house]))
    assert not game_map.inside and state.warnings == [SHUT_FOR_THE_NIGHT]
    state, game_map, house = make_game(NIGHT, booked=True)
    walk_into_door(state, game_map, Doorways([house]))
    assert game_map.inside and state.warnings == [NIGHT_PORTER]


def test_up_the_stair_and_down_again_and_out_of_the_door():
    state, game_map, house = make_game()
    doorways = Doorways([house])
    walk_into_door(state, game_map, doorways)
    walk_up_into_stair(state, game_map, doorways)
    rooms = interior_named("grey_griffin_rooms")
    assert game_map.interior is rooms
    assert game_map.map_player.feet == rooms.entries["From_below"][0]
    assert game_map.map_player.animator.current_direction == "front"
    assert game_map.town_feet == STEP, "still at the inn's door in the town"
    assert building_of(game_map) is house, "the first floor is the same building"
    walk_up_into_stair(state, game_map, doorways)
    taproom = interior_named("grey_griffin")
    assert game_map.interior is taproom
    assert game_map.map_player.feet == taproom.entries["From_above"][0]
    # and out through the front wall
    gap = taproom.exits[0].rect
    game_map.map_player.place_feet(gap.centerx, taproom.floor.bottom - 2)
    game_map.map_player.set_movement(0, 1)
    for _ in range(120):
        game_map.update(DT, state.date)
        doorways.update(state)
        if not game_map.inside:
            break
    assert not game_map.inside and game_map.map_player.feet == STEP


def test_brushing_past_the_stairs_foot_does_not_climb_it():
    state, game_map, house = make_game()
    doorways = Doorways([house])
    enter_building(state, house)
    stair = game_map.interior.stairs[0]
    game_map.map_player.place_feet(stair.rect.centerx, stair.rect.bottom - 2)
    game_map.map_player.set_movement(1, 0)
    doorways.update(state)
    assert game_map.interior.name == "grey_griffin"


def test_the_guest_rooms_doors_shut_by_their_locks():
    state, game_map, house = make_game()
    enter_building(state, house)
    climb(state, game_map.interior.stairs[0])
    rooms = game_map.interior
    yours = next(door for door in rooms.doors if door.lock == BOOKED_ROOM)
    assert rooms.shut_doors == {door.id for door in rooms.doors}, "nothing booked: every door shut"
    state.game.player.rooms["House_3"] = state.date + datetime.timedelta(hours=5)
    settle_doors(state)
    assert yours.id not in rooms.shut_doors and len(rooms.shut_doors) == len(rooms.doors) - 1


def test_your_door_opens_as_you_come_up_to_it_and_shuts_behind_you_with_its_sound(monkeypatch):
    state, game_map, house = make_game(booked=True)
    doorways = Doorways([house])
    enter_building(state, house)
    climb(state, game_map.interior.stairs[0])
    rooms = game_map.interior
    yours = next(door for door in rooms.doors if door.lock == BOOKED_ROOM)
    played = []
    monkeypatch.setattr(building_entry, "_play", lambda sounds: played.append(sounds))
    player = game_map.map_player
    far = (yours.rect.centerx, yours.rect.bottom + 60)
    player.place_feet(*far)
    doorways.update(state)
    assert yours.id not in rooms.open_doors and yours.id not in rooms.shut_doors, "shut, but not locked"
    assert played == []
    player.place_feet(yours.rect.centerx, yours.rect.bottom + 8)          # up to it
    doorways.update(state)
    assert yours.id in rooms.open_doors and len(played) == 1
    doorways.update(state)
    assert len(played) == 1, "one sound for opening it"
    player.place_feet(yours.rect.centerx, yours.rect.bottom + building_entry.OPEN_REACH_PX + 18)
    doorways.update(state)
    assert yours.id in rooms.open_doors, "not shut again at once, a step back"
    player.place_feet(*far)
    doorways.update(state)
    assert yours.id not in rooms.open_doors and len(played) == 2, "shut behind them, with a sound"


def test_a_locked_door_never_opens_however_near():
    state, game_map, house = make_game()
    enter_building(state, house)
    climb(state, game_map.interior.stairs[0])
    rooms = game_map.interior
    yours = next(door for door in rooms.doors if door.lock == BOOKED_ROOM)
    game_map.map_player.place_feet(yours.rect.centerx, yours.rect.bottom + 4)
    settle_doors(state)
    assert yours.id in rooms.shut_doors and yours.id not in rooms.open_doors


def test_pushing_a_shut_door_says_why_once():
    state, game_map, house = make_game()
    doorways = Doorways([house])
    enter_building(state, house)
    climb(state, game_map.interior.stairs[0])
    rooms = game_map.interior
    occupied = next(door for door in rooms.doors if door.lock == OCCUPIED and not door.says)
    player = game_map.map_player
    player.place_feet(occupied.rect.centerx, occupied.rect.bottom + 15)   # in the corridor, under the door
    player.set_movement(0, -1)
    doorways.update(state)
    doorways.update(state)
    assert state.warnings == [SAYS[OCCUPIED]]
    player.set_movement(0, 0)
    doorways.update(state)
    player.set_movement(0, -1)
    doorways.update(state)
    assert state.warnings == [SAYS[OCCUPIED]] * 2


def test_a_game_saved_on_the_first_floor_is_loaded_there():
    state, game_map, house = make_game()
    enter_building(state, house)
    climb(state, game_map.interior.stairs[0])
    feet = game_map.map_player.feet
    saved = game_map.interior_to_save()
    assert saved["name"] == "grey_griffin_rooms" and saved["outside"][:2] == list(STEP)
    game_map.restore_interior(None)
    game_map.restore_interior(saved)
    assert game_map.interior.name == "grey_griffin_rooms"
    assert game_map.map_player.feet == feet and game_map.town_feet == STEP


def test_the_stair_and_the_bed_offer_what_they_do():
    state, game_map, house = make_game()
    enter_building(state, house)
    state.game.rooms = SimpleNamespace()
    stair_use = next(u for u in interior_menus.usables(game_map.interior) if u.kind == "stairs")
    assert [name for name, _ in interior_menus.options_for(state, stair_use)] == [interior_menus.UPSTAIRS]
    climb(state, game_map.interior.stairs[0])
    bed = next(u for u in interior_menus.usables(game_map.interior) if u.kind == "bed")
    assert interior_menus.options_for(state, bed) == [], "no rest in a room not booked"
    state.game.player.rooms["House_3"] = state.date + datetime.timedelta(hours=5)
    assert [name for name, _ in interior_menus.options_for(state, bed)] == [interior_menus.REST]
    down = next(u for u in interior_menus.usables(game_map.interior) if u.kind == "stairs")
    assert [name for name, _ in interior_menus.options_for(state, down)] == [interior_menus.DOWNSTAIRS]


@pytest.mark.parametrize("floor", ["grey_griffin", "grey_griffin_rooms"])
def test_both_floors_are_drawn(monkeypatch, floor):
    monkeypatch.setattr(interior_view, "draw_effect_circles", lambda *a, **k: None)
    monkeypatch.setattr(interior_view, "draw_drowsy_view", lambda *a, **k: None)
    state, game_map, house = make_game()
    enter_building(state, house)
    if floor != "grey_griffin":
        climb(state, game_map.interior.stairs[0])
    state.game.player = None
    screen = pygame.Surface((1810, 960))
    draw_interior_view(screen, game_map, pygame.Rect(0, 0, 1810, 960), state)
    assert game_map.interior.name == floor


def test_the_counter_the_innkeeper_and_the_slate_offer_the_menu_and_a_room(monkeypatch):
    state, game_map, house = make_game()
    enter_building(state, house)
    state.game.rooms = SimpleNamespace()
    opened = []
    from src.ui.helper_modules import room_booking_window, tavern_menu_window
    monkeypatch.setattr(tavern_menu_window, "open_tavern_menu", lambda gs, h: opened.append(("menu", h)))
    monkeypatch.setattr(room_booking_window, "open_room_booking", lambda gs, h: opened.append(("room", h)))
    found = {}
    for usable in interior_menus.usables(game_map.interior):
        found.setdefault(usable.kind, []).append(usable)
    names = {kind: [[n for n, _ in interior_menus.options_for(state, u)] for u in found[kind]]
             for kind in ("counter", "menu")}
    both = [interior_menus.DAILY_MENU, interior_menus.BOOK_ROOM]
    assert all(options == both for options in names["counter"]), "the counter's pieces and the innkeeper"
    assert any(u.name == "Innkeeper" for u in found["counter"])
    assert names["menu"] == [[interior_menus.DAILY_MENU]]
    for name, act in interior_menus.options_for(state, found["counter"][0]):
        act()
    assert opened == [("menu", house), ("room", house)]


def test_the_taproom_is_drawn_from_its_pictures():
    from src.ui.layout_modules.interior_view import art_for
    art = art_for(interior_named("grey_griffin"))
    assert art.floor is not None and art.back_wall is not None and art.wall_tops is not None
    assert not art.boxes, "every piece has its picture"
    assert len(art.glows) == 1, "the fire"
    assert len(art.candles) == 7, "two sconces, the lantern, four tables' candles"
    keeper = interior_named("grey_griffin").figures[0]
    assert any(figure is keeper and abs(sort_y - keeper.feet[1]) < 0.5 and sprite.surface.get_height() == 56
               for figure, sort_y, sprite in art.figures), "the innkeeper stands as tall as the player"


def test_the_guest_floor_is_drawn_from_its_pictures():
    from src.ui.layout_modules.interior_view import art_for
    art = art_for(interior_named("grey_griffin_rooms"))
    assert art.floor is not None and art.back_wall is not None and art.wall_tops is not None
    assert not art.boxes, "every piece has its picture"
    assert all(shut is not None and opened is not None for _, shut, opened in art.doors)
    assert len(art.candles) == 3, "the sconce by the private door, the stool by your bed, the best room's table"
