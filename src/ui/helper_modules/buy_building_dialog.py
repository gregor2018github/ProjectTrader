"""Purchase confirmation dialog for buyable buildings (Warehouse, and Home to live in).

A home's price follows the economy (models/home_price.py): a "?" after it opens a
note beside the dialog explaining how today's price was found
(`explanation_lines`); any click or Escape puts the note away again.
"""

import pygame
from typing import TYPE_CHECKING, List, Tuple, Union
from .loan_dialog import _BaseDialog, _close_dialog
from ...config.colors import BLACK, DARK_BROWN, DARK_GREEN, DARK_RED, SANDY_BROWN
from ...config.constants import RANK_UNLOCKS
from ...models.home_price import (
    GROWTH_DAYS, HOUSING_SENSITIVITY, MATERIAL_ELASTICITY, PRICE_DAYS, PRICE_FLOOR, PRICE_CEILING, HomeQuote,
)
from ...models.institutions.home import Home

if TYPE_CHECKING:
    from ...game_state import GameState
    from ...models.institutions.warehouse import Warehouse

#: The extra height a home's dialog takes for its line with the usual price
HOME_EXTRA_H = 26
#: The "?" after a home's price: its diameter and the gap before it, in px
INFO_SIZE = 22
INFO_GAP = 8
#: The note explaining the price: its width, the gap to the dialog, its padding and paragraph spacing
NOTE_W = 460
NOTE_GAP = 12
NOTE_PAD = 16
NOTE_PARAGRAPH = 8
NOTE_BG = (244, 232, 204)


def open_buy_building_dialog(game_state: 'GameState', building: Union['Warehouse', Home]) -> None:
    game_state.info_window = BuyBuildingDialog(game_state.screen, game_state, building)


def _percent(factor: float) -> str:
    change = round((factor - 1.0) * 100)
    return "as usual" if change == 0 else f"{change:+d}%"


def _gold(value: float) -> str:
    return f"{value:,.0f} gold"


def explanation_lines(q: HomeQuote) -> List[Tuple[str, bool]]:
    """How a home's price today was found, as paragraphs: (text, is_heading)."""
    lines: List[Tuple[str, bool]] = [(f"Usual price of the house: {_gold(q.base)}", True)]

    lines.append((f"Timber & stone: {_percent(q.materials)}", True))
    if q.material_prices:
        told = ", ".join(f"{m.name} {m.recent:.2f} a unit (usually {m.usual:.2f})" for m in q.material_prices)
        share = "half" if MATERIAL_ELASTICITY == 0.5 else f"{MATERIAL_ELASTICITY:.0%}"
        lines.append((f"A house is built of them. Over the last {PRICE_DAYS} days they have cost {told} at the market. "
                      f"A house is more than its timber, so its price moves by {share} as much as theirs.", False))
    else:
        lines.append(("No market prices yet: as usual.", False))

    growth = q.growth
    word = "growing" if growth > 0.0005 else "shrinking" if growth < -0.0005 else "steady"
    lines.append((f"The town is {word}: {_percent(q.housing)}", True))
    if q.people_now and q.people_then:
        ago = "a year ago" if q.growth_days >= GROWTH_DAYS else f"{q.growth_days} days ago"
        times = "twice" if HOUSING_SENSITIVITY == 2 else f"{HOUSING_SENSITIVITY:g} times"
        lines.append((f"{q.people_now:,} people live in town, {q.people_then:,} {ago} ({growth:+.1%}). "
                      f"A growing town asks more for a house, a shrinking one less: {times} its growth.", False))
    else:
        lines.append(("Too early to tell how the town is growing: as usual.", False))

    if q.at_floor or q.at_ceiling:
        bound, share = ("lowest", PRICE_FLOOR) if q.at_floor else ("highest", PRICE_CEILING)
        lines.append((f"Held at its {bound} price", True))
        lines.append((f"It would come to {_gold(q.base * q.unclamped)}, but a house never costs less than "
                      f"{PRICE_FLOOR:.0%} or more than {PRICE_CEILING:.0%} of its usual price.", False))

    lines.append((f"Price today: {_gold(q.price)}", True))
    return lines


def _wrap(text: str, font: pygame.font.Font, width: int) -> List[str]:
    words, rows, row = text.split(), [], ""
    for word in words:
        trial = f"{row} {word}".strip()
        if row and font.size(trial)[0] > width:
            rows.append(row)
            row = word
        else:
            row = trial
    if row:
        rows.append(row)
    return rows


class BuyBuildingDialog(_BaseDialog):
    W, H = 400, 248

    def __init__(self, screen: pygame.Surface, game_state: 'GameState',
                 warehouse: Union['Warehouse', Home]) -> None:
        self.is_home = isinstance(warehouse, Home)
        super().__init__(screen, game_state, self.W, self.H + (HOME_EXTRA_H if self.is_home else 0))
        self.H = self.panel.height
        self.warehouse = warehouse
        self.house = game_state.active_house_menu  # enables distance-based close in map_view
        self.explaining = False                    # the note on the price is open

        btn_y = self.panel.bottom - self.BTN_H - self.PAD
        half_w = (self.W - 3 * self.PAD) // 2
        self.buy_btn = pygame.Rect(self.panel.left + self.PAD, btn_y, half_w, self.BTN_H)
        self.cancel_btn = pygame.Rect(
            self.panel.left + 2 * self.PAD + half_w, btn_y, half_w, self.BTN_H
        )

    def _sim(self):
        return getattr(self.game_state.game, "sim", None)

    def quote(self) -> HomeQuote:
        """A home's price today and what makes it up."""
        return self.warehouse.quote(self._sim())

    def price(self) -> float:
        """What it costs now: a warehouse its fixed price, a home today's (models/home_price.py)."""
        if self.is_home:
            return self.warehouse.price_today(self._sim())
        return self.warehouse.buy_price

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.explaining and event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.explaining = False

    def handle_click(self, pos: Tuple[int, int]) -> bool:
        if self.explaining:
            # The note takes the next click, wherever it is, to go away
            self.explaining = False
            return True
        if self.is_home and self.info_rect().collidepoint(pos):
            self.explaining = True
            return True
        if self.close_rect.collidepoint(pos) or not self.panel.collidepoint(pos):
            _close_dialog(self.game_state)
            return True
        if self.cancel_btn.collidepoint(pos):
            _close_dialog(self.game_state)
            return True
        if self.buy_btn.collidepoint(pos):
            depot = self.game_state.game.depot
            price = self.price()
            if not self._rank_allows():
                self.game_state.show_hint(f"Only a {self._rank_needed()} or higher may buy this building.")
            elif depot.money >= price:
                _close_dialog(self.game_state)
                if self.is_home:
                    # A house is bought by signing its deed, at the price shown now (home_deed.py)
                    from .home_deed import open_home_deed
                    open_home_deed(self.game_state, self.warehouse, price)
                else:
                    depot.buy_warehouse(self.warehouse, self.game_state)
            else:
                self.game_state.show_hint("Not enough money to purchase this building.")
        return True

    def _unlock(self) -> str:
        """Which of RANK_UNLOCKS this building asks for (an unknown name in Tiled: the plain one)."""
        unlock = getattr(self.warehouse, "buy_unlock", "buy_buildings")
        return unlock if unlock in RANK_UNLOCKS else "buy_buildings"

    def _rank_needed(self) -> str:
        return RANK_UNLOCKS[self._unlock()]

    def _rank_allows(self) -> bool:
        return self.game_state.game.merchant_rank.has_unlocked(self._unlock())

    @staticmethod
    def _price_text(price: float) -> str:
        return f"Price today:  {price:,} gold"

    def _first_line_top(self) -> int:
        return self.panel.top + self.HDR + self.PAD

    def info_rect(self) -> pygame.Rect:
        """The "?" after a home's price, on the screen: the price line and it are centred together."""
        name = self.warehouse.display_name or self.warehouse.name
        top = self._first_line_top() + self.body_font.size(name)[1] + 4
        text_w, text_h = self.body_font.size(self._price_text(self.price()))
        left = self.panel.centerx - (text_w + INFO_GAP + INFO_SIZE) // 2 + text_w + INFO_GAP
        return pygame.Rect(left, top + (text_h - INFO_SIZE) // 2, INFO_SIZE, INFO_SIZE)

    def note_rect(self, height: int) -> pygame.Rect:
        """Where the note on the price goes: beside the dialog, right if there is room, else left."""
        screen_w = self.screen.get_width()
        left = self.panel.right + NOTE_GAP
        if left + NOTE_W > screen_w:
            left = max(0, self.panel.left - NOTE_GAP - NOTE_W)
        top = max(0, min(self.panel.top, self.screen.get_height() - height))
        return pygame.Rect(left, top, NOTE_W, height)

    def lines(self) -> List[Tuple[str, Tuple[int, int, int]]]:
        """The dialog's lines of text with their colours."""
        depot = self.game_state.game.depot
        price = self.price()
        can_afford = depot.money >= price
        name = self.warehouse.display_name or self.warehouse.name
        if self.is_home:
            lines = [
                (name, DARK_BROWN),
                (self._price_text(price), DARK_RED if not can_afford else BLACK),
                (f"Usual price:  {self.warehouse.buy_price:,} gold", DARK_BROWN),
                ("A home of your own: rest here any time", DARK_GREEN),
                (f"Your money:  {depot.money:,.0f} gold", BLACK),
            ]
        else:
            lines = [
                (name, DARK_BROWN),
                (f"Price:  {price:,} gold", DARK_RED if not can_afford else BLACK),
                (f"Storage gained:  {self.warehouse.buy_slots} slots of {self.warehouse.buy_slot_size}", DARK_GREEN),
                (f"Your money:  {depot.money:,.0f} gold", BLACK),
            ]
        if not self._rank_allows():
            # Takes the place of the money line, so the panel needs no more room
            lines[-1] = (f"Only a {self._rank_needed()} or higher may buy", DARK_RED)
        return lines

    def draw(self, alpha_scale: float = 1.0) -> None:
        if alpha_scale <= 0:
            return

        use_temp = alpha_scale < 1.0
        if use_temp:
            surf = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
            off = (-self.panel.left, -self.panel.top)
        else:
            surf = self.screen
            off = (0, 0)

        self._draw_panel(surf, off)
        self._draw_close_btn(surf, off)
        self._draw_title(surf, off, "Buy a Home" if self.is_home else "Purchase Building")

        depot = self.game_state.game.depot
        can_afford = depot.money >= self.price()
        rank_allows = self._rank_allows()

        p = self.panel.move(*off)
        cx = p.centerx
        y = p.top + self.HDR + self.PAD

        for index, (text, color) in enumerate(self.lines()):
            if self.is_home and index == 1:
                # The price and its "?" centred together
                text_w = self.body_font.size(text)[0]
                left = cx - (text_w + INFO_GAP + INFO_SIZE) // 2
                y = self._text(surf, text, left, y, color=color) + 4
                continue
            y = self._text(surf, text, cx, y, color=color, center=True) + 4
        if self.is_home:
            self._draw_info_button(surf, self.info_rect().move(*off))

        mouse = pygame.mouse.get_pos()
        buy_r = self.buy_btn.move(*off)
        cancel_r = self.cancel_btn.move(*off)

        buy_label = "Rank Too Low" if not rank_allows else "Buy" if can_afford else "Can't Afford"
        buy_border = DARK_GREEN if can_afford and rank_allows else DARK_RED
        self._draw_btn(surf, buy_r, buy_label, mouse, border=buy_border)
        self._draw_btn(surf, cancel_r, "Cancel", mouse)

        if use_temp:
            surf.set_alpha(int(255 * alpha_scale))
            self.screen.blit(surf, self.panel.topleft)
        if self.explaining and not use_temp:
            self._draw_note()

    def _draw_info_button(self, surf: pygame.Surface, rect: pygame.Rect) -> None:
        hovered = rect.collidepoint(pygame.mouse.get_pos()) or self.explaining
        pygame.draw.circle(surf, DARK_BROWN if hovered else SANDY_BROWN, rect.center, INFO_SIZE // 2)
        pygame.draw.circle(surf, DARK_BROWN, rect.center, INFO_SIZE // 2, 2)
        mark = self.body_font.render("?", True, SANDY_BROWN if hovered else DARK_BROWN)
        surf.blit(mark, mark.get_rect(center=(rect.centerx, rect.centery + 1)))

    def _draw_note(self) -> None:
        """The note beside the dialog explaining how today's price was found."""
        width = NOTE_W - 2 * NOTE_PAD
        line_h = self.body_font.get_linesize()
        title_h = self.title_font.get_linesize()
        blocks = []
        for text, heading in explanation_lines(self.quote()):
            blocks.append((_wrap(text, self.body_font, width), heading))
        height = NOTE_PAD * 2 + title_h + NOTE_PARAGRAPH + sum(
            len(rows) * line_h + (NOTE_PARAGRAPH if heading else 0) for rows, heading in blocks)
        rect = self.note_rect(height)
        pygame.draw.rect(self.screen, NOTE_BG, rect)
        pygame.draw.rect(self.screen, DARK_BROWN, rect, 3)
        pygame.draw.rect(self.screen, DARK_BROWN, rect.inflate(-10, -10), 1)
        title = self.title_font.render("How the price is found", True, DARK_BROWN)
        self.screen.blit(title, title.get_rect(centerx=rect.centerx, top=rect.top + NOTE_PAD))
        y = rect.top + NOTE_PAD + title_h + NOTE_PARAGRAPH
        for rows, heading in blocks:
            if heading:
                y += NOTE_PARAGRAPH
            for row in rows:
                colour = DARK_BROWN if heading else BLACK
                rendered = self.body_font.render(row, True, colour)
                self.screen.blit(rendered, (rect.left + NOTE_PAD, y))
                y += line_h
