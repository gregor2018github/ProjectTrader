"""Observing a chicken of the pen: its picture, large, and what can be told of it.

"Observe" in a chicken's menu opens it (open_chicken_window): a parchment sheet
like the guild's records' with the chicken as it looks now (its age's size and
paleness, its own look) drawn large without smoothing, and beside it its stage
of life, age, weight, build, colour with its rarity, head and tail
(models/chickens.py observation). Any click or Escape puts it away; it closes
by itself when the player walks off (map_view, like a house's menu).

A bird of the player's own farm (models/player_farm.py FarmHenView) says more,
and its sheet has two tabs: "About" (those lines) and "Happiness"
(src/sim/farm/happiness.py): a bar of how happy it is now and what it is heading
for, and a bar for each thing that makes it so, the needs (hunger, thirst,
space, company, food variety: green when met, red when not, each counting for
its weight), then what comes on top (a petting, chicks about) or off it (a night
outside). Hovering a bar shows a note of what it means and what would help.
On that sheet only a click off it, or Escape, puts it away; the happiness is
looked at again every game hour while it is open. Its title can be clicked to
name the bird (typed in place, Enter or a click elsewhere keeps it, Escape
leaves it; an empty name takes it away; Farm.rename, saved with the bird); a
named bird's title is its name, and its stage of life the About page's first
line. Edric's hens are not the player's and cannot be named.
"""

import datetime
import os
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

import pygame

from ...config.constants import FONTS_PATH, SCREEN_HEIGHT, SCREEN_WIDTH, SIDEBAR_WIDTH
from ...models.chickens import ADULT_SIZE, observation
from ...models.minigames.tutorial_sheet import INK, RUBRIC, draw_divider, draw_tab, framed_sheet
from ...sim.farm.farm import BIRD_NAME_LENGTH
from ...sim.farm.happiness import BONUS, NEED, PENALTY, Factor, Happiness, describe
from ..paper import draw_paper
from .loan_dialog import _close_dialog

if TYPE_CHECKING:
    from ...game_state import GameState
    from ...models.figurines.animals.chicken import Chicken

SHEET_SIZE = (680, 420)
#: A bird of the player's farm: taller, for its tabs and the happiness bars
FARM_SHEET_SIZE = (840, 620)
PICTURE_BOX = (230, 230)        # the chicken drawn as large as fits, whole pixels each
PAD = 46
TITLE_SIZE = 34
LABEL_SIZE = 21
TEXT_SIZE = 21
HINT_SIZE = 18
TAB_SIZE = 18
NOTE_SIZE = 18
LINE_GAP = 14
FARM_LINE_GAP = 6              # a farm bird has more to tell
HINT = (236, 226, 204)
SHADOW = (0, 0, 0, 90)

ABOUT, HAPPINESS = "About", "Happiness"
PAGES = (ABOUT, HAPPINESS)
TAB_W, TAB_H, TAB_GAP = 130, 32, 10

#: The happiness bars
BAR_W = 230
BAR_H = 16
ROW_H = 31
MOOD_BAR_H = 24
BAR_GROUND = (214, 196, 156)
BAR_EDGE = (110, 84, 52)
GOOD_INK = (92, 136, 60)
FAIR_INK = (196, 150, 48)
POOR_INK = (160, 48, 36)
BONUS_INK = (196, 152, 40)
FAINT = (130, 112, 88)
#: The hover note
NOTE_W = 300
NOTE_PAD = 12


def _font(name: str, size: int) -> pygame.font.Font:
    try:
        return pygame.font.Font(os.path.join(FONTS_PATH, name), size)
    except Exception:
        return pygame.font.SysFont("times new roman", size)


def open_chicken_window(game_state: 'GameState', chicken: 'Chicken') -> None:
    game_state.info_window = ChickenWindow(game_state.screen, game_state, chicken)
    game_state.active_house_menu = None


def _wrap(text: str, font: pygame.font.Font, width: int) -> List[str]:
    """`text` in lines no wider than `width`, a number never parted from its "%"."""
    lines, line = [], ""
    words: List[str] = []
    for word in text.split():
        if words and word.startswith("%"):
            words[-1] += " " + word
        else:
            words.append(word)
    for word in words:
        trial = f"{line} {word}".strip()
        if line and font.size(trial)[0] > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + ([line] if line else [])


def score_ink(score: float) -> Tuple[int, int, int]:
    """A need's bar colour: green met, amber half met, red not."""
    return GOOD_INK if score >= 0.75 else FAIR_INK if score >= 0.4 else POOR_INK


def factor_value(factor: Factor, weight: float) -> str:
    """The words right of a factor's bar: what it gives of what it could (a need), or adds or takes."""
    if factor.kind == NEED:
        return f"{factor.effect * 100:.0f}/{weight * 100:.0f}"
    sign = "-" if factor.effect < 0 else "+"
    return f"{sign}{abs(factor.effect) * 100:.0f}"


def factor_note(factor: Factor, weight: float) -> str:
    """What hovering a factor's bar tells."""
    if factor.kind == NEED:
        return (f"{factor.detail} Counts for up to {weight * 100:.0f} % of its happiness; "
                f"gives {factor.effect * 100:.0f} % now.")
    return factor.detail


class ChickenWindow:
    """A chicken's sheet, in the middle of the screen."""

    def __init__(self, screen: pygame.Surface, game_state: 'GameState', chicken: 'Chicken') -> None:
        self.screen = screen
        self.game_state = game_state
        self.chicken = chicken
        hen = chicken.hen
        now = game_state.date
        #: The player's own birds say more of themselves and how happy they are (models/player_farm.py FarmHenView)
        self.farm_bird = callable(getattr(hen, "happiness", None))
        #: Only the player's own birds can be named: a click on the title types a name (FarmHenView.rename)
        self.renamable = self.farm_bird and callable(getattr(hen, "rename", None))
        #: The name being typed while the title is clicked, else None
        self.editing: Optional[str] = None
        self.title_font = _font("Medici Text.ttf", TITLE_SIZE)
        self.name_hint_font = _font("Augusta.ttf", HINT_SIZE)
        self.lines: List[Tuple[str, str]] = self._observe()
        self.title = hen.stage(now)
        self.page = ABOUT
        self.size = FARM_SHEET_SIZE if self.farm_bird else SHEET_SIZE
        total_w = SCREEN_WIDTH + SIDEBAR_WIDTH
        self.panel = pygame.Rect((0, 0), self.size)
        self.panel.center = (total_w // 2, SCREEN_HEIGHT // 2)
        self.label_font = _font("Medici Text.ttf", LABEL_SIZE)
        self.text_font = _font("Augusta.ttf", TEXT_SIZE)
        self.note_font = _font("Augusta.ttf", NOTE_SIZE)
        self.tab_font = _font("Medici Text.ttf", TAB_SIZE)
        #: The tabs, in the sheet's own pixels
        self.tabs: Dict[str, pygame.Rect] = {}
        if self.farm_bird:
            left = self.size[0] // 2 - (len(PAGES) * TAB_W + (len(PAGES) - 1) * TAB_GAP) // 2
            for n, page in enumerate(PAGES):
                self.tabs[page] = pygame.Rect(left + n * (TAB_W + TAB_GAP), PAD + 50, TAB_W, TAB_H)
        #: The happiness page's bars and what hovering each tells, (rect in the sheet's pixels, heading, words)
        self.hot: List[Tuple[pygame.Rect, str, str]] = []
        self.happiness: Optional[Happiness] = None
        self._looked_at: Optional[datetime.datetime] = None
        self.pages: Dict[str, pygame.Surface] = {ABOUT: self._draw_about()}
        if self.farm_bird:
            self._look_at_happiness()
        self.sheet = self.pages[ABOUT]
        self.hint = self._make_hint("Click off the sheet to look away." if self.farm_bird else "Click to look away.")

    # -- the name ---------------------------------------------------------------------

    @property
    def name(self) -> str:
        return getattr(self.chicken.hen, "name", "") or ""

    @property
    def takes_text(self) -> bool:
        """While a name is typed the keys don't walk the player (game.py)."""
        return self.editing is not None

    def _observe(self) -> List[Tuple[str, str]]:
        """The About page's lines; a named bird's title is its name, so its stage of life goes there."""
        hen, now = self.chicken.hen, self.game_state.date
        own = getattr(hen, "observation", None)
        lines = own(now) if own is not None else observation(hen, now)
        if self.renamable and self.name:
            lines = [("Stage", hen.stage(now))] + lines
        return lines

    def heading(self) -> str:
        """What the title says: the bird's name if it has one, else its stage of life."""
        return self.name or self.title

    def title_rect(self) -> pygame.Rect:
        """The title's place on the sheet, in the sheet's own pixels (what a click names the bird on)."""
        text = self.editing if self.editing is not None else self.heading()
        width = max(self.title_font.size(text)[0], 220 if self.editing is not None else 0) + 24
        rect = pygame.Rect(0, 0, width, self.title_font.get_linesize() + 4)
        rect.center = (self.size[0] // 2, PAD + 8)
        return rect

    def start_naming(self) -> None:
        if self.renamable:
            self.editing = self.name

    def finish_naming(self) -> None:
        """Give the bird the typed name (an empty one takes its name away)."""
        if self.editing is None:
            return
        self.chicken.hen.rename(self.editing)
        self.editing = None
        self.lines = self._observe()
        self.pages[ABOUT] = self._draw_about()
        if self.page == ABOUT:
            self.sheet = self.pages[ABOUT]

    def _draw_title(self, sheet: pygame.Surface, local: Tuple[int, int]) -> None:
        """The title of a bird that can be named: a field while typing, else its name, underlined on hover."""
        rect = self.title_rect()
        if self.editing is not None:
            pygame.draw.rect(sheet, BAR_GROUND, rect, border_radius=4)
            pygame.draw.rect(sheet, BAR_EDGE, rect, 2, border_radius=4)
            words = self.title_font.render(self.editing, True, INK)
            spot = words.get_rect(center=rect.center)
            sheet.blit(words, spot)
            if pygame.time.get_ticks() // 500 % 2 == 0:            # the caret
                x = spot.right + 2
                pygame.draw.line(sheet, INK, (x, rect.top + 6), (x, rect.bottom - 6), 2)
            tip = "Enter to name it, Escape to leave it" + (" (empty takes the name away)" if self.name else "")
        else:
            words = self.title_font.render(self.heading(), True, INK)
            spot = words.get_rect(center=rect.center)
            sheet.blit(words, spot)
            if not rect.collidepoint(local):
                return
            pygame.draw.line(sheet, RUBRIC, (spot.left, spot.bottom - 2), (spot.right, spot.bottom - 2), 1)
            tip = "Click to rename it" if self.name else "Click to give it a name"
        hint = self.name_hint_font.render(tip, True, FAINT)
        sheet.blit(hint, hint.get_rect(midleft=(rect.right + 10, rect.centery)))

    # -- the sheets -------------------------------------------------------------------

    def _top(self) -> int:
        """Where the page's body starts, under the title (and the tabs)."""
        return PAD + (110 if self.farm_bird else 60)

    def _base(self) -> Tuple[pygame.Surface, pygame.Rect]:
        """A sheet with the title and the chicken's picture on it."""
        page = framed_sheet(self.size)
        sheet = page.get_rect()
        if not self.renamable:                      # else drawn each frame, _draw_title
            title = self.title_font.render(self.title, True, INK)
            page.blit(title, title.get_rect(center=(sheet.centerx, PAD + 8)))
        draw_divider(page, (sheet.centerx, PAD + 38), 150)

        # The chicken as it looks now, standing, as large as fits in whole pixels
        # (the biggest a chicken grows filling the box, so a chick or a small hen is drawn smaller)
        frame = self.chicken.poses["left"]["stand"][0]
        fill = min(PICTURE_BOX[0] / frame.get_width(), PICTURE_BOX[1] / frame.get_height())
        zoom = max(1, int(fill * self.chicken.hen.size(self.game_state.date) / ADULT_SIZE[1]))
        self.picture_zoom = zoom
        picture = pygame.transform.scale(frame, (frame.get_width() * zoom, frame.get_height() * zoom))
        box = pygame.Rect(PAD, self._top(), *PICTURE_BOX)
        ground = pygame.Rect(0, 0, box.width - 30, 18)
        ground.midbottom = (box.centerx, box.bottom - 4)
        pygame.draw.ellipse(page, (150, 128, 90), ground)
        page.blit(picture, picture.get_rect(midbottom=(box.centerx, box.bottom - 10)))
        return page, box

    def _draw_about(self) -> pygame.Surface:
        page, box = self._base()
        sheet = page.get_rect()
        x = box.right + 34
        label_w = max(self.label_font.size(label)[0] for label, _ in self.lines) + 16
        width = sheet.right - PAD - x - label_w
        y = self._top() + 6
        for label, words in self.lines:
            page.blit(self.label_font.render(label, True, RUBRIC), (x, y))
            for line in _wrap(words, self.text_font, width):
                page.blit(self.text_font.render(line, True, INK), (x + label_w, y))
                y += self.text_font.get_linesize()
            y += FARM_LINE_GAP if self.farm_bird else LINE_GAP
        return page

    def _look_at_happiness(self) -> None:
        """Work out the happiness afresh and draw its page (at most once a game hour)."""
        now = self.game_state.date
        hour = now.replace(minute=0, second=0, microsecond=0)
        if self._looked_at == hour:
            return
        self._looked_at = hour
        self.happiness = self.chicken.hen.happiness(now)
        self.pages[HAPPINESS] = self._draw_happiness()
        if self.page == HAPPINESS:
            self.sheet = self.pages[HAPPINESS]

    def _bar(self, page: pygame.Surface, rect: pygame.Rect, fill: float, ink: Tuple[int, int, int],
             mark: Optional[float] = None) -> None:
        pygame.draw.rect(page, BAR_GROUND, rect, border_radius=4)
        if fill > 0:
            filled = pygame.Rect(rect.left, rect.top, max(6, round(rect.width * min(1.0, fill))), rect.height)
            pygame.draw.rect(page, ink, filled, border_radius=4)
            shine = pygame.Rect(filled.left + 3, filled.top + 2, max(0, filled.width - 6), max(2, rect.height // 5))
            pygame.draw.rect(page, tuple(min(255, c + 50) for c in ink), shine, border_radius=2)
        if mark is not None:                        # where it is heading
            mx = rect.left + round(rect.width * min(1.0, max(0.0, mark)))
            pygame.draw.line(page, INK, (mx, rect.top - 4), (mx, rect.bottom + 3), 2)
        pygame.draw.rect(page, BAR_EDGE, rect, 2, border_radius=4)

    def _draw_happiness(self) -> pygame.Surface:
        page, box = self._base()
        sheet = page.get_rect()
        hen = self.chicken.hen
        happy = self.happiness
        self.hot = []
        x = box.right + 34
        right = sheet.right - PAD
        y = self._top() - 4
        if happy is None:
            page.blit(self.text_font.render("It is no longer on your farm.", True, FAINT), (x, y))
            return page
        weights = hen.config.happiness.weights

        # How happy it is now, and what it is heading for
        mood, target = hen.mood, happy.target
        page.blit(self.label_font.render("Happiness", True, RUBRIC), (x, y))
        words = self.text_font.render(f"{mood * 100:.0f} %, {describe(mood).lower()}", True, INK)
        page.blit(words, words.get_rect(topright=(right, y)))
        y += self.label_font.get_linesize() + 2
        bar = pygame.Rect(x, y, right - x, MOOD_BAR_H)
        self._bar(page, bar, mood, score_ink(mood), mark=target)
        trend = ("holding steady" if abs(target - mood) < 0.01
                 else f"rising towards {target * 100:.0f} %" if target > mood
                 else f"falling towards {target * 100:.0f} %")
        note = f"How happy it is now, {trend} (the black mark): its mood follows what it has, slowly."
        if hen.is_hen:
            factor = hen.laying_factor()
            note += (" A miserable hen lays nothing, a delighted one far more; at 100 % up to "
                     f"{hen.config.laying.mood_factor(1.0):.1f} times as many."
                     + (" Now it lays none at all." if factor <= 0
                        else f" Now it lays {factor:.1f} times a content hen's eggs."))
        self.hot.append((bar.inflate(0, 8), "Happiness", note))
        y = bar.bottom + 14

        def row(factor: Factor, y: int) -> int:
            weight = weights.get(factor.key, 0.0)
            label = self.label_font.render(factor.name, True, RUBRIC if factor.kind == NEED else INK)
            page.blit(label, (x, y + (BAR_H - label.get_height()) // 2 + 1))
            value = self.text_font.render(factor_value(factor, weight), True,
                                          POOR_INK if factor.kind == PENALTY else INK)
            page.blit(value, value.get_rect(midright=(right, y + BAR_H // 2 + 1)))
            bar = pygame.Rect(right - 62 - BAR_W, y, BAR_W, BAR_H)
            ink = (score_ink(factor.fill) if factor.kind == NEED else BONUS_INK if factor.kind == BONUS
                   else POOR_INK)
            self._bar(page, bar, factor.fill, ink)
            self.hot.append((pygame.Rect(x, y - 6, right - x, BAR_H + 12), factor.name, factor_note(factor, weight)))
            return y + ROW_H

        for factor in happy.factors:
            if factor.kind == NEED:
                y = row(factor, y)
        y += 2
        draw_divider(page, ((x + right) // 2, y), 90)
        y += 14
        for factor in happy.factors:
            if factor.kind in (BONUS, PENALTY):
                y = row(factor, y)
        return page

    @staticmethod
    def _make_hint(text: str) -> pygame.Surface:
        """Light words with a dark rim, readable over the map behind them."""
        font = _font("RomanAntique.ttf", HINT_SIZE)
        light, dark = font.render(text, True, HINT), font.render(text, True, (20, 18, 16))
        hint = pygame.Surface((light.get_width() + 4, light.get_height() + 4), pygame.SRCALPHA)
        for dx, dy in ((0, 2), (4, 2), (2, 0), (2, 4), (4, 4)):
            hint.blit(dark, (dx, dy))
        hint.blit(light, (2, 2))
        return hint

    # -- the event interface ------------------------------------------------------

    def show_page(self, page: str) -> None:
        if page in self.pages or page == HAPPINESS and self.farm_bird:
            self.page = page
            if page == HAPPINESS:
                self._look_at_happiness()
            self.sheet = self.pages[page]

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.editing is not None:
            if event.type == pygame.TEXTINPUT:
                for char in event.text:
                    if char.isprintable() and len(self.editing) < BIRD_NAME_LENGTH:
                        self.editing += char
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.finish_naming()
                elif event.key == pygame.K_ESCAPE:
                    self.editing = None
                elif event.key == pygame.K_BACKSPACE:
                    self.editing = self.editing[:-1]
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            _close_dialog(self.game_state)

    def handle_click(self, pos: Tuple[int, int]) -> bool:
        if not self.farm_bird or not self.panel.collidepoint(pos):
            self.finish_naming()
            _close_dialog(self.game_state)
            return True
        local = (pos[0] - self.panel.left, pos[1] - self.panel.top)
        if self.renamable and self.title_rect().collidepoint(local):
            if self.editing is None:
                self.start_naming()
            return True
        self.finish_naming()                        # a click elsewhere on the sheet keeps what was typed
        for page, rect in self.tabs.items():
            if rect.collidepoint(local):
                self.show_page(page)
        return True

    def hovered(self, pos: Tuple[int, int]) -> Optional[Tuple[str, str]]:
        """The heading and words of the happiness bar under `pos` (screen pixels), or None."""
        if self.page != HAPPINESS:
            return None
        local = (pos[0] - self.panel.left, pos[1] - self.panel.top)
        return next(((heading, words) for rect, heading, words in self.hot if rect.collidepoint(local)), None)

    def _draw_note(self, pos: Tuple[int, int], heading: str, words: str) -> None:
        head_font = self.label_font
        lines = _wrap(words, self.note_font, NOTE_W - 2 * NOTE_PAD)
        line_h = self.note_font.get_linesize()
        height = NOTE_PAD * 2 + head_font.get_linesize() + 6 + len(lines) * line_h
        rect = pygame.Rect(pos[0] + 18, pos[1] + 14, NOTE_W, height)
        bounds = pygame.Rect(0, 0, SCREEN_WIDTH + SIDEBAR_WIDTH, SCREEN_HEIGHT)
        if rect.right > bounds.right - 4:
            rect.right = pos[0] - 12
        rect.clamp_ip(bounds)
        shadow = pygame.Surface(rect.size, pygame.SRCALPHA)
        shadow.fill((40, 24, 8, 60))
        self.screen.blit(shadow, rect.move(3, 4))
        draw_paper(self.screen, rect, rect.topleft, edge_depth=10)
        pygame.draw.rect(self.screen, BAR_EDGE, rect, 2)
        y = rect.top + NOTE_PAD - 2
        self.screen.blit(head_font.render(heading, True, RUBRIC), (rect.left + NOTE_PAD, y))
        y += head_font.get_linesize() + 2
        pygame.draw.line(self.screen, BAR_EDGE, (rect.left + NOTE_PAD, y), (rect.right - NOTE_PAD, y), 1)
        y += 4
        for line in lines:
            self.screen.blit(self.note_font.render(line, True, INK), (rect.left + NOTE_PAD, y))
            y += line_h

    def draw(self, alpha_scale: float = 1.0) -> None:
        if alpha_scale <= 0:
            return
        if self.farm_bird and self.page == HAPPINESS:
            self._look_at_happiness()
        sheet, hint = self.sheet, self.hint
        mouse = pygame.mouse.get_pos()
        if self.tabs or self.renamable:
            sheet = sheet.copy()
            local = (mouse[0] - self.panel.left, mouse[1] - self.panel.top)
            for page, rect in self.tabs.items():
                draw_tab(sheet, rect, page, self.tab_font, page == self.page, False, rect.collidepoint(local))
            if self.renamable:
                self._draw_title(sheet, local)
        shadow = pygame.Surface(sheet.get_size(), pygame.SRCALPHA)
        shadow.fill(SHADOW)
        if alpha_scale < 1.0:
            alpha = round(255 * alpha_scale)
            sheet, hint, shadow = (sheet if self.tabs else sheet.copy()), hint.copy(), shadow.copy()
            sheet.set_alpha(alpha)
            for surface in (hint, shadow):
                surface.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
        self.screen.blit(shadow, self.panel.move(10, 12))
        self.screen.blit(sheet, self.panel)
        self.screen.blit(hint, hint.get_rect(centerx=self.panel.centerx, top=self.panel.bottom + 12))
        if alpha_scale >= 1.0:
            note = self.hovered(mouse)
            if note is not None:
                self._draw_note(mouse, *note)
