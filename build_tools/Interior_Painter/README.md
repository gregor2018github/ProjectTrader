# Interior Painter

Paints the pieces of building interiors by code (floors, the back wall, the wall tops, partitions and
simple furniture) in the style of `docs/interiors.md`, at 32 px a tile, one art pixel to a world pixel.

- `paint_kit.py` holds the shared helpers: `Canvas`, `shade`, `jitter`, `speckle`, the outline
  (`outlined`) and the seamless `Noise`.
- `farmhouse_pieces.py` paints the Farmhouse's pieces, in a palette taken from its map sprite.
- `look_test.py` lays them out as a room, puts the player in it, lights it by day and night, and writes
  PNGs to `build_tools/output/interiors/look_test/`.

```
python build_tools/Interior_Painter/look_test.py                  # day and night, zoom 2 and 1.75
python build_tools/Interior_Painter/look_test.py --zoom 2 --night
```

Every random draw is seeded by a name (`paint_kit.rng`), so a run gives the same pictures each time.
Floor tiles are never flipped: their variants share a base pattern that only meets unflipped.
