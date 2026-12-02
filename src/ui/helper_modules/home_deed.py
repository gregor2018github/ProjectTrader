"""The deed of sale signed when the player buys a house to live in.

A ``ContractView`` like a trading licence's (signed with the quill, stamped or
torn up), its text from ``assets/texts/contracts/home_deeds.json``: one per
buyable house (a ``Home``) by its Tiled object name, telling honestly, in the
manner of the time, what is wrong with it, and a ``default`` for a house without
its own. Where a licence has its good's picture it has the house's own sprite,
toned sepia. The price is the one the buy dialog showed when Buy was clicked
(models/home_price.py), so it does not move while the deed is read. Stamping it
buys the house (``Depot.buy_home``); tearing it up buys nothing.
"""
import json
import os
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

import pygame

from ...config.constants import MAIN_PATH
from ...sim.calendar import format_long
from .contract_acquisition import ContractView, fill_document

if TYPE_CHECKING:
    from ...game import Game
    from ...models.institutions.home import Home

DEED_TEXT_PATH = os.path.join(MAIN_PATH, "assets", "texts", "contracts", "home_deeds.json")
#: The house's picture on the deed: its width in px, and the sepia it is toned in
PICTURE_WIDTH = 130
SEPIA = (255, 226, 180)
#: Who the deed names when the player has no name (some tests)
NO_NAME = "the bearer"


def load_deeds() -> Dict[str, Any]:
    try:
        with open(DEED_TEXT_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def deed_document(house_name: str, deeds: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The deed written for this house (by its Tiled name), else the default one, else None."""
    deeds = load_deeds() if deeds is None else deeds
    return deeds.get("houses", {}).get(house_name) or deeds.get("default")


def home_deed_text(house_name: str, price: float, buyer: str, date: Any) -> Tuple[List[str], str]:
    """The deed's lines (title first) and its signature line, filled in."""
    document = deed_document(house_name)
    if not document:
        return ["Deed of Sale\n", f"A house for {price:,.0f} coins.\n"], ""
    return fill_document(document, {
        "buyer": buyer or NO_NAME,
        "price": f"{price:,.0f}",
        "date": format_long(date) if date is not None else "",
    })


def sepia_picture(sprite: Optional[pygame.Surface], width: int = PICTURE_WIDTH) -> Optional[pygame.Surface]:
    """The house's sprite shrunk to ``width`` and toned like an engraving on the deed."""
    if sprite is None or sprite.get_width() == 0:
        return None
    w, h = sprite.get_size()
    picture = pygame.transform.smoothscale(sprite, (width, max(1, round(h * width / w))))
    picture = pygame.transform.grayscale(picture)
    picture.fill(SEPIA, special_flags=pygame.BLEND_RGB_MULT)
    return picture


class HomeDeedView(ContractView):
    """The deed to sign before a house is bought."""

    def __init__(self, screen: pygame.Surface, game: 'Game', home: 'Home', price: float) -> None:
        self.home = home
        self.price = price
        super().__init__(screen, game, contract_type="Home Deed", contract_seasons=0, contract_cost=round(price))

    def _document(self) -> Tuple[List[str], str]:
        buyer = getattr(getattr(self.game, "player", None), "name", "") or ""
        return home_deed_text(self.home.name, self.price, buyer, getattr(self.game.state, "date", None))

    def _picture(self, image_file: str) -> Optional[pygame.Surface]:
        return sepia_picture(getattr(self.home, "source_image", None) or getattr(self.home, "image", None))

    def _finalize_contract(self) -> None:
        """Stamped: the house is bought at the price on the deed (Depot.buy_home); no snapshot is kept."""
        if self.finalized:
            return
        self.finalized = True
        self.game.depot.buy_home(self.home, self.price, self.game.state)


def open_home_deed(game_state, home: 'Home', price: float) -> None:
    """Pause the game and lay the deed before the player."""
    game_state.previous_time_level = game_state.time_level
    game_state.time_level = 1
    game_state.contract_acquisition = HomeDeedView(game_state.screen, game_state.game, home, price)
