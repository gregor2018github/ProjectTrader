"""Paints the player's farm's well and water barrel, pixel by pixel.

Both after the town's well (``House_16.png``, the drawn one in the middle of
town), at the map's own size (32 px a tile), lit from the upper left:

    farm_water/farm_well.png      64 x 100, a 2 x 2 tile footprint: a round
                                  ring of ashlar under a ring of cap stones,
                                  dark water deep in it, two posts with knee
                                  braces carrying a tie beam and a slate gable
                                  roof over an open truss, a windlass with its
                                  coil of rope and crank, a bucket hanging on
                                  the rope and another standing on the rim
    farm_water/water_barrel.png   32 x 44, a 1 x 1 tile footprint: a bellied
                                  rain barrel of staves under four iron hoops,
                                  brim full of water showing the sky, a wooden
                                  tap low on its front

Each foot (the ring's, the barrel's) stands on the picture's bottom rows, as
``player_farm.py`` puts a picture's bottom on its footprint's. Every picture is
drawn from a random.Random seeded by its name, so painting again gives the same
pixels.

    python farm_water_painter.py --preview out.png    # both, 1x and 5x
    python farm_water_painter.py --write
"""

import argparse
import math
import os
import random
import shutil
import sys
import zlib

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import pygame
from stone_wall_painter import Canvas, shade, jitter, _speckle
from wood_fence_painter import PALETTE, _grain, _wood

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT_DIR = os.path.join(ROOT, 'assets', 'map_sprites', 'houses', 'farm_water')
BACKUP_DIR = os.path.join(ROOT, 'build_tools', 'output', 'farm_water', 'replaced')

# The town well's colours, measured from House_16.png
STONE = (128, 120, 104)
STONE_CAP = (150, 142, 124)
MORTAR = (78, 72, 62)
STONE_INK = (52, 47, 40)
SLATE = (66, 70, 78)
SLATE_INK = (34, 36, 42)
WOOD = (110, 76, 50)
WOOD_INK = (52, 36, 24)
ROPE = (196, 160, 104)
ROPE_DARK = (138, 106, 62)
IRON = (62, 62, 66)
IRON_LIT = (120, 120, 126)
WATER = (40, 62, 78)
WATER_SKY = (122, 158, 178)
WATER_SHINE = (196, 220, 230)
GRASS = (78, 120, 52)
GRASS_LIT = (108, 152, 66)
SHADOW = (30, 26, 20)


def _ellipse_s(dx, rx):
    """How far down an ellipse's front its edge lies at dx from its middle, 0 at the sides to 1."""
    q = 1 - (dx / rx) ** 2
    return math.sqrt(q) if q > 0 else 0.0


def _shadow(canvas, cx, cy, rx, ry, alpha=70):
    for y in range(cy - ry - 1, cy + ry + 2):
        for x in range(cx - rx - 1, cx + rx + 2):
            d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if d <= 1:
                canvas.put(x, y, SHADOW, round(alpha * (1 - 0.5 * d)))


def _tufts(canvas, rng, spots):
    for x, y in spots:
        for dx, h in ((0, 3), (1, 2), (-1, 2), (2, 1)):
            for k in range(h):
                if rng.random() < 0.85:
                    canvas.put(x + dx, y - k, GRASS_LIT if k == h - 1 else GRASS)


# ---------------------------------------------------------------------------
# Wood

def _beam(canvas, rng, x0, x1, y0, rows, colour=None):
    """A squared beam across: lit top, face, shaded underside, inked under it."""
    colour = colour or _wood(PALETTE, rng, WOOD, grey_chance=0.0)
    for x in range(x0, x1 + 1):
        for i, y in enumerate(range(y0, y0 + rows)):
            k = 1.18 if i == 0 else (0.80 if i == rows - 1 else 1.0)
            canvas.put(x, y, _grain(shade(colour, k), rng))
        canvas.put(x, y0 + rows, WOOD_INK)
    for y in range(y0, y0 + rows + 1):
        canvas.put(x0 - 1, y, WOOD_INK)
        canvas.put(x1 + 1, y, WOOD_INK)


def _post(canvas, rng, x0, width, y0, y1):
    """An upright: lit left, shaded right, inked both sides."""
    colour = _wood(PALETTE, rng, WOOD, grey_chance=0.0)
    across = [1.20, 1.04, 0.92, 0.76][:width] if width <= 4 else [1.2] + [1.0] * (width - 2) + [0.76]
    for y in range(y0, y1 + 1):
        canvas.put(x0 - 1, y, WOOD_INK)
        canvas.put(x0 + width, y, WOOD_INK)
        for i in range(width):
            canvas.put(x0 + i, y, _grain(shade(colour, across[i]), rng))
    for i in range(-1, width + 1):
        canvas.put(x0 + i, y1 + 1, WOOD_INK)


def _strut(canvas, rng, a, b, thick=2):
    """A brace from a to b, `thick` px, lit on its upper row."""
    colour = _wood(PALETTE, rng, WOOD, grey_chance=0.0)
    (x0, y0), (x1, y1) = a, b
    steps = max(abs(x1 - x0), abs(y1 - y0))
    for s in range(steps + 1):
        x = round(x0 + (x1 - x0) * s / steps)
        y = round(y0 + (y1 - y0) * s / steps)
        canvas.put(x, y - 1, WOOD_INK)
        for t in range(thick):
            canvas.put(x, y + t, _grain(shade(colour, 1.12 if t == 0 else 0.86), rng))
        canvas.put(x, y + thick, WOOD_INK)


def _bucket(canvas, rng, cx, top, w, h, water=True, handle=True):
    """A small wooden bucket: staves, two iron hoops, its mouth an ellipse; a rope handle."""
    left = cx - w // 2
    colour = _wood(PALETTE, rng, WOOD, grey_chance=0.0)
    for y in range(top, top + h):
        taper = 1 if y > top + h - 3 else 0
        for x in range(left + taper, left + w - taper):
            u = (x - left) / (w - 1)
            k = 1.18 - 0.42 * u
            if (x - left) % 2 == 1:
                k *= 0.9
            canvas.put(x, y, _grain(shade(colour, k), rng))
        canvas.put(left - 1 + taper, y, WOOD_INK)
        canvas.put(left + w - taper, y, WOOD_INK)
    for x in range(left + 1, left + w - 1):
        canvas.put(x, top + h, WOOD_INK)
    for y in (top + 1, top + h - 2):
        for x in range(left, left + w):
            canvas.put(x, y, IRON_LIT if x - left < w // 3 else IRON)
    # the mouth: rim and what is in it
    for x in range(left, left + w):
        canvas.put(x, top - 1, shade(colour, 1.3))
    for x in range(left + 1, left + w - 1):
        canvas.put(x, top - 2, WOOD_INK)
        canvas.put(x, top, (WATER_SKY if water and x < cx else WATER) if water else shade(WOOD_INK, 0.8))
    canvas.put(left, top - 2, WOOD_INK)
    canvas.put(left + w - 1, top - 2, WOOD_INK)
    if handle:
        for x in range(left, left + w):
            dy = round(3 * _ellipse_s(x - cx + 0.5, w / 2))
            canvas.put(x, top - 2 - dy, ROPE_DARK)


# ---------------------------------------------------------------------------
# The well

W_SIZE = (64, 100)
CX = 32                 # the ring's middle
RX, RY = 21, 8          # the ring's outer ellipse
IRX, IRY = 15, 5        # the hole's
RIM_Y = 69              # the top ellipse's middle row
BASE_Y = 87             # the foot ellipse's middle row: the front face is BASE_Y - RIM_Y tall
COURSE = 6              # a course of the ring, px
ROOF_TOP = 1            # the ridge's top row
ROOF_SLOPE = 0.82       # rows down per column out from the ridge
ROOF_BAND = 19          # the slates' depth, rows, between the outer edge and the barge board
TIE_Y = 44              # the tie beam's top row
POSTS = (6, 55)         # the posts' left columns
POST_W = 4
AXLE_Y = 54             # the windlass's top row


def _ring(canvas, rng):
    """The well's round shaft: its front face of ashlar courses, the cap stones on top, the dark hole."""
    # Front face, every column from the top ellipse's front edge down to the foot's
    courses = (BASE_Y - RIM_Y) // COURSE + 1
    stones = {}
    for c in range(courses):
        # joints by angle, so they crowd towards the sides as a cylinder's do
        n = rng.randint(7, 8)
        offset = rng.uniform(0, 1)
        stones[c] = (n, offset, [jitter(shade(STONE, rng.uniform(0.92, 1.06)), rng)
                                 if rng.random() > 0.12 else shade(STONE, 0.82) for _ in range(n + 2)])
    for x in range(CX - RX, CX + RX + 1):
        dx = x - CX + 0.5
        s = _ellipse_s(dx, RX + 0.5)
        top = round(RIM_Y + RY * s)
        bottom = round(BASE_Y + RY * s)
        theta = math.asin(max(-1.0, min(1.0, dx / (RX + 0.5))))
        light = 1.0 - 0.28 * (dx / RX) - 0.22 * (1 - s)       # lit left, rounding off at the sides
        for y in range(top, bottom + 1):
            v = y - top
            c = min(courses - 1, v // COURSE)
            n, offset, colours = stones[c]
            pos = (theta / math.pi + 0.5) * n + offset + (0.5 if c % 2 else 0.0)
            idx = int(pos)
            frac = pos - idx
            colour = colours[idx % len(colours)]
            k = light * (1.0 - 0.10 * v / (BASE_Y - RIM_Y))
            if v % COURSE == COURSE - 1 or v == bottom - top:
                col = MORTAR
            elif frac < 1.0 / max(2.0, (RX * 2 / n) * s * 1.2 + 0.5) and s > 0.2:
                col = MORTAR
            else:
                col = _speckle(colour, rng)
                if v % COURSE == 0:
                    k *= 1.08
                if v < 2:
                    k *= 0.72 + 0.12 * v        # in the cap stones' shadow
            canvas.put(x, y, shade(col, k))
        canvas.put(x, bottom + 1, STONE_INK)
    for y in range(RIM_Y, BASE_Y + 2):
        canvas.put(CX - RX - 1, y, STONE_INK)
        canvas.put(CX + RX + 1, y, STONE_INK)
    # Cap stones: the ring between the outer ellipse and the hole's, cut by angle
    caps = 13
    cap_colours = [jitter(shade(STONE_CAP, rng.uniform(0.92, 1.06)), rng) for _ in range(caps)]
    for y in range(RIM_Y - RY - 1, RIM_Y + RY + 2):
        for x in range(CX - RX - 1, CX + RX + 2):
            dx, dy = x - CX + 0.5, y - RIM_Y + 0.5
            outer = (dx / (RX + 0.5)) ** 2 + (dy / (RY + 0.5)) ** 2
            inner = (dx / IRX) ** 2 + (dy / IRY) ** 2
            if outer > 1 or inner <= 1:
                continue
            angle = (math.atan2(dy / RY, dx / RX) + math.pi) / (2 * math.pi)
            idx = int(angle * caps + 0.3) % caps
            frac = (angle * caps + 0.3) % 1.0
            k = 1.12 - 0.22 * (dx / RX) - 0.10 * (dy / RY)
            if outer > 0.82:
                k *= 0.88 if dy > 0 else 1.06        # the outer lip
            if inner < 1.25:
                k *= 0.8                            # the hole's edge
            col = MORTAR if frac < 0.09 else _speckle(cap_colours[idx], rng)
            canvas.put(x, y, shade(col, k))
    # the outline round the top
    for x in range(CX - RX, CX + RX + 1):
        s = _ellipse_s(x - CX + 0.5, RX + 0.5)
        canvas.put(x, round(RIM_Y - RY * s) - 1, STONE_INK)
    # The hole: the back's inner wall in shadow, falling away to deep water
    for y in range(RIM_Y - IRY, RIM_Y + IRY + 1):
        for x in range(CX - IRX, CX + IRX + 1):
            dx, dy = x - CX + 0.5, y - RIM_Y + 0.5
            if (dx / IRX) ** 2 + (dy / IRY) ** 2 > 1:
                continue
            depth = (dy + IRY) / (2 * IRY)                  # 0 at the back edge, 1 at the front
            if depth < 0.45:
                col = shade(STONE, 0.42 - 0.5 * depth)
                if (y - (RIM_Y - IRY)) % 3 == 2 or (x + (y // 3) * 4) % 7 == 0:
                    col = shade(MORTAR, 0.38)
            else:
                col = shade(WATER, 0.42 + 0.22 * (1 - depth))
            canvas.put(x, y, col)
    # the sky in the water, far down
    for x, y, c in ((CX - 5, RIM_Y + 1, WATER_SKY), (CX - 4, RIM_Y + 1, WATER_SHINE), (CX - 3, RIM_Y + 1, WATER_SKY),
                    (CX + 3, RIM_Y + 2, shade(WATER_SKY, 0.7)), (CX + 4, RIM_Y + 2, shade(WATER_SKY, 0.7))):
        canvas.put(x, y, shade(c, 0.75))


def _roof(canvas, rng):
    """The slate gable seen end on: two bands of slates over the barge boards, a ridge board on top."""
    w = W_SIZE[0]
    ridge = CX - 0.5
    rows = 4
    for x in range(w):
        out = abs(x - ridge)
        edge = ROOF_TOP + out * ROOF_SLOPE
        left = x < ridge
        for y in range(int(edge), int(edge + ROOF_BAND) + 1):
            if y < edge:
                continue
            u = y - edge                         # rows in from the outer edge
            course = int(u // rows)
            # vertical joints along each course, staggered, every 5 px
            j = (x + course * 3 + (0 if left else 2)) % 5
            seed = zlib.crc32(f'{x // 5},{course},{left}'.encode())
            tint = 0.90 + (seed % 17) / 100
            k = (1.02 if left else 0.74) * tint
            if u < 1:
                col, k = SLATE_INK, 1.0
            elif u % rows < 1 or j == 0:
                col = SLATE_INK
                k = 1.0 if left else 0.9
            else:
                col = SLATE
                if u % rows < 2:
                    k *= 1.10
            canvas.put(x, y, shade(_speckle(col, rng), k))
        # the barge board under the slates
        b = int(edge + ROOF_BAND) + 1
        board = _wood(PALETTE, random.Random(7), WOOD, grey_chance=0.0)
        for i, k in enumerate((1.16, 0.98, 0.78)):
            canvas.put(x, b + i, _grain(shade(board, k if left else k * 0.9), rng))
        canvas.put(x, b + 3, WOOD_INK)
    # the ridge board along the top
    for y in range(ROOF_TOP - 1, ROOF_TOP + 4):
        for x in range(CX - 2, CX + 2):
            canvas.put(x, y, shade(WOOD, (1.2, 1.05, 0.9, 0.8)[x - CX + 2]))
    for x in range(CX - 3, CX + 3):
        canvas.put(x, ROOF_TOP - 1, WOOD_INK)


def _barge_y(x):
    """The row under the barge board at column x: where the open gable begins."""
    return int(ROOF_TOP + abs(x - (CX - 0.5)) * ROOF_SLOPE + ROOF_BAND) + 4


def _frame(canvas, rng):
    """Posts, knee braces, tie beam and the truss in the gable."""
    for x0 in POSTS:
        _post(canvas, rng, x0, POST_W, TIE_Y, BASE_Y + 2)
    _beam(canvas, rng, 2, W_SIZE[0] - 3, TIE_Y, 3)
    # the king post up to the ridge, the braces from its foot up to the rafters
    _post(canvas, rng, CX - 2, 4, _barge_y(CX) - 1, TIE_Y - 1)
    _strut(canvas, rng, (CX - 3, TIE_Y - 3), (CX - 13, _barge_y(CX - 13)))
    _strut(canvas, rng, (CX + 2, TIE_Y - 3), (CX + 12, _barge_y(CX + 12)))
    # knee braces under the tie beam
    _strut(canvas, rng, (POSTS[0] + POST_W, TIE_Y + 9), (POSTS[0] + POST_W + 6, TIE_Y + 4))
    _strut(canvas, rng, (POSTS[1] - 1, TIE_Y + 9), (POSTS[1] - 7, TIE_Y + 4))


def _windlass(canvas, rng):
    """The axle through both posts, its coil of rope, the crank on the right, the rope down to the bucket."""
    log = _wood(PALETTE, rng, (124, 88, 56), grey_chance=0.0)
    x0, x1 = POSTS[0] - 2, POSTS[1] + POST_W + 1
    for x in range(x0, x1 + 1):
        canvas.put(x, AXLE_Y - 1, WOOD_INK)
        for i, k in enumerate((1.22, 1.02, 0.80)):
            canvas.put(x, AXLE_Y + i, _grain(shade(log, k), rng))
        canvas.put(x, AXLE_Y + 3, WOOD_INK)
    canvas.put(x0 - 1, AXLE_Y + 1, WOOD_INK)
    # the coil: turns of rope wound round the axle, a little fatter than it
    cl, cr = CX - 7, CX + 5
    for x in range(cl, cr + 1):
        canvas.put(x, AXLE_Y - 2, WOOD_INK)
        canvas.put(x, AXLE_Y + 4, WOOD_INK)
        for y in range(AXLE_Y - 1, AXLE_Y + 4):
            v = y - (AXLE_Y - 1)
            turn = (x - cl + v) % 3
            k = (1.15, 1.0, 0.78, 0.9, 0.7)[v] * (0.82 if turn == 0 else 1.0)
            canvas.put(x, y, shade(ROPE, k))
    for y in range(AXLE_Y - 1, AXLE_Y + 4):
        canvas.put(cl - 1, y, shade(ROPE_DARK, 0.7))
        canvas.put(cr + 1, y, shade(ROPE_DARK, 0.7))
    # the crank: an iron arm down off the axle's end and its wooden grip out to the right
    ex = x1 + 1
    for y in range(AXLE_Y + 1, AXLE_Y + 8):
        canvas.put(ex, y, IRON_LIT if y < AXLE_Y + 3 else IRON)
        canvas.put(ex + 1, y, shade(IRON, 0.7))
    for x in range(ex, ex + 5):
        canvas.put(x, AXLE_Y + 7, IRON)
    for x in range(ex + 2, ex + 6):
        canvas.put(x, AXLE_Y + 8, shade(log, 1.1))
        canvas.put(x, AXLE_Y + 9, shade(log, 0.8))
    # the rope off the coil down to the hanging bucket
    rope_x = CX - 3
    for y in range(AXLE_Y + 4, RIM_Y - 3):
        canvas.put(rope_x, y, ROPE if y % 3 else ROPE_DARK)
        canvas.put(rope_x + 1, y, shade(ROPE_DARK, 0.75))


def paint_well():
    rng = random.Random(zlib.crc32(b'farm_well'))
    canvas = Canvas(W_SIZE)
    _shadow(canvas, CX + 2, BASE_Y + RY - 1, RX + 6, RY + 2, 66)
    _frame(canvas, rng)
    _roof(canvas, rng)
    _windlass(canvas, rng)
    _ring(canvas, rng)
    # the bucket on the rope, hanging into the hole, and one stood on the rim
    _bucket(canvas, rng, CX - 2, RIM_Y - 4, 7, 6, water=True, handle=False)
    _bucket(canvas, rng, CX + 13, RIM_Y - 10, 7, 6, water=True)
    _tufts(canvas, rng, [(CX - RX + 1, BASE_Y + 2), (CX + RX - 3, BASE_Y + 3), (CX + 4, BASE_Y + RY + 1),
                         (POSTS[0] + 1, BASE_Y + 3)])
    return canvas.surface


# ---------------------------------------------------------------------------
# The water barrel

B_SIZE = (32, 44)
B_CX = 16
B_TOP = 9               # the top ellipse's middle row
B_BOTTOM = 37           # the foot ellipse's middle row
B_RX_END = 10           # half its width at top and bottom
B_RX_BELLY = 12         # half its width at the belly
B_RY = 3
STAVES = 9
HOOPS = (B_TOP + 2, B_TOP + 9, B_BOTTOM - 9, B_BOTTOM - 2)


def _barrel_rx(y):
    t = (y - B_TOP) / (B_BOTTOM - B_TOP)
    return B_RX_END + (B_RX_BELLY - B_RX_END) * math.sin(math.pi * max(0.0, min(1.0, t)))


#: The barrel's water levels, in quarters: 4 brim full (water_barrel.png), 0 empty (water_barrel_0.png)
BARREL_LEVELS = 4
#: The inside of the staves seen above water standing lower, in shadow, darkest deep down
INNER_WOOD = (92, 62, 38)


def paint_barrel(level=BARREL_LEVELS):
    """The barrel with water `level` quarters up (BARREL_LEVELS full): the lower the water, the more of
    the staves' shadowed inside shows above it and the darker it lies; empty, only the inside and its floor."""
    rng = random.Random(zlib.crc32(b'water_barrel'))
    fill = level / BARREL_LEVELS
    canvas = Canvas(B_SIZE)
    _shadow(canvas, B_CX + 2, B_BOTTOM + B_RY - 1, B_RX_BELLY + 2, B_RY + 2, 70)
    staves = [_wood(PALETTE, rng, (132, 92, 56), grey_chance=0.15) for _ in range(STAVES)]
    # the body, row by row from the top ellipse's front edge to the foot's
    for x in range(B_CX - B_RX_BELLY - 1, B_CX + B_RX_BELLY + 2):
        for y in range(B_TOP - B_RY, B_BOTTOM + B_RY + 2):
            rx = _barrel_rx(y)
            dx = x - B_CX + 0.5
            if abs(dx) > rx:
                continue
            s = _ellipse_s(dx, rx)
            top = B_TOP + B_RY * s
            bottom = B_BOTTOM + B_RY * s
            if y < top or y > bottom:
                continue
            theta = math.asin(max(-1.0, min(1.0, dx / rx)))
            pos = (theta / math.pi + 0.5) * STAVES
            idx = min(STAVES - 1, int(pos))
            frac = pos - idx
            light = 1.08 - 0.34 * (dx / rx) - 0.25 * (1 - s)
            col = _grain(staves[idx], rng)
            if frac < 0.14 and abs(dx) < rx - 1:
                col = shade(staves[idx], 0.62)        # the joint between staves
            canvas.put(x, y, shade(col, light))
    # the outline down its sides and under its foot
    for y in range(B_TOP, B_BOTTOM + 1):
        rx = _barrel_rx(y)
        canvas.put(round(B_CX - rx - 1), y, WOOD_INK)
        canvas.put(round(B_CX + rx), y, WOOD_INK)
    for x in range(B_CX - B_RX_END, B_CX + B_RX_END):
        s = _ellipse_s(x - B_CX + 0.5, B_RX_END)
        canvas.put(x, round(B_BOTTOM + B_RY * s) + 1, WOOD_INK)
    # the hoops: iron bands following the curve, lit along their top, a rivet each
    for i, hy in enumerate(HOOPS):
        rx = _barrel_rx(hy)
        for x in range(round(B_CX - rx - 1), round(B_CX + rx) + 1):
            dx = x - B_CX + 0.5
            s = _ellipse_s(dx, rx + 1)
            y = round(hy + B_RY * s)
            k = 1.0 - 0.3 * (dx / rx)
            canvas.put(x, y, shade(IRON_LIT, k))
            canvas.put(x, y + 1, shade(IRON, k))
            canvas.put(x, y + 2, shade(WOOD_INK, 1.0))
        canvas.put(B_CX - 4 + i % 2 * 6, round(hy + B_RY * 0.95), (176, 176, 180))
    # the top: the staves' end grain round the rim, brim full of water showing the sky
    for y in range(B_TOP - B_RY - 1, B_TOP + B_RY + 2):
        for x in range(B_CX - B_RX_END - 1, B_CX + B_RX_END + 1):
            dx, dy = x - B_CX + 0.5, y - B_TOP + 0.5
            outer = (dx / (B_RX_END + 0.5)) ** 2 + (dy / (B_RY + 0.5)) ** 2
            if outer > 1:
                continue
            inner_ry = B_RY - 0.9
            inner = (dx / (B_RX_END - 1.2)) ** 2 + (dy / inner_ry) ** 2
            # the water's surface shows below this row: the whole opening when full, none when empty
            waterline = inner_ry * (1 - 2 * fill) - 0.5
            if inner > 1:
                col = shade(PALETTE.end_grain, 1.05 - 0.25 * (dx / B_RX_END) - 0.12 * (dy / B_RY))
            elif fill > 0 and dy >= waterline:
                t = (dx / B_RX_END + 1) / 2
                col = tuple(round(a * (1 - t) + b * t) for a, b in zip(WATER_SKY, WATER))
                if fill < 1:
                    col = shade(col, 0.62 + 0.3 * fill)  # lower in the barrel, less sky in it
                elif dy < -0.8:
                    col = shade(col, 0.78)              # the rim's shadow on the water
            else:
                # the staves' inside, lit from the left and darker down towards the water or the floor
                down = (dy + inner_ry) / (2 * inner_ry)
                col = shade(INNER_WOOD, 0.95 - 0.45 * down + 0.18 * (-dx / B_RX_END))
                if fill == 0 and dy > 0.6:
                    col = shade(INNER_WOOD, 0.4)        # the dry floor, deep down
            canvas.put(x, y, col)
    for x in range(B_CX - B_RX_END, B_CX + B_RX_END):
        s = _ellipse_s(x - B_CX + 0.5, B_RX_END + 0.5)
        canvas.put(x, round(B_TOP - B_RY * s) - 1, WOOD_INK)
    shine = ((B_CX - 5, B_TOP), (B_CX - 4, B_TOP), (B_CX - 3, B_TOP + 1), (B_CX + 2, B_TOP - 1))
    if 0 < fill < 1:
        shine = ((B_CX - 4, B_TOP + 1), (B_CX - 3, B_TOP + 1))     # a glint on the low water only
    for x, y in shine if fill > 0 else ():
        canvas.put(x, y, WATER_SHINE if fill == 1 else WATER_SKY)
    # the tap: a wooden spigot low on the front, a drip under it, a darker wet patch on the ground
    tx, ty = B_CX + 4, B_BOTTOM - 4
    for x, y, c in ((tx, ty, WOOD_INK), (tx + 1, ty, WOOD_INK), (tx + 2, ty, WOOD_INK),
                    (tx, ty + 1, (150, 110, 70)), (tx + 1, ty + 1, (130, 94, 60)), (tx + 2, ty + 1, (100, 70, 44)),
                    (tx + 1, ty - 1, (150, 110, 70)), (tx + 1, ty - 2, WOOD_INK), (tx + 3, ty + 1, WOOD_INK),
                    (tx, ty + 2, WOOD_INK), (tx + 1, ty + 2, WOOD_INK), (tx + 2, ty + 2, WOOD_INK),
                    (tx + 2, ty + 3, WATER_SKY if fill > 0 else None)):
        if c is not None:                           # an empty barrel does not drip
            canvas.put(x, y, c)
    _tufts(canvas, rng, [(B_CX - B_RX_END - 1, B_BOTTOM + 2), (B_CX + B_RX_END, B_BOTTOM + 3)])
    return canvas.surface


PICTURES = {'farm_well.png': paint_well, 'water_barrel.png': paint_barrel,
            # the barrel lower than full, its level in quarters (player_farm_pictures.barrel_picture)
            **{f'water_barrel_{level}.png': (lambda level=level: paint_barrel(level))
               for level in range(BARREL_LEVELS)}}


def preview(path):
    pictures = [paint() for paint in PICTURES.values()]
    scale = 5
    pad = 12
    width = sum(p.get_width() for p in pictures) * (1 + scale) + pad * (2 * len(pictures) + 1)
    height = max(p.get_height() for p in pictures) * scale + pad * 2
    sheet = pygame.Surface((width, height))
    sheet.fill((96, 138, 64))
    x = pad
    for p in pictures:
        sheet.blit(p, (x, pad))
        x += p.get_width() + pad
    for p in pictures:
        sheet.blit(pygame.transform.scale_by(p, scale), (x, pad))
        x += p.get_width() * scale + pad
    pygame.image.save(sheet, path)
    print(f'saved {path}')


def write():
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, paint in PICTURES.items():
        path = os.path.join(OUT_DIR, name)
        if os.path.exists(path):
            os.makedirs(BACKUP_DIR, exist_ok=True)
            shutil.copy2(path, os.path.join(BACKUP_DIR, name))
        pygame.image.save(paint(), path)
        print(f'wrote {path}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--preview', metavar='PNG')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args(argv)
    pygame.init()
    if args.preview:
        preview(args.preview)
    if args.write:
        write()
    if not (args.preview or args.write):
        parser.print_help()


if __name__ == '__main__':
    sys.exit(main())
