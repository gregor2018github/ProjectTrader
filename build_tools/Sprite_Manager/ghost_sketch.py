"""The churchyard ghost's pre-drawing: the shape of each of its four standing sprites in flat colours,
painted by code, for the spirits area (spirits.py) to send to the image model as a sketch.

The ghost is a townsperson's soul in his burial shroud, drawn in the townsfolk's chibi proportions so it
belongs among them: the linen wound over the head as a big round hood, a pale gaunt face in it with
hollow eyes and a small sad mouth, thin hands held out in front with limp wrists, and no legs: below the
waist the shroud narrows into a ragged wisp that trails behind him when he floats sideways and curls to
one side seen from the front or back. Pale blue-grey and cold mint, no pure white (the answer is cut out
of a white background), a dark slate outline. The game makes him see-through and bobs him up and down,
so he has no walk frames: only these four.

It is drawn on the townsfolk's grid: GRID_W x GRID_H big pixels of PIXEL screen pixels, which is their
standing sprites' 208 x 336, with his foot of the wisp a few big pixels above their feet line, as he
floats.

    python build_tools/Sprite_Manager/ghost_sketch.py --preview out.png
"""

import argparse
import sys

import pygame

GRID_W, GRID_H = 26, 42
PIXEL = 8                                   # screen pixels per big pixel, as the townsfolk's
DIRECTIONS = ('front', 'left', 'right', 'back')

OUTLINE = (52, 62, 92)
SHROUD = (196, 212, 222)                    # the linen, lit
SHROUD_MID = (162, 184, 200)                # its folds
SHROUD_DARK = (118, 140, 166)               # the shaded side and deep folds
HOOD_INSIDE = (78, 92, 122)                 # the shadow inside the hood round the face
FACE = (210, 232, 218)                      # cold mint, never white
FACE_SHADE = (176, 204, 192)
EYE = (30, 34, 52)
HAND = (204, 226, 214)


W, H = GRID_W - 2, GRID_H - 2               # what the painters draw on, a big pixel in from every edge


def _mirror(points):
    return [(W - 1 - x, y) for x, y in points]


def _body_front(s, flip=False):
    """The shroud below the hood seen from the front or back, its wisp curling to one side."""
    pts = [(5, 17), (19, 17), (20, 23), (19, 28), (17, 31), (15, 33), (14, 35), (16, 36), (18, 38),
           (15, 39), (12, 38), (10, 36), (9, 33), (6, 30), (4, 27), (4, 22)]
    shade = [(15, 17), (19, 17), (20, 23), (19, 28), (17, 31), (15, 33), (14, 31), (16, 27)]
    folds = [((8, 21), (8, 29)), ((12, 23), (12, 34)), ((16, 20), (16, 30))]
    hem = [(5, 28), (7, 31), (10, 34), (18, 29), (16, 32)]
    if flip:
        pts, shade, hem = _mirror(pts), _mirror(shade), _mirror(hem)
        folds = [tuple(_mirror(f)) for f in folds]
    pygame.draw.polygon(s, SHROUD, pts)
    pygame.draw.polygon(s, SHROUD_MID, shade)
    for a, b in folds:
        pygame.draw.line(s, SHROUD_DARK, a, b)
    for point in hem:                       # a ragged hem where the shroud turns into the wisp
        s.set_at(point, SHROUD_DARK)


def _hood(s, rect):
    """The big round hood, lit from the top left, with a seam under it so the head reads as a head."""
    rect = pygame.Rect(rect)
    pygame.draw.ellipse(s, SHROUD_MID, rect)
    pygame.draw.ellipse(s, SHROUD, (rect.x, rect.y, rect.w - 4, rect.h - 3))
    pygame.draw.arc(s, SHROUD_DARK, rect, 3.5, 5.9)


def _sleeve_and_hand(s, flip=False):
    """A sleeve held out from the shoulder, the thin hand hanging limp at its end."""
    sleeve = [(6, 18), (9, 19), (5, 23), (1, 23), (1, 21)]
    seam = [(8, 19), (3, 23)]
    hand = [(0, 23), (1, 23), (2, 23), (0, 24), (1, 24), (2, 24), (0, 25), (2, 25), (1, 26)]
    if flip:
        sleeve, seam, hand = _mirror(sleeve), _mirror(seam), _mirror(hand)
    pygame.draw.polygon(s, SHROUD_MID, sleeve)
    pygame.draw.line(s, SHROUD_DARK, *seam)
    for point in hand:
        s.set_at(point, HAND)


def paint_front(s):
    _body_front(s)
    _sleeve_and_hand(s)
    _sleeve_and_hand(s, flip=True)
    _hood(s, (2, 0, 20, 20))
    # the face, deep in the hood
    pygame.draw.ellipse(s, HOOD_INSIDE, (5, 5, 14, 13))
    pygame.draw.ellipse(s, FACE, (6, 6, 12, 11))
    pygame.draw.line(s, FACE_SHADE, (16, 9), (16, 14))
    for x in (8, 14):                       # hollow eyes, dark sockets
        pygame.draw.rect(s, EYE, (x, 9, 2, 3))
    pygame.draw.rect(s, EYE, (11, 14, 2, 2))   # a small sad open mouth
    s.set_at((10, 12), FACE_SHADE)
    s.set_at((13, 12), FACE_SHADE)


def paint_left(s):
    # the shroud leans back, the wisp trailing behind him to the right
    body = [(6, 17), (17, 17), (19, 22), (20, 27), (21, 31), (23, 35), (22, 38), (19, 36), (16, 34),
            (13, 32), (9, 31), (7, 28), (5, 23)]
    pygame.draw.polygon(s, SHROUD, body)
    pygame.draw.polygon(s, SHROUD_MID, [(13, 18), (17, 17), (19, 22), (20, 27), (21, 31), (23, 35),
                                         (20, 34), (17, 31), (14, 26)])
    for a, b in (((9, 21), (10, 29)), ((14, 21), (17, 31)), ((18, 26), (21, 34))):
        pygame.draw.line(s, SHROUD_DARK, a, b)
    for point in ((8, 29), (12, 31), (16, 33), (20, 35)):
        s.set_at(point, SHROUD_DARK)
    # the hood's hanging end behind the head
    pygame.draw.polygon(s, SHROUD_MID, [(16, 11), (22, 12), (20, 19), (15, 18)])
    _hood(s, (4, 0, 19, 20))
    # the face in profile at the hood's opening on the left
    pygame.draw.ellipse(s, HOOD_INSIDE, (2, 5, 11, 13))
    pygame.draw.ellipse(s, FACE, (2, 6, 9, 11))
    pygame.draw.line(s, FACE_SHADE, (9, 9), (9, 14))
    pygame.draw.rect(s, EYE, (4, 9, 2, 3))
    pygame.draw.rect(s, EYE, (2, 14, 2, 1))
    s.set_at((3, 12), FACE_SHADE)
    # the near arm reaching forward, the hand hanging limp off its end
    pygame.draw.polygon(s, SHROUD_MID, [(8, 19), (12, 20), (5, 24), (2, 24), (2, 22)])
    pygame.draw.line(s, SHROUD_DARK, (11, 20), (4, 24))
    for point in ((0, 23), (1, 23), (2, 23), (0, 24), (1, 24), (2, 24), (0, 25), (2, 25), (1, 26)):
        s.set_at(point, HAND)


def paint_back(s):
    _body_front(s, flip=True)
    _sleeve_and_hand(s)
    _sleeve_and_hand(s, flip=True)
    _hood(s, (2, 0, 20, 20))
    # the cloth drawn together at the back of the head, and hanging down between the shoulders
    pygame.draw.line(s, SHROUD_DARK, (12, 3), (11, 17))
    pygame.draw.line(s, SHROUD_MID, (8, 6), (7, 15))
    pygame.draw.line(s, SHROUD_MID, (15, 6), (16, 15))
    pygame.draw.polygon(s, SHROUD_MID, [(9, 18), (15, 18), (13, 24), (11, 24)])


def _outlined(small):
    """`small` with a dark outline round everything painted, one big pixel wide (eight-way)."""
    w, h = small.get_size()
    mask = pygame.mask.from_surface(small)
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx or dy:
                out.blit(mask.to_surface(setcolor=OUTLINE, unsetcolor=(0, 0, 0, 0)), (dx, dy))
    out.blit(small, (0, 0))
    return out


PAINTERS = {'front': paint_front, 'left': paint_left, 'back': paint_back}


def paint(direction):
    """The pre-drawing of one direction, GRID_W x GRID_H big pixels scaled to the townsfolk's size."""
    if direction == 'right':
        return pygame.transform.flip(paint('left'), True, False)
    small = pygame.Surface((GRID_W, GRID_H), pygame.SRCALPHA)
    # drawn a pixel in from every edge, so the outline fits
    inner = pygame.Surface((W, H), pygame.SRCALPHA)
    PAINTERS[direction](inner)
    small.blit(inner, (1, 1))
    return pygame.transform.scale(_outlined(small), (GRID_W * PIXEL, GRID_H * PIXEL))


def preview(path):
    pictures = [paint(d) for d in DIRECTIONS]
    w, h = pictures[0].get_size()
    sheet = pygame.Surface((len(pictures) * (w + 16) + 16, h + 32))
    sheet.fill((255, 255, 255))
    for i, picture in enumerate(pictures):
        sheet.blit(picture, (16 + i * (w + 16), 16))
    pygame.image.save(sheet, str(path))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--preview', required=True, help='PNG to write the four directions side by side into')
    args = parser.parse_args(argv)
    pygame.init()
    preview(args.preview)
    print(f'wrote {args.preview}')


if __name__ == '__main__':
    sys.exit(main())
