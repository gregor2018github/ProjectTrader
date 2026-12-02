"""The church drawn as the game draws it (ui/layout_modules/interior_view.py, docs/interior_church.md C2):
the floor's overlay of aisle, kerbs and steps, the altar's candles by night, darker than a house."""
import datetime

import pygame
import pytest

from src.models.interior.interior_map import load_interior
from src.ui.layout_modules import interior_view

SUMMER_NOON = datetime.datetime(1500, 1, 10, 12, 30)
SUMMER_NIGHT = datetime.datetime(1500, 1, 10, 23, 0)


@pytest.fixture(scope="module")
def church():
    pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((1, 1))
    return load_interior("church")


def test_the_floor_has_its_overlay(church):
    assert church.edging and church.edging.endswith("edging.png"), "the aisle, the pews' kerbs, the steps"
    overlay = pygame.image.load(church.edging)
    aisle = (church.floor.centerx, church.floor.bottom - 3 * 32)
    assert overlay.get_at(aisle).a == 255, "the aisle's run of slabs"
    assert overlay.get_at((church.floor.left + 8, church.floor.bottom - 3 * 32)).a == 0, "flags left bare"


def warmth(picture, spot, r=2):
    x, y = spot
    pixels = [picture.get_at((x + dx, y + dy))[:3] for dx in range(-r, r + 1) for dy in range(-r, r + 1)]
    return sum(p[0] + p[1] for p in pixels) / len(pixels)


def test_the_altar_candles_burn_by_night_only(church):
    night = interior_view.room_picture(church, SUMMER_NIGHT)
    noon = interior_view.room_picture(church, SUMMER_NOON)
    for x, y in church.piece_used_as("altar").candles:
        flame = (round(x), round(y - 3))
        assert warmth(night, flame, 1) > 300, "a flame at night"
    floor = (church.floor.left + 40, church.floor.centery)
    assert warmth(night, floor) < warmth(noon, floor) / 3, "otherwise dark"


def test_the_church_is_gone_into_at_any_hour_without_the_homes_how_to(church, monkeypatch):
    """It is always open (no inn's hours, no owner), and the sheet on using a home is not shown in it."""
    from types import SimpleNamespace

    from src.ui.helper_modules import building_entry
    from tests.ui.test_building_entry import make_game

    state, game_map, _ = make_game()
    door = SimpleNamespace(is_usable=True, step=(5651.0, 4700.0), entry=(5651.0, 4680.0), direction="down",
                           facing_out="front")
    house = SimpleNamespace(name="Church", interior="church", doors=[door])
    opened = []
    monkeypatch.setattr("src.ui.helper_modules.how_to_sheet.show_once", lambda gs, key: opened.append(key))
    state.date = SUMMER_NIGHT
    assert building_entry.can_offer_enter(state, house)
    assert building_entry.enter_building(state, house)
    assert game_map.interior.name == "church"
    assert opened == []
    feet = game_map.map_player.feet
    assert game_map.interior.floor.inflate(0, 64).collidepoint(feet), "standing inside by the door"
