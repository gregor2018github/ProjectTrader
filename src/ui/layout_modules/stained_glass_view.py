"""Drawing stained glass and the sun's coloured light in a room (docs/interior_church.md, 4 and 9).

The rules are models/interior/stained_glass.py; interior_view.py calls these:

- `add_patches`, while it makes the room's light: each south window's patch of coloured light on the
  floor, the two patches made nearest the hour cross-faded, as strong as the sun gets through.
- `draw_glass`, after the light: the room's glass picture (`glass.png`, as big as the room: the
  windows' panes and nothing else) multiplied by how bright the day is, so the glass glows by day and is
  dark at night, never darkened by the room's own light.
- `draw_shafts`, after the light: the light's way through the dusty air from each window to its patch,
  soft and faint, and the motes glinting in it.

A patch is made once per window and moment (`STEPS` of them) at the room's own pixels: soft panes of its
glass's colours, faded at the edges, turned along the light. Each is scaled once per zoom.
"""

import math
from typing import Dict, List, Optional, Sequence, Tuple

import pygame

from ...models.daylight import sun_hour
from ...models.interior import stained_glass as sg

#: A patch's panes: across the light, and along it
PANES = (2, 3)
#: How soft a patch's panes run into each other (the panes are blurred down to this share and back)
SOFTNESS = 0.2
#: How much of the patch's light the shaft through the air carries, and how it is blurred
SHAFT = (34, 30, 22)
SHAFT_BLUR = 6
MOTE = (150, 136, 104)

_patches: Dict[Tuple, pygame.Surface] = {}
_scaled: Dict[Tuple, pygame.Surface] = {}


def _cached(key: Tuple, make) -> pygame.Surface:
    if key not in _patches:
        if len(_patches) > 256:
            _patches.clear()
            _scaled.clear()
        _patches[key] = make()
    return _patches[key]


def _at_scale(key: Tuple, surface: pygame.Surface, scale: float) -> pygame.Surface:
    skey = key + (scale,)
    if skey not in _scaled:
        w, h = surface.get_size()
        _scaled[skey] = pygame.transform.smoothscale(surface, (max(1, round(w * scale)), max(1, round(h * scale))))
    return _scaled[skey]


def patch_picture(colours: Sequence[Tuple[int, int, int]], length: int, across: int, seed: str) -> pygame.Surface:
    """A patch lying along the x axis: soft panes of the glass's colours, each next to another colour,
    fading out to black at its edges (black adds nothing to the light)."""
    rows, cols = PANES
    small = pygame.Surface((cols, rows))
    offset = sum(seed.encode()) % len(colours)
    for y in range(rows):
        for x in range(cols):
            small.set_at((x, y), colours[(x * 2 + y * 3 + offset) % len(colours)])
    big = pygame.transform.scale(small, (length, across))
    soft = pygame.transform.smoothscale(big, (max(1, round(length * SOFTNESS)), max(1, round(across * SOFTNESS))))
    big = pygame.transform.smoothscale(soft, (length, across))
    mask = pygame.Surface((length, across))
    for y in range(across):
        for x in range(length):
            d = math.hypot((x + 0.5 - length / 2) / (length / 2), (y + 0.5 - across / 2) / (across / 2))
            f = max(0.0, min(1.0, (1 - d) / 0.45))
            v = round(255 * f * f * (3 - 2 * f))
            mask.set_at((x, y), (v, v, v))
    big.blit(mask, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return big


def _patch(window: sg.SideWindow, wall_x: float, k: int) -> Tuple[pygame.Surface, Tuple[float, float]]:
    """The k-th moment's patch of `window`, turned along the light, and its middle in the room."""
    centre, angle, length = sg.patch_place(wall_x, window.y, sg.step_hour(k), window.side)

    def make():
        flat = patch_picture(window.colours, round(length), round(window.width + sg.SPREAD), window.seed)
        return pygame.transform.rotate(flat, angle)
    return _cached((window.seed, wall_x, window.y, k), make), centre


def _shaft(window: sg.SideWindow, wall_x: float, k: int) -> Tuple[pygame.Surface, Tuple[float, float]]:
    """The k-th moment's shaft of light from `window` to its patch, soft, and its top-left in the room."""
    centre, _, _ = sg.patch_place(wall_x, window.y, sg.step_hour(k), window.side)
    wx, wy = wall_x, window.y
    cx, cy = centre
    dx, dy = cx - wx, cy - wy
    n = math.hypot(dx, dy) or 1.0
    px, py = -dy / n, dx / n
    a, b = window.width / 2, (window.width + sg.SPREAD) / 2
    quad = [(wx + px * a, wy + py * a), (wx - px * a, wy - py * a), (cx - px * b, cy - py * b), (cx + px * b, cy + py * b)]
    left = min(x for x, _ in quad) - SHAFT_BLUR * 2
    top = min(y for _, y in quad) - SHAFT_BLUR * 2
    w = round(max(x for x, _ in quad) - left + SHAFT_BLUR * 2)
    h = round(max(y for _, y in quad) - top + SHAFT_BLUR * 2)

    def make():
        layer = pygame.Surface((w, h))
        pygame.draw.polygon(layer, SHAFT, [(x - left, y - top) for x, y in quad])
        small = pygame.transform.smoothscale(layer, (max(1, w // SHAFT_BLUR), max(1, h // SHAFT_BLUR)))
        return pygame.transform.smoothscale(small, (w, h))
    return _cached(("shaft", window.seed, wall_x, window.y, k), make), (left, top)


def _faded(surface: pygame.Surface, k: float) -> pygame.Surface:
    copy = surface.copy()
    v = max(0, min(255, round(255 * k)))
    copy.fill((v, v, v), special_flags=pygame.BLEND_RGB_MULT)
    return copy


def add_patches(light: pygame.Surface, origin: Tuple[int, int], to_screen, scale: float, wall_x: float,
                windows: Sequence[sg.SideWindow], moment, clouds: float = 0.0, storm: float = 0.0) -> None:
    """Add the south windows' patches to the room's `light` (a surface at the view's `origin`)."""
    strength = sg.patch_strength(moment, clouds, storm)
    steps = sg.steps_at(sun_hour(moment))
    if strength <= 0 or not steps:
        return
    for window in windows:
        if not sg.has_sun(window.side):
            continue
        for k, weight in steps:
            if weight <= 0:
                continue
            patch, (cx, cy) = _patch(window, wall_x, k)
            scaled = _faded(_at_scale((window.seed, wall_x, window.y, k), patch, scale), strength * weight)
            sx, sy = to_screen(cx, cy)
            light.blit(scaled, (round(sx - origin[0] - scaled.get_width() / 2),
                                round(sy - origin[1] - scaled.get_height() / 2)), special_flags=pygame.BLEND_RGB_ADD)


def draw_shafts(screen: pygame.Surface, to_screen, scale: float, wall_x: float, windows: Sequence[sg.SideWindow],
                moment, clouds: float = 0.0, storm: float = 0.0, seconds: float = 0.0) -> None:
    """After the light: each south window's shaft through the air and the dust glinting in it."""
    strength = sg.patch_strength(moment, clouds, storm)
    steps = sg.steps_at(sun_hour(moment))
    if strength <= 0 or not steps:
        return
    pixel = max(1, round(scale))
    for window in windows:
        if not sg.has_sun(window.side):
            continue
        for k, weight in steps:
            if weight <= 0:
                continue
            shaft, pos = _shaft(window, wall_x, k)
            scaled = _faded(_at_scale(("shaft", window.seed, wall_x, window.y, k), shaft, scale), strength * weight)
            screen.blit(scaled, to_screen(*pos), special_flags=pygame.BLEND_RGB_ADD)
        hour = sun_hour(moment)
        centre, _, _ = sg.patch_place(wall_x, window.y, hour, window.side)
        dx, dy = centre[0] - wall_x, centre[1] - window.y
        n = math.hypot(dx, dy) or 1.0
        px, py = -dy / n, dx / n
        for u, v, glint in sg.motes(window.seed, seconds):
            across = (window.width + sg.SPREAD * u) * v * 1.4
            x, y = wall_x + dx * u + px * across, window.y + dy * u + py * across
            k = glint * strength
            if k < 0.08:
                continue
            colour = tuple(round(c * k) for c in MOTE)
            sx, sy = to_screen(x, y)
            screen.fill(colour, pygame.Rect(sx, sy, pixel, pixel), special_flags=pygame.BLEND_RGB_ADD)


def draw_glass(screen: pygame.Surface, glass: Optional[pygame.Surface], at: Tuple[int, int], moment,
               clouds: float = 0.0, storm: float = 0.0) -> None:
    """After the light: the room's glass (already scaled to the view, placed at `at`), as bright as the day."""
    if glass is None:
        return
    colour = tuple(min(255, round(c / GLASS_STEP) * GLASS_STEP) for c in sg.glass_light(moment, clouds, storm))
    key = (id(glass), glass.get_size(), colour)
    lit = _lit_glass.get(key)
    if lit is None:
        if len(_lit_glass) > 8:
            _lit_glass.clear()
        lit = _lit_glass[key] = glass.copy()
        lit.fill((*colour, 255), special_flags=pygame.BLEND_RGBA_MULT)
    screen.blit(lit, at)


#: The glass is lit again only when its light has changed by this much in a channel
GLASS_STEP = 6
_lit_glass: Dict[Tuple, pygame.Surface] = {}
