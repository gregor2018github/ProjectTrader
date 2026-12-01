"""Who the farm belongs to: whose money pays for it and whose stock feeds it.

The farm is a business actor like the sim's workshops, but its owner is the
player, whose money and goods live in the game's ``Depot``. The farm only
talks to its owner through ``Owner``; the game hands it a ``DepotOwner``
(models/player_farm.py), the headless runner and the tests a ``Purse``. No pygame.
"""
from typing import Dict, List, Protocol, Tuple


class Owner(Protocol):
    """What the farm asks of its owner."""

    @property
    def money(self) -> float:
        ...

    def pay(self, amount: float, what: str) -> bool:
        """Pay `amount` for `what` (a ledger category); False, and nothing paid, without the money."""

    def earn(self, amount: float, what: str) -> None:
        """Be paid `amount` for `what`."""

    def land_bought(self, plot: Tuple[int, int], price: float) -> None:
        """A plot of land has been paid for (``pay`` under "Farm Land") and is now the owner's."""

    def holds(self, good: str) -> int:
        """Units of a good in stock."""

    def take_goods(self, goods: Dict[str, int]) -> bool:
        """Use these goods up; False, and nothing taken, if any falls short."""

    def receive_goods(self, good: str, units: int) -> bool:
        """Take these goods into stock; False, and nothing taken, without room."""

    def price_of(self, good: str) -> float:
        """What a unit of `good` fetches at the market now: the farm's ledger values the food it takes
        and the Eggs it hands over by it (ledger.py)."""


class Purse:
    """A plain owner: money and goods in two numbers, no room limit, and fixed prices (none unless given).
    For the runner and the tests."""

    def __init__(self, money: float = 0.0, goods: Dict[str, int] = None,
                 prices: Dict[str, float] = None) -> None:
        self._money = float(money)
        self.goods: Dict[str, int] = dict(goods or {})
        self.prices: Dict[str, float] = dict(prices or {})
        self.ledger: Dict[str, float] = {}
        self.land: List[Tuple[Tuple[int, int], float]] = []      # the plots bought and what each cost

    @property
    def money(self) -> float:
        return self._money

    def pay(self, amount: float, what: str) -> bool:
        if amount > self._money + 1e-9:
            return False
        self._money -= amount
        self.ledger[what] = self.ledger.get(what, 0.0) - amount
        return True

    def land_bought(self, plot: Tuple[int, int], price: float) -> None:
        self.land.append((tuple(plot), price))

    def earn(self, amount: float, what: str) -> None:
        self._money += amount
        self.ledger[what] = self.ledger.get(what, 0.0) + amount

    def holds(self, good: str) -> int:
        return self.goods.get(good, 0)

    def take_goods(self, goods: Dict[str, int]) -> bool:
        if any(self.goods.get(name, 0) < units for name, units in goods.items()):
            return False
        for name, units in goods.items():
            self.goods[name] -= units
        return True

    def receive_goods(self, good: str, units: int) -> bool:
        self.goods[good] = self.goods.get(good, 0) + units
        return True

    def price_of(self, good: str) -> float:
        return self.prices.get(good, 0.0)
