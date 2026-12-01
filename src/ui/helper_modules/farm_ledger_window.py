"""The farm's ledger: what the chicken farm took and brought in, season by season, and whether it pays.

"Farm Ledger" in a coop's menu (farm_menus.py) opens it: a sheet of the
depot's counting house (ledger_style.py) with four columns, this season so
far, the last, this calendar year and the farm's whole life, and three blocks
of rows:

- **The flock**: eggs laid, spoiled or lost, chicks hatched, birds dead (of
  neglect apart) and the units of food used;
- **Brought in**: the eggs handed to the player (at the market's price on the
  day), those the herder sold, and the birds sold back;
- **Spent**: the food (at the market's price on the day it left the stores),
  the herder's wage and the birds bought, giving the **running profit**; then
  land and buildings, giving the **profit**.

Under them the ledger's verdict (``ledger.verdict``): last season's running
profit and how long the land and buildings take to pay back at that rate.
Any click off the sheet, "Done" or Escape puts it away; it closes by itself
when the player walks off, like a house's menu. The figures are
src/sim/farm/ledger.py's.
"""
from typing import TYPE_CHECKING, Callable, List, Optional, Sequence, Tuple

import pygame

from ...config.constants import SCREEN_HEIGHT, SCREEN_WIDTH, SIDEBAR_WIDTH
from ...sim.farm.ledger import (
    BIRDS, BIRDS_SOLD, BUILDING, EGG_SALES, LAND, WAGES, SeasonBook, previous_season, season_name, season_of,
    verdict,
)
from ..layout_modules.ledger_style import FAINT_INK, GAIN_INK, INK, LOSS_INK, RULE, RUBRIC, divider, font, leader, sheet
from .charter_style import draw_button
from .loan_dialog import _close_dialog

if TYPE_CHECKING:
    from ...game_state import GameState

OPTION = "Farm Ledger"
SHEET_SIZE = (1060, 880)
PAD = 64                       # the sheet's frame and a margin
TOP = 92                       # the first line under the title's tablet
LABEL_W = 400                  # the rows' labels
COLUMN_W = 135                 # each column of figures
LINE_H = 25
HEADING_H = 30
BUTTON_H = 40
SHADOW = (0, 0, 0, 90)

#: A row: its label, how its figure is read from a book, and whether it is coins (else a count);
#: a row of coins in bold is a sum, signed and coloured
Row = Tuple[str, Callable[[SeasonBook], float], bool, bool]


def _feed_units(book: SeasonBook) -> float:
    return sum(book.feed.values())


FLOCK: Sequence[Row] = (
    ("Eggs laid", lambda b: b.count("eggs_laid"), False, False),
    ("Eggs spoiled or lost", lambda b: b.count("eggs_spoiled") + b.count("eggs_lost") + b.count("eggs_rotted"),
     False, False),
    ("Chicks hatched", lambda b: b.count("chicks_hatched"), False, False),
    ("Birds died of old age", lambda b: b.count("died_old_age"), False, False),
    ("Birds died of neglect", lambda b: b.count("died_neglect"), False, False),
    ("Food used, units", _feed_units, False, False),
)
BROUGHT_IN: Sequence[Row] = (
    ("Eggs handed to you, at market", lambda b: b.eggs_value, True, False),
    ("Eggs your herder sold", lambda b: b.money_in(EGG_SALES), True, False),
    ("Chickens sold", lambda b: b.money_in(BIRDS_SOLD), True, False),
)
SPENT: Sequence[Row] = (
    ("Food, at market", lambda b: b.feed_value, True, False),
    ("Herder's wage", lambda b: -b.money_in(WAGES), True, False),
    ("Chickens bought", lambda b: -b.money_in(BIRDS), True, False),
    ("Running profit", lambda b: b.running_profit, True, True),
    ("Land", lambda b: -b.money_in(LAND), True, False),
    ("Buildings", lambda b: -b.money_in(BUILDING), True, False),
    ("Profit", lambda b: b.profit, True, True),
)
BLOCKS = (("The flock", FLOCK), ("Brought in", BROUGHT_IN), ("Spent", SPENT))


def open_farm_ledger(game_state: 'GameState', house=None) -> None:
    game_state.info_window = FarmLedgerWindow(game_state.screen, game_state, house)


def columns(game_state: 'GameState') -> List[Tuple[str, SeasonBook]]:
    """The four columns: this season so far, the last, this year and the whole farm, each its heading."""
    ledger = game_state.game.farm.ledger
    now = season_of(game_state.date)
    last = previous_season(now)
    whole = "All Time" if ledger.earlier is not None or ledger.first_season() is None \
        else f"Since {season_name(ledger.first_season())}"
    return [(season_name(now), ledger.season(now)), (season_name(last), ledger.season(last)),
            (f"Year {now[0]}", ledger.year(now[0])), (whole, ledger.whole())]


def figure(value: float, coins: bool, signed: bool) -> str:
    """A figure as the ledger writes it: '-' for nothing, coins to a tenth, a sum with its sign."""
    if abs(value) < 0.05:
        return "-"
    if not coins:
        return f"{value:,.0f}"
    return f"{value:+,.1f}" if signed else f"{value:,.1f}"


class FarmLedgerWindow:
    """The farm's ledger, in the middle of the screen."""

    def __init__(self, screen: pygame.Surface, game_state: 'GameState', house=None) -> None:
        self.screen = screen
        self.game_state = game_state
        self.house = house                  # map_view closes it when the player walks off
        self.blank = sheet(SHEET_SIZE, "Farm Ledger")
        total_w = SCREEN_WIDTH + SIDEBAR_WIDTH
        self.panel = self.blank.get_rect(center=(total_w // 2, SCREEN_HEIGHT // 2))
        self._done: Optional[pygame.Rect] = None

    # -- the event interface ------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            _close_dialog(self.game_state)

    def handle_click(self, pos: Tuple[int, int]) -> bool:
        if not self.panel.collidepoint(pos):
            _close_dialog(self.game_state)
            return True
        local = (pos[0] - self.panel.left, pos[1] - self.panel.top)
        if self._done is None:
            self._draw_sheet(local)
        if self._done.collidepoint(local):
            _close_dialog(self.game_state)
        return True

    def button_rect(self) -> Optional[pygame.Rect]:
        """"Done" on the screen, as last drawn (for the tests)."""
        return self._done.move(self.panel.topleft) if self._done else None

    # -- drawing ----------------------------------------------------------------

    def _draw_sheet(self, mouse: Tuple[int, int]) -> pygame.Surface:
        page = self.blank.copy()
        width = page.get_width()
        cols = columns(self.game_state)
        right = width - PAD
        col_right = [right - (len(cols) - 1 - i) * COLUMN_W for i in range(len(cols))]
        y = TOP
        for (heading, _), x in zip(cols, col_right):
            words = font(19).render(heading, True, RUBRIC)
            page.blit(words, words.get_rect(topright=(x, y)))
        y += HEADING_H
        pygame.draw.line(page, RULE, (PAD, y - 6), (right, y - 6), 2)
        for title, rows in BLOCKS:
            page.blit(font(22).render(title, True, RUBRIC), (PAD, y))
            y += HEADING_H
            for label, read, coins, signed in rows:
                y = self._draw_row(page, y, label, [read(book) for _, book in cols], col_right, coins, signed)
            y += 8
        divider(page, (width // 2, y + 4), 160)
        y += 22
        self._draw_words(page, verdict(self.game_state.game.farm.ledger, season_of(self.game_state.date)),
                         pygame.Rect(PAD, y, width - 2 * PAD, 60), 19, INK)
        foot = "Food is valued at the market's price on the day it left your stores, eggs on the day you got them."
        if self.game_state.game.farm.ledger.earlier is not None:
            foot += " Before the ledger was kept, only money and counts were booked."
        note = font(15).render(foot, True, FAINT_INK)
        page.blit(note, note.get_rect(midbottom=(width // 2, page.get_height() - PAD - BUTTON_H - 12)))
        self._done = pygame.Rect(0, 0, 140, BUTTON_H)
        self._done.midbottom = (width // 2, page.get_height() - PAD + 14)
        draw_button(page, self._done, "Done", font(19), self._done.collidepoint(mouse), True)
        return page

    def _draw_row(self, page: pygame.Surface, y: int, label: str, values: Sequence[float],
                  col_right: Sequence[int], coins: bool, signed: bool) -> int:
        """One line of figures under its label, a sum bold over a rule; returns the next line's top."""
        if signed:
            pygame.draw.line(page, RULE, (PAD + LABEL_W - 40, y - 2), (col_right[-1], y - 2), 1)
        text_font = font(19 if signed else 18)
        text_font.set_bold(signed)
        words = text_font.render(label, True, INK)
        page.blit(words, (PAD + (0 if signed else 14), y))
        leader(page, PAD + 14 + words.get_width() + 8, col_right[0] - COLUMN_W + 30, y + LINE_H // 2 + 2)
        for value, x in zip(values, col_right):
            ink = INK if not signed or abs(value) < 0.05 else (GAIN_INK if value > 0 else LOSS_INK)
            if abs(value) < 0.05:
                ink = FAINT_INK
            shown = text_font.render(figure(value, coins, signed), True, ink)
            page.blit(shown, shown.get_rect(topright=(x, y)))
        text_font.set_bold(False)
        return y + LINE_H

    @staticmethod
    def _draw_words(page: pygame.Surface, text: str, rect: pygame.Rect, size: int, colour) -> None:
        """Words wrapped into `rect`, centred line by line."""
        line_font = font(size)
        lines: List[str] = []
        line = ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if line and line_font.size(trial)[0] > rect.width:
                lines.append(line)
                line = word
            else:
                line = trial
        if line:
            lines.append(line)
        y = rect.top
        step = max(line_font.get_linesize(), line_font.size("Ag")[1]) + 6     # this face reports too little
        for words in lines:
            shown = line_font.render(words, True, colour)
            page.blit(shown, shown.get_rect(midtop=(rect.centerx, y)))
            y += step

    def draw(self, alpha_scale: float = 1.0) -> None:
        if alpha_scale <= 0:
            return
        position = pygame.mouse.get_pos()
        page = self._draw_sheet((position[0] - self.panel.left, position[1] - self.panel.top))
        shadow = pygame.Surface(page.get_size(), pygame.SRCALPHA)
        shadow.fill(SHADOW)
        if alpha_scale < 1.0:
            page.set_alpha(round(255 * alpha_scale))
            shadow.fill((0, 0, 0, round(SHADOW[3] * alpha_scale)))
        self.screen.blit(shadow, self.panel.move(10, 12))
        self.screen.blit(page, self.panel)
