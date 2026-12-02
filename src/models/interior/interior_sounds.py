"""What the player hears inside a building (docs/interiors.md, 3.3).

The town goes on outside, heard through the walls: every ambient loop at INDOOR_MUFFLE of its volume where
the house's door is (Ambience.update's `at` and `muffle`), the rain on the roof louder than the rest,
RAIN_ON_ROOF, since it falls on the thatch overhead. The fire in the hearth crackles, louder the nearer the
player stands (`hearth_volume`, HEARTH_VOLUME_BY_DISTANCE in tiles).

And the house's own small life (`HouseSounds`, owned by Game): now and then, once in CRITTER_EVERY_HOURS of
game time spent inside, the sparrows in the thatch chirp (by day, `sparrow_thatch_*`) or the mice in the
walls squeak or scurry (`mouse_*`, more by night, MICE_BY_NIGHT), never the same sound twice running, near
or far by chance, a little to one side; in a church the pigeons in the tower coo and clatter their wings
instead of the sparrows (`pigeon_*`). The sounds are synthesised by build_tools/Sound_Synth/house_critters.py
and church_pigeons.py.

Behind an inn's door marked `Snores` (InnerDoor.snores) a sleeper snores by night (`Snoring`, owned by Game):
once in SNORE_EVERY_MINUTES of game time spent on that floor between SNORE_FROM and SNORE_TO by the sun
hour, a `snore_*` (synthesised by build_tools/Sound_Synth/snoring.py), as loud as the player is near the
nearest such door (SNORE_VOLUME_BY_DISTANCE) and from its side.

The church bell (`bell_volume`) is heard by the player's place in the town, through the walls of any
building they are in, and loudest under the tower in the church itself. A room's own `Muffle`,
`Rain_muffle` and `Critters` (models/interior/interior_map.py) change how it sounds: the church is heard
through stone, its roof is high, and pigeons coo in its tower instead of the thatch's sparrows.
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
#: Game minutes on the floor between two snores, drawn between these, and the sun hours they come in
SNORE_EVERY_MINUTES = (6.0, 18.0)
SNORE_FROM, SNORE_TO = 21.5, 5.5
#: A snore's loudness by the player's distance from the door, in tiles
SNORE_VOLUME_BY_DISTANCE = ((0.0, 0.55), (2.0, 0.4), (5.0, 0.16), (9.0, 0.04), (12.0, 0.0))
SNORE_PAN = 0.5
#: The church bell heard from inside: in the church itself the tower is overhead, louder than anywhere out
#: of doors; through another building's walls at this share of what it would be outside
BELL_IN_CHURCH = 0.55
BELL_INDOORS = 0.5


def hearth_volume(interior, feet: Tuple[float, float]) -> float:
    """How loud the fire in the room's hearth is where the player stands; 0 in a room without one."""
    hearth = interior.piece_used_as("hearth") if interior is not None else None
    if hearth is None:
        return 0.0
    cx, cy = hearth.rect.center
    tiles = math.hypot(feet[0] - cx, feet[1] - cy) / interior.tile_size
    return by_steps(HEARTH_VOLUME_BY_DISTANCE, tiles)


#: A room's critters (the map's `Critters`, in the plural) and the sounds' kind (`<kind>_*`, by day or by night)
DAY_CRITTERS = {"sparrows": "sparrow", "pigeons": "pigeon"}
NIGHT_CRITTERS = {"mice": "mouse"}


def critter_kind(moment: datetime.datetime, rng: random.Random,
                 critters: Tuple[str, ...] = ("sparrows", "mice")) -> Optional[str]:
    """Which of the room's `critters` is heard: a day bird ('sparrow' in the thatch, 'pigeon' in a tower) only
    while they are about, 'mouse' likelier by night; None if the room has none to be heard now."""
    day = by_steps(SPARROWS_BY_HOUR, sun_hour(moment))
    bird = next((DAY_CRITTERS[c] for c in critters if c in DAY_CRITTERS), None)
    mouse = next((NIGHT_CRITTERS[c] for c in critters if c in NIGHT_CRITTERS), None)
    bird_weight = day if bird else 0.0
    mouse_weight = (1.0 + (MICE_BY_NIGHT - 1.0) * (1.0 - day)) if mouse else 0.0
    if bird_weight + mouse_weight <= 0:
        return None
    return bird if rng.random() * (bird_weight + mouse_weight) < bird_weight else mouse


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
            "pigeon": [s for name, s in sorted(sounds.items()) if name.startswith("pigeon_")],
            "mouse": [s for name, s in sorted(sounds.items()) if name.startswith("mouse_")],
        }
        self.last: Optional[pygame.mixer.Sound] = None
        self.wait = self.rng.uniform(*CRITTER_EVERY_HOURS)
        self.clock = MapClock()

    def update(self, now: datetime.datetime, inside: bool,
               critters: Tuple[str, ...] = ("sparrows", "mice")) -> Optional[str]:
        """Count the game time spent inside (shown and not paused) and make a sound of the room's `critters`
        when due; its kind, or None."""
        hours = self.clock.hours(now, inside)
        if hours <= 0:
            return None
        self.wait -= hours
        if self.wait > 0:
            return None
        self.wait = self.rng.uniform(*CRITTER_EVERY_HOURS)
        kind = critter_kind(now, self.rng, critters)
        if kind is not None:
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


def snoring_hours(moment: datetime.datetime) -> bool:
    """Whether the inn's sleepers are asleep: from SNORE_FROM to SNORE_TO by the sun hour."""
    hour = sun_hour(moment)
    return hour >= SNORE_FROM or hour < SNORE_TO


def snore_loudness(interior, feet: Tuple[float, float]) -> Tuple[float, float]:
    """How loud a snore is where the player stands, and from which side (-1 left to 1 right): by the
    nearest door that `snores` in the room. (0, 0) in a room with none."""
    doors = [door for door in getattr(interior, "doors", ()) if door.snores] if interior is not None else []
    if not doors:
        return 0.0, 0.0
    door = min(doors, key=lambda d: math.hypot(feet[0] - d.rect.centerx, feet[1] - d.rect.centery))
    dx, dy = door.rect.centerx - feet[0], door.rect.centery - feet[1]
    tiles = math.hypot(dx, dy) / interior.tile_size
    pan = max(-1.0, min(1.0, dx / (4 * interior.tile_size))) * SNORE_PAN
    return by_steps(SNORE_VOLUME_BY_DISTANCE, tiles), pan


class Snoring:
    """When the next snore comes from behind a snoring door, and how loud.

    Args:
        sounds: The game's sounds; `snore_*` are used.
        rng: Where the draws come from (seed one in tests).
    """

    def __init__(self, sounds: dict, rng: Optional[random.Random] = None) -> None:
        self.rng = rng or random.Random()
        self.snores = [s for name, s in sorted(sounds.items()) if name.startswith("snore_")]
        self.last: Optional[pygame.mixer.Sound] = None
        self.wait = self.rng.uniform(*SNORE_EVERY_MINUTES)
        self.clock = MapClock()

    def update(self, now: datetime.datetime, inside: bool, interior, feet: Tuple[float, float]) -> float:
        """Count the game time spent inside (shown and not paused) and snore when due, at night, in a room
        with a snoring door; the loudness it was played at, or 0."""
        minutes = self.clock.hours(now, inside) * 60
        if minutes <= 0 or not snoring_hours(now):
            return 0.0
        volume, pan = snore_loudness(interior, feet)
        if volume <= 0:
            return 0.0
        self.wait -= minutes
        if self.wait > 0:
            return 0.0
        self.wait = self.rng.uniform(*SNORE_EVERY_MINUTES)
        self.play(volume, pan)
        return volume

    def play(self, volume: float, pan: float) -> None:
        if not self.snores or not pygame.mixer.get_init():
            return
        sound = self.rng.choice([s for s in self.snores if s is not self.last] or self.snores)
        self.last = sound
        channel = pygame.mixer.find_channel()
        if channel:
            channel.set_volume(volume * min(1.0, 1.0 - pan), volume * min(1.0, 1.0 + pan))
            channel.play(sound)


def bell_volume(loudest: float, distance: float, reach: float, inside: bool = False,
                in_church: bool = False) -> float:
    """How loud the church bell is: `loudest` at the church's walls falling away to nothing at `reach` px
    off (`distance`, from where the player is in the town), at BELL_INDOORS of that indoors, and
    BELL_IN_CHURCH under the tower inside the church."""
    if in_church:
        return BELL_IN_CHURCH
    volume = loudest * (1.0 - distance / reach) if distance < reach else 0.0
    return volume * BELL_INDOORS if inside else volume
