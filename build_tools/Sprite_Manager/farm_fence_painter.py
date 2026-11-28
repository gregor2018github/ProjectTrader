"""Paints the player's farm fence and its gates pixel by pixel, in the chicken pen's look.

The player lays the farm's fences edge by edge (src/sim/farm/), and the game draws
each straight run of them in pieces of 2 tiles with a 1-tile piece left over, and
two gate edges side by side as one double gate (src/models/player_farm.py). So
unlike a style laid from a plan (wood_fence_painter.py), every piece here must
stand on its own:

- a piece across (``farm_fence_h1``, ``_h2``) has a post at each end, the rails
  between: on its raster ((n + 1) x 2 tiles), the first post's foot at (16, 48);
- a piece down the picture (``farm_fence_v1``, ``_v2``) is its rails' band with a
  post at each end over it (2 x (n + 2) tiles, the top post's foot at (32, 48)).
  Every end post stands upright at the look's post height exactly (``end=True``),
  so where two pieces, or a piece and a corner, meet, their posts are the same
  post drawn twice, and the band where two pieces overlap lies under it.

The gates (in houses/gates/) stand between two gateposts of their own, stouter and
``GATEPOST_RISE`` taller than the run's posts with an iron band, so a gateway
reads from above even shut:

- across (``farm_gate_h<n>_closed``, ``_open_down``, ``_open_up``), n 1 or 2
  tiles: one leaf hinged on the left post, or two meeting in the middle; open,
  swung 80 degrees towards the viewer (down) or away (up). Canvas ((n + 1) x 3
  tiles), the run's foot line at y 64, the left post's foot at (16, 64);
- down the picture (``farm_gate_v<n>_closed``, ``_open``): one leaf hinged on the
  top post, shut a band down the gap of fresher wood with iron straps, open swung
  east showing its face (the game mirrors it to swing west). Canvas (4 x (n + 3)
  tiles), the top post's foot at (32, 64).

    python farm_fence_painter.py --preview out.png        # every piece and gate, shut and open
    python farm_fence_painter.py --write                  # into assets/map_sprites/houses/

--write keeps the pictures it replaces in build_tools/output/fences/farm_fence/replaced/.
"""

import argparse
import math
import os
import random
import shutil
import sys
from datetime import datetime
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import pygame

from fences import TILE
from stone_wall_painter import Canvas, jitter, shade
from wood_fence_painter import (BAND, CHICKEN, GATE_RAILS, GATE_TOP, GROUND_SHADOW, IRON, IRON_LIT, SIDE_FACE,
                                _grain, _wood, gate_leaf, gatepost_look, paint_post, paint_rail, post_spots)

LOOK = CHICKEN
HOUSES = Path(__file__).resolve().parents[2] / 'assets' / 'map_sprites' / 'houses'
FENCE_DIR = HOUSES / 'fences' / 'farm_fence'
GATES_DIR = HOUSES / 'gates'
REPLACED = Path(__file__).resolve().parents[1] / 'output' / 'fences' / 'farm_fence' / 'replaced'
LENGTHS = (1, 2)

#: Where each kind of picture's first post's foot is, px (the game places them by it)
PIECE_H_POST = (16, 48)
PIECE_V_POST = (32, 48)
GATE_H_POST = (16, 64)
GATE_V_POST = (32, 64)
OPEN_ANGLE = 65          # across; less than the hand-built pen's 80, so an open leaf still shows its face
SIDE_OPEN_ANGLE = 80    # down the picture: swung to the side, its face shows anyway


def _seed(name):
    return sum((i + 1) * ord(c) for i, c in enumerate(name))


# ---------------------------------------------------------------------------
# The pieces
# ---------------------------------------------------------------------------

def paint_piece_h(n):
    canvas = Canvas(((n + 1) * TILE, 2 * TILE))
    rng = random.Random(_seed(f'farm_h{n}'))
    left, foot = PIECE_H_POST
    spots = [left + s for s in post_spots(n, LOOK.post_spacing)]
    for x in range(spots[0], spots[-1] + 1):
        for i, alpha in enumerate(GROUND_SHADOW):
            canvas.put(x, foot + 2 + i, (20, 26, 12), alpha // 2)
    for a, b in zip(spots, spots[1:]):
        for rail in LOOK.rails:
            paint_rail(canvas, rng, LOOK, a, b, foot + rail)
    for x in spots:
        paint_post(canvas, rng, LOOK, x, foot, end=True)
    return canvas.surface


def paint_band(canvas, rng, cx, y0, y1, base=None, crack_chance=None):
    """A north-south run's rails seen from above, one band from y0 to y1: its top lit, a side face east."""
    pal = LOOK.palette
    base = base or _wood(pal, rng, pal.rail, LOOK.grey_chance)
    crack = None
    if rng.random() < (LOOK.crack_chance if crack_chance is None else crack_chance) and y1 - y0 > 30:
        c = rng.randint(y0 + 8, y1 - 16)
        crack = (c, c + rng.randint(6, 12))
    for y in range(y0, y1):
        for x in range(cx + BAND[0] - 1, cx + BAND[1] + SIDE_FACE + 2):
            if x == cx + BAND[0] - 1:
                colour = pal.outline
            elif x == cx + BAND[1] + SIDE_FACE + 1:
                colour = shade(pal.outline, 1.1)
            elif x > cx + BAND[1]:
                colour = shade(base, 0.68)
            else:
                colour = _grain(shade(base, 1.16 if x == cx + BAND[0] else 1.0), rng)
                if crack and crack[0] <= y < crack[1]:
                    colour = shade(base, 0.62)
            canvas.put(x, y, colour)


def paint_piece_v(n):
    canvas = Canvas((2 * TILE, (n + 2) * TILE))
    rng = random.Random(_seed(f'farm_v{n}'))
    cx, first = PIECE_V_POST
    spots = [first + s for s in post_spots(n, LOOK.post_spacing)]
    last = spots[-1]
    for y in range(first + 3, last - 2):                        # its shadow on the grass, east of it
        for i, alpha in enumerate(GROUND_SHADOW):
            canvas.put(cx + BAND[1] + SIDE_FACE + 2 + i, y, (20, 26, 12), alpha)
    paint_band(canvas, rng, cx, first + LOOK.rails[0], last + LOOK.rails[-1])
    for foot in spots:
        paint_post(canvas, rng, LOOK, cx, foot, end=True)
    return canvas.surface


# ---------------------------------------------------------------------------
# The gates
# ---------------------------------------------------------------------------

def paint_gatepost(canvas, cx, foot, seed):
    big = gatepost_look(LOOK)
    paint_post(canvas, random.Random(seed), big, cx, foot, end=True)
    top = foot + big.post_top
    for dx in range(-big.post_half, big.post_half + 1):       # an iron band under the cut top
        canvas.put(cx + dx, top + 4, IRON_LIT if dx < 0 else IRON)


def place_leaf(canvas, px, hinge_x, foot, direction, angle, swing):
    """A leaf's pixels ({(along, y): colour}, y on a foot line at GATE_FOOT 64) with its hinge at x
    `hinge_x`, running `direction` (+1 right, -1 left) shut; open turned `angle` degrees, `swing` +1 its
    far end down the picture, -1 up it. The farther columns first."""
    cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    columns = sorted({u for u, _ in px})
    if swing < 0:
        columns.reverse()
    for u in columns:
        x = hinge_x + direction * round(u * cos)
        dy = swing * round(u * sin)
        for (cu, y), colour in px.items():
            if cu == u:
                canvas.put(x, y - 64 + foot + dy, colour)


def paint_gate_h(n, state):
    """'closed', 'open_down' or 'open_up' of a gate across, n tiles wide."""
    pal = LOOK.palette
    canvas = Canvas(((n + 1) * TILE, 3 * TILE))
    left, foot = GATE_H_POST
    right = left + n * TILE
    half = gatepost_look(LOOK).post_half
    hinge_l, hinge_r = left + half + 1, right - half - 1
    span = hinge_r - hinge_l
    leaves = ([(hinge_l, +1, gate_leaf(pal, 11 + n, LOOK, span))] if n == 1 else
              [(hinge_l, +1, gate_leaf(pal, 11, LOOK, (span + 1) // 2)),
               (hinge_r, -1, gate_leaf(pal, 23, LOOK, (span + 1) // 2))])
    posts = lambda: (paint_gatepost(canvas, left, foot, 53), paint_gatepost(canvas, right, foot, 59))
    if state == 'closed':
        for x in range(hinge_l, hinge_r + 1):
            for i, alpha in enumerate(GROUND_SHADOW[:2]):
                canvas.put(x, foot + 1 + i, (20, 26, 12), alpha)
        for hinge, direction, px in leaves:
            place_leaf(canvas, px, hinge, foot, direction, 0, 0)
        posts()
        return canvas.surface
    swing = 1 if state == 'open_down' else -1
    if swing < 0:                                  # swung away: behind its posts
        for hinge, direction, px in leaves:
            place_leaf(canvas, px, hinge, foot, direction, OPEN_ANGLE, swing)
        posts()
    else:
        posts()
        for hinge, direction, px in leaves:
            place_leaf(canvas, px, hinge, foot, direction, OPEN_ANGLE, swing)
    return canvas.surface


def paint_gate_v(n, state):
    """'closed' (a band down the gap) or 'open' (its face, swung east) of a gate down the picture."""
    pal = LOOK.palette
    canvas = Canvas((4 * TILE, (n + 3) * TILE))
    hx, hy = GATE_V_POST
    half = gatepost_look(LOOK).post_half
    start = half + 1
    length = n * TILE - 2 * (half + 1)
    if state == 'closed':
        rng = random.Random(41 + n)
        base = jitter(shade(pal.rail, 1.08), rng, 3)              # fresher than the weathered run
        left, face = hx + BAND[0] - 1, hx + BAND[1] + 1
        right = face + 2
        y0, y1 = hy + start + GATE_TOP, hy + start + length + GATE_RAILS[-1]
        for y in range(hy + start + 3, hy + start + length - 2):
            for i, alpha in enumerate(GROUND_SHADOW):
                canvas.put(right + 1 + i, y, (20, 26, 12), alpha)
        for y in range(y0, y1):
            for x in range(left, right + 1):
                if x == left:
                    colour = shade(pal.outline, 0.8)
                elif x == right:
                    colour = shade(pal.outline, 0.9)
                elif x >= face:
                    colour = shade(base, 0.74 if x == face else 0.62)
                else:
                    colour = _grain(shade(base, 1.2 if x == left + 1 else 1.04), rng)
                canvas.put(x, y, colour)
        for u in (0, length - 2):                                  # the stiles' cut tops
            for x in range(left + 1, face):
                canvas.put(x, hy + start + u + GATE_TOP, shade(pal.end_grain, 1.02))
            for x in range(left + 1, right):
                canvas.put(x, hy + start + u + GATE_TOP + 2, shade(base, 0.55))
        for rail in (GATE_RAILS[0], GATE_RAILS[2]):                # iron straps at the hinge end
            for u in range(min(6, length // 3)):
                y = hy + start + u + rail + 1
                canvas.put(face, y, IRON_LIT)
                canvas.put(face + 1, y, IRON)
        ly = hy + start + length - min(15, length // 2)            # the latch
        for x, y, c in ((face, ly, IRON_LIT), (face + 1, ly, IRON_LIT), (right, ly, IRON_LIT),
                        (right + 1, ly, IRON), (face + 1, ly + 1, IRON), (right, ly + 1, IRON)):
            canvas.put(x, y, c)
    else:
        px = gate_leaf(pal, 37 + n, LOOK, length)
        cos, sin = math.cos(math.radians(SIDE_OPEN_ANGLE)), math.sin(math.radians(SIDE_OPEN_ANGLE))
        for u in range(length):                                    # nearer (farther south) columns last
            x, dy = hx + start + round(u * sin), round(u * cos)
            for i, alpha in enumerate(GROUND_SHADOW[:2]):
                canvas.put(x, hy + dy + 1 + i, (20, 26, 12), alpha // 2)
            for (cu, y), colour in px.items():
                if cu == u:
                    canvas.put(x, hy + dy + (y - 64), colour)
    paint_gatepost(canvas, hx, hy, 53)
    paint_gatepost(canvas, hx, hy + n * TILE, 59)
    return canvas.surface


def pictures():
    """{path relative to houses/: surface} of everything this paints."""
    out = {}
    for n in LENGTHS:
        out[f'fences/farm_fence/farm_fence_h{n}.png'] = paint_piece_h(n)
        out[f'fences/farm_fence/farm_fence_v{n}.png'] = paint_piece_v(n)
        for state in ('closed', 'open_down', 'open_up'):
            out[f'gates/farm_gate_h{n}_{state}.png'] = paint_gate_h(n, state)
        for state in ('closed', 'open'):
            out[f'gates/farm_gate_v{n}_{state}.png'] = paint_gate_v(n, state)
    return out


def preview(path, zoom=3):
    """A small pen laid by hand from the pieces, its gates shut on the left, open on the right."""
    shown = pictures()
    sheet = pygame.Surface((2 * 9 * TILE, 8 * TILE), pygame.SRCALPHA)
    sheet.fill((96, 128, 56))

    def put(name, foot_x, foot_y, post):
        picture = shown[name]
        sheet.blit(picture, (foot_x - post[0], foot_y - post[1]))

    for half_x, opened in ((0, False), (9 * TILE, True)):
        x0, y0 = half_x + TILE, 2 * TILE                       # the pen's top-left corner
        # Top: h2, a double gate, h1; left: v2, v1 gate, v1; right: v2 gate, v1; bottom: h1 gate, h2, h2
        items = [
            ('fences/farm_fence/farm_fence_h2.png', x0, y0, PIECE_H_POST, 0),
            (f'gates/farm_gate_h2_{"open_up" if opened else "closed"}.png', x0 + 2 * TILE, y0, GATE_H_POST, 0),
            ('fences/farm_fence/farm_fence_h1.png', x0 + 4 * TILE, y0, PIECE_H_POST, 0),
            ('fences/farm_fence/farm_fence_h1.png', x0 + 5 * TILE, y0, PIECE_H_POST, 0),
            ('fences/farm_fence/farm_fence_v2.png', x0, y0, PIECE_V_POST, 2 * TILE),
            (f'gates/farm_gate_v1_{"open" if opened else "closed"}.png', x0, y0 + 2 * TILE, GATE_V_POST, TILE),
            ('fences/farm_fence/farm_fence_v1.png', x0, y0 + 3 * TILE, PIECE_V_POST, TILE),
            (f'gates/farm_gate_v2_{"open" if opened else "closed"}.png', x0 + 6 * TILE, y0, GATE_V_POST, 2 * TILE),
            ('fences/farm_fence/farm_fence_v2.png', x0 + 6 * TILE, y0 + 2 * TILE, PIECE_V_POST, 2 * TILE),
            (f'gates/farm_gate_h1_{"open_down" if opened else "closed"}.png', x0, y0 + 4 * TILE, GATE_H_POST, 0),
            ('fences/farm_fence/farm_fence_h2.png', x0 + TILE, y0 + 4 * TILE, PIECE_H_POST, 0),
            ('fences/farm_fence/farm_fence_h2.png', x0 + 3 * TILE, y0 + 4 * TILE, PIECE_H_POST, 0),
            ('fences/farm_fence/farm_fence_h1.png', x0 + 5 * TILE, y0 + 4 * TILE, PIECE_H_POST, 0),
        ]
        # As the game sorts them: by where each stands in the picture (a run down it by its bottom)
        for name, fx, fy, post, down in sorted(items, key=lambda item: item[2] + item[4]):
            put(name, fx, fy, post)
    pygame.image.save(pygame.transform.scale(sheet, (sheet.get_width() * zoom, sheet.get_height() * zoom)), path)
    print(f'Preview: {path}')


def write():
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    for name, picture in pictures().items():
        path = HOUSES / name
        if path.exists():
            old = pygame.image.load(str(path))
            if old.get_size() == picture.get_size() and \
                    pygame.image.tobytes(old.convert_alpha(), 'RGBA') == pygame.image.tobytes(picture, 'RGBA'):
                print(f'{name} is as painted')
                continue
            REPLACED.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, REPLACED / f'{path.stem}_{stamp}.png')
        path.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(picture, str(path))
        print(f'Saved {name}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--preview', help='write a pen laid from the pieces and gates to this PNG')
    parser.add_argument('--zoom', type=int, default=3)
    parser.add_argument('--write', action='store_true', help='save them into assets/map_sprites/houses/')
    args = parser.parse_args(argv)
    pygame.init()
    pygame.display.set_mode((1, 1))
    if not (args.preview or args.write):
        sys.exit('Nothing to do: --preview OUT.png and/or --write')
    if args.preview:
        preview(args.preview, args.zoom)
    if args.write:
        write()


if __name__ == '__main__':
    main()
