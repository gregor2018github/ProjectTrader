"""The felling axe: taken in hand, a tree on the player's land chopped blow by blow until it falls and leaves
its wood lying; the swinging figure drawn in the player's place; the felled tree off the map for good."""
from types import SimpleNamespace

import pygame
import pytest

from src.models import tree_felling as rules
from src.models.ground_items import GroundItems
from src.models.map import TMXMap
from src.models.spatial_index import SpatialIndex
from src.models.tree import Tree
from src.models.tree_felling import FelledTrees
from src.ui.helper_modules import felling_axe
from src.ui.helper_modules.felling_axe import (
    MESSAGES, REACH_TILES, TIP_SEEN, TOOL, FellingAxe, lean_tree, take_in_hand,
)
from tests.fakes import START_DATE

TILE = 32
VIEW = pygame.Rect(0, 0, 1200, 900)
DT = 1 / 60


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))


@pytest.fixture
def pressed(monkeypatch):
    held = {"left": True}
    monkeypatch.setattr(pygame.mouse, "get_pressed", lambda *a, **k: (held["left"], False, False))
    return held


class FakePlayer:
    """The map player as the axe uses it: where the feet are, and the height of the standing sprite."""

    hair = None
    sprite_height = 52
    vel_x = vel_y = 0
    animator = None

    def __init__(self, feet):
        self._feet = feet

    @property
    def feet(self):
        return self._feet

    def place_feet(self, x, y):
        self._feet = (x, y)

    def stop_footstep_sound(self):
        pass


class FakeMap:
    """The parts of TMXMap felling touches, with its own remove_tree and set_felled."""

    remove_tree = TMXMap.remove_tree
    set_felled = TMXMap.set_felled
    tile_size = TILE

    def __init__(self, trees):
        self.trees = list(trees)
        self.felled_trees = {}
        self.tree_poses = {}
        self.tree_index = SpatialIndex()
        for tree in self.trees:
            self.tree_index.add(tree, pygame.Rect(int(tree.x), int(tree.y) - 200, 200, 200))

    def is_standable(self, x, y):
        return True


def _tree(x=10 * TILE, y=20 * TILE, tmx_id=1697):
    tree = Tree(x, y, "Tree_10.png", stem_position=1.5, stem_thick=0.6, tile_size=TILE, broadleaf=False)
    tree.tmx_id = tmx_id
    return tree


def _setup(owned=True, feet=None):
    tree = _tree()
    tx, ty = tree.trunk
    land = SimpleNamespace(owns_tile=lambda tile: owned)
    tmx = FakeMap([tree])
    player = FakePlayer(feet or (tx - 50, ty + 4))
    game = SimpleNamespace(farm=SimpleNamespace(land=land, set_trees=lambda tiles: setattr(game, "farm_trees", tiles)),
                           depot=SimpleNamespace(stats=SimpleNamespace(minigame_tips_seen=[TIP_SEEN],
                                                                       trees_felled=0)),
                           sounds={"chop_1": 1, "sack_drop_1": 1}, played=[],
                           ground_items=GroundItems(), felled_trees=FelledTrees(),
                           font=pygame.font.SysFont("arial", 12))
    game.play_sound = lambda name, volume=1.0: game.played.append(name)
    state = SimpleNamespace(game=game, date=START_DATE, tool=TOOL, farm_build=None, info_window=None,
                            is_map_visible=True, warnings=[], events=[], screen=pygame.Surface((10, 10)), font=game.font)
    state.show_warning = state.warnings.append
    state.show_hint = state.warnings.append
    state.log_event = lambda kind, text: state.events.append((kind, text))
    camera = SimpleNamespace(zoom=1.0, x=0, y=0, screen_width=VIEW.width, screen_height=VIEW.height,
                             apply=lambda x, y: (x, y))
    game_map = SimpleNamespace(camera=camera, tmx_map=tmx, map_player=player)
    game.game_map = game_map
    axe = FellingAxe()
    axe.draw(pygame.Surface(VIEW.size), VIEW, game_map, state)
    game.felling_axe = axe
    return state, axe, tree


def _click(axe, state, tree, button=1):
    tx, ty = tree.trunk
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button, pos=(int(tx), int(ty - 10)))
    return axe.handle_event(event, state)


def _run(axe, state, seconds):
    for _ in range(int(seconds / DT)):
        axe.update(DT, state)


@pytest.fixture(autouse=True)
def nothing_else_on_the_map(monkeypatch):
    import src.ui.helper_modules.figurine_click_menu as menus
    monkeypatch.setattr(menus, "get_hovered_map_object", lambda *a, **k: None)


def test_taking_the_axe_in_hand_and_putting_it_away():
    state, axe, _ = _setup()
    state.tool = None
    take_in_hand(state)
    assert state.tool == TOOL and state.warnings == []           # nothing said: the pointer shows it
    take_in_hand(state)
    assert state.tool is None


def test_a_tree_off_the_players_land_is_refused(pressed):
    state, axe, tree = _setup(owned=False)
    assert _click(axe, state, tree)
    assert state.warnings == [MESSAGES["not_own"]] and axe.target is None


def test_a_tree_too_far_off_is_refused(pressed):
    state, axe, tree = _setup(feet=(10 * TILE + 48 + (REACH_TILES + 1) * TILE, 20 * TILE))
    assert _click(axe, state, tree)
    assert state.warnings == [MESSAGES["far"]] and axe.target is None


def test_the_player_steps_up_beside_the_trunk_facing_it(pressed):
    state, axe, tree = _setup()
    assert _click(axe, state, tree)
    assert axe.target is tree
    _run(axe, state, 0.5)
    fx, fy = state.game.game_map.map_player.feet
    tx, ty = tree.trunk
    assert fx < tx and fy == ty + felling_axe.STAND_IN_FRONT_PX
    assert axe.work.facing_right


def test_holding_the_button_chops_it_down_and_its_wood_lies_where_it_fell(pressed):
    state, axe, tree = _setup()
    game = state.game
    needed = axe.needed(tree)
    wood = axe.wood_of(tree)
    assert 1 <= wood <= rules.MAX_WOOD
    _click(axe, state, tree)
    # Each blow wiggles the tree and sounds a chop, until the last
    _run(axe, state, 0.3 + rules.Swing.LENGTH * (needed - 1) + rules.Swing.STRIKE_AT * 0.5)
    assert axe.blows[tree.tmx_id] == needed - 1 and axe.falling is None
    assert game.played.count("chop_1") == needed - 1
    _run(axe, state, rules.Swing.LENGTH)
    assert axe.falling is not None and axe.target is None
    assert tree in game.game_map.tmx_map.tree_poses
    _run(axe, state, rules.FALL_S + 0.05)
    # It has landed: its wood lies on the side away from the player
    assert len(game.ground_items) == wood
    assert all(item.good == rules.WOOD_GOOD and item.x > tree.trunk[0] for item in game.ground_items)
    _run(axe, state, 1.0)
    assert tree not in game.game_map.tmx_map.trees and game.felled_trees.ids == {tree.tmx_id}
    assert game.depot.stats.trees_felled == 1 and hasattr(game, "farm_trees")
    assert tree not in game.game_map.tmx_map.tree_poses


def test_a_click_gives_one_swing_and_letting_go_stops(pressed):
    state, axe, tree = _setup()
    _click(axe, state, tree)
    pressed["left"] = False
    _run(axe, state, 0.3 + rules.Swing.LENGTH * 3)
    assert axe.blows[tree.tmx_id] == 1 and axe.target is None


def test_a_tree_given_up_on_heals_over_a_game_day(pressed):
    import datetime
    state, axe, tree = _setup()
    needed = axe.needed(tree)
    _click(axe, state, tree)
    pressed["left"] = False
    _run(axe, state, 0.3 + rules.Swing.LENGTH * 2)
    assert axe.health_of(tree, state.date) == pytest.approx(1 - 1 / needed)
    state.date = START_DATE + datetime.timedelta(hours=12)
    assert axe.health_of(tree, state.date) == pytest.approx(1 - 0.5 / needed)
    # Struck again half healed: the half blow still showing and the new one
    _click(axe, state, tree)
    _run(axe, state, 0.3 + rules.Swing.LENGTH * 2)
    assert axe.blows_on(tree, state.date) == pytest.approx(1.5)
    state.date += datetime.timedelta(hours=24)
    assert axe.health_of(tree, state.date) == 1 and tree.tmx_id not in axe.blows


def test_the_health_bar_shows_while_chopping_and_a_moment_after(pressed, monkeypatch):
    drawn = []
    monkeypatch.setattr(felling_axe, "draw_health_bar", lambda screen, rect, health: drawn.append(health))
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (0, 0))      # pointing at nothing
    state, axe, tree = _setup()
    game_map = state.game.game_map
    screen = pygame.Surface(VIEW.size)
    _click(axe, state, tree)
    pressed["left"] = False
    _run(axe, state, 0.3 + rules.Swing.LENGTH)
    axe.draw(screen, VIEW, game_map, state)
    assert drawn and drawn[-1] == pytest.approx(1 - 1 / axe.needed(tree))
    _run(axe, state, felling_axe.BAR_LINGER_S + 0.1)
    drawn.clear()
    axe.draw(screen, VIEW, game_map, state)
    assert drawn == []


def test_the_bar_over_a_tall_tree_stays_in_the_view(monkeypatch):
    rects = []
    monkeypatch.setattr(felling_axe, "draw_health_bar", lambda screen, rect, health: rects.append(rect.copy()))
    state, axe, tree = _setup()
    tree.y = 30                                              # its top far above the view
    axe.target = tree
    axe.draw(pygame.Surface(VIEW.size), VIEW, state.game.game_map, state)
    assert rects and rects[0].top >= VIEW.top


def test_walking_off_stops_the_chopping(pressed):
    state, axe, tree = _setup()
    _click(axe, state, tree)
    _run(axe, state, 0.3)
    state.game.game_map.map_player.vel_x = 1
    axe.update(DT, state)
    assert axe.target is None and axe.work.swing is None


def test_escape_and_a_right_click_put_it_away(pressed):
    state, axe, tree = _setup()
    assert _click(axe, state, tree, button=3)
    assert state.tool is None
    state.tool = TOOL
    assert axe.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE), state)
    assert state.tool is None


def test_the_swinging_figure_takes_the_players_place_in_the_queue(pressed):
    state, axe, tree = _setup()
    player = state.game.game_map.map_player
    own = pygame.Surface((32, 52), pygame.SRCALPHA)
    queue = [{'sprite': own, 'pos': (0, 0), 'y_sort': 1, 'owner': player}]
    axe.queue_entries(queue, state.game.game_map, 0, 0)
    assert queue[0]['sprite'] is own                       # not chopping: the player's own frame
    _click(axe, state, tree)
    _run(axe, state, 0.6)
    axe.queue_entries(queue, state.game.game_map, 0, 0)
    entry = next(e for e in queue if e.get('owner') is player)
    assert entry['sprite'] is not own and entry['sprite'].get_height() >= player.sprite_height - 2
    assert any('owner' not in e for e in queue)            # the chips flying


def test_a_leaning_tree_keeps_its_foot_in_place():
    tree = _tree(0, 300)
    sprite = tree.get_scaled_sprite(1.0)
    foot = (tree.stem_position * TILE, 300)
    turned, (x, y) = lean_tree(sprite, tree, 1.0, 0, 300 - sprite.get_height(), -90.0, 1.0)
    assert turned.get_width() == sprite.get_height()
    # Lying to the right about its foot: the picture starts at the foot, the part left of the trunk now above it
    assert abs(x - foot[0]) <= 2 and abs(y - (foot[1] - foot[0])) <= 2


def test_felled_trees_come_off_the_map_and_back_with_another_save():
    one, two = _tree(tmx_id=1), _tree(100, 300, tmx_id=2)
    tmx = FakeMap([one, two])
    tmx.set_felled({1})
    assert tmx.trees == [two] and tmx.tree_index.query(pygame.Rect(0, 0, 2000, 2000)) == [two]
    tmx.set_felled(set())
    assert set(tmx.trees) == {one, two} and len(tmx.tree_index) == 2


def test_the_spatial_index_leaves_out_what_was_taken():
    index = SpatialIndex()
    a, b = object(), object()
    index.add(a, pygame.Rect(0, 0, 10, 10))
    index.add(b, pygame.Rect(5, 5, 10, 10))
    index.discard(a)
    assert index.query(pygame.Rect(0, 0, 20, 20)) == [b] and len(index) == 1
    index.restore(a)
    assert index.query(pygame.Rect(0, 0, 20, 20)) == [a, b]


def test_the_axe_is_among_the_tools_of_a_new_game_and_an_older_save():
    from src.models.player import Player
    assert felling_axe.TOOL in Player("x", 1.0).tools
    from src.ui.helper_modules.player_inventory import TOOL_INFO
    assert TOOL in TOOL_INFO


def test_with_their_own_side_of_the_trunk_blocked_they_go_round(pressed):
    state, axe, tree = _setup()
    tmx = state.game.game_map.tmx_map
    tmx.is_standable = lambda x, y: x > tree.trunk[0]
    _click(axe, state, tree)
    _run(axe, state, 1.0)
    assert state.game.game_map.map_player.feet[0] > tree.trunk[0] and not axe.work.facing_right
