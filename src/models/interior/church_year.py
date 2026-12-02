"""The church's year on the game calendar (docs/interior_church.md, 9.7; no pygame).

The altar's frontal hangs in the colour of the time of year (`frontal`): white for the Easter season,
which is the Spring here, and for the winter's first days before Lent; green through Summer and Autumn;
and in Lent the plain unbleached linen of the Lenten array, which also veils the statues and the
reredos (`veiled`). Easter Sunday, the winter's last day, is white again.

A piece of furniture or the back wall may have other pictures by name (the catalog's `alts`): the
altar one per frontal colour, a statue a `veiled` one. `alt_for` says which of a piece's pictures
shows at a moment, None for its own.
"""

import datetime
from typing import Iterable, Optional

from ...sim.calendar import SEASONS, game_date, is_easter, is_lent

GREEN, WHITE, LENT = "green", "white", "lent"
VEILED = "veiled"
#: The colour of each season's frontal, but for the winter's Lent (`frontal`)
SEASON_FRONTALS = {"Spring": WHITE, "Summer": GREEN, "Autumn": GREEN, "Winter": WHITE}


def frontal(moment: datetime.datetime) -> str:
    """The colour the altar's frontal hangs in at `moment`: 'white', 'green' or 'lent'."""
    if is_lent(moment):
        return LENT
    if is_easter(moment):
        return WHITE
    return SEASON_FRONTALS[SEASONS[game_date(moment).season]]


def veiled(moment: datetime.datetime) -> bool:
    """Whether the statues and the reredos are veiled: through Lent, not on Easter Sunday."""
    return is_lent(moment)


def alt_for(names: Iterable[str], moment: datetime.datetime) -> Optional[str]:
    """Which of a piece's other pictures (by their `names`) shows at `moment`, or None for its own: the
    veiled one in Lent, else the one named after the frontal's colour, if it has them."""
    names = set(names)
    if VEILED in names and veiled(moment):
        return VEILED
    colour = frontal(moment)
    return colour if colour in names else None
