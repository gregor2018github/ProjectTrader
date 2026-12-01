"""The build mode's menu over the top of the map: what to build, grouped, with its cost in pictures.

The farm's ten tools are not laid out in one row but sorted the way a player
thinks of them (``CATEGORIES``): **Land**, **Fences** (fence, gate),
**Coops** (small, medium, large), **Water & Feed** (trough, barrel, well), and,
set apart in red, **Take Down**. The bar shows the categories as tiles, each a
picture over its name with its key (1 to 5) in the corner; the chosen one
opens a drawer under it:

- for a category of things to build, a card for each: its picture, its name,
  what it costs (coin, Wood and Stone, each its own icon, the coin in red when
  the purse is short, the Wood or Stone in red when the hands hold less: they
  must be carried to it, while food for the troughs comes from the stores
  wherever it lies), how long it takes and what it holds. A click on a card
  chooses it; the category remembers the last chosen, and pressing its key
  again (or Tab) goes on to the next;
- for Land, the buying panel: the price of the next plot, the plots chosen and
  what they come to, Buy and Clear (or, opened from a farm building, that a
  click buys);
- for Take Down, a line saying what it does.

At the bar's right end the player's purse and hands, coins, Wood and Stone,
since building takes them; then "?" (the how-to sheet) and the red Close.
A pen not closed is a red notice under the drawer. What a click on the map
would do, or why not, follows the pointer as a small tag (``draw_tag``)
instead of a line of text on the bar.

``BuildMenu`` only draws and says what was hit (``buttons``: rect and tool,
``actions``: rect and action, ``panels``: everything the map must not take
clicks under); ``FarmBuildMode`` decides what a hit does.
"""
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import pygame

from ...config.constants import FONTS_PATH, PICTURES_PATH
from ...models import player_farm_pictures as farm_pictures
from ...sim.farm.layout import loose_ends
from .land_deed import describe_plots

#: Said under the drawer while a fence stops loose (its end marked red on the map)
LOOSE_END_NOTICE = "A fence ends loose (marked red): close it all round to make a pen."

PLOT = "plot"
DEMOLISH = "demolish"
# What a hit on the menu asks for
BUY = "buy"
CLEAR = "clear"
CLOSE = "close"
HOW_TO = "how_to"


@dataclass(frozen=True)
class Category:
    key: str
    name: str
    tools: Tuple[str, ...]


CATEGORIES: Tuple[Category, ...] = (
    Category("land", "Land", (PLOT,)),
    Category("fences", "Fences", ("fence", "gate")),
    Category("coops", "Coops", ("coop_small", "coop_medium", "coop_large")),
    Category("water", "Water & Feed", ("trough", "water_barrel", "well")),
    Category("remove", "Take Down", (DEMOLISH,)),
)
#: Every tool, in the menu's order
ALL_TOOLS: Tuple[str, ...] = tuple(tool for category in CATEGORIES for tool in category.tools)

BAR_HEIGHT = 66
TILE_SIZE = (108, 56)
TILE_GAP = 5
#: The gap before Take Down, keeping it apart from what builds
REMOVE_GAP = 18
DRAWER_TOP_GAP = 6
DRAWER_HEIGHT = 78
CARD_SIZE = (228, 66)
CARD_GAP = 8
DRAWER_PAD = 6
ROUND_BUTTON = 32
CHIP_W = 74

# The bar: dark wood with a brass line under it
BAR_BG = (38, 28, 18, 228)
BAR_LINE = (196, 154, 64)
TEXT = (240, 225, 190)
TEXT_DIM = (178, 160, 126)
# A category's tile: wood idle, lighter hovered, parchment chosen
TILE_IDLE = (86, 62, 40)
TILE_HOVER = (112, 84, 54)
TILE_CHOSEN = (234, 216, 172)
TILE_EDGE = (58, 40, 24)
BRASS, BRASS_LIGHT, BRASS_DARK = (196, 154, 64), (236, 204, 120), (120, 86, 30)
INK = (52, 36, 22)
INK_SOFT = (110, 86, 58)
# Take Down's tile
REMOVE_IDLE = (110, 44, 34)
REMOVE_HOVER = (140, 56, 42)
REMOVE_CHOSEN = (226, 150, 128)
# The drawer: parchment in brass
DRAWER_BG = (234, 218, 178, 245)
CARD_BG = (244, 232, 200)
CARD_HOVER = (250, 242, 220)
CARD_CHOSEN = (255, 236, 176)
SHORT = (176, 52, 40)
BUY_ON = (70, 128, 52)
BUY_HOVER = (86, 150, 64)
BUY_OFF = (150, 140, 120)
CLOSE_FILL = (170, 40, 32)
CLOSE_HOVER = (205, 55, 42)
# The notice of a pen not closed
NOTICE_BG = (60, 20, 16, 225)
NOTICE_EDGE = (220, 90, 70)
# The tag at the pointer
TAG_BG = (30, 22, 14, 225)
TAG_OK = (130, 210, 120)
TAG_NO = (230, 100, 80)

#: The picture on each category's tile
TILE_PICTURES = {"land": PLOT, "fences": "gate", "coops": "coop_medium", "water": "trough", "remove": DEMOLISH}
#: Between the details on a card (the font has no middle dot)
SEPARATOR = "   "

_fonts: Dict[int, pygame.font.Font] = {}


def font(size: int) -> pygame.font.Font:
    if size not in _fonts:
        try:
            _fonts[size] = pygame.font.Font(os.path.join(FONTS_PATH, "RomanAntique.ttf"), size)
        except (pygame.error, FileNotFoundError, OSError):
            _fonts[size] = pygame.font.SysFont("georgia", size)
    return _fonts[size]


# -- pictures ---------------------------------------------------------------------------------------------------

_pictures: Dict[Tuple[str, int, int], Optional[pygame.Surface]] = {}


def _fit(picture: Optional[pygame.Surface], box: Tuple[int, int]) -> Optional[pygame.Surface]:
    if picture is None:
        return None
    crop = picture.get_bounding_rect()
    if crop.width and crop.height:
        picture = picture.subsurface(crop)
    w, h = picture.get_size()
    k = min(box[0] / w, box[1] / h)
    return pygame.transform.smoothscale(picture, (max(1, round(w * k)), max(1, round(h * k))))


def picture_of(tool: str, box: Tuple[int, int]) -> Optional[pygame.Surface]:
    """What a tool builds, as it looks on the map, fitted into `box`; Land and Take Down drawn here."""
    key = (tool, box[0], box[1])
    if key not in _pictures:
        source: Optional[pygame.Surface] = None
        if tool in farm_pictures.COOP_SPRITES:
            source = farm_pictures.load(farm_pictures.COOP_SPRITES[tool].file_name)
        elif tool == "fence":
            source = farm_pictures.load(farm_pictures.fence_picture("h", 2))
        elif tool == "gate":
            source = farm_pictures.load(farm_pictures.gate_picture("h", 2, "closed"))
        elif tool == "trough":
            source = farm_pictures.load("troughs/trough_water_4.png")
        elif tool == "water_barrel":
            source = farm_pictures.barrel_picture(48)
        elif tool == "well":
            source = farm_pictures.well_picture(40)
        elif tool == PLOT:
            source = _land_picture()
        elif tool == DEMOLISH:
            source = _take_down_picture()
        _pictures[key] = _fit(source, box)
    return _pictures[key]


def _land_picture() -> pygame.Surface:
    """Four plots of grass, one of them the player's, ringed in gold."""
    size = 60
    art = pygame.Surface((size, size), pygame.SRCALPHA)
    cell = size // 2
    for col in range(2):
        for row in range(2):
            rect = pygame.Rect(col * cell + 1, row * cell + 1, cell - 2, cell - 2)
            pygame.draw.rect(art, (104, 146, 66), rect, border_radius=3)
            for i in range(3):
                pygame.draw.line(art, (86, 124, 52), (rect.left + 5 + i * 8, rect.bottom - 6),
                                 (rect.left + 7 + i * 8, rect.bottom - 12), 2)
    pygame.draw.rect(art, (240, 210, 120), pygame.Rect(1, 1, cell - 2, cell - 2), 3, border_radius=3)
    return art


def _take_down_picture() -> pygame.Surface:
    """A fence piece with a red cross over it."""
    fence = farm_pictures.load(farm_pictures.fence_picture("h", 1))
    art = pygame.Surface((60, 60), pygame.SRCALPHA)
    fitted = _fit(fence, (52, 44))
    if fitted is not None:
        art.blit(fitted, fitted.get_rect(center=(30, 34)))
    for a, b in (((12, 12), (48, 48)), ((48, 12), (12, 48))):
        pygame.draw.line(art, (60, 10, 8), a, b, 9)
        pygame.draw.line(art, (220, 60, 44), a, b, 6)
    return art


_icons: Dict[Tuple[str, int], Optional[pygame.Surface]] = {}


def icon(name: str, size: int) -> Optional[pygame.Surface]:
    """A small icon: "coin" drawn, "Wood" and "Stone" the goods' own."""
    key = (name, size)
    if key not in _icons:
        if name == "coin":
            k = 4
            art = pygame.Surface((size * k, size * k), pygame.SRCALPHA)
            r = size * k // 2
            pygame.draw.circle(art, (150, 104, 24), (r, r), r)
            pygame.draw.circle(art, (236, 196, 84), (r, r), r - k * 2)
            pygame.draw.circle(art, (196, 150, 50), (r, r), r - k * 5, k)
            _icons[key] = pygame.transform.smoothscale(art, (size, size))
        else:
            path = os.path.join(PICTURES_PATH, f"{name.lower()}_icon.png")
            try:
                _icons[key] = _fit(pygame.image.load(path), (size, size))
            except (pygame.error, FileNotFoundError):
                _icons[key] = None
    return _icons[key]


def _chip(screen: pygame.Surface, x: int, y: int, name: str, amount: str, colour, size: int = 18,
          text_font: Optional[pygame.font.Font] = None) -> int:
    """An icon and an amount beside it; returns the x after it."""
    picture = icon(name, size)
    if picture is not None:
        screen.blit(picture, picture.get_rect(midleft=(x, y)))
        x += picture.get_width() + 3
    label = (text_font or font(17)).render(amount, True, colour)
    screen.blit(label, label.get_rect(midleft=(x, y)))
    return x + label.get_width() + 9


def _key_badge(screen: pygame.Surface, rect: pygame.Rect, key: str, chosen: bool) -> None:
    badge = pygame.Rect(rect.left + 4, rect.top + 4, 15, 15)
    pygame.draw.rect(screen, BRASS_DARK if chosen else (52, 38, 24), badge, border_radius=3)
    label = font(13).render(key, True, BRASS_LIGHT)
    screen.blit(label, label.get_rect(center=badge.center))


# -- the menu ---------------------------------------------------------------------------------------------------

class BuildMenu:
    """The bar, its drawer and the notice, drawn each frame; what was drawn where is kept for the clicks."""

    def __init__(self) -> None:
        self.buttons: List[Tuple[pygame.Rect, str]] = []
        self.actions: List[Tuple[pygame.Rect, str]] = []
        self.panels: List[pygame.Rect] = []

    def covers(self, pos: Tuple[int, int]) -> bool:
        return any(rect.collidepoint(pos) for rect in self.panels)

    # -- drawing -------------------------------------------------------------------------------------------

    def draw(self, screen: pygame.Surface, view: pygame.Rect, mode, game) -> None:
        self.buttons, self.actions, self.panels = [], [], []
        mouse = pygame.mouse.get_pos()
        bar = pygame.Rect(view.x, view.y, view.width, BAR_HEIGHT)
        back = pygame.Surface(bar.size, pygame.SRCALPHA)
        back.fill(BAR_BG)
        screen.blit(back, bar.topleft)
        pygame.draw.line(screen, BAR_LINE, (bar.left, bar.bottom - 1), (bar.right - 1, bar.bottom - 1), 2)
        self.panels.append(bar)

        close = pygame.Rect(0, 0, ROUND_BUTTON, ROUND_BUTTON)
        close.midright = (bar.right - 6, bar.centery)
        how_to = close.move(-(ROUND_BUTTON + 6), 0)
        self._draw_close(screen, close, close.collidepoint(mouse))
        self._draw_how_to(screen, how_to, how_to.collidepoint(mouse))
        self.actions += [(close, CLOSE), (how_to, HOW_TO)]
        purse_left = self._draw_purse(screen, how_to.left - 12, bar.centery, game)

        # The tiles share what is left of the bar, never wider than TILE_SIZE (a half-wide map narrows them)
        room = purse_left - 12 - (bar.left + 6) - (len(CATEGORIES) - 2) * TILE_GAP - REMOVE_GAP
        tile_w = max(70, min(TILE_SIZE[0], room // len(CATEGORIES)))
        chosen_category = category_of(mode.tool)
        tiles: Dict[str, pygame.Rect] = {}
        x = bar.left + 6
        for index, category in enumerate(CATEGORIES):
            if category.key == "remove":
                x += REMOVE_GAP - TILE_GAP
            rect = pygame.Rect(x, bar.top + 5, tile_w, TILE_SIZE[1])
            tiles[category.key] = rect
            self._draw_tile(screen, rect, category, str(index + 1), category is chosen_category,
                            rect.collidepoint(mouse))
            self.buttons.append((rect, mode.remembered(category)))
            x += tile_w + TILE_GAP

        drawer = self._draw_drawer(screen, view, tiles[chosen_category.key], chosen_category, mode, game, mouse)
        self._draw_notice(screen, view, drawer, game)

    def _draw_tile(self, screen, rect: pygame.Rect, category: Category, key: str, chosen: bool,
                   hovered: bool) -> None:
        remove = category.key == "remove"
        if chosen:
            fill = REMOVE_CHOSEN if remove else TILE_CHOSEN
        elif hovered:
            fill = REMOVE_HOVER if remove else TILE_HOVER
        else:
            fill = REMOVE_IDLE if remove else TILE_IDLE
        if chosen:                                          # joined to the drawer below by a tab
            tab = pygame.Rect(rect.left, rect.top, rect.width, rect.height + 7 + DRAWER_TOP_GAP)
            pygame.draw.rect(screen, fill, tab, border_top_left_radius=6, border_top_right_radius=6)
            pygame.draw.rect(screen, BRASS, rect, 2, border_radius=6)
        else:
            pygame.draw.rect(screen, fill, rect, border_radius=6)
            pygame.draw.rect(screen, TILE_EDGE, rect, 1, border_radius=6)
        picture = picture_of(TILE_PICTURES[category.key], (52, 32))
        if picture is not None:
            screen.blit(picture, picture.get_rect(center=(rect.centerx, rect.top + 19)))
        ink = INK if chosen else TEXT
        label = font(16).render(category.name, True, ink)
        if label.get_width() > rect.width - 6:
            label = font(14).render(category.name, True, ink)
        screen.blit(label, label.get_rect(midbottom=(rect.centerx, rect.bottom - 3)))
        _key_badge(screen, rect, key, chosen)

    def _draw_purse(self, screen, right: int, y: int, game) -> int:
        """Coins in the purse, and the Wood and Stone in the hands, from the right; returns its left."""
        depot = game.depot
        chips = (("coin", f"{depot.money:,.0f}"), ("Wood", str(depot.carried("Wood"))),
                 ("Stone", str(depot.carried("Stone"))))
        width = CHIP_W * len(chips) + 10
        panel = pygame.Rect(right - width, y - 17, width, 34)
        pygame.draw.rect(screen, (26, 18, 10), panel, border_radius=6)
        pygame.draw.rect(screen, BRASS_DARK, panel, 1, border_radius=6)
        x = panel.left + 8
        for name, amount in chips:
            _chip(screen, x, y, name, amount, TEXT, size=20)
            x += CHIP_W
        purse = font(12).render("in your purse", True, TEXT_DIM)
        screen.blit(purse, purse.get_rect(midtop=(panel.left + 8 + CHIP_W // 2, panel.bottom + 1)))
        hands = font(12).render("in your hands", True, TEXT_DIM)
        screen.blit(hands, hands.get_rect(midtop=(panel.left + 8 + 2 * CHIP_W, panel.bottom + 1)))
        return panel.left

    def _draw_how_to(self, screen, rect: pygame.Rect, hovered: bool) -> None:
        pygame.draw.circle(screen, BRASS_LIGHT if hovered else BRASS, rect.center, rect.width // 2)
        pygame.draw.circle(screen, BRASS_DARK, rect.center, rect.width // 2, 2)
        label = font(22).render("?", True, INK)
        screen.blit(label, label.get_rect(center=(rect.centerx, rect.centery + 1)))

    def _draw_close(self, screen, rect: pygame.Rect, hovered: bool) -> None:
        pygame.draw.rect(screen, CLOSE_HOVER if hovered else CLOSE_FILL, rect, border_radius=6)
        pygame.draw.rect(screen, (90, 20, 16), rect, 1, border_radius=6)
        c, r = rect.center, 7
        for a, b in (((c[0] - r, c[1] - r), (c[0] + r, c[1] + r)), ((c[0] - r, c[1] + r), (c[0] + r, c[1] - r))):
            pygame.draw.line(screen, (255, 240, 225), a, b, 3)

    # The drawer

    def _drawer_rect(self, view: pygame.Rect, tile: pygame.Rect, width: int) -> pygame.Rect:
        rect = pygame.Rect(0, tile.bottom + DRAWER_TOP_GAP + 1, width, DRAWER_HEIGHT)
        rect.left = max(view.left + 6, min(tile.left, view.right - 6 - width))
        return rect

    def _open_drawer(self, screen, rect: pygame.Rect, tile: pygame.Rect, remove: bool = False) -> None:
        back = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(back, DRAWER_BG, back.get_rect(), border_radius=8)
        screen.blit(back, rect)
        pygame.draw.rect(screen, BRASS, rect, 2, border_radius=8)
        # the tab's mouth: the drawer's edge left open under the chosen tile
        mouth = pygame.Rect(tile.left + 2, rect.top - 1, tile.width - 4, 3)
        screen.fill(REMOVE_CHOSEN if remove else TILE_CHOSEN, mouth)
        self.panels.append(rect)

    def _draw_drawer(self, screen, view, tile, category: Category, mode, game, mouse) -> pygame.Rect:
        if category.key == "land":
            return self._draw_land_drawer(screen, view, tile, mode, game, mouse)
        if category.key == "remove":
            text = ("Click a fence, gate or building of yours to mark it with a red cross, then take it down "
                    "with the building hammer. Click it again to keep it. A plan not begun is dropped at once.")
            return self._draw_words_drawer(screen, view, tile, text, remove=True)
        cards = len(category.tools)
        width = cards * CARD_SIZE[0] + (cards - 1) * CARD_GAP + 2 * DRAWER_PAD
        rect = self._drawer_rect(view, tile, width)
        self._open_drawer(screen, rect, tile)
        x = rect.left + DRAWER_PAD
        for tool in category.tools:
            card = pygame.Rect(x, rect.top + (rect.height - CARD_SIZE[1]) // 2, *CARD_SIZE)
            self._draw_card(screen, card, tool, tool == mode.tool, card.collidepoint(mouse), game)
            self.buttons.append((card, tool))
            x += CARD_SIZE[0] + CARD_GAP
        return rect

    def _draw_card(self, screen, card: pygame.Rect, tool: str, chosen: bool, hovered: bool, game) -> None:
        farm = game.farm
        definition = farm.config.structure(tool)
        fill = CARD_CHOSEN if chosen else (CARD_HOVER if hovered else CARD_BG)
        pygame.draw.rect(screen, fill, card, border_radius=6)
        pygame.draw.rect(screen, BRASS if chosen else (196, 176, 136), card, 3 if chosen else 1, border_radius=6)
        frame = pygame.Rect(card.left + 5, card.top + 5, card.height - 10, card.height - 10)
        pygame.draw.rect(screen, (214, 196, 156), frame, border_radius=4)
        picture = picture_of(tool, (frame.width - 6, frame.height - 6))
        if picture is not None:
            screen.blit(picture, picture.get_rect(center=frame.center))
        x = frame.right + 8
        name = font(18).render(definition.name, True, INK)
        screen.blit(name, (x, card.top + 4))
        coin, materials = farm.cost(tool)
        cx = _chip(screen, x, card.top + 33, "coin", f"{coin:g}", SHORT if game.depot.money < coin else INK,
                   size=16, text_font=font(16))
        for good, amount in materials.items():
            ink = SHORT if game.depot.carried(good) < amount else INK      # built only of what is carried
            cx = _chip(screen, cx, card.top + 33, good, str(amount), ink, size=16, text_font=font(16))
        details = [f"{definition.build_hours:g} h of work"]
        if definition.capacity:
            details.append(f"{definition.capacity} hens")
        if definition.litres:
            details.append(f"holds {definition.litres:g} l")
        if tool == "well":
            details.append("endless water")
        room = card.right - 6 - x
        while len(details) > 1 and font(14).size(SEPARATOR.join(details))[0] > room:
            details.pop()                                   # what does not fit is left out, the hours kept
        label = font(14).render(SEPARATOR.join(details), True, INK_SOFT)
        screen.blit(label, (x, card.bottom - label.get_height() - 3))

    def _draw_words_drawer(self, screen, view, tile, text: str, remove: bool = False) -> pygame.Rect:
        width = min(560, view.width - 12)
        rect = self._drawer_rect(view, tile, width)
        self._open_drawer(screen, rect, tile, remove)
        picture = picture_of(DEMOLISH if remove else PLOT, (48, 48))
        if picture is not None:
            screen.blit(picture, picture.get_rect(midleft=(rect.left + 12, rect.centery)))
        _words(screen, text, pygame.Rect(rect.left + 72, rect.top + 8, rect.width - 84, rect.height - 12),
               font(16), INK)
        return rect

    def _draw_land_drawer(self, screen, view, tile, mode, game, mouse) -> pygame.Rect:
        land = game.farm.land
        if not mode.choose_land:
            text = (f"Click a plot beside your land to buy it at once: the next costs {land.price():,.0f} coins. "
                    "Each costs a little more than the last.")
            return self._draw_words_drawer(screen, view, tile, text)
        width = min(560, view.width - 12)
        rect = self._drawer_rect(view, tile, width)
        self._open_drawer(screen, rect, tile)
        picture = picture_of(PLOT, (48, 48))
        if picture is not None:
            screen.blit(picture, picture.get_rect(midleft=(rect.left + 12, rect.centery)))
        count = len(land.buying_order(mode.chosen))
        total = mode.chosen_price(game)
        x = rect.left + 72
        if count:
            head = font(18).render(f"{describe_plots(count).capitalize()} chosen", True, INK)
            screen.blit(head, (x, rect.top + 8))
            _chip(screen, x, rect.top + 46, "coin", f"{total:,.0f} coins in all", SHORT if game.farm_owner.money < total
                  else INK, size=18)
        else:
            head = font(18).render("Click the plots you want", True, INK)
            screen.blit(head, (x, rect.top + 8))
            nxt = land.price(len(land.owned))
            sub = font(15).render(f"Beside your land or another you chose. The next costs {nxt:,.0f} coins.",
                                  True, INK_SOFT)
            if sub.get_width() > rect.right - 12 - x - 150:
                sub = font(15).render(f"The next costs {nxt:,.0f} coins.", True, INK_SOFT)
            screen.blit(sub, (x, rect.top + 36))
        affordable = count > 0 and game.farm_owner.money >= total
        clear = pygame.Rect(0, 0, 64, 28)
        clear.midright = (rect.right - 10, rect.centery)
        buy = pygame.Rect(0, 0, 76, 34)
        buy.midright = (clear.left - 8, rect.centery)
        hovered = buy.collidepoint(mouse)
        pygame.draw.rect(screen, (BUY_HOVER if hovered else BUY_ON) if affordable else BUY_OFF, buy, border_radius=6)
        pygame.draw.rect(screen, BRASS_DARK, buy, 2, border_radius=6)
        label = font(19).render("Buy", True, (250, 244, 226))
        screen.blit(label, label.get_rect(center=buy.center))
        pygame.draw.rect(screen, (214, 196, 156) if mode.chosen else (226, 216, 190), clear, border_radius=6)
        pygame.draw.rect(screen, (170, 150, 110), clear, 1, border_radius=6)
        label = font(16).render("Clear", True, INK if mode.chosen else INK_SOFT)
        screen.blit(label, label.get_rect(center=clear.center))
        self.actions += [(buy, BUY), (clear, CLEAR)]
        return rect

    def _draw_notice(self, screen, view, drawer: pygame.Rect, game) -> None:
        """A pen laid out but not closed, said in red under the drawer: a fence that stops loose, or
        a fence closed round with no gate in it (land merely left open beside a pen is no problem)."""
        layout = game.farm.layout
        problems = [r.problem() for r in layout.pens(built_only=False).regions
                    if r.fenced and r.closed and r.problem()]
        if loose_ends(layout.edges(built_only=False)):
            problems.insert(0, LOOSE_END_NOTICE)
        if not problems:
            return
        label = font(16).render(problems[0], True, (255, 226, 214))
        rect = pygame.Rect(drawer.left, drawer.bottom + 6, label.get_width() + 40, 26)
        rect.width = min(rect.width, view.width - 12)
        back = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(back, NOTICE_BG, back.get_rect(), border_radius=13)
        screen.blit(back, rect)
        pygame.draw.rect(screen, NOTICE_EDGE, rect, 1, border_radius=13)
        pygame.draw.circle(screen, NOTICE_EDGE, (rect.left + 14, rect.centery), 8)
        bang = font(15).render("!", True, (255, 255, 255))
        screen.blit(bang, bang.get_rect(center=(rect.left + 14, rect.centery)))
        screen.blit(label, label.get_rect(midleft=(rect.left + 28, rect.centery)))
        self.panels.append(rect)


def _words(screen: pygame.Surface, text: str, rect: pygame.Rect, text_font: pygame.font.Font, colour) -> None:
    """Text broken to a rect's width, from its top."""
    line, y = "", rect.top
    for word in text.split():
        trial = f"{line} {word}".strip()
        if text_font.size(trial)[0] > rect.width and line:
            screen.blit(text_font.render(line, True, colour), (rect.left, y))
            line, y = word, y + text_font.size("Ag")[1] + 2
        else:
            line = trial
    if line:
        screen.blit(text_font.render(line, True, colour), (rect.left, y))


def category_of(tool: str) -> Category:
    for category in CATEGORIES:
        if tool in category.tools:
            return category
    return CATEGORIES[0]


def draw_tag(screen: pygame.Surface, view: pygame.Rect, at: Tuple[int, int], text: str, ok: bool) -> None:
    """What a click there would do (`ok`), or why not, in a small tag beside the pointer, kept in the view."""
    if not text:
        return
    label = font(16).render(text, True, (246, 236, 214))
    if label.get_width() > 460:
        text_font = font(15)
        lines = _wrap(text, text_font, 440)
        surfaces = [text_font.render(line, True, (246, 236, 214)) for line in lines]
    else:
        surfaces = [label]
    width = max(s.get_width() for s in surfaces) + 24
    height = sum(s.get_height() for s in surfaces) + 10
    rect = pygame.Rect(at[0] + 20, at[1] + 22, width, height)
    if rect.right > view.right - 4:
        rect.right = at[0] - 12
    if rect.bottom > view.bottom - 4:
        rect.bottom = at[1] - 12
    back = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(back, TAG_BG, back.get_rect(), border_radius=7)
    screen.blit(back, rect)
    edge = TAG_OK if ok else TAG_NO
    pygame.draw.rect(screen, edge, rect, 1, border_radius=7)
    pygame.draw.rect(screen, edge, (rect.left + 1, rect.top + 5, 4, rect.height - 10), border_radius=2)
    y = rect.top + 5
    for surface in surfaces:
        screen.blit(surface, (rect.left + 14, y))
        y += surface.get_height()


def _wrap(text: str, text_font: pygame.font.Font, width: int) -> Sequence[str]:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if text_font.size(trial)[0] > width and line:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    return lines
