"""The second line under a figurine's name in its bubble: who they are."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from src.models.figurines.humans.npcs.npc import STANDING_BY_CLASS
from src.models.figurines.humans.npcs.trader import Trader
from src.models.figurines.humans.npcs.trader_blacksmith import TraderBlacksmith
from src.models.figurines.humans.npcs.trader_shepherdess import TraderShepherdess
from src.models.figurines.humans.npcs.townsperson import Townsperson


def setup_module(_module) -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))


def test_a_trader_has_a_name_and_his_trade_under_it() -> None:
    her = TraderShepherdess(0.0, 0.0, 32)
    assert her.display_name == "Elsbeth" and her.subtitle == "Shepherdess"


def test_every_trader_has_a_name_of_his_own() -> None:
    import src.models.figurines.humans.npcs as npcs
    import importlib
    import pkgutil
    traders = []
    for info in pkgutil.iter_modules(npcs.__path__):
        if info.name.startswith("trader_"):
            module = importlib.import_module(f"{npcs.__name__}.{info.name}")
            traders += [c for c in vars(module).values()
                        if isinstance(c, type) and issubclass(c, Trader) and c is not Trader]
    names = [cls.NAME for cls in traders]
    assert len(traders) >= 15
    assert all(cls.NAME != cls.TRADE for cls in traders)
    assert len(set(names)) == len(names)


def test_a_townsperson_has_their_class_under_their_name() -> None:
    person = Townsperson("middling_bartholomew", "Bartholomew", 32)
    assert person.subtitle == STANDING_BY_CLASS["Middling Sort"] == "Burgher"


def test_the_bubble_is_wide_enough_for_the_line_under_the_name() -> None:
    from types import SimpleNamespace
    from src.ui.helper_modules.figurine_bubbles import FigurineMenu
    screen = pygame.Surface((600, 400))
    state = SimpleNamespace(screen=screen, font=pygame.font.Font(None, 20),
                            game=SimpleNamespace(game_map=SimpleNamespace(map_player=None)))
    smith = TraderBlacksmith(0.0, 0.0, 32)
    menu = FigurineMenu(screen, smith, ["Chat"], state, pygame.Rect(300, 300, 40, 50))
    assert menu.subtitle == "Blacksmith"
    assert menu.rect.width >= menu.subtitle_font.size("Blacksmith")[0]
    menu.draw()
