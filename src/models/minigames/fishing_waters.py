"""Which fish live where, and when: each fishing place's water and who is about in it.

Every place a fishing spot can be (``fishing_scene.scene_kinds()``) has a ``Water``: the kinds
living there (``Resident``), each with where in that water it keeps (``zones``, in the scene's
low pixels as ``Species.zones``), how many are about at the best of times (``count``), and what
that is multiplied by in each season, at each time of day (dawn, day, dusk, night, as
``fishing_pond.time_of_day``) and in the weather (``weather``: factors for the flags of
``weather_flags``). So the fish met depend on the place, the season, the hour and the weather,
not only how keen they are to bite (``Species.hours`` and ``bite_mood`` are that, on top).

A ``special`` kind is rare: its ``count`` is the chance (times the factors) that it is there at
all, one of it, and once caught it is gone for the session. A kind with a ``shoal`` comes in
shoals: its ``count`` is how many shoals, each of so many fish swimming together after its
leader. When more would be about than ``MAX_FISH`` (not counting minnows, at most
``MAX_MINNOWS``), every kind is thinned alike, and any still over are left out, the commonest first. A resident's ``news`` is said at the session's start when it is there,
and its ``note`` is what the guild's records say of it there.

No pygame here, and nothing of the fish themselves: kinds are named by their key in
``fishing_pond.SPECIES``.
"""

import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

Zone = Tuple[float, float, str, float, float]

MAX_FISH = 12                    # fish in the water at a time, not counting minnows
MAX_MINNOWS = 2
MAX_SPECIAL_CHANCE = 0.9         # never quite sure

# The weather flags a resident's factors may name
RAIN, STORM, BRIGHT, OVERCAST, FOG, ROUGH = "rain", "storm", "bright", "overcast", "fog", "rough"
SEASONS = ("Spring", "Summer", "Autumn", "Winter")
TIMES = ("dawn", "day", "dusk", "night")


@dataclass(frozen=True)
class Resident:
    key: str                                     # the kind, a key of fishing_pond.SPECIES
    count: float                                 # how many (shoals, for a shoal; the chance, for a special)
    zones: Tuple[Zone, ...]                      # where in this water: x0, x1, "surface"/"bottom", d0, d1
    seasons: Tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0)
    times: Tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0)
    weather: Tuple[Tuple[str, float], ...] = ()  # (flag, factor) while the flag holds
    shoal: Optional[Tuple[int, int]] = None      # comes in shoals of so many
    special: bool = False
    news: str = ""                               # said at the start when it is about
    note: str = ""                               # what the records say of it here

    def expected(self, season: int, time: int, flags: Sequence[str]) -> float:
        """How many (or the chance of a special) for that season, time of day and weather."""
        k = self.count * self.seasons[season] * self.times[time]
        for flag, factor in self.weather:
            if flag in flags:
                k *= factor
        return k


@dataclass(frozen=True)
class Water:
    place: str                                   # the scene kind
    name: str                                    # as the player reads it
    residents: Tuple[Resident, ...]

    def resident(self, key: str) -> Optional[Resident]:
        return next((r for r in self.residents if r.key == key), None)

    @property
    def kinds(self) -> Tuple[str, ...]:
        return tuple(r.key for r in self.residents)


def weather_flags(hour: float, rain: float = 0.0, storm: float = 0.0, clouds: float = 0.0, fog: float = 0.0,
                  wind: float = 0.0) -> Tuple[str, ...]:
    """Which of the weather flags hold, by the sun hour and the weather (each 0 to 1)."""
    flags = []
    if storm > 0.2:
        flags.append(STORM)
    if rain > 0.15:
        flags.append(RAIN)
    if 11.0 <= hour <= 15.0 and clouds < 0.4 and rain < 0.1:
        flags.append(BRIGHT)
    if clouds >= 0.6 and rain <= 0.15:
        flags.append(OVERCAST)
    if fog > 0.3:
        flags.append(FOG)
    if abs(wind) > 0.5 or storm > 0.2:
        flags.append(ROUGH)
    return tuple(flags)


def _how_many(expected: float, rng: random.Random) -> int:
    whole = int(expected)
    return whole + (1 if rng.random() < expected - whole else 0)


def stock(water: "Water", rng: random.Random, season: int, time: int, flags: Sequence[str]) -> List[Tuple[Resident, int]]:
    """Who is in the water this session: (resident, how many) for each group, a shoal being one group
    of its size, a lone fish a group of one. At most MAX_FISH fish and MAX_MINNOWS minnows."""
    groups: List[Tuple[Resident, int]] = []
    # A crowded hour thins every kind alike, so each keeps its share of the water
    crowd = sum(res.expected(season, time, flags) * (sum(res.shoal) / 2 if res.shoal else 1)
                for res in water.residents if not res.special and res.key != "minnow")
    thin = min(1.0, MAX_FISH / crowd) if crowd > 0 else 1.0
    for res in water.residents:
        expected = res.expected(season, time, flags)
        if not res.special and res.key != "minnow":
            expected *= thin
        if res.special:
            if rng.random() < min(MAX_SPECIAL_CHANCE, expected):
                groups.append((res, 1))
            continue
        n = _how_many(expected, rng)
        if res.shoal:
            groups.extend((res, rng.randint(*res.shoal)) for _ in range(n))
        else:
            groups.extend((res, 1) for _ in range(n))
    # Too many: the specials stay, then the rarer kinds, the commonest are thinned out
    minnows, left = [], MAX_MINNOWS
    for res, n in groups:
        if res.key == "minnow" and left > 0:
            minnows.append((res, min(n, left)))
            left -= min(n, left)
    others = [g for g in groups if g[0].key != "minnow"]
    commonness = {res.key: res.expected(season, time, flags) * (res.shoal[1] if res.shoal else 1)
                  for res in water.residents}
    rng.shuffle(others)
    others.sort(key=lambda g: (not g[0].special, commonness[g[0].key]))
    kept, total = [], 0
    for res, n in others:
        if total + n <= MAX_FISH:
            kept.append((res, n))
            total += n
    return kept + minnows


def news(water: "Water", present: Sequence[str]) -> str:
    """What is said of the water at the start: the first resident about that has news."""
    for res in water.residents:
        if res.news and res.key in present:
            return res.news
    return ""


# ----------------------------------------------------------------------
# The waters
# ----------------------------------------------------------------------

# The Wide River: the pond, a slow, weedy lowland river (fishing_pond.POND_BOTTOM: the shelf under the
# bank, the drop-off from 90, the deep hollow 130 to 240, the reedy shallows beyond)
WIDE_RIVER = Water("river", "Wide River", (
    Resident("golden_carp", 0.06, ((148, 230, "bottom", 2, 10),), seasons=(0.8, 1.3, 1.0, 0.3),
             times=(1.0, 0.7, 1.0, 1.2), special=True,
             note="Seldom seen among the carp of the hollow; nobody knows what brings it out."),
    Resident("roach", 3.0, ((82, 199, "surface", 4, 26),), seasons=(1.0, 1.0, 1.0, 0.6), times=(1.0, 1.0, 1.0, 0.3),
             note="Always about by day, all the year round."),
    Resident("rudd", 2.0, ((174, 304, "surface", 2, 16),), seasons=(0.8, 1.2, 0.8, 0.3), times=(1.0, 1.0, 1.0, 0.2),
             weather=((BRIGHT, 1.3),), note="Basks under the surface by the reeds, most on bright summer days."),
    Resident("perch", 1.5, ((90, 136, "surface", 6, 40), (256, 318, "surface", 4, 24)),
             seasons=(1.0, 1.0, 1.0, 0.7), times=(1.0, 1.0, 1.0, 0.1), weather=((OVERCAST, 1.4),),
             note="By the drop-off and the reeds by day, keenest under cloud."),
    Resident("bream", 1.5, ((128, 246, "bottom", 2, 12),), seasons=(0.8, 1.0, 1.0, 0.5),
             times=(0.8, 0.4, 1.2, 1.3), weather=((OVERCAST, 1.3), (RAIN, 1.3)),
             note="Grubs in the deep at dusk and by night, in dull weather by day too."),
    Resident("tench", 1.5, ((224, 310, "bottom", 1, 6),), seasons=(0.6, 1.3, 0.5, 0.0),
             times=(1.6, 0.4, 1.0, 0.6), weather=((BRIGHT, 0.4),),
             note="In the weedy shallows in the warm months, at dawn above all. Never in winter."),
    Resident("carp", 1.2, ((148, 230, "bottom", 2, 10),), seasons=(0.7, 1.4, 0.9, 0.2),
             times=(1.0, 0.6, 1.0, 1.2), note="In the hollow, most in summer, from dusk on."),
    Resident("pike", 0.9, ((252, 318, "surface", 6, 26), (108, 136, "surface", 10, 36)),
             seasons=(1.0, 0.8, 1.2, 1.2), times=(1.0, 0.6, 1.0, 1.0), weather=((OVERCAST, 1.3),),
             note="Waits in the weeds; keenest in the cold half of the year."),
    Resident("eel", 1.3, ((94, 256, "bottom", 1, 5),), seasons=(0.8, 1.2, 1.0, 0.0),
             times=(0.0, 0.0, 0.3, 1.0), weather=((RAIN, 1.5),),
             note="Comes out of the mud at night, most on wet nights. Asleep in winter."),
    Resident("minnow", 2.0, ((84, 234, "surface", 2, 18),), times=(1.0, 1.0, 1.0, 0.4), shoal=(2, 3)),
))

# The River Fork: flowing water over gravel (fishing_pond.FORK_BOTTOM: the near shelf, a deep channel
# 110 to 160, the gravel bar 160 to 214, the second channel to 266, the far slope with the sunken log)
RIVER_FORK = Water("fork", "River Fork", (
    Resident("salmon", 0.16, ((120, 262, "surface", 10, 40),), seasons=(0.1, 0.1, 1.0, 0.3),
             times=(1.3, 0.8, 1.3, 0.5), weather=((RAIN, 2.5), (STORM, 1.5)), special=True,
             news="The salmon are running up the river!",
             note="Runs up the river in autumn, most after rain; leaps as it fights."),
    Resident("dace", 1.0, ((110, 262, "surface", 4, 22),), seasons=(1.0, 1.0, 1.0, 0.6),
             times=(1.2, 1.0, 1.2, 0.3), shoal=(3, 4), note="Quick little shoals in the stream, all the year."),
    Resident("chub", 1.6, ((90, 130, "surface", 6, 24), (250, 310, "surface", 4, 20)),
             seasons=(1.0, 1.0, 1.0, 0.8), times=(1.2, 0.7, 1.3, 0.8),
             note="Holds against the current by the banks; wary, and takes a moving bait too."),
    Resident("gudgeon", 0.8, ((160, 214, "bottom", 1, 4),), seasons=(1.0, 1.0, 1.0, 0.4),
             times=(1.0, 1.0, 1.0, 0.3), shoal=(2, 3), note="Grubs on the gravel bar in little groups."),
    Resident("barbel", 1.2, ((112, 160, "bottom", 1, 5), (214, 266, "bottom", 1, 5)),
             seasons=(0.7, 1.2, 1.0, 0.2), times=(1.0, 0.4, 1.3, 1.3), weather=((RAIN, 1.6),),
             news="", note="Roots in the channels' gravel, from dusk on and in the coloured water after rain."),
    Resident("perch", 0.8, ((150, 180, "surface", 10, 40), (205, 230, "surface", 10, 40)),
             seasons=(1.0, 1.0, 1.0, 0.7), times=(1.0, 1.0, 1.0, 0.1),
             note="Waits at the edges of the gravel bar by day."),
    Resident("pike", 0.5, ((84, 112, "surface", 4, 18),), seasons=(1.0, 0.8, 1.2, 1.2), times=(1.0, 0.5, 1.0, 1.0),
             note="Only in the slack by the near bank: the stream is too strong for it."),
    Resident("eel", 1.8, ((112, 262, "bottom", 1, 5),), seasons=(0.8, 1.2, 1.3, 0.0),
             times=(0.0, 0.0, 0.3, 1.0), weather=((RAIN, 1.6),),
             note="Many at night, the eel trap's reason; most on wet autumn nights."),
    Resident("minnow", 1.0, ((84, 200, "surface", 2, 14),), times=(1.0, 1.0, 1.0, 0.3), shoal=(2, 2)),
))

# The Birch Wood Bend: a shaded pool (fishing_pond.WOOD_BOTTOM: the point bar sloping from the bank,
# the deep pool 220 to 290 under the undercut far bank, the roots beyond)
BIRCH_WOOD_BEND = Water("wood", "Birch Wood Bend", (
    Resident("wels", 0.12, ((210, 288, "bottom", 1, 6),), seasons=(0.2, 1.0, 0.4, 0.0),
             times=(0.0, 0.0, 0.5, 1.0), weather=((STORM, 3.0), (RAIN, 1.5)), special=True,
             news="Something big stirs in the pool tonight...",
             note="The giant of the pool, out on summer nights, above all when it thunders."),
    Resident("trout", 2.2, ((96, 220, "surface", 6, 24),), seasons=(1.1, 0.7, 1.1, 0.5),
             times=(1.4, 0.6, 1.4, 0.4), weather=((OVERCAST, 1.4), (RAIN, 1.3), (BRIGHT, 0.5)),
             note="Holds in the cool stream over the sand at dawn and dusk, in dull weather."),
    Resident("chub", 1.4, ((240, 300, "surface", 4, 20),), seasons=(1.0, 1.0, 1.0, 0.8),
             times=(1.2, 0.8, 1.3, 0.8), note="Lies under the roots of the far bank."),
    Resident("roach", 0.8, ((110, 260, "surface", 4, 22),), seasons=(1.0, 1.0, 1.0, 0.6),
             times=(1.0, 1.0, 1.0, 0.3), shoal=(2, 3), note="A few small shoals in the pool."),
    Resident("perch", 1.3, ((140, 270, "surface", 8, 40),), seasons=(1.0, 1.0, 1.0, 0.7), times=(1.0, 1.0, 1.0, 0.1),
             note="Striped hunters of the pool by day."),
    Resident("pike", 0.8, ((210, 288, "surface", 10, 40),), seasons=(1.0, 0.8, 1.2, 1.2),
             times=(1.0, 0.5, 1.1, 1.0), note="Lurks in the deep pool's shade."),
    Resident("eel", 1.2, ((236, 300, "bottom", 1, 5),), seasons=(0.8, 1.2, 1.0, 0.0),
             times=(0.0, 0.0, 0.3, 1.0), weather=((RAIN, 1.5),), note="Among the roots at night."),
    Resident("minnow", 1.5, ((84, 200, "surface", 2, 12),), times=(1.0, 1.0, 1.0, 0.3), shoal=(2, 2)),
))

# The Harbor Pier: the sea off the harbour from a boat (fishing_pond.COAST_BOTTOM: sand under the boat,
# sloping to the deep 140 to 250, the reef of boulders rising beyond 260)
HARBOR_PIER = Water("coast", "Harbor Pier", (
    Resident("sturgeon", 0.08, ((150, 250, "bottom", 1, 5),), seasons=(1.0, 0.5, 0.2, 0.0), special=True,
             news="The fishermen say a sturgeon has come in from the sea.",
             note="Comes in from the sea in spring, on its way to the rivers. Very rare."),
    Resident("herring", 0.9, ((100, 250, "surface", 10, 40),), seasons=(1.2, 0.3, 1.2, 0.4),
             times=(1.2, 0.6, 1.2, 0.7), shoal=(5, 6), news="The herring are running!",
             note="Comes in great shoals in spring and autumn, at dawn and dusk most."),
    Resident("mackerel", 0.8, ((120, 300, "surface", 3, 18),), seasons=(0.0, 1.2, 0.5, 0.0),
             times=(1.2, 1.0, 1.2, 0.2), weather=((BRIGHT, 1.2),), shoal=(3, 4),
             news="Mackerel are chasing sprats near the surface.",
             note="Fast summer shoals near the surface; they hit a moving bait."),
    Resident("garfish", 1.4, ((110, 300, "surface", 2, 8),), seasons=(1.4, 0.6, 0.2, 0.0), times=(1.0, 1.0, 1.0, 0.1),
             news="", note="Skims the surface in spring, when it comes in to spawn; leaps when hooked."),
    Resident("flounder", 2.2, ((86, 250, "bottom", 0.5, 1.5),), seasons=(1.0, 1.0, 1.0, 0.6),
             times=(1.0, 0.8, 1.0, 1.2), note="Lies flat on the sand all the year round."),
    Resident("cod", 1.6, ((140, 252, "bottom", 2, 10),), seasons=(0.8, 0.2, 1.0, 1.4),
             times=(1.0, 0.8, 1.0, 1.0), weather=((ROUGH, 1.5),),
             note="Comes close in when the water is cold and the sea rough."),
    Resident("eel", 0.8, ((262, 300, "bottom", 1, 4),), seasons=(0.8, 1.2, 1.0, 0.0),
             times=(0.0, 0.0, 0.3, 1.0), note="Among the reef's boulders at night."),
))

WATERS: Dict[str, Water] = {w.place: w for w in (WIDE_RIVER, RIVER_FORK, BIRCH_WOOD_BEND, HARBOR_PIER)}


def water_of(place: str) -> Water:
    """The water of a place (the Wide River for one it does not know)."""
    return WATERS.get(place, WIDE_RIVER)


def describe(res: Resident) -> str:
    """When a resident is about, in words, from its seasons and times: "Spring, Autumn; dawn, dusk"."""
    seasons = [name for name, k in zip(SEASONS, res.seasons) if k >= 0.75]
    times = [name for name, k in zip(TIMES, res.times) if k >= 0.75]
    parts = ["all the year" if len(seasons) == 4 else ", ".join(seasons) or "seldom",
             "at any hour" if len(times) == 4 else ", ".join(times) or "seldom"]
    return "; ".join(parts)
