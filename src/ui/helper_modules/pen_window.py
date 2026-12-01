"""The pen's sheet: how a pen of the player's farm is doing, at a glance.

"Look at the Pen" in a coop's menu (farm_menus.py) opens it: a parchment
sheet like the trough's (the guild's records' parchment, ``framed_sheet``)
with

- two bars, water and food, filled by the days the pen's troughs last its
  birds (full at ``SCALE_DAYS``), red with less than ``LOW_DAYS`` left;
- under them each trough of the pen drawn as it looks on the map now (its
  picture shows what is in it and how full), with what it holds;
- beside them what there is to tell (``pen_lines``): the birds and the coops'
  places, the eggs lying and under broody hens, the laying, how the birds are,
  the feed bin, the herder, the basket and the bucket;
- a note in red when something is wrong (``pen_note``): no water or food left,
  birds sleeping out, or the ground churned to mud;
- "Collect Eggs" (as in the menu, its answer shown under the buttons), "Farm
  Ledger" (farm_ledger_window.py) and "Done".

It follows the farm as it changes while open, and closes if the coop no longer
stands in a pen. Any click off the sheet, "Done" or Escape puts it away; it
closes by itself when the player walks off (map_view, like a house's menu).
The figures are the farm's (``Farm.pen_summary``, src/sim/farm/).
"""
import os
from typing import TYPE_CHECKING, Callable, Dict, List, Optional, Tuple

import pygame

from ...config.constants import FONTS_PATH, SCREEN_HEIGHT, SCREEN_WIDTH, SIDEBAR_WIDTH
from ...models.minigames.tutorial_sheet import INK, RUBRIC, draw_divider, framed_sheet
from ...sim.farm.config import TROUGH
from ...sim.farm.troughs import WATER
from ..transaction_feedback import on_goods_received
from .charter_style import draw_button
from .loan_dialog import _close_dialog

if TYPE_CHECKING:
    from ...game_state import GameState

SHEET_SIZE = (940, 600)
PAD = 46
TOP = PAD + 96                  # the first line under the title and the birds' line
LEFT_W = 360                    # the bars' and troughs' column
TITLE_SIZE = 34
SUB_SIZE = 20
LABEL_SIZE = 20
TEXT_SIZE = 20
BUTTON_SIZE = 19
NOTE_SIZE = 18
LINE_GAP = 8
BUTTON_H = 40
BUTTON_GAP = 12
SHADOW = (0, 0, 0, 90)

#: The bars: full at so many days, red below so few
SCALE_DAYS = 7.0
LOW_DAYS = 1.0
BAR_H = 26
WATER_INK = (64, 112, 168)
FOOD_INK = (176, 128, 56)
LOW_INK = (160, 48, 36)
BAR_GROUND = (214, 196, 156)
BAR_EDGE = (110, 84, 52)
FAINT = (130, 112, 88)
#: The troughs drawn under the bars: their map picture so many times, at the most so many
TROUGH_ZOOM = 2
TROUGHS_SHOWN = 4


def _font(name: str, size: int) -> pygame.font.Font:
    try:
        return pygame.font.Font(os.path.join(FONTS_PATH, name), size)
    except Exception:
        return pygame.font.SysFont("times new roman", size)


def open_pen_window(game_state: 'GameState', house) -> None:
    game_state.info_window = PenWindow(game_state.screen, game_state, house)


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def days_words(days: Optional[float]) -> str:
    """How long the water or food lasts, in words."""
    if days is None:
        return "no birds to feed"
    if days <= 0.01:
        return "none left"
    if days < 1.0:
        return f"{days * 24:.0f} hours left"
    return f"{days:.1f} days left"


def bar_share(days: Optional[float]) -> float:
    """How full a bar is drawn: the days left against SCALE_DAYS, 0 to 1."""
    return 0.0 if not days else max(0.0, min(1.0, days / SCALE_DAYS))


def pen_lines(game, region, now) -> List[Tuple[str, str]]:
    """What the sheet tells of the pen beside its bars, (label, words) a line."""
    farm = game.farm
    summary = farm.pen_summary(region, now)
    stages: Dict[str, int] = {}
    for bird in farm.birds_in(region):
        stage = bird.neglect(farm.config)
        stages[stage] = stages.get(stage, 0) + 1
    room = summary["places"] - summary["birds"]
    coops = (f"{summary['places']} places, room for {room} more" if room > 0
             else f"{summary['places']} places, all taken" if room == 0
             else f"{summary['places']} places, {-room} sleep outside")
    eggs = _plural(summary["eggs"], "egg") + " lying"
    if summary["brooded"]:
        eggs += f", {summary['brooded']} under broody hens"
    lines = [("Coops", coops), ("Eggs", eggs),
             ("Laying", "no hens" if not summary["hens"] else "none now" if summary["laying_per_day"] < 0.05
              else f"about {summary['laying_per_day']:.1f} eggs a day"),
             ("How they are", ", ".join(f"{n} {stage.lower()}" for stage, n in sorted(stages.items())) or "no birds")]
    if farm.feed_bin:
        lines.append(("Feed bin", ", ".join(f"{n} {good}" for good, n in sorted(farm.feed_bin.items()))))
    if farm.herder is not None:
        lines.append(("Herder", f"{_plural(farm.herder.days_worked, 'day')} worked, "
                                f"{farm.herder.wages_paid:.1f} coins paid"))
    lines.append(("Your basket", _plural(len(farm.basket), "loose egg")))
    bucket = getattr(getattr(game, "player", None), "bucket", None)
    if bucket is not None:
        lines.append(("Your bucket", bucket.describe().capitalize()))
    return lines


def pen_note(game, region, now) -> str:
    """What is wrong with the pen, the worst first: no water or food left, birds sleeping out, the ground
    churned to mud; empty if nothing."""
    from .farm_menus import ground_words
    farm = game.farm
    summary = farm.pen_summary(region, now)
    empty = [what for what, days in (("water", summary["water_days"]), ("food", summary["food_days"]))
             if days is not None and days <= 0.01]
    if empty:
        return f"No {' and no '.join(empty)} left: the birds stop laying and weaken. Fill the troughs."
    if summary["birds"] > summary["places"]:
        return (f"{_plural(summary['birds'] - summary['places'], 'bird')} sleep outside: "
                "they lay less and suffer in the cold.")
    return ground_words(farm, region, summary["birds"])


class PenWindow:
    """A pen's sheet, in the middle of the screen."""

    def __init__(self, screen: pygame.Surface, game_state: 'GameState', house) -> None:
        self.screen = screen
        self.game_state = game_state
        self.house = house                  # the coop it was opened from; map_view closes it on walking off
        self.title_font = _font("Medici Text.ttf", TITLE_SIZE)
        self.sub_font = _font("Augusta.ttf", SUB_SIZE)
        self.label_font = _font("Medici Text.ttf", LABEL_SIZE)
        self.text_font = _font("Augusta.ttf", TEXT_SIZE)
        self.button_font = _font("RomanAntique.ttf", BUTTON_SIZE)
        self.note_font = _font("RomanAntique.ttf", NOTE_SIZE)
        self.blank = framed_sheet(SHEET_SIZE)
        total_w = SCREEN_WIDTH + SIDEBAR_WIDTH
        self.panel = self.blank.get_rect(center=(total_w // 2, SCREEN_HEIGHT // 2))
        self._hot: Dict[str, Tuple[pygame.Rect, Callable[[], Optional[str]], Optional[str]]] = {}
        self.answer = ""                    # what the last button press came to

    @property
    def region(self):
        """The pen the coop stands in now (None once it stands in none)."""
        return self.game_state.game.farm_map.pen_of_house(self.house)

    # -- the buttons ----------------------------------------------------------------

    def _collect(self) -> Optional[str]:
        game = self.game_state.game
        owner = game.farm_owner
        before = owner.holds("Eggs")
        outcome = game.farm.collect_eggs(self.region, owner)
        if outcome and owner.holds("Eggs") > before:
            on_goods_received(self.game_state, {"Eggs": owner.holds("Eggs") - before})
        return outcome.message

    def _ledger(self) -> Optional[str]:
        from .farm_ledger_window import open_farm_ledger
        open_farm_ledger(self.game_state, self.house)
        return None

    def buttons(self) -> List[Tuple[str, str, Callable[[], Optional[str]], Optional[str]]]:
        """(key, label, action, why it cannot be pressed or None) for each button."""
        farm = self.game_state.game.farm
        region = self.region
        eggs = sum(1 for e in farm.eggs_in(region) if not e.brooded) if region is not None else 0
        whole_dozens = len(farm.basket) >= farm.config.laying.eggs_per_unit
        return [
            ("collect", "Collect Eggs", self._collect,
             None if eggs or whole_dozens else "There are no eggs lying in the pen."),
            ("ledger", "Farm Ledger", self._ledger, None),
            ("done", "Done", lambda: _close_dialog(self.game_state), None),
        ]

    def button_rect(self, key: str) -> Optional[pygame.Rect]:
        """A button's rect on the screen, as last drawn (for the tests)."""
        entry = self._hot.get(key)
        return entry[0].move(self.panel.topleft) if entry else None

    # -- the event interface ------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            _close_dialog(self.game_state)

    def handle_click(self, pos: Tuple[int, int]) -> bool:
        if not self.panel.collidepoint(pos):
            _close_dialog(self.game_state)
            return True
        local = (pos[0] - self.panel.left, pos[1] - self.panel.top)
        if not self._hot:
            self._draw_sheet(local)
        for rect, action, blocked in self._hot.values():
            if rect.collidepoint(local):
                if blocked:
                    self.answer = blocked
                else:
                    self.answer = action() or ""
                return True
        return True

    # -- drawing ----------------------------------------------------------------

    def _draw_bar(self, page: pygame.Surface, x: int, y: int, label: str, days: Optional[float],
                  ink: Tuple[int, int, int]) -> int:
        """A labelled bar of the days the water or food lasts; returns the next line's top."""
        low = days is not None and days < LOW_DAYS
        page.blit(self.label_font.render(label, True, RUBRIC), (x, y))
        words = self.text_font.render(days_words(days), True, LOW_INK if low else (FAINT if days is None else INK))
        page.blit(words, words.get_rect(topright=(x + LEFT_W, y)))
        y += self.label_font.get_linesize() + 4
        bar = pygame.Rect(x, y, LEFT_W, BAR_H)
        pygame.draw.rect(page, BAR_GROUND, bar, border_radius=5)
        share = bar_share(days)
        if share > 0:
            filled = pygame.Rect(bar.left, bar.top, max(6, round(bar.width * share)), bar.height)
            pygame.draw.rect(page, LOW_INK if low else ink, filled, border_radius=5)
            shine = pygame.Rect(filled.left + 3, filled.top + 3, max(0, filled.width - 6), 5)
            pygame.draw.rect(page, tuple(min(255, c + 50) for c in (LOW_INK if low else ink)), shine,
                             border_radius=3)
        for day in range(1, int(SCALE_DAYS)):                     # a tick a day
            tx = bar.left + round(bar.width * day / SCALE_DAYS)
            pygame.draw.line(page, BAR_EDGE, (tx, bar.bottom - 6), (tx, bar.bottom - 1), 1)
        pygame.draw.rect(page, BAR_EDGE, bar, 2, border_radius=5)
        return bar.bottom + 18

    def _draw_troughs(self, page: pygame.Surface, x: int, y: int, region) -> None:
        """The pen's troughs as they look now, each with what it holds under it."""
        game = self.game_state.game
        farm = game.farm
        troughs = sorted(farm.layout.in_pen(region, TROUGH), key=lambda s: s.id)[:TROUGHS_SHOWN]
        if not troughs:
            page.blit(self.text_font.render("No trough in this pen.", True, LOW_INK), (x, y))
            return
        slot_w = LEFT_W // max(2, len(troughs))
        for i, structure in enumerate(troughs):
            cx = x + slot_w * i + slot_w // 2
            house = game.farm_map.houses.get(structure.id)
            picture = getattr(house, "image", None) if house is not None else None
            if picture is not None:
                w, h = picture.get_size()
                zoom = min(TROUGH_ZOOM, (slot_w - 10) / max(1, w))
                big = pygame.transform.scale(picture, (max(1, round(w * zoom)), max(1, round(h * zoom))))
                ground = pygame.Rect(0, 0, big.get_width() + 12, 16)
                ground.midbottom = (cx, y + 70)
                pygame.draw.ellipse(page, (150, 128, 90), ground)
                page.blit(big, big.get_rect(midbottom=(cx, y + 66)))
            contents = farm.troughs.get(structure.id)
            if not structure.built:
                words = "being built"
            elif contents is None or contents.empty:
                words = "empty"
            else:
                words = "water" if contents.kind == WATER else contents.kind
            label = self.note_font.render(words, True, LOW_INK if words == "empty" else INK)
            page.blit(label, label.get_rect(midtop=(cx, y + 74)))

    def _draw_sheet(self, mouse: Tuple[int, int]) -> pygame.Surface:
        page = self.blank.copy()
        sheet = page.get_rect()
        game = self.game_state.game
        now = self.game_state.date
        region = self.region
        title = self.title_font.render("Your Pen", True, INK)
        page.blit(title, title.get_rect(center=(sheet.centerx, PAD + 8)))
        draw_divider(page, (sheet.centerx, PAD + 38), 150)
        self._hot = {}
        if region is None:
            words = self.text_font.render("This coop stands in no pen.", True, LOW_INK)
            page.blit(words, words.get_rect(center=sheet.center))
            done = pygame.Rect(0, 0, 130, BUTTON_H)
            done.midbottom = (sheet.centerx, sheet.bottom - PAD - 26)
            draw_button(page, done, "Done", self.button_font, done.collidepoint(mouse), True)
            self._hot["done"] = (done, lambda: _close_dialog(self.game_state), None)
            return page
        summary = game.farm.pen_summary(region, now)
        birds = f"{_plural(summary['hens'], 'hen')} and {_plural(summary['roosters'], 'rooster')}"
        sub = self.sub_font.render(f"{birds} on {_plural(len(region.tiles), 'tile')}", True, INK)
        page.blit(sub, sub.get_rect(center=(sheet.centerx, PAD + 62)))

        # Left: the water and food bars, and the troughs under them
        x = PAD + 10
        y = self._draw_bar(page, x, TOP, "Water", summary["water_days"], WATER_INK)
        y = self._draw_bar(page, x, y, "Food", summary["food_days"], FOOD_INK)
        self._draw_troughs(page, x, y, region)

        # Right: what there is to tell
        rx = x + LEFT_W + 40
        rows = pen_lines(game, region, now)
        label_w = max(self.label_font.size(label)[0] for label, _ in rows) + 16
        ry = TOP
        for label, words in rows:
            page.blit(self.label_font.render(label, True, RUBRIC), (rx, ry))
            page.blit(self.text_font.render(words, True, INK), (rx + label_w, ry))
            ry += self.text_font.get_linesize() + LINE_GAP

        # The buttons along the bottom, and under them what is wrong, a button's answer or why not
        entries = self.buttons()
        widths = [max(130, self.button_font.size(label)[0] + 34) for _, label, _, _ in entries]
        total = sum(widths) + BUTTON_GAP * (len(widths) - 1)
        bx = sheet.centerx - total // 2
        by = sheet.bottom - PAD - BUTTON_H - 26
        hovered_block = None
        for (key, label, action, blocked), width in zip(entries, widths):
            rect = pygame.Rect(bx, by, width, BUTTON_H)
            hovered = rect.collidepoint(mouse)
            draw_button(page, rect, label, self.button_font, hovered, blocked is None)
            self._hot[key] = (rect, action, blocked)
            if hovered and blocked:
                hovered_block = blocked
            bx += width + BUTTON_GAP
        note = pen_note(game, region, now)
        if note:
            words = self.note_font.render(note, True, LOW_INK)
            page.blit(words, words.get_rect(center=(sheet.centerx, by - 22)))
        answer = hovered_block or self.answer
        if answer:
            words = self.note_font.render(answer, True, RUBRIC)
            page.blit(words, words.get_rect(center=(sheet.centerx, by + BUTTON_H + 18)))
        return page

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
