"""Phase 0 of docs/interiors.md: one still picture of the Farmhouse's inside, to judge the look.

Lays out the painted pieces (farmhouse_pieces.py) as a room of 16 x 8 floor tiles, the hall to the west
and the byre behind a hurdle to the east, puts the player's real figure in it (MapPlayer, as the game
loads him), lights it by day or by night and draws it at a zoom of the map's, in a frame the size of
the map view at full width, black round the room as in the reference pictures.

    python build_tools/Interior_Painter/look_test.py                 # day and night, zoom 2 and 1.75
    python build_tools/Interior_Painter/look_test.py --zoom 2 --night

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
from paint_kit import T, rng

FRAME = (1800, 950)              # the map view's content at full width
FLOOR_W, FLOOR_D = 13, 7         # tiles
CAP, WALL_H = fp.CAP, fp.WALL_H
X0, FY0 = CAP, CAP + WALL_H
FY1 = FY0 + FLOOR_D * T
ROOM_W = 2 * CAP + FLOOR_W * T
ROOM_H = FY1 + CAP + T
PARTITION = 9 * T                # in the floor's pixels: the byre is the last 4 tiles
DOOR = (2 * T + 14, 40)          # the door gap in the front wall: its left edge (floor px) and width
HEARTH = (X0 + 150, FY0 + 116)   # the hearth ring's centre, world px


def _rush_patches():
    from paint_kit import Noise
    return Noise('rush-patches', 16, 4)


class Room:
    """The room's pieces in world pixels: what lies flat, what is sorted, and what gives light."""

    def __init__(self):
        self.flat = []           # (surface, (x, y)) drawn in order under everyone
        self.sorted = []         # (sort_y, surface, (x, y))
        self.over = []           # the walls' tops, over everything
        self.glow = []           # (surface, (x, y)) drawn after the lighting, not darkened by it
        self.lights = []         # ('radial', (x, y), radius, colour, when) or ('patch', points, colour, when)
        self.sky = []            # window openings, world rects
        self._build()

    def _build(self):
        global RUSH_PATCHES
        RUSH_PATCHES = _rush_patches()
        floor = pygame.Surface((FLOOR_W * T, FLOOR_D * T))
        tiles = {}
        door_cols = {DOOR[0] // T, (DOOR[0] + DOOR[1] - 1) // T}
        for j in range(FLOOR_D):
            for i in range(FLOOR_W):
                if i * T >= PARTITION:
                    kind = 'byre'
                elif (i in door_cols and j >= FLOOR_D - 3) or (math.hypot(i * T + 16 - (HEARTH[0] - X0), (j * T + 16 - (HEARTH[1] - FY0)) * 1.4) < 62):
                    kind = 'earth'              # trodden bare: the way in and round the fire
                elif RUSH_PATCHES.at(i * 1.0, j * 1.0) > 0.45:
                    kind = 'rushes'             # rushes lie in drifts, not evenly everywhere
                else:
                    kind = 'earth'
                pick = rng('pick', i, j)
                # never flipped: a flip mirrors the shared base and its edges stop meeting the neighbours'
                key = (kind, pick.randrange(12))
                if key not in tiles:
                    tiles[key] = fp.floor_tile(*key)
                floor.blit(tiles[key], (i * T, j * T))
        _room_shading(floor)
        _ambient_occlusion(floor)
        self.flat.append((floor, (X0, FY0)))

        stub = fp.threshold(DOOR[1])
        self.flat.append((stub, (X0 + DOOR[0], FY1)))

        posts = [4, 112, 200, PARTITION, FLOOR_W * T - 4]
        wall, openings = fp.back_wall(FLOOR_W * T, posts, PARTITION, 156, PARTITION + 52,
                                      HEARTH[0] - X0, 244)
        for kind, rect in openings:
            world = rect.move(X0, CAP)
            if kind == 'window':
                self.sky.append(world)
                self.lights.append(('cone', (world.left, world.right, FY0 - 6), 1, 120, 30, (92, 94, 96), 'day'))
                self.lights.append(('cone', (world.left, world.right, FY0 - 6), 1, 90, 22, (18, 24, 44), 'night'))
                self.lights.append(('radial', world.center, 38, (74, 74, 74), 'day'))
            else:
                self.lights.append(('cone', (world.left + 2, world.right - 2, FY0 - 4), 1, 60, 12, (44, 40, 30), 'day'))
        self.flat.append((wall, (X0, CAP)))

        # the hearth, its fire and its light
        body, flames, centre = fp.hearth()
        bx, by = HEARTH[0] - 44, HEARTH[1] - 47
        self._put(body, (bx, by), HEARTH[1] + 22, shadow=False)   # it lies flat on the floor
        fx, fy = bx + 1 + centre[0] - 15, by + 1 + centre[1] - 31 + 3
        self.glow.append((flames, (fx, fy)))
        self.lights.append(('radial', (HEARTH[0], HEARTH[1] - 6), 130, (132, 78, 34), 'day'))
        self.lights.append(('radial', (HEARTH[0], HEARTH[1] - 6), 175, (232, 144, 72), 'night'))

        wood = fp.firewood()
        self._put(wood, (HEARTH[0] - 86, HEARTH[1] - 34), HEARTH[1] - 34 + wood.get_height())
        fleece = fp.sheepskin()
        self.flat.append((fleece, (HEARTH[0] - 20, HEARTH[1] + 30)))
        for i, (sx, sy) in enumerate(((X0 + FLOOR_W * T - 30, FY0 + 50), (X0 + FLOOR_W * T - 48, FY0 + 56))):
            sk = fp.sack(i)
            self._put(sk, (sx, sy), sy + sk.get_height())

        table, candle = fp.trestle_table()
        tx, ty = X0 + 180, FY0 + 6
        self._put(table, (tx, ty), ty + table.get_height())
        self.candle = (tx + 1 + candle[0], ty + 1 + candle[1])
        self.lights.append(('radial', self.candle, 60, (150, 104, 54), 'night'))
        b = fp.bench()
        self._put(b, (tx + 6, ty + 52), ty + 52 + b.get_height())
        s = fp.stool()
        self._put(s, (tx - 16, ty + 24), ty + 24 + s.get_height())

        bed = fp.straw_bed()
        self._put(bed, (X0 + 2, FY0 + 2), FY0 + 2 + bed.get_height())
        ch = fp.chest()
        self._put(ch, (X0 + 4, FY0 + 106), FY0 + 106 + ch.get_height())
        bar = fp.barrel()
        self._put(bar, (X0 + 8, FY1 - 44), FY1 - 44 + bar.get_height())

        m = fp.manger(FLOOR_W * T - PARTITION - 14)
        self._put(m, (X0 + PARTITION + 9, FY0 - 12), FY0 - 12 + m.get_height())
        hay = fp.hay_heap()
        self._put(hay, (X0 + FLOOR_W * T - 78, FY1 - 46), FY1 - 46 + hay.get_height())

        # the hurdle, cut in strips so each is sorted on the floor under it
        length = 4 * T + 8
        h = fp.hurdle(length)
        hx, hy = X0 + PARTITION - 4, FY0 - fp.HURDLE_H - 1
        for top in range(0, h.get_height(), 8):
            strip = h.subsurface(pygame.Rect(0, top, h.get_width(), min(8, h.get_height() - top)))
            self._put(strip, (hx, hy + top), hy + top + fp.HURDLE_H + 8, shadow=False)

        # the door: daylight comes in through it
        dl = X0 + DOOR[0]
        self.lights.append(('cone', (dl, dl + DOOR[1], FY1 + 12), -1, 130, 40, (104, 98, 84), 'day'))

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
        if not shadow:
            return
        # a soft shadow on the floor under what stands
        w = surface.get_width()
        shadow = pygame.Surface((w + 6, 12), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 60), shadow.get_rect())
        self.flat.append((shadow, (pos[0] - 1, sort_y - 7)))


RUSH_PATCHES = None


def _room_shading(floor):
    """Slow light and dark over the whole floor, so the tiles' repeats do not show."""
    from paint_kit import Noise
    noise = Noise('room-floor', 512, 6)
    w, h = floor.get_size()
    q = 4
    small = pygame.Surface((w // q, h // q))
    for y in range(h // q):
        for x in range(w // q):
            k = 0.86 + 0.2 * noise.at(x * q, y * q)
            v = round(255 * min(1.0, k))
            small.set_at((x, y), (v, v, v))
    floor.blit(pygame.transform.smoothscale(small, (w, h)), (0, 0), special_flags=pygame.BLEND_RGB_MULT)


def _ambient_occlusion(floor):
    """The floor darker along the walls and in the corners."""
    w, h = floor.get_size()
    shade = pygame.Surface((w, h), pygame.SRCALPHA)
    for d in range(14):
        a = round(120 * (1 - d / 14) ** 2)
        pygame.draw.line(shade, (0, 0, 0, a), (0, d), (w, d))
        pygame.draw.line(shade, (0, 0, 0, a // 2), (0, h - 1 - d), (w, h - 1 - d))
    for d in range(10):
        a = round(90 * (1 - d / 10) ** 2)
        pygame.draw.line(shade, (0, 0, 0, a), (d, 0), (d, h))
        pygame.draw.line(shade, (0, 0, 0, a), (w - 1 - d, 0), (w - 1 - d, h))
    floor.blit(shade, (0, 0))


def player_frame(zoom):
    """The player standing, facing us, scaled as the game scales him (Figurine._get_scaled_sprite)."""
    from src.models.figurines.humans.player import MapPlayer
    p = MapPlayer(0, 0)
    base = p.source_sprite or p.sprite
    size = (round(p.sprite_width * zoom), round(p.sprite_height * zoom))
    return pygame.transform.smoothscale(base, size), (p.sprite_width, p.sprite_height)


def lightmap(room, night):
    when = 'night' if night else 'day'
    base = (34, 34, 52) if night else (150, 138, 124)
    lm = pygame.Surface((ROOM_W, ROOM_H))
    lm.fill(base)
    # radial lights and cones (daylight through an opening, spreading and fading), at a quarter size
    q = 4
    radial = pygame.Surface((ROOM_W // q + 1, ROOM_H // q + 1))
    lights = [l for l in room.lights if l[0] == 'radial' and l[4] == when]
    cones = [l for l in room.lights if l[0] == 'cone' and l[6] == when]
    for y in range(radial.get_height()):
        for x in range(radial.get_width()):
            r = g = b = 0.0
            for _, (left, right, y0), way, length, spread, col, _w in cones:
                t = (y * q - y0) * way / length
                if 0 <= t < 1:
                    mid, half = (left + right) / 2, (right - left) / 2 + spread * t
                    across = abs(x * q - mid) / half
                    edge = max(0.0, min(1.0, (1.15 - across) / 0.45))
                    f = (1 - t) ** 1.4 * edge * min(1.0, t * 6 + 0.4)
                    r += col[0] * f
                    g += col[1] * f
                    b += col[2] * f
            for _, (lx, ly), rad, col, _w in lights:
                d = math.hypot(x * q - lx, (y * q - ly) * 1.25)
                if d < rad:
                    f = (1 - d / rad) ** 1.7
                    r += col[0] * f
                    g += col[1] * f
                    b += col[2] * f
            radial.set_at((x, y), (min(255, round(r)), min(255, round(g)), min(255, round(b))))
    lm.blit(pygame.transform.smoothscale(radial, (ROOM_W, ROOM_H)), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    return lm


def render(zoom, night, player_at=(X0 + 226, FY0 + 136)):
    pygame.init()
    pygame.display.set_mode((1, 1))
    room = Room()
    sw, sh = round(ROOM_W * zoom), round(ROOM_H * zoom)
    scene = pygame.Surface((sw, sh))
    scene.fill((0, 0, 0))

    def put(surface, pos):
        w, h = surface.get_size()
        scaled = pygame.transform.scale(surface, (round(w * zoom), round(h * zoom)))
        scene.blit(scaled, (round(pos[0] * zoom), round(pos[1] * zoom)))

    # the sky behind the window openings
    for rect in room.sky:
        sky = pygame.Surface(rect.size)
        for y in range(rect.height):
            t = y / rect.height
            col = (20 + 14 * t, 28 + 16 * t, 58 + 10 * t) if night else (176 + 30 * t, 198 + 16 * t, 214 + 4 * t)
            pygame.draw.line(sky, col, (0, y), (rect.width, y))
        if night:
            sky.set_at((5, 6), (220, 220, 200))
            sky.set_at((15, 15), (160, 160, 150))
        else:
            for x in range(rect.width):                  # the far field's edge
                pygame.draw.line(sky, (128, 150, 92), (x, rect.height - 6 - (x % 7 == 0)), (x, rect.height))
        room.glow.append((sky, rect.topleft))
        put(sky, rect.topleft)

    for surface, pos in room.flat:
        put(surface, pos)
    frame, (pw, ph) = player_frame(zoom)
    queue = list(room.sorted)
    queue.append((player_at[1], None, (player_at[0] - pw / 2, player_at[1] - ph)))
    shadow = pygame.Surface((pw, 8), pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, (0, 0, 0, 70), shadow.get_rect())
    put(shadow, (player_at[0] - pw / 2, player_at[1] - 5))
    for sort_y, surface, pos in sorted(queue, key=lambda e: e[0]):
        if surface is None:
            scene.blit(frame, (round(pos[0] * zoom), round(pos[1] * zoom)))
        else:
            put(surface, pos)
    for surface, pos in room.over:
        put(surface, pos)

    # the way out fades into the dark
    fade = pygame.Surface((round(DOOR[1] * zoom), round((T + CAP) * zoom)), pygame.SRCALPHA)
    for y in range(fade.get_height()):
        a = max(0, min(255, round(255 * (y / fade.get_height()) ** 0.8)))
        pygame.draw.line(fade, (0, 0, 0, a), (0, y), (fade.get_width(), y))
    scene.blit(fade, (round((X0 + DOOR[0]) * zoom), round((FY1 + 4) * zoom)))

    light = pygame.transform.smoothscale(lightmap(room, night), (sw, sh))
    scene.blit(light, (0, 0), special_flags=pygame.BLEND_RGB_MULT)

    # what gives light is not darkened: the fire, the sky, the candle by night
    for surface, pos in room.glow:
        put(surface, pos)
    if night:
        cx, cy = room.candle
        put(_candle_flame(), (cx - 1, cy - 4))
    _add_glow(scene, zoom, (HEARTH[0], HEARTH[1] - 14), 26, (90, 46, 12))
    if night:
        _add_glow(scene, zoom, room.candle, 10, (80, 50, 16))

    out = pygame.Surface(FRAME)
    out.fill((0, 0, 0))
    out.blit(scene, ((FRAME[0] - sw) // 2, (FRAME[1] - sh) // 2))
    return out


def _candle_flame():
    s = pygame.Surface((3, 5), pygame.SRCALPHA)
    for (x, y, c) in ((1, 0, (255, 220, 140)), (1, 1, (255, 200, 90)), (0, 2, (240, 150, 50)),
                      (1, 2, (255, 240, 180)), (2, 2, (240, 150, 50)), (1, 3, (250, 180, 70))):
        s.set_at((x, y), c)
    return s


def _add_glow(scene, zoom, centre, radius, colour):
    size = round(radius * 2 * zoom)
    g = pygame.Surface((size, size))
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - size / 2, y - size / 2) / (size / 2)
            f = max(0.0, 1 - d) ** 2
            g.set_at((x, y), tuple(round(c * f) for c in colour))
    scene.blit(g, (round(centre[0] * zoom - size / 2), round(centre[1] * zoom - size / 2)),
               special_flags=pygame.BLEND_RGB_ADD)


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
    times = [False, True]
    if args.night:
        times = [True]
    elif args.day:
        times = [False]
    for zoom in args.zoom or [2.0, 1.75]:
        for night in times:
            picture = render(zoom, night)
            name = f"farmhouse_{'night' if night else 'day'}_z{zoom:g}.png"
            pygame.image.save(picture, os.path.join(out_dir, name))
            print(os.path.join(out_dir, name))


if __name__ == '__main__':
    main()
