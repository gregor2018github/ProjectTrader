"""How happy a chicken of the player's farm is, and why.

A bird's happiness (``Bird.mood``, 0 to 1) glides each hour towards a target
worked out here from what it lacks and what it has (``happiness``):

Its whole, 100 %, is reached only with everything there at once: every need
met and every bonus at its most. The needs' weights and the bonuses' maxima add
up to 1 (``best_total``, checked), so with something missing it stays below.

Five needs, each scored 0 (wretched) to 1 (content) and weighed by
``HappinessConfig.weights`` (together most of it, 75 %):

- ``hunger``: how full its crop is (full marks from ``full_belly`` of it);
  nothing once it has gone without food;
- ``thirst``: the same for water;
- ``space``: the pen's free tiles (not built on) for each bird in it, full
  marks from ``space_tiles_full`` each, nothing at ``space_tiles_none``;
- ``company``: how many birds share its pen, content from ``company_from``
  to ``company_to``; with fewer it is lonely, losing ``lonely_per_bird`` for
  each one short, with more overwhelmed, losing ``crowded_per_bird`` for each
  one over, so the further off, the worse;
- ``variety``: how many different foods the pen's troughs hold, full marks at
  ``foods_for_full_variety``.

Then the rest of it, the bonuses (each 0 up to its most), and what comes off:

- ``petted``: up to ``pet_bonus`` just after the player has petted it, wearing
  off evenly over ``pet_hours`` (``Bird.petted``);
- ``chicks``: ``chick_bonus_each`` for every chick in its pen besides itself,
  at most ``chick_bonus_max``;
- ``shelter``: after a night in a coop its ``coop_bonus`` (the bigger the coop,
  the more: the night fills the biggest first, farm.py), after a night out of
  one ``outside_penalty`` off;
- ``tree``: ``tree_bonus`` while a tree stands in its pen, for shade.

A happier hen lays more, a miserable one nothing (``LayingConfig.mood_laying``, birds.py). Every number is
in the data file's ``happiness`` (``happiness_config``). No pygame.
"""
import datetime
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Tuple

HUNGER = "hunger"
THIRST = "thirst"
SPACE = "space"
COMPANY = "company"
VARIETY = "variety"
NEEDS = (HUNGER, THIRST, SPACE, COMPANY, VARIETY)
PETTED = "petted"
CHICKS = "chicks"
SHELTER = "shelter"
TREE = "tree"

#: What each factor is called on the chicken's sheet
NAMES = {HUNGER: "Hunger", THIRST: "Thirst", SPACE: "Space", COMPANY: "Company", VARIETY: "Food variety",
         PETTED: "Petted", CHICKS: "Chicks about", SHELTER: "Shelter", TREE: "Shade tree"}
#: What a coop is called in the shelter's words, by its kind (config.COOPS)
COOP_WORDS = {"coop_small": "the small coop", "coop_medium": "the medium coop", "coop_large": "the large coop"}

#: The kinds of factor: a need is part of the whole, a bonus comes on top, a penalty comes off
NEED, BONUS, PENALTY = "need", "bonus", "penalty"


@dataclass(frozen=True)
class HappinessConfig:
    weights: Dict[str, float]
    full_belly: float
    space_tiles_full: float
    space_tiles_none: float
    company_from: int
    company_to: int
    lonely_per_bird: float
    crowded_per_bird: float
    foods_for_full_variety: int
    pet_bonus: float
    pet_hours: float
    chick_bonus_each: float
    chick_bonus_max: float
    coop_bonus: Dict[str, float]
    outside_penalty: float
    tree_bonus: float
    glide_per_day: float
    start: float


DEFAULT_HAPPINESS = HappinessConfig(
    weights={HUNGER: 0.2, THIRST: 0.2, SPACE: 0.13, COMPANY: 0.11, VARIETY: 0.11},
    full_belly=0.8, space_tiles_full=1.5, space_tiles_none=0.25, company_from=4, company_to=15,
    lonely_per_bird=0.3, crowded_per_bird=0.06, foods_for_full_variety=3, pet_bonus=0.08, pet_hours=24.0,
    chick_bonus_each=0.02, chick_bonus_max=0.04,
    coop_bonus={"coop_small": 0.02, "coop_medium": 0.05, "coop_large": 0.08}, outside_penalty=0.15,
    tree_bonus=0.05, glide_per_day=0.5, start=0.6)


def happiness_config(raw: Optional[Mapping[str, Any]]) -> HappinessConfig:
    """The numbers from the data file's "happiness" (the defaults for any left out)."""
    if not raw:
        return DEFAULT_HAPPINESS
    weights = dict(DEFAULT_HAPPINESS.weights)
    weights.update({str(k): float(v) for k, v in (raw.get("weights") or {}).items()})
    if set(weights) != set(NEEDS) or any(w < 0 for w in weights.values()):
        raise ValueError(f"happiness.weights: needs a weight of at least 0 for each of {', '.join(NEEDS)}")
    coop_bonus = {str(k): float(v) for k, v in (raw.get("coop_bonus") or DEFAULT_HAPPINESS.coop_bonus).items()}
    if any(v < 0 for v in coop_bonus.values()):
        raise ValueError("happiness.coop_bonus: a coop's bonus cannot be below 0")
    values: Dict[str, Any] = {"weights": weights, "coop_bonus": coop_bonus}
    for name, kind in HappinessConfig.__annotations__.items():
        if name in values:
            continue
        value = raw.get(name, getattr(DEFAULT_HAPPINESS, name))
        value = int(value) if kind in ("int", int) else float(value)
        if value < 0:
            raise ValueError(f"happiness.{name}: {value} is below 0")
        values[name] = value
    config = HappinessConfig(**values)
    if not 0 < config.full_belly <= 1:
        raise ValueError("happiness.full_belly: must lie in (0, 1]")
    if config.space_tiles_full <= config.space_tiles_none:
        raise ValueError("happiness.space_tiles_full: must be more than space_tiles_none")
    if not 1 <= config.company_from <= config.company_to:
        raise ValueError("happiness.company_from: must be at least 1 and no more than company_to")
    if abs(best_total(config) - 1.0) > 1e-6:
        raise ValueError(f"happiness: the needs' weights and the bonuses' maxima (pet_bonus, chick_bonus_max, the "
                         f"biggest coop_bonus, tree_bonus) must add up to 1, not {best_total(config):g}")
    if config.foods_for_full_variety < 1 or config.pet_hours <= 0 or not 0 <= config.start <= 1:
        raise ValueError("happiness: foods_for_full_variety and pet_hours must be positive, start within 0 to 1")
    return config


def best_total(config: HappinessConfig) -> float:
    """The happiest a bird can be: every need met, every bonus at its most (1 in a sound config)."""
    return (sum(config.weights.values()) + config.pet_bonus + config.chick_bonus_max
            + max(config.coop_bonus.values(), default=0.0) + config.tree_bonus)


@dataclass(frozen=True)
class PenView:
    """What a bird's happiness takes from its pen (or the crate, for one carried)."""
    birds: int                         # birds in it, itself included
    free_tiles: int                    # tiles nothing is built on
    foods: Tuple[str, ...]             # the different foods in its troughs, by name
    chicks: int                        # chicks in it, itself included if it is one
    carried: bool = False              # in the player's hands, not in a pen
    trees: int = 0                     # trees standing in it (the tiles under their trunks)


@dataclass(frozen=True)
class Factor:
    """One line of a bird's happiness: `fill` is how full its bar is drawn (0 to 1), `effect` what it adds to
    the happiness (a need its weight times its score; a bonus its amount; a penalty less than 0)."""
    key: str
    kind: str
    fill: float
    effect: float
    detail: str

    @property
    def name(self) -> str:
        return NAMES[self.key]


@dataclass(frozen=True)
class Happiness:
    """A bird's happiness as it is heading now, factor by factor."""
    factors: Tuple[Factor, ...]

    @property
    def target(self) -> float:
        return min(1.0, max(0.0, sum(f.effect for f in self.factors)))

    def factor(self, key: str) -> Optional[Factor]:
        return next((f for f in self.factors if f.key == key), None)


def _clamp(value: float) -> float:
    return min(1.0, max(0.0, value))


def _hours(hours: float) -> str:
    hours = round(hours)
    return "an hour" if hours == 1 else f"{hours} hours"


def _belly(key: str, held: float, belly: float, empty_hours: float, config: HappinessConfig) -> Tuple[float, str]:
    share = held / belly if belly > 0 else 0.0
    score = _clamp(share / config.full_belly)
    what, where = ("to eat", "food") if key == HUNGER else ("to drink", "water")
    if empty_hours > 0:
        return 0.0, f"Nothing {what} for {_hours(empty_hours)}. Keep {where} in the pen's troughs."
    words = f"Its crop is {share * 100:.0f} % full of {where}."
    if score < 1.0:
        words += f" Content from {config.full_belly * 100:.0f} %: keep {where} in the troughs."
    return score, words


def company_score(birds: int, config: HappinessConfig) -> float:
    """1 within company_from to company_to, less for each bird short (lonely) or over (overwhelmed)."""
    if birds < config.company_from:
        return _clamp(1.0 - config.lonely_per_bird * (config.company_from - birds))
    if birds > config.company_to:
        return _clamp(1.0 - config.crowded_per_bird * (birds - config.company_to))
    return 1.0


def space_score(free_tiles: int, birds: int, config: HappinessConfig) -> float:
    if birds <= 0:
        return 1.0
    each = free_tiles / birds
    return _clamp((each - config.space_tiles_none) / (config.space_tiles_full - config.space_tiles_none))


def pet_bonus(petted: Optional[datetime.datetime], now: datetime.datetime, config: HappinessConfig) -> float:
    """What a petting at `petted` adds at `now`: the whole bonus at once, wearing off over pet_hours."""
    if petted is None or now < petted:
        return 0.0
    hours = (now - petted).total_seconds() / 3600.0
    return config.pet_bonus * _clamp(1.0 - hours / config.pet_hours)


def happiness(bird, pen: PenView, now: datetime.datetime, needs, config: HappinessConfig,
              is_chick: bool = False) -> Happiness:
    """A bird's happiness factors at `now`.

    Args:
        bird: The bird (birds.Bird): its belly, hours gone without, last petting and night out.
        pen: Its pen as it bears on it (``PenView``).
        now: The game's time.
        needs: The farm's NeedsConfig (the bellies' sizes).
        config: The happiness numbers.
        is_chick: Whether the bird is a chick itself (it does not cheer itself up).
    """
    weights = config.weights
    factors: List[Factor] = []

    def need(key: str, score: float, detail: str) -> None:
        factors.append(Factor(key, NEED, score, weights[key] * score, detail))

    score, words = _belly(HUNGER, bird.food, needs.food_belly, bird.hunger_hours, config)
    need(HUNGER, score, words)
    score, words = _belly(THIRST, bird.water, needs.water_belly, bird.thirst_hours, config)
    need(THIRST, score, words)

    if pen.carried:
        need(SPACE, 0.0, "Carried in your hands, with no room to scratch about. Let it out in a pen.")
    else:
        each = pen.free_tiles / pen.birds if pen.birds else 0.0
        words = (f"{pen.free_tiles} free tiles for {pen.birds} chickens: {each:.1f} each. "
                 f"Content with {config.space_tiles_full:g} or more each.")
        need(SPACE, space_score(pen.free_tiles, pen.birds, config), words)

    lo, hi = config.company_from, config.company_to
    count = f"{pen.birds} chicken{'s' if pen.birds != 1 else ''} {'carried together' if pen.carried else 'in the pen'}"
    if pen.birds < lo:
        words = f"Only {count}: it is lonely. Chickens like at least {lo} together."
    elif pen.birds > hi:
        words = f"{count}: it is overwhelmed. More than {hi} together are too many."
    else:
        words = f"{count}: good company (they like {lo} to {hi})."
    need(COMPANY, company_score(pen.birds, config), words)

    kinds = len(pen.foods)
    full = config.foods_for_full_variety
    if kinds == 0:
        words = f"No food in the troughs at all. Content with {full} different foods."
    else:
        words = (f"{kinds} kind{'s' if kinds != 1 else ''} of food in the troughs: {', '.join(pen.foods)}."
                 + ("" if kinds >= full else f" Content with {full} different foods."))
    need(VARIETY, _clamp(kinds / full), words)

    petted = getattr(bird, "petted", None)
    bonus = pet_bonus(petted, now, config)
    if bonus > 0:
        hours = (now - petted).total_seconds() / 3600.0
        words = (f"You petted it {_hours(hours) + ' ago' if hours >= 0.5 else 'just now'}: "
                 f"+{bonus * 100:.0f} %, wearing off over {_hours(config.pet_hours)}.")
    else:
        words = f"Not petted lately. Pet it for up to +{config.pet_bonus * 100:.0f} %."
    factors.append(Factor(PETTED, BONUS, bonus / config.pet_bonus if config.pet_bonus else 0.0, bonus, words))

    others = max(0, pen.chicks - (1 if is_chick else 0))
    cheer = min(config.chick_bonus_max, others * config.chick_bonus_each)
    if others:
        words = f"{others} chick{'s' if others != 1 else ''} in the pen cheer it up: +{cheer * 100:.0f} %."
    else:
        words = f"No chicks in the pen. Each one would cheer it up a little, up to +{config.chick_bonus_max * 100:.0f} %."
    factors.append(Factor(CHICKS, BONUS, cheer / config.chick_bonus_max if config.chick_bonus_max else 0.0,
                          cheer, words))

    factors.append(shelter(bird, config))

    best = config.tree_bonus
    if pen.trees:
        words = f"A tree stands in the pen, to scratch and doze in its shade: +{best * 100:.0f} %."
    else:
        words = f"No tree in the pen. Chickens like one for shade: +{best * 100:.0f} %."
    factors.append(Factor(TREE, BONUS, 1.0 if pen.trees else 0.0, best if pen.trees else 0.0, words))
    return Happiness(tuple(factors))


def shelter(bird, config: HappinessConfig) -> Factor:
    """Where it slept last night: in a coop, the bigger the better, or outside."""
    if bird.outside:
        return Factor(SHELTER, PENALTY, 1.0, -config.outside_penalty,
                      f"It slept outside last night, with no place in a coop: "
                      f"-{config.outside_penalty * 100:.0f} %. Build more coop places.")
    best = max(config.coop_bonus.values(), default=0.0)
    slept_in = getattr(bird, "slept_in", None)
    if slept_in is None:
        return Factor(SHELTER, BONUS, 0.0, 0.0,
                      f"It has not slept in a coop here yet. A night inside cheers it, the more the bigger "
                      f"the coop: up to +{best * 100:.0f} %.")
    bonus = config.coop_bonus.get(slept_in, 0.0)
    words = f"It slept in {COOP_WORDS.get(slept_in, 'a coop')} last night: +{bonus * 100:.0f} %."
    if bonus < best:
        words += f" Chickens like a bigger coop best (up to +{best * 100:.0f} %)."
    return Factor(SHELTER, BONUS, bonus / best if best else 0.0, bonus, words)


def describe(level: float) -> str:
    """A word for how happy a bird is."""
    for floor, word in ((0.85, "Delighted"), (0.7, "Happy"), (0.5, "Content"), (0.3, "Unhappy")):
        if level >= floor:
            return word
    return "Miserable"
