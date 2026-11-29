"""The churchyard ghost (src/models/ghost.py): when he is out, his fading, his drifting and his bob."""

import random

import pytest

from src.models.map import GHOST_ZONE

from src.models.ghost import (
    BOB_MOVING, BOB_STILL, FADE_S, FOG_FROM, HOVER_PX, MAX_OPACITY, NIGHT_FROM, NIGHT_TO, Ghost, is_haunting,
)

ZONE = (100.0, 200.0, 300.0, 250.0)
NIGHT = 23.0
DAY = 12.0
FOGGY = 0.8


def pin_constants():
    """The numbers these tests rely on."""
    assert (NIGHT_FROM, NIGHT_TO) == (21.0, 4.0)
    assert FOG_FROM == 0.35
    assert FADE_S == 3.0


def make_ghost(seed=1):
    pin_constants()
    return Ghost(ZONE, random.Random(seed))


def run(ghost, seconds, sun=NIGHT, fog=FOGGY, step=0.05):
    for _ in range(round(seconds / step)):
        ghost.update(step, sun, fog)


def inside(ghost):
    x, y, w, h = ZONE
    return x <= ghost.x <= x + w and y <= ghost.y <= y + h


@pytest.mark.parametrize("sun, fog, out", [
    (23.0, 0.8, True), (2.0, 0.5, True), (21.0, 0.35, True),
    (12.0, 0.9, False),          # daytime fog
    (17.0, 0.9, False),          # dusk not yet dark
    (4.0, 0.9, False),           # dawn
    (23.0, 0.34, False),         # a clear night
    (23.0, 0.0, False),
])
def test_out_only_on_foggy_nights(sun, fog, out):
    pin_constants()
    assert is_haunting(sun, fog) is out


def test_not_there_until_called_up():
    ghost = make_ghost()
    run(ghost, 10, sun=DAY)
    assert not ghost.visible
    assert ghost.alpha() == 0.0


def test_fades_in_over_fade_s_and_out_again():
    ghost = make_ghost()
    run(ghost, FADE_S / 2)
    assert 0.4 < ghost.opacity < 0.6
    run(ghost, FADE_S)
    assert ghost.opacity == 1.0
    assert 0.0 < ghost.alpha() <= MAX_OPACITY
    run(ghost, FADE_S / 2, fog=0.0)          # the fog lifts
    assert 0.4 < ghost.opacity < 0.6
    run(ghost, FADE_S, fog=0.0)
    assert not ghost.visible


def test_comes_at_a_spot_of_his_own_each_time():
    ghost = make_ghost()
    run(ghost, 1)
    first = (ghost.x, ghost.y)
    run(ghost, FADE_S * 2, sun=DAY)
    assert not ghost.visible
    run(ghost, 0.1)
    assert (ghost.x, ghost.y) != first
    assert inside(ghost)


def test_stays_in_the_churchyard_while_drifting():
    ghost = make_ghost(seed=7)
    seen_moving = seen_still = False
    for _ in range(4000):
        ghost.update(0.05, NIGHT, FOGGY)
        assert inside(ghost)
        seen_moving |= ghost.moving
        seen_still |= not ghost.moving
    assert seen_moving and seen_still


def test_does_not_move_while_gone():
    ghost = make_ghost()
    place = (ghost.x, ghost.y)
    run(ghost, 30, sun=DAY)
    assert (ghost.x, ghost.y) == place


def test_heads_the_way_he_drifts_and_turns_to_the_viewer_when_still():
    ghost = make_ghost()
    ghost._face(10, 1)
    assert ghost.facing == "right"
    ghost._face(-10, 3)
    assert ghost.facing == "left"
    ghost._face(1, 10)
    assert ghost.facing == "front"
    ghost._face(-1, -10)
    assert ghost.facing == "back"
    # drifting to a target, he arrives and faces front
    ghost.opacity = 1.0
    ghost.target = (ghost.x + 0.1, ghost.y)
    ghost.facing = "right"
    ghost.update(0.1, NIGHT, FOGGY)
    assert not ghost.moving and ghost.facing == "front"


def bob_range(ghost, seconds):
    lifts = []
    for _ in range(round(seconds / 0.02)):
        ghost._bob(0.02)
        lifts.append(ghost.lift())
    return min(lifts), max(lifts)


def test_bobs_more_while_drifting_than_still():
    ghost = make_ghost()
    ghost.target = None
    low, high = bob_range(ghost, 6)
    assert high - low == pytest.approx(2 * BOB_STILL[0], rel=0.02)
    assert (low + high) / 2 == pytest.approx(HOVER_PX, abs=0.05)
    ghost.target = (ghost.x + 1000, ghost.y)
    bob_range(ghost, 2)                      # the bob glides to the drifting one
    low, high = bob_range(ghost, 6)
    assert high - low == pytest.approx(2 * BOB_MOVING[0], rel=0.02)
    assert low > 0                           # always afloat


def test_bob_changes_size_without_a_jump():
    ghost = make_ghost()
    bob_range(ghost, 3)
    ghost.target = (ghost.x + 1000, ghost.y)
    last = ghost.lift()
    for _ in range(200):
        ghost._bob(0.02)
        assert abs(ghost.lift() - last) < 0.6
        last = ghost.lift()


def test_the_map_has_his_churchyard():
    """Map1.tmx's Movements layer holds the rectangle he haunts, inside the churchyard's walls."""
    import xml.etree.ElementTree as ET
    root = ET.parse("assets/tiles/Map1.tmx").getroot()
    zone = next(o for g in root.iter("objectgroup") if g.get("name") == "Movements"
                for o in g.iter("object") if o.get("name") == GHOST_ZONE)
    walls = [o for o in root.iter("object") if o.get("name") == "Fence_Churchyard"]
    left = min(float(o.get("x")) for o in walls)
    right = max(float(o.get("x")) for o in walls) + 64
    top = min(float(o.get("y")) for o in walls)
    bottom = max(float(o.get("y")) for o in walls)
    x, y, w, h = (float(zone.get(k)) for k in ("x", "y", "width", "height"))
    assert left < x and x + w < right
    assert top < y and y + h < bottom


def test_only_goes_where_a_person_could_stand():
    """A blocked band across the middle of the churchyard (a row of graves): he never stops in it."""
    def standable(x, y):
        return not 300 <= y <= 340
    pin_constants()
    ghost = Ghost(ZONE, random.Random(3), standable=standable)
    for _ in range(3000):
        ghost.update(0.05, NIGHT, FOGGY)
        if not ghost.moving:
            assert standable(ghost.x, ghost.y)


def test_follows_the_route_round_what_is_in_the_way():
    """Each way he drifts is the route's points, in order, and he passes through every one of them."""
    asked = []

    def route(start, goal):
        bend = (start[0], goal[1])            # round a corner
        asked.append([start, bend, goal])
        return [start, bend, goal]
    pin_constants()
    ghost = Ghost(ZONE, random.Random(5), route=route)
    passed = []
    for _ in range(3000):
        before = ghost.target
        ghost.update(0.05, NIGHT, FOGGY)
        if before is not None and ghost.target != before:
            passed.append(before)
    assert asked
    for way in asked[:-1]:
        for point in way[1:]:
            assert point in passed


def test_hangs_on_when_there_is_no_way():
    pin_constants()
    ghost = Ghost(ZONE, random.Random(5), route=lambda start, goal: None)
    place = None
    for _ in range(400):
        ghost.update(0.05, NIGHT, FOGGY)
        place = place or (ghost.x, ghost.y)
        assert not ghost.moving and (ghost.x, ghost.y) == place


# --- the mist he comes and goes in, and being walked through -----------------

from src.models.ghost import BANISH_FADE_S, MIST_BURST, TOUCH_PX  # noqa: E402


def test_a_burst_of_mist_where_he_gathers():
    ghost = make_ghost()
    assert ghost.mist == []
    run(ghost, 0.05)
    assert len(ghost.mist) >= MIST_BURST
    assert all(abs(puff.x - ghost.x) < 40 for puff in ghost.mist)


def test_mist_as_he_fades_out_and_it_clears_after():
    ghost = make_ghost()
    run(ghost, FADE_S + 5)               # fully there, the first mist long gone
    assert ghost.opacity == 1.0 and ghost.mist == []
    run(ghost, FADE_S / 2, fog=0.0)
    assert ghost.mist
    run(ghost, FADE_S + 5, fog=0.0)
    assert not ghost.visible and ghost.mist == []


def test_walking_through_him_lays_him_for_the_night():
    ghost = make_ghost()
    run(ghost, FADE_S)
    feet = (ghost.x + TOUCH_PX / 2, ghost.y)
    ghost.update(0.05, NIGHT, FOGGY, feet, "night 1")
    assert ghost.banished
    for _ in range(round(BANISH_FADE_S / 0.05) + 1):
        ghost.update(0.05, NIGHT, FOGGY, None, "night 1")
    assert not ghost.visible
    for _ in range(100):                 # still foggy and dark, but not tonight
        ghost.update(0.05, NIGHT, FOGGY, None, "night 1")
    assert not ghost.visible
    ghost.update(0.05, NIGHT, FOGGY, None, "night 2")
    assert ghost.visible and not ghost.banished


def test_not_laid_by_someone_passing_by():
    ghost = make_ghost()
    run(ghost, FADE_S)
    ghost.update(0.05, NIGHT, FOGGY, (ghost.x + TOUCH_PX * 3, ghost.y), "night 1")
    assert not ghost.banished


def test_hangs_still_and_faces_whoever_speaks_to_him():
    ghost = make_ghost()
    run(ghost, FADE_S + 20)
    ghost.talking_to = "player"
    where = (ghost.x, ghost.y)
    run(ghost, 30)
    assert (ghost.x, ghost.y) == where
    assert ghost.facing == "front"
    ghost.talking_to = None
    run(ghost, 30)
    assert (ghost.x, ghost.y) != where


def test_once_he_has_spoken_he_goes_for_the_night():
    ghost = make_ghost()
    run(ghost, FADE_S)
    ghost.talking_to = "player"
    ghost.say_piece()
    ghost.update(0.05, NIGHT, FOGGY, None, "night 1")
    assert not ghost.banished                # not while the talk lasts
    ghost.talking_to = None
    ghost.update(0.05, NIGHT, FOGGY, None, "night 1")
    assert ghost.banished
    for _ in range(100):
        ghost.update(0.05, NIGHT, FOGGY, None, "night 1")
    assert not ghost.visible
    ghost.update(0.05, NIGHT, FOGGY, None, "night 2")
    assert ghost.visible and not ghost.said_piece


def test_a_menu_closed_without_speaking_keeps_him():
    ghost = make_ghost()
    run(ghost, FADE_S)
    ghost.talking_to = "player"
    ghost.update(0.05, NIGHT, FOGGY, None, "night 1")
    ghost.talking_to = None
    ghost.update(0.05, NIGHT, FOGGY, None, "night 1")
    assert not ghost.banished


# --- his whoosh as he comes and goes ----------------------------------------

from src.models.ghost import (  # noqa: E402
    APPEAR_CUE, SOUND_FAR_PX, SOUND_NEAR_PX, SOUND_VOLUME, VANISH_CUE,
)


def test_heard_once_as_he_comes_and_once_as_he_goes():
    ghost = make_ghost()
    run(ghost, FADE_S + 2)
    assert ghost.cues == [APPEAR_CUE]
    ghost.cues.clear()
    run(ghost, FADE_S + 2, fog=0.0)
    assert ghost.cues == [VANISH_CUE]


def test_heard_as_he_is_walked_through():
    ghost = make_ghost()
    run(ghost, FADE_S)
    ghost.cues.clear()
    ghost.update(0.05, NIGHT, FOGGY, (ghost.x, ghost.y), "night 1")
    assert ghost.cues == [VANISH_CUE]


def test_louder_near_from_his_side_and_not_from_afar():
    ghost = make_ghost()
    ghost.cues.append(APPEAR_CUE)
    ((cue, left, right),) = ghost.take_cues((ghost.x, ghost.y))
    assert cue == APPEAR_CUE and left == right == SOUND_VOLUME
    assert ghost.cues == []
    ghost.cues.append(VANISH_CUE)
    ((_, left, right),) = ghost.take_cues((ghost.x - SOUND_NEAR_PX, ghost.y))   # he is to the right
    assert right > left
    ghost.cues.append(VANISH_CUE)
    middle = ghost.take_cues((ghost.x, ghost.y + (SOUND_NEAR_PX + SOUND_FAR_PX) / 2))
    assert 0 < middle[0][1] < SOUND_VOLUME
    ghost.cues.append(VANISH_CUE)
    assert ghost.take_cues((ghost.x, ghost.y + SOUND_FAR_PX + 1)) == []
    assert ghost.cues == []
