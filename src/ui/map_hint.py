"""A quiet line of writing at the bottom of the map: what a click did, or why it could not.

The warning box (``warning_message.py``) dims the whole screen and sits in its
middle; that suits what must not be missed, not the small answers of working
on the map (a tool's "step up to it", a plan laid, a trough filled). Those go
here instead, through ``GameState.show_hint``: a line of text on a soft dark
strip at the bottom of the map view, over nothing else, taking no input. It
fades in, stays long enough to be read (``hold_seconds``: longer for more
words) and fades out; a new hint takes its place at once, and the same text
again only keeps it up. Drawn by ``Game`` over the map's rect
(``GameState.map_view_rect``, set by ``draw_map_view``), or over the bottom of
the content area while the map is hidden. A hint is hidden under a window
opened after it, but one given while a window is open (a purchase the purse
cannot pay, a full slot) is drawn over that window (``MapHint.window``).
"""
from typing import Optional

import pygame

FADE_IN_S = 0.15
FADE_OUT_S = 0.6
#: How long a hint stays, at the least, and the more for each character it has
HOLD_MIN_S = 2.2
HOLD_PER_CHAR_S = 0.045
HOLD_MAX_S = 6.0
#: How far above the view's bottom edge the strip's bottom sits, in px
BOTTOM_GAP = 22
PAD_X, PAD_Y = 16, 6
STRIP = (24, 18, 12)
STRIP_ALPHA = 170
TEXT = (244, 232, 204)
SHADOW = (16, 10, 6)


def hold_seconds(text: str) -> float:
    return min(HOLD_MAX_S, HOLD_MIN_S + HOLD_PER_CHAR_S * len(text))


class MapHint:
    """One hint on its way in, staying or fading out."""

    def __init__(self, text: str, window: object = None) -> None:
        self.text = text
        #: The window open when it was given, which it is drawn over
        self.window = window
        self.age = 0.0
        self.hold = hold_seconds(text)
        self._picture: Optional[pygame.Surface] = None
        self._font_id = None

    @property
    def done(self) -> bool:
        return self.age >= FADE_IN_S + self.hold + FADE_OUT_S

    def renew(self) -> None:
        """The same text asked for again: keep it up, without fading in anew."""
        self.age = min(self.age, FADE_IN_S)

    def update(self, dt: float) -> None:
        self.age += dt

    def alpha(self) -> float:
        if self.age < FADE_IN_S:
            return self.age / FADE_IN_S
        out = self.age - FADE_IN_S - self.hold
        return 1.0 if out <= 0 else max(0.0, 1.0 - out / FADE_OUT_S)

    def picture(self, font: pygame.font.Font, width: int) -> pygame.Surface:
        if self._picture is None or self._font_id != (id(font), width):
            self._font_id = (id(font), width)
            text = self.text
            while text and font.size(text)[0] > width - 2 * PAD_X:
                text = text[:-2].rstrip() + "…"
            face = font.render(text, True, TEXT)
            shadow = font.render(text, True, SHADOW)
            strip = pygame.Surface((face.get_width() + 2 * PAD_X, face.get_height() + 2 * PAD_Y), pygame.SRCALPHA)
            pygame.draw.rect(strip, (*STRIP, STRIP_ALPHA), strip.get_rect(), border_radius=strip.get_height() // 2)
            strip.blit(shadow, (PAD_X + 1, PAD_Y + 1))
            strip.blit(face, (PAD_X, PAD_Y))
            self._picture = strip
        return self._picture

    def draw(self, screen: pygame.Surface, area: pygame.Rect, font: pygame.font.Font) -> None:
        alpha = self.alpha()
        if alpha <= 0:
            return
        picture = self.picture(font, area.width)
        rect = picture.get_rect(midbottom=(area.centerx, area.bottom - BOTTOM_GAP))
        if alpha < 1:
            picture = picture.copy()
            picture.set_alpha(round(255 * alpha))
        screen.blit(picture, rect)
