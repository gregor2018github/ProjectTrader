"""What is in the farm's troughs, and how a pen eats and drinks from them.

A trough holds water or one food (a good of the data file's ``foods``), whichever
goes in first, until it runs dry or is tipped out; it is measured in rations, a
hen's food or water for a day. A full one holds ``water_rations`` of water or
``food_rations`` of food. Water is free (carried from the farm's water in the
player's bucket, by the litre: ``water_litres`` fill a trough); a food comes out of the owner's stock, ``FoodDef.rations`` to a
unit, as many whole units as there is room for (the last one spilt in if it
does not quite fit).

Each hour the birds of a pen want what their bellies lack; ``share_out`` takes
it from the pen's troughs of that kind, evenly from each by what it holds, or
shares what there is when it is not enough, and says what the food eaten does
(the mix of foods by rations). No pygame.
"""
import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .config import FarmConfig

WATER = "water"
#: The picture's fill levels: empty, then a quarter full to brim full
LEVELS = 4
EMPTY_BELOW = 1e-6


@dataclass
class TroughContents:
    kind: Optional[str] = None       # WATER, a food good, or None while empty
    rations: float = 0.0

    @property
    def empty(self) -> bool:
        return self.kind is None or self.rations <= EMPTY_BELOW

    def capacity(self, config: FarmConfig) -> float:
        return config.troughs.water_rations if self.kind == WATER else config.troughs.food_rations

    def fill(self, config: FarmConfig) -> float:
        """0 empty to 1 brim full."""
        return 0.0 if self.empty else min(1.0, self.rations / self.capacity(config))

    def level(self, config: FarmConfig) -> int:
        """0 empty, then 1 (a little in it) to LEVELS (full or nearly)."""
        if self.empty:
            return 0
        return max(1, min(LEVELS, math.ceil(self.fill(config) * LEVELS - 1e-6)))

    def takes(self, kind: str, config: FarmConfig) -> bool:
        """Whether `kind` may go in: it is empty or holds the same, and has room."""
        return (self.empty or self.kind == kind) and self.fill(config) < 1.0 - 1e-6

    def settle(self) -> None:
        if self.rations <= EMPTY_BELOW:
            self.kind, self.rations = None, 0.0

    def to_list(self) -> list:
        return [self.kind, self.rations]


def units_to_fill(contents: TroughContents, good: str, config: FarmConfig) -> int:
    """Whole units of a food filling the trough up takes (at least one while it has room), 0 if it
    cannot take it."""
    food = config.foods.get(good)
    if food is None or not contents.takes(good, config):
        return 0
    room = config.troughs.food_rations - (0.0 if contents.empty else contents.rations)
    return max(1, math.ceil(room / food.rations - 1e-6))


def share_out(troughs: List[TroughContents], wants: List[float]) -> Tuple[List[float], Dict[str, float]]:
    """Feed (or water) a pen's birds from its troughs of one kind.

    Args:
        troughs: The pen's troughs holding this kind (food troughs may hold different foods).
        wants: What each bird's belly lacks, in rations.

    Returns:
        What each bird gets, and how many rations of each kind in the troughs were taken.
    """
    wanted = sum(wants)
    held = sum(t.rations for t in troughs if not t.empty)
    if wanted <= 0 or held <= 0:
        return [0.0] * len(wants), {}
    ratio = min(1.0, held / wanted)
    taken_total = wanted * ratio
    taken: Dict[str, float] = {}
    for trough in troughs:
        if trough.empty:
            continue
        part = taken_total * trough.rations / held
        taken[trough.kind] = taken.get(trough.kind, 0.0) + part
        trough.rations -= part
        trough.settle()
    return [want * ratio for want in wants], taken


def diet_of(taken: Dict[str, float], config: FarmConfig) -> Optional[Tuple[float, float]]:
    """(laying, health) of a meal of these rations of each food, or None for no food."""
    total = sum(taken.values())
    if total <= 0:
        return None
    laying = health = 0.0
    for good, rations in taken.items():
        food = config.foods.get(good)
        if food is None:
            continue
        share = rations / total
        laying += food.laying * share
        health += food.health * share
    return laying, health


def foods_in(troughs: List[TroughContents]) -> Tuple[str, ...]:
    """The different foods these troughs hold, by name (water left out)."""
    return tuple(sorted({t.kind for t in troughs if not t.empty and t.kind != WATER}))
