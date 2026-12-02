"""What the player has changed in the rooms they go into: shutters closed, a fire put out, candles lit,
the bell rung (no pygame).

Every room starts with its shutters open and its fire burning. `RoomStates` (owned by Game as `rooms`,
saved under "interiors") remembers, by room, the windows whose shutters are shut (by their Tiled object
id), whether the fire is out, the votive candles the player has lit on its pricket stand (by place, the
moment each goes out, models/interior/votives.py; those burnt out are forgotten) and the day its bell was
last rung by the player; a save without it has everything as it starts.
"""

import datetime
from typing import Any, Dict, Optional, Set


class RoomStates:
    def __init__(self) -> None:
        self._shut: Dict[str, Set[int]] = {}
        self._fire_out: Set[str] = set()
        self._votives: Dict[str, Dict[int, datetime.datetime]] = {}
        self._bell: Dict[str, datetime.date] = {}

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

    # --- the votive candles ---

    def votives(self, room: str, now: datetime.datetime) -> Dict[int, datetime.datetime]:
        """The player's candles still burning in the room at `now`: place to the moment it goes out."""
        lit = {place: out for place, out in self._votives.get(room, {}).items() if out > now}
        if lit:
            self._votives[room] = lit
        else:
            self._votives.pop(room, None)
        return dict(lit)

    def light_votive(self, room: str, place: int, out_at: datetime.datetime) -> None:
        self._votives.setdefault(room, {})[place] = out_at

    # --- the bell ---

    def bell_rung_on(self, room: str) -> Optional[datetime.date]:
        return self._bell.get(room)

    def ring_bell(self, room: str, day: datetime.date) -> None:
        self._bell[room] = day

    # --- the save ---

    def to_save(self) -> Dict[str, Any]:
        rooms = set(self._shut) | self._fire_out | set(self._votives) | set(self._bell)
        saved = {}
        for room in sorted(rooms):
            state: Dict[str, Any] = {}
            if self._shut.get(room) or room in self._fire_out:
                state.update(shut=sorted(self._shut.get(room, ())), fire_out=room in self._fire_out)
            if self._votives.get(room):
                state["votives"] = {str(place): out.isoformat() for place, out in sorted(self._votives[room].items())}
            if room in self._bell:
                state["bell"] = self._bell[room].isoformat()
            if state:
                saved[room] = state
        return saved

    def load(self, saved: Optional[Dict[str, Any]]) -> None:
        self._shut = {}
        self._fire_out = set()
        self._votives = {}
        self._bell = {}
        for room, state in (saved or {}).items():
            shut = {int(i) for i in state.get("shut", ())}
            if shut:
                self._shut[room] = shut
            if state.get("fire_out"):
                self._fire_out.add(room)
            votives = {int(place): datetime.datetime.fromisoformat(out)
                       for place, out in (state.get("votives") or {}).items()}
            if votives:
                self._votives[room] = votives
            if state.get("bell"):
                self._bell[room] = datetime.date.fromisoformat(state["bell"])
