"""C0 of docs/interior_church.md: still pictures of the church inside, to judge the look.

Lays out the painted pieces (church_pieces.py) as the church's 13 x 17 floor tiles by the plan in the
doc: the sanctuary with the altar on its step under the great east window, the choir with its stalls
and the eagle lectern, the rood screen on the chancel step with the pulpit beside it, six rows of
benches each side of the aisle with its ledger stones, and the west end with the tower's base and its
bell rope, the alms chest, the dole table, the font and St Nicholas with his candles. Lit in the
morning, at noon or at night: the stained glass drawn after the light at the day's brightness, the
south windows' coloured light lying on the floor where the sun puts it, with its shafts and dust, and
by night the red sanctuary lamp, the altar's candles and the votives.

The room is taller than the view, so each picture is framed as the game would frame it, the camera
following the player (`chancel`: the player at the sanctuary step; `west`: by the door), plus an
`overview` of the whole room at a smaller zoom.

    python build_tools/Interior_Painter/church_look_test.py                  # every picture
    python build_tools/Interior_Painter/church_look_test.py --moment night --frontal lent

Writes PNGs into build_tools/output/interiors/look_test/.
"""

import argparse
import math
import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)

import church_pieces as cp
import griffin_pieces as gp
from look_test import _add_glow, _ambient_occlusion, _room_shading, player_frame
from paint_kit import T, Noise, rng

FRAME = (1800, 950)
FLOOR_W, FLOOR_D = 13, 17
SIDE, TOP_CAP, FRONT, WALL_H = cp.SIDE, cp.TOP_CAP, cp.FRONT, cp.WALL_H
X0, FY0 = SIDE, TOP_CAP + WALL_H
FY1 = FY0 + FLOOR_D * T
ROOM_W = 2 * SIDE + FLOOR_W * T
ROOM_H = FY1 + FRONT + T
DOOR = (168, 80)                     # the door's gap in the west wall: its left edge (floor px) and width
X_IN = X0 + FLOOR_W * T              # the south wall's inner face

# the side windows: (wall, world y of the middle, glass width, glass colours)
WINDOWS = [
    ('right', FY0 + 3 * T + 16, 20, (cp.G_RED, cp.G_GOLD, cp.G_BLUE, cp.G_WHITE)),
    ('right', FY0 + 8 * T + 32, 22, (cp.G_BLUE, cp.G_RED, cp.G_GOLD, cp.G_GREEN)),
    ('right', FY0 + 12 * T + 32, 22, (cp.G_GREEN, cp.G_GOLD, cp.G_RED, cp.G_WHITE)),
    ('left', FY0 + 8 * T + 32, 14, ((176, 196, 170), (150, 176, 150))),
    ('left', FY0 + 12 * T + 32, 14, ((176, 196, 170), (150, 176, 150))),
]

# how the sun stands: the light's slope across the floor (down the picture per tile across), how far
# from the wall its patch lies, its length, strength; and the room's base light
MOMENTS = {
    'morning': dict(slope=0.75, dist=130, along=120, strength=0.95, base=(84, 78, 74), glass=0.85, night=False),
    'noon': dict(slope=0.06, dist=74, along=70, strength=1.1, base=(98, 92, 86), glass=1.0, night=False),
    'evening': dict(slope=-0.75, dist=130, along=120, strength=0.8, base=(84, 76, 70), glass=0.72, night=False),
    'night': dict(slope=0.3, dist=70, along=48, strength=0.0, base=(12, 12, 22), glass=0.0, night=True),
}

VOTIVES = {False: ('lit', 'stub', 'lit', 'empty', 'lit', 'stub', 'empty'),
           True: ('lit', 'lit', 'lit', 'stub', 'lit', 'lit', 'empty')}


def fx(col):
    return X0 + col * T


def fy(row):
    return FY0 + row * T


def floor_kind(i, j):
    if j <= 6:
        return 'inlaid'
    if i <= 2 and j >= 14:
        return 'tower'
    if (1 <= i <= 4 or 8 <= i <= 11) and 8 <= j <= 13:
        return 'boards'
    return 'flags'


class Room:
    """The church's pieces in world pixels: what lies flat, what is sorted, what is drawn over
    everyone, the glass, and what gives light."""

    def __init__(self, night, frontal):
        self.flat, self.sorted, self.over, self.glass, self.glow = [], [], [], [], []
        self.lights = []                 # ('radial', (x, y), radius, colour) or ('cone', ...)
        self.flames = []                 # candle flames, drawn after the light while lit
        self.votives = []
        self.night = night
        self._build(frontal)

    def _build(self, frontal):
        night = self.night
        wear = Noise('church-wear', 16, 4)
        floor = pygame.Surface((FLOOR_W * T, FLOOR_D * T))
        for j in range(FLOOR_D):
            for i in range(FLOOR_W):
                kind = floor_kind(i, j)
                if kind == 'inlaid':
                    path = 1.0 if 5 <= i <= 7 else (0.35 if i in (4, 8) else 0.1)
                    tile = cp.inlaid_tile(i, j, path * (0.45 + 0.55 * wear.at(i * 1.0, j * 1.0)))
                elif kind == 'boards':
                    tile = gp.floor_tile('boards', rng('church-pick', i, j).randrange(12))
                else:
                    tile = cp.flag_tile(i, j, kind)
                floor.blit(tile, (i * T, j * T))
        floor.blit(cp.aisle(3 * T, 10 * T), (5 * T, 7 * T))
        for (col0, _) in ((1, 0), (8, 0)):
            floor.blit(cp.platform_edge(4 * T, 6 * T), (col0 * T, 8 * T))
        for kind, row in (('brass', 7), ('shield', 10), ('cross', 13)):
            floor.blit(cp.ledger(kind), (6 * T + 1, row * T + (8 if row == 7 else 4)))
        floor.blit(cp.predella(5 * T, 2 * T), (4 * T, 0))
        floor.blit(cp.riser(5 * T, (198, 190, 170)), (4 * T, 2 * T))
        floor.blit(cp.riser(FLOOR_W * T), (0, 3 * T))
        floor.blit(cp.riser(FLOOR_W * T, height=7), (0, 7 * T))
        _room_shading(floor)
        _ambient_occlusion(floor)
        self.flat.append((floor, (X0, FY0)))
        self.flat.append((gp.threshold(DOOR[1]), (X0 + DOOR[0], FY1)))

        wall, glass, parts = cp.back_wall(FLOOR_W * T)
        self.flat.append((wall, (X0, TOP_CAP)))
        self.glass.append((glass, (X0, TOP_CAP)))
        win = parts['window'].move(X0, TOP_CAP)
        self.east_window = win
        lx, ly = parts['lamp']
        self.lamp = (X0 + lx, TOP_CAP + ly)
        self.glow.append((cp.lamp_lit(), (X0 + lx - 3, TOP_CAP + ly - 3)))

        # the sanctuary: the altar on its step
        alt, candles = cp.altar(frontal)
        foot = fy(0) + 30
        ax, ay = fx(5) + (3 * T - alt.get_width()) // 2, foot - alt.get_height()
        self._put(alt, (ax, ay), foot)
        for (cx, cy) in candles:
            spot = (ax + cx, ay + cy)
            if night:
                self.flames.append(spot)
                self.lights.append(('radial', spot, 96, (150, 104, 54)))

        # the choir
        left = cp.choir_stall(88, 'right')
        foot = fy(5) + 30
        self._put(left, (fx(1) + 2, foot - left.get_height()), foot)
        right = cp.choir_stall(88, 'left')
        self._put(right, (fx(12) - 2 - right.get_width(), foot - right.get_height()), foot)
        lec = cp.lectern()
        foot = fy(4) + 26
        self._put(lec, (fx(6) + 16 - lec.get_width() // 2, foot - lec.get_height()), foot)

        # the rood screen on the chancel step, and the pulpit beside it
        for col, post in ((1, 'right'), (8, 'left')):
            scr = cp.rood_screen(4 * T, post)
            foot = fy(7) - 1
            self._put(scr, (fx(col), foot - scr.get_height()), foot, shadow=False)
        pul = cp.pulpit()
        foot = fy(7) + 28
        self._put(pul, (fx(0) - 2, foot - pul.get_height()), foot)

        # the benches
        for row in range(8, 14):
            for col in (1, 8):
                variant = 'initials' if (col, row) == (1, 10) else ('mended' if (col, row) == (8, 12) else 'plain')
                p = cp.pew(4 * T - 8, variant)
                foot = fy(row) + 30
                self._put(p, (fx(col) + 4, foot - p.get_height()), foot, shadow=False)

        # the west end: the font, St Nicholas and his candles, the alms chest, the dole table
        fo = cp.font()
        foot = fy(15) + 26
        self._put(fo, (fx(9) + 20 - fo.get_width() // 2, foot - fo.get_height()), foot)
        nic = cp.st_nicholas()
        foot = fy(15) + 18
        self._put(nic, (fx(12) + 15 - nic.get_width() // 2, foot - nic.get_height()), foot)
        pr, flames = cp.pricket(VOTIVES[night])
        foot = fy(15) + 30
        px, py = fx(11) + 10 - pr.get_width() // 2, foot - pr.get_height()
        self._put(pr, (px, py), foot)
        for (cx, cy) in flames:
            spot = (px + cx, py + cy)
            self.flames.append(spot)
            self.votives.append(spot)
            self.lights.append(('radial', spot, 64 if night else 40, (130, 84, 40) if night else (54, 36, 18)))
        ch = cp.alms_chest()
        foot = fy(15) + 28
        self._put(ch, (fx(3) + 22, foot - ch.get_height()), foot)
        dt = cp.dole_table()
        foot = fy(16) + 22
        self._put(dt, (fx(8) + 4, foot - dt.get_height()), foot)

        # the tower's base: its low inner wall, the piers of its arch, the rope, the ladder, the bier
        lw = cp.low_wall(3 * T - 12)
        self._put(lw, (X0, fy(14) - 8), fy(14) + 10, shadow=False)
        for foot in (fy(14) + 12, fy(16) + 30):
            pi = cp.pier()
            self._put(pi, (fx(3) - 26, foot - pi.get_height()), foot)
        rope = cp.bell_rope()
        foot = fy(15) + 22
        self._put(rope, (fx(1) + 10, foot - rope.get_height()), foot, shadow=False)
        lad = cp.ladder()
        foot = fy(14) + 26
        self._put(lad, (fx(0) + 4, foot - lad.get_height()), foot, shadow=False)
        bi = cp.bier()
        foot = fy(16) + 24
        self._put(bi, (fx(0) + 4, foot - bi.get_height()), foot)

        # the walls cut from above: the east wall's top, the side walls with their windows, the west
        # wall either side of the door
        top, _ = cp.wall_cut(ROOM_W, TOP_CAP, 'h', 'bottom', seed='east')
        self.over.append((top, (0, 0)))
        for side in ('left', 'right'):
            wins = [(y, w, pal) for s, y, w, pal in WINDOWS if s == side]
            cut, glass = cp.wall_cut(FY1 + FRONT, SIDE, 'v', 'right' if side == 'left' else 'left',
                                     wins, seed=side)
            x = 0 if side == 'left' else ROOM_W - SIDE
            self.over.append((cut, (x, 0)))
            self.glass.append((glass, (x, 0)))
        door_l = X0 + DOOR[0]
        door_r = door_l + DOOR[1]
        for x0, x1, seed in ((0, door_l, 'w1'), (door_r, ROOM_W, 'w2')):
            cut, _ = cp.wall_cut(x1 - x0, FRONT, 'h', 'top', seed=seed)
            self.over.append((cut, (x0, FY1)))

    def _put(self, surface, pos, sort_y, shadow=True):
        self.sorted.append((sort_y, surface, pos))
        if shadow:
            w = surface.get_width()
            s = pygame.Surface((w + 6, 12), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (0, 0, 0, 60), s.get_rect())
            self.flat.append((s, (pos[0] - 1, sort_y - 7)))


def _patch(colours, along, across, strength, seed):
    """The coloured light one window lays on the floor: soft blobs of its glass's colours, faded at
    the edges, `along` the light's way and `across` it."""
    r = rng('patch', seed)
    small = pygame.Surface((3, 2))               # the panes, each its own colour, never two alike side by side
    picks = list(colours)
    for y in range(2):
        for x in range(3):
            col = picks[(x * 2 + y * 3 + r.randrange(2)) % len(picks)]
            small.set_at((x, y), tuple(min(255, round(v * strength)) for v in col))
    big = pygame.transform.scale(small, (along, across))
    soft = pygame.transform.smoothscale(big, (max(1, along // 5), max(1, across // 5)))
    big = pygame.transform.smoothscale(soft, (along, across))
    mask = pygame.Surface((along, across))
    for y in range(across):
        for x in range(along):
            d = math.hypot((x + 0.5 - along / 2) / (along / 2), (y + 0.5 - across / 2) / (across / 2))
            f = max(0.0, min(1.0, (1 - d) / 0.45))
            f = f * f * (3 - 2 * f)
            v = round(255 * f)
            mask.set_at((x, y), (v, v, v))
    big.blit(mask, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return big


def _patches(m):
    """Every south window's patch: (surface, its centre, the window's middle), in world pixels."""
    out = []
    for i, (side, yw, width, colours) in enumerate(WINDOWS):
        if side != 'right':
            continue
        if m['night']:                     # a faint moonlight through the glass
            colours = [tuple(round(v * 0.1 + b) for v, b in zip(c, (6, 8, 18))) for c in colours]
            strength = 1.0
        else:
            strength = m['strength']
        surf = _patch(colours, m['along'], width + 26, strength, i)
        surf = pygame.transform.rotate(surf, -math.degrees(math.atan(m['slope'])))
        centre = (X_IN - m['dist'], yw + m['slope'] * m['dist'])
        out.append((surf, centre, (X_IN, yw), width))
    return out


def lightmap(room, m, patches):
    """The light over the room at world size: the base, radial lights and cones (as look_test's), and
    the coloured patches."""
    lm = pygame.Surface((ROOM_W, ROOM_H))
    lm.fill(m['base'])
    q = 4
    small = pygame.Surface((ROOM_W // q + 1, ROOM_H // q + 1))
    radials = [l for l in room.lights if l[0] == 'radial']
    cones = [l for l in room.lights if l[0] == 'cone']
    for y in range(small.get_height()):
        for x in range(small.get_width()):
            r = g = b = 0.0
            for _, (left, right, y0), way, length, spread, col in cones:
                t = (y * q - y0) * way / length
                if 0 <= t < 1:
                    mid, half = (left + right) / 2, (right - left) / 2 + spread * t
                    edge = max(0.0, min(1.0, (1.15 - abs(x * q - mid) / half) / 0.45))
                    f = (1 - t) ** 1.4 * edge * min(1.0, t * 6 + 0.4)
                    r, g, b = r + col[0] * f, g + col[1] * f, b + col[2] * f
            for _, (lx, ly), rad, col in radials:
                d = math.hypot(x * q - lx, (y * q - ly) * 1.25)
                if d < rad:
                    f = (1 - d / rad) ** 1.7
                    r, g, b = r + col[0] * f, g + col[1] * f, b + col[2] * f
            small.set_at((x, y), (min(255, round(r)), min(255, round(g)), min(255, round(b))))
    lm.blit(pygame.transform.smoothscale(small, (ROOM_W, ROOM_H)), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    for surf, (cx, cy), _, _ in patches:
        lm.blit(surf, (round(cx - surf.get_width() / 2), round(cy - surf.get_height() / 2)),
                special_flags=pygame.BLEND_RGB_ADD)
    return lm


def _shafts(patches, strength):
    """The light's way through the dusty air, from each south window to its patch, and the motes
    glinting in it: (a soft layer, a layer of single motes), both added after the light."""
    soft = pygame.Surface((ROOM_W, ROOM_H))
    motes = pygame.Surface((ROOM_W, ROOM_H))
    r = rng('motes')
    for surf, (cx, cy), (wx, wy), width in patches:
        dx, dy = cx - wx, cy - wy
        n = math.hypot(dx, dy) or 1.0
        px, py = -dy / n, dx / n
        a, b = width / 2, (width + 26) / 2
        quad = [(wx + px * a, wy + py * a), (wx - px * a, wy - py * a),
                (cx - px * b, cy - py * b), (cx + px * b, cy + py * b)]
        layer = pygame.Surface((ROOM_W, ROOM_H))
        col = tuple(round(v * strength) for v in (34, 30, 22))
        pygame.draw.polygon(layer, col, quad)
        soft.blit(layer, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        for _ in range(26):
            u, v = r.random(), r.random() - 0.5
            x = wx + dx * u + px * v * (a + (b - a) * u) * 1.6
            y = wy + dy * u + py * v * (a + (b - a) * u) * 1.6
            k = r.uniform(0.4, 1.0) * strength
            motes.set_at((round(x), round(y)), tuple(round(c * k) for c in (150, 136, 104)))
    w, h = soft.get_size()
    soft = pygame.transform.smoothscale(pygame.transform.smoothscale(soft, (w // 6, h // 6)), (w, h))
    return soft, motes


def render(moment='noon', frontal='green', zoom=2.0, player_at=None):
    """The scene at `zoom`, with the player at `player_at` (world px) if given. Returns the scene and
    the player's place in it, in the scene's pixels."""
    pygame.init()
    if not pygame.display.get_surface():
        pygame.display.set_mode((1, 1))
    m = MOMENTS[moment]
    room = Room(m['night'], frontal)
    if not m['night']:
        for side, yw, width, _ in WINDOWS:
            spot = (X_IN - 12, yw) if side == 'right' else (X0 + 12, yw)
            col = (44, 42, 38) if side == 'right' else (30, 32, 34)
            room.lights.append(('radial', spot, 90 if side == 'right' else 70, tuple(round(c * m['strength']) for c in col)))
        win = room.east_window
        room.lights.append(('radial', (win.centerx, FY0 + 24), 180, tuple(round(c * m['glass']) for c in (60, 58, 52))))
        if moment == 'morning':
            room.lights.append(('cone', (win.left + 10, win.right - 10, FY0 - 4), 1, 200, 40, (72, 68, 58)))
        dl = X0 + DOOR[0]
        room.lights.append(('cone', (dl, dl + DOOR[1], FY1 + 14), -1, 230, 46, (84, 78, 66)))
    else:
        room.lights.append(('radial', (room.lamp[0], FY0 + 14), 100, (84, 16, 12)))
        room.lights.append(('radial', room.lamp, 30, (90, 20, 14)))
    patches = _patches(m)

    sw, sh = round(ROOM_W * zoom), round(ROOM_H * zoom)
    scene = pygame.Surface((sw, sh))
    scene.fill((0, 0, 0))

    def put(surface, pos, smooth=False):
        w, h = surface.get_size()
        size = (round(w * zoom), round(h * zoom))
        s = pygame.transform.smoothscale(surface, size) if smooth else pygame.transform.scale(surface, size)
        scene.blit(s, (round(pos[0] * zoom), round(pos[1] * zoom)))

    for surface, pos in room.flat:
        put(surface, pos)
    queue = list(room.sorted)
    if player_at:
        frame, (pw, ph) = player_frame(zoom)
        shadow = pygame.Surface((pw, 8), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 70), shadow.get_rect())
        put(shadow, (player_at[0] - pw / 2, player_at[1] - 5))
        queue.append((player_at[1], 'player', (player_at[0] - pw / 2, player_at[1] - ph)))
    for sort_y, surface, pos in sorted(queue, key=lambda e: e[0]):
        if surface == 'player':
            scene.blit(frame, (round(pos[0] * zoom), round(pos[1] * zoom)))
        else:
            put(surface, pos)
    for surface, pos in room.over:
        put(surface, pos)

    fade = pygame.Surface((round(DOOR[1] * zoom), round((T + 4) * zoom)), pygame.SRCALPHA)
    for y in range(fade.get_height()):
        a = max(0, min(255, round(255 * (y / fade.get_height()) ** 0.8)))
        pygame.draw.line(fade, (0, 0, 0, a), (0, y), (fade.get_width(), y))
    scene.blit(fade, (round((X0 + DOOR[0]) * zoom), round((FY1 + FRONT - 8) * zoom)))

    scene.blit(pygame.transform.smoothscale(lightmap(room, m, patches), (sw, sh)), (0, 0),
               special_flags=pygame.BLEND_RGB_MULT)

    # after the light: the glass as bright as the day, the lamp, the flames, the shafts and dust
    for surface, pos in room.glass:
        w, h = surface.get_size()
        g = pygame.transform.scale(surface, (round(w * zoom), round(h * zoom)))
        if m['night']:
            g.fill((30, 34, 58, 255), special_flags=pygame.BLEND_RGBA_MULT)
        else:
            k = round(255 * m['glass'])
            g.fill((k, k, k, 255), special_flags=pygame.BLEND_RGBA_MULT)
        scene.blit(g, (round(pos[0] * zoom), round(pos[1] * zoom)))
    if not m['night']:
        win = room.east_window
        _add_glow(scene, zoom, win.center, 80, tuple(round(c * m['glass']) for c in (26, 24, 20)))
        soft, motes = _shafts(patches, m['strength'])
        scene.blit(pygame.transform.smoothscale(soft, (sw, sh)), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        scene.blit(pygame.transform.scale(motes, (sw, sh)), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    for surface, pos in room.glow:
        put(surface, pos)
    _add_glow(scene, zoom, room.lamp, 14, (110, 26, 18))
    for cx, cy in room.flames:
        put(cp.candle_flame(), (cx - 1, cy - 3))
        _add_glow(scene, zoom, (cx, cy), 10 if m['night'] else 6, (80, 50, 16))
    where = (round(player_at[0] * zoom), round(player_at[1] * zoom)) if player_at else None
    return scene, where


def framed(scene, follow):
    """The scene in the map view's frame, the camera following the point `follow` as the game's does:
    centred on it, kept inside the room, the room centred when it is smaller than the view."""
    out = pygame.Surface(FRAME)
    out.fill((0, 0, 0))
    sw, sh = scene.get_size()
    ox = (FRAME[0] - sw) // 2 if sw <= FRAME[0] else -max(0, min(sw - FRAME[0], follow[0] - FRAME[0] // 2))
    oy = (FRAME[1] - sh) // 2 if sh <= FRAME[1] else -max(0, min(sh - FRAME[1], follow[1] - FRAME[1] // 2))
    out.blit(scene, (ox, oy))
    return out


VIEWS = {
    'chancel': (fx(8) + 6, fy(3) + 12),       # at the sanctuary step, the whole east wall in sight
    'west': (fx(7) + 4, fy(15) + 8),          # in the aisle by the door
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--moment', choices=sorted(MOMENTS), action='append')
    parser.add_argument('--frontal', choices=sorted(cp.FRONTALS), default='green')
    parser.add_argument('--zoom', type=float, default=2.0)
    args = parser.parse_args(argv)
    os.chdir(ROOT)
    sys.path.insert(0, ROOT)
    out_dir = os.path.join(ROOT, 'build_tools', 'output', 'interiors', 'look_test')
    os.makedirs(out_dir, exist_ok=True)
    moments = args.moment or ['morning', 'noon', 'night']
    written = []
    for moment in moments:
        for view, spot in VIEWS.items():
            if view == 'west' and moment != 'night':
                continue
            scene, where = render(moment, args.frontal, args.zoom, spot)
            written.append((framed(scene, where), f"church_{view}_{moment}_z{args.zoom:g}.png"))
        overview_zoom = min(FRAME[0] / ROOM_W, FRAME[1] / ROOM_H) * 0.98
        scene, _ = render(moment, args.frontal, round(overview_zoom, 2), VIEWS['chancel'])
        written.append((framed(scene, (0, 0)), f"church_overview_{moment}.png"))
    for picture, name in written:
        path = os.path.join(out_dir, name)
        pygame.image.save(picture, path)
        print(path)


if __name__ == '__main__':
    main()
