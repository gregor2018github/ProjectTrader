"""The menus of the player's chicken farm: its buildings, the farmer who sells birds, the player, the birds.

A click on one of the farm's structures (a ``House`` whose ``farm_id`` is set,
models/player_farm.py) opens ``show_farm_menu``: a coop gathers the pen's eggs,
shows the pen and the farm's ledger (farm_ledger_window.py), stocks the feed bin
and hires the herder; a trough takes the
water in the player's bucket or a food from the stock, or is tipped out
(food comes out of the player's stores wherever it lies, as each option says;
only a building's Wood and Stone must be carried to it, building_hammer.py); a
barrel or well fills the bucket, and a barrel takes its water too (the same
as a click with the bucket in hand, water_bucket.py); anything can be taken down, and anything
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
from ...sim.farm.ground import target_wear
from ..transaction_feedback import on_goods_received, on_money_received, on_money_spent

if TYPE_CHECKING:
    from ...game_state import GameState

BUILD_OPTION = "Build on Your Farm"
COLLECT_OPTION = "Collect Eggs"
PEN_OPTION = "Look at the Pen"
LEDGER_OPTION = "Farm Ledger"            # farm_ledger_window.py
FETCH_OPTION = "Fill Your Bucket"
POUR_OPTION = "Pour in Your Bucket"
TIP_OPTION = "Tip It Out"
TAKE_DOWN_OPTION = "Take Down"
CALL_OFF_OPTION = "Call Off Building"
KEEP_OPTION = "Keep It Standing"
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
    game_state.show_hint(outcome.message)
    return bool(outcome)


def _foods_held(game) -> List[str]:
    return [good for good in game.farm.config.foods if game.farm_owner.holds(good) > 0]


def _food_option(game, prefix: str, good: str) -> str:
    """"Fill with Wheat (12 in your stores)": the food comes out of the stores, wherever it lies."""
    return f"{prefix}{good} ({game.farm_owner.holds(good)} in your stores)"


def _food_of(option: str, prefix: str) -> str:
    """The good a food option names, without what it says of the stores."""
    return option[len(prefix):].split(" (", 1)[0]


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
    if structure.teardown:
        return [KEEP_OPTION, BUILD_OPTION]
    if not structure.built:
        return [CALL_OFF_OPTION, BUILD_OPTION]
    options: List[str] = []
    if structure.kind in COOPS:
        options += [COLLECT_OPTION, PEN_OPTION, LEDGER_OPTION]
        options += [_food_option(game, BIN_PREFIX, good) for good in _foods_held(game)]
        if farm.herder is None:
            options.append(f"{HIRE_OPTION} ({farm.config.herder.wage_per_day:g} a day)")
        else:
            options.append(HERDER_KEEPS_OPTION if farm.herder.sells_eggs else HERDER_SELLS_OPTION)
            options.append(DISMISS_OPTION)
    elif structure.kind == TROUGH:
        contents = farm.troughs.get(structure.id)
        options.append(POUR_OPTION)
        options += [_food_option(game, FILL_PREFIX, good) for good in _foods_held(game)]
        if contents is not None and not contents.empty:
            options.append(TIP_OPTION)
        options.append(COLLECT_OPTION)
    elif structure.kind in WATER_SOURCES:
        options.append(FETCH_OPTION)
        if structure.kind == WATER_BARREL:
            options.append(POUR_OPTION)
    options += [TAKE_DOWN_OPTION, BUILD_OPTION]
    return options


#: From how much wear (or the wear the birds are bringing it to) the pen's sheet speaks of its ground
GROUND_MUD_FROM = 0.75
GROUND_BARE_FROM = 0.45


def ground_words(farm, region, birds: int) -> str:
    """What the pen's sheet says of its ground: churned to mud by too many birds, or scratched bare."""
    tiles = len(region.tiles)
    wear = farm.ground.mean(region.tiles)
    coming = target_wear(birds, tiles, farm.config.ground)
    if coming >= GROUND_MUD_FROM:
        state = "have churned" if wear >= GROUND_MUD_FROM else "are churning"
        return f"Too crowded: {birds} birds on {tiles} tiles {state} the ground to mud."
    if wear >= GROUND_MUD_FROM:
        return "The ground is still mud from too many birds; the grass will take a while to grow back."
    if wear >= GROUND_BARE_FROM:
        return "The grass is scratched bare in places."
    return ""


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
    ground = ground_words(farm, region, summary["birds"])
    if ground:
        lines.append(ground)
    if summary["birds"] > summary["places"]:
        lines.append(f"{summary['birds'] - summary['places']} sleep outside: they lay less and suffer in the cold.")
    if farm.feed_bin:
        lines.append("Feed bin: " + ", ".join(f"{n} {good}" for good, n in sorted(farm.feed_bin.items())))
    if farm.herder is not None:
        lines.append(f"Your herder has worked {farm.herder.days_worked} days, paid {farm.herder.wages_paid:.1f} coins.")
    bucket = getattr(getattr(game, "player", None), "bucket", None)
    lines.append(f"Loose eggs in your basket: {len(farm.basket)}; your bucket: "
                 f"{bucket.describe() if bucket is not None else 'none'}")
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
    elif option in (TAKE_DOWN_OPTION, CALL_OFF_OPTION, KEEP_OPTION):
        _say(game_state, farm.mark_teardown(structure.id, owner))     # taken down with the hammer
    elif option == LEDGER_OPTION:
        from .farm_ledger_window import open_farm_ledger
        open_farm_ledger(game_state, house)
    elif option == COLLECT_OPTION:
        if region is None:
            game_state.show_hint("This stands in no pen.")
            return
        eggs_before = owner.holds("Eggs")
        if _say(game_state, farm.collect_eggs(region, owner)) and owner.holds("Eggs") > eggs_before:
            on_goods_received(game_state, {"Eggs": owner.holds("Eggs") - eggs_before})
    elif option == PEN_OPTION:
        if region is None:
            game_state.show_hint("This coop stands in no pen.")
            return
        game_state.info_window = InfoWindow(game_state.screen, pen_report(game, region, now), ["OK"],
                                            game_state.font, game)
    elif option.startswith(BIN_PREFIX):
        good = _food_of(option, BIN_PREFIX)
        _say(game_state, farm.deposit_feed(good, BIN_STEP, owner))
    elif option.startswith(HIRE_OPTION):
        _say(game_state, farm.hire_herder(owner, now))
    elif option == DISMISS_OPTION:
        _say(game_state, farm.dismiss_herder())
    elif option in (HERDER_SELLS_OPTION, HERDER_KEEPS_OPTION) and farm.herder is not None:
        farm.herder.sells_eggs = option == HERDER_SELLS_OPTION
        game_state.show_hint("Your herder will take the eggs to market." if farm.herder.sells_eggs
                                else "Your herder will leave the eggs in your basket.")
    elif option in (POUR_OPTION, FETCH_OPTION):
        from .water_bucket import BARREL, TROUGH as TROUGH_TARGET, WELL, use_on
        target = (TROUGH_TARGET if structure.kind == TROUGH else BARREL if structure.kind == WATER_BARREL
                  else WELL)
        bucket = game.player.bucket
        if option == POUR_OPTION and bucket.empty:
            game_state.show_hint("Your bucket is empty. Fill it at a well.")
        elif option == FETCH_OPTION and bucket.full:
            game_state.show_hint("Your bucket is full.")
        elif option == POUR_OPTION and target == BARREL and farm.barrel_room(structure.id) <= 1e-6:
            game_state.show_hint("The barrel is full to the brim.")
        elif option == FETCH_OPTION and target == BARREL and not bucket.empty:
            # Topping the bucket up from the barrel, not pouring it in
            drawn = farm.draw_water(structure.id, bucket.room)
            if drawn:
                bucket.fill("water", drawn.amount)
            game_state.show_hint(drawn.message)
        else:
            message = use_on(game_state, house, target)
            if message:
                game_state.show_hint(message)
    elif option.startswith(FILL_PREFIX):
        _say(game_state, farm.fill_food(structure.id, _food_of(option, FILL_PREFIX), owner))
    elif option == TIP_OPTION:
        _say(game_state, farm.tip_out(structure.id))
    game.farm_map.sync(now)


# -- the farmer, the player, the birds --------------------------------------------------

def _in_hands(game) -> List[int]:
    """The farm's chickens the player carries in their hands (chicken_carrying.py)."""
    return [i for i in game.depot.carried_birds() if i in game.farm.crate]


def farmer_options(game_state: 'GameState') -> List[str]:
    farm = game_state.game.farm
    options = [f"{BUY_HEN_OPTION} ({farm.bird_price(HEN):g} coin)",
               f"{BUY_ROOSTER_OPTION} ({farm.bird_price(ROOSTER):g} coins)"]
    if _in_hands(game_state.game):
        options.append(SELL_BIRDS_OPTION)
    return options


def do_farmer_option(game_state: 'GameState', option: str) -> bool:
    """A chicken bought from or sold to the farmer; False if the option was none of these."""
    from .chicken_carrying import take_bird
    game = game_state.game
    farm, owner, now = game.farm, game.farm_owner, game_state.date
    if option.startswith(BUY_HEN_OPTION) or option.startswith(BUY_ROOSTER_OPTION):
        sex = HEN if option.startswith(BUY_HEN_OPTION) else ROOSTER
        price = farm.bird_price(sex)
        if owner.money + 1e-9 < price:
            game_state.show_hint(f"A {sex} costs {price:.0f} coins; you have {owner.money:.0f}.")
            return True
        take_bird(game_state, sex, lambda: farm.buy_bird(sex, owner, game_state.date, limit_crate=False),
                  on_done=lambda _: on_money_spent(game_state, price))
        return True
    if option == SELL_BIRDS_OPTION:
        money = owner.money
        for bird_id in _in_hands(game):
            if farm.sell_bird(bird_id, owner, now):
                game.depot.remove_bird(bird_id)
        game_state.show_hint(f"The farmer gave you {owner.money - money:.1f} coins for the chickens "
                                f"in your hands.")
        on_money_received(game_state, owner.money - money)
        return True
    return False


def player_options(game_state: 'GameState') -> List[str]:
    return [RELEASE_OPTION] if _in_hands(game_state.game) else []


def release_where_standing(game_state: 'GameState') -> None:
    """Let the chickens in the player's hands out in the pen they stand in."""
    game = game_state.game
    feet = game.game_map.map_player.feet
    tile = game.farm_map.tile_of(*feet)
    carried = _in_hands(game)
    if not carried:
        game_state.show_hint("You carry no chickens in your hands.")
        return
    if _say(game_state, game.farm.release(tile, game_state.date, carried)):
        for bird_id in carried:
            game.depot.remove_bird(bird_id)
    game.farm_map.sync(game_state.date)


def chicken_options(game_state: 'GameState', chicken) -> List[str]:
    return [PICK_UP_OPTION] if hasattr(chicken, "bird_id") else []


def pick_up(game_state: 'GameState', chicken) -> None:
    from .chicken_carrying import take_bird
    game = game_state.game
    bird_id = chicken.bird_id
    bird = game.farm.birds.get(bird_id)

    def catch():
        outcome = game.farm.catch(bird_id, limit_crate=False)
        if outcome:
            outcome.amount = bird_id
        return outcome

    take_bird(game_state, bird.sex if bird is not None else "chicken", catch)
    game.farm_map.sync(game_state.date)
