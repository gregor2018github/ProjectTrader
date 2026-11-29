"""The player's own inventory: what they carry by hand, and their tools.

Opened with I, or from the menu of a click on the player's figure. Goods
are only put into the hands and taken out of them at a warehouse the
player owns (warehouse_inventory), so this window just shows them. Under
them are the player's tools (``Player.tools``): a click on one takes it in
hand and closes the window, a click on the one in hand puts it away (so far
the building hammer, building_hammer.py).
"""

import os
import pygame
from typing import Any, Dict, List, Optional, Tuple, TYPE_CHECKING

from ...config.colors import BEIGE, DARK_BROWN, DARK_GRAY, LIGHT_GRAY
from ...config.constants import PACK_SLOT_SIZE, PICTURES_PATH
from . import building_hammer, felling_axe
from .inventory_window import EMPTY_SLOT, FIRST_SECTION_Y, HAND_ICON_SIZE, SIDE_PAD, InventoryWindow, SlotSection

if TYPE_CHECKING:
    from ...game_state import GameState


PACK = "pack"
TOOLS = "tools"
#: Each tool's name, picture (in assets/pictures), what it is for, and its module (taken in hand, put away)
TOOL_INFO = {
    building_hammer.TOOL: (building_hammer.TOOL_NAME, building_hammer.TOOL_PICTURE,
                           "then hold the left button on a plan on your farm", building_hammer),
    felling_axe.TOOL: (felling_axe.TOOL_NAME, felling_axe.TOOL_PICTURE,
                       "then click a tree on your land and hold the left button", felling_axe),
}
#: The frame of the tool in hand
IN_HAND = (205, 160, 50)
#: The gap between the hands' section and the tools'
TOOLS_GAP = 40

_tool_pictures: Dict[Tuple[str, int], Optional[pygame.Surface]] = {}


def tool_picture(tool: str, size: int) -> Optional[pygame.Surface]:
    """A tool's picture, scaled once to fit `size`."""
    key = (tool, size)
    if key not in _tool_pictures:
        picture = None
        info = TOOL_INFO.get(tool)
        if info is not None:
            try:
                picture = pygame.image.load(os.path.join(PICTURES_PATH, info[1])).convert_alpha()
                picture = pygame.transform.smoothscale(picture, (size, size))
            except (pygame.error, FileNotFoundError):
                picture = None
        _tool_pictures[key] = picture
    return _tool_pictures[key]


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
        tools = SlotSection(TOOLS, max(1, len(self._tools())), 1, pack.bottom + TOOLS_GAP, "Tools", "")
        self._place_panel([pack, tools])

    def _tools(self) -> List[str]:
        player = getattr(self.game_state.game, "player", None)
        return list(getattr(player, "tools", []))

    def _titles(self) -> Tuple[str, str]:
        player = getattr(self.game_state.game, "player", None)
        return "Inventory", getattr(player, "name", "") or "What you carry"

    def _read_slots(self) -> Dict[str, List[Dict[str, Any]]]:
        tools = [{"good": tool, "qty": 1} for tool in self._tools()] or [{"good": None, "qty": 0}]
        return {PACK: [dict(slot) for slot in self.depot.pack_slots], TOOLS: tools}

    def _extra_key(self) -> tuple:
        return (getattr(self.game_state, "tool", None),)

    def _footer(self, slots: Dict[str, List[Dict[str, Any]]]) -> str:
        return f"Value carried:  {self._worth(slots[PACK]):,.0f}g"

    def _slot_tooltip(self, section: SlotSection, slot: Dict[str, Any]) -> str:
        if section.kind == TOOLS:
            if slot["good"] is None:
                return "No tools"
            name, _, use = TOOL_INFO.get(slot["good"], (slot["good"], None, "", None))[:3]
            if getattr(self.game_state, "tool", None) == slot["good"]:
                return f"{name}  ·  in hand: click to put it away"
            return f"{name}  ·  click to take it in hand, {use}"
        if slot["good"] is None:
            return "Free hand  ·  fill it at a warehouse you own"
        return f"{slot['good']}  ·  worth {self._price(slot['good']) * slot['qty']:,.0f}g"

    def _draw_section(self, surf: pygame.Surface, section: SlotSection, slots: List[Dict[str, Any]]) -> None:
        if section.kind != TOOLS:
            super()._draw_section(surf, section, slots)
            return
        heading = self.body_font.render(section.label, True, DARK_BROWN)
        surf.blit(heading, (SIDE_PAD, section.heading_y))
        hint = self.small_font.render("Click a tool to take it in hand", True, DARK_GRAY)
        surf.blit(hint, hint.get_rect(right=self.panel_rect.width - SIDE_PAD, top=section.heading_y + 3))
        in_hand = getattr(self.game_state, "tool", None)
        for (box, _), slot in zip(section.slot_rects, slots):
            box = box.move(-self.panel_rect.x, -self.panel_rect.y)
            if slot["good"] is None:
                pygame.draw.rect(surf, EMPTY_SLOT, box)
                pygame.draw.rect(surf, LIGHT_GRAY, box, 1)
                continue
            pygame.draw.rect(surf, BEIGE, box)
            picture = tool_picture(slot["good"], HAND_ICON_SIZE)
            if picture is not None:
                surf.blit(picture, picture.get_rect(center=box.center))
            if slot["good"] == in_hand:
                pygame.draw.rect(surf, IN_HAND, box, 4)
            else:
                pygame.draw.rect(surf, DARK_BROWN, box, 2)

    def handle_click(self, pos: Tuple[int, int]) -> bool:
        section = self.sections.get(TOOLS)
        index = section.slot_at(pos) if section is not None else None
        tools = self._tools()
        if index is not None and index < len(tools):
            tool = tools[index]
            self._close()
            info = TOOL_INFO.get(tool)
            if info is None:
                return True
            name, _, _, module = info
            held = getattr(self.game_state, "tool", None)
            if held == tool:
                module.put_away(self.game_state)
                self.game_state.show_warning(f"You put the {name.lower()} away.")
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
        else:
            super().handle_event(event)

    def draw(self, alpha_scale: float = 1.0) -> None:
        self._shown = True
        super().draw(alpha_scale)
