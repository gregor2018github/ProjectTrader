"""Who comes in and sits down in a room, and where (no pygame; the seats are models/interior/seats.py).

A room's `Crowd` (its TMX map property) says who: `tavern` (an inn's taproom) or `church`. Each calendar day
is drawn once from the room's name and the date, so it goes the same way every time it is looked at:

    tavern   townsfolk drop in all day while the inn is open, by the hour's share of its seats (`TAVERN_BY_HOUR`:
             a few in the morning, more at noon, most of an evening), each staying TAVERN_STAY hours
    church   on a Sunday the congregation comes in for the morning's mass (`MASS`) and fills the pews from the
             front (`MASS_SHARE` of them); on a weekday now and then someone comes in to pray (`PRAYERS`)

Each visit arrives, takes the first free seat it would choose (`Visit.seats`, its own order: in church the
front pews first) and leaves again, so people come and go one at a time and nobody moves to another seat.
A seat the player sits on is not taken while they sit there (`PlayerSitting`, the stretches of the day they
sat); those already sitting stay where they are. A visit finding no seat free goes home again unseen.

Who comes is drawn from the townsfolk whose sprites face all four ways (`crowd_pool`), nobody twice at once;
in an inn only the Poor, Commons, Burghers and traders, in church everyone.
"""

import datetime
import os
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from ...sim.calendar import WEEKDAYS, game_date

TAVERN, CHURCH = "tavern", "church"
#: The share of an inn's seats taken by the hour of the clock (none outside these: the inn is shut)
TAVERN_BY_HOUR: Dict[int, float] = {
    6: 0.04, 7: 0.04, 8: 0.05, 9: 0.05, 10: 0.10, 11: 0.20, 12: 0.40, 13: 0.35, 14: 0.15, 15: 0.12, 16: 0.15,
    17: 0.30, 18: 0.45, 19: 0.60, 20: 0.65, 21: 0.60, 22: 0.40, 23: 0.25,
}
TAVERN_STAY = (0.5, 2.5)         # hours a guest stays, at the least and most
TAVERN_CLOSES = 24.0             # the hour everyone has left by
#: The Sunday mass: when the congregation comes in, when the mass ends, how long it takes them to leave (hours)
MASS = (8.5, 9.0, 10.0, 0.3)
MASS_SHARE = 0.7                 # of the pews' seats
PRAYERS = (2, 4)                 # weekday visitors to the church, at the least and most
PRAYER_HOURS = (7.0, 18.5)       # when they come
PRAYER_STAY = (0.25, 0.75)
#: The pieces the church's congregation sits on (its pews; the choir's stalls are the clergy's)
CHURCH_PIECES = ("Pew",)
#: Who may come into an inn, by their sprite folder's first word
TAVERN_CLASSES = ("poor", "commons", "middling", "trader")
NPC_SPRITES = os.path.join("assets", "map_sprites", "figurines", "humans", "npcs")
SLOT_HOURS = 0.5                 # arrivals are drawn for each half hour


@dataclass(frozen=True)
class Visit:
    """Someone coming in: their sprite folder, when they come and go (hours of the day) and the seats they
    would take, the first free one of them."""
    who: str
    arrive: float
    leave: float
    seats: Tuple[int, ...]


@dataclass
class PlayerSitting:
    """The stretches of each day the player sat on a seat of a room: (seat index, from, until; None still)."""
    stretches: Dict[Tuple[str, datetime.date], List[Tuple[int, float, Optional[float]]]] = field(default_factory=dict)

    def sit(self, room: str, seat: int, moment: datetime.datetime) -> None:
        self.stretches.setdefault((room, moment.date()), []).append((seat, hours_of(moment), None))

    def stand(self, room: str, moment: datetime.datetime) -> None:
        days = [key for key in self.stretches if key[0] == room]
        for key in days:
            spans = self.stretches[key]
            for i, (seat, start, end) in enumerate(spans):
                if end is None:
                    spans[i] = (seat, start, hours_of(moment) if key[1] == moment.date() else 24.0)

    def blocked(self, room: str, day: datetime.date) -> List[Tuple[int, float, float]]:
        """The seats the player kept that day: (seat, from, until), until the end of the day if still sitting."""
        return [(seat, start, 24.0 if end is None else end) for seat, start, end in self.stretches.get((room, day), ())]


def hours_of(moment: datetime.datetime) -> float:
    return moment.hour + moment.minute / 60 + moment.second / 3600


def crowd_pool(crowd: str, root: str = NPC_SPRITES) -> List[str]:
    """The sprite folders of the townsfolk who may come: those with a standing sprite facing each way."""
    if not os.path.isdir(root):
        return []
    pool = []
    for folder in sorted(os.listdir(root)):
        cls, _, name = folder.partition("_")
        if not name or (crowd == TAVERN and cls not in TAVERN_CLASSES):
            continue
        if all(os.path.isfile(os.path.join(root, folder, f"{name}_{way}_static.png"))
               for way in ("front", "back", "left", "right")):
            pool.append(folder)
    return pool


def _rng(room: str, day: datetime.date) -> random.Random:
    return random.Random(f"seated:{room}:{day.isoformat()}")


def day_visits(crowd: str, room: str, day: datetime.date, seats: Sequence[Tuple[int, float]],
               pool: Sequence[str]) -> List[Visit]:
    """The visits of one day, in the order they arrive. `seats` are the seats the crowd sits on: (index,
    how far back in the room, the front first: its hips' y)."""
    if not seats or not pool or crowd not in (TAVERN, CHURCH):
        return []
    rng = _rng(room, day)
    visits: List[Visit] = []
    indices = [index for index, _ in seats]

    deck: List[str] = []

    def who() -> str:
        """The next of the townsfolk, each once before anyone comes a second time that day."""
        if not deck:
            deck.extend(pool)
            rng.shuffle(deck)
        return deck.pop()

    if crowd == TAVERN:
        for hour, share in sorted(TAVERN_BY_HOUR.items()):
            for half in (0.0, SLOT_HOURS):
                mean_stay = sum(TAVERN_STAY) / 2
                expected = share * len(seats) * SLOT_HOURS / mean_stay
                count = int(expected) + (1 if rng.random() < expected - int(expected) else 0)
                for _ in range(count):
                    arrive = hour + half + rng.random() * SLOT_HOURS
                    leave = min(TAVERN_CLOSES, arrive + rng.uniform(*TAVERN_STAY))
                    order = indices[:]
                    rng.shuffle(order)
                    visits.append(Visit(who(), arrive, leave, tuple(order)))
    elif game_date(day).weekday == WEEKDAYS.index("Sunday"):   # the game calendar's Sunday: the mass
        come, start, end, going = MASS
        front_first = [index for index, _ in sorted(seats, key=lambda s: (s[1], rng.random()))]
        for _ in range(round(MASS_SHARE * len(seats))):
            arrive = rng.uniform(come, start)
            # each comes for a seat a little way back from the first free one: the front fills first, unevenly
            order = front_first[:]
            skip = min(len(order) - 1, int(rng.expovariate(0.5)))
            order = order[skip:] + order[:skip]
            visits.append(Visit(who(), arrive, end + rng.random() * going, tuple(order)))
    else:
        for _ in range(rng.randint(*PRAYERS)):
            arrive = rng.uniform(*PRAYER_HOURS)
            order = indices[:]
            rng.shuffle(order)
            visits.append(Visit(who(), arrive, arrive + rng.uniform(*PRAYER_STAY), tuple(order)))
    visits.sort(key=lambda v: v.arrive)
    return visits


def seated_at(visits: Sequence[Visit], hour: float,
              blocked: Sequence[Tuple[int, float, float]] = ()) -> List[Tuple[int, str]]:
    """Who sits where at `hour` of the day: (seat index, sprite folder). A seat the player keeps (`blocked`:
    seat, from, until) is not taken by anyone arriving meanwhile; nobody sits twice at once."""
    taken: Dict[int, Tuple[float, str]] = {}          # seat -> (leaves, who)
    present: List[Tuple[int, str]] = []
    for visit in visits:
        if visit.arrive > hour:
            break
        for seat in [s for s, (leaves, _) in taken.items() if leaves <= visit.arrive]:
            del taken[seat]
        if any(person == visit.who for _, person in taken.values()):
            continue                                     # already in: drawn twice the same day, comes once
        choice = next((seat for seat in visit.seats if seat not in taken and not any(
            b_seat == seat and start <= visit.arrive < until for b_seat, start, until in blocked)), None)
        if choice is None:
            continue
        taken[choice] = (visit.leave, visit.who)
    for seat, (leaves, person) in sorted(taken.items()):
        if leaves > hour:
            present.append((seat, person))
    return present


class Crowd:
    """A room's crowd: its days drawn once each (`at` for who sits where now)."""

    def __init__(self, crowd: str, room: str, seats: Sequence[Tuple[int, float]], pool: Sequence[str]):
        self.crowd = crowd
        self.room = room
        self.seats = list(seats)
        self.pool = list(pool)
        self._days: Dict[datetime.date, List[Visit]] = {}

    def at(self, moment: datetime.datetime, sitting: Optional[PlayerSitting] = None) -> List[Tuple[int, str]]:
        day = moment.date()
        if day not in self._days:
            self._days = {day: day_visits(self.crowd, self.room, day, self.seats, self.pool)}
        blocked = sitting.blocked(self.room, day) if sitting is not None else []
        return seated_at(self._days[day], hours_of(moment), blocked)
