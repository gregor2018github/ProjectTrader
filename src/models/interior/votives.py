"""Votive candles on a church's pricket stand (docs/interior_church.md, 5; no pygame).

The stand has a place for each of its candles (the catalog's `votives`, VOTIVE_PLACES of them on the
church's). The player lights one for VOTIVE_COST, booked as a church donation; it burns VOTIVE_HOURS
of game time, shorter the longer it has burnt, and gutters out. Their candles are kept in the room's
state (models/interior/room_state.py, saved), each as the moment it goes out.

The townsfolk light theirs too (`town_candles`): each day a few, at hours of the day drawn from the date
alone, so the stand looks the same every time it is looked at and nothing of theirs is saved. A place
held by a burning candle is not free (`free_places`); the player's go where the town's are not.
"""

import datetime
import random
import zlib
from typing import Dict, Iterable, List, Mapping

VOTIVE_HOURS = 12.0
VOTIVE_COST = 1
#: How many candles the townsfolk light in a day, and between which hours by the clock
TOWN_CANDLES_PER_DAY = (0, 3)
TOWN_CANDLE_HOURS = (7.0, 18.0)


def burning(out_at: datetime.datetime, moment: datetime.datetime) -> float:
    """How much of a candle that goes out at `out_at` is left at `moment`: 1 just lit, 0 burnt out."""
    left = (out_at - moment).total_seconds() / 3600.0 / VOTIVE_HOURS
    return max(0.0, min(1.0, left))


def town_candles(moment: datetime.datetime, places: int, seed: str = "") -> Dict[int, float]:
    """The townsfolk's candles burning at `moment`, by place: how much of each is left. Those lit
    yesterday may still burn; two on one place, the later is kept."""
    found: Dict[int, float] = {}
    if places <= 0:
        return found
    for back in (1, 0):
        day = moment.date() - datetime.timedelta(days=back)
        rng = random.Random(zlib.crc32(f"votives/{seed}/{day.isoformat()}".encode()))
        for _ in range(rng.randint(*TOWN_CANDLES_PER_DAY)):
            place = rng.randrange(places)
            lit = datetime.datetime.combine(day, datetime.time()) + datetime.timedelta(
                hours=rng.uniform(*TOWN_CANDLE_HOURS))
            if lit <= moment:
                left = burning(lit + datetime.timedelta(hours=VOTIVE_HOURS), moment)
                if left > 0:
                    found[place] = left
    return found


def candles_now(player: Mapping[int, datetime.datetime], moment: datetime.datetime, places: int,
                seed: str = "") -> Dict[int, float]:
    """Every candle burning on the stand at `moment`, by place: the town's and the player's (theirs over
    the town's where both are)."""
    lit = town_candles(moment, places, seed)
    for place, out_at in player.items():
        left = burning(out_at, moment)
        if left > 0 and 0 <= place < places:
            lit[place] = left
    return lit


def free_places(burning_now: Iterable[int], places: int) -> List[int]:
    """The places with no candle burning, in order."""
    taken = set(burning_now)
    return [place for place in range(places) if place not in taken]
