"""The farm area: the farm's things painted by code (farm_items.py), by kind.

A row of tabs along the top (click, or 1 to 5; Left and Right go round them):

    Troughs           the trough empty and at every fill of water, grain and each food
    Well & barrel     the farm's well, and the water barrel full down to empty
    Fence & gates     the farm fence's pieces and its gates, shut and open
    Tools             the bucket empty and full, the building hammer, the felling axe
    Eggs & chickens   the eggs lying in a pen and a hen of every colour, painted by the game while it runs

Every picture of a tab is shown at the same whole scale on grass, so they compare in size. A card says
whether the game's file is as its painter paints it now, differs (painted by an older painter: "Paint
tab" writes it again) or is missing. R reads the painters again after they were changed, P writes the
tab's pictures that differ or are missing (what they replace is kept in
build_tools/output/farm_items/replaced/), G switches the grass behind them for the dark.
"""

import pygame

import farm_items
from theme import DONE_COLOR, ERROR_COLOR, TEXT_DIM
from view import View
from widgets import Button, Card, CardGrid, draw_chips

TABS = farm_items.TABS
CARD_SIZE = (232, 270)
THUMB = (208, 176)
GRASS = (96, 128, 60)
DARK = (40, 34, 28)
WARN_COLOR = (226, 170, 70)
STATE_COLORS = {farm_items.AS_PAINTED: DONE_COLOR, farm_items.DIFFERS: WARN_COLOR,
                farm_items.MISSING: ERROR_COLOR, farm_items.IN_GAME: TEXT_DIM}
STATE_WORDS = {farm_items.AS_PAINTED: 'file as painted', farm_items.DIFFERS: 'file differs from its painter',
               farm_items.MISSING: 'file missing', farm_items.IN_GAME: 'no file: painted by the game'}


def _factor(pictures, size):
    """The largest whole scale at which every picture of a tab fits a thumb (1 if one is too big)."""
    w = max(p.get_width() for p in pictures)
    h = max(p.get_height() for p in pictures)
    return max(1, min((size[0] - 12) // max(1, w), (size[1] - 12) // max(1, h)))


def _thumb(picture, size, factor, background):
    thumb = pygame.Surface(size)
    thumb.fill(background)
    w, h = picture.get_size()
    if w * factor > size[0] or h * factor > size[1]:
        ratio = min(size[0] / w, size[1] / h)
        scaled = pygame.transform.smoothscale(picture, (max(1, int(w * ratio)), max(1, int(h * ratio))))
    else:
        scaled = pygame.transform.scale(picture, (w * factor, h * factor))
    thumb.blit(scaled, scaled.get_rect(center=(size[0] // 2, size[1] // 2)))
    return thumb


class FarmItemsView(View):
    def __init__(self, app):
        super().__init__(app)
        self.tab = 'troughs'
        self.grid = CardGrid()
        self.switch_buttons = app.switch_buttons('farm')
        # In the tab row, not the footer: the footer is full of the other areas' buttons
        self.reload_button = Button('Read painters (R)', w=170, h=32)
        self.paint_button = Button('Paint tab (P)', w=150, h=32)
        self.grass = True
        self.chips = []
        self.counts = []                 # farm_items.tally(), as of the last cards made

    # --- what is shown ---

    def refresh(self):
        self._make_cards()

    def _make_cards(self):
        try:
            items = farm_items.items(self.tab)
        except Exception as exc:                 # a painter half edited must not stop the tool
            self.app.set_status(f'Cannot paint the {self.tab}: {exc}', error=True)
            self.grid.cards = []
            return
        shown = [item.shown() for item in items]
        factor = _factor(shown, THUMB)
        background = GRASS if self.grass else DARK
        cards = []
        for item, picture in zip(items, shown):
            state = item.state()
            w, h = picture.get_size()
            extra = [(STATE_WORDS[state], STATE_COLORS[state])]
            if item.note:
                extra.append((item.note, TEXT_DIM))
            if item.path is not None:
                extra.append((item.path.name, TEXT_DIM))
            cards.append(Card(item, item.title, _thumb(picture, THUMB, factor, background),
                              f'{w} x {h} px, shown x{factor}', extra=extra, size=CARD_SIZE))
        self.grid.cards = cards
        self.counts = farm_items.tally()

    def header(self):
        rows = self.counts
        done = sum(d for _, d, _ in rows)
        listed = sum(n for _, _, n in rows)
        return ('Farm',
                f'{done} of {listed} pictures as their painters paint them. 1-5 or Left/Right = tab, '
                f'P = paint the tab, R = read the painters again, G = grass or dark. Tab = the next area.')

    def footer(self):
        return (self.app.home_button,) + tuple(self.switch_buttons), (self.app.settings_button,)

    # --- drawing ---

    def draw(self, screen, mouse):
        area = self.app.card_area()
        titles = dict(TABS)
        counts = {title: (done, listed) for title, done, listed in self.counts}

        def label(key):
            if titles[key] in counts:
                done, listed = counts[titles[key]]
                return f'{titles[key]} {done}/{listed}'
            return f'{titles[key]} ({len(farm_items.items(key))})'

        buttons = [self.reload_button] + ([self.paint_button] if self.tab != 'animals' else [])
        x = area.right
        for button in reversed(buttons):
            x -= button.rect.w
            button.rect.topleft = (x, area.y)
            x -= 10
        for button in buttons:
            button.draw(screen, self.app.fonts.small, mouse)
        self.chips, bottom = draw_chips(screen, self.app.fonts.small, [k for k, _ in TABS], label, self.tab,
                                        area.x, area.y, x - area.x - 10, mouse)
        self.grid.layout(pygame.Rect(area.x, bottom + 14, area.w, area.bottom - bottom - 14))
        self.grid.draw(screen, self.app.fonts, mouse)

    # --- input ---

    def click(self, pos):
        for button in self.switch_buttons:
            if button.hit(pos):
                self.app.switch_to(button.screen)
                return
        if self.reload_button.hit(pos):
            self.reload()
            return
        if self.paint_button.hit(pos) and self.tab != 'animals':
            self.paint()
            return
        for rect, key in self.chips:
            if rect.collidepoint(pos):
                self.choose_tab(key)
                return

    def choose_tab(self, key):
        self.tab = key
        self.grid.scroll = 0
        self._make_cards()

    def reload(self):
        try:
            farm_items.forget()
        except Exception as exc:
            self.app.set_status(f'Reading the painters failed: {exc}', error=True)
            return
        self._make_cards()
        self.app.set_status('Read the painters again')

    def paint(self):
        try:
            written = farm_items.paint(self.tab)
        except Exception as exc:
            self.app.set_status(f'Painting failed: {exc}', error=True)
            return
        self._make_cards()
        self.app.set_status(f'Painted {len(written)} picture(s) into the game' if written
                            else 'Every picture of the tab is already as painted')

    def key(self, event):
        keys = [k for k, _ in TABS]
        if event.key == pygame.K_TAB:
            self.app.switch_to_next()
        elif event.unicode and event.unicode in '12345' and int(event.unicode) <= len(keys):
            self.choose_tab(keys[int(event.unicode) - 1])
        elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
            step = 1 if event.key == pygame.K_RIGHT else -1
            self.choose_tab(keys[(keys.index(self.tab) + step) % len(keys)])
        elif event.key == pygame.K_p and self.tab != 'animals':
            self.paint()
        elif event.key == pygame.K_r:
            self.reload()
        elif event.key == pygame.K_g:
            self.grass = not self.grass
            self._make_cards()

    def scroll_by(self, steps):
        self.grid.scroll_by(steps)

    def back(self):
        self.app.go_home()
        return True
