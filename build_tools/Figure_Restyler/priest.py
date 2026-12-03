"""The church's priest, Father Ambrose: Odo's standing figure, facing front, in surplice and stole.

The priest only stands still inside the church (the `Figures` layer of
assets/interiors/church/church.tmx), so he needs one picture: his standing sprite facing front. Odo's is
reduced to its grid of logical pixels (pixel_grid.py): his black gown becomes the cassock, a white linen
surplice is laid over it from the collar to the knees, its wide sleeves too, with a darker hem, the blue
band down his front is taken back into the cassock, and a crimson stole hangs in two bands over the
surplice to below its hem, fringed in gold; his cap and grey hair are kept. Then it is scaled back up. It
goes into its own folder, `commons_priest`, without an `npc.json`, so the town never sends him strolling.

    python build_tools/Figure_Restyler/priest.py --preview out.png   # the sprite beside Odo's, x2
    python build_tools/Figure_Restyler/priest.py                     # writes the sprite
"""
import argparse
import os
import sys

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import numpy as np  # noqa: E402
import pygame  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pixel_grid as pg  # noqa: E402
from innkeeper import _load, _surface  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
NPCS = os.path.join(ROOT, 'assets', 'map_sprites', 'figurines', 'humans', 'npcs')
SOURCE = os.path.join(NPCS, 'middling_odo', 'odo_front_static.png')
TARGET = os.path.join(NPCS, 'commons_priest', 'priest_front_static.png')

INK = (4, 2, 2)
#: The surplice's linen, by how dark the gown was under it (lit, mid, in shade), and its hem
LINEN = {'lit': (236, 232, 220), 'mid': (206, 202, 190), 'shade': (172, 168, 158)}
HEM = (150, 146, 138)
#: The stole: crimson, its shaded edge, and its gold fringe
STOLE, STOLE_DARK, FRINGE = (164, 36, 42), (116, 24, 32), (214, 172, 72)
#: In logical pixels: the surplice from under the collar to its hem, the stole's two bands and its end
SURPLICE_ROWS = (47, 66)
STOLE_COLS = ((17, 19), (29, 31))
STOLE_END = 74
BODY_COLS = (5, 44)


def _gown(rgb):
    """What a colour of Odo's is: 'lit', 'mid' or 'shade' of his black gown, 'band' or 'band_dark' of the
    blue down his front, else None (kept: his outline, face, hair, collar, cap)."""
    r, g, b = (int(v) for v in rgb)
    if b > r + 25 and b > 60:
        return 'band_dark' if b < 85 else 'band'
    if max(r, g, b) - min(r, g, b) < 12 and 8 < r < 70:
        return 'lit' if r >= 30 else ('mid' if r >= 18 else 'shade')
    return None


def restyle(a):
    """Odo's front standing frame (H x W x RGBA) to the priest's, at the same size."""
    cells = pg.reduce(a)
    palette, grids = pg.fit_palette([cells], k=24)
    grid = grids[0].copy()
    colours = [tuple(int(v) for v in c) for c in palette]

    def index(colour):
        if colour not in colours:
            colours.append(colour)
        return colours.index(colour)

    kinds = [_gown(c) for c in palette]
    gown = {kind: next(i for i, k in enumerate(kinds) if k == kind) for kind in ('lit', 'mid')}
    h, w = grid.shape
    top, bottom = SURPLICE_ROWS
    for y in range(h):
        for x in range(w):
            v = grid[y, x]
            if v < 0:
                continue
            kind = kinds[v]
            if kind in ('band', 'band_dark'):                 # the blue band, back into the cassock
                kind = 'lit' if kind == 'band' else 'mid'
                grid[y, x] = gown[kind]
            if kind in LINEN and top <= y <= bottom and BODY_COLS[0] <= x <= BODY_COLS[1]:
                grid[y, x] = index(HEM if y == bottom else LINEN[kind])
    for left, right in STOLE_COLS:                            # the stole, from the collar to below the hem
        for y in range(top, STOLE_END + 1):
            for x in range(left, right + 1):
                if grid[y, x] < 0 or colours[grid[y, x]] == (0, 0, 0):
                    continue
                if y >= STOLE_END - 1:
                    grid[y, x] = index(FRINGE)
                else:
                    grid[y, x] = index(STOLE_DARK if x == right else STOLE)
    return pg.upscale(grid, np.array(colours, dtype=float), cells.gx, cells.gy, cells.shape)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--preview', metavar='PNG', help='write Odo and the priest side by side, x2')
    args = parser.parse_args(argv)
    pygame.init()
    source = _load(SOURCE)
    priest = _surface(restyle(source))
    if args.preview:
        odo = _surface(source)
        sheet = pygame.Surface((odo.get_width() * 2 + 16, odo.get_height()))
        sheet.fill((96, 124, 96))
        sheet.blit(odo, (0, 0))
        sheet.blit(priest, (odo.get_width() + 16, 0))
        pygame.image.save(pygame.transform.scale_by(sheet, 2), args.preview)
        print(args.preview)
        return
    os.makedirs(os.path.dirname(TARGET), exist_ok=True)
    pygame.image.save(priest, TARGET)
    print(TARGET)


if __name__ == '__main__':
    main()
