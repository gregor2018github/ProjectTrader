"""What a chicken inherits: its look and a few numbers, and how a chick gets them from its parents.

A ``Genome`` is two small maps. Its *look* is the parts the drawing code paints
(``head``, ``tail``, ``colour``: chicken_look.py's names, copied into the data
file's ``looks``); its *stats* are the numbers of the data file's ``traits``
(``laying``, ``hardiness``, ``size``, ``longevity``, each 1 for the usual bird).

- A bird bought at the farmer is drawn fresh (``random_genome``): each part
  evenly, the colour by its odds, each stat about its mean.
- A chick (``inherit``) takes each part of its look from one parent or the
  other, now and then (``looks.mutation_chance``) one drawn fresh instead, and
  each stat as the parents' mean plus a small mutation, within the stat's
  bounds.

A new stat is a line in the data file's ``traits``; whatever reads it asks
``genome.stat(name)``, so nothing else changes. No pygame.
"""
import random
from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Optional

from .config import FarmConfig

LOOK_PARTS = ("head", "tail", "colour")


@dataclass(frozen=True)
class Genome:
    """A chicken's inherited look and numbers."""
    look: Dict[str, str] = field(default_factory=dict)
    stats: Dict[str, float] = field(default_factory=dict)

    def stat(self, name: str) -> float:
        """The stat's value, 1 (the usual) for one this genome does not know (added since)."""
        return float(self.stats.get(name, 1.0))

    def to_dict(self) -> Dict[str, Any]:
        return {"look": dict(self.look), "stats": {k: v for k, v in self.stats.items()}}

    @classmethod
    def from_dict(cls, data: Any, config: FarmConfig, rng: random.Random) -> "Genome":
        """A saved genome; a part or stat missing or no longer known is drawn fresh from `rng`."""
        fresh = random_genome(config, rng)
        if not isinstance(data, dict):
            return fresh
        look_raw = data.get("look") if isinstance(data.get("look"), dict) else {}
        look = {part: look_raw[part] if _known(config, part, look_raw.get(part)) else fresh.look[part]
                for part in LOOK_PARTS}
        stats_raw = data.get("stats") if isinstance(data.get("stats"), dict) else {}
        stats = {}
        for name, trait in config.traits.items():
            value = stats_raw.get(name)
            stats[name] = trait.clamp(float(value)) if isinstance(value, (int, float)) else fresh.stats[name]
        return cls(look, stats)


def _known(config: FarmConfig, part: str, value: Optional[str]) -> bool:
    if part == "head":
        return value in config.looks.heads
    if part == "tail":
        return value in config.looks.tails
    return value in config.looks.colour_odds


def draw_part(config: FarmConfig, part: str, rng: random.Random) -> str:
    """One part of a look drawn fresh: head and tail evenly, the colour by its odds."""
    if part == "head":
        return rng.choice(list(config.looks.heads))
    if part == "tail":
        return rng.choice(list(config.looks.tails))
    colours = list(config.looks.colour_odds)
    return rng.choices(colours, weights=[config.looks.colour_odds[c] for c in colours])[0]


def random_genome(config: FarmConfig, rng: random.Random) -> Genome:
    """A bird of no known parents, as the farmer sells them."""
    look = {part: draw_part(config, part, rng) for part in LOOK_PARTS}
    stats = {name: trait.clamp(rng.gauss(trait.mean, trait.sd)) for name, trait in config.traits.items()}
    return Genome(look, stats)


def inherit(mother: Genome, father: Genome, config: FarmConfig, rng: random.Random) -> Genome:
    """A chick's genome from its parents.

    Each part of the look comes from one parent at even odds, or with
    ``looks.mutation_chance`` is drawn fresh; each stat is the parents' mean
    plus a mutation of ``mutation_sd``, kept within the stat's bounds.
    """
    look = {}
    for part in LOOK_PARTS:
        if rng.random() < config.looks.mutation_chance:
            look[part] = draw_part(config, part, rng)
        else:
            look[part] = (mother if rng.random() < 0.5 else father).look.get(part) or draw_part(config, part, rng)
    stats = {}
    for name, trait in config.traits.items():
        mean = (mother.stat(name) + father.stat(name)) / 2.0
        stats[name] = trait.clamp(mean + rng.gauss(0.0, trait.mutation_sd))
    return Genome(look, stats)


def describe_stat(value: float) -> str:
    """A stat in words, for the player's eye."""
    if value >= 1.2:
        return "Excellent"
    if value >= 1.07:
        return "Good"
    if value >= 0.94:
        return "Average"
    if value >= 0.8:
        return "Poor"
    return "Very poor"


def stat_words(genome: Genome, names: Mapping[str, str]) -> Dict[str, str]:
    """{label: words} for the stats named in `names` (stat name -> label)."""
    return {label: describe_stat(genome.stat(name)) for name, label in names.items()}
