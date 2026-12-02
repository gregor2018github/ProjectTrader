# The Grey Griffin Inn inside: the taproom and the guest rooms

Status: **G0 (look test), G1 (the engine), G2 (the taproom painted) and G3 (the guest floor painted)
built** (2026-12-02); the taproom's murmur waits for a recording. It builds on the interiors engine and pipeline of `docs/interiors.md` (the Farmhouse). This doc
only covers what the inn adds.

The inn is `House_3` on `Map1.tmx` (Tiled object 56, sprite `House_2.png`, `Tavern` = `middle`, the
market square). Its front door is the `Doors` point 425. On the map it is 7 tiles wide and 11 tall. The
sprite shows four levels: the taproom with leaded windows and an arched door, a first floor with a
balcony, a second floor, and dormers in the roof. It also has two chimneys, a small one on the left and
a big stone one on the right.

## 1. The idea

It is a **decent town inn, middling**: better than the Farmhouse, nowhere near a burgher's hall.

- Oak boards instead of earth, and a proper stone fireplace with a chimney instead of an open hearth.
- Limewashed plaster between dark timbers inside, the same half-timbering as the facade.
- Things are worn and used: boards worn pale along the walking paths, sawdust under the tables, soot
  over the fireplace, a mended bench, tally marks chalked by the counter.
- No carpets, glass goblets or painted walls. Those belong to the `high` tavern later.

Two floors are built, each its own interior, linked by a staircase in the north-east corner; the
storeys above are the innkeeper's private rooms, shut to guests and not built:

| Floor | Interior | Size (floor tiles) | Who may go there |
|---|---|---|---|
| Ground: **the taproom** | `grey_griffin` | 16 × 9 | everyone, in opening hours |
| First: **the guest rooms** | `grey_griffin_rooms` | 16 × 9 | the corridor: everyone; a room: only while it is booked |

That is about 1.6 times the Farmhouse (13 × 7). At zoom 2 the ground floor is 1024 px wide. With the
map on both sides it fits without moving. With the map on one side (895 px) the camera follows the
player a little. At zoom 1.75 it is 896 px, so it nearly fits.

Every floor is seen as the Farmhouse is: the outer back wall is a full band (`Wall_height`), and the
front wall is only its beam tops. The **inner walls** between rooms are new. They are drawn **cut low**,
like a doll's house: a sill beam and the plaster's cut edge, about 12 px high, with their door leaves
standing in the gaps. So the whole floor stays in sight, and you can see into the rooms you cannot
enter.

## 2. Ground floor: the taproom

```
back wall:  win win |chimney breast, fire| sconce win win sconce hatch shelves+slate slate  stair↗ stair↗
            col 0   1   2   3   4   5   6   7   8   9  10  11  12  13  14  15
   row 0        f   .   h   h   h   h   .   .   .   B   c   c   c   c   S   S
   row 1        f   .   h   h   h   h   .   .   .   B   i   i   i   i   S   S
   row 2        .   s   s   s   s   s   .   .   .   B   B   B   B   F   .   .
   row 3        .   .   .   .   .   .   .   .   .   .   .   .   .   .   .   .
   row 4        .   b   b   b   b   b   .   b   b   b   b   .   o   o   o   .
   row 5        .   T   T   T   T   T   .   T   T   T   T   .   o   R   o   .
   row 6        .   b   b   b   b   b   .   b   b   b   b   .   o   o   o   .
   row 7        .   .   .   .   .   .   p   p   p   p   .   .   .   .   d   d
   row 8        x   .   .   .   .   .   p   p   p   p   .   .   .   .   d   d
                                            ‾‾door‾‾ (gap, cols 7–8)
```

- **The fireplace** (`h`, cols 2–5): a stone chimney breast on the back wall, with a hood, a pot on an
  iron crane and a ham hung in the smoke. Pewter stands on the mantel. Flagstone hearthstones lie in
  front of it with firedogs, and an old dog sleeps on them (two frames of breathing). Firewood is
  stacked by the window (`f`). This is the small chimney on the sprite's left.
- **The settle** (`s`): a high-backed bench facing the fire, its back to the viewer. Later this is where
  sitting warms you (Phase 4's "warmth against tiredness").
- **The counter** (`B`): it runs along row 2 and turns up to the back wall at col 9, so nobody walks
  round behind it. It has a hinged flap at its east end (`F`, solid). Behind it are casks on a stillage
  with their taps (`c`), the innkeeper's spot (`i`), and the kitchen hatch in the back wall with warm
  light and clatter coming through it. The big right-hand chimney belongs to the kitchen, which we never
  see.
- **The slate** on the back wall over the counter, with the day's dishes chalked on it: `Use` =
  `menu`, opening the existing `TavernMenuWindow`. The counter itself offers "Daily Menu" and
  "Book a Room" (`RoomBookingWindow`), so the house menu's options are also inside.
- **Two long tables with benches** (`T`, `b`), some with tankards, bowls and a candle stub on them,
  set differently on each table. There is sawdust on the boards under them.
- **A round table with stools** (`R`, `o`), with a merels board and dice on it. That is a hook for a
  tavern minigame later.
- **A table for two** in the corner by the stair (`d`), and **a barrel of empties with a broom** by the
  door (`x`).
- **Flagstones inside the door** (`p`), where the mud of boots stays.
- **The stair** (`S`, cols 14–15) rises east up the back wall and goes into the dark under the ceiling.
  Walking up into its foot takes you upstairs.
- **The light:** two leaded windows with diamond panes (the facade's), the open door, the fire, two
  rushlight sconces on the back wall, and candles on the tables after dusk.

## 3. First floor: the guest rooms

```
back wall:  win              win                win            |locked door↑|
            col 0   1   2   3   4 | 5   6   7   8   9 |10  11  12  13 |14  15
   row 0        1   1   1   1   1 | 2   2   2   2   2 | 3   3   3   3 | ^   ^
   row 1        1   1   1   1   1 | 2   2   2   2   2 | 3   3   3   3 | ^   ^
   row 2        1   1   1   1   1 | 2   2   2   2   2 | 3   3   3   3 | .   .
   row 3        1   1   1   1   1 | 2   2   2   2   2 | 3   3   3   3 | .   .
               ─────D──────────────────D──────────────────D───────────
   row 4        .   .   .   .   .   .   .   .   .   .   .   .   .   .   .   .   corridor
   row 5        .   .   .   .   .   .   .   .   .   .   .   .   .   .   .   .
               ──────D──────────────┐               ┌──────D──────────────
   row 6        4   4   4   4   4   4 | l   l   l   l | 5   5   5   5   5   5
   row 7        4   4   4   4   4   4 | l   l   l   l | 5   5   5   5   5   5
   row 8        4   4   4   4   4   4 | l   l   l   l | 5   5   5   5   5   5
                                           ‾balcony door‾ (front wall, cols 7–8)
```

- **The stair head** (`^`, cols 14–15): you arrive here from below, in a hole in the floor with a
  railing round it. On the back wall beside it is an iron-studded door, the way up to the innkeeper's
  private rooms. It is locked: "These are the innkeeper's private rooms, not for guests."
- **The corridor** (rows 4–5): plain boards, a runner of rush matting, a bench and a pail.
- **Room 2 is the player's room** (the middle one at the back, with a window). While a room at the
  Grey Griffin is booked (`Player.rooms["House_3"]`), its door stands open. Otherwise it is shut: "Your
  room is not booked. Ask at the counter."
  - It holds a bed with linen and a wool blanket. The bed's `Use` = `bed` opens the `RestWindow` with
    `until` the booking's end, as "Rest in Your Room" does now.
  - Also a chest at its foot, a washstand with a jug and basin, a peg rail with a cloak, a chamber pot
    under the bed, and a candle on a stool.
- **The other rooms are let to others**, and you can see into them but not go in. Their doors say
  "Occupied." (by night, sometimes snoring).
  - **Room 1** has the chimney breast of the fireplace below running up its wall, so it is the warm
    room: one bed and a travelling chest with a merchant's bale.
  - **Room 3** is a narrow room with a cot and boots by the door.
  - **Room 4** is the common room, the cheapest bed in town: one big shared bed with two sleeping lumps
    under the blanket, and straw pallets on the floor.
  - **Room 5** is the best room: a curtained bed, a table with a chair, and a woven rug.
- **The landing** (`l`): the balcony door in the front wall (the facade's balcony), with light round
  its leaf, a linen chest and a bench. The door is shut for now. Stepping out onto the balcony and
  looking over the market is for later.

## 4. The top floor: not built

The inn's upper storeys are the innkeeper's private rooms and are not built: the first floor's back
wall has a locked door to the stair up, which says "These are the innkeeper's private rooms, not for
guests." (decided 2026-12-02).

## 5. What the engine needs

The Farmhouse has one room. The inn needs these additions:

1. **Floors and stairs.** A new object layer `Stairs`: a rectangle where walking in, upwards for a
   flight up and downwards for a head, takes you to another floor. `To` names the interior, and
   `Arrive` names a point on the other floor's `Entry` layer, with its `Facing`.
   - The move is a short fade (about 0.3 s, shorter than the door's) with footsteps on wooden stairs.
   - `GameMap.interior` swaps to the other floor, and `outside_spot` stays the inn's doorstep.
   - Only the ground floor has `Exits` to the town.
   - The save's `"interior"` block already names the interior, so it names the floor. Its doorstep
     stays the building's door 425.
2. **Inner walls cut low.** Partitions running east–west as well as north–south.
   - An east–west partition is one piece sorted on its foot.
   - A north–south one is drawn in strips, as the hurdle is.
   - `build_room.py` paints them as a sill beam with the plaster's cut edge.
3. **Doors inside.** A piece of type `Door` in a partition's gap (or in the back or front wall) with
   pictures shut and open.
   - It blocks while shut.
   - A `Lock` property says who may pass: `none`, `booked_room` (open while `Player.rooms` holds the
     tavern), `occupied` or `private`. Each has its hint line (`show_hint`) when you push against it.
4. **Opening hours.** The inn's door is open from 6:00 to midnight by the clock. Outside those hours
   it is locked, except to a guest with a room booked ("The night porter lets you in.").
5. **Uses:** `menu` (the slate), `counter` ("Daily Menu", "Book a Room"), and `bed` with a booking's
   `until`.
6. **Sound:** the fire as in the Farmhouse, plus a taproom murmur that swells in the evening. There is
   no tavern crowd recording in `assets/sound/` yet: one to find on Freesound, like the market's. There
   are also one-off clinks of tankards, the dog's sigh, and snoring behind the guest doors by night.
7. The map's sprite needs nothing. `Interior` = `grey_griffin` on object 56.

## 6. The pieces

Most pieces are painted by code, as for the Farmhouse. A few organic ones go to the image model (`M`).

- **Floors:** oak boards (east–west, staggered ends, many variants), boards worn pale (laid in drifts
  along the paths, like the rushes), boards with sawdust, and flagstones.
- **Walls:**
  - A back wall of limewashed plaster between dark oak posts and a rail, the facade's colours.
  - Wall pieces for the leaded diamond-pane window, the dormer window under rafters, the kitchen
    hatch, the rushlight sconce, the shelves of tankards, the menu slate, and the peg rail.
  - The stone chimney breast with its fireplace (its fire drawn after the light, as the hearth's).
  - The low-cut inner wall.
  - Door leaves: plank with iron straps, and iron-studded.
- **Stairs:** the flight rising east up the back wall, and the stair head with its railing (flat, with
  the rails standing).
- **Furniture:**
  - The taproom: the counter (end, middle, the return and the flap), a stillage with three casks, the
    settle, long tables (three settings), benches (oak, one mended), the round table with merels,
    stools (the Farmhouse's), a chair, a table for two, a barrel of empties with a broom, hearthstones
    with firedogs, and the sleeping dog (`M`).
  - The rooms: a guest bed with linen, the curtained bed (`M`), the shared bed with sleepers (`M`), a
    cot, straw pallets, a washstand, a chamber pot, chests (plank, iron-bound, linen), a cradle, a
    prie-dieu, a hanging curtain, a rug, and a rush runner.

## 7. Phases

**G0: look test.** A still of the taproom painted by code (boards, plaster wall, fireplace, counter, a
table with benches), with the player in it at zoom 2, by day and night. You judge it, as with the
Farmhouse's.

**G1: the engine.** Stairs between floors, low inner walls, doors with locks, opening hours, and the
save on any floor.
- Tests: a walk up and down, each lock's rule, a save and load on the first floor, and going out only
  from the ground.

**G2: the taproom.** Its pieces, the layout, the light, the sound (the murmur recording), and the
slate's and the counter's uses.

**G3: the guest floor.** The rooms, the player's room tied to the booking, the bed's rest, and the
other doors with their lines.

**Later:**
- The innkeeper behind the counter and patrons at the tables. The patrons need sitting poses, the
  same open point as in `docs/interiors.md`.
- The balcony.
- A tavern minigame at the merels table.
- The Golden Sheaf (`low`) made from the same pieces, rougher.

## 8. Decisions (taken 2026-12-02, the recommendations)

1. **Size: 16 × 9** (it scrolls a little when the map has half the screen), or **15 × 8**, which
   always fits at zoom 1.75 but makes the guest rooms cramped. *Recommended: 16 × 9.*
2. **The top floor** is not built: only a locked door to the innkeeper's private rooms, not for guests.
3. **Opening hours:** locked from midnight to 6:00 unless you hold a room. *Recommended: yes.*
4. **The innkeeper in G2:** a standing figure behind the counter, so the taproom is not empty. A
   standing sprite is enough, and patrons come later. *Recommended: yes.*

## 9. G0: the look test

`build_tools/Interior_Painter/griffin_look_test.py` lays out the pieces painted by `griffin_pieces.py`
and renders the taproom by day and night at zoom 2 into `build_tools/output/interiors/look_test/`. What
it settled:

- **The flagstones** are irregular, rounded stones of mixed sizes with thin, soft joints, painted as one
  seamless sheet of 4 x 4 tiles (`flag_sheet`): a flag tile is cut from it by its place in the room
  (`flag_tile`), not picked freely like the boards' variants. `build_room.py` must do the same.
- **Stone meets wood** along a strip of darker oak laid on the boards' side (`edge_floor`), closing at
  the corners; `build_room.py` paints it wherever the floor's kinds meet.
- **An elk hide** lies before the fire instead of a dog: big, simple, flat, no shadow.
- **The stair stands on the floor**, out from the back wall: its treads seen from above a tile deep,
  its closed side planked down to the floor (`stair_flight`), 4 tiles long so it climbs gently; the
  wall behind its upper half is the stairwell's dark. Drawn flat on the wall it seemed to float.
- **The bar** moved two tiles west to make room, its hinged flap closing the east end.

## 10. G1: what was built

- **Floors and stairs.** Each floor is its own interior (`grey_griffin`, `grey_griffin_rooms`), its
  TMX naming the ground floor in `Building` (`InteriorMap.building`). A `Stairs` rectangle takes the
  player to `To`'s `Entry` point named `Arrive` when they walk into it the way `Enter` says
  (`Stair.walked_into`, north by default), so brushing past its foot does nothing. Entry points have
  names (`InteriorMap.entries`, `arrival`). `GameMap.change_floor` moves the player and keeps the
  town's doorstep, so the save, the Town Plan's mark and the muffled town work on any floor; the save's
  `"interior"` block names the floor. A stair fades in quicker than a door (`STAIR_FADE_S`) and plays
  a `stairs_*` sound once one is in `assets/sound` (none yet). A stair can be clicked too: "Go
  Upstairs" / "Go Downstairs".
- **Doors inside** (`Door` objects on `Room`, `InteriorMap.doors`): their locks are
  `models/interior/locks.py` (`none`, `booked_room`, `occupied`, `private`, and a door's own `Says`).
  `building_entry.settle_doors` shuts each frame the doors that will not let the player through
  (`InteriorMap.shut_doors`, which block); pushing against one says why, once until let go. A door that
  lets the player through stands shut until they come up to it, opens with a door's sound and shuts
  behind them with another (`InteriorMap.open_doors`, `OPEN_REACH_PX`, `SHUT_REACH_PX`). Pictures
  `door_<id>_shut.png` / `_open.png` are used when there; until then a plain leaf is drawn.
- **The inn's hours** (`doorways.is_open`, `TAVERN_OPENS` 6 to `TAVERN_CLOSES` midnight): shut for the
  night to all but a guest with a room booked there, whom the night porter lets in. Someone inside at
  midnight is not put out.
- **The bed in a room at an inn** rests only while it is booked, up to the booking's end.
- **The floors' layout**, written by `build_tools/Interior_Painter/griffin_rooms.py --write` (not laid
  in Tiled: running it again replaces the files), every piece a plain rectangle drawn as a box until
  G2. The stair's foot lies in front of its first step; the counter's flap closes its east end, so
  behind the bar is the innkeeper's. The private rooms above are only the locked door in the first floor's back
  wall.
- **On the map** the Grey Griffin (`House_3`) has `Interior` = `grey_griffin`; it is open to walk
  into, with placeholder boxes inside, until G2 paints it.
- **Tests:** `tests/models/test_inn_floors.py` (the floors from their files: one building, the stairs
  linking them, every arrival free, everything on the floor, the taproom walked from the door to the
  stair but not behind the counter, the guest rooms reached only through the booked door, the locks'
  words, the hours) and `tests/ui/test_inn_floors.py` (in by day, at night only as a guest, up and
  down and out, not climbing when brushing past, the doors shut by their locks, pushing one, a save on
  the first floor, the stair's and bed's menus, both floors drawn).

## 11. G2: what was built

- **The pieces** are in the catalog (`build_tools/Interior_Painter/catalog.py`, painted from
  `griffin_pieces.py` by `paint_interiors.py --write`): the floors `boards`, `boards_worn`,
  `boards_sawdust` and `flagstones`, the wall style `plaster_timber`, and the furniture `griffin_counter`
  (its front), `griffin_counter_end` (an end turning north to the wall; only its top shows in this view,
  so it is a strip standing `COUNTER_HEIGHT` over its footprint), `griffin_casks`, `griffin_hearth` (the
  kerb and ash bed in front of the chimney breast's opening, the fire its glow), `griffin_settle`, the two
  tables, two benches, the round table and the table for two (each with its candle), `griffin_stool`,
  `griffin_empties`, `elk_hide` and `griffin_stair`.
- **The flagstones** are one sheet of 4 x 3 tiles (`FLAG_SHEET`, the tileset's 12 variants): their
  catalog entry says `by_place`, and `build_room.py` takes their variant from the tile's place. The
  Sprite Manager's preview lays them by place too.
- **`build_room.py`** builds a room with `Wall_style` `plaster_timber` from its `Wall_Deco` objects
  (`post`, `chimney`, `sconce` at its flame with `Candle`, `hatch`, `shelves`, `slate`, `stair`) and
  windows (`window_leaded`), paints `edging.png` (the oak strips where stone meets boards,
  `griffin_pieces.edging`) and flagstone sills.
- **The game** lays `edging.png` over the floor's tiles, lights the wall's candles from dusk
  (`InteriorMap.wall_candles`), draws the figures standing in a room (`Figures` layer,
  `InteriorMap.figures`: the innkeeper behind the counter, as tall as the player), and offers the
  counter's and innkeeper's "Daily Menu" and "Book a Room" and the slate's "Daily Menu"
  (`InteriorMap.wall_uses`; `interior_menus.py`).
- **The layout** is laid by `griffin_rooms.py --write` with the painted pieces at the look test's places;
  the counter has an end at each side now, so behind it is closed to the player.
- **Still open:**
  - The taproom's murmur, swelling in the evening: no tavern crowd recording in `assets/sound/` yet.
  - ~~The innkeeper is Rupert (`commons_rupert`), a townsman who also strolls the town.~~ He has a
    figure of his own now, see §13.
  - ~~The kitchen hatch gives no light of its own yet.~~ Done after G3, see §13.
- **Tests:** `tests/models/test_inn_floors.py` (every piece painted, the flagstones by place, the edging
  beside the stone and not on it, the slate, the sconces and the innkeeper out of the player's reach)
  and `tests/ui/test_inn_floors.py` (the counter, innkeeper and slate's menus, the taproom drawn from
  its pictures with its seven candles and the innkeeper).

## 12. G3: what was built

- **The pieces** are `build_tools/Interior_Painter/griffin_guest_pieces.py`, in the catalog as
  `griffin_stair_head`, `griffin_guest_bed` (the player's, `use` `bed`), `griffin_warm_bed`, `griffin_cot`,
  `griffin_shared_bed` (two sleepers under a patched blanket), `griffin_curtained_bed` (a tester bed,
  `CURTAIN_HEIGHT` tall), `griffin_pallet`, `griffin_iron_chest`, `griffin_bale`, `griffin_linen_chest`,
  `griffin_washstand`, `griffin_candle_stool` (its candle), `griffin_chamber_pot`, `griffin_chair`,
  `griffin_rug`, `griffin_runner` (rush matting down the corridor), `griffin_pail`, `griffin_boots`,
  `griffin_bench_short`, and the partition `inner_wall`. The back wall gained `flue` (the chimney stack
  from the fireplace below, between Room I and the player's room, warming both) and `pegs` (a peg rail
  with a cloak and a hat).
- **The layout** changed from §3 where the plan did not fit: Room III is narrow (two tiles) so a lobby
  before the private door fits between it and the stair's head, the door to the private stair is in
  that lobby's back wall (iron-studded, a stone step before it), the corridor's east end round the stair
  head is open with a bench and a pail, and the landing keeps a bench and the linen chest clear of the
  way to the balcony door. No cradle, prie-dieu or curtain yet.
- **`build_room.py`** paints a `plaster_timber` room's `Partition`s as inner walls cut low
  (`inner_wall`: an across one shows its cut top and its plaster face over an oak sill with posts, a down
  one its cut top and its end post), and each `Door`'s pictures: in an inner wall a plank door shut, and
  open swung into the room about its east jamb (`door_leaf`); in the back wall a studded door on the
  wall's face with its step (`studded_door`); in the front wall a sill with daylight under the leaf, the
  leaf itself seen from above in the wall's top (`balcony_door_top`, painted into `wall_tops.png`).
- **The balcony door** is a `Door` with the `private` lock and its own words ("The balcony door is
  bolted. Another day."); stepping out onto it is for later.
- **Tests:** `tests/models/test_inn_floors.py` (every piece, wall and door painted, one bed the player's
  and no chest of theirs, the private and balcony doors always shut, each other room shut to the player,
  every door reached from the corridor) and `tests/ui/test_inn_floors.py` (the guest floor drawn from its
  pictures with its three candles).

## 13. After G3: the hatch's light and the snoring

- **The kitchen's fire through the hatch:** a `Wall_Deco` point with `Glow` true (`InteriorMap.wall_glows`)
  adds a warm, slowly flickering light (`interior_light.KITCHEN`) behind the counter from 5:00 to midnight
  by the clock (`kitchen_lit`, `KITCHEN_HOURS`). The taproom's is the point `glow` under the hatch, which
  `build_room.py` paints nothing for.
- **Snoring behind the common room's door:** a `Door` with `Snores` true (`InnerDoor.snores`, Room IV)
  is heard by night (`SNORE_FROM` 21:30 to `SNORE_TO` 5:30 by the sun hour) on its floor: `Snoring` in
  `src/models/interior/interior_sounds.py`, owned by `Game`, plays a `snore_*` once in
  `SNORE_EVERY_MINUTES` of game time spent there, as loud as the player is near the door
  (`snore_loudness`, `SNORE_VOLUME_BY_DISTANCE`) and from its side. The snores are synthesised by
  `build_tools/Sound_Synth/snoring.py` (deterministic, `--preview` to try them first).
- **The innkeeper** has a figure of his own (`commons_innkeeper`): Rupert's standing sprite facing front,
  restyled by `build_tools/Figure_Restyler/innkeeper.py` (greying brown hair, a bottle-green tunic, a
  linen apron under the belt). Its folder has no `npc.json`, so the town never sends him strolling; he
  has only that one picture, which is all the counter needs.
- **Still open:** the taproom's murmur (a tavern crowd recording to find on Freesound, like the market's),
  the balcony, patrons at the tables (sitting poses), a
  stairs' creak (`stairs_*`, played once one is in `assets/sound`), and the Golden Sheaf.
- **Tests:** `tests/models/test_inn_floors.py` (the glow on the back wall, the kitchen's hours) and
  `tests/models/test_interior_sounds.py` (only the common room's door snores, loudest at it and from
  its side, only by night, now and then, not downstairs, the sounds there).
