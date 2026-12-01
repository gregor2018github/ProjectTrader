"""Map view module for rendering the game map.

This module handles the visualization of the map on screen, similar to other
UI layout modules like chart_view or depot_view.
"""

import math
import pygame
import pytmx
import datetime
from typing import List, Dict, Any, Sequence, Tuple, TYPE_CHECKING
from .effect_circles import draw_effect_circles
from .drowsy_view import draw_drowsy_view, player_centre
from .leash_view import leash_entry
from .crane_view import crane_entries
from .afloat_view import afloat_pose
from ...models.afloat import motion as afloat_motion
from .quest_marker import draw_quest_marker
from .ghost_view import draw_ghost_mist, ghost_entry, ghost_lights
from .ground_items_view import ground_item_entries
from .farm_eggs_view import farm_egg_entries
from ..helper_modules.building_hammer import draw_teardown_marks
from ..helper_modules.felling_axe import lean_tree
from ...config.colors import *
from ...config.constants import SCREEN_WIDTH, SCREEN_HEIGHT, SIDEBAR_WIDTH
from ..helper_modules.house_click_menu import (
    inject_available_glow_into_queue, inject_hover_effect_into_queue, is_player_near, minigame_host,
    minigame_introduced, woodhacking_available,
)
from ...models.introductions import WOODHACKING
from ...models.pixels import screen_pixel
from ..helper_modules.figurine_talks import waiting_thanks
from ..helper_modules.lost_sheep_talks import can_coax, has_news
from ..helper_modules.figurine_click_menu import get_hovered_map_object, iter_figurines, figurine_screen_pos
from ..helper_modules.water_click_menu import fishing_available
from ..paper import draw_paper
from ...models.fishing_spot import draw_rings
from ...models.figurines.animals.sheep import HEART_DURATION
from ...models.wet_ground import wet_level
from ...models.roof_snow import roof_snow_level
from ...models.fog import halo_margin, halos_show
from ...models.daylight import ambient_light, overcast
from ...models.water import get_water_tile_frames, get_water_edge_overlay_frames, get_masked_water_surface, WATER_FRAME_COUNT, WATER_FRAME_INTERVAL

if TYPE_CHECKING:
    from ...models.map import GameMap, Camera, TMXMap
    from ...game_state import GameState


def draw_map_view(
    screen: pygame.Surface,
    game_map: 'GameMap',
    view_rect: pygame.Rect,
    game_state: 'GameState'
) -> None:
    """Draw the map view within the specified rectangle.

    Args:
        screen: The pygame surface to draw on.
        game_map: The GameMap model instance containing all map data.
        view_rect: The rectangle defining the map viewport area on screen.
        game_state: The current game state.
    """
    # Draw the background frame for the map area
    pygame.draw.rect(screen, SANDY_BROWN, view_rect)
    pygame.draw.rect(screen, DARK_BROWN, view_rect, 2)
    
    # Draw the actual map content area (slightly inset)
    map_content_rect = view_rect.inflate(-10, -10)
    game_state.map_view_rect = map_content_rect     # for the quiet hint along its bottom (ui/map_hint.py)
    pygame.draw.rect(screen, BLACK, map_content_rect)
    
    # Set up clipping rectangle to prevent drawing outside the view
    old_clip = screen.get_clip()
    screen.set_clip(map_content_rect)
    
    # Offset all drawing by view_rect position
    offset_x = map_content_rect.x
    offset_y = map_content_rect.y
    
    # Update camera dimensions to match the view
    game_map.camera.screen_width = map_content_rect.width
    game_map.camera.screen_height = map_content_rect.height
    
    # Render the map layers
    _render_map_layers(screen, game_map.tmx_map, game_map.camera, offset_x, offset_y, game_map.water_anim_time)
    # The ground darker where it is wet, under the bridges, the puddles and everyone
    weather = getattr(game_state.game, "weather", None)
    # The player's pens' ground, trodden and scratched bare by the birds (models/pen_ground.py)
    farm_map = getattr(game_state.game, "farm_map", None)
    if farm_map is not None:
        farm_map.ground.draw(screen, game_map.camera, offset_x, offset_y,
                             wet_level(weather.wetness, weather.rain) if weather else 0.0)
    if weather:
        game_map.wet_ground.draw(screen, game_map.camera, offset_x, offset_y,
                                 wet_level(weather.wetness, weather.rain), game_map.puddles)
        # The snow lying in winter, over the wet ground
        game_map.snow_cover.draw(screen, game_map.camera, offset_x, offset_y, weather.snow_cover)
    _draw_bridges(screen, game_map.tmx_map, game_map.camera, offset_x, offset_y)
    _draw_fishing_spots(screen, game_map.tmx_map, game_map.camera, offset_x, offset_y, game_state)
    # On the way to the uncle's shop, golden rings on its doorstep
    intro = getattr(game_state.game, "intro", None)
    if intro is not None and intro.finding_shop:
        draw_rings(screen, game_map.camera, *intro.shop_spot, offset_x, offset_y, pygame.time.get_ticks() / 1000.0)

    # Update light states
    game_map.tmx_map.update_lights(game_state.date)
    game_map.tmx_map.update_markets(game_state.date)

    # Detect the hovered house or figurine before building the render queue
    paused = game_state.time_level == 1
    active_house_menu = getattr(game_state, "active_house_menu", None)
    if paused:
        hovered = None
        game_state.hover_last_target = None
        game_state.hover_fade_target = None
        game_state.hover_fade_timer = 0
    elif active_house_menu and getattr(game_state, "info_window", None) and getattr(game_state.info_window, "house", None) == active_house_menu:
        # A figurine that fades away (goes indoors) takes its menu with it
        if (is_player_near(game_map.map_player, active_house_menu)
                and not getattr(active_house_menu, "is_hidden", False)):
            hovered = active_house_menu
        else:
            # Trigger fade out for the menu
            game_state.menu_fade_window = game_state.info_window
            game_state.menu_fade_timer = game_state.menu_fade_duration
            game_state.info_window = None
            game_state.active_house_menu = None
            hovered = None
    elif getattr(game_state, 'info_window', None):
        hovered = None
    else:
        mouse_pos = pygame.mouse.get_pos()
        hovered = get_hovered_map_object(mouse_pos, game_map, view_rect)

    if not paused:
        if hovered is not None:
            game_state.hover_last_target = hovered
            game_state.hover_fade_target = None
            game_state.hover_fade_timer = 0
        elif game_state.hover_last_target is not None and game_state.hover_fade_target is None:
            game_state.hover_fade_target = game_state.hover_last_target
            game_state.hover_fade_timer = game_state.hover_fade_duration
            game_state.hover_last_target = None

    # Build render queue for Y-sorting (houses and figurines)
    game_map.tmx_map.roof_snow.begin_frame()
    render_queue = _build_render_queue(game_map, offset_x, offset_y, game_state.date,
                                       halos=bool(weather) and halos_show(weather.fog),
                                       roof_snow=roof_snow_level(weather.snow_cover) if weather else 0.0)
    # The harbour cranes' ropes, hooks, loads and barges (crane_view.py)
    render_queue.extend(crane_entries(game_map, offset_x, offset_y))
    # Goods lying on the ground, such as a felled tree's wood (ground_items_view.py)
    render_queue.extend(ground_item_entries(game_map, offset_x, offset_y))
    # The eggs lying in the pens of the player's farm (farm_eggs_view.py)
    render_queue.extend(farm_egg_entries(game_map, offset_x, offset_y))
    # The player swinging the felling axe, and the chips flying (felling_axe.py)
    axe = getattr(game_state.game, "felling_axe", None)
    if axe is not None:
        axe.queue_entries(render_queue, game_map, offset_x, offset_y)
    # and swinging the building hammer at a plan (building_hammer.py)
    hammer_at_work = getattr(game_state.game, "building_hammer", None)
    if hammer_at_work is not None:
        hammer_at_work.queue_entries(render_queue, game_map, offset_x, offset_y)
    # and the drops thrown up where the bucket's water lands (water_bucket.py)
    water_bucket = getattr(game_state.game, "water_bucket", None)
    if water_bucket is not None:
        water_bucket.queue_entries(render_queue, game_map, offset_x, offset_y)
    # The churchyard ghost on foggy nights, sorted in like a townsperson (ghost_view.py)
    ghost = ghost_entry(getattr(game_map.tmx_map, "ghost", None), game_map.camera, offset_x, offset_y,
                        game_map.tmx_map.tile_size)
    if ghost is not None:
        render_queue.append(ghost)

    # The chopping stump glows softly while today's wood is still to be chopped (not under the mouse);
    # until the old woodcutter has asked the player for a hand, he glows instead
    # Everyone with something for the player (a quest, a talk, a thanks) also wears a marker over their head
    marked = []
    if woodhacking_available(game_state):
        if minigame_introduced(game_state, WOODHACKING):
            glowing = game_map.tmx_map.chopping_stump
        else:
            glowing = minigame_host(game_state, WOODHACKING)
            if glowing is not None and not glowing.is_hidden:
                marked.append(glowing)
        if glowing is not None and glowing is not hovered:
            inject_available_glow_into_queue(render_queue, glowing, game_map.camera)
    # A fishing spot's boat glows, as the other spots' rings spread, while today's fishing is to be done
    if fishing_available(game_state):
        for spot in game_map.tmx_map.fishing_spots:
            if spot.boat is not None and spot.boat is not hovered:
                inject_available_glow_into_queue(render_queue, spot.boat, game_map.camera)
    # So does whoever has a thanks waiting for the player (figurine_talks.py)
    for npc in game_map.tmx_map.npcs:
        if not npc.is_hidden and waiting_thanks(game_state, npc) is not None:
            marked.append(npc)
            if npc is not hovered:
                inject_available_glow_into_queue(render_queue, npc, game_map.camera)
    # And in the quest for her black sheep (models/lost_sheep.py): the shepherdess while she has news,
    # Flip while he is to be coaxed home; the rope while he is led
    quest_map = getattr(game_state.game, "lost_sheep_map", None)
    if quest_map is not None and quest_map.ready:
        her = quest_map.shepherdess
        if her is not None and not her.is_hidden and has_news(game_state, her):
            marked.append(her)
            if her is not hovered:
                inject_available_glow_into_queue(render_queue, her, game_map.camera)
        if quest_map.flip is not hovered and can_coax(game_state, quest_map.flip):
            inject_available_glow_into_queue(render_queue, quest_map.flip, game_map.camera)
        rope = leash_entry(game_map, quest_map, offset_x, offset_y, pygame.time.get_ticks() / 1000.0)
        if rope is not None:
            render_queue.append(rope)

    # Inject hover effect into the queue (before sorting) for proper z-ordering
    inject_hover_effect_into_queue(render_queue, hovered, game_map.camera, offset_x, offset_y)
    if hovered is None and game_state.hover_fade_timer > 0 and game_state.hover_fade_target is not None:
        fade_alpha = game_state.hover_fade_timer / game_state.hover_fade_duration
        inject_hover_effect_into_queue(
            render_queue,
            game_state.hover_fade_target,
            game_map.camera,
            offset_x,
            offset_y,
            alpha_scale=fade_alpha
        )
        game_state.hover_fade_timer -= 1
        if game_state.hover_fade_timer <= 0:
            game_state.hover_fade_target = None
    
    # Sort by Y coordinate and render
    render_queue.sort(key=lambda obj: obj['y_sort'])
    # The puddles go on the ground under everything, mirroring what stands over them
    walkers = [(figurine._get_scaled_sprite(game_map.camera.zoom), *figurine_screen_pos(figurine, game_map.camera),
                figurine.y_sort) for figurine in iter_figurines(game_map)]
    puddle_glows = game_map.puddles.draw(
        screen, game_map.camera, offset_x, offset_y,
        [(sprite, x + offset_x, y + offset_y, depth) for sprite, x, y, depth in walkers], game_state.date)
    # The rain's splashes on the ground, under whoever and whatever stands over them
    if weather:
        game_map.rain.draw_ground(screen, game_map.camera, offset_x, offset_y, weather.wind)
        game_map.snow.draw_ground(screen, game_map.camera, offset_x, offset_y)
    for obj in render_queue:
        flags = obj.get('flags', 0)
        screen.blit(obj['sprite'], screen_pixel(obj['pos']), special_flags=flags)
    
    # Apply day/night cycle lighting (passing rendered Map info to punch holes if needed),
    # darkened further under cloud
    clouds = weather.clouds if weather else 0.0
    storm = weather.storm if weather else 0.0
    # He lights himself where he is still seen after what stands in front of him, and the ground round him
    ambient = _apply_lighting(screen, map_content_rect, game_state.date, render_queue, clouds, storm,
                              list(puddle_glows) + ghost_lights(ghost, render_queue))

    # The fog over everything but the rain, lit by the light rather than darkened by the overlay
    if weather:
        player = game_map.map_player
        game_map.fog.draw(screen, game_map.camera, offset_x, offset_y, weather.fog, ambient,
                          (player.x + player.width / 2, player.y + player.height / 2), render_queue)
    # The mist the churchyard ghost comes and goes in, lit like the fog (ghost_view.py)
    draw_ghost_mist(screen, getattr(game_map.tmx_map, "ghost", None), game_map.camera, offset_x, offset_y,
                    ambient)

    # A faint outline of the player while a building or tree hides him, over the light and the fog
    silhouette = getattr(game_map, "player_silhouette", None)
    if silhouette is not None:
        silhouette.update(render_queue, game_map.map_player)
        silhouette.draw(screen, game_map.camera.zoom, ambient)

    # The falling rain and the splashes on roofs over everything, dimmed with the light rather than by the overlay
    if weather:
        game_map.rain.draw(screen, game_map.camera, offset_x, offset_y, weather.wind, max(ambient) / 255)
        game_map.snow.draw(screen, game_map.camera, offset_x, offset_y, max(ambient) / 255)

    # A lightning flash over all of it (models/lightning.py)
    lightning = getattr(game_state.game, "lightning", None)
    if lightning and lightning.flash_add:
        add = lightning.flash_add
        screen.fill((add, add, add + add // 8), map_content_rect, special_flags=pygame.BLEND_RGB_ADD)

    # Hearts float above everything and stay visible at night
    _draw_pet_hearts(screen, game_map, offset_x, offset_y)
    # And the "zzz" over the chickens asleep outside
    _draw_sleep_zs(screen, game_map, offset_x, offset_y)
    # So do the markers over whoever has something for the player (quest_marker.py)
    for figurine in marked:
        head = figurine_screen_pos(figurine, game_map.camera)
        width = figurine._get_scaled_sprite(game_map.camera.zoom).get_width()
        draw_quest_marker(screen, (head[0] + width // 2 + offset_x, head[1] + offset_y),
                          game_map.camera.zoom, pygame.time.get_ticks() / 1000.0)

    # Worn out, the view narrows round the player and now and then the eyes fall shut (models/drowsiness.py)
    game = game_state.game
    player_model = getattr(game, "player", None)
    if player_model is not None:
        draw_drowsy_view(screen, map_content_rect, player_centre(game_map, (offset_x, offset_y)),
                         getattr(game, "drowsiness", None), player_model.tiredness)

    # What acts on the player (a meal, the weather, tiredness), as circles in the top left corner
    draw_effect_circles(screen, map_content_rect, game_state)

    # Building on the player's farm: the land, the pens and what the tool would do (farm_build_mode.py)
    farm_build = getattr(game_state, "farm_build", None)
    if farm_build is not None:
        farm_build.draw(screen, map_content_rect, game_map, game_state)
    # A red cross over what of the farm is marked to come down (building_hammer.py)
    draw_teardown_marks(screen, map_content_rect, game_map, game_state.game)
    # The building hammer in hand: how far the plan worked on or pointed at is (building_hammer.py)
    hammer = getattr(game_state.game, "building_hammer", None)
    if hammer is not None:
        hammer.draw(screen, map_content_rect, game_map, game_state)
    # The felling axe in hand: the tree pointed at or chopped, how far it is cut (felling_axe.py)
    if axe is not None:
        axe.draw(screen, map_content_rect, game_map, game_state)
    # The bucket in hand: what a click on the well, barrel, trough or ground pointed at would do (water_bucket.py)
    if water_bucket is not None:
        water_bucket.draw(screen, map_content_rect, game_map, game_state)

    # The address the player is looking for, folded at the top, while they look
    note = getattr(game_state.game, "address_note", None)
    if note is not None and intro is not None and intro.finding_shop:
        note.draw(screen, map_content_rect)
    
    # Restore clipping
    screen.set_clip(old_clip)
    
    # Debug overlay is drawn by the caller after the sidebar so it isn't covered


# Pixel-art heart shown above a petted sheep
_HEART_PATTERN = (
    ".XX.XX.",
    "XHXXXXX",
    "XXXXXXX",
    ".XXXXX.",
    "..XXX..",
    "...X...",
)
_HEART_COLOR = (214, 74, 88)
_HEART_HIGHLIGHT = (245, 160, 165)
_HEART_PIXEL = 2          # screen pixels per heart pixel at zoom 1
_HEART_RISE = 0.9         # tiles the heart floats up over its lifetime
_HEART_MAX_ALPHA = 210    # kept below 255 so the heart stays subtle
_heart_cache: Dict[int, pygame.Surface] = {}


def _get_heart_surface(pixel_size: int) -> pygame.Surface:
    """Build (and cache) the pixel heart with square pixels of the given size."""
    heart = _heart_cache.get(pixel_size)
    if heart is None:
        heart = pygame.Surface((len(_HEART_PATTERN[0]) * pixel_size, len(_HEART_PATTERN) * pixel_size),
                               pygame.SRCALPHA)
        for row, line in enumerate(_HEART_PATTERN):
            for col, char in enumerate(line):
                if char != ".":
                    color = _HEART_HIGHLIGHT if char == "H" else _HEART_COLOR
                    heart.fill(color, (col * pixel_size, row * pixel_size, pixel_size, pixel_size))
        _heart_cache[pixel_size] = heart
    return heart


def _draw_pet_hearts(screen: pygame.Surface, game_map: 'GameMap', offset_x: int, offset_y: int) -> None:
    """Draw a small heart rising from each recently petted sheep or farm chicken and fading out."""
    camera = game_map.camera
    tmx = game_map.tmx_map
    for sheep in (*tmx.sheep, *getattr(tmx, "farm_chickens", ())):
        if getattr(sheep, "heart_age", None) is None:
            continue
        progress = sheep.heart_age / HEART_DURATION
        # Quick fade in, then a long fade out
        alpha = min(1.0, progress / 0.12) * min(1.0, (1.0 - progress) / 0.6)
        heart = _get_heart_surface(max(1, round(_HEART_PIXEL * camera.zoom))).copy()
        heart.set_alpha(int(_HEART_MAX_ALPHA * alpha))

        # Start just above the head (the side the sheep faces), rise with a gentle sway
        head_side = 1 if sheep.direction == "right" else -1
        world_x = sheep.x + sheep.sprite_width * (0.5 + 0.28 * head_side)
        world_y = sheep.y + sheep.sprite_height * 0.1 - _HEART_RISE * sheep.tile_size * progress
        screen_x, screen_y = camera.apply(world_x, world_y)
        sway = math.sin(sheep.heart_age * 5.0) * 2.0 * camera.zoom
        screen.blit(heart, (round(screen_x + sway - heart.get_width() / 2 + offset_x),
                            round(screen_y - heart.get_height() + offset_y)))


# A small pixel "z" rising from a chicken asleep outside the coop, then the next
_Z_PATTERN = (
    "XXXX",
    "..X.",
    ".X..",
    "XXXX",
)
_Z_COLOR = (236, 238, 252)
_Z_EVERY_S = 1.3          # a new z this often
_Z_LIFE_S = 3.2           # each rises and fades out over this long
_Z_RISE = 0.6             # tiles it rises
_Z_DRIFT = 0.3            # tiles it drifts away from the face
_Z_MAX_ALPHA = 170        # subtle
_z_cache: Dict[int, pygame.Surface] = {}


def _get_z_surface(pixel_size: int) -> pygame.Surface:
    z = _z_cache.get(pixel_size)
    if z is None:
        z = pygame.Surface((len(_Z_PATTERN[0]) * pixel_size, len(_Z_PATTERN) * pixel_size), pygame.SRCALPHA)
        for row, line in enumerate(_Z_PATTERN):
            for col, char in enumerate(line):
                if char == "X":
                    z.fill(_Z_COLOR, (col * pixel_size, row * pixel_size, pixel_size, pixel_size))
        _z_cache[pixel_size] = z
    return z


def _draw_sleep_zs(screen: pygame.Surface, game_map: 'GameMap', offset_x: int, offset_y: int) -> None:
    """Small z's rising one after another from the head of each chicken asleep outside, drifting
    away from its face, growing a little and fading out."""
    from ...models.figurines.animals.chicken_look import FRAME_W, LEFT_ROOM
    camera = game_map.camera
    for chicken in (*getattr(game_map.tmx_map, "chickens", ()), *getattr(game_map.tmx_map, "farm_chickens", ())):
        if chicken.state != "roost" or chicken.is_hidden:
            continue
        # Over the head, which is at the front of the frame (its left facing left)
        face = (LEFT_ROOM + 5) / FRAME_W
        side = -1 if chicken.direction == "left" else 1
        head_x = chicken.x + chicken.sprite_width * (face if side < 0 else 1 - face)
        head_y = chicken.y + chicken.sprite_height * 0.3
        newest = chicken.asleep_s / _Z_EVERY_S
        for k in range(int(_Z_LIFE_S / _Z_EVERY_S) + 1):
            born = (int(newest) - k) * _Z_EVERY_S
            age = chicken.asleep_s - born
            if born < 0 or not 0 <= age < _Z_LIFE_S:
                continue
            t = age / _Z_LIFE_S
            alpha = int(_Z_MAX_ALPHA * min(1.0, t / 0.15) * min(1.0, (1.0 - t) / 0.4))
            pixel = max(1, round((0.7 + 0.6 * t) * camera.zoom))
            z = _get_z_surface(pixel).copy()
            z.set_alpha(alpha)
            # Away from the face, up and back over the shoulder
            world_x = head_x - side * _Z_DRIFT * chicken.tile_size * t
            world_y = head_y - _Z_RISE * chicken.tile_size * t
            screen_x, screen_y = camera.apply(world_x, world_y)
            screen.blit(z, (round(screen_x - z.get_width() / 2 + offset_x),
                            round(screen_y - z.get_height() + offset_y)))


def _apply_lighting(
    screen: pygame.Surface,
    rect: pygame.Rect,
    current_time: datetime.datetime,
    render_queue: List[Dict[str, Any]],
    clouds: float = 0.0,
    storm: float = 0.0,
    glows: Sequence[Tuple[pygame.Surface, Tuple[int, int]]] = ()
) -> Tuple[int, int, int]:
    """Apply a colored overlay to the map based on the time of day and the clouds.
    
    Args:
        screen: The surface to draw onto.
        rect: The area to apply the lighting to.
        current_time: The current game time.
        render_queue: The list of rendered objects (to find/apply active lights to the mask).
        clouds: How overcast it is (0 to 1), dimming towards CLOUD_TINT.
        storm: How much of a thunderstorm there is (0 to 1), dimming further towards STORM_TINT.
        glows: Other light let through like the lights in the queue, (surface, screen position):
            the lit windows mirrored in the puddles.

    Returns:
        The ambient color multiplied in, (255, 255, 255) in clear daylight.
    """
    # Calculate ambient color
    color = overcast(_get_ambient_color(current_time), clouds, storm)
    
    # If it's effectively full daylight (white), don't draw anything to save resources
    if color == (255, 255, 255):
        return color
        
    # The lighting overlay, kept from frame to frame while the view keeps its size
    global _lighting_surf
    if _lighting_surf is None or _lighting_surf.get_size() != rect.size:
        _lighting_surf = pygame.Surface(rect.size)
    lighting_surf = _lighting_surf
    lighting_surf.fill(color)
    
    # We want lights to "break through" the darkness.
    # The darkness is applied via BLEND_MULT. 
    # To make a spot bright, the lighting_surf must be brighter (closer to White) at that spot.
    # We iterate the render queue to find lights that were drawn.
    # Note: This ignores Z-depth for the "glow" effect (tree in front will glow),
    # but it ensures the light itself is not darkened.
    
    for obj in render_queue:
        if obj.get('flags') == pygame.BLEND_ADD: # Identify lights by their blend flag
             # Draw the light onto the darkness mask using ADD
             # Adding color to the dark mask brightens it.
             # e.g. Dark Blue (30,30,70) + Orange Light (200, 100, 0) -> (230, 130, 70)
             # Then Screen (House Wall) * Mask (230, 130, 70) ~ Wall * 0.9 (keep brightness)
             
             # We might want to use the sprite's alpha or color.
             # The sprite in render_queue is already scaled.
             
             # Position logic is same as used in blit
             pos = screen_pixel(obj['pos'])
             
             # Determine offset from rect (screen is relative to window, but rect is view_rect)
             # Note: screen passed here IS the main screen. 
             # lighting_surf is same size as rect.
             # obj['pos'] is in screen coordinates (absolute values around 110, 10 etc).
             # rect.x, rect.y is top-left of view.
             # so we need to offset by -rect.x, -rect.y to draw on lighting_surf surface at (0,0)
             
             local_pos = (pos[0] - rect.x, pos[1] - rect.y)
             
             lighting_surf.blit(obj['sprite'], local_pos, special_flags=pygame.BLEND_ADD)
    for glow, (x, y) in glows:
        lighting_surf.blit(glow, (x - rect.x, y - rect.y), special_flags=pygame.BLEND_RGB_ADD)

    # Apply using multiply blend mode for a lighting effect
    screen.blit(lighting_surf, rect, special_flags=pygame.BLEND_MULT)
    return color


_lighting_surf = None   # the overlay of _apply_lighting, reused


def _get_ambient_color(date: datetime.datetime) -> Tuple[int, int, int]:
    """The ambient light at that time (models/daylight.py, ambient_light): its keyframes are
    a day of Spring or Autumn, the sun hour makes the day longer in Summer and shorter, with
    longer dawns and dusks, in Winter, and the season tints it: warm in Autumn, cold in Winter."""
    return ambient_light(date)


def _render_map_layers(
    screen: pygame.Surface,
    tmx_map: 'TMXMap',
    camera: 'Camera',
    offset_x: int,
    offset_y: int,
    water_anim_time: float = 0.0
) -> None:
    """Render the base TMX map layers.

    Args:
        screen: Target surface for rendering.
        tmx_map: The TMX map data.
        camera: Camera for viewport transformation.
        offset_x: Horizontal offset for the view area.
        offset_y: Vertical offset for the view area.
        water_anim_time: Elapsed unpaused map time, drives the water flipbook frame.

    The ground tiles come from the map's cached chunks (models/ground_chunks.py),
    the layers up to Ground_Mid under the water and the rest over it.
    """
    world_view_width = camera.screen_width / camera.zoom
    world_view_height = camera.screen_height / camera.zoom

    start_x = max(0, int(camera.x // tmx_map.tile_size))
    start_y = max(0, int(camera.y // tmx_map.tile_size))
    end_x = min(tmx_map.width, int((camera.x + world_view_width) // tmx_map.tile_size) + 2)
    end_y = min(tmx_map.height, int((camera.y + world_view_height) // tmx_map.tile_size) + 2)

    # Ground_Mid's water cells are left out of the chunks below the water: the
    # animated water fills them, cut to each boundary tile's own shape (see
    # water.py's masking), with the grass of the layers under it showing
    # where the tile is only partly water. The shoreline decoration of the
    # layers above (grass overhangs at the water's edge) goes over it.
    tmx_map.ground_chunks.draw_below(screen, camera, offset_x, offset_y)
    _draw_animated_water(screen, tmx_map, camera, offset_x, offset_y, water_anim_time, start_x, start_y, end_x, end_y)
    tmx_map.ground_chunks.draw_above(screen, camera, offset_x, offset_y)
    # The furrows of the fields lying bare, flat on the ground
    for field in tmx_map.fields:
        # A field out of view is not drawn, nor its faded furrows baked; a tile spare for their drop
        left, top = camera.apply(field.x, field.y)
        if (left + field.width * camera.zoom < 0 or left > camera.screen_width
                or top + (field.height + tmx_map.tile_size) * camera.zoom < 0 or top > camera.screen_height):
            continue
        furrows = field.furrow_overlay(camera.zoom)
        if furrows:
            overlay, world_x, world_y = furrows
            screen_x, screen_y = camera.apply(world_x, world_y)
            screen.blit(overlay, (round(screen_x) + offset_x, round(screen_y) + offset_y))


def _draw_bridges(
    screen: pygame.Surface,
    tmx_map: 'TMXMap',
    camera: 'Camera',
    offset_x: int,
    offset_y: int,
) -> None:
    """Lay the bridges over the water, flat like the ground: everyone walks on top.

    Their near railings are drawn again over the walkers, from the render
    queue (see _build_render_queue).
    """
    for bridge in tmx_map.bridges:
        sprite = bridge.get_scaled_sprite(camera.zoom)
        if sprite is None:
            continue
        screen_x, screen_y = camera.apply(bridge.x, bridge.y)
        draw_x = round(screen_x) + offset_x
        draw_y = round(screen_y) - sprite.get_height() + offset_y
        if (draw_x + sprite.get_width() >= offset_x and draw_x < camera.screen_width + offset_x and
                draw_y + sprite.get_height() >= offset_y and draw_y < camera.screen_height + offset_y):
            screen.blit(sprite, (draw_x, draw_y))


def _draw_fishing_spots(
    screen: pygame.Surface,
    tmx_map: 'TMXMap',
    camera: 'Camera',
    offset_x: int,
    offset_y: int,
    game_state: Any,
) -> None:
    """Golden rings on the water at the fishing spots, while today's fishing is still to be done."""
    if not tmx_map.fishing_spots or not fishing_available(game_state):
        return
    seconds = pygame.time.get_ticks() / 1000.0
    for spot in tmx_map.fishing_spots:
        spot.draw(screen, camera, offset_x, offset_y, seconds)


def _draw_animated_water(
    screen: pygame.Surface,
    tmx_map: 'TMXMap',
    camera: 'Camera',
    offset_x: int,
    offset_y: int,
    water_anim_time: float,
    start_x: int,
    start_y: int,
    end_x: int,
    end_y: int,
) -> None:
    """Blit the animated water flipbook frame for every visible water tile.

    Boundary/corner cells (part water, part land within the same tile) are
    clipped to that tile's own alpha-cut shape via get_masked_water_surface,
    using the "Ground_Mid" gid still sitting under the animation as the
    shape reference — see water.py's "Sub-tile clipping" section for why.
    """
    water_tiles = tmx_map.water_tiles
    frame_idx = int(water_anim_time / WATER_FRAME_INTERVAL) % WATER_FRAME_COUNT
    edge_tiles = tmx_map.water_edge_tiles
    variants = tmx_map.water_tile_variant
    ground_mid = None
    for layer in tmx_map.tmx_data.visible_layers:
        if isinstance(layer, pytmx.TiledTileLayer) and layer.name == "Ground_Mid":
            ground_mid = layer
            break
    for y in range(start_y, end_y):
        row = ground_mid.data[y] if ground_mid is not None else None
        for x in range(start_x, end_x):
            if (x, y) not in water_tiles:
                continue
            variant = variants.get((x, y), 0)
            frames = get_water_tile_frames(tmx_map.tile_size, camera.zoom, variant)
            gid = row[x] if row is not None else 0
            water_frame = frames[frame_idx]
            if gid:
                water_frame = get_masked_water_surface(tmx_map.tmx_data, gid, water_frame, "water", frame_idx)
            world_x, world_y = tmx_map.grid_to_world(x, y)
            screen_x, screen_y = camera.apply(world_x, world_y)
            pos = (round(screen_x) + offset_x, round(screen_y) + offset_y)
            screen.blit(water_frame, pos)
            if (x, y) in edge_tiles:
                overlay = get_water_edge_overlay_frames(tmx_map.tile_size, camera.zoom, variant)[frame_idx]
                if gid:
                    # variant is part of the cache kind: the foam speckle layout
                    # differs per variant, so two cells sharing a gid must not share
                    # one cached masked overlay.
                    overlay = get_masked_water_surface(tmx_map.tmx_data, gid, overlay, f"edge{variant}", frame_idx)
                screen.blit(overlay, pos)


def _build_render_queue(
    game_map: 'GameMap',
    offset_x: int,
    offset_y: int,
    current_time: datetime.datetime,
    halos: bool = False,
    roof_snow: float = 0.0
) -> List[Dict[str, Any]]:
    """Build a list of objects to render, sorted by Y coordinate.

    Args:
        game_map: The GameMap model instance.
        offset_x: Horizontal offset for the view area.
        offset_y: Vertical offset for the view area.
        current_time: The current game time.
        halos: Whether the lights cast halos in fog: then lights out of view whose halo reaches in are kept.
        roof_snow: How white the roofs are with snow (0 to 1, roof_snow_level()); each cap goes just over its building.
        
    Returns:
        List of render items with sprite, position, and y_sort value.
    """
    render_queue: List[Dict[str, Any]] = []
    tmx_map = game_map.tmx_map
    camera = game_map.camera
    # The part of the world in view, two tiles over each edge for rounding: the
    # trees, crops and lights are looked up in it, then culled exactly below
    tile = tmx_map.tile_size
    scale = round(tile * camera.zoom) / tile
    world_view = pygame.Rect(int(camera.x) - 2 * tile, int(camera.y) - 2 * tile,
                             int(camera.screen_width / scale) + 4 * tile,
                             int(camera.screen_height / scale) + 4 * tile)

    # Add houses to queue
    for house in tmx_map.houses:
        sprite = house.get_scaled_sprite(camera.zoom)
        if sprite:
            screen_x, screen_y = camera.apply(house.x, house.y)
            # screen_y is the bottom of the sprite because house.x, house.y is bottom-left
            draw_x = screen_x + offset_x
            draw_y = screen_y - sprite.get_height() + offset_y
            if house.afloat:
                # A boat bobs and rocks on the water (models/afloat.py); the glows go with the picture drawn
                bob, roll = afloat_motion(pygame.time.get_ticks() / 1000.0, house.x,
                                          house.collision_rect.width)
                sprite, (draw_x, draw_y) = afloat_pose(sprite, draw_x, draw_y, bob * camera.zoom, roll)
            
            # Culling - check if sprite frame intersects with screen area
            if (draw_x + sprite.get_width() >= offset_x and draw_x < camera.screen_width + offset_x and
                draw_y + sprite.get_height() >= offset_y and draw_y < camera.screen_height + offset_y):
                
                render_queue.append({
                    'sprite': sprite,
                    'pos': (draw_x, draw_y),
                    'y_sort': house.y_sort,
                    'owner': house,  # lets the hover glow find this entry
                })
                if roof_snow > 0:
                    cap = tmx_map.roof_snow.sprite(house, sprite.get_size(), roof_snow)
                    if cap is not None:
                        # The same y_sort, appended after: the sort is stable, so it stays just over it
                        render_queue.append({'sprite': cap, 'pos': (draw_x, draw_y), 'y_sort': house.y_sort})

    # Add mill blade overlays — same y_sort as the mill building so they
    # sort together; appended after the house entry so they render on top.
    for mill in tmx_map.mills:
        if not mill.blade_pivot:
            continue
        px, py = mill.blade_pivot
        screen_x, screen_y = camera.apply(px, py)
        # Turning the blades is not cheap: only for a mill in view
        reach = mill.get_blade_reach(camera.zoom)
        if not (screen_x + reach >= 0 and screen_x - reach < camera.screen_width and
                screen_y + reach >= 0 and screen_y - reach < camera.screen_height):
            continue
        blade_sprite = mill.get_blade_sprite(camera.zoom)
        if blade_sprite:
            draw_x = screen_x + offset_x - blade_sprite.get_width() / 2
            draw_y = screen_y + offset_y - blade_sprite.get_height() / 2
            if (draw_x + blade_sprite.get_width() >= offset_x and draw_x < camera.screen_width + offset_x and
                    draw_y + blade_sprite.get_height() >= offset_y and draw_y < camera.screen_height + offset_y):
                render_queue.append({
                    'sprite': blade_sprite,
                    'pos': (draw_x, draw_y),
                    'y_sort': mill.y_sort,
                })

    # Add active lights to queue. In fog each casts a halo wider than itself (fog.py), drawn from this
    # queue, so then a light is kept while its halo reaches into view (the indexes file lights with it)
    def light_in_view(draw_x: float, draw_y: float, sprite: pygame.Surface) -> bool:
        w, h = sprite.get_size()
        mx, my = halo_margin(w, h) if halos else (0, 0)
        return (draw_x + w + mx >= offset_x and draw_x - mx < camera.screen_width + offset_x and
                draw_y + h + my >= offset_y and draw_y - my < camera.screen_height + offset_y)

    for light in tmx_map.light_index.query(world_view):
        if light.is_on(current_time):
            # Get scaled surface and glow offset
            sprite, glow_extend = light.get_render_data(camera.zoom)

            # Calculate screen position
            # light.x, light.y is top-left of window rectangle in world coordinates
            screen_x, screen_y = camera.apply(light.x, light.y)

            # Draw position accounts for glow extending beyond the window
            draw_x = screen_x + offset_x - glow_extend
            draw_y = screen_y + offset_y - glow_extend

            # Culling check
            if light_in_view(draw_x, draw_y, sprite):

                render_queue.append({
                    'sprite': sprite,
                    'pos': (draw_x, draw_y),
                    # Y-sort at bottom of window for proper layering
                    'y_sort': light.y_sort, 
                    'flags': pygame.BLEND_ADD
                })

    # Add active building lights to queue (Townhall, Church, etc.)
    for building_light in tmx_map.building_light_index.query(world_view):
        if building_light.is_on(current_time):
            # Get scaled surface
            sprite, glow_extend = building_light.get_render_data(camera.zoom)
            
            # Calculate screen position using bbox coordinates
            screen_x, screen_y = camera.apply(building_light.bbox_x, building_light.bbox_y)
            
            draw_x = screen_x + offset_x - glow_extend
            draw_y = screen_y + offset_y - glow_extend

            # Culling check
            if light_in_view(draw_x, draw_y, sprite):

                render_queue.append({
                    'sprite': sprite,
                    'pos': (draw_x, draw_y),
                    'y_sort': building_light.y_sort,
                    'flags': pygame.BLEND_ADD
                })

    # Add field crop sprites to queue (with wind sway animation). A field is the densest
    # crowd of sprites on the map, so the camera's transform is worked out once, not per
    # sprite: it is linear, origin plus world position times scale (see Camera.apply)
    origin_x, origin_y = camera.apply(0.0, 0.0)
    scale = camera.apply(1.0, 0.0)[0] - origin_x
    base_x, base_y = origin_x + offset_x, origin_y + offset_y
    right, bottom = camera.screen_width + offset_x, camera.screen_height + offset_y
    zoom = camera.zoom
    for field, number in tmx_map.crop_index.query(world_view):
        world_cx, world_by, sprite_idx = field.sprite_placements[number]
        if sprite_idx is None:   # a plant at a stage without sprites, the bare field
            continue
        # The low first stages stand still in the wind
        angle = 0.0 if sprite_idx in field.still_sprites else field.get_sway_angle(world_cx, world_by)
        sprite, rel_x, rel_y = field.get_sway_sprite(sprite_idx, zoom, angle)
        draw_x = base_x + world_cx * scale + rel_x
        draw_y = base_y + world_by * scale + rel_y
        width, height = sprite.get_size()
        if draw_x + width >= offset_x and draw_x < right and draw_y + height >= offset_y and draw_y < bottom:
            render_queue.append({'sprite': sprite, 'pos': (draw_x, draw_y), 'y_sort': world_by})

    # Add trees to queue
    tree_poses = tmx_map.tree_poses
    for tree in tmx_map.tree_index.query(world_view):
        sprite = tree.get_scaled_sprite(camera.zoom)
        if sprite:
            screen_x, screen_y = camera.apply(tree.x, tree.y)
            # screen_y is the bottom of the sprite because x, y is bottom-left
            draw_x = screen_x + offset_x
            draw_y = screen_y - sprite.get_height() + offset_y
            pose = tree_poses.get(tree) if tree_poses else None
            if pose is not None:
                # Wiggling under the axe, or falling, about its trunk's foot (felling_axe.py)
                sprite, (draw_x, draw_y) = lean_tree(sprite, tree, camera.zoom, draw_x, draw_y, *pose)
            
            # Culling - check if sprite frame intersects with screen area
            if (draw_x + sprite.get_width() >= offset_x and draw_x < camera.screen_width + offset_x and
                draw_y + sprite.get_height() >= offset_y and draw_y < camera.screen_height + offset_y):
                
                render_queue.append({
                    'sprite': sprite,
                    'pos': (draw_x, draw_y),
                    'y_sort': tree.y_sort
                })

    # Add smoke particles to queue
    for emitter in tmx_map.smoke_emitters:
        for particle in emitter.particles:
            sprite, pos = particle.get_render_data(camera, camera.zoom)
            draw_x = pos[0] + offset_x
            draw_y = pos[1] + offset_y
            if (draw_x + sprite.get_width() >= offset_x and draw_x < camera.screen_width + offset_x and
                    draw_y + sprite.get_height() >= offset_y and draw_y < camera.screen_height + offset_y):
                render_queue.append({
                    'sprite': sprite,
                    'pos': (draw_x, draw_y),
                    'y_sort': emitter.y_sort,
                })

    # Add the near railings of the bridges, in front of whoever is on the deck
    for bridge in tmx_map.bridges:
        sprite = bridge.get_scaled_front(camera.zoom)
        if sprite is None:
            continue
        screen_x, screen_y = camera.apply(bridge.x, bridge.y)
        draw_x = screen_x + offset_x
        draw_y = screen_y - sprite.get_height() + offset_y
        if (draw_x + sprite.get_width() >= offset_x and draw_x < camera.screen_width + offset_x and
                draw_y + sprite.get_height() >= offset_y and draw_y < camera.screen_height + offset_y):
            render_queue.append({
                'sprite': sprite,
                'pos': (draw_x, draw_y),
                'y_sort': bridge.y_sort,
            })

    # Add water ripples to queue (flat on the water surface, so sort low like ground clutter)
    for ripple in game_map.ripples:
        if not ripple.is_visible:
            continue
        sprite, pos = ripple.get_render_data(camera, camera.zoom)
        draw_x = pos[0] + offset_x
        draw_y = pos[1] + offset_y
        if (draw_x + sprite.get_width() >= offset_x and draw_x < camera.screen_width + offset_x and
                draw_y + sprite.get_height() >= offset_y and draw_y < camera.screen_height + offset_y):
            render_queue.append({
                'sprite': sprite,
                'pos': (draw_x, draw_y),
                'y_sort': ripple.y,
            })

    # Add figurines (sheep, human NPCs, player last) to queue
    placed = {}
    for figurine in iter_figurines(game_map):
        sprite = figurine._get_scaled_sprite(camera.zoom)
        # Rounded draw position prevents shimmering during slow movement
        screen_x, screen_y = figurine_screen_pos(figurine, camera)
        draw_x = screen_x + offset_x
        draw_y = screen_y + offset_y
        if (draw_x + sprite.get_width() >= offset_x and draw_x < camera.screen_width + offset_x and
                draw_y + sprite.get_height() >= offset_y and draw_y < camera.screen_height + offset_y):
            render_queue.append({
                'sprite': sprite,
                'pos': (draw_x, draw_y),
                'y_sort': figurine.y_sort,
                'owner': figurine,  # lets the hover glow find this entry
            })
            placed[id(figurine)] = (sprite, draw_x, draw_y)
    # The rain bursting off their tops, just over each of them
    render_queue.extend(game_map.rain.figure_splash_entries(camera, placed))

    return render_queue


def draw_map_debug_ui(
    screen: pygame.Surface,
    game_map: 'GameMap',
    main_font: pygame.font.Font,
    game_state: 'GameState'
) -> None:
    """Draw UI overlay elements on top of the map.
    
    Args:
        screen: Target surface for rendering.
        game_map: The GameMap model instance.
        view_rect: The rectangle defining the map viewport area.
        main_font: Font for text rendering.
        game_state: The current game state.
    """
    font = getattr(game_state, 'small_font', main_font)
    fps = game_state.game.clock.get_fps() if game_state.game else 0
    time_str = game_state.date.strftime("%H:%M")

    lines = [
        f"Zoom: {game_map.camera.zoom:.2f}",
        f"X: {int(game_map.map_player.x)}",
        f"Y: {int(game_map.map_player.y)}",
        f"FPS: {fps:.1f}",
        f"Time: {time_str}",
    ]
    weather = getattr(game_state.game, "weather", None)
    if weather:
        lines.append(f"{weather.kind.capitalize()}")
        lines.append(f"Rain: {weather.rain:.2f}")
        lines.append(f"Clouds: {weather.clouds:.2f}")
        if weather.storm > 0:
            lines.append(f"Storm: {weather.storm:.2f}")
        lines.append(f"Wet: {weather.wetness:.2f}")
        if weather.snow > 0 or weather.snow_cover > 0:
            lines.append(f"Snow: {weather.snow:.2f}  Cover: {weather.snow_cover:.2f}")
        lines.append(f"Fog lvl: {weather.fog:.2f}")

    line_h = 20
    pad = 6
    panel_w = SIDEBAR_WIDTH
    panel_h = pad + len(lines) * line_h + pad
    bottom_bar_h = 60
    panel_x = SCREEN_WIDTH
    panel_y = SCREEN_HEIGHT - bottom_bar_h - panel_h

    ui_bg = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
    ui_bg.fill((0, 0, 0, 150))
    screen.blit(ui_bg, (panel_x, panel_y))

    for i, line in enumerate(lines):
        text_surf = font.render(line, True, WHITE)
        screen.blit(text_surf, (panel_x + pad, panel_y + pad + i * line_h))
