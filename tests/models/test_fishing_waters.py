"""Which fish live where and when (fishing_waters), how each kind goes about, and that they look apart."""

import os
import random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.models.minigames import fishing_pond, fishing_scene, fishing_waters
from src.models.minigames.fishing_pond import (
    FLEE, HOOKED, LOW_W, SPECIES, SWIMS, WANDER, WATER_Y, Fish, FORK_BOTTOM, Hook, Pond,
)
from src.models.minigames.fishing_waters import (
    BRIGHT, MAX_FISH, MAX_MINNOWS, RAIN, STORM, WATERS, stock, water_of, weather_flags,
)

SPRING, SUMMER, AUTUMN, WINTER = range(4)
DAWN, DAY, DUSK, NIGHT = range(4)
HOURS = {DAWN: 6.5, DAY: 10.0, DUSK: 19.0, NIGHT: 23.0}
SEA = {"herring", "flounder", "cod", "mackerel", "garfish", "sturgeon"}
DT = 1 / 60


def kinds(place, season, time, seeds=60, **weather):
    """Every kind met over many sessions at that place, season, hour and weather."""
    seen = set()
    for seed in range(seeds):
        pond = Pond(random.Random(seed), HOURS[time], season, place=place, **weather)
        seen |= {f.species.key for f in pond.fish}
    return seen


class TestTheWaters:
    def test_every_place_has_a_water(self):
        assert set(fishing_scene.scene_kinds()) == set(WATERS)

    def test_every_resident_is_a_kind_and_every_kind_lives_somewhere(self):
        living = {r.key for w in WATERS.values() for r in w.residents}
        assert living <= set(SPECIES)
        assert living == set(SPECIES)

    def test_a_water_has_at_most_a_page_of_kinds(self):
        for water in WATERS.values():
            assert len([k for k in water.kinds if k != "minnow"]) <= 9
            assert len(set(water.kinds)) == len(water.kinds)

    def test_its_zones_lie_in_the_water(self):
        for water in WATERS.values():
            for res in water.residents:
                for x0, x1, mode, d0, d1 in res.zones:
                    assert fishing_pond.BANK_EDGE <= x0 < x1 <= LOW_W and mode in ("surface", "bottom") and 0 <= d0 <= d1

    def test_each_place_is_its_own(self):
        """No two waters share more than a few kinds: what is met depends on where."""
        places = list(WATERS.values())
        for i, a in enumerate(places):
            for b in places[i + 1:]:
                assert len(set(a.kinds) & set(b.kinds) - {"minnow"}) <= 4

    def test_the_sea_fish_are_only_at_sea_and_the_river_fish_never(self):
        assert set(WATERS["coast"].kinds) - {"eel"} == SEA
        for place in ("river", "fork", "wood"):
            assert not set(WATERS[place].kinds) & SEA

    def test_an_unknown_place_is_the_wide_river(self):
        assert water_of("nowhere") is WATERS["river"]

    def test_every_kind_has_a_way_of_going_about(self):
        assert all(sp.swim in SWIMS for sp in SPECIES.values())


class TestHowMany:
    @pytest.mark.parametrize("place", list(WATERS))
    def test_never_too_many(self, place):
        for seed in range(40):
            for season in range(4):
                for time in range(4):
                    for flags in ((), (RAIN,), (STORM, RAIN), (BRIGHT,)):
                        groups = stock(WATERS[place], random.Random(seed), season, time, flags)
                        fish = sum(n for r, n in groups if r.key != "minnow")
                        minnows = sum(n for r, n in groups if r.key == "minnow")
                        assert fish <= MAX_FISH and minnows <= MAX_MINNOWS

    def test_fewer_than_there_used_to_be(self):
        """It was 22 fish of every kind at once; now about ten, of the kinds that are about."""
        sizes = [len(Pond(random.Random(seed), HOURS[DAY], SUMMER, place=place).fish)
                 for seed in range(30) for place in WATERS]
        assert sum(sizes) / len(sizes) <= 11
        assert max(sizes) <= MAX_FISH + MAX_MINNOWS

    def test_winter_is_emptier(self):
        def average(season):
            return sum(len(Pond(random.Random(s), HOURS[DAY], season, place=p).fish)
                       for s in range(30) for p in WATERS) / 120
        assert average(WINTER) < 0.8 * average(SUMMER)


class TestWhenAndWhere:
    @pytest.mark.parametrize("place", list(WATERS))
    def test_eels_only_at_night(self, place):
        assert "eel" not in kinds(place, SUMMER, DAY) | kinds(place, SUMMER, DAWN)
        assert "eel" in kinds(place, SUMMER, NIGHT)

    def test_no_eel_or_tench_in_winter(self):
        assert not {"eel", "tench"} & (kinds("river", WINTER, NIGHT) | kinds("river", WINTER, DAWN))

    def test_the_tench_is_a_summer_dawn_fish(self):
        def met(season, time):
            return sum(sum(f.species.key == "tench" for f in Pond(random.Random(s), HOURS[time], season).fish)
                       for s in range(80))
        assert met(SUMMER, DAWN) > 2 * met(SUMMER, DAY)
        assert met(SUMMER, DAWN) > 1.4 * met(SPRING, DAWN)

    def test_the_herring_run_in_spring_and_autumn(self):
        def runs(season):
            return sum(any(f.species.key == "herring" for f in Pond(random.Random(s), HOURS[DAWN], season,
                                                                     place="coast").fish) for s in range(60))
        assert runs(SPRING) > 2 * runs(SUMMER) and runs(AUTUMN) > 2 * runs(SUMMER)

    def test_mackerel_only_in_summer_and_autumn_and_garfish_not_in_winter(self):
        assert "mackerel" not in kinds("coast", SPRING, DAY) | kinds("coast", WINTER, DAY)
        assert "mackerel" in kinds("coast", SUMMER, DAY)
        assert "garfish" not in kinds("coast", WINTER, DAY)

    def test_the_cod_come_in_with_rough_cold_water(self):
        def met(season, **weather):
            return sum(sum(f.species.key == "cod" for f in Pond(random.Random(s), HOURS[DAY], season, place="coast",
                                                                **weather).fish) for s in range(60))
        assert met(WINTER) > 2 * met(SUMMER)
        assert met(WINTER, wind=0.8) > met(WINTER)

    def test_trout_shun_the_bright_noon(self):
        def met(hour, **weather):
            return sum(sum(f.species.key == "trout" for f in Pond(random.Random(s), hour, SPRING, place="wood",
                                                                  **weather).fish) for s in range(60))
        assert met(13.0) < met(13.0, clouds=0.8) and met(13.0) < met(HOURS[DAWN])


class TestTheRareOnes:
    def specials(self):
        return [(w, r) for w in WATERS.values() for r in w.residents if r.special]

    def test_one_in_each_water_and_well_paid(self):
        assert sorted(w.place for w, r in self.specials()) == sorted(WATERS)
        common = max(SPECIES[r.key].value for w in WATERS.values() for r in w.residents if not r.special)
        for _, res in self.specials():
            assert SPECIES[res.key].value >= 2 * common

    def met(self, place, key, season, time, seeds=400, **weather):
        return sum(any(f.species.key == key for f in Pond(random.Random(s), HOURS[time], season, place=place,
                                                          **weather).fish) for s in range(seeds))

    def test_the_salmon_runs_in_autumn_after_rain(self):
        assert self.met("fork", "salmon", SUMMER, DAY) <= 20
        dry = self.met("fork", "salmon", AUTUMN, DAWN)
        wet = self.met("fork", "salmon", AUTUMN, DAWN, rain=0.6)
        assert 20 < dry < wet

    def test_the_wels_is_out_on_summer_nights_most_when_it_thunders(self):
        assert self.met("wood", "wels", SUMMER, DAY) == 0
        calm = self.met("wood", "wels", SUMMER, NIGHT)
        assert 0 < calm < self.met("wood", "wels", SUMMER, NIGHT, storm=0.6, rain=0.6)

    def test_the_sturgeon_comes_in_spring_and_seldom(self):
        spring = self.met("coast", "sturgeon", SPRING, DAY)
        assert 0 < spring < 60
        assert self.met("coast", "sturgeon", WINTER, DAY) == 0

    def test_the_golden_carp_is_rarest_of_all(self):
        assert 0 < self.met("river", "golden_carp", SUMMER, DUSK) < 50

    def test_never_more_than_one_and_gone_once_caught(self):
        for seed in range(300):
            pond = Pond(random.Random(seed), HOURS[NIGHT], SUMMER, place="wood", storm=0.6, rain=0.6)
            wels = [f for f in pond.fish if f.species.key == "wels"]
            assert len(wels) <= 1
            if wels:
                pond.remove(wels[0])
                assert not pond._respawn
                return
        pytest.fail("no wels met")

    def test_a_common_one_is_replaced(self):
        pond = Pond(random.Random(1), HOURS[DAY], SUMMER)
        pond.remove(pond.fish[0], respawn_s=0.01)
        before = len(pond.fish)
        pond.update(0.05, Hook())
        assert len(pond.fish) == before + 1


class TestNews:
    def test_the_herring_run_is_told(self):
        for seed in range(50):
            pond = Pond(random.Random(seed), HOURS[DAWN], SPRING, place="coast")
            if any(f.species.key == "herring" for f in pond.fish):
                assert "herring" in pond.news
                return
        pytest.fail("no herring met")

    def test_a_quiet_water_tells_nothing(self):
        pond = Pond(random.Random(1), HOURS[DAY], SUMMER, place="river")
        assert not any(f.species.key == "golden_carp" for f in pond.fish) and pond.news == ""

    def test_the_weather_flags(self):
        assert weather_flags(13.0) == (BRIGHT,)
        assert set(weather_flags(10.0, rain=0.5, storm=0.5)) == {RAIN, STORM, "rough"}
        assert "overcast" in weather_flags(10.0, clouds=0.8)
        assert "fog" in weather_flags(6.0, fog=0.5)


# ----------------------------------------------------------------------
# How each kind goes about
# ----------------------------------------------------------------------

def live(fish, seconds, hook=None, rng=None):
    rng = rng or random.Random(5)
    hook = hook or Hook()
    events = []
    for _ in range(round(seconds / DT)):
        events += fish.update(DT, hook, rng, 1.0)
    return events


class TestTheWaysOfGoingAbout:
    def test_a_shoal_keeps_together(self):
        pond = Pond(random.Random(2), HOURS[DAWN], SPRING, place="coast")
        herring = [f for f in pond.fish if f.species.key == "herring"]
        assert herring and sum(f.leads for f in herring) >= 1
        for _ in range(60 * 20):
            pond.update(DT, Hook())
        lead = next(f for f in herring if f.leads)
        follow = [f for f in herring if f.leader is lead]
        assert follow
        assert all(abs(f.x - lead.x) < 30 and abs(f.y - lead.y) < 14 for f in follow)

    def test_a_shoal_scatters_when_its_leader_is_hooked(self):
        pond = Pond(random.Random(2), HOURS[DAWN], SPRING, place="coast")
        lead = next(f for f in pond.fish if f.leads)
        lead.state = HOOKED
        pond.update(DT, Hook())
        assert all(f.state == FLEE for f in pond.fish if f.leader is lead)

    def test_a_shoal_follows_another_leader_when_its_own_is_taken(self):
        pond = Pond(random.Random(2), HOURS[DAWN], SPRING, place="coast")
        lead = next(f for f in pond.fish if f.leads)
        follow = [f for f in pond.fish if f.leader is lead]
        pond.remove(lead)
        assert follow[0].leads and follow[0].leader is None
        assert all(f.leader is follow[0] for f in follow[1:])

    def test_a_grubber_roots_head_down_and_puffs_up_mud(self):
        fish = Fish(SPECIES["tench"], random.Random(1))
        events = live(fish, 30)
        assert any(e[0] == "mud" for e in events)
        tilts = []
        for _ in range(60 * 20):
            fish.update(DT, Hook(), random.Random(), 1.0)
            tilts.append(fish.angle)
        assert any(abs(a) == fishing_pond.GRUB_TILT for a in tilts) and any(a == 0 for a in tilts)

    def test_a_flounder_lies_quite_still_on_the_sand(self):
        fish = Fish(SPECIES["flounder"], random.Random(1), fishing_pond.COAST_BOTTOM)
        tail, x = fish.tail, fish.x
        fish.timer = 3.0
        live(fish, 2)
        assert fish.still and fish.tail == tail and abs(fish.x - x) < 0.5
        assert fish.y >= fishing_pond.COAST_BOTTOM.y(fish.x) - 3

    def test_a_trout_holds_facing_up_the_stream(self):
        fish = Fish(SPECIES["trout"], random.Random(1), FORK_BOTTOM, current=6.0)
        fish.timer = 5.0
        live(fish, 3)
        assert not fish.moving and fish.facing == -1

    def test_in_still_water_it_faces_either_way(self):
        fish = Fish(SPECIES["trout"], random.Random(1), current=0.0)
        assert fish.upstream == fish.facing

    def test_a_pike_hangs_still_then_rushes(self):
        fish = Fish(SPECIES["pike"], random.Random(1))
        fish.timer = 4.0
        start = (fish.x, fish.y)
        live(fish, 3)
        assert abs(fish.x - start[0]) < 2 and abs(fish.y - start[1]) < 2
        fish.moving, fish.timer, fish.target = True, 3.0, (fish.x - 60, fish.y)   # off at last, well away
        speeds = []
        for _ in range(60):
            fish.update(DT, Hook(), random.Random(), 1.0)
            speeds.append(abs(fish.vx))
        assert max(speeds) > 0.6 * SPECIES["pike"].speed

    def test_a_cod_patrols_far(self):
        fish = Fish(SPECIES["cod"], random.Random(1), fishing_pond.COAST_BOTTOM)
        xs = []
        for _ in range(60 * 40):
            fish.update(DT, Hook(), random.Random(3), 1.0)
            xs.append(fish.x)
        assert max(xs) - min(xs) > 60

    def test_a_leaper_jumps_clear_and_falls_back(self):
        fish = Fish(SPECIES["garfish"], random.Random(1), fishing_pond.COAST_BOTTOM)
        fish.y = WATER_Y + 4
        events = []
        fish._start_jump(events)
        highest = fish.y
        for _ in range(60):
            events += fish.update(DT, Hook(), random.Random(), 1.0)
            highest = min(highest, fish.y)
        assert highest < WATER_Y - 5
        assert [e[0] for e in events].count("leap") == 2
        assert not fish.above_water and fish.y > WATER_Y

    def test_kinds_that_do_not_leap_never_do(self):
        fish = Fish(SPECIES["roach"], random.Random(1))
        assert not any(e[0] == "leap" for e in live(fish, 60))

    def test_still_it_takes_the_bait_as_before(self):
        """Its own way of going about never keeps it from a bait in reach."""
        for key in ("tench", "trout", "flounder", "cod", "eel"):
            fish = Fish(SPECIES[key], random.Random(1))
            hook = Hook(alluring=True, stir=2.0 if fish.predator else 0.0, twitch_age=99.0)
            seen = False
            for _ in range(60 * 30):
                hook.x, hook.y = fish.x + 5, fish.y       # kept in its reach wherever it goes
                fish.update(DT, hook, random.Random(), 5.0)
                if fish.state != WANDER:
                    seen = True
                    break
            assert seen, key


# ----------------------------------------------------------------------
# How they look
# ----------------------------------------------------------------------

@pytest.fixture(scope="module")
def screen():
    pygame.init()
    return pygame.display.set_mode((1, 1))


def pixels(surface):
    return {(x, y): tuple(surface.get_at((x, y))) for x in range(surface.get_width())
            for y in range(surface.get_height()) if surface.get_at((x, y)).a}


class TestTheirLooks:
    def test_every_shape_is_drawn_its_own_way(self, screen):
        shapes = {sp.shape for sp in SPECIES.values()}
        assert shapes <= set(fishing_scene._SHAPES)

    def test_no_two_kinds_look_alike(self, screen):
        drawn = {key: pixels(fishing_scene.fish_sprite(sp, 30)) for key, sp in SPECIES.items() if not sp.minnow}
        keys = sorted(drawn)
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                same = len(set(drawn[a].items()) & set(drawn[b].items()))
                assert same < 0.6 * min(len(drawn[a]), len(drawn[b])), (a, b)
                outline_a, outline_b = set(drawn[a]), set(drawn[b])
                if outline_a == outline_b:
                    assert SPECIES[a].colours != SPECIES[b].colours, (a, b)

    def test_the_eel_wriggles_and_the_flounder_ripples(self, screen):
        eel = SPECIES["eel"]
        frames = [pixels(fishing_scene.fish_sprite(eel, 20, f)) for f in range(4)]
        assert len({frozenset(f) for f in frames}) == 4
        flat = SPECIES["flounder"]
        assert pixels(fishing_scene.fish_sprite(flat, 20, 0)) != pixels(fishing_scene.fish_sprite(flat, 20, 1))

    def test_the_frames_follow_the_kind(self):
        eel, fish = Fish(SPECIES["eel"], random.Random(1)), Fish(SPECIES["roach"], random.Random(1))
        eel.tail = fish.tail = 3.2
        assert fishing_scene.fish_frame(eel) == 3
        assert fishing_scene.fish_frame(fish) in (0, 1, 2)

    def test_the_giants_stay_in_the_scene(self):
        for sp in SPECIES.values():
            assert fishing_pond.length_px(sp.cm[1], sp) <= 45
