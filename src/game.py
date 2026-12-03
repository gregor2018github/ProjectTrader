import pygame
import os
import math
import random
import datetime
import time
from typing import Dict, List, Optional, Any, Tuple, Union
from .game_state import GameState, quick_trade_quantity
from .handlers.event_handler import EventHandler
from .ui.general_layout.layout import draw_layout, draw_right_bar
from .models.institutions.market import Market
from .ui.layout_modules.chart_view import draw_chart
from .ui.layout_modules.map_view import draw_map_view, draw_map_debug_ui
from .ui.layout_modules.interior_view import draw_interior_view
from .ui.helper_modules.building_entry import Doorways
from .models.interior.interior_sounds import (
    INDOOR_MUFFLE, RAIN_ON_ROOF, HouseSounds, Snoring, bell_volume, hearth_volume,
)
from .models.interior.room_state import RoomStates
from .ui.helper_modules.building_hammer import BuildingHammer
from .ui.helper_modules.felling_axe import FellingAxe
from .ui.helper_modules.water_bucket import WaterBucket
from .models.ground_items import GroundItems
from .models.tree_felling import FelledTrees
from .ui.layout_modules.depot_view_chart import draw_depot_chart
from .ui.layout_modules.ledger_style import draw_depot_sheet
from .ui.layout_modules.town_plan import TownPlan
from .ui import cursor
from .models.good import Good
from .models.chickens import Flock
from .models.player_farm import FARM_INCOME, DepotOwner, FarmOnMap, farm_news
from .sim.farm import Farm, load_config as load_farm_config, summarise_events
from .models.chicken_eggs import EGGS_PER_UNIT, Nest
from .models.chicken_troughs import FEED, WATER, Troughs, trough_title
from .models.depot import Depot
from .models.player_names import clean_name, random_name
from .models.figurines.humans.hair import DEFAULT_HAIR, hair_key
from .models.player import Player
from .models import meal_effects
from .models.merchant_rank import MerchantRank, RankRise
from .models.council import Council, SessionReport, STIPEND_CATEGORY
from .models.map import GameMap
from .models.gate import GATE_VOLUME
from .models.harvest import HARVEST_RAIN_FROM
from .models.institutions.town import Town
from .models.population import PopulationManager
from .sim import DataError, GoodDef, Simulation, load_definitions, load_scenario
from .sim.systems.population import class_shares
from .sim.rng import new_seed
from .sim.events import SimEvent
from .config import colors
from .models.ambience import AMBIENCE_FIRST_CHANNEL, Ambience
from .models.lightning import Lightning
from .models.coughs import Coughs
from .models.drowsiness import Drowsiness, player_penalty
from .models.owls import Owls
from .models.dogs import Dogs
from .ui.view_transition import ViewTransition
from .models.weather import Weather
from .models.intro import Intro, SCENES, find_shop_spot
from .models.rest import Tiredness
from .models.lost_sheep import LEASH_SLOWDOWN, SAY_HOME_DAY, SAY_HOME_NIGHT, LostSheep
from .models.lost_sheep_map import HOME_NOW, LostSheepOnMap
from .ui.helper_modules.address_note import AddressNote
from .models.sound_gain import SOUND_GAIN, amplified
from .config.constants import STROLL_RAIN_FROM
from .config.colors import *
from .ui.layout_modules.depot_view import draw_depot_view
from .ui.helper_modules.menu import Menu
from .ui.helper_modules.time_control import TimeControl
from .ui.helper_modules.sound_control import SoundControl  # Add import for SoundControl
from .ui.helper_modules.contract_acquisition import ContractView
from .ui.helper_modules.info_window import InfoWindow
from .ui.helper_modules.rank_up_window import RankUpWindow
from .ui.helper_modules.session_window import SessionWindow
from .ui.helper_modules.save_indicator import SaveIndicator
from .ui.helper_modules.figurine_click_menu import iter_figurines, release_ended_conversations
from .config.constants import PICTURES_PATH, FONTS_PATH, MAX_RECULCULATIONS_PER_SEC, SCREEN_WIDTH, SCREEN_HEIGHT, SIDEBAR_WIDTH, MODULE_WIDTH
from .config.constants import INITIAL_DAILY_COST_OF_LIVING, TOP_BAR_DEFAULT_PINS, STARTING_MONEY, MARKET_FEE_RATE, INITIAL_STORAGE_CAPACITY, CHURCH_BELL_VOLUME, SHEEP_VOLUME, SHEEP_SOUND_MAX_DISTANCE, CHICKEN_VOLUME, CHICKEN_SOUND_MAX_DISTANCE, DOOR_VOLUME, DOOR_SOUND_MAX_DISTANCE, MARKET_PRESIMULATION_DAYS, OVERDRAFT_DAILY_RATE
from .config import settings_store
from .persistence.save_manager import (
    AUTOSAVE_NAME, AUTOSAVE_SLOT, apply_save_data, save_game, take_save_error, thumbnail_path,
)

HOME_TOWN_SCENARIO = "home_town"   # assets/data/scenarios/<name>.json: the workshops a new game starts with
GAME_FADE_IN_SECONDS = 0.9   # the loading screen fading away over the first frames
MIXER_FREE_CHANNELS = 16     # channels for one-off sounds (voices, doors, coins), besides the reserved ones


#: How long the bell rings when the player pulls its rope, and how long it takes to die away (ms)
BELL_PULL_S = 9.0
BELL_PULL_FADE_MS = 2500

class Game:
    """The central class that manages the main game loop, initialization, and resource loading.

    This class orchestrates components like GameState, EventHandler, Depot, and UI elements
    to provide the Merchant's Rise game experience.
    """

    def __init__(self, save_data: Optional[Dict[str, Any]] = None,
                 screen: Optional[pygame.Surface] = None, player_name: str = "",
                 hair: Optional[str] = DEFAULT_HAIR) -> None:
        """Initialize the game engine, UI, assets, and game objects.

        Args:
            save_data: Optional save dict from save_manager.load_game(). When provided,
                       the live game objects are overwritten with the saved state after
                       normal initialization completes.
            screen: Optional pre-created display surface. When provided the display
                    mode is not changed.
            player_name: The name chosen in the main menu for a new game; a random one
                         if empty (a save brings its own).
            hair: The hair colour chosen with the name (``figurines/humans/hair.py``);
                  a save brings its own.
        """
        self.init_pygame()

        # Use the provided surface or create the display for the first time.
        self.screen: pygame.Surface = screen if screen is not None else pygame.display.set_mode(
            (SCREEN_WIDTH + SIDEBAR_WIDTH, SCREEN_HEIGHT)
        )
        
        # Initialize basic components
        self.state: GameState = GameState()
        self.state.screen = self.screen  # Set screen reference in GameState
        self.state.game = self  # Add reference to self (Game instance)
        self.event_handler: EventHandler = EventHandler()
        self.clock: pygame.time.Clock = pygame.time.Clock()
        
        # Window caption and icon are set by run(), on the main thread
        self.icon: pygame.Surface = pygame.image.load(os.path.join(PICTURES_PATH, 'Icon.png'))
        self._fade_cover: Optional[pygame.Surface] = None   # see fade_in_from()
        self._fade_start: Optional[float] = None

        # Initialize font
        self.font: pygame.font.Font = pygame.font.Font(os.path.join(FONTS_PATH, "RomanAntique.ttf"), 24)
        self.small_font: pygame.font.Font = pygame.font.Font(os.path.join(FONTS_PATH, "RomanAntique.ttf"), 19)
        self.pause_font: pygame.font.Font = pygame.font.Font(os.path.join(FONTS_PATH, "RomanAntique.ttf"), 52)
        self.state.font = self.font  # Set font reference in GameState
        self.state.small_font = self.small_font  # Set small font reference in GameState
        self.chart_border: Tuple[int, int] = (50, self.screen.get_size()[1]-150)

        # The economy (src/sim/): goods, needs, recipes and building types from
        # assets/data/, on a fresh seed (shown on the weather debug page, so a bug
        # report can name it). It is run ahead once the town is founded, below.
        definitions = load_definitions([name for name, _ in class_shares()])
        self.sim: Simulation = Simulation(definitions, now=self.state.date, seed=new_seed())
        self.goods: List[Good] = self._initialize_goods(definitions.goods)
        self.state.chart_selection_order = [g.name for g in self.goods if g.show_in_charts]

        # Clear sky, cloud and rain, going on with the game's clock
        self.weather: Weather = Weather(partway=True)

        # Initialize depot
        # Every list of goods comes from goods.json: the depot's accounts, the licences
        # (a guild's, covering its chain), the booths' extra goods, the quick-trade quantities
        names = [d.name for d in definitions.goods]
        licenses = definitions.licenses()
        self.state.available_goods = names
        self.state.licenses = licenses
        self.state.default_good_quantities = {d.name: quick_trade_quantity(d.outside_price) for d in definitions.goods}
        self.state.good_quantities = dict(self.state.default_good_quantities)
        self.state.pinned_goods = names[:TOP_BAR_DEFAULT_PINS]
        Market.SOLD_AT = {}
        for d in definitions.goods:
            for market_name in d.sold_at:
                Market.SOLD_AT.setdefault(market_name, []).append(d.name)
        self.depot: Depot = Depot(money=STARTING_MONEY, fee_rate=MARKET_FEE_RATE,
                                  storage_capacity=INITIAL_STORAGE_CAPACITY, goods=names)
        self.depot.license_of = {d.name: d.license_name for d in definitions.goods}
        self.depot.init_starting_licenses(self.state.date, [(l.name, l.starting_seasons) for l in licenses.values()
                                                            if l.starting_seasons > 0])

        # Initialize player
        self.player: Player = Player(name=clean_name(player_name) or random_name(), cost_of_living=INITIAL_DAILY_COST_OF_LIVING)
        # A save's hair is known now, so the map's figure is loaded once in its colour
        self.player.hair = hair_key(save_data.get("player", {}).get("hair") if save_data else hair)
        # The player tires with the hours up and rests it off at the uncle's shop (models/rest.py)
        self.tiredness: Tiredness = Tiredness(self.player, self.state.date)
        self.merchant_rank: MerchantRank = MerchantRank(self.depot, self.player, self.goods)
        # The town council: its offices, the notables who hold them, the player's way in (models/council.py)
        self.council: Council = Council(self.depot, self.player, self.merchant_rank, self.goods, seed=self.sim.seed)
        self.council.on_log = lambda text: self.state.log_event("COUNCIL", text)

        # Initialize game map (for the 2D map view)
        # Map viewport is the left half of the screen minus borders
        map_view_width = SCREEN_WIDTH // 2 - 10
        map_view_height = SCREEN_HEIGHT - 130  # Account for top and bottom bars
        self.game_map: GameMap = GameMap(map_view_width, map_view_height, hair=self.player.hair)
        # The crops on the fields, as far grown as the season has them
        self.game_map.tmx_map.update_crops(self.state.date)
        # The paper plan of the town shown in the "building" view
        self.town_plan: TownPlan = TownPlan(self.game_map)
        self.town_plan.prepare()   # now, behind the loading screen, not when first opened
        self.game_map.puddles.set_trodden(self.town_plan.trodden_tiles())   # puddles gather on roads and paving
        self.game_map.wet_ground.set_ground(self.town_plan.ground_masks(self.game_map.wet_ground.size))
        self.game_map.snow_cover.set_ground(self.town_plan.ground_masks(self.game_map.snow_cover.size))

        # The town's people live in the simulation; the town hall and the charts show them
        self.town: Optional[Town] = None
        for house in self.game_map.tmx_map.houses:
            if isinstance(house, Town):
                town_spec = house.initialize_population(self.game_map.tmx_map.houses)
                self.town = house
        if self.town is not None:
            self.sim.found_town(town_spec)
            self.town.attach(self.sim)
        # The town's workshops and who owns them (assets/data/scenarios/home_town.json)
        self.sim.establish(load_scenario(HOME_TOWN_SCENARIO, [b.type for b in definitions.buildings]))
        # The economy runs ahead, so the charts open with a history and the town on its feet
        self.sim.presimulate(MARKET_PRESIMULATION_DAYS)

        self.population_manager: Optional[PopulationManager] = (
            PopulationManager(self.sim, self.town) if self.town else None
        )
        
        # Initial check for area
        self._update_player_market_area()

        # A new game starts on the docks with the story, and the player goes to find
        # Uncle Gared's shop (models/intro.py); a save says how far they got
        self.intro: Intro = Intro(shop_spot=find_shop_spot(self.game_map.tmx_map.doors))
        # Its address, folded at the top of the map until clicked (address_note.py)
        self.address_note: AddressNote = AddressNote(on_sound=self.play_sound)
        # The shepherdess's black sheep, Flip, who runs off if the fold's gate is left open
        # (models/lost_sheep.py), and the quest's figures and places on the map (lost_sheep_map.py)
        self.lost_sheep: LostSheep = LostSheep()
        self.lost_sheep_map: LostSheepOnMap = LostSheepOnMap(self.lost_sheep, self.game_map.tmx_map)
        # Going into buildings by their doors and out again (ui/helper_modules/building_entry.py)
        self.doorways: Doorways = Doorways(self.game_map.tmx_map.houses)
        # What the player changed in the rooms: shutters shut, a fire put out (models/interior/room_state.py)
        self.rooms: RoomStates = RoomStates()
        # The pen's chickens: a new game's flock drawn from its seed (models/chickens.py), a save's loaded
        self.flock: Flock = Flock.new(self.sim.seed, self.state.date)
        self.game_map.tmx_map.dress_chickens(self.flock.hens, self.state.date)
        # What is in the pen's troughs, water or grain, and how full (models/chicken_troughs.py): empty at first
        self.troughs: Troughs = Troughs(trough.name for trough in self.game_map.tmx_map.troughs)
        self.show_troughs()
        # ...which the pen's keeper fills when they run dry (npcs/pen_keeper.py)
        if self.game_map.tmx_map.pen_keeper is not None:
            self.game_map.tmx_map.pen_keeper.look_after(self.troughs, self.show_troughs)
        # The hens lay into the coop's nesting box, and the keeper fetches the eggs once a day and sells
        # them at market (models/chicken_eggs.py): an empty nest at first
        self.nest: Nest = Nest()
        if self.game_map.tmx_map.pen_keeper is not None:
            self.game_map.tmx_map.pen_keeper.fetch_eggs(None, self.nest, self._sell_keepers_eggs)
        # The player's own chicken farm west of town (src/sim/farm/), none of it theirs yet; the map shows
        # what they build and keep there (models/player_farm.py). Edric's pen above is not touched by it.
        self.farm: Farm = Farm(load_farm_config(), self.sim.seed, self.state.date)
        self.farm_owner: DepotOwner = DepotOwner(self)
        #: The map asks for the farm by this, for the eggs lying in its pens (ui/layout_modules/farm_eggs_view.py)
        self.game_map.farm_source = lambda: self.farm
        #: The trees the player has cut down on their land, off the map (models/tree_felling.py); saved
        self.felled_trees = FelledTrees()
        #: Goods lying on the map's ground to be picked up, a felled tree's wood (models/ground_items.py); saved.
        #: The map holds it too, for drawing and clicking (ui/layout_modules/ground_items_view.py)
        self.ground_items = GroundItems()
        self.game_map.ground_items = self.ground_items
        self.farm_map: FarmOnMap = FarmOnMap(self.farm, self.game_map.tmx_map, puddles=self.game_map.puddles)
        #: The building hammer at work on the farm's plans (ui/helper_modules/building_hammer.py)
        self.building_hammer = BuildingHammer()
        #: The felling axe at work on the trees of the player's land (ui/helper_modules/felling_axe.py)
        self.felling_axe = FellingAxe()
        #: The bucket carrying water from the wells to the troughs, or onto the ground (ui/helper_modules/water_bucket.py)
        self.water_bucket = WaterBucket()
        self.farm_map.sync(self.state.date)

        # Queue of notices (license expiry, rank changes) to be shown as info dialogs one at a time
        self._pending_notices: List[Union[str, RankRise, SessionReport]] = []

        # Autosave — settings can only change in the main menu, so read them once
        self.autosave_enabled: bool = bool(settings_store.get("autosave_enabled"))
        self.autosave_interval: float = 60.0 * float(settings_store.get("autosave_minutes"))
        self._autosave_elapsed: float = 0.0
        # 0 lets the frame rate run free
        self.fps_limit: int = int(settings_store.get("fps_limit"))
        self.save_indicator: SaveIndicator = SaveIndicator(self.small_font)

        # Load images
        self.images: Dict[str, Any] = self._load_images()
        
        # Load sounds
        self.sounds: Dict[str, pygame.mixer.Sound] = self._load_sounds()
        
        # Initialize footstep sounds for map player
        footstep_keys = ['Map_foot_steps_1', 'Map_foot_steps_2', 'Map_foot_steps_3', 'Map_foot_steps_4']
        footstep_sounds = [self.sounds[k] for k in footstep_keys if k in self.sounds]
        self.game_map.map_player.set_footstep_sounds(footstep_sounds)
        
        # Load music
        self.music_paths: Dict[str, str] = self._load_music()
        
        self.church_bell_channel: Optional[pygame.mixer.Channel] = None
        self.church_bell_sound: Optional[pygame.mixer.Sound] = None
        self.church_bell_audible: bool = False  # True once the bell has been heard
        self.church_bell_pulled_until: int = 0  # ticks when the player's pull of the rope dies away (0: none)
        self.sheep_sounds: list = [s for k, s in self.sounds.items() if k.lower().startswith('sheep_')]
        self.chicken_sounds: dict = {
            kind: [s for k, s in self.sounds.items() if k.lower().startswith(f'chicken_{kind}')]
            for kind in ('cluck', 'alarm')}
        self.door_sounds: list = [s for k, s in self.sounds.items() if k.lower().startswith('door_')]
        # The map's ambient loops (mill, birds in the woods), on channels 1 and on, see init_pygame()
        self.ambience: Ambience = Ambience(self.sounds, AMBIENCE_FIRST_CHANNEL, self.game_map.tmx_map)
        # The small sounds of a house the player is in (models/interior/interior_sounds.py)
        self.house_sounds: HouseSounds = HouseSounds(self.sounds)
        # Snoring behind an inn's door by night (the Grey Griffin's common room)
        self.snoring: Snoring = Snoring(self.sounds)
        # A thunderstorm's flashes and thunder (models/lightning.py), drawn by map_view
        self.lightning: Lightning = Lightning(self.sounds)
        # Now and then someone out in town near the player coughs (models/coughs.py)
        self.coughs: Coughs = Coughs(self.sounds)
        # Worn out, the player's eyes now and then fall shut (models/drowsiness.py), drawn by map_view
        self.drowsiness: Drowsiness = Drowsiness()
        # Owls calling in the woods at night (models/owls.py)
        self.owls: Owls = Owls(self.sounds, self.ambience.trees)
        # Dogs barking in town now and then (models/dogs.py)
        self.dogs: Dogs = Dogs(self.sounds, self.ambience.town)
        # A sheet of parchment unrolled over a module whose view changed, with a page turning
        self.view_transition: ViewTransition = ViewTransition(self.sounds)
        self.view_transition.prepare()

        self.update_delay: int = 1000 // MAX_RECULCULATIONS_PER_SEC  # milliseconds between updates
        self.last_update: int = 0
        
        self.menu: Menu = Menu(self.screen.get_width(), self.font)  # Add menu initialization
        
        # Load images for time control
        time_control_images = {
            'button_start_stop_150': self.images['button_start_stop_150'],
            'button_faster_150': self.images['button_faster_150'],
            'button_slower_150': self.images['button_slower_150']
        }

        # load image for info window background frame
        self.pic_info_window: pygame.Surface = pygame.image.load(os.path.join(PICTURES_PATH, "info_window_frame.png"))

        # Load portraits for encountable characters and places
        self.pic_portraits: Dict[str, pygame.Surface] = {
            "portrait_merchant": pygame.image.load(os.path.join(PICTURES_PATH, "portrait_merchant.png")),
            "portrait_harbor": pygame.image.load(os.path.join(PICTURES_PATH, "portrait_harbor.png")),
            "portrait_shop": pygame.image.load(os.path.join(PICTURES_PATH, "portrait_shop.png"))
        }
        
        self.time_control: TimeControl = TimeControl(
            SCREEN_WIDTH, 
            self.screen.get_height(), 
            self.font,
            time_control_images
        )
        
        # Initialize sound control
        self.sound_control: SoundControl = SoundControl(
            SCREEN_WIDTH,
            self.screen.get_height(),
            self.font,
            self.images['button_sound_80']
        )
        
        # If loading from a save file, restore all game state now that every object exists
        if save_data is not None:
            self.restore_loaded_save(save_data)

        # Everything the map view draws at the starting zoom, made now behind
        # the loading screen rather than in the first frames (map_warmup.py);
        # the view is the full width, as a game starts with the map on both sides
        self.game_map.warmup.prepare((MODULE_WIDTH * 2 - 10, SCREEN_HEIGHT - 120 - 10))

    def restore_loaded_save(self, save_data: Dict[str, Any]) -> None:
        """Put a loaded save into the running game: the saved state, and everything
        on the map that follows from it. Used both when the game starts from a
        save and when one is loaded while playing."""
        apply_save_data(save_data, self.state, self.player, self.depot, self.goods, sim=self.sim)
        self.game_map.map_player.set_hair(self.player.hair)
        self.game_map.map_player.x = self.player.position[0]
        self.game_map.map_player.y = self.player.position[1]
        self.game_map.restore_map_fog(save_data.get("fog"))
        # A save made inside a building puts the player back in it (models/interior/); without it, outside
        self.game_map.restore_interior(save_data.get("interior"))
        # ...as the player left its rooms: a save without it has every shutter open and every fire burning
        self.rooms.load(save_data.get("interiors"))
        self.weather.load(save_data.get("weather"))
        # The crops follow the calendar, so they need nothing from the save (older saves' "fields" is ignored),
        # but for how far the harvest has got (a save without it has nothing cut)
        self.game_map.tmx_map.harvest.load(save_data.get("harvest"))
        self.game_map.tmx_map.update_crops(self.state.date)
        self.merchant_rank.load(save_data.get("merchant_rank"))
        self.council.load(save_data.get("council"), self.state.date, seed=self.sim.seed)
        self.depot.fee_discount = self.council.fee_discount()
        self.intro.load(save_data.get("intro"))
        self.lost_sheep.load(save_data.get("lost_sheep"))
        # A save from before the chickens gets its flock drawn from its seed, as a new game would
        self.flock.load(save_data.get("chickens"), seed=self.sim.seed, now=self.state.date)
        self.flock.update(self.state.date)
        self.game_map.tmx_map.dress_chickens(self.flock.hens, self.state.date)
        # A save from before the troughs has them empty
        self.troughs.load(save_data.get("troughs"))
        self.troughs.add(trough.name for trough in self.game_map.tmx_map.troughs)
        self.show_troughs()
        # A save from before the eggs has an empty nest
        self.nest.load(save_data.get("eggs"))
        # A save from before the player's farm has none
        self.farm = Farm.from_dict(save_data.get("chicken_farm"), load_farm_config(), self.sim.seed, self.state.date)
        # Its land is the player's property; a save from before that was so gets the records filled in
        self.depot.sync_land(self.farm.land.owned, self.farm.land.price)
        # Its chickens not in a pen lie in the hands or a storage; a save from before that gets them placed
        self.depot.sync_birds(self.farm.crate)
        self._crate_seen = tuple(self.farm.crate)
        # The trees felled are off the map before the farm looks where they stand; a save without them felled none
        self.felled_trees.load(save_data.get("felled_trees"))
        self.game_map.tmx_map.set_felled(self.felled_trees.ids)
        self.ground_items.load(save_data.get("ground_items"))
        self.felling_axe.reset()
        self.water_bucket.reset()
        self.game_map.puddles.clear_poured()
        self.farm_map.reset(self.farm, self.state.date)
        self.lost_sheep_map.sync(self.game_map.town_feet)
        self.tiredness.restart(self.state.date)
        self.address_note.reset()
        self.restore_owned_buildings()
        self._update_player_market_area()
        self.state.sync_quicktrade_fields()  # the saved fields may predate per-market slots

    @staticmethod
    def init_pygame() -> None:
        """Start pygame and the mixer; does nothing the second time.

        main.py calls it on the main thread before the game is built on the
        loading screen's worker thread, so that build finds it done.
        """
        pygame.init()
        pygame.mixer.init()
        # Reserve channel 0 exclusively for footstep sounds and the next ones
        # for the ambient loops (models/ambience.py), so that Sound.play()
        # calls (e.g. knock, church bell) can never steal them. The mixer only
        # has 8 channels to begin with: open enough that the one-off sounds
        # keep MIXER_FREE_CHANNELS of their own after the reserved ones.
        reserved = AMBIENCE_FIRST_CHANNEL + Ambience.CHANNELS
        pygame.mixer.set_num_channels(reserved + MIXER_FREE_CHANNELS)
        pygame.mixer.set_reserved(reserved)

    def fade_in_from(self, cover: pygame.Surface, seconds: float = GAME_FADE_IN_SECONDS) -> None:
        """Have the first frames of run() fade in from *cover*, e.g. the loading screen, over `seconds`."""
        self._fade_cover = cover.convert()
        self._fade_start = None
        self._fade_seconds = seconds

    def _draw_fade_cover(self) -> None:
        """Lay the cover of fade_in_from() over the frame, fainter every frame.

        Timed from the first frame drawn, so a slow first frame does not eat the fade.
        """
        if self._fade_cover is None:
            return
        now = time.monotonic()
        if self._fade_start is None:
            self._fade_start = now
        progress = (now - self._fade_start) / getattr(self, "_fade_seconds", GAME_FADE_IN_SECONDS)
        if progress >= 1:
            self._fade_cover = None
            return
        eased = progress * progress * (3 - 2 * progress)
        self._fade_cover.set_alpha(round(255 * (1 - eased)))
        self.screen.blit(self._fade_cover, (0, 0))

    def restore_owned_buildings(self) -> None:
        """After loading a save, mark the Warehouse objects (and the homes, Home) on the map as owned or
        not by the tmx_ids stored in depot.properties["warehouses"] (["houses"]) (both ways: a
        save loaded while playing may own fewer than the session did), and settle
        the goods into their storage slots."""
        from .models.institutions.warehouse import Warehouse
        owned_ids = {
            entry["tmx_id"]
            for entry in self.depot.properties.get("warehouses", [])
            if isinstance(entry, dict) and "tmx_id" in entry
        }
        from .models.institutions.home import Home
        layouts = {}
        for house in self.game_map.tmx_map.houses:
            if isinstance(house, Warehouse):
                layouts[house.tmx_id] = (house.buy_slots, house.buy_slot_size)
                house.is_owned = house.tmx_id in owned_ids
            elif isinstance(house, Home):
                # A house bought to live in (Depot.buy_home)
                house.is_owned = self.depot.owns_home(house.tmx_id)
        self.depot.settle_storage(layouts)

    def _update_player_market_area(self) -> None:
        """Note which market square, if any, the player stands in, and the goods sold there."""
        area = self.game_map.market_area_at_player()
        self.player.in_market_area = area is not None
        if area == self.player.market_area and self.state.market_area_goods:
            return
        self.player.market_area = area
        self.state.market_area = area
        self.state.market_area_goods = (
            self.game_map.tmx_map.goods_at_market_area(area) if area else set()
        )
        if area:
            self._chart_market_goods()
        self.state.sync_quicktrade_fields()

    def _chart_market_goods(self) -> None:
        """Put the goods of the market square the player has come to in the chart, and so on the trade desk."""
        names = [name for name in self.state.current_quicktrade_slots()[:3] if any(g.name == name for g in self.goods)]
        if not names:
            return
        for good in self.goods:
            good.show_in_charts = good.name in names
        self.state.chart_selection_order = names
        self.state.mouse_clicked_on = "none"

    def _handle_sim_events(self, events: List[SimEvent]) -> None:
        """What the simulation reported since the last update (src/sim/events.py).

        Nothing is shown for them yet, so the game looks as it did before the
        simulation core; this is where a notice or a ledger line would go.
        """
        del events

    def _initialize_goods(self, definitions: List[GoodDef]) -> List[Good]:
        """The goods as the UI shows them, one view per good of the simulation.

        Args:
            definitions: The goods from goods.json, in their order.

        Returns:
            List[Good]: A view per good, with its chart colour from colors.py.

        Raises:
            DataError: If a good names a colour colors.py does not have.
        """
        goods = []
        for d in definitions:
            color = getattr(colors, d.color, None)
            if not (isinstance(color, tuple) and len(color) == 3):
                raise DataError(f"goods.json, good {d.name!r}: field 'color': "
                                f"{d.color!r} is not a colour in src/config/colors.py")
            goods.append(Good(self.sim, d.name, color, d.chart_index, d.show_in_charts))
        return goods

    def _load_images(self) -> Dict[str, Any]:
        """Load and scale all visual assets for the game.
        
        Returns:
            Dict[str, Any]: A dictionary containing loaded surfaces and nested image dictionaries.
        """
        images = {'goods_30': {}, 'goods_icon': {}}
        # Load bigger images for general stats
        images['money_50'] = pygame.image.load(os.path.join(PICTURES_PATH, "money_50.png"))
        images['stock_1024'] = pygame.image.load(os.path.join(PICTURES_PATH, "total_stock_full.png"))
        images['warehouses_1024'] = pygame.image.load(os.path.join(PICTURES_PATH, "warehouses_full.png"))
        
        # Downscale the 1024x1024 images to 30x30 for the top bar
        images['stock_30'] = pygame.transform.smoothscale(images['stock_1024'], (30, 30))
        images['warehouses_30'] = pygame.transform.smoothscale(images['warehouses_1024'], (30, 30))

        
        # Load buttons for time settings
        images['button_start_stop_150'] = pygame.image.load(os.path.join(PICTURES_PATH, "button_start_stop_150.png"))
        images['button_faster_150'] = pygame.image.load(os.path.join(PICTURES_PATH, "button_faster_150.png"))
        images['button_slower_150'] = pygame.image.load(os.path.join(PICTURES_PATH, "button_slower_150.png"))

        # Load the button for toggling the sound
        images['button_sound_80'] = pygame.image.load(os.path.join(PICTURES_PATH, "button_sound_80.png"))
        
        # Load all good icons, including those only listed in the top bar so far
        for good_name in [good.name for good in self.goods]:
            img_path = os.path.join(PICTURES_PATH, f"{good_name.lower()}_30.png")
            images['goods_30'][good_name] = pygame.image.load(img_path)

        # Larger cut-out good pictures for bigger UI, made by build_tools/Good_Icons
        for good in self.goods:
            img_path = os.path.join(PICTURES_PATH, f"{good.name.lower()}_icon.png")
            if os.path.isfile(img_path):
                images['goods_icon'][good.name] = pygame.image.load(img_path)

        # Load pictograms for the side menu
        pictogram_names = ["map", "market", "depot", "politics", "trade_routes", "building", "construction"]
        # View keys whose picture is named after the button's label instead; the build
        # mode's hammer and saw is painted by build_tools/Sprite_Manager/build_pictogram_painter.py
        pictogram_files = {"map": "explore", "building": "town_map", "construction": "build"}
        for name in pictogram_names:
            img_path = os.path.join(PICTURES_PATH, f"pictogram_{pictogram_files.get(name, name)}_100.png")
            images[f'pictogram_{name}'] = pygame.image.load(img_path)

        # Load population pictogram for the bottom bar (scaled to fit the 44px panel)
        pop_icon_path = os.path.join(PICTURES_PATH, "pictogram_population.png")
        raw = pygame.image.load(pop_icon_path).convert_alpha()
        images['pictogram_population'] = pygame.transform.smoothscale(raw, (34, 34))

        return images
    
    def _load_sounds(self) -> Dict[str, pygame.mixer.Sound]:
        """Load game sound effects from the sound directory.
        
        Returns:
            Dict[str, pygame.mixer.Sound]: A dictionary mapping sound names to Sound objects.
        """
        sounds = {}
        
        # Define the sound directory
        sound_dir = os.path.join(os.path.dirname(PICTURES_PATH), "sound")

        # simply load in all files in the sound directory
        for sound_file in os.listdir(sound_dir):
            sound_path = os.path.join(sound_dir, sound_file)
            if os.path.isdir(sound_path):
                continue
            sound_name = os.path.splitext(sound_file)[0]
            try:
                sounds[sound_name] = pygame.mixer.Sound(sound_path)
            except Exception as e:
                print(f"Failed to load sound {sound_path}: {e}")
                continue
            if sound_name in SOUND_GAIN:
                sounds[sound_name] = amplified(sounds[sound_name], SOUND_GAIN[sound_name])
    
        return sounds
    
    def _load_music(self) -> Dict[str, str]:
        """Identify paths for music tracks in the music directory.
        
        Returns:
            Dict[str, str]: A dictionary mapping music track identifiers to file paths.
        """
        music_paths = {}
        
        # Define the music directory
        music_dir = os.path.join(os.path.dirname(PICTURES_PATH), "music")
        
        if os.path.isdir(music_dir):
            for filename in sorted(os.listdir(music_dir)):
                name, ext = os.path.splitext(filename)
                if ext.lower() in (".mp3", ".ogg", ".wav"):
                    music_paths[name] = os.path.join(music_dir, filename)
        
        return music_paths
        
    def _advance_harvest(self) -> None:
        """The fields' harvest (harvest.py) up to the clock: what was cut while nobody watched, and the rain."""
        tmx_map = self.game_map.tmx_map
        crew = tmx_map.harvest_crew
        crew.heavy_rain = self.weather.rain >= HARVEST_RAIN_FROM
        changed = tmx_map.harvest.update(self.state.date, crew.live_fields(self.state.date), crew.heavy_rain)
        if changed:
            crew.refresh(self.state.date, changed)

    def _sell_keepers_eggs(self, eggs: int) -> None:
        """The pen's keeper takes the eggs he fetched to market: sold to the merchants for his class
        (models/chicken_eggs.py, EGGS_PER_UNIT to a unit of Eggs)."""
        keeper = self.game_map.tmx_map.pen_keeper
        if eggs > 0 and keeper is not None:
            self.sim.sell_from_townsfolk("Eggs", eggs / EGGS_PER_UNIT, keeper.SOCIAL_CLASS)

    def _update_farm(self) -> None:
        """Run the player's farm up to the clock: sell what the herder took to market, tell what happened,
        and keep the map in step (models/player_farm.py)."""
        self.farm.update(self.state.date, self.farm_owner, self.weather.rain)
        # The chickens not in a pen lie in slots of the hands or a storage (chicken_carrying.py)
        crate = tuple(self.farm.crate)
        if crate != getattr(self, "_crate_seen", None):
            self.depot.sync_birds(crate)
            self._crate_seen = crate
        self._sync_loose_eggs()
        units = self.farm.take_for_sale()
        if units:
            paid = self.sim.trade_with_player("Eggs", units, buying=False) * (1.0 - self.depot.fee_rate_on("Eggs", self.state.date))
            self.depot.book_labor_income(paid, FARM_INCOME)
            self.farm.book_sale(paid)
            self.state.log_event("FARM", f"Your herder sold {units} Eggs at market for {paid:.1f} coins.")
        # One drain's news told together: a warning box replaces the one before (farm_news)
        events = summarise_events(self.farm.drain_events())
        for event in events:
            self.state.log_event("FARM", event.message)
        warnings, hints = farm_news(events)
        if warnings:
            self.state.show_warning(" ".join(warnings))
        if hints:
            self.state.show_hint(" ".join(hints))
        self.farm_map.sync(self.state.date)

    def _sync_loose_eggs(self) -> None:
        """Keep the loose eggs in the hands in step with the farm's basket (spoiling, a loaded save): a whole
        dozen is packed into Eggs, and eggs the hands cannot hold are broken (ui/layout_modules/farm_eggs_view.py)."""
        basket = self.farm.basket
        if len(basket) == self.depot.loose_eggs():
            return
        if len(basket) >= self.farm.config.laying.eggs_per_unit:
            self.farm.pack_basket(self.farm_owner)
        placed = self.depot.sync_loose_eggs(len(basket))
        if placed < len(basket):
            del basket.laid[placed:]

    def show_troughs(self) -> None:

        """Let each trough on the map show what is in it, and be called by it (models/trough.py)."""
        for trough in self.game_map.tmx_map.troughs:
            state = self.troughs[trough.name]
            trough.show(state.picture(), not state.empty)
            trough.display_name = trough_title(state)

    def _play_chicken_sounds(self) -> None:
        """A cluck or an alarm from each chicken that wants one, softer the farther it is from the player."""
        px, py = self.game_map.map_player.feet
        for chicken in (*self.game_map.tmx_map.chickens, *self.game_map.tmx_map.farm_chickens):
            takes = self.chicken_sounds.get(chicken.wants_sound or "")
            if not takes:
                continue
            dist = math.dist((px, py), chicken.feet)
            if dist < CHICKEN_SOUND_MAX_DISTANCE:
                channel = pygame.mixer.find_channel()
                if channel:
                    channel.set_volume(CHICKEN_VOLUME * (1.0 - dist / CHICKEN_SOUND_MAX_DISTANCE))
                    channel.play(random.choice(takes))

    def _play_door_sounds(self) -> None:
        """Play a door for every NPC that went in or out of a house this frame.

        Quieter the further away from the player it is, and silent beyond
        DOOR_SOUND_MAX_DISTANCE.
        """
        player = self.game_map.map_player
        px = player.x + player.width / 2
        py = player.y + player.height / 2
        for npc in self.game_map.tmx_map.npcs:
            gate, npc.wants_gate_sound = npc.wants_gate_sound, None
            if gate is not None:
                # A gate an NPC opened or shut on their way, if it has a sound (gate.py)
                name = gate.sound(self.sounds)
                gx, gy = gate.collision_rect.center
                dist = ((px - gx) ** 2 + (py - gy) ** 2) ** 0.5
                if name is not None and dist < DOOR_SOUND_MAX_DISTANCE:
                    self.play_sound(name, GATE_VOLUME * (1.0 - dist / DOOR_SOUND_MAX_DISTANCE))
            if not npc.wants_door_sound:
                continue
            npc.wants_door_sound = False
            if not self.door_sounds:
                continue
            nx = npc.x + npc.sprite_width / 2
            ny = npc.y + npc.sprite_height / 2
            dist = ((px - nx) ** 2 + (py - ny) ** 2) ** 0.5
            if dist >= DOOR_SOUND_MAX_DISTANCE:
                continue
            channel = pygame.mixer.find_channel()
            if channel:
                channel.set_volume(DOOR_VOLUME * (1.0 - dist / DOOR_SOUND_MAX_DISTANCE))
                channel.play(random.choice(self.door_sounds))

    def _play_ghost_sounds(self) -> None:
        """Play the churchyard ghost's whoosh as he starts to come or go, by where he is from the player."""
        ghost = self.game_map.tmx_map.ghost
        if ghost is None or not ghost.cues:
            return
        for cue, left, right in ghost.take_cues(self.game_map.map_player.feet):
            sound = self.sounds.get(cue)
            channel = sound.play() if sound is not None else None
            if channel is not None:
                channel.set_volume(left, right)

    def ring_church_bell(self) -> None:
        """The player pulls the church's bell rope (helper_modules/interior_menus.py): the bell rings out over the
        town for BELL_PULL_S and dies away, heard as the hour's bell is."""
        self.church_bell_channel = self.play_sound("church_bell_12_rings")
        self.church_bell_sound = self.sounds.get("church_bell_12_rings")
        self.church_bell_audible = True
        self.church_bell_pulled_until = pygame.time.get_ticks() + round(BELL_PULL_S * 1000)
        if self.church_bell_channel:
            self.church_bell_channel.set_volume(0.0)      # the per-frame update sets its loudness

    def play_sound(self, sound_name: str, volume: float = 1.0) -> Optional[pygame.mixer.Channel]:
        """Play a sound effect by name.
        
        Args:
            sound_name: The key of the sound in self.sounds.
            volume: This playing's share of the sound's own volume (its channel's).
            
        Returns:
            The Channel object the sound is playing on, or None if it failed.
        """
        if sound_name in self.sounds:
            try:
                channel = self.sounds[sound_name].play()
                if channel is not None and volume != 1.0:
                    channel.set_volume(volume)
                return channel
            except Exception as e:
                print(f"Failed to play sound {sound_name}: {e}")
                return None
        else:
            print(f"Sound {sound_name} not found")
            return None

    def _show_next_notice(self) -> None:
        """Open one queued notice, pausing the game, once nothing else has the player's attention."""
        state = self.state
        if (not self._pending_notices or state.info_window or state.minigame or state.contract_acquisition
                or getattr(state, "menu_fade_window", None)):
            return
        notice = self._pending_notices.pop(0)
        if isinstance(notice, RankRise):
            window = RankUpWindow(state.screen, state, notice)
            self.play_sound("scroll_unroll")
        elif isinstance(notice, SessionReport):
            window = SessionWindow(state.screen, state, notice)
            self.play_sound("scroll_unroll")
        else:
            window = InfoWindow(state.screen, notice, ["OK"], state.font, self)
        window.restore_time_level = state.time_level
        state.time_level = 1
        state.info_window = window

    def _update_lost_sheep(self) -> None:
        """Tell the quest for Flip what happened on the map (models/lost_sheep_map.py); once he is
        led back into the fold, the player says so."""
        state = self.state
        camera = self.game_map.camera
        view = None
        if (state.left_side_mode == "map" or state.right_side_mode == "map") and not self.game_map.inside:
            # The world shown, and a couple of tiles round it: Flip does not vanish in sight
            margin = 2 * self.game_map.tmx_map.tile_size
            view = pygame.Rect(round(camera.x) - margin, round(camera.y) - margin,
                               round(camera.screen_width / camera.zoom) + 2 * margin,
                               round(camera.screen_height / camera.zoom) + 2 * margin)
        event = self.lost_sheep_map.update(state.date, self.game_map.town_feet, view)
        if event == HOME_NOW:
            night = self.lost_sheep.at_night
            state.log_event("QUEST", "Brought Flip back to the fold" + (" by night" if night else ""))
            if view is not None and not state.info_window and not state.minigame:
                from .ui.helper_modules.lost_sheep_talks import player_says
                player_says(state, SAY_HOME_NIGHT if night else SAY_HOME_DAY)

    def _update_intro(self) -> None:
        """Open the intro's next scene once it is due (the harbour's at the start,
        the shop's at its door) and nothing else has the player's attention."""
        state = self.state
        if (state.dialogue or state.info_window or state.minigame or state.contract_acquisition
                or self._pending_notices or getattr(state, "menu_fade_window", None)):
            return
        scene = self.intro.scene_due(self.game_map.town_feet)
        if scene is None:
            return
        self.game_map.map_player.set_movement(0.0, 0.0)
        state.previous_time_level = state.time_level if state.time_level > 1 else 3
        state.time_level = 1
        self._show_intro_scene(scene)

    def _show_intro_scene(self, name: str) -> None:
        from .ui.helper_modules.dialogue import show_dialogue
        scene = SCENES[name]
        dialogue = show_dialogue(self.screen, self, scene.picture, scene.speaker, scene.text,
                                 [scene.answer], scene.sound)
        dialogue.on_answer = self._intro_answered
        self.state.dialogue = dialogue

    def _intro_answered(self, _answer: str) -> None:
        """The scene on screen was answered: the next one, or back to the game."""
        following = self.intro.answered()
        if following is not None:
            self._show_intro_scene(following)
            return
        self.state.dialogue = None
        self.state.time_level = self.state.previous_time_level

    def run(self) -> Optional[str]:
        """Execute the main game loop, handling updates, rendering, and events."""
        running = True
        buttons = {}
        # Window things are done here, on the main thread: the game may have been built on another
        pygame.display.set_caption("Merchant's Rise")
        pygame.display.set_icon(self.icon)
        cursor.use("hand")
        try:
            while running:

                # Limit to X frames per second
                delta_time = self.clock.tick(self.fps_limit) / 1000.0  # Convert milliseconds to seconds
                self.state.playtime_seconds += delta_time
                current_time = pygame.time.get_ticks()

                # Keep SDL input state updated before render-time input reads.
                pygame.event.pump()
                
                if current_time - self.last_update >= self.update_delay:
                    self.last_update = current_time
                    minute_changed, _price_tick_changed, hour_changed, day_changed, season_changed, year_changed = self.state.update()
                    self.weather.update(self.state.date)
                    # Sitting on a bench or a pew inside eases it instead (models/rest.py)
                    self.tiredness.update(self.state.date, sitting=self.game_map.seated is not None)
                    # Bad weather and being worn out slow the walk, a sweet quickens it
                    # (models/weather.py, drowsiness.py, meal_effects.py)
                    self.game_map.map_player.speed_factor = (
                        (1.0 - (0.0 if self.game_map.inside else self.weather.walking_slowdown()))
                        * (1.0 - player_penalty(self.player))
                        * (1.0 + meal_effects.bonus(self.player, meal_effects.LIGHT_STEP, self.state.date))
                        * (1.0 - (LEASH_SLOWDOWN if self.lost_sheep.leading else 0.0)))
                    self._update_lost_sheep()
                    self.game_map.tmx_map.street_life.raining = max(self.weather.rain, self.weather.snow) >= STROLL_RAIN_FROM
                    self._advance_harvest()
                    self.game_map.puddles.update(self.weather.puddle_level)
                    # ...and the puddles poured out of the bucket dry up (puddles.py)
                    self.game_map.puddles.dry(self.state.date, self.weather.rain, self.weather.clouds)
                    # The pen's chickens age: one whose days are over is replaced by a chick (models/chickens.py)
                    self.flock.update(self.state.date)
                    self.game_map.tmx_map.sync_chickens(self.flock.hens, self.state.date)
                    # ...and eat and drink from the troughs, which the rain tops up (models/chicken_troughs.py)
                    if self.troughs.update(self.state.date, len(self.flock.hens), self.weather.rain):
                        self.show_troughs()
                    # ...and lay, the less for an empty trough (models/chicken_eggs.py)
                    self.nest.update(self.state.date, [hen.stage(self.state.date) for hen in self.flock.hens],
                                     fed=self.troughs.holds(FEED), watered=self.troughs.holds(WATER))
                    # ...and the keeper fills one that ran dry while he is at work out of sight
                    keeper = self.game_map.tmx_map.pen_keeper
                    if keeper is not None:
                        keeper.see_to_unseen(self.state.date)
                    # The player's own farm runs its hours (src/sim/farm/)
                    self._update_farm()


                    # The economy catches up with the clock: prices every PRICE_TICK_MINUTES,
                    # happiness every hour, migration and the well shock every day (src/sim/)
                    self.sim.advance_to(self.state.date)
                    self._handle_sim_events(self.sim.events.drain())

                    if hour_changed:
                        self.game_map.tmx_map.update_crops(self.state.date)

                        # Check if church bell should ring (midday or midnight)
                        if self.state.date.hour in (0, 12):
                            self.church_bell_channel = self.play_sound("church_bell_12_rings")
                            self.church_bell_sound = self.sounds.get("church_bell_12_rings")
                            self.church_bell_audible = False
                            self.church_bell_pulled_until = 0
                            # Start silent; the per-frame volume update sets the correct level.
                            # Without this, pygame resets the channel to 1.0 on play().
                            if self.church_bell_channel:
                                self.church_bell_channel.set_volume(0.0)

                    # update wealth, stock and bookkeeping price history once per day
                    if day_changed:
                        self.depot.stats.days_played += 1
                        self.depot.update_income_and_expenditures() # archive yesterday's counters first
                        # Snapshot wealth and stock while they still hold yesterday's
                        # close: today's cost of living and loan payments are booked
                        # below, and counting them here would put them in yesterday's
                        # figures as well as today's counters.
                        self.depot.update_wealth(self.goods)
                        self.depot.update_total_stock()
                        self.depot.update_stock_history()
                        cost = self.player.daily_cost_of_living
                        self.depot.book_cost_of_living(cost) # then charge today's cost of living
                        self.state.log_event("FINANCE", f"Daily costs: {cost:.0f}g")

                        # Process active loans: daily principal + interest, settlement at maturity
                        for loan in list(self.depot.active_loans):
                            loan["days_elapsed"] += 1

                            # Daily principal repayment (reduces remaining balance, not an expense)
                            daily_principal = loan.get("daily_principal", 0.0)
                            if daily_principal > 0:
                                self.depot.money -= daily_principal
                                loan["remaining_principal"] = max(
                                    0.0, loan.get("remaining_principal", 0.0) - daily_principal
                                )

                            # Daily interest (recorded as loan expenditure)
                            daily_interest = loan.get("daily_interest", 0.0)
                            if daily_interest > 0:
                                self.depot.book_loan_interest(daily_interest)

                            if daily_principal > 0 or daily_interest > 0:
                                self.state.log_event(
                                    "LOAN",
                                    f"Daily loan payment — principal: {daily_principal:.2f}g, interest: {daily_interest:.2f}g"
                                )

                            # At maturity: settlement principal closes out the loan
                            if loan["days_elapsed"] >= loan["duration_days"]:
                                settlement = loan.get("settlement_principal", loan.get("remaining_principal", 0.0))
                                if settlement > 0:
                                    self.depot.money -= settlement
                                self.state.log_event(
                                    "LOAN",
                                    f"Loan settled — final payment {settlement:.0f}g"
                                )
                                self.depot.active_loans.remove(loan)

                        # Overdraft penalty: 2% of negative balance per day
                        if self.depot.money < 0:
                            penalty = max(0.01, round(abs(self.depot.money) * OVERDRAFT_DAILY_RATE, 2))
                            self.depot.book_overdraft_penalty(penalty)
                            self.state.log_event("LOAN", f"Overdraft penalty: {penalty:.2f}g")

                        # Warn about trading licenses that expire tomorrow
                        tomorrow = self.state.date.date() + datetime.timedelta(days=1)
                        expiring = sorted(
                            gname for gname, expiry in self.depot.trading_licenses.items()
                            if expiry.date() == tomorrow
                        )
                        if expiring:
                            plural = "licenses" if len(expiring) > 1 else "license"
                            goods_lines = "\n".join(f"**  - {name}**" for name in expiring)
                            msg = (
                                f"The following {plural} expire{'' if len(expiring) > 1 else 's'} tomorrow:\n"
                                f"{goods_lines}\n"
                                f"Please renew to continue trading."
                            )
                            self._pending_notices.append(msg)

                        if season_changed:
                            self.merchant_rank.new_season()
                            # The council's season: favour drifts, feuds are carried on, a term may be up
                            self._pending_notices.extend(self.council.new_season(self.state.date))
                        stipend = self.council.daily_stipend()
                        if stipend > 0:
                            self.depot.book_labor_income(stipend, STIPEND_CATEGORY)
                        rank_change = self.merchant_rank.daily_check(self.state.date.date())
                        if rank_change:
                            ledger_line, message = rank_change
                            self.state.log_event("RANK", ledger_line)
                            if message:
                                self._pending_notices.append(message)

                    # The council sits once a season; a session the player had a part in is shown
                    session = self.council.update(self.state.date)
                    if session is not None and session.concerns_player:
                        self._pending_notices.append(session)
                    self.depot.fee_discount = self.council.fee_discount()

                    # Whatever raised the standing (a sale, a gift, a price), the rank follows at once
                    rise = self.merchant_rank.check_rise()
                    if rise:
                        self.state.log_event("RANK", rise.ledger_line)
                        self._pending_notices.append(rise)

                self._show_next_notice()
                self._update_intro()

                # Reset hover states and UI boxes at the beginning of each frame
                self.state.image_boxes = []
                self.state.effect_circle_rects = []   # filled again if the map draws them (effect_circles.py)
                self.state.trade_buttons = {}
                self.state.trade_cards = []
                self.state.depot_chart_buttons = {}
                self.state.depot_buttons = {}       # the depot's hitboxes, filed again while it is drawn
                self.state.depot_plus_rects = {}
                self.state.depot_scroll_rect = None
                for good in self.goods:
                    if hasattr(good, '_external_hover') and not good._external_hover:
                        good.hovered = False
                
                # Before the screen is cleared: it still holds the old view, should the view have changed
                self.view_transition.begin_frame(self.screen, self.state.left_side_mode,
                                                 self.state.right_side_mode, delta_time)

                # 1. Fill base background
                self.screen.fill(BEIGE)
                # The plan only takes input while it is drawn this frame
                self.town_plan.begin_frame()
                self.address_note.begin_frame()
                
                # 2. Draw content modules based on view states
                # Calculate view rectangles for left and right modules
                left_module_rect = pygame.Rect(0, 60, MODULE_WIDTH, SCREEN_HEIGHT - 120)
                right_module_rect = pygame.Rect(MODULE_WIDTH, 60, MODULE_WIDTH, SCREEN_HEIGHT - 120)
                full_module_rect = pygame.Rect(0, 60, MODULE_WIDTH * 2, SCREEN_HEIGHT - 120)
                
                # Handle map view updates based on visibility
                # Map is visible if either left or right side is map
                is_map_visible = (self.state.left_side_mode == 'map' or self.state.right_side_mode == 'map')
                
                if is_map_visible:
                    # Update map with player movement
                    if self.state.time_level > 1:  # Only update if game is not paused
                        if (self.state.mouse_clicked_on.startswith("quantity_")
                                or getattr(self.state.info_window, "takes_text", False)):
                            # Keys typed into a text field (a quantity, a save's name) don't walk
                            self.game_map.map_player.set_movement(0.0, 0.0)
                        else:
                            keys = pygame.key.get_pressed()
                            self.game_map.handle_movement_keys(keys)
                        # Anyone the player is talking to stands still; the
                        # rest walk on (see figurine_click_menu)
                        release_ended_conversations(self.state, self.game_map)
                        self.game_map.update(delta_time, self.state.date)
                        if self.game_map.inside:
                            # Inside a building only the player walks; the town waits as when the map is hidden
                            self.depot.stats.tiles_walked += (self.game_map.map_player.frame_distance_px
                                                              / self.game_map.interior.tile_size)
                        else:
                            # The harbour cranes hoist their loads (models/crane_hoist.py)
                            self.game_map.tmx_map.update_hoists(delta_time, self.game_map.world_view(), self.state.date,
                                                                self.weather.wind, self.weather.storm, self.weather.rain)
                            # The churchyard ghost, out on foggy nights (models/ghost.py)
                            self.game_map.tmx_map.update_ghost(delta_time, self.state.date, self.weather.fog,
                                                               self.game_map.map_player.feet)
                            # His whoosh as he comes and goes, from where he is
                            self._play_ghost_sounds()
                            # Flip on the leash follows the player's trail (models/leash.py)
                            map_player = self.game_map.map_player
                            self.lost_sheep_map.step_leash(delta_time, map_player.feet,
                                                           map_player.speed * map_player.speed_factor)
                            self.game_map.rain.update(delta_time, self.weather.rain, self.weather.wind,
                                                      self.game_map.camera, self.game_map.tmx_map,
                                                      self.game_map.puddles, iter_figurines(self.game_map))
                            self.game_map.snow.update(delta_time, self.weather.snow, self.weather.wind,
                                                      self.game_map.camera, self.game_map.tmx_map)
                            self.game_map.fog.update(delta_time, self.weather.fog, self.weather.wind, self.game_map.camera)
                            self.game_map.puddles.update_walkers(delta_time, iter_figurines(self.game_map))
                            tile_size = self.game_map.tmx_map.tile_size
                            self.depot.stats.tiles_walked += self.game_map.map_player.frame_distance_px / tile_size
                            if self.sheep_sounds:
                                px = self.game_map.map_player.x + self.game_map.map_player.width / 2
                                py = self.game_map.map_player.y + self.game_map.map_player.height / 2
                                for sheep in self.game_map.tmx_map.sheep:
                                    if sheep.wants_sound:
                                        sx = sheep.x + sheep.sprite_width / 2
                                        sy = sheep.y + sheep.sprite_height / 2
                                        dist = ((px - sx) ** 2 + (py - sy) ** 2) ** 0.5
                                        if dist < SHEEP_SOUND_MAX_DISTANCE:
                                            volume = SHEEP_VOLUME * (1.0 - dist / SHEEP_SOUND_MAX_DISTANCE)
                                            sound = random.choice(self.sheep_sounds)
                                            channel = pygame.mixer.find_channel()
                                            if channel:
                                                channel.set_volume(volume)
                                                channel.play(sound)
                            self._play_chicken_sounds()
                            self._play_door_sounds()
                        # Into a building through its door, or out of the one the player is in (building_entry.py)
                        self.doorways.update(self.state)
                    else:
                        self.game_map.map_player.stop_footstep_sound()
                    
                    # Update player area status
                    self._update_player_market_area()
                else:
                    self.game_map.map_player.stop_footstep_sound()
                # A minigame pauses the game, but the world around it goes on sounding:
                # the ambient loops keep playing while one is open. Inside a building the town is heard
                # through the walls from its door, the rain on the roof and the fire in the hearth
                # (models/interior/interior_sounds.py)
                inside = self.game_map.inside
                town_shown = is_map_visible and not inside
                heard = is_map_visible and (self.state.time_level > 1 or self.state.minigame is not None)
                if inside:
                    room = self.game_map.interior
                    self.ambience.update(self.game_map.tmx_map, self.game_map.map_player, self.state.date, heard,
                                         self.weather.rain, at=self.game_map.town_feet,
                                         muffle=room.muffle if room.muffle is not None else INDOOR_MUFFLE,
                                         rain_muffle=room.rain_muffle if room.rain_muffle is not None else RAIN_ON_ROOF,
                                         hearth=(hearth_volume(self.game_map.interior, self.game_map.map_player.feet)
                                                 if self.rooms.fire_lit(self.game_map.interior.name) else 0.0))
                else:
                    self.ambience.update(self.game_map.tmx_map, self.game_map.map_player, self.state.date, heard,
                                         self.weather.rain)
                # The thunder is heard indoors too; its flash only lights the town (map_view.py)
                self.lightning.update(delta_time, self.weather.storm, is_map_visible and self.state.time_level > 1)
                # The sparrows in the thatch and the mice in the walls
                self.house_sounds.update(self.state.date, inside and is_map_visible and self.state.time_level > 1,
                                         self.game_map.interior.critters if inside else ())
                self.snoring.update(self.state.date, inside and is_map_visible and self.state.time_level > 1,
                                    self.game_map.interior, self.game_map.map_player.feet)
                if is_map_visible and self.state.time_level > 1:
                    self.drowsiness.update(delta_time, self.player.tiredness)
                self.coughs.update(self.state.date, town_shown and self.state.time_level > 1,
                                   self.game_map.tmx_map.npcs, self.game_map.map_player)
                self.owls.update(self.state.date, town_shown and self.state.time_level > 1,
                                 self.game_map.map_player, self.weather.rain)
                self.dogs.update(delta_time, self.state.date, town_shown and self.state.time_level > 1,
                                 self.game_map.map_player)

                # Update church bell volume if it's playing
                if self.church_bell_channel and self.church_bell_channel.get_sound() is self.church_bell_sound:
                    if self.state.time_level == 1:
                        self.church_bell_channel.pause()
                    else:
                        self.church_bell_channel.unpause()
                        # Allow audible playback if already ringing, or if still within the
                        # bell hour. Once past hour 0/12 without having been heard, keep it
                        # silent so it runs out without suddenly starting on map return.
                        if is_map_visible and (self.church_bell_audible or self.state.date.hour in (0, 12)):
                            from .models.institutions.church import Church
                            church = next((h for h in self.game_map.tmx_map.houses if isinstance(h, Church)), None)
                            if church:
                                # How far the player is from its walls, by where they are in the town (inside a
                                # building, its door), muffled indoors and loudest inside the church itself
                                feet_x, feet_y = self.game_map.town_feet
                                col_rect = church.collision_rect
                                dx = feet_x - max(col_rect.left, min(feet_x, col_rect.right))
                                dy = feet_y - max(col_rect.top, min(feet_y, col_rect.bottom))
                                interior = self.game_map.interior
                                volume = bell_volume(CHURCH_BELL_VOLUME, (dx * dx + dy * dy) ** 0.5, 1500.0,
                                                     inside=interior is not None,
                                                     in_church=interior is not None
                                                     and interior.building == getattr(church, "interior", None))
                                self.church_bell_channel.set_volume(volume)
                                if volume > 0:
                                    self.church_bell_audible = True
                                if self.church_bell_pulled_until and pygame.time.get_ticks() > self.church_bell_pulled_until:
                                    self.church_bell_pulled_until = 0     # the player let go of the rope
                                    self.church_bell_channel.fadeout(BELL_PULL_FADE_MS)
                            else:
                                self.church_bell_channel.set_volume(0.0)
                        else:
                            self.church_bell_channel.set_volume(0.0)
                elif self.church_bell_channel:
                    self.church_bell_channel = None
                    self.church_bell_sound = None
                    self.church_bell_audible = False

                # Helper function to render a module in a specific rect
                mouse_pos = pygame.mouse.get_pos()
                for good in self.goods:
                    good.hovered = False    # the chart and its trade desk say which one is, as they are drawn
                suppress_chart_hover = (
                    bool(self.state.info_window)
                    or self.menu.is_open
                    or self.view_transition.active
                    or any(
                        d.is_open and d.dropdown_rect.collidepoint(mouse_pos)
                        for d in self.state.dropdowns.values()
                    )
                )

                self.state.map_view_rect = None             # set again by the map, if it is drawn
                def render_module(mode, rect):
                    if mode == 'map':
                        if self.game_map.inside:
                            draw_interior_view(self.screen, self.game_map, rect, self.state)
                        else:
                            draw_map_view(self.screen, self.game_map, rect, self.state)
                    elif mode == 'market':
                        self.state.image_boxes = draw_chart(self.screen, self.font, self.chart_border,
                                                          self.goods, self.images['goods_30'], self.state.date,
                                                          rect, self.depot, suppress_chart_hover,
                                                          self.state.chart_goods_offset,
                                                          pinned=self.state.pinned_goods,
                                                          game_state=self.state)
                    elif mode == 'depot':
                        draw_depot_view(self.screen, self.font, self.depot, self.state, rect)
                    elif mode == 'building':
                        self.town_plan.draw(self.screen, rect, self.state)
                    elif mode in ['politics', 'trade_routes']:
                        # Placeholders for future modules
                        pass

                # Render content based on view modes
                if self.state.left_side_mode == self.state.right_side_mode:
                    # Full View (Same module on both sides)
                    mode = self.state.left_side_mode
                    if mode == 'depot':
                        # Special case for Depot Full View: Chart on left, List on right
                        # One sheet over both halves, under one title
                        charts_rect, accounts_rect = draw_depot_sheet(self.screen, full_module_rect)
                        draw_depot_chart(self.screen, charts_rect, self.font, self.depot, self.state,
                                         self.population_manager, self.goods, framed=False)
                        draw_depot_view(self.screen, self.font, self.depot, self.state, accounts_rect, framed=False)
                    else:
                        # Standard full view (Map, Market, etc.)
                        render_module(mode, full_module_rect)
                else:
                    # Split View (Different modules)
                    if self.state.left_side_mode == 'depot':
                        draw_depot_view(self.screen, self.font, self.depot, self.state, left_module_rect)
                    else:
                        render_module(self.state.left_side_mode, left_module_rect)
                    
                    if self.state.right_side_mode == 'depot':
                        draw_depot_view(self.screen, self.font, self.depot, self.state, right_module_rect)
                    else:
                        render_module(self.state.right_side_mode, right_module_rect)

                # 3. The parchment rolling over a view that has just changed
                self.view_transition.draw(self.screen)


                # 4. Draw persistent UI elements (Top and Bottom Bars)
                buttons = draw_layout(self.screen, self.goods, self.depot, self.font, 
                                    self.state.date, self.state.input_fields, 
                                    self.state.mouse_clicked_on, self.images, self.state)
                buttons.update(self.state.trade_buttons)
                
                # 5. Draw right sidebar and other overlays
                draw_right_bar(screen=self.screen, images=self.images, buttons=buttons, main_font=self.font, game_state=self.state)

                # Debug overlay drawn after sidebar so it appears on top
                if settings_store.get("show_map_debug"):
                    draw_map_debug_ui(self.screen, self.game_map, self.font, self.state)
                # Draw menu above the right sidebar
                self.menu.draw(self.screen)
                
                # Draw time controls in bottom bar
                self.time_control.draw(self.screen, self.state.time_level,
                                       speed_locked=is_map_visible)
                
                # Draw sound control button
                self.sound_control.draw(self.screen)
                
                # Draw pause overlay when map is visible and time is paused
                if self.state.time_level == 1 and is_map_visible:
                    self._draw_pause_overlay()

                # Draw dropdowns after everything else
                for dropdown in self.state.dropdowns.values():
                    if dropdown.is_open:  # Changed from checking active_dropdown
                        dropdown.draw(self.screen)

                # Draw dialogue if active
                if hasattr(self.state, 'dialogue') and self.state.dialogue:
                    self.state.dialogue.draw()
                
                # Draw info window if active; one that moves by itself (the rest's clock) is moved on first
                if self.state.info_window and hasattr(self.state.info_window, "animate"):
                    self.state.info_window.animate(delta_time)
                if self.state.info_window:
                    self.state.info_window.draw()
                
                # Draw fading menu if present
                if getattr(self.state, "menu_fade_window", None) and self.state.menu_fade_timer > 0:
                    alpha = self.state.menu_fade_timer / self.state.menu_fade_duration
                    self.state.menu_fade_window.draw(alpha_scale=alpha)
                    self.state.menu_fade_timer -= 1
                    if self.state.menu_fade_timer <= 0:
                        self.state.menu_fade_window = None
                
                # Draw contract view if active
                if self.state.contract_acquisition:
                    self.state.contract_acquisition.update(delta_time)
                    if not self.state.contract_acquisition.active:
                        self.state.contract_acquisition = None
                        self.state.time_level = self.state.previous_time_level
                    else:
                        self.state.contract_acquisition.draw()

                # The building hammer works on a plan while its button is held (building_hammer.py)
                self.building_hammer.update(delta_time, self.state)
                # And the felling axe chops, the tree wiggles and falls (felling_axe.py)
                self.felling_axe.update(delta_time, self.state)
                # And the water poured out of the bucket splashes (water_bucket.py)
                self.water_bucket.update(delta_time)

                # Draw minigame overlay if active (e.g. woodhacking)
                if self.state.minigame:
                    self.state.minigame.update(delta_time)
                    if not self.state.minigame.active:
                        self.state.minigame = None
                        self.state.time_level = self.state.previous_time_level
                    else:
                        self.state.minigame.draw()

                # UPDATE AND DRAW WARNING MESSAGE IF PRESENT
                if self.state.warning:
                    # Update warning timer with actual elapsed time
                    self.state.warning.update(delta_time)
                    self.state.warning.draw()
                    if self.state.warning.timer <= 0:
                        self.state.warning = None
                # The quiet line at the bottom of the map (ui/map_hint.py)
                if self.state.hint is not None:
                    self.state.hint.update(delta_time)
                    if self.state.hint.done:
                        self.state.hint = None
                    elif not (self.state.minigame or self.state.contract_acquisition or self.state.dialogue
                              or self.state.info_window not in (None, self.state.hint.window)):
                        self.state.hint.draw(self.screen, self._hint_area(), self.small_font)
                # Draw message only if no warning is active
                if self.state.message and not self.state.warning:
                    self._draw_message(self.state.message)
                    
                for event in pygame.event.get():
                    if event.type == pygame.MOUSEMOTION:
                        # Clear any hover states that aren't from the current frame
                        for good in self.goods:
                            if not hasattr(good, '_external_hover'):
                                good._external_hover = False
                            good._external_hover = False
                    
                    running = self.event_handler.handle_events(event, self.state, 
                                                            self.goods, self.depot, buttons)
                
                # Update and draw coin popups (above all UI, below cursor)
                if self.state.coin_popups:
                    for popup in self.state.coin_popups:
                        popup.update(delta_time)
                        popup.draw()
                    self.state.coin_popups = [p for p in self.state.coin_popups if p.alive]

                # Get ahead on the map's drawing with a little of each frame (map_warmup.py)
                self.game_map.warmup.step()

                # Autosave before the cursor is drawn so it stays out of the thumbnail
                self._tick_autosave(delta_time)
                self.save_indicator.update(delta_time)
                self.save_indicator.draw(self.screen)

                self._draw_fade_cover()

                # The pointer is a system cursor, so it shows over the black bars too
                if self.state.contract_acquisition:
                    cursor.use(self.state.contract_acquisition.cursor_pointer())
                else:
                    cursor.use(self.building_hammer.pointer(self.state) or self.felling_axe.pointer(self.state)
                               or self.water_bucket.pointer(self.state) or "hand")

                pygame.display.update()
        except KeyboardInterrupt:
            pass
        self.ambience.stop()
        self.lightning.stop()

        if getattr(self.state, 'return_to_main_menu', False):
            return "main_menu"
        return None

    def write_save(self, slot: int, save_name: str,
                   screenshot: Optional[pygame.Surface], background: bool = False) -> None:
        """Write the current game to *slot*, with *screenshot* as its thumbnail.

        Raises whatever save_game raises; a failed thumbnail is ignored. With
        *background* the file is written by a thread (save_game), so the game
        does not stutter; its errors are reported by _tick_autosave.
        """
        if screenshot is not None:
            try:
                thumb_file = thumbnail_path(slot)
                os.makedirs(os.path.dirname(thumb_file), exist_ok=True)
                thumb = pygame.transform.smoothscale(screenshot, (576, 348))
                pygame.image.save(thumb, thumb_file)
            except Exception:
                pass
        # Sync map player position into the player model before serialising
        # Where the player is in the town; inside a building, the step of its door (and "interior" says where inside)
        mp = self.game_map.map_player
        feet_x, feet_y = self.game_map.town_feet
        self.player.position = (int(feet_x - mp.width / 2), int(feet_y - mp.height))
        save_game(slot, self.state, self.player, self.depot, self.goods,
                  save_name=save_name, sim=self.sim,
                  fog=self.game_map.map_fog, weather=self.weather,
                  merchant_rank=self.merchant_rank, intro=self.intro, council=self.council,
                  harvest=self.game_map.tmx_map.harvest, lost_sheep=self.lost_sheep, chickens=self.flock,
                  troughs=self.troughs, eggs=self.nest, farm=self.farm,
                  felled_trees=self.felled_trees, ground_items=self.ground_items,
                  interior=self.game_map.interior_to_save(), rooms=self.rooms, background=background)

    def reset_autosave_timer(self) -> None:
        """Start a full autosave interval from now (e.g. after loading a save)."""
        self._autosave_elapsed = 0.0

    def _tick_autosave(self, delta_time: float) -> None:
        """Count play time and write the autosave once the interval has passed.

        When due while a dialog or exclusive overlay is open, the save waits
        until it closes so the thumbnail shows the game itself.
        """
        error = take_save_error()
        if error is not None:
            self.state.show_warning(f"Autosave failed: {error}")
        if not self.autosave_enabled:
            return
        self._autosave_elapsed += delta_time
        if self._autosave_elapsed < self.autosave_interval:
            return
        if self.state.info_window or self.state.contract_acquisition or self.state.minigame:
            return
        self._autosave_elapsed = 0.0
        try:
            self.write_save(AUTOSAVE_SLOT, AUTOSAVE_NAME, self.screen, background=True)
            self.save_indicator.show()
        except Exception as e:
            self.state.show_warning(f"Autosave failed: {e}")

    def _draw_pause_overlay(self) -> None:
        text_surf = self.pause_font.render("Paused", True, (220, 200, 160))
        pad_x, pad_y = 28, 12
        w = text_surf.get_width() + pad_x * 2
        h = text_surf.get_height() + pad_y * 2
        # Center in the map content area
        cx = MODULE_WIDTH
        cy = 60 + (SCREEN_HEIGHT - 120) // 2
        x = cx - w // 2
        y = cy - h // 2
        bg = pygame.Surface((w, h), pygame.SRCALPHA)
        bg.fill((30, 20, 10, 160))
        self.screen.blit(bg, (x, y))
        pygame.draw.rect(self.screen, (180, 150, 100, 180), pygame.Rect(x, y, w, h), 1)
        self.screen.blit(text_surf, (x + pad_x, y + pad_y))

    def _hint_area(self) -> pygame.Rect:
        """Where the quiet hint goes: over the map's bottom while it is shown, else the content area's."""
        if self.state.map_view_rect is not None:
            return self.state.map_view_rect
        top, bottom = 60, 60                      # the top and bottom bars
        return pygame.Rect(0, top, SCREEN_WIDTH, SCREEN_HEIGHT - top - bottom)

    def _draw_message(self, message):
        # Draw message in center of screen
        message_font = pygame.font.Font(None, 36)
        text = message_font.render(message, True, (255, 0, 0))
        text_rect = text.get_rect(center=(self.screen.get_width()/2, self.screen.get_height()/2))
        pygame.draw.rect(self.screen, (255, 255, 255), text_rect.inflate(20, 20))
        pygame.draw.rect(self.screen, (0, 0, 0), text_rect.inflate(20, 20), 2)
        self.screen.blit(text, text_rect)
