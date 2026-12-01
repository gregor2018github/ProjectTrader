"""The player's chicken farm as a business actor: land, buildings, pens, a flock, troughs, eggs, a herder.

``Farm`` (farm.py) holds it and runs its hours; its numbers come from
``assets/data/chicken_farm.json`` (config.py). ``python -m src.sim.farm.run``
plays one headless for years under several strategies. ``docs/chicken_farm.md``
has the design and the balance. No pygame.
"""
from .config import FarmConfig, load_config
from .farm import Farm, FarmEvent, Outcome, summarise_events
from .owner import Owner, Purse

__all__ = ["Farm", "FarmConfig", "FarmEvent", "Outcome", "Owner", "Purse", "load_config", "summarise_events"]
