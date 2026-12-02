import pygame
import os
import random
from typing import Optional, Dict, List, TYPE_CHECKING
from ..config.constants import KNOCK_VOLUME
from .daylight import sun_hour

if TYPE_CHECKING:
    from .door import Door

class House:
    """Represents a house object on the map."""
    
    def __init__(self, x: float, y: float, file_name: str, 
                 tiles_to_right: int, tiles_up: int,
                 collision_to_right: int, collision_up: int,
                 tile_size: int,
                 name: str = "",
                 house_class: str = "",
                 max_inhabitants: int = 0,
                 has_max_inhabitants_property: bool = False,
                 col_margin_right_pixel: int = 0,
                 col_margin_left_pixel: int = 0,
                 col_margin_up_pixel: int = 0,
                 col_margin_down_pixel: int = 0,
                 scale: float = 1.0):
        """Initialize the house.
        
        Args:
            x: World X coordinate of the bottom-left corner.
            y: World Y coordinate of the bottom-left corner.
            file_name: Filename of the sprite image.
            tiles_to_right: Width of the object in tiles (informational).
            tiles_up: Height of the object in tiles (informational).
            collision_to_right: Width of collision box in tiles.
            collision_up: Height of collision box in tiles.
            tile_size: Size of one tile in pixels.
            name: The name of the object from the map editor.
            col_margin_right_pixel: Extra pixels to add to the right of collision.
            col_margin_left_pixel: Extra pixels to add to the left of collision.
            col_margin_up_pixel: Extra pixels to add to the top of collision.
            col_margin_down_pixel: Extra pixels to add to the bottom of collision.
            scale: Size relative to the sprite, so the same deco can be drawn
                smaller or larger. Grows from the bottom-left corner, and the
                collision box (margins included) grows with it.
        """
        self.x = x
        self.y = y 
        self.file_name = file_name
        self.tiles_to_right = tiles_to_right
        self.tiles_up = tiles_up
        self.collision_to_right = collision_to_right
        self.collision_up = collision_up
        self.tile_size = tile_size
        self.name = name
        self.display_name: str = ""
        #: "low", "middle" or "high" for a tavern (its `Tavern` property in Tiled), else ""
        self.tavern_class: str = ""
        #: A gravestone's inscription, the key of one of models/epitaphs.py's EPITAPHS (its `Epitaph`
        #: property in Tiled), else ""
        self.epitaph: str = ""
        #: The name of its inside (assets/interiors/<name>/), set from Tiled's "Interior"; "" for none
        self.interior: str = ""
        #: A boat's fishing spot, the name of a point on the "Fishing" layer (its `Fishing_spot` property in
        #: Tiled), else "": that spot is then fished from the boat (models/fishing_spot.py)
        self.fishing_spot: str = ""
        #: Whether it lies on the water and bobs and rocks there (its `Afloat` property in Tiled,
        #: models/afloat.py), as a boat does
        self.afloat: bool = False
        self.house_class = house_class
        self.max_inhabitants = max(0, int(max_inhabitants))
        self.has_max_inhabitants_property = bool(has_max_inhabitants_property)
        self.inhabitants = self.max_inhabitants
        self.scale = scale if scale > 0 else 1.0
        
        self.image: Optional[pygame.Surface] = None
        #: The sprite file at full resolution, when it is bigger than drawn
        self.source_image: Optional[pygame.Surface] = None
        self.scaled_image_cache: Dict[float, pygame.Surface] = {}
        
        self._load_image()
        
        # Calculate collision rect
        # The point (x, y) is the bottom-left corner of the image AND the anchor for base collision.
        # Base dimensions in pixels
        base_width = self.collision_to_right * self.tile_size * self.scale
        base_height = self.collision_up * self.tile_size * self.scale
        col_margin_left_pixel *= self.scale
        col_margin_right_pixel *= self.scale
        col_margin_up_pixel *= self.scale
        col_margin_down_pixel *= self.scale
        
        # Apply pixel margins:
        # Left margin adds/removes from the left side (x-axis)
        # Right margin adds/removes from the right side (width)
        # Up margin adds/removes from the top side (y-axis)
        # Down margin adds/removes from the bottom side (y-axis)
        
        final_x = self.x - col_margin_left_pixel
        final_width = base_width + col_margin_left_pixel + col_margin_right_pixel
        final_height = base_height + col_margin_up_pixel + col_margin_down_pixel
        
        # Rect(left, top, width, height)
        # top = (y - base_height) - up_margin
        # which is also: top = y - (base_height + up_margin)
        # but we also have down_margin which pushes the bottom down.
        # bottom = y + down_margin
        # top = bottom - final_height = (y + down_margin) - (base_height + up_margin + down_margin)
        # = y - base_height - up_margin
        
        self.collision_rect = pygame.Rect(
            final_x, 
            (self.y + col_margin_down_pixel) - final_height, 
            final_width, 
            final_height
        )
        #: The rects that block: the collision box, or its two halves either side
        #: of a gap one may walk through (set_collision_gap). collision_rect stays
        #: the whole box, for distances, doors and the town plan.
        self.collision_rects: List[pygame.Rect] = [self.collision_rect]
        self.associated_lights = []
        #: Front doors sitting in this building, filled in by TMXMap once the
        #: "Doors" layer is parsed. Whoever lives behind one lives here.
        self.doors: List['Door'] = []

    def interact_knock(self, game_state) -> None:
        """Handle knocking on the house door.

        Plays a knock, fiddles with the lights at night, and now and then
        brings whoever is in to the door for a moment -- see
        :meth:`StreetLife.answer_knock`.
        """
        # 1. Play random knock sound
        knock_num = random.randint(1, 5)
        sound_name = f"knock_{knock_num}"
        if game_state.game:
            channel = game_state.game.play_sound(sound_name)
            if channel:
                channel.set_volume(KNOCK_VOLUME)

        # 2. Somebody may look out, if anyone is in and the dice agree
        if game_state.game and self.doors:
            game_state.game.game_map.tmx_map.street_life.answer_knock(self)

        # 3. Light interaction if it's night
        hour = sun_hour(game_state.date)
        is_night = hour < 7 or hour > 19

        if is_night and self.associated_lights:
            # Pick a random light
            target_light = random.choice(self.associated_lights)
            
            if target_light.is_on(game_state.date):
                # Turn it off: schedule it to end now
                target_light.is_active_tonight = False
                target_light._surface_cache.clear()
            else:
                # Turn it on: force it active and set timing to include now
                target_light.is_active_tonight = True
                # Set start to way before and end to way after current night cycle
                # This ensures it stays on for the rest of this night
                target_light.start_hour = hour - 0.1
                target_light.end_hour = hour + 5.0 
                target_light._surface_cache.clear()

    def set_collision_gap(self, left_pixel: float, width_pixel: float) -> None:
        """Open a passage through the collision box, as under an archway.

        Args:
            left_pixel: Where the gap starts, in sprite pixels from the
                object's left edge (scaled with the sprite, as the margins are).
            width_pixel: How wide it is, in sprite pixels. 0 leaves the box whole.
        """
        box = self.collision_rect
        if width_pixel <= 0:
            self.collision_rects = [box]
            return
        gap_left = round(self.x + left_pixel * self.scale)
        gap_right = round(self.x + (left_pixel + width_pixel) * self.scale)
        self.collision_rects = [rect for rect in (
            pygame.Rect(box.left, box.top, gap_left - box.left, box.height),
            pygame.Rect(gap_right, box.top, box.right - gap_right, box.height),
        ) if rect.width > 0]

    def _load_image(self) -> None:
        """Load the house image from assets."""
        if not self.file_name:
            return

        image, source = self._load_picture(self.file_name)
        if image is not None:
            self.image, self.source_image = image, source

    def _load_picture(self, file_name: str):
        """One of its pictures in houses/, at its Scale: (picture, full-resolution source or None).

        A sprite drawn at a higher resolution than its world size (Scale below
        1, as an upscaled one is) keeps its source as well, so zooming in
        scales it straight to the screen and its detail shows. (None, None)
        if it cannot be loaded. Every picture of a building (a booth's closed
        one, a gate's open one) goes through here, so they all follow its Scale.
        """
        path = os.path.join('assets', 'map_sprites', 'houses', file_name)
        if not os.path.exists(path) and os.path.exists(path + '.png'):
            path = path + '.png'
        if not os.path.exists(path):
            print(f"House image not found: {path} (original name: {file_name})")
            return None, None
        try:
            image = pygame.image.load(path).convert_alpha()
        except pygame.error as e:
            print(f"Failed to load house image: {path} - {e}")
            return None, None
        if self.scale == 1.0:
            return image, None
        scaled = pygame.transform.smoothscale(image, (
            max(1, round(image.get_width() * self.scale)),
            max(1, round(image.get_height() * self.scale)),
        ))
        return scaled, image if self.scale < 1.0 else None

    def get_scaled_sprite(self, zoom: float) -> Optional[pygame.Surface]:
        """Get the scaled sprite for the current zoom level."""
        if not self.image:
            return None
            
        zoom_key = round(float(zoom), 3)
        if zoom_key not in self.scaled_image_cache:
            original_width = self.image.get_width()
            original_height = self.image.get_height()
            
            target_width = max(1, int(round(original_width * zoom)))
            target_height = max(1, int(round(original_height * zoom)))

            if self.source_image is not None:
                self.scaled_image_cache[zoom_key] = pygame.transform.smoothscale(
                    self.source_image, (target_width, target_height))
            elif target_width >= original_width or target_height >= original_height:
                self.scaled_image_cache[zoom_key] = pygame.transform.scale(self.image, (target_width, target_height))
            else:
                self.scaled_image_cache[zoom_key] = pygame.transform.smoothscale(self.image, (target_width, target_height))
                
        return self.scaled_image_cache[zoom_key]

    @property
    def y_sort(self) -> float:
        """Get the Y coordinate for sorting (render order)."""
        return self.y
