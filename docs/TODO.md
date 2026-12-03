# Tasks

Open tasks, by area and priority. A finished task is deleted, not ticked off: git history keeps it.
Bigger directions are in `roadmap.md`, unscheduled ideas in `ideas.md`, and the buildings still to
make (with their looks and places) in `buildings.md`.

## Living market follow-ups

The living market (P1) is merged. See `p1_living_market.md` and `roadmap.md` ("Known issues and
loose ends").

- [ ] playtest again after the trading rebalance (`p1_living_market.md`, "After the first playtest"): can a small trader live off the swings, and does trading stop paying past a few thousand coins?
- [ ] show something for the simulation's events (price shock ended, population changed, workshop capacity changed): `Game._handle_sim_events` drops them so far
- [ ] show the news from outside that moves a price (the sim reports each as an `OutsideNews` event): a town crier, a ledger line or a mark on the chart
- [ ] show shortages and gluts on the map (empty or overflowing stalls, remarks from the townsfolk)
- [ ] loose end: labour: the poor's wage sits at its cap, and the middling sort is never hired (no building hires from it)
- [ ] loose end: the town is always full (migration settles at its housing); growth needs new housing (P3 plots, P6 public building)
- [ ] council (`council.md`): playtest the first election; then the voters walking to the town hall on a session's morning, the player's own vote on the other seats, stipends paid from the town's treasury
- [ ] next candidates for the sim: the depot's daily books (cost of living, loans, overdraft, wealth history), the weather, the crops' growth

## The player's chicken farm

See `chicken_farm.md` (design, balance, placeholders, limitations).

- [ ] playtest the farm by hand: buy land at the town hall ("Farm Land"), fence a pen, build, buy birds at the farmer, care, collect, breed
- [ ] decide what an egg is worth: a well-run 20-hen farm earns only about 15 coins a game year and pays back its setup by year 7; raise Eggs' outside price (to about 2) or put fewer eggs in a unit, then retune the farm (`python -m src.sim.farm.run`)
- [ ] draw the placeholders:
  - [ ] water barrel and well (drawn by code in `player_farm_pictures.py`)
  - [ ] a farm gate across and down the picture, shut and open (now the fence piece retinted, with its rails cut out)
  - [ ] a construction look (now the picture faded in, with scaffold poles)
  - [ ] a one-tile fence piece down the picture with a proper rail (`wood_fence_painter.py` paints only its post at length 1)
  - [ ] a rooster look (now a hen drawn 10 % bigger)
  - [ ] check the hen ladder's points on the small and large coops (`House_56`, `House_57`, estimated in `COOP_SPRITES`)
- [ ] a herder NPC on the map: the hired herder works unseen so far
- [ ] chickens in an L-shaped pen cut across its inside corner (they walk straight lines); route them by the pen's tiles
- [ ] an open farm gate lets nothing out; chickens could slip out as Flip does
- [ ] eggs stop spoiling once packed into the depot (the depot has no per-lot ageing)

## High priority

- [ ] design and add three houses that are oriented horizontally
- [ ] the harbour cranes, still to do (the hoisting itself is built: `crane_hoist.py`, `crane_view.py`):
  - [ ] sounds: the treadwheel's creak and the rope over the pulley while it winds, a thud as a load is set down
  - [ ] workers: a docker in the barge hooking the loads on, someone in the treadwheel
  - [ ] the barge rowed in and out rather than there or not; the jibs turning (would need pictures of each jib turned)
- [ ] the harvest, still to do (the cutting itself is built: `harvest.py`, `harvest_crew.py`):
  - [ ] a reaping animation for the worker while he cuts (he only stands so far), and a sound for the field gate (`gate_open` / `gate_close`, see `gate.py`)
  - [ ] the shocks carted off rather than gone at once three days into Winter; crates of products set down beside the field
  - [ ] later: let the harvest feed the economy (a cut field brings its wheat to the market, the workers are paid a wage); marked TODO (economy) in `models/harvest.py`
- [ ] the buildings still to make (the whole plan is in `buildings.md`), first:
  - [ ] a high-class tavern (`Tavern` = `high`): its dishes are in `dishes.csv` already; it is the only class of tavern without a building
  - [ ] a building on the map for every workshop type of `buildings.json`, so the player sees where the town's goods come from (only the mill, smithy, woodcutter's shed, wheat field and sheep fold have one so far), starting with the charcoal burner in the forest, the bakery, the brewery and the butchery with the chandler beside it

## Medium priority

- [ ] a quest with Osric: bet on your woodhacking score
- [ ] a quest log with the active and completed quests and little notes
- [ ] doors are hard to hit with a click, especially south of the sheep pasture
- [ ] tiredness: sound effects, and let its vignette fade in smoothly (it pops in)
- [ ] the player's run made with the Sprite Manager and Gemini (still the legacy sprites)
- [ ] a female player character: a sprite sheet holding all of her frames
- [ ] a boat for the player's arrival in the intro
- [ ] more ground tiles for the town's inner streets (patches of stone), as automated as possible
- [ ] contracts and markets for the newer goods (most trade under their guild's licence; Spices has its own, with placeholder contract texts)
- [ ] footstep sounds per surface (grass, bridge, snow, ...)
- [ ] reputation with different factions (church, town, guilds, the social classes)
- [ ] more sources of reputation (quests, guild duties, feasts), for and against
- [ ] decide the merchant rank's perks: unlocks (kept for good, by the highest rank reached) and bonuses (by the rank held)
- [ ] the water animation, closer to the rest of the game's look, with separate sea and river tiles
- [ ] investments at the bank: from 5,000 coins in steps of 5,000, with risk levels, returns and terms (a season up to a year)
- [ ] more production buildings in town and outside it, and small production scenery (`buildings.md` has the list)
- [ ] flax as a second crop on its own field (blue flowers in summer), with a retting pond beside it
- [ ] a building that hires the middling sort (notary, money changer or apothecary), for the loose end that no workshop hires them

## Planned features

- [ ] music by place and situation (forest, night, market, rain, ...)
- [ ] a profit overview in the depot: how much was made and where from (goods, contracts, interest, ...)
- [ ] upscale the town hall's and the church's sprites (both are a bit mushy)
- [ ] market events
- [ ] warehouse upgrades
- [ ] info windows with an "OK" button: several more medieval answers instead ("I understand", "So be it", ...)
- [ ] a support trader on a daily wage:
  - [ ] works with target prices and warns or trades when one is crossed
  - [ ] raises alarms on the highest or lowest price in N days
  - [ ] starts as a market spotter, can be upgraded to a full trader with his own licence and capacity
- [ ] the public buildings and landmarks of `buildings.md` (guild houses, shipyard, bathhouse, almshouse, monastery, granary, town gate, prison and pillory, the crier's spot, the lord's manor, a lighthouse, tenement houses, vineyard, iron mine)

## Bugs

- none known
