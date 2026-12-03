# Interiors: going into buildings

Status: **Phases 1 to 4 built** (2026-12-02): the engine, the asset pipeline, the Farmhouse lit, heard and agreeing with its deed, and used: its bed, chest, hearth, shutters and door. What comes later (§5) is next. The first interior is the Farmhouse (`House_22`, Tiled object 760,
its door the `Doors` point 761), the home the player can buy.

## 1. The look we are aiming for

From the two reference screenshots:

- **A cut-away room seen from the same three-quarter angle as the map.** Floors are seen from straight
  above. The back (north) wall is seen from the front as a tall band, about 2 to 3 tiles high, with
  timber posts, plaster, shelves and windows on it. The side and front walls are only their tops: a
  dark beam about a third of a tile thick. The front wall has a gap where the door is, and the way
  out runs down through it.
- **Black all around.** No outside is drawn. The room sits in darkness, centred in the view when it is
  smaller than the view, and the camera follows the player when it is bigger.
- **Pixel art at the map's density.** Furniture faces the viewer like the map's houses do, and is
  y-sorted with the figures, so you can walk behind a table.
- **Warm light.** Light pools from the hearth and candles, and daylight comes in through the windows.
  The darkness at the edges is heavier at night.
- Rooms are allowed to be **bigger inside than outside** (as you said). The Farmhouse is about 7 × 4
  tiles on the map. Inside it is 13 × 7 floor tiles (agreed in the look test; 16 × 8 felt too big).

## 2. What the Farmhouse should be inside

The deed (`home_deeds.json`) already tells us what is inside, and the interior should keep its promises:

- **A medieval longhouse**, one long room with a wattle partition:
  - **The hall (west, about two thirds):** beaten earth floor with rushes, an **open hearth in the
    middle** under a smoke-hole (the deed says "no chimney", so the rafters are black), a trestle table
    with a bench and stools, a straw bed or a box bed in the corner, a chest, and a shelf of pots on the
    back wall.
  - **The byre (east, about a third):** the old stalls behind a low hurdle, an empty manger, old straw,
    a dungy floor, and hooks for tools.
- **Two windows on the back wall:** one shuttered (it lets in a light patch when it is open by day) and
  one a hole stuffed with straw (a thin, dusty shaft of light).
- **Small life:** a mouse that runs along the wall now and then, sparrows heard in the thatch, and the
  smell (as text only).
- ⚠ **The map sprite has a stone chimney** (`House_25.png`), but the deed says there is none. Either we
  repaint the sprite without the chimney, or we change the deed. I'd change the sprite, because the open
  hearth makes the better room. **Decision for you.**

## 3. How it works in the game

### 3.1 An interior is a separate small map

An interior is **not** part of `Map1.tmx`. Each one is its own small Tiled map,
`assets/interiors/<name>/<name>.tmx`, loaded by a new, lean class `InteriorMap`
(`src/models/interior/interior_map.py`).

`TMXMap` is 1,800 lines of the town's own concerns (water, fields, traders, roofs, and so on), and
none of that belongs inside. So `InteriorMap` does not inherit from it. It only offers what the player
and the view need:

| `MapPlayer` / the view uses | `InteriorMap` gives |
|---|---|
| `width`, `height`, `tile_size` | the room's size, in 32 px tiles as outside |
| `check_object_collision(rect)` | the furniture's and the walls' collision boxes |
| `world_to_grid`, `is_walkable` | the floor cells, with walls and void not walkable |
| `is_standable(x, y)` | the same rule, for the door's spots and for NPCs later |
| render queue entries | furniture and the player, y-sorted like on the map |

We write this down as a small `Protocol` (`WalkableMap`) so that `MapPlayer.update` and `can_move_to`
take either map. They already use only these few methods.

**The layers of an interior's TMX:**

- **Tile layers:** `Floor`, then `Walls` (the back wall's face, the wall tops and the corners), then
  `Wall_Deco` (beams, plaster cracks, things hanging on the wall).
- **`Furniture` object layer:** points like the map's houses (`File_name`, `Scale`, collision box by the
  same properties as a building, and an optional `Use` such as `bed`, `hearth`, `chest`, `table` or
  `window`). We can reuse `House`'s parsing of these properties so the numbers mean the same inside and
  out.
- **`Exits` object layer:** a point at the door gap with `Outside_door` (the id of the map's door point,
  761 for the Farmhouse). Walking out through it puts you on that door's *step* outside.
- **`Entry` object layer:** the point you appear at when you come in.
- **`Lights` object layer:** the hearth, candles and lanterns as `Light`s. Windows are rectangles of
  type `Window`, and they let in the daylight.
- The building on the map names its interior with a new Tiled property, `Interior` = `farmhouse`.
  That is the only change needed on the map.

### 3.2 Going in and out

- **In:**
  - Walking into the door does it: the player's feet reach the door's *entry* while they are moving
    towards it (`Door.facing_in`).
  - The house menu also gets **"Enter"**, which walks the player there.
  - A short fade to black and back (`Game.fade_in_from`, which the rest already uses) plays as you go
    in, with a door sound (the door sounds of `_play_door_sounds`).
  - Who may go in: an owned home (`Home.is_owned`), and later the shop and the taverns. A locked one
    says "The door is locked." as a `show_hint`.
- **Out:** you walk down through the gap in the front wall onto the `Exits` point. You fade out and
  stand on the outside door's step, facing out.
- **`GameState.inside`** names the interior you are in (`None` when you are outside).
  `GameMap.active_map` returns the `InteriorMap` or the `TMXMap`, and everything that walks or draws the
  player asks it which one.

### 3.3 The rest of the game while you are inside

The town is treated as if the map were hidden. We already handle that well: the harvest, the chickens,
Edric, the troughs, the herder and the weather all catch up on "unseen" time. So:

- **The clock and the simulation run on as always.** The speed is clamped like the map's (1 or 3).
- **`TMXMap`'s per-frame updates stop.** The townsfolk are off-screen anyway. When you come out,
  everything has caught up through the jump-of-the-clock paths that already exist. We need to check
  each of these paths with a test that goes in for some game hours and comes out.
- **The outdoor ambience is muffled, not silenced.** It plays at about 25 % with the high end taken
  off. In practice that means quieter, and using the "distant" variants where they exist. Rain on the
  thatch gets a loop of its own by `Weather.rain`, and the thunder still comes through. Indoor loops of
  their own: the hearth crackling, by distance to it, and mice and sparrows as one-off sounds like the
  owls.
- **Things that do not apply inside are off:** the weather effects on the walk, the rain drops,
  the fog, the puddles, the snow and the drowsiness's dark edge. Tiredness keeps counting, and the
  drowsy view still works inside.
- **The Town Plan** shows your mark at the house's door while you are in.
- **The save** gets an `"interior"` block: which interior you are in and your feet's position there
  (`SAVE_VERSION` stays the same, because a save without the block is outside). Loading puts you back
  inside. Nothing else in a room is saved until furniture can be moved (§6).

### 3.4 Drawing (`src/ui/layout_modules/interior_view.py`)

`draw_map_view` hands over to `draw_interior_view` when `GameState.inside` is set, so the left and
right modules, the transition, the hints and the effect circles work unchanged.

- **The camera:** the map's `Camera` and zoom levels. An interior allows only the closer zooms (1.25 to
  1.75). It clamps to the room, or centres the room when the room is smaller than the view.
- **The order:**
  1. black
  2. floor
  3. walls
  4. wall decorations
  5. render queue (furniture and the player, y-sorted on their feet)
  6. wall tops of the front wall (always over the player, as in the screenshots)
  7. lighting
  8. the player's silhouette when hidden
- **The lighting:** the same darkness-overlay-with-holes idea as `_apply_lighting`.
  - **The base darkness** is darker than outside by day, and at night almost black.
  - **The windows** let in a patch of daylight on the floor below them, sized and tinted by
    `ambient_light(sun_hour)` and the clouds, sloping with the hour.
  - **The hearth** flickers (it is warm, big and always lit while it burns). Candles are lit after dusk
    (after `sun_hour`).
  - It is made per room and zoom as a cached base, with only the flicker added each frame, so it costs
    little.
- **Warm-up:** an interior's tiles and sprites are scaled for all its zooms when you step in, during
  the fade (about 100 ms is fine there). `MapWarmup` does not need to know about interiors.

### 3.5 Using things inside

There is one click-menu pattern, like the house menus. A furniture piece with a `Use` gets a menu
when clicked within reach:

| `Use` | Menu |
|---|---|
| `bed` | **Rest**: the `RestWindow`, exactly as the home's "Rest" on the map now. The bed becomes where it lives, and the outside menu keeps it too for now. |
| `hearth` | **Light / put out the fire** (later: cooking, warmth against tiredness in winter). For now only the light and the sound. |
| `chest` | **Home storage**: slots of its own, an `InventoryWindow` like a warehouse's (`Depot`, its key the house's Tiled id, so `storage_order` and the filters work unchanged). A few slots of 50, free with the house. This is the house's first real use beyond resting. |
| `window` | **Open / close the shutters** (the shuttered window only). This changes the daylight patch. |
| `door` | **Leave**. |

Hovering shows the piece's name, as hovering a house does.

## 4. The assets

### 4.1 What kinds there are

New folder `assets/interiors/`:

```
assets/interiors/
  tiles/        floors.png, walls.png (+ .tsx) – tilesets for Tiled and the game
  furniture/    bed_box_1.png, table_trestle_1.png, hearth_open_1.png, chest_1.png ...
  deco/         pots, bowls, candles, tools, rugs, straw, sacks ...
  farmhouse/    farmhouse.tmx (the room)
  catalog.json  every piece: kind, name, footprint in tiles, collision, Use, light
```

**Kinds:**

- **Floors:** beaten earth, earth with rushes, flagstones, wooden boards, straw/dung (byre). Each is a
  tile set of a few variants that tiles seamlessly, plus edge tiles where two floors meet.
- **Back wall faces:** wattle-and-daub between timber posts (the farmhouse), plaster with half-timber,
  stone, planks. These are blocks of 1 tile wide × the wall's height (2.5 tiles), as variants: plain,
  post, window, shuttered window, straw-stuffed hole, doorway (to a second room).
- **Wall tops and corners:** the dark beam tops of the side and front walls, the inner and outer
  corners, the ends at the door gap, and a partition (wattle hurdle) in its own piece.
- **Furniture:** bed, box bed, straw pallet, chest, trestle table, bench, stool, cupboard, shelf, open
  hearth, oven, barrel, manger, hay rack, loom (later), and so on.
- **Decorations:** pots, bowls, jugs, candles, hanging herbs, tools on hooks, sacks, a rug, rushes,
  cobwebs, and the mouse.

### 4.2 How each kind gets made

Two ways already work in this project, and each suits a different kind:

- **Painted by code** (the `paint-pixel-sprite` skill, like the fences, troughs and gates) for
  everything regular: **floors, wall faces, wall tops, corners, partitions, simple boxes** (chest,
  shelf, bench, stool, manger). The image model is bad at seamless tiles and at exact sizes, and code
  is exact and makes the same result every time. `build_tools/Interior_Painter/` gets:
  - `floor_painter.py` (earth, rushes, flags, boards: a variant per seed, seamless across tiles)
  - `wall_painter.py` (a wall style's whole piece set from a few colours and a raster)
  - one painter for each simple piece of furniture
- **The image model** (the Sprite Manager's sketch flow, like the buildings) for **organic,
  detailed pieces**: the hearth with its fire, the box bed with blankets, a cupboard with ironwork, a
  table set with food, sacks. Each is drawn after a reference piece at the same scale, and is cut out
  and fitted to its tile footprint on accepting.

**Density** (decided in the look test). Pieces are painted at **32 px a tile**, one art pixel to a world
pixel, like the code-painted fences, troughs and gates already on the map. Inside, the zoom is 2
(2 screen pixels to an art pixel, about as chunky as the reference pictures). 64 px a tile, as the
houses have, was dropped: twice the painting for detail nobody sees at that zoom.

**The order of work.** First paint the floor, wall and simple furniture style by code. Then use those
as the reference for the image-model pieces, so they keep to the palette.

### 4.3 A new "Interiors" area in the Sprite Manager

This is the tenth area card on the start page. The start page currently takes keys 1 to 9, so it
needs `0` or a scrolling card row. It has these files:

- `interiors.py` (the catalog: finding pieces, kinds, progress)
- `view_interiors.py` (the overview)
- `view_interior_piece.py` (one piece)
- `view_room_preview.py`
- reusing `sprite_library.Domain` for the image-model kinds, as the plants and buildings do

What it shows:

- **The overview:** a tab per kind (floors, walls, wall tops, furniture, decorations), and every piece
  on a card at its true relative size. Each card shows its footprint grid and whether a room uses it.
  Missing pieces show as dashed placeholders with their name, so the list doubles as a to-do list.
- **Floors and walls are shown tiled:** a floor as a 4 × 4 patch with the variants mixed, so seams
  show at once. A wall style as a short wall with a corner, a window and a door gap.
- **A room preview:** pick a floor, a wall style and a few pieces, and see them put together as the
  game draws it, by day and at night. This is the cheapest way to judge whether the pieces fit
  together before anything goes into Tiled.
- **The actions per piece:**
  - "Paint" re-runs its painter.
  - "Make its picture" is the sketch flow with a chosen reference.
  - Accept or reject answers, as now.
  - Set the footprint, collision and `Use` (written to `catalog.json`).
- The start page's card shows the share of the planned pieces made, a bar per kind, and the newest.

### 4.4 Laying a room out

Use **Tiled** for now. You know it already, pytmx reads it, and the Placing Helper's ideas can follow
later.

- `build_tools/Interior_Builder/new_room.py NAME W H` makes the TMX with the tilesets and empty layers.
- `build_tools/Interior_Builder/build_walls.py NAME` lays the `Walls` layer from the room's outline. The
  outline is a polygon or rectangles on a `Rooms` object layer, with a `Door` gap and partitions as
  polylines. The script auto-tiles the faces, tops and corners, the way `lay_road.py` lays roads, so
  you never place corner tiles by hand. You only draw the shape, pick the floor and place the furniture.
- The furniture is placed as image objects in Tiled from a generated `furniture.tsx` image collection,
  so you see them as you place them.

## 5. The phases

**Phase 0: look test (a day or so).** Before any engine work, paint the earth floor, a wattle wall
style and three simple pieces by code. Then composite one still picture of the Farmhouse's hall, with
the player in it, at the game's zoom, by day and by night. You judge it against the screenshots. The
density, wall height and palette are fixed here, and everything after builds on them.

**Phase 1: the engine with placeholder art.**
- `InteriorMap`, the `WalkableMap` protocol, `GameState.inside`, going in and out with the fade,
  `draw_interior_view` with flat-colour placeholders, the camera, the save block, and the Town Plan
  mark.
- Turning off the map's per-frame updates inside, and checking the catch-up when you come out.
- Tests:
  - `tests/models/test_interior_map.py`: loading, collision, the exits.
  - `tests/models/test_interior_visit.py`: going in and out, hours spent inside then everything outside
    caught up, the save round trip, a save without the block.
  - `tests/ui/test_interior_view.py`.

**Phase 2: the asset pipeline.**
- The painters for floors, walls and simple furniture.
- `assets/interiors/` and `catalog.json`.
- The Sprite Manager's Interiors area: the overview, the tiled previews, the room preview, and the
  sketch flow for the image-model pieces.
- `new_room.py` and `build_walls.py`.

**Phase 3: the Farmhouse.**
- The room laid out as in §2.
- The image-model pieces: the hearth, the bed, the cupboard.
- The lighting: the base, the window patches by hour and weather, the hearth's flicker, candles at night.
- The sounds: the hearth, the muffled outside, rain on the thatch, mice and sparrows.
- The map sprite made to agree with the deed (the chimney).

**Phase 4: using the house.**
- The bed's Rest, the chest's home storage, the shutters, the hearth.
- The controls overview (`ControlsOverview`) and a how-to sheet the first time you go in.
- CLAUDE.md and this doc brought up to date.

**Later (not part of this plan):**
- Uncle Gared's shop (its rest moving inside).
- The taverns with NPCs at the tables, as in the second screenshot (sitting poses needed). The rooms
  you book at the inns, as rooms upstairs.
- Furnishing your own home: buying furniture from the carpenter and placing it with the build mode's
  ideas, saved per interior. That is the point where the room's furniture moves from the TMX into the
  save.

## 6. Decisions (taken 2026-12-02, the recommendations)

1. **Chimney:** the Farmhouse sprite gets repainted without its chimney (smoke from the thatch), and
   the room gets an open hearth, as the deed says.
2. **Going in:** by walking into the door, and by "Enter" in the house menu.
3. **Laying out rooms:** in Tiled, with `build_walls.py` laying the walls from the room's outline.
4. **The chest:** gives home storage in Phase 4: 20 single slots, one thing each (the user's choice when Phase 4 was built; 4 slots of 50 was the first idea).
5. **Furniture:** fixed for now, laid out in Tiled. Buying and placing your own furniture comes later.

## 7. Phase 0: the look test

`build_tools/Interior_Painter/look_test.py` paints the Farmhouse's hall and byre by code and renders
them by day and night, at zooms 2 and 1.75, into `build_tools/output/interiors/look_test/`.

The room is 13 × 7 floor tiles (first 16 × 8, which was too big): the hall in the west and the byre in the east behind a wattle hurdle.
The player in it is the real `MapPlayer` frame, scaled as the game scales him. The pieces are in
`farmhouse_pieces.py` and the shared helpers in `paint_kit.py`. Painting again gives the same
pictures.

**What it showed, for the engine and the pipeline:**

- **Floor tiles must not be flipped.** The variants share a base pattern repeating every tile (that is
  how any two meet), and a flip mirrors it, so the edges stop meeting.
  - The repeats are hidden by many variants (12 a kind), by rushes lying in drifts (a kind of its own,
    chosen by a slow noise over the room) and by a slow light-and-dark over the whole floor
    (`_room_shading`).
  - The room shading belongs in the game too: it is made once per room, like the wet ground's layer.
- **Daylight through an opening is a cone.** It starts at the opening's width, spreads and fades with
  its length. A flat polygon, even blurred, reads as a pale band. It is worked out at a quarter size and
  smoothed up.
- **Thin strands need little shadow.** A strand shadowed along its whole length reads as a doubled
  "=". Straws and rushes may bend only a little, or they look like letters.
- **The colours:**
  - The daub inside is warmer and browner than the limewash outside.
  - The soot lies in clouds (noise), not as a band, and is heaviest over the hearth.
  - Night is a base of (34, 34, 52), with the hearth's warm light reaching about 5 tiles.
- **What gives light is drawn after the lighting:** the flames, the sky in the window and the candle
  by night. An added glow round the fire follows them.
- **A long piece standing north–south** (the hurdle) is cut into strips, each sorted on the floor
  under it, and the strips cast no shadow of their own.
- **What lies flat on the floor casts no shadow.** The hearth ring, rugs and the sheepskin get none,
  because a drop shadow under a flat piece breaks the perspective. A piece says so in its catalog entry,
  for example `"flat": true`.
- **At zoom 2 the room (872 px) fits a half-width map view (895 px).** So in a room of this size the
  camera does not need to move. A bigger room scrolls with the player.

**Still placeholders** (Phase 2 and 3 make them properly):
- the herbs, the sickle, the sacks and the hay heap's shape
- the pots on the shelf
- one frame of fire (it flickers in the game)

## 8. Phase 1: what was built

- **The room's file** is `assets/interiors/farmhouse/farmhouse.tmx`. It has object layers only so far
  (`Room`, `Furniture`, `Windows`, `Exits`, `Entry`; §3.1): the floor's and the walls' tiles come with
  Phase 2. The Farmhouse on `Map1.tmx` names it with `Interior` = `farmhouse`.
- **`InteriorMap`** (`src/models/interior/interior_map.py`, no drawing) answers what `MapPlayer` asks
  of a map: feet stay on the floor or in the door's gap, and solid furniture blocks.
  `exit_at` says when the feet have gone `EXIT_DEPTH` past the front wall.
- **The doorway rules** are in `src/models/interior/doorways.py`:
  - `walks_into`: feet within `REACH_PX` of the door's entry, walking towards the house.
  - `why_not_enter`: a home opens only to its owner, and Flip on the leash stays out.
- **`GameMap`:**
  - It holds `interior` and the town spot to come back out to (`outside_spot`).
  - `active_map` is the map the player walks on now, and `town_feet` is where the player is in the
    town. The intro, the lost sheep and the Town Plan's mark read `town_feet`.
  - The interior has its own camera and zooms (`INTERIOR_ZOOMS`, 1.5 to 2).
  - While inside, `GameMap.update` moves only the player: the town waits, as when the map is hidden.
- **Going in and out** (`src/ui/helper_modules/building_entry.py`):
  - `Doorways.update` runs each frame the map runs. It takes the player in when they walk into such a
    door, and out when they walk through the gap in the front wall.
  - The house menu's "Enter" goes in at once.
  - A locked door says so once while pushed.
  - The screen fades in from black and a door sounds.
  - Tools are put away at the door. The build mode cannot be opened inside, and the tools and the
    town's click menus take no clicks there.
- **The view** (`src/ui/layout_modules/interior_view.py`):
  - The room is centred in the view, or followed when it is bigger than the view.
  - Floor, back wall, windows and beam tops, and the pieces as boxes of their height, sorted with the
    player.
  - The light is the daylight dimmed (`indoor_light`), with a warm glow round the hearth.
  - The drowsy view and the effect circles are drawn as on the map.
- **Sound inside:** the town's ambience, owls, dogs, coughs and lightning wait (not yet muffled:
  Phase 3). The weather does not slow the walk indoors.
- **The save:** the `"interior"` block (name, feet inside, the doorstep outside). `position` is then the
  doorstep, so a save is never stranded inside a house that is gone.
- **Tests:** `tests/models/test_interior_map.py`, `tests/models/test_doorways.py` and
  `tests/ui/test_building_entry.py`.

## 9. Phase 2: what was built

**The pieces** are listed in `build_tools/Interior_Painter/catalog.py`, each with its kind, how it is
made and its footprint.
- The kinds are floor, wall, wall_deco, furniture and partition.
- A piece is made by code (a painter in `farmhouse_pieces.py`) or by the image model. One not made yet
  stays in the list, so the list is the work still to do.

**`paint_interiors.py --write`** paints all of them into `assets/interiors/`:
- `floors.png` and `floors.tsx`: a row of 12 variants per floor kind, each tile's kind and variant in
  its properties.
- `furniture/<key>.png` (and `<key>_glow.png`, the fire), with `furniture.tsx` as an image collection
  for Tiled.
- `catalog.json`: every piece of furniture's size, `foot`, `flat`, `solid`, `use`, `glow` and `candle`,
  and the floors' rows, for the game.

A kind keeps its row and a piece its tile id across runs. A file is only rewritten when its pixels
change, and what it replaces is kept.

**A room is laid out in Tiled:**
- The floor kinds are painted on the `Floor` tile layer.
- The furniture is placed as tile objects.
- Windows go on `Windows`, named by their kind.
- What hangs on the wall goes on `Wall_Deco`, as points named by key.

**`build_room.py <room> --write`** then does the rest:
- It keeps each floor tile's kind and picks its variant afresh, seeded by the tile.
- It paints `back_wall.png`. The posts go at both ends, at each partition and evenly between them,
  kept clear of the windows. The soot is heaviest over the hearth and light over the byre floor.
- It paints `wall_tops.png`, with a gap at each exit, plus `partition_<id>.png` and
  `threshold_<id>.png`.

**`new_room.py <room> W D --outside-door ID`** makes a new room's TMX skeleton, with its door gap and
entry, and builds it.

**The game:**
- `InteriorMap` reads the tiles, the tile objects (their footprints from the catalog), the windows'
  kinds and the room's pictures.
- `interior_view.RoomArt` puts the floor together once as one picture: the tiles, the room's slow light
  and dark, the shading along the walls' feet, the sills fading into the dark, and the shadows of what
  stands. Pictures are scaled once per zoom, without smoothing.
- The hurdle is drawn in strips, each sorted on its own, and the fire after the lighting.
- A piece without a picture is still drawn as a box. `room_picture` draws a whole room, which the
  Sprite Manager uses for its room preview.

**The Sprite Manager's Interiors area** (`interiors.py`, `view_interiors.py`; on the start page with
key 0) has tabs for floors, walls, wall decorations, furniture, partitions and rooms:
- the floors as a 4 × 4 patch of their variants;
- the furniture all at one scale, with their footprints (F);
- the pieces not made yet as dashed cards;
- the rooms as the game draws them, by day or night (N).

Paint pieces (P) and Build room (B) run the two tools from there.

**Left for Phase 3:** the image-model flow for furniture (a sketch beside a reference piece, sent like
the plants and buildings, accepted into `furniture/` and the catalog) is to be built with its first
pieces, the cupboard and the loom.

**Tests:**
- `tests/models/test_interior_map.py`: the floor tiled exactly where feet may stand, every piece of
  furniture with its picture and footprint, the room's pictures built, the catalog naming only
  pictures that are there.
- `tests/ui/test_building_entry.py`: the room drawn from its pictures.

## 10. Phase 3: what was built

**The light** (`src/models/interior/interior_light.py`, no pygame; drawn by `interior_view._apply_light`):
- The room is the daylight dimmed (`indoor_light`).
- Daylight falls in as soft cones on the floor below each window the sky shows through, and up from
  the open door. Each cone is made once per room (`RoomArt.cones`) and coloured every frame by how light
  the day is (`daylight_share`: the keyframes at the sun hour without the season's tint) under the clouds
  and storm (`window_light`, `door_light`).
- The straw hole lets in `STRAW_SHARE` of it, and at night the windows let in a faint moonlight.
- The sky in a window is dulled by the clouds.
- The fire's light flickers (`flicker`, never two moments alike) and carries further by night
  (`hearth_light`).
- A warm glow lies over the flames, and the candle on the table burns from dusk to dawn (`candles_lit`,
  `Piece.candle`).
- A frame of the Farmhouse takes 2 to 3 ms.

**The sound** (`src/models/interior/interior_sounds.py`):
- The town goes on outside, heard from the house's door (`Ambience.update`'s `at`): every loop at
  `INDOOR_MUFFLE` (a quarter), the rain on the thatch at `RAIN_ON_ROOF`.
- The thunder is heard indoors too; only its flash stays outside.
- The hearth crackles by the player's distance from it (`hearth_volume`, the recording
  `amb_fire_hearth_loop`, on one more reserved channel of the ambience).
- Now and then (`HouseSounds`, once in 0.5 to 1.5 game hours inside), the sparrows in the thatch chirp
  by day, or the mice squeak or scurry, likelier by night. Those sounds are synthesised by
  `build_tools/Sound_Synth/house_critters.py`.

**The image model's furniture** (the Sprite Manager's Interiors area; `interior_sheets.py`,
`view_interior_answers.py`):
- A model piece has a description and a size in the room (`PieceDef.size`, `description`; so far the
  cupboard, the loom and the box bed).
- A click chooses it. "Send in browser" sends the painted pieces blown up 4 times, with a prompt asking
  for the piece alone on magenta at the same pixel size.
- An answer is cut out (the background is what the border's colour reaches), shrunk premultiplied to
  the piece's size so no magenta clings to its edge, and stood at the bottom of its canvas. A fake answer
  made from the chest comes back pixel for pixel.
- Accepting writes `assets/interiors/furniture/<key>.png`, and `paint_interiors.py` takes such a picture
  as it is into the catalog and the Tiled collection.
- Not tried yet with Gemini itself.

**The Farmhouse agrees with its deed:**
- Its map sprite has lost its stone chimney and got a smoke-hole in the thatch
  (`build_tools/Interior_Painter/farmhouse_no_chimney.py`, from `originals/House_25.png`; also Tiled's
  preview).
- Its smoke (`Smoke_House_22`) now rises from that hole.
- The sprite in the `Houses.png` collection Tiled shows is still the old one with the chimney.

**Tests:** `tests/models/test_interior_light.py` and `tests/models/test_interior_sounds.py`.

## 11. Phase 4: what was built

**The chest** is a storage in the depot like a warehouse:
- The home's own record (`properties["houses"]`, `Depot.buy_home`) holds `HOME_CHEST_SLOTS` (20) slots
  of `HOME_CHEST_SLOT_SIZE` (1).
- `Depot.warehouse_entry` finds it by the house's Tiled id, so purchases, the priority list,
  carrying to and from it and the filters use it like any storage. It is last in the priority list
  when bought.
- A home bought before it had a chest gets one on loading (`settle_storage`).
- It opens in the warehouses' inventory window, called "Farmhouse chest", subtitle "Chest".

**Using things inside** (`src/ui/helper_modules/interior_menus.py`):
- A click on the bed, the chest, the hearth, the shuttered window or the door's gap opens its menu,
  a house menu with its name over it. It opens only within `USE_REACH` of where the thing is reached
  from (the floor in front of it, or under the window); farther off, "Step closer."
- The menus: **Rest** (the rest clock), **Open the Chest**, **Put Out the Fire** / **Light the Fire**,
  **Close the Shutters** / **Open the Shutters**, and **Leave**.
- The view frames the thing under the pointer in gold with its name over it, dimmer when out of
  reach.

**The room's state** (`src/models/interior/room_state.py`, owned by Game as `rooms`, saved under
`"interiors"`) holds the shutters shut, by window id, and the fire out:
- Shut shutters are drawn over the wall. `build_room.py` paints `shutters_<id>.png` for each
  shuttered window, from `farmhouse_pieces.closed_shutters`. The sky and the daylight's cone are shut
  out with them.
- A cold hearth has no flames, light, glow or crackle.

**The how-to sheet** `HOME` (`how_to_sheet.py`) shows the first time the player goes in. Its three
cards are drawn from the room itself (`how_to_pictures.room`, `room_picture` with the room's state):
going in, using the bed and the chest, and the shutters and the fire.

**The controls overview** has two lines for it.

**Tests:**
- `tests/models/test_depot_home_chest.py`: the chest's slots, purchases, carrying, filters, and an older
  save.
- `tests/ui/test_interior_menus.py`: what is offered, reach, the state and its save, the drawing, and
  the sheet's pictures.
- `tests/models/test_home.py`: updated, since a home now holds goods in its chest.


## 12. Sitting: what was built

Benches, pews, the settle, stools, chairs and the choir stalls can be sat on, by the player and by
townsfolk who come in by themselves. Nothing is saved: on loading, the player stands and the crowd is
drawn afresh for the day.

**The seats** (`src/models/interior/seats.py`, no pygame):
- A piece names its seats in the catalog (`seats` in `build_tools/Interior_Painter/catalog.py`, written to
  `catalog.json` by `paint_interiors.py`). Each seat is the point of its picture where the sitter's hips
  rest, plus the way they face. `row_of_seats` spreads a bench's, pew's or settle's seats along it.
- A facing of `table` turns the sitter to the nearest table within `TABLE_REACH` (a piece marked `table`);
  `table_fb` does the same, but only front or back, as on a bench. A table behind a partition does not count.
- A seat facing front with a table in front of it is `tucked`: the legs are under the table.
- Each seat is drawn just after its piece, or just before it when facing away. So a pew's or settle's back
  hides its sitter from the hips down, and a table further down the room hides the legs by itself.
- A piece's `seat_cover` is a part of its picture drawn again over its sitters (the choir stalls' book
  desk).

**The pose** (`src/ui/layout_modules/sitting_pose.py`) is made from a figure's own standing sprite for
the way it faces. No new art is needed:
- Every figure comes from the same chibi, so the hips (`HIP`, 0.78 of the height) and knees (`KNEE`, 0.89)
  are at the same share of everyone's height.
- **From the front**, the thighs' band is squashed into a short lap.
- **From the side**, the thighs' band is squashed and stretched forward, and the shins move under the
  knees. Only the legs' columns move, so art turned a little (the player's diagonal side sprites) works
  too.
- **From behind, or tucked**, the figure is cut at the hips.
- What hangs beside the legs (hands, a scroll) stays with the body, over the lap.
- The hips are at the same row of the body in every pose, so a figure keeps its head height whichever
  way it faces.

**The player** sits from a seat piece's menu: **Sit Down** on its free seat nearest them, **Stand Up**
while they sit on it. A pew keeps its words as **Look**. While seated (`GameMap.seated`), the player keeps
their place on the floor for everything but the drawing. Any step gets them up, and so does leaving the
room or changing floor.

Sitting takes the weight off the legs (`src/models/rest.py`, `sat_down`). While the player sits, the
tiredness does not grow but eases by `SIT_RECOVERY_PER_HOUR`, a quarter of a bed's rate, never below
`SIT_FLOOR` (30 %). A bench eases a long day but does not stand in for a night's sleep. A gold circle with a
bench (`seated` in `effect_pictograms.py`) says so while they sit.

**The crowd** (`src/models/interior/seated_folk.py`, no pygame): a room's `Crowd` map property says who
comes in.
- `tavern`: the Grey Griffin's taproom. Townsfolk drop in by the hour's share of the seats
  (`TAVERN_BY_HOUR`): a few in the morning, more at noon, most of an evening.
- `church`: on the calendar's Sunday the congregation fills the pews from the front for the morning mass
  (`MASS`); on weekdays two to four people come in to pray.
- Each day is drawn once from the room and the date. Every visit takes its first free seat and keeps it
  until it leaves, so people come and go one at a time.
- A seat the player sits on is left to them from the moment they sat (`PlayerSitting`), and nobody
  already sitting moves.
- Who comes is drawn from the townsfolk whose standing sprites and walks face all four ways (`crowd_pool`).
  In the inn that is everyone but the nobility.

**Walking in and out** (`src/models/interior/walkways.py`):
- The room's floor is cut into cells of `CELL` (8) px. A cell is open where small feet would stand.
- The way to a seat runs by A* from the door's gap to its `approach`: the open cell reached from the door
  nearest the seat's hips, at most `APPROACH_REACH` px off (between two pews, behind a bench). The way is
  then cut short wherever a straight line is clear.
- Each way is worked out once per room and kept. The church's take about 0.4 s all told, under the fade
  in from black.
- A visit's seat is theirs from coming in through the door (`arrive`) until they get up (`leave`), so a seat
  someone is walking to counts as taken when the player looks for one.
- `seated_at` keeps those who got up on the list a while (`linger`), so they can be drawn walking out.
- `interior_view.room_people` places everyone by the clock alone: walking in at `WALK_PX_PER_MINUTE` along
  the way, fading in at the door's gap (`DOOR_FADE_PX`), then sitting, then walking the way back after
  getting up. A walker is drawn with their own walk frames (`walk_frames`), sorted on their feet.
- A clock moved on, or a game loaded, finds everyone where they would be. The last answer is kept for the
  frame, as the drawing and the hover ask the same.

**Chatting** (`src/ui/helper_modules/room_speech.py`): a click on a townsperson sitting (`interior_menus.folk_at`,
their painted pixels, before the furniture under them) offers **Chat**.
- It opens the map's speech bubble over them with their name and standing (`folk_profile`: a trader's from
  his class, anyone else's from their `npc.json`).
- They say a line of their class's sentences, or now and then a rumour, as on the map (`folk_line`).
- The bubble closes when they get up to leave, or when the player walks off.

**Tests:**
- `tests/models/test_seats.py`
- `tests/models/test_seated_folk.py`
- `tests/ui/test_sitting_pose.py`
- `tests/ui/test_sitting.py` (also walking in and out, chatting and the circle)
- `tests/models/test_walkways.py`
- `tests/models/test_rest.py` (sitting's effect on tiredness)

**Loose ends:**
- Walkers pass through each other.
- They sit down from their approach spot at once, without a step onto the bench.
