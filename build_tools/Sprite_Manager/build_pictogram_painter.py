"""Paints the sidebar's "Build" pictogram, a hammer and a saw, by code.

The other pictograms (``assets/pictures/pictogram_*_100.png``) are a cream tile
in a thin dark-brown frame with a dark glyph; this takes the depot's tile, paints
its middle cream and draws the glyph at ``SUPER`` times the size with pygame's
shapes, smoothed down, so its edges are soft as theirs are.

    python build_tools/Sprite_Manager/build_pictogram_painter.py --preview out.png
    python build_tools/Sprite_Manager/build_pictogram_painter.py --write [--variant crossed]

The preview shows every variant at its size and four times larger, beside the
Explore and Town Map pictograms for comparison. Deterministic.
"""
import argparse
import math
import os
import sys
from typing import Callable, Dict, List, Tuple

import pygame

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PICTURES = os.path.join(ROOT, "assets", "pictures")
OUT_NAME = "pictogram_build_100.png"
SIZE = (100, 50)
SUPER = 4
INK = (77, 55, 35)
CREAM = (237, 231, 206)
#: The tile's middle painted cream, inside its frame (1x pixels)
INNER = pygame.Rect(5, 2, 90, 46)

Point = Tuple[float, float]


def _axis(start: Point, end: Point):
    """A function placing (along, across) on the line start->end, and its length."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux

    def at(a: float, b: float) -> Point:
        return start[0] + ux * a + nx * b, start[1] + uy * a + ny * b
    return at, length


def draw_saw(surface: pygame.Surface, tip: Point, butt: Point, teeth_side: int = 1, scale: float = 1.0) -> None:
    """A handsaw from the blade's tip to the back of its handle; teeth on the ``teeth_side`` (+1/-1).

    Points are in the 1x picture's pixels; it is drawn ``SUPER`` times larger.
    """
    S = SUPER
    at1, length = _axis(tip, butt)

    def at(a: float, b: float) -> Point:
        x, y = at1(a, b)
        return x * S, y * S
    k = scale
    side = teeth_side
    handle_len = 12 * k
    blade_end = length - handle_len
    narrow, wide = 1.6 * k, 5.0 * k
    back = -side * 1.2 * k
    # The blade: a straight back, the toothed edge widening towards the handle
    pygame.draw.polygon(surface, INK, [at(0, back), at(blade_end + 1, back),
                                       at(blade_end + 1, side * wide), at(0, side * narrow)])
    pitch = 3.2 * k
    count = max(1, int(blade_end / pitch))
    for i in range(count):
        a0, a1 = i * blade_end / count, (i + 1) * blade_end / count
        w1 = narrow + (wide - narrow) * a1 / blade_end
        w0 = narrow + (wide - narrow) * a0 / blade_end
        pygame.draw.polygon(surface, INK, [at(a0, side * w0), at(a1, side * w1), at(a1 - 0.35 * (a1 - a0), side * (w1 + 1.8 * k))])
    # The handle: a closed grip with a hole, on the blade's wide end
    h0 = blade_end
    grip = [at(h0, back - side * 1.5 * k), at(h0 + 8 * k, back - side * 2.5 * k), at(length, back - side * 0.5 * k),
            at(length, side * 6 * k), at(length - 2.5 * k, side * 8.5 * k), at(h0, side * 8.5 * k)]
    pygame.draw.polygon(surface, INK, grip)
    hole = [at(h0 + 3.5 * k, back + side * 0.3 * k), at(length - 3.5 * k, back - side * 0.2 * k),
            at(length - 3 * k, side * 4.5 * k), at(h0 + 4 * k, side * 5.2 * k)]
    pygame.draw.polygon(surface, CREAM, hole)


def draw_hammer(surface: pygame.Surface, foot: Point, top: Point, claw_side: int = 1, scale: float = 1.0) -> None:
    """A claw hammer, its handle from ``foot`` to ``top`` (1x pixels) and the head across the top."""
    S = SUPER
    at1, length = _axis(foot, top)

    def at(a: float, b: float) -> Point:
        x, y = at1(a, b)
        return x * S, y * S
    k = scale
    c = claw_side
    pygame.draw.polygon(surface, INK, [at(0, -1.9 * k), at(length - 3 * k, -1.4 * k),
                                       at(length - 3 * k, 1.4 * k), at(0, 1.9 * k)])
    pygame.draw.circle(surface, INK, at(0, 0), 1.9 * k * S)
    # The head: a square-faced poll on one side, the claw curving back on the other
    top_a = length
    pygame.draw.polygon(surface, INK, [at(top_a - 5 * k, -c * 8 * k), at(top_a, -c * 8 * k),
                                       at(top_a, c * 2 * k), at(top_a - 5 * k, c * 2 * k)])
    pygame.draw.polygon(surface, INK, [at(top_a - 6 * k, -c * 8 * k), at(top_a + 1 * k, -c * 8 * k),
                                       at(top_a + 1 * k, -c * 10.5 * k), at(top_a - 6 * k, -c * 10.5 * k)])
    pygame.draw.polygon(surface, INK, [at(top_a - 5 * k, c * 2 * k), at(top_a, c * 2 * k), at(top_a - 2.5 * k, c * 7 * k),
                                       at(top_a - 6.5 * k, c * 10 * k), at(top_a - 4.5 * k, c * 6 * k)])


def _crossed(surface: pygame.Surface) -> None:
    """The hammer and the saw crossed, as the politics' spears are."""
    draw_saw(surface, (27, 7), (73, 43), teeth_side=-1)
    draw_hammer(surface, (29, 44), (67, 11), claw_side=-1)


def _crossed_flat(surface: pygame.Surface) -> None:
    """Crossed flatter and wider, the tools nearer level."""
    draw_saw(surface, (18, 13), (80, 41), teeth_side=-1)
    draw_hammer(surface, (24, 43), (74, 13), claw_side=-1)


def _on_beam(surface: pygame.Surface) -> None:
    """Crossed over a squared beam, as on a carpenter's bench."""
    S = SUPER
    draw_saw(surface, (30, 5), (69, 37), teeth_side=-1, scale=0.9)
    draw_hammer(surface, (32, 38), (65, 9), claw_side=-1, scale=0.9)
    pygame.draw.rect(surface, INK, pygame.Rect(20 * S, 38 * S, 60 * S, 6 * S))
    for x in (27, 47, 66):
        pygame.draw.line(surface, CREAM, (x * S, 40 * S), ((x + 7) * S, 40 * S), S)


VARIANTS: Dict[str, Callable[[pygame.Surface], None]] = {
    "crossed": _crossed,
    "crossed_flat": _crossed_flat,
    "on_beam": _on_beam,
}


def paint(variant: str = "crossed") -> pygame.Surface:
    """The pictogram, 100 x 50."""
    tile = pygame.image.load(os.path.join(PICTURES, "pictogram_depot_100.png")).convert_alpha()
    tile.fill(CREAM, INNER)
    big = pygame.Surface((SIZE[0] * SUPER, SIZE[1] * SUPER), pygame.SRCALPHA)
    VARIANTS[variant](big)
    tile.blit(pygame.transform.smoothscale(big, SIZE), (0, 0))
    return tile


def preview(path: str) -> None:
    others = [pygame.image.load(os.path.join(PICTURES, f"pictogram_{n}_100.png")).convert_alpha()
              for n in ("explore", "town_map")]
    tiles: List[pygame.Surface] = [paint(v) for v in VARIANTS]
    gap = 12
    width = gap + (SIZE[0] * 4 + gap) * len(tiles)
    height = gap * 3 + SIZE[1] * 4 + SIZE[1] * 3 + 40
    sheet = pygame.Surface((width, height))
    sheet.fill((205, 205, 205))
    font = pygame.font.SysFont("arial", 18)
    for i, (name, tile) in enumerate(zip(VARIANTS, tiles)):
        x = gap + i * (SIZE[0] * 4 + gap)
        sheet.blit(font.render(name, True, (20, 20, 20)), (x, 4))
        sheet.blit(pygame.transform.scale(tile, (SIZE[0] * 4, SIZE[1] * 4)), (x, 26))
        # At its size, in a column of the sidebar as the game has it
        column_y = 26 + SIZE[1] * 4 + gap
        for j, pic in enumerate([others[0], tile, others[1]]):
            sheet.blit(pic, (x, column_y + j * (SIZE[1] + 4)))
    pygame.image.save(sheet, path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--preview", metavar="PNG")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--variant", default="crossed", choices=sorted(VARIANTS))
    args = parser.parse_args()
    pygame.init()
    pygame.display.set_mode((1, 1), pygame.HIDDEN)
    if args.preview:
        preview(args.preview)
        print(f"preview written to {args.preview}")
    if args.write:
        path = os.path.join(PICTURES, OUT_NAME)
        pygame.image.save(paint(args.variant), path)
        print(f"written {path}")
    if not args.preview and not args.write:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
