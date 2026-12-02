# The player's chicken farm

The player buys land west of town, fences pens, builds coops, troughs and water, buys hens and
roosters at the farmer, looks after them by hand or hires a herder, collects and sells eggs, and
breeds the flock. The plan it was built from is `chicken_farm_plan.md`.

## Where it lives

| Part | Where |
|---|---|
| The rules (no pygame) | `src/sim/farm/`: `farm.py` (the actor and its hours), `land.py`, `layout.py` (structures, pens), `birds.py`, `traits.py`, `troughs.py`, `eggs.py`, `herder.py`, `owner.py`, `ledger.py` (the season books), `config.py` |
| Every number | `assets/data/chicken_farm.json` |
| Headless runs | `python -m src.sim.farm.run --years 8 --seeds 1 2 3` (`run.py`) |
| On the map | `src/models/player_farm.py` (owner adapter, structures as houses, chickens), `player_farm_pictures.py` |
| Menus, build mode, sheets | `src/ui/helper_modules/farm_menus.py`, `farm_build_mode.py`, `pen_window.py`, `farm_ledger_window.py` |
| Save | the `"chicken_farm"` block (`Farm.to_dict`); a save without it has no farm |
| Tests | `tests/sim/farm/` (the rules), `tests/models/test_player_farm.py`, `tests/ui/test_farm_menus.py` |

Edric's pen (`models/chickens.py`, `chicken_troughs.py`, `chicken_eggs.py`, `chicken_coop.py`,
`trough.py`, `PenKeeper`) is untouched: none of those files changed, and their tests pass as before.
The farm reuses only the drawing (`Chicken`, `chicken_look`, `ChickenWindow`), through
`FarmHenView`.

## How it plays

- **Land.** Plots of 3 × 3 tiles on one lattice from tile (40, 96), sold in three sites
  (`LandConfig.sites`, the data file's first site and its `more_sites`): **Land West of Town**,
  8 × 9 plots from (40, 96) on the grass west of the market (no buildings, water or doors on it or
  within two tiles; the market is about 40 tiles east); **Meadow South of Town**,
  14 × 7 plots from (100, 216), the wide grass below the town between the south road and the
  birch wood; and **Land Across the River**, 8 × 7 plots from (241, 120), east of the
  river south of the east road. The farm knows the map's trees (below) but not its water, roads
  or buildings, so a new site must be drawn on open grass; the config refuses one off the lattice,
  overlapping or touching another. In each site the first plot may be any of its own and later ones must border the land
  owned there. A few trees stand on every site (four on the west land, four on the south meadow, three
  across the river), so the plots are not all alike: the tiles under their trunks (`Farm.trees`,
  from the map's trees by `FarmOnMap`, not saved) take no building and no fence along them; the price grows with every plot owned, wherever. The sidebar's **Build** pictogram
  (hammer and saw) opens the build mode from anywhere, its camera over the site the player owns land
  in nearest to them (`site_near_player`) (dragged to look round, `GameMap.camera_focus`, never so far that the land leaves the view: `keep_in_view` keeps `LAND_IN_VIEW_TILES` of it on screen; the red Close button at the bar's right end ends it): plots are clicked
  to choose them (again to drop one), each next to owned land or another chosen one
  (`Land.why_not_choose`), and **Buy** buys them together (`Farm.buy_plots`, all or none). The town
  hall's **Farm Land** first opens the land office (`land_office.py`): a rough sketch of the country
  (water, the town as one blob, the woods; nothing that would give away what is unexplored) with the
  sites for sale marked on it and a card each; choosing a site opens the mode above over it. Each
  site has its card (`land_sites`), and the mode keeps its camera to the site chosen. A farm building's menu opens the mode
  buying a plot at a click. The
  first land bought waits for a deed to be signed (`land_deed.py`, text in
  `assets/texts/contracts/land_deed.json`; torn up, nothing is bought). The first plot may be any;
  each later one must share a side with owned land and costs `first_price × price_growth^owned`.
  The deed promises a land tax; none is charged yet. Land is the player's property: each plot is a
  record in `Depot.properties["land"]` at what it cost (`DepotOwner.pay` books it with
  `Depot.pay_for_land`, `land_bought` calls `record_land`), counted in the property value, net worth
  and the merchant rank but not as a building, its own "Land" line under Property in the expenses,
  `Depot.land_history` in the property chart, and "Land plots bought" / "Spent on land" in the
  statistics; a save from before has its plots' records filled in on loading (`Depot.sync_land`).
- **Building** (build mode, `farm_build_menu.py`): the tools are sorted into five categories,
  **Land**, **Fences** (fence, gate), **Coops** (small, medium, large), **Water & Feed** (trough,
  barrel, well) and, apart in red, **Take Down**, chosen with keys 1 to 5; the chosen one opens a
  drawer of cards (picture, cost, hours, what it holds), and its key again or Tab goes on to the next
  card in it. Fences and gates go on tile edges, one tile at a time (drawn joined, see below), where
  either side is owned. A **pen** is a region of owned tiles closed all round with at least one gate;
  the build mode tints each pen gold and a fence closed round without a gate red, puts a red post
  mark on every loose end of a fence (`layout.loose_ends`: a run that stops without meeting another),
  and says why under its bar; land merely left open beside a pen is not marked. Coops and troughs only go inside a pen; the barrel or well anywhere owned.
  What the build mode places is only a **plan**, for nothing (`Farm.plan`), shown on the map as a faint
  cool preview that blocks nobody. Nothing builds itself: the player raises a plan with the **building
  hammer** (`src/ui/helper_modules/building_hammer.py`), a tool in their inventory (`Player.tools`,
  saved; every player has it): a click on it there takes it in hand (`GameState.tool`, not saved) and
  the pointer becomes the hammer (painted by `build_tools/Sprite_Manager/hammer_painter.py`,
  `assets/pictures/tool_building_hammer.png`; `cursor.py`'s "hammer", and "hammer_strike" swung down
  on each blow). Standing within `REACH_TILES` (2) of a plan, not in its way, the player holds the left
  button on it: each `HAMMER_SECONDS_PER_HOUR` (2 s) held is an hour of its work (`Farm.hammer`),
  a blow and a `hammer_wood_*` sound every `STROKE_SECONDS`, a bar over it showing how far it is
  (hovering one says what it still takes). Its coin, at least one (the config refuses less), is paid
  out of the purse at the first blow; its Wood, and for the large coop and the well, built partly of
  masonry, Stone too (`StructureDef.stone`, `materials()`), is used a unit at a time as the work reaches
  each unit's share (the first at the first blow), out of what the player **carries** (`HandsOwner`,
  `Depot.carried`, `use_carried`), so with ten hands a big building takes more than one trip from the
  storage; out of it, the work waits where it is (`Structure.worked`, `paid`, `used`, saved). Letting
  go, walking off or Escape / a right-click (puts the hammer away) stop it. **Take Down** drops a plan
  nothing was done on at once; anything else it only marks (`Farm.mark_teardown`, `Structure.teardown`,
  saved), standing under a red cross until the hammer takes it down over its `teardown_hours` (half its
  build hours, the bar red and emptying) and `Farm.demolish` removes it, something half built giving
  back its coin and what went into it; Take Down on it again, or **Keep It Standing** in its menu,
  unmarks it. Nothing can be built where
  the player stands, and no fence can come down while it would let chickens out. A save
  from before the hammer has whatever was still going up standing. `Farm.build` plans and hammers at
  once, for the headless runner and the tests.
- **Chickens.** A bird bought from the farmer, or picked up out of a pen, is carried in a hand of
  its own, a slot of the pack showing that very chicken (`chicken_carrying.py`). With the hands full
  the player is asked whether to put it in a storage instead (the first in the priority list with
  a free slot not kept for a good) or call it off; with no room anywhere it is refused. Stored, it
  is carried out at the warehouse like a good. Standing in their own pen, the player lets the birds
  in their hands out from their own figure's menu; anywhere else it is refused. A chicken's menu
  offers **Pick Up** (not a hen sitting on eggs); the farmer buys the birds in the hands back. The
  headless runner keeps the old crate of `crate_size`.
- **Care.** Water is carried in the player's one bucket, by the litre (`src/models/bucket.py`):
  at the barrel or well **Fill Your Bucket** (or a click with the bucket in hand) fills its 10
  litres; a trough holds 20 (two buckets) and takes what fits (**Pour in Your Bucket**), a barrel
  40 (four), or a food (**Fill with …**, saying how much the stores hold), or is tipped out. Food
  comes out of the player's stores wherever it lies, the herder's feed bin's too; only a building's
  Wood and Stone must be carried to it in the hands (see Building). A trough holds
  water or one food at a time and shows which. The hens lay on the pen's ground: each egg lies at a
  spot of its own (`Farm.place_egg`, a tile nothing is built on), drawn as a small egg
  (`src/ui/layout_modules/farm_eggs_view.py`), and is picked up with a click on it near the player
  (**Pick Up**, or **Pick Up All** for those within 2.5 tiles; `Farm.pick_up_eggs`). Picked up, it is a
  loose egg in the hands, a dozen to a hand (`Depot.sync_loose_eggs`, a slot of its own that stays in
  the hands); a whole dozen is packed at once into a unit of Eggs in that hand. An egg a broody hen
  sits on is under her and not shown. **Look at the Pen** at a coop
  sums it up on a parchment sheet (`pen_window.py`): water and food bars filled by the days the pen's
  troughs last its birds (full at a week, red under a day), each trough drawn as it looks on the map,
  the coops' places, the eggs, the laying, how the birds are, the feed bin, the herder, the loose
  eggs in hand and the bucket, a red note for the worst that is wrong (no water or food, birds
  sleeping out, mud), and **Farm Ledger** and **Done**.
- **Herder.** Hired at a coop for a daily wage, he fills the troughs twice a day (water from a well
  on the land, endless, or else drawn out of its water barrels; food from the **feed bin** the player
  stocks at the coop), gathers the eggs into a basket of his own and sells the dozens at market (or leaves them lying for
  the player to pick up).
  With no well and the barrels dry he has no water to give, says so once a day, and an empty trough
  gets food instead. A day he cannot be paid, he leaves.
- **Ledger.** **Farm Ledger** in a coop's menu opens the farm's books on a sheet of the depot's
  counting house (`farm_ledger_window.py`): this season so far, the last, this calendar year and the
  farm's whole life, side by side. The flock (eggs laid, spoiled or lost, chicks hatched, birds dead
  of old age and of neglect, food used); what it brought in (the Eggs handed to the player, at the
  market's price that day, those the herder sold, the birds sold back); and what it cost (the food,
  at the market's price the day it left the stores, the herder's wage, the birds bought), giving the
  **running profit**, then land and buildings, giving the **profit**. Under it a verdict
  (`ledger.verdict`): last season's running profit, and at that rate how long the land and buildings
  take to pay back, or that they have, or never will. The rules book everything into the season it
  happens in (`FarmLedger`, `SeasonBook`, saved under the farm's `"ledger"`), through `Farm._pay`,
  `_earn`, `book_sale` and `_count`; the owner tells the prices (`Owner.price_of`). A farm saved
  before the ledger has its money and counts as `earlier`, in the whole life's column only.

## The rules, in short

Each game hour every bird eats and drinks from its pen's troughs (a belly of a day's food, half a
day's water), the food's effects mixing in by rations; a hen lays her share of the day's eggs. The
neglect stages:

| Stage | When |
|---|---|
| Hungry / Thirsty | belly below 35 % |
| Too hungry to lay | 12 hours with an empty belly (6 without water) |
| Weakening | 24 hours (12 without water): health falls 0.35 a day hungry, 0.6 thirsty, slower for hardy birds |
| Dead | health 0: about 5 days with water and no food, under 3 days without water |

Health mends 0.1 a day while fed and watered, more on Herbs.

Laying: 1.0, 1.0, 0.8, 0.5 eggs a day by season (Spring to Winter), times the bird's `laying`
trait, its food's laying, its happiness (`mood_laying`: nothing under 0.3, miserable; 0.8 times at 0.5, 1 at 0.7, 1.4 at 0.85
and 2.5 at 100 %, straight between) and its age (a pullet half from day 9, full from day
14, falling to a quarter over the last 40 % of its life). Brooding hens and roosters lay nothing.

**Happiness.** Each bird's happiness (`Bird.mood`, 0 to 1, starting at 0.6) glides 0.5 a day towards
a target worked out every hour (`src/sim/farm/happiness.py`, numbers in the data file's
`"happiness"`). A bird is 100 % happy only with everything there at once: the needs' weights and
the bonuses' maxima add up to exactly 1 (`best_total`; the data file is refused otherwise), so with
anything missing it stays below, and the whole is rarely reached. The five needs, each scored 0 to 1
and weighed, are 75 % of it:

| Need | Weight | Full marks | Nothing |
|---|---|---|---|
| Hunger | 20 % | crop 80 % full of food | after an hour without |
| Thirst | 20 % | crop 80 % full of water | after an hour without |
| Space | 13 % | 1.5 free tiles (not built on) a bird in the pen | 0.25 a bird, or carried |
| Company | 11 % | 4 to 15 birds in the pen | 0.3 lost a bird short (lonely), 0.06 a bird over (overwhelmed) |
| Food variety | 11 % | 3 different foods in the pen's troughs | none |

The bonuses are the other 25 %:

| Bonus | At most | How |
|---|---|---|
| Petted | 8 % | "Pet Chicken" in a farm bird's menu (`Farm.pet`, `Bird.petted`, saved): all of it at once, wearing off over 24 hours |
| Chicks about | 4 % | 2 % for each chick in the pen (a chick does not count itself) |
| Shelter | 8 % | a night in a coop by its size, +2 % small, +5 % medium, +8 % large; each night the biggest coops of the pen fill first (`Bird.slept_in`, saved) |
| Shade tree | 5 % | a tree standing in the pen (a trunk's tile, `Farm.trees`) |

A night outside takes 15 % off instead of the shelter's bonus. A bird fed on Wheat alone in a
well-sized pen with a medium coop is at about 73 % ("happy"); to reach 100 % it needs three foods, the
large coop, a tree, two chicks about and a petting within the hour. The foods no longer carry a mood
of their own. "Observe" shows it all on the chicken's sheet, a "Happiness" tab with a
bar per factor and a note on each when hovered (`ChickenWindow`).

Eggs left in the pen spoil after 5 days, loose in the hands (or the herder's basket) after 7. An egg is fertile when a grown
rooster shares the pen (one serves 12 hens, 90 %). Each night a hen may go broody (12 % a day in
Spring, 10 % Summer, 4 % Autumn, none in Winter) and takes up to 8 fertile eggs under her, while
the pen's birds stay below its coop places. 21 days later each hatches with 80 %, half of them
roosters. The chick inherits each part of its look from one parent (5 % drawn fresh) and each
stat as the parents' mean plus a small mutation. Birds live 112 days times their `longevity`
(about 4 game years).

**Overcrowding.** At night the first birds of a pen, as many as its coops hold, go in. The rest
sleep outside: they lose 0.015 health a night (twice that in Winter, against 0.1 a day mended when
fed), their happiness drops, and they lay 75 % the next day. Hens do not brood while the pen is full, so
breeding stops at the coops' size. I chose this mild effect so overcrowding costs eggs but never
kills a fed flock.

**The ground.** The birds wear their pen's grass (`src/sim/farm/ground.py`, saved under the farm's
`"ground"`, numbers in the data file's `"ground"`). Every tile of a pen moves each hour towards the
pen's target wear, its birds per tile against `bare_birds_per_tile` (1.25: bare all over), at least
`trodden_floor` (0.18) while any bird is in it; it wears at 0.3 a day and grows back at only 0.06, so a
crowded pen stays mud a while after it is thinned. It costs nothing yet; it shows the player the
crowding, and the pen's sheet says so in words (`ground_words` in `farm_menus.py`). The look
(`src/models/pen_ground.py`, `FarmOnMap.ground`) is worked out from the layout alone: smooth ways from
every gateway to the coop's front and on to each trough and water, worn patches before them, blotches
seeded by the map's tiles, then, in soft see-through bands as the demo pen's ground is painted, trodden
grass, bare scratched earth with grass blades through it, droppings and feathers all over, and mud in
scattered patches of its own, sooner when the ground is wet; tufts, clover and dandelions (the demo pen's
motifs) grow at spots of their own and go as their spot wears bare. Each pen's threshold map is made once per layout and each wear step
drawn by pygame's masks, so it costs a blit a frame.

## Balance

**The egg price sets everything.** A unit of Eggs is 12 eggs (Edric's `EGGS_PER_UNIT`, kept so a
unit means the same everywhere). Its outside price is 1. The market pays 0.6 to 1.1 by season, and
a farm selling a unit a day pushes that down to about 0.45 to 0.8, because the egg market is thin.
So a well-fed hen earns about 1 to 1.3 coins a game year and eats Wheat worth about 0.3. Everything
else is priced against that:

| What | Price | Why |
|---|---|---|
| Plot (3 × 3 tiles) | 4, ×1.1 each | a 4-plot farm about 19 coins |
| Fence / gate | 1 coin + 1 Wood / 1 coin + 2 Wood | a 6 × 6 pen about 26 Wood |
| Coop small / medium / large | 2+3W / 5+7W / 9+12W+6 Stone; 8 / 25 / 50 places | about 0.5 coin a place |
| Trough, barrel, well | 1+1W, 1+2W, 8+4W+8 Stone | the well never runs dry; the barrel holds 40 litres (four buckets) and refills with rain (5 l an hour) and 30 l a day |
| Hen / rooster | 1 / 1.5 | under a year's eggs |
| Herder | 0.3 a day | +23 a year with 45 hens after his wage, not yet his setup in 8 years |
| Wheat / Flour / Bread | 100 / 110 / 130 hen-days a unit | Bread is the cheapest per day, but lays 85 % |
| Herbs / Fish / Meat | 30 / 40 / 50 hen-days; lay ×1 / 1.2 / 1.25 | Herbs heal; Fish and Meat lay more but cost far more than the eggs bring |

Hours of work: fence 2 h, gate 4 h, trough 6 h, barrel 8 h, coops 24 / 36 / 48 h, well 40 h, so with
the hammer held a fence takes 4 seconds, a large coop 96 seconds.

### What the runner shows

`python -m src.sim.farm.run --years 8 --seeds 1 2 3`. Every strategy builds the same 2 × 2-plot pen
(6 × 6 tiles) on the real land, buys its Wood and feed at a new game's market and sells its eggs
there with the fee. The table is the mean of three seeds over 8 game years (run again after the
herder had to draw his water from the barrel; his year changed by 0.1). Profit is the money at
the end of year 8 against the start, setup included, each seed's in brackets; hens are counted at
the end of each year (the neglected farm's have all died since its last visit). The three seeds are
separated by dots. Against the table before, every strategy earns the same a year; only the setup
costs about 23 coins more, since a fence costs a coin now (it was free): the pen's two dozen edges
are the whole fall in the profit after 8 years.

| Strategy | Setup | Grown hens, years 1 / 4 / 8 | Eggs a day | Dead a year | Mean health | Profit after 8 years | A year, years 2–8 |
|---|---:|---|---:|---:|---:|---:|---:|
| well fed | 122 | 20/19/20 · 20/20/19 · 20/20/20 | 13.1 | 5.0 | 1.00 | +3 (+1 / +13 / -6) | +14.7 |
| fed meat | 122 | 20/19/20 · 20/20/19 · 20/20/20 | 16.9 | 5.0 | 1.00 | -452 (-444 / -455 / -456) | -41.0 |
| cheap feed | 122 | 20/19/20 · 20/20/19 · 20/20/20 | 11.1 | 5.0 | 1.00 | -16 (-18 / -4 / -25) | +12.2 |
| neglected | 122 | 0/0/0 · 0/0/0 · 0/0/0 | 12.2 | 39.9 | 0.75 | -393 (-387 / -388 / -403) | -36.0 |
| overcrowded | 113 | 20/19/20 · 20/20/19 · 20/20/20 | 10.9 | 5.0 | 1.00 | -27 (-28 / -21 / -33) | +9.9 |
| breeding | 123 | 18/7/4 · 18/9/13 · 18/12/18 | 8.8 | 3.8 | 1.00 | -28 (-65 / -24 / +5) | +11.2 |
| breed to fill | 135 | 8/29/34 · 8/34/18 · 8/29/25 | 13.6 | 5.3 | 1.00 | -64 (-81 / -27 / -84) | +10.9 |
| herder | 171 | 45/44/44 · 45/44/44 · 45/45/44 | 29.6 | 11.2 | 1.00 | -35 (-46 / -15 / -43) | +22.7 |
| left alone | 114 | 10/14/19 · 10/20/16 · 10/17/19 | 10.5 | 3.5 | 1.00 | -153 (-146 / -152 / -160) | -4.8 |

- **Well fed on Wheat** (20 hens, coop and two troughs, chores daily, dead hens replaced) earns
  about +15 coins a year and has only just paid back its setup of about 120 coins after 8 years
  (+3, between -6 and +13 by the seed).
- **Cheap feed** (Bread) saves a little feed and loses more eggs: +12 a year against Wheat's +15.
- **Meat** lays a third more and loses money fast: at today's egg price, premium food is for
  healing or showing off, not for profit.
- **Neglected** (chores once a game week): the flock dies of thirst within days of each visit,
  40 birds a year, and the farm loses about 36 coins a year.
- **Overcrowded** (20 hens in a small coop of 8) lays about a sixth less and earns +10 a year against
  +15.
- **Breeding** buys two roosters and no more hens. The first bought cohort dies together around
  year 3 to 4, and the flock dips (down to 4 hens on one seed) before the chicks refill it. It earns
  +11 a year, less than buying replacements, since hens cost only 1 coin. **Breed to fill** (8 hens
  and a rooster in a large coop, eggs left until 40 birds) grows to 25 to 34 hens.
- **The herder** with 45 hens in a large coop earns +23 a year after his wage (8.4 a year), drawing
  his water from the barrel, but its setup of about 170 is still 35 short after 8 years. More birds
  bring less than their share: they push the egg price down.
- **Left alone** (a rooster, fed, eggs never taken) stays at 10 to 20 hens for 8 years. Breeding
  balances old age and stops at the coop's size, so the flock neither explodes nor dies out.

### A lever for the designer

The farm is a modest side business because a dozen eggs is worth about one Wheat. If it should
matter more, raise the Eggs' outside price in `goods.json` (to about 2), or let a unit be fewer eggs
for everyone. Both change Edric's sales and the town's economy, so I left them alone. The farm's
numbers would then want lowering again: hens laying less, or feed dearer.

## Placeholders to draw

| What | Now | Where |
|---|---|---|
| Water barrel | `farm_water/water_barrel.png`, painted by `build_tools/Sprite_Manager/farm_water_painter.py` | `player_farm_pictures.barrel_picture` |
| Well | `farm_water/farm_well.png`, painted by `farm_water_painter.py` after the town's well | `well_picture` |
| Anything being built | its picture faded with scaffold poles | `under_construction` |
| Rooster | a hen drawn 10 % bigger | `FarmHenView.adult_size` |
| Plot borders, pens, ghosts | lines and tints in the build mode only | `farm_build_mode.py` |
| Hired herder on the map | not drawn: he works unseen | — |

The coops use `House_56` (small), `House_58` (medium) and `House_57` (large), each scaled to its
footprint; their hen ladders' points are estimated for `House_56` and `House_57`
(`COOP_SPRITES`). The fence and its gates are painted by code in the chicken pen's look
(`build_tools/Sprite_Manager/farm_fence_painter.py --preview out.png` / `--write`): pieces of 1 and 2
tiles across and down the picture with a post at each end (`fences/farm_fence/farm_fence_<h|v><n>.png`),
and gates of 1 and 2 tiles between stouter, taller gateposts with an iron band
(`gates/farm_gate_<h|v><n>_<state>.png`: across one leaf or two, shut and open towards the viewer or
away at 65°; down the picture one leaf hinged on the top post, a band shut and swung east open, the
game mirroring it to swing west). The game draws each straight run of edges in 2-tile pieces from its
top or left end, the last one shorter (`edge_chunks`); a run breaks at a gate, a gap or what is still
being built, and two gate edges side by side are one double gate. A gate opens into the pen beside it
(`FarmOnMap._gate_opens`), sorted by its last post's foot shut and its hinge post's open
(`FarmGate`).

## Known limitations

- **NPCs keep off the whole land.** The map's `NavGrid` is built once at load and does not see fences
  built later, so `FarmOnMap` takes the whole land grid out of the townsfolk's routes
  (`NavGrid.block_area`); they walk round it. No door lies on it, so nobody needs to cross it.
- **Pens of any shape, chickens in rectangles.** A chicken only picks spots inside its pen's tiles,
  but it walks straight lines, so in an L-shaped pen it can cut across the inside corner.
- **Open gates let nothing out.** Chickens keep to their pen whatever the gate.
- **Eggs in the depot do not spoil.** Spoilage applies on the farm (pen and basket). The depot has
  no per-lot ageing.
- **Carried birds have nothing to eat or drink.** In the crate they go hungry and thirsty like a
  neglected flock and die in about two and a half days; let out in time, they are none the worse.
- **The herder is unseen** and is not an NPC on the map. He does his rounds at 8:00 and 16:00.
- **Costs are booked as miscellaneous expenses** in the depot, income as "Chicken Farm"; the farm's
  own reckoning is its ledger (above), not the depot's accounts or charts.
- **The ledger values, it does not sell.** The Eggs handed to the player count at the market's price
  that day, whatever they later fetch; the food at the price the day it left the stores, not what it
  was bought for.

## Next steps

- An NPC herder figure walking the farm (reuse `PenKeeper`'s walking with the farm's troughs and
  coop as targets).
- Gates the chickens can slip out of, like Flip.
- Draw the placeholders above. A rooster look (`chicken_look` parts) would also make breeding readable.
