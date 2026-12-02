"""The Grey Griffin Inn's taproom, painted by code (docs/interior_grey_griffin.md).

A town inn of the middle sort, so a step up from the Farmhouse (farmhouse_pieces.py): oak boards instead
of beaten earth, a stone chimney breast with a proper fireplace instead of an open hearth, limewashed
plaster between dark oak timbers above a planked wainscot, and leaded diamond-pane windows. The
plaster's and the timber's colours are the inn's map sprite's (House_2.png), the plaster a little
warmer and duller indoors.

Every function returns a pygame Surface (with its own transparency); `griffin_look_test.py` lays them out.
"""

import math

import pygame

from paint_kit import T, Canvas, Noise, jitter, mix, outlined, rng, shade, speckle

# --- the palette (from House_2.png's plaster and timbers, then named) ---

PLASTER = (212, 196, 164)       # limewash indoors, warmer than the facade's (240, 221, 192)
OAK = (80, 54, 36)              # the facade's timbers
OAK_LIGHT = (116, 80, 52)
BOARD = (128, 90, 58)           # the floor's oak boards
BOARD_WORN = (152, 116, 80)
SAWDUST = (206, 178, 126)
FLAG = (130, 122, 106)
FLAG_MORTAR = (76, 70, 60)
FLAG_STONE = (112, 102, 84)     # the flagstones indoors: darker, browner than the threshold's
FLAG_JOINT = (84, 76, 62)      # thin and close to the stone, mortar rather than a gap
BREAST = (138, 128, 110)        # the chimney breast's stone
SOOT = (34, 30, 28)
PEWTER = (150, 154, 158)
IRON = (58, 56, 54)
LEAD = (46, 46, 50)
CLOTH_RED = (128, 52, 40)
LINEN = (204, 192, 166)
CHALK = (226, 226, 214)
SLATE = (52, 56, 62)
DOG = (132, 92, 58)
CLAY = (164, 96, 62)

WALL_H = 88                     # the back wall's face: the taproom is a little taller than the Farmhouse (80)
WAINSCOT_TOP = WALL_H - 28      # the planked wainscot under the plaster


# ---------------------------------------------------------------- floors

BOARD_H = 8                     # four boards to a tile, running east-west
_ROW_TONE = (1.0, 0.95, 1.04, 0.97)        # each of a tile's four boards, the same in every variant
_GRAIN = Noise('board-grain', T, 8)        # repeats every tile, so the grain runs on across the joins


def floor_tile(kind, variant):
    """One 32 x 32 floor tile: 'boards' (oak boards), 'worn' (boards trodden pale along the ways),
    'sawdust' (boards with sawdust strewn under the tables) or 'flags' (flagstones, by the fire and the
    door; their variant is the tile's place in the repeating sheet, `flag_tile`, not a free pick). A board's ends at a tile's edges keep its row's tone in every variant, so the tiles meet;
    only the pieces between a variant's own end joints change."""
    if kind in STONE_KINDS:
        return flag_tile(variant % FLAG_SHEET[0], variant // FLAG_SHEET[0])
    r = rng('griffin-floor', kind, variant)
    c = Canvas(T, T)
    base = mix(BOARD, BOARD_WORN, 0.55) if kind == 'worn' else BOARD
    contrast = 0.55 if kind == 'worn' else 1.0
    for row in range(T // BOARD_H):
        y0 = row * BOARD_H
        joints = sorted(r.sample(range(5, T - 5), r.choice((0, 1, 1, 2))))
        if len(joints) == 2 and joints[1] - joints[0] < 6:
            joints = joints[:1]
        tones, edges = [], [0] + joints + [T]
        for i in range(len(edges) - 1):
            inner = 0 < i < len(edges) - 2
            tones.append(r.uniform(0.9, 1.08) if inner else 1.0)
        for x in range(T):
            seg = sum(1 for j in joints if x >= j)
            tone = _ROW_TONE[row] * tones[seg]
            for y in range(y0, y0 + BOARD_H):
                k = tone * (1 + contrast * (0.1 * _GRAIN.at(x, y * 3) - 0.05))
                if y == y0:
                    k *= 1.08
                elif y == y0 + BOARD_H - 1:
                    k *= 0.55                     # the gap between two boards
                elif y == y0 + BOARD_H - 2:
                    k *= 0.9
                c.put(x, y, speckle(shade(base, k), r, 0.03, 0.02))
        for j in joints:                          # an end joint, and a nail either side of it
            for y in range(y0, y0 + BOARD_H - 1):
                c.put(j, y, shade(base, 0.52))
                c.darken(j + 1, y, 1.08)
            for nx in (j - 2, j + 2):
                c.put(nx, y0 + 3, shade(IRON, 1.3))
        if r.random() < 0.3:                      # a knot, well inside a board
            kx, ky = r.randint(6, T - 7), y0 + 3
            c.ellipse(kx, ky, 2.2, 1.2, shade(base, 0.66), lit=False)
            c.put(kx, ky, shade(base, 0.5))
    if kind == 'worn':                            # pale scuffs along the boards
        for _ in range(r.randint(2, 4)):
            x, y = r.randint(2, T - 12), r.randint(1, T - 3)
            for i in range(r.randint(4, 10)):
                if (y + 1) % BOARD_H:
                    c.darken(x + i, y, 1.08)
    if kind == 'sawdust':                         # sawdust lies in a loose drift, thinning out
        cx, cy = r.randint(8, T - 9), r.randint(8, T - 9)
        for _ in range(r.randint(60, 90)):
            a, d = r.uniform(0, math.tau), r.random() ** 0.7 * 13
            x, y = round(cx + math.cos(a) * d), round(cy + math.sin(a) * d * 0.7)
            if 1 <= x < T - 1 and 1 <= y < T - 1:
                c.put(x, y, jitter(shade(SAWDUST, r.uniform(0.86, 1.08)), r))
        for _ in range(r.randint(8, 14)):        # a few specks blown further
            c.put(r.randint(1, T - 2), r.randint(1, T - 2), shade(SAWDUST, r.uniform(0.8, 1.0)))
    return c.surface


FLAG_SHEET = (4, 3)             # the flagstones repeat every 4 x 3 tiles: the floors tileset's 12 variants
_flag_sheet = None


def flag_sheet():
    """The flagstones as one seamless sheet of FLAG_SHEET tiles: irregular stones of mixed sizes with
    rounded corners, a lit upper-left edge and a dark lower-right one, set in thin joints. Worked out as
    a weighted, squarish Voronoi pattern wrapping round the sheet, so it meets itself on every side. A
    room's flag tile is cut from it by its place (`flag_tile`), variant `row * 4 + col`."""
    global _flag_sheet
    if _flag_sheet is not None:
        return _flag_sheet
    SX, SY = FLAG_SHEET[0] * T, FLAG_SHEET[1] * T
    r = rng('griffin-flag-sheet')
    seeds = []                                    # (x, y, weight, tone): big and small stones mixed
    tries = 0
    while tries < 8000 and len(seeds) < 128:
        tries += 1
        x, y = r.uniform(0, SX), r.uniform(0, SY)
        w = r.choice((0.0, 0.0, 0.0, 1.5, 3.0, 4.5))
        gap = 8 + w * 1.1
        if all(_wrap_d2(x, y, sx, sy, SX, SY) > gap + sw * 1.2 for sx, sy, sw, _ in seeds):
            seeds.append((x, y, w, r.uniform(0.9, 1.08)))
    c = Canvas(SX, SY)
    grain = Noise('griffin-flag-grain', T, 4)    # repeats every tile, so it wraps with the sheet
    for y in range(SY):
        for x in range(SX):
            best = second = 1e9
            bi = 0
            for i, (sx, sy, sw, _) in enumerate(seeds):
                dx = (x + 0.5 - sx + SX / 2) % SX - SX / 2
                dy = (y + 0.5 - sy + SY / 2) % SY - SY / 2
                d = 0.75 * max(abs(dx), abs(dy) * 1.1) + 0.25 * math.hypot(dx, dy * 1.1) - sw
                if d < best:
                    best, second, bi = d, best, i
                elif d < second:
                    second = d
            edge = (second - best) / 2            # how far inside its stone this pixel lies
            sx, sy, _, tone = seeds[bi]
            if edge < 0.6:
                col = shade(FLAG_JOINT, 0.9 + 0.12 * grain.at(x * 3, y * 3))
            else:
                dx = (x + 0.5 - sx + SX / 2) % SX - SX / 2
                dy = (y + 0.5 - sy + SY / 2) % SY - SY / 2
                n = math.hypot(dx, dy) or 1.0
                k = tone * (0.95 + 0.1 * grain.at(x, y))
                if edge < 2.2:                    # the rounded rim: lit up and left, dark down and right
                    lean = -(dx + dy) / n
                    k *= 1 + 0.11 * lean * (1 - (edge - 0.6) / 1.6)
                col = speckle(shade(FLAG_STONE, k), r, 0.05, 0.03)
            c.put(x, y, col)
    _flag_sheet = c.surface
    return _flag_sheet


def _wrap_d(x0, y0, x1, y1, S):
    dx = (x0 - x1 + S / 2) % S - S / 2
    dy = (y0 - y1 + S / 2) % S - S / 2
    return math.hypot(dx, dy)


def _wrap_d2(x0, y0, x1, y1, SX, SY):
    dx = (x0 - x1 + SX / 2) % SX - SX / 2
    dy = (y0 - y1 + SY / 2) % SY - SY / 2
    return math.hypot(dx, dy)


def flag_variant(col, row):
    """The flag tile's variant for the room's tile (col, row): its place in the repeating sheet."""
    return (row % FLAG_SHEET[1]) * FLAG_SHEET[0] + col % FLAG_SHEET[0]


def flag_tile(i, j):
    """The flag tile for the room's tile (i, j): its piece of the sheet, so neighbours always meet."""
    cols, rows = FLAG_SHEET
    return flag_sheet().subsurface(pygame.Rect((i % cols) * T, (j % rows) * T, T, T)).copy()


EDGING = 4                      # the oak strip framing the flagstones where they meet the boards


def edge_floor(floor, kinds):
    """Frame every patch of flagstones on `floor` (the room's floor picture) with a strip of darker oak
    laid on the boards' side: `kinds[j][i]` is each tile's kind (the look test's floor)."""
    cells = {(i, j): kind for j, row in enumerate(kinds) for i, kind in enumerate(row)}
    floor.blit(edging(floor.get_size(), cells), (0, 0))


STONE_KINDS = ('flags', 'flagstones')


def edging(size, cells):
    """The strips of darker oak framing every patch of flagstones where it meets the boards, on a
    see-through picture of `size`: `cells` maps a tile (col, row) to its floor kind, absent off the floor.
    A strip lies on the boards' side and runs on past a patch's corner when the board beside it is not
    stone, so the corners close. build_room.py writes a room's as `edging.png`."""
    r = rng('griffin-edging')
    c = Canvas(*size)

    def stone(i, j):
        return cells.get((i, j)) in STONE_KINDS

    def inside(i, j):
        return (i, j) in cells

    strips = []                                   # (x0, y0, w, h, along)
    for (i, j) in sorted(cells):
            if not stone(i, j):
                continue
            x, y = i * T, j * T
            for di, dj in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                if stone(i + di, j + dj) or not inside(i + di, j + dj):
                    continue
                if dj:                            # a strip along the top or bottom of the stone
                    sy = y - EDGING if dj < 0 else y + T
                    x0, x1 = x, x + T
                    if not stone(i - 1, j):
                        x0 -= EDGING
                    if not stone(i + 1, j):
                        x1 += EDGING
                    strips.append((x0, sy, x1 - x0, EDGING, 'h'))
                else:
                    sx = x - EDGING if di < 0 else x + T
                    strips.append((sx, y, EDGING, T, 'v'))
    for x0, y0, w, h, along in strips:
        for yy in range(y0, y0 + h):
            for xx in range(x0, x0 + w):
                across = (yy - y0) if along == 'h' else (xx - x0)
                k = (1.22, 1.0, 0.94, 0.66)[across]
                k *= 0.96 + 0.08 * _GRAIN.at(xx if along == 'h' else yy, (yy if along == 'h' else xx) * 3)
                c.put(xx, yy, speckle(shade(OAK, k * 1.08), r, 0.03, 0.02))
        length = w if along == 'h' else h
        for n in range(6, length - 3, 14):        # its nails
            nx, ny = (x0 + n, y0 + 1) if along == 'h' else (x0 + 1, y0 + n)
            c.put(nx, ny, shade(IRON, 1.4))
    return c.surface


# ---------------------------------------------------------------- the back wall

def back_wall(width, posts, features, height=None):
    """The inn's back wall, `width` x `height` (WALL_H, the taproom's, if not given): an oak wall plate,
    posts at `posts` (centres) with a rail between them, limewashed plaster, a planked wainscot under it,
    and `features`, a list of (kind, x) or (kind, x, y) where x is the feature's left edge in the wall's
    own pixels (y, a sconce's bracket's or a peg rail's height): 'window', 'chimney', 'sconce', 'hatch',
    'shelves', 'slate', 'stair', and upstairs 'flue' (the chimney stack passing through, FLUE_W wide) and
    'pegs' (a peg rail with a cloak and a hat).

    Returns (surface, parts): parts maps what the room needs to know, in the wall's own pixels: the
    windows' openings, the fire's spot, the sconces' flames, the hatch's opening and the stair's top
    ('stair' is only the stairwell's dark: the flight itself is `stair_flight`, standing on the floor)."""
    global WALL_H, WAINSCOT_TOP
    taproom = WALL_H, WAINSCOT_TOP
    if height is not None:                        # the helpers below read the wall's height from these
        WALL_H, WAINSCOT_TOP = height, height - 28
    try:
        return _back_wall(width, posts, features)
    finally:
        WALL_H, WAINSCOT_TOP = taproom


def _back_wall(width, posts, features):
    r = rng('griffin-wall')
    c = Canvas(width, WALL_H)
    plate, rail = 6, 32
    noise = Noise('griffin-plaster', 256, 16)
    chimney = [f[1] for f in features if f[0] == 'chimney']
    for y in range(plate, WAINSCOT_TOP):
        for x in range(width):
            k = 0.95 + 0.08 * noise.at(x, y * 2)
            high = 1 - (y - plate) / (WAINSCOT_TOP - plate)
            soot = 0.16 + 0.12 * noise.at(x * 0.5 + 700, y)
            for cx in chimney:
                soot += 0.3 * max(0.0, 1 - abs(x - (cx + 64)) / 130)
            k *= 1 - min(0.6, soot) * high ** 1.6
            c.put(x, y, speckle(shade(PLASTER, k), r, 0.05, 0.03))
    for _ in range(width // 60):                  # hairline cracks in the plaster
        x, y = r.randint(8, width - 8), r.randint(plate + 4, WAINSCOT_TOP - 6)
        for _ in range(r.randint(4, 9)):
            c.darken(x, y, 0.8)
            x += r.choice((-1, 0, 1))
            y += 1
    for x in range(width):
        c.darken(x, plate, 0.72)
        c.darken(x, plate + 1, 0.86)

    _beam(c, r, 0, 0, width, plate, 'h')
    for i, px in enumerate(posts):
        _beam(c, r, px - 4, plate, 8, WAINSCOT_TOP - plate, 'v')
        for y in range(plate, WAINSCOT_TOP):
            for d, k in ((0, 0.78), (1, 0.88)):
                p = c.get(px + 4 + d, y)
                if p is not None and p.r > 150:
                    c.darken(px + 4 + d, y, k)
        if i + 1 < len(posts):                    # the rail to the next post
            nx = posts[i + 1]
            _beam(c, r, px + 4, rail, nx - px - 8, 4, 'h')
            for x in range(px + 4, nx - 4):
                c.darken(x, rail + 4, 0.8)

    _wainscot(c, r, width)

    parts = {'windows': [], 'sconces': [], 'fire': None, 'hatch': None, 'stair': None, 'slate': None}
    for feature in features:
        kind, x = feature[0], feature[1]
        if kind == 'window':
            parts['windows'].append(_leaded_window(c, r, x, 10))
        elif kind == 'chimney':
            parts['fire'] = _chimney_breast(c, r, x)
        elif kind == 'sconce':
            parts['sconces'].append(_sconce(c, r, x, feature[2] if len(feature) > 2 else 30))
        elif kind == 'hatch':
            parts['hatch'] = _hatch(c, r, x, 26)
        elif kind == 'shelves':
            _tankard_shelves(c, r, x, (12, 27))
        elif kind == 'slate':
            parts['slate'] = _menu_slate(c, r, x, 38)
        elif kind == 'stair':
            parts['stair'] = _stairwell(c, r, x, width)
        elif kind == 'flue':
            _flue(c, r, x)
        elif kind == 'pegs':
            _peg_rail(c, r, x, feature[2] if len(feature) > 2 else 20)
    # the floor meets the wall in shadow
    for x in range(width):
        c.darken(x, WALL_H - 1, 0.66)
        c.darken(x, WALL_H - 2, 0.84)
    return c.surface, parts


def _beam(c, r, x0, y0, w, h, grain, colour=OAK):
    c.rect(x0, y0, w, h, colour, r, grain)
    for _ in range(max(1, w * h // 300)):
        x, y = r.randint(x0, x0 + w - 1), r.randint(y0, y0 + h - 1)
        c.put(x, y, shade(colour, 0.7))


def _wainscot(c, r, width):
    """Upright oak planks from the floor to a capping rail, a skirting along the foot."""
    x, i = 0, 0
    while x < width:
        w = 7
        tone = (1.0, 0.92, 1.05, 0.96)[i % 4] * r.uniform(0.97, 1.03)
        for y in range(WAINSCOT_TOP + 4, WALL_H - 3):
            for xx in range(x, min(width, x + w)):
                k = tone * (1.08 if xx == x else (0.6 if xx == x + w - 1 else 1.0))
                k *= 0.97 + 0.06 * _GRAIN.at(y * 3, xx)
                c.put(xx, y, speckle(shade(OAK_LIGHT, k * 0.86), r, 0.04, 0.02))
        x += w
        i += 1
    c.rect(0, WAINSCOT_TOP, width, 4, OAK, r, 'h')     # the capping rail, lit on top
    for x in range(width):
        c.put(x, WAINSCOT_TOP, shade(OAK, 1.35))
        c.darken(x, WAINSCOT_TOP + 4, 0.7)
    c.rect(0, WALL_H - 3, width, 3, shade(OAK, 0.8), r, 'h')


def _leaded_window(c, r, x0, top):
    """A casement of diamond panes in lead (the facade's windows), in an oak frame with a sill.
    The panes are see-through: the sky is drawn behind the wall. Returns the opening."""
    w, h = 26, 32
    c.rect(x0 - 3, top - 3, w + 6, h + 6, OAK, r, 'v')
    for y in range(top, top + h):
        for x in range(x0, x0 + w):
            u, v = x - x0, y - top
            lead = (u + v) % 7 == 0 or (u - v) % 7 == 0 or u == w // 2
            if lead:
                c.put(x, y, LEAD)
            else:
                c.put(x, y, (0, 0, 0), 0)
    c.rect(x0 - 5, top + h, w + 10, 4, shade(OAK, 1.15), r, 'h')      # the sill
    for x in range(x0 - 5, x0 + w + 5):
        c.darken(x, top + h + 4, 0.7)
    return pygame.Rect(x0, top, w, h)


def _chimney_breast(c, r, x0):
    """The stone chimney breast, 128 px wide from the ceiling to the floor, standing out of the wall,
    with the fireplace in it: an oak lintel (the bressummer) over a sooty opening, an iron crane with a
    pot, firedogs and a ham hung in the smoke, pewter on the lintel. Returns the fire's foot centre."""
    W = 128
    # the stone, in courses
    y = 0
    course = 0
    while y < WALL_H:
        h = 7 if course % 2 == 0 else 6
        x = x0 - (r.randint(0, 9) if course % 2 else r.randint(6, 14))
        while x < x0 + W:
            sw = r.randint(12, 22)
            col = jitter(shade(BREAST, r.uniform(0.86, 1.08)), r, 5)
            for yy in range(y, min(WALL_H, y + h - 1)):
                for xx in range(max(x0, x), min(x0 + W, x + sw - 1)):
                    k = 1.1 if yy == y else (0.86 if yy == y + h - 2 else 1.0)
                    c.put(xx, yy, speckle(shade(col, k), r, 0.08, 0.05))
            for yy in range(y, min(WALL_H, y + h)):
                if x0 <= x + sw - 1 < x0 + W:
                    c.put(x + sw - 1, yy, FLAG_MORTAR)
            for xx in range(max(x0, x), min(x0 + W, x + sw)):
                if y + h - 1 < WALL_H:
                    c.put(xx, y + h - 1, FLAG_MORTAR)
            x += sw
        y += h
        course += 1
    # it stands out: lit on its left edge, shadow on its right and on the plaster beside it
    for yy in range(WALL_H):
        c.darken(x0, yy, 1.2)
        c.darken(x0 + 1, yy, 1.1)
        c.darken(x0 + W - 1, yy, 0.62)
        c.darken(x0 + W - 2, yy, 0.8)
        for d, k in ((0, 0.62), (1, 0.74), (2, 0.86), (3, 0.94)):
            c.darken(x0 + W + d, yy, k)
    # the opening
    ox0, ox1, otop = x0 + 18, x0 + W - 18, WALL_H - 44
    for yy in range(otop, WALL_H):
        for xx in range(ox0, ox1):
            depth = min(xx - ox0, ox1 - 1 - xx, yy - otop)
            k = 0.5 + 0.5 * min(1.0, depth / 10)
            c.put(xx, yy, speckle(shade(SOOT, 1.5 - 0.5 * k), r, 0.12, 0.05))
    for xx in range(ox0, ox1):                    # the hearth's back stone, warm from the fire
        for yy in range(WALL_H - 10, WALL_H):
            c.put(xx, yy, speckle(shade((96, 70, 54), 0.7 + 0.03 * (yy - WALL_H + 10)), r, 0.1, 0.05))
    # soot up the stone above the opening
    for yy in range(0, otop):
        for xx in range(ox0 - 6, ox1 + 6):
            t = 1 - (otop - yy) / otop
            centre = 1 - abs(xx - (ox0 + ox1) / 2) / ((ox1 - ox0) / 2 + 6)
            c.darken(xx, yy, 1 - 0.45 * max(0.0, centre) * t ** 1.5)
    # the bressummer, its ends set into the stone
    c.rect(ox0 - 8, otop - 8, ox1 - ox0 + 16, 8, OAK, r, 'h')
    for xx in range(ox0 - 8, ox1 + 8):
        c.put(xx, otop - 8, shade(OAK, 1.4))
        c.darken(xx, otop, 0.55)
    for xx in (ox0 + 10, ox1 - 12):               # two pegs
        c.put(xx, otop - 4, shade(OAK, 0.55))
    # on the lintel: two pewter plates leaning, a tankard, a candlestick
    for px in (ox0 + 4, ox1 - 16):
        plate = Canvas(13, 13)
        plate.ellipse(6, 6, 6, 6, PEWTER)
        plate.ellipse(6, 6, 3.5, 3.5, shade(PEWTER, 0.86), lit=False)
        c.surface.blit(outlined(plate.surface, (40, 40, 44)), (px, otop - 23))
    _tankard(c, r, ox0 + 30, otop - 8, PEWTER)
    _tankard(c, r, ox0 + 41, otop - 8, (120, 86, 54))
    for yy in range(otop - 18, otop - 8):        # a candlestick, unlit by day
        c.put(ox1 - 30, yy, (226, 214, 180) if yy < otop - 12 else shade(PEWTER, 0.9))
    c.put(ox1 - 31, otop - 9, PEWTER)
    c.put(ox1 - 29, otop - 9, PEWTER)
    # the iron crane from the left jamb and its pot
    arm_y = otop + 8
    for xx in range(ox0, ox0 + 34):
        c.put(xx, arm_y, IRON)
    for yy in range(otop + 4, WALL_H - 6):
        c.put(ox0 + 1, yy, IRON)
    for yy in range(arm_y, arm_y + 12):
        c.put(ox0 + 30, yy, shade(IRON, 1.2))
    pot = Canvas(18, 14)
    pot.ellipse(9, 8, 8, 5.5, IRON)
    for xx in range(3, 15):
        pot.put(xx, 3, shade(IRON, 1.4))
    pot.put(5, 6, (110, 108, 104))
    c.surface.blit(outlined(pot.surface, (24, 22, 20)), (ox0 + 21, arm_y + 10))
    # a ham hung in the smoke, from a hook in the lintel
    hx = ox1 - 22
    for yy in range(otop, otop + 6):
        c.put(hx, yy, IRON)
    ham = Canvas(12, 16)
    ham.ellipse(6, 9, 5, 6.5, (124, 62, 40))
    ham.ellipse(6, 3, 2, 2, (200, 180, 150))
    for yy in range(6, 15):
        ham.darken(9, yy, 0.7)
    c.surface.blit(outlined(ham.surface, (40, 24, 18)), (hx - 6, otop + 5))
    # the firedogs, either side of where the fire burns
    fire_x = (ox0 + ox1) // 2 + 4
    for fx in (fire_x - 18, fire_x + 14):
        for yy in range(WALL_H - 12, WALL_H - 1):
            c.put(fx, yy, IRON)
            c.put(fx + 1, yy, shade(IRON, 0.7))
        c.put(fx, WALL_H - 13, shade(IRON, 1.5))
        c.put(fx - 1, WALL_H - 2, IRON)
        c.put(fx + 2, WALL_H - 2, IRON)
    return (fire_x, WALL_H - 2)


FLUE_W = 48                     # the chimney stack upstairs, narrower than the breast round the fireplace


def _stone_courses(c, r, x0, W, colour=BREAST):
    """Coursed stone from the wall's top to its foot, `W` wide from x0, standing out of the wall."""
    y, course = 0, 0
    while y < WALL_H:
        h = 7 if course % 2 == 0 else 6
        x = x0 - (r.randint(0, 9) if course % 2 else r.randint(6, 14))
        while x < x0 + W:
            sw = r.randint(12, 22)
            col = jitter(shade(colour, r.uniform(0.86, 1.08)), r, 5)
            for yy in range(y, min(WALL_H, y + h - 1)):
                for xx in range(max(x0, x), min(x0 + W, x + sw - 1)):
                    k = 1.1 if yy == y else (0.86 if yy == y + h - 2 else 1.0)
                    c.put(xx, yy, speckle(shade(col, k), r, 0.08, 0.05))
            for yy in range(y, min(WALL_H, y + h)):
                if x0 <= x + sw - 1 < x0 + W:
                    c.put(x + sw - 1, yy, FLAG_MORTAR)
            for xx in range(max(x0, x), min(x0 + W, x + sw)):
                if y + h - 1 < WALL_H:
                    c.put(xx, y + h - 1, FLAG_MORTAR)
            x += sw
        y += h
        course += 1
    for yy in range(WALL_H):
        c.darken(x0, yy, 1.2)
        c.darken(x0 + 1, yy, 1.1)
        c.darken(x0 + W - 1, yy, 0.62)
        c.darken(x0 + W - 2, yy, 0.8)
        for d, k in ((0, 0.62), (1, 0.74), (2, 0.86), (3, 0.94)):
            c.darken(x0 + W + d, yy, k)


def _flue(c, r, x0):
    """The chimney stack from the fireplace below, rising through the guest floor between two rooms and
    warming both: coursed stone, a little sooty where it meets the ceiling."""
    _stone_courses(c, r, x0, FLUE_W)
    for yy in range(0, 14):
        for xx in range(x0, x0 + FLUE_W):
            c.darken(xx, yy, 0.8 + 0.2 * yy / 14)


def _peg_rail(c, r, x0, y):
    """An oak peg rail with four pegs, a brown wool cloak hung on one and a felt hat on another."""
    w = 44
    c.rect(x0, y, w, 4, OAK, r, 'h')
    for x in range(x0, x0 + w):
        c.darken(x, y + 4, 0.72)
    for i in range(4):
        px = x0 + 4 + i * 12
        c.put(px, y + 4, shade(OAK_LIGHT, 1.1))
        c.put(px + 1, y + 4, shade(OAK, 0.8))
        c.put(px, y + 5, shade(OAK_LIGHT, 0.9))
    cloak = (104, 74, 50)
    for yy in range(y + 4, y + 34):                 # the cloak, hanging in folds from the first peg
        t = (yy - y - 4) / 30
        half = 3 + round(7 * t ** 0.7)
        cx = x0 + 5
        for xx in range(cx - half, cx + half + 1):
            fold = 1.0 + 0.14 * math.sin((xx - cx) * 1.3 + t * 2)
            k = fold * (1.12 if xx == cx - half else (0.7 if xx == cx + half else 1.0))
            c.put(xx, yy, speckle(shade(cloak, k), r, 0.05, 0.03))
    for xx in range(x0 + 1, x0 + 10):              # its hood, gathered at the peg
        c.put(xx, y + 6, shade(cloak, 0.8))
    hat = (62, 70, 56)                               # a felt hat on the third peg
    hx = x0 + 28
    c.ellipse(hx, y + 9, 7, 2, shade(hat, 0.85))
    c.ellipse(hx, y + 6, 4, 3.5, hat)


def _sconce(c, r, x, y):
    """An iron bracket on a post with a tallow candle on its pricket. Returns the flame's spot."""
    for i in range(6):
        c.put(x + i, y + 6, IRON)
    c.put(x, y + 5, IRON)
    c.put(x, y + 7, IRON)
    c.put(x + 1, y + 8, IRON)
    for yy in range(y, y + 6):
        c.put(x + 5, yy, (228, 216, 184))
        c.put(x + 6, yy, (196, 184, 152))
    c.put(x + 5, y - 1, (60, 50, 40))
    for yy in range(y - 12, y - 1):              # soot over the flame
        for xx in range(x + 3, x + 9):
            c.darken(xx, yy, 0.9 + 0.08 * (y - yy) / 12)
    return (x + 5, y - 3)


def _hatch(c, r, x0, top):
    """The kitchen's serving hatch: an opening in an oak frame with a ledge, a curtain drawn half
    across it, the kitchen's warm dark behind with a pot shelf glimpsed. Returns the opening."""
    w, h = 40, WAINSCOT_TOP - top
    c.rect(x0 - 4, top - 4, w + 8, h + 4, OAK, r, 'v')
    for yy in range(top, top + h):
        for xx in range(x0, x0 + w):
            t = (yy - top) / h
            c.put(xx, yy, speckle(mix((44, 30, 22), (96, 58, 32), t * 0.8), r, 0.1, 0.05))
    for xx in range(x0 + 14, x0 + w - 2):        # a shelf in the kitchen, with pots
        c.put(xx, top + 12, (70, 50, 34))
    for px, ph in ((x0 + 18, 6), (x0 + 24, 8), (x0 + 31, 5)):
        for yy in range(top + 12 - ph, top + 12):
            c.put(px, yy, shade(CLAY, 0.6))
            c.put(px + 1, yy, shade(CLAY, 0.5))
    for yy in range(top, top + h - 2):            # the curtain, in folds, drawn to the left
        for xx in range(x0, x0 + 13):
            fold = 1.0 + 0.16 * math.sin((xx - x0) * 1.4)
            c.put(xx, yy, speckle(shade(CLOTH_RED, fold * (0.95 if yy > top + h - 8 else 1.0)), r, 0.04, 0.03))
    for xx in range(x0 - 4, x0 + w + 4):
        c.put(xx, top - 5, IRON)                  # its rod
    c.rect(x0 - 6, top + h - 3, w + 12, 5, shade(OAK, 1.2), r, 'h')   # the ledge, worn pale
    for xx in range(x0 - 6, x0 + w + 6):
        c.put(xx, top + h - 3, shade(OAK_LIGHT, 1.3))
    _tankard(c, r, x0 + 26, top + h - 3, PEWTER)
    # chalked tally marks on the post beside it
    tx = x0 + w + 10
    for i in range(7):
        for yy in range(top + 2, top + 8):
            if i % 5 != 4:
                c.put(tx + i * 2, yy, CHALK)
        if i % 5 == 4:
            c.line(tx + i * 2 - 8, top + 6, tx + i * 2, top + 3, CHALK)
    return pygame.Rect(x0, top, w, h - 3)


def _tankard_shelves(c, r, x0, levels):
    """Two shelves on brackets with tankards, jugs and wooden cups on them."""
    w = 60
    for i, y in enumerate(levels):
        c.rect(x0, y, w, 3, OAK_LIGHT, r, 'h')
        for x in range(x0, x0 + w):
            c.darken(x, y + 3, 0.68)
            c.darken(x, y + 4, 0.84)
        for bx in (x0 + 5, x0 + w - 8):
            for j in range(5):
                for k in range(max(1, 4 - j)):
                    c.put(bx + k, y + 3 + j, shade(OAK, 0.9))
        x = x0 + 3
        while x < x0 + w - 6:
            kind = r.choice(('pewter', 'pewter', 'wood', 'jug', 'cup'))
            if kind == 'pewter':
                _tankard(c, r, x, y, PEWTER)
                x += 9
            elif kind == 'wood':
                _tankard(c, r, x, y, (124, 88, 56))
                x += 9
            elif kind == 'jug':
                _jug(c, r, x + 4, y)
                x += 10
            else:
                for yy in range(y - 4, y):
                    c.put(x + 1, yy, (150, 112, 70))
                    c.put(x + 2, yy, (128, 94, 58))
                    c.put(x + 3, yy, (112, 82, 50))
                x += 6


def _menu_slate(c, r, x0, top):
    """A slate in a wooden frame hung from a nail, the day's dishes chalked on it in scribbled lines."""
    w, h = 34, WAINSCOT_TOP - top - 2
    c.rect(x0 - 2, top - 2, w + 4, h + 4, OAK_LIGHT, r, 'h')
    for yy in range(top, top + h):
        for xx in range(x0, x0 + w):
            c.put(xx, yy, speckle(SLATE, r, 0.1, 0.08))
    c.line(x0 + w // 2 - 6, top - 2, x0 + w // 2, top - 7, (90, 70, 50))
    c.line(x0 + w // 2 + 6, top - 2, x0 + w // 2, top - 7, (90, 70, 50))
    c.put(x0 + w // 2, top - 7, IRON)
    for i, yy in enumerate(range(top + 3, top + h - 2, 4)):    # the chalked dishes, a price after each
        end = x0 + r.randint(16, 24)
        xx = x0 + 3
        while xx < end:
            if r.random() < 0.8:
                c.put(xx, yy, CHALK if r.random() < 0.8 else shade(CHALK, 0.8))
            if r.random() < 0.3:
                c.put(xx, yy - 1, shade(CHALK, 0.86))
            xx += 1
        for dx in range(3):
            c.put(x0 + w - 7 + dx, yy, CHALK)
    for xx in range(x0 + 2, x0 + w - 2):          # chalk dust along the frame's foot
        if r.random() < 0.5:
            c.put(xx, top + h - 1, shade(CHALK, 0.7))
    return pygame.Rect(x0 - 2, top - 7, w + 4, h + 9)


def _stairwell(c, r, x0, width):
    """The dark of the stairwell going up through the ceiling, over the stair's upper half (the stair
    itself stands in front of the wall, `stair_flight`). Returns the stair's top."""
    run = width - x0
    for xx in range(x0 + round(run * 0.38), width):
        t = (xx - x0) / run
        bottom = round(WALL_H * (1 - t) * 0.9) + 6     # it follows the stair's slope down
        for yy in range(0, min(WALL_H - 4, bottom)):
            depth = min(1.0, (xx - x0 - run * 0.38) / 16, (bottom - yy) / 10)
            c.put(xx, yy, shade((24, 18, 14), 1.25 - 0.35 * depth))
    for xx in range(x0 + round(run * 0.38) - 3, width):      # the trimmer beam round the hole
        c.put(xx, 0, shade(OAK, 0.8))
    return (width - 4, 2)


def _tankard(c, r, x, foot, colour):
    """A tankard standing on `foot`, its handle on the right: x is its left edge."""
    for yy in range(foot - 7, foot):
        for xx in range(x, x + 6):
            k = 1.2 if xx == x else (0.7 if xx == x + 5 else 1.0)
            c.put(xx, yy, shade(colour, k))
    for xx in range(x, x + 6):
        c.put(xx, foot - 7, shade(colour, 1.35))
        c.put(xx, foot - 1, shade(colour, 0.8))
    c.put(x + 6, foot - 6, shade(colour, 0.75))
    c.put(x + 7, foot - 5, shade(colour, 0.75))
    c.put(x + 7, foot - 4, shade(colour, 0.75))
    c.put(x + 6, foot - 3, shade(colour, 0.75))
    if colour[0] > 140:                           # pewter has a lid's thumbpiece
        c.put(x + 5, foot - 8, shade(colour, 1.1))


def _jug(c, r, cx, foot):
    for yy in range(foot - 9, foot):
        t = (yy - foot + 9) / 9
        half = 2 + round(2 * math.sin(t * math.pi))
        for xx in range(cx - half, cx + half + 1):
            k = 1.2 if xx == cx - half else (0.7 if xx == cx + half else 1.0)
            c.put(xx, yy, shade(CLAY, k))
    c.put(cx + 4, foot - 6, shade(CLAY, 0.7))
    c.put(cx + 4, foot - 5, shade(CLAY, 0.7))


# ---------------------------------------------------------------- furniture

def counter(front_len, back):
    """The bar counter: a panelled oak front running east-west, and its return turning north to the
    wall at its west end (`back` px of its top, seen from above), so nobody walks round behind it.
    A flap at the east end. On it tankards, a jug and a lantern. Returns (surface, lantern): the
    lantern's flame in the surface's pixels. The surface's bottom is the front's foot."""
    r = rng('griffin-counter')
    top_d, face = 12, 24
    W, H = front_len, back + top_d + face
    c = Canvas(W, H)
    # the return's top, from the wall down to the front's top
    for yy in range(0, back):
        for xx in range(0, 16):
            k = 1.12 if xx == 0 else (0.72 if xx == 15 else 1.0)
            c.put(xx, yy, speckle(shade(OAK, k * (0.97 + 0.06 * _GRAIN.at(xx * 3, yy))), r, 0.04, 0.02))
    # the front's top: dark polished oak, a lit edge, rings where tankards stood
    y_top = back
    for yy in range(y_top, y_top + top_d):
        for xx in range(W):
            k = 1.0 + 0.06 * _GRAIN.at(xx, yy * 3) - 0.03
            if yy == y_top:
                k *= 1.3
            elif yy == y_top + top_d - 1:
                k *= 1.18                        # the worn front edge
            c.put(xx, yy, speckle(shade(OAK, k), r, 0.04, 0.02))
    for _ in range(4):
        rx, ry = r.randint(20, W - 30), y_top + r.randint(3, 8)
        for a in range(12):
            c.darken(rx + round(3 * math.cos(a / 12 * math.tau)), ry + round(1.5 * math.sin(a / 12 * math.tau)), 0.84)
    # the flap at the east end: a gap and two hinges across its top
    fx = W - 28
    for yy in range(y_top, y_top + top_d):
        c.put(fx, yy, shade(OAK, 0.5))
    for hy in (y_top + 3, y_top + 8):
        for xx in range(fx - 3, fx + 4):
            c.put(xx, hy, IRON)
    # the panelled front
    y_face = y_top + top_d
    for yy in range(y_face, H):
        for xx in range(W):
            c.put(xx, yy, speckle(shade(OAK, 0.84 * (0.97 + 0.06 * _GRAIN.at(yy * 3, xx))), r, 0.04, 0.02))
    for xx in range(W):
        c.put(xx, y_face, shade(OAK, 0.5))
        c.put(xx, H - 1, shade(OAK, 0.55))
        c.put(xx, H - 2, shade(OAK, 0.7))
    px = 4
    while px + 18 < W:
        if px + 18 > fx - 2 and px < fx + 2:
            px = fx + 4
            continue
        pw = min(20, fx - 4 - px) if px < fx else min(20, W - 4 - px)
        if pw < 8:
            break
        for yy in range(y_face + 4, H - 5):
            for xx in range(px, px + pw):
                k = 1.0
                if yy == y_face + 4 or xx == px:
                    k = 0.62                         # the panel sunk into its frame, in shadow
                elif yy == H - 6 or xx == px + pw - 1:
                    k = 1.22
                c.put(xx, yy, shade(OAK_LIGHT, 0.82 * k))
        px += pw + 5
    c.put(fx + 12, y_face + 10, shade(IRON, 1.4))   # the flap's ring
    c.put(fx + 13, y_face + 11, IRON)
    c.put(fx + 11, y_face + 11, IRON)
    # what stands on it
    _tankard(c, r, 34, y_top + 7, PEWTER)
    _tankard(c, r, 46, y_top + 9, PEWTER)
    _tankard(c, r, 62, y_top + 6, (124, 88, 56))
    _jug(c, r, 86, y_top + 8)
    # a horn lantern at the east end, by the flap
    lx, ly = fx - 16, y_top + 8
    for yy in range(ly - 12, ly):
        for xx in range(lx, lx + 7):
            edge = xx in (lx, lx + 6) or yy in (ly - 12, ly - 1)
            c.put(xx, yy, IRON if edge else (196, 160, 96))
    for xx in range(lx + 1, lx + 6):
        c.put(xx, ly - 13, IRON)
    c.put(lx + 3, ly - 14, IRON)
    return outlined(c.surface), (lx + 3, ly - 6)


COUNTER_HEIGHT = 24             # how high the counter's top stands over the floor


def counter_return(length):
    """An end of the counter turning north to the back wall, seen from above: only its top shows in this
    view, a strip of dark oak `length` px long (from the wall to where the front's top begins) standing
    COUNTER_HEIGHT over the floor. The picture is that strip with COUNTER_HEIGHT see-through rows under
    it, so its footprint is its bottom `length` rows."""
    r = rng('griffin-counter-return', length)
    c = Canvas(16, length + COUNTER_HEIGHT)
    for yy in range(length):
        for xx in range(16):
            k = 1.12 if xx == 0 else (0.72 if xx == 15 else 1.0)
            c.put(xx, yy, speckle(shade(OAK, k * (0.97 + 0.06 * _GRAIN.at(xx * 3, yy))), r, 0.04, 0.02))
    for xx in range(16):
        c.put(xx, 0, shade(OAK, 1.3))             # where it meets the wainscot
    return outlined(c.surface)


HEARTH_W = 92                   # the fireplace's opening, which the hearth fills
HEARTH_BACK = 14                # px of the opening's foot the ash bed shows over the floor line


def hearth():
    """The fireplace's hearth: the bed of ash and embers at the opening's foot and the raised kerb of
    stones in front of it, standing on the floor before the chimney breast. Returns (surface, glow, at):
    the fire (`fire`), drawn after the lighting, and its top-left in the surface's pixels."""
    r = rng('griffin-hearth')
    W, H = HEARTH_W, HEARTH_BACK + 10
    c = Canvas(W, H)
    for yy in range(4, HEARTH_BACK):              # the ash bed, embers glowing in it
        for xx in range(2, W - 2):
            t = (yy - 4) / (HEARTH_BACK - 4)
            c.put(xx, yy, speckle(mix((52, 46, 42), (112, 106, 98), t * 0.6), r, 0.15, 0.08))
    for _ in range(30):
        c.put(r.randint(20, W - 20), r.randint(HEARTH_BACK - 6, HEARTH_BACK - 1),
              r.choice(((230, 110, 40), (190, 60, 30), (250, 170, 70))))
    x = 0                                         # the kerb: a row of dressed stones, their tops lit
    while x < W:
        w = r.randint(12, 20)
        col = jitter(shade(BREAST, r.uniform(0.86, 1.04)), r, 5)
        for yy in range(HEARTH_BACK, H):
            for xx in range(x, min(W, x + w - 1)):
                top = yy < HEARTH_BACK + 3
                k = (1.18 if yy == HEARTH_BACK else 1.06) if top else (0.82 if yy < H - 1 else 0.6)
                c.put(xx, yy, speckle(shade(col, k), r, 0.06, 0.04))
        for yy in range(HEARTH_BACK, H):
            if x + w - 1 < W:
                c.put(x + w - 1, yy, FLAG_MORTAR)
        x += w
    flames, (fx, fy) = fire()
    fire_x = HEARTH_W // 2 + 4                    # where the chimney breast's fire burns (_chimney_breast)
    surface = outlined(c.surface)
    return surface, flames, (1 + fire_x - fx, 1 + HEARTH_BACK - 2 - fy)


def casks(n=3):
    """Casks lying on a stillage along the back wall, their heads towards us, each with a tap."""
    r = rng('griffin-casks', n)
    D = 24
    W, H = n * (D + 4) + 4, D + 12
    c = Canvas(W, H)
    for i in range(n):                            # the stillage's two beams under them
        pass
    for yy in range(H - 7, H - 2):
        for xx in range(W):
            c.put(xx, yy, shade(OAK, 1.15 if yy == H - 7 else 0.85))
    for i in range(n):
        cx, cy = 4 + i * (D + 4) + D / 2, H - 6 - D / 2
        # the cask's belly going back into the wall: a band over the head
        for yy in range(round(cy - D / 2) - 4, round(cy)):
            for xx in range(round(cx - D / 2 + 1), round(cx + D / 2 - 1)):
                c.put(xx, yy, shade((120, 84, 52), 0.8 if (xx % 4) else 0.68))
        for xx in range(round(cx - D / 2 + 1), round(cx + D / 2 - 1)):
            c.put(xx, round(cy - D / 2) - 2, shade(IRON, 1.2))
        # the head: boards across, an iron hoop round
        for yy in range(round(cy - D / 2), round(cy + D / 2) + 1):
            for xx in range(round(cx - D / 2), round(cx + D / 2) + 1):
                d = math.hypot(xx + 0.5 - cx, yy + 0.5 - cy) / (D / 2)
                if d <= 1.0:
                    if d > 0.84:
                        col = shade(IRON, 1.25 - 0.5 * (yy - cy + D / 2) / D)
                    else:
                        col = shade((150, 108, 66), (0.8 if (yy - round(cy - D / 2)) % 6 == 0 else 1.0)
                                    * (1.12 - 0.24 * (yy - cy + D / 2) / D))
                    c.put(xx, yy, speckle(col, r, 0.05, 0.03))
        # the tap, and a dark drip stain under it
        tx, ty = round(cx), round(cy + D / 4)
        for xx in range(tx - 1, tx + 2):
            c.put(xx, ty, (156, 120, 74))
            c.put(xx, ty + 1, (120, 90, 56))
        c.put(tx, ty - 1, (176, 140, 90))
        c.put(tx, ty + 2, (96, 70, 44))
        c.put(tx, ty + 3, (96, 70, 44))
        for yy in range(ty + 4, round(cy + D / 2)):
            c.darken(tx, yy, 0.82)
        # a chalk mark on its head: what is in it
        for d in range(3):
            c.put(round(cx - 4) + d, round(cy - 5), CHALK)
            c.put(round(cx - 4) + d, round(cy - 3) + (d % 2), CHALK)
    return outlined(c.surface)


def settle(length=100):
    """A high-backed settle seen from behind (it faces the fire): its back of upright boards between
    two end posts with knobs, the arms showing at the ends, the seat's edge under the back."""
    r = rng('griffin-settle', length)
    W, H = length, 40
    c = Canvas(W, H)
    for yy in range(6, H - 6):
        for xx in range(4, W - 4):
            k = (0.7 if (xx - 4) % 9 == 8 else 1.0) * (0.96 + 0.08 * _GRAIN.at(yy * 3, xx))
            k *= 1.08 if yy == 6 else 1.0
            c.put(xx, yy, speckle(shade(OAK_LIGHT, 0.82 * k), r, 0.04, 0.02))
    c.rect(2, 4, W - 4, 4, OAK, r, 'h')           # the top rail, worn pale where hands rest
    for xx in range(2, W - 2):
        c.put(xx, 4, shade(OAK_LIGHT, 1.2 if 20 < xx < W - 20 else 1.0))
    for ex in (0, W - 5):                         # the end posts with their knobs
        c.rect(ex, 4, 5, H - 4, OAK, r, 'v')
        c.ellipse(ex + 2.5, 3, 3, 2.5, shade(OAK, 1.1))
    for yy in range(H - 6, H):                    # the legs, and the seat's shadow between them
        for xx in range(5, W - 5):
            c.put(xx, yy, shade(OAK, 0.45))
    return outlined(c.surface)


def long_table(length, setting):
    """An oak table on four legs joined by a stretcher, set by `setting` ('ale', 'meal' or 'cards')
    with tankards, bowls, bread, a candle, dice or a spill. Returns (surface, candle)."""
    r = rng('griffin-table', length, setting)
    top, depth = 14, 24
    W, H = length, top + depth + 4 + 16
    c = Canvas(W, H)
    for i in range(3):                            # three boards lengthwise
        y0 = top + i * (depth // 3)
        tone = r.uniform(0.94, 1.06)
        for yy in range(y0, y0 + depth // 3):
            for xx in range(1, W - 1):
                k = tone * (0.97 + 0.06 * _GRAIN.at(xx, yy * 3))
                if yy == y0:
                    k *= 1.1
                elif yy == y0 + depth // 3 - 1:
                    k *= 0.8
                c.put(xx, yy, speckle(shade(OAK_LIGHT, k), r, 0.04, 0.02))
    c.rect(1, top + depth, W - 2, 4, shade(OAK, 0.92), r, 'h')       # the edge facing us
    for lx in (6, W - 11):                        # the legs and the stretcher between them
        for yy in range(top + depth + 4, H):
            for xx in range(lx, lx + 5):
                c.put(xx, yy, shade(OAK, 0.72 if xx < lx + 4 else 0.5))
    for xx in range(11, W - 11):
        c.put(xx, H - 5, shade(OAK, 0.58))
        c.put(xx, H - 4, shade(OAK, 0.48))
    candle = None
    things = {
        'ale': ['pewter', 'wood', 'pewter', 'jug', 'spill', 'wood', 'candle', 'pewter'],
        'meal': ['bowl', 'bread', 'pewter', 'bowl', 'candle', 'knife', 'wood', 'bowl'],
        'cards': ['dice', 'pewter', 'candle', 'coins', 'wood', 'bowl'],
    }[setting]
    slots = len(things)
    for i, kind in enumerate(things):
        x = round(8 + (W - 22) * (i + 0.5) / slots + r.uniform(-3, 3))
        y = top + (r.choice((8, 12, 16)))
        if kind in ('pewter', 'wood'):
            _tankard(c, r, x - 3, y + 3, PEWTER if kind == 'pewter' else (124, 88, 56))
        elif kind == 'jug':
            _jug(c, r, x, y + 3)
        elif kind == 'bowl':
            c.ellipse(x, y, 5, 3, (150, 112, 70), r)
            c.ellipse(x, y - 0.5, 3.5, 1.6, (176, 150, 100))
        elif kind == 'bread':
            c.ellipse(x, y - 1, 5, 3, (178, 122, 64), r)
            c.put(x - 2, y - 2, (210, 164, 100))
            c.put(x + 1, y - 2, (210, 164, 100))
        elif kind == 'knife':
            for d in range(7):
                c.put(x - 3 + d, y + 2, (176, 176, 170) if d < 4 else (110, 80, 50))
        elif kind == 'spill':
            for _ in range(14):
                c.darken(x + r.randint(-4, 4), y + r.randint(-1, 2), 0.82)
        elif kind == 'dice':
            for dx in (0, 5):
                for yy in range(y - 2, y + 2):
                    for xx in range(x + dx - 2, x + dx + 2):
                        c.put(xx, yy, (226, 218, 196))
                c.put(x + dx - 1, y - 1, (30, 30, 30))
                c.put(x + dx, y, (30, 30, 30))
        elif kind == 'coins':
            for d in range(3):
                c.ellipse(x + d * 3, y + (d % 2), 1.6, 1, (214, 176, 80))
        elif kind == 'candle':
            c.ellipse(x, y + 3, 3, 1.4, PEWTER)
            for yy in range(y - 5, y + 3):
                c.put(x, yy, (228, 216, 184))
                c.put(x + 1, yy, (196, 184, 152))
            c.put(x, y - 6, (60, 50, 40))
            candle = (x, y - 8)
    return outlined(c.surface), candle


def bench(length):
    """A plain oak bench, one of them mended with a cleat."""
    r = rng('griffin-bench', length)
    c = Canvas(length, 16)
    for yy in range(0, 6):
        for xx in range(length):
            k = (1.15 if yy == 0 else 1.0) * (0.97 + 0.06 * _GRAIN.at(xx, yy * 5))
            c.put(xx, yy, speckle(shade(OAK_LIGHT, k), r, 0.04, 0.02))
    c.rect(0, 6, length, 3, shade(OAK, 0.9), r, 'h')
    for lx in (4, length - 8):
        for yy in range(9, 16):
            for xx in range(lx, lx + 4):
                c.put(xx, yy, shade(OAK, 0.72 if xx < lx + 3 else 0.5))
    if length > 90:                               # mended: a cleat nailed across a split
        mx = length // 2 + 7
        for yy in range(0, 6):
            c.put(mx, yy, shade(OAK, 0.55))
        for xx in range(mx - 3, mx + 4):
            c.put(xx, 2, shade(OAK_LIGHT, 0.8))
        c.put(mx - 3, 2, IRON)
        c.put(mx + 3, 2, IRON)
    return outlined(c.surface)


def round_table():
    """A round table on a pedestal, a merels board scratched into its top, two dice, a tankard and a
    candle. Returns (surface, candle)."""
    r = rng('griffin-round')
    W, H = 56, 46
    c = Canvas(W, H)
    cx, cy, rx, ry = 28, 15, 27, 14
    for yy in range(cy, cy + 22):                 # the pedestal and its feet
        for xx in range(cx - 3, cx + 4):
            c.put(xx, yy, shade(OAK, 0.7 if xx < cx + 2 else 0.5))
    for xx in range(cx - 12, cx + 13):
        c.put(xx, cy + 22, shade(OAK, 0.6))
        c.put(xx, cy + 23, shade(OAK, 0.45))
    for yy in range(cy, cy + 4):                  # the top's edge
        for xx in range(W):
            if ((xx + 0.5 - cx) / rx) ** 2 + ((yy - 3 + 0.5 - cy) / ry) ** 2 <= 1:
                c.put(xx, yy + 1, shade(OAK, 0.8))
    for yy in range(cy - ry, cy + ry + 1):
        for xx in range(W):
            d = ((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - cy) / ry) ** 2
            if d <= 1:
                k = (0.97 + 0.06 * _GRAIN.at(xx, yy * 3)) * (1.1 if d > 0.85 and yy < cy else 1.0)
                c.put(xx, yy, speckle(shade(OAK_LIGHT, k), r, 0.04, 0.02))
    # the merels board: three nested squares and the lines between them, seen foreshortened
    for s in (9, 6, 3):
        x0, x1, y0, y1 = cx - s - 4, cx + s - 4, cy - round(s * 0.55), cy + round(s * 0.55)
        for xx in range(x0, x1 + 1):
            c.put(xx, y0, shade(OAK, 0.8))
            c.put(xx, y1, shade(OAK, 0.8))
        for yy in range(y0, y1 + 1):
            c.put(x0, yy, shade(OAK, 0.8))
            c.put(x1, yy, shade(OAK, 0.8))
    for (px, py) in ((cx - 9, cy - 3), (cx + 1, cy + 3), (cx - 4, cy + 5), (cx - 13, cy)):
        c.put(px, py, (234, 228, 210))            # men: pale pebbles and dark ones
    for (px, py) in ((cx - 7, cy + 2), (cx + 5, cy - 5), (cx - 1, cy - 5)):
        c.put(px, py, (40, 36, 34))
    for dx in (cx + 12, cx + 17):
        for yy in range(cy + 1, cy + 4):
            for xx in range(dx - 1, dx + 2):
                c.put(xx, yy, (226, 218, 196))
        c.put(dx, cy + 2, (30, 30, 30))
    _tankard(c, r, cx + 12, cy - 3, PEWTER)
    c.ellipse(cx - 18, cy + 4, 3, 1.4, PEWTER)
    for yy in range(cy - 4, cy + 4):
        c.put(cx - 18, yy, (228, 216, 184))
        c.put(cx - 17, yy, (196, 184, 152))
    c.put(cx - 18, cy - 5, (60, 50, 40))
    return outlined(c.surface), (cx - 18, cy - 7)


def small_table():
    """A square table for two, a candle on it. Returns (surface, candle)."""
    r = rng('griffin-small')
    W, H = 40, 42
    c = Canvas(W, H)
    for yy in range(10, 30):
        for xx in range(1, W - 1):
            k = (0.97 + 0.06 * _GRAIN.at(xx, yy * 3)) * (1.12 if yy == 10 else 1.0)
            c.put(xx, yy, speckle(shade(OAK_LIGHT, k), r, 0.04, 0.02))
    c.rect(1, 30, W - 2, 3, shade(OAK, 0.9), r, 'h')
    for lx in (3, W - 7):
        for yy in range(33, H):
            for xx in range(lx, lx + 4):
                c.put(xx, yy, shade(OAK, 0.7 if xx < lx + 3 else 0.5))
    c.ellipse(26, 22, 3, 1.4, PEWTER)
    for yy in range(14, 22):
        c.put(26, yy, (228, 216, 184))
        c.put(27, yy, (196, 184, 152))
    c.put(26, 13, (60, 50, 40))
    _tankard(c, r, 8, 24, (124, 88, 56))
    return outlined(c.surface), (26, 11)


def stool():
    r = rng('griffin-stool')
    c = Canvas(16, 18)
    for (x0, x1) in ((3, 1), (12, 14), (7, 8)):
        for y in range(7, 18):
            t = (y - 7) / 11
            c.put(round(x0 + (x1 - x0) * t), y, shade(OAK, 0.7))
    c.ellipse(8, 5, 7, 4, OAK_LIGHT, r)
    for x in range(2, 15):
        c.put(x, 9, shade(OAK, 0.7))
    return outlined(c.surface)


def empties_and_broom():
    """A barrel of empty bottles and old corks by the door, a besom broom leaning on it."""
    r = rng('griffin-empties')
    W, H = 34, 46
    c = Canvas(W, H)
    bx, top = 2, 14
    for yy in range(top + 4, H):
        for xx in range(bx, bx + 24):
            t = (xx - bx) / 23
            k = 1.18 - 0.5 * t + (0.0 if (xx - bx) % 5 else -0.12)
            col = shade((122, 86, 52), k)
            if yy in (top + 8, top + 9, H - 6, H - 5):
                col = shade(IRON, 1.25 - 0.6 * t)
            c.put(xx, yy, speckle(col, r))
    c.ellipse(bx + 12, top + 4, 12, 4.5, shade((122, 86, 52), 1.2), r, lit=False)
    c.ellipse(bx + 12, top + 4.5, 10, 3, (42, 32, 24), lit=False)
    for (nx, h, col) in ((bx + 7, 9, (60, 86, 64)), (bx + 12, 11, (70, 60, 40)), (bx + 16, 8, (60, 86, 64))):
        for yy in range(top + 4 - h, top + 5):
            c.put(nx, yy, col)
            c.put(nx + 1, yy, shade(col, 0.7))
        c.put(nx, top + 4 - h, (150, 120, 80))
    for i in range(H - 2):                        # the broom's handle, leaning on the barrel
        x = W - 4 - i * 0.18
        c.put(round(x), i, (146, 110, 70))
    for yy in range(H - 14, H):                   # its twigs
        spread = (yy - H + 14) / 14 * 5
        for xx in range(round(W - 9 - spread), round(W - 4 + spread * 0.6)):
            if (xx + yy) % 2 == 0:
                c.put(xx, yy, shade((150, 118, 64), r.uniform(0.8, 1.1)))
    for xx in range(W - 10, W - 3):
        c.put(xx, H - 15, (90, 70, 50))
    return outlined(c.surface)


ELK = (112, 84, 60)


def elk_hide():
    """An elk's hide lying flat before the fire: a broad stretched hide with its four leg flaps and the
    neck, in three browns, the spine darker, the middle worn paler, a short fringe of fur at the edge."""
    r = rng('griffin-elk-hide')
    W, H = 112, 60
    c = Canvas(W, H)
    cx, cy = W / 2, H / 2
    inside = pygame.mask.Mask((W, H))
    def hide_at(x, y):
        u, v = (x - cx) / 38, (y - cy) / 21
        if u * u + v * v <= 1:
            return True
        for lx, ly in ((-30, -17), (30, -17), (-28, 17), (28, 17)):        # the leg flaps, out at the corners
            ex, ey = x - (cx + lx), y - (cy + ly)
            if (ex / 9) ** 2 + (ey / 6) ** 2 <= 1:
                return True
        for nx in (-44, 44):                                               # the neck at one end, the rump at the other
            ex, ey = x - (cx + nx), y - cy
            if (ex / (8 if nx < 0 else 6)) ** 2 + (ey / (9 if nx < 0 else 11)) ** 2 <= 1:
                return True
        return False
    for y in range(H):
        for x in range(W):
            if hide_at(x, y):
                inside.set_at((x, y))
    for y in range(H):
        for x in range(W):
            if not inside.get_at((x, y)):
                continue
            rim = any(not (0 <= x + dx < W and 0 <= y + dy < H and inside.get_at((x + dx, y + dy)))
                      for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)))
            spine = abs(y - cy) < 3 and abs(x - cx) < 40
            pale = ((x - cx) / 26) ** 2 + ((y - cy) / 12) ** 2 < 1
            col = shade(ELK, 0.72) if spine else (shade(ELK, 1.14) if pale else ELK)
            if rim:
                col = shade(ELK, 0.84 if (x + y) % 3 else 0.7)        # the fur's ragged edge
            k = 1.0 + (0.05 if (x * 3 + y * 7) % 11 == 0 else 0.0) - (0.05 if (x * 5 + y) % 13 == 0 else 0.0)
            c.put(x, y, shade(col, k))
    return outlined(c.surface, (52, 36, 24))


STAIR_DEPTH = 28                # how far the stair stands out from the back wall into the room


def stair_flight(run=128, steps=8):
    """The stair rising east along the back wall up to the floor above, as it stands in the room: each
    step's tread seen from above as a band STAIR_DEPTH deep, its nosing lit, and the stair's closed
    side facing us, planked down to the floor in a stepped outline, with a cupboard door under it; a
    newel post and a handrail on posts along the open side. The steps darken as they rise into the
    stairwell. The surface's bottom row is the floor in front of the stair; its top, the ceiling."""
    r = rng('griffin-stair', run, steps)
    D = STAIR_DEPTH
    W, H = run, WALL_H + D
    c = Canvas(W, H)
    rise, going = WALL_H / steps, run / steps

    def dusk(h):                                  # how dark the stairwell makes a step at height h
        return 1.0 - 0.5 * max(0.0, (h - WALL_H * 0.5) / (WALL_H * 0.5)) ** 1.3

    for k in range(steps):
        x0, x1 = round(k * going), round((k + 1) * going)
        h = (k + 1) * rise
        top = round(WALL_H - h)                   # the tread's back edge, against the wall
        front = top + D                           # its front edge, over the side
        dark = dusk(h)
        for xx in range(x0, x1):
            for yy in range(max(0, top), front):  # the tread, boards running along it
                k_ = 1.22 + 0.06 * _GRAIN.at(xx, yy * 3) - 0.03
                if yy >= front - 3:
                    k_ *= (1.2, 1.32, 0.7)[yy - front + 3]     # the nosing: lit, and its edge
                elif yy - top < 4:
                    k_ *= 0.78 + 0.05 * (yy - top)             # in the wall's shadow
                if xx == x0 and k > 0:
                    k_ *= 0.8                     # where this step rises from the last
                if (yy - top) % 8 == 7 and yy < front - 3:
                    k_ *= 0.86                    # the joint between two tread boards
                c.put(xx, yy, speckle(shade(OAK_LIGHT, k_ * dark), r, 0.03, 0.02))
            for yy in range(front, H):            # the closed side, down to the floor
                plank = (yy - front) % 7 == 6             # the side boarded across
                k_ = (0.46 if plank else 0.6) * (0.96 + 0.08 * _GRAIN.at(xx, yy * 3))
                if yy == front:
                    k_ = 0.5                      # the stringer's shadowed top
                c.put(xx, yy, speckle(shade(OAK_LIGHT, k_ * max(dark, 0.6)), r, 0.03, 0.02))
    for xx in range(W):                           # the stringer's foot on the floor, and its shadow
        c.put(xx, H - 1, shade(OAK, 0.6))
        c.put(xx, H - 2, shade(OAK, 0.75))
    # the cupboard under the stair: a small door with strap hinges and a ring
    dx0, dw, dtop = round(run * 0.56), 18, H - 30
    for yy in range(dtop, H - 2):
        for xx in range(dx0, dx0 + dw):
            edge = xx in (dx0, dx0 + dw - 1) or yy == dtop
            c.put(xx, yy, shade(OAK, 0.6) if edge else shade(OAK_LIGHT, 0.7 if (xx - dx0) % 6 else 0.6))
    for hy in (dtop + 5, H - 8):
        for xx in range(dx0 + 1, dx0 + 9):
            c.put(xx, hy, IRON)
    c.put(dx0 + dw - 5, dtop + 14, shade(IRON, 1.4))
    # the newel post at the foot and the handrail on posts along the open side
    def rail_y(x):
        return WALL_H + D - (x / run) * WALL_H - 22
    for k in (0, 3, 6):
        px = round(k * going + going / 2)
        foot = round(WALL_H - (k + 1) * rise + D)
        for yy in range(round(rail_y(px)), foot):
            c.put(px, yy, shade(OAK_LIGHT, 1.1 * dusk((k + 1) * rise)))
            c.put(px + 1, yy, shade(OAK, 0.8 * dusk((k + 1) * rise)))
    for yy in range(round(rail_y(0)) - 4, WALL_H + D - round(rise) - 1):
        for xx in range(0, 4):
            c.put(xx, yy, shade(OAK, (1.2, 1.0, 0.85, 0.6)[xx]))
    c.ellipse(2, rail_y(0) - 5, 3, 2.5, shade(OAK, 1.1))
    for xx in range(2, W):
        yy = round(rail_y(xx))
        if yy >= 0:
            dark = dusk((xx / run) * WALL_H)
            c.put(xx, yy - 1, shade(OAK_LIGHT, 1.25 * dark))
            c.put(xx, yy, shade(OAK_LIGHT, 1.0 * dark))
            c.put(xx, yy + 1, shade(OAK, 0.7 * dark))
    return outlined(c.surface)


def threshold(width):
    """The stone sill at the door, and the flags of the porch beyond."""
    r = rng('griffin-threshold', width)
    c = Canvas(width, T)
    for y in range(T):
        for x in range(width):
            col = shade(FLAG, 1.12) if y < 7 else shade(FLAG, 0.9)
            if y == 7 or (y > 7 and x % 16 == 0):
                col = FLAG_MORTAR
            c.put(x, y, speckle(shade(col, 1.12 if y == 0 else 1.0), r, 0.08, 0.05))
    return c.surface


def fire():
    """The fireplace's fire: flames over two logs and embers, drawn apart since it gives light.
    Returns (surface, foot): the logs' middle at the foot, in the surface's pixels."""
    r = rng('griffin-fire')
    W, H = 44, 36
    c = Canvas(W, H)
    base = H - 4
    for _ in range(40):                           # embers
        x, y = r.randint(6, W - 7), base + r.randint(-1, 3)
        c.put(x, y, r.choice(((230, 110, 40), (190, 60, 30), (250, 170, 70), (120, 40, 20))))
    for (x0, x1, y) in ((6, 36, base - 1), (10, 40, base - 4)):
        for x in range(x0, x1):
            burnt = abs(x - (x0 + x1) / 2) < 7
            c.put(x, y, (40, 34, 30) if burnt else (92, 64, 40))
            c.put(x, y + 1, (30, 26, 24) if burnt else (70, 48, 30))
            if burnt and r.random() < 0.4:
                c.put(x, y - 1, (230, 110, 40))
        c.put(x0, y, (176, 136, 90))
    for layer, (col, scale, off) in enumerate((((214, 84, 30), 1.0, 0), ((246, 160, 48), 0.72, 1), ((255, 232, 150), 0.42, 2))):
        for tongue, (tx, tall) in enumerate(((W / 2 - 6, 0.8), (W / 2 + 1, 1.0), (W / 2 + 8, 0.7))):
            height = 30 * scale * tall
            for y in range(round(base - 3 - height), base - 2):
                t = min(1.0, (base - 3 - y) / height)
                half = (1 - t) ** 0.8 * 6 * scale * (1 + 0.25 * math.sin(y * 0.9 + layer + tongue))
                lean = math.sin(t * 3.0 + tongue) * 2 * t
                for x in range(round(tx - half + lean), round(tx + half + lean) + 1):
                    c.put(x, y, col)
    for _ in range(5):
        c.put(round(W / 2) + r.randint(-10, 10), base - r.randint(26, 34), (255, 210, 120))
    return c.surface, (W // 2, base)
