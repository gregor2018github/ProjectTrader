"""Take the stone chimney off the Farmhouse's map sprite and cut a smoke-hole into its thatch.

Its deed (assets/texts/contracts/home_deeds.json, House_22) says the house has "no chimney, only a
smoke-hole in the thatch", and its inside (docs/interiors.md) has an open hearth under one. The sprite the
image model made, House_25.png (kept as it was in originals/House_25.png), had a stone chimney on its right
gable; this paints it out:

- above the thatch, the chimney's cap and shaft are cleared;
- along the roof, everything right of the thatch's own edge is cleared, and that edge gets a dark rim;
- below the eave, the chimney's stack beside the wall's corner post is cleared down to the cobbles;
- near the ridge, a small dark smoke-hole with soot round it.

Deterministic, from the original each time:

    python build_tools/Interior_Painter/farmhouse_no_chimney.py --preview out.png   # look first
    python build_tools/Interior_Painter/farmhouse_no_chimney.py --write             # into the game

--write also writes Tiled's preview (assets/tiles/previews/House_25_x0.5.png). The map's smoke
(Smoke_House_22 in Map1.tmx) is moved to the hole by hand, SMOKE_HOLE says where.
"""

import argparse
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ORIGINAL = HERE / 'originals' / 'House_25.png'
TARGET = ROOT / 'assets' / 'map_sprites' / 'houses' / 'House_25.png'
TILED_PREVIEW = ROOT / 'assets' / 'tiles' / 'previews' / 'House_25_x0.5.png'

CHIMNEY_LEFT, CHIMNEY_RIGHT = 375, 440   # the chimney lies between these columns
THATCH_TOP = 92                           # the thatch's top edge at the gable
EAVE = 290                                # the eave; below it the stack stands beside the wall
WALL_RIGHT = 398                          # the first column right of the wall's corner post
GROUND = 404                              # the cobbles from here down are kept
RIM = (104, 74, 38)                       # the thatch's dark edge
CORNER_ROWS = 24                          # the roof's top rows, where its edge steps in diagonally
EDGE_WINDOW = 8                           # rows looked at above and below for the roof's edge
THATCH_EDGE_MAX = 403                     # the thatch reaches no further right than this (the gable's edge)
SMOKE_HOLE = (236, 114, 12, 4)            # x, y, w, h in the sprite: a gap high on the roof's slope


def _is_thatch(pixel):
    r, g, b, a = pixel
    return a > 100 and r - b > 60 and r > 170 and g > 120     # straw, not the brown of the eave's timbers


def paint(original):
    import pygame
    sprite = original.copy()
    clear = (0, 0, 0, 0)
    w, h = sprite.get_size()
    # The roof's right edge, row by row: the furthest straw within EDGE_WINDOW rows above and below, so the
    # darker straw between the thatch's layers is not taken for the chimney
    found = {}
    for y in range(THATCH_TOP, EAVE):
        straw = [x for x in range(CHIMNEY_LEFT - 20, THATCH_EDGE_MAX + 1) if _is_thatch(sprite.get_at((x, y)))]
        if straw:
            found[y] = max(straw)
    edges = {}
    for y in range(THATCH_TOP, EAVE):
        if y < THATCH_TOP + CORNER_ROWS:              # the top corner steps in: each row its own edge
            near = [found[y]] if y in found else []
        else:
            near = [found[k] for k in range(y - EDGE_WINDOW, y + EDGE_WINDOW + 1) if k in found]
        if near:
            edges[y] = max(near)
    for y in range(h):
        if y < THATCH_TOP:
            start = CHIMNEY_LEFT
        elif y < EAVE:
            if y not in edges:
                start = CHIMNEY_LEFT
            else:
                start = edges[y] + 2
                if sprite.get_at((edges[y] + 1, y)).a:
                    sprite.set_at((edges[y] + 1, y), (*RIM, 255))
        elif y < GROUND:
            start = WALL_RIGHT
        else:
            break
        for x in range(start, min(w, CHIMNEY_RIGHT)):
            sprite.set_at((x, y), clear)
    # What is left of the chimney's stone at the roof's top corner
    for y in range(THATCH_TOP, THATCH_TOP + 40):
        for x in range(CHIMNEY_LEFT, THATCH_EDGE_MAX + 2):
            r, g, b, a = sprite.get_at((x, y))
            if a and max(r, g, b) - min(r, g, b) < 40 and r > 60:
                sprite.set_at((x, y), clear)
    # The smoke-hole: a dark gap in the straw, sooty round it
    x0, y0, hw, hh = SMOKE_HOLE
    for y in range(y0 - 3, y0 + hh + 3):
        for x in range(x0 - 4, x0 + hw + 4):
            r, g, b, a = sprite.get_at((x, y))
            if not a:
                continue
            inside = x0 <= x < x0 + hw and y0 <= y < y0 + hh and not (
                (x in (x0, x0 + hw - 1)) and (y in (y0, y0 + hh - 1)))
            if inside:
                sprite.set_at((x, y), (28, 22, 18, 255) if y > y0 else (60, 44, 28, 255))
            else:
                k = 0.72                                   # soot on the straw round it
                sprite.set_at((x, y), (round(r * k), round(g * k), round(b * k * 0.95), a))
    return sprite


def main(argv=None):
    os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
    import pygame
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--preview', help='write the sprite here instead, on grass, twice its size')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(argv)
    pygame.init()
    pygame.display.set_mode((1, 1))
    sprite = paint(pygame.image.load(str(ORIGINAL)).convert_alpha())
    if args.preview:
        out = pygame.Surface((sprite.get_width() * 2, sprite.get_height() * 2))
        out.fill((96, 140, 70))
        out.blit(pygame.transform.scale(sprite, out.get_size()), (0, 0))
        pygame.image.save(out, args.preview)
        print(args.preview)
    if args.write:
        pygame.image.save(sprite, str(TARGET))
        preview = pygame.transform.smoothscale(sprite, (round(sprite.get_width() / 2), round(sprite.get_height() / 2)))
        pygame.image.save(preview, str(TILED_PREVIEW))
        print(f'Wrote {TARGET.relative_to(ROOT)} and {TILED_PREVIEW.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
