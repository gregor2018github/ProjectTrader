"""The interiors area: every piece rooms are made of, by kind, and the rooms as the game draws them.

A row of tabs along the top (click, or 1 to 6; Left and Right go round them):

    Floors          each floor kind as a 4 x 4 patch of its variants, so a seam or a repeat shows at once
    Walls           each wall style as a short stretch of wall
    On the walls    the windows and what hangs on a back wall, each on a bit of wall
    Furniture       each piece at its true size against the others, its footprint in red (F hides it)
    Partitions      the hurdles and low walls standing across a floor
    Rooms           every room as the game draws it; a click shows it large, N switches day and night

A piece listed but not made yet is a dashed card saying how it is to be made (by code, or by the image
model), so the list is the work still to do. "Paint pieces" (P) paints every piece again into
assets/interiors/; "Build room" (B, on a room) builds its pictures again after it was changed in Tiled.

A piece of furniture the image model draws is chosen with a click (interior_sheets.py): "Send in browser"
(Ctrl+W) sends the painted pieces blown up and the prompt to the Gemini tab, as for the other areas, and
its answer comes back by itself; "Answers" (A) shows them, cut out and shrunk to the piece's size, to
accept into the game; "Open image" (Ctrl+O), or a file dropped on the window, takes one from disk.
"""

from pathlib import Path

import pygame

import interiors
from answers import AnswerError, ask_open_file, store_web_answer
from interior_sheets import FurnitureSubject, make_sheet
from pose_review import ReviewStore
from theme import DONE_COLOR, ERROR_COLOR, TEXT_DIM
from view import View
from widgets import Button, Card, CardGrid, draw_chips, fit_text

TABS = interiors.KINDS + ((interiors.ROOMS, 'Rooms'),)
CARD_SIZE = (232, 262)
THUMB = (208, 176)
#: The furniture all at one scale, so they show their true sizes against each other
FURNITURE_SCALE = 2
FURNITURE_CARD_SIZE = (264, 290)
FURNITURE_THUMB = (240, 204)
ROOM_CARD_SIZE = (330, 300)
ROOM_THUMB = (306, 226)
FLOOR_BG = (40, 34, 28)                 # behind a piece: the dark of a room
FOOT_COLOR = (230, 70, 60)
PLANNED_COLOR = (120, 112, 100)


def _thumb(picture, size, foot=None, factor=None):
    """`picture` scaled up by `factor`, or else by the largest whole factor that fits `size`, on the room's
    dark; the footprint outlined in red."""
    thumb = pygame.Surface(size)
    thumb.fill(FLOOR_BG)
    if picture is None:
        return thumb
    w, h = picture.get_size()
    if factor is None:
        factor = max(1, min((size[0] - 8) // max(1, w), (size[1] - 8) // max(1, h)))
    if factor * w > size[0] or factor * h > size[1]:
        scaled = pygame.transform.smoothscale(picture, (min(size[0], w), min(size[1], h)))
        factor = 1
    else:
        scaled = pygame.transform.scale(picture, (w * factor, h * factor))
    at = scaled.get_rect(center=(size[0] // 2, size[1] // 2))
    thumb.blit(scaled, at)
    if foot is not None:
        fx, fy, fw, fh = foot
        pygame.draw.rect(thumb, FOOT_COLOR, (at.x + fx * factor, at.y + fy * factor, fw * factor, fh * factor), 2)
    return thumb


def _planned_thumb(piece, size):
    thumb = pygame.Surface(size)
    thumb.fill(FLOOR_BG)
    rect = thumb.get_rect().inflate(-24, -24)
    for x in range(rect.left, rect.right, 12):                 # a dashed frame
        pygame.draw.line(thumb, PLANNED_COLOR, (x, rect.top), (min(x + 6, rect.right), rect.top), 2)
        pygame.draw.line(thumb, PLANNED_COLOR, (x, rect.bottom), (min(x + 6, rect.right), rect.bottom), 2)
    for y in range(rect.top, rect.bottom, 12):
        pygame.draw.line(thumb, PLANNED_COLOR, (rect.left, y), (rect.left, min(y + 6, rect.bottom)), 2)
        pygame.draw.line(thumb, PLANNED_COLOR, (rect.right, y), (rect.right, min(y + 6, rect.bottom)), 2)
    font = pygame.font.SysFont('segoeui', 18)
    text = font.render('by the image model' if piece.made_by == 'model' else 'to paint by code', True, PLANNED_COLOR)
    thumb.blit(text, text.get_rect(center=rect.center))
    return thumb


class InteriorsView(View):
    def __init__(self, app):
        super().__init__(app)
        self.tab = 'furniture'
        self.grid = CardGrid()
        self.switch_buttons = app.switch_buttons('interiors')
        # In the tab row, not the footer: the footer is full of the other areas' buttons
        self.paint_button = Button('Paint pieces (P)', w=170, h=32)
        self.build_button = Button('Build room (B)', w=160, h=32)
        self.show_feet = True
        self.night = False
        self.room = None                 # the room shown large, on the Rooms tab
        self.room_large = None
        self.chips = []
        self._room_thumbs = {}
        self.chosen = None               # a piece the image model draws, chosen to send or review
        self.send_button = Button('Send in browser', w=170, h=32)
        self.answers_button = Button('Answers (A)', w=130, h=32)
        self.open_button = Button('Open image', w=130, h=32)

    # --- what is shown ---

    def refresh(self):
        interiors.forget_previews()
        self._room_thumbs.clear()
        self.room_large = None
        self._make_cards()

    def _make_cards(self):
        if self.tab == interiors.ROOMS:
            self.grid.cards = [self._room_card(name) for name in interiors.rooms()]
            return
        data = interiors.game_catalog()
        cards = []
        furniture = self.tab == 'furniture'
        card_size = FURNITURE_CARD_SIZE if furniture else CARD_SIZE
        thumb_size = FURNITURE_THUMB if furniture else THUMB
        for piece in interiors.catalog.of_kind(self.tab):
            made = interiors.is_made(piece, data)
            if made:
                picture = interiors.preview(piece)
                foot = interiors.footprint(piece) if self.show_feet and piece.kind == 'furniture' else None
                thumb = _thumb(picture, thumb_size, foot, FURNITURE_SCALE if furniture else None)
                w, h = picture.get_size() if picture is not None else (0, 0)
                note = f'{w} x {h} px'
                extra = []
                if piece.kind == 'furniture' and foot:
                    note += f', stands on {foot[2]} x {foot[3]}'
                    traits = [t for t, on in (('lies flat', piece.flat), ('walked over', not piece.solid)) if on]
                    extra.append((', '.join(([f'use: {piece.use}'] if piece.use else []) + traits), TEXT_DIM))
                elif piece.kind == 'floor':
                    note = f'{data["variants"]} variants that tile'
                extra.append(('painted by code' if piece.made_by == 'code' else 'by the image model', DONE_COLOR))
                extra += self._answer_lines(piece)
                cards.append(Card(piece, piece.title, thumb, note, extra=extra, size=card_size))
            else:
                extra = ([(piece.note, TEXT_DIM)] if piece.note else []) + self._answer_lines(piece)
                cards.append(Card(piece, piece.title, _planned_thumb(piece, thumb_size), 'not made yet',
                                  note_color=ERROR_COLOR, extra=extra, size=card_size))
        self.grid.cards = cards

    @staticmethod
    def _answer_lines(piece):
        if piece.made_by != 'model':
            return []
        store = ReviewStore(FurnitureSubject(piece).out_dir)
        waiting, total = len(store.pending()), len(store.entries)
        return [(f'{waiting} to review' if waiting else f'{total} answers' if total else 'click, then send', DONE_COLOR)]

    def chosen_piece(self):
        if self.tab != 'furniture' or self.chosen is None:
            return None
        return next((p for p in interiors.catalog.model_pieces() if p.key == self.chosen), None)

    def _room_card(self, name):
        if name not in self._room_thumbs:
            try:
                picture = interiors.room_picture(name, self.night)
            except Exception as exc:                       # a room half made in Tiled must not stop the tool
                self.app.set_status(f'Cannot draw the room {name}: {exc}', error=True)
                picture = None
            self._room_thumbs[name] = _thumb(picture, ROOM_THUMB)
        return Card(name, name.replace('_', ' ').title(), self._room_thumbs[name],
                    f'assets/interiors/{name}/', size=ROOM_CARD_SIZE)

    def header(self):
        if self.tab == interiors.ROOMS and self.room:
            return (f'Interiors - {self.room}',
                    'The room as the game draws it, nobody in it. N = day or night, B = build its pictures again '
                    'after changing it in Tiled, Escape = all rooms.')
        made = sum(m for _, m, _ in interiors.tally())
        listed = sum(n for _, _, n in interiors.tally())
        return ('Interiors',
                f'{made} of {listed} pieces made. 1-6 or Left/Right = tab, F = footprints, P = paint every '
                f'piece again, N = rooms by day or night. Tab = the next area.')

    def footer(self):
        return (self.app.home_button,) + tuple(self.switch_buttons), (self.app.settings_button,)

    # --- drawing ---

    def draw(self, screen, mouse):
        area = self.app.card_area()
        labels = dict(TABS)
        counts = {title: (made, listed) for title, made, listed in interiors.tally()}

        def label(key):
            if key == interiors.ROOMS:
                return f'Rooms ({len(interiors.rooms())})'
            made, listed = counts[labels[key]]
            return f'{labels[key]} {made}/{listed}'

        buttons = [self.paint_button] + ([self.build_button] if self.tab == interiors.ROOMS and self.room else [])
        if self.chosen_piece() is not None:
            buttons = [self.open_button, self.answers_button, self.send_button] + buttons
        x = area.right
        for button in buttons:
            x -= button.rect.w
            button.rect.topleft = (x, area.y)
            x -= 10
        for button in buttons:
            button.draw(screen, self.app.fonts.small, mouse)
        self.chips, bottom = draw_chips(screen, self.app.fonts.small, [k for k, _ in TABS], label, self.tab,
                                        area.x, area.y, x - area.x - 10, mouse)
        body = pygame.Rect(area.x, bottom + 14, area.w, area.bottom - bottom - 14)
        if self.tab == interiors.ROOMS and self.room:
            self._draw_room(screen, body)
            return
        self.grid.layout(body)
        chosen = self.chosen_piece()
        self.grid.draw(screen, self.app.fonts, mouse, chosen)

    def _draw_room(self, screen, body):
        if self.room_large is None:
            try:
                picture = interiors.room_picture(self.room, self.night)
            except Exception as exc:
                self.app.set_status(f'Cannot draw the room {self.room}: {exc}', error=True)
                self.room = None
                return
            w, h = picture.get_size()
            factor = max(1, min((body.w - 20) // w, (body.h - 40) // h))
            self.room_large = pygame.transform.scale(picture, (w * factor, h * factor)) \
                if factor * w <= body.w else pygame.transform.smoothscale(picture, (body.w - 20, (body.w - 20) * h // w))
        pygame.draw.rect(screen, (0, 0, 0), body, border_radius=8)
        screen.blit(self.room_large, self.room_large.get_rect(center=body.center))
        small = self.app.fonts.small
        text = small.render(fit_text(small, ('Night' if self.night else 'Noon') + '  -  N to switch', body.w - 20),
                            True, TEXT_DIM)
        screen.blit(text, (body.x + 10, body.bottom - 26))

    # --- input ---

    def click(self, pos):
        for button in self.switch_buttons:
            if button.hit(pos):
                self.app.switch_to(button.screen)
                return
        if self.paint_button.hit(pos):
            self.paint()
            return
        if self.build_button.hit(pos) and self.tab == interiors.ROOMS and self.room:
            self.build()
            return
        if self.chosen_piece() is not None:
            for button, action in ((self.send_button, self.send_web), (self.answers_button, self.open_answers),
                                   (self.open_button, self.open_image)):
                if button.hit(pos):
                    action()
                    return
        for rect, key in self.chips:
            if rect.collidepoint(pos):
                self.choose_tab(key)
                return
        card = self.grid.card_at(pos)
        if card is not None and self.tab == interiors.ROOMS and not self.room:
            self.room = card.key
            self.room_large = None
        elif card is not None and getattr(card.key, 'made_by', '') == 'model':
            self.chosen = card.key.key
            self.app.set_status(f'{card.key.title}: Send in browser (Ctrl+W) to have it drawn, or open an image')

    # --- the image model's furniture ---

    def sheet_for(self, piece):
        try:
            return make_sheet(FurnitureSubject(piece))
        except (pygame.error, OSError) as exc:
            self.app.set_status(f'Cannot make the sheet for {piece.title}: {exc}', error=True)
            return None

    def send_web(self):
        piece = self.chosen_piece()
        sheet = self.sheet_for(piece) if piece else None
        if sheet is None:
            return
        subject = sheet.subject
        store = ReviewStore(subject.out_dir)

        def deliver(path):
            entry = store_web_answer(subject, store, sheet, path)
            if self.app.view is self:
                self._make_cards()
                self.app.open_furniture_answers(self, sheet, entry)
        self.app.send_web(sheet, sheet.name, deliver)

    def open_answers(self):
        piece = self.chosen_piece()
        sheet = self.sheet_for(piece) if piece else None
        if sheet is not None:
            self.app.open_furniture_answers(self, sheet)

    def open_image(self):
        path = ask_open_file()
        if path:
            self.drop_file(Path(path))

    def drop_file(self, path):
        piece = self.chosen_piece()
        sheet = self.sheet_for(piece) if piece else None
        if sheet is None:
            self.app.set_status('Choose a piece the image model draws first (Furniture tab)', error=True)
            return
        try:
            entry = store_web_answer(sheet.subject, ReviewStore(sheet.subject.out_dir), sheet, path)
        except AnswerError as exc:
            self.app.set_status(str(exc), error=True)
            return
        self.app.open_furniture_answers(self, sheet, entry)

    def choose_tab(self, key):
        self.tab = key
        self.room = None
        self.room_large = None
        self.grid.scroll = 0
        self._make_cards()

    def paint(self):
        try:
            changed = interiors.paint_pieces()
        except Exception as exc:
            self.app.set_status(f'Painting the pieces failed: {exc}', error=True)
            return
        self.refresh()
        self.app.set_status(f'Painted the pieces: {len(changed)} file(s) changed' if changed
                            else 'Painted the pieces: nothing changed')

    def build(self):
        try:
            changed = interiors.build(self.room)
        except BaseException as exc:                         # build_room stops with SystemExit on a bad map
            self.app.set_status(f'Building {self.room} failed: {exc}', error=True)
            return
        self.refresh()
        self.app.set_status(f'Built {self.room}: {len(changed)} file(s) changed. Reload the map in Tiled.'
                            if changed else f'Built {self.room}: nothing changed')

    def key(self, event):
        keys = [k for k, _ in TABS]
        ctrl = event.mod & pygame.KMOD_CTRL
        if ctrl and event.key == pygame.K_w and self.chosen_piece() is not None:
            self.send_web()
        elif ctrl and event.key == pygame.K_o and self.chosen_piece() is not None:
            self.open_image()
        elif event.key == pygame.K_a and self.chosen_piece() is not None:
            self.open_answers()
        elif event.key == pygame.K_TAB:
            self.app.switch_to_next()
        elif event.unicode and event.unicode in '123456' and int(event.unicode) <= len(keys):
            self.choose_tab(keys[int(event.unicode) - 1])
        elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
            step = 1 if event.key == pygame.K_RIGHT else -1
            self.choose_tab(keys[(keys.index(self.tab) + step) % len(keys)])
        elif event.key == pygame.K_f:
            self.show_feet = not self.show_feet
            self._make_cards()
        elif event.key == pygame.K_n:
            self.night = not self.night
            self._room_thumbs.clear()
            self.room_large = None
            self._make_cards()
        elif event.key == pygame.K_p:
            self.paint()
        elif event.key == pygame.K_b and self.room:
            self.build()

    def scroll_by(self, steps):
        self.grid.scroll_by(steps)

    def back(self):
        if self.room:
            self.room = None
            self.room_large = None
            return True
        self.app.go_home()
        return True
