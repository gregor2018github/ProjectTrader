"""The church's pieces, painted by code (docs/interior_church.md): for its look test (C0) and for the game,
through the catalog (catalog.CHURCH, paint_interiors.py) and build_room.py's stone style.

Pixel art at one art pixel to a world pixel (32 a tile), like the Farmhouse's and the Grey Griffin's
pieces, every draw seeded by a name so painting again gives the same picture. The walls come with a
second, see-through picture of their glass, which the look test draws after the light at the day's
brightness: the stained glass glows by day and goes dark at night.

The floors: limestone flags (`flag_tile`), the aisle's run of big slabs (`aisle`), dark ledger stones
(`ledger`), red tiles inlaid with yellow slip in the chancel (`inlaid_tile`), the altar's smooth step
(`predella`) and the steps' risers (`riser`). The walls: the east wall's face (`back_wall`: limewash
with red ochre lines, a painted hanging, the great east window, the reredos, Our Lady in her niche, a
faded St Christopher, the sedilia, piscina and aumbry, the sanctuary lamp) and the walls cut from above
(`wall_cut`, thick stone with window embrasures). The furniture: the altar with its frontal in the
church year's colour, choir stalls, the eagle lectern, the rood screen's painted lower part, the
pulpit, benches with poppyheads, the font, St Nicholas, the pricket stand and its votive candles, the alms
chest, the dole table, the tower's pier and oak screen, the low wall, the bell rope, ladder and bier.
"""

import math

import pygame

import griffin_pieces as gp
from paint_kit import T, Canvas, Noise, mix, outlined, rng, shade, speckle

LIME = (216, 206, 184)          # limewash
OCHRE_RED = (154, 66, 44)
OCHRE = (192, 142, 72)
ASHLAR = (170, 158, 130)        # the facade's sandstone, indoors
RUBBLE = (116, 106, 88)
LIMESTONE = (172, 164, 144)
FLAG_JOINT = (116, 108, 92)
AISLE = (184, 176, 156)
LEDGER = (58, 62, 70)
BRASS = (204, 164, 74)
GOLD = (228, 186, 72)
OAK = (92, 62, 40)
OAK_LIGHT = (128, 92, 60)
OAK_DARK = (60, 40, 26)
PEW_LIT = (184, 138, 88)          # the pews' and stalls' honey oak, polished by sleeves
PEW = (146, 104, 64)
PEW_MID = (118, 82, 50)
PEW_DARK = (84, 56, 34)
PEW_SHADOW = (56, 38, 24)
NEW_OAK = (176, 136, 92)
#: A poppyhead finial on a bench end, five pixels wide
POPPYHEAD = ("..#..", ".###.", "#.#.#", "#####", ".###.", "#.#.#", ".###.", "..#..", ".###.")
CLAY_RED = (164, 76, 48)
SLIP = (222, 180, 90)
GLAZE_BLACK = (46, 40, 38)
GLAZE_GREEN = (54, 76, 52)
TILE_JOINT = (122, 112, 96)
LINEN = (232, 226, 208)
FLESH = (232, 200, 166)
IRON = (52, 50, 50)
INK = (34, 24, 18)
LEAD = (32, 32, 38)

G_RED = (204, 42, 36)
G_BLUE = (42, 78, 182)
G_GREEN = (52, 150, 76)
G_GOLD = (240, 194, 62)
G_WHITE = (230, 230, 208)
G_PURPLE = (122, 56, 132)
G_RUBY = (150, 18, 22)

FRONTALS = {'green': (46, 98, 62), 'white': (226, 222, 204), 'lent': (198, 186, 158), 'purple': (92, 50, 108)}

WALL_H = 128                    # the east wall's face: 4 tiles, the tallest room yet
TOP_CAP = 12                    # the east wall's top, seen from above
SIDE = 28                       # the side walls' thickness from above: stone, nearly a tile
FRONT = 22                      # the west wall's

FLAG_SHEET = (4, 3)             # the flags repeat every 4 x 3 tiles: the floors tileset's 12 variants


# ---------------------------------------------------------------- floors

_sheet = None


def flag_sheet():
    """The limestone flags as one seamless sheet of FLAG_SHEET tiles: bigger and paler than the Griffin's,
    laid by the same wrapping Voronoi pattern (griffin_pieces.flag_sheet), so it meets itself on every side."""
    global _sheet
    if _sheet is not None:
        return _sheet
    SX, SY = FLAG_SHEET[0] * T, FLAG_SHEET[1] * T
    r = rng('church-flag-sheet')
    seeds = []
    tries = 0
    while tries < 8000 and len(seeds) < 84:
        tries += 1
        x, y = r.uniform(0, SX), r.uniform(0, SY)
        w = r.choice((0.0, 2.0, 4.0, 6.0))
        gap = 10 + w * 1.1
        if all(gp._wrap_d2(x, y, sx, sy, SX, SY) > gap + sw * 1.2 for sx, sy, sw, _ in seeds):
            seeds.append((x, y, w, r.uniform(0.92, 1.07)))
    c = Canvas(SX, SY)
    grain = Noise('church-flag-grain', 32, 4)      # seamless on 4 x 3 tiles
    for y in range(SY):
        for x in range(SX):
            best = second = 1e9
            bi = 0
            for i, (sx, sy, sw, _) in enumerate(seeds):
                dx = (x + 0.5 - sx + SX / 2) % SX - SX / 2
                dy = (y + 0.5 - sy + SY / 2) % SY - SY / 2
                d = 0.8 * max(abs(dx), abs(dy) * 1.1) + 0.2 * math.hypot(dx, dy * 1.1) - sw
                if d < best:
                    best, second, bi = d, best, i
                elif d < second:
                    second = d
            edge = (second - best) / 2
            sx, sy, _, tone = seeds[bi]
            if edge < 0.6:
                col = shade(FLAG_JOINT, 0.92 + 0.1 * grain.at(x * 3, y * 3))
            else:
                dx = (x + 0.5 - sx + SX / 2) % SX - SX / 2
                dy = (y + 0.5 - sy + SY / 2) % SY - SY / 2
                n = math.hypot(dx, dy) or 1.0
                k = tone * (0.95 + 0.1 * grain.at(x, y))
                if edge < 2.2:
                    k *= 1 + 0.08 * (-(dx + dy) / n) * (1 - (edge - 0.6) / 1.6)
                col = speckle(shade(LIMESTONE, k), r, 0.05, 0.03)
            c.put(x, y, col)
    _sheet = c.surface
    return _sheet


def flag_variant(i, j):
    """The variant of the flags' tile at (i, j): its place in the sheet, as build_room.py picks it."""
    return (j % FLAG_SHEET[1]) * FLAG_SHEET[0] + i % FLAG_SHEET[0]


def flag_tile(i, j, kind='flags'):
    """A tile of flags cut from the sheet by its place; the tower's are darker, with feathers and
    droppings from the pigeons above."""
    s = flag_sheet()
    tile = s.subsurface(((i % FLAG_SHEET[0]) * T, (j % FLAG_SHEET[1]) * T, T, T)).copy()
    if kind == 'tower':
        tile.fill((178, 172, 166), special_flags=pygame.BLEND_RGB_MULT)
        r = rng('tower-litter', i % FLAG_SHEET[0], j % FLAG_SHEET[1])
        c = Canvas(T, T)
        c.surface = tile
        for _ in range(r.randint(3, 7)):              # droppings: a white smear with a grey heart
            x, y = r.randint(1, T - 3), r.randint(1, T - 3)
            c.put(x, y, (220, 218, 210))
            c.put(x + 1, y, (200, 198, 190))
            if r.random() < 0.5:
                c.put(x, y + 1, (120, 118, 110))
        for _ in range(r.randint(0, 2)):              # a feather: a quill and its vane
            x, y = r.randint(3, T - 6), r.randint(3, T - 4)
            grey = r.choice(((150, 150, 158), (196, 196, 200), (110, 110, 120)))
            for k in range(5):
                c.put(x + k, y - k // 3, shade(grey, 1.1))
                c.put(x + k, y - k // 3 + 1, shade(grey, 0.8))
        tile = c.surface
    return tile


def aisle(width, length):
    """The aisle: one long run of big slabs in courses, worn pale and smooth down the middle."""
    r = rng('church-aisle', width, length)
    c = Canvas(width, length)
    grain = Noise('aisle-grain', 64, 8)
    y = 0
    while y < length:
        h = min(r.choice((28, 30, 32, 34, 36, 40)), length - y)
        splits = r.choice(([width], [width // 2, width - width // 2], [36, width - 36],
                           [width - 40, 40], [30, 36, width - 66]))
        x = 0
        for w in splits:
            tone = r.uniform(0.92, 1.05)
            for yy in range(y, y + h):
                for xx in range(x, x + w):
                    if yy == y or xx == x or xx == width - 1:
                        col = FLAG_JOINT
                    else:
                        wear = math.exp(-((xx + 0.5 - width / 2) / 22) ** 2)
                        k = tone * (0.95 + 0.1 * grain.at(xx, yy)) * (1 + 0.09 * wear)
                        if yy == y + 1 or xx == x + 1:
                            k *= 1.06
                        elif yy == y + h - 1 or xx == x + w - 1:
                            k *= 0.92
                        col = shade(AISLE, k)
                        if r.random() < 0.07 * (1 - wear):
                            col = shade(col, 0.9)
                    c.put(xx, yy, col)
            if r.random() < 0.2 and w > 20 and h > 20:   # a crack
                cx, cy = x + r.randint(4, w - 4), y + 2
                while cy < y + h - 1:
                    c.put(cx, cy, shade(FLAG_JOINT, 0.95))
                    cx += r.choice((-1, 0, 0, 1))
                    cy += 1
                    if r.random() < 0.08:
                        break
            x += w
        y += h
    return c.surface


def aisle_tile(i, j):
    """A tile of aisle slabs cut from a 4 x 3 piece of the run by its place: what the floor's tiles show
    under the whole run build_room.py lays over them (`aisle`)."""
    global _aisle_sheet
    if _aisle_sheet is None:
        _aisle_sheet = aisle(FLAG_SHEET[0] * T, FLAG_SHEET[1] * T)
    return _aisle_sheet.subsurface(((i % FLAG_SHEET[0]) * T, (j % FLAG_SHEET[1]) * T, T, T)).copy()


_aisle_sheet = None


def ledger(kind):
    """A ledger stone 30 x 58: dark Purbeck-like marble with pale shells in it, an inscription cut
    round its edge, and a brass figure (`brass`), a shield (`shield`) or a floriated cross (`cross`)."""
    W, H = 30, 58
    r = rng('ledger', kind)
    c = Canvas(W, H)
    grain = Noise('ledger-grain-' + kind, 64, 8)
    for y in range(H):
        for x in range(W):
            if x in (0, W - 1) or y in (0, H - 1):
                col = FLAG_JOINT
            else:
                k = 0.92 + 0.16 * grain.at(x * 2, y * 2)
                if x == 1 or y == 1:
                    k *= 1.18
                col = shade(LEDGER, k)
                if r.random() < 0.05:
                    col = shade((150, 146, 136), r.uniform(0.8, 1.0))     # a fossil shell
            c.put(x, y, col)
    cut = shade(LEDGER, 1.55)
    for y in range(3, H - 3):                     # the marginal inscription: a band of cut letters
        for x in range(3, W - 3):
            if 3 <= x <= 5 or W - 6 <= x <= W - 4 or 3 <= y <= 5 or H - 6 <= y <= H - 4:
                band = x <= 5 or x >= W - 6
                pos = y if band else x
                if (pos + (x + y) % 2) % 3 != 0 and r.random() < 0.6:
                    c.put(x, y, cut)
    cx = W // 2
    if kind == 'brass':
        rub = Noise('brass-rub', 64, 4)
        fig = [(cx, 10), (cx, 11)]                # the head
        for y in range(9, 49):
            if y < 13:
                half = 2 if y in (10, 11) else 1
            elif y < 16:
                half = 1
            else:
                half = 2 + (y - 16) * 5 // 32
            for x in range(cx - half, cx + half + 1):
                k = 0.85 + 0.35 * rub.at(x * 3, y * 3)
                edge = x in (cx - half, cx + half)
                col = shade(BRASS, k * (0.7 if edge else 1.0))
                if y == 20 and abs(x - cx) <= 1:
                    col = shade(BRASS, 1.3)            # the hands at prayer
                if y > 22 and (x - cx) % 3 == 0 and not edge:
                    col = shade(col, 0.8)              # the gown's folds, cut in
                c.put(x, y, col)
        for x in range(cx - 7, cx + 8):                # a scroll from his mouth
            c.put(x, 15 - abs(x - cx) // 4, shade(BRASS, 1.1))
        del fig
    elif kind == 'shield':
        for y in range(16, 40):
            half = 7 if y < 30 else max(0, 7 - (y - 30) * 7 // 10)
            for x in range(cx - half, cx + half + 1):
                edge = abs(x - cx) == half or y == 16
                c.put(x, y, cut if edge else shade(LEDGER, 0.95))
        for i in range(-6, 7):                         # a chevron and three salt cellars
            c.put(cx + i, 28 - (6 - abs(i)) // 2, cut)
        for (x, y) in ((cx - 4, 20), (cx + 4, 20), (cx, 34)):
            c.put(x, y, cut)
            c.put(x - 1, y + 1, cut)
            c.put(x + 1, y + 1, cut)
    else:
        for y in range(12, 48):                        # a floriated cross on steps
            c.put(cx, y, cut)
        for x in range(cx - 7, cx + 8):
            c.put(x, 22, cut)
        for (x, y) in ((cx, 11), (cx - 8, 22), (cx + 8, 22)):
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (-1, -1), (1, -1)):
                c.put(x + dx, y + dy, cut)
        for i, w in enumerate((3, 5, 7)):
            for x in range(cx - w, cx + w + 1):
                c.put(x, 47 + i * 2, cut)
    return c.surface


MOTIFS = {
    'fleur': ("....##....", "...####...", "...####...", "#...##...#", "##..##..##",
              "##########", ".########.", "....##....", "..######..", "...#..#..."),
    'rose': ("...####...", ".##....##.", ".#.####.#.", "#.##..##.#", "#.#.##.#.#",
             "#.#.##.#.#", "#.##..##.#", ".#.####.#.", ".##....##.", "...####..."),
    'cog': ("....#.....", "....##....", "....###...", "....####..", "....#.....",
            "#...#....#", "##########", ".########.", "..######..", "#.#.#.#.#."),
    'quatre': ("...#..#...", "..##..##..", ".#..##..#.", "#..#..#..#", "..#.##.#..",
               "..#.##.#..", "#..#..#..#", ".#..##..#.", "..##..##..", "...#..#..."),
    'griffin': (".##.......", "####...#..", ".###..##..", "..#####...", ".#######..",
                "#########.", "..######..", "..#.##.#..", ".#..#...#.", "##.##..##."),
}
MOTIF_ORDER = ('fleur', 'rose', 'griffin', 'quatre', 'cog')


def inlaid_tile(i, j, wear):
    """A tile of the chancel's floor, as the medieval pavements were laid: a panel of four red clay tiles
    inlaid with yellow slip, a ring round a motif across all four (a lion, a fleur-de-lis, a griffin, a
    rose, the harbour's cog), framed by a band of small plain tiles glazed yellow and dark green. Each
    tile is a whole panel, so any arrangement of them meets; the motif follows the tile's place in a
    4 x 3 sheet (`flag_variant`), as build_room.py lays the floor. `wear` 0 to 1 rubs the slip into the
    clay and dulls the glaze, where the priest walks."""
    variant = flag_variant(i, j)
    r = rng('inlaid', variant, round(wear * 4))
    motif = MOTIFS[MOTIF_ORDER[variant % len(MOTIF_ORDER)]]
    scuff = Noise('inlaid-scuff', 32, 4)
    c = Canvas(T, T)
    for y in range(T):
        for x in range(T):
            if x == 0 or y == 0:
                col = TILE_JOINT
            else:
                edge = min(x - 1, y - 1, T - 1 - x, T - 1 - y)
                if edge < 3:                                   # the band of small plain glazed tiles
                    along = x if (y - 1 < 3 or T - 1 - y < 3) else y
                    if edge == 2 and 3 < along < T - 3:
                        col = TILE_JOINT
                    elif (along // 4) % 2:
                        col = shade(GLAZE_GREEN, 1.15 if edge == 0 else 1.0)
                    else:
                        col = shade(SLIP, 0.9 if edge else 0.98)
                    if (x in (1, 2, 3) or x in (T - 3, T - 2, T - 1)) and (y in (1, 2, 3) or y in (T - 3, T - 2, T - 1)):
                        col = GLAZE_BLACK                      # the corner squares
                else:
                    col = shade(CLAY_RED, 0.96 + 0.08 * r.random())
                    d = math.hypot(x + 0.5 - 16, y + 0.5 - 16)
                    mx, my = x - 11, y - 11
                    slip = (8.1 <= d <= 9.6) or (0 <= mx < 10 and 0 <= my < 10 and motif[my][mx] == '#')
                    for cx, cy in ((3.5, 3.5), (28.5, 3.5), (3.5, 28.5), (28.5, 28.5)):
                        if 4.2 <= math.hypot(x + 0.5 - cx, y + 0.5 - cy) <= 5.4:
                            slip = True                        # quarter rings at the corners
                    if slip:
                        rub = wear * (0.4 + 0.6 * scuff.at(x * 2, y * 2))
                        col = mix(shade(SLIP, 0.98 + 0.06 * r.random()), CLAY_RED, rub)
                    if x == 16 or y == 16:
                        col = shade(col, 0.8)                  # the fine joints between the four
            if wear:
                col = mix(col, (156, 136, 114), wear * (0.12 + 0.18 * scuff.at(x, y)))
            c.put(x, y, speckle(col, r, 0.03 + 0.08 * wear, 0.02))
    return c.surface


RISER = 6                       # a step's front face, px
PREDELLA_STONE = (198, 190, 170)


def predella(w, h):
    """The altar's step: three big slabs of pale, polished stone."""
    r = rng('predella', w, h)
    c = Canvas(w, h)
    joints = (w // 3, 2 * w // 3)
    for y in range(h):
        for x in range(w):
            if x in joints or y == 0 or x in (0, w - 1):
                col = FLAG_JOINT
            else:
                sheen = 1 + 0.08 * math.exp(-((x % (w // 3) - w / 6) / 10) ** 2) * (1 - y / h)
                col = speckle(shade(PREDELLA_STONE, sheen), r, 0.03, 0.02)
            c.put(x, y, col)
    return c.surface


def riser(width, colour=LIMESTONE, height=6):
    """A step's front face seen from the south: a lit nosing, the face and the shadow at its foot."""
    r = rng('riser', width, height)
    c = Canvas(width, height)
    for y in range(height):
        k = 1.16 if y == 0 else (0.5 if y == height - 1 else 0.8 - 0.03 * y)
        for x in range(width):
            col = shade(colour, k)
            if 0 < y < height - 1 and x % 37 == 0:
                col = shade(colour, 0.65)
            c.put(x, y, speckle(col, r, 0.06, 0.03))
    return c.surface


def platform_edge(w, h):
    """The oak kerb round a pew platform: its frame from above and its face to the south."""
    r = rng('platform', w, h)
    c = Canvas(w, h + 3)
    for y in range(h + 3):
        for x in range(w):
            if y >= h:
                c.put(x, y, shade(OAK, 0.75 if y == h else 0.5))
            elif x < 3 or x >= w - 3 or y < 3 or y >= h - 3:
                k = 1.15 if (y == 0 or x == 0) else 0.95
                c.put(x, y, speckle(shade(OAK_LIGHT, k), r, 0.05, 0.02))
    return c.surface


# ---------------------------------------------------------------- figures

def figure(h, robe, mantle=None, halo=GOLD, head=FLESH, hat=None, beard=None, outline=LEAD, width=13):
    """A small standing saint for the glass, the screen's panels and the reredos: a halo, a head, a
    robe widening to the feet with a mantle over its left half and folds in its skirt."""
    c = Canvas(width, h)
    cx = width // 2
    if halo:
        for y in range(0, 7):
            for x in range(cx - 3, cx + 4):
                if math.hypot(x - cx, y - 3) < 3.5:
                    c.put(x, y, halo)
    for y in range(2, 6):
        for x in range(cx - 1, cx + 2):
            c.put(x, y, head)
    if hat:
        for x in range(cx - 1, cx + 2):
            c.put(x, 1, hat)
            c.put(x, 2, hat)
        c.put(cx, 0, hat)
    if beard:
        for x in range(cx - 1, cx + 2):
            c.put(x, 5, beard)
        c.put(cx, 6, beard)
    for y in range(6, h):
        t = (y - 6) / max(1, h - 7)
        half = 1.6 + 3.4 * t
        for x in range(width):
            dx = x - cx
            if abs(dx) <= half:
                col = robe
                if mantle and (dx < 0 or (y < 6 + (h - 7) * 0.4 and abs(dx) > 0.5)):
                    col = mantle
                if t > 0.35 and (x + y // 3) % 3 == 0:
                    col = shade(col, 0.82)
                c.put(x, y, col)
    hy = 6 + round((h - 7) * 0.32)
    c.put(cx + 1, hy, head)
    return outlined(c.surface, outline)


# ---------------------------------------------------------------- the east wall

def _arch_half(y, spring, hw, k):
    """Half the width at height y of a flattened pointed (four-centred) arch springing at `spring`."""
    if y >= spring:
        return hw
    dy = (spring - y) * k
    v = 4 * hw * hw - dy * dy
    return math.sqrt(v) - hw if v > 0 else -1.0


#: The east wall's features as the look test lays them out: (name, x, y, width, height) in the wall's pixels.
#: build_room.py takes them from a room's `Wall_Deco` objects of these names instead.
LOOK_TEST_FEATURES = (
    ('christopher', 6, 12, 0, 0), ('consecration', 124, 48, 0, 0), ('consecration', 386, 26, 0, 0),
    ('lady', 92, 0, 0, 0), ('east_window', 146, 4, 124, 86), ('reredos', 148, 94, 120, 30),
    ('sedilia', 290, 0, 0, 0), ('piscina', 368, 0, 0, 0), ('aumbry', 394, 0, 0, 0), ('lamp', 287, 51, 0, 0),
)
FEATURES = ('christopher', 'consecration', 'lady', 'east_window', 'reredos', 'sedilia', 'piscina', 'aumbry', 'lamp')


def back_wall(width=13 * T, height=WALL_H, features=LOOK_TEST_FEATURES, veiled=False):
    """The east wall's face, `height` high: limewash with red ochre lines painted as masonry, a painted
    hanging along its foot over a stone plinth, and its `features` (name, x, y, w, h) in its pixels:
    `christopher` (the faded painting's top-left), `consecration` (a cross's middle), `lady` (her niche's
    middle), `east_window` (its opening as a rectangle, the sill its bottom), `reredos` (a rectangle),
    `sedilia`, `piscina`, `aumbry` (their left edges; drawn for a wall of WALL_H) and `lamp` (the
    sanctuary lamp's flame; its bracket and chain above it). Returns (wall, glass, parts): the glass is
    see-through but for the window's panes; parts holds the east window's rect, the lamps' flames and
    the reredos's rect, in the wall's pixels."""
    r = rng('church-wall')
    c = Canvas(width, height)
    g = Canvas(width, height)
    noise = Noise('church-plaster', 128, 8)
    damp = Noise('church-damp', 256, 12)
    dado, plinth = height - 32, height - 8
    for y in range(height):
        for x in range(width):
            k = (0.95 + 0.07 * noise.at(x, y)) * (1 - 0.22 * (1 - y / height) ** 2.2)
            k *= 1 - 0.07 * max(0.0, damp.at(x, y * 0.3) - 0.55) * 4 * (y / height)
            col = shade(LIME, k)
            if 14 <= y < dado and (y % 14 == 0 or x % 28 == (0 if (y // 14) % 2 else 14)):
                fade = 0.42 * (0.6 + 0.4 * noise.at(x * 2 + 40, y * 2))
                col = mix(col, OCHRE_RED, fade)           # painted masonry lines
            elif dado <= y < plinth:                       # a painted hanging along the foot
                hem = dado + 1 + 2 * abs(math.sin(x * math.pi / 10))
                if y >= hem:
                    fold = (x // 5) % 2
                    paint = shade(OCHRE if fold else OCHRE_RED, 0.92 + 0.08 * ((x % 5) / 4))
                    if y >= plinth - 3:
                        paint = shade(OCHRE_RED, 0.7)
                    col = mix(col, paint, 0.62)
                elif y >= hem - 1:
                    col = mix(col, OCHRE_RED, 0.7)
            elif y >= plinth:                              # the stone plinth
                course = (x + (0 if y < plinth + 4 else 17)) % 34
                col = shade(ASHLAR, 1.1 if y == plinth else (0.78 if course == 0 or y == plinth + 4 else 0.92))
            c.put(x, y, speckle(col, r, 0.03, 0.02))
    parts = {'windows': [], 'lamps': [], 'reredos': []}
    for name, x, y, w, h in features:
        if name == 'christopher':
            _st_christopher(c, x, y)
        elif name == 'consecration':
            _consecration(c, x, y)
        elif name == 'lady':
            niche = _lady_niche(c, r, x)
            parts.setdefault('statues', []).append(niche.inflate(-8, -4).move(0, 4))
        elif name == 'east_window':
            parts['windows'].append(_east_window(c, g, r, x + w // 2, y, y + h, w // 2))
        elif name == 'reredos':
            parts['reredos'].append(_reredos(c, r, x, y, w, h))
        elif name == 'sedilia':
            _sedilia(c, r, x)
        elif name == 'piscina':
            _piscina(c, r, x)
        elif name == 'aumbry':
            _aumbry(c, r, x)
        elif name == 'lamp':
            parts['lamps'].append(_lamp_bracket(c, x - 6, y - 29))
    if veiled:                                            # Lent: the statue and the reredos under linen
        for rect in parts.get('statues', []) + parts['reredos']:
            _veil_rect(c, rect)
    if parts['windows']:
        parts['window'] = parts['windows'][0]
    if parts['lamps']:
        parts['lamp'] = parts['lamps'][0]
    return c.surface, g.surface, parts


VEIL = (204, 194, 168)            # the Lenten array: unbleached linen
VEIL_CROSS = (150, 40, 34)


def _veil_rect(c, rect):
    """A Lenten veil of unbleached linen hung over `rect`: falling in folds from a cord along its top,
    hemmed, a red cross in its middle."""
    x0, y0, w, h = rect
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            fold = (x - x0) % 5
            k = (1.08, 1.0, 0.94, 0.88, 0.96)[fold] * (0.97 + 0.04 * ((y - y0) % 7 == 0))
            if y == y0:
                k = 0.7                                      # the cord
            elif y >= y0 + h - 2:
                k = 0.82                                     # the hem
            c.put(x, y, shade(VEIL, k))
    cx, cy = x0 + w // 2, y0 + h // 2
    arm = max(2, min(w, h) // 5)
    for d in range(-arm, arm + 1):
        for t in (0, 1):
            c.put(cx + d, cy + t, VEIL_CROSS)
            c.put(cx + t, cy + d, VEIL_CROSS)


def veiled_statue(raw, pedestal_y, widest=10):
    """A statue (its picture before the outline) veiled for Lent: everything over its pedestal's top
    (`pedestal_y`) draped in linen, narrow at the head and falling wider to `widest` px either side of
    its middle, a red cross on it; outlined."""
    w, h = raw.get_size()
    c = Canvas(w, h)
    c.surface.blit(raw, (0, 0))
    top = next(y for y in range(h) if any(raw.get_at((x, y)).a for x in range(w)))
    cx = w // 2
    for y in range(0, pedestal_y):
        for x in range(w):
            c.put(x, y, (0, 0, 0), 0)
        if y < top:
            continue
        t = min(1.0, (y - top) / max(1, (pedestal_y - top) * 0.45))
        half = round(2 + (widest - 2) * t)
        for x in range(cx - half, cx + half + 1):
            fold = (x - cx + half) % 4
            k = (1.1, 1.0, 0.92, 0.86)[fold] if x < cx + half else 0.76
            if y == pedestal_y - 1:
                k *= 0.85                                  # its hem on the pedestal
            c.put(x, y, shade(VEIL, k))
    mid = top + (pedestal_y - top) * 2 // 5
    for d in range(-3, 4):
        c.put(cx + d, mid, VEIL_CROSS)
        c.put(cx, mid + d, VEIL_CROSS)
    return outlined(c.surface)


def _consecration(c, cx, cy):
    """A consecration cross: a red cross patee in a ring, painted on the plaster."""
    for y in range(cy - 6, cy + 7):
        for x in range(cx - 6, cx + 7):
            d = math.hypot(x - cx, y - cy)
            ax, ay = abs(x - cx), abs(y - cy)
            if 4.6 < d < 5.8 or (d < 4.4 and (ax <= max(0, ay - 1) // 2 or ay <= max(0, ax - 1) // 2)):
                c.put(x, y, mix(c.get(x, y), OCHRE_RED, 0.8))


def _st_christopher(c, x0, y0):
    """A faded wall painting of St Christopher carrying the Child over the water, flaked in patches."""
    flake = Noise('christopher-flake', 64, 6)
    paint = Canvas(60, 96)
    W = (100, 140, 132)
    for x in range(0, 56):                                     # the water
        for k in (0, 5, 10):
            y = 82 + k + round(1.5 * math.sin(x * 0.5 + k))
            paint.put(x, y, W)
    for y in range(30, 86):                                    # the robe
        t = (y - 30) / 56
        half = 13 + 5 * t
        for x in range(round(28 - half), round(28 + half) + 1):
            edge = x in (round(28 - half), round(28 + half))
            paint.put(x, y, OCHRE_RED if edge else mix(OCHRE_RED, LIME, 0.45))
    for y in range(14, 32):
        for x in range(18, 40):
            d = math.hypot(x - 28, y - 22)
            if 6.5 < d < 8:
                paint.put(x, y, OCHRE)                         # his halo
            elif d < 5.5:
                paint.put(x, y, (214, 176, 140))
    for y in range(4, 20):
        for x in range(10, 26):
            d = math.hypot(x - 17, y - 12)
            if 3.8 < d < 5:
                paint.put(x, y, OCHRE)                         # the Child's
            elif d < 3:
                paint.put(x, y, (220, 186, 150))
    for y in range(6, 90):                                     # his staff, a tree in leaf
        x = 47 + y // 30
        paint.put(x, y, (110, 80, 54))
        paint.put(x + 1, y, (90, 64, 42))
    for i in range(14):
        paint.put(44 + (i * 7) % 9, 4 + (i * 5) % 8, (96, 120, 70))
    for y in range(34, 40):                                    # his arm to the staff
        for x in range(36, 47):
            if abs(y - (34 + (x - 36) // 3)) < 2:
                paint.put(x, y, OCHRE_RED)
    for y in range(96):
        for x in range(60):
            p = paint.get(x, y)
            if not p or not p.a:
                continue
            f = flake.at(x, y)
            if f > 0.64:
                continue                                       # flaked off: bare plaster
            a = 0.55 * (1 - max(0.0, f - 0.5) * 3)
            col = mix(c.get(x0 + x, y0 + y), p[:3], a)
            if f > 0.6:
                col = shade(col, 0.86)                         # the flake's edge
            c.put(x0 + x, y0 + y, col)


def _lady_niche(c, r, cx):
    """Our Lady, a painted statue, in a niche with a cusped head, on a corbel."""
    top, spring, bottom = 20, 34, 86
    hw = 18
    k = math.sqrt(3) * hw / (spring - top)
    for y in range(top - 3, bottom):
        for x in range(cx - hw - 4, cx + hw + 5):
            d = abs(x - cx)
            outer = _arch_half(y, spring, hw + 3, k)
            inner = _arch_half(y, spring, hw, k)
            if d <= inner:
                star = (x * 7 + y * 13) % 29 == 0
                col = (196, 160, 70) if star else shade((44, 56, 102), 0.85 + 0.2 * (y - top) / (bottom - top))
                c.put(x, y, col)
            elif d <= outer:
                c.put(x, y, shade(ASHLAR, 1.1 if x < cx else 0.8))
    for y in range(bottom, bottom + 10):                       # the corbel
        half = hw + 2 - (y - bottom) * 2
        for x in range(cx - half, cx + half + 1):
            c.put(x, y, shade(ASHLAR, 1.12 if y == bottom else 0.9 - 0.02 * (y - bottom)))
    statue = figure(46, (224, 218, 204), mantle=(54, 84, 166), hat=GOLD, outline=INK, width=15)
    sx, sy = cx - statue.get_width() // 2, bottom - statue.get_height()
    c.surface.blit(statue, (sx, sy))
    for (x, y) in ((sx + 4, sy + 16), (sx + 5, sy + 16), (sx + 4, sy + 17), (sx + 5, sy + 15)):
        c.put(x, y, FLESH)                                     # the Child on her arm
    return pygame.Rect(cx - hw, top, 2 * hw, bottom - top)


def _east_window(c, g, r, cx, top, sill, hw):
    """The great east window: a Perpendicular window of three lights under panel tracery, its sill at
    `sill`. The stone goes on the wall, the glass on `g`: saints under canopies on diapered grounds of
    red and blue, white and gold glass in the tracery, iron saddle bars across."""
    spring = top + 28
    k = math.sqrt(3) * hw / (spring - top)
    left, right = cx - hw + 4, cx + hw - 4
    mull = (cx - 20, cx + 18)                                  # the two mullions, 2 px each... 4 wide
    lights = [(left, cx - 20), (cx - 16, cx + 18), (cx + 22, right)]
    grounds = (G_RED, G_BLUE, G_RED)
    head_y = spring + 3
    for y in range(top - 8, sill + 4):
        for x in range(cx - hw - 12, cx + hw + 13):
            d = abs(x - cx)
            hood_o, hood_i = _arch_half(y, spring, hw + 10, k), _arch_half(y, spring, hw + 8, k)
            splay = _arch_half(y, spring, hw + 6, k)
            inner = _arch_half(y, spring, hw, k)
            if y > sill:
                if d <= hw + 6:
                    c.put(x, y, shade(ASHLAR, 1.15 if y == sill + 1 else 0.85))   # the sill
                continue
            if d <= inner:
                c.put(x, y, shade(ASHLAR, 0.98))
            elif d <= splay:
                c.put(x, y, shade(ASHLAR, 1.14 if x < cx else 0.8))
            elif hood_i < d <= hood_o and y < spring + 10:
                c.put(x, y, shade(ASHLAR, 0.75))                                  # the hood mould
    for sx in (cx - hw - 11, cx + hw + 8):                                       # its label stops
        for y in range(spring + 9, spring + 13):
            for x in range(sx, sx + 4):
                c.put(x, y, shade(ASHLAR, 0.8))

    def glass_at(x, y):
        inner = _arch_half(y, spring, hw - 4, k)
        if inner < 0 or abs(x - cx) > inner or y >= sill - 1:
            return False
        if y < spring + 1:                                     # the tracery's panels
            if any(m <= x < m + 4 for m in mull) or x in (cx - 39, cx - 38, cx + 37, cx + 38, cx - 1, cx):
                return False
            return not (top + 14 <= y <= top + 15)             # the transom
        for (a, b) in lights:
            if a <= x < b:
                lc, lw = (a + b) / 2, (b - a) / 2
                return y >= head_y + 8 * (abs(x + 0.5 - lc) / lw) ** 1.4
        return False

    for y in range(top, sill):
        for x in range(cx - hw, cx + hw + 1):
            if not glass_at(x, y):
                continue
            c.put(x, y, LEAD)
            if y < spring + 1:
                col = G_WHITE if ((x + y) // 4) % 3 else G_GOLD
                if (x + y) % 5 == 0 or (x - y) % 5 == 0:
                    col = LEAD
                elif y < top + 14 and (x // 6 + y // 6) % 2 == 0:
                    col = mix(col, G_GOLD, 0.5)
            else:
                li = next(i for i, (a, b) in enumerate(lights) if a <= x < b)
                col = shade(grounds[li], 0.9 + 0.2 * ((x * 3 + y * 7) % 5) / 4)
                if (x + y) % 6 == 0 or (x - y) % 6 == 0:
                    col = LEAD
            if (y - spring) % 11 == 0 and y > spring:
                col = IRON                                     # a saddle bar
            g.put(x, y, col)
    figures = ((G_GREEN, G_GOLD, None), (G_WHITE, G_RED, None), (G_PURPLE, G_BLUE, (190, 170, 150)))
    for (a, b), (robe, mantle, beard) in zip(lights, figures):
        lc = (a + b) // 2
        for y in range(head_y + 1, head_y + 12):               # the canopy over the saint
            for x in range(a + 1, b - 1):
                if glass_at(x, y):
                    col = G_WHITE
                    if (x - lc) % 6 == 0:
                        col = G_GOLD
                    if y == head_y + 11 or abs(y - head_y - 11 + abs(x - lc) // 3) == 0:
                        col = LEAD
                    g.put(x, y, col)
        f = figure(sill - head_y - 22, robe, mantle, halo=G_GOLD, beard=beard, outline=LEAD, width=15)
        fx0, fy0 = lc - f.get_width() // 2, head_y + 12
        for y in range(f.get_height()):                        # the saint, kept to his light's glass
            for x in range(f.get_width()):
                p = f.get_at((x, y))
                if p.a and glass_at(fx0 + x, fy0 + y):
                    g.put(fx0 + x, fy0 + y, p[:3])
        for y in range(sill - 8, sill - 2):                    # the inscription's band
            for x in range(a + 1, b - 1):
                if glass_at(x, y):
                    g.put(x, y, LEAD if (y in (sill - 8, sill - 3) or (x % 3 == 0 and y in (sill - 6, sill - 5)))
                          else G_WHITE)
    return pygame.Rect(cx - hw, top, 2 * hw, sill - top)


def _reredos(c, r, x0, y0, w, h):
    """A painted and gilt triptych behind the altar: the Crucifixion between two saints."""
    gilt = Noise('reredos-gilt', 32, 8)
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            frame = x - x0 < 3 or x0 + w - x <= 3 or y - y0 < 3 or y0 + h - y <= 3
            post = abs(x - (x0 + w // 3)) <= 1 or abs(x - (x0 + 2 * w // 3)) <= 1
            if frame or post:
                col = shade(GOLD, 1.2 if (y - y0 < 1 or x - x0 < 1) else 0.75)
            else:
                col = shade((200, 158, 68), 0.9 + 0.22 * gilt.at(x * 2, y * 2))   # the gold ground
            c.put(x, y, col)
    third = w // 3
    mid = x0 + w // 2
    for y in range(y0 + 6, y0 + h - 4):                       # the cross and the Christ on it
        c.put(mid, y, (70, 50, 36))
    for x in range(mid - 8, mid + 9):
        c.put(x, y0 + 11, (70, 50, 36))
    for y in range(y0 + 10, y0 + 22):
        c.put(mid, y, FLESH)
    for x in range(mid - 6, mid + 7):
        c.put(x, y0 + 12, FLESH)
    for side, robe, mantle in ((-1, (230, 226, 210), (52, 82, 166)), (1, (190, 60, 48), (60, 120, 70))):
        f = figure(18, robe, mantle, outline=INK, width=11)
        c.surface.blit(f, (mid + side * 13 - f.get_width() // 2, y0 + h - 4 - f.get_height()))
    for i, (robe, mantle) in enumerate((((190, 60, 48), (230, 226, 210)), ((60, 90, 160), (200, 160, 70)))):
        px = x0 + third // 2 + i * 2 * third
        f = figure(24, robe, mantle, outline=INK, width=13)
        c.surface.blit(f, (px - f.get_width() // 2, y0 + h - 4 - f.get_height()))
    return pygame.Rect(x0, y0, w, h)


def _sedilia(c, r, x0):
    """Three stepped stone seats for the priests under cusped arches, with a battlemented cornice."""
    seats = (106, 103, 100)
    for y in range(50, 58):                                    # the cornice and its battlements
        for x in range(x0, x0 + 76):
            if y < 53 and (x - x0) % 8 >= 4:
                continue
            c.put(x, y, shade(ASHLAR, 1.12 if y in (50, 53) else 0.9))
    for b, sy in enumerate(seats):
        bx0 = x0 + 2 + b * 25
        bx1 = bx0 + 22
        lc = (bx0 + bx1) / 2
        for y in range(58, 120):
            for x in range(bx0, bx1):
                apex = 62 + 7 * (abs(x + 0.5 - lc) / 11) ** 1.3
                if y < apex:
                    c.put(x, y, shade(ASHLAR, 0.95))
                elif y < sy:
                    c.put(x, y, shade(ASHLAR, 0.5 + 0.18 * (y - apex) / (sy - apex)))   # the recess
                elif y < sy + 3:
                    c.put(x, y, shade(ASHLAR, 1.18 if y == sy else 1.0))                # the seat
                else:
                    c.put(x, y, shade(ASHLAR, 0.82 if (y - sy) % 8 else 0.7))
        for x in (bx0 - 2, bx0 - 1, bx1, bx1 + 1):            # the shafts between
            for y in range(58, 120):
                c.put(x, y, shade(ASHLAR, 1.12 if x in (bx0 - 2, bx1) else 0.86))


def _piscina(c, r, x0):
    """The piscina: a niche with a basin and its drain, and a shelf for the cruets."""
    cx = x0 + 11
    for y in range(72, 104):
        for x in range(x0, x0 + 22):
            apex = 74 + 6 * (abs(x + 0.5 - cx) / 11) ** 1.3
            if x in (x0, x0 + 21) or y < apex + 2 and y >= apex:
                c.put(x, y, shade(ASHLAR, 1.1 if x == x0 else 0.8))
            elif y >= apex + 2:
                c.put(x, y, shade(ASHLAR, 0.52 + 0.12 * (y - 72) / 32))
    for x in range(x0 + 2, x0 + 20):
        c.put(x, 86, OAK_LIGHT)
        c.put(x, 87, OAK_DARK)
    for y in range(82, 86):
        c.put(cx + 4, y, (200, 210, 214))
        c.put(cx + 5, y, (170, 182, 190))
    for y in range(96, 104):
        half = 9 - max(0, y - 99) * 2
        for x in range(cx - half, cx + half + 1):
            c.put(x, y, shade(ASHLAR, 1.15 if y == 96 else 0.95))
    c.put(cx, 98, INK)
    c.put(cx + 1, 98, INK)


def _aumbry(c, r, x0):
    """The aumbry: a small iron-strapped oak door in the wall, with its lock."""
    for y in range(38, 66):
        for x in range(x0, x0 + 20):
            if x - x0 < 2 or x0 + 20 - x <= 2 or y - 38 < 2 or 66 - y <= 2:
                c.put(x, y, shade(ASHLAR, 1.12 if (x - x0 < 1 or y - 38 < 1) else 0.75))
            else:
                k = 0.9 + 0.12 * ((x * 5 + (y // 7)) % 4) / 3
                col = shade(OAK, k)
                if y in (44, 59):
                    col = IRON
                c.put(x, y, col)
    for y in range(50, 54):
        for x in range(x0 + 13, x0 + 16):
            c.put(x, y, (70, 66, 60) if y > 50 else (110, 104, 96))


def _lamp_bracket(c, x, y):
    """The sanctuary lamp's iron bracket, its chain and the red glass lamp (drawn dark here; the look
    test lays its lit flame over it)."""
    for i in range(7):
        c.put(x + i, y - (1 if 2 <= i <= 4 else 0), IRON)
    c.put(x, y + 1, IRON)
    c.put(x, y + 2, IRON)
    lx = x + 6
    for yy in range(y, y + 26):
        if yy % 2 == 0:
            c.put(lx, yy, (90, 84, 70))
    for yy in range(y + 26, y + 33):
        half = 3 if yy < y + 30 else 2
        for xx in range(lx - half, lx + half + 1):
            col = BRASS if yy in (y + 26, y + 27) else (110, 24, 24)
            c.put(xx, yy, col)
    c.put(lx, y + 33, BRASS)
    c.put(lx, y + 34, BRASS)
    return (lx, y + 29)


# ---------------------------------------------------------------- walls cut from above

def wall_cut(length, thick, along, inner, windows=(), seed=''):
    """A stone wall seen cut from above, as the room's walls are drawn: the plaster skin on the inner
    side, a face of ashlar blocks each side and a rubble core between, `along` 'h' or 'v', `inner` the
    side facing the room ('top', 'bottom', 'left', 'right'). Each window (pos, glass width, glass
    colours) is a splayed embrasure: the sill seen from above, its reveals, and a strip of glass at the
    outer face. Returns (wall, glass)."""
    r = rng('church-cut', length, thick, along, inner, seed)
    w, h = (length, thick) if along == 'h' else (thick, length)
    c = Canvas(w, h)
    g = Canvas(w, h)
    face = max(3, thick // 4)
    joints = []
    for _ in range(2):
        js, pos = set(), r.randint(3, 18)
        while pos < length:
            js.add(pos)
            pos += r.randint(14, 30)
        joints.append(js)
    core = Noise('church-core-' + seed + along, 64, 8)

    def at(a, d):
        if along == 'h':
            return (a, d) if inner == 'top' else (a, h - 1 - d)
        return (w - 1 - d, a) if inner == 'right' else (d, a)

    for a in range(length):
        for d in range(thick):
            if d < 2:
                col = shade(LIME, 1.04 if d == 0 else 0.86)
            elif d < 2 + face:
                col = FLAG_JOINT if a in joints[0] else shade(ASHLAR, 1.05 - 0.03 * (d - 2))
            elif d >= thick - face:
                col = FLAG_JOINT if a in joints[1] else shade(ASHLAR, 0.9)
                if d == thick - 1:
                    col = shade(col, 0.6)
            else:
                n = core.at(a * 1.6, d * 1.6)
                col = shade(RUBBLE, 0.82 + 0.3 * n)
                if abs(n - 0.5) < 0.04:
                    col = shade(FLAG_JOINT, 0.8)
            x, y = at(a, d)
            c.put(x, y, speckle(col, r, 0.05, 0.03))
    for pos, ow, palette in windows:
        depth = thick - 4
        for a in range(int(pos - ow / 2 - 10), int(pos + ow / 2 + 11)):
            for d in range(thick):
                off = a + 0.5 - pos
                if d < depth:
                    half = ow / 2 + 9 * (1 - d / depth)
                    if abs(off) < half:
                        k = 0.98 - 0.25 * d / depth
                        if half - abs(off) < 1.5:
                            k = 0.66 if off < 0 else 1.02     # the reveals: the north one in shade
                        x, y = at(a, d)
                        c.put(x, y, shade(ASHLAR, k))
                elif d < thick - 1 and abs(off) < ow / 2:
                    x, y = at(a, d)
                    c.put(x, y, LEAD)
                    i = int(off + ow / 2)
                    g.put(x, y, LEAD if i % 4 == 0 else palette[(i // 4) % len(palette)])
    return c.surface, g.surface


# ---------------------------------------------------------------- furniture

def altar(frontal='green'):
    """The high altar, 92 wide: a white linen cloth hanging over its front, the frontal in the church
    year's colour with a gold orphrey and fringe, two brass candlesticks, a crucifix and the missal on
    its cushion. Returns (surface, candle tops) in the surface's pixels (outline included)."""
    W, top_d, face_h, head = 92, 14, 24, 20
    r = rng('altar', frontal)
    c = Canvas(W, head + top_d + face_h)
    cloth = FRONTALS[frontal]
    y_top, y_face = head, head + top_d
    for y in range(y_top, y_face):
        for x in range(W):
            k = 1.06 if y == y_top else (0.96 + 0.05 * ((x // 9) % 2))
            c.put(x, y, speckle(shade(LINEN, k), r, 0.02, 0.01))
    for y in range(y_face, y_face + face_h):
        for x in range(W):
            yy = y - y_face
            if yy < 4:                                   # the linen's fall and the superfrontal
                col = shade(LINEN, 0.9) if yy < 2 else shade(GOLD, 0.8 if (x // 3) % 2 else 1.05)
            elif yy >= face_h - 2:
                col = shade(GOLD, 1.0 if x % 2 else 0.7)  # the fringe
            elif abs(x - W // 2) <= 6:                   # the orphrey with a cross on it
                col = shade(GOLD, 0.95)
                if abs(x - W // 2) <= 1 or yy == 9 and abs(x - W // 2) <= 4:
                    col = shade((170, 40, 34), 1.0)
                elif abs(x - W // 2) == 6:
                    col = shade(GOLD, 0.7)
            else:
                col = cloth
                if (x + yy) % 8 == 0 or (x - yy) % 8 == 0:
                    col = shade(cloth, 1.15)              # the damask's lattice
                if x < 2:
                    col = shade(col, 1.1)
                elif x >= W - 2:
                    col = shade(col, 0.75)
            c.put(x, y, col)
    candles = []
    for sx in (9, W - 10):                                # the candlesticks
        for y in range(y_top + 6, y_top + 9):
            for x in range(sx - 2, sx + 3):
                c.put(x, y, shade(BRASS, 1.1 if y == y_top + 6 else 0.85))
        for y in range(y_top - 6, y_top + 6):
            c.put(sx, y, shade(BRASS, 0.9))
            if y in (y_top - 2, y_top + 2):
                c.put(sx - 1, y, BRASS)
                c.put(sx + 1, y, BRASS)
        for x in range(sx - 2, sx + 3):
            c.put(x, y_top - 7, BRASS)
        for y in range(y_top - 16, y_top - 7):
            c.put(sx, y, (238, 232, 212))
            c.put(sx + 1, y, (206, 198, 178))
        candles.append((sx + 1 + 1, y_top - 17 + 1))
    cx = W // 2                                           # the crucifix
    for y in range(y_top + 5, y_top + 8):
        for x in range(cx - 3, cx + 4):
            c.put(x, y, shade(GOLD, 0.9))
    for y in range(y_top - 14, y_top + 5):
        c.put(cx, y, GOLD)
    for x in range(cx - 4, cx + 5):
        c.put(x, y_top - 10, GOLD)
    c.put(cx, y_top - 9, FLESH)
    c.put(cx, y_top - 8, FLESH)
    for y in range(y_top + 3, y_top + 8):                 # the missal on its cushion
        for x in range(cx + 12, cx + 24):
            c.put(x, y, (150, 40, 40) if y > y_top + 5 else (236, 228, 200))
    for x in range(cx + 12, cx + 24):
        c.put(x, y_top + 3, (120, 30, 30))
    c.put(cx + 18, y_top + 4, (120, 30, 30))
    return outlined(c.surface), candles


def choir_stall(length, facing='right'):
    """A run of choir stalls along the north-south axis, seen as the view sees it: the high back's top along
    the wall side with its cresting, the seats with arm rests between them, the kneeling space, the book desk
    with books open on it, and the carved end boards to the south with poppyheads. `facing` 'right' for
    the stalls on the left (north) side."""
    r = rng('stall', length)
    lift = STALL_LIFT
    W = STALL_W
    c = Canvas(W, length + lift)
    back, seat, desk = (0, 6), (6, 21), (25, W)
    zb, zs, zd = lift, 15, 24                                   # how high each stands

    def top(span, z, colour, lit_left=True):
        x0, x1 = span
        for yf in range(length):
            for x in range(x0, x1):
                k = 1.14 if (x == x0 and lit_left) else (0.8 if x == x1 - 1 else 1.0)
                k *= 0.96 + 0.06 * ((x * 5 + yf // 6) % 3) / 2
                c.put(x, lift + yf - z, speckle(shade(colour, k), r, 0.03, 0.02))

    def end_face(span, z, poppy_at=None):
        x0, x1 = span
        for z_ in range(z):
            for x in range(x0, x1):
                y = lift + length - 1 - z_
                edge = x in (x0, x1 - 1) or z_ in (0, z - 1)
                k = 1.08 if x == x0 else (0.8 if x == x1 - 1 else 0.95)
                col = shade(PEW_MID, k)
                if z_ == z - 1:
                    col = PEW_LIT                                  # its top edge catching the light
                elif z_ == z - 2:
                    col = PEW_DARK
                elif not edge and (x - x0) in (2, x1 - x0 - 3) and 3 < z_ < z - 3:
                    col = PEW_DARK                                 # the end's moulded margin
                elif not edge and 3 < z_ < z - 3 and (x - x0) in range(3, x1 - x0 - 3) and (z_ - 4) % 7 == 0:
                    col = shade(PEW_MID, 0.85)                     # its carved tracery, roughly
                c.put(x, y, col)
        if poppy_at is not None:
            base = lift + length - 1 - z
            for j, row in enumerate(POPPYHEAD):
                for i, ch in enumerate(row):
                    if ch == '#':
                        c.put(poppy_at - 2 + i, base - len(POPPYHEAD) + 1 + j,
                              PEW_LIT if i < 2 else (PEW if i == 2 else PEW_MID))
                    elif 0 < i < 4 and j < len(POPPYHEAD) - 1:
                        c.put(poppy_at - 2 + i, base - len(POPPYHEAD) + 1 + j, PEW_SHADOW)

    top(back, zb, PEW_DARK)                                        # the back's top
    for yf in range(0, length, 4):                                 # its cresting
        c.put(1 + (yf // 4) % 2 * 2, lift + yf - zb, PEW_LIT)
    top(seat, zs, PEW_LIT)                                         # the seats
    n = max(1, round(length / 22))
    for k in range(1, n):                                          # the arm rests between them
        ay = round(k * length / n)
        for yf in range(ay - 2, ay + 1):
            for x in range(seat[0], seat[1]):
                c.put(x, lift + yf - zs - 6, PEW_LIT if yf == ay - 2 else PEW_MID)
        for z_ in range(zs, zs + 6):
            for x in range(seat[0], seat[1]):
                c.put(x, lift + ay - z_, shade(PEW_MID, 0.9))
    top(desk, zd, PEW)                                             # the book desk
    for i in range(2):                                             # books lying open on it
        by = 10 + i * (length // 2) + r.randint(-2, 4)
        for yf in range(by, by + 12):
            for x in range(desk[0] + 3, desk[1] - 3):
                mid = (desk[0] + desk[1]) // 2
                col = (238, 230, 204) if x != mid else (184, 172, 150)
                if yf in (by, by + 11) or x in (desk[0] + 3, desk[1] - 4):
                    col = (128, 34, 30)
                elif (yf - by) % 2 == 0 and x not in (mid - 1, mid, mid + 1) and r.random() < 0.6:
                    col = (150, 140, 126)                          # lines of text and chant
                c.put(x, lift + yf - zd, col)
    end_face(back, zb)
    end_face(seat, zs + 9, poppy_at=seat[0] + 9)
    end_face(desk, zd, poppy_at=(desk[0] + desk[1]) // 2)
    s = outlined(c.surface)
    return pygame.transform.flip(s, True, False) if facing == 'left' else s


def lectern():
    """The brass eagle lectern: lion feet, a knopped column, a globe, and the eagle with its wings
    spread under the open Bible."""
    c = Canvas(26, 54)
    cx = 13
    for x in (cx - 7, cx, cx + 7):                              # the lions
        for (dx, dy) in ((0, 0), (1, 0), (-1, 0), (0, -1), (1, -1)):
            c.put(x + dx, 53 + dy, shade(BRASS, 0.8))
    for y in range(46, 52):
        half = 9 - (51 - y)
        for x in range(cx - half, cx + half + 1):
            c.put(x, y, shade(BRASS, 1.2 if x < cx - half + 2 else (0.75 if x > cx + half - 2 else 1.0)))
    for y in range(18, 46):
        half = 2 if y not in (24, 25, 34, 35) else 3
        for x in range(cx - half, cx + half + 1):
            c.put(x, y, shade(BRASS, 1.3 if x == cx - 1 else (0.7 if x == cx + half else 1.0)))
    for y in range(12, 19):
        for x in range(cx - 4, cx + 5):
            if math.hypot(x - cx, y - 15) < 3.6:
                c.put(x, y, shade(BRASS, 1.3 if x < cx and y < 15 else 0.9))
    for y in range(4, 13):                                      # the wings and the book on them
        spread = 2 + (12 - y)
        for x in range(cx - spread, cx + spread + 1):
            c.put(x, y, shade(BRASS, 0.85 + 0.25 * ((x + y) % 3 == 0)))
    for y in range(3, 8):
        for x in range(cx - 8, cx + 9):
            col = (238, 230, 204) if x != cx else (190, 180, 160)
            if y == 3 or y == 7:
                col = (150, 40, 36)
            c.put(x, y, col)
    for (dx, dy) in ((0, 12), (0, 13), (1, 13)):               # the head, looking out under the book
        c.put(cx + dx, dy + 1, shade(BRASS, 1.2))
    return outlined(c.surface)


def rood_screen(width, post_at=None):
    """The rood screen's lower part, as long as `width`: painted saints in panels under gilt tracery
    heads, between oak muntins, a moulded rail with gilt cresting, and a taller post with a finial at
    the gate (`post_at` 'left' or 'right')."""
    r = rng('screen', width, post_at)
    H, lift = 40, 10
    c = Canvas(width, H + lift)
    n = max(1, (width - 6) // 30)
    pw = (width - 6 - (n - 1) * 3) / n
    grounds = ((150, 50, 40), (50, 92, 58))
    robes = (((230, 226, 210), (190, 60, 48)), ((52, 82, 160), (228, 186, 72)),
             ((180, 56, 46), (52, 82, 160)), ((60, 120, 70), (230, 226, 210)))
    for y in range(lift, H + lift):
        for x in range(width):
            yy = y - lift
            if yy < 3:
                col = shade(OAK_LIGHT, 1.15 if yy == 0 else 0.95)      # the rail's top
            elif yy < 7:
                col = shade(OAK, 0.85 + 0.1 * (yy % 2))
            elif yy >= H - 4:
                col = shade(OAK_DARK, 1.0 if yy < H - 1 else 0.7)      # the sill
            else:
                i = int((x - 3) // (pw + 3)) if x >= 3 else -1
                within = 0 <= i < n and (x - 3) - i * (pw + 3) < pw
                if not within:
                    col = shade(OAK, 1.05 if (x - 3 - i * (pw + 3)) == pw else 0.85)
                else:
                    col = shade(grounds[i % 2], 0.95)
                    if (x * 3 + yy * 5) % 11 == 0:
                        col = GOLD                                 # stencilled stars
                    lx = (x - 3) - i * (pw + 3)
                    arch = 7 + 6 * (abs(lx + 0.5 - pw / 2) / (pw / 2)) ** 1.4
                    if yy < arch:
                        col = shade(GOLD, 0.85 if (lx + yy) % 3 else 1.1)  # the gilt tracery
            c.put(x, y, col)
    for i in range(n):                                          # the saints
        robe, mantle = robes[(i + (1 if post_at == 'left' else 0)) % len(robes)]
        f = figure(22, robe, mantle, outline=INK, width=11)
        px = round(3 + i * (pw + 3) + pw / 2)
        c.surface.blit(f, (px - f.get_width() // 2, lift + H - 5 - f.get_height()))
    for x in range(0, width, 4):                                # the cresting
        c.put(x, lift - 1, GOLD)
        c.put(x + 1, lift - 2, GOLD)
        c.put(x + 1, lift - 1, shade(GOLD, 0.8))
    if post_at:
        px = 0 if post_at == 'left' else width - 5
        for y in range(2, H + lift):
            for x in range(px, px + 5):
                c.put(x, y, shade(OAK, 1.15 if x == px else (0.7 if x == px + 4 else 0.95)))
        for (dx, dy) in ((2, 0), (1, 1), (2, 1), (3, 1), (2, -1)):
            c.put(px + dx, 1 + dy, GOLD)
    return outlined(c.surface)


def pulpit():
    """A wineglass pulpit of oak: an octagonal drum with linenfold panels on a stem, the book cushion
    on its rail, and its little stair on the east side."""
    r = rng('pulpit')
    c = Canvas(52, 66)
    cx = 17
    for y in range(58, 66):                                     # the foot
        half = 7
        for x in range(cx - half, cx + half + 1):
            c.put(x, y, shade(OAK, 1.1 if y == 58 else 0.85))
    for y in range(36, 58):                                     # the stem
        half = 4 + (58 - y) // 6
        for x in range(cx - half, cx + half + 1):
            c.put(x, y, shade(OAK, 1.15 if x < cx - half + 2 else (0.75 if x > cx + half - 2 else 0.95)))
    for y in range(14, 38):                                     # the drum, three facets seen
        for x in range(cx - 15, cx + 16):
            dx = x - cx
            facet = -1 if dx < -7 else (1 if dx > 7 else 0)
            k = (1.08, 0.98, 0.78)[facet + 1]
            col = shade(OAK_LIGHT, k)
            lx = (dx + 15) - (0 if facet < 0 else (8 if facet == 0 else 23))
            if y in (14, 15, 36, 37) or (facet != 0 and lx in (0,)) or abs(dx) in (7, 8):
                col = shade(OAK, k * 0.95)
            elif 18 <= y <= 33 and (x % 3 == 0):
                col = shade(col, 0.8 if y not in (18, 33) else 1.1)          # the linenfold
            c.put(x, y, col)
    for y in range(8, 14):                                      # the rail and the dark inside
        for x in range(cx - 15, cx + 16):
            inside = 10 <= y <= 12 and cx - 13 <= x <= cx + 13
            c.put(x, y, shade(OAK_DARK, 0.6) if inside else shade(OAK_LIGHT, 1.12 if y == 8 else 0.9))
    for y in range(4, 10):                                      # the cushion and the book on the rail
        for x in range(cx - 5, cx + 6):
            c.put(x, y, (150, 40, 40) if y > 6 else (236, 228, 200))
    for i in range(5):                                          # the stair rising to it from the east
        sx = cx + 16 + i * 4
        sy = 38 + i * 5
        for y in range(sy, 66):
            for x in range(sx, sx + 4):
                c.put(x, y, shade(OAK, 1.15 if y == sy else 0.8))
    for i in range(23):                                         # its handrail
        c.put(cx + 15 + i, 31 + round(i * 1.1), OAK_DARK)
    return outlined(c.surface)


def pew(length, variant='plain'):
    """A bench, seen from behind as the view sees it (they face the altar): the seat's back edge over the
    capping rail, the back's rear panelled in linenfold between stiles, a bottom rail, and an end board at
    each end seen edge on, its poppyhead finial standing over the back. `variant` 'initials' has letters
    and a merchant's mark scratched into a panel, 'mended' a panel of newer, paler oak."""
    r = rng('pew', length, variant)
    H = 42
    c = Canvas(length, H)
    rail, panel_top, panel_bottom = 13, 17, H - 6
    stiles = [5 + i * ((length - 10) // 5) for i in range(6)]
    stiles[-1] = length - 8
    for x in range(5, length - 5):
        c.put(x, 11, shade(PEW_MID, 0.9))                          # the seat behind, its edge over the rail
        c.put(x, 12, shade(PEW_MID, 0.75))
        c.put(x, rail, PEW_LIT)                                    # the capping rail
        c.put(x, rail + 1, speckle(PEW, r, 0.05, 0.03))
        c.put(x, rail + 2, PEW_MID)
        c.put(x, rail + 3, PEW_DARK)
        for y in range(panel_top, panel_bottom):
            c.put(x, y, PEW_MID)
        c.put(x, panel_bottom, PEW_LIT)                            # the bottom rail
        c.put(x, panel_bottom + 1, speckle(PEW, r, 0.05, 0.03))
        c.put(x, panel_bottom + 2, PEW_MID)
        c.put(x, panel_bottom + 3, PEW_DARK)
        c.put(x, H - 2, PEW_SHADOW)
    mended = 2 if variant == 'mended' else -1
    for i, (a, b) in enumerate(zip(stiles, stiles[1:])):
        for y in range(panel_top, panel_bottom):                   # the stile at a's side
            for k, col in enumerate((PEW_LIT, PEW, PEW_MID)):
                c.put(a + k, y, col)
        x0, x1 = a + 3, b                                          # the sunk panel between
        new = i == mended
        for y in range(panel_top, panel_bottom):
            for x in range(x0, x1):
                if y == panel_top or x == x0:
                    col = PEW_DARK                                 # its sunk edges in shade
                elif y == panel_bottom - 1 or x == x1 - 1:
                    col = PEW_LIT if not new else shade(NEW_OAK, 1.15)
                elif new:
                    col = speckle(shade(NEW_OAK, 1.0 - 0.06 * ((x + y) % 5 == 0)), r, 0.04, 0.02)
                else:
                    fold = (x - x0 - 1) % 4                        # the linenfold: rounded folds, curled ends
                    col = (PEW_LIT, PEW, PEW_MID, PEW_DARK)[fold]
                    if y in (panel_top + 1, panel_bottom - 2) and fold in (0, 3):
                        col = PEW
                    col = speckle(col, r, 0.03, 0.02)
                c.put(x, y, col)
        if new:
            for (nx, ny) in ((x0 + 2, panel_top + 2), (x1 - 3, panel_top + 2), (x0 + 2, panel_bottom - 3),
                             (x1 - 3, panel_bottom - 3)):
                c.put(nx, ny, IRON)                                # its nails
    for y in range(panel_top, panel_bottom):                       # the last stile
        for k, col in enumerate((PEW_LIT, PEW, PEW_MID)):
            c.put(stiles[-1] + k, y, col)
    if variant == 'initials':
        x0 = stiles[1] + 6
        marks = ("#..#.#.#", "#..#.#.#", "#..#.#.#", "#..##.##", "#..#...#")
        for j, row in enumerate(marks):
            for i, ch in enumerate(row):
                if ch == '#':
                    c.put(x0 + i, panel_top + 4 + j, (196, 160, 116))
        for i in range(5):                                         # and a merchant's mark: a cross on a hook
            c.put(x0 + 12, panel_top + 3 + i, (196, 160, 116))
        c.put(x0 + 11, panel_top + 4, (196, 160, 116))
        c.put(x0 + 13, panel_top + 4, (196, 160, 116))
        c.put(x0 + 13, panel_top + 8, (196, 160, 116))
    for x0 in (0, length - 5):                                     # the ends, edge on, and their poppyheads
        for y in range(9, H - 1):
            for k, col in enumerate((PEW_LIT, PEW, PEW, PEW_MID, PEW_DARK)):
                c.put(x0 + k, y, col)
        c.put(x0 + 1, H - 1, PEW_SHADOW)
        c.put(x0 + 2, H - 1, PEW_SHADOW)
        for j, row in enumerate(POPPYHEAD):
            for i, ch in enumerate(row):
                if ch == '#':
                    c.put(x0 + i, j, PEW_LIT if i < 2 else (PEW if i == 2 else PEW_MID))
    return outlined(c.surface)


def font():
    """The octagonal stone font on two steps: quatrefoils cut on its bowl, the water seen in it from above,
    and its pointed oak cover with crockets lifted over it on the chain that runs up out of sight."""
    r = rng('font')
    W = 42
    c = Canvas(W, 96)
    cx = W // 2
    for y in range(88, 96):                                      # the lower step
        for x in range(0, W):
            c.put(x, y, speckle(shade(ASHLAR, 1.15 if y == 88 else (0.7 if y == 95 else 0.86)), r, 0.05, 0.03))
    for y in range(81, 88):                                      # the upper step
        for x in range(5, W - 5):
            c.put(x, y, speckle(shade(ASHLAR, 1.15 if y == 81 else (0.72 if y == 87 else 0.9)), r, 0.05, 0.03))
    for y in range(68, 81):                                      # the stem
        for x in range(cx - 5, cx + 6):
            c.put(x, y, shade(ASHLAR, 1.12 if x < cx - 3 else (0.72 if x > cx + 3 else 0.95)))
    for y in range(52, 68):                                      # the bowl's three facets seen
        half = 16 - max(0, y - 63)
        for x in range(cx - half, cx + half + 1):
            dx = x - cx
            k = 1.1 if dx < -6 else (0.74 if dx > 6 else 0.97)
            col = shade(ASHLAR, k)
            if abs(dx) in (6, 7):
                col = shade(ASHLAR, 0.78)
            fx = 0 if abs(dx) <= 6 else (-11 if dx < 0 else 11)
            d = math.hypot(dx - fx, y - 59)
            if 2.6 < d < 4.0 and abs(dx - fx) < 5:
                col = shade(col, 0.7)                             # the quatrefoils
            c.put(x, y, speckle(col, r, 0.04, 0.02))
    for y in range(42, 53):                                      # the bowl from above: its rim, the water in it
        for x in range(cx - 16, cx + 17):
            ex, ey = (x + 0.5 - cx) / 16.5, (y + 0.5 - 47.5) / 5.6
            corner = abs(ex) + abs(ey) * 0.55
            if corner > 1.18 or abs(ex) > 1 or abs(ey) > 1:
                continue
            inner = abs((x + 0.5 - cx) / 12.5) + abs((y + 0.5 - 47.5) / 3.4) * 0.5
            if inner < 1.0:
                col = mix((48, 60, 70), (96, 112, 120), max(0.0, 0.6 - (y - 44) * 0.12))
                if (x - cx, y) in ((-5, 46), (-4, 46), (-3, 45)):
                    col = (186, 200, 204)                         # a glint on the water
            else:
                col = shade(ASHLAR, 1.18 if y < 47.5 else 0.96)
            c.put(x, y, col)
    for y in range(16, 37):                                      # the cover, lifted over the rim
        half = round(14 * (y - 13) / 23)
        for x in range(cx - half, cx + half + 1):
            k = 1.12 if x < cx - 2 else (0.74 if x > cx + 3 else 0.95)
            col = shade(OAK_LIGHT, k)
            if y >= 34:
                col = shade(OAK, k * 0.9)                         # its rim
            elif (y % 5 == 0) and abs(x - cx) >= half - 1:
                col = GOLD                                        # gilt crockets
            c.put(x, y, col)
    for y in range(10, 16):
        c.put(cx, y, GOLD)
    c.put(cx - 1, 12, GOLD)
    c.put(cx + 1, 12, GOLD)
    for y in range(0, 10):                                       # the chain, lost in the dark above
        if y % 2:
            c.put(cx, y, (90, 86, 80), min(255, 60 + y * 20))
    return outlined(c.surface)


NICHOLAS_PEDESTAL = 48          # the row of St Nicholas's picture (before its outline) his pedestal starts at


def st_nicholas(veiled=False):
    """St Nicholas, patron of merchants and sailors, a painted statue on a stone pedestal: mitre, red
    cope with gold orphreys, crozier, a hand raised to bless, three gold balls at his feet and a ship.
    `veiled`: under linen for Lent."""
    raw = _st_nicholas_raw()
    return veiled_statue(raw, NICHOLAS_PEDESTAL) if veiled else outlined(raw)


def _st_nicholas_raw():
    c = Canvas(30, 76)
    cx = 15
    for y in range(48, 76):                                       # the pedestal
        half = 11 if (y < 51 or y > 71) else 9
        for x in range(cx - half, cx + half + 1):
            k = 1.15 if y in (48, 72) else (1.08 if x < cx - half + 2 else (0.8 if x > cx + half - 2 else 0.95))
            c.put(x, y, shade(ASHLAR, k))
    for y in range(56, 66):                                       # a shield carved on it
        half = 4 if y < 61 else 4 - (y - 61)
        for x in range(cx - half, cx + half + 1):
            c.put(x, y, shade(ASHLAR, 0.8 if abs(x - cx) == half else 1.0))
    f = figure(42, (232, 228, 214), (176, 40, 34), halo=None, hat=(236, 232, 220), beard=(232, 232, 226),
               outline=INK, width=19)
    c.surface.blit(f, (cx - f.get_width() // 2, 48 - f.get_height()))
    for y in range(7, 46):                                        # the cope's gold edges
        for side in (-1, 1):
            x = cx + side * (1 + (y - 7) // 10)
            if c.get(x, y) and c.get(x, y).a and y > 12:
                c.put(x, y, GOLD)
    for y in range(0, 4):
        c.put(cx, y, GOLD)                                        # the mitre's band
    for y in range(2, 48):                                        # the crozier
        c.put(cx - 9, y, GOLD)
    for (dx, dy) in ((-8, 1), (-7, 2), (-7, 3), (-8, 4)):
        c.put(cx + dx, dy, GOLD)
    c.put(cx + 7, 18, FLESH)
    c.put(cx + 7, 17, FLESH)
    for x in (cx - 5, cx - 2, cx + 1):                            # three gold balls at his feet
        c.put(x, 47, GOLD)
        c.put(x + 1, 47, shade(GOLD, 0.75))
    for x in range(cx + 4, cx + 11):                              # and a little ship
        c.put(x, 47, (110, 70, 40))
    for y in range(41, 47):
        c.put(cx + 7, y, (90, 60, 40))
        if y < 46:
            c.put(cx + 8, y, (236, 232, 216))
    return c.surface


VOTIVE_PLACES = 7              # candles on the pricket stand
STALL_LIFT = 36                # how far a choir stall's back rises over its footprint, px
STALL_W = 44                   # a choir stall's width across, px (before its outline)


def pricket_places(n=VOTIVE_PLACES):
    """Where each candle of the pricket stand stands, in its picture's pixels (outline included): the
    spike's top; a candle `h` tall rises over it in its two columns, its flame at (x + 1, y - h)."""
    return [(4 + i * 5 + 1, 16) for i in range(n)]


def votive_candle(height, lit):
    """A votive candle `height` px tall, as stood on a pricket's spike: wax, a drip, and while it burns
    its wick dark at the top. Drawn by the game over the stand (models/interior/votives.py)."""
    s = pygame.Surface((2, height + 1), pygame.SRCALPHA)
    for y in range(height):
        s.set_at((0, y), (236, 230, 208))
        s.set_at((1, y), (204, 196, 176))
    s.set_at((0, height), (230, 224, 204))                   # dripped wax on the tray
    s.set_at((1, height - 1), (226, 220, 200))
    if lit:
        s.set_at((1, 0), (70, 60, 50))
    return s


def pricket(states):
    """The iron pricket stand for votive candles, one spike for each of `states` ('lit', 'stub' or
    'empty'): a long tray with a rim and a drip pan under it on a twisted post, a tripod foot, and a little
    box for the candles' pennies hung on the post. Returns (surface, flame spots) in the surface's pixels
    (outline included; the game draws the candles itself, at `pricket_places`)."""
    n = len(states)
    W = 6 + n * 5
    H = 44
    c = Canvas(W, H)
    cx = W // 2
    for x in range(W):                                            # the tray, its rim and the drip pan
        c.put(x, 16, shade(IRON, 1.9))
        c.put(x, 17, shade(IRON, 1.3))
        c.put(x, 18, IRON)
    for x in range(2, W - 2):
        c.put(x, 19, shade(IRON, 0.8))
        c.put(x, 20, shade((214, 206, 186), 0.75) if x % 3 else shade(IRON, 0.7))   # old wax in the pan
    for x in (0, W - 1):
        c.put(x, 15, shade(IRON, 1.5))                            # the rim's ends turned up
    for y in range(21, H - 4):                                    # the twisted post
        c.put(cx - 1, y, shade(IRON, 1.5 if (y // 2) % 2 else 1.0))
        c.put(cx, y, shade(IRON, 1.0 if (y // 2) % 2 else 1.5))
    for i in range(7):                                            # the tripod foot
        for dx in (-1, 1):
            c.put(cx + dx * (1 + i), H - 5 + i // 2, IRON)
            c.put(cx + dx * (1 + i), H - 4 + i // 2, shade(IRON, 0.7))
        c.put(cx, H - 5 + i // 3, IRON)
    for y in range(27, 33):                                       # the penny box on the post
        for x in range(cx + 1, cx + 7):
            col = shade(OAK, 1.1 if y == 27 else (0.75 if x == cx + 6 else 0.95))
            if y == 28 and cx + 2 <= x <= cx + 5:
                col = (30, 24, 20)                                # its slot
            c.put(x, y, col)
    flames = []
    for i, state in enumerate(states):
        x = 4 + i * 5
        c.put(x, 15, shade(IRON, 1.4))
        c.put(x, 14, IRON)
        if state == 'empty':
            continue
        h = 9 if state == 'lit' else 3
        for y in range(15 - h, 15):
            c.put(x, y, (236, 230, 208))
            c.put(x + 1, y, (204, 196, 176))
        c.put(x, 15, (230, 224, 204))                            # dripped wax
        if state == 'lit':
            flames.append((x + 1 + 1, 15 - h + 1))
    return outlined(c.surface), flames


def alms_chest():
    """The alms chest: oak, bound with iron straps, three padlocks and a slot for coins in its lid."""
    r = rng('alms')
    c = Canvas(30, 24)
    for y in range(24):
        for x in range(30):
            if y < 8:
                col = shade(OAK_LIGHT, 1.15 if y == 0 else 1.0)
            else:
                col = shade(OAK, 0.95 if y < 22 else 0.7)
            if x in (3, 4, 14, 15, 25, 26):
                col = shade(IRON, 1.3 if y < 8 else 1.0)
            if y in (12, 19):
                col = IRON
            c.put(x, y, speckle(col, r, 0.04, 0.02))
    for x in range(10, 20):
        c.put(x, 4, (24, 20, 18))                                 # the slot
    for lx in (6, 15, 24):
        for y in range(9, 13):
            for x in range(lx - 1, lx + 2):
                c.put(x, y, (120, 112, 100) if y > 9 else (80, 76, 70))
    return outlined(c.surface)


def dole_table():
    """The dole table: a plain board on trestles with loaves for the poor and a basket."""
    r = rng('dole')
    c = Canvas(46, 30)
    for y in range(10, 16):
        for x in range(46):
            c.put(x, y, speckle(shade(OAK_LIGHT if y < 14 else OAK, 1.15 if y == 10 else 1.0), r, 0.04, 0.02))
    for lx in (4, 39):
        for y in range(16, 30):
            for x in range(lx, lx + 3):
                c.put(x, y, shade(OAK, 0.8 if x > lx else 0.95))
    for (bx, by) in ((6, 6), (16, 5), (26, 7)):                   # the loaves
        for y in range(by, by + 6):
            for x in range(bx, bx + 9):
                if ((x - bx - 4) / 4.6) ** 2 + ((y - by - 3) / 3.2) ** 2 <= 1:
                    k = 1.2 if y < by + 2 else (0.8 if y > by + 4 else 1.0)
                    col = shade((176, 120, 64), k)
                    if y == by + 2 and (x - bx) in (3, 6):
                        col = (220, 190, 140)
                    c.put(x, y, col)
    for y in range(3, 11):                                        # the basket
        for x in range(36, 45):
            if y > 4:
                c.put(x, y, shade((176, 140, 80), 0.85 + 0.25 * ((x + y) % 2)))
    for x in range(37, 44):
        c.put(x, 2 + abs(x - 40) // 2, (140, 108, 60))
    return outlined(c.surface)


def pier(height=120):
    """A round pier of the tower arch: a moulded base on its plinth and the shaft rising into the dark
    above (fading out, as the ladder and the bell rope do), turned to the light on its left."""
    r = rng('pier', height)
    W, shaft = 28, 20
    c = Canvas(W, height)
    cx = W / 2
    for y in range(height):
        a = min(255, round(255 * (y / 60) ** 1.3)) if y < 60 else 255
        if y >= height - 5:
            half, k_top = W / 2, (1.15 if y == height - 5 else 0.9)       # the square plinth
        elif y >= height - 10:
            half, k_top = shaft / 2 + 2 + (y - (height - 10)) * 0.4, 1.0    # the base's roll moulding
        else:
            half, k_top = shaft / 2, None
        for x in range(W):
            dx = (x + 0.5 - cx) / half
            if abs(dx) > 1:
                continue
            k = 0.62 + 0.5 * math.cos((dx + 0.45) * math.pi / 2.3)             # lit from the left
            if k_top:
                k *= k_top
            col = shade(ASHLAR, k)
            if y < height - 10 and (y - 2) % 16 == 0:
                col = shade(col, 0.82)                                       # its drums' joints
            c.put(x, y, speckle(col, r, 0.05, 0.03), a)
    return outlined(c.surface)


def tower_screen(length):
    """The tower's screen of oak, shutting the ringers' corner off from the nave: a boarded dado, a
    rail, and an open arcade of slender shafts under a moulded top rail, seen from the south."""
    r = rng('tower-screen', length)
    H = 34
    c = Canvas(length, H)
    for x in range(length):
        c.put(x, 0, PEW_LIT)
        c.put(x, 1, PEW)
        c.put(x, 2, PEW_DARK)
        for y in range(16, 19):
            c.put(x, y, (PEW_LIT, PEW, PEW_DARK)[y - 16])
        for y in range(19, H):
            col = (PEW, PEW_MID, PEW_MID, PEW_DARK)[x % 4] if y < H - 2 else PEW_SHADOW
            c.put(x, y, speckle(col, r, 0.04, 0.02))
    for x in range(0, length, 9):                                  # the arcade's shafts
        for y in range(3, 16):
            c.put(x, y, PEW_LIT)
            c.put(x + 1, y, PEW_MID)
        for i in range(1, 4):                                       # their little arches
            if x + 1 + i < length:
                c.put(x + 1 + i, 3 + (i - 1) // 2 + 1, PEW)
            if x + 8 - i >= 0:
                c.put(x + 8 - i, 3 + (i - 1) // 2 + 1, PEW)
    for y in range(0, H):                                          # the posts at its ends
        for x0 in (0, length - 4):
            for k, col in enumerate((PEW_LIT, PEW, PEW_MID, PEW_DARK)):
                c.put(x0 + k, y, col)
    return outlined(c.surface)


def low_wall(length):
    """The tower's inner wall, cut low: its top from above and a face of ashlar to the south."""
    top, _ = wall_cut(length, 8, 'h', 'bottom', seed='tower')
    c = Canvas(length, 18)
    c.surface.blit(top, (0, 0))
    r = rng('low-wall', length)
    for y in range(8, 18):
        for x in range(length):
            col = FLAG_JOINT if (y == 13 or (x + (0 if y < 13 else 9)) % 21 == 0) else shade(ASHLAR, 0.86)
            c.put(x, y, speckle(col, r, 0.05, 0.03))
    return outlined(c.surface)


def bell_rope():
    """The bell rope, coming down out of the dark, with its striped woollen sally and the tail looped up
    on a peg."""
    c = Canvas(12, 110)
    for y in range(110):
        a = min(255, round(255 * y / 40))
        if y < 92:
            c.put(5, y, (150, 124, 84), a)
            c.put(6, y, (110, 88, 58), a)
    for y in range(58, 80):                                       # the sally
        stripe = ((196, 40, 40), (236, 230, 210), (50, 70, 150))[(y // 3) % 3]
        for x in range(3, 9):
            c.put(x, y, shade(stripe, 1.1 if x == 3 else (0.75 if x == 8 else 1.0)))
    for i in range(20):                                           # the tail's loop
        t = i / 19 * math.pi
        x = round(6 + 4 * math.sin(t))
        y = round(92 - 8 * (1 - math.cos(t)) / 2 + i * 0.2)
        c.put(x, y, (130, 106, 72))
    return c.surface


def ladder(height=96):
    """The ladder up into the tower, its top lost in the dark."""
    c = Canvas(18, height)
    for y in range(height):
        a = min(255, round(255 * y / 36))
        for x, col in ((2, OAK_LIGHT), (3, OAK), (14, OAK_LIGHT), (15, OAK)):
            c.put(x, y, col, a)
        if y % 10 == 4:
            for x in range(4, 14):
                c.put(x, y, OAK_LIGHT, a)
                c.put(x, y + 1, OAK_DARK, a)
    return c.surface


def bier():
    """The parish bier, set down by the wall: two poles with handles and a frame on four short legs."""
    c = Canvas(66, 16)
    for y in range(0, 9):
        for x in range(66):
            pole = y in (0, 1, 7, 8)
            inner = 8 <= x < 58
            if pole or (inner and (x - 8) % 10 in (0, 1)):
                c.put(x, y, shade(OAK, 1.12 if y in (0, 7) else 0.85))
    for lx in (10, 54):
        for y in range(9, 16):
            c.put(lx, y, OAK)
            c.put(lx + 1, y, OAK_DARK)
    return outlined(c.surface)


def candle_flame():
    s = pygame.Surface((3, 5), pygame.SRCALPHA)
    for (x, y, col) in ((1, 0, (255, 220, 140)), (1, 1, (255, 200, 90)), (0, 2, (240, 150, 50)),
                        (1, 2, (255, 240, 180)), (2, 2, (240, 150, 50)), (1, 3, (250, 180, 70))):
        s.set_at((x, y), col)
    return s


def lamp_lit():
    """The sanctuary lamp's red glass with its flame, drawn after the light: it never goes out."""
    s = pygame.Surface((7, 8), pygame.SRCALPHA)
    for y in range(8):
        half = 3 if y < 5 else 2
        for x in range(3 - half, 4 + half):
            s.set_at((x, y), (236, 70, 52) if y > 1 else BRASS)
    s.set_at((3, 3), (255, 210, 140))
    s.set_at((3, 2), (255, 180, 100))
    return s
