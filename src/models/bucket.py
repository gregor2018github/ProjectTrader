"""The player's bucket: what it holds and how much, in litres. No pygame.

Water (and later perhaps other fluids, ``FLUIDS``) is measured in litres
everywhere it is carried or stored: the bucket holds ``BUCKET_LITRES`` (10),
a trough of the chicken pen ``TROUGH_LITRES`` (20, two buckets) and a water
barrel of the player's farm ``BARREL_LITRES`` (40, four buckets; its number
is the farm's data file's, ``assets/data/chicken_farm.json``, this one only
names it for the words). A well never runs dry.

The bucket holds one fluid at a time; it is filled at a well or a barrel with
water in it, and poured out into a trough, a barrel, back into a well or onto
the ground, where it leaves a puddle (models/puddles.py, ``Puddles.pour``).
What happens on the map is ``ui/helper_modules/water_bucket.py``'s.

It is the player's (``Player.bucket``), saved in their block under
``"bucket"`` as ``[fluid, litres]``; a save without it has it empty.
"""
from typing import Any, List, Optional

WATER = "water"
#: The fluids a bucket can hold, by their key, with their name for the words
FLUIDS = {WATER: "Water"}
BUCKET_LITRES = 10.0
TROUGH_LITRES = 20.0
BARREL_LITRES = 40.0
#: Below this many litres a vessel is empty
EMPTY_BELOW = 1e-3


def litres_words(litres: float) -> str:
    """'10 l', '7.5 l': whole litres without a point."""
    litres = max(0.0, litres)
    return f"{litres:.0f} l" if abs(litres - round(litres)) < 0.05 else f"{litres:.1f} l"


class Bucket:
    """A wooden bucket: empty, or holding some litres of one fluid."""

    def __init__(self, capacity: float = BUCKET_LITRES) -> None:
        self.capacity = capacity
        self.fluid: Optional[str] = None
        self.litres = 0.0

    @property
    def empty(self) -> bool:
        return self.fluid is None or self.litres <= EMPTY_BELOW

    @property
    def full(self) -> bool:
        return not self.empty and self.litres >= self.capacity - EMPTY_BELOW

    @property
    def room(self) -> float:
        """Litres it can still take."""
        return self.capacity - (0.0 if self.empty else self.litres)

    def takes(self, fluid: str) -> bool:
        """Whether `fluid` may go in: it is empty or holds the same, and has room."""
        return (self.empty or self.fluid == fluid) and not self.full

    def fill(self, fluid: str, available: Optional[float] = None) -> float:
        """Fill it with `fluid` from a source holding `available` litres (None: endless, a well).

        Returns:
            The litres taken, 0 if it holds another fluid or is full.
        """
        if not self.takes(fluid):
            return 0.0
        taken = self.room if available is None else max(0.0, min(self.room, available))
        if taken <= EMPTY_BELOW:
            return 0.0
        self.fluid = fluid
        self.litres = min(self.capacity, (0.0 if self.empty else self.litres) + taken)
        return taken

    def pour(self, room: Optional[float] = None) -> float:
        """Pour it out into something with `room` litres to spare (None: all of it, onto the ground).

        Returns:
            The litres poured; what is left stays in it.
        """
        if self.empty:
            return 0.0
        poured = self.litres if room is None else max(0.0, min(self.litres, room))
        self.litres -= poured
        self._settle()
        return poured

    def tip_out(self) -> float:
        """Empty it whatever it holds; the litres it held."""
        held = 0.0 if self.empty else self.litres
        self.fluid, self.litres = None, 0.0
        return held

    def _settle(self) -> None:
        if self.litres <= EMPTY_BELOW:
            self.fluid, self.litres = None, 0.0

    def describe(self) -> str:
        """What is in it, in words: 'empty', '10 l of water'."""
        if self.empty:
            return "empty"
        return f"{litres_words(self.litres)} of {FLUIDS.get(self.fluid, self.fluid).lower()}"

    # -- the save -------------------------------------------------------------

    def to_save(self) -> List[Any]:
        return [None if self.empty else self.fluid, 0.0 if self.empty else round(self.litres, 3)]

    @classmethod
    def from_save(cls, data: Any) -> "Bucket":
        """A saved bucket; one from before buckets (or unreadable) is empty."""
        bucket = cls()
        try:
            fluid, litres = data
            if fluid in FLUIDS:
                bucket.fluid, bucket.litres = fluid, max(0.0, min(bucket.capacity, float(litres)))
                bucket._settle()
        except (TypeError, ValueError):
            pass
        return bucket
