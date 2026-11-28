"""The deed signed when the player first buys farm land.

A ``ContractView`` like a trading licence's (signed with the quill, stamped or
torn up), its text from ``assets/texts/contracts/land_deed.json`` and, where a
licence has its good's picture, a surveyor's plat of the land west of town: the
plots owned hatched, those being bought in red. Stamping it calls ``on_signed``,
which buys the plots; tearing it up buys nothing. It is shown only while the
player owns no land (``needs_deed``), so once a game.
"""
import json
import os
from typing import TYPE_CHECKING, Callable, Iterable, List, Optional, Tuple

import pygame

from ...config.constants import MAIN_PATH
from .contract_acquisition import ContractView, fill_document

if TYPE_CHECKING:
    from ...game import Game

DEED_TEXT_PATH = os.path.join(MAIN_PATH, "assets", "texts", "contracts", "land_deed.json")
#: The plat's ink, the bought plots' red and the paper under it
PLAT_INK = (60, 40, 20)
PLAT_NEW = (150, 45, 30)
PLAT_PAPER = (232, 220, 192)
#: Width of the plat in px, its height following the land's shape
PLAT_WIDTH = 120

NUMBERS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


def needs_deed(farm) -> bool:
    """Whether buying land now first wants the deed signed: the player owns none yet."""
    return not farm.land.owned


def describe_plots(count: int) -> str:
    """'one plot', 'three plots', '14 plots'."""
    word = NUMBERS[count - 1] if 1 <= count <= len(NUMBERS) else str(count)
    return f"{word} plot" if count == 1 else f"{word} plots"


def deed_text(count: int, price: float) -> Tuple[List[str], str]:
    """The deed's lines (title first) and its signature line, for ``count`` plots at ``price`` coins."""
    try:
        with open(DEED_TEXT_PATH, "r", encoding="utf-8") as f:
            document = json.load(f)
    except (OSError, ValueError):
        return ["Deed of Land\n", f"{describe_plots(count)} for {price:.0f} coins.\n"], ""
    return fill_document(document, {"plots": describe_plots(count), "price": f"{price:.0f}"})


def draw_plat(land, new: Iterable[Tuple[int, int]], width: int = PLAT_WIDTH) -> pygame.Surface:
    """A surveyor's plat of the site the ``new`` plots lie in: plots owned hatched, ``new`` ones red, the rest empty."""
    new = set(new)
    site = next((land.site_of(p) for p in new if land.site_of(p) is not None), None) or land.sites[0]
    columns, rows = site.columns, site.rows
    cell = max(4, width // columns)
    surface = pygame.Surface((cell * columns + 1, cell * rows + 1), pygame.SRCALPHA)
    surface.fill((*PLAT_PAPER, 255))
    for r in range(rows):
        for c in range(columns):
            rect = pygame.Rect(c * cell, r * cell, cell + 1, cell + 1)
            col, row = site.column + c, site.row + r
            if (col, row) in new:
                surface.fill(PLAT_NEW, rect.inflate(-2, -2))
            elif (col, row) in land.owned:
                for d in range(-cell, cell, 4):
                    pygame.draw.line(surface, PLAT_INK, (rect.x + max(0, d), rect.y + max(0, -d)),
                                     (rect.x + min(cell, cell + d), rect.y + min(cell, cell - d)))
            pygame.draw.rect(surface, (*PLAT_INK, 110), rect, 1)
    pygame.draw.rect(surface, PLAT_INK, surface.get_rect(), 2)
    return surface


class LandDeedView(ContractView):
    """The deed to sign before the first plots are bought."""

    def __init__(self, screen: pygame.Surface, game: 'Game', plots: Iterable[Tuple[int, int]], price: float,
                 on_signed: Callable[[], None]) -> None:
        self.plots = list(plots)
        self.price = price
        self.on_signed = on_signed
        super().__init__(screen, game, contract_type="Land Deed", contract_seasons=0, contract_cost=round(price))

    def _document(self) -> Tuple[List[str], str]:
        return deed_text(len(self.plots), self.price)

    def _picture(self, image_file: str) -> Optional[pygame.Surface]:
        return draw_plat(self.game.farm.land, self.plots)

    def _finalize_contract(self) -> None:
        """Stamped: the plots are bought (the farm charges for them); no snapshot is kept."""
        if self.finalized:
            return
        self.finalized = True
        self.game.state.log_event("LICENSE", f"Deed of land signed: {describe_plots(len(self.plots))}")
        self.on_signed()


def open_land_deed(game_state, plots: Iterable[Tuple[int, int]], price: float, on_signed: Callable[[], None]) -> None:
    """Pause the game and lay the deed before the player."""
    game_state.previous_time_level = game_state.time_level
    game_state.time_level = 1
    game_state.contract_acquisition = LandDeedView(game_state.screen, game_state.game, plots, price, on_signed)
