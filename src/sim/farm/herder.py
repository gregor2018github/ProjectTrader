"""A herder the player hires to run their farm, as the pen keeper runs Edric's master's.

He is paid ``wage_per_day`` at every midnight out of the owner's money; a day
he cannot be paid he leaves. At each of his ``work_hours`` he goes round every
pen with birds in it:

- an empty trough gets whichever of water and food the pen has less days of
  (water first when it has neither); a trough with water in it is topped up,
  one with a food is topped up with the same food if the feed bin has it and a
  whole unit goes in without spilling;
- the water comes from the farm's own sources as the player's bucket does: a
  built well anywhere on the land gives all he wants, else he draws it out of
  the water barrels (``_pour``); with none, or all dry, he says so once a day
  and an empty trough gets food instead;
- food comes out of the farm's **feed bin**, goods the player put in for him
  (the food the bin holds most of for an empty trough); with none to give, he
  says so once a day;
- he gathers the eggs nobody sits on into a basket of his own
  (``Farm.herder_basket``) and takes the whole dozens to market (the farm's
  ``for_sale``, sold by the game or the runner), unless told to leave them
  lying for the player to pick up.

The rules only; the man on the map is the game's (models/player_farm_view.py).
No pygame.
"""
import datetime
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from .config import TROUGH, WATER_SOURCES, WELL
from .troughs import WATER, TroughContents, units_to_fill

if TYPE_CHECKING:
    from .farm import Farm
    from .layout import Region


@dataclass
class Herder:
    hired: datetime.datetime
    sells_eggs: bool = True
    days_worked: int = 0
    wages_paid: float = 0.0
    out_of_feed_on: Optional[datetime.date] = None     # the day he last said the bin was empty
    out_of_water_on: Optional[datetime.date] = None    # the day he last said there was no water

    def to_dict(self) -> Dict[str, Any]:
        return {"hired": self.hired.isoformat(), "sells_eggs": self.sells_eggs,
                "days_worked": self.days_worked, "wages_paid": self.wages_paid,
                "out_of_feed_on": self.out_of_feed_on.isoformat() if self.out_of_feed_on else None,
                "out_of_water_on": self.out_of_water_on.isoformat() if self.out_of_water_on else None}

    @classmethod
    def from_dict(cls, data: Any) -> Optional["Herder"]:
        if not isinstance(data, dict):
            return None
        try:
            out = data.get("out_of_feed_on")
            dry = data.get("out_of_water_on")
            return cls(datetime.datetime.fromisoformat(data["hired"]), bool(data.get("sells_eggs", True)),
                       int(data.get("days_worked", 0)), float(data.get("wages_paid", 0.0)),
                       datetime.date.fromisoformat(out) if out else None,
                       datetime.date.fromisoformat(dry) if dry else None)
        except (KeyError, TypeError, ValueError):
            return None


def _days_of(farm: "Farm", region: "Region", kind_is_water: bool) -> float:
    """Days the pen's troughs of water (or food) last its birds."""
    birds = max(1, len(farm.birds_in(region)))
    held = sum(c.rations for c in farm.trough_contents_in(region)
               if not c.empty and (c.kind == WATER) == kind_is_water)
    return held / birds


def _bin_food(farm: "Farm", prefer: Optional[str] = None) -> Optional[str]:
    """The food to take out of the bin: `prefer` if it has some, else the one it holds most of."""
    foods = {good: units for good, units in farm.feed_bin.items() if units > 0 and good in farm.config.foods}
    if prefer in foods:
        return prefer
    if not foods:
        return None
    return max(sorted(foods), key=lambda good: foods[good])


def _pour(farm: "Farm", contents: TroughContents) -> bool:
    """Fill a trough with water from the farm's own sources: a well gives all it takes, else the barrels
    are drawn on in turn. Whether it is full (False if there was too little water, or none)."""
    troughs = farm.config.troughs
    start = 0.0 if contents.empty or contents.kind != WATER else contents.rations
    litres = (troughs.water_rations - start) / troughs.water_rations * troughs.water_litres
    if litres <= 1e-9:
        return True
    sources = sorted((s for s in farm.layout.structures.values() if s.kind in WATER_SOURCES and s.built),
                     key=lambda s: (s.kind != WELL, s.id))
    drawn = 0.0
    for source in sources:
        outcome = farm.draw_water(source.id, litres - drawn)
        if outcome:
            drawn += outcome.amount
        if drawn >= litres - 1e-9:
            break
    if drawn > 1e-9:
        contents.kind = WATER
        contents.rations = min(troughs.water_rations, start + drawn / troughs.water_litres * troughs.water_rations)
    return drawn >= litres - 1e-9


def work(farm: "Farm", now: datetime.datetime) -> List[str]:
    """One round of the herder's: the troughs and the eggs of every pen with birds. What he says."""
    herder = farm.herder
    if herder is None:
        return []
    said: List[str] = []
    short_of_feed = short_of_water = False
    for region in farm.layout.pens().pens():
        if not farm.birds_in(region):
            continue
        for trough in sorted(farm.layout.in_pen(region, TROUGH), key=lambda s: s.id):
            contents = farm.troughs.setdefault(trough.id, TroughContents())
            if contents.empty:
                water_first = _days_of(farm, region, True) <= _days_of(farm, region, False)
                if water_first:
                    full = _pour(farm, contents)
                    short_of_water |= not full
                    if not contents.empty:
                        continue
                good = _bin_food(farm)
                if good is None:
                    short_of_feed = True
                    if contents.empty and _days_of(farm, region, True) < 1.0:
                        short_of_water |= not _pour(farm, contents)
                    continue
                _fill_from_bin(farm, contents, good)
            elif contents.kind == WATER:
                short_of_water |= not _pour(farm, contents)
            elif farm.config.troughs.food_rations - contents.rations >= farm.config.foods[contents.kind].rations:
                # topped up only when a whole unit goes in without spilling
                good = _bin_food(farm, contents.kind)
                if good == contents.kind:
                    _fill_from_bin(farm, contents, good, spill=False)
                else:
                    short_of_feed = True
        if herder.sells_eggs:
            eggs = farm.take_eggs(region)
            if eggs:
                farm.herder_basket.add(eggs)
                farm._count("eggs_collected", len(eggs))
    if herder.sells_eggs:
        units = farm.herder_basket.take_dozens(farm.config.laying.eggs_per_unit)
        if units:
            farm.for_sale += units
    if short_of_feed and herder.out_of_feed_on != now.date():
        herder.out_of_feed_on = now.date()
        said.append("Your herder has no feed left in the bin for the chickens.")
    if short_of_water and herder.out_of_water_on != now.date():
        herder.out_of_water_on = now.date()
        said.append("Your herder has too little water for the chickens: build a well, or keep a barrel filled.")
    return said


def _fill_from_bin(farm: "Farm", contents: TroughContents, good: str, spill: bool = True) -> None:
    """Fill a trough from the bin: as many units as fill it (the last one spilt in), or with `spill`
    False only as many as go in whole."""
    units = units_to_fill(contents, good, farm.config)
    if not spill:
        room = farm.config.troughs.food_rations - (0.0 if contents.empty else contents.rations)
        units = int(room // farm.config.foods[good].rations)
    units = min(units, farm.feed_bin.get(good, 0))
    if units <= 0:
        return
    farm.feed_bin[good] -= units
    if farm.feed_bin[good] <= 0:
        del farm.feed_bin[good]
    food = farm.config.foods[good]
    start = 0.0 if contents.empty else contents.rations
    contents.kind = good
    contents.rations = min(farm.config.troughs.food_rations, start + units * food.rations)
    farm._count("feed_units_used", units)
