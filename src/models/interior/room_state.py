"""What the player has changed in the rooms they go into: shutters closed, a fire put out (no pygame).

Every room starts with its shutters open and its fire burning. `RoomStates` (owned by Game as `rooms`,
saved under "interiors") remembers, by room, the windows whose shutters are shut (by their Tiled object
id) and whether the fire is out; a save without it has everything as it starts.
"""

from typing import Any, Dict, Optional, Set


class RoomStates:
    def __init__(self) -> None:
        self._shut: Dict[str, Set[int]] = {}
        self._fire_out: Set[str] = set()

    # --- the shutters ---

    def shutters_shut(self, room: str, window_id: int) -> bool:
        return window_id in self._shut.get(room, set())

    def shut_windows(self, room: str) -> Set[int]:
        return set(self._shut.get(room, set()))

    def toggle_shutters(self, room: str, window_id: int) -> bool:
        """Open the shutters if shut, shut them if open; whether they are shut now."""
        shut = self._shut.setdefault(room, set())
        if window_id in shut:
            shut.discard(window_id)
            return False
        shut.add(window_id)
        return True

    # --- the fire ---

    def fire_lit(self, room: str) -> bool:
        return room not in self._fire_out

    def set_fire(self, room: str, lit: bool) -> None:
        if lit:
            self._fire_out.discard(room)
        else:
            self._fire_out.add(room)

    # --- the save ---

    def to_save(self) -> Dict[str, Any]:
        rooms = set(self._shut) | self._fire_out
        return {room: {"shut": sorted(self._shut.get(room, ())), "fire_out": room in self._fire_out}
                for room in sorted(rooms) if self._shut.get(room) or room in self._fire_out}

    def load(self, saved: Optional[Dict[str, Any]]) -> None:
        self._shut = {}
        self._fire_out = set()
        for room, state in (saved or {}).items():
            shut = {int(i) for i in state.get("shut", ())}
            if shut:
                self._shut[room] = shut
            if state.get("fire_out"):
                self._fire_out.add(room)
