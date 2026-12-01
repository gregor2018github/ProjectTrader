"""The farm's ledger: what it took and brought in, season by season, so the player can tell whether it pays.

``Farm.books`` keeps the money by category over the farm's whole life; the
ledger keeps the same, and more, for each season of the calendar
(``SeasonBook``): the money paid and earned by category (the farm's
``LAND``, ``BUILDING``, ``BIRDS``, ``BIRDS_SOLD``, ``WAGES``, ``EGG_SALES``),
the counts the farm keeps in ``Farm.stats`` (eggs laid, gathered, spoiled,
chicks hatched, birds dead...), and two things money does not show: the food
taken out of the owner's stock for the troughs and the feed bin, by good and
at the market's price on the day, and the Eggs the owner was handed, at the
market's price on the day. The farm books into it through ``Farm._pay``,
``_earn``, ``book_sale``, ``_count`` and ``_value``.

``SeasonBook.running_profit`` is what keeping the flock brought in, and
``profit`` that less what was spent on land and building: the eggs (sold by
the herder, and handed to the owner at the market's price), the birds sold,
less the feed (at the market's price), the herder's wage and the birds bought.

A save from before the ledger has its farm's ``books`` and ``stats`` put in
``earlier`` (its food and eggs at market unknown), so the whole farm's figures
still add up. No pygame.
"""
import datetime
import math
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Optional, Tuple

from ..calendar import SEASONS, game_date

#: The money categories (the farm's books' names, farm.py), kept here so the ledger needs no farm
LAND = "Farm Land"
BUILDING = "Farm Buildings"
BIRDS = "Chickens Bought"
BIRDS_SOLD = "Chickens Sold"
WAGES = "Herder's Wage"
EGG_SALES = "Eggs Sold"

#: A season of the calendar: (year, index into SEASONS)
Season = Tuple[int, int]


def season_of(moment: datetime.datetime) -> Season:
    date = game_date(moment)
    return date.year, date.season


def season_name(season: Season) -> str:
    """"Spring 1500"."""
    return f"{SEASONS[season[1]]} {season[0]}"


def previous_season(season: Season) -> Season:
    year, index = season
    return (year, index - 1) if index > 0 else (year - 1, len(SEASONS) - 1)


@dataclass
class SeasonBook:
    """What the farm took and brought in over a season (or several added up, ``plus``)."""
    money: Dict[str, float] = field(default_factory=dict)    # by category: earned +, paid -
    counts: Dict[str, int] = field(default_factory=dict)     # as Farm.stats
    feed: Dict[str, int] = field(default_factory=dict)       # units of each food out of the owner's stock
    feed_value: float = 0.0                                  # what that food was worth at the market
    eggs_value: float = 0.0                                  # what the Eggs handed to the owner were worth

    def money_in(self, category: str) -> float:
        return self.money.get(category, 0.0)

    def count(self, key: str) -> int:
        return self.counts.get(key, 0)

    @property
    def empty(self) -> bool:
        return not (any(self.money.values()) or any(self.counts.values()) or any(self.feed.values()))

    # -- the sums ------------------------------------------------------------------------

    @property
    def eggs_income(self) -> float:
        """The eggs: sold at market by the herder, and handed to the owner at the market's price."""
        return self.money_in(EGG_SALES) + self.eggs_value

    @property
    def income(self) -> float:
        return self.eggs_income + self.money_in(BIRDS_SOLD)

    @property
    def running_costs(self) -> float:
        """Feed, wages and birds bought, as a positive sum."""
        return self.feed_value - self.money_in(WAGES) - self.money_in(BIRDS)

    @property
    def running_profit(self) -> float:
        """What keeping the flock brought in, before land and buildings."""
        return self.income - self.running_costs

    @property
    def outlay(self) -> float:
        """What was spent on land and building (less what came back from things called off), positive."""
        return -(self.money_in(LAND) + self.money_in(BUILDING))

    @property
    def profit(self) -> float:
        return self.running_profit - self.outlay

    def plus(self, other: "SeasonBook") -> "SeasonBook":
        """This and `other` added up (neither changed)."""
        out = SeasonBook(dict(self.money), dict(self.counts), dict(self.feed), self.feed_value + other.feed_value,
                         self.eggs_value + other.eggs_value)
        for key, value in other.money.items():
            out.money[key] = out.money.get(key, 0.0) + value
        for key, value in other.counts.items():
            out.counts[key] = out.counts.get(key, 0) + value
        for key, value in other.feed.items():
            out.feed[key] = out.feed.get(key, 0) + value
        return out

    # -- the save ------------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        return {"money": {k: v for k, v in sorted(self.money.items()) if v},
                "counts": {k: v for k, v in sorted(self.counts.items()) if v},
                "feed": {k: v for k, v in sorted(self.feed.items()) if v},
                "feed_value": self.feed_value, "eggs_value": self.eggs_value}

    @classmethod
    def from_dict(cls, data: Any) -> "SeasonBook":
        if not isinstance(data, dict):
            return cls()
        return cls({str(k): float(v) for k, v in (data.get("money") or {}).items()},
                   {str(k): int(v) for k, v in (data.get("counts") or {}).items()},
                   {str(k): int(v) for k, v in (data.get("feed") or {}).items()},
                   float(data.get("feed_value", 0.0)), float(data.get("eggs_value", 0.0)))


def total(books: Iterable[SeasonBook]) -> SeasonBook:
    out = SeasonBook()
    for book in books:
        out = out.plus(book)
    return out


class FarmLedger:
    """The farm's season books, and what an older save had booked before them (``earlier``)."""

    def __init__(self) -> None:
        self.seasons: Dict[Season, SeasonBook] = {}
        self.earlier: Optional[SeasonBook] = None

    def book_for(self, moment: datetime.datetime) -> SeasonBook:
        """The season book `moment` falls in, made if it has none yet."""
        return self.seasons.setdefault(season_of(moment), SeasonBook())

    def season(self, season: Season) -> SeasonBook:
        """A season's book; an empty one if nothing happened in it."""
        return self.seasons.get(season, SeasonBook())

    def year(self, year: int) -> SeasonBook:
        """The four seasons of a calendar year added up."""
        return total(book for (y, _), book in self.seasons.items() if y == year)

    def whole(self) -> SeasonBook:
        """Every season, and what was booked before them."""
        books = list(self.seasons.values())
        return total(books + ([self.earlier] if self.earlier is not None else []))

    def first_season(self) -> Optional[Season]:
        return min(self.seasons) if self.seasons else None

    # -- booking -------------------------------------------------------------------------

    def book_money(self, moment: datetime.datetime, category: str, amount: float) -> None:
        book = self.book_for(moment)
        book.money[category] = book.money.get(category, 0.0) + amount

    def book_count(self, moment: datetime.datetime, key: str, n: int = 1) -> None:
        if n:
            book = self.book_for(moment)
            book.counts[key] = book.counts.get(key, 0) + n

    def book_feed(self, moment: datetime.datetime, good: str, units: int, value: float) -> None:
        if units > 0:
            book = self.book_for(moment)
            book.feed[good] = book.feed.get(good, 0) + units
            book.feed_value += value

    def book_eggs(self, moment: datetime.datetime, value: float) -> None:
        if value > 0:
            self.book_for(moment).eggs_value += value

    # -- the save ------------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        return {"seasons": [[year, index, book.to_dict()] for (year, index), book in sorted(self.seasons.items())],
                "earlier": self.earlier.to_dict() if self.earlier is not None else None}

    @classmethod
    def from_dict(cls, data: Any) -> "FarmLedger":
        ledger = cls()
        if not isinstance(data, dict):
            return ledger
        for item in data.get("seasons") or ():
            year, index, book = item
            if 0 <= int(index) < len(SEASONS):
                ledger.seasons[(int(year), int(index))] = SeasonBook.from_dict(book)
        if data.get("earlier") is not None:
            ledger.earlier = SeasonBook.from_dict(data["earlier"])
        return ledger

    @classmethod
    def from_older_save(cls, books: Dict[str, float], stats: Dict[str, int]) -> "FarmLedger":
        """The ledger of a farm saved before it: its whole books and counts as ``earlier``."""
        ledger = cls()
        if any(books.values()) or any(stats.values()):
            ledger.earlier = SeasonBook(dict(books), {k: v for k, v in stats.items() if v})
        return ledger


def _coins(amount: float) -> str:
    return f"{abs(amount):,.1f} coin" + ("" if abs(amount) == 1 else "s")


def verdict(ledger: FarmLedger, now: Season) -> str:
    """Whether the farm pays, in a sentence or two: the last whole season's running profit, and how long
    the land and buildings take to pay back at that rate (or that they are paid back, or never will be)."""
    whole = ledger.whole()
    first = ledger.first_season()
    if whole.empty:
        return "Nothing has been booked on your farm yet."
    if first is None or first >= now:
        return "Your farm's first season is not over yet: its figures so far are in the first column."
    last = ledger.season(previous_season(now))
    rate = last.running_profit
    if abs(rate) < 0.05:
        words = "Last season the flock about paid for its keep."
    elif rate > 0:
        words = f"Last season the flock brought in {_coins(rate)} more than it cost to keep."
    else:
        words = f"Last season the flock cost {_coins(rate)} more to keep than it brought in."
    owed = whole.outlay - whole.running_profit
    if whole.outlay <= 0:
        return words
    if owed <= 0:
        return words + " The farm has paid for its land and buildings."
    if rate <= 0.05:
        return words + f" At that rate its land and buildings, still {_coins(owed)} to earn back, never pay for themselves."
    seasons = math.ceil(owed / rate)
    if seasons == 1:
        when = "one more season"
    elif seasons < 2 * len(SEASONS):
        when = f"about {seasons} more seasons"
    else:
        when = f"about {round(seasons / len(SEASONS))} more years"
    return words + f" At that rate its land and buildings ({_coins(owed)} still to earn back) are paid for in {when}."
