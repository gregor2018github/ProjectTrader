"""The ground of the player's pens wearing under the chickens, and growing back.

Every owned tile has a wear from 0 (grass) to 1 (churned bare, muddy when
wet), kept only while above nought. Each hour every tile of a pen moves
towards its pen's target: the birds per tile against ``bare_birds_per_tile``,
the crowding at which a pen is scratched bare all over, and at least
``trodden_floor`` while any bird is in it, so its ways are trodden even when
the pen is roomy. It wears at ``wear_per_day`` and grows back, out of a pen
or under fewer birds, only at ``regrow_per_day``, so a crowded pen's mud
stays a while after the birds are thinned out. The look of it is
``src/models/pen_ground.py``.

Grass still standing feeds the birds a little: worms and grubs picked off the
ground, ``forage_per_day`` rations a tile of untouched grass gives a day, less
by its wear and none from bare earth (``forage``; eaten by the starving only,
farm.py). No pygame.
"""
from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Optional, Tuple

Tile = Tuple[int, int]

#: Wear below this is grass again, and forgotten
FORGET_BELOW = 0.005


@dataclass(frozen=True)
class GroundConfig:
    bare_birds_per_tile: float      # the crowding at which a pen is scratched bare all over
    trodden_floor: float            # the least wear of a pen with any bird in it: its ways trodden
    wear_per_day: float             # how fast the wear rises to its target
    regrow_per_day: float           # how fast it falls back, the grass growing again
    forage_per_day: float = 0.05    # rations of worms a tile of untouched grass gives a day


DEFAULT_GROUND = GroundConfig(1.25, 0.18, 0.3, 0.06, 0.05)


def target_wear(birds: int, tiles: int, config: GroundConfig) -> float:
    """The wear a pen of `tiles` tiles comes to with `birds` in it."""
    if birds <= 0 or tiles <= 0:
        return 0.0
    return min(1.0, max(config.trodden_floor, birds / tiles / config.bare_birds_per_tile))


class Ground:
    """The wear of every owned tile that has any."""

    def __init__(self, config: GroundConfig = DEFAULT_GROUND) -> None:
        self.config = config
        self.wear: Dict[Tile, float] = {}

    def at(self, tile: Tile) -> float:
        return self.wear.get(tile, 0.0)

    def mean(self, tiles: Iterable[Tile]) -> float:
        tiles = list(tiles)
        return sum(self.at(t) for t in tiles) / len(tiles) if tiles else 0.0

    def forage(self, tiles: Iterable[Tile], hours: float = 1.0) -> float:
        """Rations of worms these tiles give in `hours`: each by how much grass is left on it."""
        per_tile = self.config.forage_per_day / 24.0 * hours
        return sum(per_tile * max(0.0, 1.0 - self.at(t)) for t in tiles)

    def hour(self, pens: Iterable[Tuple[Iterable[Tile], int]], hours: float = 1.0) -> None:
        """One hour: each pen (its tiles, the birds in it) wears towards its target, every other tile grows back."""
        up = self.config.wear_per_day / 24.0 * hours
        down = self.config.regrow_per_day / 24.0 * hours
        targets: Dict[Tile, float] = {}
        for tiles, birds in pens:
            tiles = list(tiles)
            goal = target_wear(birds, len(tiles), self.config)
            for tile in tiles:
                targets[tile] = goal
        for tile in set(self.wear) | {t for t, goal in targets.items() if goal > 0}:
            now = self.wear.get(tile, 0.0)
            goal = targets.get(tile, 0.0)
            now = min(goal, now + up) if goal > now else max(goal, now - down)
            if now < FORGET_BELOW:
                self.wear.pop(tile, None)
            else:
                self.wear[tile] = now

    def to_list(self) -> List[List[float]]:
        return [[x, y, round(w, 4)] for (x, y), w in sorted(self.wear.items())]

    def load(self, data: Optional[Iterable]) -> None:
        self.wear = {}
        for item in data or ():
            x, y, w = item
            w = min(1.0, max(0.0, float(w)))
            if w >= FORGET_BELOW:
                self.wear[(int(x), int(y))] = w


def ground_config(raw: Optional[Mapping]) -> GroundConfig:
    """The ground's numbers from the data file's "ground" (the defaults without one)."""
    if not raw:
        return DEFAULT_GROUND
    values = {}
    for name in GroundConfig.__annotations__:
        value = float(raw.get(name, getattr(DEFAULT_GROUND, name)))
        if value < 0 or (value == 0 and name != "forage_per_day") or (name == "trodden_floor" and value >= 1):
            raise ValueError(f"ground.{name}: {value} is out of range")
        values[name] = value
    return GroundConfig(**values)
