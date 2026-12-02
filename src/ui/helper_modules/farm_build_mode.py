"""Building on the player's farm: buying land, laying fences and gates, placing coops, troughs and water.

Opened from the sidebar's Build pictogram or a site chosen in the town hall's
land office (``choose_land``, land_office.py), or a farm building's "Build on
Your Farm" (``open_build_mode``), it
lays a menu over the top of the Explore map (``farm_build_menu.py``: the tools in
five categories, Land, Fences, Coops, Water & Feed and Take Down, the chosen
one's drawer of cards with their pictures and costs, the purse and hands) and
shows, under the pointer, what the chosen tool would do there, saying it in a
tag beside the pointer:

- **Land**: the plots of every site of land, the player's outlined, those
  for sale tinted green with their price. From the sidebar a click chooses a
  plot (or drops it again), several may be chosen, each next to owned land or
  another chosen one, and "Buy" (or Enter) buys them together; from the farm a
  click buys one at once. The first land bought waits for
  the deed to be signed (``land_deed.py``);
- **Fence**, **Gate**: the tile edge nearest the pointer, a click plans one there;
- **Coops**, **Trough**, **Barrel**, **Well**: its footprint centred on the
  pointer, green where it may stand and red (with why not) where not;
- **Take down**: the fence or building under the pointer is marked to come
  down, a red cross over it, and stands until the player takes it down with the
  building hammer; clicked again it stays (a plan nothing was done on is
  dropped at once).

What is placed is only a plan, for nothing, shown as a faint preview: the
player raises it with the building hammer (building_hammer.py), paying its coin
and carrying its Wood and Stone to it.

Every pen laid out is tinted gold, a fence closed round without a gate red, and
every loose end of a fence (a run that stops without meeting another, so it
closes nothing) gets a red post mark; why is written under the bar. Land left
open beside a pen is not marked.
Keys: 1 to 5 choose a category, the same key again or Tab the next tool in
it, Enter buys the chosen plots, Escape, a right-click or the red Close
button at the bar's right end closes it.
Dragging the map pans its own camera (``GameMap.camera_focus``), but never so
far that the land leaves the view: at least ``LAND_IN_VIEW_TILES`` of it stay
on screen (``keep_in_view``, also after a zoom); the sidebar's mode starts it
over the land. The rules are the farm's
(src/sim/farm/); this only turns pointer positions into tiles and edges and
draws.
"""
import math
from typing import TYPE_CHECKING, List, Optional, Tuple

import pygame

from ...sim.farm.config import EDGE_KINDS
from ...sim.farm.land import Plot
from ...sim.farm.layout import Edge, loose_ends
from .farm_build_menu import (
    BAR_HEIGHT, BUY, CATEGORIES, CLEAR, CLOSE, CLOSE_FILL, CLOSE_HOVER, DEMOLISH, HOW_TO, PLOT,
    BuildMenu, Category, category_of, draw_tag,
)
from .land_deed import describe_plots, needs_deed, open_land_deed

if TYPE_CHECKING:
    from ...game_state import GameState

#: How far, in screen px, a press must move to pan the map rather than click
DRAG_PX = 6
#: How much of the land, in tiles each way, must stay in view while the map is panned
LAND_IN_VIEW_TILES = 4
#: How near an edge the pointer must be, in tiles, for Take Down to pick the fence rather than a building
EDGE_PICK_TILES = 0.25
#: The player's feet box (width, height) in world px, kept clear of what is built (as MapPlayer moves)
PLAYER_FEET = (20, 14)
#: The keys choosing a category, in the menu's order; pressed again (or Tab), the next in it
CATEGORY_KEYS = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5)

OK_FILL = (90, 200, 90, 70)
BAD_FILL = (220, 70, 60, 80)
OWNED_LINE = (240, 220, 150)
SALE_FILL = (120, 210, 120, 45)
CHOSEN_FILL = (235, 180, 60, 110)
CHOSEN_LINE = (250, 205, 90)
PEN_LINE = (230, 190, 70)
GAP_LINE = (230, 70, 60)
#: A loose fence end's red mark, its radius in tiles (at least 4 screen px)
LOOSE_END_RADIUS = 0.12


def open_build_mode(game_state: 'GameState', choose_land: bool = False, site: Optional[str] = None) -> None:
    """Start building on the farm, the map shown.

    ``choose_land`` (the sidebar's Build, a site in the land office): the map takes
    the whole width, its camera goes to the land, and plots are chosen first and
    bought together. ``site`` is the key of the site the camera keeps to; without
    one, the site the player owns land in nearest to them, or else the nearest
    (``site_near_player``).
    """
    game = getattr(game_state, "game", None)
    if getattr(getattr(game, "game_map", None), "inside", False):
        game_state.show_hint("Step outside to build.")       # the build mode is over the town
        return
    if choose_land:
        if game_state.left_side_mode != "map":
            game_state.left_side_prev_mode, game_state.left_side_mode = game_state.left_side_mode, "map"
        if game_state.right_side_mode != "map":
            game_state.right_side_prev_mode, game_state.right_side_mode = game_state.right_side_mode, "map"
    elif game_state.left_side_mode != "map" and game_state.right_side_mode != "map":
        game_state.left_side_mode = game_state.right_side_mode = "map"
    mode = FarmBuildMode(choose_land=choose_land)
    game_state.farm_build = mode
    game_map = getattr(game_state.game, "game_map", None)
    mode.site = site or site_near_player(game_state.game)
    if choose_land and game_map is not None:
        mode.look_at_land(game_state.game, game_map)
    from .how_to_sheet import show_once
    show_once(game_state, mode.how_to_key)       # the first time, how it works (how_to_sheet.py)


def site_near_player(game) -> Optional[str]:
    """The key of the site the player owns land in nearest to them, or else of the nearest site."""
    farm = getattr(game, "farm", None)
    if farm is None:
        return None
    land = farm.land
    player = getattr(getattr(game, "game_map", None), "map_player", None)
    tile = getattr(getattr(getattr(game, "game_map", None), "tmx_map", None), "tile_size", 32)
    fx, fy = player.feet if player is not None else (0.0, 0.0)

    def distance(site) -> float:
        x, y, w, h = land.grid_rect_tiles(site)
        dx = max(x * tile - fx, 0.0, fx - (x + w) * tile)
        dy = max(y * tile - fy, 0.0, fy - (y + h) * tile)
        return dx * dx + dy * dy

    owning = [s for s in land.sites if land.owned_in(s)]
    return min(owning or land.sites, key=distance).key


def close_build_mode(game_state: 'GameState') -> None:
    """Stop building, if it is open."""
    if game_state.farm_build is not None:
        game_state.farm_build.close(game_state)


class FarmBuildMode:
    """The build tool over the map, while it is open."""

    def __init__(self, choose_land: bool = False) -> None:
        self.tool = PLOT
        self.message = ""
        #: Plots are chosen and bought together (the sidebar's mode), else bought one click at a time
        self.choose_land = choose_land
        #: The key of the site the camera keeps to (None: the first)
        self.site: Optional[str] = None
        #: The plots chosen to buy, in the order chosen
        self.chosen: List[Plot] = []
        self._view: Optional[pygame.Rect] = None
        #: The menu over the map (farm_build_menu.py), and the tool each category had chosen last
        self.menu = BuildMenu()
        self._last_in = {}
        #: Whether what a click on the map would do can be done (the tag's colour)
        self._message_ok = True
        self._tag_shown = False
        self._game_map = None
        #: Where the left button went down on the map, and whether it has been dragged since
        self._press: Optional[Tuple[int, int]] = None
        self._dragging = False
        self._hovered_chosen = False
        self._game = None

    @property
    def _buttons(self) -> List[Tuple[pygame.Rect, str]]:
        return self.menu.buttons

    @property
    def _actions(self) -> List[Tuple[pygame.Rect, str]]:
        return self.menu.actions

    def remembered(self, category: Category) -> str:
        """The tool a category had chosen last (its first, before any)."""
        return self._last_in.get(category.key, category.tools[0])

    def pick_tool(self, tool: str) -> None:
        """Choose a tool, and remember it for its category."""
        self.tool = tool
        self._last_in[category_of(tool).key] = tool

    def next_in_category(self) -> None:
        """The next tool of the category in hand, round again after its last."""
        tools = category_of(self.tool).tools
        self.pick_tool(tools[(tools.index(self.tool) + 1) % len(tools)])

    def press_category(self, index: int) -> None:
        """A category's key: choose it, or if it is chosen already, the next in it."""
        category = CATEGORIES[index]
        if category_of(self.tool) is category:
            self.next_in_category()
        else:
            self.pick_tool(self.remembered(category))

    @property
    def how_to_key(self) -> str:
        """The how-to sheet of what the mode is open for: choosing land, or building."""
        from .how_to_sheet import BUILD_MODE, LAND
        return LAND if self.choose_land else BUILD_MODE

    def site_rect_tiles(self, game) -> Tuple[int, int, int, int]:
        """(x, y, width, height) in tiles of the site the mode keeps to."""
        land = game.farm.land
        return land.grid_rect_tiles(land.site(self.site) if self.site else None)

    def keep_land_in_view(self, game, game_map) -> None:
        """Pull the build mode's camera back so some of the site is in view."""
        if game_map.camera_focus is None or getattr(game, "farm", None) is None:
            return
        camera = game_map.camera
        tile = game_map.tmx_map.tile_size
        scale = round(tile * camera.zoom) / tile
        half = (camera.screen_width / 2 / scale, camera.screen_height / 2 / scale)
        x, y, w, h = self.site_rect_tiles(game)
        land = (x * tile, y * tile, w * tile, h * tile)
        focus = keep_in_view(game_map.camera_focus, half, land, LAND_IN_VIEW_TILES * tile)
        if focus != game_map.camera_focus:
            game_map.camera_focus = focus
            game_map.follow_camera()

    def look_at_land(self, game, game_map) -> None:
        """Turn the map's camera to the site's land."""
        self._game_map = game_map
        tile = game_map.tmx_map.tile_size
        x, y, w, h = self.site_rect_tiles(game)
        game_map.camera_focus = ((x + w / 2) * tile, (y + h / 2) * tile)
        game_map.follow_camera()

    # -- where the pointer is ---------------------------------------------------------

    def _world(self, pos: Tuple[int, int]) -> Optional[Tuple[float, float]]:
        if self._view is None or self._game_map is None or not self._view.collidepoint(pos):
            return None
        camera = self._game_map.camera
        tile = self._game_map.tmx_map.tile_size
        scale = round(tile * camera.zoom) / tile
        cam_px, cam_py = round(camera.x * scale), round(camera.y * scale)
        return (pos[0] - self._view.x + cam_px) / scale, (pos[1] - self._view.y + cam_py) / scale

    def _edge_at(self, world: Tuple[float, float]) -> Tuple[Edge, float]:
        """The tile edge nearest a world point, and how far from it, in tiles."""
        tile = self._game_map.tmx_map.tile_size
        fx, fy = world[0] / tile, world[1] / tile
        dh, dv = abs(fy - round(fy)), abs(fx - round(fx))
        if dh <= dv:
            return (math.floor(fx), round(fy), "h"), dh
        return (round(fx), math.floor(fy), "v"), dv

    def _footprint_at(self, game, world: Tuple[float, float], kind: str) -> Tuple[int, int]:
        tile = self._game_map.tmx_map.tile_size
        width, height = game.farm.config.structure(kind).footprint
        return math.floor(world[0] / tile - width / 2 + 0.5), math.floor(world[1] / tile - height / 2 + 0.5)

    def _target(self, game, world) -> Tuple[str, object, Optional[str]]:
        """(what, where, why not) the tool would act on at a world point."""
        farm = game.farm
        tile = self._game_map.tmx_map.tile_size
        if self.tool == PLOT:
            plot = farm.land.plot_of_tile((int(world[0] // tile), int(world[1] // tile)))
            if plot is None:
                return PLOT, None, "That land is not for sale."
            if self.choose_land:
                if plot in self.chosen:
                    return PLOT, plot, None
                return PLOT, plot, farm.land.why_not_choose(plot, self.chosen)
            return PLOT, plot, farm.land.why_not_buy(plot)
        if self.tool in EDGE_KINDS:
            edge, _ = self._edge_at(world)
            return self.tool, edge, farm.why_not_build(self.tool, edge[:2], edge[2])
        if self.tool == DEMOLISH:
            edge, distance = self._edge_at(world)
            standing = farm.layout.edges(built_only=False).get(edge)
            if standing is not None and distance <= EDGE_PICK_TILES:
                return DEMOLISH, standing, farm.why_not_demolish(standing.id)
            building = farm.layout.structure_at((int(world[0] // tile), int(world[1] // tile)))
            if building is None:
                return DEMOLISH, None, "Nothing of yours stands there."
            return DEMOLISH, building, farm.why_not_demolish(building.id)
        top_left = self._footprint_at(game, world, self.tool)
        return self.tool, top_left, farm.why_not_build(self.tool, top_left)

    # -- input ------------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event, game_state: 'GameState') -> bool:
        """Take the event if it is the build mode's; True if it was."""
        if "map" not in (game_state.left_side_mode, game_state.right_side_mode):
            self._press = None
            return False            # the map is not shown: the keys and clicks are the other views'
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.close(game_state)
                return True
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.choose_land:
                self.buy_chosen(game_state)
                return True
            if event.key in CATEGORY_KEYS:
                self.press_category(CATEGORY_KEYS.index(event.key))
                return True
            if event.key == pygame.K_TAB:
                self.next_in_category()
                return True
            return False
        if event.type == pygame.MOUSEMOTION:
            return self._drag(event)
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self._press is not None:
            press, dragged = self._press, self._dragging
            self._press, self._dragging = None, False
            if not dragged:
                world = self._world(press)
                if world is not None:
                    self.apply(game_state, world)
            return True
        if event.type != pygame.MOUSEBUTTONDOWN or self._view is None:
            return False
        if event.button == 3 and self._view.collidepoint(event.pos):
            self.close(game_state)
            return True
        if event.button != 1:
            return False
        for rect, tool in self._buttons:
            if rect.collidepoint(event.pos):
                self.pick_tool(tool)
                return True
        for rect, action in self._actions:
            if rect.collidepoint(event.pos):
                if action == BUY:
                    self.buy_chosen(game_state)
                elif action == CLEAR:
                    self.chosen.clear()
                elif action == CLOSE:
                    self.close(game_state)
                elif action == HOW_TO:
                    from .how_to_sheet import open_how_to
                    open_how_to(game_state, self.how_to_key)
                return True
        if self.menu.covers(event.pos):
            return True                 # on the menu, between its buttons: not the map's
        if self._world(event.pos) is None:
            return False
        # A click acts when the button comes up unmoved; moved, it pans the map
        self._press, self._dragging = event.pos, False
        return True

    def _drag(self, event: pygame.event.Event) -> bool:
        """Pan the map's camera while the left button is held down on it."""
        if self._press is None or self._game_map is None:
            return False
        if not event.buttons[0]:
            self._press, self._dragging = None, False
            return False
        if not self._dragging:
            dx, dy = event.pos[0] - self._press[0], event.pos[1] - self._press[1]
            if dx * dx + dy * dy < DRAG_PX * DRAG_PX:
                return True
            self._dragging = True
        game_map = self._game_map
        camera = game_map.camera
        tile = game_map.tmx_map.tile_size
        scale = round(tile * camera.zoom) / tile
        if game_map.camera_focus is None:
            game_map.camera_focus = (camera.x + camera.screen_width / 2 / scale,
                                     camera.y + camera.screen_height / 2 / scale)
        fx, fy = game_map.camera_focus
        game_map.camera_focus = (fx - event.rel[0] / scale, fy - event.rel[1] / scale)
        self.keep_land_in_view(getattr(self, "_game", None), game_map)
        game_map.follow_camera()
        return True

    # -- the land -----------------------------------------------------------------------

    def choose(self, game, plot: Plot) -> Optional[str]:
        """Choose a plot to buy, or drop it if chosen; why not, or None if done."""
        land = game.farm.land
        if plot in self.chosen:
            self.chosen.remove(plot)
            # Plots that bordered only the one dropped are dropped with it
            kept = set(land.buying_order(self.chosen))
            self.chosen = [p for p in self.chosen if p in kept]
            return None
        why = land.why_not_choose(plot, self.chosen)
        if why is None:
            self.chosen.append(plot)
        return why

    def chosen_price(self, game) -> float:
        return game.farm.land.price_of(len(game.farm.land.buying_order(self.chosen)))

    def buy_chosen(self, game_state: 'GameState') -> None:
        """Buy the plots chosen, after the deed if it is the first land."""
        if not self.chosen:
            game_state.show_hint("Click the plots you want to buy first.")
            return
        self._buy(game_state, list(self.chosen))

    def _buy(self, game_state: 'GameState', plots: List[Plot]) -> None:
        game = game_state.game
        farm, owner = game.farm, game.farm_owner
        order = farm.land.buying_order(plots)
        total = farm.land.price_of(len(order))
        if owner.money < total:
            verb = "costs" if len(order) == 1 else "cost"
            game_state.show_hint(f"The {describe_plots(len(order))} {verb} {total:.0f} coins; "
                                    f"you have {owner.money:.0f}.")
            return
        if needs_deed(farm):
            open_land_deed(game_state, order, total, lambda: self._pay_for(game_state, order))
            return
        self._pay_for(game_state, order)

    def _pay_for(self, game_state: 'GameState', plots: List[Plot]) -> None:
        from ..transaction_feedback import on_money_spent
        game = game_state.game
        owner = game.farm_owner
        money = owner.money
        outcome = game.farm.buy_plots(plots, owner)
        game_state.show_hint(outcome.message)
        if owner.money < money:
            on_money_spent(game_state, money - owner.money)
        if outcome.ok:
            self.chosen = [p for p in self.chosen if p not in plots]
        game.farm_map.sync(game_state.date)

    def apply(self, game_state: 'GameState', world: Tuple[float, float]) -> None:
        """Do what the tool does at a world point."""
        from ..transaction_feedback import on_money_spent
        game = game_state.game
        farm, owner, now = game.farm, game.farm_owner, game_state.date
        what, where, why = self._target(game, world)
        if where is None:
            return                  # off the land, or nothing to take down there: a click does nothing
        if why:
            game_state.show_hint(why)
            return
        if what not in (PLOT, DEMOLISH) and self._under_player(game, what, where):
            game_state.show_hint("Step out of the way first: you stand where it would go.")
            return
        if what == PLOT:
            if self.choose_land:
                why = self.choose(game, where)
                if why:
                    game_state.show_hint(why)
            else:
                self._buy(game_state, [where])
            return
        money = owner.money
        if what == DEMOLISH:
            outcome = farm.mark_teardown(where.id, owner)
        elif what in EDGE_KINDS:
            outcome = farm.plan(what, where[:2], where[2])
        else:
            outcome = farm.plan(what, where)
        game_state.show_hint(outcome.message)
        if owner.money < money:
            on_money_spent(game_state, money - owner.money)
        game.farm_map.sync(now)

    def _under_player(self, game, what: str, where) -> bool:
        """Whether the player's feet stand where a fence or building is to go (they would be shut in it)."""
        tile = self._game_map.tmx_map.tile_size
        fx, fy = self._game_map.map_player.feet
        feet = pygame.Rect(fx - PLAYER_FEET[0] / 2, fy - PLAYER_FEET[1], *PLAYER_FEET)
        if what in EDGE_KINDS:
            x, y, way = where
            area = (pygame.Rect(x * tile, y * tile - 3, tile, 6) if way == "h"
                    else pygame.Rect(x * tile - 3, y * tile, 6, tile))
        else:
            width, height = game.farm.config.structure(what).footprint
            area = pygame.Rect(where[0] * tile, where[1] * tile, width * tile, height * tile)
        return feet.colliderect(area)

    def close(self, game_state: 'GameState') -> None:
        game_state.farm_build = None
        game_map = self._game_map or getattr(game_state.game, "game_map", None)
        if game_map is not None:
            game_map.camera_focus = None            # back over the player
            game_map.follow_camera()

    # -- drawing -----------------------------------------------------------------------------

    def draw(self, screen: pygame.Surface, view: pygame.Rect, game_map, game_state: 'GameState') -> None:
        self._view, self._game_map = view, game_map
        game = self._game = game_state.game
        self.keep_land_in_view(game, game_map)        # a zoom may have widened or narrowed the view
        tile = game_map.tmx_map.tile_size
        zoom_tile = round(tile * game_map.camera.zoom)
        overlay = pygame.Surface(view.size, pygame.SRCALPHA)
        self._draw_land(overlay, game, tile, zoom_tile)
        self._draw_pens(overlay, game, tile)
        mouse = pygame.mouse.get_pos()
        world = self._world(mouse)
        over_map = world is not None and not self.menu.covers(mouse)
        if over_map:
            self._draw_target(overlay, game, world, tile, zoom_tile)
        screen.blit(overlay, view.topleft)
        self._draw_bar(screen, view, game)
        if over_map and self._press is None and self._tag_shown:
            draw_tag(screen, view, mouse, self.message, self._message_ok)

    def _rect(self, x: int, y: int, w: int, h: int, tile: int) -> pygame.Rect:
        sx, sy = self._game_map.camera.apply(x * tile, y * tile)
        ex, ey = self._game_map.camera.apply((x + w) * tile, (y + h) * tile)
        return pygame.Rect(round(sx), round(sy), round(ex - sx), round(ey - sy))

    def _draw_land(self, overlay, game, tile, zoom_tile) -> None:
        land = game.farm.land
        font = game.small_font if hasattr(game, "small_font") else game.font
        price = land.price(len(land.owned) + len(self.chosen)) if self.choose_land else land.price()
        order = land.buying_order(self.chosen) if self.chosen else []
        for plot in land.plots():
            rect = self._rect(*land.plot_rect_tiles(plot), tile)
            if plot in land.owned:
                pygame.draw.rect(overlay, (*OWNED_LINE, 200), rect, 2)
            elif plot in self.chosen:
                overlay.fill(CHOSEN_FILL, rect)
                pygame.draw.rect(overlay, (*CHOSEN_LINE, 230), rect, 2)
                if zoom_tile >= 16 and plot in order:
                    cost = land.price(len(land.owned) + order.index(plot))
                    label = font.render(f"{cost:.0f}", True, (255, 250, 225))
                    overlay.blit(label, label.get_rect(center=rect.center))
            elif self.tool == PLOT and (land.why_not_choose(plot, self.chosen) if self.choose_land
                                        else land.why_not_buy(plot)) is None:
                overlay.fill(SALE_FILL, rect)
                pygame.draw.rect(overlay, (120, 210, 120, 160), rect, 1)
                if zoom_tile >= 16:
                    label = font.render(f"{price:.0f}", True, (250, 250, 230))
                    overlay.blit(label, label.get_rect(center=rect.center))
            elif self.tool == PLOT:
                pygame.draw.rect(overlay, (200, 200, 200, 50), rect, 1)

    def _draw_pens(self, overlay, game, tile) -> None:
        layout = game.farm.layout
        for region in layout.pens(built_only=False).regions:
            # Land merely left open beside a pen is not marked: only pens, and fences closed round
            # without a gate in them
            if not region.fenced or not region.closed:
                continue
            colour = PEN_LINE if region.is_pen else GAP_LINE
            for (x, y) in region.tiles:
                rect = self._rect(x, y, 1, 1, tile)
                overlay.fill((*colour, 28), rect)
        radius = max(4, round(tile * self._game_map.camera.zoom * LOOSE_END_RADIUS))
        for (x, y) in loose_ends(layout.edges(built_only=False)):
            centre = self._game_map.camera.apply(x * tile, y * tile)
            pygame.draw.circle(overlay, (*GAP_LINE, 230), centre, radius)
            pygame.draw.circle(overlay, (255, 235, 220, 255), centre, radius, 2)

    def _edge_line(self, overlay, edge: Edge, tile: int, colour, width: int) -> None:
        x, y, way = edge
        start = self._game_map.camera.apply(x * tile, y * tile)
        end = self._game_map.camera.apply((x + 1) * tile if way == "h" else x * tile,
                                          y * tile if way == "h" else (y + 1) * tile)
        pygame.draw.line(overlay, colour, start, end, width)

    def _draw_target(self, overlay, game, world, tile, zoom_tile) -> None:
        what, where, why = self._target(game, world)
        self._hovered_chosen = what == PLOT and where in self.chosen
        self.message = why or self._describe(game, what)
        self._message_ok = not why
        self._tag_shown = where is not None          # off the land, or nothing there: no tag
        fill = BAD_FILL if why else OK_FILL
        if where is None:
            return
        if what == PLOT:
            rect = self._rect(*game.farm.land.plot_rect_tiles(where), tile)
            pygame.draw.rect(overlay, fill[:3] + (200,), rect, 3)
        elif what in EDGE_KINDS:
            self._edge_line(overlay, where, tile, fill[:3] + (255,), 5)
        elif what == DEMOLISH:
            if where.is_edge:
                self._edge_line(overlay, where.edge, tile, fill[:3] + (255,), 5)
            else:
                width, height = game.farm.config.structure(where.kind).footprint
                overlay.fill(fill, self._rect(*where.tile, width, height, tile))
        else:
            width, height = game.farm.config.structure(what).footprint
            rect = self._rect(where[0], where[1], width, height, tile)
            overlay.fill(fill, rect)
            pygame.draw.rect(overlay, fill[:3] + (220,), rect, 2)

    def _describe(self, game, what: str) -> str:
        farm = game.farm
        if what == PLOT:
            if self.choose_land:
                if self._hovered_chosen:
                    return "Click to drop this plot."
                count = len(self.chosen)
                return f"Choose this plot ({farm.land.price(len(farm.land.owned) + count):.0f} coins)."
            return f"Buy this plot for {farm.land.price():.0f} coins."
        if what == DEMOLISH:
            return ("Mark this to come down with the building hammer (a plan not begun is dropped at once; "
                    "a marked one clicked again stays).")
        definition = farm.config.structure(what)
        extra = f", room for {definition.capacity} chickens" if definition.capacity else ""
        return (f"Plan a {definition.name}: building it takes {farm.describe_cost(what)} "
                f"and {definition.build_hours:g} hours of work{extra}.")

    def _draw_bar(self, screen, view, game) -> None:
        """The menu over the top of the map (farm_build_menu.py)."""
        self.menu.draw(screen, view, self, game)


def keep_in_view(focus: Tuple[float, float], half: Tuple[float, float],
                 land: Tuple[float, float, float, float], margin: float) -> Tuple[float, float]:
    """The view's centre moved as little as needed so that ``margin`` of the land (x, y, w, h), or all
    of it if it is smaller, stays inside a view ``half`` (half width, half height) about it; world px."""
    out = []
    for centre, h, start, size in ((focus[0], half[0], land[0], land[2]), (focus[1], half[1], land[1], land[3])):
        keep = min(margin, size, h)
        low, high = start + keep - h, start + size - keep + h
        out.append(min(max(centre, low), high))
    return out[0], out[1]
