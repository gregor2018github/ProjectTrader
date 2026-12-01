"""The eggs of the player's farm: laid in a pen, spoiling, brooded and hatched, or collected.

An ``Egg`` lies where its mother lives (her pen's ``tile``) from the moment it
was ``laid``. It is fertile if a grown rooster shared her pen then (``father``
set, his genome and hers kept on the egg, so it hatches true even if a parent
dies meanwhile). Left in the pen:

- an egg no hen sits on spoils ``spoil_days`` after it was laid and is gone
  (eaten by rats, broken);
- a broody hen may take fertile eggs under her (farm.py's day): those do not
  spoil, and ``hatch_days`` after she sat down each hatches with
  ``hatch_chance``, the rest rot.

An egg lies on the pen's ground at its own ``spot`` (in tiles, drawn and
picked up there by the game, ui/layout_modules/farm_eggs_view.py). Picked up,
it goes into the farm's ``Basket`` of loose eggs, which are the ones in the
player's hands, each keeping its day: whole dozens (``eggs_per_unit``) leave it
for the player's stock as the good Eggs; what is left spoils
``basket_spoil_days`` after it was laid. Packed into a unit of Eggs, an egg
keeps (the depot does not age goods). The hired herder gathers into a basket
of his own (``Farm.herder_basket``).
No pygame.
"""
import datetime
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .config import FarmConfig
from .land import Tile
from .traits import Genome


@dataclass
class Egg:
    laid: datetime.datetime
    tile: Tile                                      # the pen it lies in (its mother's tile)
    mother: int
    mother_genome: Optional[Genome] = None
    father: Optional[int] = None                    # None: not fertile
    father_genome: Optional[Genome] = None
    brooder: Optional[int] = None                   # the hen sitting on it
    brood_start: Optional[datetime.datetime] = None
    generation: int = 1                             # the chick's: one more than its elder parent's
    spot: Optional[Tuple[float, float]] = None      # where it lies, in tiles (``Farm.place_egg``)

    @property
    def fertile(self) -> bool:
        return self.father is not None

    @property
    def brooded(self) -> bool:
        return self.brooder is not None

    def spoils_at(self, config: FarmConfig) -> datetime.datetime:
        return self.laid + datetime.timedelta(days=config.eggs.spoil_days)

    def hatches_at(self, config: FarmConfig) -> Optional[datetime.datetime]:
        if self.brood_start is None:
            return None
        return self.brood_start + datetime.timedelta(days=config.eggs.hatch_days)

    def freshness(self, now: datetime.datetime, config: FarmConfig) -> float:
        """1 just laid to 0 about to spoil (an egg sat on stays fresh)."""
        if self.brooded:
            return 1.0
        age = (now - self.laid).total_seconds() / 86400.0
        return max(0.0, 1.0 - age / config.eggs.spoil_days)

    def to_dict(self) -> Dict[str, Any]:
        return {"laid": self.laid.isoformat(), "tile": list(self.tile), "mother": self.mother,
                "mother_genome": self.mother_genome.to_dict() if self.mother_genome else None,
                "father": self.father,
                "father_genome": self.father_genome.to_dict() if self.father_genome else None,
                "brooder": self.brooder,
                "brood_start": self.brood_start.isoformat() if self.brood_start else None,
                "generation": self.generation,
                "spot": [round(self.spot[0], 3), round(self.spot[1], 3)] if self.spot else None}


@dataclass
class Basket:
    """Collected eggs not yet a whole dozen: the day each was laid."""
    laid: List[datetime.datetime] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.laid)

    def add(self, eggs: List[Egg]) -> None:
        self.laid.extend(egg.laid for egg in eggs)
        self.laid.sort()

    def take_dozens(self, per_unit: int, most_units: Optional[int] = None) -> int:
        """Pack whole units out of the basket, oldest eggs first; how many units."""
        units = len(self.laid) // per_unit
        if most_units is not None:
            units = min(units, most_units)
        del self.laid[:units * per_unit]
        return units

    def spoil(self, now: datetime.datetime, config: FarmConfig) -> int:
        """Throw out the eggs past their days; how many."""
        limit = now - datetime.timedelta(days=config.eggs.basket_spoil_days)
        keep = [laid for laid in self.laid if laid > limit]
        spoiled = len(self.laid) - len(keep)
        self.laid = keep
        return spoiled

    def to_list(self) -> List[str]:
        return [laid.isoformat() for laid in self.laid]

    @classmethod
    def from_list(cls, data: Any) -> "Basket":
        laid = []
        for item in data or ():
            try:
                laid.append(datetime.datetime.fromisoformat(item))
            except (TypeError, ValueError):
                continue
        return cls(sorted(laid))
