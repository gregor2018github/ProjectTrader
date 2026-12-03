# The church inside: one nave up to the altar

Status: **C0 to C4 built** (2026-12-03): the church can be walked into from the town, its alms chest,
dole table, candles, ledger stones and bell used, and its priest chatted to. What is left is under
"Later" in section 10 and "Not done" in the phases' notes below. The decisions of section 11 were taken as recommended. The look test (C0,
`build_tools/Interior_Painter/church_look_test.py`) is kept for comparing looks.

The church is `Church` on `Map1.tmx` (Tiled object 194, sprite `House_9.png` at `Scale` 0.5, by the
lower market). It has two doors: the south door, the `Doors` point 418, in the middle of the long south
side, and the west door under the tower, the point 419 on the tower's west face (facing left). On the
map it is 18 tiles wide and 21 tall. The sprite shows ashlar sandstone, three tall pointed windows of
stained glass with saints in red, blue and green, a bell tower at the west end, and a small round apse
at the east end.

## 1. The idea

It is the town's **parish church around 1500**: the finest room the player can walk into so far, and
it should look it. It is not just a bigger farmhouse. Three things should set it apart:

- **Light.** Coloured light from the stained glass lies on the floor and moves with the hour. It is the
  only room where the light itself is the picture. By night it is nearly black, with one red lamp by
  the altar and whatever candles the player has lit.
- **The floor.** It has more kinds of floor than any room before, each telling where you are:
  - worn limestone flags in the nave
  - one long run of big slabs up the aisle, polished pale where feet go
  - dark ledger stones of the dead set into the aisle
  - oak boards under the pews
  - red-and-yellow inlaid tiles in the chancel
  - steps up to the screen, the sanctuary and the altar
- **Height.** The back wall is taller than any house's (4 tiles instead of 2.5), the east window fills
  it, and the room is longer than the view. Walking up the aisle, the camera rises and the window and
  altar come into view.

The church is true to the time and a little worn:
- The walls are limewashed, with red ochre lines painted on them to look like masonry, and painted
  consecration crosses.
- A faded wall painting has flaked in places.
- The benches are oak, with carved ends.
- There is a screen across the chancel, its lower panels painted with saints.
- The tower is full of pigeons.

The town is a harbour of merchants, so its favourite saint is **St Nicholas**, patron of merchants and
sailors. His statue stands by the door with candles before it.

**The orientation.** Outside, the door is in the long side and the altar end is the apse on the right.
Inside, as you asked, the nave runs from the door at the bottom up to the altar on the back wall. That
is a liberty, like the Farmhouse being bigger inside than out. It is the only layout where the altar,
the east window and the whole length of the nave can be seen at once.

## 2. The size

The floor is **13 × 17 tiles** and the back wall is `Wall_height` 128 (4 tiles).

- At zoom 2 the room is 832 px wide, so it fits even with the map on one side (895 px).
- It is 1,344 px tall, so the camera follows the player up and down, which is on purpose: it is the
  walk up the aisle.
- 13 columns give two blocks of pews 4 wide, an aisle 3 wide, and a passage along each wall.
- A room that fits at zoom 2 without scrolling would have only 11 floor rows, which is too short for a
  nave, a screen and a chancel.

## 3. The layout

```
back wall:  Xp  .  L  L  .  W  W  W  W  .  P  P  a      (4 tiles high)
            col 0  1  2  3  4  5  6  7  8  9 10 11 12
   row 0        .  .  .  .  =  A  A  A  =  .  .  .  .     sanctuary
   row 1        .  .  .  .  =  =  =  =  =  .  .  .  .     ‾‾ predella (the altar's step)
   row 2        .  .  e  e  e  e  e  e  e  e  e  .  .     inlaid tiles
   row 3        .  c  c  c  .  .  .  .  .  c  c  c  .  ▸  ‾‾ sanctuary step;  window ▸
   row 4        .  c  c  c  .  .  E  .  .  c  c  c  .     choir
   row 5        .  .  .  .  .  .  .  .  .  .  .  .  .
   row 6        U  R  R  R  R  .  .  .  R  R  R  R  .     ‾‾ chancel step and rood screen
   row 7        U  .  .  .  .  .  g  .  .  .  .  .  .
   row 8     ◂  .  b  b  b  b  .  g  .  b  b  b  b  .  ▸  nave
   row 9        .  b  b  b  b  .  .  .  b  b  b  b  .
   row 10       .  b  b  b  b  .  g  .  b  b  b  b  .
   row 11       .  b  b  b  b  .  g  .  b  b  b  b  .
   row 12    ◂  .  b  b  b  b  .  .  .  b  b  b  b  .  ▸
   row 13       .  b  b  b  b  .  g  .  b  b  b  b  .
   row 14       T  T  T  .  .  .  g  .  .  F  F  .  N     west end
   row 15       T  r  T  .  $  .  .  .  .  F  F  v  N
   row 16       T  T  T  .  .  .  .  .  d  .  .  .  .
                              ‾‾door‾‾ (gap, cols 5–7)
```

### The back wall (east)

- **`W` The east window** (cols 4–8, 3 tiles tall): three lancets under tracery, the showpiece.
  - By day its glass glows: Christ in majesty in the middle, saints at the sides, in the facade's reds,
    blues and greens.
  - By night it is dark blue-black, with only a faint shimmer of moonlight in it.
  - Below it, at the wall's foot behind the altar, is the **reredos**: a painted triptych.
- **`L` Our Lady** (cols 2–3): a painted statue in a niche on a corbel, with a lamp bracket.
- **`Xp`** (col 0): the remains of a **wall painting**, faded and flaked, a saint you can only half make
  out.
- **`P` The piscina and sedilia** (cols 10–11): a basin in a niche, and three stepped stone seats for
  the priests, cut into the wall down to the floor.
- **`a` The aumbry** (col 12): a little iron-bound cupboard in the wall.
- **The sanctuary lamp** hangs from a bracket over the altar (col 8): a red glass lamp that never goes
  out.
- The plaster has red ochre lines painted on it to look like masonry, a painted band at the wall's foot,
  and three consecration crosses.

### The side walls

These are thick stone, a whole tile, seen only from above like every side wall, but with **window
embrasures** cut into them. An embrasure is a splayed notch in the wall top, its glass a thin coloured
strip at the outer face.

- The south wall (right, `▸`) has the facade's three big windows: rows 3, 8 and 12.
- The north wall (left, `◂`) has two small ones: rows 8 and 12, plain greenish glass, as north sides
  had.

### The sanctuary (rows 0–2)

- **`A` The high altar**: stone, covered in a white linen cloth, with a **frontal** hanging over its
  front. The frontal's colour follows the church's year on the game calendar:
  - green in Summer and Autumn
  - white in Spring and the first days of Winter
  - plain unbleached linen in Lent (the Lenten array). In Lent the statues and the reredos are veiled
    with the same linen marked with red crosses.
  - It costs one palette swap and shows the calendar in a way the player will notice.
- On the altar: two candlesticks, a small crucifix, and the missal on a cushion.
- **`=` The predella**: the altar's own step, a smooth stone platform with a riser in front.
- **`e` Inlaid tiles**: red clay with yellow slip patterns (a lion, a fleur-de-lis, a griffin, and a
  cog for the harbour town), in panels of four, with dark green glazed tiles between them. They are
  rubbed bare where the priest walks.

### The choir (rows 3–5)

- **The sanctuary step** is a riser across the floor at the top of row 3.
- **`c` Choir stalls**: oak, three tiles long on each side, facing each other across the choir, with
  carved ends.
- **`E` The eagle lectern**: brass, with a Bible on the eagle's wings. You walk round it.

### The rood screen (row 6)

- **The chancel step** runs across the room, with the **rood screen's lower part** standing on it: oak
  panels painted with saints under carved tracery heads.
  - It is drawn low, about one tile high, as a medieval screen's solid lower part was. Its open upper
    part and the rood above are left out, so the chancel stays in sight.
  - The gates in the middle (cols 5–7) stand open.
- **`U` The pulpit** (col 0, rows 6–7): a wineglass pulpit of carved oak against the north wall, its
  little stair facing up.

### The nave (rows 7–13)

- **`b` Benches**, six rows each side, 4 tiles long: oak, with **poppyhead bench ends**. In three
  variants, one with initials carved in the back, one mended with a newer board. They stand on **oak
  board platforms**, so the aisle is stone and the pews are wood.
- **The aisle** (cols 5–7) is one long run of big limestone slabs, worn pale and smooth down the middle.
- **`g` The ledger stones** are four dark slabs, each 1 × 2 tiles, set into the aisle's middle. They are
  the town's richer dead, buried inside the church, and they use the four epitaphs not yet on a
  gravestone:
  - **Gilbert Penny, the moneylender** (rows 7–8), right before the screen's gate, the best place in the
    church, which he paid for. His stone has a brass figure inlaid, rubbed gold by feet.
  - **Bartholomew the Salter** (rows 10–11).
  - **Walter Gorge, the glutton** (rows 13–14), by the door.
  - The fourth epitaph (Agnes Brewster, the alewife) stays free for the churchyard. A new epitaph could
    be written for a ledger in the chancel later: the priest who built the nave.
- The side passages (cols 0 and 12) are plain flags.

### The west end (rows 14–16)

- **`T` The tower's base** (cols 0–2): the floor changes to rougher flags behind two stone piers. The
  **bell rope `r`** hangs down the middle, with its striped woollen grip. In the corners are a ladder
  going up into the dark, the parish **bier** leaning on the wall, and pigeon feathers and droppings
  under the ladder.
- **`$` The alms chest** by the door: oak, iron-bound, with three locks and a coin slot.
- **`d` The dole table** right of the door: a bench with a shelf, where bread for the poor was laid
  out, with a few loaves and a basket.
- **`F` The font** (cols 9–10): an octagonal stone font on a step, with a pointed wooden cover lifted
  on a chain.
- **`N` St Nicholas** (col 12): a painted statue on a pedestal, the three gold balls at his feet and a
  little ship.
- **`v` The pricket stand** before him: an iron stand with spikes for candles. The player's candles
  burn here.
- **The door** (cols 5–7): a wide gap in the front wall, a little daylight up the aisle when it is day,
  and a worn sill.

## 4. The light

This is where the church is meant to outdo the other rooms. Everything reuses
`interior_light.py`'s parts and adds to them:

- **Base darkness.** Stone walls and small windows make the church darker than the Farmhouse by day
  (`INDOOR_SHARE` lower), so the windows' light shows. At night it is almost black.
- **The glass glows by day.** The window pictures (east window, side strips) are drawn **after** the
  light, like the hearth's flames, at the brightness of `daylight_share` under the clouds. The coloured
  glass is bright at noon, dull under a storm, and dark at night with a faint cold moon.
- **Coloured patches move with the sun.** Each south window throws its light across the floor to the
  left, in its glass's colours (a few soft blobs of red, blue and gold, not a sharp picture). With the
  altar as liturgical east (the top of the view) and the south wall on the right:
  - in the morning the patches fall down-left, long
  - at noon straight left, short
  - in the evening up-left, long
  - The patches are made for a few moments of the day (about 8 steps by the sun hour) and cross-faded,
    so they slide slowly. Their strength follows `window_light`, so clouds take them away.
- **The east window** sends a soft pale shaft down onto the sanctuary in the morning only.
- **The north windows** give only a faint grey light, never a patch.
- **Dust in the light.** Slow motes drift in the shafts and glint where they cross a patch, as in the
  fishing wood's sun shafts. They show only by day and only inside the patches.
- **The sanctuary lamp** is a small red light by the altar, always lit, with a slight flicker. At night
  it is the only colour in the dark.
- **The altar candles** are lit from dusk to dawn, like the Farmhouse's candle.
- **The votive candles** the player lights (see §5) each give a small warm flickering light at St
  Nicholas's stand. With several burning, the west end glows.
- **The door** lets in its daylight up the aisle, as the Farmhouse's does.

## 5. Using things inside

| Piece | `Use` | Menu |
|---|---|---|
| alms chest | `alms` | **Donate Money**: the existing `DonationMenu` (Church Donations, reputation as now). |
| dole table | `dole` | **Donate Goods**: the existing `FeastMenu`, a meal for the poor. |
| pricket stand | `votive` | **Light a Candle** (1 coin, booked as a Church Donation). It burns `VOTIVE_HOURS` (12) game hours, then gutters out. At most `VOTIVE_PLACES` (7) burn at once. |
| ledger stones | `read` | **Read**: the `GravestoneWindow` with a new design, `ledger` (a flat dark slab, the moneylender's with his brass figure). The piece's `Epitaph` names its key, as on the map. |
| bell rope | `bell` | **Ring the Bell**: see decision 5. |
| the door's gap | `door` | **Leave**. |

Everything else (font, pulpit, lectern, reredos, statues, screen, stalls) has only its name on hover.
The map's house menu keeps "Donate Money" and "Donate Goods" for now, as the Farmhouse kept "Rest".

The lit candles are saved in `RoomStates` (each as when it goes out), so they still burn after loading.

## 6. The priest

The church should not be empty. **Father Ambrose** (a name to change at will; Brother Anselm is already
the sacristan on a gravestone) is the parish priest:

- He is a standing figure inside, made in the Sprite Manager like a townsperson, in a black cassock
  with a white surplice.
- By day he stands by the altar or the lectern, and he is not there at night.
- His menu has "Chat" with his own lines (`sentences_priest.txt`, in-world, as the other NPC lines are).
- This needs the same thing as the Griffin's innkeeper: **a standing NPC inside an interior**. Whoever
  is built first builds it, and the other reuses it.

## 7. The sound

- **The town** is heard from the door as in the Farmhouse, but more faintly through stone
  (`CHURCH_MUFFLE`, about half of `INDOOR_MUFFLE`).
- **Rain** is heard high up on the slate (fainter than the Farmhouse's `RAIN_ON_ROOF`).
- **Thunder** rolls on, a little longer.
- **The bell** is the existing church bell. Inside it is heard much louder, from the tower's corner.
- **A room tone:** the quiet hush of a big stone room, as a loop. There is none in `assets/sound/` yet:
  one to find on Freesound ("empty church ambience").
- **Now and then**, as `HouseSounds` does in the Farmhouse:
  - pigeons cooing and flapping in the tower, louder near it
  - a bench creaking
  - a candle guttering
  - These can be synthesised (`build_tools/Sound_Synth/`) or found.
- **Later:** chant during services, and footsteps that echo on stone. The game has no footsteps yet,
  which is its own question.

## 8. The pieces

Most pieces are painted by code, as for the Farmhouse and the Griffin. The detailed and figurative ones
go to the image model (`M`).

- **Floors** (new kinds in `floors.tsx`):
  - limestone flags, irregular coursed, several variants
  - aisle slabs (big, in one straight run, with a worn-pale middle variant)
  - rough tower flags with feathers and droppings
  - oak pew platform boards with an edge piece
  - inlaid tiles: four motifs, a border tile, and worn variants
  - a smooth sanctuary slab
  - risers for the steps (chancel, sanctuary, predella), painted by `build_room.py` into the floor art
    as front faces about 6 px tall, the way the wall tops are painted
- **Walls:**
  - A new **stone wall style** in `build_room.py`: limewash with red ochre masonry lines, a painted foot
    band, consecration crosses, a darker top.
  - Thick stone wall tops with window embrasures.
  - Wall pieces:
    - the east window (code, tracery and glass in panes; the figures in the glass perhaps `M`)
    - the reredos (`M`)
    - Our Lady in her niche (`M`)
    - the faded wall painting (`M`, then faded by code)
    - the piscina and sedilia
    - the aumbry
    - the sanctuary lamp's bracket
- **Furniture:**
  - Code:
    - the altar with frontals in four colours
    - candlesticks
    - the predella
    - benches (three variants)
    - choir stalls
    - the screen panels (frames and tracery by code, the painted saints `M` or simple figures)
    - the alms chest, the dole table with loaves
    - the pricket stand with candles in their places (lit, burning down, out)
    - the stone piers of the tower arch
    - the bell rope, the ladder, the bier
    - the ledger stones (four, lettered by code like the gravestones)
    - the Lenten veils
  - `M`:
    - the pulpit
    - the eagle lectern
    - the font with its cover
    - St Nicholas on his pedestal
- **Figures:** Father Ambrose's standing sprites (the Sprite Manager's humans area).

## 9. What the engine needs

The Farmhouse's engine does most of it. What the church adds:

1. **Side windows.** Windows on the side walls' tops, `Windows` objects with a `Wall` (`left` or `right`)
   and a `Glass` palette, drawn as embrasures, each with its patch of coloured light.
2. **Moving coloured patches.** A patch's place and shape are worked out for a few sun hours and
   cross-faded, coloured by its glass, and cached per room and zoom as the cones are now.
3. **Glass lit by the day.** Window art drawn after the light at the day's brightness. The Farmhouse
   draws its sky in the window under the light, so this is a second way, chosen per window.
4. **Constant lights and player-lit lights.** The sanctuary lamp is a `candle` that is always lit
   (`Lit` = `always`). The votives are lights whose number comes from `RoomStates`.
5. **Dust motes** in the patches: a few dozen particles, drawn with the light.
6. **Flat inlaid pieces.** Ledger stones are `flat` furniture with `Use` = `read` and an `Epitaph`.
   The `GravestoneWindow` gets a `ledger` design.
7. **The calendar's colours.** The altar's frontal and the Lenten veils swap by `calendar.game_date`
   and `is_fast_day` (Lent), checked once a game hour.
8. **A stone wall style** in `build_room.py`, and steps painted into the floor art.
9. **Sound:** `CHURCH_MUFFLE`, the louder bell inside, the room tone, the tower's pigeons.
10. **The map:** `Interior` = `church` on object 194, with door 418. The sprite needs nothing.

## 10. Phases

**C0: look test.** `church_look_test.py`, like the Griffin's: a still of the chancel and the top of the
nave at zoom 2.
- It shows the flags, the aisle with a ledger stone, the pew platforms with two benches, the inlaid
  tiles and steps, the back wall with the east window and the altar, and the player.
- Three pictures: morning (patches down-left), noon, and night (the red lamp, candles).
- You judge it, as with the Farmhouse and the Griffin.

**C1: the engine.** Side windows with embrasures, the moving coloured patches, glass lit by the day,
constant and player-lit lights, dust, flat pieces, and the stone wall style.
- Tests: the patches' place by sun hour, their strength under clouds, the glass dark at night, and the
  lamp always lit.

**C2: the nave.** Its pieces, `church.tmx`, the layout of §3, and the map's link.

**C3: using it.**
- the alms chest, the dole table and the votives (saved)
- the ledger stones read
- the frontal and veils by the calendar
- the sound

**C4: the priest.** He shares the standing NPC inside with the Griffin's innkeeper.

**Later:**
- Services: Sunday Mass and Vespers by the bell, the priest at the altar, chant, and townsfolk in the
  pews. The townsfolk need sitting poses, the same open point as the Griffin's patrons.
- Weddings and funerals.
- Climbing the tower to the bells, using the Griffin's stairs.
- A crypt.
- Quest hooks: whose ghost walks the churchyard (a ledger stone could tell), or something left in the
  aumbry.

## C1: what was built

- **Side windows.** A `Windows` rectangle with `Wall` (`left` or `right`) and `Glass` ("red, gold, blue") is
  a window in a side wall: `SideWindow` in `src/models/interior/stained_glass.py`, read into
  `InteriorMap.side_windows`. It throws no cone down from the back wall.
- **The moving patches.** `slant(hour)` gives the light's slope across the floor, how far from the wall it
  lies and how long it is: down-left in the morning, straight and short at noon, up-left in the evening.
  `patch_place` puts a window's patch there. A patch is made for `STEPS` (8) moments of the day and the
  two nearest are cross-faded (`steps_at`). `patch_strength` is the day's light less what clouds and storm
  hide. Only the right-hand (south) windows have the sun.
- **The glass lit by the day.** The room's `glass.png` holds only the panes and is drawn after the light,
  multiplied by `glass_light`: white at noon, dull under cloud, dark blue at night. The lit copy is kept
  until the light changes by a step. The player's lit pixels are put back over it.
- **The shafts and dust.** After the light, a soft shaft from each south window to its patch, and the motes
  drifting and glinting in it (`motes`, the same for the same window).
- **The lamp.** A `Wall_Deco` point with `Lamp`, or a piece with `lamp` in the catalog, burns all the time:
  a small red light that hardly flickers (`LAMP`, `lamp_strength`) and its flame.
- **Ledger stones.** A piece's `Epitaph` property is kept (`Piece.epitaph`) for C3's "Read".
- **The stone wall style.** `Wall_style` `stone` in `build_room.py` (`_build_stone`): the east wall painted by
  `church_pieces.back_wall` from the `Wall_Deco` objects named as `church_pieces.FEATURES`; thick stone wall
  tops (`Wall_thickness`) with an embrasure for each side window; every pane into `glass.png`; a
  `Partition` running across is a low stone wall.
- The drawing is `src/ui/layout_modules/stained_glass_view.py`, called from `interior_view.py`.
- **Not yet:** the votive candles the player lights (C3, with `RoomStates`), the frontal by the calendar
  (C3), and the floors and furniture as pieces of the catalog (C2).
- **Tests:** `tests/models/test_stained_glass.py` (the rules), `tests/ui/test_stained_glass_view.py` (the
  drawing), `tests/ui/test_stained_glass_room.py` (a small stone chapel built by `build_room.py`, read and
  drawn end to end: the side windows, the glass bright by day and dark at night, the patch, the lamp).

## C2: what was built

- **The room.** `assets/interiors/church/church.tmx`, laid out by
  `build_tools/Interior_Painter/church_room.py --write` (it replaces the file; then
  `build_room.py church --write`), as in section 3, with these changes from the plan:
  - A fourth ledger stone lies in the choir before the lectern: Father Osbert, the priest who built the
    nave (a new epitaph, `founder`). The other three are as planned.
  - The tower's base is shut off by an oak screen along its top (`tower_screen`), not a stone wall, and
    its arch has one round pier at the screen's end rising into the dark (`pier`, fading out as the ladder
    and the rope do). In the room a stone wall cut low and two square piers looked like boxes.
- **The floors.** `church_flags`, `church_tower`, `church_inlaid`, `church_inlaid_worn` and
  `church_aisle` are floor kinds of the catalog, each cut from a sheet of 4 x 3 tiles by its place (the
  tileset's 12 variants). The inlaid tiles were redesigned: each tile is a panel of four red tiles inlaid
  with a ring and a motif in yellow slip, framed by a band of small glazed tiles, calmer than the
  chequer of the look test.
- **The overlay.** `build_room.py`'s stone style lays over the floor's tiles (`edging.png`,
  `stone_floor_overlay`): the aisle's whole run of slabs over the `church_aisle` tiles, an oak kerb round
  each patch of boards, and the steps, `Step` rectangles on the `Room` layer (a riser, or with
  `Platform` the predella with its riser).
- **The pieces.** Every piece is in the catalog as `church_*` (`catalog.CHURCH`). The pews were
  redrawn (honey oak, linenfold panels between stiles, poppyheads), the choir stalls too (clear seats,
  arm rests, the book desk with books, carved ends), and the font (the water seen in its bowl).
  The catalog learnt `candles` (several on one piece: the altar's two), `votives` (the pricket's places,
  for C3) and `alts` (other pictures of a piece by name: the altar in each frontal's colour, for C3).
- **The light.** The map property `Indoor_share` (0.5) makes the church darker than a house, by night
  too (`indoor_light`). Each side window lets a soft daylight onto the wall beside it
  (`stained_glass.side_glow`), the north ones dimmer, the moon's faint blue by night.
- **The map.** The town's `Church` (object 194) has `Interior` `church`; both its doors lead in, each
  where it is: the west door (419) at the foot of the nave through the front wall's gap, the south door
  (418) through a gap in the right wall between its two western windows (rows 10-11, an exit with `Wall`
  `right` and `Arrive` `South door`), where the south side's two pews give way to a passage. Walking out
  by either comes out on its own step.
- The home's how-to sheet is now shown only on first going into a home, not the inn or the church.
- **Tests:** `tests/models/test_church_interior.py` (the layout, the glass and lamp, the ledger stones,
  the map's link, everything used reachable on foot, room between the pews),
  `tests/ui/test_church_view.py` (the overlay, the altar candles by night, going in at any hour).

## C3: what was built

- **What is used.** In `ui/helper_modules/interior_menus.py`, a piece's catalog `use`:
  - `alms`: "Donate Money", the church's donation menu (`Church.open_donation_menu`).
  - `dole`: "Donate Goods", its feast menu.
  - `votive`: "Light a Candle (1 coin)" (`light_candle`): a church donation with its reputation. The
    candle burns `VOTIVE_HOURS` (12) of game time on the first spike free.
  - `read`: "Read" (`open_ledger`): the gravestone window's new `ledger` design, or `ledger_brass` for
    the moneylender's stone. It is a long slab seen from above: HIC IACET and ORATE PRO ANIMA EIUS in its
    marginal band, the inscription in the middle, a cross on steps or the brass figure at prayer, worn
    down its middle, no moss or lichen. The hover names whose stone it is.
  - `bell`: "Ring the Bell" (`ring_bell`): once a game day, by day only (sun hour 6 to 20); at night "The
    rope is tied up for the night." `Game.ring_church_bell` rings the bell for `BELL_PULL_S`, then it dies
    away.
  - A piece with `says` in the catalog (the font, the pulpit, the stalls, the pews, St Nicholas, the
    ladder and others) says its words when clicked, from anywhere in the church.
- **The votive candles** (`models/interior/votives.py`). The player's are kept in `RoomStates` (saved,
  each as the moment it goes out), and so is the day the bell was last rung. The townsfolk light 0 to 3 a
  day, drawn from the date alone (`town_candles`). The view draws each candle burning down, its flame
  and a little flickering light, by day and by night (`interior_view.votive_candles`). The pricket stand
  was repainted: a tray with a drip pan on a twisted post, a tripod foot and a penny box.
- **The church's year** (`models/interior/church_year.py`). The altar's frontal is:
  - white in Spring and on the winter's first two days;
  - green in Summer and Autumn;
  - the Lenten array in Lent;
  - white again on Easter Sunday.

  In Lent St Nicholas is veiled (a `veiled` alt), and so are Our Lady and the reredos (`build_room.py`
  writes `back_wall_lent.png`). A piece's `alts` are picked by `alt_for`.
- **The sound.** A room's map properties `Muffle` and `Rain_muffle` (the church: 0.12 and 0.3) set how
  much of the town and the rain is heard inside. `Critters` "pigeons, mice" gives the church pigeons in
  its tower: their coos and wing claps are synthesised by `build_tools/Sound_Synth/church_pigeons.py`
  into `pigeon_coo_*` and `pigeon_flap_*`, in a stone tower's echo. The bell is heard by the player's
  place in the town (a fix: it was worked out from the room's own pixels inside). It is at
  `BELL_INDOORS` through any building's walls and loudest, `BELL_IN_CHURCH`, inside the church
  (`interior_sounds.bell_volume`).
- **Not done:** a room tone for the church (no recording yet) and the creak of a pew.
- **Tests:** `tests/models/test_church_year.py` (the frontal, the veils, the candles burning down, the
  town's, the save), `tests/ui/test_church_menus.py` (every use, the ledger window, the bell's rules),
  `tests/models/test_church_sounds.py` (the muffles, the pigeons, the bell's loudness).

## C4: what was built

- **Father Ambrose.** His standing sprite is `commons_priest/priest_front_static.png`, made by
  `build_tools/Figure_Restyler/priest.py` out of Odo's, by code like the innkeeper: Odo's black gown
  becomes the cassock, with a linen surplice over it to the knees and a crimson stole fringed in gold. He
  has no `npc.json`, so the town never sends him strolling.
- **Standing by his hours.** A `Figures` point may have `Hours` ("7-12", by the clock; `Figure.hours`,
  `Figure.present`). He has two points: by the lectern from 7 to 12, by the altar's predella from 12 to
  19, and he is gone at night. The view draws a figure only while it is there (`RoomArt.figures`), and the
  menus offer only those (`usables(interior, moment)`).
- **Chat.** A figure with `Use` `chat` offers "Chat": a line of its `Sentences` file
  (`assets/texts/NPCs/sentences_priest.txt`, in-world) in the map's speech bubble, his `Standing`
  ("Parish Priest") under his name. `ui/helper_modules/room_speech.py` (`RoomSpeech`, `say`) places the
  bubble over him by the room's camera and closes it once the player is `HEARD_PX` away or has left. For
  this, `FigurineSpeech` now asks two methods where the speaker is drawn and whether they are still heard
  (`_figure_rect`, `_still_heard`), which `RoomSpeech` overrides.
- **Not done:** services (Mass on Sundays, the priest at the altar, the townsfolk in the pews) and his
  walking about; he has only his front standing sprite.
- **Tests:** `tests/ui/test_church_priest.py` (where he stands when, his sprite and lines, the chat's
  bubble and its closing).

## 11. Decisions (taken as recommended)

1. **The orientation:** altar on the back wall, nave running up from the door (as you asked), although
   the outside has the door in the long side. *Recommended: yes*, as in §1.
2. **Size: 13 × 17**, scrolling up the nave, or **13 × 11**, which fits at zoom 2 but leaves no room for
   both the screen and the choir. *Recommended: 13 × 17.*
3. **The east end:** a **flat wall** with the great window (the engine's straight back wall), or a
   **polygonal apse** like the facade's, with angled wall faces (new drawing in the engine and
   `build_room.py`). *Recommended: flat*, with the apse kept for later.
4. **Votive candles:** only light and a donation (*recommended*), or also a small effect, such as an
   effect circle "St Nicholas's favour" taking a little off the market fee for a day. That would be the
   first effect not from a meal.
5. **The bell rope:**
   - Let the player ring it, the real bell sounding over the town, once a game day by day; at night "The
     rope is tied up for the night." *Recommended.*
   - Or leave it as decoration.
6. **Opening hours:** **always open** (*recommended*: it is at its best at night, and the ghost walks
   outside), or shut at night like the Griffin.
7. **Order:** build the church **before the Griffin's G1**, since it needs no stairs or locks and tests
   the light engine first, or after. *Recommended: before.*
