"""The model's answers for a piece of interior furniture, and taking one into the game.

The crops' answers screen (view_crop_answers.CropAnswersView) for a piece: left the sheet as sent, with the
ways to more answers, in the middle the answers, right the chosen answer cut out and shrunk to the piece's
size in the room, blown up beside painted pieces at the same scale, and the picture it would replace.
Accepting writes assets/interiors/furniture/<key>.png (interior_sheets.save_picture, which keeps an old one
and paints the pieces again for its catalog entry) and goes back to the interiors.
"""

import pygame

from interior_sheets import SHEET_BG, FurnitureDetail, references, save_picture
from theme import ERROR_COLOR, TEXT_DIM
from view_crop_answers import CropAnswersView
from view_review import CAPTION_ON_CHECKER
from widgets import fit_text

SHOWN_SCALE = 3


class InteriorAnswersView(CropAnswersView):
    def __init__(self, app, interiors_view, sheet, entry=None):
        super().__init__(app, interiors_view, sheet, entry)
        self.interiors_view = interiors_view
        self.subject = app.npc
        self._current = None

    @property
    def target(self):
        return self.subject.target

    def make_detail(self, entry):
        return FurnitureDetail(self.subject, entry)

    def current_sprite(self):
        if self._current is None and self.target.is_file():
            try:
                self._current = pygame.image.load(str(self.target)).convert_alpha()
            except (pygame.error, OSError):
                pass
        return self._current

    def save_output(self, output):
        return save_picture(self.subject, output)

    def result_title(self):
        return 'The new piece in the room, beside painted ones at the same scale'

    def header(self):
        w, h = self.subject.piece.size or (0, 0)
        return (f'Answers for {self.subject.title}',
                f'Cut out and shrunk to {w} x {h} px. Ctrl+V or drop a file = answer, Enter = accept into the '
                f'game, Del = not good enough.')

    def draw_result(self, screen, area):
        small = self.app.fonts.small
        pygame.draw.rect(screen, SHEET_BG, area)
        detail = self.detail
        if not detail:
            return
        if not detail.result:
            text = small.render(fit_text(small, detail.error, area.w - 20), True, ERROR_COLOR)
            screen.blit(text, text.get_rect(center=area.center))
            return
        # The new piece standing among painted ones on one line, all at one scale
        row = [('new', detail.result.output)] + [('', p) for p in references()[:2]]
        current = self.current_sprite()
        if current is not None:
            row.append(('now', current))
        width = sum(p.get_width() for _, p in row) + 10 * (len(row) - 1)
        height = max(p.get_height() for _, p in row)
        scale = max(1, min(SHOWN_SCALE, (area.w - 20) // max(1, width), (area.h - 60) // max(1, height)))
        x = area.centerx - width * scale // 2
        foot = area.centery + height * scale // 2
        for label, picture in row:
            shown = pygame.transform.scale(picture, (picture.get_width() * scale, picture.get_height() * scale))
            rect = shown.get_rect(bottomleft=(x, foot))
            screen.blit(shown, rect)
            if label:
                text = small.render(label, True, CAPTION_ON_CHECKER)
                screen.blit(text, text.get_rect(midtop=(rect.centerx, foot + 6)))
            if label == 'new':
                pygame.draw.rect(screen, TEXT_DIM, rect.inflate(2, 2), 1)
            x += (picture.get_width() + 10) * scale
        output = detail.result.output
        caption = small.render(f'{output.get_width()} x {output.get_height()} px -> furniture/{self.target.name}',
                               True, CAPTION_ON_CHECKER)
        screen.blit(caption, caption.get_rect(midbottom=(area.centerx, area.bottom - 6)))

    def back(self):
        self.app.close_dish(self.interiors_view)
        return True
