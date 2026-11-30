"""Paints the wooden bucket, the player's tool for carrying water, by code: empty and full.

Pixel art like the felling axe (``axe_painter.py``) and the building hammer:
drawn on a ``GRID`` square, one pixel at a time, then blown up ``SCALE`` times
without smoothing, with a dark outline round it. A coopered bucket seen a
little from above: its staves lit on the left and shaded on the right, with a
darker seam between each, two iron hoops round it, an iron bail over it on
two ears, and its open top an ellipse. Empty, the inside is the staves' dark
wood down to the bottom; full, it is water to the brim, blue with a sky
streak and glints, and a drop running down the side, so it reads as full at
a glance. Every pixel is worked out from where it lies on the bucket's
cylinder, so the curves stay clean.

    python build_tools/Sprite_Manager/bucket_painter.py --preview out.png
    python build_tools/Sprite_Manager/bucket_painter.py --write

Writes ``assets/pictures/tool_bucket.png`` and ``tool_bucket_full.png`` (the
inventory's pictures and, scaled down, the mouse pointer while the bucket is
in hand; ``cursor.py``'s ``_BUCKET_LIP`` is where its pouring lip is in them).
Deterministic.
"""
import argparse
import math
import os
from typing import Dict, Optional, Tuple

import pygame

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PICTURES = os.path.join(ROOT, "assets", "pictures")
OUT_EMPTY = "tool_bucket.png"
OUT_FULL = "tool_bucket_full.png"
GRID = 32
SCALE = 4

Colour = Tuple[int, int, int]
OUTLINE: Colour = (34, 26, 22)
#: Each material in tones from lit to shaded
WOOD = ((206, 156, 96), (176, 126, 72), (142, 98, 54), (108, 72, 40))
SEAM: Colour = (88, 58, 34)
INSIDE = ((92, 62, 38), (70, 46, 28), (54, 36, 22))
IRON = ((150, 154, 164), (104, 108, 118), (70, 72, 82))
WATER = ((176, 220, 244), (96, 158, 210), (62, 118, 176), (44, 88, 146))
GLINT: Colour = (246, 252, 255)

#: The open top: its middle and half-axes, in grid pixels (the rim's outer edge, then the inside)
TOP = (16.0, 11.5)
RIM = (10.0, 3.9)
OPENING = (8.5, 2.9)
#: The body runs from the top's middle down to its bottom's middle; it narrows to BOTTOM_HALF
BOTTOM_Y = 26.6
BOTTOM_HALF = 8.0
#: The hoops, by how far down the body they run (its top's middle), and their half-thickness
HOOPS = (3.0, 11.0)
HOOP_HALF = 0.9
STAVES = 8
#: The bail: an arc over the top on two ears at the rim's sides
BAIL = (10.9, 10.0)
BAIL_THICK = 0.075


def _half_at(y: float) -> float:
    """The body's half-width at a height."""
    t = min(1.0, max(0.0, (y - TOP[1]) / (BOTTOM_Y - TOP[1])))
    return RIM[0] + (BOTTOM_HALF - RIM[0]) * t


def _in_ellipse(dx: float, dy: float, rx: float, ry: float) -> float:
    return (dx / rx) ** 2 + (dy / ry) ** 2


def _part(px: float, py: float, full: bool) -> Optional[Tuple[str, int]]:
    """What lies at a grid point: the material and its tone, or None."""
    dx, dy = px - TOP[0], py - TOP[1]
    # The open top: the rim's ring, and inside it the bucket's inside or the water
    inside = _in_ellipse(dx, dy, *OPENING)
    if inside <= 1.0:
        if full:
            # The far wall shows a sliver above the water; the water lit by a streak of sky
            if dy < -OPENING[1] + 0.9 and abs(dx) < OPENING[0] * 0.8:
                return "inside", 1
            if (round(px), round(py)) in ((12, 11), (18, 12), (19, 12), (20, 12)):
                return "glint", 0
            streak = abs(dy + 0.3 + dx * 0.18)
            if streak < 0.55 and -4.5 < dx < 3.5:
                return "water", 0
            return "water", 1 if dx < 1.5 else 2
        # Empty: the far wall in light, the near one in shadow, the bottom between
        return "inside", 0 if dy < -0.9 else 2 if dy > 0.6 else 1
    if _in_ellipse(dx, dy, *RIM) <= 1.0:
        return "wood", 0 if dx < 2 else 1
    # The body, below the rim's middle: a cylinder narrowing downwards, its bottom an arc
    half = _half_at(py)
    if dy < 0 or abs(dx) > half:
        return _bail(dx, dy)
    u = dx / half
    curve = math.sqrt(max(0.0, 1.0 - u * u))
    if py > BOTTOM_Y + RIM[1] * 0.75 * curve:
        return None
    # The hoops follow the curve round the front
    for down in HOOPS:
        if abs(dy - down - RIM[1] * curve) <= HOOP_HALF:
            return "iron", 0 if dy - down - RIM[1] * curve < 0 else 1 if u < 0.45 else 2
    # The staves: by their angle round the cylinder, a seam between each, lit from the left
    angle = math.asin(max(-1.0, min(1.0, u)))
    position = (angle + math.pi / 2) / math.pi * STAVES
    if abs(position - round(position)) < 0.12 and 0 < round(position) < STAVES:
        return "seam", 0
    tone = 0 if u < -0.45 else 1 if u < 0.15 else 2 if u < 0.65 else 3
    return "wood", tone


def _bail(dx: float, dy: float) -> Optional[Tuple[str, int]]:
    """The iron bail over the top, from ear to ear."""
    if dy > 0.6:
        return None
    r = math.sqrt(_in_ellipse(dx, dy - 0.6, *BAIL))
    if abs(r - 1.0) <= BAIL_THICK:
        return "iron", 0 if dx < 0 else 1
    # The ears it hangs on, either side of the rim
    for side in (-1, 1):
        if abs(dx - side * (RIM[0] + 0.3)) <= 0.9 and -1.2 <= dy <= 1.4:
            return "iron", 1 if side < 0 else 2
    return None


def _drop(x: int, y: int) -> Optional[Tuple[str, int]]:
    """A drop running down the full bucket's side, and one falling from it."""
    drops = {(26, 16): 1, (26, 17): 1, (26, 18): 2, (27, 22): 1, (27, 23): 2}
    if (x, y) in drops:
        return "water", drops[(x, y)]
    if (x, y) == (26, 15):
        return "glint", 0
    return None


def paint_grid(full: bool) -> pygame.Surface:
    """The bucket at its own size, GRID square, with its outline."""
    palette: Dict[str, Tuple[Colour, ...]] = {"wood": WOOD, "seam": (SEAM,), "inside": INSIDE, "iron": IRON,
                                              "water": WATER, "glint": (GLINT,)}
    surface = pygame.Surface((GRID, GRID), pygame.SRCALPHA)
    for y in range(GRID):
        for x in range(GRID):
            part = _part(x + 0.5, y + 0.5, full)
            if part is None and full:
                part = _drop(x, y)
            if part is not None:
                name, tone = part
                surface.set_at((x, y), (*palette[name][tone], 255))
    solid = {(x, y) for y in range(GRID) for x in range(GRID) if surface.get_at((x, y)).a}
    for y in range(GRID):
        for x in range(GRID):
            if (x, y) not in solid and any((x + dx, y + dy) in solid for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                surface.set_at((x, y), (*OUTLINE, 255))
    return surface


def paint(full: bool) -> pygame.Surface:
    """The bucket's picture: the grid blown up SCALE times without smoothing."""
    return pygame.transform.scale(paint_grid(full), (GRID * SCALE, GRID * SCALE))


def preview(path: str) -> None:
    buckets = [paint(False), paint(True)]
    others = [n for n in ("tool_felling_axe.png", "tool_building_hammer.png")
              if os.path.exists(os.path.join(PICTURES, n))]
    pictures = buckets + [pygame.image.load(os.path.join(PICTURES, n)) for n in others]
    pad = 16
    width = pad + sum(p.get_width() + pad for p in pictures) + 2 * (256 + pad) + 6 * (60 + pad)
    sheet = pygame.Surface((width, 300))
    sheet.fill((237, 231, 206))
    x = pad
    for picture in pictures:
        sheet.blit(picture, (x, pad))
        x += picture.get_width() + pad
    for bucket in buckets:
        sheet.blit(pygame.transform.scale(bucket, (256, 256)), (x, pad))
        x += 256 + pad
    for bucket in buckets:
        for size in (60, 44, 32):
            pygame.draw.rect(sheet, (245, 235, 210), (x, pad, 60, 60))
            pygame.draw.rect(sheet, (90, 60, 40), (x, pad, 60, 60), 2)
            small = pygame.transform.smoothscale(bucket, (size, size))
            sheet.blit(small, small.get_rect(center=(x + 30, pad + 30)))
            x += 60 + pad
    pygame.image.save(sheet, path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--preview", help="write a comparison sheet to this PNG")
    parser.add_argument("--write", action="store_true", help=f"write assets/pictures/{OUT_EMPTY} and {OUT_FULL}")
    args = parser.parse_args()
    pygame.init()
    if args.preview:
        preview(args.preview)
        print("preview:", args.preview)
    if args.write:
        for full, name in ((False, OUT_EMPTY), (True, OUT_FULL)):
            out = os.path.join(PICTURES, name)
            pygame.image.save(paint(full), out)
            print("wrote", out)


if __name__ == "__main__":
    main()
