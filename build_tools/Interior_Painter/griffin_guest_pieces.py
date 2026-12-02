"""The Grey Griffin's guest floor, painted by code (docs/interior_grey_griffin.md, G3).

The rooms let to travellers over the taproom, in the taproom's colours (griffin_pieces.py): the inner walls
cut low as in a doll's house (`inner_wall`), their doors shut and open (`door_leaf`), the iron-studded door
to the innkeeper's private stair in the back wall (`studded_door`), the balcony door in the front wall seen
from above (`balcony_door_top`, `balcony_sill`), the stair's head with its railing (`stair_head`), and the
rooms' furniture: beds of four sorts (the player's, the warm room's, the cot, the common room's shared bed
with two sleepers in it and the best room's curtained bed), straw pallets, chests, a merchant's bale, a
washstand, a stool with a candle, a chamber pot, a chair, a woven rug, a rush runner, a pail and boots.

Every function returns a pygame Surface (with its own transparency); furniture gets the outline
(`outlined`, one pixel more on each side), the walls and doors are painted to the exact size the game
places them at (see `inner_wall`).
"""

import math

import pygame

from griffin_pieces import (CLAY, CLOTH_RED, IRON, LINEN, OAK, OAK_LIGHT, PEWTER, PLASTER, _GRAIN, _tankard,
                            stool)
from paint_kit import Canvas, jitter, mix, outlined, rng, shade, speckle

WALL_CUT = 12                   # how high the inner walls stand, cut low (their `Height` on the Room layer)
STRAW = (190, 162, 104)
WOOL_RUSSET = (150, 84, 54)     # the player's blanket
WOOL_GREEN = (88, 104, 70)      # the warm room's
WOOL_GREY = (124, 118, 104)     # the cot's and the pallets'
WOOL_BROWN = (118, 92, 66)      # the common room's, patched
WOAD = (74, 88, 122)
CANVAS = (176, 160, 128)
ROPE = (150, 124, 84)
OCHRE = (186, 140, 66)


# ---------------------------------------------------------------- the inner walls and their doors

def _plaster_face(c, r, x0, x1, top, bottom, seed_x=0):
    """The plaster of a cut-low wall's face, an oak sill beam along its foot."""
    for y in range(top, bottom):
        for x in range(x0, x1):
            k = 0.92 + 0.06 * _GRAIN.at(x + seed_x, y * 5) * 0.5
            c.put(x, y, speckle(shade(PLASTER, k * 0.86), r, 0.05, 0.03))
    for y in range(max(top, bottom - 4), bottom):
        for x in range(x0, x1):
            k = (1.15 if y == bottom - 4 else (0.7 if y == bottom - 1 else 0.95))
            c.put(x, y, speckle(shade(OAK, k), r, 0.04, 0.02))


def inner_wall(w, h, height=WALL_CUT):
    """An inner wall cut low, `w` x `h` px of floor (its footprint): running across (w > h) its cut top
    seen from above (an oak plate either side of the plaster's cut core) and its face towards us, plaster
    over an oak sill beam with a post every few tiles; running down the room its cut top only, and its end
    facing us (an oak post). The picture is `w` x (h + height + 1), its bottom row the footprint's last,
    as the game places a partition (src/models/interior/interior_map.py)."""
    r = rng('griffin-inner-wall', w, h)
    H = h + height + 1
    c = Canvas(w, H)
    if w >= h:
        for y in range(h):                       # the cut top
            for x in range(w):
                if y == 0:
                    col = shade(OAK_LIGHT, 1.2)
                elif y == h - 1:
                    col = shade(OAK, 0.85)
                else:
                    col = shade(mix(PLASTER, OAK_LIGHT, 0.35), 0.98 - 0.04 * (y % 2))
                c.put(x, y, speckle(col, r, 0.06, 0.03))
        _plaster_face(c, r, 0, w, h, H, seed_x=w)
        posts = [0, w - 5] + [x for x in range(56, w - 30, 64)]
        for px in posts:                         # the posts, standing proud of the plaster
            for y in range(0, H):
                for x in range(px, px + 5):
                    if y < h:
                        k = 1.25 if y == 0 else 1.0
                    else:
                        k = 1.08 if x == px else (0.66 if x == px + 4 else 0.9)
                    c.put(x, y, speckle(shade(OAK, k), r, 0.04, 0.02))
        for x in range(w):
            c.darken(x, h, 0.78)                 # the top's edge
    else:
        for y in range(h):                       # the cut top, running down the room
            for x in range(w):
                if x == 0:
                    col = shade(OAK_LIGHT, 1.2)
                elif x == w - 1:
                    col = shade(OAK, 0.85)
                else:
                    col = shade(mix(PLASTER, OAK_LIGHT, 0.35), 0.98 - 0.04 * (x % 2))
                c.put(x, y, speckle(col, r, 0.06, 0.03))
            if y % 64 == 40:                      # a post's top, crossing it
                for x in range(w):
                    c.put(x, y, shade(OAK, 1.1))
                    c.put(x, y + 1, shade(OAK, 0.9))
        for y in range(h, H):                    # its end, facing us: a post
            for x in range(w):
                k = 1.1 if x == 0 else (0.7 if x == w - 1 else 0.92)
                c.put(x, y, speckle(shade(OAK, k * (1.15 if y == h else 1.0)), r, 0.04, 0.02))
        for x in range(w):
            c.darken(x, h, 0.75)
    return c.surface


def _jambs(c, r, w, h, H, top=0):
    """A doorway's two oak posts, their tops from `top` and their faces down to H."""
    for px in (0, w - 4):
        for y in range(top, H):
            for x in range(px, px + 4):
                k = (1.25 if y == top else 1.0) if y < top + h else                     (1.08 if x == px else (0.66 if x == px + 3 else 0.92))
                c.put(x, y, speckle(shade(OAK, k), r, 0.04, 0.02))


def door_leaf(w, h, opened, height=WALL_CUT):
    """A plank door in an inner wall's gap, `w` x `h` px of floor, cut as low as the wall: shut, its leaf
    filling the gap between two oak jambs (planks, two iron straps, a ring); open, swung north about its
    east hinge, its edge seen from above and its end facing us, the oak sill showing in the gap. The
    picture's bottom row is the gap's last; an open one reaches the leaf's length further up."""
    r = rng('griffin-door', w, h)
    leaf = w - 8
    H = h + height + 1
    if not opened:
        c = Canvas(w, H)
        for y in range(h):                       # the leaf's top edge, in the middle of the wall
            for x in range(4, w - 4):
                if h // 2 - 1 <= y <= h // 2:
                    c.put(x, y, shade(OAK_LIGHT, 1.15 if y == h // 2 - 1 else 0.85))
        for y in range(h, H):                    # its face: upright planks
            for x in range(4, w - 4):
                plank = (x - 4) // 8
                k = (1.0, 0.94, 1.04, 0.96)[plank % 4]
                if (x - 4) % 8 == 7:
                    k *= 0.8
                k *= 0.97 + 0.06 * _GRAIN.at(y * 3, x)
                k *= 1.1 if y == h else 1.0
                c.put(x, y, speckle(shade(OAK_LIGHT, k * 1.02), r, 0.04, 0.02))
        for x in range(5, w - 12):               # a strap, and the ring
            c.put(x, h + 5, shade(IRON, 1.2 if x < 8 else 1.0))
        c.put(w - 10, h + 6, IRON)
        c.put(w - 9, h + 7, IRON)
        c.put(w - 11, h + 7, IRON)
        c.put(w - 10, h + 8, IRON)
        _jambs(c, r, w, h, H)
        return c.surface
    up = leaf - 2
    c = Canvas(w, H + up)
    for y in range(H + up - h, H + up):          # the sill, worn, at the floor
        for x in range(4, w - 4):
            k = 1.15 if y == H + up - h else (0.7 if y == H + up - 1 else 0.95)
            c.put(x, y, speckle(shade(OAK, k), r, 0.04, 0.02))
    hx = w - 7                                   # hung on the east jamb
    for y in range(0, up + h // 2):              # the open leaf's top edge, swung into the room
        for x in range(hx, hx + 3):
            c.put(x, y, shade(OAK_LIGHT, 1.2 if x == hx else (0.75 if x == hx + 2 else 1.0)))
    for y in range(up + h // 2, up + h // 2 + height):      # its end, facing us
        for x in range(hx, hx + 3):
            c.put(x, y, shade(OAK, 0.85 if x < hx + 2 else 0.6))
    c.put(hx + 1, up + h // 2 + 3, IRON)
    _jambs(c, r, w, h, H + up, top=up)
    return c.surface


def studded_door(w, step=8, tall=56):
    """The door to the innkeeper's private stair, in the back wall: oak planks under a shallow arch, studded
    with iron and hung on long strap hinges, a heavy lock plate; a stone step before it on the floor.
    The picture is `w` x (tall + step), the step its bottom `step` rows."""
    r = rng('griffin-studded', w)
    c = Canvas(w, tall + step)
    for y in range(tall):
        for x in range(w):
            if y < 6:                               # the arch: the corners cut away
                if (x - w / 2) ** 2 / (w / 2) ** 2 + (6 - y) ** 2 / 36 > 1.0 and y < 6:
                    continue
            frame = x < 3 or x >= w - 3 or y < 3
            if frame:
                c.put(x, y, speckle(shade(OAK, 1.15 if x < 3 else 0.8), r, 0.04, 0.02))
                continue
            plank = (x - 3) // 6
            k = (0.96, 0.88, 1.0, 0.9, 0.98)[plank % 5] * (0.97 + 0.06 * _GRAIN.at(y * 3, x))
            if (x - 3) % 6 == 5:
                k *= 0.6
            c.put(x, y, speckle(shade(OAK, k * 1.08), r, 0.04, 0.02))
    for sy in (12, tall - 14):                       # strap hinges
        for x in range(3, w - 8):
            c.put(x, sy, shade(IRON, 1.2))
            c.put(x, sy + 1, shade(IRON, 0.8))
    for y in range(10, tall - 4, 7):                 # studs
        for x in range(7, w - 4, 7):
            c.put(x, y, shade(IRON, 1.4))
            c.put(x + 1, y + 1, shade(IRON, 0.6))
    c.rect(w - 11, tall // 2 - 3, 6, 8, shade(IRON, 1.1), None, None, True)
    c.put(w - 8, tall // 2, (20, 18, 16))
    for y in range(tall, tall + step):               # the step
        for x in range(w):
            k = 1.15 if y == tall else (0.75 if y == tall + step - 1 else 0.95)
            c.put(x, y, speckle(shade((130, 122, 106), k), r, 0.08, 0.05))
    return c.surface


def balcony_door_top(w, cap):
    """The balcony door in the front wall, seen from above in the wall's top: two oak posts and the leaf
    between, a thread of daylight showing round it."""
    r = rng('griffin-balcony', w)
    c = Canvas(w, cap)
    for y in range(cap):
        for x in range(w):
            if x < 5 or x >= w - 5:
                k = 1.2 if y == 0 else (0.7 if y == cap - 1 else 0.95)
                c.put(x, y, speckle(shade(OAK, k), r, 0.04, 0.02))
            elif 3 <= y <= 5:
                c.put(x, y, shade(OAK_LIGHT, 1.1 if y == 3 else 0.85))
            elif y in (2, 6):
                c.put(x, y, (236, 220, 170))         # light round the leaf
    return c.surface


def balcony_sill(w, h):
    """The balcony door's sill on the floor, a line of daylight under the leaf."""
    r = rng('griffin-balcony-sill', w)
    c = Canvas(w, h)
    for y in range(h):
        for x in range(w):
            col = shade(OAK, 1.15 if y == 0 else 0.9)
            if y >= h - 2 and 5 <= x < w - 5:
                col = mix(col, (240, 226, 180), 0.6)
            c.put(x, y, speckle(col, r, 0.04, 0.02))
    return c.surface


# ---------------------------------------------------------------- the stair's head

STAIR_HEAD = (80, 28)           # the hole in the floor, px of floor (the flight below rises east)
RAIL = 18                       # how high its railing stands


def stair_head():
    """The hole the stair comes up through, the treads going down west into the dark under the floor
    (the flight in the taproom rises east), a railing along its open side and its west end."""
    r = rng('griffin-stair-head')
    W, D = STAIR_HEAD
    c = Canvas(W, D + RAIL)
    top = RAIL
    for y in range(top, top + D):                # the well: treads, lighter towards the top step in the east
        for x in range(W):
            t = x / (W - 1)
            tread = (x // 10) % 2
            k = (0.25 + 0.75 * t ** 1.4) * (1.0 if tread else 0.82)
            if x % 10 == 0:
                k *= 0.6
            c.put(x, y, speckle(shade(OAK_LIGHT, k), r, 0.04, 0.02))
    for x in range(W):                           # the floor's cut edge round it
        c.put(x, top, shade(OAK, 0.9))
    for y in range(top, top + D):                # the trimmer at its west end
        for x in range(0, 3):
            c.put(x, y, shade(OAK, 1.0))
    # the railing: a top rail along the south edge, balusters, three posts; along the west end its top rail
    south = top + D - 1
    for x in range(W):
        for y in (south - RAIL, south - RAIL + 1, south - RAIL + 2):
            c.put(x, y, shade(OAK_LIGHT, (1.2, 1.0, 0.7)[y - south + RAIL]))
    for x in range(4, W - 2, 6):
        for y in range(south - RAIL + 3, south + 1):
            c.put(x, y, shade(OAK, 0.95))
            c.put(x + 1, y, shade(OAK, 0.7))
    for px in (0, W // 2 - 2, W - 4):
        for y in range(south - RAIL - 2, south + 1):
            for x in range(px, px + 4):
                c.put(x, y, shade(OAK, 1.15 if x == px else (0.6 if x == px + 3 else 0.9)))
    for y in range(top - RAIL, south - RAIL):    # the west end's rail, seen from above
        for x in range(0, 3):
            c.put(x, y, shade(OAK_LIGHT, 1.15 if x == 0 else 0.8))
    return outlined(c.surface)


# ---------------------------------------------------------------- beds

def _blanket(c, r, x0, y0, x1, y1, colour, hang=3, patched=False):
    for y in range(y0, y1):
        for x in range(x0, x1):
            folds = math.sin((x * 0.9 + y * 0.45) * 0.42) + 0.6 * math.sin((x * 0.3 - y * 0.7) * 0.5)
            k = 1.0 + 0.07 * folds
            if x < x0 + hang or x >= x1 - hang:
                k *= 0.74                         # hanging down over the rails
            col = colour
            if patched and ((x // 14) + (y // 12)) % 3 == 0:
                col = shade(mix(colour, OCHRE, 0.3), 0.95)
            c.put(x, y, speckle(shade(col, k), r, 0.06, 0.03))
    for x in range(x0 + 1, x1 - 1):              # the turned-down edge, a band of linen
        c.put(x, y0, shade(LINEN, 1.05))
        c.put(x, y0 + 1, shade(LINEN, 0.95))
        c.put(x, y0 + 2, shade(LINEN, 0.8))
        c.put(x, y0 + 3, shade(colour, 0.7))


def _bolster(c, r, x0, y0, w):
    pillow = Canvas(w, 12)
    pillow.ellipse(w / 2, 6, w / 2 - 1, 5, LINEN, r)
    for x in range(6, w - 6, 6):
        pillow.put(x, 6, shade(LINEN, 0.86))
    c.surface.blit(outlined(pillow.surface, (120, 108, 88)), (x0, y0))


def _head(c, cx, cy, hair):
    """A sleeper's head on the bolster: hair, an ear, the face turned away."""
    c.ellipse(cx, cy, 4.5, 3.6, hair)
    c.put(cx + 3, cy + 1, (206, 160, 128))
    c.put(cx - 2, cy + 3, (196, 150, 120))


def guest_bed(W, H, blanket, posts=True, seed='guest'):
    """An oak bed along a wall, its head to the north: a headboard facing us between two posts, a linen
    sheet over the straw mattress, a bolster, a wool blanket over the lower two thirds and a foot rail."""
    r = rng('griffin-bed', seed)
    c = Canvas(W, H)
    head = 14
    c.rect(3, 2, W - 6, head - 2, shade(OAK, 1.05), r, 'h')
    for x in range(4, W - 4, 7):                 # the headboard's panels
        for y in range(4, head - 2):
            c.darken(x, y, 0.75)
    if posts:
        for px in (0, W - 5):
            c.rect(px, 0, 5, head + 4, shade(OAK, 1.15), r, 'v')
            c.put(px + 2, 0, shade(OAK_LIGHT, 1.3))
    c.rect(1, head, 4, H - head - 7, shade(OAK_LIGHT, 0.85), r, 'v')
    c.rect(W - 5, head, 4, H - head - 7, shade(OAK_LIGHT, 0.7), r, 'v')
    for y in range(head, H - 7):                 # the sheet
        for x in range(5, W - 5):
            k = 1.0 - 0.05 * ((x * 5 + y * 3) % 11 == 0)
            c.put(x, y, speckle(shade(LINEN, k), r, 0.05, 0.03))
    _bolster(c, r, 6, head + 1, W - 12)
    _blanket(c, r, 0, head + 28, W, H - 5, blanket)
    c.rect(0, H - 7, W, 7, shade(OAK, 0.85), r, 'h')       # the foot rail, facing us
    if posts:
        for px in (0, W - 5):
            c.rect(px, H - 10, 5, 10, shade(OAK, 1.0), r, 'v')
    return outlined(c.surface)


def cot():
    """A narrow cot on low legs: a canvas mattress, a grey blanket, no headboard to speak of."""
    r = rng('griffin-cot')
    W, H = 34, 74
    c = Canvas(W, H)
    c.rect(1, 2, W - 2, 6, shade(OAK, 0.9), r, 'h')
    for y in range(8, H - 6):
        for x in range(2, W - 2):
            c.put(x, y, speckle(shade(CANVAS, 0.96 + 0.05 * ((y // 4) % 2)), r, 0.06, 0.03))
    _bolster(c, r, 4, 9, W - 8)
    _blanket(c, r, 1, 30, W - 1, H - 5, WOOL_GREY, hang=2)
    c.rect(1, H - 6, W - 2, 4, shade(OAK, 0.8), r, 'h')
    for lx in (2, W - 5):
        for y in range(H - 2, H):
            for x in range(lx, lx + 3):
                c.put(x, y, shade(OAK, 0.6))
    return outlined(c.surface)


def shared_bed():
    """The common room's big bed, the cheapest in town: a wide frame, one long bolster and a patched brown
    blanket with two sleepers under it, their heads on the bolster and their shapes in the wool."""
    r = rng('griffin-shared-bed')
    W, H = 86, 78
    c = Canvas(W, H)
    head = 12
    c.rect(2, 2, W - 4, head - 2, shade(OAK, 0.92), r, 'h')
    for px in (0, W - 5):
        c.rect(px, 0, 5, head + 3, shade(OAK, 1.05), r, 'v')
    for y in range(head, H - 7):
        for x in range(4, W - 4):
            c.put(x, y, speckle(shade(STRAW, 0.95 + 0.06 * ((x * 3 + y) % 5 == 0)), r, 0.08, 0.04))
    _bolster(c, r, 5, head + 1, W - 10)
    _head(c, 24, head + 6, (70, 46, 30))
    _head(c, 58, head + 7, (150, 136, 120))
    _blanket(c, r, 0, head + 16, W, H - 5, WOOL_BROWN, patched=True)
    for cx in (24, 58):                          # the sleepers' shapes under it, a shoulder and a hip
        for (dy, rx, ry) in ((10, 10, 6), (30, 9, 7)):
            for y in range(head + 16 + dy - ry, head + 16 + dy + ry):
                for x in range(cx - rx, cx + rx):
                    d = ((x - cx) / rx) ** 2 + ((y - head - 16 - dy) / ry) ** 2
                    if d < 1 and c.opaque(x, y):
                        c.darken(x, y, 1.0 + 0.14 * (1 - d) * (1 if y < head + 16 + dy else -0.6))
    c.rect(0, H - 7, W, 7, shade(OAK, 0.75), r, 'h')
    return outlined(c.surface)


CURTAIN_HEIGHT = 40             # how high the curtained bed's tester stands over the floor


def curtained_bed():
    """The best room's bed under a tester: its canopy seen from above (red wool, a fringed valance round
    it, four post tops), and its front, the curtains drawn back to the posts and tied, the bed's foot and
    its blanket between them in the shade under the canopy."""
    r = rng('griffin-curtained-bed')
    W, foot = 60, 72
    H = foot + CURTAIN_HEIGHT
    c = Canvas(W, H)
    for y in range(0, foot):                     # the canopy's top, gathered in pleats
        for x in range(W):
            k = 1.0 + 0.08 * math.sin(x * 0.8) - 0.12 * (y / foot)
            c.put(x, y, speckle(shade(CLOTH_RED, k), r, 0.05, 0.03))
    for y in range(foot):                        # its valance's top edge, ochre
        for x in (0, 1, W - 2, W - 1):
            c.put(x, y, shade(OCHRE, 0.9))
    for x in range(W):
        c.put(x, 0, shade(OCHRE, 1.1))
        c.put(x, 1, shade(OCHRE, 0.9))
    for px, py in ((0, 0), (W - 4, 0), (0, foot - 4), (W - 4, foot - 4)):   # the posts' tops
        c.rect(px, py, 4, 4, shade(OAK, 1.2), None, None, True)
    front = foot
    for y in range(front, front + 7):            # the valance, fringed
        for x in range(W):
            k = 1.05 if y == front else 0.9
            col = CLOTH_RED if (x // 4) % 2 else shade(CLOTH_RED, 0.9)
            c.put(x, y, shade(col, k))
    for x in range(0, W, 2):
        c.put(x, front + 7, shade(OCHRE, 0.9))
    for y in range(front + 7, H):                # the shade under the canopy, the bed in it
        for x in range(4, W - 4):
            t = (y - front - 7) / (H - front - 7)
            c.put(x, y, shade((60, 40, 30), 0.7 + 0.5 * t))
    _bolster(c, r, 10, front + 9, W - 20)
    for y in range(front + 16, H - 6):           # the blanket, woad, over the foot
        for x in range(8, W - 8):
            fold = 1.0 + 0.08 * math.sin(x * 0.7 + y * 0.3)
            c.put(x, y, speckle(shade(WOAD, fold * (0.85 + 0.25 * (y - front - 16) / 20)), r, 0.05, 0.03))
    c.rect(4, H - 6, W - 8, 6, shade(OAK, 0.95), r, 'h')        # the foot rail
    for side in (0, 1):                          # the curtains, drawn back and tied
        for y in range(front + 7, H - 2):
            t = (y - front - 7) / (H - front - 9)
            width = round(11 - 6 * math.sin(t * math.pi) ** 2)
            for i in range(width):
                x = 4 + i if side == 0 else W - 5 - i
                fold = 1.0 + 0.18 * math.sin(i * 1.5)
                c.put(x, y, speckle(shade(CLOTH_RED, fold * (1.05 if side == 0 else 0.85)), r, 0.04, 0.02))
        ty = front + 7 + (H - front - 9) // 2
        for i in range(6):
            c.put((5 + i) if side == 0 else (W - 6 - i), ty, OCHRE)
    for px in (0, W - 4):                        # the front posts
        for y in range(front - 2, H):
            for x in range(px, px + 4):
                c.put(x, y, shade(OAK, 1.12 if x == px else (0.6 if x == px + 3 else 0.9)))
    return outlined(c.surface)


def straw_pallet(seed=0):
    """A straw pallet on the floor, a grey blanket rolled at its head."""
    r = rng('griffin-pallet', seed)
    W, H = 40, 26
    c = Canvas(W, H)
    for y in range(2, H - 1):
        for x in range(1, W - 1):
            edge = min(x, W - 1 - x, y - 2, H - 2 - y)
            if edge < 2 and r.random() < 0.3:
                continue
            k = 0.94 + 0.12 * ((x * 7 + y * 3) % 5 == 0) - (0.1 if edge == 0 else 0)
            c.put(x, y, speckle(shade(STRAW, k), r, 0.1, 0.06))
    for y in range(3, 10):                       # the roll
        for x in range(4, W - 4):
            k = 1.1 - 0.3 * abs(y - 6) / 4
            c.put(x, y, speckle(shade(WOOL_GREY, k), r, 0.05, 0.03))
    for _ in range(14):                          # straws strayed
        x, y = r.randint(0, W - 3), r.choice((r.randint(0, 3), r.randint(H - 3, H - 1)))
        c.put(x, y, STRAW)
        c.put(x + 1, y, shade(STRAW, 0.85))
    return c.surface


# ---------------------------------------------------------------- the rooms' other furniture

def iron_chest():
    """A travelling chest, iron-bound at its corners and across, with a domed lid."""
    r = rng('griffin-iron-chest')
    W, H = 40, 30
    c = Canvas(W, H)
    for y in range(0, 12):
        for x in range(W):
            k = 1.08 - 0.06 * abs(y - 4) / 4
            c.put(x, y, speckle(shade(OAK_LIGHT, k * 0.92), r, 0.05, 0.03))
    c.rect(0, 12, W, H - 12, shade(OAK, 1.05), r, 'v')
    for x in range(W):
        c.darken(x, 12, 0.6)
    for sx in (0, 12, W - 15, W - 3):            # the bands
        for y in range(H):
            for x in range(sx, sx + 3):
                c.put(x, y, shade(IRON, 1.25 if x == sx else 0.9))
        for ry in (4, 10, 18, 26):
            c.put(sx + 1, ry, (150, 146, 138))
    c.rect(W // 2 - 3, 14, 7, 7, shade(IRON, 1.1), None, None, True)
    c.put(W // 2, 17, (20, 18, 16))
    return outlined(c.surface)


def merchants_bale():
    """A bale of cloth sewn in canvas and roped crosswise, the merchant's mark inked on it."""
    r = rng('griffin-bale')
    W, H = 30, 24
    c = Canvas(W, H)
    for y in range(0, 10):                       # its top
        for x in range(1, W - 1):
            c.put(x, y, speckle(shade(CANVAS, 1.08), r, 0.06, 0.04))
    for y in range(10, H):                       # its front, bulging
        for x in range(0, W):
            k = 0.95 - 0.12 * abs(x - W / 2) / (W / 2)
            c.put(x, y, speckle(shade(CANVAS, k), r, 0.06, 0.04))
    for x in range(W):                           # the ropes
        c.put(x, 4, ROPE)
        c.put(x, 16, shade(ROPE, 0.9))
    for y in range(H):
        c.put(W // 2, y, shade(ROPE, 1.05 if y < 10 else 0.85))
    ink = (50, 40, 36)                           # the mark: a cross on a staff with a hook
    mx, my = 7, 13
    for i in range(7):
        c.put(mx + 2, my - 3 + i, ink)
    for i in range(5):
        c.put(mx + i, my - 1, ink)
    c.put(mx + 3, my + 3, ink)
    c.put(mx + 4, my + 2, ink)
    return outlined(c.surface)


def linen_chest():
    """A linen chest with a plain carved front, folded linen laid on its lid."""
    r = rng('griffin-linen-chest')
    W, H = 42, 30
    c = Canvas(W, H)
    c.rect(0, 0, W, 12, shade(OAK_LIGHT, 1.02), r, 'h')
    c.rect(0, 12, W, H - 12, shade(OAK_LIGHT, 0.86), r, 'v')
    for x in range(W):
        c.darken(x, 12, 0.6)
    for px in (5, 17, 29):                        # carved panels with a fold
        for y in range(15, H - 4):
            c.darken(px, y, 0.72)
            c.darken(px + 8, y, 1.1)
            if y % 3 == 0:
                c.darken(px + 4, y, 0.85)
    for y in range(1, 9):                         # the folded linen
        for x in range(6, 30):
            k = 1.08 if y in (1, 4) else (0.84 if y in (3, 6, 8) else 1.0)
            c.put(x, y, shade(LINEN, k))
    return outlined(c.surface)


def washstand():
    """A small stand with a pewter basin and a clay jug on it, a towel over its rail."""
    r = rng('griffin-washstand')
    W, H = 30, 34
    c = Canvas(W, H)
    for y in range(8, 18):
        for x in range(W):
            c.put(x, y, speckle(shade(OAK_LIGHT, 1.12 if y == 8 else 1.0), r, 0.04, 0.02))
    c.rect(0, 18, W, 4, shade(OAK, 0.9), r, 'h')
    for lx in (1, W - 5):
        for y in range(22, H):
            for x in range(lx, lx + 4):
                c.put(x, y, shade(OAK, 0.72 if x < lx + 3 else 0.5))
    for y in range(24, 31):                       # the towel over the low rail
        for x in range(5, 16):
            c.put(x, y, shade(LINEN, 1.0 if y < 29 else 0.85))
    c.ellipse(11, 12, 8, 3.2, PEWTER)              # the basin with water in it
    c.ellipse(11, 12, 6, 2.0, (112, 124, 132), lit=False)
    jx = 23                                         # the jug
    for y in range(1, 14):
        t = (y - 1) / 13
        half = 2 + round(2.5 * math.sin(t * math.pi * 0.9 + 0.3))
        for x in range(jx - half, jx + half + 1):
            k = 1.2 if x == jx - half else (0.7 if x == jx + half else 1.0)
            c.put(x, y, shade(CLAY, k))
    c.put(jx + 4, 4, shade(CLAY, 0.7))
    c.put(jx + 5, 5, shade(CLAY, 0.7))
    c.put(jx + 5, 6, shade(CLAY, 0.7))
    return outlined(c.surface)


def candle_stool():
    """A stool by the bed with a tallow candle on a pewter dish. Returns (surface, candle)."""
    base = stool()                                 # already outlined, 18 x 20
    c = Canvas(base.get_width(), base.get_height() + 9)
    c.surface.blit(base, (0, 9))
    cx = 8
    c.ellipse(cx, 14, 3.4, 1.5, PEWTER)
    for y in range(6, 14):
        c.put(cx, y, (228, 216, 184))
        c.put(cx + 1, y, (196, 184, 152))
    c.put(cx, 5, (60, 50, 40))
    return c.surface, (cx - 1, 2)          # _with_candle adds the outline's pixel


def chamber_pot():
    r = rng('griffin-pot')
    c = Canvas(12, 10)
    for y in range(3, 10):
        half = 5 - (1 if y > 7 else 0)
        for x in range(6 - half, 6 + half):
            k = 1.2 if x == 6 - half else (0.7 if x == 5 + half else 1.0)
            c.put(x, y, speckle(shade(CLAY, k * 0.9), r))
    c.ellipse(6, 3, 5, 1.6, shade(CLAY, 1.1))
    c.ellipse(6, 3, 3.5, 0.9, (60, 40, 30), lit=False)
    return outlined(c.surface)


def chair():
    """A joined oak chair, its back to the north."""
    r = rng('griffin-chair')
    W, H = 18, 30
    c = Canvas(W, H)
    for px in (1, W - 4):                          # the back posts, rising
        for y in range(0, 22):
            for x in range(px, px + 3):
                c.put(x, y, shade(OAK, 1.1 if x == px else 0.75))
    c.rect(1, 2, W - 2, 4, shade(OAK_LIGHT, 1.0), r, 'h')
    c.rect(1, 9, W - 2, 3, shade(OAK_LIGHT, 0.9), r, 'h')
    for y in range(14, 21):                        # the seat
        for x in range(0, W):
            c.put(x, y, speckle(shade(OAK_LIGHT, 1.12 if y == 14 else 1.0), r, 0.04, 0.02))
    c.rect(0, 21, W, 2, shade(OAK, 0.85), r, 'h')
    for lx in (1, W - 4):
        for y in range(23, H):
            for x in range(lx, lx + 3):
                c.put(x, y, shade(OAK, 0.7 if x < lx + 2 else 0.5))
    return outlined(c.surface)


def woven_rug():
    """A woven woollen rug: a madder border, an ochre field with lozenges, fringes at the ends."""
    r = rng('griffin-rug')
    W, H = 66, 40
    c = Canvas(W, H)
    for y in range(H):
        for x in range(3, W - 3):
            border = min(x - 3, W - 4 - x, y, H - 1 - y)
            if border < 4:
                col = shade(CLOTH_RED, 0.95 if border in (1, 2) else 0.75)
            else:
                u, v = (x - W / 2) / 9, (y - H / 2) / 6
                lozenge = abs(u - round(u)) + abs(v - round(v))
                col = OCHRE if lozenge > 0.42 else (shade(WOAD, 1.1) if lozenge < 0.2 else shade(CLOTH_RED, 1.05))
            c.put(x, y, jitter(speckle(col, r, 0.08, 0.04), r, 3))
    for y in range(0, H, 2):                       # the fringes
        for x in (0, 1, 2, W - 3, W - 2, W - 1):
            c.put(x, y, shade(LINEN, 0.9))
    return c.surface


def rush_runner(length):
    """A runner of plaited rush matting down the corridor, frayed at its ends."""
    r = rng('griffin-runner', length)
    H = 20
    c = Canvas(length, H)
    for y in range(H):
        for x in range(length):
            if (x < 3 or x >= length - 3) and r.random() < 0.5:
                continue
            d = x + y if (y // 5) % 2 else x - y        # herringbone, the plait's slant turning each band
            plait = (d // 3) % 2
            k = (1.04 if plait else 0.93) * (0.85 if y in (0, H - 1) or y % 5 == 0 else 1.0)
            c.put(x, y, speckle(shade((170, 150, 96), k), r, 0.08, 0.05))
    return c.surface


def pail():
    """A wooden pail with an iron hoop and a rope handle."""
    r = rng('griffin-pail')
    W, H = 16, 18
    c = Canvas(W, H)
    for y in range(5, H):
        for x in range(1, W - 1):
            k = 1.0 + (0.12 if x == 1 else (-0.3 if x == W - 2 else 0)) - 0.08 * ((x // 3) % 2)
            c.put(x, y, speckle(shade(OAK_LIGHT, k), r, 0.04, 0.02))
    c.ellipse(W / 2, 5, W / 2 - 1, 2.2, shade(OAK_LIGHT, 1.1))
    c.ellipse(W / 2, 5, W / 2 - 3, 1.2, (70, 84, 92), lit=False)
    for x in range(1, W - 1):
        c.put(x, 11, shade(IRON, 1.1))
    for i in range(9):                              # the handle
        t = i / 8 * math.pi
        c.put(round(W / 2 - 6 * math.cos(t)), round(5 - 5 * math.sin(t)), ROPE)
    return outlined(c.surface)


def boots():
    """A pair of boots by the cot, one fallen over."""
    leather = (82, 56, 38)
    c = Canvas(16, 12)
    for y in range(0, 9):
        for x in range(1, 5):
            c.put(x, y, shade(leather, 1.15 if x == 1 else 0.85))
    for x in range(1, 8):
        c.put(x, 9, shade(leather, 0.8))
        c.put(x, 10, shade(leather, 0.6))
    for y in range(6, 11):                          # the other, on its side
        for x in range(8, 16):
            c.put(x, y, shade(leather, 1.0 if y < 8 else 0.75))
    return outlined(c.surface)
