"""What the player hears inside a building (docs/interiors.md, 3.3).

The town goes on outside, heard through the walls: every ambient loop at INDOOR_MUFFLE of its volume where
the house's door is (Ambience.update's `at` and `muffle`), the rain on the roof louder than the rest,
RAIN_ON_ROOF, since it falls on the thatch overhead. The fire in the hearth crackles, louder the nearer the
player stands (`hearth_volume`, HEARTH_VOLUME_BY_DISTANCE in tiles).

And the house's own small life (`HouseSounds`, owned by Game): now and then, once in CRITTER_EVERY_HOURS of
game time spent inside, the sparrows in the thatch chirp (by day, `sparrow_thatch_*`) or the mice in the
walls squeak or scurry (`mouse_*`, more by night, MICE_BY_NIGHT), never the same sound twice running, near
or far by chance, a little to one side. The sounds are synthesised by
build_tools/Sound_Synth/house_critters.py.
"""

import datetime
import math
import random
from typing import List, Optional, Tuple

import pygame

from ..ambience import by_steps
from ..daylight import sun_hour
from ..map_clock import MapClock

INDOOR_MUFFLE = 0.25
RAIN_ON_ROOF = 0.6
#: The hearth's crackle by the player's distance from it, in tiles
HEARTH_VOLUME_BY_DISTANCE = ((0.0, 0.5), (2.0, 0.42), (5.0, 0.22), (9.0, 0.08), (14.0, 0.0))
#: Game hours inside between two of the house's small sounds, drawn between these
CRITTER_EVERY_HOURS = (0.5, 1.5)
#: The sparrows are about by day, by the sun hour (they go quiet as it gets dark)
SPARROWS_BY_HOUR = ((0.0, 0.0), (5.5, 0.0), (7.0, 1.0), (19.0, 1.0), (20.5, 0.0), (24.0, 0.0))
#: How much likelier a mouse is than a sparrow at night (and by day the other way about)
MICE_BY_NIGHT = 3.0
CRITTER_VOLUME = 0.35
CRITTER_LOUDNESS = (0.45, 1.0)
CRITTER_PAN = 0.6


def hearth_volume(interior, feet: Tuple[float, float]) -> float:
    """How loud the fire in the room's hearth is where the player stands; 0 in a room without one."""
    hearth = interior.piece_used_as("hearth") if interior is not None else None
    if hearth is None:
        return 0.0
    cx, cy = hearth.rect.center
    tiles = math.hypot(feet[0] - cx, feet[1] - cy) / interior.tile_size
    return by_steps(HEARTH_VOLUME_BY_DISTANCE, tiles)


def critter_kind(moment: datetime.datetime, rng: random.Random) -> str:
    """'sparrow' or 'mouse', by the hour: sparrows only while they are about, mice likelier by night."""
    day = by_steps(SPARROWS_BY_HOUR, sun_hour(moment))
    sparrow_weight = day
    mouse_weight = 1.0 + (MICE_BY_NIGHT - 1.0) * (1.0 - day)
    return "sparrow" if rng.random() * (sparrow_weight + mouse_weight) < sparrow_weight else "mouse"


class HouseSounds:
    """When the house's next small sound comes, and which.

    Args:
        sounds: The game's sounds; `sparrow_thatch_*` and `mouse_*` are used.
        rng: Where the draws come from (seed one in tests).
    """

    def __init__(self, sounds: dict, rng: Optional[random.Random] = None) -> None:
        self.rng = rng or random.Random()
        self.kinds = {
            "sparrow": [s for name, s in sorted(sounds.items()) if name.startswith("sparrow_thatch")],
            "mouse": [s for name, s in sorted(sounds.items()) if name.startswith("mouse_")],
        }
        self.last: Optional[pygame.mixer.Sound] = None
        self.wait = self.rng.uniform(*CRITTER_EVERY_HOURS)
        self.clock = MapClock()

    def update(self, now: datetime.datetime, inside: bool) -> Optional[str]:
        """Count the game time spent inside (shown and not paused) and make a sound when due; its kind, or None."""
        hours = self.clock.hours(now, inside)
        if hours <= 0:
            return None
        self.wait -= hours
        if self.wait > 0:
            return None
        self.wait = self.rng.uniform(*CRITTER_EVERY_HOURS)
        kind = critter_kind(now, self.rng)
        self.play(kind)
        return kind

    def play(self, kind: str) -> None:
        choices = self.kinds.get(kind) or []
        if not choices or not pygame.mixer.get_init():
            return
        sound = self.rng.choice([s for s in choices if s is not self.last] or choices)
        self.last = sound
        channel = pygame.mixer.find_channel()
        if channel:
            volume = CRITTER_VOLUME * self.rng.uniform(*CRITTER_LOUDNESS)
            pan = self.rng.uniform(-CRITTER_PAN, CRITTER_PAN)
            channel.set_volume(volume * min(1.0, 1.0 - pan), volume * min(1.0, 1.0 + pan))
            channel.play(sound)
