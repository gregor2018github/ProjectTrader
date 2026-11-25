# The player's chicken farm — plan

Branch `feature/chicken-farm`. The player buys land west of town, fences pens, builds coops,
troughs and a water source, buys hens and roosters at the farmer, cares for them by hand (or
hires a herder), collects and sells eggs, and grows the flock by breeding.

## Where things live

| Layer | Where | What |
|---|---|---|
| Rules (no pygame) | `src/sim/farm/` | the farm as a business actor: land, structures, pens, flock, traits, troughs, eggs, herder, its books; deterministic, saved as one block |
| Numbers | `assets/data/chicken_farm.json` | every balance value (prices, capacities, rates, foods, neglect stages); loaded and checked by `src/sim/farm/config.py` |
| Headless | `python -m src.sim.farm.run` | a player farm over years under strategies (well fed, cheap feed, neglect, overcrowded, breeding), eggs sold into the real `Simulation`'s market |
| Game glue | `src/models/player_farm*.py`, `src/ui/...` | drawing the land, fences, buildings, troughs and chickens; menus; the farmer selling birds |

The sim package must not import pygame or `src.models` (`tests/sim/test_no_pygame.py`), so the
chickens' look vocabulary (heads, tails, colours and their odds) is copied into the data file and a
test checks it against `chicken_look.py`.

## Edric's pen stays as it is

The existing pen (`models/chickens.py`, `chicken_troughs.py`, `chicken_eggs.py`, `PenKeeper`) is
not touched. The player's farm is new code beside it; it reuses the drawing (`Chicken`,
`chicken_look`) through an adapter, never the pen's state. (The task calls the keeper's master
"Cedric"; in the code the keeper himself is Edric, `commons_edric`.)

## Phases

1. **Sim model** — config, traits and inheritance, birds (age, health, satiety, thirst, mood),
   troughs holding water or one food, feeding and nutrition, laying by season and age, eggs with
   spoilage and brooding/hatching, neglect stages, overcrowding, ageing and death.
2. **Land** — a grid of plots (4×4 tiles) west of town; buy only next to owned land, each dearer.
3. **Building** — fence segments on tile edges, gates; a pen is an enclosure of owned tiles with at
   least one gate; coops (small 8, medium 25, large 50), troughs, water barrel/well; coin + Wood;
   construction time; placement rules.
4. **Chickens** — buy hens/roosters at the farmer into a carried crate; release only inside an own
   pen; catch and sell back.
5. **Care** — fetch water at the source, fill troughs with water or a food from the stock, collect
   eggs into the depot as Eggs (12 to a unit, loose ones kept in the farm's basket).
6. **Herder** — hired for a daily wage: fills troughs from the farm's feed bin and water, collects
   and sells eggs; unpaid, he leaves.
7. **Save/load** — one `"chicken_farm"` block, everything above including constructions in
   progress, eggs with their ages and hatch timers, and the herder.

Then a balance pass with the headless runner, results in `docs/chicken_farm.md`.

## Open risks

- **Dynamic obstacles.** The map's `NavGrid` is built once. Fences built in play must block the
  player (`check_scenery_collision`) and NPCs must not walk through them: the land grid is kept
  out of NPC routing from the start (it is empty grass, no door lies in it).
- **Non-rectangular pens.** `Chicken` wanders in a rectangle; pens of any shape need a zone that
  can say whether a point is inside.
- **Economics.** One unit of Eggs is 12 eggs at about 1 coin; Wheat 1 coin. The feed per hen must
  be cheap enough per egg that a farm pays (see the balance doc).
- **Visuals.** Construction, a well/barrel, plot borders and food troughs other than grain have no
  sprites: placeholders drawn in code, listed for the artist.
- **Eggs in the depot do not spoil.** Spoilage applies to eggs on the farm (nest and basket); once
  packed into a unit of Eggs they keep, as the depot has no per-lot ageing.
