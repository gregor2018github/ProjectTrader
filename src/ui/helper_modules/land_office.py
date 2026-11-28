"""The town's land for sale, on the clerk's rough sketch of the country: where each site lies, and the way to its plots.

The town hall's "Farm Land" opens it (``open_land_office``). On the left is a
sketch of the whole map, so general that it gives nothing away the player has
not seen: the water (the bay and the rivers) as a wash with its shore inked,
the town as one hatched blob with no building in it, the woods as a faint
wash, and only the words "The Town", "The River" and "The Bay". On it are
the sites the town sells land on (``land_sites``: the land west of town, the
meadow by the wood below it and the land across the river), numbered, with the plots the player owns there gilded, and the
player's place as a red dot. On the right is a card per site: how many plots
are for sale, what the next costs, how many are the player's. Choosing a site,
on the sketch or its card's button, closes the sheet and opens the build mode
over it (``farm_build_mode.open_build_mode(choose_land=True, site=...)``), where the
plots are chosen and bought together. Escape, "Close" or a click off the sheet
puts it away.

The sketch is made once per map and size (``build_sketch``, from the map's
water tiles, the Town Plan's buildings and woods), at ``GENERAL_TILES`` tiles
to a cell and smoothed up, so the shapes are rough on purpose.
"""

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING, Dict, Iterable, List, Optional, Set, Tuple

import pygame

from ...config.constants import FONTS_PATH, SCREEN_HEIGHT, SCREEN_WIDTH, SIDEBAR_WIDTH
from ...models.minigames.tutorial_sheet import INK, RUBRIC, framed_sheet
from ..layout_modules.town_plan.style import (
    GOLD_INK, INK_FADED, RED_INK, ROOF_WASH, WATER_LINE, WATER_WASH, WOOD_WASH,
)
from ..layout_modules.town_plan.terrain import dilate, erode
from .charter_style import draw_button
from .loan_dialog import _close_dialog

if TYPE_CHECKING:
    from ...game_state import GameState

OPTION = "Farm Land"
SHEET_SIZE = (1240, 840)
PAD = 48
SKETCH_SIZE = 680
SKETCH_TOP = 116
TITLE_SIZE = 36
HEAD_SIZE = 24
TEXT_SIZE = 20
LABEL_SIZE = 22
BUTTON_SIZE = 19
BUTTON_H = 38
CARD_H = 172
CARD_GAP = 12
SHADOW = (0, 0, 0, 90)

#: How many tiles across one cell of the sketch is worked out at: the larger, the rougher the shapes
GENERAL_TILES = 4
#: A cell is water (or wood) when at least this share of its tiles is, so narrow rivers are not lost
WATER_FROM_SHARE = 0.25
WOOD_FROM_SHARE = 0.4
#: The cells are blurred SMOOTH_PASSES times at SMOOTH_PX_PER_CELL px a cell before being drawn
SMOOTH_PX_PER_CELL = 4
SMOOTH_PASSES = 12
#: Trees are joined into woods by growing them this many tiles; woods smaller than WOOD_MIN_TILES are left off
WOOD_GROW = 3
WOOD_MIN_TILES = 120
#: Buildings are joined into a town by growing them this many tiles and shrinking them back by TOWN_SHRINK
TOWN_GROW = 5
TOWN_SHRINK = 3
#: A cluster of buildings smaller than this, in tiles, is no town: a lone farm is left off
TOWN_MIN_TILES = 250
TOWN_HATCH_PX = 7

TOWN_FILL = (*ROOF_WASH, 95)
WATER_FILL = (*WATER_WASH, 150)
WOOD_FILL = (*WOOD_WASH, 80)
SITE_FILL = (120, 160, 70, 70)
SITE_HOVER_FILL = (120, 170, 70, 130)
SITE_LINE = (70, 100, 40)
OWNED_FILL = (*GOLD_INK, 150)

#: How far under the river's middle its word is written, in px
RIVER_WORD_BELOW_PX = 22
HALO = (240, 226, 196)

TOWN_WORD = "The Town"
RIVER_WORD = "The River"
BAY_WORD = "The Bay"


def _font(name: str, size: int) -> pygame.font.Font:
    try:
        return pygame.font.Font(os.path.join(FONTS_PATH, name), size)
    except Exception:
        return pygame.font.SysFont("times new roman", size)


# -- the sites -------------------------------------------------------------------------------


@dataclass
class LandSite:
    """A stretch of land the town sells in plots (one of the farm's ``LandConfig.sites``)."""
    key: str
    name: str
    about: str
    land: object                 # sim.farm.land.Land
    config: object               # sim.farm.config.SiteConfig

    def rect_tiles(self) -> Tuple[int, int, int, int]:
        return self.land.grid_rect_tiles(self.config)

    def plots_total(self) -> int:
        return self.config.columns * self.config.rows

    def plots_owned(self) -> int:
        return len(self.land.owned_in(self.config))


def land_sites(game) -> List[LandSite]:
    """The sites with land for sale, numbered in the farm data file's order (land west of town, by the wood,
    across the river)."""
    farm = getattr(game, "farm", None)
    if farm is None:
        return []
    land = farm.land
    return [LandSite(site.key, site.name or "Farm Land", site.about, land, site) for site in land.sites]


def open_land_office(game_state: 'GameState') -> None:
    game_state.active_house_menu = None
    game_state.info_window = LandOfficeWindow(game_state.screen, game_state)


# -- the sketch ------------------------------------------------------------------------------


@dataclass
class Sketch:
    """The country drawn roughly, ``size`` px square, and where its words go (px on it)."""
    surface: pygame.Surface
    water: pygame.Mask
    town: pygame.Mask
    wood: pygame.Mask
    labels: List[Tuple[str, Tuple[int, int], str]]     # (text, centre, "land" or "water")


def _tile_mask(tiles: Iterable[Tuple[int, int]], size: Tuple[int, int]) -> pygame.Mask:
    mask = pygame.Mask(size)
    w, h = size
    for x, y in tiles:
        if 0 <= x < w and 0 <= y < h:
            mask.set_at((x, y))
    return mask


def generalise(mask: pygame.Mask, size: int, from_share: float) -> pygame.Mask:
    """A mask (one bit a tile) shrunk to cells of GENERAL_TILES, kept where ``from_share`` of a cell is set,
    and smoothed up to ``size`` px square: its shape, without its detail."""
    w, h = mask.get_size()
    coarse = (max(1, w // GENERAL_TILES), max(1, h // GENERAL_TILES))
    full = mask.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 255))
    small = pygame.transform.smoothscale(full, coarse)
    level = max(1, min(255, round(255 * (1 - from_share)) + 1))
    cells = pygame.mask.from_threshold(small, (255, 255, 255, 255), (level, level, level, 255))
    cells_surface = cells.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 255))
    # Blurred at a few px a cell, so the cells' stair steps round off into a coastline
    middle = pygame.transform.smoothscale(cells_surface, (coarse[0] * SMOOTH_PX_PER_CELL,
                                                          coarse[1] * SMOOTH_PX_PER_CELL))
    for _ in range(SMOOTH_PASSES):
        middle = _box_blur(middle)
    big = pygame.transform.smoothscale(middle, (size, size))
    return pygame.mask.from_threshold(big, (255, 255, 255, 255), (128, 128, 128, 255))


def _box_blur(surface: pygame.Surface) -> pygame.Surface:
    """Each pixel the mean of its 3x3 neighbourhood (to within a few levels), the edges held."""
    ninth = surface.copy()
    ninth.fill((28, 28, 28), special_flags=pygame.BLEND_MULT)
    out = pygame.Surface(surface.get_size())
    out.fill((0, 0, 0))
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            out.blit(ninth, (dx, dy), special_flags=pygame.BLEND_ADD)
    return out


def tree_tiles(stems: Iterable[Tuple[int, int]], size: Tuple[int, int]) -> pygame.Mask:
    """The woods, one bit a tile: the ground near trees standing together, lone trees left out."""
    grown = dilate(_tile_mask(stems, size), WOOD_GROW)
    kept = pygame.Mask(size)
    for part in grown.connected_components(WOOD_MIN_TILES):
        kept.draw(part, (0, 0))
    return kept


def town_tiles(buildings: Iterable[Tuple[int, int, int, int]], size: Tuple[int, int]) -> pygame.Mask:
    """The ground of the town, one bit a tile: buildings (x, y, w, h in tiles) close together joined into
    one, small clusters (a lone farm) left out."""
    mask = pygame.Mask(size)
    for x, y, w, h in buildings:
        block = pygame.Mask((max(1, w), max(1, h)), fill=True)
        mask.draw(block, (x, y))
    joined = erode(dilate(mask, TOWN_GROW), TOWN_SHRINK)
    kept = pygame.Mask(size)
    for part in joined.connected_components(TOWN_MIN_TILES):
        kept.draw(part, (0, 0))
    return kept


def _largest_centre(mask: pygame.Mask) -> Optional[Tuple[int, int]]:
    """A set point of the largest part of a mask, the nearest to that part's middle."""
    parts = mask.connected_components()
    if not parts:
        return None
    part = max(parts, key=lambda m: m.count())
    cx, cy = part.centroid()
    if part.get_at((cx, cy)):
        return cx, cy
    best, best_d = None, None
    for rect in part.get_bounding_rects():
        for y in range(rect.top, rect.bottom, 2):
            for x in range(rect.left, rect.right, 2):
                if part.get_at((x, y)):
                    d = (x - cx) ** 2 + (y - cy) ** 2
                    if best_d is None or d < best_d:
                        best, best_d = (x, y), d
    return best


def build_sketch(size: int, tiles: Tuple[int, int], water_tiles: Set[Tuple[int, int]],
                 river_tiles: Set[Tuple[int, int]], buildings: Iterable[Tuple[int, int, int, int]],
                 trees: Iterable[Tuple[int, int]] = (), bay_at: Optional[Tuple[float, float]] = None) -> Sketch:
    """The sketch of a map ``tiles`` large, ``size`` px square.

    ``bay_at`` is where the bay's word goes, in tiles; ``trees`` the tiles trees stand on.
    """
    per_tile = size / tiles[0]
    water = generalise(_tile_mask(water_tiles, tiles), size, WATER_FROM_SHARE)
    town = generalise(town_tiles(buildings, tiles), size, 0.5)
    town.erase(water, (0, 0))
    woods = generalise(tree_tiles(trees, tiles), size, WOOD_FROM_SHARE)
    woods.erase(water, (0, 0))
    woods.erase(dilate(town, 3), (0, 0))

    labels: List[Tuple[str, Tuple[int, int], str]] = []
    centre = _largest_centre(town)
    if centre is not None:
        labels.append((TOWN_WORD, centre, "land"))
    river = _largest_centre(_tile_mask(river_tiles, tiles)) if river_tiles else None
    if river is not None:
        labels.append((RIVER_WORD, (round((river[0] + 0.5) * per_tile), round((river[1] + 0.5) * per_tile)),
                       "water"))
    if bay_at is not None:
        labels.append((BAY_WORD, (round(bay_at[0] * per_tile), round(bay_at[1] * per_tile)), "water"))
    return Sketch(_paint(size, water, town, woods), water, town, woods, labels)


def _wash(mask: pygame.Mask, colour) -> pygame.Surface:
    return mask.to_surface(setcolor=colour, unsetcolor=(0, 0, 0, 0))


def _paint(size: int, water: pygame.Mask, town: pygame.Mask, woods: pygame.Mask) -> pygame.Surface:
    surface = pygame.Surface((size, size), pygame.SRCALPHA)
    surface.blit(_wash(woods, WOOD_FILL), (0, 0))
    # Little trees dotted over the woods, the same every time
    step = 16
    for y in range(step // 2, size, step):
        for x in range((y // step % 2) * step // 2 + step // 4, size, step):
            if woods.get_at((x, y)) and woods.get_at((x, min(size - 1, y + 6))):
                pygame.draw.circle(surface, (*INK_FADED, 150), (x, y), 4, 1)
                pygame.draw.line(surface, (*INK_FADED, 150), (x, y + 4), (x, y + 7))
    # Water: a wash, its shore inked, a second line a little way out as on old maps
    surface.blit(_wash(water, WATER_FILL), (0, 0))
    ripple = rim_band(erode(water, 6), 1)
    surface.blit(_wash(ripple, (*WATER_LINE, 70)), (0, 0))
    surface.blit(_wash(rim_band(water, 2), (*WATER_LINE, 220)), (0, 0))
    # The town: hatched carmine, its edge inked
    hatch = pygame.Surface((size, size), pygame.SRCALPHA)
    hatch.fill(TOWN_FILL)
    for offset in range(-size, size, TOWN_HATCH_PX):
        pygame.draw.line(hatch, (*INK_FADED, 160), (offset, size), (offset + size, 0), 1)
    hatch.blit(_wash(town, (255, 255, 255, 255)), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surface.blit(hatch, (0, 0))
    surface.blit(_wash(rim_band(town, 2), (*INK, 230)), (0, 0))
    return surface


def rim_band(mask: pygame.Mask, width: int) -> pygame.Mask:
    """The band ``width`` px wide just inside a mask's edge."""
    band = mask.copy()
    band.erase(erode(mask, width), (0, 0))
    return band


_sketches: Dict[Tuple[int, int], Sketch] = {}


def sketch_of(game, size: int) -> Optional[Sketch]:
    """The game's map sketched, made once per map and size."""
    game_map = getattr(game, "game_map", None)
    plan = getattr(game, "town_plan", None)
    if game_map is None or plan is None:
        return None
    tmx = game_map.tmx_map
    key = (id(tmx), size)
    if key not in _sketches:
        from ...models.ambience import split_water
        tiles = (tmx.tmx_data.width, tmx.tmx_data.height)
        tile = tmx.tile_size
        marks = plan.landmarks()
        buildings = []
        for b in marks.buildings:
            if getattr(b.house, "farm_id", None) is not None:
                continue            # the player's own farm is not the town
            r = b.footprint
            buildings.append((r.left // tile, r.top // tile, max(1, r.width // tile), max(1, r.height // tile)))
        _, river = split_water(tmx.water_tiles, *tiles)
        bay = next((r.position for r in marks.regions if r.style == "water"), None)
        bay_at = (bay[0] / tile, bay[1] / tile) if bay else None
        trees = [(int(t.x // tile), int(t.y // tile) - 1) for t in tmx.trees]
        _sketches[key] = build_sketch(size, tiles, tmx.water_tiles, river, buildings, trees, bay_at)
    return _sketches[key]


# -- the window ------------------------------------------------------------------------------


class LandOfficeWindow:
    """The sheet of land for sale, in the middle of the screen."""

    def __init__(self, screen: pygame.Surface, game_state: 'GameState') -> None:
        self.screen = screen
        self.game_state = game_state
        self.title_font = _font("Medici Text.ttf", TITLE_SIZE)
        self.head_font = _font("Medici Text.ttf", HEAD_SIZE)
        self.text_font = _font("Augusta.ttf", TEXT_SIZE)
        self.label_font = _font("Augusta.ttf", LABEL_SIZE)
        self.small_font = _font("RomanAntique.ttf", 16)
        self.button_font = _font("RomanAntique.ttf", BUTTON_SIZE)
        self.sites = land_sites(game_state.game)
        self.blank = framed_sheet(SHEET_SIZE)
        total_w = SCREEN_WIDTH + SIDEBAR_WIDTH
        self.panel = self.blank.get_rect(center=(total_w // 2, SCREEN_HEIGHT // 2))
        self.sketch_rect = pygame.Rect(PAD, SKETCH_TOP, SKETCH_SIZE, SKETCH_SIZE)
        self.sketch = sketch_of(game_state.game, SKETCH_SIZE)
        self._page = self._make_page()
        #: What can be clicked, as last drawn, in the sheet's own px: (rect, site key or "close")
        self._hot: List[Tuple[pygame.Rect, str]] = []

    # -- where things are -------------------------------------------------------------

    def _per_tile(self) -> float:
        game_map = getattr(self.game_state.game, "game_map", None)
        tiles = game_map.tmx_map.tmx_data.width if game_map is not None else 300
        return SKETCH_SIZE / tiles

    def site_rect(self, site: LandSite) -> pygame.Rect:
        """The site on the sketch, in the sheet's px."""
        k = self._per_tile()
        x, y, w, h = site.rect_tiles()
        return pygame.Rect(self.sketch_rect.x + round(x * k), self.sketch_rect.y + round(y * k),
                           max(6, round(w * k)), max(6, round(h * k)))

    def card_rect(self, index: int) -> pygame.Rect:
        left = self.sketch_rect.right + 36
        return pygame.Rect(left, SKETCH_TOP + 44 + index * (CARD_H + CARD_GAP), SHEET_SIZE[0] - PAD - left, CARD_H)

    def button_rect(self, key: str) -> Optional[pygame.Rect]:
        """A button (a site's key, or "close") on the screen, as last drawn (for the tests)."""
        if not self._hot:
            self._draw_sheet((-1, -1))
        for rect, what in self._hot:
            if what == key and rect.width > 0:
                return rect.move(self.panel.topleft)
        return None

    def _site_at(self, local: Tuple[int, int]) -> Optional[LandSite]:
        for site in self.sites:
            if self.site_rect(site).inflate(8, 8).collidepoint(local):
                return site
        return None

    # -- input --------------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                _close_dialog(self.game_state)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and len(self.sites) == 1:
                self.choose(self.sites[0])

    def handle_click(self, pos: Tuple[int, int]) -> bool:
        if not self.panel.collidepoint(pos):
            _close_dialog(self.game_state)
            return True
        local = (pos[0] - self.panel.left, pos[1] - self.panel.top)
        if not self._hot:
            self._draw_sheet(local)
        for rect, what in self._hot:
            if rect.collidepoint(local):
                if what == "close":
                    _close_dialog(self.game_state)
                else:
                    self.choose(next(s for s in self.sites if s.key == what))
                return True
        site = self._site_at(local)
        if site is not None:
            self.choose(site)
        return True

    def choose(self, site: LandSite) -> None:
        """Put the sheet away and look at the site's plots in the build mode."""
        from .farm_build_mode import open_build_mode
        self.game_state.info_window = None
        self.game_state.active_house_menu = None
        open_build_mode(self.game_state, choose_land=True, site=site.key)

    # -- drawing ------------------------------------------------------------------------------

    def _make_page(self) -> pygame.Surface:
        """The sheet with what does not change while it is open: titles and the sketch."""
        page = self.blank.copy()
        sheet = page.get_rect()
        title = self.title_font.render("Land for Sale", True, INK)
        page.blit(title, title.get_rect(center=(sheet.centerx, PAD + 10)))
        sub = self.text_font.render("The town clerk's sketch of the country, the land the town sells marked on it.",
                                    True, INK_FADED)
        page.blit(sub, sub.get_rect(center=(sheet.centerx, PAD + 46)))
        frame = self.sketch_rect
        if self.sketch is not None:
            page.blit(self.sketch.surface, frame.topleft)
            for text, (x, y), style in self.sketch.labels:
                colour = WATER_LINE if style == "water" else INK
                if text == RIVER_WORD:
                    y += RIVER_WORD_BELOW_PX           # beside the river, not on its line
                label = _haloed(text, self.label_font, colour)
                spot = label.get_rect(center=(frame.x + x, frame.y + y)).clamp(frame.inflate(-8, -8))
                page.blit(label, spot)
        pygame.draw.rect(page, INK, frame.inflate(6, 6), 2)
        pygame.draw.rect(page, INK_FADED, frame.inflate(14, 14), 1)
        north = self.button_font.render("N", True, INK)
        nx, ny = frame.right - 26, frame.top + 18
        pygame.draw.polygon(page, INK, [(nx, ny - 10), (nx - 7, ny + 10), (nx, ny + 5), (nx + 7, ny + 10)])
        page.blit(north, north.get_rect(midtop=(nx, ny + 12)))
        heading = self.head_font.render("Sites", True, INK)
        page.blit(heading, (self.card_rect(0).x, SKETCH_TOP))
        return page

    def _draw_sites(self, page: pygame.Surface, hovered: Optional[str]) -> None:
        overlay = pygame.Surface(page.get_size(), pygame.SRCALPHA)
        k = self._per_tile()
        for site in self.sites:
            rect = self.site_rect(site)
            overlay.fill(SITE_HOVER_FILL if site.key == hovered else SITE_FILL, rect)
            for plot in site.land.owned_in(site.config):
                x, y, w, h = site.land.plot_rect_tiles(plot)
                overlay.fill(OWNED_FILL, pygame.Rect(self.sketch_rect.x + round(x * k),
                                                     self.sketch_rect.y + round(y * k),
                                                     max(1, round(w * k)), max(1, round(h * k))))
        page.blit(overlay, (0, 0))
        for number, site in enumerate(self.sites, start=1):
            rect = self.site_rect(site)
            line = GOLD_INK if site.key == hovered else SITE_LINE
            _dashed_rect(page, line, rect, 3 if site.key == hovered else 2)
            seal = (rect.right + 4, rect.top - 4)
            pygame.draw.circle(page, RED_INK, seal, 13)
            pygame.draw.circle(page, INK, seal, 13, 1)
            figure = self.head_font.render(str(number), True, (250, 238, 210))
            page.blit(figure, figure.get_rect(center=(seal[0], seal[1] + 1)))

    def _draw_player(self, page: pygame.Surface) -> None:
        game_map = getattr(self.game_state.game, "game_map", None)
        player = getattr(game_map, "map_player", None)
        if player is None:
            return
        tile = game_map.tmx_map.tile_size
        k = self._per_tile()
        fx, fy = player.feet
        spot = (self.sketch_rect.x + round(fx / tile * k), self.sketch_rect.y + round(fy / tile * k))
        if not self.sketch_rect.collidepoint(spot):
            return
        pygame.draw.circle(page, (250, 238, 210), spot, 7)
        pygame.draw.circle(page, RED_INK, spot, 5)
        label = self.small_font.render("You", True, RED_INK)
        page.blit(label, label.get_rect(midleft=(spot[0] + 9, spot[1])))

    def _draw_card(self, page: pygame.Surface, index: int, site: LandSite, hovered: Optional[str],
                   mouse: Tuple[int, int]) -> None:
        card = self.card_rect(index)
        lit = site.key == hovered
        pygame.draw.rect(page, (236, 214, 170) if lit else (228, 206, 162), card, border_radius=6)
        pygame.draw.rect(page, GOLD_INK if lit else INK_FADED, card, 2, border_radius=6)
        seal = (card.x + 26, card.y + 28)
        pygame.draw.circle(page, RED_INK, seal, 15)
        figure = self.head_font.render(str(index + 1), True, (250, 238, 210))
        page.blit(figure, figure.get_rect(center=(seal[0], seal[1] + 1)))
        page.blit(self.head_font.render(site.name, True, INK), (card.x + 52, card.y + 14))
        land = site.land
        total, owned = site.plots_total(), site.plots_owned()
        for_sale = total - owned
        lines = _wrap(site.about, self.text_font, card.width - 36) + [
                 f"{for_sale} of {total} plots for sale" + (f", {owned} yours" if owned else "")]
        y = card.y + 48
        for text in lines:
            page.blit(self.text_font.render(text, True, INK), (card.x + 18, y))
            y += self.text_font.get_linesize()
        button = pygame.Rect(0, 0, 170, BUTTON_H)
        button.bottomright = (card.right - 14, card.bottom - 10)
        # The price on the button's row, left of it
        price = f"Next plot: {land.price():.0f} coins" if for_sale else "All of it is yours"
        words = self.text_font.render(price, True, RUBRIC if for_sale else INK)
        page.blit(words, words.get_rect(midleft=(card.x + 18, button.centery)))
        draw_button(page, button, "View the plots", self.button_font, button.collidepoint(mouse), True)
        self._hot.append((button, site.key))

    def _draw_sheet(self, mouse: Tuple[int, int]) -> pygame.Surface:
        page = self._page.copy()
        self._hot = []
        hovered = None
        site = self._site_at(mouse)
        if site is not None:
            hovered = site.key
        for index, s in enumerate(self.sites):
            if self.card_rect(index).collidepoint(mouse):
                hovered = s.key
        self._draw_sites(page, hovered)
        self._draw_player(page)
        for index, s in enumerate(self.sites):
            self._draw_card(page, index, s, hovered, mouse)
        if not self.sites:
            page.blit(self.text_font.render("The town has no land for sale.", True, INK),
                      (self.card_rect(0).x, self.card_rect(0).y))
        close = pygame.Rect(0, 0, 150, BUTTON_H)
        close.bottomright = (SHEET_SIZE[0] - PAD, SHEET_SIZE[1] - PAD + 6)
        draw_button(page, close, "Close", self.button_font, close.collidepoint(mouse), True)
        self._hot.append((close, "close"))
        hint = self.small_font.render("Choose a site on the sketch or its card to look at its plots and buy them.",
                                      True, INK_FADED)
        page.blit(hint, hint.get_rect(bottomleft=(self.card_rect(0).x, close.top - 14)))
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


def _wrap(text: str, font: pygame.font.Font, width: int) -> List[str]:
    lines: List[str] = []
    for word in text.split():
        if lines and font.size(lines[-1] + " " + word)[0] <= width:
            lines[-1] += " " + word
        else:
            lines.append(word)
    return lines


def _haloed(text: str, font: pygame.font.Font, colour) -> pygame.Surface:
    """Text with a ring of paper round it, so it reads over the washes and lines."""
    halo = font.render(text, True, HALO)
    out = pygame.Surface((halo.get_width() + 4, halo.get_height() + 4), pygame.SRCALPHA)
    for dx in (0, 2, 4):
        for dy in (0, 2, 4):
            if (dx, dy) != (2, 2):
                out.blit(halo, (dx, dy))
    out.blit(font.render(text, True, colour), (2, 2))
    return out


def _dashed_rect(surface: pygame.Surface, colour, rect: pygame.Rect, width: int, dash: int = 7) -> None:
    """A rectangle's outline in dashes, as land marked out on a plan."""
    for (x0, y0), (x1, y1) in ((rect.topleft, rect.topright), (rect.topright, rect.bottomright),
                               (rect.bottomright, rect.bottomleft), (rect.bottomleft, rect.topleft)):
        length = max(abs(x1 - x0), abs(y1 - y0))
        for start in range(0, length, dash * 2):
            end = min(length, start + dash)
            a = (x0 + (x1 - x0) * start / length, y0 + (y1 - y0) * start / length)
            b = (x0 + (x1 - x0) * end / length, y0 + (y1 - y0) * end / length)
            pygame.draw.line(surface, colour, a, b, width)
