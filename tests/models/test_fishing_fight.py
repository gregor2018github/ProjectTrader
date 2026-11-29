"""The fishing fight: the bar with its momentum, the fish by its kind, the catch meter and the perfect catch."""

import datetime
import os
import random
from collections import deque
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import pytest

from src.models.minigames import fishing, fishing_scene
from src.models.minigames.fishing import Fight, FishingMinigame
from src.models.minigames.fishing_pond import Fish, SPECIES
from src.models.statistics import Statistics

DT = 1 / 60
SMALL = ("roach", 20)
BIG = ("pike", 100)


def make_fight(kind, seed=1, hold=0.8):
    rng = random.Random(seed)
    fish = Fish(SPECIES[kind[0]], rng)
    fish.cm = kind[1]
    fish.x, fish.y = 194.0, 90.0
    return Fight(fish, hold, rng)


def under_way(kind=SMALL, **args):
    """A fight past its first moments."""
    fight = make_fight(kind, **args)
    fight.grace = 0.0
    return fight


def player_who_sees(late_frames, ahead):
    """Sees the fish and the bar so many frames late, and reckons the bar's way so many seconds ahead."""
    seen = deque()

    def player(fight):
        seen.append((fight.fish_at, fight.bar_at, fight.bar_v))
        if len(seen) > late_frames + 1:
            seen.popleft()
        fish_at, bar_at, bar_v = seen[0]
        return bar_at + bar_v * ahead < fish_at
    return player


def sharp():
    return player_who_sees(6, 0.28)


def fair():
    """About what a person manages: a quarter of a second late."""
    return player_who_sees(14, 0.3)


def play(fight, player, seconds=120.0):
    """Runs the fight; returns how it ended."""
    while fight.t < seconds:
        for event in fight.update(DT, player(fight)):
            if event in ("land", "free"):
                return event
    return "time"


def landed(kind, make_player, seeds=30):
    return sum(play(make_fight(kind, seed), make_player()) == "land" for seed in range(seeds))


class TestTheBar:
    def test_it_starts_over_the_fish(self):
        for seed in range(10):
            assert make_fight(BIG, seed).fish_in_bar

    def test_holding_makes_it_rise_and_letting_go_makes_it_fall(self):
        fight = under_way()
        fight.bar_at, fight.bar_v = 0.5, 0.0
        for _ in range(20):
            fight._move_bar(DT, True)
        high = fight.bar_at
        assert high > 0.5
        fight.bar_at, fight.bar_v = 0.5, 0.0
        for _ in range(20):
            fight._move_bar(DT, False)
        assert fight.bar_at < 0.5

    def test_it_keeps_moving_a_moment_after_letting_go(self):
        fight = under_way()
        fight.bar_at, fight.bar_v = 0.3, 0.0
        for _ in range(30):
            fight._move_bar(DT, True)
        at, speed = fight.bar_at, fight.bar_v
        assert speed > 0
        fight._move_bar(DT, False)
        assert fight.bar_at > at

    def test_it_stays_in_the_column_and_bounces_off_its_foot(self):
        fight = under_way()
        for _ in range(60 * 4):
            fight._move_bar(DT, False)
            assert fight.bar_at >= fight.bar_h / 2
        fight.bar_at, fight.bar_v = fight.bar_h / 2 + 0.001, -0.8
        fight._move_bar(DT, False)
        assert fight.bar_v > 0
        for _ in range(60 * 4):
            fight._move_bar(DT, True)
            assert fight.bar_at <= 1 - fight.bar_h / 2

    def test_quick_taps_keep_it_hovering(self):
        fight = under_way()
        fight.bar_at, fight.bar_v = 0.5, 0.0
        spots = []
        for _ in range(60 * 5):
            fight._move_bar(DT, fight.bar_at + fight.bar_v * 0.28 < 0.5)
            spots.append(fight.bar_at)
        assert max(spots) - min(spots) < 0.15


class TestTheFish:
    @pytest.mark.parametrize("key", sorted(SPECIES))
    def test_every_kind_has_a_way_of_moving(self, key):
        assert SPECIES[key].style in fishing.STYLES

    def test_it_moves_by_itself_and_stays_in_the_column(self):
        fight = under_way(BIG)
        spots = []
        for _ in range(60 * 30):
            fight._swim(DT)
            spots.append(fight.fish_at)
        assert min(spots) >= 0 and max(spots) <= 1
        assert max(spots) - min(spots) > 0.5

    @staticmethod
    def mean_place(key, cm=30):
        total, frames = 0.0, 0
        for seed in range(6):
            fight = under_way((key, cm), seed=seed)
            for _ in range(60 * 40):
                fight._swim(DT)
                total += fight.fish_at
                frames += 1
        return total / frames

    def test_a_sinker_keeps_low_and_a_floater_high(self):
        assert self.mean_place("bream") < 0.45 < 0.55 < self.mean_place("rudd")

    def test_a_darter_turns_oftener_and_sharper_than_a_smooth_one(self):
        def travel(key, cm):
            fight, way, last = under_way((key, cm)), 0.0, None
            for _ in range(60 * 40):
                fight._swim(DT)
                way += abs(fight.fish_at - last) if last is not None else 0.0
                last = fight.fish_at
            return way
        assert travel("perch", 25) > 1.3 * travel("roach", 25)

    def test_a_bigger_one_goes_faster_and_leaves_a_smaller_bar(self):
        small, big = make_fight(SMALL), make_fight(BIG)
        assert big.max_speed > small.max_speed
        assert big.bar_h < small.bar_h

    def test_it_holds_still_for_the_first_moments_and_the_meter_too(self):
        fight = make_fight(BIG)
        at, meter = fight.fish_at, fight.catch
        for _ in range(int(fishing.GRACE_S / DT) - 1):
            fight.update(DT, False)
        assert fight.fish_at == at and fight.catch == meter

    def test_it_shows_in_the_pond_at_its_depth_and_nearer_the_bank_as_the_meter_fills(self):
        fight = under_way(("bream", 40))
        fight._swim = lambda dt: None
        fight.fish_at = 0.9
        for _ in range(120):
            fight.update(DT, False)
            fight.bar_at, fight.bar_v = 0.9, 0.0
        shallow = fight.fish.y
        fight.fish_at = 0.1
        for _ in range(120):
            fight.update(DT, False)
            fight.bar_at, fight.bar_v = 0.1, 0.0
        assert fight.fish.y > shallow + 10
        assert fight.fish.x < fight.from_x


class TestTheMeter:
    def test_it_fills_with_the_fish_in_the_bar_and_drains_out_of_it(self):
        fight = under_way()
        fight._swim = lambda dt: None
        fight.fish_at, fight.bar_at, fight.bar_v, fight.catch = 0.5, 0.5, 0.0, 0.5
        fight.update(DT, True)
        assert fight.catch == pytest.approx(0.5 + fight.fill * DT)
        fight.fish_at, fight.bar_at, fight.catch = 0.95, 0.2, 0.5
        fight.update(DT, False)
        assert fight.catch == pytest.approx(0.5 - fight.drain * DT)

    def test_full_lands_it_and_empty_loses_it(self):
        fight = under_way()
        fight._swim = lambda dt: None
        fight.fish_at, fight.bar_at, fight.bar_v, fight.catch = 0.5, 0.5, 0.0, 0.9999
        assert "land" in fight.update(DT, True)
        fight.fish_at, fight.bar_at, fight.catch = 0.95, 0.2, 0.0001
        assert "free" in fight.update(DT, False)

    def test_a_better_strike_starts_it_higher(self):
        assert make_fight(SMALL, hold=1.0).catch > make_fight(SMALL, hold=0.8).catch > make_fight(SMALL, hold=0.55).catch

    def test_a_bigger_fish_takes_longer_and_drains_faster(self):
        small, big = make_fight(SMALL), make_fight(BIG)
        assert big.fill < small.fill
        assert big.drain > small.drain


class TestThePerfectCatch:
    def test_a_fish_that_left_the_bar_is_no_longer_perfect(self):
        fight = under_way()
        assert fight.perfect
        fight._swim = lambda dt: None
        fight.fish_at, fight.bar_at = 0.95, 0.2
        fight.update(DT, False)
        assert not fight.perfect

    def test_the_first_moments_do_not_count(self):
        fight = make_fight(SMALL)
        fight.fish_at, fight.bar_at = 0.95, 0.2
        fight.update(DT, False)
        assert fight.perfect


class TestWhoLandsWhat:
    """Simulated players, all on the same fish: the fight's balance."""

    @pytest.mark.parametrize("kind", (("roach", 16), ("roach", 28), ("rudd", 22), ("perch", 25), ("bream", 40)))
    def test_a_fair_player_lands_the_common_fish(self, kind):
        assert landed(kind, fair) >= 25

    @pytest.mark.parametrize("kind", (("carp", 55), ("eel", 60), ("pike", 65), ("golden_carp", 60)))
    def test_a_sharp_player_lands_the_big_ones(self, kind):
        assert landed(kind, sharp) >= 20

    def test_the_biggest_is_hard_but_can_be_done(self):
        assert 0 < landed(BIG, sharp) < 30
        assert landed(BIG, fair) < landed(("perch", 25), fair)

    @pytest.mark.parametrize("kind", (("roach", 28), ("perch", 25), ("bream", 40), ("tench", 35), ("rudd", 22), ("pike", 65)))
    def test_just_holding_mostly_loses_it(self, kind):
        assert landed(kind, lambda: (lambda fight: True)) <= 15     # a floater, up there anyway, is the most it gets

    @pytest.mark.parametrize("kind", (("roach", 28), ("perch", 25), ("bream", 40), ("tench", 35), ("rudd", 22), ("pike", 65)))
    def test_never_pressing_mostly_loses_it(self, kind):
        assert landed(kind, lambda: (lambda fight: False)) <= 10


class TestTheNewKinds:
    """The running waters' and the sea's fish keep the same balance: the common ones for anyone,
    the big ones for a sharp player, the rare giants hard but done."""

    @pytest.mark.parametrize("kind", (("dace", 18), ("gudgeon", 11), ("chub", 35), ("trout", 33), ("herring", 23),
                                      ("flounder", 30), ("cod", 60), ("mackerel", 31), ("garfish", 55)))
    def test_a_fair_player_lands_the_common_fish(self, kind):
        assert landed(kind, fair) >= 25

    @pytest.mark.parametrize("kind", (("barbel", 49), ("barbel", 80), ("cod", 100), ("chub", 60), ("trout", 55)))
    def test_a_sharp_player_lands_the_big_ones(self, kind):
        assert landed(kind, sharp) >= 25

    @pytest.mark.parametrize("kind", (("salmon", 76), ("wels", 132), ("sturgeon", 157)))
    def test_the_rare_ones_are_for_a_sharp_player(self, kind):
        assert landed(kind, fair) == 0
        assert 10 <= landed(kind, sharp) < 30

    @pytest.mark.parametrize("kind", (("salmon", 110), ("wels", 200), ("sturgeon", 250)))
    def test_the_biggest_rare_ones_are_hard_but_can_be_done(self, kind):
        assert 0 < landed(kind, sharp) < 20

    def test_a_cod_and_a_flounder_keep_low_and_a_salmon_runs_the_whole_column(self):
        low, high = TestTheFish.mean_place("cod", 60), TestTheFish.mean_place("flounder", 30)
        assert low < 0.4 and high < 0.4
        spots = []
        for seed in range(4):
            fight = under_way(("salmon", 76), seed=seed)
            for _ in range(60 * 30):
                fight._swim(DT)
                spots.append(fight.fish_at)
        assert min(spots) < 0.15 and max(spots) > 0.9


class TestTheLeap:
    def test_a_salmon_leaps_clear_as_it_runs_up_and_falls_back(self):
        fight = under_way(("salmon", 76))
        fight._swim = lambda dt: None
        fight.fish_at, fight.fish_v, fight.leap_gap = 0.95, 0.5, 0.0
        assert "leap" in fight.update(DT, True)
        assert fight.fish.above_water
        highest = fight.fish.y
        events = []
        for _ in range(int(fishing.LEAP_S / DT) + 2):
            events += fight.update(DT, True)
            highest = min(highest, fight.fish.y)
        assert highest < fishing.WATER_Y - 5
        assert "leap" in events and not fight.fish.above_water and fight.fish.angle == 0.0

    def test_a_kind_that_does_not_leap_never_does(self):
        fight = under_way(("cod", 60))
        fight._swim = lambda dt: None
        fight.fish_at, fight.fish_v, fight.leap_gap = 0.95, 0.5, 0.0
        assert "leap" not in fight.update(DT, True)

    def test_not_again_at_once(self):
        fight = under_way(("salmon", 76))
        fight._swim = lambda dt: None
        fight.fish_at, fight.fish_v, fight.leap_gap = 0.95, 0.5, 0.0
        for _ in range(int(fishing.LEAP_S / DT) + 2):
            fight.update(DT, True)
        fight.fish_at, fight.fish_v = 0.95, 0.5
        assert "leap" not in fight.update(DT, True)


class TestTheBigBottomFish:
    """Tench, bream, carp and the two giants, wels and sturgeon: slow movers, so the bigger ones are hard
    through their bulk instead."""

    SLOGS = ("tench", "bream", "carp", "wels", "sturgeon")

    def test_only_the_slow_bottom_fish_slog(self):
        assert {key for key, kind in SPECIES.items() if kind.slog} == set(self.SLOGS)
        assert not any(kind.lure > 0 for kind in SPECIES.values() if kind.slog)

    @pytest.mark.parametrize("key", SLOGS)
    def test_the_bigger_fills_slower_and_drains_faster(self, key):
        low, high = SPECIES[key].cm
        small, big = make_fight((key, low)), make_fight((key, high))
        assert big.fill < small.fill
        assert big.drain > small.drain

    def test_a_giant_takes_about_four_times_as_long_and_an_error_costs_more(self):
        carp, pike = make_fight(("carp", 82)), make_fight(("pike", 100))
        assert carp.heft == pytest.approx(pike.heft, abs=0.02)
        assert carp.fill == pytest.approx(pike.fill / (1 + fishing.SLOG_FILL), rel=0.03)
        assert carp.drain == pytest.approx(pike.drain * (1 + fishing.SLOG_DRAIN), rel=0.03)

    def test_an_ordinary_one_is_as_it_was(self):
        bream = make_fight(("bream", 40))
        assert bream.heft < fishing.SLOG_FROM
        assert bream.fill == pytest.approx(make_fight(("perch", 25)).fill)

    @pytest.mark.parametrize("kind", (("pike", 65), ("eel", 60), ("golden_carp", 60), ("perch", 40)))
    def test_the_others_are_not_touched(self, kind):
        fight = make_fight(kind)
        assert fight.fill == pytest.approx(make_fight(("perch", 25)).fill)

    def test_a_fair_player_still_lands_an_average_tench(self):
        assert landed(("tench", 35), fair) >= 20

    def test_a_fair_player_loses_a_big_one_but_a_sharp_one_lands_it(self):
        assert landed(("carp", 60), fair) == 0
        assert landed(("carp", 60), sharp) >= 25

    def test_the_biggest_carp_is_for_the_sharpest_and_not_always(self):
        assert 0 < landed(("carp", 82), sharp) < 30


class TestInTheRealOverlay:
    @pytest.fixture
    def minigame(self):
        pygame.init()
        screen = pygame.display.set_mode((1920, 1080))
        state = SimpleNamespace(date=datetime.datetime(1500, 1, 4, 10), coin_popups=[], screen=screen,
                                log_event=lambda *a: None)
        stats = Statistics()
        stats.minigame_tips_seen = [fishing.TIP_TUTORIAL_CAST, fishing.TIP_TUTORIAL_FIGHT]
        game = SimpleNamespace(state=state, sounds={}, weather=SimpleNamespace(),
                               depot=SimpleNamespace(stats=stats, book_labor_income=lambda *a: None))
        return FishingMinigame(screen, game, random.Random(1))

    @staticmethod
    def hook(minigame, kind=SMALL):
        fish = Fish(SPECIES[kind[0]], random.Random(1))
        fish.cm = kind[1]
        fish.x, fish.y = 194.0, 90.0
        minigame.pond.fish.append(fish)
        minigame._start_fight(fish, 0.8, "GOOD STRIKE")
        minigame.fight.grace = 0.0
        return minigame.fight

    @staticmethod
    def key(minigame, kind, code=pygame.K_SPACE):
        minigame.handle_event(pygame.event.Event(kind, key=code))

    @pytest.mark.parametrize("press", ("space", "mouse"))
    def test_space_and_the_left_button_both_raise_the_bar(self, minigame, press):
        fight = self.hook(minigame)
        fight.bar_at, fight.bar_v = 0.5, 0.0
        if press == "space":
            self.key(minigame, pygame.KEYDOWN)
        else:
            minigame.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(900, 500), button=1))
        for _ in range(20):
            minigame.update(DT)
        assert fight.bar_at > 0.5

    def test_letting_go_of_space_lets_it_fall(self, minigame):
        fight = self.hook(minigame)
        fight.bar_at, fight.bar_v = 0.5, 0.0
        self.key(minigame, pygame.KEYDOWN)
        self.key(minigame, pygame.KEYUP)
        for _ in range(20):
            minigame.update(DT)
        assert fight.bar_at < 0.5

    def land(self, minigame, perfect):
        fight = self.hook(minigame)
        fight.perfect = perfect
        if not perfect:
            fight.in_s, fight.out_s = 1.0, 1.0
        fight.catch = 0.9999
        fight.bar_at, fight.fish_at, fight.bar_v = 0.5, 0.5, 0.0
        fight._swim = lambda dt: None
        minigame.update(DT)
        assert minigame.phase == fishing.LANDING
        for _ in range(int((fishing.NET_S + fishing.LIFT_S) / DT) + 5):
            minigame.update(DT)
        assert minigame.phase == fishing.CARD
        return minigame.card

    def test_a_perfect_catch_pays_more_and_says_so(self, minigame):
        card = self.land(minigame, perfect=True)
        fish = card["fish"]
        assert card["perfect"]
        assert card["catch_mult"] == fishing.PERFECT_CATCH_MULT
        assert card["coins"] == pytest.approx(fishing.fish_coins(fish, fishing.PERFECT_CATCH_MULT * minigame.cast_mult))
        minigame.draw()

    def test_the_catch_pays_by_its_time_in_the_bar(self):
        assert fishing.PERFECT_CATCH_MULT == 1.5 and fishing.CATCH_MULT_FROM == 0.5
        assert fishing.catch_mult(1.0) == 1.5
        assert fishing.catch_mult(0.8) == pytest.approx(1.3)
        assert fishing.catch_mult(0.5) == 1.0
        assert fishing.catch_mult(0.1) == 1.0

    def test_the_fight_counts_its_time_in_the_bar(self, minigame):
        fight = self.hook(minigame)
        fight.grace = 0.0
        fight._swim = lambda dt: None
        fight.bar_at, fight.fish_at = 0.5, 0.5
        fight.update(0.3, False)
        fight.bar_at, fight.bar_v, fight.fish_at = 0.2, 0.0, 0.95
        fight.update(0.1, False)
        assert not fight.perfect
        assert fight.share_in_bar == pytest.approx(0.75)

    def test_every_cast_grade_pays_between_three_quarters_and_one_and_a_half(self):
        mults = [mult for _, _, mult, _ in fishing.CAST_GRADES]
        assert max(mults) == 1.5 and min(mults) == 0.75

    def test_a_plain_catch_pays_the_plain_price(self, minigame):
        card = self.land(minigame, perfect=False)
        assert not card["perfect"]
        assert 1.0 <= card["catch_mult"] < 1.5
        assert card["coins"] == pytest.approx(fishing.fish_coins(card["fish"], minigame.cast_mult * card["catch_mult"]))

    def land_after(self, minigame, cast, strike, perfect):
        minigame.cast_label, minigame.strike_label = cast, strike
        worms = minigame.worms
        card = self.land(minigame, perfect)
        return card, minigame.worms - (worms - 1)

    def test_a_perfect_cast_and_catch_earns_a_worm(self, minigame):
        card, earned = self.land_after(minigame, "PERFECT CAST", "GOOD STRIKE", perfect=True)
        assert earned == 1 and card["extra"] == ["Perfect cast and catch: an extra worm!"]

    def test_all_perfect_still_earns_only_one(self, minigame):
        card, earned = self.land_after(minigame, "PERFECT CAST", "PERFECT STRIKE", perfect=True)
        assert earned == 1 and len(card["extra"]) == 1
        minigame.draw()

    def test_a_perfect_cast_and_strike_alone_earn_none(self, minigame):
        card, earned = self.land_after(minigame, "PERFECT CAST", "PERFECT STRIKE", perfect=False)
        assert earned == 0 and card["extra"] == []

    def test_no_worm_without_a_perfect_cast(self, minigame):
        card, earned = self.land_after(minigame, "GREAT CAST", "PERFECT STRIKE", perfect=True)
        assert earned == 0 and card["extra"] == []

    def test_the_extra_worms_stop_at_the_session_cap(self, minigame):
        minigame.total_worms = fishing.WORMS + fishing.MAX_EXTRA_WORMS
        card, earned = self.land_after(minigame, "PERFECT CAST", "PERFECT STRIKE", perfect=True)
        assert earned == 0

    def test_the_column_stands_left_of_the_player_inside_the_scene(self):
        whole = fishing._COLUMN.union(fishing._COLUMN.move(fishing._METER_W + 8, 0)).inflate(14, 14)
        assert whole.left >= 0 and whole.right <= fishing_scene._PLAYER_LEFT * fishing.PX

    def test_the_column_draws(self, minigame):
        self.hook(minigame, BIG)
        minigame.update(DT)
        minigame.draw()
