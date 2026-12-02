"""G0 of docs/interior_grey_griffin.md: one still picture of the Grey Griffin's taproom, to judge the look.

Lays out the painted pieces (griffin_pieces.py) as the taproom's 16 x 9 floor tiles by the plan in the
doc: the fireplace in the chimney breast on the back wall to the west with a settle facing it, the
counter turning up to the wall with the casks and the kitchen hatch behind it, the stair rising east up
the back wall, two long tables with benches, a round table with a merels board and a table for two.
The player stands in it (MapPlayer, as the game loads him) and a townsman stands in for the innkeeper
behind the counter. Lit by day or by night and drawn at a zoom of the map's, in a frame the size of the
map view at full width, black round the room.

    python build_tools/Interior_Painter/griffin_look_test.py                 # day and night, zoom 2
    python build_tools/Interior_Painter/griffin_look_test.py --zoom 1.75 --night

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

import farmhouse_pieces as fp
import griffin_pieces as gp
from look_test import _add_glow, _ambient_occlusion, _candle_flame, _room_shading, player_frame
from paint_kit import T, Noise, rng

FRAME = (1800, 950)
FLOOR_W, FLOOR_D = 16, 9
CAP, WALL_H = fp.CAP, gp.WALL_H
X0, FY0 = CAP, CAP + WALL_H
FY1 = FY0 + FLOOR_D * T
ROOM_W = 2 * CAP + FLOOR_W * T
ROOM_H = FY1 + CAP + T
DOOR = (7 * T + 10, 44)          # the door gap in the front wall, cols 7-8: its left edge (floor px) and width
INNKEEPER = 'assets/map_sprites/figurines/humans/npcs/commons_rupert/rupert_front_static.png'


def fx(col):
    return X0 + col * T


def fy(row):
    return FY0 + row * T


def floor_kind(i, j, wear, dust):
    if (2 <= i <= 5 and j <= 1) or (7 <= i <= 8 and j >= 7) or (i in (6, 9) and j == 8):
        return 'flags'                                    # the hearthstones, and inside the door
    under_tables = (1 <= i <= 5 or 7 <= i <= 10 or 12 <= i <= 14) and 4 <= j <= 6
    if under_tables and dust.at(i * 1.0, j * 1.0) > 0.35:
        return 'sawdust'
    path = j == 3 or (6 <= i <= 9 and j >= 3) or (11 <= i <= 12 and j <= 3)
    if path and wear.at(i * 1.0, j * 1.0) > 0.25:
        return 'worn'
    return 'boards'


class Room:
    """The taproom's pieces in world pixels: what lies flat, what is sorted, and what gives light."""

    def __init__(self):
        self.flat, self.sorted, self.over, self.glow = [], [], [], []
        self.lights = []         # as look_test.Room's
        self.windows = []        # (world rect, the lattice over it)
        self.night_flames = []   # flame spots lit after dusk
        self._build()

    def _build(self):
        wear, dust = Noise('griffin-wear', 16, 4), Noise('griffin-dust', 16, 4)
        floor = pygame.Surface((FLOOR_W * T, FLOOR_D * T))
        tiles = {}
        kinds = [[floor_kind(i, j, wear, dust) for i in range(FLOOR_W)] for j in range(FLOOR_D)]
        for j in range(FLOOR_D):
            for i in range(FLOOR_W):
                kind = kinds[j][i]
                if kind == 'flags':          # cut from the repeating sheet by the tile's place
                    key = (kind, gp.flag_variant(i, j))
                else:
                    key = (kind, rng('griffin-pick', i, j).randrange(12))
                if key not in tiles:
                    tiles[key] = gp.floor_tile(*key)
                floor.blit(tiles[key], (i * T, j * T))
        gp.edge_floor(floor, kinds)               # the oak strip between boards and stone
        _room_shading(floor)
        _ambient_occlusion(floor)
        self.flat.append((floor, (X0, FY0)))
        self.flat.append((gp.threshold(DOOR[1]), (X0 + DOOR[0], FY1)))

        features = [('window', 19), ('sconce', 60), ('chimney', 64), ('window', 199), ('sconce', 248),
                    ('hatch', 258), ('shelves', 318), ('slate', 330), ('stair', 384)]
        wall, parts = gp.back_wall(FLOOR_W * T, [4, 58, 246, 384], features)
        self.flat.append((wall, (X0, CAP)))
        for rect in parts['windows']:
            world = rect.move(X0, CAP)
            self.windows.append((world, wall.subsurface(rect).copy()))
            self.lights.append(('cone', (world.left, world.right, FY0 - 6), 1, 150, 36, (100, 102, 104), 'day'))
            self.lights.append(('cone', (world.left, world.right, FY0 - 6), 1, 100, 24, (16, 22, 42), 'night'))
            self.lights.append(('radial', world.center, 44, (80, 80, 80), 'day'))
        for sx, sy in parts['sconces']:
            spot = (X0 + sx, CAP + sy)
            self.night_flames.append(spot)
            self.lights.append(('radial', spot, 80, (150, 104, 54), 'night'))
        hatch = parts['hatch'].move(X0, CAP)
        self.lights.append(('radial', (hatch.centerx, hatch.bottom + 6), 60, (60, 38, 18), 'day'))
        self.lights.append(('radial', (hatch.centerx, hatch.bottom + 6), 70, (120, 78, 36), 'night'))

        # the fire, in the fireplace's opening
        flames, (fw, fb) = gp.fire()
        fire_x, fire_y = X0 + parts['fire'][0], CAP + parts['fire'][1]
        self.fire = (fire_x, fire_y - 10)
        self.glow.append((flames, (fire_x - fw, fire_y - fb)))
        self.lights.append(('radial', (fire_x, fire_y + 14), 150, (140, 82, 36), 'day'))
        self.lights.append(('radial', (fire_x, fire_y + 14), 230, (236, 146, 72), 'night'))

        # by the fire: the firewood, the elk hide on the hearthstones, the settle facing it
        wood = fp.firewood()
        self._put(wood, (fx(0) + 2, fy(0) + 8), fy(0) + 8 + wood.get_height())
        hide = gp.elk_hide()                  # it lies flat: under everyone, no shadow
        self.flat.append((hide, (fire_x - hide.get_width() // 2, fy(0) + 4)))
        st = gp.settle(104)
        self._put(st, (fx(1) + 22, fy(2) + 28 - st.get_height()), fy(2) + 28)

        # the counter, the casks behind it and the innkeeper between them
        ck = gp.casks(3)
        self._put(ck, (fx(8) + 22, fy(0) + 14 - ck.get_height()), fy(0) + 14, shadow=False)
        foot = fy(2) + 28
        back = (foot - 36) - (FY0 - 24)
        bar, lantern = gp.counter(152, back)
        bx, by = fx(7) + 2, foot - bar.get_height()
        self._put(bar, (bx, by), foot)
        self.lantern = (bx + 1 + lantern[0], by + 1 + lantern[1])
        self.night_flames.append(self.lantern)
        self.lights.append(('radial', self.lantern, 80, (160, 112, 58), 'night'))
        self.innkeeper = (fx(9) + 20, FY0 + 52)

        # the stair, standing out from the back wall along cols 12-15 and rising east
        flight = gp.stair_flight(4 * T)
        self._put(flight, (fx(12), FY0 + gp.STAIR_DEPTH - flight.get_height()), FY0 + gp.STAIR_DEPTH)

        # the long tables and their benches
        for col, length, setting in ((1, 150, 'ale'), (7, 120, 'meal')):
            table, candle = gp.long_table(length, setting)
            tfoot = fy(5) + 30
            tx, ty = fx(col) + 4, tfoot - table.get_height()
            north = gp.bench(length - 10)
            self._put(north, (tx + 5, ty + 2), ty + 2 + north.get_height(), shadow=False)
            self._put(table, (tx, ty), tfoot)
            south = gp.bench(length - 10)
            self._put(south, (tx + 5, tfoot + 4), tfoot + 4 + south.get_height())
            if candle:
                spot = (tx + 1 + candle[0], ty + 1 + candle[1])
                self.night_flames.append(spot)
                self.lights.append(('radial', spot, 64, (150, 104, 54), 'night'))

        # the round table with its stools, and the table for two in the corner
        rt, rcandle = gp.round_table()
        rfoot = fy(5) + 26
        rx, ry = fx(12) + 20, rfoot - rt.get_height()
        stl = gp.stool()
        self._put(stl, (rx - 14, ry + 10), ry + 10 + stl.get_height())
        self._put(stl, (rx + rt.get_width() - 4, ry + 8), ry + 8 + stl.get_height())
        self._put(rt, (rx, ry), rfoot)
        self._put(stl, (rx + 20, rfoot + 2), rfoot + 2 + stl.get_height())
        spot = (rx + 1 + rcandle[0], ry + 1 + rcandle[1])
        self.night_flames.append(spot)
        self.lights.append(('radial', spot, 64, (150, 104, 54), 'night'))
        smt, candle = gp.small_table()
        sfoot = fy(8) + 24
        sx, sy = fx(14) + 14, sfoot - smt.get_height()
        self._put(stl, (sx - 16, sy + 22), sy + 22 + stl.get_height())
        self._put(smt, (sx, sy), sfoot)
        spot = (sx + 1 + candle[0], sy + 1 + candle[1])
        self.night_flames.append(spot)
        self.lights.append(('radial', spot, 60, (150, 104, 54), 'night'))

        # by the door
        em = gp.empties_and_broom()
        self._put(em, (fx(0) + 4, fy(8) + 28 - em.get_height()), fy(8) + 28)

        # daylight through the door
        dl = X0 + DOOR[0]
        self.lights.append(('cone', (dl, dl + DOOR[1], FY1 + 12), -1, 140, 40, (84, 78, 66), 'day'))

        # the walls' tops
        self.over.append((fp.beam_top(ROOM_W, 'h'), (0, 0)))
        for x in (0, ROOM_W - CAP):
            self.over.append((fp.beam_top(FY1 + CAP, 'v'), (x, 0)))
        self.over.append((fp.beam_top(X0 + DOOR[0], 'h'), (0, FY1)))
        right = X0 + DOOR[0] + DOOR[1]
        self.over.append((fp.beam_top(ROOM_W - right, 'h'), (right, FY1)))
        post = fp.door_post_top()
        for x in (X0 + DOOR[0] - post.get_width() + 3, right - 3):
            self.over.append((post, (x, FY1 - 2)))

    def _put(self, surface, pos, sort_y, shadow=True):
        self.sorted.append((sort_y, surface, pos))
        if shadow:
            w = surface.get_width()
            s = pygame.Surface((w + 6, 12), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (0, 0, 0, 60), s.get_rect())
            self.flat.append((s, (pos[0] - 1, sort_y - 7)))


def lightmap(room, night):
    """The light over the room, as look_test.lightmap, for this room's size."""
    when = 'night' if night else 'day'
    base = (30, 30, 48) if night else (150, 140, 126)
    lm = pygame.Surface((ROOM_W, ROOM_H))
    lm.fill(base)
    q = 4
    small = pygame.Surface((ROOM_W // q + 1, ROOM_H // q + 1))
    lights = [l for l in room.lights if l[0] == 'radial' and l[4] == when]
    cones = [l for l in room.lights if l[0] == 'cone' and l[6] == when]
    for y in range(small.get_height()):
        for x in range(small.get_width()):
            r = g = b = 0.0
            for _, (left, right, y0), way, length, spread, col, _w in cones:
                t = (y * q - y0) * way / length
                if 0 <= t < 1:
                    mid, half = (left + right) / 2, (right - left) / 2 + spread * t
                    edge = max(0.0, min(1.0, (1.15 - abs(x * q - mid) / half) / 0.45))
                    f = (1 - t) ** 1.4 * edge * min(1.0, t * 6 + 0.4)
                    r, g, b = r + col[0] * f, g + col[1] * f, b + col[2] * f
            for _, (lx, ly), rad, col, _w in lights:
                d = math.hypot(x * q - lx, (y * q - ly) * 1.25)
                if d < rad:
                    f = (1 - d / rad) ** 1.7
                    r, g, b = r + col[0] * f, g + col[1] * f, b + col[2] * f
            small.set_at((x, y), (min(255, round(r)), min(255, round(g)), min(255, round(b))))
    lm.blit(pygame.transform.smoothscale(small, (ROOM_W, ROOM_H)), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    return lm


def innkeeper_frame(zoom):
    """The stand-in innkeeper, scaled by the same factor as the game scales the player."""
    from src.models.figurines.humans.player import MapPlayer
    p = MapPlayer(0, 0)
    base = p.source_sprite or p.sprite
    img = pygame.image.load(os.path.join(ROOT, INNKEEPER)).convert_alpha()
    h = p.sprite_height                     # townsfolk stand as tall as the player
    w = round(img.get_width() * h / img.get_height())
    return pygame.transform.smoothscale(img, (round(w * zoom), round(h * zoom))), (w, h)


def _sky(rect, night):
    sky = pygame.Surface(rect.size)
    for y in range(rect.height):
        t = y / rect.height
        col = (20 + 14 * t, 28 + 16 * t, 58 + 10 * t) if night else (176 + 30 * t, 198 + 16 * t, 214 + 4 * t)
        pygame.draw.line(sky, col, (0, y), (rect.width, y))
    if not night:       # across the yard: the next house's wall and roof
        for x in range(rect.width):
            pygame.draw.line(sky, (150, 104, 80), (x, rect.height - 10 + (x // 6) % 2), (x, rect.height))
    else:
        sky.set_at((6, 7), (220, 220, 200))
        sky.set_at((18, 14), (160, 160, 150))
    return sky


def render(zoom, night, player_at=(fx(7) + 4, fy(3) + 26)):
    pygame.init()
    pygame.display.set_mode((1, 1))
    room = Room()
    sw, sh = round(ROOM_W * zoom), round(ROOM_H * zoom)
    scene = pygame.Surface((sw, sh))
    scene.fill((0, 0, 0))

    def put(surface, pos):
        w, h = surface.get_size()
        scene.blit(pygame.transform.scale(surface, (round(w * zoom), round(h * zoom))),
                   (round(pos[0] * zoom), round(pos[1] * zoom)))

    for rect, lattice in room.windows:
        sky = _sky(rect, night)
        put(sky, rect.topleft)
        tinted = sky.copy()
        tinted.blit(lattice, (0, 0))
        glass = pygame.Surface(rect.size, pygame.SRCALPHA)
        glass.fill((200, 220, 190, 40))                 # the old glass, a little green and dull
        tinted.blit(glass, (0, 0))
        tinted.blit(lattice, (0, 0))
        room.glow.append((tinted, rect.topleft))

    for surface, pos in room.flat:
        put(surface, pos)
    frame, (pw, ph) = player_frame(zoom)
    keeper, (kw, kh) = innkeeper_frame(zoom)
    queue = list(room.sorted)
    queue.append((player_at[1], 'player', (player_at[0] - pw / 2, player_at[1] - ph)))
    ix, iy = room.innkeeper
    queue.append((iy, 'keeper', (ix - kw / 2, iy - kh)))
    for x, y, w in ((player_at[0], player_at[1], pw), (ix, iy, kw)):
        shadow = pygame.Surface((w, 8), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 70), shadow.get_rect())
        put(shadow, (x - w / 2, y - 5))
    for sort_y, surface, pos in sorted(queue, key=lambda e: e[0]):
        if surface == 'player':
            scene.blit(frame, (round(pos[0] * zoom), round(pos[1] * zoom)))
        elif surface == 'keeper':
            scene.blit(keeper, (round(pos[0] * zoom), round(pos[1] * zoom)))
        else:
            put(surface, pos)
    for surface, pos in room.over:
        put(surface, pos)

    fade = pygame.Surface((round(DOOR[1] * zoom), round((T + CAP) * zoom)), pygame.SRCALPHA)
    for y in range(fade.get_height()):
        a = max(0, min(255, round(255 * (y / fade.get_height()) ** 0.8)))
        pygame.draw.line(fade, (0, 0, 0, a), (0, y), (fade.get_width(), y))
    scene.blit(fade, (round((X0 + DOOR[0]) * zoom), round((FY1 + 4) * zoom)))

    scene.blit(pygame.transform.smoothscale(lightmap(room, night), (sw, sh)), (0, 0),
               special_flags=pygame.BLEND_RGB_MULT)

    for surface, pos in room.glow:
        put(surface, pos)
    _add_glow(scene, zoom, room.fire, 34, (100, 52, 14))
    if night:
        for cx, cy in room.night_flames:
            put(_candle_flame(), (cx - 1, cy - 3))
            _add_glow(scene, zoom, (cx, cy), 10, (80, 50, 16))

    out = pygame.Surface(FRAME)
    out.fill((0, 0, 0))
    out.blit(scene, ((FRAME[0] - sw) // 2, (FRAME[1] - sh) // 2))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--zoom', type=float, action='append')
    parser.add_argument('--night', action='store_true', help='only the night')
    parser.add_argument('--day', action='store_true', help='only the day')
    args = parser.parse_args(argv)
    os.chdir(ROOT)
    sys.path.insert(0, ROOT)
    out_dir = os.path.join(ROOT, 'build_tools', 'output', 'interiors', 'look_test')
    os.makedirs(out_dir, exist_ok=True)
    times = [True] if args.night else ([False] if args.day else [False, True])
    for zoom in args.zoom or [2.0]:
        for night in times:
            picture = render(zoom, night)
            name = f"grey_griffin_{'night' if night else 'day'}_z{zoom:g}.png"
            pygame.image.save(picture, os.path.join(out_dir, name))
            print(os.path.join(out_dir, name))


if __name__ == '__main__':
    main()
