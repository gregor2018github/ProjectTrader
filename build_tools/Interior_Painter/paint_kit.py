"""The small helpers every interior painter shares.

Colour is a palette colour times a shade (light from the upper left, as on the map), every random draw
comes from a random.Random seeded by a name (`rng`), so painting again gives the same picture, and a
piece of furniture gets a dark outline round its opaque pixels (`outlined`), as the map's sprites have.
"""

import math
import os
import random
import zlib

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import pygame

T = 32                      # a tile, in world pixels; interiors are painted one art pixel to a world pixel
INK = (34, 24, 18)          # the outline round furniture


def rng(*names) -> random.Random:
    return random.Random(zlib.crc32('/'.join(str(n) for n in names).encode()))


def shade(colour, k):
    return tuple(max(0, min(255, round(v * k))) for v in colour[:3])


def mix(a, b, t):
    return tuple(max(0, min(255, round(x + (y - x) * t))) for x, y in zip(a[:3], b[:3]))


def jitter(colour, r, spread=4):
    """A little warmer or cooler, never another colour."""
    warm = r.uniform(-spread, spread)
    return tuple(max(0, min(255, round(v + d))) for v, d in zip(colour, (warm, warm * 0.6, -warm * 0.4)))


def speckle(colour, r, dark=0.06, light=0.04):
    roll = r.random()
    if roll < dark:
        return shade(colour, 0.9)
    if roll < dark + light:
        return shade(colour, 1.07)
    return colour


class Canvas:
    """A see-through surface painted pixel by pixel."""

    def __init__(self, w, h):
        self.surface = pygame.Surface((w, h), pygame.SRCALPHA)
        self.w, self.h = w, h

    def put(self, x, y, colour, alpha=255):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.surface.set_at((int(x), int(y)), (*colour[:3], alpha))

    def get(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.surface.get_at((int(x), int(y)))
        return None

    def opaque(self, x, y):
        p = self.get(x, y)
        return p is not None and p.a > 0

    def darken(self, x, y, k):
        p = self.get(x, y)
        if p is not None and p.a:
            self.surface.set_at((int(x), int(y)), (*shade(p[:3], k), p.a))

    def rect(self, x0, y0, w, h, colour, r=None, grain=None, lit=True):
        """A block of one material: lit top row and left column, shaded bottom and right,
        `grain` 'h' or 'v' streaks along it (wood), speckled when `r` is given."""
        streaks = {}
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                c = colour
                if grain and r:
                    key = y if grain == 'h' else x
                    if key not in streaks:
                        streaks[key] = r.choice((1.0, 1.0, 0.94, 1.04, 0.9))
                    c = shade(c, streaks[key])
                if lit:
                    if y == y0:
                        c = shade(c, 1.14)
                    elif y == y0 + h - 1:
                        c = shade(c, 0.8)
                    if x == x0:
                        c = shade(c, 1.06)
                    elif x == x0 + w - 1:
                        c = shade(c, 0.86)
                if r:
                    c = speckle(c, r, 0.04, 0.02)
                self.put(x, y, c)

    def ellipse(self, cx, cy, rx, ry, colour, r=None, lit=True):
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                d = ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2
                if d <= 1.0:
                    c = colour
                    if lit:
                        # brighter towards the upper left, darker to the lower right
                        k = 1.0 + 0.16 * (-(x - cx) / rx - (y - cy) / ry) * 0.5
                        c = shade(c, k)
                    if r:
                        c = speckle(c, r)
                    self.put(x, y, c)

    def line(self, x0, y0, x1, y1, colour, width=1):
        n = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) * 2))
        for i in range(n + 1):
            t = i / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            for dx in range(width):
                for dy in range(width):
                    self.put(round(x - width / 2 + dx), round(y - width / 2 + dy), colour)


def outlined(surface, colour=INK):
    """The surface with a one-pixel dark line round its opaque pixels (it grows by one on each side)."""
    w, h = surface.get_size()
    padded = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
    padded.blit(surface, (1, 1))
    inside = pygame.mask.from_surface(padded, 127)
    grown = pygame.mask.Mask(padded.get_size())
    for off in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
        grown.draw(inside, off)
    grown.erase(inside, (0, 0))
    ring = grown.to_surface(setcolor=(*colour, 255), unsetcolor=(0, 0, 0, 0))
    padded.blit(ring, (0, 0))
    return padded


class Noise:
    """Smooth value noise repeating every `period` pixels, so a tile painted with it is seamless."""

    def __init__(self, seed, period, cells):
        r = rng('noise', seed)
        self.cells = cells
        self.step = period / cells
        self.grid = [[r.random() for _ in range(cells)] for _ in range(cells)]

    def at(self, x, y):
        gx, gy = x / self.step, y / self.step
        i, j = int(math.floor(gx)), int(math.floor(gy))
        fx, fy = gx - i, gy - j
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        n = self.cells
        g = self.grid
        a, b = g[j % n][i % n], g[j % n][(i + 1) % n]
        c, d = g[(j + 1) % n][i % n], g[(j + 1) % n][(i + 1) % n]
        return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy
