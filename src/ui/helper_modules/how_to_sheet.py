"""The how-to sheets of the tools and the build mode: what each is for, in three steps with moving pictures.

A sheet is the minigames' how-to page (``models/minigames/tutorial_sheet.py``:
the gold-framed parchment, three cards, each a rubric numeral, a heading, a
moving picture and a few words, *these* in red ink, and a button) laid over
the game, which waits behind it: the clock is stopped while it is open and set
going again as it was when it closes (its button, Enter, Space or Escape). The
pictures are ``how_to_pictures.py``'s, the player in them with the player's
own hair.

Each sheet opens by itself the first time its tool is taken in hand or the
build mode is opened for its purpose (``show_once``, remembered in
``Statistics.minigame_tips_seen`` under ``HowTo.tip``), and again whenever it is
asked for (``open_how_to``): a right-click on a tool in the inventory, the
build mode's "How to" button.
"""
import os
from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable, Dict, List, Optional, Tuple

import pygame

from ...config.constants import FONTS_PATH
from ...models.minigames.tutorial_sheet import (
    BUTTON_SIZE, MAX_DT, SheetLayout, build_sheet, draw_button, inked,
)
from . import how_to_pictures as pictures

if TYPE_CHECKING:
    from ...game_state import GameState

SHEET_SIZE = (1016, 556)
LAYOUT = SheetLayout(card_widths=(310, 310, 310), cards_bottom=468, picture_h=204, button_y=508)
DIM = (0, 0, 0, 120)


@dataclass(frozen=True)
class HowTo:
    """A sheet: its title, its button, the tip it is remembered under, and three cards, each a heading, its
    words (*these* in red) and the picture over them."""
    title: str
    button: str
    tip: str
    cards: Tuple[Tuple[str, str, Callable[..., pictures.Picture]], ...]


FELLING_AXE = "felling_axe"
BUILDING_HAMMER = "building_hammer"
BUCKET = "bucket"
BUILD_MODE = "build_mode"
LAND = "land"
HOME = "home"

HOW_TOS: Dict[str, HowTo] = {
    FELLING_AXE: HowTo(
        "How to Fell a Tree", "To the trees!", "felling_axe_howto", (
            ("Only your own", "You may fell the trees that stand on *land you own*. The town's trees are not "
                              "yours to cut.", pictures.OwnLandPicture),
            ("Hold to chop", "Click a tree and *hold* the left button: you step up to it and swing, blow after "
                             "blow, until it falls.", pictures.ChopPicture),
            ("Gather the wood", "The fallen tree leaves *Wood* on the ground. Click it and *Pick Up*: it goes "
                                "into your hands.", pictures.GatherPicture),
        )),
    BUILDING_HAMMER: HowTo(
        "How to Build", "To work!", "building_hammer_howto", (
            ("Lay out a plan", "In the *build mode* (the hammer and saw on the right) place what you want. "
                               "A plan costs *nothing*.", pictures.PlanPicture),
            ("Carry the goods", "Take its *Wood* and *Stone* from your storage into your hands. Its coins are "
                                "paid at the first blow.", pictures.MaterialsPicture),
            ("Hold to build", "Click the plan and *hold* the left button. Each blow raises it a little; let go "
                              "to stop, it waits for you.", pictures.BuildPicture),
        )),
    BUCKET: HowTo(
        "How to Carry Water", "To the well!", "bucket_howto", (
            ("Fill it", "Click a *well* with the bucket in hand to fill it. It holds *10 litres*.",
             pictures.FillPicture),
            ("Pour it in", "Click a *trough* to pour it in. A trough holds 20 litres, a water barrel 40.",
             pictures.PourPicture),
            ("Or pour it out", "Click the ground beside you to empty it. *Escape* or a right-click puts the "
                               "bucket away.", pictures.PourOutPicture),
        )),
    BUILD_MODE: HowTo(
        "Building on Your Farm", "Start building", "build_mode_howto", (
            ("Choose", "Pick a *kind* on the bar, then what to build. Its *number key* works too, again "
                       "for the next.", pictures.ChooseToolPicture),
            ("Place a plan", "Click on your land: *green* means it fits, *red* that it does not. A plan costs "
                             "nothing.", pictures.PlanPicture),
            ("Raise it", "Take the *building hammer* from your inventory (*I*), carry its goods and *hold* "
                         "the button on the plan.", pictures.BuildPicture),
        )),
    HOME: HowTo(
        "Your Home", "Settle in!", "home_howto", (
            ("Go in", "*Walk into the door* of a house you own to go in. To leave, walk out through the gap in "
                      "the front wall.", pictures.GoInPicture),
            ("Use what is there", "Step up to the *bed* to rest, to the *chest* to keep goods in it: twenty "
                                  "things, one each.", pictures.UsePicture),
            ("Light and fire", "Shut the *shutters* against the day, put out the *fire* or light it again; "
                               "the room keeps it so.", pictures.LightPicture),
        )),
    LAND: HowTo(
        "Choosing Land", "Choose land", "land_howto", (
            ("Choose plots", "Click the plots you want. Each must *border* your land or another plot you "
                             "chose.", pictures.ChoosePlotsPicture),
            ("Buy them", "Press *Buy* (or *Enter*) to buy them together. Each plot costs a little more than "
                         "the last.", pictures.BuyPlotsPicture),
            ("Look around", "*Drag* the map to look around. The red *Close* button or *Escape* ends it.",
             pictures.LookAroundPicture),
        )),
}


class SheetFonts:
    """The fonts a sheet is set in (the minigames' how-to pages' own), and their inked text."""

    _shared: Optional["SheetFonts"] = None

    def __init__(self) -> None:
        def font(name: str, size: int, fallback_bold: bool = False) -> pygame.font.Font:
            try:
                return pygame.font.Font(os.path.join(FONTS_PATH, name), size)
            except (pygame.error, FileNotFoundError, OSError):
                return pygame.font.SysFont("georgia", size, bold=fallback_bold)

        self.font = font("RomanAntique.ttf", 18)
        self.font_small = font("RomanAntique.ttf", 15)
        self.font_words = font("RomanAntique.ttf", 21)
        self.font_grade = font("RomanAntique.ttf", 22, True)
        self.font_large = font("Medici Text.ttf", 26, True)
        self.font_title = font("Medici Text.ttf", 44, True)

    @staticmethod
    def _inked(text: str, font: pygame.font.Font, colour) -> pygame.Surface:
        return inked(text, font, colour)

    @classmethod
    def shared(cls) -> "SheetFonts":
        if cls._shared is None:
            cls._shared = SheetFonts()
        return cls._shared


_pages: Dict[str, pygame.Surface] = {}


def _page(key: str, fonts: SheetFonts) -> pygame.Surface:
    """All of a sheet that does not move, made once."""
    if key not in _pages:
        how_to = HOW_TOS[key]
        _pages[key] = build_sheet(SHEET_SIZE, fonts, LAYOUT, how_to.title,
                                  [(heading, words) for heading, words, _ in how_to.cards])
    return _pages[key]


class HowToSheet:
    """A how-to sheet over the game (``game_state.info_window``), its pictures playing, the clock stopped."""

    def __init__(self, game_state: 'GameState', key: str, then: Optional[Callable[[], None]] = None) -> None:
        self.game_state = game_state
        self.key = key
        self.how_to = HOW_TOS[key]
        self.then = then
        self.fonts = SheetFonts.shared()
        hair = getattr(getattr(getattr(game_state, "game", None), "player", None), "hair", None)
        self.pictures: List[pictures.Picture] = [factory(self.fonts, hair) for _, _, factory in self.how_to.cards]
        self.t = 0.0
        self.closing = False
        screen = getattr(game_state, "screen", None)
        size = screen.get_size() if screen is not None else (1920, 1080)
        self.rect = pygame.Rect((0, 0), SHEET_SIZE)
        self.rect.center = (size[0] // 2, size[1] // 2)
        self.button = pygame.Rect((0, 0), BUTTON_SIZE)
        self.button.center = (self.rect.left + SHEET_SIZE[0] // 2, self.rect.top + LAYOUT.button_y)
        self._picture_rects = [r.move(self.rect.topleft) for r in LAYOUT.picture_rects()]
        self._canvases = [pygame.Surface(r.size) for r in self._picture_rects]
        self._dim: Optional[pygame.Surface] = None
        self.restore_time_level = getattr(game_state, "time_level", None)
        if self.restore_time_level is not None:
            game_state.time_level = 1

    # -- input ------------------------------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> None:
        """Enter, Space or Escape close it, at the next frame, so the key is not also taken by what is under it."""
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE,
                                                          pygame.K_ESCAPE):
            self.closing = True

    def handle_click(self, pos: Tuple[int, int]) -> None:
        if self.button.collidepoint(pos):
            self.close()
        return None

    def close(self) -> None:
        gs = self.game_state
        if getattr(gs, "info_window", None) is self:
            gs.info_window = None
        if self.restore_time_level is not None:
            gs.time_level = self.restore_time_level
        self.closing = False
        if self.then is not None:
            then, self.then = self.then, None
            then()

    # -- each frame -------------------------------------------------------------------------------------------

    def animate(self, delta_time: float) -> None:
        if self.closing:
            self.close()
            return
        self.t += min(delta_time, MAX_DT)

    def draw(self) -> None:
        screen = self.game_state.screen
        if self._dim is None or self._dim.get_size() != screen.get_size():
            self._dim = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            self._dim.fill(DIM)
        screen.blit(self._dim, (0, 0))
        screen.blit(_page(self.key, self.fonts), self.rect)
        for picture, rect, canvas in zip(self.pictures, self._picture_rects, self._canvases):
            picture.draw(canvas, self.t % picture.length)
            screen.blit(canvas, rect)
        hovered = self.button.collidepoint(pygame.mouse.get_pos())
        draw_button(screen, self.button, self.how_to.button, self.fonts.font_grade, hovered)


def _tips_seen(game_state: 'GameState') -> Optional[list]:
    stats = getattr(getattr(getattr(game_state, "game", None), "depot", None), "stats", None)
    return getattr(stats, "minigame_tips_seen", None)


def seen(game_state: 'GameState', key: str) -> bool:
    tips = _tips_seen(game_state)
    return tips is not None and HOW_TOS[key].tip in tips


def open_how_to(game_state: 'GameState', key: str, then: Optional[Callable[[], None]] = None) -> bool:
    """Open a sheet over the game, if it can be (a screen to draw on); `then` is called when it closes."""
    if getattr(game_state, "screen", None) is None:
        return False
    game_state.info_window = HowToSheet(game_state, key, then)
    return True


def show_once(game_state: 'GameState', key: str) -> bool:
    """Open a sheet the first time it is called for in this game; True if it opened."""
    tips = _tips_seen(game_state)
    tip = HOW_TOS[key].tip
    if tips is None or tip in tips:
        return False
    if open_how_to(game_state, key):
        tips.append(tip)
        return True
    return False
