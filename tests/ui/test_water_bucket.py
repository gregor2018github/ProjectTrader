"""The bucket: in the inventory beside the bare hand with a light round what is in hand, its picture full or
empty; on the map filled at a well, poured into a trough, back into the well or onto the ground as a puddle,
saying what a click would do (src/ui/helper_modules/water_bucket.py, player_inventory.py)."""
import os
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.models.bucket import WATER, Bucket
from src.models.chicken_troughs import Troughs
from src.models.institutions.well import Well
from src.models.player import Player
from src.models.puddles import Puddles
from src.models.trough import Trough
from src.ui import cursor
from src.ui.helper_modules import figurine_click_menu, house_click_menu, water_bucket
from src.ui.helper_modules.water_bucket import TIP_SEEN, TOOL, TOOL_PICTURE, TOOL_PICTURE_FULL, WaterBucket
from tests.fakes import START_DATE

TILE = 32
VIEW = pygame.Rect(0, 0, 2400, 2000)


@pytest.fixture(autouse=True)
def display(monkeypatch):
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))
    # Nothing else on the map to take a click: no figures, no other buildings
    monkeypatch.setattr(figurine_click_menu, "get_hovered_map_object", lambda *a, **k: None)
    monkeypatch.setattr(house_click_menu, "get_hovered_house", lambda *a, **k: None)


class FakePlayer:
    """The map player as the bucket uses it: the feet, the box is_player_near measures from."""

    animator = None
    width, height = 32, 52

    def __init__(self, feet):
        self.place_feet(*feet)

    @property
    def feet(self):
        return self.x + self.width / 2, self.y + self.height

    def place_feet(self, x, y):
        self.x, self.y = x - self.width / 2, y - self.height


def _well():
    return Well(x=10 * TILE, y=10 * TILE, file_name="House_16.png", tiles_to_right=2, tiles_up=2,
                collision_to_right=2, collision_up=1, tile_size=TILE, name="Well")


def _trough():
    trough = Trough(x=20 * TILE, y=10 * TILE, file_name="troughs/trough_empty.png", tiles_to_right=2, tiles_up=1,
                    collision_to_right=2, collision_up=1, tile_size=TILE, name="Trough_Test", house_class="Trough")
    trough.tavern_class = trough.fishing_spot = trough.epitaph = ""
    return trough


def _setup(feet=(11 * TILE, 10 * TILE + 30), water=()):
    well, trough = _well(), _trough()
    player = FakePlayer(feet)
    tmx = SimpleNamespace(houses=[well, trough], trees=[], tile_size=TILE, water_tiles=set(water), bridges=[],
                          fields=[], width=60, height=60)
    camera = SimpleNamespace(zoom=1.0, x=0, y=0, screen_width=VIEW.width, screen_height=VIEW.height,
                             apply=lambda x, y: (x, y))
    game_map = SimpleNamespace(camera=camera, tmx_map=tmx, map_player=player, puddles=Puddles(tmx))
    owner = Player("Test", 1.0)
    game = SimpleNamespace(player=owner, troughs=Troughs([trough.name]), sounds={"splash_1": 1}, played=[],
                           depot=SimpleNamespace(stats=SimpleNamespace(minigame_tips_seen=[TIP_SEEN]),
                                                 good_stock={}),
                           flock=SimpleNamespace(hens=[]), font=pygame.font.SysFont("arial", 12), game_map=game_map)
    game.play_sound = lambda name, volume=1.0: game.played.append(name)
    game.show_troughs = lambda: trough.show(game.troughs[trough.name].picture(), True)
    state = SimpleNamespace(game=game, date=START_DATE, tool=TOOL, farm_build=None, info_window=None,
                            is_map_visible=True, warnings=[], screen=pygame.Surface((10, 10)), font=game.font,
                            active_house_menu=None)
    state.show_warning = state.warnings.append
    state.show_hint = state.warnings.append
    bucket = WaterBucket()
    bucket.draw(pygame.Surface(VIEW.size), VIEW, game_map, state)
    game.water_bucket = bucket
    return state, bucket, well, trough


def _click(bucket, state, at, button=1):
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button, pos=(round(at[0]), round(at[1])))
    return bucket.handle_event(event, state)


def _on(house):
    """A point on a building's picture."""
    return house.collision_rect.centerx, house.collision_rect.centery - 2


def test_a_new_game_and_an_older_save_have_the_bucket_empty():
    player = Player("x", 1.0)
    assert TOOL in player.tools and player.bucket.empty
    from src.ui.helper_modules.player_inventory import TOOL_INFO
    assert TOOL in TOOL_INFO


def test_a_click_on_the_well_fills_it_and_another_pours_it_back():
    state, bucket, well, _ = _setup()
    held = state.game.player.bucket
    assert _click(bucket, state, _on(well))
    assert held.full and held.fluid == WATER and held.litres == 10
    assert "10 l of water" in state.warnings[-1] and state.game.played == ["splash_1"]
    assert _click(bucket, state, _on(well))
    assert held.empty and state.warnings[-1] == "You pour the water back into the well."


def test_the_trough_takes_the_bucket_by_the_litre_two_to_fill_it():
    state, bucket, well, trough = _setup(feet=(21 * TILE, 10 * TILE + 30))
    held = state.game.player.bucket
    assert _click(bucket, state, _on(trough))
    assert state.warnings[-1] == "Your bucket is empty. Fill it at a well."
    held.fill(WATER)
    assert _click(bucket, state, _on(trough))
    assert state.game.troughs[trough.name].amount == pytest.approx(0.5) and held.empty
    assert trough.shown == "trough_water_2"
    held.fill(WATER)
    _click(bucket, state, _on(trough))
    assert state.game.troughs[trough.name].full
    held.fill(WATER)
    _click(bucket, state, _on(trough))
    assert state.warnings[-1] == "It is full to the brim." and held.full


def test_out_of_reach_it_says_to_step_up():
    state, bucket, well, _ = _setup(feet=(30 * TILE, 30 * TILE))
    assert _click(bucket, state, _on(well))
    assert state.warnings[-1].startswith("Step up to the") and state.game.player.bucket.empty


def test_poured_on_the_ground_beside_the_player_it_leaves_a_puddle():
    state, bucket, *_ = _setup(feet=(30 * TILE, 30 * TILE))
    spot = (31 * TILE, 30 * TILE + 8)
    assert not _click(bucket, state, spot)                    # empty: the click goes on to whatever it was for
    state.game.player.bucket.fill(WATER)
    assert _click(bucket, state, (40 * TILE, 30 * TILE))
    assert state.warnings[-1] == "Pour it out nearer to you." and state.game.player.bucket.full
    assert _click(bucket, state, spot)
    assert state.game.player.bucket.empty and state.warnings[-1] == "You pour 10 l of water onto the ground."
    assert state.game.game_map.puddles.puddle_at(*spot)


def test_poured_into_the_river_it_leaves_no_puddle():
    spot = (31 * TILE, 30 * TILE + 8)
    state, bucket, *_ = _setup(feet=(30 * TILE, 30 * TILE), water={(31, 30)})
    state.game.player.bucket.fill(WATER)
    assert _click(bucket, state, spot)
    assert state.game.player.bucket.empty and not state.game.game_map.puddles.poured


def test_escape_or_a_right_click_puts_it_away():
    state, bucket, *_ = _setup()
    assert _click(bucket, state, (100, 100), button=3) and state.tool is None
    state.tool = TOOL
    assert bucket.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE), state)
    assert state.tool is None


def test_the_pointer_and_the_inventorys_picture_are_full_while_there_is_water_in_it(monkeypatch):
    state, bucket, *_ = _setup()
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (100, 100))
    assert bucket.pointer(state) == "bucket" and water_bucket.picture(state.game) == TOOL_PICTURE
    state.game.player.bucket.fill(WATER, 3)
    assert bucket.pointer(state) == "bucket_full" and water_bucket.picture(state.game) == TOOL_PICTURE_FULL
    assert cursor._tip("bucket") == cursor._BUCKET_LIP
    for name in (TOOL_PICTURE, TOOL_PICTURE_FULL):
        assert os.path.exists(os.path.join("assets", "pictures", name))


def test_hovering_says_what_a_click_would_do(monkeypatch):
    state, bucket, well, trough = _setup()
    game = state.game
    assert water_bucket.what_happens(game, well, water_bucket.WELL) == ("Fill your bucket (10 l)", None)
    assert water_bucket.what_happens(game, trough, water_bucket.TROUGH)[1] == \
        "Your bucket is empty. Fill it at a well."
    game.player.bucket.fill(WATER)
    assert water_bucket.what_happens(game, trough, water_bucket.TROUGH)[0] == "Pour into the trough (0 l of 20 l)"
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: _on(well))
    bucket.draw(pygame.Surface(VIEW.size), VIEW, state.game.game_map, state)      # draws without error


def test_the_town_wells_menu_fills_it_too():
    state, bucket, well, _ = _setup()
    house_click_menu.show_house_menu(state, well, (100, 100))
    assert state.info_window.options[0] == house_click_menu.FILL_BUCKET_OPTION
    state.info_window.callback(house_click_menu.FILL_BUCKET_OPTION)
    assert state.game.player.bucket.full


def _inventory(state):
    from src.ui.helper_modules.player_inventory import PlayerInventory
    state.game.depot.pack_slots = [{"good": None, "qty": 0}]
    state.game.goods = []
    state.game.images = {"goods_icon": {}, "goods_30": {}}
    state.menu_fade_duration = 10
    state.menu_fade_window = None
    state.menu_fade_timer = 0
    window = PlayerInventory(pygame.Surface((1920, 1080)), state)
    state.info_window = window
    window.draw()
    return window


def test_the_inventory_has_the_bare_hand_first_and_a_light_round_what_is_in_hand():
    from src.ui.helper_modules.player_inventory import HAND, TOOLS
    state, *_ = _setup()
    state.tool = None
    window = _inventory(state)
    tools = window._tools()
    assert tools[0] == HAND and tools[1:] == ["building_hammer", "felling_axe", TOOL]
    boxes = [box for box, _ in window.sections[TOOLS].slot_rects]
    assert window.in_hand_box() == boxes[0]                       # nothing in hand: the hand is lit
    assert window.handle_click(boxes[tools.index(TOOL)].center) and state.tool == TOOL
    window = _inventory(state)
    assert window.in_hand_box() == boxes[tools.index(TOOL)]
    # The light falls outside the slot, between it and its neighbours
    gap = boxes[1].left - boxes[0].right
    assert gap >= 2 * 12
    assert window.handle_click(boxes[0].center) and state.tool is None
    assert state.warnings == []                                  # put away without a word
