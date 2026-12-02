"""The cheats, offered in the in-game Menu only while the debug overlay is on (``show_map_debug``).

So far one cheat: money added or taken away, the amount typed in. It is booked apart from
everything earned or spent (``Depot.book_cheat``: income or an expense under "Cheating", in the
depot's accounts and charts, the statistics and the ledger), since it falls from the sky.
"""

import os
from typing import Any, Dict, Optional, Tuple

import pygame

from ...config.colors import BLACK, DARK_BROWN, DARK_GRAY, LIGHT_GRAY, WHITE
from ...config.constants import FONTS_PATH
from ..transaction_feedback import on_money_received, on_money_spent
from ..ui_utils import draw_9slice

MAX_DIGITS = 9            # the most digits the amount takes
WINDOW_SIZE = (520, 330)
FIELD_SIZE = (280, 44)
BUTTON_SIZE = (150, 42)

ADD, REMOVE, CLOSE = "Add Money", "Remove Money", "Close"


def _font(name: str, size: int) -> pygame.font.Font:
    try:
        return pygame.font.Font(os.path.join(FONTS_PATH, name), size)
    except Exception:
        return pygame.font.SysFont("serif", size)


class CheatWindow:
    """A modal window (``game_state.info_window``): an amount typed in, then added or taken away.

    Digits type, Backspace deletes, Enter adds, Escape or Close closes; it stays open after a
    cheat, so another can follow.
    """

    def __init__(self, game_state: Any) -> None:
        self.game_state = game_state
        self.screen: pygame.Surface = game_state.screen
        self.title_font = _font("Medici Text.ttf", 34)
        self.font = _font("Augusta.ttf", 22)
        self.small_font = _font("Augusta.ttf", 17)
        self.amount_text: str = ""

        self.rect = pygame.Rect((0, 0), WINDOW_SIZE)
        self.rect.center = self.screen.get_rect().center
        self.field_rect = pygame.Rect((0, 0), FIELD_SIZE)
        self.field_rect.midtop = (self.rect.centerx, self.rect.top + 135)
        y = self.rect.bottom - 70
        self.buttons: Dict[str, pygame.Rect] = {}
        labels = (ADD, REMOVE, CLOSE)
        gap = 12
        x = self.rect.centerx - (len(labels) * BUTTON_SIZE[0] + (len(labels) - 1) * gap) // 2
        for label in labels:
            self.buttons[label] = pygame.Rect((x, y), BUTTON_SIZE)
            x += BUTTON_SIZE[0] + gap

    # ── the cheat ──────────────────────────────────────────────────────────

    def amount(self) -> int:
        """The amount typed in, nought for none."""
        return int(self.amount_text) if self.amount_text else 0

    def apply(self, sign: int) -> bool:
        """Add (sign 1) or take away (sign -1) the amount typed in; whether anything was done."""
        amount = self.amount()
        game = self.game_state.game
        if amount <= 0 or game is None:
            self.game_state.show_hint("Type an amount first.")
            return False
        game.depot.book_cheat(sign * amount)
        if sign > 0:
            self.game_state.log_event("CHEAT", f"Cheated {amount:,} coins in")
            on_money_received(self.game_state, amount)
        else:
            self.game_state.log_event("CHEAT", f"Cheated {amount:,} coins away")
            on_money_spent(self.game_state, amount)
        self.amount_text = ""
        return True

    # ── input ──────────────────────────────────────────────────────────────

    def handle_key(self, event: pygame.event.Event) -> Optional[str]:
        """Typing into the field; Enter adds, Escape closes ("Back")."""
        if event.type != pygame.KEYDOWN:
            return None
        if event.key == pygame.K_ESCAPE:
            return "Back"
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.apply(1)
        elif event.key == pygame.K_BACKSPACE:
            self.amount_text = self.amount_text[:-1]
        elif event.unicode and event.unicode.isdigit() and len(self.amount_text) < MAX_DIGITS:
            if self.amount_text or event.unicode != "0":    # no leading noughts
                self.amount_text += event.unicode
        return None

    def handle_click(self, pos: Tuple[int, int]) -> Optional[str]:
        if self.buttons[ADD].collidepoint(pos):
            self.apply(1)
        elif self.buttons[REMOVE].collidepoint(pos):
            self.apply(-1)
        elif self.buttons[CLOSE].collidepoint(pos) or not self.rect.collidepoint(pos):
            return "Back"
        return None

    # ── drawing ────────────────────────────────────────────────────────────

    def draw(self) -> None:
        overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 128))
        self.screen.blit(overlay, (0, 0))
        frame = getattr(self.game_state.game, "pic_info_window", None)
        if frame is not None:
            draw_9slice(self.screen, frame, self.rect)
        else:
            pygame.draw.rect(self.screen, LIGHT_GRAY, self.rect)
            pygame.draw.rect(self.screen, DARK_GRAY, self.rect, 2)

        title = self.title_font.render("Cheats", True, DARK_BROWN)
        self.screen.blit(title, title.get_rect(midtop=(self.rect.centerx, self.rect.top + 22)))
        depot = getattr(self.game_state.game, "depot", None)
        money = depot.money if depot is not None else 0.0
        line = self.font.render(f"Money: {money:,.2f}", True, BLACK)
        self.screen.blit(line, line.get_rect(midtop=(self.rect.centerx, self.rect.top + 72)))
        note = self.small_font.render("Booked as cheating in the accounts and statistics", True, DARK_GRAY)
        self.screen.blit(note, note.get_rect(midtop=(self.rect.centerx, self.rect.top + 104)))

        pygame.draw.rect(self.screen, WHITE, self.field_rect)
        pygame.draw.rect(self.screen, DARK_BROWN, self.field_rect, 2)
        caret = "|" if pygame.time.get_ticks() // 500 % 2 == 0 else ""
        shown = f"{self.amount():,}" if self.amount_text else ""
        text = self.font.render(shown + caret, True, BLACK)
        self.screen.blit(text, text.get_rect(midleft=(self.field_rect.left + 12, self.field_rect.centery)))
        if not self.amount_text:
            hint = self.small_font.render("Type an amount", True, DARK_GRAY)
            self.screen.blit(hint, hint.get_rect(midright=(self.field_rect.right - 12, self.field_rect.centery)))

        mouse = pygame.mouse.get_pos()
        for label, rect in self.buttons.items():
            hovered = rect.collidepoint(mouse)
            pygame.draw.rect(self.screen, LIGHT_GRAY if hovered else WHITE, rect)
            pygame.draw.rect(self.screen, DARK_GRAY, rect, 2)
            surf = self.small_font.render(label, True, WHITE if hovered else BLACK)
            self.screen.blit(surf, surf.get_rect(center=rect.center))
