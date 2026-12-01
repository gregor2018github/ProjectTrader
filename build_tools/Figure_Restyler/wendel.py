"""Wendel: Ralph's walk and clothes, Tristan's head made blond, a felt hat.

Ralph's frames are reduced to their grid of logical pixels in his named
colours (`RALPH`) and his green tunic dyed woad blue (`body_colours`). His
head is taken off down to the collar (`CUT`) and a new one laid on at the
shift his face has in each frame, so it bobs with his walk: Tristan's head
from his standing frame, its ginger hair and full beard made blond
(`TRISTAN_HEAD`), under a moss-green felt hat with a leather band and a
feather (`heads/wendel/hat_<dir>.txt`, one character per logical pixel,
`HAT` the colours). Above the hat's brim only the hat is drawn.

The head files `heads/wendel/<dir>.txt` are made from those two by
`build_heads()` on every run; edit the hat files, not them.

    python build_tools/Figure_Restyler/wendel.py --preview out.png
    python build_tools/Figure_Restyler/wendel.py            # writes 28 frames
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from restyle import Figure, best_shift, load, main  # noqa: E402

# Ralph's colours, one character each (fitted with pixel_grid.fit_palette on
# all his frames, then named by material).
RALPH = {
    # the green tunic, light to dark, and its greenish inks
    'A': (113, 130, 89), 'Q': (97, 111, 81), 'P': (78, 97, 63),
    'T': (68, 72, 58), 'W': (53, 53, 44), 'S': (88, 85, 78),
    # skin, the eyes' whites, black (hair, pupils, outline)
    'V': (244, 216, 186), 'E': (235, 202, 170), 'B': (211, 147, 119),
    'O': (179, 142, 113), 'M': (250, 250, 248), 'N': (235, 225, 214),
    'C': (2, 2, 2), 'G': (27, 26, 25),
    # the leather vest and boots, the trousers' browns
    'J': (161, 128, 81), 'H': (152, 122, 73), 'F': (130, 93, 56),
    'X': (113, 84, 54), 'I': (97, 69, 45), 'D': (76, 56, 38),
    'R': (47, 39, 29), 'K': (154, 136, 104), 'U': (133, 108, 76),
    'L': (115, 97, 69),
}
# the tunic in woad, its inks deep blue
TUNIC = {'A': (92, 118, 168), 'Q': (76, 100, 148), 'P': (60, 82, 128),
         'T': (40, 52, 88), 'W': (30, 38, 66), 'S': (70, 80, 110)}
NECK = 42           # below this row the green is the tunic

# Tristan's colours (fitted the same way), for his head only
TRISTAN = {
    'G': (173, 80, 43), 'F': (162, 71, 36), 'E': (123, 49, 25), 'X': (168, 105, 58),
    'C': (246, 212, 180), 'N': (241, 205, 171), 'P': (232, 184, 151),
    'U': (226, 165, 130), 'A': (214, 147, 117), 'K': (197, 127, 101),
    'S': (180, 151, 128), 'M': (150, 114, 95), 'V': (247, 245, 241), 'L': (0, 0, 0),
    'I': (127, 90, 29), 'R': (90, 62, 24), 'O': (103, 66, 35),
    'J': (120, 78, 53), 'H': (76, 44, 24), 'T': (52, 29, 16), 'D': (36, 16, 7),
    'Q': (109, 92, 77), 'B': (80, 67, 56), 'W': (59, 46, 39),
}
# his hair and beard made blond
BLOND = {'G': (236, 206, 124), 'F': (220, 184, 98), 'E': (190, 148, 70),
         'X': (206, 166, 92), 'H': (132, 96, 44)}
TRISTAN_HEAD = dict(TRISTAN, **BLOND)
# his head's rows on his standing frame, in his own rows: down to the beard's
# end (front), the ink under it (side) or under his neck (back); his collar
# stays out
TRISTAN_ROWS = {'front': 43, 'left': 45, 'back': 43}
# rows his head is let down below where its outline fits Ralph's, so that
# its last row lies on Ralph's outline under the chin (front: the beard over
# Ralph's collar band, his black line under it) and only one dark row
# divides head and collar, never two or three
DROP = {'front': 1, 'left': 2, 'back': 3}
# Tristan's characters in the head files, apart from the hat's
SYMBOLS = dict(zip(TRISTAN, '0123456789!#$%&*+-=?@^~<'))

# The hat's characters (hat files)
HAT = {
    'A': (138, 152, 82), 'a': (110, 126, 62), 's': (84, 100, 48),
    'S': (60, 74, 36), 'k': (28, 32, 16),                    # moss felt, ink
    'B': (156, 106, 60), 'b': (118, 76, 42), 'K': (66, 40, 22),  # the band
    'f': (240, 236, 224), 'F': (184, 178, 166), 'q': (122, 110, 94),  # feather
}
HEAD = dict(HAT, **{SYMBOLS[k]: v for k, v in TRISTAN_HEAD.items()})

# the rows of Ralph's standing frame the heads are lined up by
ALIGN_ROWS = 42
# Ralph's head is cleared above these rows, his chin's outline with it (his
# collar starts there)
CUT = {'front': 44, 'left': 43, 'back': 44}
FACE = {'front': 'VEBMN', 'left': 'VEBMN', 'back': 'CG'}
SHIFT_ROWS = {'front': 40, 'left': 40, 'back': 30}


def body_colours(chars, d=None):
    """Each cell's colour on Wendel's body (the head comes after)."""
    H, W = chars.shape
    rgb = np.zeros((H, W, 3), int)
    for y in range(H):
        for x in range(W):
            ch = chars[y, x]
            if ch == '.':
                continue
            rgb[y, x] = TUNIC[ch] if (y >= NECK and ch in TUNIC) else RALPH[ch]
    return rgb


def _source(name, prefix, palette):
    return Figure(name='', folder='', source=name, source_prefix=prefix,
                  palette=palette, head_colours={}, recolour=None)


# under the brim, a head whose top lies at most this many rows lower is
# drawn up to the hat (its rounded corners would leave see-through gaps)
MAX_GAP = 5
INKS = {SYMBOLS[k] for k in 'DTW'}


def _close_under_brim(out, hat):
    """Fill each column from the brim's underside down to the head: with the
    hair or skin under the head's top outline, which goes, so the head
    meets the hat without a gap or an ink line inside it."""
    H = len(out)
    for x in range(len(out[0])):
        hat_rows = [y for y in range(len(hat)) if x < len(hat[y]) and hat[y][x] != '.']
        if not hat_rows:
            continue
        y0 = hat_rows[-1] + 1
        first = next((y for y in range(y0, min(y0 + MAX_GAP + 1, H)) if out[y][x] != '.'), None)
        if first is None:
            continue
        fill = out[first][x]
        if fill in INKS:
            below = out[first + 1][x] if first + 1 < H else '.'
            if below != '.' and below not in INKS:
                fill = below
                out[first][x] = fill
        for y in range(y0, first):
            out[y][x] = fill


def build_heads():
    """Each direction's head file: Tristan's head laid where Ralph's is on
    the standing frame, the hat over it, and above the brim the hat alone."""
    ralph = _source('commons_ralph', 'ralph', RALPH)
    tristan = _source('commons_tristan', 'tristan', TRISTAN)
    for d in ('front', 'left', 'back'):
        r, _ = load(ralph, d, 'static')
        t, _ = load(tristan, d, 'static')
        rows = TRISTAN_ROWS[d]
        t[rows:] = '.'
        # line the heads up by their outlines
        rm = r != '.'
        rm[ALIGN_ROWS:] = False
        tm = t != '.'
        dy, dx = best_shift(rm, tm, 8)
        dy -= DROP[d]
        t = np.roll(t, (-dy, -dx), (0, 1))
        with open(os.path.join(HERE, 'heads', 'wendel', f'hat_{d}.txt')) as fh:
            hat = [row.rstrip('\n') for row in fh if row.strip('\n')]
        brim = len(hat)
        H = max(rows - dy, brim) + 1
        out = []
        for y in range(H):
            line = []
            for x in range(t.shape[1]):
                h = hat[y][x] if y < brim and x < len(hat[y]) else '.'
                if h != '.':
                    line.append(h)
                elif y >= brim and y < t.shape[0] and t[y, x] != '.':
                    line.append(SYMBOLS[t[y, x]])
                else:
                    line.append('.')
            out.append(line)
        _close_under_brim(out, hat)
        out = [''.join(line) for line in out]
        with open(os.path.join(HERE, 'heads', 'wendel', f'{d}.txt'), 'w') as fh:
            fh.write('\n'.join(out) + '\n')


WENDEL = Figure(
    name='wendel', folder='commons_wendel',
    source='commons_ralph', source_prefix='ralph',
    palette=RALPH, head_colours=HEAD, recolour=body_colours,
    cut=CUT, shift_rows=SHIFT_ROWS, face=FACE,
    nape_rows=0,
    nape_ink=TRISTAN['D'])

if __name__ == '__main__':
    build_heads()
    main(WENDEL, __doc__)
