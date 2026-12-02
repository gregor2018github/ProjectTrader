# Interior Painter

Paints the pieces of building interiors by code, in the style of `docs/interiors.md`, at 32 px a tile
(one art pixel to a world pixel): floors, back walls, wall tops, partitions and simple furniture. It
also builds each room's pictures from its Tiled map.

- `paint_kit.py`: the shared helpers (`Canvas`, `shade`, `jitter`, `speckle`, the outline `outlined`,
  and the seamless `Noise`).
- `farmhouse_pieces.py`: the painters, in a palette taken from the Farmhouse's map sprite.
- `catalog.py`: every piece, by kind, with how it is made and its footprint. Pieces not made yet are
  listed too.
- `paint_interiors.py`: paints every piece into `assets/interiors/` (the floors tileset, the furniture
  and its Tiled collection, and `catalog.json` for the game).
- `build_room.py`: builds a room's pictures from its TMX (the floor's variants, the back wall, the wall
  tops, the partitions and the sills).
- `new_room.py`: starts a new room.
- `look_test.py`: the Phase 0 look test, the Farmhouse composed as one still picture.
- `farmhouse_no_chimney.py`: takes the stone chimney off the Farmhouse's map sprite and cuts a
  smoke-hole into its thatch, as its deed has it. It works from `originals/House_25.png`.

```
python build_tools/Interior_Painter/paint_interiors.py --write              # after changing a painter
python build_tools/Interior_Painter/build_room.py farmhouse --write         # after changing the room in Tiled
python build_tools/Interior_Painter/new_room.py cottage 10 6 --outside-door 812
python build_tools/Interior_Painter/look_test.py
```

Without `--write`, `paint_interiors.py` and `build_room.py` only say what would change. The Sprite
Manager's Interiors area shows all of it and runs both tools.

Every random draw is seeded by a name (`paint_kit.rng`), so a run gives the same pictures every time,
and an unchanged file is not rewritten. Floor tiles are never flipped: their variants share a base
pattern that only meets unflipped.

**A new piece of furniture:**
1. Write its painter in `farmhouse_pieces.py`.
2. List it in `catalog.FURNITURE`, with its footprint depth (or a whole `foot`).
3. Run `paint_interiors.py --write`.

**A piece the image model draws** is listed with `made_by=MODEL`, its `size` in the room and its
`description`. It is drawn in the Sprite Manager's Interiors area, and once accepted, `paint_interiors.py`
takes its picture as it is.

**A new floor kind** goes at the end of `catalog.FLOORS`, so the rows already in use keep their places.
