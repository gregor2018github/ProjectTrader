"""Restyle a townsperson's frames as pixel art: the machinery every variant shares.

A variant (`konrad.py`, `mechthild.py`) is a `Figure`: the source figure's
named palette, a recolouring of its body, and hand-drawn text grids laid over
its head (`heads/<name>/<dir>.txt`, one character per logical pixel). Every
frame is reduced to its 52 x 84 grid of logical pixels (`pixel_grid.py`),
recoloured, given the drawn head at the shift the source's face has there (so
it bobs with the walk), cleaned of loose specks and scaled back up x4 at the
frame's own phase. Right is left mirrored, as in the source's frames.
"""
import os
import sys
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pixel_grid import CELL, nearest, reduce  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
NPCS = os.path.join(ROOT, 'assets', 'map_sprites', 'figurines', 'humans', 'npcs')
DIRS = ['front', 'back', 'left', 'right']
FRAMES = ['static'] + ['move%d' % i for i in range(1, 7)]


@dataclass
class Figure:
    name: str                   # the variant's file prefix, and heads/<name>/
    folder: str                 # its sprite folder under npcs/
    source: str                 # the source figure's folder under npcs/
    source_prefix: str          # and its file prefix
    palette: dict               # the source's colours, one character each
    head_colours: dict          # the head files' characters
    # each cell's colour on the new body: (chars, direction) -> (H, W, 3) int
    recolour: Callable
    # rows of the head file above which the source's head is cleared (0:
    # nothing is, the head file is only laid over it). In a head file '.'
    # clears above the cut and keeps the body below it.
    cut: dict = field(default_factory=lambda: {'front': 0, 'left': 0, 'back': 0})
    # rows whose face cells place the head in each frame (default: the cut)
    shift_rows: dict = None
    # the characters of the face, to find its shift (or per direction: from
    # behind it may be the hair or a bonnet)
    face: object = '123wvb'
    # just under the cut: rows where the source's neck or hair is hidden
    # (`nape_hides`, per direction) or inked (`nape_inks`, with `nape_ink`)
    nape_rows: int = 3
    nape_hides: dict = field(default_factory=dict)
    nape_inks: dict = field(default_factory=dict)
    nape_ink: tuple = (0, 0, 0)
    speck: int = 4              # loose bits of at most this many cells go
    # rows of the source's standing frame that are its head, per direction:
    # every frame then gets that head, recoloured, at the shift its own head
    # has, instead of its own (whose face the image model redrew a little
    # differently in each frame, which flickers in the walk)
    lead: dict = field(default_factory=dict)


def load(fig, d, f):
    """A source frame as a grid of palette characters ('.' see-through)."""
    keys = list(fig.palette)
    pal = np.array([fig.palette[k] for k in keys])
    path = os.path.join(NPCS, fig.source, f'{fig.source_prefix}_{d}_{f}.png')
    c = reduce(np.array(Image.open(path).convert('RGBA')))
    chars = np.array(keys)[nearest(c.rgb, pal)]
    chars[~c.seen] = '.'
    return chars, c


def read_head(fig, d):
    with open(os.path.join(HERE, 'heads', fig.name, f'{d}.txt')) as fh:
        rows = [r.rstrip('\n') for r in fh if r.strip('\n')]
    w = max(len(r) for r in rows)
    return np.array([list(r.ljust(w, '.')) for r in rows])


def face_mask(chars, rows, face):
    m = np.isin(chars, list(face))
    m[rows:] = False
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


def specks(seen, size):
    """Cells in loose bits of at most `size` cells, 4-connected (what of the
    source is left beside a new head)."""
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
        if len(part) <= size:
            for y, x in part:
                out[y, x] = True
    return out


GAP_ABOVE = 3      # rows above where the new head ends searched for gaps
GAP_BELOW = 3      # and rows below it, or below the lowest drawn row


def gaps(seen, top, bottom):
    """See-through cells in rows top..bottom between two drawn cells, left and
    right or above and below: holes where the new head and the old body do
    not quite meet (a chin a row short, a braid a cell off the back)."""
    s = np.pad(seen, 1)
    left, right = s[1:-1, :-2], s[1:-1, 2:]
    up, down = s[:-2, 1:-1], s[2:, 1:-1]
    hole = ~seen & ((left & right) | (up & down))
    rows = np.zeros_like(seen)
    rows[top:bottom] = True
    return hole & rows


def neighbours(chars, of, among):
    """How many of each cell's 8 neighbours are in `of`, for cells in `among`
    (to tell what an ambiguous colour belongs to)."""
    m = np.isin(chars, list(of)).astype(int)
    p = np.pad(m, 1)
    n = sum(p[1 + dy:1 + dy + m.shape[0], 1 + dx:1 + dx + m.shape[1]]
            for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)
    return np.where(np.isin(chars, list(among)), n, 0)


def compose(fig):
    out = {}
    for d in ('front', 'back', 'left'):
        head = read_head(fig, d)
        cut = fig.cut[d]
        rows = (fig.shift_rows or fig.cut)[d]
        ref_chars, _ = load(fig, d, 'static')
        lead = fig.lead.get(d, 0)
        if lead:
            lead_rgb = fig.recolour(ref_chars, d)
            lead_seen = ref_chars != '.'
            lead_seen[lead:] = False
        face = fig.face if isinstance(fig.face, str) else fig.face[d]
        ref = face_mask(ref_chars, rows, face)
        for f in FRAMES:
            chars, cells = load(fig, d, f)
            dy, dx = best_shift(ref, face_mask(chars, rows + 4, face))
            seen = chars != '.'
            rgb = fig.recolour(chars, d)
            H, W = chars.shape
            # take the old head off, with what of the neck and nape shows
            # just under the cut ...
            if cut:
                seen[:max(cut + dy, 0)] = False
            end = cut or lead          # where the new head ends
            if end:
                nape = np.zeros_like(seen)
                nape[max(end + dy, 0):max(end + dy + fig.nape_rows, 0)] = True
                seen[nape & np.isin(chars, list(fig.nape_hides.get(d, '')))] = False
                rgb[nape & np.isin(chars, list(fig.nape_inks.get(d, '')))] = fig.nape_ink
            # the standing frame's head where this frame's is
            if lead:
                seen[:max(lead + dy, 0)] = False
                for y, x in zip(*np.nonzero(lead_seen)):
                    Y, X = y + dy, x + dx
                    if 0 <= Y < H and 0 <= X < W:
                        rgb[Y, X] = lead_rgb[y, x]
                        seen[Y, X] = True
            # ... and lay the drawn one where it was
            for y in range(head.shape[0]):
                for x in range(head.shape[1]):
                    ch = head[y, x]
                    Y, X = y + dy, x + dx
                    if ch == '.' or not (0 <= Y < H and 0 <= X < W):
                        continue
                    rgb[Y, X] = fig.head_colours[ch]
                    seen[Y, X] = True
            seen &= ~specks(seen, fig.speck)
            # gaps where the new head meets the old body: from just above
            # where the head ends down to the end of what is laid over
            drawn = np.nonzero((head != '.').any(1))[0]
            low = (drawn.max() + 1) if len(drawn) else 0
            top = (cut or lead) + dy - GAP_ABOVE
            bottom = max(cut or lead, low) + dy + GAP_BELOW
            fill = gaps(seen, max(top, 0), min(bottom, H))
            rgb[fill] = fig.nape_ink
            seen |= fill
            big = np.zeros((H, W, 4), np.uint8)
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


def sheet(frames, path):
    H, W = frames[('front', 'static')].shape[:2]
    s = Image.new('RGBA', (W * 7, H * 4), (190, 200, 190, 255))
    for r, d in enumerate(DIRS):
        for c, f in enumerate(FRAMES):
            s.alpha_composite(Image.fromarray(frames[(d, f)]), (c * W, r * H))
    s.save(path)


def main(fig, doc):
    import argparse
    p = argparse.ArgumentParser(description=doc.splitlines()[0])
    p.add_argument('--preview', help='write a contact sheet here instead of the sprites')
    args = p.parse_args()
    res = compose(fig)
    if args.preview:
        sheet(res, args.preview)
        return
    dest = os.path.join(NPCS, fig.folder)
    os.makedirs(dest, exist_ok=True)
    for (d, f), img in res.items():
        Image.fromarray(img).save(os.path.join(dest, f'{fig.name}_{d}_{f}.png'))
    print(f'wrote {len(res)} frames to {dest}')
