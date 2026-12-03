# Documentation

What each document in `docs/` is for. Design documents describe a system as it is built and say
where the code lives. Planning documents say what comes next. The repository's
[`CLAUDE.md`](../CLAUDE.md) is the detailed architecture reference: every system, its classes,
constants and tests.

## Planning

| Document | What it holds |
|---|---|
| [roadmap.md](roadmap.md) | The long-term direction: the vision, decisions taken, design pillars, the projects P0–P9 with their status, the suggested order, open questions and known loose ends. |
| [TODO.md](TODO.md) | Open tasks, by area and priority. Finished tasks are removed; git history keeps them. |
| [buildings.md](buildings.md) | The buildings the town still lacks (taverns, public buildings, a building per workshop type): reasons, looks and places. |
| [ideas.md](ideas.md) | Ideas not yet planned or scheduled. Ideas that get built are removed. |

## The economy

| Document | What it holds |
|---|---|
| [sim_core.md](sim_core.md) | The headless simulation package `src/sim/`: its rules, structure, tick order, how to add a system, saving, the headless runner and the data files. |
| [pricing.md](pricing.md) | How a good's price is made, step by step, and where each part lives in the code. Read this before touching prices. |
| [p1_living_market.md](p1_living_market.md) | The design record of the living market (P1): households, workshops, the outside world, the 30 goods, health metrics, and what changed while it was built and after the first playtest. |

## Systems

| Document | What it holds |
|---|---|
| [council.md](council.md) | The town council: offices, elections, favour, purses, feuds, how it fits the roadmap, and its balance table. |
| [chicken_farm.md](chicken_farm.md) | The player's chicken farm: where the code lives, land, building, birds, feeding, happiness, eggs, the herder, the balance and the placeholders still to draw. |
| [interiors.md](interiors.md) | Going into buildings: the look, the engine, the asset pipeline and the Farmhouse, the first interior. |
| [interior_grey_griffin.md](interior_grey_griffin.md) | The Grey Griffin Inn: what it adds to the interiors (several floors, inner doors and locks, opening hours, the innkeeper). |
| [interior_church.md](interior_church.md) | The church: stained glass and the sun, the nave's layout, the church year, its pieces of furniture and its priest. |

## Engineering

| Document | What it holds |
|---|---|
| [testing.md](testing.md) | How each layer of the code is tested, the rules of thumb, known seams and the next areas to cover. |
| [timing_overview.md](timing_overview.md) | When everything is computed (every frame, the time gate, the simulation's ticks, hourly and daily work) and where the frame time goes. |

## Screenshots

`screenshots/` holds the pictures used by the main README. The game screenshots are retaken with
`python build_tools/Screenshots/take_screenshots.py`; the build-tool screenshots were taken by hand.
