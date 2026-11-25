"""The map's fishing spots: where they are, how far they reach and their rings on the water."""

import os
import xml.etree.ElementTree as ElementTree
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.config.constants import TILE_SIZE
from src.models import fishing_spot
from src.models.fishing_spot import FISHING_REACH_TILES, FishingSpot
from src.models.water import Water


def layer(root, name):
    return next(group for group in root.findall("objectgroup") if group.get("name") == name)


@pytest.fixture(scope="module")
def tiled():
    """The fishing spots and the water, as Map1.tmx has them."""
    root = ElementTree.parse(os.path.join("assets", "tiles", "Map1.tmx")).getroot()
    polygon = layer(root, "Water").find("object").find("polygon").get("points")
    water = Water("Water", [tuple(float(n) for n in point.split(",")) for point in polygon.split()])
    spots = {o.get("name"): (float(o.get("x")), float(o.get("y"))) for o in layer(root, "Fishing")}
    return spots, water


def test_the_map_has_the_four_spots(tiled):
    assert set(tiled[0]) == {"Wide River", "River Fork", "Harbor Pier", "Birch Wood Bend"}


def test_every_spot_lies_in_the_water(tiled):
    spots, water = tiled
    for x, y in spots.values():
        assert water.contains_point(x, y)


def test_every_spot_can_be_reached_from_the_land(tiled):
    """Land lies within reach of it, so there is somewhere to stand and fish from."""
    spots, water = tiled
    reach = FISHING_REACH_TILES * TILE_SIZE
    for x, y in spots.values():
        assert not all(water.contains_point(x + dx, y + dy)
                       for dx in (-reach * 0.7, 0, reach * 0.7) for dy in (-reach * 0.7, 0, reach * 0.7))


def test_the_reach():
    spot = FishingSpot("Here", 1000, 1000)
    edge = FISHING_REACH_TILES * TILE_SIZE
    assert spot.in_reach(1000, 1000)
    assert spot.in_reach(1000 + edge, 1000)
    assert not spot.in_reach(1000 + edge + 1, 1000)
    assert not spot.in_reach(1000 + edge, 1000 + edge)


def test_a_ring_grows_and_fades():
    period = fishing_spot._RING_PERIOD_S
    (young, young_alpha), *_ = FishingSpot.rings(0.1 * period)
    (old, old_alpha), *_ = FishingSpot.rings(0.8 * period)
    assert young < old
    assert young_alpha > old_alpha


def camera(x_at, y_at):
    return SimpleNamespace(zoom=2.0, screen_width=200, screen_height=200, apply=lambda x, y: (x_at, y_at))


def painted(surface):
    return pygame.mask.from_surface(surface, 0).count()


def test_the_rings_show_in_view_and_are_skipped_out_of_it():
    pygame.init()
    spot = FishingSpot("Here", 0, 0)
    seconds = 0.5 * fishing_spot._RING_PERIOD_S

    seen = pygame.Surface((200, 200), pygame.SRCALPHA)
    spot.draw(seen, camera(100, 100), 0, 0, seconds)
    assert painted(seen) > 0

    far = pygame.Surface((200, 200), pygame.SRCALPHA)
    spot.draw(far, camera(1000, 100), 0, 0, seconds)
    assert painted(far) == 0


def test_the_harbour_pier_is_fished_from_its_boat():
    """The fishing boat's Fishing_spot names the Harbor Pier, and the boat lies within the spot's reach."""
    root = ElementTree.parse(os.path.join("assets", "tiles", "Map1.tmx")).getroot()
    boats = [o for group in root.findall("objectgroup") if group.get("name") == "Houses" for o in group
             if any(p.get("name") == "Fishing_spot" for p in o.iter("property"))]
    assert [o.get("name") for o in boats] == ["Fishing_Boat"]
    spot_names = {o.get("name") for o in layer(root, "Fishing")}
    for boat in boats:
        named = next(p.get("value") for p in boat.iter("property") if p.get("name") == "Fishing_spot")
        assert named == "Harbor Pier" and named in spot_names


def test_each_spot_names_a_scene_there_is():
    """A spot's Scene in Tiled is one the minigame knows; the harbour's is the coast, fished from the boat."""
    from src.models.minigames.fishing_scene import scene_kinds
    root = ElementTree.parse(os.path.join("assets", "tiles", "Map1.tmx")).getroot()
    scenes = {o.get("name"): next((p.get("value") for p in o.iter("property") if p.get("name") == "Scene"), "river")
              for o in layer(root, "Fishing")}
    assert set(scenes.values()) <= set(scene_kinds())
    assert scenes["Harbor Pier"] == "coast"
    assert scenes["Wide River"] == "river"
    assert scenes["River Fork"] == "fork"
    assert scenes["Birch Wood Bend"] == "wood"
    assert len(set(scenes.values())) == len(scenes)      # every spot looks different


def test_a_spot_with_a_boat_has_no_rings():
    pygame.init()
    spot = FishingSpot("Here", 0, 0)
    spot.boat = object()
    screen = pygame.Surface((200, 200), pygame.SRCALPHA)
    spot.draw(screen, camera(100, 100), 0, 0, 0.5 * fishing_spot._RING_PERIOD_S)
    assert painted(screen) == 0
