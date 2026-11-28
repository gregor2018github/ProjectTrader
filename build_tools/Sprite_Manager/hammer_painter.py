"""Paints the building hammer, the player's tool for raising what they planned on their farm, by code.

Pixel art like the goods' icons (``assets/pictures/<good>_icon.png``): drawn on
a ``GRID`` square, one pixel at a time, then blown up ``SCALE`` times without
smoothing, with a dark outline round it. It lies across the picture, its oak
handle from the bottom left up to the iron head at the top right: a leather
wrapped grip at the butt, iron straps (langets) riveted down the handle under
the head, a wedge showing on its top, a flared striking face pointing down to
the right and a split claw curling back on the other side. Every pixel is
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
WOOD = ((214, 160, 98), (176, 122, 70), (128, 84, 46))
LEATHER = ((128, 82, 54), (98, 60, 40), (70, 42, 28))
IRON = ((214, 218, 224), (158, 164, 174), (100, 106, 118))
STRAP = ((170, 172, 178), (122, 126, 136), (84, 88, 98))
RIVET: Colour = (232, 228, 214)

#: The handle's butt and its top, in grid pixels; the head sits across its top
BUTT = (3.5, 29.5)
TOP = (21.5, 11.5)


def _axes():
    ux, uy = TOP[0] - BUTT[0], TOP[1] - BUTT[1]
    length = math.hypot(ux, uy)
    ux, uy = ux / length, uy / length
    # Across the handle: to the bottom right, the way the striking face points
    return (ux, uy), (-uy, ux), length


def _part(a: float, b: float, length: float) -> Optional[Tuple[str, int]]:
    """What lies at `a` along the handle from its butt and `b` across it (+ towards the face): the
    material and its tone (0 lit, 1 middle, 2 shaded), or None. The light falls from the top: on the
    head's top (+a) and the handle's claw side (-b)."""
    head = length - 1.0                       # the head's middle, along the handle
    # The head: an iron bar across the handle's top, a little thicker towards the face
    if -2.7 <= a - head <= 2.7 and -3.0 <= b <= 5.5:
        return "iron", 0 if a - head > 1.3 else 2 if a - head < -1.4 else 1
    # The striking face: flared, wider than the head, its polished end bright
    if -3.6 <= a - head <= 3.6 and 5.5 < b <= 9.0:
        if b > 8.0:
            return "iron", 0
        return "iron", 0 if a - head > 2.0 else 2 if a - head < -2.0 else 1
    # The claw: curling back towards the butt, narrowing, split down its middle
    if -10.5 <= b < -3.0:
        reach = -b - 3.0                      # 0 at the head, 7.5 at the tip
        middle = head - 0.10 * reach ** 1.75
        half = 2.8 - 0.25 * reach
        if abs(a - middle) <= half:
            if 2.5 < reach < 7.0 and abs(a - middle) < 0.4:
                return "split", 0
            return "iron", 0 if a - middle > 0.6 else 2 if a - middle < -0.6 else 1
        return None
    # Iron straps riveted down the handle under the head, a little wider than it
    if head - 7.5 <= a < head - 2.7 and abs(b) <= 2.2:
        if abs(b) <= 0.7 and abs(a - (head - 5.2)) < 0.7:
            return "rivet", 0
        return "strap", 0 if b < -0.8 else 2 if b > 0.8 else 1
    # The handle, a knob at the butt, the grip wrapped in leather
    width = 2.1 if a < 2.0 else 1.6
    if -0.8 <= a < head - 2.7 and abs(b) <= width:
        tone = 0 if b < -0.6 else 2 if b > 0.6 else 1
        if 2.0 <= a <= 10.0:
            band = (a - 2.0) % 2.5
            return "leather", 2 if band < 0.8 else tone
        return "wood", tone
    return None


def paint_grid() -> pygame.Surface:
    """The hammer at its own size, GRID square, with its outline."""
    (ux, uy), (vx, vy), length = _axes()
    palette: Dict[str, Tuple[Colour, Colour, Colour]] = {
        "wood": WOOD, "wedge": (WOOD[0], WOOD[0], WOOD[0]), "leather": LEATHER, "iron": IRON, "strap": STRAP,
        "split": (OUTLINE, OUTLINE, OUTLINE), "rivet": (RIVET, RIVET, RIVET),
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
