import datetime
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
from ..config.constants import (
    ALMS_CATEGORY, BASE_COST_CATEGORY, CHURCH_FEAST_CATEGORY, FOOD_CATEGORY, HOME_CHEST_SLOT_SIZE, HOME_CHEST_SLOTS,
    INN_ROOM_CATEGORY, PACK_SLOTS, PACK_SLOT_SIZE, SLOT_SIZE, STARTING_STORAGE_SLOTS,
    UNLICENSED_SURCHARGE_RATE,
)
from ..ui.transaction_feedback import on_money_spent, on_money_received
from .statistics import Statistics
from ..sim.calendar import seasons_to_days

START = "start"  # the starting storage's key in Depot.storage_order; a warehouse's is its Tiled id
LOOSE_EGGS = "Loose Eggs"  # what a hand slot of the farm's loose eggs says it holds (no good of goods.json)
LOOSE_EGGS_PER_SLOT = 12   # loose eggs a hand holds: a dozen, which the farm then packs into a unit of Eggs
BIRD_GOOD = "Chicken"  # what a slot holding a live chicken of the farm says it holds (no good of goods.json)
#: Depot.properties' key for the farm land bought from the town, a record per plot (see LAND)
LAND = "land"
LAND_PLOT_NAME = "Farm Plot"
#: Depot.properties' key for the houses bought to live in, a record each (see HOMES)
HOMES = "houses"
#: The income and the expense category of money a cheat made appear or vanish (CheatWindow, debug only)
CHEAT_CATEGORY = "Cheating"

Storage = Tuple[Any, List[Dict[str, Any]], int, Optional[List[str]]]  # key, slots, slot size, goods it accepts


class Depot:
    """Manages the player's financial state, inventory, and trade history.
    
    The Depot handles buying and selling of goods, tracks wealth over time,
    maintains a FIFO purchase history for profit calculation, and manages
    property ownership and trade statistics.
    """
    
    def __init__(self, money: float, fee_rate: float, storage_capacity: int,
                 goods: Sequence[str] = ()) -> None:
        """Initialize the depot with starting values.

        Args:
            money: Initial amount of money.
            fee_rate: The market's fee on a trade, as a share of what the goods come to.
            storage_capacity: Maximum number of goods units that can be stored.
            goods: The goods it keeps accounts for (goods.json's, in order).
        """
        # CURRENT STATE

        self.money: float = money                       # current money
        self.fee_rate: float = fee_rate                 # the market's fee, a share of each trade (see trading_fee)
        self.fee_discount: float = 0.0                  # share of that fee an office spares its holder (the council's, not saved)
        self.storage_capacity: int = storage_capacity   # maximum storage capacity
        self.warehouse_count: int = 1                   # number of warehouses owned (by default 1)
        self.starting_slots: List[Dict[str, Any]] = self.empty_slots(STARTING_STORAGE_SLOTS)  # see STORAGE SLOTS
        self.starting_accepts: Optional[List[str]] = None  # goods the starting storage takes (None: all)
        self.pack_slots: List[Dict[str, Any]] = self.empty_slots(PACK_SLOTS)  # what the player carries
        self.storage_order: List[Any] = [START]  # which storage purchases go to first, see STORAGE SLOTS
        self.good_stock: Dict[str, int] = {name: 0 for name in goods}   # current stock of goods
        self.properties: Dict[str, List[Any]] = {       # current properties
            "warehouses": [],
            LAND: [],
            "workshops": [],
            "farms": [],
            "mines": [],
            "taverns": [],
            "markets": [],
            "shipyards": [],
            "churches": [],
            "castles": [],
            "town_halls": [],
            HOMES: []
        }
        self.expenditures: float = 0                    # current expenditures
        self.income: float = 0                          # current income
        self.transaction_expenditures: float = 0        # current transaction expenditures
        self.donation_expenditures: float = 0           # current donation expenditures
        self.cost_of_living_expenditures: float = 0     # current cost of living expenditures
        self.license_expenditures: float = 0            # current license expenditures
        self.loan_expenditures: float = 0.0             # current loan interest paid today
        self.overdraft_expenditures: float = 0.0        # current overdraft penalties paid today
        self.miscellaneous_expenditures: float = 0.0    # current miscellaneous expenditures today
        self.property_expenditures: float = 0.0         # current property purchase expenditures today (land included)
        self.land_expenditures: float = 0.0             # of them, what farm land cost today
        self.cheat_income: float = 0.0                  # money a cheat added today (see book_cheat)
        self.cheat_expenditures: float = 0.0            # money a cheat took away today
        self.donations: Dict[str, float] = {            # donation subcategories (current day)
            "Church Donations": 0,
            "Town Donations": 0,
            ALMS_CATEGORY: 0,
            CHURCH_FEAST_CATEGORY: 0,
        }
        self.labor_income: Dict[str, float] = {}        # minigame income subcategories (current day)
        # Cost of living's subcategories other than the base cost (current day); the base cost is
        # what is left of the total, so an older save's cost of living counts as base cost
        self.cost_of_living: Dict[str, float] = {}

        # BOOKKEEPING

        self.active_loans: List[Dict[str, Any]] = []   # list of active loan dicts
        self.wealth: List[float] = [money]              # wealth tracking for bookkeeping
        self.money_history: List[float] = [money]       # money tracking for bookkeeping
        self.property_value_history: List[float] = [0.0]  # property value history (placeholder for future)
        self.loan_history: List[float] = [0.0]          # outstanding loan principal history
        self.total_stock: List[int] = [0]               # total stock tracking for bookkeeping
        self.house_history: List[int] = [0]             # history of owned buildings
        self.land_history: List[int] = [0]              # history of plots of land owned
        self.storage_capacity_history: List[int] = [storage_capacity]  # storage capacity history for bookkeeping
        self.stock_history: Dict[str, List[int]] = {    # stock tracking for bookkeeping
            good_name: [0] for good_name in self.good_stock
        }
        self.trades: List[Dict[str, Any]] = []                     # trade tracking for bookkeeping
        self.expenditure_history: List[float] = [0.0]              # expenditures tracking for bookkeeping
        self.income_history: List[float] = [0.0]                   # income tracking for bookkeeping
        self.transaction_expenditure_history: List[float] = [0.0]  # transaction expenditures tracking for bookkeeping
        self.donation_expenditure_history: List[float] = [0.0]     # donation expenditures tracking for bookkeeping
        self.cost_of_living_expenditure_history: List[float] = [0.0]  # cost of living tracking for bookkeeping
        self.license_expenditure_history: List[float] = [0.0]      # license expenditures tracking for bookkeeping
        self.loan_expenditure_history: List[float] = [0.0]         # loan interest tracking for bookkeeping
        self.overdraft_expenditure_history: List[float] = [0.0]    # overdraft penalty tracking for bookkeeping
        self.miscellaneous_expenditure_history: List[float] = [0.0]  # miscellaneous expenditures tracking for bookkeeping
        self.property_expenditure_history: List[float] = [0.0]     # property purchase expenditures tracking for bookkeeping
        self.land_expenditure_history: List[float] = [0.0]         # of them, land bought
        self.cheat_income_history: List[float] = [0.0]             # money added by cheating
        self.cheat_expenditure_history: List[float] = [0.0]        # money taken away by cheating
        self.donation_history: Dict[str, List[float]] = {          # donation subcategory history for bookkeeping
            "Church Donations": [0.0],
            "Town Donations": [0.0],
            ALMS_CATEGORY: [0.0],
            CHURCH_FEAST_CATEGORY: [0.0],
        }
        self.labor_income_history: Dict[str, List[float]] = {}      # minigame income subcategory history for bookkeeping
        self.cost_of_living_history: Dict[str, List[float]] = {}    # cost of living subcategory history (not the base cost)
        # FIFO queue to track purchased goods with their prices
        self.purchase_history: Dict[str, List[Dict[str, Any]]] = {good_name: [] for good_name in self.good_stock}

        # Add trade cycle tracking
        self.trade_cycles: Dict[str, Any] = {
            "total": 0,                             # Total number of completed trade cycles
            "successful": 0,                        # Number of profitable trade cycles
            "total_profit": 0,                      # Cumulative profit from all trade cycles
            "by_good": {},                          # Statistics broken down by good
        }
        
        # Initialize trade cycle tracking for each good
        for good_name in self.good_stock:
            self.trade_cycles["by_good"][good_name] = self._empty_trade_cycle_stats()
        
        # Add list to record individual trade cycles with their timestamp
        self.trade_cycle_records: List[Dict[str, Any]] = []

        # TRADING LICENSES
        # Each licence (a guild's, named after a good) maps to its expiry; a good is
        # traded under the licence in license_of (goods.json's "license"), its own if not listed
        self.trading_licenses: Dict[str, datetime.datetime] = {}
        self.license_of: Dict[str, str] = {}

        # LIFETIME STATISTICS
        self.stats: Statistics = Statistics()

    def init_starting_licenses(self, start_date: datetime.datetime,
                               licenses: Iterable[Tuple[str, int]]) -> None:
        """Grant a new game's licences.

        Args:
            start_date: The game's starting date to calculate expiry from.
            licenses: (licence, seasons) pairs (goods.json's starting_license_seasons).
        """
        for license_name, seasons in licenses:
            self.add_license(license_name, seasons, start_date)

    def license_name(self, good_name: str) -> str:
        """The licence a good is traded under."""
        return self.license_of.get(good_name, good_name)

    def add_license(self, good_name: str, seasons: int, current_date: datetime.datetime) -> None:
        """Grant (or extend) a trading licence.

        Args:
            good_name: Name of the licence (the good it is named after).
            seasons: Duration in seasons of the game calendar (DAYS_PER_SEASON days each).
            current_date: Current game date.
        """
        # If already licensed, extend from the later of current expiry or now
        base = current_date
        if good_name in self.trading_licenses and self.trading_licenses[good_name] > current_date:
            base = self.trading_licenses[good_name]
        expiry = base + datetime.timedelta(days=seasons_to_days(seasons))

        self.trading_licenses[good_name] = expiry

    def has_license(self, good_name: str, current_date: datetime.datetime) -> bool:
        """Check if the player holds a valid licence for a good: the licence it is traded under.

        Args:
            good_name: Name of the good.
            current_date: Current game date.

        Returns:
            bool: True if a valid license exists.
        """
        license_name = self.license_name(good_name)
        if license_name not in self.trading_licenses:
            return False
        return self.trading_licenses[license_name] > current_date

    def get_licenses(self, current_date: datetime.datetime) -> List[Dict[str, Any]]:
        """Get all trading licenses with remaining days.
        
        Args:
            current_date: Current game date.
            
        Returns:
            List of dicts with 'good', 'expiry', and 'days_left' keys.
        """
        result = []
        for good_name, expiry in self.trading_licenses.items():
            days_left = (expiry - current_date).days
            result.append({
                "good": good_name,
                "expiry": expiry,
                "days_left": max(0, days_left),
            })
        return result

    def trading_fee(self, amount: float, good_name: Optional[str] = None,
                    date: Optional[datetime.datetime] = None) -> float:
        """The market's fee on a trade whose goods come to *amount*: a share of it.

        Paid on top of a purchase and out of a sale's revenue, so a small lot
        pays little and a large one much. Given the good and the date, a good
        traded without its licence pays the surcharge too (``fee_rate_on``).
        """
        rate = self.effective_fee_rate if good_name is None else self.fee_rate_on(good_name, date)
        return rate * amount

    def fee_rate_on(self, good_name: str, date: datetime.datetime) -> float:
        """The fee's rate on trading this good now: ``effective_fee_rate``, plus
        ``UNLICENSED_SURCHARGE_RATE`` without its licence. Trading unlicensed is
        allowed, only dearer, so a player is never locked out of a good."""
        rate = self.effective_fee_rate
        if not self.has_license(good_name, date):
            rate += UNLICENSED_SURCHARGE_RATE
        return rate

    @property
    def effective_fee_rate(self) -> float:
        """The fee's rate as this trader pays it: ``fee_rate`` less what an office spares (``fee_discount``)."""
        return self.fee_rate * (1.0 - self.fee_discount)

    def buy(self, good: Any, quantity_to_buy: int, game_state: Any) -> bool:
        """Buy a quantity of a good from market to depot.
        
        Args:
            good: The good object to buy.
            quantity_to_buy: Number of units to purchase.
            game_state: Current game state for warnings and context.
            
        Returns:
            bool: True if purchase was successful, False otherwise.
        """
        if quantity_to_buy <= 0:
            return False
        if not game_state.is_good_sold_here(good.name):
            game_state.show_hint(game_state.not_sold_here_message(good.name))
            return False
        if not game_state.is_good_tradable(good.name):
            game_state.show_hint(game_state.good_closed_message(good.name))
            return False

        if good.get_quantity() < quantity_to_buy:
            game_state.show_hint("Market cannot fulfill the order.")
            return False

        # Each unit costs a little more than the last as the market empties
        total_cost = good.quote(quantity_to_buy, buying=True)
        unit_price = total_cost / quantity_to_buy

        fee = self.trading_fee(total_cost, good.name, game_state.date)
        if self.money < total_cost + fee:
            game_state.show_hint("Not enough money.")
            return False

        room = self.room_for(good.name)
        if quantity_to_buy > room:
            in_storage = sum(self.good_stock.values()) - self.pack_total()
            if quantity_to_buy <= self.room_for(good.name, filtered=False):
                game_state.show_hint(
                    f"No room for {quantity_to_buy} {good.name}: your free storage is reserved for "
                    f"other goods. Your warehouses' filters decide what goes where.")
            elif in_storage + quantity_to_buy <= self.storage_capacity:
                game_state.show_hint(
                    f"No room for {quantity_to_buy} {good.name}: each slot holds one good only, "
                    f"and only {room} more {good.name} fit.")
            else:
                game_state.show_hint("Not enough storage capacity.")
            return False

        self.money -= (total_cost + fee)
        self._store_goods(good.name, quantity_to_buy)
        self.good_stock[good.name] = self.good_stock.get(good.name, 0) + quantity_to_buy
        self.expenditures += (total_cost + fee)
        self.transaction_expenditures += fee
        
        # Store purchase in FIFO queue with timestamp, price, and quantity
        self.purchase_history[good.name].append({
            "timestamp": game_state.date,
            "price": unit_price,
            "quantity": quantity_to_buy,
            "total_cost": total_cost
        })
        
        self.stats.goods_bought += 1
        self.stats.money_spent_goods += total_cost
        good.buy(quantity_to_buy)
        self.record_trade(good, quantity_to_buy, unit_price, True, game_state)
        on_money_spent(game_state, total_cost)
        game_state.log_event(
            "TRADE",
            f"Bought {quantity_to_buy}× {good.name} at {unit_price:.0f}g"
            f" (total {total_cost:.0f}g)"
        )
        return True

    def sell(self, good: Any, quantity_to_sell: int, game_state: Any) -> bool:
        """Sell a quantity of a good from depot to market using FIFO method.
        
        Calculates profit based on original purchase prices and identifies
        completed trade cycles.
        
        Args:
            good: The good object to sell.
            quantity_to_sell: Number of units to sell.
            game_state: Current game state for warnings and context.
            
        Returns:
            bool: True if sale was successful, False otherwise.
        """
        if quantity_to_sell <= 0:
            return False
        if not game_state.is_good_sold_here(good.name):
            game_state.show_hint(game_state.not_sold_here_message(good.name))
            return False
        if not game_state.is_good_tradable(good.name):
            game_state.show_hint(game_state.good_closed_message(good.name))
            return False
        if good.name not in self.good_stock:
            game_state.show_hint(f"No {good.name} in stock.")
            return False
        if self.good_stock[good.name] < quantity_to_sell:
            game_state.show_hint(f"Not enough {good.name} in stock.")
            return False

        # Each unit fetches a little less than the last as the market fills
        total_revenue = good.quote(quantity_to_sell, buying=False)
        current_sale_price = total_revenue / quantity_to_sell
        
        fee = self.trading_fee(total_revenue, good.name, game_state.date)
        self.money += total_revenue - fee
        self._take_goods(good.name, quantity_to_sell)
        self.good_stock[good.name] -= quantity_to_sell
        self.income += total_revenue
        self.expenditures += fee
        self.transaction_expenditures += fee
        remaining_to_sell = quantity_to_sell
        total_cost_of_goods_sold = 0
        purchase_entries = self.purchase_history[good.name]
        
        while remaining_to_sell > 0 and purchase_entries:
            oldest_purchase = purchase_entries[0]
            if oldest_purchase["quantity"] <= remaining_to_sell:
                quantity_used = oldest_purchase["quantity"]
                cost_of_goods_sold = oldest_purchase["price"] * quantity_used
                purchase_entries.pop(0)
            else:
                quantity_used = remaining_to_sell
                cost_of_goods_sold = oldest_purchase["price"] * quantity_used
                oldest_purchase["quantity"] -= quantity_used
                oldest_purchase["total_cost"] = oldest_purchase["price"] * oldest_purchase["quantity"]
            total_cost_of_goods_sold += cost_of_goods_sold
            remaining_to_sell -= quantity_used
            profit = (current_sale_price - oldest_purchase["price"]) * quantity_used
            self._record_trade_cycle(good.name, profit, quantity_used, oldest_purchase["price"], current_sale_price, game_state.date)
        
        self.stats.goods_sold += 1
        self.stats.money_received += total_revenue
        good.sell(quantity_to_sell)
        self.record_trade(good, quantity_to_sell, current_sale_price, False, game_state)
        on_money_received(game_state, total_revenue)
        profit = total_revenue - total_cost_of_goods_sold
        profit_str = f"+{profit:.0f}g" if profit >= 0 else f"{profit:.0f}g"
        game_state.log_event(
            "TRADE",
            f"Sold {quantity_to_sell}× {good.name} at {current_sale_price:.0f}g"
            f" (profit {profit_str})"
        )
        return True
        
    def record_trade(self, good: Any, quantity: int, price: float, is_purchase: bool, game_state: Any) -> None:
        """Record a trade for statistical purposes.
        
        Args:
            good: The good object traded.
            quantity: Number of units.
            price: Price per unit.
            is_purchase: True if buying, False if selling.
            game_state: Current game state for timestamp.
        """
        trade = {
            "timestamp": game_state.date,
            "good": good.name,
            "quantity": quantity,
            "price": price,
            "type": "purchase" if is_purchase else "sale",
            "total": price * quantity
        }
        self.trades.append(trade)

    def _record_trade_cycle(self, good_name: str, profit: float, quantity: int, buy_price: float, sell_price: float, timestamp: datetime.datetime) -> Dict[str, Any]:
        """Record statistics for a completed trade cycle and store an individual record.
        
        A trade cycle is defined by the match of a sale with its original purchase(s) in FIFO order.
        """
        # Update overall statistics
        self.trade_cycles["total"] += 1
        self.trade_cycles["total_profit"] += profit
        
        if profit > 0:
            self.trade_cycles["successful"] += 1
        
        # Update good-specific statistics
        good_stats = self.trade_cycles["by_good"][good_name]
        good_stats["total"] += 1
        good_stats["total_profit"] += profit
        
        if profit > 0:
            good_stats["successful"] += 1
        
        # Update average profit
        if good_stats["total"] > 0:
            good_stats["avg_profit"] = good_stats["total_profit"] / good_stats["total"]
        
        # Update best and worst profit only if quantity is same
        profit_per_unit = profit / quantity
        
        if good_stats["best_profit"] < profit_per_unit or good_stats["total"] == 1:
            good_stats["best_profit"] = profit_per_unit
            
        if good_stats["worst_profit"] > profit_per_unit or good_stats["total"] == 1:
            good_stats["worst_profit"] = profit_per_unit
            
        # Track this specific trade cycle
        trade_cycle = {
            "good": good_name,
            "quantity": quantity,
            "buy_price": buy_price,
            "sell_price": sell_price,
            "profit": profit,
            "profit_per_unit": profit_per_unit,
            "timestamp": timestamp
        }
        
        self.trade_cycle_records.append(trade_cycle)
        return trade_cycle
    
    def update_wealth(self, goods: List[Any]) -> float:
        """Update the wealth, consisting of money and the value of all goods in stock.
        
        Args:
            goods: List of all good objects in the game to get current prices.
            
        Returns:
            float: The newly calculated total wealth value.
        """
        total_value = self.net_wealth(goods)
        self.wealth.append(total_value)
        self.money_history.append(self.money)
        self.property_value_history.append(self.get_property_value())
        self.loan_history.append(self.outstanding_loans())
        return total_value

    def net_wealth(self, goods: List[Any]) -> float:
        """Money, the goods in stock at their current price and the property, less the loans outstanding."""
        prices = {good.name: good.get_price() for good in goods}
        goods_value = sum(quantity * prices.get(name, 0.0) for name, quantity in self.good_stock.items())
        return self.money + goods_value + self.get_property_value() - self.outstanding_loans()

    def outstanding_loans(self) -> float:
        """The principal still owed on all active loans."""
        return sum(
            loan.get("remaining_principal", loan.get("amount", 0.0))
            for loan in self.active_loans
        )

    def trade_volume(self) -> float:
        """Everything ever paid for goods and received for them, in coins."""
        return self.stats.money_spent_goods + self.stats.money_received
    
    def get_property_value(self) -> float:
        """Return the total value of all owned properties.

        Buildings are valued at their purchase price for now; a proper
        valuation (depreciation, upgrades) can replace this later.
        """
        total = 0.0
        for buildings in self.properties.values():
            for building in buildings:
                if isinstance(building, dict):
                    total += building.get("buy_price", 0.0)
        return total

    def get_property_count(self) -> int:
        """Return the number of buildings the player owns across all categories (land is not a building)."""
        return sum(len(buildings) for kind, buildings in self.properties.items() if kind != LAND)

    # LAND
    # The farm land west of town is bought plot by plot from the town (the
    # farm's rules, src/sim/farm/land.py); each plot is a property record here,
    # valued at what it cost, so it counts in the property value, net wealth and
    # the merchant rank like a building, but not as a building.

    def land_plots(self) -> List[Dict[str, Any]]:
        return [e for e in self.properties.get(LAND, []) if isinstance(e, dict)]

    def land_plot_count(self) -> int:
        return len(self.land_plots())

    def get_land_value(self) -> float:
        return sum(e.get("buy_price", 0.0) for e in self.land_plots())

    def pay_for_land(self, amount: float) -> bool:
        """Pay for land: a property expense of its own kind. False, and nothing paid, without the money."""
        if self.money < amount:
            return False
        self.money -= amount
        self.expenditures += amount
        self.property_expenditures += amount
        self.land_expenditures += amount
        self.stats.land_spent += amount
        return True

    def record_land(self, plot: Sequence[int], price: float) -> None:
        """Note a plot paid for (``pay_for_land``) as the player's property."""
        self.properties.setdefault(LAND, []).append(
            {"plot": [int(plot[0]), int(plot[1])], "name": LAND_PLOT_NAME, "buy_price": float(price)})
        self.stats.land_plots_bought += 1

    def sync_land(self, owned: Iterable[Sequence[int]], price_of: Callable[[int], float]) -> None:
        """Make the land records match the plots the farm says are owned.

        A save from before land was property owns plots with no record: each gets
        one at the price the ``n``-th plot costs (``price_of(n)``, as the farm
        prices them), counted as bought; nothing is paid. Records of plots not
        owned are dropped.
        """
        owned = sorted((int(p[0]), int(p[1])) for p in owned)
        records = [e for e in self.land_plots() if tuple(e.get("plot", ())) in set(owned)]
        have = {tuple(e["plot"]) for e in records}
        for plot in owned:
            if plot not in have:
                records.append({"plot": list(plot), "name": LAND_PLOT_NAME, "buy_price": float(price_of(len(records)))})
        self.properties[LAND] = records
        self.stats.land_plots_bought = max(self.stats.land_plots_bought, len(records))

    def update_income_and_expenditures(self) -> None:
        """Update the income and expenditures history for the current day and reset daily counters."""
        self.income_history.append(self.income)
        self.expenditure_history.append(self.expenditures)
        self.transaction_expenditure_history.append(self.transaction_expenditures)
        self.donation_expenditure_history.append(self.donation_expenditures)
        self.cost_of_living_expenditure_history.append(self.cost_of_living_expenditures)
        self.license_expenditure_history.append(self.license_expenditures)
        self.loan_expenditure_history.append(self.loan_expenditures)
        self.overdraft_expenditure_history.append(self.overdraft_expenditures)
        self.miscellaneous_expenditure_history.append(self.miscellaneous_expenditures)
        self.property_expenditure_history.append(self.property_expenditures)
        self.land_expenditure_history.append(self.land_expenditures)
        self.cheat_income_history.append(self.cheat_income)
        self.cheat_expenditure_history.append(self.cheat_expenditures)
        for category, amount in self.donations.items():
            self.donation_history[category].append(amount)
        for category, amount in self.labor_income.items():
            self.labor_income_history[category].append(amount)
        for category, amount in self.cost_of_living.items():
            self.cost_of_living_history[category].append(amount)
        self.income = 0
        self.expenditures = 0
        self.transaction_expenditures = 0
        self.donation_expenditures = 0
        self.cost_of_living_expenditures = 0
        self.license_expenditures = 0
        self.loan_expenditures = 0.0
        self.overdraft_expenditures = 0.0
        self.miscellaneous_expenditures = 0.0
        self.property_expenditures = 0.0
        self.land_expenditures = 0.0
        self.cheat_income = 0.0
        self.cheat_expenditures = 0.0
        for category in self.donations:
            self.donations[category] = 0
        for category in self.labor_income:
            self.labor_income[category] = 0.0
        for category in self.cost_of_living:
            self.cost_of_living[category] = 0.0
    
    def update_total_stock(self) -> int:
        """Update the total stock count history.
        
        Returns:
            int: The current total number of units in stock.
        """
        total_stock = sum(self.good_stock.values())
        self.total_stock.append(total_stock)
        
        # Also track owned buildings and the storage they unlock
        self.house_history.append(self.get_property_count())
        self.land_history.append(self.land_plot_count())
        self.storage_capacity_history.append(self.storage_capacity)

        return total_stock
    
    def avg_buy_price(self, good_name: str) -> Optional[float]:
        """Return the FIFO-weighted average buy price for goods currently held.

        Returns None if no stock is held for this good.
        """
        entries = self.purchase_history.get(good_name, [])
        total_cost = sum(e["total_cost"] for e in entries)
        total_qty = sum(e["quantity"] for e in entries)
        if total_qty == 0:
            return None
        return total_cost / total_qty

    @staticmethod
    def _empty_trade_cycle_stats() -> Dict[str, Any]:
        """Trade cycle statistics of a good that has not been traded yet."""
        return {
            "total": 0,
            "successful": 0,
            "total_profit": 0,
            "avg_profit": 0,
            "best_profit": 0,
            "worst_profit": 0,
        }

    def add_missing_goods(self, good_names: List[str]) -> None:
        """Give goods the depot has no entries for (from a save made before they
        existed) an empty stock, a stock history of zeros as long as the others',
        and empty purchase and trade cycle records."""
        history_len = max((len(h) for h in self.stock_history.values()), default=1)
        for good_name in good_names:
            self.good_stock.setdefault(good_name, 0)
            self.stock_history.setdefault(good_name, [0] * history_len)
            self.purchase_history.setdefault(good_name, [])
            self.trade_cycles["by_good"].setdefault(good_name, self._empty_trade_cycle_stats())

    def update_stock_history(self) -> None:
        """Update the stock history for all goods for bookkeeping."""
        for good_name, quantity in self.good_stock.items():
            self.stock_history[good_name].append(quantity)
    
    def get_trade_cycle_stats(self, current_date: datetime.datetime, time_delta: Optional[datetime.timedelta]) -> Dict[str, Any]:
        """Return summarized trade cycle statistics filtered by an optional time_delta.
           
        Args:
            current_date: The reference date for filtering.
            time_delta: The duration to look back. If None, all history is included.
            
        Returns:
            Dict[str, Any]: Summarized statistics including total cycles, success rate, and best/worst goods.
        """
        if time_delta is not None:
            start_date = current_date - time_delta
            records = [r for r in self.trade_cycle_records if r["timestamp"] >= start_date]
        else:
            records = self.trade_cycle_records[:]
        
        total_cycles = len(records)
        successful_cycles = sum(1 for r in records if r["profit"] > 0)
        total_profit = sum(r["profit"] for r in records)
        
        # Group profit per unit by good for aggregation
        by_good = {}
        for r in records:
            name = r["good"]
            by_good.setdefault(name, []).append(r["profit_per_unit"])
        best_goods = sorted(
            [(name, sum(profits)/len(profits)) for name, profits in by_good.items()],
            key=lambda x: x[1],
            reverse=True
        )
        worst_goods = sorted(
            [(name, sum(profits)/len(profits)) for name, profits in by_good.items()],
            key=lambda x: x[1]
        )
        stats = {
            "total_cycles": total_cycles,
            "successful_cycles": successful_cycles,
            "success_rate": (successful_cycles/total_cycles*100) if total_cycles > 0 else 0,
            "total_profit": total_profit,
            "best_goods": best_goods[:3], 
            "worst_goods": worst_goods[:3]
        }
        return stats
    
    def book_cost_of_living(self, cost_of_living: float, category: str = BASE_COST_CATEGORY) -> None:
        """Book the cost of living for the current day.
        
        Args:
            cost_of_living: The amount to deduct from money and add to expenditures.
            category: Its subcategory: the daily base cost, food at a tavern, a room at an inn.
        """
        self.money -= cost_of_living
        self.expenditures += cost_of_living
        self.cost_of_living_expenditures += cost_of_living
        if category != BASE_COST_CATEGORY:
            if category not in self.cost_of_living:
                self.cost_of_living[category] = 0.0
                self.cost_of_living_history[category] = [0.0] * len(self.cost_of_living_expenditure_history)
            self.cost_of_living[category] += cost_of_living

    def book_donation(self, amount: float, category: str = "Church Donations") -> bool:
        """Book a donation as an expenditure.
        
        Args:
            amount: The donation amount.
            category: The donation subcategory (e.g. "Church Donations").
            
        Returns:
            bool: True if the donation was booked successfully, False if insufficient funds.
        """
        if self.money < amount:
            return False
        
        self.money -= amount
        self.expenditures += amount
        self.donation_expenditures += amount
        
        # Track by subcategory, initialize if new
        if category not in self.donations:
            self.donations[category] = 0
            self.donation_history[category] = [0.0] * len(self.donation_expenditure_history)
        self.donations[category] += amount
        self.stats.donations_total += amount
        return True

    def missing_goods(self, needed: Dict[str, int]) -> Dict[str, int]:
        """How many of each good the stock falls short of `needed`; empty if it has them all."""
        return {
            name: quantity - self.good_stock.get(name, 0)
            for name, quantity in needed.items()
            if self.good_stock.get(name, 0) < quantity
        }

    def donate_goods(self, needed: Dict[str, int], goods: List[Any], category: str) -> Optional[float]:
        """Give goods away from the stock, booked as a donation at their current market price.

        The goods leave the slots and the oldest purchases first, like a sale but
        with no trade cycle: nothing was earned on them. Money does not change.

        Args:
            needed: Good name -> units given.
            goods: All good objects, for their current prices.
            category: The donation subcategory (e.g. "Church Feasts").

        Returns:
            The value booked, or None (and nothing taken) if the stock lacks any of them.
        """
        if self.missing_goods(needed):
            return None
        prices = {good.name: good.get_price() for good in goods}
        value = sum(quantity * prices.get(name, 0.0) for name, quantity in needed.items())

        for name, quantity in needed.items():
            self._remove_stock(name, quantity)

        self.expenditures += value
        self.donation_expenditures += value
        if category not in self.donations:
            self.donations[category] = 0
            self.donation_history[category] = [0.0] * len(self.donation_expenditure_history)
        self.donations[category] += value
        self.stats.donations_total += value
        self.stats.goods_donated += sum(needed.values())
        self.stats.goods_donated_value += value
        return value

    def use_goods(self, needed: Dict[str, int]) -> bool:
        """Use goods up (a piece of bread held out to a sheep): out of the slots and the oldest
        purchases, like a gift, but booked as nothing at all.

        Args:
            needed: Good name -> units used.

        Returns:
            True if they were taken, False (and nothing taken) if the stock lacks any of them.
        """
        if self.missing_goods(needed):
            return False
        for name, quantity in needed.items():
            self._remove_stock(name, quantity)
        return True

    def carried(self, good_name: str) -> int:
        """Units of a good the player carries in the pack."""
        return sum(slot["qty"] for slot in self.pack_slots if slot["good"] == good_name)

    def use_carried(self, needed: Dict[str, int]) -> bool:
        """Use goods up out of the pack alone (Wood and Stone hammered into a building on the farm),
        booked as nothing, like ``use_goods``.

        Returns:
            True if they were taken, False (and nothing taken) if the pack lacks any of them.
        """
        if any(self.carried(name) < quantity for name, quantity in needed.items()):
            return False
        for name, quantity in needed.items():
            remaining = quantity
            for slot in sorted((s for s in self.pack_slots if s["good"] == name), key=lambda s: s["qty"]):
                take = min(remaining, slot["qty"])
                slot["qty"] -= take
                remaining -= take
                if slot["qty"] <= 0:
                    slot["good"], slot["qty"] = None, 0
                if remaining <= 0:
                    break
            self.good_stock[name] -= quantity
            self._forget_purchases(name, quantity)
        return True

    def _forget_purchases(self, name: str, quantity: int) -> None:
        """Take units off a good's purchase history, the oldest first."""
        remaining = quantity
        entries = self.purchase_history.get(name, [])
        while remaining > 0 and entries:
            oldest = entries[0]
            if oldest["quantity"] <= remaining:
                remaining -= oldest["quantity"]
                entries.pop(0)
            else:
                oldest["quantity"] -= remaining
                oldest["total_cost"] = oldest["price"] * oldest["quantity"]
                remaining = 0

    def _remove_stock(self, name: str, quantity: int) -> None:
        """Take goods out of the slots and the stock, the oldest purchases first, with nothing booked."""
        self._take_goods(name, quantity)
        self.good_stock[name] -= quantity
        self._forget_purchases(name, quantity)

    def book_labor_income(self, amount: float, category: str) -> None:
        """Book income earned directly from a minigame (e.g. woodhacking).

        Unlike selling goods, this money is credited straight to the player's
        cash with no transaction cost — it represents labor, not a trade.

        Args:
            amount: The amount earned.
            category: The minigame/source name (e.g. "Woodhacking").
        """
        self.money += amount
        self.income += amount
        if category not in self.labor_income:
            self.labor_income[category] = 0.0
            self.labor_income_history[category] = [0.0] * len(self.income_history)
        self.labor_income[category] += amount

    def book_cheat(self, amount: float) -> None:
        """Money out of thin air (a cheat, only offered in debug mode): a positive amount added, a
        negative one taken away, booked as income or as an expense under CHEAT_CATEGORY, apart from
        everything earned or spent, and counted in the statistics. The balance may go below nought.

        Args:
            amount: Coins to add (positive) or take away (negative).
        """
        if amount > 0:
            self.money += amount
            self.income += amount
            self.cheat_income += amount
            self.stats.cheated_in += amount
        elif amount < 0:
            self.money += amount
            self.expenditures -= amount
            self.cheat_expenditures -= amount
            self.stats.cheated_out -= amount
        else:
            return
        self.stats.cheats_used += 1

    def book_loan_interest(self, amount: float) -> None:
        """Charge loan interest.

        Args:
            amount: The amount to deduct from money and record as loan expenditure.
        """
        self.money -= amount
        self.expenditures += amount
        self.loan_expenditures += amount

    def book_overdraft_penalty(self, amount: float) -> None:
        """Charge an overdraft penalty (negative balance fee).

        Args:
            amount: The amount to deduct from money and record as overdraft expenditure.
        """
        self.money -= amount
        self.expenditures += amount
        self.overdraft_expenditures += amount
        self.stats.overdraft_count += 1

    def book_miscellaneous(self, amount: float) -> bool:
        """Charge a miscellaneous expense (e.g. throwing a coin into a well).

        Args:
            amount: The amount to deduct from money and record as miscellaneous expenditure.

        Returns:
            bool: True if the expense was booked successfully, False if insufficient funds.
        """
        if self.money < amount:
            return False
        self.money -= amount
        self.expenditures += amount
        self.miscellaneous_expenditures += amount
        return True

    def buy_warehouse(self, warehouse: Any, game_state: Any) -> bool:
        """Purchase a warehouse building, expanding storage capacity.

        Args:
            warehouse: The Warehouse instance being purchased.
            game_state: Current game state (for warnings and event logging).

        Returns:
            bool: True if the purchase succeeded, False if insufficient funds.
        """
        if self.money < warehouse.buy_price:
            game_state.show_hint("Not enough money to purchase this building.")
            return False
        self.money -= warehouse.buy_price
        self.expenditures += warehouse.buy_price
        self.property_expenditures += warehouse.buy_price
        self.storage_capacity += warehouse.buy_storage
        self.warehouse_count += 1
        warehouse.is_owned = True
        self.properties["warehouses"].append({
            "tmx_id": warehouse.tmx_id,
            "name": warehouse.name,
            "buy_price": warehouse.buy_price,
            "buy_storage": warehouse.buy_storage,
            "slots": self.empty_slots(warehouse.buy_slots),
            "slot_size": warehouse.buy_slot_size,
            "accepts": None,
        })
        self.storage_order = self.storage_priority()  # the new one at the end
        self.stats.properties_bought += 1
        on_money_spent(game_state, warehouse.buy_price)
        game_state.log_event(
            "PROPERTY",
            f"Purchased {warehouse.display_name or warehouse.name} for {warehouse.buy_price:,}g (+{warehouse.buy_slots} slots of {warehouse.buy_slot_size})"
        )
        return True

    # HOMES
    # A house bought to live in (models/institutions/home.py) is a property
    # record in properties[HOMES], valued at what it cost that day (its price
    # follows the economy, models/home_price.py), so it counts in the property
    # value, net wealth, the building count and the merchant rank like a
    # warehouse. It has a chest inside (models/interior/): a storage of its own,
    # HOME_CHEST_SLOTS of HOME_CHEST_SLOT_SIZE in its record ("slots", "slot_size",
    # "accepts"), keyed by the home's Tiled id like a warehouse (warehouse_entry
    # finds either), so purchases, the priority list and the filters use it too.

    def home_entries(self) -> List[Dict[str, Any]]:
        """The owned homes' records, in the order they were bought."""
        return [e for e in self.properties.get(HOMES, []) if isinstance(e, dict)]

    def owns_home(self, tmx_id: int) -> bool:
        return any(e.get("tmx_id") == tmx_id for e in self.home_entries())

    def buy_home(self, home: Any, price: float, game_state: Any) -> bool:
        """Buy a house to live in at today's `price`, booked as a property expense.

        Returns:
            bool: True if bought; False, and nothing paid, without the money or if it is owned already.
        """
        if self.owns_home(home.tmx_id):
            return False
        if self.money < price:
            game_state.show_hint("Not enough money to buy this house.")
            return False
        self.money -= price
        self.expenditures += price
        self.property_expenditures += price
        home.is_owned = True
        name = home.display_name or home.name
        self.properties.setdefault(HOMES, []).append({
            "tmx_id": home.tmx_id,
            "name": name,
            "buy_price": float(price),
            **self._home_chest(),
        })
        self.storage_capacity += HOME_CHEST_SLOTS * HOME_CHEST_SLOT_SIZE
        self.storage_order = self.storage_priority()   # its chest at the end
        self.stats.properties_bought += 1
        on_money_spent(game_state, price)
        game_state.log_event("PROPERTY", f"Bought the {name} as a home for {price:,.0f}g")
        return True

    # STORAGE SLOTS
    # good_stock is the total of everything the player holds; where it lies is
    # kept in slots, each holding up to its size of one good only, so room left
    # in a slot that is not full is lost to every other good. The starting
    # storage has STARTING_STORAGE_SLOTS of SLOT_SIZE (starting_slots, its filter
    # starting_accepts); it is no building of its own, and once the intro is done
    # it is shown as Uncle Gared's shop (intro.SHOP_HOUSE); each owned warehouse has its own, in its properties
    # entry ("slots", "slot_size"). Purchases top up the slots already holding
    # the good first, then take empty ones, going through the storages in
    # storage_order, the player's priority list (the starting storage first and
    # the warehouses in the order bought, until reordered); sales go through it
    # from the other end, the least filled slots of the good first.
    #
    # Filters steer where goods may go: a warehouse accepts all goods or only
    # some (its entry's "accepts", None for all), and a slot may be reserved
    # for one good ("reserved"), which it alone then takes, whatever the
    # warehouse accepts. They only decide where new goods go: what a slot
    # already holds stays.
    #
    # The player's pack (pack_slots, PACK_SLOTS of PACK_SLOT_SIZE) is slots
    # too, its goods part of good_stock like any others. Purchases never go
    # into it: goods are only carried from a warehouse and back
    # (carry_from_warehouse, store_in_warehouse), and sales take from it last.

    @staticmethod
    def empty_slots(count: int) -> List[Dict[str, Any]]:
        return [{"good": None, "qty": 0} for _ in range(count)]

    def _owned_warehouses(self) -> List[Dict[str, Any]]:
        """The owned warehouses' entries, in the order they were bought."""
        return [e for e in self.properties.get("warehouses", []) if isinstance(e, dict)]

    @classmethod
    def _home_chest(cls) -> Dict[str, Any]:
        """A home's chest, as its record holds it."""
        return {"slots": cls.empty_slots(HOME_CHEST_SLOTS), "slot_size": HOME_CHEST_SLOT_SIZE, "accepts": None,
                "buy_storage": HOME_CHEST_SLOTS * HOME_CHEST_SLOT_SIZE}

    def _storage_entries(self) -> List[Dict[str, Any]]:
        """Every record holding a storage: the owned warehouses, then the homes' chests."""
        return self._owned_warehouses() + [e for e in self.home_entries() if "slots" in e]

    def warehouse_entry(self, tmx_id: int) -> Optional[Dict[str, Any]]:
        """The properties entry of the owned warehouse (or home, for its chest) with this Tiled id, if any."""
        for entry in self._storage_entries():
            if entry.get("tmx_id") == tmx_id:
                return entry
        return None

    def _storage(self, key: Any) -> Optional[Tuple[List[Dict[str, Any]], int, Optional[List[str]]]]:
        """One storage's slots, slot size and the goods it accepts, by its key: START
        for the starting storage, else an owned warehouse's Tiled id."""
        if key == START:
            return self.starting_slots, SLOT_SIZE, self.starting_accepts
        entry = self.warehouse_entry(key)
        if entry is None or "slots" not in entry:
            return None
        return entry["slots"], entry["slot_size"], entry.get("accepts")

    def warehouse_slots(self, tmx_id: Any) -> List[Dict[str, Any]]:
        """Copies of the slots of a storage (an owned warehouse's Tiled id, or START)."""
        storage = self._storage(tmx_id)
        return [dict(slot) for slot in storage[0]] if storage else []

    def storage_accepts(self, key: Any) -> Optional[List[str]]:
        """The goods a storage accepts (None: all of them)."""
        storage = self._storage(key)
        return storage[2] if storage else None

    def _ordered_storages(self) -> List[Storage]:
        """Every storage, in the order of the priority list; any it misses go last."""
        by_key = {START: (self.starting_slots, SLOT_SIZE, self.starting_accepts)}
        for entry in self._storage_entries():
            if "slots" in entry:
                by_key[entry.get("tmx_id")] = (entry["slots"], entry["slot_size"], entry.get("accepts"))
        order = [key for key in dict.fromkeys(self.storage_order) if key in by_key]
        order += [key for key in by_key if key not in order]
        return [(key, *by_key[key]) for key in order]

    def _storages(self) -> List[Tuple[List[Dict[str, Any]], int]]:
        """Every storage's slots with their size, in the order of the priority list."""
        return [(slots, size) for _, slots, size, _ in self._ordered_storages()]

    def storage_priority(self) -> List[Any]:
        """The storages' keys (START, or a warehouse's Tiled id) in the order purchases go to them."""
        return [key for key, _, _, _ in self._ordered_storages()]

    def move_in_priority(self, key: Any, step: int) -> None:
        """Move a storage up (step < 0) or down the priority list."""
        order = self.storage_priority()
        if key not in order:
            return
        i = order.index(key)
        j = max(0, min(len(order) - 1, i + step))
        order.insert(j, order.pop(i))
        self.storage_order = order

    def set_accepted_goods(self, tmx_id: Any, goods: Optional[Iterable[str]]) -> None:
        """Let a warehouse (or the starting storage, START) accept only these goods (None: all of them)."""
        accepts = None if goods is None else sorted(goods)
        if tmx_id == START:
            self.starting_accepts = accepts
            return
        entry = self.warehouse_entry(tmx_id)
        if entry is not None:
            entry["accepts"] = accepts

    def set_slot_reservation(self, tmx_id: Any, slot_index: int, good_name: Optional[str]) -> None:
        """Reserve a storage's slot for one good, or free it for any (None)."""
        storage = self._storage(tmx_id)
        if storage is None or not 0 <= slot_index < len(storage[0]):
            return
        slot = storage[0][slot_index]
        if good_name is None:
            slot.pop("reserved", None)
        else:
            slot["reserved"] = good_name

    @staticmethod
    def slot_takes(slot: Dict[str, Any], good_name: str, accepts: Optional[List[str]]) -> bool:
        """Whether a slot may take (more of) a good: it holds no other, and its
        reservation, or failing one its storage's filter, lets the good in."""
        if slot["good"] not in (None, good_name):
            return False
        reserved = slot.get("reserved")
        if reserved is not None:
            return reserved == good_name
        return accepts is None or good_name in accepts

    def total_capacity(self) -> int:
        """Every unit the player can hold: the storages' and the pack's."""
        return self.storage_capacity + len(self.pack_slots) * PACK_SLOT_SIZE

    def pack_total(self) -> int:
        """How many units the player carries."""
        return sum(1 if self.is_special_slot(slot) else slot["qty"] for slot in self.pack_slots
                   if slot["good"] is not None)

    @classmethod
    def _room(cls, storages: List[Storage], good_name: str, filtered: bool) -> int:
        return sum(
            max(0, size - slot["qty"])
            for _, slots, size, accepts in storages
            for slot in slots
            if (cls.slot_takes(slot, good_name, accepts) if filtered else slot["good"] in (None, good_name))
        )

    def room_for(self, good_name: str, filtered: bool = True) -> int:
        """How many more units of a good a purchase can store: the rest of its slots
        and the empty ones, those the filters keep for other goods left out unless
        filtered is False."""
        return self._room(self._ordered_storages(), good_name, filtered)

    def room_in_warehouse(self, tmx_id: int, good_name: str, filtered: bool = True) -> int:
        """How many more units of a good one warehouse can take."""
        return self._room([s for s in self._ordered_storages() if s[0] == tmx_id], good_name, filtered)

    def _store_goods(self, good_name: str, quantity: int, filtered: bool = True) -> int:
        """Put bought goods in the storages' slots; returns how many did not fit."""
        return self._fill(self._ordered_storages(), good_name, quantity, filtered)

    @classmethod
    def _fill(cls, storages: List[Storage], good_name: str, quantity: int, filtered: bool = True) -> int:
        """Top up these slots holding the good, then take empty ones; returns how many did not fit."""
        def takes(slot: Dict[str, Any], accepts: Optional[List[str]]) -> bool:
            return cls.slot_takes(slot, good_name, accepts) if filtered else slot["good"] in (None, good_name)

        for _, slots, size, accepts in storages:
            for slot in slots:
                if quantity > 0 and slot["good"] == good_name and takes(slot, accepts):
                    put = min(quantity, max(0, size - slot["qty"]))
                    slot["qty"] += put
                    quantity -= put
        for _, slots, size, accepts in storages:
            for slot in slots:
                if quantity > 0 and slot["good"] is None and takes(slot, accepts):
                    put = min(quantity, size)
                    slot["good"], slot["qty"] = good_name, put
                    quantity -= put
        return quantity

    def room_to_receive(self, good_name: str) -> int:
        """How many units of a good given to the player fit: the pack's room and a purchase's."""
        return self.room_for(good_name) + self._room([(None, self.pack_slots, PACK_SLOT_SIZE, None)], good_name, True)

    def room_in_pack(self, good_name: str) -> int:
        """How many more units of a good the player's hands (the pack) can take."""
        return self._room([(None, self.pack_slots, PACK_SLOT_SIZE, None)], good_name, True)

    # -- live chickens -------------------------------------------------------------------
    #
    # A chicken of the player's farm that is not in a pen (``Farm.crate``) lies in a
    # slot of its own, one bird to a slot: {"good": BIRD_GOOD, "qty": 1, "bird": id}.
    # It is in the hands (a pack slot) or put away in a storage, in an empty slot
    # not kept for a good (a chicken is no good, so a storage's filter does not
    # stop it). It is not in good_stock and has no price: the farm owns the bird,
    # the slot only says where it is. Goods never go into a chicken's slot.

    @staticmethod
    def is_bird_slot(slot: Dict[str, Any]) -> bool:
        return slot.get("bird") is not None

    @staticmethod
    def _bird_slot_free(slot: Dict[str, Any]) -> bool:
        return slot["good"] is None and slot.get("reserved") is None

    def _all_slot_lists(self) -> List[Tuple[Any, List[Dict[str, Any]]]]:
        """(key, slots) of the hands (key None) and every storage."""
        return [(None, self.pack_slots)] + [(key, slots) for key, slots, _, _ in self._ordered_storages()]

    def carried_birds(self) -> List[int]:
        """The ids of the chickens in the player's hands, in slot order."""
        return [slot["bird"] for slot in self.pack_slots if self.is_bird_slot(slot)]

    def bird_places(self) -> Dict[int, Any]:
        """Where each chicken lies: None for the hands, else its storage's key."""
        return {slot["bird"]: key for key, slots in self._all_slot_lists() for slot in slots
                if self.is_bird_slot(slot)}

    def has_hand_free(self) -> bool:
        """Whether a hand is free for a chicken."""
        return any(self._bird_slot_free(slot) for slot in self.pack_slots)

    def storage_for_bird(self) -> Optional[Any]:
        """The first storage in the priority list with a free slot for a chicken, or None."""
        for key, slots, _, _ in self._ordered_storages():
            if any(self._bird_slot_free(slot) for slot in slots):
                return key
        return None

    @classmethod
    def _put_bird(cls, slots: List[Dict[str, Any]], bird_id: int) -> bool:
        for slot in slots:
            if cls._bird_slot_free(slot):
                slot["good"], slot["qty"], slot["bird"] = BIRD_GOOD, 1, bird_id
                return True
        return False

    def carry_bird(self, bird_id: int) -> bool:
        """Take a chicken into the hands; False without a free hand."""
        return self._put_bird(self.pack_slots, bird_id)

    def store_bird(self, bird_id: int, key: Any = None) -> bool:
        """Put a chicken in a storage (this one, or the first with room); False without room."""
        key = self.storage_for_bird() if key is None else key
        storage = self._storage(key) if key is not None else None
        return storage is not None and self._put_bird(storage[0], bird_id)

    def remove_bird(self, bird_id: int) -> bool:
        """Free the slot a chicken lies in (let out, sold, dead); False if it lay in none."""
        for _, slots in self._all_slot_lists():
            for slot in slots:
                if slot.get("bird") == bird_id:
                    slot["good"], slot["qty"] = None, 0
                    del slot["bird"]
                    return True
        return False

    def sync_birds(self, crate: Iterable[int]) -> None:
        """Make the chickens' slots agree with the farm's crate: free the slots of birds no longer in it,
        and give each bird in it without one a slot (the hands first, then the storages, and failing
        both an extra slot of the starting storage, as ``settle_storage`` gives goods that do not fit)."""
        wanted = list(dict.fromkeys(crate))
        for bird_id in set(self.bird_places()) - set(wanted):
            self.remove_bird(bird_id)
        placed = self.bird_places()
        for bird_id in wanted:
            if bird_id in placed:
                continue
            if not (self.carry_bird(bird_id) or self.store_bird(bird_id)):
                self.starting_slots.append({"good": BIRD_GOOD, "qty": 1, "bird": bird_id})

    # -- loose eggs ------------------------------------------------------------------------
    #
    # The eggs the player picked up off their farm's pens and has not got a dozen of
    # yet (``Farm.basket``) lie in the hands, up to LOOSE_EGGS_PER_SLOT to a slot:
    # {"good": LOOSE_EGGS, "qty": n, "eggs": True}. Like a chicken's, such a slot is
    # not in good_stock and has no price; it stays in the hands (``_move`` will not
    # put it away), and a full dozen leaves it as a unit of Eggs (``Farm.pack_basket``).

    @staticmethod
    def is_egg_slot(slot: Dict[str, Any]) -> bool:
        return bool(slot.get("eggs"))

    @classmethod
    def is_special_slot(cls, slot: Dict[str, Any]) -> bool:
        """A slot that holds no goods: a chicken's or the loose eggs'."""
        return cls.is_bird_slot(slot) or cls.is_egg_slot(slot)

    def loose_eggs(self) -> int:
        """How many loose eggs the hands hold."""
        return sum(slot["qty"] for slot in self.pack_slots if self.is_egg_slot(slot))

    def loose_egg_room(self) -> int:
        """How many more loose eggs the hands can take: what the egg slots have room for, and a dozen a
        free hand (a dozen is packed into a unit of Eggs, which keeps that hand)."""
        room = 0
        for slot in self.pack_slots:
            if self.is_egg_slot(slot):
                room += max(0, LOOSE_EGGS_PER_SLOT - slot["qty"])
            elif self._bird_slot_free(slot):
                room += LOOSE_EGGS_PER_SLOT
        return room

    def sync_loose_eggs(self, count: int) -> int:
        """Make the hands hold `count` loose eggs: the egg slots filled first, then free hands, the slots no
        longer needed emptied. Returns how many found a place (fewer only if the hands are too full)."""
        left = max(0, int(count))
        egg_slots = [slot for slot in self.pack_slots if self.is_egg_slot(slot)]
        free = [slot for slot in self.pack_slots if self._bird_slot_free(slot)]
        for slot in egg_slots + free:
            take = min(left, LOOSE_EGGS_PER_SLOT)
            if take > 0:
                slot["good"], slot["qty"], slot["eggs"] = LOOSE_EGGS, take, True
                left -= take
            elif self.is_egg_slot(slot):
                slot["good"], slot["qty"] = None, 0
                del slot["eggs"]
        return max(0, int(count)) - left

    def pick_up(self, good_name: str, quantity: int, date: datetime.datetime) -> bool:
        """Take goods lying on the ground into the player's hands, all of them or none (models/ground_items.py).

        Only the pack takes them: they are carried, to be put away at a storage. Booked as
        bought for nothing, as a gift is (``receive_goods``).

        Returns:
            True if they were picked up, False (and nothing changed) without room in the hands for all.
        """
        if quantity <= 0 or self.room_in_pack(good_name) < quantity:
            return False
        self._fill([(None, self.pack_slots, PACK_SLOT_SIZE, None)], good_name, quantity)
        self.good_stock[good_name] = self.good_stock.get(good_name, 0) + quantity
        self.purchase_history.setdefault(good_name, []).append(
            {"timestamp": date, "price": 0.0, "quantity": quantity, "total_cost": 0.0})
        return True

    def receive_goods(self, good_name: str, quantity: int, date: datetime.datetime) -> bool:
        """Take in goods given to the player, all of them or none.

        They go into the pack first, and what does not fit there where a purchase
        would, as the filters allow. Booked as bought for nothing, so selling them is all
        profit; nothing is spent and no trade is recorded.

        Args:
            good_name: The good given.
            quantity: How many units.
            date: When, for the purchase history.

        Returns:
            True if they were taken in, False (and nothing changed) without room for all.
        """
        if quantity <= 0 or self.room_to_receive(good_name) < quantity:
            return False
        left = self._fill([(None, self.pack_slots, PACK_SLOT_SIZE, None)], good_name, quantity)
        self._store_goods(good_name, left)
        self.good_stock[good_name] = self.good_stock.get(good_name, 0) + quantity
        self.purchase_history.setdefault(good_name, []).append(
            {"timestamp": date, "price": 0.0, "quantity": quantity, "total_cost": 0.0})
        return True

    def _take_goods(self, good_name: str, quantity: int) -> None:
        """Take goods out of their slots, the last storage in the priority list and the
        least filled slot first, the pack last."""
        for slots, _ in list(reversed(self._storages())) + [(self.pack_slots, PACK_SLOT_SIZE)]:
            for slot in sorted((s for s in slots if s["good"] == good_name), key=lambda s: s["qty"]):
                if quantity <= 0:
                    break
                take = min(quantity, slot["qty"])
                slot["qty"] -= take
                quantity -= take
                if slot["qty"] <= 0:
                    slot["good"], slot["qty"] = None, 0
        # Slots beyond the starting storage's own only hold what an old save had too much of
        extra = self.starting_slots[STARTING_STORAGE_SLOTS:]
        self.starting_slots[STARTING_STORAGE_SLOTS:] = [s for s in extra if s["good"] is not None]

    def _move(self, source: List[Dict[str, Any]], index: int, target: List[Dict[str, Any]],
              target_size: int, quantity: int, accepts: Optional[List[str]] = None) -> int:
        """Move up to quantity of one slot's good into other slots, as their filters
        allow; returns how many moved."""
        if not 0 <= index < len(source):
            return 0
        slot = source[index]
        if slot["good"] is None or quantity <= 0:
            return 0
        if self.is_egg_slot(slot):
            return 0                    # loose eggs stay in the hands till they make a dozen
        if self.is_bird_slot(slot):
            # A chicken goes whole into a free slot of its own, whatever the filters
            if not self._put_bird(target, slot["bird"]):
                return 0
            slot["good"], slot["qty"] = None, 0
            del slot["bird"]
            return 1
        quantity = min(quantity, slot["qty"])
        moved = quantity - self._fill([(None, target, target_size, accepts)], slot["good"], quantity)
        slot["qty"] -= moved
        if slot["qty"] <= 0:
            slot["good"], slot["qty"] = None, 0
        return moved

    def carry_from_warehouse(self, tmx_id: Any, slot_index: int, quantity: int) -> int:
        """Put up to quantity of a storage slot's good (an owned warehouse's, or START's)
        into the pack; returns how many moved."""
        storage = self._storage(tmx_id)
        if storage is None:
            return 0
        return self._move(storage[0], slot_index, self.pack_slots, PACK_SLOT_SIZE, quantity)

    def store_in_warehouse(self, tmx_id: Any, pack_index: int, quantity: int) -> int:
        """Put up to quantity of a pack slot's good into a storage (an owned warehouse,
        or START), as its filters allow; returns how many moved."""
        storage = self._storage(tmx_id)
        if storage is None:
            return 0
        slots, size, accepts = storage
        return self._move(self.pack_slots, pack_index, slots, size, quantity, accepts)

    def settle_storage(self, warehouse_layouts: Dict[int, Tuple[int, int]]) -> None:
        """Make the slots agree with good_stock after loading a save.

        Args:
            warehouse_layouts: (slot count, slot size) of the map's warehouses by
                Tiled id, for warehouses bought before storage had slots.

        Should the slots not hold exactly good_stock (a save from before slots,
        or one edited by hand), everything is packed into them again, the
        largest stocks first, where the filters let them and then where they
        do not; what does not fit gets extra slots in the starting storage,
        which go once they are emptied. The pack keeps what it carries, unless
        that is more than the player has.
        """
        for entry in self._owned_warehouses():
            if "slots" not in entry:
                count, size = warehouse_layouts.get(
                    entry.get("tmx_id"), (entry.get("buy_storage", 0) // SLOT_SIZE, SLOT_SIZE))
                entry["slots"], entry["slot_size"] = self.empty_slots(count), size
            entry.pop("stock", None)
            entry.setdefault("accepts", None)
        for entry in self.home_entries():
            if "slots" not in entry:          # a home bought before it had a chest
                entry.update(self._home_chest())
                self.storage_capacity += HOME_CHEST_SLOTS * HOME_CHEST_SLOT_SIZE
        self.storage_order = self.storage_priority()
        if len(self.starting_slots) < STARTING_STORAGE_SLOTS:
            self.starting_slots += self.empty_slots(STARTING_STORAGE_SLOTS - len(self.starting_slots))
        if len(self.pack_slots) < PACK_SLOTS:
            self.pack_slots += self.empty_slots(PACK_SLOTS - len(self.pack_slots))
        for slot in self.pack_slots:
            # A pack slot from when they held more: the rest goes back into storage below
            if not self.is_egg_slot(slot):
                slot["qty"] = min(slot["qty"], PACK_SLOT_SIZE)

        # The chickens' and loose eggs' slots are left where they are: they hold no goods (sync_birds and
        # sync_loose_eggs keep them)
        held: Dict[str, int] = {}
        for slots, _ in self._storages() + [(self.pack_slots, PACK_SLOT_SIZE)]:
            for slot in slots:
                if slot["good"] is not None and not self.is_special_slot(slot):
                    held[slot["good"]] = held.get(slot["good"], 0) + slot["qty"]
        if held == {g: q for g, q in self.good_stock.items() if q > 0}:
            return

        carried: Dict[str, int] = {}
        for slot in sorted(self.pack_slots, key=lambda s: -s["qty"]):
            if slot["good"] is not None and not self.is_special_slot(slot):
                slot["qty"] = max(0, min(slot["qty"], self.good_stock.get(slot["good"], 0) - carried.get(slot["good"], 0)))
                if slot["qty"] == 0:
                    slot["good"] = None
                else:
                    carried[slot["good"]] = carried.get(slot["good"], 0) + slot["qty"]

        for slots, _ in self._storages():
            for slot in slots:
                if not self.is_special_slot(slot):
                    slot["good"], slot["qty"] = None, 0
        extra = self.starting_slots[STARTING_STORAGE_SLOTS:]
        self.starting_slots[STARTING_STORAGE_SLOTS:] = [s for s in extra if self.is_special_slot(s)]
        stored = {g: q - carried.get(g, 0) for g, q in self.good_stock.items()}
        for good_name, quantity in sorted(stored.items(), key=lambda item: -item[1]):
            left = self._store_goods(good_name, quantity) if quantity > 0 else 0
            if left > 0:
                left = self._store_goods(good_name, left, filtered=False)
            while left > 0:
                put = min(left, SLOT_SIZE)
                self.starting_slots.append({"good": good_name, "qty": put})
                left -= put

    def take_loan(self, original_amount: float, daily_principal: float,
                  daily_interest: float, settlement_principal: float,
                  duration_days: int, start_date: str) -> None:
        """Record a new loan and credit the principal to the player's cash.

        Each day the player pays daily_principal (principal repayment) plus
        daily_interest (interest cost). At maturity, settlement_principal covers
        whatever principal was not yet repaid through daily installments.

        Args:
            original_amount: Total principal borrowed.
            daily_principal: Principal amount repaid each day.
            daily_interest: Fixed interest charged each day.
            settlement_principal: Remaining principal paid at maturity.
            duration_days: Term length in days.
            start_date: Display date string.
        """
        self.stats.loans_taken += 1
        self.money += original_amount
        self.active_loans.append({
            "original_amount": original_amount,
            "remaining_principal": original_amount,
            "daily_principal": daily_principal,
            "daily_interest": daily_interest,
            "settlement_principal": settlement_principal,
            "duration_days": duration_days,
            "days_elapsed": 0,
            "start_date": start_date,
        })

    def repay_loan(self, loan_index: int, game_state: Any) -> bool:
        """Repay the remaining principal of a loan early.

        Args:
            loan_index: Index into self.active_loans.
            game_state: Used to show a warning if funds are insufficient.

        Returns:
            bool: True if repayment succeeded, False if insufficient funds.
        """
        if loan_index < 0 or loan_index >= len(self.active_loans):
            return False
        loan = self.active_loans[loan_index]
        remaining = loan.get("remaining_principal", loan.get("amount", 0.0))
        if self.money < remaining:
            game_state.show_hint("Not enough money to repay loan.")
            return False
        self.money -= remaining
        self.active_loans.pop(loan_index)
        on_money_spent(game_state, remaining)
        game_state.log_event("LOAN", f"Loan repaid early: {remaining:.0f}g remaining principal")
        return True

    def get_expense_breakdown(self, period_days: Optional[int] = None) -> Dict[str, Any]:
        """Get a full expense breakdown for a given time period.
        
        Returns totals for three top-level categories:
          - Cost of Living (with subcategories Base Cost, Food, Inn Rooms)
          - Trading Expenses (with subcategories Transaction Cost, Good Cost)
          - Licenses (with subcategory Trading Licenses)
          - Donations (with subcategories from self.donations)
        
        Args:
            period_days: Number of days to look back. None for all time.
            
        Returns:
            Dict with total expenses and per-category breakdowns.
        """
        if period_days is not None:
            num_history_days = period_days - 1
            if num_history_days > 0:
                total_exp = sum(self.expenditure_history[-num_history_days:]) + self.expenditures
                total_transaction = sum(self.transaction_expenditure_history[-num_history_days:]) + self.transaction_expenditures
                total_col = sum(self.cost_of_living_expenditure_history[-num_history_days:]) + self.cost_of_living_expenditures
                total_donation = sum(self.donation_expenditure_history[-num_history_days:]) + self.donation_expenditures
                total_license = sum(self.license_expenditure_history[-num_history_days:]) + self.license_expenditures
                total_loan = sum(self.loan_expenditure_history[-num_history_days:]) + self.loan_expenditures
                total_overdraft = sum(self.overdraft_expenditure_history[-num_history_days:]) + self.overdraft_expenditures
                total_misc = sum(self.miscellaneous_expenditure_history[-num_history_days:]) + self.miscellaneous_expenditures
                total_property = sum(self.property_expenditure_history[-num_history_days:]) + self.property_expenditures
                total_land = sum(self.land_expenditure_history[-num_history_days:]) + self.land_expenditures
                total_cheat = sum(self.cheat_expenditure_history[-num_history_days:]) + self.cheat_expenditures
                by_donation_cat = {}
                for category, history in self.donation_history.items():
                    by_donation_cat[category] = sum(history[-num_history_days:]) + self.donations.get(category, 0)
                by_col_cat = {category: sum(history[-num_history_days:]) + self.cost_of_living.get(category, 0)
                              for category, history in self.cost_of_living_history.items()}
            else:
                total_exp = self.expenditures
                total_transaction = self.transaction_expenditures
                total_col = self.cost_of_living_expenditures
                total_donation = self.donation_expenditures
                total_license = self.license_expenditures
                total_loan = self.loan_expenditures
                total_overdraft = self.overdraft_expenditures
                total_misc = self.miscellaneous_expenditures
                total_property = self.property_expenditures
                total_land = self.land_expenditures
                total_cheat = self.cheat_expenditures
                by_donation_cat = dict(self.donations)
                by_col_cat = dict(self.cost_of_living)
        else:
            total_exp = sum(self.expenditure_history) + self.expenditures
            total_transaction = sum(self.transaction_expenditure_history) + self.transaction_expenditures
            total_col = sum(self.cost_of_living_expenditure_history) + self.cost_of_living_expenditures
            total_donation = sum(self.donation_expenditure_history) + self.donation_expenditures
            total_license = sum(self.license_expenditure_history) + self.license_expenditures
            total_loan = sum(self.loan_expenditure_history) + self.loan_expenditures
            total_overdraft = sum(self.overdraft_expenditure_history) + self.overdraft_expenditures
            total_misc = sum(self.miscellaneous_expenditure_history) + self.miscellaneous_expenditures
            total_property = sum(self.property_expenditure_history) + self.property_expenditures
            total_land = sum(self.land_expenditure_history) + self.land_expenditures
            total_cheat = sum(self.cheat_expenditure_history) + self.cheat_expenditures
            by_donation_cat = {}
            for category, history in self.donation_history.items():
                by_donation_cat[category] = sum(history) + self.donations.get(category, 0)
            by_col_cat = {category: sum(history) + self.cost_of_living.get(category, 0)
                          for category, history in self.cost_of_living_history.items()}

        # Good cost = trading expenditures minus transaction fees and other known categories
        total_good_cost = (total_exp - total_transaction - total_col - total_donation
                           - total_license - total_loan - total_overdraft - total_misc
                           - total_property - total_cheat)

        return {
            "total": total_exp,
            "cost_of_living": {
                "total": total_col,
                # The base cost is what the other subcategories leave of the total
                BASE_COST_CATEGORY: total_col - sum(by_col_cat.values()),
                FOOD_CATEGORY: by_col_cat.get(FOOD_CATEGORY, 0.0),
                INN_ROOM_CATEGORY: by_col_cat.get(INN_ROOM_CATEGORY, 0.0),
                **{k: v for k, v in by_col_cat.items() if k not in (FOOD_CATEGORY, INN_ROOM_CATEGORY)},
            },
            "trading_expenses": {
                "total": total_transaction + total_good_cost,
                "Transaction Cost": total_transaction,
                "Good Cost": total_good_cost,
            },
            "licenses": {
                "total": total_license,
                "Trading Licenses": total_license,
            },
            "donations": {
                "total": total_donation,
                **by_donation_cat,
            },
            "loans": {
                "total": total_loan,
                "Loan Interest": total_loan,
            },
            "overdraft": {
                "total": total_overdraft,
                "Overdraft Penalty": total_overdraft,
            },
            "miscellaneous": {
                "total": total_misc,
                "Well Coins": total_misc,
            },
            "property": {
                "total": total_property,
                "Buildings": total_property - total_land,
                "Land": total_land,
            },
            "cheating": {
                "total": total_cheat,
                CHEAT_CATEGORY: total_cheat,
            },
        }

    def get_income_breakdown(self, period_days: Optional[int] = None) -> Dict[str, Any]:
        """Get a full income breakdown for a given time period.

        Income currently derives from selling goods and from minigame labor
        (e.g. woodhacking). Additional categories (e.g. property rent, contract
        revenue) can be added here when implemented.

        Args:
            period_days: Number of days to look back. None for all time.

        Returns:
            Dict with total income and per-category breakdowns.
        """
        if period_days is not None:
            num_history_days = period_days - 1
            if num_history_days > 0:
                total_inc = sum(self.income_history[-num_history_days:]) + self.income
                total_cheat = sum(self.cheat_income_history[-num_history_days:]) + self.cheat_income
                by_labor_cat = {}
                for category, history in self.labor_income_history.items():
                    by_labor_cat[category] = sum(history[-num_history_days:]) + self.labor_income.get(category, 0)
            else:
                total_inc = self.income
                total_cheat = self.cheat_income
                by_labor_cat = dict(self.labor_income)
        else:
            total_inc = sum(self.income_history) + self.income
            total_cheat = sum(self.cheat_income_history) + self.cheat_income
            by_labor_cat = {}
            for category, history in self.labor_income_history.items():
                by_labor_cat[category] = sum(history) + self.labor_income.get(category, 0)

        total_labor = sum(by_labor_cat.values())
        # Everything else currently derives from selling goods.
        total_sold_goods = total_inc - total_labor - total_cheat

        return {
            "total": total_inc,
            "labor_income": {
                "total": total_labor,
                **by_labor_cat,
            },
            "sold_goods": {
                "total": total_sold_goods,
                "Market": total_sold_goods,
            },
            "cheating": {
                "total": total_cheat,
                CHEAT_CATEGORY: total_cheat,
            },
            # Future categories — uncomment and implement when ready:
            # "property_income": {"total": 0.0, "Rent": 0.0},
            # "contracts": {"total": 0.0, "Contract Revenue": 0.0},
        }

    def get_donation_stats(self, period_days: Optional[int] = None) -> Dict[str, Any]:
        """Get donation statistics for a given time period.
        
        Args:
            period_days: Number of days to look back. None for all time.
            
        Returns:
            Dict with total donations, breakdown by category, and history.
        """
        if period_days is not None:
            num_history_days = period_days - 1
            if num_history_days > 0:
                total = sum(self.donation_expenditure_history[-num_history_days:]) + self.donation_expenditures
                by_category = {}
                for category, history in self.donation_history.items():
                    by_category[category] = sum(history[-num_history_days:]) + self.donations.get(category, 0)
            else:
                total = self.donation_expenditures
                by_category = dict(self.donations)
        else:
            total = sum(self.donation_expenditure_history) + self.donation_expenditures
            by_category = {}
            for category, history in self.donation_history.items():
                by_category[category] = sum(history) + self.donations.get(category, 0)
        
        return {
            "total": total,
            "by_category": by_category,
        }
