"""The Grey Griffin's innkeeper: Rupert's standing figure, facing front, as a grizzled innkeeper.

The innkeeper only stands behind the taproom's counter (the `Figures` layer of
assets/interiors/grey_griffin/grey_griffin.tmx), so he needs one picture: his standing sprite facing
front. Rupert's is reduced to its grid of logical pixels (pixel_grid.py), recoloured by material (his red
hair greying brown, his mustard tunic a dark green, the leather hood and the breeches kept) and a linen
apron is laid over the tunic's skirt from under the belt to above the knees, with its edges inked; then it
is scaled back up. It goes into its own folder, `commons_innkeeper`, without an `npc.json`, so the town
never sends him strolling (src/models/figurines/humans/npcs/townsperson.py, `discover_townsfolk`).

    python build_tools/Figure_Restyler/innkeeper.py --preview out.png   # the sprite beside Rupert's, x2
    python build_tools/Figure_Restyler/innkeeper.py                     # writes the sprite
"""
import argparse
import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import numpy as np  # noqa: E402
import pygame  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pixel_grid as pg  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
NPCS = os.path.join(ROOT, 'assets', 'map_sprites', 'figurines', 'humans', 'npcs')
SOURCE = os.path.join(NPCS, 'commons_rupert', 'rupert_front_static.png')
TARGET = os.path.join(NPCS, 'commons_innkeeper', 'innkeeper_front_static.png')

INK = (4, 2, 2)
#: Rupert's red hair, by how dark it is, to a grizzled brown going grey
HAIR = {'red_light': (138, 118, 98), 'red': (112, 92, 74), 'red_dark': (88, 70, 56), 'red_ink': (52, 40, 32)}
#: his mustard tunic to a bottle green
TUNIC = {'light': (86, 108, 74), 'dark': (64, 82, 56)}
APRON, APRON_SHADE, APRON_FOLD = (220, 210, 188), (190, 178, 152), (204, 192, 168)
#: the apron, in logical pixels: from under the belt to above the knees, between the arms
APRON_ROWS = (62, 77)
APRON_COLS = (15, 33)
#: the head's rows: the reds above this are hair (below, the same dark red inks the hood's edge)
HEAD_ROWS = 40


def _load(path):
    im = pygame.image.load(path)
    return np.dstack([pygame.surfarray.array3d(im).transpose(1, 0, 2), pygame.surfarray.array_alpha(im).T])


def _kind(rgb):
    """What a colour of Rupert's is: 'red_*' his hair, 'light'/'dark' his mustard tunic, else None (kept)."""
    r, g, b = (int(v) for v in rgb)
    if r > 80 and r > 2.2 * g and r > 2.2 * b:              # the reds of his hair
        if r > 170:
            return 'red_light'
        if r > 130:
            return 'red'
        if r > 110:
            return 'red_dark'
        return 'red_ink'
    if r > 140 and g > 100 and b < 70 and r - b > 90:       # the mustard of his tunic
        return 'light' if g > 135 else 'dark'
    return None


def restyle(a):
    """Rupert's front standing frame (H x W x RGBA) to the innkeeper's, at the same size."""
    cells = pg.reduce(a)
    palette, grids = pg.fit_palette([cells], k=24)
    grid = grids[0].copy()
    colours = [tuple(int(v) for v in c) for c in palette]

    def index(colour):
        if colour not in colours:
            colours.append(colour)
        return colours.index(colour)

    kinds = [_kind(c) for c in palette]
    h, w = grid.shape
    for y in range(h):
        for x in range(w):
            v = grid[y, x]
            if v < 0:
                continue
            kind = kinds[v]
            if kind in HAIR and y < HEAD_ROWS:
                grid[y, x] = index(HAIR[kind])
            elif kind in TUNIC:
                grid[y, x] = index(TUNIC[kind])
    top, bottom = APRON_ROWS
    left, right = APRON_COLS
    for y in range(top, bottom + 1):
        for x in range(left, right + 1):
            if x in (left, right) or y == bottom:
                colour = INK
            elif x in (left + 1, right - 1):
                colour = APRON_SHADE
            elif (x - left) % 5 == 0 and y > top + 2:       # its folds hanging down
                colour = APRON_FOLD
            else:
                colour = APRON
            grid[y, x] = index(colour)
    for x in range(left + 2, right - 1):                    # gathered under the belt
        grid[top, x] = index(APRON_SHADE)
    return pg.upscale(grid, np.array(colours, dtype=float), cells.gx, cells.gy, cells.shape)


def _surface(a):
    h, w = a.shape[:2]
    surface = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.surfarray.blit_array(surface, a[..., :3].transpose(1, 0, 2).astype(np.uint8))
    alpha = pygame.surfarray.pixels_alpha(surface)
    alpha[:] = a[..., 3].T.astype(np.uint8)
    del alpha
    return surface


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--preview', metavar='PNG', help='write Rupert and the innkeeper side by side, x2')
    args = parser.parse_args(argv)
    pygame.init()
    source = _load(SOURCE)
    keeper = _surface(restyle(source))
    if args.preview:
        rupert = _surface(source)
        sheet = pygame.Surface((rupert.get_width() * 2 + 16, rupert.get_height()))
        sheet.fill((96, 124, 96))
        sheet.blit(rupert, (0, 0))
        sheet.blit(keeper, (rupert.get_width() + 16, 0))
        pygame.image.save(pygame.transform.scale_by(sheet, 2), args.preview)
        print(args.preview)
        return
    os.makedirs(os.path.dirname(TARGET), exist_ok=True)
    pygame.image.save(keeper, TARGET)
    print(TARGET)


if __name__ == '__main__':
    main()
