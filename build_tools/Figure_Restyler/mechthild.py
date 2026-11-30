"""Mechthild: Lucia's walk as a dyer's daughter, as pixel art.

A woad-blue dress, an apron of undyed linen, a headscarf dyed in madder, black
hair and a long braid down her back. Lucia's frames are reduced to their grid
of logical pixels in her named colours (`LUCIA`), recoloured (`body_colours`),
and the braid is laid over her (`heads/mechthild/<dir>.txt`, one character
per logical pixel, `HEAD` the colours) at the shift her head has in each
frame, so it swings with her walk. Nothing of her head is cleared: the scarf
is her bonnet recoloured.

    python build_tools/Figure_Restyler/mechthild.py --preview out.png
    python build_tools/Figure_Restyler/mechthild.py          # writes 28 frames
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from restyle import Figure, main, neighbours  # noqa: E402

# Lucia's colours, one character each (fitted with pixel_grid.fit_palette on
# all her frames, then named by material).
LUCIA = {
    # her brown hair, and the warm inks
    'H': (136, 72, 48), 'h': (104, 49, 34), 'j': (83, 41, 29),
    'o': (57, 34, 21), 'k': (42, 19, 10),
    # skin, the pupils
    '1': (244, 213, 183), '2': (237, 195, 163), '3': (229, 167, 133), '4': (202, 135, 109),
    'b': (0, 0, 0),
    # the mustard dress
    'Y': (221, 167, 67), 'y': (195, 145, 60), 'u': (168, 122, 49),
    # the olive apron (its darkest also inks the dress and the shoes)
    'A': (140, 128, 71), 'a': (113, 93, 44), 'e': (68, 59, 21),
    # the white bonnet, light to shadow (the lightest also the eyes' whites)
    'W': (237, 237, 235), 'V': (214, 211, 207), 'v': (195, 189, 182),
    'x': (172, 163, 155), 'X': (146, 134, 124), 's': (113, 97, 87),
    't': (87, 74, 56), 'T': (68, 53, 45),
}

HAIR = {'H': (78, 70, 86), 'h': (54, 48, 62), 'j': (38, 32, 44)}
DRESS = {'Y': (84, 114, 172), 'y': (68, 96, 150), 'u': (54, 78, 128)}
DRESS_INK = (32, 40, 78)
APRON = {'A': (216, 202, 170), 'a': (186, 168, 134), 'e': (140, 120, 92)}
SHOES = {'A': (122, 86, 54), 'a': (98, 66, 42), 'e': (66, 44, 28),
         't': (54, 36, 24), 'T': (40, 26, 18)}
SCARF = {'W': (196, 68, 54), 'V': (180, 60, 48), 'v': (160, 50, 42),
         'x': (140, 44, 38), 'X': (120, 38, 34), 's': (98, 32, 30),
         't': (78, 28, 26), 'T': (60, 22, 20)}

# The braid's characters (the head files); '.' keeps Lucia as she is.
HEAD = {
    'D': (22, 18, 28),                                   # hair ink
    'j': HAIR['j'], 'h': HAIR['h'], 'H': HAIR['H'],
    'G': (112, 106, 128),                                # the hair's sheen
    'R': SCARF['W'], 'r': SCARF['X'],                    # the madder ribbon
}
# the head is placed by the face, from behind by the bonnet
FACE = {'front': '1234b', 'left': '1234b', 'back': 'WVvxX'}
SHIFT_ROWS = {'front': 42, 'left': 42, 'back': 40}
EYE_REACH = 3
# her standing frame's head (down to the neck) leads in every frame
LEAD = {'front': 43, 'left': 44, 'back': 43}
# under it, her own chin's grey outline is hidden where it reaches lower
NAPE_HIDES = {'front': 'tTs', 'left': 'tTs', 'back': 'tTs'}

# The materials a cell's neighbours may be, by their unambiguous colours.
GROUPS = {'dress': 'Yyu', 'apron': 'A', 'skin': '1234', 'hair': 'Hhj'}
# the bonnet's colours: a cell with at least SCARF_FROM of them round it,
# above the chin, is the scarf
BONNET = 'WVvxXs'
SCARF_FROM = 3
# a cell with at least EDGE_FROM see-through neighbours is an outline
EDGE_FROM = 3
# what each ambiguous colour becomes beside each material
_DARK = {'dress': DRESS_INK, 'apron': APRON['e'], 'skin': LUCIA['o'], 'hair': HAIR['j']}
AMBIGUOUS = {
    'A': {'dress': DRESS['u'], 'apron': APRON['A'], 'skin': LUCIA['4'], 'hair': HAIR['h']},
    'a': {'dress': DRESS['u'], 'apron': APRON['a'], 'skin': LUCIA['4'], 'hair': HAIR['h']},
    'e': _DARK, 't': _DARK, 'T': _DARK,
    's': {'dress': DRESS_INK, 'apron': APRON['e'], 'skin': LUCIA['4'], 'hair': HAIR['j']},
    'X': {'dress': DRESS['u'], 'apron': APRON['a'], 'skin': LUCIA['4'], 'hair': HAIR['h']},
    'x': {'dress': DRESS['u'], 'apron': APRON['a'], 'skin': LUCIA['4'], 'hair': HAIR['h']},
}


def body_colours(chars, d=None):
    """Each cell's colour on Mechthild (the braid comes after)."""
    H, W = chars.shape
    ys = np.arange(H)[:, None] * np.ones((1, W), int)
    rgb = np.zeros((H, W, 3), int)
    dress_rows = np.nonzero(np.isin(chars, list('Yyu')).sum(1) > 6)[0]
    hem = dress_rows.max() if len(dress_rows) else H
    face_bottom = 44
    # the eyes: the bonnet's whites and greys within EYE_REACH cells of a
    # pupil are its white and rim, and keep their colour
    pupil = chars == 'b'
    near = np.zeros_like(pupil)
    for dx in range(-EYE_REACH, EYE_REACH + 1):
        for dy in (-1, 0, 1):
            near |= np.roll(pupil, (dy, dx), (0, 1))
    eyes = near & np.isin(chars, list(SCARF))
    # What the ambiguous colours (the olives, the bonnet's greys, which in
    # her walk also outline dress, face and hands) belong to: the material
    # most of their 8 neighbours are.
    every = ''.join(LUCIA)
    count = {m: neighbours(chars, group, every) for m, group in GROUPS.items()}
    edge = neighbours(chars, '.', every)
    scarfy = neighbours(chars, BONNET, every)
    for y in range(H):
        for x in range(W):
            ch = chars[y, x]
            if ch == '.':
                continue
            if ch in HAIR:
                c = HAIR[ch]
            elif ch in DRESS:
                c = DRESS[ch]
            elif y > hem and ch in SHOES:
                c = SHOES[ch]
            elif eyes[y, x]:
                c = LUCIA[ch] if ch in 'WVv' else LUCIA['k']    # white, rim
            elif ch in SCARF and y < face_bottom and scarfy[y, x] >= SCARF_FROM:
                c = SCARF[ch]
            elif ch in AMBIGUOUS:
                if edge[y, x] >= EDGE_FROM:
                    c = LUCIA['k']                    # an outline
                else:
                    near_most = max(count, key=lambda m: count[m][y, x])
                    c = AMBIGUOUS[ch][near_most] if count[near_most][y, x] else LUCIA['k']
            else:
                c = LUCIA[ch]
            rgb[y, x] = c
    return rgb


MECHTHILD = Figure(
    name='mechthild', folder='commons_mechthild',
    source='commons_lucia', source_prefix='lucia',
    palette=LUCIA, head_colours=HEAD, recolour=body_colours,
    shift_rows=SHIFT_ROWS, face=FACE, lead=LEAD,
    nape_rows=2, nape_hides=NAPE_HIDES, nape_ink=LUCIA['k'])

if __name__ == '__main__':
    main(MECHTHILD, __doc__)
