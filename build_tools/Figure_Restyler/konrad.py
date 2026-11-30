"""Konrad: Bartholomew's walk with a new head and new clothes, as pixel art.

Every frame of Bartholomew is reduced to its grid of logical pixels (52 x 84,
each 4 x 4 source pixels) in a palette of his named colours (`BART`), so it
is clean pixel art one can work on cell by cell. Then:

- the body is recoloured by a lookup (`BODY`), the dark greys by where they
  are (belt or boots), and the coat gets a hem band of the collar's cloth;
- the head is a hand-drawn text grid per direction (`heads/<dir>.txt`, one
  character per logical pixel, `HEAD` the colours), pasted at the shift
  Bartholomew's own face has in that frame, so it bobs with his walk;
- the grid is scaled back up x4 at the frame's own phase. Right is left
  mirrored, as in his frames.

    python build_tools/Figure_Restyler/konrad.py --preview out.png
    python build_tools/Figure_Restyler/konrad.py            # writes 28 frames
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pixel_grid import CELL, nearest, reduce  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
NPCS = os.path.join(ROOT, 'assets', 'map_sprites', 'figurines', 'humans', 'npcs')
SRC = os.path.join(NPCS, 'middling_bartholomew')
DEST = os.path.join(NPCS, 'middling_konrad')
HEADS = os.path.join(HERE, 'heads')
DIRS = ['front', 'back', 'left', 'right']
FRAMES = ['static'] + ['move%d' % i for i in range(1, 7)]

# Bartholomew's colours, one character each (fitted once with
# pixel_grid.fit_palette on all his frames, then named).
BART = {
    # the red of cap and coat, light to ink
    'R': (122, 34, 33), 'r': (112, 30, 30), 'q': (87, 16, 27),
    'Q': (76, 16, 24), 'z': (58, 12, 15), 'Z': (35, 6, 5),
    # skin, eyes
    '1': (240, 210, 180), '2': (224, 171, 138), '3': (204, 138, 113),
    'w': (251, 247, 241), 'v': (207, 207, 205), 'b': (4, 3, 3),
    # the fur collar and the warm inks
    'F': (166, 124, 104), 'G': (104, 91, 86), 'f': (120, 86, 59),
    'm': (91, 61, 41), 'n': (64, 43, 35), 'o': (52, 30, 20), 'k': (41, 21, 16),
    '$': (180, 132, 65),
    # the cool dark greys: hair, belt, boots
    'g': (68, 59, 57), 'h': (41, 38, 42), 'H': (29, 27, 31), 'K': (16, 13, 16),
}
KEYS = list(BART)
BART_PAL = np.array([BART[k] for k in KEYS])

# Konrad's body: a green coat, an ochre wool collar, brown leather.
BODY = dict(BART)
BODY.update({
    'R': (74, 136, 96), 'r': (62, 120, 84), 'q': (46, 98, 70),
    'Q': (38, 84, 60), 'z': (26, 62, 46), 'Z': (14, 34, 26),
    'F': (218, 184, 106), 'G': (176, 146, 84), 'f': (188, 144, 64),
    'm': (150, 108, 42), 'n': (104, 72, 30), 'o': (66, 42, 18),
    '$': (196, 198, 206),
})
BELT = {'g': (122, 84, 48), 'h': (92, 58, 30), 'H': (70, 44, 22), 'K': (40, 24, 12)}
BOOTS = {'g': (88, 60, 38), 'h': (60, 40, 24), 'H': (44, 28, 16), 'K': (24, 14, 8)}
# the coat's hem band: each red shade to the collar cloth's
HEM = {'R': 'F', 'r': 'F', 'q': 'f', 'Q': 'm', 'z': 'n'}
HEM_ROWS = 3

# The head files' characters. '.' clears above the cut and keeps the body
# below it, so a beard may hang over the collar.
HEAD = {
    '1': BART['1'], '2': BART['2'], '3': BART['3'],
    'w': BART['w'], 'v': BART['v'], 'b': BART['b'],
    '4': BART['F'], '5': BART['G'], '6': BART['f'],         # ears' shading
    'k': BART['k'], 'o': BART['o'], 'n': BART['n'],          # inks
    'D': (54, 22, 10),                                       # hair ink
    'd': (104, 42, 16), 'h': (150, 66, 26), 'g': (190, 96, 38),
    'G': (220, 132, 60), 'y': (240, 172, 104),               # ginger
    'M': (86, 32, 24),                                       # mouth
    'c': BODY['m'],                     # the collar in the chin's shadow
}
# rows of the head file above which the old head is cleared (Bartholomew's
# collar starts there on the standing frame)
CUT = {'front': 42, 'left': 38, 'back': 38}
# rows under the cut where his neck and dark hair are hidden too
NAPE_ROWS = 3
# what is hidden there (his neck, stray black, dark hair) and what is inked
# (from the front his chin's shading, the shadow between chin and collar)
NAPE_HIDES = {'front': '', 'left': '123bghHK', 'back': '123bghHK'}
NAPE_INKS = {'front': '123', 'left': '', 'back': ''}


def load(d, f):
    a = np.array(Image.open(os.path.join(SRC, f'bartholomew_{d}_{f}.png')).convert('RGBA'))
    c = reduce(a)
    g = nearest(c.rgb, BART_PAL)
    chars = np.array(KEYS)[g]
    chars[~c.seen] = '.'
    return chars, c


def face_mask(chars, cut):
    m = np.isin(chars, list('123wvb'))
    m[cut:] = False
    return m


def best_shift(ref, m, r=6):
    best = (-1, 0, 0)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            sh = np.roll(m, (-dy, -dx), (0, 1))
            iou = (sh & ref).sum() / max((sh | ref).sum(), 1)
            if iou > best[0]:
                best = (iou, dy, dx)
    return best[1], best[2]


SPECK = 4       # loose bits of at most this many cells are dropped


def specks(seen):
    """Cells in loose bits of at most SPECK cells (what of Bartholomew is
    left beside the new head), 4-connected."""
    H, W = seen.shape
    done = np.zeros_like(seen)
    out = np.zeros_like(seen)
    for y0, x0 in zip(*np.nonzero(seen)):
        if done[y0, x0]:
            continue
        part, stack = [], [(y0, x0)]
        done[y0, x0] = True
        while stack:
            y, x = stack.pop()
            part.append((y, x))
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < H and 0 <= xx < W and seen[yy, xx] and not done[yy, xx]:
                    done[yy, xx] = True
                    stack.append((yy, xx))
        if len(part) <= SPECK:
            for y, x in part:
                out[y, x] = True
    return out


def read_head(d):
    with open(os.path.join(HEADS, f'{d}.txt')) as fh:
        rows = [r.rstrip('\n') for r in fh if r.strip('\n')]
    w = max(len(r) for r in rows)
    return np.array([list(r.ljust(w, '.')) for r in rows])


def body_colours(chars):
    """Each cell's colour on Konrad's body (the head comes after)."""
    H, W = chars.shape
    rgb = np.zeros((H, W, 3), int)
    coat = np.isin(chars, list('Rrq'))
    rows = np.nonzero(coat.sum(1) > 6)[0]
    coat_bottom = rows.max() if len(rows) else H
    out = chars.copy()
    # the hem band: the lowest coat rows of every column
    for x in range(W):
        col = np.nonzero(np.isin(chars[:, x], list('RrqQz')) & (np.arange(H) > coat_bottom - 14))[0]
        if len(col):
            for y in col[col > col.max() - HEM_ROWS]:
                if chars[y, x] in HEM:
                    out[y, x] = HEM[chars[y, x]]
    for y in range(H):
        for x in range(W):
            ch = out[y, x]
            if ch == '.':
                continue
            if ch in BELT:
                rgb[y, x] = (BOOTS if y > coat_bottom - 4 else BELT)[ch]
            else:
                rgb[y, x] = BODY[ch]
    return out, rgb


def compose():
    out = {}
    for d in ('front', 'back', 'left'):
        head = read_head(d)
        cut = CUT[d]
        ref_chars, _ = load(d, 'static')
        ref = face_mask(ref_chars, cut)
        for f in FRAMES:
            chars, cells = load(d, f)
            dy, dx = best_shift(ref, face_mask(chars, cut + 4))
            seen = chars != '.'
            _, rgb = body_colours(chars)
            H, W = chars.shape
            # take Bartholomew's head off, with what of his neck and nape
            # hair shows just under the cut ...
            seen[:max(cut + dy, 0)] = False
            nape = np.zeros_like(seen)
            nape[max(cut + dy, 0):max(cut + dy + NAPE_ROWS, 0)] = True
            seen[nape & np.isin(chars, list(NAPE_HIDES[d]))] = False
            rgb[nape & np.isin(chars, list(NAPE_INKS[d]))] = HEAD['k']
            # ... and put Konrad's where his was
            for y in range(head.shape[0]):
                for x in range(head.shape[1]):
                    ch = head[y, x]
                    Y, X = y + dy, x + dx
                    if ch == '.' or not (0 <= Y < H and 0 <= X < W):
                        continue
                    rgb[Y, X] = HEAD[ch]
                    seen[Y, X] = True
            seen &= ~specks(seen)
            big =np.zeros((H, W, 4), np.uint8)
            big[..., :3] = rgb
            big[..., 3] = np.where(seen, 255, 0)
            big = big.repeat(CELL, 0).repeat(CELL, 1)
            sh, sw = cells.shape
            frame = np.zeros((sh, sw, 4), np.uint8)
            h, w = min(big.shape[0], sh - cells.gy), min(big.shape[1], sw - cells.gx)
            frame[cells.gy:cells.gy + h, cells.gx:cells.gx + w] = big[:h, :w]
            out[(d, f)] = frame
    for f in FRAMES:
        out[('right', f)] = out[('left', f)][:, ::-1].copy()
    return out


def sheet(frames, path, scale=1):
    W, H = 208, 336
    s = Image.new('RGBA', (W * 7, H * 4), (190, 200, 190, 255))
    for r, d in enumerate(DIRS):
        for c, f in enumerate(FRAMES):
            s.alpha_composite(Image.fromarray(frames[(d, f)]), (c * W, r * H))
    if scale != 1:
        s = s.resize((int(s.width * scale), int(s.height * scale)), Image.NEAREST)
    s.save(path)


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument('--preview', help='write a contact sheet here instead of the sprites')
    args = p.parse_args()
    res = compose()
    if args.preview:
        sheet(res, args.preview)
    else:
        os.makedirs(DEST, exist_ok=True)
        for (d, f), img in res.items():
            Image.fromarray(img).save(os.path.join(DEST, f'konrad_{d}_{f}.png'))
        print(f'wrote {len(res)} frames to {DEST}')
