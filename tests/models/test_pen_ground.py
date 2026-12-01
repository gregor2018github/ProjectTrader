"""The look of the pens' ground (src/models/pen_ground.py): ways from the gates, bare earth, mud."""
import pygame
import pytest

from src.models.pen_ground import PenGround, PenLook, chaikin, gateways, tile_route
from tests.sim.farm.conftest import add_birds, make_config, penned_farm

T = 32
TILES = frozenset((x, y) for x in range(8) for y in range(6))


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.display.set_mode((1, 1))


def _covered(look, wear, wet=0.0):
    picture = look.picture({t: wear for t in TILES}, wet)
    return pygame.mask.from_surface(picture).count() / (len(TILES) * T * T)


def test_gates_side_by_side_are_one_gateway():
    groups = gateways([(3, 0, "h"), (4, 0, "h"), (0, 2, "v"), (6, 0, "h")])
    assert sorted(len(g) for g in groups) == [1, 1, 2]


def test_a_route_keeps_to_the_pen_round_what_stands_in_it():
    route = tile_route((0, 0), (4, 0), TILES, blocked={(2, 0), (2, 1)})
    assert route[0] == (0, 0) and route[-1] == (4, 0)
    assert all(t in TILES and t not in {(2, 0), (2, 1)} for t in route)
    assert all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(route, route[1:]))


def test_a_way_is_smoothed_with_its_ends_kept():
    points = chaikin([(0, 0), (10, 0), (10, 10)])
    assert points[0] == (0, 0) and points[-1] == (10, 10) and len(points) > 3


def test_the_ways_show_first_then_the_pen_goes_bare_then_to_mud_sooner_when_wet():
    look = PenLook(TILES, T, gate_edges=[(3, 0, "h")], spots=[(((4.5) * T, 4.35 * T), (4, 4))])
    assert look.ways, "a way from the gate to the trough"
    assert _covered(look, 0.0) == 0
    light, half, full = _covered(look, 0.2), _covered(look, 0.5), _covered(look, 1.0)
    assert 0 < light < half < full
    # The way is what wears first: its middle is bare at a light wear, a corner of the pen is not
    picture = look.picture({t: 0.2 for t in TILES}, 0.0)
    middle = look.ways[0][len(look.ways[0]) // 2]
    at = (round(middle[0] - look.origin[0]), round(middle[1] - look.origin[1]))
    assert picture.get_at(at).a > 200
    # Mud: darker than the bare earth, more of it when wet
    def dark(wet):
        p = look.picture({t: 0.9 for t in TILES}, wet)
        return sum(1 for x in range(0, p.get_width(), 3) for y in range(0, p.get_height(), 3)
                   if p.get_at((x, y)).a > 200 and sum(p.get_at((x, y))[:3]) < 240)
    assert dark(1.0) > dark(0.0)


def test_a_wear_is_drawn_once_and_scaled_once_per_zoom():
    look = PenLook(TILES, T, gate_edges=[(3, 0, "h")])
    wear = {t: 0.5 for t in TILES}
    first = look.picture(wear, 0.0)
    assert look.picture(wear, 0.0) is first
    assert look.scaled(16) is look.scaled(16)
    assert look.scaled(16).get_size() == (look.size_tiles[0] * 16, look.size_tiles[1] * 16)


def test_the_farms_pens_are_drawn_with_their_wear():
    config = make_config()
    from src.sim.farm.owner import Purse
    owner = Purse(10_000, {"Wood": 1_000, "Stone": 200, "Wheat": 500})
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=60)
    ground = PenGround(T)
    ground.update(farm)
    assert len(ground.looks) == 1 and ground.looks[0].ways
    farm.update(farm.clock + __import__("datetime").timedelta(days=3), owner)
    ground.update(farm)
    screen = pygame.Surface((400, 400))
    screen.fill((0, 128, 0))
    camera = type("Camera", (), {"zoom": 1.0, "x": 0, "y": 0, "screen_width": 400, "screen_height": 400})()
    ground.draw(screen, camera, 0, 0, 0.0)
    assert screen.get_at((4 * T, 4 * T))[:3] != (0, 128, 0)
