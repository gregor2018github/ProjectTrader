"""Paints the felling axe, the player's tool for cutting down the trees on their land, by code.

Pixel art like the building hammer (``hammer_painter.py``) and the goods'
icons: drawn on a ``GRID`` square, one pixel at a time, then blown up
``SCALE`` times without smoothing, with a dark outline round it. A long ash
handle runs from the bottom right up to the top left, lit along its upper
side, with a leather-wound grip at its butt and a swell at its very end; at
its top sits a bearded iron head, dark at the socket, its blade reaching out
to the upper left with a bright honed edge. Every pixel is worked out from
where it lies along the handle and across it, so the slanted edges stay clean.

    python build_tools/Sprite_Manager/axe_painter.py --preview out.png
    python build_tools/Sprite_Manager/axe_painter.py --write

Writes ``assets/pictures/tool_felling_axe.png`` (the inventory's picture and,
scaled down, the mouse pointer while the axe is in hand; ``cursor.py``'s
``_AXE_EDGE`` is where the edge is in it). Deterministic.
"""
import argparse
import math
import os
from typing import Dict, Optional, Tuple

import pygame

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PICTURES = os.path.join(ROOT, "assets", "pictures")
OUT_NAME = "tool_felling_axe.png"
GRID = 32
SCALE = 4

Colour = Tuple[int, int, int]
OUTLINE: Colour = (34, 26, 22)
#: Each material in three tones: lit, middle, shaded
HANDLE = ((214, 164, 102), (172, 122, 68), (126, 86, 46))
GRIP = ((126, 84, 52), (96, 62, 38), (68, 44, 28))
IRON = ((176, 180, 190), (126, 130, 140), (80, 82, 92))
EDGE = ((248, 250, 252), (222, 226, 232), (196, 200, 208))

#: The handle's butt and its top, in grid pixels: the head sits across its top
BUTT = (28.5, 29.0)
TOP = (8.0, 6.5)


def _axes():
    ux, uy = TOP[0] - BUTT[0], TOP[1] - BUTT[1]
    length = math.hypot(ux, uy)
    ux, uy = ux / length, uy / length
    # Across the handle, to the lower left: the side the blade reaches out to is -b, the upper left
    return (ux, uy), (-uy, ux), length


def _part(a: float, b: float, length: float) -> Optional[Tuple[str, int]]:
    """What lies at `a` along the handle from its butt and `b` across it: the material and its tone (0 lit,
    1 middle, 2 shaded), or None. The light falls from the top, on the handle's upper side (+b)."""
    head = length - 2.5                    # the socket's middle, along the handle
    along = a - head
    # The socket round the handle's top, and a little poll on the far side
    if abs(along) <= 2.6 and -2.0 <= b <= 3.4:
        return "iron", 2 if b > 2.2 else 1 if along < 0 else 0
    # The blade, reaching out across the handle to -b, flaring both ways along it towards its curved edge
    if b < -1.8:
        reach = -b - 1.8                   # how far out from the socket
        if reach <= 9.5:
            half = 2.2 + reach * 0.42      # it flares
            # The beard hangs down along the handle (towards the butt) more than it rises
            low, high = -half - reach * 0.25, half * 0.85
            if low <= along <= high:
                edge = 9.5 - math.sqrt(max(0.0, 1.0 - ((along - (low + high) / 2) / ((high - low) / 2 + 0.6)) ** 2)) * 1.6
                if reach > edge + 0.4:
                    return None
                if reach > edge - 1.1:
                    return "edge", 0 if along > 0 else 1
                return "iron", 0 if along > (low + high) / 2 + 1 else 2 if along < low + 1.4 else 1
    # The handle: a swell at the butt, a leather-wound grip above it, then the ash
    if -0.6 <= a < head - 2.6:
        width = 2.1 if a < 1.6 else 1.7
        if abs(b) <= width:
            tone = 0 if b > 0.5 else 2 if b < -0.6 else 1
            if a < 1.6:
                return "handle", tone
            if a < 7.5:
                return "grip", 0 if (int(a * 1.4) % 2 == 0 and tone != 2) else tone
            return "handle", tone
    return None


def paint_grid() -> pygame.Surface:
    """The axe at its own size, GRID square, with its outline."""
    (ux, uy), (vx, vy), length = _axes()
    palette: Dict[str, Tuple[Colour, Colour, Colour]] = {"handle": HANDLE, "grip": GRIP, "iron": IRON, "edge": EDGE}
    surface = pygame.Surface((GRID, GRID), pygame.SRCALPHA)
    for y in range(GRID):
        for x in range(GRID):
            px, py = x + 0.5 - BUTT[0], y + 0.5 - BUTT[1]
            part = _part(px * ux + py * uy, px * vx + py * vy, length)
            if part is not None:
                name, tone = part
                surface.set_at((x, y), (*palette[name][tone], 255))
    solid = {(x, y) for y in range(GRID) for x in range(GRID) if surface.get_at((x, y)).a}
    for y in range(GRID):
        for x in range(GRID):
            if (x, y) not in solid and any((x + dx, y + dy) in solid for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                surface.set_at((x, y), (*OUTLINE, 255))
    return surface


def paint() -> pygame.Surface:
    """The axe's picture: the grid blown up SCALE times without smoothing."""
    return pygame.transform.scale(paint_grid(), (GRID * SCALE, GRID * SCALE))


def preview(path: str) -> None:
    axe = paint()
    others = [n for n in ("tool_building_hammer.png", "tools_icon.png", "wood_icon.png")
              if os.path.exists(os.path.join(PICTURES, n))]
    pictures = [axe] + [pygame.image.load(os.path.join(PICTURES, n)) for n in others]
    pictures = [pygame.transform.smoothscale(p, (128, 128)) if p.get_width() != 128 else p for p in pictures]
    pad = 16
    width = pad + sum(p.get_width() + pad for p in pictures) + 256 + pad + 3 * (60 + pad)
    sheet = pygame.Surface((width, 300))
    sheet.fill((237, 231, 206))
    x = pad
    for picture in pictures:
        sheet.blit(picture, (x, pad))
        x += picture.get_width() + pad
    sheet.blit(pygame.transform.scale(axe, (256, 256)), (x, pad))
    x += 256 + pad
    for size in (60, 44, 32):
        pygame.draw.rect(sheet, (245, 235, 210), (x, pad, 60, 60))
        pygame.draw.rect(sheet, (90, 60, 40), (x, pad, 60, 60), 2)
        small = pygame.transform.smoothscale(axe, (size, size))
        sheet.blit(small, small.get_rect(center=(x + 30, pad + 30)))
        x += 60 + pad
    pygame.image.save(sheet, path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--preview", help="write a comparison sheet to this PNG")
    parser.add_argument("--write", action="store_true", help=f"write assets/pictures/{OUT_NAME}")
    args = parser.parse_args()
    pygame.init()
    if args.preview:
        preview(args.preview)
        print("preview:", args.preview)
    if args.write:
        out = os.path.join(PICTURES, OUT_NAME)
        pygame.image.save(paint(), out)
        print("wrote", out)


if __name__ == "__main__":
    main()
