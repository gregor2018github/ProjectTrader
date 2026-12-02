"""Going into a building by its front door: the rules, without pygame (docs/interiors.md, 3.2).

The player goes in by walking into the door of a building that has an inside (its Tiled `Interior`):
their feet come up to the door's *entry* (`Door.entry`, the deepest spot a figure can stand before
it) while they are walking towards the house. Whether the door opens to them is `why_not_enter`.
"""

from typing import Any, Optional, Tuple

from ..door import DOOR_DIRECTIONS

#: How near the door's entry the feet must come, along the way in and across it, in px
REACH_PX = 12

LOCKED = "The door is locked."
LEADING = "Flip won't come inside. Take him back to the fold first."


def walks_into(door: Any, feet: Tuple[float, float], velocity: Tuple[float, float]) -> bool:
    """Whether feet at `feet`, moving by `velocity`, are walking into `door`."""
    if door is None or door.entry is None:
        return False
    out_x, out_y = DOOR_DIRECTIONS[door.direction]
    if velocity[0] * out_x + velocity[1] * out_y >= 0:
        return False                         # not walking towards the house
    dx, dy = feet[0] - door.entry[0], feet[1] - door.entry[1]
    along = dx * out_x + dy * out_y          # how far out from the entry, on the way out
    across = abs(dx * out_y) + abs(dy * out_x)
    return -REACH_PX <= along <= REACH_PX and across <= REACH_PX


def why_not_enter(house: Any, *, leading_sheep: bool = False) -> Optional[str]:
    """Why the player may not go into `house` now, or None if they may.

    A home is the player's only once bought (`Home.is_owned`); other buildings with an inside are open.
    """
    if getattr(house, "buy_price", None) is not None and hasattr(house, "is_owned") and not house.is_owned:
        return LOCKED
    if leading_sheep:
        return LEADING
    return None
