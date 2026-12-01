"""A farm chicken's happiness: each factor on its own (with every number pinned), then on a farm."""
import datetime
from types import SimpleNamespace

import pytest

from src.sim.farm.farm import Farm
from src.sim.farm.happiness import (
    BONUS, CHICKS, COMPANY, HUNGER, NEED, PENALTY, PETTED, SHELTER, SPACE, THIRST, TREE, VARIETY, HappinessConfig,
    PenView, best_total, company_score, happiness, happiness_config, pet_bonus,
)
from tests.sim.farm.conftest import START, add_birds, penned_farm, stock_troughs, troughs_of

CONFIG = HappinessConfig(
    weights={HUNGER: 0.2, THIRST: 0.2, SPACE: 0.13, COMPANY: 0.11, VARIETY: 0.11},
    full_belly=0.8, space_tiles_full=1.5, space_tiles_none=0.25, company_from=4, company_to=15,
    lonely_per_bird=0.3, crowded_per_bird=0.06, foods_for_full_variety=3, pet_bonus=0.08, pet_hours=24.0,
    chick_bonus_each=0.02, chick_bonus_max=0.04,
    coop_bonus={"coop_small": 0.02, "coop_medium": 0.05, "coop_large": 0.08}, outside_penalty=0.15,
    tree_bonus=0.05, glide_per_day=0.5, start=0.6)
NEEDS = SimpleNamespace(food_belly=1.0, water_belly=0.5)
NOW = datetime.datetime(1500, 1, 1, 12)
#: Everything a chicken wants
GOOD_PEN = PenView(birds=8, free_tiles=40, foods=("Herbs", "Meat", "Wheat"), chicks=0)


def _bird(**changes):
    values = dict(food=1.0, water=0.5, hunger_hours=0.0, thirst_hours=0.0, petted=None, outside=False,
                  slept_in=None)
    values.update(changes)
    return SimpleNamespace(**values)


def _happy(bird=None, pen=GOOD_PEN, now=NOW, is_chick=False):
    return happiness(bird or _bird(), pen, now, NEEDS, CONFIG, is_chick)


def _pen(**changes):
    values = dict(GOOD_PEN.__dict__)
    values.update(changes)
    return PenView(**values)


def test_only_a_chicken_with_everything_is_wholly_happy():
    assert best_total(CONFIG) == pytest.approx(1.0)
    everything = dict(bird=_bird(petted=NOW, slept_in="coop_large"), pen=_pen(chicks=2, trees=1))
    assert _happy(**everything).target == pytest.approx(1.0)
    short = [_happy(_bird(petted=None, slept_in="coop_large"), everything["pen"]),          # not petted
             _happy(_bird(petted=NOW, slept_in="coop_medium"), everything["pen"]),          # a smaller coop
             _happy(everything["bird"], _pen(chicks=1, trees=1)),                            # one chick fewer
             _happy(everything["bird"], _pen(chicks=2, trees=0)),                            # no tree
             _happy(everything["bird"], _pen(chicks=2, trees=1, foods=("Herbs", "Wheat")))]  # two foods
    assert all(happy.target < 0.99 for happy in short)


def test_a_chicken_with_all_it_needs_but_nothing_more_is_three_quarters_happy():
    happy = _happy()
    assert happy.target == pytest.approx(0.75)
    needs = [f for f in happy.factors if f.kind == NEED]
    assert [f.key for f in needs] == [HUNGER, THIRST, SPACE, COMPANY, VARIETY]
    assert all(f.fill == pytest.approx(1.0) for f in needs)
    assert [f.key for f in happy.factors if f.kind == BONUS] == [PETTED, CHICKS, SHELTER, TREE]
    assert all(f.effect == 0.0 for f in happy.factors if f.kind == BONUS)    # nothing on top yet


def test_hunger_and_thirst_go_by_the_crop_and_are_nothing_once_it_went_without():
    assert _happy(_bird(food=0.4)).factor(HUNGER).fill == pytest.approx(0.5)       # 0.4 of 0.8
    assert _happy(_bird(water=0.2)).factor(THIRST).fill == pytest.approx(0.5)      # 0.2 / 0.5 = 0.4 of 0.8
    starving = _happy(_bird(food=0.0, hunger_hours=5))
    assert starving.factor(HUNGER).fill == 0.0 and "5 hours" in starving.factor(HUNGER).detail
    assert starving.target == pytest.approx(0.55)
    assert _happy(_bird(food=0.0, hunger_hours=5, water=0.0, thirst_hours=3)).target == pytest.approx(0.35)


def test_space_goes_by_the_free_tiles_each():
    assert _happy(pen=_pen(birds=8, free_tiles=12)).factor(SPACE).fill == pytest.approx(1.0)     # 1.5 each
    assert _happy(pen=_pen(birds=8, free_tiles=2)).factor(SPACE).fill == pytest.approx(0.0)      # 0.25 each
    assert _happy(pen=_pen(birds=8, free_tiles=7)).factor(SPACE).fill == pytest.approx(0.5)      # 0.875 each
    carried = _happy(pen=PenView(birds=2, free_tiles=0, foods=(), chicks=0, carried=True))
    assert carried.factor(SPACE).fill == 0.0 and "Carried" in carried.factor(SPACE).detail


def test_company_is_best_between_four_and_fifteen_and_worse_the_further_off():
    assert [company_score(n, CONFIG) for n in (4, 9, 15)] == [1.0, 1.0, 1.0]
    lonely = [company_score(n, CONFIG) for n in (3, 2, 1)]
    assert lonely == pytest.approx([0.7, 0.4, 0.1])
    crowded = [company_score(n, CONFIG) for n in (16, 20, 25, 40)]
    assert crowded == pytest.approx([0.94, 0.7, 0.4, 0.0])
    assert "lonely" in _happy(pen=_pen(birds=2)).factor(COMPANY).detail
    assert "overwhelmed" in _happy(pen=_pen(birds=20)).factor(COMPANY).detail


def test_three_different_foods_make_the_most_of_variety():
    fills = [_happy(pen=_pen(foods=foods)).factor(VARIETY).fill
             for foods in ((), ("Wheat",), ("Herbs", "Wheat"), ("Herbs", "Meat", "Wheat"), ("Bread", "Fish", "Herbs", "Meat"))]
    assert fills == pytest.approx([0.0, 1 / 3, 2 / 3, 1.0, 1.0])


def test_a_petting_adds_its_bonus_at_once_and_wears_off_over_a_day():
    petted = NOW - datetime.timedelta(hours=12)
    assert pet_bonus(None, NOW, CONFIG) == 0.0
    assert pet_bonus(NOW, NOW, CONFIG) == pytest.approx(0.08)
    assert pet_bonus(petted, NOW, CONFIG) == pytest.approx(0.04)
    assert pet_bonus(NOW - datetime.timedelta(hours=30), NOW, CONFIG) == 0.0
    half_fed = _bird(food=0.4, petted=petted)
    assert _happy(half_fed).target == pytest.approx(0.75 - 0.1 + 0.04)
    assert _happy(half_fed).factor(PETTED).fill == pytest.approx(0.5)


def test_chicks_about_cheer_the_others_a_little_and_a_chick_not_itself():
    assert _happy(_bird(food=0.0, hunger_hours=1), pen=_pen(chicks=1)).factor(CHICKS).effect == pytest.approx(0.02)
    assert _happy(pen=_pen(chicks=10)).factor(CHICKS).effect == pytest.approx(0.04)             # at most
    assert _happy(pen=_pen(chicks=1), is_chick=True).factor(CHICKS).effect == 0.0


def test_a_night_outside_takes_some_off():
    happy = _happy(_bird(outside=True))
    outside = happy.factor(SHELTER)
    assert outside.kind == PENALTY and outside.effect == pytest.approx(-0.15)
    assert happy.target == pytest.approx(0.6)
    assert "outside" in outside.detail


def test_a_night_in_a_coop_cheers_it_the_more_the_bigger_the_coop():
    effects = [_happy(_bird(food=0.4, slept_in=kind)).factor(SHELTER).effect
               for kind in (None, "coop_small", "coop_medium", "coop_large")]
    assert effects == pytest.approx([0.0, 0.02, 0.05, 0.08])
    small = _happy(_bird(slept_in="coop_small")).factor(SHELTER)
    assert small.kind == BONUS and small.fill == pytest.approx(0.25) and "bigger coop" in small.detail
    assert "bigger" not in _happy(_bird(slept_in="coop_large")).factor(SHELTER).detail
    assert _happy(_bird(food=0.4, slept_in="coop_large")).target == pytest.approx(0.65 + 0.08)


def test_a_tree_in_the_pen_gives_shade():
    assert _happy(pen=_pen(trees=0)).factor(TREE).effect == 0.0
    shaded = _happy(_bird(food=0.4), pen=_pen(trees=2)).factor(TREE)
    assert shaded.effect == pytest.approx(0.05) and shaded.fill == 1.0 and "shade" in shaded.detail


def test_the_data_files_numbers_are_checked():
    assert happiness_config({"weights": {HUNGER: 0.31, THIRST: 0.2, SPACE: 0.13, COMPANY: 0.0, VARIETY: 0.11}})
    with pytest.raises(ValueError):
        happiness_config({"weights": {HUNGER: 0.5}})                      # no longer adds up to 1
    with pytest.raises(ValueError):
        happiness_config({"pet_bonus": 0.2})                              # nor with a bigger bonus
    with pytest.raises(ValueError):
        happiness_config({"company_from": 20})                            # more than company_to


# -- on a farm ----------------------------------------------------------------------------


def test_a_pens_free_tiles_company_and_foods_bear_on_its_birds(config, owner):
    farm = penned_farm(config, owner, troughs=3)
    add_birds(farm, owner, hens=5)
    stock_troughs(farm, owner)
    farm.update(farm.clock + datetime.timedelta(hours=2), owner)
    bird = farm.placed_birds()[0]
    happy = farm.happiness_of(bird.id, farm.clock)
    pen = farm.pen_at(bird.tile)
    free = len(pen.tiles) - len(set(farm.layout.occupied()) & set(pen.tiles))
    assert f"{free} free tiles for 5 chickens" in happy.factor(SPACE).detail
    assert happy.factor(COMPANY).fill == 1.0
    assert happy.factor(VARIETY).fill == pytest.approx(1 / 3)
    farm.fill_food(troughs_of(farm)[2], "Herbs", owner)
    assert farm.happiness_of(bird.id, farm.clock).factor(VARIETY).fill == pytest.approx(2 / 3)


def test_a_lone_bird_is_lonely_and_its_mood_glides_down_towards_it(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=1)
    stock_troughs(farm, owner)
    bird = farm.placed_birds()[0]
    bird.mood = before = 1.0
    target = farm.happiness_of(bird.id, farm.clock).target
    assert farm.happiness_of(bird.id, farm.clock).factor(COMPANY).fill == pytest.approx(0.1)
    assert target < 0.8
    farm.update(farm.clock + datetime.timedelta(hours=6), owner)
    glide = config.happiness.glide_per_day / 24 * 6
    assert bird.mood == pytest.approx(max(target, before - glide), abs=0.02)


def test_petting_a_bird_lifts_its_happiness_and_is_saved(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=5)
    stock_troughs(farm, owner)
    bird = farm.placed_birds()[0]
    before = farm.happiness_of(bird.id, farm.clock).target
    assert farm.pet(bird.id, farm.clock)
    assert farm.happiness_of(bird.id, farm.clock).target == pytest.approx(
        min(1.0, before + config.happiness.pet_bonus))
    assert not farm.pet(9999, farm.clock)
    loaded = Farm.from_dict(farm.to_dict(), config, 1, farm.clock)
    assert loaded.birds[bird.id].petted == farm.clock


def test_a_carried_bird_counts_as_cramped(config, owner):
    farm = Farm(config, 1, START)
    assert farm.buy_bird("hen", owner, START)
    happy = farm.happiness_of(farm.crate[0], START)
    assert happy.factor(SPACE).fill == 0.0 and happy.factor(VARIETY).fill == 0.0


def test_the_biggest_coops_fill_first_and_the_rest_sleep_out(config, owner):
    farm = penned_farm(config, owner, coop="coop_small")                 # 8 places at (1, 1)
    assert farm.build("coop_medium", (1, 5), owner, farm.clock).ok        # 25 places
    farm.update(farm.clock + datetime.timedelta(days=2), owner)
    add_birds(farm, owner, hens=30)
    stock_troughs(farm, owner)
    night = farm.clock.replace(hour=config.needs.night_hour) + datetime.timedelta(days=1)
    farm.update(night, owner)
    slept = [b.slept_in for b in farm.placed_birds()]
    assert slept.count("coop_medium") == 25 and slept.count("coop_small") == 5 and None not in slept
    bird = farm.placed_birds()[0]
    assert farm.happiness_of(bird.id, farm.clock).factor(SHELTER).effect == pytest.approx(
        config.happiness.coop_bonus["coop_medium"])
    loaded = Farm.from_dict(farm.to_dict(), config, 1, farm.clock)
    assert loaded.birds[bird.id].slept_in == "coop_medium"


def test_a_tree_standing_in_a_pen_is_counted(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=5)
    bird = farm.placed_birds()[0]
    assert farm.happiness_of(bird.id, farm.clock).factor(TREE).effect == 0.0
    farm.set_trees({(3, 6)})                                               # inside the fenced 8 x 8
    assert farm.happiness_of(bird.id, farm.clock).factor(TREE).effect == pytest.approx(config.happiness.tree_bonus)
    farm.set_trees({(20, 20)})                                             # off the pen
    assert farm.happiness_of(bird.id, farm.clock).factor(TREE).effect == 0.0
