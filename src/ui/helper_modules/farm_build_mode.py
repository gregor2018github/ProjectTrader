"""Building on the player's farm: buying land, laying fences and gates, placing coops, troughs and water.

Opened from the town hall's "Farm Land" or a farm building's "Build on Your
Farm" (``open_build_mode``), it lays a toolbar over the top of the Explore map
and shows, under the pointer, what the chosen tool would do there:

- **Land**: the plots of the land west of town, the player's outlined, those
  for sale tinted green with their price, a click buys one;
- **Fence**, **Gate**: the tile edge nearest the pointer, a click lays one there;
- **Coops**, **Trough**, **Barrel**, **Well**: its footprint centred on the
  pointer, green where it may stand and red (with why not) where not;
- **Take down**: the fence or building under the pointer.

Every pen laid out is outlined, gold when it is a pen and red with the gap
marked when it is not (a gap, or no gate), and why is written on the bar.
Keys: 1 to 0 choose a tool, Escape (or a right-click) closes it. The rules are
the farm's (src/sim/farm/); this only turns pointer positions into tiles and
edges and draws.
"""
import math
from typing import TYPE_CHECKING, List, Optional, Tuple

import pygame

from ...sim.farm.config import EDGE_KINDS
from ...sim.farm.layout import Edge

if TYPE_CHECKING:
    from ...game_state import GameState

PLOT = "plot"
DEMOLISH = "demolish"
#: (tool, label) in the toolbar's order; keys 1 to 0
TOOLS: Tuple[Tuple[str, str], ...] = (
    (PLOT, "Land"), ("fence", "Fence"), ("gate", "Gate"), ("coop_small", "Small Coop"),
    ("coop_medium", "Medium Coop"), ("coop_large", "Large Coop"), ("trough", "Trough"),
    ("water_barrel", "Barrel"), ("well", "Well"), (DEMOLISH, "Take Down"),
)
BAR_HEIGHT = 58
BUTTON_GAP = 4
#: How near an edge the pointer must be, in tiles, for Take Down to pick the fence rather than a building
EDGE_PICK_TILES = 0.25
#: The player's feet box (width, height) in world px, kept clear of what is built (as MapPlayer moves)
PLAYER_FEET = (20, 14)

OK_FILL = (90, 200, 90, 70)
BAD_FILL = (220, 70, 60, 80)
OWNED_LINE = (240, 220, 150)
SALE_FILL = (120, 210, 120, 45)
PEN_LINE = (230, 190, 70)
GAP_LINE = (230, 70, 60)
BAR_BG = (40, 30, 20, 215)
BAR_TEXT = (240, 225, 190)
BUTTON_ON = (150, 110, 60)
BUTTON_OFF = (80, 60, 40)


def open_build_mode(game_state: 'GameState') -> None:
    """Start building on the farm, the map shown."""
    if game_state.left_side_mode != "map" and game_state.right_side_mode != "map":
        game_state.left_side_mode = game_state.right_side_mode = "map"
    game_state.farm_build = FarmBuildMode()
    game_state.show_warning("Building on your farm: choose a tool above the map; Escape to stop.")


class FarmBuildMode:
    """The build tool over the map, while it is open."""

    def __init__(self) -> None:
        self.tool = PLOT
        self.message = ""
        self._view: Optional[pygame.Rect] = None
        self._buttons: List[Tuple[pygame.Rect, str]] = []
        self._game_map = None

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
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.close(game_state)
                return True
            keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6, pygame.K_7,
                    pygame.K_8, pygame.K_9, pygame.K_0]
            if event.key in keys and keys.index(event.key) < len(TOOLS):
                self.tool = TOOLS[keys.index(event.key)][0]
                return True
            return False
        if event.type != pygame.MOUSEBUTTONDOWN or self._view is None:
            return False
        if event.button == 3 and self._view.collidepoint(event.pos):
            self.close(game_state)
            return True
        if event.button != 1:
            return False
        for rect, tool in self._buttons:
            if rect.collidepoint(event.pos):
                self.tool = tool
                return True
        world = self._world(event.pos)
        if world is None:
            return False
        self.apply(game_state, world)
        return True

    def apply(self, game_state: 'GameState', world: Tuple[float, float]) -> None:
        """Do what the tool does at a world point."""
        from ..transaction_feedback import on_money_spent
        game = game_state.game
        farm, owner, now = game.farm, game.farm_owner, game_state.date
        what, where, why = self._target(game, world)
        if why:
            game_state.show_warning(why)
            return
        if what not in (PLOT, DEMOLISH) and self._under_player(game, what, where):
            game_state.show_warning("Step out of the way first: you stand where it would go.")
            return
        money = owner.money
        if what == PLOT:
            outcome = farm.buy_plot(where, owner)
        elif what == DEMOLISH:
            outcome = farm.demolish(where.id, owner)
        elif what in EDGE_KINDS:
            outcome = farm.build(what, where[:2], owner, now, where[2])
        else:
            outcome = farm.build(what, where, owner, now)
        game_state.show_warning(outcome.message)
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
        game_state.show_warning("Done building.")

    # -- drawing -----------------------------------------------------------------------------

    def draw(self, screen: pygame.Surface, view: pygame.Rect, game_map, game_state: 'GameState') -> None:
        self._view, self._game_map = view, game_map
        game = game_state.game
        tile = game_map.tmx_map.tile_size
        zoom_tile = round(tile * game_map.camera.zoom)
        overlay = pygame.Surface(view.size, pygame.SRCALPHA)
        self._draw_land(overlay, game, tile, zoom_tile)
        self._draw_pens(overlay, game, tile)
        mouse = pygame.mouse.get_pos()
        world = self._world(mouse)
        if world is not None and not any(r.collidepoint(mouse) for r, _ in self._buttons):
            self._draw_target(overlay, game, world, tile, zoom_tile)
        screen.blit(overlay, view.topleft)
        self._draw_bar(screen, view, game)

    def _rect(self, x: int, y: int, w: int, h: int, tile: int) -> pygame.Rect:
        sx, sy = self._game_map.camera.apply(x * tile, y * tile)
        ex, ey = self._game_map.camera.apply((x + w) * tile, (y + h) * tile)
        return pygame.Rect(round(sx), round(sy), round(ex - sx), round(ey - sy))

    def _draw_land(self, overlay, game, tile, zoom_tile) -> None:
        land = game.farm.land
        font = game.small_font if hasattr(game, "small_font") else game.font
        price = land.price()
        for plot in land.plots():
            rect = self._rect(*land.plot_rect_tiles(plot), tile)
            if plot in land.owned:
                pygame.draw.rect(overlay, (*OWNED_LINE, 200), rect, 2)
            elif self.tool == PLOT and land.why_not_buy(plot) is None:
                overlay.fill(SALE_FILL, rect)
                pygame.draw.rect(overlay, (120, 210, 120, 160), rect, 1)
                if zoom_tile >= 16:
                    label = font.render(f"{price:.0f}", True, (250, 250, 230))
                    overlay.blit(label, label.get_rect(center=rect.center))
            elif self.tool == PLOT:
                pygame.draw.rect(overlay, (200, 200, 200, 50), rect, 1)

    def _draw_pens(self, overlay, game, tile) -> None:
        for region in game.farm.layout.pens(built_only=False).regions:
            if not region.fenced:
                continue
            colour = PEN_LINE if region.is_pen else GAP_LINE
            for (x, y) in region.tiles:
                rect = self._rect(x, y, 1, 1, tile)
                overlay.fill((*colour, 28), rect)
            if region.gap is not None:
                self._edge_line(overlay, region.gap, tile, (*GAP_LINE, 255), 4)

    def _edge_line(self, overlay, edge: Edge, tile: int, colour, width: int) -> None:
        x, y, way = edge
        start = self._game_map.camera.apply(x * tile, y * tile)
        end = self._game_map.camera.apply((x + 1) * tile if way == "h" else x * tile,
                                          y * tile if way == "h" else (y + 1) * tile)
        pygame.draw.line(overlay, colour, start, end, width)

    def _draw_target(self, overlay, game, world, tile, zoom_tile) -> None:
        what, where, why = self._target(game, world)
        self.message = why or self._describe(game, what)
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
            return f"Buy this plot for {farm.land.price():.0f} coins."
        if what == DEMOLISH:
            return "Take this down (something still being built is paid back)."
        coin, wood = farm.cost(what)
        definition = farm.config.structure(what)
        extra = f", room for {definition.capacity} chickens" if definition.capacity else ""
        return f"{definition.name}: {coin:g} coin + {wood} Wood, {definition.build_hours:g} hours to build{extra}."

    def _draw_bar(self, screen, view, game) -> None:
        font = game.small_font if hasattr(game, "small_font") else game.font
        bar = pygame.Rect(view.x, view.y, view.width, BAR_HEIGHT)
        surface = pygame.Surface(bar.size, pygame.SRCALPHA)
        surface.fill(BAR_BG)
        screen.blit(surface, bar.topleft)
        self._buttons = []
        x = bar.x + 6
        width = (bar.width - 12 - BUTTON_GAP * (len(TOOLS) - 1)) // len(TOOLS)
        for index, (tool, label) in enumerate(TOOLS):
            rect = pygame.Rect(x, bar.y + 5, width, 24)
            pygame.draw.rect(screen, BUTTON_ON if tool == self.tool else BUTTON_OFF, rect, border_radius=4)
            text = font.render(f"{(index + 1) % 10} {label}", True, BAR_TEXT)
            if text.get_width() > rect.width - 6:
                text = font.render(label, True, BAR_TEXT)
            screen.blit(text, text.get_rect(center=rect.center))
            self._buttons.append((rect, tool))
            x += width + BUTTON_GAP
        farm = game.farm
        pens = farm.layout.pens(built_only=False)
        problems = [r.problem() for r in pens.regions if r.fenced and r.problem()]
        status = self.message or "Escape or right-click to stop building."
        if problems:
            status += "   |   " + problems[0]
        status += f"   |   Coins {game.depot.money:.0f}, Wood {game.farm_owner.holds('Wood')}"
        screen.blit(font.render(status, True, BAR_TEXT), (bar.x + 8, bar.y + 34))
