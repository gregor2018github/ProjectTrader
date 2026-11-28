"""The player's farm on the Town Plan: drawn over the engraving, made again only when it changes, named when hovered."""

import datetime
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.sim.farm.farm import Farm
from src.sim.farm.owner import Purse
from src.ui.layout_modules.town_plan.farm_plan import FarmPlan
from src.ui.layout_modules.town_plan.style import GOLD_INK
from tests.fakes import START_DATE
from tests.sim.farm.conftest import fence_rect, make_config

TILE = 32
PPT = 5.2                        # a zoom level of the plan, screen pixels a tile
SCALE = PPT / TILE
LATER = START_DATE + datetime.timedelta(days=3)


@pytest.fixture(autouse=True)
def display():
    pygame.init()


def built_farm():
    """Two plots side by side (8 x 4 tiles from tile 0, 0), a pen fenced round the first with a coop in it."""
    owner = Purse(10_000, {"Wood": 500, "Stone": 100, "Wheat": 50})
    farm = Farm(make_config(), 1, START_DATE)
    for plot in ((0, 0), (1, 0)):
        assert farm.buy_plot(plot, owner).ok
    fence_rect(farm, owner, 0, 0, 4, 4, now=START_DATE)
    assert farm.build("coop_small", (1, 1), owner, START_DATE).ok
    farm.update(LATER, owner)
    return farm, owner


def drawn(farm):
    screen = pygame.Surface((400, 300), pygame.SRCALPHA)
    plan = FarmPlan()
    plan.draw(screen, farm, (20, 20), SCALE, PPT, TILE)
    return screen, plan


def test_nothing_is_drawn_without_land():
    screen, plan = drawn(Farm(make_config(), 1, START_DATE))
    assert pygame.mask.from_surface(screen, 0).count() == 0


def test_the_land_is_ringed_in_gold_and_the_farm_drawn_on_it():
    farm, _ = built_farm()
    screen, _ = drawn(farm)
    # The gold bounds run along the land's top, 8 tiles long from (20, 20)
    gold = [x for x in range(20, 20 + round(8 * PPT)) if screen.get_at((x, 20))[:3] == GOLD_INK]
    assert len(gold) > 8 * PPT / 3
    # ...but not between the two plots, which are one piece of land
    middle = 20 + round(4 * PPT)
    assert all(screen.get_at((middle, y))[:3] != GOLD_INK for y in range(23, 20 + round(4 * PPT) - 3))
    # Nothing outside the land and its margin of a tile
    assert pygame.mask.from_surface(screen.subsurface((0, 20 + round(6 * PPT), 400, 50)), 0).count() == 0


def test_the_layer_is_kept_until_the_farm_changes():
    farm, owner = built_farm()
    screen, plan = drawn(farm)
    layer = plan._layer
    plan.draw(screen, farm, (20, 20), SCALE, PPT, TILE)
    assert plan._layer is layer
    assert farm.build("trough", (1, 3), owner, LATER).ok
    plan.draw(screen, farm, (20, 20), SCALE, PPT, TILE)
    assert plan._layer is not layer
    layer = plan._layer
    plan.draw(screen, farm, (20, 20), SCALE, 7.5, TILE)            # another zoom level
    assert plan._layer is not layer


def test_hovering_names_what_is_there():
    farm, owner = built_farm()
    coop = farm.config.structure("coop_small")
    title, detail = FarmPlan.at(farm, (1.5 * TILE, 1.5 * TILE), SCALE, TILE, LATER)
    assert title == coop.name and str(coop.capacity) in detail
    assert FarmPlan.at(farm, (3.5 * TILE, 1.5 * TILE), SCALE, TILE, LATER)[0] == "Your Pen"
    assert FarmPlan.at(farm, (6.5 * TILE, 2.5 * TILE), SCALE, TILE, LATER) == ("Your Farm Land", "2 plots")
    assert FarmPlan.at(farm, (12.5 * TILE, 2.5 * TILE), SCALE, TILE, LATER) is None
    assert farm.plan("trough", (1, 3)).ok
    assert "Planned" in FarmPlan.at(farm, (1.5 * TILE, 3.5 * TILE), SCALE, TILE, LATER)[1]
    trough = max(farm.layout.structures.values(), key=lambda s: s.id)
    farm.hammer(trough.id, owner, 1, LATER)
    assert "Being built" in FarmPlan.at(farm, (1.5 * TILE, 3.5 * TILE), SCALE, TILE, LATER)[1]
