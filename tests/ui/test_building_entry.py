"""Going into a building and out again (ui/helper_modules/building_entry.py, GameMap's interior part,
ui/layout_modules/interior_view.py): walked into by the door of a home the player owns, locked to anyone
else, left by the gap in the front wall back onto the door's step, a building of two doors (the church)
come into where each door is and left by either, saved and loaded inside, drawn centred in the view."""
from types import SimpleNamespace

import pygame
import pytest

from src.models.figurines.humans.player import MapPlayer
from src.models.interior.doorways import LEADING, LOCKED
from src.models.interior.interior_map import EXIT_DEPTH, interior_named
from src.models.map import INTERIOR_ZOOMS, Camera, GameMap
from src.ui.helper_modules import building_entry
from src.ui.helper_modules.building_entry import (
    ENTER_OPTION, NOT_WHILE_BUILDING, Doorways, can_offer_enter, enter_building, leave_building,
)
from src.ui.layout_modules import interior_view
from src.ui.layout_modules.interior_view import draw_interior_view, place_camera
from tests.fakes import FakeGameState

STEP = (1000.0, 1064.0)          # the Farmhouse's door, out in the town
ENTRY = (1000.0, 1042.0)
DT = 1 / 60


@pytest.fixture(autouse=True)
def display():
    pygame.init()
    pygame.display.set_mode((1, 1))


def make_game(owned=True, leading=False):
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
    house = SimpleNamespace(name="House_22", interior="farmhouse", doors=[door], buy_price=900, is_owned=owned)
    game = SimpleNamespace(game_map=game_map, lost_sheep=SimpleNamespace(leading=leading), door_sounds=[])
    state = FakeGameState()
    state.game = game
    state.info_window = None
    state.active_house_menu = None
    state.farm_build = None
    state.tool = "axe"
    return state, game_map, house


def walk_into_door(state, game_map, doorways):
    game_map.map_player.place_feet(ENTRY[0], ENTRY[1] + 4)
    game_map.map_player.set_movement(0, -1)
    doorways.update(state)


def test_walking_into_the_door_of_ones_home_goes_in():
    state, game_map, house = make_game()
    doorways = Doorways([house])
    walk_into_door(state, game_map, doorways)
    assert game_map.inside and game_map.interior is interior_named("farmhouse")
    assert game_map.map_player.feet == game_map.interior.entry
    assert game_map.map_player.animator.current_direction == "back"
    assert game_map.town_feet == STEP, "in the town, the player is at the door"
    assert game_map.active_map is game_map.interior
    assert state.tool is None, "tools are put away at the door"


def test_a_locked_door_says_so_once_while_pushed():
    state, game_map, house = make_game(owned=False)
    doorways = Doorways([house])
    walk_into_door(state, game_map, doorways)
    walk_into_door(state, game_map, doorways)
    assert not game_map.inside
    assert state.warnings == [LOCKED]
    game_map.map_player.place_feet(ENTRY[0], ENTRY[1] + 60)        # stepped away, and back
    doorways.update(state)
    walk_into_door(state, game_map, doorways)
    assert state.warnings == [LOCKED, LOCKED]


def test_flip_stays_outside():
    state, game_map, house = make_game(leading=True)
    walk_into_door(state, game_map, Doorways([house]))
    assert not game_map.inside and state.warnings == [LEADING]


def test_walking_out_through_the_front_wall_comes_out_on_the_doorstep():
    state, game_map, house = make_game()
    doorways = Doorways([house])
    walk_into_door(state, game_map, doorways)
    interior = game_map.interior
    gap = interior.exits[0].rect
    game_map.map_player.place_feet(gap.centerx, interior.floor.bottom - 2)
    game_map.map_player.set_movement(0, 1)
    for _ in range(120):
        game_map.update(DT, state.date)
        doorways.update(state)
        if not game_map.inside:
            break
    assert not game_map.inside
    assert game_map.map_player.feet == STEP
    assert game_map.map_player.animator.current_direction == "front"
    assert game_map.outside_spot is None and game_map.town_feet == STEP


def church_game():
    """The church, with its two doors on the town map: the south door (418) and the west door (419)."""
    state, game_map, _ = make_game()
    south = SimpleNamespace(id=418, is_usable=True, step=(500.0, 564.0), entry=(500.0, 542.0), direction="down",
                            facing_out="front")
    west = SimpleNamespace(id=419, is_usable=True, step=(300.0, 400.0), entry=(322.0, 400.0), direction="left",
                           facing_out="left")
    church = SimpleNamespace(name="Church", interior="church", doors=[south, west])
    game_map.tmx_map = SimpleNamespace(houses=[church])
    return state, game_map, church, south, west


def walk_out(state, game_map, doorways, start, way):
    game_map.map_player.place_feet(*start)
    game_map.map_player.set_movement(*way)
    for _ in range(120):
        game_map.update(DT, state.date)
        doorways.update(state)
        if not game_map.inside:
            break


@pytest.mark.parametrize("door_id, wall, facing", [(418, "right", "left"), (419, "front", "back")])
def test_each_door_of_a_building_comes_in_where_it_is(door_id, wall, facing):
    state, game_map, church, south, west = church_game()
    door = south if door_id == 418 else west
    if door.direction == "left":                    # walking east into the tower's west face
        game_map.map_player.place_feet(door.entry[0] - 4, door.entry[1])
        game_map.map_player.set_movement(1, 0)
    else:                                           # walking north into the nave's south wall
        game_map.map_player.place_feet(door.entry[0], door.entry[1] + 4)
        game_map.map_player.set_movement(0, -1)
    Doorways([church]).update(state)
    interior = game_map.interior
    assert interior is interior_named("church")
    assert game_map.map_player.feet == interior.arrival_by(door_id)[0]
    assert game_map.map_player.animator.current_direction == facing
    assert interior.exit_to(door_id).wall == wall and game_map.town_feet == door.step


def test_in_by_the_west_door_and_out_by_the_south_door():
    state, game_map, church, south, west = church_game()
    assert enter_building(state, church, west)
    interior = game_map.interior
    gap = interior.exit_to(418).rect
    walk_out(state, game_map, Doorways([church]), (interior.floor.right - 20, gap.centery + 7), (1, 0))
    assert not game_map.inside
    assert game_map.map_player.feet == south.step, "out on the south door's step, not the west door's"
    assert game_map.map_player.animator.current_direction == "front"


def test_enter_from_the_menu_takes_the_door_nearest_the_player():
    state, game_map, church, south, west = church_game()
    game_map.map_player.place_feet(310.0, 410.0)
    assert enter_building(state, church)
    assert game_map.town_feet == west.step


def test_the_house_menu_offers_enter_only_where_the_player_may_go_in():
    state, _, house = make_game()
    assert can_offer_enter(state, house)
    assert ENTER_OPTION == "Enter"
    house.is_owned = False
    assert not can_offer_enter(state, house)
    house.is_owned = True
    assert not can_offer_enter(state, SimpleNamespace(interior="", doors=house.doors))
    state.farm_build = object()
    assert not can_offer_enter(state, house)
    assert not enter_building(state, house) and state.warnings == [NOT_WHILE_BUILDING]


def test_a_game_saved_inside_is_loaded_inside():
    state, game_map, house = make_game()
    assert game_map.interior_to_save() is None, "outside, nothing to save"
    enter_building(state, house)
    game_map.map_player.place_feet(250, 250)
    saved = game_map.interior_to_save()
    assert saved == {"name": "farmhouse", "feet": [250.0, 250.0], "outside": [STEP[0], STEP[1], "front"]}
    leave_building(state)
    game_map.restore_interior(saved)
    assert game_map.inside and game_map.map_player.feet == (250, 250) and game_map.town_feet == STEP
    game_map.restore_interior(None)
    assert not game_map.inside
    game_map.restore_interior({"name": "a_house_since_pulled_down", "feet": [1, 1], "outside": [1, 1, "front"]})
    assert not game_map.inside


def test_the_zoom_inside_keeps_to_the_closer_levels():
    state, game_map, house = make_game()
    enter_building(state, house)
    for _ in range(5):
        game_map.handle_zoom(-1)
    assert game_map.interior_camera.zoom == INTERIOR_ZOOMS[0]
    for _ in range(5):
        game_map.handle_zoom(1)
    assert game_map.interior_camera.zoom == INTERIOR_ZOOMS[-1]


def test_a_room_smaller_than_the_view_is_centred_and_a_bigger_one_followed():
    interior = interior_named("farmhouse")
    room_w, room_h = interior.pixel_size
    camera = Camera(1800, 950)
    camera.set_zoom(2.0)
    place_camera(camera, interior, interior.entry)
    assert camera.apply(0, 0)[0] == pytest.approx((1800 - room_w * 2) / 2)
    assert camera.apply(0, 0)[1] == pytest.approx((950 - room_h * 2) / 2)
    small = Camera(400, 300)
    small.set_zoom(2.0)
    place_camera(small, interior, (interior.floor.right, interior.floor.bottom))
    x, y = small.apply(room_w, room_h)
    assert (round(x), round(y)) == (400, 300), "kept to the room's far corner"


def test_the_room_is_drawn_in_the_dark(monkeypatch):
    monkeypatch.setattr(interior_view, "draw_effect_circles", lambda *a, **k: None)
    monkeypatch.setattr(interior_view, "draw_drowsy_view", lambda *a, **k: None)
    state, game_map, house = make_game()
    enter_building(state, house)
    state.game.player = None
    screen = pygame.Surface((1810, 960))
    view = pygame.Rect(0, 0, 1810, 960)
    draw_interior_view(screen, game_map, view, state)
    content = view.inflate(-10, -10)
    assert state.map_view_rect == content
    camera = game_map.interior_camera
    floor_centre = camera.apply(*game_map.interior.floor.center)
    on_floor = screen.get_at((round(floor_centre[0] + content.x), round(floor_centre[1] + content.y)))
    assert sum(on_floor[:3]) > 30
    assert screen.get_at((content.x + 5, content.y + 5))[:3] == (0, 0, 0), "black round the room"



def test_the_room_is_drawn_from_its_pictures():
    from src.ui.layout_modules.interior_view import art_for
    art = art_for(interior_named("farmhouse"))
    assert art.floor is not None and art.back_wall is not None and art.wall_tops is not None
    assert not art.boxes, "every piece has its picture"
    assert len(art.glows) == 1, "the fire"
    strips = [sort_y for sort_y, sprite in art.standing if sprite.surface.get_height() <= 8]
    assert len(strips) > 10, "the hurdle in strips, each sorted on its own"
