# Buildings still to make

The plan for the special buildings the town still lacks: taverns, public buildings, and a building for every kind of workshop the economy runs. `TODO.md` lists them as tasks (High Priority, Medium Priority, Planned Features); this file holds the reasons, the looks and where each is meant to go, so the ideas are not lost when a task is ticked off or reworded.

Making and placing one is the usual way: the sprite in the Sprite Manager's buildings area (or painted by code, the `paint-pixel-sprite` skill, for regular things such as stacks, racks and kilns), placed with the Placing Helper and the `place-building` skill (door, window lights, chimney smoke, roof polygon), and, where the Town Plan should show it as something of its own, a case in `town_plan/landmarks._kind`.

## What the town has

| Kind | On the map |
|---|---|
| Public | Town hall, Guildhall, bank, church with its walled churchyard, Cloth Hall |
| Taverns | The Grey Griffin Inn (`middle`, with an interior), The Golden Sheaf (`low`) |
| Trade | 12 market booths, the 7 Hanseatic warehouses (`Speicher_1`–`7`), Uncle Gared's shop, the harbour's cranes, piers and quay |
| Production | The mill, the smithy, the woodcutter's shed with its stump, the wheat field, the sheep fold, the chicken pen with its coop (Edric's), barns |
| Homes | The Farmhouse (buyable) and the townsfolk's houses |

## The rule for production

Every workshop type in `assets/data/buildings.json` should have a building on the map, so the player can see where the town's bread, beer or leather comes from. So far only the mill, smithy, forester (the woodcutter's shed), farm (the wheat field), sheep farm (the fold) and poultry yard (the chicken pen) have one; the other 20 make their goods out of sight.

Later this is where P3 meets the map (`roadmap.md`): a visible workshop is the natural place to buy into one, hire hands or see how it is doing. Nothing links a building to a sim workshop yet; a Tiled property naming its workshop type (say `Workshop` = `bakery`) would be the seam.

Where they go follows the period: clean crafts in town near their market and their inputs, smelly or fiery ones at the edge or downstream (tannery, butchery, charcoal), and those bound to land, water or rock outside.

## High priority

| Building | Why | Look | Where |
|---|---|---|---|
| **High-class tavern** (`Tavern` = `high`) | The only tavern class without a building; its dishes are in `dishes.csv` already, and the dearest meals give the strongest effects | A grand stone inn, glazed windows, a carved sign, perhaps a courtyard | Near the Guildhall or the bank, the well-off part of town |
| **Charcoal burner** | Iron and Charcoal make Tools, which every workshop wears out | His hut, **two wood stacks**, a smoking charcoal kiln (an earth-covered mound) | In the forest |
| **Bakery** | Bread, a staple whose shortage the player feels; Flip's bread | An oven with chimney smoke, flour sacks, a bread rack by the door | In town, near the mill's road |
| **Brewery** | Beer, sold by the alewife and drunk in the taverns | A copper kettle in an open shed, barrels, a malt-drying loft | By a stream |
| **Butchery** (shambles) and **chandler** | Meat, Hide and Tallow; the chandler makes Candles from the tallow | Open front, hooks, a cart; the chandler a small house with candle bundles and a tallow vat | Edge of town by the water, side by side |

## Medium priority

### The town's crafts

| Building | Good | Look | Where |
|---|---|---|---|
| Weaver | Cloth | A loom seen through a wide window, wool bales | By the Cloth Hall |
| Linen weaver | Linen | Like the weaver, lengths bleaching on the grass | By the Cloth Hall |
| Tailor | Garments | A sign with scissors, clothes on a line | A better street |
| Cobbler | Shoes | A boot sign, a small workshop | |
| Joiner | Furniture | Planks stacked outside, a sawhorse | By the wood market |
| Potter | Pottery | A round smoking kiln, jugs drying on shelves | Near the clay pit |

### Outside town

| Building | Good | Look | Where |
|---|---|---|---|
| Tannery | Leather | Pits in the ground, hides on stretching frames | Downstream of town |
| Salt works | Salt | A boiling house with a pan and smoke, or salt pans | On the coast |
| Salter / fish smokery | Salted Fish | Drying racks, barrels, a smoke house | At the harbour |
| Fishery | Fish | Fishermen's huts, nets on poles, small boats | Shore or harbour |
| Quarry | Stone | A cut rock face, a hoist, blocks, a cart track | A hillside or the map's edge |
| Clay pit | Clay | A dug-out bank, a plank ramp, a wheelbarrow | River bank |
| Cattle farm (pasture) | Livestock | Farmhouse and byre, a fenced meadow with cows or pigs | Outside town, near the butchery's road |
| Flax field | Flax | A second crop (blue flowers in summer) and a retting pond | Beside the wheat field; the crops system already takes a new crop |
| Herb garden | Herbs | Walled beds, monastery-style | With the monastery (below) or in town |

### Small production scenery

Not buildings, but they make the trades visible: haystacks, beehives, firewood piles, cloth on tenter frames, barrel stacks, millstones, carts. Most are regular enough to paint by code.

### Public buildings with something to do

| Building | What it gives |
|---|---|
| **Weigh house** (the town scales) | On the market square; where the market fee (`MARKET_FEE_RATE`) is taken, a place for price checks and later features |
| **Customs house / harbour master** | Where imports and exports cross the town's border (the sim's merchants); later trade routes and ships (P7) |
| **A building hiring the middling sort** | A notary, money changer or apothecary: no workshop hires that class yet (`TODO.md`, loose end on labour) |

## Planned

| Building | Idea |
|---|---|
| Guild houses | One per guild whose licences are sold (the Cloth Hall is one): Smiths', Butchers', Bakers'; their licences bought there |
| Shipyard | A hull on its slipway; scenery first, ships later |
| Bathhouse | Rest and tiredness, gossip and rumours |
| Hospital / almshouse | A place for the alms and the church's meals for the poor; a source of reputation |
| Monastery / chapter house | Its herb garden, a scriptorium, a school; an apothecary buying the herbs |
| Granary | The town's store against famine, tied to the treasury and the sim's shortages (P6) |
| Town gate and watch house | A toll, and where the town ends |
| Prison and pillory | For the council's fines and the feuds' inspections |
| Notice board / town crier's spot | Where the news from outside (`OutsideNews`) is read out |
| The lord's manor or castle | At the map's edge, where the town's tribute goes (`treasury_with_tribute`) |
| Lighthouse / beacon | At the harbour mouth (the coast's fishing scene already shows one on the headland) |
| Tenement houses | So the town can grow: it is always full now (`roadmap.md`, loose ends) |
| Vineyard with a wine press | On a slope; Wine is only imported so far, so it waits for a recipe |
| Iron mine or bloomery | Iron likewise; a mine entrance with a spoil heap |

## Open questions

- Should a workshop's building be linked to its sim workshop now (a Tiled property), or only when P3 lets the player own one?
- How many of each? The sim grows a workshop's capacity; one building per type may stand for all of it, or a big type (the brewery, 30 batches) may get a second building as it grows.
- Do production buildings get interiors (`interiors.md`), or only the public ones and the taverns?
