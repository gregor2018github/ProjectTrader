"""The deed of sale of a house (home_deed.py): every buyable house on the map has its own, each
fits on the parchment above the signature box, and the buyer, price and date are filled in."""
import os
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.models.institutions.home import Home
from src.sim.calendar import format_long
from src.ui.helper_modules.home_deed import (
    HomeDeedView, deed_document, home_deed_text, load_deeds, sepia_picture,
)
from tests.fakes import START_DATE

MAP = Path(__file__).resolve().parents[2] / "assets" / "tiles" / "Map1.tmx"
#: What render draws (contract_acquisition._render_paper_content): the body's top, a line, a blank line
BODY_TOP, LINE_H, BLANK_H, X_MARGIN = 120, 28, 15, 40
#: The longest name a player may have (player_names.MAX_NAME_LENGTH or so), in wide letters
LONG_BUYER = "Wolfhart Wolkenstein of Wismar"
#: A price as wide as any a house will ask
WIDE_PRICE = 99_999


@pytest.fixture(autouse=True)
def display():
    pygame.init()
    pygame.display.set_mode((1, 1))


def homes_on_map():
    """The Tiled names of the houses for sale to live in (Buy_type "Home") on the map."""
    root = ET.parse(MAP).getroot()
    names = []
    for group in root.iter("objectgroup"):
        if group.get("name") != "Houses":
            continue
        for obj in group.iter("object"):
            props = {p.get("name"): p.get("value") for p in obj.iter("property")}
            if props.get("Buy_type") == "Home":
                names.append(obj.get("name"))
    return names


def _home(name: str, sprite=None) -> Home:
    home = Home.__new__(Home)
    home.tmx_id, home.buy_price, home.buy_unlock, home.is_owned = 1, 900, "buy_buildings", False
    home.name, home.display_name = name, name
    home.source_image = home.image = sprite
    return home


def _view(name: str, buyer: str = LONG_BUYER, price: float = WIDE_PRICE, sprite=None) -> HomeDeedView:
    state = SimpleNamespace(date=START_DATE)
    game = SimpleNamespace(sounds={}, state=state, player=SimpleNamespace(name=buyer))
    sprite = sprite if sprite is not None else pygame.Surface((300, 240))
    return HomeDeedView(pygame.Surface((1920, 1080)), game, _home(name, sprite), price)


def _body_bottom(view: HomeDeedView) -> int:
    """Where the body's last line ends on the paper, laid out as it is drawn."""
    body = "".join(view.raw_text[1:])
    picture = view.contract_image.get_rect() if view.contract_image else None
    if picture is not None:
        picture.topright = (view.paper_rect.width - 60, 110)
        picture.width += 10
    lines = view.split_text_to_lines(body, view.body_font, view.paper_rect.width, X_MARGIN, BODY_TOP, LINE_H, picture)
    return BODY_TOP + sum(LINE_H if text.strip() else BLANK_H for text, _ in lines)


def test_every_house_for_sale_has_a_deed_of_its_own():
    names = homes_on_map()
    assert names, "no house for sale on the map"
    assert len(names) == len(set(names)), "two houses for sale share a Tiled name"
    written = load_deeds()["houses"]
    for name in names:
        assert name in written, f"{name} is for sale but has no deed of its own in home_deeds.json"


@pytest.mark.parametrize("key", ["default", *load_deeds()["houses"]])
def test_each_deed_fits_above_the_signature_box(key):
    view = _view(key)
    assert _body_bottom(view) < view.signature_rect.top - view.paper_rect.top, f"{key}'s deed runs into the signature"
    title = view.title_font.size(view.raw_text[0].strip())[0]
    assert title < view.paper_rect.width - 120, f"{key}'s title is too wide"


def test_the_buyer_price_and_date_are_filled_in():
    lines, signature = home_deed_text("House_22", 935, "Tideman Rike", START_DATE)
    text = "".join(lines)
    assert "Tideman Rike" in text and "935" in text and format_long(START_DATE) in text
    assert "[$$" not in text and signature


def test_a_house_without_its_own_deed_gets_the_default():
    deeds = load_deeds()
    assert deed_document("House_Nobody_Wrote", deeds) is deeds["default"]
    lines, _ = home_deed_text("House_Nobody_Wrote", 500, "", START_DATE)
    assert lines[0].strip() == deeds["default"]["title"]
    assert "the bearer" in "".join(lines)


def test_the_house_is_drawn_on_it_in_sepia():
    sprite = pygame.Surface((200, 100), pygame.SRCALPHA)
    sprite.fill((40, 120, 220, 255))
    picture = sepia_picture(sprite)
    assert picture.get_width() == 130 and picture.get_height() == 65
    r, g, b, a = picture.get_at((10, 10))
    assert r >= g >= b and a > 240                      # warm brown, not blue
    assert sepia_picture(None) is None
