"""The building hammer: taken in hand from the inventory, held on a plan beside the player, blow by blow."""
from types import SimpleNamespace

import pygame
import pytest

from src.sim.farm.farm import Farm
from src.sim.farm.owner import Purse
from src.ui import cursor
from src.ui.helper_modules import building_hammer
from src.ui.helper_modules.building_hammer import (
    HAMMER_SECONDS_PER_HOUR, REACH_TILES, STROKE_SECONDS, TIP_SEEN, TOOL, BuildingHammer, put_away, take_in_hand,
)
from tests.fakes import START_DATE
from tests.sim.farm.conftest import fence_rect, make_config

TILE = 32
VIEW = pygame.Rect(0, 0, 900, 700)


@pytest.fixture(autouse=True)
def display():
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))


@pytest.fixture(autouse=True)
def no_coin_feedback(monkeypatch):
    import src.ui.transaction_feedback as feedback
    monkeypatch.setattr(feedback, "on_money_spent", lambda state, amount: None)


@pytest.fixture
def depot():
    """10,000 coins, the starting storage and the pack (constants.py's: ten hands of one unit each)."""
    from src.models.depot import Depot
    return Depot(money=10_000, fee_rate=0.02, storage_capacity=100, goods=("Wood", "Stone"))


@pytest.fixture
def pressed(monkeypatch):
    """Whether the left button is held, as the hammer reads it each frame."""
    held = {"left": True}
    monkeypatch.setattr(pygame.mouse, "get_pressed", lambda *a, **k: (held["left"], False, False))
    return held


def _setup(depot, feet=(3 * TILE, 5 * TILE + 8)):
    """A farm with a fenced pen of 8 x 8 tiles at the top left and a trough planned at (2, 3), the player
    standing just below it, a real depot behind the hammer, the map seen from (0, 0) at zoom 1."""
    farm = Farm(make_config(), 1, START_DATE)
    crew = Purse(10_000, {"Wood": 500})
    for plot in ((0, 0), (1, 0), (0, 1), (1, 1)):
        farm.buy_plot(plot, crew)
    fence_rect(farm, crew, 0, 0, 8, 8, now=START_DATE)
    assert farm.plan("trough", (2, 3)).ok
    plan = max(farm.layout.structures.values(), key=lambda s: s.id)
    synced = []
    game = SimpleNamespace(farm=farm, depot=depot, player=SimpleNamespace(tools=[TOOL]), sounds={}, synced=synced,
                           farm_map=SimpleNamespace(sync=synced.append), font=pygame.font.SysFont("arial", 12))
    state = SimpleNamespace(game=game, date=START_DATE, tool=TOOL, farm_build=None, info_window=None,
                            is_map_visible=True, warnings=[], screen=pygame.Surface((1920, 1080)), font=game.font)
    state.show_warning = state.warnings.append
    game.state = state
    game_map = SimpleNamespace(camera=SimpleNamespace(zoom=1.0, x=0, y=0, apply=lambda x, y: (x, y)),
                               tmx_map=SimpleNamespace(tile_size=TILE),
                               map_player=SimpleNamespace(feet=feet))
    hammer = BuildingHammer()
    hammer.draw(pygame.Surface(VIEW.size), VIEW, game_map, state)
    game.building_hammer = hammer
    return state, hammer, plan


def _carry(depot, good, units):
    """Put goods in the player's hands (the pack), as carrying them out of a storage would."""
    assert depot.receive_goods(good, units, START_DATE) and depot.carried(good) >= units


def _press(hammer, state, pos=(2 * TILE + 20, 3 * TILE + 16)):
    return hammer.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos), state)


def test_holding_the_button_on_a_plan_raises_it_blow_by_blow_out_of_what_is_carried(depot, pressed):
    state, hammer, plan = _setup(depot)
    trough = state.game.farm.config.structure("trough")
    _carry(depot, "Wood", trough.wood)
    money = depot.money
    assert _press(hammer, state) and hammer.working == plan.id
    hammer.update(0.01, state)                                # the first blow falls at once
    assert plan.paid and depot.money == pytest.approx(money - trough.coin)
    assert hammer._strike > 0                                 # the pointer swung down
    seconds = trough.build_hours * HAMMER_SECONDS_PER_HOUR
    for _ in range(int(seconds / STROKE_SECONDS) + 3):
        hammer.update(STROKE_SECONDS, state)
    assert plan.built and hammer.working is None
    assert depot.carried("Wood") == 0 and any("built" in w for w in state.warnings)
    assert state.game.synced                                  # the map was told after each blow


def test_the_work_stops_when_the_button_is_let_go_and_goes_on_from_there(depot, pressed):
    state, hammer, plan = _setup(depot)
    _carry(depot, "Wood", 1)
    _press(hammer, state)
    hammer.update(STROKE_SECONDS, state)
    worked = plan.worked
    assert worked > 0
    pressed["left"] = False
    hammer.update(STROKE_SECONDS, state)
    assert hammer.working is None and plan.worked == worked
    pressed["left"] = True
    _press(hammer, state)
    hammer.update(STROKE_SECONDS, state)
    assert plan.worked > worked


def test_too_far_from_the_plan_or_standing_in_it_nothing_is_done(depot, pressed):
    state, hammer, plan = _setup(depot, feet=(2 * TILE + (REACH_TILES + 3) * TILE, 3 * TILE))
    _carry(depot, "Wood", 1)
    assert _press(hammer, state) and hammer.working is None
    assert "Step up to the Trough" in state.warnings[-1]
    state, hammer, plan = _setup(depot, feet=(2 * TILE + 20, 3 * TILE + 20))
    assert _press(hammer, state) and hammer.working is None and "out of the way" in state.warnings[-1]


def test_without_the_wood_in_hand_it_says_what_to_carry(depot, pressed):
    state, hammer, plan = _setup(depot)
    depot.good_stock["Wood"] = 50                              # in the storage, not carried
    assert _press(hammer, state) and hammer.working is None
    assert "Wood in your hands" in state.warnings[-1] and plan.worked == 0 and not plan.paid


def test_a_click_on_no_plan_is_left_to_the_map_and_escape_puts_the_hammer_away(depot):
    state, hammer, plan = _setup(depot)
    assert not _press(hammer, state, pos=(20 * TILE, 20 * TILE))
    escape = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
    assert hammer.handle_event(escape, state) and state.tool is None
    assert not _press(hammer, state)                           # out of hand: the hammer takes nothing


def test_taken_in_hand_the_first_time_it_explains_itself_once(depot):
    state, hammer, plan = _setup(depot)
    put_away(state)
    take_in_hand(state)
    assert state.tool == TOOL and state.info_window is not None
    assert TIP_SEEN in depot.stats.minigame_tips_seen
    state.info_window = None
    take_in_hand(state)                                        # in hand already: put away
    assert state.tool is None
    take_in_hand(state)
    assert state.tool == TOOL and state.info_window is None and state.warnings


def test_the_pointer_is_the_hammer_only_over_the_map_and_its_face_is_the_hotspot(depot, monkeypatch):
    state, hammer, plan = _setup(depot)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (100, 100))
    assert hammer.pointer(state) == "hammer"
    hammer._strike = 0.1
    assert hammer.pointer(state) == "hammer_strike"
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (VIEW.right + 50, 100))
    assert hammer.pointer(state) is None
    tip, turned = cursor._tip("hammer"), cursor._tip("hammer_strike")
    assert tip == cursor._HAMMER_FACE
    assert 0 < turned[0] < 1 and 0 < turned[1] < 1 and turned[1] > tip[1]   # swung down, the face lower


def test_the_inventory_shows_the_hammer_and_a_click_takes_it_in_hand(depot):
    from src.ui.helper_modules.player_inventory import TOOLS, PlayerInventory
    state, hammer, plan = _setup(depot)
    put_away(state)
    depot.stats.minigame_tips_seen.append(TIP_SEEN)
    state.game.goods = []
    state.game.images = {"goods_icon": {}, "goods_30": {}}
    state.menu_fade_duration = 10
    window = PlayerInventory(state.screen, state)
    window.draw()
    box = window.sections[TOOLS].slot_rects[0][0]
    assert window.handle_click(box.center) and state.tool == TOOL
