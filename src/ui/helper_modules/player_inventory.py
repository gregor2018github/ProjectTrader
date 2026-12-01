"""The player's own inventory: what they carry by hand, and their tools.

Opened with I, or from the menu of a click on the player's figure. Goods
are only put into the hands and taken out of them at a warehouse the
player owns (warehouse_inventory), so this window just shows them. Under
them are the player's tools: first the bare hand (``HAND``, no tool at all),
then ``Player.tools`` (the building hammer, building_hammer.py, the felling
axe, felling_axe.py, and the bucket, water_bucket.py, whose picture shows
whether there is water in it). A click on a tool takes it in hand and closes
the window, a click on the one in hand or on the hand puts it away. Whatever
is in hand, the bare hand too, has a soft golden light breathing round it
(``_draw_glow``).
"""

import math
import os
import time
import pygame
from typing import Any, Dict, List, Optional, Tuple, TYPE_CHECKING

from ...config.colors import BEIGE, DARK_BROWN, DARK_GRAY, LIGHT_GRAY
from ...config.constants import PACK_SLOT_SIZE, PICTURES_PATH
from . import building_hammer, felling_axe, water_bucket
from .inventory_window import EMPTY_SLOT, FIRST_SECTION_Y, HAND_ICON_SIZE, SIDE_PAD, InventoryWindow, SlotSection

if TYPE_CHECKING:
    from ...game_state import GameState


PACK = "pack"
TOOLS = "tools"
#: The bare hand: no tool in it (``GameState.tool`` None). Always first among the tools, never in Player.tools
HAND = "hand"


class _BareHand:
    """The bare hand as a tool: taking it in hand puts whatever tool there was away."""

    @staticmethod
    def take_in_hand(game_state: 'GameState') -> None:
        held = getattr(game_state, "tool", None)
        if held in TOOL_INFO:
            TOOL_INFO[held][3].put_away(game_state)
        game_state.tool = None

    @staticmethod
    def put_away(game_state: 'GameState') -> None:
        pass


#: Each tool's name, picture (in assets/pictures), what it is for, and its module (taken in hand, put away)
TOOL_INFO = {
    building_hammer.TOOL: (building_hammer.TOOL_NAME, building_hammer.TOOL_PICTURE,
                           "then hold the left button on a plan on your farm", building_hammer),
    felling_axe.TOOL: (felling_axe.TOOL_NAME, felling_axe.TOOL_PICTURE,
                       "then click a tree on your land and hold the left button", felling_axe),
    water_bucket.TOOL: (water_bucket.TOOL_NAME, water_bucket.TOOL_PICTURE,
                        "then click a well to fill it and a trough, a barrel or the ground to pour it",
                        water_bucket),
}
#: Each tool's how-to sheet (how_to_sheet.py)
HOW_TO_OF = {building_hammer.TOOL: "building_hammer", felling_axe.TOOL: "felling_axe", water_bucket.TOOL: "bucket"}
HAND_INFO = ("Bare Hand", "cursor_1.png", "", _BareHand)
#: The frame of the tool in hand
IN_HAND = (205, 160, 50)
#: The light round the tool in hand, added to the parchment: its colour, how far it reaches out of the slot,
#: and its breath (its strength between breaths, in GLOW_STEPS steps, each made once)
GLOW_COLOUR = (255, 214, 120)
GLOW_REACH = 12
GLOW_STRENGTH = (0.45, 0.85)
GLOW_STEPS = 8
GLOW_BREATH_S = 1.8
#: The gap between the hands' section and the tools', and between two tools (room for the light)
TOOLS_GAP = 40
TOOL_GAP = 2 * GLOW_REACH

_tool_pictures: Dict[Tuple[str, int], Optional[pygame.Surface]] = {}


def picture_name(tool: str, game=None) -> Optional[str]:
    """The picture a tool shows now (the bucket's full or empty, by what is in it)."""
    if tool == HAND:
        return HAND_INFO[1]
    if tool == water_bucket.TOOL:
        return water_bucket.picture(game)
    info = TOOL_INFO.get(tool)
    return info[1] if info is not None else None


def tool_picture(tool: str, size: int, game=None) -> Optional[pygame.Surface]:
    """A tool's picture as it is now, scaled once to fit `size` (keeping its shape)."""
    name = picture_name(tool, game)
    key = (name, size)
    if key not in _tool_pictures:
        picture = None
        if name is not None:
            try:
                picture = pygame.image.load(os.path.join(PICTURES_PATH, name)).convert_alpha()
                w, h = picture.get_size()
                fit = size / max(w, h)
                picture = pygame.transform.smoothscale(picture, (max(1, round(w * fit)), max(1, round(h * fit))))
            except (pygame.error, FileNotFoundError):
                picture = None
        _tool_pictures[key] = picture
    return _tool_pictures[key]


_glows: Dict[Tuple[int, int, int], pygame.Surface] = {}


def glow_picture(size: Tuple[int, int], level: int = GLOW_STEPS) -> pygame.Surface:
    """A soft light round a box of `size`, fading out over GLOW_REACH, to be added to what is under it
    (black adds nothing, so the box itself is left alone); `level` of GLOW_STEPS is its strength."""
    key = (size[0], size[1], level)
    if key not in _glows:
        w, h = size
        reach = GLOW_REACH
        strength = GLOW_STRENGTH[0] + (GLOW_STRENGTH[1] - GLOW_STRENGTH[0]) * level / GLOW_STEPS
        glow = pygame.Surface((w + 2 * reach, h + 2 * reach))
        glow.fill((0, 0, 0))
        for step in range(reach, 0, -1):
            # From the outside in: each ring a rounded rect a little brighter than the last
            share = strength * (1 - step / (reach + 1)) ** 1.6
            colour = tuple(round(c * share) for c in GLOW_COLOUR)
            rect = pygame.Rect(reach - step, reach - step, w + 2 * step, h + 2 * step)
            pygame.draw.rect(glow, colour, rect, border_radius=step + 3)
        glow.fill((0, 0, 0), pygame.Rect(reach + 3, reach + 3, w - 6, h - 6))
        _glows[key] = glow
    return _glows[key]


def open_player_inventory(game_state: 'GameState') -> None:
    game_state.info_window = PlayerInventory(game_state.screen, game_state)
    game_state.active_house_menu = None


class PlayerInventory(InventoryWindow):
    """A centred overlay showing the goods the player carries and their tools."""

    def __init__(self, screen: pygame.Surface, game_state: 'GameState') -> None:
        super().__init__(screen, game_state)
        self._shown = False
        pack = SlotSection(PACK, len(self.depot.pack_slots), PACK_SLOT_SIZE, FIRST_SECTION_Y,
                           "Carried by hand", "Carrying")
        tools = SlotSection(TOOLS, len(self._tools()), 1, pack.bottom + TOOLS_GAP, "Tools", "")
        tools.col_gap = TOOL_GAP
        self._place_panel([pack, tools])

    def _tools(self) -> List[str]:
        """The bare hand, then the player's tools."""
        player = getattr(self.game_state.game, "player", None)
        return [HAND] + list(getattr(player, "tools", []))

    def _in_hand(self) -> str:
        held = getattr(self.game_state, "tool", None)
        return held if held in self._tools() else HAND

    def _titles(self) -> Tuple[str, str]:
        player = getattr(self.game_state.game, "player", None)
        return "Inventory", getattr(player, "name", "") or "What you carry"

    def _read_slots(self) -> Dict[str, List[Dict[str, Any]]]:
        tools = [{"good": tool, "qty": 1} for tool in self._tools()]
        return {PACK: [dict(slot) for slot in self.depot.pack_slots], TOOLS: tools}

    def _extra_key(self) -> tuple:
        return getattr(self.game_state, "tool", None), water_bucket.picture(self.game_state.game)

    def _footer(self, slots: Dict[str, List[Dict[str, Any]]]) -> str:
        return f"Value carried:  {self._worth(slots[PACK]):,.0f}g"

    def _slot_tooltip(self, section: SlotSection, slot: Dict[str, Any]) -> str:
        if section.kind == TOOLS:
            if slot["good"] is None:
                return "No tools"
            name, _, use = TOOL_INFO.get(slot["good"], (slot["good"], None, "", None))[:3]
            how_to = "  ·  right-click: how to use it" if slot["good"] in HOW_TO_OF else ""
            if getattr(self.game_state, "tool", None) == slot["good"]:
                return f"{name}  ·  in hand: click to put it away{how_to}"
            return f"{name}  ·  click to take it in hand, {use}{how_to}"
        if slot["good"] is None:
            return "Free hand  ·  fill it at a warehouse you own"
        if slot.get("bird") is not None:
            return self._bird_tooltip(slot["bird"], "let it out in one of your pens")
        if slot.get("eggs"):
            return _loose_eggs_words(slot["qty"])
        return f"{slot['good']}  ·  worth {self._price(slot['good']) * slot['qty']:,.0f}g"

    def _draw_section(self, surf: pygame.Surface, section: SlotSection, slots: List[Dict[str, Any]]) -> None:
        if section.kind != TOOLS:
            super()._draw_section(surf, section, slots)
            return
        heading = self.body_font.render(section.label, True, DARK_BROWN)
        surf.blit(heading, (SIDE_PAD, section.heading_y))
        hint = self.small_font.render("Click a tool to take it in hand, right-click: how to use it", True,
                                      DARK_GRAY)
        surf.blit(hint, hint.get_rect(right=self.panel_rect.width - SIDE_PAD, top=section.heading_y + 3))
        in_hand = self._in_hand()
        for (box, _), slot in zip(section.slot_rects, slots):
            box = box.move(-self.panel_rect.x, -self.panel_rect.y)
            if slot["good"] is None:
                pygame.draw.rect(surf, EMPTY_SLOT, box)
                pygame.draw.rect(surf, LIGHT_GRAY, box, 1)
                continue
            pygame.draw.rect(surf, BEIGE, box)
            picture = tool_picture(slot["good"], HAND_ICON_SIZE, self.game_state.game)
            if picture is not None:
                surf.blit(picture, picture.get_rect(center=box.center))
            if slot["good"] == in_hand:
                pygame.draw.rect(surf, IN_HAND, box, 4)
            else:
                pygame.draw.rect(surf, DARK_BROWN, box, 2)

    def _draw_overlay(self, mouse_pos: Tuple[int, int]) -> bool:
        self._draw_glow()
        return False

    def in_hand_box(self) -> Optional[pygame.Rect]:
        """The slot of what is in hand (the bare hand's while no tool is), in screen space."""
        section = self.sections.get(TOOLS)
        tools = self._tools()
        in_hand = self._in_hand()
        if section is None or in_hand not in tools or tools.index(in_hand) >= len(section.slot_rects):
            return None
        return section.slot_rects[tools.index(in_hand)][0]

    def _draw_glow(self) -> None:
        """The soft golden light round what is in hand, breathing slowly."""
        box = self.in_hand_box()
        if box is None:
            return
        breath = 0.5 + 0.5 * math.sin(time.monotonic() * 2 * math.pi / GLOW_BREATH_S)
        glow = glow_picture(box.size, round(breath * GLOW_STEPS))
        self.screen.blit(glow, (box.x - GLOW_REACH, box.y - GLOW_REACH), special_flags=pygame.BLEND_RGB_ADD)

    def handle_click(self, pos: Tuple[int, int]) -> bool:
        section = self.sections.get(TOOLS)
        index = section.slot_at(pos) if section is not None else None
        tools = self._tools()
        if index is not None and index < len(tools):
            tool = tools[index]
            self._close()
            if tool == HAND:
                held = getattr(self.game_state, "tool", None)
                if held in TOOL_INFO:
                    _BareHand.take_in_hand(self.game_state)
                return True
            info = TOOL_INFO.get(tool)
            if info is None:
                return True
            name, _, _, module = info
            held = getattr(self.game_state, "tool", None)
            if held == tool:
                module.put_away(self.game_state)
                return True
            if held in TOOL_INFO:
                TOOL_INFO[held][3].put_away(self.game_state)     # one tool in hand at a time
            module.take_in_hand(self.game_state)
            return True
        return super().handle_click(pos)

    def handle_event(self, event: pygame.event.Event) -> None:
        # I closes it again, as it opened it; the press that opened it is
        # handed on to it too, before it was ever drawn, and is not meant for it
        if event.type == pygame.KEYDOWN and event.key == pygame.K_i:
            if self._shown:
                self._close()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            self.open_how_to_at(event.pos)
        else:
            super().handle_event(event)

    def open_how_to_at(self, pos: Tuple[int, int]) -> bool:
        """A right-click on a tool opens its how-to sheet over the inventory, which comes back when it closes."""
        section = self.sections.get(TOOLS)
        index = section.slot_at(pos) if section is not None else None
        tools = self._tools()
        if index is None or index >= len(tools) or tools[index] not in HOW_TO_OF:
            return False
        from .how_to_sheet import open_how_to
        game_state = self.game_state
        return open_how_to(game_state, HOW_TO_OF[tools[index]], then=lambda: open_player_inventory(game_state))

    def draw(self, alpha_scale: float = 1.0) -> None:
        self._shown = True
        super().draw(alpha_scale)


def _loose_eggs_words(count: int) -> str:
    """A hand of the farm's loose eggs, as its tooltip says it."""
    return (f"{count} loose egg{'s' if count != 1 else ''} from your farm  ·  a dozen are packed into "
            f"a unit of Eggs ({12 - count} to go)")
