"""The town plan module: an old paper plan of the town and its surroundings.

``TownPlan`` is owned by ``Game`` and shown wherever a side of the screen is
set to the ``"building"`` view. It draws into whatever module rect it is
given, zooms with the mouse wheel towards the cursor and is moved by
dragging. Its parts:

- ``terrain``   reads the kinds of ground off the map's tiles,
- ``landmarks`` decides what each building is and where names go,
- ``engraving`` inks the unchanging plan, once per zoom level,
- ``ornaments`` draws frame, title, compass, scale, legend and labels,
- ``farm_plan`` draws the player's farm, bought and built while playing,
- ``glyphs``    holds the little drawings shared by plan and legend,
- ``style``     holds the colours and tuning.

Only land the player has explored is charted: the rest is covered with blank
paper, after the game map's fog of war (``models/map_fog.py``), and its names and
buildings cannot be pointed at. With the debug overlay on, a switch on the
sheet shows all of it instead, until switched back.
"""

from typing import Dict, List, Optional, Set, Tuple

import pygame

from . import glyphs, ornaments
from .engraving import engrave
from .farm_plan import FarmPlan
from .landmarks import MAJOR_KINDS, MINOR_KINDS, Landmarks, PlanBuilding, gather
from ...paper import draw_paper, prepare_paper
from .style import (
    DETAIL_LABEL_LEVEL, FONT_PLAIN, FONT_SCRIPT, GOLD_INK, INK, INK_FADED,
    PAPER, UNCHARTED_TINT, WATER_LINE, ZOOM_LEVELS,
)
from .terrain import Ground
from ....config import settings_store
from ....models.intro import SHOP_NAME, is_found_shop

#: How long a fishing spot's mark is drawn, in screen pixels at every zoom level
FISH_MARK_LENGTH = 20
#: How big the chopping stump's mark is drawn, in screen pixels at every zoom level
STUMP_MARK_SIZE = 20

#: The paper a shade darker, as for land not explored yet. Paper made from a
#: darker base darkens its grain and browning with it, so this is the plain
#: sheet times UNCHARTED_TINT without multiplying the screen every frame.
UNCHARTED_PAPER = tuple(p * t // 255 for p, t in zip(PAPER, UNCHARTED_TINT))


class TownPlan:
    """The plan of the town, drawn as on old paper."""

    def __init__(self, game_map) -> None:
        """
        Args:
            game_map: The game's ``GameMap``; the plan follows its player
                and, while the map is shown too, its camera.
        """
        self.game_map = game_map
        tmx = game_map.tmx_map
        self.world_size: Tuple[int, int] = (tmx.width * tmx.tile_size, tmx.height * tmx.tile_size)
        self.level: int = 0
        #: World point shown at the middle of the plan
        self.center: List[float] = [self.world_size[0] / 2, self.world_size[1] / 2]

        #: Where the plan was drawn this frame; None while it is not shown
        self.view_rect: Optional[pygame.Rect] = None
        self._inner: Optional[pygame.Rect] = None
        self._dragging: bool = False

        #: Chosen on the debug switch: show all land, explored or not
        self.reveal_all: bool = False
        # The switch, laid out each frame while the debug overlay is on
        self._debug: bool = False
        self._fog_switch: Optional[pygame.Rect] = None
        self._fog_switch_rows: List[pygame.Rect] = []

        # The legend: which corner it keeps (LEGEND_SPOTS), or where the
        # player dragged it (offset from the inner frame's top left), the
        # latter forgotten whenever the plan is opened again
        self._legend = pygame.Rect((0, 0), ornaments.legend_size())
        self._legend_spot: int = 0
        self._legend_offset: Optional[Tuple[int, int]] = None
        self._dragging_legend: bool = False
        self._drawn_last_frame: bool = False

        # Built by prepare() while the game loads, or else on first sight
        self._ground: Optional[Ground] = None
        self._marks: Optional[Landmarks] = None
        self._engraved: Dict[int, pygame.Surface] = {}
        #: The player's farm, drawn over the engraving (it changes while playing)
        self._farm = FarmPlan()
        # The darker paper under the module, redone only when moved or resized
        self._blank_paper: Optional[pygame.Surface] = None
        self._blank_paper_key: Optional[Tuple] = None

    # --- Frame bookkeeping ------------------------------------------------

    def begin_frame(self) -> None:
        """Forget last frame's place; ``draw`` sets it again if still shown."""
        self._drawn_last_frame = self.view_rect is not None
        self.view_rect = None
        self._inner = None

    # --- Geometry -----------------------------------------------------------

    @property
    def px_per_tile(self) -> float:
        return ZOOM_LEVELS[self.level]

    @property
    def scale(self) -> float:
        """Screen pixels per world pixel."""
        return self.px_per_tile / self.game_map.tmx_map.tile_size

    def world_to_screen(self, x: float, y: float) -> Tuple[float, float]:
        s = self.scale
        return (self._inner.centerx + (x - self.center[0]) * s,
                self._inner.centery + (y - self.center[1]) * s)

    def screen_to_world(self, x: float, y: float) -> Tuple[float, float]:
        s = self.scale
        return (self.center[0] + (x - self._inner.centerx) / s,
                self.center[1] + (y - self._inner.centery) / s)

    def _rect_to_screen(self, rect: pygame.Rect) -> pygame.Rect:
        left, top = self.world_to_screen(rect.left, rect.top)
        s = self.scale
        return pygame.Rect(round(left), round(top), max(1, round(rect.width * s)), max(1, round(rect.height * s)))

    def _clamp(self) -> None:
        """Keep the land filling the view, or centred when it is smaller."""
        s = self.scale
        for axis, view_len in ((0, self._inner.width), (1, self._inner.height)):
            world_len = self.world_size[axis]
            if world_len * s <= view_len:
                self.center[axis] = world_len / 2
            else:
                half = view_len / 2 / s
                self.center[axis] = max(half, min(world_len - half, self.center[axis]))

    # --- Input ----------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Zoom and drag the plan. Returns True when the event was used."""
        if self._inner is None:
            self._dragging = False
            self._dragging_legend = False
            return False

        if self._dragging_legend:
            if event.type == pygame.MOUSEMOTION:
                if not event.buttons[0]:
                    self._dragging_legend = False
                    return False
                self._move_legend(event.rel)
                return True
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self._dragging_legend = False
                return True

        if event.type == pygame.MOUSEWHEEL:
            pos = pygame.mouse.get_pos()
            if self._inner.collidepoint(pos):
                self._zoom(1 if event.y > 0 else -1, pos)
                return True
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._fog_switch is not None and self._fog_switch.collidepoint(event.pos):
                for (_, value), row in zip(ornaments.FOG_SWITCH_OPTIONS, self._fog_switch_rows):
                    if row.collidepoint(event.pos):
                        self.reveal_all = value
                return True
            if self._legend.collidepoint(event.pos):
                # Picked up where it is now, wherever it was put
                self._legend_offset = (self._legend.x - self._inner.x, self._legend.y - self._inner.y)
                self._dragging_legend = True
                return True
            if self._inner.collidepoint(event.pos):
                self._dragging = True
                return True
        elif event.type == pygame.MOUSEMOTION and self._dragging:
            if not event.buttons[0]:
                # Released while something else had the mouse
                self._dragging = False
                return False
            s = self.scale
            self.center[0] -= event.rel[0] / s
            self.center[1] -= event.rel[1] / s
            self._clamp()
            return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self._dragging:
            self._dragging = False
            return True
        return False

    def _zoom(self, step: int, anchor: Tuple[int, int]) -> None:
        """Change level, keeping the spot under the cursor where it is."""
        level = max(0, min(len(ZOOM_LEVELS) - 1, self.level + step))
        if level == self.level:
            return
        world = self.screen_to_world(*anchor)
        self.level = level
        s = self.scale
        self.center[0] = world[0] - (anchor[0] - self._inner.centerx) / s
        self.center[1] = world[1] - (anchor[1] - self._inner.centery) / s
        self._clamp()

    # --- Drawing ----------------------------------------------------------------

    def prepare(self) -> None:
        """Build everything the plan needs up front: ground, landmarks, every zoom level, its paper.

        Done while the game loads, so opening the plan or zooming it for the
        first time does not stall the game (all of it together is about half
        a second, and some 40 MB for the engraved levels).
        """
        self._ensure_built()
        for level in range(len(ZOOM_LEVELS)):
            self._plan_at(level)
        prepare_paper(PAPER, UNCHARTED_PAPER)

    def _ensure_built(self) -> None:
        if self._ground is not None:
            return
        tmx = self.game_map.tmx_map
        self._ground = Ground(tmx.tmx_data)
        water = self._ground.masks((tmx.width, tmx.height))["water"]
        self._marks = gather(tmx, water)

    def landmarks(self):
        """The buildings and place names the plan read off the map (for the land office's sketch)."""
        self._ensure_built()
        return self._marks

    def ground_masks(self, size: Tuple[int, int]) -> Dict[str, pygame.Mask]:
        """Masks of the kinds of ground ("water", "sand", "road", "plaza", "wood"), *size* large (for the wet ground)."""
        self._ensure_built()
        return self._ground.masks(size)

    def trodden_tiles(self) -> Set[Tuple[int, int]]:
        """The map's tiles of road and paving, as the plan reads them off the ground (for the puddles)."""
        self._ensure_built()
        tmx = self.game_map.tmx_map
        size = (tmx.width * 2, tmx.height * 2)   # two pixels a tile, so a narrow road is not averaged away
        masks = self._ground.masks(size)
        trodden = masks["road"].copy()
        trodden.draw(masks["plaza"], (0, 0))
        # Down to a pixel a tile: a tile is trodden if any of its pixels is
        shrunk = pygame.transform.smoothscale(
            trodden.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 255)), (tmx.width, tmx.height))
        per_tile = pygame.mask.from_threshold(shrunk, (255, 255, 255, 255), (192, 192, 192, 255))
        return {(x, y) for y in range(tmx.height) for x in range(tmx.width) if per_tile.get_at((x, y))}

    def _plan_at(self, level: int) -> pygame.Surface:
        if level not in self._engraved:
            self._engraved[level] = engrave(self.game_map.tmx_map, self._ground, self._marks, ZOOM_LEVELS[level])
        return self._engraved[level]

    def draw(self, screen: pygame.Surface, rect: pygame.Rect, game_state) -> None:
        """Draw the plan into ``rect``."""
        self._ensure_built()
        self._debug = bool(settings_store.get("show_map_debug"))
        if not self._drawn_last_frame:
            # Opened again: the legend goes back to its own corner
            self._legend_offset = None
            self._legend_spot = 0
            self._dragging_legend = False
        self.view_rect = rect
        self._inner = inner = ornaments.frame_inner(rect)
        self._clamp()

        plan = self._plan_at(self.level)
        land = plan.get_rect(topleft=(round(inner.centerx - self.center[0] * self.scale),
                                      round(inner.centery - self.center[1] * self.scale)))
        # The paper's grain is pinned to the land, so it moves when dragged
        draw_paper(screen, rect, land.topleft)
        blank_paper = self._uncharted_paper(rect, inner, land.topleft)

        old_clip = screen.get_clip()
        screen.set_clip(inner)
        screen.blit(plan, land)
        ornaments.neat_line(screen, land)

        # Sheet furniture is laid out first: names keep clear of it, and
        # what lies under it cannot be pointed at
        taken = self._ornament_rects(inner)

        farm = self._farm_of(game_state)
        tile = self.game_map.tmx_map.tile_size
        mouse = pygame.mouse.get_pos()
        hovered = hovered_mark = None
        if (not self._dragging and inner.collidepoint(mouse) and not game_state.info_window
                and pygame.Rect(mouse, (1, 1)).collidelist(taken) < 0):
            hovered_mark = self._minigame_mark_at(mouse)
            if hovered_mark is None:
                hovered_mark = FarmPlan.at(farm, self.screen_to_world(*mouse), self.scale, tile, game_state.date)
            hovered = None if hovered_mark else self._building_at(mouse)

        self._draw_live_buildings(screen, game_state, hovered)
        if not self._showing_all:
            self._cover_unexplored(screen, inner, blank_paper)
        # The player's own land is on the plan whether walked over or not: they hold its deed
        self._farm.draw(screen, farm, land.topleft, self.scale, ZOOM_LEVELS[self.level], tile)
        self._draw_minigame_marks(screen)
        if game_state.is_map_visible:
            self._draw_camera_view(screen)

        # The stump stands beside the woodcutter's hut: its name must not be written over the mark
        stump_mark = self._stump_mark()
        if stump_mark is not None:
            taken.append(stump_mark)
        self._draw_labels(screen, inner, taken)
        player = self.game_map.map_player
        ornaments.player_mark(screen, self.world_to_screen(player.x + player.width / 2, player.y + player.height),
                              pygame.time.get_ticks() / 1000.0)
        screen.set_clip(old_clip)

        ornaments.frame(screen, rect)
        self._draw_ornaments(screen, inner, taken)

        if hovered is not None:
            if self._is_shop_storage(hovered, game_state):
                ornaments.tooltip(screen, mouse, SHOP_NAME, "Your storage", inner)
            else:
                ornaments.tooltip(screen, mouse, hovered.name, hovered.describe(), inner)
        elif hovered_mark is not None:
            ornaments.tooltip(screen, mouse, *hovered_mark, inner)

    def _draw_minigame_marks(self, screen: pygame.Surface) -> None:
        """Mark the explored places where a minigame is played: the fishing spots and the chopping stump."""
        tmx = self.game_map.tmx_map
        for spot in tmx.fishing_spots:
            if self._explored((spot.x, spot.y)):
                glyphs.fish(screen, self.world_to_screen(spot.x, spot.y), FISH_MARK_LENGTH)
        stump_mark = self._stump_mark()
        if stump_mark is not None:
            glyphs.chopping_stump(screen, stump_mark.center, STUMP_MARK_SIZE)

    def _stump_mark(self) -> Optional[pygame.Rect]:
        """Where the chopping stump's mark goes on the screen; None while the stump is unexplored."""
        stump = self.game_map.tmx_map.chopping_stump
        if stump is None or not self._explored(stump.collision_rect.center):
            return None
        mark = pygame.Rect(0, 0, STUMP_MARK_SIZE + 4, STUMP_MARK_SIZE + 4)
        mark.center = self.world_to_screen(*stump.collision_rect.center)
        return mark

    def _minigame_mark_at(self, pos: Tuple[int, int]) -> Optional[Tuple[str, str]]:
        """The title and detail of the explored minigame's mark under this point of the screen, if any."""
        tmx = self.game_map.tmx_map
        for spot in tmx.fishing_spots:
            x, y = self.world_to_screen(spot.x, spot.y)
            if abs(pos[0] - x) <= FISH_MARK_LENGTH / 2 + 2 and abs(pos[1] - y) <= FISH_MARK_LENGTH / 3 \
                    and self._explored((spot.x, spot.y)):
                return spot.name, "Fishing spot" if spot.boat is None else "Fishing spot, from the boat"
        stump_mark = self._stump_mark()
        if stump_mark is not None and stump_mark.collidepoint(pos):
            return "Chopping Stump", "Chop wood here, once a day"
        return None

    def _building_at(self, pos: Tuple[int, int]) -> Optional[PlanBuilding]:
        wx, wy = self.screen_to_world(*pos)
        slack = 3 / self.scale  # A few screen pixels of grace around small roofs
        hits = [b for b in self._marks.buildings
                if b.footprint.inflate(slack * 2, slack * 2).collidepoint(wx, wy) and self._explored(b.footprint.center)]
        return min(hits, key=lambda b: b.footprint.width * b.footprint.height) if hits else None

    @property
    def _showing_all(self) -> bool:
        """Whether the debug switch lifts the fog; never without the debug overlay."""
        return self._debug and self.reveal_all

    def _explored(self, world_pos: Tuple[float, float]) -> bool:
        return self._showing_all or self.game_map.map_fog.is_explored(*world_pos)

    def _uncharted_paper(self, rect: pygame.Rect, inner: pygame.Rect, anchor: Tuple[int, int]) -> pygame.Surface:
        """The paper under ``inner`` a shade darker, to cover the land not explored yet with.

        Laid like the sheet itself, grain pinned to ``anchor`` and browned at
        ``rect``'s edges, and kept until the plan is dragged or moved.
        """
        key = (tuple(rect), tuple(inner), anchor)
        if key != self._blank_paper_key:
            sheet = pygame.Surface(rect.size).convert()
            draw_paper(sheet, sheet.get_rect(), (anchor[0] - rect.x, anchor[1] - rect.y), base=UNCHARTED_PAPER)
            self._blank_paper = sheet.subsurface(inner.move(-rect.x, -rect.y))
            self._blank_paper_key = key
        return self._blank_paper

    def _cover_unexplored(self, screen: pygame.Surface, inner: pygame.Rect, blank_paper: pygame.Surface) -> None:
        """Lay blank paper over the land not explored yet, fading in at the edge."""
        left, top = self.screen_to_world(inner.left, inner.top)
        right, bottom = self.screen_to_world(inner.right, inner.bottom)
        veil, origin = self.game_map.map_fog.veil((left, top, right, bottom), self.scale)
        x, y = self.world_to_screen(*origin)
        pos = (round(x), round(y))
        # The white veil times the paper: the paper, as opaque as the land is unknown
        cover = veil.copy()
        cover.blit(blank_paper, (inner.x - pos[0], inner.y - pos[1]), special_flags=pygame.BLEND_RGB_MULT)
        screen.blit(cover, pos)

    @staticmethod
    def _farm_of(game_state):
        """The player's chicken farm (``Game.farm``), or None (no game, as in some tests)."""
        return getattr(getattr(game_state, "game", None), "farm", None)

    @staticmethod
    def _is_shop_storage(building: PlanBuilding, game_state) -> bool:
        """Whether this is the uncle's shop, found: the player's first storage."""
        return is_found_shop(building.house, getattr(getattr(game_state, "game", None), "intro", None))

    def _draw_live_buildings(self, screen: pygame.Surface, game_state, hovered: Optional[PlanBuilding]) -> None:
        """What changes while playing: closed stalls, property owned, hover."""
        for building in self._marks.buildings:
            r = self._rect_to_screen(building.footprint)
            if building.kind == "market" and building.house.is_closed_at(game_state.date):
                # A packed-up stall is covered over and fades into the paper
                glyphs.wash_rect(screen, PAPER, 150, r)
                pygame.draw.line(screen, INK_FADED, r.topleft, r.bottomright)
                pygame.draw.line(screen, INK_FADED, r.bottomleft, r.topright)
            elif ((building.kind in ("warehouse", "dwelling") and getattr(building.house, "is_owned", False))
                  or self._is_shop_storage(building, game_state)):
                pygame.draw.rect(screen, GOLD_INK, r.inflate(6, 6), 2)
        if hovered is not None:
            r = self._rect_to_screen(hovered.footprint).inflate(6, 6)
            pygame.draw.rect(screen, INK, r, 2)

    def _draw_camera_view(self, screen: pygame.Surface) -> None:
        """A dashed frame round what the map module is showing."""
        camera = self.game_map.camera
        tile = self.game_map.tmx_map.tile_size
        factor = round(tile * camera.zoom) / tile
        seen = pygame.Rect(round(camera.x), round(camera.y),
                           round(camera.screen_width / factor), round(camera.screen_height / factor))
        ornaments.dashed_rect(screen, self._rect_to_screen(seen), INK_FADED)

    def _ornament_rects(self, inner: pygame.Rect) -> List[pygame.Rect]:
        """Lay out title, compass, scale and legend; returns the rects they cover."""
        self._cartouche = ornaments.cartouche_rect((inner.left + 16, inner.top + 16))
        radius = 50
        self._compass_center = (inner.right - radius - 26, inner.top + radius + 34)
        compass_box = pygame.Rect(0, 0, 2 * radius + 8, 2 * radius + 40)
        compass_box.center = (self._compass_center[0], self._compass_center[1] - 14)
        self._scale_bar = ornaments.scale_bar_rect((inner.left + 18, inner.bottom - 14), self.px_per_tile)

        taken = [self._cartouche.inflate(8, 8), compass_box, self._scale_bar]
        if self._debug:
            self._fog_switch, self._fog_switch_rows = ornaments.fog_switch_layout(
                (self._cartouche.left, self._cartouche.bottom + 14))
            taken.append(self._fog_switch.inflate(8, 8))
        else:
            self._fog_switch, self._fog_switch_rows = None, []

        self._place_legend(inner, compass_box, self._fog_switch or self._cartouche)
        taken.append(self._legend.inflate(8, 8))
        return taken

    #: How far (screen pixels) the player's mark must keep from the legend's
    #: edge before it moves away, and how much room it wants where it goes;
    #: the gap between the two keeps it from hopping back and forth.
    LEGEND_STAY_CLEAR = 24
    LEGEND_MOVE_CLEAR = 60

    def _legend_spots(self, inner: pygame.Rect, compass_box: pygame.Rect,
                      top_left_box: pygame.Rect) -> List[pygame.Rect]:
        """Where the legend may sit, the first preferred: bottom right, bottom left, under the compass, under the title."""
        size = self._legend.size
        spots = [
            pygame.Rect((0, 0), size), pygame.Rect((0, 0), size),
            pygame.Rect((0, 0), size), pygame.Rect((0, 0), size),
        ]
        spots[0].bottomright = (inner.right - 16, inner.bottom - 16)
        spots[1].bottomleft = (inner.left + 16, self._scale_bar.top - 8)
        spots[2].topright = (inner.right - 16, compass_box.bottom + 8)
        spots[3].topleft = (inner.left + 16, top_left_box.bottom + 8)
        for spot in spots:
            spot.clamp_ip(inner)
        return spots

    def _place_legend(self, inner: pygame.Rect, compass_box: pygame.Rect, top_left_box: pygame.Rect) -> None:
        """Put the legend where the player dragged it, or else in a corner clear of the player's mark."""
        if self._legend_offset is not None:
            self._legend.topleft = (inner.x + self._legend_offset[0], inner.y + self._legend_offset[1])
            self._legend.clamp_ip(inner)
            return

        spots = self._legend_spots(inner, compass_box, top_left_box)
        player = self.game_map.map_player
        mark = self.world_to_screen(player.x + player.width / 2, player.y + player.height)

        def clear(spot: pygame.Rect, margin: int) -> bool:
            return not spot.inflate(2 * margin, 2 * margin).collidepoint(mark)

        if not clear(spots[self._legend_spot], self.LEGEND_STAY_CLEAR):
            for i, spot in enumerate(spots):
                if clear(spot, self.LEGEND_MOVE_CLEAR):
                    self._legend_spot = i
                    break
        elif self._legend_spot != 0 and clear(spots[0], self.LEGEND_MOVE_CLEAR):
            # Back to its own corner once the player has left it well alone
            self._legend_spot = 0
        self._legend.topleft = spots[self._legend_spot].topleft

    def _move_legend(self, rel: Tuple[int, int]) -> None:
        """Drag the legend by ``rel``, keeping it inside the sheet."""
        moved = self._legend.move(rel)
        moved.clamp_ip(self._inner)
        self._legend = moved
        self._legend_offset = (moved.x - self._inner.x, moved.y - self._inner.y)

    def _draw_ornaments(self, screen: pygame.Surface, inner: pygame.Rect, taken: List[pygame.Rect]) -> None:
        ornaments.cartouche(screen, self._cartouche)
        ornaments.compass(screen, self._compass_center, 50)
        ornaments.scale_bar(screen, self._scale_bar.bottomleft, self.px_per_tile)
        ornaments.legend(screen, self._legend)
        if self._fog_switch is not None:
            ornaments.fog_switch(screen, self._fog_switch, self._fog_switch_rows, self.reveal_all)
        ornaments.hint(screen, inner)

    def _draw_labels(self, screen: pygame.Surface, inner: pygame.Rect, taken: List[pygame.Rect]) -> None:
        """Names, the most important first, each only where it fits."""
        grow = self.level * 2
        for region in self._marks.regions:
            if not self._explored(region.position):
                continue
            if region.style == "water":
                surface = ornaments.text(region.text, FONT_SCRIPT, 26 + grow, WATER_LINE, spaced=True)
            else:
                surface = ornaments.text(region.text, FONT_SCRIPT, 24 + grow, INK_FADED)
            ornaments.place_label(screen, surface, [("center", self.world_to_screen(*region.position))], taken, inner)

        if self._marks.market_area is not None and self._explored(self._marks.market_area.center):
            area = self._rect_to_screen(self._marks.market_area)
            surface = ornaments.text("Market Place", FONT_PLAIN, 18 + grow, INK)
            ornaments.place_label(screen, surface, [("midbottom", (area.centerx, area.top - 1)),
                                                    ("midtop", (area.centerx, area.bottom + 1))], taken, inner)

        kinds = MAJOR_KINDS + (MINOR_KINDS if self.level >= DETAIL_LABEL_LEVEL else ())
        named = [b for b in self._marks.buildings if b.kind in kinds and self._explored(b.footprint.center)]
        named.sort(key=lambda b: MAJOR_KINDS.index(b.kind) if b.kind in MAJOR_KINDS else len(MAJOR_KINDS))
        for building in named:
            r = self._rect_to_screen(building.footprint)
            surface = ornaments.text(building.name, FONT_PLAIN, 15 + grow, INK)
            ornaments.place_label(screen, surface, [
                ("midtop", (r.centerx, r.bottom + 2)),
                ("midbottom", (r.centerx, r.top - 2)),
                ("midleft", (r.right + 4, r.centery)),
                ("midright", (r.left - 4, r.centery)),
            ], taken, inner)
