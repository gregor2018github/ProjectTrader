import datetime
import math
import pygame
from collections import namedtuple
from typing import Dict, List, Optional, Any, Set, Tuple, TYPE_CHECKING
from .ui.helper_modules.warning_message import WarningMessage
from .sim import calendar as game_calendar
from .config.constants import (
    DEFAULT_QUICKTRADE_SLOTS,
    QUICK_TRADE_LOT_VALUE,
    QUICK_TRADE_STEPS,
    START_DATE, 
    START_TIME,
    TIME_STEP_LEVEL_1, 
    TIME_STEP_LEVEL_2, 
    TIME_STEP_LEVEL_3, 
    TIME_STEP_LEVEL_4, 
    TIME_STEP_LEVEL_5,
)

if TYPE_CHECKING:
    from .game import Game
    from .ui.helper_modules.dropdown import Dropdown
    from .ui.helper_modules.info_window import InfoWindow
    from .ui.layout_modules.depot_view_detail import DepotViewDetail
    from .models.map import GameMap
    from .models.institutions.market import Market

# Named tuple for tracking which time units have changed in a tick
# (price_tick every PRICE_TICK_MINUTES; day, season and year by the game calendar,
# src/models/game_calendar.py; a season is also a week)
TimeChanges = namedtuple('TimeChanges', ['minute', 'price_tick', 'hour', 'day', 'season', 'year'])


def quick_trade_quantity(outside_price: float) -> str:
    """A good's starting quick-trade quantity: about QUICK_TRADE_LOT_VALUE worth at its outside price,
    the nearest of QUICK_TRADE_STEPS by ratio (so 7.5 units become 8, 0.6 become 1)."""
    units = QUICK_TRADE_LOT_VALUE / outside_price if outside_price > 0 else QUICK_TRADE_STEPS[0]
    return str(min(QUICK_TRADE_STEPS, key=lambda step: abs(math.log(step / units))))

class GameState:
    """Central repository for game session data and transient UI states.
    
    Attributes:
        screen: The main pygame display surface.
        date: Current simulation date and time.
        time_level: Simulation speed level (1-5).
        tick_counter: Number of game engine ticks elapsed.
        chart_state: Boolean indicating if the price chart is visible.
        info_state: Boolean for info panel visibility.
        depot_state: Boolean for depot panel visibility.
        mouse_clicked_on: Key of the UI element currently being clicked.
        input_fields: Dictionary of text content for various input fields.
        image_boxes: List of clickable areas for images (deprecated/placeholder).
        message: Current status message text.
        message_timer: Ticks remaining for the current message.
        active_dropdown: Reference to the currently open Dropdown.
        dropdowns: Dictionary mapping dropdown keys to Dropdown instances.
        info_window: Currently active InfoWindow modal.
        warning: Currently active WarningMessage pop-up.
        cursor_visible: Blink state of the text cursor.
        cursor_timer: Ticks elapsed since last cursor toggle.
        cursor_blink_rate: Ticks between cursor blink toggles.
        cursor_position: Index within active input field text.
        input_text_selected: Whether the active input field's text is fully selected.
        last_input_click: Field name and tick time of the last input field click.
        available_goods: List of all valid commodity names.
        money_effect_timer: Duration of money change highlight.
        money_effect_color: Color of money change highlight.
        button_click_effects: Active click animation timers.
        detail_panel: Reference to the DepotViewDetail panel.
    """

    def __init__(self) -> None:
        """Initialize the game state with default values."""
        self.screen: Optional[pygame.Surface] = None  # Will be set by Game class
        self.game: Optional['Game'] = None # Will be set by Game class
        self.font: Optional[pygame.font.Font] = None # Will be set by Game class
        
        # Parse start date and time from constants
        start_date_parts = START_DATE.split(".")
        start_time_parts = START_TIME.split(":")
        day, month, year = int(start_date_parts[0]), int(start_date_parts[1]), int(start_date_parts[2])
        hour, minute = int(start_time_parts[0]), int(start_time_parts[1])
        
        self.date: datetime.datetime = datetime.datetime(year, month, day, hour, minute, 0)
        self.time_level: int = 3
        self.previous_time_level: int = 3  # Stores the speed before pausing
        self.tick_counter: int = 0
        self.chart_state: bool = True
        self.info_state: bool = False
        self.depot_state: bool = False
        self.left_side_mode: str = "map"
        self.left_side_prev_mode: str = "map"
        self.right_side_mode: str = "map"
        self.right_side_prev_mode: str = "map"
        
        self.map_view_mode: Optional[str] = None  # Deprecated
        self.market_view_mode: Optional[str] = None  # Deprecated
        self.depot_view_mode: Optional[str] = None  # Deprecated
        self.mouse_clicked_on: str = "none"
        
        # Remembered quantity per good for quick trading (persisted across sessions); the game fills
        # in each good's quick_trade_quantity() (Game.__init__), kept as the defaults for older saves
        self.good_quantities: Dict[str, str] = {}
        self.default_good_quantities: Dict[str, str] = {}

        # The trade desk's cards (ui/layout_modules/trade_desk.py), one per charted good: its good and quantity.
        # These are derived from chart_selection_order + good_quantities via sync_quicktrade_fields()
        self.input_fields: Dict[str, str] = {
            'good_one': "Wood",
            'good_two': "Stone",
            'good_three': "",
            'quantity_one': "6",
            'quantity_two': "6",
            'quantity_three': ""
        }
        
        self.top_bar_goods_offset: int = 0  # First goods column shown in the top bar
        self.chart_goods_offset: int = 0    # First good shown in the market chart's selection bar
        self.market_area: Optional[str] = None  # The market square the player is in, if any
        self.market_area_goods: Set[str] = set()  # Goods with a booth on the player's market square
        # The goods each market square puts in the chart and on the trade desk when the player comes to it
        self.quicktrade_slots: Dict[str, List[str]] = {
            area: list(slots) for area, slots in DEFAULT_QUICKTRADE_SLOTS.items()
        }
        # The trade desk's hitboxes, filed anew each frame it is drawn: its buttons by "<part>_<section>",
        # its cards' rects with their section, and the most each card could buy and sell
        self.trade_buttons: Dict[str, pygame.Rect] = {}
        self.trade_cards: List[Tuple[pygame.Rect, str]] = []
        self.trade_limits: Dict[str, Tuple[int, int]] = {}

        self.image_boxes: List[Any] = []
        self.message: Optional[str] = None
        self.message_timer: int = 0
        
        self.active_dropdown: Optional['Dropdown'] = None  # Stores the currently open dropdown
        self.dropdowns: Dict[str, Any] = {}  # Stores all dropdown instances
        self.info_window: Optional['InfoWindow'] = None  # For modal dialogs like quit confirmation
        #: Building on the player's chicken farm, while it is open (ui/helper_modules/farm_build_mode.py)
        self.farm_build: Optional[Any] = None
        #: The tool the player has in hand (the building hammer, ui/helper_modules/building_hammer.py), or None; not saved
        self.tool: Optional[str] = None
        self.dialogue: Optional[Any] = None  # A story dialogue with a portrait (ui/helper_modules/dialogue.py), e.g. the intro's
        self.warning: Optional[WarningMessage] = None      # For warning messages
        #: A quiet line at the bottom of the map (ui/map_hint.py), for the small answers of working on the map
        self.hint: Optional[Any] = None
        #: Where the map was drawn this frame (draw_map_view), for the hint; None while it is hidden
        self.map_view_rect: Optional[pygame.Rect] = None
        self.cursor_visible: bool = True
        self.cursor_timer: int = 0
        self.cursor_blink_rate: int = 30
        self.cursor_position: int = 0
        self.input_text_selected: bool = False  # Whole text of the active input field is selected (double click)
        self.last_input_click: tuple = ("none", 0)  # (field name, ticks) for double click detection
        self.current_day: int = 1
        
        # All goods, in goods.json's order (set by Game.__init__); the licences by name (data.LicenseDef)
        self.available_goods: List[str] = []
        self.licenses: Dict[str, Any] = {}
        # Goods the player keeps in the top bar whether or not they hold any (right-click in the market view)
        self.pinned_goods: List[str] = []
        self.contract_acquisition: Optional[Any] = None
        self.minigame: Optional[Any] = None  # Active minigame overlay (e.g. woodhacking)
        
        # Initialize the time trackers from the start date
        self.sync_time_trackers()
        
        self.depot_time_frame: str = "Daily"
        self.depot_time_frames: List[str] = list(game_calendar.PERIOD_DAYS)
        
        # Money glow effect and button click animations
        self.money_effect_timer: int = 0
        self.money_effect_color: Optional[Tuple[int, int, int]] = None
        self.button_click_effects: Dict[str, int] = {}
        
        self.detail_panel: Optional['DepotViewDetail'] = None
        self.small_font: Optional[pygame.font.Font] = None # Will be set by Game class
        self.playtime_seconds: float = 0.0
        self.depot_scroll_offset: int = 0
        self.depot_plus_rects: Dict[str, pygame.Rect] = {}    # the accounts' rows whose details open
        self.depot_buttons: Dict[str, pygame.Rect] = {}       # "frame:" + a time frame's name
        self.depot_scroll_rect: Optional[pygame.Rect] = None  # where the wheel scrolls the accounts
        
        # State for the depot chart view
        self.depot_active_chart: str = "Wealth"
        self.depot_chart_range: str = "All"           # how far back the depot's charts look (depot_chart_data.RANGES)
        self.depot_chart_hidden: Dict[str, Set[str]] = {}   # per chart, the series switched off in its legend
        self.depot_chart_buttons: Dict[str, pygame.Rect] = {}   # "chart:", "range:" or "series:" + name
        self.chart_selection_order: List[str] = []  # Tracks order in which goods were added to chart (max 3)
        self.active_house_menu = None
        # Hover glow on the map: the hovered House or Figurine, and the one fading out
        self.hover_last_target = None
        self.hover_fade_target = None
        self.hover_fade_duration = 12
        self.hover_fade_timer = 0
        self.menu_fade_window = None
        self.menu_fade_timer = 0
        self.menu_fade_duration = 20
        self.coin_popups: list = []
        self.event_log: List[Dict] = []

    @property
    def is_map_visible(self) -> bool:
        """Check if the map is currently being displayed on either side of the screen."""
        return self.left_side_mode == 'map' or self.right_side_mode == 'map'
        
    def _markets_selling(self, good_name: str) -> List['Market']:
        """The market booths a good is traded at.

        A good without a booth of its own is bought and sold at whichever
        booths there are, so it can be had while any of them is open.
        """
        game_map = getattr(self.game, 'game_map', None)
        if game_map is None:
            return []
        markets = game_map.tmx_map.markets_selling(good_name)
        if not markets:
            from .models.institutions.market import Market
            markets = [house for house in game_map.tmx_map.houses if isinstance(house, Market)]
        return markets

    def is_good_tradable(self, good_name: str) -> bool:
        """Check whether a booth selling this good is open at the current game time.

        A booth is open while one of its traders is at his stall, so each good
        has its own, slightly different hours.
        """
        markets = self._markets_selling(good_name)
        return not markets or any(not market.is_closed_at(self.date) for market in markets)

    def is_good_sold_here(self, good_name: str) -> bool:
        """Whether the market square the player stands in has a booth for this good.

        Away from every market square nothing is ruled out, and so is a good
        without a booth anywhere, which is traded at every market.
        """
        player = getattr(self.game, 'player', None)
        if player is None or not getattr(player, 'market_area', None):
            return True
        game_map = getattr(self.game, 'game_map', None)
        if game_map is not None and not game_map.tmx_map.markets_selling(good_name):
            return True
        return good_name in self.market_area_goods

    def not_sold_here_message(self, good_name: str) -> str:
        """Message shown when the player tries to trade a good this market square has no booth for."""
        return f"{good_name} is not traded at this market."

    def good_closed_message(self, good_name: str) -> str:
        """Message shown when the player tries to trade a good whose booths are all shut."""
        names = [market.name for market in self._markets_selling(good_name) if market.name]
        booth = " and the ".join(names) if names else "market"
        verb, their = ("are", "Their") if len(names) > 1 else ("is", "Its")
        return (f"The {booth} {verb} closed. {their} traders have gone home for the night "
                f"and will be back in the morning.")

    def sync_time_trackers(self) -> None:
        """Take the current date as already seen, so no day, season or year begins on the next update."""
        self.last_minute = self.date.minute
        self.last_price_tick = self.price_tick_number()
        self.last_hour = self.date.hour
        self.last_day = game_calendar.day_number(self.date)
        self.last_season = game_calendar.season_number(self.date)
        self.last_year = game_calendar.year_of(self.date)

    def price_tick_number(self) -> int:
        """How many PRICE_TICK_MINUTES have passed since the calendar's first day, for telling when prices move."""
        return game_calendar.price_tick_number(self.date)

    def update_time(self) -> None:
        """Advance the game simulation time based on current speed level."""
        # Enforce map view time restriction: only paused (1) or normal (3) allowed
        if self.is_map_visible and self.time_level not in [1, 3]:
            # If map is visible, we force invalid speeds to Normal (3)
            self.time_level = 3

        self.tick_counter += 1
        if self.time_level == 1:
                self.date += datetime.timedelta(minutes=TIME_STEP_LEVEL_1)
        elif self.time_level == 2:
                self.date += datetime.timedelta(minutes=TIME_STEP_LEVEL_2)
        elif self.time_level == 3:
                self.date += datetime.timedelta(minutes=TIME_STEP_LEVEL_3)
        elif self.time_level == 4:
                self.date += datetime.timedelta(minutes=TIME_STEP_LEVEL_4)
        elif self.time_level == 5:
            self.date += datetime.timedelta(minutes=TIME_STEP_LEVEL_5)
  
    def goods_sold_here(self) -> List[str]:
        """The goods the player's market square trades, in the usual goods order;
        every good when the player is at no market square."""
        if not self.market_area:
            return list(self.available_goods)
        return [g for g in self.available_goods if self.is_good_sold_here(g)]

    def current_quicktrade_slots(self) -> List[str]:
        """The goods the player's market square shows in the chart; a square
        without any yet gets the first three goods it trades."""
        if not self.market_area:
            return []
        if self.market_area not in self.quicktrade_slots:
            self.quicktrade_slots[self.market_area] = self.goods_sold_here()[:3]
        return self.quicktrade_slots[self.market_area]

    def trade_goods(self) -> List[str]:
        """The goods on the trade desk's cards: those in the chart, in the order they were put there."""
        return list(self.chart_selection_order[:3])

    def remember_market_goods(self) -> None:
        """Keep the charted goods as the ones of the player's market square, which shows them again on coming back."""
        if self.market_area:
            self.quicktrade_slots[self.market_area] = self.trade_goods()

    def set_trade_quantity(self, good_name: str, quantity: int) -> None:
        """Set a good's quantity on its trade card (1 to MAX_QUANTITY), and remember it for the good."""
        from .models.trade_offer import MAX_QUANTITY
        self.good_quantities[good_name] = str(max(1, min(int(quantity), MAX_QUANTITY)))
        self.sync_quicktrade_fields()

    def sync_quicktrade_fields(self) -> None:
        """Rebuild input_fields from the trade desk's goods and good_quantities.

        Fields without a good are cleared.
        """
        slots = self.trade_goods()
        sections = ['one', 'two', 'three']
        for i, section in enumerate(sections):
            if i < len(slots):
                name = slots[i]
                self.input_fields[f'good_{section}'] = name
                self.input_fields[f'quantity_{section}'] = self.good_quantities.get(name, "2")
            else:
                self.input_fields[f'good_{section}'] = ""
                self.input_fields[f'quantity_{section}'] = ""

    def log_event(self, category: str, text: str) -> None:
        """Append a timestamped entry to the persistent event log.

        Args:
            category: One of TRADE, LICENSE, LOAN, DONATION, FINANCE, RANK, COUNCIL, QUEST, CHEAT, SYSTEM.
            text: Human-readable description of the event.
        """
        self.event_log.append({"timestamp": self.date, "category": category, "text": text})
        depot = getattr(self.game, 'depot', None)
        if depot is not None:
            depot.stats.ledger_entries += 1

    def show_warning(self, text: str) -> None:
        """Display a transient warning message on the UI, a box dimming the screen: only for what must not be
        missed (a failed save, a hen dead of neglect); everything else is a ``show_hint``.
        
        Args:
            text: The message content.
        """
        if self.screen and self.font:
            self.warning = WarningMessage(self.screen, text, self.font, self.game)
        
    def show_hint(self, text: str) -> None:
        """Say something quietly at the bottom of the map (ui/map_hint.py): what a click on the map did, or
        why it could not, without dimming the screen or standing in the way. Nothing for an empty text."""
        if not text:
            return
        from .ui.map_hint import MapHint
        window = getattr(self, "info_window", None)
        if self.hint is not None and self.hint.text == text and not self.hint.done:
            self.hint.renew()
            self.hint.window = window
        else:
            self.hint = MapHint(text, window)

    def update(self) -> TimeChanges:
        """Update game state timers and check for time interval changes.
        
        Returns:
            TimeChanges: Named tuple indicating which time units changed.
        """
        self.update_time()
        current_minute = self.date.minute
        current_price_tick = self.price_tick_number()
        current_hour = self.date.hour
        current_day = game_calendar.day_number(self.date)
        current_season = game_calendar.season_number(self.date)
        current_year = game_calendar.year_of(self.date)

        minute_changed = current_minute != self.last_minute
        price_tick_changed = current_price_tick != self.last_price_tick
        hour_changed = current_hour != self.last_hour
        day_changed = current_day != self.last_day
        season_changed = current_season != self.last_season
        year_changed = current_year != self.last_year

        self.last_minute = current_minute
        self.last_price_tick = current_price_tick
        self.last_hour = current_hour
        self.last_day = current_day
        self.last_season = current_season
        self.last_year = current_year
        
        if self.message_timer > 0:
            self.message_timer -= 1
            if self.message_timer == 0:
                self.message = None
        
        # NEW: Update money effect timer and reset color if finished
        if self.money_effect_timer > 0:
            self.money_effect_timer -= 1
            if self.money_effect_timer <= 0:
                self.money_effect_color = None

        # Update cursor blink
        self.cursor_timer += 1
        if self.cursor_timer >= self.cursor_blink_rate:
            self.cursor_timer = 0
            self.cursor_visible = not self.cursor_visible

        # NEW: Update button click effects and remove finished ones
        remove_keys = []
        for key in self.button_click_effects:
            self.button_click_effects[key] -= 1
            if self.button_click_effects[key] <= 0:
                remove_keys.append(key)
        for key in remove_keys:
            del self.button_click_effects[key]
                
        return TimeChanges(minute_changed, price_tick_changed, hour_changed, day_changed, season_changed, year_changed)
