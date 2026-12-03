"""Map model for the trading game.

This module contains the map logic including TMX loading, camera management,
player movement, collision detection, and map object management.
"""

import os
import math
import datetime
import pygame
import pytmx
from typing import List, Dict, Set, Tuple, Any, Optional, Union

from ..config.constants import SLOT_SIZE, TILE_SIZE, MAP_START_ZOOM, START_X_POSITION, START_Y_POSITION
from .house import House
from .gate import Gate, feet_box
from .crane_hoist import HOISTS, Hoist, working_hours, WORK_FROM, WORK_TO
from .daylight import sun_hour
from .ghost import Ghost
from .gate_passing import GateKeeper
from .gate_ways import GateWays
from .harvest import Harvest, shock_thresholds
from .harvest_crew import HarvestCrew
from .shock import Shock
from .trough import Trough
from .institutions.church import Church
from .institutions.town import Town
from .institutions.market import Market
from .institutions.mill import Mill
from .institutions.bank import Bank
from .institutions.well import Well
from .institutions.warehouse import Warehouse
from .institutions.home import Home
from .interior.interior_map import InteriorMap
from .interior.seated_folk import PlayerSitting
from .interior.seats import Seat, SeatedPlayer
from .tree import Tree
from .bridge import Bridge, DEFAULT_RAIL_TILES, off_deck_parts
from .fishing_spot import FishingSpot
from .ground_chunks import GroundChunks
from .map_warmup import MapWarmup
from .spatial_index import SpatialIndex
from .field import Field, _inside
from .light import Light, BuildingLight, BuildingLightGroup
from .smoke import SmokeEmitter
from .chicken_coop import Coop
from .figurines.animals.chicken import Chicken
from .figurines.animals.sheep import Sheep
from .figurines.humans.player import MapPlayer
from .figurines.humans.hair import DEFAULT_HAIR
from .figurines.humans.npcs.npc import NPC
from .figurines.humans.npcs.trader import StallRota, Trader
from .figurines.humans.npcs import (
    TraderAlewife, TraderBlacksmith, TraderButcher, TraderChandler, TraderFarmer,
    TraderFisherman, TraderHerbalist, TraderPotter, TraderSalter, TraderShepherdess,
    TraderStonemason, TraderTanner, TraderVintner, TraderWeaver, TraderWoodcutter,
)
from .figurines.humans.npcs.townsperson import discover_townsfolk
from .figurines.humans.npcs.homebody import Homebody, discover_homebodies
from .figurines.humans.npcs.pen_keeper import PenKeeper

from .figurines.patrol_path import PatrolPath
from .door import Door
from .lost_sheep import SHEPHERDESS_ROUND
from .map_fog import FogOfWar
from .rain import Rainfall
from .fog import Fog, HALO_GROW
from .roofs import Roofs, match_holes
from .roof_snow import RoofSnow
from .puddles import Puddles
from .wet_ground import WetGround
from .snow import Snowfall
from .snow_cover import SnowCover
from .player_silhouette import PlayerSilhouette
from .navigation import NavGrid
from .town_life import StreetLife
from .water import Water, Ripple, water_tile_variant

# How far (per RGB channel) a ground tile's average colour may sit from the
# confirmed water tiles' colour and still count as water art itself. Kept
# tight: the water tileset is a single flat blue, so anything genuinely made
# of water pixels lands well inside this, while grass/dirt tiles are nowhere
# near it. See TMXMap._match_water_tile_gids.
WATER_TILE_COLOR_TOLERANCE = 12

# Rectangles on the "Areas" layer named with this prefix are market squares:
# the player can trade from the bottom bar while in one, but only the goods of
# the booths standing in it.
MARKET_AREA_PREFIX = "Market_Area"

# The rectangle on the "Movements" layer the churchyard ghost haunts (models/ghost.py)
GHOST_ZONE = "Ghost_Churchyard"



class Camera:
    """Handles camera/viewport that follows the player."""
    
    def __init__(self, screen_width: int, screen_height: int) -> None:
        """Initialize the camera.
        
        Args:
            screen_width: Width of the screen in pixels.
            screen_height: Height of the screen in pixels.
        """
        self.x: float = 0.0
        self.y: float = 0.0
        self.screen_width: int = screen_width
        self.screen_height: int = screen_height
        self.zoom: float = MAP_START_ZOOM
    
    def set_zoom(self, zoom: Union[float, int]) -> None:
        """Update current zoom factor.
        
        Args:
            zoom: The new zoom multiplier.
        """
        self.zoom = max(0.1, float(zoom))
    
    def update(self, target_x: float, target_y: float, world_width: float, world_height: float) -> None:
        """Center camera on target (usually player) respecting zoom and map bounds.
        
        Args:
            target_x: Target's X coordinate in world space.
            target_y: Target's Y coordinate in world space.
            world_width: Total width of the world map in world units.
            world_height: Total height of the world map in world units.
        """
        # Calculate scaling factor consistent with tile rendering
        scaled_tile_size = round(TILE_SIZE * self.zoom)
        scale_factor = scaled_tile_size / float(TILE_SIZE)
        
        # Center the camera on the target in pixel space
        half_screen_w = self.screen_width / 2.0
        half_screen_h = self.screen_height / 2.0
        
        # Target position in pixels
        target_px = target_x * scale_factor
        target_py = target_y * scale_factor
        
        # Camera top-left in pixels
        cam_px = target_px - half_screen_w
        cam_py = target_py - half_screen_h
        
        # Map boundaries in pixels
        world_px_w = world_width * scale_factor
        world_px_h = world_height * scale_factor
        
        # Clamp camera to map bounds
        max_px_x = max(0, world_px_w - self.screen_width)
        max_px_y = max(0, world_px_h - self.screen_height)
        
        cam_px = max(0, min(cam_px, max_px_x))
        cam_py = max(0, min(cam_py, max_px_y))
        
        # Convert pixel position back to "world units" for storage and apply()
        self.x = cam_px / scale_factor if scale_factor > 0 else 0
        self.y = cam_py / scale_factor if scale_factor > 0 else 0
    
    def apply(self, x: float, y: float) -> Tuple[float, float]:
        """Convert world coordinates to screen coordinates.
        
        Args:
            x: World X coordinate.
            y: World Y coordinate.
            
        Returns:
            Tuple[float, float]: Position relative to camera on screen.
        """
        # Ensure we use the same scaling logic as the tile renderer
        scaled_tile_size = round(TILE_SIZE * self.zoom)
        scale_factor = scaled_tile_size / float(TILE_SIZE)

        # The camera origin is snapped to whole pixels. Every caller rounds its
        # own result, so a fractional origin would make a standing figurine
        # round differently from the tiles under it from frame to frame - it
        # wiggles by a pixel while the camera pans. Subtracting one shared
        # integer keeps everything on the map fixed against everything else.
        cam_px = round(self.x * scale_factor)
        cam_py = round(self.y * scale_factor)

        return (x * scale_factor - cam_px), (y * scale_factor - cam_py)


class TMXMap:
    """Map class that loads and renders TMX files."""
    
    def __init__(self, tmx_file: str) -> None:
        """Initialize the map from a TMX file.
        
        Args:
            tmx_file: Path to the .tmx file.
        """
        self.tmx_data: pytmx.TiledMap = pytmx.load_pygame(tmx_file, pixelalpha=True)
        self.width: int = self.tmx_data.width
        self.height: int = self.tmx_data.height
        self.tile_size: int = self.tmx_data.tilewidth
        self.scaled_tile_cache: Dict[float, Dict[Any, pygame.Surface]] = {}
        self.houses: List[House] = []
        self.mills: List[Mill] = []
        self.trees: List[Tree] = []
        #: Trees the player has felled (models/tree_felling.py), off the map, by Tiled id, to put back if a save
        #: without them is loaded
        self.felled_trees: Dict[int, Tree] = {}
        #: A tree leaning as it is chopped or falls, set each frame by the felling axe: tree to (angle, opacity)
        self.tree_poses: Dict[Tree, Tuple[float, float]] = {}
        self.lights: List[Light] = []
        self.building_light_groups: Dict[str, BuildingLightGroup] = {}
        self.areas: Dict[str, pygame.Rect] = {}
        self.smoke_emitters: List[SmokeEmitter] = []
        self.fields: List[Field] = []
        self.sheep: List[Sheep] = []
        #: The pen's chickens, made for the flock's looks by dress_chickens; none until then
        self.chickens: List[Chicken] = []
        #: The player's own farm's chickens (models/player_farm.py's FarmOnMap keeps them)
        self.farm_chickens: List[Chicken] = []
        #: Where the chickens' feet may go: the "Chickens" rectangle on the Movements layer, if there is one
        self.chicken_zone: Optional[pygame.Rect] = None
        #: The churchyard ghost (models/ghost.py), if the map has his "Ghost_Churchyard" rectangle
        self.ghost: Optional[Ghost] = None
        #: Where the chickens sleep: the building with a Chicken_capacity (chicken_coop.py), if there is one
        self.chicken_coop: Optional[Coop] = None
        self.npcs: List[NPC] = []
        self.waters: List[Water] = []
        #: Decks over the water, from the "Bridges" object layer.
        self.bridges: List[Bridge] = []
        #: Where the player can fish, from the "Fishing" object layer.
        self.fishing_spots: List[FishingSpot] = []
        # Grid cells covered by water (used for the animated water tile
        # rendering in map_view.py). Rasterized once at load time so the
        # render loop only ever needs an O(1) set lookup per visible tile.
        self.water_tiles: Set[Tuple[int, int]] = set()
        self.water_tile_variant: Dict[Tuple[int, int], int] = {}
        self.water_edge_tiles: Set[Tuple[int, int]] = set()
        self._tile_signature_cache: Dict[int, Optional[Tuple[float, float, float, int]]] = {}
        #: Front doors townsfolk come out of, from the "Doors" object layer.
        self.doors: List[Door] = []
        #: Those who keep to one house (homebody.py), also in npcs.
        self.homebodies: List[Homebody] = []
        # The "Movements" layer's named objects, kept for the homebodies, who
        # are placed only once the grid and the doors are there
        self._movement_objects: Dict[str, Any] = {}

        self._load_houses()
        #: Where the woodhacking is played: the house object named "Stomp"
        self.chopping_stump: Optional[House] = next((h for h in self.houses if h.name == "Stomp"), None)
        #: The harbour cranes' ropes, hooks and loads (crane_hoist.py), one per building whose sprite is a crane
        self.hoists: List[Hoist] = [
            Hoist.on_building(house.name, house.x, house.y, (house.source_image or house.image).get_height(),
                              house.scale if house.source_image is not None else 1.0, HOISTS[house.file_name])
            for house in self.houses if house.file_name in HOISTS and house.image is not None]
        self._load_special_points()
        self._load_trees()
        self._load_fields()
        self._load_lights()
        self._load_areas()
        self._load_smoke()
        self._load_roofs()
        self._load_movements()
        self._load_water()
        self._rasterize_water_tiles()
        self._load_bridges()
        self._load_fishing_spots()
        #: The ground tile layers, drawn in cached chunks (ground_chunks.py)
        self.ground_chunks: GroundChunks = GroundChunks(self)
        self._index_for_drawing()

        # Everything that blocks a walker is parsed by now, so the grid the
        # townsfolk find their way on can be rasterized and the doors placed
        # against it. The townsfolk come first only so that the grid can be
        # told how big a figure it is keeping in sight.
        townsfolk = discover_townsfolk(self.tile_size)
        figure_size = max(
            ((person.sprite_width, person.sprite_height) for person in townsfolk),
            key=lambda size: size[0] * size[1],
            default=None,
        )
        self.nav: NavGrid = NavGrid(self, figure_size)
        self._load_doors()
        self._load_homebodies()
        self._settle_shepherdess()
        # A homebody's door is his: nobody else is sent out of it or into it; nor out of or into
        # a house for the player to buy (institutions/home.py), which stands empty
        taken = {homebody.door.id for homebody in self.homebodies}
        taken |= {door.id for house in self.houses if isinstance(house, Home)
                  for door in getattr(house, "doors", ())}
        self.street_life: StreetLife = StreetLife([door for door in self.doors if door.id not in taken],
                                                  townsfolk, self.nav)
        # They are ordinary NPCs for drawing, clicking and updating; only the
        # decision to send them out is StreetLife's.
        self.npcs.extend(townsfolk)
        self.npcs.extend(self.homebodies)
        # Every NPC opens the gates on their way and shuts them behind them (gate_passing.py); the
        # NavGrid takes no notice of gates, so their routes run through them
        self.gate_keeper: GateKeeper = GateKeeper([house for house in self.houses if isinstance(house, Gate)])
        #: The chicken pen's troughs (trough.py); what is in them is Game's troughs (chicken_troughs.py)
        self.troughs: List[Trough] = [house for house in self.houses if isinstance(house, Trough)]
        #: Who sees to the pen's troughs (pen_keeper.py), or None
        self.pen_keeper: Optional[PenKeeper] = next(
            (homebody for homebody in self.homebodies if isinstance(homebody, PenKeeper)), None)
        if self.pen_keeper is not None:
            self.pen_keeper.tend(self.troughs)
            # ...and fetches the eggs out of the coop's nesting box (chicken_eggs.py)
            if self.chicken_coop is not None:
                self.pen_keeper.fetch_eggs(self.chicken_coop.nest_spot)

        for npc in self.npcs:
            if hasattr(npc, "gate_passing"):
                npc.gate_keeper = self.gate_keeper
        self._load_harvest(townsfolk)

    def _load_harvest(self, townsfolk) -> None:
        """The fields' harvest (harvest.py), its shocks, and the crew who cut them (harvest_crew.py)."""
        #: The shocks of sheaves on the fields, hidden until the harvest reaches them
        self.shocks: List[Shock] = [house for house in self.houses if isinstance(house, Shock)]
        sown = [field for field in self.fields if field.growth is not None and field.plants]
        self.harvest: Harvest = Harvest((field.tmx_id, [(cx, by) for cx, by, _, _ in field.plants])
                                        for field in sown)
        for field in sown:
            field.harvest = self.harvest.fields[field.tmx_id]
        self._assign_shocks(sown)
        self.harvest_crew: HarvestCrew = HarvestCrew(self.harvest, sown, self.shocks, townsfolk,
                                                     GateWays(self.nav))

    def _assign_shocks(self, fields: List[Field]) -> None:
        """Give each shock the field it stands on (or the nearest), and how far its harvest must have got."""
        if not fields:
            return
        for shock in self.shocks:
            left, top, right, bottom = shock.picture_box()
            foot = ((left + right) / 2, bottom - 2)
            on = [field for field in fields if _inside(field.outline, *foot)]
            field = on[0] if on else min(fields, key=lambda f: math.dist(
                foot, (min(max(foot[0], f.x), f.x + f.width), min(max(foot[1], f.y), f.y + f.height))))
            shock.field_id = field.tmx_id
        for field in fields:
            mine = [shock for shock in self.shocks if shock.field_id == field.tmx_id]
            field_harvest = self.harvest.fields[field.tmx_id]
            thresholds = shock_thresholds(field_harvest.plants, field_harvest.order,
                                          [shock.picture_box() for shock in mine])
            for shock, threshold in zip(mine, thresholds):
                shock.threshold = threshold

    def remove_tree(self, tree: Tree) -> None:
        """Take a felled tree off the map: it no longer draws, blocks the way or keeps the farm's builder off."""
        if tree not in self.trees:
            return
        self.trees.remove(tree)
        self.felled_trees[getattr(tree, "tmx_id", id(tree))] = tree
        self.tree_index.discard(tree)
        self.tree_poses.pop(tree, None)

    def set_felled(self, ids) -> None:
        """Make the map's trees match a game's felled ones: those felled taken off, any others put back."""
        ids = set(ids)
        for tree_id, tree in list(self.felled_trees.items()):
            if tree_id not in ids:
                del self.felled_trees[tree_id]
                self.trees.append(tree)
                self.tree_index.restore(tree)
        for tree in list(self.trees):
            if getattr(tree, "tmx_id", None) in ids:
                self.remove_tree(tree)
        self.tree_poses.clear()

    def _index_for_drawing(self) -> None:
        """File the trees, crop sprites and window lights by where they are
        drawn, so the map view only looks at those near it (spatial_index.py).
        Rectangles are in world pixels, a little generous for rounding."""
        self.tree_index: SpatialIndex[Tree] = SpatialIndex()
        for tree in self.trees:
            if tree.image:
                width, height = tree.image.get_size()
                self.tree_index.add(tree, pygame.Rect(int(tree.x) - 2, int(tree.y - height) - 2,
                                                      width + 4, height + 4))
        #: (field, plant number) pairs, the plant's sprite now in field.sprite_placements
        self.crop_index: SpatialIndex[Tuple[Field, int]] = SpatialIndex()
        for field in self.fields:
            if not field.images:
                continue
            # Big enough for the tallest sprite of any stage, so growing never needs filing again
            width = self.tile_size * 1.1
            height = max(image.get_height() * width / image.get_width() for image in field.images)
            # Field.get_sway_sprite turns a copy twice as tall about its root
            reach = math.ceil(math.hypot(width, 2 * height) / 2) + 2
            for number, (centre_x, base_y, _) in enumerate(field.sprite_placements):
                self.crop_index.add((field, number), pygame.Rect(
                    int(centre_x) - reach, int(base_y) - reach, 2 * reach, 2 * reach))
        # Lights are filed with the halo they cast in fog (HALO_GROW), so one just out of view still lights it
        def halo_rect(x: float, y: float, width: float, height: float) -> pygame.Rect:
            grow_x = int(width * (HALO_GROW - 1) / 2) + 4
            grow_y = int(height * (HALO_GROW - 1) / 2) + 4
            return pygame.Rect(int(x) - grow_x, int(y) - grow_y, int(width) + 2 * grow_x, int(height) + 2 * grow_y)
        self.light_index: SpatialIndex[Light] = SpatialIndex()
        for light in self.lights:
            self.light_index.add(light, halo_rect(light.x, light.y, light.width, light.height))
        self.building_light_index: SpatialIndex[BuildingLight] = SpatialIndex()
        for group in self.building_light_groups.values():
            for light in group.lights:
                self.building_light_index.add(light, halo_rect(light.bbox_x, light.bbox_y, light.width, light.height))

    def _load_areas(self) -> None:
        """Load area objects from the 'Areas' object layer."""
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Areas":
                for obj in layer:
                    self.areas[obj.name] = pygame.Rect(obj.x, obj.y, obj.width, obj.height)

    def _load_water(self) -> None:
        """Load polygon water bodies from the 'Water' object layer."""
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Water":
                for obj in layer:
                    if hasattr(obj, 'points') and obj.points:
                        # pytmx has already offset polygon points by the object's
                        # own position, so they are world coordinates as they come
                        # (same as the building lights below). Adding obj.x/obj.y
                        # again would double the offset for any Water object not
                        # sitting at the origin.
                        world_points = [(p.x, p.y) for p in obj.points]
                        self.waters.append(Water(obj.name or "Water", world_points))

    def _load_bridges(self) -> None:
        """Load the bridges from the 'Bridges' object layer (see bridge.py)."""
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Bridges":
                for obj in layer:
                    if not obj.width or not obj.height:
                        print(f"Bridge '{obj.name}' is not a rectangle - left out")
                        continue
                    rect = pygame.Rect(round(obj.x), round(obj.y), round(obj.width), round(obj.height))
                    # A tall one is crossed north to south, its deck measured from the left
                    if rect.height > rect.width:
                        start_key, end_key, across_tiles = 'Deck_left', 'Deck_right', rect.width / self.tile_size
                    else:
                        start_key, end_key, across_tiles = 'Deck_top', 'Deck_bottom', rect.height / self.tile_size
                    self.bridges.append(Bridge(
                        obj.name or "Bridge",
                        rect,
                        float(obj.properties.get(start_key, DEFAULT_RAIL_TILES)),
                        float(obj.properties.get(end_key, across_tiles - DEFAULT_RAIL_TILES)),
                        obj.properties.get('File_name', ''),
                    ))

    def _load_fishing_spots(self) -> None:
        """Load the fishing spots from the 'Fishing' object layer (see fishing_spot.py)."""
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Fishing":
                for obj in layer:
                    if any(water.contains_point(obj.x, obj.y) for water in self.waters):
                        scene = str(obj.properties.get('Scene', '') or 'river').strip()
                        self.fishing_spots.append(FishingSpot(obj.name or "Fishing Spot", obj.x, obj.y, scene))
                    else:
                        print(f"Fishing spot '{obj.name}' is not in the water - left out")
        # A boat moored at a spot is the way to fish there (its Fishing_spot property)
        spots = {spot.name: spot for spot in self.fishing_spots}
        for house in self.houses:
            if house.fishing_spot:
                spot = spots.get(house.fishing_spot)
                if spot is None:
                    print(f"'{house.name}' names the fishing spot '{house.fishing_spot}', which is not on the map")
                else:
                    spot.boat = house

    def fishing_spot_near(self, x: float, y: float) -> Optional[FishingSpot]:
        """The fishing spot within reach of a world point that is fished from the bank, if any;
        a spot with a boat is fished from the boat (its house menu) instead."""
        return next((spot for spot in self.fishing_spots if spot.boat is None and spot.in_reach(x, y)), None)

    def fishing_boat_spot(self, house: Any) -> Optional[FishingSpot]:
        """The fishing spot this building is the boat of, if any."""
        return next((spot for spot in self.fishing_spots if spot.boat is house), None)

    def bridge_at(self, x: float, y: float) -> Optional[Bridge]:
        """The bridge over a world point, if any."""
        for bridge in self.bridges:
            if bridge.covers(x, y):
                return bridge
        return None

    def _rasterize_water_tiles(self) -> None:
        """Compute which grid cells should render the animated water surface.

        A pure cell-*center*-in-polygon test (the original approach) can't
        agree with the hand-placed boundary tiles in the "Ground_Mid" layer:
        those edge/corner tiles are only *partly* water (the rest of the tile
        is cut away via the tile image's own alpha channel), so a cell whose
        centre happens to fall on the land side gets excluded even though the
        tile clearly shows water, while a cell whose centre falls on the
        water side gets the animated surface drawn as a *full* opaque square
        that overshoots the tile's actual (diagonal-cut) water area. Visually
        that showed up as the water effect eating into the grass on one bank
        and stopping short of the art on the other.

        So instead the polygon test is only used to discover, once, which
        Ground_Mid tile ids are actually the map's water tileset (by seeing
        which ids appear on cells the polygon is confident about), widened by
        _match_water_tile_gids to the ids that merely *look* the same (a bank
        tile whose water half never covers a cell centre is invisible to the
        polygon test). Every cell painted with one of those ids — anywhere on
        the map, boundary or interior — then gets the animated surface, and get_masked_water_frame
        (see map_view._draw_animated_water) clips it to that exact tile's own
        alpha shape, so partial edge tiles stay partial instead of being
        rounded up to a full square or dropped entirely.
        """
        ground_mid = None
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledTileLayer) and layer.name == "Ground_Mid":
                ground_mid = layer
                break

        polygon_cells: Set[Tuple[int, int]] = set()
        for water in self.waters:
            rect = water._bounding_rect
            gx0 = max(0, rect.left // self.tile_size)
            gy0 = max(0, rect.top // self.tile_size)
            gx1 = min(self.width - 1, rect.right // self.tile_size)
            gy1 = min(self.height - 1, rect.bottom // self.tile_size)
            for gy in range(int(gy0), int(gy1) + 1):
                for gx in range(int(gx0), int(gx1) + 1):
                    cx = gx * self.tile_size + self.tile_size / 2
                    cy = gy * self.tile_size + self.tile_size / 2
                    if water.contains_point(cx, cy):
                        polygon_cells.add((gx, gy))

        if ground_mid is not None and polygon_cells:
            water_gids: Set[int] = set()
            for (gx, gy) in polygon_cells:
                gid = ground_mid.data[gy][gx]
                if gid:
                    water_gids.add(gid)

            water_gids |= self._match_water_tile_gids(ground_mid, water_gids)

            for gy in range(self.height):
                row = ground_mid.data[gy]
                for gx in range(self.width):
                    if row[gx] in water_gids:
                        self.water_tiles.add((gx, gy))
        else:
            # No Ground_Mid layer (or no water polygons resolved any tile
            # ids) — fall back to the plain polygon test so water still
            # renders, just without sub-tile precision.
            self.water_tiles = polygon_cells

        for (gx, gy) in self.water_tiles:
            self.water_tile_variant[(gx, gy)] = water_tile_variant(gx, gy)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if (gx + dx, gy + dy) not in self.water_tiles:
                    self.water_edge_tiles.add((gx, gy))
                    break

    def _tile_color_signature(self, gid: int) -> Optional[Tuple[float, float, float, int]]:
        """Mean colour of a tile's opaque pixels plus its widest channel spread.

        Sampled on a coarse grid (every 4th pixel) — enough to tell one
        terrain family from another, cheap enough to run over every tile id
        the ground layer uses. Returns None for tiles with (almost) no
        opaque pixels, which carry no usable colour.
        """
        if gid in self._tile_signature_cache:
            return self._tile_signature_cache[gid]

        signature: Optional[Tuple[float, float, float, int]] = None
        image = self.tmx_data.get_tile_image_by_gid(gid)
        if image is not None:
            width, height = image.get_size()
            pixels = pygame.PixelArray(image)
            count = 0
            totals = [0, 0, 0]
            lows = [255, 255, 255]
            highs = [0, 0, 0]
            for y in range(0, height, 4):
                for x in range(0, width, 4):
                    color = image.unmap_rgb(pixels[x, y])
                    if color.a <= 200:
                        continue
                    count += 1
                    for i, channel in enumerate((color.r, color.g, color.b)):
                        totals[i] += channel
                        lows[i] = min(lows[i], channel)
                        highs[i] = max(highs[i], channel)
            pixels.close()
            if count >= 4:
                spread = max(highs[i] - lows[i] for i in range(3))
                signature = (totals[0] / count, totals[1] / count, totals[2] / count, spread)

        self._tile_signature_cache[gid] = signature
        return signature

    def _match_water_tile_gids(self, ground_mid: pytmx.TiledTileLayer, seed_gids: Set[int]) -> Set[int]:
        """Find further water tile ids that look like the confirmed ``seed_gids``.

        The cell-centre-in-polygon seeding in ``_rasterize_water_tiles`` only
        discovers a tile id if at least one cell painted with it has its
        *centre* inside a water polygon. A diagonal bank tile whose water half
        never happens to cover a cell centre anywhere on the map is therefore
        missed entirely, and those cells keep the flat, static tileset art
        while every neighbour animates — the artefact was plainly visible on
        the "grass in the top-right corner" bank tile.

        So the seed ids are additionally matched by appearance: any tile id
        used in the ground layer whose opaque pixels carry the same colour
        (within a small tolerance, and no more varied than the seeds) is the
        same water art, just cut to a different shape.
        """
        seed_signatures = [sig for sig in (self._tile_color_signature(gid) for gid in seed_gids) if sig]
        if not seed_signatures:
            return set()
        max_spread = max(sig[3] for sig in seed_signatures) + WATER_TILE_COLOR_TOLERANCE

        used_gids: Set[int] = set()
        for gy in range(self.height):
            row = ground_mid.data[gy]
            for gx in range(self.width):
                gid = row[gx]
                if gid and gid not in seed_gids:
                    used_gids.add(gid)

        matched: Set[int] = set()
        for gid in used_gids:
            signature = self._tile_color_signature(gid)
            if signature is None or signature[3] > max_spread:
                continue
            if any(
                all(abs(signature[i] - seed[i]) <= WATER_TILE_COLOR_TOLERANCE for i in range(3))
                for seed in seed_signatures
            ):
                matched.add(gid)
        return matched

    def _load_houses(self) -> None:
        """Load house objects from the "Houses" object layer."""
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Houses":
                for obj in layer:
                    # Extract properties
                    file_name = obj.properties.get('File_name', '')
                    # We now allow objects without a file_name (invisible collision boxes)
                        
                    tiles_to_right = int(obj.properties.get('Tiles_to_right', 0))
                    tiles_up = int(obj.properties.get('Tiles_up', 0))
                    collision_to_right = int(obj.properties.get('Collision_to_right', 0))
                    collision_up = int(obj.properties.get('Collision_up', 0))
                    
                    # Optional pixel margins for fine-tuning collision
                    col_margin_right = int(obj.properties.get('Col_margin_right_pixel', 0))
                    col_margin_left = int(obj.properties.get('Col_margin_left_pixel', 0))
                    col_margin_up = int(obj.properties.get('Col_margin_up_pixel', 0))
                    col_margin_down = int(obj.properties.get('Col_margin_down_pixel', 0))
                    has_max_inhabitants_property = 'Max_inhabitants' in obj.properties
                    max_inhabitants = int(obj.properties.get('Max_inhabitants', 0))
                    obj_class = getattr(obj, 'type', "") or ""
                    # Every kind draws itself (and its other pictures) at its Scale
                    scale = float(obj.properties.get('Scale', 1.0))
                    
                    if obj_class == "Gate":
                        # A gate in a wall, opened and shut with a click (gate.py)
                        house = Gate(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            tiles_to_right=tiles_to_right,
                            tiles_up=tiles_up,
                            collision_to_right=collision_to_right,
                            collision_up=collision_up,
                            tile_size=self.tile_size,
                            col_margin_right_pixel=col_margin_right,
                            col_margin_left_pixel=col_margin_left,
                            col_margin_up_pixel=col_margin_up,
                            col_margin_down_pixel=col_margin_down,
                            name=obj.name,
                            house_class=obj_class,
                            open_file_name=obj.properties.get('Open_file_name', ''),
                            opens=obj.properties.get('Opens', 'down'),
                            sort_up_pixel=float(obj.properties.get('Sort_up_pixel', 0)),
                            scale=scale,
                        )
                    elif obj_class == "Trough":
                        # A trough in the chicken pen, its picture following what is in it (trough.py)
                        house = Trough(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            tiles_to_right=tiles_to_right,
                            tiles_up=tiles_up,
                            collision_to_right=collision_to_right,
                            collision_up=collision_up,
                            tile_size=self.tile_size,
                            col_margin_right_pixel=col_margin_right,
                            col_margin_left_pixel=col_margin_left,
                            col_margin_up_pixel=col_margin_up,
                            col_margin_down_pixel=col_margin_down,
                            name=obj.name,
                            house_class=obj_class,
                            scale=scale,
                        )
                        # What the pen's keeper fills it with when it runs dry (npcs/pen_keeper.py)
                        house.keeper_fills = obj.properties.get('Keeper_fills', house.keeper_fills)
                    elif obj_class == "Shock":
                        # A shock of sheaves, standing only from the harvest until it is cleared (shock.py)
                        house = Shock(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            tiles_to_right=tiles_to_right,
                            tiles_up=tiles_up,
                            collision_to_right=collision_to_right,
                            collision_up=collision_up,
                            tile_size=self.tile_size,
                            col_margin_right_pixel=col_margin_right,
                            col_margin_left_pixel=col_margin_left,
                            col_margin_up_pixel=col_margin_up,
                            col_margin_down_pixel=col_margin_down,
                            name=obj.name,
                            house_class=obj_class,
                            scale=scale,
                        )
                    elif obj.name.startswith("Church"):
                        house = Church(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            tiles_to_right=tiles_to_right,
                            tiles_up=tiles_up,
                            collision_to_right=collision_to_right,
                            collision_up=collision_up,
                            tile_size=self.tile_size,
                            col_margin_right_pixel=col_margin_right,
                            col_margin_left_pixel=col_margin_left,
                            col_margin_up_pixel=col_margin_up,
                            col_margin_down_pixel=col_margin_down,
                            max_inhabitants=max_inhabitants,
                            has_max_inhabitants_property=has_max_inhabitants_property,
                            name=obj.name,
                            house_class=obj_class,
                            scale=scale
                        )
                    elif obj.name.startswith("Townhall"):
                        house = Town(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            tiles_to_right=tiles_to_right,
                            tiles_up=tiles_up,
                            collision_to_right=collision_to_right,
                            collision_up=collision_up,
                            tile_size=self.tile_size,
                            col_margin_right_pixel=col_margin_right,
                            col_margin_left_pixel=col_margin_left,
                            col_margin_up_pixel=col_margin_up,
                            col_margin_down_pixel=col_margin_down,
                            max_inhabitants=max_inhabitants,
                            has_max_inhabitants_property=has_max_inhabitants_property,
                            name=obj.name,
                            house_class=obj_class,
                            scale=scale
                        )
                    elif "Market" in obj.name:
                        house = Market(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            tiles_to_right=tiles_to_right,
                            tiles_up=tiles_up,
                            collision_to_right=collision_to_right,
                            collision_up=collision_up,
                            tile_size=self.tile_size,
                            col_margin_right_pixel=col_margin_right,
                            col_margin_left_pixel=col_margin_left,
                            col_margin_up_pixel=col_margin_up,
                            col_margin_down_pixel=col_margin_down,
                            max_inhabitants=max_inhabitants,
                            has_max_inhabitants_property=has_max_inhabitants_property,
                            name=obj.name,
                            house_class=obj_class,
                            scale=scale
                        )
                    elif obj.name.startswith("Mill"):
                        house = Mill(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            tiles_to_right=tiles_to_right,
                            tiles_up=tiles_up,
                            collision_to_right=collision_to_right,
                            collision_up=collision_up,
                            tile_size=self.tile_size,
                            col_margin_right_pixel=col_margin_right,
                            col_margin_left_pixel=col_margin_left,
                            col_margin_up_pixel=col_margin_up,
                            col_margin_down_pixel=col_margin_down,
                            max_inhabitants=max_inhabitants,
                            has_max_inhabitants_property=has_max_inhabitants_property,
                            name=obj.name,
                            house_class=obj_class,
                            scale=scale
                        )
                        self.mills.append(house)
                    elif obj.name.startswith("Well"):
                        house = Well(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            tiles_to_right=tiles_to_right,
                            tiles_up=tiles_up,
                            collision_to_right=collision_to_right,
                            collision_up=collision_up,
                            tile_size=self.tile_size,
                            col_margin_right_pixel=col_margin_right,
                            col_margin_left_pixel=col_margin_left,
                            col_margin_up_pixel=col_margin_up,
                            col_margin_down_pixel=col_margin_down,
                            max_inhabitants=max_inhabitants,
                            has_max_inhabitants_property=has_max_inhabitants_property,
                            name=obj.name,
                            house_class=obj_class,
                            scale=scale
                        )
                    elif obj.name.startswith("Bank"):
                        house = Bank(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            tiles_to_right=tiles_to_right,
                            tiles_up=tiles_up,
                            collision_to_right=collision_to_right,
                            collision_up=collision_up,
                            tile_size=self.tile_size,
                            col_margin_right_pixel=col_margin_right,
                            col_margin_left_pixel=col_margin_left,
                            col_margin_up_pixel=col_margin_up,
                            col_margin_down_pixel=col_margin_down,
                            max_inhabitants=max_inhabitants,
                            has_max_inhabitants_property=has_max_inhabitants_property,
                            name=obj.name,
                            house_class=obj_class,
                            scale=scale
                        )
                    elif obj.properties.get('Buy_type') == 'Home':
                        # A house the player may buy to live in (institutions/home.py)
                        house = Home(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            tiles_to_right=tiles_to_right,
                            tiles_up=tiles_up,
                            collision_to_right=collision_to_right,
                            collision_up=collision_up,
                            tile_size=self.tile_size,
                            col_margin_right_pixel=col_margin_right,
                            col_margin_left_pixel=col_margin_left,
                            col_margin_up_pixel=col_margin_up,
                            col_margin_down_pixel=col_margin_down,
                            max_inhabitants=max_inhabitants,
                            has_max_inhabitants_property=has_max_inhabitants_property,
                            name=obj.name,
                            house_class=obj_class,
                            buy_price=int(obj.properties.get('Buy_price', 0)),
                            buy_unlock=str(obj.properties.get('Buy_unlock', 'buy_buildings')),
                            tmx_id=int(obj.id),
                            scale=scale,
                        )
                    elif obj.properties.get('Buy_type') is not None:
                        house = Warehouse(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            tiles_to_right=tiles_to_right,
                            tiles_up=tiles_up,
                            collision_to_right=collision_to_right,
                            collision_up=collision_up,
                            tile_size=self.tile_size,
                            col_margin_right_pixel=col_margin_right,
                            col_margin_left_pixel=col_margin_left,
                            col_margin_up_pixel=col_margin_up,
                            col_margin_down_pixel=col_margin_down,
                            max_inhabitants=max_inhabitants,
                            has_max_inhabitants_property=has_max_inhabitants_property,
                            name=obj.name,
                            house_class=obj_class,
                            buy_price=int(obj.properties.get('Buy_price', 0)),
                            buy_slots=int(obj.properties.get(
                                'Buy_slots', int(obj.properties.get('Buy_storage', 0)) // SLOT_SIZE)),
                            buy_slot_size=int(obj.properties.get('Buy_slot_size', SLOT_SIZE)),
                            buy_type=str(obj.properties.get('Buy_type', 'Warehouse')),
                            buy_unlock=str(obj.properties.get('Buy_unlock', 'buy_buildings')),
                            tmx_id=int(obj.id),
                            scale=scale,
                        )
                    else:
                        house = House(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            tiles_to_right=tiles_to_right,
                            tiles_up=tiles_up,
                            collision_to_right=collision_to_right,
                            collision_up=collision_up,
                            tile_size=self.tile_size,
                            col_margin_right_pixel=col_margin_right,
                            col_margin_left_pixel=col_margin_left,
                            col_margin_up_pixel=col_margin_up,
                            col_margin_down_pixel=col_margin_down,
                            max_inhabitants=max_inhabitants,
                            has_max_inhabitants_property=has_max_inhabitants_property,
                            name=obj.name,
                            house_class=obj_class,
                            scale=scale,
                        )
                    # A passage through the building (an archway): two collision boxes either side
                    house.set_collision_gap(float(obj.properties.get('Col_gap_left_pixel', 0)),
                                            float(obj.properties.get('Col_gap_width_pixel', 0)))
                    house.display_name = obj.properties.get('Display_name', '')
                    house.tavern_class = str(obj.properties.get('Tavern', '')).strip().lower()
                    house.epitaph = str(obj.properties.get('Epitaph', '')).strip()
                    if house.epitaph and not house.display_name:
                        house.display_name = 'Gravestone'
                    house.fishing_spot = str(obj.properties.get('Fishing_spot', '')).strip()
                    house.afloat = bool(obj.properties.get('Afloat', False))
                    # The building's inside, if it has one: assets/interiors/<name>/ (models/interior/)
                    house.interior = str(obj.properties.get('Interior', '')).strip()
                    coop = Coop.from_house(house, obj.properties)
                    if coop is not None and self.chicken_coop is None:
                        self.chicken_coop = coop
                    self.houses.append(house)

    def _load_trees(self) -> None:
        """Load tree objects from the "Trees" object layer."""
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Trees":
                for obj in layer:
                    file_name = obj.properties.get('File_name', '')
                    stem_position = float(obj.properties.get('Stem_Position', 0.0))
                    stem_thick = float(obj.properties.get('Stem_Thick', 0.0))
                    # Optional; Tiled's preview tiles always show the sprite
                    # at its own size
                    scale = float(obj.properties.get('Scale', 1.0))
                    
                    if file_name:
                        tree = Tree(
                            x=obj.x,
                            y=obj.y,
                            file_name=file_name,
                            stem_position=stem_position,
                            stem_thick=stem_thick,
                            tile_size=self.tile_size,
                            scale=scale,
                            broadleaf=getattr(obj, 'type', None) == "Broadleaf_Tree",
                        )
                        tree.tmx_id = obj.id   # which one, for the trees the player fells (set_felled)
                        self.trees.append(tree)

    def _load_fields(self) -> None:
        """Load field objects from the 'Fields' object layer."""
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Fields":
                for obj in layer:
                    points = getattr(obj, "points", None)
                    if points:
                        # A polygon field: its bounds stand in for the rectangle
                        outline = [(p[0], p[1]) for p in points]
                        xs, ys = [p[0] for p in outline], [p[1] for p in outline]
                        x, y, width, height = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
                    else:
                        outline = None
                        x, y, width, height = obj.x, obj.y, obj.width, obj.height
                    field = Field(x=x, y=y, width=width, height=height, name=obj.name, outline=outline,
                                  tmx_id=obj.id, properties=dict(getattr(obj, "properties", {}) or {}))
                    self.fields.append(field)

    def _load_lights(self) -> None:
        """Load light objects from the 'Lights' object layer.
        
        Loads two types of lights:
        1. 'Light_rectangle' - Individual rectangular window lights
        2. Polygons - window lights shaped by hand for big buildings with
           arched or pointed windows ('Townhall', 'Church', 'Guildhall'), one
           group per name, switched on and off together
        """
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Lights":
                for obj in layer:
                    # Load regular rectangular lights
                    if obj.name == "Light_rectangle":
                        light = Light(
                            x=obj.x,
                            y=obj.y,
                            width=obj.width,
                            height=obj.height,
                            tile_size=self.tile_size
                        )
                        self.lights.append(light)
                        
                        # Find the house that contains this light
                        # A light is "in" a house if its center is within the house's collision_rect
                        # (We use collision_rect as a proxy for the house bounds on the map)
                        light_center_x = obj.x + obj.width / 2
                        light_center_y = obj.y + obj.height / 2
                        
                        owner = self._light_owner(light_center_x, light_center_y)
                        if owner is not None:
                            owner.associated_lights.append(light)
                    
                    # Load polygon lights for buildings
                    elif obj.name and hasattr(obj, 'points'):
                        # pytmx provides absolute coordinates in Point named tuples
                        # Convert to relative coordinates (relative to obj.x, obj.y)
                        polygon_points = [(p.x - obj.x, p.y - obj.y) for p in obj.points]
                        
                        building_light = BuildingLight(
                            x=obj.x,
                            y=obj.y,
                            polygon_points=polygon_points,
                            building_name=obj.name,
                            tile_size=self.tile_size
                        )
                        
                        # Create or get the group for this building
                        if obj.name not in self.building_light_groups:
                            self.building_light_groups[obj.name] = BuildingLightGroup(obj.name)
                        
                        self.building_light_groups[obj.name].add_light(building_light)
    
    def _light_owner(self, x: float, y: float) -> Optional['House']:
        """The house a window light at world x, y belongs to.

        The one whose sprite is drawn frontmost there, painted pixels only:
        where houses stand one behind another, the window shows on the one in
        front. A light on no sprite falls back to the old rule: windows sit
        above the collision rect (the base of the house), so a light counts
        as in a house when its X is within the rect and its Y within 5 tiles
        above it, and where those zones overlap -- a building across the
        street reaches up past it -- the nearest base below it.
        """
        painted = []
        for house in self.houses:
            image = house.image
            if image is None:
                continue
            px, py = int(x - house.x), int(y - (house.y - image.get_height()))
            if 0 <= px < image.get_width() and 0 <= py < image.get_height() and image.get_at((px, py)).a > 0:
                painted.append(house)
        if painted:
            return max(painted, key=lambda h: h.y_sort)   # drawn last, so seen
        candidates = [
            house for house in self.houses
            if (house.collision_rect.left <= x <= house.collision_rect.right and
                house.collision_rect.top - house.tile_size * 5 <= y <= house.collision_rect.bottom)
        ]
        return min(candidates, key=lambda h: h.collision_rect.bottom) if candidates else None

    def _load_roofs(self) -> None:
        """The roofs, polygons on the 'Roofs' object layer: the only part of a building rain splashes on.

        Those of type `Hole` are where a roof is open, cut from the roofs named after the same building.
        """
        roofs, holes = [], []
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Roofs":
                for obj in layer:
                    if getattr(obj, 'points', None):
                        points = [(p.x, p.y) for p in obj.points]   # already world points, as for water
                        (holes if obj.type == 'Hole' else roofs).append((obj.name or '', points))
        shapes = match_holes(roofs, holes)
        self.roofs: Roofs = Roofs(self.houses, shapes)
        self.roof_snow: RoofSnow = RoofSnow(shapes)   # the roofs white in a snowy winter

    def _load_smoke(self) -> None:
        """Load Smoke objects from the 'Smoke' object layer and create SmokeEmitters."""
        import re
        house_y_sort = {h.name: h.y for h in self.houses}

        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Smoke":
                for obj in layer:
                    m = re.match(r'Smoke_(House_\d+)', obj.name)
                    if not m:
                        continue
                    house_name = m.group(1)
                    y_sort = house_y_sort.get(house_name, obj.y + obj.height)
                    self.smoke_emitters.append(SmokeEmitter(
                        outlet_x=obj.x,
                        outlet_y=obj.y + obj.height,  # bottom edge = chimney mouth
                        outlet_width=obj.width,
                        y_sort=y_sort,
                    ))

    def _load_special_points(self) -> None:
        """Parse the 'Special' object layer and assign named pivot points to mills."""
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Special":
                for obj in layer:
                    if obj.name == "Mill_Blades":
                        for mill in self.mills:
                            mill.set_blade_pivot(obj.x, obj.y, float(obj.properties.get('Scale', 1.0)))

    def _load_doors(self) -> None:
        """Parse the "Doors" object layer into :class:`Door` objects.

        Each object is a point on a doorway; its Tiled name says which way a
        person faces walking out of it. A door with nowhere usable to step out
        to is dropped rather than left for a walker to get stuck in or vanish
        at, and says so, since that is a thing to fix in Tiled.
        """
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Doors":
                for obj in layer:
                    door = Door(obj.id, obj.name or "", obj.x, obj.y,
                                self.tile_size, self.nav, self.is_standable)
                    if door.is_usable:
                        self.doors.append(door)
                        self._attach_door_to_house(door)
                    else:
                        print(f"Door {obj.id} at ({obj.x:.0f}, {obj.y:.0f}) has nowhere "
                              f"to step out to and will not be used: the way out is "
                              f"blocked, or a walker would stand hidden behind something. "
                              f"Move the point in Tiled to use it.")

    def _load_homebodies(self) -> None:
        """Settle everyone whose profile names a home (homebody.py) at that building.

        His door is the building's first on the "Doors" layer, his yard and
        walks are his objects on the "Movements" layer (``<prefix>_Yard``,
        ``<prefix>_Walk...``), and the ways between them are worked out on the
        grid here, once. Someone whose building or door is not found is left
        out, and says so.
        """
        for homebody in discover_homebodies(self.tile_size):
            house = next((h for h in self.houses if h.name == homebody.home_name), None)
            doors = getattr(house, "doors", None) if house is not None else None
            if not doors:
                print(f"{homebody.name}: no building '{homebody.home_name}' with a usable door; left out")
                continue
            prefix = homebody.tiled_prefix
            yard_obj = self._movement_objects.get(f"{prefix}_Yard")
            yard = self._movement_path(yard_obj) if yard_obj is not None else None
            walks = [(obj.x, obj.y) for name, obj in sorted(self._movement_objects.items())
                     if name.startswith(f"{prefix}_Walk")]
            homebody.settle(doors[0], yard, walks, self._homebody_route)
            self.homebodies.append(homebody)

    def _settle_shepherdess(self) -> None:
        """Give the shepherdess her round in the fold and her way there from her door, for the days
        she keeps the flock instead of her stall (lost_sheep.py): the ``Shepherdess_Fold`` polygon on
        the "Movements" layer, and a way from it to where her way home ends, worked out on the grid
        once (through the fold's gate, which she opens and shuts behind her)."""
        shepherdess = next((npc for npc in self.npcs if isinstance(npc, TraderShepherdess)), None)
        round_obj = self._movement_objects.get(SHEPHERDESS_ROUND)
        if shepherdess is None or round_obj is None or shepherdess.homeway is None:
            return
        fold_round = self._movement_path(round_obj)
        if fold_round is None:
            return
        door = shepherdess.homeway.points[-1]
        start = fold_round.position_at(fold_round.closest_distance(door))
        route = self._homebody_route(start, door)
        if not route:
            print("The shepherdess: no way from the fold to her door; she keeps her stall")
            return
        shepherdess.set_fold(fold_round, PatrolPath([start] + list(route[1:]), closed=False))

    def _homebody_route(self, start: Tuple[float, float],
                        goal: Tuple[float, float]) -> Optional[List[Tuple[float, float]]]:
        """A homebody's way between two points: straight where it is clear, else
        round by the grid (whose route runs by the cells' centres, so a short
        step would zig-zag)."""
        if self.nav.has_line_of_sight(start, goal) or self._short_and_clear(start, goal):
            return [start, goal]
        return self.nav.find_route(start, goal)

    def _short_and_clear(self, start: Tuple[float, float], goal: Tuple[float, float],
                         max_tiles: float = 3.0) -> bool:
        """Whether a short hop (a doorstep's to the yard) can be walked straight: every
        point of it standable. The grid's line of sight asks for room round the line,
        which a doorstep tucked against its wall never has."""
        span = math.dist(start, goal)
        if span > max_tiles * self.tile_size:
            return False
        samples = max(1, int(span / 2))
        return all(self.is_standable(start[0] + (goal[0] - start[0]) * i / samples,
                                     start[1] + (goal[1] - start[1]) * i / samples)
                   for i in range(samples + 1))

    def _attach_door_to_house(self, door: Door) -> None:
        """Tell the building a door belongs to that it has that door.

        A doorway is drawn on the wall, so its point lies inside the
        building's own collision box and in no other -- that containment is
        the whole connection. It is what lets a knock at the front door reach
        the people who live behind it.

        Args:
            door: The door to hand over to its building.
        """
        for house in self.houses:
            if house.collision_rect.collidepoint(door.threshold):
                house.doors.append(door)
                return

    def update_hoists(self, dt: float, view: pygame.Rect, moment: datetime.datetime, wind: float,
                      storm: float, rain: float) -> None:
        """Move the cranes' hoists on (each frame the map runs); view is the world part in sight."""
        sun = sun_hour(moment)
        working = working_hours(sun, storm, rain)
        day = WORK_FROM <= sun < WORK_TO
        for hoist in self.hoists:
            left, top, right, bottom = hoist.area()
            seen = view.colliderect(pygame.Rect(left, top, right - left, bottom - top))
            hoist.update(dt, seen, working, day, wind)

    def update_ghost(self, dt: float, moment: datetime.datetime, fog: float,
                     player: Optional[Tuple[float, float]] = None) -> None:
        """Move the churchyard ghost on (each frame the map runs): he comes and goes with the night and fog,
        and the player's feet (`player`) walking through him lay him for the night."""
        if self.ghost is not None:
            # A night is named by the day it began on: noon to noon, so it never splits at midnight
            night = (moment - datetime.timedelta(hours=12)).date()
            self.ghost.update(dt, sun_hour(moment), fog, player, night)

    def update_mills(self, dt: float) -> None:
        """Advance blade rotation for all mills (call once per frame when not paused)."""
        for mill in self.mills:
            mill.update_blades(dt)

    # Traders placed from the "Movements" layer. Each class names its Tiled
    # objects through TILED_PREFIX (see Trader), so adding a trader is drawing
    # his shapes in Tiled and adding his class here. Classes naming the same
    # shapes share the one stall and take turns at it (see StallRota).
    TRADER_TYPES: Tuple[type, ...] = (
        TraderAlewife,
        TraderBlacksmith,
        TraderButcher,
        TraderChandler,
        TraderFarmer,
        TraderFisherman,
        TraderHerbalist,
        TraderPotter,
        TraderSalter,
        TraderShepherdess,
        TraderStonemason,
        TraderTanner,
        TraderVintner,
        TraderWeaver,
        TraderWoodcutter,
    )

    def _load_movements(self) -> None:
        """Load NPC movement zones from the 'Movements' object layer.

        Sheep take a rectangle (they only wander left and right inside it),
        an optional ``Wool`` property (``brown``, ``white`` or ``dark``) and
        an optional ``Name`` (the black one is Flip, of lost_sheep.py).
        Traders take a polygon or polyline around their stall, which they walk
        along, plus an optional way home. Where several traders name the same
        shapes they are put on one rota, which sends one of them out a day.
        """
        objects_by_name: Dict[str, Any] = {}
        for layer in self.tmx_data.visible_layers:
            if isinstance(layer, pytmx.TiledObjectGroup) and layer.name == "Movements":
                for obj in layer:
                    if obj.name == "Sheep":
                        # A "Wool" property picks the fleece; without one every
                        # second sheep is white, so the flock is not all alike
                        default = "white" if len(self.sheep) % 2 else "brown"
                        wool = str(obj.properties.get("Wool", default)).lower()
                        name = str(obj.properties.get("Name", "") or "")
                        self.sheep.append(
                            Sheep(obj.x, obj.y, obj.width, obj.height, self.tile_size, wool, name)
                        )
                    elif obj.name == "Chickens":
                        # The pen the chickens wander about in, freely (chicken.py)
                        self.chicken_zone = pygame.Rect(round(obj.x), round(obj.y),
                                                        round(obj.width), round(obj.height))
                    elif obj.name:
                        objects_by_name[obj.name] = obj
        self._movement_objects = objects_by_name
        # The churchyard ghost, out on foggy nights (models/ghost.py), where its rectangle is drawn
        zone = self.movement_rect(GHOST_ZONE)
        # he keeps to where a person could stand and goes round the graves by the grid, built after this
        self.ghost: Optional[Ghost] = Ghost(
            (zone.x, zone.y, zone.w, zone.h), standable=self.is_standable,
            route=lambda start, goal: self.nav.find_route(start, goal)) if zone else None

        stalls: Dict[str, List[Trader]] = {}
        for trader_class in self.TRADER_TYPES:
            trader = self._load_trader(trader_class, objects_by_name)
            if trader is not None:
                stalls.setdefault(trader_class.TILED_PREFIX, []).append(trader)
        for sharers in stalls.values():
            if len(sharers) > 1:
                # The rota hands itself to its traders; they are what holds it.
                StallRota(sharers)

    def _movement_path(self, obj: Any) -> Optional[PatrolPath]:
        """Build a walkable path from a Tiled polygon or polyline.

        Args:
            obj: The Tiled object.

        Returns:
            The path, or None if the object has no usable shape.
        """
        points = getattr(obj, "points", None)
        if not points:
            return None
        # Optional "margin" property on the Tiled object, in tiles: how far to
        # keep the walker off the polygon's own edges. Movement polygons are
        # traced along whole tiles, so without it he brushes the stall he is
        # standing at.
        margin = float(obj.properties.get("margin", 0.0)) * self.tile_size
        path = PatrolPath(points, closed=getattr(obj, "closed", True), margin=margin)
        return path if path else None

    def _load_trader(self, trader_class: Any,
                     objects_by_name: Dict[str, Any]) -> Optional[Trader]:
        """Create one trader from his Tiled objects and send him to work.

        Args:
            trader_class: The Trader subclass to instantiate.
            objects_by_name: The "Movements" layer's objects, keyed by name.

        Returns:
            The trader placed on the map, or None if his stall is not drawn.
        """
        prefix = trader_class.TILED_PREFIX
        stall = objects_by_name.get(f"{prefix}_Market_Stall")
        if stall is None:
            return None

        trader = trader_class(stall.x, stall.y, self.tile_size)
        market = next(
            (house for house in self.houses
             if isinstance(house, Market) and house.name == trader_class.MARKET_NAME),
            None,
        )
        if market is not None:
            market.traders.append(trader)
        stall_path = self._movement_path(stall)
        if stall_path is None:
            # A plain point or rectangle: he simply stands there.
            trader.market = market
            trader.place_feet(stall.x, stall.y)
            self.npcs.append(trader)
            return trader
        trader.set_workplace(stall_path, market)

        homeway_path = objects_by_name.get(f"{prefix}_Homeway_Path")
        home_path = self._movement_path(homeway_path) if homeway_path is not None else None
        if home_path is not None:
            start = objects_by_name.get(f"{prefix}_Homeway_Start")
            end = objects_by_name.get(f"{prefix}_Homeway_End")
            start_point = (start.x, start.y) if start is not None else home_path.points[0]
            end_point = (end.x, end.y) if end is not None else home_path.points[-1]
            # Step off the stall where it comes closest to the start point, then
            # follow the drawn path the short way round to the front door.
            stall_exit = stall_path.position_at(stall_path.closest_distance(start_point))
            route = [stall_exit, start_point] + home_path.points_between(
                home_path.closest_distance(start_point),
                home_path.closest_distance(end_point),
            ) + [end_point]
            homeway = PatrolPath(route, closed=False)
            if homeway:
                trader.set_homeway(homeway)

        self.npcs.append(trader)
        return trader

    def update_sheep(self, dt: float, player_rect: pygame.Rect = None) -> None:
        """Advance all sheep NPCs (call once per frame when not paused)."""
        for sheep in self.sheep:
            sheep.update(dt, player_rect)

    def dress_chickens(self, hens, now) -> None:
        """Put a chicken for each hen of the flock (models/chickens.py) at a random spot of the pen,
        grown as far as its age at `now`; none without a pen."""
        if self.chicken_zone is None:
            self.chickens = []
            return
        self.chickens = [self._chicken(i, hen, now) for i, hen in enumerate(hens)]

    def _chicken(self, slot: int, hen, now) -> Chicken:
        """The chicken of the flock's `slot`: the first ones as many as the coop holds have a place in it."""
        coop = self.chicken_coop
        return Chicken(self.chicken_zone, self.tile_size, hen, now, coop=coop,
                       has_place=coop is not None and slot < coop.capacity, troughs=self.troughs)

    def sync_chickens(self, hens, now) -> None:
        """Keep the chickens with the flock: one whose hen was replaced gives way to the new chick (at a
        random spot of the pen), the others grow to their age at `now`."""
        if self.chicken_zone is None:
            return
        if len(self.chickens) != len(hens):
            self.dress_chickens(hens, now)
            return
        for i, hen in enumerate(hens):
            if self.chickens[i].hen is not hen:
                self.chickens[i] = self._chicken(i, hen, now)
            else:
                self.chickens[i].grow(now)

    def update_chickens(self, dt: float, player_feet=None, now=None) -> None:
        """Advance the chickens (once per frame when not paused); they run from the player's feet and go in
        for the night by `now`."""
        for chicken in (*self.chickens, *self.farm_chickens):
            chicken.update(dt, player_feet, now)

    def update_npcs(self, dt: float, current_time: datetime.datetime) -> None:
        """Advance all human NPCs (call once per frame when not paused)."""
        self.street_life.update(dt, current_time)
        self.harvest_crew.update(current_time)
        for npc in self.npcs:
            npc.update(dt, current_time)

    def update_fields(self, dt: float) -> None:
        """Advance wind animation for all fields (call once per frame)."""
        for field in self.fields:
            field.update(dt)

    def update_crops(self, now: datetime.datetime) -> None:
        """Let the crops grow to where the calendar has them at `now` (on starting or loading, then once a game hour)."""
        for field in self.fields:
            field.update_growth(now)
        self.harvest_crew.refresh_shocks(now)

    def update_smoke(self, dt: float, current_time: datetime.datetime) -> None:
        """Advance all smoke emitters (call once per frame when not paused)."""
        for emitter in self.smoke_emitters:
            emitter.update(dt, current_time)

    def update_lights(self, current_time: datetime.datetime) -> None:
        """Update all lights (flicker, on/off state)."""
        # Update individual house lights
        for light in self.lights:
            light.update(current_time)
        
        # Update building light groups (handles timing and individual light flicker)
        for group in self.building_light_groups.values():
            group.update(current_time)

    def goods_at_market_area(self, area_name: str) -> Set[str]:
        """The goods traded at the market booths standing in a market area."""
        area = self.areas.get(area_name)
        if area is None:
            return set()
        return {good for house in self.houses
                if isinstance(house, Market) and area.colliderect(house.collision_rect)
                for good in house.get_trade_options()}

    def markets_selling(self, good_name: str) -> List[Market]:
        """The market booths at which the given good is traded.

        Args:
            good_name: Name of the good.
        """
        return [house for house in self.houses
                if isinstance(house, Market) and good_name in house.get_trade_options()]

    def update_markets(self, current_time: datetime.datetime) -> None:
        """Switch market booths between their open and closed sprites."""
        for house in self.houses:
            if isinstance(house, Market):
                house.update_sprite(current_time)

    def check_object_collision(self, rect: pygame.Rect) -> bool:
        """Check if the given rect collides with any map objects (houses, trees, sheep, or water).

        A sheep on the leash does not block: it is right behind whoever leads it."""
        if self.check_scenery_collision(rect):
            return True
        for sheep in self.sheep:
            if not sheep.leashed and sheep.collision_rect.colliderect(rect):
                return True
        return False

    def sheep_named(self, name: str) -> Optional[Sheep]:
        """The sheep with this name (its Tiled "Name"), or None."""
        return next((sheep for sheep in self.sheep if sheep.name == name), None)

    def movement_rect(self, name: str) -> Optional[pygame.Rect]:
        """A rectangle of the "Movements" layer by its name, in world pixels, or None."""
        obj = self._movement_objects.get(name)
        if obj is None or not getattr(obj, "width", 0) or not getattr(obj, "height", 0):
            return None
        return pygame.Rect(round(obj.x), round(obj.y), round(obj.width), round(obj.height))

    def check_scenery_collision(self, rect: pygame.Rect) -> bool:
        """Check the given rect against everything on the map that never moves.

        The same blockers as :meth:`check_object_collision` minus the sheep,
        for the map data that is worked out once at load time and must not
        depend on where an animal happened to be standing.

        Args:
            rect: The rectangle to test, in world pixels.
        """
        for house in self.houses:
            if rect.collidelist(house.collision_rects) >= 0:
                return True
        for tree in self.trees:
            if tree.collision_rect.colliderect(rect):
                return True
        for bridge in self.bridges:
            if bridge.blocks(rect):
                return True
        # Whatever stands on a bridge deck is not in the water below it
        parts = off_deck_parts(rect, self.bridges) if self.bridges else [rect]
        for water in self.waters:
            for part in parts:
                if water.collides_with_rect(part):
                    return True
        return False

    def is_standable(self, feet_x: float, feet_y: float) -> bool:
        """Whether a figurine standing here would keep clear of the scenery.

        Measured with the same feet box :meth:`MapPlayer.can_move_to` moves
        under, so an NPC stops exactly where the player would -- which, for a
        house, is far enough out that the building never draws over them (a
        house y-sorts on its own top edge, above its collision rect).

        Args:
            feet_x: World X the figure stands at.
            feet_y: World Y the figure stands at.
        """
        collision_height = self.tile_size / 2 - 2
        return not self.check_scenery_collision(pygame.Rect(
            int(round(feet_x - self.tile_size / 2)),
            int(round(feet_y - collision_height)),
            int(self.tile_size),
            int(collision_height),
        ))


    def is_walkable(self, x: int, y: int) -> bool:
        """Check if tile is walkable.
        
        Args:
            x: Grid X coordinate.
            y: Grid Y coordinate.
            
        Returns:
            bool: True if walkable, False otherwise.
        """
        if 0 <= x < self.width and 0 <= y < self.height:
            # Check all layers for a collidable property
            for layer_idx, layer in enumerate(self.tmx_data.visible_layers):
                if isinstance(layer, pytmx.TiledTileLayer):
                    tile_props = self.tmx_data.get_tile_properties(x, y, layer_idx)
                    if tile_props and tile_props.get('collidable'):
                        return False
            return True
        return False
    
    def world_to_grid(self, world_x: float, world_y: float) -> Tuple[int, int]:
        """Convert world pixel coordinates to grid coordinates.
        
        Args:
            world_x: Pixel X coordinate.
            world_y: Pixel Y coordinate.
            
        Returns:
            Tuple[int, int]: Grid coordinates (X, Y).
        """
        return int(world_x) // self.tile_size, int(world_y) // self.tile_size
    
    def grid_to_world(self, grid_x: int, grid_y: int) -> Tuple[int, int]:
        """Convert grid coordinates to world pixel coordinates.
        
        Args:
            grid_x: Grid X coordinate.
            grid_y: Grid Y coordinate.
            
        Returns:
            Tuple[int, int]: Pixel coordinates (X, Y).
        """
        return grid_x * self.tile_size, grid_y * self.tile_size
    
    def _get_scaled_tile(self, gid: int, zoom: float) -> Optional[pygame.Surface]:
        """Retrieve or create a scaled tile image from GID.
        
        Args:
            gid: Tile GID.
            zoom: Current zoom factor.
            
        Returns:
            Optional[pygame.Surface]: Scaled tile surface if it exists.
        """
        zoom_key = round(float(zoom), 3)
        cache = self.scaled_tile_cache.setdefault(zoom_key, {})
        
        if gid not in cache:
            image = self.tmx_data.get_tile_image_by_gid(gid)
            if image:
                target_width = max(1, int(round(image.get_width() * zoom)))
                target_height = max(1, int(round(image.get_height() * zoom)))
                if target_width >= image.get_width() or target_height >= image.get_height():
                    cache[gid] = pygame.transform.scale(image, (target_width, target_height))
                else:
                    cache[gid] = pygame.transform.smoothscale(image, (target_width, target_height))
            else:
                cache[gid] = None
        return cache[gid]



#: The zooms of an interior's view; it opens at the last (docs/interiors.md, the look test)
INTERIOR_ZOOMS: Tuple[float, ...] = (1.5, 1.75, 2.0)


class GameMap:
    """High-level map manager that coordinates all map-related objects."""

    #: The player's seat inside and the clock it last saw (set in __init__; here for a map made without it)
    seated: Optional[SeatedPlayer] = None
    _clock: Optional[datetime.datetime] = None
    
    def __init__(self, view_width: int, view_height: int, hair: Optional[str] = None) -> None:
        """Initialize the game map system.
        
        Args:
            view_width: Width of the map viewport in pixels.
            view_height: Height of the map viewport in pixels.
            hair: The player's hair colour (``figurines/humans/hair.py``), else the artwork's.
        """
        self.view_width = view_width
        self.view_height = view_height
        
        # Initialize camera
        self.camera: Camera = Camera(view_width, view_height)
        self.zoom_levels: List[float] = [0.5, 0.75, 1.0, 1.25, 1.5, 1.75]
        # The two farthest-out levels are hidden: only zooming out with Ctrl held reaches them
        self.min_normal_zoom_index: int = 2
        
        # Determine initial zoom index from constant if possible
        try:
            self.zoom_index: int = self.zoom_levels.index(MAP_START_ZOOM)
        except ValueError:
            self.zoom_index = 1.25  # Default fallback
            
        self.camera.set_zoom(self.zoom_levels[self.zoom_index])
        #: A world point the camera looks at instead of the player, while set
        #: (the build mode's own camera, ui/helper_modules/farm_build_mode.py)
        self.camera_focus: Optional[Tuple[float, float]] = None

        #: The building the player is in (models/interior/), None while out in the town. While inside,
        #: the player's x and y are the interior's own pixels; `town_feet` says where they are in the town.
        self.interior: Optional[InteriorMap] = None
        #: Where the player comes back out: their feet on the door's step and the way they then face
        self.outside_spot: Optional[Tuple[float, float, str]] = None
        #: The interior's own camera and zoom (ui/layout_modules/interior_view.py places it)
        self.interior_camera: Camera = Camera(view_width, view_height)
        self.interior_zoom_index: int = len(INTERIOR_ZOOMS) - 1
        self.interior_camera.set_zoom(INTERIOR_ZOOMS[self.interior_zoom_index])
        #: The seat the player sits on inside, if they sit (models/interior/seats.py); they keep standing where
        #: they were for all but the drawing, and stand up on moving. Not saved.
        self.seated: Optional['SeatedPlayer'] = None
        #: When and where they sat each day, so the townsfolk coming in leave those seats (seated_folk.py)
        self.sitting_log: 'PlayerSitting' = PlayerSitting()
        self._clock: Optional[datetime.datetime] = None
        
        # Load TMX map
        tmx_path = os.path.join('assets', 'tiles', 'Map1.tmx')
        self.tmx_map: TMXMap = TMXMap(tmx_path)
        
        # Initialize map player
        self.map_player: MapPlayer = MapPlayer(
            START_X_POSITION,
            START_Y_POSITION,
            self.tmx_map.tile_size,
            hair=hair or DEFAULT_HAIR,
        )
        # A new game starts with the player's feet on the docks (a save puts them back where they were)
        self.map_player.place_feet(START_X_POSITION, START_Y_POSITION)

        # Transient VFX (e.g. splash ripples from thrown stones) — not part of the
        # static TMX data, so they live on GameMap rather than TMXMap.
        self.ripples: List[Ripple] = []
        # The rain in the air and splashing around the view, as the weather has it
        self.rain: Rainfall = Rainfall()
        # The fog over the view, gathering over the water
        self.fog: Fog = Fog(self.tmx_map.width, self.tmx_map.height, self.tmx_map.water_tiles)
        # Puddles where the ground is open, as wet as the weather has made it
        self.puddles: Puddles = Puddles(self.tmx_map)
        # The ground darkening as it gets wet; its kinds of ground come from the Town Plan
        self.wet_ground: WetGround = WetGround(self.tmx_map.width, self.tmx_map.height)
        # The snow in the air in winter, and lying on the ground; its kinds of ground come from the Town Plan too
        self.snow: Snowfall = Snowfall()
        self.snow_cover: SnowCover = SnowCover(self.tmx_map.width, self.tmx_map.height)
        # A faint outline of the player while a building hides him (player_silhouette.py)
        self.player_silhouette: PlayerSilhouette = PlayerSilhouette()

        # Shared clock driving the water wave flipbook animation (map_view.py).
        self.water_anim_time: float = 0.0

        # What the player has seen so far; a new game has seen nothing yet
        self.map_fog: FogOfWar = FogOfWar(self.tmx_map.width, self.tmx_map.height, self.tmx_map.tile_size)
        self.reveal_around_player()

        # Scales and bakes what the view draws before it is needed (map_warmup.py)
        self.warmup: MapWarmup = MapWarmup(self)
        # An NPC shuts a gate behind him only when nobody stands in it
        self.tmx_map.gate_keeper.bodies = self.gateway_bodies

    # ------------------------------------------------------------------ inside a building

    @property
    def inside(self) -> bool:
        return self.interior is not None

    @property
    def active_map(self) -> Any:
        """The map the player walks on now: the interior they are in, or the town."""
        return self.interior if self.interior is not None else self.tmx_map

    @property
    def town_feet(self) -> Tuple[float, float]:
        """Where the player is in the town: their feet, or while inside the door's step they left from."""
        if self.outside_spot is not None:
            return self.outside_spot[0], self.outside_spot[1]
        return self.map_player.feet

    def enter_interior(self, interior: 'InteriorMap', outside_feet: Tuple[float, float],
                       facing_out: str, door_id: Optional[int] = None) -> None:
        """Put the player inside `interior`, where the town's door `door_id` comes in (its entry if not
        given); they will come back out at `outside_feet` unless they leave by another way."""
        self.outside_spot = (float(outside_feet[0]), float(outside_feet[1]), facing_out)
        self.interior = interior
        self._place_player(*interior.arrival_by(door_id))

    def change_floor(self, interior: 'InteriorMap', arrive: str) -> None:
        """Take the player up or down a stair to another floor of the building they are in, onto its
        Entry point `arrive`; they still come out by the door they went in by."""
        self.interior = interior
        feet, facing = interior.arrival(arrive)
        self._place_player(feet, facing)

    def leave_interior(self, outside: Optional[Tuple[float, float, str]] = None) -> None:
        """Put the player back out on `outside` (feet and facing: the step of the door they walk out by),
        or the step of the door they went in by."""
        self.stand_up()
        if outside is not None:
            self.outside_spot = (float(outside[0]), float(outside[1]), outside[2])
        if self.outside_spot is None:
            self.interior = None
            return
        x, y, facing = self.outside_spot
        self.interior = None
        self.outside_spot = None
        self._place_player((x, y), facing)
        self.follow_camera()
        self.reveal_around_player()

    def sit(self, seat: 'Seat', moment: datetime.datetime) -> None:
        """Sit the player on `seat` of the room they are in, facing its way; they keep their place on the floor."""
        self.stand_up()
        player = self.map_player
        player.set_movement(0.0, 0.0)
        player.stop_footstep_sound()
        if seat.facing in player.animator.frames:
            player.animator.current_direction = seat.facing
        player.sprite = player.animator.get_current_frame()
        player.source_sprite = player.animator.get_current_source_frame()
        self.seated = SeatedPlayer(seat, moment)
        if getattr(self, "sitting_log", None) is None:
            self.sitting_log = PlayerSitting()
        self.sitting_log.sit(seat.room, seat.index, moment)
        self._clock = moment

    def stand_up(self, moment: Optional[datetime.datetime] = None) -> None:
        """The player gets up from their seat, if they sit."""
        if self.seated is None:
            return
        when = moment or self._clock or self.seated.since
        self.sitting_log.stand(self.seated.seat.room, when)
        self.seated = None

    def _place_player(self, feet: Tuple[float, float], facing: str) -> None:
        self.stand_up()
        player = self.map_player
        player.set_movement(0.0, 0.0)
        player.stop_footstep_sound()
        player.place_feet(*feet)
        if facing in player.animator.frames:
            player.animator.current_direction = facing
        player.sprite = player.animator.get_current_frame()
        player.source_sprite = player.animator.get_current_source_frame()
        player.on_zoom_change()

    def interior_to_save(self) -> Optional[Dict[str, Any]]:
        """The save's "interior" block: where inside the player is, and where they come out. None outside."""
        if self.interior is None or self.outside_spot is None:
            return None
        return {"name": self.interior.name, "feet": list(self.map_player.feet),
                "outside": list(self.outside_spot)}

    def restore_interior(self, saved: Optional[Dict[str, Any]]) -> None:
        """Put the player back inside as a save had them; a save without it (or a lost interior) is outside."""
        self.interior = None
        self.outside_spot = None
        if not saved:
            return
        from .interior.interior_map import exists, interior_named
        name = saved.get("name", "")
        if not exists(name):
            return
        interior = interior_named(name)
        x, y, facing = saved["outside"]
        self.enter_interior(interior, (x, y), facing)
        feet = saved.get("feet")
        if feet and interior.is_standable(*feet):
            self.map_player.place_feet(*feet)

    def gateway_bodies(self) -> List[pygame.Rect]:
        """The feet boxes of the player and of everyone out on the map: who may stand in a gateway."""
        tile = self.tmx_map.tile_size
        bodies = [feet_box(self.map_player, tile)]
        bodies += [feet_box(npc, tile) for npc in self.tmx_map.npcs if not getattr(npc, "is_hidden", False)]
        # A sheep on the leash is walked through the gates behind the player
        bodies += [feet_box(sheep, tile) for sheep in self.tmx_map.sheep if sheep.leashed]
        return bodies

    def reveal_around_player(self) -> None:
        """Explore the fog of war around the player's centre."""
        self.map_fog.reveal(self.map_player.x + self.map_player.width / 2.0,
                            self.map_player.y + self.map_player.height / 2.0)

    def restore_map_fog(self, saved: Optional[Dict[str, Any]]) -> None:
        """Take over a save's explored land (None: nothing explored), plus the
        player's surroundings. Call once the player stands where the save left him."""
        self.map_fog.load(saved)
        self.reveal_around_player()

    def add_ripple(self, x: float, y: float, delay: float = 0.0, radius_cap: float = 18.0) -> None:
        self.ripples.append(Ripple(x, y, delay, radius_cap))

    def update_ripples(self, dt: float) -> None:
        self.ripples = [r for r in self.ripples if r.update(dt)]
    
    def handle_zoom(self, direction: int, reveal_hidden: bool = False) -> None:
        """Handle zoom in/out.
        
        Args:
            direction: Positive for zoom in, negative for zoom out.
            reveal_hidden: Allow zooming out to the hidden farthest-out levels (Ctrl held).
        """
        if self.interior is not None:
            # Inside, only the closer zooms (INTERIOR_ZOOMS)
            step = 1 if direction > 0 else -1 if direction < 0 else 0
            self.interior_zoom_index = max(0, min(len(INTERIOR_ZOOMS) - 1, self.interior_zoom_index + step))
            self.interior_camera.set_zoom(INTERIOR_ZOOMS[self.interior_zoom_index])
            self.map_player.on_zoom_change()
            return
        if direction > 0:
            self.zoom_index = min(len(self.zoom_levels) - 1, self.zoom_index + 1)
        elif direction < 0:
            min_index = 0 if reveal_hidden else self.min_normal_zoom_index
            if self.zoom_index > min_index:
                self.zoom_index -= 1
        
        self.camera.set_zoom(self.zoom_levels[self.zoom_index])
        if self.camera_focus is not None:
            self.follow_camera()
        self.map_player.on_zoom_change()
        for animal in (*self.tmx_map.sheep, *self.tmx_map.chickens, *self.tmx_map.farm_chickens):
            animal.on_zoom_change()
        for npc in self.tmx_map.npcs:
            npc.on_zoom_change()
    
    def handle_movement_keys(self, keys: pygame.key.ScancodeWrapper) -> None:
        """Process movement key states.
        
        Args:
            keys: Current keyboard state from pygame.key.get_pressed().
        """
        dx = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            dx -= 1.0
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            dx += 1.0
            
        dy = 0.0
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            dy -= 1.0
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            dy += 1.0
        
        self.map_player.set_movement(dx, dy)
    
    def update(self, dt: float, current_time: datetime.datetime) -> None:
        """Update map state including player and camera.

        Args:
            dt: Delta time in seconds.
            current_time: Current in-game datetime for smoke scheduling.
        """
        if self.interior is not None:
            # Inside only the player moves; the town stands still as when the map is hidden
            self._clock = current_time
            player = self.map_player
            if self.seated is not None and (player.vel_x or player.vel_y):
                self.stand_up(current_time)               # a step gets them up; they walk on next frame
                player.set_movement(0.0, 0.0)
            self.map_player.update(dt, self.interior)
            return
        self.map_player.update(dt, self.tmx_map)
        self.reveal_around_player()
        collision_height = self.map_player.tile_size / 2 - 2
        player_rect = pygame.Rect(
            int(round(self.map_player.x)),
            int(round(self.map_player.y + self.map_player.height - collision_height)),
            int(self.map_player.width),
            int(collision_height),
        )
        self.tmx_map.update_sheep(dt, player_rect)
        self.tmx_map.update_chickens(dt, self.map_player.feet, current_time)
        self.tmx_map.update_npcs(dt, current_time)
        self.tmx_map.update_fields(dt)
        self.tmx_map.update_smoke(dt, current_time)
        self.tmx_map.update_mills(dt)
        self.update_ripples(dt)
        self.water_anim_time += dt
        self.follow_camera()

    def follow_camera(self) -> None:
        """Put the camera over the player, or over ``camera_focus`` while one is set."""
        world_w = self.tmx_map.width * self.tmx_map.tile_size
        world_h = self.tmx_map.height * self.tmx_map.tile_size
        if self.camera_focus is not None:
            camera = self.camera
            camera.update(*self.camera_focus, world_w, world_h)
            # Kept where the camera, held by the map's edges, really looks, so a drag back moves it at once
            scale = round(self.tmx_map.tile_size * camera.zoom) / self.tmx_map.tile_size
            self.camera_focus = (camera.x + camera.screen_width / 2.0 / scale,
                                 camera.y + camera.screen_height / 2.0 / scale)
            return
        self.camera.update(
            self.map_player.x + self.map_player.width / 2.0,
            self.map_player.y + self.map_player.height / 2.0,
            world_w, world_h,
        )
    
    def world_view(self) -> pygame.Rect:
        """The part of the world on screen, in world pixels."""
        camera = self.camera
        tile = self.tmx_map.tile_size
        scale = round(tile * camera.zoom) / tile
        return pygame.Rect(int(camera.x), int(camera.y), int(camera.screen_width / scale) + 1,
                           int(camera.screen_height / scale) + 1)

    def resize_view(self, width: int, height: int) -> None:
        """Update the viewport size when the map view area changes.
        
        Args:
            width: New viewport width.
            height: New viewport height.
        """
        self.view_width = width
        self.view_height = height
        self.camera.screen_width = width
        self.camera.screen_height = height

    def check_player_in_area(self, area_name: str) -> bool:
        """Check if player is currently inside a named area.
        
        Args:
            area_name: The name of the area to check (must exist in tmx_map.areas).
            
        Returns:
            bool: True if player intersects the area.
        """
        if area_name not in self.tmx_map.areas:
            return False
        return self.tmx_map.areas[area_name].colliderect(self._player_feet_rect())

    def market_area_at_player(self) -> Optional[str]:
        """Name of the market area (an area named "Market_Area...") the player is in, if any."""
        if self.interior is not None:
            return None
        feet = self._player_feet_rect()
        for name, rect in self.tmx_map.areas.items():
            if name.startswith(MARKET_AREA_PREFIX) and rect.colliderect(feet):
                return name
        return None

    def _player_feet_rect(self) -> pygame.Rect:
        """The player's collision box (feet area), as MapPlayer.can_move_to uses it."""
        collision_height = self.map_player.tile_size / 2 - 2
        collision_y = self.map_player.y + self.map_player.height - collision_height
        return pygame.Rect(
            int(round(self.map_player.x)),
            int(round(collision_y)),
            int(self.map_player.width),
            int(collision_height)
        )
