"""The mouse pointer, shown by the system rather than drawn into the frame.

The game draws into a 1760x1064 surface scaled to fit the screen, which on a
wider screen leaves black bars beside it. A pointer blitted into that surface
stops at its edge while the real mouse goes on into the bars, so the pointer is
a system cursor made from the game's own images instead, sized to the scaled
frame so it looks as it would drawn into it. Call ``use()`` with the pointer
wanted every frame; it only changes anything when that differs.
"""
import math
import os
from typing import Optional

import pygame

from src.config.constants import PICTURES_PATH, SCREEN_WIDTH, SCREEN_HEIGHT, SIDEBAR_WIDTH

# Each pointer: its image, its height in the game's 1760x1064 pixels, and where
# its tip is, as a fraction of its size; optionally turned by so many degrees
# (counter-clockwise, about the image's middle)
_HAMMER = os.path.join(PICTURES_PATH, "tool_building_hammer.png")
#: Where the building mallet's striking end is in its picture (build_tools/Sprite_Manager/hammer_painter.py)
_HAMMER_FACE = (0.84, 0.57)
_AXE = os.path.join(PICTURES_PATH, "tool_felling_axe.png")
#: Where the felling axe's edge is in its picture (build_tools/Sprite_Manager/axe_painter.py)
_AXE_EDGE = (0.06, 0.5)
_BUCKET = os.path.join(PICTURES_PATH, "tool_bucket.png")
_BUCKET_FULL = os.path.join(PICTURES_PATH, "tool_bucket_full.png")
#: Where the bucket's pouring lip, the left of its rim, is in its pictures (build_tools/Sprite_Manager/bucket_painter.py)
_BUCKET_LIP = (0.19, 0.36)
_POINTERS = {
    "hand": (os.path.join(PICTURES_PATH, "cursor_1.png"), 41, (0.0, 0.0)),
    "quill": (os.path.join(PICTURES_PATH, "contracts", "cursor_quill.png"), 80, (0.0, 1.0)),
    # The building hammer in hand, and swung down on a stroke (its face stays on the point struck)
    "hammer": (_HAMMER, 46, _HAMMER_FACE),
    "hammer_strike": (_HAMMER, 46, _HAMMER_FACE, -28),
    # The felling axe in hand, and swung down as a blow lands (its edge stays on the point struck)
    "axe": (_AXE, 50, _AXE_EDGE),
    "axe_strike": (_AXE, 50, _AXE_EDGE, -30),
    # The bucket in hand, empty and with water in it (water_bucket.py)
    "bucket": (_BUCKET, 46, _BUCKET_LIP),
    "bucket_full": (_BUCKET_FULL, 46, _BUCKET_LIP),
}

_images: dict[str, Optional[pygame.Surface]] = {}
_heights: dict[str, int] = {}   # each pointer's image's height before its turn
_shown: object = ()  # (pointer, scale) last set; () before the first


def _frame_scale() -> float:
    """How many screen pixels one pixel of the game's frame is drawn as."""
    win_w, win_h = pygame.display.get_window_size()
    return min(win_w / (SCREEN_WIDTH + SIDEBAR_WIDTH), win_h / SCREEN_HEIGHT)


def _image(pointer: str) -> Optional[pygame.Surface]:
    if pointer not in _images:
        try:
            _images[pointer] = pygame.image.load(_POINTERS[pointer][0]).convert_alpha()
            _heights[pointer] = _images[pointer].get_height()
            if len(_POINTERS[pointer]) > 3:
                _images[pointer] = pygame.transform.rotate(_images[pointer], _POINTERS[pointer][3])
        except (pygame.error, FileNotFoundError) as e:
            print(f"Failed to load cursor '{pointer}': {e}")
            _images[pointer] = None
    return _images[pointer]


def _tip(pointer: str):
    """Where a pointer's tip is, as a fraction of its image's size, after its turn."""
    entry = _POINTERS[pointer]
    tip_x, tip_y = entry[2]
    if len(entry) < 4:
        return tip_x, tip_y
    try:
        w, h = pygame.image.load(entry[0]).get_size()
    except (pygame.error, FileNotFoundError):
        return tip_x, tip_y
    angle = math.radians(entry[3])
    dx, dy = (tip_x - 0.5) * w, (tip_y - 0.5) * h
    # pygame turns counter-clockwise on the screen (y down)
    rx = dx * math.cos(angle) + dy * math.sin(angle)
    ry = -dx * math.sin(angle) + dy * math.cos(angle)
    cos, sin = abs(math.cos(angle)), abs(math.sin(angle))
    new_w, new_h = w * cos + h * sin, w * sin + h * cos
    return (rx + new_w / 2) / new_w, (ry + new_h / 2) / new_h


def use(pointer: Optional[str]) -> None:
    """Show *pointer* ("hand", "quill", "hammer", "hammer_strike", "axe", "axe_strike", "bucket" or
    "bucket_full"), or no pointer at all for None."""
    global _shown
    if pointer is None:
        if _shown is not None:
            pygame.mouse.set_visible(False)
            _shown = None
        return

    scale = _frame_scale()
    if _shown == (pointer, scale):
        return
    _shown = (pointer, scale)

    image = _image(pointer)
    try:
        if image is None:
            pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_ARROW)
        else:
            (tip_x, tip_y) = _tip(pointer)
            w, h = image.get_size()
            # A turned picture is taller than it was: the height is the unturned one's
            height = _POINTERS[pointer][1] * h / _heights.get(pointer, h)
            size = (max(1, round(w * height / h * scale)), max(1, round(height * scale)))
            image = pygame.transform.smoothscale(image, size)
            hotspot = (min(int(tip_x * size[0]), size[0] - 1), min(int(tip_y * size[1]), size[1] - 1))
            pygame.mouse.set_cursor(pygame.cursors.Cursor(hotspot, image))
    except pygame.error as e:
        # A display without cursors (headless, as in the tests): whatever is there stays
        print(f"Failed to set cursor '{pointer}': {e}")
    pygame.mouse.set_visible(True)


def reset() -> None:
    """Forget the pointer shown, after the display was set up anew."""
    global _shown
    _shown = ()
