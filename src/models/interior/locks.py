"""Who may pass a door inside a building (docs/interior_grey_griffin.md, 5): no pygame.

A door inside (`InteriorMap.doors`, a `Door` object on a room's `Room` layer) names its lock in Tiled:

    none         always open
    booked_room  open while the player holds a room at this inn (models/inn_rooms.py)
    occupied     another guest's room: always shut
    private      the innkeeper's private rooms, not for guests: always shut

`why_shut` says why a door will not let the player through, or None if it opens. A door's own `Says`
replaces the lock's words. A lock not known here keeps the door shut.
"""

from typing import Optional

NONE = "none"
BOOKED_ROOM = "booked_room"
OCCUPIED = "occupied"
PRIVATE = "private"

SAYS = {
    BOOKED_ROOM: "Your room is not booked. Ask at the counter.",
    OCCUPIED: "Occupied. Someone has this room.",
    PRIVATE: "These are the innkeeper's private rooms, not for guests.",
}
LOCKED = "The door is locked."


def why_shut(lock: str, *, room_booked: bool = False, says: str = "") -> Optional[str]:
    """Why a door with `lock` stays shut to the player, or None if it lets them through."""
    if lock == NONE or (lock == BOOKED_ROOM and room_booked):
        return None
    return says or SAYS.get(lock, LOCKED)
