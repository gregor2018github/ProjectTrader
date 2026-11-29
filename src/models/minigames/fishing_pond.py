"""The pond of the fishing minigame: its shape, its fish and how they behave.

Everything here is in the scene's own low-resolution pixels (``LOW_W`` x
``LOW_H``, drawn four times larger as pixel art, see ``fishing_scene.py``):
the water's surface lies at ``WATER_Y``, the player's bank ends at
``BANK_EDGE`` and the bottom follows ``bottom_y(x)``: a shelf under the bank,
a steep drop-off, the deep hollow in the middle and the shallows with the
reeds on the far side. Each kind of fish (``SPECIES``) keeps to its own parts
of it (``Species.zones``), so how far the player casts, and how deep the bait
hangs, decides what can bite.

How keen they are goes by the hour and the weather (``bite_mood``: rain and the
best morning hour are the good times, noon the poorest), and each kind has its
own hours on top (``Species.hours``: the pike by night, the perch by day).

A fish (``Fish``) wanders its zone until it notices a bait it likes the look
of, then swims up, inspects it, nibbles it a few times (``Species.nibbles``)
and takes it, swimming off with it for ``Species.take_window`` seconds: the
moment to strike. Struck too early it flees, too late it has the worm. What it
likes depends on what it is: most fish only come to a bait lying calm, and a
twitch turns away one on its way; the predators (``Species.lure`` above 0) hardly
look at a still bait, but come to one kept stirring (``Hook.stir``): twitches
draw them, repeated short pulls most of all. They chase a bait being pulled and
hit it at once, holding on longer (``REEL_TAKE_STRETCH``), as the player has the
reel to let go of first. A bait pulled in at length (``Hook.ignored``) is of no
interest to any fish, so it can always be brought home.
Minnows nibble and never take. Only one fish deals with the bait at a time
(``Hook.engaged``). Once hooked, the fight (``fishing.py``) moves it.

No pygame here: what a fish does is plain numbers, so it can be tested and
tuned headless.
"""

import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from .fishing_waters import Resident, news, stock, water_of, weather_flags

LOW_W, LOW_H = 324, 160
WATER_Y = 66                     # the water's surface
BANK_EDGE = 78                   # where the player's bank meets the water
# The bottom, (x, y) from the bank across: a shelf, the drop-off, the deep hollow, the far shallows
_PROFILE = ((BANK_EDGE, WATER_Y), (86, 74), (98, 88), (114, 116), (132, 140), (158, 150), (190, 153),
            (218, 149), (236, 136), (252, 114), (268, 101), (288, 95), (308, 90), (LOW_W, 87))

PX_PER_FOOT = 5.0                # how deep the line hangs, for the player: low pixels a foot


class Bottom:
    """The shape of a water's bottom: (x, y) points from the bank (or the boat's bow) across,
    straight between them. Each fishing place has its own (``fishing_scene.SCENES``)."""

    def __init__(self, points: Sequence[Tuple[float, float]]) -> None:
        self.points = tuple(points)

    def y(self, x: float) -> float:
        """The bottom's height at x (the first point's under the bank or the boat)."""
        pts = self.points
        if x <= pts[0][0]:
            return pts[0][1]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= x <= x1:
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        return pts[-1][1]

    def in_water(self, x: float, y: float, margin: float = 2.0) -> Tuple[float, float]:
        """The nearest point to (x, y) that is in the water, margin clear of the surface, bottom and sides."""
        x = min(max(x, BANK_EDGE + 4), LOW_W - 3)
        floor = self.y(x) - margin
        y = min(max(y, WATER_Y + margin), max(WATER_Y + margin, floor))
        return x, y


#: The river pond: its bank comes up to the surface at BANK_EDGE
POND_BOTTOM = Bottom(_PROFILE)

#: Off the coast, fished from a boat whose bow ends at BANK_EDGE: sand five feet down under
#: the boat, sloping to the deep, then a reef of boulders rising to just under the surface on
#: the far right, where a cast too far or too deep sticks
COAST_BOTTOM = Bottom(((BANK_EDGE, 90), (94, 97), (112, 110), (136, 132), (164, 146), (196, 152),
                       (226, 148), (246, 136), (262, 119), (276, 106), (290, 97), (298, 88),
                       (306, 81), (314, 76), (LOW_W, 73)))


#: Where the river parts round an island: a sandy shelf under the bank, a deep channel, the gravel
#: bar running out from the island's tip (still deeper than the standard line), the second channel,
#: and the far slope with a sunken willow log on it, shallow enough there that a cast thrown too far sticks
FORK_BOTTOM = Bottom(((BANK_EDGE, WATER_Y), (86, 73), (96, 84), (110, 104), (126, 124), (142, 134),
                      (158, 126), (172, 110), (186, 103), (200, 108), (214, 124), (232, 138), (250, 140),
                      (266, 127), (282, 108), (296, 98), (304, 90), (314, 86), (LOW_W, 84)))


#: A bend in the wood: the inside of the bend a gentle point bar of sand sloping from the bank, the
#: deep pool scoured out under the far, outside bank, which is undercut, its roots hanging into the
#: water; a cast thrown too far catches in them
WOOD_BOTTOM = Bottom(((BANK_EDGE, WATER_Y), (90, 72), (110, 80), (134, 90), (160, 100), (190, 112),
                      (220, 124), (248, 136), (268, 144), (282, 146), (290, 138), (296, 120), (300, 100),
                      (304, 90), (312, 86), (LOW_W, 84)))


def bottom_y(x: float, bottom: Bottom = POND_BOTTOM) -> float:
    """The bottom's height at x (the bank's top over the bank)."""
    return bottom.y(x)


def profile() -> Sequence[Tuple[int, int]]:
    return _PROFILE


def in_water(x: float, y: float, margin: float = 2.0, bottom: Bottom = POND_BOTTOM) -> Tuple[float, float]:
    """The nearest point to (x, y) that is in the water, margin clear of the surface, bottom and sides."""
    return bottom.in_water(x, y, margin)


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else hi if v > hi else v


# ----------------------------------------------------------------------
# The species
# ----------------------------------------------------------------------

@dataclass(frozen=True)
class Species:
    key: str
    name: str
    cm: Tuple[int, int]            # the smallest and biggest (the big ones are rarer)
    value: float                   # coins for one of average size, from a plain cast
    zones: Tuple[Tuple[float, float, str, float, float], ...]   # x0, x1, "surface"/"bottom", depth from it d0..d1
    speed: float                   # low pixels a second at a fair swim
    sense: float                   # how far off it notices a bait
    nibbles: Tuple[int, int]       # nibbles before it takes (0: takes at once, as a pike does)
    take_window: float             # seconds from its taking the bait to its spitting it out with the worm
    take_chance: float             # after its nibbles, the chance it takes rather than wanders off
    caution: float                 # how long it looks, and how easily twitching scares it
    lure: float                    # how much a moving bait draws it, a predator; 0: it only comes to a calm one
    power: float                   # how hard it pulls on the line, for its average size
    stamina: float                 # how long it fights
    style: str                     # how it moves up and down in the fight (fishing.STYLES)
    shape: str                     # how its sprite is drawn (fishing_scene.fish_sprite)
    height: float                  # its body's height for its length
    colours: Tuple[Tuple[int, int, int], ...]   # back, side, belly, fins, marks
    swim: str = "cruise"           # how it goes about while not after the bait (SWIMS)
    tail_rate: float = 1.0         # how fast its tail beats, for its speed
    leaps: bool = False            # jumps clear of the water now and then, and in the fight
    minnow: bool = False           # nibbles but never takes
    hours: Tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0)   # how keen at dawn, by day, at dusk, by night
    slog: bool = False             # slow but heavy: the bigger, the longer its fight and the dearer an error (fishing.SLOG_*)
    lore: str = ""
    plumpness: float = 1.4         # its weight for its length: grams per 100 cm of length cubed (anglers' condition factor)

    def kg(self, cm: float) -> float:
        """What one of this kind and length weighs: it grows in all three directions."""
        return self.plumpness * cm ** 3 / 100_000

    @property
    def avg_cm(self) -> float:
        lo, hi = self.cm
        return lo + (hi - lo) * 0.38   # the mean of the draw in Fish.__init__


#: How a kind goes about, unhooked and not after the bait (``Fish._wander``):
#: cruise   -- swims from one spot of its zone to another, now and then rising (roach, perch)
#: grub     -- noses along the bottom, stopping to root in it head down, puffing up mud (tench, carp, barbel)
#: station  -- holds a place facing up the stream, swaying, then darts to another (trout, chub, salmon)
#: lurk     -- hangs quite still for a long time, then moves off in a rush (pike, wels)
#: lie      -- lies flat on the sand without a stir, then glides a little way and settles (flounder)
#: wriggle  -- winds along the bottom, resting in the mud between (eel)
#: skim     -- dashes along just under the surface, often breaking it (garfish)
#: patrol   -- long, slow, straight runs along the bottom, hardly ever stopping (cod, sturgeon)
#: A fish in a shoal follows its leader whatever its kind's way (``Fish.leader``).
SWIMS = ("cruise", "grub", "station", "lurk", "lie", "wriggle", "skim", "patrol")

SPECIES: Dict[str, Species] = {s.key: s for s in (
    # -- the still and slow waters --
    Species("roach", "Roach", (14, 32), 0.6,
            ((82, 199, "surface", 4, 26),), speed=15, sense=26, nibbles=(1, 2), take_window=0.75,
            take_chance=0.9, caution=0.7, lure=0.0, power=0.35, stamina=0.55, style="smooth", shape="roach",
            height=0.36, colours=((66, 88, 96), (190, 200, 198), (232, 230, 220), (196, 72, 52), (66, 88, 96)),
            hours=(1.0, 0.8, 1.2, 0.3), lore="Greedy and quick: it takes after a nibble or two.", plumpness=1.3),
    Species("rudd", "Rudd", (14, 30), 0.75,
            ((174, 304, "surface", 2, 16),), speed=15, sense=28, nibbles=(1, 3), take_window=0.75,
            take_chance=0.85, caution=0.8, lure=0.0, power=0.38, stamina=0.6, style="floater", shape="rudd",
            height=0.4, colours=((78, 90, 66), (210, 182, 104), (232, 216, 170), (226, 56, 34), (78, 90, 66)),
            hours=(1.0, 0.9, 1.2, 0.3), lore="Golden flanks and red fins, just under the surface.", plumpness=1.4),
    Species("tench", "Tench", (25, 55), 1.5,
            ((224, 310, "bottom", 1, 6),), speed=9, sense=24, nibbles=(2, 5), take_window=1.05,
            take_chance=0.7, caution=1.2, lure=0.0, power=0.7, stamina=1.2, style="sinker", shape="tench",
            height=0.38, colours=((40, 58, 30), (88, 108, 48), (150, 146, 80), (52, 66, 34), (196, 62, 40)),
            swim="grub", tail_rate=0.7, hours=(1.6, 0.5, 1.0, 0.8), slog=True,
            lore="The doctor fish, olive and slimy, with a red eye, grubbing in the weedy shallows.", plumpness=1.6),
    Species("perch", "Perch", (15, 40), 0.9,
            ((90, 136, "surface", 6, 40), (256, 318, "surface", 4, 24)), speed=17, sense=30, nibbles=(1, 3),
            take_window=0.7, take_chance=0.85, caution=0.8, lure=1.3, power=0.5, stamina=0.8, style="dart",
            shape="perch", height=0.42,
            colours=((64, 92, 48), (150, 160, 72), (214, 206, 150), (212, 92, 40), (44, 58, 30)),
            hours=(1.3, 1.0, 1.3, 0.2), lore="Lurks by the drop-off and the reeds; a twitch draws it.", plumpness=1.5),
    Species("bream", "Bream", (30, 56), 1.3,
            ((128, 246, "bottom", 2, 12),), speed=10, sense=24, nibbles=(2, 5), take_window=1.0,
            take_chance=0.7, caution=1.3, lure=0.0, power=0.6, stamina=1.0, style="sinker", shape="bream",
            height=0.5, colours=((96, 84, 52), (168, 146, 92), (204, 192, 150), (88, 76, 56), (96, 84, 52)),
            swim="grub", tail_rate=0.6, hours=(0.9, 0.5, 1.2, 1.3), slog=True,
            lore="Grubs on the bottom of the deep water, slow to make up its mind.", plumpness=1.4),
    Species("carp", "Carp", (40, 82), 2.0,
            ((148, 230, "bottom", 2, 10),), speed=11, sense=22, nibbles=(3, 7), take_window=1.15,
            take_chance=0.6, caution=1.6, lure=0.0, power=0.95, stamina=1.6, style="smooth", shape="carp",
            height=0.42, colours=((84, 74, 38), (166, 136, 58), (210, 182, 112), (124, 82, 48), (70, 60, 30)),
            swim="grub", tail_rate=0.7, hours=(1.2, 0.5, 1.2, 1.3), slog=True,
            lore="The old one of the hollow: many nibbles, then a slow, sliding take.", plumpness=1.8),
    Species("pike", "Pike", (45, 100), 2.4,
            ((252, 318, "surface", 6, 26), (108, 136, "surface", 10, 36)), speed=24, sense=40, nibbles=(0, 0),
            take_window=0.6, take_chance=1.0, caution=0.6, lure=2.6, power=1.05, stamina=1.3, style="dart",
            shape="pike", height=0.2,
            colours=((48, 78, 50), (106, 138, 78), (210, 208, 168), (138, 100, 58), (206, 204, 132)),
            swim="lurk", hours=(1.3, 0.2, 1.4, 2.4),
            lore="Waits in the weeds and strikes at what moves, without a nibble.", plumpness=0.75),
    Species("eel", "Eel", (40, 90), 1.8,
            ((94, 256, "bottom", 1, 5),), speed=12, sense=26, nibbles=(2, 4), take_window=0.9,
            take_chance=0.75, caution=1.0, lure=0.0, power=0.75, stamina=1.2, style="dart", shape="eel",
            height=0.13, colours=((40, 40, 30), (70, 66, 44), (128, 116, 72), (52, 50, 36), (40, 40, 30)),
            swim="wriggle", tail_rate=1.4, hours=(1.0, 1.0, 1.0, 1.0),
            lore="Only comes out of the mud at night.", plumpness=0.2),
    Species("golden_carp", "Golden Carp", (45, 86), 6.0,
            ((148, 230, "bottom", 2, 10),), speed=11, sense=22, nibbles=(4, 8), take_window=1.1,
            take_chance=0.55, caution=1.8, lure=0.0, power=1.0, stamina=1.7, style="dart", shape="carp",
            height=0.42, colours=((196, 128, 30), (236, 186, 70), (250, 226, 140), (220, 110, 40), (180, 110, 20)),
            swim="grub", tail_rate=0.7, hours=(1.2, 0.5, 1.2, 1.3),
            lore="A rare gold one among the carp. Few have seen it.", plumpness=1.8),
    Species("minnow", "Minnows", (4, 7), 0.0,
            ((84, 234, "surface", 2, 18),), speed=19, sense=30, nibbles=(3, 7), take_window=0.0,
            take_chance=0.0, caution=0.3, lure=0.0, power=0.0, stamina=0.1, style="smooth", shape="roach",
            height=0.32, colours=((90, 104, 100), (176, 190, 184), (210, 214, 206), (150, 150, 140), (90, 104, 100)),
            tail_rate=1.6, minnow=True, hours=(1.0, 1.0, 1.0, 0.4),
            lore="Pluck at the worm and are far too small for the hook.", plumpness=1.0),
    # -- the running waters --
    Species("dace", "Dace", (12, 28), 0.55,
            ((110, 262, "surface", 4, 22),), speed=19, sense=26, nibbles=(1, 2), take_window=0.6,
            take_chance=0.9, caution=0.6, lure=0.0, power=0.33, stamina=0.5, style="dart", shape="dace",
            height=0.26, colours=((62, 80, 96), (204, 212, 216), (240, 240, 234), (220, 210, 168), (150, 168, 184)),
            tail_rate=1.4, hours=(1.3, 0.9, 1.3, 0.3),
            lore="Slim and silver, quick in the stream; it takes fast and lets go fast.", plumpness=1.1),
    Species("chub", "Chub", (20, 60), 1.1,
            ((90, 130, "surface", 6, 24),), speed=14, sense=30, nibbles=(1, 3), take_window=0.8,
            take_chance=0.75, caution=1.5, lure=0.8, power=0.62, stamina=1.0, style="sinker", shape="chub",
            height=0.3, colours=((52, 58, 46), (170, 160, 118), (226, 220, 196), (204, 96, 56), (60, 56, 40)),
            swim="station", hours=(1.2, 0.7, 1.3, 0.9),
            lore="Big-headed and wary; it bolts for the roots once hooked.", plumpness=1.35),
    Species("gudgeon", "Gudgeon", (8, 16), 0.3,
            ((160, 214, "bottom", 1, 4),), speed=10, sense=18, nibbles=(1, 1), take_window=0.95,
            take_chance=0.95, caution=0.4, lure=0.0, power=0.25, stamina=0.4, style="sinker", shape="gudgeon",
            height=0.24, colours=((96, 92, 66), (172, 164, 128), (224, 218, 198), (150, 140, 104), (58, 52, 38)),
            swim="grub", tail_rate=1.3, hours=(1.0, 1.0, 1.0, 0.4),
            lore="A spotted little bottom fish with whiskers: greedy, and small.", plumpness=1.1),
    Species("barbel", "Barbel", (30, 80), 1.8,
            ((112, 160, "bottom", 1, 5),), speed=12, sense=22, nibbles=(2, 4), take_window=0.7,
            take_chance=0.8, caution=1.0, lure=0.0, power=0.95, stamina=1.4, style="sinker", shape="barbel",
            height=0.24, colours=((100, 92, 56), (180, 160, 102), (226, 212, 172), (190, 112, 62), (84, 74, 46)),
            swim="grub", tail_rate=0.9, hours=(1.1, 0.4, 1.4, 1.3),
            lore="Four whiskers and a flat belly, made for the stream; its bite rattles the float.", plumpness=1.1),
    Species("salmon", "Salmon", (55, 110), 7.0,
            ((120, 262, "surface", 10, 40),), speed=26, sense=34, nibbles=(0, 1), take_window=0.55,
            take_chance=0.9, caution=0.9, lure=1.6, power=1.05, stamina=1.4, style="runner", shape="salmon",
            height=0.27, colours=((58, 80, 98), (206, 212, 214), (244, 244, 238), (92, 106, 116), (30, 36, 44)),
            swim="station", leaps=True, hours=(1.3, 0.8, 1.3, 0.6),
            lore="The king of the river, up from the sea in autumn: it leaps and runs.", plumpness=1.0),
    Species("trout", "Brown Trout", (20, 55), 1.4,
            ((96, 220, "surface", 6, 24),), speed=20, sense=30, nibbles=(0, 1), take_window=0.55,
            take_chance=0.9, caution=1.3, lure=1.1, power=0.6, stamina=0.9, style="dart", shape="trout",
            height=0.27, colours=((84, 86, 50), (178, 150, 84), (232, 214, 160), (148, 118, 70), (30, 26, 20)),
            swim="station", leaps=True, hours=(1.4, 0.7, 1.4, 0.5),
            lore="Spotted black and red, shy of the light; it takes quick, then jumps.", plumpness=1.2),
    Species("wels", "Wels Catfish", (90, 200), 8.0,
            ((210, 288, "bottom", 1, 6),), speed=13, sense=30, nibbles=(1, 2), take_window=1.2,
            take_chance=0.8, caution=0.8, lure=0.0, power=1.25, stamina=1.8, style="bulldog", shape="wels",
            height=0.2, colours=((44, 46, 40), (86, 84, 66), (190, 184, 160), (58, 56, 44), (30, 30, 26)),
            swim="lurk", tail_rate=0.6, slog=True, hours=(0.5, 0.2, 1.0, 1.6),
            lore="A whiskered giant of the deep pool, as long as a man.", plumpness=0.85),
    # -- the sea --
    Species("herring", "Herring", (18, 32), 0.55,
            ((100, 250, "surface", 10, 40),), speed=20, sense=24, nibbles=(1, 2), take_window=0.55,
            take_chance=0.85, caution=0.7, lure=0.0, power=0.32, stamina=0.5, style="dart", shape="herring",
            height=0.24, colours=((38, 88, 112), (200, 214, 222), (242, 246, 246), (160, 176, 182), (120, 186, 204)),
            tail_rate=1.5, hours=(1.2, 0.8, 1.2, 0.7),
            lore="The Hansa's silver: shoals of thousands come in from the open sea.", plumpness=0.9),
    Species("flounder", "Flounder", (20, 45), 1.0,
            ((86, 250, "bottom", 0.5, 1.5),), speed=9, sense=18, nibbles=(2, 4), take_window=1.0,
            take_chance=0.8, caution=1.0, lure=0.0, power=0.55, stamina=0.9, style="flutter", shape="flat",
            height=0.15, colours=((108, 94, 68), (128, 112, 80), (150, 134, 100), (118, 102, 74), (190, 110, 60)),
            swim="lie", tail_rate=0.8, hours=(1.0, 0.8, 1.0, 1.2),
            lore="Flat as a plate and the colour of the sand, both its eyes on one side.", plumpness=1.5),
    Species("cod", "Cod", (35, 100), 1.6,
            ((140, 252, "bottom", 2, 10),), speed=12, sense=26, nibbles=(1, 3), take_window=0.9,
            take_chance=0.85, caution=0.9, lure=0.7, power=0.9, stamina=1.3, style="bulldog", shape="cod",
            height=0.27, colours=((96, 92, 60), (168, 156, 108), (226, 220, 196), (118, 110, 74), (74, 68, 44)),
            swim="patrol", tail_rate=0.8, hours=(1.1, 0.9, 1.1, 1.0),
            lore="Speckled, pot-bellied, a whisker on its chin; it bores for the bottom.", plumpness=1.0),
    Species("mackerel", "Mackerel", (25, 42), 0.8,
            ((120, 300, "surface", 3, 18),), speed=26, sense=32, nibbles=(0, 0), take_window=0.5,
            take_chance=1.0, caution=0.5, lure=2.0, power=0.5, stamina=0.8, style="runner", shape="mackerel",
            height=0.24, colours=((40, 108, 100), (192, 208, 208), (242, 242, 236), (90, 112, 112), (18, 34, 40)),
            tail_rate=1.6, hours=(1.2, 1.0, 1.2, 0.3),
            lore="Tiger-striped and never still: it hits a moving bait at once.", plumpness=1.0),
    Species("garfish", "Garfish", (40, 80), 1.2,
            ((110, 300, "surface", 2, 8),), speed=24, sense=30, nibbles=(1, 2), take_window=0.6,
            take_chance=0.85, caution=0.8, lure=1.3, power=0.55, stamina=0.9, style="dart", shape="garfish",
            height=0.1, colours=((36, 96, 98), (174, 198, 198), (234, 240, 238), (78, 108, 108), (36, 96, 98)),
            swim="skim", tail_rate=1.3, leaps=True, hours=(1.0, 1.0, 1.0, 0.2),
            lore="A needle with a beak, skimming the surface; its bones are green.", plumpness=0.18),
    Species("sturgeon", "Sturgeon", (100, 250), 9.0,
            ((150, 250, "bottom", 1, 5),), speed=10, sense=20, nibbles=(3, 6), take_window=1.2,
            take_chance=0.6, caution=1.6, lure=0.0, power=1.3, stamina=1.9, style="bulldog", shape="sturgeon",
            height=0.16, colours=((76, 80, 76), (130, 132, 124), (214, 210, 196), (90, 92, 86), (228, 224, 208)),
            swim="patrol", tail_rate=0.5, slog=True, hours=(1.0, 1.0, 1.0, 1.0),
            lore="An armoured giant from the days of old, its back in rows of bony plates.", plumpness=0.8),
)}


def format_kg(kg: float) -> str:
    """A weight as the player reads it: small fish need the second decimal."""
    return f"{kg:.2f} kg" if kg < 10 else f"{kg:,.1f} kg"


def length_px(cm: float, species: Species) -> int:
    """How long a fish of that size is drawn, in low pixels."""
    if species.minnow:
        return 4
    if cm > 100:            # the giants: drawn longer still, but not out of the scene
        return round(23 + (cm - 100) * 0.12)
    return max(6, round(3 + cm * 0.2))


# ----------------------------------------------------------------------
# The bait as the fish see it
# ----------------------------------------------------------------------

@dataclass
class Hook:
    """What the fish know of the bait; the game keeps it up to date."""
    x: float = 0.0
    y: float = 0.0
    alluring: bool = False         # in the water, baited, and not flying, fighting or being taken
    reeling: bool = False          # on a short pull: the predators chase it, the others keep off
    ignored: bool = False          # being pulled in at length: no fish cares
    stir: float = 0.0              # how much it has been moved of late, in small movements: what draws a predator
    twitch_age: float = 99.0       # seconds since the player last twitched it
    engaged: Optional["Fish"] = None   # the one fish dealing with it
    hold_extra: float = 0.0        # a Steady Hand (a meal's): a taken bait is held this share longer


# A fish's states
WANDER, APPROACH, INSPECT, NIBBLE, TAKE, HOOKED, FLEE = "wander", "approach", "inspect", "nibble", "take", "hooked", "flee"

NOTICE_RATE = 0.4                # a fish in reach of a still bait comes over at this rate a second, times the mood
TWITCH_LURES_S = 2.5             # a twitch moves the bait for this long, as the fish see it
STIR_DRAW = 0.12                 # a predator comes to a stirred bait at this rate, times NOTICE_RATE, its lure and the stir
STIR_REACH = 0.25                # and notices it this much farther off, times its lure, at a stir of 1 or more
PREDATOR_STILL = 0.15            # and to a still bait, of the rate the others have
CHASE_SPEED = 1.3                # chasing a reeled bait, of its fair swim
CHASE_REACH = 6.0                # it hits the bait from this near: a fish easing up to a moving point stays behind it
REEL_TAKE_STRETCH = 2.0          # a bait taken on a pull is held this much longer: the reel is to be let go first
SPOOK_S = 7.0                    # a scared fish keeps off baits this long
BORED_S = 5.0                    # one that wandered off from the bait this long
SHOAL_SPREAD = (14.0, 6.0)       # how far round its leader a fish of a shoal keeps (low px, across and up)
SHOAL_SCATTER_S = 2.5            # a shoal scatters this long when its leader is hooked or scared
STREAM_FROM = 0.5                # a current faster than this (low px/s) turns the fish that hold in it to face it
JUMP_S = 0.75                    # a leap clear of the water
JUMP_HEIGHT = 11.0
JUMP_CHANCE = 0.025              # a second, for a kind that leaps, near the surface
GRUB_TILT = 24.0                 # degrees a fish rooting in the bottom tips its head down


class Fish:
    """One fish of the pond (see the module)."""

    def __init__(self, species: Species, rng: random.Random, bottom: Bottom = POND_BOTTOM,
                 zones: Optional[Sequence[Tuple[float, float, str, float, float]]] = None, current: float = 0.0) -> None:
        self.species = species
        self.bottom = bottom
        self.zones = tuple(zones or species.zones)   # where it lives in this water (fishing_waters.Resident.zones)
        self.zone = rng.choice(self.zones)
        self.current = current       # how fast the water flows (to the right), low px a second
        lo, hi = species.cm
        self.cm = round(lo + (hi - lo) * rng.random() ** 1.6, 1)
        self.length = length_px(self.cm, species)
        self.x, self.y = self._point_in_zone(rng)
        self.vx = self.vy = 0.0
        self.facing = rng.choice((-1, 1))
        self.state = WANDER
        self.timer = rng.uniform(1, 5)
        self.target = self._point_in_zone(rng)
        self.side = 1                # which side of the bait it deals with it from
        self.spooked = 0.0
        self.bored = 0.0
        self.nibbles_left = 0
        self.take_window = species.take_window   # how long it holds on to the bait it has taken
        self.sub = ""                # within NIBBLE: "pause", "dart", "back"
        self.tail = rng.random() * 10
        self.tired = False           # rolls on its side once beaten
        self.angle = 0.0             # tilted while leaping, or head down rooting in the bottom
        self.above_water = False
        self.leader: Optional["Fish"] = None   # the fish its shoal follows (None: it goes its own way)
        self.leads = False           # leads a shoal
        self.offset = (rng.uniform(-1, 1) * SHOAL_SPREAD[0], rng.uniform(-1, 1) * SHOAL_SPREAD[1])
        self.moving = True           # between two of its stops (station, lurk, lie, grub, wriggle)
        self.still = False           # lying quite still: not even its tail moves (a flounder on the sand)
        if species.swim in ("station", "lurk", "lie", "grub", "wriggle"):   # these start at one of their stops
            self.moving, self.target = False, (self.x, self.y)
            self.still = species.swim == "lie"
        self.jump_t = -1.0           # into a leap, seconds (below 0: not leaping)
        self.jump_from = (0.0, 0.0, 1)
        self.puff_t = 0.0

    @property
    def kg(self) -> float:
        return self.species.kg(self.cm)

    # -- where it lives -------------------------------------------------

    def _point_in_zone(self, rng: random.Random) -> Tuple[float, float]:
        x0, x1, mode, d0, d1 = self.zone
        x = rng.uniform(x0, x1)
        if mode == "surface":
            y = WATER_Y + rng.uniform(d0, d1)
        else:
            y = self.bottom.y(x) - rng.uniform(d0, d1)
        return self.bottom.in_water(x, y, 2 if mode == "surface" else 1.5)

    @property
    def mouth(self) -> Tuple[float, float]:
        return self.x + self.facing * self.length / 2, self.y

    # -- moving ---------------------------------------------------------

    def steer(self, dt: float, tx: float, ty: float, speed: float, turn: float = 4.0) -> float:
        """Swim towards (tx, ty) at up to speed; returns the distance left."""
        dx, dy = tx - self.x, ty - self.y
        dist = math.hypot(dx, dy)
        if dist > 0.01:
            want = min(speed, dist * 3.0)
            dvx, dvy = dx / dist * want, dy / dist * want
        else:
            dvx = dvy = 0.0
        k = min(1.0, dt * turn)
        self.vx += (dvx - self.vx) * k
        self.vy += (dvy - self.vy) * k
        self.x, self.y = self.bottom.in_water(self.x + self.vx * dt, self.y + self.vy * dt, 1.5)
        if abs(self.vx) > 0.8:
            self.facing = 1 if self.vx > 0 else -1
        return math.hypot(tx - self.x, ty - self.y)

    def flee(self, hook: Optional[Hook], rng: random.Random, seconds: float = SPOOK_S,
             from_x: Optional[float] = None) -> None:
        if hook is not None and hook.engaged is self:
            hook.engaged = None
        self._end_jump()
        self.state = FLEE
        self.timer = rng.uniform(1.0, 1.6)
        self.spooked = max(self.spooked, seconds)
        self.angle, self.still, self.moving = 0.0, False, True
        if from_x is None:
            from_x = hook.x if hook is not None else None
        away = 1 if (from_x is None or self.x >= from_x) else -1
        self.target = self.bottom.in_water(self.x + away * rng.uniform(30, 60), self.y + rng.uniform(-8, 12))

    def leave(self, hook: Hook, rng: random.Random) -> None:
        """Loses interest in the bait and swims off."""
        if hook.engaged is self:
            hook.engaged = None
        self.state = WANDER
        self.bored = BORED_S * rng.uniform(0.7, 1.4)
        self.target = self._point_in_zone(rng)
        self.timer = rng.uniform(3, 7)
        self.moving = True

    # -- going about: each kind its own way (SWIMS) ----------------------

    @property
    def upstream(self) -> int:
        """The way it faces holding in the stream: into it, or as it is in still water."""
        return -1 if self.current > STREAM_FROM else 1 if self.current < -STREAM_FROM else self.facing

    def _near(self, rng: random.Random, reach: float) -> Tuple[float, float]:
        """A spot of its zone within reach along it, at the zone's depth there."""
        x0, x1 = self.zone[0], self.zone[1]
        x = min(max(self.x + rng.uniform(-reach, reach), x0), x1)
        depth = rng.uniform(self.zone[3], self.zone[4])
        if self.zone[2] == "bottom":
            return self.bottom.in_water(x, self.bottom.y(x) - depth, 1.5)
        return self.bottom.in_water(x, WATER_Y + depth, 2)

    def _wander(self, dt: float, rng: random.Random, events: List[tuple]) -> None:
        sp = self.species
        lead = self.leader
        if lead is not None:
            self._follow(dt, rng, lead)
            return
        swim = sp.swim
        self.timer -= dt
        self.still = False
        arrived = math.hypot(self.target[0] - self.x, self.target[1] - self.y) < 2
        if swim == "cruise" or self.leads:
            if self.timer <= 0 or arrived:
                self.target = self._point_in_zone(rng)
                self.timer = rng.uniform(4, 10) if self.leads else rng.uniform(3, 8)
            self.steer(dt, *self.target, sp.speed * (0.6 if self.leads else 0.4), turn=2.0)
        elif swim == "station":
            if self.moving:
                self.steer(dt, *self.target, sp.speed * 0.9, turn=5.0)
                if arrived or self.timer <= 0:
                    self.moving, self.timer = False, rng.uniform(4, 10)
            else:
                sway = math.sin(self.tail * 0.3) * 1.5
                self.steer(dt, self.target[0] + sway, self.target[1] + math.sin(self.tail * 0.13), sp.speed * 0.2)
                self.facing = self.upstream
                if self.timer <= 0:
                    self.target, self.moving, self.timer = self._near(rng, 60), True, 3.0
        elif swim == "lurk":
            if self.moving:
                self.steer(dt, *self.target, sp.speed * 0.9, turn=6.0)
                if arrived or self.timer <= 0:
                    self.moving, self.timer = False, rng.uniform(6, 14)
            else:
                self.steer(dt, *self.target, 1.0, turn=1.0)
                if self.timer <= 0:
                    self.target, self.moving, self.timer = self._point_in_zone(rng), True, 3.0
        elif swim in ("lie", "grub", "wriggle"):
            reach, speed, rest = {"lie": (24, 0.5, (5, 12)), "grub": (22, 0.3, (2, 5)),
                                  "wriggle": (50, 0.35, (2, 6))}[swim]
            if self.moving:
                self.angle = 0.0
                self.steer(dt, *self.target, sp.speed * speed, turn=3.0)
                if arrived or self.timer <= 0:
                    self.moving, self.timer = False, rng.uniform(*rest)
                    if swim == "lie":
                        events.append(("mud", self.x, self.y + 1))   # settles in a puff of sand
            else:
                self.vx *= max(0.0, 1 - dt * 4)
                self.vy *= max(0.0, 1 - dt * 4)
                self.x, self.y = self.bottom.in_water(self.x + self.vx * dt, self.y + self.vy * dt, 1.5)
                if swim == "lie":
                    self.still = True
                elif swim == "grub":
                    self.angle = -self.facing * GRUB_TILT
                    self.puff_t -= dt
                    if self.puff_t <= 0:
                        self.puff_t = rng.uniform(0.5, 1.1)
                        events.append(("mud", self.mouth[0], self.bottom.y(self.mouth[0]) - 1))
                if self.timer <= 0:
                    self.angle = 0.0
                    self.target, self.moving, self.timer = self._near(rng, reach), True, 6.0
        elif swim == "skim":
            if self.timer <= 0 or arrived:
                x = rng.uniform(self.zone[0], self.zone[1])
                self.target = self.bottom.in_water(x, WATER_Y + rng.uniform(self.zone[3], self.zone[4]), 2)
                self.timer = rng.uniform(1.5, 4)
            self.steer(dt, *self.target, sp.speed * 0.7, turn=4.0)
            if rng.random() < dt * 0.12:
                events.append(("rise", self.x))
        elif swim == "patrol":
            if self.timer <= 0 or arrived:
                x0, x1 = self.zone[0], self.zone[1]
                far = x1 if self.x < (x0 + x1) / 2 else x0          # the other end: long runs
                x = far + rng.uniform(-10, 10)
                self.target = self.bottom.in_water(x, self.bottom.y(x) - rng.uniform(self.zone[3], self.zone[4]), 1.5)
                self.timer = rng.uniform(10, 20)
            self.steer(dt, *self.target, sp.speed * 0.35, turn=1.2)
        if self.zone[2] == "bottom" and swim != "lie" and rng.random() < dt * 0.15:
            events.append(("bubble", self.mouth[0], self.y - 1))
        if self.zone[2] == "surface" and self.y < WATER_Y + 9 and rng.random() < dt * 0.04:
            events.append(("rise", self.x))
        if sp.leaps and self.y < WATER_Y + 16 and rng.random() < dt * JUMP_CHANCE:
            self._start_jump(events)

    def _follow(self, dt: float, rng: random.Random, lead: "Fish") -> None:
        """In a shoal: keep its place round the leader, scattering when the leader is hooked or scared."""
        if lead.state in (HOOKED, FLEE):
            self.flee(None, rng, SHOAL_SCATTER_S, from_x=lead.x)
            return
        if rng.random() < dt * 0.3:
            self.offset = (rng.uniform(-1, 1) * SHOAL_SPREAD[0], rng.uniform(-1, 1) * SHOAL_SPREAD[1])
        self.target = self.bottom.in_water(lead.x - lead.facing * 3 + self.offset[0], lead.y + self.offset[1], 2)
        self.steer(dt, *self.target, self.species.speed * 0.9, turn=5.0)
        if abs(lead.vx) > 0.8 and abs(self.vx) < 2:
            self.facing = lead.facing

    def _start_jump(self, events: List[tuple]) -> None:
        self.jump_t = 0.0
        self.jump_from = (self.x, self.y, self.facing)
        self.above_water = True
        events.append(("leap", self.x))

    def _end_jump(self) -> None:
        if self.jump_t >= 0:
            self.jump_t = -1.0
            self.above_water = False
            self.angle = 0.0
            self.y = WATER_Y + 4

    def _jump(self, dt: float, events: List[tuple]) -> None:
        """Clear of the water in an arc, head up and then down, and back in with a splash."""
        self.jump_t += dt
        k = min(1.0, self.jump_t / JUMP_S)
        x0, _, way = self.jump_from
        self.x = min(max(x0 + way * 20 * k, BANK_EDGE + 8), LOW_W - 6)
        self.y = WATER_Y + 3 - (JUMP_HEIGHT + 3) * math.sin(math.pi * k)
        self.angle = way * 40 * (1 - 2 * k)
        self.facing = way
        if k >= 1:
            self._end_jump()
            events.append(("leap", self.x))

    # -- what it does ---------------------------------------------------

    @property
    def predator(self) -> bool:
        return self.species.lure > 0

    def _notice_odds(self, hook: Hook) -> Tuple[float, float]:
        """How far off it notices the bait as it is now, and how keen it is: 0 and it will not come."""
        lure = self.species.lure
        if not self.predator:
            return self.species.sense, 0.0 if hook.twitch_age < TWITCH_LURES_S or hook.reeling else 1.0
        keen = max(PREDATOR_STILL, STIR_DRAW * lure * hook.stir)
        return self.species.sense * (1.0 + STIR_REACH * lure * min(1.0, hook.stir)), keen

    def _notices(self, hook: Hook, dt: float, mood: float, rng: random.Random) -> bool:
        if self.spooked > 0 or self.bored > 0 or not hook.alluring or hook.engaged is not None:
            return False
        reach, keen = self._notice_odds(hook)
        if math.hypot(hook.x - self.x, hook.y - self.y) > reach:
            return False
        return rng.random() < NOTICE_RATE * mood * keen * dt

    def update(self, dt: float, hook: Hook, rng: random.Random, mood: float = 1.0) -> List[tuple]:
        """Live for dt seconds; returns what happened: ("nibble", fish), ("take", fish),
        ("stolen", fish), ("bubble", x, y), ("rise", x)."""
        events: List[tuple] = []
        sp = self.species
        self.spooked = max(0.0, self.spooked - dt)
        self.bored = max(0.0, self.bored - dt)
        if not self.still:
            self.tail += dt * (4 + math.hypot(self.vx, self.vy) * 0.6) * sp.tail_rate
        hx, hy = hook.x, hook.y
        if self.jump_t >= 0:
            self._jump(dt, events)
            return events
        if self.state != WANDER and (self.angle or self.still):
            self.angle, self.still = 0.0, False

        if self.state == WANDER:
            self._wander(dt, rng, events)
            if self.state == WANDER and self._notices(hook, dt, mood, rng):
                self.still, self.angle, self.moving = False, 0.0, True
                self.state = APPROACH
                hook.engaged = self
                self.side = 1 if self.x >= hx else -1

        elif self.state in (APPROACH, INSPECT, NIBBLE) and hook.ignored:
            self.leave(hook, rng)

        elif self.state == APPROACH:
            if not hook.alluring or (hook.reeling and not self.predator):
                self.flee(hook, rng, 3.0)
            elif not self.predator and hook.twitch_age < dt * 1.01:
                self.leave(hook, rng)       # it wanted a calm bait
            elif hook.reeling:              # the chase: it hits it as it catches up
                if self.steer(dt, hx + self.side * (self.length / 2), hy, sp.speed * CHASE_SPEED, turn=6) < CHASE_REACH:
                    self._take(hook, events)
            else:
                d = self.steer(dt, hx + self.side * (self.length / 2 + 4), hy + 1, sp.speed * 0.55)
                if d < 2.0:
                    self.state = INSPECT
                    self.timer = rng.uniform(0.7, 2.0) * sp.caution
                    self.facing = -self.side

        elif self.state == INSPECT:
            if self.predator and hook.alluring and (hook.reeling or hook.twitch_age < dt * 1.01):
                self._take(hook, events)    # it was making up its mind, and the bait moves
            elif hook.reeling or not hook.alluring:
                self.flee(hook, rng, 4.0)
            else:
                sway = math.sin(self.tail * 0.35) * 2
                self.steer(dt, hx + self.side * (self.length / 2 + 4 + sway), hy + 1 + math.sin(self.tail * 0.2), sp.speed * 0.3)
                self.facing = -self.side
                self.timer -= dt
                if self.timer <= 0:
                    lo, hi = sp.nibbles
                    if hi <= 0:
                        self._take(hook, events)
                    else:
                        self.state = NIBBLE
                        self.nibbles_left = rng.randint(lo, hi)
                        self.sub, self.timer = "pause", rng.uniform(0.2, 0.6)

        elif self.state == NIBBLE:
            if hook.reeling or not hook.alluring:
                self.flee(hook, rng, 4.0)
            else:
                self.facing = -self.side
                back = (hx + self.side * (self.length / 2 + 3), hy + 1)
                touch = (hx + self.side * (self.length / 2 - 0.5), hy)
                self.timer -= dt
                if self.sub == "pause":
                    self.steer(dt, *back, sp.speed * 0.35)
                    self.facing = -self.side
                    if self.timer <= 0:
                        self.sub, self.timer = "dart", 0.12
                elif self.sub == "dart":
                    self.steer(dt, *touch, sp.speed * 1.6, turn=12)
                    self.facing = -self.side
                    if self.timer <= 0:
                        events.append(("nibble", self))
                        self.nibbles_left -= 1
                        self.sub, self.timer = "back", 0.25
                elif self.sub == "back":
                    self.steer(dt, *back, sp.speed * 0.8, turn=8)
                    self.facing = -self.side
                    if self.timer <= 0:
                        if self.nibbles_left > 0:
                            self.sub, self.timer = "pause", rng.uniform(0.35, 1.1) * sp.caution
                        elif not sp.minnow and rng.random() < min(1.0, sp.take_chance * mood ** 0.5):
                            self._take(hook, events)
                        else:
                            self.leave(hook, rng)

        elif self.state == TAKE:
            # Off with the bait, away and down; the hook goes with its mouth
            self.timer -= dt
            away_x = self.x + self.side * 30
            self.steer(dt, away_x, self.y + 10, sp.speed * 0.75, turn=6)
            self.facing = self.side
            if self.timer <= 0:
                events.append(("stolen", self))
                self.flee(hook, rng)

        elif self.state == FLEE:
            self.timer -= dt
            self.steer(dt, *self.target, sp.speed * 1.5, turn=6)
            if self.timer <= 0:
                self.state = WANDER
                self.target = self._point_in_zone(rng)
                self.timer = rng.uniform(3, 7)
                self.moving = True

        # HOOKED: moved by the fight
        return events

    def _take(self, hook: Hook, events: List[tuple]) -> None:
        self.state = TAKE
        self.take_window = self.species.take_window * (REEL_TAKE_STRETCH if hook.reeling else 1.0)
        # A steady hand has longer to strike, but the strike is still graded on the fish's own
        # window: the extra time only ever makes a late strike, never an easier perfect one
        self.timer = self.take_window * (1.0 + hook.hold_extra)
        self.side = 1 if self.x >= hook.x else -1
        events.append(("take", self))


# ----------------------------------------------------------------------
# The pond: who lives in it, and how hungry they are
# ----------------------------------------------------------------------

# How keen the fish are to bite, for all kinds, by the hour; each kind has its own ``Species.hours`` on top
MOOD_DAY = 0.5
MOOD_NOON = 0.2                  # bright noon: way calmer
MOOD_DAWN = 0.75
MOOD_BEST_MORNING = 1.0          # the best hour of the morning
BEST_MORNING = (6.0, 7.5)
MOOD_DUSK = 0.75
MOOD_NIGHT = 0.5
RAIN_MOOD = 2.0                  # rain on the water brings an ordinary day up to the best morning hour
STORM_MOOD = 2.4
MOOD_MAX = 1.4


def time_of_day(hour: float) -> int:
    """Which of a ``Species.hours`` it is, by the sun hour."""
    if 5.0 <= hour < 8.5:
        return 0
    if hour < 5.0 or hour > 21.0:
        return 3
    return 2 if hour >= 17.5 else 1


def bite_mood(hour: float, season: int, rain: float, storm: float, snow: float, clouds: float) -> Tuple[float, str]:
    """How keen the fish are to bite (1 as at the best morning hour) and a line saying why, by the sun
    hour, the season (0 Spring .. 3 Winter) and the weather."""
    mood, why = MOOD_DAY, "A quiet day by the water."
    time = time_of_day(hour)
    if time == 0 and BEST_MORNING[0] <= hour < BEST_MORNING[1]:
        mood, why = MOOD_BEST_MORNING, "Early morning: the fish are feeding hard."
    elif time == 0:
        mood, why = MOOD_DAWN, "Dawn: the fish are feeding."
    elif time == 2:
        mood, why = MOOD_DUSK, "Dusk: the fish are feeding, the pike among them."
    elif time == 3:
        mood, why = MOOD_NIGHT, "Night: the eels and the big pike are about."
    elif 11.0 <= hour <= 15.0 and clouds < 0.4 and rain < 0.1:
        mood, why = MOOD_NOON, "Bright noon: the fish keep to the deep."
    if storm > 0.2:
        mood, why = mood * STORM_MOOD, "A storm is coming: the fish bite boldly."
    elif rain > 0.15:
        mood, why = mood * RAIN_MOOD, "Rain on the water: the fish are bold."
    if season == 3:
        mood *= 0.7
        why = "Winter: the fish are slow and sluggish." if mood < 1.0 else why
    elif season == 1 and time != 3:
        mood *= 1.1
    return min(MOOD_MAX, mood), why


class Pond:
    """The fish of one session: who lives in the place's water (``fishing_waters``) and is about at
    that season, hour and weather, and how keen they are."""

    def __init__(self, rng: random.Random, hour: float = 12.0, season: int = 0, rain: float = 0.0,
                 storm: float = 0.0, snow: float = 0.0, clouds: float = 0.0, bottom: Bottom = POND_BOTTOM,
                 place: str = "river", fog: float = 0.0, wind: float = 0.0, current: float = 0.0) -> None:
        self.rng = rng
        self.bottom = bottom
        self.current = current
        self.night = hour < 5.0 or hour > 21.0
        self.time = time_of_day(hour)
        self.mood, self.lore = bite_mood(hour, season, rain, storm, snow, clouds)
        self.water = water_of(place)
        self.flags = weather_flags(hour, rain, storm, clouds, fog, wind)
        self.fish: List[Fish] = []
        for res, n in stock(self.water, rng, season, self.time, self.flags):
            self._add_group(res, n)
        self.news = news(self.water, {f.species.key for f in self.fish})
        self._respawn: List[Tuple[float, Resident]] = []

    def _add_group(self, res: Resident, n: int) -> List[Fish]:
        """n fish of a resident, a shoal following the first if it comes in shoals."""
        group = [Fish(SPECIES[res.key], self.rng, self.bottom, res.zones, self.current) for _ in range(n)]
        if res.shoal and n > 1:
            group[0].leads = True
            for fish in group[1:]:
                fish.leader = group[0]
                fish.x, fish.y = self.bottom.in_water(group[0].x + fish.offset[0], group[0].y + fish.offset[1])
        self.fish.extend(group)
        return group

    def update(self, dt: float, hook: Hook) -> List[tuple]:
        events: List[tuple] = []
        for fish in self.fish:
            if fish.state != HOOKED:
                events.extend(fish.update(dt, hook, self.rng, self.mood * fish.species.hours[self.time]))
        for i in range(len(self._respawn) - 1, -1, -1):
            left, res = self._respawn[i]
            left -= dt
            if left <= 0:
                del self._respawn[i]
                fish = self._add_group(res, 1)[0]
                if res.shoal:   # joins what is left of its shoal
                    lead = next((f for f in self.fish if f.leads and f.species.key == res.key), None)
                    if lead is not None:
                        fish.leader = lead
            else:
                self._respawn[i] = (left, res)
        return events

    def remove(self, fish: Fish, respawn_s: float = 15.0) -> None:
        """Take a fish out (caught, or gone off with a hook); another of its kind swims in later,
        unless it was a rare one (``Resident.special``). Its shoal follows another leader."""
        if fish in self.fish:
            self.fish.remove(fish)
        followers = [f for f in self.fish if f.leader is fish]
        if followers:
            followers[0].leader, followers[0].leads = None, True
            for f in followers[1:]:
                f.leader = followers[0]
        fish.leader, fish.leads = None, False
        res = self.water.resident(fish.species.key)
        if res is None:
            res = Resident(fish.species.key, 1.0, fish.zones)
        if not res.special:
            self._respawn.append((respawn_s, res))

    def scare(self, x: float, y: float, radius: float, seconds: float, hook: Optional[Hook] = None) -> None:
        for fish in self.fish:
            if fish.state != HOOKED and math.hypot(fish.x - x, fish.y - y) < radius:
                fish.flee(hook, self.rng, seconds)
