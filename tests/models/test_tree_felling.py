"""Felling trees on the player's land: wood and blows by size, the swing, wiggle and fall, where logs lie."""
from types import SimpleNamespace

import pytest

from src.models import tree_felling as rules
from src.models.tree_felling import FelledTrees, Swing


def test_wood_grows_with_height_from_one_to_five():
    assert rules.MAX_WOOD == 5
    assert rules.wood_yield(1.0, True) == 1                # a sapling still gives one
    assert rules.wood_yield(4.4, False) == 2               # the farm's small pine
    assert rules.wood_yield(6.2, True, 0.7) == 3           # its leaf trees
    assert rules.wood_yield(11.0, True, 2.5) == 5          # the big oaks
    assert rules.wood_yield(40.0, True, 5.0) == 5          # never more


def test_a_pine_gives_less_than_a_leaf_tree_and_a_thick_trunk_more():
    assert rules.wood_yield(7.0, False) < rules.wood_yield(7.0, True)
    assert rules.wood_yield(5.0, True, rules.THICK_STEM_TILES) == rules.wood_yield(5.0, True) + 1


def test_bigger_trees_take_more_blows_within_bounds():
    small, big = rules.blows_needed(4.4, 0.3), rules.blows_needed(11.0, 2.5)
    assert rules.BASE_BLOWS <= small < big <= rules.MAX_BLOWS
    assert rules.blows_needed(100.0, 20.0) == rules.MAX_BLOWS


def test_a_tree_given_up_on_heals_over_a_game_day():
    assert rules.HEAL_HOURS == 24.0
    assert rules.healed_blows(4, 0) == 4
    assert rules.healed_blows(4, 6) == pytest.approx(3.0)       # a quarter of a day: a quarter healed
    assert rules.healed_blows(4, 12) == pytest.approx(2.0)
    assert rules.healed_blows(4, 24) == 0 and rules.healed_blows(4, 100) == 0
    assert rules.health(0, 6) == 1 and rules.health(3, 6) == pytest.approx(0.5) and rules.health(6, 6) == 0


def test_only_trees_on_owned_tiles_count():
    land = SimpleNamespace(owns_tile=lambda tile: tile == (3, 4))
    assert rules.on_own_land(land, 3 * 32 + 10, 5 * 32, 32)        # its foot is a pixel above the base line
    assert not rules.on_own_land(land, 4 * 32 + 10, 5 * 32, 32)
    assert not rules.on_own_land(None, 3 * 32, 5 * 32, 32)


def test_a_tree_falls_away_from_the_player():
    assert rules.fall_side(100.0, 60.0) == 1
    assert rules.fall_side(100.0, 140.0) == -1


def test_the_wiggle_swings_away_first_and_dies_out():
    assert rules.wiggle_angle(0.02, 1) < 0          # its top to the right, pygame turning counter-clockwise
    assert rules.wiggle_angle(0.02, -1) > 0
    assert rules.wiggle_angle(rules.WIGGLE_S, 1) == 0.0
    early = max(abs(rules.wiggle_angle(t / 100, 1)) for t in range(0, 20))
    late = max(abs(rules.wiggle_angle(rules.WIGGLE_S - 0.15 + t / 100, 1)) for t in range(0, 15))
    assert late < early <= rules.WIGGLE_DEG * (1 + rules.WIGGLE_GROWTH)


def test_the_fall_speeds_up_lands_flat_and_bounces():
    assert rules.fall_angle(0.0, 1) == 0.0
    quarter, half = abs(rules.fall_angle(rules.FALL_S / 4, 1)), abs(rules.fall_angle(rules.FALL_S / 2, 1))
    assert half > 2 * quarter                        # faster and faster
    assert rules.fall_angle(rules.FALL_S, 1) == pytest.approx(-90.0)
    assert rules.fall_angle(rules.FALL_S, -1) == pytest.approx(90.0)
    bounce = abs(rules.fall_angle(rules.FALL_S + rules.BOUNCE_S / 2, 1))
    assert 90.0 - rules.BOUNCE_DEG <= bounce < 90.0
    assert not rules.landed(rules.FALL_S - 0.01) and rules.landed(rules.FALL_S)
    assert rules.fade(rules.FALL_S) == 1.0 and rules.fade(rules.FALL_S + rules.FADE_S) == pytest.approx(0.0)
    assert rules.fall_over(rules.FALL_S + max(rules.BOUNCE_S, rules.FADE_S))


def test_a_swing_lifts_strikes_once_and_comes_back():
    swing = Swing(strike_angle=19.0)
    assert swing.angle() == pytest.approx(rules.REST_ANGLE)
    strikes = [swing.advance(1 / 60) for _ in range(int(Swing.LENGTH * 60) + 2)]
    assert strikes.count(True) == 1
    assert swing.done and swing.angle() == pytest.approx(rules.REST_ANGLE)
    swing = Swing(19.0)
    swing.advance(rules.LIFT_S + rules.TOP_S / 2)
    assert swing.angle() == pytest.approx(rules.TOP_ANGLE)
    swing.advance(rules.TOP_S / 2 + rules.STRIKE_S + rules.HOLD_S / 2)
    assert swing.angle() == pytest.approx(19.0)


def test_the_logs_lie_along_the_trunk_on_its_side_the_same_every_time():
    spots = rules.log_spots((1000.0, 500.0), 320.0, 1, 4, 32, seed=7)
    assert len(spots) == 4 and spots == rules.log_spots((1000.0, 500.0), 320.0, 1, 4, 32, seed=7)
    assert all(x > 1000 for x, _ in spots)
    assert all(abs(y - 500) <= rules.LOG_JITTER_PX for _, y in spots)
    assert max(x for x, _ in spots) <= 1000 + 320 * rules.LOGS_REACH + 0.2 * 32
    left = rules.log_spots((1000.0, 500.0), 320.0, -1, 3, 32, seed=7)
    assert all(x < 1000 for x, _ in left)
    assert rules.log_spots((0, 0), 100, 1, 0, 32, 1) == []


def test_the_felled_trees_are_saved_by_id():
    felled = FelledTrees()
    felled.add(1696)
    felled.add(1697)
    copy = FelledTrees()
    copy.load(felled.to_save())
    assert copy.ids == {1696, 1697} and 1696 in copy
    copy.load(None)                                   # a save from before the axe
    assert len(copy) == 0
    copy.load([3, "x", None])
    assert copy.ids == {3}
