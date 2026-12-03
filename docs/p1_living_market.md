# P1 · The living market: design

Status: **built and merged into `main`**. This is now the design record of the living market: the plan as approved, then what changed while it was built ("Built: what changed on the way") and after the first playtest. For how prices work today, read `pricing.md` first.

Progress: **P1.1 to P1.5 built** (demand, the outside world, production, 30 goods in chains, the full health report over 20 seeds × 50 years, and a minimal UI; see "Built: what changed on the way" at the end). The first playtest found that trading did not pay; prices and the fee were rebalanced ("After the first playtest", at the end). Still open: a second playtest (`TODO.md`). The phases are numbered P1.1–P1.5 so they don't clash with the roadmap's projects. Roadmap project P1 (`roadmap.md`), built on the sim core (`sim_core.md`). It replaced the placeholder economy (a random walk per good with `recover_volume()`) that came before it.

## Goal in one paragraph

The town's people eat, drink, dress and heat their homes. They buy all of it from the one market, with money earned from work, and the town's workshops make it from what other workshops make. When something is short the price climbs, and merchants bring it in from outside. When there is too much it falls, and the surplus is shipped out. How well each class gets what it needs sets its happiness, and happiness sets who moves in or out. The player trades in the same market: buying up the bread at ten in the morning leaves the poor without it at eleven.

## What stays, what goes

| Today (P0) | P1 |
|---|---|
| `price = walk_price × volume_factor(market_quantity / normal_quantity)` | `price = reference × volume_factor(stock / target_stock) × noise`, where `reference` is the good's outside price (times a well wish's shock). The volume factor and its constants stay as they are. |
| `walk_price`: a ±10 %-per-tick random walk inside a random corridor | A small mean-reverting noise (a few per cent). The corridor goes away. |
| `normal_quantity`: the starting stock | `target_stock`: `TARGET_STOCK_DAYS` (per good, as built `target_stock_days` in `goods.json`) of the town's daily demand, recomputed daily |
| `recover_volume()`: stock drifts back to normal | Removed. Stock changes only through trades: households, workshops, the outside world, the player. |
| Happiness: a random drift towards 70 | Moves towards a target set by need fulfilment, plus the existing crowding effect. No randomness. |
| Migration on average happiness | Unchanged (threshold 70, at most ±1 %/day, clamps per class) |
| Well wish: walk and corridor ×1.4 / ×0.6 for 5 days | The good's outside price ×1.4 / ×0.6 for 5 days, so the import and export lines move with it (open question 5) |
| A fixed starting price | The outside price follows a slow mean-reverting walk of its own (see "The outside world") |
| Player trades with slippage (`quote`) | Unchanged |

## Data

Everything with a balancing meaning lives in data files, each loaded and checked by `src/sim/data.py` with the same file / entry / field error messages as now. This table is the design; the fields as built differ in places (buildings have no wage or capacity of their own, the class's wage and the scenario's capacity stand in; needs have `wage_cap` and `elasticity`), and `sim_core.md`'s "Data files" is the reference for them.

| File | Holds |
|---|---|
| `assets/data/goods.json` | Per good, besides today's fields: `outside_price` (the long-run mean of the outside price), `outside_reversion` (share of its log deviation undone a day), `outside_volatility` (its daily log step), optional `outside_seasons` (`{season: factor}`), `transport_cost` (per unit), `import_limit` and `export_limit` (units a day; 0 means none), `target_stock_days`, `noise_sigma`, and `sold_at` (which booths carry it, see open question 11). `start_price` and `start_quantity` go: the price starts at `outside_price`, the stock at its target. |
| `assets/data/needs.json` | Per class: `base_income` (per head per day), `labour_share` (how many heads can take a job), and three tiers, `basic`, `comfort`, `luxury`, each listing `{good: units per head per day}`. Also the happiness weights per tier. |
| `assets/data/recipes.json` | As now, plus `building` (the building type that runs it). Amounts may be fractions (a tool wears out by 0.05 a batch). Several outputs make byproducts. |
| `assets/data/buildings.json` | Building types: `recipe`, `workers_class`, `wage` (per worker-day), `capacity` (batches a day at the start), `max_capacity`, `growth_cost` (money per batch of capacity), `working_capital` (cash kept before profits go to the owner) |
| `assets/data/scenarios/home_town.json` | Which workshops stand in the home town, their owner (`"town"`), capacity and starting cash. Other scenarios (a test town, P7's towns) are other files. |
| `src/config/constants.py` | Rules that are not per good or per class: market hours, happiness glide, savings cap, hysteresis rates, health thresholds. Each one has a comment. |

## The model

### Owners

```python
@dataclass
class Owner:
    id: str            # "town"; later "player", "dynasty:<name>"
    kind: str          # "town" | "player" | "dynasty"
    name: str
    cash: float
```

`SimState.owners` holds them. Every workshop names its `owner_id`. Nothing in the systems reads `kind`: the town's workshops run on the same functions a player's or a rival's will (pillar 1). The only owner in P1 is the town. Its cash is the town's treasury, which P6 will spend. The player's money stays in the `Depot` for now. P3 decides whether `Depot.money` becomes the player's `Owner.cash` (I recommend it does).

### Households (one per class)

`ClassState` gains `purse`, `employed`, and per tier yesterday's `fulfilment`.

- **Income, daily.** Unemployed heads earn `base_income` (all the work that is not simulated). Employed heads earn their workshop's `wage` instead, paid by the workshop (open question 7). Heads available for work: `labour_share × count`.
- **Budget, daily.** The day's income plus, when needs went unmet yesterday, up to `SAVINGS_RELEASE` of the savings.
- **Spending, in tier order.** The basic tier's goods are bought for all heads if the budget allows. If not, every good of the tier is bought at the same fraction. The rest of the budget goes to comfort, then to luxury.
- **Fulfilment per tier (0..1)** is what was actually received, weighted by value: units bought ÷ units wanted, averaged over the tier's goods with today's prices as weights. Two things lower it: an empty purse, and a market that had nothing left.
- **Savings cap.** Money left over is saved up to `SAVINGS_CAP_DAYS` of income. Anything above that leaves the town ("rents and dues paid outside"). This keeps the money supply bounded, and the health report tracks how much leaves.

### Workshops

```python
@dataclass
class WorkshopState:
    id: str
    owner_id: str
    building: str           # key into buildings.json, which names the recipe
    capacity: float         # batches a day it could run
    utilisation: float      # 0..1, the share of capacity it runs at
    cash: float
    input_stock: Dict[str, float]
    output_stock: Dict[str, float]
    workers: int
    busy_log: List[bool]    # hysteresis: the last GROWTH_WINDOW_DAYS, busy or not
    loss_log: List[bool]    # ...and the last SHRINK_WINDOW_DAYS, at a loss or not
```

- **Planning (daily).** The margin of one batch at today's prices is `(outputs × price − inputs × price − labour × wage) / costs`, counting byproducts as revenue. `utilisation` glides towards `clamp((margin − MARGIN_FLOOR) / (MARGIN_FULL − MARGIN_FLOOR), 0, 1)` at `UTILISATION_GLIDE` a day. The day's batches are `capacity × utilisation`, limited by the workers available, by cash for inputs and wages, and by inputs on the market.
- **Running (hourly, in market hours).** Each hour runs its share of the day's batches: it buys inputs from the market, makes outputs, and sells them into the market. Wages are paid at the end of the day, out of the workshop's cash, into the workers' class purse.
- **Capacity, with hysteresis** (`pricing.md` §9):
  - **Growth:** after `GROWTH_BUSY_DAYS` (14) busy days within the last `GROWTH_WINDOW_DAYS` (21) (wanting utilisation ≥ 0.9 and able to plan it) and with enough cash, capacity grows by `GROWTH_STEP`, paid in money to the outside. P3 makes this materials. (As built since P1.4: a window, not an unbroken run; see "P1.4".)
  - **Shrinking:** after `SHRINK_LOSS_DAYS` (42) unprofitable days within the last `SHRINK_WINDOW_DAYS` (56), capacity shrinks by `SHRINK_STEP`, slower than growth, down to 0. The building stays, so the workshop can come back. A trade beaten down to nothing therefore takes long to return.
- **Profits.** Cash above `working_capital` goes to the owner each day. A workshop short of cash runs less. It never borrows in P1.
- **Workers** come from the class in `workers_class` (Poor or Commons), as far as that class has heads free for work. (As built: shared by workers wanted × margin when short; see "Hiring" under "P1.4".)

### The market

There is one stock pool per good (`GoodState.stock`, a float, see open question 2). The pool is not an owner. It is the town's market place, where everyone trades at the posted price:

- **Households and workshops** trade in hourly slices during `MARKET_HOURS` (06:00–18:00, so 12 slices; as built `MARKET_OPEN_HOUR` to `MARKET_CLOSE_HOUR`). In each slice, every buyer's and seller's order for a good is added up. The *net* order is executed once, and everyone in the slice pays or receives that net order's average price (`quote` of the net quantity ÷ quantity). When the stock cannot meet the buys, every buyer gets the same fraction (pro rata, see open question 3). *As built, buyers and sellers are not netted: in each slice a good's buyers (households and workshops) clear together at one price, then the workshops run and the merchants buy their outputs at another, and the merchants import and export last (`pricing.md` §4, `sim_core.md` "Tick order").*
- **The player** trades whenever a booth is open, unit by unit with slippage, exactly as today. The player's orders are not batched.
- **Price.** `reference` is the good's current outside price (below) times a running well wish's shock; noise is a mean-reverting factor stepped every price tick (`n ← n·ρ + N(0, σ)`, `noise = exp(n)`, clamped to ±`NOISE_CLAMP`, as built `PRICE_NOISE_CLAMP`), drawn from the sim's generator. The chart keeps a point per price tick. Within a day, prices now move through the slices' trades and the player's.
- **Target stock.** `target_stock = target_stock_days × daily demand`, where daily demand is households' wanted units plus workshops' planned inputs, recomputed daily. It is smoothed (`TARGET_GLIDE`, as built `TARGET_STOCK_GLIDE`), so a lean day does not swing it.

### The outside world

**The outside price moves.** Each good's outside price follows a slow mean-reverting walk in logs, stepped on the day tick from the sim's generator:

```
x ← x · (1 − outside_reversion) + outside_volatility · N(0, 1)
outside price = outside_price (the mean) × season factor × exp(x)
```

With a reversion of 0.03 and a volatility of 0.03 a day, it strays about ±12 % and halves a deviation in about three weeks: trends a player can read over weeks to months. The optional `outside_seasons` factors work like the needs' (open question 10): one factor per season, blended smoothly between the seasons' middles, so a season's turn shows no jump. The runner's CSVs record the outside price. P7 replaces this walk with the other towns' own markets.

**A well wish shocks the outside price.** For the wish's `WELL_WISH_DURATION_DAYS`, the good's reference is its outside price × (1 ± `WELL_WISH_SHOCK_FACTOR`). The import and export lines move with it, so merchants follow the new level instead of undoing it, and the local price settles there as stock adjusts. A second wish while one runs multiplies in and restarts the count. When it ends, the reference is the outside price again.

Merchants act in every slice, after the households and workshops:

- **Import** when the price is above `outside_price + transport_cost`: enough to bring the price back to that line, at most the slice's share of `import_limit`. They are paid `outside_price + transport_cost` per unit, and that money leaves the town.
- **Export** when the price is below `outside_price − transport_cost`, the same way in reverse, at `outside_price − transport_cost`. That money enters the town.
- **Effect.** The local price is held between the import and export lines, except when a daily limit binds. Since the volume factor is 1.0 between 90 % and 110 % of the target, a good with a 15 % transport cost floats between about 74 % and 139 % of its target stock.
- **Import-only goods** (Spices, Wine, Iron; see open question 13) have no recipe. As built, only Spices also has `export_limit` 0; merchants may ship a glut of Wine or Iron back out. An `import_limit` of 0 makes a good local-only.
- P7 replaces "outside" with the other towns, each running this same sim on a weekly tick, linked by these same import and export rules.

### Money

**The market place holds no money, by construction.** The stock in it belongs to the merchants. Buyers (households, workshops, the player) pay the merchants, and sellers (workshops, the player) are paid by them, at the posted price. The merchants pay the outside price and the transport for what they import, and get the outside price less the transport for what they export. Transport is borne by the merchants out of the margin between the lines, and by buyers through the price, never by the pool.

The town's money (purses, workshops' and owners' cash; the player's stays in the game's `Depot`) therefore changes each day by exactly what crosses its border: base income created, minus the savings leak, minus money paid to builders for growth, minus payments to the merchants, plus payments from them (`TownMoney`). The `market_balance` is whatever those flows don't explain, and the health report fails unless it is zero within float tolerance. The merchants' own book (sales, purchases, import cost, export revenue, transport) is recorded for analysis. It lies outside the town.

### Happiness and migration

- **Target, per class.** `target = 100 × (w_basic·f_basic + w_comfort·f_comfort + w_luxury·f_luxury)`, using yesterday's fulfilment and per-class weights from `needs.json`. For example, the Poor weigh 0.75 / 0.20 / 0.05 and the Nobility 0.30 / 0.40 / 0.30, so nobles without luxuries are unhappy and the poor are content with bread and beer.
  - **Hunger:** a basic fulfilment below `HUNGER_THRESHOLD` (0.6) takes `HUNGER_PENALTY` more points.
  - **Crowding:** the bonuses and penalties work as today, shifting the target.
- **Glide.** Each hour, happiness moves `HAPPINESS_GLIDE` (0.05, today's reversion) of the way towards the target.
- **Calibration.** Full basic and comfort with half the luxury should land at about 75 for every class, a little above the migration threshold of 70, so a well-supplied town grows slowly.
- **Migration** is unchanged.

## Goods (15 → 30)

New goods are marked **new**. Raw goods are made by labour-only recipes ("primary" workshops: a farm, a fishery, a quarry). Fields stay cosmetic, as the roadmap decides: a farm's output does not follow the crops on the map.

| Tier | Good | Made by (recipe: in → out) | Notes |
|---|---|---|---|
| raw | Wheat | farm: labour, Tools 0.02 → 10 | |
| raw | **Flax** | farm: labour, Tools 0.02 → 6 | |
| raw | Wool | sheep farm: labour → 4 | |
| raw | **Livestock** | pasture: labour → 2 | the butcher's input |
| raw | Fish | fishery: labour, Tools 0.01 → 8 | |
| raw | Wood | forester: labour, Tools 0.02 → 12 | also firewood (a basic need) |
| raw | **Clay** | clay pit: labour → 10 | |
| raw | Stone | quarry: labour, Tools 0.05 → 6 | no local demand until P3 builds; it exports |
| raw | Salt | salt works: labour → 5 | |
| raw | Herbs | herb garden: labour → 4 | |
| import | Iron | — | no mine near town |
| import | Wine | — | no vineyards |
| import | **Spices** | — | luxury |
| 2 | **Flour** | mill: Wheat 10 → Flour 9 | |
| 2 | **Charcoal** | charcoal burner: Wood 6 → Charcoal 2 | |
| 2 | Hide | (butcher's byproduct) | |
| 2 | **Tallow** | (butcher's byproduct) | |
| 2 | **Leather** | tannery: Hide 2, Salt 0.5 → Leather 2 | |
| 2 | **Cloth** | weaver: Wool 3 → Cloth 2 | |
| 2 | Linen | linen weaver: Flax 3 → Linen 2 | |
| 3 | **Bread** | bakery: Flour 4, Wood 1 → Bread 12 | |
| 3 | Beer | brewery: Wheat 5, Wood 1 → Beer 4 | ale, brewed from wheat |
| 3 | Meat | butcher: Livestock 1 → Meat 4, Hide 1, Tallow 2 | byproducts |
| 3 | **Salted Fish** | salter: Fish 4, Salt 1 → Salted Fish 4 | |
| 3 | **Garments** | tailor: Cloth 2, Linen 1 → Garments 2 | |
| 3 | **Shoes** | cobbler: Leather 1, Tools 0.02 → Shoes 2 | |
| 3 | Candle | chandler: Tallow 2 → Candle 6 | |
| 3 | Pottery | potter: Clay 4, Wood 1 → Pottery 4 | |
| 3 | **Tools** | smith: Iron 2, Charcoal 2, Tools 0.05 → Tools 2 | wears out in other recipes |
| 3 | **Furniture** | joiner: Wood 4, Tools 0.05 → Furniture 1 | |

The recipe amounts are first guesses that set the shape of each chain. P1.2 calibrates them so that each workshop is profitable at outside prices with some slack.

### Baskets

The units are trade units (a sack, a cask, a bolt), so they are small per head per day. These are first guesses. P1.1 calibrates them so that at outside prices each class's basic tier costs about 60 % of its income and basic plus comfort about 90 %.

| Class (income/head/day) | Basic | Comfort | Luxury |
|---|---|---|---|
| Poor (0.5 g) | Bread, Beer, Wood | Salted Fish, Garments, Shoes | Meat, Candle |
| Commons (1.0 g) | Bread, Beer, Wood, Salted Fish | Meat, Garments, Shoes, Candle, Pottery | Wine, Linen |
| Middling Sort (2.5 g) | Bread, Beer, Wood, Meat | Fish, Garments, Shoes, Candle, Pottery, Linen, Herbs | Wine, Furniture, Spices |
| Nobility (10 g) | Bread, Meat, Wine, Wood | Fish, Garments, Shoes, Candle, Linen, Furniture, Herbs | Spices, Wine (more), Furniture (more) |

What only workshops use (Wheat, Flour, Flax, Wool, Livestock, Clay, Charcoal, Iron, Hide, Tallow, Leather, Cloth, Tools, Salt) has demand only through them. Stone has none until P3, so its price sits at the export line.

**P1.1's stand-ins.** P1.1 runs on today's 15 goods, so the baskets use the nearest good there is: Wheat for Bread, Fish for Salted Fish, Linen for Garments, Hide for Shoes. `needs.json` names goods, so P1.3 swaps them by editing data only.

Example `needs.json` entry:

```json
{"class": "Poor", "base_income": 0.5, "labour_share": 0.6,
 "happiness_weights": {"basic": 0.75, "comfort": 0.2, "luxury": 0.05},
 "basic":   {"Bread": 0.12, "Beer": 0.02, "Wood": 0.04},
 "comfort": {"Salted Fish": 0.02, "Garments": 0.003, "Shoes": 0.003},
 "luxury":  {"Meat": 0.01, "Candle": 0.01}}
```

## Tick order

Fixed and deterministic: classes in `needs.json` order, goods in `goods.json` order, workshops by id.

| Tick | Systems, in order |
|---|---|
| **day** (00:00) | 1. Workshops pay yesterday's wages; owners take profits above working capital. 2. Purses get base income; the savings leak. 3. Yesterday's fulfilment → happiness target per class. 4. Migration (as today), then `employed` is reassigned. 5. Target stock per good from yesterday's demand. 6. Workshops plan: margin → utilisation → today's batches; capacity hysteresis. 7. Households plan: budget → wanted units per tier. 8. Well-shock countdown; daily records; events. |
| **hour**, inside `MARKET_HOURS` | 1. Workshops run the slice's batches (buy inputs, make outputs, sell). 2. Households buy the slice's share, tier by tier. 3. Each good's net order clears. 4. Merchants import and export. |
| **hour**, every hour | Happiness glides towards its target. |
| **price tick** (30 min) | Noise step; chart point. |
| week, season, year | Nothing yet (see open question 10 for seasonal demand) |

The player's trades fall between ticks, when the game calls `Good.buy` / `Good.sell`. A slice that comes after a player's purchase sees the stock the player left.

## Health metrics (P1.4)

`python -m src.sim.health runs/<name>` reads a run's CSVs and checks:

| Check | Fails when | Starting threshold |
|---|---|---|
| Price stuck at a clamp | any good's volume factor at `MARKET_VOLUME_FACTOR_MIN` or `_MAX` for more than N consecutive days | N = 14 |
| Price far from outside | any good's price outside [0.5, 2] × `outside_price` for more than N days | N = 28 (warning) |
| Hunger | any class's basic fulfilment below X for more than N consecutive days | X = 0.6, N = 7 |
| Poorly supplied | any class's mean basic fulfilment over the run below X | X = 0.9 (warning) |
| Money supply | total money (purses + workshop cash + owners) over the last 10 years outside [1/3, 3] × its median | — |
| Bad numbers | any NaN, negative stock or negative purse | always |
| Population | total outside [0.5, 1.2] × start, or a trend over the last 10 years above X %/year | X = 2 |
| Happiness | any class's mean outside [50, 90] | warning |
| Workshop cash | any workshop with negative cash for more than N consecutive days | N = 56 (two seasons) |
| Dead workshop | any workshop at utilisation 0 for more than a year | warning |
| Structural shortage | any good importing at its limit on more than X % of days | X = 50 (warning) |
| Market balance | any day's `market_balance` not zero within float tolerance (the market place holds no money) | 1e-9 of the money supply |
| Tradability (warning, no threshold yet) | per good, the median over the run of (30-day max − min price) / price, and the share of days that range on a 100g lot (whole units at the day's price, at least 1) beats twice its round trip (the fee and slippage both ways) | — |

**Built** (`src/sim/health.py`): every row of the table, plus the warnings for a town that should run slightly short (comfort and luxury bands, goods run short; see "Calibration target" below). How the rows were read where the table left room is under "P1.4" in "Built: what changed on the way".

The report is a line per check for a run (`python -m src.sim.health runs/<name>`), and `python -m src.sim.sweep` runs 20 seeds × 50 years in parallel and writes the table over them (`runs/sweep/summary.md` and `summary.csv`). The result is under "P1.4" below.

**Speed target:** 50 years (1,400 days, 16,800 slices) under 30 s. Met: about 6 s with the 30 goods. Clearing nets one order per good per slice (about 30 goods × 12 slices a day) instead of summing units, so the cost does not grow with volume.

## Same rules for everyone

- Workshops know their `owner_id`, never their owner's `kind`. Growth, shrinking, wages and profit-taking are the same functions for any owner.
- The town has no subsidy, no free inputs and no first claim on stock. Its only special trait is that it is the only owner so far.
- Households and the player are not owners but buyers. Rationing is pro rata among all buyers in a slice. The player is the one exception, trading between slices.

## Saving

`sim_version` 2:

- Each good gets `stock` (from `market_quantity`), `target_stock`, `noise`, `shock`, `shock_days`, and daily demand/supply counters. `walk_price`, the corridor and `base_price` go.
- Each class gets `purse`, set from 5 days of income, and fulfilment, set to 1.
- Owners and workshops are seeded from `scenarios/home_town.json`.
- Migration from version 1 fills the missing state from these defaults. Prices jump to the new model on loading (see open question 9).
- The P0 goldens are replaced by goldens of the living market, regenerated at each phase (as built: two seeds, on a frozen copy of the data in `tests/sim/golden/data/`). The determinism and no-pygame tests stay.

## Phases (after approval)

Numbered P1.1–P1.5 so they don't clash with the roadmap's projects (P3 is plots and workshops, not this project's third phase).

- **P1.1 Demand and the outside world** (built; developed together with P1.2 on `p1-living-market`), on today's 15 goods with stand-in baskets: needs, purses, base income, consumption, imports and exports, the new price rule, happiness from fulfilment. `recover_volume` and the drift go. With no production yet, all supply comes from imports, so prices sit at the import line. That is expected, and P1.2 brings local supply below it.
- **P1.2 Production** (built): owners, workshops, recipes with byproducts, wages, employment, margin-driven output, capacity hysteresis, and the home-town scenario.
- **P1.3 Goods to 30** (built): data, chart colours, placeholder icons (`<good>_30.png`), `sold_at` booths, licences per guild, placeholder contract texts, and baskets swapped from stand-ins to the real goods.
- **P1.4 Runner and health** (built): the CSVs above, `src.sim.health` with all its checks, and 20 seeds × 50 years with `src.sim.sweep`, reported (see "P1.4" in "Built: what changed on the way").
- **P1.5 Minimal UI** (built; see "P1.5" in "Built: what changed on the way"):
  - The town hall's population stats show fulfilment per class and tier.
  - The market view shows daily demand and supply per good.

Then a playtest (done: "After the first playtest") and the merge (done); a second playtest is still open.

## Open questions

All decided: the recommendations were accepted as written, except question 5 (changed, see there). Added in review: the outside price moves (see "The outside world").

1. **Daily or hourly trading?** The roadmap says production and consumption run per day. **Recommendation: plan daily, trade in hourly slices during market hours.** That is what makes the player's 10 o'clock purchase leave the poor short at 11, and it keeps prices moving during the day. The cost is 12 netted orders per good a day.
2. **Stock as float or int?** Per-head amounts are fractions. **Recommendation: float internally.** The UI shows whole units, and the player's trades stay whole.
3. **Rationing when stock runs short in a slice.** **Recommendation: pro rata among all buyers.** The alternatives are fixed priority (the poor last, or first) or first come, first served (unfair by id order).
4. **One price per slice for everyone (the net order's average) or slippage for each agent?** **Recommendation: one price per slice.** It is fair, cheap, and order-independent. The player keeps per-unit slippage, because the player trades alone.
5. **Well wish.** **Decided: the shock applies to the good's outside price (the reference) for the wish's duration**, so the import and export lines move with it and merchants do not undo it. `WELL_WISH_SHOCK_FACTOR` stays as it is.
6. **Fixed baskets or substitutes (bread or salted fish as "food")?** **Recommendation: fixed baskets in P1.** Substitution groups would be a later, optional field in `needs.json`.
7. **Employment.** **Recommendation: a job replaces base income with the wage.** Jobs then matter only when the wage beats base income. Adding wages on top of base income would make every job pure money creation.
8. **Where surplus money goes.** **Recommendation: purses above `SAVINGS_CAP_DAYS` leak out.** The town's treasury collects workshop profits, is reported, and is not checked for bounds until P6 spends it.
9. **Old saves.** Prices jump to the new model on the first load. **Recommendation: accept the jump** (dev saves only), log it, and keep the old price history.
10. **Seasonal demand (more firewood and candles in winter).** The roadmap keeps seasons cosmetic for *production* only. **Recommendation: allow an optional per-season factor on a need in `needs.json`, used for Wood and Candle.** It is cheap and visible.
11. **Booths for new goods.** `Market.get_trade_options` parses booth names ("Wine & Beer Market"). **Recommendation: a `sold_at` list per good in `goods.json`** (Bread and Flour at the Wheat Market, Salted Fish at the Fish and Salt markets, ...), which `get_trade_options` also reads. No Tiled work is needed. New booths can come later.
12. **Fractional recipe amounts** (tool wear) change P0's schema, which requires whole units. **Recommendation: allow numbers > 0.**
13. **Import-only goods.** **Recommendation: Iron, Wine and Spices are import-only, and Stone has no local demand until P3.** Iron is the one that matters: the tools chain then depends on trade.
14. **P1.1 without production** leaves prices at the import line for a phase. **Recommendation: accept it.** The alternative, a temporary "hinterland supply" curve, would be thrown away in P1.2.
15. **Market depth.** At the start, stock equals its target (`target_stock_days` × demand, about 14 days). Wheat would hold about 1,000 units instead of today's 5,000. The player's 100g then visibly moves a staple's price, which is the point of "the player's trades matter". **Recommendation: 14 days for staples and 30 for durables.** Calibrate in P1.1 so that the starting player (100g) moves a staple by about 5 %, not 50 %.
16. **The player's money and P3.** **Recommendation: leave `Depot` as it is in P1**, and turn `Depot.money` into the player's `Owner.cash` when P3 lets the player own a workshop.

## Risks

- **Calibration is the work.** Baskets, incomes, wages, recipe yields and transport costs must line up so that every chain is profitable somewhere between the import and export lines. P1.4's health report is how that is judged, and the first runs will fail it.
- **Positive feedback.** More people means more demand, which means more workshop profit and more jobs, which means more income, more happiness, and more people. The population clamps (0.4–1.2 × base) and the crowding penalty hold it, so they stay.
- **Charts.** With the walk reduced to noise, the price charts get calmer. Their life now comes from real shortages and gluts, which P1.5 makes visible in numbers; on the map they show nothing yet (`roadmap.md`, "Known issues and loose ends").

## Built: what changed on the way

Decisions taken while building P1.1 to P1.3, beyond the ones above.

**P1.1**
- Merchants judge the market by its stock, not by the noise: they compare `reference × volume_factor` with the lines. Reacting to the noise made them buy on every upward wobble and sell into the next dip, a loss on every swing.
- Saves from P0 keep each good's stock as a share of its new target (as scarce or glutted as it was), not its units. P0's "normal" volumes were thousands, so moving the units loaded every old save as a glut at the price floor.

**Before P1.2 (review changes)**
- Crowding is measured against each class's share of the housing (`ClassState.capacity`), not against the starting head count, so a town at its starting size (80 % full) is not penalised. Migration's min/max clamps still measure against the starting head count (open question below).
- The market place holds no money (see "Money"). The `market_balance` check is exactly zero, and the tradability measure is reported (`python -m src.sim.health`).

**P1.2**
- **Owners settle with their workshops daily.** An owner tops each workshop's cash up to its working capital out of its own cash, and takes whatever is above it. Without the top-up, a workshop that had spent its cash on growth planned zero batches, never earned again, and stayed dead.
- **Surplus.** Each owner's `surplus_to` (data, in the scenario) decides what it does with its cash:
  - `keep`: it keeps all of it.
  - `townsfolk`: cash above its `reserve` is paid to the classes per head.
  - `treasury_with_tribute` (the town, decided in review): it keeps its profits up to `TREASURY_CAP_DAYS` of its average net income (profits less top-ups, smoothed by `TREASURY_INCOME_GLIDE`), or its reserve if that is more. Anything above leaves town as tribute to the lord, counted in the border flows (`TownMoney.tribute`, `town_daily.csv` `money_tribute`) like the households' savings leak. P6 will spend the treasury.
- **Hiring is pro rata.** When a class has fewer free hands than its workshops want, each gets the same share, as buyers do in a short market. Hiring in id order gave the first farm every poor worker and the forester none. (Replaced in P1.4 by hands shared by workers wanted × margin; see there.)
- **Wages move with the demand for hands** (decided in review). Each class has one wage (`ClassState.wage`), paid by every workshop hiring from it; buildings have no wage of their own any more.
  - Each day the tension, how far the workers wanted overshoot the class's free hands (within ±1), moves the wage `WAGE_GLIDE` × tension of the way towards `wage_cap` (in `needs.json`) when hands are short.
  - It moves the same of the way down towards the class's base income when hands are spare.
  - So it stays between the two. Margins, and so how hard workshops run, follow it.
- **A busy day** needs the workshop to *plan* near its capacity, not just to want it. Otherwise workshops without workers grew to their maximum.
- **No output stock.** A workshop sells what it makes in the same slice. It keeps an input stock (bought, not yet used), so a recipe with several inputs can run when they arrive at different rates.
- **Recipes** have no `days` field any more (capacity is in batches a day), and amounts may be fractions.
- **Scenario** (`assets/data/scenarios/home_town.json`): eleven town-owned workshops on today's 15 goods (farms, forester, herb garden, sheep farm, fishery, cattle farm with hides as a byproduct, salt works, quarry, brewery, pottery). Iron, Wine, Linen and Candle stay imported until P1.3's chains.
- **Calibration.**
  - Wages just above base income: Poor 0.7, Commons 1.15.
  - Base income trimmed, because part of the "unsimulated" work is now simulated: Poor 0.45, Commons 0.9, Nobility 11.
  - Larger luxury tiers. Some of the nobility's wine moved from basic to luxury.

**Migration's floor and ceiling** (decided in review) measure against each class's share of the housing too: 0.3–1.05 × housing. Crowding and needs, not the clamp, now set the town's size: it settles at about 100 % of its housing (597–601 of 599 places, 10 seeds × 50 years).

**Calibration target** (decided in review): without the player, the town should run slightly short. The health report warns unless each class's mean comfort fulfilment lies in 0.80–0.95 and its luxury fulfilment in 0.30–0.70, and at least 3 goods run out of stock on more than 5 % of days.

**Price-sensitive demand** (decided in review, built; open question 17):
- **The rule.** Above a good's outside price, a class buys `basket × (price / outside price) ^ −elasticity` of it, and never more than its basket when the good is cheap. The elasticity is per tier and class in `needs.json` (basic 0.1, comfort 0.5, luxury 1.2; the poor's comfort 0.8), with an optional per-good override.
- **Spending.** Money not spent because a class bought less stays in the day's budget for the next tier.
- **Fulfilment** still counts against the whole basket, so dearness lowers happiness.

**Calibration result, with price-sensitive demand** (10 seeds × 50 years):
- **Bands:** every class lies inside both. Comfort is 0.93–0.94 and luxury 0.36–0.67 (Poor 0.66, Commons 0.42, Middling Sort 0.34–0.36, Nobility 0.67); basic is 0.98–0.99, never below 0.95 on any day.
- **What did it:** price-sensitive demand, the poor's comfort elasticity of 0.8, and import limits near the average imports for wood (30 a day), wine (24), linen (18) and candles (14). Their winter peaks now raise their prices, and the town buys less.
- **Stock-outs: none.** In a market that rations by price, a good runs out only when its stock falls below one slice's orders, and the rising price stops that from happening. Wood falls to 4 % of its target at 3× its outside price and still does not run out. Tightening supply further (shorter target stocks, imports of wood, fish, beer and meat capped at their average) only added days at the price ceiling (runs of up to 10 days, 330–400 days per run beyond 2× the outside price) and still no stock-outs, so it was reverted. Open question 18.

**P1.4** (the health report)
- **Every check is one `Finding`**: ok, or its severity (fail or warn), a headline number and a line naming the worst offender and its days. The checks register themselves in `health.CHECKS`, in report order, so the run's report and the sweep's table share them.
- **How the table's rows are read** where it left room:
  - **Price far from outside:** "for more than N days" means N days *running*, as for the clamp, hunger and workshop cash. The report adds the share of all days beside it.
  - **Money supply:** the last 10 years against the median of the *whole* run, so both a slow drift and a late collapse show.
  - **Population:** against the first recorded day (after the days run ahead, `MARKET_PRESIMULATION_DAYS`), and the trend as a least-squares slope over the last 10 years, as a share of their mean a year, either way.
  - **Dead workshop:** a day it ran under 1 % of its capacity (`done_yesterday`), not "utilisation 0", which the glide never reaches. A workshop that plans but never gets its hands or inputs is as dead as one its margin gave up on. "A year" is the game's, 28 days.
  - **Structural shortage:** a day counts when the merchants brought at least 95 % of the good's `import_limit`, read from the run's `meta.json`. Only goods with a limit count.
  - **Bad numbers** also catch a negative head count. A negative stock, purse or count must be below −1e-9 (float dust is not a bad number). Workshop debt is not a bad number: it has its own check.
- **`python -m src.sim.sweep`** (`src/sim/sweep.py`) runs the seeds in parallel processes (one per CPU), applies every check to each, and prints and writes the table: per check, ok / warn / fail counts, the median and the worst seed's number; a grid of every check per seed; the worst case of every check that missed; and the tradability per good over the seeds. It exits with 1 if any seed fails a check. With `--reuse` it checks runs already written, without simulating them again.

**P1.4 result: 20 seeds × 50 years** (1,000 game years in 23 s on 16 cores; `python -m src.sim.sweep`). The first sweep, before the changes below:

| Check | Kind | ok | warn | fail | Median | Worst |
|---|---|---:|---:|---:|---:|---:|
| Market balance | fail | 20 | | | 7e-16 | 9e-16 of money |
| Bad numbers | fail | 20 | | | 0 | 0 |
| Price at clamp | fail | 20 | | | 0 days | 0 days |
| Price far from outside | warn | 20 | | | 7 days | 11 days (Wood at 2×) |
| Hunger | fail | 20 | | | 0 days | 0 days |
| Poorly supplied | warn | 20 | | | 0.976 | 0.975 (Poor) |
| Money supply | fail | 20 | | | 1.10× | 1.14× |
| Population | fail | 20 | | | 1.11× | 1.12× (of 533; about 590 of 599 places) |
| Population trend | fail | 20 | | | 0 %/year | 0.05 %/year |
| Happiness | warn | 20 | | | | (class means 66–73) |
| Workshop cash | fail | 20 | | | 0 days | 0 days |
| Dead workshop | warn | | 20 | | 1,259 days | 1,365 days (quarry) |
| Structural shortage | warn | | 20 | | 81 % | 83 % of days (Wood) |
| Comfort band | warn | 17 | 3 | | | Nobility 0.95+ |
| Luxury band | warn | 17 | 3 | | | Poor 0.29 |
| Goods run short | warn | 20 | | | 9 goods | |

No seed failed a check, but two warnings came on every seed: Wood imported at its limit (81 % of days, 1.47× its outside price) and the charcoal burner idle. The diagnosis, from `workshops_daily.csv`:
- **Not capacity, cash or inputs.** The forester stayed at 5 of its `max_capacity` 12 for 50 years on every seed; its working capital paid for 14 batches a day; a batch takes 0.02 Tools.
- **Labour.** Its margin was 1.05 (it wanted full utilisation on 99.9 % of days), but the poor's 88 hands were all employed: eight workshops wanted about 30 % more than there were, so pro rata hiring gave each 77 %.
- **So it was never busy.** A busy day needs it to *plan* 0.9 of its capacity after the hiring cut; at 0.77 it was busy on 6 % of days, never 14 in a row, and never grew.
- **The wage could not move hands.** The poor's wage sat at its cap (1.00 of 1.0); at that wage every poor workshop still cleared `MARGIN_FULL` (the farms at 0.39), so none gave hands up, and pro rata ignored that the forester earned 2.7 times the farms' margin.
- **Charcoal was thin by its recipe.** 6 Wood into 2 Charcoal earned +0.20 at outside prices (the wage at its cap) and −0.03 with Wood at its import line.

What-ifs (10 seeds × 50 years, in memory): a higher poor wage cap moved Wood only to 1.32× and pushed the poor's luxury out of its band; staffing the best-paying work first brought Wood to 1.17× but starved the farms, sheep, herbs and mill for over a year; sharing hands by workers wanted × margin brought Wood to 1.27× and starved nobody. Decided in review:

- **Hiring by workers wanted × margin, a stand-in** (`production.share_hands`). When a class has fewer hands than its workshops want, they are shared in proportion to workers wanted × margin (at least `HIRING_MARGIN_FLOOR`, so a workshop at a loss still gets a few), and what one cannot use goes round again to the rest. Nobody is first in line, but the work that pays best draws the most hands. It stands for what really moves workers, pay: a profitable workshop can offer more. **P3 replaces it with explicit wage offers per workshop**, so a player's workshop can outbid the town's farms for hands (`roadmap.md`, P3). It reads the margin, never the owner, so it keeps "same rules for everyone".
- **Growth and shrinking count days in a window**, not an unbroken run: growth after `GROWTH_BUSY_DAYS` (14) busy days within the last `GROWTH_WINDOW_DAYS` (21), shrinking after `SHRINK_LOSS_DAYS` (42) days at a loss within the last `SHRINK_WINDOW_DAYS` (56). With prices swinging with the seasons, one slack day reset the old count. Each change clears its log (`WorkshopState.busy_log`, `loss_log`), so the next needs a window of its own. Saves from before keep their workshops and start with empty logs.
- **Every recipe can run flat out at outside prices on the cheapest labour.** At the goods' outside prices and its class's base income, each building's recipe earns at least `MARGIN_FULL`; else it can never run at full capacity, whatever the town's prices do, which is a bug in the data. The health report warns of it (`recipe margins`), and `tests/sim/test_data.py` holds the game's data to it. The rule takes base income, not the wage cap: at the cap (where the poor's and commons' wages sit) 20 of 25 recipes earn less, and most commons workshops still run at 60–90 %, because a town's prices are not the outside ones (local inputs come cheaper, imported outputs dearer). It flagged the mill (+0.24) and the bakery (+0.29).
- **Recipes.** Charcoal is burnt from 4 Wood instead of 6 (+0.93 at base income, +0.64 at the cap), the mill makes 10 Flour of 10 Wheat instead of 9 (+0.38), and the bakery 13 Bread instead of 12 (+0.40).

**After them** (20 seeds × 50 years; `python -m src.sim.sweep`): no seed fails a check.

| | Before | After |
|---|---|---|
| Wood against its outside price | 1.47× | 1.27× |
| Wood imported at its limit | 81 % of days | 22 % |
| Forester capacity after 50 years (of 12) | 5.0 | 9.7 (8.9–10.7) |
| Charcoal burner utilisation (median) | 0.05 | 0.95 |
| Charcoal against its outside price | 1.12× | 0.98× |
| Workshops idle over a year (seeds of 20) | charcoal burner 20, quarry 20, smithy 7, salt works 4, joiner 3, weaver 1, tannery 1 | quarry 20, smithy 8, joiner 6, salt works 6, weaver 5, cobbler 1, tannery 1 |
| Poor: wage, share of the workers wanted given | 1.00, 77 % | 1.00, 59 % |
| Commons: wage, share given | 1.65, 95 % | 1.70, 91 % |
| Basic fulfilment per class | 0.98 | 0.98–0.99 |
| Comfort | 0.94–0.95 | 0.94–0.95 (band missed by a hair on 3 seeds) |
| Luxury (Poor, Commons, Middling Sort, Nobility) | 0.32, 0.57, 0.35, 0.61 | 0.40, 0.66, 0.37, 0.62 (all in band on every seed) |
| Wine imported at its limit | 44 % of days | 64 % |

- The structural shortage warning now names **Wine** (import-only; at its limit on 64 % of days, more since the town is richer), not Wood.
- The **smithy** is the thinnest recipe (+0.30 at base income, +0.20 at the cap) and is idle for over a year on 8 seeds; the joiner, salt works and weaver have month-long slumps on 5–6.
- The **poor** are still short of hands (59 % of the workers wanted, as the forester grew), so their wage stays at its cap.

## Open questions after P1.2

17. **Price-sensitive demand.** Decided and built (see "Price-sensitive demand" above).
18. **What "running short" means in a market that rations by price.** Decided: the days a class bought less than its whole basket of a good, for any reason (price or an empty market); at least 3 goods on more than 5 % of days, a warning. With price-sensitive demand this is met easily: any good priced above its outside price is bought a little short every day, so 10–15 goods count, most of them on every day. Sharpened in review: a day counts when some class bought less than 90 % of its basket of the good.

**P1.3** (the new goods; decided in review)
- **30 goods.** Flax, Livestock, Clay, Spices, Flour, Charcoal, Tallow, Leather, Cloth, Bread, Salted Fish, Garments, Shoes, Tools and Furniture are new.
  - The chains: wheat → flour → bread; livestock → meat, hides and tallow (byproducts) → leather → shoes, and tallow → candles; wool → cloth, and flax → linen → garments; wood → charcoal, with iron → tools, which wear out in the wheat farms, forester, fishery, quarry, smithy, cobbler and joiner (the flax field, unlike the design's table, uses none); fish and salt → salted fish; clay and wood → pottery; wood and tools → furniture.
  - 25 recipes, 25 building types, and 26 town workshops in `home_town.json`. Spices, Wine and Iron are import-only.
  - The baskets name the real goods now: Bread, Salted Fish, Garments, Shoes and Spices replace their stand-ins.
- **Every list of goods comes from `goods.json`.** The depot's accounts, the quick-trade quantities, the dropdowns, the licence overview and the booths all read it, and `constants.py` keeps no per-good lists.
- **Licences per guild.**
  - Each good's `license` names its licence: the head good's own name, or a chain's head for the rest. Flour and Bread go under Wheat, Cloth and Garments under Wool, Leather and Shoes under Hide, Charcoal and Tools under Iron, Tallow under Candle, Salted Fish under Fish, Furniture under Wood, Clay under Pottery, Livestock under Meat and Flax under Linen. Spices has its own.
  - The head good sets `license_fee` (per season) and `starting_license_seasons`, which used to be `SEASONAL_CONTRACT_FEES` and `STARTING_LICENSES`.
  - Licence checks (`Depot.has_license`, through `Depot.license_of`), the overview and saves work by licence. The overview lists the licences and names the other goods each covers.
  - Old saves keep their licences, as each existing good kept its own. Only Spices got new (placeholder) contract texts.
- **Booths.** A good's `sold_at` lists the market booths that carry it beyond those named after it (`Market.SOLD_AT`, filled by the game): for example Flour and Bread at the Wheat Market.
- **The top bar** shows the pinned goods (right-click a good's box in the market view; a folded corner marks its box there) and those held, in `goods.json` order; past 10 goods its arrows scroll it a column at a time. A new game, and a save without pins, starts with the first 10 goods pinned (`TOP_BAR_DEFAULT_PINS`). Pins are saved.
- **Quick-trade quantities** start at about 15g worth of each good at its outside price, on a scale of round steps (`quick_trade_quantity()`: Wood 15, Iron 3, Spices 1).
- **The chart colours page** scrolls sideways with the wheel.
- **Placeholder icons** for the new goods (`<good>_30.png`): a disc in the good's chart colour with its initials.
- **The church's meals** give Bread instead of Wheat: the "Meal for the Poor" 45, the "Feast for the Poor" 45 with 8 more Beer (about the 80 Wheat's worth).
- **Calibration.**
  - The poor's comfort basket holds some meat (usually dear), so their comfort can fall below 1 while their luxuries are still bought.
  - The upper classes' comfort elasticity is higher, Commons 0.6 and Middling Sort and Nobility 1.0.
  - Result over 10 seeds × 50 years: comfort 0.94–0.95 and luxury 0.33–0.62 per class, with 2 of 80 class-seed checks just outside their band.

**P1.5** (the minimal UI)
- **The town hall's population stats** (`src/ui/helper_modules/population_stats.py`) show, for each class, its citizens, its share of the town and its happiness (always, no longer only while hovered), its pictogram, and three bars: basic needs, comforts and luxuries met yesterday, the share of its whole basket it got (`ClassState.fulfilment`, through `Town.fulfilment_groups`). The percentages are in plain text; only the bars carry colour, and the basic bar turns red under `HUNGER_THRESHOLD`.
- **The market view** (`src/ui/market_flows.py`, drawn by `chart_view` when a good's box is hovered) shows the good's name, "No License" if so, and yesterday in the market: demand (the townsfolk's whole baskets plus the workshops' inputs) against supply (made in town plus imported), a bar each in two parchment tones (umber and ochre), the larger filling the width, with what each was made of and what the merchants sent out (`GoodState.yesterday`, through `Good.flows_yesterday`). A last line reconciles them: the stock taken or added, what buyers went without (too dear, or sold out) and the player's own trades, so that demand − went without = supply − sent out − added to stock + you sold − you bought, which is exactly how the market's stock moved (checked day by day to 1e-12). Amounts are whole units, "<1" for a little. The panel opens above the pointer, as the goods bar is at the bottom.
- Both views stay pass-through: `Town.fulfilment_groups` and `Good.flows_yesterday` return copies and keep no numbers.
- **Seen on the screens, and fixed:** the game opened before the economy had settled. After 60 days run ahead the commons' wage was still climbing (1.16 on the first day, about 1.70 settled), so they bought no luxuries on 7 of the first 28 days of play (0.05 on average, against 0.66 over 50 years). `MARKET_PRESIMULATION_DAYS` is now 224 (two years; 4 ms a day, about 0.9 s of loading here): the commons' wage starts at 1.61 and their luxuries at 0.58 over the first 28 days, none at 0. Decided in review, over writing settled starting values into the scenario.

## Loose ends after P1.3

Seen in the runs, not decided yet (also in `roadmap.md`, "Known issues and loose ends"):

- **Tradability of cheap goods.** Settled after the first playtest: the fee is a share of the trade (below).
- **Labour.** The poor's wage sits at its `wage_cap` nearly all the time; no building hires from the middling sort.
- **The town is always full.** Migration settles at its housing; growth needs new housing (roadmap P3, P6).
- **Wine at its import limit** (seen by P1.4's sweep, after the Wood fix): imported at its limit on about 64 % of days. It is import-only, so only its `import_limit` or the baskets move it; not decided.
- **The smithy** is the thinnest recipe at outside prices (+0.30 at base income) and idles for over a year on 8 of 20 seeds.

## After the first playtest: trading that pays

**Found.** The living market could not be traded on. Before P1 prices walked ±10 % an hour and a small trader lived well off them; now a good moved about 5 % in a day and 16 % in a week, a lot worth the starting 100g moved its own price by about 10 % there and back, and the flat fee took 2 more each way. A headless trader (`python -m src.sim.trader`, below) earned nothing at any size of purse.

**Wanted** (the user's brief): a small trader can earn by buying low and selling high, as before P1. Prices are spikier in the short run and run in bigger lines in the long run. Orders that grow large move the market until they stop paying, so that the player is pushed into making goods (P3), where the real money is. Seasons one can trade on: stock up in summer, sell in winter. And the economy stays the simulation it is.

**Built.** Nothing in the town's rules changed; what moves a price did.

- **Four time scales** (`pricing.md` §2). The outside price already had its seasons and its slow walk. New: **news** (`market.step_news`), which moves a good's outside price at a stroke, up or down, and fades over days, per good in `goods.json` (`news_chance`, `news_size`, `news_reversion`) and reported as `OutsideNews`. And the **noise** is the day's haggling now: `PRICE_NOISE_PERSISTENCE` 0.96 (half gone in 8 hours, was 17), `PRICE_NOISE_CLAMP` 0.25, and a `noise_sigma` three to six times what it was.
  - Why news in the outside price and not a larger noise alone: the merchants' lines move with it, so they do not trade against it, and it is what the other towns' own shortages will be (P7); it also has a cause the game can tell the player later (P9).
  - Staples (Bread, Flour, Wheat, Beer) get the least of both, since the poor live on them; fresh food (Fish, Meat, Livestock, Herbs) and the imported luxuries (Wine, Spices) the most.
- **Stronger seasons** on the outside prices, and seasons for more goods (Hide, Salt, Charcoal, Tallow, Salted Fish, Garments). On the town's market, Winter against Summer: Wood +56 %, Herbs +56 %, Candle +44 %, Charcoal +31 %, Fish +30 %, Wool +26 %, Salted Fish +25 %; Autumn against Spring: Wheat, Meat, Livestock and Tallow about −20 %.
- **The fee is a share of the trade** (`MARKET_FEE_RATE`, 1 %; `Depot.trading_fee`), not a flat 2: a lot of 20g pays 0.2 instead of 2, one of 2,000g pays 20 instead of 2. This was the loose end "tradability of cheap goods".
- **The market's depth is as it was.** It is what makes a large order unprofitable, which is wanted; a deeper market would also blunt the town's own shortages.

**The headless trader** (`src/sim/trader.py`, `python -m src.sim.trader`; `pricing.md` §10 has the table): a flipper without foresight (buys a dip under the last days' mean, sells for a few per cent more than it paid) at five sizes of purse, and a hoarder who stocks up in mid Summer and sells in mid Winter.

| | Before | After |
|---|---:|---:|
| A new game (100g, Wood and Stone), gain a day | 0.1 g | 4.2 g |
| 1,000g, 8 goods | −0.1 g | 12.6 g |
| 5,000g, 16 goods | 0.6 g | 103 g |
| 30,000g, 16 goods | 7.9 g | 105 g |
| 40 Wood, Summer to Winter | | +58 %, no losing year of 12 |
| 40 Candles, Summer to Winter | | +69 %, no losing year |

So trading pays from the first day, and stops growing at about 100 g a day whatever the money behind it: the town's whole market holds about 50,000g of goods.

**The town** (`python -m src.sim.sweep`, 20 seeds × 50 years): no seed fails a check, before or after. Basic fulfilment 0.97–0.98 (was 0.98), comfort 0.93–0.94 (0.94–0.95, now inside its band on every seed), luxury within its band for every class; the worst single day's basic fulfilment is 0.81 (was 0.96), never near hunger. Wine is still imported at its limit (93 % of days; 100 % before, on today's code), and the quarry still idles.

**Not changed, and to watch in the second playtest.**
- The starting licences are the two cheapest goods and the starting storage holds 100 units, so a new game's trading is capped by storage at a few coins a day; the first step up is a dearer good's licence or a warehouse.
- The game shows no news yet: the player sees a price jump and has to know it will come back (the townsfolk's rumours say so).
- With the charts this lively the health report's tradability (a 30-day range of daily prices) says little; the trader is the measure now.
