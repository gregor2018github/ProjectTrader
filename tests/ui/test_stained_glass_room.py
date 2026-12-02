"""A room with stained glass, end to end (docs/interior_church.md, C1): a small stone chapel laid out in a
TMX of its own, its pictures made by build_tools/Interior_Painter/build_room.py's stone style, read by
models/interior/interior_map.py and drawn by ui/layout_modules/interior_view.py: the side windows and
their glass, the east window's panes glowing by day and dark at night, the sun's coloured patch on the
floor, the sanctuary lamp burning all the time, and a ledger stone's inscription."""
import datetime
import shutil
import sys
from pathlib import Path

import pygame
import pytest

from src.models.interior import stained_glass as sg
from src.models.interior.interior_map import load_interior
from src.ui.layout_modules import interior_view

ROOT = Path(__file__).resolve().parents[2]
PAINTER = ROOT / "build_tools" / "Interior_Painter"
NOON = datetime.datetime(1450, 3, 1, 12, 30)
MIDNIGHT = datetime.datetime(1450, 3, 1, 0, 0)

W, H = 12, 17                               # tiles
FLOOR = pygame.Rect(32, 160, 320, 320)      # the wall's face 128 high above it, from y 32
EAST_WINDOW = pygame.Rect(132, 36, 124, 86)
SOUTH_WINDOW = pygame.Rect(352, 260, 28, 22)
NORTH_WINDOW = pygame.Rect(4, 360, 28, 14)
LAMP = (282, 92)
LEDGER = pygame.Rect(176, 300, 30, 58)


def chapel_tmx() -> str:
    floor = ",\n".join(",".join("0" for _ in range(W)) for _ in range(H))

    def rect(i, name, r, props="", kind=""):
        t = f' type="{kind}"' if kind else ""
        return (f'<object id="{i}" name="{name}"{t} x="{r.x}" y="{r.y}" width="{r.w}" height="{r.h}">'
                f'<properties>{props}</properties></object>')

    def prop(name, value, kind=""):
        t = f' type="{kind}"' if kind else ""
        return f'<property name="{name}"{t} value="{value}"/>'

    floors = (ROOT / "assets" / "interiors" / "floors.tsx").as_posix()
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<map version="1.10" orientation="orthogonal" renderorder="right-down" width="{W}" height="{H}" tilewidth="32" tileheight="32" infinite="0">
 <properties>{prop("Display_name", "Chapel")}{prop("Wall_style", "stone")}{prop("Wall_height", 128, "int")}{prop("Floor_kind", "earth")}</properties>
 <tileset firstgid="1" source="{floors}"/>
 <layer id="1" name="Floor" width="{W}" height="{H}"><data encoding="csv">
{floor}
</data></layer>
 <objectgroup id="2" name="Room">{rect(1, "Floor", FLOOR)}</objectgroup>
 <objectgroup id="3" name="Windows">{rect(2, "south", SOUTH_WINDOW, prop("Wall", "right") + prop("Glass", "red, blue"))}{rect(3, "north", NORTH_WINDOW, prop("Wall", "left") + prop("Glass", "pale"))}</objectgroup>
 <objectgroup id="4" name="Wall_Deco">{rect(4, "east_window", EAST_WINDOW)}<object id="5" name="lamp" x="{LAMP[0]}" y="{LAMP[1]}"><properties>{prop("Lamp", "true", "bool")}</properties><point/></object></objectgroup>
 <objectgroup id="6" name="Furniture">{rect(6, "Ledger", LEDGER, prop("Flat", "true", "bool") + prop("Solid", "false", "bool") + prop("Use", "read") + prop("Epitaph", "salter"))}</objectgroup>
 <objectgroup id="7" name="Exits">{rect(7, "Door", pygame.Rect(160, 480, 64, 32), prop("Outside_door", 1, "int"))}</objectgroup>
 <objectgroup id="8" name="Entry"><object id="8" name="Entry" x="192" y="460"><point/></object></objectgroup>
</map>
"""


@pytest.fixture(scope="module")
def chapel(tmp_path_factory):
    pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((1, 1))
    assets = tmp_path_factory.mktemp("interiors")
    shutil.copy(ROOT / "assets" / "interiors" / "catalog.json", assets / "catalog.json")
    (assets / "chapel").mkdir()
    tmx = assets / "chapel" / "chapel.tmx"
    tmx.write_text(chapel_tmx(), encoding="utf-8")
    sys.path.insert(0, str(PAINTER))
    import build_room
    import paint_interiors
    old = build_room.ASSETS, paint_interiors.ASSETS, paint_interiors.BACKUPS
    build_room.ASSETS = paint_interiors.ASSETS = assets
    paint_interiors.BACKUPS = assets / "replaced"
    try:
        writer = build_room.build("chapel", write=True)
    finally:
        build_room.ASSETS, paint_interiors.ASSETS, paint_interiors.BACKUPS = old
    names = {p.name for p in writer.changed}
    assert {"back_wall.png", "wall_tops.png", "glass.png", "threshold_7.png"} <= names
    return load_interior("chapel", str(tmx))


def test_the_side_windows_lamps_glass_and_ledger_are_read(chapel):
    south, north = sorted(chapel.side_windows, key=lambda w: w.side, reverse=True)
    assert (south.side, south.y, south.width) == ("right", SOUTH_WINDOW.centery, SOUTH_WINDOW.h)
    assert south.colours == (sg.GLASS_COLOURS["red"], sg.GLASS_COLOURS["blue"])
    assert north.side == "left"
    assert not chapel.windows, "side windows throw no cone down from the back wall"
    assert chapel.wall_lamps == [LAMP]
    assert chapel.glass and chapel.glass.endswith("glass.png")
    ledger = next(p for p in chapel.pieces if p.name == "Ledger")
    assert ledger.epitaph == "salter" and ledger.flat and not ledger.solid


def test_the_glass_picture_holds_only_the_panes(chapel):
    glass = pygame.image.load(chapel.glass)
    assert glass.get_size() == (W * 32, H * 32)
    inside_east = [glass.get_at((x, y)).a for x in range(EAST_WINDOW.left, EAST_WINDOW.right, 3)
                   for y in range(EAST_WINDOW.top + 30, EAST_WINDOW.bottom - 4, 3)]
    assert sum(1 for a in inside_east if a) > len(inside_east) // 2, "the east window's panes"
    in_south = [glass.get_at((x, SOUTH_WINDOW.centery)).a for x in range(FLOOR.right, FLOOR.right + 28)]
    assert any(in_south), "the south window's strip of glass at the wall's outer face"
    assert glass.get_at((FLOOR.centerx, FLOOR.centery)).a == 0, "nothing on the floor"


def brightness(picture, rect):
    pixels = [picture.get_at((x, y))[:3] for x in range(rect.left, rect.right, 2) for y in range(rect.top, rect.bottom, 2)]
    return sum(sum(p) for p in pixels) / len(pixels)


def test_the_glass_glows_by_day_and_goes_dark_at_night(chapel):
    noon = interior_view.room_picture(chapel, NOON)
    night = interior_view.room_picture(chapel, MIDNIGHT)
    lights = EAST_WINDOW.inflate(-40, -40)
    assert brightness(noon, lights) > 2.5 * brightness(night, lights)
    assert brightness(noon, lights) > 200, "as bright as the day, not darkened by the room's light"


def test_the_sun_lays_coloured_light_left_of_the_south_window_by_day(chapel):
    (cx, cy), _, _ = sg.patch_place(FLOOR.right, SOUTH_WINDOW.centery, 12.5)
    spot = pygame.Rect(round(cx) - 8, round(cy) - 6, 16, 12)
    with_sun = interior_view.room_picture(chapel, NOON)
    chapel.side_windows, saved = [], chapel.side_windows
    try:
        interior_view._art.clear()
        without = interior_view.room_picture(chapel, NOON)
    finally:
        chapel.side_windows = saved
        interior_view._art.clear()
    assert brightness(with_sun, spot) > brightness(without, spot) + 20


def test_the_sanctuary_lamp_burns_red_at_night(chapel):
    night = interior_view.room_picture(chapel, MIDNIGHT)
    near = night.get_at((LAMP[0] + 6, LAMP[1] + 4))[:3]
    far = night.get_at((FLOOR.left + 20, FLOOR.bottom - 20))[:3]
    assert near[0] > near[2] + 15 and near[0] > far[0] + 15
