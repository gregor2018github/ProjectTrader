"""A figure's frames as small pixel art: a grid of logical pixels and a palette.

The townsfolk's sprites (208 x 336) are drawn on a grid of 4 x 4 "pseudo
pixels", but they come from an image model, so every block is a little noisy
and a frame has some 10,000 colours. Edited at that size, a change tears the
noise apart. Reduced to the grid (52 x 84 cells) and a palette of a few
dozen colours, every pixel can be set by hand, and scaled back up ×4 the
result is clean pixel art again.

    reduce(rgba)            -> Grid (index array, -1 = see-through, its phase)
    fit_palette(grids)      -> one palette for all frames, the cells' indices
    upscale(grid, palette)  -> the 208 x 336 RGBA frame again
    to_text / from_text     -> a grid as lines of characters, one per pixel
"""
import warnings
from dataclasses import dataclass

import numpy as np

CELL = 4                    # source pixels per logical pixel
CHARS = '.ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'


@dataclass
class Cells:
    """A frame reduced to its grid, before a palette is fitted."""
    rgb: np.ndarray         # (rows, cols, 3) float, the cell's colour
    seen: np.ndarray        # (rows, cols) bool, the cell is drawn
    gx: int                 # where the grid starts in the source, x
    gy: int                 # and y
    shape: tuple            # the source's (H, W)


def _blocks(a, gx, gy):
    H, W = a.shape[:2]
    h, w = (H - gy) // CELL, (W - gx) // CELL
    b = a[gy:gy + h * CELL, gx:gx + w * CELL]
    return b.reshape(h, CELL, w, CELL, -1).transpose(0, 2, 1, 3, 4).reshape(h, w, CELL * CELL, -1)


def phase(a):
    """The grid offset whose blocks are most nearly one colour each."""
    best = None
    for gy in range(CELL):
        for gx in range(CELL):
            blk = _blocks(a.astype(int), gx, gy)
            vis = blk[..., 3].min(-1) > 128
            spread = (blk[..., :3].max(2) - blk[..., :3].min(2)).max(-1)
            score = (spread[vis] < 24).mean() if vis.any() else 0
            if best is None or score > best[0]:
                best = (score, gx, gy)
    return best[1], best[2]


def reduce(a, gx=None, gy=None):
    """One RGBA frame to its cells: drawn if most of the block is, coloured by
    the median of its drawn pixels."""
    if gx is None:
        gx, gy = phase(a)
    # pad so the grid covers the whole frame from its phase
    H, W = a.shape[:2]
    pad = np.zeros((H + CELL, W + CELL, 4), a.dtype)
    pad[:H, :W] = a
    rows, cols = (H - gy + CELL - 1) // CELL, (W - gx + CELL - 1) // CELL
    blk = _blocks(pad[:gy + rows * CELL, :gx + cols * CELL], gx, gy)
    vis = blk[..., 3] > 128
    seen = vis.sum(-1) >= CELL * CELL // 2
    rgb = np.zeros(seen.shape + (3,))
    for c in range(3):
        v = np.where(vis, blk[..., c].astype(float), np.nan)
        with warnings.catch_warnings():         # empty cells: all NaN
            warnings.simplefilter('ignore', RuntimeWarning)
            rgb[..., c] = np.nan_to_num(np.nanmedian(v, -1))
    return Cells(rgb, seen, gx, gy, (H, W))


def kmeans(x, k, iters=40, seed=1):
    """Plain k-means (no scipy), started k-means++ style; returns centres."""
    rng = np.random.default_rng(seed)
    c = [x[rng.integers(len(x))]]
    for _ in range(k - 1):
        d = np.min(((x[:, None] - np.array(c)[None]) ** 2).sum(-1), 1)
        c.append(x[rng.choice(len(x), p=d / d.sum())])
    c = np.array(c, float)
    for _ in range(iters):
        lab = ((x[:, None] - c[None]) ** 2).sum(-1).argmin(1)
        for i in range(k):
            if (lab == i).any():
                c[i] = x[lab == i].mean(0)
    return c


def nearest(rgb, palette):
    p = np.asarray(palette, float)
    return ((rgb[..., None, :] - p) ** 2).sum(-1).argmin(-1)


def fit_palette(cells, k=24):
    """One palette over many frames' cells; returns (palette, [index grids])."""
    x = np.concatenate([c.rgb[c.seen] for c in cells])
    pal = np.round(kmeans(x, k)).astype(int)
    grids = []
    for c in cells:
        g = nearest(c.rgb, pal)
        g[~c.seen] = -1
        grids.append(g)
    return pal, grids


def upscale(grid, palette, gx, gy, shape):
    """Index grid back to an RGBA frame at the source's size and phase."""
    H, W = shape
    pal = np.vstack([np.asarray(palette, int), [[0, 0, 0]]])
    rgba = np.zeros(grid.shape + (4,), np.uint8)
    rgba[..., :3] = pal[grid]
    rgba[..., 3] = np.where(grid >= 0, 255, 0)
    big = rgba.repeat(CELL, 0).repeat(CELL, 1)
    out = np.zeros((H, W, 4), np.uint8)
    h, w = min(big.shape[0], H - gy), min(big.shape[1], W - gx)
    out[gy:gy + h, gx:gx + w] = big[:h, :w]
    return out


def to_text(grid, chars=CHARS):
    """'.' for see-through, then one character per palette index."""
    return '\n'.join(''.join(chars[v + 1] for v in row) for row in grid)


def from_text(text, chars=CHARS):
    rows = [r for r in text.strip('\n').split('\n')]
    w = max(len(r) for r in rows)
    return np.array([[chars.index(ch) - 1 for ch in r.ljust(w, '.')] for r in rows])
