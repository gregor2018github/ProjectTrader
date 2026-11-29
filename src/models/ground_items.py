"""Goods lying on the ground of the map, to be picked up: no pygame.

So far a felled tree's Wood (``tree_felling.py``), but any good may lie about:
a ``GroundItem`` is a good, how many units of it, and where its middle touches
the ground in world pixels. They lie until picked up, which the player does
by clicking one near them and choosing "Pick Up" (``ui/layout_modules/
ground_items_view.py``), when their hands have room for it
(``Depot.pick_up``). They are drawn as the good's picture lying there.

``GroundItems`` holds them all, owned by ``Game`` as ``ground_items`` and
saved under ``"ground_items"`` (a save without it has none).
"""

from dataclasses import dataclass
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple


@dataclass
class GroundItem:
    item_id: int
    good: str
    quantity: int
    x: float
    y: float

    def to_save(self) -> Dict[str, Any]:
        return {"id": self.item_id, "good": self.good, "qty": self.quantity, "x": round(self.x, 1),
                "y": round(self.y, 1)}


class GroundItems:
    """Every good lying on the map, by its own id."""

    def __init__(self) -> None:
        self.items: Dict[int, GroundItem] = {}
        self._next_id = 1
        #: Raised by every change, so whoever draws them knows when to look again
        self.version = 0

    def __iter__(self) -> Iterator[GroundItem]:
        return iter(list(self.items.values()))

    def __len__(self) -> int:
        return len(self.items)

    def get(self, item_id: int) -> Optional[GroundItem]:
        return self.items.get(item_id)

    def drop(self, good: str, quantity: int, x: float, y: float) -> Optional[GroundItem]:
        """Lay so many units of a good on the ground there."""
        if quantity <= 0 or not good:
            return None
        item = GroundItem(self._next_id, good, int(quantity), float(x), float(y))
        self._next_id += 1
        self.items[item.item_id] = item
        self.version += 1
        return item

    def take(self, item_id: int) -> Optional[GroundItem]:
        """Take an item off the ground (it has been picked up)."""
        item = self.items.pop(item_id, None)
        if item is not None:
            self.version += 1
        return item

    def near(self, x: float, y: float, reach: float) -> List[GroundItem]:
        """The items within reach of a point, the nearest first."""
        found = [(abs(item.x - x) ** 2 + abs(item.y - y) ** 2, item.item_id, item) for item in self.items.values()]
        return [item for distance, _, item in sorted(found) if distance <= reach * reach]

    def to_save(self) -> Dict[str, Any]:
        return {"next_id": self._next_id, "items": [item.to_save() for item in self.items.values()]}

    def load(self, data: Optional[Dict[str, Any]]) -> None:
        self.items = {}
        self._next_id = 1
        self.version += 1
        if not isinstance(data, dict):
            return
        for entry in data.get("items") or ():
            try:
                item = GroundItem(int(entry["id"]), str(entry["good"]), int(entry["qty"]),
                                  float(entry["x"]), float(entry["y"]))
            except (KeyError, TypeError, ValueError):
                continue
            if item.quantity > 0:
                self.items[item.item_id] = item
        highest = max(self.items, default=0)
        try:
            self._next_id = max(int(data.get("next_id", 1)), highest + 1)
        except (TypeError, ValueError):
            self._next_id = highest + 1

    def drop_all(self, drops: Iterable[Tuple[str, int, float, float]]) -> List[GroundItem]:
        return [item for item in (self.drop(*drop) for drop in drops) if item is not None]
