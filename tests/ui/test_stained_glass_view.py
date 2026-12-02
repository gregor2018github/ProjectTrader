"""Drawing stained glass and its coloured light (ui/layout_modules/stained_glass_view.py)."""
import datetime

import pygame
import pytest

from src.models.interior import stained_glass as sg
from src.ui.layout_modules import stained_glass_view as view

NOON = datetime.datetime(1450, 3, 1, 12, 30)
MIDNIGHT = datetime.datetime(1450, 3, 1, 0, 0)
WALL_X = 400
RED, BLUE = sg.GLASS_COLOURS["red"], sg.GLASS_COLOURS["blue"]
SOUTH = sg.SideWindow(1, "right", 150, 20, (RED, BLUE))
NORTH = sg.SideWindow(2, "left", 150, 14, (sg.GLASS_COLOURS["pale"],))


@pytest.fixture(autouse=True)
def _pygame():
    pygame.init()
    yield


def same(x, y):
    return round(x), round(y)


def light_with(windows, moment, **weather):
    light = pygame.Surface((420, 320))
    view.add_patches(light, (0, 0), same, 1.0, WALL_X, windows, moment, **weather)
    return light


def coloured(surface):
    """The pixels that have some light in them, and their colours."""
    w, h = surface.get_size()
    return [surface.get_at((x, y))[:3] for y in range(0, h, 2) for x in range(0, w, 2)
            if any(surface.get_at((x, y))[:3])]


def test_a_south_window_lays_its_colours_on_the_floor_left_of_it_at_noon():
    light = light_with([SOUTH], NOON)
    lit = coloured(light)
    assert lit, "the patch is there"
    assert any(r > 2 * b for r, g, b in lit) and any(b > 2 * r for r, g, b in lit), "red and blue panes"
    (cx, cy), _, _ = sg.patch_place(WALL_X, SOUTH.y, 12.5)
    assert any(light.get_at((round(cx) + dx, round(cy)))[:3] != (0, 0, 0) for dx in range(-6, 7))
    assert light.get_at((WALL_X - 2, 20))[:3] == (0, 0, 0), "nothing far from it"


def test_no_patch_by_night_from_a_north_window_or_behind_a_storm():
    assert not coloured(light_with([SOUTH], MIDNIGHT))
    assert not coloured(light_with([NORTH], NOON))
    assert not coloured(light_with([SOUTH], NOON, storm=1.0))


def test_clouds_dim_the_patch():
    clear = sum(sum(c) for c in coloured(light_with([SOUTH], NOON)))
    cloudy = sum(sum(c) for c in coloured(light_with([SOUTH], NOON, clouds=1.0)))
    assert 0 < cloudy < clear * 0.3


def test_the_shaft_and_its_dust_light_the_air_by_day_only():
    day = pygame.Surface((420, 320))
    view.draw_shafts(day, same, 1.0, WALL_X, [SOUTH], NOON, seconds=3.0)
    assert coloured(day)
    night = pygame.Surface((420, 320))
    view.draw_shafts(night, same, 1.0, WALL_X, [SOUTH], MIDNIGHT, seconds=3.0)
    assert not coloured(night)


def test_the_glass_glows_by_day_and_is_dark_blue_at_night():
    glass = pygame.Surface((4, 4), pygame.SRCALPHA)
    glass.fill((0, 0, 0, 0))
    glass.set_at((1, 1), (*RED, 255))
    full_day = lambda p: all(abs(a - b) <= 4 for a, b in zip(p, RED))     # its light is kept in steps
    for moment, check in ((NOON, full_day), (MIDNIGHT, lambda p: sum(p) < 60)):
        screen = pygame.Surface((4, 4))
        screen.fill((10, 10, 10))
        view.draw_glass(screen, glass, (0, 0), moment)
        assert check(tuple(screen.get_at((1, 1))[:3])), moment
        assert tuple(screen.get_at((0, 0))[:3]) == (10, 10, 10), "only the panes are drawn"


def test_glass_names_from_tiled():
    assert sg.glass_colours("Red, gold ,blue") == (RED, sg.GLASS_COLOURS["gold"], BLUE)
    assert sg.glass_colours("nonsense") == (sg.GLASS_COLOURS["pale"],)
