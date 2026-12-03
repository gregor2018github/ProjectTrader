"""Using what is in a room (ui/helper_modules/interior_menus.py, models/interior/room_state.py): the bed, the
chest, the hearth, the shutters and the door, each within reach; the room drawn as it was left; the home's
how-to sheet."""
import datetime
from types import SimpleNamespace

import pygame
import pytest

from src.models.interior.interior_map import interior_named
from src.models.interior.room_state import RoomStates
from src.ui.helper_modules import interior_menus as menus
from src.ui.helper_modules.how_to_pictures import GoInPicture, LightPicture, UsePicture
from src.ui.helper_modules.how_to_sheet import HOME, HOW_TOS
from src.ui.layout_modules.interior_view import room_picture
from tests.ui.test_building_entry import make_game

NOON = datetime.datetime(1450, 3, 1, 12, 0)


@pytest.fixture(autouse=True)
def display():
    pygame.init()
    pygame.display.set_mode((1, 1))


@pytest.fixture
def inside():
    state, game_map, house = make_game()
    state.game.rooms = RoomStates()
    state.screen = pygame.Surface((1920, 1080))
    state.font = pygame.font.Font(None, 20)
    from src.ui.helper_modules.building_entry import enter_building
    enter_building(state, house)
    state.info_window = None                    # the how-to sheet the first time in
    return state, game_map


def usable(game_map, kind):
    return next(u for u in menus.usables(game_map.interior) if u.kind == kind)


def stand_by(game_map, thing):
    game_map.map_player.place_feet(thing.reach.centerx, min(thing.reach.bottom + 6, game_map.interior.floor.bottom - 2))


def test_the_farmhouse_offers_its_bed_chest_hearth_shutters_and_door():
    kinds = sorted(u.kind for u in menus.usables(interior_named("farmhouse")))
    # the bench and the stool by the table are sat on (models/interior/seats.py)
    assert kinds == ["bed", "chest", "door", "hearth", "seat", "seat", "window"], "the straw hole has no shutters"


def test_a_click_hits_what_is_drawn_there():
    farmhouse = interior_named("farmhouse")
    bed = usable(SimpleNamespace(interior=farmhouse), "bed")
    assert menus.usable_at(farmhouse, bed.hit.center).kind == "bed"
    assert menus.usable_at(farmhouse, (farmhouse.floor.centerx + 60, farmhouse.floor.bottom - 10)) is None


def test_things_are_used_from_near_them(inside):
    state, game_map = inside
    bed = usable(game_map, "bed")
    game_map.map_player.place_feet(game_map.interior.floor.right - 20, game_map.interior.floor.bottom - 4)
    assert not menus.within_reach(game_map.map_player, bed)
    assert menus.show_menu(state, bed, (100, 100)) and state.warnings[-1] == menus.FAR
    stand_by(game_map, bed)
    assert menus.within_reach(game_map.map_player, bed)


def test_each_thing_offers_what_it_does(inside):
    state, game_map = inside
    labels = {kind: [label for label, _ in menus.options_for(state, usable(game_map, kind))]
              for kind in ("bed", "hearth", "window", "door")}
    assert labels == {"bed": [menus.REST], "hearth": [menus.FIRE_OUT], "window": [menus.SHUT], "door": [menus.LEAVE]}


def test_the_fire_and_the_shutters_change_and_say_so_next_time(inside):
    state, game_map = inside
    rooms = state.game.rooms
    (_, fire), = menus.options_for(state, usable(game_map, "hearth"))
    fire()
    assert not rooms.fire_lit("farmhouse")
    assert [l for l, _ in menus.options_for(state, usable(game_map, "hearth"))] == [menus.FIRE_LIGHT]
    window = usable(game_map, "window")
    (_, shutters), = menus.options_for(state, window)
    shutters()
    assert rooms.shutters_shut("farmhouse", window.target.id)
    assert [l for l, _ in menus.options_for(state, window)] == [menus.OPEN]


def test_the_door_leads_out(inside):
    state, game_map = inside
    (_, leave), = menus.options_for(state, usable(game_map, "door"))
    leave()
    assert not game_map.inside


def test_the_rooms_are_saved_as_they_were_left():
    rooms = RoomStates()
    rooms.toggle_shutters("farmhouse", 18)
    rooms.set_fire("farmhouse", False)
    again = RoomStates()
    again.load(rooms.to_save())
    assert again.shutters_shut("farmhouse", 18) and not again.fire_lit("farmhouse")
    again.load(None)
    assert not again.shutters_shut("farmhouse", 18) and again.fire_lit("farmhouse")
    assert RoomStates().to_save() == {}, "nothing changed, nothing saved"


def test_shut_shutters_and_a_cold_hearth_are_drawn_so():
    farmhouse = interior_named("farmhouse")
    window = next(w for w in farmhouse.windows if w.shutters)
    hearth = farmhouse.piece_used_as("hearth")
    open_lit = room_picture(farmhouse, NOON)
    shut_cold = room_picture(farmhouse, NOON, shut={window.id}, fire_lit=False)
    assert open_lit.get_at(window.rect.center) != shut_cold.get_at(window.rect.center)
    flame = (hearth.rect.centerx, hearth.rect.top - 2)
    assert sum(open_lit.get_at(flame)[:3]) > sum(shut_cold.get_at(flame)[:3]), "no fire, no flames"


def test_the_homes_how_to_sheet_plays_its_pictures():
    sheet = HOW_TOS[HOME]
    assert len(sheet.cards) == 3
    fonts = SimpleNamespace(font_small=pygame.font.Font(None, 18), font_grade=pygame.font.Font(None, 28))
    surf = pygame.Surface((300, 220))
    for picture in (GoInPicture, UsePicture, LightPicture):
        play = picture(fonts)
        for t in (0.0, 1.0, 2.5, 3.5, 5.0, play.length - 0.01):
            play.draw(surf, t)
