"""One chicken of the player's farm: who it is, how old, how it is doing, and what it lays.

A ``Bird`` is a hen or a rooster with a ``Genome`` (traits.py), the moment it
hatched, the tile of the pen it lives in (None while the player carries it),
and how it is doing:

- ``food`` and ``water``: what is in it, 0 to the belly's size (``needs``).
  Both drain by ``per_day`` a day; it eats and drinks from the pen's troughs
  (farm.py). ``hunger_hours`` and ``thirst_hours`` count the hours with
  nothing in it; thirst tells twice as fast as hunger (it stops laying and
  weakens after half the hours).
- ``health``, 0 to 1: falls once it has gone hungry or thirsty long enough,
  more slowly for a hardy bird, mends while it is fed and watered; at 0 it dies.
- ``mood``, 0 to 1, its happiness: glides towards what its needs and comforts
  make it (happiness.py: hunger, thirst, space, company, the foods to choose
  from, a petting, chicks about, a night out); it makes it lay a little more
  or less. ``petted`` is when the player last petted it.
- ``diet_*``: what the food it has been eating does (laying, health), gliding
  with every meal by how much of a belly it ate.

Its stage of life by age: a chick, a young bird (a pullet lays ``young_laying``
of the full rate from ``laying_from_days``), grown at ``adult_days``, old from
``old_from_share`` of its days, its laying falling to ``old_laying_floor`` by
the end. It lives ``lifespan_days`` times its ``longevity``. No pygame.
"""
import datetime
from dataclasses import dataclass
from typing import Any, Dict, Optional

from .config import FarmConfig
from .land import Tile
from .traits import Genome

HEN = "hen"
ROOSTER = "rooster"
SEXES = (HEN, ROOSTER)

CHICK = "Chick"
YOUNG = "Young"
ADULT = "Grown"
OLD = "Old"

#: The neglect stages, mildest first (Bird.neglect)
FINE = "Fine"
HUNGRY = "Hungry"
THIRSTY = "Thirsty"
NOT_LAYING = "Too hungry to lay"
WEAKENING = "Weakening"


@dataclass
class Bird:
    """A chicken of the farm."""
    id: int
    sex: str
    genome: Genome
    hatched: datetime.datetime
    tile: Optional[Tile] = None
    health: float = 1.0
    food: float = 1.0
    water: float = 0.5
    hunger_hours: float = 0.0
    thirst_hours: float = 0.0
    mood: float = 0.6
    diet_laying: float = 1.0
    diet_health: float = 0.0
    egg_progress: float = 0.0
    brooding_until: Optional[datetime.datetime] = None
    outside: bool = False                       # slept out last night (no place in a coop)
    mother: Optional[int] = None
    father: Optional[int] = None
    generation: int = 0
    petted: Optional[datetime.datetime] = None   # when the player last petted it
    slept_in: Optional[str] = None              # the kind of coop it slept in last night, None outside or not yet
    name: str = ""                              # what the player has named it, "" for none (Farm.rename)

    # -- age ----------------------------------------------------------------------------

    def age_days(self, now: datetime.datetime) -> float:
        return max(0.0, (now - self.hatched).total_seconds() / 86400.0)

    def lifespan_days(self, config: FarmConfig) -> float:
        return config.birds.lifespan_days * self.genome.stat("longevity")

    def dies_of_age(self, config: FarmConfig) -> datetime.datetime:
        return self.hatched + datetime.timedelta(days=self.lifespan_days(config))

    def stage(self, now: datetime.datetime, config: FarmConfig) -> str:
        age = self.age_days(now)
        adult = config.birds.adult_days
        if age < adult / 3:
            return CHICK
        if age < adult:
            return YOUNG
        return OLD if age >= config.birds.old_from_share * self.lifespan_days(config) else ADULT

    def growth(self, now: datetime.datetime, config: FarmConfig) -> float:
        """0 hatched to 1 grown."""
        return min(1.0, self.age_days(now) / config.birds.adult_days)

    def is_grown(self, now: datetime.datetime, config: FarmConfig) -> bool:
        return self.age_days(now) >= config.birds.adult_days

    @property
    def is_hen(self) -> bool:
        return self.sex == HEN

    def is_brooding(self, now: datetime.datetime) -> bool:
        return self.brooding_until is not None and now < self.brooding_until

    # -- laying ----------------------------------------------------------------------------

    def age_laying(self, now: datetime.datetime, config: FarmConfig) -> float:
        """The share of the full rate her age lets her lay: none as a chick, some as a pullet, full
        grown, falling to the floor over her old age."""
        age = self.age_days(now)
        birds = config.birds
        if age < birds.laying_from_days:
            return 0.0
        if age < birds.adult_days:
            return birds.young_laying
        life = self.lifespan_days(config)
        old_from = birds.old_from_share * life
        if age < old_from or life <= old_from:
            return 1.0
        share = min(1.0, (age - old_from) / (life - old_from))
        return 1.0 - (1.0 - birds.old_laying_floor) * share

    def lays_now(self, now: datetime.datetime, config: FarmConfig) -> bool:
        """Whether she can lay at all now: a hen, old enough, not sitting on eggs, not starved."""
        return (self.is_hen and self.tile is not None and not self.is_brooding(now)
                and self.age_laying(now, config) > 0
                and self.neglect(config) not in (NOT_LAYING, WEAKENING))

    def laying_rate(self, now: datetime.datetime, season: str, config: FarmConfig) -> float:
        """Eggs a day she lays at the moment."""
        if not self.lays_now(now, config):
            return 0.0
        laying = config.laying
        mood = laying.mood_floor + (1.0 - laying.mood_floor) * self.mood
        outside = laying.outside_share if self.outside else 1.0
        return (laying.per_day[season] * self.age_laying(now, config) * self.genome.stat("laying")
                * self.diet_laying * mood * outside)

    # -- how it is doing ---------------------------------------------------------------

    def neglect(self, config: FarmConfig) -> str:
        """The worst stage of neglect it is in."""
        needs = config.needs
        if self.hunger_hours >= needs.health_drops_hours or self.thirst_hours >= needs.health_drops_hours / 2:
            return WEAKENING
        if self.hunger_hours >= needs.laying_stops_hours or self.thirst_hours >= needs.laying_stops_hours / 2:
            return NOT_LAYING
        if self.water < needs.hungry_below * needs.water_belly:
            return THIRSTY
        if self.food < needs.hungry_below * needs.food_belly:
            return HUNGRY
        return FINE

    def adult_size(self) -> float:
        return self.genome.stat("size")

    # -- the save ---------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "sex": self.sex, "genome": self.genome.to_dict(),
                "hatched": self.hatched.isoformat(), "tile": list(self.tile) if self.tile else None,
                "health": self.health, "food": self.food, "water": self.water,
                "hunger_hours": self.hunger_hours, "thirst_hours": self.thirst_hours,
                "mood": self.mood, "diet_laying": self.diet_laying,
                "diet_health": self.diet_health,
                "egg_progress": self.egg_progress,
                "brooding_until": self.brooding_until.isoformat() if self.brooding_until else None,
                "outside": self.outside, "mother": self.mother, "father": self.father,
                "generation": self.generation,
                "petted": self.petted.isoformat() if self.petted else None, "slept_in": self.slept_in,
                "name": self.name}

    @classmethod
    def from_dict(cls, data: Dict[str, Any], genome: Genome) -> "Bird":
        tile = data.get("tile")
        until = data.get("brooding_until")
        petted = data.get("petted")
        bird = cls(int(data["id"]), data["sex"] if data.get("sex") in SEXES else HEN, genome,
                   datetime.datetime.fromisoformat(data["hatched"]),
                   (int(tile[0]), int(tile[1])) if tile else None,
                   float(data.get("health", 1.0)), float(data.get("food", 1.0)), float(data.get("water", 0.5)),
                   float(data.get("hunger_hours", 0.0)), float(data.get("thirst_hours", 0.0)),
                   float(data.get("mood", 0.6)), float(data.get("diet_laying", 1.0)),
                   float(data.get("diet_health", 0.0)),
                   float(data.get("egg_progress", 0.0)),
                   datetime.datetime.fromisoformat(until) if until else None, bool(data.get("outside", False)),
                   data.get("mother"), data.get("father"), int(data.get("generation", 0)),
                   datetime.datetime.fromisoformat(petted) if petted else None)
        slept_in = data.get("slept_in")
        bird.slept_in = slept_in if isinstance(slept_in, str) else None
        name = data.get("name")
        bird.name = name if isinstance(name, str) else ""
        return bird
