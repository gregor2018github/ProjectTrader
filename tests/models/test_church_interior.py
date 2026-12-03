"""The church inside (docs/interior_church.md, C2): assets/interiors/church/church.tmx as
build_tools/Interior_Painter/church_room.py lays it out, linked from the town map's church."""
import math
import xml.etree.ElementTree as ET
from collections import deque
from pathlib import Path

import pytest

from src.models.epitaphs import BY_KEY
from src.models.interior.interior_light import INDOOR_SHARE
from src.models.interior.interior_map import load_interior

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "assets" / "tiles" / "Map1.tmx"
T = 32
STEP = 4                       # px between the spots the walk is tried on


@pytest.fixture(scope="module")
def church():
    return load_interior("church")


def test_the_nave_runs_up_from_the_door_to_the_altar(church):
    assert church.building == "church"
    assert (church.floor.w, church.floor.h) == (13 * T, 17 * T)
    assert church.wall_height == 128, "a back wall four tiles high, the tallest yet"
    altar = church.piece_used_as("altar")
    assert altar.rect.bottom <= church.floor.top + 2 * T, "the altar at the top, on the back wall"
    west, south = church.exits
    assert west.outside_door == 419 and west.wall == "front", "the west door, under the tower"
    assert west.rect.top == church.floor.bottom
    assert west.rect.left < church.floor.centerx < west.rect.right, "the door in the middle of the front wall"
    assert church.entry[1] > church.floor.bottom - T, "the player comes in at the door"
    assert church.arrival_by(419) == (church.entry, church.entry_facing)


def test_the_south_door_opens_in_the_right_wall_between_its_western_windows(church):
    south = church.exit_to(418)
    assert south.wall == "right" and south.rect.left == church.floor.right
    windows = sorted(w.y for w in church.side_windows if w.side == "right")
    assert windows[-2] < south.rect.top and south.rect.bottom < windows[-1]
    (x, y), facing = church.arrival_by(418)
    assert facing == "left" and church.is_standable(x, y)
    assert south.rect.top < y <= south.rect.bottom and church.floor.right - T < x < church.floor.right
    assert church.exit_at((x, y)) is None, "not straight back out"
    assert church.exit_at((church.floor.right + 12, y)) is south
    assert church.exit_at((church.floor.right + 12, south.rect.top - 4)) is None, "only through the gap"
    pews = [p for p in church.pieces if p.name == "Pew" and p.rect.left > church.floor.centerx]
    assert len(pews) == 4 and not any(p.rect.colliderect(south.rect.inflate(0, -8).move(-T * 4, 0))
                                      for p in pews), "no pew in its passage"


def test_it_is_darker_than_a_house_and_has_its_glass_and_lamp(church):
    assert church.indoor_share is not None and church.indoor_share < INDOOR_SHARE
    sides = sorted(w.side for w in church.side_windows)
    assert sides == ["left", "left", "right", "right", "right"], "three south windows and two north ones"
    assert church.glass and church.glass.endswith("glass.png")
    assert len(church.wall_lamps) == 1, "the sanctuary lamp"
    assert len(church.piece_used_as("altar").candles) == 2, "the altar's two candles"


def test_the_ledger_stones_lie_flat_and_name_epitaphs_no_gravestone_has(church):
    ledgers = [p for p in church.pieces if p.use == "read"]
    keys = [p.epitaph for p in ledgers]
    assert sorted(keys) == ["founder", "glutton", "moneylender", "salter"]
    assert all(k in BY_KEY for k in keys)
    assert all(p.flat and not p.solid for p in ledgers)
    on_map = {p.get("value") for p in ET.parse(MAP).getroot().iter("property") if p.get("name") == "Epitaph"}
    assert not on_map & set(keys), "no two stones say the same"


def test_the_town_maps_church_leads_into_it():
    root = ET.parse(MAP).getroot()
    church = next(o for o in root.iter("object") if o.get("id") == "194")
    props = {p.get("name"): p.get("value") for p in church.iter("property")}
    assert church.get("name") == "Church" and props.get("Interior") == "church"
    doors = {o.get("id"): o.get("name") for o in root.iter("object")}
    assert doors.get("418") == "down" and doors.get("419") == "left", "its south and west door points"


def _reachable(church):
    """Every spot (on a grid of STEP px) the player's feet can walk to from where they come in."""
    start = (round(church.entry[0] / STEP) * STEP, round(church.entry[1] / STEP) * STEP)
    assert church.is_standable(*start)
    seen = {start}
    todo = deque([start])
    while todo:
        x, y = todo.popleft()
        for nx, ny in ((x + STEP, y), (x - STEP, y), (x, y + STEP), (x, y - STEP)):
            if (nx, ny) not in seen and church.floor.inflate(64, 64).collidepoint(nx, ny) \
                    and church.is_standable(nx, ny):
                seen.add((nx, ny))
                todo.append((nx, ny))
    return seen


def test_everything_used_can_be_walked_up_to(church):
    spots = _reachable(church)

    def near(rect, within):
        return any(math.hypot(max(rect.left - x, 0, x - rect.right), max(rect.top - y, 0, y - rect.bottom)) <= within
                   for x, y in spots)

    for piece in church.pieces:
        if piece.use:
            assert near(piece.rect, 24), piece.name
    assert near(church.piece_used_as("altar").rect, 16), "up to the altar's front"
    tops = [y for _, y in spots]
    assert min(tops) < church.floor.top + 3 * T, "into the sanctuary, through the screen's gates"


def test_the_pews_leave_room_to_step_in_between(church):
    pews = sorted((p for p in church.pieces if p.name == "Pew" and p.rect.left < church.floor.centerx),
                  key=lambda p: p.rect.top)
    assert len(pews) == 6
    gaps = [b.rect.top - a.rect.bottom for a, b in zip(pews, pews[1:])]
    assert all(gap >= T / 2 - 2 for gap in gaps), gaps
