"""The name a figure goes by in the prompts in place of its own, for this session only.

Gemini now and then refuses a sheet because a figure's name ("Odo",
"Guinevere") makes it think of a famous person. A name typed into a figure's
"Name in prompts" box (PromptNameField, on the first sprite's and the frames'
screens) is put in place of the figure's own, as a whole word, in every prompt
as it leaves the tool: sent in the browser (web_bridge.submit), through the API
(GeminiClient.complete_sheet) or copied (disguise()). The prompt.txt files
beside the sheets, the folders and the game keep the real name. Nothing is
saved: the aliases are gone when the tool is closed.
"""

import re

import pygame

from theme import TEXT_DIM
from widgets import TextField

LABEL = 'Name in prompts:'

_aliases = {}      # the figure's own name -> the name the prompts use instead


def alias_of(name):
    """The name typed for the figure, or '' if the prompts use its own."""
    return _aliases.get(name, '')


def set_alias(name, alias):
    """Use `alias` for `name` in the prompts from now on; an empty one goes back to the name itself."""
    alias = alias.strip()
    if alias and alias != name:
        _aliases[name] = alias
    else:
        _aliases.pop(name, None)


def disguise(text):
    """The prompt with every figure's name that has an alias replaced by it, whole words only."""
    if not _aliases or not text:
        return text
    names = sorted(_aliases, key=len, reverse=True)    # "Odo" must not cut into "Odomar"
    pattern = re.compile(r'(?<!\w)(' + '|'.join(map(re.escape, names)) + r')(?!\w)')
    return pattern.sub(lambda match: _aliases[match.group(1)], text)


class PromptNameField:
    """'Name in prompts:' and a box to type the figure's alias into; every key takes effect at once."""

    def __init__(self, name, h=32):
        self.name = name
        self.field = TextField(alias_of(name), placeholder=f'{name} (its own name)', h=h)

    @property
    def focused(self):
        return self.field.focused

    def draw(self, screen, font, area, mouse):
        """Draw at the top of `area`; returns the y under it."""
        label = font.render(LABEL, True, TEXT_DIM)
        x = area.x + label.get_width() + 10
        self.field.rect = pygame.Rect(x, area.y, max(60, area.right - x), self.field.rect.h)
        screen.blit(label, label.get_rect(midleft=(area.x, self.field.rect.centery)))
        self.field.draw(screen, font, mouse)
        return self.field.rect.bottom

    def click(self, pos):
        """A left click: True if it went into the box. A click elsewhere leaves it."""
        if self.field.rect.collidepoint(pos):
            self.field.focus(True)
            return True
        self.field.focus(False)
        return False

    def key(self, event):
        """A key while typing; returns 'done' when typing is over."""
        done = self.field.key(event)
        set_alias(self.name, self.field.text)
        return done

    def type(self, text):
        self.field.type(text)
        set_alias(self.name, self.field.text)

    def status(self):
        """What to say once typing is over."""
        alias = alias_of(self.name)
        if alias:
            return f'Prompts call {self.name} "{alias}" until the tool is closed'
        return f'Prompts use the name {self.name}'
