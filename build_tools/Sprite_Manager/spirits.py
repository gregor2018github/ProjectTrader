"""The spirits: figures that are not townsfolk, and so neither walk nor are made from the chibi.

So far only the churchyard ghost. A spirit floats: it has no walk frames, only a standing sprite for each
of the four directions it heads in, <key>_<direction>_static.png in
assets/map_sprites/figurines/spirits/<key>/, which the game bobs up and down (more while it moves, less
while it hangs still) and draws see-through.

Its four sprites are made in one go from a pre-drawing (ghost_sketch.py paints the ghost's), on a 2 x 4
sheet:

    | reference front | reference left | reference right | reference back |   a townsperson's standing
    | sketch front    | sketch left    | sketch right    | sketch back    |   sprites, for style and scale;
                                                                                under them the red frames
                                                                                with the pre-drawing

Every cell is the townsfolk's sprite size (SPRITE_SIZE) with a margin round it, so the sheet is at the
game's scale: an answer is cut into its bottom four cells by their share of the picture, each cut out of
its white background (extraction.Extraction) and scaled back by the answer's size against the sheet's,
and put on a canvas of SPRITE_SIZE where the pre-drawing stood, so a ghost drawn floating stays afloat.

The sketches live in build_tools/output/spirits/<key>/sketches/ (painted on first use; edit them in any
paint program, or paint them anew), the sheet, its prompt, the answers and review.json beside them.
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pygame

import ghost_sketch
from extraction import Extraction
from theme import NPC_DIR, OUTPUT_DIR, ROOT

SPIRITS_DIR = ROOT / 'assets' / 'map_sprites' / 'figurines' / 'spirits'
SPIRITS_OUTPUT = OUTPUT_DIR / 'spirits'
DIRECTIONS = ('front', 'left', 'right', 'back')
SPRITE_SIZE = (208, 336)            # the townsfolk's standing sprites
MARGIN = 28                         # round each sprite in its cell
CELL = (SPRITE_SIZE[0] + 2 * MARGIN, SPRITE_SIZE[1] + 2 * MARGIN)
FRAME_RED = (220, 20, 20)           # as extraction.FRAME_RED, which it takes for background
FRAME_W = 4
LINE = (200, 200, 200)              # between the cells
LAYOUT = '2x4'
POSE = 'standing'                   # the four are one answer, booked under this pose
SHEET_FILE = 'sheet.png'
SKETCH_DIR = 'sketches'
REPLACED_DIR = 'replaced'
CUT_INSET = FRAME_W + 4             # sheet pixels cut off each bottom cell's edge, the red frame with them

PROMPT = """\
The attached picture is a 2 x 4 grid of pixel-art sprites for my medieval trading game "Merchant's Rise", seen from the game's slightly-above front view.

Top row: {reference}, a townsperson of the game, standing still, seen from the front, facing left, facing right and from behind. This is the art style to copy, and the size.

Bottom row, in the red frames: a rough pre-drawing of {name} in the same four directions: from the front, heading left, heading right and from behind. {about}

Draw {name} properly in each red frame, following its pre-drawing: the same shape, pose, size and place in the frame, the same colours, and the same features (hood, face, hands, the wisp instead of legs). Make it a finished sprite in exactly the style of the top row: the same chunky pixel art with big square pixels of the same size (not finer), the same dark outline, the same simple shading with few shades per colour, the same light from the top left, the same chibi proportions. The four must be clearly the same figure, turned.

- It floats: no legs, no feet, no ground, no shadow. Keep the bottom of the wisp where the pre-drawing has it.
- No pure white anywhere on it, no glow, no transparency, no motion lines: only the figure, on the plain white background.
- Change nothing in the top row, and draw nothing outside the red frames. Output the full 2 x 4 grid.
"""


@dataclass
class Spirit:
    """One spirit: its four standing sprites in the game, its pre-drawing and its answers."""

    key: str
    title: str
    about: str                      # what it is, for the prompt
    painter: object                 # paint(direction) -> Surface of SPRITE_SIZE: its first pre-drawing
    reference: Path = field(default=NPC_DIR / 'commons_gregory')
    reference_prefix: str = 'gregory'

    @property
    def name(self):
        return self.title

    @property
    def prefix(self):
        return self.key

    @property
    def folder(self):
        return SPIRITS_DIR / self.key

    @property
    def out_dir(self):
        return SPIRITS_OUTPUT / self.key

    def sprite_path(self, direction):
        return self.folder / f'{self.key}_{direction}_static.png'

    def sketch_path(self, direction):
        return self.out_dir / SKETCH_DIR / f'{self.key}_{direction}_sketch.png'

    def sprite(self, direction):
        """Its standing sprite in the game, or None."""
        return _load(self.sprite_path(direction))

    def done(self):
        return sum(self.sprite_path(d).is_file() for d in DIRECTIONS)

    @staticmethod
    def needed():
        return len(DIRECTIONS)

    def sketch(self, direction):
        """The pre-drawing of one direction, painted and saved the first time."""
        path = self.sketch_path(direction)
        if not path.is_file():
            self.paint_sketch(direction)
        return _load(path) or self.painter(direction)

    def paint_sketch(self, direction):
        path = self.sketch_path(direction)
        path.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(self.painter(direction), str(path))

    def repaint_sketches(self):
        """The painter's pre-drawing again, over any edited by hand."""
        for direction in DIRECTIONS:
            self.paint_sketch(direction)

    def reference_sprite(self, direction):
        return _load(self.reference / f'{self.reference_prefix}_{direction}_static.png')

    @property
    def reference_title(self):
        return self.reference_prefix.capitalize()


def _load(path):
    try:
        return pygame.image.load(str(path)).convert_alpha() if Path(path).is_file() else None
    except (pygame.error, OSError):
        return None


GHOST = Spirit(
    'ghost', 'the churchyard ghost',
    'It is the ghost of a townsperson buried in the churchyard, in his medieval burial shroud: long linen '
    'wound over his head as a big round hood, a pale gaunt face inside it with dark hollow eyes and a small '
    'sad open mouth, thin pale hands hanging limp from the sleeves, and no legs: below the waist the shroud '
    'narrows into a ragged wisp that trails behind him when he heads sideways and curls to one side seen '
    'from the front or back. Pale blue-grey and cold mint-grey linen, the folds a darker slate blue, the '
    'face and hands a faint greenish white, a dark slate-blue outline. Eerie and sad, not funny.',
    ghost_sketch.paint)

SPIRITS = (GHOST,)


@dataclass
class SpiritSheet:
    """What is sent for a spirit, shaped like a sheets.FrameSheet for the API, the browser and the answers."""

    subject: Spirit
    surface: pygame.Surface
    path: Path
    prompt: str
    sketched: bool = True
    layout: str = LAYOUT
    pose: str = POSE

    @property
    def name(self):
        return f'{self.subject.title[0].upper()}{self.subject.title[1:]}, four directions'


def sprite_place(cell_rect):
    """Where a sprite of SPRITE_SIZE stands in its cell."""
    return pygame.Rect(cell_rect.x + MARGIN, cell_rect.y + MARGIN, *SPRITE_SIZE)


def cell_rect(row, col):
    return pygame.Rect(col * CELL[0], row * CELL[1], *CELL)


def build_sheet(spirit):
    """The 2 x 4 sheet: the reference figure on top, the pre-drawing in red frames under it."""
    surface = pygame.Surface((CELL[0] * len(DIRECTIONS), CELL[1] * 2))
    surface.fill((255, 255, 255))
    for col, direction in enumerate(DIRECTIONS):
        reference = spirit.reference_sprite(direction)
        if reference is not None:
            surface.blit(reference, reference.get_rect(midbottom=sprite_place(cell_rect(0, col)).midbottom))
        bottom = cell_rect(1, col)
        surface.blit(spirit.sketch(direction), sprite_place(bottom))
        pygame.draw.rect(surface, FRAME_RED, bottom.inflate(-8, -8), FRAME_W)
    for col in range(1, len(DIRECTIONS)):
        pygame.draw.line(surface, LINE, (col * CELL[0], 0), (col * CELL[0], surface.get_height()))
    pygame.draw.line(surface, LINE, (0, CELL[1]), (surface.get_width(), CELL[1]))
    return surface


def prompt_for(spirit):
    return PROMPT.format(reference=spirit.reference_title, name=spirit.title, about=spirit.about)


def make_sheet(spirit):
    """The sheet and its prompt, written to the spirit's output folder.

    Raises:
        pygame.error, OSError: If it cannot be written.
    """
    surface = build_sheet(spirit)
    spirit.out_dir.mkdir(parents=True, exist_ok=True)
    path = spirit.out_dir / SHEET_FILE
    prompt = prompt_for(spirit)
    pygame.image.save(surface, str(path))
    path.with_suffix('.txt').write_text(prompt, encoding='utf-8')
    return SpiritSheet(spirit, surface, path, prompt)


def sheet_size():
    return CELL[0] * len(DIRECTIONS), CELL[1] * 2


def cut_answer(path):
    """{direction: Surface of SPRITE_SIZE} cut out of an answer's bottom row, each where its pre-drawing
    stood; a direction whose cell holds nothing is left out.

    Raises:
        pygame.error, OSError: If the answer cannot be read.
    """
    image = pygame.image.load(str(path)).convert()
    sheet_w, sheet_h = sheet_size()
    fx, fy = image.get_width() / sheet_w, image.get_height() / sheet_h
    sprites = {}
    for col, direction in enumerate(DIRECTIONS):
        cell = cell_rect(1, col).inflate(-2 * CUT_INSET, -2 * CUT_INSET)
        scaled = pygame.Rect(round(cell.x * fx), round(cell.y * fy), round(cell.w * fx), round(cell.h * fy))
        scaled = scaled.clip(image.get_rect())
        extraction = Extraction(image.subsurface(scaled).copy())
        if extraction.sprite is None:
            continue
        cut = extraction.sprite
        size = (max(1, round(cut.get_width() / fx)), max(1, round(cut.get_height() / fy)))
        cut = pygame.transform.smoothscale(cut, size)
        # where it stood in the cell, on the canvas the pre-drawing stood on
        place = sprite_place(cell_rect(1, col))
        x = round((scaled.x + extraction.bbox.x) / fx) - place.x
        y = round((scaled.y + extraction.bbox.y) / fy) - place.y
        canvas = pygame.Surface(SPRITE_SIZE, pygame.SRCALPHA)
        x = max(0, min(SPRITE_SIZE[0] - size[0], x)) if size[0] <= SPRITE_SIZE[0] else 0
        y = max(0, min(SPRITE_SIZE[1] - size[1], y)) if size[1] <= SPRITE_SIZE[1] else 0
        canvas.blit(cut, (x, y))
        sprites[direction] = canvas
    return sprites


def save_sprites(spirit, sprites):
    """Write the cut sprites into the game, keeping any they replace in the output's replaced/.

    Returns:
        The status message.

    Raises:
        pygame.error, OSError: If they cannot be written.
    """
    spirit.folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    replaced = 0
    for direction, surface in sprites.items():
        path = spirit.sprite_path(direction)
        if path.is_file():
            backup = spirit.out_dir / REPLACED_DIR / f'{stamp}_{path.name}'
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(path.read_bytes())
            replaced += 1
        pygame.image.save(surface, str(path))
    names = ', '.join(sorted(spirit.sprite_path(d).name for d in sprites))
    return f'Saved {names}' + (f' ({replaced} old ones kept in replaced/)' if replaced else '')
