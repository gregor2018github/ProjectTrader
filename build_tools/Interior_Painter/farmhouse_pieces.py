"""The Farmhouse's inside, painted by code: floors, the back wall, the beam tops, the hurdle and the furniture.

Its palette is taken from the Farmhouse's own sprite on the map (House_25.png): the daub, the timber and
the footing's stone are those colours, so inside and outside belong together. The deed
(home_deeds.json, House_22) says what is in it: beaten earth with rushes, an open hearth and no chimney
(so the walls are smoke-black up high), two windows (one shuttered, one a hole stuffed with straw) and
the old byre at the far end.

Every function returns a pygame Surface (with its own transparency); `look_test.py` lays them out.
"""

import math

import pygame

from paint_kit import T, Canvas, Noise, jitter, mix, outlined, rng, shade, speckle

# --- the palette (sampled from House_25.png, then named) ---
DAUB = (178, 154, 118)          # unwashed daub inside, warmer than the limewashed outside
TIMBER = (96, 70, 46)
BEAM_TOP = (58, 42, 30)          # the walls' tops, seen from above
STONE = (122, 110, 88)
MORTAR = (70, 62, 50)
EARTH = (112, 88, 62)
EARTH_BYRE = (92, 74, 52)
RUSH = (150, 140, 72)
RUSH_DRY = (172, 152, 92)
STRAW = (200, 170, 92)
STRAW_DARK = (150, 120, 60)
DUNG = (74, 64, 40)
PLANK = (138, 102, 64)
IRON = (58, 56, 54)
WOOL = (118, 96, 80)
LINEN = (204, 192, 166)
CLAY = (164, 96, 62)
ASH = (112, 106, 98)

WALL_H = 80                      # the back wall's face, from the wall plate's top to the floor (2.5 tiles)
CAP = 10                         # the beam tops' thickness


# ---------------------------------------------------------------- floors

EARTH_BASE = Noise('earth-base', T, 4)       # shared by every variant, so any two tiles meet
BYRE_LITTER = Noise('byre-litter', T, 4)


def floor_tile(kind, variant):
    """One 32 x 32 floor tile: 'earth' (beaten earth, trodden), 'rushes' (earth strewn with rushes)
    or 'byre' (darker earth under straw and dung). Variants differ only inside a margin, so they tile."""
    r = rng('floor', kind, variant)
    c = Canvas(T, T)
    base = EARTH_BYRE if kind == 'byre' else EARTH
    for y in range(T):
        for x in range(T):
            k = 0.94 + 0.1 * EARTH_BASE.at(x, y)
            col = speckle(shade(base, k), r, 0.07, 0.04)
            c.put(x, y, col)
    # small pebbles, a lit pixel over a dark one
    for _ in range(r.randint(2, 5)):
        x, y = r.randint(2, T - 3), r.randint(2, T - 4)
        c.put(x, y, shade((150, 136, 110), r.uniform(0.9, 1.05)))
        c.put(x, y + 1, shade(base, 0.72))
    # trodden blotches, a shade darker
    for _ in range(r.randint(1, 2)):
        cx, cy = r.randint(8, T - 9), r.randint(8, T - 9)
        rx, ry = r.randint(3, 6), r.randint(2, 4)
        for y in range(cy - ry, cy + ry + 1):
            for x in range(cx - rx, cx + rx + 1):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < 1:
                    c.darken(x, y, 0.95)
    if kind == 'rushes':
        # a few long rushes lying in a loose clump, some old and grey
        for _ in range(r.randint(3, 5)):
            colour = r.choice((RUSH, RUSH, RUSH_DRY, (128, 120, 92)))
            _strand(c, r, colour, 8, 15, margin=1, curve=0.3, shadow=0.0)
    elif kind == 'byre':
        # trampled litter: straw-coloured where it lies thick, then loose straws over it
        for y in range(T):
            for x in range(T):
                cover = BYRE_LITTER.at(x, y)
                if cover > 0.3:
                    t = min(1.0, (cover - 0.3) / 0.5)
                    col = mix(shade(EARTH_BYRE, 0.94 + 0.1 * EARTH_BASE.at(x, y)), STRAW_DARK, 0.18 + 0.27 * t)
                    if (x * 7 + y * 13 + r.randint(0, 5)) % 6 == 0:
                        col = shade(col, 1.18)
                    c.put(x, y, speckle(col, r, 0.1, 0.06))
        for _ in range(r.randint(22, 28)):
            _strand(c, r, STRAW if r.random() < 0.6 else STRAW_DARK, 3, 7, margin=1, curve=0.2, shadow=0.15)
        for _ in range(r.randint(0, 2)):
            cx, cy = r.randint(6, T - 7), r.randint(6, T - 7)
            c.ellipse(cx, cy, r.randint(2, 4), r.randint(1, 3), jitter(DUNG, r), r)
    return c.surface


def _strand(c, r, colour, shortest, longest, margin, curve=0.0, shadow=0.5):
    """A rush or a straw: a thin line at a slant, bending by `curve`, its tip paler, now and then a
    pixel of shadow under it (every pixel shadowed reads as a doubled line)."""
    length = r.randint(shortest, longest)
    angle = r.uniform(-0.7, 0.7) + (0 if r.random() < 0.7 else math.pi / 2)
    bend = r.uniform(-curve, curve)
    x, y = r.uniform(margin, T - margin), r.uniform(margin + 1, T - margin - 2)
    col = jitter(colour, r, 6)
    points = []
    for i in range(length):
        a = angle + bend * i / length
        x += math.cos(a)
        y += math.sin(a) * 0.6
        if not (margin <= x < T - margin and margin <= y < T - margin - 1):
            break
        points.append((round(x), round(y), i))
    for x, y, i in points:
        if r.random() < shadow:
            c.darken(x, y + 1, 0.86)
    for x, y, i in points:
        t = i / max(1, length - 1)
        c.put(x, y, shade(col, 0.88 + 0.22 * t))


# ---------------------------------------------------------------- the back wall

def wall_face(width, posts, byre_from=None, hearth_x=None, seed='farmhouse'):
    """The back (north) wall's face, `width` x WALL_H, in the wattle-and-daub style: a wall plate along
    the top, posts at `posts` (centres, in the wall's own pixels) with a brace in the first and last
    panel, wattle and daub between them, smoke-black up high (heavier over the hearth at `hearth_x`,
    lighter from `byre_from` on), a sill beam and a stone footing. Returns the Canvas, for
    `paint_wall_deco` to hang things on."""
    byre_from = width if byre_from is None else byre_from
    r = rng('wall', seed)
    c = Canvas(width, WALL_H)
    noise = Noise('daub', 256, 16)
    plate, sill, footing = 6, WALL_H - 16, WALL_H - 10

    # daub, sooted towards the top (worse over the hearth, little in the byre)
    for y in range(plate, sill):
        for x in range(width):
            k = 0.93 + 0.11 * noise.at(x, y * 2)
            high = 1 - (y - plate) / (sill - plate)
            soot = 0.62 if x < byre_from else 0.3
            if hearth_x is not None:
                soot += 0.3 * max(0.0, 1 - abs(x - hearth_x) / 120)
            soot *= 0.85 + 0.3 * noise.at(x * 0.5 + 900, y)       # in clouds, not a band
            k *= 1 - min(0.85, soot) * high ** 1.1
            c.put(x, y, speckle(shade(DAUB, k), r))
    # cracks, and a few patches where the daub has fallen off the wattle
    for _ in range(9):
        x, y = r.randint(10, width - 10), r.randint(plate + 6, sill - 6)
        for _ in range(r.randint(5, 12)):
            c.darken(x, y, 0.72)
            x += r.choice((-1, 0, 1))
            y += r.choice((0, 1, 1))
    for _ in range(max(1, width // 200)):
        _wattle_patch(c, r, r.randint(20, max(21, width - 20)), r.randint(40, 50))
    # the shadow under the wall plate
    for x in range(width):
        c.darken(x, plate, 0.7)
        c.darken(x, plate + 1, 0.85)

    # timber: wall plate, sill, posts and a brace
    _beam(c, r, 0, 0, width, plate, 'h')
    for px in posts:
        _beam(c, r, px - 4, plate, 8, sill - plate, 'v')
        for y in range(plate, sill):                 # its shadow on the daub to the right
            for d, k in ((0, 0.76), (1, 0.86), (2, 0.94)):
                if c.get(px + 4 + d, y) and not _is_timber(c, px + 4 + d, y):
                    c.darken(px + 4 + d, y, k)
    if len(posts) > 2:
        _brace(c, r, posts[0] + 4, sill - 1, posts[0] + 50, plate)
        _brace(c, r, posts[-1] - 4, sill - 1, posts[-1] - 46, plate)
    _beam(c, r, 0, sill, width, footing - sill, 'h')

    # the stone footing, two courses
    for row, (y0, h) in enumerate(((footing, 5), (footing + 5, 5))):
        x = -r.randint(0, 12)
        while x < width:
            w = r.randint(10, 18)
            col = jitter(shade(STONE, r.uniform(0.9, 1.05) * (1.0 if row == 0 else 0.9)), r)
            for yy in range(y0, y0 + h - 1):
                for xx in range(x, x + w - 1):
                    k = 1.12 if yy == y0 else (0.86 if yy == y0 + h - 2 else 1.0)
                    c.put(xx, yy, speckle(shade(col, k), r))
            for yy in range(y0, y0 + h):
                c.put(x + w - 1, yy, MORTAR)
            for xx in range(x, x + w):
                c.put(xx, y0 + h - 1, MORTAR)
            x += w
    for x in range(width):                            # the floor meets it in shadow
        c.darken(x, WALL_H - 1, 0.7)

    return c


#: What hangs on or is cut into a back wall, by the key a room's `Wall_Deco` or `Windows` object names:
#: (title, how it is painted). x, y are the wall's own pixels: the centre of a window, a hole or a shelf
#: and its top; the first bunch of herbs; the peg of a sickle.
WALL_DECO = {
    'window_shuttered': 'Shuttered window',
    'hole_straw': 'Hole stuffed with straw',
    'shelf_pots': 'Shelf of pots',
    'herbs': 'Herbs drying',
    'sickle': 'Sickle on a peg',
}


def paint_wall_deco(c, key, x, y, seed='farmhouse'):
    """Paint one of WALL_DECO onto the wall canvas `c`. Returns ('window', rect) for an opening the sky
    shows through, ('hole', rect) for one only a little light comes through, else None."""
    r = rng('wall-deco', seed, key, x, y)
    if key == 'window_shuttered':
        return _shuttered_window(c, r, x, y)
    if key == 'hole_straw':
        return _straw_hole(c, r, x, y)
    if key == 'shelf_pots':
        _shelf(c, r, x, y)
    elif key == 'herbs':
        _herbs(c, r, [x, x + 12, x + 25], y)
    elif key == 'sickle':
        _sickle(c, r, x, y)
    else:
        raise ValueError(f'No wall decoration {key!r}; known: {", ".join(WALL_DECO)}')
    return None


def back_wall(width, posts, partition_x, window_x, hole_x, hearth_x, shelf_x):
    """The look test's wall (look_test.py): the face with its window, hole, shelf, herbs and sickle.
    Returns (face, lights)."""
    c = wall_face(width, posts, partition_x, hearth_x)
    lights = [paint_wall_deco(c, 'window_shuttered', window_x, 15),
              paint_wall_deco(c, 'hole_straw', hole_x, 20)]
    paint_wall_deco(c, 'shelf_pots', shelf_x, 30)
    paint_wall_deco(c, 'herbs', posts[0] + 70, 6)
    paint_wall_deco(c, 'sickle', posts[1] + 7, 26)
    return c.surface, lights


def _is_timber(c, x, y):
    p = c.get(x, y)
    return p is not None and p.r < 110 and p.g < 85


def _beam(c, r, x0, y0, w, h, grain):
    c.rect(x0, y0, w, h, TIMBER, r, grain)
    for _ in range(max(1, w * h // 400)):            # knots and checks
        x, y = r.randint(x0 + 1, x0 + w - 2), r.randint(y0 + 1, y0 + h - 2)
        c.put(x, y, shade(TIMBER, 0.62))


def _brace(c, r, x0, y0, x1, y1):
    n = int(math.hypot(x1 - x0, y1 - y0))
    for i in range(n):
        t = i / n
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        for d in range(5):
            k = 1.14 if d == 0 else (0.8 if d == 4 else r.choice((1.0, 0.95, 1.03)))
            c.put(round(x), round(y) + d - 2, speckle(shade(TIMBER, k), r))
        c.darken(round(x) + 1, round(y) + 3, 0.78)


def _wattle_patch(c, r, cx, cy):
    """Daub fallen away in a ragged patch: the hazel rods showing, a lit lip of daub under it."""
    rx, ry = r.randint(6, 8), r.randint(3, 4)
    for y in range(cy - ry, cy + ry + 1):
        for x in range(cx - rx, cx + rx + 1):
            ragged = 1 + 0.35 * math.sin(x * 1.3 + y * 2.1)
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < ragged * 0.8:
                rod = (y % 3) != 2
                c.put(x, y, speckle(shade((124, 96, 64), (1.02 if rod else 0.74) * (0.9 if y == cy - ry else 1.0)), r))
    for x in range(cx - rx + 2, cx + rx - 1):
        p = c.get(x, cy + ry)
        if p and p.r > 130:
            c.darken(x, cy + ry, 1.1)


def _shuttered_window(c, r, cx, top):
    """An opening in a timber frame, its two shutters swung open beside it. Returns its opening."""
    w, h = 22, 26
    x0 = cx - w // 2
    c.rect(x0 - 3, top - 3, w + 6, h + 6, TIMBER, r, 'v')
    for y in range(top, top + h):
        for x in range(x0, x0 + w):
            c.put(x, y, (0, 0, 0), 0)               # see-through: the sky is drawn behind the wall
    c.rect(x0 - 3, top + h, w + 6, 3, shade(TIMBER, 1.1), r, 'h')     # the sill
    for sx in (x0 - 16, x0 + w + 4):                  # the open shutters
        c.rect(sx, top - 2, 12, h + 4, shade(PLANK, 0.85), r, 'v')
        for y in range(top - 2, top + h + 2):
            c.darken(sx + 6, y, 0.75)                 # the join of its two boards
        for ly in (top + 3, top + h - 4):             # ledges, a nail at each end
            for x in range(sx, sx + 12):
                c.put(x, ly, shade(PLANK, 0.7))
            c.put(sx + 2, ly, IRON)
            c.put(sx + 9, ly, IRON)
    return ('window', pygame.Rect(x0, top, w, h))


def closed_shutters(w, h):
    """The two shutters swung shut over a window's opening of `w` x `h`: boards with a ledge top and
    bottom, a dark gap where they meet and an iron latch across it. Drawn over the wall when shut."""
    r = rng('shutters', w, h)
    c = Canvas(w, h)
    half = w // 2
    for x0, bw in ((0, half), (half, w - half)):
        c.rect(x0, 0, bw, h, shade(PLANK, 0.85), r, 'v')
        for y in range(h):
            c.darken(x0 + bw // 2, y, 0.78)              # the join of its two boards
        for ly in (3, h - 4):                            # ledges, a nail at each end
            for x in range(x0, x0 + bw):
                c.put(x, ly, shade(PLANK, 0.7))
            c.put(x0 + 2, ly, IRON)
            c.put(x0 + bw - 3, ly, IRON)
    for y in range(h):
        c.put(half, y, shade(TIMBER, 0.42))              # the gap where they meet
    for x in range(half - 3, half + 4):                  # the latch
        c.put(x, h // 2, IRON)
    c.put(half + 3, h // 2 - 1, shade(IRON, 1.3))
    return c.surface


def _straw_hole(c, r, cx, top):
    """A ragged hole in the daub stuffed with straw; a little light shows between the straws."""
    w, h = 20, 18
    cy = top + h // 2
    for y in range(top - 2, top + h + 3):
        for x in range(cx - w // 2 - 2, cx + w // 2 + 3):
            d = ((x - cx) / (w / 2)) ** 2 + ((y - cy) / (h / 2)) ** 2
            ragged = 1 + 0.18 * math.sin(x * 1.7 + y * 0.9)
            if d < ragged:
                col = STRAW if (x * 3 + y * 5 + r.randint(0, 3)) % 5 else STRAW_DARK
                c.put(x, y, speckle(shade(col, r.uniform(0.85, 1.08)), r))
            elif d < ragged + 0.35:
                c.darken(x, y, 0.72)                 # the broken edge of the daub
    for _ in range(8):                                # straws poking out
        x, y = cx + r.randint(-w // 2, w // 2), top + r.randint(0, h)
        dx, dy = r.choice((-1, 1)), r.choice((-1, 0, 1))
        for i in range(r.randint(3, 6)):
            c.put(x + dx * i, y + dy * (i // 2), shade(STRAW, 1.08))
    return ('hole', pygame.Rect(cx - w // 2, top, w, h))


def _shelf(c, r, cx, y):
    """A plank on two brackets, with pots and a jug on it."""
    w = 66
    x0 = cx - w // 2
    c.rect(x0, y, w, 4, PLANK, r, 'h')
    for bx in (x0 + 8, x0 + w - 10):
        for i in range(7):
            for j in range(max(1, 6 - i)):
                c.put(bx + j, y + 4 + i, shade(TIMBER, 0.9))
    for x in range(x0, x0 + w):
        for d, k in ((4, 0.7), (5, 0.82), (6, 0.92)):
            p = c.get(x, y + d)
            if p and p.r > 120:
                c.darken(x, y + d, k)
    # pots on the plank, each standing on y
    _pot(c, r, x0 + 9, y, 6, 9, CLAY)
    _pot(c, r, x0 + 23, y, 4, 12, shade(CLAY, 0.8), neck=True)
    _pot(c, r, x0 + 36, y, 7, 6, (150, 130, 96))           # a wooden bowl stack
    _pot(c, r, x0 + 50, y, 5, 10, (120, 118, 108))         # a grey jar
    _pot(c, r, x0 + 60, y, 3, 5, shade(CLAY, 1.1))


def _pot(c, r, cx, foot, rx, h, colour, neck=False):
    for y in range(foot - h, foot):
        t = (y - (foot - h)) / h
        bulge = math.sin(min(1.0, t * 1.15) * math.pi * 0.92) if not neck else (0.45 if t < 0.3 else math.sin(t * math.pi))
        half = max(1, round(rx * (0.55 + 0.45 * bulge)))
        for x in range(cx - half, cx + half + 1):
            k = 1.18 - 0.42 * (x - (cx - half)) / max(1, 2 * half)
            c.put(x, y, speckle(shade(colour, k), r))
    for x in range(cx - rx // 2, cx + rx // 2 + 1):
        c.put(x, foot - h, shade(colour, 0.55))     # the dark mouth


def _herbs(c, r, xs, plate):
    """Bunches of herbs drying, hung from the wall plate."""
    for i, x in enumerate(xs):
        length = 4 + (i * 3) % 5
        for y in range(plate, plate + length):
            c.put(x, y, (70, 58, 40))
        col = ((96, 112, 62), (128, 118, 70), (110, 96, 58))[i % 3]
        top = plate + length
        for y in range(top, top + 10):
            half = max(0, round(3.2 * (1 - (y - top) / 10)))
            for x2 in range(x - half, x + half + 1):
                c.put(x2, y, speckle(shade(col, 1.1 if x2 < x else 0.88), r, 0.25, 0.1))
        c.put(x, top, (150, 60, 50))                 # the string's knot


def _sickle(c, r, x, y):
    """A sickle on a peg on the post."""
    c.put(x, y, shade(TIMBER, 0.6))
    for i in range(7):                               # the handle
        c.put(x, y + 1 + i, (130, 92, 56))
    for a in range(0, 150, 6):                       # the blade's curve
        ang = math.radians(a - 90)
        bx, by = x + 6 + round(6 * math.cos(ang)), y + 8 + round(6 * math.sin(ang))
        c.put(bx, by, (170, 170, 166) if a < 80 else (120, 120, 118))


# ---------------------------------------------------------------- the walls' tops

def beam_top(length, along):
    """A wall's top seen from above: a dark beam CAP thick, `along` 'h' (east-west) or 'v'."""
    r = rng('cap', along, length)
    w, h = (length, CAP) if along == 'h' else (CAP, length)
    c = Canvas(w, h)
    joints = set()
    pos = r.randint(40, 90)
    while pos < length:
        joints.add(pos)
        pos += r.randint(60, 110)
    for y in range(h):
        for x in range(w):
            along_i, across = (x, y) if along == 'h' else (y, x)
            k = r.choice((1.0, 1.0, 0.92, 1.06)) if r.random() < 0.3 else 1.0
            if across == 0:
                k *= 1.35
            elif across == 1:
                k *= 1.15
            elif across == CAP - 1:
                k *= 0.7
            if along_i in joints:
                k *= 0.6
            c.put(x, y, shade(BEAM_TOP, k))
    return c.surface


def door_post_top():
    """The square top of a door post at the gap's side, a little lighter than the beams."""
    r = rng('door-post')
    c = Canvas(CAP + 4, CAP + 4)
    c.rect(0, 0, CAP + 4, CAP + 4, shade(BEAM_TOP, 1.25), r, 'v')
    return outlined(c.surface)


# ---------------------------------------------------------------- the hurdle between hall and byre

HURDLE_H = 22


def hurdle(length):
    """A low wattle hurdle running north-south, `length` px of floor long: its woven top band drawn
    HURDLE_H up, a strip of side face to the east, and its end facing the viewer at the south.
    Returns the surface; its bottom row is the floor at the south end."""
    r = rng('hurdle', length)
    band, side = 8, 3
    c = Canvas(band + side + 2, length + HURDLE_H)
    for y in range(length):
        rod = (y // 3) % 2
        for x in range(band):
            k = (1.12 if rod else 0.86) * (1.1 if x == 0 else (0.85 if x == band - 1 else 1.0))
            c.put(x, y, speckle(shade((126, 96, 62), k), r))
        for x in range(band, band + side):
            c.put(x, y, shade((96, 72, 46), 0.66 + 0.05 * rod))
        if y % 18 == 6:                              # a stake's head, above the weave
            for dx, k in ((3, 1.3), (4, 1.0)):
                c.put(dx, y, shade(TIMBER, k))
                c.put(dx, y - 1, shade(TIMBER, k * 1.1))
            c.put(3, y + 1, shade(TIMBER, 0.7))
            c.put(4, y + 1, shade(TIMBER, 0.6))
    for y in range(length, length + HURDLE_H):        # the south end, facing us: rods woven round two stakes
        for x in range(band + side):
            k = (1.12, 0.98, 0.74)[(y - length) % 3]
            if x in (1, band - 2):
                k = 0.66 if (y - length) % 6 < 3 else 0.9
            c.put(x, y, speckle(shade((112, 84, 54), k * (0.86 if x >= band else 1.0)), r))
    return outlined(c.surface)


# ---------------------------------------------------------------- furniture

def hearth():
    """The open hearth: a ring of stones round an ash bed, logs crossed over embers, an iron pot beside.
    Returns (body, flames, flame_centre): the flames are drawn apart, since they give light, not take it."""
    r = rng('hearth')
    W, H = 86, 70
    c = Canvas(W, H)
    cx, cy = 43, 46
    # ash and embers
    for y in range(H):
        for x in range(W):
            d = ((x - cx) / 32) ** 2 + ((y - cy) / 19) ** 2
            if d < 1:
                col = mix(ASH, (60, 54, 50), max(0.0, 1 - d) * 0.6)
                c.put(x, y, speckle(col, r, 0.15, 0.08))
    for _ in range(40):
        a, d = r.uniform(0, math.tau), r.uniform(0, 0.55)
        x, y = round(cx + math.cos(a) * 26 * d), round(cy + math.sin(a) * 14 * d)
        c.put(x, y, r.choice(((230, 110, 40), (190, 60, 30), (250, 170, 70))))
    # the logs, crossed
    for (x0, y0, x1, y1) in ((cx - 18, cy + 6, cx + 14, cy - 5), (cx - 14, cy - 6, cx + 18, cy + 5), (cx - 2, cy + 9, cx + 4, cy - 8)):
        n = int(math.hypot(x1 - x0, y1 - y0))
        for i in range(n):
            t = i / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            burnt = abs(t - 0.5) < 0.22
            for d in range(4):
                col = (40, 34, 30) if burnt else shade((92, 64, 40), 1.15 if d == 0 else (0.7 if d == 3 else 1.0))
                c.put(round(x), round(y) + d - 2, col)
            if burnt and r.random() < 0.3:
                c.put(round(x), round(y) - 2, (220, 100, 40))
        c.put(round(x0), round(y0) - 1, (176, 136, 90))   # a cut end
    # the stones of the ring
    for i in range(18):
        a = i / 18 * math.tau + r.uniform(-0.08, 0.08)
        sx, sy = cx + math.cos(a) * 36, cy + math.sin(a) * 21
        col = jitter(shade(STONE, r.uniform(0.85, 1.08)), r)
        body = Canvas(14, 12)
        body.ellipse(7, 6, r.uniform(5, 6.5), r.uniform(3.5, 4.5), col, r)
        # soot on the stones' inner side
        for y in range(12):
            for x in range(14):
                if body.opaque(x, y) and ((x - 7) * math.cos(a) + (y - 6) * math.sin(a)) < -2:
                    body.darken(x, y, 0.7)
        c.surface.blit(outlined(body.surface), (round(sx) - 8, round(sy) - 7))
    # an iron pot on the ring's right side
    pot = Canvas(18, 16)
    pot.ellipse(9, 9, 8, 6, IRON, r)
    for x in range(3, 15):
        pot.put(x, 4, shade(IRON, 0.5))
        pot.put(x, 3, shade(IRON, 1.3))
    pot.put(5, 7, (120, 118, 114))
    pot.put(5, 8, (100, 98, 94))
    c.surface.blit(outlined(pot.surface), (cx + 26, cy - 22))
    # the flames, apart
    f = Canvas(30, 34)
    fcx, base = 15, 31
    for layer, (col, scale) in enumerate((((214, 84, 30), 1.0), ((246, 160, 48), 0.7), ((255, 232, 150), 0.4))):
        for y in range(base - round(30 * scale), base + 1):
            t = (base - y) / (30 * scale)
            half = (1 - t) ** 0.8 * 10 * scale * (1 + 0.25 * math.sin(y * 0.9 + layer))
            lean = math.sin(t * 3.0) * 2 * t
            for x in range(round(fcx - half + lean), round(fcx + half + lean) + 1):
                f.put(x, y, col)
    for _ in range(6):                                # sparks
        f.put(fcx + r.randint(-9, 9), base - r.randint(22, 33), (255, 210, 120))
    return outlined(c.surface, (40, 30, 24)), f.surface, (cx, cy - 4)


def trestle_table():
    """A board on two trestles, set with a bowl, a jug, a loaf, a knife and a tallow candle.
    Returns (surface, candle): the candle's flame spot in the surface's pixels."""
    r = rng('table')
    W, H = 86, 50
    c = Canvas(W, H)
    top, depth = 12, 22
    for i in range(3):                               # three planks lengthwise
        y0 = top + i * (depth // 3)
        c.rect(1, y0, W - 2, depth // 3, jitter(shade(PLANK, r.uniform(0.92, 1.05)), r), r, 'h')
    c.rect(1, top + depth, W - 2, 4, shade(PLANK, 0.66), r, 'h')       # the edge facing us
    for lx in (10, W - 16):                          # the trestles' legs, in the table's shadow
        for y in range(top + depth + 4, H):
            t = (y - top - depth - 4) / (H - top - depth - 4)
            for x in (lx - round(3 * t), lx + 4 + round(3 * t)):
                c.put(x, y, shade(TIMBER, 0.62))
                c.put(x + 1, y, shade(TIMBER, 0.5))
        for x in range(lx - 1, lx + 7):
            c.put(x, top + depth + 10, shade(TIMBER, 0.55))
    # what is on it (standing on the board, drawn upwards)
    bowl = (18, top + 9)
    c.ellipse(*bowl, 6, 3.5, (150, 112, 70), r)
    c.ellipse(bowl[0], bowl[1] - 1, 4, 2, (96, 70, 44))
    c.ellipse(bowl[0], bowl[1] - 1, 3, 1.4, (190, 170, 120))         # pottage
    _pot(c, r, 34, top + 10, 4, 11, CLAY, neck=True)                 # the jug
    loaf = Canvas(14, 9)
    loaf.ellipse(7, 5, 6, 3.6, (176, 120, 62), r)
    for x in (4, 7, 10):
        loaf.put(x, 4, (206, 160, 96))
    c.surface.blit(outlined(loaf.surface), (48, top + 3))
    for i in range(8):                               # the knife
        c.put(60 + i, top + 15, (176, 176, 170) if i < 5 else (110, 80, 50))
    for y in range(top + 2, top + 9):                # the candle
        c.put(71, y, (226, 214, 180))
        c.put(72, y, (196, 184, 150))
    c.put(71, top + 1, (60, 50, 40))
    c.ellipse(72, top + 9, 3, 1.5, (150, 140, 120))                 # its dish
    return outlined(c.surface), (72, top - 1)


def bench(length=74):
    r = rng('bench', length)
    c = Canvas(length, 16)
    c.rect(0, 0, length, 6, jitter(PLANK, r), r, 'h')
    c.rect(0, 6, length, 3, shade(PLANK, 0.66), r, 'h')
    for lx in (5, length - 9):
        for y in range(9, 16):
            c.put(lx + (y - 9) // 3, y, shade(TIMBER, 0.7))
            c.put(lx + 1 + (y - 9) // 3, y, shade(TIMBER, 0.55))
            c.put(lx + 3 - (y - 9) // 3, y, shade(TIMBER, 0.6))
    return outlined(c.surface)


def stool():
    r = rng('stool')
    c = Canvas(16, 18)
    for (x0, x1) in ((3, 1), (12, 14), (7, 8)):
        for y in range(7, 18):
            t = (y - 7) / 11
            c.put(round(x0 + (x1 - x0) * t), y, shade(TIMBER, 0.65))
    c.ellipse(8, 5, 7, 4, PLANK, r)
    for x in range(2, 15):
        c.put(x, 9, shade(PLANK, 0.6))
    return outlined(c.surface)


def chest():
    """A plank chest with iron straps and a hasp; its lid seen from above, its front facing us."""
    r = rng('chest')
    W, H = 42, 32
    c = Canvas(W, H)
    c.rect(0, 0, W, 12, shade(PLANK, 1.04), r, 'h')
    for i in range(1, 3):
        for x in range(W):
            c.darken(x, i * 4, 0.82)
    c.rect(0, 12, W, H - 12, shade(PLANK, 0.86), r, 'v')
    for x in range(W):
        c.darken(x, 12, 0.6)                          # the lid's lip
    for sx in (7, W - 10):                            # the straps, over the lid and down the front
        for y in range(0, H):
            for x in range(sx, sx + 3):
                c.put(x, y, shade(IRON, 1.2 if x == sx else 0.9))
        for ry in (3, 9, 17, 25):
            c.put(sx + 1, ry, (140, 136, 128))
    for y in range(11, 19):                           # the hasp and lock
        c.put(W // 2, y, IRON)
        c.put(W // 2 + 1, y, shade(IRON, 0.8))
    c.rect(W // 2 - 3, 17, 8, 6, shade(IRON, 1.1), None, None, True)
    c.put(W // 2, 19, (20, 18, 16))
    return outlined(c.surface)


def straw_bed():
    """A low bed along a wall, its head to the north: a headboard facing us, a straw pallet, a linen
    bolster, a woad-blue wool blanket thrown over the lower two thirds and hanging over the rails."""
    r = rng('bed')
    W, H = 48, 92
    c = Canvas(W, H)
    head = 12
    # the headboard, facing us, with two posts
    c.rect(2, 0, W - 4, head, shade(PLANK, 0.86), r, 'h')
    for px in (0, W - 5):
        c.rect(px, 0, 5, head + 4, shade(TIMBER, 1.1), r, 'v')
    # the side rails seen from above, and the pallet between them
    c.rect(1, head, 4, H - head - 6, shade(PLANK, 0.95), r, 'v')
    c.rect(W - 5, head, 4, H - head - 6, shade(PLANK, 0.78), r, 'v')
    for y in range(head, H - 6):
        for x in range(5, W - 5):
            c.put(x, y, speckle(shade((182, 160, 116), 1.0 - 0.06 * ((x * 3 + y) % 5 == 0)), r, 0.1, 0.05))
    for _ in range(10):                               # straw poking out of the pallet
        x, y = r.choice((5, W - 6)), r.randint(head + 3, head + 22)
        for i in range(3):
            c.put(x + (i if x > W // 2 else -i) // 2, y + i, STRAW)
    # the bolster
    pillow = Canvas(W - 12, 12)
    pillow.ellipse((W - 12) / 2, 6, (W - 12) / 2 - 1, 5, LINEN, r)
    for x in range(8, W - 20, 6):
        pillow.put(x, 6, shade(LINEN, 0.85))
    c.surface.blit(outlined(pillow.surface, (120, 108, 88)), (5, head + 1))
    # the blanket, wider than the pallet, its edge turned down
    blue = (86, 98, 124)
    b0 = head + 26
    for y in range(b0, H - 4):
        for x in range(0, W):
            folds = math.sin((x * 0.9 + y * 0.45) * 0.42) + 0.6 * math.sin((x * 0.3 - y * 0.7) * 0.5)
            k = 1.0 + 0.07 * folds
            if x < 3 or x > W - 4:
                k *= 0.72                                 # hanging down over the rails
            c.put(x, y, speckle(shade(blue, k), r, 0.06, 0.03))
    for x in range(1, W - 1):                            # the turned-down edge, a band of linen
        c.put(x, b0, shade(LINEN, 1.05))
        c.put(x, b0 + 1, shade(LINEN, 0.95))
        c.put(x, b0 + 2, shade(LINEN, 0.8))
        c.put(x, b0 + 3, shade(blue, 0.7))
    # the foot rail, facing us
    c.rect(0, H - 6, W, 6, shade(PLANK, 0.64), r, 'h')
    return outlined(c.surface)


def firewood():
    """Round billets stacked in a pyramid, their cut ends towards us: rows of 4, 3 and 2, each log
    lying in the groove between two below it. Behind each end a strip of its bark runs back (we see
    the stack a little from above), drawn before the ends so the row in front covers it."""
    r = rng('firewood')
    rad, pitch, rise, depth = 4, 9, 7, 5          # a log's radius, the step along a row, between rows, its bark strip
    rows = (4, 3, 2)
    W = rows[0] * pitch + 2
    H = len(rows) * rise + 2 * rad + depth + 2
    c = Canvas(W, H)
    base = H - rad - 1
    logs = []
    for row, count in enumerate(rows):
        y = base - row * rise
        x0 = rad + 1 + row * pitch / 2
        for i in range(count):
            logs.append((x0 + i * pitch, y))
    bark = (84, 60, 40)
    wood = (190, 150, 100)
    for x, y in logs:                              # the bark running back, behind every end, rounded on top
        for yy in range(round(y - rad - depth), round(y)):
            for xx in range(round(x - rad) + 1, round(x + rad)):
                top = yy == round(y - rad - depth)
                k = (1.2 if top else 1.0) * (1.1 if xx < x - 1 else (0.82 if xx > x + 1 else 1.0))
                if (yy - round(y)) % 3 == 0 and not top:
                    k *= 0.9                       # the bark's ridges
                c.put(xx, yy, shade(bark, k))
    for x, y in logs:                              # the cut ends: a bark rim, pale wood lit from the upper left
        for yy in range(round(y - rad), round(y + rad) + 1):
            for xx in range(round(x - rad), round(x + rad) + 1):
                dx, dy = xx - x, yy - y
                d = math.hypot(dx, dy)
                if d <= rad + 0.25:
                    if d > rad - 0.9:
                        col = shade(bark, 0.95 if dx + dy < 0 else 0.7)
                    else:
                        col = shade(wood, 1.06 - 0.05 * (dx + dy) / rad)
                    c.put(xx, yy, col)
        c.put(round(x), round(y), shade(wood, 0.8))           # the pith
    return outlined(c.surface)


def sheepskin():
    """A fleece on the floor by the fire."""
    r = rng('sheepskin')
    W, H = 34, 22
    c = Canvas(W, H)
    for y in range(H):
        for x in range(W):
            d = ((x - W / 2) / (W / 2 - 1)) ** 2 + ((y - H / 2) / (H / 2 - 1)) ** 2
            if d < 1 + 0.25 * math.sin(math.atan2(y - H / 2, x - W / 2) * 5):
                curl = (x // 2 + y // 2 * 3) % 4
                c.put(x, y, shade((222, 210, 184), (1.05, 0.95, 1.0, 0.88)[curl] * (1.05 - 0.15 * y / H)))
    return outlined(c.surface, (120, 108, 90))


def sack(tilt=0):
    """A tied sack of grain."""
    r = rng('sack', tilt)
    W, H = 20, 24
    c = Canvas(W, H)
    for y in range(4, H):
        t = (y - 4) / (H - 4)
        half = round(4 + 5 * math.sin(min(1.0, t * 1.3) * math.pi / 2))
        for x in range(W // 2 - half, W // 2 + half + 1):
            k = 1.12 - 0.35 * (x - (W // 2 - half)) / (2 * half + 1)
            c.put(x + (tilt if y < 12 else 0), y, speckle(shade((176, 150, 106), k), r, 0.15, 0.06))
    for x in range(W // 2 - 3, W // 2 + 4):
        c.put(x + tilt, 6, (110, 84, 50))                  # the tie
    for y in range(1, 6):
        c.put(W // 2 + tilt, y, shade((176, 150, 106), 1.1))
        c.put(W // 2 + 1 + tilt, y, shade((176, 150, 106), 0.85))
    return outlined(c.surface)


def manger(length):
    """A long wooden manger against the byre's back wall, old hay in it."""
    r = rng('manger', length)
    c = Canvas(length, 30)
    c.rect(0, 0, length, 8, shade(PLANK, 0.8), r, 'h')     # its back board, leaning on the wall
    for y in range(8, 14):                                 # the hay in it
        for x in range(2, length - 2):
            col = STRAW if (x * 7 + y * 3 + r.randint(0, 4)) % 4 else STRAW_DARK
            c.put(x, y, shade(col, 0.95 - 0.04 * (13 - y)))
    for _ in range(14):
        x = r.randint(3, length - 4)
        for i in range(r.randint(2, 4)):
            c.put(x + i // 2, 8 - i, STRAW)
    c.rect(0, 14, length, 14, shade(PLANK, 0.74), r, 'h')  # the front, facing us
    for y in range(14, 28):
        for x in (0, 1, length - 2, length - 1):
            c.put(x, y, shade(TIMBER, 0.85))
    for x in range(length):
        c.put(x, 28, shade(TIMBER, 0.5))
        c.put(x, 29, shade(TIMBER, 0.5))
    return outlined(c.surface)


def hay_heap():
    r = rng('hay')
    W, H = 72, 40
    c = Canvas(W, H)
    for y in range(H):
        for x in range(W):
            d = ((x - W / 2) / (W / 2 - 2)) ** 2 + ((y - H * 0.62) / (H * 0.55)) ** 2
            if d < 1 + 0.12 * math.sin(x * 0.8):
                light = 1.12 - 0.4 * (y / H) + 0.1 * (1 - x / W)
                col = STRAW if (x * 5 + y * 11 + r.randint(0, 6)) % 6 else STRAW_DARK
                c.put(x, y, speckle(shade(col, light), r, 0.12, 0.08))
    for _ in range(30):                               # loose straws on the heap
        x, y = r.randint(6, W - 7), r.randint(4, H - 6)
        if c.opaque(x, y):
            dx = r.choice((-1, 1))
            for i in range(r.randint(3, 6)):
                c.put(x + dx * i, y - i // 2, shade(STRAW, 1.15))
    return outlined(c.surface)


def barrel():
    """A water barrel: staves, two iron hoops, dark water in it."""
    r = rng('barrel')
    W, H = 26, 32
    c = Canvas(W, H)
    for y in range(6, H):
        for x in range(W):
            t = x / (W - 1)
            k = 1.18 - 0.5 * t + (0.0 if x % 5 else -0.12)
            col = shade((122, 86, 52), k)
            if y in (10, 11, H - 6, H - 5):
                col = shade(IRON, 1.25 - 0.6 * t)
            c.put(x, y, speckle(col, r))
    c.ellipse(W / 2, 6, W / 2, 5, shade((122, 86, 52), 1.2), r, lit=False)
    c.ellipse(W / 2, 6.5, W / 2 - 2, 3.6, (52, 66, 72), None, lit=False)
    c.put(W // 2 - 4, 5, (150, 170, 178))
    c.put(W // 2 - 3, 5, (120, 140, 150))
    return outlined(c.surface)


def threshold(width):
    """The stone sill at the door, and the floor of the way out beyond it."""
    r = rng('threshold', width)
    c = Canvas(width, T)
    for y in range(T):
        for x in range(width):
            col = STONE if y < 8 else EARTH
            c.put(x, y, speckle(shade(col, 1.08 if y == 0 else 1.0), r))
    return c.surface
