"""Purchase confirmation dialog for buyable buildings (Warehouse, and Home to live in)."""

import pygame
from typing import TYPE_CHECKING, List, Tuple, Union
from .loan_dialog import _BaseDialog, _close_dialog
from ...config.colors import BLACK, DARK_BROWN, DARK_GREEN, DARK_RED, SANDY_BROWN
from ...config.constants import RANK_UNLOCKS
from ...models.institutions.home import Home

if TYPE_CHECKING:
    from ...game_state import GameState
    from ...models.institutions.warehouse import Warehouse

#: The extra height a home's dialog takes for the line saying what moved its price
HOME_EXTRA_H = 26


def open_buy_building_dialog(game_state: 'GameState', building: Union['Warehouse', Home]) -> None:
    game_state.info_window = BuyBuildingDialog(game_state.screen, game_state, building)


def _percent(factor: float) -> str:
    change = round((factor - 1.0) * 100)
    return "as usual" if change == 0 else f"{change:+d}%"


class BuyBuildingDialog(_BaseDialog):
    W, H = 400, 248

    def __init__(self, screen: pygame.Surface, game_state: 'GameState',
                 warehouse: Union['Warehouse', Home]) -> None:
        self.is_home = isinstance(warehouse, Home)
        super().__init__(screen, game_state, self.W, self.H + (HOME_EXTRA_H if self.is_home else 0))
        self.H = self.panel.height
        self.warehouse = warehouse
        self.house = game_state.active_house_menu  # enables distance-based close in map_view

        btn_y = self.panel.bottom - self.BTN_H - self.PAD
        half_w = (self.W - 3 * self.PAD) // 2
        self.buy_btn = pygame.Rect(self.panel.left + self.PAD, btn_y, half_w, self.BTN_H)
        self.cancel_btn = pygame.Rect(
            self.panel.left + 2 * self.PAD + half_w, btn_y, half_w, self.BTN_H
        )

    def _sim(self):
        return getattr(self.game_state.game, "sim", None)

    def price(self) -> float:
        """What it costs now: a warehouse its fixed price, a home today's (models/home_price.py)."""
        if self.is_home:
            return self.warehouse.price_today(self._sim())
        return self.warehouse.buy_price

    def handle_click(self, pos: Tuple[int, int]) -> bool:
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
                if self.is_home:
                    depot.buy_home(self.warehouse, price, self.game_state)
                else:
                    depot.buy_warehouse(self.warehouse, self.game_state)
                _close_dialog(self.game_state)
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

    def lines(self) -> List[Tuple[str, Tuple[int, int, int]]]:
        """The dialog's lines of text with their colours."""
        depot = self.game_state.game.depot
        price = self.price()
        can_afford = depot.money >= price
        name = self.warehouse.display_name or self.warehouse.name
        if self.is_home:
            quote = self.warehouse.quote(self._sim())
            lines = [
                (name, DARK_BROWN),
                (f"Price today:  {price:,} gold", DARK_RED if not can_afford else BLACK),
                (f"Timber & stone {_percent(quote.materials)},  housing {_percent(quote.housing)}", DARK_BROWN),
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

        for text, color in self.lines():
            y = self._text(surf, text, cx, y, color=color, center=True) + 4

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
