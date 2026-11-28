"""The building hammer: the player's tool for raising what they planned on their farm.

Nothing on the farm builds itself. The build mode (farm_build_mode.py) only lays
out plans, for nothing, shown on the map as faint previews; the player raises
them with this hammer. It is a tool in their inventory (``Player.tools``,
``TOOL``): a click on it there takes it in hand (``GameState.tool``), and the
pointer becomes the hammer (``cursor.py``: "hammer", "hammer_strike").

With it in hand the player stands by a plan (within ``REACH_TILES``) and holds
the left button on it: every ``HAMMER_SECONDS_PER_HOUR`` of real time held is an
hour of the plan's work done (``Farm.hammer``), with a blow every
``STROKE_SECONDS`` (a ``hammer_wood_*`` sound, the pointer swung down). The
first blow pays the plan's coin out of the purse, and its Wood and Stone are
used a unit at a time as the work goes on, out of what the player carries
(``HandsOwner``: the goods in their hands, which are filled at their storage),
so a big building may take more than one trip. Letting go, walking off or
running out of what it takes stops the work, which is kept. Escape or a
right-click puts the hammer away. A bar over the plan shows how far it is, and
hovering one says what it still takes.
"""
import math
import random
from typing import TYPE_CHECKING, List, Optional, Tuple

import pygame

from ...models.player_farm import HandsOwner
from ...sim.farm.farm import describe_materials

if TYPE_CHECKING:
    from ...game_state import GameState

#: The tool's key in ``Player.tools`` and ``GameState.tool``
TOOL = "building_hammer"
TOOL_NAME = "Building Hammer"
TOOL_PICTURE = "tool_building_hammer.png"
#: Remembered in ``Statistics.minigame_tips_seen`` once the hammer's help has been shown
TIP_SEEN = "building_hammer_help"
#: Real seconds of holding the button for an hour of a plan's work (a fence's 2 hours: a second)
HAMMER_SECONDS_PER_HOUR = 0.5
#: How near the player must stand to a plan to work on it, in tiles from its edge
REACH_TILES = 2.0
#: A blow every so often while the button is held, and how long the pointer stays swung down
STROKE_SECONDS = 0.45
STRIKE_SHOW_SECONDS = 0.12
#: How near an edge's line the pointer must be, in tiles, to take the fence or gate planned there
EDGE_PICK_TILES = 0.5
#: How far above its footprint a building's picture reaches, in tiles, for pointing at it
PICTURE_RISE_TILES = 1.5
STROKE_VOLUME = 0.55
#: The player's feet box (width, height) in world px, as the build mode keeps plans off it
PLAYER_FEET = (20, 14)

BAR_BACK = (40, 30, 20, 200)
BAR_FILL = (225, 180, 70)
BAR_LINE = (250, 230, 170)
TEXT = (250, 240, 215)
TEXT_SHADOW = (30, 20, 12)

HELP = ("**Building Hammer**\n"
        "Plan buildings in the build mode, then stand next to a plan and hold the left button on it.\n"
        "Its coin is paid from your purse at the first blow; its Wood and Stone must be in your hands.\n"
        "Escape or a right-click puts the hammer away.")


def has_tool(game, tool: str = TOOL) -> bool:
    player = getattr(game, "player", None)
    return tool in getattr(player, "tools", ())


def take_in_hand(game_state: 'GameState', tool: str = TOOL) -> None:
    """Take a tool in hand (or put it away again, if it already is)."""
    if getattr(game_state, "tool", None) == tool:
        put_away(game_state)
        return
    game_state.tool = tool
    # The first time, how it works, in a box that waits for OK (remembered with the minigames' tips)
    stats = getattr(getattr(game_state.game, "depot", None), "stats", None)
    seen = getattr(stats, "minigame_tips_seen", None)
    if seen is not None and TIP_SEEN not in seen:
        seen.append(TIP_SEEN)
        from .info_window import InfoWindow
        game_state.info_window = InfoWindow(game_state.screen, HELP, ["OK"], game_state.font, game_state.game)
    else:
        game_state.show_warning("Building hammer in hand: hold the left button on a plan next to you.")


def put_away(game_state: 'GameState') -> None:
    game_state.tool = None
    hammer = getattr(game_state.game, "building_hammer", None)
    if hammer is not None:
        hammer.stop()


class BuildingHammer:
    """The hammer at work on the map (owned by ``Game`` as ``building_hammer``)."""

    def __init__(self) -> None:
        #: The plan being worked on while the button is held
        self.working: Optional[int] = None
        self._since_stroke = 0.0
        self._strike = 0.0
        self._view: Optional[pygame.Rect] = None
        self._game_map = None
        self._font = None

    # -- in hand ----------------------------------------------------------------------------

    @staticmethod
    def in_hand(game_state: 'GameState') -> bool:
        return getattr(game_state, "tool", None) == TOOL and getattr(game_state, "farm_build", None) is None

    def pointer(self, game_state: 'GameState') -> Optional[str]:
        """The pointer to show: the hammer while it is in hand over the map, swung down on a blow."""
        if not self.in_hand(game_state) or game_state.info_window or not getattr(game_state, "is_map_visible", True):
            return None
        if self._view is None or not self._view.collidepoint(pygame.mouse.get_pos()):
            return None                        # over the bars and the sidebar the hand points as ever
        return "hammer_strike" if self._strike > 0 else "hammer"

    def stop(self) -> None:
        self.working = None
        self._strike = 0.0

    # -- where -------------------------------------------------------------------------------

    def _world(self, pos: Tuple[int, int]) -> Optional[Tuple[float, float]]:
        if self._view is None or self._game_map is None or not self._view.collidepoint(pos):
            return None
        camera = self._game_map.camera
        tile = self._game_map.tmx_map.tile_size
        scale = round(tile * camera.zoom) / tile
        cam_px, cam_py = round(camera.x * scale), round(camera.y * scale)
        return (pos[0] - self._view.x + cam_px) / scale, (pos[1] - self._view.y + cam_py) / scale

    def _area(self, farm, structure, tile: int) -> pygame.Rect:
        """Where a structure stands, in world pixels (an edge as a thin strip along it)."""
        if structure.is_edge:
            x, y, way = structure.edge
            return (pygame.Rect(x * tile, y * tile - 2, tile, 4) if way == "h"
                    else pygame.Rect(x * tile - 2, y * tile, 4, tile))
        width, height = farm.config.structure(structure.kind).footprint
        return pygame.Rect(structure.tile[0] * tile, structure.tile[1] * tile, width * tile, height * tile)

    def plan_at(self, farm, world: Tuple[float, float], tile: int):
        """The plan (a structure not built yet) the pointer is on, the nearest if several."""
        wx, wy = world
        best, best_distance = None, None
        for structure in farm.layout.structures.values():
            if structure.built:
                continue
            area = self._area(farm, structure, tile)
            if structure.is_edge:
                # Its picture rises over the line it runs along: a little above it counts too
                reach = EDGE_PICK_TILES * tile
                box = area.inflate(reach * 2, reach * 2)
                box.top -= int(reach)
                box.height += int(reach)
            else:
                box = area.copy()
                box.top -= int(PICTURE_RISE_TILES * tile)
                box.height += int(PICTURE_RISE_TILES * tile)
            if not box.collidepoint(wx, wy):
                continue
            distance = math.hypot(area.centerx - wx, area.centery - wy)
            if best_distance is None or distance < best_distance:
                best, best_distance = structure, distance
        return best

    def near_enough(self, game, structure) -> bool:
        tile = self._game_map.tmx_map.tile_size
        fx, fy = self._game_map.map_player.feet
        area = self._area(game.farm, structure, tile)
        dx = max(area.left - fx, 0, fx - area.right)
        dy = max(area.top - fy, 0, fy - area.bottom)
        return math.hypot(dx, dy) <= REACH_TILES * tile

    def in_the_way(self, game, structure) -> bool:
        """Whether the player's feet stand where the structure goes (it would shut them in)."""
        fx, fy = self._game_map.map_player.feet
        feet = pygame.Rect(fx - PLAYER_FEET[0] / 2, fy - PLAYER_FEET[1], *PLAYER_FEET)
        return feet.colliderect(self._area(game.farm, structure, self._game_map.tmx_map.tile_size))

    # -- input --------------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event, game_state: 'GameState') -> bool:
        """Take the map's clicks while the hammer is in hand: True when one was the hammer's."""
        if not self.in_hand(game_state):
            return False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            put_away(game_state)
            game_state.show_warning("You put the building hammer away.")
            return True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.working = None
            return False
        if event.type != pygame.MOUSEBUTTONDOWN or event.button not in (1, 3):
            return False
        if not getattr(game_state, "is_map_visible", True):
            return False
        world = self._world(event.pos)
        if world is None:
            return False                       # off the map: the bars and sidebar work as ever
        if event.button == 3:
            put_away(game_state)
            game_state.show_warning("You put the building hammer away.")
            return True
        game = game_state.game
        farm = getattr(game, "farm", None)
        if farm is None:
            return False
        plan = self.plan_at(farm, world, self._game_map.tmx_map.tile_size)
        if plan is None:
            return False                       # nothing planned there: a click on the map as ever
        name = farm.config.structure(plan.kind).name
        if not self.near_enough(game, plan):
            game_state.show_warning(f"Step up to the {name} to build it.")
            return True
        why = farm.why_not_hammer(plan.id, HandsOwner(game))
        if not why and self.in_the_way(game, plan):
            why = f"Step out of the way first: you stand where the {name} goes."
        if why:
            game_state.show_warning(why)
            return True
        self.working = plan.id
        self._since_stroke = STROKE_SECONDS            # the first blow falls at once
        return True

    # -- each frame -----------------------------------------------------------------------------

    def update(self, dt: float, game_state: 'GameState') -> None:
        """Work on the plan while the button is held and the player stands by it."""
        self._strike = max(0.0, self._strike - dt)
        if self.working is None:
            return
        game = game_state.game
        farm = getattr(game, "farm", None)
        plan = farm.structure(self.working) if farm is not None else None
        if (plan is None or plan.built or not self.in_hand(game_state) or game_state.info_window
                or not pygame.mouse.get_pressed()[0] or self._game_map is None):
            self.working = None
            return
        if not self.near_enough(game, plan) or self.in_the_way(game, plan):
            name = farm.config.structure(plan.kind).name
            game_state.show_warning(f"Step out of the way of the {name} to build it." if self.near_enough(game, plan)
                                    else f"You stepped away from the {name}.")
            self.working = None
            return
        self._since_stroke += dt
        if self._since_stroke < STROKE_SECONDS:
            return
        # The work goes on blow by blow: each one does the time since the last
        worked = self._since_stroke
        self._since_stroke = 0.0
        self._strike = STRIKE_SHOW_SECONDS
        self._sound(game)
        money = game.depot.money
        outcome = farm.hammer(plan.id, HandsOwner(game), worked / HAMMER_SECONDS_PER_HOUR, game_state.date)
        if game.depot.money < money:
            from ..transaction_feedback import on_money_spent
            on_money_spent(game_state, money - game.depot.money)
        if not outcome.ok or outcome.message:
            game_state.show_warning(outcome.message)
            self.working = None
        farm_map = getattr(game, "farm_map", None)
        if farm_map is not None:
            farm_map.sync(game_state.date)

    @staticmethod
    def _sound(game) -> None:
        sounds = getattr(game, "sounds", None) or {}
        takes = sorted(name for name in sounds if name.startswith("hammer_wood"))
        if takes and hasattr(game, "play_sound"):
            game.play_sound(random.choice(takes), STROKE_VOLUME)

    # -- drawing ------------------------------------------------------------------------------------

    def draw(self, screen: pygame.Surface, view: pygame.Rect, game_map, game_state: 'GameState') -> None:
        """The bar over the plan worked on or pointed at, and what it still takes."""
        self._view, self._game_map = view, game_map
        if not self.in_hand(game_state):
            return
        game = game_state.game
        farm = getattr(game, "farm", None)
        if farm is None:
            return
        tile = game_map.tmx_map.tile_size
        plan = farm.structure(self.working) if self.working is not None else None
        if plan is None:
            world = self._world(pygame.mouse.get_pos())
            plan = self.plan_at(farm, world, tile) if world is not None else None
        if plan is None or plan.built:
            return
        definition = farm.config.structure(plan.kind)
        area = self._area(farm, plan, tile)
        # Over the top of its picture as drawn, else over where it stands
        house = getattr(getattr(game, "farm_map", None), "houses", {}).get(plan.id)
        image = getattr(house, "image", None)
        top_y = area.top
        if image is not None and getattr(house, "y", None) is not None:
            top_y = min(top_y, house.y - image.get_height())
        left, top = game_map.camera.apply(area.left, top_y)
        right, _ = game_map.camera.apply(area.right, top_y)
        width = max(48, int(right - left))
        bar = pygame.Rect(0, 0, width, 9)
        bar.midbottom = (view.x + (left + right) / 2, view.y + top - 6)
        back = pygame.Surface(bar.size, pygame.SRCALPHA)
        back.fill(BAR_BACK)
        screen.blit(back, bar.topleft)
        share = plan.progress(definition)
        if share > 0:
            pygame.draw.rect(screen, BAR_FILL, (bar.x, bar.y, max(2, round(bar.width * share)), bar.height))
        pygame.draw.rect(screen, BAR_LINE, bar, 1)
        lines = [f"{definition.name}  {round(share * 100)} %"]
        if self.working is None:
            lines.append(self._needs(game, farm, plan))
            if not self.near_enough(game, plan):
                lines.append("Step up to it to build")
        font = self._font or getattr(game, "small_font", None) or game.font
        self._font = font
        y = bar.top - 2
        for line in reversed([l for l in lines if l]):
            shadow = font.render(line, True, TEXT_SHADOW)
            text = font.render(line, True, TEXT)
            rect = text.get_rect(midbottom=(bar.centerx, y))
            screen.blit(shadow, rect.move(1, 1))
            screen.blit(text, rect)
            y = rect.top - 1

    @staticmethod
    def _needs(game, farm, plan) -> str:
        """What a plan still takes: its coin, if not paid, and the materials not used yet (and how many are
        carried)."""
        definition = farm.config.structure(plan.kind)
        parts: List[str] = []
        if not plan.paid and definition.coin:
            parts.append(f"{definition.coin:g} coin")
        needed = farm.still_needed(plan.id)
        if needed:
            parts.append(describe_materials(needed))
        if not parts:
            return ""
        carried = [f"{game.depot.carried(good)} {good}" for good in needed]
        return "Takes " + " + ".join(parts) + (f"  (in hand: {', '.join(carried)})" if carried else "")
