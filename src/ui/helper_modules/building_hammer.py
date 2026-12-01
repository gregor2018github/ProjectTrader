"""The building hammer: the player's tool for raising what they planned on their farm.

Nothing on the farm builds itself. The build mode (farm_build_mode.py) only lays
out plans, for nothing, shown on the map as faint previews; the player raises
them with this hammer. It is a tool in their inventory (``Player.tools``,
``TOOL``): a click on it there takes it in hand (``GameState.tool``), and the
pointer becomes the hammer (``cursor.py``: "hammer", "hammer_strike").

With it in hand the player stands by a plan (within ``REACH_TILES``) and holds
the left button on it: they step up to it, in front of it on their side
(``stand_spot``), face it and swing the mallet as the felling axe is swung,
with the woodhacking minigame's figure (``tool_work.py``). Every blow does the
work of the time since the last: each ``HAMMER_SECONDS_PER_HOUR`` of real time
at it is an hour of the plan's work done (``Farm.hammer``), with a
``hammer_wood_*`` sound and the pointer swung down. The
first blow pays the plan's coin out of the purse, and its Wood and Stone are
used a unit at a time as the work goes on, out of what the player carries
(``HandsOwner``: the goods in their hands, which are filled at their storage),
so a big building may take more than one trip. Letting go ends the work once
the swing in hand is through; walking off or running out of what it takes
stops it at once. What was done is kept. Escape or a
right-click puts the hammer away. A bar over the plan shows how far it is, and
hovering one says what it still takes.

What the build mode's Take Down marked (``Structure.teardown``) stands with a
red cross over it (``draw_teardown_marks``, drawn whether the hammer is in hand
or not) until it is hammered down the same way: its ``teardown_hours`` of work
(``Farm.hammer`` tears it, ``Farm.teardown_progress``), the bar red and
emptying, and then it is gone (``Farm.demolish``: something half built pays
back its coin and materials).
"""
import math
import random
from typing import TYPE_CHECKING, List, Optional, Tuple

import pygame

from ...models.player_farm import HandsOwner
from ...sim.farm.farm import describe_materials
from ..layout_modules.chopping_pose import HAMMER
from .tool_work import ToolWork

if TYPE_CHECKING:
    from ...game_state import GameState

#: The tool's key in ``Player.tools`` and ``GameState.tool``
TOOL = "building_hammer"
TOOL_NAME = "Building Hammer"
TOOL_PICTURE = "tool_building_hammer.png"
#: Remembered in ``Statistics.minigame_tips_seen`` once the hammer's how-to sheet has been shown
TIP_SEEN = "building_hammer_howto"
#: Real seconds of holding the button for an hour of a plan's work (a fence's 2 hours: 4 seconds, a medium
#: coop's 36: over a minute, to be done over several goes if need be)
HAMMER_SECONDS_PER_HOUR = 2.0
#: How near the player must stand to a plan to work on it, in tiles from its edge
REACH_TILES = 2.0
#: How far in front of a plan's base line the player stands, in world pixels, so they are drawn in front of it
STAND_IN_FRONT_PX = 3
#: How far into a building's side the mallet's head lands, in world pixels
BITE_PX = 4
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
#: Taking down: the bar's colour, and the cross over what is marked to come down
TEAR_FILL = (205, 70, 52)
CROSS = (214, 40, 34)
CROSS_OUTLINE = (60, 12, 10)
#: The cross's size over a building, as a share of its smaller side, and over a fence, in tiles
CROSS_SHARE = 0.6
CROSS_EDGE_TILES = 0.55
CROSS_MIN_PX = 10


def has_tool(game, tool: str = TOOL) -> bool:
    player = getattr(game, "player", None)
    return tool in getattr(player, "tools", ())


def take_in_hand(game_state: 'GameState', tool: str = TOOL) -> None:
    """Take a tool in hand (or put it away again, if it already is)."""
    if getattr(game_state, "tool", None) == tool:
        put_away(game_state)
        return
    game_state.tool = tool
    if tool == TOOL:                         # the first time, how it works (how_to_sheet.py)
        from .how_to_sheet import BUILDING_HAMMER, show_once
        show_once(game_state, BUILDING_HAMMER)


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
        #: The player stepping up to the plan and swinging (tool_work.py)
        self.work = ToolWork(HAMMER)
        self.holding = False
        #: Seconds at the work since the last blow: what the next blow does
        self._since_blow = 0.0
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
        return "hammer_strike" if self.work.striking else "hammer"

    def stop(self) -> None:
        self.working = None
        self.holding = False
        self.work.stop()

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
        """The plan (a structure not built yet, or one marked to come down) the pointer is on, the nearest if
        several."""
        wx, wy = world
        best, best_distance = None, None
        for structure in farm.layout.structures.values():
            if structure.built and not structure.teardown:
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

    def in_the_way(self, game, structure, feet: Optional[Tuple[float, float]] = None) -> bool:
        """Whether the player's feet (or feet standing there) are where the structure goes (it would shut them
        in)."""
        fx, fy = feet or self._game_map.map_player.feet
        box = pygame.Rect(fx - PLAYER_FEET[0] / 2, fy - PLAYER_FEET[1], *PLAYER_FEET)
        return box.colliderect(self._area(game.farm, structure, self._game_map.tmx_map.tile_size))

    def stand_spot(self, game, structure, right: Optional[bool] = None) -> Tuple[Tuple[float, float], bool]:
        """Where the player stands to build a plan, and whether they face right: on their own side of it (or
        the side `right` says), the mallet's head reaching it; in front of a building or a fence across (their
        base line), beside a fence running down the picture."""
        tile = self._game_map.tmx_map.tile_size
        player = self._game_map.map_player
        area = self._area(game.farm, structure, tile)
        fx, fy = player.feet
        reach = self.work.reach(player)
        if right is None:
            right = fx <= area.centerx
        clear = PLAYER_FEET[0] / 2 + 1
        if structure.is_edge and structure.edge[2] == "v":
            x = area.centerx - max(reach, clear) if right else area.centerx + max(reach, clear)
            y = min(max(fy, area.top + PLAYER_FEET[1]), area.bottom + STAND_IN_FRONT_PX)
            return (x, y), right
        if structure.is_edge:
            target = area.centerx
        else:
            target = area.left + BITE_PX if right else area.right - BITE_PX
        x = target - reach if right else target + reach
        return (x, area.bottom + STAND_IN_FRONT_PX), right

    def start(self, game, plan) -> None:
        """Set to work on a plan: step up to it and swing (from where they stand if they cannot stand there)."""
        if self.working != plan.id:
            self.work.stop()
            self._since_blow = 0.0
        self.working = plan.id
        self.holding = True
        standable = getattr(self._game_map.tmx_map, "is_standable", None)
        own, right = self.stand_spot(game, plan)
        # The player's own side of it, else the other; with neither free they work from where they stand
        for spot, facing in ((own, right), self.stand_spot(game, plan, not right)):
            if ((standable is None or standable(*spot)) and not self.in_the_way(game, plan, spot)
                    and self._reaches(game, plan, spot)):
                self.work.begin(self._game_map.map_player, spot, facing)
                return
        fx, _ = self._game_map.map_player.feet
        self.work.begin(self._game_map.map_player, None, fx <= self._area(game.farm, plan,
                                                                         self._game_map.tmx_map.tile_size).centerx)

    def _reaches(self, game, plan, feet: Tuple[float, float]) -> bool:
        tile = self._game_map.tmx_map.tile_size
        area = self._area(game.farm, plan, tile)
        dx = max(area.left - feet[0], 0, feet[0] - area.right)
        dy = max(area.top - feet[1], 0, feet[1] - area.bottom)
        return math.hypot(dx, dy) <= REACH_TILES * tile

    # -- input --------------------------------------------------------------------------------

    def handle_event(self, event: pygame.event.Event, game_state: 'GameState') -> bool:
        """Take the map's clicks while the hammer is in hand: True when one was the hammer's."""
        if not self.in_hand(game_state):
            return False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            put_away(game_state)
            return True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.holding = False                       # the swing in hand is finished, then the work stops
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
            game_state.show_hint(f"Step up to the {name} to {'take it down' if plan.teardown else 'build it'}.")
            return True
        why = farm.why_not_hammer(plan.id, HandsOwner(game))
        if not why and self.in_the_way(game, plan):
            why = f"Step out of the way first: you stand where the {name} goes."
        if why:
            game_state.show_hint(why)
            return True
        self.start(game, plan)
        return True

    # -- each frame -----------------------------------------------------------------------------

    def update(self, dt: float, game_state: 'GameState') -> None:
        """Step up to the plan and swing while the button is held; each blow does the work of the time since
        the last."""
        if self.working is None:
            return
        game = game_state.game
        farm = getattr(game, "farm", None)
        plan = farm.structure(self.working) if farm is not None else None
        player = self._game_map.map_player if self._game_map is not None else None
        if (plan is None or (plan.built and not plan.teardown) or not self.in_hand(game_state) or game_state.info_window or player is None
                or not getattr(game_state, "is_map_visible", True)
                or getattr(player, "vel_x", 0) or getattr(player, "vel_y", 0)):
            self.stop()
            return
        if not pygame.mouse.get_pressed()[0]:
            self.holding = False
        if not self.work.stepping and (not self.near_enough(game, plan) or self.in_the_way(game, plan)):
            name = farm.config.structure(plan.kind).name
            doing = "take it down" if plan.teardown else "build it"
            game_state.show_hint(f"Step out of the way of the {name} to {doing}." if self.near_enough(game, plan)
                                    else f"You stepped away from the {name}.")
            self.stop()
            return
        stepping = self.work.stepping
        struck, finished = self.work.step(dt, player, self._game_map.tmx_map.tile_size, self.holding)
        if not stepping:
            self._since_blow += dt
        if struck:
            self._blow(game_state, game, farm, plan)
        if finished:
            self.working = None

    def _blow(self, game_state: 'GameState', game, farm, plan) -> None:
        """A blow lands: the work of the time since the last one, its sound, the coin paid at the first."""
        worked, self._since_blow = self._since_blow, 0.0
        self._sound(game)
        money = game.depot.money
        outcome = farm.hammer(plan.id, HandsOwner(game), worked / HAMMER_SECONDS_PER_HOUR, game_state.date)
        if game.depot.money < money:
            from ..transaction_feedback import on_money_spent
            on_money_spent(game_state, money - game.depot.money)
        if not outcome.ok or outcome.message:
            game_state.show_hint(outcome.message)
            self.stop()
            self.work.face(self._game_map.map_player)
        farm_map = getattr(game, "farm_map", None)
        if farm_map is not None:
            farm_map.sync(game_state.date)

    def queue_entries(self, render_queue: List[dict], game_map, offset_x: int, offset_y: int) -> None:
        """Put the player swinging the mallet in place of their own frame in the map's render queue."""
        self._game_map = game_map
        if self.working is not None:
            self.work.queue_entry(render_queue, game_map, offset_x, offset_y)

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
        if plan is None or (plan.built and not plan.teardown):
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
        if plan.teardown:
            torn = farm.teardown_progress(plan)
            share = 1.0 - torn                  # what still stands, emptying as it comes down
            fill = TEAR_FILL
            lines = [f"Taking down the {definition.name}  {round(torn * 100)} %"]
        else:
            share = plan.progress(definition)
            fill = BAR_FILL
            lines = [f"{definition.name}  {round(share * 100)} %"]
        if share > 0:
            pygame.draw.rect(screen, fill, (bar.x, bar.y, max(2, round(bar.width * share)), bar.height))
        pygame.draw.rect(screen, BAR_LINE, bar, 1)
        if self.working is None:
            if not plan.teardown:
                lines.append(self._needs(game, farm, plan))
            if not self.near_enough(game, plan):
                lines.append("Step up to it to take it down" if plan.teardown else "Step up to it to build")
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


def draw_teardown_marks(screen: pygame.Surface, view: pygame.Rect, game_map, game) -> None:
    """A red cross over everything of the farm marked to come down, until the hammer has taken it down."""
    farm = getattr(game, "farm", None)
    if farm is None:
        return
    marked = [s for s in farm.layout.structures.values() if s.teardown]
    if not marked:
        return
    tile = game_map.tmx_map.tile_size
    zoom = game_map.camera.zoom
    houses = getattr(getattr(game, "farm_map", None), "houses", {}) or {}
    for structure in marked:
        if structure.is_edge:
            x, y, way = structure.edge
            cx, cy = ((x + 0.5) * tile, y * tile) if way == "h" else (x * tile, (y + 0.5) * tile)
            size = CROSS_EDGE_TILES * tile
            cy -= tile * 0.5 if way == "h" else 0          # over the fence's picture, which rises over its line
        else:
            width, height = farm.config.structure(structure.kind).footprint
            area = pygame.Rect(structure.tile[0] * tile, structure.tile[1] * tile, width * tile, height * tile)
            house = houses.get(structure.id)
            image = getattr(house, "image", None)
            top = area.top
            if image is not None and getattr(house, "y", None) is not None:
                top = min(top, house.y - image.get_height())
            cx, cy = area.centerx, (top + area.bottom) / 2
            size = CROSS_SHARE * min(area.width, area.bottom - top)
        sx, sy = game_map.camera.apply(cx, cy)
        half = max(CROSS_MIN_PX, size * zoom) / 2
        centre = (view.x + sx, view.y + sy)
        if not view.inflate(half * 2, half * 2).collidepoint(centre):
            continue
        thick = max(3, round(half / 4))
        for colour, width in ((CROSS_OUTLINE, thick + 2), (CROSS, thick)):
            for dx in (-1, 1):
                pygame.draw.line(screen, colour, (centre[0] - half, centre[1] - dx * half),
                                 (centre[0] + half, centre[1] + dx * half), width)
