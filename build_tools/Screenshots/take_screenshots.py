"""Takes the README's screenshots, headless, from a save slot.

Loads the game as the loading screen does (from save slot 1, the example save, by default),
then plays a list of scenes: each sets the views, the hour, the weather or a window, lets the
game run some frames so everything settles (fades, the map's warm-up, the weather gliding),
and saves the whole 1920 x 1080 frame. No window opens and nothing plays.

    py build_tools/Screenshots/take_screenshots.py                  # every scene
    py build_tools/Screenshots/take_screenshots.py --only map night  # some of them
    py build_tools/Screenshots/take_screenshots.py --list            # the scenes' names

The pictures go to docs/screenshots/<scene>.jpg (1600 px wide, so the repository stays small);
`--png` writes full-size PNGs instead, `--out` another folder.
"""

import argparse
import os
import sys
import time
from dataclasses import dataclass
from typing import Callable, List, Optional

PROJECT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.chdir(PROJECT)
sys.path.insert(0, PROJECT)

import pygame  # noqa: E402

from src.config.constants import SCREEN_HEIGHT, SCREEN_WIDTH, SIDEBAR_WIDTH  # noqa: E402

#: The fixed frame time fed to the game, in milliseconds
FRAME_MS = 16
#: Width of the saved JPEGs, in pixels
JPEG_WIDTH = 1600
#: JPEG quality (Pillow's scale)
JPEG_QUALITY = 88


@dataclass
class Scene:
    """One screenshot: how to set the game up, and how long to let it settle."""

    name: str
    setup: Callable[["object"], None]
    frames: int = 90
    keep: Optional[Callable[["object"], None]] = None   # run every frame, for what the game would undo


# --- helpers the scenes use ---------------------------------------------------------------

def _views(game, left: str, right: str) -> None:
    game.state.left_side_mode, game.state.right_side_mode = left, right


def _close_windows(game) -> None:
    state = game.state
    state.time_level = 3                     # running, so no "Paused" over the map
    state.warning = None
    game.player.tiredness = 0.0              # no drowsy vignette round the player
    state.info_window = None
    state.minigame = None
    state.dialogue = None
    state.active_house_menu = None
    if game.game_map.inside:
        game.game_map.leave_interior()


def _at_hour(game, hour: float, season: Optional[str] = None, weekday: Optional[str] = None) -> None:
    """Move the clock forward (it cannot go back) to the next `hour`, in `season` and on `weekday` if given."""
    from datetime import timedelta
    from src.sim import calendar
    state = game.state
    moment = state.date.replace(minute=0, second=0, microsecond=0) + timedelta(minutes=30)
    while True:
        day = calendar.game_date(moment)
        if hour <= moment.hour + moment.minute / 60 < hour + 0.5 and (
                season is None or day.season_name == season) and (weekday is None or day.weekday_name == weekday):
            break
        moment += timedelta(minutes=30)
    state.date = moment


def _weather(game, rain=0.0, clouds=0.0, fog=0.0, wetness=0.0, storm=0.0, snow=0.0, snow_cover=0.0) -> None:
    weather = game.weather
    weather.rain, weather.clouds, weather.fog, weather.wetness = rain, clouds, fog, wetness
    weather.storm, weather.snow, weather.snow_cover = storm, snow, snow_cover
    weather.update = lambda *args, **kwargs: None          # hold it while the scene settles
    game.game_map.puddles.update(wetness)


def _clear_weather(game) -> None:
    from src.models.weather import Weather
    game.weather.update = Weather.update.__get__(game.weather)
    _weather(game)
    game.weather.update = lambda *args, **kwargs: None


def _place_player(game, x: float, y: float) -> None:
    player = game.game_map.map_player
    player.x, player.y = x, y


def _house(game, predicate) -> object:
    return next(house for house in game.game_map.tmx_map.houses if predicate(house))


def _near_house(game, house, dx: float = 0, dy: float = 60) -> None:
    rect = house.collision_rect
    _place_player(game, rect.centerx + dx, rect.bottom + dy)


def _market_square(game) -> None:
    from src.models.institutions.market import Market
    stalls = [house for house in game.game_map.tmx_map.houses if isinstance(house, Market)]
    x = sum(stall.collision_rect.centerx for stall in stalls[:4]) / min(4, len(stalls))
    y = sum(stall.collision_rect.bottom for stall in stalls[:4]) / min(4, len(stalls))
    _place_player(game, x, y + 40)


def _zoom(game, index: int) -> None:
    game_map = game.game_map
    game_map.zoom_index = index
    game_map.camera.set_zoom(game_map.zoom_levels[index])


# --- the scenes ---------------------------------------------------------------------------

def scene_map(game) -> None:
    _close_windows(game)
    _views(game, "map", "map")
    _at_hour(game, 11)
    _clear_weather(game)
    _market_square(game)
    _zoom(game, 2)


def scene_night(game) -> None:
    """Late at night, the windows lit."""
    scene_map(game)
    _at_hour(game, 23.5)


def scene_rain(game) -> None:
    scene_map(game)
    _at_hour(game, 15)
    _weather(game, rain=0.85, clouds=1.0, fog=0.2, wetness=1.0)


def scene_snow(game) -> None:
    scene_map(game)
    _at_hour(game, 13, season="Winter")
    _weather(game, snow=0.7, clouds=0.8, snow_cover=0.75)


def scene_harbour(game) -> None:
    scene_map(game)
    _at_hour(game, 9.5)
    crane = _house(game, lambda house: house.file_name and "House_55" in house.file_name)
    _near_house(game, crane, dx=-120, dy=40)
    _zoom(game, 1)


def scene_chickens(game) -> None:
    scene_map(game)
    _at_hour(game, 10)
    coop = _house(game, lambda house: house.name == "Chicken_Coop")
    _near_house(game, coop, dx=40, dy=30)
    _zoom(game, 3)


def scene_market(game) -> None:
    scene_map(game)
    _views(game, "market", "map")
    _chart_market(game)


def _chart_market(game) -> None:
    _chart(game, ["Bread", "Meat", "Wine"])


def _chart(game, names: List[str]) -> None:
    """Chart these goods (and so put them on the trade desk), as the player's market square would."""
    state = game.state
    for good in game.goods:
        good.show_in_charts = good.name in names
    state.chart_selection_order = list(names)
    if state.market_area:
        state.quicktrade_slots[state.market_area] = list(names)
    state.sync_quicktrade_fields()


def scene_depot(game) -> None:
    scene_map(game)
    _views(game, "depot", "depot")


def scene_town_plan(game) -> None:
    scene_map(game)
    _views(game, "building", "building")


def scene_church(game) -> None:
    """Sunday morning, the congregation walking in up the aisle to the pews; the player in the aisle."""
    from src.models.institutions.church import Church
    from src.ui.helper_modules.building_entry import enter_building
    scene_map(game)
    _at_hour(game, 8.5, weekday="Sunday")
    from datetime import timedelta
    game.state.date += timedelta(minutes=15)                 # 8:45, half of them in, the rest coming
    enter_building(game.state, _house(game, lambda house: isinstance(house, Church)))
    player = game.game_map.map_player
    interior = game.game_map.interior
    player.y -= interior.tile_size * 5 if hasattr(interior, "tile_size") else 160


def scene_inn(game) -> None:
    """An evening at the Grey Griffin, the player sitting down at the long table with the townsfolk."""
    from src.ui.helper_modules.building_entry import enter_building
    from src.ui.helper_modules.interior_menus import sit_down
    scene_map(game)
    _at_hour(game, 20)
    enter_building(game.state, _house(game, lambda house: getattr(house, "interior", None) == "grey_griffin"))
    interior = game.game_map.interior
    bench = max((piece for piece in interior.pieces if piece.seats and piece.name == "Bench"),
                key=lambda piece: piece.rect.bottom)              # the nearest bench, the long table's
    game.game_map.map_player.place_feet(bench.rect.centerx, bench.rect.bottom + 20)
    sit_down(game.state, bench)


def scene_fishing(game) -> None:
    from src.ui.helper_modules.water_click_menu import open_fishing
    scene_map(game)
    _at_hour(game, 17.5)
    game.depot.stats.last_fishing_day = None
    spot = next((spot for spot in game.game_map.tmx_map.fishing_spots if spot.scene == "fork"), None)
    open_fishing(game.state, spot)


def scene_woodhacking(game) -> None:
    from src.ui.helper_modules.house_click_menu import open_woodhacking
    scene_map(game)
    _at_hour(game, 10)
    game.depot.stats.last_woodhacking_day = None
    open_woodhacking(game.state)


def scene_council(game) -> None:
    from src.ui.helper_modules.council_window import open_council_window
    scene_map(game)
    open_council_window(game.state)


SCENES: List[Scene] = [
    Scene("map", scene_map),
    Scene("night", scene_night),
    Scene("rain", scene_rain, frames=240),
    Scene("snow", scene_snow, frames=240),
    Scene("harbour", scene_harbour),
    Scene("chickens", scene_chickens, frames=150),
    Scene("market", scene_market, keep=_chart_market),
    Scene("depot", scene_depot),
    Scene("town_plan", scene_town_plan),
    Scene("church", scene_church),
    Scene("inn", scene_inn),
    Scene("fishing", scene_fishing, frames=120),
    Scene("woodhacking", scene_woodhacking, frames=60),
    Scene("council", scene_council, frames=40),
]


# --- running ------------------------------------------------------------------------------

def save_picture(surface: pygame.Surface, path: str, png: bool) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if png:
        pygame.image.save(surface, path)
        return
    from PIL import Image
    image = Image.frombytes("RGB", surface.get_size(), pygame.image.tobytes(surface, "RGB"))
    height = round(image.height * JPEG_WIDTH / image.width)
    image.resize((JPEG_WIDTH, height), Image.LANCZOS).save(path, quality=JPEG_QUALITY, optimize=True)


def run_scenes(game, scenes: List[Scene], out: str, png: bool) -> None:
    """Drive the game's own loop with a clock that sets up each scene and saves its last frame."""
    at = {"scene": 0, "frame": 0}

    class ShotClock:
        def tick(self, fps: int = 0) -> int:
            if at["scene"] >= len(scenes):
                pygame.event.post(pygame.event.Event(pygame.QUIT))
                return FRAME_MS
            scene = scenes[at["scene"]]
            if at["frame"] == 0:
                scene.setup(game)
            elif at["frame"] >= scene.frames:
                path = os.path.join(out, f"{scene.name}.{'png' if png else 'jpg'}")
                save_picture(game.screen, path, png)
                print(f"{scene.name:12s} -> {os.path.relpath(path, PROJECT)}")
                at["scene"] += 1
                at["frame"] = 0
                return FRAME_MS
            # Kept so every frame: a jump of the clock tires the player and the days passed
            # may bring licence warnings, neither of which belongs in the pictures
            if scene.keep is not None:
                scene.keep(game)
            game.player.tiredness = 0.0
            game.state.warning = None
            game._pending_notices.clear()
            from src.ui.helper_modules.info_window import InfoWindow
            if isinstance(game.state.info_window, InfoWindow):     # a notice that slipped through
                game.state.info_window = None
            if game.state.minigame is None and game.state.info_window is None:
                game.state.time_level = 3                          # a notice may have paused the game
            at["frame"] += 1
            return FRAME_MS

        def get_fps(self) -> float:
            return 60.0

    game.clock = ShotClock()
    game.game_map.handle_movement_keys = lambda keys: None
    game.run()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--only", nargs="+", metavar="SCENE", help="take only these scenes")
    parser.add_argument("--list", action="store_true", help="list the scenes and stop")
    parser.add_argument("--save", type=int, default=1, metavar="SLOT", help="save slot to start from (default 1)")
    parser.add_argument("--out", default=os.path.join("docs", "screenshots"), help="folder for the pictures")
    parser.add_argument("--png", action="store_true", help="full-size PNGs instead of JPEGs")
    args = parser.parse_args()
    if args.list:
        print("\n".join(scene.name for scene in SCENES))
        return
    scenes = [scene for scene in SCENES if not args.only or scene.name in args.only]
    unknown = set(args.only or []) - {scene.name for scene in SCENES}
    if unknown:
        sys.exit(f"unknown scene(s): {', '.join(sorted(unknown))}")

    from src.config import settings_store
    settings_store._load_raw()
    settings_store._cache["show_map_debug"] = False      # in memory only: no debug overlay in the pictures
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH + SIDEBAR_WIDTH, SCREEN_HEIGHT))
    from src.game import Game
    from src.persistence.save_manager import load_game
    Game.init_pygame()
    started = time.perf_counter()
    game = Game(save_data=load_game(args.save), screen=screen)
    print(f"game loaded from slot {args.save} in {time.perf_counter() - started:.1f} s")
    run_scenes(game, scenes, os.path.join(PROJECT, args.out), args.png)


if __name__ == "__main__":
    main()
