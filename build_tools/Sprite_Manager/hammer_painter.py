"""Paints the building hammer, the player's tool for raising what they planned on their farm, by code.

Pixel art like the goods' icons (``assets/pictures/<good>_icon.png``): drawn on
a ``GRID`` square, one pixel at a time, then blown up ``SCALE`` times without
smoothing, with a dark outline round it. It is a carpenter's wooden mallet
(a beetle), lying across the picture: a long handle of grey-green weathered
wood with a darker worn grip and a wooden knob at its butt, from the bottom
left up to the big head at the top right, a block of three planks pegged
together, their seams dark and their end grain showing at both striking ends,
the handle's end poking out through its top as a peg. Every pixel is
worked out from where it lies along the handle and across it, so the slanted
edges stay clean.

    python build_tools/Sprite_Manager/hammer_painter.py --preview out.png
    python build_tools/Sprite_Manager/hammer_painter.py --write

Writes ``assets/pictures/tool_building_hammer.png`` (the inventory's picture and,
scaled down, the mouse pointer while the hammer is in hand). Deterministic.
"""
import argparse
import math
import os
from typing import Dict, Optional, Tuple

import pygame

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PICTURES = os.path.join(ROOT, "assets", "pictures")
OUT_NAME = "tool_building_hammer.png"
GRID = 32
SCALE = 4

Colour = Tuple[int, int, int]
OUTLINE: Colour = (38, 26, 20)
#: Each material in three tones: lit, middle, shaded
#: The head's planks, their end grain and the seams between them
PLANK = ((196, 150, 96), (158, 114, 68), (112, 78, 44))
END_GRAIN = ((214, 178, 126), (184, 146, 96), (140, 104, 64))
SEAM: Colour = (74, 50, 30)
#: The handle: weathered grey-green wood, a darker worn grip, a knob of plain wood at the butt
HANDLE = ((150, 162, 118), (112, 124, 88), (78, 88, 62))
GRIP = ((120, 128, 92), (90, 98, 70), (62, 68, 48))
KNOB = ((176, 134, 84), (140, 100, 60), (100, 70, 40))

#: The handle's butt and its top, in grid pixels; the head sits across its top
BUTT = (3.0, 30.0)
TOP = (24.0, 10.0)


def _axes():
    ux, uy = TOP[0] - BUTT[0], TOP[1] - BUTT[1]
    length = math.hypot(ux, uy)
    ux, uy = ux / length, uy / length
    # Across the handle: to the bottom right, the way the head's striking end points
    return (ux, uy), (-uy, ux), length


def _part(a: float, b: float, length: float) -> Optional[Tuple[str, int]]:
    """What lies at `a` along the handle from its butt and `b` across it: the material and its tone (0 lit,
    1 middle, 2 shaded), or None. The light falls from the top: on the head's top (+a) and the handle's
    upper side (-b)."""
    head = length - 3.5                       # the head's middle, along the handle
    along = a - head
    # The peg: the handle's end poking out through the head's top
    if 4.6 < along <= 6.6 and abs(b) <= 1.0:
        return "knob", 0 if b < -0.3 else 1
    # The head: a block of three planks across the handle's top, its striking ends showing end grain
    if abs(along) <= 4.6 and abs(b) <= 8.6:
        if abs(abs(along) - 1.55) < 0.45:
            return "seam", 0
        if abs(b) > 7.4:
            return "end", 0 if along > 1.5 else 2 if along < -1.5 else 1
        plank_top = along > 1.55 and along > 3.9 or (-1.55 < along <= 1.55 and along > 0.9) or             (along <= -1.55 and along > -2.2)
        plank_bottom = along < -3.9 or (-1.55 < along <= 1.55 and along < -0.9) or (1.55 < along < 2.2)
        return "plank", 0 if plank_top else 2 if plank_bottom else 1
    # The handle, a knob of plain wood at the butt and a worn grip above it
    if -0.8 <= a < head - 4.6:
        if a < 2.0:
            if abs(b) <= 2.1:
                return "knob", 0 if b < -0.7 else 2 if b > 0.7 else 1
            return None
        if abs(b) <= 1.55:
            tone = 0 if b < -0.6 else 2 if b > 0.6 else 1
            return ("grip" if a <= 9.0 else "handle"), tone
    return None


def paint_grid() -> pygame.Surface:
    """The hammer at its own size, GRID square, with its outline."""
    (ux, uy), (vx, vy), length = _axes()
    palette: Dict[str, Tuple[Colour, Colour, Colour]] = {
        "plank": PLANK, "end": END_GRAIN, "seam": (SEAM, SEAM, SEAM), "handle": HANDLE, "grip": GRIP,
        "knob": KNOB,
    }
    surface = pygame.Surface((GRID, GRID), pygame.SRCALPHA)
    for y in range(GRID):
        for x in range(GRID):
            px, py = x + 0.5 - BUTT[0], y + 0.5 - BUTT[1]
            part = _part(px * ux + py * uy, px * vx + py * vy, length)
            if part is not None:
                name, tone = part
                surface.set_at((x, y), (*palette[name][tone], 255))
    # A dark outline round it, as the goods' icons have
    solid = {(x, y) for y in range(GRID) for x in range(GRID) if surface.get_at((x, y)).a}
    for y in range(GRID):
        for x in range(GRID):
            if (x, y) not in solid and any((x + dx, y + dy) in solid for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                surface.set_at((x, y), (*OUTLINE, 255))
    return surface


def paint() -> pygame.Surface:
    """The hammer's picture: the grid blown up SCALE times without smoothing."""
    return pygame.transform.scale(paint_grid(), (GRID * SCALE, GRID * SCALE))


def preview(path: str) -> None:
    hammer = paint()
    others = [n for n in ("tools_icon.png", "eggs_icon.png") if os.path.exists(os.path.join(PICTURES, n))]
    pictures = [hammer] + [pygame.image.load(os.path.join(PICTURES, n)) for n in others]
    pad = 16
    width = pad + sum(p.get_width() + pad for p in pictures) + 256 + pad + 3 * (60 + pad)
    sheet = pygame.Surface((width, 300))
    sheet.fill((237, 231, 206))
    x = pad
    for picture in pictures:
        sheet.blit(picture, (x, pad))
        x += picture.get_width() + pad
    sheet.blit(pygame.transform.scale(hammer, (256, 256)), (x, pad))
    x += 256 + pad
    for size in (60, 44, 32):          # an inventory slot's, its picture, the pointer's
        pygame.draw.rect(sheet, (245, 235, 210), (x, pad, 60, 60))
        pygame.draw.rect(sheet, (90, 60, 40), (x, pad, 60, 60), 2)
        small = pygame.transform.smoothscale(hammer, (size, size))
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
