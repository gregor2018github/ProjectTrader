"""The menus of the player's chicken farm: its buildings, the farmer who sells birds, the player, the birds.

A click on one of the farm's structures (a ``House`` whose ``farm_id`` is set,
models/player_farm.py) opens ``show_farm_menu``: a coop gathers the pen's eggs,
shows the pen, stocks the feed bin and hires the herder; a trough takes water
(carried from the farm's water) or a food from the stock, or is tipped out; a
barrel or well fills the buckets; anything can be taken down, and anything
being built called off. The farmer's menu sells hens and roosters into the
player's crate and buys carried ones back (``farmer_options``); the player's
own menu lets the carried birds out in the pen they stand in
(``player_options``); a farm chicken can be picked up (``chicken_options``).

Every action is a method of the farm (src/sim/farm/farm.py) and shows its
``Outcome``'s words.
"""
from typing import TYPE_CHECKING, List, Optional, Tuple

from ...sim.farm.birds import HEN, ROOSTER
from ...sim.farm.config import COOPS, TROUGH, WATER_BARREL, WATER_SOURCES
from ...sim.farm.farm import describe_materials
from ..transaction_feedback import on_goods_received, on_money_received, on_money_spent

if TYPE_CHECKING:
    from ...game_state import GameState

BUILD_OPTION = "Build on Your Farm"
COLLECT_OPTION = "Collect Eggs"
PEN_OPTION = "Look at the Pen"
FETCH_OPTION = "Fetch Water"
POUR_OPTION = "Pour in Water"
TIP_OPTION = "Tip It Out"
TAKE_DOWN_OPTION = "Take Down"
CALL_OFF_OPTION = "Call Off Building"
HIRE_OPTION = "Hire a Herder"
DISMISS_OPTION = "Dismiss the Herder"
HERDER_SELLS_OPTION = "Herder: Sell the Eggs"
HERDER_KEEPS_OPTION = "Herder: Keep the Eggs for Me"
FILL_PREFIX = "Fill with "
BIN_PREFIX = "Feed Bin: Put in "
BUY_HEN_OPTION = "Buy a Hen"
BUY_ROOSTER_OPTION = "Buy a Rooster"
SELL_BIRDS_OPTION = "Sell Carried Chickens"
RELEASE_OPTION = "Let Chickens Out"
PICK_UP_OPTION = "Pick Up"
#: How many units of a food go into the feed bin at a time
BIN_STEP = 10


def _say(game_state: 'GameState', outcome) -> bool:
    game_state.show_warning(outcome.message)
    return bool(outcome)


def _foods_held(game) -> List[str]:
    return [good for good in game.farm.config.foods if game.farm_owner.holds(good) > 0]


def _cost_words(game, kind: str) -> str:
    coin, materials = game.farm.cost(kind)
    parts = ([f"{coin:g} coin"] if coin else []) + ([describe_materials(materials)] if materials else [])
    return " + ".join(parts) or "free"


# -- the farm's buildings ---------------------------------------------------------------

def farm_options(game_state: 'GameState', house) -> List[str]:
    game = game_state.game
    farm = game.farm
    structure = game.farm_map.structure_of(house)
    if structure is None:
        return []
    if not structure.built:
        return [CALL_OFF_OPTION, BUILD_OPTION]
    options: List[str] = []
    if structure.kind in COOPS:
        options += [COLLECT_OPTION, PEN_OPTION]
        options += [f"{BIN_PREFIX}{good}" for good in _foods_held(game)]
        if farm.herder is None:
            options.append(f"{HIRE_OPTION} ({farm.config.herder.wage_per_day:g} a day)")
        else:
            options.append(HERDER_KEEPS_OPTION if farm.herder.sells_eggs else HERDER_SELLS_OPTION)
            options.append(DISMISS_OPTION)
    elif structure.kind == TROUGH:
        contents = farm.troughs.get(structure.id)
        options.append(POUR_OPTION)
        options += [f"{FILL_PREFIX}{good}" for good in _foods_held(game)]
        if contents is not None and not contents.empty:
            options.append(TIP_OPTION)
        options.append(COLLECT_OPTION)
    elif structure.kind in WATER_SOURCES:
        options.append(FETCH_OPTION)
    options += [TAKE_DOWN_OPTION, BUILD_OPTION]
    return options


def pen_report(game, region, now) -> str:
    """The words of a pen's sheet."""
    farm = game.farm
    summary = farm.pen_summary(region, now)

    def days(value: Optional[float]) -> str:
        return "-" if value is None else ("none" if value <= 0.01 else f"{value:.1f} days")
    birds = farm.birds_in(region)
    worst = {}
    for bird in birds:
        stage = bird.neglect(farm.config)
        worst[stage] = worst.get(stage, 0) + 1
    lines = [
        "**Your Pen**",
        f"{summary['hens']} hens and {summary['roosters']} roosters; places in the coops: {summary['places']}",
        f"Eggs lying: {summary['eggs']}, under broody hens: {summary['brooded']}",
        f"Laying about {summary['laying_per_day']:.1f} eggs a day",
        f"Water lasts {days(summary['water_days'])}, food {days(summary['food_days'])}",
        "How they are: " + (", ".join(f"{n} {stage.lower()}" for stage, n in sorted(worst.items())) or "no birds"),
    ]
    if summary["birds"] > summary["places"]:
        lines.append(f"{summary['birds'] - summary['places']} sleep outside: they lay less and suffer in the cold.")
    if farm.feed_bin:
        lines.append("Feed bin: " + ", ".join(f"{n} {good}" for good, n in sorted(farm.feed_bin.items())))
    if farm.herder is not None:
        lines.append(f"Your herder has worked {farm.herder.days_worked} days, paid {farm.herder.wages_paid:.1f} coins.")
    lines.append(f"Loose eggs in your basket: {len(farm.basket)}; buckets carried: {farm.buckets}")
    return "\n".join(lines)


def show_farm_menu(game_state: 'GameState', house, click_pos: Tuple[int, int]) -> None:
    """The menu of a structure of the player's farm."""
    from .house_click_menu import HouseMenu
    options = farm_options(game_state, house)
    if not options:
        return

    def callback(option: str) -> None:
        game_state.info_window = None
        game_state.active_house_menu = None
        do_farm_option(game_state, house, option)

    game_state.info_window = HouseMenu(game_state.screen, house, options, game_state.font, game_state,
                                       click_pos=click_pos, callback=callback)
    game_state.active_house_menu = house


def do_farm_option(game_state: 'GameState', house, option: str) -> None:
    """Carry out a farm building's menu option."""
    from .farm_build_mode import open_build_mode
    from .info_window import InfoWindow
    game = game_state.game
    farm, owner, now = game.farm, game.farm_owner, game_state.date
    structure = game.farm_map.structure_of(house)
    if structure is None:
        return
    region = farm.layout.pen_of(structure) if structure.kind in (*COOPS, TROUGH) else None
    if option == BUILD_OPTION:
        open_build_mode(game_state)
    elif option in (TAKE_DOWN_OPTION, CALL_OFF_OPTION):
        _say(game_state, farm.demolish(structure.id, owner))
    elif option == COLLECT_OPTION:
        if region is None:
            game_state.show_warning("This stands in no pen.")
            return
        eggs_before = owner.holds("Eggs")
        if _say(game_state, farm.collect_eggs(region, owner)) and owner.holds("Eggs") > eggs_before:
            on_goods_received(game_state, {"Eggs": owner.holds("Eggs") - eggs_before})
    elif option == PEN_OPTION:
        if region is None:
            game_state.show_warning("This coop stands in no pen.")
            return
        game_state.info_window = InfoWindow(game_state.screen, pen_report(game, region, now), ["OK"],
                                            game_state.font, game)
    elif option.startswith(BIN_PREFIX):
        good = option[len(BIN_PREFIX):]
        _say(game_state, farm.deposit_feed(good, BIN_STEP, owner))
    elif option.startswith(HIRE_OPTION):
        _say(game_state, farm.hire_herder(owner, now))
    elif option == DISMISS_OPTION:
        _say(game_state, farm.dismiss_herder())
    elif option in (HERDER_SELLS_OPTION, HERDER_KEEPS_OPTION) and farm.herder is not None:
        farm.herder.sells_eggs = option == HERDER_SELLS_OPTION
        game_state.show_warning("Your herder will take the eggs to market." if farm.herder.sells_eggs
                                else "Your herder will leave the eggs in your basket.")
    elif option == POUR_OPTION:
        _say(game_state, farm.pour_water(structure.id))
    elif option.startswith(FILL_PREFIX):
        _say(game_state, farm.fill_food(structure.id, option[len(FILL_PREFIX):], owner))
    elif option == TIP_OPTION:
        _say(game_state, farm.tip_out(structure.id))
    elif option == FETCH_OPTION:
        _say(game_state, farm.fetch_water(structure.id))
    game.farm_map.sync(now)


# -- the farmer, the player, the birds --------------------------------------------------

def farmer_options(game_state: 'GameState') -> List[str]:
    farm = game_state.game.farm
    options = [f"{BUY_HEN_OPTION} ({farm.bird_price(HEN):g} coin)",
               f"{BUY_ROOSTER_OPTION} ({farm.bird_price(ROOSTER):g} coins)"]
    if farm.crate:
        options.append(SELL_BIRDS_OPTION)
    return options


def do_farmer_option(game_state: 'GameState', option: str) -> bool:
    """A chicken bought from or sold to the farmer; False if the option was none of these."""
    game = game_state.game
    farm, owner, now = game.farm, game.farm_owner, game_state.date
    if option.startswith(BUY_HEN_OPTION) or option.startswith(BUY_ROOSTER_OPTION):
        sex = HEN if option.startswith(BUY_HEN_OPTION) else ROOSTER
        if _say(game_state, farm.buy_bird(sex, owner, now)):
            on_money_spent(game_state, farm.bird_price(sex))
        return True
    if option == SELL_BIRDS_OPTION:
        money = owner.money
        for bird_id in list(farm.crate):
            farm.sell_bird(bird_id, owner, now)
        game_state.show_warning(f"The farmer gave you {owner.money - money:.1f} coins for your chickens.")
        on_money_received(game_state, owner.money - money)
        return True
    return False


def player_options(game_state: 'GameState') -> List[str]:
    return [RELEASE_OPTION] if game_state.game.farm.crate else []


def release_where_standing(game_state: 'GameState') -> None:
    """Let the carried birds out in the pen the player stands in."""
    game = game_state.game
    feet = game.game_map.map_player.feet
    tile = game.farm_map.tile_of(*feet)
    _say(game_state, game.farm.release(tile, game_state.date))
    game.farm_map.sync(game_state.date)


def chicken_options(game_state: 'GameState', chicken) -> List[str]:
    return [PICK_UP_OPTION] if hasattr(chicken, "bird_id") else []


def pick_up(game_state: 'GameState', chicken) -> None:
    game = game_state.game
    _say(game_state, game.farm.catch(chicken.bird_id))
    game.farm_map.sync(game_state.date)
