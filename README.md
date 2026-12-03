# Merchant's Rise

A medieval trading game written in Python with pygame. You start as a peddler in a harbour town of
about 320 people and trade in a market whose prices come from a simulated economy: the town's
households buy what they need with what they earn, and its workshops turn raw goods into finished
ones. Around that sit a walkable top-down town, a merchant rank and a town council, a chicken farm
you build yourself, enterable buildings, and minigames.

It is a hobby project and a learning project. It is playable, but far from finished;
[`docs/roadmap.md`](docs/roadmap.md) describes where it is going.

![The market square at midday](docs/screenshots/map.jpg)

## Contents

- [Running it](#running-it)
- [Features](#features)
- [Controls](#controls)
- [Headless tools](#headless-tools)
- [Build tools](#build-tools)
- [Project structure](#project-structure)
- [Documentation](#documentation)

## Running it

Python 3.10 or newer.

```bash
python -m venv venv
venv\Scripts\activate             # Windows; on macOS / Linux: source venv/bin/activate
pip install -r requirements.txt   # pygame 2.6.1 and PyTMX 3.32
python main.py
```

There is no build step. Slot 1 holds an example save. A Windows build (an exe that needs nothing
installed) is published under [Releases](https://github.com/gregor2018github/ProjectTrader/releases);
it is made with `py build_tools/Release/build_release.py <version>`, and pushing a tag `v<version>`
builds and publishes it through GitHub Actions.

Tests run headless (no window, no sound):

```bash
pip install -r requirements-dev.txt   # adds pytest
python -m pytest
python -m pytest -m "not slow"        # without the tests that load the real map
```

[`docs/testing.md`](docs/testing.md) describes how each layer of the code is tested.

## Features

### Trading

![Market view with the trade desk](docs/screenshots/market.jpg)

- **31 goods**, from raw ones (wood, stone, iron, wool, flax, livestock, clay, salt) through
  intermediates (flour, charcoal, tallow, leather, cloth) to finished goods (bread, garments, shoes,
  tools, furniture, candles, salted fish), plus eggs from the poultry yard. All of them are defined
  in [`assets/data/goods.json`](assets/data/goods.json).
- **One price per good**, set by supply and demand: `price = reference × volume_factor(stock /
  target_stock) × noise`. The target stock is a number of days of the town's demand. The reference
  is the good's outside price, which moves on four time scales: a factor per season, a slow random
  walk, news from outside that jumps and fades over days, and daily noise. The details are in
  [`docs/pricing.md`](docs/pricing.md).
- **Trade desk.** Up to three goods are charted at once, each with a card showing price, market
  stock, holdings, buy price and gain, and buy/sell totals with the fee and slippage included. Each
  unit is priced at the stock level it leaves, so a large order moves the price against you. The fee
  is 1 % of each trade. Profit is tracked FIFO against what you paid. F1 to F6 buy and sell from
  the keyboard.
- **Market hours.** Each booth is open only while its trader is minding it. Traders keep their own
  hours and walk home in the evening, and several traders share some stalls on a daily rota.
- **Licences.** Goods are traded under a guild's licence (flour and bread under wheat, tools under
  iron, and so on). A licence is bought for a number of seasons at the Guildhall, on a contract you
  sign. Trading without one is allowed but costs 10 % more in fees.
- **Storage** is kept in slots, and each slot holds one good. You start with 5 slots of 20 units,
  plus a pack of 10 single slots that you carry. Warehouses add more slots. Each warehouse can be
  restricted to certain goods, single slots can be reserved for one good, and you set the order in
  which purchases fill the storages.
- **Pinned goods** (right-click in the market view) and everything you hold are shown in the top bar.

### The simulated economy

The economy lives in its own package, [`src/sim/`](src/sim/), which imports nothing from pygame and
can run decades in seconds ([`docs/sim_core.md`](docs/sim_core.md)).

- **Four social classes** (Poor, Commons, Middling Sort, Nobility), each with a head count, a purse
  and a basket of needs in three tiers (basic, comfort, luxury), defined in `assets/data/needs.json`.
  Households buy in hourly slices during market hours and buy less of a good as its price rises
  above the outside price. How well each tier is met sets the class's happiness. Happiness drives
  migration, which is capped by the housing on the map.
- **Workshops** run recipes from `assets/data/recipes.json` in real chains: wheat → flour → bread,
  livestock → meat, hides and tallow → leather, shoes and candles, wool and flax → cloth and linen →
  garments, iron and charcoal → tools that wear out. Each workshop runs as hard as its margin
  allows, hires from one class at a wage that rises when hands are short, and grows after busy spells
  and shrinks after losses. The town owns them for now and keeps the profit in a treasury, paying the
  rest to its lord.
- **Merchants** import a good when its price is above the outside price plus transport cost, and
  export it when the price falls below the outside price minus transport cost.
- **Your trades go into the same market**, between the town's own slices: buy up the bread in the
  morning and the poor go short at noon.
- **Closed books.** The market place holds no money. The town's money changes only by what crosses
  its border, and this is checked every day.
- **Deterministic.** A game has one seed and one random generator for the whole simulation, so the
  same seed gives byte-identical results. Golden tests pin this.

### Time and calendar

- A year has four seasons of seven days each, so a game can cover several generations. A day takes
  16 real minutes at normal speed, and there are five speed levels.
- Dates read like "Wednesday, 3rd of Spring 1500". The calendar knows Lent and the Friday fast,
  when taverns serve no meat.
- The seasons affect demand (firewood and candles in winter), outside prices, weather, the length
  of the day, the light's colour and the crops.

### The town map

- A Tiled (`.tmx`) map of 300 × 300 tiles: the town with its market squares, a harbour,
  rivers with bridges, fields, woods and farmland. The view zooms and pans, and the game prepares
  every zoom level in the background so zooming does not stutter.
- **People.** Traders walk their stalls and go home at night. Townsfolk step out of their doors and
  walk A* routes to other doors (fewer at night and in rain). Homebodies keep to their own yards,
  some townsfolk answer when you knock, and anyone can be chatted to (lines per social class, plus
  rumours that hint at the game's rules). The poor can be given a coin.
- **Routines.** At the end of autumn, townsfolk harvest the fields plant by plant, and shocks stand
  up as they go. Sheep graze and can be petted, chickens peck and go to their coop at dusk, the
  harbour cranes hoist loads out of barges, boats rock on the water, and NPCs open and shut the gates
  they pass through.
- **Gates and walls** block movement when shut and are opened with a click.
- **Town Map.** A view that draws the map as an engraved paper plan, generated from the tile layers
  and buildings, showing only the land you have explored.

![The harbour](docs/screenshots/harbour.jpg)
![The Town Map view](docs/screenshots/town_plan.jpg)

### Weather and light

| Night, the windows lit | Rain | Snow |
|---|---|---|
| ![Night](docs/screenshots/night.jpg) | ![Rain](docs/screenshots/rain.jpg) | ![Snow](docs/screenshots/snow.jpg) |

- Weather runs in spells (clear, overcast, drizzle, rain, downpour, thunderstorm, mist, fog), each
  followed by another drawn from weights that depend on the season. Summer has the only
  thunderstorms, and autumn has twice the rain and three times the fog.
- Rain splashes on the ground and on roofs, which are traced as polygons, and rings on water. Puddles
  form on roads and reflect what stands in them. The ground darkens in patches as it gets wet. Fog
  is drawn in drifting banks and thins around the player. Lightning flashes and is followed by
  thunder.
- In winter the rain falls as snow. It covers the ground in flecks and then patches, caps the roofs,
  and thaws into puddles.
- Daylight follows the seasons: longer days in summer and longer dusks in autumn and winter. The
  light is tinted per season (warm in autumn, bluish in winter), and windows are lit at night.
- Rain, mud and deep snow slow you down.

### Buildings you can enter

| The church, Sunday morning: the congregation walking in to mass | The Grey Griffin's taproom of an evening, you seated among the guests |
|---|---|
| ![The church filling for Sunday mass](docs/screenshots/church.jpg) | ![Townsfolk sitting in the inn](docs/screenshots/inn.jpg) |

Interiors are separate Tiled maps drawn in a cut-away view, with furniture and walls painted by code
in `build_tools/Interior_Painter/`. So far:

- **The Farmhouse**, a home you can buy. Its price follows the cost of building materials and how
  fast the town is growing. Inside you can rest in the bed, store goods in the chest, light or put
  out the fire and open or shut the shutters.
- **The Grey Griffin Inn**, with a taproom on the ground floor and guest rooms upstairs. The inn
  keeps opening hours, and the door of a booked room unlocks only for its guest.
- **The church**, with stained glass that casts coloured light onto the floor as the sun moves, an
  alms chest, a dole table, votive candles, ledger stones you can read, a bell you can ring, and an
  altar frontal that changes colour with the church year. A priest keeps set hours.

Inside, lighting comes from the windows, the hearth and candles, and the town's sounds are muffled.
Benches, pews, stools and chairs can be sat on, which slowly eases tiredness. Townsfolk walk in from
the door and sit down in the inn through the day and in the church's pews for Sunday mass, and you can
chat with them where they sit. A seated figure is made from its standing sprites by folding them
at the hips, so no extra art is needed.

### Progression

- **Merchant rank.** There are eight ranks, from Peddler to Patrician, and each requires a level of
  net wealth, property, lifetime trade volume and reputation. You rise as soon as all four are met.
  If you stop meeting the requirements for your rank, you fall back one rank after a grace period.
  Ranks unlock things, such as buying buildings or the large Hanseatic warehouses.
- **Reputation** comes from gifts to the church, the town and the poor, from feeding the poor, and
  from turning down rewards. Each coin given counts for less than the last, and reputation fades each
  season.
- **The town council** has eight offices in three tiers, which eleven notables compete for. You can court
  their favour with gifts, a banquet or a purse (which honest notables refuse), stand for a seat, and
  win or lose a vote that is played out on a sheet. Notables you beat bear a grudge, which can turn
  into a feud. An office pays a stipend and lowers your fees. See [`docs/council.md`](docs/council.md).
- **Tiredness and rest.** Tiredness builds up over the hours you are awake. When you are very
  tired, the view darkens around you and your work suffers. You rest at your uncle's shop, in your
  own home or in an inn room you book.
- **Taverns** serve a daily menu drawn from 83 period dishes, by tavern class (two taverns so far). Each dish gives a
  temporary bonus of 2 to 15 % depending on its course and price (steadier fishing, more woodhacking
  points, slower tiring, faster walking). The Gourmet Collection records the dishes you have tried.

![The town council](docs/screenshots/council.jpg)

### The chicken farm

![A chicken pen](docs/screenshots/chickens.jpg)

A business you build and run yourself. The rules are in `src/sim/farm/` and every number is in
`assets/data/chicken_farm.json` ([`docs/chicken_farm.md`](docs/chicken_farm.md)).

- Land is sold at the town hall's land office, by the plot, on three sites. You sign a deed for the
  first plot you buy.
- A build mode lets you plan fences, gates, coops (8, 25 or 50 places), troughs, water barrels and
  wells. Each plan is then built with the hammer, which uses up coin, wood and stone. You can mark
  structures to be taken down.
- Trees on your land can be felled with an axe for wood.
- Hens and roosters each have an inherited look and stats. They need water carried in a bucket and
  food in their troughs. Each bird's happiness comes from five needs plus bonuses such as petting, a
  coop and a shade tree. Hens lay according to season and age, eggs spoil if left, and with a rooster
  they can be brooded and hatched. Neglect goes through stages to death. The pen's ground wears bare
  where the birds walk.
- A herder can be hired to do the work. The farm keeps its own season books in a ledger.

### Minigames

| Woodhacking | Fishing |
|---|---|
| ![Woodhacking](docs/screenshots/woodhacking.jpg) | ![Fishing](docs/screenshots/fishing.jpg) |

Each minigame can be played once per game day, pays a little coin, and has illustrated how-to pages.

- **Woodhacking** at the chopping stump: hold to gather power, then release while the plumb bob is
  over the sweet spot. Clean splits in a row build a streak bonus.
- **Fishing** at four spots (a river pond, a river fork, a pool in the birch wood and off the harbour
  pier, from a boat), each with its own drawn scene and its own fish. Fish are stocked per session by
  season, time of day and weather, and each kind has its own way of swimming, biting and fighting.
  You set the depth, cast, twitch the bait and strike, then keep the fish in the bar until it is
  landed. Each water has one rare fish.
- Both minigames are lit by the game's own time of day and weather.
- Your bests are kept in the guild's records.

### Talks and quests

- The game opens with a voiced arrival at the harbour and a walk to your uncle's shop.
- Scripted talks offer answer choices that show what each one brings: an old woodcutter teaches you
  woodhacking, and his son thanks you for helping. The shepherdess's black sheep escapes if you leave
  her fold's gate open, and has to be led back on a leash.
- A ghost haunts the churchyard on foggy nights.

### Bookkeeping and saves

![The depot view](docs/screenshots/depot.jpg)

- **Depot view.** Nine charts (net worth, coin and loans, goods in store, property, income by
  source, expenses by kind, profit and loss, population, happiness) next to the accounts, by day,
  season, year or in total.
- **Ledger.** A log of everything that happened: trades, licences, rank changes, council sessions,
  quests.
- **Bank** loans.
- **Saves.** Numbered slots and an autosave. Save files are compressed, signed with an HMAC and
  versioned, so older saves are migrated when loaded. The autosave is written in a background thread.

### Sound

Ambient loops are mixed by your position: birds in woods by day and crickets in open country at
night, owls, dogs in town, the river and the open sea, the market crowd while its booths are open,
the mill, and four rain layers that blend by rain strength. Woods, town, river and sea are worked
out from the map when the game loads, not drawn by hand. Some sounds (the ghost, house critters,
snoring, pigeons) are synthesised by scripts in `build_tools/Sound_Synth/`.

## Controls

| Input | Action |
|---|---|
| WASD / arrow keys | Walk |
| Mouse wheel, + / − | Zoom the map (Ctrl + wheel zooms out further) |
| Left click | Talk, knock, open menus, pick up, open gates, use furniture |
| Space | Pause / resume |
| + / − (map hidden) | Faster / slower |
| 1, 2, 3, 6 or M | Explore, Market, Depot, Town Map (4 and 5 are placeholders for later views) |
| F1 – F6 | Buy / sell on the three trade cards |
| I | Inventory and tools (hammer, axe, bucket) |
| Right click on a good | Pin it to the top bar |
| Q | Quit |

The full list is under Settings → Controls in the game.

## Headless tools

These run without a window, from the repository root:

| Command | What it does |
|---|---|
| `python -m src.sim.run --years 20 --seed 1 --out runs/x` | Simulates the town and writes daily CSVs (goods, classes, workshops, the town's money) and `meta.json`. The same seed gives byte-identical files. |
| `python -m src.sim.health runs/x` | Checks a run: balanced books, prices stuck at a limit, hunger, runaway money or population, idle workshops, and whether prices move enough to trade. |
| `python -m src.sim.sweep` | 20 seeds × 50 years in parallel, with a summary table. |
| `python -m src.sim.trader` | A scripted trader at several purse sizes: what trading pays and where the market's depth caps it. |
| `python -m src.sim.farm.run` | Chicken-farm strategies over years against a new game's market. |
| `python build_tools/Council_Trial/council_trial.py` | 200 seeds of council elections: how often a seat is won and what it costs. |
| `python build_tools/Perf_Probe/perf_probe.py` | Frame times on a fixed walk through the map ([README](build_tools/Perf_Probe/README.md)). |
| `python build_tools/Screenshots/take_screenshots.py` | Retakes this README's screenshots from save slot 1. |

## Build tools

`build_tools/` holds the standalone tools the game's content is made with. They are not needed to
play. Their extra dependencies (the Gemini API, GIF and video export, numpy) are in
`build_tools/requirements.txt`. The map tools write into `assets/tiles/Map1.tmx`, so close Tiled
first and use `--preview` where it is offered.

| Tool | What it does |
|---|---|
| `Sprite_Manager/` | Makes and manages the sprites: people's walk frames, plants, buildings, crops, animals, goods, dishes, fences, interiors. Most are drawn by Google's Gemini image model from reference sheets and sketches. Answers are reviewed, cut out, scaled and saved under the names the game loads. Several painters in the same folder draw sprites pixel by pixel in code instead (fences, gates, troughs, eggs, chickens, cargo). |
| `Placing_Helper/` | Shows the map as the game draws it. Place, move and scale buildings, edit window lights and roof polygons, draw fence plans. Writes into `Map1.tmx`. |
| `Interior_Painter/` | Paints interior floors, walls and furniture by code and builds rooms from their Tiled maps. |
| `Sound_Manager/` | Lists every sound, with where the code plays it, its waveform and loudness, and its Freesound credits. |
| `Sound_Synth/` | Synthesises sounds deterministically. |
| `Forest_Builder/` | Plants forests (trees and forest floor) from a few lines per patch ([README](build_tools/Forest_Builder/README.md)). |
| `Road_Builder/` | Lays two-tile dirt roads and opens the junctions. |
| `Harbor_Builder/` | Lays the harbour's piers and quay as ground tiles. |
| `Field_Plougher/` | Bakes a field's ragged dirt edge into the ground tiles. |
| `Figure_Restyler/` | Makes townsperson variants from existing frames as pixel art on their 4 × 4 grid (README in the folder). |
| `Good_Icons/`, `Dish_Previews/` | Cut good icons and dish previews and silhouettes out of their paintings. |
| `Release/` | Builds the Windows release. |

<p>
<img src="docs/screenshots/sprite_manager_home.png" width="32%" alt="Sprite Manager start page">
<img src="docs/screenshots/sprite_manager_frames.png" width="32%" alt="Sprite Manager walk frames">
<img src="docs/screenshots/sound_manager.png" width="32%" alt="Sound Manager">
</p>

## Project structure

```
main.py                  Entry point: window, main menu, loading screen
src/
  game.py                The main loop; owns every major object
  game_state.py          Shared session and UI state
  sim/                   Headless economy: calendar, scheduler, market, households, workshops,
                         runner, health report; sim/farm/ the chicken farm's rules
  models/                Game objects: depot, map, NPCs, weather, interiors, council, minigames
  ui/                    Views, charts, windows, menus
  handlers/              Keyboard and mouse routing
  persistence/           Save / load
  config/                Constants, colours, settings
assets/
  data/                  Economy, council and farm definitions (JSON)
  tiles/                 Tiled tilesets and the map (Map1.tmx)
  interiors/             Interior maps, floors and furniture
  map_sprites/           Buildings, trees, crops, people, animals
  pictures/              UI pictures, icons, portraits, dishes
  sound/, music/         Sound effects, ambient loops, music
  texts/                 Dialogue lines, contracts, menus
build_tools/             Content tools (see above)
docs/                    Design documents, roadmap, tasks
tests/                   pytest, mirroring src/
```

## Documentation

[`docs/README.md`](docs/README.md) lists every design document and what it covers. The best places
to start are the [roadmap](docs/roadmap.md), the [tasks](docs/TODO.md) and the
[simulation core](docs/sim_core.md). `CLAUDE.md` is the detailed architecture reference used by the
coding agent that helps build the game.

## License

MIT, see [LICENSE](LICENSE).
