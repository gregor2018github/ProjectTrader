"""Spirits: the churchyard ghost's four standing sprites, made in one go from a pre-drawing (spirits.py).

Left, the pre-drawing in its four directions (ghost_sketch.py paints it the first time; D paints it
again over one edited by hand, E opens the folder of the sketches to edit them), and under it the ghost
as the game will show it: floating, bobbing up and down, more while it moves than while it hangs still
(H switches), see-through (T), drawn from its sprites once it has them, else from the pre-drawing (P
switches).

Right, the sheet sent - a townsperson's four standing sprites over the pre-drawing in red frames - with
the ways to send it: "Send in browser" (Ctrl+W) to the Gemini tab, "Send to Gemini" through the API,
"Copy image" (Ctrl+C) and "Copy prompt" (Ctrl+Shift+C) by hand, and the answer back by "Paste answer"
(Ctrl+V), "Open image" (Ctrl+O) or a file dropped on the window. Under it the answers, newest first
(Left / Right choose), and the chosen one cut into its four sprites; Enter accepts them into the game,
Del marks it not good enough.
"""

import math
import os
import sys

import pygame

import win_clipboard
from answers import AnswerError, ask_open_file, clipboard_answer, store_web_answer
from images import pixel_fit, smooth_fit
from pose_review import ACCEPTED, PENDING, REJECTED, ReviewStore
from spirits import DIRECTIONS, POSE, SPIRITS, SPRITE_SIZE, cut_answer, make_sheet, save_sprites
from theme import BAR_BG, CARD_BG, CARD_SELECTED, ERROR_COLOR, PANEL_GAP, STATUS_COLORS, TEXT, TEXT_DIM, THUMB_BG
from view import View
from widgets import Button, draw_panel, fit_text

BUTTON_H = 34
BUTTON_GAP = 8
ANSWER_THUMB = 92
GROUND = (112, 126, 92)           # the preview's churchyard grass, at night
GROUND_DARK = (84, 96, 72)
NIGHT = (34, 40, 58)
SHADOW = (0, 0, 0, 60)
SEE_THROUGH_ALPHA = 165

# The bob, in the sprite's own pixels (336 tall): (amplitude, seconds a cycle)
BOB_STANDING = (6, 2.4)
BOB_MOVING = (13, 1.3)
HOVER = 14                        # how far over the ground the wisp's lowest point floats, at rest


class SpiritsView(View):
    def __init__(self, app):
        super().__init__(app)
        self.switch_buttons = app.switch_buttons('spirits')
        self.spirit = SPIRITS[0]
        app.npc = self.spirit
        app.store = ReviewStore(self.spirit.out_dir)
        self.moving = False
        self.see_through = True
        self.show_sprites = True       # in the preview: the sprites once there, else the pre-drawing
        self.sheet = None
        self.sketches = {}
        self.sprites = {}
        self.entries = []
        self.chosen = None             # the answer shown
        self.cuts = {}                 # {answer image: {direction: Surface} or error text}
        self.answer_thumbs = {}
        self.answer_rects = []
        self.sheet_rect = pygame.Rect(0, 0, 0, 0)
        self.started = pygame.time.get_ticks()
        labels = [
            ('send', 'Send in browser (Ctrl+W)', 230), ('api', 'Send to Gemini', 150),
            ('copy', 'Copy image', 120), ('prompt', 'Copy prompt', 130),
            ('paste', 'Paste answer (Ctrl+V)', 200), ('open', 'Open image', 120),
            ('accept', 'Accept (Enter)', 150), ('reject', 'Not good enough (Del)', 200),
        ]
        self.buttons = {key: Button(label, h=BUTTON_H, w=w) for key, label, w in labels}
        self.toggles = {key: Button(label, h=28, w=w) for key, label, w in (
            ('moving', '', 160), ('see', '', 150), ('which', '', 180), ('repaint', 'Paint again (D)', 140),
            ('edit', 'Edit by hand (E)', 140))}

    # --- what is shown ---------------------------------------------------

    def refresh(self):
        spirit = self.spirit
        self.sketches = {d: spirit.sketch(d) for d in DIRECTIONS}
        self.sprites = {d: s for d in DIRECTIONS if (s := spirit.sprite(d)) is not None}
        try:
            self.sheet = make_sheet(spirit)
        except (pygame.error, OSError) as exc:
            self.sheet = None
            self.app.set_status(f'Cannot make the sheet: {exc}', error=True)
        self.app.store = ReviewStore(spirit.out_dir)
        self.entries = sorted(self.app.store.for_pose(POSE), key=lambda e: e.created, reverse=True)
        images = [e.image for e in self.entries]
        if self.chosen not in images:
            pending = [e.image for e in self.entries if e.status == PENDING]
            self.chosen = (pending or images or [None])[0]
        self.answer_thumbs = {k: v for k, v in self.answer_thumbs.items() if k in images}

    def chosen_entry(self):
        return next((e for e in self.entries if e.image == self.chosen), None)

    def cut_of(self, entry):
        if entry.image not in self.cuts:
            try:
                cut = cut_answer(self.spirit.out_dir / entry.image)
                self.cuts[entry.image] = cut or 'Nothing found in the red frames'
            except Exception as exc:  # an unreadable or odd image
                self.cuts[entry.image] = f'Cannot cut this answer: {exc}'
        return self.cuts[entry.image]

    def header(self):
        return ('Spirits - ' + self.spirit.title,
                'Four standing sprites, no walk: the game bobs it. Ctrl+W = send in browser, Ctrl+V / drop = '
                'answer, Enter = accept, Del = not good enough, H / T / P = preview, D = paint the sketch again.')

    def footer(self):
        return (self.app.home_button,) + tuple(self.switch_buttons), (self.app.settings_button,)

    def update_footer(self):
        entry = self.chosen_entry()
        cut = self.cuts.get(entry.image) if entry else None
        self.buttons['accept'].enabled = isinstance(cut, dict) and entry.status != ACCEPTED
        self.buttons['reject'].enabled = entry is not None and entry.status == PENDING
        for key in ('send', 'api', 'copy', 'prompt'):
            self.buttons[key].enabled = self.sheet is not None
        self.buttons['api'].enabled &= not self.app.busy()
        self.toggles['moving'].label = 'Moving (H)' if self.moving else 'Hanging still (H)'
        self.toggles['see'].label = 'See-through (T)' if self.see_through else 'Solid (T)'
        self.toggles['which'].label = ('Its sprites (P)' if self.show_sprites and self.sprites
                                       else 'The pre-drawing (P)')

    # --- drawing ----------------------------------------------------------

    def draw(self, screen, mouse):
        self.update_footer()           # the preview's toggles are labelled there, and drawn before the footer
        body = self.app.body()
        left = pygame.Rect(body.x, body.y, body.w * 46 // 100, body.h)
        right = pygame.Rect(left.right + PANEL_GAP, body.y, body.right - left.right - PANEL_GAP, body.h)
        sketch_h = left.h * 40 // 100
        self.draw_sketches(screen, pygame.Rect(left.x, left.y, left.w, sketch_h), mouse)
        self.draw_preview(screen, pygame.Rect(left.x, left.y + sketch_h + PANEL_GAP + 20, left.w,
                                              left.h - sketch_h - PANEL_GAP - 20), mouse)
        sheet_h = right.h * 36 // 100
        self.draw_sheet(screen, pygame.Rect(right.x, right.y, right.w, sheet_h), mouse)
        self.draw_answers(screen, pygame.Rect(right.x, right.y + sheet_h + PANEL_GAP + 20, right.w,
                                              right.h - sheet_h - PANEL_GAP - 20), mouse)

    def draw_sketches(self, screen, rect, mouse):
        draw_panel(screen, self.app.fonts, rect, 'The pre-drawing, sent in the red frames')
        inner = rect.inflate(-16, -16)
        self.draw_row(screen, pygame.Rect(inner.x, inner.y, inner.w, inner.h - 34),
                      [self.sketches[d] for d in DIRECTIONS], THUMB_BG)
        x = inner.x
        for key in ('repaint', 'edit'):
            button = self.toggles[key]
            button.rect.bottomleft = (x, inner.bottom)
            button.draw(screen, self.app.fonts.small, mouse)
            x = button.rect.right + 6

    def draw_row(self, screen, rect, pictures, background=None, captions=DIRECTIONS):
        """Four pictures side by side, each as big as fits, captioned."""
        small = self.app.fonts.small
        width = (rect.w - 3 * 8) // 4
        for i, picture in enumerate(pictures):
            cell = pygame.Rect(rect.x + i * (width + 8), rect.y, width, rect.h - 20)
            if background:
                pygame.draw.rect(screen, background, cell, border_radius=4)
            if picture is not None:
                image = pixel_fit(picture, (cell.w - 8, cell.h - 8))
                screen.blit(image, image.get_rect(center=cell.center))
            text = small.render(captions[i], True, TEXT_DIM)
            screen.blit(text, text.get_rect(midtop=(cell.centerx, cell.bottom + 2)))

    def draw_preview(self, screen, rect, mouse):
        """The ghost as the game will show it: over the churchyard grass at night, bobbing."""
        draw_panel(screen, self.app.fonts, rect, 'As it floats in the game')
        x = rect.x + 10
        for key in ('moving', 'see', 'which'):
            button = self.toggles[key]
            button.rect.topleft = (x, rect.y + 8)
            button.draw(screen, self.app.fonts.small, mouse)
            x = button.rect.right + 6
        stage = pygame.Rect(rect.x + 8, rect.y + 44, rect.w - 16, rect.h - 52)
        pygame.draw.rect(screen, NIGHT, stage)
        ground_y = stage.bottom - stage.h // 5
        pygame.draw.rect(screen, GROUND, (stage.x, ground_y, stage.w, stage.bottom - ground_y))
        for gx in range(stage.x + 7, stage.right, 23):          # tufts
            pygame.draw.line(screen, GROUND_DARK, (gx, ground_y + 10 + gx % 17), (gx + 3, ground_y + 4 + gx % 17), 2)
        use_sprites = self.show_sprites and self.sprites
        pictures = [self.sprites.get(d) if use_sprites else self.sketches[d] for d in DIRECTIONS]
        amplitude, period = BOB_MOVING if self.moving else BOB_STANDING
        seconds = (pygame.time.get_ticks() - self.started) / 1000
        width = stage.w // 4
        scale = min((width - 12) / SPRITE_SIZE[0], (ground_y - stage.y - 16) / (SPRITE_SIZE[1] + HOVER + 2 * amplitude))
        scale = max(0.1, scale)
        size = (round(SPRITE_SIZE[0] * scale), round(SPRITE_SIZE[1] * scale))
        for i, picture in enumerate(pictures):
            if picture is None:
                continue
            image = pygame.transform.scale(picture, size)
            if self.see_through:
                image.set_alpha(SEE_THROUGH_ALPHA)
            # each a little out of step, so they do not move as one
            bob = math.sin(2 * math.pi * (seconds / period + i * 0.21))
            lift = (HOVER + amplitude * (1 + bob)) * scale
            centre_x = stage.x + i * width + width // 2
            # the shadow on the grass, smaller and fainter the higher it floats
            shade_w = round(size[0] * (0.55 - 0.15 * (bob + 1) / 2))
            shadow = pygame.Surface((shade_w, max(4, shade_w // 4)), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, SHADOW, shadow.get_rect())
            screen.blit(shadow, shadow.get_rect(center=(centre_x, ground_y + 6)))
            bottom = picture.get_bounding_rect().bottom * scale
            screen.blit(image, (centre_x - size[0] // 2, round(ground_y - bottom - lift)))

    def draw_sheet(self, screen, rect, mouse):
        draw_panel(screen, self.app.fonts, rect, f'The sheet: {self.spirit.reference_title} for the style, '
                                                 'the pre-drawing in the red frames')
        inner = rect.inflate(-16, -16)
        buttons_h = 2 * BUTTON_H + BUTTON_GAP
        area = pygame.Rect(inner.x, inner.y, inner.w, inner.h - buttons_h - 10)
        if self.sheet is not None and area.h > 20:
            image = smooth_fit(self.sheet.surface, area.size)
            self.sheet_rect = image.get_rect(midtop=area.midtop)
            screen.blit(image, self.sheet_rect)
        self.place_buttons(screen, ('send', 'api', 'copy', 'prompt'), inner.x, inner.bottom - buttons_h, inner.w,
                           mouse)
        self.place_buttons(screen, ('paste', 'open'), inner.x, inner.bottom - BUTTON_H, inner.w, mouse)

    def place_buttons(self, screen, keys, x, y, width, mouse):
        right = x + width
        for key in keys:
            button = self.buttons[key]
            button.rect.topleft = (x, y)
            button.rect.w = min(button.rect.w, max(60, right - x))
            button.draw(screen, self.app.fonts.font, mouse)
            x = button.rect.right + BUTTON_GAP

    def draw_answers(self, screen, rect, mouse):
        small = self.app.fonts.small
        waiting = sum(e.status == PENDING for e in self.entries)
        draw_panel(screen, self.app.fonts, rect, f'Answers: {len(self.entries)}, {waiting} to review')
        inner = rect.inflate(-16, -16)
        self.answer_rects = []
        x = inner.x
        for entry in self.entries:
            if x + ANSWER_THUMB > inner.right:
                break
            thumb_rect = pygame.Rect(x, inner.y, ANSWER_THUMB, ANSWER_THUMB * 2 // 3)
            if entry.image not in self.answer_thumbs:
                try:
                    image = pygame.image.load(str(self.spirit.out_dir / entry.image)).convert()
                    self.answer_thumbs[entry.image] = smooth_fit(image, (thumb_rect.w - 6, thumb_rect.h - 6))
                except (pygame.error, OSError):
                    self.answer_thumbs[entry.image] = None
            pygame.draw.rect(screen, CARD_SELECTED if entry.image == self.chosen else BAR_BG, thumb_rect,
                             border_radius=4)
            thumb = self.answer_thumbs[entry.image]
            if thumb is not None:
                screen.blit(thumb, thumb.get_rect(center=thumb_rect.center))
            pygame.draw.rect(screen, STATUS_COLORS.get(entry.status, TEXT_DIM), thumb_rect, 2, border_radius=4)
            self.answer_rects.append((thumb_rect, entry))
            x += ANSWER_THUMB + 8
        if not self.entries:
            text = small.render('None yet - send the sheet, then paste or drop the answer here.', True, TEXT_DIM)
            screen.blit(text, (inner.x, inner.y + 20))
        top = inner.y + ANSWER_THUMB * 2 // 3 + 12
        cut_rect = pygame.Rect(inner.x, top, inner.w, inner.bottom - top - BUTTON_H - 10)
        entry = self.chosen_entry()
        if entry is not None and cut_rect.h > 40:
            line = f'{entry.status}  -  {entry.image}  -  {entry.details()}'
            screen.blit(small.render(fit_text(small, line, cut_rect.w), True, STATUS_COLORS.get(entry.status, TEXT)),
                        (cut_rect.x, cut_rect.y))
            cut = self.cut_of(entry)
            area = pygame.Rect(cut_rect.x, cut_rect.y + 24, cut_rect.w, cut_rect.h - 24)
            if isinstance(cut, dict):
                self.draw_row(screen, area, [cut.get(d) for d in DIRECTIONS], THUMB_BG)
            else:
                screen.blit(small.render(fit_text(small, cut, area.w), True, ERROR_COLOR), area.topleft)
        self.place_buttons(screen, ('accept', 'reject'), inner.x, inner.bottom - BUTTON_H, inner.w, mouse)

    # --- actions ----------------------------------------------------------

    def delivery(self):
        """deliver(path) for the browser: books the answer and shows it."""
        spirit, sheet = self.spirit, self.sheet

        def deliver(path):
            entry = store_web_answer(spirit, ReviewStore(spirit.out_dir), sheet, path)
            if self.app.view is self:
                self.refresh()
                self.chosen = entry.image
        return deliver

    def send_web(self):
        if self.sheet is not None:
            self.app.send_web(self.sheet, self.sheet.name, self.delivery())

    def send_api(self):
        if self.sheet is not None:
            self.app.send([self.sheet])

    def take_answer(self, source, kind=''):
        try:
            entry = store_web_answer(self.spirit, self.app.store, self.sheet, source, kind)
        except AnswerError as exc:
            self.app.set_status(str(exc), error=True)
            return
        self.refresh()
        self.chosen = entry.image
        self.app.set_status('Answer in - Enter accepts its four sprites into the game')

    def paste(self):
        if self.sheet is None:
            return
        try:
            source, kind = clipboard_answer()
        except AnswerError as exc:
            self.app.set_status(str(exc), error=True)
            return
        self.take_answer(source, kind)

    def drop_file(self, path):
        if self.sheet is not None:
            self.take_answer(path)

    def open_image(self):
        from pathlib import Path
        path = ask_open_file()
        if path:
            self.drop_file(Path(path))

    def copy(self, what):
        if self.sheet is None:
            return
        try:
            if what == 'image':
                win_clipboard.copy_image(self.sheet.surface)
            else:
                win_clipboard.copy_text(self.sheet.prompt)
        except Exception as exc:  # the clipboard is Windows' only
            self.app.set_status(f'Cannot copy: {exc}', error=True)
            return
        self.app.toast.show('Sheet copied' if what == 'image' else 'Prompt copied')

    def accept(self):
        entry = self.chosen_entry()
        cut = self.cut_of(entry) if entry else None
        if not isinstance(cut, dict):
            return
        try:
            message = save_sprites(self.spirit, cut)
        except (pygame.error, OSError) as exc:
            self.app.set_status(f'Cannot save the sprites: {exc}', error=True)
            return
        self.app.store.set_status(entry, ACCEPTED)
        self.refresh()
        self.show_sprites = True
        self.app.set_status(message)
        self.app.toast.show('Accepted')

    def reject(self):
        entry = self.chosen_entry()
        if entry is not None and entry.status == PENDING:
            self.app.store.set_status(entry, REJECTED)
            self.refresh()

    def repaint(self):
        self.spirit.repaint_sketches()
        self.refresh()
        self.app.set_status('The pre-drawing painted again by ghost_sketch.py')

    def edit_sketches(self):
        folder = self.spirit.sketch_path(DIRECTIONS[0]).parent
        if sys.platform == 'win32':
            os.startfile(folder)
        self.app.set_status(f'{folder} - edit them in any paint program; they are read again on coming back')

    def step(self, by):
        images = [e.image for e in self.entries]
        if images:
            index = images.index(self.chosen) + by if self.chosen in images else 0
            self.chosen = images[max(0, min(len(images) - 1, index))]

    # --- input ------------------------------------------------------------

    def click(self, pos):
        for button in self.switch_buttons:
            if button.hit(pos):
                self.app.switch_to(button.screen)
                return
        actions = {'send': self.send_web, 'api': self.send_api, 'copy': lambda: self.copy('image'),
                   'prompt': lambda: self.copy('prompt'), 'paste': self.paste, 'open': self.open_image,
                   'accept': self.accept, 'reject': self.reject}
        for key, action in actions.items():
            if self.buttons[key].hit(pos):
                action()
                return
        toggles = {'moving': self.toggle_moving, 'see': self.toggle_see_through, 'which': self.toggle_which,
                   'repaint': self.repaint, 'edit': self.edit_sketches}
        for key, action in toggles.items():
            if self.toggles[key].hit(pos):
                action()
                return
        for rect, entry in self.answer_rects:
            if rect.collidepoint(pos):
                self.chosen = entry.image
                return

    def toggle_moving(self):
        self.moving = not self.moving

    def toggle_see_through(self):
        self.see_through = not self.see_through

    def toggle_which(self):
        self.show_sprites = not self.show_sprites

    def key(self, event):
        ctrl = event.mod & pygame.KMOD_CTRL
        shift = event.mod & pygame.KMOD_SHIFT
        if ctrl and event.key == pygame.K_w:
            self.send_web()
        elif ctrl and event.key == pygame.K_c:
            self.copy('prompt' if shift else 'image')
        elif ctrl and event.key == pygame.K_v:
            self.paste()
        elif ctrl and event.key == pygame.K_o:
            self.open_image()
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.accept()
        elif event.key == pygame.K_DELETE:
            self.reject()
        elif event.key == pygame.K_h:
            self.toggle_moving()
        elif event.key == pygame.K_t:
            self.toggle_see_through()
        elif event.key == pygame.K_p:
            self.toggle_which()
        elif event.key == pygame.K_d:
            self.repaint()
        elif event.key == pygame.K_e:
            self.edit_sketches()
        elif event.key == pygame.K_LEFT:
            self.step(-1)
        elif event.key == pygame.K_RIGHT:
            self.step(1)
        elif event.key == pygame.K_TAB:
            self.app.switch_to_next()

    def back(self):
        self.app.go_home()
        return True
