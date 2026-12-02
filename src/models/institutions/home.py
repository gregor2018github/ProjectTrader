from typing import Any, Optional

from ..house import House
from ..home_price import HomeQuote, quote


class Home(House):
    """A house on the map the player may buy to live in (Tiled `Buy_type` "Home").

    Its Tiled `Buy_price` is its base price; what it costs on a given day follows
    the economy (`home_price.py`). Once owned (`Depot.buy_home`, a record in
    `Depot.properties["houses"]`) the player may rest in it as in Uncle Gared's
    shop (`rest.can_rest_at`). A house for sale stands empty: nobody lives in it
    (no `Max_inhabitants`) and no townsperson is sent in or out of its door.
    Which of RANK_UNLOCKS lets the player buy it is its Tiled `Buy_unlock`,
    "buy_buildings" (Hawker) unless it says otherwise.
    """

    def __init__(self, *args, buy_price: int = 0, tmx_id: int = 0,
                 buy_unlock: str = "buy_buildings", **kwargs):
        super().__init__(*args, **kwargs)
        self.buy_price: int = buy_price      # the base price, before the economy's factors
        self.buy_unlock: str = buy_unlock
        self.tmx_id: int = tmx_id
        self.is_owned: bool = False

    def quote(self, sim: Optional[Any]) -> HomeQuote:
        """Its price today in `sim`'s town, and what makes it up."""
        return quote(self.buy_price, sim)

    def price_today(self, sim: Optional[Any]) -> int:
        return self.quote(sim).price
