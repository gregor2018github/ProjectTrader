"""The farm's things painted by code: troughs, the well and barrel, the fence and gates, the tools, eggs, chickens.

Every picture here is painted pixel by pixel by a painter in this folder, not by the image model:

    troughs          trough_painter.py       empty, and a quarter to brim full of water, grain and each food
    water            farm_water_painter.py   the farm's well, the water barrel full and at each lower level
    fences           farm_fence_painter.py   the farm fence's pieces and its gates, shut and open
    tools            bucket_painter.py,      the bucket empty and full, the building hammer, the felling axe
                     hammer_painter.py,
                     axe_painter.py
    animals          (the game itself)       the eggs lying in a pen (farm_eggs_view.py) and the chickens
                                             (chicken_look.py): no files, painted while the game runs

For each picture with a file this reads the file the game loads and paints it again, so the area can say
whether the file is as its painter paints it now ("as painted"), was painted by an older painter
("differs") or is missing; ``paint(tab)`` writes a tab's pictures that differ, keeping what it replaces
in build_tools/output/farm_items/replaced/.

The painters are imported only when first needed: some set SDL_VIDEODRIVER to "dummy" on import, which
must not happen before the Sprite Manager has opened its window (``_painter`` puts it back).
"""

import importlib
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional

import pygame

from theme import ROOT

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HOUSES = ROOT / 'assets' / 'map_sprites' / 'houses'
PICTURES = ROOT / 'assets' / 'pictures'
REPLACED = ROOT / 'build_tools' / 'output' / 'farm_items' / 'replaced'

TABS = (('troughs', 'Troughs'), ('water', 'Well & barrel'), ('fences', 'Fence & gates'),
        ('tools', 'Tools'), ('animals', 'Eggs & chickens'))
AS_PAINTED, DIFFERS, MISSING, IN_GAME = 'as painted', 'differs', 'missing', 'in game'


@dataclass
class Item:
    key: str                                   # unique over the area
    title: str
    tab: str
    paint: Callable[[], pygame.Surface]        # the picture as its painter paints it now
    path: Optional[Path] = None                # the file the game loads; None: painted while the game runs
    note: str = ''
    _painted: Optional[pygame.Surface] = field(default=None, repr=False)
    _state: Optional[str] = field(default=None, repr=False)

    def painted(self):
        if self._painted is None:
            self._painted = self.paint()
        return self._painted

    def file_picture(self):
        if self.path is None or not self.path.is_file():
            return None
        return pygame.image.load(str(self.path))

    def state(self):
        """AS_PAINTED, DIFFERS, MISSING or IN_GAME; worked out once (``forget`` or ``paint`` again)."""
        if self._state is None:
            self._state = self._compare()
        return self._state

    def _compare(self):
        if self.path is None:
            return IN_GAME
        old = self.file_picture()
        if old is None:
            return MISSING
        new = self.painted()
        if old.get_size() != new.get_size():
            return DIFFERS
        same = pygame.image.tobytes(old.convert_alpha(), 'RGBA') == \
            pygame.image.tobytes(new.convert_alpha(), 'RGBA')
        return AS_PAINTED if same else DIFFERS

    def shown(self):
        """What the card shows: the game's file if there is one, else what the painter paints."""
        return self.file_picture() or self.painted()


def _painter(name, reload=False):
    """Import (or reload) a painter of this folder without letting it switch SDL's video driver."""
    before = os.environ.get('SDL_VIDEODRIVER')
    try:
        module = sys.modules.get(name)
        if reload and module is not None:
            return importlib.reload(module)
        return importlib.import_module(name)
    finally:
        if before is None:
            os.environ.pop('SDL_VIDEODRIVER', None)
        else:
            os.environ['SDL_VIDEODRIVER'] = before


def _title(text):
    return text.replace('_', ' ').capitalize()


def _troughs():
    painter = _painter('trough_painter')
    items = []
    for name in painter.names():
        if name == 'trough_empty':
            title = 'Empty'
        else:
            _, kind, level = name.split('_')
            title = f"{'Grain' if kind == 'feed' else kind.capitalize()} {level}/{painter.LEVELS}"
        items.append(Item(name, title, 'troughs', lambda n=name: painter.paint(n),
                          HOUSES / 'troughs' / f'{name}.png'))
    return items


def _water():
    painter = _painter('farm_water_painter')
    titles = {'farm_well.png': 'Farm well', 'water_barrel.png': 'Water barrel, full'}
    items = []
    for name, paint in painter.PICTURES.items():
        title = titles.get(name) or \
            f"Water barrel, {name[len('water_barrel_'):-4]}/{painter.BARREL_LEVELS}"
        items.append(Item(name[:-4], title, 'water', paint, HOUSES / 'farm_water' / name))
    return items


def _fences():
    painter = _painter('farm_fence_painter')
    cache = {}

    def paint(rel):
        if not cache:
            cache.update(painter.pictures())         # paints them all at once
        return cache[rel]

    items = []
    for rel in painter.pictures():
        stem = Path(rel).stem
        if stem.startswith('farm_fence_'):
            way, n = stem[len('farm_fence_')], stem[-1]
            title = f"Fence {'across' if way == 'h' else 'down'}, {n} tile{'s' if n != '1' else ''}"
        else:                                          # farm_gate_<h|v><n>_<state>
            spec, state = stem[len('farm_gate_'):].split('_', 1)
            title = f"Gate {'across' if spec[0] == 'h' else 'down'} {spec[1]}, {state.replace('_', ' ')}"
        items.append(Item(stem, title, 'fences', lambda r=rel: paint(r), HOUSES / rel))
    return items


def _tools():
    bucket = _painter('bucket_painter')
    hammer = _painter('hammer_painter')
    axe = _painter('axe_painter')
    return [Item('tool_bucket', 'Bucket, empty', 'tools', lambda: bucket.paint(False), PICTURES / bucket.OUT_EMPTY),
            Item('tool_bucket_full', 'Bucket, full', 'tools', lambda: bucket.paint(True), PICTURES / bucket.OUT_FULL),
            Item('tool_building_hammer', 'Building hammer', 'tools', hammer.paint, PICTURES / hammer.OUT_NAME),
            Item('tool_felling_axe', 'Felling axe', 'tools', axe.paint, PICTURES / axe.OUT_NAME)]


def _animals():
    from src.models.chickens import COLOUR_NAMES
    from src.models.figurines.animals import chicken_look as look
    from src.ui.layout_modules import farm_eggs_view as eggs
    width = round(eggs.EGG_TILES * 32)                 # as wide as on the map at 32 px a tile
    items = [Item(f'egg_{shell}', f'Egg on the ground, shell {shell + 1}', 'animals',
                  lambda s=shell: eggs.egg_sprite(s, width), note=f'{width} px wide, as on the map')
             for shell in range(len(eggs.SHELLS))]
    items.append(Item('chick', 'Chick, just hatched', 'animals', lambda: look.standing(youth=1.0),
                      note='youth 1.0, drawn smaller in the game'))
    for colour in look.COLOURS:
        odds = look.COLOUR_ODDS.get(colour)
        note = f'{odds / 100:g} % of hens' if odds is not None else ''
        items.append(Item(f'chicken_{colour}', f'Hen, {COLOUR_NAMES.get(colour, _title(colour)).lower()}',
                          'animals', lambda c=colour: look.standing(colour=c), note=note))
    return items


_BUILDERS = {'troughs': _troughs, 'water': _water, 'fences': _fences, 'tools': _tools, 'animals': _animals}
_items = {}


def items(tab) -> List[Item]:
    if tab not in _items:
        _items[tab] = _BUILDERS[tab]()
    return _items[tab]


def forget():
    """Paint everything again on the next look: after a painter was changed, or the files were written."""
    _items.clear()
    for name in ('trough_painter', 'farm_water_painter', 'farm_fence_painter', 'bucket_painter',
                 'hammer_painter', 'axe_painter'):
        if name in sys.modules:
            _painter(name, reload=True)


def tally():
    """[(tab title, as painted, with a file)] over the tabs whose pictures are files."""
    rows = []
    for key, title in TABS:
        filed = [item for item in items(key) if item.path is not None]
        if filed:
            rows.append((title, sum(item.state() == AS_PAINTED for item in filed), len(filed)))
    return rows


def files():
    """Every file the area shows, for the start page's "today"."""
    return [item.path for key, _ in TABS for item in items(key) if item.path is not None and item.path.is_file()]


def paint(tab):
    """Write the tab's pictures that are missing or differ from what their painter paints now; the files
    written. What is replaced is kept in REPLACED."""
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    written = []
    for item in items(tab):
        state = item.state()
        if state not in (MISSING, DIFFERS):
            continue
        if state == DIFFERS:
            REPLACED.mkdir(parents=True, exist_ok=True)
            (REPLACED / f'{item.path.stem}_{stamp}.png').write_bytes(item.path.read_bytes())
        item.path.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(item.painted(), str(item.path))
        item._state = None
        written.append(item.path)
    return written
