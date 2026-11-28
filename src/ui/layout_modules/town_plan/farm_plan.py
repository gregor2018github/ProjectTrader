"""The player's chicken farm on the town plan.

The plan's ink is engraved once per zoom level while the game loads
(``engraving.py``), but the farm is bought and built while playing, so it is
drawn on a layer of its own over the engraving: the land owned washed green and
ringed in the gold of the player's property, the pens in straw, fences as the
plan's palisades, gates as a gap between two posts, coops as roofs, troughs,
the barrel and the well. Anything still being built is only outlined, dashed.

The layer covers the land owned and is made again only when the zoom level, the
land or what is built changes (``FarmPlan.draw``), so a frame costs one blit.
``FarmPlan.at`` says what of the farm lies under a point, for the tooltip.
"""

import datetime
from typing import Optional, Tuple

import pygame

from . import glyphs
from .style import BRIDGE_WASH, FIELD_WASH, GOLD_INK, INK, INK_FADED, TREE_WASH
from ....sim.farm.config import COOPS, GATE, TROUGH, WATER_BARREL, WELL

#: The land owned: a light green wash
LAND_WASH = TREE_WASH
LAND_WASH_ALPHA = 55
#: A pen (a region closed all round with a gate): straw over it
PEN_WASH = FIELD_WASH
PEN_WASH_ALPHA = 120
#: A trough's planks
TROUGH_WASH = BRIDGE_WASH
#: How far a fence or gate may be from the pointer and still be hovered, in screen pixels
EDGE_REACH_PX = 2


def _edge_ends(edge: Tuple[int, int, str], tile: int) -> Tuple[Tuple[int, int], Tuple[int, int]]:
    """A fence or gate's two ends in world pixels: along the top (h) or the left (v) of its tile."""
    x, y, way = edge
    start = (x * tile, y * tile)
    return start, ((x + 1) * tile, y * tile) if way == "h" else (x * tile, (y + 1) * tile)


def _dashed(surface: pygame.Surface, start, end, color, dash: int) -> None:
    (x0, y0), (x1, y1) = start, end
    length = max(abs(x1 - x0), abs(y1 - y0))
    if length <= 0:
        return
    for i in range(0, int(length), dash * 2):
        a, b = i / length, min(i + dash, length) / length
        pygame.draw.line(surface, color, (x0 + (x1 - x0) * a, y0 + (y1 - y0) * a),
                         (x0 + (x1 - x0) * b, y0 + (y1 - y0) * b))


def _dashed_rect(surface: pygame.Surface, rect: pygame.Rect, color, dash: int) -> None:
    corners = (rect.topleft, rect.topright, rect.bottomright, rect.bottomleft)
    for i in range(4):
        _dashed(surface, corners[i], corners[(i + 1) % 4], color, dash)


class FarmPlan:
    """The farm's layer on the town plan, kept until the farm or the zoom level changes."""

    def __init__(self) -> None:
        self._key: Optional[Tuple] = None
        self._layer: Optional[pygame.Surface] = None
        #: The layer's top-left corner in world pixels
        self._origin: Tuple[int, int] = (0, 0)

    # -- drawing --------------------------------------------------------------

    @staticmethod
    def _signature(farm) -> Tuple:
        structures = tuple((s.id, s.kind, s.tile, s.way, s.built)
                           for s in sorted(farm.layout.structures.values(), key=lambda s: s.id))
        return tuple(sorted(farm.land.owned)), structures

    def draw(self, screen: pygame.Surface, farm, land_topleft: Tuple[int, int], scale: float,
             px_per_tile: float, tile: int) -> None:
        """Draw the farm on the plan, whose land (world pixel 0, 0) lies at ``land_topleft`` on the screen."""
        if farm is None or not farm.land.owned:
            return
        key = (px_per_tile, self._signature(farm))
        if key != self._key:
            self._key = key
            self._layer, self._origin = self._make(farm, scale, px_per_tile, tile)
        ox, oy = self._origin
        screen.blit(self._layer, (land_topleft[0] + round(ox * scale), land_topleft[1] + round(oy * scale)))

    def _make(self, farm, scale: float, ppt: float, tile: int) -> Tuple[pygame.Surface, Tuple[int, int]]:
        land = farm.land
        rects = [pygame.Rect(*(v * tile for v in land.plot_rect_tiles(plot))) for plot in land.owned]
        bounds = rects[0].unionall(rects[1:]).inflate(tile * 2, tile * 2)
        origin = bounds.topleft
        layer = pygame.Surface((round(bounds.width * scale) + 2, round(bounds.height * scale) + 2), pygame.SRCALPHA)

        def to_plan(x: float, y: float) -> Tuple[float, float]:
            return (x - origin[0]) * scale, (y - origin[1]) * scale

        def rect_to_plan(rect: pygame.Rect) -> pygame.Rect:
            left, top = to_plan(rect.left, rect.top)
            right, bottom = to_plan(rect.right, rect.bottom)
            return pygame.Rect(round(left), round(top), max(1, round(right - left)), max(1, round(bottom - top)))

        for rect in rects:
            glyphs.wash_rect(layer, LAND_WASH, LAND_WASH_ALPHA, rect_to_plan(rect))
        for region in farm.layout.pens().pens():
            for tx, ty in region.tiles:
                glyphs.wash_rect(layer, PEN_WASH, PEN_WASH_ALPHA,
                                 rect_to_plan(pygame.Rect(tx * tile, ty * tile, tile, tile)))

        # The land's bounds in the gold of property: every plot side with no plot owned beyond it
        dash = max(2, round(ppt * 0.6))
        for plot in land.owned:
            rect = rect_to_plan(pygame.Rect(*(v * tile for v in land.plot_rect_tiles(plot))))
            col, row = plot
            sides = {(0, -1): (rect.topleft, rect.topright), (0, 1): (rect.bottomleft, rect.bottomright),
                     (-1, 0): (rect.topleft, rect.bottomleft), (1, 0): (rect.topright, rect.bottomright)}
            for (dc, dr), (start, end) in sides.items():
                if (col + dc, row + dr) not in land.owned:
                    _dashed(layer, start, end, GOLD_INK, dash)

        config = farm.config
        for structure in sorted(farm.layout.structures.values(), key=lambda s: (s.is_edge, s.tile[1])):
            if structure.is_edge:
                start, end = (to_plan(*p) for p in _edge_ends(structure.edge, tile))
                if not structure.built:
                    _dashed(layer, start, end, INK_FADED, max(1, dash // 2))
                elif structure.kind == GATE:
                    # A gap between two posts
                    for post in (start, end):
                        pygame.draw.circle(layer, INK, (round(post[0]), round(post[1])), max(1, round(ppt * 0.18)))
                else:
                    glyphs.palisade(layer, start, end, tick=ppt * 0.35)
                continue
            width, height = config.structure(structure.kind).footprint
            footprint = rect_to_plan(pygame.Rect(structure.tile[0] * tile, structure.tile[1] * tile,
                                                 width * tile, height * tile))
            if not structure.built:
                _dashed_rect(layer, footprint.inflate(-2, -2), INK_FADED, max(1, dash // 2))
            elif structure.kind in COOPS:
                glyphs.roof(layer, footprint.inflate(-max(1, round(ppt * 0.2)), -max(1, round(ppt * 0.2))))
            elif structure.kind == TROUGH:
                box = footprint.inflate(-max(1, round(ppt * 0.2)), -max(2, round(ppt * 0.5)))
                glyphs.wash_rect(layer, TROUGH_WASH, 235, box)
                pygame.draw.rect(layer, INK, box, 1)
            elif structure.kind in (WATER_BARREL, WELL):
                share = 0.3 if structure.kind == WATER_BARREL else 0.42
                glyphs.well(layer, footprint.center, max(footprint.width, footprint.height) * share)
        return layer, origin

    # -- the tooltip ----------------------------------------------------------

    @staticmethod
    def at(farm, world: Tuple[float, float], scale: float, tile: int,
           now: datetime.datetime) -> Optional[Tuple[str, str]]:
        """The title and detail of what of the farm lies under this world point, or None."""
        if farm is None or not farm.land.owned:
            return None
        wx, wy = world
        config = farm.config
        reach = EDGE_REACH_PX / scale
        for structure in farm.layout.structures.values():
            definition = config.structure(structure.kind)
            if structure.is_edge:
                (x0, y0), (x1, y1) = _edge_ends(structure.edge, tile)
                hit = (min(x0, x1) - reach <= wx <= max(x0, x1) + reach
                       and min(y0, y1) - reach <= wy <= max(y0, y1) + reach)
            else:
                width, height = definition.footprint
                hit = pygame.Rect(structure.tile[0] * tile, structure.tile[1] * tile,
                                  width * tile, height * tile).collidepoint(wx, wy)
            if not hit:
                continue
            if not structure.built:
                if not structure.started:
                    return definition.name, "Planned: build it with your hammer"
                return definition.name, f"Being built, {round(structure.progress(definition) * 100)} % done"
            if definition.is_coop:
                return definition.name, f"Room for {definition.capacity} birds at night"
            return definition.name, "Your farm"
        tile_pos = (int(wx // tile), int(wy // tile))
        if not farm.land.owns_tile(tile_pos):
            return None
        pen = farm.layout.pens().pen_at(tile_pos)
        if pen is not None:
            birds = len(farm.birds_in(pen))
            return "Your Pen", f"{birds} bird{'s' if birds != 1 else ''} in it"
        plots = len(farm.land.owned)
        return "Your Farm Land", f"{plots} plot{'s' if plots != 1 else ''}"
