"""The churchyard ghost on the map (src/ui/layout_modules/ghost_view.py): sorted in like a townsperson,
lighting himself only where he is still seen."""

import random

import pygame
import pytest

from src.models.ghost import Ghost
from src.ui.layout_modules import ghost_view


class Camera:
    zoom = 1.0
    screen_width = 800
    screen_height = 600

    def apply(self, x, y):
        return x, y


@pytest.fixture(autouse=True)
def sprites(monkeypatch):
    """A plain 32 x 52 sprite for every direction, instead of the files."""
    pygame.init()
    sprite = pygame.Surface((32, 52), pygame.SRCALPHA)
    sprite.fill((200, 210, 220, 255))
    monkeypatch.setattr(ghost_view, "_sources", {d: sprite for d in ghost_view.DIRECTIONS})
    monkeypatch.setattr(ghost_view, "_scaled", {})


def out_ghost():
    ghost = Ghost((100.0, 100.0, 200.0, 200.0), random.Random(1))
    for _ in range(100):
        ghost.update(0.05, 23.0, 0.9)
    return ghost


def test_no_entry_while_he_is_away():
    ghost = Ghost((100.0, 100.0, 200.0, 200.0), random.Random(1))
    assert ghost_view.ghost_entry(ghost, Camera(), 0, 0, 32) is None
    assert ghost_view.ghost_entry(None, Camera(), 0, 0, 32) is None
    assert ghost_view.ghost_lights(None, []) == []


def test_sorted_on_the_ground_under_him_one_tile_wide():
    ghost = out_ghost()
    entry = ghost_view.ghost_entry(ghost, Camera(), 0, 0, 32)
    assert entry['y_sort'] == ghost.y
    assert entry['sprite'].get_width() == 32
    left, top = entry['pos']
    assert top + entry['sprite'].get_height() == pytest.approx(ghost.y - ghost.lift(), abs=1)
    assert left + 16 == pytest.approx(ghost.x, abs=1)


def lit_pixels(entry, queue):
    """How many of his pixels he lights: those of his light that are not black."""
    light, _ = ghost_view.ghost_lights(entry, queue)[-1]
    dark = pygame.mask.from_threshold(light, (0, 0, 0, 255), (1, 1, 1, 255)).count()
    return light.get_width() * light.get_height() - dark


def test_lights_himself_only_where_nothing_in_front_hides_him():
    ghost = out_ghost()
    entry = ghost_view.ghost_entry(ghost, Camera(), 0, 0, 32)
    left, top = entry['pos']
    whole = 32 * 52
    assert lit_pixels(entry, [entry]) == whole      # nothing in front: all of him lit

    stone = pygame.Surface((32, 26), pygame.SRCALPHA)
    stone.fill((90, 90, 90, 255))
    behind = {'sprite': stone, 'pos': (left, top + 26), 'y_sort': ghost.y - 10}
    front = {'sprite': stone, 'pos': (left, top + 26), 'y_sort': ghost.y + 10}
    queue = sorted([entry, behind], key=lambda o: o['y_sort'])
    assert lit_pixels(entry, queue) == whole         # what stands behind him hides nothing
    queue = sorted([entry, front], key=lambda o: o['y_sort'])
    assert lit_pixels(entry, queue) == whole // 2    # a stone in front hides his lower half


class Screen:
    def __init__(self):
        self.blits = []

    def blit(self, surface, pos, *args, **kwargs):
        self.blits.append((surface, pos))


def test_his_mist_is_drawn_round_him_and_nothing_without_it():
    ghost = Ghost((100.0, 100.0, 200.0, 200.0), random.Random(1))
    screen = Screen()
    ghost_view.draw_ghost_mist(screen, ghost, Camera(), 0, 0, (40, 40, 60))
    ghost_view.draw_ghost_mist(screen, None, Camera(), 0, 0, (40, 40, 60))
    assert screen.blits == []
    ghost.update(0.05, 23.0, 0.9)
    ghost.update(0.3, 23.0, 0.9)
    ghost_view.draw_ghost_mist(screen, ghost, Camera(), 0, 0, (40, 40, 60))
    assert screen.blits
    for surface, (left, top) in screen.blits:
        assert abs(left + surface.get_width() / 2 - ghost.x) < 40
        assert surface.get_flags() & pygame.SRCALPHA
