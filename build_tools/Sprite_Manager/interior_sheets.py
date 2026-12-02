"""A piece of interior furniture drawn by the image model: the sheet sent, the prompt, and the sprite an
answer makes (docs/interiors.md; the pieces are listed in build_tools/Interior_Painter/catalog.py).

The rooms' pieces are small pixel art, one art pixel to a world pixel, so the model is shown the painted
ones blown up SHEET_SCALE times, in a row on the room's dark, for their style, their palette and the size of
their pixels, and asked for the new piece alone on a flat magenta background, drawn with pixels as big.
There is no sketch: what it is comes from its catalog entry's description, how big from its size.

An answer is cut out (`cut_out`): the background is what the picture's border colour reaches, the biggest
piece of what is left is the furniture, and it is shrunk to fit the piece's size in the room without
smearing its edges into the magenta (premultiplied), its alpha made hard, and stood at the bottom of a
canvas of exactly that size. Accepting writes assets/interiors/furniture/<key>.png (an older one kept in
<output>/interiors/<key>/replaced/) and paints the pieces again, so it gets its catalog entry and its place
in the Tiled collection.

Each piece's answers live in build_tools/output/interiors/<key>/ with its review.json; the sheet sent is
sheet.png there, the prompt sheet.txt.
"""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pygame

import interiors
from theme import OUTPUT_DIR

INTERIORS_OUTPUT = OUTPUT_DIR / 'interiors'
LAYOUT = 'single'            # the answer is the whole picture
POSE = 'picture'
SHEET_FILE = 'sheet.png'
REPLACED_DIR = 'replaced'
SHEET_SCALE = 4              # one art pixel of the painted pieces, in the sheet
REFERENCES = ('chest_plank', 'table_trestle', 'barrel_water', 'bed_straw', 'bench')
SHEET_BG = (40, 34, 28)
GAP = 24                     # art pixels between the pieces on the sheet
BACKGROUND_REACH = 70        # how far from the border's colour a pixel still is background
ALPHA_FROM = 110             # a shrunk pixel this opaque is drawn, any less is not

PROMPT_TEMPLATE = """\
The attached picture shows pieces of furniture from my medieval trading game "Merchant's Rise", blown up {scale} times: each square block of {scale} x {scale} screen pixels is one pixel of the game's pixel art. Rooms are seen from above at a slant: a piece shows its top and its front, both facing the viewer, never turned sideways, and the light comes from the upper left.

Draw a new piece of furniture for the same room, a poor farmhouse around 1500: {title} - {description}.

- Exactly the same style as the attached pieces: the same chunky pixel art with pixels just as big ({scale} x {scale} blocks), the same dark outline round the piece, flat colours with only a few shades each, hard edges, no smooth gradients or fine detail.
- The same palette: weathered brown wood, black iron, dull earthen colours; nothing bright or new.
- The same angle and light as the chest and the barrel: top and front visible, front facing straight at the viewer.
- About {w} x {h} of the game's pixels, so about {sw} x {sh} screen pixels: the same scale as the attached pieces.
- Alone, in the middle of the picture, on a completely flat magenta background (#FF00FF): no floor, no wall, no shadow on the ground, nothing else.

No text, no labels, no frame. Output one single picture.
"""


class FurnitureSubject:
    """A piece while its picture is made: what the app keeps as its `npc` (out_dir, prefix, title) for the
    answers, the API and the browser."""

    def __init__(self, piece):
        self.piece = piece
        self.name = piece.key
        self.title = piece.title
        self.prefix = piece.key
        self.out_dir = INTERIORS_OUTPUT / piece.key

    @property
    def target(self):
        """The piece's picture in the game, which accepting writes."""
        return interiors.ASSETS / 'furniture' / f'{self.piece.key}.png'


@dataclass
class FurnitureSheet:
    """What is sent for a piece - the painted pieces blown up, and the prompt - shaped like a
    sheets.FrameSheet for the API, the browser and the answers."""

    subject: FurnitureSubject
    surface: pygame.Surface
    path: Path
    prompt: str
    sketched: bool = True
    layout: str = LAYOUT
    pose: str = POSE

    @property
    def name(self):
        return f'{self.subject.title} picture'


def references():
    """The painted pieces shown for the style, those there are."""
    found = []
    for key in REFERENCES:
        path = interiors.ASSETS / 'furniture' / f'{key}.png'
        if path.is_file():
            found.append(pygame.image.load(str(path)).convert_alpha())
    return found


def reference_sheet():
    """The painted pieces in a row on the room's dark, standing on one line, SHEET_SCALE times their size."""
    pieces = references()
    if not pieces:
        raise OSError('no painted furniture to show; run build_tools/Interior_Painter/paint_interiors.py --write')
    w = sum(p.get_width() for p in pieces) + GAP * (len(pieces) + 1)
    h = max(p.get_height() for p in pieces) + 2 * GAP
    sheet = pygame.Surface((w, h))
    sheet.fill(SHEET_BG)
    x = GAP
    for piece in pieces:
        sheet.blit(piece, (x, h - GAP - piece.get_height()))
        x += piece.get_width() + GAP
    return pygame.transform.scale(sheet, (w * SHEET_SCALE, h * SHEET_SCALE))


def prompt_for(piece):
    w, h = piece.size or (48, 48)
    return PROMPT_TEMPLATE.format(scale=SHEET_SCALE, title=piece.title.lower(), description=piece.description,
                                  w=w, h=h, sw=w * SHEET_SCALE, sh=h * SHEET_SCALE)


def make_sheet(subject):
    """The sheet and prompt for `subject`, written to its output folder.

    Raises:
        pygame.error, OSError: If the pieces cannot be read or the sheet not written.
    """
    surface = reference_sheet()
    subject.out_dir.mkdir(parents=True, exist_ok=True)
    path = subject.out_dir / SHEET_FILE
    prompt = prompt_for(subject.piece)
    pygame.image.save(surface, str(path))
    path.with_suffix('.txt').write_text(prompt, encoding='utf-8')
    return FurnitureSheet(subject, surface, path, prompt)


# ---------------------------------------------------------------- cutting an answer out

def _background_mask(image):
    """The pixels the border's colour reaches (not only near it in colour: joined to the border)."""
    w, h = image.get_size()
    border = [image.get_at((x, y))[:3] for x in range(0, w, max(1, w // 40)) for y in (0, h - 1)]
    border += [image.get_at((x, y))[:3] for y in range(0, h, max(1, h // 40)) for x in (0, w - 1)]
    colour = max(set(border), key=border.count)
    like = pygame.mask.from_threshold(image, colour, (BACKGROUND_REACH,) * 3 + (255,))
    reached = pygame.mask.Mask((w, h))
    for component in like.connected_components():
        rects = component.get_bounding_rects()
        if any(r.left == 0 or r.top == 0 or r.right == w or r.bottom == h for r in rects):
            reached.draw(component, (0, 0))
    return reached


def cut_out(image, size):
    """The furniture in an answer, alone and shrunk to stand in a canvas of `size`, see the module.

    Raises:
        ValueError: If nothing is left once the background is taken away.
    """
    image = image.convert_alpha()
    background = _background_mask(image)
    thing = background.copy()
    thing.invert()
    parts = thing.connected_components(minimum=50)
    if not parts:
        raise ValueError('nothing is left once the background is taken away')
    biggest = max(parts, key=lambda m: m.count())
    box = biggest.get_bounding_rects()[0]
    for r in biggest.get_bounding_rects()[1:]:
        box.union_ip(r)
    alone = pygame.Surface(box.size, pygame.SRCALPHA)
    keep = biggest.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
    alone.blit(image, (0, 0), box)
    alone.blit(keep, (0, 0), box, special_flags=pygame.BLEND_RGBA_MULT)
    # Shrunk premultiplied, so the colours at its edge do not take on the magenta
    tw, th = size
    factor = min(tw / box.w, th / box.h)
    small_size = (max(1, round(box.w * factor)), max(1, round(box.h * factor)))
    small = pygame.transform.smoothscale(alone.premul_alpha(), small_size)
    out = pygame.Surface(size, pygame.SRCALPHA)
    ox, oy = (tw - small_size[0]) // 2, th - small_size[1]
    for y in range(small_size[1]):
        for x in range(small_size[0]):
            r, g, b, a = small.get_at((x, y))
            if a >= ALPHA_FROM:
                out.set_at((ox + x, oy + y), (min(255, r * 255 // a), min(255, g * 255 // a),
                                              min(255, b * 255 // a), 255))
    return out


class FurnitureResult:
    scale = 1.0

    def __init__(self, path, size):
        image = pygame.image.load(str(path))
        self.output = cut_out(image, size)
        self.scale = size[0] / image.get_width()


class FurnitureDetail:
    """One answer and the sprite accepting it would make."""

    def __init__(self, subject, entry):
        self.subject = subject
        self.entry = entry
        self.path = subject.out_dir / entry.image
        image = pygame.image.load(str(self.path))
        entry.width, entry.height = image.get_size()
        self.result = None
        self.error = ''
        try:
            self.result = FurnitureResult(self.path, subject.piece.size or (48, 48))
        except Exception as exc:
            self.error = f'Cannot use this image: {exc}'
        self.preview = None

    def toggle_hole(self, pos):
        """Nothing to click open: the background is found by itself."""


def save_picture(subject, output):
    """Write the piece's picture, keeping one it replaces, and paint the pieces again for its catalog entry.

    Returns:
        The status message.
    """
    path = subject.target
    replaced = path.is_file()
    if replaced:
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
        backup = subject.out_dir / REPLACED_DIR / f'{stamp}_{path.name}'
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(path.read_bytes())
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(output, str(path))
    interiors.paint_pieces()
    return (f'{"Replaced" if replaced else "Saved"} furniture/{path.name}, and its catalog entry; '
            f'place it in a room from the furniture collection in Tiled')
